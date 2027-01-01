"""Builds the Apache (fun version of an AH-64 with its radar on top) and exports one FBX per part that moves on its own.

Run:  blender -b -P Tools/build_apache.py -- [out_dir] [--preview] [--notex]        (or python with the bpy module)

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on import). Origin = centre of gravity, 1.95 m above the ground
(FHeliModel::HeliStand). Everything outside shares one atlas (T_Apache_D/_N/_ORM, apache_textures.py paints it); cockpit and crew
(apache_cockpit.py) have another one (T_ApachePit_*, apache_pit.py). apache_parts.json tells the game where each part belongs (HeliRig.cpp).
"""
import json
import math
import os
import sys

import bpy
import bmesh      # after bpy, or the module is not there yet
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import PIL      # noqa: F401, for the letters and the PNG files
except ImportError:
    sys.exit("Blender's Python has no Pillow: python -m pip install --target <folder> --python-version %d.%d --only-binary=:all: pillow, then PYTHONPATH=<folder> and blender --python-use-system-env -b -P ..." % sys.version_info[:2])
import apache_cockpit as PIT
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [] if bpy.app.binary_path else sys.argv[1:]      # inside Blender only what follows --
dirs = [a for a in argv if not a.startswith("--")]
OUT = dirs[0] if dirs else os.path.join(HERE, "out", "apache")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

# what a face is made of: apache_textures.py paints by this number
KINDS = ["Paint", "Walk", "Metal", "Rubber", "Black", "Missile", "Lens", "Hot", "Red", "Green", "White", "Blade", "Hole", "Pod", "Seeker"]
PIT_KINDS = PIT.KINDS      # the same for cockpit and crew

# ------------------------------------------------------------------ places (FHeliModel, metres; y is left here)
HUB = (0.0, 0.0, 2.05)
TAIL_HUB = (-8.95, 0.72, 1.62)
MAIN_WHEEL, MAIN_R = (1.05, 1.02, -1.62), 0.33
TAIL_WHEEL, TAIL_R = (-9.45, 0.0, -1.28), 0.20
GUN = (2.95, 0.0, -1.06)
SIGHT = (4.80, 0.0, -0.28)
STAB = (-9.15, 0.0, 0.12)
EYE = (3.02, 0.0, 0.56)            # front seat: the best view, and the gun hangs right below
EYE_REAR = (1.72, 0.0, 0.90)
RAIL, POD = (-0.12, 1.62, -0.98), (-0.12, 2.38, -0.84)

PARTS = {}        # name -> [objects]
current = None


def part(name):
    global current
    current = PARTS.setdefault(name, [])


def obj(bm, look, sharp=36, recalc=True):
    """look: a kind or look name, or a function (centre of a face, its normal) -> name"""
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bm.calc_volume(signed=True) < 0 and all(e.is_manifold for e in bm.edges):      # slanted thin boxes came out inside out
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("m")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("m", me)
    bpy.context.collection.objects.link(o)
    me.set_sharp_from_angle(angle=math.radians(sharp))
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        k = look(p.center, p.normal) if callable(look) else look
        c = (((PIT_KINDS if k in PIT_KINDS else KINDS).index(k) + 0.5) / 32, p.material_index, 0)      # kind, 1 = worn edge
        for li in p.loop_indices:
            col.data[li].color = (*c, 1)
    current.append(o)
    return o


def pchip(xs, ys, q):
    """monotone cubic through the stations: no bumps between them"""
    xs, ys, q = np.asarray(xs, float), np.asarray(ys, float), np.asarray(q, float)
    if xs[0] > xs[-1]:
        xs, ys = xs[::-1], ys[::-1]
    h = np.diff(xs)
    d = np.diff(ys, axis=0) / h[:, None]
    m = np.zeros_like(ys)
    for i in range(1, len(xs) - 1):
        a, b = d[i - 1], d[i]
        w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
        ok = a * b > 0
        m[i] = np.where(ok, (w1 + w2) / (w1 / np.where(ok, a, 1) + w2 / np.where(ok, b, 1)), 0)
    m[0], m[-1] = d[0], d[-1]
    i = np.clip(np.searchsorted(xs, q) - 1, 0, len(xs) - 2)
    t = ((q - xs[i]) / h[i])[:, None]
    return (ys[i] * (1 + 2 * t) * (1 - t) ** 2 + m[i] * h[i][:, None] * t * (1 - t) ** 2 + ys[i + 1] * t * t * (3 - 2 * t) + m[i + 1] * h[i][:, None] * t * t * (t - 1))


def round_poly(pts, rad, n=3):
    """2D polygon with round corners: n + 1 points for every corner"""
    out, N = [], len(pts)
    for i in range(N):
        p = Vector(pts[i])
        a, b = Vector(pts[i - 1]) - p, Vector(pts[(i + 1) % N]) - p
        la, lb = a.length or 1e-9, b.length or 1e-9
        a, b = a / la, b / lb
        half = max(math.acos(max(-1, min(1, a.dot(b)))) / 2, 0.05)
        d = min(rad[i] / math.tan(half), la * 0.48, lb * 0.48)
        p0, p1 = p + a * d, p + b * d
        for k in range(n + 1):
            t = k / n
            out.append(p0 * (1 - t) ** 2 + p * 2 * t * (1 - t) + p1 * t * t)
    return out


def loft(rings, cap=True, close=True):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    for a, b in zip(vs, vs[1:]):
        for i in range(len(a) if close else len(a) - 1):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap:
        bm.faces.new(vs[0])
        bm.faces.new(vs[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    return bm


def body(stations, n, look, rad=0.08, skip=None, side=0, seg=3):
    """stations: (x, (y, z) ...) half outline from the bottom to the top; side 0 = mirrored on the middle, else a closed outline moved to that side"""
    xs = [s[0] for s in stations]
    flat = [[c for p in s[1:] for c in p] for s in stations]
    q = np.unique(np.concatenate([np.linspace(min(xs), max(xs), n), xs]))
    rows = pchip(xs, flat, q)
    rings = []
    for x, r in zip(q, rows):
        half = [(r[i], r[i + 1]) for i in range(0, len(r), 2)]
        pts = half + [(-y, z) for y, z in reversed(half)] if side == 0 else [(y * side, z) for y, z in half]
        rr = [rad(x, i % len(half)) if callable(rad) else rad] * len(pts) if not callable(rad) else [rad(x, i if i < len(half) else len(pts) - 1 - i) for i in range(len(pts))]
        rings.append([Vector((x, p[0], p[1])) for p in round_poly(pts, rr, seg)])
    bm = loft(rings)
    if skip:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if skip(f.calc_center_median(), f.normal)], context="FACES")
    return obj(bm, look, recalc=not skip)


def tube(pts, r, look, n=10, cap=True):
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        q = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized().to_track_quat("Z", "Y").to_matrix()
        rr = r[i] if isinstance(r, (list, tuple)) else r
        rings.append([p + q @ Vector((rr * math.cos(2 * math.pi * k / n), rr * math.sin(2 * math.pi * k / n), 0)) for k in range(n)])
    return obj(loft(rings, cap), look)


