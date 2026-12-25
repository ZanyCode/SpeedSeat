"""Easter-egg models (Blender, procedural, no external assets): Electra, Catalina, pirate galleon + camp, Santa Maria
wreck, racing-seat throne, Big Shelly, rubber duck, kraken, UFO, sea arch, Taino ruin, bottle, F1 car, hammock,
shark fin, observatory, rings, rainbow and the text eggs. Same conventions as build_buildings.py
(+X front, +Y left, +Z up, metres, origin on the ground / at the waterline).

Run:  blender -b -P Tools/build_eggs.py [-- name ...]
Writes Tools/out/eggs/*.fbx and Tools/out/eggs/egg_colors.json (colours of slots that are not yet in places.py EGG_COLORS)
and Tools/out/eggs/stats.json (triangles + slots per mesh). Previews: Tools/preview_eggs.py.

Sizes are chosen so that the scale factors in places.py (galleon 2.2, letters 1.6, duck 3.0, kraken 1.4/1.5, rings 1.4)
keep working; the world size is noted next to each model.
"""
import json
import math
import os
import random
import sys

import bpy
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from eggkit import (STATS, Model, box, circle, ellipsoid, extrude_outline, lathe, loft, mirror_y, superellipse,  # noqa: E402
                    transform, tube, wing)

OUT = os.path.join(HERE, "out", "eggs")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

HERO, SIDE = 60000, 15000

# slots used here that places.py does not know yet (colour, roughness) -> merge into EGG_COLORS
NEW_COLORS = {
    "M_Coral": ((0.95, 0.42, 0.32), 0.8),
}
NEW_EMISSIVE = {}


def cr(keys, x, col):
    """Catmull-Rom interpolation in a table of rows sorted by row[0]; returns column col at x."""
    ks = sorted(keys, key=lambda r: r[0])
    if x <= ks[0][0]:
        return ks[0][col]
    if x >= ks[-1][0]:
        return ks[-1][col]
    for i in range(len(ks) - 1):
        if ks[i][0] <= x <= ks[i + 1][0]:
            break
    p0, p1, p2, p3 = ks[max(i - 1, 0)], ks[i], ks[i + 1], ks[min(i + 2, len(ks) - 1)]
    t = (x - p1[0]) / (p2[0] - p1[0])
    a, b, c, d = p0[col], p1[col], p2[col], p3[col]
    return 0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t ** 3)


def frange(a, b, step):
    n = max(1, int(round((b - a) / step)))
    return [a + (b - a) * i / n for i in range(n + 1)]


def vfoil(sections, y=0.0, n=14):
    """Vertical fin / pylon: sections (le_x, z, chord, thickness) lofted upwards, symmetric profile in the XY plane."""
    from eggkit import airfoil
    rings = []
    for le, z, ch, th in sections:
        rings.append([(le + ax, y + az, z) for ax, az in airfoil(ch, th, n, 0.0)])
    return loft(rings)


def blade(hub, direction, length, chord, thick=0.05, bend=None, n=6):
    """Propeller blade: flat tapered tube from hub along direction; bend(t) -> extra offset vector."""
    d = Vector(direction).normalized()
    pts = []
    for i in range(n + 1):
        t = i / n
        p = Vector(hub) + d * (length * t)
        if bend:
            p += Vector(bend(t))
        pts.append(tuple(p))
    return tube(pts, None, 6, shape=lambda i, t: [(chord * (1 - 0.5 * t) * math.cos(a) / 2, thick * math.sin(a)) for a in
                                                  [2 * math.pi * k / 6 for k in range(6)]])


# =========================================================== Electra =====
def electra():
    """Lockheed 10E Electra (Earhart), 1:1: 11.8 m long, 16.8 m span. Gear up, belly on the sand, left prop bent."""
    m = Model("egg_electra")
    # x, half width, half height, belly z
    st = [(5.9, 0.03, 0.03, 0.95), (5.75, 0.3, 0.33, 0.66), (5.4, 0.52, 0.58, 0.42), (4.8, 0.67, 0.78, 0.28), (4.0, 0.75, 0.88, 0.2),
          (2.8, 0.78, 0.93, 0.18), (0.5, 0.78, 0.93, 0.2), (-1.5, 0.72, 0.86, 0.3), (-3.2, 0.56, 0.67, 0.55), (-4.8, 0.35, 0.44, 0.88),
          (-5.8, 0.15, 0.19, 1.15), (-6.05, 0.03, 0.04, 1.28)]
    rings = []
    for x in frange(-6.05, 5.9, 0.2):
        w, h, zb = cr(st, x, 1), cr(st, x, 2), cr(st, x, 3)
        rings.append([(x, a, zb + h + b) for a, b in superellipse(w, h, 28, 2.4)])

    def fus_slot(c, n):
        zc = cr(st, c.x, 3) + cr(st, c.x, 2)
        if 3.75 < c.x < 4.75 and n.z > 0.35 and n.x > 0.08:
            return "M_TowerGlass"                     # windshield
        if -2.6 < c.x < 2.4 and abs(n.y) > 0.8 and zc + 0.12 < c.z < zc + 0.5 and ((c.x + 2.6) % 0.85) < 0.5:
            return "M_TowerGlass"                     # cabin windows
        if 3.2 < c.x < 3.8 and abs(n.y) > 0.75 and zc + 0.15 < c.z < zc + 0.55:
            return "M_TowerGlass"                     # cockpit side windows
        if -0.2 < c.x < 0.6 and n.y > 0.9 and c.z < zc + 0.35:
            return "M_Black"                          # cabin door outline (left side)
        return "M_Aluminium"
    m.add(loft(rings), "M_Aluminium", smooth=True, slot_fn=fus_slot)
    dih = math.tan(math.radians(5))
    secs = [(1.75, 0.55, 0.62, 3.1, 0.17, 1.0), (1.6, 2.6, 0.62 + 2.0 * dih, 2.75, 0.155, 0.6), (1.25, 5.2, 0.62 + 4.6 * dih, 2.05, 0.13, 0),
            (0.95, 8.1, 0.62 + 7.5 * dih, 1.35, 0.1, -1), (0.75, 8.38, 0.62 + 7.8 * dih, 0.8, 0.07, -1)]
    w = wing(secs, 18)
    m.add(w, "M_Aluminium", smooth=True)
    m.add(mirror_y(w), "M_Aluminium", smooth=True)
    # nacelles + cowlings + spinners + props
    for s in (1, -1):
        zc = 0.62 + 2.0 * dih + 0.12
        prof = [(3.5, 0.0), (3.47, 0.3), (3.4, 0.52), (3.2, 0.6), (2.6, 0.6), (1.6, 0.53), (0.4, 0.42), (-0.8, 0.22), (-1.4, 0.0)]
        m.add(lathe(prof, 20, (0, s * 2.6, zc), "X"), "M_Aluminium", smooth=True,
              slot_fn=lambda c, n: "M_Black" if c.x > 3.42 else "M_Aluminium")
        m.add(lathe([(3.95, 0.0), (3.85, 0.1), (3.65, 0.17), (3.5, 0.18), (3.49, 0.0)], 12, (0, s * 2.6, zc), "X"), "M_Aluminium", smooth=True)
        hub = (3.62, s * 2.6, zc)
        for k in range(2):
            a = math.radians(70 + 180 * k + (35 if s > 0 else 0))
            d = (0, math.cos(a), math.sin(a))
            bend = None
            if s > 0:   # left engine hit the sand first: blades curled backwards
                bend = (lambda t, a=a: (-1.1 * t ** 2.2, 0.15 * t * math.sin(a), 0))
            m.add(blade(hub, d, 1.35, 0.26, 0.035, bend), "M_Black", smooth=True)
    # tail: stabiliser + twin oval fins
    st_secs = [(-4.85, 0.0, 1.55, 1.35, 0.1, 0), (-5.0, 2.0, 1.55, 1.15, 0.09, 0), (-5.15, 3.2, 1.55, 0.95, 0.08, 0), (-5.25, 3.35, 1.55, 0.6, 0.06, 0)]
    hs = wing(st_secs, 12, 0.0)
    m.add(hs, "M_Aluminium", smooth=True)
    m.add(mirror_y(hs), "M_Aluminium", smooth=True)
    for s in (1, -1):
        oval = [(-5.75 + 0.62 * math.cos(2 * math.pi * k / 24), 1.62 + 0.82 * math.sin(2 * math.pi * k / 24)) for k in range(24)]
        m.add(extrude_outline(oval, "XZ", 0.1, s * 3.2), "M_Aluminium", smooth=False)
    # registration on the right wing (top, readable from above)
    m.text("NR16020", 0.78, 0.02, "M_Black", loc=(0.55, -5.0, 0.62 + 4.4 * dih + 0.2), rot=(0, -5, -90), valign="CENTER")
    # tail wheel stub + antenna mast
    m.add(tube([(-5.3, 0, 0.95), (-5.4, 0, 0.7)], 0.06, 6), "M_Black")
    m.add(tube([(3.0, 0, 1.95), (2.7, 0, 2.35)], (0.05, 0.02), 6), "M_Aluminium")
    m.export(OUT, HERO)


