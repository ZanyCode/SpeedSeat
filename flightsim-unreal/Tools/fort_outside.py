"""Isla Tormenta: airfield, camp, harbour, workshop, summit, launcher positions (built with fortkit.FK, called by build_fort_buildings.py).
+x = front, +y = left, metres, origin on the ground."""
import math

from mathutils import Vector

from fortkit import EARTH, Glow, St
from kitmesh import ACC, BLACK, CONC, CORR, DARKM, GLASS, METAL, PLAST, ROOF, RUST, WHITE, WOOD  # noqa: F401

SAND = St("plaster", (0.50, 0.40, 0.25))
OLIVE = St("smooth", (0.095, 0.115, 0.055))
WHT = St("smooth", (0.62, 0.61, 0.57))
OLIVE2 = St("smooth", (0.055, 0.070, 0.038))
ROOFG = St("corr", (0.115, 0.135, 0.075))
SHEETG = St("box", (0.165, 0.185, 0.115))
STEEL = St("smooth", (0.20, 0.22, 0.22))
GREY = St("smooth", (0.33, 0.34, 0.32))
OCH = St("smooth", (0.62, 0.36, 0.05))
REDL = St("smooth", (0.45, 0.05, 0.03))
CON2 = St("concrete", (0.33, 0.32, 0.29))
CON3 = St("concrete", (0.24, 0.235, 0.215))
BAG = St("cloth", (0.36, 0.29, 0.18), dirt=True)
RUBBER = St("smooth", (0.025, 0.025, 0.026))
DADO = St("plaster", (0.17, 0.18, 0.105))
F3 = ((0, 1, 0), (0, 0, 1))              # right, up of a print that looks to +x


def quiet(fn):
    def g(k, *a, **q):
        k.quiet += 1
        fn(k, *a, **q)
        k.quiet -= 1
    return g


def win(u, w=1.3, h=1.2, z=1.15, pane=None, **k):
    """pane: 2.3 hall without curtains, below 1.5 a room, mostly with curtains"""
    return dict(u=u, z=z, w=w, h=h, kind="shop", pane=pane if pane is not None else 0.2 + (u * 0.377 + z * 0.13) % 1.0, t=0.07, **k)


def dado(k, x0, x1, y0, y1, z0, z1, gaps=()):
    """painted lower part of the walls; gaps on the front: (y0, y1)"""
    o = 0.012
    for s in (-1, 1):
        y = y1 + o if s > 0 else y0 - o
        k.poly([(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)][::s], DADO)
    k.poly([(x0 - o, y1, z0), (x0 - o, y0, z0), (x0 - o, y0, z1), (x0 - o, y1, z1)], DADO)
    ys = [y0] + [v for g in sorted(gaps) for v in g] + [y1]
    for a, b in zip(ys[::2], ys[1::2]):
        k.poly([(x1 + o, a, z0), (x1 + o, b, z0), (x1 + o, b, z1), (x1 + o, a, z1)], DADO)


def fittings(k, x0, x1, y0, y1, ze, doors, back=()):
    """what a used house has on its walls: gutter pipes at the corners, a lamp and its cable over every door of the front, hinges, handles, kick plates. doors: (y, width, foot, height)"""
    if k.lod:
        return
    k.quiet += 1
    P_ = St("smooth", (0.30, 0.31, 0.29))
    for y in (y0 + 0.14, y1 - 0.14):
        for x, s in ((x1, 1), (x0, -1)):
            k.pipe([(x + s * 0.62, y, ze - 0.10), (x + s * 0.10, y, ze - 0.42), (x + s * 0.10, y, 0.42), (x + s * 0.24, y, 0.26)], 0.045, P_, 8)
            for z in (0.9, ze - 0.8):
                k.box(*sorted((x, x + s * 0.155)), y - 0.055, y + 0.055, z, z + 0.035, P_, bottom=True)
    k.pipe([(x1 + 0.02, y0 + 0.4, ze - 0.22), (x1 + 0.02, y1 - 0.4, ze - 0.22)], 0.011, BLACK, 5)
    for y, w, z, h in doors:
        D_ = OLIVE.but(col=tuple(v * 1.25 for v in OLIVE.col))
        for s in (-1, 1):
            for q in (0.22, 0.78):
                k.box(x1 - 0.10, x1 - 0.03, *sorted((y + s * (w / 2 - 0.02), y + s * (w / 2 - 0.16))), z + h * q, z + h * q + 0.05, DARKM, bottom=True)          # hinges
            if w > 1.5:                                                                                                                                  # two leaves
                k.pipe([(x1 - 0.09, y + s * 0.07, z + 0.95), (x1 - 0.03, y + s * 0.07, z + 0.97), (x1 - 0.03, y + s * 0.07, z + 1.18), (x1 - 0.09, y + s * 0.07, z + 1.20)], 0.011, METAL, 6)
        if w > 1.5:
            k.box(x1 - 0.11, x1 - 0.065, y - 0.03, y + 0.03, z, z + h, D_, bottom=True)
        k.box(x1 - 0.11, x1 - 0.075, y - w / 2 + 0.05, y + w / 2 - 0.05, z + 0.02, z + 0.20, METAL, bottom=True)
        k.pipe([(x1 + 0.02, y + w * 0.32, ze - 0.22), (x1 + 0.02, y + w * 0.32, z + h + 0.22), (x1 + 0.02, y, z + h + 0.22)], 0.011, BLACK, 5)
        k.box(x1, x1 + 0.12, y - 0.04, y + 0.04, z + h + 0.18, z + h + 0.26, DARKM, bottom=True)                                                         # lamp with a tin shade
        k.lathe((x1 + 0.22, y, z + h + 0.12), [(0.17, 0.0), (0.15, 0.05), (0.05, 0.12), (0.0, 0.13)], OLIVE2, 14)
        k.ball((x1 + 0.22, y, z + h + 0.12), 0.05, WHITE.but(dirt=False), n=8)
        k.box(x1, x1 + 0.05, y + w / 2 + 0.22, y + w / 2 + 0.31, z + 1.05, z + 1.18, GREY, bottom=True)                                                    # bell
    k.quiet -= 1


PAVE = St("concrete", (0.165, 0.160, 0.145), dirt=False)          # old grey concrete that people walk on


def slab(k, q, z, st=PAVE, thick=0.10, wreck=0.35, even=False):
    """concrete slab over the corners q (anticlockwise, metres): some have lost a corner, some are broken in two and one half has sunk"""
    r = k.rnd
    t = r.uniform(0.80, 1.18)
    st = st.but(col=tuple(v * t * u for v, u in zip(st.col, (1.0, r.uniform(0.97, 1.01), r.uniform(0.92, 1.02)))))
    P = [Vector((x, y)) for x, y in q]
    mix = lambda a, b, m: a + (b - a) * m      # noqa: E731
    pieces = [P]
    if k.lod == 0 and r.random() < wreck:
        i = r.randrange(4)
        a, b, c = P[i], P[(i + 1) % 4], P[i - 1]
        if r.random() < 0.55:                                              # a corner is gone
            u, v = r.uniform(0.16, 0.34), r.uniform(0.16, 0.34)
            m = mix(mix(a, b, u), mix(a, c, v), 0.5) + (a - P[(i + 2) % 4]).normalized() * r.uniform(-0.05, 0.03)
            pieces = [[mix(a, c, v), m, mix(a, b, u)] + [P[(i + j) % 4] for j in (1, 2, 3)]]
        else:                                                              # broken across
            u, v, g = r.uniform(0.3, 0.7), r.uniform(0.3, 0.7), 0.012
            A, B = [mix(P[i], P[(i + 1) % 4], u + e) for e in (-g, g)], [mix(P[(i + 3) % 4], P[(i + 2) % 4], v + e) for e in (-g, g)]
            w = (P[(i + 1) % 4] - P[i]) * r.uniform(-0.07, 0.07)
            m0, m1 = mix(A[0], B[0], 0.45) + w, mix(A[1], B[1], 0.45) + w
            pieces = [[P[i], A[0], m0, B[0], P[(i + 3) % 4]], [A[1], P[(i + 1) % 4], P[(i + 2) % 4], B[1], m1]]
    for n, p in enumerate(pieces):
        dz = z + r.uniform(-0.010, 0.010) - 0.014 * n
        tx, ty = r.uniform(-0.008, 0.008), r.uniform(-0.008, 0.008)
        if even:
            dz, tx, ty = z, 0.0, 0.0
        o = p[0]
        h = lambda v: dz + (v.x - o.x) * tx + (v.y - o.y) * ty      # noqa: E731,B023
        k.poly([(v.x, v.y, h(v)) for v in p], st)
        for a, b in zip(p, p[1:] + p[:1]) if k.lod < 2 else ():
            k.poly([(a.x, a.y, dz - thick), (b.x, b.y, dz - thick), (b.x, b.y, h(b)), (a.x, a.y, h(a))], st)
        if k.lod == 0 and k.tufts is not None:                              # dry grass in the joints
            for a, b in zip(p, p[1:] + p[:1]):
                if r.random() < 0.16:
                    v = k.m @ Vector((*mix(a, b, r.random()), z))
                    k.tufts.append([round(c, 2) for c in (*v, r.random(), 0.0, 0.0, 1.0)])


def pavement(k, x0, x1, y0, y1, z, n, m, st=PAVE, wreck=0.35, thick=0.10, level=0.0):
    """level: slabs nearer than this to the middle are whole and lie even (something is painted on them)"""
    for i in range(n):
        for j in range(m):
            a, b, c, d = x0 + (x1 - x0) * i / n + 0.012, x0 + (x1 - x0) * (i + 1) / n - 0.012, y0 + (y1 - y0) * j / m + 0.012, y0 + (y1 - y0) * (j + 1) / m - 0.012
            even = a < level and b > -level and c < level and d > -level
            slab(k, [(a, c), (b, c), (b, d), (a, d)], z, st, thick, 0.0 if even else wreck, even)


def surround(k, x0, x1, y0, y1, w=1.7, drain=None, z=0.022):
    """ground round a house: a trodden, splashed ring of dark earth; drain: gaps (from, to) in the gutter of concrete along the front"""
    if k.lod == 2:
        return
    k.quiet += 1
    o = w * 0.36
    c = 0.5
    P = [(x0 - o + c, y0 - o), (x1 + o - c, y0 - o), (x1 + o, y0 - o + c), (x1 + o, y1 + o - c), (x1 + o - c, y1 + o), (x0 - o + c, y1 + o), (x0 - o, y1 + o - c), (x0 - o, y0 - o + c), (x0 - o + c, y0 - o)]
    k.strip(P, w, 2, z, w * 0.36)
    if drain is not None and k.lod == 0:
        D = St("concrete", (0.20, 0.195, 0.175), dirt=False)
        ys = [y0 + 0.3] + [v for g in drain for v in g] + [y1 - 0.3]
        for a, b in zip(ys[::2], ys[1::2]):
            n = max(1, round((b - a) / 1.0))
            for i in range(n):
                u, v = a + (b - a) * i / n + 0.008, a + (b - a) * (i + 1) / n - 0.008
                d = k.rnd.uniform(-0.008, 0.008)
                for p, q in ((x1 + 1.32 + d, x1 + 1.42 + d), (x1 + 1.66 + d, x1 + 1.76 + d)):
                    k.box(p, q, u, v, -0.1, 0.055 + d, D)
                if i % 4 == 3 or i in (0, n - 1):                              # iron grating
                    for j in range(7):
                        t = u + (v - u) * (j + 0.5) / 7
                        k.box(x1 + 1.41 + d, x1 + 1.67 + d, t - 0.025, t + 0.025, 0.03, 0.048, St("smooth", (0.10, 0.075, 0.055), dirt=False))
            k.poly([(x1 + 1.40, a, 0.026), (x1 + 1.68, a, 0.026), (x1 + 1.68, b, 0.026), (x1 + 1.40, b, 0.026)], St("smooth", (0.075, 0.060, 0.042), dirt=False))
    k.quiet -= 1


def bank(k, P, w=1.2, h=0.16, z0=0.0, gaps=(), step=1.3, kind=4, seed=0.0):
    """soil and drifted sand against a wall or slab: P = closed outline, anticlockwise; it runs out in a ragged edge. gaps: (x, y, radius) that stay free"""
    if k.lod == 2:
        return
    k.quiet += 1
    step = step if k.lod == 0 else step * 2.5
    pts = []
    n = len(P)
    for i in range(n):
        a, b, c = Vector(P[i - 1]), Vector(P[i]), Vector(P[(i + 1) % n])
        out = lambda d: Vector((d.y, -d.x)).normalized()      # noqa: E731
        m = out(b - a) + out(c - b)
        pts.append((b, m / max(0.5, m.length_squared / 2)))
        L = (c - b).length
        for j in range(1, max(1, round(L / step))):
            pts.append((b.lerp(c, j / max(1, round(L / step))), out(c - b)))
    rows = []
    for p, o in pts:
        q = k.m @ Vector((p.x, p.y, 0))
        u = 0.5 + 0.28 * math.sin(0.83 * q.x + 1.31 * q.y + seed) + 0.22 * math.sin(2.1 * q.y - 1.7 * q.x + 2.0 * seed)
        g = min([1.0] + [max(0.0, min(1.0, (math.hypot(p.x - x, p.y - y) - r) / 0.8)) for x, y, r in gaps])
        hh, ww = h * (0.25 + 1.0 * u) * g, w * (0.65 + 0.8 * u)
        rows.append([(p + o * d, z0 + z, a) for d, z, a in ((-0.03, hh + 0.028, g), (0.32 * ww, 0.42 * hh + 0.028, g), (0.68 * ww, 0.12 * hh + 0.028, 0.55 * g), (ww, 0.026, 0.0))])
    for A, B in zip(rows, rows[1:] + rows[:1]):
        for i in range(3):
            q = [A[i], A[i + 1], B[i + 1], B[i]]
            if max(t[2] for t in q) > 0.0:
                k.yard([tuple(t[0]) for t in q], [t[2] for t in q], kind, [t[1] for t in q])
    k.quiet -= 1


def dust(k, P, z, w=0.10, soft=0.45, closed=True, kind=4):
    """sand blown over the edge of a slab"""
    if k.lod < 2:
        k.quiet += 1
        k.strip(P + P[:1] if closed else P, w + soft, kind, z, soft / 2)
        k.quiet -= 1


def patches(k, x0, x1, y0, y1, ze, zr, over, n, cols, seed=1, axis="y"):
    """sheets of a gable roof (ridge along y) that were replaced: another colour, some rusty; roof as in K.gable"""
    if k.lod == 2:
        return
    import random
    r = random.Random(seed)
    k.quiet += 1
    half, xm = (x1 - x0) / 2, (x0 + x1) / 2
    s_ = (zr - ze) / half
    L = half + over
    for i in range(n):
        sd = r.choice((-1, 1))
        w, a = r.choice((0.95, 0.95, 1.9, 2.85)), r.uniform(y0, y1 - 2.9)
        u0 = r.choice((0.0, 0.0, 0.33, 0.5)) * L
        u1 = r.choice((L, L, L * 0.66)) if u0 < L * 0.5 else L
        c = r.choice(cols)
        z = lambda u: zr + 0.045 - s_ * u      # noqa: E731
        q = [(xm + sd * u0, a, z(u0)), (xm + sd * u1, a, z(u1)), (xm + sd * u1, a + w, z(u1)), (xm + sd * u0, a + w, z(u0))]
        k.poly(q if sd > 0 else q[::-1], St("corr", c), [(a, u0), (a, u1), (a + w, u1), (a + w, u0)] if False else None)
    k.quiet -= 1


RUSTY = St("corr", (0.30, 0.135, 0.070))
ZINC = St("corr", (0.36, 0.37, 0.36))
REDR = St("corr", (0.33, 0.085, 0.050))
OLD = [(0.27, 0.125, 0.065), (0.30, 0.31, 0.29), (0.20, 0.19, 0.12), (0.085, 0.10, 0.06), (0.21, 0.10, 0.055)]


# ------------------------------------------------------------------ camp ---
def barrack_(k, roof, seed, annex):
    """long hut, door in the middle of the front and at both ends"""
    x0, x1, y0, y1, ze = -4.5, 4.5, -15.0, 15.0, 3.3
    k.eave = ze
    k.box(x0 - 0.25, x1 + 0.25, y0 - 0.25, y1 + 0.25, -0.8, 0.22, CON2)
    W = [win(u) for u in (2.0, 5.0, 8.0, 11.0, 19.0, 22.0, 25.0, 28.0)]
    door = dict(u=15.0, z=0.25, w=1.7, h=2.25, kind="door", leaf=OLIVE)
    k.body(x0, x1, y0, y1, 0.2, ze, SAND, {"x+": W + [door], "x-": [win(u) for u in range(2, 30, 3)], "y+": [dict(u=4.5, z=0.25, w=1.1, h=2.15, kind="door", leaf=OLIVE)], "y-": [win(2.2), win(6.8)]}, trim=OLIVE2, reveal=0.12)
    dado(k, x0, x1, y0, y1, 0.22, 0.95, [(-1.0, 1.0)])
    k.gable(x0, x1, y0, y1, ze, 5.3, roof, SAND, 0.75, 0.6, 0.06, "y", OLIVE2)
    patches(k, x0, x1, y0, y1, ze, 5.3, 0.75, 9, OLD, seed)
    fittings(k, x0, x1, y0, y1, ze, [(0.0, 1.7, 0.25, 2.25)])
    surround(k, x0 - 0.25, x1 + 0.25, y0 - 0.25, y1 + 0.25, 1.9, [(-2.2, 2.2)])
    bank(k, [(x1 + 0.25, y0 - 0.25), (x1 + 0.25, y1 + 0.25), (x0 - 0.25, y1 + 0.25), (x0 - 0.25, y0 - 0.25)], 1.25, 0.17, 0, [(x1 + 0.3, 0, 2.2), (0, y1 + 0.3, 0.9)], seed=seed)
    if annex:                                                                   # wash house at the end, with its own low roof
        lean_house(k, -2.6, 3.4, y0 - 3.6, y0 - 0.26)
    # porch with the number of the hut
    for y in (-1.6, 1.6):
        k.box(x1 + 1.55, x1 + 1.67, y - 0.06, y + 0.06, 0, 2.75, OLIVE2)
    k.lean(x1 + 0.0, x1 + 1.9, -2.0, 2.0, 3.12, 2.78, ROOFG, 0.05, OLIVE2)
    k.box(x1 + 0.25, x1 + 1.7, -1.6, 1.6, -0.3, 0.2, CON2)
    if k.lod < 2:
        for y in (-9, 0, 9):                             # roof vents
            k.cyl((0, y, 5.1), 0.22, 0.22, 0.55, METAL, 10)
            k.cyl((0, y, 5.65), 0.42, 0.05, 0.22, METAL, 10)
    if k.lod == 0:
        k.box(x1 + 0.75, x1 + 1.15, 3.0, 5.4, 0.2, 0.62, WOOD)      # bench, boots under it
        for i in range(5):
            k.box(x1 + 0.5, x1 + 0.78, 3.2 + i * 0.42, 3.31 + i * 0.42, 0.0, 0.11 if i % 2 else 0.27, BLACK)
        for y in (-13.6, 13.4):
            k.ac(x1 + 0.02, y, 2.35)
        k.beam((x1 + 0.10, -1.35, 0.25), (x1 + 0.45, -1.42, 1.7), 0.03, 0.03, WOOD)       # broom


def barrack(k): barrack_(k, ROOFG, 3, False)
def barrack_b(k): barrack_(k, RUSTY, 8, True)


def lean_house(k, x0, x1, y0, y1, h0=2.35, h1=2.95, wall=None, roof=None, door=0.30):
    """low annex against a wall at y1: block walls, a mono roof that falls to y0, door and window at +x"""
    B = wall or St("block", (0.37, 0.33, 0.26))
    R = roof or ZINC
    L = y1 - y0
    k.box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1, -0.6, 0.12, CON2)
    k.quiet += 1
    d0, d1 = y0 + L * door, y0 + L * door + 0.95
    k.wall((x1, y0), (x1, y1), 0.1, h0, B, [], 0.12, OLIVE2)
    k.wall((x0, y1), (x0, y0), 0.1, h0, B, [], 0.12, OLIVE2)
    k.wall((x0, y0), (x1, y0), 0.1, h0, B, [win(1.3, 0.9, 0.7, 1.35)] if x1 - x0 > 3 else [], 0.12, OLIVE2)
    for x, s in ((x1, 1), (x0, -1)):
        q = [(x, y0, h0), (x, y1, h0), (x, y1, h1)]
        k.poly(q if s > 0 else q[::-1], B)
    k.box(x1 - 0.02, x1 + 0.03, d0, d1, 0.12, 2.12, OLIVE, bottom=True)
    if k.lod < 2:
        k.box(x1 + 0.02, x1 + 0.045, d0 + 0.08, d1 - 0.08, 1.3, 1.9, DARKM)
        k.box(x1 + 0.03, x1 + 0.09, d0 + 0.06, d0 + 0.10, 1.05, 1.20, METAL, bottom=True)
        for i in range(4):                                                          # stones that hold the sheets down
            k.box(x0 + 0.3 + i * (x1 - x0 - 0.8) / 3, x0 + 0.62 + i * (x1 - x0 - 0.8) / 3, y0 - 0.02, y0 + 0.2, h0 + 0.09, h0 + 0.24, CON3)
    k.quiet -= 1
    k.quiet += 1
    q = [(x0 - 0.3, y0 - 0.45, h0 - 0.02), (x1 + 0.45, y0 - 0.45, h0 - 0.02), (x1 + 0.45, y1, h1 + 0.06), (x0 - 0.3, y1, h1 + 0.06)]
    k.sheet(q, 0.05, R, under=WOOD)
    k.quiet -= 1
    k.block(x0, x1, y0, y1, 0, h1)
    bank(k, [(x1 + 0.12, y0 - 0.12), (x1 + 0.12, y1), (x0 - 0.12, y1), (x0 - 0.12, y0 - 0.12)], 0.9, 0.13, 0, [(x1 + 0.12, (d0 + d1) / 2, 0.6), ((x0 + x1) / 2, y1, (x1 - x0) / 2 - 0.2)], seed=x0)


def annex(k):
    """little house of blocks that leans on another one: 6 x 3.6 m, its high side at y = 0"""
    lean_house(k, -3.0, 3.0, -3.6, 0.0, roof=RUSTY)
    if k.lod < 2:
        k.cyl((-1.8, -2.4, 2.4), 0.09, 0.09, 1.7, ZN, 8)
        k.cyl((-1.8, -2.4, 4.1), 0.18, 0.03, 0.14, ZN, 8)


def lean_to(k):
    """open lean-to roof on posts, 9 x 4 m, its high side at y = 0: shelves with pipes and boards, a rusty sheet over it"""
    k.box(-4.5, 4.5, -4.0, 0.0, -0.5, 0.035, CON3)
    k.quiet += 1
    for x in (-4.3, 0, 4.3):
        k.box(x - 0.07, x + 0.07, -3.85, -3.71, 0, 2.35, OLIVE2)
        k.beam((x, -3.8, 2.38), (x, 0, 2.98), 0.09, 0.14, OLIVE2)
    k.sheet([(-4.75, -4.3, 2.42), (4.75, -4.3, 2.42), (4.75, 0.0, 3.12), (-4.75, 0.0, 3.12)], 0.05, RUSTY, under=RUSTY)
    if k.lod < 2:
        r = k.rnd
        for i, (z, st) in enumerate(((0.5, METAL), (1.05, WOOD), (1.6, METAL))):          # rack for long goods along the back
            for x in (-3.8, -2.2, -0.6):
                k.box(x - 0.03, x + 0.03, -1.0, -0.15, z - 0.06, z, OLIVE2, bottom=True)
            for j in range(6):
                y, a, b = -0.92 + 0.13 * j, -4.2 + r.uniform(0, 0.4), -0.2 + r.uniform(-0.5, 0.2)
                if st is WOOD:
                    k.box(a, b, y, y + 0.115, z, z + 0.05 + 0.05 * (j % 2), St("k_boards" if False else "wood", (0.40, 0.29, 0.17)), bottom=True)
                else:
                    k.cyl((a, y + 0.05, z + 0.055), 0.05, 0.05, b - a, (ZN, RUST, STEEL)[(i + j) % 3], 7, axis="x", bottom=True)
        for x in (-3.8, -2.2, -0.6):
            for y in (-1.0, -0.2):
                k.box(x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0, 1.75, OLIVE2)
        k.box(1.2, 4.0, -0.95, -0.2, 0.82, 0.88, St("wood", (0.33, 0.24, 0.14)), bottom=True)          # bench
        for x in (1.3, 3.85):
            k.box(x - 0.04, x + 0.04, -0.9, -0.25, 0, 0.82, OLIVE2)
        k.box(1.7, 2.15, -0.75, -0.40, 0.88, 1.12, REDL)
        k.box(2.9, 3.5, -0.8, -0.45, 0.88, 1.02, GREY)
        for i in range(3):                                                                    # sheets that lean on the last post
            k.beam((2.0 + 0.7 * i, -3.72 + 0.03 * i, 0.03), (2.0 + 0.7 * i, -3.55, 1.7), 0.9, 0.03, (SHEETG, RUSTY, ZINC)[i], up=(0, 1, 0))
    k.quiet -= 1
    k.block(-4.4, 4.2, -1.05, 0.0, 0, 1.8)
    for x in (-4.3, 0, 4.3):
        k.block(x - 0.1, x + 0.1, -3.9, -3.7, 0, 2.4)
    bank(k, [(4.5, -4.0), (4.5, 0.0), (-4.5, 0.0), (-4.5, -4.0)], 0.9, 0.05, 0.0, seed=2)


def tank_stand(k):
    """water or diesel tank on a frame of angle steel, ladder, valve, a drum below that catches the drops"""
    T = St("smooth", (0.42, 0.40, 0.33))
    n = 20 if k.lod == 0 else 12 if k.lod == 1 else 8
    k.box(-1.9, 1.9, -1.2, 1.2, -0.5, 0.06, CON3)
    k.quiet += 1
    for x in (-1.3, 1.3):
        for y in (-0.85, 0.85):
            k.box(x - 0.06, x + 0.06, y - 0.06, y + 0.06, 0, 2.2, OLIVE2)
        k.box(x - 0.08, x + 0.08, -0.95, 0.95, 2.1, 2.25, OLIVE2, bottom=True)
        if k.lod < 2:
            k.beam((x, -0.85, 0.15), (x, 0.85, 2.05), 0.05, 0.05, OLIVE2)
    if k.lod < 2:
        for s in (-1, 1):
            k.beam((-1.3, s * 0.85, 0.15), (1.3, s * 0.85, 2.05), 0.05, 0.05, OLIVE2)
    ring_ = lambda x, r: [(x, r * math.cos(2 * math.pi * i / n), 3.12 + r * math.sin(2 * math.pi * i / n)) for i in range(n)]      # noqa: E731
    k.loft([ring_(-2.0, 0.45), ring_(-1.9, 0.75), ring_(-1.7, 0.92), ring_(1.7, 0.92), ring_(1.9, 0.75), ring_(2.0, 0.45)], T, ends=(True, True))
    if k.lod < 2:
        for x in (-1.3, 1.3):
            k.cyl((x - 0.05, 0, 3.12), 0.935, 0.935, 0.10, RUST, n, axis="x", cap=False)
        k.cyl((0.4, 0, 4.0), 0.24, 0.24, 0.16, T, 12)
        k.pipe([(1.6, 0, 2.25), (1.6, 0, 0.9), (1.95, 0, 0.9), (1.95, 0, 0.72)], 0.035, METAL, 6)
        k.cyl((1.72, -0.03, 1.15), 0.09, 0.09, 0.05, REDL, 10, axis="y", bottom=True)
        for s in (-0.18, 0.18):                                                                # ladder
            k.beam((-1.95 - 0.25, s, 0.05), (-1.75, s, 4.0), 0.035, 0.035, METAL)
        for i in range(10):
            t = (i + 0.5) / 10
            k.beam((-2.2 + 0.45 * t, -0.18, 0.05 + 3.95 * t), (-2.2 + 0.45 * t, 0.18, 0.05 + 3.95 * t), 0.022, 0.022, METAL)
        k.cyl((1.95, 0, 0.06), 0.24, 0.24, 0.5, RUST, 14, cap=False)
        k.cyl((1.95, 0, 0.50), 0.238, 0.238, 0.03, BLACK, 14)
    k.quiet -= 1
    k.plate("fuel", (0, 0.945, 3.1), (-1, 0, 0), (0, 0, 1), w=1.3) if k.lod < 2 else None
    k.block(-1.9, 1.9, -1.0, 1.0, 0, 4.0)
    bank(k, [(1.9, -1.2), (1.9, 1.2), (-1.9, 1.2), (-1.9, -1.2)], 0.8, 0.07, 0, seed=4)


