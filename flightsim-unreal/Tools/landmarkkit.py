"""Second half of the modelling kit for the landmarks (Tools/build_landmarks.py): textured, weathered, budgeted.

UV coordinates are in metres (the material divides by the real size of its texture). Vertex colours carry what the
material (Content/Python/landmarks.py) needs, white = nothing special:
    R = ambient occlusion, G = 1 - growth (moss, algae), B = 1 - wear (bare edges, dirt streaks)
Signed distance shapes (numpy) become meshes through surface nets, so stone heads and beasts have no visible joints.
"""
import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector, noise

from eggkit import frame_rings, mat

STATS = {}


# ------------------------------------------------------------------ signed distance fields ---
class Field:
    """grid of points; fields are arrays of distances (negative inside), metres"""

    def __init__(self, lo, hi, step):
        self.lo, self.step = np.array(lo, float), float(step)
        n = [int(math.ceil((h - l) / step)) + 1 for l, h in zip(lo, hi)]
        ax = [lo[i] + np.arange(n[i]) * step for i in range(3)]
        self.x, self.y, self.z = np.meshgrid(*ax, indexing="ij")

    def p(self, c, rot=None):
        q = np.stack([self.x - c[0], self.y - c[1], self.z - c[2]], -1)
        if rot is not None:
            R = np.array(Euler([math.radians(a) for a in rot]).to_matrix())
            q = q @ R            # into the local frame
        return q

    def ell(self, c, r, rot=None):
        q = self.p(c, rot)
        r = np.array(r, float)
        k0 = np.linalg.norm(q / r, axis=-1)
        k1 = np.linalg.norm(q / (r * r), axis=-1)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)

    def box(self, c, h, rnd=0.05, rot=None):
        q = np.abs(self.p(c, rot)) - (np.array(h, float) - rnd)
        return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - rnd

    def cap(self, a, b, ra, rb=None):
        rb = ra if rb is None else rb
        a, b = np.array(a, float), np.array(b, float)
        q = np.stack([self.x, self.y, self.z], -1) - a
        d = b - a
        t = np.clip((q @ d) / max(d @ d, 1e-9), 0, 1)
        return np.linalg.norm(q - t[..., None] * d, axis=-1) - (ra + (rb - ra) * t)

    def path(self, pts, radii, k=0.0):
        f = None
        for i in range(len(pts) - 1):
            g = self.cap(pts[i], pts[i + 1], radii[i], radii[i + 1])
            f = g if f is None else (su(f, g, k) if k else np.minimum(f, g))
        return f

    def noise(self, scale, seed=0.0, octaves=3):
        """cheap value noise on the grid (-1 .. 1)"""
        out, amp, tot = 0, 1.0, 0
        rng = np.random.default_rng(int(seed * 1000) + 17)
        for _ in range(octaves):
            g = rng.uniform(-1, 1, (32, 32, 32))
            c = [np.asarray(v) / scale + 100.0 for v in (self.x, self.y, self.z)]
            i = [np.floor(v).astype(int) for v in c]
            f = [v - np.floor(v) for v in c]
            f = [v * v * (3 - 2 * v) for v in f]
            v = 0
            for dx in (0, 1):
                for dy in (0, 1):
                    for dz in (0, 1):
                        w = (f[0] if dx else 1 - f[0]) * (f[1] if dy else 1 - f[1]) * (f[2] if dz else 1 - f[2])
                        v = v + w * g[(i[0] + dx) % 32, (i[1] + dy) % 32, (i[2] + dz) % 32]
            out, tot = out + amp * v, tot + amp
            amp, scale = amp * 0.5, scale * 0.5
        return out / tot

    def mesh(self, f):
        """surface nets: (verts, quads), normals outwards"""
        s = f < 0
        acc = np.zeros([n - 1 for n in f.shape] + [3])
        cnt = np.zeros([n - 1 for n in f.shape])
        nx, ny, nz = f.shape
        for ax in range(3):
            for u in (0, 1):
                for v in (0, 1):
                    a, b = [0, 0, 0], [0, 0, 0]
                    o = [i for i in range(3) if i != ax]
                    a[o[0]], a[o[1]] = u, v
                    b[:] = a
                    b[ax] = 1
                    sl = lambda w: tuple(slice(w[i], f.shape[i] - 1 + w[i]) for i in range(3))      # noqa: E731
                    fa, fb = f[sl(a)], f[sl(b)]
                    cross = (fa < 0) != (fb < 0)
                    t = np.where(cross, fa / np.where(cross, fa - fb, 1), 0)
                    pt = np.zeros(acc.shape)
                    pt[..., o[0]], pt[..., o[1]], pt[..., ax] = u, v, t
                    acc += pt * cross[..., None]
                    cnt += cross
        on = cnt > 0
        idx = -np.ones(cnt.shape, int)
        idx[on] = np.arange(on.sum())
        cell = np.argwhere(on)
        verts = self.lo + (cell + acc[on] / cnt[on][:, None]) * self.step
        faces = []
        for ax in range(3):
            o = [(ax + 1) % 3, (ax + 2) % 3]
            sl0, sl1 = [slice(1, -1)] * 3, [slice(1, -1)] * 3
            sl0[ax], sl1[ax] = slice(0, -1), slice(1, None)
            a, b = s[tuple(sl0)], s[tuple(sl1)]
            for flip, m in ((False, a & ~b), (True, ~a & b)):
                e = np.argwhere(m)
                if not len(e):
                    continue
                base = e.copy()
                base[:, o[0]] += 1
                base[:, o[1]] += 1
                def at(d0, d1):
                    q = base.copy()
                    q[:, o[0]] -= d0
                    q[:, o[1]] -= d1
                    return idx[q[:, 0], q[:, 1], q[:, 2]]
                quad = [at(1, 1), at(0, 1), at(0, 0), at(1, 0)]
                if flip:
                    quad.reverse()
                faces.append(np.stack(quad, 1))
        faces = np.concatenate(faces)
        return [tuple(v) for v in verts], [tuple(int(i) for i in q) for q in faces if min(q) >= 0]


