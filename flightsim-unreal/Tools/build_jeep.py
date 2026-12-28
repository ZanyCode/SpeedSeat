"""Builds the jeep, and the props of its course in Blender and exports one FBX per part.

Run:  python Tools/make_jeep_textures.py
      python Tools/make_jeep_textures.py --wear      (after Blender: from its two pictures of the body)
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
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
    for name in ("M_JeepPaint", "M_JeepParts", "M_JeepFabric", "M_JeepAtlas", "M_JeepGlass", "M_JeepMirror", "M_JeepWood", "M_JeepSigns", "M_JeepSkin"):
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
            # film of dust and caked mud as in import_jeep.dusty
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
            t2, uv2 = N("ShaderNodeTexImage"), N("ShaderNodeUVMap")
            uv2.uv_map = "Mud"
            t2.image = bpy.data.images.load(os.path.join(OUT, "T_Jeep_Mud.png"), check_existing=True)
            t2.image.colorspace_settings.name = "Non-Color"
            nt.links.new(uv2.outputs[0], t2.inputs[0])
            ms = N("ShaderNodeSeparateColor")
            nt.links.new(t2.outputs[0], ms.inputs[0])
            step = lambda lo, hi, v: mth("MINIMUM", mth("MAXIMUM", mth("MULTIPLY", mth("SUBTRACT", v, lo), 1 / (hi - lo)), 0), 1)      # noqa: E731
            q_, p_ = mth("SUBTRACT", gs.outputs[0], .5), mth("SUBTRACT", gs.outputs[1], .5)
            film = mth("ADD", mth("MULTIPLY", vc.outputs[1], 1.1), mth("ADD", mth("MULTIPLY", p_, .5), mth("SUBTRACT", mth("MULTIPLY", ms.outputs[1], .55), .33)))
            film = mth("MULTIPLY", step(0, 1, film), .60)
            cake = mth("MULTIPLY", step(.34, .66, mth("ADD", ms.outputs[0], mth("MULTIPLY", q_, .34))), .94)
            cake = mth("MAXIMUM", cake, mth("MULTIPLY", step(.66, 1.02, mth("ADD", vc.outputs[1], mth("ADD", mth("MULTIPLY", p_, .55), mth("MULTIPLY", q_, .40)))), .8))
            d = mth("SUBTRACT", 1, mth("MULTIPLY", mth("SUBTRACT", 1, film), mth("SUBTRACT", 1, cake)))
            tone = N("ShaderNodeMix")
            tone.data_type = "RGBA"
            nt.links.new(mth("MULTIPLY", cake, .72), tone.inputs[0])
            tone.inputs[6].default_value, tone.inputs[7].default_value = (.310, .185, .108, 1), (.150, .078, .042, 1)
            mx = N("ShaderNodeMix")
            mx.data_type = "RGBA"
            nt.links.new(d, mx.inputs[0])
            nt.links.new(vc.outputs[0], mx.inputs[6])
            nt.links.new(tone.outputs[2], mx.inputs[7])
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


PAINT = Look("M_JeepPaint", (0.45, 0.118, 0.015), .32)
PAINT_IN = PAINT.with_(dust=.55)
BLACK = Look("M_JeepParts", (0.022, 0.022, 0.023), .42)                 # satin painted steel
PLASTIC = Look("M_JeepParts", (0.026, 0.026, 0.027), .62)
SOFT = Look("M_JeepParts", (0.020, 0.020, 0.021), .75, dust=.6)         # foam, rubber hoses
RUBBER = Look("M_JeepParts", (0.019, 0.0185, 0.018), .86, dust=1.25)
STEEL = Look("M_JeepParts", (0.50, 0.50, 0.49), .34, 1.0)
ZINC = Look("M_JeepParts", (0.36, 0.36, 0.35), .5, .9)
RIM = Look("M_JeepParts", (0.55, 0.54, 0.51), .60, .10)
RED = Look("M_JeepParts", (0.45, 0.035, 0.02), .38)
HOOK = Look("M_JeepParts", (0.23, 0.008, 0.006), .36, dust=.25)
FLAP = Look("M_JeepParts", (0.016, 0.0155, 0.015), .80, dust=.75)
GAP = Look("M_JeepParts", (0.004, 0.004, 0.004), .9, dust=.25)            # dark joint between two sheets
OLIVE = Look("M_JeepParts", (0.075, 0.085, 0.040), .5)
CARPET = Look("M_JeepParts", (0.062, 0.056, 0.048), .9, dust=1.1)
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
        if self.name in ("Body", "Lamps", "Axle", "Steering"):                                 # the car has 60 000 triangles in all: no second row on edges of a few mm
            seg = 1 if bevel <= .0065 else min(seg, 2)
            grid *= 1.0 if warp else 1.4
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
        if self.name == "Body":
            edges_of_paint(me)
        mud_and_light(me, self.name)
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
            if me.materials[p.material_index].name == "M_JeepPaint" and abs(p.center.y) > .55 and p.normal.y * math.copysign(1, p.center.y) > .7:
                k = max(k, .74)                                    # one hidden corner of a large sheet must not darken it as far as the next corner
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


def clip_x(poly, lo, hi):
    """the part of an outline between two upright lines"""
    for lim, sg in ((lo, 1), (hi, -1)):
        out = []
        for a, b in zip(poly, poly[1:] + poly[:1]):
            ia, ib = (a[0] - lim) * sg >= 0, (b[0] - lim) * sg >= 0
            if ia:
                out.append(a)
            if ia != ib:
                t = (lim - a[0]) / (b[0] - a[0])
                out.append((lim, a[1] + (b[1] - a[1]) * t))
        poly = [p for i, p in enumerate(out) if math.dist(p, out[i - 1]) > 1e-5]
    return poly


def even(pts, n):
    """n points with the same distance along a line"""
    at = [0.0]
    for a, b in zip(pts, pts[1:]):
        at.append(at[-1] + math.dist(a, b))
    out, j = [], 0
    for i in range(n):
        s = at[-1] * i / (n - 1)
        while j < len(pts) - 2 and at[j + 1] < s:
            j += 1
        t = (s - at[j]) / max(at[j + 1] - at[j], 1e-9)
        out.append(tuple(p + (q - p) * t for p, q in zip(pts[j], pts[j + 1])))
    return out


def edges_of_paint(me):
    """where sheets of paint end or fold sharply; second UV, v (paint is never metal): there the material chips"""
    mats = [m.name == "M_JeepPaint" for m in me.materials]
    seen = {}
    for p in me.polygons:
        if mats[p.material_index]:
            for v in p.vertices:
                seen.setdefault(v, []).append(p.normal)
    fold = {v: max((a.angle(b, 0) for i, a in enumerate(ns) for b in ns[i + 1:]), default=0) for v, ns in seen.items()}
    uv = me.uv_layers[1].data
    for p in me.polygons:
        if mats[p.material_index]:
            for li in p.loop_indices:
                uv[li].uv = (uv[li].uv[0], sstep(rad(22), rad(42), fold[me.loops[li].vertex_index]))


def mud_and_light(me, part):
    """third UV: place in T_Jeep_Mud (only the body, the rest looks at a clean spot); fourth UV, u: light that comes back from the
    ground into wheel wells and footwell, which the game's light does not reach; v = 0: T_Jeep_Wear holds here"""
    me.uv_layers.new(name="Mud"), me.uv_layers.new(name="Bounce")
    m, b = me.uv_layers["Mud"].data, me.uv_layers["Bounce"].data
    for p in me.polygons:
        n = p.normal
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            uv, k, off = (.5, .992), 0.0, 1.0
            if part == "Body":
                x, z = c.x, c.z
                if abs(n.z) > .75:
                    uv = ((x + 2) / 4, (c.y + 1) / 4)
                else:
                    if abs(n.x) > .75:                                                              # front and back: a piece from behind a wheel
                        x = c.y * .8 + (.75 if c.x > 0 else -1.05)
                    uv = ((x + 2) / 4, .5 + (min(z, 1.2) + .75) / 4)
                off = 1.0 if abs(n.x) > .75 or abs(c.y) < .60 and abs(n.y) > .75 and c.x < .59 else 0.0      # T_Jeep_Wear saw the car from the side and from above
                if -.62 < c.x < .60 and (abs(c.y) < .60 or n.y * c.y < -.3) and z > -.115:                  # nothing splashes into the cabin
                    uv = (.5, .992)
                out = n.y * math.copysign(1, c.y)
                well = max(sstep(.66, .50, abs(c.x - AX)), sstep(.60, .46, abs(c.x + AX))) * sstep(.37, .33, z) * sstep(.24, .30, abs(c.y))
                if abs(c.y) > .60 and out > .3 or n.z > .5 and z > .1 or abs(c.y) > .86:
                    well = 0
                foot = sstep(-.30, -.10, c.x) * sstep(.62, .56, c.x) * sstep(.46, .36, z) * sstep(-.14, -.12, z)
                if abs(c.y) > .615 and out > -.3 or c.x < .30 and z > .16 and abs(c.y) > .60:
                    foot = 0
                k = max(well, 2.4 * foot)
            elif part in ("Axle", "Spring", "Legs"):
                k = 1.0 if part != "Legs" else 1.8 * sstep(-.42, .10, c.x) * sstep(.42, .30, c.z)
            m[li].uv, b[li].uv = uv, (k, off)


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
    """dust and mud: thrown up and back by the wheels, along the sill, a little on what lies flat; inside only the floor"""
    outside = abs(co.y) > .56 or co.x > 1.5 or co.x < -1.6 or co.z < -.1
    low = 1 - sstep(-.13, .13, co.z)
    k = 0.0
    for x in (AX, -AX):
        back, up = x - co.x, co.z - HUB                                                         # a fan behind the wheel, dense near it
        d = math.hypot(back, up)
        k = max(k, sstep(-.25, .45, back / max(d, .01)) * sstep(1.15, .38, d) * sstep(.42, .60, abs(co.y)))
    v = .34 * low + .40 * k + .46 * max(0.0, n.z) ** 2 + .07
    if co.x > .55 and n.z > .5:                                                                 # bonnet and wings lie flat behind nothing: as dusty as the sills
        v += (.20 if abs(co.y) > .5 else -.16) + .16 * noise.noise(co * 3.1)                       # the bonnet itself was wiped: it mirrors the sky
    if n.z < -.3 and co.z < .3:                                                                 # under wings and floor
        v += .25
    if not outside:
        v = .30 * (1 - sstep(-.09, .02, co.z)) + .04
    return v + .13 * noise.noise(co * 2.3) * (v > .1) + .05 * noise.noise(co * 7.0)


# ------------------------------------------------------------------ body ---
DX, DY, DZ = 0.326, 0.32, 0.485                        # middle of the two dials
SW, TILT = Vector((0.17, DY, 0.50)), rad(24)           # steering wheel
WS0, WS1 = Vector((0.50, 0, 0.50)), Vector((0.29, 0, 1.09))     # foot and top of the windscreen


def bonnet_z(x, y):
    """top of the bonnet: falls to the front, crowned, a soft bulge in the middle"""
    t = (x - .585) / 1.0
    w = .605 - .125 * t
    z = .508 - .062 * t + .020 * (1 - (y / w) ** 2)
    z += .012 * sstep(.266, .196, abs(y)) * sstep(.62, .74, x) * sstep(1.50, 1.30, x)
    return z