def reels(k):
    """three cable drums of wood, one of them lies and serves as a table, a coil of hose"""
    W_ = St("wood", (0.40, 0.30, 0.18))
    def one(r, w, cable):
        n = (20, 36, 52)[k.lod]                                                                # cyl() takes most of them away again on the far steps
        for s in (-1, 1):
            k.cyl((0, s * w / 2 - (0.05 if s < 0 else 0), 0), r, r, 0.05, W_, n, axis="y", bottom=True)
            if k.lod == 0:
                k.cyl((0, s * (w / 2 + 0.035) - 0.02, 0), 0.10, 0.10, 0.04, RUST, 10, axis="y", bottom=True)
                for i in range(6):
                    a = math.pi / 3 * i
                    k.ball((r * 0.62 * math.cos(a), s * (w / 2 + 0.05), r * 0.62 * math.sin(a)), 0.022, METAL, n=5)
        k.cyl((0, -w / 2 + 0.04, 0), r * 0.70 if cable else r * 0.36, r * 0.70 if cable else r * 0.36, w - 0.08, cable or W_, n, axis="y", cap=False)
    k.quiet += 1
    for x, y, yaw, r, w, c in ((0, 0, 8, 0.85, 0.95, BLACK), (0.35, 1.45, -6, 0.62, 0.75, St("smooth", (0.30, 0.10, 0.03)))):
        k.push(x, y, r - 0.02, yaw)
        one(r, w, c)
        k.pop()
    k.push(1.75, 0.3, 0.38, 20)
    k.cyl((0, 0, -0.38), 0.58, 0.58, 0.05, W_, (18, 32, 44)[k.lod], bottom=True)
    k.cyl((0, 0, -0.33), 0.24, 0.24, 0.66, W_, 12 if k.lod < 2 else 6, cap=False)
    k.cyl((0, 0, 0.33), 0.58, 0.58, 0.05, W_, (18, 32, 44)[k.lod], bottom=True)
    if k.lod == 0:
        k.cyl((0.2, 0.1, 0.38), 0.04, 0.045, 0.10, REDL, 10)
    k.pop()
    if k.lod < 2:
        for i in range(4):
            q = 0.34 - 0.02 * i
            k.pipe([(1.3 + q * math.cos(t), 1.75 + q * math.sin(t), 0.035 + 0.055 * i) for t in [2 * math.pi * j / 14 for j in range(15)]], 0.03, BLACK, 5)
        for x_, y_ in ((0.62, -0.42), (0.62, 0.42)):                                          # wedges
            k.box(x_ - 0.12, x_ + 0.12, y_ - 0.05, y_ + 0.05, 0, 0.12, W_)
    k.quiet -= 1
    k.block(-0.8, 0.85, -0.5, 1.85, 0, 1.6)
    k.block(1.2, 2.3, -0.25, 0.85, 0, 0.76)


def sheet_fence(k):
    """5 m of fence along y, made of old roofing sheets in several colours on posts; the smooth side looks to +x"""
    k.quiet += 1
    r = k.rnd
    for y in (-2.46, 0.0, 2.46):
        k.box(-0.13, -0.03, y - 0.05, y + 0.05, -0.4, 2.12, OLIVE2)
    for z in (0.45, 1.75):
        k.box(-0.10, -0.03, -2.5, 2.5, z, z + 0.06, OLIVE2, bottom=True)
    n = 6 if k.lod < 2 else 3
    for i in range(n):
        a, b = -2.5 + 5.0 * i / n, -2.5 + 5.0 * (i + 1) / n + 0.03
        h, o = 2.02 + r.uniform(-0.10, 0.12), 0.004 * (i % 2)
        c = St("corr", ((0.115, 0.135, 0.075), (0.27, 0.125, 0.065), (0.30, 0.31, 0.29), (0.20, 0.22, 0.13), (0.11, 0.17, 0.20), (0.30, 0.17, 0.09))[(i * 5 + 2) % 6])
        k.poly([(o, a, 0.03), (o, b, 0.03), (o, b, h), (o, a, h)], c)
        k.poly([(o - 0.02, a, 0.03), (o - 0.02, b, 0.03), (o - 0.02, b, h), (o - 0.02, a, h)][::-1], c)
    k.quiet -= 1
    k.block(-0.12, 0.05, -2.5, 2.5, 0, 2.1)
    bank(k, [(0.06, -2.5), (0.06, 2.5), (-0.14, 2.5), (-0.14, -2.5)], 0.65, 0.16, 0, seed=1)


def mess(k):
    x0, x1, y0, y1, ze = -7.0, 7.0, -12.0, 12.0, 3.9
    k.eave = ze
    k.box(x0 - 0.3, x1 + 0.3, y0 - 0.3, y1 + 0.3, -0.8, 0.25, CON2)
    big = [win(u, 2.4, 1.5, 1.0) for u in (3.0, 6.6, 17.4, 21.0)]
    k.body(x0, x1, y0, y1, 0.22, ze, SAND, {"x+": big + [dict(u=12.0, z=0.28, w=2.4, h=2.4, kind="door", leaf=OLIVE)], "x-": [win(4), win(8), dict(u=13, z=0.28, w=1.2, h=2.2, kind="door", leaf=OLIVE), win(18)], "y+": [win(3), win(7), win(11)], "y-": [win(3), win(7), win(11)]}, trim=OLIVE2, reveal=0.12)
    dado(k, x0, x1, y0, y1, 0.25, 0.95, [(-1.4, 1.4)])
    k.gable(x0, x1, y0, y1, ze, 6.6, REDR, SAND, 0.8, 0.7, 0.06, "y", OLIVE2)
    patches(k, x0, x1, y0, y1, ze, 6.6, 0.8, 7, [(0.25, 0.07, 0.045), (0.36, 0.15, 0.08), (0.30, 0.29, 0.26), (0.28, 0.06, 0.04)], 5)
    fittings(k, x0, x1, y0, y1, ze, [(0.0, 2.4, 0.28, 2.4)])
    surround(k, x0 - 0.3, x1 + 0.3, y0 - 0.3, y1 + 0.3, 2.1, [(-4.9, 4.9)])
    bank(k, [(x1 + 0.3, y0 - 0.3), (x1 + 0.3, y1 + 0.3), (x0 - 0.3, y1 + 0.3), (x0 - 0.3, y0 - 0.3)], 1.3, 0.2, 0, [(x1 + 0.3, 0, 4.6), (x0 - 0.3, -1.0, 1.0)], seed=6)
    k.plate("canteen", (x1 + 2.35, 0, 3.05), *F3, w=3.2)
    for y in (-3.9, 3.9):                                # awning over the front
        k.box(x1 + 2.6, x1 + 2.72, y - 0.06, y + 0.06, 0, 2.7, OLIVE2)
    k.lean(x1, x1 + 3.0, -4.3, 4.3, 3.05, 2.75, ROOFG, 0.05, OLIVE2)
    for y, h in ((-8.0, 1.9), (-6.6, 1.3)):              # kitchen flues
        k.cyl((-3.2, y, 5.0), 0.28, 0.28, 1.4 + h, ZN, 10)
        k.cyl((-3.2, y, 6.4 + h), 0.45, 0.08, 0.25, ZN, 10)
    k.box(-4.8, -3.6, 4.0, 6.4, 5.0, 6.7, GREY)          # extractor
    if k.lod < 2:
        for y in (-8.5, -5.0):                           # tables with benches in front
            table(k, x1 + 5.0, y)
        k.plate("menu", (x1 + 0.05, -2.4, 1.75), *F3, h=1.0)


ZN = St("smooth", (0.45, 0.47, 0.47))


@quiet
def table(k, x, y, z=0.0, L=2.2):
    k.box(x - 0.38, x + 0.38, y - L / 2, y + L / 2, z + 0.70, z + 0.75, WOOD, bottom=True)
    for s in (-1, 1):
        k.box(x + s * 0.72 - 0.14, x + s * 0.72 + 0.14, y - L / 2, y + L / 2, z + 0.40, z + 0.44, WOOD, bottom=True)
        k.box(x - 0.75, x + 0.75, y + s * L * 0.36 - 0.03, y + s * L * 0.36 + 0.03, z + 0.33, z + 0.40, WOOD)
        for t in (-1, 1):
            k.beam((x + t * 0.62, y + s * L * 0.36, z), (x + t * 0.22, y + s * L * 0.36, z + 0.70), 0.06, 0.06, WOOD)


def hq(k):
    """headquarters: two floors, flat roof with a parapet, the emblem above the door"""
    x0, x1, y0, y1, h = -6.0, 6.0, -11.0, 11.0, 7.4
    k.eave = h
    k.box(x0 - 0.4, x1 + 0.4, y0 - 0.4, y1 + 0.4, -0.9, 0.45, CON2)
    lo = [win(u, 1.4, 1.5, 1.35) for u in (2.2, 5.0, 17.0, 19.8)]
    up = [win(u, 1.4, 1.4, 4.75) for u in (2.2, 5.0, 17.0, 19.8)]
    side = [win(u, 1.4, 1.4, z) for u in (2.5, 6.0, 9.5) for z in (1.35, 4.75)]
    back = [win(u, 1.4, 1.4, z) for u in (2, 5.5, 9, 12.5, 16, 19.5) for z in (1.35, 4.75)]
    k.body(x0, x1, y0, y1, 0.45, h, SAND, {"x+": lo + up + [dict(u=11.0, z=0.5, w=2.2, h=2.6, kind="door", leaf=OLIVE)], "x-": back, "y+": side, "y-": side}, trim=OLIVE2, reveal=0.16)
    dado(k, x0, x1, y0, y1, 0.45, 1.25, [(-1.3, 1.3)])
    k.eave = None
    k.box(x0 - 0.25, x1 + 0.25, y0 - 0.25, y1 + 0.25, h, h + 0.28, CON2, bottom=True)
    for a, b, c, d in ((x0 - 0.1, x0 + 0.15, y0 - 0.1, y1 + 0.1), (x1 - 0.15, x1 + 0.1, y0 - 0.1, y1 + 0.1), (x0, x1, y0 - 0.1, y0 + 0.15), (x0, x1, y1 - 0.15, y1 + 0.1)):
        k.box(a, b, c, d, h + 0.25, h + 0.95, SAND)
    k.box(x1 - 0.1, x1 + 0.35, -2.6, 2.6, 0.45, 8.9, SAND.but(col=(0.40, 0.32, 0.20)), skip="") if k.lod == 2 else None
    if k.lod < 2:                                        # tower-like middle with the emblem
        for s in (-1, 1):
            k.box(x1 - 0.1, x1 + 0.4, s * 2.05 - 0.55, s * 2.05 + 0.55, 0.45, 9.1, SAND.but(col=(0.40, 0.32, 0.20)))
        k.box(x1 - 0.1, x1 + 0.4, -1.5, 1.5, 3.5, 9.1, SAND.but(col=(0.40, 0.32, 0.20)), bottom=True)
        k.box(x1 - 0.2, x1 + 0.5, -2.7, 2.7, 9.1, 9.35, CON2, bottom=True)
    k.print_("emblem", (x1 + 0.415, 0, 6.6), *F3, w=3.0)
    k.plate("hq", (x1 + 0.46, 0, 4.35), *F3, w=2.8)
    surround(k, x0 - 0.4, x1 + 0.4, y0 - 0.4, y1 + 0.4, 2.1)
    bank(k, [(x1 + 0.4, y0 - 0.4), (x1 + 0.4, y1 + 0.4), (x0 - 0.4, y1 + 0.4), (x0 - 0.4, y0 - 0.4)], 1.3, 0.28, 0, [(x1 + 0.4, 0, 3.0)], seed=9)
    # wing with the signals office, one floor, a terrace on its roof; stair house and water tank on the main roof
    a0, a1, b0, b1, q = -5.4, 3.2, -18.6, -11.0, 3.7
    k.box(a0 - 0.3, a1 + 0.3, b0 - 0.3, b1, -0.9, 0.40, CON2)
    PL = St("plaster", (0.42, 0.36, 0.25))
    k.body(a0, a1, b0, b1, 0.4, q, PL, {"x+": [win(1.6, 1.4, 1.35, 1.35), win(3.8, 1.4, 1.35, 1.35), win(6.0, 1.4, 1.35, 1.35)], "x-": [win(1.7, 1.1, 1.2, 1.4), win(5.8, 1.1, 1.2, 1.4)], "y-": [win(1.9, 1.4, 1.35, 1.35), dict(u=4.3, z=0.42, w=1.0, h=2.1, kind="door", leaf=OLIVE), win(6.7, 1.4, 1.35, 1.35)]}, trim=OLIVE2, reveal=0.16)
    k.box(a0 - 0.2, a1 + 0.2, b0 - 0.2, b1, q, q + 0.2, CON2, bottom=True)
    if k.lod < 2:
        k.rail((a1 + 0.05, b1), (a1 + 0.05, b0 - 0.05), q + 0.2, OLIVE2, gap=1.0)
        k.rail((a1 + 0.05, b0 - 0.05), (a0 - 0.05, b0 - 0.05), q + 0.2, OLIVE2, gap=1.0)
        k.rail((a0 - 0.05, b0 - 0.05), (a0 - 0.05, b1), q + 0.2, OLIVE2, gap=1.0)
        k.quiet += 1
        for x in (a0 + 0.8, a1 - 0.8):                                                 # sail against the sun
            k.box(x - 0.05, x + 0.05, b0 + 0.9, b0 + 1.0, q + 0.2, q + 2.5, OLIVE2)
        S_ = St("cloth", (0.44, 0.38, 0.25))
        q_ = [(a0 + 0.6, b0 + 0.8, q + 2.5), (a1 - 0.6, b0 + 0.8, q + 2.5), (a1 - 0.6, b1 - 0.02, q + 2.95), (a0 + 0.6, b1 - 0.02, q + 2.95)]
        k.poly(q_, S_)
        k.poly([(x, y, z - 0.01) for x, y, z in q_][::-1], S_)
        k.box(-1.6, -0.2, b0 + 3.0, b0 + 4.6, q + 0.9, q + 0.95, WOOD, bottom=True)
        k.box(-1.2, -0.6, b0 + 3.4, b0 + 4.2, q + 0.2, q + 0.9, WOOD)
        k.pipe([(a1 + 0.05, b0 + 0.3, 0.3), (a1 + 0.05, b0 + 0.3, q)], 0.05, ZN, 6)
        k.quiet -= 1
    bank(k, [(a1 + 0.3, b0 - 0.3), (a1 + 0.3, b1), (a0 - 0.3, b1), (a0 - 0.3, b0 - 0.3)], 1.2, 0.24, 0, [(-1.1, b0 - 0.3, 0.9)], seed=3)
    k.box(-5.6, -2.2, 6.6, 10.4, h + 0.28, h + 2.75, SAND)
    k.box(-5.75, -2.05, 6.45, 10.55, h + 2.75, h + 2.93, CON2, bottom=True)
    k.quiet += 1
    k.box(-2.22, -2.18, 7.9, 8.8, h + 0.3, h + 2.35, OLIVE)
    k.cyl((2.8, 7.6, h + 0.7), 1.05, 1.05, 1.7, St("smooth", (0.40, 0.39, 0.34)), 18 if k.lod == 0 else 8)
    k.box(1.9, 3.7, 6.7, 8.5, h + 0.28, h + 0.7, OLIVE2)
    k.quiet -= 1
    k.steps(x1 + 0.4, 0, 4.6, 0.45, CON2)
    k.cyl((-3.0, 5.6, h + 0.2), 0.05, 0.03, 9.0, METAL, 6)          # aerials
    k.cyl((-3.4, 3.0, h + 0.2), 0.04, 0.02, 6.0, METAL, 6)
    if k.lod < 2:
        for z in (3.0, 5.0, 7.0):
            k.beam((-3.7, 5.6, h + z), (-2.3, 5.6, h + z), 0.03, 0.03, METAL)
        k.dish(-2.0, -5.0, h + 0.3, 20)
        k.dish(-2.0, -8.0, h + 0.3, 60)
        k.box(-4.6, -3.2, -3.0, -0.6, h + 0.28, h + 1.7, GREY)
        for s in (-1, 1):                                # sandbags beside the door
            bags(k, x1 + 1.5, s * 3.9, 2.4, 1.0, yaw=90)


@quiet
def bags(k, x, y, L, h, yaw=0.0, z=0.0, seed=0):
    """wall of sandbags along its own x axis"""
    k.push(x, y, z, yaw)
    k.quiet -= 1
    k.block(-L / 2, L / 2, -0.26, 0.26, 0, h)
    k.quiet += 1
    if not k.inside:                                       # the bags themselves are scans, placed by fort_buildings.py from fort.json
        o, d = k.m @ Vector((0, 0, 0)), k.m.to_3x3() @ Vector((1, 0, 0))
        k.bags.append([round(v, 3) for v in (*o, math.degrees(math.atan2(d.y, d.x)), L, h)])
        k.pop()
        return
    if k.lod:
        k.poly([(-L / 2, -0.33, 0), (L / 2, -0.33, 0), (L / 2, -0.24, h), (-L / 2, -0.24, h)], BAG)
        k.poly([(L / 2, 0.33, 0), (-L / 2, 0.33, 0), (-L / 2, 0.24, h), (L / 2, 0.24, h)], BAG)
        k.poly([(-L / 2, -0.24, h), (L / 2, -0.24, h), (L / 2, 0.24, h), (-L / 2, 0.24, h)], BAG)
        for s in (-1, 1):
            p = [(s * L / 2, -0.33, 0), (s * L / 2, 0.33, 0), (s * L / 2, 0.24, h), (s * L / 2, -0.24, h)]
            k.poly(p if s > 0 else p[::-1], BAG)
    else:
        rows, r = max(1, round(h / 0.19)), k.rnd
        for i in range(rows):
            n = max(1, round(L / 0.52))
            for q in range(n):
                g = r.uniform(0.82, 1.14)
                cx = -L / 2 + (q + 0.5 + (0.32 if i % 2 else 0) - 0.16) * L / n
                bag(k, cx, r.uniform(-0.02, 0.02), i * 0.19, 0.60, 0.62 - 0.02 * i, 0.215, BAG.but(col=tuple(c * g for c in BAG.col)), r.uniform(-4, 4))
    k.pop()


@quiet
def bag(k, x, y, z, L, W, H, st, yaw=0.0):
    k.push(x, y, z, yaw)
    R = []
    for u, s in ((-0.5, 0.12), (-0.46, 0.60), (-0.34, 0.93), (0.0, 1.0), (0.34, 0.93), (0.46, 0.60), (0.5, 0.12)):
        R.append([(u * L, -W / 2 * s, H * 0.42), (u * L, -W * 0.36 * s, H * (0.5 - 0.46 * s)), (u * L, W * 0.36 * s, H * (0.5 - 0.46 * s)), (u * L, W / 2 * s, H * 0.42), (u * L, W * 0.34 * s, H * (0.5 + 0.5 * s)), (u * L, -W * 0.34 * s, H * (0.5 + 0.5 * s))])
    k.loft(R, st, ends=(True, True))
    k.pop()


def sandbags(k):
    """4 m of wall, 1.1 m high"""
    k.quiet += 1
    k.box(-0.27, 0.27, -2.0, 2.0, -0.3, 0.015, BAG)            # trodden sand below the scans
    k.quiet -= 1
    bags(k, 0, 0, 4.0, 1.12, 90)


def guardhouse(k):
    x0, x1, y0, y1 = -1.5, 1.5, -1.9, 1.9
    k.eave = 2.7
    k.box(x0 - 0.2, x1 + 0.2, y0 - 0.2, y1 + 0.2, -1.5, 0.15, CON2)          # deep enough for the slope at the harbour
    w = [win(1.0, 1.3, 1.1, 1.15)]
    k.body(x0, x1, y0, y1, 0.12, 2.7, SAND, {"x+": [win(1.0, 1.2, 1.1, 1.15), dict(u=2.8, z=0.16, w=1.0, h=2.1, kind="door", leaf=OLIVE)], "y+": w, "y-": w}, trim=OLIVE2, reveal=0.1)
    k.eave = None
    k.box(x0 - 0.5, x1 + 0.8, y0 - 0.5, y1 + 0.5, 2.7, 2.88, OLIVE, bottom=True)
    k.plate("guard", (x1 + 0.03, -0.9, 2.45), *F3, w=1.1)
    bags(k, x1 + 1.1, -1.3, 2.4, 0.95, 90)
    if k.lod < 2:
        k.cyl((x0 + 0.4, 0.6, 2.85), 0.03, 0.02, 3.2, METAL, 5)
        k.box(x0 + 0.2, x0 + 0.8, -1.0, -0.4, 2.88, 3.1, GREY)


def barrier_post(k):
    k.box(-0.35, 0.35, -0.35, 0.35, -0.5, 0.12, CON2)
    k.box(-0.18, 0.18, -0.16, 0.16, 0.12, 1.02, OCH)
    """origin = foot with the pivot, the rest stands 7.8 m away along +x, across both lanes"""
    k.box(7.62, 7.98, -0.25, 0.25, -0.5, 0.1, CON2)
    k.box(7.75, 7.85, -0.05, 0.05, 0.1, 0.86, OCH)
    if k.lod < 2:
        for y in (-0.08, 0.08):                                             # fork that takes the arm
            k.beam((7.80, y * 0.6, 0.84), (7.80, y, 0.99), 0.05, 0.02, DARKM)


def halt_sign(k):
    """HALT board on two posts, faces +x"""
    k.plate("halt", (0.03, 0, 1.55), *F3, w=1.5)
    k.plate("danger", (-0.09, 0, 1.55), (0, -1, 0), (0, 0, 1), w=1.5)                     # who leaves reads it from behind
    for y in (-0.6, 0.6):
        k.box(-0.06, 0.0, y - 0.03, y + 0.03, -0.3, 1.86, METAL)
    k.block(-0.06, 0.04, -0.75, 0.75, 0, 1.9)


