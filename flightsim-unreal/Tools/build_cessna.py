"""Builds the Cessna 172 model in Blender and exports one FBX per moving part.

Run:  blender -b -P Tools/build_cessna.py -- <out_dir>

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on FBX import, so +Y here
ends up on the left wing there too). Origin = centre of gravity (same as the flight model).
Each moving part has its origin on its hinge line; parts.json lists the hinge positions so the
game can attach them (cm, Unreal axes).
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(os.path.dirname(__file__), "out", "cessna")
os.makedirs(OUT, exist_ok=True)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)

MATS = {}


def mat(name, color, rough=0.4, metal=0.0, alpha=1.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    MATS[name] = m
    return m


M_PAINT = mat("M_Paint", (0.86, 0.86, 0.84), 0.28)
M_LIVERY = mat("M_Livery", (0.86, 0.86, 0.84), 0.25)
_liv = os.path.join(OUT, "T_Cessna_Livery.png")
if os.path.exists(_liv):
    _nt = M_LIVERY.node_tree
    _tex = _nt.nodes.new("ShaderNodeTexImage")
    _tex.image = bpy.data.images.load(_liv)
    _nt.links.new(_tex.outputs["Color"], _nt.nodes["Principled BSDF"].inputs["Base Color"])
M_STRIPE = mat("M_Stripe", (0.05, 0.12, 0.35), 0.3)
M_STRIPE2 = mat("M_StripeRed", (0.55, 0.06, 0.05), 0.3)
M_GLASS = mat("M_Glass", (0.05, 0.07, 0.08), 0.05, 0.0, 0.25)
M_TIRE = mat("M_Tire", (0.03, 0.03, 0.03), 0.8)
M_METAL = mat("M_Metal", (0.6, 0.6, 0.62), 0.35, 1.0)
M_INTERIOR = mat("M_Interior", (0.18, 0.17, 0.16), 0.8)
M_PANEL = mat("M_Panel", (0.04, 0.04, 0.045), 0.5)
M_PROP = mat("M_Prop", (0.06, 0.06, 0.06), 0.45)
M_PROPTIP = mat("M_PropTip", (0.9, 0.75, 0.05), 0.4)
M_SPINNER = mat("M_Spinner", (0.86, 0.86, 0.84), 0.25)
M_NAVRED = mat("M_NavRed", (0.9, 0.05, 0.03), 0.2)
M_NAVGREEN = mat("M_NavGreen", (0.05, 0.9, 0.2), 0.2)
M_NAVWHITE = mat("M_NavWhite", (0.95, 0.95, 0.9), 0.2)
M_BEACON = mat("M_Beacon", (0.5, 0.05, 0.03), 0.2)
M_STROBE = mat("M_Strobe", (0.9, 0.9, 0.9), 0.2)
M_DISC = mat("M_PropDisc", (0.1, 0.1, 0.1), 0.5, 0.0, 0.15)


def new_obj(name, bm, mats):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    return ob


def superellipse(n, w, top, bot, e=2.6, yoff=0.0):
    """Ring of points (y, z) for a fuselage section: half width w, top / bottom z."""
    pts = []
    zc = (top + bot) / 2
    hz = (top - bot) / 2
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        y = w * math.copysign(abs(c) ** (2 / e), c) + yoff
        z = zc + hz * math.copysign(abs(s) ** (2 / e), s)
        pts.append((y, z))
    return pts


def interp_sections(sections, step=0.08):
    """Catmull-Rom resampling of the section table for a smooth, finely divided loft."""
    out = []
    n = len(sections)
    for i in range(n - 1):
        p0 = sections[max(i - 1, 0)]
        p1 = sections[i]
        p2 = sections[i + 1]
        p3 = sections[min(i + 2, n - 1)]
        cnt = max(1, int(abs(p2[0] - p1[0]) / step))
        for k in range(cnt):
            t = k / cnt
            row = []
            for a, b, c, d in zip(p0, p1, p2, p3):
                row.append(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3))
            out.append(tuple(row))
    out.append(sections[-1])
    return out


FACE_ANGLE = [0.0]


def loft(name, sections, n, mat_fn, cap_start=True, cap_end=True, uv_box=None):
    """sections: list of (x, w, top, bot, e). mat_fn(x, y, z) -> material index.
    uv_box = (xmin, xmax, zmin, zmax): side projection UVs (livery texture)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap") if uv_box else None
    rings = []
    for (x, w, top, bot, e) in sections:
        ring = [bm.verts.new((x, y, z)) for (y, z) in superellipse(n, max(w, 0.001), top, bot, e)]
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            c = f.calc_center_median()
            FACE_ANGLE[0] = 2 * math.pi * (i + 0.5) / n      # position around the ring (0 = +Y side, pi/2 = top)
            f.material_index = mat_fn(c.x, c.y, c.z)
            if uv_layer:
                x0, x1, z0, z1 = uv_box
                right_side = c.y < 0
                for l in f.loops:
                    co = l.vert.co
                    u = (co.x - x0) / (x1 - x0)
                    u = 0.5 + 0.5 * (1.0 - u) if right_side else 0.5 * u
                    l[uv_layer].uv = (u, (co.z - z0) / (z1 - z0))
    if cap_start:
        f = bm.faces.new(list(reversed(rings[0])))
        f.material_index = mat_fn(sections[0][0], 0, 0)
    if cap_end:
        f = bm.faces.new(rings[-1])
        f.material_index = mat_fn(sections[-1][0], 0, 0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def naca(t, m=0.02, p=0.4, n=24):
    """NACA 4-digit upper+lower loop, chord 1, LE at 0, returns list of (x, z)."""
    pts_u, pts_l = [], []
    for i in range(n + 1):
        b = math.pi * i / n
        x = (1 - math.cos(b)) / 2
        yt = 5 * t * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4)
        yc = m / p ** 2 * (2 * p * x - x * x) if x < p else m / (1 - p) ** 2 * ((1 - 2 * p) + 2 * p * x - x * x)
        pts_u.append((x, yc + yt))
        pts_l.append((x, yc - yt))
    return pts_u[::-1] + pts_l[1:-1]