# =========================================================== Catalina =====
def catalina():
    """PBY-5A Catalina, 1:1: 19.5 m hull, 31.7 m parasol wing, blisters, wingtip floats down. On the lagoon floor:
    keel sunk ~0.6 m into the sand, corals grown around it, a few fish. Placement z = floor - 0.6 (places.py)."""
    m = Model("egg_catalina")

    def growth(c):
        # 80 years on the lagoon floor: rust streaks and algae in patches (graphics R22 N2: plain grey like a toy)
        v = math.sin(c.x * 1.9 + c.y * 1.3) + math.cos(c.z * 3.7 - c.x * 0.9 + c.y * 0.6)
        if v > 1.25:
            return "M_Rust"
        if v < -1.3:
            return "M_Algae"
        return None
    st = [(9.75, 0.06, 2.0, 1.45), (9.4, 0.55, 2.4, 0.8), (8.6, 0.9, 2.62, 0.38), (7.0, 1.05, 2.75, 0.12), (5.0, 1.1, 3.0, 0.02), (3.0, 1.1, 3.08, 0.0),
          (0.0, 1.1, 3.0, 0.0), (-0.55, 1.07, 2.97, 0.0), (-0.75, 1.05, 2.96, 0.38), (-3.0, 0.96, 2.88, 0.62), (-5.0, 0.76, 2.8, 1.12),
          (-7.0, 0.52, 2.76, 1.68), (-8.6, 0.34, 2.8, 2.1), (-9.85, 0.12, 2.86, 2.45)]
    rings = []
    for x in frange(-9.85, 9.75, 0.25):
        w, zt, zb = cr(st, x, 1), cr(st, x, 2), cr(st, x, 3)
        if -0.75 < x < -0.55:
            zb = 0.0 if x > -0.65 else 0.38
        h = (zt - zb) / 2
        ring = []
        for a, b in superellipse(w, h, 26, 2.6):
            z = zb + h + b
            if b < 0:
                z = max(z, zb + 0.38 * abs(a))
            ring.append((x, a, z))
        rings.append(ring)

    def hull_slot(c, n):
        if c.x > 8.9 and n.z > 0.1:
            return "M_TowerGlass"                    # bow turret
        if 5.4 < c.x < 6.6 and n.z > 0.45 and n.x > 0.08:
            return "M_TowerGlass"                    # windscreen
        if 4.2 < c.x < 6.0 and abs(n.y) > 0.75 and c.z > 2.35:
            return "M_TowerGlass"
        return growth(c) or ("M_HullWhite" if c.z < 1.05 else "M_CatalinaBlue")
    m.add(loft(rings), "M_CatalinaBlue", smooth=True, slot_fn=hull_slot)
    for s in (1, -1):    # waist blisters
        m.add(ellipsoid((-3.6, s * 0.82, 2.25), (1.05, 0.5, 0.72), 16, 10), "M_TowerGlass", smooth=True)
    # pylon + wing
    m.add(vfoil([(3.0, 2.7, 6.2, 0.13), (2.5, 3.6, 5.0, 0.14), (2.3, 4.35, 4.4, 0.16)]), "M_CatalinaBlue", smooth=True)
    wsec = [(2.6, 0.0, 4.5, 4.4, 0.18, 0), (2.6, 9.0, 4.5, 4.4, 0.17, 0), (2.25, 14.0, 4.5, 2.7, 0.13, -1), (1.95, 15.6, 4.5, 2.0, 0.11, -1.5),
            (1.6, 15.85, 4.5, 1.2, 0.07, -1.5)]
    w = wing(wsec, 20, 0.03)
    under = lambda c, n: "M_HullWhite" if n.z < -0.4 else "M_CatalinaBlue"     # wing faces are too big for patches
    m.add(w, "M_CatalinaBlue", smooth=True, slot_fn=under)
    m.add(mirror_y(w), "M_CatalinaBlue", smooth=True, slot_fn=under)
    for s in (1, -1):
        for x0 in (0.2, 1.4):     # wing struts
            m.add(tube([(x0, s * 0.95, 2.6), (x0 + 0.3, s * 5.4, 4.35)], 0.09, 6), "M_CatalinaBlue")
        zc = 4.72
        m.add(lathe([(5.25, 0), (5.15, 0.42), (4.95, 0.72), (4.4, 0.8), (3.0, 0.78), (1.0, 0.62), (-1.2, 0.36), (-1.9, 0.0)], 20, (0, s * 3.75, zc), "X"),
              "M_CatalinaBlue", smooth=True, slot_fn=lambda c, n: "M_TowerGlass" if c.x > 5.05 else ("M_HullWhite" if n.z < -0.5 else "M_CatalinaBlue"))
        hub = (5.4, s * 3.75, zc)
        m.add(lathe([(5.75, 0), (5.6, 0.14), (5.35, 0.2), (5.3, 0)], 12, (0, s * 3.75, zc), "X"), "M_CatalinaBlue", smooth=True)
        for k in range(3):
            a = math.radians(20 * s + 120 * k)
            m.add(blade(hub, (0, math.cos(a), math.sin(a)), 1.6, 0.3, 0.04), "M_TowerGlass", smooth=True)
        # wingtip float + struts
        m.add(lathe([(2.1, 0), (1.8, 0.3), (1.1, 0.48), (0.0, 0.5), (-1.2, 0.38), (-2.0, 0.0)], 14, (0.6, s * 13.6, 2.45), "X", 1.0, 0.8),
              "M_CatalinaBlue", smooth=True, slot_fn=under)
        for x0 in (0.0, 1.2):
            m.add(tube([(x0, s * 13.6, 2.7), (x0 + 0.4, s * 13.0, 4.4)], 0.07, 6), "M_CatalinaBlue")
    # tail
    m.add(vfoil([(-7.0, 2.6, 3.2, 0.12), (-7.9, 4.2, 2.5, 0.12), (-8.5, 5.4, 1.9, 0.11), (-8.95, 6.05, 1.2, 0.1), (-9.2, 6.25, 0.6, 0.08)]),
          "M_CatalinaBlue", smooth=True)
    hs = wing([(-8.0, 0.0, 4.05, 2.1, 0.1, 0), (-8.25, 3.0, 4.05, 1.7, 0.09, 0), (-8.55, 4.2, 4.05, 1.1, 0.08, 0), (-8.7, 4.4, 4.05, 0.6, 0.06, 0)], 12, 0)
    m.add(hs, "M_CatalinaBlue", smooth=True)
    m.add(mirror_y(hs), "M_CatalinaBlue", smooth=True)
    # reef: corals around the wreck (pink/orange + bleached white), some growing on the wing, fish over the cockpit
    rnd = random.Random(7)
    for k in range(26):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(4.0, 17.0)
        x, y = math.cos(a) * r * 1.1, math.sin(a) * r
        if abs(y) < 1.6 and abs(x) < 10:
            continue
        kind = rnd.random()
        slot = "M_Coral" if rnd.random() < 0.65 else "M_CoralB"
        if kind < 0.4:      # brain coral
            rr = rnd.uniform(0.6, 1.4)
            m.add(ellipsoid((x, y, 0.45), (rr, rr * 0.9, rr * 0.7), 12, 7, 0.18, k, flat_bottom=0.3), slot, smooth=True)
        elif kind < 0.8:    # branching coral
            for b in range(rnd.randint(4, 7)):
                ba = rnd.uniform(0, 2 * math.pi)
                h = rnd.uniform(0.9, 2.0)
                pts = [(x, y, 0.4), (x + math.cos(ba) * 0.3, y + math.sin(ba) * 0.3, 0.4 + h * 0.5), (x + math.cos(ba) * 0.6, y + math.sin(ba) * 0.6, 0.4 + h)]
                m.add(tube(pts, (0.16, 0.07), 6), slot, smooth=True)
        else:               # tube sponges
            for b in range(rnd.randint(2, 4)):
                ox, oy, h = x + rnd.uniform(-0.6, 0.6), y + rnd.uniform(-0.6, 0.6), rnd.uniform(0.8, 1.8)
                m.add(lathe([(0.3, 0.0), (0.3, 0.3), (0.3 + h, 0.38), (0.3 + h, 0.28), (0.5, 0.0)], 10, (ox, oy, 0)), slot, smooth=True)
    for x, y in ((1.5, 6.0), (2.0, -9.5), (0.5, -12.6), (2.2, 11.0)):
        m.add(ellipsoid((x, y, 4.75), (0.5, 0.5, 0.35), 10, 6, 0.2, x), "M_Coral", smooth=True)
    for k in range(14):        # fish school
        fx, fy, fz = 7.0 + rnd.uniform(-2.5, 2.5), rnd.uniform(-3, 3), rnd.uniform(3.2, 4.0)
        v, f = ellipsoid((fx, fy, fz), (0.3, 0.07, 0.14), 8, 5)
        m.add((v, f), "M_Coral", smooth=True)
        m.add(extrude_outline([(fx - 0.28, fz), (fx - 0.5, fz + 0.14), (fx - 0.5, fz - 0.14)], "XZ", 0.03, fy), "M_Coral")
    m.export(OUT, HERO)


# =========================================================== ships =====
def ship_section(b, d, r, drop, tumble=0.84, open_top=False):
    """Hull section (y, z): outer left from the rail down to the keel and up the right side; then (unless open_top)
    the inside of the bulwarks and the deck. b = half beam at the waterline, d = keel depth, r = rail height."""
    side = [(-b * tumble, r), (-b * 0.93, r * 0.6 + 0.4), (-b, 1.0), (-b * 0.97, 0.0), (-b * 0.85, -0.4 * d), (-b * 0.55, -0.8 * d),
            (-b * 0.15, -0.98 * d)]
    ring = side + [(0.0, -d)] + [(-y, z) for y, z in reversed(side)]
    if open_top:
        return ring
    t = min(0.35, b * tumble * 0.4)
    ring += [(b * tumble - t, r), (b * tumble - t, r - drop), (0.0, r - drop), (-b * tumble + t, r - drop), (-b * tumble + t, r)]
    return ring


def hull_y(b, d, r, z, tumble=0.84):
    side = [(-b * tumble, r), (-b * 0.93, r * 0.6 + 0.4), (-b, 1.0), (-b * 0.97, 0.0), (-b * 0.85, -0.4 * d)]
    for (y0, z0), (y1, z1) in zip(side, side[1:]):
        if z1 <= z <= z0:
            return -(y0 + (y1 - y0) * (z0 - z) / (z0 - z1 + 1e-9))
    return b


def sail(m, x, y0, y1, ztop, zbot, belly, slot, wider=1.12, nu=10, nv=8, tatter=None, slot_fn=None):
    """Square sail between two yards, billowing forward (+X); tatter(rnd) removes faces for a torn sail."""
    verts, faces = [], []
    for j in range(nv + 1):
        v = j / nv
        z = ztop + (zbot - ztop) * v
        f = 1 + (wider - 1) * v
        for i in range(nu + 1):
            u = i / nu
            y = (y0 + (y1 - y0) * u) * f
            dz = 0.0
            if tatter:
                dz = tatter(u, v)
            xx = x + belly * math.sin(math.pi * u) * math.sin(math.pi * (0.15 + 0.85 * v))
            verts.append((xx, y, z + dz))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    return m.add((verts, faces), slot, smooth=True, solidify=0.14, recalc=False, slot_fn=slot_fn)


def tri_sail(m, A, B, C, belly, slot, n=8, axis=1):
    verts, faces = [], []
    A, B, C = Vector(A), Vector(B), Vector(C)
    for j in range(n + 1):
        v = j / n
        for i in range(n + 1):
            u = i / n
            p = (A + (C - A) * u) * (1 - v) + B * v
            off = [0, 0, 0]
            off[axis] = belly * math.sin(math.pi * u) * math.sin(math.pi * v) * 2
            verts.append(tuple(p + Vector(off)))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    return m.add((verts, faces), slot, smooth=True, solidify=0.12, recalc=False)