def build_body():
    b = Part("Body")
    # ---- frame, floor, drive train
    b.box(-1.70, 1.66, .30, .39, -.235, -.135, BLACK, .008, mirror=True, grid=.4, seg=1)
    for x in (-1.45, -.55, .35, 1.42):
        b.box(x - .04, x + .04, -.31, .31, -.225, -.145, BLACK, .008)
    b.hull([(-.28, -.15, -.31), (.52, -.13, -.31), (.52, .13, -.31), (-.28, .15, -.31), (-.34, -.2, -.12), (.56, -.2, -.12), (.56, .2, -.12), (-.34, .2, -.12)], BLACK, .03)
    b.tube([(.95, 0, -.22), (.5, .05, -.23)], .024, ZINC, 10)
    b.tube([(-.3, .05, -.23), (-1.05, -.09, -.27)], .026, ZINC, 10)
    b.tube(bend([(.75, -.22, -.18), (.2, -.27, -.24), (-.75, -.27, -.24), (-1.15, -.42, -.18), (-1.74, -.42, -.20)], .12), .022, ZINC, 10)
    b.lathe([(0, -.24), (.055, -.23), (.062, -.2), (.062, .2), (.055, .23), (0, .24)], ZINC, T((-.45, -.27, -.24)) @ RX, 16)
    b.box(-1.66, .60, -W + .01, W - .01, -.13, -.105, BLACK, 0, grid=.22)
    b.box(-.52, .42, -.60, -.17, -.105, -.094, CARPET, .004, grid=.1)
    b.box(-.52, .42, .17, .60, -.105, -.094, CARPET, .004, grid=.1)
    # tunnel between the seats
    b.hull([(-.60, -.13, -.11), (.42, -.15, -.11), (.42, .15, -.11), (-.60, .13, -.11), (-.60, -.085, -.02), (.42, -.10, .03), (.42, .10, .03), (-.60, .085, -.02)], CARPET, .02, grid=.12)

    # ---- tub: outer skin with a rolled upper edge, door cut-outs, rear wheel arches
    arch = [(-AX + .47 * math.cos(a), -.175 + .455 * math.sin(a)) for a in (math.pi * k / 24 for k in range(25))]
    arch = [(x, max(z, -.13)) for x, z in arch]
    top = [(-1.675, .44), (-.52, .44), (-.475, .425), (-.44, .38), (-.40, .20), (-.365, .125), (-.29, .085), (.27, .085), (.345, .125), (.38, .19), (.45, .44), (.475, .485), (.51, .50), (.60, .50)]
    prof = [(-1.675, -.13)] + arch[::-1] + [(.60, -.13)] + top[::-1]
    for lo, hi in ((-9, -.5150), (-.5090, .5450), (.5510, 9)):                                    # three sheets with real joints between them
        b.plate(clip_x(prof, lo, hi), "xz", W, W - .022, PAINT, .0035, mirror=True, grid=.115, seg=2)
    for x, z1 in ((-.512, .43), (.548, .49)):
        b.box(x - .016, x + .016, W - .030, W - .0225, -.128, z1, GAP, 0, mirror=True)
    lip = bend([(x, W - .010, z + .003) for x, z in top], .03, 3)
    b.tube(lip, .0125, PAINT, 6, mirror=True)
    # pressed swage line and the sill, both as raised strips with soft edges
    b.box(-1.66, -.50, W - .004, W + .006, .275, .30, PAINT, .005, mirror=True, grid=.12)
    b.box(-.66, .60, W - .004, W + .010, -.135, -.075, PAINT, .008, mirror=True, grid=.12)
    # inner wheel houses, painted, and the bed
    b.box(-1.66, -.62, .405, .425, -.105, .285, PAINT_IN, .006, mirror=True, grid=.2)
    b.box(-1.66, -.62, .405, W - .022, .277, .287, PAINT_IN, .004, mirror=True, grid=.2)
    b.box(-.632, -.62, .405, W - .022, -.105, .285, PAINT_IN, .003, mirror=True, grid=.2)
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

    # joints, hinges and fasteners of the sheets; the entry has a reinforced edge
    for s in (1, -1):
        y = s * (W + .0004)
        for x, z0, z1 in ((.548, -.125, .425), (-.512, -.125, .405)):                             # cowl to tub, tub to rear quarter
            for k in range(6):
                b.bolt((x - .022, y, z0 + .05 + (z1 - z0 - .10) * k / 5), (0, s, 0), PAINT, .0050, .0030)
        for x0, x1, z in ((-1.64, -1.55, .395), (.565, .60, -.10)):            # folded bead along the sill
            b.tube([(x0, y, z), (x1, y, z)], .0065, PAINT, 8)
        for x in (.505,):
            for z in (.18, .36):                                                                   # hinges for the doors that are not fitted
                b.box(x - .030, x + .010, min(y, y + s * .007), max(y, y + s * .007), z - .021, z + .021, PAINT, .003)
                b.tube([(x - .034, y + s * .008, z - .027), (x - .034, y + s * .008, z + .027)], .0085, PAINT, 12)
                for dz in (-.011, .011):
                    b.bolt((x - .008, y + s * .007, z + dz), (0, s, 0), ZINC, .0048, .0035)
        b.lathe([(.040, 0), (.040, .004), (.034, .007), (.031, .004), (.030, -.004), (0, -.004)], PAINT, T((-1.42, y, .335)) @ (Matrix() if s > 0 else Matrix.Rotation(math.pi, 4, "Z")), 32) if s > 0 else None
        b.lathe([(.024, -.003), (.025, .010), (.021, .015), (0, .016)], BLACK, T((-1.42, y, .335)), 24) if s > 0 else None      # fuel cap

    # ---- bonnet: one shell, closed to the sides; gap to the fixed sides below it
    rows = []
    for i in range(25):
        t = i / 24
        x = .592 + (1.592 - .592) * t
        w = .605 - .125 * t
        dive = max(0.0, (x - 1.49) / .102) ** 2.4 * .055
        side = []
        for a in range(9):                              # round shoulder, radius 5.5 cm
            q = rad(90 * a / 8)
            side.append((w - .055 + .055 * math.cos(q), -.055 + .055 * math.sin(q)))
        half = [(w + .004, -.15), (w + .003, -.10)] + side + [(y_, 0) for y_ in (.390, .340, .295, .266, .254, .242, .231, .220, .208, .196, .14, .07, 0)]
        row = []
        for y, dz in half:
            z = bonnet_z(x, min(y, w - .02)) + dz - dive
            row.append((x, y, z))
        rows.append(row + [(p[0], -p[1], p[2]) for p in row[-2::-1]])
    b.skin(rows, PAINT, sharp=50)
    for s in (1, -1):                                                                              # hem of the side, dark joint under it and along the cowl
        b.tube([(r_[0][0], s * (r_[0][1] - .001), r_[0][2] + .003) for r_ in rows[::3]], .0052, PAINT, 6)
        b.skin([[(r_[0][0], s * (r_[0][1] - .0045), r_[0][2] + dz_) for dz_ in (.004, -.012)] for r_ in rows[::3]], GAP, sharp=60)
    b.tube([(.5905, y_, bonnet_z(.592, y_) - .0045 - max(0.0, (abs(y_) - .55) / .055) ** 2 * .055) for y_ in (-.602 + 1.204 * k_ / 24 for k_ in range(25))], .0042, GAP, 6)
    # sides under the bonnet, with louvres
    def flank(t, z):
        return (.595 + .995 * t, .602 - .125 * t, z)
    for s in (1, -1):
        rows_ = []
        for t in range(21):                                                                        # behind the fender it ends above the open wheel well
            x, hi = .595 + .995 * t / 20, .352 - .062 * t / 20
            under = next((p[1] + (q[1] - p[1]) * (x - p[0]) / (q[0] - p[0]) for p, q in zip(FRONT, FRONT[1:]) if p[0] <= x < q[0]), -.13) - .07
            lo = max(-.05, min(under, .24))
            rows_.append([(p[0], s * p[1], p[2]) for p in (flank(t / 20, lo + (hi - lo) * k / 3) for k in range(4))])
        b.skin(rows_, PAINT, solid=.006)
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
    # what is seen under the dashboard: pressed beads, fuse box, loom in its clips, mat with ribs, trim where the carpet ends
    TOE = lambda x: -.104 + (x - .40) / .148 * .159                                                # noqa: E731, slope of the toe board
    for z in (.085, .125, .165, .205, .245):
        b.tube([(.5605, -.54, z), (.5605, .54, z)], .0065, PAINT_IN.with_(dust=.9), 6)
    b.box(.520, .562, -.09, .06, .115, .215, PLASTIC, .005)
    b.box(.5185, .5205, -.082, .052, .121, .209, PLASTIC.with_(colour=(.045, .045, .046)), .002)
    b.picture([(.5180, .030, .150), (.5180, -.060, .150), (.5180, -.060, .190), (.5180, .030, .190)], "label", ATLASL.with_(rough=.6))
    loom = _spline([(.552, .58, .235), (.546, .44, .222), (.545, .30, .236), (.545, .16, .225), (.541, .06, .185)], 6)
    b.tube(loom, .0105, SOFT, 8)
    for q_ in (loom[4], loom[12], loom[18]):
        b.box(q_[0] - .013, .562, q_[1] - .006, q_[1] + .006, q_[2] - .013, q_[2] + .013, ZINC, .002)
    b.box(.536, .560, -.595, .595, .052, .064, ZINC.with_(dust=.9), .002)
    for y in (-.52, -.36, -.20, .10, .24, .38, .54):
        b.bolt((.536, y, .058), (-1, 0, 0), BLACK, .0045, .003)
    for y0, y1 in ((.14, .50), (-.50, -.14)):                                                      # rubber mats with ribs on the toe board
        b.box(-.082, .082, y0, y1, -.004, .006, RUBBER.with_(colour=(.030, .029, .028), dust=.65), .002, m=T((.475, 0, TOE(.475))) @ Matrix.Rotation(-math.atan2(.159, .148), 4, "Y"))
        for k in range(7):
            x_ = .424 + .0168 * k
            b.tube([(x_, y0 + .015, TOE(x_) + .006), (x_, y1 - .015, TOE(x_) + .006)], .0038, RUBBER.with_(colour=(.055, .053, .050), dust=.4), 5)
    for y0, y1 in ((.185, .575), (-.575, -.185)):                                                  # and on the floor: raised rim, ribs along
        b.box(-.12, .385, y0, y1, -.0945, -.0890, RUBBER.with_(colour=(.026, .025, .024), dust=.80), .003, grid=.12)
        b.tube([(-.112, y0 + .008, -.088), (.377, y0 + .008, -.088), (.377, y1 - .008, -.088), (-.112, y1 - .008, -.088)], .0055, RUBBER.with_(colour=(.040, .038, .036), dust=.45), 6, closed=True)
        for k in range(13):
            y_ = y0 + .032 + (y1 - y0 - .064) * k / 12
            b.tube([(-.095, y_, -.0885), (.360, y_, -.0885)], .0045, RUBBER.with_(colour=(.048, .046, .043), dust=.40), 5)
    # ---- grille: painted shell with real slots, black mesh behind
    def g_top(y):
        w = .478
        return bonnet_z(1.592, y) - .055 - (max(0.0, abs(y) - (w - .07)) / .07) ** 2 * .055
    out = [(y, g_top(y)) for y in (-.478 + .956 * k / 24 for k in range(25))]
    out = [(-.482, -.02)] + out + [(.482, -.02)]
    holes = [rrect(0, .075 + .066 * k, .50, .040, .019, 5) for k in range(5)]
    b.plate(out[::-1], "yz", 1.596, 1.622, PAINT, .004, holes=holes)
    CORE = Look("M_JeepParts", (.085, .083, .078), .55, .55, dust=.75)
    for k in range(27):                                                                            # radiator: tubes, fins, tanks, frame
        y_ = -.273 + .021 * k
        b.box(1.562, 1.572, y_ - .0035, y_ + .0035, .045, .375, CORE, 0)
    for k in range(34):
        b.box(1.5595, 1.5605, -.283, .283, .048 + .0096 * k, .0498 + .0096 * k, CORE.with_(colour=(.060, .058, .054)), 0)
    b.box(1.545, 1.580, -.300, .300, .368, .402, BLACK.with_(rough=.35), .006)
    b.box(1.545, 1.580, -.300, .300, .020, .046, BLACK.with_(rough=.35), .006)
    for y_ in (-.292, .292):
        b.box(1.550, 1.578, y_ - .008, y_ + .008, .03, .39, BLACK, .003)
    b.box(1.45, 1.552, -.44, .44, .0, .36, BLACK.with_(colour=(.004, .004, .004)), 0)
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
        turn = 1 if q[-1].x > q[0].x else -1                                                     # one side for the whole line, or the steep ends fold inwards
        for i, p in enumerate(q):
            d = (q[min(i + 1, len(q) - 1)] - q[max(i - 1, 0)]).normalized()
            n = Vector((-d.y, d.x)) * turn
            rows_.append([(p.x + n.x * dz, y, p.y + n.y * dz) for y, dz in sect])
        for s in ((1, -1) if mirror else (1,)):
            b.skin([[(p[0], s * p[1], p[2]) for p in r] for r in rows_], look, sharp=45, **k)

    def ends(path, sect, r, look):
        """the sheet is folded over where it ends"""
        turn = 1 if path[-1][0] > path[0][0] else -1
        for a, c in ((path[0], path[1]), (path[-2], path[-1])):
            d = (Vector(c) - Vector(a)).normalized()
            n, p = Vector((-d.y, d.x)) * turn, path[0] if a == path[0] else path[-1]
            b.tube([(p[0] + n.x * (dz - .002), y, p[1] + n.y * (dz - .002)) for y, dz in sect], r, look, 6, mirror=True)

    front = FRONT
    crown = [(.46, .006), (.52, .006), (.528, .0095), (.540, .0105), (.552, .0095), (.560, .006), (.66, .005), (.76, .002), (.800, -.001), (.822, -.0055), (.836, -.0125), (.844, -.022), (.847, -.033), (.848, -.046)]      # a pressed bead, a rolled edge
    sweep(front, crown, PAINT, solid=.005)
    apron = [p for p in front if p[0] > .95]
    b.plate([(.95, .205), (1.62, .205), (1.70, .19)] + [p for p in apron[::-1] if p[1] > .212], "xz", .462, .470, BLACK.with_(colour=(.052, .048, .044), rough=.8, dust=.9), .002, mirror=True, grid=.14, seg=1)
    flare = [(.838, -.006), (.862, -.004), (.900, -.010), (.924, -.020), (.934, -.034), (.936, -.056), (.935, -.078), (.926, -.081)]
    sweep(front, flare, PLASTIC, solid=.005)
    ends(front, crown, .0062, PAINT)
    for (a, c), turn_ in (((front[0], front[1]), 1), ((front[-1], front[-2]), -1)):                 # a flange behind the edge, 24 mm deep
        d = (Vector(a) - Vector(c)).normalized() * turn_ * -1
        n = Vector((-d.y, d.x))
        for s in (1, -1):
            b.skin([[(a[0] + n.x * (dz - q_), s * y, a[1] + n.y * (dz - q_)) for y, dz in crown] for q_ in (.002, .012, .024)], PAINT_IN, solid=.003)
    ends(front, flare, .0058, PLASTIC)
    rear = [(-AX + .555 * math.cos(a) * (1.0 if math.cos(a) > 0 else .96), -.185 + .507 * math.sin(a) ** .82) for a in (math.pi * (.03 + .94 * k / 600) for k in range(601))]
    rear = even(rear, 50)                                                                        # steps of the same length: at the ends the curve bunched up
    rflare = [(W - .004, .020), (W + .012, .012), (.70, .006), (.80, .002), (.88, -.004), (.92, -.014), (.934, -.030), (.936, -.054), (.935, -.076), (.926, -.079)]
    sweep(rear, rflare, PLASTIC, solid=.005)
    ends(rear, rflare, .0058, PLASTIC)
    for path, ys, up_ in ((front[7:-7:8], .806, -.0010), (rear[6:-6:8], .664, .0102)):
        for x, z in path:
            for s in (1, -1):
                c = AX if x > 0 else -AX
                n = Vector((x - c, 0, z + .185)).normalized()
                b.bolt((x + n.x * up_, s * ys, z + n.z * up_), n, ZINC, .0055, .004)
    # inner arch in front, step
    WELL = BLACK.with_(colour=(.052, .048, .044), rough=.8, dust=.9)
    SEAT = BLACK.with_(colour=(.030, .030, .031), rough=.5, dust=.5)
    LINE = Look("M_JeepParts", (.30, .17, .09), .4, .6, dust=.5)                                   # brake pipe in its clips
    b.tube(bend([(.66, .306, .10), (.995, .306, .10), (1.008, .330, .088)], .03), .0042, LINE, 6, mirror=True)
    for x in (.72, .86):
        b.box(x - .007, x + .007, .302, .313, .088, .112, ZINC, .002, mirror=True)
    def inner(x):
        """one pressed sheet from the wing down to the frame: round shoulder, ribs that run out, drawn round at both ends"""
        end = max(sstep(.72, .64, x), sstep(1.52, 1.62, x))
        rib = sum(sstep(.026, .012, abs(x - c_)) for c_ in (.80, .95, 1.10, 1.34, 1.49)) * .009
        row = [(.485, .268), (.440, .268)] + [(.370 - .072 * math.sin(rad(a_)), .196 + .072 * math.cos(rad(a_))) for a_ in (0, 18, 36, 54, 72, 90)] + [(.298, z_) for z_ in (.14, .08, .075, .02, -.04, -.10, -.13)]
        out = []
        for k_, (y_, z_) in enumerate(row):
            f_ = 0 if k_ in (0, len(row) - 1) else 1
            y2 = y_ + rib * f_ * (1 if z_ < .24 else .3) + (.485 - y_) * end * .55 + (.007 if z_ < .078 else 0)
            out.append((x, y2, z_ - rib * f_ * (1 if z_ > .20 else 0) - end * .03 * (z_ > .15)))
        return out
    xs = [.640, .655, .675, .70, .73] + [c_ + d_ for c_ in (.80, .95, 1.10, 1.34, 1.49) for d_ in (-.027, -.012, .012, .027)] + [1.03, 1.18, 1.26, 1.545, 1.575, 1.60, 1.62]
    for s in (1, -1):
        b.skin([[(p_[0], s * p_[1], p_[2]) for p_ in inner(x)] for x in sorted(xs)], WELL, solid=.004, sharp=60)
        for x in (.72, .875, 1.025, 1.20, 1.415, 1.55):
            b.bolt((x, s * .305, .052), (0, s, 0), ZINC.with_(colour=(.10, .095, .085), dust=1.3), .006, .004)
    arch = even(FRONT, 37)                                                                       # follows the wing from below: beads, turned down at both sides
    sweep(arch, [(.566, -.048), (.572, -.022), (.600, -.013), (.655, -.013), (.668, -.021), (.690, -.021), (.703, -.013), (.770, -.013), (.806, -.018), (.826, -.044)], WELL, solid=.004)
    for s in (1, -1):
        for (x0, z0), (x1, z1) in list(zip(arch, arch[1:]))[3:-1:6]:                                # clips that hold it to the wing
            d_ = Vector((x1 - x0, 0, z1 - z0)).normalized()
            n_ = Vector((d_.z, 0, -d_.x)) if d_.x > 0 else Vector((-d_.z, 0, d_.x))
            b.lathe([(0, -.004), (.0095, -.004), (.0095, .003), (.006, .0055), (0, .0055)], PLASTIC, T((x0 + n_.x * .018, s * .738, z0 + n_.z * .018)) @ n_.to_track_quat("Y", "Z").to_matrix().to_4x4(), 10)
        b.lathe([(.078, .010), (.082, .0), (.082, -.055), (.076, -.062)], WELL, T((AX, s * .50, .300)) @ UPM, 24)     # tower over the spring
    liner = even([(-AX + .465 * math.cos(a), max(-.175 + .450 * math.sin(a), -.13)) for a in (math.pi * k / 60 for k in range(61))], 17)
    for s in (1, -1):
        b.skin([[(x, s * y, z - .002) for y in (.427, .52, W - .023)] for x, z in liner], WELL, solid=.004, sharp=60)
        b.box(-1.66, -.76, min(s * .426, s * .431), max(s * .426, s * .431), -.10, .275, WELL, 0, grid=.2)
        for x in (AX, -AX):                                                                        # seat of the coil spring
            b.lathe([(0, -.058), (.044, -.060), (.048, -.054), (.050, -.012), (.082, -.012), (.085, -.030), (.091, -.031), (.093, -.004), (.086, .006), (.060, .012), (.056, .026), (0, .026)], SEAT, T((x, s * .50, .240)) @ UPM, 28)
            b.box(x - .055, x + .055, min(s * .425, s * .56), max(s * .425, s * .56), .252, .262, WELL, .004)
        hose = _spline([(AX - .212, s * .330, .085), (AX - .212, s * .332, .040), (AX - .185, s * .40, -.020), (AX - .13, s * .50, -.010), (AX - .09, s * .58, -.080), (AX - .05, s * .62, -.20)], 5)
        b.tube(hose, .0085, RUBBER.with_(dust=.6), 8)                                              # brake hose with its fittings
        b.tube([hose[0], hose[3]], .0125, ZINC.with_(colour=(.12, .11, .09), dust=1.2), 6)
        b.tube([hose[-3], hose[-1]], .0125, ZINC.with_(colour=(.12, .11, .09), dust=1.2), 6)
    b.tube(bend([(.52, .60, -.16), (.52, .735, -.185), (-.62, .735, -.185), (-.62, .60, -.16)], .07), .021, BLACK, 12, mirror=True)
    for k in range(9):
        b.box(-.40 + .075 * k, -.36 + .075 * k, .705, .765, -.166, -.160, RUBBER, 0, mirror=True)
    b.box(-.55, .45, .615, .728, -.180, -.173, BLACK, 0, mirror=True, grid=.25)                    # tread plate: closes the step, no light falls through

    # the wing is bolted to the bonnet's side: flange with a rubber strip; a panel closes the wheel house towards the front
    inner_y = lambda x_: .602 - .125 * (x_ - .595) / .995                                          # noqa: E731
    top_z = lambda x_: next(p_[1] + (q_[1] - p_[1]) * (x_ - p_[0]) / (q_[0] - p_[0]) for p_, q_ in zip(FRONT, FRONT[1:]) if p_[0] <= x_ <= q_[0])      # noqa: E731
    for s in (1, -1):
        xs_ = [1.00 + .57 * k / 12 for k in range(13)]
        b.skin([[(x_, s * (inner_y(x_) + dy_), top_z(x_) + dz_) for dy_, dz_ in ((.0065, .024), (.0070, .013), (.0105, .0095), (.034, .0095), (.037, .005))] for x_ in xs_], PAINT, sharp=40)
        b.tube([(x_, s * (inner_y(x_) + .0065), top_z(x_) + .025) for x_ in xs_[::2]], .0035, GAP, 5)
        for x_ in xs_[1::2]:
            b.bolt((x_, s * (inner_y(x_) + .022), top_z(x_) + .0095), (0, 0, 1), ZINC, .0062, .0045)
        zt = top_z(1.632)
        b.plate([(.476, .095), (.476, zt - .004), (.60, zt - .004), (.74, zt - .006), (.800, zt - .012), (.806, zt - .055), (.775, .125), (.735, .095)], "yz", 1.630, 1.636, PAINT, .002, grid=.10) if s > 0 else \
            b.plate([(-y_, z_) for y_, z_ in [(.476, .095), (.476, zt - .004), (.60, zt - .004), (.74, zt - .006), (.800, zt - .012), (.806, zt - .055), (.775, .125), (.735, .095)]], "yz", 1.630, 1.636, PAINT, .002, grid=.10)
        b.tube([(1.637, s * .515, .118), (1.637, s * .728, .118), (1.637, s * .765, .145)], .0050, PAINT, 6)
        b.box(1.618, 1.640, min(s * .474, s * .496), max(s * .474, s * .496), .090, zt - .010, PAINT, .003)
        for z_ in (.115, .165, .215):
            b.bolt((1.640, s * .485, z_), (1, 0, 0), ZINC, .0060, .0045)
        # tower of the spring: welded plates from the frame to the inner wing, bump stop, bracket of the brake hose
        b.hull([(AX - .085, s * .300, .02), (AX + .085, s * .300, .02), (AX + .085, s * .345, .02), (AX - .085, s * .345, .02),
                (AX - .105, s * .300, .250), (AX + .105, s * .300, .250), (AX + .105, s * .425, .250), (AX - .105, s * .425, .250)], BLACK.with_(dust=.8), .006, seg=1)
        for dx_ in (-.098, .098):
            b.hull([(AX + dx_ - .004, s * .30, -.02), (AX + dx_ + .004, s * .30, -.02), (AX + dx_ + .004, s * .340, -.02), (AX + dx_ - .004, s * .340, -.02),
                    (AX + dx_ - .004, s * .30, .250), (AX + dx_ + .004, s * .30, .250), (AX + dx_ + .004, s * .560, .250), (AX + dx_ - .004, s * .560, .250)], BLACK.with_(dust=.8), 0)
        for dx_ in (-.05, .05):
            for z_ in (.07, .20):
                y_ = .345 + .080 * (z_ - .02) / .23
                b.bolt((AX + dx_, s * y_, z_), (0, s, .3), ZINC.with_(colour=(.10, .095, .085), dust=1.3), .0085, .006)
        b.lathe([(.030, .0), (.030, -.012), (.024, -.020), (.027, -.034), (.021, -.044), (.023, -.058), (0, -.070)], RUBBER, T((AX + .17, s * .36, .10)) @ UPM, 14)
        b.box(AX + .13, AX + .21, min(s * .300, s * .395), max(s * .300, s * .395), .098, .110, BLACK, .003)
        b.box(AX - .235, AX - .190, min(s * .300, s * .345), max(s * .300, s * .345), .062, .070, BLACK, .002)
    # ---- front bumper with winch, shackles, plate
    b.plate(rrect(0, -.055, 1.56, .135, .02), "yz", 1.755, 1.785, BLACK, .006, grid=.3, seg=1, holes=[rrect(0, -.045, .26, .055, .02, 3)] + [rrect(s * .60, -.055, .10, .03, .014, 3) for s in (1, -1)])
    b.box(1.68, 1.770, -.76, .76, .004, .0145, BLACK, .004, grid=.2)
    b.box(1.68, 1.770, -.76, .76, -.124, -.114, BLACK, .004, grid=.2)
    b.box(1.58, 1.72, .30, .39, -.16, -.02, BLACK, mirror=True)
    b.lathe([(.034, -.13)] + [(.0435 + .0115 * (0, .86, 1, .86)[k % 4], -.122 + .244 * (k // 4 + (0, .22, .5, .78)[k % 4]) / 14) for k in range(56)] + [(.0435, .122), (.034, .13)], ROPE.with_(colour=(.150, .146, .140), rough=.50, mat="M_JeepParts", dust=.55), T((1.70, 0, .075)), 14, sharp=80,
            warp=lambda co: (co.x, co.y + .0174 * (math.atan2(co.z - .075, co.x - 1.70) / (2 * math.pi)) * sstep(.126, .112, abs(co.y)), co.z))      # the turns run as a helix
    for a_ in (40, 140, 220, 320):                                                                 # tie rods between motor and gearbox
        b.tube([(1.70 + .061 * math.cos(rad(a_)), -.132, .075 + .061 * math.sin(rad(a_))), (1.70 + .061 * math.cos(rad(a_)), .132, .075 + .061 * math.sin(rad(a_)))], .0048, ZINC, 6)
    for z_ in (.092, .066):                                                                        # cables of the motor
        b.tube(_spline([(1.688, .205, z_), (1.665, .225, z_ + .004), (1.640, .235, z_ + .02), (1.612, .225, z_ + .03)], 4), .0062, SOFT if z_ > .08 else RED, 6)
    for s in (1, -1):
        b.lathe([(0, 0), (.068, 0), (.072, .006), (.072, .016), (.05, .022), (.05, .075), (.044, .085), (0, .085)], BLACK, T((1.70, s * .128, .075)) @ (Matrix() if s > 0 else Matrix.Scale(-1, 4, (0, 1, 0))), 24)
    b.box(1.655, 1.745, -.215, .215, .012, .024, BLACK, .004)
    for y in (-.115, .115):
        b.tube([(1.803, y, -.092), (1.803, y, .002)], .0155, STEEL.with_(rough=.42), 14)
    for y in (-.143, .143):                                                                        # frame of the fairlead
        b.box(1.785, 1.812, y - .010, y + .010, -.100, .010, BLACK, .003)
        b.bolt((1.812, y, -.045), (1, 0, 0), ZINC, .007)
    for z in (-.103, .013):
        b.box(1.785, 1.815, -.153, .153, z - .005, z + .005, BLACK, .003)
    for z in (-.075, -.015):
        b.tube([(1.800, -.10, z), (1.800, .10, z)], .0125, STEEL.with_(rough=.42), 12)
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
        b.tube([(-1.812, s * .50 - .03, -.07), (-1.845, s * .50 - .03, -.075), (-1.86, s * .50, -.078), (-1.845, s * .50 + .03, -.075), (-1.812, s * .50 + .03, -.07)], .011, HOOK, 12)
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
    b.tube([ws(y, .0635, -.0115) for y in (-.552, -.28, 0, .28, .552)], .0100, RUBBER.with_(colour=(.012, .012, .012), dust=0), 10)      # a round bead over the lower edge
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
    b.box(-.012, .012, -.115, .115, -.030, .030, PLASTIC, .009, m=T(ws(0, H - .105, -.075)) @ Matrix.Rotation(rad(-17.5), 4, "Z") @ Matrix.Rotation(rad(-8), 4, "Y"))
    mm = T(ws(0, H - .105, -.075)) @ Matrix.Rotation(rad(-17.5), 4, "Z") @ Matrix.Rotation(rad(-8), 4, "Y")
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
    b.box(-.735, -.683, .528, .572, .895, .965, PLASTIC, .008)                                     # reel of the driver's belt, clamped to the hoop
    b.box(-.690, -.676, .524, .576, .955, .970, STEEL.with_(rough=.45), .002)
    b.tube([(-.72, .585, .912), (-.72, .585, .948)], .034, BLACK, 14)
    # third brake light and aerial
    b.tube(bend([(-.05 - 1.62, -.60, .44), (-1.67, -.60, .50), (-1.70, -.60, 1.65)], .02), [.007] + [.004] * 6 + [.0018], BLACK, 6)

    # ---- dashboard in body colour, padded top, instrument pod, switches, radio, vents
    face = [(.415, .262), (.392, .300), (.390, .432), (.384, .456), (.355, .466), (.345, .482), (.355, .498), (.40, .506), (.50, .502), (.50, .262)]
    metal = [face[0], face[1], face[2], face[3], (.47, .462), (.47, .262)]
    pad = [(.402, .452), (.360, .462), (.346, .480), (.356, .497), (.40, .505), (.500, .501), (.500, .452)]
    b.plate(metal, "xz", -.607, .607, PAINT_IN, .004, grid=.12)
    b.plate(_spline_closed(pad, 3), "xz", -.612, .612, PLASTIC.with_(rough=.7), 0, grid=.2)
    b.plate([(.42, .255), (.40, .262), (.46, .235), (.50, .235), (.50, .262)], "xz", -.60, .60, PLASTIC, .003)
    b.plate(rrect(DY, DZ + .008, .376, .204, .050, 6), "yz", DX + .016, .43, PLASTIC, .006)
    b.plate(rrect(DY, DZ + .008, .378, .208, .052, 6), "yz", DX - .024, DX + .02, PLASTIC, .004, holes=[rrect(DY, DZ + .010, .362, .194, .046, 6)])      # the eye sees both dials to their upper edge
    circle = lambda y, q_: [(y + q_ * math.cos(2 * math.pi * k / 40), DZ + q_ * math.sin(2 * math.pi * k / 40)) for k in range(40)]      # noqa: E731
    b.plate(rrect(DY, DZ + .008, .368, .196, .048, 6), "yz", DX, DX + .003, PLASTIC, 0, holes=[circle(DY + .08, .0745), circle(DY - .08, .0745)])
    for s in (1, -1):                                                                          # the faces lie 14 mm deep in black pots
        b.picture([(DX + .014, DY + .08 * s + .0795, DZ - .0795), (DX + .014, DY + .08 * s - .0795, DZ - .0795), (DX + .014, DY + .08 * s - .0795, DZ + .0795), (DX + .014, DY + .08 * s + .0795, DZ + .0795)],
                  "dials", ATLASL.with_(rough=.55, metal=.35), sub=(.0 if s > 0 else .5, 0, .5 if s > 0 else 1, 1))
        b.lathe([(.0745, .001), (.0735, .0135), (.0700, .0140)], PLASTIC.with_(colour=(.040, .040, .042), dust=0), T((DX, DY + .08 * s, DZ)) @ RX, 40, flip=True)
    for y, z in ((DY + .168, DZ + .066), (DY - .168, DZ + .066), (DY + .168, DZ - .066), (DY - .168, DZ - .066)):
        b.bolt((DX - .0005, y, z), (-1, 0, 0), BLACK, .0034, .002)
    top_ = sorted((p_[0], p_[1]) for p_ in _spline_closed(pad, 3) if p_[1] > .485)
    seam = lambda x_: next(a_[1] + (b_[1] - a_[1]) * (x_ - a_[0]) / max(b_[0] - a_[0], 1e-6) for a_, b_ in zip(top_, top_[1:]) if a_[0] <= x_ <= b_[0])      # noqa: E731
    for y0, y1 in ((-.600, DY - .205), (DY + .205, .600)):
        b.tube([(.3800, y0, seam(.380) - .0008), (.3800, y1, seam(.380) - .0008)], .0016, BLACK.with_(colour=(.006, .006, .006), rough=.9), 6)
        for k in range(int((y1 - y0) / .011)):
            y = y0 + .006 + .011 * k
            b.tube([(.3768, y, seam(.3768) + .0001), (.3768, y + .0068, seam(.3768) + .0001)], .0009, ROPE.with_(mat="M_JeepParts", colour=(.16, .115, .065), dust=.2), 4)
    XF = .3895
    for y, z in ((-.180, .440), (-.560, .440), (-.180, .280), (-.560, .280), (.112, .440), (.545, .300)):
        b.bolt((XF + .001, y, z), (-1, 0, 0), BLACK, .0040, .0026)
    for i in range(2):                                                                       # small round instruments
        y = .035 - .0 - i * .092
        u0, v0, u1, v1 = region("small")
        b.picture([(XF - .002, y + .036, .359), (XF - .002, y - .036, .359), (XF - .002, y - .036, .431), (XF - .002, y + .036, .431)], (u0 + (u1 - u0) * (i * .5 + .02), v0, u0 + (u1 - u0) * (i * .5 + .48), v1), ATLASL.with_(metal=.35))
    b.box(XF - .004, XF + .01, -.118, .098, .266, .347, PLASTIC, .003)
    b.picture([(XF - .0045, .085, .270), (XF - .0045, -.105, .270), (XF - .0045, -.105, .341), (XF - .0045, .085, .341)], "radio", ATLASL.with_(metal=.25))
    b.box(XF - .003, XF + .01, .138, .502, .272, .352, PLASTIC, .003)
    b.picture([(XF - .0035, .500, .277), (XF - .0035, .140, .277), (XF - .0035, .140, .349), (XF - .0035, .500, .349)], "switches", ATLASL.with_(rough=.6, metal=.15))
    for k in range(6):
        y = .500 - .360 * (43 + 85.3 * k) / 512
        up_ = k in (0, 4)
        b.lathe([(.0075, 0), (.0075, -.004), (.0045, -.005)], STEEL, T((XF - .003, y, .318)) @ RX, 10)
        b.tube([(XF - .005, y, .318), (XF - .022, y, .318 + (.009 if up_ else -.009))], [.0032, .0045], STEEL, 8)
    # joints of the pressed sheet, screws along its lower edge, starter button, warning lamps, socket
    for y in (-.150, .118, .524):
        b.box(XF - .0006, XF + .004, y - .0011, y + .0011, .302, .430, BLACK.with_(colour=(.004, .003, .003)), 0)
    b.box(XF - .0040, XF + .002, -.590, .590, .2660, .2700, STEEL.with_(rough=.45, dust=.6), .0008, seg=1)
    for k in range(9):
        y = -.560 + .140 * k
        if not (-.13 < y < .11 or .13 < y < .51):
            b.lathe([(0, .002), (.0058, .002), (.0058, -.0012), (.0046, -.0026), (0, -.0028)], ZINC.with_(dust=.7), T((XF, y, .286)) @ RX, 12)
            b.box(XF - .0030, XF - .0024, y - .0040, y + .0040, .2854, .2866, BLACK, 0)
    b.lathe([(0, .002), (.0150, .002), (.0150, -.005), (.0125, -.007), (0, -.007)], STEEL.with_(rough=.35), T((XF, .557, .350)) @ RX, 20)
    b.lathe([(0, -.003), (.0108, -.003), (.0108, -.009), (.0095, -.0105), (0, -.0105)], RED, T((XF, .557, .350)) @ RX, 20)
    # glove box: lid with gap, latch, sticker; grab handle; round vents
    b.plate(rrect(-.365, .347, .355, .150, .018), "yz", XF - .001, XF + .012, BLACK.with_(colour=(.006, .006, .006)), 0)
    b.plate(rrect(-.365, .347, .343, .138, .014), "yz", XF - .009, XF + .008, PAINT_IN, .004, grid=.08)
    b.picture([(XF - .0097, -.385, .291), (XF - .0097, -.513, .291), (XF - .0097, -.513, .355), (XF - .0097, -.385, .355)], "label", ATLASL.with_(rough=.5))
    b.tube(bend([(.392, -.235, .495), (.392, -.235, .545), (.392, -.505, .545), (.392, -.505, .495)], .022), .0105, SOFT, 12)      # grab handle on two round feet
    for y in (-.235, -.505):
        b.lathe([(.021, .0), (.021, .005), (.0135, .010)], PLASTIC, T((.392, y, .5035)) @ UPM, 20)
    for y in (.565, -.575):
        b.lathe([(.030, .004), (.030, -.006), (.026, -.010), (.022, -.006), (.022, .004)], PLASTIC, T((XF, y, .395)) @ RX, 20)
        for k in range(-2, 3):
            b.box(XF - .004, XF + .004, y - .021, y + .021, .395 + k * .0085 - .0012, .395 + k * .0085 + .0012, PLASTIC, 0)
    # steering column with shroud, stalks, ignition
    axis = Vector((math.cos(TILT), 0, -math.sin(TILT)))
    b.lathe([(0, 0), (.030, 0), (.036, .015), (.040, .06), (.040, .17), (.030, .19)], PLASTIC, T(SW + axis * .035) @ axis.to_track_quat("Y", "Z").to_matrix().to_4x4(), 40)
    b.tube([SW + axis * .2, SW + axis * .50], .018, BLACK, 10)
    q = SW + axis * .062
    for s, mark in ((1, .0), (-1, .0)):                                                          # stalks: a grey arm bent up beside the hub, a flat handle with a ring to turn
        arm = _spline([q + Vector((0, s * .030, .006)), q + Vector((-.004, s * .075, .018)), q + Vector((-.012, s * .118, .042))], 4)
        b.tube(arm, .0052, PLASTIC, 8)
        d_ = (arm[-1] - arm[-2]).normalized()
        b.tube([arm[-1] - d_ * .004, arm[-1] + d_ * .004, arm[-1] + d_ * .030, arm[-1] + d_ * .046], [.0065, .0092, .0098, .0070], PLASTIC, 10)
    b.lathe([(.016, 0), (.016, -.004), (.012, -.006), (0, -.006)], STEEL, T(SW + axis * .09 + Vector((.0, -.052, -.02))) @ RX, 14)      # ignition with its key
    b.box(-.022, .0, -.0015, .0015, -.010, .010, STEEL, .001, m=T(SW + axis * .09 + Vector((-.004, -.052, -.02))))
    # pedals, levers
    for y, w, lift in ((.165, .026, -.012), (.300, .040, .012), (.405, .038, .012)):                  # gas, brake, clutch: the feet leave the last two free
        arm_ = bend([(.515, y, .20), (.47, y, .10), (.405, y, .0 + lift)], .05)
        b.skin([[(p_[0] + dx_, y + dy_, p_[2]) for dx_, dy_ in ((-.010, -.0045), (.010, -.0045), (.010, .0045), (-.010, .0045), (-.010, -.0045))] for p_ in arm_], BLACK, sharp=40)      # a forged flat bar
        b.tube([(.512, y - .016, .197), (.512, y + .016, .197)], .015, ZINC.with_(dust=.8), 12)
        tilt = T((.392, y, -.010 + lift)) @ Matrix.Rotation(rad(-32), 4, "Y")
        h_ = .062 if y < .2 else .036
        b.box(-.004, .005, -w + .002, w - .002, -h_ + .002, h_ - .002, BLACK, .003, m=tilt)
        b.box(-.013, -.002, -w, w, -h_, h_, RUBBER.with_(colour=(.034, .033, .032), dust=.30), .004, m=tilt)
        for k_ in range(-2, 3):                                                                    # ribs of the rubber, worn grey
            z_ = k_ * h_ * .36
            b.box(-.0165, -.011, -w + .008, w - .008, z_ - .0035, z_ + .0035, RUBBER.with_(colour=(.105, .100, .094), dust=.25), .0012, m=tilt)
    b.lathe([(.055, 0), (.050, .012), (.034, .03), (.030, .04), (.022, .06), (.018, .075), (.010, .09)], SOFT, T((.10, .02, .010)) @ UPM, 16)
    b.tube(bend([(.10, .02, .07), (.085, .02, .20), (.035, .035, .285)], .1), .0075, STEEL, 10)
    b.lathe([(.008, -.02), (.017, -.012), (.023, .008), (.019, .026), (0, .032)], Look("M_JeepParts", (.17, .075, .032), .35, dust=.2), T((.030, .037, .295)) @ Matrix.Rotation(rad(-12), 4, "Y") @ UPM, 18)
    b.tube([(-.02, -.055, .01), (-.045, -.055, .15)], .007, STEEL, 8)
    b.ball((-.047, -.055, .165), .019, HOOK, seg=14)
    b.tube(bend([(-.30, .0, -.01), (-.12, .0, .05), (-.02, .0, .135)], .08), .010, BLACK, 8)
    b.tube([(-.05, .0, .115), (.0, .0, .152)], .014, SOFT, 10)

    # ---- seats: cushion and back with bolsters, pleats, piping, belt
    for s in (1, -1):
        y0, before = s * DY, len(b.obs)
        def cushion(co):
            u, v = (co.x + .20) / .25, (co.y - y0) / .225
            z = co.z
            if z > .06:
                z += .030 * sstep(.55, .85, abs(v)) - .016 * (1 - v * v) * (1 - u * u * .5) + .016 * sstep(.4, 1, u)
                if abs(v) < .62:
                    z -= .0065 * (1 - abs(math.sin((co.x + .45) / .062 * math.pi))) ** 3
                if s > 0:                                                                          # he sits in it
                    z -= .016 * math.exp(-((co.x + .33) / .13) ** 2 - (v / .75) ** 2)
            return (co.x, co.y, z)
        b.box(-.46, .05, y0 - .225, y0 + .225, .0, .125, CANVAS, .035, seg=2, grid=.075, warp=cushion, sharp=60, tint=lambda co: (1.12, 1.12, 1.10) if abs(co.y - y0) < .143 and co.x < .02 else (.34, .30, .28))
        b.tube(bend([(-.43, y0 - .150, .122), (.02, y0 - .150, .135), (.035, y0, .135), (.02, y0 + .150, .135), (-.43, y0 + .150, .122)], .04, 3), .0045, VINYL, 6)
        lean = T((-.44, 0, .10)) @ Matrix.Rotation(rad(-14 if s < 0 else -7.5), 4, "Y") @ T((.44, 0, -.10))
        def back(co):
            v, w = (co.y - y0) / (.225 - .035 * sstep(.35, .66, co.z)), (co.z - .10) / .56
            x, y = co.x, y0 + (co.y - y0) * (1 - .155 * sstep(.30, .66, co.z))
            if x > -.50:
                x += .038 * sstep(.55, .88, abs(v)) * sstep(.62, .45, co.z) - .012 * (1 - v * v) + .014 * math.exp(-((co.z - .24) / .09) ** 2)
                if abs(v) < .62:
                    x -= .0065 * (1 - abs(math.sin((co.z + .02) / .062 * math.pi))) ** 3
            return lean @ Vector((x, y, co.z))
        b.box(-.565, -.455, y0 - .225, y0 + .225, .06, .66, CANVAS, .035, seg=2, grid=.080, warp=back, sharp=60, tint=lambda co: (1.12, 1.12, 1.10) if abs(co.y - y0) < .135 and .10 < co.z < .60 else (.34, .30, .28))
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
        if s > 0:                                                                                  # the driver has pushed his seat forward
            for ob in b.obs[before:]:
                hi = max(v.co.z for v in ob.data.vertices)
                ob.data.transform(T((.070, 0, -.030)) if hi < .20 else T((.118, 0, -.010)))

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
        b.picture(c, (1, 0, 2, 1), MIRRORL)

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


# line of the front fender in the side view, evenly divided
FRONT = even([tuple(p) for p in _spline([(.625, -.13), (.70, .02), (.80, .160), (.90, .247), (1.0, .296), (1.10, .321), (1.25, .328), (1.40, .324), (1.52, .311), (1.62, .283), (1.695, .237), (1.735, .18), (1.75, .12)], 12)], 60)      # 3 cm over the tyre when the spring is fully in


def build_glass():
    """windscreen: UV runs over the pane, the material draws dust with the arcs of the wipers"""
    g = Part("Glass")
    up = (WS1 - WS0).normalized()
    H = (WS1 - WS0).length
    n = 6
    rows = [[WS0 + up * (.058 + (H - .098) * j / n) + Vector((0, y, 0)) for y in (-.556 + 1.112 * i / 10 for i in range(11))] for j in range(n + 1)]
    g.skin(rows, Look("M_JeepGlass", (1, 1, 1), .03, 0, 0), uv=lambda co, nn: ((.556 - co.y) / 1.112, ((co - WS0).dot(up) - .058) / (H - .098)))
    for y in (DY + .08, DY - .08):                                                              # domed glasses of the two dials, looked at from the seat
        rows = [[Vector((DX - .0025 - .0050 * (1 - q * q), y + .0745 * q * math.cos(a), DZ + .0745 * q * math.sin(a))) for a in (2 * math.pi * k / 32 for k in range(33))] for q in (.02, .4, .75, 1)]
        g.skin(rows, Look("M_JeepGlass", (1, 1, 1), .03, 0, 0), uv=lambda co, nn, y=y: (2.5 - (co.y - y) / .149, .5 + (co.z - DZ) / .149))
    return g.finish(ao=0)


def build_lamps():
    """lamps, and the rings around the dials: this small mesh is never thinned out near by"""
    l = Part("Lamps")
    for s in (1, -1):
        l.lathe([(.0725, .004), (.0725, -.006), (.0745, -.0085), (.0775, -.0085), (.0795, -.006), (.0795, .004)], Look("M_JeepParts", (.115, .115, .118), .50, .55, 0), T((DX, DY + s * .08, DZ)) @ RX, 56)
    for y in (.035, -.057):
        l.lathe([(.036, .006), (.036, -.006), (.039, -.008), (.042, -.005), (.042, .006)], Look("M_JeepParts", (.115, .115, .118), .50, .55, 0), T((.3895, y, .395)) @ RX, 40)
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
    return l.finish(ao=0, dusty=lambda co, n: 0)


# ------------------------------------------------------------------ wheel, outer side = +Y ---
def build_wheel():
    w = Part("Wheel")

    def side_uv(co, n):
        u0, v0, u1, v1 = region("tyre")
        k = -1 if co.y > 0 else 1
        return (u0 + u1) / 2 + k * co.x / .38 * (u1 - u0) / 2, (v0 + v1) / 2 + co.z / .38 * (v1 - v0) / 2
    TREAD, FACE = RUBBER.with_(dust=1.6), ATLASL.with_(rough=.80, metal=0, dust=0)
    tread = [(.340, -.129), (.356, -.118), (.364, -.100), (.3665, -.05), (.3665, .05), (.364, .100), (.356, .118), (.340, .129)]
    w.lathe(tread, TREAD, sides=48, sharp=60)
    wall = [(.341, .1285), (.333, .1315), (.315, .1340), (.285, .1335), (.255, .1290), (.232, .1215), (.216, .113)]
    side = ATLASL.with_(rough=.82, metal=0)
    side.dust = 0
    for s, line in ((1, wall), (-1, [wall[0], wall[2], wall[-1]])):                              # nobody sees the inner side from near
        w.lathe([(r, s * y) for r, y in line], side, sides=48, sharp=60, uv=side_uv)
    cu_ = bpy.data.curves.new("name", "FONT")                                                       # the name stands out of the side wall
    cu_.body, cu_.size, cu_.align_x, cu_.align_y, cu_.resolution_u, cu_.extrude = "ISLANDER  A/T", .066, "CENTER", "CENTER", 2, .0016
    cu_.font = bpy.data.fonts.load("C:/Windows/Fonts/arialbd.ttf", check_existing=True)
    ob_ = bpy.data.objects.new("name", cu_)
    bpy.context.collection.objects.link(ob_)
    bpy.context.view_layer.update()
    me_ = bpy.data.meshes.new_from_object(ob_.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob_, do_unlink=True)
    for a0 in (0, math.pi):
        bm = bmesh.new()
        bm.from_mesh(me_)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -.9], context="FACES")
        for v in bm.verts:
            a_, r_ = a0 + v.co.x / .298, .298 + v.co.y
            v.co = Vector((-math.sin(a_) * r_, .1338 + v.co.z, math.cos(a_) * r_))
        bm.normal_update()
        w.add(bm, Look("M_JeepParts", (.27, .262, .245), .75, dust=.8), recalc=False, sharp=30)
    n = 24
    u0, v0, u1, v1 = region("tread")
    rnd = random.Random(7)
    # staggered blocks with chamfered edges; the outer ones run down over the shoulder into the side. A block = rings of four corners (x along, y across, radius)
    for k in range(n):
        for s in (1, -1):
            for row, (y0, y1, da, sk, w0) in enumerate(((.004, .047, .0, .010, .0335), (.053, .094, .5, .006, .0340), (.099, .1315, .02, .0, .0330 if k % 2 else .0285))):
                m = Matrix.Rotation(-(2 * math.pi * k / n + (da + (.25 if s > 0 else 0)) * 2 * math.pi / n), 4, "Y")
                e, top = .0085, R + .001 - rnd.uniform(0, .0012)
                w1 = w0 * rnd.uniform(.94, 1.0)
                if row < 2:
                    rings = [[(-w1 - .003, y0 - .002, .3625), (w1 + .003, y0 - .002, .3625), (w1 + .003 + sk, y1 + .002, .3610), (-w1 - .003 + sk, y1 + .002, .3610)],
                             [(-w1, y0, top - e), (w1, y0, top - e), (w1 + sk, y1, top - e - .0008), (-w1 + sk, y1, top - e - .0008)],
                             [(-w1 + e, y0 + e, top), (w1 - e, y0 + e, top), (w1 - e + sk, y1 - e, top - .0008), (-w1 + e + sk, y1 - e, top - .0008)]]
                else:                                                                              # shoulder: rounds off and ends flat in the side wall
                    q = .026 if k % 2 else .018
                    rings = [[(-w1 - .003, y0 - .002, .3605), (w1 + .003, y0 - .002, .3605), (w1 * .62, .1300, .352 - q), (-w1 * .62, .1300, .352 - q)],
                             [(-w1, y0, top - e - .001), (w1, y0, top - e - .001), (w1 * .84, .1335, .366 - q * .5), (-w1 * .84, .1335, .366 - q * .5)],
                             [(-w1 + e, y0 + e, top - .001), (w1 - e, y0 + e, top - .001), (w1 * .90, .1215, .3725), (-w1 * .90, .1215, .3725)]]
                if s < 0 and row:
                    rings = [rings[0], rings[2]]                                                     # the inner side is not seen from near
                bm = bmesh.new()
                v = [[bm.verts.new(m @ Vector((x, s * y, z))) for x, y, z in ring] for ring in rings]
                mid = m @ Vector((sk / 2, s * (y0 + y1) / 2, .350))
                for a, b_ in zip(v, v[1:]):
                    for i in range(4):
                        bm.faces.new((a[i], a[(i + 1) % 4], b_[(i + 1) % 4], b_[i]))
                for f in bm.faces:
                    f.normal_update()
                    if f.normal.dot(f.calc_center_median() - mid) < 0:
                        f.normal_flip()
                last = [p.co.copy() for p in v[-1]]
                w.add(bm, TREAD, recalc=False, sharp=75)
                bm = bmesh.new()                                                                    # its worn top, a piece of the picture with sipes
                f = bm.faces.new([bm.verts.new(p) for p in last])
                f.normal_update()
                if f.normal.dot(f.calc_center_median() - mid) < 0:
                    f.normal_flip()
                cu, cv, fl = rnd.randrange(4), rnd.randrange(2), rnd.choice((1, -1))
                mi = m.inverted()

                def top_uv(co, nn, mi=mi, cu=cu, cv=cv, fl=fl, y0=y0, y1=y1, sk=sk):
                    c_ = mi @ co
                    a_, b_ = .5 + fl * (c_.x - sk / 2) / .078, (abs(c_.y) - y0) / (y1 - y0)
                    return u0 + (u1 - u0) * (cu + min(.97, max(.03, a_))) / 4, v0 + (v1 - v0) * (cv + min(.95, max(.05, b_))) / 2
                g_ = rnd.uniform(.82, 1.06)
                w.add(bm, FACE, recalc=False, uv=top_uv, tint=lambda co, g_=g_: (g_, g_, g_))
    # steel rim: flange, well, disc with real holes, hub
    w.lathe([(.232, .1130), (.230, .1180), (.224, .1185), (.219, .1100), (.206, .1020), (.203, .080), (.190, .070), (.186, .02), (.206, -.095), (.230, -.1180)], RIM, sides=56, flip=True)
    disc = [(.187, .030), (.180, .046), (.165, .052)]
    w.lathe(disc, RIM, sides=48)
    bm = bmesh.new()
    rings = [[(r * math.cos(2 * math.pi * k / 48), r * math.sin(2 * math.pi * k / 48)) for k in range(48)] for r in (.165, .108)]
    holes = []
    for k in range(8):
        a = 2 * math.pi * (k + .5) / 8
        holes.append([(.1385 * math.cos(a) + (.017 * math.cos(b_)) * math.cos(a) - .0225 * math.sin(b_) * math.sin(a), .1385 * math.sin(a) + .017 * math.cos(b_) * math.sin(a) + .0225 * math.sin(b_) * math.cos(a)) for b_ in (2 * math.pi * j / 18 for j in range(18))])
    ring_v = [[bm.verts.new((x, .052, z)) for x, z in q] for q in (*rings, *holes)]
    es = [bm.edges.new((r[i], r[(i + 1) % len(r)])) for r in ring_v for i in range(len(r))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, edges=es)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().xz.length < .108 or any((f.calc_center_median().xz - Vector((.1385 * math.cos(a), .1385 * math.sin(a)))).length < .013 for a in (2 * math.pi * (k + .5) / 8 for k in range(8)))], context="FACES")
    w.add(bm, RIM)
    for h_ in holes:                                                                               # the sheet is drawn in around each hole
        w.skin([[(x * f_ + (1 - f_) * cx_, y_, z * f_ + (1 - f_) * cz_) for x, z in (*h_, h_[0])] for cx_, cz_ in ((sum(p[0] for p in h_) / 18, sum(p[1] for p in h_) / 18),) for f_, y_ in ((1.0, .052), (.95, .047), (.93, .040))], RIM.with_(dust=1.3), sharp=60, recalc=False, flip=True)
    w.lathe([(.108, .052), (.100, .058), (.088, .060), (.070, .058), (.060, .050)], RIM, sides=48)
    w.lathe([(0, .098), (.030, .098), (.036, .094), (.038, .082), (.045, .078), (.047, .060), (.060, .050)], BLACK, sides=32)
    for k in range(5):
        a = 2 * math.pi * k / 5
        w.lathe([(0, .078), (.0100, .075), (.0110, .053)], STEEL.with_(colour=(.24, .22, .20), rough=.55), T((.0800 * math.cos(a), 0, .0800 * math.sin(a))), 6)
    w.lathe([(0, .100), (.012, .100), (.012, .097)], RED, sides=6)
    w.tube([(.196, .070, .02), (.190, .100, .02)], .004, BLACK, 6)
    w.lathe([(.188, -.02), (.155, -.02), (.155, -.06), (.05, -.065)], ZINC.with_(colour=(.12, .09, .07), rough=.7), sides=18)
    bm = bmesh.new()                                                                            # its front, seen through the holes
    bm.faces.new([bm.verts.new((.186 * math.cos(-2 * math.pi * k / 18), .012, .186 * math.sin(-2 * math.pi * k / 18))) for k in range(18)]).normal_update()
    if next(iter(bm.faces)).normal.y < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    w.add(bm, ZINC.with_(colour=(.05, .04, .034), rough=.8), recalc=False)       # brake drum

    def dusty(co, n):
        r = math.hypot(co.x, co.z)
        out = (n.x * co.x + n.z * co.z) / max(r, .01)
        if r > .352:                                                                                # mud packed at the bottom of the grooves, thinner up the flanks
            deep = sstep(.3745, .3630, r)                                                           # up to the edge of the block, without a line
            if abs(co.y) > .120 and out < .8:                                                       # flanks of the shoulder: patches, not every block the same
                return .14 + .50 * deep + .34 * noise.noise(co * 6) + .12 * noise.noise(co * 25)
            return .03 + .97 * deep * (1 if out > .8 else .85) + .10 * noise.noise(co * 14)
        return (.66 if r > .325 else .33) + .16 * noise.noise(co * 9)
    return w.finish(ao=.12, dusty=dusty, floor=.35)