def guard_seat(k):
    """folding chair and a small table with a thermos flask, a mug and a game of patience; the guard looks to +x"""
    k.block(-0.3, 0.3, -0.95, 0.95, 0, 0.7)
    k.quiet += 1
    T = St("f_canvas", (0.12, 0.15, 0.08), dirt=False)
    for y in (-0.72, -0.24):                                                 # chair, on the right
        k.pipe([(0.20, y, 0.0), (-0.20, y, 0.45), (-0.30, y, 0.88)], 0.013, METAL, 6)
        k.pipe([(-0.22, y, 0.0), (0.20, y, 0.45)], 0.013, METAL, 6)
    k.box(-0.20, 0.22, -0.72, -0.24, 0.44, 0.465, T, bottom=True)
    k.beam((-0.245, -0.48, 0.60), (-0.30, -0.48, 0.88), 0.48, 0.02, T)
    for x in (-0.24, 0.24):                                                  # table
        for y in (0.26, 0.84):
            k.box(x - 0.018, x + 0.018, y - 0.018, y + 0.018, 0, 0.62, WOOD)
    k.box(-0.30, 0.30, 0.20, 0.90, 0.62, 0.65, WOOD, bottom=True)
    k.lathe((-0.12, 0.76, 0.65), [(0.045, 0), (0.047, 0.02), (0.047, 0.20), (0.034, 0.23), (0.034, 0.29), (0, 0.295)], St("f_steel", (0.30, 0.05, 0.035), dirt=False), 14)
    k.lathe((0.08, 0.80, 0.65), [(0.034, 0), (0.038, 0.08), (0.034, 0.08), (0.028, 0.01), (0, 0.01)], WHITE.but(dirt=False), 12)
    if k.lod == 0:
        for i in range(9):
            x, y = -0.20 + 0.085 * (i // 3) * 1.4, 0.28 + 0.095 * (i % 3)
            k.box(x - 0.04, x + 0.04, y - 0.028, y + 0.028, 0.65, 0.6525 + 0.001 * (i % 2), WHITE.but(dirt=False))
            k.box(x - 0.012, x + 0.012, y - 0.009, y + 0.009, 0.6535, 0.6545, REDL if i % 2 else BLACK)
    k.quiet -= 1


def tool_cart(k):
    """red chest of drawers on castors with a tray of tools on top, front to +x"""
    R_ = St("f_steel", (0.42, 0.035, 0.022), dirt=False)
    k.block(-0.26, 0.26, -0.42, 0.42, 0, 1.0)
    k.quiet += 1
    k.box(-0.24, 0.24, -0.38, 0.38, 0.14, 0.94, R_, bottom=True)
    for y in (-0.38, 0.38):
        for x in (-0.24, 0.23):
            k.box(x, x + 0.012, *sorted((y, y * 0.94)), 0.94, 0.985, R_)
    for q in ((-0.25, 0.25, -0.39, -0.37), (-0.25, 0.25, 0.37, 0.39), (-0.25, -0.235, -0.39, 0.39), (0.235, 0.25, -0.39, 0.39)):
        k.box(*q, 0.94, 0.99, R_, bottom=True)
    if k.lod < 2:
        z = 0.17
        for h in (0.22, 0.16, 0.12, 0.10, 0.08):
            k.box(0.24, 0.252, -0.355, 0.355, z, z + h - 0.012, R_.but(col=(0.50, 0.045, 0.03)), bottom=True)
            k.box(0.252, 0.268, -0.30, 0.30, z + h - 0.035, z + h - 0.02, METAL, bottom=True)
            z += h
        for x in (-0.17, 0.17):
            for y in (-0.31, 0.31):
                k.cyl((x, y - 0.025, 0.062), 0.062, 0.062, 0.05, BLACK, 12 if k.lod == 0 else 16, axis="y", bottom=True)
                k.box(x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0.115, 0.14, DARKM, bottom=True)
        k.pipe([(-0.18, 0.38, 0.80), (-0.18, 0.47, 0.84), (0.18, 0.47, 0.84), (0.18, 0.38, 0.80)], 0.013, METAL, 6)
    else:                                                                     # castors far away: without them the chest hovers
        for x in (-0.17, 0.17):
            for y in (-0.31, 0.31):
                k.box(x - 0.05, x + 0.05, y - 0.03, y + 0.03, 0, 0.14, BLACK)
    if k.lod == 0:
        for i in range(6):                                                    # spanners, a hammer, a rag
            k.beam((-0.16, -0.30 + i * 0.06, 0.95), (-0.02 + 0.02 * i, -0.29 + i * 0.06, 0.95), 0.016, 0.008, METAL)
        k.beam((-0.12, 0.16, 0.96), (0.16, 0.12, 0.96), 0.025, 0.02, WOOD)
        k.box(0.13, 0.17, 0.06, 0.18, 0.945, 0.98, DARKM)
        k.box(-0.16, -0.02, 0.22, 0.34, 0.94, 0.965, St("cloth", (0.45, 0.38, 0.25), dirt=False))
    k.quiet -= 1


def step_ladder(k):
    """folding steps, 1.8 m, climbed from +x"""
    k.block(-0.65, 0.55, -0.3, 0.3, 0, 1.8)
    k.quiet += 1
    A_ = St("f_bare", (0.55, 0.56, 0.55), dirt=False)
    for s in (-1, 1):
        k.beam((0.55, s * 0.29, 0.0), (0.03, s * 0.21, 1.78), 0.03, 0.07, A_)
        k.beam((-0.60, s * 0.29, 0.0), (-0.05, s * 0.21, 1.74), 0.03, 0.045, A_)
        k.beam((0.28, s * 0.255, 0.90), (-0.32, s * 0.255, 0.90), 0.012, 0.02, DARKM)
    for i in range(6):
        t = (i + 1) / 7
        k.box(0.55 - 0.52 * t - 0.06, 0.55 - 0.52 * t + 0.05, -0.285 + 0.08 * t, 0.285 - 0.08 * t, 1.78 * t - 0.03, 1.78 * t, A_, bottom=True)
    k.box(-0.13, 0.12, -0.25, 0.25, 1.77, 1.80, St("f_steel", (0.50, 0.30, 0.03), dirt=False), bottom=True)
    for q in (0.35, 1.1):
        k.beam((-0.60 + 0.31 * q, -0.27, q), (-0.60 + 0.31 * q, 0.27, q), 0.03, 0.03, A_)
    k.quiet -= 1


def tray_table(k):
    """small table at the door of the canteen with a stack of trays"""
    k.block(-0.25, 0.25, -0.4, 0.4, 0, 0.75)
    k.quiet += 1
    for x in (-0.21, 0.21):
        for y in (-0.36, 0.36):
            k.box(x - 0.02, x + 0.02, y - 0.02, y + 0.02, 0, 0.72, DARKM)
    k.box(-0.25, 0.25, -0.4, 0.4, 0.72, 0.75, WOOD, bottom=True)
    for i in range(11 if k.lod == 0 else 1):
        o, h = 0.006 * ((i * 5) % 3 - 1), 0.012 if k.lod == 0 else 0.16
        k.box(-0.17 + o, 0.17 + o, -0.33 + o, 0.13 + o, 0.75 + i * 0.0145, 0.75 + i * 0.0145 + h, St("f_vinyl", ((0.30, 0.10, 0.05), (0.12, 0.17, 0.09))[i % 4 == 1], dirt=False), bottom=True)
    if k.lod == 0:
        k.lathe((0.0, 0.27, 0.75), [(0.05, 0), (0.055, 0.13), (0.05, 0.13), (0.045, 0.01), (0, 0.01)], METAL, 14)
        for i in range(7):
            a = i * 0.9
            k.beam((0.02 * math.cos(a), 0.27 + 0.02 * math.sin(a), 0.77), (0.045 * math.cos(a), 0.27 + 0.045 * math.sin(a), 0.93 + 0.01 * (i % 3)), 0.012, 0.004, METAL)
    k.quiet -= 1


def barrier_arm(k):
    """origin = pivot, arm along +x (the game turns its pitch)"""
    k.quiet += 1
    n = 10 if k.lod < 2 else 2
    for i in range(n):
        k.beam((0.2 + i * 7.6 / n, 0, 0), (0.2 + (i + 1) * 7.6 / n, 0, 0), 0.09, 0.12, REDL if i % 2 else WHITE)
    k.box(-0.9, -0.35, -0.13, 0.13, -0.22, 0.22, REDL)
    k.beam((-0.4, 0, 0), (0.2, 0, 0), 0.09, 0.12, DARKM)
    k.quiet -= 1
    k.block(0.2, 7.8, -0.06, 0.06, -0.08, 0.08)


def watchtower(k):
    """8 m high, searchlight, ladder at the back"""
    h, a = 7.0, 1.55
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.beam((sx * (a + 0.45), sy * (a + 0.45), -0.5), (sx * a * 0.92, sy * a * 0.92, h), 0.17, 0.17, OLIVE2, up=(0, 1, 0))
            k.box(sx * (a + 0.45) - 0.35, sx * (a + 0.45) + 0.35, sy * (a + 0.45) - 0.35, sy * (a + 0.45) + 0.35, -0.6, 0.12, CON2)
    if k.lod < 2:
        for z0, z1 in ((0.4, 2.6), (2.6, 4.8), (4.8, 6.9)):
            q0, q1 = a + 0.45 * (1 - z0 / h) - 0.02, a + 0.45 * (1 - z1 / h) - 0.06
            for s in (-1, 1):
                for A, B in ((((s * q0, -q0, z0), (s * q1, q1, z1))), (((s * q0, q0, z0), (s * q1, -q1, z1))), (((-q0, s * q0, z0), (q1, s * q1, z1))), (((q0, s * q0, z0), (-q1, s * q1, z1)))):
                    k.beam(A, B, 0.06, 0.07, OLIVE2)
                k.beam((s * q1, -q1, z1), (s * q1, q1, z1), 0.07, 0.08, OLIVE2)
                k.beam((-q1, s * q1, z1), (q1, s * q1, z1), 0.07, 0.08, OLIVE2)
    k.box(-2.1, 2.1, -2.1, 2.1, h, h + 0.16, WOOD, bottom=True)
    c = 1.35
    k.body(-c, c, -c, c, h + 0.16, h + 1.15, SHEETG)
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.box(sx * c - 0.06, sx * c + 0.06, sy * c - 0.06, sy * c + 0.06, h + 1.1, h + 2.3, OLIVE2)
    k.quiet += 1
    k.box(-c + 0.08, c - 0.08, -c + 0.08, c - 0.08, h + 1.0, h + 1.02, St("smooth", (0.03, 0.03, 0.025), dirt=False))
    k.quiet -= 1
    k.hip(-c, c, -c, c, h + 2.3, h + 3.1, ROOFG, 0.55, 0.05, OLIVE2, rafters=False, gutter=False)
    for s in (-1, 1):
        k.rail((-2.05, s * 2.05), (2.05, s * 2.05), h + 0.16, OLIVE2, gap=0.9)
        k.rail((s * 2.05, -2.05), (s * 2.05, 2.05), h + 0.16, OLIVE2, gap=0.9)
    if k.lod < 2:
        for s in (-0.24, 0.24):
            k.beam((-2.25, s, 0), (-2.12, s, h + 1.1), 0.05, 0.05, METAL)
        for i in range(24 if k.lod == 0 else 8):
            z = 0.3 + i * (0.29 if k.lod == 0 else 0.87)
            k.beam((-2.24 + z * 0.015, -0.24, z), (-2.24 + z * 0.015, 0.24, z), 0.03, 0.03, METAL)
        k.push(1.75, 0.9, h + 1.35, 20, 18)                          # searchlight
        k.cyl((-0.25, 0, 0), 0.30, 0.34, 0.5, STEEL, 14, axis="x")
        k.cyl((0.252, 0, 0), 0.30, 0.30, 0.01, Glow((1.0, 0.94, 0.8), 1.2), 14, axis="x")
        k.pop()
        k.beam((1.75, 0.9, h + 0.16), (1.75, 0.9, h + 1.1), 0.07, 0.07, STEEL)


def water_tower(k):
    h = 11.0
    for i in range(6):
        a = math.pi / 3 * i
        c, s = math.cos(a), math.sin(a)
        k.beam((c * 4.2, s * 4.2, -0.5), (c * 3.0, s * 3.0, h), 0.26, 0.26, STEEL, up=(s, -c, 0))
        k.box(c * 4.2 - 0.5, c * 4.2 + 0.5, s * 4.2 - 0.5, s * 4.2 + 0.5, -0.6, 0.25, CON2)
        if k.lod < 2:
            b = math.pi / 3 * (i + 1)
            c2, s2 = math.cos(b), math.sin(b)
            for z0, z1 in ((0.6, 4.0), (4.0, 7.4), (7.4, 10.8)):
                r0, r1 = 4.2 - 1.2 * z0 / h, 4.2 - 1.2 * z1 / h
                k.beam((c * r0, s * r0, z0), (c2 * r1, s2 * r1, z1), 0.05, 0.05, STEEL)
                k.beam((c2 * r0, s2 * r0, z0), (c * r1, s * r1, z1), 0.05, 0.05, STEEL)
                k.beam((c * r1, s * r1, z1), (c2 * r1, s2 * r1, z1), 0.10, 0.10, STEEL)
    T = St("smooth", (0.42, 0.44, 0.38))
    k.lathe((0, 0, h - 1.2), [(0.45, 0.0), (1.6, 0.35), (2.9, 1.0), (3.55, 1.8), (3.6, 2.2), (3.6, 5.0), (3.7, 5.05), (3.7, 5.2), (0.35, 6.6), (0.35, 6.9), (0.0, 7.0)], T, 28)
    k.cyl((0, 0, 0), 0.38, 0.38, h - 1.0, STEEL, 10)
    k.lathe((0, 0, h + 0.55), [(4.45, 0.0), (4.45, 0.08), (3.55, 0.08)], STEEL, 28)
    if k.lod < 2:
        n = 24 if k.lod == 0 else 12
        for i in range(n):
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            for z in (1.05, 0.55):
                k.beam((4.4 * math.cos(a), 4.4 * math.sin(a), h + 0.6 + z), (4.4 * math.cos(b), 4.4 * math.sin(b), h + 0.6 + z), 0.045, 0.045, STEEL)
            k.beam((4.4 * math.cos(a), 4.4 * math.sin(a), h + 0.6), (4.4 * math.cos(a), 4.4 * math.sin(a), h + 1.65), 0.045, 0.045, STEEL)
        for s in (-0.22, 0.22):
            k.beam((-4.5, s, 0.2), (-3.9, s, h + 1.6), 0.05, 0.05, METAL)
        for i in range(36 if k.lod == 0 else 10):
            z = 0.4 + i * 11.6 / (36 if k.lod == 0 else 10)
            k.beam((-4.5 + z * 0.049, -0.22, z), (-4.5 + z * 0.049, 0.22, z), 0.03, 0.03, METAL)
    N = 10                                                           # emblem painted round the tank
    for s in (0, math.pi):
        wrap(k, "emblem", 3.625, s, h + 2.45, 2.5, N)


FLAT = ("paving", "camp_ground")
NO_HULLS = FLAT + ("veg", "camp_paths", "stones")


def wrap(k, name, r, a0, z, w, n=8, c=(0, 0)):
    """print bent round an upright cylinder"""
    from fortkit import PRINTS
    import kitmesh
    u0, v0, u1, v1, asp = PRINTS[name]
    h = w / asp
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        a, b = a0 + (t0 - 0.5) * w / r, a0 + (t1 - 0.5) * w / r
        P = [(c[0] + r * math.cos(q), c[1] + r * math.sin(q), zz) for q, zz in ((a, z - h / 2), (b, z - h / 2), (b, z + h / 2), (a, z + h / 2))]
        f = kitmesh.K.poly(k, P, St("smooth", dirt=False), [(u0 + (u1 - u0) * t0, v0), (u0 + (u1 - u0) * t1, v0), (u0 + (u1 - u0) * t1, v1), (u0 + (u1 - u0) * t0, v1)], ao=1.0)
        if f:
            f.material_index = 4 if k.inside else 3


def fence_sec(k):
    """10 m of security fence along y: concrete posts bent outwards (+x), wire mesh, barbed wire and a coil of tape"""
    for i in range(4 if k.lod < 2 else 2):
        y = -5 + i * (2.5 if k.lod < 2 else 5)
        k.box(-0.07, 0.07, y - 0.07, y + 0.07, -0.5, 2.5, CON2)
        k.beam((0, y, 2.47), (0.42, y, 2.92), 0.11, 0.11, CON2)
    k.web([(0.075, -5, 0.05), (0.075, 5, 0.05), (0.075, 5, 2.45), (0.075, -5, 2.45)], "wire")
    k.quiet += 1
    if k.lod < 2:
        for t in (0.15, 0.55, 0.95):
            k.pipe([(0.42 * t, -5, 2.52 + 0.45 * t), (0.42 * t, 0, 2.50 + 0.45 * t), (0.42 * t, 5, 2.52 + 0.45 * t)], 0.008 if k.lod == 0 else 0.014, METAL, 3)
        k.pipe([(0.08, -5, 2.42), (0.08, 5, 2.42)], 0.012, METAL, 4)
        k.pipe([(0.08, -5, 0.08), (0.08, 5, 0.08)], 0.012, METAL, 4)
        if k.lod == 0:                                       # coil
            N, p = 144, []
            for i in range(N + 1):
                a = i / N * 2 * math.pi * 14
                p.append((0.30 + 0.27 * math.cos(a), -5 + 10 * i / N, 3.00 + 0.27 * math.sin(a)))
            k.pipe(p, 0.009, St("smooth", (0.42, 0.43, 0.43), dirt=False), 3)
        else:
            k.web([(0.30, -5, 2.75), (0.30, 5, 2.75), (0.30, 5, 3.25), (0.30, -5, 3.25)], "tape")
    k.quiet -= 1
    k.block(-0.06, 0.12, -5, 5, 0, 2.6)


def gate(k):
    """gateway over the road: 9 m wide, name of the garrison on top"""
    for s in (-1, 1):
        k.box(-0.45, 0.45, s * 5.3 - 0.6, s * 5.3 + 0.6, -0.8, 4.9, SAND)
        k.box(-0.55, 0.55, s * 5.3 - 0.7, s * 5.3 + 0.7, 4.9, 5.1, CON2, bottom=True)
        k.box(-0.47, 0.47, s * 5.3 - 0.62, s * 5.3 + 0.62, 0.0, 0.9, DADO.but(dirt=True))
        k.print_("emblem", (0.462, s * 5.3, 3.4), *F3, w=1.0)
        if k.lod < 2:
            k.cyl((0, s * 5.3, 5.1), 0.16, 0.16, 0.25, STEEL, 8)
            k.cyl((0, s * 5.3, 5.35), 0.17, 0.12, 0.28, Glow((1.0, 0.86, 0.6), 1.6), 8)
    k.box(-0.12, 0.12, -5.0, 5.0, 5.15, 5.3, STEEL, bottom=True)
    for s in (-1, 1):                                                       # stands with plates on the pillars
        k.box(-0.22, 0.22, *sorted((s * 4.64, s * 5.06)), 5.09, 5.15, DARKM)
        k.box(-0.09, 0.09, *sorted((s * 4.80, s * 4.98)), 5.15, 6.5, STEEL)
        k.beam((-0.40, s * 4.9, 5.10), (-0.05, s * 4.9, 6.2), 0.06, 0.06, STEEL)
    k.box(-0.12, 0.12, -5.0, 5.0, 6.35, 6.5, STEEL, bottom=True)
    k.quiet += 1
    n = 8
    for i in range(n if k.lod < 2 else 0):
        y0, y1 = -4.8 + 9.6 * i / n, -4.8 + 9.6 * (i + 1) / n
        k.beam((0, y0, 5.3 if i % 2 else 6.35), (0, y1, 6.35 if i % 2 else 5.3), 0.07, 0.07, STEEL)
    k.quiet -= 1
    k.plate("garrison", (0.16, 0, 5.85), *F3, w=5.4)
    k.plate("danger", (-0.16, 0, 5.85), (0, -1, 0), (0, 0, 1), w=3.4)


def flagpole(k):
    k.box(-0.6, 0.6, -0.6, 0.6, -0.5, 0.3, CON2)
    k.cyl((0, 0, 0.3), 0.075, 0.04, 10.5, WHITE, 8)
    k.lathe((0, 0, 10.8), [(0.0, 0), (0.10, 0.05), (0.10, 0.12), (0, 0.18)], OCH, 8)


def flag(k):
    """the emblem on cloth, hangs from its pole towards +x (origin at the pole, top)"""
    from fortkit import PRINTS
    import kitmesh
    k.quiet += 1
    n, m = (12, 6) if k.lod == 0 else (5, 2)
    W, H = 2.7, 1.8
    P = lambda s, t: (s * W * 0.96, 0.16 * s * math.sin(s * 8.5 + t * 1.3), -H + t * H - 0.18 * s * s + 0.05 * math.sin(s * 6))      # noqa: E731
    C = St("smooth", (0.60, 0.31, 0.045), dirt=False)
    u0, v0, u1, v1, _ = PRINTS["emblem"]
    for i in range(n):
        for j in range(m):
            q = [(i / n, j / m), ((i + 1) / n, j / m), ((i + 1) / n, (j + 1) / m), (i / n, (j + 1) / m)]
            f = [P(*c) for c in q]
            k.poly(f, C, smooth=True)
            k.poly([(x, y + 0.004, z) for x, y, z in f][::-1], C, smooth=True)
    for sgn in (1, -1):
        for i in range(8 if k.lod == 0 else 4):
            for j in range(6 if k.lod == 0 else 2):
                a, b = (8, 6) if k.lod == 0 else (4, 2)
                q = [(i / a, j / b), ((i + 1) / a, j / b), ((i + 1) / a, (j + 1) / b), (i / a, (j + 1) / b)]
                f = [P(0.24 + 0.52 * s, 0.10 + 0.78 * t) for s, t in q]
                f = [(x, y - 0.012 * sgn + (0.004 if sgn < 0 else 0), z) for x, y, z in f]
                uv = [(u0 + (u1 - u0) * s, v0 + (v1 - v0) * t) for s, t in q]
                g = kitmesh.K.poly(k, f if sgn > 0 else f[::-1], C, uv if sgn > 0 else uv[::-1], ao=1.0)
                if g:
                    g.material_index = 3
    k.quiet -= 1


def goal(k):
    """football goal, opens to +x, with a hole in the net"""
    W = WHITE.but(dirt=False)
    for s in (-1, 1):
        k.cyl((0, s * 3.66, 0), 0.06, 0.06, 2.44, W, 8)
        k.beam((0, s * 3.66, 2.40), (-1.0, s * 3.66, 2.35), 0.05, 0.05, W)
        k.beam((-1.0, s * 3.66, 2.35), (-1.9, s * 3.66, 0.02), 0.05, 0.05, W)
        k.web([(0, s * 3.66, 0), (-1.9, s * 3.66, 0), (-1.0, s * 3.66, 2.35), (0, s * 3.66, 2.4)], "wire")
    k.cyl((0, -3.66, 2.44), 0.06, 0.06, 7.32, W, 8, axis="y")
    k.web([(-1.9, -3.66, 0), (-1.9, 3.66, 0), (-1.0, 3.66, 2.35), (-1.0, -3.66, 2.35)], "wire")
    k.web([(-1.0, -3.66, 2.35), (-1.0, 3.66, 2.35), (0, 3.66, 2.42), (0, -3.66, 2.42)], "wire")


def scoreboard(k):
    for s in (-1, 1):
        k.box(-0.1, 0.1, s * 2.4 - 0.1, s * 2.4 + 0.1, -0.5, 4.7, OLIVE2)
    k.box(-0.14, 0.12, -2.9, 2.9, 2.0, 4.75, OLIVE, bottom=True)
    k.print_("score", (0.125, 0, 3.4), *F3, w=5.0)
    k.lean(-0.2, 0.5, -3.1, 3.1, 4.95, 4.80, ROOFG, 0.05, OLIVE2, rafters=False)
    if k.lod < 2:                                                     # three rows of benches, a ball
        for i in range(3):
            y = (i - 1) * 1.8
            k.box(2.62, 2.88, y - 0.86, y + 0.86, 0.40, 0.45, WOOD, bottom=True)
            for e in (-0.66, 0.66):
                k.box(2.66, 2.84, y + e - 0.04, y + e + 0.04, -0.3, 0.40, WOOD)
            k.box(2.735, 2.765, y - 0.62, y + 0.62, 0.16, 0.22, WOOD, bottom=True)
        k.ball((3.6, 1.2, 0.0), 0.11, WHITE.but(dirt=False))


def genset(k):
    k.box(-1.9, 1.9, -0.75, 0.75, 0.0, 0.22, DARKM)
    k.box(-1.8, 1.8, -0.7, 0.7, 0.22, 1.65, OLIVE)
    k.box(-1.85, 1.85, -0.74, 0.74, 1.65, 1.72, OLIVE2)
    if k.lod < 2:
        for s in (-1, 1):
            for i in range(9 if k.lod == 0 else 0):                      # louvres
                z = 0.5 + i * 0.11
                k.box(0.4, 1.55, min(s * 0.7, s * 0.73), max(s * 0.7, s * 0.73), z, z + 0.06, OLIVE2)
            k.box(-1.5, -0.3, min(s * 0.7, s * 0.72), max(s * 0.7, s * 0.72), 0.45, 1.5, OLIVE.but(col=(0.12, 0.14, 0.07)))
        k.cyl((1.2, 0.2, 1.7), 0.07, 0.07, 0.75, RUST, 8)
        k.cyl((0.6, -0.2, 1.72), 0.13, 0.13, 0.25, DARKM, 10)
        k.print_("patch", (-0.9, -0.722, 1.0), (1, 0, 0), (0, 0, 1), w=0.5)
    k.cable((-1.8, 0.3, 0.6), (-4.0, 0.5, 0.03), 0.25, 0.025, RUBBER)


def mast(k):
    """24 m lattice mast with guys and dishes"""
    h, a = 24.0, 0.45
    P = [(a * math.cos(t), a * math.sin(t)) for t in (0, 2.0944, 4.1888)]
    R = lambda i: REDL if int(i) % 2 == 0 else WHITE      # noqa: E731
    n = {0: 24, 1: 12, 2: 6}[k.lod]
    for i in range(n):
        z0, z1 = h * i / n, h * (i + 1) / n
        st = R(z0 / 4)
        for j, p in enumerate(P):
            q = P[(j + 1) % 3]
            k.quiet += 1
            k.beam((*p, z0), (*p, z1), 0.07, 0.07, st)
            if k.lod < 2:
                k.beam((*p, z0), (*q, z1), 0.035, 0.035, st)
                k.beam((*p, z1), (*q, z1), 0.03, 0.03, st)
            k.quiet -= 1
    k.block(-0.4, 0.4, -0.4, 0.4, 0, h)
    k.box(-1.0, 1.0, -1.0, 1.0, -0.6, 0.25, CON2)
    k.cyl((0, 0, h), 0.03, 0.02, 3.0, METAL, 5)
    if k.lod < 2:
        for t in (1.05, 3.14, 5.23):
            for z in (12, 22):
                k.cable((0.4 * math.cos(t), 0.4 * math.sin(t), z), (10 * math.cos(t), 10 * math.sin(t), 0.1), 0.35, 0.012, METAL, 4)
            k.box(10 * math.cos(t) - 0.4, 10 * math.cos(t) + 0.4, 10 * math.sin(t) - 0.4, 10 * math.sin(t) + 0.4, -0.5, 0.3, CON2)
        for z, t in ((15, 0.4), (17.5, 2.4), (20, 4.4)):
            k.push(0.7 * math.cos(t), 0.7 * math.sin(t), z, math.degrees(t))
            k.cyl((0, 0, 0), 0.62, 0.62, 0.28, GREY, 16, axis="x")
            k.cyl((0.281, 0, 0), 0.56, 0.05, 0.12, WHITE, 16, axis="x")
            k.pop()
    k.cyl((0, 0, h + 3.0), 0.12, 0.12, 0.2, Glow((1.0, 0.05, 0.02), 1.5), 8)


# ------------------------------------------------------------------ airfield ---
def fort_tower(k):
    """control tower: concrete, 19 m, cab with slanted panes, a low wing beside it"""
    a, h = 3.1, 13.2
    k.eave = h
    k.box(-a - 0.3, a + 0.3, -a - 0.3, a + 0.3, -0.9, 0.3, CON2)
    ops = lambda us: [win(u, 1.0, 1.0, z) for u in us for z in (4.6, 8.0, 11.0)]      # noqa: E731
    k.body(-a, a, -a, a, 0.25, h, SAND, {"x+": ops((3.1,)) + [dict(u=1.4, z=0.3, w=1.1, h=2.2, kind="door", leaf=OLIVE)], "y+": ops((3.1,)), "x-": ops((3.1,)), "y-": ops((3.1,))}, trim=OLIVE2, reveal=0.15)
    dado(k, -a, a, -a, a, 0.3, 1.4, [(-2.4, -1.0)])
    k.eave = None
    for s in (-1, 1):                                                # ribs at the corners
        for t in (-1, 1):
            k.box(s * a - 0.28, s * a + 0.28, t * a - 0.28, t * a + 0.28, 0.0, h + 0.1, CON2)
    k.box(-4.7, 4.7, -4.7, 4.7, h, h + 0.35, CON2, bottom=True)       # gallery
    for s in (-1, 1):
        k.rail((-4.6, s * 4.6), (4.6, s * 4.6), h + 0.35, STEEL, gap=1.15)
        k.rail((s * 4.6, -4.6), (s * 4.6, 4.6), h + 0.35, STEEL, gap=1.15)
    n, r0, r1, z0, z1, z2 = 8, 3.1, 3.7, h + 0.35, h + 1.35, h + 3.5
    A = lambda r, i, z: (r * math.cos(math.pi / 8 + i * math.pi / 4) * 1.082, r * math.sin(math.pi / 8 + i * math.pi / 4) * 1.082, z)      # noqa: E731
    k.solid([A(r1, i, z) for i in range(8) for z in (z0, z2)])
    k.quiet += 1
    for i in range(n):
        k.poly([A(r0, i, z0), A(r0, i + 1, z0), A(r0, i + 1, z1), A(r0, i, z1)], SAND.but(col=(0.40, 0.32, 0.20)))
        k.rnd_pane = 2.3
        k.poly([A(r0, i, z1), A(r0, i + 1, z1), A(r1, i + 1, z2), A(r1, i, z2)], GLASS, [(0, 0), (1, 0), (1, 1), (0, 1)])
        k.beam(A(r0 + 0.02, i, z1), A(r1 + 0.02, i, z2), 0.12, 0.12, OLIVE2)
        k.beam(A(r0 + 0.02, i, z1), A(r0 + 0.02, i + 1, z1), 0.10, 0.10, OLIVE2)
    k.poly([A(r1 + 0.55, i, z2 + 0.3) for i in range(8)], CON2)
    k.poly([A(r1 + 0.55, i, z2) for i in range(8)][::-1], CON3, ao=0.6)
    for i in range(n):
        k.poly([A(r1 + 0.55, i, z2), A(r1 + 0.55, i + 1, z2), A(r1 + 0.55, i + 1, z2 + 0.3), A(r1 + 0.55, i, z2 + 0.3)], OLIVE)
    k.quiet -= 1
    k.cyl((0, 0, z2 + 0.3), 0.05, 0.03, 4.2, METAL, 6)
    if k.lod < 2:
        k.cyl((1.4, 1.2, z2 + 0.3), 0.04, 0.02, 2.6, METAL, 5)
        k.cyl((-1.2, 1.4, z2 + 0.3), 0.16, 0.16, 0.3, Glow((1.0, 0.1, 0.04), 1.4), 8)
        k.box(-1.6, -0.4, -1.8, -0.8, z2 + 0.3, z2 + 1.0, GREY)
        for i in range(3):
            k.beam((-0.5, 0, z2 + 2.2 + i * 0.7), (0.5, 0, z2 + 2.2 + i * 0.7), 0.03, 0.03, METAL)
    k.print_("tower", (a + 0.012, -0.0, 3.55), *F3, w=4.2)
    # wing with the briefing room
    k.eave = 3.6
    k.box(-3.3, 3.3, 3.0, 13.3, -0.9, 0.3, CON2)
    k.body(-3.0, 3.0, 3.0, 13.0, 0.25, 3.6, SAND, {"x+": [win(2.0, 1.6, 1.3, 1.2), win(4.6, 1.6, 1.3, 1.2), dict(u=7.2, z=0.3, w=1.2, h=2.2, kind="door", leaf=OLIVE), win(9.0, 1.0, 1.3, 1.2)], "y+": [win(3.0, 1.6, 1.3, 1.2)], "x-": [win(u, 1.6, 1.3, 1.2) for u in (2, 5, 8)]}, trim=OLIVE2)
    dado(k, -3.0, 3.0, 3.35, 13.0, 0.3, 1.0, [(9.6, 10.8)])
    k.eave = None
    k.box(-3.4, 3.4, 3.1, 13.4, 3.6, 3.9, CON2, bottom=True)
    if k.lod < 2:
        k.box(-1.5, 0.2, 6.0, 7.6, 3.9, 4.8, GREY)
        bags(k, 4.6, 8.6, 3.4, 0.95, 90)


ARCH = [(math.cos(t), math.sin(t) ** 0.86) for t in [math.pi * i / 14 for i in range(15)]]      # from left (+) to right (-) seen as (y, z)


def shelter(k, open_=False, number="one"):
    """hangar under grass: concrete arch under heaped earth, front at x = 0, 36 m deep. open_: the doors stand at the sides, light inside"""
    L, hw, H, th = 36.0, 11.0, 8.4, 0.9
    I = [(y * hw, z * H) for y, z in ARCH]
    O = [(y * (hw + th), z * (H + th)) for y, z in ARCH]
    n = len(I) - 1
    # concrete face with the opening
    DW, DH = 9.6, 6.6
    FW, FH = 14.5, 10.6
    k.quiet += 1
    for x, s in ((0.0, 1), (-1.2, -1)):
        P = [[(x, FW, 0), (x, DW, 0), (x, DW, DH), (x, FW, DH)], [(x, -DW, 0), (x, -FW, 0), (x, -FW, DH), (x, -DW, DH)], [(x, FW, DH), (x, -FW, DH), (x, -FW + 4.5, FH), (x, FW - 4.5, FH)]]
        for p in P:
            k.poly(p[::-1] if s > 0 else p, CON2)
    k.poly([(0, DW, 0), (-1.2, DW, 0), (-1.2, DW, DH), (0, DW, DH)][::-1], CON3, ao=0.8)
    k.poly([(0, -DW, 0), (-1.2, -DW, 0), (-1.2, -DW, DH), (0, -DW, DH)], CON3, ao=0.8)
    k.poly([(0, DW, DH), (0, -DW, DH), (-1.2, -DW, DH), (-1.2, DW, DH)], CON3, ao=0.5)
    for s in (-1, 1):
        a, b = (0.25, s * FW, 0), (-1.45, s * FW, 0)
        k.beam((-0.6, s * FW, DH + 0.1), (-0.6, s * (FW - 4.5), FH + 0.1), 1.7, 0.35, CON2)
        k.box(-1.45, 0.25, *sorted((s * FW, s * (FW + 0.35))), 0, DH + 0.2, CON2)
    k.box(-1.45, 0.25, -(FW - 4.5), FW - 4.5, FH, FH + 0.3, CON2, bottom=True)
    k.quiet -= 1
    for s in (-1, 1):
        k.block(-1.2, 0, *sorted((s * DW, s * FW)), 0, DH)
    k.block(-1.2, 0, -FW + 2, FW - 2, DH, FH)
    # earth
    import random
    r = random.Random(3)
    X = [-1.2, -4, -7.5, -11, -14.5, -18, -21.5, -25, -28.5, -32, -35, -38, -41, -44, -47] if k.lod == 0 else [-1.2, -8, -16, -24, -32, -38, -43, -47] if k.lod == 1 else [-1.2, -16, -34, -47]
    prof = [(27.2, -0.55), (23.4, 0.05), (20.4, 0.85), (17.6, 2.45), (14.2, 5.6), (10.0, 8.9), (5.0, 10.15), (0, 10.4), (-5.0, 10.15), (-10.0, 8.9), (-14.2, 5.6), (-17.6, 2.45), (-20.4, 0.85), (-23.4, 0.05), (-27.2, -0.55)]
    R = []
    for x in X:
        f = 1.0 if x > -33 else max(0.0, 1 - ((-33 - x) / 13.0) ** 1.5)
        W_ = lambda q: 0.55 * math.sin(x * 0.42 + q * 0.31) + 0.35 * math.sin(x * 0.93 - q * 0.47 + 1.3)      # noqa: E731,B023
        R.append([(x, y * (0.62 + 0.38 * f) + (r.uniform(-0.25, 0.25) + math.copysign(1.0, y) * W_(y) * (2.0 if abs(y) > 20 else 0.6)) * (x < -2),
                   (z + (r.uniform(-0.10, 0.10) + 0.55 * W_(y + 3.0) * (0.35 if abs(y) < 6 else 1.0 if abs(y) < 20 else 0.15)) * (x < -2)) * f - 0.45 * (1 - f)) for y, z in prof])          # slumped here, heaped up there, runs out in tongues
    k.quiet += 1
    for A, B in zip(R[:-1], R[1:]):
        for i in range(len(prof) - 1):
            F = [min(1.0, max(0.0, (z_ - 0.45) / 2.9)) for z_ in (A[i][2], A[i + 1][2], B[i + 1][2], B[i][2])]
            k.poly([A[i], A[i + 1], B[i + 1], B[i]][::-1], EARTH, smooth=True, ao=1.0, fall=F[::-1])
    # what shows of the earth beside the face
    for s in (-1, 1):
        q = [(-1.2, s * FW, 0), (-1.2, s * FW, 5.2), (-1.2, s * 14.2, 5.6), (-1.2, s * 17.6, 2.45), (-1.2, s * 20.4, 0.85), (-1.2, s * 23.4, 0.05), (-1.2, s * 27.2, -0.55)]
        k.poly(q if s < 0 else q[::-1], EARTH)
        for i, (a, h) in enumerate(((FW + 0.3, 5.9), (FW + 2.2, 4.4), (FW + 4.1, 2.9), (FW + 6.0, 1.5))):                                                  # wing wall in steps holds the bank back
            k.box(-1.45, -0.95 + 0.04 * (i % 2), *sorted((s * a, s * (a + 1.88))), -0.5, h - 0.12, CON2)
            k.box(-1.52, -0.86, *sorted((s * (a - 0.02), s * (a + 1.92))), h - 0.12, h, CON3, bottom=True)
            if k.lod == 0:
                k.cyl((-0.93, s * (a + 0.95), 0.35), 0.05, 0.05, 0.06, BLACK, 8, axis="x")                                                        # weep hole
    k.quiet -= 1
    for A, B in zip(O[:-1], O[1:]):                                       # collision: arch in pieces
        a, b = Vector((0, *A)), Vector((0, *B))
        q = Vector((0, 0, -1.0))
        k.solid([(x, p.y * f, p.z * f) for p in (a, b) for f in (0.93, 1.05) for x in (-1.2, -L)])
    k.block(-L - 6, -L, -13, 13, 0, 7)
    for s in (-1, 1):
        k.solid([(x, s * y, z) for x in (-1.2, -L) for y, z in ((12.0, 0), (12.0, 7.2), (14.2, 5.6), (20.5, -0.3))])
    # doors: two thick leaves on rails
    k.quiet += 1
    for s in (-1, 1):
        k.box(0.15, 0.30, s * 15.0 - 5.5, s * 15.0 + 5.5, -0.02, 0.03, METAL) if open_ else None
    k.box(0.15, 0.3, -FW - (6 if open_ else 0), FW + (6 if open_ else 0), -0.03, 0.02, METAL)
    k.box(0.0, 0.7, -FW + 2.4, FW - 2.4, DH + 0.2, DH + 0.62, STEEL, bottom=True)
    k.quiet -= 1
    D = SHEETG.but(col=(0.20, 0.215, 0.14))
    for s in (-1, 1):
        y0, y1 = sorted((s * 0.03, s * (DW + 0.3))) if not open_ else sorted((s * (DW + 0.4), s * (2 * DW + 0.6)))
        k.box(0.08, 0.62, y0, y1, 0.05, DH + 0.18, D)
        if k.lod < 2:
            k.quiet += 1
            for t in range(5):
                y = y0 + 0.2 + (y1 - y0 - 0.4) * t / 4
                k.box(0.62, 0.74, y - 0.09, y + 0.09, 0.05, DH + 0.1, STEEL)
            for z in (0.15, DH * 0.5, DH):
                k.box(0.62, 0.72, y0, y1, z - 0.09, z + 0.09, STEEL)
            k.quiet -= 1
    k.print_(number, (0.012, FW - 2.6, 5.0), *F3, h=2.0) if not open_ else k.print_(number, (0.012, 0, 8.6), *F3, h=2.0)
    if not open_:
        k.print_("emblem", (0.012, 0, 8.65), *F3, w=2.5)
    if k.lod < 2:
        k.box(-0.02, 0.22, DW + 1.0, DW + 1.7, 3.0, 3.6, GREY) if not open_ else None
        k.cyl((-12, 0, 10.2), 0.35, 0.35, 1.2, STEEL, 10)
        k.cyl((-12, 0, 11.4), 0.6, 0.1, 0.3, STEEL, 10)
    if not open_:
        return
    # inside
    k.inside = True
    k.quiet += 1
    C = St("concrete", (0.46, 0.45, 0.41), dirt=False)
    X = [-1.2 - (L - 1.2) * i / 12 for i in range(13)]
    for a, b in zip(X[:-1], X[1:]):
        for (y0, z0), (y1, z1) in zip(I[:-1], I[1:]):
            k.poly([(a, y0, z0), (b, y0, z0), (b, y1, z1), (a, y1, z1)][::-1], C, smooth=True)
    for x in X[1:-1] if k.lod == 0 else ():                                # ribs
        for (y0, z0), (y1, z1) in zip(I[:-1], I[1:]):
            k.beam((x, y0 * 0.985, z0 * 0.985), (x, y1 * 0.985, z1 * 0.985), 0.35, 0.22, St("concrete", (0.36, 0.35, 0.32), dirt=False), up=(1, 0, 0))
    k.poly([(-L, y, z) for y, z in I], C)
    fl = St("concrete", (0.30, 0.295, 0.28), dirt=False)
    k.poly([(0.0, -hw, 0.03), (0.0, hw, 0.03), (-L, hw, 0.03), (-L, -hw, 0.03)], fl)
    for s in (-1, 1):
        k.poly([(x, y, 0.036) for x, y in ((0, s * 0.08 + 0.0), (0, s * 0.0), (-L + 3, 0), (-L + 3, s * 0.08))][::-s], St("smooth", (0.55, 0.36, 0.04), dirt=False))
    k.quiet -= 1
    k.block(-L, 0.0, -hw, hw, -0.4, 0.03)
    if k.lod == 2:
        k.inside = False
        return
    for x in (-6, -13, -20, -27, -33):
        for y in (-4.6, 4.6):
            k.tube(x, y, 7.3, "x", 1.8, 5.0)
    blowup_jet(k, -17.0, 0.0)
    from fort_desk import switchgear
    switchgear(k, -19.0, -10.35, 0.95, 90, 1.9)
    # work benches, lockers, tyres, sign
    for x in (-10, -15, -26):
        k.workbench(x, 9.6, 0.03, 2.4, 0.86, 0.93, yaw=-90, seed=x)
    k.plate("days", (-L + 0.4, 0, 3.6), (0, 1, 0), (0, 0, 1), w=2.6)
    k.inside = False


@quiet
def blowup_jet(k, x, y):
    """the secret air force: a fighter that has to be blown up with a foot pump, and has lost some air at the nose"""
    G = St("f_vinyl", (0.30, 0.37, 0.33), dirt=False)
    G2 = St("f_vinyl", (0.19, 0.25, 0.22), dirt=False)
    SM = St("f_vinyl", (0.46, 0.50, 0.44), dirt=False)                                                   # welded edges
    k.quiet -= 1
    k.block(x - 6.5, x + 5.5, y - 1.0, y + 1.0, 0.0, 2.6)
    k.block(x - 5.5, x + 0.5, y - 4.3, y + 4.3, 0.9, 1.6)
    k.quiet += 1
    # puffy body: pinched at every seam
    st = [(-6.6, 0.75, 1.75), (-5.4, 0.95, 1.75), (-4.0, 1.05, 1.72), (-2.6, 1.08, 1.70), (-1.2, 1.05, 1.68), (0.2, 1.0, 1.66), (1.6, 0.90, 1.62), (2.9, 0.77, 1.58), (4.1, 0.60, 1.52), (5.1, 0.43, 1.44), (5.9, 0.27, 1.33), (6.5, 0.12, 1.20)]          # only the tip hangs a little
    n = 24 if k.lod == 0 else 10
    ring = lambda px, r, z, w=1.0: [(x + px, y + r * w * math.cos(2 * math.pi * i / n), z + r * math.sin(2 * math.pi * i / n)) for i in range(n)]      # noqa: E731
    R = []
    for (a, ra, za), (b, rb, zb) in zip(st[:-1], st[1:]):
        for t, f in ((0.0, 0.84), (0.05, 0.925), (0.16, 1.00), (0.34, 1.045), (0.5, 1.055), (0.66, 1.045), (0.84, 1.00), (0.95, 0.925)):
            R.append(ring(a + (b - a) * t, (ra + (rb - ra) * t) * f, za + (zb - za) * t, 1.05))
    R.append(ring(st[-1][0], st[-1][1] * 0.6, st[-1][2]))
    k.loft(R, G, ends=(True, True))
    if k.lod == 0:                                                              # flat welded seam standing out between two chambers, along the back as well
        for a, r, z in st[1:-1]:
            A_, B_ = ring(a, r * 0.80, z, 1.05), ring(a, r * 0.80 + 0.075, z, 1.05)
            for i in range(n):
                j = (i + 1) % n
                q = [A_[i], A_[j], B_[j], B_[i]]
                k.poly(q, SM)
                k.poly([(p[0] - 0.012, p[1], p[2]) for p in q[::-1]], SM)
    for s in (-1, 1):                                                       # wings as four air chambers each, fin, foreplanes
        for c in range(4):
            y0, y1 = 0.8 + c * 0.95, 0.8 + (c + 1) * 0.95
            Q = []
            for t, f in ((0.0, 0.55), (0.15, 0.85), (0.5, 1.0), (0.85, 0.85), (1.0, 0.5)):
                yy = y0 + (y1 - y0) * t
                le, te, h = 1.0 - 1.25 * (yy - 0.8), -5.3 + 0.12 * yy, 0.27 * f * (1.1 - 0.10 * yy)
                zc = 1.55 - 0.020 * yy * yy
                m = 14
                Q.append([(x + (le + te) / 2 + (le - te) / 2 * math.cos(2 * math.pi * i / m), y + s * yy, zc + h * math.sin(2 * math.pi * i / m)) for i in range(m)])
            k.loft([q[::-1] for q in Q] if s > 0 else Q, G if c % 2 else G2, ends=(True, True))
        Q = [[(x + 3.0 + 0.55 * f * math.cos(2 * math.pi * i / 8) - (yy - 0.6) * 0.5, y + s * yy, 1.75 + 0.09 * f * math.sin(2 * math.pi * i / 8)) for i in range(8)] for yy, f in ((0.55, 0.8), (1.0, 1.0), (1.6, 0.8), (1.85, 0.4))]
        k.loft([q[::-1] for q in Q] if s > 0 else Q, G2, ends=(True, True))
    Q = [[(x - 4.6 - (zz - 2.5) * 0.55 + 1.35 * f * math.cos(2 * math.pi * i / 10), y + 0.14 * f * math.sin(2 * math.pi * i / 10) + 0.10 * (zz - 2.5) ** 2, zz) for i in range(10)] for zz, f in ((2.4, 1.1), (3.0, 1.05), (3.6, 0.92), (4.2, 0.72), (4.55, 0.4))]
    k.loft([q for q in Q], G2, ends=(True, True))
    C = [ring(a, r, z) for a, r, z in ((0.6, 0.35, 2.45), (1.1, 0.60, 2.50), (1.9, 0.66, 2.42), (2.7, 0.5, 2.18), (3.2, 0.2, 1.95))]      # canopy, painted on
    k.loft(C, St("f_vinyl", (0.05, 0.17, 0.28), dirt=False), ends=(True, True))
    k.quiet += 1
    W_ = St("smooth", (0.60, 0.58, 0.50), dirt=False)
    for t in (0.35, math.pi - 0.35, 0.95, math.pi - 0.95):                          # frame of the canopy, painted on: bent strips
        k.pipe([(x + a, y + 1.03 * r * math.cos(t), z + 1.03 * r * math.sin(t)) for a, r, z in ((0.6, 0.35, 2.45), (1.1, 0.60, 2.50), (1.9, 0.66, 2.42), (2.7, 0.5, 2.18), (3.2, 0.2, 1.95))], 0.022, W_, 5)
    for a, r, z in ((1.1, 0.60, 2.50), (1.9, 0.66, 2.42)):
        k.pipe([(x + a, y + 1.03 * r * math.cos(math.pi * i / 10), z + 1.03 * r * math.sin(math.pi * i / 10)) for i in range(11)], 0.022, W_, 5)
    for s in (-1, 1):
        ri = lambda px, f: [(x + px, y + s * 1.12 + 0.36 * f * math.cos(2 * math.pi * i / 16), 1.32 + 0.40 * f * math.sin(2 * math.pi * i / 16)) for i in range(16)]      # noqa: E731
        k.loft([ri(-2.2, 0.55), ri(-1.4, 0.95), ri(0.2, 1.05), ri(1.35, 1.0), ri(1.55, 0.88), ri(1.45, 0.72)], G2)      # intakes as fat rings
        k.poly(ri(1.43, 0.75), BLACK)
        k.print_("emblem", (x - 3.0, y + s * 2.3, 1.86), (0, -1, 0), (1, 0, 0), w=1.25)
        for a, b in ((-4.6, 4.2), (-1.4, 3.0)):                                        # guy ropes and pegs: it must not fly away
            k.pipe([(x + a, y + s * (b - 0.4), 1.35), (x + a, y + s * (b + 1.5), 0.05)], 0.010, W_, 4)
            k.beam((x + a, y + s * (b + 1.5), 0.0), (x + a, y + s * (b + 1.58), 0.16), 0.04, 0.03, METAL)
    k.pipe([(x + 6.5, y, 1.2), (x + 6.9, y, 1.17), (x + 7.3, y, 1.10)], 0.02, OCH, 6)
    for dx, dy in ((2.6, 0.0), (-3.2, 1.5), (-3.2, -1.5)):                      # legs and wheels are blown up as well: fat rings, bent under the load
        zt = 0.95
        k.loft([[(x + dx + 0.13 * f * math.cos(2 * math.pi * i / 12) + bx, y + dy * (1 - 0.12 * t) + 0.13 * f * math.sin(2 * math.pi * i / 12), 0.42 + zt * t) for i in range(12)] for t, f, bx in ((0, 0.75, 0), (0.12, 1.1, 0.01), (0.30, 1.2, 0.03), (0.48, 0.8, 0.05), (0.52, 0.8, 0.05), (0.70, 1.25, 0.03), (0.88, 1.15, 0.01), (1.0, 0.8, 0))], G2)
        T_, tr = 20 if k.lod == 0 else 10, 10 if k.lod == 0 else 6
        W3 = [[(x + dx + (0.27 + 0.15 * math.cos(2 * math.pi * j / tr)) * math.cos(2 * math.pi * i / T_), y + dy + 0.15 * math.sin(2 * math.pi * j / tr), max(0.035, 0.40 + (0.27 + 0.15 * math.cos(2 * math.pi * j / tr)) * math.sin(2 * math.pi * i / T_))) for j in range(tr)] for i in range(T_ + 1)]
        k.loft(W3, St("f_vinyl", (0.035, 0.035, 0.04), dirt=False))
        k.loft([[(x + dx + 0.16 * math.cos(2 * math.pi * i / 12), y + dy + v, 0.40 + 0.16 * math.sin(2 * math.pi * i / 12)) for i in range(12)] for v in (0.07, -0.07)], SM, ends=(True, True))
    # patches, valve, hose, foot pump
    for a, t, c in ((-2.0, 1.1, (0.45, 0.30, 0.18)), (1.0, 0.6, (0.40, 0.08, 0.05)), (-3.6, 2.2, (0.42, 0.40, 0.36))):
        r = 1.10
        p, nn = Vector((x + a, y + r * math.cos(t), 1.70 + r * math.sin(t))), Vector((0, math.cos(t), math.sin(t)))
        u = Vector((1, 0, 0))
        v = nn.cross(u)
        k.poly([p + u * e * 0.17 + v * f * 0.17 for e, f in ((-1, -1), (1, -1), (1, 1), (-1, 1))][::-1], St("cloth", c, dirt=False))
        k.poly([p + u * e * 0.17 + v * f * 0.17 for e, f in ((-1, -1), (1, -1), (1, 1), (-1, 1))], St("cloth", c, dirt=False))
    k.cyl((x - 1.0, y + 1.02, 1.25), 0.07, 0.05, 0.12, OCH, 8, axis="y")
    k.pipe([(x - 1.0, y + 1.14, 1.25), (x - 0.9, y + 1.6, 0.9), (x - 0.6, y + 2.1, 0.12), (x + 0.3, y + 2.8, 0.06), (x + 1.4, y + 2.6, 0.06), (x + 2.0, y + 3.0, 0.12)], 0.03, St("smooth", (0.55, 0.36, 0.04), dirt=False), 6)
    k.box(x + 1.9, x + 2.35, y + 2.85, y + 3.15, 0.03, 0.08, REDL)
    k.push(x + 1.95, y + 3.0, 0.1, 0, -16)
    k.box(0, 0.42, -0.14, 0.14, 0.0, 0.03, REDL, bottom=True)
    k.pop()
    for i in range(4):
        k.lathe((x + 2.2, y + 3.0, 0.07 + i * 0.035), [(0.11, 0), (0.14, 0.017), (0.11, 0.035)], RUBBER, 12)
    k.plate("pump", (x + 2.9, y + 3.0, 0.75), (0, 1, 0), (0, 0, 1), w=1.3, back=WHITE.but(dirt=False))
    k.poly([(x + 2.898, y + 2.3, 0.5), (x + 2.898, y + 3.7, 0.5), (x + 2.898, y + 3.7, 1.0), (x + 2.898, y + 2.3, 1.0)], WHITE.but(dirt=False))
    for s in (-0.6, 0.6):
        k.beam((x + 2.88, y + 3.0 + s, 0.03), (x + 2.88, y + 3.0 + s, 1.0), 0.05, 0.03, WOOD)
    k.quiet -= 1


def shelter_1(k): shelter(k, False, "one")
def shelter_2(k): shelter(k, True, "two")
def shelter_3(k): shelter(k, False, "three")
def shelter_4(k): shelter(k, False, "four")


# ------------------------------------------------------------------ harbour ---
def quay(k):
    """20 m of quay along y, water at x > 0, top at z = 0 (the quay stands 3 m above the sea)"""
    k.box(-9.0, 0.0, -10, 10, -13.0, -0.35, CON3, top=False)
    k.box(-9.0, 0.12, -10, 10, -0.35, 0.03, CON2.but(dirt=False), bottom=True)
    k.box(-0.45, 0.14, -10, 10, 0.03, 0.22, St("smooth", (0.52, 0.34, 0.05)))
    if k.lod < 2:
        k.quiet += 1
        for y in (-7.5, -2.5, 2.5, 7.5):                                 # tyres as fenders
            k.push(0.22, y, -1.35, 90)
            k.tyre(0, 0, 0, 0.62, 0.34, RUBBER) if k.lod == 0 else k.cyl((0, -0.17, 0), 0.62, 0.62, 0.34, RUBBER, 12, axis="y", bottom=True)
            if k.lod:                                                    # the hole of the tyre, else it is a brown disc from 40 m on
                k.cyl((0, -0.18, 0), 0.34, 0.34, 0.36, St("smooth", (0.004, 0.004, 0.004), dirt=False), 10, axis="y", bottom=True)
            k.pop()
            for s in (-0.3, 0.3):
                k.pipe([(0.13, y + s, -0.2), (0.16, y + s * 0.6, -0.8)], 0.025, RUST, 4)
        for y in (-9.0, 1.0):                                            # ladder
            pass
        for i in range(12 if k.lod == 0 else 0):
            k.beam((0.16, 4.8, -0.3 - i * 0.3), (0.16, 5.25, -0.3 - i * 0.3), 0.03, 0.03, RUST)
        k.quiet -= 1
        for y in (-5.0, 5.0):
            k.cyl((-1.3, y, 0.0), 0.34, 0.34, 0.08, DARKM, 12)
            k.cyl((-1.3, y, 0.05), 0.20, 0.17, 0.40, DARKM, 12)
            k.cyl((-1.3, y, 0.45), 0.31, 0.27, 0.14, DARKM, 12, bottom=True)
    for x in (-3.2, -8.0):                                               # rails of the crane
        k.box(x - 0.05, x + 0.05, -10, 10, 0.03, 0.09, RUST)


def crane_base(k):
    """portal crane: legs on rails 4.8 m apart (x = -2.4 and 2.4), slewing ring at 9 m"""
    Y = OCH
    for x in (-2.4, 2.4):
        for y in (-3.0, 3.0):
            k.beam((x, y, 0.5), (x * 0.62, y * 0.55, 8.2), 0.5, 0.5, Y, up=(0, 1, 0))
            k.box(x - 0.28, x + 0.28, y - 0.9, y + 0.9, 0.12, 0.62, DARKM)
            if k.lod < 2:
                for s in (-0.5, 0.5):
                    k.cyl((x - 0.12, y + s, 0.27), 0.25, 0.25, 0.24, RUST, 12, axis="x", bottom=True)
        k.beam((x * 0.9, -2.6, 2.3), (x * 0.9, 2.6, 2.3), 0.28, 0.34, Y)
    if k.lod < 2:
        for y in (-3.0, 3.0):
            k.beam((-2.4 * 0.86, y * 0.84, 3.0), (2.4 * 0.7, y * 0.63, 7.2), 0.14, 0.14, Y)
            k.beam((2.4 * 0.86, y * 0.84, 3.0), (-2.4 * 0.7, y * 0.63, 7.2), 0.14, 0.14, Y)
        for s in (-0.25, 0.25):
            k.beam((-2.5, 3.4 + s, 0.4), (-1.6, 1.9 + s, 8.6), 0.05, 0.05, METAL)
        for i in range(22 if k.lod == 0 else 0):
            t = i / 22
            k.beam((-2.5 + 0.9 * t, 3.15 - 1.5 * t, 0.6 + 8.0 * t), (-2.5 + 0.9 * t, 3.65 - 1.5 * t, 0.6 + 8.0 * t), 0.03, 0.03, METAL)
    k.box(-2.0, 2.0, -2.1, 2.1, 8.2, 8.6, Y, bottom=True)
    k.cyl((0, 0, 8.6), 1.35, 1.35, 0.4, DARKM, 20)


def crane_top(k):
    """turning part, origin on the slewing ring, jib towards +x"""
    Y = OCH
    k.box(-3.4, 1.5, -1.5, 1.5, 0.0, 0.3, STEEL, bottom=True)
    k.box(-3.4, 0.2, -1.4, 1.4, 0.3, 2.5, Y)
    k.box(-4.1, -3.4, -1.3, 1.3, 0.1, 1.9, CON2, bottom=True)              # counterweight
    k.box(0.0, 1.6, 0.25, 1.45, 0.3, 2.6, Y)                               # cab
    k.quiet += 1
    k.rnd_pane = 2.3
    k.poly([(1.61, 0.3, 1.1), (1.61, 1.4, 1.1), (1.61, 1.4, 2.45), (1.61, 0.3, 2.45)], GLASS, [(0, 0), (1, 0), (1, 1), (0, 1)])
    k.poly([(1.55, 1.46, 1.1), (0.15, 1.46, 1.1), (0.15, 1.46, 2.45), (1.55, 1.46, 2.45)], GLASS, [(0, 0), (1, 0), (1, 1), (0, 1)])
    A, B = Vector((0.9, -0.5, 0.7)), Vector((17.0, -0.5, 13.0))             # jib
    d = (B - A).normalized()
    u = Vector((-d.z, 0, d.x))
    n = {0: 12, 1: 6, 2: 1}[k.lod]
    c = lambda t, s, v: A.lerp(B, t) + Vector((0, s * (0.62 - 0.40 * t), 0)) + u * (v * (0.95 - 0.55 * t))      # noqa: E731
    for s in (-1, 1):
        for v in (0, 1):
            k.beam(c(0, s, v), c(1, s, v), 0.16, 0.16, Y, up=u)
        for i in range(n):
            a, b = i / n, (i + 1) / n
            k.beam(c(a, s, i % 2), c(b, s, 1 - i % 2), 0.08, 0.08, Y)
    for i in range(n):
        for v in (0, 1):
            k.beam(c(i / n, -1, v), c(i / n, 1, v), 0.07, 0.07, Y)
    M = Vector((-1.4, -0.5, 6.8))                                           # A-frame and ropes
    for s in (-1, 1):
        k.beam((0.2, -0.5 + s * 0.8, 2.4), M + Vector((0, s * 0.25, 0)), 0.2, 0.2, Y)
        k.beam((-3.0, -0.5 + s * 0.8, 2.4), M + Vector((0, s * 0.25, 0)), 0.14, 0.14, Y)
        k.pipe([M + Vector((0, s * 0.2, 0)), B + Vector((0, s * 0.15, 0.3))], 0.035, BLACK, 4)
    k.cyl((B.x - 0.12, B.y - 0.15, B.z), 0.42, 0.42, 0.3, DARKM, 14, axis="y", bottom=True)
    H = (B.x + 0.35, B.y, B.z - 9.5)
    for s in (-0.12, 0.12):
        k.pipe([(H[0], B.y + s, B.z), (H[0], B.y + s, H[2] + 0.5)], 0.045, BLACK, 5)
    k.box(H[0] - 0.22, H[0] + 0.22, H[1] - 0.18, H[1] + 0.18, H[2] - 0.1, H[2] + 0.55, OCH, bottom=True)
    if k.lod < 2:
        k.pipe([(H[0], H[1], H[2] - 0.1), (H[0], H[1], H[2] - 0.35), (H[0] + 0.18, H[1], H[2] - 0.55), (H[0] + 0.05, H[1], H[2] - 0.75), (H[0] - 0.15, H[1], H[2] - 0.6)], 0.05, DARKM, 6)
        k.print_("patch", (-1.6, 1.415, 1.5), (-1, 0, 0), (0, 0, 1), w=1.2)
        k.print_("patch", (-1.6, -1.415, 1.5), (1, 0, 0), (0, 0, 1), w=1.2)
        k.cyl((-1.0, 0, 2.5), 0.09, 0.09, 0.9, RUST, 8)
    k.quiet -= 1


def store(k):
    """harbour store: steel hall 26 x 14 with two gates"""
    x0, x1, y0, y1, ze = -7.0, 7.0, -13.0, 13.0, 5.4
    k.eave = ze
    k.box(x0 - 0.3, x1 + 0.3, y0 - 0.3, y1 + 0.3, -0.9, 0.12, CON2)
    G = St("box", (0.25, 0.27, 0.17), swap=True)
    k.body(x0, x1, y0, y1, 1.0, ze, SHEETG, {"x+": [dict(u=u, z=1.0, w=4.4, h=3.4, kind="garage", leaf=G) for u in (6.5, 19.5)], "x-": [win(u, 2.4, 0.9, 3.2) for u in (4, 10, 16, 22)], "y+": [win(7, 3, 0.9, 3.2)], "y-": [win(7, 3, 0.9, 3.2)]}, trim=OLIVE2, reveal=0.1)
    B = St("block", (0.36, 0.33, 0.27))
    k.body(x0 - 0.02, x1 + 0.02, y0 - 0.02, y1 + 0.02, 0.1, 1.0, B, {"x+": [dict(u=u, z=0.12, w=4.4, h=0.88, kind="garage", leaf=G, casing=False) for u in (6.5, 19.5)]}, reveal=0.12)
    k.gable(x0, x1, y0, y1, ze, 7.8, RUSTY.but(col=(0.23, 0.15, 0.095)), SHEETG, 0.6, 0.4, 0.06, "y", OLIVE2, rafters=False)
    patches(k, x0, x1, y0, y1, ze, 7.8, 0.6, 12, OLD, 11)
    bank(k, [(x1 + 0.3, y0 - 0.3), (x1 + 0.3, y1 + 0.3), (x0 - 0.3, y1 + 0.3), (x0 - 0.3, y0 - 0.3)], 1.4, 0.15, 0, [(x1 + 0.3, -6.5, 2.6), (x1 + 0.3, 6.5, 2.6)], seed=7)
    for y in (-8, 0, 8):
        k.cyl((0, y, 7.5), 0.4, 0.4, 0.5, ZN, 10)
        k.cyl((0, y, 8.0), 0.62, 0.1, 0.3, ZN, 10)
    if k.lod < 2:
        k.print_("emblem", (x1 + 0.03, 0, 4.1), *F3, w=2.0)
        for y in (-6.5, 6.5):
            k.beam((x1, y, 5.0), (x1 + 0.9, y, 5.2), 0.05, 0.05, METAL)
            k.cyl((x1 + 0.9, y, 4.95), 0.28, 0.08, 0.25, OLIVE2, 10)


def _container(k, col, mark):
    """20 foot container, long side along x: corrugated walls, corner posts with castings, doors with rods at +x, its number"""
    C, F = St("box", col), St("smooth", tuple(v * 0.85 for v in col))
    k.block(-3.03, 3.03, -1.22, 1.22, 0, 2.6)
    k.quiet += 1
    n = 24 if k.lod == 0 else 0
    for s in (-1, 1):                                                       # long sides: real folds near by
        if n:
            for i in range(n):
                a, d = -2.93 + i * 5.86 / n, 5.86 / n
                for u0, u1, o0, o1 in ((0.0, 0.32, 0.0, 0.0), (0.32, 0.5, 0.0, 0.036), (0.5, 0.82, 0.036, 0.036), (0.82, 1.0, 0.036, 0.0)):
                    q = [(a + u0 * d, s * (1.20 - o0), 0.16), (a + u1 * d, s * (1.20 - o1), 0.16), (a + u1 * d, s * (1.20 - o1), 2.46), (a + u0 * d, s * (1.20 - o0), 2.46)]
                    k.poly(q if s < 0 else q[::-1], St("smooth", col))
        else:
            q = [(-2.93, s * 1.19, 0.16), (2.93, s * 1.19, 0.16), (2.93, s * 1.19, 2.46), (-2.93, s * 1.19, 2.46)]
            k.poly(q if s < 0 else q[::-1], C)
    k.poly([(-2.95, -1.2, 2.55), (2.95, -1.2, 2.55), (2.95, 1.2, 2.55), (-2.95, 1.2, 2.55)], C)
    k.poly([(-2.98, 1.2, 0.1), (-2.98, -1.2, 0.1), (-2.98, -1.2, 2.5), (-2.98, 1.2, 2.5)], C)
    k.poly([(2.98, -1.2, 0.1), (2.98, 1.2, 0.1), (2.98, 1.2, 2.5), (2.98, -1.2, 2.5)], F)
    for x in (-2.98, 2.98):
        for y in (-1.16, 1.16):
            k.box(x - 0.07, x + 0.07, y - 0.07, y + 0.07, 0.0, 2.6, F, bottom=True)
            for z in (0.0, 2.48):
                k.box(x - 0.09, x + 0.09, y - 0.08, y + 0.08, z, z + 0.12, F, bottom=True) if k.lod == 0 else None
        for z in (0.05, 2.46):
            k.box(x - 0.05, x + 0.05, -1.2, 1.2, z, z + 0.12, F, bottom=True)
    for y in (-1.18, 1.18):
        for z in (0.05, 2.46):
            k.box(-3.0, 3.0, y - 0.04, y + 0.04, z, z + 0.12, F, bottom=True)
    if k.lod == 0:
        for s in (-1, 1):                                                   # two doors: seal, four rods with handles and keepers, hinges
            k.box(2.98, 3.01, *sorted((s * 0.02, s * 1.08)), 0.18, 2.44, F, bottom=True)
            for y in (0.30, 0.82):
                k.pipe([(3.05, s * y, 0.12), (3.05, s * y, 2.50)], 0.017, METAL, 6)
                for z in (0.22, 1.35, 2.36):
                    k.box(3.01, 3.075, s * y - 0.04, s * y + 0.04, z, z + 0.05, METAL, bottom=True)
                k.beam((3.075, s * y, 1.12), (3.075, s * (y - 0.24), 1.10), 0.03, 0.015, METAL)
            for z in (0.4, 1.0, 1.6, 2.2):
                k.box(2.99, 3.06, *sorted((s * 1.05, s * 1.16)), z, z + 0.09, F, bottom=True)
        k.box(3.0, 3.004, -0.02, 0.02, 0.18, 2.44, BLACK)
        k.print_(mark, (3.014, 0.56, 2.05), (0, 1, 0), (0, 0, 1), w=0.42)          # between the rods of the door
        for s in (-1, 1):
            k.print_(mark, (1.9, s * 1.206, 2.12), (-s, 0, 0), (0, 0, 1), w=1.55)
    k.quiet -= 1


def container_a(k): _container(k, (0.30, 0.075, 0.045), "cont1")
def container_b(k): _container(k, (0.055, 0.14, 0.24), "cont2")
def container_c(k): _container(k, (0.34, 0.27, 0.13), "cont3")
def container_d(k): _container(k, (0.10, 0.15, 0.085), "cont4")


def crates(k):
    """what stands about on a quay: beans, spare spindles"""
    r = k.rnd
    for x, y, z, s, yaw, p in ((0, 0, 0, 1.2, 4, "beans"), (0.1, 1.35, 0, 1.2, -3, "beans"), (0.05, 0.6, 1.2, 1.2, 9, "up"), (-1.45, 0.4, 0, 1.2, 2, "beans"), (-1.4, 1.8, 0, 1.1, 14, "up")):
        k.push(x, y, z, yaw)
        h = s / 2
        k.box(-h, h, -h, h, 0.08 if k.lod < 2 or z else 0.0, s, WOOD)
        if k.lod < 2:
            for a in (-1, 1):
                k.quiet += 1
                for q in (0.08, s - 0.12):
                    k.box(h, h + 0.03, -h, h, q, q + 0.12, WOOD)
                    k.box(-h - 0.03, -h, -h, h, q, q + 0.12, WOOD)
                k.box(h, h + 0.03, a * (h - 0.06) - 0.06, a * (h - 0.06) + 0.06, 0.08, s, WOOD)
                k.box(-h * 0.8, h * 0.8, a * h * 0.6 - 0.06, a * h * 0.6 + 0.06, 0, 0.08, WOOD)
                k.quiet -= 1
            k.print_(p, (h + 0.034, 0, s * 0.52), *F3, w=s * 0.62)
        k.pop()
    k.box(-0.35, 0.35, -3.6, -0.9, 0.0, 0.55, WOOD)
    k.print_("spare", (0.354, -2.2, 0.3), *F3, w=1.0)


def mole_light(k):
    """small light on the mole: 9 m, ochre and black"""
    k.cyl((0, 0, -3.0), 2.6, 2.3, 3.6, CON2, 16)
    B_ = St("smooth", (0.03, 0.03, 0.03))
    for i in range(5):
        r0, r1 = 1.05 - i * 0.07, 1.05 - (i + 1) * 0.07
        k.cyl((0, 0, 0.6 + i * 1.3), r0, r1, 1.3, OCH if i % 2 == 0 else B_, 16, cap=False)
    k.cyl((0, 0, 7.1), 1.25, 1.25, 0.15, CON2, 16, bottom=True)
    k.quiet += 1
    if k.lod < 2:
        for i in range(10):
            a, b = 2 * math.pi * i / 10, 2 * math.pi * (i + 1) / 10
            k.beam((1.18 * math.cos(a), 1.18 * math.sin(a), 7.25), (1.18 * math.cos(a), 1.18 * math.sin(a), 8.15), 0.03, 0.03, DARKM)
            k.beam((1.18 * math.cos(a), 1.18 * math.sin(a), 8.15), (1.18 * math.cos(b), 1.18 * math.sin(b), 8.15), 0.035, 0.035, DARKM)
    k.cyl((0, 0, 7.25), 0.5, 0.5, 1.1, Glow((1.0, 0.30, 0.10), 1.2), 12, cap=False)
    k.lathe((0, 0, 8.35), [(0.72, 0.0), (0.70, 0.08), (0.35, 0.45), (0.06, 0.6), (0.0, 0.9)], B_, 14)
    k.quiet -= 1
    k.box(0.72, 1.06, -0.45, 0.45, 0.6, 2.6, OLIVE2)
    if k.lod < 2:
        k.plate("swim", (0, 3.0, 1.0), *F3, w=1.6)
        for y in (2.4, 3.6):
            k.box(-0.08, -0.03, y - 0.03, y + 0.03, -0.5, 1.4, METAL)


# ------------------------------------------------------------------ motor pool ---
def tools(k, x, y, seed):
    """what hangs on a tool board (front at x, looks to +x): spanners, screwdrivers, pliers, saw blades, their outlines painted behind them"""
    k.quiet += 1
    M, W_, SH = METAL.but(dirt=False), St("wood", (0.85, 0.6, 0.35), dirt=False), St("smooth", (0.10, 0.09, 0.08), dirt=False)
    disc = lambda c, r, st, n=10, d=0.012: k.cyl((c[0], c[1], c[2]), r, r, d, st, n, axis="x")      # noqa: E731
    for i in range(8):                                                          # ring spanners, large to small
        q, h = y - 2.0 + i * 0.17, 0.42 - 0.035 * i
        k.box(x, x + 0.010, q - 0.012, q + 0.012, 2.30 - h, 2.30, M, bottom=True)
        disc((x, q, 2.30), 0.034 - 0.0025 * i, M)
        disc((x, q, 2.30 - h), 0.030 - 0.0025 * i, M)
        disc((x + 0.002, q, 2.30), 0.017 - 0.001 * i, SH)
    for i in range(7):                                                          # screwdrivers
        q, h = y - 0.52 + i * 0.13, 0.20 - 0.015 * i
        k.cyl((x + 0.03, q, 2.18), 0.018, 0.015, 0.11, (REDL, OCH, REDL)[(i + seed) % 3].but(dirt=False), 8, bottom=True)
        k.cyl((x + 0.03, q, 2.18 - h), 0.005, 0.005, h, M, 5, bottom=True)
        k.box(x, x + 0.045, q - 0.03, q + 0.03, 2.165, 2.18, SH, bottom=True)
    for i in range(3):                                                          # pliers
        q = y + 0.55 + i * 0.24
        for s in (-1, 1):
            k.pipe([(x + 0.012, q + s * 0.008, 2.24), (x + 0.012, q + s * 0.032, 2.14), (x + 0.012, q + s * 0.022, 2.02)], 0.010, (REDL, OLIVE, REDL)[i].but(dirt=False), 6)
            k.beam((x + 0.012, q + s * 0.012, 2.24), (x + 0.012, q + s * 0.004, 2.33), 0.018, 0.012, M)
        disc((x + 0.004, q, 2.245), 0.017, M, 8, 0.02)
    for i in range(2):                                                          # hacksaws
        q = y + 1.45 + i * 0.36
        k.pipe([(x + 0.012, q - 0.13, 2.10), (x + 0.012, q - 0.13, 2.32), (x + 0.012, q + 0.13, 2.32), (x + 0.012, q + 0.13, 2.06)], 0.008, REDL.but(dirt=False), 6)
        k.box(x + 0.010, x + 0.014, q - 0.13, q + 0.13, 2.095, 2.115, M, bottom=True)
        k.box(x, x + 0.03, q + 0.11, q + 0.15, 1.95, 2.08, W_, bottom=True)
    for i in range(3):                                                          # hammers
        q = y - 1.9 + i * 0.3
        k.box(x + 0.012, x + 0.032, q - 0.012, q + 0.012, 1.36, 1.68, W_, bottom=True)
        k.box(x + 0.002, x + 0.042, q - 0.07, q + 0.05, 1.66, 1.70 + 0.01 * i, SH, bottom=True)
    for i in range(9):                                                          # sockets on a rail
        q = y - 0.7 + i * 0.09
        k.cyl((x + 0.03, q, 1.60), 0.014 + 0.002 * (i % 5), 0.014 + 0.002 * (i % 5), 0.05, M, 8, bottom=True)
    k.box(x, x + 0.05, y - 0.78, y + 0.10, 1.585, 1.60, SH, bottom=True)
    for i, r in enumerate((0.11, 0.09, 0.07)):                                  # V-belts, a coil of wire
        c = (x + 0.02, y + 0.55 + i * 0.32, 1.60)
        k.pipe([(c[0], c[1] + r * math.sin(t), c[2] + r * 1.25 * math.cos(t)) for t in [2 * math.pi * j / 14 for j in range(15)]], 0.009, (SH, SH, OCH.but(dirt=False))[i], 5)
    k.box(x, x + 0.03, y + 1.55, y + 2.05, 1.45, 1.85, WHITE.but(dirt=False), bottom=True)
    k.quiet -= 1


def lift(k, x, y):
    """car lift with two posts, arms half up, a gearbox on a board between them"""
    k.quiet += 1
    Y_, D_ = St("smooth", (0.55, 0.36, 0.04), dirt=False), DARKM
    for s in (-1, 1):
        c = y + s * 1.45
        k.box(x - 0.32, x + 0.32, c - 0.24, c + 0.24, 0.02, 0.05, D_)
        k.box(x - 0.16, x + 0.16, *sorted((c + s * 0.10, c + s * 0.14)), 0.05, 2.9, Y_)                 # post: a channel, open to the middle
        for e in (-1, 1):
            k.box(*sorted((x + e * 0.13, x + e * 0.17)), *sorted((c - s * 0.12, c + s * 0.14)), 0.05, 2.9, Y_)
        k.cyl((x, c, 0.06), 0.028, 0.028, 2.8, METAL, 8)                                             # spindle
        k.box(x - 0.22, x + 0.22, *sorted((c - s * 0.20, c + s * 0.04)), 1.05, 1.55, D_, bottom=True)     # carriage and its arms
        for e in (-1, 1):
            t = Vector((x + e * 1.05, c - s * 0.85, 1.12))
            k.beam((x + e * 0.15, c - s * 0.18, 1.12), t, 0.10, 0.09, Y_)
            k.cyl((t.x, t.y, 1.12), 0.07, 0.07, 0.13, RUBBER, 10)
        k.box(x - 0.18, x + 0.18, *sorted((c + s * 0.14, c + s * 0.34)), 1.3, 1.75, GREY, bottom=True) if s < 0 else None
        k.quiet -= 1
        k.block(x - 0.32, x + 0.32, c - 0.24, c + 0.24, 0, 2.9)
        k.quiet += 1
    k.box(x - 0.12, x + 0.12, y - 1.55, y + 1.55, 2.9, 3.05, Y_, bottom=True)
    for i in range(5):
        k.box(x - 0.13, x + 0.13, y - 1.2 + i * 0.5, y - 0.95 + i * 0.5, 2.905, 3.06, D_, bottom=True)
    k.quiet -= 1


def workshop(k):
    """open workshop: steel frame 30 x 16, three bays to the front, pit, crane rail, light inside"""
    x0, x1, y0, y1, ze = -8.0, 8.0, -15.0, 15.0, 6.0
    k.eave = ze
    k.box(x0 - 0.4, x1 + 0.4, y0 - 0.4, y1 + 0.4, -0.9, -0.03, CON2)
    for q_ in ((x0 - 0.45, x0 - 0.01, y0 - 0.45, y1 + 0.45), (x1 + 0.01, x1 + 0.45, y0 + 0.25, y1 - 0.25), (x0, x1, y0 - 0.45, y0 - 0.01), (x0, x1, y1 + 0.01, y1 + 0.45)):
        k.box(*q_, -0.5, 0.03, CON2)                                            # outside 3 cm higher: at 0 it flickered against the ground beside it
    k.quiet += 1
    side = [win(u, 2.6, 1.0, 3.6) for u in (4, 8, 12)]
    k.wall((x1, y1), (x0, y1), 0.0, ze, SHEETG, side, 0.1, OLIVE2)
    k.wall((x0, y0), (x1, y0), 0.0, ze, SHEETG, side, 0.1, OLIVE2)
    k.wall((x0, y1), (x0, y0), 0.0, ze, SHEETG, [win(u, 2.6, 1.0, 3.6) for u in (3, 9, 15, 21, 27)], 0.1, OLIVE2)
    bays = ((-14.4, -5.4), (-4.5, 4.5), (5.4, 14.4))
    ys = [y0] + [v for b in bays for v in b] + [y1]
    for a, b in zip(ys[::2], ys[1::2]):
        k.poly([(x1, a, 0), (x1, b, 0), (x1, b, ze), (x1, a, ze)], SHEETG)
    k.poly([(x1, y0, 4.9), (x1, y1, 4.9), (x1, y1, ze), (x1, y0, ze)], SHEETG)
    k.quiet -= 1
    for a, b, c, d in ((x0, x1, y1 - 0.2, y1), (x0, x1, y0, y0 + 0.2), (x0, x0 + 0.2, y0, y1)):
        k.block(a, b, c, d, 0, ze)
    for a, b in zip(ys[::2], ys[1::2]):
        k.block(x1 - 0.3, x1, a, b, 0, ze)
    k.gable(x0, x1, y0, y1, ze, 8.6, ZINC, SHEETG, 0.6, 0.4, 0.06, "y", OLIVE2, rafters=False)
    patches(k, x0, x1, y0, y1, ze, 8.6, 0.6, 13, [(0.27, 0.125, 0.065), (0.27, 0.28, 0.27), (0.44, 0.45, 0.44), (0.24, 0.16, 0.10)], 14)
    bank(k, [(x1 + 0.02, y0 - 0.02), (x1 + 0.02, y1 + 0.02), (x0 - 0.02, y1 + 0.02), (x0 - 0.02, y0 - 0.02)], 1.9, 0.28, 0, [(x1 + 0.02, y, 4.6) for y in (-10, 0, 10)], seed=5)
    k.plate("workshop", (x1 + 0.08, 0, 5.5), *F3, w=4.6)
    k.eave = None
    if k.lod < 2:
        for b in bays:                                                         # rolled-up gates
            k.cyl((x1 - 0.45, b[0], 5.0), 0.34, 0.34, b[1] - b[0], SHEETG, 12, axis="y")
            for y in b:
                k.box(x1 - 0.05, x1 + 0.06, y - 0.12, y + 0.12, 0, 4.9, St("smooth", (0.55, 0.36, 0.04)))
    if k.lod == 2:
        k.quiet += 1
        k.box(x1 - 0.6, x1 - 0.5, y0 + 0.3, y1 - 0.3, 0, 4.9, St("smooth", (0.10, 0.10, 0.085), dirt=False))
        k.quiet -= 1
        return
    k.inside = True
    k.quiet += 1
    I, Fl = St("f_steel", (0.36, 0.38, 0.33), dirt=False), St("concrete", (0.25, 0.245, 0.235), dirt=False)
    e = 0.12
    k.poly([(x1, y0, 0.02), (x1, y1, 0.02), (x0, y1, 0.02), (x0, y0, 0.02)], Fl)
    k.poly([(x1, y0 + e, 0), (x0, y0 + e, 0), (x0, y0 + e, ze), (x1, y0 + e, ze)], I)
    k.poly([(x0, y1 - e, 0), (x1, y1 - e, 0), (x1, y1 - e, ze), (x0, y1 - e, ze)], I)
    k.poly([(x0 + e, y0, 0), (x0 + e, y1, 0), (x0 + e, y1, ze), (x0 + e, y0, ze)], I)
    k.poly([(x1 - e, y1, 4.9), (x1 - e, y0, 4.9), (x1 - e, y0, ze), (x1 - e, y1, ze)], I)
    for s in (-1, 1):
        q = [(s * 8, y0, ze), (s * 8, y1, ze), (0, y1, 8.5), (0, y0, 8.5)]
        k.poly(q if s < 0 else q[::-1], I)
        k.poly([(-8, s * (15 - e), ze), (8, s * (15 - e), ze), (0, s * (15 - e), 8.5)][::-1 if s < 0 else 1], I)
    for y in range(-12, 13, 6):                                                # frames
        for s in (-1, 1):
            k.box(*sorted((s * 7.85, s * 7.55)), y - 0.1, y + 0.1, 0, ze, STEEL)
            k.beam((s * 7.7, y, ze), (0, y, 8.35), 0.2, 0.28, STEEL)
        k.beam((-7.6, y, ze), (7.6, y, ze), 0.12, 0.2, STEEL)
    k.quiet -= 1
    for y in (-10, 0, 10):
        for x in (-4, 3):
            k.tube(x, y, 6.0, "y", 2.0, 4.5)
    # benches along the back, tool wall, tyres, engine on a stand, drums
    for y in (-11, -5.5, 5.5, 11):
        k.workbench(x0 + 0.70, y, 0.02, 4.4, 0.86, 0.90, seed=int(y))
        k.quiet += 1
        k.box(x0 + 0.14, x0 + 0.18, y - 2.2, y + 2.2, 1.2, 2.5, St("wood", dirt=False))
        tools(k, x0 + 0.19, y, int(y * 2))
        k.quiet -= 1
    k.block(-5.1, -1.4, 13.3, 14.5, 0, 1.2)
    k.box(-1.3, 1.3, -13.9, -13.1, 0.02, 0.5, DARKM)
    k.quiet += 1
    k.box(-0.8, 0.8, -13.8, -13.2, 0.5, 1.2, St("smooth", (0.12, 0.20, 0.13), dirt=False))
    for i in range(4):
        k.cyl((-0.6 + i * 0.4, -13.5, 1.2), 0.1, 0.1, 0.2, METAL, 8)
    lift(k, 2.4, 9.6)
    for (x, y, w_, l_, s_) in ((1.9, -9.3, 0.9, 0.5, 1), (0.5, -6.4, 0.5, 0.8, 2), (2.4, 9.9, 1.0, 0.7, 3), (-3.3, 3.2, 0.6, 0.4, 4), (0.8, -12.3, 0.7, 0.35, 5), (-5.6, -9.6, 0.4, 0.5, 6), (5.9, 4.6, 0.35, 0.6, 7)):        # oil on the floor
        for f_, c_, z_ in ((1.0, 0.115, 0.024), (0.72, 0.065, 0.027), (0.40, 0.030, 0.030)):
            k.poly([(x + w_ * f_ * math.cos(t) * (1 + 0.16 * math.sin(2 * t + s_) + 0.10 * math.sin(3 * t + 2 * s_)), y + l_ * f_ * math.sin(t) * (1 + 0.14 * math.sin(2 * t + 1.7 * s_) + 0.08 * math.sin(3 * t)), z_) for t in [2 * math.pi * i / 48 for i in range(48)]], St("f_floor", (c_, c_ * 0.96, c_ * 0.9), dirt=False))
    for y, col in ((-8.2, REDL), (8.3, OCH)):                                         # air hoses on their hooks, one end on the floor
        k.box(x0 + 0.12, x0 + 0.20, y - 0.05, y + 0.05, 1.75, 1.85, DARKM, bottom=True)
        for i in range(4):
            k.pipe([(x0 + 0.17 + 0.03 * i, y + (0.24 + 0.02 * i) * math.sin(t), 1.52 + (0.30 + 0.015 * i) * math.cos(t)) for t in [2 * math.pi * j / 16 for j in range(17)]], 0.014, col, 6)
        k.pipe([(x0 + 0.25, y + 0.26, 1.45), (x0 + 0.35, y + 0.30, 0.6), (x0 + 0.7, y + 0.36, 0.05), (x0 + 1.5, y + 0.7, 0.04), (x0 + 2.1, y + 0.2, 0.04), (x0 + 2.7, y + 0.5, 0.04)], 0.014, col, 6)
    for y in (-13.5, -3.0, 3.0, 13.2):                                                # conduits, sockets, light switches
        k.pipe([(x0 + 0.16, y, 5.9), (x0 + 0.16, y, 1.35)], 0.015, METAL, 6)
        k.box(x0 + 0.13, x0 + 0.21, y - 0.08, y + 0.08, 1.15, 1.40, GREY, bottom=True)
    k.pipe([(x0 + 0.22, -14.8, 5.7), (x0 + 0.22, 14.8, 5.7)], 0.05, REDL, 8)
    # pit in the middle bay
    k.poly([(6.0, -0.55, 0.03), (6.0, 0.55, 0.03), (-1.0, 0.55, 0.03), (-1.0, -0.55, 0.03)], St("smooth", (0.02, 0.02, 0.02), dirt=False))
    for s in (-1, 1):
        k.box(-1.0, 6.0, *sorted((s * 0.55, s * 0.68)), 0.02, 0.05, St("smooth", (0.55, 0.36, 0.04), dirt=False))
    k.box(-7.85, 7.6, -9.4, -9.1, 5.3, 5.62, OCH, bottom=True)                    # crane rail with a hook, hung from the roof
    for x in (-7.4, -3.7, 0.0, 3.7, 7.2):
        zt = 5.95 + 2.6 * (1 - abs(x) / 8.0)
        for s in (-1, 1):
            k.beam((x, -9.25 + s * 0.10, 5.60), (x, -9.25 + s * 0.42, zt), 0.06, 0.06, OLIVE2, up=(1, 0, 0))
        k.box(x - 0.12, x + 0.12, -9.45, -9.05, 5.60, 5.66, DARKM, bottom=True)
    k.box(1.6, 2.2, -9.5, -9.0, 4.9, 5.3, DARKM, bottom=True)
    k.pipe([(1.9, -9.25, 4.9), (1.9, -9.25, 2.6)], 0.02, METAL, 4)
    k.box(1.8, 2.0, -9.35, -9.15, 2.3, 2.6, OCH, bottom=True)
    for s in (-1, 1):                                                       # slings down to the engine
        k.pipe([(1.9, -9.25, 2.32), (1.9 + s * 0.2, -9.25 + s * 0.1, 2.0)], 0.012, METAL, 5)
    k.quiet -= 1
    k.plate("smoke", (x0 + 0.24, 3.0, 3.0), (0, 1, 0), (0, 0, 1), w=2.2)
    from fort_desk import switchgear
    switchgear(k, x0 + 0.13, -1.9, 0.95, 0, 4.7)
    k.inside = False
    surround(k, x0 - 0.45, x1 + 0.45, y0 - 0.45, y1 + 0.45, 2.4, None, 0.010)


def fuel_tanks(k):
    """two lying tanks in a concrete tray, pump at the front"""
    k.box(-6.0, 4.0, -5.0, 5.0, -0.6, 0.08, CON2)
    for a, b, c, d in ((-6.0, -5.75, -5, 5), (3.75, 4.0, -5, 5), (-5.75, 3.75, -5, -4.75), (-5.75, 3.75, 4.75, 5)):
        k.box(a, b, c, d, 0.08, 0.75, CON2)
    T = St("smooth", (0.30, 0.32, 0.22))
    for y in (-2.2, 2.2):
        k.cyl((-4.6, y, 1.95), 1.45, 1.45, 7.0, T, 24, axis="x", cap=False)
        for x, s in ((-4.6, -1), (2.4, 1)):
            k.cyl((x if s > 0 else x - 0.4, y, 1.95), 1.45 if s > 0 else 0.75, 0.75 if s > 0 else 1.45, 0.4, T, 24, axis="x", cap=True, bottom=True)
        for x in (-3.4, 1.2):
            k.box(x - 0.2, x + 0.2, y - 1.1, y + 1.1, 0.08, 0.95, CON2)
        k.cyl((-1.0, y, 3.35), 0.35, 0.35, 0.25, STEEL, 12)
        if k.lod < 2:
            for x in (-3.4, 1.2):
                k.cyl((x - 0.06, y, 1.95), 1.47, 1.47, 0.12, STEEL, 24, axis="x", cap=False)
            k.pipe([(2.0, y, 0.7), (4.6, y, 0.7), (4.6, 0, 0.7), (5.2, 0, 0.7)], 0.06, REDL, 6)
    k.plate("fuel", (2.83, 2.2, 1.95), *F3, w=1.35)
    k.plate("smoke", (2.83, -2.2, 1.95), *F3, w=1.35)
    k.box(4.9, 5.5, -0.5, 0.5, -0.2, 0.15, CON2)
    k.box(5.0, 5.4, -0.35, 0.35, 0.15, 1.65, REDL)
    if k.lod < 2:
        k.quiet += 1
        k.box(5.4, 5.42, -0.24, 0.24, 1.05, 1.45, St("smooth", (0.7, 0.7, 0.65), dirt=False))
        k.pipe([(5.3, 0.35, 1.2), (5.4, 0.6, 0.6), (5.35, 0.55, 0.2), (5.3, 0.45, 0.5), (5.35, 0.40, 0.95)], 0.025, RUBBER, 5)
        k.quiet -= 1


def carport(k):
    """open shed for four lorries, 20 x 9"""
    for y in (-10, -5, 0, 5, 10):
        for x, h in ((-4.3, 3.7), (4.3, 4.6)):
            k.box(x - 0.1, x + 0.1, y - 0.1, y + 0.1, -0.5, h, OLIVE2)
        if k.lod < 2:
            k.beam((-4.4, y, 3.7), (4.6, y, 4.62), 0.12, 0.2, OLIVE2)
            k.beam((4.3, y, 3.6), (3.2, y, 4.45), 0.07, 0.07, OLIVE2)
    k.push(yaw=180)
    k.lean(-5.2, 5.0, -10.5, 10.5, 4.80, 3.75, ZINC.but(col=(0.29, 0.28, 0.25)), 0.06, OLIVE2, rafters=False)
    k.pop()
    k.poly([(-4.35, 10.0, 0.3), (-4.35, -10.0, 0.3), (-4.35, -10.0, 3.7), (-4.35, 10.0, 3.7)], SHEETG)
    k.poly([(-4.30, -10.0, 0.3), (-4.30, 10.0, 0.3), (-4.30, 10.0, 3.7), (-4.30, -10.0, 3.7)], SHEETG, ao=0.5)
    k.block(-4.45, -4.25, -10, 10, 0, 3.7)


def tyres(k):
    r = k.rnd
    for x, y, n in ((0, 0, 5), (1.15, 0.2, 4), (0.4, 1.1, 3), (1.6, 1.3, 1)):
        if k.lod == 1:                                                                         # every tyre with its round shoulders, the hole of the upper one
            k.lathe((x, y, 0), [q for i in range(n) for q in ((0.42, 0.27 * i + 0.01), (0.52, 0.27 * i + 0.07), (0.52, 0.27 * i + 0.20), (0.42, 0.27 * i + 0.26))] + [(0.31, 0.27 * n - 0.03)], RUBBER, 14)
            k.cyl((x, y, 0.1), 0.32, 0.32, 0.27 * n - 0.16, St("smooth", (0.004, 0.004, 0.004), dirt=False), 10)
        elif k.lod:
            k.cyl((x, y, 0), 0.52, 0.52, 0.27 * n, RUBBER, 12)
        if not k.lod:
            for i in range(n):
                k.push(x + r.uniform(-0.05, 0.05), y + r.uniform(-0.05, 0.05), 0.135 + i * 0.27, r.uniform(0, 90), 0, 90)
                k.tyre(0, 0, 0, 0.52, 0.26, RUBBER)
                k.pop()


# ------------------------------------------------------------------ launcher positions ---
@quiet
def gabion(k, x, y, yaw, L, h=1.9, w=1.25):
    """earth-filled baskets, open at the top"""
    k.push(x, y, 0, yaw)
    k.quiet -= 1
    k.block(-L / 2, L / 2, -w / 2, w / 2, -0.3, h)
    k.quiet += 1
    n = max(1, round(L / 1.25))
    r = k.rnd
    for i in range(n):
        a, b = -L / 2 + L * i / n, -L / 2 + L * (i + 1) / n
        g = r.uniform(0.85, 1.12)
        st = BAG.but(col=tuple(c * g for c in (0.37, 0.31, 0.21)))
        if k.lod == 0:                                                         # every cell bulges a little
            m = (a + b) / 2
            for s in (-1, 1):
                Y = s * w / 2
                q = [(a, Y, -0.3), (m, Y + s * 0.11, -0.3), (b, Y, -0.3), (b, Y, h * 0.5), (m, Y + s * 0.13, h * 0.5), (a, Y, h * 0.5), (a, Y * 0.97, h), (m, Y + s * 0.04, h), (b, Y * 0.97, h)]
                for f in ((0, 1, 4, 5), (1, 2, 3, 4), (5, 4, 7, 6), (4, 3, 8, 7)):
                    p = [q[t] for t in f]
                    k.poly(p if s < 0 else p[::-1], st, smooth=True)
            k.beam((a, -w / 2 - 0.01, 0), (a, -w / 2 - 0.01, h), 0.03, 0.02, METAL)
            k.beam((a, w / 2 + 0.01, 0), (a, w / 2 + 0.01, h), 0.03, 0.02, METAL)
            t = [(a, -w / 2, h - 0.08), (b, -w / 2, h - 0.08), (b, w / 2, h - 0.08), (a, w / 2, h - 0.08)]
            c = (m, r.uniform(-0.1, 0.1), h + r.uniform(0.05, 0.25))
            for j in range(4):
                k.poly([t[j], t[(j + 1) % 4], c], EARTH, smooth=True)
        else:
            k.box(a, b, -w / 2, w / 2, -0.3, h, st, top=False)
            k.poly([(a, -w / 2, h), (b, -w / 2, h), (b, w / 2, h), (a, w / 2, h)], EARTH)
    for s in (-1, 1):
        p = [(s * L / 2, -w / 2, -0.3), (s * L / 2, w / 2, -0.3), (s * L / 2, w / 2, h), (s * L / 2, -w / 2, h)]
        k.poly(p if s > 0 else p[::-1], BAG.but(col=(0.36, 0.30, 0.20)))
    k.pop()


def emplacement(k):
    """where a launcher is parked: concrete pad, low ring of gabions with grass, gap towards +x (the road), and the corner its crew has made cosy.
    The launcher stands at the origin."""
    R, n, h = 12.5, 16, 1.15
    k.box(-6.96, 6.96, -6.96, 6.96, -2.0, -0.02, PAVE.but(col=(0.11, 0.095, 0.075)))
    k.block(-7, 7, -7, 7, -2.0, 0.05)
    k.quiet += 1
    k.box(6.9, 16.3, -3.1, 3.1, -2.5, -0.03, PAVE.but(col=(0.11, 0.095, 0.075)))
    if k.lod < 2:
        pavement(k, -7, 7, -7, 7, 0.045, 4, 4, PAVE.but(col=(0.20, 0.195, 0.175)), 0.30, 0.16)
        pavement(k, 7.02, 16.5, -3.2, 3.2, 0.038, 3, 2, PAVE.but(col=(0.19, 0.185, 0.165)), 0.65, 0.16)
        dust(k, [(7.0, -7.0), (7.0, 7.0), (-7.0, 7.0), (-7.0, -7.0)], 0.064, 0.4, 0.8)
        dust(k, [(7.4, 3.15), (16.5, 3.15), (16.5, -3.15), (7.4, -3.15)], 0.060, 0.4, 0.8, False)
        for i in range(26 if k.lod == 0 else 0):                                     # broken pieces along the edges
            t = k.rnd.uniform(-1, 1)
            x, y = ((16.6 + k.rnd.uniform(-0.1, 0.5), 3.2 * t) if i % 3 == 0 else (7 + 9.5 * abs(t), math.copysign(3.3 + k.rnd.uniform(0, 0.35), t)) if i % 3 == 1 else (7.15 + k.rnd.uniform(0, 0.4), math.copysign(3.6 + 3.2 * abs(t), t)))
            d = k.rnd.uniform(0.05, 0.16)
            k.push(x, y, 0, k.rnd.uniform(0, 360))
            k.loft([[(-d, -d * 0.7, -0.03), (d, -d * 0.6, -0.03), (d * 0.8, d * 0.7, -0.03), (-d * 0.7, d * 0.6, -0.03)], [(-d * 0.8, -d * 0.5, d * 0.5), (d * 0.7, -d * 0.45, d * 0.65), (d * 0.6, d * 0.5, d * 0.55), (-d * 0.6, d * 0.45, d * 0.4)]], PAVE, smooth=False, ends=(False, True))
            k.pop()
    else:
        k.box(-7, 7, -7, 7, -2.0, 0.05, PAVE.but(col=(0.20, 0.195, 0.175)))
        k.box(6.9, 16.5, -3.2, 3.2, -2.5, 0.04, PAVE.but(col=(0.19, 0.185, 0.165)))
    for s in (-1, 1):
        k.box(-6.8, 6.8, *sorted((s * 6.6, s * 6.8)), 0.05, 0.058, St("smooth", (0.55, 0.36, 0.04)))
        k.box(*sorted((s * 6.6, s * 6.8)), -6.8, 6.8, 0.05, 0.058, St("smooth", (0.55, 0.36, 0.04)))
    k.quiet -= 1
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        if abs(math.atan2(math.sin(a), math.cos(a))) < 0.36:
            continue
        L = 2 * R * math.tan(math.pi / n)
        k.push(R * math.cos(a), R * math.sin(a), 0, math.degrees(a) + 90)                         # own x along the wall, +y towards the launcher
        k.block(-L / 2, L / 2, -0.6, 0.35, -0.3, h)
        k.quiet += 1
        r = k.rnd
        if abs(math.atan2(math.sin(a), math.cos(a))) < 1.0:                                      # near the entrance no earth is heaped against it: a crib of planks on both sides, filled up
            k.box(-L / 2 + 0.02, L / 2 - 0.02, -0.52, 0.09, -0.6, h - 0.06, EARTH)
            for j in range(5 if k.lod == 0 else 1):
                p_ = 5 if k.lod == 0 else 1
                g = r.uniform(0.62, 1.05)
                k.box(-L / 2 + 0.008, L / 2 - 0.008, -0.60, -0.525, -0.35 + (h + 0.30) * j / p_, -0.35 + (h + 0.30) * (j + 1) / p_ - 0.02, St("wood", (0.60 * g, 0.50 * g, 0.40 * g)), bottom=True)
        if k.lod == 0:
            c = 5
            for j in range(c):                                                                     # planks of uneven length, height and distance
                z0_, z1_ = -0.12 + (h + 0.06) * j / c, -0.12 + (h + 0.06) * (j + 1) / c - r.uniform(0.012, 0.030)
                e = -L / 2 + (0.0 if j % 2 else L * 0.36)
                for u, v in ((-L / 2, e), (e, L / 2)):
                    if v - u > 0.2:
                        g = r.uniform(0.62, 1.05)
                        d = r.uniform(-0.018, 0.018)
                        k.box(u + 0.008, v - 0.008, d + 0.10, d + 0.175, z0_, z1_, St("wood", (0.60 * g, 0.50 * g, 0.40 * g)), bottom=True)
            for j in range(4):                                                                     # posts of round timber, cut at a slant
                u, t = -L / 2 + L * (j + 0.5) / 4 + r.uniform(-0.07, 0.07), r.uniform(0.10, 0.30)
                k.cyl((u, 0.27, -0.5), 0.105, 0.095, h + t + 0.5, St("wood", (0.46, 0.36, 0.27)), 9)
            for q in (-0.03, -0.60):                                                               # beam on top, anchor beam in the earth
                k.box(-L / 2 - 0.05, L / 2 + 0.05, q, q + 0.25, h - 0.10, h + 0.06 + (q > -0.1) * 0.03, St("wood", (0.50, 0.40, 0.30)), bottom=True)
            for u in (-L / 4, L / 4):
                k.box(u - 0.07, u + 0.07, -0.60, 0.16, h - 0.02, h + 0.10, St("wood", (0.44, 0.35, 0.26)), bottom=True)
        else:
            k.box(-L / 2 - 0.05, L / 2 + 0.05, -0.05, 0.18, -0.3, h + 0.06, St("wood", (0.50, 0.41, 0.32)))
        k.quiet -= 1
        k.pop()
    # earth heaped against it, one piece with rounded ends and an uneven edge
    k.quiet += 1
    m = 40 if k.lod == 0 else 20
    a0 = 0.40
    J = []
    for i in range(m + 1):
        t = i / m
        a = a0 + (2 * math.pi - 2 * a0) * t
        e_ = 2 * math.pi / n                                                                       # the wall has corners: a point on each of them, else the earth came through the planks there
        a = round(a / e_) * e_ if 0 < i < m and abs(a - round(a / e_) * e_) <= math.pi * (1 - a0 / math.pi) / m else a
        w_ = R / math.cos((a / e_ % 1.0 - 0.5) * e_) - R
        f = min(1.0, 8 * t, 8 * (1 - t)) ** 0.5
        u = math.sin(i * 2.3) * 0.18 + math.sin(i * 0.9) * 0.15
        v_ = 0.9 * math.sin(i * 1.31 + 0.6) + 0.6 * math.sin(i * 2.9)                             # tongues of earth, no even ring
        J.append([((R + d) * math.cos(a), (R + d) * math.sin(a), z) for d, z in ((w_ + 0.02, -0.4), (w_ + 0.04, (h - 0.05) * f), (0.95, (h - 0.02 + 0.5 * u) * f), (2.1 + u, (0.60 + u) * f), (3.6 + 2.2 * u, (0.17 + 0.3 * u) * f - 0.03), (5.2 + 3.0 * u + v_, -0.20), (8.6 + v_, -2.6))])
    for A, B in zip(J[:-1], J[1:]):
        for j in range(6):
            F = (1.0, 1.0, 1.0, 0.62, 0.12, 0.0, 0.0)
            k.poly([A[j], A[j + 1], B[j + 1], B[j]], EARTH, smooth=True, ao=1.0, fall=[F[j], F[j + 1], F[j + 1], F[j]])
    k.quiet -= 1
    for s in (-1, 1):
        a = s * 0.30
        k.push(R * math.cos(a), R * math.sin(a), 0, math.degrees(a) + 90)
        for z, L in ((0.0, 2.3), (0.55, 1.5)):
            bags(k, s * 0.35, 0, L, 0.6, 0, z)
        bags(k, s * -0.2, -0.75, 1.6, 0.6, 0)
        bags(k, s * 0.2, 0.75, 1.9, 0.6, 0)
        k.pop()
    # hut of the crew
    k.push(-9.0, 6.4, 0, -35)
    k.box(-1.7, 1.7, -2.1, 2.1, -0.4, 0.12, WOOD)
    k.eave = 2.3
    k.body(-1.5, 1.5, -1.9, 1.9, 0.12, 2.3, SHEETG, {"x+": [win(1.1, 1.0, 0.9, 1.1), dict(u=2.7, z=0.14, w=0.95, h=2.0, kind="door", leaf=OLIVE)], "y-": [win(1.5, 1.2, 0.9, 1.1)]}, trim=OLIVE2)
    k.eave = None
    k.gable(-1.5, 1.5, -1.9, 1.9, 2.3, 3.0, ROOFG, SHEETG, 0.5, 0.3, 0.05, "y", OLIVE2, rafters=False)
    k.pop()
    # ammunition boxes have become a table and two benches; deckchairs, parasol, vegetable bed
    k.push(-6.4, -8.2, 0, 52)
    for y, z in ((0, 0.72), (-0.95, 0.42), (0.95, 0.42)):
        k.box(-1.5, 1.5, y - 0.3, y + 0.3, 0.02, z, OLIVE)
        if k.lod < 2:
            k.quiet += 1
            for q in (-1.1, 0, 1.1):
                k.box(q - 0.04, q + 0.04, y - 0.32, y + 0.32, 0.02, z + 0.015, OLIVE2)
            k.quiet -= 1
    k.pop()
    if k.lod < 2:
        for x, y, yaw, c in ((-9.6, 0.6, 15, (0.55, 0.16, 0.05)), (-9.5, -1.4, -8, (0.10, 0.26, 0.36))):
            deckchair(k, x, y, yaw, c)
        k.cyl((-10.0, -0.4, 0), 0.03, 0.03, 2.3, WOOD, 6)
        k.quiet += 1
        for i in range(8):
            a, b = math.pi / 4 * i, math.pi / 4 * (i + 1)
            t = [(-10.0 + 1.5 * math.cos(q), -0.4 + 1.5 * math.sin(q), 1.95) for q in (a, b)] + [(-10.0, -0.4, 2.4)]
            c = St("cloth", (0.62, 0.55, 0.40) if i % 2 else (0.60, 0.31, 0.045))
            k.poly(t, c)
            k.poly(t[::-1], c, ao=0.6)
        for i in range(3):                                      # beans on poles, of course
            for j in range(5):
                x, y = -4.6 + j * 0.6, 8.6 + i * 0.6
                k.beam((x, y, 0), (x + 0.05, y, 1.6), 0.03, 0.03, WOOD)
                for q in range(3 if k.lod == 0 else 1):
                    k.cyl((x, y, 0.35 + q * 0.4), 0.16, 0.10, 0.34, St("cloth", (0.06, 0.13, 0.035)), 6)
        k.quiet -= 1
        k.plate("danger", (14.6, 5.4, 1.5), *F3, w=2.0)
        for y in (4.7, 6.1):
            k.box(14.5, 14.56, y - 0.03, y + 0.03, -0.3, 1.8, METAL)


@quiet
def deckchair(k, x, y, yaw, col):
    k.push(x, y, 0, yaw)
    for s in (-0.28, 0.28):
        k.beam((0.55, s, 0.0), (-0.50, s, 0.95), 0.035, 0.035, WOOD)
        k.beam((-0.45, s, 0.0), (0.45, s, 0.45), 0.035, 0.035, WOOD)
    C = St("cloth", col)
    P = [(0.45, 0.45), (0.15, 0.24), (-0.15, 0.36), (-0.50, 0.95)]
    for (a, z0), (b, z1) in zip(P[:-1], P[1:]):
        q = [(a, -0.26, z0), (a, 0.26, z0), (b, 0.26, z1), (b, -0.26, z1)]
        k.poly(q, C)
        k.poly(q[::-1], C)
    k.pop()


# ------------------------------------------------------------------ summit ---
def _dome(r, z0, rows, n):
    """rings of a sphere that stands on a wall"""
    a0 = math.asin(-0.42)
    return [[(r * math.cos(a0 + (math.pi / 2 - a0) * j / rows) * math.cos(2 * math.pi * (i + 0.5 * (j % 2)) / n), r * math.cos(a0 + (math.pi / 2 - a0) * j / rows) * math.sin(2 * math.pi * (i + 0.5 * (j % 2)) / n),
              z0 + r * (math.sin(a0 + (math.pi / 2 - a0) * j / rows) + 0.42)) for i in range(n)] for j in range(rows + 1)]


def radome(k):
    """white dome of 15 m on a round concrete house. Inside: no radar at all, but a dance floor with a mirror ball"""
    r, z0 = 7.6, 3.6
    rows, n = (7, 20) if k.lod == 0 else (5, 14) if k.lod == 1 else (4, 10)
    P = _dome(r, z0, rows, n)
    pan = St("smooth", (0.62, 0.63, 0.60), dirt=False)
    k.quiet += 1

    def tri(R, inner):
        for j in range(rows):
            A, B = R[j], R[j + 1]
            for i in range(n):
                e = (i + 1) % n
                T = ((A[i], A[e], B[i]), (A[e], B[e], B[i])) if j % 2 == 0 else ((A[i], A[e], B[e]), (A[i], B[e], B[i]))
                for t in T:
                    g = 0.93 + 0.10 * ((i * 7 + j * 5) % 4) / 3
                    c = pan.but(col=tuple(v * g for v in pan.col)) if not inner else St("f_cotton", (0.10, 0.09, 0.13), dirt=False)
                    if inner:
                        k.poly(t[::-1], c, uv=[(x / 3.0, y / 3.0) for x, y, _ in t[::-1]], smooth=True)
                    else:
                        k.poly(t, c)
                    if not inner and k.lod == 0:
                        k.beam(t[0], t[2], 0.09, 0.05, St("smooth", (0.36, 0.37, 0.36), dirt=False))
                if not inner and k.lod == 0 and j:
                    k.beam(A[i], A[e], 0.09, 0.05, St("smooth", (0.36, 0.37, 0.36), dirt=False))
    tri(P, False)
    m, R0, R1 = 20, 7.5, 7.1
    door = lambda a: abs(math.atan2(math.sin(a), math.cos(a))) < 0.17      # noqa: E731
    k.eave = z0
    for i in range(m):
        a, b = 2 * math.pi * (i - 0.5) / m, 2 * math.pi * (i + 0.5) / m
        lo = 2.4 if i == 0 else -0.9
        q = lambda R, t, z: (R * math.cos(t), R * math.sin(t), z)      # noqa: E731
        k.poly([q(R0, a, lo), q(R0, b, lo), q(R0, b, z0), q(R0, a, z0)], SAND)
        if i == 0:
            for t, s in ((a, 1), (b, -1)):
                f = [q(R0, t, 0), q(R1, t, 0), q(R1, t, 2.4), q(R0, t, 2.4)]
                k.poly(f[::-1] if s > 0 else f, OLIVE2)
            k.poly([q(R0, a, 2.4), q(R1, a, 2.4), q(R1, b, 2.4), q(R0, b, 2.4)], OLIVE2)
        k.quiet -= 1
        k.solid([q(R, t, z) for R in (R0, R1) for t in (a, b) for z in (max(lo, -0.5), z0)])
        k.quiet += 1
    k.eave = None
    k.lathe((0, 0, z0), [(7.5, 0.0), (7.85, 0.0), (7.85, 0.22), (6.9, 0.22)], CON2, 28)
    k.quiet -= 1
    k.cyl((0, 0, -0.9), 7.9, 7.9, 0.94, CON2, 20)
    k.push(7.62 * math.cos(0.42), 7.62 * math.sin(0.42), 1.8, math.degrees(0.42))
    k.plate("dance", (0.03, 0, 0), *F3, w=1.9)
    k.pop()
    if k.lod == 2:
        return
    k.inside = k.closed = True
    k.quiet += 1
    tri([[(x * 0.985, y * 0.985, z) for x, y, z in q] for q in P], True)
    W = St("cloth", (0.26, 0.025, 0.05), dirt=False)
    k.lathe((0, 0, z0 - 0.22), [(7.0, 0.70), (6.60, 0.66), (6.52, 0.58), (6.52, 0.12), (6.60, 0.0), (7.2, 0.0)], St("smooth", (0.50, 0.33, 0.06), dirt=False), 40)      # cornice, closes the joint to the dome
    k.lathe((0, 0, z0 + 0.36), [(6.50, 0.05), (6.50, 0.0)], Glow((1.0, 0.25, 0.55), 1.4), 40)
    for i in range(m):
        a, b = 2 * math.pi * (i - 0.5) / m, 2 * math.pi * (i + 0.5) / m
        lo = 2.4 if i == 0 else 0.0
        c = lambda t, z, d=0.0: ((R1 - 0.03 - d) * math.cos(t), (R1 - 0.03 - d) * math.sin(t), z)      # noqa: E731
        nf = 12                                                                    # velvet curtain in folds
        for f in range(nf):
            ta, tb = a + (b - a) * f / nf, a + (b - a) * (f + 1) / nf
            da, db = 0.10 * (f % 2), 0.10 * ((f + 1) % 2)
            k.poly([c(tb, lo, db), c(ta, lo, da), c(ta, z0, da), c(tb, z0, db)], W, smooth=True)
    for i in range(-6, 6):                                                         # floor of lit tiles
        for j in range(-6, 6):
            x, y = i * 1.0, j * 1.0
            if math.hypot(x + 0.5, y + 0.5) > 7.2:
                continue
            lit = math.hypot(x + 0.5, y + 0.5) < 4.2
            c = ((0.9, 0.12, 0.30), (0.10, 0.35, 0.95), (0.95, 0.65, 0.08), (0.12, 0.75, 0.35))[(i * 3 + j * 5) % 4]
            if not lit:
                k.box(x + 0.02, x + 0.98, y + 0.02, y + 0.98, 0.02, 0.06, St("wood", dirt=False))
                continue
            on = (0.30, 1.25, 0.55, 0.30, 0.85)[(i * 7 + j * 3) % 5]                                  # frosted glass over a lamp: bright middle, dim edge, steel frame round it
            f_ = lambda u, v: on * (0.16 + 0.95 * math.exp(-((u - 0.5) ** 2 + (v - 0.5) ** 2) / 0.15))      # noqa: E731,B023
            cc = tuple(v * 0.88 + 0.12 for v in c)
            for a_ in range(5):                                                    # brightness runs from corner to corner: no steps
                for b_ in range(5):
                    q_ = [(a_ / 5, b_ / 5), ((a_ + 1) / 5, b_ / 5), ((a_ + 1) / 5, (b_ + 1) / 5), (a_ / 5, (b_ + 1) / 5)]
                    F_ = k.poly([(x + 0.045 + u * 0.91, y + 0.045 + v * 0.91, 0.058) for u, v in q_], Glow(cc, 1.0))
                    for l_, (u, v) in zip(F_.loops, q_):
                        l_[k.uv[3]].uv = (f_(u, v), f_(u, v))
                        l_[k.uv[4]].uv = (f_(u, v), 0)
            for q_ in ((x, x + 1.0, y - 0.03, y + 0.03), (x - 0.03, x + 0.03, y, y + 1.0)):
                k.box(*q_, 0.02, 0.068, St("f_bare", (0.30, 0.30, 0.31), dirt=False))
            if on > 0.5:
                k.lamp((x + 0.5, y + 0.5, 0.35), 0.55 * on, c, 0.3)
    k.poly([(7.2 * math.cos(t), 7.2 * math.sin(t), 0.045) for t in [2 * math.pi * i / 24 for i in range(24)]], St("wood", dirt=False))
    bx = 6.6                                                                         # mirror ball
    k.pipe([(0, 0, 14.0), (0, 0, 7.45)], 0.015, METAL, 4)
    N, M = 36, 20
    k.lathe((0, 0, bx), [(0.745 * math.sin(math.pi * j / 14), -0.745 * math.cos(math.pi * j / 14)) for j in range(15)], St("smooth", (0.03, 0.03, 0.035), dirt=False), 24)
    for j in range(M):
        for i in range(N):
            t0, t1, p0, p1 = math.pi * j / M, math.pi * (j + 1) / M, 2 * math.pi * i / N, 2 * math.pi * (i + 1) / N
            s = lambda t, p, r=0.75: (r * math.sin(t) * math.cos(p), r * math.sin(t) * math.sin(p), bx + r * math.cos(t))      # noqa: E731
            h = (i * 37 + j * 91) % 11
            t_, p_ = (t0 + t1) / 2, (p0 + p1) / 2                                        # each little mirror shows another piece of the hall: dark, a wall, or a lamp
            m_ = Vector((math.sin(t_) * math.cos(p_), math.sin(t_) * math.sin(p_), math.cos(t_)))
            v_ = math.sin(m_.x * 23.1 + m_.y * 17.3 + m_.z * 31.7 + h)
            c, li = ((1.0, 0.96, 0.88), 3.2) if v_ > 0.86 else ((1.0, 0.45, 0.62), 1.3) if v_ > 0.72 else ((0.45, 0.62, 1.0), 1.3) if v_ < -0.86 else ((0.72, 0.76, 0.84), 0.10 + 0.22 * max(0.0, m_.z * 0.4 + 0.5 + 0.5 * v_))
            q_ = [s(t1 - 0.012, p0 + 0.014), s(t1 - 0.012, p1 - 0.014), s(t0 + 0.012, p1 - 0.014), s(t0 + 0.012, p0 + 0.014)]
            k.poly(q_, Glow(c, li))
    # its spots of light on walls, dome and floor come from the material of the rooms (MIRROR in Content/Python/fort_buildings.py)
    k.lamp((0, 0, 4.4), 3.5, (1.0, 0.75, 0.8), 0.5)
    k.lamp((-5, 3, 3.0), 1.5, (0.5, 0.6, 1.0), 0.3)
    k.lamp((-5, -3, 3.0), 1.5, (1.0, 0.5, 0.35), 0.3)
    k.quiet -= 1
    # record player on a trestle, loudspeakers, a bar with rum, balloons of the last party
    k.box(-6.0, -5.2, -1.4, 1.4, 0.06, 0.95, WOOD)
    k.quiet += 1
    for s in (-0.55, 0.55):
        k.box(-5.85, -5.35, s - 0.28, s + 0.28, 0.95, 1.06, DARKM)
        k.cyl((-5.6, s, 1.06), 0.2, 0.2, 0.012, BLACK, 20)
        k.cyl((-5.6, s, 1.073), 0.07, 0.07, 0.003, REDL, 12)
    k.quiet -= 1
    for s in (-1, 1):
        k.box(-5.6, -4.8, s * 2.7 - 0.45, s * 2.7 + 0.45, 0.06, 1.9, St("smooth", (0.03, 0.03, 0.032), dirt=False))
        k.quiet += 1
        for z, q in ((0.55, 0.33), (1.25, 0.26), (1.65, 0.1)):
            C_, R_ = St("f_canvas", (0.075, 0.075, 0.08), dirt=False), St("f_vinyl", (0.03, 0.03, 0.03), dirt=False)
            ring = lambda r_, d_: [(-4.80 + d_, s * 2.7 + r_ * math.cos(2 * math.pi * i / 24), z + r_ * math.sin(2 * math.pi * i / 24)) for i in range(24)]      # noqa: E731,B023
            k.loft([ring(q + 0.035, 0.0), ring(q + 0.035, 0.018), ring(q + 0.004, 0.018)], METAL)                               # basket
            k.loft([ring(q + 0.004, 0.018), ring(q - 0.015, 0.034), ring(q * 0.86, 0.030), ring(q * 0.80, 0.006)], R_)              # rubber edge
            k.loft([ring(q * 0.80, 0.006), ring(q * 0.32, -0.085)], C_)                                                          # paper cone
            k.loft([ring(q * 0.32, -0.085), ring(q * 0.24, -0.050), ring(q * 0.10, -0.035), ring(0.001, -0.032)], METAL)
            for i in range(4):
                a_ = math.pi / 4 + i * math.pi / 2
                k.ball((-4.78, s * 2.7 + (q + 0.02) * math.cos(a_), z + (q + 0.02) * math.sin(a_)), 0.008, METAL, n=5)
        k.quiet -= 1
    k.box(-1.6, 1.6, 5.7, 6.2, 0.06, 1.1, St("boards", (0.10, 0.20, 0.22), dirt=False))
    k.quiet += 1
    k.box(-1.7, 1.7, 5.55, 6.3, 1.1, 1.16, WOOD)
    for i in range(9):
        k.bottle(-1.3 + i * 0.32, 5.95 + 0.1 * (i % 2), 1.16, 0.30 + 0.02 * (i % 3), ((0.2, 0.07, 0.02), (0.03, 0.12, 0.05), (0.45, 0.30, 0.10))[i % 3])
        k.lathe((-1.18 + i * 0.32, 5.72, 1.16), [(0.030, 0), (0.036, 0.09), (0.033, 0.09), (0.026, 0.008), (0, 0.008)], St("f_vinyl", (0.50, 0.56, 0.58), dirt=False), 12)
    for q in (1.45, 1.85):                                                                    # board behind the bar
        k.box(-1.5, 1.5, 6.24, 6.46, q, q + 0.03, WOOD, bottom=True)
        for i in range(15):
            k.bottle(-1.38 + i * 0.196, 6.34, q + 0.03, 0.24 + 0.03 * ((i * 7) % 4), ((0.2, 0.07, 0.02), (0.03, 0.12, 0.05), (0.45, 0.30, 0.10), (0.08, 0.10, 0.20), (0.40, 0.05, 0.03))[(i * 3 + int(q * 9)) % 5])
    for x_ in (-1.48, 1.48):
        k.box(x_ - 0.02, x_ + 0.02, 6.24, 6.46, 1.16, 2.25, WOOD)
    k.poly([(-1.5, 6.235, 1.885), (1.5, 6.235, 1.885), (1.5, 6.235, 1.90), (-1.5, 6.235, 1.90)][::1], Glow((1.0, 0.55, 0.25), 1.6))
    k.lamp((0, 6.0, 2.1), 0.5, (1.0, 0.6, 0.3), 0.2)
    k.quiet -= 1
    k.inside = False


def radar_post(k):
    """carries the turning search radar of the summit"""
    k.box(-2.2, 2.2, -2.2, 2.2, -0.9, 0.4, CON2)
    k.eave = 3.4
    k.body(-1.9, 1.9, -1.9, 1.9, 0.4, 3.4, SAND, {"x+": [dict(u=1.9, z=0.42, w=1.1, h=2.1, kind="door", leaf=OLIVE)], "y+": [win(1.9, 1.2, 0.9, 1.5)]}, trim=OLIVE2)
    k.eave = None
    k.box(-2.3, 2.3, -2.3, 2.3, 3.4, 3.65, CON2, bottom=True)
    k.cyl((0, 0, 3.65), 0.75, 0.55, 2.2, STEEL, 14)
    k.cyl((0, 0, 5.85), 0.8, 0.8, 0.25, DARKM, 16)
    for s in (-1, 1):
        k.rail((-2.2, s * 2.2), (2.2, s * 2.2), 3.65, STEEL, gap=1.1)
        k.rail((s * 2.2, -2.2), (s * 2.2, 2.2), 3.65, STEEL, gap=1.1)


def radar_dish(k):
    """turning part: lattice reflector 9 m wide, looks to +x, origin at its bearing"""
    k.quiet += 1
    n, m = (14, 5) if k.lod == 0 else (7, 2)
    W, H = 9.0, 3.0
    P = lambda s, t: (-1.3 + 1.5 * (2 * s - 1) ** 2 + 0.45 * (2 * t - 1) ** 2, (s - 0.5) * W * (1 - 0.12 * (2 * t - 1) ** 2), 0.9 + t * H)      # noqa: E731
    for i in range(n + 1):
        for j in range(m):
            k.beam(P(i / n, j / m), P(i / n, (j + 1) / m), 0.05, 0.05, REDL if (i * 2 // n) % 2 else GREY)
    for j in range(m + 1):
        for i in range(n):
            k.beam(P(i / n, j / m), P((i + 1) / n, j / m), 0.05, 0.05, GREY)
    for i in range(n):
        for j in range(m):
            k.web([P(i / n, j / m), P((i + 1) / n, j / m), P((i + 1) / n, (j + 1) / m), P(i / n, (j + 1) / m)], "wire")
    k.box(-1.0, 0.3, -0.4, 0.4, 0.0, 0.9, STEEL)
    for y in (-2.5, 0, 2.5):
        k.beam((-0.4, y * 0.12, 0.8), P(0.5 + y / W, 0.35), 0.12, 0.12, STEEL)
    k.beam((0.0, 0, 0.8), (2.6, 0, 1.9), 0.12, 0.12, STEEL)
    k.box(2.5, 2.8, -0.5, 0.5, 1.75, 2.25, OCH)
    k.quiet -= 1
    k.block(-1.6, 0.4, -4.4, 4.4, 0.8, 3.9)


# ------------------------------------------------------------------ ground: origin local (-900, 150, 16) / camp (-480, 120, 22) ---
def paving(k):
    import fort_buildings_places as P
    import kitmesh
    k.quiet += 1
    for q in P.PAVING:
        v = [(x + 900.0, -(y - 150.0)) for x, y in q]
        area = sum(v[i][0] * v[(i + 1) % 4][1] - v[(i + 1) % 4][0] * v[i][1] for i in range(4))
        v = v if area > 0 else v[::-1]
        for f in [[(x, y, 0.0) for x, y in v]] + [[(*v[i], -7.0), (*v[(i + 1) % 4], -7.0), (*v[(i + 1) % 4], 0.0), (*v[i], 0.0)] for i in range(4)]:
            g = kitmesh.K.poly(k, f, St("concrete", dirt=False), ao=1.0)
            g.material_index = 8
    from check_fort_buildings import H
    from fortkit import EARTH
    inside = lambda x, y, q: all(((q[(i + 1) % len(q)][0] - q[i][0]) * (y - q[i][1]) - (q[(i + 1) % len(q)][1] - q[i][1]) * (x - q[i][0])) >= -0.01 for i in range(len(q)))      # noqa: E731
    CCW = [q if sum(q[i][0] * q[(i + 1) % len(q)][1] - q[(i + 1) % len(q)][0] * q[i][1] for i in range(len(q))) > 0 else q[::-1] for q in P.PAVING]
    for n_, q in enumerate(CCW):                                                          # a bank of earth where the ground lies lower than the edge
        for (ax, ay), (bx, by) in zip(q, q[1:] + q[:1]):
            L = math.hypot(bx - ax, by - ay)
            ox, oy, n = (by - ay) / L, -(bx - ax) / L, max(1, round(L / 5))
            row = []
            for i in range(n + 1):
                x, y = ax + (bx - ax) * i / n, ay + (by - ay) * i / n
                if any(inside(x + ox * 0.6, y + oy * 0.6, o) for m_, o in enumerate(CCW) if m_ != n_) or H(x + ox, y + oy) > 15.93:
                    row.append(None)
                    continue
                d = 0.5
                while d < 24 and H(x + ox * d, y + oy * d) < 16.0 - d / 3.2:
                    d += 0.25
                d += 0.6
                row.append([(x + ox * t * d + 900.0, -(y + oy * t * d - 150.0), z) for t, z in ((0.0, -0.05), (0.12, -0.06 - 0.02 * k.rnd.random()), (0.55, -0.55 * d / 3.4), (1.0, H(x + ox * d, y + oy * d) - 16.25))])
            for A, B in zip(row[:-1], row[1:]):
                if A and B:
                    for j in range(3):
                        k.poly([A[j], A[j + 1], B[j + 1], B[j]][::-1], EARTH, smooth=True)
            free = lambda t: not any(inside(ax + (bx - ax) * t + ox * 0.6, ay + (by - ay) * t + oy * 0.6, o) for m_, o in enumerate(CCW) if m_ != n_)      # noqa: E731,B023
            m = max(1, round(L / 6))
            for i in range(m if k.lod < 2 else 0):                                          # sand blown over the edge
                if free(i / m) and free((i + 1) / m):
                    w = lambda t: 0.9 * math.sin(t * L * 0.21 + n_) + 0.5 * math.sin(t * L * 0.57)      # noqa: E731,B023
                    for (d0, a0), (d1, a1) in zip(((2.6, 0.0), (0.6, 1.0), (-0.5, 1.0), (-2.4, 0.0)), ((0.6, 1.0), (-0.5, 1.0), (-2.4, 0.0))):
                        v = [(ax + (bx - ax) * t + ox * (d if d > 0 else d - w(t)) + 900.0, -(ay + (by - ay) * t + oy * (d if d > 0 else d - w(t)) - 150.0)) for t, d in ((i / m, d0), (i / m, d1), ((i + 1) / m, d1), ((i + 1) / m, d0))]
                        ar = sum(v[j][0] * v[(j + 1) % 4][1] - v[(j + 1) % 4][0] * v[j][1] for j in range(4))
                        al = [a0, a1, a1, a0]
                        hz = [min(0.018, H(px - 900.0, 150.0 - py) - 16.03 + 0.045) if a_ == 0.0 and d0 > 2 else 0.018 for (px, py), a_ in zip(v, al)]
                        k.yard(v if ar > 0 else v[::-1], al if ar > 0 else al[::-1], 4, hz if ar > 0 else hz[::-1])
    k.quiet -= 1


def camp_ground(k):
    """the sentries' path and the lines of the football pitch (ways and used places: Tools/make_fort_ground.py); local (x, y) of the island -> own frame"""
    T = lambda L: [(x + 480.0, -(y - 120.0)) for x, y in L]      # noqa: E731
    P = lambda L, w, kind=0, z=0.02, soft=0.7: k.strip(T(L), w, kind, z, soft)      # noqa: E731
    P([(-584, -52), (-584, 100), (-584, 292), (-470, 293), (-376, 292), (-376, 130), (-376, -20), (-470, -53), (-584, -52)], 1.3, 2, 0.018, 0.6)      # the sentries' path
    # where people really walk: beside the slabs, across the corners, from door to door
    for L, w in (([(-543.5, -37), (-543.5, 101), (-516, 105), (-516, 114)], 3.6), ([(-555, -20), (-543.5, -20)], 3.0), ([(-555, 30), (-543.5, 30)], 3.0), ([(-555, 80), (-543.5, 80)], 3.0), ([(-543, 32), (-489, 32)], 3.6),
                 ([(-440, -5), (-440, 34)], 4.6), ([(-503.5, 131), (-485, 131)], 4.2), ([(-554, 31), (-549, 24), (-544, 15)], 1.3), ([(-554, 79), (-549, 87), (-541, 95), (-530, 104), (-517, 108)], 1.4),
                 ([(-503, 132), (-494, 120), (-484, 106), (-473, 92), (-464, 78), (-457, 68)], 1.7), ([(-441, -4), (-452, 9), (-470, 25), (-489, 32)], 1.5), ([(-502, 139), (-499, 160), (-503, 180), (-512, 196)], 1.6),
                 ([(-516.6, 52), (-516.6, 96)], 2.4), ([(-440, 85), (-436, 110), (-425, 150), (-418, 190)], 1.6), ([(-424, 60), (-410, 58), (-400, 60)], 1.5), ([(-555, 80), (-562, 97), (-570, 112), (-577, 128)], 1.2)):
        P(L, w, 2, 0.015, min(0.9, w * 0.36))
    # pitch: 54 x 34, long side along y
    x0, x1, y0, y1 = -552.0, -518.0, 198.0, 252.0
    for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)), ((x0, 225), (x1, 225))):
        P([a, b], 0.13, 1, 0.03, 0.03)
    c = [(-535 + 6 * math.cos(math.pi * i / 24), 225 + 6 * math.sin(math.pi * i / 24)) for i in range(49)]
    P(c, 0.13, 1, 0.03, 0.03)
    for y, s in ((y0, 1), (y1, -1)):
        P([(-543, y), (-543, y + s * 8), (-527, y + s * 8), (-527, y)], 0.13, 1, 0.03, 0.03)