def skull_and_bones(m, x, y, z, size, facing, slot="M_LetterWhite", eye="M_Sail"):
    """Jolly Roger motif in the XZ plane at offset y (facing = +1 / -1 for the side it faces)."""
    s = size
    skull = [(x + s * 0.42 * math.cos(t), z + s * 0.12 + s * 0.4 * math.sin(t)) for t in [2 * math.pi * k / 20 for k in range(20)]]
    m.add(extrude_outline(skull, "XZ", 0.05, y), slot)
    m.add(extrude_outline([(x - s * 0.22, z - s * 0.12), (x + s * 0.22, z - s * 0.12), (x + s * 0.18, z - s * 0.36), (x - s * 0.18, z - s * 0.36)], "XZ", 0.05, y), slot)
    for ex in (-0.16, 0.16):
        m.add(extrude_outline([(x + s * (ex + 0.1 * math.cos(t)), z + s * (0.12 + 0.11 * math.sin(t))) for t in
                               [2 * math.pi * k / 10 for k in range(10)]], "XZ", 0.04, y + facing * 0.03), eye)
    for sgn in (1, -1):
        ang = math.radians(35 * sgn)
        c, sn = math.cos(ang), math.sin(ang)
        L, W = s * 0.85, s * 0.07
        bone = [(-L, -W), (L, -W), (L, W), (-L, W)]
        bone = [(x + bx * c - bz * sn, z - s * 0.62 + bx * sn + bz * c) for bx, bz in bone]
        m.add(extrude_outline(bone, "XZ", 0.05, y), slot)
        for e in (-1, 1):
            for o in (-1, 1):
                cx_, cz_ = x + e * L * c - o * W * 1.6 * sn, z - s * 0.62 + e * L * sn + o * W * 1.6 * c
                m.add(extrude_outline([(cx_ + s * 0.07 * math.cos(t), cz_ + s * 0.07 * math.sin(t)) for t in
                                       [2 * math.pi * k / 8 for k in range(8)]], "XZ", 0.05, y), slot)


def galleon():
    """Pirate galleon, 38 m hull, mainmast 34 m (x2.2 in places.py -> ~84 m long in the world). Black sails, Jolly Roger,
    gold wale and stern gallery, two rows of gun ports with cannons. Waterline at z = 0."""
    m = Model("egg_galleon")
    beam = [(-19.0, 3.7), (-16.0, 4.7), (-8.0, 5.0), (6.0, 5.0), (12.0, 4.4), (15.5, 3.2), (18.0, 1.5), (19.3, 0.2)]
    rail = [(-19.0, 11.5), (-13.5, 11.5), (-12.5, 9.0), (-7.5, 9.0), (-6.5, 6.4), (9.0, 6.4), (10.0, 8.4), (19.3, 8.8)]
    keel = [(-19.0, 3.0), (14.0, 3.0), (17.5, 2.0), (19.3, 0.4)]
    B_ = lambda x: cr(beam, x, 1)
    R_ = lambda x: cr(rail, x, 1) if False else _pl(rail, x)
    D_ = lambda x: _pl(keel, x)
    rings = []
    for x in frange(-19.0, 19.3, 0.4):
        rings.append([(x, y, z) for y, z in ship_section(B_(x), D_(x), R_(x), 1.1)])

    def hslot(c, n):
        r = R_(c.x)
        if c.z > r - 0.12 and n.z > 0.6:
            return "M_ShipGold"                     # gold rail cap
        return "M_ShipHull"
    m.add(loft(rings), "M_ShipHull", smooth=True, slot_fn=hslot)          # smooth: the faceted hull read as a box (main critic R19)
    # wale and upper stripe as thin mouldings along the hull: painted by face they turned whole tall faces at the
    # rail steps into big yellow rectangles (main critic R19)
    for s_ in (1, -1):
        for zz, x0, x1 in ((3.0, -18.6, 18.0), (5.9, -6.0, 9.0)):
            pts = [(x, s_ * (hull_y(B_(x), D_(x), R_(x), zz) + 0.06), zz) for x in frange(x0, x1, 0.8)]
            m.add(tube(pts, 0.14, 6), "M_ShipGold")
    # stern gallery
    for z0 in (6.2, 8.8):
        m.add(box(-19.35, -18.95, -3.2, 3.2, z0, z0 + 1.8), "M_ShipGold")
        for k in range(5):
            y = -2.6 + k * 1.3
            m.add(box(-19.5, -19.3, y - 0.4, y + 0.4, z0 + 0.3, z0 + 1.5), "M_Sail")
    m.add(box(-19.4, -18.9, -3.0, 3.0, 4.8, 5.6), "M_ShipGold")
    for y in (-2.8, 0.0, 2.8):     # stern lanterns
        m.add(lathe([(0, 0), (0.1, 0.35), (0.9, 0.45), (1.3, 0.2), (1.6, 0.0)], 10, (-19.1, y, 11.5)), "M_ShipGold", smooth=True)
    m.add(box(-19.7, -19.0, -0.25, 0.25, -2.8, 5.0), "M_ShipHull")     # rudder
    # gun ports + cannons (two decks)
    for zp in (2.0, 4.4):
        for x in frange(-11.0, 11.0, 2.75):
            if zp > 4 and x < -6.5:
                continue
            b, d, r = B_(x), D_(x), R_(x)
            yy = hull_y(b, d, r, zp)
            for s in (1, -1):
                m.add(box(x - 0.45, x + 0.45, s * yy - 0.25, s * yy + 0.25, zp - 0.4, zp + 0.4), "M_Sail")
                m.add(tube([(x, s * (yy - 0.1), zp), (x, s * (yy + 0.9), zp)], (0.2, 0.17), 8), "M_Sail")
    # masts, tops, yards, sails
    masts = [(10.5, 31.0, 0.55), (0.5, 34.0, 0.65), (-10.5, 26.0, 0.45)]
    for i, (x, h, rr) in enumerate(masts):
        m.add(tube([(x, 0, 0), (x, 0, h)], (rr, rr * 0.45), 10), "M_ShipHull")
        m.add(lathe([(h * 0.56, 1.6), (h * 0.56 + 0.4, 1.6), (h * 0.56 + 0.4, 0.0)], 12, (x, 0, 0)), "M_ShipHull")
        m.add(lathe([(h * 0.83, 1.0), (h * 0.83 + 0.3, 1.0), (h * 0.83 + 0.3, 0.0)], 10, (x, 0, 0)), "M_ShipHull")
        if i < 2:
            levels = [(h * 0.36, h * 0.54, 8.0 if i else 7.0), (h * 0.6, h * 0.8, 6.0 if i else 5.2), (h * 0.85, h * 0.97, 3.8 if i else 3.2)]
            for zb, zt, half in levels:
                m.add(tube([(x + 0.4, -half * 1.12, zt + 0.1), (x + 0.4, half * 1.12, zt + 0.1)], 0.18, 6), "M_ShipHull")
                sail(m, x + 0.6, -half, half, zt, zb, 1.6, "M_Sail", 1.18)
        else:      # lateen mizzen
            m.add(tube([(x - 7.0, 0, 9.0), (x + 4.5, 0, 22.0)], 0.16, 6), "M_ShipHull")
            tri_sail(m, (x - 6.6, 0.2, 9.4), (x + 4.2, 0.2, 21.6), (x + 1.2, 0.2, 8.4), 0.6, "M_Sail")
    # standing rigging: shrouds from the tops down to the rails, so the masts do not stand alone (main critic R19)
    for i, (x, h, rr) in enumerate(masts):
        zt = h * 0.56
        for s_ in (1, -1):
            for k in range(4):
                xs = x - 1.2 + k * 0.8
                yr = hull_y(B_(xs), D_(xs), R_(xs), R_(xs) - 0.2) * s_
                m.add(tube([(xs, yr, R_(xs) - 0.2), (x, s_ * 1.4, zt)], 0.06, 4), "M_Sail")
        m.add(tube([(x, 0, h * 0.97), (x + (6.0 if i < 2 else -6.0), 0, R_(x + (6.0 if i < 2 else -6.0)) + 0.2)], 0.07, 4), "M_Sail")   # stay
    # bowsprit + jib
    m.add(tube([(16.5, 0, 6.6), (30.0, 0, 11.6)], (0.4, 0.16), 8), "M_ShipHull")
    tri_sail(m, (29.0, 0.0, 11.1), (10.8, 0.0, 26.0), (18.5, 0.0, 8.6), 0.7, "M_Sail")
    # shrouds
    for x, h, _ in masts:
        for s in (1, -1):
            for k in range(4):
                xr = x - 1.2 + k * 0.8
                m.add(tube([(xr, s * (B_(xr) * 0.84 - 0.1), R_(xr)), (x, s * 0.4, h * 0.56)], 0.06, 4, cap=False), "M_ShipHull")
    m.add(tube([(10.5, 0, 31.0), (29.5, 0, 11.4)], 0.06, 4), "M_ShipHull")
    m.add(tube([(0.5, 0, 34.0), (10.5, 0, 29.0)], 0.06, 4), "M_ShipHull")
    m.add(tube([(-10.5, 0, 26.0), (0.5, 0, 31.0)], 0.06, 4), "M_ShipHull")
    # Jolly Roger on the main masthead (flies aft) + pennant on the fore mast
    m.add(tube([(0.5, 0, 33.5), (0.5, 0, 37.5)], 0.12, 6), "M_ShipHull")
    fx, fz = 0.3, 33.6
    m.add(box(fx - 6.6, fx, -0.07, 0.07, fz, fz + 4.2), "M_Sail")
    for s in (1, -1):
        skull_and_bones(m, fx - 3.3, s * 0.08, fz + 2.3, 1.9, s)
    m.add(extrude_outline([(10.4, 31.0), (6.0, 30.4), (10.4, 29.8)], "XZ", 0.06, 0.0), "M_Sail")
    # figurehead
    m.add(ellipsoid((18.6, 0, 6.6), (1.0, 0.45, 0.8), 10, 6), "M_ShipGold", smooth=True)
    m.export(OUT, HERO)


def _pl(table, x):
    """Piecewise linear lookup."""
    if x <= table[0][0]:
        return table[0][1]
    for (x0, v0), (x1, v1) in zip(table, table[1:]):
        if x0 <= x <= x1:
            return v0 + (v1 - v0) * (x - x0) / (x1 - x0)
    return table[-1][1]


