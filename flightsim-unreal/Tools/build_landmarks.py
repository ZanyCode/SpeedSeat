"""The big landmarks of the island, modelled with real surfaces (Blender, headless): ruin, kraken, pirate ship, wreck of the
Santa Maria, Electra, lighthouse, ... The small and the text ones are in Tools/build_eggs.py.

Run:  blender -b -P Tools/build_landmarks.py [-- name ...]     -> Tools/out/landmarks/*.fbx, stats.json
      python Tools/make_landmark_textures.py                    -> their painted textures
Look: blender -b -P Tools/preview_landmarks.py -- <png folder> [mesh ...]
In the game: Content/Python/landmarks.py (materials from Tools/landmark_materials.json, LODs), placed by places.build_eggs().
+X = front, +Y = left, +Z up, metres, origin on the ground / at the waterline. UVs in metres. At most ~40 000 triangles each.
"""
import glob
import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from eggkit import airfoil, box, circle, ellipsoid, extrude_outline, superellipse, transform  # noqa: E402
from landmarkkit import LM, STATS, Field, box_uv, decimate, ss, su  # noqa: E402

OUT = os.path.join(HERE, "out", "landmarks")
PH = os.path.join(os.path.dirname(HERE), "Downloads", "polyhaven")
os.makedirs(OUT, exist_ok=True)
for o_ in list(bpy.data.objects):
    bpy.data.objects.remove(o_, do_unlink=True)


def nz(x, y=0.0, z=0.0, s=1.0):
    return noise.noise(Vector((x * s, y * s, z * s)))


def pl(table, x):
    """piecewise linear lookup"""
    if x <= table[0][0]:
        return table[0][1]
    for (x0, v0), (x1, v1) in zip(table, table[1:]):
        if x <= x1:
            return v0 + (v1 - v0) * (x - x0) / (x1 - x0)
    return table[-1][1]


def cr(keys, x, col):
    """Catmull-Rom interpolation in a table of rows sorted by row[0]; column col at x"""
    K = sorted(keys)
    x = min(max(x, K[0][0]), K[-1][0])
    i = next(j for j in range(len(K) - 1) if x <= K[j + 1][0])
    p = [K[max(i - 1, 0)], K[i], K[i + 1], K[min(i + 2, len(K) - 1)]]
    t = (x - p[1][0]) / (p[2][0] - p[1][0])
    a, b, c, d = (q[col] for q in p)
    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)


def frange(a, b, step):
    n = max(1, int(round((b - a) / step)))
    return [a + (b - a) * i / n for i in range(n + 1)]


# =========================================================== ruin =====
TIERS = [(11.0, 0.0, 2.4), (8.75, 2.4, 4.7), (6.6, 4.7, 6.9), (4.6, 6.9, 8.9)]      # half width, from, to


def ruin():
    """Overgrown stepped temple: hewn blocks one by one, one corner fallen down, stair, roofless shrine, fig roots."""
    m = LM("egg_ruin")
    rnd = random.Random(5)
    corner = Vector((8.0, 8.0, 0))

    def fallen(x, y, z):
        """0 = whole, 1 = gone: a scar in the corner +x +y that widens towards the top"""
        d = math.hypot(x - 9.8, y - 9.8) - (2.2 + z * 0.62)
        return max(0.0, min(1.0, 0.5 - d * 0.55 + nz(x, y, z, 0.6) * 0.7))

    def moss(co, n):
        g = 0.35 * max(0, n.z) + 0.55 * nz(co.x, co.y, co.z, 0.25) + 0.25 * nz(co.x, co.y, co.z, 0.9) + (0.25 if co.y < 0 else 0.0)
        return max(0.0, g), 0.0
    seed = 0
    for ti, (hw, z0, z1) in enumerate(TIERS):
        nc = 3
        rows = [(z0 + (z1 - z0) * k / nc, z0 + (z1 - z0) * (k + 1) / nc, k) for k in range(nc)]
        if ti == 0:
            rows = [(-2.8, -1.9, -3), (-1.9, -1.0, -2), (-1.0, 0.0, -1)] + rows
        for lo, hi, k in rows:
            h = hi - lo
            out = hw - 0.05 * max(k, 0) + (0.16 if k == nc - 1 else 0) + (0.1 if k < 0 else 0)
            for side in range(4):
                a = side * 90
                ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                t = -out
                while t < out - 0.2:
                    w = min(rnd.uniform(1.15, 2.3), out - t)
                    if out - t - w < 0.7:
                        w = out - t
                    c = t + w / 2
                    t += w
                    if side == 0 and abs(c) < 2.0 and z0 < 8:      # behind the stair
                        continue
                    d = 0.9
                    px, py = out - d / 2 + rnd.uniform(-0.05, 0.04), c
                    x, y = px * ca - py * sa, px * sa + py * ca
                    f = fallen(x, y, (lo + hi) / 2)
                    if k >= 0 and (f > rnd.uniform(0.35, 0.6) or (k == nc - 1 and rnd.random() < 0.10)):
                        continue
                    seed += 1
                    tilt = (rnd.uniform(-1, 1) * (1 + 14 * f), rnd.uniform(-1, 1) * (1 + 14 * f), a + rnd.uniform(-1.2, 1.2) * (1 + 6 * f))
                    m.block((x, y, (lo + hi) / 2), (d, w - 0.03, h - 0.02), tilt, "M_RuinStone", 0.07, 0.035, seed, 0.3,
                            hide=("-x", "-z"), col=moss)
    # stair: every step from three stones, a few broken away; cheeks left and right
    for k in range(-5, 28):
        z = k * 0.32
        x = 13.4 - k * 0.32
        for j, (y0, y1) in enumerate(((-2.2, -0.7 + 0.2 * (k % 3 - 1)), (-0.7 + 0.2 * (k % 3 - 1), 0.8 + 0.15 * (k % 2)), (0.8 + 0.15 * (k % 2), 2.2))):
            seed += 1
            if rnd.random() < 0.05 and k > 3:
                continue
            m.block((x - 0.35 + rnd.uniform(-0.03, 0.03), (y0 + y1) / 2, z + 0.16 + rnd.uniform(-0.02, 0.02)), (0.75, y1 - y0 - 0.02, 0.33),
                    (rnd.uniform(-1.0, 1.0), rnd.uniform(-1, 1), 0), "M_RuinStone", 0.016, 0.010, seed, 0.18, hide=("-x", "-z"),
                    col=lambda c, n: (0.22 * n.z * (0.2 + abs(c.y) / 2.2) + 0.5 * nz(c.x, c.y, c.z, 0.5), 0))
    for s in (1, -1):
        for k in range(8):
            z = -0.9 + k * 1.22
            if s > 0 and k in (5, 6):
                continue
            seed += 1
            m.block((13.35 - k * 1.22 - 0.2, s * 2.62, z), (1.65, 0.8, 1.5), (0, 0, rnd.uniform(-2, 2)), "M_RuinStone", 0.08, 0.04, seed, 0.4, hide=("-z",), col=moss)
    # shrine on the top: thick walls, doorway to the front, the back corner fallen
    top = 8.9
    for lo in range(5):
        z = top + lo * 0.72
        for side in range(4):
            a = side * 90
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
            t = -2.9
            while t < 2.8:
                w = min(rnd.uniform(0.9, 1.7), 2.9 - t)
                if 2.9 - t - w < 0.5:
                    w = 2.9 - t
                c = t + w / 2
                t += w
                if side == 0 and abs(c) < 1.35 and lo < 4:
                    continue
                x, y = (2.55 * ca - c * sa), (2.55 * sa + c * ca)
                keep = 4.4 - 2.8 * max(0, (y - x) / 5.0) + 0.9 * nz(x, y, 3.0, 0.5)
                if lo > keep:
                    continue
                seed += 1
                m.block((x, y, z + 0.36), (0.8, w - 0.03, 0.7), (rnd.uniform(-1, 1), rnd.uniform(-1, 1), a + rnd.uniform(-1, 1)), "M_RuinStone", 0.06, 0.03,
                        seed, 0.35, hide=("-z",), col=moss)
    for s in (1, -1):                       # door posts and the lintel over them
        m.block((2.75, s * 1.0, top + 1.4), (0.75, 0.6, 2.85), (0, 0, s * 1.5), "M_RuinStone", 0.06, 0.03, 900 + s, 0.2, col=moss)
    m.block((2.8, 0, top + 3.15), (0.95, 3.2, 0.7), (1.5, 0, 0), "M_RuinStone", 0.04, 0.02, 905, 0.2, col=moss)
    m.flush()
    # earth, roots and rubble behind the stones; shows where stones are missing and on the terraces
    F = Field((-12, -12, -3.2), (16.5, 16.5, 10.4), 0.36)
    f = None
    for hw, z0, z1 in TIERS:
        g = F.box((0, 0, (z0 + z1) / 2 - (1.5 if z0 == 0 else 0)), (hw - 0.45, hw - 0.45, (z1 - z0) / 2 + (1.5 if z0 == 0 else 0.1)), 0.25)
        f = g if f is None else np.minimum(f, g)
    f = np.minimum(f, F.box((8.2, 0, -0.6), (0.01, 0.01, 0.01), 0.0))
    scar = np.hypot(F.x - 9.8, F.y - 9.8) - (2.0 + F.z * 0.62)
    f = ss(f, scar, 1.0)
    heap = (F.z - (5.2 - 0.64 * np.hypot(F.x - 6.6, F.y - 6.6))) * 0.84 + F.noise(2.6, 3) * 0.55 + F.noise(0.75, 21) * 0.30          # a cone of rubble, as steep as stones lie
    f = su(f, heap, 1.2) + F.noise(1.1, 1) * 0.16
    v, q = F.mesh(f)
    core = m.obj(v, q, "M_RuinEarth", sharp=80, col=lambda c, n: (0.22 + 0.5 * nz(c.x, c.y, c.z, 0.4) + 0.5 * nz(c.x, c.y, c.z, 1.3), 0))
    decimate(core, 6000)
    box_uv(core.data)
    # stones that fell from the corner lie on the slope of rubble, half sunk, and some around the foot
    core.data.update()
    for k in range(210):
        r = 0.12 + 0.88 * rnd.random() ** 0.62
        b = math.radians(45 + rnd.uniform(-75, 75))
        x, y = 5.4 + math.cos(b) * r * 10.5, 5.4 + math.sin(b) * r * 10.5
        hit = core.ray_cast(Vector((x, y, 20)), Vector((0, 0, -1)))
        big = rnd.random() < 0.5
        seed += 1
        sz = (rnd.uniform(0.9, 1.9), rnd.uniform(0.7, 1.1), rnd.uniform(0.6, 0.85)) if big else (rnd.uniform(0.35, 0.8), rnd.uniform(0.3, 0.6), rnd.uniform(0.25, 0.5))
        no = hit[1 + 1] if hit[0] and hit[1].z > -0.15 else Vector((0, 0, 1))
        base = Vector((x, y, max(hit[1].z if hit[0] else -0.2, -0.15))) - no * sz[2] * rnd.uniform(0.02, 0.30)                    # lies on the slope, sunk into it
        e_ = (no.lerp(Vector((0, 0, 1)), 0.25).normalized().to_track_quat("Z", "Y").to_matrix() @ Matrix.Rotation(rnd.uniform(0, 3.14), 3, "Z") @ Matrix.Rotation(rnd.uniform(-0.3, 0.3), 3, "X")).to_euler("XYZ")
        m.block(tuple(base), sz, tuple(math.degrees(a_) for a_ in e_), "M_RuinStone", 0.04, 0.025, seed, 0.45, col=moss)
    for k in range(170):                                                  # broken pieces between them: the slope is rubble, no lawn
        r = rnd.random() ** 0.6
        b = math.radians(45 + rnd.uniform(-62, 62))
        x, y = 5.4 + math.cos(b) * r * 10.0, 5.4 + math.sin(b) * r * 10.0
        hit = core.ray_cast(Vector((x, y, 20)), Vector((0, 0, -1)))
        if not hit[0] or hit[1].z < -0.4:
            continue
        a_ = rnd.uniform(0.10, 0.34)
        m.add(ellipsoid(tuple(hit[1] + hit[2] * a_ * 0.1), (a_, a_ * rnd.uniform(0.6, 1.0), a_ * rnd.uniform(0.45, 0.8)), 6, 4, 0.30, 700 + k), "M_RuinStone", sharp=25, col=moss)
    m.flush()

    # strangler fig: roots over the terraces on the side -y / back; the tree itself is placed by places.py
    def surf(x, y):
        r = max(abs(x), abs(y))
        for hw, z0, z1 in reversed(TIERS):
            if r <= hw + 0.12:
                return z1
        return -0.2
    for k in range(15):
        a = math.radians(205 + k * 12.5 + rnd.uniform(-5, 5))
        r_end = rnd.uniform(6.5, 13.5)
        pts, x, y = [], -1.6, -1.9
        wob = rnd.uniform(0, 9)
        n = 34
        for i in range(n + 1):
            r = 0.3 + (r_end - 0.3) * i / n
            b = a + 0.35 * nz(r * 0.35, wob, k)
            px, py = x + math.cos(b) * r, y + math.sin(b) * r
            pts.append(Vector((px, py, surf(px, py) + 0.12)))
        # roots hang from edge to edge instead of making square steps
        for _ in range(5):
            pts = [pts[0]] + [Vector((p.x, p.y, max(p.z, (pts[i].z + pts[i + 2].z) / 2 - 0.1))) for i, p in enumerate(pts[1:-1])] + [pts[-1]]
        pts[-1].z -= 0.6
        m.tube(pts, (rnd.uniform(0.24, 0.42), 0.06), "M_Root", n=6, sharp=80, col=lambda c, n: (0.2 * n.z, 0))
    m.export(OUT, 42000, ao=2.2)


def stone_head():
    """Cemi: a colossal carved head, 4 m high, sunk to the chin, moss on the crown."""
    m = LM("egg_ruin_head")
    F = Field((-2.6, -2.4, -0.9), (2.7, 2.4, 4.7), 0.07)
    f = F.box((0, 0, 1.7), (1.55, 1.55, 2.3), 0.95)
    f = su(f, F.ell((0.35, 0, 1.3), (1.55, 1.5, 1.7)), 0.5)
    mir = lambda fn: np.minimum(fn(1), fn(-1))       # noqa: E731
    f = ss(f, mir(lambda s: F.ell((1.95, s * 0.72, 2.25), (0.55, 0.60, 0.36), (0, 0, s * 12))), 0.12)                 # sockets
    f = su(f, F.path([(1.62, -1.35, 2.42), (1.98, -0.7, 2.72), (1.95, 0, 2.55), (1.98, 0.7, 2.72), (1.62, 1.35, 2.42)], [0.16, 0.24, 0.2, 0.24, 0.16]), 0.12)
    f = np.minimum(f, mir(lambda s: F.ell((1.56, s * 0.70, 2.2), (0.32, 0.43, 0.22), (0, 0, s * 12))))                 # eyeballs
    f = np.maximum(f, -mir(lambda s: np.abs(F.ell((1.62, s * 0.70, 2.2), (0.40, 0.52, 0.29), (0, 0, s * 12))) - 0.02) * 1.0)      # rim
    f = su(f, F.path([(1.72, 0, 2.6), (2.12, 0, 1.95), (2.22, 0, 1.55)], [0.2, 0.3, 0.36]), 0.14)                       # nose
    f = su(f, mir(lambda s: F.ell((1.95, s * 0.36, 1.48), (0.32, 0.27, 0.22))), 0.1)
    f = ss(f, mir(lambda s: F.ell((2.24, s * 0.2, 1.33), (0.16, 0.11, 0.09))), 0.05)
    f = su(f, F.path([(1.62, -0.85, 0.72), (1.95, -0.4, 0.95), (2.02, 0, 0.9), (1.95, 0.4, 0.95), (1.62, 0.85, 0.72)], [0.12, 0.19, 0.2, 0.19, 0.12]), 0.08)
    f = su(f, F.path([(1.62, -0.8, 0.58), (1.93, -0.35, 0.45), (1.98, 0, 0.42), (1.93, 0.35, 0.45), (1.62, 0.8, 0.58)], [0.1, 0.18, 0.2, 0.18, 0.1]), 0.08)
    f = ss(f, F.path([(1.72, -0.95, 0.66), (2.12, 0, 0.68), (1.72, 0.95, 0.66)], [0.06, 0.09, 0.06]), 0.05)
    f = su(f, mir(lambda s: F.ell((1.35, s * 1.05, 1.35), (0.5, 0.5, 0.45))), 0.3)                                        # cheeks
    f = np.minimum(f, mir(lambda s: F.box((0.35, s * 1.62, 1.75), (0.42, 0.18, 0.75), 0.15)))                              # ears
    f = np.maximum(f, -mir(lambda s: F.ell((0.45, s * 1.82, 1.85), (0.22, 0.12, 0.42))))
    f = np.minimum(f, mir(lambda s: F.ell((0.45, s * 1.75, 0.85), (0.34, 0.2, 0.34))))                                      # ear plugs
    band = np.maximum(F.box((0, 0, 3.22), (1.82, 1.8, 0.36), 0.3), 0)
    f = su(f, F.box((0.03, 0, 3.22), (1.72, 1.7, 0.34), 0.45), 0.06)                                                    # head band
    a = np.arctan2(F.y, F.x)
    zig = np.abs(((a / (2 * math.pi) * 18) % 1.0) - 0.5) * 2
    groove = np.abs(F.z - (3.08 + 0.28 * zig)) - 0.035
    shell = np.abs(f) - 0.07
    f = np.maximum(f, -np.maximum(np.maximum(groove, shell), np.abs(F.z - 3.22) - 0.25))
    crack = np.abs(F.y + 0.75 + 0.35 * (F.z - 2) + F.noise(1.0, 5) * 0.5) - 0.025
    f = np.maximum(f, -np.maximum(crack, np.maximum(np.abs(f) - 0.16, 2.6 - F.z)))
    f = ss(f, F.ell((1.4, 1.75, 3.7), (0.8, 0.75, 0.6)) + F.noise(0.5, 2) * 0.18, 0.05)                                   # broken edge
    f = f + F.noise(0.9, 7) * 0.05 + F.noise(0.16, 8, 2) * 0.016
    v, q = F.mesh(f)
    ob = m.obj(v, q, "M_HeadStone", sharp=70)
    decimate(ob, 9000)
    box_uv(ob.data)
    me = ob.data
    for i, vv in enumerate(me.vertices):
        g = 0.5 * max(0, vv.normal.z) + 0.6 * nz(vv.co.x, vv.co.y, vv.co.z, 0.6) + (0.25 if vv.co.y < -0.6 else 0)
        me.color_attributes["Col"].data[i].color = (1, 1 - max(0, min(1, g)), 1, 1)
    m.export(OUT, 9500, ao=1.0, samples=40)


# =========================================================== kraken =====
def kraken():
    """Giant octopus breaking the surface: head with brows, slit eyes, siphon and web; arms are separate meshes that rise
    from the water around it, each in another pose, with two rows of suckers; one crushes a rowing boat."""
    m = LM("egg_kraken_head")
    F = Field((-11.5, -7.5, -2.6), (7.5, 7.5, 9.6), 0.135)
    mir = lambda fn: np.minimum(fn(1), fn(-1))       # noqa: E731
    f = F.ell((-4.2, 0, 4.6), (5.4, 3.7, 3.5), (0, 24, 0))                                    # mantle, falls back like a sack
    f = su(f, F.ell((-7.4, 0.5, 3.0), (2.9, 2.6, 2.3), (0, 40, 0)), 1.5)
    f = su(f, F.ell((1.0, 0, 2.4), (3.3, 2.9, 2.7)), 1.6)                                     # head
    f = su(f, mir(lambda s: F.ell((1.9, s * 2.1, 4.15), (1.75, 1.25, 1.6))), 0.7)              # eye turrets
    f = ss(f, mir(lambda s: F.ell((2.45, s * 3.12, 4.2), (1.22, 0.62, 0.92), (0, 0, s * 18))), 0.18)
    f = su(f, mir(lambda s: F.path([(3.75, s * 2.35, 4.75), (2.6, s * 3.25, 5.3), (1.0, s * 3.15, 5.15)], [0.25, 0.42, 0.25])), 0.25)   # lids
    f = su(f, mir(lambda s: F.path([(3.6, s * 2.6, 3.6), (2.6, s * 3.25, 3.15), (1.2, s * 3.1, 3.45)], [0.15, 0.27, 0.17])), 0.2)
    for s in (1, -1):                                                                          # horns of skin over the eyes
        f = su(f, F.path([(1.7, s * 2.2, 5.5), (1.4, s * 2.5, 6.5), (0.9, s * 2.7, 7.1)], [0.5, 0.25, 0.05]), 0.3)
    f = su(f, F.path([(0.2, -2.6, 1.4), (1.2, -3.9, 1.5), (2.4, -4.6, 1.9)], [0.9, 0.75, 0.62]), 0.5)      # siphon
    f = ss(f, F.path([(1.4, -4.1, 1.6), (3.2, -5.0, 2.2)], [0.2, 0.5]), 0.1)
    for k in range(8):                                                                          # arms leave the head under water
        a = 2 * math.pi * k / 8 + 0.35
        c, s = math.cos(a), math.sin(a)
        f = su(f, F.path([(1.0 + c * 1.6, s * 1.6, 1.0), (1.0 + c * 3.6, s * 3.6, 0.75 + 0.5 * (k % 2)), (1.0 + c * 5.6, s * 5.6, -1.2)], [1.5, 1.05, 0.8]), 0.9)
    f = f + F.noise(2.4, 3) * 0.28 + F.noise(0.75, 4, 2) * 0.10 - np.clip(F.noise(0.42, 14) - 0.18, 0, 1) * 0.42          # folds, dents and warts
    wr = np.abs(np.sin(F.x * 2.1 + F.noise(2.0, 9) * 2.4 + F.z * 0.9))
    f = f + (1 - wr) ** 4 * 0.16 * (F.x < -1) + np.abs(F.noise(1.1, 21)) * 0.16 - 0.05                                                  # folds of the mantle
    v, q = F.mesh(f)

    def skin(c, n):
        pale = max(0.0, -n.z) * 0.6 + max(0, 0.8 - c.z) * 0.3
        return max(0, 0.55 * nz(c.x, c.y, c.z, 0.45) + 0.45 * nz(c.x, c.y, c.z, 1.7) + 0.10), min(0.8, pale + max(0, nz(c.x, c.y, c.z, 2.3) - 0.25) * 0.9)
    ob = m.obj(v, q, "M_KrakenHead", sharp=180)
    decimate(ob, 32000)
    cyl_uv(ob.data)
    for i, vv in enumerate(ob.data.vertices):
        g, w = skin(vv.co, vv.normal)
        ob.data.color_attributes["Col"].data[i].color = (1, 1 - g, 1 - w, 1)
    for s in (1, -1):
        ev, ef = ellipsoid((0, 0, 0), (1, 1, 1), 32, 20)          # UV -1 .. 1 as seen from outside: iris, slit and cornea are drawn by the material (landmarks.special "eye")
        m.obj([(2.35 + x * 1.15, s * 2.85 + y * 0.60, 4.18 + z * 0.86) for x, y, z in ev], ef, "M_KrakenEye", sharp=180, uvs=[[(-s * ev[c][0] * 1.15 / 0.86 + 0.08 * s, ev[c][2]) for c in q_] for q_ in ef])
    m.export(OUT, 35000, ao=2.0)


def cyl_uv(me):
    """around the long axis X, metres; the seam is at the bottom"""
    uv = me.uv_layers.active
    for p in me.polygons:
        a = [math.atan2(me.vertices[i].co.y, me.vertices[i].co.z - 1.5) for i in p.vertices]
        if max(a) - min(a) > math.pi:
            a = [x + 2 * math.pi if x < 0 else x for x in a]
        for li, i, x in zip(p.loop_indices, p.vertices, a):
            c = me.vertices[i].co
            steep = abs(p.normal.x) > 0.62
            uv.data[li].uv = (c.y, c.z) if steep else (c.x + 0.3 * c.z, x * 3.2)


ARMS = {      # control points of the centre line (x outwards from the head), radius at the water
    "a": ([(-1.6, 0.3, -7.5), (-0.5, 0.1, -3.6), (0.4, 0, 1.5), (0.6, 0.4, 5.5), (-0.6, 1.0, 9.0), (-2.6, 1.4, 11.0), (-4.6, 1.2, 10.6), (-5.2, 0.7, 8.9), (-4.2, 0.3, 8.0), (-3.3, 0.3, 8.6)], 1.15),
    "b": ([(-1.8, -0.3, -7.5), (-0.5, 0, -3.6), (0.6, 0.2, 1.0), (2.2, 0.8, 4.4), (5.0, 1.2, 6.4), (8.4, 0.6, 5.6), (11.0, -0.8, 2.6), (12.4, -2.0, -0.2), (13.9, -3.0, -3.0), (15.0, -3.6, -6.2)], 1.05),
    "c": ([(-1.4, 0.4, -7.5), (-0.4, 0.1, -3.6), (0.2, 0, 2.0), (1.4, -0.8, 6.0), (3.8, -1.6, 8.4), (6.0, -1.0, 7.6), (6.3, 0.4, 5.6), (4.8, 0.9, 5.0), (4.2, 0.0, 5.8), (4.9, -0.5, 6.4)], 1.0),
    "d": ([(-3.4, -0.6, -6.5), (-1.3, 0, -2.8), (1.0, 0.3, 0.2), (3.4, 1.2, 1.3), (6.2, 1.0, 0.4), (8.4, 0.0, -0.9), (10.4, -0.6, 0.0), (12.2, 0.2, 0.9), (13.6, 1.2, 0.2), (14.8, 2.0, -1.4), (16.0, 2.6, -4.2)], 0.95),
}


def spline(cp, n):
    P = [Vector(p) for p in cp]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for k in range(n + 1):
        u = k / n * (len(P) - 3)
        i = min(int(u), len(P) - 4)
        t = u - i
        a, b, c, d = P[i:i + 4]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out