def box(c, size, look, bevel=0.15, turn=None, seg=1):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    inv = turn.transposed() if turn else Matrix.Identity(3)
    bm.transform(Matrix.Translation(c) @ (turn.to_4x4() if turn else Matrix()) @ Matrix.Diagonal((*size, 1)))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(size) * bevel, segments=seg, affect="EDGES", profile=0.6)
    bm.normal_update()
    for f in bm.faces:
        f.material_index = int(max(map(abs, (inv @ f.normal))) < 0.995)
    return obj(bm, look)


def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis)


def lathe(profile, look, at=(0, 0, 0), axis="X", n=20, cap=True):
    """profile: (way along the axis, radius)"""
    at = Vector(at)
    rings = []
    for a, r in profile:
        ring = []
        for k in range(n):
            c, s = r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)
            ring.append(at + Vector({"X": (a, c, s), "Y": (c, a, s), "Z": (c, s, a)}[axis]))
        rings.append(ring)
    return obj(loft(rings, cap), look)


def ball(c, r, look, sub=2, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    bm.transform(Matrix.Translation(c) @ Matrix.Diagonal((*scale, 1)))
    return obj(bm, look, 60)


def plate(outline, th, look, place, bevel=0.18):
    n = len(outline)
    bm = bmesh.new()
    a, b = [bm.verts.new(place(u, v, -th / 2)) for u, v in outline], [bm.verts.new(place(u, v, th / 2)) for u, v in outline]
    bm.faces.new(a)
    bm.faces.new(b)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=th * bevel, segments=1, affect="EDGES")
    return obj(bm, look, 30)


def wing(sections, look, m=9, sharp=30):
    """sections: (leading edge point, chord, thickness in metres, up direction); trailing edge lies chord behind in -X"""
    rings = []
    for le, ch, th, up in sections:
        le, up = Vector(le), Vector(up)
        ring = []
        for s in (1, -1):
            for k in range(m + 1) if s == 1 else range(m - 1, 0, -1):
                u = 0.5 * (1 - math.cos(math.pi * k / m))
                t = 5 * th * (0.2969 * math.sqrt(u) - 0.126 * u - 0.3516 * u * u + 0.2843 * u ** 3 - 0.0986 * u ** 4)
                ring.append(le + Vector((-u * ch, 0, 0)) + up * (s * max(t, 0.004)))
        rings.append(ring)
    return obj(loft(rings), look, sharp)


def both(make):
    """the same on both sides: make(+1) left, make(-1) right"""
    for s in (1, -1):
        make(s)


# ================================================================== airframe
part("Airframe")
COCKPIT = (1.22, 4.05)
MAIN = [      # x, then bottom, lower side, upper side, top: (y, z)
    (4.72, (0.16, -0.60), (0.29, -0.44), (0.30, -0.06), (0.18, 0.08)),
    (4.45, (0.24, -0.74), (0.39, -0.52), (0.42, 0.00), (0.30, 0.17)),
    (4.05, (0.29, -0.87), (0.45, -0.58), (0.49, 0.08), (0.42, 0.25)),
    (2.70, (0.36, -1.03), (0.50, -0.66), (0.54, 0.16), (0.49, 0.36)),
    (1.22, (0.40, -1.06), (0.54, -0.70), (0.57, 0.30), (0.51, 0.54)),
    (0.00, (0.42, -1.06), (0.57, -0.70), (0.60, 0.34), (0.50, 0.62)),
    (-1.50, (0.40, -0.97), (0.55, -0.62), (0.57, 0.34), (0.45, 0.62)),
    (-2.80, (0.30, -0.70), (0.42, -0.43), (0.43, 0.32), (0.31, 0.58)),
    (-4.20, (0.21, -0.38), (0.31, -0.18), (0.32, 0.32), (0.21, 0.53)),
    (-6.20, (0.16, -0.10), (0.24, 0.04), (0.25, 0.36), (0.16, 0.50)),
    (-8.30, (0.12, 0.10), (0.18, 0.20), (0.18, 0.42), (0.12, 0.52)),
    (-9.30, (0.07, 0.15), (0.11, 0.23), (0.11, 0.41), (0.07, 0.49)),
    (-9.72, (0.02, 0.26), (0.035, 0.29), (0.035, 0.37), (0.02, 0.40))]
body(MAIN, 30, "Paint", lambda x, i: (0.16, 0.14, 0.12, 0.07)[i] * (1 if x > -3 else 0.8),
     skip=lambda c, n: COCKPIT[0] < c.x < COCKPIT[1] and n.z > 0.9 and c.z > 0.1)
# electronics bays along both sides, the broad cheeks of the later Apaches
for s in (1, -1):
    body([(4.66, (0.24, -0.57), (0.30, -0.54), (0.305, -0.42), (0.24, -0.38)),
          (4.52, (0.28, -0.66), (0.42, -0.60), (0.43, -0.36), (0.30, -0.27)),
          (4.30, (0.30, -0.76), (0.60, -0.685), (0.615, -0.335), (0.385, -0.165)),
          (4.05, (0.30, -0.84), (0.72, -0.76), (0.74, -0.32), (0.45, -0.10)),
          (3.60, (0.33, -0.92), (0.90, -0.80), (0.93, -0.32), (0.48, -0.05)),
          (1.20, (0.33, -0.96), (0.94, -0.84), (0.97, -0.32), (0.52, -0.02)),
          (0.35, (0.30, -0.96), (0.88, -0.82), (0.90, -0.34), (0.45, -0.05)),
          (-0.90, (0.30, -0.90), (0.62, -0.74), (0.62, -0.40), (0.45, -0.18))],
         12, lambda c, n: "Walk" if n.z > 0.5 and c.x > 1.0 else "Paint", lambda x, i: (0.1, 0.10, 0.09, 0.06)[i], side=s, seg=2)
# the housing of rotor mast and gearbox behind the canopy
HOUSE = lambda c, n: "Black" if n.x > 0.9 and c.x > 1.3 else "Paint"
body([(1.34, (0.50, 0.30), (0.50, 0.60), (0.36, 1.16), (0.18, 1.24)),
      (0.90, (0.50, 0.30), (0.52, 0.66), (0.39, 1.22), (0.20, 1.32)),
      (0.00, (0.50, 0.30), (0.54, 0.70), (0.42, 1.26), (0.22, 1.40)),
      (-1.20, (0.50, 0.30), (0.52, 0.66), (0.38, 1.16), (0.20, 1.28)),
      (-2.40, (0.36, 0.30), (0.42, 0.56), (0.28, 0.86), (0.14, 0.94)),
      (-3.70, (0.16, 0.30), (0.20, 0.44), (0.14, 0.60), (0.07, 0.64))], 14, HOUSE, lambda x, i: (0.05, 0.1, 0.12, 0.1)[i])