def parade(k):
    """concrete square 32 x 50 m with the emblem"""
    k.quiet += 1
    if k.lod < 2:
        pavement(k, -16, 16, -25, 25, 0.05, 8, 12, PAVE.but(col=(0.185, 0.180, 0.163)), 0.16, 0.35, 6.6)
    else:
        k.box(-16, 16, -25, 25, -0.3, 0.05, PAVE.but(col=(0.185, 0.180, 0.163)))
    k.strip([(-16.2, -25.2), (16.2, -25.2), (16.2, 25.2), (-16.2, 25.2), (-16.2, -25.2)], 1.6, 2, 0.02, 0.6) if k.lod < 2 else None
    dust(k, [(-15.9, -24.9), (15.9, -24.9), (15.9, 24.9), (-15.9, 24.9)], 0.068, 0.35, 0.75)
    k.quiet -= 1
    k.block(-16, 16, -25, 25, -0.3, 0.05)
    k.print_("emblem", (0, 0, 0.062), (0, -1, 0), (1, 0, 0), w=13.0)


def campfire(k):
    """ring of stones with charred wood, log seats round it (the flame comes from fort_effects.py)"""
    k.quiet += 1
    r = k.rnd
    for i in range(11):
        a = 2 * math.pi * i / 11
        s_, y_ = [r.uniform(0.80, 1.18) for _ in range(40)], r.uniform(0.0, 3.0)
        R_, H_ = r.uniform(0.15, 0.20), r.uniform(0.15, 0.24)
        k.push(0.64 * math.cos(a), 0.64 * math.sin(a), -0.03, math.degrees(y_))
        rg = lambda f, z_, o: [(R_ * f * s_[(i_ + o) % 40] * 1.18 * math.cos(2 * math.pi * i_ / 9), R_ * f * s_[(i_ * 3 + o) % 40] * 0.86 * math.sin(2 * math.pi * i_ / 9), z_ * H_ + 0.02 * (s_[(i_ + 2 * o) % 40] - 1)) for i_ in range(9)]      # noqa: E731,B023
        c_ = r.uniform(0.09, 0.17)
        k.loft([rg(0.92, 0.0, 0), rg(1.06, 0.40, 3), rg(0.90, 0.78, 7), rg(0.52, 1.0, 11)], St("f_floor", (c_, c_ * 0.93, c_ * 0.84), dirt=False), smooth=False, ends=(False, True))
        k.pop()
    for i in range(6):
        a = math.pi / 3 * i + 0.3
        d, q = r.uniform(-0.2, 0.2), r.uniform(0.38, 0.47)                    # charred round logs with uneven ends, the lower one grey with ash
        A, B_ = Vector((q * math.cos(a), q * math.sin(a), 0.05)), Vector((0.05 * math.cos(a + d), 0.05 * math.sin(a + d), r.uniform(0.27, 0.36)))
        u = (B_ - A).normalized()
        v = u.cross(Vector((0, 0, 1))).normalized()
        w = u.cross(v)
        R = [r.uniform(0.85, 1.15) for _ in range(9)]
        ring = lambda t, f, j_=0.0: [tuple(A.lerp(B_, t + j_ * (R[i_] - 1.0)) + (v * math.cos(i_ * 2 * math.pi / 9) + w * math.sin(i_ * 2 * math.pi / 9)) * 0.052 * f * R[i_]) for i_ in range(9)]      # noqa: E731,B023
        k.loft([ring(0.0, 0.80, 0.35), ring(0.10, 1.0)], St("wood", (0.30, 0.29, 0.28), dirt=False), ends=(True, False))
        k.loft([ring(0.10, 1.0), ring(0.55, 0.92), ring(1.0, 0.62, 0.35)], St("wood", (0.022, 0.020, 0.019), dirt=False), ends=(False, True))
    k.quiet -= 1
    for i in range(5):                                                                   # gap towards the pots
        a = 2 * math.pi * (i + 0.5) / 6
        k.push(2.6 * math.cos(a), 2.6 * math.sin(a), 0, math.degrees(a))
        m_, w_ = (16, 8, 6)[k.lod], [r.uniform(0.90, 1.09) for _ in range(16)]
        rg = lambda f, y_, w2=0.0: [((0.235 * f * w_[j] + w2 * math.sin(j * 2.3 + y_ * 3)) * math.cos(2 * math.pi * j / m_), y_ + 0.03 * (w_[j] - 1.0), 0.215 + (0.235 * f * w_[j] + w2 * math.sin(j * 2.3 + y_ * 3)) * math.sin(2 * math.pi * j / m_)) for j in range(m_)][::-1]      # noqa: E731,B023
        Y_ = [-0.85, -0.83, -0.42, 0.05, 0.47, 0.83, 0.85] if k.lod == 0 else [-0.85, 0.85]
        for n_, (ya, yb) in enumerate(zip(Y_[:-1], Y_[1:])):                                 # bark runs along the trunk, a worn strip on top
            A, B = rg(0.97 if n_ == 0 else 1.0, ya, 0.010), rg(0.97 if yb == 0.85 else 1.0, yb, 0.010)
            for j in range(m_):
                i_ = (j + 1) % m_
                top_ = (A[j][2] + A[i_][2]) / 2 > 0.40
                q_ = 0.74 + 0.40 * w_[j] * (0.7 if j % 2 else 0.4)
                k.poly([A[j], B[j], B[i_], A[i_]][::-1], St("wood", (0.62, 0.47, 0.32) if top_ else (0.25 * q_, 0.185 * q_, 0.13 * q_), dirt=False), smooth=not j % 3 == 0, grain=(0, 1, 0))
        for s, y_ in ((-1, -0.85), (1, 0.85)):                                               # cut faces with rings and a crack
            prev = 0.97
            for f, c_ in ((0.88, (0.20, 0.14, 0.09)), (0.70, (0.66, 0.50, 0.32)), (0.62, (0.42, 0.29, 0.17)), (0.42, (0.64, 0.48, 0.30)), (0.35, (0.42, 0.29, 0.17)), (0.12, (0.62, 0.46, 0.29)), (0.0, (0.34, 0.22, 0.13))) if k.lod == 0 else ((0.0, (0.52, 0.38, 0.24)),):
                A, B = rg(prev, y_, 0.010 * (prev > 0.9)), rg(max(f, 0.001), y_)
                for j in range(m_):
                    i_ = (j + 1) % m_
                    q = [A[j], A[i_], B[i_], B[j]] if f else [A[j], A[i_], (0, y_, 0.215)]
                    k.poly(q if s > 0 else q[::-1], St("smooth", c_, dirt=False))
                prev = f
        k.block(-0.2, 0.2, -0.85, 0.85, 0, 0.45)
        k.pop()


