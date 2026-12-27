"""Builds the jeep, its driver and the props of its course in Blender and exports one FBX per part.

Run:  python Tools/make_jeep_textures.py
      blender -b -P Tools/build_jeep.py [-- --render [view,view]] [--noao] [--only Body,Wheel]

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on import). Origin = centre of gravity, 0.68 m above the
ground (FJeepModel::RestHeight). Own design, no brand marks. Positions used by UJeepRig are printed at the end.

Few materials: every shape carries its look with it. Vertex colour = tint x baked occlusion, its alpha = how much dust lies
there; UV0 = metres (box projection) or a region of T_Jeep_Atlas; UV1 = (roughness, metal), for the atlas (roughness, glow).
"""
import ast
import math
import os
import random
import re
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RENDER = "--render" in ARGS
VIEWS = next((a.split(",") for a in ARGS if not a.startswith("--") and a != ""), None) if RENDER else None
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else None
OUT = os.path.join(HERE, "out", "jeep")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
src = open(os.path.join(HERE, "make_jeep_textures.py"), encoding="utf-8").read()
ATLAS = ast.literal_eval(re.search(r"^ATLAS = (\{.*?^\})", src, re.S | re.M)[1])
rad = math.radians


def region(key):
    x0, y0, x1, y1 = (v / 2048 for v in ATLAS[key])
    return x0, 1 - y1, x1, 1 - y0            # u0, v0, u1, v1 with v up


# ------------------------------------------------------------------ materials ---
MATS = {}
STAT = {}


def make_mats():
    """preview versions of what import_jeep.py makes in Unreal"""
    for name in ("M_JeepPaint", "M_JeepParts", "M_JeepFabric", "M_JeepAtlas", "M_JeepGlass", "M_JeepMirror", "M_JeepWood", "M_JeepSigns"):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        N = lambda t: nt.nodes.new(t)      # noqa: E731
        vc = N("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        uv1 = N("ShaderNodeUVMap")
        uv1.uv_map = "Surface"
        sep = N("ShaderNodeSeparateXYZ")
        nt.links.new(uv1.outputs[0], sep.inputs[0])
        if name in ("M_JeepAtlas", "M_JeepSigns"):
            t = N("ShaderNodeTexImage")
            t.image = bpy.data.images.load(os.path.join(OUT, "T_Jeep_Atlas.png" if name == "M_JeepAtlas" else "T_Jeep_Signs.png"))
            mx = N("ShaderNodeMix")
            mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
            mx.inputs[0].default_value = 1
            nt.links.new(t.outputs[0], mx.inputs[6])
            nt.links.new(vc.outputs[0], mx.inputs[7])
            nt.links.new(mx.outputs[2], b.inputs["Base Color"])
            if name == "M_JeepAtlas":
                nt.links.new(t.outputs[1], b.inputs["Alpha"])
                nt.links.new(sep.outputs[0], b.inputs["Roughness"])
                nt.links.new(t.outputs[0], b.inputs["Emission Color"])
                nt.links.new(sep.outputs[1], b.inputs["Emission Strength"])
        elif name == "M_JeepGlass":
            b.inputs["Alpha"].default_value = 0.12
            b.inputs["Roughness"].default_value = 0.03
        elif name == "M_JeepMirror":
            b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = 1, 0.02
        else:
            tc = N("ShaderNodeUVMap")
            tc.uv_map = "UVMap"
            g = N("ShaderNodeTexImage")
            g.image = bpy.data.images.load(os.path.join(OUT, "T_Jeep_Grunge.png"), check_existing=True)
            g.image.colorspace_settings.name = "Non-Color"
            nt.links.new(tc.outputs[0], g.inputs[0])
            # dust = saturate((alpha * 1.7 + fine * 0.6 + smudges * 0.5 - 1.05) * 1.6)
            gs = N("ShaderNodeSeparateColor")
            nt.links.new(g.outputs[0], gs.inputs[0])

            def mth(op, a, b_):
                q = N("ShaderNodeMath")
                q.operation = op
                for i, v in enumerate((a, b_)):
                    if hasattr(v, "node"):
                        nt.links.new(v, q.inputs[i])
                    else:
                        q.inputs[i].default_value = v
                return q.outputs[0]
            d = mth("ADD", mth("MULTIPLY", vc.outputs[1], 1.7), mth("ADD", mth("MULTIPLY", gs.outputs[0], .6), mth("MULTIPLY", gs.outputs[1], .5)))
            d = mth("MULTIPLY", mth("SUBTRACT", d, 1.05), 1.6)
            d = mth("MINIMUM", mth("MAXIMUM", d, 0), .85)
            mx = N("ShaderNodeMix")
            mx.data_type = "RGBA"
            nt.links.new(d, mx.inputs[0])
            nt.links.new(vc.outputs[0], mx.inputs[6])
            mx.inputs[7].default_value = (.36, .235, .135, 1)
            nt.links.new(mx.outputs[2], b.inputs["Base Color"])
            nt.links.new(mth("MAXIMUM", sep.outputs[0], mth("MULTIPLY", d, 1.0)), b.inputs["Roughness"])
            nt.links.new(mth("MULTIPLY", sep.outputs[1], mth("SUBTRACT", 1, d)), b.inputs["Metallic"])
            if name == "M_JeepPaint":
                b.inputs["Coat Weight"].default_value = 1
                b.inputs["Coat Roughness"].default_value = .08
            if name in ("M_JeepFabric", "M_JeepParts"):
                t = N("ShaderNodeTexImage")
                t.image = bpy.data.images.load(os.path.join(OUT, "T_Jeep_Fabric_N.png" if name == "M_JeepFabric" else "T_Jeep_Plastic_N.png"))
                t.image.colorspace_settings.name = "Non-Color"
                sc = N("ShaderNodeVectorMath")
                sc.operation = "SCALE"
                sc.inputs[3].default_value = 5 if name == "M_JeepFabric" else 6
                nt.links.new(tc.outputs[0], sc.inputs[0])
                nt.links.new(sc.outputs[0], t.inputs[0])
                nm = N("ShaderNodeNormalMap")
                nm.inputs[0].default_value = .9 if name == "M_JeepFabric" else .22
                nt.links.new(t.outputs[0], nm.inputs[1])
                nt.links.new(nm.outputs[0], b.inputs["Normal"])
        MATS[name] = m


make_mats()


class Look:
    def __init__(self, mat, colour=(1, 1, 1), rough=.5, metal=0.0, dust=1.0):
        self.mat, self.colour, self.rough, self.metal, self.dust = mat, colour, rough, metal, dust

    def with_(self, **k):
        q = Look(self.mat, self.colour, self.rough, self.metal, self.dust)
        for a, v in k.items():
            setattr(q, a, v)
        return q


PAINT = Look("M_JeepPaint", (0.66, 0.205, 0.022), .32)
PAINT_IN = PAINT.with_(dust=.55)
BLACK = Look("M_JeepParts", (0.022, 0.022, 0.023), .42)                 # satin painted steel
PLASTIC = Look("M_JeepParts", (0.026, 0.026, 0.027), .62)
SOFT = Look("M_JeepParts", (0.020, 0.020, 0.021), .75, dust=.6)         # foam, rubber hoses
RUBBER = Look("M_JeepParts", (0.019, 0.0185, 0.018), .86, dust=1.25)
STEEL = Look("M_JeepParts", (0.50, 0.50, 0.49), .34, 1.0)
ZINC = Look("M_JeepParts", (0.36, 0.36, 0.35), .5, .9)
RIM = Look("M_JeepParts", (0.55, 0.54, 0.51), .42, .35)
RED = Look("M_JeepParts", (0.45, 0.035, 0.02), .38)
OLIVE = Look("M_JeepParts", (0.075, 0.085, 0.040), .5)
CARPET = Look("M_JeepParts", (0.030, 0.029, 0.027), .9, dust=1.3)
ROPE = Look("M_JeepFabric", (0.42, 0.33, 0.20), .9)
VINYL = Look("M_JeepParts", (0.060, 0.042, 0.030), .5, dust=.6)
CANVAS = Look("M_JeepFabric", (0.255, 0.170, 0.095), .85, dust=.6)
WEB = Look("M_JeepFabric", (0.030, 0.030, 0.032), .7, dust=.3)
WOOD = Look("M_JeepWood", (.62, .50, .38), .8)
ATLASL = Look("M_JeepAtlas", (1, 1, 1), .35, 0.0, 0)


def P(look):
    return look


# ------------------------------------------------------------------ shapes ---
def outward(me):
    """Closed shells with their faces turned inside out are turned back: Blender draws both sides, the game only the outer one."""
    bm = bmesh.new()
    bm.from_mesh(me)
    left, turn = set(bm.faces), []
    while left:
        isle, todo, closed = [], [left.pop()], True
        while todo:
            f = todo.pop()
            isle.append(f)
            for e in f.edges:
                closed &= len(e.link_faces) == 2
                for g in e.link_faces:
                    if g in left:
                        left.discard(g)
                        todo.append(g)
        if closed:
            c = isle[0].verts[0].co
            vol = 0.0
            for f in isle:
                v = [q.co - c for q in f.verts]
                vol += sum(v[0].dot(v[i].cross(v[i + 1])) for i in range(1, len(v) - 1))
            if vol < 0:
                turn += isle
    if turn:
        bmesh.ops.reverse_faces(bm, faces=turn)
        bm.to_mesh(me)
    bm.free()


class Part:
    """Collects the shapes of one exported mesh; every shape is its own object until finish()."""

    def __init__(self, name):
        self.name, self.obs = name, []

    def add(self, bm, look, sharp=35, bevel=0.0, seg=2, grid=0.0, warp=None, solid=0.0, uv=None, recalc=True, weighted=True, tint=None, flip=False):
        """bevel: rounded edges; grid: cut into cells of this size (for occlusion and dust); warp(co) moves the points afterwards;
        solid: thickness of a sheet; uv(co, normal) -> atlas coordinates"""
        if recalc:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if flip:                                                                               # an open shell seen from its inside
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        if solid:
            s = ob.modifiers.new("s", "SOLIDIFY")
            s.thickness, s.offset, s.use_even_offset = solid, -1, True
        if bevel:
            b = ob.modifiers.new("b", "BEVEL")
            b.width, b.segments, b.limit_method, b.angle_limit = bevel, seg, "ANGLE", rad(30)
        if ob.modifiers:
            self._apply(ob)
        if grid or warp:
            bm = bmesh.new()
            bm.from_mesh(me)
            if grid:
                self._grid(bm, grid)
            if warp:
                for v in bm.verts:
                    v.co = Vector(warp(v.co))
            bm.to_mesh(me)
            bm.free()
        if recalc and not flip:
            outward(me)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=rad(sharp))
        if bevel and weighted and not warp:
            w = ob.modifiers.new("w", "WEIGHTED_NORMAL")
            w.keep_sharp, w.weight = True, 60
            self._apply(ob)
        self._paint(me, look, uv)
        if tint:
            col = me.color_attributes["Col"]
            for lp in me.loops:
                c = col.data[lp.index].color
                k = tint(me.vertices[lp.vertex_index].co)
                col.data[lp.index].color = (c[0] * k[0], c[1] * k[1], c[2] * k[2], c[3])
        if "--stat" in ARGS:
            f = sys._getframe(1)
            while f.f_code.co_name not in ("<module>",) and not f.f_code.co_name.startswith("build_"):
                f = f.f_back
            STAT[f.f_lineno] = STAT.get(f.f_lineno, 0) + sum(len(p.vertices) - 2 for p in me.polygons)
        self.obs.append(ob)
        return ob

    @staticmethod
    def _apply(ob):
        bpy.context.view_layer.objects.active = ob
        for x in bpy.context.selected_objects:
            x.select_set(False)
        ob.select_set(True)
        for md in list(ob.modifiers):
            bpy.ops.object.modifier_apply(modifier=md.name)

    @staticmethod
    def _grid(bm, step):
        for ax in range(3):
            lo, hi = min(v.co[ax] for v in bm.verts), max(v.co[ax] for v in bm.verts)
            n = int((hi - lo) / step)
            for i in range(1, n + 1):
                co, no = Vector((0, 0, 0)), Vector((0, 0, 0))
                co[ax], no[ax] = lo + (hi - lo) * i / (n + 1), 1
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, dist=1e-5)

    @staticmethod
    def _paint(me, look, uv):
        me.materials.clear()
        me.materials.append(MATS[look.mat])
        me.polygons.foreach_set("material_index", [0] * len(me.polygons))
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        u0, u1 = me.uv_layers.new(name="UVMap"), me.uv_layers.new(name="Surface")
        u0, u1 = me.uv_layers["UVMap"], me.uv_layers["Surface"]
        c = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        for p in me.polygons:
            a = max(range(3), key=lambda k: abs(p.normal[k]))
            for li in p.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                u0.data[li].uv = uv(co, p.normal) if uv else (co.y, co.z) if a == 0 else (co.x, co.z) if a == 1 else (co.x, co.y)
                u1.data[li].uv = (look.rough, look.metal)
                c.data[li].color = (*look.colour, look.dust * .5)

    # -- basic shapes
    def box(self, x0, x1, y0, y1, z0, z1, look, bevel=0.006, mirror=False, m=None, **k):
        for s in ((1, -1) if mirror else (1,)):
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1)
            for v in bm.verts:
                v.co = Vector((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
                if m:
                    v.co = m @ v.co
                v.co.y *= s
            self.add(bm, look, bevel=min(bevel, .45 * min(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))), **k)

    def hull(self, pts, look, bevel=0.006, mirror=False, **k):
        """Prism: the lower half of the points and the upper half, both in the same order."""
        for s in ((1, -1) if mirror else (1,)):
            bm = bmesh.new()
            v = [bm.verts.new((p[0], s * p[1], p[2])) for p in pts]
            n = len(pts) // 2
            bm.faces.new(v[:n])
            bm.faces.new(v[n:])
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((v[i], v[j], v[n + j], v[n + i]))
            self.add(bm, look, bevel=bevel, **k)

    def plate(self, poly, plane, a, b, look, bevel=0.003, mirror=False, holes=(), **k):
        """Outline in a plane ("xz", "yz" or "xy") with thickness from a to b along the third axis; holes: more outlines."""
        for s in ((1, -1) if mirror else (1,)):
            def pt(p, d):
                return Vector((p[0], s * d, p[1])) if plane == "xz" else Vector((d, s * p[0], p[1])) if plane == "yz" else Vector((p[0], s * p[1], d))
            bm = bmesh.new()
            rings = [[bm.verts.new(pt(p, a)) for p in q] for q in (poly, *holes)]
            es = [bm.edges.new((r[i], r[(i + 1) % len(r)])) for r in rings for i in range(len(r))]
            if holes:
                bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=True, edges=es)
            else:
                bm.faces.new(rings[0])
            q = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
            d = pt((0, 0), b) - pt((0, 0), a)
            bmesh.ops.translate(bm, verts=[g for g in q["geom"] if isinstance(g, bmesh.types.BMVert)], vec=d)
            self.add(bm, look, bevel=bevel, **k)

    def tube(self, pts, r, look, sides=12, mirror=False, closed=False, cap=True, sharp=50, **k):
        for s in ((1, -1) if mirror else (1,)):
            bm = bmesh.new()
            Q = [Vector((p[0], s * p[1], p[2])) for p in pts]
            rs = r if isinstance(r, (list, tuple)) else [r] * len(Q)
            rings, up, n = [], None, len(Q)
            for i, p in enumerate(Q):
                nx, pv = (Q[(i + 1) % n], Q[i - 1]) if closed else (Q[min(i + 1, n - 1)], Q[max(i - 1, 0)])
                t = ((nx - p).normalized() + (p - pv).normalized()).normalized()
                a = (up - t * up.dot(t)).normalized() if up else t.orthogonal().normalized()
                up = a
                b = t.cross(a)
                rings.append([bm.verts.new(p + (a * math.cos(2 * math.pi * j / sides) + b * math.sin(2 * math.pi * j / sides)) * rs[i]) for j in range(sides)])
            if closed:
                # the frame may come back turned: join with the nearest offset
                off = min(range(sides), key=lambda o: sum((rings[-1][j].co - rings[0][(j + o) % sides].co).length for j in range(sides)))
                rings.append([rings[0][(j + off) % sides] for j in range(sides)])
            for A, B in zip(rings, rings[1:]):
                for j in range(sides):
                    bm.faces.new((A[j], A[(j + 1) % sides], B[(j + 1) % sides], B[j]))
            if cap and not closed:
                bm.faces.new(rings[0])
                bm.faces.new(rings[-1])
            self.add(bm, look, sharp=sharp, **k)

    def lathe(self, prof, look, m=Matrix(), sides=32, sharp=35, mirror=False, **k):
        """Profile (radius, along) turned around the local Y axis, then moved by m."""
        for s in ((1, -1) if mirror else (1,)):
            bm = bmesh.new()
            rings = []
            for r, y in prof:
                if r < 1e-4:
                    rings.append([bm.verts.new(m @ Vector((0, y, 0)))])
                else:
                    rings.append([bm.verts.new(m @ Vector((r * math.cos(2 * math.pi * j / sides), y, r * math.sin(2 * math.pi * j / sides)))) for j in range(sides)])
            for A, B in zip(rings, rings[1:]):
                for j in range(sides):
                    i = (j + 1) % sides
                    f = list(dict.fromkeys([A[j % len(A)], A[i % len(A)], B[i % len(B)], B[j % len(B)]]))
                    if len(f) > 2:
                        bm.faces.new(f)
            if s < 0:
                for v in bm.verts:
                    v.co.y *= -1
            self.add(bm, look, sharp=sharp, **k)

    def ball(self, c, r, look, scale=(1, 1, 1), mirror=False, seg=20):
        for s in ((1, -1) if mirror else (1,)):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg * 2 // 3, radius=1)
            for v in bm.verts:
                v.co = Vector((c[0] + v.co.x * r * scale[0], s * (c[1] + v.co.y * r * scale[1]), c[2] + v.co.z * r * scale[2]))
            self.add(bm, look, sharp=80)

    def skin(self, rows, look, **k):
        """sheet through rows of points"""
        bm = bmesh.new()
        v = [[bm.verts.new(p) for p in r] for r in rows]
        for A, B in zip(v, v[1:]):
            for i in range(len(A) - 1):
                bm.faces.new((A[i], A[i + 1], B[i + 1], B[i]))
        self.add(bm, look, **k)

    def bolt(self, at, axis, look=ZINC, r=.007, h=.005):
        """hexagon head with washer"""
        q = Vector(axis).to_track_quat("Y", "Z").to_matrix().to_4x4()
        self.lathe([(r * 1.5, 0), (r * 1.5, h * .3), (r, h * .3), (r, h), (0, h)], look, Matrix.Translation(at) @ q, 6)

    def picture(self, corners, key, look=ATLASL, sub=None, nu=1, nv=1):
        """Corners: lower left, lower right, upper right, upper left as seen from the front; key: region of the atlas or (u0, v0, u1, v1)."""
        u0, v0, u1, v1 = region(key) if isinstance(key, str) else key
        if sub:
            u0, v0, u1, v1 = u0 + (u1 - u0) * sub[0], v0 + (v1 - v0) * sub[1], u0 + (u1 - u0) * sub[2], v0 + (v1 - v0) * sub[3]
        me = bpy.data.meshes.new(self.name)
        c = [Vector(p) for p in corners]
        vs, uv, fs = [], [], []
        for j in range(nv + 1):
            for i in range(nu + 1):
                a, b = i / nu, j / nv
                vs.append((c[0] * (1 - a) + c[1] * a) * (1 - b) + (c[3] * (1 - a) + c[2] * a) * b)
                uv.append((u0 + (u1 - u0) * a, v0 + (v1 - v0) * b))
        for j in range(nv):
            for i in range(nu):
                k = j * (nu + 1) + i
                fs.append((k, k + 1, k + nu + 2, k + nu + 1))
        me.from_pydata(vs, [], fs)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        self._paint(me, look, lambda co, n: (0, 0))
        for p in me.polygons:
            for li in p.loop_indices:
                me.uv_layers["UVMap"].data[li].uv = uv[me.loops[li].vertex_index]
        self.obs.append(ob)
        return ob

    def disc(self, c, axis, r, key, look=ATLASL, bulge=0.0, sides=28, up=(0, 0, 1)):
        """round picture (lamp), bulging forward"""
        u0, v0, u1, v1 = region(key)
        ax = Vector(axis).normalized()
        right = Vector(up).cross(ax).normalized()
        upv = ax.cross(right)
        bm = bmesh.new()
        lay = bm.loops.layers.uv.new("t")
        rows = []
        for q in (0, .45, .75, 1):
            n = 1 if q == 0 else sides
            rows.append([(bm.verts.new(Vector(c) + (right * math.cos(2 * math.pi * k / sides) + upv * math.sin(2 * math.pi * k / sides)) * r * q + ax * bulge * (1 - q * q)),
                          (q * math.cos(2 * math.pi * k / sides), q * math.sin(2 * math.pi * k / sides))) for k in range(n)])
        for A, B in zip(rows, rows[1:]):
            for k in range(sides):
                f = list(dict.fromkeys([A[k % len(A)], A[(k + 1) % len(A)], B[(k + 1) % len(B)], B[k]]))
                fc = bm.faces.new([x[0] for x in f])
                for lp, x in zip(fc.loops, f):
                    lp[lay].uv = ((u0 + u1) / 2 + (u1 - u0) / 2 * x[1][0], (v0 + v1) / 2 + (v1 - v0) / 2 * x[1][1])
        table = {}
        bm.normal_update()
        for f in bm.faces:
            if f.normal.dot(ax) < 0:
                f.normal_flip()
        for f in bm.faces:
            for lp in f.loops:
                table[tuple(round(x, 5) for x in lp.vert.co)] = tuple(lp[lay].uv)
        self.add(bm, look, sharp=80, recalc=False, uv=lambda co, n: table[tuple(round(x, 5) for x in co)])

    # -- joined, dusted, occluded, exported
    def finish(self, at=(0, 0, 0), ao=.35, dusty=None, floor=.30):
        for x in bpy.context.selected_objects:
            x.select_set(False)
        for ob in self.obs:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = self.obs[0]
        bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = ob.data.name = "SM_Jeep_" + self.name
        me = ob.data
        col = me.color_attributes["Col"]
        nm = [Vector(x.vector) for x in me.corner_normals]
        for lp in me.loops:
            c = col.data[lp.index].color
            d = 0.0 if c[3] <= 0 else (dusty(me.vertices[lp.vertex_index].co, nm[lp.index]) if dusty else .15) * c[3] * 2
            col.data[lp.index].color = (c[0], c[1], c[2], max(0.0, min(1.0, d)))
        if ao and "--noao" not in ARGS:
            bake(ob, ao, floor)
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.color_attributes.render_color_index = 0
        for x in bpy.context.selected_objects:
            x.select_set(False)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + ".fbx"), use_selection=True, axis_forward="X", axis_up="Z", bake_space_transform=True,
                                 mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, apply_unit_scale=True, colors_type="LINEAR")
        print("PART", ob.name, "tris", sum(len(p.vertices) - 2 for p in me.polygons), [m.name for m in me.materials], "at", at)
        ob.location = at
        return ob