def pirate_camp():
    """Pirates' camp for Skull Cay (new mesh egg_pirate_camp, ~26 m across): two canvas tents, campfire with glowing
    embers, open treasure chest with a heap of gold, rum barrels and a 12 m 'X' of driftwood readable from the air."""
    m = Model("egg_pirate_camp")
    for (cx, cy, rot) in ((-6.0, 4.0, 20), (-7.5, -4.5, -15)):
        L, W, H = 4.0, 2.2, 2.2
        verts = [(-L / 2, -W, 0), (L / 2, -W, 0), (L / 2, 0, H), (-L / 2, 0, H), (-L / 2, W, 0), (L / 2, W, 0)]
        faces = [(0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)]
        v, f = transform((verts, faces), (cx, cy, 0), (0, 0, rot))
        m.add((v, f), "M_Paper")
        m.add(transform(tube([(-L / 2 - 0.3, 0, 0), (-L / 2 - 0.3, 0, H + 0.4)], 0.06, 6), (cx, cy, 0), (0, 0, rot)), "M_ShipHull")
    # campfire
    for k in range(9):
        a = 2 * math.pi * k / 9
        m.add(ellipsoid((math.cos(a) * 1.1, math.sin(a) * 1.1, 0.1), (0.28, 0.24, 0.2), 8, 5, 0.2, k), "M_ShipHull", smooth=True)
    for k in range(4):
        a = math.pi * k / 4
        m.add(tube([(math.cos(a) * 0.8, math.sin(a) * 0.8, 0.1), (-math.cos(a) * 0.8, -math.sin(a) * 0.8, 0.25)], 0.11, 6), "M_ShipHull")
    m.add(lathe([(0, 0.55), (0.5, 0.42), (1.1, 0.2), (1.5, 0.0)], 8, (0, 0, 0.15)), "M_RingOrange", smooth=True)
    # treasure chest (open) + gold heap + coins
    cx, cy = 4.0, 1.0
    m.add(box(cx - 0.8, cx + 0.8, cy - 0.5, cy + 0.5, 0, 0.8), "M_ShipHull")
    lid = transform(box(-0.8, 0.8, 0.0, 0.08, 0.0, 1.0), (cx, cy + 0.5, 0.8), (-110, 0, 0))
    m.add(lid, "M_ShipHull")
    for dx in (-0.6, 0.6):
        m.add(box(cx + dx - 0.05, cx + dx + 0.05, cy - 0.52, cy + 0.52, 0, 0.82), "M_ShipGold")
    m.add(ellipsoid((cx, cy, 0.8), (0.75, 0.45, 0.3), 12, 6, 0.2, 3), "M_ShipGold", smooth=True)
    m.add(ellipsoid((cx + 1.2, cy - 0.6, 0.0), (1.1, 0.8, 0.35), 12, 6, 0.25, 4, flat_bottom=0.0), "M_ShipGold", smooth=True)
    rnd = random.Random(3)
    for k in range(18):
        x, y = cx + rnd.uniform(-2.0, 2.6), cy + rnd.uniform(-2.0, 1.5)
        m.add(lathe([(0, 0.12), (0.03, 0.12), (0.03, 0)], 8, (x, y, 0.0)), "M_ShipGold")
    # rum barrels
    for (x, y) in ((1.5, -3.5), (2.4, -3.2), (1.9, -4.3)):
        m.add(lathe([(0, 0), (0, 0.4), (0.5, 0.48), (1.0, 0.4), (1.0, 0)], 12, (x, y, 0)), "M_ShipHull", smooth=True)
        for zz in (0.15, 0.85):
            m.add(lathe([(zz - 0.04, 0.44), (zz + 0.04, 0.44), (zz + 0.04, 0.0)], 12, (x, y, 0)), "M_ShipGold")
    # X marks the spot (driftwood logs)
    for a in (45, -45):
        p = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)) * 6.5
        m.add(tube([(10 - p.x, -2 - p.y, 0.25), (10 + p.x, -2 + p.y, 0.25)], 0.35, 8), "M_ShipHull", smooth=True)
    m.add(tube([(2.0, 3.0, 0.0), (2.6, 3.0, 1.4)], 0.05, 6), "M_ShipHull")        # shovel handle
    m.add(box(2.45, 2.75, 2.95, 3.05, 1.2, 1.7), "M_ShipHull")
    m.export(OUT, SIDE)


def santa_maria():
    """Wreck of the Santa Maria (egg_wreck): carrack/nao, 23 m, high fore- and aftcastle, planking torn open on the
    port side so the ribs show, main mast broken and lying over the side, a torn sail with the red cross on the fore yard.
    Waterline z = 0 (placed at -2.2 with 14 deg list)."""
    m = Model("egg_wreck")
    beam = [(-11.0, 3.0), (-8.0, 3.8), (2.0, 3.95), (7.0, 3.5), (10.0, 2.2), (11.6, 0.3)]
    rail = [(-11.0, 7.2), (-7.2, 7.2), (-6.4, 4.4), (5.6, 4.4), (6.6, 6.6), (11.6, 7.0)]
    keel = [(-11.0, 2.3), (9.0, 2.3), (11.6, 0.5)]
    rnd = random.Random(1492)

    def hole(c):
        e = noise.noise(Vector((c.x * 0.35, c.z * 0.35, 3.0))) * 1.6
        return c.y > 0.4 and abs(c.x + 0.5) < 3.6 + e and -1.6 + e * 0.5 < c.z < 3.3 + e * 0.4
    rings = []
    for x in frange(-11.0, 11.6, 0.35):
        rings.append([(x, y, z) for y, z in ship_section(cr(beam, x, 1), _pl(keel, x), _pl(rail, x), 1.0, 0.86, True)])
    v, f = loft(rings, cap0=False, cap1=False, closed=False)
    import bmesh as _bm  # noqa: F401
    keep = []
    for face in f:
        c = sum((Vector(v[i]) for i in face), Vector()) / len(face)
        if not hole(c):
            keep.append(face)
    # transom
    st = [(-11.0, y, z) for y, z in ship_section(3.0, 2.3, 7.2, 1.0, 0.86, True)]
    base = len(v)
    v += st
    ctr = len(v)
    v.append((-11.0, 0, 3.0))
    keep += [(base + i, base + i + 1, ctr) for i in range(len(st) - 1)]
    m.add((v, keep), "M_WoodDark", solidify=0.3, recalc=False, smooth=True,
          slot_fn=lambda c, n: "M_Wood" if 3.0 < c.z < 3.4 else "M_WoodDark")
    # exposed ribs in the hole
    for x in frange(-4.2, 3.4, 0.7):
        b, d, r = cr(beam, x, 1), _pl(keel, x), _pl(rail, x)
        pts = [(x, -y * 0.97, z) for y, z in ship_section(b, d, r, 1.0, 0.86, True)[:8]]
        pts = [(px, abs(py) * 0.96, pz) for px, py, pz in pts]
        m.add(tube(pts, 0.17, 5), "M_Wood")
    # deck planks with gaps (missing over the hole)
    for x in frange(-6.0, 5.4, 0.55):
        if rnd.random() < 0.25:
            continue
        b = cr(beam, x, 1) * 0.86 - 0.3
        y1 = b if not (-4.0 < x < 3.0) else rnd.uniform(-0.5, 1.2)
        m.add(box(x - 0.22, x + 0.22, -b, y1, 3.3, 3.45), "M_Wood")
    # wales: heavy planks along the hull (a carrack's typical horizontal ribs), broken where the side is torn open,
    # so the hull no longer reads as a smooth box (content R13, main critic R20)
    for s_ in (1, -1):
        for zz in (1.6, 2.6, 3.6):
            seg = []
            for x in frange(-10.6, 10.8, 0.6):
                b_, d_, r_ = cr(beam, x, 1), _pl(keel, x), _pl(rail, x)
                if zz > r_ - 0.2 or (s_ > 0 and hole(Vector((x, 1.0, zz)))):
                    if len(seg) > 1:
                        m.add(tube(seg, 0.12, 5), "M_Wood")
                    seg = []
                    continue
                seg.append((x, s_ * (hull_y(b_, d_, r_, zz, 0.86) + 0.08), zz))
            if len(seg) > 1:
                m.add(tube(seg, 0.12, 5), "M_Wood")
    # castles' decks
    m.add(box(-10.8, -7.0, -2.6, 2.6, 6.1, 6.25), "M_Wood")
    m.add(box(6.8, 10.5, -2.4, 2.4, 6.0, 6.15), "M_Wood")
    # masts
    m.add(tube([(7.5, 0, 0), (7.5, 0, 15.5)], (0.35, 0.2), 8), "M_Wood")             # fore, intact
    m.add(tube([(7.75, -5.0, 13.6), (7.75, 5.0, 13.6)], 0.13, 6), "M_Wood")
    cross = lambda c, n: "M_LightRed" if (abs(c.y) < 0.55 or abs(c.z - 10.6) < 0.5) and 7.0 < c.z < 13.4 else "M_Paper"

    def torn(u, v):
        return 0.0 if v < 0.5 else (noise.noise(Vector((u * 7.0, 2.0, 0.0))) - 0.2) * 2.2 * (v - 0.5) * 2
    sl = sail(m, 7.95, -4.6, 4.6, 13.4, 7.2, 0.8, "M_Paper", 1.05, 12, 10, torn, cross)
    # main mast broken off; the top lies over the starboard side into the water
    m.add(tube([(-0.5, 0, 0), (-0.5, 0, 6.5), (-0.35, 0.1, 7.6)], (0.45, 0.32), 8), "M_Wood")
    # the broken top lies over the side and ends at the waterline (the wreck sits 2.2 m deep: local z 2.2 = surface);
    # under water it showed as a cyan stroke (main critic R20/R21)
    m.add(tube([(-0.8, -0.6, 7.0), (-4.0, -4.6, 4.6), (-6.2, -7.4, 2.9)], (0.36, 0.28), 8), "M_Wood")
    m.add(tube([(-5.2, -7.6, 3.2), (-3.2, -2.6, 5.4)], 0.12, 6), "M_Wood")            # its yard
    m.add(tube([(-8.2, 0, 3.0), (-8.2, 0, 5.4), (-8.1, 0.1, 6.0)], (0.25, 0.2), 6), "M_Wood")   # mizzen stump
    m.add(tube([(10.5, 0, 5.5), (17.0, 0, 8.5)], (0.25, 0.12), 6), "M_Wood")          # bowsprit
    # loose rigging hanging down
    for k in range(5):
        x = 7.5 + rnd.uniform(-0.3, 0.3)
        m.add(tube([(x, 0.2, 14.5 - k * 0.5), (x - 1 - k * 0.7, rnd.uniform(-3, 3), 4.5)], 0.05, 4), "M_Wood")
    m.export(OUT, HERO)


