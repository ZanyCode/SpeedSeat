"""Builds the 30 cm model plane (foam trainer with rubber-banded wing) and exports one FBX per part that moves or can break off.

Run:  blender -b -P Tools/build_modelplane.py -- [out_dir] [--preview]

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on import). Origin = centre of gravity; the wheels stand
5.2 cm below it (FToyModel::WheelHeight). Colours are plain materials, no textures.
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

COLOURS = {   # name: colour, roughness, metal  (the same table is in build_level.py, import_modelplane)
    "M_MpWhite": ((0.80, 0.80, 0.77), 0.55, 0), "M_MpYellow": ((0.85, 0.50, 0.02), 0.5, 0), "M_MpRed": ((0.62, 0.03, 0.02), 0.45, 0),
    "M_MpDark": ((0.02, 0.02, 0.022), 0.6, 0), "M_MpTire": ((0.03, 0.03, 0.03), 0.9, 0), "M_MpSteel": ((0.55, 0.55, 0.56), 0.3, 1),
    "M_MpProp": ((0.75, 0.20, 0.02), 0.35, 0), "M_MpBand": ((0.33, 0.16, 0.06), 0.7, 0), "M_MpCanopy": ((0.02, 0.05, 0.09), 0.08, 0),
    "M_MpDisc": ((0.75, 0.20, 0.02), 0.5, 0),
}
MATS = {}
for n, (c, r, mt) in COLOURS.items():
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = r
    b.inputs["Metallic"].default_value = mt
    MATS[n] = m
MATS["M_MpDisc"].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.15
MATS["M_MpDisc"].surface_render_method = "BLENDED"


def obj(name, bm, mats, sharp=38):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.smooth = True
        for l in f.loops:
            l[uv].uv = (l.vert.co.x * 5, l.vert.co.y * 5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(MATS[m])
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.set_sharp_from_angle(angle=math.radians(sharp))
    return o


def loft(rings, cap=True, mat_fn=None):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    for k, (a, b) in enumerate(zip(vs, vs[1:])):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            if mat_fn:
                f.material_index = mat_fn(k, f.calc_center_median())
    if cap:
        for r, k in ((vs[0], 0), (vs[-1], len(vs) - 2)):
            f = bm.faces.new(r)
            if mat_fn:
                f.material_index = mat_fn(k, f.calc_center_median())
    return bm


def tube(name, pts, r, m, n=12):
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        q = d.to_track_quat("Z", "Y").to_matrix()
        rr = r[i] if isinstance(r, (list, tuple)) else r
        rings.append([p + q @ Vector((rr * math.cos(2 * math.pi * k / n), rr * math.sin(2 * math.pi * k / n), 0)) for k in range(n)])
    return obj(name, loft(rings), [m])


def box(name, c, size, m, bevel=0.2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.transform(Matrix.Translation(c) @ Matrix.Diagonal((*size, 1)))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(size) * bevel, segments=2, affect="EDGES", profile=0.6)
    return obj(name, bm, [m])


def ball(name, c, r, m, sz=1.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=r)
    bm.transform(Matrix.Translation(c) @ Matrix.Diagonal((1, 1, sz, 1)))
    return obj(name, bm, [m])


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
rings = []
for x, w, t, b in rows:
    ring = []
    for i in range(24):
        a = 2 * math.pi * i / 24
        c, s = math.cos(a), math.sin(a)
        ring.append((x * CM, w * CM * math.copysign(abs(c) ** 0.55, c), ((t + b) / 2 + (t - b) / 2 * math.copysign(abs(s) ** 0.55, s)) * CM))
    rings.append(ring)
fus = obj("Fus", loft(rings, True, lambda k, c: 1 if k < 2 else (2 if abs(c.z - 0.0015) < 0.0028 and c.x < 0.05 else 0)), ["M_MpWhite", "M_MpRed", "M_MpYellow"], 50)
air.append(fus)
# canopy: a tinted bubble in front of the wing, with a pilot's head behind it
air.append(ball("Canopy", (0.041, 0, 0.0165), 0.0125, "M_MpCanopy", 0.75))
air[-1].data.transform(Matrix.Translation((0.041, 0, 0)) @ Matrix.Diagonal((1.7, 0.9, 1, 1)) @ Matrix.Translation((-0.041, 0, 0)))
# motor: bell, shaft, three wires; battery hatch
air.append(tube("Bell", [(0.074, 0, 0), (0.083, 0, 0)], 0.0072, "M_MpSteel", 24))
air.append(tube("Collar", [(0.0715, 0, 0), (0.0745, 0, 0)], 0.0085, "M_MpDark", 24))
air.append(tube("Shaft", [(0.083, 0, 0), (0.0905, 0, 0)], 0.0009, "M_MpSteel", 8))
for k, m in enumerate(("M_MpRed", "M_MpYellow", "M_MpDark")):
    y = (k - 1) * 0.002
    air.append(tube("Wire", [(0.074, y, 0.0075), (0.071, y, 0.0125), (0.064, y, 0.0128)], 0.0006, m, 6))
air.append(box("Hatch", (0.045, 0, -0.0163), (0.034, 0.018, 0.0012), "M_MpDark"))
air.append(tube("Antenna", [(-0.05, 0.004, 0.014), (-0.075, 0.006, 0.030)], 0.0004, "M_MpDark", 6))

# ------------------------------------------------------------------ wing ---
# y, leading edge, trailing edge (cm); the ailerons are cut out between 5.5 and 13 cm at 76 % chord
def wing_at(y):
    a = abs(y)
    le, te = 3.0, -2.6
    if a > 13.2:
        u = (a - 13.2) / 1.8
        r = math.sqrt(max(1 - u * u, 0.0))
        le, te = 0.2 + 2.8 * (0.35 + 0.65 * r), 0.2 - 2.8 * (0.35 + 0.65 * r)
    return le * CM, te * CM


HINGE = 0.76


def wing_section(y, f0=0.0, f1=1.0):
    le, te = wing_at(y)
    return slab(le, te, 0.10 if abs(y) < 13.2 else 0.10 * (1 - 0.35 * (abs(y) - 13.2) / 1.8), WING_Z + abs(y) * CM * DIHEDRAL, y * CM, f0, f1)


for sgn in (1, -1):
    wing = pieces["WingL" if sgn > 0 else "WingR"]
    for ys, f1 in (((0, 2.5, 5.45), 1.0), ((5.45, 8, 10.5, 13.05), HINGE - 0.012), ((13.05, 13.6, 14.2, 14.7, 15.0), 1.0)):
        def paint(k, c, tip=ys[0] > 13):
            return 1 if tip or (abs(c.y) > 0.105 and abs(c.y) < 0.125) else 0
        (air if ys[0] == 0 else wing).append(obj("Wing", loft([wing_section(sgn * y, 0.0, f1) for y in ys], True, paint), ["M_MpYellow", "M_MpRed"], 50))
    # aileron, hinged on the top skin
    y0, y1 = 5.6, 12.9
    a = obj("AileronL" if sgn > 0 else "AileronR", loft([wing_section(sgn * y, HINGE + 0.012, 1.0) for y in (y0, (y0 + y1) / 2, y1)]), ["M_MpRed"], 50)
    ym = (y0 + y1) / 2
    le, te = wing_at(ym)
    hx = le - HINGE * (le - te)
    parts[a.name] = {"hinge": [hx, sgn * ym * CM, WING_Z + ym * CM * DIHEDRAL + 0.0028]}
    # servo, horn and pushrod under the wing
    wing.append(box("Servo", (0.006, sgn * 0.078, WING_Z + 0.078 * DIHEDRAL - 0.003), (0.010, 0.006, 0.004), "M_MpDark"))
    wing.append(tube("Rod", [(0.004, sgn * 0.078, WING_Z - 0.0012), (hx + 0.001, sgn * 0.078, WING_Z + 0.0005)], 0.0004, "M_MpSteel", 6))
    # rubber bands over the wing, from peg to peg
    air.append(tube("Band", [(0.034, sgn * 0.0145, 0.014), (0.030, sgn * 0.012, WING_Z + 0.0035), (0.018, sgn * 0.004, WING_Z + 0.0078), (0.0, -sgn * 0.004, WING_Z + 0.0062),
                             (-0.024, -sgn * 0.012, WING_Z + 0.0018), (-0.030, -sgn * 0.0145, 0.013)], 0.0007, "M_MpBand", 8))
for x, z in ((0.034, 0.0135), (-0.030, 0.0125)):
    air.append(tube("Peg", [(x, -0.017, z), (x, 0.017, z)], 0.0011, "M_MpBand", 10))

# name on the wing
cu = bpy.data.curves.new("Name", "FONT")
cu.body = "SPEEDSEAT"
cu.size = 0.017
cu.align_x = "CENTER"
cu.extrude = 0.0003
txt = bpy.data.objects.new("Name", cu)
bpy.context.collection.objects.link(txt)
bpy.ops.object.select_all(action="DESELECT")
txt.select_set(True)
bpy.context.view_layer.objects.active = txt
bpy.ops.object.convert(target="MESH")
txt = bpy.context.view_layer.objects.active
txt.data.materials.clear()
txt.data.materials.append(MATS["M_MpDark"])
side = txt.data.copy()
# read from behind: letters run from left to right wing, feet towards the tail
txt.data.transform(Matrix.Rotation(math.radians(-90), 4, "Z"))
for v in txt.data.vertices:
    v.co.x -= 0.0035
    x, y = v.co.x, v.co.y
    le, te = 0.03, -0.026
    f = min(max((le - x) / (le - te), 0.0), 1.0)
    h = 0.5 * (0.2969 * math.sqrt(f) - 0.126 * f - 0.3516 * f * f + 0.2843 * f**3 - 0.1036 * f**4) + 0.002 + 0.12 * f * (1 - f)
    v.co.z += WING_Z + abs(y) * DIHEDRAL + h * (le - te) + 0.0002
print("NAME half width cm %.2f" % (100 * max(abs(v.co.y) for v in txt.data.vertices)))
if txt.data.uv_layers.active is None:
    txt.data.uv_layers.new(name="UVMap")
air.append(txt)

# ------------------------------------------------------------------ tail ---
TZ = 0.0085


def tail(y, f0, f1):
    a = abs(y) / 5.2
    r = math.sqrt(max(1 - a**4, 0.02))
    le, te = (-10.6 - 0.8 * a) * CM, (-14.6 + 0.25 * (1 - r)) * CM
    le = te + (le - te) * (0.4 + 0.6 * r)
    return slab(le, te, 0.045, TZ, y * CM, f0, f1, camber=0.0)


ys = (-5.2, -4.8, -4, -2, 0, 2, 4, 4.8, 5.2)
pieces["Tail"].append(obj("Stab", loft([tail(y, 0.0, 0.62) for y in ys], True, lambda k, c: 1 if abs(c.y) > 0.04 else 0), ["M_MpYellow", "M_MpRed"], 50))
el = obj("Elevator", loft([tail(y, 0.645, 1.0) for y in ys]), ["M_MpRed"], 50)
parts["Elevator"] = {"hinge": [-0.106 - 0.63 * 0.040, 0, TZ]}


def fin(z, f0, f1):
    a = z / 5.0
    le, te = (-10.4 - 2.2 * a) * CM, (-14.9 + 0.5 * max(a - 0.8, 0) * 5) * CM
    return slab(le, te, 0.045, TZ + z * CM, 0, f0, f1, vertical=True, camber=0.0)


zs = (0.1, 1.5, 3, 4.2, 4.8, 5.0)
pieces["Fin"].append(obj("Fin", loft([fin(z, 0.0, 0.62) for z in zs], True, lambda k, c: 1 if c.z > TZ + 0.03 else 0), ["M_MpYellow", "M_MpRed"], 50))
ru = obj("Rudder", loft([fin(z, 0.645, 1.0) for z in zs]), ["M_MpRed"], 50)
parts["Rudder"] = {"hinge": [-0.104 - 0.63 * 0.045, 0, TZ]}
for s in (1, -1):
    pieces["Tail"].append(tube("TailRod", [(-0.035, s * 0.0135, 0.004), (-0.129, s * 0.004, TZ + (0.004 if s > 0 else -0.004))], 0.0004, "M_MpSteel", 6))

# ------------------------------------------------------------------ gear ---
R = 0.0115
for s in (1, -1):
    pieces["Gear"].append(tube("Leg", [(0.030, s * 0.006, -0.0165), (0.031, s * 0.014, -0.020), (0.034, s * 0.041, -0.052 + R), (0.034, s * 0.050, -0.052 + R)], 0.0009, "M_MpSteel", 8))
    prof = [(-0.5, 0.45), (-0.5, 0.8), (-0.35, 0.95), (0, 1.0), (0.35, 0.95), (0.5, 0.8), (0.5, 0.45)]
    c = (0.034, s * 0.0455, -0.052 + R)
    pieces["Gear"].append(obj("Tyre", loft([[(c[0] + R * f * math.cos(2 * math.pi * i / 28), c[1] + a * 0.006, c[2] + R * f * math.sin(2 * math.pi * i / 28)) for i in range(28)] for a, f in prof]), ["M_MpTire"]))
    pieces["Gear"].append(tube("Hub", [(c[0], c[1] - 0.0033, c[2]), (c[0], c[1] + 0.0033, c[2])], R * 0.48, "M_MpWhite", 20))
air.append(tube("Skid", [(-0.118, 0, 0.004), (-0.128, 0, -0.012), (-0.136, 0, -0.0145)], 0.0008, "M_MpSteel", 8))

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
    b = obj("Blade", loft(secs), ["M_MpProp"], 60)
    b.data.transform(Matrix.Rotation(math.pi * s, 4, "X"))
    blades.append(b)
prof = [(-0.002, 0.0050), (0.002, 0.0052), (0.006, 0.0042), (0.009, 0.0024), (0.0104, 0.0004)]
blades.append(obj("Spinner", loft([[(x, r * math.cos(2 * math.pi * i / 24), r * math.sin(2 * math.pi * i / 24)) for i in range(24)] for x, r in prof]), ["M_MpRed"]))
join(blades, "Propeller").location = (PX, 0, 0)
parts["Propeller"] = {"hinge": [PX, 0, 0], "local": True}
bm = bmesh.new()
bmesh.ops.create_circle(bm, cap_ends=True, segments=40, radius=0.040)
bm.transform(Matrix.Rotation(math.radians(90), 4, "Y"))
disc = obj("PropDisc", bm, ["M_MpDisc"])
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

for name, info in parts.items():
    ob = bpy.data.objects[name]
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    loc = ob.location.copy()
    ob.location = (0, 0, 0)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_Model_{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                             apply_unit_scale=True, global_scale=1.0, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
    ob.location = loc
    h = info["hinge"]
    info["ue_location_cm"] = [round(h[0] * 100, 3), round(-h[1] * 100, 3), round(h[2] * 100, 3)]
with open(os.path.join(OUT, "parts.json"), "w") as f:
    json.dump(parts, f, indent=2)
print("PARTS", {k: v["ue_location_cm"] for k, v in parts.items()})

if "--preview" in argv:
    sc = bpy.context.scene
    ids = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in ids else "BLENDER_EEVEE_NEXT"
    w = bpy.data.worlds.new("Sky")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.58, 0.82, 1)
    sc.world = w
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4
    sun.rotation_euler = (0.7, 0.2, -0.4)
    sc.collection.objects.link(sun)
    me = bpy.data.meshes.new("G")
    me.from_pydata([(-3, -3, -0.052), (3, -3, -0.052), (3, 3, -0.052), (-3, 3, -0.052)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("G", me)
    gm = bpy.data.materials.new("Grass")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.09, 0.16, 0.04, 1)
    me.materials.append(gm)
    sc.collection.objects.link(g)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.clip_start = 0.005
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 1200, 750
    for v, pos, tgt, lens in (("front", (0.36, -0.27, 0.12), (0, 0, 0), 48), ("chase", (-0.42, 0.05, 0.20), (0.02, 0, 0.0), 45), ("low", (0.28, 0.30, -0.02), (0, 0, 0.005), 48)):
        cam.location = pos
        cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        disc.hide_render = True
        sc.render.filepath = os.path.join(OUT, f"preview_{v}.png")
        bpy.ops.render.render(write_still=True)
print("MODELPLANE_DONE", OUT)