# on top of it: the step around the mast, with grilles and a cooler, and the deck behind it
body([(0.74, (0.10, 1.10), (0.24, 1.14), (0.22, 1.36), (0.10, 1.39)), (0.55, (0.20, 1.10), (0.335, 1.16), (0.30, 1.47), (0.18, 1.51)), (-0.45, (0.20, 1.10), (0.335, 1.16), (0.30, 1.47), (0.18, 1.51)), (-0.95, (0.16, 1.06), (0.27, 1.10), (0.22, 1.33), (0.12, 1.36))], 5, "Paint", 0.035, seg=2)
for s in (1, -1):
    box((0.02, 0.322 * s, 1.315), (0.56, 0.02, 0.16), "Hole", 0.1, rot("X", 6 * s))
    for k in range(7):
        box((-0.22 + 0.08 * k, 0.330 * s, 1.315), (0.055, 0.016, 0.15), "Paint", 0.2, rot("X", 6 * s) @ rot("Z", 24 * s))
    box((-1.62, 0.35 * s, 0.975), (0.62, 0.02, 0.20), "Hole", 0.1, rot("X", 30 * s))      # grilles of the gearbox bay
    for k in range(6):
        box((-1.87 + 0.10 * k, 0.357 * s, 0.980), (0.072, 0.016, 0.19), "Paint", 0.2, rot("X", 30 * s) @ rot("Z", 20 * s))
box((-2.05, 0, 1.09), (0.34, 0.24, 0.10), "Paint", 0.35, rot("Y", -19), seg=2)
box((-2.225, 0, 1.03), (0.03, 0.18, 0.06), "Hole", 0.1, rot("Y", -19))
# engines: round intake with a hub in it, nacelle, three flat exhaust ducts that lead the hot gas out and up
for s in (1, -1):
    Y, Z = 0.93 * s, 0.70
    secs = [(0.70, 0.305, 0.325), (0.62, 0.325, 0.345), (0.40, 0.36, 0.38), (-0.60, 0.38, 0.40), (-1.50, 0.37, 0.38), (-2.05, 0.33, 0.33)]
    rings = []
    for x, a, b in [(0.30, 0.215, 0.235), (0.55, 0.215, 0.235), (0.68, 0.222, 0.242), (0.735, 0.240, 0.260), (0.752, 0.262, 0.282), (0.740, 0.286, 0.306)] + secs:
        sq = [Vector((x, Y + p[0], Z + p[1])) for p in round_poly([(a, -b), (a, b), (-a, b), (-a, -b)], [min(a, b) * (0.80 if x > 0.58 else 0.46 if x < 0.0 or a > 0.33 else 0.80)] * 4, 5)]
        rings.append(sq)
    obj(loft(rings), lambda c, n, Y=Y, Z=Z: "Hole" if 0.29 < c.x < 0.31 and n.x > 0.9 else "Black" if c.x > 0.29 and (c - Vector((c.x, Y, Z))).dot(n) < 0 else "Paint")
    lathe([(0.31, 0.095), (0.44, 0.088), (0.52, 0.060), (0.56, 0.0)], "Black", (0, Y, Z), n=16)
    for k in range(13):      # blades of the fan
        a = 2 * math.pi * k / 13
        m = Matrix((Vector((1, 0, 0)), Vector((0, math.cos(a), math.sin(a))), Vector((0, -math.sin(a), math.cos(a))))).transposed()
        box(Vector((0.40, Y + 0.148 * math.cos(a), Z + 0.148 * math.sin(a))), (0.060, 0.125, 0.006), "Metal", 0.1, m @ rot("Y", 35))
    box((-0.75, 0.55 * s, 0.66), (2.2, 0.24, 0.42), "Paint", 0.2)      # root of the engine
    # the nacelle narrows behind the turbine; three open ducts of sheet metal come out of it, each a little smaller
    body([(-1.70, (0.60, 0.36), (1.27, 0.40), (1.27, 1.00), (0.55, 1.06)), (-2.05, (0.55, 0.38), (1.16, 0.43), (1.14, 0.98), (0.50, 1.03)), (-2.55, (0.42, 0.40), (0.88, 0.46), (0.86, 0.90), (0.38, 0.95)), (-3.05, (0.30, 0.42), (0.56, 0.48), (0.54, 0.76), (0.26, 0.80)),
          (-3.45, (0.24, 0.46), (0.36, 0.50), (0.35, 0.62), (0.20, 0.66))], 7, lambda c, n: "Hot" if c.x < -1.95 and c.x > -3.0 and abs(c.y) > 0.5 else "Paint", 0.09, side=s, seg=2)
    for k, x in enumerate((-1.98, -2.33, -2.66)):
        R = (rot("Z", (38 + 4 * k) * s) @ rot("X", 16 * s)).to_4x4()
        R.translation = Vector((x, (0.98 - 0.13 * k) * s, 0.725 - 0.02 * k))
        w, h = 0.155 - 0.012 * k, 0.225 - 0.022 * k
        rings = []
        for out, g in ((-0.20, 0.0), (0.10, 0.0), (0.25, 0.012), (0.262, 0.010), (0.262, -0.008), (0.245, -0.014), (0.02, -0.022)):
            rings.append([R @ Vector((p[0], out * s, p[1])) for p in round_poly([(w + g, -h - g), (w + g, h + g), (-w - g, h + g), (-w - g, -h - g)], [0.05] * 4, 3)])
        bm = loft(rings[:5], cap=False)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mid = R @ Vector((0, 0, 0))
        side = lambda f, sign: (f.calc_center_median() - mid - (R.to_3x3() @ Vector((0, 1, 0))) * (f.calc_center_median() - mid).dot(R.to_3x3() @ Vector((0, 1, 0)))).dot(f.normal) * sign
        bm.normal_update()
        if sum(side(f, 1) * f.calc_area() for f in bm.faces) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        obj(bm, "Hot", recalc=False)
        bm = loft(rings[4:], cap=False)
        bm.faces.new([bm.verts.new(p) for p in rings[-1]])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        if sum(side(f, -1) * f.calc_area() for f in bm.faces) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        depth = R.to_3x3() @ Vector((0, s, 0))
        obj(bm, lambda c, n: "Hole" if (c - mid).dot(depth) < 0.03 else "Hot", recalc=False)
        for j in (-1.5, -0.5, 0.5, 1.5):      # vanes in the mouth
            box(R @ Vector((0, 0.15 * s, h * 0.42 * j)), (w * 1.9, 0.13, 0.010), "Hot", 0.2, R.to_3x3())
    # ring at the intake, straps of the cowling, latches
    for x in (0.02, -1.02):
        for j in (-1, 0, 1):
            box((x, 1.312 * s, 0.70 + 0.16 * j), (0.062, 0.010, 0.030), "Pod", 0.3)
            box((x, 1.3175 * s, 0.70 + 0.16 * j), (0.030, 0.004, 0.007), "Hole", 0.1)
    # grille, drain, handles
    for k in range(5):
        box((-0.15 - 0.085 * k, (1.312 + 0.004 * k) * s, 0.86), (0.060, 0.012, 0.15), "Paint", 0.2, rot("Z", 24 * s))
    box((-0.32, 1.302 * s, 0.86), (0.46, 0.034, 0.19), "Hole", 0.1)
    tube([(0.1, 1.05 * s, 0.34), (0.05, 1.08 * s, 0.24), (-0.1, 1.08 * s, 0.22)], 0.018, "Metal", 6)
