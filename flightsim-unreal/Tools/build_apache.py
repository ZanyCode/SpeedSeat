"""Builds the Apache (fun version of an AH-64 with its radar on top) and exports one FBX per part that moves on its own.

Run:  blender -b -P Tools/build_apache.py -- [out_dir] [--preview] [--notex]        (or python with the bpy module)

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on import). Origin = centre of gravity, 1.95 m above the ground
(FHeliModel::HeliStand). Everything outside shares one atlas (T_Apache_D/_N/_ORM, apache_textures.py paints it); cockpit and crew
are coloured by vertex like the model plane (M_MpParts). apache_parts.json tells the game where each part belongs (HeliRig.cpp).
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
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [] if bpy.app.binary_path else sys.argv[1:]
dirs = [a for a in argv if not a.startswith("--")]
OUT = dirs[0] if dirs else os.path.join(HERE, "out", "apache")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

# what a face is made of: apache_textures.py paints by this number
KINDS = ["Paint", "Walk", "Metal", "Rubber", "Black", "Missile", "Lens", "Hot", "Red", "Green", "White", "Blade", "Hole", "Pod", "Seeker"]
# cockpit and crew: colour (linear), roughness, metal
LOOKS = {
    "Tub": ((0.060, 0.066, 0.068), 0.75, 0), "Dash": ((0.020, 0.020, 0.021), 0.80, 0), "Edge": ((0.085, 0.090, 0.092), 0.55, 0), "Knob": ((0.16, 0.16, 0.15), 0.45, 0),
    "Cloth": ((0.055, 0.062, 0.040), 0.95, 0), "Seat": ((0.030, 0.034, 0.026), 0.92, 0), "Belt": ((0.10, 0.10, 0.075), 0.85, 0), "Vest": ((0.075, 0.078, 0.050), 0.95, 0),
    "Helmet": ((0.11, 0.12, 0.085), 0.50, 0), "Visor": ((0.010, 0.012, 0.016), 0.10, 0), "Skin": ((0.42, 0.24, 0.16), 0.60, 0), "Glove": ((0.045, 0.050, 0.034), 0.90, 0),
    "Steel": ((0.30, 0.30, 0.30), 0.35, 1), "Amber": ((0.85, 0.35, 0.03), 0.4, 0), "RedK": ((0.45, 0.02, 0.012), 0.5, 0), "Cyan": ((0.05, 0.35, 0.25), 0.4, 0),
}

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
    sf = me.uv_layers.new(name="Surface")
    for p in me.polygons:
        k = look(p.center, p.normal) if callable(look) else look
        if k in LOOKS:
            c, r, m = LOOKS[k]
        else:
            c, r, m = ((KINDS.index(k) + 0.5) / 32, 0, 0), 0.5, 0
        for li in p.loop_indices:
            col.data[li].color = (*c, 1)
            sf.data[li].uv = (r, m)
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
    bm.transform(Matrix.Translation(c) @ (turn.to_4x4() if turn else Matrix()) @ Matrix.Diagonal((*size, 1)))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(size) * bevel, segments=seg, affect="EDGES", profile=0.6)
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
    (-9.30, (0.05, 0.16), (0.09, 0.24), (0.09, 0.42), (0.05, 0.50))]
body(MAIN, 30, "Paint", lambda x, i: (0.16, 0.14, 0.12, 0.07)[i] * (1 if x > -3 else 0.8),
     skip=lambda c, n: COCKPIT[0] < c.x < COCKPIT[1] and n.z > 0.9 and c.z > 0.1)
# electronics bays along both sides, the broad cheeks of the later Apaches
for s in (1, -1):
    body([(4.42, (0.30, -0.66), (0.44, -0.60), (0.45, -0.34), (0.30, -0.24)),
          (4.05, (0.30, -0.84), (0.72, -0.76), (0.74, -0.32), (0.45, -0.10)),
          (3.60, (0.33, -0.92), (0.90, -0.80), (0.93, -0.32), (0.48, -0.05)),
          (1.20, (0.33, -0.96), (0.94, -0.84), (0.97, -0.32), (0.52, -0.02)),
          (0.35, (0.30, -0.96), (0.88, -0.82), (0.90, -0.34), (0.45, -0.05)),
          (-0.90, (0.30, -0.90), (0.62, -0.74), (0.62, -0.40), (0.45, -0.18))],
         12, lambda c, n: "Walk" if n.z > 0.5 and c.x > 1.0 else "Paint", lambda x, i: (0.1, 0.10, 0.09, 0.06)[i], side=s, seg=2)
# the housing of rotor mast and gearbox behind the canopy
body([(1.34, (0.50, 0.30), (0.50, 0.60), (0.36, 1.16), (0.18, 1.24)),
      (0.90, (0.50, 0.30), (0.52, 0.66), (0.39, 1.22), (0.20, 1.32)),
      (0.00, (0.50, 0.30), (0.54, 0.70), (0.42, 1.26), (0.22, 1.40)),
      (-1.20, (0.50, 0.30), (0.52, 0.66), (0.38, 1.16), (0.20, 1.28)),
      (-2.40, (0.36, 0.30), (0.42, 0.56), (0.28, 0.86), (0.14, 0.94)),
      (-3.70, (0.16, 0.30), (0.20, 0.44), (0.14, 0.60), (0.07, 0.64))], 14, "Paint", lambda x, i: (0.05, 0.1, 0.12, 0.1)[i])
# engines: round intake with a hub in it, nacelle, three flat exhaust ducts that lead the hot gas out and up
for s in (1, -1):
    Y, Z = 0.93 * s, 0.70
    secs = [(0.74, 0.25, 0.27), (0.66, 0.31, 0.33), (0.40, 0.36, 0.38), (-0.60, 0.38, 0.40), (-1.50, 0.37, 0.38), (-2.05, 0.33, 0.33)]
    rings = []
    for x, a, b in [(0.52, 0.17, 0.19), (0.70, 0.21, 0.23)] + secs:
        sq = [Vector((x, Y + p[0], Z + p[1])) for p in round_poly([(a, -b), (a, b), (-a, b), (-a, -b)], [min(a, b) * 0.72] * 4, 4)]
        rings.append(sq)
    obj(loft(rings), lambda c, n: "Hole" if c.x > 0.46 and n.x > 0.9 and c.x < 0.6 else "Black" if n.x > 0.85 and c.x > 0.6 else "Paint")
    lathe([(0.50, 0.085), (0.60, 0.080), (0.68, 0.05), (0.72, 0.0)], "Metal", (0, Y, Z), n=12)
    box((-0.75, 0.55 * s, 0.66), (2.2, 0.24, 0.42), "Paint", 0.2)      # root of the engine
    for k, x in enumerate((-1.98, -2.32, -2.66)):
        a = rot("Z", -28 * s) @ rot("X", 14 * s)
        box((x + 0.02, 0.84 * s - 0.05 * k * s, 0.74 - 0.03 * k), (0.27, 0.60 - 0.06 * k, 0.46 - 0.05 * k), "Hot", 0.14, a)
        box(Vector((x + 0.02, 0.84 * s - 0.05 * k * s, 0.74 - 0.03 * k)) + a @ Vector((0, (0.285 - 0.03 * k) * s, 0)), (0.20, 0.05, 0.38 - 0.05 * k), "Hole", 0.1, a)
    # grille, drain, handles
    for k in range(5):
        box((-0.15 - 0.09 * k, 1.300 * s, 0.86), (0.05, 0.03, 0.17), "Hole", 0.2)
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
    box((a + b) / 2, ((b - a).length + r, r * 2.1, r * 1.5), "Paint", 0.25, q)
for s in (1, -1):
    f = (lambda p: p) if s == 1 else mir
    for a, b in ((SILL_F, G_TOP), (G_TOP, G_END), (SILL_F, SILL_M), (SILL_M, SILL_R), (SILL_M, G_END), (G_END, P_TOP), (P_TOP, P_END), (P_END, SILL_R)):
        bar(f(a), f(b), 0.030)
    bar(f((3.30, 0.452, 0.315)), f((3.15, 0.307, 0.88)), 0.018)      # the small post in the front door
    for x, z in ((3.0, 0.30), (1.9, 0.43)):      # handles and hinges of the doors
        box((x, 0.535 * s, z), (0.14, 0.02, 0.03), "Black", 0.3)
for a in (SILL_F, G_TOP, G_END, P_TOP, P_END):
    bar(mir(a), a, 0.030)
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
    wing([((W + 0.62, 0.50 * s, -0.36), 1.15, 0.20, (0, 0, 1)), ((W + 0.52, 2.50 * s, -0.42), 0.92, 0.15, (0, 0, 1)), ((W + 0.40, 2.60 * s, -0.42), 0.74, 0.07, (0, 0, 1))], lambda c, n: "Walk" if n.z > 0.7 and abs(c.y) < 1.4 and -0.6 < c.x < 0.1 else "Paint")
    for y in (RAIL[1], POD[1]):
        body([(0.34, (0.03, -0.60), (0.055, -0.58), (0.055, -0.42), (0.03, -0.40)), (0.10, (0.05, -0.66), (0.075, -0.64), (0.075, -0.42), (0.05, -0.40)), (-0.55, (0.05, -0.66), (0.075, -0.64), (0.075, -0.42), (0.05, -0.40)), (-0.75, (0.02, -0.60), (0.04, -0.58), (0.04, -0.42), (0.02, -0.40))],
             5, "Paint", 0.02, seg=1)
        o = current[-1]
        o.data.transform(Matrix.Translation((0, y * s, 0)))
    ball((W + 0.10, 2.62 * s, -0.42), 0.055, "Red" if s == 1 else "Green", 2, (1.6, 0.8, 0.8))
    box((W - 0.30, 2.585 * s, -0.40), (0.34, 0.04, 0.09), "White", 0.3)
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
    lathe([(0.84, 0.190), (0.86, 0.205), (0.80, 0.212), (-0.70, 0.212), (-0.82, 0.19)], lambda c, n: "Black" if abs(n.x) > 0.8 else "Pod", (x, y, z), n=22)
    holes = [(0, 0)] + [(0.075 * math.cos(k * math.pi / 3), 0.075 * math.sin(k * math.pi / 3)) for k in range(6)] + [(0.148 * math.cos((k + 0.5) * math.pi / 6), 0.148 * math.sin((k + 0.5) * math.pi / 6)) for k in range(12)]
    for a, b in holes:
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=True, radius=0.030, segments=8)
        bm.transform(Matrix.Translation((x + 0.843, y + a, z + b)) @ rot("Y", 90).to_4x4())
        obj(bm, "Hole", recalc=False)
        lathe([(0.0, 0.024), (0.03, 0.018), (0.05, 0.0)], "Seeker", (x + 0.835, y + a, z + b), n=6)
    for dx in (0.3, -0.3):
        box((x + dx, y, -0.64), (0.06, 0.06, 0.08), "Metal", 0.2)
# fin, fixed part
wing([((-7.75, 0, 0.30), 1.75, 0.20, (0, 1, 0)), ((-8.10, 0, 0.60), 1.52, 0.19, (0, 1, 0)), ((-8.95, 0, 2.28), 0.98, 0.13, (0, 1, 0)), ((-9.06, 0, 2.36), 0.82, 0.06, (0, 1, 0))], "Paint")
wing([((-8.20, 0, 0.32), 1.35, 0.17, (0, 1, 0)), ((-8.75, 0, -0.30), 0.85, 0.12, (0, 1, 0))], "Paint")
lathe([(0.0, 0.16), (0.30, 0.15), (0.52, 0.10), (0.60, 0.07)], "Paint", (TAIL_HUB[0], 0.02, TAIL_HUB[2]), "Y", 16)
ball((-9.98, 0, 2.20), 0.045, "White", 2, (1.5, 0.8, 0.8))
ball((-9.40, 0, 2.39), 0.06, "Red", 2, (1.2, 0.8, 0.9))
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
    tube([(1.55, 0.72 * s, -1.16), (1.45, 0.98 * s, -1.20), (1.35, 1.00 * s, -1.20)], 0.018, "Black", 6)      # step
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
    tube([(-4.4, 0.30 * s, 0.12), (-4.4, 0.40 * s, 0.10), (-6.6, 0.33 * s, 0.24), (-6.6, 0.25 * s, 0.24)], 0.010, "Metal", 5)      # long wire antenna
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
lathe([(-0.90, 0.17), (-0.40, 0.15), (-0.34, 0.20), (-0.22, 0.20), (-0.16, 0.13), (0.02, 0.12)], "Metal", HUB, "Z", 18)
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
    for o in current[first:]:
        o.data.transform(R)
part("Radome")      # stands still on top of the turning mast
lathe([(0.10, 0.13), (0.28, 0.12), (0.30, 0.30), (0.36, 0.48), (0.48, 0.60), (0.62, 0.62), (0.76, 0.57), (0.87, 0.42), (0.93, 0.22), (0.95, 0.0)], lambda c, n: "Metal" if c.z < HUB[2] + 0.29 else "Paint", HUB, "Z", 32)
lathe([(0.285, 0.27), (0.25, 0.27), (0.25, 0.10)], "Black", HUB, "Z", 20, cap=False)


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
lathe([(-0.27, 0.19), (-0.25, 0.23), (0.19, 0.23), (0.22, 0.19)], "Paint", (0.10, 0, 0), "Z", 20)
for s in (1, -1):
    box((0.10, 0.235 * s, -0.02), (0.36, 0.13, 0.34), "Paint", 0.22, seg=2)
    box((0.285, 0.225 * s, -0.02), (0.02, 0.115, 0.27), "Black", 0.2)
    box((0.296, 0.225 * s, 0.03), (0.012, 0.09, 0.13), "Lens", 0.2)
    lathe([(0, 0.032), (0.016, 0.030)], "Lens", (0.290, 0.225 * s, -0.10), "X", 12)
lathe([(-0.06, 0.13), (0.08, 0.13), (0.10, 0.10)], "Paint", (0.06, 0, 0.27), "Z", 16)      # night camera of the pilot
box((0.12, 0, 0.37), (0.24, 0.20, 0.15), "Paint", 0.25, seg=2)
box((0.243, 0, 0.375), (0.012, 0.13, 0.09), "Lens", 0.2)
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

# ================================================================== cockpit and crew (coloured by vertex)
part("Cockpit")
def room(x0, x1, floor, hw0, hw1, sill0, sill1):
    """tub of one seat: floor, walls up to the sill, bulkheads; seen from inside"""
    bm = bmesh.new()
    P = lambda x, y, z: bm.verts.new((x, y, z))
    lo = [P(x0, hw0 - 0.10, floor), P(x1, hw1 - 0.10, floor), P(x1, -hw1 + 0.10, floor), P(x0, -hw0 + 0.10, floor)]
    mi = [P(x0, hw0, floor + 0.45), P(x1, hw1, floor + 0.45), P(x1, -hw1, floor + 0.45), P(x0, -hw0, floor + 0.45)]
    hi = [P(x0, hw0 - 0.04, sill0), P(x1, hw1 - 0.04, sill1), P(x1, -hw1 + 0.04, sill1), P(x0, -hw0 + 0.04, sill0)]
    bm.faces.new(lo)
    for a, b in ((lo, mi), (mi, hi)):
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=3, use_grid_fill=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    obj(bm, "Tub", 20, recalc=False)
room(2.66, 4.03, -0.52, 0.475, 0.425, 0.345, 0.24)
room(1.24, 2.60, -0.20, 0.52, 0.50, 0.53, 0.36)
box((2.63, 0, 0.18), (0.05, 0.98, 0.52), "Tub", 0.2)
box((1.27, 0, 0.72), (0.05, 0.86, 0.96), "Tub", 0.2)


def seat(x, floor):
    box((x - 0.02, 0, floor + 0.27), (0.48, 0.46, 0.12), "Seat", 0.3, seg=2)
    box((x - 0.30, 0, floor + 0.62), (0.13, 0.48, 0.74), "Seat", 0.3, rot("Y", -8), seg=2)
    box((x - 0.38, 0, floor + 1.02), (0.10, 0.30, 0.18), "Seat", 0.3, rot("Y", -8), seg=2)
    for s in (1, -1):
        box((x - 0.24, 0.25 * s, floor + 0.55), (0.34, 0.035, 0.50), "Edge", 0.3, rot("Y", -8))      # armour at the sides
    box((x - 0.05, 0, floor + 0.11), (0.36, 0.30, 0.22), "Dash", 0.1)


def dash(x, z, hw, top):
    """panel with a coaming; two displays left and right, x = its front side"""
    box((x + 0.05, 0, z), (0.10, hw * 2, 0.34), "Dash", 0.08, rot("Y", -12))
    bm = loft([[Vector((x + dx, y * hw, top + dz - 0.06 * abs(y) ** 3)) for y in np.linspace(-1, 1, 13)] for dx, dz in ((-0.09, -0.03), (-0.085, 0.0), (0.05, 0.02), (0.22, -0.02), (0.30, -0.10))], cap=False, close=False)
    obj(bm, "Dash", 60)
    for s in (1, -1):
        for k in range(6):      # keys around the displays
            for dz in (0.112, -0.112):
                box(Vector((x - 0.004, s * 0.165 - 0.075 + 0.03 * k, z + dz)) + Vector((dz * -0.2, 0, 0)), (0.012, 0.017, 0.012), "Knob", 0.2)
        for k in range(5):
            box((x - 0.004 - 0.2 * (0.06 - 0.03 * k), s * (0.165 + 0.112), z + 0.06 - 0.03 * k), (0.012, 0.012, 0.017), "Knob", 0.2)
    for k in range(4):
        lathe([(0, 0.014), (-0.02, 0.013), (-0.022, 0.0)], "Knob", (x + 0.0, -0.045 + 0.03 * k, z - 0.13), "X", 10)
    for k in range(3):
        box((x - 0.006, 0, z + 0.07 - 0.05 * k), (0.012, 0.034, 0.022), ("Amber", "RedK", "Cyan")[k], 0.2)


def consoles(x0, x1, z, hw, n):
    for s in (1, -1):
        box(((x0 + x1) / 2, s * (hw - 0.07), z - 0.10), (x1 - x0, 0.16, 0.24), "Edge", 0.1)
        for k in range(n):
            x = x0 + 0.10 + (x1 - x0 - 0.16) * k / (n - 1)
            box((x, s * (hw - 0.07), z + 0.024), ((x1 - x0) / n * 0.86, 0.135, 0.012), "Dash", 0.1)
            for a in range(3):
                if (k + a) % 3 == 0:
                    lathe([(0, 0.013), (0.022, 0.011), (0.023, 0.0)], "Knob", (x, s * (hw - 0.11 + 0.04 * a), z + 0.03), "Z", 8)
                else:
                    box((x, s * (hw - 0.11 + 0.04 * a), z + 0.036), (0.022, 0.014, 0.012), ("Knob", "Amber", "Cyan", "Knob", "Knob")[(k * 2 + a) % 5], 0.2)


SCREENS = []
seat(2.98, -0.52)
dash(3.50, 0.13, 0.40, 0.335)
consoles(2.72, 3.46, -0.02, 0.49, 6)
box((3.47, 0, -0.16), (0.10, 0.16, 0.34), "Dash", 0.15)
seat(1.66, -0.20)
dash(2.24, 0.46, 0.40, 0.67)
consoles(1.34, 2.20, 0.28, 0.52, 6)
for s in (1, -1):      # pedals
    for x, z in ((3.72, -0.40), (2.42, -0.08)):
        box((x, 0.12 * s, z), (0.04, 0.10, 0.16), "Steel", 0.2, rot("Y", -25))
for p in ([(3.42, 0.34, 0.37), (3.30, 0.36, 0.41)], [(3.42, -0.34, 0.37), (3.30, -0.36, 0.41)]):
    tube(p, 0.010, "Edge", 6)
# handle bars of the front seat, left and right of the dash
part("Screens")      # both displays of the front seat side by side: UV u 0..0.5 left one, 0.5..1 right one
bm = bmesh.new()
uv = bm.loops.layers.uv.new("UVMap")
for dx, dz in ((3.50, 0.13), (2.24, 0.46)):
    T = Matrix.Translation((dx - 0.004, 0, dz)) @ rot("Y", -12).to_4x4()
    for i, y in enumerate((0.165, -0.165)):
        vs = [bm.verts.new(T @ Vector((0, y + a * 0.088, b * 0.088))) for a, b in ((1, -1), (-1, -1), (-1, 1), (1, 1))]
        f = bm.faces.new(vs)
        for l, t in zip(f.loops, ((0, 1), (0.5, 1), (0.5, 0), (0, 0))):
            l[uv].uv = (t[0] + 0.5 * i, 1 - t[1])
me = bpy.data.meshes.new("screens")
bm.to_mesh(me)
bm.free()
o = bpy.data.objects.new("screens", me)
bpy.context.collection.objects.link(o)
if me.polygons[0].normal.x > 0:
    me.flip_normals()
current.append(o)
part("Stick")      # origin = its lower end, front seat
tube([(0, 0, 0), (0.0, 0, 0.16), (-0.03, 0, 0.26)], 0.013, "Steel", 8)
tube([(-0.03, 0, 0.25), (-0.035, 0, 0.30), (-0.028, 0, 0.36)], [0.018, 0.024, 0.026], "Dash", 10)
box((-0.010, 0, 0.365), (0.05, 0.05, 0.035), "Dash", 0.3)
box((-0.028, 0.012, 0.388), (0.014, 0.014, 0.012), "RedK", 0.2)
part("Collective")      # origin = its hinge, points forward and up; lifts around Y
tube([(0, 0, 0), (0.30, 0, 0.05)], 0.014, "Steel", 8)
tube([(0.28, 0, 0.046), (0.42, 0, 0.072)], [0.021, 0.023], "Dash", 10)
box((0.44, 0, 0.085), (0.06, 0.055, 0.05), "Dash", 0.25)
STICK, COLLECTIVE = (3.20, 0.0, -0.42), (2.78, 0.31, -0.28)


def figure(x, floor, sx, arms=True):
    """a friendly person with a helmet, belted in"""
    zs = floor + 0.33
    body([(x - 0.24, (0.10, zs + 0.02), (0.15, zs + 0.08), (0.17, zs + 0.40), (0.10, zs + 0.54)), (x - 0.10, (0.15, zs), (0.19, zs + 0.08), (0.21, zs + 0.42), (0.09, zs + 0.56)), (x + 0.04, (0.11, zs + 0.03), (0.15, zs + 0.10), (0.15, zs + 0.40), (0.07, zs + 0.50))], 6, "Vest", 0.08, seg=2)
    for s in (1, -1):
        tube([(x - 0.03, 0.045 * s, zs + 0.52), (x + 0.055, 0.075 * s, zs + 0.40), (x + 0.052, 0.09 * s, zs + 0.06)], 0.016, "Belt", 6)
        tube([(x - 0.08, 0.10 * s, zs + 0.05), (x + 0.30, 0.13 * s, zs + 0.12), (x + 0.42, 0.13 * s, zs + 0.05), (x + 0.58, 0.12 * s, zs - 0.20)], [0.085, 0.075, 0.070, 0.055], "Cloth", 10)
        tube([(x + 0.56, 0.12 * s, zs - 0.21), (x + 0.68, 0.12 * s, zs - 0.24)], [0.05, 0.035], "Dash", 8)
        if arms:
            hand = (x + 0.20, 0.02, zs + 0.10) if s < 0 else (x + 0.22, 0.29, zs - 0.02)
            tube([(x - 0.08, 0.20 * s, zs + 0.43), (x - 0.03, 0.27 * s, zs + 0.20), (x + 0.02, 0.27 * s, zs + 0.15), hand], [0.058, 0.050, 0.047, 0.036], "Cloth", 8)
            ball(hand, 0.042, "Glove", 2)
    tube([(x - 0.08, 0, zs + 0.50), (x - 0.05, 0, zs + 0.62)], 0.055, "Skin", 10)
    c = Vector((x - 0.03, 0, zs + 0.70))
    ball(c + Vector((0.02, 0, -0.02)), 0.095, "Skin", 2, (1, 0.85, 1.15))
    current[-1].data.transform(Matrix.Identity(4))
    helmet = ball(c * 1.0, 0.0001, "Helmet", 1)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.135)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.075 or (v.co.x > 0.055 and v.co.z < -0.015)], context="VERTS")
    bm.transform(Matrix.Translation(c + Vector((0, 0, 0.02))) @ Matrix.Diagonal((1.04, 0.96, 0.98, 1)))
    obj(bm, "Helmet", 60, recalc=False)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.139)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < 0.035 or v.co.z > 0.052 or v.co.z < -0.040], context="VERTS")
    bm.transform(Matrix.Translation(c + Vector((0, 0, 0.02))) @ Matrix.Diagonal((1.04, 0.96, 0.98, 1)))
    obj(bm, "Visor", 60, recalc=False)
    for s in (1, -1):
        ball(c + Vector((-0.01, 0.125 * s, -0.03)), 0.045, "Dash", 2, (1, 0.5, 1.15))
    tube([c + Vector((0.02, 0.125, -0.05)), c + Vector((0.10, 0.07, -0.09)), c + Vector((0.115, 0.02, -0.085))], 0.006, "Dash", 5)
    box(c + Vector((0.13, -0.045, 0.01)), (0.03, 0.035, 0.045), "Dash", 0.2)      # the little display before one eye
    bpy.data.objects.remove(helmet, do_unlink=True)
    current.remove(helmet)


part("PilotRear")
figure(1.66, -0.20, 1)
part("PilotFront")
figure(2.98, -0.52, 1)


def scaled_balls():
    pass


# ================================================================== join, pivots, unwrap
PLACE = {"GunTurret": GUN, "GunBarrel": tuple(a + b for a, b in zip(GUN, GUN_PIVOT)), "Sight": SIGHT, "Stabilator": STAB, "TailRotor": TAIL_HUB, "TailBlur": TAIL_HUB,
         "RotorBlur": HUB, "Blade": HUB, "MainWheel": MAIN_WHEEL, "TailWheel": TAIL_WHEEL, "Stick": STICK, "Collective": COLLECTIVE}
MISSILES = [(RAIL[0], s * (RAIL[1] + dy * 0.19), RAIL[2] + dz - 0.035) for s in (1, -1) for dz in (0.14, -0.20) for dy in (1, -1)]
LOCAL = {"Hub": HUB, "Radome": HUB}      # built where they belong, exported around their own middle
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