def tentacle(name, key):
    m = LM(name)
    cp, r0 = ARMS[key]
    n, k = 96, 30
    path = spline(cp, n)
    tw = min(range(n // 2), key=lambda i: abs(path[i].z)) / n          # where it goes through the surface: as thick as r0 there
    rad = lambda t: r0 * (1.12 * min(1.12, (1 - t) / (1 - tw)) ** 0.85 + 0.07) * 1.0      # noqa: E731
    from eggkit import frame_rings
    # the side with the suckers turns inwards of the curl: flat, pale; the back is rounder and rough
    cur = []
    for i in range(n + 1):
        a, b, c = path[max(i - 2, 0)], path[i], path[min(i + 2, n)]
        cur.append(((c - b).normalized() - (b - a).normalized()))
    for _ in range(12):
        cur = [(cur[max(i - 1, 0)] + cur[i] * 1.5 + cur[min(i + 1, n)]) for i in range(n + 1)]
        cur = [c / max(max(c.length for c in cur), 1e-6) for c in cur]
    rings, sucker = [], []
    last = None
    for i in range(n, -1, -1):                              # from the tip: there the curl says clearly which side is inside
        p = path[i]
        t = (path[min(i + 1, n)] - path[max(i - 1, 0)]).normalized()
        d = cur[i] - t * cur[i].dot(t)
        if last is not None and (d.length < 0.02 or d.normalized().dot(last) < 0.6):
            d = last * 3 + d
            d = d - t * d.dot(t)
        d = d.normalized() if d.length > 1e-6 else t.orthogonal().normalized()
        last = d
        s = t.cross(d).normalized()
        r = rad(i / n)
        ring = []
        for j in range(k):
            a = 2 * math.pi * j / k
            u, v = math.cos(a), math.sin(a)
            flat = 0.80 if u > 0.5 else 1.0
            q = p + d * (u * r * flat) + s * (v * r * 1.02)
            q += (q - p).normalized() * nz(q.x, q.y, q.z, 0.9 / r0) * 0.05 * r
            ring.append(q)
        rings.append(ring)
        sucker.append((p, t, d, s, r))
    rings.reverse()
    sucker.reverse()

    def skin(c, nn):
        i = min(range(n + 1), key=lambda i: (path[i] - c).length_squared)
        p, t, d, s, r = sucker[i]
        inner = max(0.0, (c - p).normalized().dot(d))
        return max(0, 0.5 * nz(c.x, c.y, c.z, 0.5) + 0.45 * nz(c.x, c.y, c.z, 1.9) + 0.08) * (1 - inner), min(1.0, max(0, inner - 0.35) * 1.7 + max(0, nz(c.x, c.y, c.z, 2.6) - 0.3) * 0.7)
    m.loft(rings, "M_KrakenSkin", caps=(False, True), sharp=180, col=skin)
    at = max(0.03, tw - 0.07)
    length = sum((a - b).length for a, b in zip(path, path[1:]))
    row = 0
    while at < 0.985:                                       # two close rows of cups that shrink towards the tip
        i = min(int(at * n), n - 1)
        p, t, d, s, r = sucker[i]
        p = p + (sucker[i + 1][0] - p) * (at * n - i)
        for side in (0.40, -0.40):
            c = p + d * (r * 0.80 * 0.86) + s * (side * r) + t * (0.15 * r if side > 0 else -0.15 * r)
            out = (d + s * side * 0.5).normalized()
            q = out.to_track_quat("Z", "Y").to_matrix()
            R = r * 0.32
            prof = [(-0.55, 1.22), (0.02, 1.08), (0.26, 1.00), (0.34, 0.86), (0.18, 0.62), (-0.06, 0.25)] if r > 0.35 else [(-0.4, 1.2), (0.32, 0.98), (0.12, 0.4)]
            ns = 12 if r > 0.6 else 10 if r > 0.35 else 7
            rg = [[c + q @ Vector((R * w * math.cos(2 * math.pi * j / ns), R * w * math.sin(2 * math.pi * j / ns), R * h)) for j in range(ns)] for h, w in prof]
            m.loft(rg, "M_KrakenSkin", caps=(False, True), sharp=180, col=lambda c_, n_, a_=c, R_=R: (0.35 if (c_ - a_).length < R_ * 0.66 else 0, 0.30 if (c_ - a_).length < R_ * 0.66 else 0.95))
        at += (r * 0.70 + 0.03) / length
    for i in range(0, n, 13):                                # collision: six pieces along the arm
        m.hull([q for r_ in rings[i:min(i + 13, n) + 1:4] for q in r_[::3]])
    if name.endswith("boat"):
        i = int(0.74 * n)
        p, t, d, s, r = sucker[i]
        rowboat(m, Matrix.Translation(p + Vector((0.2, 0.4, 1.0 - 1.2))) @ Euler((math.radians(38), math.radians(-24), math.radians(70))).to_matrix().to_4x4())
        B_ = Matrix.Translation(p + Vector((0.2, 0.4, -0.2))) @ Euler((math.radians(38), math.radians(-24), math.radians(70))).to_matrix().to_4x4()
        m.hull([B_ @ Vector(c_) for c_ in box(-2.6, 2.6, -0.8, 0.8, 0.0, 0.7)[0]])
    m.export(OUT, 26000, ao=1.2)


def rowboat(m, M):
    """clinker-built boat, 5.4 m, broken gunwale, thwarts"""
    L, st = 2.7, 14
    for shell, off in ((0, 0.0), (1, 0.05)):
        rings = []
        for i in range(st + 1):
            u = -1 + 2 * i / st
            b = 0.85 * (1 - abs(u) ** 2.6) * (1.0 if u > 0 else 1.0) + 0.03 - off * 0.8
            z0 = -0.05 + 0.25 * abs(u) ** 3 + off
            top = 0.62 + 0.22 * u * u
            ring = []
            for j in range(9):
                w = -1 + 2 * j / 8
                ring.append(M @ Vector((u * L * (1 - off * 0.3), b * math.copysign(min(1, abs(w) ** 0.55), w), z0 + (top - z0) * abs(w) ** 2.2)))
            rings.append(ring)
        if shell:
            rings = [list(reversed(r)) for r in rings]
        m.loft(rings, "M_BoatWood", closed=False, sharp=60)
    for x in (-1.3, 0.0, 1.2):
        m.add(transform_m(box(x - 0.13, x + 0.13, -0.8, 0.8, 0.38, 0.42), M), "M_BoatWood", sharp=30)
    for s in (1, -1):
        pts = [M @ Vector((u * L, s * (0.85 * (1 - abs(u) ** 2.6) + 0.03), 0.62 + 0.22 * u * u)) for u in (-1, -0.75, -0.4, 0, 0.4, 0.75, 1)]
        m.tube(pts, 0.045, "M_BoatWood", n=5)
    m.tube([M @ Vector((-0.9, 1.5, 0.75)), M @ Vector((0.6, -1.7, 0.9))], 0.035, "M_BoatWood", n=5)


def transform_m(vf, M):
    return [tuple(M @ Vector(p)) for p in vf[0]], vf[1]


def tentacles():
    """the arms"""
    for k in "abcd":
        tentacle(f"egg_tentacle_{k}", k)
    tentacle("egg_tentacle_boat", "c")


# =========================================================== ships =====
def scan(m, pid, parts, M, cut=None, floor=None, drop=None):
    """CC0 model from Poly Haven: parts = {material name: (slot, triangles)}; cut(co) -> True removes a face"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glob.glob(os.path.join(PH, pid, "*.gltf"))[0])
    res, found, where = {}, [], {}
    for ob in [o for o in bpy.data.objects if o not in before]:
        nm = ob.data.materials[0].name.split(".")[0].replace(pid + "_", "") if ob.type == "MESH" and ob.data.materials else None
        where[ob] = (nm, ob.matrix_world.copy())
    for ob, (nm, mw) in where.items():
        if nm in parts:
            found.append((ob, nm, mw))
            if ob.data.users > 1:
                ob.data = ob.data.copy()
            ob.parent = None
            ob.modifiers.clear()
        else:
            bpy.data.objects.remove(ob, do_unlink=True)
    total = {nm: sum(len(o.data.polygons) for o, n2, _ in found if n2 == nm) for nm in parts}
    for ob, nm, mw in found:
        slot, tris = parts[nm]
        tris = max(12, int(tris * len(ob.data.polygons) / total[nm]))
        ob.data.transform(M @ mw)
        ob.matrix_world = Matrix.Identity(4)
        me = ob.data
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        if cut:
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if cut(nm, f.calc_center_median())], context="FACES")
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.004)
        bm.to_mesh(me)
        bm.free()
        for a in list(me.attributes):
            if a.name == "custom_normal":
                me.attributes.remove(a)
        if nm == "rigging":
            thin_out(ob, tris, floor=floor, drop=drop)
        else:
            decimate(ob, tris)
        me = ob.data
        me.uv_layers[0].name = "UVMap"
        while len(me.uv_layers) > 1:
            me.uv_layers.remove(me.uv_layers[-1])
        me.materials.clear()
        from eggkit import mat
        me.materials.append(mat(slot))
        me.polygons.foreach_set("material_index", [0] * len(me.polygons))
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        ca.data.foreach_set("color", [1.0] * (4 * len(me.vertices)))
        ob["sharp"] = 40.0
        m.objs.append(ob)
        res[nm] = ob
    return res


def thin_out(ob, tris, floor=None, drop=None):
    """ropes fall apart when they are collapsed: each loose piece is judged by itself. Ropes become three-sided strips, small
    blocks go, masts and yards are collapsed; drop(points) -> True removes a whole piece; floor: pieces that hang in the air above this height are removed"""
    import bmesh
    vg = ob.vertex_groups.new(name="solid")
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.layers.int.new("rope")
    bm.verts.layers.deform.verify()
    uvl, lay, dl = bm.loops.layers.uv.active, bm.faces.layers.int["rope"], bm.verts.layers.deform.verify()
    bm.verts.index_update()
    seen, kill, solid, n_rope, stat = set(), [], [], 0, {}
    ropes = []
    for v0 in bm.verts:
        if v0.index in seen:
            continue
        todo, isl = [v0], []
        seen.add(v0.index)
        while todo:
            v = todo.pop()
            isl.append(v)
            for e in v.link_edges:
                w = e.other_vert(v)
                if w.index not in seen:
                    seen.add(w.index)
                    todo.append(w)
        fs = {f for v in isl for f in v.link_faces}
        area = sum(f.calc_area() for f in fs)
        P = np.array([v.co[:] for v in isl])
        c = P.mean(0)
        if drop and drop(P):
            kill += list(fs)
            continue
        axis = np.linalg.svd(P - c, full_matrices=False)[2][0] if len(P) > 2 else np.array([0, 0, 1.0])
        t = (P - c) @ axis
        L = t.max() - t.min()
        r = area / max(L, 1e-3) / (2 * math.pi)
        if len(fs) > 800 and L > 6 and r < 0.12:                                   # shrouds with ratlines: drawn anew as a net
            uv = [l[uvl].uv.copy() for f in fs for l in f.loops]
            uv = sum(uv, Vector((0, 0))) / len(uv)
            _, _, ax3 = np.linalg.svd(P - c, full_matrices=False)
            up, side, nor = ax3[0] * (1 if ax3[0][2] > 0 else -1), ax3[1], ax3[2]
            q = (P - c) @ np.stack([up, side, nor], 1)
            lo, hi = q[:, 0].min(), q[:, 0].max()
            lev = []
            for k in range(6):
                h_ = lo + (hi - lo) * k / 5
                b = q[np.abs(q[:, 0] - h_) < (hi - lo) * 0.07]
                lev.append((h_, *np.percentile(b[:, 1], (2, 98)), np.median(b[:, 2])))
            lev = np.array(lev)
            at = lambda h_, u: c + up * h_ + side * (np.interp(h_, lev[:, 0], lev[:, 1]) * (1 - u) + np.interp(h_, lev[:, 0], lev[:, 2]) * u) + nor * np.interp(h_, lev[:, 0], lev[:, 3])      # noqa: E731
            lines = [([at(h_, u) for h_ in lev[:, 0]], 0.022) for u in np.linspace(0, 1, 6 if len(fs) > 1500 else 4)]
            lines += [([at(h_, 0), at(h_, 1)], 0.011) for h_ in np.arange(lo + 0.35, hi - 0.4, 0.40)]
            for pts, rr in lines:
                pts = np.array(pts)
                d_ = pts[-1] - pts[0]
                L_ = np.linalg.norm(d_)
                ropes.append((pts, pts.mean(0), d_ / L_, (pts - pts.mean(0)) @ (d_ / L_), L_, rr, uv))
            kill += list(fs)
            continue
        if floor is not None and (P[:, 2].min() > floor or (r < 0.05 and L > 1.2)):
            kill += list(fs)
        elif L < 0.45 and r < 0.12:
            kill += list(fs)
        elif r < 0.05 and L > 0.3:
            uv = [l[uvl].uv.copy() for f in fs for l in f.loops]
            ropes.append((P, c, axis, t, L, max(r, 0.012), sum(uv, Vector((0, 0))) / max(len(uv), 1)))
            kill += list(fs)
    bmesh.ops.delete(bm, geom=list(set(kill)), context="FACES")
    left = sum(len(f.verts) - 2 for f in bm.faces)
    made = 0
    for P, c, ax, t, L, r, uv in ropes:
        n = 1 if L < 2.2 or len(P) == 2 else min(6, 2 + int(L / 4))
        pts = []
        for i in range(n + 1):
            t0 = t.min() + L * i / n
            w = np.exp(-((t - t0) / (L / n * 0.22 + 1e-3)) ** 2) + 1e-12
            q = (P * w[:, None]).sum(0) / w.sum()
            if i in (0, n):
                q = c + ax * t0 + (q - c - ax * ((q - c) @ ax))
            pts.append(Vector(q))
        a = Vector(ax).orthogonal().normalized()
        b = Vector(ax).cross(a).normalized()
        rr = max(r, 0.011)
        rings = [[bm.verts.new(p + (a * math.cos(k * 2.0944) + b * math.sin(k * 2.0944)) * rr) for k in range(3)] for p in pts]
        for r0, r1 in zip(rings, rings[1:]):
            for k in range(3):
                f = bm.faces.new((r0[k], r0[(k + 1) % 3], r1[(k + 1) % 3], r1[k]))
                f.smooth = True
                for l in f.loops:
                    l[uvl].uv = uv
                made += 2
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rope = [f for f in bm.faces][-(made // 2):] if made else []
    for f in rope:
        f[lay] = 1
    # masts, yards, tops: collapse, but not the ropes
    for v in bm.verts:
        v[dl][vg.index] = 0.0 if any(f[lay] for f in v.link_faces) else 1.0
    bm.to_mesh(ob.data)
    bm.free()
    print(f"rigging: {len(ropes)} ropes with {made} triangles, {left} solid")
    if left + made > tris:
        md = ob.modifiers.new("d", "DECIMATE")
        md.ratio = max(0.05, tris / (left + made))
        md.vertex_group = "solid"
        md.vertex_group_factor = 10.0
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier=md.name)


def flag(m, x, y, z, w, h, slot):
    """waving cloth that flies towards -x, picture 0..1 on both sides"""
    nu, nv = 14, 6
    for back in (0, 1):
        V, F, U = [], [], []
        for i in range(nu + 1):
            for j in range(nv + 1):
                u, v = i / nu, j / nv
                V.append((x - u * w, y + 0.10 * w * u ** 0.7 * math.sin(u * 7.5 + v * 0.9) + (0.012 if back else -0.012), z + v * h - 0.10 * h * u * u + 0.03 * h * math.sin(u * 9)))
        for i in range(nu):
            for j in range(nv):
                q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                if back:
                    q.reverse()
                F.append(tuple(a * (nv + 1) + b for a, b in q))
                U.append([(a / nu, b / nv) for a, b in q])
        m.obj(V, F, slot, uvs=U, sharp=180)


def deeper(me, z0, bottom):
    """the models end just under their waterline: draws the hull below z0 down to bottom, so that nobody looks under it"""
    low = min(v.co.z for v in me.vertices)
    print("DEEPER from", round(low, 2), "to", bottom)
    k = (z0 - bottom) / (z0 - low)
    for v in me.vertices:
        if v.co.z < z0:
            v.co.z = z0 + (v.co.z - z0) * k
    me.update()


def loose_ropes(ob):
    """ropes that end in the air (their sail or block is gone) are taken out, those that stop just short of rail or mast are led to it"""
    import bmesh
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    bm.from_mesh(ob["rigging"].data)
    bm.verts.ensure_lookup_table()
    comp, seen = [], set()
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, c = [v], []
        seen.add(v.index)
        while stack:
            w = stack.pop()
            c.append(w)
            for e in w.link_edges:
                o = e.other_vert(w)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        comp.append(c)
    other = [BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons]) for k, o in ob.items() if k != "rigging"]
    owner = {v.index: i for i, c in enumerate(comp) for v in c}
    rig = BVHTree.FromBMesh(bm)
    fowner = {f.index: owner[f.verts[0].index] for f in bm.faces}
    big = [c for c in comp if len(c) > 12 and max(v.co.z for v in c) - min(v.co.z for v in c) > 5 and max(abs(v.co.y) for v in c) < 0.5]          # the masts
    ids = {v.index: k for k, v in enumerate(v for c in big for v in c)}
    rig_big = BVHTree.FromPolygons([v.co.copy() for c in big for v in c], [tuple(ids[v.index] for v in f.verts) for f in bm.faces if f.verts[0].index in ids])
    ends = {}
    for i, c in enumerate(comp):
        if len(c) > 400 or max((v.co - c[0].co).length for v in c) < 0.7:
            continue
        a = max(c, key=lambda v: (v.co - c[0].co).length).co.copy()
        b = max(c, key=lambda v: (v.co - a).length).co.copy()
        ends[i] = (a, b)
    gone, pull = [], []
    for i, (a, b) in ends.items():
        L = (a - b).length
        thick = max(((v.co - a) - (b - a) * ((v.co - a).dot(b - a) / L ** 2)).length for v in comp[i] if min((v.co - a).length, (v.co - b).length) < 0.35) if L > 2.4 else 1.0
        if thick > 0.10 or abs(a.z - b.z) > 0.985 * L:          # no rope: spars, tops, and masts and staffs, which end in the air
            continue
        for e, o in ((a, b), (b, a)):
            d, at = min([(h[3], h[0]) for h in (t.find_nearest(e) for t in other) if h[0]], key=lambda h: h[0])
            for q in rig.find_nearest_range(e, 0.8):
                k = fowner[q[2]]
                if k == i:
                    continue
                if k in ends:                                        # another rope that ends here and comes from the same side holds nothing
                    n, f = sorted(ends[k], key=lambda p: (p - e).length)
                    if (n - e).length < 0.9 and (n - f).normalized().dot((e - o).normalized()) > 0.5:
                        continue
                if q[3] < d:
                    d, at = q[3], q[0]
            if d > 0.40:
                gone.append(i)
            elif d > 0.05:
                pull += [(v, at - e) for v in comp[i] if (v.co - e).length < 0.12]
    for i, c in enumerate(comp):
        if len(c) == 6 and max(abs(v.co.y) for v in c) < 0.12 and 1.1 < max((v.co - w.co).length for v in c for w in c) < 1.9:          # the tackles between two ropes and the foot of a mast
            e = min((v.co for v in c), key=lambda q: q.z).copy()
            for z in (e.z, e.z - 0.4, e.z - 0.8):                    # to the front of the mast, a little lower
                hit = min((h for h in (t.find_nearest(Vector((e.x + 0.4, 0, z))) for t in other + [rig_big]) if h[0]), key=lambda h: h[3])
                if hit[3] < 0.9:
                    pull += [(v, hit[0] - e) for v in c if (v.co - e).length < 0.3]
                    print("TACKLE", i, [round(x, 1) for x in e], "to", [round(x, 1) for x in hit[0]])
                    break
    for v, w in pull:
        v.co += w
    for i in set(gone):
        bmesh.ops.delete(bm, geom=comp[i], context="VERTS")
    print("ROPES", len(comp), "loose", len(set(gone)), "points led to a hold", len(pull))
    bm.to_mesh(ob["rigging"].data)
    bm.free()


def galleon():
    """Pirate ship: the CC0 pinnace of Poly Haven (40 m), black sails, guns run out, Jolly Roger"""
    m = LM("egg_galleon")
    M = Matrix.Rotation(math.radians(90), 4, "Z")
    ob = scan(m, "ship_pinnace", {"hull": ("M_PinnaceHull", 9000), "aft": ("M_PinnaceAft", 6500), "deck": ("M_PinnaceDeck", 5000), "details": ("M_PinnaceDetails", 6500),
                                  "interior": ("M_PinnaceInterior", 1800), "rigging": ("M_PinnaceRigging", 9500), "sails": ("M_PinnaceSails", 4200)}, M,
              lambda part, c: part == "sails" and c.x > 18.0 and c.z < 6.68,
              drop=lambda P: bool(np.any((P[:, 0] > 15.0) & (np.abs(P[:, 1]) > 0.25) & (np.abs(P[:, 1]) < 3.9) & (P[:, 2] > 5.3) & (P[:, 2] < 7.8))))          # the furled sail under the bowsprit hung in the air
    hull = ob["hull"]
    deeper(hull.data, -0.7, -5.8)
    for z, xs in ((1.75, (-9.6, -6.9, -4.2, -1.5, 1.2, 3.9, 6.6, 9.3)),):
        for x in xs:
            for s in (1, -1):
                zz = z + 0.0042 * x * x
                hit = hull.ray_cast(Vector((x, s * 12, zz)), Vector((0, -s, 0)))
                if not hit[0]:
                    continue
                y = hit[1].y
                f = lambda a, b, c, d, e, g: box(x + a, x + b, min(y + s * c, y + s * d), max(y + s * c, y + s * d), zz + e, zz + g)      # noqa: E731,B023
                m.add(f(-0.44, 0.44, -0.2, 0.02, -0.40, 0.40), "M_GunIron", sharp=20)
                for q in (f(-0.52, -0.42, -0.1, 0.07, -0.5, 0.5), f(0.42, 0.52, -0.1, 0.07, -0.5, 0.5), f(-0.52, 0.52, -0.1, 0.07, 0.40, 0.5), f(-0.52, 0.52, -0.1, 0.07, -0.5, -0.40)):
                    m.add(q, "M_BoatWood", sharp=20)
                lid = transform(box(-0.46, 0.46, 0, 0.9, -0.05, 0.05), (x, y + s * 0.05, zz + 0.52), (s * 28, 0, 0) if s > 0 else (152, 0, 0))
                m.add(lid, "M_BoatWood", sharp=20)
                prof = [(-0.3, 0.17), (0.7, 0.145), (0.72, 0.18), (0.9, 0.19), (0.92, 0.10), (0.6, 0.09)]
                rg = [[(x + r * math.cos(2 * math.pi * j / 10), y + s * d, zz - 0.04 + r * math.sin(2 * math.pi * j / 10)) for j in range(10)] for d, r in prof]
                m.loft(rg, "M_GunIron", caps=(False, True), sharp=40)
    loose_ropes(ob)
    rg = ob["rigging"].data                                                       # ropes of 3 cm break up into dashes from 60 m: thicker
    rg.update()
    nn_ = [v.normal.copy() for v in rg.vertices]
    for v, n_ in zip(rg.vertices, nn_):
        v.co += n_ * 0.022
    for x, z, hw in ((-1.5, 24.1, 3.5), (-1.42, 18.3, 4.9), (-1.5, 11.65, 5.7), (-11.35, 21.65, 3.2), (-11.35, 17.85, 4.2), (-11.4, 12.2, 4.9), (9.62, 20.8, 3.3), (9.66, 16.85, 4.3), (9.42, 10.9, 5.1)):          # the yards the sails hang on
        m.tube([(x + 0.10, hw * t, z + 0.05 - 0.10 * t * t) for t in (-1, -0.75, -0.4, 0, 0.4, 0.75, 1)], lambda t, hw=hw: 0.028 * hw * (1.0 - 0.55 * abs(2 * t - 1) ** 1.6) + 0.03, "M_BoatWood", n=9, sharp=60)
        for t in (-0.62, -0.3, 0.3, 0.62):                                         # bands of rope round sail and yard
            m.tube([(x + 0.10 + 0.17 * math.cos(b), hw * t + 0.02 * math.sin(b * 2), z + 0.03 + 0.17 * math.sin(b)) for b in [2 * math.pi * i / 10 for i in range(11)]], 0.035, "M_BoatWood", n=4)
    top = max(v.co.z for v in ob["rigging"].data.vertices)
    mast = [v.co for v in ob["rigging"].data.vertices if v.co.z > top - 0.6]
    x, y = sum(c.x for c in mast) / len(mast), sum(c.y for c in mast) / len(mast)
    flag(m, x - 0.05, y, top - 3.3, 4.6, 2.9, "M_JollyRoger")
    m.export(OUT, 66000, ao=0)


def wreck():
    """Santa Maria: the CC0 carrack of Poly Haven (24 m) stranded, side torn open, masts broken, no sails"""
    m = LM("egg_wreck")
    rnd = random.Random(1492)

    def torn(c, y0=0.6):
        e = nz(c.x, 0, c.z, 0.35) * 2.0 + nz(c.x, 0, c.z, 1.3) * 0.8
        return c.y > y0 and abs(c.x + 0.5) < 3.8 + e and -1.0 + e * 0.4 < c.z < 3.6 + e * 0.5

    def cut(part, c):
        if part == "hull":
            return torn(c) or (c.x > 6.2 and c.z > 3.4 + nz(c.x, c.y, 1, 0.8) * 1.6 and c.y > -0.5)
        return c.z > 3.3 if c.x < 7 else abs(c.y) > 0.35 or abs(c.z - 2.7 - 0.51 * (c.x - 7.35)) > 0.29                                       # rigging: only what is on deck, and the bowsprit
    ob = scan(m, "dutch_ship_medium", {"hull": ("M_WreckHull", 17000), "rigging": ("M_WreckRigging", 5000)}, Matrix.Identity(4), cut, 4.6)
    deeper(ob["hull"].data, -1.7, -6.0)
    for x0, z0, x1, z1, r in ((-0.75, 0.5, -1.0, 9.4, 0.29), (5.6, 0.8, 5.9, 5.4, 0.22), (-6.2, 2.0, -6.75, 7.2, 0.17)):      # broken masts: round, with iron bands and splinters
        ax = Vector((x1 - x0, 0.0, z1 - z0))
        at = lambda t, dy=0.0: Vector((x0, dy, z0)) + ax * t      # noqa: E731,B023
        m.tube([at(t) + Vector((nz(t * 3, x0) * 0.05, nz(x0, t * 3) * 0.05, 0)) for t in frange(0, 1, 0.1)], lambda t, r=r: r * (1 - 0.22 * t) * (1 + 0.03 * math.sin(t * 40)), "M_WreckWood", n=12, sharp=60)
        for k in range(9):
            b_ = 2 * math.pi * k / 9
            o_ = Vector((math.cos(b_), math.sin(b_), 0)) * r * 0.55
            m.tube([at(0.985) + o_, at(1.0) + o_ * 1.05 + Vector((0, 0, rnd.uniform(0.15, 0.75)))], (r * 0.30, 0.012), "M_WreckWood", n=5, sharp=30)
        for t in (0.45, 0.62, 0.8):
            p_ = at(t)
            m.lathe([(-0.05, r * 0.7), (-0.05, r * 1.05), (0.05, r * 1.04), (0.05, r * 0.7)], "M_GunIron", 12, center=tuple(p_), sharp=30)
    m.tube([(-0.95, -0.35, 8.2), (-0.7, -1.6, 6.6), (-0.4, -2.6, 4.7)], (0.13, 0.09), "M_WreckWood", n=9)                # broken yard, hangs from its ropes
    for a_, b_ in (((-1.0, -0.2, 9.0), (-0.75, -1.5, 6.75)), ((-1.0, 0.2, 8.9), (-2.6, 2.1, 3.2)), ((-1.0, -0.2, 8.9), (-3.0, -2.1, 3.3)), ((5.9, 0.15, 5.1), (4.6, 2.0, 2.6)), ((-6.7, -0.1, 7.0), (-8.6, -1.6, 5.0)), ((5.9, 0, 5.2), (11.5, 0, 4.9))):
        p0, p1 = Vector(a_), Vector(b_)
        m.tube([p0.lerp(p1, t) - Vector((0, 0, 0.5 * math.sin(math.pi * t))) for t in frange(0, 1, 0.2)], 0.025, "M_WreckWood", n=4)
    for x in [-4.6 + 0.62 * k for k in range(14)]:                       # ribs in the hole
        if rnd.random() < 0.15:
            continue
        b = 2.35 * (1 - (abs(x) / 11) ** 3)
        top = rnd.uniform(1.4, 3.6)
        pts = [Vector((x, 0.3, -1.6)), Vector((x, b * 0.75, -1.25)), Vector((x, b * 1.0, -0.2)), Vector((x, b * 1.0, 1.2)), Vector((x + rnd.uniform(-0.1, 0.1), b * 0.93, 2.4)), Vector((x, b * 0.88, 3.6))]
        pts = [p for p in pts if p.z < top] or pts[:4]
        m.tube(pts, 0, "M_WreckWood", n=4, shape=lambda i, t: [(0.11, 0.13), (-0.11, 0.13), (-0.11, -0.13), (0.11, -0.13)], sharp=30)
    for k in range(13):                                                    # planks that hang or float around the hole
        x, z = rnd.uniform(-5, 4), rnd.uniform(-0.6, 3.0)
        L = rnd.uniform(1.0, 2.8)
        m.block((x, 2.35 + rnd.uniform(0, 0.4), z), (L, 0.06, 0.24), (rnd.uniform(-15, 15), rnd.uniform(-25, 25), rnd.uniform(-14, 14)), "M_WreckWood", 0.012, 0.01, 70 + k, 0.0)
    m.tube([Vector((1.0, 0.6, 4.2)), Vector((2.6, 4.2, 2.2)), Vector((4.6, 8.4, 0.1)), Vector((6.0, 11.4, -1.9)), Vector((6.9, 13.4, -3.4))], (0.24, 0.10), "M_WreckWood", n=14)     # main mast over the side
    m.tube([Vector((1.4, 7.4, 1.5)), Vector((6.4, 5.4, 0.9))], (0.11, 0.07), "M_WreckWood", n=10)
    V, F, U = [], [], []                                                   # a rag of the mainsail with the red cross
    for i in range(13):
        for j in range(11):
            u, v = i / 12, j / 10
            p = Vector((1.5, 7.3, 1.5)).lerp(Vector((6.3, 5.4, 0.95)), u)
            V.append(p + Vector((0.5 * v + 0.2 * math.sin(u * 11), (0.42 * math.sin(u * 13 + v * 2) + 0.18 * math.sin(u * 31 + v * 5)) * (0.25 + v) + 0.9 * v, -2.3 * v * (1 - 0.35 * math.sin(u * 7)) - 0.25 * math.sin(math.pi * u))))
    for i in range(12):
        for j in range(10):
            if nz(i, j, 4.0, 0.33) > 0.22 or (j > 6 and nz(i * 1.7, 0, 2.0, 0.6) > 0.0):
                continue
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            F.append(tuple(a * 11 + b for a, b in q))
            U.append([(a / 12 * 0.9 + 0.05, 1 - b / 10) for a, b in q])
    m.obj(V, F, "M_CrossSail", uvs=U, sharp=180)
    m.export(OUT, 32000, ao=0)


# =========================================================== lighthouse, observatory =====
def lighthouse():
    """Punta Este: 38 m of masonry, red and white bands, paint peeling off, gallery, glass lantern with its lens, door, stairs"""
    m = LM("egg_lighthouse")
    up = 11.0                                                                       # the tower stands well above the trees
    R = lambda h: 4.35 - 2.25 * (h / (20.6 + up)) + 0.55 * max(0, 1 - h / 1.6) ** 2      # noqa: E731

    def worn(c, n):
        v = nz(c.x, c.y, c.z, 0.55) + 0.6 * nz(c.x, c.y, c.z, 1.7)
        return max(0, 0.42 - c.z * 0.12) + max(0, nz(c.x, c.y, c.z * 0.25, 0.8)) * 0.5, min(1, max(0, (v - 0.30) * 4.5))
    wins = ((6.6, 0), (11.0, 180), (16.0, 0), (21.5, 180), (27.0, 0), (12.6, 90), (19.6, 270), (25.4, 90))

    def shaft(c, n):
        """as above, with rust that ran down from the window sills, the frames and the gallery"""
        g, w = worn(c, n)
        a = math.degrees(math.atan2(c.y, c.x))
        run = 0.0
        for h, b in wins:
            d, down = abs((a - b + 180) % 360 - 180) * math.pi / 180 * R(h), h - 0.8 - c.z
            if d < 0.75 and 0 < down < 5.0:
                run = max(run, (1 - down / 5.0) * (0.95 if 0.28 < d < 0.62 else 0.45) * (0.75 + 0.5 * nz(a * 0.12, h, 3.0)))
        down = 30.4 - c.z
        if 0 <= down < 6.5:
            s = nz(math.cos(math.radians(a)) * 7, math.sin(math.radians(a)) * 7, 11.0)
            run = max(run, (1 - down / (2.2 + 4.3 * max(0, s * 2))) * (0.35 + 1.1 * max(0, s)))
        return max(g, min(1.0, run)), w * (1 - 0.6 * min(1.0, run))
    bands = [(0.0, 4.4, 0)] + [(4.4 + 5.44 * k, 9.84 + 5.44 * k, 1 - k % 2) for k in range(5)]
    for z0, z1, red in bands:
        m.lathe([(h, R(h)) for h in frange(z0, z1, 0.34)], "M_LhRed" if red else "M_LhWhite", 100, sharp=50, col=shaft)
    for z0, z1, red in bands[1:]:                                                   # a course of stone stands out where the colours meet
        m.lathe([(z0 - 0.13, R(z0) - 0.02), (z0 - 0.10, R(z0) + 0.055), (z0 + 0.10, R(z0) + 0.055), (z0 + 0.14, R(z0) - 0.02)], "M_LhStone", 48, sharp=35)
    rnd = random.Random(21)
    for k in range(16):                                                             # cracks in the plaster
        a, z = rnd.uniform(0, 360), rnd.uniform(2.5, 27.0)
        for branch in range(2):
            pts, b, h = [], a, z
            for i in range(rnd.randint(7, 13) if not branch else 5):
                r_ = R(h) + 0.004
                pts.append((r_ * math.cos(math.radians(b)), r_ * math.sin(math.radians(b)), h))
                b += rnd.uniform(-1, 1) * 22 / r_ + (branch * 6)
                h += rnd.uniform(0.12, 0.42)
            m.tube(pts, lambda t: 0.028 * (1 - t) + 0.006, "M_LhCrack", n=3)
            a, z = b * 0.4 + a * 0.6, z + (h - z) * 0.4
    m.lathe([(-3.0, 5.9), (0.0, 5.7), (0.55, 5.65), (0.62, 5.5), (0.62, 4.0)], "M_LhStone", 36, sharp=35)
    low = len(m.objs)
    m.lathe([(19.5, 2.12), (19.7, 2.35), (20.1, 2.45), (20.5, 2.95), (20.75, 3.25), (21.0, 3.25), (21.0, 1.7)], "M_LhWhite", 36, sharp=35, col=worn)
    for k in range(18):                                                             # brackets under the gallery
        a = math.radians(k * 20)
        m.add(transform(box(2.1, 3.05, -0.11, 0.11, 19.55, 20.6), (0, 0, 0), (0, 0, math.degrees(a))), "M_LhWhite", sharp=20)
    for h in (21.45, 21.85, 22.2):
        m.tube([(3.12 * math.cos(a), 3.12 * math.sin(a), h) for a in [2 * math.pi * i / 36 for i in range(37)]], 0.035, "M_LhIron", n=5, caps=(False, False))
    for k in range(24):
        a = 2 * math.pi * k / 24
        m.tube([(3.12 * math.cos(a), 3.12 * math.sin(a), 20.95), (3.12 * math.cos(a), 3.12 * math.sin(a), 22.22)], 0.03, "M_LhIron", n=5)
    # lantern room: low wall, panes with bars, lens, copper roof with a ball and the lightning rod
    m.lathe([(21.0, 1.72), (21.95, 1.72), (22.0, 1.82), (22.08, 1.82), (22.08, 1.5)], "M_LhWhite", 24, sharp=35, col=worn)
    m.lathe([(22.05, 1.62), (24.55, 1.62)], "M_LhGlass", 12, sharp=10)
    for k in range(12):
        a = 2 * math.pi * k / 12
        x, y = 1.66 * math.cos(a), 1.66 * math.sin(a)
        m.tube([(x, y, 22.0), (x, y, 24.6)], 0.045, "M_LhIron", n=4)
        b = 2 * math.pi * (k + 1) / 12
        m.tube([(x, y, 23.3), (1.66 * math.cos(b), 1.66 * math.sin(b), 23.3)], 0.03, "M_LhIron", n=4)
    m.lathe([(24.5, 1.98), (24.62, 2.05), (24.75, 1.98), (25.2, 1.5), (25.7, 0.95), (26.1, 0.45), (26.25, 0.3), (26.35, 0.3), (26.5, 0.36), (26.7, 0.38), (26.9, 0.26), (27.0, 0.02)], "M_LhRoof", 24, sharp=40)
    m.tube([(0, 0, 26.9), (0, 0, 28.3)], (0.035, 0.012), "M_LhIron", n=5)
    m.lathe([(22.1, 0.35), (22.6, 0.35), (22.7, 0.55), (22.9, 0.66), (23.3, 0.72), (23.7, 0.66), (23.9, 0.55), (24.0, 0.2)], "M_LhLens", 16, sharp=12)
    for ob in m.objs[low:]:
        ob.data.transform(Matrix.Translation((0, 0, up)))
    # windows on two sides, door with a stone frame and steps, landward (+X)
    for h, a in wins:
        r = R(h)
        for b, sl in ((box(r - 0.35, r + 0.07, -0.34, 0.34, h - 0.62, h + 0.62), "M_LhGlass"), (box(r - 0.3, r + 0.13, -0.50, -0.34, h - 0.8, h + 0.8), "M_LhStone"),
                      (box(r - 0.3, r + 0.13, 0.34, 0.50, h - 0.8, h + 0.8), "M_LhStone"), (box(r - 0.3, r + 0.16, -0.56, 0.56, h + 0.62, h + 0.86), "M_LhStone"),
                      (box(r - 0.3, r + 0.24, -0.58, 0.58, h - 0.86, h - 0.64), "M_LhStone"), (box(r - 0.1, r + 0.1, -0.03, 0.03, h - 0.62, h + 0.62), "M_LhWhite"),
                      (box(r - 0.1, r + 0.1, -0.34, 0.34, h - 0.03, h + 0.03), "M_LhWhite")):
            m.add(transform(b, (0, 0, 0), (0, 0, a)), sl, sharp=20)
    m.add(box(4.0, 4.72, -0.62, 0.62, 0.6, 3.0), "M_LhDoor", sharp=20)
    for y in (-0.82, 0.82):
        m.block((4.62, y, 1.8), (0.6, 0.4, 2.5), slot="M_LhStone", bevel=0.03, rough=0.01, seed=int(y * 10) + 20, chip=0.1)
    m.block((4.67, 0, 3.22), (0.8, 2.3, 0.45), slot="M_LhStone", bevel=0.04, rough=0.01, seed=5, chip=0.1)
    for k in range(5):
        m.block((5.7 + 0.34 * k, 0, 0.36 - 0.17 * k), (0.42, 2.4 + 0.12 * k, 0.22 + 0.4), slot="M_LhStone", bevel=0.03, rough=0.012, seed=40 + k, chip=0.2)
    for k in range(60):                                                             # low wall of field stones round the plot
        a = math.radians(6 * k)
        if abs((k * 6 + 180) % 360 - 180) < 14 or nz(k * 0.3, 1.0) > 0.38:
            continue
        for j in range(2 if nz(k * 0.4, 5.0) > -0.25 else 1):
            m.block((8.6 * math.cos(a), 8.6 * math.sin(a), 0.05 + 0.42 * j), (0.55, 0.98, 0.5), (nz(k, j) * 14, nz(j, k) * 14, k * 6), "M_LhStone", 0.09, 0.05, 100 + k * 2 + j, 0.5, hide=("-z",))
    for k in range(14):
        a = k * 2.4
        m.block((6.4 * math.cos(a), 6.4 * math.sin(a), -0.1), (0.7, 0.5, 0.5), (k * 31, k * 17, k * 53), "M_LhStone", 0.09, 0.06, 300 + k, 0.7)
    m.export(OUT, 40000, ao=2.0)


def observatory():
    """Star house on the north hill: round building with pilasters and cornice, ribbed metal dome with an open slit, telescope, terrace"""
    m = LM("egg_observatory")

    def worn(c, n):
        return max(0, 0.45 - c.z * 0.2) + max(0, nz(c.x, c.y, c.z * 0.2, 0.7)) * 0.55, 0.0
    m.lathe([(-6.5, 9.9), (0.35, 9.5), (0.42, 9.35), (0.42, 5.5)], "M_ObBlocks", 40, sharp=35, col=worn)
    m.lathe([(0.4, 6.35), (1.1, 6.35), (1.2, 6.1), (1.2, 5.98)], "M_ObTrim", 48, sharp=35, col=worn)
    m.lathe([(h, 6.0) for h in frange(1.15, 5.35, 0.42)], "M_ObWall", 48, sharp=35, col=worn)
    m.lathe([(5.3, 5.98), (5.3, 6.15), (5.45, 6.45), (5.75, 6.55), (6.05, 6.55), (6.1, 6.3), (6.1, 5.9)], "M_ObTrim", 48, sharp=35, col=worn)
    for k in range(16):
        m.add(transform(box(5.9, 6.22, -0.28, 0.28, 1.2, 5.3), (0, 0, 0), (0, 0, k * 22.5 + 11.25)), "M_ObTrim", sharp=20, col=worn)
    m.lathe([(6.1, 6.05), (6.45, 6.05), (6.5, 6.25), (6.62, 6.25), (6.62, 5.8)], "M_LhIron", 40, sharp=35)
    # dome: 30 gores with raised seams; slit towards +X, shutters pushed to both sides
    Rd, z0 = 6.12, 6.55
    slit = 0.95
    n, nv = 30, 14
    rows = [math.radians(89.0 * j / nv) for j in range(nv + 1)]
    V, F, U = [], [], []
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for j in range(nv):
            P4 = [Vector((Rd * math.cos(e) * math.cos(a), Rd * math.cos(e) * math.sin(a), z0 + Rd * math.sin(e))) for a, e in ((a0, rows[j]), (a1, rows[j]), (a1, rows[j + 1]), (a0, rows[j + 1]))]
            c = sum(P4, Vector()) / 4
            if c.x > -0.6 and abs(c.y) < slit and rows[j] > 0.15:
                continue
            o = len(V)
            V += P4
            F.append((o, o + 1, o + 2, o + 3))
            U.append([(Rd * (a - a0 - math.pi / n) * math.cos(e) + 1.37 * i, Rd * e) for a, e in ((a0, rows[j]), (a1, rows[j]), (a1, rows[j + 1]), (a0, rows[j + 1]))])
    dome = m.obj(V, F, "M_ObDome", uvs=U, sharp=25, col=lambda c, nn: (0.0, max(0, nz(c.x * 1.6, c.y * 1.6, c.z * 0.3, 0.6) + 0.05) * 0.8))
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(dome.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-3)
    bm.to_mesh(dome.data)
    bm.free()
    for i in range(n):
        a = 2 * math.pi * i / n
        pts = [(Rd * 1.004 * math.cos(e) * math.cos(a), Rd * 1.004 * math.cos(e) * math.sin(a), z0 + Rd * 1.004 * math.sin(e)) for e in rows[::2]]
        pts = [p for p in pts if not (p[0] > -0.6 and abs(p[1]) < slit)]
        if len(pts) > 2:
            m.tube(pts, 0.05, "M_ObDome", n=4, caps=(False, False))
    for s in (1, -1):                                                               # frames and shutters of the slit
        arc = [math.radians(e) for e in range(8, 96, 7)]
        rr = math.sqrt(Rd * Rd - slit * slit)
        m.tube([(rr * math.cos(e) * 1.0, s * slit, z0 + rr * math.sin(e)) for e in arc], 0, "M_ObDome", n=4, shape=lambda i, t: [(0.09, 0.2), (-0.09, 0.2), (-0.09, -0.2), (0.09, -0.2)], sharp=30)
        V, F, U = [], [], []
        for i, e in enumerate(arc):
            for w in (0.0, 1.15):
                y = s * (slit + 0.08 + w)
                q = math.sqrt(max(0.1, (Rd + 0.16) ** 2 - y * y))
                V.append((q * math.cos(e), y, z0 + q * math.sin(e)))
        for i in range(len(arc) - 1):
            q = (2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2)
            F.append(q if s > 0 else tuple(reversed(q)))
            U.append([(i * 0.75, 0), (i * 0.75, 1.15), (i * 0.75 + 0.75, 1.15), (i * 0.75 + 0.75, 0)])
        m.obj(V, F, "M_ObDome", uvs=U, sharp=30)
    m.lathe([(6.45, 6.0), (6.45, 0.0)], "M_LhIron", 24, sharp=30)          # floor of the dome room: no look through the building
    # telescope looking out of the slit
    d = Vector((0.66, 0, 0.75)).normalized()
    c0 = Vector((-0.6, 0, 7.2))
    m.lathe([(6.0, 2.0), (6.15, 2.0), (6.15, 0.7), (7.0, 0.55), (7.2, 0.0)], "M_LhIron", 16, sharp=30)
    for a, b, r in ((-1.2, 0.8, 0.62), (0.8, 5.6, 0.50), (5.6, 5.9, 0.60)):
        m.tube([c0 + d * a, c0 + d * b], r, "M_ObTube", n=18, sharp=40)
    m.tube([c0 + d * 5.86, c0 + d * 5.92], 0.5, "M_LhGlass", n=18, sharp=40)
    m.tube([c0 + d * -1.6 + Vector((0, 0.75, 0)), c0 + d * 1.4 + Vector((0, 0.75, 0))], 0.1, "M_ObTube", n=8)
    # portal, windows, terrace stairs, balustrade with gaps
    m.add(box(5.9, 6.2, -0.8, 0.8, 0.42, 2.9), "M_LhDoor", sharp=20)
    for s in (1, -1):
        m.lathe([(0.42, 0.3), (0.6, 0.3), (0.65, 0.22), (3.0, 0.19), (3.05, 0.3), (3.2, 0.3)], "M_ObTrim", 12, center=(7.4, s * 1.35, 0), sharp=35, col=worn)
    m.add(box(5.9, 7.9, -1.85, 1.85, 3.2, 3.55), "M_ObTrim", sharp=20, col=worn)
    m.add(([(5.95, -1.95, 3.55), (8.0, -1.95, 3.55), (5.95, 1.95, 3.55), (8.0, 1.95, 3.55), (5.95, 0, 4.35), (8.0, 0, 4.35)], [(0, 2, 4), (1, 5, 3), (0, 4, 5, 1), (2, 3, 5, 4), (0, 1, 3, 2)]), "M_ObTrim", sharp=20)
    for k in range(16):
        a = k * 22.5
        if k in (0,):
            continue
        for b, sl in ((box(5.95, 6.04, -0.42, 0.42, 2.2, 4.1), "M_LhGlass"), (box(5.95, 6.16, -0.58, 0.58, 4.1, 4.35), "M_ObTrim"), (box(5.95, 6.22, -0.62, 0.62, 1.98, 2.2), "M_ObTrim"),
                      (box(5.95, 6.1, -0.03, 0.03, 2.2, 4.1), "M_ObTrim"), (box(5.95, 6.1, -0.42, 0.42, 3.1, 3.16), "M_ObTrim")):
            m.add(transform(b, (0, 0, 0), (0, 0, a)), sl, sharp=20)
    for k in range(9):                                                              # each step: riser set back in the shade, tread with a nose
        x, z = 9.55 + 0.46 * k, 0.40 - 0.235 * k
        m.block((x, 0, z - 0.45), (0.50, 3.3, 0.9), slot="M_ObStone", bevel=0.02, rough=0.008, seed=k, chip=0.1)
        for j in (-1, 0, 1):
            m.block((x + 0.03, j * 1.14, z - 0.035), (0.55, 1.12, 0.10), (0, nz(k, j) * 1.5, 0), "M_ObTread", 0.025, 0.008, 50 + 3 * k + j, 0.25)
    for s in (1, -1):                                                               # cheeks with a coping, a pillar at the end
        y0, y1 = s * 1.92 - 0.21, s * 1.92 + 0.21
        side_ = [(9.35, 0.62), (9.75, 0.62), (13.6, -1.35), (13.6, -2.6), (9.35, -2.6)]                 # one plastered wall that falls with the steps
        m.add(([(x, y0, z) for x, z in side_] + [(x, y1, z) for x, z in side_], [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9)] + [(i, (i + 1) % 5, (i + 1) % 5 + 5, i + 5) for i in range(5)]), "M_ObTrim", sharp=20, col=worn)
        cope = [(9.30, 0.62), (9.78, 0.62), (13.66, -1.365)]
        m.tube([(x, s * 1.92, z + 0.05) for x, z in cope], 0, "M_ObTrim", n=4, shape=lambda i, t: [(0.28, 0.06), (-0.28, 0.06), (-0.28, -0.06), (0.28, -0.06)], sharp=30, col=worn)
        a_ = math.radians(s * 13.2)                                                 # the railing ends at a pillar
        m.add(transform(box(-0.24, 0.24, -0.24, 0.24, 0.40, 1.44), (9.1 * math.cos(a_), 9.1 * math.sin(a_), 0), (0, 0, s * 13.2)), "M_ObTrim", sharp=20, col=worn)
        m.add(transform(box(-0.31, 0.31, -0.31, 0.31, 1.44, 1.54), (9.1 * math.cos(a_), 9.1 * math.sin(a_), 0), (0, 0, s * 13.2)), "M_ObTrim", sharp=20, col=worn)
        m.block((13.75, s * 1.92, -1.2), (0.62, 0.62, 2.2), slot="M_ObTrim", bevel=0.03, rough=0.004, seed=99 + s, chip=0.2)
    for k in range(48):
        a = 2 * math.pi * k / 48
        if abs((k * 7.5 + 180) % 360 - 180) < 13:
            continue
        m.lathe([(0.42, 0.14), (0.5, 0.14), (0.55, 0.08), (0.75, 0.13), (1.0, 0.07), (1.12, 0.13), (1.2, 0.13)], "M_ObTrim", 6, center=(9.1 * math.cos(a), 9.1 * math.sin(a), 0), sharp=60)
    m.tube([(9.1 * math.cos(math.radians(x)), 9.1 * math.sin(math.radians(x)), 1.28) for x in range(13, 348, 5)], 0, "M_ObTrim", n=4,
           shape=lambda i, t: [(0.2, 0.09), (-0.2, 0.09), (-0.2, -0.09), (0.2, -0.09)], sharp=30, col=worn)
    m.export(OUT, 40000, ao=2.0)


# =========================================================== Electra =====
def electra():
    """Lockheed 10E Electra (Earhart), 1:1, 11.8 m x 16.8 m: aluminium with rivets and corrosion (painted textures), roof torn open
    over the cabin, left wing tip gone, cowlings open, bent propellers. Belly on the sand."""
    m = LM("egg_electra")
    st = [(5.9, 0.03, 0.03, 0.95), (5.75, 0.3, 0.33, 0.66), (5.4, 0.52, 0.58, 0.42), (4.8, 0.67, 0.78, 0.28), (4.0, 0.75, 0.88, 0.2), (2.8, 0.78, 0.93, 0.18), (0.5, 0.78, 0.93, 0.2),
          (-1.5, 0.72, 0.86, 0.3), (-3.2, 0.56, 0.67, 0.55), (-4.8, 0.35, 0.44, 0.88), (-5.8, 0.15, 0.19, 1.15), (-6.05, 0.03, 0.04, 1.28)]

    def sm(x, c):
        i = max(0, min(len(T_) - 1, int((x + 6.05) / 0.05)))
        return T_[i][c]
    xs = np.arange(-6.05, 5.951, 0.05)
    tab = sorted(st)
    T_ = np.stack([xs] + [np.interp(xs, [r[0] for r in tab], [r[c] for r in tab]) for c in (1, 2, 3)], 1)
    for c in (1, 2, 3):
        for _ in range(10):
            T_[1:-1, c] = (T_[:-2, c] + 2 * T_[1:-1, c] + T_[2:, c]) / 4
    n = 36
    X = frange(-6.05, 5.9, 0.16)
    V, F, U = [], [], []
    for x in X:
        w, h, zb = sm(x, 1), sm(x, 2), sm(x, 3)
        for k in range(n + 1):
            a = 2 * math.pi * k / n
            c, s = math.cos(a), math.sin(a)
            hump = 0.24 * math.exp(-((x - 3.35) / 0.95) ** 2) * max(0, s) ** 3                      # cockpit roof
            V.append((x, w * math.copysign(abs(c) ** 0.84, c), zb + h + (h + hump) * math.copysign(abs(s) ** 0.84, s)))
    hole = lambda x, a: (abs(x + 1.15 + 0.5 * nz(a * 3, x, 0)) < 1.0 + 0.8 * nz(x * 1.5, a * 2, 5.0) and 22 < a < 118 + 40 * nz(x, 2.0, 1.0, 1.3)) or \
        (abs(x - 4.35) < 0.30 and 60 < a < 88)      # noqa: E731
    for i in range(len(X) - 1):
        for k in range(n):
            if hole((X[i] + X[i + 1]) / 2, (k + 0.5) * 360 / n):
                continue
            q = [(i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)]
            F.append(tuple(a * (n + 1) + b for a, b in q))
            U.append([((X[a] + 6.05) / 12.0, b / n) for a, b in q])
    grow = lambda c, nn: (max(0, nz(c.x, c.y, c.z, 0.8) * 0.7 + 0.12 * nn.z), 0.0)      # noqa: E731
    m.obj(V, [tuple(reversed(f)) for f in F], "M_ElectraBody", uvs=[list(reversed(u)) for u in U], sharp=60, col=grow)
    for k, x in enumerate(frange(-3.4, 1.0, 0.44)):                                 # frames and floor inside
        w, h, zb = sm(x, 1), sm(x, 2), sm(x, 3)
        m.tube([(x, w * 0.965 * math.copysign(abs(math.cos(a)) ** 0.84, math.cos(a)), zb + h + h * 0.965 * math.copysign(abs(math.sin(a)) ** 0.84, math.sin(a)))
                for a in [2 * math.pi * j / 22 for j in range(23)]], 0, "M_ElectraInside", n=4, shape=lambda i, t: [(0.03, 0.035), (-0.03, 0.035), (-0.03, -0.035), (0.03, -0.035)], sharp=30)
    for a in (35, 60, 85, 110):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.tube([(x, sm(x, 1) * 0.955 * math.copysign(abs(c) ** 0.84, c), sm(x, 3) + sm(x, 2) * (1 + 0.955 * abs(s) ** 0.84)) for x in frange(-3.3, 0.9, 0.7)], 0.022, "M_ElectraInside", n=4)
    m.add(box(-2.3, 2.6, -0.6, 0.6, 0.55, 0.62), "M_ElectraInside", sharp=20)
    for x in (-1.9, -0.6, 0.7):
        for s in (1, -1):
            m.add(box(x - 0.25, x + 0.25, s * 0.36 - 0.2, s * 0.36 + 0.2, 0.62, 1.0), "M_ElectraInside", sharp=20)
            m.add(transform(box(-0.05, 0.05, -0.2, 0.2, 0.0, 0.65), (x - 0.27, s * 0.36, 0.95), (0, -12, 0)), "M_ElectraInside", sharp=20)
    dih = math.tan(math.radians(5))
    secs = [(1.75, 0.45, 0.62, 3.1, 0.17), (1.6, 2.6, 0.62 + 2.0 * dih, 2.75, 0.155), (1.25, 5.2, 0.62 + 4.6 * dih, 2.05, 0.13), (0.95, 8.1, 0.62 + 7.5 * dih, 1.35, 0.1), (0.75, 8.38, 0.62 + 7.8 * dih, 0.8, 0.07)]

    def wing_at(y):
        ys = [s[1] for s in secs]
        return [float(np.interp(y, ys, [s[c] for s in secs])) for c in (0, 2, 3, 4)]
    for s in (1, -1):
        end = 6.55 if s > 0 else 8.38
        ys = frange(0.45, end, 0.3)
        V, F, U = [], [], []
        for y in ys:
            le, z, ch, th = wing_at(y)
            for ax, az in airfoil(ch, th, 18, 0.02):
                jag = 0.35 * nz(ax * 3, 1.0, 2.0) if s > 0 and y > end - 0.05 else 0.0
                V.append((le + ax, s * (y + jag), z + az))
        k_ = 18
        for i in range(len(ys) - 1):
            for j in range(k_):
                b = (j + 1) % k_
                q = [(i, j), (i, b), (i + 1, b), (i + 1, j)]
                F.append(tuple(a * k_ + c for a, c in q))
                U.append([((V[a * k_ + c][0] + 1.5) / 3.4, (abs(V[a * k_ + c][1]) / 8.5 * 0.5 + (0.0 if s > 0 else 0.5))) for a, c in q])
        # normals: the first section's upper face must look up
        up = (Vector(V[F[2][1]]) - Vector(V[F[2][0]])).cross(Vector(V[F[2][3]]) - Vector(V[F[2][0]])).z > 0
        if not up:
            F, U = [tuple(reversed(f)) for f in F], [list(reversed(u)) for u in U]
        m.obj(V, F, "M_ElectraWing", uvs=U, sharp=60, col=grow)
        if s > 0:                                                                       # spars that stick out of the torn wing
            for dx in (-0.45, -1.1):
                le, z, ch, th = wing_at(6.4)
                m.tube([(le + dx, 6.3, z + 0.02), (le + dx - 0.05, 7.0 - dx * 0.2, z + 0.10), (le + dx - 0.12, 7.35 - dx * 0.3, z - 0.02)], 0, "M_ElectraInside", n=4,
                       shape=lambda i, t: [(0.025, 0.08), (-0.025, 0.08), (-0.025, -0.08), (0.025, -0.08)], sharp=30)
            for y_, cut_ in ((6.35, 1.0), (6.62, 0.95), (6.90, 0.72), (7.16, 0.50)):          # ribs, the outer ones broken off
                le, z, ch, th = wing_at(y_)
                out_ = [(le + ax * 0.96 - 0.02, y_, z + az * 0.92) for ax, az in airfoil(ch, th, 18, 0.02) if ax > -ch * cut_]
                m.tube(out_, 0, "M_ElectraInside", n=4, shape=lambda i, t: [(0.022, 0.03), (-0.022, 0.03), (-0.022, -0.03), (0.022, -0.03)], sharp=30)
                for f_ in (0.25, 0.45, 0.65):
                    if f_ < cut_ - 0.1:
                        m.tube([(le - ch * f_, y_, z + ch * th * 0.42), (le - ch * (f_ + 0.10), y_, z - ch * th * 0.38)], 0.014, "M_ElectraInside", n=4)
        else:
            le, z, ch, th = wing_at(8.38)
            m.tube([(le - 0.05, -8.36, z), (le - 0.4, -8.5, z + 0.01), (le - 0.78, -8.36, z)], 0.03, "M_AluTile", n=6)
        # engine: cowling ring, nine cylinders, hub, bent blades
        zc, y0 = 0.62 + 2.0 * dih + 0.12, s * 2.6
        lx = lambda prof, sl, nn=22, **k: m.loft([[(x, y0 + r * math.cos(2 * math.pi * j / nn), zc + r * math.sin(2 * math.pi * j / nn)) for j in range(nn)] for x, r in prof], sl, caps=(False, False), **k)      # noqa: E731,B023
        lx([(2.55, 0.50), (3.2, 0.50), (3.42, 0.49), (3.50, 0.545), (3.42, 0.60), (3.2, 0.625), (2.6, 0.62), (1.6, 0.54), (0.4, 0.43), (-0.8, 0.22), (-1.4, 0.03)], "M_AluTile", col=grow, sharp=50)
        for j in range(9):
            a = 2 * math.pi * j / 9
            m.tube([(3.12, y0 + 0.12 * math.cos(a), zc + 0.12 * math.sin(a)), (3.12, y0 + 0.47 * math.cos(a), zc + 0.47 * math.sin(a))], 0.085, "M_ElectraEngine", n=7, sharp=50)
        lx([(3.0, 0.22), (3.3, 0.22), (3.45, 0.12), (3.8, 0.1), (3.85, 0.0)], "M_ElectraEngine", 12, sharp=50)
        lx([(2.75, 0.5), (2.76, 0.0)], "M_ElectraInside", 12)
        for k in range(2):
            a = math.radians(70 + 180 * k + (35 if s > 0 else 0))
            dv = Vector((0, math.cos(a), math.sin(a)))
            tw = Vector((0, -math.sin(a), math.cos(a)))
            rg = []
            for i in range(9):
                t = i / 8
                p = Vector((3.68, y0, zc)) + dv * (0.08 + 1.3 * t) + Vector((-0.95 * t ** 2.2, 0, 0)) * (1.0 if s > 0 or k else 0.15)
                ch, thk = 0.13 * (0.55 + 1.1 * math.sin(math.pi * min(1, 0.12 + 0.86 * t))) , 0.028 * (1 - 0.6 * t)
                pt = math.radians(62 - 40 * t)
                cx = tw * math.cos(math.pi / 2 - pt) + Vector((1, 0, 0)) * math.sin(math.pi / 2 - pt)
                nx = cx.cross(dv)
                rg.append([p + cx * (ch * math.cos(b)) + nx * (thk * math.sin(b)) for b in [2 * math.pi * j / 8 for j in range(8)]])
            m.loft(rg, "M_ElectraProp", sharp=60)
    # tail: stabiliser and the two oval fins
    for s in (1, -1):
        rg = []
        for le, y, ch, th in ((-4.85, 0.0, 1.35, 0.1), (-5.0, 2.0, 1.15, 0.09), (-5.15, 3.2, 0.95, 0.08), (-5.25, 3.38, 0.6, 0.06)):
            rg.append([(le + ax, s * y, 1.55 + az) for ax, az in airfoil(ch, th, 14)])
        m.loft(rg, "M_AluTile", caps=(False, True), swap=True, sharp=50, col=grow)
        rg = []
        for off, k in ((-0.055, 0.9), (-0.04, 1.0), (0.04, 1.0), (0.055, 0.9)):
            rg.append([(-5.75 + 0.66 * k * math.cos(2 * math.pi * j / 26) - 0.08 * math.sin(2 * math.pi * j / 26), s * 3.1 + off, 1.62 + 0.86 * k * math.sin(2 * math.pi * j / 26)) for j in range(26)])
        ob = m.loft(rg, "M_AluTile", sharp=40, col=grow)
        box_uv(ob.data)
    m.tube([(3.0, 0, 1.95), (2.7, 0, 2.45)], (0.045, 0.02), "M_AluTile", n=6)
    m.tube([(2.72, 0, 2.42), (-1.6, 0.35, 2.15), (-3.1, 0.55, 1.5)], 0.008, "M_ElectraProp", n=3)      # antenna wire, one end down
    m.export(OUT, 32000, ao=1.2, samples=20)
    # the wing tip that broke off
    m = LM("egg_electra_tip")
    rg = []
    for y in frange(6.75, 8.38, 0.27):
        le, z, ch, th = wing_at(y)
        rg.append([(le + ax - 0.4, y - 7.5 + (0.3 * nz(ax * 3, 4.0) if y < 6.8 else 0), az) for ax, az in airfoil(ch, th, 16, 0.02)])
    m.loft(rg, "M_AluTile", caps=(False, True), swap=True, sharp=50, col=grow)
    m.export(OUT, 2000, ao=0)


# =========================================================== Catalina =====
def catalina():
    """PBY-5A Catalina, 1:1: hull 19.5 m, wing 31.7 m on a pylon, blisters, floats down, two engines with fourteen cylinders each. Lies on the floor of the lagoon with the back,
    wing, engines and tail out of the water (local z 2.2 = sea). Painted textures: Tools/make_landmark_textures.py catalina"""
    m = LM("egg_catalina")
    st = [(9.75, 0.06, 2.0, 1.45), (9.4, 0.55, 2.4, 0.8), (8.6, 0.9, 2.62, 0.38), (7.0, 1.05, 2.75, 0.12), (5.0, 1.1, 3.0, 0.02), (3.0, 1.1, 3.08, 0.0), (0.0, 1.1, 3.0, 0.0), (-0.55, 1.07, 2.97, 0.0),
          (-0.75, 1.05, 2.96, 0.38), (-3.0, 0.96, 2.88, 0.62), (-5.0, 0.76, 2.8, 1.12), (-7.0, 0.52, 2.76, 1.68), (-8.6, 0.34, 2.8, 2.1), (-9.85, 0.12, 2.86, 2.45)]

    def grow(c, n):
        """weed and shells at the water and below it, a little moss in the shade above"""
        g = 0.5 + 0.5 * nz(c.x * 0.8, c.y * 0.8, c.z, 1.0)
        return min(1.0, max(0.0, 1.0 - max(0.0, c.z - 2.2) / (0.14 + 0.30 * g))) * 0.95 + 0.22 * max(0.0, nz(c.x, c.y, c.z, 0.6)), 0.0
    n = 40
    X = frange(-9.85, 9.75, 0.2)
    V, F, U = [], [], []
    for x in X:
        w, zt, zb = cr(st, x, 1), cr(st, x, 2), cr(st, x, 3)
        h = (zt - zb) / 2
        for k in range(n + 1):
            a = 2 * math.pi * k / n
            c, s = math.cos(a), math.sin(a)
            y = w * math.copysign(abs(c) ** 0.77, c)
            z = zb + h + h * math.copysign(abs(s) ** 0.77, s) + 0.46 * math.exp(-((x - 5.55) / 0.75) ** 2) * max(0, s) ** 4          # the cockpit stands up from the back
            V.append((x, y, max(z, zb + 0.38 * abs(y)) if s < 0 else z))
    for i in range(len(X) - 1):
        for k in range(n):
            q = [(i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)]
            F.append(tuple(reversed([a * (n + 1) + b for a, b in q])))
            U.append(list(reversed([((X[a] + 9.85) / 19.6, b / n) for a, b in q])))
    m.obj(V, F, "M_PbyBody", uvs=U, sharp=60, col=grow)
    for s in (1, -1):                                                                # waist blisters with their frames
        c_ = Vector((-3.6, s * 0.80, 2.28))
        m.add(ellipsoid(tuple(c_), (1.02, 0.50, 0.70), 24, 14), "M_PbyGlass", sharp=180)
        for ph in (-60, -20, 20, 60):
            sx, kx = 1.035 * math.sin(math.radians(ph)), math.cos(math.radians(ph))
            m.tube([(c_.x + sx, c_.y + s * 0.515 * kx * math.cos(t), c_.z + 0.72 * kx * math.sin(t)) for t in [math.radians(-80 + 20 * i) for i in range(9)]], 0.022, "M_PbyTile", n=5, col=grow)
        m.tube([(c_.x + 1.04 * math.cos(t), c_.y + s * 0.52 * math.sin(t), c_.z) for t in [math.radians(10 + 20 * i) for i in range(9)]], 0.022, "M_PbyTile", n=5, col=grow)
    m.add(ellipsoid((8.95, 0, 2.52), (0.52, 0.46, 0.42), 20, 10), "M_PbyGlass", sharp=180)          # bow turret, half open
    m.tube([(9.15, 0.12, 2.80), (10.0, 0.14, 2.98)], 0.022, "M_ElectraProp", n=6)
    # pylon
    rg = []
    for le, z, ch, th in ((3.6, 2.45, 7.4, 0.24), (3.1, 2.95, 6.2, 0.21), (2.7, 3.5, 5.2, 0.21), (2.6, 3.95, 4.9, 0.27), (2.75, 4.30, 5.0, 0.44), (2.8, 4.62, 4.9, 0.60)):
        rg.append([(le + ax, y_, z) for ax, y_ in airfoil(ch, th, 24)])
    m.loft(rg, "M_PbyTile", sharp=60, col=grow)

    def panel(secs, s, v0, v1, slot="M_PbyWing", upright=False, nn=40):
        """a wing or fin; secs = (front edge x, distance outwards, height, chord, thickness); u = chord from the straight rear edge of the picture, v along it"""
        ax_ = [airfoil(ch, th, nn, 0.0 if upright else 0.03) for _, _, _, ch, th in secs]
        V, F, U = [], [], []
        L = max(q[1] for q in secs) - secs[0][1]
        for (le, o, z, ch, th), prof in zip(secs, ax_):
            for a, b in prof:
                V.append((le + a, b, o) if upright else (le + a, s * o, z + b))
        for i in range(len(secs) - 1):
            for j in range(nn):
                b = (j + 1) % nn
                q = [(i, j), (i, b), (i + 1, b), (i + 1, j)]
                F.append(tuple(a * nn + c for a, c in q))
                U.append([(((ax_[a][c][0] + secs[a][3]) / 4.6), (v0 + (v1 - v0) * (secs[a][1] - secs[0][1]) / L) / 40.6) for a, c in q])
        e = len(secs) - 1                                                               # the tip closed with a fan of strips
        for j in range(nn // 2 - 1):
            q = [(e, j), (e, nn - j if j else 0), (e, nn - j - 1), (e, j + 1)]
            q = q if j else [(e, 0), (e, nn - 1), (e, 1)]
            F.append(tuple(a * nn + c for a, c in q))
            U.append([(((ax_[a][c][0] + secs[a][3]) / 4.6), v1 / 40.6) for a, c in q])
        vol = sum(Vector(V[f[0]]).dot(Vector(V[f[i]]).cross(Vector(V[f[i + 1]]))) for f in F for i in range(1, len(f) - 1))
        if vol < 0:
            F, U = [tuple(reversed(f)) for f in F], [list(reversed(u)) for u in U]
        m.obj(V, F, slot, uvs=U, sharp=60, col=grow)
    wsec = [(2.6, 0.0, 4.5, 4.4, 0.18), (2.6, 9.0, 4.5, 4.4, 0.17), (2.30, 13.2, 4.5, 3.3, 0.15)] + [(2.30 - 0.12 * q - 1.35 * (1 - math.sqrt(1 - q * q)), 13.2 + 2.68 * q, 4.5, 3.3 - 0.35 * q - 2.75 * (1 - math.sqrt(1 - q * q)), 0.15 - 0.05 * q) for q in (0.2, 0.4, 0.55, 0.7, 0.8, 0.88, 0.94, 0.98, 1.0)]
    fine_ = lambda S, step: [tuple(float(np.interp(o, [q[1] for q in S], [q[c] for q in S])) if c != 1 else o for c in range(5))      # noqa: E731
                             for o in sorted({round(v_, 3) for a_, b_ in zip(S, S[1:]) for v_ in frange(a_[1], b_[1], step)})]
    for s in (1, -1):
        panel(fine_(wsec, 1.5), s, 0.0 if s > 0 else 16.0, 15.98 if s > 0 else 31.98)
        panel(fine_([(-8.0, 0.0, 4.05, 2.1, 0.10), (-8.25, 3.0, 4.05, 1.8, 0.09), (-8.55, 4.2, 4.05, 1.2, 0.08), (-8.75, 4.4, 4.05, 0.6, 0.06)], 1.0), s, 36.0, 40.5)
        for x0 in (0.2, 1.4):                                                           # struts of the wing, faired
            m.tube([(x0, s * 0.95, 2.5), (x0 + 0.3, s * 5.4, 4.42)], 0, "M_PbyTile", n=8, shape=lambda i, t: [(0.05 * math.cos(b), 0.15 * math.sin(b)) for b in [2 * math.pi * k / 8 for k in range(8)]], sharp=60, col=grow)
        # engine: cowling with its lip and flaps, two rows of seven cylinders, gearbox, bent propeller
        zc, y0 = 4.72, s * 3.75
        lx = lambda prof, sl, nn=28, **k: m.loft([[(x, y0 + r * math.cos(2 * math.pi * j / nn), zc + r * math.sin(2 * math.pi * j / nn)) for j in range(nn)] for x, r in prof], sl, caps=(False, False), **k)      # noqa: E731,B023
        lx([(4.05, 0.66), (4.9, 0.67), (5.12, 0.66), (5.22, 0.72), (5.12, 0.79), (4.85, 0.83), (4.05, 0.82), (4.03, 0.80)], "M_PbyTile", col=grow, sharp=50)
        lx([(4.10, 0.70), (3.2, 0.72), (1.6, 0.62), (0.0, 0.46), (-1.2, 0.24), (-1.8, 0.03)], "M_PbyTile", col=grow, sharp=50)
        for r_, x_, o_ in ((0, 4.78, 0.0), (1, 4.45, 0.5)):
            for j in range(7):
                a = 2 * math.pi * (j + o_) / 7
                ca, sa = math.cos(a), math.sin(a)
                m.tube([(x_, y0 + 0.18 * ca, zc + 0.18 * sa), (x_, y0 + 0.64 * ca, zc + 0.64 * sa)], lambda t: 0.105 if int(t * 13.99) % 2 else 0.080, "M_ElectraEngine", n=8, sharp=30)
                m.tube([(x_ + 0.12, y0 + (0.16 * ca - 0.06 * sa), zc + (0.16 * sa + 0.06 * ca)), (x_ + 0.13, y0 + (0.60 * ca - 0.06 * sa), zc + (0.60 * sa + 0.06 * ca))], 0.014, "M_ElectraProp", n=5)
        lx([(4.55, 0.25), (4.95, 0.25), (5.08, 0.17), (5.32, 0.14), (5.52, 0.11), (5.56, 0.0)], "M_PbyTile", 16, sharp=50)
        lx([(4.20, 0.68), (4.21, 0.0)], "M_ElectraInside", 16)
        for k in range(3):
            a = math.radians(20 * s + 120 * k)
            dv, tw = Vector((0, math.cos(a), math.sin(a))), Vector((0, -math.sin(a), math.cos(a)))
            rg = []
            for i in range(11):
                t = i / 10
                p = Vector((5.36, y0, zc)) + dv * (0.10 + 1.65 * t) + Vector((-0.55 * t ** 2.4, 0, 0)) * (1.0 if dv.z < 0.1 else 0.05)
                ch, thk = 0.16 * (0.5 + 1.1 * math.sin(math.pi * min(1, 0.12 + 0.84 * t))), 0.030 * (1 - 0.6 * t)
                pt = math.radians(62 - 40 * t)
                cx = tw * math.cos(math.pi / 2 - pt) + Vector((1, 0, 0)) * math.sin(math.pi / 2 - pt)
                nx = cx.cross(dv)
                rg.append([p + cx * (ch * math.cos(b)) + nx * (thk * math.sin(b)) for b in [2 * math.pi * j / 8 for j in range(8)]])
            m.loft(rg, "M_ElectraProp", sharp=60)
        # float under the wing tip
        fl = [(2.1, 0.02), (1.8, 0.28), (1.1, 0.46), (0.0, 0.5), (-1.2, 0.36), (-2.0, 0.04)]
        m.loft([[(0.6 + x, s * 13.6 + r * math.cos(2 * math.pi * j / 18), 2.45 + 0.8 * r * math.sin(2 * math.pi * j / 18)) for j in range(18)] for x, r in fl], "M_PbyTile", col=grow, sharp=180)
        for x0 in (0.0, 1.2):
            m.tube([(x0, s * 13.6, 2.7), (x0 + 0.4, s * 13.0, 4.4)], 0.06, "M_PbyTile", n=6, col=grow)
        m.tube([(0.0, s * 13.6, 2.75), (1.6, s * 13.0, 4.4)], 0.015, "M_ElectraProp", n=4)
    fin = [(-7.0, 2.6, 0, 3.2, 0.12), (-7.9, 4.2, 0, 2.5, 0.12), (-8.5, 5.4, 0, 1.9, 0.11), (-8.72, 5.75, 0, 1.6, 0.10), (-8.95, 6.02, 0, 1.25, 0.10), (-9.12, 6.17, 0, 0.92, 0.09), (-9.30, 6.25, 0, 0.55, 0.08)]
    panel(fine_(fin, 0.8), 1, 32.0, 35.95, upright=True)
    m.tube([(5.0, 0, 3.30), (4.9, 0, 4.05)], (0.035, 0.015), "M_ElectraProp", n=6)               # aerial: mast, wires to the fin
    m.tube([(4.92, 0, 4.0), (-2.0, 0.0, 5.05), (-9.0, 0.0, 6.2)], 0.008, "M_ElectraProp", n=3)
    m.export(OUT, 34000, ao=1.2, samples=20)


# =========================================================== animals =====
def shark():
    """Tiger shark, 5.2 m, one skin from the snout to the tips of the tail; swims just under the surface so that only the back fin and the tip
    of the tail cut through it: these are the mesh, the body is a soft dark shape on the surface (wake). landmarks.special("shark") draws the skin."""
    m = LM("egg_shark")
    prof = [(2.70, 0.17, 0.105, 0.02), (2.5, 0.235, 0.145, 0.015), (2.2, 0.34, 0.235, 0.0), (1.7, 0.45, 0.38, -0.02), (1.0, 0.53, 0.51, -0.03), (0.3, 0.52, 0.53, -0.02), (-0.5, 0.42, 0.43, 0.0),
            (-1.2, 0.28, 0.29, 0.03), (-1.8, 0.165, 0.18, 0.06), (-2.2, 0.115, 0.115, 0.09), (-2.6, 0.07, 0.085, 0.13)]
    T = sorted(prof)
    xs = np.linspace(-2.7, 2.7, 271)
    tab = [np.interp(xs, [r[0] for r in T], [r[c] for r in T]) for c in (1, 2, 3)]
    for t_ in tab:
        for _ in range(60):
            t_[1:-1] = (t_[:-2] + 2 * t_[1:-1] + t_[2:]) / 4
    g = lambda x, c: float(np.interp(x, xs, tab[c - 1]))      # noqa: E731
    bend = lambda x: 0.05 * (1.0 - x) ** 2 * (1 if x < 1.0 else -0.35) - 0.10 * math.sin(max(0.0, 0.2 - x) * 1.5)      # noqa: E731
    z0 = -0.62
    TRIM = -0.04          # under it nothing is built: the body is a soft dark shape on the surface (foam, wake)
    F = Field((-3.55, -1.5, -1.62), (2.8, 1.5, 0.72), 0.028)          # straight; the swing of the body comes at the end
    w, h, c = (np.interp(F.x, xs, t_) for t_ in tab)
    snout = np.sqrt(np.clip((2.70 - F.x) / 0.30, 0.03, 1))
    w, h = w * snout, h * snout
    dy, dz = np.abs(F.y) / w, (F.z - z0 - c) / np.where(F.z > z0 + c, h, h * 0.94)
    f = ((dy ** 2.15 + np.abs(dz) ** 2.15) ** (1 / 2.15) - 1) * np.minimum(w, h)
    f = np.maximum(f, np.maximum(F.x - 2.66, -2.68 - F.x))

    def outline(chord, span, sweep, bow, tail):
        """leading edge bowed forwards, trailing edge hollow, a free tip behind the root"""
        lead = [(chord * 0.55 * (1 - t) - sweep * t + bow * math.sin(math.pi * t), span * t) for t in [i / 12 for i in range(13)]]
        q = lead[-1]
        back = [(q[0] + (-chord * 0.42 - q[0]) * t + tail * math.sin(math.pi * t) ** 0.8, span * (1 - t) + 0.02) for t in [i / 10 for i in range(1, 11)]]
        return [(chord * 0.60, -0.12)] + lead + back + [(-chord * 0.62, 0.05), (-chord * 0.58, -0.05), (-chord * 0.30, -0.12)]

    def fin(at, up, poly, th, k=0.07):
        """at = middle of the root, up = direction of the span (y, z)"""
        nonlocal f
        L = math.hypot(*up)
        ey, ez = up[0] / L, up[1] / L
        u, v, n = F.x - at[0], (F.y - at[1]) * ey + (F.z - at[2]) * ez, (F.y - at[1]) * ez - (F.z - at[2]) * ey
        d2, inside = np.full(u.shape, 1e9), np.zeros(u.shape, bool)
        for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
            ex, ey_ = bx - ax, by - ay
            t = np.clip(((u - ax) * ex + (v - ay) * ey_) / max(ex * ex + ey_ * ey_, 1e-9), 0, 1)
            d2 = np.minimum(d2, np.hypot(u - ax - t * ex, v - ay - t * ey_))
            inside ^= ((ay > v) != (by > v)) & (u < (bx - ax) * (v - ay) / ((by - ay) or 1e-9) + ax)
        d2 = np.where(inside, -d2, d2)
        top = max(q[1] for q in poly)
        half = np.maximum(th * (1 - 0.62 * np.clip(v / top, 0, 1)) * np.sqrt(np.clip(-d2 / 0.16, 0, 1)), 0.0) + 0.021
        f = su(f, np.where(np.abs(n) > 0.6, 1.0, np.maximum(np.abs(n) - half, d2)), k)
    top = lambda x: z0 + g(x, 3) + g(x, 2)      # noqa: E731
    fin((0.30, 0, top(0.3) - 0.05), (0, 1), outline(1.0, 0.95, 0.52, 0.05, 0.17), 0.105, 0.12)                       # back fin
    fin((-1.55, 0, top(-1.55) - 0.02), (0, 1), outline(0.30, 0.19, 0.16, 0.01, 0.04), 0.03, 0.05)
    fin((-1.62, 0, z0 + g(-1.62, 3) - g(-1.62, 2) + 0.02), (0, -1), outline(0.28, 0.18, 0.16, 0.01, 0.04), 0.03, 0.05)
    for s in (1, -1):
        fin((1.12, s * 0.40, z0 - 0.26), (s, -0.36), outline(0.62, 1.02, 0.62, 0.05, 0.13), 0.06, 0.10)              # breast fins
        fin((-0.62, s * 0.20, z0 - 0.30), (s * 0.8, -0.55), outline(0.36, 0.36, 0.24, 0.02, 0.05), 0.035, 0.07)
    tail = [(-2.18, 0.03), (-2.42, 0.13), (-2.75, 0.42), (-3.08, 0.86), (-3.30, 1.16), (-3.36, 1.20), (-3.32, 1.02), (-3.26, 0.98), (-3.27, 0.90), (-3.05, 0.55), (-2.84, 0.22), (-2.76, 0.06),
            (-2.80, -0.10), (-2.92, -0.34), (-3.02, -0.52), (-2.86, -0.46), (-2.62, -0.28), (-2.40, -0.11), (-2.20, -0.06)]
    fin((0, 0, z0 + 0.08), (0, 1), tail, 0.110, 0.10)
    for s in (1, -1):                                                                                                 # keels at the root of the tail
        f = su(f, F.path([(-1.75, s * 0.15, z0 + 0.06), (-2.15, s * 0.135, z0 + 0.09), (-2.5, s * 0.07, z0 + 0.12)], [0.02, 0.045, 0.015]), 0.05)

    def on(x, a, out=1.0):
        """on the skin: a = 0 at the side, 90 under the belly, -90 on the back"""
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        e = 2 / 2.15
        return Vector((x, g(x, 1) * math.copysign(abs(ca) ** e, ca) * out, z0 + g(x, 3) - g(x, 2) * 0.94 * math.copysign(abs(sa) ** e, sa) * out))
    mouth = [Vector((2.20 - 0.52 * abs(q) ** 1.7, 0, 0)) for q in [i / 12 for i in range(-12, 13)]]
    mouth = [on(p.x, 90 - 62 * abs(q)) * 1.0 for p, q in zip(mouth, [i / 12 for i in range(-12, 13)])]
    mouth = [Vector((p.x, math.copysign(p.y, q) if q else 0.0, p.z)) for p, q in zip(mouth, [i / 12 for i in range(-12, 13)])]
    gape = [0.022 + 0.040 * (1 - abs(q)) for q in [i / 12 for i in range(-12, 13)]]
    f = ss(f, F.path([tuple(p) for p in mouth], gape), 0.02)
    for s in (1, -1):
        p = on(2.12, -14)
        f = ss(f, F.ell((p.x, s * p.y, p.z), (0.075, 0.04, 0.06)), 0.02)                                              # socket of the eye
        p = on(2.42, 38)
        f = ss(f, F.ell((p.x, s * p.y, p.z), (0.045, 0.03, 0.022)), 0.012)                                            # nostril
    v, q = F.mesh(f)
    P = np.array(v)                                                                 # the grid leaves teeth on thin edges: smooth without shrinking, the mouth stays
    E = np.array(sorted({(min(a, b), max(a, b)) for q_ in q for a, b in zip(q_, q_[1:] + q_[:1])}))
    deg = np.bincount(E.ravel(), minlength=len(P))[:, None]
    lips = np.array([tuple(p) for p in mouth])
    keep = np.clip((np.min(np.linalg.norm(P[:, None, :] - lips[None, ::3, :], axis=2), axis=1) - 0.08) / 0.08, 0.15, 1)[:, None]
    for it in range(30):
        S = np.zeros_like(P)
        np.add.at(S, E[:, 0], P[E[:, 1]])
        np.add.at(S, E[:, 1], P[E[:, 0]])
        P += (S / deg - P) * keep * (0.60 if it % 2 == 0 else -0.62)
    v = [tuple(p) for p in P]

    def shade(co, n):
        k = 0.5 - (co.z - z0 - g(co.x, 3)) / (2 * max(g(co.x, 2), 0.20))
        if co.x > -1.2 and abs(co.y) > g(co.x, 1) * 1.15:                                                                             # breast fins: dark above, pale below
            k = min(0.85, max(0.12, 0.42 - 0.75 * n.z))
        else:
            k = min(max(k, 0.10), 0.95)
            t = min(1.0, max(0.0, (-1.9 - co.x) / 0.6))                                                               # the tail is dark on both lobes
            k += (min(k, 0.42) - k) * t
        d = min((co - p).length for p in mouth) if co.x > 1.4 else 9.0
        return min(1.0, max(0.0, k)), max(0.0, min(1.0, (0.062 - d) / 0.03))
    ob = m.obj(v, q, "M_SharkBody", sharp=180)
    decimate(ob, 15000)
    ob.data.update()
    for i, vv in enumerate(ob.data.vertices):
        a, b = shade(vv.co, vv.normal)
        ob.data.color_attributes["Col"].data[i].color = (1, 1 - a, 1 - b, 1)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, TRIM), plane_no=(0, 0, 1), clear_inner=True)
    bm.to_mesh(ob.data)
    bm.free()
    for ob in m.objs:
        for vv in ob.data.vertices:
            vv.co.y += bend(vv.co.x)
    m.export(OUT, 17500, ao=0.5)


WASH = {        # mesh: (z, pitch, roll, scale) as places.py sets it
    "egg_bottle": (0.0, 0, 0, 0.6), "egg_turtle": (0.35, 0, 0, 1.0), "egg_shark": (-0.20, 0, 0, 1.3), "egg_duck": (0.0, 0, 0, 3.0), "egg_electra": (-0.80, -5, -9, 1.0), "egg_catalina": (-2.2, 0, 6, 1.0),
    "egg_wreck": (-1.5, -4, 14, 1.0), "egg_galleon": (0.0, 0, 0, 1.3), "egg_kraken_head": (0.0, 0, 0, 1.4), "egg_tentacle_a": (-0.6, 0, 0, 1.3), "egg_tentacle_b": (-0.6, 0, 0, 1.35),
    "egg_tentacle_c": (-0.6, 0, 0, 1.35), "egg_tentacle_d": (-0.6, 0, 0, 1.4), "egg_tentacle_boat": (-0.6, 0, 0, 1.45)}
WIDTH = {"egg_bottle": 0.5, "egg_turtle": 1.8, "egg_shark": 0.7, "egg_duck": 3.0, "egg_electra": 1.6, "egg_catalina": 3.6, "egg_wreck": 2.6, "egg_galleon": 2.6, "egg_kraken_head": 4.0}          # of the foam, metres


def wake(name, G):
    """(foam behind what swims, 0..1; dark body under the surface, 0..1) at the points G (metres, +x forwards)"""
    x, y = G[:, 0], np.abs(G[:, 1])
    arm = lambda x0, y0, open_, w0, w1, len_: np.where(x < x0, np.exp(-((y - y0 - open_ * (x0 - x)) / (w0 + w1 * np.clip(x0 - x, 0, None))) ** 2) * np.clip(1 - (x0 - x) / len_, 0, 1) ** 1.3, 0)      # noqa: E731
    if name == "egg_shark":
        q = x / 1.3
        half = np.interp(q, [-3.3, -2.9, -2.4, -1.8, -1.2, -0.5, 0.3, 1.0, 1.7, 2.2, 2.7, 2.9], [0.0, 0.10, 0.12, 0.17, 0.28, 0.42, 0.52, 0.53, 0.45, 0.34, 0.10, 0.0]) * 1.3
        fins = 0.8 * np.exp(-(((q - 0.75 + 0.55 * y / 1.3) / 0.24) ** 2)) * np.clip((1.45 - y / 1.3) / 0.3, 0, 1)
        dark = np.maximum(np.clip((half + 0.16 - y) / 0.32, 0, 1) * (np.abs(q) < 3.3), fins)
        swirl = 0.7 * np.exp(-((x + 0.9) / 0.7) ** 2 - (y / 0.28) ** 2)
        return np.maximum.reduce([1.0 * arm(0.75, 0.05, 0.36, 0.13, 0.050, 11.0), 0.8 * arm(-3.4, 0.0, 0.30, 0.12, 0.05, 7.0), swirl]), dark
    if name == "egg_catalina":          # the lagoon washes round the hull and off its lee side
        yy = G[:, 1]
        near = np.exp(-(np.clip(y - 1.0, 0, None) / 1.5) ** 2) * np.clip((11.2 - np.abs(x)) / 2.0, 0, 1)
        return np.maximum(0.60 * near, 0.45 * np.exp(-((yy - 2.6) / 2.4) ** 2) * np.clip((9.5 - np.abs(x)) / 4.0, 0, 1)), np.zeros(len(G))
    if name == "egg_turtle":
        return np.maximum(0.75 * arm(-1.5, 4.6, 0.20, 0.35, 0.05, 14.0), 0.55 * arm(-5.8, 0.0, 0.12, 0.5, 0.08, 9.0)), np.zeros(len(G))
    return np.zeros(len(G)), np.zeros(len(G))


def foam():
    """foam at the waterline of what stands in the sea: the outline of the mesh at the height of the sea, as a strip (WIDTH) on both
    sides. Vertex colour: green = distance to the outline, 0.5 = on it, 1 = WIDTH outside; blue = WIDTH / 8; 1 - red = wake; UV.x = dark body under the
    surface; landmarks.special("foam") draws them."""
    import bmesh
    for name, (z, pitch, roll, k) in WASH.items():
        WIDE = WIDTH.get(name, 3.2)
        src = os.path.join(OUT, name + ".fbx")
        if not os.path.exists(src):
            src = os.path.join(HERE, "out", "eggs", name + ".fbx")
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=src)
        cp, sp, cr, sr = math.cos(math.radians(pitch)), math.sin(math.radians(pitch)), math.cos(math.radians(roll)), math.sin(math.radians(roll))
        R = np.array([[cp, 0, sp], [sr * sp, cr, -sr * cp], [-cr * sp, sr, cr * cp]])          # rows = axes, as Unreal turns (yaw 0)
        seg = []
        for ob in [o for o in bpy.data.objects if o not in old]:
            if ob.type == "MESH" and not ob.name.startswith("UCX"):
                bm = bmesh.new()
                bm.from_mesh(ob.data)
                bmesh.ops.triangulate(bm, faces=bm.faces[:])
                P = np.array([tuple(ob.matrix_world @ v.co) for v in bm.verts]) * k * [1, -1, 1]          # Unreal's y points the other way
                P = P @ R + [0, 0, z]
                T = np.array([[v.index for v in f.verts] for f in bm.faces])
                bm.free()
                h = P[T][:, :, 2]
                for t in T[(h.min(1) < 0) & (h.max(1) >= 0)]:
                    q = [P[a] + (P[b] - P[a]) * (P[a][2] / (P[a][2] - P[b][2])) for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])) if (P[a][2] < 0) != (P[b][2] < 0)]
                    if len(q) == 2:                                                 # the inside always on the same hand
                        nn = np.cross(P[t[1]] - P[t[0]], P[t[2]] - P[t[0]])
                        e_ = q[1] - q[0]
                        seg.append((q[0][:2], q[1][:2]) if nn[0] * e_[1] - nn[1] * e_[0] > 0 else (q[1][:2], q[0][:2]))
            bpy.data.objects.remove(ob, do_unlink=True)
        A, B_ = np.array([a for a, b in seg]), np.array([b for a, b in seg])
        lo, hi = np.minimum(A, B_).min(0) - WIDE, np.maximum(A, B_).max(0) + WIDE
        lo = lo - {"egg_shark": (9.5, 3.2), "egg_turtle": (15.0, 4.0), "egg_catalina": (2.0, 3.0)}.get(name, (0, 0))
        hi = hi + {"egg_shark": (2.5, 3.2), "egg_turtle": (0, 4.0), "egg_catalina": (2.0, 3.0)}.get(name, (0, 0))
        step = min(0.5, max(0.16, float(max(hi - lo)) / (90 if name in ("egg_shark", "egg_turtle") else 60)))
        nx, ny = [int(math.ceil(v)) + 1 for v in (hi - lo) / step]
        gx, gy = np.meshgrid(lo[0] + np.arange(nx) * step, lo[1] + np.arange(ny) * step, indexing="ij")
        G = np.stack([gx.ravel(), gy.ravel()], 1)
        D, AB, turn = np.full(len(G), 9.0), B_ - A, np.zeros(len(G))
        for i in range(len(A)):
            t = np.clip(((G - A[i]) @ AB[i]) / max(AB[i] @ AB[i], 1e-9), 0, 1)
            D = np.minimum(D, np.hypot(*(G - A[i] - t[:, None] * AB[i]).T))
            u, w = A[i] - G, B_[i] - G
            turn += np.arctan2(u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0], (u * w).sum(1))
        D = np.where(np.abs(turn) > math.pi, -D, D)
        trail, dark = wake(name, G)
        F, use = [], {}
        for i in range(nx - 1):
            for j in range(ny - 1):
                c = [i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1]
                v = [D[a] for a in c]
                if max(max(trail[a], dark[a]) for a in c) > 0.02 or min(map(abs, v)) < WIDE and (min(v) > 0 or max(v) < 0 or min(map(abs, v)) < step):          # (a sign that jumps far from the outline would draw a line there)
                    F.append([use.setdefault(a, len(use)) for a in reversed(c)])
        keys = list(use)
        m = LM(name.replace("egg_", "egg_wash_"))
        ob = m.obj([(G[a][0], -G[a][1], 0.0) for a in keys], F, "M_FxFoam", sharp=180, uvs=[[(float(dark[keys[c_]]), 0.5) for c_ in q_] for q_ in F])
        for i, a in enumerate(keys):
            ob.data.color_attributes["Col"].data[i].color = (1 - float(trail[a]), min(1.0, max(0.0, 0.5 + D[a] / WIDE / 2)), WIDE / 8, 1)
        print("WASH", name, "outline", [round(float(v), 1) for v in (*np.minimum(A, B_).min(0), *np.maximum(A, B_).max(0))])
        m.export(OUT, 6000, ao=0)


def turtle():
    """Big Shelly: 12 m sea turtle, domed shell with a keel row, side plates and rim plates; the top breaks the surface"""
    m = LM("egg_turtle")
    A, B, top = 5.7, 4.5, 2.30
    seeds = [(x, 0.0, 1.0) for x in (4.0, 2.1, 0.0, -2.1, -4.0)] + [(x, s * 2.25, 1.0) for x in (3.2, 1.1, -1.1, -3.1) for s in (1, -1)]
    seeds += [(A * 1.02 * math.cos(math.radians(a)), B * 1.02 * math.sin(math.radians(a)), 0.55) for a in range(8, 360, 16)]
    S = np.array(seeds)
    out = lambda a: 1 + 0.045 * math.cos(a) - 0.03 * math.cos(3 * a) + (0.018 * abs(math.sin(a * 11.25)))      # noqa: E731

    def plate(x, y):
        d = np.sort(np.hypot((S[:, 0] - x), (S[:, 1] - y)) / S[:, 2] ** 0.35)
        return min(1.0, max(0.0, (d[1] - d[0]) / 0.34))
    nr, na = 40, 100
    V, F, U, P = [], [], [], []
    for i in range(nr + 1):
        r = i / nr
        for j in range(na):
            a = 2 * math.pi * j / na
            x, y = A * r * math.cos(a) * out(a), B * r * math.sin(a) * out(a)
            g = plate(x, y)
            z = -0.35 + top * (1 - r ** 2.3) ** 0.62 * (1 + 0.05 * math.exp(-(y / 0.5) ** 2)) + 0.24 * (g * g * (3 - 2 * g)) * (1 - r ** 8) + 0.05 * nz(x, y, 0, 1.4)
            V.append((x, y, z))
            P.append(g)
    for i in range(nr):
        for j in range(na):
            q = (i * na + j, (i + 1) * na + j, (i + 1) * na + (j + 1) % na, i * na + (j + 1) % na)
            F.append(q)
            U.append([(V[c][0], V[c][1]) for c in q])

    def shell(c, n):
        g = plate(c.x, c.y)
        return (1 - g) * 0.70 + max(0, nz(c.x, c.y, 0, 0.8)) * 0.15, 0.80 * g * max(0, nz(c.x * 2.5, c.y * 2.5, 4.0, 1.0))
    m.obj(V, F, "M_TurtleShellNew", uvs=U, sharp=180, col=shell)
    skin = lambda c, n: (0.0, 0.8 if n.z < -0.45 else 0.35 * max(0, nz(c.x, c.y, c.z, 2.2)) + 0.12)      # noqa: E731
    m.add(ellipsoid((-0.1, 0, -0.42), (5.4, 4.25, 0.95), 32, 12), "M_TurtleHide", sharp=180, col=skin)
    fl = lambda rows: [[(x + w * math.cos(b), y, z + th * math.sin(b)) for b in [2 * math.pi * k / 14 for k in range(14)]] for x, y, z, w, th in rows]      # noqa: E731
    head = [(4.6, 0.75, 0.62, -0.35), (5.4, 0.70, 0.6, 0.02), (6.0, 0.80, 0.68, 0.42), (6.8, 0.98, 0.80, 0.80), (7.5, 0.88, 0.72, 0.92), (8.05, 0.60, 0.54, 0.86), (8.4, 0.32, 0.36, 0.74), (8.55, 0.05, 0.1, 0.62)]          # raised to breathe
    m.loft([[(x, w * math.cos(b), z + h * math.sin(b)) for b in [2 * math.pi * k / 18 for k in range(18)]] for x, w, h, z in head], "M_TurtleHide", sharp=180, col=skin)
    for s in (1, -1):
        m.add(ellipsoid((7.45, s * 0.76, 1.12), (0.24, 0.15, 0.20), 12, 8), "M_TurtleEye", sharp=180)
        m.loft(fl([(2.9, s * 2.9, -0.45, 1.05, 0.36), (3.3, s * 4.2, -0.15, 1.18, 0.32), (3.1, s * 5.6, 0.05, 1.14, 0.25), (2.2, s * 7.2, 0.02, 0.92, 0.18), (0.8, s * 8.5, -0.25, 0.58, 0.11), (-0.3, s * 9.2, -0.60, 0.14, 0.05)]),
               "M_TurtleHide", sharp=180, col=skin)
        m.loft(fl([(-3.7, s * 2.4, -0.55, 0.75, 0.28), (-4.5, s * 3.4, -0.62, 0.85, 0.2), (-5.4, s * 4.3, -0.7, 0.75, 0.12), (-6.2, s * 4.8, -0.76, 0.2, 0.05)]), "M_TurtleHide", sharp=180, col=skin)
    m.tube([(-5.1, 0, -0.5), (-6.3, 0, -0.6)], (0.32, 0.04), "M_TurtleHide", n=8, col=skin)
    m.export(OUT, 15000, ao=0)


def hammock():
    """Pilot asleep in a net between two palms (the palms are the game's own, set by places.py at x = -3.0 and 3.0)"""
    m = LM("egg_hammock")
    nu, nv = 40, 44
    V, F, U = [], [], []
    for i in range(nu + 1):
        u = i / nu
        for j in range(nv + 1):
            v = j / nv
            w = 1.35 * math.sin(math.pi * min(0.93, max(0.07, u))) ** 0.6
            y = (v - 0.5) * w
            V.append((-2.1 + 4.2 * u, y * (1 - 0.12 * math.sin(math.pi * u)), 0.65 + 0.85 * abs(2 * u - 1) ** 2.5 + 3.5 * max(0.0, abs(y) - 0.32) ** 2 + (0.010 + 0.050 * abs(2 * u - 1) ** 1.6 + 0.030 * max(0.0, abs(y) - 0.36) / 0.2) * (0.7 * math.sin(v * 44 + 1.2 * math.sin(u * 5)) + 0.5 * math.sin(v * 71 + 2.0 * math.sin(u * 7 + 1)))
                      - 0.018 * math.exp(-((u - 0.5) / 0.3) ** 2) * (1 - min(1.0, abs(y) / 0.4)) * math.sin(u * 38 + y * 6)))          # the curve of person_sleep's back
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            F.append((a, a + nv + 1, a + nv + 2, a + 1))
            U.append([(V[c][0], (c % (nv + 1)) / nv * 1.35) for c in F[-1]])
    m.obj(V, F, "M_HammockCloth", uvs=U, sharp=180)
    for s in (1, -1):
        for j in range(0, nv + 1, 4):
            c = V[j if s < 0 else nu * (nv + 1) + j]
            m.tube([c, (s * 2.75, 0, 1.72)], 0.008, "M_BoatWood", n=3)
        tx, ty = (3.28, 0.134) if s > 0 else (-3.165, -0.03)                  # where the trunks of the two palms are at this height
        m.tube([(s * 2.7, 0, 1.71), (tx - s * 0.2, ty, 1.84)], 0.02, "M_BoatWood", n=5)
        for k in range(3):                                                    # three turns of rope round the trunk
            m.tube([(tx + 0.205 * math.cos(a), ty + 0.205 * math.sin(a), 1.80 + 0.04 * k + 0.012 * math.sin(a + k)) for a in [2 * math.pi * i / 12 for i in range(13)]], 0.022, "M_BoatWood", n=4, caps=(False, False))
    m.tube([(-3.7, -1.3, -0.3), (-3.68, -1.3, 1.45)], 0.05, "M_CampDrift", n=7)
    for k in range(3):
        m.add(transform(box(-0.02, 0.02, -0.95, 0.95, 0, 0.235), (-3.62, -1.3 + 0.04 * k, 0.74 + 0.25 * k), (1.2 * (k - 1), 0, 0)), "M_SignBoard", sharp=20)
    for dx, turn in ((0.028, 90), (-0.028, -90)):
        for k, (word, sz) in enumerate((("BITTE", 0.15), ("STÖREN!", 0.19), ("NICHT", 0.20))):          # one word on each board, tilted like it
            if k:
                m.text(word, sz, 0.010, "M_SignPaint", (-3.62 + dx, -1.3 + 0.04 * k, 0.74 + 0.25 * k + 0.115), (90 + 0 * dx, 1.2 * (k - 1) * (-1 if turn > 0 else 1), turn), bold=0.006)
    for cx, cy, cr in ((0.5, 0.9, 0.13), (0.72, 1.02, 0.11)):                                      # coconuts, half in the sand
        m.add(ellipsoid((cx, cy, -0.04), (cr, cr, cr * 0.95), 12, 8, 0.05, 3), "M_CampBark", sharp=180)
    m.export(OUT, 9000, ao=0.5)


STROKES = {"H": [[(0, 0), (0, 1)], [(.6, 0), (.6, 1)], [(0, .5), (.6, .5)]], "E": [[(.58, 0), (0, 0), (0, 1), (.58, 1)], [(0, .5), (.48, .5)]], "L": [[(0, 1), (0, 0), (.55, 0)]],
           "O": [[(.32 + .32 * math.sin(k * math.pi / 8), .5 + .5 * math.cos(k * math.pi / 8)) for k in range(17)]],
           "P": [[(0, 0), (0, 1), (.38, 1), (.56, .88), (.56, .62), (.38, .5), (0, .5)]], "I": [[(0, 0), (0, 1)]], "T": [[(0, 1), (.64, 1)], [(.32, 0), (.32, 1)]]}


def floor(poi):
    """height of the island's ground at a point given in the axes of a mesh that stands there with yaw 0, relative to its middle"""
    d = json.load(open(os.path.join(HERE, "out", "island_meta.json")))
    n, sp = d["size"], d["spacing_m"]
    h = (np.fromfile(os.path.join(HERE, "out", "island_height.r16"), "<u2").reshape(n, n).T.astype(float) - 32768) / 128 * d["z_scale"] / 100
    x0, y0 = d["pois"]["cays"][poi][:2]

    def at(x, y):
        u, v = (x0 + x) / sp + (n - 1) / 2, (y0 - y) / sp + (n - 1) / 2
        i, j = int(u), int(v)
        a, b = u - i, v - j
        return (h[i, j] * (1 - a) + h[i + 1, j] * a) * (1 - b) + (h[i, j + 1] * (1 - a) + h[i + 1, j + 1] * a) * b
    return lambda x, y: float(at(x, y) - at(0, 0))


def hello_pilot():
    """The castaway's camp: HELLO PILOT laid with beach stones and driftwood, lean-to of palm leaves, signal fire, raft"""
    m = LM("egg_hello_pilot")
    rnd = random.Random(12)
    h, x, k = 4.2, -15.6, 0
    for ch in "HELLO PILOT":
        if ch == " ":
            x += 2.6
            continue
        for st in STROKES[ch]:
            pts = [Vector((-(b - 0.5) * h, x + a * h, 0)) for a, b in st]
            for p, q in zip(pts, pts[1:]):
                n = max(1, round((q - p).length / 0.46))
                for i in range(n + (q == pts[-1])):
                    c = p.lerp(q, i / n) + Vector((rnd.uniform(-.06, .06), rnd.uniform(-.06, .06), 0.02))
                    r = rnd.choice((0.22, 0.26, 0.30, 0.34, 0.38, 0.44, 0.52)) * rnd.uniform(0.85, 1.15)
                    k += 1
                    if k % 17 == 5:                                                      # a piece of driftwood in the row
                        w = rnd.uniform(0, 3.14)
                        driftwood(m, [c - Vector((math.cos(w), math.sin(w), 0)) * 0.5, c, c + Vector((math.cos(w), math.sin(w), 0.05)) * 0.55], 0.10, 0.06, 50 + k, n=6, twigs=1)
                        continue
                    m.add(transform(ellipsoid((0, 0, 0), (r, r * rnd.uniform(.55, .95), r * rnd.uniform(.4, .75)), 8, 5, 0.38, k), c - Vector((0, 0, r * rnd.uniform(0.0, 0.16))), (rnd.uniform(-14, 14), rnd.uniform(-14, 14), rnd.uniform(0, 360))), "M_BeachStone", sharp=60)
        x += max(a for st in STROKES[ch] for a, _ in st) * h + 1.05
    o_ = len(m.objs)
    c = Vector((-8.5, -6.0, 0))                                                      # hut: ridge along y, thatch down both sides, open at the ends
    HW, HH, HL = 1.75, 2.15, 2.1
    for y in (-HL + 0.15, HL - 0.15):
        for s_ in (1, -1):
            m.tube([c + Vector((s_ * (HW + 0.05), y, -0.3)), c + Vector((-s_ * 0.16, y + 0.03 * s_, HH + 0.22))], (0.06, 0.045), "M_CampDrift", n=7)
    m.tube([c + Vector((0, -HL - 0.25, HH)), c + Vector((0.02, 0, HH - 0.04)), c + Vector((0, HL + 0.25, HH + 0.01))], 0.055, "M_CampDrift", n=7)
    sl_ = Vector((HW, 0, -HH)).normalized()
    for s_ in (1, -1):
        dn, no = Vector((s_ * sl_.x, 0, sl_.z)), Vector((s_ * -sl_.z, 0, sl_.x))          # down the roof, out of the roof
        L_ = math.hypot(HW, HH)
        for q_ in (0.35, 0.68):
            m.tube([c + Vector((0, HL * e_, HH)) + dn * L_ * q_ for e_ in (-1, -0.5, 0, 0.5, 1)], 0.03, "M_CampDrift", n=5)
        m.add(([tuple(c + Vector((0, -HL + 2 * HL * i / 12, HH)) + dn * (L_ - 0.1) * k / 4 + no * 0.015) for i in range(13) for k in range(5)], [(5 * i + k, 5 * i + k + 5, 5 * i + k + 6, 5 * i + k + 1) for i in range(12) for k in range(4)]), "M_PalmThatch", sharp=20, recalc=False)
        for row in range(6):                                                         # six rows of dry leaves, the upper one over the lower one, tips hang free
            top_ = L_ * (0.86 - 0.172 * row)
            for i in range(30):
                y = -HL - 0.12 + (2 * HL + 0.24) * (i + rnd.uniform(-0.3, 0.3)) / 29
                ln, w_, tw_ = rnd.uniform(0.45, 0.80) + (0.55 * rnd.random() ** 4), rnd.uniform(0.045, 0.11), rnd.uniform(-0.30, 0.30)
                if row < 4 and nz(y * 1.4, row * 0.8, s_ * 3.0) > 0.62:                              # blown away
                    continue
                a_ = c + Vector((0, y, HH)) + dn * (top_ - 0.12)
                rg_ = []
                for t_, wd, of in ((0.0, 0.8, 0.045), (0.45, 1.0, 0.085), (0.8, 0.8, 0.075 + rnd.uniform(0, 0.05)), (1.0, 0.12, 0.03 + rnd.uniform(-0.02, 0.10))):
                    p_ = a_ + dn * (ln * t_) + no * (of + 0.012 * (i % 3)) + Vector((0, tw_ * t_, 0))
                    rg_.append((p_ + Vector((0, -w_ * wd, 0)), p_ + no * 0.022, p_ + Vector((0, w_ * wd, 0))))          # a fold along the middle
                V_ = [tuple(p) for r_ in rg_ for p in r_]
                m.add((V_, [(3 * u + v, 3 * u + v + 1, 3 * u + v + 4, 3 * u + v + 3) for u in range(3) for v in range(2)]), "M_PalmThatch", sharp=180, recalc=False,
                      col=lambda c_, n_, g_=rnd.uniform(0, 0.55): (0, g_))
    for i in range(26):                                                             # whole leaves thrown over it, crosswise
        y = -HL + 2 * HL * rnd.random()
        s_ = 1 if i % 2 else -1
        frond(m, c + Vector((-s_ * 0.30, y, HH - 0.02)), c + Vector((s_ * rnd.uniform(0.9, 1.75), y + rnd.uniform(-1.0, 1.0), HH - rnd.uniform(0.85, 1.75))), rnd.uniform(0.34, 0.55), i, 0.16)
    for ob in m.objs[o_:]:                                                          # it leans and its ridge hangs through
        for v in ob.data.vertices:
            h_, y_ = max(0.0, v.co.z) / HH, (v.co.y - c.y) / HL
            v.co.x += 0.30 * h_ + 0.10 * h_ * nz(v.co.y * 0.8, 1.0, 2.0)
            v.co.z -= h_ * (0.30 * max(0.0, 1 - y_ * y_) + 0.10 * y_)
    for i, (x_, y_, w_) in enumerate(((0.4, -0.9, 0.2), (0.3, 0.5, 0.1), (0.0, -0.2, -0.1), (3.0, 2.6, 1.2), (-3.4, 1.8, 2.2), (2.2, -3.4, 2.8), (4.4, 6.6, 0.5), (12.6, 13.2, 1.9), (17.4, 15.2, 0.4))):
        d_ = Vector((math.cos(w_), math.sin(w_), 0))
        frond(m, c + Vector((x_, y_, 0.06)) - d_ * 1.3, c + Vector((x_, y_, 0.06)) + d_ * 1.3, 0.55, 20 + i, 0.10)
    sail(m, c + Vector((2.6, -3.2, 0)), 0.3)
    for x_, y_, z_, a_, e_ in ((-0.9, 2.7, 0, 20, 0.62), (-0.2, 3.2, 0, -15, 0.55), (-0.75, 2.8, 0.62, 48, 0.45), (15.6, 15.9, 0, 33, 0.6)):                # crates washed ashore
        crate(m, c + Vector((x_, y_, z_ - 0.05)), a_, e_, int(x_ * 10) + 40)
    R_, T_ = (lambda a: Matrix.Rotation(math.radians(a), 4, "Z")), Matrix.Translation
    scan(m, "wooden_barrels_01", {"barrel01": ("M_CampBarrel", 700), "barrel02": ("M_CampBarrelB", 700)}, T_(c + Vector((1.4, 3.4, -0.06))) @ R_(-40))
    driftwood(m, [c + Vector(p) for p in ((2.0, 6.9, 0.1), (2.3, 8.3, 0.16), (2.1, 9.7, 0.1))], 0.24, 0.17, 5)                                       # seats at the fire
    driftwood(m, [c + Vector(p) for p in ((-1.6, 7.2, 0.1), (-2.1, 8.6, 0.16), (-2.4, 9.9, 0.1))], 0.20, 0.15, 6)
    driftwood(m, [Vector(p) for p in ((-13.5, 8.5, 0.12), (-11.0, 10.4, 0.2), (-8.0, 11.0, 0.1))], 0.30, 0.17, 7, twigs=5)
    driftwood(m, [Vector(p) for p in ((3.0, -12.4, 0.1), (5.0, -13.8, 0.2), (7.4, -14.0, 0.1))], 0.27, 0.15, 8, twigs=5)
    for i in range(14):                                                              # coconuts, whole and eaten
        a_, r_ = rnd.uniform(0, 6.28), rnd.uniform(1.6, 4.5)
        m.add(ellipsoid((c.x + 1 + r_ * math.cos(a_), c.y + 4 + r_ * math.sin(a_), 0.03), (0.13, 0.12, 0.11), 8, 6, 0.08, i), "M_CampBark", sharp=180)
    for i in range(16):                                                              # planks, spars and a broken gunwale the sea brought
        a_, r_ = rnd.uniform(0, 6.28), rnd.uniform(5.0, 15.0)
        p_ = Vector((-4 + 0.7 * r_ * math.cos(a_), 2 + 1.2 * r_ * math.sin(a_), 0.02))
        if abs(p_.x) < 3.2:
            p_.x -= 7.0
        m.block(p_, (rnd.uniform(0.7, 2.4), rnd.uniform(0.12, 0.24), 0.05), (rnd.uniform(-4, 4), rnd.uniform(-5, 5), rnd.uniform(0, 180)), "M_BoatWood" if i % 3 else "M_CampDrift", 0.01, 0.01, 60 + i, 0.3)
    f = Vector((-8.6, 3.0, 0))
    for i in range(9):
        a = 2 * math.pi * i / 9
        m.add(ellipsoid((f.x + math.cos(a) * 1.05, f.y + math.sin(a) * 1.05, 0.04), (0.24, 0.2, 0.17), 9, 6, 0.3, i + 400), "M_CampStone", sharp=60)
        m.tube([f + Vector((math.cos(a) * 0.85, math.sin(a) * 0.85, 0)), f + Vector((-math.cos(a) * 0.12, -math.sin(a) * 0.12, 1.75 + 0.12 * (i % 3)))], (0.085, 0.04), "M_CampDrift" if i % 3 else "M_CampChar", n=6)
    m.lathe([(0.0, 0.95), (0.05, 0.7), (0.08, 0.0)], "M_CampChar", 14, center=(f.x, f.y, 0.0), sharp=60)          # ash
    g = Vector((6.5, 11.0, 0.12))                                                    # raft, half finished
    for i in range(8):
        m.tube([g + Vector((-1.9 + rnd.uniform(-.25, .25), -1.2 + 0.34 * i, 0)), g + Vector((1.9 + rnd.uniform(-.25, .25), -1.2 + 0.34 * i, 0))], (0.17, 0.14), "M_CampDrift", n=8)
    for xx in (-1.2, 1.2):
        m.tube([g + Vector((xx, -1.45, 0.2)), g + Vector((xx, 1.45, 0.2))], 0.07, "M_BoatWood", n=6)
    m.tube([g + Vector((0.2, 0, 0.1)), g + Vector((0.25, 0.05, 2.7))], (0.07, 0.05), "M_CampDrift", n=7)                         # its mast and a paddle
    m.block(g + Vector((-2.6, 0.4, 0.0)), (1.7, 0.09, 0.05), (0, 0, 60), "M_CampDrift", 0.01, 0.005, 9, 0.1)
    m.hull([c + Vector(p) for y in (-2.1, 2.1) for p in ((1.8, y, 0), (-1.8, y, 0), (0, y, 2.2))])
    m.hull([f + Vector((r * math.cos(a), r * math.sin(a), z)) for r, z in ((0.8, 0), (0.15, 0.95)) for a in (0, 1.57, 3.14, 4.71)])
    m.hull(transform(box(-2.1, 2.1, -1.45, 1.45, -0.15, 0.27), g, (0, 0, 0))[0])
    fl = floor("castaway_cay")                                                        # everything follows the sand under it
    for ob in m.objs + getattr(m, "hulls", []):
        for v in ob.data.vertices:
            v.co.z += fl(v.co.x, v.co.y)
    m.export(OUT, 40000, ao=0.5)


def frond(m, a, b, w, seed, sag):
    """a cut palm leaf: rib and leaflets"""
    a, b = Vector(a), Vector(b)
    d = (b - a)
    side = d.cross(Vector((0, 0, 1))).normalized()
    at = lambda t: a.lerp(b, t) + Vector((0, 0, sag * math.sin(math.pi * t)))      # noqa: E731
    m.tube([at(t) for t in (0, 0.33, 0.66, 1)], (0.022, 0.008), "M_CampDrift", n=4)
    V, F = [], []
    n = 15
    for s in (1, -1):
        for i in range(n):
            t = 0.08 + 0.9 * i / n
            L = w * (0.35 + 0.65 * math.sin(math.pi * min(1, t * 0.9 + 0.1))) * (1 + 0.2 * nz(i * 0.9, seed, s))
            p, u = at(t), d.normalized()
            tip = p + side * s * L + u * L * 0.55 + Vector((0, 0, -0.05 + 0.05 * nz(i, seed, 2)))
            k = len(V)
            V += [tuple(p - u * 0.045), tuple(p + u * 0.045), tuple(tip)]
            F.append((k, k + 1, k + 2) if s > 0 else (k + 1, k, k + 2))
    m.add((V, F), "M_PalmThatch", sharp=180, recalc=False)


def crate(m, c, yaw, e, seed):
    """a washed-up wooden crate of boards"""
    M = Matrix.Translation(c) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    h = e / 2
    m.add(transform_m(box(-h * 0.94, h * 0.94, -h * 0.94, h * 0.94, 0.03, e * 0.97), M), "M_CampChar", sharp=20)
    for k in range(4):
        z = e * (0.02 + 0.25 * k)
        for r in range(4):
            m.add(transform_m(box(-h, h, h * 0.94, h + 0.012, z, z + e * 0.215), M @ Matrix.Rotation(math.radians(90 * r + 0.8 * nz(k, r, seed)), 4, "Z")), "M_CampDrift", sharp=20)
        m.add(transform_m(box(-h, h, -h + e * 0.25 * k, -h + e * (0.25 * k + 0.215), e * 0.965, e), M), "M_CampDrift", sharp=20)
    for r in range(4):
        m.add(transform_m(box(h - 0.07, h + 0.025, h - 0.07, h + 0.025, 0, e + 0.01), M @ Matrix.Rotation(math.radians(90 * r), 4, "Z")), "M_BoatWood", sharp=20)


def sail(m, c, yaw):
    """a torn red cloth on a pole as a signal"""
    m.tube([c + Vector((0, 0, -0.3)), c + Vector((0.12, 0.05, 4.3))], (0.06, 0.04), "M_CampDrift", n=7)
    nu, nv = 12, 7
    V, F, U = [], [], []
    for i in range(nu + 1):
        for j in range(nv + 1):
            u, v = i / nu, j / nv
            q = 2.3 * u
            V.append(tuple(c + Vector((0.1 + q * math.cos(yaw) + 0.18 * u * math.sin(u * 8 + v), 0.05 + q * math.sin(yaw) + 0.42 * u ** 0.6 * math.cos(u * 8 + v * 2.2), 4.2 - 1.45 * v - 0.95 * u * u + 0.10 * math.sin(u * 7 + v * 2)))))
    for i in range(nu):
        for j in range(nv):
            if i > nu - 3 and nz(i * 0.8, j * 0.9, 5.0) > 0.05:
                continue
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            F.append(tuple(a * (nv + 1) + b for a, b in q))
            U.append([(a * 0.2, b * 0.2) for a, b in q])
    m.obj(V, F, "M_SignalCloth", uvs=U, sharp=180)


# =========================================================== throne =====
def u_ring(W, D, t, n=8, p=3.2):
    """U-shaped cross-section of a bucket seat (open towards +X)"""
    outer, inner = [], []
    for i in range(n + 1):
        a = -math.pi / 2 + math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        outer.append((-abs(c) ** (2 / p) * D * 0.42 + (D * 0.58 if abs(s) > 0.999 else 0.0), math.copysign(abs(s) ** (2 / p), s) * W))
        inner.append((outer[-1][0] + (t if abs(s) < 0.999 else 0.0), outer[-1][1] * (W - t) / W))
    return outer + inner[::-1]


def driftwood(m, pts, r0, r1, seed, n=11, twigs=3):
    """a washed-up trunk: crooked, split, with broken branches"""
    P = [Vector(p) for p in pts]
    out = []
    for a, b in zip(P, P[1:]):
        out += [a.lerp(b, i / 5) for i in range(5)]
    P = [p + Vector((nz(i * 0.5, seed), nz(seed, i * 0.5), nz(i * 0.6, seed, 4) * 0.5)) * r0 * 0.7 for i, p in enumerate(out + [P[-1]])]
    c = len(P)

    def ring(i, t):
        r = (r0 + (r1 - r0) * t) * (1 + 0.14 * nz(i * 0.55, seed)) * (0.72 if i in (0, c - 1) else 1)
        return [(r * (1 + 0.16 * nz(math.cos(a) * 1.8, math.sin(a) * 1.8 + i * 0.12, seed)) * math.cos(a), r * (1 + 0.16 * nz(math.sin(a) * 1.8, math.cos(a) * 1.8 + i * 0.12, seed + 5)) * math.sin(a)) for a in [2 * math.pi * k / n for k in range(n)]]
    m.tube(P, 0, "M_CampBark", n=n, shape=ring, sharp=60, col=lambda c_, n_: (0, max(0, nz(c_.x, c_.y, c_.z, 1.6)) * 0.9))
    for k in range(twigs):
        i = 2 + (seed * 3 + k * 5) % (c - 4)
        d = (P[i + 1] - P[i]).normalized()
        o = (d.cross(Vector((0, 0, 1))) * (1 if k % 2 else -1) + Vector((0, 0, 0.9)) + d * 0.5).normalized()
        m.tube([P[i], P[i] + o * r0 * 2.0, P[i] + o * r0 * 3.2 + d * r0 * 1.2], (r0 * 0.34, r0 * 0.12), "M_CampBark", n=5, sharp=60)


def pirate_camp():
    """Pirates' camp on Skull Cay, ~20 m: two patched canvas tents, fire with a spit, open chest with gold, rum barrels, two guns, an X of
    driftwood that is readable from the air. places.py sets it at scale 1.5 -> built at 1/1.5."""
    m = LM("egg_pirate_camp")
    rnd = random.Random(4)
    q = 1 / 1.5
    R, T = (lambda a: Matrix.Rotation(math.radians(a), 4, "Z")), Matrix.Translation
    for (cx, cy, rot, L, W, H) in ((-6.0, 4.4, 20, 4.4, 2.0, 2.3), (-7.2, -4.4, -15, 3.8, 1.8, 2.0)):
        nu, nv = 34, 26
        V, F, U = [], [], []
        for i in range(nu + 1):
            for j in range(nv + 1):
                u, v = i / nu * 2 - 1, j / nv * 2 - 1
                a = abs(v)
                hang = (1 - u * u)
                sag = 0.17 * math.sin(math.pi * a) * (0.7 + 0.3 * hang) + 0.20 * hang * (1 - a) ** 2             # cloth hangs between ridge and pegs
                fold = 0.045 * math.sin(u * 21 + v * 2.2 + 2 * nz(u * 2, v * 2, H)) * a + 0.03 * math.sin((u * 5 + a * 7) + 3 * nz(u * 3, a * 2, 1.0)) * math.sin(math.pi * a)
                z = H * (1 - a) - sag + (fold + 0.05 * nz(u * 3, v * 3, H)) * min(1.0, (1 - a) / 0.25)
                z = z * min(1.0, max(0.0, (0.955 - a) / 0.12)) if a > 0.835 else z          # the hem lies on the ground, pegged and weighed down with sand
                V.append((u * L / 2 + 0.05 * math.sin(a * 9) * (abs(u) > 0.99), v * W * (1 + 0.022 * math.sin(u * 14) * a), max(z, 0.0) if a < 0.94 else -0.05 if a < 0.99 else -0.35))
        for i in range(nu):
            for j in range(nv):
                k = i * (nv + 1) + j
                F.append((k, k + nv + 1, k + nv + 2, k + 1))
                U.append([(V[c][0], V[c][1] * 1.4) for c in F[-1]])
        ob = m.obj(V, F, "M_CampCanvas", uvs=U, sharp=180, col=lambda c, n: (max(0, 0.4 - c.z * 0.5) + 0.5 * max(0, nz(c.x, c.y, c.z, 0.9)), 0))
        ob.data.transform(T((cx, cy, 0)) @ R(rot))

        def on(u, v, up=0.018):                                                                  # a point just above the cloth
            i, j = min(nu, max(0, round((u + 1) / 2 * nu))), min(nv, max(0, round((v + 1) / 2 * nv)))
            return T((cx, cy, 0)) @ R(rot) @ (Vector(V[i * (nv + 1) + j]) + Vector((0, math.copysign(up * 0.6, v), up)))
        for u in (-0.53, 0.0, 0.53):                                                             # seams, hem, patches
            m.tube([on(u, -1 + 2 * j / nv) for j in range(nv + 1)], 0, "M_CampPatch", n=4, shape=lambda i, t: [(0.03, 0.006), (-0.03, 0.006), (-0.03, -0.006), (0.03, -0.006)], sharp=180)
        for v in (-0.96, 0.96):
            m.tube([on(-1 + 2 * i / nu, v) for i in range(nu + 1)], 0.016, "M_CampPatch", n=5, sharp=180)
        for u0, v0, w, h in ((-0.35, 0.45, 5, 4), (0.3, -0.55, 4, 4), (0.62, 0.6, 3, 3)):
            i0, j0 = round((u0 + 1) / 2 * nu), round((v0 + 1) / 2 * nv)
            Vp = [on(-1 + 2 * (i0 + a) / nu, -1 + 2 * (j0 + b) / nv, 0.022) for a in range(w + 1) for b in range(h + 1)]
            m.obj([tuple(p) for p in Vp], [(a * (h + 1) + b, (a + 1) * (h + 1) + b, (a + 1) * (h + 1) + b + 1, a * (h + 1) + b + 1) for a in range(w) for b in range(h)], "M_CampPatch",
                  uvs=[[(c[0] * 0.2, c[1] * 0.2) for c in ((a, b), (a + 1, b), (a + 1, b + 1), (a, b + 1))] for a in range(w) for b in range(h)], sharp=180)
        m.hull([T((cx, cy, 0)) @ R(rot) @ Vector(p) for x in (-L / 2, L / 2) for p in ((x, -W, 0), (x, W, 0), (x, 0, H + 0.1))])
        for x in (-L / 2 + 0.05, L / 2 - 0.05):
            for s in (1, -1):
                m.tube([T((cx, cy, 0)) @ R(rot) @ Vector(p) for p in ((x, s * 0.75, -0.2), (x, -s * 0.12, H + 0.28))], 0.045, "M_BoatWood", n=6)
        m.tube([T((cx, cy, 0)) @ R(rot) @ Vector(p) for p in ((-L / 2 - 0.3, 0, H), (L / 2 + 0.3, 0, H))], 0.05, "M_BoatWood", n=6)
        for x in (-L / 2, 0, L / 2):
            for s in (1, -1):
                m.tube([T((cx, cy, 0)) @ R(rot) @ Vector(p) for p in ((x, s * W, 0.12), (x * 1.08, s * (W + 0.75), 0.0))], 0.012, "M_BoatWood", n=3)
        for s in (0.45, -0.45):                                                                  # bed rolls and a sack instead of a ground sheet
            m.tube([T((cx, cy, 0)) @ R(rot) @ Vector((x, s + 0.04 * math.sin(x * 5), 0.07)) for x in frange(-L / 2 + 0.6, L / 2 - 0.7, 0.3)], 0, "M_CampPatch", n=8,
                   shape=lambda i, t: [(0.30 * math.cos(b), 0.075 * math.sin(b)) for b in [2 * math.pi * k / 8 for k in range(8)]], sharp=180)
            m.add(transform(ellipsoid((L / 2 - 0.55, s, 0.14), (0.16, 0.27, 0.11), 10, 7, 0.1, s), (cx, cy, 0), (0, 0, rot)), "M_CampCanvas", sharp=180)
    for k in range(11):                                                             # fire: stones, charred logs, spit with a kettle
        a = 2 * math.pi * k / 11
        m.add(ellipsoid((math.cos(a) * 0.75, math.sin(a) * 0.75, 0.06), (0.17, 0.14, 0.13), 10, 7, 0.22, k), "M_CampStone", sharp=50)
    for k in range(6):
        a = math.pi * k / 6 + 0.2
        m.tube([(math.cos(a) * 0.62, math.sin(a) * 0.62, 0.05), (-math.cos(a) * 0.12, -math.sin(a) * 0.12, 0.30)], (0.07, 0.05), "M_CampChar", n=7)
    m.lathe([(0.13, 0.0), (0.11, 0.2), (0.05, 0.4), (0.0, 0.55)], "M_CampEmber", 12)
    for s in (1, -1):
        for y in (0.22, -0.22):
            m.tube([(s * 1.0, y, -0.1), (s * 1.0, -y * 0.4, 1.1)], 0.03, "M_BoatWood", n=5)
    m.tube([(-1.2, 0, 1.02), (1.2, 0, 1.02)], 0.028, "M_BoatWood", n=5)
    m.lathe([(0.42, 0.02), (0.44, 0.16), (0.58, 0.21), (0.72, 0.17), (0.74, 0.19), (0.75, 0.15)], "M_GunIron", 14, sharp=50)
    m.tube([(0, 0, 1.02), (0, 0, 0.76)], 0.01, "M_GunIron", n=4)
    for k in range(3):                                                              # logs to sit on
        a = math.radians(70 + 110 * k)
        c, t = Vector((math.cos(a) * 1.9, math.sin(a) * 1.9, 0.13)), Vector((-math.sin(a), math.cos(a), 0))
        driftwood(m, [c - t * 0.85, c, c + t * 0.8], 0.19, 0.14, 3 + k, twigs=2)
    scan(m, "treasure_chest", {"treasure_chest": ("M_CampChest", 1600)}, T((4.0, 1.0, 0.02)) @ R(35) @ Matrix.Scale(1.15 * q, 4))
    scan(m, "wooden_barrels_01", {"barrel01": ("M_CampBarrel", 900), "barrel02": ("M_CampBarrelB", 900)}, T((1.9, -3.7, 0)) @ R(20) @ Matrix.Scale(q, 4))
    for x, y, a in ((7.6, 3.6, -20), (7.9, -4.4, 25)):
        scan(m, "cannon_01", {"cannon_01": ("M_CampCannon", 1500)}, T((x, y, 0)) @ R(a) @ Matrix.Scale(q, 4))
    for k in range(70):                                                             # gold spilled from the chest
        a, r = rnd.uniform(0, 6.28), abs(rnd.gauss(0, 0.5))
        x, y = 4.0 + 0.75 * math.cos(math.radians(-55)) + r * math.cos(a), 1.0 + 0.75 * math.sin(math.radians(-55)) + r * math.sin(a)
        z = 0.015 + max(0, 0.16 - r * 0.35) * rnd.random()
        m.add(transform(circle_disc(0.028, 0.006), (x, y, z), (rnd.uniform(-25, 25), rnd.uniform(-25, 25), 0)), "M_ThroneGold", sharp=30)
    for a in (45, -45):                                                             # X marks the spot
        p = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)) * 3.9
        c = Vector((10.5, 0, 0.05 + (0.13 if a > 0 else 0)))
        driftwood(m, [c - p, c - p * 0.4, c + p * 0.35, c + p], 0.135, 0.075, 11 + int(a > 0), n=12, twigs=5)
    for k in range(26):                                                             # clutter: bottles, planks, a net, coconuts
        a, r = rnd.uniform(0, 6.28), rnd.uniform(1.4, 7.5)
        x, y = math.cos(a) * r, math.sin(a) * r
        if k % 3 == 0:
            m.add(ellipsoid((x, y, 0.07), (0.10, 0.09, 0.09), 9, 7, 0.08, k), "M_CampBark", sharp=180)
        elif k % 3 == 1:
            d = Matrix.Rotation(rnd.uniform(0, 6.28), 4, "Z")
            m.tube([Vector((x, y, 0.04)) + d @ Vector((q_, 0, 0)) for q_ in (0, 0.15, 0.17, 0.21, 0.29)], lambda t: (0.045 if t < 0.6 else 0.015), "M_CampChar", n=8)
        else:
            m.block((x, y, 0.03), (rnd.uniform(0.4, 1.1), 0.14, 0.03), (rnd.uniform(-5, 5), rnd.uniform(-4, 4), rnd.uniform(0, 180)), "M_BoatWood", 0.006, 0.006, 40 + k, 0.2)
    m.tube([(9.3, 2.2, -0.2), (9.55, 2.25, 0.95)], 0.02, "M_BoatWood", n=5)
    m.hull([(x, y, z) for x in (-1.0, 1.0) for y in (-0.6, 0.6) for z in (0, 1.05)])            # fire, chest, barrels, guns
    for x, y, r, h in ((4.0, 1.0, 0.5, 0.6), (1.9, -3.7, 0.7, 0.7), (7.6, 3.6, 0.8, 0.8), (7.9, -4.4, 0.8, 0.8)):
        m.hull([(x + r * i, y + r * j, z) for i in (-1, 1) for j in (-1, 1) for z in (0, h)])
    m.export(OUT, 40000, ao=0.8)
    camp_fx()


def circle_disc(r, h, n=8):
    v = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z) for z in (-h, h) for k in range(n)]
    return v, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(k, (k + 1) % n, (k + 1) % n + n, k + n) for k in range(n)]