def build_axle():
    ax = Part("Axle")                                                                          # origin in the middle between the hubs
    ax.tube([(0, y, 0) for y in (-.70, -.4, -.1, .02, .22, .4, .70)], [.040, .038, .052, .075, .052, .038, .040], BLACK, 14)
    ax.ball((0, .10, 0), .125, BLACK, (.95, .85, 1), seg=16)
    ax.lathe([(.088, 0), (.088, .012), (.075, .022), (0, .030)], BLACK, T((.090, .10, 0)) @ RX, 20)
    for k in range(6):
        a = 2 * math.pi * k / 6
        ax.bolt((.100, .10 + .080 * math.cos(a), .080 * math.sin(a)), (1, 0, 0), ZINC, .006)
    for s in (1, -1):
        ax.lathe([(0, -.03), (.12, -.03), (.13, -.02), (.13, .02), (0, .03)], ZINC.with_(colour=(.10, .08, .07), rough=.7), T((0, s * .66, 0)), 22)
        ax.box(-.05, .05, s * .50 - .035, s * .50 + .035, .036, .050, BLACK, .004)
        # control arm back to the frame, welded from two channels, with its rubber bearings
        ax.tube([(-.02, s * .43, -.055), (-.16, s * .425, -.070), (-.40, s * .40, .010), (-.56, s * .385, .055)], [.022, .026, .024, .020], BLACK, 10)
        for x_, y_, z_ in ((0, .43, -.052), (-.57, .384, .058)):
            ax.tube([(x_, s * (y_ - .032), z_), (x_, s * (y_ + .032), z_)], .031, RUBBER, 12)
            ax.tube([(x_, s * (y_ - .040), z_), (x_, s * (y_ + .040), z_)], .011, ZINC, 6)
        ax.tube([(-.01, s * .335, .062), (-.18, s * .345, .105), (-.46, s * .355, .125)], [.016, .017, .016], BLACK, 10)      # upper arm
        for x_, z_ in ((-.005, .062), (-.465, .126)):
            ax.tube([(x_, s * (.345 - .026), z_), (x_, s * (.345 + .026), z_)], .025, RUBBER, 10)
        ax.box(-.030, .030, s * .335 - .030, s * .335 + .030, .030, .060, BLACK, .003)
    ax.tube([(-.095, -.36, .035), (-.095, .33, .085)], .0135, BLACK.with_(dust=.8), 10)            # rod across that holds the axle in the middle
    for s in (1, -1):                                                                              # brake pipe on the axle, hose to the drum
        ax.tube([(-.005, .06, .058), (0, s * .30, .047), (0, s * .56, .044), (-.05, s * .62, .098)], .0045, Look("M_JeepParts", (.30, .17, .09), .4, .6, dust=.5), 6)
        ax.lathe([(.082, -.004), (.090, .002), (.091, .018), (.087, .018), (.084, .006), (.050, .006), (.046, .022), (0, .024)], BLACK, T((0, s * .50, .049)) @ UPM, 24)      # lower seat, a dish
    ax.tube([(.150, -.60, -.02), (.150, .60, -.02)], .0145, ZINC, 10)                              # steering rod with its joints and boots
    for s in (1, -1):
        ax.tube([(.150, s * .575, -.02), (.150, s * .625, -.02)], .022, BLACK, 12)
        ax.lathe([(.013, -.030), (.021, -.022), (.017, -.012), (.022, .0), (.012, .012), (.012, .030), (0, .030)], RUBBER, T((.150, s * .60, -.02)) @ UPM, 12)
        ax.hull([(.02, s * .585, -.034), (.02, s * .625, -.034), (.150, s * .59, -.034), (.150, s * .612, -.034), (.02, s * .585, -.016), (.02, s * .625, -.016), (.150, s * .59, -.016), (.150, s * .612, -.016)], BLACK, .004)
    return ax.finish(dusty=lambda co, n: .55 + .2 * noise.noise(co * 5))


