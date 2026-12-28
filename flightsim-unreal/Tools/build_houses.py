"""The houses of the village (used by build_buildings.py). Every function builds one model into a kitmesh.K at its level of detail."""
import math

from kitmesh import (ACC, BLOCK, BOARDW, CLAP, CLOTH, CONC, CORR, DARKM, DOOR, INSIDE, METAL, PLAST, ROOF, RUST, SHUT, STONE, St, THATCH, TRIM, WALL, WHITE, WOOD, ZINC)

W = lambda u, z=1.0, w=0.95, h=1.25, s=1, **k: dict(u=u, z=z, w=w, h=h, s=s, **k)      # noqa: E731
D = lambda u, z=0.0, w=0.95, h=2.1, **k: dict(u=u, z=z, w=w, h=h, kind="door", **k)      # noqa: E731
BOX_ROOF = St("corr", (0.42, 0.16, 0.11), ROOF)


def lift(ops, z):
    return [dict(o, z=o["z"] + z) for o in ops]


def piers(k, x0, x1, y0, y1, h, st=STONE, step=2.2, s=0.38):
    """stone or block piers with a dark crawl space"""
    nx, ny = max(1, round((x1 - x0) / step)), max(1, round((y1 - y0) / step))
    for i in range(nx + 1):
        for j in range(ny + 1):
            if 0 < i < nx and 0 < j < ny:
                continue
            x, y = x0 + s / 2 + (x1 - x0 - s) * i / nx, y0 + s / 2 + (y1 - y0 - s) * j / ny
            k.box(x - s / 2, x + s / 2, y - s / 2, y + s / 2, -0.6, h, st, top=False)
    k.box(x0 + s, x1 - s, y0 + s, y1 - s, -0.3, h, INSIDE, top=False)


def porch(k, x0, x1, y0, y1, z, zr0, zr1, posts, gap=None, st=CORR, floor=WOOD, rail=TRIM, cross=False, brackets=True, roof=True, over=0.3, post=TRIM, sides=True):
    """veranda in front of a wall at x0: deck at height z, posts at y positions, lean-to roof from zr0 at the wall to zr1.
    gap: (y0, y1) without railing for the steps"""
    k.box(x0, x1, y0, y1, z - 0.10, z, floor, bottom=k.lod == 0)
    k.box(x1 - 0.04, x1 + 0.01, y0, y1, z - 0.24, z - 0.02, post)
    top = zr1 - 0.10
    x = x1 - 0.10
    for y in posts:
        k.box(x - 0.06, x + 0.06, y - 0.06, y + 0.06, z, top, post, top=False)
        k.box(x - 0.13, x + 0.13, y - 0.13, y + 0.13, -0.6, z - 0.1, CONC, top=False)
        if k.lod == 0:
            k.box(x - 0.085, x + 0.085, y - 0.085, y + 0.085, z, z + 0.12, post)
            k.box(x - 0.085, x + 0.085, y - 0.085, y + 0.085, top - 0.3, top - 0.24, post)
    if roof:
        k.box(x - 0.05, x + 0.05, y0, y1, top - 0.14, top, post, bottom=True)
        k.lean(x0, x1 + over, y0 - 0.25, y1 + 0.25, zr0, zr1 - over * (zr0 - zr1) / (x1 - x0), st)
        if brackets:
            for y in posts:
                k.bracket(x, y, top - 0.14, [d for d, ok in (((0, 1), y < y1 - 0.5), ((0, -1), y > y0 + 0.5)) if ok], post)
    if rail:
        for a, b in zip(posts[:-1], posts[1:]):
            if gap and a < (gap[0] + gap[1]) / 2 < b:
                k.rail((x, a + 0.06), (x, gap[0]), z, rail, cross=cross)
                k.rail((x, gap[1]), (x, b - 0.06), z, rail, cross=cross)
                if k.lod < 2:
                    for g in gap:
                        if min(abs(g - a), abs(g - b)) > 0.2:
                            k.box(x - 0.04, x + 0.04, g - 0.04, g + 0.04, z, z + 1.02, post)
            else:
                k.rail((x, a + 0.06), (x, b - 0.06), z, rail, cross=cross)
        if sides:
            for y in (posts[0], posts[-1]):
                k.rail((x0, y), (x - 0.06, y), z, rail, cross=cross)


def chair(k, x, y, z, yaw, st=None):
    """plastic garden chair"""
    if k.lod == 2:
        return
    st = st or WHITE.but(dirt=False)
    k.push(x, y, z, yaw)
    k.box(-0.22, 0.22, -0.22, 0.22, 0.40, 0.44, st, bottom=True)
    k.beam((-0.2, 0, 0.42), (-0.3, 0, 0.85), 0.42, 0.03, st)
    if k.lod == 0:
        for a in (-1, 1):
            for b in (-1, 1):
                k.beam((a * 0.2, b * 0.2, 0.42), (a * 0.25, b * 0.24, 0), 0.04, 0.04, st)
            k.beam((-0.25, a * 0.24, 0.64), (0.2, a * 0.24, 0.62), 0.05, 0.03, st)
            k.beam((0.19, a * 0.24, 0.62), (0.21, a * 0.23, 0.42), 0.04, 0.03, st)
    k.pop()


def pot(k, x, y, z=0.0, r=0.16, col=(0.35, 0.13, 0.07)):
    k.lathe((x, y, z), [(r * 0.7, 0), (r, r * 1.7), (r * 1.1, r * 1.7), (r * 1.1, r * 2.0)], St("smooth", col), 10)
    if k.lod == 0:
        for i in range(17):                      # narrow leaves that hang over
            a = i * 2.4
            w = 0.55 + 0.45 * ((i * 7) % 17) / 17          # outer ones flat, inner ones steep
            e = (x + math.cos(a) * r * 2.5 * w, y + math.sin(a) * r * 2.5 * w, z + r * (5.6 - 3.0 * w * w + 0.4 * math.sin(i * 1.7)))
            m = (x + math.cos(a) * r * 1.25 * w, y + math.sin(a) * r * 1.25 * w, z + r * (4.5 - 0.9 * w))
            s = (-math.sin(a) * r * 0.19, math.cos(a) * r * 0.19)
            g = St("smooth", (0.05, 0.13 + 0.03 * (i % 3), 0.03), dirt=False)
            for rev in (0, 1):
                q = [(x, y, z + r * 1.9), (m[0] + s[0], m[1] + s[1], m[2]), e, (m[0] - s[0], m[1] - s[1], m[2])]
                k.poly(q if rev else q[::-1], g, smooth=True)


def meter(k, side_x, y, z=1.5, top=3.0):
    """electricity meter with a conduit up to the roof, on a wall facing +x at side_x"""
    if k.lod:
        return
    k.box(side_x, side_x + 0.12, y - 0.13, y + 0.13, z, z + 0.38, St("smooth", (0.45, 0.46, 0.45)))
    k.cyl((side_x + 0.12, y, z + 0.24), 0.075, 0.07, 0.05, St("smooth", (0.6, 0.64, 0.64)), 12, axis="x")
    k.pipe([(side_x + 0.04, y, z + 0.38), (side_x + 0.04, y, top)], 0.018, METAL)


# ------------------------------------------------------------------ homes ---

def house_small_b(k):
    """the same with a hip roof"""
    house_small(k, True)


def house_cottage_b(k):
    """the same with a gable roof along the street"""
    house_cottage(k, True)


def house_two_b(k):
    """the same with its gable to the street"""
    house_two(k, True)


def house_small(k, other=False):
    """chattel house: clapboard, steep gable towards the street, small porch"""
    b = 0.55
    x0, x1, y0, y1 = -3.3, 1.7, -2.6, 2.6
    ze, zr = b + 2.55, b + 4.35
    piers(k, x0, x1, y0, y1, b)
    k.eave = ze
    side = lift([W(1.2), W(3.4, s=2)], b)
    k.body(x0, x1, y0, y1, b, ze, CLAP, {"x+": lift([W(1.15, w=0.85), D(2.6), W(4.05, w=0.85)], b), "y+": side, "y-": side, "x-": lift([D(1.3), W(3.6, s=3)], b)}, corner=TRIM)
    k.eave = None
    if other:
        k.hip(x0, x1, y0, y1, ze, zr - 0.25, CORR, over=0.4)
    else:
        k.gable(x0, x1, y0, y1, ze, zr, CORR, CLAP, over=0.4, end=0.3, axis="x")
    porch(k, x1, 3.5, y0, y1, b, ze - 0.05, b + 2.15, (y0 + 0.12, -0.75, 0.75, y1 - 0.12), gap=(-0.69, 0.69))
    k.steps(3.5, 0, 1.3, b, CONC)
    k.push(x0, 1.3, 0, 180)
    k.steps(0, 0, 1.0, b, CONC)
    k.pop()
    chair(k, 2.6, -1.8, b, 10)
    pot(k, 3.25, 2.2, b)
    k.push(0, y0, 0, -90)
    meter(k, 0, -2.6, b + 1.0, ze - 0.2)
    k.bottle(0.22, 2.4)
    k.bottle(0.22, 2.72)
    k.pop()


