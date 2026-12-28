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
    "Copper": ((0.30, 0.105, 0.035), 0.6, 0), "Prop": ((0.72, 0.17, 0.015), 0.30, 0), "Band": ((0.40, 0.235, 0.105), 0.36, 0), "Wood": ((0.46, 0.27, 0.12), 0.7, 0),
    "Red": ((0.45, 0.012, 0.007), 0.35, 0), "WireR": ((0.50, 0.02, 0.012), 0.45, 0), "WireY": ((0.65, 0.38, 0.02), 0.45, 0), "White": ((0.62, 0.61, 0.57), 0.55, 0),
    "Servo": ((0.030, 0.115, 0.330), 0.38, 0), "Shrink": ((0.10, 0.012, 0.012), 0.35, 0), "Skin": ((0.50, 0.27, 0.16), 0.6, 0), "Cap": ((0.16, 0.070, 0.030), 0.6, 0), "Piping": ((0.060, 0.026, 0.012), 0.55, 0), "Webbing": ((0.30, 0.27, 0.19), 0.8, 0), "Fleece": ((0.42, 0.36, 0.26), 0.95, 0), "Brass": ((0.55, 0.36, 0.12), 0.32, 1), "Scarf": ((0.60, 0.58, 0.52), 0.8, 0), "Jacket": ((0.20, 0.125, 0.06), 0.75, 0), "Lens": ((0.10, 0.16, 0.18), 0.08, 0),
}
NORMALS = {}
MATS = {}
for n in ("M_MpSkin", "M_MpParts", "M_MpBlade", "M_MpCanopy", "M_MpDisc", "M_MpBand"):
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    nt = m.node_tree
    b = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    if n in ("M_MpSkin", "M_MpBand"):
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
        nm.inputs[0].default_value = 1
        nt.links.new(t2.outputs[0], nm.inputs[1])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    elif n == "M_MpBlade":
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(OUT, "T_Mp_Blade.png"))
        t.image.alpha_mode = "CHANNEL_PACKED"
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = .32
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


def repaint(o, patch, fn):
    """takes a part to a free corner of the skin picture; fn(point, polygon centre) -> u, v in 0..1"""
    me = o.data
    me.materials.clear()
    me.materials.append(MATS["M_MpSkin"])
    for p in me.polygons:
        for li in p.loop_indices:
            me.uv_layers["UVMap"].data[li].uv = skin.patch_uv(patch, *fn(me.vertices[me.loops[li].vertex_index].co, p.center))
            me.color_attributes["Col"].data[li].color = (1, 1, 1, 1)
    return o


def ribbon(name, pts, w, th, m, sideways=(0, 1, 0)):
    """flat band with rounded edges along a line; its width lies across the line, towards sideways"""
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        s = Vector(sideways)
        s = (s - d * s.dot(d)).normalized()
        n = s.cross(d)
        rings.append([p + s * a * w / 2 + n * b_ * th / 2 for a, b_ in ((-1, -.45), (-.90, -1), (.90, -1), (1, -.45), (1, .45), (.90, 1), (-.90, 1), (-1, .45))])
    return obj(name, loft(rings), m, 50)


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
# open cockpit: cut out of the foam, painted dark inside, a padded rim around it, a bent windscreen in a wire frame
CX, CA, CB = 0.0408, 0.0076, 0.0092
fus = air[-1]
cut = obj("Cut", loft([[(CX + CA * math.cos(a), CB * math.sin(a), z) for a in (2 * math.pi * k / 36 for k in range(36))] for z in (.0085, .040)]), "Dark")
bpy.context.view_layer.objects.active = fus
md = fus.modifiers.new("cut", "BOOLEAN")
md.object, md.operation, md.solver = cut, "DIFFERENCE", "EXACT"
md.material_mode = "TRANSFER"
bpy.ops.object.select_all(action="DESELECT")
fus.select_set(True)
bpy.ops.object.modifier_apply(modifier="cut")
bpy.data.objects.remove(cut, do_unlink=True)
deck = lambda x, y=0.0: (lambda b_: (b_[1] + b_[2]) / 2 + (b_[1] - b_[2]) / 2 * max(0.0, 1 - min(1, abs(y) / (b_[0] * CM)) ** (2 / .55)) ** (.55 / 2))(body(x * 100)) * CM      # noqa: E731, top of the hull
rim = [(CX + (CA + .0002) * math.cos(a), (CB + .0002) * math.sin(a)) for a in (2 * math.pi * k / 48 for k in range(49))]
air.append(tube("Rim", [(x, y, deck(x, y) + .0001) for x, y in rim], 0.00085, "Jacket", 8))
air.append(tube("Panel", [(CX + CA - .0010, -.0062, .0142), (CX + CA - .0010, .0062, .0142)], .0011, "Dark", 8))
arc = [math.radians(-72 + 144 * k / 16) for k in range(17)]
foot_ = [(CX + (CA + .0010) * math.cos(a), (CB - .0004) * math.sin(a)) for a in arc]
low_, top_ = [Vector((x, y, deck(x, y) - .0002)) for x, y in foot_], []
for (x, y), a in zip(foot_, arc):
    q_ = .0082 * math.cos(a * .95) ** .5
    top_.append(Vector((x - q_ * .55, y * .93, deck(x, y) + q_ + .0006)))
