"""Outside of the Eurofighter: airframe, control surfaces, landing gear with bays and doors, nozzles, canopy, pilot.

Run:  python Tools/make_eurofighter_livery.py
      blender -b -P Tools/build_eurofighter.py -- [out_dir] [--noao] [--shots hero,side,...]
The cockpit is built by build_eurofighter_cockpit.py. Shape: eurofighter_shape.py, texture layout: eurofighter_layout.py.

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on import). Origin = centre of gravity.
One FBX per moving part, its origin in the hinge (parts.json). Everything opaque uses M_EfLivery (atlas x vertex colour).
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eurofighter_layout as L  # noqa: E402
import eurofighter_shape as Q  # noqa: E402
from cessna_mesh import Mesh, boolean, raw  # noqa: E402
from eurofighter_shape import WZ, h, sx, sz, tx  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = args[0] if args and not args[0].startswith("-") else os.path.join(HERE, "out", "eurofighter")
SHOTS = args[args.index("--shots") + 1].split(",") if "--shots" in args else []
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
random.seed(3)
SLOTS = ["M_EfLivery", "M_EfGlass", "M_EfGlow", "M_EfFlame", "M_EfNavRed", "M_EfNavGreen", "M_EfNavWhite", "M_EfForm", "M_EfHaze"]
LIV, GLA, GLO, FLA, NR, NG, NW, FORM, HAZE = range(9)
WHITE = (1, 1, 1)
GROUND_MAIN, GROUND_NOSE = sz(390), sz(405)


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True                       # like the game
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def img(file, data=False):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(OUT, file))
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        return t
    if name == "M_EfLivery":
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        x = nt.nodes.new("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", "MULTIPLY"
        x.inputs[0].default_value = 1.0
        nt.links.new(img("T_Eurofighter_Livery.png").outputs[0], x.inputs[6])
        nt.links.new(vc.outputs[0], x.inputs[7])
        nt.links.new(x.outputs[2], b.inputs["Base Color"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(img("T_Eurofighter_Livery_ORM.png", True).outputs[0], sep.inputs[0])
        nt.links.new(sep.outputs[1], b.inputs["Roughness"])
        nt.links.new(sep.outputs[2], b.inputs["Metallic"])
        s2, c2, inv = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeCombineColor"), nt.nodes.new("ShaderNodeInvert")
        nt.links.new(img("T_Eurofighter_Livery_N.png", True).outputs[0], s2.inputs[0])
        nt.links.new(s2.outputs[0], c2.inputs[0])
        nt.links.new(s2.outputs[1], inv.inputs["Color"])
        nt.links.new(inv.outputs[0], c2.inputs[1])
        nt.links.new(s2.outputs[2], c2.inputs[2])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(c2.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
        return m
    col = {"M_EfGlass": (0.05, 0.05, 0.045), "M_EfGlow": (1.0, 0.38, 0.08), "M_EfFlame": (1, 0.5, 0.2), "M_EfNavRed": (0.9, 0.04, 0.03), "M_EfNavGreen": (0.04, 0.85, 0.2), "M_EfNavWhite": (0.9, 0.9, 0.86), "M_EfForm": (0.45, 0.50, 0.25), "M_EfHaze": (1, 1, 1)}[name]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = 0.05 if name == "M_EfGlass" else 0.3
    if name in ("M_EfGlass", "M_EfFlame", "M_EfHaze"):
        b.inputs["Alpha"].default_value = 0.25
        m.surface_render_method = "BLENDED"
    if name == "M_EfGlow":
        b.inputs["Emission Color"].default_value = (*col, 1)
        b.inputs["Emission Strength"].default_value = 1.0
    return m


MATS = [material(n) for n in SLOTS]


def paint(p, n):
    """texture place of a point of the body, by the direction its face looks at"""
    if abs(n.y) > 0.66:
        return L.paint_uv("left" if n.y > 0 else "right", p.x, p.z)
    return L.paint_uv("top" if n.z >= 0 else "bot", p.x, p.y)


class Ex(Mesh):
    """`mat`: "body" (projected paint), a region of the paint ("wtop", ...), a surface pattern ("white", ...) or a slot number"""

    def face(self, vs, mat, colour=WHITE, uvfn=None, smooth=True):
        if isinstance(mat, str):
            pat = mat
            if uvfn is None:
                ps = [v.co for v in vs]
                n = Vector()
                for i in range(len(ps)):
                    a, b = ps[i], ps[(i + 1) % len(ps)]
                    n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
                n = n.normalized() if n.length > 1e-12 else Vector((0, 0, 1))
                if pat == "body":
                    uvfn = lambda p: paint(p, n)      # noqa: E731
                elif pat in L.PAINT:
                    uvfn = (lambda p: L.paint_uv(pat, p.x, p.z)) if pat.startswith("fin") else (lambda p: L.paint_uv(pat, p.x, abs(p.y)))
                else:
                    t = L.SURF[pat][1]
                    r = L.SURF[pat][0]
                    ty = t * r[3] / r[2]
                    k = max(range(3), key=lambda i: abs(n[i]))
                    i, j = [(1, 2), (0, 2), (0, 1)][k]
                    cen = sum(ps, Vector()) / len(ps)
                    ci, cj = math.floor(cen[i] / t), math.floor(cen[j] / ty)
                    uvfn = lambda p: L.surf_uv(pat, p[i] / t - ci, p[j] / ty - cj)      # noqa: E731
            mat = LIV
        return super().face(vs, mat, colour, uvfn or (lambda p: (0.5, 0.5)), smooth)

    def place(self, M, fn, *a, **k):
        n = len(self.bm.verts)
        fn(*a, **k)
        self.bm.verts.ensure_lookup_table()
        for v in self.bm.verts[n:]:
            v.co = M @ v.co

    def rbox(self, c, size, r, mat, colour=WHITE, xf=None, seg=2):
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        for v in t.verts:
            v.co = Vector(v.co[k] * size[k] for k in range(3))
        if r:
            bmesh.ops.bevel(t, geom=t.edges[:] + t.verts[:], offset=min(r, min(size) * 0.48), segments=seg, affect="EDGES", profile=0.5)
        self.merge(t, mat, colour, None, Matrix.Translation(c) @ (xf or Matrix()), bool(r))

    def solid(self, rings, mat, colour=WHITE, uvfn=None, caps=(True, True), cap_mat=None):
        """closed skin through rings, faces turned outwards"""
        t = bmesh.new()
        vr = [[t.verts.new(p) for p in r] for r in rings]
        n = len(vr[0])
        for a, b in zip(vr, vr[1:]):
            for i in range(n):
                q = [a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]]
                if len({tuple(round(x, 6) for x in v.co) for v in q}) > 2:
                    t.faces.new(q)
        cf = [t.faces.new(r) for on, r in zip(caps, (vr[0], vr[-1])) if on]
        for f in cf:
            f.material_index = 1
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        m = {v: self.bm.verts.new(v.co) for v in t.verts}
        out = []
        for f in t.faces:
            if f.material_index:
                out.append(self.face([self.bm.verts.new(v.co) for v in f.verts], cap_mat or mat, colour, uvfn if not cap_mat else None, False))
            else:
                out.append(self.face([m[v] for v in f.verts], mat, colour, uvfn, True))
        t.free()
        return out


PARTS, INFO = {}, {}


def part(name, hinge=(0, 0, 0), axis=(1, 0, 0), **more):
    PARTS[name] = Ex()
    INFO[name] = {"hinge": list(hinge), "axis": list(axis), **more}
    return PARTS[name]


air = part("Airframe")


def box_ob(name, lo, hi):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((lo[k] + hi[k]) / 2 + v.co[k] * (hi[k] - lo[k]) for k in range(3))
    for f in bm.faces:
        f.material_index = 1
    return raw(name, bm)


# ------------------------------------------------------------------ holes: cockpit, wheel bays ---
H_M = Vector((sx(1470), 1.50, sz(287)))                 # hinge of the left main leg
C_M = Vector((sx(1478), 1.80, GROUND_MAIN + h(22)))     # left wheel
H_N = Vector((sx(1226), 0, sz(315)))
C_N = Vector((sx(1210), 0, GROUND_NOSE + h(17)))
BAY = {"L": (-0.70, 0.12, 0.05, 1.58), "R": (-0.70, 0.12, -1.58, -0.05), "N": (H_N.x - 1.62, H_N.x + 0.14, -0.21, 0.21)}
cut_main = [box_ob("CutL", (-0.70, 0.05, -3), (0.12, 1.60, -0.585)), box_ob("CutR", (-0.70, -1.60, -3), (0.12, -0.05, -0.585))]
cut_nose = box_ob("CutN", (BAY["N"][0], -0.21, -3), (BAY["N"][1], 0.21, -0.93))
bm = bmesh.new()                                        # cockpit: plan outline of the canopy, a little smaller
ps = [1030 + 4.6 * i for i in range(47)]
prof = [(sx(p), max(Q.canopy_half(p) - 0.028 - 0.05 * max(0.0, (1075 - p) / 45), 0.02)) for p in ps]
out = prof + [(x, -y) for x, y in reversed(prof)]
lo, hi = [bm.verts.new((x, y, -0.05)) for x, y in out], [bm.verts.new((x, y, 1.6)) for x, y in out]
bm.faces.new(lo), bm.faces.new(hi)
for i in range(len(out)):
    j = (i + 1) % len(out)
    bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.material_index = 1
cut_pit = raw("CutPit", bm)
cut_eng = []                                            # what stands behind the nozzles must not close them
for sgn in (1, -1):
    bm = bmesh.new()
    ends = [[bm.verts.new((x, sgn * h(30) + h(27.5) * math.cos(2 * math.pi * i / 48), sz(265.5) + h(27.5) * math.sin(2 * math.pi * i / 48))) for i in range(48)] for x in (sx(1716), sx(1790))]
    bm.faces.new(ends[0]), bm.faces.new(ends[1])
    for i in range(48):
        bm.faces.new((ends[0][i], ends[0][(i + 1) % 48], ends[1][(i + 1) % 48], ends[1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = 1
    cut_eng.append(raw("CutE", bm))


def add_cut(ob, cutters, mesh, skin, uvfn=None):
    """body minus cutters into `mesh`; walls of the bays get the bay paint"""
    bm = boolean(ob, cutters, "DIFFERENCE") if cutters else None
    if bm is None:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
    m = {v: mesh.bm.verts.new(v.co) for v in bm.verts}
    for f in bm.faces:
        if f.material_index == 1:
            mesh.face([mesh.bm.verts.new(v.co) for v in f.verts], "bay", WHITE if f.calc_center_median().z < -0.3 and f.calc_center_median().x > -4 else (0.1, 0.1, 0.1), None, False)
        else:
            mesh.face([m[v] for v in f.verts], skin(f) if callable(skin) else skin, WHITE, uvfn, True)
    bm.free()
    bpy.data.objects.remove(ob, do_unlink=True)


# ------------------------------------------------------------------ fuselage ---
NA = 46
ANG = Q.body_angles(NA)
PX = [866, 868.5, 872, 878, 886, 896, 908, 922, 938, 955, 972, 990] + [1006 + 13 * i for i in range(16)] + [1212, 1222, 1232, 1242, 1252, 1262] + [1272 + 8 * i for i in range(7)] + \
     [1332 + 16 * i for i in range(27)] + [1762]
PX = sorted(set(PX))
BODY = [(p, Q.body_ring(p, ANG)) for p in PX]


def full_ring(p, half):
    return [(sx(p), y, z) for y, z in half] + [(sx(p), -y, z) for y, z in half[-2:0:-1]]


bm = bmesh.new()
vr = [[bm.verts.new(q) for q in full_ring(p, r)] for p, r in BODY]
n = len(vr[0])
for a, b in zip(vr, vr[1:]):
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
bm.faces.new(vr[0]), bm.faces.new(vr[-1])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
add_cut(raw("Body", bm), cut_main + cut_eng + [cut_pit, cut_nose], air, "body")


def body_z(px, y, top=True):
    """height of the skin at a place of the plan view"""
    r = None
    for (p0, r0), (p1, r1) in zip(BODY, BODY[1:]):
        if p0 <= px <= p1:
            t = (px - p0) / (p1 - p0)
            r = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(r0, r1)]
            break
    if r is None:
        return None
    r = r[::-1] if top else r
    for a, b in zip(r, r[1:]):
        if a[0] - 1e-6 <= abs(y) <= b[0] + 1e-6:
            return a[1] + (b[1] - a[1]) * (abs(y) - a[0]) / max(b[0] - a[0], 1e-6)
    return None


# chin intake: the opening is a wide smile that follows the round belly above it
COWL = [(1160, 57.5, 325), (1175, 59, 325.5), (1200, 61.5, 325.5), (1225, 64, 324), (1250, 67, 322.8), (1275, 70.5, 322), (1300, 73.5, 321.4), (1322, 76, 320.8)]
MERGE = (1340, 1356, 1372, 1388, 1404, 1420, 1436)      # behind it the cowl sinks into the belly, no step


def cowl_ring(p, w, bot, inset=0.0, floor=0.0, m=30):
    fw, _, fm, fb = Q.at(Q.FUS, p)
    gap = 8.5 - 8.0 * Q._smooth((p - 1200) / 100)      # splitter gap: the boundary layer of the belly runs past the intake

    def top(y):
        q = min(abs(y) / fw, 0.93)
        v = fm + (fb - fm) * (1 - q ** 2.4) ** (1 / 2.4) + gap
        return max(v, 269.0)

    side = 291.0 + 6.5 * (1 - Q._smooth((p - 1160) / 85))      # drawn down in front: from the side one sees through the gap over the splitter plate
    pts = []
    for i in range(m + 1):                    # lower lip from right (-y) to left
        a = math.pi * i / m
        u = -math.cos(a)
        y = u * w
        e = abs(u) ** 2.15                     # smiling lip: deep in the middle, drawn up at the corners
        pts.append((y, bot - (bot - side) * e))
    tw = w - 1.5
    for i in range(1, m):
        y = tw * math.cos(math.pi * i / m)
        pts.append((y, min(top(y), side - 7) if abs(y) < tw * 0.985 else side - 9))
    if inset or floor:
        c = []
        k = len(pts)
        for i in range(k):
            a, b = pts[i - 1], pts[(i + 1) % k]
            d = Vector((b[0] - a[0], b[1] - a[1]))
            nn = Vector((-d.y, d.x)).normalized()                # pixels: z down, path right -> bottom -> left -> top
            q = (pts[i][0] - nn.x * inset, pts[i][1] - nn.y * inset)
            c.append(q)
        pts = [(y, min(z, bot - inset - floor * (1 - min(abs(y) / w, 1) ** 4))) for y, z in c]
    rake = max(0.0, 1 - (p - 1160) / 70)
    out_ = []
    for y, z in pts:
        d = (z - 272) / (326 - 272)
        out_.append(Vector((sx(p + rake * 34 * math.copysign(abs(d) ** 1.7, d)), h(y), sz(z))))
    return out_


def merged(p):
    """cowl on its way into the body: every point runs along its ray to just below the skin"""
    k, c = Q._smooth((p - 1322) / 110), Q.body_centre(p)
    out_ = []
    for v in cowl_ring(p, COWL[-1][1] + (p - 1322) * 0.02, COWL[-1][2]):
        y, z = v.y / Q.S, Q.CZ - v.z / Q.S - c
        a, r = math.atan2(abs(y), z), math.hypot(y, z)
        q = r + (min(r, Q.body_radius(p, a) - 1.2) - r) * k
        out_.append(Vector((sx(p), h(y * q / max(r, 1e-6)), sz(c + z * q / max(r, 1e-6)))))
    return out_


rows = [cowl_ring(*r) for r in COWL] + [merged(p) for p in MERGE]
r0 = COWL[0]
fr = [cowl_ring(*r0, inset=i) for i in (0.55, 1.5, 2.7)]
for j, d in enumerate((0.020, 0.030, 0.018)):
    fr[j] = [v + Vector((d, 0, 0)) for v in fr[j]]
inner = [cowl_ring(p, w, b, inset=i, floor=fl) for p, w, b, i, fl in ((1164, 57.8, 325, 3.3, 0), (1176, 59, 325.4, 3.5, 2), (1195, 61, 325.4, 3.4, 9), (1222, 63.5, 324, 3.8, 11), (1262, 68.5, 322.4, 4.5, 11))]
rings = inner[::-1] + fr[::-1] + rows
nd = len(inner) - 1
bm = bmesh.new()
vr = [[bm.verts.new(q) for q in r] for r in rings]
n = len(vr[0])
for k, (a, b) in enumerate(zip(vr, vr[1:])):
    for i in range(n):
        f = bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
        f.material_index = 2 if k < nd else 0
f = bm.faces.new(vr[0])
f.material_index = 3
t = bm.faces.new(vr[-1])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
print("COWL volume error", bm.calc_volume(signed=True), sum(not e.is_manifold for e in bm.edges))
ob = raw("Cowl", bm)
for nme in ("Duct", "End"):
    ob.data.materials.append(bpy.data.materials.new(nme))


def duct_uv(p):
    d = min(max((sx(1160) - p.x) / 1.7, 0), 1)
    return L.surf_uv("duct", (p.y / 1.1 + 1) / 2, 1 - d)


bmc = boolean(ob, [cut_nose], "DIFFERENCE")
bpy.data.objects.remove(ob, do_unlink=True)
vm = {}
for f in bmc.faces:
    k = f.material_index
    if k == 1:
        air.face([air.bm.verts.new(v.co) for v in f.verts], "bay", WHITE, None, False)
    elif k == 0 and f.calc_center_median().x < sx(1435.5) and abs(f.normal.x) > 0.95:
        continue
    else:
        air.face([vm.get((v, k)) or vm.setdefault((v, k), air.bm.verts.new(v.co)) for v in f.verts], "body" if k == 0 else "duct", WHITE if k != 3 else (0.02, 0.02, 0.02), None if k == 0 else duct_uv, True)
bmc.free()
# splitter in the middle and the wedge that leads the boundary layer away
air.solid([[(sx(p) + dx, y, sz(z)) for p, z in ((1163, 288), (1184, 325), (1262, 324), (1262, 285))] for y, dx in ((h(1.5), -0.03), (h(0.8), 0.0), (0, 0.012), (-h(0.8), 0.0), (-h(1.5), -0.03))], "duct", (0.9, 0.9, 0.9))
rings = []
for p, w, z1 in ((1166, 0.6, 283), (1178, 5, 289), (1200, 18, 288.5), (1230, 32, 288), (1270, 42, 287), (1300, 44, 287)):
    rings.append([(sx(p), h(a), sz(b)) for a, b in ((-w, 268), (-w, z1 - 4), (-w * 0.5, z1), (w * 0.5, z1), (w, z1 - 4), (w, 268))])
air.solid(rings, "dark", (1.6, 1.6, 1.7))

# ------------------------------------------------------------------ wings ---


def surface(mesh, stations, mats, colour=WHITE, n=12, nose=False, tail=False, up=(0, 0, 1), caps=(True, True), cove=0.0):
    """lifting surface; stations: (leading edge, trailing edge, from, to, thickness); mats: patterns of the upper and lower side"""
    up = Vector(up)
    rings = []
    for le, te, a, b, th in stations:
        ch = (te - le).length
        fr_ = [a + (b - a) * 0.5 * (1 - math.cos(math.pi * i / n)) for i in range(n + 1)]
        hi_ = [le.lerp(te, x) + up * Q.wing_half(x, th) * ch for x in fr_]
        lo_ = [le.lerp(te, x) - up * Q.wing_half(x, th) * ch for x in fr_]
        if nose:                                # round leading edge of a flap
            t = Q.wing_half(a, th) * ch
            hi_[0], lo_[0] = le.lerp(te, a + 0.35 * t / ch) + up * t * 0.72, le.lerp(te, a + 0.35 * t / ch) - up * t * 0.72
            hi_ = [le.lerp(te, a) + up * t * 0.25] + hi_
            lo_ = [le.lerp(te, a) - up * t * 0.25] + lo_
        rings.append(hi_ + ([] if b == 1 or not cove else [le.lerp(te, b - cove / ch)]) + lo_[::-1])
    k = len(rings[0])
    t = bmesh.new()
    vr_ = [[t.verts.new(p) for p in r] for r in rings]
    for a, b in zip(vr_, vr_[1:]):
        for i in range(k):
            f = t.faces.new((a[i], a[(i + 1) % k], b[(i + 1) % k], b[i]))
            f.material_index = 0 if i < k // 2 else 1
    for on, r in zip(caps, (vr_[0], vr_[-1])):
        if on:
            f = t.faces.new(r)
            f.material_index = 2
    bmesh.ops.recalc_face_normals(t, faces=t.faces)
    m = {v: mesh.bm.verts.new(v.co) for v in t.verts}
    for f in t.faces:
        if f.material_index == 2:
            mesh.face([mesh.bm.verts.new(v.co) for v in f.verts], "plain", (0.55, 0.55, 0.55), None, False)
        else:
            mesh.face([m[v] for v in f.verts], mats[0 if f.normal.dot(up) > 0 else 1], colour, None, True)
    t.free()


YI, YO = h(80), h(339)
MISSILES = {   # length, radius, nose (fraction, radius), dark part of the nose, bands, fins (from the nose, chord at the root, at the tip, sweep, span)
    "short": (2.94, 0.0635, ((0, 0.10), (0.008, 0.42), (0.020, 0.66), (0.038, 0.82), (0.060, 0.90), (0.075, 1.0)), 0.040, ((0.30, 0.020, (0.42, 0.20, 0.06)), (0.56, 0.018, (0.85, 0.60, 0.06))),
              ((1.05, 1.20, 1.02, 0.10, 0.075), (2.58, 0.30, 0.20, 0.10, 0.165))),
    "long": (3.66, 0.089, ((0, 0.04), (0.012, 0.22), (0.035, 0.46), (0.065, 0.70), (0.100, 0.90), (0.135, 1.0)), 0.100, ((0.33, 0.016, (0.85, 0.60, 0.06)), (0.60, 0.016, (0.42, 0.20, 0.06))),
             ((1.62, 0.34, 0.05, 0.29, 0.165), (3.22, 0.30, 0.17, 0.13, 0.20))),
}


def missile(x, y, z, kind):
    """light grey body with a dark seeker, coloured bands, joints between its sections, four wings and four fins in an X"""
    ln, r, nose, dark, bands, fins = MISSILES[kind]
    ring = lambda f, k: [(x - f * ln, y + r * k * math.cos(2 * math.pi * i / 12), z + r * k * math.sin(2 * math.pi * i / 12)) for i in range(12)]      # noqa: E731
    front = [q for q in nose if q[0] <= dark]
    kd = front[-1][1]
    air.solid([ring(f, k) for f, k in front], "dark", (0.9, 0.9, 1.0), caps=(True, False))
    air.solid([ring(front[-1][0], kd * 1.03)] + [ring(f, k) for f, k in nose if f > dark] + [ring(f, 1.0) for f in (0.30, 0.55, 0.80, 0.965)] + [ring(0.97, 0.86), ring(1.0, 0.80)], "white", (0.92, 0.93, 0.95), caps=(False, True), cap_mat="dark")
    for f, w, col in bands:
        air.solid([ring(f, 1.02), ring(f + w, 1.02)], "white", col, caps=(False, False))
    for d0, c0, c1, sw, sp in fins:
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            o_, t_ = Vector((0, math.cos(a), math.sin(a))), Vector((0, -math.sin(a), math.cos(a)))
            rr = []
            for q, le, c_, th in ((r * 0.9, d0, c0, 0.006), (r + sp, d0 + sw, c1, 0.003)):
                b = Vector((x, y, z)) + o_ * q
                rr.append([b - Vector((le, 0, 0)), b - Vector((le + c_ * 0.4, 0, 0)) + t_ * th, b - Vector((le + c_, 0, 0)), b - Vector((le + c_ * 0.4, 0, 0)) - t_ * th])
            air.solid(rr, "white", (0.80, 0.81, 0.84))


for sgn, tag in ((1, "L"), (-1, "R")):
    def st(y, a, b, grow=0.0):
        le, te, hi = Q.wing_frac(y)
        f = (le - hi) / (le - te)
        g = 0.024 / (le - te)
        z = Q.wing_z(y)
        return (Vector((le + grow, sgn * y, z)), Vector((te, sgn * y, z)), 0 if a == 0 else f - g, f + 0.2 * g if b == 0.5 else b, Q.wing_thick(y) + grow * 0.35)
    # main box with the wheel bay cut out
    ys = sorted([h(50) + (YO - h(50)) * k / 10 for k in range(11)] + [h(q) + e for q in (140, 207, 272) for e in (-0.16, -0.065, 0.0, 0.065, 0.16)] + [h(77)])      # closer beside the pylons: the baked shade sits there
    ys = [y for i, y in enumerate(ys) if i == 0 or y - ys[i - 1] > 0.02]
    tmp = Ex()
    surface(tmp, [st(y, 0, 0.5) for y in ys], ("wtop", "wbot"), n=18, cove=0.045)
    me = bpy.data.meshes.new("W")
    bmesh.ops.remove_doubles(tmp.bm, verts=tmp.bm.verts[:], dist=1e-5)
    for f in tmp.bm.faces:
        f.material_index = 0
    tmp.bm.to_mesh(me)
    tmp.bm.free()
    for nme in ("Skin", "Cut"):
        me.materials.append(bpy.data.materials[nme])
    ob = bpy.data.objects.new("W", me)
    bpy.context.collection.objects.link(ob)
    cutter = cut_main[0 if sgn > 0 else 1]
    add_cut(ob, [cutter], air, lambda f: "wtop" if f.normal.z > 0 else "wbot")
    surface(air, [st(h(50), 0.5, 1), st(YI - 0.006, 0.5, 1)], ("wtop", "wbot"))
    # slats: shells a little larger than the nose of the wing, in two pieces
    for a, b in ((h(88), h(206)), (h(207.6), h(334))):
        surface(air, [st(a + (b - a) * k / 4, 0, 0.115, 0.016) for k in range(5)], ("wtop", "wbot"), (0.93, 0.93, 0.94), n=8)
    # flaperon, inner and outer half in one part
    hin = Vector((Q.wing_frac(YI)[2], sgn * YI, WZ))
    hout = Vector((Q.wing_frac(YO)[2], sgn * YO, Q.wing_z(YO)))
    fl = part("Flaperon" + tag, hin, (hout - hin).normalized() * sgn)
    for a, b in ((YI, h(208)), (h(209), YO - 0.012)):
        surface(fl, [st(a + (b - a) * k / 3, 0.5, 1) for k in range(4)], ("wtop", "wbot"), nose=True, n=8)
    # wing-tip pods
    pod = [(1571, 0.6), (1574, 2.2), (1582, 4.4), (1596, 6.4), (1615, 7.6), (1650, 8.2), (1700, 8.0), (1722, 7.5), (1727, 7.2)]
    zt, yt = Q.wing_z(YO), sgn * h(340.4)
    pr = [(tx(p), h(r)) for p, r in Q.catmull(pod, 9)]
    air.solid([[(x, yt + r * math.cos(2 * math.pi * i / 20), zt + r * math.sin(2 * math.pi * i / 20)) for i in range(20)] for x, r in pr], "plain", (0.86, 0.87, 0.88), cap_mat="dark",
              uvfn=lambda p: L.surf_uv("plain", ((tx(1571) - p.x) / 2.5), 0.5 + 0.45 * math.atan2(p.z - zt, abs(p.y) - abs(yt)) / math.pi))
    air.solid([[(x, yt + r * math.cos(2 * math.pi * i / 20), zt + r * math.sin(2 * math.pi * i / 20)) for i in range(20)] for x, r in ((tx(1600), h(7.0)), (tx(1603), h(7.35)), (tx(1606), h(7.6)))], "dark", caps=(False, False))
    air.solid([[(x, yt + r * math.cos(2 * math.pi * i / 16), zt + r * math.sin(2 * math.pi * i / 16)) for i in range(16)] for x, r in ((tx(1726), h(5.6)), (tx(1733), h(5.0)), (tx(1735), h(3)))], "metal", (0.4, 0.4, 0.4))
    # pylons with their launchers
    for yy, x0, x1, dp, wd, rail in ((186, -0.72, -2.62, 0.40, 0.075, 1), (268, -1.10, -2.80, 0.33, 0.066, 1)):
        y, zc = sgn * h(yy), Q.wing_z(h(yy))
        le = Q.wing_frac(h(yy))[0]
        x0 = min(x0, le - 0.35)
        rr = []
        for v, grow, sh in ((0.0, 1.0, 0.0), (0.45, 1.0, 0.10), (0.9, 0.98, 0.20), (1.0, 0.80, 0.24)):
            ring_ = []
            for i in range(16):
                a = 2 * math.pi * i / 16
                cx_, s = math.cos(a), math.sin(a)
                ring_.append((((x0 + x1) / 2 - sh * 0.5) + (abs(x0 - x1) / 2 - sh * 0.5) * math.copysign(abs(cx_) ** 0.8, cx_), y + wd * grow * math.copysign(abs(s) ** 0.75, s), zc - 0.05 - v * dp))
            rr.append(ring_)
        air.solid(rr, "plain", (1.16, 1.17, 1.18))
        if rail:
            for q in (1,):
                air.rbox((x1 + 0.95, y, zc - 0.05 - dp - 0.045), (2.05, 0.085, 0.085), 0.025, "plain", (0.75, 0.76, 0.77))
                air.rbox((x1 + 0.95, y, zc - 0.05 - dp - 0.095), (1.9, 0.035, 0.02), 0.005, "metal", (0.35, 0.35, 0.35))
                mz = zc - 0.05 - dp - 0.105 - 0.022 - 0.0635
                missile(x1 + 0.95 + 1.20, y, mz, "short")
                for e_ in (-0.62, 0.05, 0.60):            # shoes that hang in the rail
                    air.rbox((x1 + 0.95 + e_, y, mz + 0.0635 + 0.012), (0.09, 0.028, 0.034), 0, "metal", (0.45, 0.45, 0.46))
        else:
            for q in (-0.35, 0.35):
                air.rbox(((x0 + x1) / 2 - 0.1 + q, y, zc - 0.05 - dp - 0.03), (0.16, 0.09, 0.06), 0.015, "metal", (0.35, 0.35, 0.35))
            missile((x0 + x1) / 2 + 1.70, y, zc - 0.05 - dp - 0.062 - 0.089, "long")
    yb_, zb_ = sgn * 0.60, max(body_z(Q.px_of(x_), 0.60, False) for x_ in (-1.2, -2.0, -2.8, -3.6)) - 0.020
    missile(-0.90, yb_, zb_, "long")                     # half sunk into the belly
    # flap drive fairings under the wing
    for yy in (112, 172, 240, 300):
        le, te, hi = Q.wing_frac(h(yy))
        zc = Q.wing_z(h(yy)) - 0.055
        fk = 1.35 - 0.0022 * (yy - 112)      # housings of the actuators
        fp = [(hi + 1.05 * fk, 0.008), (hi + 0.88 * fk, 0.03 * fk), (hi + 0.45, 0.066 * fk), (hi + 0.05, 0.080 * fk), (hi - 0.28, 0.056 * fk), (hi - 0.50, 0.020), (hi - 0.54, 0.004)]
        air.solid([[(x, sgn * h(yy) + r * 0.8 * math.cos(2 * math.pi * i / 14), zc + r * math.sin(2 * math.pi * i / 14)) for i in range(14)] for x, r in fp], "plain")
    # canard on its spindle, 14 degrees down
    r0, r1 = h(34), h(123)
    cz0, cz1 = sz(249), sz(272)
    le0, le1 = Vector((tx(1033), sgn * r0, cz0)), Vector((tx(1122), sgn * r1, cz1))
    te0, te1 = Vector((tx(1130), sgn * r0, cz0)), Vector((tx(1154), sgn * r1, cz1))
    q = (h(43) - r0) / (r1 - r0)
    le0, te0 = le0.lerp(le1, (h(39) - r0) / (r1 - r0)), te0.lerp(te1, (h(45) - r0) / (r1 - r0))
    nrm = (Vector((0, 0, 1)) + Vector((0, sgn, 0)) * ((cz0 - cz1) / (r1 - r0))).normalized()
    piv = Vector((tx(1106), sgn * h(43), cz0 + (cz1 - cz0) * q))
    cn = part("Canard" + tag, piv, (0, 1, 0))
    stc = []
    for k in range(7):
        a = k / 6
        stc.append((le0.lerp(le1, a), te0.lerp(te1, a), 0, 1, 0.050 - 0.012 * a))
    e = 0.985                                   # rounded tip
    stc.append((le1.lerp(te1, 0.03) + (le1 - le0).normalized() * 0.012, te1.lerp(le1, 0.02) + (te1 - te0).normalized() * 0.012, 0, 1, 0.012))
    surface(cn, stc, ("canard", "canard"), (0.80, 0.80, 0.81), up=nrm, n=12)
    cn.solid([[(piv.x + r * 1.7 * math.cos(2 * math.pi * i / 20), piv.y + sgn * d, piv.z - abs(d + 0.0) * 0.25 + r * math.sin(2 * math.pi * i / 20)) for i in range(20)] for d, r in ((-0.10, 0.085), (0.02, 0.080), (0.10, 0.055), (0.17, 0.020))], "plain")
    # fairing on the body around the spindle
    ring0 = []
    for d, r in ((-0.10, 0.150), (-0.045, 0.140), (-0.015, 0.118), (-0.005, 0.10)):
        ring0.append([(piv.x + r * 2.3 * math.cos(2 * math.pi * i / 24), piv.y + sgn * d, piv.z + 0.015 + r * math.sin(2 * math.pi * i / 24)) for i in range(24)])
    air.solid(ring0, "body", caps=(False, True))
    # small strake below the canopy
    surface(air, [(Vector((sx(1150), sgn * h(43), sz(240))), Vector((sx(1222), sgn * h(48), sz(242))), 0, 1, 0.05), (Vector((sx(1168), sgn * h(54), sz(243))), Vector((sx(1218), sgn * h(56), sz(243))), 0, 1, 0.03)], ("plain", "plain"), n=6)

# ------------------------------------------------------------------ fin ---


def fin_st(py, a, b):
    le = 1613 + (191 - py) * (1800 - 1613) / (191 - 55.5)
    if py < 50:
        le += (50 - py) ** 2 * 0.22
    te = 1797 + (222 - py) * (1882 - 1797) / (222 - 42)
    hi = 1745 + (217 - py) * (1838 - 1745) / (217 - 62)
    f = (hi - le) / (te - le)
    g = 0.011 / ((te - le) * Q.S)
    return (Vector((sx(le), 0, sz(py))), Vector((sx(te), 0, sz(py))), 0 if a == 0 else f - g, f + 0.2 * g if b != 1 else 1, 0.05)


fm = ("finl", "finr")
surface(air, [fin_st(232 - 170.5 * k / 8, 0, .5) for k in range(9)], fm, up=(0, 1, 0), n=12, caps=(False, False), cove=0.030)
surface(air, [fin_st(p, 0, 1) for p in (62.2, 56, 50, 46, 42, 39.5, 37.8)], fm, up=(0, 1, 0), n=14)
hb, ht = Vector((sx(1745), 0, sz(217))), Vector((sx(1838), 0, sz(62)))
rud = part("Rudder", hb, (ht - hb).normalized())
surface(rud, [fin_st(213.5 - 151 * k / 6, .5, 1) for k in range(7)], fm, up=(0, 1, 0), nose=True, n=8)
# base of the fin: runs on under the rudder and ends in the brake parachute's box
rings = []
for p, w, t in ((1600, 6, 214), (1640, 9, 212), (1700, 10, 213.5), (1760, 9.8, 214.8), (1800, 8.8, 215.6), (1826, 7.6, 217.5), (1834, 6.4, 219)):
    rings.append([(sx(p), y, z) for y, z in Q.ring2(24, h(w), sz(t), sz(t + 8), sz(t + 26 - max(0, p - 1762) * 0.12), 3, 2.6)])
air.solid(rings, "body", cap_mat="dark")
# heat-exchanger scoop in front of the fin
sc_ = lambda i: [[(sx(p), y, z) for y, z in Q.ring2(28, h(w - i), sz(t + i), sz((t + b) / 2), sz(b), 4, 4)] for p, w, t, b in ((1576, 11, 191, 213), (1600, 11.5, 190.5, 217), (1650, 9, 192, 224), (1720, 4, 200, 226))]      # noqa: E731
o_, i_ = sc_(0), sc_(1.4)
air.solid(o_, "body", caps=(False, True))
air.solid([o_[0], [(x + 0.012, y, z) for x, y, z in sc_(0.7)[0]], i_[0]], "body", (0.8, 0.8, 0.8), caps=(False, False))
nn = len(air.bm.faces)
fs = air.solid([i_[0], [(x - 0.35, y * 0.9, z) for x, y, z in i_[0]]], "duct", (0.35, 0.35, 0.35), caps=(False, True))
bmesh.ops.reverse_faces(air.bm, faces=fs)

# airbrake: door behind the canopy, on the spine; a dark well below it
ab = part("Airbrake", (sx(1285), 0, body_z(1285, 0) + 0.004), (0, 1, 0))


def door(mesh, x0_, x1_, y0, y1, zf, off, thick, nx, ny, mat, back="bay", colour=WHITE, xf=None, rim_mat="plain"):
    """plate that follows a skin; zf(x, y) = height of the skin; off outwards (sign gives the side)"""
    s = 1 if off > 0 else -1
    end = lambda e, y: e(y) if callable(e) else e      # noqa: E731  (front and rear edge may run slanted)
    ys_ = [y0 + (y1 - y0) * j / ny for j in range(ny + 1)]
    g = [[Vector((end(x0_, y) + (end(x1_, y) - end(x0_, y)) * i / nx, y, 0)) for y in ys_] for i in range(nx + 1)]
    outer = [[Vector((p.x, p.y, zf(p.x, p.y) + off)) for p in r] for r in g]
    inn = [[p - Vector((0, 0, s * thick)) for p in r] for r in outer]

    def quad(ps, m, uvfn=None):
        vs = [mesh.bm.verts.new(p) for p in ps]
        f = mesh.face(vs, m, colour, uvfn, m == mat)
        return f
    vo = {}
    for i in range(nx):
        for j in range(ny):
            k = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if s < 0:
                k = k[::-1]
            vs = [vo.get(c) or vo.setdefault(c, mesh.bm.verts.new(outer[c[0]][c[1]])) for c in k]
            mesh.face(vs, mat(outer[i][j]) if callable(mat) else mat, colour, None, True)
            quad([inn[c[0]][c[1]] for c in k[::-1]], back)
    rim = [(i, 0) for i in range(nx + 1)] + [(nx, j) for j in range(1, ny + 1)] + [(i, ny) for i in range(nx - 1, -1, -1)] + [(0, j) for j in range(ny - 1, 0, -1)]
    for a, b in zip(rim, rim[1:] + rim[:1]):
        q = [outer[a[0]][a[1]], outer[b[0]][b[1]], inn[b[0]][b[1]], inn[a[0]][a[1]]]
        quad(q if s < 0 else q[::-1], rim_mat)


zt_ = lambda x, y: body_z(Q.px_of(x), y)      # noqa: E731
door(ab, sx(1390), sx(1285), -h(19), h(19), zt_, 0.006, 0.030, 8, 8, "body", "white")
ab.tube([(sx(1330), 0, body_z(1330, 0) - 0.03), (sx(1350), 0, body_z(1350, 0) - 0.05)], 0.02, "metal", n=8)
for i in range(4):
    ab.rbox((sx(1300 + i * 24), 0, body_z(1300 + i * 24, 0) - 0.045), (0.02, 0.46, 0.03), 0, "white")

# ------------------------------------------------------------------ engines ---
glow, flame, haze = part("Glow"), part("Flame", (sx(1808), 0, sz(265.5))), part("Haze", (sx(1808), 0, sz(265.5)))
NP = 15
NE = 45                                                 # three corners for each leaf
for sgn in (1, -1):
    y0, z0 = sgn * h(30), sz(265.5)

    def ringp(x, r, n=NE, ph=0.0):
        return [(x, y0 + r * math.cos(2 * math.pi * (i + ph) / n), z0 + r * math.sin(2 * math.pi * (i + ph) / n)) for i in range(n)]
    nuv = lambda name, x0, x1, rep: (lambda p: L.surf_uv(name, ((math.atan2(p.z - z0, p.y - y0) / (2 * math.pi) + 1) * rep) % 1.0, (p.x - x1) / (x0 - x1)))      # noqa: E731

    def turned(prof, name, colour, n=NE, rep=1, flip=False, caps=(False, False)):
        """surface of revolution with a clean texture seam"""
        rr = [[Vector(q) for q in ringp(x, r, n)] for x, r in prof]
        ln = [0.0]
        for (xa, ra), (xb, rb) in zip(prof, prof[1:]):
            ln.append(ln[-1] + math.hypot(xa - xb, ra - rb))
        vs = [[air.bm.verts.new(q) for q in r] for r in rr]
        for k in range(len(prof) - 1):
            for i in range(n):
                j = (i + 1) % n
                q = [(k, i, i), (k, j, i + 1), (k + 1, j, i + 1), (k + 1, i, i)]
                if not flip:
                    q = q[::-1]
                f_ = air.face([vs[a][b] for a, b, _ in q], name, colour, lambda p: (0, 0), True)
                for lp, (a, _, u) in zip(f_.loops, q):
                    w_ = u * rep / n
                    w_ -= math.floor(i * rep / n)
                    lp[air.uv].uv = L.surf_uv(name, w_, 1 - ln[a] / ln[-1])
    turned([(sx(1744), h(31.4)), (sx(1760), h(30.6)), (sx(1770), h(29.6)), (sx(1774), h(29.0)), (sx(1774), h(27.6))], "hot", WHITE, rep=2)      # hot steel shroud
    turned([(sx(1774), h(27.6)), (sx(1768), h(27.2))], "dark", WHITE)
    # outer petals: wide leaves with narrow seals set deeper between them
    ax = [(1769, 27.6), (1776, 27.5), (1786, 26.7), (1798, 25.3), (1808, 23.9), (1813, 23.0)]
    for i in range(NP):
        for wd, dr, name, colour in ((0.72, 0.0, "nozzle", WHITE), (0.40, -0.9, "nozzle", (0.45, 0.45, 0.47))):
            c0 = 2 * math.pi * (i + (0 if dr == 0 else 0.5)) / NP
            hw = math.pi / NP * wd
            rows = []
            for p, r in ax:
                row = []
                for u in (-1, -0.9, 0, 0.9, 1):
                    a = c0 + hw * u
                    rr_ = h(r + dr + (0.55 * (1 - u * u) if dr == 0 else 0) - (0.9 if abs(u) == 1 else 0))
                    row.append((sx(p), y0 + rr_ * math.cos(a), z0 + rr_ * math.sin(a)))
                rows.append(row)
            vs = [[air.bm.verts.new(q) for q in r] for r in rows]
            for k in range(len(rows) - 1):
                for j in range(4):
                    f_ = air.face((vs[k][j], vs[k + 1][j], vs[k + 1][j + 1], vs[k][j + 1]), name, colour, lambda p: (0, 0), True)
                    for lp, (a, b) in zip(f_.loops, ((k, j), (k + 1, j), (k + 1, j + 1), (k, j + 1))):
                        lp[air.uv].uv = L.surf_uv(name, (i % 5 + 0.08 + 0.84 * b / 4) / 5, 1 - a / (len(rows) - 1))
    # inside: divergent petals, throat, convergent part, flame holder in front of the glowing face
    turned([(sx(1813), h(22.9)), (sx(1812.6), h(21.9)), (sx(1800), h(20.6)), (sx(1786), h(18.9)), (sx(1780), h(18.6))], "nozzle", (0.60, 0.56, 0.54), n=45, rep=3, flip=False)
    turned([(sx(1811), h(23.15)), (sx(1813.4), h(23.25)), (sx(1814.6), h(22.9)), (sx(1814.6), h(22.3)), (sx(1813), h(21.85)), (sx(1810), h(21.6))], "hot", (0.42, 0.38, 0.36), n=45, rep=2)      # round lip over the ends of the leaves
    turned([(sx(1780), h(18.6)), (sx(1768), h(20.0)), (sx(1740), h(21.5)), (sx(1722), h(21.5))], "hot", (0.13, 0.11, 0.10), n=36, rep=2)
    for r in (0.10, 0.20, 0.295):
        rr = [[(sx(1727) + 0.02 * math.cos(b), y0 + (r + 0.013 * math.sin(b)) * math.cos(2 * math.pi * i / 32), z0 + (r + 0.013 * math.sin(b)) * math.sin(2 * math.pi * i / 32)) for b in (0, 1.57, 3.14, 4.71)] for i in range(33)]
        air.solid(rr, "metal", (0.25, 0.22, 0.2), caps=(False, False))
    for i in range(10):
        a = 2 * math.pi * i / 10
        air.tube([(sx(1727), y0 + 0.05 * math.cos(a), z0 + 0.05 * math.sin(a)), (sx(1727), y0 + 0.33 * math.cos(a), z0 + 0.33 * math.sin(a))], 0.009, "metal", (0.25, 0.22, 0.2), n=5)
    gl = [[glow.bm.verts.new(q) for q in ringp(sx(1723), h(21.4) * k, 40)] for k in (1.0, 0.66, 0.33, 0.02)]      # its picture is drawn by the material
    for k in range(3):
        for i in range(40):
            f_ = glow.face((gl[k][i], gl[k + 1][i], gl[k + 1][(i + 1) % 40], gl[k][(i + 1) % 40]), GLO, WHITE, None, False)
            f_.normal_update()
            if f_.normal.x > 0:
                f_.normal_flip()
            for lp in f_.loops:
                lp[glow.uv].uv = (0.5 + (lp.vert.co.y - y0) / h(43), 0.5 + (lp.vert.co.z - z0) / h(43))
    # flame: a slim closed cone that begins deep in the nozzle; the material looks through it (u = 0.5). u = 1.25: light on the walls of the nozzle
    # haze: a wider cone behind it that only bends the picture
    for mesh_, slot, seg_, prof in ((flame, FLA, 14, [(sx(1786) - t * 5.2, 0.27 * (1 - t) ** 0.35 + 0.075) for t in (0, 0.05, 0.12, 0.22, 0.34, 0.47, 0.60, 0.72, 0.83, 0.92, 0.98, 1.0)]),
                                    (haze, HAZE, 12, [(sx(1822) - x_, r_) for x_, r_ in ((0, 0.30), (0.6, 0.38), (1.8, 0.46), (3.6, 0.52), (5.6, 0.50), (7.2, 0.36), (8.0, 0.10))])):
        vr = [[mesh_.bm.verts.new(q) for q in ringp(x_, r_, seg_)] for x_, r_ in prof]
        fs = [(ra[i], rb[i], rb[(i + 1) % seg_], ra[(i + 1) % seg_]) for ra, rb in zip(vr, vr[1:]) for i in range(seg_)] + [tuple(vr[0]), tuple(vr[-1])]
        for k_, q in enumerate(fs):
            f_ = mesh_.face(q, slot, WHITE, None, True)
            f_.normal_update()
            cen = f_.calc_center_median()
            if f_.normal.dot(cen - Vector((prof[4][0], y0, z0))) < 0:
                f_.normal_flip()
            for lp in f_.loops:
                lp[mesh_.uv].uv = (0.5, (prof[0][0] - lp.vert.co.x) / (prof[0][0] - prof[-1][0]))
    vr = [([flame.bm.verts.new(q) for q in ringp(sx(p), h(r - 0.25), 30)], v) for p, r, v in ((1812.4, 21.9, 0.0), (1800, 20.6, 0.35), (1786, 18.9, 0.7), (1780, 18.6, 0.85), (1768, 20.0, 1.0), (1728, 21.4, 1.0))]
    for (ra, va), (rb, vb) in zip(vr, vr[1:]):
        for i in range(30):
            f_ = flame.face((ra[i], ra[(i + 1) % 30], rb[(i + 1) % 30], rb[i]), FLA)
            f_.normal_update()
            if f_.normal.dot(f_.calc_center_median() - Vector((f_.calc_center_median().x, y0, z0))) > 0:
                f_.normal_flip()
            for lp in f_.loops:
                lp[flame.uv].uv = (1.25, va if lp.vert in ra else vb)
# tail between the engines
air.solid([[(sx(p), y, z) for y, z in Q.ring2(20, h(w), sz(t), sz((t + b) / 2), sz(b), 2.4, 2.4)] for p, w, t, b in ((1735, 12, 236, 292), (1762, 9, 240, 288), (1785, 6, 246, 280), (1800, 3, 252, 270))], "plain", (0.8, 0.8, 0.8))

# ------------------------------------------------------------------ canopy ---
can = part("Canopy")                                    # own part: hidden while one sits in the cockpit
secs = [1012, 1016, 1022, 1030, 1040, 1052, 1064, 1076, 1088, 1099, Q.BOW, 1118, 1130, 1142, 1154, 1166, 1178, 1190, 1202, 1214, 1226, 1236, 1246, 1255, 1262, 1267]
NC = 33
rows = [[Vector((sx(p), y, z)) for y, z in Q.canopy_section(p, NC)] for p in secs]
vr = [[can.bm.verts.new(p) for p in r] for r in rows]
for a, b in zip(vr, vr[1:]):
    for j in range(NC - 1):
        can.face((a[j], b[j], b[j + 1], a[j + 1]), GLA, WHITE, None, True)


def strip(path, nrm, w0, w1, lift, mat, colour):
    """flat band along a line of the canopy: w0 one way, w1 the other, lifted off the glass"""
    rr = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        nn = nrm[i].normalized()
        s = t.cross(nn).normalized()
        rr.append([p - s * w0 - nn * 0.012, p - s * w0 + nn * (lift * 0.6), p - s * (w0 - 0.008) + nn * lift, p + s * (w1 - 0.008) + nn * lift, p + s * w1 + nn * (lift * 0.6), p + s * w1 - nn * 0.012])
    can.rings(rr, mat, colour, None, False, (False, False), True)


i = secs.index(Q.BOW)
cen = Vector((rows[i][0].x, 0, rows[i][0].z))
strip(rows[i], [(p - cen) + Vector((0, 0, 1e-4)) for p in rows[i]], 0.045, 0.045, 0.014, "body", (0.62, 0.64, 0.67))
for j, s in ((0, 1), (NC - 1, -1)):                     # sill on both sides
    path = [Vector((r[j].x, r[j].y, r[j].z)) for r in rows]
    path = [p + Vector((0, 0, Q.SKIRT * 0.5)) for p in path]
    nr = [Vector((0, s, 0.42)) for _ in path]
    strip(path if s > 0 else path[::-1], nr if s > 0 else nr[::-1], Q.SKIRT * 0.75, Q.SKIRT * 0.85, 0.013, "body", (0.62, 0.64, 0.67))
strip(rows[-2], [Vector((-0.5, p.y, max(p.z - rows[-2][0].z, 0) + 0.02)) for p in rows[-2]], 0.06, 0.09, 0.016, "body", (0.62, 0.64, 0.67))

# ------------------------------------------------------------------ small things on the skin ---
irz = body_z(1022, h(15))
air.solid([[(sx(1020) + 0.115 * math.cos(a) * 1.0, h(17) + 0.115 * math.sin(a) * math.cos(b), irz + 0.045 + 0.115 * math.sin(a) * math.sin(b)) for b in (2 * math.pi * i / 20 for i in range(20))] for a in (0.02, 0.4, 0.8, 1.2, 1.6)], "gloss", (0.05, 0.05, 0.06), caps=(True, False))
air.solid([[(x, h(17) + r * math.cos(b), irz + 0.045 - (sx(1020) - x) * 0.10 + r * math.sin(b)) for b in (2 * math.pi * i / 20 for i in range(20))] for x, r in ((sx(1019), 0.122), (sx(1021), 0.128), (sx(1030), 0.122), (sx(1045), 0.08), (sx(1058), 0.02))], "body", (0.85, 0.85, 0.85), caps=(False, True))
air.tube([(sx(867), 0, sz(262)), (sx(862.4), 0, sz(262))], [0.011, 0.006], "metal", n=8)
for s in (1, -1):                                       # air data probes under the nose
    for p, a in ((968, 0.62), (985, 1.05)):
        k = min(range(len(PX)), key=lambda i: abs(PX[i] - p))
        r = Q.body_radius(p, a)
        y, z = h(math.sin(a) * r) * s, sz(Q.body_centre(p) + math.cos(a) * r)
        d = Vector((0, math.sin(a) * s, -math.cos(a)))
        b0 = Vector((sx(p), y, z))
        air.tube([b0 - d * 0.01, b0 + d * 0.07, b0 + d * 0.085 + Vector((0.05, 0, 0)), b0 + d * 0.085 + Vector((0.13, 0, 0))], [0.014, 0.010, 0.009, 0.004], "metal", n=8)


def blade(x, z, up, ln, ht, colour=(0.85, 0.86, 0.87)):
    air.solid([[(x - v * ln * 0.45 + ln * (0.5 - 0.22 * v) * math.cos(a), 0.012 * (1 - 0.4 * v) * math.sin(a), z + up * v * ht) for a in (2 * math.pi * i / 12 for i in range(12))] for v in (-0.2, 0.5, 0.95, 1.0)], "plain", colour)


blade(sx(1455), body_z(1455, 0), 1, 0.30, 0.20)
blade(sx(1385), body_z(1385, 0, False), -1, 0.26, 0.17)
blade(sx(1545), body_z(1545, 0, False), -1, 0.26, 0.17)
for s in (1, -1):                                       # chaff and flare boxes, vents
    air.rbox((sx(1672), s * h(26), body_z(1672, h(26), False) + 0.016), (0.42, 0.16, 0.05), 0.01, "dark")
    air.rbox((sx(1300), s * h(28), body_z(1300, h(28)) - 0.002), (0.42, 0.14, 0.02), 0.006, "dark", (1.3, 1.3, 1.3), Matrix.Rotation(-s * 0.5, 4, "X"))

# ------------------------------------------------------------------ landing gear ---
WC, WD = (1, 1, 1), (0.72, 0.72, 0.72)


def turn(m, c, ax, prof, name, colour, n=32, uvr=None, flip=False):
    """lathe with texture along the profile"""
    ax = Vector(ax).normalized()
    u = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
    v = ax.cross(u)
    vs = [[m.bm.verts.new(Vector(c) + ax * a + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * max(r, 1e-4)) for i in range(n)] for a, r in prof]
    for k in range(len(prof) - 1):
        for i in range(n):
            q = [(k, i, i), (k, (i + 1) % n, i + 1), (k + 1, (i + 1) % n, i + 1), (k + 1, i, i)]
            f_ = m.face([vs[a][b] for a, b, _ in q], name, colour, None if uvr is None else (lambda p: (0, 0)), True)
            if uvr is not None and f_:
                for lp, (a, _, w_) in zip(f_.loops, q):
                    lp[m.uv].uv = L.surf_uv(name, w_ / n, uvr[a])


def wheel(m, c, r, w, out_s):
    """tyre with its shoulder and grooves (texture), rim with eight holes, brake pack on the inner side"""
    p = [(-0.40, 0.60), (-0.50, 0.70), (-0.545, 0.81), (-0.51, 0.92), (-0.38, 0.982), (-0.15, 1.0), (0.15, 1.0), (0.38, 0.982), (0.51, 0.92), (0.545, 0.81), (0.50, 0.70), (0.40, 0.60)]
    turn(m, c, (0, 1, 0), [(a * w, f * r) for a, f in p], "tyre", WHITE, 26, [0, 0.06, 0.16, 0.27, 0.36, 0.46, 0.54, 0.64, 0.73, 0.84, 0.94, 1])
    o = out_s
    rim = [(0.40, 0.605), (0.44, 0.58), (0.42, 0.545), (0.14, 0.505), (0.04, 0.42), (0.08, 0.30), (0.26, 0.23), (0.38, 0.20), (0.41, 0.12), (0.41, 0.0)]
    turn(m, c, (0, o, 0), [(a * w, f * r) for a, f in rim], "white", (1.25, 1.25, 1.24), 18)
    turn(m, c, (0, -o, 0), [(0.40 * w, 0.605 * r), (0.36 * w, 0.55 * r), (0.30 * w, 0.52 * r), (0.30 * w, 0.2 * r), (0.42 * w, 0.18 * r)], "metal", (0.45, 0.45, 0.46), 14)
    for i in range(8):
        a = 2 * math.pi * i / 8
        b = Vector(c) + Vector((0.38 * r * math.cos(a), o * w * 0.085, 0.38 * r * math.sin(a)))
        turn(m, b, (0, o, 0), [(0.0045, 0.088 * r), (0.004, 0.0)], "dark", (0.35, 0.35, 0.35), 8)
        b2 = Vector(c) + Vector((0.165 * r * math.cos(a), o * w * 0.39, 0.165 * r * math.sin(a)))
        turn(m, b2, (0, o, 0), [(0.010, 0.022 * r), (0.012, 0.0)], "metal", WHITE, 5)
    for i in range(0, 9, 6):                            # brake discs
        turn(m, Vector(c) - Vector((0, o * w * (0.30 + 0.030 * i), 0)), (0, -o, 0), [(0, 0.50 * r), (0.005, 0.50 * r), (0.005, 0.30 * r)], "metal", (0.28, 0.26, 0.25) if i % 2 else (0.6, 0.57, 0.53), 12)
    turn(m, Vector(c) - Vector((0, o * w * 0.57, 0)), (0, -o, 0), [(-0.03, 0.54 * r), (0.030, 0.54 * r), (0.042, 0.47 * r), (0.042, 0.24 * r)], "metal", (0.62, 0.60, 0.56), 14)      # carrier with its pistons
    for i in range(7):
        a = 2 * math.pi * i / 7
        turn(m, Vector(c) + Vector((0.37 * r * math.cos(a), -o * (w * 0.57 + 0.040), 0.37 * r * math.sin(a))), (0, -o, 0), [(0, 0.085 * r), (0.030, 0.085 * r), (0.034, 0.0)], "metal", (0.62, 0.60, 0.55), 5)


def hose(m, pts, r, colour=(0.08, 0.08, 0.08), mat="plain", n=5):
    pts = [Vector(p) for p in pts]
    o_ = []
    for i in range(len(pts) - 1):
        a, b, c_, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for j in range(3):
            t = j / 3
            o_.append(((b * 2) + (c_ - a) * t + (a * 2 - b * 5 + c_ * 4 - d) * t * t + (b * 3 - a - c_ * 3 + d) * t**3) * 0.5)
    m.tube(o_ + [pts[-1]], r, mat, colour, n=n)


def scissors(m, a, b, out_, w=0.05):
    """two links from the cylinder (a) to the axle (b), folding towards out_"""
    mid = (a + b) / 2 + Vector(out_) * 0.17
    y = (b - a).cross(Vector(out_)).normalized()
    for p, q in ((a, mid), (b, mid)):
        p1, q1 = p + Vector(out_) * 0.055, q
        for s in (1, -1):
            m.tube([p1 + y * s * w, q1 + y * s * 0.016], [0.036, 0.026], "white", WC, n=8)
        m.tube([p1 + y * w * 1.3, p1 - y * w * 1.3], 0.026, "metal", WD, n=8)
        m.tube([p1.lerp(q1, 0.45) + y * w * 0.6, p1.lerp(q1, 0.45) - y * w * 0.6], 0.015, "white", WC, n=6)
    m.tube([mid + y * 0.03, mid - y * 0.03], 0.026, "metal", WD, n=8)


def zlow(x, y):
    """lower skin: body or wing, whichever hangs lower"""
    z = body_z(Q.px_of(x), y, False)
    ay = abs(y)
    if ay > h(50):
        le, te, _ = Q.wing_frac(ay)
        q = Q.wing_z(ay) - Q.wing_half((le - x) / (le - te), Q.wing_thick(ay)) * (le - te)
        z = q if z is None else min(z, q)
    return z


def zcowl(x, y):
    z = body_z(Q.px_of(x), y, False)
    p = Q.px_of(x)
    if p < 1322:
        w, b = Q.at(COWL, p)
        z = min(z, sz(b - (b - 291) * (abs(y) / h(w)) ** 2.15))
    return z


for sgn, tag in ((1, "L"), (-1, "R")):
    top, c = Vector((H_M.x, sgn * H_M.y, H_M.z)), Vector((C_M.x, sgn * C_M.y, C_M.z))
    g = part("Gear" + tag, top, (1, 0, 0), retract_deg=-88 * sgn)
    r, w = h(22), 0.30
    foot = Vector((c.x + 0.02, c.y - sgn * 0.20, c.z + 0.02))
    d = (foot - top)
    L_ = d.length
    d.normalize()
    s_ = part("Wheel" + tag, top, (1, 0, 0), retract_deg=-88 * sgn, slide=[*d])      # hangs out of the cylinder until the wheel carries the aircraft
    wheel(s_, c, r, w, sgn)
    turn(g, top, d, [(0.15, 0.0), (0.15, 0.030), (0.18, 0.060), (0.27, 0.070), (0.40, 0.164), (L_ * 0.47, 0.166), (L_ * 0.48, 0.200), (L_ * 0.55, 0.200), (L_ * 0.565, 0.166), (L_ * 0.565, 0.116)], "white", WC, 22)
    for q, w_ in ((0.26, 0.186), (0.40, 0.186)):                   # clamps of the lines
        turn(g, top + d * L_ * q, d, [(0, 0.160), (0, w_), (0.035, w_), (0.035, 0.160)], "metal", (0.45, 0.45, 0.46), 18)
    turn(s_, top, d, [(L_ * 0.30, 0.0), (L_ * 0.30, 0.114), (L_ * 0.93, 0.114)], "metal", (1.25, 1.25, 1.28), 20)
    turn(s_, top, d, [(L_ * 0.80, 0.114), (L_ * 0.815, 0.162), (L_ * 1.05, 0.166), (L_ * 1.09, 0.09), (L_ * 1.09, 0)], "white", WC, 20)
    s_.tube([foot - Vector((0, sgn * 0.06, 0)), foot + Vector((0, sgn * 0.20, 0))], 0.074, "metal", WD, n=16)
    g.tube([top + Vector((0.38, 0, 0.02)), top - Vector((0.38, 0, -0.02))], 0.088, "white", WC, n=14)
    for q in (1, -1):                                             # rail on which the upper scissor link slides
        g.tube([top + d * L_ * 0.18 + Vector((0.150, q * 0.055, 0)), top + d * L_ * 0.575 + Vector((0.158, q * 0.055, 0))], 0.013, "metal", WD, n=6)
    for q in (0.30, -0.30):
        g.tube([top + Vector((q, 0, 0.01)), top + d * 0.34 + Vector((q * 0.12, 0, 0))], [0.058, 0.068], "white", WC, n=10)
    side_ = Vector((0, -sgn, 0))
    x0_ = BAY[tag][0]
    j = top + d * L_ * 0.50 + side_ * 0.06                        # side stay, folding, with its jack
    k1 = Vector((x0_ + 0.06, sgn * (abs(top.y) - 0.05), top.z - 0.03))
    g.tube([j, j.lerp(k1, 0.5) + Vector((0, 0, -0.03)), k1], [0.060, 0.074, 0.060], "white", WC, n=12)
    g.tube([j + Vector((0.0, 0, 0.12)), j.lerp(k1, 0.72) + Vector((0, 0, 0.03))], 0.028, "metal", WC, n=8)
    scissors(s_, top + d * L_ * 0.40 + Vector((0.110, 0, 0)), top + d * L_ * 0.95 + Vector((0.095, 0, 0)), (1, 0, 0), 0.105)
    k0, k2 = Vector((BAY[tag][1] - 0.06, top.y - sgn * 0.02, top.z - 0.02)), top + d * L_ * 0.47 + Vector((0.07, 0, 0))      # drag brace to the front with its knee
    g.tube([k0, k0.lerp(k2, 0.5) + Vector((0.02, 0, -0.02)), k2], [0.066, 0.082, 0.064], "white", WC, n=12)
    g.tube([k0.lerp(k2, 0.5) + Vector((0.02, 0.10, -0.02)), k0.lerp(k2, 0.5) + Vector((0.02, -0.10, -0.02))], 0.044, "metal", WD, n=10)
    for q, rr in ((-0.092, 0.012), (-0.128, 0.010), (-0.062, 0.007)):
        hose(g, [top + d * 0.12 + Vector((q - 0.108, side_.y * 0.03, 0)), top + d * L_ * 0.35 + Vector((q - 0.108, side_.y * 0.03, 0)), top + d * L_ * 0.56 + Vector((q - 0.108, side_.y * 0.03, 0))], rr * 1.7)
        hose(s_, [top + d * L_ * 0.34 + Vector((q - 0.088, side_.y * 0.03, 0)), top + d * L_ * 0.62 + Vector((q - 0.20, side_.y * 0.05, 0)), top + d * L_ * 0.84 + Vector((q - 0.085, side_.y * 0.02, 0)), foot + Vector((-0.07, sgn * 0.09, 0.03))], rr * 1.7)
    for q in (0.25, 0.42):
        turn(g, top + d * L_ * q, d, [(0, 0.160), (0, 0.178), (0.030, 0.178), (0.030, 0.160)], "metal", (0.5, 0.5, 0.5), 16)
    g.rbox(top + d * L_ * 0.36 + Vector((-0.170, 0, 0)), (0.07, 0.10, 0.15), 0.01, "metal", (0.6, 0.6, 0.6))
    for q in (0.07, -0.07):                                       # rigid pressure lines down the cylinder
        g.tube([top + d * 0.16 + Vector((0.05, side_.y * 0.165 + 0 * q, 0)) + Vector((q, 0, 0)), top + d * L_ * 0.54 + Vector((0.05 + q, side_.y * 0.165, 0))], 0.009, "metal", (0.9, 0.9, 0.92), n=6)
    lp0 = top + d * L_ * 0.30 + Vector((0.205, sgn * 0.02, 0))      # landing lamp on the leg
    turn(g, lp0, (1, 0, -0.12), [(-0.07, 0.0), (-0.07, 0.035), (0.0, 0.074), (0.020, 0.076), (0.022, 0.068)], "metal", (0.5, 0.5, 0.5), 18)
    g.face([g.bm.verts.new(lp0 + Vector((0.017, 0.069 * math.cos(a), 0.069 * math.sin(a)))) for a in (2 * math.pi * i / 18 for i in range(18))], NW, WHITE, None, False)
    s_.tube([foot + Vector((0.03, 0, -0.06)), foot + Vector((0.03, 0, -0.10))], 0.02, "metal", WC, n=8)
    # leg door: shaped in the closed position, then turned with the leg
    x0, x1, _, _ = BAY[tag]
    ya, yb = sorted((sgn * 0.905, sgn * 1.585))      # follows belly and wing root when it is shut
    ld = part("LegDoor" + tag, top, (1, 0, 0), retract_deg=-88 * sgn)      # stays when the leg is hidden in the closed bay
    cut_ = lambda y: 0.26 * min(max((1.27 - abs(y)) / 0.365, 0), 1)      # noqa: E731  (a shield: full width at the hinge, narrow towards the wheel)
    mid = (x0 + x1) / 2
    door(ld, lambda y: x0 + 0.008 + cut_(y), lambda y: x1 - 0.008 - cut_(y), ya, yb, zlow, -0.004, 0.034, 4, 8, lambda p: "body" if abs(p.y) < h(77) else "wbot", "white", rim_mat="white")
    for yq in (0.99, 1.13, 1.28, 1.44):                           # pressed ribs on its inner face
        wq = x1 - x0 - 0.10 - 2 * cut_(yq)
        ld.rbox((mid, sgn * yq, zlow(mid, sgn * yq) + 0.048), (wq, 0.028, 0.030), 0.004, "white", WC)
    for q in (-0.30, 0.0, 0.30):                                  # hinge arms at its upper edge
        ld.tube([Vector((mid + q, sgn * 1.44, zlow(mid + q, sgn * 1.44) + 0.02)), Vector((mid + q, sgn * 1.55, top.z - 0.045))], [0.022, 0.016], "metal", WD, n=8)
        ld.tube([Vector((mid + q - 0.035, sgn * 1.55, top.z - 0.045)), Vector((mid + q + 0.035, sgn * 1.55, top.z - 0.045))], 0.022, "metal", WD, n=10)
    for q in (-0.09, 0.09):                                       # rods between leg and door
        ld.tube([(mid + q, sgn * 1.05, zlow(mid + q, sgn * 1.05) + 0.02), (top.x + q * 0.4, sgn * 1.05, top.z - 0.02)], 0.013, "metal", WD, n=8)
    R = Matrix.Translation(top) @ Matrix.Rotation(math.radians(88 * sgn), 4, "X") @ Matrix.Translation(-top)
    for v in ld.bm.verts:
        v.co = R @ v.co
    # inner door on the belly, hinged beside the middle
    hy = sgn * 0.055
    dm = part("DoorM" + tag, (0, hy, zlow(-0.3, hy)), (1, 0, 0), open_deg=-86 * sgn)
    ya, yb = sorted((hy, sgn * 0.899))
    cin = lambda y: 0.20 * min(max((abs(y) - 0.50) / 0.399, 0), 1)      # noqa: E731  (slanted corners at its free edge)
    door(dm, lambda y: x0 + 0.008 + cin(y), lambda y: x1 - 0.008 - cin(y), ya, yb, zlow, -0.004, 0.048, 4, 8, "body", "white", rim_mat="white")
    ya, yb = sorted((sgn * 0.50, sgn * 0.901))
    door(air, x0 - 0.002, lambda y: x0 + cin(y), ya, yb, zlow, -0.004, 0.016, 2, 5, "body", "white")
    door(air, lambda y: x1 - cin(y), x1 + 0.002, ya, yb, zlow, -0.004, 0.016, 2, 5, "body", "white")
    for q in (0.12, 0.29, 0.46, 0.60):                            # pressed frames of the inner face, a stringer, two arms at the hinge
        yq = sgn * (0.055 + q)
        dm.rbox((mid, yq, zlow(mid, yq) + 0.062), (x1 - x0 - 0.10 - 2 * cin(yq), 0.030, 0.030), 0.005, "white", WC)
    for q in (-0.26, 0.26):
        dm.tube([(mid + q, sgn * 0.075, zlow(mid + q, sgn * 0.075) + 0.08), (mid + q * 0.8, sgn * 0.50, zlow(mid + q * 0.8, sgn * 0.50) + 0.08)], 0.018, "metal", WD, n=8)
    for q in range(5):                                            # frames up the walls and the roof of the open bay
        yq = sgn * (0.14 + q * 0.17)
        zq = zlow(mid, yq)
        for x_, s_x in ((x0 + 0.02, 1), (x1 - 0.02, -1)):
            air.rbox((x_, yq, (zq - 0.585) / 2), (0.040, 0.022, max(0.03, abs(zq + 0.585) - 0.05)), 0, "white", (0.66, 0.66, 0.60))
        air.rbox((mid, yq, -0.605), (x1 - x0, 0.022, 0.040), 0, "white", (0.66, 0.66, 0.60))
    air.tube([(x0 + 0.10, sgn * 0.12, -0.72), (x0 + 0.10, sgn * 0.78, -0.72)], 0.055, "metal", (0.75, 0.62, 0.30), n=14)      # accumulator
    air.tube([(x1 - 0.09, sgn * 0.10, -0.70), (x1 - 0.09, sgn * 0.84, -0.70)], 0.014, "metal", (0.8, 0.8, 0.8), n=8)
    ya, yb = sorted((sgn * 0.901, sgn * 1.268))                  # skin in the two corners of the bay beside the leg's door
    door(air, x0 - 0.002, lambda y: x0 + cut_(y), ya, yb, zlow, -0.004, 0.016, 2, 5, "body", "white")
    door(air, lambda y: x1 - cut_(y), x1 + 0.002, ya, yb, zlow, -0.004, 0.016, 2, 5, "body", "white")
    # things in the bay
    for q in range(5):
        hose(air, [(x0 + 0.06 + q * 0.03, sgn * 0.10, -0.595 - 0.012 * (q % 2)), (x0 + 0.06 + q * 0.03, sgn * 0.7, -0.60), (x0 + 0.10 + q * 0.03, sgn * 1.2, -0.60)], 0.009, (0.5, 0.5, 0.45) if q % 2 else (0.1, 0.1, 0.1), n=5)
    air.tube([(x0 + 0.12, sgn * 0.3, -0.64), (x0 + 0.12, sgn * 0.62, -0.64)], 0.045, "metal", (0.6, 0.6, 0.6), n=12)
    for q in (0.25, 0.5):
        air.rbox((x0 + q, sgn * 0.8, -0.60), (0.03, 1.45, 0.04), 0, "bay")
    for q in range(6):                                            # frames and a stringer in the part that stays open, with a pipe along it
        air.rbox((x0 + 0.05 + q * 0.144, sgn * 1.24, -0.610), (0.014, 0.66, 0.050), 0, "white", (0.62, 0.62, 0.56))
    for q in (1.02, 1.36):
        air.rbox((mid, sgn * q, -0.606), (0.80, 0.014, 0.042), 0, "white", (0.62, 0.62, 0.56))
    air.tube([(x0 + 0.03, sgn * 1.20, -0.640), (x1 - 0.03, sgn * 1.20, -0.640)], 0.012, "metal", (0.8, 0.8, 0.8), n=8)
    hose(air, [(x0 + 0.05, sgn * 1.46, -0.630), (mid - 0.05, sgn * 1.42, -0.645), (x1 - 0.08, sgn * 1.47, -0.630)], 0.010, (0.1, 0.1, 0.1), n=6)

top, c = H_N, C_N
g = part("GearN", top, (0, 1, 0), retract_deg=95)
r = h(17)
d = (c + Vector((-0.03, 0, r + 0.075)) - top).normalized()
s_ = part("WheelN", top, (0, 1, 0), retract_deg=95, slide=[*d])
wheel(s_, c, r, 0.21, 1)
turn(s_, c + Vector((0, 0, 0)), (0, -1, 0), [(0.082, 0.155), (0.058, 0.12), (0.075, 0.06), (0.092, 0.0)], "white", (0.85, 0.85, 0.86), 24)
yk = c + Vector((-0.03, 0, r + 0.075))
d = (yk - top)
L_ = d.length
d.normalize()
turn(g, top, d, [(-0.06, 0), (-0.06, 0.12), (0.06, 0.176), (L_ * 0.40, 0.168), (L_ * 0.41, 0.190), (L_ * 0.50, 0.190), (L_ * 0.51, 0.168), (L_ * 0.62, 0.168), (L_ * 0.63, 0.186), (L_ * 0.67, 0.186), (L_ * 0.67, 0.112)], "white", WC, 20)
turn(s_, top, d, [(L_ * 0.38, 0.0), (L_ * 0.38, 0.110), (L_ * 0.96, 0.110)], "metal", (1.25, 1.25, 1.28), 18)
s_.rbox(yk, (0.25, 0.37, 0.15), 0.04, "white", WC)
for s in (1, -1):
    s_.tube([yk + Vector((0, s * 0.140, 0)), yk + Vector((0.01, s * 0.152, -0.12)), c + Vector((0, s * 0.156, 0))], [0.070, 0.060, 0.070], "white", WC, n=10)
    s_.tube([c + Vector((0, s * 0.10, 0)), c + Vector((0, s * 0.215, 0))], 0.028, "metal", WD, n=10)
g.tube([top + Vector((0, 0.19, 0.02)), top + Vector((0, -0.19, 0.02))], 0.066, "white", WC, n=12)
for s in (1, -1):
    g.tube([top + Vector((-0.62, s * 0.11, 0.05)), top + d * L_ * 0.42 + Vector((-0.06, s * 0.05, 0))], 0.066, "white", WC, n=8)
g.tube([top + Vector((-0.31, 0.10, 0.5 * (top + d * L_ * 0.42 - top).z + 0.02)), top + Vector((-0.31, -0.10, 0.5 * (d * L_ * 0.42).z + 0.02))], 0.012, "metal", WC, n=8)
scissors(s_, top + d * L_ * 0.42 + Vector((0.120, 0, 0)), top + d * L_ * 0.93 + Vector((0.075, 0, 0)), (1, 0, 0), 0.095)
for s in (1, -1):                                       # steering jacks on the collar of the cylinder
    g.tube([top + d * L_ * 0.455 + Vector((-0.13, s * 0.185, 0)), top + d * L_ * 0.455 + Vector((0.15, s * 0.185, 0))], 0.034, "metal", (0.75, 0.75, 0.76), n=10)
hose(s_, [top + d * 0.10 + Vector((-0.13, 0.04, 0)), top + d * L_ * 0.5 + Vector((-0.17, 0.05, 0)), yk + Vector((-0.13, 0.08, 0.05)), c + Vector((-0.05, 0.165, 0.05))], 0.017)
for s in (1, -1):                                       # taxi and landing lamps
    b0 = top + d * L_ * 0.36 + Vector((0.150, s * 0.120, 0))
    turn(g, b0, (1, 0, 0), [(-0.05, 0.0), (-0.05, 0.03), (0.0, 0.074), (0.018, 0.076), (0.020, 0.068)], "metal", (0.6, 0.6, 0.6), 18)
    g.face([g.bm.verts.new(b0 + Vector((0.016, 0.069 * math.cos(a), 0.069 * math.sin(a)))) for a in (2 * math.pi * i / 18 for i in range(18))], NW, WHITE, None, False)
g.tube([top + d * L_ * 0.36 + Vector((0.05, 0.10, 0)), top + d * L_ * 0.36 + Vector((0.05, -0.10, 0))], 0.012, "white", WC, n=8)
x0, x1, ya, yb = BAY["N"]
for s, tag in ((1, "L"), (-1, "R")):                    # two long doors of the nose bay
    hy = s * 0.208
    dn = part("DoorN" + tag, (0, hy, zcowl(2.9, hy)), (1, 0, 0), open_deg=84 * s)
    ya, yb = sorted((s * 0.003, hy))
    nc = lambda y: 0.20 * max(0.0, 1 - abs(y) / 0.208) ** 0.8      # noqa: E731
    door(dn, lambda y: x0 + 0.008 + nc(y) * 1.6, lambda y: x1 - 0.008 - nc(y), ya, yb, zcowl, -0.004, 0.034, 8, 3, "body", "white", rim_mat="white")
    door(air, x0 - 0.002, lambda y: x0 + nc(y) * 1.6, ya, yb, zcowl, -0.004, 0.014, 3, 5, "body", "white")
    door(air, lambda y: x1 - nc(y), x1 + 0.002, ya, yb, zcowl, -0.004, 0.014, 2, 5, "body", "white")
    for q in (0.42, 0.70, 0.98, 1.26, 1.48):
        dn.rbox((x0 + q, s * 0.11, zcowl(x0 + q, s * 0.11) + 0.048), (0.025, 0.17, 0.030), 0.003, "white", WC)
for q in range(4):
    hose(air, [(x0 + 0.1, 0.13 - q * 0.03, -0.945), (x0 + 0.8, 0.14 - q * 0.03, -0.945), (x1 - 0.1, 0.15 - q * 0.03, -0.945)], 0.008, (0.5, 0.5, 0.45) if q % 2 else (0.1, 0.1, 0.1), n=5)

# ------------------------------------------------------------------ pilot, seen from outside (the cockpit around him is SM_Eurofighter_Interior) ---
pi = part("Pilot")
EY = Vector(L.EYE)
SUIT, VEST, GLOVE, SKINC = (0.20, 0.23, 0.13), (0.12, 0.14, 0.09), (0.16, 0.17, 0.12), (0.42, 0.25, 0.17)


def E(f, r, u):
    return EY + Vector((f, -r, u))


def limb(pts, rad, col, mat="cloth", n=10, squash=1.0):
    pts = [Vector(p) for p in pts]
    o_, q_ = [], []
    for i in range(len(pts) - 1):
        a, b, c_, d_ = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for j in range(3):
            t = j / 3
            o_.append(((b * 2) + (c_ - a) * t + (a * 2 - b * 5 + c_ * 4 - d_) * t * t + (b * 3 - a - c_ * 3 + d_) * t**3) * 0.5)
            q_.append(rad[i] + (rad[i + 1] - rad[i]) * t + random.uniform(-1, 1) * 0.0022)
    pi.tube(o_ + [pts[-1]], q_ + [rad[-1]], mat, col, n=n, squash=squash)


def blob(c_, r, col, mat, seg=18, cut=None):
    t = bmesh.new()
    bmesh.ops.create_uvsphere(t, u_segments=seg, v_segments=seg * 2 // 3, radius=1)
    for v in t.verts:
        v.co = Vector((v.co.x * r[0], v.co.y * r[1], v.co.z * r[2]))
    if cut:
        bmesh.ops.delete(t, geom=[f for f in t.faces if cut(f.calc_center_median())], context="FACES")
        m = {v: pi.bm.verts.new(Vector(c_) + v.co) for v in t.verts}
        for f in t.faces:
            pi.face([m[v] for v in f.verts], mat, col, None, True)
        t.free()
    else:
        pi.merge(t, mat, col, None, Matrix.Translation(c_), True)


hc = E(-0.095, 0, 0.012)
blob(hc, (0.142, 0.122, 0.142), (0.98, 0.98, 0.96), "gloss", 24)
blob(hc + Vector((0.010, 0, -0.012)), (0.148, 0.127, 0.115), (0.03, 0.025, 0.02), "gloss", 24, cut=lambda p: p.x < 0.045 or p.z < -0.05 or p.z > 0.075)
for s in (1, -1):
    blob(hc + Vector((-0.010, s * 0.105, -0.045)), (0.05, 0.028, 0.058), (0.80, 0.80, 0.78), "gloss", 12)
    blob(hc + Vector((0.03, s * 0.112, 0.050)), (0.022, 0.014, 0.022), (0.10, 0.10, 0.10), "gloss", 10)
blob(hc + Vector((0.112, 0, -0.085)), (0.050, 0.044, 0.055), (0.10, 0.11, 0.09), "gloss", 12)
limb([hc + Vector((0.13, 0, -0.11)), hc + Vector((0.13, 0.03, -0.22)), hc + Vector((0.03, 0.10, -0.33))], [0.021, 0.019, 0.019], (0.10, 0.10, 0.09), n=8)
limb([E(-0.115, 0, -0.10), E(-0.13, 0, -0.17)], [0.062, 0.075], SUIT)
rings = []
for f, z, a, b in ((-0.145, -0.165, 0.075, 0.09), (-0.150, -0.200, 0.115, 0.195), (-0.145, -0.26, 0.135, 0.215), (-0.125, -0.36, 0.145, 0.195), (-0.095, -0.48, 0.140, 0.175), (-0.055, -0.60, 0.140, 0.180), (-0.02, -0.67, 0.14, 0.185)):
    c_ = E(f, 0, z)
    rings.append([c_ + Vector((a * math.copysign(abs(math.cos(t)) ** 0.8, math.cos(t)), b * math.copysign(abs(math.sin(t)) ** 0.8, math.sin(t)), 0)) for t in (2 * math.pi * i / 22 for i in range(22))])
pi.solid(rings, "cloth", VEST)
for s in (-1, 1):
    pi.rbox(E(-0.02, s * 0.085, -0.33), (0.05, 0.10, 0.13), 0.015, "cloth", (0.10, 0.115, 0.075))
    limb([E(-0.15, s * 0.19, -0.215), E(-0.10, s * 0.265, -0.34), E(-0.01, s * 0.285, -0.47)], [0.070, 0.060, 0.052], SUIT)
    limb([E(-0.02, s * 0.09, -0.655), E(0.20, s * 0.125, -0.59), E(0.42, s * 0.155, -0.55)], [0.098, 0.088, 0.068], SUIT)
    limb([E(0.41, s * 0.155, -0.55), E(0.58, s * 0.175, -0.70), E(0.80, s * 0.20, -0.86)], [0.068, 0.060, 0.045], SUIT)
    limb([E(0.76, s * 0.20, -0.90), E(0.86, s * 0.205, -0.86), E(0.95, s * 0.205, -0.74)], [0.05, 0.048, 0.036], (0.025, 0.025, 0.025), "plain")
limb([E(-0.02, 0.285, -0.465), E(0.18, 0.20, -0.50), E(0.35, 0.06, -0.475)], [0.052, 0.045, 0.036], SUIT)
limb([E(0.33, 0.07, -0.475), E(0.40, 0.012, -0.468), E(0.425, -0.015, -0.485)], [0.036, 0.042, 0.030], GLOVE)
limb([E(-0.02, -0.285, -0.465), E(0.08, -0.325, -0.49), E(0.20, -0.36, -0.475)], [0.052, 0.045, 0.036], SUIT)
limb([E(0.19, -0.36, -0.475), E(0.25, -0.375, -0.455), E(0.30, -0.375, -0.475)], [0.036, 0.042, 0.030], GLOVE)

# ------------------------------------------------------------------ lights ---
li = part("Lights")
for s, m in ((1, NR), (-1, NG)):
    li.solid([[(tx(1592) + 0.10 * math.cos(a) * k, s * (h(340.4) + h(6.0) + d_), Q.wing_z(YO) + 0.028 * math.sin(a) * k) for a in (2 * math.pi * i / 14 for i in range(14))] for d_, k in ((-0.02, 1), (0.006, 0.95), (0.016, 0.6), (0.019, 0.1))], m)
li.rbox((sx(1874.5), 0, sz(52)), (0.045, 0.026, 0.07), 0.008, NW)
for s in (1, -1):                                       # formation strips
    for p, y, z, ln in ((1068, 0, 238, 0.75), (1640, 0, 247, 0.80)):
        w_, t_, m_, b_ = Q.at(Q.FUS, p)
        zz = sz(z)
        k = [Q.body_ring(p + q, ANG) for q in (-ln / 2 / Q.S, ln / 2 / Q.S)]

        def side_y(r, z):
            for a, b in zip(r, r[1:]):
                if min(a[1], b[1]) <= z <= max(a[1], b[1]) and a[0] > 0.3 * h(w_):
                    return a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1] + 1e-9)
            return h(w_)
        q = [(sx(p) + ln / 2, side_y(k[0], zz - 0.035), zz - 0.035), (sx(p) - ln / 2, side_y(k[1], zz - 0.035), zz - 0.035), (sx(p) - ln / 2, side_y(k[1], zz + 0.035), zz + 0.035), (sx(p) + ln / 2, side_y(k[0], zz + 0.035), zz + 0.035)]
        rr = [[Vector((x, s * (y + e), z_)) for x, y, z_ in q] for e in (-0.02, 0.007)]
        li.solid(rr, FORM)

# ------------------------------------------------------------------ occlusion, export ---
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


def finish(name):
    mesh, info = PARTS[name], INFO[name]
    me = bpy.data.meshes.new(name)
    if name in ("Airframe",):
        bmesh.ops.dissolve_degenerate(mesh.bm, edges=mesh.bm.edges[:], dist=1e-5)
    mesh.bm.to_mesh(me)
    mesh.bm.free()
    for x in MATS:
        me.materials.append(x)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.set_sharp_from_angle(angle=math.radians(38))
    return ob


OBS = {n: finish(n) for n in PARTS}
sc = bpy.context.scene
if "--noao" not in args:
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 128
    sc.render.bake.target = "VERTEX_COLORS"
    sc.world = bpy.data.worlds.new("W")
    sc.world.light_settings.distance = 1.3
    for n, ob in OBS.items():
        if n in ("Glow", "Flame", "Haze", "Lights"):
            continue
        me = ob.data
        for q, o in OBS.items():                        # neighbours that would darken a moving part stay out
            o.hide_render = not (o is ob or (q == "Airframe" and n.startswith(("Canard", "Flaperon", "Rudder"))))
        a = me.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
        me.color_attributes.active_color = a
        me.color_attributes.render_color_index = me.color_attributes.find("AO")
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="AO")
        col, ao_ = me.color_attributes["Col"], me.color_attributes["AO"]
        for p in me.polygons:
            for i_ in p.loop_indices:
                ao1 = 1.0 if p.material_index else min(1.0, ao_.data[i_].color[0] * 1.06)
                v = 0.34 + 0.66 * ao1
                q = col.data[i_].color
                col.data[i_].color = (q[0] * v, q[1] * v, q[2] * v, ao1)      # alpha: open sky, for the light from below and from the sky
        me.color_attributes.remove(me.color_attributes["AO"])
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.color_attributes.render_color_index = 0
    for o in OBS.values():
        o.hide_render = False
tris = {}
xs = [v.co for n, o in OBS.items() if n not in ("Flame", "Haze") for v in o.data.vertices]
print("SIZE length %.2f span %.2f height %.2f" % tuple(max(v[i] for v in xs) - min(v[i] for v in xs) for i in range(3)))
for f in os.listdir(OUT):
    if f.startswith("SM_Eurofighter_") and f[15:-4] not in PARTS and f[15:-4] not in ("Interior", "Stick", "Throttle", "GearLamps", "HudGlass", "CanopyIn", "Legs", "HandStick", "HandThrottle"):
        os.remove(os.path.join(OUT, f))
for name, ob in OBS.items():
    me, info = ob.data, INFO[name]
    used = sorted({p.material_index for p in me.polygons})
    idx = [used.index(p.material_index) for p in me.polygons]
    me.materials.clear()
    for i in used:
        me.materials.append(MATS[i])
    for p, i in zip(me.polygons, idx):
        p.material_index = i
    me.transform(Matrix.Translation(-Vector(info["hinge"])))
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_Eurofighter_{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True, mesh_smooth_type="FACE",
                             add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR")
    ob.location = info["hinge"]
    me.calc_loop_triangles()
    tris[name] = len(me.loop_triangles)
    p, a = info["hinge"], info["axis"]
    info["ue_location_cm"] = [round(p[0] * 100, 2), round(-p[1] * 100, 2), round(p[2] * 100, 2)]
    info["ue_axis"] = [round(a[0], 5), round(-a[1], 5), round(a[2], 5)]
print("TRIS", sum(tris.values()), tris)
json.dump(INFO, open(os.path.join(OUT, "parts.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "eurofighter.blend"))
print("EUROFIGHTER_DONE")
if SHOTS:
    sys.argv = ["", "--"] + SHOTS
    exec(compile(open(os.path.join(HERE, "preview_eurofighter.py"), encoding="utf-8").read(), "preview", "exec"))