def bake(ob, dist, floor):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 48
    sc.render.bake.target = "VERTEX_COLORS"
    sc.world = sc.world or bpy.data.worlds.new("W")
    sc.world.light_settings.distance = dist
    was = {o: o.hide_render for o in bpy.data.objects}
    for o in bpy.data.objects:
        o.hide_render = o is not ob
    me = ob.data
    a = me.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = me.color_attributes["AO"]
    me.color_attributes.render_color_index = me.color_attributes.find("AO")
    for x in bpy.context.selected_objects:
        x.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type="AO")
    col, a = me.color_attributes["Col"], me.color_attributes["AO"]
    skip = {i for i, m in enumerate(me.materials) if m.name in ("M_JeepGlass", "M_JeepMirror")}
    for p in me.polygons:
        for li in p.loop_indices:
            if p.material_index in skip:
                continue
            k = max(floor, min(1.0, floor + (1.06 - floor) * a.data[li].color[0]))
            q = col.data[li].color
            col.data[li].color = (q[0] * k, q[1] * k, q[2] * k, q[3])
    me.color_attributes.remove(me.color_attributes["AO"])
    for o, h in was.items():
        o.hide_render = h


def bend(pts, r=.08, n=5):
    """rounds the corners of a line like a tube bender"""
    P_ = [Vector(p) for p in pts]
    out = [P_[0]]
    for a, b, c in zip(P_, P_[1:], P_[2:]):
        u, v = (a - b), (c - b)
        ang = u.angle(v)
        if math.pi - ang < rad(4):
            out.append(b)
            continue
        d = min(r / math.tan(ang / 2), .45 * u.length, .45 * v.length)
        s, e = b + u.normalized() * d, b + v.normalized() * d
        out += [(s * (1 - t) + b * t) * (1 - t) + (b * (1 - t) + e * t) * t for t in (i / n for i in range(n + 1))]
    out.append(P_[-1])
    return [tuple(p) for p in out]


def rrect(cx, cy, w, h, r, n=4):
    """outline of a rounded rectangle"""
    out = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n + 1):
            a = rad(a0 + 90 * i / n)
            out.append((cx + sx * (w / 2 - r) + r * math.cos(a), cy + sy * (h / 2 - r) + r * math.sin(a)))
    return out


def sstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


T = Matrix.Translation
RX = Matrix.Rotation(rad(-90), 4, "Z")      # lathe axis Y -> +X
UPM = Matrix.Rotation(rad(90), 4, "X")      # lathe axis Y -> +Z
R = 0.38                       # wheel
AX, TY, HUB = 1.22, 0.78, -0.30
GROUND = -0.68
W = 0.64                       # half width of the tub


def want(name):
    return ONLY is None or name in ONLY


def body_dust(co, n):
    """dust: the lower half, behind the wheels, everything that lies flat"""
    low = 1 - sstep(-0.12, 0.34, co.z)
    wheel = max(0.0, 1 - min(math.hypot(co.x - x, co.z - HUB) for x in (AX - .25, -AX - .25)) / .75)
    flat = max(0.0, n.z) * .17
    outside = 1 if abs(co.y) > .56 or co.x > 1.5 or co.x < -1.6 or co.z < -.1 else .45
    v = (.47 * low + .46 * wheel * (abs(co.y) > .5) + flat + .09) * outside
    return v + .10 * noise.noise(co * 3.1)


# ------------------------------------------------------------------ body ---
DX, DY, DZ = 0.335, 0.32, 0.485                        # middle of the two dials
SW, TILT = Vector((0.17, DY, 0.50)), rad(24)           # steering wheel
WS0, WS1 = Vector((0.50, 0, 0.50)), Vector((0.29, 0, 1.09))     # foot and top of the windscreen


def bonnet_z(x, y):
    """top of the bonnet: falls to the front, crowned, a soft bulge in the middle"""
    t = (x - .585) / 1.0
    w = .605 - .125 * t
    z = .508 - .062 * t + .020 * (1 - (y / w) ** 2)
    z += .020 * sstep(.26, .17, abs(y)) * sstep(.62, .74, x) * sstep(1.50, 1.30, x)
    return z