bm = bmesh.new()
v_ = [[bm.verts.new(a_.lerp(b_, t_)) for a_, b_ in zip(low_, top_)] for t_ in (0, .5, 1)]
for A_, B_ in zip(v_, v_[1:]):
    for k in range(16):
        bm.faces.new((A_[k], A_[k + 1], B_[k + 1], B_[k]))
air.append(obj("Screen", bm, "M_MpCanopy", 60))
air.append(tube("ScreenEdge", top_, .00030, "Steel", 6))
air.append(tube("ScreenFoot", low_, .00038, "Dark", 6))


def blob(name, c, size, m, tilt=0.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=18, v_segments=12, radius=1)
    bm.transform(Matrix.Translation(c) @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Diagonal((*size, 1)))
    return obj(name, bm, m, 80)


# the pilot, carved and painted: shoulders, scarf, face, sewn leather cap with a rolled edge and ear flaps, goggles on a wide rubber strap
PX_, PZ_ = 0.0392, 0.0266
bust = len(air)
air.append(blob("Shoulders", (PX_ - .0012, 0, PZ_ - .0066), (.0034, .0070, .0034), "Jacket"))
air.append(blob("Chest", (PX_ - .0010, 0, PZ_ - .0098), (.0036, .0062, .0050), "Jacket"))
for s in (1, -1):
    air.append(tube("Arm", [(PX_ - .0012, s * .0058, PZ_ - .0066), (PX_ - .0004, s * .0068, PZ_ - .0088), (PX_ + .0010, s * .0062, PZ_ - .0112)], [.0021, .0019, .0016], "Jacket", 10))
air.append(tube("Collar", [(PX_ - .0006 + .0031 * math.cos(a), .0033 * math.sin(a), PZ_ - .0040 + .0004 * math.cos(a)) for a in (2 * math.pi * k / 40 for k in range(41))], .0011, "Fleece", 14))
air.append(tube("Scarf", [(PX_ + .0024 * math.cos(a), .0024 * math.sin(a), PZ_ - .0031 + .0003 * math.sin(2 * a)) for a in (2 * math.pi * k / 32 for k in range(33))], .0009, "Scarf", 12))
air.append(ribbon("ScarfEnd", [(PX_ - .0022 - .0044 * q, .0010 + .0016 * q + .0003 * math.sin(q * 7), PZ_ - .0027 - .0016 * q + .0005 * math.sin(q * 8)) for q in (k / 12 for k in range(13))], .0016, .0004, "Scarf"))
air.append(blob("Face", (PX_ + .0003, 0, PZ_), (.0026, .0023, .0031), "Skin"))
air.append(blob("Chin", (PX_ + .0015, 0, PZ_ - .0021), (.0012, .0012, .0009), "Skin"))
air.append(blob("Nose", (PX_ + .0030, 0, PZ_ - .0003), (.0008, .0006, .0009), "Skin", .3))


def cap_uv(q, mid):
    """once around with the back in the middle of the picture; the pieces beside the cut in front stay together"""
    f = lambda v: math.atan2(v.y, -(v.x - CAP[0])) / (2 * math.pi) + .5      # noqa: E731
    u, m_ = f(q), f(mid)
    u += round(m_ - u)
    return min(max(u, 0), 1), min(max(.5 - math.asin(max(-1, min(1, (q.z - CAP[2]) / .0030))) / math.pi, 0), 1)