def camp_paths(k):
    """footpaths of concrete slabs between the houses, with a kerb; origin local (-480, 120, 22)"""
    T = lambda x, y: (x + 480.0, -(y - 120.0))      # noqa: E731
    k.quiet += 1
    for pts, w in (([(-543.5, -36), (-543.5, 101), (-516, 105), (-516, 113)], 1.6), ([(-554, -20), (-544.3, -20)], 1.2), ([(-554, 30), (-544.3, 30)], 1.2), ([(-554, 80), (-544.3, 80)], 1.2), ([(-542.7, 32), (-490, 32)], 1.6),
                   ([(-440, -4), (-440, 33)], 2.4), ([(-386, 184), (-386, 194)], 1.4), ([(-502.5, 131), (-486, 131)], 2.0), ([(-503, 505), (-497, 505)], 1.6)):
        for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
            L = math.hypot(bx - ax, by - ay)
            n = max(1, round(L / (1.5 if k.lod == 0 else 6)))
            dx, dy = (bx - ax) / L, (by - ay) / L
            for i in range(n):
                a, b = L * i / n + 0.015, L * (i + 1) / n - 0.015
                q = [T(ax + dx * t - dy * s * w / 2, ay + dy * t + dx * s * w / 2) for t, s in ((a, -1), (b, -1), (b, 1), (a, 1))]
                area = sum(q[j][0] * q[(j + 1) % 4][1] - q[(j + 1) % 4][0] * q[j][1] for j in range(4))
                slab(k, q if area > 0 else q[::-1], k.rnd.uniform(0.022, 0.036), PAVE, 0.06, 0.42)
            for s in (-1, 1):
                dust(k, [T(ax + dx * t - dy * s * w / 2, ay + dy * t + dx * s * w / 2) for t in (0.0, L)], 0.052, 0.16, 0.42, False)
    k.quiet -= 1