# canopy frame: bars along the edges of the flat panes
SILL_F, SILL_M, SILL_R = (4.05, 0.42, 0.25), (2.70, 0.49, 0.36), (1.22, 0.51, 0.54)
G_TOP, G_END = (3.52, 0.29, 0.84), (2.72, 0.33, 0.93)
P_TOP, P_END = (2.28, 0.29, 1.25), (1.26, 0.34, 1.26)
mir = lambda p: (p[0], -p[1], p[2])
def bar(a, b, r=0.026):
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    q = Matrix((d, d.cross(Vector((0, 0, 1))).normalized(), d.cross(d.cross(Vector((0, 0, 1)))).normalized())).transposed()
    m = (a + b) / 2
    inside = Vector((m.x, 0, 0.45 if m.x > 2.7 else 0.75))      # frames are black where the crew sees them
    box(m, ((b - a).length - r * 0.6, r * 2.1, r * 1.5), lambda c, n: "Black" if n.dot(inside - c) > 0.02 else "Paint", 0.32, q, seg=2)
for s in (1, -1):
    f = (lambda p: p) if s == 1 else mir
    for a, b in ((SILL_F, G_TOP), (G_TOP, G_END), (SILL_F, SILL_M), (SILL_M, SILL_R), (SILL_M, G_END), (G_END, P_TOP), (P_TOP, P_END), (P_END, SILL_R)):
        bar(f(a), f(b), 0.027)
    bar(f((3.30, 0.452, 0.315)), f((3.15, 0.307, 0.88)), 0.018)      # the small post in the front door
    for x, z in ((3.0, 0.30), (1.9, 0.43)):      # handles and hinges of the doors
        box((x, 0.535 * s, z), (0.14, 0.02, 0.03), "Black", 0.3)
for a in (SILL_F, G_TOP, G_END, P_TOP, P_END):
    bar(mir(a), a, 0.027)
for p in (SILL_F, SILL_M, SILL_R, G_TOP, G_END, P_TOP, P_END):      # welded corners
    for q in (p, mir(p)):
        ball(q, 0.029, lambda c, n, q=q: "Black" if n.dot(Vector((q[0], 0, 0.45 if q[0] > 2.9 else 0.75)) - Vector(q)) > 0 else "Paint", 2)
def wiper(a, b, r):
    tube([a, b], 0.009, "Black", 6)
    d = (Vector(b) - Vector(a)).normalized()
    tube([Vector(b) - d * r, Vector(b) + d * 0.06], 0.014, "Black", 4)
wiper((4.07, 0.30, 0.28), (3.78, 0.315, 0.59), 0.26)      # parked at the side, out of the view
wiper((2.74, 0.24, 0.97), (2.46, 0.235, 1.15), 0.20)
# the nose: collar of the sight, fairing above it
lathe([(4.70, 0.27), (4.80, 0.25), (4.86, 0.20)], "Black", (0, 0, -0.28), n=18)
body([(4.05, (0.02, 0.10), (0.20, 0.16), (0.20, 0.27), (0.08, 0.31)), (4.55, (0.02, -0.06), (0.16, 0.0), (0.16, 0.15), (0.07, 0.20)), (4.86, (0.02, -0.02), (0.09, 0.02), (0.09, 0.09), (0.04, 0.12))],
     5, "Paint", lambda x, i: 0.04, seg=2)
# stub wings with pylons
W = -0.28
for s in (1, -1):
    wing([((W + 0.62, 0.50 * s, -0.36), 1.15, 0.20, (0, 0, 1)), ((W + 0.52, 2.50 * s, -0.42), 0.92, 0.15, (0, 0, 1)), ((W + 0.48, 2.57 * s, -0.42), 0.86, 0.138, (0, 0, 1)), ((W + 0.43, 2.625 * s, -0.42), 0.77, 0.112, (0, 0, 1)), ((W + 0.34, 2.665 * s, -0.42), 0.62, 0.075, (0, 0, 1)), ((W + 0.24, 2.680 * s, -0.42), 0.44, 0.035, (0, 0, 1))], lambda c, n: "Walk" if n.z > 0.7 and abs(c.y) < 1.4 and -0.6 < c.x < 0.1 else "Paint")
    body([(0.60, (0.50, -0.40), (0.70, -0.380), (0.70, -0.355), (0.50, -0.30)), (0.30, (0.50, -0.50), (1.10, -0.440), (1.16, -0.300), (0.50, -0.06)), (-0.45, (0.50, -0.50), (1.08, -0.440), (1.12, -0.300), (0.50, -0.05)), (-1.25, (0.40, -0.42), (0.58, -0.385), (0.58, -0.350), (0.40, -0.25))], 13, "Paint", 0.05, side=s, seg=4)      # root of the wing
    for y in (RAIL[1], POD[1]):
        body([(0.34, (0.03, -0.60), (0.055, -0.58), (0.055, -0.42), (0.03, -0.40)), (0.10, (0.05, -0.66), (0.075, -0.64), (0.075, -0.42), (0.05, -0.40)), (-0.55, (0.05, -0.66), (0.075, -0.64), (0.075, -0.42), (0.05, -0.40)), (-0.75, (0.02, -0.60), (0.04, -0.58), (0.04, -0.42), (0.02, -0.40))],
             5, lambda c, n: "Black" if c.z > -0.425 else "Pod", 0.02, seg=2)
        o = current[-1]
        o.data.transform(Matrix.Translation((0, y * s, 0)))
        for dx in (0.16, -0.50):      # braces that hold the load steady
            for j in (-1, 1):
                tube([(dx, y * s + 0.05 * j, -0.60), (dx, y * s + 0.125 * j, -0.665)], 0.016, "Metal", 6)
                lathe([(-0.018, 0.026), (0.018, 0.026)], "Black", (dx, y * s + 0.125 * j, -0.675), "Z", 10)
        for dx in (0.0, -0.34):
            lathe([(-0.080, 0.018), (0.080, 0.018)], "Metal", (dx, y * s, -0.53), "Y", 8)
    box((W + 0.14, 2.66 * s, -0.42), (0.17, 0.05, 0.085), "Black", 0.3, seg=2)
    ball((W + 0.15, 2.69 * s, -0.42), 0.032, "Red" if s == 1 else "Green", 3, (1.8, 0.75, 0.9))
    box((W - 0.26, 2.645 * s, -0.42), (0.26, 0.05, 0.05), "Black", 0.3)      # strip light for flying side by side
    box((W - 0.26, 2.668 * s, -0.42), (0.22, 0.012, 0.022), "White", 0.3)
    # rack for four missiles
    x, y, z = RAIL[0], RAIL[1] * s, RAIL[2]
    box((x, y, -0.72), (1.10, 0.10, 0.14), "Black", 0.2)
    for dx in (0.42, -0.42):
        box((x + dx, y, z), (0.07, 0.075, 0.52), "Black", 0.2)
        for dz in (0.14, -0.20):
            box((x + dx, y, z + dz + 0.10), (0.07, 0.46, 0.04), "Black", 0.2)
    for dy in (-1, 1):
        for dz in (0.14, -0.20):
            box((x, y + dy * 0.19, z + dz + 0.085), (1.35, 0.06, 0.035), "Black", 0.2)
    # rocket pod: nineteen tubes
    x, y, z = POD[0], POD[1] * s, POD[2]
    lathe([(0.84, 0.190), (0.86, 0.205), (0.80, 0.212), (-0.70, 0.212), (-0.80, 0.200), (-0.835, 0.200), (-0.835, 0.186), (-0.82, 0.184)], lambda c, n: "Black" if abs(n.x) > 0.8 or c.x < x - 0.80 else "Pod", (x, y, z), n=22)
    holes = [(0, 0)] + [(0.075 * math.cos(k * math.pi / 3), 0.075 * math.sin(k * math.pi / 3)) for k in range(6)] + [(0.148 * math.cos((k + 0.5) * math.pi / 6), 0.148 * math.sin((k + 0.5) * math.pi / 6)) for k in range(12)]
    for a, b in holes:
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=True, radius=0.030, segments=8)
        bm.transform(Matrix.Translation((x + 0.843, y + a, z + b)) @ rot("Y", 90).to_4x4())
        obj(bm, "Hole", recalc=False)
        bm = bmesh.new()      # and where the fire goes out behind
        bmesh.ops.create_circle(bm, cap_ends=True, radius=0.029, segments=8)
        bm.transform(Matrix.Translation((x - 0.823, y + a, z + b)) @ rot("Y", -90).to_4x4())
        obj(bm, "Hole", recalc=False)
        lathe([(0.0, 0.024), (0.03, 0.018), (0.05, 0.0)], "Seeker", (x + 0.835, y + a, z + b), n=6)
    for dx in (0.3, -0.3):
        box((x + dx, y, -0.64), (0.06, 0.06, 0.08), "Metal", 0.2)