def letters():
    """SPEEDSEAT on the volcano: nine single letters, 17 m high (placed larger), 5 m deep, white faces, grey sides, each on its own footing; faces -X"""
    m = LM("egg_letters")
    H, gap, y = 17.0, 3.0, 0.0
    parts = []
    for ch in "SPEEDSEAT":
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.size, cu.extrude, cu.offset, cu.resolution_u = ch, 24.0, 2.5, 0.75, 4
        t = bpy.data.objects.new("t", cu)
        bpy.context.collection.objects.link(t)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        P = [x.co.copy() for x in me.vertices]
        x0, x1, z0, z1 = min(p.x for p in P), max(p.x for p in P), min(p.y for p in P), max(p.y for p in P)
        k = H / (z1 - z0)
        w = (x1 - x0) * k
        V = [(-p.z, -(y + (p.x - x0) * k), (p.y - z0) * k + 1.5) for p in P]
        front = [tuple(q.vertices) for q in me.polygons if q.normal.z > 0.9]
        side = [tuple(q.vertices) for q in me.polygons if q.normal.z <= 0.9]
        parts.append((V, front, side, y, w))
        y += w + gap
        bpy.data.objects.remove(t, do_unlink=True)
    mid = (y - gap) / 2

    def grime(c, n):
        """rain runs down from the top edge, moss climbs from the foot"""
        run = max(0.0, nz(c.x, c.y * 0.9, c.z * 0.06, 1.0) + 0.25 * nz(c.y * 3.1, 7.0, c.z * 0.05))
        return min(1.0, max(0.0, 0.55 - (c.z - 1.5) * 0.10) * (0.6 + nz(c.y * 0.5, c.z * 0.3, 2.0)) + 0.40 * run), min(1.0, 0.25 * max(0.0, nz(c.y * 0.7, c.z * 0.1, 9.0)))

    def streak(c, n):
        return max(0, 0.18 - (c.z - 1.5) * 0.02) + 0.25 * max(0, nz(c.x, c.y, c.z * 0.15, 0.5)), 0.0
    for V, front, side, y0, w in parts:
        V = [(a, b + mid, c) for a, b, c in V]
        import bmesh
        for faces_, slot_, fn_ in ((front, "M_LetterFace", grime), (side, "M_LetterSide", streak)):
            bm = bmesh.new()                                    # cut into fields of about 1.4 m, so that dirt has points to hang on
            vs = [bm.verts.new(p) for p in V]
            for q in faces_:
                bm.faces.new([vs[i] for i in q])
            ys = [p[1] for p in V]
            for axis, lo, hi, st_ in ((2, 1.5, 18.5, 1.7), (1, min(ys), max(ys), 1.3)):
                for w_ in frange(lo, hi, st_)[1:-1]:
                    no = Vector((0, 0, 0))
                    no[axis] = 1
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=no * w_, plane_no=no)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
            bmesh.ops.delete(bm, geom=[v_ for v_ in bm.verts if not v_.link_faces], context="VERTS")
            bm.verts.index_update()
            on = slot_ == "M_LetterFace"                       # its picture spans the whole word (make_landmark_textures.py letters)
            m.obj([tuple(v_.co) for v_ in bm.verts], [tuple(v_.index for v_ in q.verts) for q in bm.faces], slot_, sharp=20 if on else 40, col=fn_,
                  uvs=[[(0.5 - v_.co.y / (2 * mid), (v_.co.z - 1.5) / 17.0) for v_ in q.verts] for q in bm.faces] if on else None)
            bm.free()
        m.add(box(-3.4, 3.4, mid - y0 - w - 0.6, mid - y0 + 0.6, -9.0, 1.5), "M_LetterSide", sharp=20, col=streak)
        for f in (0.22, 0.78):                          # struts behind
            yy = mid - y0 - w * f
            m.tube([(2.4, yy, 12.5), (9.5, yy, -3.0)], 0.42, "M_LhIron", n=8)
            m.tube([(2.4, yy, 5.5), (6.2, yy, 4.2)], 0.28, "M_LhIron", n=6)
            m.add(box(8.6, 10.6, yy - 1.0, yy + 1.0, -6.0, -1.6), "M_LetterSide", sharp=20, col=streak)
    print("LETTERS width", y - gap)
    m.export(OUT, 16000, ao=3.0)