CAP = (PX_ - .0005, 0, PZ_ + .0007)
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=1)
for v in bm.verts:                                                       # egg shaped, fuller at the back, a groove where the sheets are sewn together
    x_, y_, z_ = v.co
    k = 1 + .05 * max(0, -x_) * (1 - abs(z_))
    for c in (0, math.radians(94), -math.radians(94)):
        if x_ < .6:
            k -= .022 * math.exp(-((math.atan2(y_, -x_) - c) / .07) ** 2) * (1 - z_ * z_)
    v.co = Vector((CAP[0] + x_ * k * .00305, y_ * k * .00272, CAP[2] + z_ * .0030))
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < PZ_ - .0014 + .6 * max(0, v.co.x - PX_)], context="VERTS")
air.append(repaint(obj("Cap", bm, "Cap", 80), "cap", cap_uv))
rim_ = []
for k in range(33):                                                      # rolled edge: low in the neck, above the brow in front
    a = 2 * math.pi * k / 32
    x_ = PX_ - .0004 + .0029 * math.cos(a)
    rim_.append((x_, .00262 * math.sin(a), PZ_ - .0013 + .0030 * max(0, math.cos(a)) ** 2))
air.append(tube("CapRim", rim_, .00030, "Cap", 8))
for s in (1, -1):
    air.append(repaint(blob("Flap", (PX_ - .0002, s * .0023, PZ_ - .0012), (.0012, .0006, .0018), "Cap"), "cap", lambda q, mid: (.62 + (q.x - PX_) / .010, .55 + (PZ_ - q.z) / .009)))
    air.append(tube("ChinStrap", [(PX_ + .0002, s * .0026, PZ_ - .0024), (PX_ + .0010, s * .0016, PZ_ - .0034), (PX_ + .0014, 0, PZ_ - .0037)], .00022, "Dark", 6))
    air.append(tube("Goggle", [(PX_ + .0022, s * .0011, PZ_ + .0008), (PX_ + .0031, s * .0012, PZ_ + .0008), (PX_ + .0033, s * .0012, PZ_ + .0008)], [.0011, .0011, .0009], "Brass", 16))
    air.append(tube("GoggleLens", [(PX_ + .00325, s * .0012, PZ_ + .0008), (PX_ + .0034, s * .0012, PZ_ + .0008)], .0008, "Lens", 14))
# the strap of the goggles: 1.1 mm wide, rising a little to the back, with its two metal clips
strap2 = []
for k in range(41):
    a = math.radians(38) + (2 * math.pi - math.radians(76)) * k / 40
    c, s_ = math.cos(a), math.sin(a)
    strap2.append((CAP[0] + .00322 * c * (1.03 if c < 0 else 1), .00288 * s_, PZ_ + .0009 + .0006 * max(0, -c)))
ring = []
for x_, y_, z_ in strap2:
    out_ = Vector(((x_ - CAP[0]) / .00322, y_ / .00288, .10)).normalized()
    p_ = Vector((x_, y_, z_))
    ring.append([p_ + out_ * o_ + Vector((0, 0, z2)) for o_, z2 in ((-.0004, -.00055), (.00004, -.00055), (.00012, -.0004), (.00012, .0004), (.00004, .00055), (-.0004, .00055))])
air.append(obj("GoggleStrap", loft(ring), "Webbing", 40))
for c_ in (0, math.radians(94), -math.radians(94)):                       # piping sewn over the seams of the cap
    pts_ = []
    for k in range(15):
        e_ = math.radians(4 + 96 * k / 14)                               # from the crown down to the neck
        q_ = Vector((-math.cos(c_) * math.sin(e_), math.sin(c_) * math.sin(e_), math.cos(e_)))
        pts_.append((CAP[0] + q_.x * .00309, q_.y * .00276, CAP[2] + q_.z * .00303))
    air.append(tube("Piping", pts_, .00017, "Piping", 6))
air.append(tube("Button", [(CAP[0], 0, CAP[2] + .0029), (CAP[0], 0, CAP[2] + .0033)], [.0006, .0004], "Piping", 12))
for s in (1, -1):
    c = strap2[14 if s > 0 else 26]
    o_ = Vector((c[0] - CAP[0], c[1], 0)).normalized()
    air.append(tube("Clip", [Vector(c) + o_ * .0001 + Vector((-o_.y, o_.x, 0)) * dx + Vector((0, 0, dz)) for dx, dz in ((-.0004, -.0007), (-.0004, .0007), (.0004, .0007), (.0004, -.0007), (-.0004, -.0007))], .00014, "Steel", 6))