def build_spring():
    sp = Part("Spring")                                                                        # 1 m tall, the rig presses it to about .54 m: the wire is drawn out so that it is round then
    tall, wire = .50, .0118
    coil = Look("M_JeepParts", (.190, .022, .013), .50, dust=1.05)
    n, turns = 176, 14
    line = [(.069 * math.cos(t), .069 * math.sin(t), .012 + (tall - .024) * sstep(-.06, 1.06, k / n) if 0 < k < n else (.012 if k == 0 else tall - .012)) for k in range(n + 1) for t in (2 * math.pi * turns * k / n,)]
    sp.tube(line, wire, coil, 7, warp=lambda co: (co.x, co.y, co.z / tall))
    sp.tube([(0, 0, .46), (0, 0, 1)], .040, Look("M_JeepParts", (.045, .044, .042), .50, dust=1.1), 16)      # the damper stands inside the coil: tube, seal, rod
    sp.lathe([(.041, .40)] + [((.047, .036)[k % 2], .40 + .22 * k / 12) for k in range(13)] + [(.041, .62)], RUBBER, UPM, 14, sharp=20)      # bellows over the seal
    sp.tube([(0, 0, 0), (0, 0, .43)], .016, STEEL, 12)
    return sp.finish(ao=.08, dusty=lambda co, n: .30 + .22 * noise.noise(co * 23) + (.22 if n.z > .3 else 0))