# =========================================================== throne =====
def u_ring(W, D, t, n=8, p=3.2):
    """Top view U (opening towards +X): outer edge from the left wing tip round the back to the right one, then back inside."""
    out = []
    for k in range(n + 1):
        ph = math.pi / 2 + math.pi * k / n
        c, s = math.cos(ph), math.sin(ph)
        out.append((D + D * math.copysign(abs(c) ** (2 / p), c), W * math.copysign(abs(s) ** (2 / p), s)))
    inn = []
    for k in range(n, -1, -1):
        ph = math.pi / 2 + math.pi * k / n
        c, s = math.cos(ph), math.sin(ph)
        inn.append((D + (D - t) * math.copysign(abs(c) ** (2 / p), c), (W - t) * math.copysign(abs(s) ** (2 / p), s)))
    return out + inn


def slab(t, hw, hh, n=24, p=5.0, bev=0.12):
    """Cushion: rounded rectangle (half width hw along Y, half height hh along Z) with bevelled edges, thickness t along +X."""
    rings = []
    for x, sh in ((0.0, 1.0), (t - bev, 1.0), (t, 1.0 - bev / max(hw, hh) * 1.5)):
        rings.append([(x, a * sh, hh + b * sh) for a, b in superellipse(hw, hh, n, p)])
    return loft(rings)


def throne():
    """Thron der Geschwindigkeit: a 12 m racing bucket seat (black shell, red cushions, black 5-point harness, gold buckle
    and SPEEDSEAT logo) on a stepped golden plinth. Faces +X."""
    m = Model("egg_throne")
    # plinth
    for k, (hw, z0, z1) in enumerate(((7.5, 0.0, 0.6), (6.6, 0.6, 1.2), (5.7, 1.2, 1.8))):
        m.add(box(-hw + (0.6 if k else 0), hw + 1.2 - k * 0.3, -hw, hw, z0 - (0.5 if k == 0 else 0), z1), "M_ShipGold")
    base = 1.8
    rec = math.tan(math.radians(9))
    xb = -3.2
    # backrest shell: (z above plinth, half width, wing depth)
    lv = [(0.4, 3.4, 2.1), (1.5, 3.35, 2.0), (3.0, 3.1, 1.3), (5.0, 3.15, 1.35), (6.8, 3.4, 1.6), (7.8, 3.3, 1.2), (8.4, 2.3, 0.7),
          (9.0, 2.2, 1.25), (10.6, 2.15, 1.3), (11.6, 1.9, 1.0), (12.1, 1.3, 0.6)]
    rings = []
    for z, Wd, D in lv:
        xo = xb - z * rec
        rings.append([(xo + a, b, base + z) for a, b in u_ring(Wd, D, 0.55)])
    m.add(loft(rings), "M_SeatShell", subsurf=2)
    # seat pan: front view U lofted along X (bolsters lower towards the front)
    def pan_ring(x, hb):
        W, zb, zc = 3.35, base + 0.0, base + 1.3
        pts = [(W, zc + hb), (W, zb), (-W, zb), (-W, zc + hb), (-W + 0.55, zc + hb), (-W + 1.0, zc), (W - 1.0, zc), (W - 0.55, zc + hb)]
        return [(x, y, z) for y, z in pts]
    m.add(loft([pan_ring(x, hb) for x, hb in ((-3.0, 1.8), (-1.0, 1.7), (1.0, 1.3), (2.6, 0.9), (3.4, 0.5))]), "M_SeatShell", subsurf=2)
    # cushions
    xin = lambda z: xb - z * rec + 0.55
    m.add(transform(slab(0.55, 2.1, 2.8), (0.2, 0, base + 1.45), (0, -90, 0), pivot=(0, 0, 0)), "M_SeatCloth", smooth=True)
    for z0, z1, hw in ((2.0, 4.6, 2.2), (4.8, 7.4, 2.4), (9.2, 11.2, 1.45)):
        m.add(transform(slab(0.5, hw, (z1 - z0) / 2), (xin(z0) - 0.1, 0, base + z0), (0, -9, 0)), "M_SeatCloth", smooth=True)
    # harness: shoulder slots, straps, lap belts, buckle
    zs = base + 7.75
    for s in (1, -1):
        m.add(box(xin(7.75) - 0.1, xin(7.75) + 0.1, s * 0.75 - 0.32, s * 0.75 + 0.32, zs - 0.25, zs + 0.25), "M_Black")
    flat = lambda w, th: (lambda i, t: [(w / 2, th / 2), (-w / 2, th / 2), (-w / 2, -th / 2), (w / 2, -th / 2)])
    buckle = (0.4, 0.0, base + 2.0)
    for s in (1, -1):
        pts = [(xin(7.75) + 0.1, s * 0.75, zs), (xin(7.0) + 0.6, s * 0.72, base + 7.0), (xin(5.0) + 0.65, s * 0.62, base + 5.0),
               (xin(3.0) + 0.6, s * 0.45, base + 3.0), (buckle[0] - 0.3, s * 0.25, buckle[2] + 0.4)]
        m.add(tube(pts, 0, 4, shape=flat(0.55, 0.08)), "M_Black")
        m.add(tube([(-0.8, s * 2.3, base + 1.8), (-0.2, s * 1.3, base + 1.9), (buckle[0], s * 0.35, buckle[2])], 0, 4, shape=flat(0.55, 0.08)), "M_Black")
    m.add(tube([(2.6, 0, base + 1.78), (1.4, 0, base + 1.85), (buckle[0] + 0.3, 0, buckle[2] - 0.1)], 0, 4, shape=flat(0.5, 0.08)), "M_Black")
    m.add(lathe([(0, 0), (0.0, 0.42), (0.18, 0.42), (0.22, 0.0)], 16, buckle, "X"), "M_ShipGold", smooth=True)
    # SPEEDSEAT logo: on the headrest cushion (front) and big on the back of the shell
    m.text("SPEEDSEAT", 0.62, 0.12, "M_ShipGold", loc=(xin(10.2) + 0.55, 0, base + 10.0), rot=(90, -9, 90), valign="CENTER")
    m.text("SPEEDSEAT", 1.05, 0.2, "M_ShipGold", loc=(xb - 6.0 * rec - 0.1, 0, base + 6.0), rot=(90, 9, -90), valign="CENTER")
    m.export(OUT, HERO)


# =========================================================== sea life / water eggs =====
def turtle():
    """Big Shelly: 12 m sea turtle with scutes, flippers and a beaked head; shell top breaks the surface (z ~ +1)."""
    m = Model("egg_turtle")
    m.add(ellipsoid((0, 0, -0.3), (5.6, 4.4, 1.6), 24, 12, 0.0, 0, flat_bottom=-1.4), "M_TurtleSkin", smooth=True)
    # scutes: slightly raised plates on the dome
    rnd = random.Random(2)
    cells = [(0, 0)] + [(x, 0) for x in (-3.0, 3.0)] + [(x, s * 1.7) for x in (-1.5, 1.5) for s in (1, -1)] + \
            [(x, s * 3.3) for x in (-2.4, 0.0, 2.4) for s in (1, -1)]
    for cx, cy in cells:
        pts = []
        rr = 1.25 if abs(cy) < 3 else 1.0
        for k in range(6):
            a = math.pi / 6 + 2 * math.pi * k / 6
            px, py = cx + math.cos(a) * rr * 1.15, cy + math.sin(a) * rr
            pts.append((px, py))
        rings = []
        for lift, sh in ((0.0, 1.0), (0.18, 0.86)):
            ring = []
            for px, py in pts:
                qx, qy = cx + (px - cx) * sh, cy + (py - cy) * sh
                zz = -0.3 + 1.6 * math.sqrt(max(0.0, 1 - (qx / 5.6) ** 2 - (qy / 4.4) ** 2)) + lift - 0.05
                ring.append((qx, qy, zz))
            rings.append(ring)
        m.add(loft(rings), "M_TurtleShell", smooth=False)
    # head + beak + eyes
    m.add(ellipsoid((6.6, 0, 0.1), (1.5, 0.95, 0.85), 14, 8), "M_TurtleSkin", smooth=True)
    m.add(tube([(5.2, 0, -0.2), (6.0, 0, 0.0)], 0.85, 10), "M_TurtleSkin", smooth=True)
    for s in (1, -1):
        m.add(ellipsoid((7.2, s * 0.62, 0.42), (0.22, 0.12, 0.2), 8, 5), "M_Black", smooth=True)
    # flippers: front long wings, rear short paddles
    for s in (1, -1):
        fl = [(2.4, s * 3.6, -0.4), (2.0, s * 6.0, -0.5), (0.6, s * 8.4, -0.7)]
        m.add(tube(fl, (0.0, 0.0), 6, shape=lambda i, t: [(0.9 * (1 - t * 0.7) * math.cos(a), 0.18 * (1 - t * 0.6) * math.sin(a)) for a in
                                                       [2 * math.pi * k / 8 for k in range(8)]]), "M_TurtleSkin", smooth=True)
        m.add(tube([(-4.2, s * 2.8, -0.5), (-5.2, s * 4.0, -0.6), (-5.9, s * 4.6, -0.7)], 0, 6,
                   shape=lambda i, t: [(0.7 * (1 - t * 0.5) * math.cos(a), 0.14 * math.sin(a)) for a in [2 * math.pi * k / 8 for k in range(8)]]),
              "M_TurtleSkin", smooth=True)
    m.add(tube([(-5.4, 0, -0.4), (-6.6, 0, -0.5)], (0.4, 0.05), 8), "M_TurtleSkin", smooth=True)
    m.export(OUT, SIDE)


