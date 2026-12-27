"""Builds the 30 cm model plane (foam trainer with rubber-banded wing) and exports one FBX per part that moves or can break off.

Run:  blender -b -P Tools/build_modelplane.py -- [out_dir] [--preview]

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on import). Origin = centre of gravity; the wheels stand
5.2 cm below it (FToyModel::WheelHeight). Run make_modelplane_textures.py first: it draws the skin and knows its layout.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
dirs = [a for a in argv if not a.startswith("--")]
OUT = dirs[0] if dirs else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "modelplane")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_modelplane_textures as skin      # noqa: E402

# Colour, roughness, metal: they travel in the vertex colours and the second UV, one material draws all of them (build_level.py, import_modelplane)
LOOKS = {
    "Dark": ((0.018, 0.018, 0.020), 0.50, 0), "Tire": ((0.022, 0.021, 0.020), 0.88, 0), "Steel": ((0.58, 0.57, 0.55), 0.28, 1), "Bell": ((0.10, 0.12, 0.17), 0.30, 1),
    "Copper": ((0.30, 0.105, 0.035), 0.6, 0), "Prop": ((0.72, 0.17, 0.015), 0.30, 0), "Band": ((0.36, 0.215, 0.105), 0.60, 0), "Wood": ((0.46, 0.27, 0.12), 0.7, 0),
    "Red": ((0.45, 0.012, 0.007), 0.35, 0), "WireR": ((0.50, 0.02, 0.012), 0.45, 0), "WireY": ((0.65, 0.38, 0.02), 0.45, 0), "White": ((0.62, 0.61, 0.57), 0.55, 0),
    "Servo": ((0.022, 0.050, 0.145), 0.32, 0), "Shrink": ((0.10, 0.012, 0.012), 0.35, 0), "Skin": ((0.50, 0.27, 0.16), 0.6, 0), "Cap": ((0.16, 0.070, 0.030), 0.6, 0), "Scarf": ((0.60, 0.58, 0.52), 0.8, 0), "Jacket": ((0.20, 0.125, 0.06), 0.75, 0), "Lens": ((0.10, 0.16, 0.18), 0.08, 0),
}
NORMALS = {}
MATS = {}
for n in ("M_MpSkin", "M_MpParts", "M_MpCanopy", "M_MpDisc"):
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    nt = m.node_tree
    b = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    if n == "M_MpSkin":
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(OUT, "T_Mp_Skin.png"))
        t.image.alpha_mode = "CHANNEL_PACKED"
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs[0].default_value = 1
        nt.links.new(t.outputs[0], mx.inputs[6])
        nt.links.new(vc.outputs[0], mx.inputs[7])
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
        nt.links.new(t.outputs[1], b.inputs["Roughness"])
        t2 = nt.nodes.new("ShaderNodeTexImage")
        t2.image = bpy.data.images.load(os.path.join(OUT, "T_Mp_Skin_N.png"))
        t2.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs[0].default_value = .6
        nt.links.new(t2.outputs[0], nm.inputs[1])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    elif n == "M_MpParts":
        nt.links.new(vc.outputs[0], b.inputs["Base Color"])
        u = nt.nodes.new("ShaderNodeUVMap")
        u.uv_map = "Surface"
        sp = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(u.outputs[0], sp.inputs[0])
        nt.links.new(sp.outputs[0], b.inputs["Roughness"])
        nt.links.new(sp.outputs[1], b.inputs["Metallic"])
    else:
        b.inputs["Alpha"].default_value = 0.2
        b.inputs["Roughness"].default_value = .05
    MATS[n] = m


def obj(name, bm, look, sharp=38):
    """look: a name from LOOKS, "skin:wing" / "skin:fus" / "skin:stab" / "skin:fin", or a material"""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.set_sharp_from_angle(angle=math.radians(sharp))
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    uv, sf = me.uv_layers.new(name="UVMap"), me.uv_layers.new(name="Surface")
    c, rough, metal = LOOKS.get(look, ((1, 1, 1), .5, 0))
    me.materials.append(MATS["M_MpSkin" if look.startswith("skin") else look if look in MATS else "M_MpParts"])
    for p in me.polygons:
        for li in p.loop_indices:
            q = me.vertices[me.loops[li].vertex_index].co
            col.data[li].color = (*c, 1)
            sf.data[li].uv = (rough, metal)
            uv.data[li].uv = skin.skin_uv(look[5:], q * 100, p.normal) if look.startswith("skin") else (q.x * 20 + .5, q.y * 20 + .5)
    return o


def loft(rings, cap=True):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    for a, b in zip(vs, vs[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap:
        bm.faces.new(vs[0])
        bm.faces.new(vs[-1])
    return bm


def tube(name, pts, r, m, n=12):
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        q = d.to_track_quat("Z", "Y").to_matrix()
        rr = r[i] if isinstance(r, (list, tuple)) else r
        rings.append([p + q @ Vector((rr * math.cos(2 * math.pi * k / n), rr * math.sin(2 * math.pi * k / n), 0)) for k in range(n)])
    return obj(name, loft(rings), m)


def box(name, c, size, m, bevel=0.2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.transform(Matrix.Translation(c) @ Matrix.Diagonal((*size, 1)))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(size) * bevel, segments=2, affect="EDGES", profile=0.6)
    return obj(name, bm, m)


def ball(name, c, r, m, sz=1.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=r)
    bm.transform(Matrix.Translation(c) @ Matrix.Diagonal((1, 1, sz, 1)))
    return obj(name, bm, m)


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    objs[0].name = objs[0].data.name = name
    return objs[0]


CM = 0.01
WING_Z = 0.0235
DIHEDRAL = math.tan(math.radians(4))


def foil(t, n=10):
    out = []
    for i in range(n + 1):
        x = 0.5 * (1 - math.cos(math.pi * i / n))
        out.append((x, 5 * t * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x**3 - 0.1036 * x**4)))
    return out


def slab(le, te, t, z, y, f0=0.0, f1=1.0, vertical=False, camber=0.03):
    """One closed section of a wing between the chord fractions f0 and f1."""
    c = le - te
    up, lo = [], []
    pts = [(f0 + (f1 - f0) * x) for x, _ in foil(t)]
    for x in pts:
        h = 5 * t * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x**3 - 0.1036 * x**4) + 0.002
        k = camber * 4 * x * (1 - x)
        up.append((x, k + h))
        lo.append((x, k - h * 0.75))
    ring = up + lo[::-1]
    if vertical:
        return [(le - x * c, y + h * c, z) for x, h in ring]
    return [(le - x * c, y, z + h * c) for x, h in ring]


parts, air = {}, []
pieces = {"WingL": [], "WingR": [], "Tail": [], "Fin": [], "Gear": []}   # what breaks off; the origin stays the CG

# ------------------------------------------------------------------ fuselage ---
rows = [  # x, half width, top z, bottom z (cm)
    (7.4, 0.95, 0.95, -0.95), (7.0, 1.15, 1.15, -1.2), (5.0, 1.35, 1.55, -1.6), (3.2, 1.4, 2.25, -1.75), (0.0, 1.4, 2.3, -1.75),
    (-2.8, 1.3, 2.2, -1.6), (-5.0, 1.05, 1.6, -1.15), (-9.0, 0.62, 1.15, -0.35), (-13.6, 0.22, 0.85, 0.25)]


def spline(q, n):
    out = []
    for i in range(len(q) - 1):
        a, b_, c, d = q[max(i - 1, 0)], q[i], q[i + 1], q[min(i + 2, len(q) - 1)]
        for k in range(n):
            t = k / n
            out.append(tuple(.5 * (2 * v1 + (v2 - v0) * t + (2 * v0 - 5 * v1 + 4 * v2 - v3) * t * t + (3 * v1 - v0 - 3 * v2 + v3) * t**3) for v0, v1, v2, v3 in zip(a, b_, c, d)))
    return out + [tuple(q[-1])]


def body(x):
    """half width, top, bottom (cm) of the fuselage at x"""
    for a, b_ in zip(HULL, HULL[1:]):
        if a[0] >= x >= b_[0]:
            t = (a[0] - x) / (a[0] - b_[0])
            return tuple(a[k] + (b_[k] - a[k]) * t for k in (1, 2, 3))
    return HULL[-1][1:]


HULL = [(7.55, 0.70, 0.72, -0.72), (7.50, 0.86, 0.87, -0.87)] + spline(rows, 3)
rings = []
for x, w, t, b in HULL:
    ring = []
    for i in range(32):
        a = 2 * math.pi * i / 32
        c, s = math.cos(a), math.sin(a)
        ring.append((x * CM, w * CM * math.copysign(abs(c) ** 0.55, c), ((t + b) / 2 + (t - b) / 2 * math.copysign(abs(s) ** 0.55, s)) * CM))
    rings.append(ring)
air.append(obj("Fus", loft(rings), "skin:fus", 50))
# clear canopy with a small foam pilot in it; tape along its rim
CX, CZ = 0.041, 0.0170
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=16, radius=1)
bm.transform(Matrix.Translation((CX, 0, CZ)) @ Matrix.Diagonal((.0205, .0104, .0100, 1)))
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < CZ - .0005], context="VERTS")
low = lambda x: .24 * max(0.0, x - CX + .006)      # noqa: E731   the nose falls away in front
for v in bm.verts:
    v.co.z -= low(v.co.x)
air.append(obj("Canopy", bm, "M_MpCanopy", 60))
rim = [(CX + .0207 * math.cos(a), .0106 * math.sin(a), 0) for a in (2 * math.pi * k / 36 for k in range(37))]
air.append(tube("Rim", [(x, y, CZ + .0002 - low(x)) for x, y, _ in rim], 0.00055, "Red", 6))


def blob(name, c, size, m, tilt=0.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=18, v_segments=12, radius=1)
    bm.transform(Matrix.Translation(c) @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Diagonal((*size, 1)))
    return obj(name, bm, m, 80)


# the pilot, carved from foam and painted: shoulders, scarf, face with nose and chin, leather cap with ear flaps, goggles
PX_, PZ_ = 0.0380, 0.0222
air.append(blob("Shoulders", (PX_ - .001, 0, PZ_ - .0062), (.0030, .0064, .0032), "Jacket"))
air.append(tube("Scarf", [(PX_ + .0024 * math.cos(a), .0024 * math.sin(a), PZ_ - .0031 + .0003 * math.sin(2 * a)) for a in (2 * math.pi * k / 16 for k in range(17))], .0009, "Scarf", 8))
air.append(tube("ScarfEnd", [(PX_ - .002, .0012, PZ_ - .0031), (PX_ - .0050, .0022, PZ_ - .0028), (PX_ - .0082, .0020, PZ_ - .0036)], [.0009, .0012, .0008], "Scarf", 8))
air.append(blob("Face", (PX_ + .0003, 0, PZ_), (.0026, .0023, .0031), "Skin"))
air.append(blob("Chin", (PX_ + .0015, 0, PZ_ - .0021), (.0012, .0012, .0009), "Skin"))
air.append(blob("Nose", (PX_ + .0030, 0, PZ_ - .0003), (.0008, .0006, .0009), "Skin", .3))
air.append(blob("Cap", (PX_ - .0004, 0, PZ_ + .0008), (.0029, .0026, .0028), "Cap"))
for s in (1, -1):
    air.append(blob("Flap", (PX_ - .0002, s * .0022, PZ_ - .0011), (.0011, .0005, .0017), "Cap"))
    air.append(tube("Goggle", [(PX_ + .0024, s * .0011, PZ_ + .0008), (PX_ + .0032, s * .0012, PZ_ + .0008)], [.0010, .0009], "Dark", 12))
    air.append(tube("GoggleLens", [(PX_ + .00315, s * .0012, PZ_ + .0008), (PX_ + .0033, s * .0012, PZ_ + .0008)], .0007, "Lens", 12))
air.append(tube("Strap2", [(PX_ - .0004 + .0030 * math.cos(a), .0027 * math.sin(a), PZ_ + .0009) for a in (2 * math.pi * k / 20 for k in range(21))], .00035, "Dark", 6))
# motor: mount with screws, turning bell with slots, copper inside, collar and the rubber ring that holds the propeller
air.append(tube("Mount", [(0.0750, 0, 0), (0.0762, 0, 0)], 0.0074, "Steel", 24))
air.append(tube("Stator", [(0.0762, 0, 0), (0.0796, 0, 0)], 0.0058, "Copper", 18))
air.append(tube("Bell", [(0.0782, 0, 0), (0.0785, 0, 0), (0.0832, 0, 0), (0.0838, 0, 0), (0.0842, 0, 0)], [.0064, .0070, .0070, .0062, .0028], "Bell", 28))
air.append(tube("BellRing", [(0.0800, 0, 0), (0.0803, 0, 0), (0.0815, 0, 0), (0.0818, 0, 0)], [.0070, .00718, .00718, .0070], "Steel", 28))
for k in range(4):
    a = math.radians(45 + 90 * k)
    air.append(tube("Screw", [(0.0760, .0062 * math.cos(a), .0062 * math.sin(a)), (0.0768, .0062 * math.cos(a), .0062 * math.sin(a))], 0.0008, "Dark", 6))
air.append(tube("Shaft", [(0.083, 0, 0), (0.0905, 0, 0)], 0.0009, "Steel", 8))
# three wires into the nose, in heat shrink
for k, m in enumerate(("WireR", "WireY", "Dark")):
    y = (k - 1) * 0.0020
    air.append(tube("Wire", [(0.0772, y, 0.0052), (0.0760, y, 0.0086), (0.0735, y * 1.1, 0.0106), (0.0700, y * 1.1, 0.0124), (0.0668, y, 0.0128), (0.0645, y, .0112)], 0.00062, m, 8))
    air.append(tube("Sleeve", [(0.0745, y * 1.1, 0.0099), (0.0712, y * 1.1, 0.0119)], 0.00088, "Shrink", 8))
# battery hatch with its strap, screw and cooling slots
wh, _, zb = body(4.5)
air.append(box("Hatch", (0.045, 0, zb * CM - 0.0002), (0.034, 0.0165, 0.0010), "Dark"))
for k in range(4):
    air.append(box("Slot", (0.036 + .0055 * k, 0, zb * CM - 0.0008), (0.0026, 0.0095, 0.0005), "Tire"))
strap = []
for k in range(25):
    a = 2 * math.pi * k / 24
    w, t, b = body(5.3)
    c, s = math.cos(a), math.sin(a)
    strap.append((w * math.copysign(abs(c) ** .55, c), (t + b) / 2 + (t - b) / 2 * math.copysign(abs(s) ** .55, s)))
air.append(obj("Strap", loft([[(.0530 + dx, y * CM * k, z * CM * k) for y, z in strap[:-1]] for dx, k in ((-.0036, 1.0), (-.0036, 1.05), (.0036, 1.05), (.0036, 1.0))], False), "Dark", 40))
# buckle: a bent wire frame the strap runs through and back, its end sewn with light thread
by = body(5.3)[0] * CM * 1.05
air.append(tube("Buckle", [(.0530 + dx, by + .0008, .0035 + dz) for dx, dz in ((-.0046, -.0018), (-.0046, .0018), (.0046, .0018), (.0046, -.0018), (-.0046, -.0018), (-.0046, 0))], .00055, "Steel", 8))
air.append(tube("BuckleBar", [(.0484, by + .0010, .0035), (.0576, by + .0010, .0035)], .0005, "Steel", 8))
air.append(box("StrapEnd", (.0530, by + .0004, -.0035), (.0070, .0009, .0125), "Dark"))
for k in range(7):
    for x_, z_, w_, h_ in ((-.0026 + .00087 * k, -.0015, .0006, .00025), (-.0026 + .00087 * k, -.0085, .0006, .00025), (-.0028, -.0020 - .0009 * k, .00025, .0006), (.0028, -.0020 - .0009 * k, .00025, .0006)):
        air.append(box("Stitch", (.0530 + x_, by + .00088, z_), (w_, .0002, h_), "White"))
# aerial: tube with the bare end of the wire
air.append(tube("Antenna", [(-0.050, 0.004, 0.014), (-0.055, 0.0044, 0.0205), (-0.062, 0.005, 0.0258), (-0.070, 0.006, 0.0302), (-0.078, 0.007, 0.034)], 0.0006, "White", 8))
air.append(tube("Antenna", [(-0.078, 0.007, 0.034), (-0.090, 0.008, 0.0375)], 0.00025, "Dark", 5))

# ------------------------------------------------------------------ wing ---
# y, leading edge, trailing edge (cm); the ailerons are cut out between 5.5 and 13 cm at 76 % chord
def wing_at(y):
    a = abs(y)
    le, te = 3.0, -2.6
    if a > 13.2:
        u = (a - 13.2) / 1.8
        r = math.sqrt(max(1 - u * u, 0.0))
        le, te = 0.2 + 2.8 * (0.14 + 0.86 * r), 0.2 - 2.8 * (0.14 + 0.86 * r)
    return le * CM, te * CM


HINGE = 0.76


def wing_section(y, f0=0.0, f1=1.0):
    le, te = wing_at(y)
    return slab(le, te, 0.10 if abs(y) < 13.2 else 0.10 * (1 - 0.35 * (abs(y) - 13.2) / 1.8), WING_Z + abs(y) * CM * DIHEDRAL, y * CM, f0, f1)


for sgn in (1, -1):
    wing = pieces["WingL" if sgn > 0 else "WingR"]
    for ys, f1 in (((0, 2.5, 5.45), 1.0), ((5.45, 8, 10.5, 13.05), HINGE - 0.012), ((13.05, 13.3, 13.6, 13.9, 14.15, 14.4, 14.6, 14.76, 14.88, 14.96, 15.0), 1.0)):
        (air if ys[0] == 0 else wing).append(obj("Wing", loft([wing_section(sgn * y, 0.0, f1) for y in ys]), "skin:wing", 50))
    # aileron, hinged on the top skin
    y0, y1 = 5.6, 12.9
    a = obj("AileronL" if sgn > 0 else "AileronR", loft([wing_section(sgn * y, HINGE + 0.012, 1.0) for y in (y0, (y0 + y1) / 2, y1)]), "skin:wing", 50)
    ym = (y0 + y1) / 2
    le, te = wing_at(ym)
    hx = le - HINGE * (le - te)
    parts[a.name] = {"hinge": [hx, sgn * ym * CM, WING_Z + ym * CM * DIHEDRAL + 0.0028]}
    # servo with its arm, screws and lead, z-bent pushrod to the horn of the aileron, all under the wing
    zs_ = WING_Z + 0.078 * DIHEDRAL
    wing.append(box("Servo", (0.006, sgn * 0.078, zs_ - 0.0022), (0.0115, 0.0056, 0.0040), "Servo", .10))
    wing.append(box("ServoEar", (0.006, sgn * 0.078, zs_ - 0.0012), (0.0160, 0.0056, 0.0008), "Servo", .10))
    for dx in (-.0068, .0068):
        wing.append(tube("Screw", [(0.006 + dx, sgn * 0.078, zs_ - .0014), (0.006 + dx, sgn * 0.078, zs_ - .0021)], 0.0007, "Steel", 6))
    wing.append(tube("Arm", [(0.003, sgn * 0.0745, zs_ - 0.0035), (0.003, sgn * 0.0745, zs_ - 0.0088)], [.0012, .0007], "White", 8))
    wing.append(tube("Lead", [(0.0115, sgn * 0.078, zs_ - .0020), (0.0135, sgn * 0.070, WING_Z + .070 * DIHEDRAL - .0002), (0.014, sgn * 0.040, WING_Z + .040 * DIHEDRAL - .0004), (0.012, sgn * 0.0140, WING_Z - .0008)], 0.0006, "Dark", 6))
    wing.append(tube("Rod", [(0.003, sgn * 0.0752, zs_ - .0080), (0.003, sgn * 0.0735, zs_ - .0080), (0.0022, sgn * 0.0733, zs_ - .0080), (hx - 0.0035, sgn * 0.0733, zs_ - .0060), (hx - 0.0040, sgn * 0.0733, zs_ - .0060), (hx - 0.0040, sgn * 0.0752, zs_ - .0060)], 0.00035, "Steel", 6))
    AIL = AIL if sgn < 0 else []
    AIL.append(join([a, obj("Horn", loft([[(hx + p[0], sgn * 0.0745 + dy, zs_ + p[1]) for p in ((-.0050, -.0066), (-.0030, -.0066), (-.0010, .0008), (-.0080, .0008))] for dy in (-.0004, .0004)]), "White")], a.name))


def on_wing(x, y, up=0.0):
    """highest point there: the wing, or the fuselage beside it"""
    le, te = wing_at(y * 100)
    f = (le - x) / (le - te)
    if not 0 <= f <= 1:
        return None
    h = 0.5 * (0.2969 * math.sqrt(f) - 0.126 * f - 0.3516 * f * f + 0.2843 * f**3 - 0.1036 * f**4) + 0.002 + 0.12 * f * (1 - f)
    return WING_Z + abs(y) * DIHEDRAL + h * (le - te) + up


# rubber bands from peg to peg, crossed and straight, lying on the wing
PEG = ((0.0355, 0.0125), (-0.0315, 0.0120))
for y0, y1, lift in ((.0158, -.0158, .0004), (-.0158, .0158, .0011), (.0172, .0150, .0004), (-.0172, -.0150, .0004), (.0150, -.0172, .0004)):
    # a stretched band: straight from the peg to the front edge, then pressed into the foam, round the peg at both ends
    pts = [(PEG[0][0] - .0012, y0, PEG[0][1] - .0014), (PEG[0][0] + .0006, y0, PEG[0][1] - .0019), (PEG[0][0] + .0019, y0, PEG[0][1] - .0002), (PEG[0][0] + .0014, y0, PEG[0][1] + .0016)]
    for k in range(29):
        x = .0299 - .0560 * (.5 - .5 * math.cos(math.pi * k / 28))
        y = y0 + (y1 - y0) * (PEG[0][0] - x) / (PEG[0][0] - PEG[1][0])
        z = on_wing(x, y, lift * .8)
        if z:
            pts.append((x, y, z))
    pts += [(PEG[1][0] - .0014, y1, PEG[1][1] + .0016), (PEG[1][0] - .0019, y1, PEG[1][1] - .0002), (PEG[1][0] - .0006, y1, PEG[1][1] - .0019), (PEG[1][0] + .0012, y1, PEG[1][1] - .0014)]
    air.append(tube("Band", pts, 0.00062, "Band", 8))
for x, z in PEG:
    air.append(tube("Peg", [(x, -0.0195, z), (x, -0.0190, z), (x, 0.0190, z), (x, 0.0195, z)], [.0009, .0013, .0013, .0009], "Wood", 12))

# ------------------------------------------------------------------ tail ---
TZ = 0.0085


def tail(y, f0, f1):
    a = abs(y) / 5.2
    r = math.sqrt(max(1 - a**6, 0.01))
    le, te = (-10.6 - 0.8 * a) * CM, (-14.6 + 0.25 * (1 - r)) * CM
    le = te + (le - te) * (0.22 + 0.78 * r)
    return slab(le, te, 0.045, TZ, y * CM, f0, f1, camber=0.0)


ys = (-5.2, -5.17, -5.1, -5.0, -4.85, -4.65, -4.4, -4, -2, 0, 2, 4, 4.4, 4.65, 4.85, 5.0, 5.1, 5.17, 5.2)
pieces["Tail"].append(obj("Stab", loft([tail(y, 0.0, 0.62) for y in ys]), "skin:stab", 50))
el = obj("Elevator", loft([tail(y, 0.645, 1.0) for y in ys]), "skin:stab", 50)
parts["Elevator"] = {"hinge": [-0.106 - 0.63 * 0.040, 0, TZ]}


def fin(z, f0, f1):
    a = z / 5.0
    le, te = (-10.4 - 2.2 * a) * CM, (-14.9 + 0.5 * max(a - 0.8, 0) * 5) * CM
    return slab(le, te, 0.045, TZ + z * CM, 0, f0, f1, vertical=True, camber=0.0)


zs = (0.1, 1.5, 3, 4.2, 4.8, 5.0)
pieces["Fin"].append(obj("Fin", loft([fin(z, 0.0, 0.62) for z in zs]), "skin:fin", 50))
ru = obj("Rudder", loft([fin(z, 0.645, 1.0) for z in zs]), "skin:fin", 50)
parts["Rudder"] = {"hinge": [-0.104 - 0.63 * 0.045, 0, TZ]}
# elevator and rudder: servos behind the wing, rods in guide tubes along the fuselage, horns
for s in (1, -1):
    z1 = TZ + (0.0065 if s > 0 else -0.0060)
    w0 = body(-3.6)[0] * CM
    air.append(box("TailServo", (-0.036, s * (w0 + .0004), 0.0075), (0.0110, 0.0030, 0.0052), "Servo", .12))
    air.append(tube("TailArm", [(-0.0385, s * (w0 + .0020), 0.0075), (-0.0385, s * (w0 + .0026), 0.0125)], [.0011, .0007], "White", 8))
    a = [(-0.0385, s * (w0 + .0030), 0.0120), (-0.060, s * .0118, .0110), (-0.085, s * .0086, .0100), (-0.110, s * .0058, TZ + (.0030 if s > 0 else -.0022))]
    air.append(tube("Guide", a[1:], 0.0008, "White", 8))
    pieces["Tail"].append(tube("TailRod", [a[0], a[1], a[2], a[3], (-0.1325, s * .0042, z1)], 0.00035, "Steel", 6))
    k = Vector((-0.1325, s * .0042, z1))
    horn = [(k.x + .0008, z1 + s * .0010), (k.x - .0010, z1 + s * .0010), (k.x - .0045, TZ), (k.x + .0015, TZ)]
    if s > 0:
        el = join([el, obj("Horn", loft([[(p[0], .0042 + dy, p[1]) for p in horn] for dy in (-.0004, .0004)]), "White")], "Elevator")

# ------------------------------------------------------------------ gear ---
R = 0.0115
for s in (1, -1):
    pieces["Gear"].append(tube("Leg", [(0.030, s * 0.006, -0.0165), (0.031, s * 0.014, -0.020), (0.034, s * 0.041, -0.052 + R), (0.034, s * 0.050, -0.052 + R)], 0.0009, "Steel", 8))
    c = (0.034, s * 0.0455, -0.052 + R)
    ring = lambda a_, f, n_=32: [(c[0] + R * f * math.cos(2 * math.pi * i / n_), c[1] + a_ * 0.0065, c[2] + R * f * math.sin(2 * math.pi * i / n_)) for i in range(n_)]      # noqa: E731
    prof = [(-0.40, 0.56), (-0.50, 0.62), (-0.52, 0.78), (-0.42, 0.92), (-0.30, 0.975), (-.27, .955), (-.22, .955), (-.19, 0.992), (0, 1.0), (.19, .992), (.22, .955), (.27, .955), (0.30, 0.975), (0.42, 0.92), (0.52, 0.78), (0.50, 0.62), (0.40, 0.56)]
    pieces["Gear"].append(obj("Tyre", loft([ring(a_, f) for a_, f in prof]), "Tire", 50))
    pieces["Gear"].append(obj("Rim", loft([ring(a_, f) for a_, f in ((-.44, .20), (-.44, .30), (-.34, .34), (-.34, .52), (-.46, .57), (-.46, .60), (.46, .60), (.46, .57), (.34, .52), (.34, .34), (.44, .30), (.44, .20))]), "White", 40))
    for k in range(5):                                                                        # holes of the rim, drawn as dark dots
        a_ = 2 * math.pi * k / 5
        for f in (-.345, .345):
            p = (c[0] + R * .43 * math.cos(a_), c[1] + f * .0065, c[2] + R * .43 * math.sin(a_))
            pieces["Gear"].append(tube("Hole", [p, (p[0], p[1] + math.copysign(.0002, f), p[2])], R * .065, "Dark", 10))
    pieces["Gear"].append(tube("Collet", [(c[0], c[1] + s * .0033, c[2]), (c[0], c[1] + s * .0052, c[2])], 0.0017, "Steel", 10))
for x in (0.0265, 0.0335):
    pieces["Gear"].append(box("Clamp", (x, 0, -0.0178), (0.0030, 0.0150, 0.0010), "Dark"))
air.append(tube("Skid", [(-0.118, 0, 0.004), (-0.128, 0, -0.012), (-0.136, 0, -0.0145)], 0.0008, "Steel", 8))

# ------------------------------------------------------------------ propeller ---
PX = 0.0885
blades = []
for s in (0, 1):
    secs = []
    for k in range(9):
        r = 0.003 + 0.037 * k / 8
        w = 0.0046 * (0.45 + 0.55 * math.sin(math.pi * min(k / 8 * 0.85 + 0.12, 1.0))) * (0.55 if k == 8 else 1)
        tw = math.radians(48 - 34 * k / 8)
        ring = []
        for i in range(12):
            a = 2 * math.pi * i / 12
            u, v = w * math.cos(a), 0.0007 * math.sin(a)
            ring.append((u * math.sin(tw) + v * math.cos(tw), u * math.cos(tw) - v * math.sin(tw), r))
        secs.append(ring)
    b = obj("Blade", loft(secs), "Prop", 60)
    b.data.transform(Matrix.Rotation(math.pi * s, 4, "X"))
    blades.append(b)
turn = lambda prof, n_=24: loft([[(x, r * math.cos(2 * math.pi * i / n_), r * math.sin(2 * math.pi * i / n_)) for i in range(n_)] for x, r in prof])      # noqa: E731
blades.append(obj("Hub", turn([(-0.0022, 0.0030), (-0.0022, 0.0042), (0.0016, 0.0042), (0.0022, 0.0034), (0.0022, .0010)]), "Prop"))
blades.append(obj("Ring", turn([(0.0020, 0.0024), (0.0030, 0.0034), (0.0040, 0.0024), (0.0030, 0.0016)]), "Dark"))
blades.append(obj("Nut", turn([(0.0020, 0.0021), (0.0052, 0.0021), (0.0058, 0.0014), (0.0074, 0.0013), (0.0082, 0.0007)], 6), "Steel", 30))
join(blades, "Propeller").location = (PX, 0, 0)
parts["Propeller"] = {"hinge": [PX, 0, 0], "local": True}
bm = bmesh.new()
bmesh.ops.create_circle(bm, cap_ends=True, segments=40, radius=0.041)
bm.transform(Matrix.Rotation(math.radians(90), 4, "Y"))
disc = obj("PropDisc", bm, "M_MpDisc")
for lp in disc.data.loops:
    q = disc.data.vertices[lp.vertex_index].co
    disc.data.uv_layers["UVMap"].data[lp.index].uv = (.5 + q.y / .082, .5 + q.z / .082)
disc.location = (PX, 0, 0)
parts["PropDisc"] = {"hinge": [PX, 0, 0], "local": True}

join(air, "Body")
parts["Body"] = {"hinge": [0, 0, 0]}
for name, objs in pieces.items():
    join(objs, name)
    parts[name] = {"hinge": [0, 0, 0]}

for name, info in parts.items():
    ob = bpy.data.objects[name]
    if not info.pop("local", False):
        ob.data.transform(Matrix.Translation(-Vector(info["hinge"])))
        ob.location = info["hinge"]
bpy.context.view_layer.update()
co = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == "MESH" and o.name != "PropDisc" for v in o.data.vertices]
print("SIZE cm length %.1f span %.1f height %.1f, lowest %.2f" % (*[100 * (max(v[i] for v in co) - min(v[i] for v in co)) for i in range(3)], 100 * min(v.z for v in co)))
print("TRIS", sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons))



def bake(ob):
    """occlusion into the vertex colours; the other parts stand around it as in flight"""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 64
    sc.render.bake.target = "VERTEX_COLORS"
    sc.world = sc.world or bpy.data.worlds.new("W")
    sc.world.light_settings.distance = 0.02
    me = ob.data
    me.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = me.color_attributes["AO"]
    me.color_attributes.render_color_index = me.color_attributes.find("AO")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type="AO")
    col, a = me.color_attributes["Col"], me.color_attributes["AO"]
    for i in range(len(me.loops)):
        k = min(1.0, .30 + .76 * a.data[i].color[0])
        q = col.data[i].color
        col.data[i].color = (q[0] * k, q[1] * k, q[2] * k, 1)
    me.color_attributes.remove(me.color_attributes["AO"])
    me.color_attributes.active_color = me.color_attributes["Col"]


disc.hide_render = True

# ------------------------------------------------------------------ ground around the model ---
# What lies and grows there at true size, 24 cm squares that UToyRig lays around the plane. Vertex colour, alpha = height / 10 cm.
import random      # noqa: E402

MATS["M_MpLitter"] = MATS["M_MpParts"].copy()
MATS["M_MpLitter"].name = "M_MpLitter"
STRAW, GREEN, DEAD, STONE = (.42, .33, .15), (.13, .19, .045), (.20, .105, .045), (.23, .20, .165)


litters = []


def litter(name, make, seed):
    rnd, faces = random.Random(seed), []
    make(rnd, faces)
    bm = bmesh.new()
    lay = bm.loops.layers.float_color.new("Col")
    for pts, c in faces:
        f = bm.faces.new([bm.verts.new(p) for p in pts])
        f.smooth = True
        for lp in f.loops:
            lp[lay] = (*c, min(1, max(0, lp.vert.co.z / .10)))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(MATS["M_MpLitter"])
    o = bpy.data.objects.new(name, me)
    o.hide_render = True
    bpy.context.collection.objects.link(o)
    litters.append(o)


def shade(rnd, c, k=.35):
    v, w = 1 + rnd.uniform(-k, k), rnd.uniform(-.08, .08)
    return (c[0] * v * (1 + w), c[1] * v, c[2] * v * (1 - w))


def grass(rnd, out):
    for _ in range(5):
        cx, cy = rnd.uniform(-.11, .11), rnd.uniform(-.11, .11)
        for _ in range(rnd.randint(7, 12)):
            a, h, w = rnd.uniform(0, 2 * math.pi), rnd.uniform(.015, .058), rnd.uniform(.0004, .0009)
            x, y, lean = cx + rnd.gauss(0, .009), cy + rnd.gauss(0, .009), rnd.uniform(.1, .9) * h
            u, s_ = (math.cos(a), math.sin(a)), (-math.sin(a) * w, math.cos(a) * w)
            c = shade(rnd, GREEN if rnd.random() < .45 else STRAW)
            q = [(x, y, -.004), (x + u[0] * lean * .3, y + u[1] * lean * .3, h * .62), (x + u[0] * lean, y + u[1] * lean, h * .92)]
            d = tuple(v * .45 for v in c)
            out.append(([(q[0][0] - s_[0], q[0][1] - s_[1], q[0][2]), (q[0][0] + s_[0], q[0][1] + s_[1], q[0][2]), (q[1][0] + s_[0] * .8, q[1][1] + s_[1] * .8, q[1][2]), (q[1][0] - s_[0] * .8, q[1][1] - s_[1] * .8, q[1][2])], tuple((v + e) / 2 for v, e in zip(c, d))))
            out.append(([(q[1][0] - s_[0] * .8, q[1][1] - s_[1] * .8, q[1][2]), (q[1][0] + s_[0] * .8, q[1][1] + s_[1] * .8, q[1][2]), q[2]], c))


def straw(rnd, out):
    for _ in range(20):                                                                         # stalks, one across the other
        a, l_, w = rnd.uniform(0, math.pi), .006 + .034 * rnd.random() ** 2, rnd.uniform(.0003, .0007)
        x, y, z0, z1 = rnd.uniform(-.12, .12), rnd.uniform(-.12, .12), rnd.uniform(.0005, .004), rnd.uniform(.0005, .009)
        u, s_ = (math.cos(a) * l_, math.sin(a) * l_), (-math.sin(a) * w, math.cos(a) * w)
        c = shade(rnd, STRAW)
        A, B, up = (x - u[0], y - u[1], z0), (x + u[0], y + u[1], z1), w * 1.2
        for k in (1, -1):                                                                      # a roof: two sides, never edge-on
            out.append(([(A[0] + k * s_[0], A[1] + k * s_[1], A[2] - up), (B[0] + k * s_[0], B[1] + k * s_[1], B[2] - up), (B[0], B[1], B[2]), (A[0], A[1], A[2])], c))
    for _ in range(3):                                                                          # dead leaves, folded along the middle and curled
        a, l_ = rnd.uniform(0, 2 * math.pi), rnd.uniform(.007, .015)
        x, y, w, z = rnd.uniform(-.11, .11), rnd.uniform(-.11, .11), l_ * rnd.uniform(.32, .5), rnd.uniform(.001, .004)
        m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(rnd.uniform(-.25, .25), 4, "X")
        c = shade(rnd, DEAD if rnd.random() < .7 else STRAW, .3)
        mid = [(t * l_, 0, .25 * l_ * t * t) for t in (-1, -.72, -.3, .2, .65, 1)]
        for k in (1, -1):
            e = [(t * l_, k * w * v, .25 * l_ * t * t + w * .5) for t, v in ((-.72, .55), (-.3, .95), (.2, .92), (.65, .5))]
            out.append(([tuple(m @ Vector(p)) for p in (mid[0], mid[1], e[0])], c))
            for q in range(3):
                out.append(([tuple(m @ Vector(p)) for p in (mid[q + 1], mid[q + 2], e[q + 1], e[q])], c))
            out.append(([tuple(m @ Vector(p)) for p in (mid[4], mid[5], e[3])], c))


def stones(rnd, out):
    for k in range(13):
        r = .0085 * rnd.random() ** 2.2 + .0016
        x, y, c = rnd.uniform(-.115, .115), rnd.uniform(-.115, .115), shade(rnd, STONE, .4)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2 if r > .005 else 1, radius=1)
        q = [rnd.uniform(.7, 1.25) for _ in range(3)]
        n0 = [Vector([rnd.gauss(0, 1) for _ in range(3)]).normalized() for _ in range(5)]
        for v in bm.verts:
            f = min([1.0] + [.80 / max(v.co.dot(n), .01) for n in n0])                           # a few flat sides
            v.co = Vector((v.co.x * q[0], v.co.y * q[1], v.co.z * q[2] * .7)) * r * f + Vector((x, y, r * .22))
        for f in bm.faces:
            if f.calc_center_median().z > -.001:
                out.append(([tuple(v.co) for v in f.verts], tuple(v * (1.0 if f.normal.z > -.2 else .6) for v in c)))
        bm.free()


litter("LitterGrass", grass, 3)
litter("LitterStraw", straw, 5)
litter("LitterStones", stones, 8)
if "--noao" not in argv:
    for name in parts:
        if name != "PropDisc":
            bake(bpy.data.objects[name])
for name, info in parts.items():
    ob = bpy.data.objects[name]
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    loc = ob.location.copy()
    ob.location = (0, 0, 0)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_Model_{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                             apply_unit_scale=True, global_scale=1.0, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR")
    ob.location = loc
    h = info["hinge"]
    info["ue_location_cm"] = [round(h[0] * 100, 3), round(-h[1] * 100, 3), round(h[2] * 100, 3)]
for ob in litters:
    bpy.ops.object.select_all(action="DESELECT")
    ob.hide_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    print("LITTER", ob.name, sum(len(q.vertices) - 2 for q in ob.data.polygons))
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_Model_{ob.name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                             apply_unit_scale=True, global_scale=1.0, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR")
with open(os.path.join(OUT, "parts.json"), "w") as f:
    json.dump(parts, f, indent=2)
print("PARTS", {k: v["ue_location_cm"] for k, v in parts.items()})

if "--preview" in argv:
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    w = bpy.data.worlds.new("Sky")
    w.use_nodes = True
    next(q for q in w.node_tree.nodes if q.type == "BACKGROUND").inputs[0].default_value = (0.42, 0.58, 0.82, 1)
    sc.world = w
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4
    sun.rotation_euler = (0.7, 0.2, -0.4)
    sc.collection.objects.link(sun)
    me = bpy.data.meshes.new("G")
    me.from_pydata([(-3, -3, -0.052), (3, -3, -0.052), (3, 3, -0.052), (-3, 3, -0.052)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("G", me)
    for i in range(-3, 4):
        for j in range(-3, 4):
            for o in litters:
                c = o.copy()
                c.hide_render = False
                c.location = (i * .2, j * .2, -.052)
                c.rotation_euler = (0, 0, random.Random(i * 31 + j * 7).uniform(0, 6))
                sc.collection.objects.link(c)
    gm = bpy.data.materials.new("Grass")
    gm.use_nodes = True
    next(q for q in gm.node_tree.nodes if q.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.09, 0.16, 0.04, 1)
    me.materials.append(gm)
    sc.collection.objects.link(g)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.clip_start = 0.01
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1200, 750
    for v, pos, tgt, lens in (("front", (0.36, -0.27, 0.12), (0, 0, 0), 48), ("chase", (-0.42, 0.05, 0.20), (0.02, 0, 0.0), 45), ("low", (0.28, 0.30, -0.02), (0, 0, 0.005), 48), ("near", (0.16, -0.15, 0.09), (0.03, 0, 0.01), 43), ("tail", (-0.24, -0.13, 0.07), (-0.11, 0, 0.01), 43), ("onboard", (-0.010, 0, 0.053), (0.99, 0, -0.07), 18)):
        cam.location = pos
        cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        disc.hide_render = True
        sc.render.filepath = os.path.join(OUT, f"preview_{v}.png")
        bpy.ops.render.render(write_still=True)
print("MODELPLANE_DONE", OUT)