def build_body():
    b = Part("Body")
    # ---- frame, floor, drive train
    b.box(-1.70, 1.66, .30, .39, -.235, -.135, BLACK, .008, mirror=True, grid=.4, seg=1)
    for x in (-1.45, -.55, .35, 1.42):
        b.box(x - .04, x + .04, -.31, .31, -.225, -.145, BLACK, .008)
    b.hull([(-.28, -.15, -.31), (.52, -.13, -.31), (.52, .13, -.31), (-.28, .15, -.31), (-.34, -.2, -.12), (.56, -.2, -.12), (.56, .2, -.12), (-.34, .2, -.12)], BLACK, .03)
    b.tube([(.95, 0, -.22), (.5, .05, -.23)], .024, ZINC, 10)
    b.tube([(-.3, .05, -.23), (-1.05, .06, -.27)], .026, ZINC, 10)
    b.tube(bend([(.75, -.22, -.18), (.2, -.27, -.24), (-.75, -.27, -.24), (-1.15, -.42, -.18), (-1.74, -.42, -.20)], .12), .022, ZINC, 10)
    b.lathe([(0, -.24), (.055, -.23), (.062, -.2), (.062, .2), (.055, .23), (0, .24)], ZINC, T((-.45, -.27, -.24)) @ RX, 16)
    b.box(-1.66, .60, -W + .01, W - .01, -.13, -.105, BLACK, 0, grid=.22)
    b.box(-.52, .42, -.60, -.17, -.105, -.094, CARPET, .004, grid=.1)
    b.box(-.52, .42, .17, .60, -.105, -.094, CARPET, .004, grid=.1)
    # tunnel between the seats
    b.hull([(-.60, -.13, -.11), (.42, -.15, -.11), (.42, .15, -.11), (-.60, .13, -.11), (-.60, -.085, -.02), (.42, -.10, .03), (.42, .10, .03), (-.60, .085, -.02)], CARPET, .02, grid=.12)

    # ---- tub: outer skin with a rolled upper edge, door cut-outs, rear wheel arches
    arch = [(-AX + .47 * math.cos(a), -.175 + .455 * math.sin(a)) for a in (math.pi * k / 14 for k in range(15))]
    arch = [(x, max(z, -.13)) for x, z in arch]
    top = [(-1.675, .44), (-.52, .44), (-.475, .425), (-.44, .38), (-.40, .20), (-.365, .125), (-.29, .085), (.27, .085), (.345, .125), (.38, .19), (.45, .44), (.475, .485), (.51, .50), (.60, .50)]
    prof = [(-1.675, -.13)] + arch[::-1] + [(.60, -.13)] + top[::-1]
    b.plate(prof, "xz", W, W - .022, PAINT, .004, mirror=True, grid=.115, seg=1)
    lip = bend([(x, W - .010, z + .003) for x, z in top], .03, 3)
    b.tube(lip, .0125, PAINT, 6, mirror=True)
    # pressed swage line and the sill, both as raised strips with soft edges
    b.box(-1.66, -.50, W - .004, W + .006, .275, .30, PAINT, .005, mirror=True, grid=.12)
    b.box(-.66, .60, W - .004, W + .010, -.135, -.075, PAINT, .008, mirror=True, grid=.12)
    # inner wheel houses, painted, and the bed
    b.box(-1.66, -.62, .43, W - .022, -.105, .285, PAINT_IN, .03, mirror=True, grid=.2)
    b.box(-1.655, -.62, -.43, .43, -.105, -.095, BLACK, .003, grid=.14)
    for k in range(7):
        b.box(-1.62, -.66, -.36 + .12 * k - .012, -.36 + .12 * k + .012, -.096, -.088, BLACK, .003)
    # rear corners and tail gate with gaps, hinges and latch
    b.box(-1.690, -1.660, .47, W, -.13, .44, PAINT, .010, mirror=True, grid=.08)
    b.box(-1.690, -1.664, -.462, .462, -.075, .425, PAINT, .010, grid=.08)
    b.plate(rrect(0, .20, .74, .30, .04), "yz", -1.694, -1.688, PAINT, .004, grid=.08)
    b.box(-1.688, -1.660, -.47, .47, -.13, -.085, PAINT, .006, grid=.1)
    b.box(-1.672, -1.655, -.47, .47, -.10, .43, BLACK, 0)
    b.tube([(-1.675, -.46, .432), (-1.675, .46, .432)], .0125, PAINT, 8)
    for z in (.03, .32):
        b.box(-1.704, -1.688, .40, .55, z - .024, z + .024, BLACK, .004)
        b.tube([(-1.704, .467, z - .032), (-1.704, .467, z + .032)], .011, BLACK, 10)
        for y in (.425, .515, .54):
            b.bolt((-1.704, y, z), (-1, 0, 0), BLACK, .006)
    b.box(-1.712, -1.690, -.53, -.40, .33, .375, BLACK, .006)
    b.tube([(-1.715, -.42, .352), (-1.73, -.44, .352), (-1.73, -.51, .352)], .008, STEEL, 8)

    # ---- bonnet: one shell, closed to the sides; gap to the fixed sides below it
    rows = []
    for i in range(19):
        t = i / 18
        x = .592 + (1.592 - .592) * t
        w = .605 - .125 * t
        dive = max(0.0, (x - 1.49) / .102) ** 2.4 * .055
        side = []
        for a in range(6):                              # round shoulder, radius 6.5 cm
            q = rad(90 * a / 5)
            side.append((w - .055 + .055 * math.cos(q), -.055 + .055 * math.sin(q)))
        half = [(w + .004, -.15), (w + .003, -.10)] + side + [(w - .055 - (w - .055) * k / 7, 0) for k in range(1, 8)]
        row = []
        for y, dz in half:
            z = bonnet_z(x, min(y, w - .02)) + dz - dive
            row.append((x, y, z))
        rows.append(row + [(p[0], -p[1], p[2]) for p in row[-2::-1]])
    b.skin(rows, PAINT, sharp=50)
    # sides under the bonnet, with louvres
    def flank(t, z):
        return (.595 + .995 * t, .602 - .125 * t, z)
    for s in (1, -1):
        b.skin([[(p[0], s * p[1], p[2]) for p in (flank(t / 10, -.05 + (.402 - .062 * t / 10) * k / 4) for k in range(5))] for t in range(11)], PAINT, solid=.006)
        # rubber latch, bonnet hinge, rest bumper
        lx = 1.36
        yy = .605 - .125 * (lx - .592)
        b.box(lx - .020, lx + .020, yy + .002, yy + .014, .285, .345, RUBBER, .005, m=None) if s > 0 else b.box(lx - .020, lx + .020, -yy - .014, -yy - .002, .285, .345, RUBBER, .005)
        b.box(lx - .026, lx + .026, s * yy if s > 0 else -yy - .012, s * yy + .012 if s > 0 else -yy, .355, .372, BLACK, .004)
        b.box(lx - .026, lx + .026, s * yy if s > 0 else -yy - .012, s * yy + .012 if s > 0 else -yy, .255, .272, BLACK, .004)
        y0 = s * .40
        b.box(.555, .655, y0 - .024, y0 + .024, bonnet_z(.62, .4) + .001, bonnet_z(.62, .4) + .009, BLACK, .003)
        b.tube([(.592, y0 - .028, bonnet_z(.6, .4) + .010), (.592, y0 + .028, bonnet_z(.6, .4) + .010)], .009, BLACK, 10)
        for x in (.57, .625, .643):
            b.bolt((x, y0, bonnet_z(.62, .4) + .009), (0, 0, 1), BLACK, .005, .004)
        z0 = bonnet_z(1.18, .33)
        b.lathe([(.016, 0), (.016, .012), (.011, .020), (0, .022)], RUBBER, T((1.18, s * .33, z0 - .002)) @ UPM, 12)
    # footman loop where the windscreen is strapped down, washer nozzles
    z0 = bonnet_z(1.32, 0)
    b.box(1.300, 1.345, -.045, .045, z0 - .003, z0 + .004, BLACK, .002)
    b.tube(bend([(1.322, -.032, z0), (1.322, -.028, z0 + .022), (1.322, .028, z0 + .022), (1.322, .032, z0)], .012), .004, BLACK, 8)
    for y in (-.2, .2):
        b.box(.645, .665, y - .008, y + .008, bonnet_z(.65, y) - .002, bonnet_z(.65, y) + .010, PLASTIC, .003)
    # cowl with air intake
    b.box(.455, .588, -.632, .632, .43, .507, PAINT, .014, grid=.1)
    b.plate(rrect(.535, 0, .055, .56, .02), "xy", .5065, .509, PLASTIC, .001)
    for k in range(19):
        b.box(.512, .558, -.255 + .0283 * k - .0035, -.255 + .0283 * k + .0035, .509, .514, PLASTIC, 0)
    # bulkhead and toe board
    b.box(.560, .592, -.605, .605, -.12, .445, PAINT_IN.with_(dust=.8), .004, grid=.16)
    b.hull([(.40, -.60, -.104), (.56, -.60, -.104), (.56, .60, -.104), (.40, .60, -.104), (.548, -.60, .055), (.56, -.60, .055), (.56, .60, .055), (.548, .60, .055)], CARPET, .003, grid=.16)
    # ---- grille: painted shell with real slots, black mesh behind
    def g_top(y):
        w = .478
        return bonnet_z(1.592, y) - .055 - (max(0.0, abs(y) - (w - .07)) / .07) ** 2 * .055
    out = [(y, g_top(y)) for y in (-.478 + .956 * k / 24 for k in range(25))]
    out = [(-.482, -.02)] + out + [(.482, -.02)]
    holes = [rrect(0, .075 + .066 * k, .50, .040, .019, 5) for k in range(5)]
    b.plate(out[::-1], "yz", 1.596, 1.622, PAINT, .004, holes=holes)
    b.picture([(1.588, -.29, .03), (1.588, .29, .03), (1.588, .29, .39), (1.588, -.29, .39)], "mesh", ATLASL.with_(rough=.6))
    b.box(1.45, 1.584, -.44, .44, .0, .36, BLACK.with_(colour=(.004, .004, .004)), 0)
    for y in (-.385, .385):
        m = T((1.618, y, .245)) @ RX
        b.lathe([(.126, 0), (.126, .010), (.120, .016), (.108, .018), (.103, .010), (.100, .000)], STEEL, m, 36)
        b.lathe([(.103, .010), (.102, -.03), (.0, -.05)], BLACK, m, 24)
        for k in range(4):
            a = rad(45 + 90 * k)
            b.bolt((1.634, y + .114 * math.cos(a), .245 + .114 * math.sin(a)), (1, 0, 0), STEEL, .004, .002)
        b.lathe([(.047, 0), (.047, .012), (.040, .018), (.038, .010)], STEEL, T((1.618, y, .072)) @ RX, 24)

    # ---- wings
    def sweep(path, sect, look, mirror=True, **k):
        """section (y, dz) along a side view path; dz points away from the wheel"""
        q = [Vector((x, z)) for x, z in path]
        rows_ = []
        for i, p in enumerate(q):
            d = (q[min(i + 1, len(q) - 1)] - q[max(i - 1, 0)]).normalized()
            n = Vector((-d.y, d.x))
            if n.y < -.5:
                n = -n
            rows_.append([(p.x + n.x * dz, y, p.y + n.y * dz) for y, dz in sect])
        for s in ((1, -1) if mirror else (1,)):
            b.skin([[(p[0], s * p[1], p[2]) for p in r] for r in rows_], look, sharp=45, **k)

    front = [(.625, -.13), (.70, .02), (.80, .17), (.90, .265), (1.0, .318), (1.10, .345), (1.25, .352), (1.40, .348), (1.52, .335), (1.62, .305), (1.695, .255), (1.735, .19), (1.75, .12)]
    front = [tuple(p) for p in _spline(front, 2)]
    crown = [(.46, .006), (.55, .006), (.66, .005), (.76, .002), (.815, -.003), (.838, -.011), (.847, -.025), (.848, -.045)]
    sweep(front, crown, PAINT, solid=.005)
    apron = [p for p in front if p[0] > .95]
    b.plate([(.95, .02), (1.60, .02), (1.70, .09)] + apron[::-1], "xz", .462, .470, PAINT, .002, mirror=True, grid=.14, seg=1)
    flare = [(.838, -.006), (.862, -.004), (.900, -.010), (.924, -.020), (.934, -.034), (.935, -.056), (.926, -.058)]
    sweep(front, flare, PLASTIC, solid=.005)
    rear = [(-AX + .555 * math.cos(a) * (1.0 if math.cos(a) > 0 else .96), -.185 + .53 * math.sin(a) ** .82) for a in (math.pi * (.03 + .94 * k / 24) for k in range(25))]
    rflare = [(W - .004, .020), (W + .012, .012), (.70, .006), (.80, .002), (.88, -.004), (.92, -.014), (.934, -.030), (.935, -.054), (.926, -.056)]
    sweep(rear, rflare, PLASTIC, solid=.005)
    for path, ys in ((front[3:-3:4], .85), (rear[3:-3:4], .664)):
        for x, z in path:
            for s in (1, -1):
                c = AX if x > 0 else -AX
                n = Vector((x - c, 0, z + .185)).normalized()
                b.bolt((x + n.x * .004, s * ys, z + n.z * .004), n, ZINC, .0055, .004)
    # inner arch in front, step, mud flaps
    b.box(.64, 1.60, .455, .475, -.13, .335, BLACK, 0, mirror=True, grid=.2)
    b.tube(bend([(.52, .60, -.16), (.52, .735, -.185), (-.62, .735, -.185), (-.62, .60, -.16)], .07), .021, BLACK, 12, mirror=True)
    for k in range(9):
        b.box(-.40 + .075 * k, -.36 + .075 * k, .705, .765, -.166, -.160, RUBBER, 0, mirror=True)
    for x in (-.62 - .0, ):
        b.box(-1.80, -1.788, .66, .90, -.42, -.06, RUBBER, .003, mirror=True, grid=.1)

    # ---- front bumper with winch, shackles, plate
    b.plate(rrect(0, -.055, 1.56, .135, .02), "yz", 1.755, 1.785, BLACK, .006, grid=.3, seg=1, holes=[rrect(0, -.045, .26, .055, .02, 3)] + [rrect(s * .60, -.055, .10, .03, .014, 3) for s in (1, -1)])
    b.box(1.68, 1.770, -.76, .76, .004, .0145, BLACK, .004, grid=.2)
    b.box(1.68, 1.770, -.76, .76, -.124, -.114, BLACK, .004, grid=.2)
    b.box(1.58, 1.72, .30, .39, -.16, -.02, BLACK, mirror=True)
    b.lathe([(.034, -.13)] + [(.046 + .006 * (k % 2), -.125 + .25 * k / 26) for k in range(27)] + [(.034, .13)], ROPE.with_(colour=(.30, .30, .31), rough=.55), T((1.70, 0, .075)), 14, sharp=80)
    for s in (1, -1):
        b.lathe([(0, 0), (.068, 0), (.072, .006), (.072, .016), (.05, .022), (.05, .075), (.044, .085), (0, .085)], BLACK, T((1.70, s * .128, .075)) @ (Matrix() if s > 0 else Matrix.Scale(-1, 4, (0, 1, 0))), 24)
    b.box(1.655, 1.745, -.215, .215, .012, .024, BLACK, .004)
    for y in (-.115, .115):
        b.tube([(1.795, y, -.085), (1.795, y, -.005)], .011, STEEL, 10)
    for z in (-.075, -.015):
        b.tube([(1.795, -.10, z), (1.795, .10, z)], .011, STEEL, 10)
    b.tube(bend([(1.75, 0, .035), (1.80, .0, -.045), (1.83, .05, -.06), (1.80, .42, -.045)], .03), .006, ROPE.with_(colour=(.30, .30, .31), rough=.55), 8)
    b.tube(bend([(1.802, .42, -.045), (1.835, .44, -.045), (1.848, .48, -.045), (1.835, .52, -.045), (1.805, .515, -.045)], .02), .010, RED, 10)
    for s in (1, -1):
        y = s * .60
        b.box(1.78, 1.815, y - .009, y + .009, -.085, -.02, BLACK, .004)
        ring = [(1.812 + .035 * math.sin(a), y, -.075 - .032 * math.cos(a) - .018) for a in (rad(-150 + 300 * k / 14) for k in range(15))]
        b.tube([(1.803 + .0 * p[0] + (p[2] + .093) * 0 + .0, y + (p[0] - 1.812) * .9, p[2]) for p in ring], .0085, RED, 10)
        b.tube([(1.803, y - .034, -.055), (1.803, y + .034, -.055)], .008, ZINC, 8)
    b.box(1.788, 1.794, -.52, -.17, -.105, -.015, BLACK, .002)
    b.picture([(1.7955, -.510, -.1015), (1.7955, -.180, -.1015), (1.7955, -.180, -.019), (1.7955, -.510, -.019)], "plate", ATLASL.with_(rough=.4))
    # ---- rear bumper, lamps' housings, plate, spare wheel carrier
    b.box(-1.81, -1.74, -.76, .76, -.125, -.005, BLACK, .012, grid=.15)
    for s in (1, -1):
        b.hull([(-1.80, s * .70, -.125), (-1.62, s * .70, -.125), (-1.62, s * .80, -.125), (-1.77, s * .80, -.125), (-1.80, s * .70, -.005), (-1.62, s * .70, -.005), (-1.62, s * .80, -.005), (-1.77, s * .80, -.005)], BLACK, .012)
        b.tube([(-1.812, s * .50 - .03, -.07), (-1.845, s * .50 - .03, -.075), (-1.86, s * .50, -.078), (-1.845, s * .50 + .03, -.075), (-1.812, s * .50 + .03, -.07)], .010, RED, 10)
        b.box(-1.718, -1.690, s * .555 - .052, s * .555 + .052, .085, .300, PLASTIC, .010)
        b.box(-1.725, -1.69, s * .555 - .045, s * .555 + .045, .015, .072, PLASTIC, .006)
        # triangular reflector stays
        b.box(-1.700, -1.690, s * .555 - .03, s * .555 + .03, -.055, -.02, RED, .003)
    b.box(-1.745, -1.70, .115, .465, .005, .105, BLACK, .004)
    b.picture([(-1.7465, .455, .012), (-1.7465, .125, .012), (-1.7465, .125, .0945), (-1.7465, .455, .0945)], "plate", ATLASL.with_(rough=.4))
    b.tube([(-1.745, .18, .112), (-1.752, .40, .112)], .010, PLASTIC, 8)
    b.box(-1.79, -1.69, -.055, .055, .14, .30, BLACK, .01)
    b.lathe([(0, 0), (.095, 0), (.095, .012), (.03, .016), (.03, .05), (0, .05)], BLACK, T((-1.775, 0, .22)) @ Matrix.Rotation(rad(90), 4, "Z"), 20)
    b.tube(bend([(-1.70, .44, .06), (-1.76, .30, .08), (-1.77, .0, .16)], .05), .016, BLACK, 10)
    b.tube(bend([(-1.70, .44, .34), (-1.76, .30, .32), (-1.77, .0, .26)], .05), .016, BLACK, 10)

    # ---- windscreen frame: flat bars, rubber seal, hinges, wipers, mirror
    up = (WS1 - WS0).normalized()
    nrm = Vector((up.z, 0, -up.x))                 # forward, out of the glass
    def ws(y, h, d=0.0):
        return WS0 + Vector((0, y, 0)) + up * h + nrm * d
    H = (WS1 - WS0).length
    outer = [(-.605, .0), (.605, .0), (.598, .20), (.578, H - .05), (.560, H - .015), (.53, H), (-.53, H), (-.560, H - .015), (-.578, H - .05), (-.598, .20)]
    inner = [(-.560, .062), (.560, .062), (.553, .20), (.538, H - .070), (.525, H - .050), (.505, H - .042), (-.505, H - .042), (-.525, H - .050), (-.538, H - .070), (-.553, .20)]
    def frame(out_, in_, d0, d1, look, bev):
        bm = bmesh.new()
        n = len(out_)
        v = [[bm.verts.new(ws(y, h, d)) for y, h in q] for q, d in ((out_, d0), (out_, d1), (in_, d1), (in_, d0))]
        for a in range(4):
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((v[a][i], v[a][j], v[(a + 1) % 4][j], v[(a + 1) % 4][i]))
        b.add(bm, look, bevel=bev, grid=.12)
    frame(outer, inner, -.016, .016, BLACK, .006)
    seal = [(y * .985, h + (.008 if h < .1 else -.008)) for y, h in inner]
    frame(inner, seal, -.007, .009, RUBBER, .002)
    for s in (1, -1):
        b.box(.475, .565, s * .53 - .035, s * .53 + .035, .500, .512, BLACK, .003)
        b.tube([(.515, s * .53 - .04, .520), (.515, s * .53 + .04, .520)], .011, BLACK, 10)
        for x in (.49, .55):
            b.bolt((x, s * .53, .512), (0, 0, 1), ZINC, .006)
        # wiper: arm and blade on the outside, parked almost flat
        piv = Vector((0, .22 if s > 0 else -.34, .035))
        a0, a1 = ws(piv.y, .034, .022), ws(piv.y - .33, .105, .026)
        b.lathe([(.013, 0), (.013, .010), (.008, .016), (0, .016)], PLASTIC, T(ws(piv.y, .034, .014)) @ nrm.to_track_quat("Y", "Z").to_matrix().to_4x4(), 12)
        b.tube([a0, a0 + (a1 - a0) * .5 + nrm * .010, a1], [.0065, .005, .004], PLASTIC, 6)
        b.tube([ws(piv.y - .10, .083, .016), ws(piv.y - .53, .094, .016)], [.0055, .0055], RUBBER, 6)
    b.box(-.012, .012, -.115, .115, -.030, .030, PLASTIC, .009, m=T(ws(0, H - .105, -.075)) @ Matrix.Rotation(rad(-6), 4, "Y") @ Matrix.Rotation(rad(-14), 4, "Z"))
    mm = T(ws(0, H - .105, -.075)) @ Matrix.Rotation(rad(-6), 4, "Y") @ Matrix.Rotation(rad(-14), 4, "Z")
    b.picture([mm @ Vector(p) for p in ((-.0125, .108, -.024), (-.0125, -.108, -.024), (-.0125, -.108, .024), (-.0125, .108, .024))], (0, 0, 1, 1), MIRRORL)
    b.tube([ws(0, H - .03, -.012), ws(0, H - .08, -.06)], .006, PLASTIC, 8)

    # ---- roll cage: bent tubes, foot plates, foam, lamp bar
    hoop = bend([(-.72, .585, -.09), (-.72, .585, 1.13), (-.72, -.585, 1.13), (-.72, -.585, -.09)], .15, 7)
    b.tube(hoop, .028, BLACK, 14)
    b.tube(bend([(-.72, .53, 1.128), (WS1.x + .0, .53, WS1.z + .032), (.38, .53, WS1.z + .01)], .10), .024, BLACK, 14, mirror=True)
    b.tube([(-.62, .53, 1.123), (.12, .53, 1.128)], .036, SOFT, 14, mirror=True)
    b.tube([(-.72, -.36, 1.130), (-.72, .36, 1.130)], .040, SOFT, 14)
    b.tube(bend([(-.72, .575, 1.06), (-1.12, .575, .92), (-1.60, .575, .44), (-1.60, .575, .30)], .14, 6), .024, BLACK, 14, mirror=True)
    b.tube([(-.72, .57, .80), (-.72, -.57, .36)], .020, BLACK, 12)
    b.tube([(WS1.x - .003, -.53, WS1.z + .032), (WS1.x - .003, .53, WS1.z + .032)], .024, BLACK, 14)
    for s in (1, -1):
        for x, z in ((-.72, -.092), (-1.60, .288)):
            b.box(x - .05, x + .05, s * .58 - .045, s * .58 + .045, z, z + .010, BLACK, .003)
            for dx, dy in ((-.036, -.03), (.036, -.03), (-.036, .03), (.036, .03)):
                b.bolt((x + dx, s * .58 + dy, z + .010), (0, 0, 1), ZINC, .006)
        b.box(-.75, -.69, s * .555 - .004, s * .555 + .004, 1.04, 1.10, BLACK, .002)
    for y in (-.36, -.12, .12, .36):                                                          # lamps on the cage
        c = Vector((WS1.x + .028, y, WS1.z + .125))
        b.lathe([(0, -.050), (.030, -.048), (.055, -.030), (.070, -.004), (.0745, .012), (.0745, .022), (.068, .026), (.064, .020), (.062, .012)], BLACK, T(c) @ RX, 24)
        b.lathe([(.0745, .012), (.0765, .015), (.0765, .021), (.0745, .024)], STEEL, T(c) @ RX, 24)
        b.box(c.x - .030, c.x - .012, y - .017, y + .017, WS1.z + .040, WS1.z + .075, BLACK, .003)
        b.tube(bend([(c.x - .01, y - .079, c.z), (c.x - .012, y - .079, c.z - .072), (c.x - .012, y + .079, c.z - .072), (c.x - .01, y + .079, c.z)], .03), .005, BLACK, 6)
        b.tube([(c.x - .05, y, c.z - .01), (c.x - .06, y + .01, c.z - .06), (c.x - .045, y + .03, c.z - .088)], .0035, SOFT, 6)
    b.tube([(-.60, -.545, 1.10), (.27, -.555, 1.09)], .004, SOFT, 6)
    # third brake light and aerial
    b.tube(bend([(-.05 - 1.62, -.60, .44), (-1.67, -.60, .50), (-1.70, -.60, 1.65)], .02), [.007] + [.004] * 6 + [.0018], BLACK, 6)

    # ---- dashboard in body colour, padded top, instrument pod, switches, radio, vents
    face = [(.415, .262), (.392, .300), (.390, .432), (.384, .456), (.355, .466), (.345, .482), (.355, .498), (.40, .506), (.50, .502), (.50, .262)]
    metal = [face[0], face[1], face[2], face[3], (.47, .462), (.47, .262)]
    pad = [(.402, .452), (.360, .462), (.346, .480), (.356, .497), (.40, .505), (.500, .501), (.500, .452)]
    b.plate(metal, "xz", -.607, .607, PAINT_IN, .004, grid=.12)
    b.plate(_spline_closed(pad, 3), "xz", -.612, .612, PLASTIC.with_(rough=.7), 0, grid=.2)
    b.plate([(.42, .255), (.40, .262), (.46, .235), (.50, .235), (.50, .262)], "xz", -.60, .60, PLASTIC, .003)
    pod = rrect(DY, DZ, .372, .182, .045, 6)
    b.plate(pod, "yz", DX + .003, .43, PLASTIC, .006)
    b.plate(rrect(DY, DZ + .006, .392, .200, .055, 6), "yz", DX - .040, DX + .02, PLASTIC, .004, holes=[rrect(DY, DZ, .352, .166, .040, 6)])
    b.picture([(DX, DY + .16, DZ - .08), (DX, DY - .16, DZ - .08), (DX, DY - .16, DZ + .08), (DX, DY + .16, DZ + .08)], "dials", ATLASL.with_(rough=.35, metal=.35))
    for s in (1, -1):
        b.lathe([(.0725, .004), (.0725, -.006), (.0765, -.009), (.0800, -.006), (.0800, .004)], STEEL.with_(rough=.25), T((DX, DY + s * .08, DZ)) @ RX, 40)
    XF = .3895
    for i in range(2):                                                                       # small round instruments
        y = .035 - .0 - i * .092
        b.lathe([(.036, .006), (.036, -.006), (.039, -.008), (.042, -.005), (.042, .006)], STEEL.with_(rough=.25), T((XF, y, .395)) @ RX, 28)
        u0, v0, u1, v1 = region("small")
        b.picture([(XF - .002, y + .036, .359), (XF - .002, y - .036, .359), (XF - .002, y - .036, .431), (XF - .002, y + .036, .431)], (u0 + (u1 - u0) * (i * .5 + .02), v0, u0 + (u1 - u0) * (i * .5 + .48), v1), ATLASL.with_(metal=.35))
    b.box(XF - .004, XF + .01, -.118, .098, .266, .347, PLASTIC, .003)
    b.picture([(XF - .0045, .085, .270), (XF - .0045, -.105, .270), (XF - .0045, -.105, .341), (XF - .0045, .085, .341)], "radio", ATLASL.with_(metal=.25))
    for y in (.0655, -.0855):
        b.lathe([(.0135, 0), (.0135, -.012), (.011, -.016), (0, -.016)], PLASTIC, T((XF - .004, y - .0, .3055)) @ RX, 16)
    b.box(XF - .003, XF + .01, .138, .502, .272, .352, PLASTIC, .003)
    b.picture([(XF - .0035, .500, .277), (XF - .0035, .140, .277), (XF - .0035, .140, .349), (XF - .0035, .500, .349)], "switches", ATLASL.with_(rough=.6, metal=.15))
    for k in range(6):
        y = .500 - .360 * (43 + 85.3 * k) / 512
        up_ = k in (0, 4)
        b.lathe([(.0075, 0), (.0075, -.004), (.0045, -.005)], STEEL, T((XF - .003, y, .318)) @ RX, 10)
        b.tube([(XF - .005, y, .318), (XF - .022, y, .318 + (.009 if up_ else -.009))], [.0032, .0045], STEEL, 8)
    # glove box: lid with gap, latch, sticker; grab handle; round vents
    b.plate(rrect(-.365, .347, .355, .150, .018), "yz", XF - .001, XF + .012, BLACK.with_(colour=(.006, .006, .006)), 0)
    b.plate(rrect(-.365, .347, .343, .138, .014), "yz", XF - .009, XF + .008, PAINT_IN, .004, grid=.08)
    b.lathe([(.014, 0), (.014, -.006), (.010, -.009), (0, -.009)], STEEL, T((XF - .009, -.365, .395)) @ RX, 16)
    b.picture([(XF - .0097, -.40, .297), (XF - .0097, -.50, .297), (XF - .0097, -.50, .347), (XF - .0097, -.40, .347)], "label", ATLASL.with_(rough=.5))
    b.tube(bend([(.40, -.20, .497), (.340, -.20, .535), (.340, -.53, .535), (.40, -.53, .497)], .035), .0125, SOFT, 10)
    for y in (.565, -.575):
        b.lathe([(.030, .004), (.030, -.006), (.026, -.010), (.022, -.006), (.022, .004)], PLASTIC, T((XF, y, .395)) @ RX, 20)
        for k in range(-2, 3):
            b.box(XF - .004, XF + .004, y - .021, y + .021, .395 + k * .0085 - .0012, .395 + k * .0085 + .0012, PLASTIC, 0)
    # steering column with shroud, stalks, ignition
    axis = Vector((math.cos(TILT), 0, -math.sin(TILT)))
    b.lathe([(0, 0), (.030, 0), (.036, .015), (.040, .06), (.040, .17), (.030, .19)], PLASTIC, T(SW + axis * .035) @ axis.to_track_quat("Y", "Z").to_matrix().to_4x4(), 18)
    b.tube([SW + axis * .2, SW + axis * .50], .018, BLACK, 10)
    q = SW + axis * .075
    b.tube([q + Vector((0, .03, 0)), q + Vector((-.012, .115, .012)), q + Vector((-.016, .150, .016))], [.005, .0055, .008], PLASTIC, 8)
    b.tube([q + Vector((0, -.03, 0)), q + Vector((-.012, -.115, .012)), q + Vector((-.016, -.145, .014))], [.005, .0055, .008], PLASTIC, 8)
    # folded map and a hand radio on the passenger's side of the padding
    b.picture([(.375, -.13, .5085), (.375, -.33, .5075), (.485, -.30, .5055), (.485, -.10, .5075)], "map", ATLASL.with_(rough=.9, dust=0, colour=(.72, .68, .58)), sub=(0, 0, .5, 1))
    # pedals, levers
    for y, w in ((.17, .032), (.30, .038), (.42, .034)):
        b.tube([(.50, y, .16), (.40, y, -.02)], .009, BLACK, 8)
        b.box(-.006, .006, -w, w, -.042, .042, RUBBER, .004, m=T((.395, y, -.03)) @ Matrix.Rotation(rad(-28), 4, "Y"))
    b.lathe([(.055, 0), (.050, .012), (.034, .03), (.030, .04), (.022, .06), (.018, .075), (.010, .09)], SOFT, T((.10, .02, .010)) @ UPM, 16)
    b.tube(bend([(.10, .02, .07), (.085, .02, .20), (.035, .035, .285)], .1), .0075, STEEL, 10)
    b.lathe([(.008, -.02), (.017, -.012), (.023, .008), (.019, .026), (0, .032)], BLACK, T((.030, .037, .295)) @ Matrix.Rotation(rad(-12), 4, "Y") @ UPM, 18)
    b.tube([(-.02, -.055, .01), (-.045, -.055, .15)], .007, STEEL, 8)
    b.ball((-.047, -.055, .165), .019, BLACK, seg=14)
    b.tube(bend([(-.30, .0, -.01), (-.12, .0, .05), (-.02, .0, .135)], .08), .010, BLACK, 8)
    b.tube([(-.05, .0, .115), (.0, .0, .152)], .014, SOFT, 10)

    # ---- seats: cushion and back with bolsters, pleats, piping, belt
    for s in (1, -1):
        y0 = s * DY
        def cushion(co):
            u, v = (co.x + .20) / .25, (co.y - y0) / .225
            z = co.z
            if z > .06:
                z += .030 * sstep(.55, .85, abs(v)) - .016 * (1 - v * v) * (1 - u * u * .5) + .016 * sstep(.4, 1, u)
                if abs(v) < .62:
                    z -= .0065 * (1 - abs(math.sin((co.x + .45) / .062 * math.pi))) ** 3
            return (co.x, co.y, z)
        b.box(-.46, .05, y0 - .225, y0 + .225, .0, .125, CANVAS, .035, seg=3, grid=.052, warp=cushion, sharp=60, tint=lambda co: (1.12, 1.12, 1.10) if abs(co.y - y0) < .143 and co.x < .02 else (.34, .30, .28))
        b.tube(bend([(-.43, y0 - .150, .122), (.02, y0 - .150, .135), (.035, y0, .135), (.02, y0 + .150, .135), (-.43, y0 + .150, .122)], .04, 3), .0045, VINYL, 6)
        lean = T((-.44, 0, .10)) @ Matrix.Rotation(rad(-14), 4, "Y") @ T((.44, 0, -.10))
        def back(co):
            v, w = (co.y - y0) / (.225 - .035 * sstep(.35, .66, co.z)), (co.z - .10) / .56
            x, y = co.x, y0 + (co.y - y0) * (1 - .155 * sstep(.30, .66, co.z))
            if x > -.50:
                x += .038 * sstep(.55, .88, abs(v)) * sstep(.62, .45, co.z) - .012 * (1 - v * v) + .014 * math.exp(-((co.z - .24) / .09) ** 2)
                if abs(v) < .62:
                    x -= .0065 * (1 - abs(math.sin((co.z + .02) / .062 * math.pi))) ** 3
            return lean @ Vector((x, y, co.z))
        b.box(-.565, -.455, y0 - .225, y0 + .225, .06, .66, CANVAS, .035, seg=3, grid=.055, warp=back, sharp=60, tint=lambda co: (1.12, 1.12, 1.10) if abs(co.y - y0) < .135 and .10 < co.z < .60 else (.34, .30, .28))
        b.box(-.572, -.560, y0 - .165, y0 + .165, .12, .60, VINYL, .005, m=lean, grid=.1)
        b.tube([lean @ Vector((-.452 + (.012 if z < .5 else 0), y0 + yy, z)) for yy, z in ((-.140, .12), (-.140, .40), (-.120, .58), (-.08, .63), (.08, .63), (.120, .58), (.140, .40), (.140, .12))], .0045, VINYL, 6)
        b.box(-.555, -.470, y0 - .125, y0 + .125, .705, .875, CANVAS, .035, seg=3, warp=lambda co: lean @ Vector((co.x + .012 * (1 - ((co.y - y0) / .125) ** 2) * (co.x > -.51), co.y, co.z)), sharp=60)
        for yy in (-.05, .05):
            b.tube([lean @ Vector((-.512, y0 + yy, .63)), lean @ Vector((-.512, y0 + yy, .74))], .0065, STEEL, 8)
        b.box(-.43, .0, y0 - .175, y0 + .175, -.094, .015, BLACK, .008)
        for yy in (-.19, .19):
            b.box(-.46, .06, y0 + yy - .012, y0 + yy + .012, -.094, -.075, ZINC, .003)
        # belt from the cage over the shoulder of the seat to the buckle; the driver wears his (on the figure)
        if s < 0:
            b.tube([(-.70, y0 - .235, .93), (-.60, y0 - .19, .70), (-.485, y0 - .125, .55), (-.435, y0 - .0, .33), (-.39, y0 + .17, .13)], .0, WEB) if False else None
            path = _spline([(-.705, y0 - .240, .95), (-.625, y0 - .195, .72), (-.535, y0 - .150, .56), (-.450, y0 - .045, .345), (-.385, y0 + .150, .160)], 5)
            rows_ = []
            for i, p in enumerate(path):
                rows_.append([(p[0] + .004, p[1] - .010, p[2] - .021), (p[0], p[1] + .010, p[2] + .021)])
            b.skin(rows_, WEB, solid=.002)
        b.box(-.43, -.39, y0 - s * .235 - .012, y0 - s * .235 + .012, .06, .155, PLASTIC, .005)
        b.box(-.425, -.395, y0 - s * .235 - .009, y0 - s * .235 + .009, .153, .162, RED, .002)

    # ---- luggage: wooden box with straps, petrol can, rope, rolled canvas
    for k in range(3):
        z = -.085 + .078 * k
        b.box(-1.60, -1.24, -.345, -.330, z, z + .072, WOOD, .003, grid=.12)
        b.box(-1.60, -1.24, .130, .145, z, z + .072, WOOD, .003, grid=.12)
        b.box(-1.600, -1.585, -.330, .130, z, z + .072, WOOD, .003, grid=.12)
        b.box(-1.255, -1.240, -.330, .130, z, z + .072, WOOD, .003, grid=.12)
    for k in range(4):
        b.box(-1.61 + .096 * k, -1.61 + .096 * k + .090, -.35, .15, .152, .166, WOOD, .003, seg=1, grid=.2)
    for y in (-.22, .02):
        b.box(-1.618, -1.222, y - .016, y + .016, .1665, .1695, WEB, .001)
        b.box(-1.232, -1.229, y - .016, y + .016, -.08, .168, WEB, 0)
        b.box(-1.612, -1.609, y - .016, y + .016, -.08, .168, WEB, 0)
        b.box(-1.227, -1.220, y - .022, y + .022, .05, .085, STEEL, .002)
    # can: pressed cross on the sides, three handles
    b.box(-1.13, -.965, -.395, -.055, -.088, .335, OLIVE, .028, seg=2, grid=.11)
    for x, d in ((-.965, .006), (-1.13, -.006)):
        for a in (1, -1):
            b.tube([(x + d * .3, -.225 - .105 * a, .02), (x + d * .3, -.225 + .105 * a, .235)], .010, OLIVE, 8)
        b.plate([(q0, q1) for q0, q1 in rrect(-.225, .128, .27, .30, .02)], "yz", x - .002, x + .002, OLIVE, .001)
    for dx in (-.045, 0, .045):
        b.tube(bend([(-1.047 + dx, -.355, .325), (-1.047 + dx, -.335, .372), (-1.047 + dx, -.175, .372), (-1.047 + dx, -.155, .325)], .03), .0075, OLIVE, 8)
    b.lathe([(.030, 0), (.030, .022), (.034, .024), (.034, .040), (.026, .045), (0, .045)], OLIVE, T((-1.047, -.100, .325)) @ UPM, 18)
    # roll of canvas and coil of rope on the wheel house
    b.lathe([(0, -.235), (.03, -.232), (.034, -.226), (.05, -.232), (.066, -.222), (.074, -.20), (.076, 0), (.073, .20), (.066, .222), (.05, .232), (.034, .226), (.03, .232), (0, .235)], CANVAS.with_(colour=(.17, .17, .10)), T((-1.36, .515, .357)) @ RX, 20)
    for x in (-1.49, -1.23):
        b.lathe([(.0775, -.015), (.0790, -.013), (.0790, .013), (.0775, .015)], WEB, T((x, .515, .357)) @ RX, 20)
    coil = []
    for k in range(3 * 16):
        a = 2 * math.pi * k / 16
        rr = .088 + .014 * math.sin(k * .31) + .004 * math.sin(k * 1.7)
        coil.append((-1.05 + rr * 1.15 * math.cos(a), .515 + rr * .85 * math.sin(a) * .95, .298 + .0045 * k / 4 + .008 * math.sin(k * .9)))
    b.tube(coil, .0105, ROPE, 6)

    # ---- mirrors on arms
    for s in (1, -1):
        b.tube(bend([(.50, s * .625, .50), (.505, s * .66, .60), (.50, s * .78, .655)], .04), .0085, BLACK, 10)
        b.box(.488, .520, s * .600, s * .655, .478, .530, BLACK, .004)
        mm = T((.497, s * .800, .665)) @ Matrix.Rotation(rad(-12 * s if s > 0 else 20), 4, "Z") @ Matrix.Rotation(rad(-3), 4, "Y")
        b.box(-.004, .036, -.085, .085, -.062, .062, PLASTIC, .016, seg=3, m=mm)
        c = [mm @ Vector((-.0048, y, z)) for y, z in ((.074, -.051), (-.074, -.051), (-.074, .051), (.074, .051))]
        b.picture(c, (0, 0, 1, 1), MIRRORL)

    # ---- decals: along the bonnet's sides, compass on the sill in front of the rear wheels
    for s in (1, -1):
        l_, r_ = (.30, -.28) if s > 0 else (-.28, .30)
        yy = s * (W + .0014)
        b.picture([(l_, yy, -.066), (r_, yy, -.066), (r_, yy, .076), (l_, yy, .076)], "stripe", ATLASL.with_(rough=.35, dust=.8), nu=6, nv=2)
        l_, r_ = (-.545, -.695) if s > 0 else (-.695, -.545)
        yy = s * (W + .0012)
        b.picture([(l_, yy, .075), (r_, yy, .075), (r_, yy, .225), (l_, yy, .225)], "logo", ATLASL.with_(rough=.35))
    return b.finish(dusty=body_dust)