def house_cottage(k, other=False):
    """hip roof, porch over the whole width with gingerbread"""
    b = 0.45
    x0, x1, y0, y1 = -3.0, 1.3, -3.3, 3.3
    ze, zr = b + 2.6, b + 4.2
    k.box(x0, x1, y0, y1, -0.6, b, STONE, top=False)
    k.eave = ze
    k.body(x0, x1, y0, y1, b, ze, CLAP, {"x+": lift([W(1.2), D(3.3, w=1.15, leaf=SHUT), W(5.4)], b), "y+": lift([W(1.3), W(3.2)], b), "y-": lift([W(1.1, s=2), W(3.0)], b),
                                          "x-": lift([W(1.3), D(3.0), W(5.1, z=1.5, w=0.6, h=0.6, s=0)], b)}, corner=TRIM)
    k.eave = None
    if other:
        k.gable(x0, x1, y0, y1, ze, zr, CORR, CLAP, over=0.35, end=0.3, axis="y")
    else:
        k.hip(x0, x1, y0, y1, ze, zr, CORR, over=0.35)
    porch(k, x1, 3.2, y0, y1, b, ze + 0.02, b + 2.2, (y0 + 0.12, -1.1, 1.1, y1 - 0.12), gap=(-0.75, 0.75), cross=True, st=CORR)
    k.steps(3.2, 0, 1.4, b, CONC)
    k.push(x0, -0.3, 0, 180)
    k.steps(0, 0.3, 1.0, b, CONC)
    k.pop()
    chair(k, 2.3, 2.3, b, -20)
    chair(k, 2.2, 1.45, b, 15)
    pot(k, 2.95, -2.9, b)
    pot(k, 3.4, 1.1, 0, 0.2)
    k.push(x0, 0, 0, 180)
    k.tank(0.75, -2.5, 0.25)
    k.box(0.1, 1.4, -3.15, -1.85, -0.2, 0.25, BLOCK)
    meter(k, 0, 2.9, b + 0.9, ze - 0.2)
    k.pop()
    k.dish(-0.6, -2.6, zr - 1.15, -60)


def house_stilt(k):
    """on posts, open below, outside stair and front deck"""
    f = 2.35
    x0, x1, y0, y1 = -3.4, 1.8, -3.0, 3.0
    ze, zr = f + 2.45, f + 3.75
    for x in (x0 + 0.12, -0.8, x1 - 0.12):
        for y in (y0 + 0.12, 0, y1 - 0.12):
            k.box(x - 0.11, x + 0.11, y - 0.11, y + 0.11, -0.6, f - 0.2, WOOD, top=False)
            k.box(x - 0.2, x + 0.2, y - 0.2, y + 0.2, -0.6, 0.12, CONC)
    if k.lod == 0:
        for y in (y0 + 0.12, y1 - 0.12):
            k.beam((x0 + 0.12, y, 0.3), (-0.8, y, f - 0.3), 0.05, 0.12, WOOD)
            k.beam((-0.8, y, 0.3), (x0 + 0.12, y, f - 0.3), 0.05, 0.12, WOOD)
    k.box(x0, x1, y0, y1, f - 0.22, f, WOOD, bottom=True, ao=0.8)
    k.eave = ze
    k.body(x0, x1, y0, y1, f, ze, BOARDW, {"x+": lift([W(1.2), D(3.0), W(4.8)], f), "y+": lift([W(1.4), W(3.7, s=2)], f), "y-": lift([W(1.4, s=3), W(3.7)], f), "x-": lift([W(1.5), W(4.4)], f)},
           corner=TRIM, reveal=0.10)
    k.eave = None
    k.gable(x0, x1, y0, y1, ze, zr, CORR, BOARDW, over=0.5, end=0.4, gutter=False)
    porch(k, x1, 3.6, y0, y1, f, ze - 0.02, f + 2.1, (y0 + 0.12, 0.0, y1 - 0.12), gap=None, cross=True, brackets=False, post=WOOD, rail=WOOD, sides=False)
    k.rail((x1, y1 - 0.12), (3.5, y1 - 0.12), f, WOOD, cross=True)
    if k.lod < 2:                                    # stair along the side
        m = 11
        for i in range(m):
            z = f * (m - i - 0.0) / (m + 1)
            x = 3.4 - i * 0.29
            k.box(x - 0.3, x, y0 - 1.05, y0 - 0.1, z - 0.045, z, WOOD, bottom=k.lod == 0)
        for y in (y0 - 1.05, y0 - 0.1):
            k.beam((3.45, y, f - 0.1), (3.4 - m * 0.29, y, 0.02), 0.05, 0.2, WOOD)
        k.beam((3.45, y0 - 1.05, f + 0.85), (3.4 - m * 0.29, y0 - 1.05, 0.95), 0.05, 0.07, WOOD)
        k.box(3.35, 3.6, y0 - 1.05, y0 + 0.1, f - 0.1, f, WOOD)
        k.beam((3.5, y0 - 1.05, -0.3), (3.5, y0 - 1.05, f + 0.9), 0.1, 0.1, WOOD)
        k.beam((3.4 - m * 0.29, y0 - 1.05, 0), (3.4 - m * 0.29, y0 - 1.05, 0.98), 0.08, 0.08, WOOD)
    # what stands below
    k.tank(-2.4, 1.9, 0.0, 0.6, 1.25)
    k.crate(-0.2, 1.8, 0.02, yaw=20)
    k.crate(-0.3, 1.75, 0.30, yaw=5)
    if k.lod < 2:                                    # hammock between the posts
        h = St("cloth", (0.55, 0.18, 0.12), ACC, dirt=False)
        n = 8
        for i in range(n):
            r = []
            for q in (i / n, (i + 1) / n):
                r.append((-2.8 + 2.7 * q, 1.45 - 3.2 * q * (1 - q), 0.05 + 0.40 * math.sin(math.pi * q)))
            (a, za, wa), (c, zc, wc) = r
            q = [(-0.4 - wa, a, za + wa * 0.3), (-0.4 + wa, a, za + wa * 0.3), (-0.4 + wc, c, zc + wc * 0.3), (-0.4 - wc, c, zc + wc * 0.3)]
            k.poly(q, h, smooth=True)
            k.poly(q[::-1], h, smooth=True)


def house_two(k, other=False):
    """two storeys, plaster, balcony on posts, hip roof"""
    x0, x1, y0, y1 = -4.2, 2.6, -3.9, 3.9
    b, f2, ze, zr = 0.25, 3.15, 6.0, 7.7
    k.box(x0 - 0.03, x1 + 0.03, y0 - 0.03, y1 + 0.03, -0.6, b, CONC)
    k.eave = ze
    lo = {"x+": [W(1.4, 1.15, 1.2, 1.3, 1), D(3.9, b, 1.15, 2.2, leaf=DOOR), W(6.3, 1.15, 1.2, 1.3, 1)], "y+": [W(1.5, 1.2), W(4.0, 1.2), D(5.9, b)], "y-": [W(1.4, 1.2, s=0), W(3.6, 1.2), W(5.6, 1.2, s=2)], "x-": [W(1.4, 1.2), D(3.9, b), W(6.2, 1.5, 0.7, 0.7, 0)]}
    up = {"x+": [W(1.4, 4.1, 1.0, 1.3, 1), dict(u=3.9, z=f2 + 0.05, w=1.5, h=2.15, kind="window", s=1, nh=3), W(6.3, 4.1, 1.0, 1.3, 1)], "y+": [W(1.5, 4.1), W(3.4, 4.1), W(5.4, 4.1, s=2)], "y-": [W(1.4, 4.1), W(3.4, 4.1), W(5.4, 4.1)], "x-": [W(1.4, 4.1, s=3), W(3.9, 4.1), W(6.3, 4.1)]}
    k.body(x0, x1, y0, y1, b, ze, PLAST, {s: lo[s] + up[s] for s in lo}, reveal=0.2)
    if k.lod < 2:                                    # band between the floors
        for a, c, d, e in ((x1, x1 + 0.05, y0, y1), (x0 - 0.05, x0, y0, y1), (x0, x1, y1, y1 + 0.05), (x0, x1, y0 - 0.05, y0)):
            k.box(a, c, d, e, f2 - 0.12, f2 + 0.06, TRIM, bottom=True)
    k.eave = None
    if other:
        k.gable(x0, x1, y0, y1, ze, zr + 0.35, CORR, PLAST, over=0.5, end=0.4, axis="x")
    else:
        k.hip(x0, x1, y0, y1, ze, zr, CORR, over=0.6)
    porch(k, x1, 4.3, y0 + 0.4, y1 - 0.4, f2, 5.75, 5.3, (y0 + 0.55, -1.15, 1.15, y1 - 0.55), rail=TRIM, brackets=True, floor=CONC, st=CORR, sides=True)
    k.box(x1, 4.35, y0 + 0.3, y1 - 0.3, -0.5, 0.12, CONC)
    for y in (y0 + 0.55, -1.15, 1.15, y1 - 0.55):
        k.box(4.08, 4.32, y - 0.12, y + 0.12, 0.1, f2 - 0.1, PLAST.but(col=(0.8, 0.78, 0.72), tint=0), top=False)
    k.push(0, y0, 0, -90)
    k.ac(0, -1.6, 3.4)
    meter(k, 0, -3.8, 1.3, 5.6)
    k.pop()
    k.push(0, y1, 0, 90)
    k.ac(0, 0.7, 3.3)
    k.pop()
    pot(k, 4.0, -2.4, 0.12, 0.22)
    pot(k, 4.0, 2.2, f2, 0.17)
    chair(k, 3.5, -2.3, f2, 0)
    k.dish(-3.4, 2.6, 6.35, 120)
    k.tank(-5.0, -2.8, 0.0, 0.65, 1.4)


