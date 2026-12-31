"""Patrol boat MÖWE and submarine SEEGURKE; z = 0 is the water line."""
from common import *

GREY = L((.150, .180, .175), .42)
GREY_D = L((.075, .092, .092), .8, chip=.5)
DECK = L((.085, .098, .088), .92, chip=.5)
FOUL = L((.130, .036, .024), .8, chip=0)
BOOT = L((.016, .017, .017), .7, chip=0)
SLIME = L((.040, .048, .026), .7, chip=0)
TEAK = L((.25, .19, .125), .85, chip=0)
ORANGE = L((.62, .13, .02), .6, chip=.5)


def curve(t, x):
    """table of (x, a, b, ...) at x, smooth"""
    if t[0][0] > t[-1][0]:
        t = t[::-1]
    for i in range(len(t) - 1):
        if t[i][0] <= x <= t[i + 1][0]:
            p = [t[max(i - 1, 0)], t[i], t[i + 1], t[min(i + 2, len(t) - 1)]]
            u = (x - p[1][0]) / (p[2][0] - p[1][0])
            d = p[2][0] - p[1][0]
            out = []
            for k in range(1, len(t[0])):
                m1, m2 = (p[2][k] - p[0][k]) / max(p[2][0] - p[0][0], 1e-6) * d, (p[3][k] - p[1][k]) / max(p[3][0] - p[1][0], 1e-6) * d
                out.append((2 * u**3 - 3 * u**2 + 1) * p[1][k] + (u**3 - 2 * u**2 + u) * m1 + (-2 * u**3 + 3 * u**2) * p[2][k] + (u**3 - u**2) * m2)
            return out
    return list(t[0][1:]) if x < t[0][0] else list(t[-1][1:])


# x, keel z, chine half width, chine z, sheer half width, sheer z
HULL = [(-9.5, -.55, 1.85, -.18, 2.08, 1.12), (-6, -.78, 2.0, -.16, 2.25, 1.12), (-2, -.90, 2.02, -.10, 2.33, 1.18), (2, -.92, 1.85, .04, 2.32, 1.34), (5, -.82, 1.35, .30, 2.02, 1.62), (7.4, -.55, .72, .66, 1.36, 1.94), (8.8, -.05, .26, 1.02, .66, 2.16), (9.5, .85, .02, 1.45, .06, 2.30)]


def banded(p, bm, zs, look):
    """a skin cut at the heights zs, so that its colours end in clean lines"""
    for z in zs:
        K.bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1), dist=1e-4)
    p.add(bm, look)


def skin(rings, closed=False, cap0=True, cap1=False):
    bm = K.bmesh.new()
    v = [[bm.verts.new(q) for q in r] for r in rings]
    n = len(rings[0])
    for A, B in zip(v, v[1:]):
        for i in range(n if closed else n - 1):
            bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    if cap0:
        bm.faces.new(v[0])
    if cap1:
        bm.faces.new(v[-1])
    return bm


DARKW = L((.006, .010, .011), .06, chip=0)                       # small port hole that one cannot look through
CABIN = L((.27, .29, .24), .6, chip=.3)


def window(p, c, look=GLASS, rim=.022, rl=RUBBER, off=.012):
    """dark pane on a wall between four corners, with a rubber rim"""
    c = [Vector(q) for q in c]
    n = (c[1] - c[0]).cross(c[3] - c[0]).normalized() * off
    p.panel([q + n for q in c], look, .010, bevel=0)
    p.tube([q + n * 1.2 for q in c], rim, rl, 5, closed=True)


def side_at(x, t, s, off=0.0):
    """point on the side of the boat, t from the chine to the deck"""
    zk, yc, zc, ys, zs = curve(HULL, x)
    f = t ** (1.0 + .5 * K.sstep(2, 9, x))
    return x, s * (yc + .05 + (ys - yc - .05) * f + off), zc + .05 + (zs - zc - .05) * t


def bridge(p, cuts, fx, wy):
    """hollow bridge with a wheel, console, chairs, chart table, lamp"""
    rx = lambda z: -1.9 + .25 * (z - 2.28) / 1.44      # noqa: E731
    ring = lambda z, d, r: [(x, y, z) for x, y in rrect((rx(z) + fx(z)) / 2, 0, fx(z) - rx(z) - 2 * d, 2 * (wy(z) - d), r, 4)]      # noqa: E731
    for y in (.12, .74):                                                                          # two windows aft
        q = [(rx(2.9), y + .50, 2.90), (rx(2.9), y, 2.90), (rx(3.45), y, 3.45), (rx(3.45), y + .50, 3.45)]
        cuts.append(through(q, .16))
        pane(p, q, .018, -.012)
    bm = hollow(stack([ring(2.28, 0, .18), ring(3.72, 0, .18)]), [stack([ring(2.32, .055, .14), ring(3.67, .055, .14)])] + cuts)
    p.add(bm, lambda c, n: CABIN if n.dot(c - Vector((.35, 0, 3.0))) < 0 else GREY, recalc=False)
    for s in (1, -1):                                                                             # welds round the bridge
        for x in (-.14, 1.02):
            p.line([(x, s * wy(2.36), 2.36), (x, s * wy(3.68), 3.68)], .02, "weld")
    p.box(-1.75, 2.28, -1.28, 1.28, 2.325, 2.345, DECK, 0)
    p.hull([(1.72, -1.22, 2.34), (2.34, -1.22, 2.34), (2.34, 1.22, 2.34), (1.72, 1.22, 2.34), (1.66, -1.22, 2.66), (2.38, -1.22, 2.80), (2.38, 1.22, 2.80), (1.66, 1.22, 2.66)], L((.13, .14, .12), .6, chip=.4), .02)
    for y in (.62, -.62):
        n_ = Vector((-.19, 0, 1)).normalized()
        p.decal(Vector((2.0, y, 2.732)), (0, -1, 0), Vector((1, 0, .19)).normalized(), .80, .42, "dash" if y > 0 else "panel", off=.006)
    p.box(1.90, 2.16, -.24, .24, 2.72, 3.02, BLACK, .02)                                           # screen of the radar
    p.decal((1.898, 0, 2.87), (0, -1, 0), (0, 0, 1), .40, .22, "dash", off=.004)
    was = p.m
    p.m = was @ T((1.60, .62, 2.86)) @ RY(-24)                                                     # wheel
    p.tube([(0, .24 * math.cos(a), .24 * math.sin(a)) for a in (math.pi / 10 * i for i in range(20))], .018, TEAK, 6, closed=True)
    for i in range(3):
        a = 2 * math.pi * i / 3 + .5
        p.tube([(0, 0, 0), (0, .24 * math.cos(a), .24 * math.sin(a))], .010, BRASS, 5)
    p.lathe([(.045, -.02), (.045, .02), (0, .03)], BRASS, rot=ALONG_X, sides=12)
    p.m = was
    p.tube([(1.60, .62, 2.86), (1.80, .62, 2.74)], .022, BLACK, 7)
    for i, y in enumerate((-.10, -.22)):                                                          # levers of the engines
        p.tube([(1.78, y, 2.68), (1.70 - .06 * i, y, 2.86)], .010, STEEL, 5)
        p.ball((1.70 - .06 * i, y, 2.87), .024, RED, seg=8)
    for y in (.62, -.62):
        p.lathe([(.16, 0), (.16, .02), (.04, .05), (.035, .42)], IRON, (.98, y, 2.345), ALONG_Z, 12)
        seat(p, 1.24, y, 2.86, .48, L((.30, .11, .03), .6, chip=0), IRON, .56)
    p.box(-1.60, -.75, .10, 1.24, 2.95, 2.99, TEAK, .008)                                          # chart table with a chart, mug, lamp
    p.box(-1.60, -.78, .14, 1.22, 2.345, 2.95, CABIN, .01)
    p.box(-1.50, -.86, .30, 1.10, 2.99, 2.996, CREAM, 0)
    p.lathe([(.035, 0), (.040, .09), (.036, .09), (.032, .01), (0, .01)], RED, (-.90, .22, 2.995), ALONG_Z, 10)
    p.box(-1.62, -1.32, -1.22, -.30, 2.345, 3.30, L((.17, .19, .15), .6, chip=.4), .02)              # locker
    p.lamp((.4, 0, 3.665), (0, 0, -1), .10, "white", BLACK, .01, .04, 12)
    p.tube([(1.5, -1.20, 3.60), (1.5, 1.20, 3.60)], .012, STEEL, 5)
    p.lathe([(.07, 0), (.045, .10), (.02, .13), (0, .14)], BRASS, (1.5, -.30, 3.46), ALONG_Z, 10)      # bell