def _spline(pts, n):
    """Catmull-Rom through the points, n steps between two"""
    Q = [Vector(p) for p in pts]
    out = []
    for i in range(len(Q) - 1):
        p0, p1, p2, p3 = Q[max(i - 1, 0)], Q[i], Q[i + 1], Q[min(i + 2, len(Q) - 1)]
        for k in range(n):
            t = k / n
            out.append(.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    return out + [Q[-1]]


def _spline_closed(pts, n):
    q = [Vector(p) for p in pts]
    return [tuple(p) for i in range(len(q)) for p in _spline([q[i - 1], q[i], q[(i + 1) % len(q)], q[(i + 2) % len(q)]], n)[n:2 * n]]


MIRRORL = Look("M_JeepMirror", (1, 1, 1), .02, 1, 0)


def build_glass():
    """windscreen: UV runs over the pane, the material draws dust with the arcs of the wipers"""
    g = Part("Glass")
    up = (WS1 - WS0).normalized()
    H = (WS1 - WS0).length
    n = 6
    rows = [[WS0 + up * (.058 + (H - .098) * j / n) + Vector((0, y, 0)) for y in (-.556 + 1.112 * i / 10 for i in range(11))] for j in range(n + 1)]
    g.skin(rows, Look("M_JeepGlass", (1, 1, 1), .03, 0, 0), uv=lambda co, nn: ((.556 - co.y) / 1.112, ((co - WS0).dot(up) - .058) / (H - .098)))
    return g.finish(ao=0)


def build_lamps():
    l = Part("Lamps")
    head, dim = ATLASL.with_(rough=.06, metal=1.0), ATLASL.with_(rough=.10, metal=.25)
    for y in (-.385, .385):
        l.disc((1.619, y, .245), (1, 0, 0), .1015, "head", head, .020, 32)
        l.disc((1.622, y, .072), (1, 0, 0), .039, "amber", dim, .010, 20)
    for y in (-.36, -.12, .12, .36):
        l.disc((WS1.x + .048, y, WS1.z + .125), (1, 0, 0), .0655, "head", head.with_(metal=.55), .008, 24)
    for s in (1, -1):
        for z0, z1, k in ((.170, .292, "tail"), (.093, .165, "amber")):
            l.box(-1.728, -1.712, s * .555 - .044, s * .555 + .044, z0, z1, dim.with_(metal=.35), .006)
            ob = l.obs[-1]
            u0, v0, u1, v1 = region(k)
            for p in ob.data.polygons:
                for li in p.loop_indices:
                    c = ob.data.vertices[ob.data.loops[li].vertex_index].co
                    ob.data.uv_layers["UVMap"].data[li].uv = (u0 + (u1 - u0) * (c.y - s * .555 + .044) / .088, v0 + (v1 - v0) * (c.z - z0) / (z1 - z0))
        l.picture([(-1.7258, s * .555 + .038, .021), (-1.7258, s * .555 - .038, .021), (-1.7258, s * .555 - .038, .066), (-1.7258, s * .555 + .038, .066)], "white", dim.with_(metal=.1))
    return l.finish(ao=0)


# ------------------------------------------------------------------ wheel, outer side = +Y ---
def build_wheel():
    w = Part("Wheel")

    def side_uv(co, n):
        u0, v0, u1, v1 = region("tyre")
        k = -1 if co.y > 0 else 1
        return (u0 + u1) / 2 + k * co.x / .38 * (u1 - u0) / 2, (v0 + v1) / 2 + co.z / .38 * (v1 - v0) / 2
    tread = [(.349, -.120), (.355, -.108), (.357, 0.0), (.355, .108), (.349, .120)]
    w.lathe(tread, RUBBER, sides=44, sharp=60)
    wall = [(.349, .120), (.338, .1290), (.315, .1335), (.285, .1330), (.255, .1290), (.232, .1215), (.216, .113)]
    side = ATLASL.with_(rough=.82, metal=0)
    side.dust = 0
    for s in (1, -1):
        w.lathe([(r, s * y) for r, y in wall], side, sides=44, sharp=60, uv=side_uv)
    n = 24
    for k in range(n):                                                                         # staggered lugs with bevelled flanks
        a = 2 * math.pi * k / n
        for s in (1, -1):
            for y0, y1, da, sk, w0 in ((.004, .046, .0, .010, .030), (.054, .098, .5, .006, .031), (.100, .134, .02, .0, .030)):
                m = Matrix.Rotation(-(a + (da + (.25 if s > 0 else 0)) * 2 * math.pi / n), 4, "Y")
                top, lo = R + .001 - (.010 if y0 > .09 else 0), .345 if y0 < .09 else .325
                low = [(-w0 - .003, y0 - .002), (w0 + .003, y0 - .002), (w0 + .003 + sk, y1 + .002), (-w0 - .003 + sk, y1 + .002)]
                hi = [(-w0 + .003, y0 + .002), (w0 - .003, y0 + .002), (w0 - .003 + sk, y1 - .004), (-w0 + .003 + sk, y1 - .004)]
                pts = [m @ Vector((x, s * y, lo)) for x, y in low] + [m @ Vector((x, s * y, top)) for x, y in hi]
                w.hull([tuple(p) for p in pts], RUBBER, 0)
    # steel rim: flange, well, disc with real holes, hub
    w.lathe([(.224, .1185), (.230, .1180), (.232, .1130), (.224, .1100), (.214, .1085), (.206, .1000), (.203, .080), (.190, .070), (.186, .02), (.190, -.05), (.206, -.095), (.216, -.110), (.230, -.1180)], RIM, sides=32, solid=.004)
    disc = [(.187, .030), (.180, .046), (.165, .052)]
    w.lathe(disc, RIM, sides=36)
    bm = bmesh.new()
    rings = [[(r * math.cos(2 * math.pi * k / 36), r * math.sin(2 * math.pi * k / 36)) for k in range(36)] for r in (.165, .108)]
    holes = []
    for k in range(8):
        a = 2 * math.pi * (k + .5) / 8
        holes.append([(.1385 * math.cos(a) + (.017 * math.cos(b_)) * math.cos(a) - .0225 * math.sin(b_) * math.sin(a), .1385 * math.sin(a) + .017 * math.cos(b_) * math.sin(a) + .0225 * math.sin(b_) * math.cos(a)) for b_ in (2 * math.pi * j / 10 for j in range(10))])
    ring_v = [[bm.verts.new((x, .052, z)) for x, z in q] for q in (*rings, *holes)]
    es = [bm.edges.new((r[i], r[(i + 1) % len(r)])) for r in ring_v for i in range(len(r))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, edges=es)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().xz.length < .108 or any((f.calc_center_median().xz - Vector((.1385 * math.cos(a), .1385 * math.sin(a)))).length < .013 for a in (2 * math.pi * (k + .5) / 8 for k in range(8)))], context="FACES")
    w.add(bm, RIM, solid=.006)
    w.lathe([(.108, .052), (.100, .058), (.088, .060), (.070, .058), (.060, .050), (.060, .02)], RIM, sides=30)
    w.lathe([(0, .098), (.030, .098), (.036, .094), (.038, .082), (.045, .078), (.047, .060), (.052, .056), (.060, .050)], BLACK, sides=26)
    for k in range(5):
        a = 2 * math.pi * k / 5
        w.lathe([(0, .078), (.006, .078), (.0105, .073), (.0105, .055), (.014, .053)], STEEL, T((.0800 * math.cos(a), 0, .0800 * math.sin(a))), 6)
    w.lathe([(0, .100), (.012, .100), (.012, .097)], RED, sides=6)
    w.tube([(.196, .070, .02), (.190, .100, .02)], .004, BLACK, 6)
    w.lathe([(.188, -.02), (.155, -.02), (.155, -.06), (.05, -.065), (.05, .02)], ZINC.with_(colour=(.12, .09, .07), rough=.7), sides=30)       # brake drum

    def dusty(co, n):
        r = math.hypot(co.x, co.z)
        return (.55 if .335 < r < .368 else .27 if r >= .368 else .33) + .12 * noise.noise(co * 6)
    return w.finish(ao=.12, dusty=dusty, floor=.35)