def wing_panel(name, stations, chord_from, chord_to, material, thick=0.12, camber=0.02, close=True):
    """stations: list of (y, le_x, z, chord). chord_from/to: fraction of chord to build (for surfaces)."""
    prof = naca(thick, camber)
    prof = [(x, z) for (x, z) in prof]
    bm = bmesh.new()
    rings = []
    for (y, le_x, z0, chord) in stations:
        ring = []
        for (px, pz) in prof:
            fx = chord_from + px * (chord_to - chord_from)
            # thickness of the original airfoil at fx: rebuild from profile by scaling x only
            ring.append(bm.verts.new((le_x - fx * chord, y, z0 + pz * chord)))
        rings.append(ring)
    n = len(prof)
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if close:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = 0
    return new_obj(name, bm, [material])


def surface(name, y0, y1, le0, le1, chord0, chord1, z0, z1, frac_from, frac_to, thick, material, hinge_frac=None):
    """A control surface or wing slice between span y0..y1 using the chord fraction range."""
    stations = [(y0, le0, z0, chord0), (y1, le1, z1, chord1)]
    prof = naca(thick, 0.0 if thick < 0.1 else 0.02)
    bm = bmesh.new()
    rings = []
    for (y, le_x, zz, chord) in stations:
        ring = []
        for (px, pz) in prof:
            fx = frac_from + px * (frac_to - frac_from)
            # use the thickness of the full airfoil at fx
            th = 5 * thick * (0.2969 * math.sqrt(max(fx, 1e-6)) - 0.126 * fx - 0.3516 * fx ** 2 + 0.2843 * fx ** 3 - 0.1036 * fx ** 4)
            sgn = 1 if pz >= 0 else -1
            ring.append(bm.verts.new((le_x - fx * chord, y, zz + sgn * th * chord)))
        rings.append(ring)
    n = len(prof)
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_obj(name, bm, [material])