def stones(k):
    """whitewashed stones along a way, 10 m: every garrison has them"""
    k.quiet += 1
    r = k.rnd
    for i in range(5):
        s = r.uniform(0.15, 0.21)
        k.ball((-4 + 2 * i + r.uniform(-0.1, 0.1), r.uniform(-0.06, 0.06), s * 0.35), s, St("smooth", (0.66, 0.65, 0.60), dirt=False), n=8 if k.lod == 0 else 5)
    k.quiet -= 1


def planter(k):
    """half an oil drum with flowers"""
    k.cyl((0, 0, 0), 0.30, 0.30, 0.44, OCH, 18, cap=False)
    k.quiet += 1
    for z in (0.0, 0.21, 0.42):
        k.lathe((0, 0, z), [(0.30, 0), (0.317, 0.012), (0.30, 0.03)], OCH, 18)
    k.cyl((0, 0, 0.0), 0.28, 0.28, 0.38, St("smooth", (0.07, 0.045, 0.03), dirt=False), 12)
    from fort_desk import bloom, leaf
    r = k.rnd
    for i in range((15, 9, 5)[k.lod]):
        a, q, h = i * 2.4 + r.uniform(-0.3, 0.3), 0.25 * math.sqrt((i + 0.5) / (15, 9, 5)[k.lod]), r.uniform(0.60, 0.80) - 0.05 * (i > 9)
        f, o = Vector((q * math.cos(a), q * math.sin(a), 0.37)), Vector((math.cos(a), math.sin(a), 0))
        t = Vector((f.x, f.y, h)) + o * (0.03 + 0.30 * q)
        G = St("cloth", (0.050, 0.12 + 0.05 * r.random(), 0.030), dirt=False)
        m = (f + t) / 2 + o * 0.015
        k.pipe([tuple(f), tuple(m), tuple(t)], (0.0045, 0.008, 0.016)[k.lod], G, 5 if k.lod == 0 else 3)
        for j in range((4, 3, 2)[k.lod]):
            u = a + j * 2.1 + r.uniform(-0.4, 0.4)
            d, z_ = Vector((math.cos(u), math.sin(u), 0)), 0.40 + 0.075 * j
            g = f.lerp(t, min(1.0, (z_ - 0.37) / max(0.1, t.z - 0.37)))
            l_ = r.uniform(0.11, 0.19) * (1, 1.2, 1.5)[k.lod]
            leaf(k, g, g + d * l_ * 0.55 + Vector((0, 0, 0.055)), g + d * l_ + Vector((0, 0, r.uniform(-0.03, 0.03))), (0.062, 0.085, 0.12)[k.lod], G)
        bloom(k, t, o * 0.5 + Vector((0, 0, 1)), r.uniform(0.045, 0.062) * (1, 1.1, 1.3)[k.lod], r.choice(((0.62, 0.05, 0.04), (0.66, 0.36, 0.03), (0.60, 0.12, 0.28), (0.64, 0.61, 0.52))), "daisy", k.lod)
    k.quiet -= 1


