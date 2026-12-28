"""Builds the Cessna 172 (outside) in Blender and exports one FBX per moving part.

Run:  python Tools/make_livery.py, then  blender -b -P Tools/build_cessna.py -- [out_dir]

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on FBX import, so +Y here ends up on the left wing there
too). Origin = centre of gravity (same as the flight model). The shape itself (sections, windows, paint layout) is in
cessna_shape.py; the cabin comes from build_cockpit.py. Each moving part has its origin on its hinge line; parts.json lists
the hinge positions (cm, Unreal axes) that CessnaPawn.cpp and places.py use.

Windows are cut with booleans and get a frame that reaches into the cabin, so nothing can be seen between skin and lining.
Materials: M_Livery (painted, one texture), M_Parts (everything small; its colour is the vertex colour), M_Metal, M_Glass,
the lamps and M_PropDisc. Vertex colour on M_Livery = ambient occlusion.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cessna_shape as S  # noqa: E402
from cessna_mesh import Mesh, boolean, clean, ellipse, loops_of, orient, prism, prism_x, raw, thin  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = args[0] if args and not args[0].startswith("-") else os.path.join(HERE, "out", "cessna")
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)

SLOTS = ["M_Livery", "M_Parts", "M_Metal", "M_Glass", "M_NavRed", "M_NavGreen", "M_NavWhite", "M_Beacon", "M_Strobe", "M_Prop", "M_PropDisc"]
LIVERY, PARTS, METAL, GLASS, NAVRED, NAVGREEN, NAVWHITE, BEACON, STROBE, PROP, DISC = range(len(SLOTS))
BLACK, DARK, GREY, RUBBER = (0.012, 0.012, 0.013), (0.03, 0.03, 0.032), (0.22, 0.22, 0.23), (0.018, 0.018, 0.018)
HINGE = S.HINGE_FRAC


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    if name == "M_Livery":
        def img(suffix, data):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(os.path.join(OUT, f"T_Cessna_Livery{suffix}.png"))
            if data:
                t.image.colorspace_settings.name = "Non-Color"
            return t
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        nt.links.new(img("", False).outputs[0], mix.inputs[6])
        nt.links.new(vc.outputs[0], mix.inputs[7])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(img("_ORM", True).outputs[0], sep.inputs[0])
        nt.links.new(sep.outputs[1], b.inputs["Roughness"])
        nt.links.new(sep.outputs[2], b.inputs["Metallic"])
        bump = nt.nodes.new("ShaderNodeNormalMap")
        flip = nt.nodes.new("ShaderNodeRGBCurve")        # DirectX normal map: green upside down
        c = flip.mapping.curves[1]
        c.points[0].location, c.points[1].location = (0, 1), (1, 0)
        flip.mapping.update()
        nt.links.new(img("_N", True).outputs[0], flip.inputs[1])
        nt.links.new(flip.outputs[0], bump.inputs["Color"])
        nt.links.new(bump.outputs[0], b.inputs["Normal"])
        b.inputs["Coat Weight"].default_value = 0.6
    elif name in ("M_Parts", "M_Prop"):
        nt.links.new(vc.outputs[0], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.5
    elif name == "M_Glass":
        b.inputs["Base Color"].default_value = (0.02, 0.03, 0.03, 1)
        b.inputs["Roughness"].default_value = 0.03
        b.inputs["Alpha"].default_value = 0.25
    elif name == "M_PropDisc":
        b.inputs["Alpha"].default_value = 0.1
    else:
        c = {"M_Metal": (0.62, 0.62, 0.64), "M_NavRed": (0.9, 0.05, 0.03), "M_NavGreen": (0.05, 0.9, 0.2), "M_Beacon": (0.6, 0.04, 0.02)}.get(name, (0.95, 0.95, 0.9))
        b.inputs["Base Color"].default_value = (*c, 1)
        b.inputs["Metallic"].default_value = 1.0 if name == "M_Metal" else 0.0
        b.inputs["Roughness"].default_value = 0.3
    return m


MATS = [material(n) for n in SLOTS]


def new_obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in MATS:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------ fuselage ---
NR = 72
xs, x = [], S.FUS[0][0]
xs = [2.288, 2.2865, 2.283, 2.275, 2.262, 2.235, 2.200, 2.140, 2.080]
while x > -2.1:
    x = xs[-1] - (0.075 if xs[-1] > 0.6 else 0.10)
    xs.append(x)
while xs[-1] > -5.45:
    xs.append(xs[-1] - 0.16)
xs.append(-5.56)


def loft(inset=0.0, zmax=None, x_from=9.0, x_to=-9.0, n=NR):
    bm = bmesh.new()
    use = [v for v in xs if x_to < v < x_from]
    use = ([x_from] if x_from < 9 else []) + use + ([x_to] if x_to > -9 else [])
    rr = [[bm.verts.new((v, y, z)) for y, z in S.ring(v, n, inset, zmax)] for v in use]
    for a, b in zip(rr, rr[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i])).smooth = True
    bm.faces.new(rr[0][::-1])
    bm.faces.new(rr[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


WIN = {"ws": S.rounded(S.WINDSHIELD, *S.CORNER), "back": S.rounded(S.BACK_WINDOW, *S.CORNER)}
for s_, nm in ((1, "L"), (-1, "R")):
    WIN["door" + nm], WIN["rear" + nm] = S.rounded(S.DOOR_WINDOW, *S.CORNER), S.rounded(S.REAR_WINDOW, *S.CORNER)
cut = {}
for k, poly in WIN.items():
    y = (-0.9, 0.9) if k in ("ws", "back") else (0.25, 0.9) if k.endswith("L") else (-0.9, -0.25)
    cut[k] = raw("cut_" + k, prism(poly, *y))
# cooling air inlets beside the spinner, carburettor air below it
# (they reach round the spinner and out to the cheeks), landing light in the chin
_in = [(a - 0.016 * (b - 0.006) / 0.090, b) for a, b in ellipse(0.268, 0.006, 0.110, 0.090, 64, 3.0)]
INLETS = [_in, [(-a, b) for a, b in _in[::-1]]]
INTAKE = ellipse(0.0, -0.249, 0.066, 0.064, 48, 2.0)
cut["in0"], cut["in1"] = (raw(f"cut_in{i}", prism_x(p, 2.02, 2.6)) for i, p in enumerate(INLETS))
cut["intake"] = raw("cut_intake", prism_x(INTAKE, 1.95, 2.6))
# cooling air outlet under the cowling
cut["outlet"] = raw("cut_outlet", prism(S.rounded([(1.42, -0.50), (1.42, -0.75), (1.19, -0.75), (1.24, -0.50)], 0.01), -0.27, 0.27))

skin = raw("skin", loft())
solid = skin.data.copy()
sb = bmesh.new()
sb.from_mesh(solid)
bmesh.ops.triangulate(sb, faces=sb.faces)
SKIN_TREE = BVHTree.FromBMesh(sb)
sb.normal_update()
_sv = [v.normal.copy() for v in sb.verts]
_sf = [[v.index for v in f.verts] for f in sb.faces]
_sp = [v.co.copy() for v in sb.verts]
_flat = [f.normal.x > 0.999 or f.normal.x < -0.999 for f in sb.faces]


def skin_normal(p):
    """smooth normal of the uncut fuselage nearest to p"""
    from mathutils.interpolate import poly_3d_calc
    co, no, i, _ = SKIN_TREE.find_nearest(p)
    w = poly_3d_calc([_sp[k] for k in _sf[i]], co)
    n = sum((_sv[k] * a for k, a in zip(_sf[i], w)), Vector())
    return n.normalized() if n.length > 1e-6 else no


body = Mesh()
# painted skin with all openings
bm = boolean(skin, list(cut.values()), "DIFFERENCE")
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 1], context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0015)
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
bm.normal_update()
openings = loops_of(bm)
vm = {v: body.bm.verts.new(v.co) for v in bm.verts}
SKIN_VERTS = list(vm.values())
for f in bm.faces:
    body.face([vm[v] for v in f.verts], LIVERY, uvfn=S.fuselage_uv(f.calc_center_median(), f.normal))
bm.free()


def frame(row, rows, mats):
    """rows of (towards the middle of the opening, inwards) that run along an opening"""
    row = thin(row, 0.006)
    n = len(row)
    rings = []
    for (t, d) in rows:
        r = []
        for i, p in enumerate(row):
            no = skin_normal(p)
            e = (row[(i + 1) % n] - row[i - 1]).normalized()
            q = no.cross(e).normalized() * SIGN[0]
            r.append(p + q * t - no * d)
        rings.append(r)
    for (a, b), (mt, c) in zip(zip(rings, rings[1:]), mats):
        body.rings([a, b], mt, c)
    return rings


SIGN = [1]
PANE = {}
for row in openings:
    c = sum(row, Vector()) / len(row)
    no = skin_normal(row[0])
    e = (row[1] - row[-1]).normalized()
    SIGN[0] = 1 if no.cross(e).dot(c - row[0]) > 0 else -1
    if c.x > 1.9 or c.z < -0.4:      # inlets, intake, outlet: a lip and a dark duct
        cen = c.copy()
        n = len(row)
        depth = 0.32 if abs(c.y) > 0.1 else 0.20
        lamp = c.x > 1.9 and abs(c.y) < 0.1
        back = Vector((-1, 0, 0)) if c.x > 1.9 else Vector((0.35, 0, 1)).normalized()
        r0 = thin(row, 0.005 if c.x > 1.9 else 0.004)
        if c.x > 1.9:                    # rolled lip: stands out of the skin, then turns in
            d_ = [(cen - p) - back * (cen - p).dot(back) for p in r0]
            d_ = [q.normalized() for q in d_]
            def lie(p, h):                       # h above the skin, wherever it curves to
                co, _, _, _ = SKIN_TREE.find_nearest(p)
                return co + skin_normal(co) * h
            lip = [[lie(p + q * t, h) for p, q in zip(r0, d_)] for t, h in ((-0.010, -0.0008), (-0.006, 0.0006), (-0.002, 0.0008), (0.001, 0.0002))]
            lip += [[p + q * t - back * f for p, q in zip(r0, d_)] for t, f in ((0.0040, -0.0020), (0.0065, -0.0060), (0.0080, -0.0140), (0.0085, -0.034))]
            body.rings(lip, LIVERY, (0.95, 0.95, 0.95), lambda p: S.uv("white", 0.5, 0.5))
            r1 = lip[-1]
            x_ = min(p.x for p in r1)
            r2 = [Vector((cen.x - depth, p.y, p.z)) for p in r1]
        else:
            r1 = [p + (cen - p) * 0.05 + back * 0.012 for p in r0]
            r2 = [cen + (p - cen) * 0.90 + back * depth for p in r0]
            body.rings([r0, r1], LIVERY, (0.75, 0.75, 0.75), lambda p: S.uv("white", 0.5, 0.5))
        if c.x > 1.9:                    # moulded duct, light in front, dark behind the cylinders
            rm = [[p.lerp(q, t) for p, q in zip(r1, r2)] for t in (0.0, 0.18, 0.45, 1.0)]
            for (a, b), g_ in zip(zip(rm, rm[1:]), (0.60, 0.45, 0.10) if lamp else (0.45, 0.20, 0.03)):
                body.rings([a, b], PARTS, (g_, g_, g_))
        else:
            body.rings([r1, r2], PARTS, DARK)
        body.face([body.bm.verts.new(p) for p in r2], PARTS, BLACK)
        continue
    # black rubber seal on the outside, painted frame, then the reveal that reaches through to the cabin lining
    frame(row, [(-0.004, -0.0015), (0.004, -0.0025), (0.017, -0.0010), (0.019, 0.006), (0.020, 0.020)],
          [(PARTS, RUBBER)] * 3 + [(PARTS, (0.13, 0.126, 0.12))])
# panes, 4 mm below the skin
for k in WIN:
    bm = boolean(skin, [cut[k]], "INTERSECT")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 1], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0015)
    m = {v: body.bm.verts.new(v.co - skin_normal(v.co) * 0.004) for v in bm.verts}
    for f in bm.faces:
        body.face([m[v] for v in f.verts], GLASS)
    bm.free()
# dark lining inside the skin: the parked aircraft have no cockpit, and nobody looks through the skin from inside
lin = raw("lining", loft(0.018, None, 1.24, -2.35, 40))
bm = boolean(lin, [cut[k] for k in WIN], "DIFFERENCE")
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 1], context="FACES")
m = {v: body.bm.verts.new(v.co) for v in bm.verts}
for f in bm.faces:
    body.face([m[v] for v in reversed(f.verts)], PARTS, DARK)
bm.free()
# windshield centre strip outside is not needed: the 172S has a one-piece windshield

# ------------------------------------------------------------------ nose details ---
# engine behind the inlets: baffle and cylinder fins catch a little light
for sy in (1, -1):
    # front cylinder: turned fins on the barrel, square ones on the head, rocker cover with screws, push rod tubes, plug and lead
    o_ = (2.050, sy * 0.180, 0.030)
    body.lathe([(0.0, 0.050), (0.170, 0.050)], o_, (0, sy, 0), PARTS, (0.10, 0.10, 0.105), n=20)
    for k in range(9):
        a_, r_ = 0.004 + k * 0.0105, 0.066 if k < 8 else 0.071
        body.lathe([(a_, 0.050), (a_, r_), (a_ + 0.0032, r_), (a_ + 0.0032, 0.050)], o_, (0, sy, 0), PARTS, (0.80, 0.80, 0.80), n=20)
    for k in range(5):
        y_ = sy * (0.284 + k * 0.0115)
        body.box((1.985, y_ - 0.0020, -0.052), (2.123, y_ + 0.0020, 0.104), PARTS, (0.85, 0.85, 0.85), bevel=0.0)
    body.box((2.000, sy * 0.366 - 0.022, -0.030), (2.121, sy * 0.366 + 0.022, 0.090), PARTS, (0.36, 0.38, 0.41), bevel=0.012)
    for z_ in (-0.018, 0.078):
        body.lathe([(0.0, 0.006), (0.004, 0.006), (0.004, 0.0)], (2.121, sy * 0.366, z_), (1, 0, 0), METAL, n=8)
    for z_ in (-0.040, -0.052):
        body.tube([(2.115, sy * 0.17, z_ + 0.008), (2.121, sy * 0.35, z_ + 0.014)], 0.0075, METAL, n=8)
    body.lathe([(0.0, 0.010), (0.020, 0.010), (0.022, 0.006), (0.036, 0.006)], (2.105, sy * 0.262, 0.075), (0.8, 0, 0.6), METAL, n=8)
    body.tube([(2.130, sy * 0.262, 0.094), (2.137, sy * 0.235, 0.103), (2.130, sy * 0.19, 0.096), (2.095, sy * 0.172, 0.080)], 0.0050, PARTS, (0.62, 0.12, 0.03), n=6)       # ignition lead
    # sheet metal behind and above the cylinder, with stiffening beads and rivets
    body.box((2.004, min(sy * 0.176, sy * 0.40), 0.100), (2.150, max(sy * 0.176, sy * 0.40), 0.1025), PARTS, (0.75, 0.76, 0.74), bevel=0.0)
    for k in range(4):
        body.box((2.020, sy * (0.205 + k * 0.05) - 0.003, 0.0965), (2.140, sy * (0.205 + k * 0.05) + 0.003, 0.100), PARTS, (0.58, 0.59, 0.58), bevel=0.0012)
    # baffle plates beside the cylinder with their rubber edge
    body.box((2.010, sy * 0.176 - 0.0015, -0.055), (2.140, sy * 0.176 + 0.0015, 0.118), PARTS, (0.80, 0.81, 0.78), bevel=0.0)
    body.tube([(2.010, sy * 0.178, 0.104), (2.141, sy * 0.178, 0.100)], 0.006, PARTS, RUBBER, n=6)
# landing light in the chin: silvered bowl, bulb with its shield, ribbed lens in a chrome ring
LAMP = (2.176, 0.0, -0.250)
body.lathe([(-0.050, 0.010), (-0.046, 0.024), (-0.034, 0.040), (-0.018, 0.051), (0.0, 0.057)], LAMP, (1, 0, 0), METAL, (1.6, 1.6, 1.6), n=36)
body.lathe([(-0.050, 0.010), (-0.026, 0.008), (-0.024, 0.0)], LAMP, (1, 0, 0), NAVWHITE, n=12)
body.lathe([(-0.022, 0.0125), (-0.016, 0.0135), (-0.015, 0.0)], LAMP, (1, 0, 0), METAL, n=16)
for k in range(3):
    a_ = math.pi / 2 + k * 2 * math.pi / 3
    body.tube([(LAMP[0] - 0.018, math.cos(a_) * 0.012, LAMP[2] + math.sin(a_) * 0.012), (LAMP[0] - 0.012, math.cos(a_) * 0.052, LAMP[2] + math.sin(a_) * 0.052)], 0.0016, METAL, n=5)
body.lathe([(-0.004, 0.056), (0.004, 0.0565), (0.007, 0.0595), (0.003, 0.063), (-0.010, 0.0632)], LAMP, (1, 0, 0), METAL, n=36)
body.lathe([(0.001, 0.0565), (0.005, 0.040), (0.007, 0.020), (0.0075, 0.0)], LAMP, (1, 0, 0), GLASS, n=36)
# air scoop of the engine under the chin: sheet metal box with a riveted flange, filter mesh set back in it
SC = [(2.128, 0.076, -0.318, -0.428), (2.120, 0.080, -0.316, -0.432), (2.00, 0.088, -0.330, -0.462), (1.86, 0.092, -0.380, -0.487), (1.70, 0.080, -0.420, -0.500), (1.60, 0.060, -0.440, -0.492)]
sq = lambda x_, w_, t_, b_, r_=0.012: [(x_, y_, z_) for y_, z_ in S.rounded([(w_, t_), (-w_, t_), (-w_ * 0.90, b_), (w_ * 0.90, b_)], r_, 4)]      # noqa: E731
white = lambda p: S.uv("white", 0.5, 0.5)      # noqa: E731
body.rings([sq(*q) for q in SC], LIVERY, (0.93, 0.93, 0.93), white, flip=False)
body.rings([sq(2.128, 0.076, -0.318, -0.428), sq(2.128, 0.071, -0.323, -0.423, 0.009), sq(2.100, 0.069, -0.325, -0.421, 0.009)], LIVERY, (0.80, 0.80, 0.80), white, flip=True)
body.rings([sq(2.100, 0.069, -0.325, -0.421, 0.009), sq(2.055, 0.068, -0.326, -0.420, 0.009)], PARTS, (0.05, 0.05, 0.05), flip=True, caps=(False, True))
for k in range(11):
    body.box((2.057, -0.0625 + k * 0.0125 - 0.0009, -0.419), (2.060, -0.0625 + k * 0.0125 + 0.0009, -0.327), PARTS, (0.30, 0.29, 0.26))
for k in range(7):
    body.box((2.058, -0.064, -0.413 + k * 0.0135 - 0.0009), (2.061, 0.064, -0.413 + k * 0.0135 + 0.0009), PARTS, (0.30, 0.29, 0.26))
for y_ in (0.066, -0.066):
    for z_ in (-0.335, -0.372, -0.409):
        body.lathe([(0.0, 0.0032), (0.0010, 0.0028), (0.0014, 0.0)], (2.1282, y_ * 1.09, z_), (1, 0, 0), METAL, n=8)
# the dark gap between spinner and cowling: hole around the shaft
body.lathe([(0.0015, 0.163), (0.0030, 0.158), (0.0030, 0.0)], (2.2872, 0, 0), (1, 0, 0), PARTS, (0.006, 0.006, 0.006), n=64)
# quarter turn fasteners along the split of the cowling and at the firewall
for sy in (1, -1):
    spots = [(x_, -0.045) for x_ in (2.10, 1.98, 1.86, 1.74, 1.62, 1.50, 1.38)] + [(1.335, z_) for z_ in (0.42, 0.30, 0.17, -0.14, -0.27, -0.40)]
    for x_, z_ in spots:
        p = Vector((x_, sy * S.half_width(x_, z_), z_))
        no = skin_normal(p)
        body.lathe([(0.0002, 0.0100), (0.0016, 0.0095), (0.0020, 0.0070), (0.0012, 0.0062), (0.0012, 0.0)], p, no, METAL, n=12)
        u = no.cross(Vector((0, 0, 1))).normalized()
        w = no.cross(u)
        q = [p + no * 0.0016 + u * a_ + w * b_ for a_, b_ in ((-0.0055, -0.0009), (0.0055, -0.0009), (0.0055, 0.0009), (-0.0055, 0.0009))]
        body.face([body.bm.verts.new(v) for v in q], PARTS, BLACK, None, False)
# joints of the cowling: folded edges on both sides of a dark gap, all in thin relief so that they throw a shadow


def joint(pts, half=0.0030, wide=0.0135, high=0.0034):
    rows = []
    for i, p in enumerate(pts):
        no = skin_normal(p)
        e = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        q = no.cross(e).normalized()
        rows.append([p + q * a + no * h for a, h in ((-wide, -0.0008), (-wide + 0.0035, high), (-half - 0.0008, high), (-half, 0.0011), (half, 0.0011), (half + 0.0008, high), (wide - 0.0035, high), (wide, -0.0008))])
    for a, b in zip(rows, rows[1:]):
        for k in range(7):
            mid = (a[k] + a[k + 1] + b[k] + b[k + 1]) / 4
            no = skin_normal(mid)
            vs = [body.bm.verts.new(v) for v in (a[k], a[k + 1], b[k + 1], b[k])]
            if (vs[1].co - vs[0].co).cross(vs[3].co - vs[0].co).dot(no) < 0:
                vs.reverse()
            if k == 3:
                body.face(vs, PARTS, BLACK, None, False)
            else:
                body.face(vs, LIVERY, uvfn=S.fuselage_uv(mid, no), smooth=False)


for sy in (1, -1):
    joint([Vector((x_, sy * S.half_width(x_, -0.075), -0.075)) for x_ in [2.236 - 0.0550 * k for k in range(18)]])
for x_ in (2.135, 1.298):
    joint([Vector((x_, y_, z_)) for y_, z_ in S.ring(x_, 64)] + [Vector((x_, *S.ring(x_, 64)[0]))])
# spinner with back plate; the blades turn in its cut-outs (they are part of the propeller)
SPIN = [(0.262, 0.0), (0.258, 0.022), (0.245, 0.046), (0.215, 0.078), (0.165, 0.110), (0.105, 0.133), (0.040, 0.147), (-0.020, 0.152), (-0.030, 0.152)]
sp_uv = lambda p: S.uv("spinner", (math.atan2(p.y, p.z) / (2 * math.pi)) % 1.0, min(max((p.x - S.PROP_X + 0.03) / 0.3, 0), 1))      # noqa: E731
body.lathe([(a, r) for a, r in SPIN], (S.PROP_X, 0, 0), (1, 0, 0), LIVERY, uvfn=sp_uv, n=32)
body.lathe([(-0.030, 0.152), (-0.034, 0.156), (-0.040, 0.156), (-0.044, 0.150), (-0.044, 0.05)], (S.PROP_X, 0, 0), (1, 0, 0), METAL, n=32)
body.lathe([(-0.044, 0.085), (-0.10, 0.085)], (S.PROP_X, 0, 0), (1, 0, 0), PARTS, DARK, n=20)
# exhaust: short stack out of a cut-out in the lower right of the cowling, heat-stained, soot-black inside
hole = [SKIN_TREE.find_nearest(Vector((1.925 + 0.082 * math.cos(2 * math.pi * k / 28), -0.205 + 0.056 * math.sin(2 * math.pi * k / 28), -0.45)))[0] for k in range(28)]
hole = [[p + skin_normal(p) * h for p in hole] for h in (0.0014,)][0]
hm = sum(hole, Vector()) / len(hole)
hm = SKIN_TREE.find_nearest(hm)[0]
hm += skin_normal(hm) * 0.0014
for k in range(28):
    tri = [body.bm.verts.new(v) for v in (hm, hole[k], hole[(k + 1) % 28])]
    if (tri[1].co - tri[0].co).cross(tri[2].co - tri[0].co).dot(skin_normal(hm)) < 0:
        tri.reverse()
    body.face(tri, PARTS, BLACK, None, False)
body.tube([p + skin_normal(p) * 0.001 for p in hole + hole[:1]], 0.0028, LIVERY, (0.70, 0.70, 0.70), n=6, caps=False)
ex = [(1.965, -0.198, -0.38), (1.950, -0.201, -0.45), (1.925, -0.205, -0.52), (1.888, -0.208, -0.580), (1.862, -0.208, -0.610)]
body.tube(ex, 0.032, PARTS, (0.26, 0.21, 0.17), n=18, caps=False)
body.tube(ex[::-1], 0.0288, PARTS, BLACK, n=18, caps=False)
body.lathe([(0.0, 0.0288), (0.0, 0.032)], ex[-1], (Vector(ex[-1]) - Vector(ex[-2])).normalized(), PARTS, (0.28, 0.24, 0.20), n=18)
# fuel strainer drain, breather
body.tube([(1.28, 0.16, -0.50), (1.22, 0.17, -0.62)], 0.007, METAL, n=8)
# cowl flap line: outlet lip
body.box((1.185, -0.255, -0.572), (1.205, 0.255, -0.566), LIVERY, bevel=0.0)

# ------------------------------------------------------------------ wing ---
parts = {}
FX_FIX = [0.0, 0.0025, 0.008, 0.018, 0.035, 0.06, 0.10, 0.15, 0.22, 0.30, 0.38, 0.47, 0.56, 0.65, HINGE]


def wing_uv(top):
    return lambda p: S.uv("wingtop" if top else "wingbot", abs(p.y), p.x)


def lifting(mesh, side, stations, f0, f1, pos, thick, camber, uvtop, uvbot, open_back=False, nose=None, ends=(True, True), xs_=None):
    """wing piece between chord fractions f0..f1. stations: (span, leading edge x, chord, z). pos(side, span, x, dz, z) -> point"""
    fr = xs_ or [f0 + (f1 - f0) * (1 - math.cos(math.pi * k / 9)) / 2 for k in range(10)]
    up, lo = [], []
    for sp, le, ch, z in stations:
        u, d = [], []
        for f in fr:
            a, b = S.airfoil(f, thick, camber)
            if nose is not None and f < nose:       # rounded nose of a control surface
                q = math.sqrt(max(0.0, 1 - ((nose - f) / (nose - f0)) ** 2))
                m_ = (a + b) / 2
                a, b = m_ + (a - m_) * q, m_ + (b - m_) * q
            u.append(pos(side, sp, le - f * ch, a * ch, z))
            d.append(pos(side, sp, le - f * ch, b * ch, z))
        up.append(u)
        lo.append(d)
    bm_ = mesh.bm
    vu = [[bm_.verts.new(p) for p in r] for r in up]
    vl = [[(vu[i][k] if (Vector(p) - vu[i][k].co).length < 2e-4 else bm_.verts.new(p)) for k, p in enumerate(r)] for i, r in enumerate(lo)]
    fs = []
    for rows, uvf, rev in ((vu, uvtop, side < 0), (vl, uvbot, side > 0)):
        for a, b in zip(rows, rows[1:]):
            for i in range(len(fr) - 1):
                q = (a[i], a[i + 1], b[i + 1], b[i])
                fs.append(mesh.face(q if rev else q[::-1], LIVERY, uvfn=uvf))
    for on, i in ((ends[0], 0), (ends[1], -1)):
        if on:
            c = [bm_.verts.new(v.co) for v in vu[i] + vl[i][::-1] if True]
            f = mesh.face(c, LIVERY, (0.8, 0.8, 0.8), uvfn=uvbot, smooth=False)
    # blunt trailing edge, or the shroud in front of a flap
    a, b = vu, vl
    for i in range(len(stations) - 1):
        q = [bm_.verts.new(v.co) for v in (a[i][-1], a[i + 1][-1], b[i + 1][-1], b[i][-1])]
        mesh.face(q, PARTS if open_back else LIVERY, (0.20, 0.20, 0.205) if open_back else (0.9, 0.9, 0.9), uvfn=None if open_back else uvbot, smooth=False)
    return fs


wpos = lambda s, sp, x_, dz, z: (x_, s * sp, z + dz)      # noqa: E731


def st(ys):
    return [(y, *S.wing_station(y)[:2], S.wing_station(y)[2]) for y in ys]


for s in (1, -1):
    nm = "L" if s > 0 else "R"
    # one island up to the strut, one outside of it: build_cessna_damage.py breaks the wing there
    for ys, ends in (([S.ROOT_Y, 0.6, 1.2, 1.9, 2.55, 3.15], (True, False)), ([3.15, 3.8, 4.4, 5.2, 5.5], (False, False))):
        lifting(body, s, st(ys), 0, HINGE, wpos, 0.12, 0.02, wing_uv(True), wing_uv(False), open_back=True, ends=ends, xs_=FX_FIX)
    for y0, y1 in ((S.ROOT_Y, 0.6), (5.2, 5.5)):
        lifting(body, s, st([y0, y1]), HINGE, 1.0, wpos, 0.12, 0.02, wing_uv(True), wing_uv(False), xs_=[HINGE, 0.82, 0.91, 1.0], ends=(y0 > 1, y0 < 1))
    # the wing runs across the cabin roof: its nose hangs over the top of the windscreen, the underside ends on the roof
    rows = []
    for y in (0.0, 0.15, 0.30, 0.36, S.ROOT_Y + 0.02, 0.48):
        le, ch, z = S.wing_station(max(y, 0.0))
        r = []
        z = S.wing_station(S.ROOT_Y)[2]
        x_ = le - 0.105 * ch
        r.append((x_, s * y, min(S.section(x_)[1], z + S.airfoil(0.105)[1] * ch) - 0.004))
        for f in (0.10, 0.06, 0.035, 0.018, 0.008, 0.0025):
            r.append((le - f * ch, s * y, z + S.airfoil(f)[1] * ch))
        for f in FX_FIX[:-1] + [0.74, 0.82, 0.90, 0.96, 1.0]:
            x_ = le - f * ch
            foil = z + S.airfoil(f)[0] * ch
            r.append((x_, s * y, foil + (0.0015 if f > 0.05 else 0.0)))
        # behind the trailing edge it runs down onto the roof
        for f, t in ((1.02, 0.25), (1.05, 0.72), (1.085, 1.0)):
            x_ = le - (1 + (f - 1) * min(1.0, max(0.12, (0.49 - y) / 0.16))) * ch
            hit = SKIN_TREE.ray_cast(Vector((x_, s * y, 2.0)), Vector((0, 0, -1)))[0]
            low = max(hit.z if hit else -9.0, foil - (0.09 if y < 0.31 else 0.055 if y < 0.37 else 0.030 if y < 0.43 else 0.004)) - 0.004
            r.append((x_, s * y, foil + 0.0015 + (low - foil) * t))
        rows.append(r)
    body.rings(rows, LIVERY, uvfn=lambda p: S.uv("top", p.x, p.y), close=False, flip=s > 0)
    # drooped tip: the section shrinks towards the chord line while it bends down
    prev = None
    rings = []
    fr = FX_FIX + [0.82, 0.91, 1.0]
    for k in range(7):
        a = math.pi / 2 * k / 6
        y = 5.5 + 0.075 * math.sin(a)
        le, ch, z = S.wing_station(5.5)
        kk = max(math.cos(a), 0.0)
        r = []
        for f in fr + fr[-2:0:-1]:
            up = len(r) < len(fr)
            u, d = S.airfoil(f)
            m_ = d * 0.55 + u * 0.45
            v = u if up else d
            shrink = 1 - 0.06 * (1 - kk)
            r.append((le - ch * (0.5 + (f - 0.5) * shrink), s * y, z + ch * (m_ + (v - m_) * kk) - 0.006 * (1 - kk)))
        rings.append(r)
    body.rings(rings, LIVERY, uvfn=lambda p: S.uv("navy", 0.5, 0.5), flip=s < 0)
    # root fairing: a small fillet between the wing's underside and the cabin side
    le, ch, z = S.wing_station(0.55)
    row0, row1, row2 = [], [], []
    for k in range(19):
        f = 0.012 + 0.97 * k / 18
        x_ = le - f * ch
        zz = z + S.airfoil(f)[1] * ch
        yy = S.half_width(x_, zz - 0.05)
        row0.append((x_, s * (yy + 0.052), zz + 0.0005))
        row1.append((x_, s * (yy + 0.014), zz - 0.012))
        row2.append((x_, s * (yy - 0.004), zz - 0.050))
    body.rings([row0, row1, row2], LIVERY, uvfn=lambda p: S.uv("white", 0.4, 0.5), close=False, flip=s < 0)

    # ---- flaps and ailerons
    for pname, y0, y1 in (("Flap", 0.6, 3.15), ("Aileron", 3.15, 5.2)):
        a0, a1 = S.wing_station(y0), S.wing_station(y1)
        hinge = Vector(((a0[0] - a0[1] * HINGE + a1[0] - a1[1] * HINGE) / 2, s * (y0 + y1) / 2, (a0[2] + a1[2]) / 2))
        c = Mesh()
        ys = [y0 + 0.012, 1.6, 2.55, y1 - 0.012] if pname == "Flap" else [y0 + 0.012, 4.2, y1 - 0.012]
        lifting(c, s, st(ys), HINGE + 0.004, 1.0, wpos, 0.12, 0.02, wing_uv(True), wing_uv(False), nose=HINGE + 0.020,
                xs_=[HINGE + 0.004, HINGE + 0.006, HINGE + 0.011, HINGE + 0.020, 0.84, 0.92, 1.0])
        parts[pname + nm] = {"hinge": list(hinge), "axis": [0, 1, 0], "mesh": c}
    # the upper skin ends as a thin lip over the noses of flap and aileron
    lip = [[], [], []]
    for y in (0.605, 1.2, 1.9, 2.55, 3.15, 3.8, 4.4, 5.195):
        le, ch, z = S.wing_station(y)
        for row_, (f, dz) in zip(lip, ((HINGE - 0.016, 0.0002), (HINGE - 0.010, 0.0036), (HINGE + 0.0005, 0.0034))):
            row_.append((le - f * ch, s * y, z + S.airfoil(f)[0] * ch + dz))
    lip.append([(x_, y_, z_ - 0.0030) for x_, y_, z_ in lip[-1]])
    lip.append([(x_ + 0.030, y_, z_ - 0.0008) for x_, y_, z_ in lip[-1]])
    body.rings(lip, LIVERY, uvfn=lambda p: S.uv("wingtop", abs(p.y), p.x + 0.045), close=False, flip=s > 0)
    # flap tracks, aileron hinges, mass balance
    for y in (0.95, 1.95, 2.85):
        le, ch, z = S.wing_station(y)
        zz = z + S.airfoil(0.72)[1] * ch
        body.box((le - 0.80 * ch, s * y - 0.012, zz - 0.045), (le - 0.66 * ch, s * y + 0.012, zz + 0.02), LIVERY, bevel=0.008)
    for y in (3.45, 4.2, 4.95):
        le, ch, z = S.wing_station(y)
        zz = z + S.airfoil(0.74)[1] * ch
        body.box((le - 0.765 * ch, s * y - 0.006, zz - 0.018), (le - 0.715 * ch, s * y + 0.006, zz + 0.01), METAL)
    # strut: streamlined section, tapered ends in fittings
    le, ch, z = S.wing_station(2.62)
    top = Vector((0.17, s * 2.62, z + S.airfoil((le - 0.17) / ch)[1] * ch - 0.004))
    bot = Vector((0.32, s * (S.half_width(0.32, -0.40) - 0.01), -0.40))
    d = top - bot
    ln = d.length
    su = lambda p, b_=bot, d_=d.normalized(): S.uv("strut", (p - b_).dot(d_), p.x - (b_ + d_ * (p - b_).dot(d_)).x)      # noqa: E731
    rings = []
    for t in (0.0, 0.03, 0.06, 0.10, 0.5, 0.90, 0.94, 0.97, 1.0):
        w = 0.62 if t in (0.0, 1.0) else 0.80 if t in (0.03, 0.97) else 1.0
        p, t_ = bot + d * t, d.normalized()
        u = (Vector((1, 0, 0)) - t_ * t_.x).normalized()
        v = t_.cross(u)
        prof = [(-1.0, 0.0), (-0.6, 0.12), (-0.15, 0.235), (0.2, 0.26), (0.45, 0.22), (0.60, 0.12), (0.64, 0.0)]
        prof += [(a, -b) for a, b in prof[-2:0:-1]]
        rings.append([p + u * a * 0.068 * w + v * b * 0.075 for a, b in prof])
    body.rings(rings, LIVERY, uvfn=su, caps=(True, True))
    # fairing cuffs at both ends
    before = len(body.bm.verts)
    for q, dirn, big in ((bot, d.normalized(), 0.055), (top, -d.normalized(), 0.050)):
        body.tube([q - dirn * 0.03, q + dirn * 0.015, q + dirn * 0.05, q + dirn * 0.10], [big * 1.5, big * 1.35, big * 1.12, big * 0.92], LIVERY, n=14, squash=0.42,
                  uvfn=lambda p: S.uv("white", 0.5, 0.3))
    for vert in list(body.bm.verts)[before:]:          # the slanted cuff would come through the lining of the cabin
        if vert.co.z < 0:
            vert.co.y = s * max(abs(vert.co.y), S.half_width(vert.co.x, vert.co.z) - 0.010)
    # fitting at the root: a pressed plate that follows the skin, with screws, and the strut comes out of its middle
    skin_y = lambda x, z, o_: s * (S.half_width(x, z) + o_)      # noqa: E731
    plate = [[Vector((0.32 + 0.118 * k * math.cos(a), skin_y(0.32 + 0.118 * k * math.cos(a), -0.385 + 0.072 * k * math.sin(a), o_), -0.385 + 0.072 * k * math.sin(a)))
              for a in (2 * math.pi * i / 28 for i in range(28))] for k, o_ in ((1.0, -0.002), (0.985, 0.0035), (0.90, 0.0055), (0.45, 0.0075))]
    body.rings(plate, LIVERY, uvfn=lambda p: S.uv("white", 0.5, 0.3), flip=s > 0)
    for i in range(6):
        a = math.pi * 2 * (i + 0.5) / 6
        x, z = 0.32 + 0.094 * math.cos(a), -0.385 + 0.056 * math.sin(a)
        body.lathe([(0.0, 0.0062), (0.0016, 0.0054), (0.0022, 0.0)], (x, skin_y(x, z, 0.0052), z), (0, s, 0), METAL, n=8)
    # tie-down ring and fuel tank vent
    le, ch, z = S.wing_station(2.72)
    zz = z + S.airfoil(0.3)[1] * ch
    pts = [(le - 0.3 * ch, s * 2.72 + 0.016 * math.cos(a), zz - 0.018 + 0.018 * math.sin(a)) for a in (math.pi * 2 * k / 12 for k in range(13))]
    body.tube(pts, 0.0035, METAL, n=6, caps=False)
# pitot tube under the left wing, stall horn on the leading edge, fuel vent behind the left strut
le, ch, z = S.wing_station(3.0)
zz = z + S.airfoil(0.12)[1] * ch
body.tube([(le - 0.17 * ch, 2.98, zz + 0.01), (le - 0.15 * ch, 2.98, zz - 0.07), (le - 0.12 * ch, 2.98, zz - 0.095), (le + 0.02, 2.98, zz - 0.10)], [0.014, 0.012, 0.010, 0.008], PARTS, GREY, n=10)
body.tube([(0.02, 2.45, 1.03), (0.0, 2.45, 0.965), (0.05, 2.45, 0.95)], 0.006, METAL, n=8)
# landing and taxi light: a recess with two reflectors behind a clear cover in the left leading edge
LL = 2.15


def nose_patch(mesh, y0, y1, f_up, f_lo, off, mat, colour, ellipse_=None, n=12, m=9):
    """piece that follows the wing's leading edge, `off` metres in front of it; ellipse_: (centre y, half width) of a round one"""
    def at(y, t):
        f = (t * t) * (f_up if t > 0 else f_lo)
        le_, ch_, z_ = S.wing_station(y)
        q = lambda f_: Vector((le_ - f_ * ch_, y, z_ + S.airfoil(f_)[0 if t >= 0 else 1] * ch_))      # noqa: E731
        p, p2 = q(f), q(f + 0.002)
        no = Vector((0, 1, 0)).cross(p2 - p).normalized()
        if no.x < 0 and abs(no.x) > 0.02 or (abs(no.x) <= 0.02 and no.z * t < 0):
            no = -no
        if abs(t) < 0.12:
            no = Vector((1, 0, 0))
        return p + no * off
    rows = []
    for i in range(m):
        t = -1 + 2 * i / (m - 1)
        if ellipse_:
            t *= 0.999
            w = ellipse_[1] * math.sqrt(1 - t * t)
            rows.append([at(ellipse_[0] - w + 2 * w * k / (n - 1), t * 0.8) for k in range(n)])
        else:
            rows.append([at(y0 + (y1 - y0) * k / (n - 1), t) for k in range(n)])
    mesh.rings(rows, mat, colour, close=False, flip=True)