def cylinder_between(name, a, b, r, material, segs=12, flatten=1.0):
    a, b = Vector(a), Vector(b)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=(b - a).length)
    for v in bm.verts:
        v.co.x *= flatten
    ob = new_obj(name, bm, [material])
    ob.location = (a + b) / 2
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference((b - a).normalized())
    return ob


def wheel(name, center, radius=0.2, width=0.11):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=radius, radius2=radius, depth=width)
    for v in bm.verts:
        v.co.z, v.co.y = v.co.y, v.co.z
    # round the tyre a little
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if abs(abs(e.verts[0].co.y) - width / 2) < 1e-4 and abs(abs(e.verts[1].co.y) - width / 2) < 1e-4],
                    offset=0.04, segments=3, affect="EDGES")
    ob = new_obj(name, bm, [M_TIRE])
    ob.location = center
    return ob


def fairing(name, center):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
    for v in bm.verts:
        # teardrop wheel pant: blunt nose, long tapering tail, narrow (they read as balls before)
        x = v.co.x
        v.co.x = x * (0.36 if x > 0 else 0.78)
        taper = 1.0 if x > 0 else (1.0 - 0.55 * (-x) ** 1.5)
        v.co.y *= 0.15 * taper      # wider than the tyre: no black ring through the side (graphics R3)
        v.co.z = v.co.z * 0.26 * (1.0 if x > 0 else (1.0 - 0.35 * (-x) ** 1.5)) + (0.0 if x > 0 else 0.05 * (-x) ** 2)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.205], context="VERTS")
    ob = new_obj(name, bm, [M_PAINT])
    ob.location = (center[0], center[1], center[2] + 0.02)
    return ob


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


# ------------------------------------------------------------------ fuselage ---
# (x, half width, top z, bottom z, superellipse exponent)
FUS = [
    (2.30, 0.30, 0.18, -0.30, 2.2),
    (2.22, 0.42, 0.30, -0.42, 2.4),
    (2.00, 0.48, 0.42, -0.50, 2.6),
    (1.60, 0.53, 0.55, -0.55, 2.8),
    (1.25, 0.56, 0.62, -0.56, 3.0),
    (0.90, 0.57, 0.84, -0.57, 3.2),
    (0.55, 0.57, 1.02, -0.57, 3.4),
    (0.20, 0.57, 1.06, -0.57, 3.4),
    (-0.60, 0.56, 1.06, -0.56, 3.4),
    (-1.30, 0.53, 1.04, -0.52, 3.2),
    (-1.90, 0.45, 0.92, -0.42, 3.0),
    (-2.60, 0.34, 0.72, -0.26, 2.8),
    (-3.40, 0.24, 0.55, -0.10, 2.6),
    (-4.30, 0.16, 0.42, 0.04, 2.4),
    (-5.20, 0.10, 0.36, 0.14, 2.2),
    (-5.75, 0.05, 0.32, 0.20, 2.0),
]


def fus_mat(x, y, z):
    # 0 paint, 1 stripe, 2 glass, 3 red pinstripe
    # Window edges follow the loft's rings and its lines around the section (the angle), not z: z thresholds cut the
    # curved skin diagonally and left saw teeth behind the windshield (Cessna close-ups)
    s = math.sin(FACE_ANGLE[0])
    if 0.58 < x < 1.22 and s > 0.42:
        return 2  # windshield
    if -1.85 < x < 0.55 and 0.08 < s < 0.80:
        return 2  # side windows
    if -1.85 < x < -0.5 and s > 0.93:
        return 2  # roof window
    return 0


fus = new_obj("Fuselage", loft("Fuselage", interp_sections(FUS), 72, fus_mat, uv_box=(-5.8, 2.35, -0.65, 1.15)), [M_LIVERY, M_STRIPE, M_GLASS, M_STRIPE2])

# ------------------------------------------------------------------ wing ---
WING_Z = 1.08
DIHEDRAL = math.radians(1.7)


def wing_station(y):
    """(le_x, chord, z) at span y (>= 0)."""
    if y <= 2.55:
        le, ch = 0.62, 1.63
    else:
        t = (y - 2.55) / (5.5 - 2.55)
        ch = 1.63 + (1.12 - 1.63) * t
        le = 0.62 - (1.63 - ch) * 0.25 * 0.0 - t * 0.05
    return le, ch, WING_Z + (y - 0.5) * math.tan(DIHEDRAL)