def house_block(k):
    """the unfinished concrete house of every Caribbean village: flat roof, reinforcement left standing for the next floor"""
    x0, x1, y0, y1 = -4.0, 2.4, -3.6, 3.6
    b, ze = 0.3, 3.35
    k.box(x0 - 0.05, x1 + 1.9, y0 - 0.05, y1 + 0.05, -0.6, b, CONC)
    k.eave = ze
    k.body(x0, x1, y0, y1, b, ze, PLAST, {"x+": [W(1.5, 1.15, 1.4, 1.2, 0, nh=3), D(3.5, b, 1.0), W(5.6, 1.15, 1.4, 1.2, 0, nh=3)], "y+": [W(1.6, 1.3, 1.1, 1.0, 0), W(4.6, 1.3, 1.1, 1.0, 0)],
                                          "y-": [W(1.5, 1.7, 0.7, 0.6, 0), W(3.4, 1.3, 1.1, 1.0, 0), D(5.4, b)], "x-": [W(5.2, 1.3, 1.1, 1.0, 0)]}, reveal=0.18)
    k.eave = None
    k.box(x0 - 0.25, x1 + 1.95, y0 - 0.25, y1 + 0.25, ze, ze + 0.2, CONC, bottom=True)
    if k.lod < 2:                                    # iron bars before the front windows
        for u in (-2.1, 2.0):
            for i in range(9):
                k.beam((x1 + 0.03, u - 0.65 + i * 0.1625, 1.15), (x1 + 0.03, u - 0.65 + i * 0.1625, 2.35), 0.018, 0.018, WHITE.but(dirt=False))
            for z in (1.3, 1.75, 2.2):
                k.box(x1 + 0.02, x1 + 0.045, u - 0.68, u + 0.68, z, z + 0.025, WHITE.but(dirt=False))
    for y in (y0 + 0.12, 0.95, -0.95, y1 - 0.12):
        k.box(x1 + 1.6, x1 + 1.82, y - 0.11, y + 0.11, b, ze, PLAST.but(tint=0, col=(0.75, 0.73, 0.68)), top=False)
    for a, c in ((y0 + 0.2, -1.05), (1.05, y1 - 0.2)):
        k.box(x1 + 1.63, x1 + 1.79, a, c, b, b + 0.75, PLAST)
        k.box(x1 + 1.58, x1 + 1.84, a, c, b + 0.75, b + 0.82, CONC)
    k.steps(x1 + 1.9, 0, 1.6, b, CONC)
    # columns with bars, tank, dish, washing line posts on the roof
    for x in (x0 + 0.1, -0.8, x1 - 0.2):
        for y in (y0 + 0.1, y1 - 0.1):
            k.box(x - 0.13, x + 0.13, y - 0.13, y + 0.13, ze + 0.2, ze + 0.75, BLOCK)
            if k.lod == 0:
                for sx in (-0.08, 0.08):
                    for sy in (-0.08, 0.08):
                        k.beam((x + sx, y + sy, ze + 0.7), (x + sx * 1.6, y + sy * 1.3, ze + 1.55), 0.014, 0.014, St("smooth", (0.16, 0.07, 0.04)))
    k.box(x0 + 0.5, x0 + 2.0, -0.8, 0.8, ze + 0.2, ze + 0.75, BLOCK)
    k.tank(x0 + 1.25, 0, ze + 0.75, 0.62, 1.3)
    k.dish(1.6, -2.7, ze + 0.2, 35)
    if k.lod < 2:                                    # stair to the roof at the back
        m = 14
        for i in range(m):
            z = (ze + 0.2) * (i + 1) / m
            k.box(x0 - 1.15, x0 - 0.05, y1 - 0.2 - (i + 1) * 0.27, y1 - 0.2 - i * 0.27, -0.3, z, CONC)
            k.box(x0 - 1.27, x0 - 1.15, y1 - 0.2 - (i + 1) * 0.27, y1 - 0.2 - i * 0.27, -0.3, z + 0.22, PLAST)      # cheek wall of the stairs
    k.push(0, y1, 0, 90)
    k.ac(0, -1.2, 2.3)
    meter(k, 0, 3.1, 1.3, 3.2)
    k.pop()
    chair(k, 3.4, 2.4, b, 5)
    chair(k, 3.4, -2.6, b, 20)
    k.crate(-2.0, y0 - 0.5, 0, yaw=8)


def house_colonial(k):
    """old merchant's house: stone ground floor with arches, galleries on two floors"""
    x0, x1, y0, y1 = -4.6, 2.6, -5.0, 5.0
    b, f2, ze, zr = 0.35, 3.7, 6.9, 9.0
    k.box(x0 - 0.05, 5.0, y0 - 0.05, y1 + 0.05, -0.6, b, STONE)
    k.eave = ze
    lo = {"x+": [dict(u=v, z=b, w=1.25, h=2.45, kind="door", leaf=SHUT) for v in (1.4, 5.0, 8.6)] + [W(3.2, 1.3, 1.0, 1.4), W(6.8, 1.3, 1.0, 1.4)],
          "y+": [W(1.5, 1.3), W(3.8, 1.3), W(6.0, 1.3)], "y-": [W(1.4, 1.3), W(3.6, 1.3), D(5.8, b)], "x-": [W(1.6, 1.3), W(4.0, 1.3), D(6.2, b), W(8.4, 1.3)]}
    up = {"x+": [dict(u=v, z=f2 + 0.05, w=1.05, h=2.3, kind="window", s=1, nh=3) for v in (1.4, 3.8, 6.2, 8.6)], "y+": [W(1.5, 4.7, h=1.4), W(3.8, 4.7, h=1.4), W(6.0, 4.7, h=1.4)],
          "y-": [W(1.5, 4.7, h=1.4), W(3.8, 4.7, h=1.4), W(6.0, 4.7, h=1.4, s=2)], "x-": [W(1.6, 4.7, h=1.4), W(4.0, 4.7, h=1.4), W(6.2, 4.7, h=1.4), W(8.4, 4.7, h=1.4, s=3)]}
    k.body(x0, x1, y0, y1, b, f2 - 0.05, PLAST, lo, reveal=0.24)
    k.body(x0, x1, y0, y1, f2 - 0.05, ze, CLAP, up, corner=TRIM)
    k.eave = None
    k.hip(x0, x1, y0, y1, ze, zr, CORR, over=0.45)
    ps = [y0 + 0.15 + (y1 - y0 - 0.3) * i / 5 for i in range(6)]
    porch(k, x1, 4.9, y0, y1, f2, 6.75, 6.25, ps, cross=False, floor=WOOD)
    for y in ps:                                      # heavy columns below
        if k.lod:
            k.box(4.62, 4.96, y - 0.17, y + 0.17, b, f2 - 0.45, STONE, top=False)
        else:                                         # single blocks, no two laid quite the same
            k.block(4.62, 4.96, y - 0.17, y + 0.17, b, f2 - 0.45)
            k.quiet += 1
            z, n_ = b - 0.02, 9
            for i in range(n_):
                h_ = (f2 - 0.43 - b) / n_
                u, v, w = k.rnd.uniform(-0.012, 0.012), k.rnd.uniform(-0.012, 0.012), k.rnd.uniform(0.165, 0.192)
                k.box(4.79 + u - w, 4.79 + u + w, y + v - w, y + v + w, z, z + h_ - 0.007, (lambda g_: St("concrete", (0.50 * g_, 0.43 * g_, 0.31 * g_)))(k.rnd.uniform(0.80, 1.12)))
                z += h_
            k.box(4.628, 4.952, y - 0.162, y + 0.162, b, f2 - 0.45, CONC.but(col=(0.50, 0.46, 0.38)), top=False)      # mortar nearly flush with the stones
            k.quiet -= 1
        k.box(4.56, 5.02, y - 0.23, y + 0.23, f2 - 0.45, f2 - 0.3, TRIM, bottom=True)
    k.box(4.6, 4.98, y0, y1, f2 - 0.3, f2 - 0.1, TRIM, bottom=True)
    k.steps(5.0, 0, 2.2, b, STONE)
    for y in (-1.8, 1.8):                             # benches below the windows, not in front of the doors
        k.box(x1 + 0.1, x1 + 0.55, y - 0.7, y + 0.7, b + 0.4, b + 0.46, WOOD, bottom=True)
        for s in (-0.5, 0.5):
            k.box(x1 + 0.12, x1 + 0.5, y + s - 0.04, y + s + 0.04, b, b + 0.4, WOOD)
    pot(k, 4.4, -1.6, b, 0.22)
    pot(k, 4.4, 1.6, b, 0.22)
    chair(k, 3.6, -3.6, f2, 0, WOOD)
    chair(k, 3.6, 2.0, f2, 0, WOOD)
    k.push(0, y1, 0, 90)
    k.ac(0, 1.3, 3.95)
    meter(k, 0, 4.2, 1.4, 6.4)
    k.pop()