def boat(p):
    xs = [-9.5 + 19.0 * i / 38 for i in range(39)]
    rings = []
    for x in xs:
        zk, yc, zc, ys, zs = curve(HULL, x)
        half = [(0, zk), (yc * .5, zk + (zc - zk) * .42), (yc, zc), (yc + .05, zc + .05)]
        for t in (.25, .5, .75, 1):
            flare = t ** (1.0 + .5 * K.sstep(2, 9, x))
            half.append((yc + .05 + (ys - yc - .05) * flare, zc + .05 + (zs - zc - .05) * t))
        rings.append([(x, y, z) for y, z in half[::-1]] + [(x, -y, z) for y, z in half[1:]])
    banded(p, skin(rings), (0, .07, .20), lambda c, n: FOUL if c.z < 0 else SLIME if c.z < .07 else BOOT if c.z < .20 else GREY)
    # rubbing strake, ochre stripe behind the bow, deck, bulwark at the bow
    for s in (1, -1):
        q = [(x, s * (curve(HULL, x)[3] + .02), curve(HULL, x)[4] - .10) for x in xs[:-1]]
        p.tube(q, .05, RUBBER, 7)
        for a, look in ((5.55, L((.42, .25, .055), .65)), (6.02, L((.02, .02, .02), .65))):
            rows = []
            for t in (.02, .35, .68, .98):
                row = []
                for d in (0, .20, .40) if a < 6 else (0, .10, .20):
                    x = a + d + (t - .5) * .55
                    zk, yc, zc, ys, zs = curve(HULL, x)
                    fl = t ** (1.0 + .5 * K.sstep(2, 9, x))
                    z0 = max(zc + .05 + (zs - zc - .05) * t, .22)
                    row.append((x, s * (yc + .05 + (ys - yc - .05) * fl + .012), z0))
                rows.append(row)
            bm = K.bmesh.new()
            v = [[bm.verts.new(c) for c in r] for r in rows]
            for A, B in zip(v, v[1:]):
                for i in range(len(A) - 1):
                    f = (A[i], A[i + 1], B[i + 1], B[i])
                    bm.faces.new(f if s < 0 else f[::-1])
            p.add(bm, look, recalc=False)
    deck = []
    for x in xs[:-1]:
        ys, zs = curve(HULL, x)[3:5]
        deck.append([(x, ys * k, zs + .015 + .05 * (1 - k * k)) for k in (-1, -.92, -.5, 0, .5, .92, 1)])
    p.sheet(deck, DECK, .03)
    for s in (1, -1):
        q = [(x, s * (curve(HULL, x)[3] - .03), curve(HULL, x)[4] + .05) for x in xs[:-1]]
        p.tube(q, .035, GREY, 6)
        fw = [x for x in xs if x >= 5.0]
        rows = [[(x, s * (curve(HULL, x)[3] - .005), curve(HULL, x)[4] + h * K.sstep(4.8, 6.5, x)) for x in fw] for h in (0, .18, .36)]
        p.sheet(rows, GREY, .025)
        p.tube([(x, s * (curve(HULL, x)[3] - .005), curve(HULL, x)[4] + .37 * K.sstep(4.8, 6.5, x)) for x in fw], .028, GREY, 6)
        rl = [(x, s * (curve(HULL, x)[3] - .12), curve(HULL, x)[4] + .05) for x in (-9.3, -7.5, -5.6, -3.7, -1.8, .1, 2.0, 3.9, 5.2)]
        p.rail(rl, .92, L((.50, .52, .50), .5, .3, chip=0), 1.9, .025, 3)
        for x in (-8.6, -2.9, 1.2, 4.5, 7.6):                                                   # bollards, tyres hung out
            ys, zs = curve(HULL, x)[3:5]
            for d in (-.11, .11):
                p.lathe([(.05, 0), (.045, .02), (.045, .15), (.07, .17), (.07, .20), (0, .21)], IRON, (x + d, s * (ys - .26), zs + .04), ALONG_Z, 10)
        for x in (-7.2, -4.2, -.8, 2.8):
            ys, zs = curve(HULL, x)[3:5]
            p.tube([(x + .30 * math.cos(a), s * (ys + .13), zs - .52 + .30 * math.sin(a)) for a in (i * math.pi / 13 for i in range(26))], .11, RUBBER, 12, closed=True)
            for d in (-.12, .12):
                p.tube([(x + d, s * (ys - .05), zs + .06), (x + d, s * (ys + .10), zs - .02), (x + d, s * (ys + .13), zs - .25)], .012, ROPE, 5, cap=False)
        p.wrap(lambda u, v: side_at((8.35 - 1.75 * u) if s > 0 else (6.60 + 1.75 * u), .30 + .58 * v, s, .010), "p07", 10, 5)
        p.lamp((-9.52, s * 1.55, .80), (-1, 0, 0), .07, "tail", BLACK, sides=12)
        for y in (.75,):                                                                          # exhausts, scoot black
            p.lathe([(.13, 0), (.15, .02), (.15, .14), (.12, .14), (.11, .02), (0, .02)], RUST, (-9.50, s * y, .32), RZ(90), 14)
        # propeller shafts, rudders
        p.tube([(-4.6, s * .85, -.72), (-8.5, s * .85, -1.02)], .05, STEEL, 8)
        for i in range(4):
            p.m, was = p.m @ T((-8.55, s * .85, -1.02)) @ RX(90 * i), p.m
            p.hull([(-.05, -.02, .05), (.05, .02, .05), (.05, .03, .05), (-.05, -.01, .05), (-.09, -.16, .38), (.09, .10, .38), (.09, .11, .38), (-.09, -.15, .38)], BRASS, .004)
            p.m = was
        p.box(-9.25, -8.85, s * .85 - .025, s * .85 + .025, -1.45, -.45, FOUL, .01)
    p.decal((-9.52, 0, .70), (0, -1, 0), (0, 0, 1), 1.9, .317, "gull", off=.02)
    # deck house: lower part with round corners, bridge with windows all round leaning out, roof
    def house(x0, x1, w0, w1, z0, z1, look, lean0=0.0, lean1=0.0, r=.18, n=4):
        a, b = rrect((x0 + x1) / 2, 0, x1 - x0, 2 * w0, r, n), rrect((x0 + lean0 + x1 + lean1) / 2, 0, x1 + lean1 - x0 - lean0, 2 * w1, r, n)
        p.loft([[(x, y, z0) for x, y in a], [(x, y, z1) for x, y in b]], look, caps=(False, True))
    house(-4.7, 3.6, 1.55, 1.48, 1.10, 2.30, GREY, .10, -.35)
    p.loft([[(x, y, z) for x, y in rrect(.38 + (.0), 0, 4.95 - q, 3.20 - q, .22, 4)] for z, q in ((3.70, .10), (3.74, 0), (3.80, 0), (3.84, .12))], GREY_D)
    fx = lambda z: 2.4 + .28 * (z - 2.28) / 1.44      # noqa: E731
    wy = lambda z: 1.36 + .08 * (z - 2.28) / 1.44      # noqa: E731
    cuts = []
    for i in range(3):
        y0 = -1.12 + i * .78
        q = [(fx(2.78), y0, 2.78), (fx(2.78), y0 + .68, 2.78), (fx(3.50), y0 + .68, 3.50), (fx(3.50), y0, 3.50)]
        cuts.append(through(q, .14))
        pane(p, q, .020, -.012)
        p.tube(loop([Vector(v) + Vector((.012, 0, 0)) for v in q], .05, 3), .018, GREY, 6, closed=True)
        p.tube([(fx(2.78) + .03, y0 + .20, 2.80), (fx(3.3) + .035, y0 + .46, 3.30)], .010, RUBBER, 4)
    for s in (1, -1):
        for i in range(3):
            x0 = -.95 + i * 1.02
            if i == 0:                                                                            # door of the bridge
                y = wy(2.9) * s
                for a_, b_, z0_, z1_ in ((-.10, .60, 2.32, 2.98), (-.10, .60, 3.47, 3.58), (-.10, .03, 2.96, 3.49), (.47, .60, 2.96, 3.49)):
                    p.box(x0 + a_, x0 + b_, y - .03, y + .03, z0_, z1_, GREY, .008)
                q = [(x0 + .05, s * (wy(3) + .03), 3.0), (x0 + .45, s * (wy(3) + .03), 3.0), (x0 + .45, s * (wy(3.45) + .03), 3.45), (x0 + .05, s * (wy(3.45) + .03), 3.45)]
                p.handle((x0 + .50, s * (wy(2.9) + .03), 2.80), (x0 + .50, s * (wy(2.9) + .03), 2.95), (0, s * .04, 0), BLACK, .010)
            else:
                q = [(x0, s * wy(2.78), 2.78), (x0 + .86, s * wy(2.78), 2.78), (x0 + .86, s * wy(3.5), 3.50), (x0, s * wy(3.5), 3.50)]
            q = q if s < 0 else [q[1], q[0], q[3], q[2]]
            cuts.append(through(q, .16))
            pane(p, q, .020, .0 if i == 0 else -.012)
        for x in (-3.9, -3.1, -2.3, 1.6, 2.4):                                                  # port holes of the cabins
            p.lathe([(.17, 0), (.17, .03), (.135, .04), (.13, .02), (0, .02)], BRASS, (x, s * (1.525 - .03 * (x > 3)), 1.78), RZ(0 if s > 0 else 180), 18)
            p.lathe([(.13, 0), (0, .004)], DARKW, (x, s * 1.55, 1.78), RZ(0 if s > 0 else 180), 16)
        p.decal((-.30, s * 1.525, 1.78), (-s, 0, 0), (0, 0, 1), .80, .80, "emblem", off=.03)
        p.tube([(-4.4, s * 1.55, 2.08), (3.2, s * 1.55, 2.08)], .014, STEEL, 6)
        p.m, was = p.m @ T((-1.35, s * 1.50, 2.72)) @ RX(8 * -s), p.m                         # life ring
        p.tube([(.27 * math.cos(a), .04 * s, .27 * math.sin(a)) for a in (i * math.pi / 9 for i in range(18))], .065, ORANGE, 8, closed=True)
        for i in range(4):
            a = math.pi / 4 + i * math.pi / 2
            p.lathe([(.072, -.04), (.072, .04)], CREAM, (.27 * math.cos(a), .04 * s, .27 * math.sin(a)), RZ(0) @ RX(0) @ RY(-math.degrees(a)) @ RX(90), 8)
        p.m = was
        p.lathe([(.24, -.50), (.27, -.47), (.27, -.03), (.285, -.02), (.285, .02), (.27, .03), (.27, .47), (.24, .50)], CREAM, (-3.4, s * 1.02, 2.66), ALONG_X, 18)      # life rafts
        for x in (-3.75, -3.05):
            p.box(x - .03, x + .03, s * 1.02 - .27, s * 1.02 + .27, 2.28, 2.45, GREY_D, .004)
        p.lamp((.9, s * 1.60, 3.55), (0, s, 0), .05, "tail" if s > 0 else "white", BLACK, .01, .05, 10)
    bridge(p, cuts, fx, wy)
    # what a yard would add: flanges with weld beads, frames round the windows, bolted plates, lids over the port holes, gutters, dogs, pipes
    wl = lambda z: 1.55 - .07 * (z - 1.10) / 1.20      # noqa: E731
    for (x0, x1, w, z, r_) in ((-4.66, 3.48, 1.545, 1.30, .18), (-1.88, 2.42, 1.375, 2.335, .18)):
        p.tube([(x, y, z) for x, y in rrect((x0 + x1) / 2, 0, x1 - x0, 2 * w, r_, 4)], .016, GREY, 6, closed=True)
    p.tube([(x, y, 3.70) for x, y in rrect(.40, 0, 4.72, 3.02, .2, 4)], .022, GREY, 6, closed=True)                    # gutter
    for s in (1, -1):
        for x in (-3.50, -1.62, .62, 2.02):                                                      # plates of the lower house, welded
            p.tube([(x, s * (wl(1.32) + .001), 1.32), (x, s * (wl(2.27) + .001), 2.27)], .007, GREY, 5, cap=False)
            p.line([(x, s * wl(1.32), 1.32), (x, s * wl(2.27), 2.27)], .02, "weld")
        for x in (.30, 1.33):                                                                   # frames of the bridge's windows
            q = [Vector((a, s * (wy(z) + .010), z)) for a, z in ((x - .30, 2.72), (x + .64, 2.72), (x + .64, 3.56), (x - .30, 3.56))]
            q = [v + Vector((.03, 0, 0)) for v in q]
            p.tube(loop(q, .06, 3), .020, GREY, 6, closed=True)
            p.bolts([q[i].lerp(q[(i + 1) % 4], t) + Vector((0, s * .016, 0)) for i in range(4) for t in ((.08, .36, .64, .92) if i % 2 == 0 else (.2, .5, .8))], (0, s, 0), IRON, .009, .007)
            p.run(q[0], q[0] - Vector((0, 0, .26)), .03)
            p.run(q[1], q[1] - Vector((0, 0, .34)), .04)
        # door: frame, hinges, clips, sill, step
        d0, d1 = -1.07, -.33
        q = [(d0, s * (wy(2.32) + .012), 2.32), (d1, s * (wy(2.32) + .012), 2.32), (d1, s * (wy(3.6) + .012), 3.60), (d0, s * (wy(3.6) + .012), 3.60)]
        p.tube(loop(q, .10, 3), .020, GREY, 6, closed=True)
        for z in (2.55, 3.35):
            p.tube([(d0, s * (wy(z) + .035), z - .07), (d0, s * (wy(z) + .035), z + .07)], .016, IRON, 8)
            p.box(d0, d0 + .13, s * (wy(z) + .035) - .006, s * (wy(z) + .035) + .006, z - .035, z + .035, GREY, .003)
            p.run((d0 + .02, s * (wy(z) + .03), z - .07), (d0 + .02, s * (wy(z - .3) + .03), z - .34), .03)
        for z in (2.46, 3.05, 3.48):
            p.tube([(d1 + .03, s * (wy(z) + .05), z), (d1 - .10, s * (wy(z) + .055), z + .02)], .010, STEEL, 6)
            p.lathe([(.020, -.03), (.020, .012)], IRON, (d1 + .03, s * (wy(z) + .04), z), RZ(0 if s > 0 else 180), 8)
        p.box(-1.02, -.38, min(s * 1.40, s * 1.52), max(s * 1.40, s * 1.52), 2.285, 2.31, IRON, .004)
        # port holes: ring with nuts, lid above, a streak under each
        for x in (-3.9, -3.1, -2.3, 1.6, 2.4):
            y = s * (1.555 - .03 * (x > 3))
            p.bolts([(x + .152 * math.cos(q_), y, 1.78 + .152 * math.sin(q_)) for q_ in (math.pi / 3 * i + .5 for i in range(6))], (0, s, 0), BRASS, .010, .010)
            p.tube([(x + .21 * math.cos(math.radians(q_)), s * (wl(1.98) + .018), 1.78 + .21 * math.sin(math.radians(q_))) for q_ in range(25, 156, 13)], .012, GREY, 6)
            p.run((x - .06, y, 1.62), (x - .06, y, 1.36), .05)
            p.run((x + .09, y, 1.66), (x + .09, y, 1.46), .025)
        for x in (-4.3, -2.7, -1.0, .2, 1.2, 3.0):                                                  # feet of the grab rail
            p.tube([(x, s * wl(2.08), 2.08), (x, s * 1.55, 2.08)], .010, STEEL, 5)
        # bolted plate, box for the hose, cable up to the lamp, down pipe, vents
        p.box(-1.42, -.86, min(s * wl(1.78), s * (wl(1.78) + .016)), max(s * wl(1.78), s * (wl(1.78) + .016)), 1.48, 2.02, GREY, .004)
        p.bolts([(-1.14 + a * .25, s * (wl(1.78) + .016), 1.75 + b * .24) for a, b in ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))], (0, s, 0), IRON, .011, .008)
        p.box(.62, 1.10, min(s * 1.50, s * 1.66), max(s * 1.50, s * 1.66), 1.36, 1.86, RED, .015)
        p.decal((.86, s * 1.66, 1.61), (-s, 0, 0), (0, 0, 1), .30, .30, "fire", off=.004)
        p.lathe([(.012, -.05), (.012, .05)], IRON, (.62, s * 1.665, 1.72), ALONG_Z, 6)
        p.tube(bend([(-1.72, s * (wy(2.4) - .02), 2.34), (-1.74, s * (wy(3.6) + .02), 3.64), (-1.74, s * 1.50, 3.74)], .06, 3), .022, GREY, 8)
        p.tube(bend([(2.10, s * (wy(2.4) + .012), 2.36), (2.32, s * (wy(3.5) + .012), 3.60), (2.0, s * (wy(3.66) + .012), 3.66), (.9, s * (wy(3.66) + .012), 3.66), (.9, s * 1.57, 3.60)], .05, 3), .009, BLACK, 5)
        for x in (-4.42, 3.05):
            p.box(x - .15, x + .15, min(s * 1.46, s * (wl(1.75) + .012)), max(s * 1.46, s * (wl(1.75) + .012)), 1.60, 1.90, GREY, .005)
            for i in range(5):
                p.box(x - .12, x + .12, s * (wl(1.75) + .013) - .004, s * (wl(1.75) + .013) + .004, 1.635 + i * .052, 1.660 + i * .052, GAP, 0)
                p.box(x - .125, x + .125, min(s * (wl(1.75) + .010), s * (wl(1.75) + .034)), max(s * (wl(1.75) + .010), s * (wl(1.75) + .034)), 1.660 + i * .052, 1.668 + i * .052, GREY, 0)
        # side of the hull: plates, ports for the water on deck with their long streaks, eye for the anchor
        for x in (-8.2, -6.1, -4.0, -1.9, .2, 2.3, 4.4, 6.4):
            q = [side_at(x, t, s, .002) for t in (.10, .3, .5, .7, .9)]
            p.line(q, .022, "weld")
        for a, b, t in ((-9.4, 8.6, .46),):                                                        # long seam of the plating, stringer bolts under the strake
            p.line([side_at(a + (b - a) * i / 60, t, s) for i in range(61)], .020, "weld")
        for x0 in (8.80, -8.95):                                                                     # draught marks at stem and stern
            def on(u, z, x0=x0):
                x = x0 - s * u
                zk, yc, zc, ys, zs = curve(HULL, x)
                t = max(.01, min(1, (z - zc - .05) / (zs - zc - .05)))
                return Vector(side_at(x, t, s))
            marks(p, on, .26 if x0 < 0 else 1.20, 1.0 if x0 < 0 else 1.90, .19, .10, first=12 if x0 < 0 else 16)
        for x in (-6.9, -4.9, -3.2, -.5, 2.0, 5.3):                                                  # rust that weeps from the strake
            p.run(Vector(side_at(x, .90, s)), Vector(side_at(x + .02, .90 - .16 - .05 * (round(x * 10) % 5), s)), .05)
        for x in (-8.0, -5.4, -2.1, 1.0, 3.7):
            e = Vector(side_at(x, .86, s, .004))
            p.box(e.x - .13, e.x + .13, e.y - .008, e.y + .008, e.z - .045, e.z + .045, GAP, .003)
            p.tube(loop([e + Vector((a, s * .010, b)) for a, b in ((-.14, -.055), (.14, -.055), (.14, .055), (-.14, .055))], .03, 2), .010, GREY, 5, closed=True)
            for a, l in ((-.09, .55), (0, .85), (.08, .40)):
                p.run(e + Vector((a, 0, -.05)), Vector(side_at(x + a, max(.05, .86 - l), s)), .05)
        # feet of the rail
        for x in (-9.3, -7.5, -5.6, -3.7, -1.8, .1, 2.0, 3.9, 5.2):
            ys, zs = curve(HULL, x)[3:5]
            p.box(x - .05, x + .05, s * (ys - .12) - .05, s * (ys - .12) + .05, zs + .035, zs + .055, GREY, .004)
    for y in (-.55, .15):                                                                        # lids on the roof of the lower house, lamp over the fore deck
        p.box(2.62, 3.10, y, y + .42, 2.29, 2.34, GREY, .012, seg=2)
        p.tube(bend([(2.80, y + .12, 2.34), (2.80, y + .12, 2.40), (2.80, y + .30, 2.40), (2.80, y + .30, 2.34)], .02, 2), .009, STEEL, 5)
    # roof of the bridge: wind screen, wheel, search light, tripod mast with yard, aerials
    p.rail([(-1.6, -1.35, 3.82), (-1.6, 1.35, 3.82), (1.3, 1.42, 3.82)], .85, L((.50, .52, .50), .5, .3, chip=0), 1.2, .018, 3)
    p.rail([(1.3, -1.42, 3.82), (-1.6, -1.35, 3.82)], .85, L((.50, .52, .50), .5, .3, chip=0), 1.2, .018, 3)
    p.panel([(1.75, -1.35, 3.82), (1.75, 1.35, 3.82), (1.45, 1.30, 4.55), (1.45, -1.30, 4.55)], GREY, .025)
    p.lathe([(.05, 0), (.05, .55), (.09, .57), (.09, .62)], BLACK, (2.25, .75, 3.82), ALONG_Z, 10)
    p.lathe([(.18, -.18), (.25, -.10), (.25, .14), (.22, .15)], BLACK, (2.25, .75, 4.60), ALONG_X, 18)
    p.lamp((2.41, .75, 4.60), (1, 0, 0), .215, "head", BLACK, .012, .04, 20)
    for q in (((-1.35, .75, 3.8), (-.95, .10, 5.6)), ((-1.35, -.75, 3.8), (-.95, -.10, 5.6)), ((-.10, 0, 3.8), (-.85, 0, 5.6))):
        p.tube(q, [.055, .04], GREY, 8)
    p.lathe([(.07, 0), (.07, .45), (.16, .47), (.16, .52), (0, .53)], GREY, (-.9, 0, 5.5), ALONG_Z, 12)
    p.tube([(-1.10, 0, 5.4), (-1.12, 0, 7.6)], [.045, .02], GREY, 8)
    p.tube([(-1.1, -1.25, 6.75), (-1.1, 1.25, 6.75)], .022, GREY, 6)
    for y in (-1.2, -.6, .6, 1.2):
        p.tube([(-1.1, y, 6.75), (-1.1, y, 7.0 + .6 * (abs(y) > 1))], .010, BLACK, 5)
    p.lamp((-1.12, 0, 7.62), (0, 0, 1), .05, "white", BLACK, .008, .04, 10)
    for i, (y, z) in enumerate(((.9, 6.45), (.9, 6.1), (.9, 5.75))):                            # signal cloths: invented letters
        c = ((.45, .27, .05), (.36, .04, .03), (.10, .16, .30))[i]
        p.sheet([[(-1.1 - .30 * k / 3, y + .03 * math.sin(k * 1.6 + i), z + .25 - .28 * j / 2) for k in range(4)] for j in range(3)], L(c, .9, chip=0, mat="M_FortCanvas"), .003)
    p.tube([(-1.1, .9, 6.75), (-1.3, .9, 3.9)], .006, ROPE, 4)
    for s in (1, -1):
        p.tube([(-1.5, s * 1.3, 3.8), (-1.65, s * 1.35, 6.4)], [.016, .006], CREAM, 6)
    # funnel vents, ladder, engine hatch, winch crane with rubber boat, stern
    for s in (1, -1):
        p.lathe([(.11, 0), (.11, .45), (.12, .5)], GREY, (-4.25, s * .95, 2.28), ALONG_Z, 12)
        p.m, was = p.m @ T((-4.25, s * .95, 2.80)) @ RY(65), p.m
        p.lathe([(.12, -.06), (.17, .10), (.20, .16), (.17, .16), (.10, .0), (0, 0)], GREY, rot=ALONG_Z, sides=14)
        p.m = was
    p.ladder((-4.78, .7, 1.2), (-4.62, .7, 2.35), .42, 5, STEEL)
    p.ladder((-1.98, -.75, 2.3), (-1.72, -.75, 3.85), .42, 6, STEEL)
    p.box(-6.35, -5.05, -.75, .75, 1.18, 1.42, GREY, .03, seg=2)
    p.box(-6.30, -5.10, -.70, .70, 1.41, 1.45, GREY_D, .012)
    for y in (-.35, .35):
        p.tube([(-6.15, y, 1.46), (-5.25, y, 1.46)], .014, STEEL, 6)
    was = p.m
    p.m = was @ T((-7.85, .05, 1.52)) @ RZ(4)                                                 # rubber boat on its cradle
    tub = [(1.45, .0, .16), (1.15, .42, .10), (.6, .62, .03), (-1.35, .64, 0)]
    for s in (1, -1):
        q = [(x, s * y, z) for x, y, z in tub]
        p.tube(bend(q, .4, 3), [.20] * (len(bend(q, .4, 3)) - 1) + [.10], L((.12, .125, .12), .7, chip=0), 10)
        p.tube([(1.0, s * .66, .12), (-1.2, s * .85, .06)], .010, ROPE, 4)
    p.hull([(-1.3, -.5, -.12), (.7, -.4, -.12), (.7, .4, -.12), (-1.3, .5, -.12), (-1.3, -.5, -.04), (.8, -.42, -.02), (.8, .42, -.02), (-1.3, .5, -.04)], GREY_D, .01)
    p.box(-1.36, -1.28, -.5, .5, -.12, .28, GREY_D, .01)
    p.box(-.35, -.10, -.56, .56, .06, .10, TEAK, .008)
    p.box(-1.62, -1.32, -.17, .17, .18, .58, BLACK, .05, seg=2)
    p.tube([(-1.50, 0, .2), (-1.52, 0, -.35)], .05, BLACK, 8)
    p.m = was
    for x in (-8.6, -7.2):
        p.box(x - .05, x + .05, -.65, .65, 1.14, 1.36, GREY, .01)
    p.tube(bend([(-6.75, -1.35, 1.15), (-6.75, -1.35, 3.1), (-7.9, -.1, 3.55)], .35, 5), .07, GREY, 10)
    p.tube([(-7.88, -.12, 3.5), (-7.86, -.05, 2.2)], .010, IRON, 5)
    p.lathe([(.05, -.03), (.07, -.02), (.07, .02), (.05, .03)], IRON, (-7.86, -.05, 2.18), ALONG_X, 12)      # block and hook, slings to the boat
    p.tube([(-7.86 + .05 * math.cos(a), -.05, 2.05 + .05 * math.sin(a)) for a in (math.radians(100 + 30 * i) for i in range(9))], .014, IRON, 6)
    for dx, dy in ((.75, .45), (.75, -.45), (-.95, .45), (-.95, -.45)):
        p.tube([(-7.86, -.05, 2.01), (-7.85 + dx, .05 + dy, 1.66)], .008, ROPE, 4)
    p.lathe([(.12, -.12), (.12, .12)], IRON, (-6.75, -1.35, 1.75), ALONG_X, 12)
    # fore deck: anchor winch, hatch, chain, anchor in the hawse, coil of rope, laundry basket with a cat? no: a fishing rod
    p.box(4.75, 5.55, -.40, .40, 1.62, 1.80, GREY, .02)
    p.box(4.70, 5.60, -.45, .45, 1.79, 1.84, GREY_D, .012)
    p.lathe([(.10, -.28), (.17, -.26), (.17, -.22), (.10, -.20), (.10, .20), (.17, .22), (.17, .26), (.10, .28)], IRON, (6.55, 0, 2.05), sides=14)
    p.box(6.35, 6.75, -.18, .18, 1.80, 2.02, GREY, .02)
    p.tube([(6.7, .1, 2.02), (7.6, .12, 2.06), (8.35, .14, 2.24)], .022, IRON, 6)
    for i in range(3):
        p.tube([(3.95 + (.26 - .05 * i) * math.cos(a), -1.15 + (.26 - .05 * i) * math.sin(a), 1.66 + .035 * i) for a in (k * math.pi / 8 for k in range(16))], .022, ROPE, 6, closed=True)
    p.tube([(8.3, -.55, 2.4), (9.6, -1.3, 3.6)], [.014, .004], TEAK, 6)
    p.tube([(9.6, -1.3, 3.6), (9.75, -1.4, .3)], .0025, CREAM, 3, cap=False)
    p.lathe([(.13, 0), (.16, .28), (.15, .28), (.12, .02), (0, .02)], L((.10, .20, .30), .5, chip=.5), (7.9, -.45, 2.10), ALONG_Z, 14)
    p.tube([(-9.35, 0, 1.15), (-9.75, 0, 2.7)], .022, TEAK, 6)