def duck():
    """Rubber duck (x3.0 in places.py -> ~30 m long, 25 m tall in the world) with eyes and a gull sitting on its head."""
    m = Model("egg_duck")
    # body: lathe along X with raised tail
    prof = [(-4.6, 0.0), (-4.2, 1.6), (-3.0, 3.0), (-1.0, 3.6), (1.5, 3.5), (3.4, 2.7), (4.4, 1.4), (4.7, 0.0)]
    v, f = lathe(prof, 28, (0, 0, 2.1), "X", 1.0, 0.75)
    v = [(x, y, max(z, 0.0) + (0.9 * max(0.0, -x - 2.0) ** 1.4 if z > 2.1 else 0.0)) for x, y, z in v]   # flat bottom + tail kick
    m.add((v, f), "M_DuckYellow", subsurf=1)
    m.add(ellipsoid((2.7, 0, 6.3), (2.35, 2.2, 2.2), 24, 14), "M_DuckYellow", smooth=True)
    m.add(tube([(2.3, 0, 3.6), (2.6, 0, 4.7)], 1.9, 16), "M_DuckYellow", smooth=True)
    # beak: two flattened lobes
    m.add(ellipsoid((5.0, 0, 5.7), (1.3, 1.05, 0.36), 16, 8), "M_DuckBeak", smooth=True)
    m.add(ellipsoid((4.8, 0, 5.25), (1.05, 0.9, 0.28), 16, 8), "M_DuckBeak", smooth=True)
    for s in (1, -1):
        m.add(ellipsoid((4.25, s * 1.05, 7.0), (0.32, 0.36, 0.5), 12, 8), "M_LetterWhite", smooth=True)
        m.add(ellipsoid((4.52, s * 1.12, 7.05), (0.12, 0.2, 0.28), 10, 6), "M_Black", smooth=True)
    for s in (1, -1):   # wing bumps
        m.add(ellipsoid((-0.6, s * 2.55, 3.4), (2.0, 0.5, 1.0), 14, 8), "M_DuckYellow", smooth=True)
    # gull on the head (1.6 m wing span model size -> ~5 m in the world)
    gx, gz = 2.2, 8.5
    m.add(ellipsoid((gx, 0, gz + 0.32), (0.45, 0.17, 0.2), 12, 7), "M_LetterWhite", smooth=True)
    m.add(ellipsoid((gx + 0.42, 0, gz + 0.52), (0.14, 0.12, 0.13), 10, 6), "M_LetterWhite", smooth=True)
    m.add(tube([(gx + 0.55, 0, gz + 0.5), (gx + 0.75, 0, gz + 0.46)], (0.04, 0.01), 6), "M_DuckBeak")
    for s in (1, -1):
        m.add(extrude_outline([(gx + 0.2, gz + 0.4), (gx - 0.55, gz + 0.36), (gx - 0.85, gz + 0.3), (gx - 0.1, gz + 0.26)], "XZ", 0.04, s * 0.16),
              "M_LetterWhite")
        m.add(extrude_outline([(gx - 0.55, gz + 0.36), (gx - 0.85, gz + 0.3), (gx - 0.62, gz + 0.3)], "XZ", 0.05, s * 0.165), "M_Black")
        m.add(tube([(gx, s * 0.07, gz + 0.15), (gx, s * 0.07, gz - 0.05)], 0.02, 4), "M_DuckBeak")
    m.export(OUT, SIDE)


def kraken():
    """Kraken head: mantle rising ~9 m out of the water (x1.4), big eyes, arm roots and a foam ring.
    Tentacle: 15 m, tapering and curling, pale suckers; egg_tentacle_boat holds a rowboat."""
    m = Model("egg_kraken_head")
    prof = [(-1.5, 0.0), (-1.0, 3.8), (0.5, 4.6), (2.5, 4.4), (4.5, 4.0), (6.5, 3.3), (8.0, 2.4), (9.2, 1.2), (9.6, 0.0)]
    v, f = lathe(prof, 26, (0, 0, 0), "Z")
    # mantle leans back (-X) and bulges
    v = [(x - max(0.0, z - 3.0) * 0.35 + 0.25 * noise.noise(Vector((x, y, z)) * 0.3), y, z) for x, y, z in v]
    m.add((v, f), "M_Kraken", smooth=True)
    for s in (1, -1):
        m.add(ellipsoid((3.4, s * 2.3, 3.0), (0.9, 0.9, 1.1), 14, 8), "M_KrakenEye", smooth=True)
        m.add(ellipsoid((4.1, s * 2.45, 3.0), (0.3, 0.32, 0.75), 10, 6), "M_Black", smooth=True)
        m.add(tube([(2.6, s * 1.6, 4.3), (3.4, s * 2.3, 4.6), (4.0, s * 3.1, 4.2)], (0.35, 0.2), 8), "M_Kraken", smooth=True)   # brow
    for k in range(8):     # arm roots spreading on the water
        a = 2 * math.pi * k / 8 + 0.2
        pts = [(math.cos(a) * 3.0, math.sin(a) * 3.0, 0.4), (math.cos(a) * 5.5, math.sin(a) * 5.5, 0.6), (math.cos(a) * 7.0, math.sin(a) * 7.0, -0.5)]
        m.add(tube(pts, (1.2, 0.7), 10), "M_Kraken", smooth=True)
    foam = []
    for k in range(40):
        a = 2 * math.pi * k / 40
        r0 = 6.5 + 1.2 * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, 0.5)))
        foam.append((r0, a))
    rings = [[(r * math.cos(a), r * math.sin(a), 0.05) for r, a in foam], [((r + 4.0) * math.cos(a), (r + 4.0) * math.sin(a), 0.05) for r, a in foam]]
    m.add(loft(rings, False, False), "M_LetterWhite", solidify=0.1, recalc=False)
    m.export(OUT, SIDE)
    for name, boat in (("egg_tentacle", False), ("egg_tentacle_boat", True)):
        m = Model(name)
        pts = [(0, 0, -1.5)]
        for i in range(1, 22):
            t = i / 21
            curl = t ** 2.2
            pts.append((t * 11 - curl * 3.0 * math.sin(t * 5), math.sin(t * 3.5) * 1.6 * t, 1.0 + math.sin(t * math.pi * 0.9) * 8.0 - curl * 3.5 + curl * 2.5 * math.cos(t * 6)))
        r = lambda t: 1.3 * (1 - t) ** 1.2 + 0.08
        m.add(tube(pts, r, 12), "M_Kraken", smooth=True)
        # suckers along the underside
        for i in range(2, 20, 1):
            t = i / 21
            p, q = Vector(pts[i]), Vector(pts[i + 1])
            d = (q - p).normalized()
            down = (Vector((0, 0, -1)) - d * d.z).normalized()
            c = p + down * (r(t) * 0.95)
            m.add(ellipsoid(tuple(c), (r(t) * 0.35,) * 3, 8, 5), "M_Skin", smooth=True)
        if boat:   # rowboat clasped by the tip
            tip = Vector(pts[-3])
            bv, bf = lathe([(-1.8, 0.0), (-1.6, 0.55), (0.0, 0.7), (1.5, 0.5), (2.0, 0.0)], 12, (0, 0, 0), "X", 1.0, 0.45)
            bv = [(x, y, min(z, 0.0) + 0.3) for x, y, z in bv]
            m.add(transform((bv, bf), tuple(tip + Vector((0, 0, -0.2))), (25, -10, 40)), "M_WoodDark", smooth=True)
            m.add(transform(tube([(-0.3, -1.4, 0.4), (0.3, 1.6, 0.6)], 0.05, 4), tuple(tip), (25, -10, 40)), "M_Wood")
        m.export(OUT, SIDE)


def ufo():
    """Flying saucer (18 m) with a ring of lights, glass dome with a little green pilot, translucent tractor beam
    and a cow being lifted 45 m below. Placed 90 m over the crater, spins."""
    m = Model("egg_ufo")
    prof = [(-1.3, 0.0), (-1.25, 2.2), (-0.9, 5.5), (-0.3, 8.5), (0.0, 9.2), (0.35, 8.8), (0.8, 6.0), (1.2, 3.0), (1.3, 0.0)]
    m.add(lathe(prof, 40), "M_UfoMetal", smooth=True)
    m.add(lathe([(-0.05, 9.3), (0.05, 9.3), (0.05, 0.0)], 40), "M_UfoMetal")
    m.add(ellipsoid((0, 0, 1.25), (3.2, 3.2, 2.4), 24, 12, flat_bottom=1.2), "M_UfoDome", smooth=True)
    m.add(ellipsoid((0, 0, 2.0), (0.45, 0.45, 0.6), 10, 6), "M_UfoLight", smooth=True)               # pilot head
    for s in (1, -1):
        m.add(ellipsoid((0.38, s * 0.2, 2.15), (0.08, 0.13, 0.2), 6, 4), "M_Black", smooth=True)
    for k in range(16):
        a = 2 * math.pi * k / 16
        m.add(ellipsoid((8.6 * math.cos(a), 8.6 * math.sin(a), 0.05), (0.45, 0.45, 0.3), 10, 6), "M_UfoLight", smooth=True)
    m.add(lathe([(-1.3, 2.6), (-1.6, 2.2), (-1.6, 0.0)], 24), "M_UfoLight")
    m.add(lathe([(-60.0, 10.0), (-1.4, 2.4)], 32), "M_UfoBeam")
    # cow (white with black patches), tumbling in the beam
    cz = -45.0
    cow = Model.__new__(Model)
    parts = []
    parts.append((ellipsoid((0, 0, 0), (1.2, 0.55, 0.6), 14, 8), "M_LetterWhite"))
    parts.append((ellipsoid((1.35, 0, 0.3), (0.45, 0.3, 0.32), 10, 6), "M_LetterWhite"))
    parts.append((ellipsoid((1.7, 0, 0.18), (0.2, 0.24, 0.18), 8, 5), "M_Black"))
    for px, py in ((0.7, 0.4), (-0.7, 0.4), (0.7, -0.4), (-0.7, -0.4)):
        parts.append((tube([(px, py, -0.3), (px, py, -1.2)], 0.13, 6), "M_LetterWhite"))
        parts.append((tube([(px, py, -1.2), (px, py, -1.35)], 0.13, 6), "M_Black"))
    for (px, py, pz, rx) in ((-0.3, 0.45, 0.2, 0.45), (0.4, -0.48, 0.1, 0.4), (-0.8, -0.3, 0.4, 0.3)):
        parts.append((ellipsoid((px, py, pz), (rx, 0.2, rx * 0.8), 8, 5), "M_Black"))
    for s in (1, -1):
        parts.append((tube([(1.3, s * 0.25, 0.6), (1.35, s * 0.45, 0.85)], (0.06, 0.02), 4), "M_LetterWhite"))
    parts.append((tube([(-1.15, 0, 0.3), (-1.4, 0, -0.5)], 0.05, 4), "M_LetterWhite"))
    for vf, slot in parts:
        m.add(transform(vf, (0.5, 1.0, cz), (25, -20, 30)), slot, smooth=True)
    m.export(OUT, SIDE)