def camp_fx():
    """flame and smoke of the pirates' fire: shells with moving noise (Content/Python/landmarks.py), no particles"""
    m = LM("egg_camp_fx")

    def shell(slot, prof, n, lean=0.0):
        V, F, U = [], [], []
        for i, (z, r) in enumerate(prof):
            for j in range(n + 1):
                a = 2 * math.pi * j / n
                wob = 0.05 * math.sin(z * 7 + 9 * lean) * min(1, z * 2) if slot == "M_FxFlame" else 0.0
                V.append((r * math.cos(a) + lean * z ** 1.4 + wob, r * math.sin(a) + wob * 0.7, z))
        for i in range(len(prof) - 1):
            for j in range(n):
                q = (i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j + 1, (i + 1) * (n + 1) + j)
                F.append(q)
                U.append([(j_ / n, i_ / (len(prof) - 1)) for j_, i_ in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))])
        m.obj(V, F, slot, uvs=U, sharp=180)
    shell("M_FxFlame", [(0.05, 0.30), (0.2, 0.36), (0.42, 0.30), (0.70, 0.19), (0.98, 0.09), (1.2, 0.02)], 12)
    for k, (h, lean, off) in enumerate(((1.45, 0.10, 0.10), (0.95, 0.35, 0.20), (1.15, 0.22, 0.17), (0.75, 0.42, 0.24), (1.0, 0.30, 0.19), (0.62, 0.5, 0.27))):          # tongues of different height
        a = k * 2.3
        n0 = len(m.objs)
        shell("M_FxFlame", [(0.03, 0.10), (0.15 * h, 0.15), (0.38 * h, 0.13), (0.62 * h, 0.09), (0.84 * h, 0.05), (h, 0.01)], 10, lean)
        for ob in m.objs[n0:]:
            ob.data.transform(Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((off, 0, 0)))
    shell("M_FxSmoke", [(0.9, 0.12), (1.6, 0.24), (2.8, 0.42), (4.4, 0.68), (6.4, 1.0), (8.8, 1.4), (11.0, 1.8)], 14, 0.10)
    m.export(OUT, 2000, ao=0)