def build_axle():
    ax = Part("Axle")                                                                          # origin in the middle between the hubs
    ax.tube([(0, y, 0) for y in (-.70, -.4, -.1, .02, .22, .4, .70)], [.040, .038, .052, .075, .052, .038, .040], BLACK, 14)
    ax.ball((0, .10, 0), .125, BLACK, (.95, .85, 1), seg=22)
    ax.lathe([(.088, 0), (.088, .012), (.075, .022), (0, .030)], BLACK, T((.090, .10, 0)) @ RX, 20)
    for k in range(10):
        a = 2 * math.pi * k / 10
        ax.bolt((.100, .10 + .080 * math.cos(a), .080 * math.sin(a)), (1, 0, 0), ZINC, .006)
    for s in (1, -1):
        ax.lathe([(0, -.03), (.12, -.03), (.13, -.02), (.13, .02), (0, .03)], ZINC.with_(colour=(.10, .08, .07), rough=.7), T((0, s * .66, 0)), 22)
        ax.box(-.05, .05, s * .50 - .035, s * .50 + .035, .036, .050, BLACK, .004)
        ax.tube([(-.03, s * .42, .02), (-.10, s * .36, .30)], .019, RED, 12)                  # damper
        ax.tube([(-.02, s * .42, -.02), (-.035, s * .42, .05)], .026, RED, 12)
    ax.tube([(.09, -.60, -.01), (.09, .60, -.01)], .012, ZINC, 8)
    return ax.finish(dusty=lambda co, n: .55 + .2 * noise.noise(co * 5))