HAWSER = L((.17, .125, .065), .95, chip=0)


def gangway(p, a, b, w=.42, posts=1.1):
    """light bridge between two points: frame, battens, posts with a rope for the hand, rollers at the lower end"""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    s = Vector((0, 0, 1)).cross(d).normalized()
    up, ln = d.cross(s), (b - a).length
    for k in (-1, 1):
        p.tube([a + s * k * w, b + s * k * w], .038, STEEL, 6)
        p.tube([a + s * k * w - up * .16, b + s * k * w - up * .16], .022, STEEL, 5)
        n = max(2, round(ln / posts))
        for i in range(n + 1):
            q = a + d * ln * i / n + s * k * w
            p.tube([q - up * .16, q + Vector((0, 0, .98))], .018, STEEL, 5)
            if i < n:
                e = a + d * ln * (i + 1) / n + s * k * w
                p.tube([q - up * .16, e], .012, STEEL, 4)
                for h in (.52, .97):
                    p.tube([q + Vector((0, 0, h)), (q + e) / 2 + Vector((0, 0, h - .05)), e + Vector((0, 0, h))], .013, ROPE, 5)
    n = round(ln / .30)
    for i in range(n):
        q = a + d * ln * (i + .5) / n
        p.hull([q + d * x * .135 + s * y * (w - .02) + up * z for x, y, z in ((-1, -1, .02), (1, -1, .02), (1, 1, .02), (-1, 1, .02), (-1, -1, .05), (1, -1, .05), (1, 1, .05), (-1, 1, .05))], TEAK, 0)
    p.tube([b - s * w, b + s * w], .05, RUBBER, 8)