def signpost(k):
    """a pole with a dozen boards that all point somewhere else"""
    k.cyl((0, 0, 0), 0.07, 0.06, 3.5, WOOD, 10)
    for i, (n, w, a) in enumerate((("mess", 1.0, 20), ("dorm", 1.1, 205), ("wash", 1.0, 110), ("hq", 1.5, 290), ("pen", 1.3, 60), ("silo", 1.2, 335), ("office", 1.1, 160))):
        z = 3.2 - i * 0.27
        k.push(0, 0, z, a)
        k.plate(n, (0.10 + w / 2, -0.035, 0), (1, 0, 0), (0, 0, 1), w=w, back=WOOD)
        k.plate(n, (0.10 + w / 2, 0.035, 0), (-1, 0, 0), (0, 0, 1), w=w, back=WOOD)
        k.pop()


def shade(k):
    """camouflage net on poles, a table and two benches under it: 6 x 5 m"""
    P = [(-3, -2.5, 2.7), (3, -2.5, 2.5), (3, 2.5, 2.8), (-3, 2.5, 2.4)]
    for x, y, z in P:
        k.beam((x, y, 0), (x * 0.99, y * 0.99, z), 0.08, 0.08, WOOD, up=(1, 0, 0))
        if k.lod < 2:
            k.pipe([(x, y, z), (x * 1.45, y * 1.4, 0.0)], 0.012, BLACK, 4)
    k.beam((0, 0, 0), (0, 0, 3.3), 0.09, 0.09, WOOD, up=(1, 0, 0))
    n = 4 if k.lod < 2 else 2
    h = lambda s, t: ((P[0][2] * (1 - s) + P[1][2] * s) * (1 - t) + (P[3][2] * (1 - s) + P[2][2] * s) * t) + 0.65 * (1 - abs(2 * s - 1)) * (1 - abs(2 * t - 1)) - 0.16 * math.sin(math.pi * 2 * s) ** 2      # noqa: E731
    q = lambda i, j: (-3.25 + 6.5 * i / n, -2.75 + 5.5 * j / n, h(i / n, j / n))      # noqa: E731
    for i in range(n):
        for j in range(n):
            k.web([q(i, j), q(i + 1, j), q(i + 1, j + 1)], "net")
            k.web([q(i, j), q(i + 1, j + 1), q(i, j + 1)], "net")
    for y, z, w in ((0.75, 0.74, 0.7), (0.05, 0.44, 0.3), (1.45, 0.44, 0.3)):
        k.box(-1.1, 1.1, y - w / 2, y + w / 2, z - 0.05, z, WOOD, bottom=True)
        k.quiet += 1
        for x in (-0.85, 0.85):
            k.box(x - 0.04, x + 0.04, y - w * 0.4, y + w * 0.4, 0, z - 0.05, WOOD)
        k.quiet -= 1
    if k.lod == 0:
        k.quiet += 1
        for x, y, c in ((-0.5, 0.65, REDL), (0.2, 0.9, METAL), (0.7, 0.6, OCH)):
            k.cyl((x, y, 0.74), 0.045, 0.04, 0.1, c, 10)
        k.quiet -= 1
    k.block(-1.1, 1.1, 0.4, 1.1, 0, 0.74)