HINGE_FRAC = 0.74
parts = {}
wing_objs = []
for side in (1, -1):
    # fixed wing: full chord inboard of the flap? we build the main box 0..HINGE, plus fixed tip trailing parts
    ys = [0.5, 2.55, 3.15, 5.2, 5.5]
    st = []
    for y in ys:
        le, ch, z = wing_station(y)
        st.append((side * y, le, z, ch))
    if side < 0:
        st = list(reversed(st))
    for (ya, yb) in zip(st, st[1:]):
        wing_objs.append(surface("WingSeg", ya[0], yb[0], ya[1], yb[1], ya[3], yb[3], ya[2], yb[2], 0.0, HINGE_FRAC, 0.12, M_PAINT))
    # trailing parts that don't move: root fillet 0.5..0.6 and tip 5.2..5.5
    for (y0, y1) in ((0.5, 0.6), (5.2, 5.5)):
        a0 = wing_station(y0)
        a1 = wing_station(y1)
        wing_objs.append(surface("WingTE", side * y0, side * y1, a0[0], a1[0], a0[1], a1[1], a0[2], a1[2], HINGE_FRAC, 1.0, 0.12, M_PAINT))
    # tip cap (rounded)
    le, ch, z = wing_station(5.5)
    cap = cylinder_between("TipCap", (le - ch * 0.5, side * 5.55, z), (le - ch * 0.5 + 0.001, side * 5.551, z), 0.06, M_PAINT)
    wing_objs.append(cap)

    # flap (0.6..3.15) and aileron (3.15..5.2): origin at hinge line
    for (pname, y0, y1) in (("Flap", 0.6, 3.15), ("Aileron", 3.15, 5.2)):
        a0 = wing_station(y0)
        a1 = wing_station(y1)
        nm = f"{pname}{'L' if side > 0 else 'R'}"
        # small gaps at the hinge line and at both ends: the flaps and ailerons read as separate surfaces
        g0, g1 = y0 + 0.02, y1 - 0.02
        b0, b1 = wing_station(g0), wing_station(g1)
        o = surface(nm, side * g0, side * g1, b0[0], b1[0], b0[1], b1[1], b0[2], b1[2], HINGE_FRAC + 0.012, 1.0, 0.12, M_PAINT)
        hinge = Vector(((a0[0] - a0[1] * HINGE_FRAC + a1[0] - a1[1] * HINGE_FRAC) / 2, side * (y0 + y1) / 2, (a0[2] + a1[2]) / 2))
        parts[nm] = {"hinge": list(hinge), "axis": [0, 1, 0]}
        o["hinge"] = hinge

    # strut
    wing_objs.append(cylinder_between("Strut", (0.0, side * 0.55, -0.42), (0.15, side * 3.05, WING_Z + 2.55 * math.tan(DIHEDRAL) - 0.07), 0.05, M_PAINT, flatten=0.35))

wing = join(wing_objs, "Wing")
# underside of the wing a little grey and rougher: the white underside picked up the green ground light (graphics R2/R3).
# Flaps and ailerons get the same underside, otherwise they read as separate plates under the wing (graphics R7).
M_UNDER = mat("M_PaintUnder", (0.70, 0.71, 0.72), 0.7)


def use_underside(ob):
    ob.data.materials.append(M_UNDER)
    for p_ in ob.data.polygons:
        if p_.normal.z < -0.5 and p_.material_index == 0:
            p_.material_index = len(ob.data.materials) - 1


use_underside(wing)
for nm_ in ("FlapL", "FlapR", "AileronL", "AileronR"):
    if nm_ in bpy.data.objects:
        use_underside(bpy.data.objects[nm_])

# ------------------------------------------------------------------ tail ---
tail_objs = []
HT_Z = 0.30
for side in (1, -1):
    # stabiliser (fixed, front 60 %)
    tail_objs.append(surface("Stab", side * 0.08, side * 1.72, -4.55, -4.95, 1.30, 0.80, HT_Z, HT_Z, 0.0, 0.6, 0.09, M_PAINT))