def su(a, b, k):
    """smooth union"""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def ss(a, b, k):
    """smooth subtraction a - b"""
    return -su(-a, b, k)


# ------------------------------------------------------------------ model ---
class LM:
    def __init__(self, name):
        self.name, self.objs = name, []

    def obj(self, verts, faces, slot, uvs=None, smooth=True, sharp=35.0, slot_fn=None, col=None):
        """uvs: per face a list of (u, v) in metres, or None = box projection. col: fn(co, normal) -> (growth, wear) 0..1"""
        me = bpy.data.meshes.new(f"{self.name}_{len(self.objs)}")
        me.from_pydata([tuple(p) for p in verts], [], [tuple(f) for f in faces])
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.collection.objects.link(ob)
        slots = slot if isinstance(slot, (list, tuple)) else [slot]
        for s in slots:
            me.materials.append(mat(s))
        uv = me.uv_layers.new(name="UVMap")
        if uvs is not None:
            flat = [c for f in uvs for c in f]
            for i, c in enumerate(flat):
                uv.data[i].uv = c
        else:
            box_uv(me)
        me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
        if slot_fn:
            for p in me.polygons:
                p.material_index = slots.index(slot_fn(p.center, p.normal))
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        ob["sharp"] = sharp
        for i, v in enumerate(me.vertices):
            g, w = col(v.co, v.normal) if col else (0.0, 0.0)
            ca.data[i].color = (1, 1 - max(0, min(1, g)), 1 - max(0, min(1, w)), 1)
        self.objs.append(ob)
        return ob

    def add(self, vf, slot, **k):
        """verts, faces from eggkit's primitives; normals made consistent"""
        v, f = vf
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in v]
        for q in f:
            try:
                bm.faces.new([vs[i] for i in q])
            except ValueError:
                pass
        if k.pop("weld", True):
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        if k.pop("recalc", True):
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.index_update()
        v = [tuple(x.co) for x in bm.verts]
        f = [tuple(x.index for x in q.verts) for q in bm.faces]
        bm.free()
        sub = k.pop("subsurf", 0)
        if sub:
            me = bpy.data.meshes.new("s")
            me.from_pydata(v, [], f)
            t = bpy.data.objects.new("s", me)
            bpy.context.collection.objects.link(t)
            md = t.modifiers.new("s", "SUBSURF")
            md.levels = md.render_levels = sub
            e = t.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
            v, f = [tuple(x.co) for x in e.vertices], [tuple(q.vertices) for q in e.polygons]
            bpy.data.objects.remove(t, do_unlink=True)
        return self.obj(v, f, slot, **k)

    def text(self, body, size, depth, slot, loc, rot, bold=0.0, **k):
        """raised letters, centred"""
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.size, cu.extrude, cu.offset, cu.align_x, cu.align_y, cu.resolution_u = body, size, depth / 2, bold, "CENTER", "CENTER", 3
        t = bpy.data.objects.new("t", cu)
        bpy.context.collection.objects.link(t)
        t.location, t.rotation_euler = loc, [math.radians(a) for a in rot]
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        v, f = [tuple(t.matrix_world @ x.co) for x in me.vertices], [tuple(q.vertices) for q in me.polygons]
        bpy.data.objects.remove(t, do_unlink=True)
        return self.add((v, f), slot, sharp=30, **k)

    def loft(self, rings, slot, closed=True, caps=(True, True), swap=False, v0=0.0, **k):
        """quads between rings with UVs that follow the length (u) and the circumference (v)"""
        n = len(rings[0])
        R = [[Vector(p) for p in r] for r in rings]
        verts = [p for r in R for p in r]
        L = [0.0]
        for a, b in zip(R, R[1:]):
            L.append(L[-1] + sum((q - p).length for p, q in zip(a, b)) / n)
        big = max(R, key=lambda r: sum((r[(j + 1) % n] - r[j]).length for j in range(n)))
        C = [0.0]
        for j in range(n):
            C.append(C[-1] + (big[(j + 1) % n] - big[j]).length)
        faces, uvs = [], []
        for i in range(len(R) - 1):
            for j in range(n if closed else n - 1):
                b = (j + 1) % n
                faces.append((i * n + j, i * n + b, (i + 1) * n + b, (i + 1) * n + j))
                q = [(L[i], C[j] + v0), (L[i], C[j + 1] + v0), (L[i + 1], C[j + 1] + v0), (L[i + 1], C[j] + v0)]
                uvs.append([(b_, a_) for a_, b_ in q] if swap else q)
        for on, i in ((caps[0], 0), (caps[1], len(R) - 1)):
            if on and closed:
                c = sum(R[i], Vector()) / n
                verts.append(c)
                for j in range(n):
                    a, b = i * n + j, i * n + (j + 1) % n
                    faces.append((b, a, len(verts) - 1) if i == 0 else (a, b, len(verts) - 1))
                    uvs.append([(C[j], 0), (C[j + 1], 0), (C[j], 0.3)])
        # outward normals: compare the signed volume of the closed shape
        if closed:
            vol = 0.0
            for q in faces:
                for t in range(1, len(q) - 1):
                    vol += verts[q[0]].dot(verts[q[t]].cross(verts[q[t + 1]]))
            if vol < 0:
                faces = [tuple(reversed(q)) for q in faces]
                uvs = [list(reversed(u)) for u in uvs]
        return self.obj(verts, faces, slot, uvs=uvs, **k)

    def tube(self, path, r, slot, n=8, caps=(True, True), shape=None, **k):
        rf = (lambda t: r) if isinstance(r, (int, float)) else (lambda t: r[0] + (r[1] - r[0]) * t) if isinstance(r, tuple) else r
        shp = shape or (lambda i, t: [(rf(t) * math.cos(2 * math.pi * j / n), rf(t) * math.sin(2 * math.pi * j / n)) for j in range(n)])
        return self.loft(frame_rings(path, shp, n), slot, caps=caps, **k)

    def lathe(self, prof, slot, n=24, center=(0, 0, 0), caps=(False, False), a0=0.0, a1=360.0, swap=True, **k):
        """profile (height, radius) around Z"""
        cx, cy, cz = center
        full = a1 - a0 >= 359.9
        m = n if full else n + 1
        rings = [[(cx + r * math.cos(math.radians(a0 + (a1 - a0) * j / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * j / n)), cz + h)
                  for j in range(m)] for h, r in prof]
        return self.loft(rings, slot, closed=full, caps=caps, swap=swap, **k)

    def block(self, c, s, rot=(0, 0, 0), slot="M_RuinStone", bevel=0.05, rough=0.03, seed=0, chip=0.35, hide=(), col=None, cuts=0):
        """a hewn stone: bevelled, uneven, corners knocked off. s = full edge lengths; hide = faces nobody sees ('-x', '+z', ...)"""
        rnd = np.random.default_rng(seed)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2]))
        dead = []
        for f in bm.faces:
            i = max(range(3), key=lambda k: abs(f.normal[k]))
            if ("+" if f.normal[i] > 0 else "-") + "xyz"[i] in hide:
                dead.append(f)
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        if cuts:
            bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=cuts, use_grid_fill=True)
        for v in bm.verts:
            if rnd.random() < chip and len(v.link_faces) >= 3 and v.is_manifold is not None and sum(abs(abs(v.co[i]) - s[i] / 2) < 1e-4 for i in range(3)) == 3:
                k = rnd.uniform(0.1, 0.3) * min(s)
                v.co = Vector([v.co[i] - math.copysign(k * rnd.uniform(0.4, 1.0), v.co[i]) for i in range(3)])
        eds = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 0.5]
        bmesh.ops.bevel(bm, geom=eds, offset=min(bevel, min(s) * 0.3), segments=1, affect="EDGES", profile=0.6)
        off = Vector(rnd.uniform(0, 50, 3))
        for v in bm.verts:
            q = v.co * (1.3 / max(s)) + off
            v.co += Vector((noise.noise(q), noise.noise(q + Vector((7, 3, 1))), noise.noise(q + Vector((2, 9, 5))))) * rough * 2
        M = Matrix.Translation(Vector(c)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()
        me = bpy.data.meshes.new("b")
        bm.to_mesh(me)
        bm.free()
        uo = rnd.uniform(0, 20, 2)
        V = [M @ v.co for v in me.vertices]
        F = [tuple(p.vertices) for p in me.polygons]
        U = []
        for p in me.polygons:
            ax = max(range(3), key=lambda i: abs(p.normal[i]))
            a, b = [(1, 2), (0, 2), (0, 1)][ax]
            U.append([(me.vertices[i].co[a] + uo[0], me.vertices[i].co[b] + uo[1]) for i in p.vertices])
        bpy.data.meshes.remove(me)
        self.objs_cache = getattr(self, "objs_cache", [])
        self.objs_cache.append((V, F, U, slot, col))
        return V

    def hull(self, pts):
        """a convex collision body around these points (exported as UCX_<name>_<nn>); without any the mesh itself is used"""
        bm = bmesh.new()
        for p in pts:
            bm.verts.new(tuple(p))
        res = bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=list({v for v in res["geom_interior"] + res["geom_unused"] if isinstance(v, bmesh.types.BMVert)}), context="VERTS")
        self.hulls = getattr(self, "hulls", [])
        me = bpy.data.meshes.new(f"UCX_{self.name}_{len(self.hulls):02d}")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.collection.objects.link(ob)
        self.hulls.append(ob)

    def flush(self, sharp=50.0):
        """join the collected blocks into one object per slot (one object per stone would be slow)"""
        by = {}
        for V, F, U, slot, col in getattr(self, "objs_cache", []):
            v, f, u, c = by.setdefault(slot, ([], [], [], []))
            o = len(v)
            v += V
            f += [tuple(i + o for i in q) for q in F]
            u += U
            c.append((o, len(v), col))
        self.objs_cache = []
        for slot, (v, f, u, c) in by.items():
            ob = self.obj(v, f, slot, uvs=u, sharp=sharp)
            me = ob.data
            for a, b, fn in c:
                if fn:
                    for i in range(a, b):
                        g, w = fn(me.vertices[i].co, me.vertices[i].normal)
                        me.color_attributes["Col"].data[i].color = (1, 1 - max(0, min(1, g)), 1 - max(0, min(1, w)), 1)

    def export(self, out_dir, max_tris=40000, ao=2.5, samples=24, keep_normals=(), ao_min=None):
        self.flush()
        for ob in self.objs:
            split(ob, ob.get("sharp", 35.0))
        if ao:
            bake_ao(self.objs, ao, samples)
            for ob in self.objs:                                 # large faces with few points: one dark corner would shade all of it
                lo = (ao_min or {}).get(ob.data.materials[0].name.split(".")[0], 0.0)
                for q in ob.data.color_attributes["Col"].data if lo else ():
                    q.color = (max(lo, q.color[0]), *q.color[1:])
        bpy.ops.object.select_all(action="DESELECT")
        for ob in self.objs:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = self.objs[0]
        if len(self.objs) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = ob.data.name = self.name
        to_atlas(ob.data, self.name)
        merge_slots(ob.data)
        tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        STATS[self.name] = {"tris": tris, "slots": [m.name for m in ob.data.materials]}
        if tris > max_tris:
            by = {}
            for q in ob.data.polygons:
                n = ob.data.materials[q.material_index].name
                by[n] = by.get(n, 0) + len(q.vertices) - 2
            print(f"WARNING {self.name}: {tris} triangles > {max_tris}: {by}")
        os.makedirs(out_dir, exist_ok=True)
        for h in getattr(self, "hulls", []):
            h.select_set(True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(out_dir, f"{self.name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                                 apply_unit_scale=True, mesh_smooth_type="OFF", add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR",
                                 use_triangles=True, use_tspace=False)
        for h in getattr(self, "hulls", []) + [ob]:
            bpy.data.objects.remove(h, do_unlink=True)
        print(f"LM {self.name}: {tris} tris, {len(getattr(self, 'hulls', []))} hulls, slots {STATS[self.name]['slots']}", flush=True)
        self.objs = []
        return tris


def to_atlas(me, name):
    """slots that share an atlas (Tools/landmark_materials.json): UVs into their tile, one material for all"""
    J = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmark_materials.json"), encoding="utf-8"))
    uv = me.uv_layers.active.data
    for at, a in J["atlases"].items():
        if a["mesh"] != name:
            continue
        n = a.get("size", 2048)
        for slot, (x, y, w, h) in a["tiles"].items():
            ids = [i for i, m in enumerate(me.materials) if m.name.split(".")[0] == slot]
            loops = [li for p in me.polygons if p.material_index in ids for li in p.loop_indices]
            if not loops:
                continue
            lo = [min(uv[li].uv[k] for li in loops) for k in (0, 1)]
            hi = [max(uv[li].uv[k] for li in loops) for k in (0, 1)]
            fit = min(lo) < -0.01 or max(hi) > 1.01        # a tiling surface: its whole range goes into the tile
            if fit and J["slots"][slot].get("set"):
                print(f"  {name} {slot}: {hi[0] - lo[0]:.1f} x {hi[1] - lo[1]:.1f} m fitted into its tile")
            for li in loops:
                q = [(uv[li].uv[k] - lo[k]) / max(hi[k] - lo[k], 1e-6) * 0.96 + 0.02 if fit else uv[li].uv[k] for k in (0, 1)]
                uv[li].uv = ((x + q[0] * w) / n, 1 - (y + (1 - q[1]) * h) / n)
            for i in ids:
                me.materials[i] = mat(at)


def merge_slots(me):
    names, remap = [], []
    for m in me.materials:
        n = m.name.split(".")[0]
        if n not in names:
            names.append(n)
        remap.append(names.index(n))
    idx = [remap[p.material_index] for p in me.polygons]
    me.materials.clear()
    for n in names:
        me.materials.append(mat(n))
    me.polygons.foreach_set("material_index", idx)


def box_uv(me, scale=1.0, off=(0, 0)):
    uv = me.uv_layers.active
    for p in me.polygons:
        ax = max(range(3), key=lambda i: abs(p.normal[i]))
        a, b = [(1, 2), (0, 2), (0, 1)][ax]
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = (co[a] * scale + off[0], co[b] * scale + off[1])


def split(ob, angle):
    """hard edges above the angle"""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(angle)
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > lim)
    bm.to_mesh(me)
    bm.free()