nose_patch(body, LL - 0.165, LL + 0.165, 0.016, 0.022, 0.0012, PARTS, DARK)
nose_patch(body, LL - 0.172, LL + 0.172, 0.018, 0.024, 0.0060, GLASS, (1, 1, 1))

# ------------------------------------------------------------------ tail ---
HT_Z = 0.30


def stab_st(ys):
    return [(y, -4.55 - (y - 0.08) / 1.64 * 0.40, 1.30 - (y - 0.08) / 1.64 * 0.50, HT_Z) for y in ys]


def stab_uv(top_):
    return lambda p: S.uv("stabtop" if top_ else "stabbot", abs(p.y), p.x)


def tip(mesh, s, stat, fr, thick, camber, pos, width, uvfn, flip):
    rings = []
    sp, le, ch, z = stat
    for k in range(5):
        a = math.pi / 2 * k / 4
        kk = math.cos(a)
        r = []
        f_all = fr + fr[-2:0:-1]
        for i, f in enumerate(f_all):
            u, d = S.airfoil(f, thick, camber)
            m_ = (u + d) / 2
            v = u if i < len(fr) else d
            c = (fr[0] + fr[-1]) / 2
            r.append(pos(s, sp + width * math.sin(a), le - ch * (c + (f - c) * (1 - 0.05 * (1 - kk))), ch * (m_ + (v - m_) * kk), z))
        rings.append(r)
    mesh.rings(rings, LIVERY, uvfn=uvfn, flip=flip)