def alongside(p):
    """between boat and quay: thick fenders on chains, gangway from the quay to the deck behind the bridge"""
    for x in (-5.7, .6, 3.6):
        y = -(curve(HULL, x)[3] + .13 + .34)
        p.lathe([(0, -.70), (.20, -.68), (.33, -.55), (.34, 0), (.33, .55), (.20, .68), (0, .70)], RUBBER, (x, y, .55), ALONG_X, 16)
        for k in (-.36, .36):
            p.lathe([(.352, -.04), (.352, .04)], IRON, (x + k, y, .55), ALONG_X, 16)
            p.tube([(x + k, y, .90), (x + k * 1.2, -3.12, 2.6), (x + k * 1.2, -3.22, 3.23), (x + k * 1.2, -3.62, 3.25)], .022, IRON, 5)
    gangway(p, (-2.42, -3.62, 3.27), (-2.42, -1.12, 2.36), .30, .85)
    # the crew's spring board on the other side: the walkable body of the ramp is part of the boat, which lies either way round, so it is there on both sides
    a, b = Vector((-2.42, 1.12, 2.36)), Vector((-2.42, 3.62, 3.27))
    d = (b - a).normalized()
    up = Vector((0, -d.z, d.y))
    p.hull([q + Vector((x, 0, 0)) + up * z for q in (a, b) for x in (-.29, .29) for z in (.01, .05)], TEAK, .004)
    for t in (.80, .88, .96):                                                                    # strips of rough paint at its end
        q = a.lerp(b, t)
        p.hull([q + d * y + Vector((x, 0, 0)) + up * z for y in (-.05, .05) for x in (-.285, .285) for z in (.045, .056)], RED, 0)
    for x in (-.24, .24):
        p.tube([(-2.42 + x, 1.30, 2.30), (-2.42 + x, 2.25, 2.74)], .024, STEEL, 6)
        p.tube([(-2.42 + x, 1.40, 1.75), (-2.42 + x, 2.60, 2.88)], .024, STEEL, 6)