# ------------------------------------------------------------------ steering wheel, turns around its own X axis ---
def build_steering():
    st = Part("Steering")
    n = 96
    ring, r = [], []
    for k in range(n):
        a = 2 * math.pi * k / n
        ring.append((0, .185 * math.cos(a), .185 * math.sin(a)))
        r.append(.0150)
    grip = Look("M_JeepParts", (.034, .024, .018), .48, dust=.5)
    def worn(co):                                                                                  # polished and paler where the hands are
        a = math.degrees(math.atan2(co.z, abs(co.y)))
        k = math.exp(-((a - 28) / 26) ** 2) * (.75 + .5 * noise.noise(co * 40)) + .35 * max(0, noise.noise(co * 16))
        s_ = 1 - .48 * math.exp(-((a - 8) / 13) ** 4)                                              # shade where the hands close round it
        return ((1 + 1.5 * k) * s_, (1 + 1.25 * k) * s_, (1 + 1.0 * k) * s_)
    st.tube(ring, r, grip, 18, closed=True, tint=worn)
    at_ = lambda a_, b_, h_=.0150: Vector((-math.sin(b_) * h_, (.185 - math.cos(b_) * h_) * math.cos(a_), (.185 - math.cos(b_) * h_) * math.sin(a_)))      # noqa: E731   b_: 0 = towards the hub, 90 = towards the driver
    SEAM = rad(38)
    st.tube([at_(2 * math.pi * k / 96, SEAM, .0149) for k in range(96)], .0011, grip.with_(colour=(.008, .006, .005), rough=.9), 5, closed=True)      # the two edges of the leather meet in a groove
    for k in range(132):                                                                           # sewn crosswise with waxed thread
        a = 2 * math.pi * (k + .5) / 132
        if min(abs((math.degrees(a) - g_ + 180) % 360 - 180) for g_ in (0, 180, 270)) < 8:
            continue
        st.tube([at_(a - .009, SEAM - .24, .0151), at_(a, SEAM, .0162), at_(a + .009, SEAM + .24, .0151)], .00085, Look("M_JeepParts", (.27, .20, .12), .8, dust=.2), 4)
    for a, k in ((a, k) for a in (0, 180, 270) for k in (-1, 1)):                                # leather ends in a seam beside each spoke
        c, s_ = math.cos(rad(a + 7 * k)), math.sin(rad(a + 7 * k))
        t_ = Vector((0, -s_, c))
        q_ = Vector((0, .185 * c, .185 * s_))
        st.tube([q_ + Vector((math.sin(rad(b_)), math.cos(rad(b_)) * c, math.cos(rad(b_)) * s_)) * .0160 for b_ in range(0, 360, 20)], .0010, grip.with_(colour=(.016, .012, .010)), 5, closed=True)
    for a in (0, 180, 270):
        c, s_ = math.cos(rad(a)), math.sin(rad(a))
        q = lambda x, d, e: (x, d * c - e * s_, d * s_ + e * c)      # noqa: E731
        for e in (-.011, .011):
            st.tube([q(.022, .040, e * 1.3), q(.010, .11, e * .9), q(.002, .176, e)], .0042, BLACK.with_(rough=.5), 8)
        st.skin([[q(.0215, .04, -.012), q(.0215, .04, .012)], [q(.0095, .11, -.009), q(.0095, .11, .009)], [q(.002, .176, -.010), q(.002, .176, .010)]], BLACK.with_(rough=.5), solid=.003)
    st.lathe([(0, .045), (.044, .045), (.050, .035), (.050, .010), (.046, .002), (.034, -.006), (.0315, -.0105), (.030, -.012), (0, -.014)], PLASTIC, RX, 72)
    st.disc((-.0148, 0, 0), (-1, 0, 0), .026, "logo", ATLASL.with_(rough=.3), .001, 36)
    for k in range(6):
        a = 2 * math.pi * k / 6 + .3
        at = Vector((-.0036, .0405 * math.cos(a), .0405 * math.sin(a)))                              # round heads with a hexagon socket in a sunk ring
        st.lathe([(0, .002), (.0056, .002), (.0056, -.0006), (0, -.0006)], BLACK, T(at) @ RX, 18)
        st.lathe([(0, .001), (.0046, .001), (.0046, -.0030), (.0040, -.0036), (0, -.0036)], STEEL.with_(rough=.4, colour=(.33, .33, .32)), T(at) @ RX, 18)
        st.lathe([(0, -.002), (.0024, -.002), (.0024, -.0038), (0, -.0038)], BLACK, T(at) @ RX, 6)
    return st.finish(ao=.08, dusty=lambda co, n: .06, floor=.45)