F_STAB = [0, 0.004, 0.012, 0.03, 0.07, 0.14, 0.25, 0.38, 0.5, 0.60]
F_ELEV = [0.603, 0.606, 0.613, 0.622, 0.75, 0.88, 1.0]
elev = Mesh()
el_hinge = Vector((-4.55 - 1.3 * 0.6, 0, HT_Z))
for s in (1, -1):
    # starts inside the tail cone
    lifting(body, s, stab_st([0.04, 0.5, 1.1, 1.70]), 0, 0.6, wpos, 0.09, 0.0, stab_uv(True), stab_uv(False), open_back=True, ends=(False, False), xs_=F_STAB)
    tip(body, s, stab_st([1.70])[0], F_STAB, 0.09, 0.0, wpos, 0.03, stab_uv(True), s < 0)
    lifting(elev, s, stab_st([0.095, 0.5, 1.1, 1.70]), 0.603, 1.0, wpos, 0.09, 0.0, stab_uv(True), stab_uv(False), nose=0.622, xs_=F_ELEV, ends=(True, False))
    tip(elev, s, stab_st([1.70])[0], F_ELEV, 0.09, 0.0, wpos, 0.03, stab_uv(True), s < 0)
elev.tube([(-5.355, 0.10, HT_Z), (-5.355, -0.10, HT_Z)], 0.016, METAL, n=8)
parts["Elevator"] = {"hinge": list(el_hinge), "axis": [0, 1, 0], "mesh": elev}