def annex(k):
    """kitchen or room built on to the back wall later; the house stands on its +x side"""
    k.push(0, 0, 0, 180)
    x0, x1, y0, y1, z0, z1 = -1.25, 1.2, -1.85, 1.85, 2.42, 2.02
    k.box(x0, x1 + 0.05, y0 - 0.05, y1 + 0.05, -0.6, 0.14, BLOCK)
    k.body(x0, x1, y0, y1, 0.14, z1 - 0.04, BOARDW, {"x+": [W(0.9, 1.0, 0.8, 0.7)], "y+": [D(1.3, 0.14, 0.8)], "y-": [W(1.3, 1.0, 0.7, 0.7)]})
    for y, s in ((y0, 1), (y1, -1)):
        q = [(x0, y, z1 - 0.05), (x1, y, z1 - 0.05), (x1, y, z1 - 0.02), (x0, y, z0 - 0.03)]
        k.poly(q if s > 0 else q[::-1], BOARDW)
    k.lean(x0 - 0.02, x1 + 0.32, y0 - 0.25, y1 + 0.25, z0, z1 - 0.06, ZINC)
    k.pipe([(-0.5, -0.7, 2.2), (-0.5, -0.7, 2.75)], 0.06, RUST, 8)
    k.pop()


def shed(k):
    """shed of boards and old sheets behind a house, with a roof over the firewood"""
    x0, x1, y0, y1, ze = -1.2, 1.2, -1.6, 1.2, 2.15
    k.eave = ze
    k.body(x0, x1, y0, y1, 0.05, ze, CLAP, {"x+": [D(1.4, 0.05, 0.9, h=1.8)], "y+": [W(1.2, 1.1, 0.6, 0.6, 0)]})
    k.eave = None
    k.box(x0 - 0.03, x1 + 0.03, y0 - 0.03, y1 + 0.03, -0.5, 0.06, BLOCK)
    k.gable(x0, x1, y0, y1, ze, ze + 0.75, CORR, CLAP, over=0.22, end=0.2, axis="y", gutter=False, vent=False)
    k.push(0, y1, 0, 90)
    k.lean(0, 1.15, x0, x1, 2.1, 1.8, CORR)
    k.pop()
    for x in (x0 + 0.05, x1 - 0.05):
        k.box(x - 0.05, x + 0.05, y1 + 1.0, y1 + 1.1, -0.4, 1.78, WOOD)
    if k.lod < 2:
        for i in range(9):
            k.cyl((x0 + 0.2, y1 + 0.2 + 0.17 * (i % 5) + 0.08 * (i // 5), 0.08 + 0.15 * (i // 5)), 0.075, 0.075, 1.5, WOOD, 7, axis="x")


def hut_fisher(k):
    """boards, patched tin roof, nets"""
    x0, x1, y0, y1 = -2.2, 1.6, -2.2, 2.2
    b, ze, zr = 0.35, 2.6, 3.55
    piers(k, x0, x1, y0, y1, b, WOOD, 1.8, 0.2)
    k.eave = ze
    k.body(x0, x1, y0, y1, b, ze, BOARDW.but(scale=1.2), {"x+": [D(1.3, b, 0.9, 1.95, leaf=WOOD), dict(u=3.2, z=1.2, w=1.0, h=0.85, kind="open", s=0)], "y+": [W(1.9, 1.15, 0.8, 0.8, 1)], "y-": [W(1.9, 1.15, 0.8, 0.8, 3)], "x-": []}, trim=WOOD, reveal=0.06)
    k.eave = None
    k.gable(x0, x1, y0, y1, ze, zr, ZINC.but(sl="corr", col=(0.40, 0.36, 0.32)), BOARDW, over=0.35, end=0.3, fascia=WOOD, gutter=False, vent=False)
    if k.lod < 2:
        k.push(0, 0, 0)
        k.beam((x1 + 0.1, 1.55, 2.05), (x1 + 0.75, 1.55, 2.4), 1.05, 0.03, BOARDW)     # flap held open by a stick
        k.beam((x1 + 0.03, 0.55, 1.25), (x1 + 0.7, 0.55, 2.35), 0.03, 0.03, WOOD)
        k.pop()
    porch(k, x1, 3.2, y0, y1, 0.25, 2.55, 2.2, (y0 + 0.1, y1 - 0.1), st=THATCH, post=WOOD, rail=None, brackets=False, floor=WOOD)
    net = St("cloth", (0.10, 0.24, 0.22), dirt=False)
    if k.lod < 2:
        n = 6
        for i in range(n):                              # net drying on the side wall
            a, c = -1.6 + 3.0 * i / n, -1.6 + 3.0 * (i + 1) / n
            za, zc = 1.95 - 0.25 * math.sin(math.pi * i / 2), 1.95 - 0.25 * math.sin(math.pi * (i + 1) / 2)
            k.poly([(c, y1 + 0.06, 0.5 + 0.2 * (i % 2)), (a, y1 + 0.06, 0.5 + 0.2 * ((i + 1) % 2)), (a, y1 + 0.05, za), (c, y1 + 0.05, zc)], net)
        for i, c in enumerate(((0.6, 0.12, 0.05), (0.7, 0.6, 0.1), (0.6, 0.12, 0.05), (0.75, 0.75, 0.7))):
            k.lathe((2.7, -1.5 + i * 0.28, 0.25), [(0.03, 0), (0.12, 0.08), (0.12, 0.2), (0.03, 0.28)], St("smooth", c), 8)
    k.crate(2.4, 1.5, 0.25, yaw=12)
    k.cyl((-1.6, y0 - 0.4, 0), 0.29, 0.29, 0.88, RUST.but(col=(0.05, 0.16, 0.30)), 14)


# ------------------------------------------------------------------ bigger buildings ---

def shop(k):
    """ground floor shop with a painted sign and awning, flat above"""
    x0, x1, y0, y1 = -4.0, 3.4, -4.0, 4.0
    b, f2, ze = 0.2, 3.3, 6.2
    k.box(x0 - 0.03, x1 + 1.5, y0 - 0.03, y1 + 0.03, -0.6, b, CONC)
    k.eave = ze + 0.5
    lo = {"x+": [dict(u=2.0, z=0.75, w=2.5, h=1.75, kind="shop", casing=True), D(4.1, b, 1.1, 2.3), dict(u=6.2, z=b, w=1.9, h=2.35, kind="open", leaf=SHUT)],
          "y+": [W(1.6, 1.3, s=0), W(4.4, 1.3, s=0), D(6.3, b)], "y-": [W(1.6, 1.3, s=3), W(4.2, 1.3, s=0)], "x-": [W(1.6, 1.3, s=0), D(4.2, b), W(6.4, 1.3, s=0)]}
    up = {"x+": [W(1.3, 4.2), W(4.0, 4.2), W(6.7, 4.2, s=2)], "y+": [W(1.6, 4.2), W(4.0, 4.2), W(6.0, 4.2)], "y-": [W(1.6, 4.2), W(4.0, 4.2, s=3), W(6.0, 4.2)], "x-": [W(1.6, 4.2), W(4.0, 4.2), W(6.4, 4.2)]}
    k.body(x0, x1, y0, y1, b, ze + 0.5, PLAST, {s: lo[s] + up[s] for s in lo}, reveal=0.2)
    k.eave = None
    # parapet with a stepped front, roof behind
    k.box(x0 + 0.2, x1 - 0.2, y0 + 0.2, y1 - 0.2, ze, ze + 0.05, CONC)
    for a, c, d, e in ((x1 - 0.2, x1, y0, y1), (x0, x0 + 0.2, y0, y1), (x0, x1, y1 - 0.2, y1), (x0, x1, y0, y0 + 0.2)):
        k.box(a - 0.04, c + 0.04, d - 0.04, e + 0.04, ze + 0.5, ze + 0.6, TRIM, bottom=True)
    k.box(x1 - 0.2, x1, -1.7, 1.7, ze + 0.6, ze + 1.15, PLAST)
    k.box(x1 - 0.24, x1 + 0.04, -1.75, 1.75, ze + 1.15, ze + 1.24, TRIM, bottom=True)
    if k.lod < 2:
        k.box(x1, x1 + 0.06, y0, y1, f2 - 0.05, f2 + 0.12, TRIM, bottom=True)
    # awning
    aw = St("cloth", (0.55, 0.12, 0.10), ACC)
    n = 12 if k.lod == 0 else 1
    for i in range(n):
        a, c = y0 + 0.2 + (y1 - y0 - 0.4) * i / n, y0 + 0.2 + (y1 - y0 - 0.4) * (i + 1) / n
        s = aw if i % 2 == 0 or n == 1 else CLOTH.but(col=(0.8, 0.78, 0.7))
        q = [(x1, a, 3.05), (x1 + 1.45, a, 2.55), (x1 + 1.45, c, 2.55), (x1, c, 3.05)]
        k.poly(q, s)
        k.poly(q[::-1], s, ao=0.55)
        k.poly([(x1 + 1.45, a, 2.32 + 0.04 * (i % 2)), (x1 + 1.45, c, 2.32 + 0.04 * (i % 2)), (x1 + 1.45, c, 2.55), (x1 + 1.45, a, 2.55)], s)
    if k.lod < 2:
        for y in (y0 + 0.25, 0, y1 - 0.25):
            k.pipe([(x1 + 1.42, y, b), (x1 + 1.42, y, 2.54)], 0.025, METAL)
    k.sign("laden", 3.4, 0.85, x1 + 0.1, 0.3, 3.36)
    k.push(0, y0, 0, -90)
    k.ac(0, 1.2, 3.4)
    k.ac(0, -1.6, 3.4)
    meter(k, 0, -3.2, 1.4, 6.0)
    k.pop()
    k.tank(-2.6, 2.2, ze + 0.05, 0.6, 1.3)
    k.dish(1.5, -2.6, ze + 0.05, 40)
    # goods before the door
    for i, (y, col) in enumerate(((-3.2, (0.6, 0.25, 0.03)), (-2.55, (0.25, 0.4, 0.05)), (-1.9, (0.6, 0.45, 0.05)))):
        k.crate(x1 + 0.55, y, b + 0.35, fill=col, yaw=90)
        k.box(x1 + 0.3, x1 + 0.8, y - 0.3, y + 0.3, b, b + 0.35, WOOD)
    k.bottle(x1 + 0.3, 3.7, b)
    k.box(x1 + 0.15, x1 + 0.75, 0.75, 1.35, b, b + 1.5, St("smooth", (0.55, 0.05, 0.04)))         # drinks fridge
    k.box(x1 + 0.75, x1 + 0.77, 0.82, 1.28, b + 0.3, b + 1.4, St("smooth", (0.03, 0.04, 0.045), dirt=False))


def church(k):
    """white church, tower over the entrance (front +x)"""
    b = 0.4
    x0, x1, y0, y1 = -11.0, 6.5, -4.2, 4.2
    ze, zr = 5.6, 9.0
    P = PLAST.but(tint=0, col=(0.83, 0.80, 0.72))
    B = St("smooth", (0.75, 0.72, 0.62))
    RF = CORR.but(tint=0, col=(0.36, 0.09, 0.06))
    BL = SHUT.but(tint=0, col=(0.08, 0.20, 0.32))
    k.box(x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, -0.8, b, STONE)
    k.eave = ze
    w = [dict(u=2.0 + i * 3.4, z=1.7, w=1.05, h=2.5, s=1, nh=4, t=0.14) for i in range(5)]
    k.body(x0, x1, y0, y1, b, ze, P, {"y+": w, "y-": w, "x-": [D(1.6, b), W(6.4, 2.2, 0.9, 1.6)], "x+": []}, reveal=0.32, trim=B, shut=BL)
    k.eave = None
    k.gable(x0, x1, y0, y1, ze, zr, RF, P, over=0.45, end=0.25, vent=False)
    for i in range(6):                                 # buttresses
        x = x0 + 0.3 + i * 3.4
        for s in (-1, 1):
            c, d = sorted((s * 4.2, s * 4.75))
            k.box(x - 0.3, x + 0.3, c, d, -0.6, 3.4, P)
            if k.lod < 2:
                q = [(x - 0.3, s * 4.75, 3.4), (x + 0.3, s * 4.75, 3.4), (x + 0.3, s * 4.2, 4.3), (x - 0.3, s * 4.2, 4.3)]
                k.poly(q if s < 0 else [q[1], q[0], q[3], q[2]], P)
                for sx in (-0.3, 0.3):
                    t = [(x + sx, s * 4.2, 3.4), (x + sx, s * 4.75, 3.4), (x + sx, s * 4.2, 4.3)]
                    k.poly(t if (sx > 0) == (s > 0) else t[::-1], P)
    # tower
    tx0, tx1, th = 5.2, 9.0, 10.6
    k.box(tx0 - 0.1, tx1 + 0.1, -2.0, 2.0, -0.8, b, STONE)
    k.eave = th
    k.body(tx0, tx1, -1.9, 1.9, b, th, P, {"x+": [dict(u=1.9, z=b, w=1.7, h=2.9, kind="door", leaf=DOOR.but(tint=0, col=(0.16, 0.08, 0.04)), t=0.2), dict(u=1.9, z=5.0, w=1.0, h=1.5, s=0, t=0.14), dict(u=1.9, z=8.1, w=1.2, h=1.7, kind="louvre", t=0.14)],
                                           "y+": [dict(u=1.9, z=4.8, w=0.8, h=1.4, s=0), dict(u=1.9, z=8.1, w=1.2, h=1.7, kind="louvre", t=0.14)], "y-": [dict(u=1.9, z=4.8, w=0.8, h=1.4, s=0), dict(u=1.9, z=8.1, w=1.2, h=1.7, kind="louvre", t=0.14)], "x-": [dict(u=1.9, z=9.2, w=1.0, h=0.9, kind="louvre")]}, reveal=0.3, trim=B, shut=BL)
    k.eave = None
    for z, o in ((3.7, 0.08), (7.4, 0.1), (th, 0.28)):
        k.box(tx0 - o, tx1 + o, -1.9 - o, 1.9 + o, z, z + 0.2, B, bottom=True)
    k.hip(tx0, tx1, -1.9, 1.9, th + 0.2, th + 3.6, RF, over=0.3, rafters=False, gutter=False)
    c = (tx0 + tx1) / 2
    k.box(c - 0.05, c + 0.05, -0.05, 0.05, th + 3.4, th + 5.3, B.but(col=(0.75, 0.74, 0.7)))
    k.box(c - 0.05, c + 0.05, -0.5, 0.5, th + 4.5, th + 4.62, B, bottom=True)
    k.steps(tx1 + 0.1, 0, 3.2, b, STONE, run=0.4, rise=0.14)
    for s in (-1, 1):
        k.box(tx1 + 1.4, tx1 + 3.0, s * 2.6 - 0.25, s * 2.6 + 0.25, 0.42, 0.48, WOOD, bottom=True)
        for q in (1.55, 2.8):
            k.box(tx1 + q, tx1 + q + 0.1, s * 2.6 - 0.2, s * 2.6 + 0.2, -0.2, 0.42, CONC)


def stall(k, x, y, yaw, kinds, tint=ACC, col=(0.5, 0.1, 0.08)):
    """market stall: table with sloping crates, awning on poles"""
    k.push(x, y, 0, yaw)
    k.box(-0.55, 0.55, -1.2, 1.2, 0.72, 0.78, WOOD, bottom=True)
    if k.lod < 2:
        for a in (-0.48, 0.48):
            for c in (-1.1, 1.1):
                k.box(a - 0.035, a + 0.035, c - 0.035, c + 0.035, 0, 0.72, WOOD, top=False)
    cl = St("cloth", col, tint, dirt=False)
    n = 8 if k.lod == 0 else 1
    for i in range(n):
        a, c = -1.45 + 2.9 * i / n, -1.45 + 2.9 * (i + 1) / n
        s = cl if i % 2 == 0 or n == 1 else CLOTH
        q = [(-0.8, a, 2.45), (1.05, a, 2.1), (1.05, c, 2.1), (-0.8, c, 2.45)]
        k.poly(q, s)
        k.poly(q[::-1], s, ao=0.5)
        k.poly([(1.05, a, 1.9), (1.05, c, 1.9), (1.05, c, 2.1), (1.05, a, 2.1)], s)
    if k.lod < 2:
        for px, pz in ((-0.75, 2.42), (1.0, 2.1)):
            for py in (-1.4, 1.4):
                k.pipe([(px, py, 0), (px, py, pz)], 0.022, WOOD)
        if k.lod == 0:
            k.poly([(0.56, -1.2, 0.2), (0.56, 1.2, 0.2), (0.56, 1.2, 0.76), (0.56, -1.2, 0.76)], cl.but(tint=0, col=(0.5, 0.45, 0.33)))
    for i, f in enumerate(kinds):
        k.push(0.1, -0.85 + i * 0.57, 0.8, 90, 0)
        k.crate(0, 0, 0, 0.8, 0.5, 0.18, fill=f)
        k.pop()
    if k.lod == 0:
        k.crate(-0.3, 0.7, 0.02, yaw=10, fill=kinds[0])
        k.crate(0.1, -0.6, 0.02, yaw=-6)
    k.pop()


MANGO, LIME, BANANA, COCO, TOMATO, FISH, PINE = (0.62, 0.22, 0.03), (0.16, 0.30, 0.03), (0.62, 0.45, 0.04), (0.12, 0.17, 0.04), (0.50, 0.05, 0.03), (0.42, 0.45, 0.47), (0.38, 0.22, 0.05)


def market(k):
    """open hall with a tin roof, stalls inside and around"""
    x0, x1, y0, y1 = -4.2, 4.2, -7.0, 7.0
    k.box(x0 - 0.3, x1 + 0.3, y0 - 0.3, y1 + 0.3, -0.7, 0.14, CONC)
    ps = [y0 + 0.2 + (y1 - y0 - 0.4) * i / 4 for i in range(5)]
    ze = 3.2
    for y in ps:
        for x in (x0 + 0.2, x1 - 0.2):
            k.box(x - 0.1, x + 0.1, y - 0.1, y + 0.1, 0.14, ze, WOOD, top=False)
            k.box(x - 0.2, x + 0.2, y - 0.2, y + 0.2, 0.1, 0.55, CONC)
            if k.lod < 2:
                for s in (-1, 1):
                    if y0 + 0.5 < y + s * 0.8 < y1 - 0.5:
                        k.beam((x, y, ze - 0.95), (x, y + s * 0.75, ze - 0.1), 0.07, 0.09, WOOD)
        k.beam((x0 + 0.1, y, ze + 0.02), (x1 - 0.1, y, ze + 0.02), 0.10, 0.2, WOOD)
        if k.lod < 2:
            k.box(-0.06, 0.06, y - 0.06, y + 0.06, ze + 0.1, ze + 1.75, WOOD)
            for s in (-1, 1):
                k.beam((s * 2.1, y, ze + 0.1), (s * 0.05, y, ze + 0.95), 0.07, 0.1, WOOD)
                k.beam((s * 4.0, y, ze + 0.1), (0, y, ze + 1.75), 0.07, 0.14, WOOD)
    for x in (x0 + 0.2, x1 - 0.2):
        k.beam((x, y0, ze + 0.06), (x, y1, ze + 0.06), 0.12, 0.2, WOOD)
    k.gable(x0, x1, y0, y1, ze + 0.15, ze + 1.95, CORR, WOOD, over=0.75, end=0.6, axis="y", wall_ends=False, rafters=False, fascia=TRIM)
    k.sign("markt", 3.0, 0.75, x1 + 0.80, 0, ze - 0.62)
    k.push(0, 0, 0.14)
    stall(k, 1.9, -4.6, 0, (MANGO, LIME, BANANA, TOMATO))
    stall(k, 1.9, -1.0, 0, (COCO, PINE, MANGO, LIME), 0, (0.10, 0.28, 0.45))
    stall(k, 1.9, 2.6, 0, (FISH, FISH, FISH, LIME), 0, (0.62, 0.45, 0.10))
    stall(k, -2.2, -3.2, 180, (TOMATO, BANANA, COCO, MANGO), 0, (0.12, 0.35, 0.22))
    stall(k, -2.2, 1.4, 180, (LIME, PINE, BANANA, COCO))
    k.pop()
    for i in range(3):
        k.crate(-0.4 + 0.1 * i, 5.6 + 0.6 * (i % 2), 0.14 + 0.29 * (i // 2), yaw=i * 11, fill=(COCO, MANGO, None)[i])
    k.crate(4.9, 5.2, 0, yaw=30)
    k.crate(4.95, 5.25, 0.29, yaw=12, fill=PINE)


def distillery(k):
    x0, x1, y0, y1 = -9.0, 8.0, -5.5, 5.5
    b, ze, zr = 0.3, 5.4, 8.2
    k.box(x0 - 0.1, x1 + 0.1, y0 - 0.1, y1 + 0.1, -0.8, b, STONE)
    k.eave = ze
    w = [dict(u=2 + i * 3.2, z=2.0, w=1.3, h=1.7, s=1, nh=4) for i in range(5)]
    S_ = PLAST.but(tint=0, col=(0.66, 0.47, 0.25))          # limewashed render between hewn corner stones, on a base of rubble
    k.quoins(x0, x1, y0, y1, b, ze)
    k.body(x0, x1, y0, y1, b, ze, S_, {"y+": w, "y-": w[:3] + [dict(u=13.5, z=b, w=3.0, h=3.4, kind="garage", leaf=SHUT)], "x+": [dict(u=5.5, z=b, w=3.0, h=3.3, kind="open" if k.lod == 2 else "none", casing=False), W(9.3, 1.9, 1.2, 1.6)], "x-": [W(2, 1.9), W(8.5, 1.9)]}, reveal=0.35)
    k.eave = None
    k.gable(x0, x1, y0, y1, ze, zr, CORR.but(col=(0.36, 0.14, 0.08), tint=0), S_, over=0.5, end=0.3)
    if k.lod < 2:                                       # behind the open door: a room with the still, racks of barrels, demijohns under a lamp
        X0, X1, a, c, zt = 3.6, x1 - 0.30, -2.6, 2.6, 4.1
        IN, FL = PLAST.but(tint=0, col=(0.50, 0.40, 0.26), dirt=False), CONC.but(dirt=False)
        k.poly([(X0, a, b + 0.01), (x1, a, b + 0.01), (x1, c, b + 0.01), (X0, c, b + 0.01)], FL, ao=0.6)
        k.poly([(X0, a, b), (X0, c, b), (X0, c, zt), (X0, a, zt)], IN, ao=0.55)
        k.poly([(X1, a, b), (X0, a, b), (X0, a, zt), (X1, a, zt)], IN, ao=0.5)
        k.poly([(X0, c, b), (X1, c, b), (X1, c, zt), (X0, c, zt)], IN, ao=0.5)
        k.poly([(X0, c, zt), (X1, c, zt), (X1, a, zt), (X0, a, zt)], WOOD.but(dirt=False), ao=0.35)
        for y_a, y_b in ((a, -1.5), (1.5, c)):          # inside of the front wall
            k.poly([(X1, y_a, b), (X1, y_b, b), (X1, y_b, zt), (X1, y_a, zt)][::-1], IN, ao=0.4)
        for y_ in (-1.5, 1.5):                          # sides and head of the opening
            q = [(X1, y_, b), (x1, y_, b), (x1, y_, b + 3.3), (X1, y_, b + 3.3)]
            k.poly(q if y_ > 0 else q[::-1], S_, ao=0.8)
        k.poly([(X1, -1.5, b + 3.3), (X1, 1.5, b + 3.3), (x1, 1.5, b + 3.3), (x1, -1.5, b + 3.3)], WOOD, ao=0.6)
        k.quiet += 1
        for r_ in range(3):                             # racks along the back wall
            k.box(X0 + 0.05, X0 + 0.75, a + 0.1, 0.9, b + 0.08 + r_ * 0.85, b + 0.16 + r_ * 0.85, WOOD.but(dirt=False), bottom=True)
            for i in range(4):
                k.push(X0 + 0.42, a + 0.55 + i * 0.80, b + 0.48 + r_ * 0.85, 0)
                k.cyl((-0.36, 0, 0), 0.25, 0.31, 0.36, WOOD.but(dirt=False), 12, axis="x", cap=False)
                k.cyl((0, 0, 0), 0.31, 0.25, 0.36, WOOD.but(dirt=False), 12, axis="x")
                k.pop()
        COP = St("smooth", (0.42, 0.155, 0.065), dirt=False)
        k.lathe((X0 + 1.5, 1.65, b), [(0.62, 0), (0.70, 0.45), (0.66, 0.95), (0.34, 1.30), (0.20, 1.55), (0.16, 2.0), (0.03, 2.12)], COP, 18)
        k.pipe([(X0 + 1.5, 1.65, b + 2.05), (X0 + 1.3, 1.2, b + 2.3), (X0 + 1.2, 0.4, b + 1.9), (X0 + 1.2, 0.35, b + 1.0)], 0.07, COP, 8)
        k.cyl((X0 + 1.2, 0.35, b), 0.36, 0.33, 1.05, WOOD.but(dirt=False), 12)
        k.box(X1 - 1.3, X1 - 0.55, a + 0.1, a + 0.7, b, b + 0.82, WOOD.but(dirt=False))
        for i in range(4):
            k.lathe((X1 - 1.15 + 0.16 * i, a + 0.38 + 0.07 * (i % 2), b + 0.82), [(0.055, 0), (0.06, 0.16), (0.02, 0.24), (0.02, 0.32)], St("smooth", (0.10, 0.16, 0.07), dirt=False), 8)
        k.cyl((X0 + 2.0, 0, zt - 0.75), 0.24, 0.03, 0.16, St("smooth", (0.06, 0.14, 0.10), dirt=False), 12)
        k.pipe([(X0 + 2.0, 0, zt), (X0 + 2.0, 0, zt - 0.6)], 0.01, DARKM, 4)
        k.quiet -= 1
        k.box(x1 + 0.02, x1 + 0.08, -4.40, -1.55, b, b + 3.3, SHUT)      # the leaf stands open against the wall
    k.sign("rumfab", 5.0, 1.25, x1 + 0.12, 0, 4.2)
    k.lathe((-6.0, 7.3, -0.6), [(1.25, 0), (1.2, 1.2), (0.95, 1.4), (0.72, 13.0), (0.9, 13.2), (0.9, 13.8), (0.7, 13.8)], St("block", (0.34, 0.13, 0.08)), 14)
    for i in range(6):
        k.push(x1 + 1.2, -4.6 + i * 0.75 if i < 4 else -4.2 + (i - 4) * 0.75, 0.33 if i < 4 else 0.92, 0)
        k.cyl((-0.45, 0, 0), 0.27, 0.34, 0.45, WOOD, 14, axis="x", cap=False, bottom=True)
        k.cyl((0, 0, 0), 0.34, 0.27, 0.45, WOOD, 14, axis="x")
        k.pop()
    for i in range(2):
        k.tank(3.0 + i * 2.2, -7.0, 0, 0.95, 2.4, RUST.but(col=(0.5, 0.52, 0.52)))


def hotel(k):
    """three storeys, balconies towards the sea"""
    x0, x1, y0, y1 = -4.5, 4.0, -10.5, 10.5
    b, h, ze = 0.4, 3.15, 10.1
    P = PLAST.but(tint=0, col=(0.80, 0.63, 0.42))
    k.box(x0 - 0.05, x1 + 2.0, y0 - 0.05, y1 + 0.05, -0.7, b, CONC)
    fr, sd, bk = [], [], []
    for f in range(3):
        z = b + f * h
        for i in range(6):
            u = 1.75 + i * 3.5
            if f == 0 and i in (2, 3):
                continue
            fr.append(dict(u=u, z=z + 0.05, w=1.8, h=2.3, kind="shop"))
            bk.append(W(u, z + 1.1, 1.1, 1.2, 0))
        sd += [W(1.6, z + 1.1, s=0), W(4.2, z + 1.1, s=0), W(6.8, z + 1.1, s=0)]
    fr.append(dict(u=10.5, z=b, w=3.4, h=2.6, kind="open"))
    k.eave = ze
    k.body(x0, x1, y0, y1, b, ze, P, {"x+": fr, "y+": sd, "y-": sd, "x-": bk}, reveal=0.2)
    k.eave = None
    k.hip(x0, x1, y0, y1, ze, ze + 2.3, CORR.but(tint=0, col=(0.42, 0.13, 0.07)), over=0.7)
    for f in range(1, 3):
        z = b + f * h
        k.box(x1, x1 + 1.6, y0, y1, z - 0.18, z, CONC, bottom=True)
        k.rail((x1 + 1.52, y0 + 0.05), (x1 + 1.52, y1 - 0.05), z, TRIM, gap=0.2)
        for i in range(7):
            y = y0 + 0.08 + i * (y1 - y0 - 0.16) / 6
            k.box(x1, x1 + 1.5, y - 0.06, y + 0.06, z, z + 1.7, P)
    for i in range(7):
        y = y0 + 0.15 + i * (y1 - y0 - 0.3) / 6
        k.box(x1 + 1.35, x1 + 1.6, y - 0.12, y + 0.12, b, ze - h * 0.0 - 0.1, TRIM, top=False)
    k.lean(x1, x1 + 1.9, y0 - 0.1, y1 + 0.1, ze + 0.25, ze - 0.05, CORR.but(tint=0, col=(0.42, 0.13, 0.07)))
    k.sign("hotel", 6.0, 1.5, x1 + 1.7, 0, b + h - 1.0)
    k.steps(x1 + 2.0, 0, 4.0, b, CONC)
    for f in range(3):
        for i in range(5):
            k.push(x0, y0 + 3.5 + i * 3.5, 0, 180)
            k.ac(0, 0, b + f * h + 0.4)
            k.pop()
    for y in (-7.0, -3.5, 3.5, 7.0):
        pot(k, x1 + 1.2, y, b, 0.28, (0.6, 0.57, 0.5))


def school(k):
    """one long classroom wing with a gallery, yellow and green"""
    x0, x1, y0, y1 = -4.0, 2.6, -10.0, 10.0
    b, ze, zr = 0.35, 3.6, 5.7
    P = PLAST.but(tint=0, col=(0.78, 0.62, 0.25))
    G = SHUT.but(tint=0, col=(0.06, 0.25, 0.14))
    k.box(x0 - 0.05, x1 + 2.2, y0 - 0.05, y1 + 0.05, -0.7, b, CONC)
    fr = []
    for i in range(4):
        fr += [W(1.2 + i * 5, 1.3, 1.2, 1.3), D(2.9 + i * 5, b, 1.0, 2.2, leaf=G), W(4.2 + i * 5, 1.3, 0.8, 1.3, 0)]
    k.eave = ze
    k.body(x0, x1, y0, y1, b, ze, P, {"x+": fr, "x-": [W(1.8 + i * 2.7, 1.3, 1.2, 1.3) for i in range(7)], "y+": [W(2, 1.3), W(4.6, 1.3)], "y-": [W(2, 1.3), W(4.6, 1.3)]}, shut=G)
    k.eave = None
    k.gable(x0, x1, y0, y1, ze, zr, CORR.but(tint=0, col=(0.10, 0.26, 0.17)), P, axis="y", over=0.45, end=0.4)
    porch(k, x1, x1 + 2.1, y0, y1, b, ze - 0.05, 3.0, [y0 + 0.15 + (y1 - y0 - 0.3) * i / 8 for i in range(9)], gap=None, rail=None, st=CORR.but(tint=0, col=(0.10, 0.26, 0.17)), floor=CONC, brackets=False)
    k.sign("schule", 3.0, 0.75, x1 + 2.42, 0, 2.7)
    k.pipe([(8.2, -6, 0), (8.2, -6, 7.5)], 0.05, WHITE, 8)
    if k.lod < 2:
        fl = St("cloth", (0.03, 0.18, 0.42), dirt=False)
        for i in range(5):
            q = [(8.2 + 0.06 * math.sin(i), -6 + i * 0.32, 6.3), (8.2 + 0.06 * math.sin(i + 1), -6 + (i + 1) * 0.32, 6.3 - 0.02 * i), (8.2 + 0.06 * math.sin(i + 1), -6 + (i + 1) * 0.32, 7.3 - 0.02 * i), (8.2 + 0.06 * math.sin(i), -6 + i * 0.32, 7.3)]
            k.poly(q, fl)
            k.poly(q[::-1], fl)


def warehouse(k):
    x0, x1, y0, y1 = -10.0, 9.0, -7.0, 7.0
    b, ze, zr = 0.2, 5.0, 7.4
    S = St("corr", (0.36, 0.42, 0.44), WALL, swap=False)
    k.box(x0 - 0.1, x1 + 0.1, y0 - 0.1, y1 + 0.1, -0.8, 1.0, BLOCK, top=False)
    k.eave = ze
    k.body(x0, x1, y0, y1, 1.0, ze, S, {"x+": [dict(u=4.0, z=1.0, w=3.6, h=3.0, kind="garage", leaf=BOARDW.but(tint=ACC)), dict(u=10.0, z=1.0, w=3.6, h=3.0, kind="open", leaf=BOARDW.but(tint=ACC))],
                                        "y+": [W(3 + i * 4.4, 3.2, 1.6, 0.8, 0) for i in range(4)], "y-": [W(3 + i * 4.4, 3.2, 1.6, 0.8, 0) for i in range(4)], "x-": [D(3, 1.0)]}, reveal=0.1)
    k.eave = None
    k.gable(x0, x1, y0, y1, ze, zr, CORR.but(col=(0.4, 0.36, 0.33)), S, over=0.4, end=0.25)
    k.box(x1, x1 + 2.2, y0 + 1.0, y1 - 1.0, -0.7, 1.0, CONC)
    k.steps(x1 + 2.2, -4.0, 1.4, 1.0, CONC)
    for i in range(5):
        k.crate(x1 + 0.7 + 0.8 * (i % 2), 4.6 - 1.1 * (i // 2), 1.0, 1.0, 0.75, 0.7, yaw=i * 9)
    k.crate(x1 + 0.8, 4.4, 1.71, 0.9, 0.7, 0.6, yaw=14)
    for i in range(3):
        k.cyl((x1 + 1.0 + i * 0.1, -5.2 + i * 0.63, 1.0), 0.29, 0.29, 0.88, RUST.but(col=((0.05, 0.16, 0.3), (0.3, 0.05, 0.04), (0.06, 0.2, 0.1))[i]), 14)


def gas_station(k):
    G = St("smooth", (0.03, 0.22, 0.15))
    k.box(-6.0, 6.3, -6.0, 6.0, -0.6, 0.08, CONC)
    k.eave = 3.3
    k.body(-5.6, -1.8, -4.5, 4.5, 0.08, 3.3, PLAST, {"x+": [dict(u=2.4, z=0.8, w=2.6, h=1.6, kind="shop"), D(4.9, 0.08, 1.0), W(7.3, 1.2, 1.2, 1.2, 0)], "y+": [W(1.9, 1.6, 0.7, 0.7, 0)], "y-": [W(1.9, 1.6, 0.7, 0.7, 0)], "x-": [D(3, 0.08)]})
    k.eave = None
    k.box(-5.8, -1.5, -4.7, 4.7, 3.3, 3.5, CONC, bottom=True)
    k.box(0.0, 5.6, -4.2, 4.2, 4.2, 4.65, WHITE, bottom=True)
    if k.lod < 2:
        k.box(5.6, 5.63, -4.2, 4.2, 4.28, 4.5, G)
        k.box(0, 5.6, 4.2, 4.23, 4.28, 4.5, G)
        k.box(0, 5.6, -4.23, -4.2, 4.28, 4.5, G)
    k.sign("tanke", 4.4, 1.1, 5.7, 0, 4.65)
    k.box(1.6, 4.0, -2.8, 2.8, 0.08, 0.24, CONC)
    for y in (-2.2, 2.2):
        k.box(2.66, 2.94, y - 0.14, y + 0.14, 0.2, 4.2, WHITE, top=False)
    for y in (-1.0, 1.0):
        k.box(2.5, 3.1, y - 0.42, y + 0.42, 0.24, 1.75, St("smooth", (0.72, 0.72, 0.68)))
        k.box(2.48, 3.12, y - 0.44, y + 0.44, 1.75, 2.0, St("smooth", (0.45, 0.04, 0.03)))
        if k.lod < 2:
            k.box(3.1, 3.115, y - 0.28, y + 0.28, 1.3, 1.62, St("smooth", (0.03, 0.035, 0.04), dirt=False))
            k.cable((3.0, y + 0.43, 1.6), (3.1, y + 0.43, 0.8), 0.25, 0.018)
            k.box(2.9, 3.06, y + 0.42, y + 0.5, 0.8, 1.1, DARKM)
    for i in range(4):
        k.cyl((-1.2, -3.6 + 0.62 * i, 0.08), 0.29, 0.29, 0.88, RUST.but(col=((0.05, 0.16, 0.3), (0.35, 0.05, 0.03))[i % 2]), 14)


def beach_bar(k):
    """thatched bar on the sand"""
    k.box(-3.2, 2.2, -3.2, 3.2, -0.6, 0.12, WOOD, bottom=False)
    for x in (-3.0, 2.0):
        for y in (-3.0, 0, 3.0):
            k.cyl((x, y, -0.4), 0.09, 0.075, 3.0, WOOD, 8, cap=False)
    k.hip(-3.1, 2.1, -3.1, 3.1, 2.6, 4.9, THATCH, over=0.8, th=0.22, fascia=THATCH, rafters=False, gutter=False)
    if k.lod < 2:
        for i in range(9):
            a = 2 * math.pi * i / 9
            k.beam((-0.5 + 2.6 * math.cos(a), 2.8 * math.sin(a), 2.5), (-0.5 + 0.2 * math.cos(a), 0.2 * math.sin(a), 4.5), 0.06, 0.08, WOOD)
    k.box(0.9, 1.5, -2.6, 2.6, 0.12, 1.1, BOARDW)
    k.box(0.75, 1.75, -2.75, 2.75, 1.1, 1.17, WOOD, bottom=True)
    k.box(-2.8, -2.4, -2.6, 2.6, 0.12, 2.3, WOOD)
    if k.lod < 2:
        for r in range(3):
            for i in range(16):
                k.lathe((-2.25, -2.3 + i * 0.3, 0.9 + r * 0.45), [(0.04, 0), (0.04, 0.17), (0.015, 0.24), (0.015, 0.31)],
                        St("smooth", ((0.25, 0.08, 0.02), (0.05, 0.16, 0.05), (0.4, 0.35, 0.2), (0.35, 0.2, 0.05))[(i * 3 + r) % 4], dirt=False), 6)
            k.box(-2.4, -2.15, -2.6, 2.6, 0.86 + r * 0.45, 0.9 + r * 0.45, WOOD)
        for i in range(6):
            y = -2.2 + i * 0.88
            k.cyl((2.2, y, 0.68), 0.17, 0.17, 0.05, WOOD, 10, bottom=True)
            for a in (0.5, 2.6, 4.7):
                k.beam((2.2 + 0.1 * math.cos(a), y + 0.1 * math.sin(a), 0.7), (2.2 + 0.24 * math.cos(a), y + 0.24 * math.sin(a), 0), 0.035, 0.035, WOOD)
    k.sign("rum", 2.8, 0.7, 2.95, 0, 2.05, both=True)
    for i, (x, y) in enumerate(((5.2, -3.0), (5.6, 1.2), (4.6, 4.6))):
        k.cyl((x, y, 0.66), 0.42, 0.42, 0.04, WHITE, 14, bottom=True)
        k.cyl((x, y, -0.2), 0.03, 0.03, 2.5, WOOD, 6)
        c = ((0.5, 0.08, 0.06), (0.05, 0.3, 0.4), (0.65, 0.45, 0.08))[i]
        n = 8
        for j in range(n):                             # parasol with alternating panels
            a, d = 2 * math.pi * j / n, 2 * math.pi * (j + 1) / n
            s = St("cloth", c if j % 2 else (0.78, 0.76, 0.68), dirt=False)
            q = [(x + 1.25 * math.cos(a), y + 1.25 * math.sin(a), 2.0), (x + 1.25 * math.cos(d), y + 1.25 * math.sin(d), 2.0), (x, y, 2.45)]
            k.poly(q, s)
            k.poly(q[::-1], s, ao=0.55)
        for a in (0.4, 2.5, 4.4):
            chair(k, x + 0.85 * math.cos(a), y + 0.85 * math.sin(a), 0, math.degrees(a) + 180, St("smooth", ((0.7, 0.7, 0.66), (0.08, 0.3, 0.4), (0.6, 0.1, 0.07))[i], dirt=False))