def reef():
    """three corals that places.py sets one by one on the sea floor around the sunken Catalina"""
    rnd = random.Random(7)
    m = LM("egg_reef_brain")
    F = Field((-1.4, -1.4, -0.9), (1.4, 1.4, 1.2), 0.07)
    f = su(F.ell((0, 0, 0), (1.05, 0.95, 0.72)), F.ell((0.7, 0.6, -0.1), (0.55, 0.5, 0.42)), 0.12)
    groove = np.abs(np.sin(F.x * 13 + F.noise(0.7, 3) * 7) + np.sin(F.y * 13 + F.noise(0.7, 5) * 7))
    v, q = F.mesh(f + 0.035 * np.clip(1 - groove, 0, 1) + F.noise(0.9, 2) * 0.10)
    decimate(m.obj(v, q, "M_ReefA", sharp=180, col=lambda c, n: (max(0, 0.2 - c.z * 0.5), max(0, n.z - 0.6))), 3600)
    m.export(OUT, 4000, ao=0.5)
    m = LM("egg_reef_branch")

    def grow(p, d, r, n):
        e = p + d * rnd.uniform(0.28, 0.42) * (0.6 + n * 0.16)
        m.tube([p, p.lerp(e, 0.5) + Vector((rnd.uniform(-.03, .03), rnd.uniform(-.03, .03), 0)), e], (r, r * 0.8), "M_ReefB", n=8, sharp=180, col=lambda c, q_: (0, min(1, max(0, c.z - 0.35) * 1.3)))
        if n:
            for _ in range(2 if n < 3 else 3):
                k = (d + Vector((rnd.uniform(-.8, .8), rnd.uniform(-.8, .8), rnd.uniform(0.0, .5)))).normalized()
                grow(e - d * r * 0.4, k, r * 0.78, n - 1)
    for k in range(4):
        a = k * 1.7
        grow(Vector((0.1 * math.cos(a), 0.1 * math.sin(a), -0.35)), Vector((math.cos(a) * 0.6, math.sin(a) * 0.6, 0.8)).normalized(), 0.062, 3)
    m.export(OUT, 5000, ao=0.5)
    m = LM("egg_reef_sponge")
    for k in range(6):
        a, r, h = k * 1.05, rnd.uniform(0.09, 0.17), rnd.uniform(0.5, 1.2)
        b = Vector((0.24 * math.cos(a), 0.24 * math.sin(a), -0.4))
        top = b + Vector((0.22 * math.cos(a), 0.22 * math.sin(a), h + 0.4))
        pts = [b.lerp(top, i / 6) + Vector((nz(i * 0.7, k), nz(k, i * 0.7), 0)) * 0.05 for i in range(7)]
        inner = [pts[-1] - (top - b).normalized() * z for z in (0.0, 0.12, 0.3)]
        rad = [r * (0.8 + 0.3 * i / 6 + 0.08 * math.sin(i * 2.3)) for i in range(7)] + [r * 0.78, r * 0.7, r * 0.5]
        m.tube(pts + inner, 0, "M_ReefC", n=14, sharp=180, shape=lambda i, t: [(rad[i] * math.cos(b_), rad[i] * math.sin(b_)) for b_ in [2 * math.pi * j / 10 for j in range(10)]])
    m.export(OUT, 3000, ao=0.4)