FIN0, FIN1 = 0.36, 1.61
fpos = lambda s, sp, x_, dz, z: (x_, dz, sp)      # noqa: E731
fin_uv = lambda p: S.uv("fin", p.x, p.z)      # noqa: E731


def fin_st(hs, rudder=False):
    out = []
    for h in hs:
        t = (h - FIN0) / (FIN1 - FIN0)
        le, hx = -4.20 - 0.85 * t, -5.161 - 0.323 * t
        te = -5.60 - 0.15 * t
        # chord so that the hinge line stays at 62 %
        ch = (le - hx) / 0.62
        out.append((h, le, ch, te))
    return out


hs = [FIN0 - 0.10, 0.6, 0.85, 1.1, 1.35, 1.54]
F_FIN = [0, 0.004, 0.012, 0.03, 0.07, 0.14, 0.25, 0.38, 0.5, 0.62]
lifting(body, -1, fin_st(hs), 0, 0.62, fpos, 0.10, 0.0, fin_uv, fin_uv, open_back=True, ends=(False, False), xs_=F_FIN)
# fin cap over fin and rudder
r_ = Mesh()
f0 = fin_st([0.372, 0.6, 0.85, 1.1, 1.35, 1.535])
bmr = r_.bm
rows_u, rows_l = [], []
for h, le, ch, te in f0:
    u, d = [], []
    hx = le - 0.62 * ch
    hw = S.airfoil(0.62, 0.10, 0.0)[0] * ch
    for q in (0.0, 0.012, 0.04, 0.08, 0.4, 0.7, 1.0):
        x_ = hx - 0.005 - (hx - 0.005 - te) * q
        t_ = hw * (math.sqrt(max(0.0, 1 - (1 - q / 0.08) ** 2)) if q < 0.08 else 1 - 0.93 * (q - 0.08) / 0.92)
        u.append((x_, t_, h))
        d.append((x_, -t_, h))
    rows_u.append(u)
    rows_l.append(d)