# fin, fixed part
wing([((-7.75, 0, 0.30), 1.75, 0.20, (0, 1, 0)), ((-8.10, 0, 0.60), 1.52, 0.19, (0, 1, 0)), ((-8.95, 0, 2.28), 0.98, 0.13, (0, 1, 0)), ((-9.06, 0, 2.36), 0.82, 0.06, (0, 1, 0))], "Paint")
wing([((-8.20, 0, 0.32), 1.35, 0.17, (0, 1, 0)), ((-8.75, 0, -0.30), 0.85, 0.12, (0, 1, 0))], "Paint")
lathe([(-0.02, 0.19), (0.0, 0.19), (0.18, 0.18), (0.34, 0.14), (0.52, 0.11), (0.60, 0.075)], "Paint", (TAIL_HUB[0], 0.02, TAIL_HUB[2]), "Y", 20)
lathe([(0.10, 0.200), (0.13, 0.200)], "Metal", (TAIL_HUB[0], 0.02, TAIL_HUB[2]), "Y", 20)
body([(-7.35, (0.05, 0.42), (0.10, 0.46), (0.06, 0.58), (0.02, 0.62)), (-7.9, (0.12, 0.36), (0.19, 0.42), (0.13, 0.72), (0.05, 0.92)), (-8.6, (0.13, 0.34), (0.20, 0.42), (0.14, 0.78), (0.06, 1.02)), (-9.25, (0.08, 0.36), (0.13, 0.42), (0.08, 0.70), (0.03, 0.86))], 8, "Paint", 0.05, seg=3)      # root of the fin
for s in (1, -1):      # bearing of the stabilator
    lathe([(0.0, 0.10), (0.10, 0.10), (0.13, 0.07)] if s > 0 else [(-0.13, 0.07), (-0.10, 0.10), (0.0, 0.10)], "Metal", (STAB[0], 0.12 * s, STAB[2]), "Y", 16)
    for k in range(3):
        box((-8.25 - 0.17 * k, (0.150 - 0.004 * k) * s, 0.70), (0.10, 0.03, 0.05), "Hole", 0.2)
ball((-8.15, 0, 0.16), 0.17, "Paint", 3, (1.7, 0.85, 0.7))
ball((-9.98, 0, 2.20), 0.045, "White", 2, (1.5, 0.8, 0.8))
lathe([(-0.01, 0.046), (0.018, 0.046), (0.024, 0.038)], "Metal", (-9.40, 0, 2.375), "Z", 14)
ball((-9.40, 0, 2.400), 0.034, "Red", 3, (1, 1, 1.05))
# shaft cover on the tail boom, ending in the fin
body([(-3.3, (0.04, 0.45), (0.10, 0.50), (0.09, 0.62), (0.04, 0.66)), (-6.0, (0.04, 0.42), (0.09, 0.47), (0.08, 0.60), (0.04, 0.63)), (-8.2, (0.04, 0.42), (0.08, 0.47), (0.07, 0.59), (0.03, 0.62))], 8, "Paint", 0.04, seg=2)
# tail wheel leg
tube([(-9.02, 0, -0.10), (-9.18, 0, -0.62), (-9.40, 0, -1.02)], [0.065, 0.055, 0.045], "Paint", 10)
tube([(-8.70, 0, -0.10), (-9.28, 0, -0.84)], 0.030, "Metal", 8)
for s in (1, -1):
    box((-9.43, 0.095 * s, -1.14), (0.07, 0.03, 0.34), "Paint", 0.2)
box((-9.42, 0, -0.98), (0.10, 0.22, 0.07), "Paint", 0.2)
# main legs: trailing arm, shock
for s in (1, -1):
    tube([(1.80, 0.52 * s, -0.96), (1.62, 0.80 * s, -1.16), (1.10, 0.86 * s, -1.60)], [0.085, 0.080, 0.060], "Paint", 10)
    tube([(1.24, 0.60 * s, -0.86), (1.20, 0.76 * s, -1.24)], 0.060, "Paint", 10)
    tube([(1.20, 0.76 * s, -1.24), (1.16, 0.84 * s, -1.50)], 0.040, "Metal", 10)
    tube([(MAIN_WHEEL[0], 0.82 * s, MAIN_WHEEL[2]), (MAIN_WHEEL[0], 1.13 * s, MAIN_WHEEL[2])], 0.05, "Metal", 10)
    box((1.92, 0.58 * s, -1.02), (0.44, 0.24, 0.16), "Paint", 0.3)
    tube([(1.70, 0.80 * s, -1.05), (1.50, 0.91 * s, -1.20), (1.18, 0.945 * s, -1.50), (1.08, 0.945 * s, -1.58)], 0.011, "Black", 6)      # brake line
    for t in (0.3, 0.7):
        lathe([(-0.02, 0.078), (0.02, 0.078)], "Black", (1.62 - 0.52 * t, (0.80 + 0.06 * t) * s, -1.16 - 0.44 * t), "X", 12)
    lathe([(-0.02, 0.13), (0.02, 0.13)], "Metal", (MAIN_WHEEL[0], 0.90 * s, MAIN_WHEEL[2]), "Y", 20)      # brake disc
    tube([(1.55, 0.72 * s, -1.16), (1.45, 0.98 * s, -1.20), (1.35, 1.00 * s, -1.20)], 0.018, "Black", 6)      # step
    box((1.55, 0.715 * s, -1.155), (0.12, 0.05, 0.10), "Metal", 0.25)