def reef_head(name, seed, kinds):
    """dead rock with living coral on it: 0 round heads, 1 plates, 2 stubby fingers, 3 thickets of staghorn, 4 sea fans, 5 tube sponges"""
    rnd = random.Random(seed)
    m = LM(name)
    F = Field((-2.6, -2.4, -1.2), (2.6, 2.4, 2.2), 0.10)
    q_ = lambda a: rnd.uniform(-a, a)      # noqa: E731
    f = su(su(F.ell((0, 0, -0.2), (1.6 + q_(0.3), 1.3 + q_(0.2), 1.05 + q_(0.25))), F.ell((1.0, 0.7 + q_(0.4), -0.3), (1.1, 0.95, 0.75)), 0.4), F.ell((-1.1, -0.7 + q_(0.5), -0.35), (1.0, 0.9, 0.65)), 0.4)
    f = f + F.noise(0.9, seed) * 0.46 + F.noise(0.38, seed + 1) * 0.24
    v, q = F.mesh(f)
    rock = decimate(m.obj(v, q, "M_ReefRock", sharp=180, col=lambda c, n: (min(1, 0.45 * max(0, n.z) + 0.25 + 0.5 * max(0, nz(c.x, c.y, c.z, 3.5))), min(1, max(0, nz(c.x + 9, c.y, c.z, 2.2)) * 1.7))), 3800) or m.objs[-1]
    rock.data.update()
    for k in range(32):
        x, y = rnd.uniform(-1.8, 1.8), rnd.uniform(-1.5, 1.5)
        hit = rock.ray_cast(Vector((x, y, 5)), Vector((0, 0, -1)))
        if not hit[0] or hit[1].z < -0.6:
            continue
        p, n, kind = hit[1], hit[2], kinds[k % len(kinds)]
        if kind == 0:
            r_ = rnd.uniform(0.18, 0.55)
            m.add(ellipsoid(tuple(p + n * r_ * 0.2), (r_, r_ * rnd.uniform(0.75, 1.0), r_ * rnd.uniform(0.6, 0.9)), 16, 11, 0.09, k), "M_ReefA", sharp=180, col=lambda c, n_: (max(0, 0.3 - n_.z * 0.4), max(0, n_.z - 0.6)))
        elif kind == 1:                                        # shelves over each other like roof tiles, grown out of the rock on one side
            out = Vector((p.x, p.y, 0)).normalized() if p.xy.length > 0.2 else Vector((1, 0, 0))
            a0 = math.atan2(out.y, out.x)
            for j in range(rnd.randint(4, 6)):
                r_, a1 = rnd.uniform(0.30, 0.62), a0 + q_(0.9)
                c0 = p + Vector((0.12 * math.cos(a1), 0.12 * math.sin(a1), -0.10 + 0.085 * j))
                V, F_ = [], []
                nr, na = 5, 18
                for lay in (0, 1):
                    for i in range(nr + 1):
                        for w in range(na + 1):
                            t, b_ = i / nr, -1.9 + 3.8 * w / na
                            edge = r_ * (0.62 + 0.38 * math.cos(b_ * 0.62)) * (1 + 0.30 * nz(b_ * 1.7, k, j) + 0.10 * nz(b_ * 5.0, j, k))
                            h = 0.20 * t ** 1.4 * r_ + 0.05 * t * nz(b_ * 3.0, t * 2, k + j) - lay * 0.035 * (1.25 - t)
                            V.append(c0 + Vector((math.cos(a1 + b_) * t * edge, math.sin(a1 + b_) * t * edge, h)))
                o_, n1 = (nr + 1) * (na + 1), na + 1
                for i in range(nr):
                    for w in range(na):
                        a = i * n1 + w
                        F_.append((a, a + n1, a + n1 + 1, a + 1))
                        F_.append((o_ + a + 1, o_ + a + n1 + 1, o_ + a + n1, o_ + a))
                for w in range(na):
                    a = nr * n1 + w
                    F_.append((a, o_ + a, o_ + a + 1, a + 1))
                m.obj(V, F_, "M_ReefB", sharp=60, col=lambda c, n_, c0=c0, r_=r_: (0.35 if n_.z < 0 else 0.1, min(1, max(0, (c - c0).length / r_ - 0.72) * 2.5)))
        elif kind == 2:
            for j in range(8):
                a, t = rnd.uniform(0, 6.28), rnd.uniform(0.1, 0.5)
                d = Vector((math.cos(a) * t, math.sin(a) * t, 1)).normalized()
                m.tube([p + d * -0.05, p + d * rnd.uniform(0.18, 0.45)], (0.075, 0.045), "M_ReefC", n=6, sharp=180, col=lambda c, n_, p=p: (0, min(1, max(0, c.z - p.z - 0.25) * 3)))
        elif kind == 3:
            for j in range(9):
                a, t = rnd.uniform(0, 6.28), rnd.uniform(0.3, 1.1)
                d = Vector((math.cos(a) * t, math.sin(a) * t, 1)).normalized()
                L = rnd.uniform(0.4, 0.75)
                e = p + d * L + Vector((q_(0.06), q_(0.06), 0.05))
                m.tube([p + d * -0.05, p + d * L * 0.5 + Vector((q_(0.05), q_(0.05), 0)), e], (0.045, 0.018), "M_ReefD", n=5, sharp=180, col=lambda c, n_, p=p: (0, min(1, max(0, (c - p).length - 0.45) * 3)))
                b_ = p + d * L * 0.55
                m.tube([b_, b_ + (d + Vector((q_(0.9), q_(0.9), 0.2))).normalized() * L * 0.45], (0.032, 0.014), "M_ReefD", n=5, sharp=180)
        elif kind == 4:                                        # a fan: branches in one plane
            a = rnd.uniform(0, 3.14)
            u, L = Vector((math.cos(a), math.sin(a), 0)), rnd.uniform(0.55, 0.95)
            m.tube([p - Vector((0, 0, 0.05)), p + Vector((0, 0, L * 0.3))], (0.035, 0.025), "M_ReefE", n=5, sharp=180)
            for j in range(13):
                b_ = math.radians(-62 + 124 * j / 12)
                pts = [p + Vector((0, 0, L * 0.18))]
                for i in range(1, 5):
                    pts.append(p + Vector((0, 0, L * 0.18)) + (u * math.sin(b_ * (0.6 + 0.1 * i)) + Vector((0, 0, math.cos(b_)))) * L * 0.8 * i / 4 * (0.9 + 0.2 * nz(j, i, k)) + u.cross(Vector((0, 0, 1))) * 0.04 * math.sin(i + j))
                m.tube(pts, (0.013, 0.005), "M_ReefE", n=4, sharp=180)
                if j:
                    for i in range(2, 5):
                        m.tube([last_[i], pts[i].lerp(pts[i - 1], 0.3)], 0.005, "M_ReefE", n=3, sharp=180)
                last_ = pts
        else:
            for j in range(5):
                a, h, r_ = j * 1.26, rnd.uniform(0.25, 0.65), rnd.uniform(0.05, 0.085)
                b_ = p + Vector((0.11 * math.cos(a), 0.11 * math.sin(a), -0.05))
                t_ = b_ + Vector((0.10 * math.cos(a), 0.10 * math.sin(a), h))
                m.tube([b_, b_.lerp(t_, 0.5), t_, t_ - Vector((0, 0, 0.02)), t_ - Vector((0, 0, 0.14))], 0, "M_ReefC", n=8, sharp=60,
                       shape=lambda i, t, r_=r_: [((r_ * (0.8, 0.95, 1.05, 0.75, 0.6)[i]) * math.cos(w_), (r_ * (0.8, 0.95, 1.05, 0.75, 0.6)[i]) * math.sin(w_)) for w_ in [2 * math.pi * z_ / 8 for z_ in range(8)]])
    m.export(OUT, 13000, ao=0.7)