r_.rings(rows_u, LIVERY, uvfn=fin_uv, close=False, flip=False)
r_.rings(rows_l, LIVERY, uvfn=fin_uv, close=False, flip=True)
for rows, i in ((0, 0), (-1, -1)):
    c = [bmr.verts.new(p) for p in rows_u[rows] + rows_l[rows][::-1]]
    r_.face(c if rows else c[::-1], LIVERY, (0.7, 0.7, 0.7), uvfn=fin_uv, smooth=False)
r_.rings([[rows_u[i][-1] for i in range(len(f0))], [rows_l[i][-1] for i in range(len(f0))]], LIVERY, uvfn=fin_uv, close=False)
# horn balance above the fin line, trim tab hinge
parts["Rudder"] = {"hinge": [-5.161, 0, 0.36], "axis": [0, 0, 1], "hinge_top": [-5.484, 0, 1.61], "mesh": r_}
h, le, ch, te = fin_st([1.545])[0]
cap = []
for k in range(5):
    a = math.pi / 2 * k / 4
    r = []
    for f in F_FIN + [0.8, 1.0] + [0.8] + F_FIN[-1:0:-1]:
        up = len(r) < len(F_FIN) + 2
        x_ = le - f * ch if f <= 0.62 else (le - 0.62 * ch) + ((te - 0.0) - (le - 0.62 * ch)) * (f - 0.62) / 0.38
        t_ = S.airfoil(min(f, 0.62), 0.10, 0.0)[0] * ch if f <= 0.62 else S.airfoil(0.62, 0.10, 0.0)[0] * ch * (1 - 0.93 * (f - 0.62) / 0.38)
        x_ = -5.3 + (x_ + 5.3) * (1 - 0.10 * (1 - math.cos(a)))
        r.append((x_ - 0.02 * math.sin(a), (t_ if up else -t_) * max(math.cos(a), 0.02), h + 0.065 * math.sin(a)))
    cap.append(r)