def build_spring():
    sp = Part("Spring")                                                                        # 1 m tall, scaled by the rig
    sp.tube([(.055 * math.cos(t * .42), .055 * math.sin(t * .42), t / 90) for t in range(91)], .0085, RED, 6)
    sp.tube([(0, 0, 0), (0, 0, .55)], .024, BLACK, 10)
    sp.tube([(0, 0, .5), (0, 0, 1)], .015, STEEL, 8)
    return sp.finish(ao=.08, dusty=lambda co, n: .30)


# ------------------------------------------------------------------ steering wheel, turns around its own X axis ---
def build_steering():
    st = Part("Steering")
    n = 72
    ring, r = [], []
    for k in range(n):
        a = 2 * math.pi * k / n
        ring.append((0, .185 * math.cos(a), .185 * math.sin(a)))
        r.append(.0148 + .0011 * math.cos(k * 2 * math.pi / 4))                               # finger grips
    grip = Look("M_JeepParts", (.034, .024, .018), .48, dust=.5)
    st.tube(ring, r, grip, 10, closed=True)
    st.tube([(p[0] - .0, p[1] * (.185 - .0149) / .185, p[2] * (.185 - .0149) / .185) for p in ring[::2]], .0016, ROPE, 5, closed=True)
    for a in (0, 180, 270):
        c, s_ = math.cos(rad(a)), math.sin(rad(a))
        q = lambda x, d, e: (x, d * c - e * s_, d * s_ + e * c)      # noqa: E731
        for e in (-.011, .011):
            st.tube([q(.022, .040, e * 1.3), q(.010, .11, e * .9), q(.002, .176, e)], .0042, STEEL.with_(rough=.28), 8)
        st.skin([[q(.0215, .04, -.012), q(.0215, .04, .012)], [q(.0095, .11, -.009), q(.0095, .11, .009)], [q(.002, .176, -.010), q(.002, .176, .010)]], STEEL.with_(rough=.28), solid=.003)
    st.lathe([(0, .045), (.044, .045), (.050, .035), (.050, .010), (.046, .002), (.034, -.006), (.030, -.012), (0, -.014)], PLASTIC, RX, 28)
    st.disc((-.0148, 0, 0), (-1, 0, 0), .026, "logo", ATLASL.with_(rough=.3), .001, 24)
    for k in range(6):
        a = 2 * math.pi * k / 6 + .3
        st.bolt((.0005, .040 * math.cos(a), .040 * math.sin(a)), (-1, 0, 0), STEEL, .0032, .003)
    return st.finish(ao=.08, dusty=lambda co, n: .06, floor=.45)