def decimate(ob, tris):
    """collapse to a triangle count, keeps UVs"""
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    if n <= tris:
        return ob
    md = ob.modifiers.new("d", "DECIMATE")
    md.ratio = tris / n
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=md.name)
    return ob


def bake_ao(objs, dist, samples):
    """ambient occlusion per vertex by rays, darker near the ground"""
    from mathutils.bvhtree import BVHTree
    V, F, o = [], [], 0
    for ob in objs:
        me = ob.data
        V += [v.co.copy() for v in me.vertices]
        F += [tuple(i + o for i in p.vertices) for p in me.polygons]
        o = len(V)
    tree = BVHTree.FromPolygons(V, F)
    dirs = []
    for i in range(samples):
        z = 1 - (i + 0.5) / samples
        a = i * 2.39996
        r = math.sqrt(1 - z * z)
        dirs.append(Vector((r * math.cos(a), r * math.sin(a), z)))
    for ob in objs:
        me = ob.data
        ca = me.color_attributes["Col"].data
        for i, v in enumerate(me.vertices):
            n = v.normal
            q = n.to_track_quat("Z", "Y") if n.length > 0.5 else Matrix.Identity(3).to_quaternion()
            st = v.co + n * 0.02
            hit = 0.0
            for d in dirs:
                h = tree.ray_cast(st, q @ d, dist)
                if h[0] is not None:
                    hit += 1 - 0.6 * h[3] / dist
            c = ca[i].color
            ca[i].color = (max(0.08, 1 - hit / samples), c[1], c[2], 1)