body.rings(cap, LIVERY, uvfn=fin_uv, flip=False, caps=(True, True))


def fus_top(x_):
    return S.section(x_)[1]


# dorsal fin: grows out of the fuselage back behind the rear window and runs into the fin's leading edge
dx0, dx1 = -2.45, -4.20 - 0.85 * 0.27
dz0, dz1 = fus_top(-2.45), 0.36 + 0.27 * 1.25
rings = []
for k in range(15):
    t = k / 14
    x_ = dx0 + (dx1 - 0.05 - dx0) * t
    z_ = max(dz0 + (dz1 - dz0) * t, fus_top(x_) + 0.001)
    base = fus_top(x_) - 0.05
    w = 0.006 + 0.036 * t ** 0.8
    r = []
    for j in range(13):
        q = j / 12 * 2 - 1
        # foot spreads into the fuselage back like a fillet
        h_ = 1 - abs(q) ** 0.55 if abs(q) < 1 else 0.0
        r.append((x_, math.copysign(abs(q) ** 2.2, q) * (w * 2.6) if abs(q) > 0.55 else q * w * 1.25, base + (z_ - base) * (1 - abs(q) ** 3.5)))
    rings.append(r)
body.rings(rings, LIVERY, uvfn=lambda p: S.uv("right" if p.y < 0 else "left", p.x, p.z), close=False, flip=False)
# tail cone end
body.lathe([(-0.01, 0.0), (0.0, 0.03), (0.03, 0.05)], (-5.585, 0, 0.278), (1, 0, 0), LIVERY, uvfn=lambda p: S.uv("white", 0.5, 0.5), n=14)
# tail tie-down skid
body.tube([(-5.15, 0, 0.16), (-5.20, 0, 0.09), (-5.27, 0, 0.09), (-5.30, 0, 0.19)], 0.007, METAL, n=8)

# ------------------------------------------------------------------ undercarriage ---


def pant_uv(c):
    return lambda p: S.uv("pant", p.x - c.x, p.z - c.z)


def pant(mesh, c, k=1.0):
    """wheel fairing: teardrop with a flat cut below, open for the tyre"""
    rings = []
    n = 24
    for i in range(23):
        t = i / 22
        x_ = 0.375 - 1.09 * t
        q = t
        w = 0.112 * (2.9 * (math.sqrt(q) * (1 - q) + 0.10 * q * (1 - q))) * 0.90
        up = 0.245 * min(1.0, 2.9 * (math.sqrt(q) * (1 - q) + 0.12 * q * (1 - q)) * 0.93)
        dn = min(0.122, 0.185 * min(1.0, 3.3 * (math.sqrt(q) * (1 - q) ** 1.15)))      # cut flat below: the tyre stands out
        zc = -0.015 + 0.085 * q ** 2
        r = []
        for j in range(n):
            a = 2 * math.pi * j / n
            cs, sn = math.cos(a), math.sin(a)
            e = 2.3
            r.append((c.x + x_ * k, c.y + math.copysign(abs(cs) ** (2 / e), cs) * max(w, 0.002) * k,
                      c.z + (zc + math.copysign(abs(sn) ** (2 / e), sn) * max(up if sn > 0 else dn, 0.002)) * k))
        rings.append(r)
    mesh.rings(rings, LIVERY, uvfn=pant_uv(c), caps=(True, True))
    w = 0.083 * k
    mesh.box((c.x - 0.185 * k, c.y - w, c.z - 0.1405 * k), (c.x + 0.185 * k, c.y + w, c.z - 0.10 * k), PARTS, BLACK, bevel=0.003)      # dark gap round the tyre


def wheel(mesh, c, r, w):
    prof = []
    for k in range(13):
        a = math.pi * k / 12
        prof.append((-w / 2 * math.cos(a) * (1.0 if True else 1), r * (0.80 + 0.20 * math.sin(a) ** 0.6)))
    prof = [(-w * 0.42, r * 0.50)] + prof + [(w * 0.42, r * 0.50)]
    mesh.lathe(prof, c, (0, 1, 0), PARTS, RUBBER, n=28)
    for s_ in (1, -1):
        mesh.lathe([(s_ * w * 0.40, r * 0.55), (s_ * w * 0.34, r * 0.45), (s_ * w * 0.38, r * 0.2), (s_ * w * 0.42, 0.001)], c, (0, 1, 0), METAL, n=20)


for s in (1, -1):
    # tapered spring leg out of the belly, brake line, step, brake disc and caliper
    p = [(-0.34, s * 0.42, -0.500), (-0.345, s * 0.62, -0.600), (-0.35, s * 0.86, -0.755), (-0.35, s * 1.05, -0.890), (-0.35, s * 1.155, -0.965)]
    body.tube(p, [0.060, 0.052, 0.045, 0.040, 0.037], LIVERY, n=14, squash=0.42, uvfn=lambda q: S.uv("strut", abs(q.y), q.x + 0.35))
    body.tube([(a, b, c_ - 0.022) for a, b, c_ in p], 0.0045, PARTS, BLACK, n=6)
    # fairing where the leg meets the belly
    body.tube([(-0.34, s * 0.40, -0.47), (-0.342, s * 0.52, -0.545), (-0.344, s * 0.62, -0.601)], [0.115, 0.085, 0.056], LIVERY, n=14, squash=0.42, uvfn=lambda q: S.uv("white", 0.5, 0.5))
    # step: painted plate with a worn anti-slip pad, on a bracket that is clamped round the leg
    body.box((-0.375, min(s * 0.685, s * 0.805), -0.640), (-0.255, max(s * 0.685, s * 0.805), -0.626), PARTS, (0.50, 0.50, 0.49), bevel=0.006)
    body.box((-0.367, min(s * 0.693, s * 0.797), -0.628), (-0.263, max(s * 0.693, s * 0.797), -0.6235), PARTS, (0.15, 0.15, 0.15), bevel=0.002)
    for x_ in (-0.345, -0.315, -0.285):
        body.box((x_ - 0.004, min(s * 0.700, s * 0.790), -0.625), (x_ + 0.004, max(s * 0.700, s * 0.790), -0.6215), PARTS, (0.24, 0.24, 0.24))
    body.tube([(-0.345, s * 0.735, -0.690), (-0.335, s * 0.742, -0.660), (-0.320, s * 0.745, -0.634)], [0.020, 0.013, 0.017], PARTS, (0.42, 0.42, 0.42), n=10)
    body.tube([(-0.348, s * 0.705, -0.640 - 0.018), (-0.348, s * 0.775, -0.640 - 0.066)], 0.050, PARTS, (0.45, 0.45, 0.45), n=14, squash=0.46)
    c = Vector((-0.35, s * 1.25, -1.0))
    wheel(body, c, 0.200, 0.140)
    body.lathe([(-0.004, 0.02), (-0.004, 0.105), (0.004, 0.105), (0.004, 0.02)], (c.x, c.y - s * 0.085, c.z), (0, 1, 0), METAL, n=24)
    body.box((c.x - 0.115, c.y - s * 0.085 - 0.022, c.z - 0.045), (c.x - 0.055, c.y - s * 0.085 + 0.022, c.z + 0.045), PARTS, GREY, bevel=0.006)
    pant(body, c)
