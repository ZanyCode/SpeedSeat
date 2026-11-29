"""Small modelling kit for the easter-egg and life meshes (Blender, headless).

Axes like the other Blender tools: +X = front, +Y = left, +Z up, metres. Every model is a list of parts; a part is a
closed mesh whose faces carry a material *slot name* (the Unreal side maps slot names to colours, see places.py).
Parts can be smoothed with a subdivision surface before they are joined. Model.export() applies everything,
recalculates outward normals, removes N-gons, writes the FBX and returns the triangle count.
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

STATS = {}


def mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


def V(p):
    return Vector(p)


# ------------------------------------------------------------------ geometry primitives (return verts, faces) ---
def loft(rings, cap0=True, cap1=True, closed=True):
    """Quads between consecutive rings (all rings have the same vertex count). Caps are triangle fans."""
    verts, faces = [], []
    n = len(rings[0])
    for r in rings:
        verts += [tuple(p) for p in r]
    m = n if closed else n - 1
    for i in range(len(rings) - 1):
        for j in range(m):
            a, b = i * n + j, i * n + (j + 1) % n
            faces.append((a, b, b + n, a + n))
    for cap, idx, rev in ((cap0, 0, True), (cap1, len(rings) - 1, False)):
        if not cap:
            continue
        ring = rings[idx]
        c = sum((V(p) for p in ring), Vector()) / n
        ci = len(verts)
        verts.append(tuple(c))
        for j in range(n):
            a, b = idx * n + j, idx * n + (j + 1) % n
            faces.append((b, a, ci) if rev else (a, b, ci))
    return verts, faces


def frame_rings(path, shape_fn, n):
    """Rings along a polyline; shape_fn(i, t) -> list of (u, v) offsets in the local frame (u ~ side, v ~ up)."""
    rings = []
    L = len(path)
    prev_u = None
    for i, p in enumerate(path):
        p = V(p)
        t = (V(path[min(i + 1, L - 1)]) - V(path[max(i - 1, 0)])).normalized()
        if prev_u is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.95 else Vector((1, 0, 0))
            u = t.cross(ref).normalized()
        else:
            u = (prev_u - t * prev_u.dot(t)).normalized()   # parallel transport
        prev_u = u
        v = u.cross(t).normalized()
        rings.append([p + u * a + v * b for a, b in shape_fn(i, i / max(1, L - 1))])
    return rings


def circle(r, n, rz=None):
    rz = r if rz is None else rz
    return [(r * math.cos(2 * math.pi * k / n), rz * math.sin(2 * math.pi * k / n)) for k in range(n)]


def superellipse(w, h, n, p=2.5):
    out = []
    for k in range(n):
        a = 2 * math.pi * k / n
        c, s = math.cos(a), math.sin(a)
        out.append((w * math.copysign(abs(c) ** (2 / p), c), h * math.copysign(abs(s) ** (2 / p), s)))
    return out


def airfoil(chord, thick, n=16, camber=0.0):
    """Closed airfoil outline (x along chord from LE=0 to TE=-chord, z up), NACA-like thickness."""
    pts = []
    half = n // 2
    for k in range(half + 1):          # upper surface LE -> TE
        x = (1 - math.cos(math.pi * k / half)) / 2
        yt = 5 * thick * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x ** 3 - 0.1036 * x ** 4)
        yc = camber * 4 * x * (1 - x)
        pts.append((-x * chord, (yc + yt) * chord))
    for k in range(half - 1, 0, -1):   # lower surface TE -> LE
        x = (1 - math.cos(math.pi * k / half)) / 2
        yt = 5 * thick * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x ** 3 - 0.1036 * x ** 4)
        yc = camber * 4 * x * (1 - x)
        pts.append((-x * chord, (yc - yt) * chord))
    return pts


def wing(sections, n=16, camber=0.02):
    """sections: list of (le_x, y, z, chord, thickness, twist_deg). Lofted along the span, capped."""
    rings = []
    for le_x, y, z, ch, th, tw in sections:
        c, s = math.cos(math.radians(tw)), math.sin(math.radians(tw))
        ring = []
        for ax, az in airfoil(ch, th, n, camber):
            ring.append((le_x + ax * c - az * s, y, z + ax * s + az * c))
        rings.append(ring)
    return loft(rings)


def lathe(profile, n=16, center=(0, 0, 0), axis="Z", sx=1.0, sy=1.0):
    """profile: list of (h, r) along the axis. Ends with r == 0 are closed by the fan cap automatically."""
    cx, cy, cz = center
    rings = []
    for h, r in profile:
        ring = []
        for k in range(n):
            a = 2 * math.pi * k / n
            u, v = math.cos(a) * r * sx, math.sin(a) * r * sy
            if axis == "Z":
                ring.append((cx + u, cy + v, cz + h))
            elif axis == "X":
                ring.append((cx + h, cy + u, cz + v))
            else:
                ring.append((cx + u, cy + h, cz + v))
        rings.append(ring)
    if axis == "Z":
        rings = rings          # ring order k counter-clockwise seen from +Z -> outward with the loft winding
    return loft(rings)


def ellipsoid(c, r, seg=16, rings=10, rough=0.0, seed=0.0, flat_bottom=None):
    """Ellipsoid (r = (rx, ry, rz)); rough > 0 displaces it with noise (rocks)."""
    rx, ry, rz = r
    out = []
    for i in range(1, rings):
        th = math.pi * i / rings
        ring = []
        for k in range(seg):
            ph = 2 * math.pi * k / seg
            d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), -math.cos(th)))
            f = 1 + rough * (noise.noise(d * 1.7 + Vector((seed, seed * 0.7, seed * 1.3))) + 0.35 * noise.noise(d * 6.0 + Vector((seed, 2, 3))))
            z = d.z * rz * f
            if flat_bottom is not None:
                z = max(z, flat_bottom - c[2])
            out.append((c[0] + d.x * rx * f, c[1] + d.y * ry * f, c[2] + z))
        pass
    rr = [out[i * seg:(i + 1) * seg] for i in range(rings - 1)]
    bot = (c[0], c[1], c[2] - rz if flat_bottom is None else max(c[2] - rz, flat_bottom))
    v, f = loft(rr, cap0=False, cap1=False)
    # poles
    b = len(v)
    v.append(bot)
    v.append((c[0], c[1], c[2] + rz * (1 + rough * noise.noise(Vector((0, 0, 1.7 + seed))))))
    for k in range(seg):
        f.append(((k + 1) % seg, k, b))
        top0 = (rings - 2) * seg
        f.append((top0 + k, top0 + (k + 1) % seg, b + 1))
    return v, f


def box(x0, x1, y0, y1, z0, z1):
    P = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)]
    return P, F


def tube(path, radius, n=8, shape=None, cap=True):
    """Tube along a polyline; radius is a number, a (r0, r1) taper or a function of t."""
    if isinstance(radius, (int, float)):
        rf = lambda t: radius
    elif isinstance(radius, tuple):
        rf = lambda t: radius[0] + (radius[1] - radius[0]) * t
    else:
        rf = radius
    shp = shape or (lambda i, t: circle(rf(t), n))
    return loft(frame_rings(path, shp, n), cap, cap)


def extrude_outline(pts2d, plane, depth, center=0.0):
    """Flat outline (list of (a, b)) extruded by depth. plane: 'XZ' (outline in X/Z, thickness along Y), 'XY', 'YZ'.
    The cap N-gon is triangulated later by Model.export."""
    n = len(pts2d)
    def P(a, b, d):
        return {"XZ": (a, d, b), "XY": (a, b, d), "YZ": (d, a, b)}[plane]
    d0, d1 = center - depth / 2, center + depth / 2
    verts = [P(a, b, d0) for a, b in pts2d] + [P(a, b, d1) for a, b in pts2d]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for k in range(n):
        faces.append((k, k + n, (k + 1) % n + n, (k + 1) % n))
    return verts, faces


def transform(vf, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), pivot=(0, 0, 0)):
    """Rotate (XYZ euler, degrees) and scale about pivot, then move by loc."""
    v, f = vf
    from mathutils import Euler
    R = Euler([math.radians(a) for a in rot], "XYZ").to_matrix()
    pv = V(pivot)
    out = []
    for p in v:
        q = V(p) - pv
        q = Vector((q.x * scale[0], q.y * scale[1], q.z * scale[2]))
        q = R @ q + pv + V(loc)
        out.append(tuple(q))
    return out, f


def mirror_y(vf):
    v, f = vf
    return [(x, -y, z) for x, y, z in v], [tuple(reversed(face)) for face in f]


# ------------------------------------------------------------------ model ---
class Model:
    def __init__(self, name):
        self.name = name
        self.objs = []

    def add(self, vf, slot, smooth=False, subsurf=0, solidify=0.0, slot_fn=None, recalc=True, sharp=None):
        """Add a part. slot_fn(face_center, face_normal) -> slot name overrides the slot per face."""
        verts, faces = vf
        me = bpy.data.meshes.new(f"{self.name}_p{len(self.objs)}")
        me.from_pydata([tuple(p) for p in verts], [], [tuple(f) for f in faces])
        me.validate(clean_customdata=False)
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.collection.objects.link(ob)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        if recalc and not solidify:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        slots = [slot]
        if slot_fn:
            for fc in bm.faces:
                s = slot_fn(fc.calc_center_median(), fc.normal)
                if s not in slots:
                    slots.append(s)
                fc.material_index = slots.index(s)
        for fc in bm.faces:
            fc.smooth = smooth or bool(subsurf)
        bm.to_mesh(me)
        bm.free()
        for s in slots:
            me.materials.append(mat(s))
        if solidify:
            md = ob.modifiers.new("solid", "SOLIDIFY")
            md.thickness = solidify
            md.offset = 0.0
            md.use_even_offset = True
        if subsurf:
            md = ob.modifiers.new("sub", "SUBSURF")
            md.levels = subsurf
            md.render_levels = subsurf
        self.objs.append(ob)
        return ob

    def text(self, body, size, depth, slot, loc=(0, 0, 0), rot=(90, 0, -90), align="CENTER", bold=0.0, bevel=0.0, valign="BOTTOM"):
        """Extruded letters. Default rotation: upright, readable from +X."""
        cu = bpy.data.curves.new(f"{self.name}_txt{len(self.objs)}", "FONT")
        cu.body = body
        cu.size = size
        cu.extrude = depth / 2
        cu.offset = bold
        cu.bevel_depth = bevel
        cu.align_x = align
        cu.align_y = valign
        ob = bpy.data.objects.new(cu.name, cu)
        bpy.context.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = [math.radians(a) for a in rot]
        cu.materials.append(mat(slot))
        self.objs.append(ob)
        return ob

    def export(self, out_dir, max_tris=None, uv_scale=0.5):
        bpy.ops.object.select_all(action="DESELECT")
        for ob in self.objs:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = self.objs[0]
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        ob.name = self.name
        ob.data.name = self.name
        # merge material slots that share a name (join keeps duplicates)
        me = ob.data
        names = []
        remap = []
        for m in me.materials:
            if m.name not in names:
                names.append(m.name)
            remap.append(names.index(m.name))
        bm = bmesh.new()
        bm.from_mesh(me)
        for f in bm.faces:
            f.material_index = remap[f.material_index] if f.material_index < len(remap) else 0
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
        ngons = [f for f in bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
        # box-projected UVs (1 UV unit = 2 m), like build_buildings.B
        uv = bm.loops.layers.uv.verify()
        for f in bm.faces:
            n = f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            a, b = [(1, 2), (0, 2), (0, 1)][ax]
            for l in f.loops:
                l[uv].uv = (l.vert.co[a] * uv_scale, l.vert.co[b] * uv_scale)
        bm.to_mesh(me)
        bm.free()
        for i, nm in enumerate(names):          # re-slot in place; clear() would reset the face indices
            me.materials[i] = mat(nm)
        while len(me.materials) > len(names):
            me.materials.pop()
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        STATS[self.name] = {"tris": tris, "slots": names}
        if max_tris and tris > max_tris:
            print(f"WARNING {self.name}: {tris} triangles > budget {max_tris}")
        os.makedirs(out_dir, exist_ok=True)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(out_dir, f"{self.name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                                 apply_unit_scale=True, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
        bpy.data.objects.remove(ob, do_unlink=True)
        return tris