def sea_arch():
    """Ojo del Diablo: rock arch with a fly-through opening 46 m wide / 38 m high, fused into a rocky headland on the -Y
    side, a sea stack, surf foam round the feet, a green cap and seabirds. Opening axis = X, centre of the gap at the origin."""
    m = Model("egg_sea_arch")
    n, k = 64, 24
    rings = []
    for i in range(n + 1):
        t = i / n
        a = math.pi * t
        cx_, cz_ = -35 * math.cos(a), max(-6.0, 52 * math.sin(a) - 6)
        th = 11.0 + 10 * (1 - math.sin(math.pi * t)) ** 2
        tang = Vector((0, math.sin(a) * 35, math.cos(a) * 52)).normalized()
        rad = Vector((0, -tang.z, tang.y))
        ring = []
        for j in range(k):
            b = 2 * math.pi * j / k
            pos = Vector((0, cx_, cz_)) + Vector((1, 0, 0)) * math.cos(b) * th * 1.35 + rad * math.sin(b) * th
            q = pos * 0.07
            pos += Vector((noise.noise(q) * 5, noise.noise(q + Vector((5, 5, 5))) * 5, noise.noise(q + Vector((9, 9, 9))) * 4))
            pos += Vector((noise.noise(pos * 0.35) * 1.2, noise.noise(pos * 0.35 + Vector((3, 1, 2))) * 1.2, 0))
            ring.append(tuple(pos))
        rings.append(ring)
    def top(c, nn):
        # green cap on top, dark algae at the waterline; the rock gets a real texture in places.py (content R12: the
        # arch read as beige plastic)
        if nn.z > 0.75 and c.z > 30:
            return "M_ArchMoss"            # dark scrub, not a bright green polygon (graphics R24)
        if c.z < 1.2 + noise.noise(Vector((c.x * 0.2, c.y * 0.2, 1.0))) * 0.8:
            return "M_Algae"
        return "M_ArchRock"
    m.add(loft(rings), "M_ArchRock", smooth=True, slot_fn=top)
    # headland the arch grows out of (-Y side) and a sea stack (+Y, offset)
    m.add(ellipsoid((0, -62, 8), (34, 30, 36), 40, 22, 0.22, 4.0, flat_bottom=-6), "M_ArchRock", smooth=True, slot_fn=top)
    m.add(ellipsoid((14, -40, 4), (16, 14, 20), 28, 16, 0.25, 7.0, flat_bottom=-6), "M_ArchRock", smooth=True, slot_fn=top)
    m.add(ellipsoid((-30, 58, 10), (7, 6, 18), 20, 14, 0.2, 9.0, flat_bottom=-6), "M_ArchRock", smooth=True, slot_fn=top)
    # foam
    for (cx, cy, r0) in ((0, 35, 12), (0, -50, 38), (-30, 58, 8)):
        pts = []
        for j in range(36):
            a = 2 * math.pi * j / 36
            rr = r0 + 2.0 * noise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, cx * 0.1)))
            pts.append((rr, a))
        rr_ = [[(cx + r * math.cos(a), cy + r * math.sin(a), 0.1) for r, a in pts], [(cx + (r + 5) * math.cos(a), cy + (r + 5) * math.sin(a), 0.1) for r, a in pts]]
        if False:      # the opaque white rings read as plates (graphics R23 R1); the sea's own shore foam is enough
            m.add(loft(rr_, False, False), "M_LetterWhite", solidify=0.15, recalc=False)
    # seabirds on ledges / circling
    rnd = random.Random(11)
    for i in range(12):
        x, y, z = rnd.uniform(-20, 20), rnd.uniform(-30, 40), rnd.uniform(45, 70)
        span = 1.6
        for s in (1, -1):
            m.add(extrude_outline([(x + 0.2, z), (x - 0.25, z), (x - 0.1, z + 0.12 * s)], "XZ", 0.03, y), "M_LetterWhite")
            m.add(extrude_outline([(x + 0.15, y), (x - 0.15, y), (x - 0.05, y + s * span / 2), (x + 0.05, y + s * span / 2 * 0.9)], "XY", 0.03, z),
                  "M_LetterWhite")
    m.export(OUT, SIDE)


def ruin():
    """Taino temple ruin: 4-tier stepped pyramid (20 m base) with a stair, a shrine with a dark doorway, a 5 m stone head
    and stelae, overgrown with moss and lianas."""
    m = Model("egg_ruin")
    rnd = random.Random(5)
    tiers = [(20.0, 0.0, 2.4), (15.5, 2.4, 4.6), (11.5, 4.6, 6.6), (8.0, 6.6, 8.4)]
    for s, z0, z1 in tiers:
        m.add(box(-s / 2, s / 2, -s / 2, s / 2, z0 - (0.6 if z0 == 0 else 0), z1), "M_RuinStone",
              slot_fn=lambda c, n, z1=z1: "M_CaneDark" if n.z > 0.9 and noise.noise(Vector((c.x * 0.2, c.y * 0.2, z1))) > 0.0 else "M_RuinStone")
        # cornice
        m.add(box(-s / 2 - 0.25, s / 2 + 0.25, -s / 2 - 0.25, s / 2 + 0.25, z1 - 0.35, z1), "M_RuinStone")
    # stairs on +X
    for k in range(28):
        z = k * 0.3
        x0 = 10.0 + 1.6 - k * 0.3 * 0.75
        m.add(box(x0 - 0.75, x0 + 0.05, -2.0, 2.0, z, z + 0.3), "M_RuinStone")
    for s in (1, -1):
        m.add(transform(box(-0.4, 0.4, -0.4, 0.4, 0, 12.0), (0, 0, 0), (0, 53, 0)), "M_RuinStone")
        m.add(transform(box(-0.5, 0.5, -0.4, 0.4, 0, 11.2), (11.4, s * 2.4, 0), (0, -37, 0)), "M_RuinStone")
    # shrine
    m.add(box(-3.0, 3.0, -3.0, 3.0, 8.4, 12.0), "M_RuinStone")
    m.add(box(-3.4, 3.4, -3.4, 3.4, 12.0, 12.6), "M_RuinStone")
    m.add(box(2.95, 3.1, -0.9, 0.9, 8.4, 10.8), "M_Black")
    # stone head (cemi face) left of the stair
    hx, hy = 14.5, -7.0
    m.add(ellipsoid((hx, hy, 2.6), (2.1, 2.3, 2.9), 16, 10, 0.06, 1.0, flat_bottom=0.0), "M_RuinStone", smooth=True)
    for s in (1, -1):
        m.add(ellipsoid((hx + 1.85, hy + s * 0.85, 3.3), (0.35, 0.55, 0.4), 10, 6), "M_Black", smooth=True)
        m.add(ellipsoid((hx + 1.5, hy + s * 2.2, 2.7), (0.4, 0.3, 0.9), 8, 5), "M_RuinStone", smooth=True)    # ears
    m.add(ellipsoid((hx + 2.15, hy, 2.6), (0.4, 0.4, 0.65), 8, 6), "M_RuinStone", smooth=True)
    m.add(box(hx + 1.8, hx + 2.15, hy - 0.9, hy + 0.9, 1.3, 1.65), "M_Black")
    m.add(box(hx - 2.0, hx + 2.0, hy - 2.4, hy + 2.4, 5.0, 5.7), "M_RuinStone")       # headdress
    # stelae + fallen blocks
    for k in range(6):
        a = math.radians(-60 + k * 24)
        x, y = math.cos(a) * 17, math.sin(a) * 17
        m.add(transform(box(-0.4, 0.4, -0.9, 0.9, 0, rnd.uniform(2.5, 4.5)), (x, y, 0), (rnd.uniform(-8, 8), rnd.uniform(-8, 8), math.degrees(a))), "M_RuinStone")
    for k in range(14):
        a = rnd.uniform(0, 6.28)
        r = rnd.uniform(11, 16)
        m.add(transform(box(-0.8, 0.8, -0.6, 0.6, -0.3, 0.9), (math.cos(a) * r, math.sin(a) * r, 0), (rnd.uniform(-20, 20), rnd.uniform(-20, 20), rnd.uniform(0, 90))),
              "M_RuinStone")
    # lianas draped over the tiers
    for k in range(16):
        a = rnd.uniform(0, 2 * math.pi)
        side = max(abs(math.cos(a)), abs(math.sin(a)))
        pts = []
        for s, z0, z1 in tiers:
            rr = s / 2 / side + 0.25
            pts.append((math.cos(a) * rr, math.sin(a) * rr, z1 + 0.1))
            pts.append((math.cos(a) * (rr + 0.2), math.sin(a) * (rr + 0.2), z0 + 0.6))
        pts.reverse()
        if math.cos(a) > 0.8:
            continue
        m.add(tube(pts, 0.14, 5), "M_CaneDark")
    m.export(OUT, SIDE)


# =========================================================== small eggs =====
def bottle():
    """Message in a bottle, 3.2 m (also used x0.3 as the lighthouse marker)."""
    m = Model("egg_bottle")
    m.add(lathe([(0, 0.0), (0.02, 0.48), (0.2, 0.52), (1.6, 0.52), (1.95, 0.42), (2.25, 0.2), (2.75, 0.18), (2.85, 0.21), (2.9, 0.0)], 20),
          "M_BottleGlass", smooth=True)
    m.add(lathe([(2.75, 0.0), (2.75, 0.16), (3.15, 0.19), (3.2, 0.0)], 12), "M_Wood", smooth=True)
    m.add(lathe([(0.35, 0.0), (0.35, 0.28), (1.6, 0.28), (1.6, 0.0)], 12), "M_Paper", smooth=True)
    m.add(tube([(0.3, 0, 1.0), (0.3, 0, 1.1)], 0.3, 12), "M_Hammock")
    m.export(OUT, SIDE)


def shark_fin():
    m = Model("egg_shark_fin")
    rings = []
    for z in frange(-0.3, 1.5, 0.15):
        t = (z + 0.3) / 1.8
        ch = 1.9 * (1 - t) ** 0.9 + 0.08
        le = 0.9 - 1.5 * t ** 1.6
        from eggkit import airfoil
        rings.append([(le + ax, ay, z) for ax, ay in airfoil(ch, 0.09, 14, 0.0)])
    m.add(loft(rings), "M_Shark", smooth=True)
    m.export(OUT, SIDE)