nc = Vector((1.60, 0, -1.03))
wheel(body, nc, 0.170, 0.110)
pant(body, nc, 0.88)
body.tube([(1.655, 0, -0.45), (1.632, 0, -0.70)], 0.038, LIVERY, n=16, uvfn=lambda q: S.uv("white", 0.3, 0.5))
body.tube([(1.634, 0, -0.68), (1.628, 0, -0.745)], 0.046, METAL, n=16)
body.tube([(1.632, 0, -0.70), (1.612, 0, -0.90)], 0.024, METAL, n=14)
for a, b in (((1.590, 0, -0.70), (1.535, 0, -0.775)), ((1.535, 0, -0.775), (1.580, 0, -0.86))):       # torque link
    body.tube([a, b], 0.011, PARTS, GREY, n=8)
body.tube([(1.70, 0.045, -0.50), (1.66, 0.045, -0.74)], 0.012, METAL, n=8)                             # shimmy damper
for s in (1, -1):
    body.tube([(1.62, s * 0.075, -1.03), (1.615, s * 0.070, -0.92), (1.612, s * 0.02, -0.865)], 0.013, PARTS, GREY, n=8)

# ------------------------------------------------------------------ small things outside ---
for s in (1, -1):
    y = lambda x_, z_: s * S.half_width(x_, z_)      # noqa: E731
    # door handle in its recess, hinges
    body.box((-0.335, y(-0.27, 0.18) - 0.010, 0.168), (-0.215, y(-0.27, 0.18) + 0.006, 0.190), METAL, bevel=0.005)
    for z_ in (0.33, -0.20):
        body.tube([(0.806, y(0.8, z_) + s * 0.002, z_ - 0.035), (0.806, y(0.8, z_) + s * 0.002, z_ + 0.035)], 0.0065, LIVERY, n=8, uvfn=lambda q: S.uv("white", 0.5, 0.5))
    # cabin air inlet on the wing root's leading edge, static wicks
    for yy in (3.7, 4.3, 4.9):
        le, ch, z = S.wing_station(yy)
        xx, zz = le - ch, z + S.airfoil(1.0)[0] * ch
        body.tube([(xx + 0.02, s * (yy + 0.7 if yy > 4.8 else yy), zz)], 0.002, PARTS) if False else None
# antennas: two COM whips, GPS puck, ELT whip, VOR rods on the fin, transponder stub on the belly
for y_ in (0.22, -0.22):
    xa = -0.62
    za = S.wing_station(0.4)[2] + S.airfoil((0.62 + 0.62) / 1.63)[0] * 1.63 - 0.02
    # swept blades: thin whips looked like scratches on the wing from above
    blade = []
    for q, z_ in ((0.0, 1.135), (0.06, 1.165), (0.35, 1.22), (0.70, 1.30), (0.93, 1.352), (1.0, 1.360)):
        ch_, x_ = 0.105 - 0.055 * q, xa + 0.05 - 0.115 * q
        w_ = 0.011 * (1 - 0.55 * q) * (0.35 if q == 1.0 else 1.0)
        blade.append([(x_ - ch_ * f_, y_ + sd * w_ * t_, z_) for f_, t_, sd in ((0, 0, 1), (0.12, 0.7, 1), (0.40, 1.0, 1), (0.75, 0.6, 1), (1.0, 0.05, 1), (0.75, 0.6, -1), (0.40, 1.0, -1), (0.12, 0.7, -1))])
    body.rings(blade, PARTS, (0.62, 0.62, 0.61), caps=(False, True), flip=True)
body.lathe([(0.0, 0.055), (0.012, 0.052), (0.018, 0.035), (0.020, 0.0)], (-0.30, 0.0, 1.183), (0, 0, 1), PARTS, (0.8, 0.8, 0.79), n=18)
body.tube([(-2.9, 0.0, 0.60), (-3.02, 0.06, 0.78), (-3.1, 0.07, 0.90)], [0.006, 0.003, 0.002], PARTS, BLACK, n=6)
for s in (1, -1):
    body.tube([(-4.99, s * 0.028, 1.36), (-5.02, s * 0.07, 1.365), (-5.10, s * 0.20, 1.37), (-5.28, s * 0.42, 1.375)], [0.009, 0.006, 0.005, 0.004], PARTS, (0.7, 0.7, 0.7), n=8)
body.tube([(-1.3, 0.0, -0.50), (-1.32, 0.0, -0.60)], [0.012, 0.007], PARTS, BLACK, n=8)
body.box((-2.32, -0.012, -0.44), (-2.10, 0.012, -0.30), LIVERY, bevel=0.010)
# windshield: fresh air thermometer and a wiper-less rain gutter above the doors
for s in (1, -1):
    row = [(x_, s * (S.half_width(x_, 0.972) + 0.002), 0.972) for x_ in [0.56 - 0.1 * k for k in range(18)]]
    body.tube(row, 0.006, LIVERY, n=6, uvfn=lambda q: S.uv("white", 0.5, 0.5))

# ------------------------------------------------------------------ lamps (own mesh: kept out of Lumen by the game) ---
lamps = Mesh()


def ball(mesh, c, r, mat, squash=(1, 1, 1)):
    t = bmesh.new()
    bmesh.ops.create_uvsphere(t, u_segments=14, v_segments=8, radius=1.0)
    mesh.merge(t, mat, xf=Matrix.Translation(c) @ Matrix.Diagonal((r * squash[0], r * squash[1], r * squash[2], 1)))


for s, m_ in ((1, NAVRED), (-1, NAVGREEN)):
    le, ch, z = S.wing_station(5.5)
    zz = z + ch * (S.airfoil(0.08)[0] + S.airfoil(0.08)[1]) / 2
    ball(lamps, (le - 0.10, s * 5.578, zz), 0.030, m_, (1.5, 0.75, 0.8))
    ball(lamps, (le - 0.24, s * 5.590, zz + 0.008), 0.020, STROBE, (1.2, 0.8, 0.8))
ball(lamps, (-5.602, 0, 0.278), 0.024, NAVWHITE)
ball(lamps, (-5.42, 0, 1.690), 0.036, BEACON, (1, 1, 1.35))
body.lathe([(0.0, 0.042), (0.03, 0.040), (0.036, 0.0)], (-5.42, 0, 1.612), (0, 0, 1), PARTS, GREY, n=16)
for y in (LL - 0.078, LL + 0.078):
    nose_patch(body, 0, 0, 0.016, 0.022, 0.0018, METAL, (0.30, 0.30, 0.31), ellipse_=(y, 0.060))      # chrome ring, bowl getting brighter to the middle, bulb
    nose_patch(body, 0, 0, 0.0125, 0.0165, 0.0024, PARTS, (0.05, 0.05, 0.055), ellipse_=(y, 0.053))
    nose_patch(body, 0, 0, 0.0110, 0.0150, 0.0030, METAL, (0.75, 0.75, 0.76), ellipse_=(y, 0.049))
    nose_patch(body, 0, 0, 0.0050, 0.0065, 0.0036, METAL, (1.5, 1.5, 1.5), ellipse_=(y, 0.033))
    nose_patch(lamps, 0, 0, 0.0016, 0.0020, 0.0042, NAVWHITE, (1, 1, 1), ellipse_=(y, 0.017))