# small things that make it a machine
for s in (1, -1):
    tube([(0.95, 0.44 * s, 1.16), (0.95, 0.62 * s, 1.34), (1.00, 0.62 * s, 1.36)], 0.014, "Black", 6)            # air data masts
    tube([(1.00, 0.62 * s, 1.36), (1.24, 0.62 * s, 1.37)], [0.018, 0.010], "Metal", 6)
    for x in (3.45, 2.1):
        tube([(x, 0.965 * s, -0.52), (x + 0.02, 1.00 * s, -0.55), (x + 0.14, 1.00 * s, -0.55), (x + 0.16, 0.965 * s, -0.52)], 0.010, "Black", 5)
    box((-3.2, 0.44 * s, 0.05), (0.34, 0.05, 0.26), "Black", 0.1)                                                 # flare box
    for a in range(5):
        for b in range(3):
            box((-3.33 + 0.065 * a, 0.465 * s, -0.03 + 0.08 * b), (0.045, 0.02, 0.055), "Metal", 0.2)
    for k, (x, y, z) in enumerate(((4.42, 0.42, 0.10), (-2.95, 0.41, 0.42))):                                     # missile warners
        lathe([(0, 0.07), (0.05, 0.065), (0.07, 0.04)], "Lens" if 0 else "Black", (x, y * s, z), "Y" , 10)
        if s < 0:
            current[-1].data.transform(Matrix.Translation((0, 2 * y * s, 0)) @ Matrix.Diagonal((1, -1, 1, 1)))
            current[-1].data.flip_normals()
    tube([(-4.4, 0.28 * s, -0.06), (-4.4, 0.40 * s, -0.07), (-6.6, 0.33 * s, 0.065), (-6.6, 0.22 * s, 0.07)], 0.010, "Pod", 5)      # long wire antenna
plate([(0, 0), (-0.28, 0), (-0.34, -0.30), (-0.20, -0.30)], 0.03, "Paint", lambda u, v, w: Vector((-3.6 + u, w, -0.50 + v)))
plate([(0, 0), (-0.26, 0), (-0.34, 0.26), (-0.22, 0.26)], 0.03, "Paint", lambda u, v, w: Vector((-5.0 + u, w, 0.60 + v)))
plate([(0.0, 0.0), (-0.26, 0.0), (0.02, 0.17)], 0.014, "Black", lambda u, v, w: Vector((3.05 + u, w, 0.90 + v)))      # wire cutter
lathe([(0, 0.10), (-0.05, 0.10), (-0.08, 0.06)], "Black", (-1.6, 0, -0.95), "Z", 14)
ball((0.35, 0, -1.07), 0.05, "Red", 2, (1, 1, 0.7))
box((1.90, 0, -1.09), (0.9, 0.34, 0.10), "Paint", 0.3)
# ammunition chute to the gun
box((2.95, 0, -1.02), (0.62, 0.52, 0.14), "Paint", 0.3)

# ================================================================== glass
part("Glass")
def pane(a, b, c, d, bulge=0.02, inset=0.012):
    """a b c d around; a little round, so that the sky moves over it"""
    a, b, c, d = map(Vector, (a, b, c, d))
    N = (b - a).cross(d - a).normalized()
    mid = (a + b + c + d) / 4
    if N.dot(mid - Vector((mid.x, 0, 0.2))) < 0:
        N = -N
    bm = bmesh.new()
    G = 6
    vs = [[bm.verts.new((a * (1 - u / G) + b * (u / G)) * (1 - v / G) + (d * (1 - u / G) + c * (u / G)) * (v / G) + N * (bulge * 16 * (u / G) * (1 - u / G) * (v / G) * (1 - v / G))) for u in range(G + 1)] for v in range(G + 1)]
    for v in range(G):
        for u in range(G):
            bm.faces.new((vs[v][u], vs[v][u + 1], vs[v + 1][u + 1], vs[v + 1][u]))
    bm.normal_update()
    if next(iter(bm.faces)).normal.dot(N) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    obj(bm, "Visor", 80, recalc=False)
pane(SILL_F, mir(SILL_F), mir(G_TOP), G_TOP)
pane(G_TOP, mir(G_TOP), mir(G_END), G_END)
pane(G_END, mir(G_END), mir(P_TOP), P_TOP)
pane(P_TOP, mir(P_TOP), mir(P_END), P_END)
for s in (1, -1):
    f = (lambda p: p) if s == 1 else mir
    pane(f(SILL_F), f(SILL_M), f(G_END), f(G_TOP), 0.05)
    pane(f(SILL_M), f(SILL_R), f(P_END), f(P_TOP), 0.05)
    pane(f(SILL_M), f(P_TOP), f(tuple((a * 0.5 + b * 0.5) for a, b in zip(G_END, P_TOP))), f(G_END), 0.0)

# ================================================================== rotor
part("Hub")
lathe([(-0.90, 0.17), (-0.40, 0.15), (-0.34, 0.20), (-0.22, 0.20), (-0.16, 0.13), (0.02, 0.12)], "Black", HUB, "Z", 18)
lathe([(-0.30, 0.34), (-0.25, 0.38), (-0.20, 0.34)], "Black", HUB, "Z", 20)      # swash plate
lathe([(-0.10, 0.28), (-0.06, 0.32), (0.06, 0.32), (0.10, 0.28)], "Metal", HUB, "Z", 20)
for k in range(4):
    R = Matrix.Translation(HUB) @ rot("Z", 90 * k).to_4x4()
    first = len(current)
    box((0.42, 0, 0), (0.44, 0.26, 0.14), "Black", 0.25)
    box((0.66, 0, 0), (0.18, 0.18, 0.20), "Metal", 0.2)
    tube([(0.34, 0.24, -0.25), (0.56, 0.24, -0.02)], 0.020, "Metal", 6)
    box((0.58, 0.16, -0.01), (0.09, 0.20, 0.05), "Metal", 0.2)
    tube([(0.50, -0.17, 0.02), (0.84, -0.13, 0.01)], 0.038, "Black", 8)
    tube([(0.50, -0.17, 0.02), (0.60, -0.157, 0.017)], 0.047, "Metal", 10)
    box((0.20, 0, 0.115), (0.34, 0.20, 0.03), "Metal", 0.3)
    for j in (-1, 1):      # bolts of the blade
        lathe([(-0.125, 0.030), (-0.115, 0.036), (0.115, 0.036), (0.125, 0.030)], "Metal", (0.66, 0.045 * j, 0), "Z", 10)
    tube([(0.30, 0.20, -0.25), (0.30, 0.20, -0.10)], 0.032, "Metal", 8)
    box((0.30, 0.13, -0.245), (0.09, 0.18, 0.05), "Black", 0.25)
    for o in current[first:]:
        o.data.transform(R)
part("Radome")      # stands still on top of the turning mast
lathe([(0.10, 0.13), (0.24, 0.13), (0.25, 0.25), (0.29, 0.26), (0.30, 0.34), (0.34, 0.50), (0.41, 0.600), (0.475, 0.632), (0.480, 0.645), (0.625, 0.645), (0.630, 0.632), (0.70, 0.605), (0.80, 0.50), (0.87, 0.33), (0.90, 0.16), (0.905, 0.0)], lambda c, n: "Metal" if c.z < HUB[2] + 0.295 else "Pod" if HUB[2] + 0.476 < c.z < HUB[2] + 0.628 and abs(n.z) < 0.3 else "Paint", HUB, "Z", 64)
for k in range(8):
    a = math.pi * (k + 0.5) / 4
    box((HUB[0] + 0.215 * math.cos(a), HUB[1] + 0.215 * math.sin(a), HUB[2] + 0.245), (0.03, 0.03, 0.03), "Black", 0.2, rot("Z", math.degrees(a)))