el_hinge = Vector((-4.55 - 1.3 * 0.6 + 0.0, 0, HT_Z))
elev = []
for side in (1, -1):
    elev.append(surface("ElevHalf", side * 0.08, side * 1.72, -4.55, -4.95, 1.30, 0.80, HT_Z, HT_Z, 0.6, 1.0, 0.09, M_PAINT))
elevator = join(elev, "Elevator")
parts["Elevator"] = {"hinge": list(el_hinge), "axis": [0, 1, 0]}

# fin: vertical, built as a wing in the X-Z plane (rotate a surface)
fin = surface("Fin", 0.0, 1.25, -4.20, -5.05, 1.55, 0.70, 0.0, 0.0, 0.0, 0.62, 0.10, M_PAINT)
rud = surface("Rudder", 0.0, 1.25, -4.20, -5.05, 1.55, 0.70, 0.0, 0.0, 0.62, 1.0, 0.10, M_PAINT)
for o in (fin, rud):
    # map surface y (span) -> z (height), z (thickness) -> y
    for v in o.data.vertices:
        y, z = v.co.y, v.co.z
        v.co.y = z
        v.co.z = 0.36 + y
tail_objs.append(fin)
ru_hinge = Vector((-4.20 - 1.55 * 0.62, 0, 0.36))
parts["Rudder"] = {"hinge": list(ru_hinge), "axis": [0, 0, 1], "hinge_top": [-5.05 - 0.70 * 0.62 + 0.0, 0, 1.61]}
# dorsal fin: a smooth fillet that grows out of the fuselage top into the fin's leading edge (was a separate bulge)
# triangular: starts flush on the fuselage back behind the rear window, top edge rising gently to a third of the
# fin height at its leading edge (graphics R3: a box with a vertical front)
# slim: about as wide as the fin root, a narrow cross section with a rounded top (exponent below 2), leaving the
# fuselage back tangentially and running without a kink into the fin leading edge at ~22 % of the fin height
# (graphics R4: it was a box as wide as the fuselage back)
# top edge one straight line from the fuselage back behind the rear window to the fin leading edge (x -4.5, z 0.80):
# the extra support points made a V notch and a second tip (graphics R5)
# graphics R6: the line was level at roof height while the fuselage falls away (a tall board at the back). Now it
# starts ON the fuselage surface 40 cm behind the rear window (x -2.25) and runs straight to the fin leading edge at
# 22 % of the fin height (fin root z 0.36, height 1.25, LE x -4.20 - 0.85 * 0.22); height above the skin grows
# steadily from 0 to ~22 cm.
def _fus_top(x):
    for (xa, _, ta, _, _), (xb, _, tb, _, _) in zip(FUS, FUS[1:]):
        if xb <= x <= xa:
            return ta + (x - xa) / (xb - xa) * (tb - ta)
    return FUS[-1][2]


_x0, _x1 = -2.25, -4.20 - 0.85 * 0.22
_z0, _z1 = _fus_top(_x0), 0.36 + 0.22 * 1.25
_dt = lambda x: _z0 + (x - _x0) / (_x1 - _x0) * (_z1 - _z0)
dorsal = loft("Dorsal", [(x, w, max(_dt(x), _fus_top(x) + 0.002), _fus_top(x) - 0.08, 1.5)
                         for x, w in ((_x0, 0.002), (-2.42, 0.006), (-2.8, 0.014), (-3.4, 0.024), (-4.0, 0.031), (_x1 - 0.04, 0.034))],
              14, lambda x, y, z: 0, cap_end=False)
tail_objs.append(new_obj("Dorsal", dorsal, [M_PAINT]))
tail = join(tail_objs, "Tail")