def build_needle():
    nd = Part("Needle")                                                                        # points up, turns around X
    hot = Look("M_JeepParts", (.85, .16, .03), .5, dust=0)
    nd.hull([(0, -.0030, -.004), (0, .0030, -.004), (.0015, .0030, -.004), (.0015, -.0030, -.004), (0, -.0010, .058), (0, .0010, .058), (.0015, .0010, .058), (.0015, -.0010, .058)], hot, 0)
    nd.lathe([(0, -.0062), (.0060, -.0058), (.0084, -.0040), (.0090, -.001), (.0090, .0050)], PLASTIC.with_(colour=(.018, .018, .019)), RX, 28)
    nd.lathe([(0, -.0072), (.0022, -.0070), (.0028, -.0060)], STEEL.with_(dust=0), RX, 12)
    dark = Look("M_JeepParts", (.0025, .0025, .0025), .95, dust=0)                                 # its shade on the face behind it
    nd.skin([[(.0052, -.0034, 0), (.0052, .0034, 0)], [(.0052, -.0012, .056), (.0052, .0012, .056)]], dark, recalc=False)
    return nd.finish(ao=0)


# ------------------------------------------------------------------ driver ---
def build_legs():
    """what the driver sees of himself; from outside the whole figure sits there"""
    lg = Part("Legs")
    CLOTH = Look("M_JeepFabric", (.150, .122, .084), .92, dust=.35)
    for s, foot_y, knee_y in ((1, .505, .470), (-1, .170, .205)):                                   # left foot in front of the clutch, right one on the gas
        hip = Vector((-.40, DY + s * .095, .235))
        knee, ankle = Vector((.085, knee_y, .300)), Vector((.335, foot_y, .035))
        line = _spline([hip, hip.lerp(knee, .5) + Vector((0, 0, .012)), knee + Vector((-.045, 0, .008)), knee + Vector((.035, 0, -.028)), knee.lerp(ankle, .5) + Vector((-.012, 0, .0)), ankle], 7)
        def width(t):
            return .086 - .022 * sstep(0, .55, t) - .004 * sstep(.6, .75, t) - .008 * sstep(.75, 1, t)
        rs = [width(i / (len(line) - 1)) for i in range(len(line))]
        def folds(co, s=s):                                                                          # cloth pulled round the knee, bunched above the boot
            t = sstep(-.40, .34, co.x)
            ph = co.x * 62 + s * (co.y - hip.y) * 38 + 2.6 * noise.noise(co * 7 + Vector((s, 0, 0)))
            ridge = (1 - abs(math.sin(ph * .5))) ** 2.2                                              # sharp ridges, wide valleys, as heavy cloth folds
            q = .0125 * (ridge - .30) * (1.1 * math.exp(-((co.x - .055) / .085) ** 2) + math.exp(-((co.x - .30) / .06) ** 2) + .55 * math.exp(-((co.x + .33) / .10) ** 2) + .16)
            v = noise.noise(co * 10 + Vector((s * 3, 0, 0))) * .007 + q
            c = Vector((co.x, hip.y + (foot_y - hip.y) * t, co.z))
            d = Vector((0, co.y - c.y, .02)).normalized()
            return co + d * v
        lg.tube([p for a_, b_ in zip(line, line[1:]) for p in (a_, a_.lerp(b_, .5))] + [line[-1]], [w for a_, b_ in zip(rs, rs[1:]) for w in (a_, (a_ + b_) / 2)] + [rs[-1]], CLOTH, 20, sharp=80, warp=folds)
        seam = [folds(Vector((p.x, p.y + s * w * .97, p.z + .004))) for p, w in zip(line, rs)]          # double seam down the outer side
        lg.tube(seam, .0022, CLOTH.with_(colour=(.105, .085, .056)), 5)
        rows = [((.27, .040), .052, .048), ((.31, .020), .050, .060), ((.36, -.018), .044, .046), ((.42, -.032), .047, .034), ((.455, -.036), .040, .026), ((.478, -.040), .020, .014)]
        sole = -.070
        bm = bmesh.new()
        rings = [[bm.verts.new((x + (.0 if math.sin(a) > 0 else -.004), foot_y + s * .006 * k + w * math.cos(a), max(sole, z + h * math.sin(a) if math.sin(a) > 0 else z + (z - sole) * math.sin(a)))) for a in (2 * math.pi * j / 16 for j in range(16))]
                 for k, ((x, z), w, h) in enumerate(rows)]
        for A, B in zip(rings, rings[1:]):
            for j in range(16):
                bm.faces.new((A[j], A[(j + 1) % 16], B[(j + 1) % 16], B[j]))
        bm.faces.new(rings[0])
        bm.faces.new(rings[-1])
        lg.add(bm, Look("M_JeepParts", (.115, .062, .032), .55, dust=.9), sharp=60)
        for k in range(4):                                                                           # laces
            x, z = .325 + .026 * k, .066 - .024 * k
            lg.tube([(x, foot_y - .022, z), (x + .003, foot_y, z + .007), (x, foot_y + .022, z)], .0024, Look("M_JeepFabric", (.32, .26, .17), .9), 5)
    # latch and radio knobs: here, because this mesh keeps all its triangles and is only drawn in the cockpit
    XF = .3895
    lg.lathe([(.0150, .001), (.0150, -.0035), (.0128, -.0055), (.0120, -.0050), (.0112, -.0085), (0, -.0095)], STEEL.with_(dust=0, rough=.38, colour=(.30, .29, .27)), T((XF - .009, -.365, .395)) @ RX, 40)
    lg.box(XF - .0190, XF - .0180, -.3660, -.3640, .3885, .4015, BLACK.with_(dust=0), 0)                          # slot of the lock
    for y in (.0655, -.0855):
        lg.lathe([(.0145, 0), (.0145, -.004), (.0122, -.005), (.0118, -.013), (.0100, -.016), (0, -.016)], ZINC.with_(colour=(.26, .255, .245), rough=.42, dust=0), T((XF - .004, y - .0, .3055)) @ RX, 28)
        lg.box(XF - .0206, XF - .0198, y - .0009, y + .0009, .3085, .3155, RED.with_(dust=0), 0)
    lg.lathe([(0, .002), (.0145, .002), (.0145, -.005), (.0115, -.007), (0, -.007)], PLASTIC, T((XF, -.130, .306)) @ RX, 32)
    lg.lathe([(0, -.005), (.0090, -.005), (.0090, -.0076), (0, -.0076)], BLACK.with_(colour=(.003, .003, .003), rough=.9), T((XF, -.130, .306)) @ RX, 28)
    for y, c_ in ((.080, (.30, .020, .012)), (.052, (.32, .16, .012)), (.024, (.020, .16, .040))):
        lg.lathe([(0, .002), (.0062, .002), (.0062, -.0022), (.0050, -.0030), (0, -.0030)], STEEL.with_(rough=.4), T((XF, -.126, .340 + (y - .024) * 1.05 + .024)) @ RX, 24)
        lg.lathe([(0, -.0024), (.0048, -.0024), (.0030, -.0046), (0, -.0052)], Look("M_JeepParts", c_, .25, dust=0), T((XF, -.126, .340 + (y - .024) * 1.05 + .024)) @ RX, 24)
    # map, folded twice, soft from use: lies on the padding and hangs over its front edge
    way = [Vector(q_) for q_ in even([(p_[0], 0, p_[1]) for p_ in _spline([(.476, .5085), (.44, .5110), (.40, .5110), (.366, .5075), (.3465, .4960), (.3375, .4790), (.3366, .4710), (.3378, .4630)], 6)], 25)]
    def sheet(k, v, d=0.0):
        """point of the map: k = 0..4 folds along the way, v = 0..1 across"""
        f_ = k / 4 * (len(way) - 1)
        i_ = min(int(f_), len(way) - 2)
        q_, t_ = way[i_].lerp(way[i_ + 1], f_ - i_), (way[i_ + 1] - way[i_]).normalized()
        up_ = Vector((t_.z, 0, -t_.x))
        crease = (1 - abs((k + .5) % 1 - .5) * 2) ** 3 * (.0030 if int(k + .5) % 2 else -.0012) + (1 - min(1, abs(v - .5) * 8)) ** 2 * .0028
        curl = .013 * max(0, (v - .70) / .30) ** 2 * (k / 4) ** 2 + .008 * max(0, (.25 - v) / .25) ** 2 * (k / 4) ** 3
        wave = .0016 * noise.noise(Vector((k * 1.3, v * 4.5, 3))) + .0010 * noise.noise(Vector((k * 3.1, v * 9, 8)))
        return tuple(q_ + up_ * (max(.0006, .0012 + crease + wave) + curl - d) + Vector((0, -.022 - .182 * v - .008 * k / 4 + .0012 * noise.noise(Vector((k * 3, v * 2, 1))), 0)))
    PAPER = Look("M_JeepParts", (.50, .46, .38), .9, dust=0)
    nk, nv_ = 24, 12
    lg.skin([[sheet(k * 4 / nk, v / nv_, .0009) for v in range(nv_ + 1)] for k in range(nk + 1)], PAPER, solid=.0008, sharp=60)
    u0, v0, u1, v1 = region("map")
    bm = bmesh.new()
    lay = bm.loops.layers.uv.new("t")
    grid_ = [[bm.verts.new(sheet(k * 4 / nk, v / nv_)) for v in range(nv_ + 1)] for k in range(nk + 1)]
    table = {}
    for k in range(nk + 1):
        for v in range(nv_ + 1):
            table[tuple(round(x, 5) for x in grid_[k][v].co)] = (u0 + (u1 - u0) * v / nv_, v1 + (v0 - v1) * k / nk)
    for k in range(nk):
        for v in range(nv_):
            f_ = bm.faces.new((grid_[k][v], grid_[k][v + 1], grid_[k + 1][v + 1], grid_[k + 1][v]))
    bm.normal_update()
    for f_ in bm.faces:
        if f_.normal.z - f_.normal.x < 0:
            f_.normal_flip()
    def paper(co):                                                                                 # worn white along the folds
        k = min(((Vector(sheet(k_ * 4 / nk, .5)) - Vector((co.x, 0, co.z))).xz.length, k_ * 4 / nk) for k_ in range(nk + 1))[1]
        w_ = max(1 - abs(k - round(k)) * 7, 0) * (0 < round(k) < 4)
        return (1 + .20 * w_ + .10 * noise.noise(co * 60), 1 + .20 * w_ + .08 * noise.noise(co * 60), 1 + .22 * w_)
    lg.add(bm, ATLASL.with_(rough=.9, dust=0, colour=(.66, .62, .53)), sharp=80, recalc=False, uv=lambda co, n: min(((Vector(q_) - co).length_squared, uv_) for q_, uv_ in table.items())[1], tint=paper)
    # moulded hood over the two dials: one soft shell with a rolled lip, a seam and screws; it covers the plain box of the body
    HOODL = PLASTIC.with_(colour=(.030, .0295, .029), rough=.60, dust=.35)
    def arch(w_, h_, r_, x_, z0, top=0.0, n_=9):
        """open outline from the lower left over the top to the lower right"""
        out_ = [(x_, DY + w_, z0), (x_, DY + w_, z0 + .05)]
        for sg, a0 in ((1, 0), (-1, 90)):
            for i_ in range(n_ + 1):
                a_ = rad(a0 + 90 * i_ / n_)
                out_.append((x_, DY + sg * (w_ - r_) + r_ * math.cos(a_), DZ + h_ - r_ + r_ * math.sin(a_)))
        out_ += [(x_, DY - w_, z0 + .05), (x_, DY - w_, z0)]
        return [(p_[0] + top * sstep(DZ - .02, DZ + h_, p_[2]), p_[1], p_[2] + .0035 * (1 - ((p_[1] - DY) / w_) ** 2) * (p_[2] > DZ + h_ - .02)) for p_ in out_]
    zb = DZ - .098
    prof = [(.1830, .1085, .062, DX + .004), (.1840, .1095, .063, DX - .034), (.1865, .1125, .065, DX - .0405), (.1905, .1165, .069, DX - .0425), (.1950, .1205, .073, DX - .0400), (.1985, .1235, .076, DX - .032),
            (.2005, .1250, .078, DX - .010), (.2015, .1250, .079, DX + .030), (.2015, .1225, .079, DX + .075)]
    lg.skin([arch(a_, b_, c_, d_, zb, -.012 if d_ < DX - .03 else -.012 * max(0, (DX + .004 - d_) / .04)) for a_, b_, c_, d_ in prof], HOODL, sharp=70, recalc=False)
    for w_, h_, r_, x_, col_ in ((.2011, .1256, .0785, DX + .004, .006),):                         # seam between lip and hood
        lg.tube(arch(w_, h_, r_, x_, zb)[1:-1], .0013, BLACK.with_(colour=(col_,) * 3, rough=.9, dust=0), 5)
    for y_ in (-.110, .0, .110):                                                                   # three sunk screws on the top
        lg.lathe([(.0052, .0010), (.0046, .0016), (.0040, .0004), (0, .0002)], STEEL.with_(rough=.45, dust=.2), T((DX + .020, DY + y_, DZ + .1262 + .0035 * (1 - (y_ / .2) ** 2))) @ UPM, 14)
    for sg in (1, -1):                                                                             # bright rings that hold the glasses
        lg.lathe([(.0742, .0030), (.0742, -.0030), (.0760, -.0052), (.0785, -.0050), (.0802, -.0020), (.0805, .0010)], STEEL.with_(colour=(.20, .20, .20), rough=.30, dust=0), T((DX - .0045, DY + .08 * sg, DZ)) @ RX, 56)
    return lg.finish(ao=.25, dusty=lambda co, n: .16 + .35 * sstep(.15, .40, co.x) + .1 * noise.noise(co * 6), floor=.42)