# ------------------------------------------------------------------ propeller ---
pr = Mesh()
prof = [(px, pz) for px, pz in [(f, S.airfoil(f, 1.0, 0.0)[0]) for f in (0, 0.02, 0.07, 0.16, 0.3, 0.48, 0.68, 0.86, 1.0)]]
for s in (1, -1):
    rings = []
    for r, ch, tw, th in ((0.075, 0.075, 62, 0.62), (0.14, 0.088, 55, 0.42), (0.22, 0.110, 47, 0.24), (0.34, 0.130, 37, 0.15), (0.48, 0.134, 29, 0.115), (0.62, 0.128, 23.5, 0.095),
                          (0.76, 0.124, 19.5, 0.08), (0.80, 0.119, 18.6, 0.078), (0.86, 0.110, 17.5, 0.072), (0.91, 0.098, 16.8, 0.066), (0.945, 0.078, 16.2, 0.062), (0.960, 0.050, 16, 0.06), (0.965, 0.020, 16, 0.06)):
        a = math.radians(tw)
        ring_ = []
        for i, (px, pz) in enumerate(prof + prof[-2:0:-1]):
            up = i < len(prof)
            lx, lz = (px - 0.38) * ch, pz * th * ch * 0.5 * (1.35 if up else -0.65)
            # seen from the cockpit the propeller turns clockwise: the leading edge of the upper blade points right (-Y)
            ring_.append((-lx * math.sin(a) + lz * math.cos(a), s * (lx * math.cos(a) + lz * math.sin(a)), s * r))
        rings.append(ring_)
    tip_from = 7
    pr.rings(rings[:tip_from + 1], PROP, (0.035, 0.035, 0.037), caps=(True, False))
    pr.rings(rings[tip_from:tip_from + 2], PROP, (0.75, 0.74, 0.70))
    pr.rings(rings[tip_from + 1:], PROP, (0.52, 0.030, 0.028), caps=(False, True))
bmesh.ops.recalc_face_normals(pr.bm, faces=pr.bm.faces)
parts["Propeller"] = {"hinge": [S.PROP_X, 0, 0], "axis": [1, 0, 0], "mesh": pr}
# disc of the turning propeller, slightly coned; UV: the unit square, the picture of the blurred blades is in the material
di = Mesh()
n = 64
ringv = []
for rr in (0.10, 0.45, 0.80, 0.985):
    ringv.append([(0.004 + 0.004 * rr, rr * math.cos(2 * math.pi * k / n), rr * math.sin(2 * math.pi * k / n)) for k in range(n)])
di.rings(ringv, DISC, uvfn=lambda p: (0.5 - p.y / 2, 0.5 + p.z / 2))
# the depth of the twisted blades: bands that the material shows only from the side and from above, where the disc is a line. Vertex colour 0
for rr, hw in ((0.24, 0.042), (0.38, 0.038), (0.52, 0.030), (0.66, 0.024), (0.78, 0.020), (0.87, 0.016), (0.95, 0.012)):
    di.rings([[(q_, rr * math.cos(2 * math.pi * k / 48), rr * math.sin(2 * math.pi * k / 48)) for k in range(48)] for q_ in (-hw, hw)], DISC, (0, 0, 0), uvfn=lambda p: (0.5 - p.y / 2, 0.5 + p.z / 2))
parts["PropDisc"] = {"hinge": [S.PROP_X, 0, 0], "axis": [1, 0, 0], "mesh": di}
parts["Airframe"] = {"hinge": [0, 0, 0], "axis": [0, 0, 1], "mesh": body}
parts["Lights"] = {"hinge": [0, 0, 0], "axis": [0, 0, 1], "mesh": lamps}

# ------------------------------------------------------------------ objects, normals, occlusion, export ---
body.bm.verts.index_update()
skin_ids = {v.index for v in SKIN_VERTS if v.is_valid}
for i in parts.values():
    clean(i["mesh"].bm)
orient([(i["mesh"].bm, i["hinge"] if n == "Propeller" else (0, 0, 0)) for n, i in parts.items() if n != "PropDisc"],
       [(math.cos(k * math.pi / 6) * r, math.sin(k * math.pi / 6) * r, z) for r in (7.5, 3.5) for k in range(12) for z in (-1.1, 0.3, 1.8, 4.5)], 9000, (5.7, 5.7, 1.5), (GLASS,))
objs = {}
for name, info in parts.items():
    mesh = info.pop("mesh")
    b = mesh.bm
    if name in ("Airframe",):
        # keep the order of the skin's vertices: their normals come from the uncut fuselage
        pass
    ob = new_obj(name, b)
    objs[name] = ob
me = objs["Airframe"].data
nrm = [v.normal.copy() for v in me.vertices]
for i in skin_ids:
    nrm[i] = skin_normal(me.vertices[i].co)
# the front of the cowling is a flat cap with a rounded edge; everything else keeps its own normal per corner
cn = [c.vector.copy() for c in me.corner_normals]
for li, lp in enumerate(me.loops):
    if lp.vertex_index in skin_ids and me.vertices[lp.vertex_index].co.x < 2.286:
        cn[li] = nrm[lp.vertex_index]
me.normals_split_custom_set([tuple(v) for v in cn])

if "--noao" not in args:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 48
    sc.render.bake.target = "VERTEX_COLORS"
    if sc.world is None:
        sc.world = bpy.data.worlds.new("W")
    sc.world.light_settings.distance = 1.2
    glassy = []
    for name in ("Airframe", "FlapL", "FlapR", "AileronL", "AileronR", "Elevator", "Rudder"):
        ob = objs[name]
        for o in bpy.data.objects:                # the helpers of the booleans lie exactly on the skin
            o.hide_render = o.name not in objs or o.name in ("PropDisc", "Propeller", "Lights")
        a = ob.data.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
        ob.data.color_attributes.active_color = a
        ob.data.color_attributes.render_color_index = ob.data.color_attributes.find("AO")
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="AO")
        col, ao = ob.data.color_attributes["Col"], ob.data.color_attributes["AO"]
        mat_of = [0] * len(ob.data.loops)
        for p in ob.data.polygons:
            for li in p.loop_indices:
                mat_of[li] = p.material_index
        # a single vertex under a hinge or an antenna would spread a dark smear over the paint around it: not darker than most of its neighbours
        vao = {}
        for lp in ob.data.loops:
            if mat_of[lp.index] == LIVERY:
                vao.setdefault(lp.vertex_index, []).append(ao.data[lp.index].color[0])
        vao = {v: sum(q) / len(q) for v, q in vao.items()}
        near = {}
        for e in ob.data.edges:
            for v, w in (e.vertices, e.vertices[::-1]):
                if v in vao and w in vao:
                    near.setdefault(v, []).append(vao[w])
        for lp in ob.data.loops:
            q = sorted(near.get(lp.vertex_index, ()))
            if mat_of[lp.index] == LIVERY and q:
                k = max(ao.data[lp.index].color[0], q[len(q) * 2 // 3] * 0.95)
                ao.data[lp.index].color = (k, k, k, 1)
        for i in range(len(ob.data.loops)):
            if mat_of[i] == GLASS:
                continue
            k = max(0.25, min(1.0, 0.30 + 0.80 * ao.data[i].color[0]))
            if name == "Airframe" and mat_of[i] == LIVERY:         # the wide triangles of the skin would drag the shade of the strut's root far over the door
                p = ob.data.vertices[ob.data.loops[i].vertex_index].co
                k = max(k, 0.88 * min(1.0, max(0.0, 1.6 - math.dist((p.x, abs(p.y), p.z), (0.30, 0.56, -0.36)) / 0.45)))
            c = col.data[i].color
            col.data[i].color = (c[0] * k, c[1] * k, c[2] * k, 1)
        ob.data.color_attributes.remove(ob.data.color_attributes["AO"])
        ob.data.color_attributes.active_color = ob.data.color_attributes["Col"]
        ob.data.color_attributes.render_color_index = 0
    for o in objs.values():
        o.hide_render = False


def drop_unused(me):
    used = sorted({p.material_index for p in me.polygons})
    idx = [used.index(p.material_index) for p in me.polygons]
    names = [me.materials[i] for i in used]
    me.materials.clear()
    for m in names:
        me.materials.append(m)
    for p, i in zip(me.polygons, idx):
        p.material_index = i


top_, bot_ = Vector(parts["Rudder"]["hinge_top"]), Vector(parts["Rudder"]["hinge"])
parts["Rudder"]["axis"] = list((top_ - bot_).normalized())
for name, info in parts.items():
    ob = objs[name]
    h = info["hinge"]
    if name not in ("Propeller", "PropDisc"):          # those are built around their hub
        ob.data.transform(Matrix.Translation(-Vector(h)))
    drop_unused(ob.data)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_Cessna_{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True, global_scale=1.0,
                             mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR", use_tspace=False)
    ob.location = h
    info["ue_location_cm"] = [h[0] * 100, -h[1] * 100, h[2] * 100]
    a = info["axis"]
    info["ue_axis"] = [a[0], -a[1], a[2]]
    ob.data.calc_loop_triangles()
    print("CESSNA", name, len(ob.data.loop_triangles), "tris", [m.name for m in ob.data.materials], [round(v, 3) for v in ob.dimensions])
for o in list(bpy.data.objects):
    if o.name.startswith("cut_") or o.name in ("skin", "lining"):
        bpy.data.objects.remove(o, do_unlink=True)
with open(os.path.join(OUT, "parts.json"), "w") as f:
    json.dump(parts, f, indent=2)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "cessna.blend"))
print("CESSNA_DONE", OUT)