# ------------------------------------------------------------------ gear ---
gear_objs = []
for side in (1, -1):
    # spring steel leg: a band wide fore and aft, thin across (flatten scales the local x = world x here)
    gear_objs.append(cylinder_between("Leg", (-0.35, side * 0.5, -0.5), (-0.35, side * 1.18, -1.0), 0.022, M_PAINT, flatten=3.6))
    # boarding step on the leg below the door (graphics R1 item 10)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x, v.co.y, v.co.z = -0.30 + v.co.x * 0.16, side * 0.76 + v.co.y * 0.10, -0.69 + v.co.z * 0.015
    gear_objs.append(new_obj("Step", bm, [M_METAL]))
    gear_objs.append(cylinder_between("StepArm", (-0.33, side * 0.72, -0.67), (-0.30, side * 0.76, -0.685), 0.012, M_METAL, 6))
    gear_objs.append(wheel("Wheel", (-0.35, side * 1.25, -1.0)))
    gear_objs.append(fairing("Pant", (-0.35, side * 1.25, -1.0)))
gear_objs.append(cylinder_between("NoseLeg", (1.65, 0, -0.45), (1.6, 0, -1.0), 0.04, M_METAL))
gear_objs.append(wheel("NoseWheel", (1.6, 0, -1.03), 0.17, 0.09))
gear_objs.append(fairing("NosePant", (1.6, 0, -1.03)))
gear = join(gear_objs, "Gear")

# ------------------------------------------------------------------ nose details (graphics Cessna close-up: smooth egg) ---
nose_objs = []
for sy in (0.20, -0.20):
    # air intake: dark flat oval low beside the spinner (round ones with lips read as eyes, graphics R2)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=20, radius=1.0)
    for v in bm.verts:
        v.co.x, v.co.y, v.co.z = 2.312, sy + v.co.x * 0.085, -0.10 + v.co.y * 0.035
    nose_objs.append(new_obj("Intake", bm, [M_TIRE]))
sp_fixed = loft("SpinnerFixed", [(2.36 + 0.28, 0.005, 0.005, -0.005, 2), (2.36 + 0.22, 0.10, 0.10, -0.10, 2),
                                 (2.36 + 0.10, 0.17, 0.17, -0.17, 2), (2.36 - 0.06, 0.19, 0.19, -0.19, 2)], 24, lambda x, y, z: 0)
nose_objs.append(new_obj("SpinnerFixed", sp_fixed, [M_SPINNER]))
# exhaust stack, lower right of the cowling
nose_objs.append(cylinder_between("Exhaust", (1.55, -0.22, -0.40), (1.40, -0.25, -0.56), 0.032, M_METAL, 10))
# cowling seam just behind the spinner and the cowl/fuselage joint: thin dark rings slightly proud of the skin
for sx, w, top, bot in ((2.10, 0.465, 0.40, -0.48), (1.30, 0.565, 0.61, -0.565)):
    pts = superellipse(48, w + 0.004, top + 0.004, bot - 0.004, 2.7 if sx > 2 else 3.0)
    bm = bmesh.new()
    a = [bm.verts.new((sx, y, z)) for y, z in pts]
    b_ = [bm.verts.new((sx - 0.012, y, z)) for y, z in pts]
    for i in range(48):
        j = (i + 1) % 48
        bm.faces.new((a[i], a[j], b_[j], b_[i]))
    nose_objs.append(new_obj("Seam", bm, [M_TIRE]))
# landing light in the cowl nose bowl
bm = bmesh.new()
bmesh.ops.create_circle(bm, cap_ends=True, segments=16, radius=1.0)
le_, ch_, z_ = wing_station(2.2)
for v in bm.verts:   # landing light in the left wing leading edge
    v.co.x, v.co.y, v.co.z = le_ + 0.005, 2.2 + v.co.x * 0.09, z_ + v.co.y * 0.035