def mooring(p):
    """four lines from the bollards of the boat to those of the quay (Tools/fort_outside.py quay: every 10 m, 1.3 m behind the edge, top 3 m above the water); the boat lies 3.15 m off"""
    off, top = 3.15, 3.0
    for bx, qx, sag in ((7.6, 15.0, .42), (4.5, -5.0, .16), (-2.9, 5.0, .16), (-8.6, -15.0, .40)):
        ys, zs = curve(HULL, bx)[3:5]
        d = 1 if qx > bx else -1
        ex = bx + d * .35
        ye, ze = curve(HULL, ex)[3:5]
        a = Vector((ex, -(ye + .045), ze + .10 + .37 * K.sstep(4.8, 6.5, ex)))                      # over the edge of the deck
        end = Vector((qx, -(off + 1.3), top + .30))
        t = (off - .14 - ye) / (off + 1.3 - ye)
        k = Vector((a.x + (end.x - a.x) * t, -(off - .15), top + .25))                              # over the kerb
        line = [Vector((bx, -(ys - .26), zs + .17)), a]
        n = 12
        line += [a.lerp(k, i / n) - Vector((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(1, n)]
        line += [k, end + Vector((-d * .10, .20, 0))]
        p.tube(line, .036, HAWSER, 6)
        for r, c, h in ((.235, end, 0), (.235, end, .045)):                                         # the eye round the bollard
            p.tube([(c.x + r * math.cos(q), c.y + r * math.sin(q), c.z - .02 + h * (1 + math.cos(q)) / 2) for q in (math.pi / 7 * i for i in range(14))], .036, HAWSER, 6, closed=True)
        for h in (.09, .13):
            q0 = (bx, -(ys - .26), zs + .04 + h)
            p.tube([(q0[0] + .17 * math.cos(q), q0[1] + .075 * math.sin(q), q0[2]) for q in (math.pi / 6 * i for i in range(12))], .034, HAWSER, 6, closed=True)
    alongside(p)


def boat_radar(p):
    p.lathe([(.14, 0), (.14, .12), (.10, .16), (0, .16)], GREY, rot=ALONG_Z, sides=14)
    p.hull([(-.10, -.95, .16), (.06, -.95, .16), (.06, .95, .16), (-.10, .95, .16), (-.06, -.95, .34), (.09, -.95, .30), (.09, .95, .30), (-.06, .95, .34)], CREAM, .015, seg=2)
    p.decal((.078, 0, .235), (0, 1, 0), (-.1, 0, .9), 1.6, .10, "stripe", off=.004)


# ------------------------------------------------------------------ submarine
def r_hull(x):
    """radius of the round hull"""
    return curve([(-29, .22), (-27, .75), (-23, 1.75), (-17, 2.75), (-10, 3.15), (8, 3.20), (16, 3.10), (22, 2.70), (26, 1.95), (28.2, 1.05), (29, .08)], x)[0]


ZC = -1.35
SALT = L((.150, .150, .138), .85, chip=.4)                    # dried rim above the slime
TILE = L((.024, .027, .028), .72, chip=0)


def submarine(p):
    g = random.Random(4)
    shade = {}

    def tile(c, n):
        """rubber tiles: each a little different, some patched, some gone; water line with slime and rust"""
        k = (round(c.x / 1.45), round(math.atan2(c.y, c.z - ZC) * 4.4))
        if k not in shade:
            shade[k] = g.uniform(.96, 1.05)
        f = shade[k]
        if c.z < -.28:
            return FOUL.but(colour=(.075, .030, .022))
        if c.z < .10:
            return SLIME
        if c.z < .27:
            return SALT
        return TILE.but(colour=tuple(v * f for v in TILE.colour), rough=.66 + .1 * (f - 1), chip=.4)
    n = 28
    xs = [-29 + 1.45 * i for i in range(41)]
    rings = [[(x, r_hull(x) * math.sin(2 * math.pi * j / n), ZC + r_hull(x) * math.cos(2 * math.pi * j / n)) for j in range(n)] for x in xs]
    banded(p, skin(rings, True, True, True), (-.28, .10, .27), tile)
    for i in range(17):                                                                          # weld seams of the hull plates
        x = -25.5 + 2.9 * i
        r = r_hull(x)
        p.line([(x, r * math.sin(a), ZC + r * math.cos(a)) for a in (math.pi * (j - 11) / 14 for j in range(23))], .026, "weld")
    # casing with the deck
    CAS = [(-21.5, .35, .90), (-19, .85, 1.62), (-15, 1.20, 2.0), (-8, 1.42, 2.1), (10, 1.45, 2.1), (18, 1.30, 2.1), (23, .95, 1.98), (26, .42, 1.40)]

    def section(x):
        w, z = curve(CAS, x)
        zb = max(-.9, ZC + math.sqrt(max(0, r_hull(x) ** 2 - (w + .45) ** 2)) - .25)
        q = [(w + .50, zb), (w + .16, zb + (z - zb) * .55), (w + .05, z - .12), (w - .04, z - .03), (w - .16, z)]
        return [(x, y, zz) for y, zz in q] + [(x, 0, z + .02)] + [(x, -y, zz) for y, zz in q[::-1]]
    cx = [-21.5 + 1.0 * i for i in range(48)]
    casing = [section(x) for x in cx]

    def nose(x0, ln, dz, dw):
        """both ends of the casing run out round and close inside the hull"""
        q, out = section(x0), []
        for i in range(1, 13):
            t = math.sin(math.pi / 2 * i / 12)
            x, k = x0 + ln * t, max(.004, math.cos(math.pi / 2 * i / 12))
            z1 = ZC + r_hull(x) - .16
            f = 1 - dw * abs(ln) * t
            ring = [(x, y * f * k, z1 + (zz - dz * abs(ln) * t * (zz > .9) - z1) * k) for _, y, zz in q]
            for j in (0, -1):                                                              # the lower edge always lies inside the hull: no gap to look into
                y = max(-.9 * r_hull(x), min(.9 * r_hull(x), ring[j][1]))
                ring[j] = (x, y, min(ring[j][2], ZC + math.sqrt(r_hull(x) ** 2 - y * y) - .12))
            out.append(ring)
        return out
    casing = nose(cx[0], -1.6, .05, .02)[::-1] + casing + nose(cx[-1], 2.65, .16, .06)
    for x in range(-20, 26, 3):
        q = section(x + .5)
        p.line(q[:5], .018)
        p.line(q[-5:], .018)
    for s in (1, -1):                                                                             # long joint of the casing, draught marks at bow and stern
        p.line([Vector(section(x)[1 if s > 0 else -2]).lerp(Vector(section(x)[2 if s > 0 else -3]), .80) for x in (-20 + 1.5 * i for i in range(31))], .014)
        for x0 in (23.4, -18.6):
            def on(u, z, x0=x0):
                q = section(x0 - s * u)
                a, b = Vector(q[0 if s > 0 else -1]), Vector(q[2 if s > 0 else -3])
                a2 = Vector(q[1 if s > 0 else -2])
                if z > a2.z:
                    a = a2
                else:
                    b = a2
                return a.lerp(b, (z - a.z) / (b.z - a.z))
            marks(p, on, .82 if x0 > 0 else .60, 1.40 if x0 > 0 else 1.10, .25, .15, first=46 if x0 > 0 else 44)
    banded(p, skin(casing, False, True, True), (.10, .27), lambda c, nn: (TILE.but(colour=(.036, .039, .038), rough=.9, chip=.4) if nn.z > (.9 if cx[0] < c.x < cx[-1] else .28) and c.z > .27 else tile(c, nn)))
    for s in (1, -1):                                                                           # flooding slots with streaks of rust below
        for i in range(34):
            x = -16.8 + i * 1.12
            if x > 22:
                continue
            q = section(x)
            a, b = Vector(q[1 if s > 0 else -2]), Vector(q[2 if s > 0 else -3])
            m, d = a.lerp(b, .35), (b - a).normalized()
            out = Vector((1, 0, 0)).cross(d) * (1 if s < 0 else -1)
            out = out if out.y * s > 0 else -out
            c = [m + Vector((-.24, 0, 0)), m + Vector((.24, 0, 0)), m + Vector((.24, 0, 0)) + d * .20, m + Vector((-.24, 0, 0)) + d * .20]
            c = [v + out * .012 for v in c]
            if i % 9 == 4:                                                                       # some have a lid
                p.line(c, .014, closed=True)
                continue
            ln = (.24, .24, .17, .24, .20)[i % 5]
            mm = m + d * .10 + out * .010
            e8 = [mm + Vector((x_ - 0, 0, 0)) + d * y_ for x_, y_ in rrect(0, 0, 2 * ln, .20, .09, 2)]
            bm = K.bmesh.new()
            bm.faces.new([bm.verts.new(q_) for q_ in e8])
            bm.normal_update()
            if sum((f_.normal.dot(out) for f_ in bm.faces)) < 0:
                K.bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
            p.add(bm, GAP, recalc=False)
            p.tube(e8, .016, TILE.but(colour=(.030, .033, .033)), 5, closed=True)
            for k in range(g.choice((1, 1, 2, 2, 3))):                                        # thin runs, wide at the slot
                x1 = m.x + g.uniform(-.2, .2)
                e = m - d * min(g.uniform(.4, 1.7), (m.z - .2) * .9)
                p.run((x1, m.y, m.z), (x1 + g.uniform(-.03, .03), e.y, e.z), g.uniform(.12, .34))
    # deck: joints, hatches, bollards, wire over the deck, wooden gratings before the sail
    for i in range(20):
        x = -17.5 + i * 2.05
        w, z = curve(CAS, x)
        p.box(x - .012, x + .012, -w + .12, w - .12, z, z + .023, GAP, 0)
    for x, open_ in ((-12.5, 0), (-3.4, 1), (15.8, 0)):
        z = curve(CAS, x)[1] + .015
        p.lathe([(.52, 0), (.52, .07), (.46, .10), (.42, .10), (.42, .05), (0, .05)], TILE.but(colour=(.055, .06, .058), chip=.5), (x, 0, z), ALONG_Z, 22)
        if open_:
            p.lathe([(.41, .052), (0, .053)], GAP, (x, 0, z), ALONG_Z, 18)
            p.m, was = p.m @ T((x - .55, 0, z + .10)) @ RY(-68) @ T((.5, 0, 0)), p.m
            p.lathe([(.44, 0), (.44, .05), (.30, .12), (0, .15)], TILE.but(colour=(.06, .065, .06), chip=.5), rot=RX(180) @ ALONG_Z, sides=20)
            p.lathe([(.15, -.10), (.16, -.12), (.15, -.14)], BRASS, rot=RX(180) @ ALONG_Z, sides=12)
            p.m = was
            p.ladder((x + .3, 0, z - .8), (x + .3, 0, z + .3), .34, 4, STEEL)
            for s in (1, -1):
                p.tube(bend([(x - .1, s * .55, z), (x - .1, s * .55, z + .9), (x + .8, s * .55, z + .9), (x + .8, s * .55, z)], .12, 3), .02, STEEL, 6)
        else:
            p.lathe([(.42, .05), (.36, .13), (.15, .17), (0, .175)], TILE.but(colour=(.055, .06, .058), chip=.5), (x, 0, z), ALONG_Z, 20)
            p.tube([(x + .16 * math.cos(a), .16 * math.sin(a), z + .22) for a in (i * math.pi / 6 for i in range(12))], .016, BRASS, 5, closed=True)
    for x in (-17.5, -9.0, 13.0, 21.0):
        w, z = curve(CAS, x)
        for s in (1, -1):
            for d in (-.22, .22):
                p.lathe([(.10, 0), (.085, .02), (.085, .24), (.12, .27), (.12, .30), (0, .31)], IRON, (x + d, s * (w - .30), z), ALONG_Z, 12)
    was = p.m
    # sail: stream-lined tower with bridge, windows, planes, masts
    def foil(x0, x1, w, z, n=11, dx=0.0):
        up = []
        for i in range(n + 1):
            t = i / n
            t = t * t * (3 - 2 * t)
            y = w * (2.55 * math.sqrt(max(t, 0)) - 1.05 * t - 3.3 * t * t + 2.9 * t**3 - 1.1 * t**4) / 1.02
            up.append((x1 - (x1 - x0) * t + dx, max(y, .0), z))
        up[-1] = (up[-1][0], .02, z)
        return up + [(x, -y, zz) for x, y, zz in up[-1:0:-1]]
    levels = [(1.62, 2.05, 10.6, 1.22), (2.2, 2.0, 10.2, 1.02), (3.2, 2.02, 10.02, .96), (4.4, 2.06, 9.95, .95), (5.6, 2.10, 9.88, .94), (6.6, 2.16, 9.80, .92), (6.9, 2.24, 9.70, .88), (7.0, 2.40, 9.52, .78)]
    sl = {}

    def stile(c, nn):
        k = (round(c.x / .9), round(c.z / 1.0), c.y > 0)
        if k not in sl:
            sl[k] = g.uniform(.97, 1.04)
        return TILE.but(colour=tuple(v * sl[k] * 1.12 for v in TILE.colour), chip=.24)
    panes = []
    for s in (1, -1):
        for i in range(5):
            x0 = 9.30 - i * .40
            q = []
            for x, z in ((x0, 6.08), (x0 - .30, 6.08), (x0 - .30, 6.50), (x0, 6.50)):
                lv = next((A, B) for A, B in zip(levels, levels[1:]) if A[0] <= z <= B[0])
                t = (z - lv[0][0]) / (lv[1][0] - lv[0][0])
                f = foil(*(lv[0][j] + (lv[1][j] - lv[0][j]) * t for j in (1, 2, 3)), z, 60)[:61]
                k = next(j for j in range(60) if f[j][0] >= x >= f[j + 1][0])
                e = (f[k][0] - x) / max(1e-6, f[k][0] - f[k + 1][0])
                q.append((x, s * (f[k][1] + (f[k + 1][1] - f[k][1]) * e), z))
            q = q if s > 0 else [q[1], q[0], q[3], q[2]]
            panes.append(q)
            pane(p, q, .020, .004, GLASS.but(chip=.66))                                               # dark: otherwise one looks through both sides at the sky
            fr = [Vector(v) + Vector((0, s * .012, 0)) for v in q]
            p.tube(loop([v + (v - sum(fr, Vector()) / 4) * .16 for v in fr], .05, 3), .022, TILE.but(colour=(.055, .060, .055), chip=.6), 6, closed=True)
            low = min(q, key=lambda v: (v[2], v[0]))
            p.run((low[0] + .05, low[1], 6.04), (low[0] + .05, low[1] + s * .02, 6.04 - g.uniform(.3, .9)), .05)
            p.run((low[0] + .24, low[1], 6.04), (low[0] + .24, low[1] + s * .02, 6.04 - g.uniform(.2, .6)), .03)
    def inner(z):
        """outline of the room: the skin of the tower, 7 cm further in"""
        A, B = next((A, B) for A, B in zip(levels, levels[1:]) if A[0] <= z <= B[0])
        t = (z - A[0]) / (B[0] - A[0])
        f = foil(*(A[j] + (B[j] - A[j]) * t for j in (1, 2, 3)), z, 60)[:61]
        h = []
        for i in range(12):
            x = 9.60 - 2.9 * (i / 11) ** 1.3
            k = next(j for j in range(60) if f[j][0] >= x >= f[j + 1][0])
            h.append((x, f[k][1] + (f[k + 1][1] - f[k][1]) * (f[k][0] - x) / max(1e-6, f[k][0] - f[k + 1][0]) - .07, z))
        return h + [(x, -y, z_) for x, y, z_ in h[::-1]]
    room = stack([inner(z) for z in (5.45, 5.7, 6.1, 6.5, 6.72)])
    p.add(hollow(skin([foil(a, b, w, z) for z, a, b, w in levels], True, True, True), [room] + [through(q, .30) for q in panes]), lambda c, nn: CABIN if 5.4 < c.z < 6.75 and 6.6 < c.x < 9.65 and nn.dot(c - Vector((8.3, 0, 6.1))) < 0 else stile(c, nn), recalc=False)
    p.lamp((8.4, 0, 6.71), (0, 0, -1), .09, "white", BLACK, .01, .04, 12)                          # inside: console, wheel, chart, chair
    p.box(8.75, 9.15, -.34, .34, 5.46, 6.02, L((.13, .14, .12), .6, chip=.4), .03)
    p.decal((8.747, 0, 5.90), (0, -1, 0), (0, 0, 1), .60, .20, "dash", off=.004)
    p.tube([(8.62, .17 * math.cos(a), 6.02 + .17 * math.sin(a)) for a in (math.pi / 8 * i for i in range(16))], .014, BRASS, 6, closed=True)
    p.tube([(8.62, 0, 6.02), (8.78, 0, 5.92)], .016, BLACK, 6)
    seat(p, 8.25, 0, 5.95, .44, L((.30, .11, .03), .6, chip=0), IRON, .48)
    for z in (2.9, 3.8, 4.9, 5.8, 6.5):                                                          # joints of the tiles
        k = max(i for i, q in enumerate(levels) if q[0] <= z)
        t = (z - levels[k][0]) / (levels[k + 1][0] - levels[k][0])
        a, b, w = (levels[k][i] + (levels[k + 1][i] - levels[k][i]) * t for i in (1, 2, 3))
        p.line(foil(a, b, w, z, 18), .026, "weld", closed=True)
    for i in (3, 4, 5, 6, 7, 8, 9):
        for s in (1, -1):
            p.line([foil(a, b, w, z)[i if s > 0 else -i] for z, a, b, w in levels], .024, "weld")
    # low fin that joins the casing with the upper rudder
    p.add(skin([[(x, w, -1.3), (x, w, zt - .16), (x, w * .45, zt), (x, -w * .45, zt), (x, -w, zt - .16), (x, -w, -1.3)] for x, w, zt in ((-20.6, .42, 1.12), (-22.5, .34, .98), (-24.4, .24, .84), (-26.0, .14, .72), (-27.0, .04, .62))], True, True, True), lambda c, n_: TILE.but(chip=.4))
    # cockpit on top: rim, instruments, two seats; windows below its front edge
    p.box(7.0, 9.0, -.46, .46, 6.92, 7.012, GAP, .0)
    p.tube(bend([(7.0, -.48, 7.03), (9.02, -.48, 7.03), (9.02, .48, 7.03), (7.0, .48, 7.03), (7.0, -.40, 7.03)], .15, 3), .04, RUBBER, 6)
    p.panel([(9.15, -.42, 7.0), (9.15, .42, 7.0), (8.98, .38, 7.42), (8.98, -.38, 7.42)], GLASS, .0)
    for s in (1, -1):                                                                          # planes on the sail
        rows = []
        for y, x0, x1, t in ((.80, 6.6, 8.6, .13), (1.8, 6.85, 8.45, .10), (3.3, 7.25, 8.25, .06), (3.42, 7.45, 8.1, .02)):
            ring = []
            for i in range(9):
                u = i / 8
                h = t * (2.4 * math.sqrt(u) * (1 - u) + .02)
                ring.append((x1 - (x1 - x0) * u, s * y, 4.55 + h))
            rows.append(ring + [(x, yy, 9.10 - z) for x, yy, z in ring[-2:0:-1]])
        p.add(skin(rows, True, True, True), TILE.but(chip=.4))
        def on(x, z):
            lv = [q for q in levels]
            k = max(0, min(len(lv) - 2, sum(z > q[0] for q in lv) - 1))
            t = (z - lv[k][0]) / (lv[k + 1][0] - lv[k][0])
            a, b, w = (lv[k][i] + (lv[k + 1][i] - lv[k][i]) * t for i in (1, 2, 3))
            f = foil(a, b, w, z, 60)[:61]
            i = min(range(60), key=lambda j_: abs(f[j_][0] - x))
            return x, s * (f[i][1] + .012), z
        p.wrap(lambda u, v: on(4.95 + (-s) * (u - .5) * 1.7, 4.45 + 1.7 * v), "emblem", 10, 6)
        p.wrap(lambda u, v: on(7.4 + (-s) * (u - .5) * 1.9, 2.75 + .95 * v), "u2", 10, 4)
        for i in range(9):                                                                      # rungs up the side
            z = 2.45 + i * .46
            a, b = on(3.25, z), on(3.65, z)
            p.tube(bend([(3.25, a[1] - s * .03, z), (3.25, a[1] + s * .12, z), (3.65, b[1] + s * .12, z), (3.65, b[1] - s * .03, z)], .04, 2), .016, STEEL, 6)
        # what a yard adds to the tower: door with clips, bolted plates, hand rails, lamp, rust below all of it
        def plate(x0, x1, z0, z1, h, look, n_=5):
            """raised piece that follows the curve of the tower"""
            rows = []
            for z, o in ((z0, -.01), (z0 + h, h), ((z0 + z1) / 2, h), (z1 - h, h), (z1, -.01)):
                rows.append([Vector(on(x0 + (x1 - x0) * i / n_, z)) + Vector((0, s * ((o if 0 < i < n_ else -.01) - .012), 0)) for i in range(n_ + 1)])
            bm = K.bmesh.new()
            v = [[bm.verts.new(q) for q in r] for r in rows]
            for A, B in zip(v, v[1:]):
                for i in range(n_):
                    bm.faces.new((A[i], A[i + 1], B[i + 1], B[i]) if s < 0 else (B[i], B[i + 1], A[i + 1], A[i]))
            p.add(bm, look, recalc=False)
        PL_ = TILE.but(colour=(.040, .044, .042), chip=.7)
        plate(5.95, 6.75, 2.35, 3.95, .035, PL_)
        for z in (2.60, 3.15, 3.70):
            for x in (6.02, 6.68):
                e = Vector(on(x, z)) + Vector((0, s * .035, 0))
                p.tube([e - Vector((.07, 0, .03)), e + Vector((.07, 0, .03))], .016, STEEL, 6)
        e = Vector(on(6.35, 3.25)) + Vector((0, s * .06, 0))
        p.tube([e + Vector((.13 * math.cos(a), 0, .13 * math.sin(a))) for a in (math.pi / 7 * i for i in range(14))], .014, BRASS, 6, closed=True)
        p.tube([e - Vector((.13, 0, 0)), e + Vector((.13, 0, 0))], .010, BRASS, 5)
        for x0, x1, z0, z1 in ((8.55, 9.25, 4.0, 4.9), (2.75, 3.10, 5.4, 6.3), (3.95, 4.75, 2.2, 2.75), (8.3, 9.2, 2.0, 2.5), (6.9, 7.7, 5.05, 5.75)):
            plate(x0, x1, z0, z1, .022, PL_, 4)
            p.bolts([Vector(on(x0 + (x1 - x0) * u, z0 + (z1 - z0) * v)) + Vector((0, s * .012, 0)) for u, v in ((.10, .12), (.5, .12), (.90, .12), (.10, .88), (.5, .88), (.90, .88), (.1, .5), (.9, .5))], (0, s, 0), IRON, .018, .014)
            for u in (.2, .7):
                x = x0 + (x1 - x0) * u
                p.run(on(x, z0), on(x + .02, max(1.95, z0 - g.uniform(.5, 1.4))), .07)
        for z, n_ in ((4.18, 10), (6.42, 4)):                                                     # hand rails: between lettering and emblem, and above the emblem
            q = [Vector(on(x, z)) + Vector((0, s * .09, 0)) for x in (3.95 + .45 * i for i in range(n_))]
            p.tube(q, .018, STEEL, 6)
            for v in q[::3]:
                p.tube([v, v - Vector((0, s * .10, 0))], .016, STEEL, 6)
                p.lathe([(.045, -.01), (.045, .012), (0, .013)], STEEL, v - Vector((0, s * .09, 0)), Vector((0, s, 0)).to_track_quat("Z", "Y").to_matrix().to_4x4() @ ALONG_Z, 10)
                p.run(v - Vector((0, s * .09, 0)), v - Vector((0, s * .09, g.uniform(.3, .9))), .035)
        e = Vector(on(5.6, 6.25))
        p.lamp(e, (0, s, 0), .09, "tail" if s > 0 else "white", BLACK, .014, .05, 14)
        for x in (7.0, 7.6, 8.2):                                                                 # from the root of the plane
            p.run(on(x, 4.44), on(x + .03, 4.44 - g.uniform(.6, 1.5)), .08)
        # rails beside the sail and draught marks
        p.rail([(-7.5, s * 1.22, 2.1), (-1.0, s * 1.24, 2.1)], 1.0, STEEL, 1.6, .018, 3)
    masts = [(6.45, 0, 10.4, .095, "eye"), (5.75, .22, 9.5, .075, "eye"), (5.0, -.05, 9.2, .17, "snort"), (4.2, .18, 8.7, .10, "dome"), (3.5, -.10, 9.9, .035, "whip")]
    for x, y, z, r, k in masts:
        p.lathe([(r * 1.7, 0), (r * 1.6, .10), (r * 1.2, .14)], TILE.but(colour=(.05, .055, .055)), (x, y, 6.98), ALONG_Z, 14)
        p.tube([(x, y, 6.9), (x, y, z)], r, STEEL.but(colour=(.27, .28, .27), rough=.4) if k == "eye" else TILE.but(colour=(.06, .065, .062)), 12)
        if k == "eye":
            p.lathe([(r * 1.15, 0), (r * 1.2, .10), (r * 1.2, .42), (r * .6, .50), (0, .51)], TILE.but(colour=(.045, .05, .048)), (x, y, z), ALONG_Z, 12)
            p.lathe([(r * .7, 0), (r * .7, .02), (0, .03)], DARKW, (x + r * 1.17, y, z + .28), ALONG_X, 12)
        elif k == "snort":
            p.lathe([(.24, 0), (.27, .06), (.27, .40), (.16, .55), (0, .58)], TILE.but(colour=(.05, .055, .05)), (x, y, z - .1), ALONG_Z, 16)
            p.decal((x + .272, y, z + .12), (0, 1, 0), (0, 0, 1), .22, .10, "grille", off=.004)
        elif k == "dome":
            p.ball((x, y, z + .12), .24, CREAM, seg=14)
    # tail: cross of fins, propeller with seven blades (under water), upper rudder shows
    for a, sp, x0, x1 in ((0, 3.55, -27.4, -24.2), (90, 3.3, -27.2, -24.4), (180, 3.0, -27.4, -24.2), (270, 3.3, -27.2, -24.4)):
        p.m = was @ T((0, 0, ZC)) @ RX(a)
        rows = []
        m_ = 8 if a else 14                                                                  # the upper rudder is the one that shows: a thick blade, its edges and head round
        for z, k, t in ((.05, 1.12, .19), (.6, 1.0, .17), (sp * .6, .82, .12), (sp - .08, .62, .07), (sp, .5, .02)) if a else (
                (.05, 1.12, .30), (.6, 1.0, .28), (sp * .6, .84, .24), (sp - .34, .70, .21), (sp - .17, .665, .195), (sp - .07, .62, .16), (sp - .015, .55, .10), (sp, .44, .03)):
            c, ln = x0 + (x1 - x0) * .42, (x1 - x0) * k
            ring = []
            for i in range(m_ + 1):
                u = i / 8 if a else (1 - math.cos(math.pi * i / m_)) / 2
                ring.append((c + ln * (.58 - u), t * (2.4 * math.sqrt(u) * (1 - u) + (.02 if a else .16 * u * (i < m_))), z))
            rows.append(ring + [(x, -y, z_) for x, y, z_ in ring[-2:0:-1]])
        p.add(skin(rows, True, True, True), lambda c, nn: TILE.but(chip=.4) if a else TILE.but(colour=(.03, .034, .034), chip=.4))
    p.m = was
    for i in range(7):
        p.m = was @ T((-29.15, 0, ZC)) @ RX(360 / 7 * i)
        p.hull([(-.12, -.04, .15), (.12, .04, .15), (.12, .07, .15), (-.12, -.01, .15), (-.30, -.55, 1.45), (.05, -.10, 1.55), (.05, -.08, 1.55), (-.30, -.53, 1.45)], BRASS, .006)
    p.m = was
    p.lathe([(.26, .5), (.26, 0), (.18, -.3), (0, -.5)], BRASS, (-29.15, 0, ZC), ALONG_X, 14)
    # life on deck: deck chair, parasol, rod, crate as a table, a duck on the bridge
    z = 2.12
    p.m = was @ T((-10.6, .35, z)) @ RZ(-25)
    for s in (1, -1):
        p.tube([(-.65, s * .30, 0), (.45, s * .30, .62)], .020, TEAK, 6)
        p.tube([(.40, s * .27, 0), (-.55, s * .27, .95)], .020, TEAK, 6)
    p.sheet([[(.42 - .95 * t, y, .60 - 1.05 * t * (1 - t) * 1.35 + .35 * t) for y in (-.26, 0, .26)] for t in (i / 8 for i in range(9))], L((.46, .28, .06), .9, chip=0, mat="M_FortCanvas"), .006)
    p.m = was @ T((-10.9, -.45, z)) @ RY(7)
    p.tube([(0, 0, 0), (0, 0, 2.25)], .020, TEAK, 7)
    p.lathe([(.26, 0), (.28, .05), (.10, .09), (.04, .20)], IRON, rot=ALONG_Z, sides=14)
    m8 = 16
    for i in range(m8):
        a, b = 2 * math.pi * i / m8, 2 * math.pi * (i + 1) / m8
        f = lambda aa, r, zz: (r * math.cos(aa), r * math.sin(aa), zz)      # noqa: E731
        look = L((.42, .04, .025) if (i // 2) % 2 else (.52, .47, .37), .9, chip=0, mat="M_FortCanvas")
        bm = K.bmesh.new()
        v = [bm.verts.new(q) for q in (f(a, 1.18, 1.80), f(b, 1.18, 1.80), f(b, .60, 2.12), f(a, .60, 2.12), (0, 0, 2.27), f(a, 1.19, 1.66), f(b, 1.19, 1.66))]
        for q in ((0, 1, 2, 3), (3, 2, 4), (5, 6, 1, 0)):
            bm.faces.new([v[k] for k in q])
        p.add(bm, look, recalc=False)
    p.m = was
    crate(p, T((-9.6, -.35, z)) @ RZ(12), .55, .45, .40)
    p.lathe([(.035, 0), (.045, .09), (.04, .09), (.032, .01), (0, .01)], CREAM, (-9.6, -.35, z + .42), ALONG_Z, 10)
    p.tube([(-9.7, .95, z), (-8.9, 2.2, z + 1.35)], [.016, .004], TEAK, 6)
    p.tube([(-8.9, 2.2, z + 1.35), (-8.8, 3.75, .02)], .003, CREAM, 3, cap=False)
    D = L((.62, .40, .03), .4, chip=0)
    p.ball((8.55, -.30, 7.13), .13, D, (1.25, 1, .85), 12)
    p.ball((8.66, -.30, 7.29), .085, D, seg=10)
    p.hull([(8.73, -.33, 7.27), (8.80, -.32, 7.27), (8.80, -.28, 7.27), (8.73, -.27, 7.27), (8.73, -.33, 7.295), (8.80, -.32, 7.28), (8.80, -.28, 7.28), (8.73, -.27, 7.295)], ORANGE, 0)
    # made fast: lines to the bollards of the pen (Tools/fort_inside.py pen: every 15 m, 1.3 m behind the edge), gangway to its floor
    for s in (1, -1):
        for bx, qx, sag in ((21.0, 36.0, .75), (13.0, 6.0, .50), (-9.0, 6.0, .75), (-17.5, -24.0, .55)):
            w, z = curve(CAS, bx)
            a, b = Vector((bx, s * (w - .30), z + .16)), Vector((qx, s * 13.3, 2.30))
            k = a.lerp(b, (12.1 - w) / (13.3 - w)) * 1.0
            k.z = 2.24
            e = Vector(section(bx + (.7 if qx > bx else -.7))[3 if s > 0 else -4]) + Vector((0, s * .06, .05))
            line = [a, e] + [e.lerp(k, i / 14) - Vector((0, 0, sag * 4 * (i / 14) * (1 - i / 14))) for i in range(1, 14, 2)] + [k, b + (k - b).normalized() * .24]
            p.tube(line, .040, HAWSER, 6)
            for h in (0, .06):
                p.tube([(b.x + .235 * math.cos(q), b.y + .235 * math.sin(q), b.z - .03 + h * (1 + math.cos(q)) / 2) for q in (math.pi / 5 * i for i in range(10))], .038, HAWSER, 5, closed=True)
            for h in (.09, .20):
                p.tube([(bx + .36 * math.cos(q), a.y + .13 * math.sin(q), z + h) for q in (math.pi / 6 * i for i in range(12))], .042, HAWSER, 5, closed=True)
    gangway(p, (11.8, -12.9, 2.10), (11.8, -.75, 2.16), .42, 1.35)
    p.decal((11.8, -12.86, 2.62), (1, 0, 0), (0, 0, 1), .52, .52, "danger", off=.02)
    # name along the casing: follows the slope of its side
    for s in (1, -1):
        a, b = Vector(section(13.6)[1 if s > 0 else -2]), Vector(section(13.6)[2 if s > 0 else -3])
        mid = Vector(section(-6.0)[1 if s > 0 else -2]).lerp(Vector(section(-6.0)[2 if s > 0 else -3]), .40)
        up = (b - a).normalized()
        p.decal(mid, (-s, 0, 0), up, 5.4, .675, "cucumber", nu=2, off=.035)