def tent(k):
    """canvas tent on wooden poles, 5 x 4 m, door to +x: the cloth hangs between ridge, poles and guy ropes; two camp beds inside"""
    C, D, SEAM = St("f_canvas", (0.40, 0.41, 0.25)), St("f_canvas", (0.17, 0.175, 0.11)), St("f_canvas", (0.29, 0.30, 0.18))
    L, W, h, H, e = 2.5, 2.1, 1.15, 2.55, 0.22
    n, m = ((30, 9), (10, 4), (2, 1))[k.lod]
    pole = lambda x: abs(math.sin(math.pi * (x + L) / (2 * L)))                                   # 0 at the two poles, 1 in the middle      # noqa: E731
    rope = lambda x: abs(math.sin(math.pi * (x + L) / L))                                        # 0 at the three guy ropes      # noqa: E731
    ridge = lambda x: H - 0.17 * pole(x) ** 1.4                                                    # noqa: E731

    def roof(x, t, s):
        """t = 0 ridge .. 1 eave"""
        r = rope(x)
        z = ridge(x) + (h - 0.04 - 0.10 * r - ridge(x)) * t
        z -= 0.17 * math.sin(math.pi * t ** 0.85) * (0.45 + 0.55 * r)                              # hangs through, least where a rope pulls
        z += (0.020 * math.sin(x * 17.0 + 5.0 * t * s) + 0.012 * math.sin(x * 31.0 - 7 * t)) * math.sin(math.pi * min(1.0, t * 1.1)) * (0.4 + 0.6 * (1 - r))      # creases towards the ropes
        return (x, s * (W + e - 0.09 * r) * t, z)

    def cloth(P, flip, a=C, b=D, uv=None):
        """grid of points, seen from both sides"""
        for i in range(len(P) - 1):
            for j in range(len(P[0]) - 1):
                q = [P[i][j], P[i][j + 1], P[i + 1][j + 1], P[i + 1][j]]
                T = [(u / 0.8, v / 0.8) for u, v in ((i * 0.17, j * 0.27), (i * 0.17, (j + 1) * 0.27), ((i + 1) * 0.17, (j + 1) * 0.27), ((i + 1) * 0.17, j * 0.27))] if k.lod == 0 else None
                if flip:
                    q, T = q[::-1], T and T[::-1]
                k.poly(q, a, T, smooth=True)
                k.poly([(x, y, z - 0.004) for x, y, z in q[::-1]], b, T and T[::-1], smooth=True)          # on the far step too: one looks in at the door
    k.quiet += 1
    X_ = [-L + 2 * L * i / n for i in range(n + 1)]
    for s in (-1, 1):
        P = [[roof(x, j / m, s) for j in range(m + 1)] for x in X_]
        cloth(P, s > 0)
        if k.lod == 0:
            for x in (-L + 0.03, -0.84, 0.84, L - 0.03):                                                 # double seams, sewn strips
                S_ = [[tuple(Vector(roof(x + d, j / 12, s)) + Vector((0, s * 0.004, 0.008))) for j in range(13)] for d in (-0.035, 0.035)]
                cloth(S_, s > 0, SEAM, SEAM)
            V = [[(x, roof(x, 1, s)[1] + s * 0.004, roof(x, 1, s)[2] - 0.15 * j - 0.05 * j * abs(math.sin(math.pi * x / 0.62))) for j in range(2)] for x in [-L + 2 * L * i / 32 for i in range(33)]]      # scalloped valance
            cloth(V, s > 0, SEAM, D)
        w_ = lambda x, t: (x, s * (W + 0.05 * math.sin(x * 9.0) * math.sin(math.pi * min(1, t * 0.9 + 0.1)) + 0.10 * (1 - t) ** 2 - 0.02), (h + 0.02) * t)      # wall: folds, spread at the foot      # noqa: E731
        cloth([[w_(x, 1 - j / max(1, m // 2)) for j in range(max(1, m // 2) + 1)] for x in X_], s > 0)
        for x in (-L, 0, L):
            if k.lod < 2:
                a = Vector(roof(max(-L, min(L, x)), 1, s))
                k.pipe([tuple(a), (x * 1.06, s * (W + 1.45), 0.0)], 0.009, St("smooth", (0.55, 0.48, 0.34), dirt=False), 5)
                k.beam((x * 1.06, s * (W + 1.42), -0.08), (x * 1.06, s * (W + 1.54), 0.20), 0.04, 0.04, WOOD)
                if k.lod == 0:
                    k.box(a.x - 0.06, a.x + 0.06, *sorted((a.y - s * 0.10, a.y + s * 0.01)), a.z + 0.004, a.z + 0.016, SEAM)
                    b = a.lerp(Vector((x * 1.06, s * (W + 1.45), 0.0)), 0.45)                              # wooden runner that tightens the rope
                    k.beam(tuple(b - Vector((0, s * 0.05, -0.03))), tuple(b + Vector((0, s * 0.05, -0.03))), 0.035, 0.02, WOOD)
    # back wall, and the front with its two halves drawn aside like curtains
    nb = (12, 6, 2)[k.lod]
    top = lambda y, x: ridge(x) - (ridge(x) - h) * abs(y) / W - (0.12 * math.sin(math.pi * abs(y) / W) if k.lod < 2 else 0)      # noqa: E731
    B_ = [[(-L - 0.05 * math.sin(6.0 * y) * math.sin(math.pi * t) - 0.08 * (1 - t) ** 2, y, top(y, -L) * t) for t in (1, 0.75, 0.5, 0.25, 0)] for y in [-W + 2 * W * i / nb for i in range(nb + 1)]]
    cloth(B_, True)
    for s in (-1, 1):
        rows, cols = ((9, 8), (4, 8), (2, 4))[k.lod]
        F_ = []
        for i in range(rows + 1):
            t = i / rows                                                                             # 0 at the side wall, 1 at the opening
            row = []
            for j in range(cols + 1):
                v = j / cols                                                                          # 0 at the top
                tie = math.exp(-((v - 0.52) / 0.16) ** 2)                                             # gathered by a strap at hip height
                open_ = 0.10 + 0.95 * min(1.0, v * 1.9) if v < 0.52 else 1.05 - 0.10 * (v - 0.52)
                y = W + (open_ - W) * t * (1 - 0.35 * tie * (1 - t))
                zt = top(W + (0.05 - W) * t, L)
                row.append((L + (0.075 * math.sin(t * 19.0) * min(1, v * 2.2) * (0.35 + 0.65 * t)) + 0.05 * tie * t, s * y, zt * (1 - v)))
            F_.append(row)
        cloth(F_, s > 0)
        if k.lod == 0:
            k.pipe([(L + 0.11, s * 1.02, 1.07), (L + 0.13, s * 1.25, 1.08), (L + 0.05, s * 1.55, 1.10)], 0.022, SEAM, 6)
        k.beam((s * (L - 0.05), 0, 0), (s * (L - 0.05), 0, H + 0.14), 0.07, 0.07, WOOD, up=Vector((1, 0, 0)))
    if k.lod < 2:
        k.poly([(-L, -W, 0.03), (L + 0.6, -W * 0.5, 0.03), (L + 0.6, W * 0.5, 0.03), (-L, W, 0.03)], St("f_plank", (0.62, 0.52, 0.40), dirt=False))
        for s, c in ((-1, (0.13, 0.17, 0.10)), (1, (0.34, 0.10, 0.06))):
            for a, b_, z, hh in ((-2.1, -0.1, 0.36, 0.05),):                                             # camp bed: sagging cloth on crossed legs, blanket
                k.loft([[(x, s * 1.45 + dy, z - 0.05 * math.sin(math.pi * (x - a) / (b_ - a)) * (1 - (dy / 0.4) ** 2) + dz) for dy, dz in ((-0.38, 0), (-0.2, -0.02), (0, -0.03), (0.2, -0.02), (0.38, 0), (0.38, hh), (0.2, hh), (0, hh), (-0.2, hh), (-0.38, hh))] for x in [a + (b_ - a) * i / 6 for i in range(7)]], St("f_cotton", c, dirt=False), ends=(True, True))
            for x in (-2.0, -1.1, -0.2):
                for q in (-1, 1):
                    k.beam((x, s * 1.45 - q * 0.36, 0.03), (x, s * 1.45 + q * 0.36, 0.36), 0.03, 0.03, WOOD)
    k.quiet -= 1
    for s in (-1, 1):
        k.block(-L, L, *sorted((s * W, s * (W - 0.15))), 0, 2.0)
    k.block(-L - 0.1, -L, -W, W, 0, 2.3)


def veg(k):
    """vegetable garden of the kitchen, 7 x 4 m: beans on poles, cabbages, a scarecrow in uniform"""
    k.quiet += 1
    r = k.rnd
    G, G2 = St("cloth", (0.06, 0.13, 0.035), dirt=False), St("cloth", (0.13, 0.20, 0.07), dirt=False)
    E = St("cloth", (0.075, 0.045, 0.030), dirt=False)
    for i in range(4):
        y = -1.5 + i
        k.loft([[(x, y - 0.32, -0.02), (x, y - 0.18, 0.13), (x, y + 0.18, 0.13), (x, y + 0.32, -0.02)][::-1] for x in (-3.3, 3.3)], E, smooth=False, close=False)
        for j in range(12 if k.lod == 0 else 7):
            x = -3.1 + 6.2 * j / (11 if k.lod == 0 else 6)
            if i % 2:
                k.beam((x, y, 0), (x + r.uniform(-0.05, 0.05), y, 1.7), 0.025, 0.025, WOOD)
                for q in range(4 if k.lod == 0 else 2):
                    k.ball((x + r.uniform(-0.05, 0.05), y + r.uniform(-0.05, 0.05), 0.35 + q * (0.38 if k.lod == 0 else 0.7)), r.uniform(0.13, 0.20), G, n=6)
            else:
                k.ball((x, y, 0.22), r.uniform(0.13, 0.19), G2, n=7)
    k.beam((3.9, 0, 0), (3.9, 0, 1.9), 0.06, 0.06, WOOD)                                            # scarecrow
    k.beam((3.9, -0.75, 1.40), (3.9, 0.75, 1.40), 0.05, 0.05, WOOD)
    k.beam((3.9, -0.62, 1.38), (3.9, 0.62, 1.38), 0.17, 0.15, OLIVE)
    k.box(3.76, 4.04, -0.24, 0.24, 0.75, 1.46, OLIVE)
    k.ball((3.9, 0, 1.72), 0.15, St("cloth", (0.45, 0.36, 0.22), dirt=False), n=10)
    k.lathe((3.9, 0, 1.80), [(0.30, 0.0), (0.16, 0.03), (0.15, 0.14), (0.0, 0.17)], OLIVE2, 12)
    k.quiet -= 1


def drums(k):
    """oil drums, one of them lying"""
    def drum(x, y, z, c, lie=False):
        k.push(x, y, z)
        ax = dict(axis="x") if lie else {}
        k.cyl((0, 0, 0.30) if lie else (0, 0, 0), 0.29, 0.29, 0.88, c, 18 if k.lod == 0 else 10, bottom=lie, **ax)
        k.quiet += 1
        for t in (0.02, 0.29, 0.58, 0.84) if k.lod < 2 else ():
            k.cyl((t, 0, 0.30) if lie else (0, 0, t), 0.30, 0.30, 0.025, c, 18 if k.lod == 0 else 10, cap=True, bottom=True, **ax)
        if not lie and k.lod == 0:
            k.cyl((0.16, 0.08, 0.88), 0.035, 0.035, 0.02, METAL, 8)
        k.quiet -= 1
        k.pop()
    G, O, R = OLIVE.but(dirt=True), OCH.but(dirt=True), REDL.but(dirt=True)
    for x, y, z, c in ((0, 0, 0, G), (0.62, 0.05, 0, G), (0.28, 0.58, 0, O), (0.92, 0.62, 0, G), (0.32, 0.22, 0.88, R)):
        drum(x, y, z, c)
    drum(-1.4, 0.3, (0, -0.04, -0.024)[k.lod], G, True)                         # fewer sides, less deep


def shed(k):
    """little shed for tools behind the houses: corrugated sheet on a frame, door of planks a hand wide open, firewood under the roof"""
    k.box(-1.7, 1.7, -2.2, 2.2, -0.6, 0.08, CON2)
    k.quiet += 1
    for a, b in (((1.5, 2.0), (-1.5, 2.0)), ((-1.5, 2.0), (-1.5, -2.0)), ((-1.5, -2.0), (1.5, -2.0))):
        k.wall(a, b, 0.05, 2.15, SHEETG, [], 0.05, OLIVE2)
    for y0, y1 in ((-2.0, -0.5), (0.5, 2.0)):
        k.poly([(1.5, y0, 0.05), (1.5, y1, 0.05), (1.5, y1, 2.15), (1.5, y0, 2.15)], SHEETG)
    k.poly([(1.47, -0.5, 0.05), (1.47, 0.5, 0.05), (1.47, 0.5, 2.15), (1.47, -0.5, 2.15)], St("smooth", (0.02, 0.02, 0.018), dirt=False))        # dark inside
    k.quiet -= 1
    k.push(1.5, 0.5, 0.08, 24)                                                             # door
    for i in range(6 if k.lod < 2 else 1):
        w = 1.0 / (6 if k.lod < 2 else 1)
        k.box(0.0, 0.035, -(i + 1) * w + 0.004, -i * w - 0.004, 0.02, 1.98, BAG if k.lod == 2 else St("f_plank", (0.30, 0.27, 0.20)))
    k.pop()
    k.gable(-1.5, 1.5, -2.0, 2.0, 2.15, 2.75, RUSTY, SHEETG, 0.30, 0.25, 0.03, "y", OLIVE2, rafters=False)
    bank(k, [(1.7, -2.2), (1.7, 2.2), (-1.7, 2.2), (-1.7, -2.2)], 0.8, 0.11, 0, [(1.7, 0, 0.6)], seed=8)
    if k.lod < 2:
        import random
        r = random.Random(8)
        k.quiet += 1
        for i in range(34):                                                                 # firewood at the side
            row, col = divmod(i, 9)
            k.cyl((-1.25 + col * 0.24 + 0.12 * (row % 2) + r.uniform(-0.02, 0.02), 2.06, 0.10 + row * 0.20), 0.105, 0.105, r.uniform(0.36, 0.46), St("k_boards", (0.26, 0.19, 0.12)), 7, axis="y")
        k.quiet -= 1
    k.block(-1.5, 1.55, -2.0, 2.5, 0, 2.4)


def kerb(k):
    """10 m of kerb along local y, whitewashed at the joints"""
    if k.lod == 2:
        k.box(-0.07, 0.07, -5, 5, -0.12, 0.12, CON2)
        return
    for i in range(5):
        k.box(-0.07, 0.07, -5 + 2 * i + 0.01, -3 + 2 * i - 0.01, -0.12, 0.12, WHT if i % 2 and k.lod == 0 else CON2)


def bays(k, n, w, L):
    """parking bays side by side along y, painted lines on the ground, a wooden stop at the end of each"""
    k.quiet += 1
    for i in range(n + 1):
        y = (i - n / 2) * w
        k.yard([(-L / 2, y - 0.07), (L / 2, y - 0.07), (L / 2, y + 0.07), (-L / 2, y + 0.07)], (0.75,) * 4, 1, 0.03)
    k.quiet -= 1
    if k.lod < 2:
        for i in range(n):
            k.box(-L / 2 - 0.35, -L / 2 - 0.12, (i - n / 2 + 0.5) * w - 0.9, (i - n / 2 + 0.5) * w + 0.9, 0.0, 0.16, St("wood", (0.30, 0.24, 0.16)))


def bays_5(k):
    bays(k, 5, 4.6, 9.6)


def bays_4(k):
    bays(k, 4, 3.4, 5.6)


def turning(k):
    """where lorries turn (44 m along y, 26 m wide): pairs of wheel tracks in loops, oil where they wait"""
    k.quiet += 1
    n = (40, 20, 12)[k.lod]
    ell = lambda a0, a1, rx, ry, cx=0.0, cy=0.0: [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]      # noqa: E731
    for i, (a0, a1, rx, ry, cx, cy) in enumerate(((-150, 175, 9.5, 14.0, 0, 0), (10, 200, 11.5, 18.0, 0.8, 1.5), (-95, 60, 7.5, 9.0, 3.0, 9.0), (120, 275, 8.5, 11.0, -2.5, -8.0), (-60, 20, 16.0, 20.0, -5.0, 0))):
        for d in (-0.95, 0.95):
            k.strip(ell(a0, a1, rx + d, ry + d, cx, cy), 0.34, 2 if i % 2 else 3 if i == 0 else 2, 0.022 + 0.003 * i, 0.17)
    r = k.rnd
    for x, y, q in ((8.5, -9.5, 1.5), (7.9, -7.6, 0.7), (-8.8, 6.0, 1.2), (-7.6, 8.4, 0.5), (1.5, 1.0, 0.9), (10.2, 6.5, 0.8), (-2.0, -15.5, 1.1), (3.0, 16.5, 0.7)):      # oil
        m = 9 if k.lod < 2 else 6
        ring = [(x + q * r.uniform(0.7, 1.25) * math.cos(2 * math.pi * j / m), y + q * r.uniform(0.7, 1.25) * math.sin(2 * math.pi * j / m)) for j in range(m)]
        for j in range(m):
            k.yard([(x, y), ring[j], ring[(j + 1) % m]], (1.0, 0.0, 0.0), 3, 0.042)
    k.quiet -= 1


def aisle(k):
    """40 m of wheel tracks along y in an aisle (9 m wide), oil drops where lorries stand"""
    k.quiet += 1
    n = (14, 8, 5)[k.lod]
    for i, (x0, amp, ph, y0, y1) in enumerate(((-1.6, 0.6, 0.0, -20, 20), (1.7, 0.5, 2.0, -20, 14), (0.4, 1.5, 4.0, -12, 20))):
        for d in (-0.95, 0.95):
            k.strip([(x0 + d + amp * math.sin(ph + (y0 + (y1 - y0) * j / n) * 0.11), y0 + (y1 - y0) * j / n) for j in range(n + 1)], 0.36, 3 if i == 1 else 2, 0.022 + 0.003 * i, 0.17)
    r = k.rnd
    for x, y, q in ((-3.4, -15.0, 0.9), (3.5, -8.0, 1.3), (3.0, -6.2, 0.5), (-3.8, 2.0, 0.7), (0.5, 7.0, 0.6), (3.6, 13.0, 1.0), (-3.2, 15.5, 1.2)):
        m = 9 if k.lod < 2 else 6
        ring = [(x + q * r.uniform(0.7, 1.25) * math.cos(2 * math.pi * j / m), y + q * r.uniform(0.7, 1.25) * math.sin(2 * math.pi * j / m)) for j in range(m)]
        for j in range(m):
            k.yard([(x, y), ring[j], ring[(j + 1) % m]], (1.0, 0.0, 0.0), 3, 0.042)
    k.quiet -= 1


def cone(k):
    """traffic cone with two white bands"""
    n = (12, 8, 5)[k.lod]
    R_ = St("smooth", (0.62, 0.13, 0.03))
    k.box(-0.19, 0.19, -0.19, 0.19, 0.0, 0.035, BLACK if k.lod == 0 else R_)
    if k.lod == 2:
        k.cyl((0, 0, 0.03), 0.14, 0.03, 0.67, R_, n)
        return
    for z0, z1, c in ((0.03, 0.26, R_), (0.26, 0.38, WHT), (0.38, 0.48, R_), (0.48, 0.57, WHT), (0.57, 0.70, R_)):
        k.cyl((0, 0, z0), 0.145 - 0.165 * z0, 0.145 - 0.165 * z1, z1 - z0, c, n)


def pipe_run(k):
    """10 m of water pipe on concrete feet, with flanges and one valve"""
    n = 8 if k.lod == 0 else 5 if k.lod == 1 else 3
    k.quiet += 1
    for x, z, r in ((0.0, 0.34, 0.11), (0.30, 0.30, 0.06)) if k.lod < 2 else ((0.0, 0.34, 0.11),):
        k.pipe([(x, -5, z), (x, 5, z)], r, St("smooth", (0.16, 0.24, 0.22)) if x == 0 else METAL, n)
    if k.lod == 0:
        for y in (-4.9, 0.0):
            k.cyl((0, y, 0.34), 0.17, 0.17, 0.06, METAL, 10, axis="y", bottom=True)
        k.cyl((0, 1.2, 0.34), 0.03, 0.03, 0.36, METAL, 6)
        k.lathe((0, 1.2, 0.70), [(0.13, 0.0), (0.16, 0.02), (0.13, 0.04)], REDL, 10)
    k.quiet -= 1
    for y in (-3.4, 0.6, 4.2):
        k.box(-0.22, 0.45, y - 0.12, y + 0.12, -0.25, 0.23, CON2)
    k.block(-0.2, 0.4, -5, 5, 0, 0.5)


def _case(k, x0, x1, y0, y1, z0, z1, st, bat, mark=None):
    """wooden case: boards, frame of battens on the long sides and the ends, now and then a brace; mark on both long sides"""
    k.box(x0, x1, y0, y1, z0, z1, st)
    if k.lod:
        return
    e, w = 0.022, 0.085
    for s in (-1, 1):
        y = sorted((y1, y1 + e) if s > 0 else (y0 - e, y0))
        for z in (z0 + 0.01, z1 - w - 0.01):
            k.box(x0 - e, x1 + e, *y, z, z + w, bat, bottom=True)
        for x in (x0 - e, x1 + e - w):
            k.box(x, x + w, *y, z0 + w + 0.01, z1 - w - 0.01, bat)
        if mark and s * k.rnd.random() > -0.75:
            k.print_(mark, ((x0 + x1) / 2 + k.rnd.uniform(-0.12, 0.12), (y1 + 0.004) if s > 0 else (y0 - 0.004), (z0 + z1) / 2), (-s, 0, 0), (0, 0, 1), h=min(0.34, (z1 - z0) * 0.42))
        x = sorted((x1, x1 + e) if s > 0 else (x0 - e, x0))
        for z in (z0 + 0.01, z1 - w - 0.01):
            k.box(*x, y0, y1, z, z + w, bat, bottom=True)


def _crates(k, seed, plan):
    """9 m of goods on pallets: cases of different size, colour and print, a tarpaulin, a gap. plan: what stands on each of the six pallets"""
    import random
    r = random.Random(seed)
    C = [St("f_plank", c) for c in ((0.50, 0.40, 0.27), (0.36, 0.33, 0.28), (0.13, 0.155, 0.085), (0.44, 0.31, 0.17), (0.10, 0.16, 0.18), (0.30, 0.25, 0.18))]
    k.quiet += 1
    if k.lod < 2:
        k.strip([(-4.3, -1.1), (4.3, -1.1), (4.7, -0.7), (4.7, 0.7), (4.3, 1.1), (-4.3, 1.1), (-4.7, 0.7), (-4.7, -0.7), (-4.3, -1.1)], 1.3, 2, 0.018, 0.5)          # trodden round them
    for i, kind in enumerate(plan):
        x, w = -4.45 + 1.5 * i, 1.38
        P_ = C[1]
        if k.lod == 2:
            h = {"three": 2.2, "two": 1.5, "one": 0.9, "tarp": 1.6, "flat": 0.4, "mix": 1.8}[kind]
            k.box(x, x + w, -1.05, 1.05, 0, h, St("f_canvas", (0.20, 0.21, 0.12)) if kind == "tarp" else C[(i * 5 + seed) % 6])
            continue
        for y in (-0.95, 0.0, 0.95):                                                                            # pallet
            k.box(x, x + w, y - 0.06, y + 0.06, 0.0, 0.10, P_)
        for j in range(5 if k.lod == 0 else 1):
            u = (x + j * (w - 0.16) / 4, x + j * (w - 0.16) / 4 + 0.16) if k.lod == 0 else (x, x + w)
            k.box(*u, -1.06, 1.06, 0.10, 0.125, P_, bottom=True)
        marks = ("up", "beans", None, "spare", None, "store")
        z = 0.125
        if kind == "flat":
            for j in range(3):
                k.box(x + r.uniform(-0.04, 0.04), x + w + r.uniform(-0.04, 0.04), -1.03, 1.03, z + 0.03, z + 0.125, P_, bottom=True)
                z += 0.125
            continue
        hs = {"three": (0.78, 0.70, 0.62), "two": (0.80, 0.66), "one": (0.85,), "tarp": (0.75, 0.70), "mix": (0.95, 0.48)}[kind]
        for n, h in enumerate(hs):
            split = (n + i + seed) % 3 != 0 or kind == "tarp"                                                       # two cases side by side, or one across
            for s in (-1, 1) if split else (0,):
                dx, dy, st = r.uniform(-0.05, 0.05), r.uniform(-0.035, 0.035), C[r.randrange(6)]
                y0, y1 = sorted((s * 0.03 + dy, s * 1.02 + dy)) if s else (-0.92 + dy, 0.92 + dy)
                g = 0.10 if n and kind != "tarp" else 0.05
                if n == len(hs) - 1 and split and s == 1 and kind in ("three", "mix"):
                    continue                                                                                    # one has been fetched
                _case(k, x + g + dx, x + w - g + dx, y0, y1, z, z + h - 0.012, st, st.but(col=tuple(min(1.0, v * 1.22) for v in st.col)), marks[(i * 2 + n + seed + s) % 6])
            z += h
        if kind == "tarp":                                                                                      # canvas over it, hangs in folds, held by two ropes
            K_ = St("f_canvas", (0.235, 0.245, 0.140))
            m = 28 if k.lod == 0 else 12
            sq = lambda e, q: [(x + w / 2 + (w / 2 + e) * max(-1, min(1, 1.35 * math.cos(t))), (1.06 + e) * max(-1, min(1, 1.35 * math.sin(t))), q(t)) for t in [2 * math.pi * (j + 0.5) / m for j in range(m)]]      # noqa: E731,B023
            R = [sq(0.05, lambda t: 0.62 + 0.10 * math.sin(3 * t + i) + 0.05 * math.sin(7 * t)), sq(0.035, lambda t: 1.05), sq(0.02, lambda t: z - 0.07), sq(-0.05, lambda t: z + 0.025), sq(-0.45, lambda t: z + 0.045)]      # noqa: B023
            R[0] = [(a + (a - x - w / 2) * 0.05 * math.sin(j * 1.9), b * (1 + 0.035 * math.sin(j * 1.9)), c) for j, (a, b, c) in enumerate(R[0])]
            k.loft(R, K_, ends=(False, True))
            for y in (-0.5, 0.5) if k.lod == 0 else ():
                k.pipe([(x - 0.075, y, 0.10), (x - 0.06, y, z - 0.05), (x + 0.03, y, z + 0.055), (x + w - 0.03, y, z + 0.055), (x + w + 0.06, y, z - 0.05), (x + w + 0.075, y, 0.10)], 0.010, St("smooth", (0.42, 0.34, 0.22), dirt=False), 5)
    k.quiet -= 1
    k.block(-4.5, 4.5, -1.1, 1.1, 0, 2.2)


def crate_row(k): _crates(k, 3, ("three", "two", "tarp", "mix", "two", "one"))
def crate_row_b(k): _crates(k, 8, ("mix", "tarp", "three", "one", "flat", "three"))


def fuel_point(k):
    """two pumps under a flat roof, hose on its hook, sand bucket"""
    k.box(-1.6, 1.6, -4.0, 4.0, -0.4, 0.14, CON2)
    for y in (-3.4, 3.4):
        k.box(-0.09, 0.09, y - 0.09, y + 0.09, 0.14, 3.5, OLIVE2)
    k.box(-2.6, 2.6, -4.6, 4.6, 3.5, 3.72, ROOFG, bottom=True)
    for y in (-1.5, 1.5):
        k.box(-0.32, 0.32, y - 0.45, y + 0.45, 0.14, 1.70, REDL if y < 0 else OCH)
        if k.lod < 2:
            k.quiet += 1
            for s in (-1, 1):
                k.box(*sorted((s * 0.32, s * 0.335)), y - 0.30, y + 0.30, 1.15, 1.55, WHT)
                k.pipe([(s * 0.34, y + 0.38, 1.2), (s * 0.50, y + 0.52, 0.5), (s * 0.48, y + 0.30, 0.32), (s * 0.40, y - 0.1, 0.9)], 0.022, BLACK, 5)
            k.quiet -= 1
    if k.lod < 2:
        k.cyl((0.9, 3.0, 0.14), 0.17, 0.14, 0.32, REDL, 10)
    k.block(-0.35, 0.35, -2.0, 2.0, 0, 1.7)


def gym(k):
    """sports corner: three pull-up bars of different height, parallel bars, sand pit with a frame"""
    W = St("wood", (0.33, 0.25, 0.16))
    for i, h in enumerate((1.9, 2.3, 2.7)):
        for y in (-3.6 + 1.7 * i, -1.9 + 1.7 * i):
            k.box(-0.07, 0.07, y - 0.07, y + 0.07, -0.4, h + 0.1, W)
        k.pipe([(0, -3.6 + 1.7 * i, h), (0, -1.9 + 1.7 * i, h)], 0.022, METAL, 6 if k.lod == 0 else 3)
    for x in (2.4, 2.95):
        for y in (-2.0, 0.0):
            k.box(x - 0.04, x + 0.04, y - 0.04, y + 0.04, -0.3, 1.35, METAL)
        k.pipe([(x, -2.3, 1.37), (x, 0.3, 1.37)], 0.03, METAL, 6 if k.lod == 0 else 3)
    for a, b, c, d in ((1.6, 4.0, 1.0, 1.12), (1.6, 4.0, 3.9, 4.02), (1.6, 1.72, 1.0, 4.0), (3.88, 4.0, 1.0, 4.0)):
        k.box(a, b, c, d, -0.1, 0.18, W)
    for y in (-3.6, -1.9, -0.2, 1.5):
        k.block(-0.08, 0.08, y - 0.08, y + 0.08, 0, 2.4)
    k.block(2.3, 3.05, -2.1, 0.1, 0, 1.4)


NAMES = """tent veg camp_paths stones planter signpost shade drums campfire paving camp_ground parade barrack mess hq sandbags guardhouse barrier_post barrier_arm halt_sign guard_seat tool_cart step_ladder tray_table watchtower water_tower fence_sec gate flagpole flag goal scoreboard genset mast fort_tower
shelter_1 shelter_2 shelter_3 shelter_4 container_a container_b container_c container_d quay crane_base crane_top store crates mole_light workshop fuel_tanks carport barrack_b annex lean_to tank_stand reels sheet_fence shed kerb bays_5 bays_4 turning aisle cone pipe_run crate_row crate_row_b fuel_point gym tyres emplacement radome radar_post radar_dish""".split()