def blade(length, chord, root, tip, droop, twist, look, n=11):
    rings = []
    M = 6
    for i in range(n):
        t = i / (n - 1)
        r = root + (length - root) * t
        c = chord * (0.55 + 0.45 * min(1, t * 9)) * (1 if t < 0.94 else 1 - (t - 0.94) / 0.06 * 0.45)
        sweep = 0 if t < 0.90 else -(t - 0.90) / 0.10 * tip
        a = math.radians(twist * (0.35 - t))
        ring = []
        for s in (1, -1):
            for k in range(M + 1) if s == 1 else range(M - 1, 0, -1):
                u = 0.5 * (1 - math.cos(math.pi * k / M))
                th = 5 * 0.11 * c * (0.2969 * math.sqrt(u) - 0.126 * u - 0.3516 * u * u + 0.2843 * u ** 3 - 0.0986 * u ** 4)
                yy, zz = (0.28 - u) * c + sweep, s * max(th, 0.003)
                ring.append(Vector((r, yy * math.cos(a) - zz * math.sin(a), yy * math.sin(a) + zz * math.cos(a) - droop * t * t)))
        rings.append(ring)
    return obj(loft(rings), look, 50)


part("Blade")      # lies along +X; the rotor turns anticlockwise seen from above, so the leading edge is +Y
blade(7.315, 0.53, 0.68, 0.22, 0.20, 9, "Blade")
body([(0.70, (0.085, -0.050), (0.10, -0.04), (0.10, 0.04), (0.085, 0.050)), (0.95, (0.10, -0.045), (0.13, -0.035), (0.13, 0.035), (0.10, 0.045)), (1.32, (0.13, -0.022), (0.17, -0.016), (0.17, 0.022), (0.13, 0.030))], 4, "Black", 0.015, seg=2)      # cuff
current[-1].data.transform(Matrix.Translation((0, 0.005, 0.0)))
part("TailRotor")      # in the plane x z around the origin, hub towards +Y; two crossed pairs, 55 degrees apart like the real one
lathe([(-0.14, 0.07), (0.02, 0.09), (0.10, 0.09), (0.14, 0.05)], "Metal", (0, 0, 0), "Y", 14)
for k, a in enumerate((0, 180, 55, 235)):
    y = 0.0 if k < 2 else 0.09
    o = blade(1.395, 0.25, 0.10, 0.0, 0.0, 6, "Blade", 6)
    o.data.transform(Matrix.Translation((0, y, 0)) @ rot("Y", a).to_4x4() @ rot("X", 78).to_4x4())
def disc(r0, r1, cone, axis):
    """a flat ring for the blur of the turning blades; UV: u = around, v = from the hub to the tip"""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    N, K = 48, 4
    for i in range(N):
        for k in range(K):
            pts = []
            for a, t in ((i, k / K), (i + 1, k / K), (i + 1, (k + 1) / K), (i, (k + 1) / K)):
                r, w = r0 + (r1 - r0) * t, 2 * math.pi * a / N
                c, s, z = r * math.cos(w), r * math.sin(w), cone * t * t
                pts.append(((c, s, z) if axis == "Z" else (c, z, s), (a / N, t), (c / r1 * 0.5 + 0.5, s / r1 * 0.5 + 0.5)))
            f = bm.faces.new([bm.verts.new(p[0]) for p in pts])
            f.smooth = True
            for l, p in zip(f.loops, pts):
                l[uv].uv = p[2]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new("disc")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("disc", me)
    bpy.context.collection.objects.link(o)
    current.append(o)
part("RotorBlur")
disc(0.6, 7.30, 0.0, "Z")
part("TailBlur")
disc(0.12, 1.40, 0.0, "Y")

# ================================================================== things that move
part("Stabilator")      # origin = its hinge
for s in (1, -1):
    wing([((0.36, 0.02 * s, 0), 0.98, 0.13, (0, 0, 1)), ((0.28, 1.62 * s, 0), 0.80, 0.10, (0, 0, 1)), ((0.20, 1.70 * s, 0), 0.64, 0.05, (0, 0, 1))], "Paint")
    for y in (0.45, 1.05):      # fairings of the trailing flap, static wicks
        for j in (-1, 1):
            box((-0.30, y * s, 0.040 * j), (0.24, 0.045, 0.030), "Pod", 0.4)
    for y in (0.7, 1.1, 1.5):
        tube([(-0.50, y * s, 0), (-0.66, y * s, 0)], 0.005, "Black", 4)
part("GunTurret")      # turns around Z
lathe([(0.02, 0.26), (-0.08, 0.26), (-0.12, 0.20)], "Black", (0, 0, 0), "Z", 20)
for s in (1, -1):
    box((0.02, 0.155 * s, -0.24), (0.30, 0.045, 0.34), "Paint", 0.2)
box((-0.20, 0, -0.14), (0.12, 0.30, 0.10), "Black", 0.2)
GUN_PIVOT = (0.02, 0.0, -0.32)
part("GunBarrel")      # lifts around Y; origin = its bearing
box((-0.05, 0, 0), (0.78, 0.19, 0.20), "Black", 0.18)
box((-0.20, 0, 0.11), (0.40, 0.13, 0.09), "Metal", 0.2)
lathe([(0.30, 0.055), (0.42, 0.055), (0.44, 0.036), (1.30, 0.030), (1.31, 0.050), (1.46, 0.050), (1.47, 0.030)], "Metal", (0, 0, 0), "X", 12)
tube([(0.30, 0.07, -0.05), (0.80, 0.06, -0.03)], 0.016, "Black", 6)
tube([(0.30, -0.07, -0.05), (0.80, -0.06, -0.03)], 0.016, "Black", 6)
part("Sight")      # the head with the cameras at the nose; origin = its middle, turns around Z
lathe([(-0.27, 0.17), (-0.25, 0.205), (-0.23, 0.215), (0.15, 0.215), (0.155, 0.200), (0.175, 0.200), (0.18, 0.225), (0.215, 0.225), (0.23, 0.19)], lambda c, n: "Black" if 0.15 < c.z < 0.178 else "Paint", (0.09, 0, 0), "Z", 28)
for s in (1, -1):
    w, h = (0.150, 0.37) if s > 0 else (0.120, 0.31)      # day camera and laser on the left, night camera on the right
    y = (0.175 + w / 2) * s
    box((0.095, y, -0.02), (0.37, w, h), "Paint", 0.16, seg=3)
    box((0.095, y, -0.02), (0.30, w + 0.016, h - 0.09), "Pod", 0.15, seg=1)
    box((0.085, y, -0.02), (0.022, w + 0.022, h + 0.012), "Black", 0.1)      # joint between front and back half
    for a in (-1, 1):
        for b in (-1, 0, 1):
            lathe([(0, 0.010), (0.006, 0.010), (0.009, 0.006)] if s > 0 else [(-0.009, 0.006), (-0.006, 0.010), (0, 0.010)], "Metal", (0.095 + 0.115 * a, y + (w / 2 + 0.008) * s, -0.02 + (h / 2 - 0.075) * b), "Y", 8)
    lathe([(-h / 2 + 0.03, 0.055), (h / 2 - 0.03, 0.055)], "Black", (0.05, 0.185 * s, -0.02), "Z", 12)      # bearing towards the drum
    X = 0.279
    def window(z, a, b):
        """glass behind a frame that stands out"""
        box((X + 0.003, y, z), (0.010, a, b), "Lens", 0.15)
        for j in (-1, 1):
            box((X + 0.010, y + j * (a / 2 + 0.006), z), (0.030, 0.014, b + 0.026), "Black", 0.2)
            box((X + 0.010, y, z + j * (b / 2 + 0.006)), (0.030, a + 0.0, 0.014), "Black", 0.2)
    if s > 0:
        window(0.055, 0.096, 0.145)
        lathe([(0, 0.040), (0.022, 0.040), (0.022, 0.032), (0.008, 0.031)], "Black", (X, y - 0.028, -0.115), "X", 16)
        lathe([(0, 0.030), (0.010, 0.030)], "Lens", (X, y - 0.028, -0.115), "X", 16)
        lathe([(0, 0.022), (0.018, 0.021)], "Lens", (X, y + 0.040, -0.115), "X", 12)
    else:
        window(-0.02, 0.076, 0.20)
    for j in (-1, 1):
        box((-0.03, y, -0.02 + j * (h / 2 + 0.002)), (0.10, w * 0.5, 0.012), "Black", 0.2)