SHIRT = Look("M_JeepFabric", (.105, .185, .290), .9, dust=.35)
TROUSERS = Look("M_JeepFabric", (.200, .165, .115), .9, dust=.6)
BOOT = Look("M_JeepParts", (.085, .046, .025), .6)
HAT = Look("M_JeepFabric", (.47, .385, .245), .9, dust=.3)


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
                 ("Steering", build_steering), ("Needle", build_needle), ("Legs", build_legs), ("Props", build_props)):
    if want(name):
        obs[name] = fn()
for k, v in sorted(STAT.items(), key=lambda q: -q[1])[:45]:
    print("STAT", k, v, open(__file__, encoding="utf-8").read().splitlines()[k - 1].strip()[:110])
print("steering at", tuple(SW), "tilt deg", math.degrees(TILT), "dials", DX, DY, DZ, "+-0.08")


def wear_pictures():
    """the body from the left and from above, 4 m x 2 m, as T_Jeep_Mud lies on it: red = creases, green = edges, blue = painted sheet"""
    ob, sc = obs["Body"], bpy.context.scene
    hidden = {o: o.hide_render for o in bpy.data.objects}
    for o in bpy.data.objects:
        o.hide_render = o is not ob
    old = list(ob.data.materials)
    for i, was in enumerate(old):
        m = bpy.data.materials.new("wear")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        N = lambda t: nt.nodes.new(t)      # noqa: E731
        ao, bv, geo, dot, inv, ed, mix, em, out = (N(t) for t in ("ShaderNodeAmbientOcclusion", "ShaderNodeBevel", "ShaderNodeNewGeometry", "ShaderNodeVectorMath", "ShaderNodeMath", "ShaderNodeMath", "ShaderNodeCombineColor", "ShaderNodeEmission", "ShaderNodeOutputMaterial"))
        ao.samples, ao.inputs["Distance"].default_value = 16, .022
        bv.samples, bv.inputs["Radius"].default_value = 8, .0045
        dot.operation, inv.operation, ed.operation = "DOT_PRODUCT", "SUBTRACT", "SUBTRACT"
        nt.links.new(bv.outputs[0], dot.inputs[0])
        nt.links.new(geo.outputs["Normal"], dot.inputs[1])
        inv.inputs[0].default_value = ed.inputs[0].default_value = 1
        nt.links.new(ao.outputs["AO"], inv.inputs[1])
        nt.links.new(dot.outputs["Value"], ed.inputs[1])
        nt.links.new(inv.outputs[0], mix.inputs[0])
        nt.links.new(ed.outputs[0], mix.inputs[1])
        mix.inputs[2].default_value = 1.0 if was.name == "M_JeepPaint" else 0.0
        nt.links.new(mix.outputs[0], em.inputs[0])
        nt.links.new(em.outputs[0], out.inputs[0])
        ob.data.materials[i] = m
    cam = bpy.data.objects.new("wearcam", bpy.data.cameras.new("wearcam"))
    bpy.context.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale, cam.data.clip_end = "ORTHO", 4.0, 20
    keep = sc.camera, sc.view_settings.view_transform
    sc.camera, sc.view_settings.view_transform = cam, "Raw"
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = 32, False
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 2048, 1024, 100
    for name, loc, rot in (("side", (0, 6, .25), (rad(90), 0, rad(180))), ("top", (0, 0, 6), (0, 0, 0))):
        cam.location, cam.rotation_euler = loc, rot
        sc.render.filepath = os.path.join(OUT, f"wear_{name}.png")
        bpy.ops.render.render(write_still=True)
    for i, m in enumerate(old):
        ob.data.materials[i] = m
    sc.camera, sc.view_settings.view_transform = keep
    for o, h in hidden.items():
        o.hide_render = h
    bpy.data.objects.remove(cam)