def f1_car():
    """Modern F1 car, 5.6 m: nose, front wing with end plates, sidepods, engine cover with fin, halo, rear wing, tyres."""
    m = Model("egg_f1")
    st = [(2.8, 0.12, 0.08, 0.22), (2.0, 0.18, 0.12, 0.3), (1.0, 0.3, 0.22, 0.38), (0.2, 0.42, 0.32, 0.42), (-0.6, 0.45, 0.4, 0.42), (-1.5, 0.35, 0.36, 0.42),
          (-2.3, 0.2, 0.2, 0.35), (-2.7, 0.1, 0.1, 0.32)]
    rings = []
    for x in frange(-2.7, 2.8, 0.15):
        w, h, zc = cr(st, x, 1), cr(st, x, 2), cr(st, x, 3)
        rings.append([(x, a, zc + b) for a, b in superellipse(w, h, 18, 3.0)])
    m.add(loft(rings), "M_F1Red", smooth=True, slot_fn=lambda c, n: "M_Black" if -0.5 < c.x < 0.3 and n.z > 0.7 and abs(c.y) < 0.25 else "M_F1Red")
    for s in (1, -1):    # sidepods
        m.add(lathe([(0.0, 0.0), (0.05, 0.28), (0.8, 0.3), (1.8, 0.18), (2.1, 0.0)], 14, (-1.6, s * 0.6, 0.33), "X", 1.0, 0.9), "M_F1Red", smooth=True)
    m.add(vfoil([(-0.3, 0.75, 2.2, 0.06), (-1.2, 1.0, 1.3, 0.05)]), "M_F1Red", smooth=True)     # fin
    m.add(tube([(0.55, 0.0, 0.75), (0.2, 0.3, 0.92), (-0.45, 0.25, 0.86), (-0.45, -0.25, 0.86), (0.2, -0.3, 0.92), (0.55, 0.0, 0.75)], 0.05, 6), "M_Black")
    m.add(tube([(0.55, 0.0, 0.75), (0.75, 0.0, 0.55)], 0.05, 6), "M_Black")
    m.add(ellipsoid((-0.05, 0, 0.78), (0.15, 0.13, 0.14), 10, 6), "M_PilotCap", smooth=True)    # helmet
    fw = wing([(3.05, 0.0, 0.12, 0.5, 0.06, 6), (3.05, 0.95, 0.12, 0.5, 0.06, 6)], 10, 0.04)
    m.add(fw, "M_F1Red")
    m.add(mirror_y(fw), "M_F1Red")
    rw = wing([(-2.45, 0.0, 0.92, 0.45, 0.08, -10), (-2.45, 0.5, 0.92, 0.45, 0.08, -10)], 10, 0.05)
    m.add(rw, "M_Black")
    m.add(mirror_y(rw), "M_Black")
    for s in (1, -1):
        m.add(box(2.55, 3.15, s * 0.95, s * 1.0, 0.05, 0.35), "M_F1Red")
        m.add(box(-2.95, -2.35, s * 0.5, s * 0.55, 0.35, 1.05), "M_F1Red")
        for x, r, w in ((1.75, 0.33, 0.3), (-1.75, 0.36, 0.4)):
            m.add(lathe([(-w / 2, 0.0), (-w / 2, r * 0.6), (-w / 2 + 0.03, r), (w / 2 - 0.03, r), (w / 2, r * 0.6), (w / 2, 0.0)], 18, (x, s * 0.78, r), "Y"),
                  "M_Tire", smooth=True)
            m.add(lathe([(-w / 2 - 0.01, 0.0), (-w / 2 - 0.01, r * 0.55), (w / 2 + 0.01, r * 0.55), (w / 2 + 0.01, 0.0)], 12, (x, s * 0.78, r), "Y"), "M_Black")
    m.text("1", 0.35, 0.02, "M_LetterWhite", loc=(1.4, 0, 0.62), rot=(0, -12, -90), valign="CENTER")
    m.export(OUT, SIDE)


def palm(m, base, lean, h, fronds=8, seed=0):
    rnd = random.Random(seed)
    bx, by, bz = base
    lx, ly = lean
    pts = [(bx + lx * (i / 8) ** 1.6, by + ly * (i / 8) ** 1.6, bz + h * i / 8) for i in range(9)]
    m.add(tube(pts, (0.22, 0.14), 8), "M_Wood", smooth=True)
    top = Vector(pts[-1])
    for k in range(fronds):
        a = 2 * math.pi * k / fronds + rnd.uniform(-0.2, 0.2)
        d = Vector((math.cos(a), math.sin(a), 0))
        L = rnd.uniform(2.6, 3.4)
        fp = [top + d * (L * t) + Vector((0, 0, 0.9 * math.sin(math.pi * t * 0.8) - 1.4 * t * t)) for t in (0, 0.25, 0.5, 0.75, 1.0)]
        verts, faces = [], []
        for i, p in enumerate(fp):
            w = 0.55 * math.sin(math.pi * min(1.0, i / 4 * 0.9 + 0.1))
            side = d.cross(Vector((0, 0, 1))) * w
            verts += [tuple(p + side), tuple(p - side)]
        for i in range(4):
            faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
        m.add((verts, faces), "M_CaneDark", smooth=True, solidify=0.04, recalc=False)


def hammock():
    """'Do not disturb': pilot asleep in a hammock between two palms."""
    m = Model("egg_hammock")
    palm(m, (-2.8, 0, 0), (-1.2, 0.3), 6.5, seed=1)
    palm(m, (2.8, 0, 0), (1.0, -0.4), 7.0, seed=2)
    verts, faces = [], []
    nu, nv = 12, 4
    for i in range(nu + 1):
        u = i / nu
        x = -2.55 + 5.1 * u
        z = 1.75 - 1.0 * math.sin(math.pi * u)
        for j in range(nv + 1):
            v = j / nv
            y = (v - 0.5) * 1.2 * math.sin(math.pi * max(0.15, min(0.85, u)))
            verts.append((x, y, z - 0.25 * math.sin(math.pi * v) * math.sin(math.pi * u)))
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            faces.append((a, a + nv + 1, a + nv + 2, a + 1))
    m.add((verts, faces), "M_Hammock", smooth=True, solidify=0.05, recalc=False)
    m.add(ellipsoid((-0.2, 0, 0.95), (0.95, 0.3, 0.22), 12, 7), "M_Shirt", smooth=True)
    m.add(ellipsoid((1.0, 0, 1.12), (0.15, 0.14, 0.15), 10, 6), "M_Skin", smooth=True)
    m.add(ellipsoid((1.04, 0, 1.24), (0.17, 0.16, 0.07), 10, 6), "M_PilotCap", smooth=True)
    m.add(box(1.0, 1.32, -0.12, 0.12, 1.2, 1.24), "M_PilotCap")
    for s in (1, -1):
        m.add(tube([(-1.1, s * 0.08, 1.05), (-1.9, s * 0.1, 1.45)], 0.08, 6), "M_PilotCap")
    m.add(tube([(-3.8, -1.2, 0), (-3.8, -1.2, 1.6)], 0.05, 6), "M_Wood")
    m.add(box(-3.85, -3.75, -1.8, -0.6, 1.15, 1.6), "M_Sign")
    m.export(OUT, SIDE)


def observatory():
    m = Model("egg_observatory")
    m.add(lathe([(0, 0.0), (0.0, 6.0), (5.0, 6.0), (5.0, 0.0)], 32), "M_ChurchWall")
    dome = []
    for i in range(9):
        a = math.pi / 2 * i / 8
        dome.append((5.0 + 6.2 * math.sin(a), 6.2 * math.cos(a)))
    v, f = lathe(dome, 32, (0, 0, 0))
    # slot: drop faces facing +X near the top
    keep = []
    for face in f:
        c = sum((Vector(v[i]) for i in face), Vector()) / len(face)
        if c.x > 0 and abs(c.y) < 1.0 and c.z > 7.0:
            continue
        keep.append(face)
    m.add((v, keep), "M_Dome", smooth=True, solidify=0.15, recalc=False)
    m.add(tube([(0, 0, 6.0), (4.6, 0, 10.6)], (0.75, 0.6), 12), "M_Black", smooth=True)
    m.add(box(5.95, 6.15, -0.7, 0.7, 0.0, 2.3), "M_Door")
    m.add(lathe([(0, 0.0), (0.0, 6.6), (0.3, 6.6), (0.3, 0.0)], 32, (0, 0, 4.9)), "M_Stone")
    m.export(OUT, SIDE)


def ring():
    """Race ring (30 m diameter, x1.4) with chevrons pointing through."""
    m = Model("egg_ring")
    n = 48
    rings = []
    for k in range(n):
        a = 2 * math.pi * k / n
        c = Vector((0, 15 * math.cos(a), 15 + 15 * math.sin(a)))
        rad = Vector((0, math.cos(a), math.sin(a)))
        rings.append([tuple(c + Vector((1, 0, 0)) * 0.8 * math.cos(b) + rad * 0.8 * math.sin(b)) for b in [2 * math.pi * j / 10 for j in range(10)]])
    rings.append(rings[0])
    m.add(loft(rings, False, False), "M_RingOrange", smooth=True)
    m.export(OUT, SIDE)


def rainbow():
    m = Model("egg_rainbow")
    cols = ["M_RbRed", "M_RbOrange", "M_RbYellow", "M_RbGreen", "M_RbBlue", "M_RbViolet"]
    n = 48
    for ci, c in enumerate(cols):
        r0 = 40 - ci * 1.6
        r1 = r0 - 1.6
        verts, faces = [], []
        for k in range(n + 1):
            a = math.pi * k / n
            verts += [(0, -r0 * math.cos(a), r0 * math.sin(a)), (0, -r1 * math.cos(a), r1 * math.sin(a))]
        for k in range(n):
            faces.append((2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1))
        m.add((verts, faces), c, solidify=0.1, recalc=False)
    m.export(OUT, SIDE)


def letters():
    """SPEEDSEAT in bold white stone letters (font size 24 -> ~17 m cap height, x1.6 -> ~28 m), 4 m deep, standing on a
    plinth; HELLO PILOT and the cane-field logo stay flat for reading from above."""
    m = Model("egg_letters")
    m.text("SPEEDSEAT", 24.0, 4.0, "M_LetterWhite", loc=(0, 0, 1.5), bold=0.9, bevel=0.35)
    m.add(box(-3.5, 3.5, -61.5, 61.5, -3.0, 1.6), "M_LetterWhite")
    m.export(OUT, SIDE)
    m = Model("egg_hello_pilot")
    m.text("HELLO PILOT", 6.0, 0.1, "M_SandText", rot=(0, 0, 90), valign="CENTER", bold=0.25)
    m.export(OUT, SIDE)
    m = Model("egg_cane_logo")
    m.text("SPEEDSEAT", 34.0, 0.1, "M_CaneDark", rot=(0, 0, 90), valign="CENTER", bold=0.6)
    m.export(OUT, SIDE)


ALL = [electra, catalina, galleon, pirate_camp, santa_maria, throne, turtle, duck, kraken, ufo, sea_arch, ruin, bottle, shark_fin,
       f1_car, hammock, observatory, ring, rainbow, letters]
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
for fn in ALL:
    if argv and fn.__name__ not in argv:
        continue
    fn()
cpath = os.path.join(OUT, "egg_colors.json")
json.dump({"colors": {k: [list(v[0]), v[1]] for k, v in NEW_COLORS.items()}, "emissive": NEW_EMISSIVE}, open(cpath, "w"), indent=1)
spath = os.path.join(OUT, "stats.json")
old = json.load(open(spath)) if os.path.exists(spath) else {}
old.update(STATS)
json.dump(old, open(spath, "w"), indent=1)
for k, v in STATS.items():
    print(f"EGG {k}: {v['tris']} tris, slots {v['slots']}")
print("EGGS_DONE")