def reef_site():
    """for the sea floor round the Catalina: a coral head of several kinds on dead rock, table corals, a drift of sand, what broke off the aircraft"""
    for name_, seed_, kinds in (("egg_reef_head", 31, (0, 2, 5, 0, 1, 2, 4)), ("egg_reef_head_b", 57, (3, 4, 0, 3, 2, 4, 5)), ("egg_reef_head_c", 83, (0, 0, 1, 2, 0, 3))):
        reef_head(name_, seed_, kinds)
    m = LM("egg_sand_drift")                                    # 6 x 2.6 m, steep on the side of what it lies against (+y), long tongue on the other
    V, F_ = [], []
    nx, ny = 26, 14
    for i in range(nx + 1):
        for j in range(ny + 1):
            u, w = -1 + 2 * i / nx, -1 + 2 * j / ny
            h = max(0.0, 1 - u * u) ** 0.8 * (max(0.0, 1 + w) / 2) ** 1.7 * (1 if w < 0.8 else (1 - w) / 0.2)
            V.append((3.0 * u + 0.2 * nz(u * 2, w * 2), 1.3 * w, 0.85 * h * (1 + 0.35 * nz(u * 2.2, w * 1.5, 4)) + 0.015 * math.sin(w * 24 + 3 * nz(u * 2, w)) * min(1, h * 5) - 0.06))
    for i in range(nx):
        for j in range(ny):
            a = i * (ny + 1) + j
            F_.append((a, a + ny + 1, a + ny + 2, a + 1))
    m.obj(V, F_, "M_SandDrift", sharp=180)
    m.export(OUT, 1500, ao=0)
    m = LM("egg_wreck_debris")                                   # a torn panel with its frames, an engine cowl, a propeller half in the sand, a drum
    grow = lambda c, n: (0.35 * max(0, n.z) + max(0, nz(c.x, c.y, c.z, 0.9)), max(0, nz(c.x, c.y, c.z, 2.0) - 0.2))      # noqa: E731
    V, F_ = [], []
    for i in range(13):
        for j in range(7):
            x, y = -1.6 + 3.2 * i / 12, -0.8 + 1.6 * j / 6
            torn = 0.25 * nz(x * 2, y * 2, 1) * (abs(y) > 0.7 or abs(x) > 1.5)
            V.append((x + torn, y + torn, 0.35 * math.cos(y * 1.4) + 0.12 * nz(x, y, 2) + 0.10 * x))
    for i in range(12):
        for j in range(6):
            if (i, j) not in ((3, 2), (4, 2), (9, 5), (11, 0)):
                a = i * 7 + j
                F_.append((a, a + 7, a + 8, a + 1))
    m.obj(V, F_, "M_AluTile", sharp=40, col=grow)
    for x in (-1.2, -0.4, 0.4, 1.2):
        m.tube([(x, -0.9 + 0.3 * k, 0.35 * math.cos((-0.9 + 0.3 * k) * 1.4) + 0.10 * x - 0.05) for k in range(7)], 0.04, "M_AluTile", n=4, col=grow)
    m.lathe([(0.0, 0.62), (0.2, 0.70), (0.75, 0.74), (0.95, 0.68), (0.95, 0.60), (0.2, 0.62)], "M_AluTile", 22, center=(0, 0, 0), sharp=40, col=grow)
    m.objs[-1].data.transform(Matrix.Translation((2.9, 1.1, 0.15)) @ Euler((math.radians(64), 0, math.radians(35))).to_matrix().to_4x4())
    for k in range(3):
        a = math.radians(120 * k + 25)
        rg = []
        for i in range(9):
            t = i / 8
            c, w, tw = 0.12 + 1.55 * t, 0.10 + 0.09 * math.sin(math.pi * min(1, t * 1.1)), math.radians(60 - 45 * t)
            rg.append([(c * math.cos(a) - x * math.cos(tw) * math.sin(a), c * math.sin(a) + x * math.cos(tw) * math.cos(a), x * math.sin(tw) + y) for x, y in ((-w, 0), (0, 0.025), (w, 0), (0, -0.025))])
        m.loft(rg, "M_ElectraProp", sharp=60, col=grow)
    m.add(ellipsoid((0, 0, 0), (0.2, 0.2, 0.28), 12, 8), "M_ElectraProp", sharp=180, col=grow)
    for ob in m.objs[-4:]:
        ob.data.transform(Matrix.Translation((-2.7, 0.9, 0.35)) @ Euler((math.radians(48), math.radians(12), 0)).to_matrix().to_4x4())
    m.lathe([(0, 0.0), (0, 0.28), (0.29, 0.285), (0.30, 0.30), (0.31, 0.285), (0.58, 0.285), (0.59, 0.30), (0.60, 0.285), (0.88, 0.28), (0.86, 0.0)], "M_LhIron", 18, sharp=40, col=grow)
    m.objs[-1].data.transform(Matrix.Translation((0.6, -1.9, 0.16)) @ Euler((math.radians(84), math.radians(10), math.radians(20))).to_matrix().to_4x4())
    m.export(OUT, 5000, ao=0.6)


def bottle():
    """Message in a bottle, 3.5 m, floats on its side, shoulder and body out of the water. One closed body of glass: what is seen in it (far wall, rolled letter with
    its ribbon) is worked out by landmarks.special("glass"), so the sea never shows inside. A lump of sealing wax over the cork."""
    m = LM("egg_bottle")
    cp = [(-0.66, 0.0), (-0.70, 0.20), (-0.735, 0.36), (-0.70, 0.455), (-0.60, 0.512), (-0.45, 0.53), (0.30, 0.53), (1.00, 0.53), (1.18, 0.522), (1.34, 0.485), (1.50, 0.405), (1.64, 0.315), (1.78, 0.245), (1.92, 0.205),
          (2.10, 0.19), (2.30, 0.185), (2.345, 0.20), (2.37, 0.232), (2.42, 0.242), (2.47, 0.240), (2.505, 0.225), (2.515, 0.19)]
    pts = [(p.x, max(0.0, p.y)) for p in spline([(a, b, 0) for a, b in cp], 66)]
    m.lathe(pts, "M_LmGlass", 56, sharp=180)
    cork = [(2.44, 0.165), (2.62, 0.176), (2.80, 0.186), (2.835, 0.178), (2.85, 0.150), (2.852, 0.0)]
    m.lathe(cork, "M_BottleCork", 28, sharp=40)
    for v in m.objs[-1].data.vertices:                                              # crumbled
        k = 1 + 0.05 * nz(v.co.x * 9, v.co.y * 9, v.co.z * 9)
        v.co.x, v.co.y = v.co.x * k, v.co.y * k
    wax = [(2.30, 0.196), (2.33, 0.232), (2.38, 0.252), (2.46, 0.258), (2.53, 0.250), (2.57, 0.225), (2.585, 0.200), (2.592, 0.165)]          # a collar over the rim, the cork sticks out of it
    m.lathe([(p.x, max(0.0, p.y)) for p in spline([(a, b, 0) for a, b in wax], 30)], "M_BottleWax", 36, sharp=180)
    ob = m.objs[-1]
    for v in ob.data.vertices:
        a = math.atan2(v.co.y, v.co.x)
        k = 1 + 0.06 * nz(math.cos(a) * 1.5, math.sin(a) * 1.5, v.co.z * 3.0) + 0.025 * nz(math.cos(a) * 6, math.sin(a) * 6, v.co.z * 14.0)          # pressed by hand, chipped
        v.co.x, v.co.y = v.co.x * k, v.co.y * k
        if v.co.z < 2.36:                                                          # the lower edge runs
            v.co.z -= 0.055 * max(0, math.sin(a * 5 + 1.0)) + 0.03 * math.sin(a * 3)
    for a, L in ((0.5, 0.30), (1.7, 0.16), (2.7, 0.38), (3.9, 0.22), (5.3, 0.27)):                    # drips down the neck
        c, s_ = math.cos(a), math.sin(a)
        r_ = lambda z: float(np.interp(z, [q[0] for q in pts[20:]], [q[1] for q in pts[20:]]))      # noqa: E731
        m.tube([(c * (r_(z) + 0.004), s_ * (r_(z) + 0.004), z) for z in [2.40 - (L + 0.06) * i / 7 for i in range(8)]], lambda t: 0.030 - 0.008 * t + 0.020 * max(0.0, t - 0.7) / 0.3 * (1 if t < 0.97 else 0.5), "M_BottleWax", n=10, sharp=180)
    for k in range(3):
        m.tube([(0.222 * math.cos(a), 0.222 * math.sin(a), 1.90 + 0.052 * k + 0.02 * math.sin(a)) for a in [2 * math.pi * i / 28 for i in range(29)]], 0.028, "M_BottleCork", n=7, sharp=180)
    lean = Matrix.Translation((0, 0, 0.26)) @ Matrix.Rotation(math.radians(79), 4, "Y") @ Matrix.Translation((0, 0, -0.75))          # landmarks.special("glass") undoes this
    for ob in m.objs:
        ob.data.transform(lean)
    m.export(OUT, 14000, ao=0)