if "Body" in obs and "--noao" not in ARGS or "--wear" in ARGS:
    wear_pictures()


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
        put(obs["Axle"], (-AX, 0, HUB), (0, 0, math.pi))
    if "Spring" in obs:
        obs["Spring"].scale = (1, 1, .54)
        obs["Spring"].location = (AX, .50, -.29)
        put(obs["Spring"], (AX, -.50, -.29), scale=(1, 1, .54))
        put(obs["Spring"], (-AX, .50, -.29), scale=(1, 1, .54))
    if "Steering" in obs:
        obs["Steering"].location, obs["Steering"].rotation_euler = SW, (0, TILT, 0)
    if "Needle" in obs:
        obs["Needle"].location = (DX + .008, .40, .485)
        put(obs["Needle"], (DX + .008, .24, .485), (rad(60), 0, 0))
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
                               ("cockpit", (-.20, .32, .84), (.6, .30, .73), 80), ("dash", (-.20, .32, .84), (.35, .24, .52), 75), ("driver", (.95, 1.35, 1.0), (-.15, .32, .55), 45), ("face", (.30, .52, .84), (-.18, .33, .76), 40), ("grip", (-.10, .20, .78), (.15, .50, .56), 45), ("knuckles", (.75, .75, .75), (.17, .47, .56), 25), ("rearin", (-1.9, 1.1, 1.7), (-.5, 0, .2), 60), ("props", (-14, 30, 3), (0, 32, 2), 70)):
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
if "--probe" in ARGS:
    dg = bpy.context.evaluated_depsgraph_get()
    for a_ in range(0, 26, 3):
        o_ = Vector((.30, .52, .84))
        t_ = Vector((-.15, .32, .60 + a_ * .005))
        h_ = sc.ray_cast(dg, o_, (t_ - o_).normalized())
        print("PROBE", round(t_.z, 3), h_[0], [round(v, 3) for v in h_[1]], [round(v, 2) for v in h_[2]], h_[4].name if h_[4] else "", h_[4].data.materials[h_[4].data.polygons[h_[3]].material_index].name if h_[4] else "", "BACK" if h_[2].dot(t_ - o_) > 0 else "")