lathe([(-0.06, 0.13), (0.08, 0.13), (0.10, 0.10)], "Paint", (0.06, 0, 0.27), "Z", 16)      # night camera of the pilot
box((0.11, 0, 0.37), (0.24, 0.20, 0.15), "Paint", 0.25, seg=3)
box((0.232, 0, 0.375), (0.010, 0.13, 0.085), "Lens", 0.15)
for j in (-1, 1):
    box((0.236, 0.070 * j, 0.375), (0.024, 0.012, 0.105), "Black", 0.2)
    box((0.236, 0, 0.375 + 0.048 * j), (0.024, 0.14, 0.012), "Black", 0.2)
for name, r, w, rim in (("MainWheel", MAIN_R, 0.24, 0.17), ("TailWheel", TAIL_R, 0.13, 0.10)):      # turns around Y, outer side to the left
    part(name)
    h = w / 2
    lathe([(-h * 0.7, rim), (-h * 0.95, r * 0.80), (-h * 0.80, r * 0.95), (-h * 0.35, r), (h * 0.35, r), (h * 0.80, r * 0.95), (h * 0.95, r * 0.80), (h * 0.7, rim)], "Rubber", (0, 0, 0), "Y", 26, cap=False)
    lathe([(-h * 0.5, 0.0), (-h * 0.5, rim), (h * 0.72, rim), (h * 0.72, rim * 0.90), (h * 0.35, rim * 0.80), (h * 0.35, rim * 0.40), (h * 0.80, rim * 0.34), (h * 0.80, 0.0)], "White", (0, 0, 0), "Y", 20, cap=False)
part("Missile")      # nose along +X, origin = its middle
lathe([(0.815, 0.0), (0.80, 0.035), (0.76, 0.060), (0.70, 0.078), (0.62, 0.089), (-0.78, 0.089), (-0.815, 0.075)], lambda c, n: "Seeker" if c.x > 0.70 else "Hole" if n.x < -0.9 else "Missile", n=16)
for k in range(4):
    a = rot("X", 45 + 90 * k)
    for x0, x1, h in ((0.50, 0.40, 0.045), (-0.44, -0.78, 0.075)):
        plate([(x0, 0.085), (x1, 0.085), (x1, 0.089 + h), (x0 - (x0 - x1) * 0.55, 0.089 + h)], 0.012, "Missile", lambda u, v, w: a @ Vector((u, w, v)))
part("Rocket")      # one of the small ones, for the flight to the target
lathe([(0.70, 0.0), (0.60, 0.022), (0.45, 0.035), (-0.60, 0.035), (-0.64, 0.028)], lambda c, n: "Missile" if c.x < 0.4 else "Black", n=10)
for k in range(4):
    a = rot("X", 90 * k)
    plate([(-0.48, 0.03), (-0.64, 0.03), (-0.68, 0.10), (-0.60, 0.10)], 0.006, "Metal", lambda u, v, w: a @ Vector((u, w, v)))

# ================================================================== cockpit and crew
STICK, COLLECTIVE = (3.20, 0.0, -0.42), (2.78, 0.31, -0.28)
PIT.build(globals())

# ================================================================== join, pivots, unwrap
PLACE = {"GunTurret": GUN, "GunBarrel": tuple(a + b for a, b in zip(GUN, GUN_PIVOT)), "Sight": SIGHT, "Stabilator": STAB, "TailRotor": TAIL_HUB, "TailBlur": TAIL_HUB,
         "RotorBlur": HUB, "Blade": HUB, "MainWheel": MAIN_WHEEL, "TailWheel": TAIL_WHEEL, "Stick": STICK, "Collective": COLLECTIVE, "HandStick": STICK, "HandLever": COLLECTIVE}
MISSILES = [(RAIL[0], s * (RAIL[1] + dy * 0.19), RAIL[2] + dz - 0.035) for s in (1, -1) for dz in (0.14, -0.20) for dy in (1, -1)]
LOCAL = {"Hub": HUB, "Radome": HUB}      # built where they belong, exported around their own middle
PIT_ATLAS = ["Cockpit", "Stick", "Collective", "PilotRear", "PilotLap", "HandStick", "HandLever"]
SEATS = ((1.66, 0, -0.20), (2.98, 0, -0.52))
ATLAS = ["Airframe", "Hub", "Radome", "Blade", "TailRotor", "Stabilator", "GunTurret", "GunBarrel", "Sight", "MainWheel", "TailWheel", "Missile", "Rocket"]
MESH = {}


def join(name):
    obs = PARTS[name]
    with bpy.context.temp_override(active_object=obs[0], selected_editable_objects=obs, selected_objects=obs):
        if len(obs) > 1:
            bpy.ops.object.join()
    o = obs[0]
    o.name = o.data.name = "SM_Apache_" + name
    bm = bmesh.new()      # the exporter wants no faces with more than four corners
    bm.from_mesh(o.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(o.data)
    bm.free()
    if name in LOCAL:
        o.data.transform(Matrix.Translation(-Vector(LOCAL[name])))
    PLACE.setdefault(name, LOCAL.get(name, (0, 0, 0)))
    MESH[name] = o
    return o


bpy.ops.object.select_all(action="DESELECT")
for n in PARTS:
    join(n)
tris = {n: sum(len(p.vertices) - 2 for p in o.data.polygons) for n, o in MESH.items()}
json.dump({"place": PLACE, "missiles": MISSILES, "gun_pivot": GUN_PIVOT, "eye": EYE, "eye_rear": EYE_REAR, "rail": RAIL, "pod": POD, "triangles": tris}, open(os.path.join(OUT, "apache_parts.json"), "w"), indent=1)
print("triangles", tris, "total shown", sum(tris.values()) + 3 * tris["Blade"] + 7 * tris["Missile"] + tris["MainWheel"])

if __name__ == "__main__":
    import apache_textures as T
    T.run(globals())