for o in air[bust:]:                                                     # a little larger than carved
    o.data.transform(Matrix.Translation((PX_, 0, PZ_ - .0060)) @ Matrix.Scale(1.18, 4) @ Matrix.Translation((-PX_, 0, -PZ_ + .0060)))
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
    air.append(tube("Wire", [(0.0772, y, 0.0052), (0.0760, y, 0.0086), (0.0735, y * 1.1, 0.0106), (0.0700, y * 1.1, 0.0124), (0.0668, y, 0.0128), (0.0645, y, .0112)], 0.00036, m, 8))
    air.append(tube("Sleeve", [(0.0741, y * 1.1, 0.0102), (0.0722, y * 1.1, 0.0113)], 0.00062, "Shrink", 10))
    air.append(tube("Plug", [(0.0722, y * 1.1, 0.0113), (0.0719, y * 1.1, 0.0115)], 0.00052, "Brass", 10))
    air.append(tube("Sleeve2", [(0.0719, y * 1.1, 0.0115), (0.0700, y * 1.1, 0.0124)], 0.00066, "Shrink", 10))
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
webbing = obj("Strap", loft([[(.0530 + dx, y * CM * k, z * CM * k) for y, z in strap[:-1]] for dx, k in ((-.0036, 1.0), (-.0036, 1.07), (.0036, 1.07), (.0036, 1.0))], False), "Dark", 40)
for p in webbing.data.polygons:                                          # each of the 24 pieces shows the whole patch, every second one turned round
    ids = [webbing.data.loops[li].vertex_index for li in p.loop_indices]
    seg = {v % 24 for v in ids}
    first = 23 if seg == {23, 0} else min(seg)
    for li, v in zip(p.loop_indices, ids):
        u = 0 if v % 24 == first else 1
        webbing.data.uv_layers["UVMap"].data[li].uv = skin.patch_uv("strap", 1 - u if first % 2 else u, (0, .02, .98, 1)[v // 24])
        webbing.data.color_attributes["Col"].data[li].color = (1, 1, 1, 1)
webbing.data.materials.clear()
webbing.data.materials.append(MATS["M_MpSkin"])
air.append(webbing)
# buckle: a bent wire frame the strap runs through and back, its end sewn with light thread
by = body(5.3)[0] * CM * 1.05
air.append(tube("Buckle", [(.0530 + dx, by + .0008, .0035 + dz) for dx, dz in ((-.0046, -.0018), (-.0046, .0018), (.0046, .0018), (.0046, -.0018), (-.0046, -.0018), (-.0046, 0))], .00055, "Steel", 8))
air.append(tube("BuckleBar", [(.0484, by + .0010, .0035), (.0576, by + .0010, .0035)], .0005, "Steel", 8))
air.append(repaint(box("StrapEnd", (.0530, by + .0004, -.0035), (.0070, .0011, .0125), "Dark"), "strap", lambda q, mid: ((q.z + .00975) / .0125, (q.x - .0495) / .0070)))
for k in range(7):
    for x_, z_, w_, h_ in ((-.0026 + .00087 * k, -.0015, .0006, .00025), (-.0026 + .00087 * k, -.0085, .0006, .00025), (-.0028, -.0020 - .0009 * k, .00025, .0006), (.0028, -.0020 - .0009 * k, .00025, .0006)):
        air.append(box("Stitch", (.0530 + x_, by + .00088, z_), (w_, .0002, h_), "White"))
# aerial: tube with the bare end of the wire
air.append(tube("Antenna", [(-0.050, 0.0, 0.0100), (-0.0503, 0.0, 0.0200), (-0.0508, 0.0, 0.0212)], [0.0007, 0.0007, .0004], "White", 8))
air.append(tube("Antenna", [Vector((-0.0505, 0.0, 0.0206)).lerp(Vector((-0.1262, 0.0, 0.0570)), k / 8) - Vector((0, 0, .0016 * math.sin(math.pi * k / 8))) for k in range(9)], 0.00016, "Dark", 5))      # wire, tied to the tip of the fin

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
for y0, y1, lift in ((.0158, -.0158, 0), (-.0158, .0158, .00032), (.0172, .0150, 0), (-.0172, -.0150, 0), (.0150, -.0172, .00032)):
    # a stretched flat band: straight from the peg to the front edge, there pressed into the foam, round the peg at both ends
    pts = [(PEG[0][0] - .0012, y0, PEG[0][1] - .0014), (PEG[0][0] + .0006, y0, PEG[0][1] - .0017), (PEG[0][0] + .0016, y0, PEG[0][1] - .0002), (PEG[0][0] + .0010, y0, PEG[0][1] + .0014)]
    for k in range(37):
        x = .0299 - .0560 * (.5 - .5 * math.cos(math.pi * k / 36))
        y = y0 + (y1 - y0) * (PEG[0][0] - x) / (PEG[0][0] - PEG[1][0])
        z = on_wing(x, y, lift - .00012 - .0005 * math.exp(-(.0299 - x) / .0012))
        if z:
            pts.append((x, y, z))
    pts += [(PEG[1][0] - .0010, y1, PEG[1][1] + .0014), (PEG[1][0] - .0016, y1, PEG[1][1] - .0002), (PEG[1][0] - .0006, y1, PEG[1][1] - .0017), (PEG[1][0] + .0012, y1, PEG[1][1] - .0014)]
    o = ribbon("Band", pts, .00145, .00034, "Band")
    run = [0.0]
    for p, q in zip(pts, pts[1:]):
        run.append(run[-1] + math.dist(p, q))
    for lp in o.data.loops:                                              # eight points in each ring
        k, i = divmod(lp.vertex_index, 8)
        o.data.uv_layers["UVMap"].data[lp.index].uv = skin.patch_uv("band", run[k] / run[-1], (0, .06, .94, 1, 1, .94, .06, 0)[i])
        o.data.color_attributes["Col"].data[lp.index].color = (1, 1, 1, 1)
    o.data.materials.clear()
    o.data.materials.append(MATS["M_MpBand"])
    air.append(o)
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
    g_ = [Vector(a[0]).lerp(Vector(a[1]), .30), a[1], a[2], a[3]]                                # begins right behind the arm, sits in clips on the foam
    air.append(tube("Guide", g_, 0.0007, "Dark", 8))
    for p, q_ in ((g_[0], g_[1]), (a[1], a[2]), (a[2], a[3])):
        c_ = Vector(p).lerp(Vector(q_), .5)
        wide = body(c_.x * 100)[0] * CM
        air.append(tube("Clip", [(c_.x - .0014, s * abs(c_.y), c_.z), (c_.x + .0014, s * abs(c_.y), c_.z)], .00135, "White", 10))
        air.append(box("ClipFoot", (c_.x, s * (wide + abs(c_.y)) / 2, c_.z), (.0024, max(.0012, abs(abs(c_.y) - wide) + .0012), .0011), "White", .10))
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
    b = obj("Blade", loft(secs), "M_MpBlade", 60)
    lay = b.data.uv_layers["UVMap"].data                                                       # along the blade, across it; front and back have their own half
    for p in b.data.polygons:
        ks = [divmod(b.data.loops[li].vertex_index, 12) for li in p.loop_indices]
        front = sum(math.sin(2 * math.pi * i / 12) for _, i in ks) >= 0
        for li, (k, i) in zip(p.loop_indices, ks):
            lay[li].uv = (k / 8, 1 - (.25 + .23 * math.cos(2 * math.pi * i / 12) + (0 if front else .5)))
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

# the plane seen from above, for its shadow on the ground (make_modelplane_textures.py --shadow draws it)
import numpy as np      # noqa: E402
flat, solid = [], [o for o in bpy.data.objects if o.type == "MESH" and o.name != "PropDisc"]
for o in solid:
    w = [o.matrix_world @ v.co for v in o.data.vertices]
    flat += [[tuple(w[i]) for i in (p.vertices[0], p.vertices[k], p.vertices[k + 1])] for p in o.data.polygons for k in range(1, len(p.vertices) - 1)]
np.save(os.path.join(OUT, "outline.npy"), np.array(flat, np.float32))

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
    sc.world.light_settings.distance = 0.035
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
        k = min(1.0, .16 + .95 * a.data[i].color[0])
        q = col.data[i].color
        col.data[i].color = (q[0] * k, q[1] * k, q[2] * k, 1)
    me.color_attributes.remove(me.color_attributes["AO"])
    me.color_attributes.active_color = me.color_attributes["Col"]


disc.hide_render = True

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