nose_objs.append(new_obj("LandingLight", bm, [M_NAVWHITE]))
# antennas: COM whip on the roof and a VOR V on the fin
nose_objs.append(cylinder_between("ComAnt", (-0.9, 0, 1.06), (-1.25, 0, 1.42), 0.008, M_TIRE, 6))
nose_objs.append(cylinder_between("VorL", (-4.4, 0.0, 1.0), (-4.6, 0.45, 1.05), 0.006, M_METAL, 6))
nose_objs.append(cylinder_between("VorR", (-4.4, 0.0, 1.0), (-4.6, -0.45, 1.05), 0.006, M_METAL, 6))
# navigation lights: red left wing tip, green right, white on the tail cone; dorsal fin blended into the fin
for side, m_ in ((1, M_NAVRED), (-1, M_NAVGREEN)):
    le, ch, z = wing_station(5.5)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.028)
    for v in bm.verts:
        v.co.x += le - 0.05
        v.co.y += side * 5.6
        v.co.z += z
    nose_objs.append(new_obj("NavLight", bm, [m_]))
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.04)
for v in bm.verts:
    v.co.x += -5.80
    v.co.z += 0.30
nose_objs.append(new_obj("TailLight", bm, [M_NAVWHITE]))
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.035)
for v in bm.verts:
    v.co.z = v.co.z * 1.4 + 0.36 + 1.25 + 0.075   # sits on top of the fin tip (it was buried in the fin: R8 saw no beacon)
    v.co.x += -5.05 - 0.15
nose_objs.append(new_obj("Beacon", bm, [M_BEACON]))
for side in (1, -1):
    le, ch, z = wing_station(5.5)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=0.022)
    for v in bm.verts:
        v.co.x += le - 0.25
        v.co.y += side * 5.65     # outside the rounded tip cap (inside it at 5.6, R8 saw no strobes)
        v.co.z += z
    nose_objs.append(new_obj("Strobe", bm, [M_STROBE]))
# light lenses go into their own mesh: the game keeps it out of Lumen so the emissive lenses don't paint their
# own wing tips red/green (graphics R9: red smear on the right wing tip at night)
light_objs = [o for o in nose_objs if o.name.split(".")[0] in ("NavLight", "TailLight", "Beacon", "Strobe", "LandingLight")]
nose_objs = [o for o in nose_objs if o not in light_objs]
lights = join(light_objs, "Lights")
nose = join(nose_objs, "NoseDetails")

# ------------------------------------------------------------------ interior ---
int_objs = []
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x = 0.98 + v.co.x * 0.22
    v.co.y *= 1.06
    v.co.z = 0.22 + v.co.z * 0.44
int_objs.append(new_obj("Panel", bm, [M_PANEL]))
for sy in (0.27, -0.27):
    for sx in (-0.15, -1.05):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x = sx + v.co.x * 0.5
            v.co.y = sy + v.co.y * 0.45
            v.co.z = -0.2 + v.co.z * 0.18
        int_objs.append(new_obj("Seat", bm, [M_INTERIOR]))
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x = sx - 0.28 + v.co.x * 0.1 + (v.co.z * 0.15)
            v.co.y = sy + v.co.y * 0.45
            v.co.z = 0.15 + v.co.z * 0.6
        int_objs.append(new_obj("SeatBack", bm, [M_INTERIOR]))
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x = -0.4 + v.co.x * 3.0
    v.co.y *= 1.08
    v.co.z = -0.48 + v.co.z * 0.04
int_objs.append(new_obj("Floor", bm, [M_INTERIOR]))
for sy in (0.3, -0.3):  # control yokes
    int_objs.append(cylinder_between("Yoke", (0.88, sy, 0.25), (0.6, sy, 0.25), 0.015, M_METAL))
    int_objs.append(cylinder_between("YokeBar", (0.6, sy - 0.14, 0.27), (0.6, sy + 0.14, 0.27), 0.018, M_PANEL))
interior = join(int_objs, "Interior")

# ------------------------------------------------------------------ propeller ---
PROP_X = 2.36
sp = loft("Spinner", [(PROP_X + 0.28, 0.005, 0.005, -0.005, 2), (PROP_X + 0.22, 0.10, 0.10, -0.10, 2),
                      (PROP_X + 0.10, 0.17, 0.17, -0.17, 2), (PROP_X - 0.02, 0.19, 0.19, -0.19, 2)], 24, lambda x, y, z: 0)