def build_needle():
    nd = Part("Needle")                                                                        # points up, turns around X
    hot = Look("M_JeepParts", (.85, .16, .03), .5, dust=0)
    nd.hull([(0, -.0026, -.014), (0, .0026, -.014), (.0015, .0026, -.014), (.0015, -.0026, -.014), (0, -.0009, .058), (0, .0009, .058), (.0015, .0009, .058), (.0015, -.0009, .058)], hot, 0)
    nd.lathe([(0, -.006), (.0085, -.005), (.0100, 0), (0, 0)], PLASTIC, RX, 16)
    return nd.finish(ao=0)


# ------------------------------------------------------------------ driver ---
SKIN = Look("M_JeepParts", (.44, .245, .150), .52, dust=.05)
SHIRT = Look("M_JeepFabric", (.105, .185, .290), .9, dust=.35)
TROUSERS = Look("M_JeepFabric", (.200, .165, .115), .9, dust=.6)
BOOT = Look("M_JeepParts", (.085, .046, .025), .6)
GLOVE = Look("M_JeepParts", (.215, .125, .060), .62, dust=.4)
HAT = Look("M_JeepFabric", (.47, .385, .245), .9, dust=.3)
HAIR = Look("M_JeepParts", (.045, .028, .018), .7, dust=0)