def f1():
    """Formula 1 car in the hangar, 5.6 x 2.0 m: sculpted body with undercut side pods, floor, wings of several elements, halo, slicks"""
    m = LM("egg_f1")
    F = Field((-2.9, -0.95, 0.02), (3.0, 0.95, 1.12), 0.035)
    mir = lambda fn: np.minimum(fn(1), fn(-1))      # noqa: E731
    f = F.path([(2.85, 0, 0.30), (2.2, 0, 0.36), (1.5, 0, 0.44), (0.8, 0, 0.47)], [0.09, 0.14, 0.21, 0.27])                 # nose
    f = su(f, F.box((0.1, 0, 0.42), (0.95, 0.30, 0.22), 0.12), 0.12)
    f = su(f, F.box((-0.45, 0, 0.16), (1.25, 0.34, 0.10), 0.06), 0.10)                                                       # tub, down to the floor
    f = su(f, F.path([(-0.35, 0, 0.78), (-0.9, 0, 0.70), (-1.6, 0, 0.52), (-2.35, 0, 0.36)], [0.20, 0.21, 0.17, 0.10]), 0.14)   # engine cover
    f = su(f, F.path([(-0.28, 0, 0.93), (-0.75, 0, 0.90)], [0.115, 0.10]), 0.08)                                             # air box
    f = su(f, mir(lambda s: F.path([(0.30, s * 0.52, 0.47), (-0.3, s * 0.56, 0.44), (-1.0, s * 0.44, 0.36), (-1.9, s * 0.16, 0.28)], [0.19, 0.22, 0.19, 0.12])), 0.12)
    f = ss(f, mir(lambda s: F.path([(0.62, s * 0.60, 0.19), (-0.5, s * 0.72, 0.15), (-1.3, s * 0.6, 0.12)], [0.17, 0.17, 0.12])), 0.06)      # undercut
    f = ss(f, mir(lambda s: F.box((0.58, s * 0.54, 0.51), (0.16, 0.15, 0.075), 0.03)), 0.02)                                 # inlets
    f = ss(f, F.box((-0.17, 0, 0.93), (0.12, 0.075, 0.07), 0.03), 0.02)
    f = ss(f, F.ell((0.33, 0, 0.74), (0.52, 0.235, 0.30)), 0.03)                                                             # cockpit
    v, q = F.mesh(f)

    def livery(c, n):
        return 0.0, 0.0
    decimate(m.obj(v, q, "M_F1Paint", sharp=180, col=livery), 11000)
    m.add(extrude_floor([(0.95, 0.25), (0.75, 0.72), (-1.0, 0.76), (-1.45, 0.50), (-2.3, 0.44)], 0.045, 0.075), "M_ThroneCarbon", sharp=25)
    foil = lambda le, z, ch, th, tilt: [(le + ax * math.cos(tilt) + az * math.sin(tilt), z - ax * math.sin(tilt) + az * math.cos(tilt)) for ax, az in airfoil(ch, th, 14)]      # noqa: E731

    def plane(le, z, ch, tilt, half, slot, sweep=0.0, rise=0.0):
        rg = []
        for i in range(13):
            y = -half + 2 * half * i / 12
            k = abs(y) / half
            rg.append([(x - sweep * k, y, zz + rise * k ** 3) for x, zz in foil(le, z, ch, 0.09, math.radians(tilt))])
        m.loft(rg, slot, sharp=50)
    plane(2.98, 0.10, 0.34, 4, 0.98, "M_F1White", 0.22, 0.03)                                                                 # front wing
    plane(2.70, 0.145, 0.22, 16, 0.98, "M_F1Paint", 0.20, 0.05)
    plane(2.52, 0.205, 0.17, 27, 0.98, "M_F1Paint", 0.17, 0.06)
    plane(-2.18, 0.80, 0.34, 12, 0.50, "M_F1Paint")                                                                           # rear wing
    plane(-2.42, 0.90, 0.17, 34, 0.50, "M_F1White")
    plane(-2.30, 0.42, 0.22, 14, 0.40, "M_ThroneCarbon")
    for s in (1, -1):
        m.add(extrude_side([(2.80, 0.07), (2.18, 0.07), (2.16, 0.28), (2.55, 0.30), (2.78, 0.18)], s * 0.985, 0.012), "M_F1White", sharp=20)
        m.add(extrude_side([(-2.10, 0.36), (-2.55, 0.36), (-2.66, 0.70), (-2.66, 0.98), (-2.12, 0.98), (-2.08, 0.72)], s * 0.51, 0.012), "M_F1Paint", sharp=20)
        m.tube([(0.98, s * 0.02, 0.60), (0.98, 0, 0.60)], 0.02, "M_ThroneCarbon", n=5)
        m.tube([(0.35, s * 0.42, 0.72), (0.55, s * 0.24, 0.62)], 0.012, "M_ThroneCarbon", n=5)
        m.add(ellipsoid((0.40, s * 0.50, 0.74), (0.05, 0.085, 0.04), 10, 6), "M_F1Paint", sharp=60)
        for wx, w, y in ((1.72, 0.135, 0.80), (-1.78, 0.185, 0.80)):
            r = 0.355
            wheel = [(-w, r * 0.62), (-w, r * 0.80), (-w * 0.86, r * 0.95), (-w * 0.6, r), (w * 0.6, r), (w * 0.86, r * 0.95), (w, r * 0.80), (w, r * 0.62)]
            lx = lambda prof, n=36: [[(wx + rr * math.cos(2 * math.pi * k / n), s * y + s * o, r + rr * math.sin(2 * math.pi * k / n)) for k in range(n)] for o, rr in prof]      # noqa: E731,B023
            m.loft(lx(wheel), "M_F1Tyre", caps=(False, False), sharp=40)
            m.loft(lx([(w * 0.985, r * 0.755), (w * 1.012, r * 0.75), (w * 1.012, r * 0.71), (w * 0.985, r * 0.705)]), "M_F1Yellow", caps=(False, False), sharp=40)
            m.loft(lx([(w, r * 0.63), (w * 0.80, r * 0.60), (w * 0.62, r * 0.22), (w * 0.80, r * 0.14), (w * 0.84, 0.0)], 24), "M_F1Rim", caps=(False, False), sharp=40)
            m.loft(lx([(-w, r * 0.63), (-w * 0.6, r * 0.3), (-w * 0.6, 0.0)], 18), "M_F1Rim", caps=(False, False), sharp=40)
            for k in range(10):
                a = 2 * math.pi * k / 10
                p = lambda rr, o: (wx + rr * math.cos(a), s * (y + o), r + rr * math.sin(a))      # noqa: E731,B023
                m.tube([p(r * 0.16, w * 0.80), p(r * 0.60, w * 0.88)], 0.016, "M_F1Rim", n=4)
            for dx, z0, z1 in ((0.24, 0.42, 0.50), (-0.24, 0.42, 0.50), (0.16, 0.22, 0.26), (-0.22, 0.22, 0.26)):               # wishbones
                m.tube([(wx + dx, s * (0.16 if wx > 0 else 0.12), z0), (wx, s * (y - w), z1)], 0.014, "M_ThroneCarbon", n=5)
    halo = [(-0.32, 0.30, 0.80), (0.05, 0.31, 0.87), (0.45, 0.24, 0.89), (0.72, 0.09, 0.87), (0.76, 0.0, 0.865)]                   # halo
    m.tube(halo + [(x, -y, z) for x, y, z in halo[-2::-1]], 0.027, "M_ThroneCarbon", n=8)
    m.tube([(0.76, 0, 0.865), (0.98, 0, 0.66)], (0.022, 0.03), "M_ThroneCarbon", n=7)
    m.add(ellipsoid((0.12, 0, 0.78), (0.15, 0.125, 0.14), 18, 12), "M_F1White", sharp=180)                                         # helmet, wheel
    m.add(ellipsoid((0.185, 0, 0.785), (0.10, 0.108, 0.042), 14, 8), "M_KrakenPupil", sharp=180)
    m.add(box(0.56, 0.59, -0.13, 0.13, 0.60, 0.70), "M_ThroneCarbon", sharp=20)
    m.add(box(-0.36, -0.29, -0.06, 0.06, 1.0, 1.06), "M_F1Yellow", sharp=20)
    for s in (1, -1):
        m.text("25", 0.20, 0.004, "M_F1White", (-0.75, s * 0.245, 0.74), (90 - 0, 0, 180 if s > 0 else 0), bold=0.006)
        m.text("SPEEDSEAT", 0.105, 0.004, "M_F1White", (-2.36, s * 0.528, 0.88), (90, 0, 180 if s > 0 else 0), bold=0.003)
    m.export(OUT, 26000, ao=0.6)


def extrude_floor(half, z0, z1):
    o = half + [(x, -y) for x, y in half[::-1]]
    n = len(o)
    v = [(x, y, z0) for x, y in o] + [(x, y, z1) for x, y in o]
    return v, [tuple(range(n)), tuple(range(n, 2 * n))[::-1]] + [(k, k + n, (k + 1) % n + n, (k + 1) % n) for k in range(n)]


def extrude_side(o, y, t):
    n = len(o)
    v = [(x, y - t, z) for x, z in o] + [(x, y + t, z) for x, z in o]
    return v, [tuple(range(n)), tuple(range(n, 2 * n))[::-1]] + [(k, k + n, (k + 1) % n + n, (k + 1) % n) for k in range(n)]


def duck():
    """The giant rubber duck, 10.8 m (placed at scale 3): one smooth vinyl body with a mould seam, wings, tail and beak, a gull on top"""
    m = LM("egg_duck")
    F = Field((-6.2, -4.2, -1.6), (6.4, 4.2, 9.2), 0.125)
    f = F.ell((-0.5, 0, 1.3), (4.6, 3.45, 2.7))
    f = su(f, F.path([(-2.8, 0, 2.0), (-4.1, 0, 2.9), (-5.0, 0, 3.8), (-5.7, 0, 4.9)], [1.9, 1.45, 0.95, 0.30], 0.3), 0.8)                    # one tail
    f = su(f, F.ell((1.9, 0, 6.0), (2.55, 2.4, 2.35)), 0.75)                                                       # head
    for s in (1, -1):
        w = F.ell((-0.8, s * 3.0, 1.75), (2.5, 0.75, 1.35), (0, 10, 0))
        f = su(f, w, 0.45)
    f = np.maximum(f, -(F.z + 1.2))
    f = f - 0.08 * np.exp(-(F.y / 0.15) ** 4) + 0.012 * np.exp(-((np.abs(F.y) - 0.24) / 0.10) ** 2)          # welt of the mould seam from beak to tail
    f = f + F.noise(1.5, 5) * 0.012                                                                            # the vinyl is not quite taut
    for x_ in (-3.6, -2.0, -0.4, 1.2):                                                                        # flat welded seams between the panels of the hull
        q_ = np.abs(F.x - x_)
        f = f - 0.065 * np.exp(-(q_ / 0.15) ** 4) * (F.z < 3.2) * np.clip((3.2 - F.z) / 0.6, 0, 1)
    f = f - 0.065 * np.exp(-((F.z - 0.95) / 0.15) ** 4) * (np.abs(F.x) < 5.2)
    for q_, k_ in ((np.abs(F.z - 0.95) + 9.0 * (np.abs(F.x) > 5.0), F.x), (np.abs(F.x + 2.0) + 9.0 * (F.z > 3.0), F.z), (np.abs(F.x + 0.4) + 9.0 * (F.z > 3.0), F.z), (np.abs(F.x - 1.2) + 9.0 * (F.z > 3.0), F.z), (np.abs(F.y), F.x + F.z)):
        f = f + 0.020 * np.sin(k_ * 9.0 + 3.0 * F.noise(1.3, 9)) * np.exp(-((q_ - 0.30) / 0.22) ** 2) * np.clip(0.4 + 1.5 * F.noise(2.2, 12), 0, 1)          # the skin puckers beside the welds
    v, q = F.mesh(f)

    def dirt(c, n):
        """clean vinyl, a line of dirt and algae at the water, a grey film above it and in the joint of the neck"""
        g = 0.5 + 0.5 * nz(c.x * 0.9, c.y * 0.9, 3.0, 1.0) + 0.25 * nz(c.x * 3, c.y * 3, c.z * 0.4, 1.0)
        return min(1.0, max(0.0, 1.0 - max(0.0, c.z) / (0.14 + 0.16 * g)) * 1.1 + max(0.0, 1.1 - c.z) * 0.16 * g), min(1.0, max(0.0, 0.62 - abs(c.z - 0.42 - 0.25 * g) * 2.6) + 0.35 * max(0.0, nz(c.x * 2.6, c.y * 2.6, c.z * 0.5, 1.0)) * max(0.0, 1.0 - c.z / 2.2))
    body = m.obj(v, q, "M_DuckYellowNew", sharp=180, col=dirt)
    decimate(body, 25000)
    for a_ in (62, -62, 180):                                                                                  # welded patches with mooring rings, ropes down to the anchors
        ca_, sa_ = math.cos(math.radians(a_)), math.sin(math.radians(a_))
        hit = body.ray_cast(Vector((-0.5 + 8 * ca_, 7 * sa_, 0.62)), Vector((-ca_, -sa_ * 7 / 8, 0)).normalized())
        if not hit[0]:
            continue
        p_, n_ = hit[1].copy(), hit[2].copy()
        M_ = Matrix.Translation(p_) @ n_.to_track_quat("Z", "Y").to_matrix().to_4x4()
        o_ = len(m.objs)
        m.lathe([(-0.12, 0.50), (0.0, 0.46), (0.020, 0.42), (0.020, 0.36), (0.034, 0.33), (0.036, 0.0)], "M_DuckYellowNew", 28, sharp=180, col=lambda c, n: (0.25, 0.10))          # welded on, of the same skin
        m.lathe([(0.03, 0.17), (0.055, 0.15), (0.06, 0.0)], "M_DuckRing", 18, sharp=60)
        m.tube([(0.10 * math.cos(b), 0, 0.10 + 0.10 * math.sin(b)) for b in [2 * math.pi * k / 14 for k in range(15)]], 0.022, "M_DuckRope", n=6)          # (rides on the swell like the duck)
        for ob_ in m.objs[o_:]:
            ob_.data.transform(M_)
        e_ = p_ + n_ * 0.20
        far = Vector((ca_, sa_, 0))
        m.tube([e_ + far * (3.2 * t) + Vector((0, 0, -1.00 * t - 0.75 * t * (1.6 - t))) for t in [i / 10 for i in range(11)]], 0.035, "M_DuckRope", n=6, sharp=180)
    for x_, y_, r_ in ((-2.55, 0.95, 1.0), (0.15, -2.35, 0.75)):                                                # valves: collar, neck, cap with a grip
        hit = body.ray_cast(Vector((x_, y_, 9.0)), Vector((0, 0, -1)))
        if hit[0]:
            M_ = Matrix.Translation(hit[1]) @ hit[2].to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Scale(r_, 4)
            o_ = len(m.objs)
            m.lathe([(-0.10, 0.44), (0.0, 0.40), (0.022, 0.35), (0.03, 0.20), (0.10, 0.17)], "M_DuckYellowNew", 28, sharp=180, col=lambda c, n: (0.20, 0.0))
            m.lathe([(0.07, 0.20), (0.09, 0.225), (0.20, 0.225), (0.22, 0.20), (0.22, 0.0)], "M_DuckRing", 22, sharp=40)
            m.add(box(-0.17, 0.17, -0.025, 0.025, 0.20, 0.30), "M_DuckRing", sharp=30)
            for ob_ in m.objs[o_:]:
                ob_.data.transform(M_)
    G = Field((2.6, -2.2, 4.0), (6.4, 2.2, 7.2), 0.075)
    up = G.ell((3.7, 0, 5.85), (1.35, 1.30, 0.78), (0, 8, 0))
    up = su(up, G.ell((4.75, 0, 5.62), (1.15, 1.12, 0.30), (0, -8, 0)), 0.55)                # broad flat bill, turned up at the end
    lo = G.ell((3.95, 0, 5.02), (1.35, 0.95, 0.26), (0, -4, 0))
    v, q = G.mesh(su(up, lo, 0.05))
    decimate(m.obj(v, q, "M_DuckBeakNew", sharp=180), 5000)
    for s in (1, -1):
        d = Vector((0.78, s * 0.60, 0.22)).normalized()
        c = Vector((1.9 + d.x * 2.42, d.y * 2.28, 6.0 + d.z * 2.23)) + d * 0.09
        yaw = math.degrees(math.atan2(d.y, d.x))
        m.add(transform(ellipsoid((0, 0, 0), (0.12, 0.46, 0.6), 24, 16), c, (0, -10, yaw)), "M_DuckEyeWhite", sharp=180)

        def cap(cy, cz, r, lift, slot):
            """a disc that follows the eyeball, like printed on it"""
            V, F = [], []
            for i in range(6):
                for j in range(20):
                    a = 2 * math.pi * j / 20
                    y, z = cy + r * i / 5 * math.cos(a), cz + r * i / 5 * math.sin(a)
                    V.append((0.12 * math.sqrt(max(0.0, 1 - y * y - z * z)) + lift, y * 0.46, z * 0.6))
            for i in range(5):
                for j in range(20):
                    k = (j + 1) % 20
                    F.append((i * 20 + j, i * 20 + 20 + j, i * 20 + 20 + k, i * 20 + k))
            m.add(transform((V, F), c, (0, -10, yaw)), slot, sharp=180, recalc=False)
        cap(-s * 0.10, 0.10, 0.52, 0.010, "M_DuckPupil")
        cap(-s * 0.10 + 0.16, 0.30, 0.15, 0.018, "M_DuckEyeWhite")
    z = 8.33
    m.loft([[(1.7 + x, w * math.cos(b), z + 0.17 + dz + w * 0.9 * math.sin(b)) for b in [2 * math.pi * k / 8 for k in range(8)]] for x, w, dz in ((-0.32, 0.01, 0.0), (-0.12, 0.06, 0), (0.05, 0.075, 0.02), (0.14, 0.05, 0.07), (0.2, 0.045, 0.1), (0.25, 0.01, 0.1))], "M_GullWhite", sharp=180)
    m.export(OUT, 35000, ao=2.0)
    m = LM("egg_duck_shade")                                  # casts the shadow of the duck on the sea, lies inside the body: the duck casts none itself (head and wings drew hard, jagged edges on breast and back)
    m.add(ellipsoid((-0.5, 0, 1.2), (3.9, 2.8, 2.0), 20, 12), "M_DuckYellowNew", sharp=180)
    m.export(OUT, 600, ao=0)


def throne():
    """Thron der Geschwindigkeit: a 12 m racing seat (carbon shell, stitched red cloth, harness) on worn stone steps with gilded edges"""
    m = LM("egg_throne")
    rnd = random.Random(8)
    mossy = lambda c, n: (max(0, 0.30 * n.z + 0.5 * nz(c.x, c.y, c.z, 0.5) - 0.12), 0.0)      # noqa: E731
    seed = 0
    for k, (hw, z0, z1) in enumerate(((7.7, -2.4, 0.6), (6.7, 0.6, 1.2), (5.7, 1.2, 1.8))):
        for side in range(4):
            ca, sa = math.cos(math.radians(90 * side)), math.sin(math.radians(90 * side))
            t = -hw
            while t < hw - 0.1:
                w = min(rnd.uniform(1.5, 2.6), hw - t)
                w = hw - t if hw - t - w < 0.8 else w
                c = t + w / 2
                t += w
                seed += 1
                m.block(((hw - 0.65) * ca - c * sa, (hw - 0.65) * sa + c * ca, (z0 + z1) / 2), (1.3, w - 0.008, z1 - z0), (0, 0, 90 * side), "M_ThroneStone", 0.02, 0.003, seed, 0.05,
                        hide=("-x", "-z"), col=mossy)
        for side in range(4):
            o, q = hw - 0.03, hw - 0.15                                                  # bronze nosing over the edge of the step, mitred at the corners
            pr = [[(x_, y_ * x_, z_) for x_, z_ in ((o, z1 - 0.07), (o, z1 + 0.012), (q, z1 + 0.02), (q, z1 - 0.06))] for y_ in [-1 + k_ / 6 for k_ in range(13)]]
            m.loft([[tuple(Matrix.Rotation(math.radians(90 * side), 4, "Z") @ Vector(p_)) for p_ in ring_] for ring_ in pr], "M_ThroneGold", caps=(False, False), sharp=20,
                   col=lambda c, n: (0, max(0, nz(c.x, c.y, c.z, 1.2)) * 0.35))
    for hw, z0, z1 in ((7.67, -2.4, 0.57), (6.67, 0.4, 1.17), (5.67, 1.0, 1.77)):          # the core behind the blocks: no light through the joints
        m.add(box(-hw, hw, -hw, hw, z0, z1), "M_ThroneStone", sharp=20, col=mossy)
    for i in range(16):                                                                     # slabs on the top step
        m.block((-3.45 + 2.3 * (i // 4), -3.45 + 2.3 * (i % 4), 1.5), (2.28, 2.28, 0.6), (nz(i) * 0.4, nz(i, 3) * 0.4, 0), "M_ThroneStone", 0.03, 0.015, 700 + i, 0.2, hide=("-z",), col=mossy)
    base = 1.0                                                                   # the rounded shell sinks into the top step
    rec, xb = math.tan(math.radians(9)), -3.2
    lv = [(0.4, 3.4, 2.1), (1.5, 3.35, 2.0), (3.0, 3.1, 1.3), (5.0, 3.15, 1.35), (6.8, 3.4, 1.6), (7.8, 3.3, 1.2), (8.4, 2.3, 0.7), (9.0, 2.2, 1.25), (10.6, 2.15, 1.3), (11.6, 1.9, 1.0), (12.1, 1.3, 0.6)]
    from eggkit import loft
    m.add(loft([[(xb - z * rec + a, b, base + z) for a, b in u_ring(W, D, 0.55)] for z, W, D in lv]), "M_ThroneCarbon", subsurf=2, sharp=60)

    def pan(x, hb):
        W, zb, zc = 3.35, base, base + 1.3
        return [(x, y, z) for y, z in [(W, zc + hb), (W, zb), (-W, zb), (-W, zc + hb), (-W + 0.55, zc + hb), (-W + 1.0, zc), (W - 1.0, zc), (W - 0.55, zc + hb)]]
    m.add(loft([pan(x, hb) for x, hb in ((-3.0, 1.8), (-1.0, 1.7), (1.0, 1.3), (2.6, 0.9), (3.4, 0.5))]), "M_ThroneCarbon", subsurf=2, sharp=60)
    xin = lambda z: xb - z * rec + 0.55      # noqa: E731

    def cushion(th, hw, hh, loc, rot, ribs):
        """padded panel with stitched channels; local x = out of the seat, y = width, z = height"""
        nu, nv = 24, 6 * ribs
        V, F = [], []
        for j in range(nv + 1):
            for i in range(nu + 1):
                u, v = -1 + 2 * i / nu, -1 + 2 * j / nv
                rim = (1 - abs(u) ** 5) ** 0.5 * (1 - abs(v) ** 7) ** 0.5
                ch = abs(math.sin(math.pi * ribs * (v + 1) / 2)) ** 0.4
                V.append((th * rim * (0.72 + 0.28 * ch) + 0.012 * nz(u * 4, v * 6, th), u * hw * (0.97 + 0.03 * rim), (v + 1) * hh))
        for j in range(nv):
            for i in range(nu):
                a = j * (nu + 1) + i
                F.append((a, a + 1, a + nu + 2, a + nu + 1))
        m.add(transform((V, F), loc, rot), "M_ThroneCloth", sharp=70, recalc=False)
    # seat cushion lies flat: rotate the panel so that its thickness points up
    cushion(0.62, 2.25, 2.7, (3.0, 0, base + 1.28), (0, -90, 0), 6)
    for z0, z1, hw, rb in ((2.0, 4.6, 2.2, 5), (4.8, 7.4, 2.4, 5), (9.2, 11.2, 1.45, 3)):
        cushion(0.52, hw, (z1 - z0) / 2, (xin(z0) - 0.08, 0, base + z0), (0, -9, 0), rb)
    zs = base + 7.75
    flat = lambda w, th: (lambda i, t: [(w / 2, th / 2), (-w / 2, th / 2), (-w / 2, -th / 2), (w / 2, -th / 2)])      # noqa: E731
    bk = (0.4, 0.0, base + 2.0)
    for s in (1, -1):
        m.add(box(xin(7.75) - 0.1, xin(7.75) + 0.1, s * 0.75 - 0.34, s * 0.75 + 0.34, zs - 0.25, zs + 0.25), "M_GunIron", sharp=20)
        m.tube([(xin(7.75) + 0.1, s * 0.75, zs), (xin(7.0) + 0.6, s * 0.72, base + 7.0), (xin(5.0) + 0.68, s * 0.62, base + 5.0), (xin(3.0) + 0.62, s * 0.45, base + 3.0), (bk[0] - 0.3, s * 0.25, bk[2] + 0.4)],
               0, "M_ThroneBelt", n=4, shape=flat(0.55, 0.07), sharp=30)
        m.tube([(-0.8, s * 2.3, base + 1.95), (-0.2, s * 1.3, base + 2.02), (bk[0], s * 0.35, bk[2])], 0, "M_ThroneBelt", n=4, shape=flat(0.55, 0.07), sharp=30)
    m.tube([(2.6, 0, base + 1.98), (1.4, 0, base + 1.99), (bk[0] + 0.3, 0, bk[2] - 0.02)], 0, "M_ThroneBelt", n=4, shape=flat(0.5, 0.07), sharp=30)
    m.lathe([(0, 0.44), (0.16, 0.44), (0.22, 0.36), (0.24, 0.0)], "M_ThroneGold", 20, center=bk, sharp=40)
    m.text("SPEEDSEAT", 0.44, 0.22, "M_ThroneGold", (xin(10.2) + 0.40, 0, base + 10.2), (81, 0, 90), bold=0.012)
    m.text("SPEEDSEAT", 0.70, 0.36, "M_ThroneGold", (xb - 6.0 * rec - 0.60, 0, base + 6.0), (99, 0, -90), bold=0.014)
    m.export(OUT, 42000, ao=2.2, ao_min={"M_ThroneStone": 0.8})


GUYS = [((0, y0, 15 - math.sqrt(225 - y0 * y0)), (x * 1.3, y1 * 1.1, -22)) for y0, y1 in ((-9, -14), (9, 14), (-4, -6), (4, 6)) for x in (-7, 7)] + \
       [((0, s * 16.9, 24.5), (x, s * 25.9, -22)) for s in (1, -1) for x in (-12, 12)]          # wires of the ring; places.py sets an anchor where each one meets the ground (landmark_guys.json)


def race_ring():
    """gate of the canyon race, 30 m: an inflated tube in red and white fields, seams, a band with arrows, ropes at its foot"""
    m = LM("egg_ring")
    seg, sub = 24, 5
    for k in range(seg):
        rings = []
        for i in range(sub + 1):
            t = i / sub
            a = 2 * math.pi * (k + t) / seg
            r = 1.02 + 0.13 * math.sin(math.pi * t) ** 0.6                                # each field bulges between its seams
            c, rad = Vector((0, 15 * math.cos(a), 15 + 15 * math.sin(a))), Vector((0, math.cos(a), math.sin(a)))
            rings.append([c + Vector((1, 0, 0)) * r * math.cos(b) + rad * r * math.sin(b) for b in [2 * math.pi * j / 14 for j in range(14)]])
        m.loft(rings, "M_RingRed" if k % 2 else "M_RingWhite", caps=(False, False), sharp=180)
        a = 2 * math.pi * k / seg
        c, rad = Vector((0, 15 * math.cos(a), 15 + 15 * math.sin(a))), Vector((0, math.cos(a), math.sin(a)))
        m.tube([c + Vector((1, 0, 0)) * 1.06 * math.cos(b) + rad * 1.06 * math.sin(b) for b in [2 * math.pi * j / 14 for j in range(15)]], 0.05, "M_RingStrap", n=5, caps=(False, False), sharp=180)
    json.dump(GUYS, open(os.path.join(HERE, "landmark_guys.json"), "w"))
    for a_, b_ in GUYS:
        m.tube([a_, b_], 0.020, "M_RingRope", n=5)
    for s in (1, -1):                                                                # two lattice masts carry it, held by guys
        y, w = s * 16.9, 0.55
        legs = [(math.cos(a), math.sin(a)) for a in (0.0, 2.094, 4.189)]
        for c, d in legs:
            m.tube([(w * c, y + w * d, -26), (w * c, y + w * d, 25)], 0.10, "M_RingMast", n=6)
        for k in range(34):
            z, (c0, d0), (c1, d1) = -26 + 1.5 * k, legs[k % 3], legs[(k + 1) % 3]
            m.tube([(w * c0, y + w * d0, z), (w * c1, y + w * d1, z + 1.5)], 0.045, "M_RingMast", n=4)
            m.tube([(w * c1, y + w * d1, z), (w * legs[(k + 2) % 3][0], y + w * legs[(k + 2) % 3][1], z + 1.5)], 0.045, "M_RingMast", n=4)
        for z in (8.0, 15.0, 22.0):                                                  # clamps between mast and tube
            r_ = math.sqrt(225 - (z - 15) ** 2)
            m.tube([(0, y, z), (0, s * (r_ + 0.4), z)], 0.14, "M_RingMast", n=6)
        m.add(ellipsoid((0, y, 25.4), (0.45, 0.45, 0.45), 12, 8), "M_RingRed", sharp=180)
    m.export(OUT, 12000, ao=0)
    m = LM("egg_ring_anchor")                                 # a block of concrete with an eye, a turnbuckle on it
    m.block((0, 0, 0.05), (1.0, 1.0, 0.9), (0, 0, 8), "M_RuinStone", 0.05, 0.02, 3, 0.2)
    m.tube([(0.16 * math.cos(a), 0, 0.55 + 0.16 * math.sin(a)) for a in [2 * math.pi * j / 12 for j in range(13)]], 0.035, "M_RingRope", n=6, caps=(False, False))
    m.export(OUT, 2000, ao=0)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    fns = {k: v for k, v in globals().items() if callable(v) and getattr(v, "__module__", None) == __name__ and v.__doc__ and hasattr(v, "__code__") and v.__code__.co_argcount == 0 and k != "main"}
    for k, fn in fns.items():
        if not argv or k in argv:
            fn()
    p = os.path.join(OUT, "stats.json")
    old = json.load(open(p)) if os.path.exists(p) else {}
    old.update(STATS)
    json.dump(old, open(p, "w"), indent=1)
    print("LANDMARKS_DONE")


if __name__ == "__main__":
    main()