spinner = new_obj("Spinner", sp, [M_SPINNER])
blades = []
for sgn in (1, -1):
    st = []
    for i, r in enumerate((0.12, 0.3, 0.6, 0.85, 0.965)):
        ch = 0.11 if r < 0.85 else 0.08
        twist = math.radians(38 - 26 * r)
        st.append((sgn * r, ch, twist))
    bm = bmesh.new()
    prof = naca(0.12, 0.03, 0.4, 10)
    rings = []
    for (r, ch, tw) in st:
        ring = []
        for (px, pz) in prof:
            lx = (px - 0.35) * ch
            lz = pz * ch
            # blade lies along z (vertical), chord rotated by the twist in the x/y plane
            x = PROP_X + lz * math.cos(tw) - lx * math.sin(tw) * 0.2
            y = lx * math.cos(tw) * sgn
            ring.append(bm.verts.new((x, y, r)))
        rings.append(ring)
    n = len(prof)
    for idx, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = 1 if idx == len(rings) - 2 else 0
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    blades.append(new_obj("Blade", bm, [M_PROP, M_PROPTIP]))
propeller = join([spinner] + blades, "Propeller")
parts["Propeller"] = {"hinge": [PROP_X, 0, 0], "axis": [1, 0, 0]}
bm = bmesh.new()
bmesh.ops.create_circle(bm, cap_ends=True, segments=48, radius=0.965)
for v in bm.verts:
    v.co.x, v.co.y, v.co.z = PROP_X + 0.02, v.co.x, v.co.y
disc = new_obj("PropDisc", bm, [M_DISC])
parts["PropDisc"] = {"hinge": [PROP_X, 0, 0], "axis": [1, 0, 0]}

# ------------------------------------------------------------------ export ---
bpy.data.objects.remove(interior, do_unlink=True)   # the cockpit comes from build_cockpit.py
body = join([fus, wing, tail, gear, nose], "Airframe")
parts["Airframe"] = {"hinge": [0, 0, 0], "axis": [0, 0, 1]}
parts["Lights"] = {"hinge": [0, 0, 0], "axis": [0, 0, 1]}


def set_origin(ob, p):
    p = Vector(p)
    ob.data.transform(__import__("mathutils").Matrix.Translation(-p))
    ob.location = p


for name in ("FlapL", "FlapR", "AileronL", "AileronR", "Elevator", "Rudder", "Propeller", "PropDisc"):
    ob = bpy.data.objects[name]
    set_origin(ob, parts[name]["hinge"])

# Rudder hinge axis follows the swept hinge line.
top = Vector(parts["Rudder"]["hinge_top"])
bot = Vector(parts["Rudder"]["hinge"])
parts["Rudder"]["axis"] = list((top - bot).normalized())

for name, info in parts.items():
    ob = bpy.data.objects[name]
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    loc = ob.location.copy()
    ob.location = (0, 0, 0)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_Cessna_{name}.fbx"), use_selection=True,
                             axis_forward="X", axis_up="Z", apply_unit_scale=True, global_scale=1.0,
                             mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
    ob.location = loc
    # Unreal: cm, Y flipped
    h = info["hinge"]
    info["ue_location_cm"] = [h[0] * 100, -h[1] * 100, h[2] * 100]
    a = info["axis"]
    info["ue_axis"] = [a[0], -a[1], a[2]]

with open(os.path.join(OUT, "parts.json"), "w") as f:
    json.dump(parts, f, indent=2)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "cessna.blend"))

# Preview render
cam_data = bpy.data.cameras.new("Cam")
cam = bpy.data.objects.new("Cam", cam_data)
bpy.context.collection.objects.link(cam)
cam.location = (7.5, -9.0, 4.0)
cam.rotation_euler = (math.radians(72), 0, math.radians(40))
cam_data.lens = 40
bpy.context.scene.camera = cam
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.rotation_euler = (math.radians(40), math.radians(20), math.radians(30))
bpy.context.collection.objects.link(sun)
sun.data.energy = 4
w = bpy.data.worlds.new("W")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.65, 0.85, 1)
bpy.context.scene.world = w
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x = 1280
sc.render.resolution_y = 720
sc.render.filepath = os.path.join(OUT, "preview.png")
bpy.ops.render.render(write_still=True)
print("CESSNA_DONE", OUT)