def organic(part, prims, voxel, tris, folds=(), smooth=6):
    """One skin over capsules (a, b, ra, rb, look) and ellipsoids (centre, radii, look): remeshed, smoothed, thinned out. Each face takes the
    look of the nearest shape. folds: (centre, radius, direction, wave, depth) of wrinkles in cloth."""
    bm = bmesh.new()
    for p in prims:
        t = bmesh.new()
        if len(p) == 5:
            a, b_, ra, rb, _ = p
            a, b_ = Vector(a), Vector(b_)
            q = (b_ - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
            bmesh.ops.create_uvsphere(t, u_segments=20, v_segments=16, radius=1)
            L = (b_ - a).length
            for v in t.verts:
                top = v.co.z > 0
                v.co = a + q @ Vector((v.co.x * (rb if top else ra), v.co.y * (rb if top else ra), v.co.z * (rb if top else ra) + (L if top else 0)))
        else:
            c, r_, _ = p
            bmesh.ops.create_uvsphere(t, u_segments=24, v_segments=16, radius=1)
            for v in t.verts:
                v.co = Vector(c) + Vector((v.co.x * r_[0], v.co.y * r_[1], v.co.z * r_[2]))
        me = bpy.data.meshes.new("t")
        t.to_mesh(me)
        t.free()
        bm.from_mesh(me)
    me = bpy.data.meshes.new(part.name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(part.name, me)
    bpy.context.collection.objects.link(ob)
    m = ob.modifiers.new("r", "REMESH")
    m.mode, m.voxel_size = "VOXEL", voxel
    m = ob.modifiers.new("s", "SMOOTH")
    m.factor, m.iterations = .5, smooth
    Part._apply(ob)
    me = ob.data
    for v in me.vertices:
        for c, r_, d, wave, depth in folds:
            q = v.co - Vector(c)
            f = max(0.0, 1 - q.length / r_)
            if f:
                s = q.dot(Vector(d).normalized()) / wave + 1.6 * noise.noise(v.co * 9)
                v.co += v.normal * depth * f * (abs(math.sin(s * math.pi)) - .5)
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio = min(1.0, tris / max(1, sum(len(p.vertices) - 2 for p in me.polygons)))
    Part._apply(ob)
    me = ob.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    looks = [p[-1] for p in prims]

    def dist(p, co):
        if len(p) == 5:
            a, b_ = Vector(p[0]), Vector(p[1])
            t = max(0, min(1, (co - a).dot(b_ - a) / max((b_ - a).length_squared, 1e-9)))
            return (co - a.lerp(b_, t)).length - (p[2] + (p[3] - p[2]) * t)
        q = co - Vector(p[0])
        return (Vector((q.x / p[1][0], q.y / p[1][1], q.z / p[1][2])).length - 1) * min(p[1])
    mats = list(dict.fromkeys(l.mat for l in looks))
    Part._paint(me, looks[0], None)
    me.materials.clear()
    for x in mats:
        me.materials.append(MATS[x])
    col, sf = me.color_attributes["Col"], me.uv_layers["Surface"]
    for f in me.polygons:
        l = looks[min(range(len(prims)), key=lambda i: dist(prims[i], f.center))]
        f.material_index = mats.index(l.mat)
        for li in f.loop_indices:
            col.data[li].color = (*l.colour, l.dust * .5)
            sf.data[li].uv = (l.rough, l.metal)
    part.obs.append(ob)
    return ob


SHOULDER = Vector((-.300, DY + .185, .565))           # left one; UJeepRig has the same numbers
UPPER, FORE = .285, .255


def build_driver():
    d = Part("Driver")
    y = DY
    pr = [((-.275, y, .125), (.135, .165, .105), TROUSERS), ((-.300, y, .27), (.118, .150, .13), SHIRT), ((-.315, y, .42), (.120, .165, .15), SHIRT),
          ((-.315, y, .53), (.105, .165, .085), SHIRT), ((-.315, y - .10, .575), (-.315, y + .10, .575), .062, .062, SHIRT), ((-.305, y, .60), (-.296, y, .655), .062, .056, SHIRT),
          ((-.245, y, .30), (.085, .115, .10), SHIRT)]
    for s in (1, -1):
        pr += [((-.315, y + s * .10, .575), (-.300, y + s * .185, .562), .062, .066, SHIRT),
               ((-.23, y + s * .085, .140), (.125, y + s * .115, .235), .088, .066, TROUSERS), ((.125, y + s * .115, .235), (.300, y + s * .105, -.005), .062, .048, TROUSERS),
               ((.30, y + s * .105, -.005), (.315, y + s * .105, -.030), .056, .054, TROUSERS)]
    organic(d, pr, .010, 4000, [((-.24, y, .22), .16, (0, .25, 1), .034, .009), ((-.28, y + .17, .53), .13, (.4, -1, .5), .030, .007), ((-.28, y - .17, .53), .13, (.4, 1, .5), .030, .007),
                                ((.11, y + .115, .24), .14, (1, 0, -.5), .030, .007), ((.11, y - .115, .24), .14, (1, 0, -.5), .030, .007), ((.29, y + .105, .03), .10, (.2, 0, 1), .024, .008), ((.29, y - .105, .03), .10, (.2, 0, 1), .024, .008)], 4)
    for s in (1, -1):
        organic(d, [((.310, y + s * .105, -.02), (.325, y + s * .105, -.055), .047, .046, BOOT), ((.335, y + s * .105, -.055), (.42, y + s * .107, -.045), .044, .042, BOOT), ((.42, y + s * .107, -.045), (.47, y + s * .108, -.030), .042, .034, BOOT)], .008, 420)
    # head: skull, jaw, cheeks, nose, ears, chin beard; neck in the collar
    h = Vector((-.262, y, .800))
    at = lambda a, b_, c: tuple(h + Vector((a, b_, c)))      # noqa: E731
    pr = [((-.300, y, .62), (-.278, y, .74), .055, .052, SKIN), (at(-.014, 0, .030), (.096, .074, .092), SKIN), (at(.022, 0, -.030), (.068, .056, .080), SKIN), (at(.050, 0, -.072), (.030, .030, .026), SKIN),
          (at(.076, 0, -.004), at(.098, 0, -.030), .008, .0135, SKIN), (at(.080, 0, -.052), (.012, .024, .010), SKIN), (at(.070, 0, .022), (.018, .048, .012), SKIN),
          (at(-.045, 0, .005), (.068, .073, .080), HAIR)]
    for s in (1, -1):
        pr += [(at(-.012, s * .076, -.006), (.020, .009, .030), SKIN), (at(.055, s * .034, -.026), (.026, .022, .024), SKIN)]
    organic(d, pr, .0055, 1900, smooth=4)
    # collar, sunglasses with temples, belt across the chest
    d.lathe([(.062, .0), (.074, .012), (.078, .032), (.070, .040), (.064, .034)], SHIRT, T((-.297, y, .632)) @ Matrix.Rotation(rad(-9), 4, "Y") @ UPM, 22)
    dark = Look("M_JeepParts", (.008, .008, .009), .12, dust=0)
    for s in (1, -1):
        d.box(-.004, .004, -.026, .026, -.019, .019, dark, .004, m=T(at(.0835, s * .032, .004)) @ Matrix.Rotation(rad(-s * 16), 4, "Z"), seg=3)
        d.tube([at(.078, s * .056, .012), at(.02, s * .076, .012), at(-.02, s * .080, .004)], .003, dark, 6)
    d.tube([at(.088, .010, .010), at(.088, -.010, .010)], .003, dark, 6)
    # hat: pinched crown, brim curled up at the sides
    bm = bmesh.new()
    rows = []
    prof = [(.0, .118), (.030, .118), (.058, .116), (.078, .104), (.086, .080), (.092, .040), (.096, .006), (.100, .0), (.125, -.002), (.150, -.003), (.172, -.002), (.186, .002), (.187, -.002), (.150, -.007), (.100, -.006)]
    for r_, z in prof:
        row = []
        for k in range(36):
            a = 2 * math.pi * k / 36
            x_, y_ = r_ * 1.10 * math.cos(a), r_ * .96 * math.sin(a)
            zz = z
            if r_ > .099:
                e = (r_ - .099) / .088
                zz += e * e * (.050 * abs(math.sin(a)) ** 2.5 - .020 * math.cos(a) ** 2)
            elif z > .07:
                zz -= .022 * math.exp(-(y_ / .020) ** 2) * sstep(-.09, .02, x_ + .02)
                y_ *= 1 - .20 * sstep(.0, .09, x_) * (z - .07) / .05
            row.append(bm.verts.new(Vector(at(-.004, 0, .052)) + Matrix.Rotation(rad(5), 3, "Y") @ Vector((x_, y_, zz))))
        rows.append(row)
    for A, B in zip(rows, rows[1:]):
        for k in range(36):
            j = (k + 1) % 36
            if (A[k].co - A[j].co).length < 1e-6:
                if k == 0:
                    pass
                bm.faces.new((A[k], B[j], B[k])) if (B[k].co - B[j].co).length > 1e-6 else None
            else:
                bm.faces.new((A[k], A[j], B[j], B[k]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    d.add(bm, HAT, sharp=70, solid=.004)
    band = Matrix.Translation(at(-.004, 0, .052)) @ Matrix.Rotation(rad(5), 4, "Y") @ Matrix.Diagonal((1.10, .96, 1, 1))
    d.lathe([(.0965, .006), (.0975, .008), (.0950, .030), (.0935, .031)], WEB.with_(colour=(.05, .03, .02)), band @ UPM, 36)
    path = _spline([(-.40, y + .235, .60), (-.325, y + .150, .645), (-.225, y + .080, .555), (-.178, y - .01, .42), (-.165, y - .09, .28), (-.215, y - .175, .150)], 5)
    d.skin([[Vector(p) + Vector((.004, -.012, -.019)), Vector(p) + Vector((.004, .012, .019))] for p in path], WEB, solid=.002)
    return d.finish(ao=.12, dusty=lambda co, n: .10 + .35 * (1 - sstep(-.05, .2, co.z)), floor=.30)


def build_arms():
    """left arm; the right one is its mirror picture. Hand: origin on the rim, X along the steering column, Y along the rim (up), Z away from the
    hub. Forearm: origin at the wrist, elbow at -X. Upper arm: origin at the shoulder, elbow at +X."""
    h = Part("Hand")
    pr = [((-.082, -.006, .014), (-.040, .0, .030), .026, .028, GLOVE), ((-.040, -.020, .034), (-.004, -.022, .040), .021, .014, GLOVE), ((-.040, .012, .032), (-.004, .020, .040), .021, .014, GLOVE), ((-.040, -.004, .034), (-.004, 0, .041), .021, .014, GLOVE)]
    for k, yy in enumerate((-.033, -.011, .011, .033)):
        e = (.90, 1.0, 1.04, .98)[k]
        c = [(-.004, yy, .038), (.024 * e, yy * 1.02, .030), (.031 * e, yy * 1.03, .004), (.018, yy * 1.02, -.018)]
        r = (.0100, .0092, .0085, .0080)
        pr += [(c[i], c[i + 1], r[i], r[i + 1], GLOVE) for i in range(3)]
    pr += [((-.052, .012, .022), (-.034, .034, .012), .017, .012, GLOVE), ((-.034, .034, .012), (-.026, .060, -.002), .0115, .0095, GLOVE)]
    organic(h, pr, .0038, 1700, smooth=3)
    h.lathe([(.025, 0), (.028, .003), (.0295, .026), (.0275, .029), (.024, .026)], GLOVE.with_(colour=(.17, .095, .045)), T((-.066, -.005, .017)) @ Matrix.Rotation(rad(90), 4, "Z") @ Matrix.Rotation(rad(12), 4, "X"), 18, solid=.003)
    hand = h.finish(ao=.04, dusty=lambda co, n: .10, floor=.35)

    f = Part("Forearm")
    organic(f, [((.0, 0, 0), (-.08, 0, 0), .0255, .031, SKIN), ((-.08, 0, 0), (-.17, 0, -.002), .034, .041, SKIN), ((-.17, 0, -.002), (-FORE, 0, 0), .042, .046, SKIN), ((-.175, 0, 0), (-FORE, 0, 0), .050, .054, SHIRT)], .0065, 800, [((-.22, 0, 0), .07, (1, .3, 0), .022, .006)], 3)
    f.lathe([(.047, 0), (.054, .004), (.0555, .024), (.050, .028)], SHIRT, T((-.158, 0, 0)) @ Matrix.Rotation(rad(90), 4, "Z"), 18)
    fore = f.finish(ao=.05, dusty=lambda co, n: .10, floor=.4)

    u = Part("UpperArm")
    organic(u, [((0, 0, 0), (.10, 0, 0), .068, .061, SHIRT), ((.10, 0, 0), (UPPER, 0, 0), .061, .054, SHIRT)], .009, 700, [((.06, 0, 0), .11, (1, .4, .2), .035, .007), ((UPPER, 0, 0), .10, (1, -.3, .2), .026, .007)], 3)
    up = u.finish(ao=.06, dusty=lambda co, n: .10, floor=.4)
    return hand, fore, up


# ------------------------------------------------------------------ course props, origin on the ground ---
def build_props():
    low = lambda co, n: .75 * (1 - sstep(.0, 1.2, co.z)) + .15 + .15 * noise.noise(co * 2)      # noqa: E731
    beam = Look("M_JeepWood", (.72, .66, .58), .85)
    q = Part("Gate")
    for s in (1, -1):
        for a, b_, r in (((0, 7.2, -1.0), (.02, 7.18, 5.7), .155), ((-1.5, 7.2, -.6), (0, 7.2, 3.2), .085), ((1.5, 7.2, -.6), (0, 7.2, 3.2), .085)):
            pts = [Vector(a).lerp(Vector(b_), k / 8) + Vector((.012 * math.sin(k * 1.9 + s), .012 * math.cos(k * 2.3), 0)) for k in range(9)]
            q.tube([(p.x, s * p.y, p.z) for p in pts], [r * (1.06 - .012 * k) for k in range(9)], beam, 14, uv=None)
        for z in (5.35, 3.75):                                                                   # rope lashings
            for k in range(5):
                q.lathe([(.158, -.013), (.176, 0), (.158, .013)], ROPE, T((.01, s * 7.18, z - .06 + .028 * k)) @ UPM @ Matrix.Rotation(rad(6 * (k % 2)), 4, "X"), 14)
        # stones around the foot of the post
        rnd = random.Random(int(5 + s))
        for k in range(9):
            a = 2 * math.pi * k / 9
            q.ball((.33 * math.cos(a), s * 7.2 + .33 * math.sin(a), .03), .13 + .06 * rnd.random(), Look("M_JeepParts", (.23, .19, .15), .9), (1, .8 + .3 * rnd.random(), .7), seg=9)
        # tension cables of the banner
        for z in (3.95, 5.15):
            q.tube([(0, s * 3.05, z), (0, s * 7.1, z + (.05 if z < 4 else .10))], .012, ZINC, 6)
    q.tube([(0, -7.65 + 15.3 * k / 10, 5.35 + .02 * math.sin(k)) for k in range(11)], .125, beam, 14)
    q.tube([(0, -7.35 + 14.7 * k / 10, 3.70 + .015 * math.sin(k * 2)) for k in range(11)], .065, beam, 12)
    paint = Look("M_JeepSigns", (1, 1, 1), .75, 0, 0)

    def cloth(sx):
        ob = q.picture([(sx * .05, -sx * -3.0 * -1, 3.82), (sx * .05, sx * 3.0, 3.82), (sx * .05, sx * 3.0, 5.28), (sx * .05, -sx * 3.0, 5.28)], (0, .75, 1, 1), paint, nu=24, nv=6)
        for v in ob.data.vertices:                                                               # banner of canvas, slack between its eyes
            v.co.x += .06 * math.sin(v.co.y * 1.9 + v.co.z) * math.sin((v.co.y + 3) / 6 * math.pi)
            v.co.z -= .05 * abs(math.sin((v.co.y + 3) / 1.2 * math.pi)) * (1 if v.co.z > 4.5 else -.6) * (abs(v.co.z - 4.55) / .73)
    cloth(1)
    cloth(-1)
    q.finish((0, 30, 0), ao=.5, dusty=low)

    t = Part("TyreStack")
    for i in range(3):
        m = T((.03 * (i % 2), .025 * i, .118 + .232 * i)) @ Matrix.Rotation(rad((2, -3, 2)[i]), 4, "X") @ UPM
        look = Look("M_JeepParts", (.50, .485, .43), .75) if i == 1 else RUBBER
        t.lathe([(.205, -.095), (.225, -.112), (.30, -.120), (.345, -.112), (.362, -.095), (.366, 0), (.362, .095), (.345, .112), (.30, .120), (.225, .112), (.205, .095), (.25, .06), (.26, 0), (.25, -.06), (.205, -.095)], look, m, 20)
        for k in range(22):
            a = 2 * math.pi * k / 22
            for y0, y1, o in ((-.106, -.01, 0), (.01, .106, .5)):
                mm = m @ Matrix.Rotation(a + o * 2 * math.pi / 22, 4, "Y")
                t.box(-.036, .036, y0, y1, .355, .379, look, 0, m=mm)
    t.finish((0, 35, 0), ao=.25, dusty=lambda co, n: .55 * (1 - sstep(0, .5, co.z)) + .45 * max(0, n.z) + .1)

    a = Part("Arrow")                                                                            # read from -X, points to the right (-Y)
    for s in (1, -1):
        a.tube([(.055, s * .8, -.5), (.055 + .02 * s, s * .8, .6), (.055, s * .8 + .01, 1.80)], [.052, .049, .046], beam, 12)
        for z in (.95, 1.50):
            a.bolt((-.035, s * .8, z), (-1, 0, 0), ZINC, .016, .012)
    for k in range(3):                                                                           # three boards
        z = .765 + .312 * k
        a.box(-.030, .002, -1.0 + .012 * (k % 2), 1.0 - .008 * k, z, z + .304, beam, .005, grid=.4)
        for sx in (-1,):
            zz0, zz1 = .5 + .25 * k / 3, .5 + .25 * (k + 1) / 3
            a.picture([(-.0308, .985, z + .003), (-.0308, -.985, z + .003), (-.0308, -.985, z + .301), (-.0308, .985, z + .301)], (0.005, zz0 + .002, .495, zz1 - .002), paint)
    a.finish((0, 38, 0), dusty=low)


# ------------------------------------------------------------------ build, preview ---
obs = {}
for name, fn in (("Body", build_body), ("Glass", build_glass), ("Lamps", build_lamps), ("Wheel", build_wheel), ("Axle", build_axle), ("Spring", build_spring),
                 ("Steering", build_steering), ("Needle", build_needle), ("Driver", build_driver), ("Arms", build_arms), ("Props", build_props)):
    if want(name):
        obs[name] = fn()
for k, v in sorted(STAT.items(), key=lambda q: -q[1])[:45]:
    print("STAT", k, v, open(__file__, encoding="utf-8").read().splitlines()[k - 1].strip()[:110])
print("steering at", tuple(SW), "tilt deg", math.degrees(TILT), "dials", DX, DY, DZ, "+-0.08, shoulder", tuple(SHOULDER), "arm", UPPER, FORE)


def pose_arms():
    """the same as UJeepRig::PoseArms"""
    hand, fore, upper = obs["Arms"]
    axis = Vector((math.cos(TILT), 0, -math.sin(TILT)))
    vup = Vector((math.sin(TILT), 0, math.cos(TILT)))
    th = rad(68)
    out = Vector((0, 1, 0)) * math.sin(th) + vup * math.cos(th)
    along = (vup - out * vup.dot(out)).normalized()
    m = Matrix((axis, along, out)).transposed()
    grip = SW + out * .185
    hand.matrix_world = Matrix.Translation(grip) @ m.to_4x4()
    wrist = grip + m @ Vector((-.080, -.006, .014))
    d = wrist - SHOULDER
    L = min(d.length, UPPER + FORE - .002)
    c = (UPPER ** 2 + L ** 2 - FORE ** 2) / (2 * UPPER * L)
    pole = Vector((-.15, .45, -1))
    pole = (pole - d.normalized() * pole.dot(d.normalized())).normalized()
    elbow = SHOULDER + d.normalized() * UPPER * c + pole * UPPER * math.sqrt(max(0, 1 - c * c))
    print("arm reach", round(d.length, 3), "elbow", [round(v, 3) for v in elbow])
    upper.matrix_world = Matrix.Translation(SHOULDER) @ (elbow - SHOULDER).to_track_quat("X", "Z").to_matrix().to_4x4()
    fore.matrix_world = Matrix.Translation(wrist) @ (wrist - elbow).to_track_quat("X", "Z").to_matrix().to_4x4()
    for o in (hand, fore, upper):
        q = o.copy()
        bpy.context.collection.objects.link(q)
        q.matrix_world = Matrix.Translation((0, 2 * DY, 0)) @ Matrix.Scale(-1, 4, (0, 1, 0)) @ o.matrix_world


if RENDER:
    def put(src_, loc, rot=(0, 0, 0), scale=(1, 1, 1)):
        o = src_.copy()
        bpy.context.collection.objects.link(o)
        o.location, o.rotation_euler, o.scale = loc, rot, scale
    if "Wheel" in obs:
        wheel = obs["Wheel"]
        wheel.location = (AX, TY, HUB)
        put(wheel, (-AX, TY, HUB))
        put(wheel, (AX, -TY, HUB), (0, 0, math.pi))
        put(wheel, (-AX, -TY, HUB), (0, 0, math.pi))
        put(wheel, (-1.90, 0, .22), (0, 0, math.pi / 2))
    if "Axle" in obs:
        obs["Axle"].location = (AX, 0, HUB)
        put(obs["Axle"], (-AX, 0, HUB))
    if "Spring" in obs:
        obs["Spring"].location = (0, 0, -50)
    if "Steering" in obs:
        obs["Steering"].location, obs["Steering"].rotation_euler = SW, (0, TILT, 0)
    if "Needle" in obs:
        obs["Needle"].location = (.332, .40, .485)
        put(obs["Needle"], (.332, .24, .485), (rad(60), 0, 0))
    if "Arms" in obs:
        pose_arms()
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, GROUND))
    for m in bpy.data.materials:                                                                # the game does not draw the back of a face: magenta here
        if m.use_nodes and m.name.startswith("M_Jeep") and m.name not in ("M_JeepGlass", "M_JeepSigns"):
            nt = m.node_tree
            o = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            was = o.inputs[0].links[0].from_socket
            g, e, x = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeMixShader")
            e.inputs[0].default_value = (1, 0, 1, 1)
            nt.links.new(g.outputs["Backfacing"], x.inputs[0])
            nt.links.new(was, x.inputs[1])
            nt.links.new(e.outputs[0], x.inputs[2])
            nt.links.new(x.outputs[0], o.inputs[0])
    gm = bpy.data.materials.new("G")
    gm.use_nodes = True
    next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (.30, .21, .12, 1)
    bpy.context.object.data.materials.append(gm)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.rotation_euler, sun.data.angle = 4, (.75, .25, .8), .01
    bpy.context.collection.objects.link(sun)
    world = bpy.context.scene.world or bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    # sky brighter at the horizon, so that paint and glass have something to reflect
    tc, sp_, rp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sp_.inputs[0])
    nt.links.new(sp_.outputs[2], rp.inputs[0])
    nt.links.new(rp.outputs[0], bg.inputs[0])
    rp.color_ramp.elements[0].color, rp.color_ramp.elements[1].color = (.75, .80, .85, 1), (.16, .30, .60, 1)
    rp.color_ramp.elements[1].position = .5
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.collection.objects.link(cam)
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 40
    sc.cycles.use_denoising = True
    try:
        pf = bpy.context.preferences.addons["cycles"].preferences
        pf.compute_device_type = "OPTIX"
        pf.get_devices()
        for x in pf.devices:
            x.use = True
        sc.cycles.device = "GPU"
    except Exception as e:  # noqa: BLE001
        print("no GPU:", e)
    sc.render.resolution_x, sc.render.resolution_y = 1280, 800
    for name, loc, at, fov in (("front", (3.9, 2.7, .55), (.1, -.1, .05), 50), ("side", (.3, 5.6, .7), (0, 0, .15), 45), ("back", (-4.1, -2.5, 1.2), (-.2, 0, .1), 50), ("detail", (1.7, 2.6, .75), (.55, .4, .15), 45),
                               ("cockpit", (-.20, .32, .84), (.6, .30, .73), 80), ("dash", (-.20, .32, .84), (.35, .24, .52), 75), ("driver", (.95, 1.35, 1.0), (-.15, .32, .55), 45), ("rearin", (-1.9, 1.1, 1.7), (-.5, 0, .2), 60), ("props", (-14, 30, 3), (0, 32, 2), 70)):
        if VIEWS and name not in VIEWS:
            continue
        if "Driver" in obs:
            obs["Driver"].hide_render = name in ("cockpit", "dash")
        cam.location = loc
        cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam.data.angle = rad(fov)
        cam.data.clip_start = .02
        sc.render.filepath = os.path.join(OUT, f"preview_{name}.png")
        bpy.ops.render.render(write_still=True)
