"""Flat-nosed heavy lorries: the eight-wheeled one with the rocket launcher (parked) and the six-wheeled one with the radar."""
from common import *
from fort_vehicle_kit import SEAM, rad


def cab(p, x0, x1, w, zb, zw, zt, number="n660"):
    """angular cab: nose leans back above the belt line, two divided panes, hatch, lamps in the bumper"""
    xn, xt = x1, x1 - .42                                       # nose at the belt, top of the windscreen
    p.box(x0, x1 - .10, -w + .04, w - .04, zb, zb + .05, DARK, .004)
    hl = [(.34, .53), (.80, .53), (.80, .90), (.34, .90)]
    for s in (1, -1):
        # side as an outline: under the belt upright, above it leaning
        out = [(x0, zb), (x1 - .16, zb), (x1, zb + .22), (x1, zw), (xt, zt), (x0, zt)]
        win = [(x0 + .62, zw + .02), (x1 - .16, zw + .02), (xt - .06, zt - .14), (x0 + .62, zt - .14)]
        y = s * w
        p.plate(out, "xz", min(y, y - s * .035), max(y, y - s * .035), OLIVE, .008, [win])
        q = [(a, y - s * .02, b) for a, b in win]
        p.panel(q if s < 0 else [q[1], q[0], q[3], q[2]], GLASS, 0)
        p.tube([(a, y + s * .004, b) for a, b in win], .012, RUBBER, 5, closed=True)
        dx0, dx1 = x0 + .54, x1 - .10
        for a, b, c, d in ((dx0, dx0, zb + .06, zt - .08), (dx1, dx1, zb + .25, zw), (dx0, dx1, zb + .06, zb + .06)):
            p.line([(a, y, c), (b, y, d)], .014)
        for a_, b_ in (((x1 - .012, zb + .22), (x1 - .012, zw)), ((x1 - .012, zw), (xt - .012, zt)), ((x0 + .012, zb), (x0 + .012, zt)), ((x0, zt - .012), (xt, zt - .012))):
            p.tube([(a_[0], y - s * .012, a_[1]), (b_[0], y - s * .012, b_[1])], .017, OLIVE, 8)              # corners of the pressed cab
        p.rivets([(x0 + .04, y, zb + .06), (x0 + .04, y, zt - .06)], .11)
        p.rivets([(x0 + .10, y, zt - .05), (xt - .10, y, zt - .05)], .11)
        for z in (zb + .30, zw - .12):
            p.lathe([(.018, -.08), (.020, -.075), (.020, -.028), (.016, -.025), (.016, .025), (.020, .028), (.020, .075), (.018, .08)], OLIVE, (dx1 + .015, y + s * .012, z), ALONG_Z, 12)
            p.box(dx1 - .15, dx1 + .01, min(y, y + s * .010), max(y, y + s * .010), z - .05, z + .05, OLIVE, .006, seg=2)
            p.bolts([(dx1 - .11, y + s * .010, z), (dx1 - .04, y + s * .010, z - .025), (dx1 - .04, y + s * .010, z + .025)], (0, s, 0), IRON, .009, .006)
            p.run((dx1 - .04, y, z - .05), (dx1 - .043, y, z - .26), .022)
        p.handle((dx0 + .08, y, zw - .22), (dx0 + .26, y, zw - .22), (0, s * .04, 0), BLACK, .011)
        p.handle((dx0 - .07, y, zb + .35), (dx0 - .07, y, zt - .35), (0, s * .055, 0), OLIVE, .013)
        p.box(x0 + .08, dx0 - .10, min(y, y + s * .012), max(y, y + s * .012), zb + .55, zb + .95, DARK, .004)
        for i in range(5):
            p.box(x0 + .10, dx0 - .12, y + s * .012 - .006, y + s * .012 + .010, zb + .59 + i * .07, zb + .62 + i * .07, OLIVE, .003)
        mirror_arm(p, (x1 - .10, y, zt - .42), (.22, s * .26, 0), .42, .20)
        p.decal((dx0 + .56, y, zb + .44), (-s, 0, 0), (0, 0, 1), .52, .52, "emblem", off=.005)
        for i in range(2):                                                                      # steps
            p.box(dx0 + .74, dx0 + 1.06, min(y, y + s * .10), max(y, y + s * .10), zb - .32 + i * .26, zb - .29 + i * .26, DARK, .004)
            for x in (dx0 + .75, dx0 + 1.05):
                p.box(x - .012, x + .012, min(y - s * .02, y + s * .02), max(y - s * .02, y + s * .02), zb - .32 + i * .26, zb + .02, DARK, 0)
        p.tube([(x1 + .02, s * (w - .06), zb + .1), (x1 + .04, s * (w - .02), zw + .35)], .008, BLACK, 5)
        p.ball((x1 + .04, s * (w - .02), zw + .36), .024, CREAM, seg=8)
    p.panel([(x0, w - .02, zb), (x0, -w + .02, zb), (x0, -w + .02, zt), (x0, w - .02, zt)], OLIVE, .035)
    # front: sheet with pressed ribs, grille, towing eyes; divided windscreen
    p.panel([(x1, -w + .01, zb + .22), (x1, w - .01, zb + .22), (x1, w - .01, zw), (x1, -w + .01, zw)], OLIVE, .035)
    p.panel([(x1 - .16, -w + .01, zb), (x1 - .16, w - .01, zb), (x1, w - .01, zb + .22), (x1, -w + .01, zb + .22)], OLIVE, .035)
    c = [Vector(q) for q in ((x1, -w + .01, zw), (x1, w - .01, zw), (xt, w - .01, zt), (xt, -w + .01, zt))]
    hs = [[(.05, .10), (.48, .10), (.48, .86), (.05, .86)], [(.52, .10), (.95, .10), (.95, .86), (.52, .86)]]
    p.panel(c, OLIVE, .04, hs, .01)
    n = (c[1] - c[0]).cross(c[3] - c[0]).normalized()
    f = lambda u, v, d=0.0: c[0].lerp(c[1], u).lerp(c[3].lerp(c[2], u), v) + n * d      # noqa: E731
    for h in hs:
        p.panel([f(*q, -.02) for q in h], GLASS, 0)
        p.tube([f(*q, .004) for q in h], .013, RUBBER, 5, closed=True)
        a = h[0][0]
        p.tube([f(a + .30, .08, .02), f(a + .10, .52, .02)], .007, BLACK, 4)
        p.tube([f(a + .19, .16, .022), f(a + .05, .74, .022)], .011, RUBBER, 4)
    zg = (zb + zw) / 2 + .10
    p.box(x1 - .01, x1 + .006, -.52, .52, zg - .24, zg + .22, GAP, 0)
    for i in range(7):
        z = zg - .22 + i * .07
        p.hull([(x1, -.53, z), (x1 + .035, -.53, z - .025), (x1 + .035, .53, z - .025), (x1, .53, z), (x1, -.53, z + .014), (x1 + .035, -.53, z - .011), (x1 + .035, .53, z - .011), (x1, .53, z + .014)], OLIVE.but(rough=1.0), .003)      # quite matt: a gleam on bars this thin flickers white and black
    for y in (-.55, .55):
        p.box(x1, x1 + .04, y - .025, y + .025, zg - .27, zg + .25, OLIVE, .006)
    p.decal((x1 + .037, 0, zg), (0, 1, 0), (0, 0, 1), .40, .40, "emblem", off=.004)
    p.decal((x1 + .001, w - .38, zw - .13), (0, 1, 0), (0, 0, 1), .56, .14, number, off=.004)
    for y in (-.35, 0, .35):
        p.box(x1, x1 + .012, y - .10, y + .10, zw - .12, zw - .06, OLIVE, .005)
    # bumper, lamps in recesses with bars
    p.box(x1 - .20, x1 + .16, -w, w, zb - .42, zb - .06, OLIVE, .025, seg=2)
    for s in (1, -1):
        y = s * (w - .30)
        p.box(x1 + .150, x1 + .164, y - .21, y + .21, zb - .37, zb - .11, DARK, .004)
        p.lamp((x1 + .165, y + s * .07, zb - .24), (1, 0, 0), .10, "head", BLACK, .012, .04, 16)
        p.lamp((x1 + .165, y - s * .12, zb - .24), (1, 0, 0), .05, "amber", BLACK, .010, .04, 12)
        for k in range(3):
            p.tube(bend([(x1 + .16, y - .20, zb - .33 + k * .09), (x1 + .215, y - .20, zb - .33 + k * .09), (x1 + .215, y + .20, zb - .33 + k * .09), (x1 + .16, y + .20, zb - .33 + k * .09)], .03, 2), .007, BLACK, 5, cap=False)
        p.tube(bend([(x1 + .15, s * .42, zb - .18), (x1 + .28, s * .42, zb - .18), (x1 + .28, s * .42, zb - .32), (x1 + .15, s * .42, zb - .32)], .05, 3), .022, RED, 8)
    p.decal((x1 + .161, 0, zb - .24), (0, 1, 0), (0, 0, 1), .56, .14, "stripe", off=.003)
    # roof with hatch, vents, two work lamps, aerials
    p.box(x0 - .02, xt + .06, -w - .015, w + .015, zt - .03, zt + .05, OLIVE, .03, seg=2)
    p.lathe([(.36, 0), (.36, .06), (.32, .09), (.31, .05), (0, .06)], OLIVE_IN, ((x0 + xt) / 2 - .1, -.45, zt + .05), ALONG_Z, 20)
    p.box((x0 + xt) / 2 - .3, (x0 + xt) / 2 + .25, .20, .85, zt + .05, zt + .14, OLIVE_IN, .02)
    for s in (1, -1):
        p.lamp((xt + .02, s * (w - .35), zt + .16), (1, 0, 0), .075, "white", BLACK, .012, .09, 14)
        p.tube([(xt - .02, s * (w - .35), zt + .05), (xt - .02, s * (w - .35), zt + .12)], .014, BLACK, 6)
        p.lathe([(.035, 0), (.03, .08), (.012, .10), (.010, .2)], BLACK, (x0 + .08, s * (w - .12), zt + .05), ALONG_Z, 8)
        p.tube([(x0 + .08, s * (w - .12), zt + .25), (x0 + .02, s * (w - .10), zt + 1.2), (x0 - .20, s * (w - .08), zt + 2.1)], [.007, .006, .003], BLACK, 5)
    # inside
    for y in (-w * .55, w * .55):
        seat(p, x0 + 1.05, y, zw - .32, .54, back=.70, fine=4)
    p.box(x1 - .55, x1 - .06, -w + .08, w - .08, zw - .35, zw - .02, DARK, .03)
    p.decal((x1 - .553, w * .55, zw - .16), (0, -1, 0), (0, 0, 1), .56, .21, "dash")
    steering(p, (x1 - .72, w * .55, zw - .02), .24, 35)


def deck_lock(p, x, y, sx, sy, z0, z1, look=OLIVE, s=1):
    """cupboard on the deck with a door that faces outwards (y * s)"""
    p.box(x - sx / 2, x + sx / 2, y - sy / 2, y + sy / 2, z0, z1, look, .014)
    o = y + s * sy / 2
    p.box(x - sx / 2 + .05, x + sx / 2 - .05, min(o, o + s * .012), max(o, o + s * .012), z0 + .05, z1 - .05, look, .006)
    for z in (z0 + .16, z1 - .16):
        p.lathe([(.014, -.05), (.014, .05)], IRON, (x - sx / 2 + .06, o + s * .014, z), ALONG_Z, 6)
    p.tube(bend([(x + sx / 2 - .12, o, (z0 + z1) / 2 - .06), (x + sx / 2 - .12, o + s * .04, (z0 + z1) / 2 - .06), (x + sx / 2 - .12, o + s * .04, (z0 + z1) / 2 + .06), (x + sx / 2 - .12, o, (z0 + z1) / 2 + .06)], .015, 2), .009, BLACK, 5)


def jack(p, x, s, y, z):
    """stabilizer: beam out of the frame, leg on a round foot, on a board"""
    p.box(x - .09, x + .09, min(s * .45, s * y), max(s * .45, s * y), z - .10, z + .08, OLIVE, .010)
    p.lathe([(.075, .0), (.075, .62)], OLIVE, (x, s * y, z - .36), ALONG_Z, 12)
    p.lathe([(.045, 0), (.045, .6)], STEEL, (x, s * y, .12), ALONG_Z, 10)
    p.lathe([(.21, 0), (.21, .03), (.08, .07), (.05, .12)], IRON, (x, s * y, .07), ALONG_Z, 14)
    p.box(x - .30, x + .30, s * y - .30, s * y + .30, .0, .07, WOODC, .008)


def rocket(p, m, cap=True):
    """4.5 m, cream with ochre bands; a red cover on the nose says that nobody is going anywhere"""
    was, p.m = p.m, p.m @ m
    r = .19
    body = L((.40, .385, .33), .6, chip=.75)
    ring = lambda x, k: (r * k, x)      # noqa: E731
    p.lathe([ring(-2.25, .62), ring(-2.25, .80), ring(-2.20, .92), ring(-2.05, 1), ring(-.62, 1)], body, rot=ALONG_X, sides=18)
    p.lathe([ring(-2.24, .60), ring(-2.02, .42), ring(-2.02, 0)], GAP, rot=ALONG_X, sides=14)
    p.lathe([ring(-.62, 1.006), ring(-.50, 1.006)], L(YELLOW.colour, .6, chip=.6), rot=ALONG_X, sides=18)
    p.lathe([ring(-.50, 1), ring(.95, 1)], body, rot=ALONG_X, sides=18)
    p.lathe([ring(.95, 1.006), ring(1.02, 1.006)], L(YELLOW.colour, .6, chip=.6), rot=ALONG_X, sides=18)
    nose = [(1.02, 1), (1.30, .985), (1.55, .91), (1.80, .76), (2.0, .56), (2.15, .34), (2.23, .15), (2.25, 0)]
    p.lathe([ring(x, k) for x, k in nose], OLIVE_IN, rot=ALONG_X, sides=18)
    if cap:
        p.lathe([ring(1.74, .86), ring(1.76, .90), ring(1.98, .70), ring(2.16, .42), ring(2.27, .14), ring(2.29, 0)], L((.42, .035, .020), .85, chip=0, mat="M_FortCanvas"), rot=ALONG_X, sides=16)
        p.tube([(1.75, 0, -.16), (1.72, .02, -.30), (1.75, .0, -.44)], .012, L((.42, .035, .020), .9, chip=0), 4, flat=.3)
    for x in (-1.30, .28):
        p.lathe([ring(x - .012, 1.0), ring(x - .010, 1.02), ring(x + .010, 1.02), ring(x + .012, 1.0)], IRON, rot=ALONG_X, sides=18)
    for a in (45, 135, 225, 315):
        for root, tip, sp, x in ((.62, .28, .24, -2.16), (.40, .14, .17, .55)):
            c = [(x, r * .97), (x + root, r * .97), (x + root * .42 + tip * .3, r + sp), (x, r + sp)]
            was2 = p.m
            p.m = p.m @ RX(a)
            p.plate(c, "xz", -.009, .009, OLIVE_IN, .006 if x < 0 else 0)
            p.box(x + .02, x + root - .02, -.022, .022, r * .96, r * 1.10, body, 0)
            p.m = was2
    p.m = was


PIVOT_TABLE, PIVOT_ARM = (-2.4, 0, 1.43), (-3.75, 0, 2.60)        # FortLaunchers.cpp has the same numbers
PARKED = 18                                                      # degrees the arm stands up
RAILS = (-1.26, -.42, .42, 1.26)


def launcher(p, wreck=False):
    """the lorry; turntable, arm, rockets and washing are parts of their own, modelled where they are parked (vehicles.py: PIVOT)"""
    # wheels stand on the ground, carried by a deep frame
    frame(p, -5.25, 5.0, .46, .92, 1.24, (-5.0, -3.9, -2.4, -.9, .2, 1.3, 2.8, 4.3), t=.05)
    for x in (3.55, 2.05, -1.65, -3.15):
        axle(p, x, .62, .95, .085)
        for s in (1, -1):
            if not wreck:
                wheel(p, (x, s * 1.16, .62), .62, .42, .31, OLIVE_IN, 20, s, 10, 24, slim=True)
            p.tube([(x + .30, s * .52, 1.15), (x + .06, s * .80, .66)], .04, BLACK, 8)
    p.tube([(-3.1, 0, .72), (3.5, 0, .72)], .05, IRON, 8)
    if not wreck:
        contact(p, [(x, s * 1.16, .72, .42, .80) for x in (3.55, 2.05, -1.65, -3.15) for s in (1, -1)] + [(0, 0, 5.2, 1.45, .50)])
    for s in () if wreck else (1, -1):
        for x, d in ((-3.86, 1), (-2.54, -1), (-.94, -1)):
            chock(p, x, s * 1.16, d)
    cab(p, 3.10, 5.18, 1.45, 1.06, 2.02, 2.86, "n660")
    # wheel arches as flat boxes over the pairs, deck
    for s in (1, -1):
        for x0, x1 in ((1.32, 2.78), (-3.90, -.90)):
            p.box(x0, x1, s * 1.20 - .27, s * 1.20 + .27, 1.33, 1.38, OLIVE, .010)
            for x, d in ((x0, -1), (x1, 1)):
                p.hull([(x, s * .94, 1.33), (x + d * .20, s * .94, 1.04), (x + d * .20, s * 1.47, 1.04), (x, s * 1.47, 1.33), (x, s * .94, 1.38), (x + d * .24, s * .94, 1.05), (x + d * .24, s * 1.47, 1.05), (x, s * 1.47, 1.38)], OLIVE, .006)
        # tank and lockers between the axles
        p.lathe([(.27, -.52), (.31, -.49), (.31, .49), (.27, .52)], OLIVE, (.20, s * 1.08, .92), ALONG_X, 18)
        for x in (-.12, .52):
            p.lathe([(.318, -.025), (.325, 0), (.318, .025)], IRON, (x, s * 1.08, .92), ALONG_X, 18)
        p.lathe([(.055, 0), (.055, .05), (0, .055)], IRON, (.20, s * 1.24, 1.19), RX(-40 * s + 90), 10)
        if not wreck:
            jack(p, -4.72, s, 1.32, 1.05)
            jack(p, .95, s, 1.34, 1.02)
        for x in (-5.31,):
            p.lamp((x, s * 1.22, 1.14), (-1, 0, 0), .065, "tail", BLACK, sides=12)
            p.lamp((x, s * 1.05, 1.14), (-1, 0, 0), .05, "amber", BLACK, sides=12)
    p.box(-5.28, 1.25, -1.44, 1.44, 1.36, 1.43, OLIVE, .012)
    p.box(1.25, 2.95, -1.30, 1.30, 1.36, 1.43, OLIVE, .010)
    p.box(-5.31, -5.25, -1.44, 1.44, .98, 1.43, OLIVE, .012)
    p.decal((-5.312, 0, 1.30), (0, -1, 0), (0, 0, 1), 1.5, .15, "stripe", off=.003)
    p.decal((-5.312, -.55, 1.12), (0, -1, 0), (0, 0, 1), .44, .11, "plate2", off=.003)
    p.box(-5.48, -5.30, -.12, .12, 1.0, 1.14, IRON, .02)
    for i in range(13):                                                                          # ribs against slipping
        x = -5.05 + i * .5
        if abs(x + 2.4) > .95:
            p.box(x - .012, x + .012, -1.36, 1.36, 1.43, 1.442, OLIVE, 0)
    # generator house behind the cab: louvred doors, exhaust, spare wheel, cable drum
    p.box(1.55, 2.92, -1.28, 1.28, 1.43, 2.52, OLIVE, .03, seg=2)
    p.box(1.50, 2.97, -1.33, 1.33, 2.50, 2.57, OLIVE, .02)
    for s in (1, -1):
        for i in range(2):
            x = 1.90 + i * .66
            p.box(x - .28, x + .28, min(s * 1.28, s * 1.295), max(s * 1.28, s * 1.295), 1.52, 2.42, OLIVE, .008)
            for k in range(8):
                z = 1.86 + k * .062
                p.hull([(x - .22, s * 1.295, z), (x + .22, s * 1.295, z), (x + .22, s * 1.32, z), (x - .22, s * 1.32, z), (x - .22, s * 1.295, z + .035), (x + .22, s * 1.295, z + .035), (x + .22, s * 1.298, z + .035), (x - .22, s * 1.298, z + .035)], OLIVE, 0)
            p.handle((x + .14, s * 1.295, 1.68), (x + .24, s * 1.295, 1.68), (0, s * .03, 0), BLACK, .008)
        p.decal((1.90, s * 1.297, 1.68), (-s, 0, 0), (0, 0, 1), .22, .22, "danger", off=.004)
    p.lathe([(.06, 0), (.06, .30), (.09, .30), (.09, .62), (.06, .62), (.05, .75)], RUST, (2.60, .95, 2.55), ALONG_Z, 12)
    net(p, (1.75, -1.0, 2.70), (1.75, .75, 2.70), .13, CANVAS_G, 8, 4)
    net(p, (2.08, -1.05, 2.69), (2.08, .60, 2.69), .11, CANVAS, 11, 3)
    # operator's box at the side with an open lid and the panel
    p.box(.62, 1.30, .72, 1.40, 1.43, 2.12, OLIVE, .014)
    p.decal((.96, 1.401, 1.80), (-1, 0, 0), (0, 0, 1), .58, .29, "panel", off=.004)
    p.panel([(1.28, 1.41, 2.12), (.64, 1.41, 2.12), (.64, 1.72, 2.36), (1.28, 1.72, 2.36)], OLIVE, .02)
    for x in (.66, 1.26):
        p.tube([(x, 1.41, 1.92), (x, 1.66, 2.31)], .009, IRON, 5)
    p.lathe([(.24, -.20), (.24, -.17), (.10, -.17), (.10, .17), (.24, .17), (.24, .20)], OLIVE_IN, (.95, -1.02, 1.69), sides=16)
    p.lathe([(.20, -.165), (.205, 0), (.20, .165)], RUBBER, (.95, -1.02, 1.69), sides=16)
    for s in (1, -1):                                           # hoses from the turntable: they leave it at a box beside the ring
        p.tube([(-1.40, s * .47, 1.46), (-1.0, s * .40, 1.46), (1.55, s * .40, 1.46)], .022, RUBBER, 6)
        p.box(-1.46, -1.32, s * .47 - .07, s * .47 + .07, 1.43, 1.51, OLIVE_IN, .008)
    ammo(p, (-4.9, .9, 1.43), RZ(20))
    ammo(p, (-4.9, .55, 1.43), RZ(-8))
    crate(p, T((-4.75, -.85, 1.43)) @ RZ(5), .62, .85, .42)
    for s in (1, -1):
        p.decal((-4.6, s * 1.441, 1.395), (-s, 0, 0), (0, 0, 1), .48, .06, "rocket", off=.003)


def launcher_table(p):
    # ring with bolts, two cheeks, electric drives, seat of the gunner turned into a flower box
    c = (-2.4, 0, 1.43)
    p.lathe([(.98, 0), (.98, .06), (.90, .07), (.90, .15), (.84, .17), (0, .17)], OLIVE, c, ALONG_Z, 28)
    p.bolts([(c[0] + .94 * math.cos(a), .94 * math.sin(a), 1.49) for a in (i * math.pi / 8 for i in range(16))], (0, 0, 1), IRON, .018, .018)
    for s in (1, -1):
        out = [(-3.95, 1.62), (-1.75, 1.62), (-1.75, 1.86), (-2.55, 2.10), (-3.45, 2.76), (-3.95, 2.76), (-4.02, 2.45)]
        p.plate(out, "xz", min(s * .42, s * .50), max(s * .42, s * .50), OLIVE, .010, [[(-3.55, 1.80), (-2.60, 1.80), (-2.70, 1.98), (-3.45, 2.36)]])
        p.lathe([(.17, .0), (.17, .05), (.12, .07), (.12, .10), (0, .11)], IRON, (-3.75, s * .50, 2.60), RZ(0 if s > 0 else 180), 16)
        p.box(-2.55, -1.85, s * .68 - .15, s * .68 + .15, 1.62, 2.02, OLIVE_IN, .02)
        p.lathe([(.11, -.22), (.13, -.20), (.13, .20), (.11, .22)], DARK, (-2.2, s * .68, 2.13), ALONG_X, 14)
        p.tube(bend([(-1.86, s * .68, 1.80), (-1.55, s * .66, 1.80), (-1.50, s * .55, 1.53), (-1.55, s * .48, 1.52)], .06, 3), .022, RUBBER, 6)
    p.box(-3.95, -1.80, -.50, .50, 1.60, 1.66, OLIVE, .010)
    p.box(-3.55, -3.05, -.16, .16, 1.66, 1.88, OLIVE_IN, .015)                                    # drive that turns the toothed quadrant of the arm


def launcher_arm(p, up=PARKED):
    # box girder with four rails; it turns about the origin of its own frame
    was, p.m = p.m, p.m @ T(PIVOT_ARM) @ RY(-up)
    teeth = [(r * math.cos(rad(a)), r * math.sin(rad(a))) for i in range(29) for a, r in ((-172 + i * 3.2, .70), (-172 + i * 3.2 + 1.6, .74))]
    p.plate([(0, 0)] + teeth, "xz", -.05, .05, IRON, 0)
    for s in (1, -1):
        p.box(-1.0, 3.10, s * .33 - .05, s * .33 + .05, -.12, .14, OLIVE, .010)
        for i in range(6):
            x = -.75 + i * .68
            p.tube([(x, s * .30, -.02), (x + .34, -s * .30, -.02)], .028, OLIVE, 6)
    for x in (-.78, .55, 1.85, 2.92):
        p.box(x - .07, x + .07, -1.42, 1.42, .06, .20, OLIVE, .012)
    for x in (-.78, 2.92):
        for s in (1, -1):
            p.tube([(x, s * .36, -.08), (x, s * 1.30, .06)], .03, OLIVE, 8)
    p.lathe([(.10, -.62), (.10, .62)], IRON, sides=14)
    for y in RAILS:
        p.box(-.95, 3.10, y - .055, y + .055, .20, .25, OLIVE, .008)
        p.box(-.95, 3.10, y - .10, y + .10, .25, .275, STEEL.but(colour=(.24, .235, .22)), .004)
        for x in (-.35, 1.25):
            p.box(x - .10, x + .10, y - .045, y + .045, .275, .43, IRON, .010)
        p.box(-1.02, -.92, y - .13, y + .13, .16, .42, OLIVE, .010)
        p.tube(bend([(-1.02, y + .06, .28), (-1.25, y + .06, .28), (-1.30, y, .55), (-1.12, y, .60)], .08, 3), .016, RUBBER, 5)
    for s in (1, -1):
        p.decal((1.1, s * .381, .01), (-s, 0, 0), (0, 0, 1), 1.2, .15, "rocket", off=.004)
    p.m = was


def launcher_rocket(p):
    """one of the four on the rails"""
    rocket(p, T(PIVOT_ARM) @ RY(-PARKED) @ T((1.15, RAILS[2], .60)))


def launcher_wash(p):
    """washing of the crew on a line; taken in before the arm turns"""
    p.tube([(-1.35, -1.30, 1.43), (-1.35, -1.30, 2.25)], .018, OLIVE_IN, 6)
    p.tube([(1.50, -1.20, 2.40), (.2, -1.27, 2.20), (-1.35, -1.30, 2.24)], .005, ROPE, 4)
    for i, (w_, h_, col) in enumerate(((.42, .55, (.50, .46, .38)), (.30, .62, (.12, .14, .20)), (.44, .50, (.42, .05, .03)), (.20, .34, (.50, .46, .38)), (.20, .34, (.50, .46, .38)))):
        x = .85 - i * .50
        y = -1.235 - .05 * (.95 - x) / 2.2
        zt = 2.275 - .06 * math.sin(math.pi * (1.5 - x) / 2.85) + .02 * (x > .5)
        rows = [[(x + w_ * (k / 5 - .5), y + .018 * math.sin(k * 1.7 + j * .6 + i), zt - h_ * j / 4) for k in range(6)] for j in range(5)]
        p.sheet(rows, L(col, .95, chip=0, mat="M_FortCanvas"), .004)


def soot(co, look):
    """burnt in the middle, camouflage left at the nose; blotches of ash and rust"""
    n = .5 + .25 * (math.sin(co.x * 2.3 + co.y * 1.7) + math.sin(co.z * 3.1 - co.y * 2.6 + co.x * .9))
    k = max(0.0, min(1.0, 1.42 - (co.x + 1.2) / 5.4 + .7 * (n - .5)))
    ash = max(0.0, math.sin(co.x * 5.1 + co.z * 4.3) * math.sin(co.y * 4.7 - co.x * 2.2) - .55) * 1.6
    c = [.014 + .13 * ash + (.05 if n > .8 else 0), .012 + .12 * ash + (.016 if n > .8 else 0), .011 + .11 * ash]
    return (*(a * (1 - k) + b * k for a, b in zip(look.colour, c)), look.chip * (1 - k))


def launcher_wreck(p):
    """disabled: burnt out on flat tyres, the arm broken, a door off its hinge, and a white cloth: nobody was hurt and nobody wants any more"""
    p.tint = soot
    # flat tyres: the lower part pressed wide; one wheel has come off
    for i, x in enumerate((3.55, 2.05, -1.65, -3.15)):
        for s in (1, -1):
            if (i, s) == (3, 1):
                continue
            c = Vector((x, s * 1.16, .40))

            def flat(q, c=c):
                k = max(0.0, (c.z - .02 - q.z) / .60)
                return Vector((c.x + (q.x - c.x) * (1 + .25 * k), c.y + (q.y - c.y) * (1 + .75 * k), max(q.z, .015 + .02 * k)))
            p.warp = flat
            wheel(p, tuple(c), .62, .42, .31, OLIVE_IN, 0, s, 10, 24, slim=True)
    p.warp = None
    was, p.m = p.m, T((-4.6, 3.3, .24)) @ RZ(25) @ RX(83)
    wheel(p, (0, 0, 0), .62, .42, .31, OLIVE_IN, 0, 1, 10, 24, slim=True)
    # the lorry hangs to the side of the missing wheel
    p.m = T((0, 0, -.25)) @ RX(-3.5) @ RY(-2.0)
    launcher(p, True)
    # door: a black hole and what is left of it on one hinge
    p.tint = None
    p.plate([(3.68, 1.14), (4.98, 1.14), (4.98, 2.02), (4.66, 2.72), (3.68, 2.72)], "xz", 1.452, 1.462, SEAM.but(colour=(.004, .004, .004)), 0)
    p.tint = soot
    hang = p.m
    p.m = hang @ T((5.00, 1.50, 1.42)) @ RZ(-58) @ RY(-24)
    p.plate([(0, -.20), (0, .60), (-.42, 1.38), (-1.34, 1.38), (-1.34, -.32), (-.18, -.32)], "xz", 0, .045, OLIVE, .008, [[(-.10, .62), (-.48, 1.26), (-1.24, 1.26), (-1.24, .62)]])
    p.decal((-.72, .046, .16), (-1, 0, 0), (0, 0, 1), .52, .52, "emblem", off=.005)
    # turntable half turned, the arm broken over the side
    p.m = hang @ T(PIVOT_TABLE) @ RZ(38) @ T([-q for q in PIVOT_TABLE])
    launcher_table(p)
    f = p.m @ T(PIVOT_ARM)
    fi = f.inverted()

    def broken(q):
        v = fi @ q
        up, x = 46, v.x
        if x > 1.25:                                                    # behind the kink every rail goes its own way
            side = v.y
            a = rad(min(1.0, (x - 1.25) / .40) * (92 + 14 * math.sin(side * 2.1)))
            d = x - 1.25
            v = Vector((1.25 + d * math.cos(a) + v.z * math.sin(a), v.y * (1 + .10 * d) + .12 * d, v.z * math.cos(a) - d * math.sin(a)))
        return f @ (RY(-up) @ v)
    p.warp, p.fine = broken, .40
    launcher_arm(p, 0)
    p.warp, p.fine = None, 0.0
    # white cloth on a pole out of the hatch: big enough to be seen from the air
    p.m, p.tint = hang, None
    foot, top = Vector((3.95, -.45, 1.9)), Vector((3.70, -.75, 6.9))
    p.tube([foot, top], .035, L((.30, .20, .10), .85, chip=0), 8)
    d = (top - foot).normalized()
    rows = [[top - d * (.12 + 1.75 * j / 6) + Vector((-.10 * j / 6, 0, 0)) + Vector((-.93, -.35, -.10)).normalized() * 2.6 * k / 9 + Vector((.35, -.93, 0)) * (.20 * math.sin(k * 1.15 + j * .35) * min(1, k / 3)) - Vector((0, 0, .05 * (k / 3) ** 2)) for k in range(10)] for j in range(7)]
    p.sheet(rows, L((.80, .79, .75), .95, chip=0, mat="M_FortCanvas"), .012)
    p.m = was
    contact(p, [(-1.2, .2, 6.6, 5.6, .85), (-2.4, 1.0, 4.0, 3.6, .75), (1.5, -.6, 4.6, 3.0, .60)])
    for i in range(16):                                                # bits lying about
        a, r = i * 2.4, 3.0 + (i * 37 % 11) * .25
        p.tint = soot
        p.cbox((-1.6 + r * math.cos(a), r * math.sin(a) * .95, .05), (.18 + .05 * (i % 5), .10 + .04 * (i % 3), .05), IRON, .006, RZ(i * 47) @ RX(8))
    p.tint = None


RED_, CREAM_ = L((.55, .030, .016), .5, chip=.5), L((.72, .66, .50), .5, chip=.5)
ORANGE_, WHITE_, BLUE_ = L((.75, .20, .015), .45, chip=.3), L((.72, .73, .74), .4, chip=.3), L((.03, .10, .30), .45, chip=.3)


def fly_rocket(p):
    """in flight: twice as fat as on the rail, checked in red and cream, to be seen from far away; made up"""
    r = .42
    ring = lambda x, k: (r * k, x)      # noqa: E731
    q = lambda c, n: RED_ if (math.floor(math.atan2(c.z, c.y) / math.pi * 2) + math.floor((c.x + 1.55) / .5)) % 2 else CREAM_      # noqa: E731
    p.lathe([ring(-2.3, .62), ring(-2.3, .82), ring(-2.1, .98), ring(-1.55, 1)], RED_, rot=ALONG_X, sides=20)
    p.lathe([ring(-2.28, .60), ring(-1.95, .40), ring(-1.95, 0)], GAP, rot=ALONG_X, sides=14)
    p.lathe([ring(-1.55 + i * .25, 1) for i in range(11)], q, rot=ALONG_X, sides=20, caps=False)
    p.lathe([ring(.95, 1.02), ring(1.10, 1.02)], L(YELLOW.colour, .5, chip=.4), rot=ALONG_X, sides=20)
    p.lathe([ring(1.10, 1), ring(1.45, .95), ring(1.80, .80), ring(2.10, .56), ring(2.32, .28), ring(2.42, 0)], RED_, rot=ALONG_X, sides=20)
    for a in (45, 135, 225, 315):
        was, p.m = p.m, p.m @ RX(a)
        p.plate([(-2.35, r * .95), (-1.20, r * .95), (-1.95, r + .55), (-2.50, r + .55)], "xz", -.022, .022, RED_, .008)
        p.plate([(.25, r * .95), (.85, r * .95), (.40, r + .28), (.15, r + .28)], "xz", -.016, .016, L(YELLOW.colour, .5, chip=.4), .006)
        p.m = was


def jet_missile(p):
    """the player's: white with orange fins and a blue nose"""
    r = .10
    ring = lambda x, k: (r * k, x)      # noqa: E731
    p.lathe([ring(-1.40, .70), ring(-1.40, .85), ring(-1.34, 1), ring(-.95, 1)], WHITE_, rot=ALONG_X, sides=14)
    p.lathe([ring(-1.39, .66), ring(-1.25, .45), ring(-1.25, 0)], GAP, rot=ALONG_X, sides=10)
    for x0, x1, c in ((-.95, -.75, ORANGE_), (-.75, .55, WHITE_), (.55, .70, ORANGE_), (.70, .95, WHITE_)):
        p.lathe([ring(x0, 1), ring(x1, 1)], c, rot=ALONG_X, sides=14, caps=False)
    p.lathe([ring(.95, 1), ring(1.12, .90), ring(1.28, .66), ring(1.38, .36), ring(1.42, 0)], BLUE_, rot=ALONG_X, sides=14)
    for a in (45, 135, 225, 315):
        was, p.m = p.m, p.m @ RX(a)
        p.plate([(-1.38, r * .9), (-.95, r * .9), (-1.18, r + .15), (-1.42, r + .15)], "xz", -.008, .008, ORANGE_, 0)
        p.plate([(.36, r * .9), (.62, r * .9), (.46, r + .10), (.34, r + .10)], "xz", -.006, .006, ORANGE_, 0)
        p.m = was


def jet_rail(p):
    """pylon with two rails for them, hangs from the origin (skin of the wing); one half of it alone carries one"""
    grey = L((.36, .38, .40), .5, chip=.4)
    p.hull([(-1.05, -.030, -.44), (.55, -.030, -.44), (.55, .030, -.44), (-1.05, .030, -.44), (-1.15, -.045, .06), (.95, -.045, .06), (.95, .045, .06), (-1.15, .045, .06)], grey, .012)
    p.box(-.90, .45, -.22, .22, -.47, -.41, grey, .012)
    for s in (1, -1):
        p.box(-1.05, .75, s * .20 - .035, s * .20 + .035, -.52, -.46, WHITE_, .008)


def flare(p):
    """burning canister, thrown out by the dozen"""
    p.lathe([(.05, -.22), (.075, -.20), (.075, .12), (.05, .16), (0, .17)], L((.9, .62, .20), .6, chip=0), rot=ALONG_X, sides=8)
    p.lathe([(.078, -.10), (.078, -.02)], RED_, rot=ALONG_X, sides=8, caps=False)


def in_use(p):
    """what stands round a radar that works: generator with its cable, drum, earth spike, the watch's table with a chair, a parasol and a thermos"""
    g = T((-1.9, 3.1, 0)) @ RZ(12)                                                                # generator on skids
    was, p.m = p.m, g
    for y in (-.28, .28):
        p.box(-.62, .62, y - .03, y + .03, 0, .09, IRON, .01)
    p.box(-.56, .56, -.33, .33, .09, .74, OLIVE, .035, seg=2)
    p.box(-.58, .58, -.35, .35, .735, .775, OLIVE, .012)
    p.box(-.44, .10, -.345, -.325, .24, .62, GAP, 0)
    for i in range(7):
        p.box(-.44, .10, -.358, -.330, .25 + i * .052, .278 + i * .052, OLIVE_IN, .003)
    p.box(.20, .48, -.350, -.328, .36, .64, BLACK, .008)
    for i in range(3):
        p.lathe([(.026, 0), (.026, .02), (.018, .03), (0, .03)], (RED, YELLOW, STEEL)[i], (.27 + i * .07, -.350, .55), RZ(180), 10)
    p.lathe([(.034, 0), (.034, .02), (0, .024)], IRON, (.27, -.350, .43), RZ(180), 10)
    p.tube(bend([(-.40, .2, .77), (-.40, .2, 1.02), (-.55, .2, 1.10)], .05, 3), .032, RUST, 8)
    p.handle((-.25, 0, .775), (.25, 0, .775), (0, 0, .08), BLACK, .012)
    p.m = was
    contact(p, [(-1.9, 3.1, .85, .60, .65), (1.75, 3.2, .60, .55, .45)])
    for d, q in ((0, ((-1.62, 2.72, .42), (-1.5, 2.3, .03), (-.9, 2.15, .02), (-.55, 1.75, .02), (.1, 1.72, .02), (.32, 1.45, .06), (.30, 1.25, 1.42))), (.07, ((-1.60, 2.74, .42), (-1.38, 2.42, .03), (-.8, 2.30, .02), (-.35, 1.95, .02), (.2, 1.80, .02), (.40, 1.5, .06), (.40, 1.25, 1.42)))):
        p.tube(bend(q, .16, 4), .017, RUBBER, 5)
    p.m = T((-.45, 2.75, .27)) @ RZ(25)                                                            # drum with the rest of the cable
    for y in (-.17, .17):
        p.lathe([(.27, -.012), (.27, .012)], WOODC, (0, y, 0), sides=18)
    p.lathe([(.19, -.16), (.20, -.08), (.185, 0), (.20, .08), (.19, .16)], RUBBER, sides=16)
    p.m = was
    for y in (.0, .24):
        jerrycan(p, T((-2.75, 2.75 + y, 0)) @ RZ(8))
    p.tube([(-1.05, 1.62, .32), (-1.05, 1.62, -.05)], .014, BRASS, 6)                              # earth
    p.tube(bend([(-1.05, 1.62, .27), (-1.0, 1.45, .10), (-.92, 1.24, .90)], .08, 3), .007, YELLOW, 4)
    # the watch
    p.m = T((1.75, 3.2, 0)) @ RZ(-18)
    p.box(-.45, .45, -.30, .30, .70, .725, L((.115, .12, .060), .7, chip=.5), .006)
    for x in (-.36, .36):
        for y in (-1, 1):
            p.tube([(x, y * .25, .70), (x, -y * .25, 0)], .014, STEEL, 6)
    p.lathe([(.045, 0), (.045, .22), (.030, .245), (.036, .25), (.036, .30), (0, .305)], RED, (.25, .10, .725), ALONG_Z, 12)
    p.lathe([(.035, 0), (.040, .09), (.036, .09), (.032, .01), (0, .01)], CREAM, (.05, .05, .725), ALONG_Z, 10)
    p.box(-.32, -.06, -.18, .08, .725, .737, CREAM, 0)
    p.box(-.33, -.12, .10, .24, .725, .86, BLACK, .012)                                            # field telephone
    p.tube([(-.34, .17, .885), (-.11, .17, .885)], .020, BLACK, 7)
    p.m = T((1.55, 3.95, 0)) @ RZ(80)
    for s in (1, -1):
        p.tube([(-.24, s * .24, 0), (.24, s * .24, .46)], .013, STEEL, 6)
        p.tube([(.24, s * .24, 0), (-.20, s * .24, .46), (-.30, s * .24, .95)], .013, STEEL, 6)
    cl = L((.30, .22, .10), .9, chip=0, mat="M_FortCanvas")
    p.sheet([[(-.20 + .44 * t, y, .455 - .05 * math.sin(math.pi * t)) for y in (-.24, 0, .24)] for t in (0, .33, .66, 1)], cl, .006)
    p.sheet([[(-.235 - .055 * t, y, .62 + .30 * t) for y in (-.24, 0, .24)] for t in (0, .5, 1)], cl, .006)
    p.m = T((2.45, 3.75, 0)) @ RX(5)
    p.tube([(0, 0, 0), (0, 0, 2.35)], .020, WOODC, 7)
    p.lathe([(.24, 0), (.25, .05), (.06, .09), (.04, .18)], IRON, rot=ALONG_Z, sides=14)
    for i in range(12):
        a, b = 2 * math.pi * i / 12, 2 * math.pi * (i + 1) / 12
        f = lambda aa, r, zz: (r * math.cos(aa), r * math.sin(aa), zz)      # noqa: E731
        bm = K.bmesh.new()
        v = [bm.verts.new(q) for q in (f(a, 1.12, 1.92), f(b, 1.12, 1.92), f(b, .56, 2.22), f(a, .56, 2.22), (0, 0, 2.37), f(a, 1.13, 1.80), f(b, 1.13, 1.80))]
        for q in ((0, 1, 2, 3), (3, 2, 4), (5, 6, 1, 0)):
            bm.faces.new([v[k] for k in q])
        p.add(bm, CANVAS_G if i % 2 else L((.34, .27, .15), .9, chip=0, mat="M_FortCanvas"), recalc=False)
    p.m = was


def radar_body(p):
    frame(p, -3.85, 3.7, .44, .82, 1.08, (-3.6, -2.7, -1.3, 0, 1.2, 2.6, 3.4))
    for x in (2.6, -1.3, -2.7):
        axle(p, x, .56, .9)
        for s in (1, -1):
            wheel(p, (x, s * 1.05, .56), .56, .36, .29, OLIVE_IN, 20, s, 10, 24, slim=True)
    p.tube([(-2.6, 0, .66), (2.4, 0, .66)], .045, IRON, 8)
    contact(p, [(x, s * 1.05, .66, .36, .80) for x in (2.6, -1.3, -2.7) for s in (1, -1)] + [(-.10, 0, 3.8, 1.22, .50)])
    for s in (1, -1):
        for x, d in ((-3.34, 1), (-.66, -1)):
            chock(p, x, s * 1.05, d)
    in_use(p)
    cab(p, 1.92, 3.72, 1.22, .98, 1.82, 2.62, "n102")
    p.box(-3.88, 1.80, -1.22, 1.22, 1.20, 1.28, OLIVE, .012)
    p.box(-3.92, -3.86, -1.22, 1.22, .86, 1.28, OLIVE, .010)
    p.decal((-3.922, 0, 1.17), (0, -1, 0), (0, 0, 1), 1.3, .13, "stripe", off=.003)
    for s in (1, -1):
        for x0, x1 in ((-3.45, -.55),):
            p.box(x0, x1, s * 1.05 - .19, s * 1.05 + .19, 1.15, 1.20, OLIVE, .010)
        for x, d in ((-3.45, -1), (-.55, 1), ):
            p.hull([(x, s * .86, 1.15), (x + d * .15, s * .86, .84), (x + d * .15, s * 1.23, .84), (x, s * 1.23, 1.15), (x, s * .86, 1.20), (x + d * .19, s * .86, .85), (x + d * .19, s * 1.23, .85), (x, s * 1.23, 1.20)], OLIVE, .006)
        jack(p, -3.72, s, 1.28, .94)
        jack(p, 1.45, s, 1.30, .92)
        p.lamp((-3.925, s * 1.08, .99), (-1, 0, 0), .055, "tail", BLACK, sides=12)
        p.lamp((-3.925, s * .92, .99), (-1, 0, 0), .045, "amber", BLACK, sides=12)
        deck_lock(p, .25, s * 1.02, .95, .34, .62, 1.12, OLIVE, s)
    # shelter: ribbed walls, door with steps, window shutters, air conditioner, ladder
    x0, x1, w, z0, z1 = -.92, 1.70, 1.20, 1.28, 3.12
    p.box(x0, x1, -w, w, z0, z1, OLIVE, .035, seg=2, cuts=.9)
    for s in (1, -1):
        for i in range(7):
            x = x0 + .20 + i * .37
            if s > 0 or not .3 < x < 1.3:
                p.box(x - .035, x + .035, min(s * w, s * (w + .022)), max(s * w, s * (w + .022)), z0 + .12, z1 - .12, OLIVE, .008)
        p.box(x0, x1, min(s * w, s * (w + .03)), max(s * w, s * (w + .03)), z1 - .09, z1 - .03, OLIVE, .010)
    y = -w
    p.box(.40, 1.20, y - .035, y, z0 + .10, z1 - .22, OLIVE, .012)
    p.box(.55, 1.05, y - .041, y - .03, 2.35, 2.70, GAP, 0)                                         # dark behind the glass: no fifth material
    p.panel([(.55, y - .045, 2.35), (1.05, y - .045, 2.35), (1.05, y - .045, 2.70), (.55, y - .045, 2.70)], GLASS, 0)
    p.tube([(.52, y - .045, 2.32), (1.08, y - .045, 2.32), (1.08, y - .045, 2.73), (.52, y - .045, 2.73)], .012, RUBBER, 5, closed=True)
    p.tube(bend([(.48, y - .03, 2.0), (.48, y - .08, 2.0), (.48, y - .08, 2.22), (.48, y - .03, 2.22)], .02, 2), .010, BLACK, 5)
    p.ladder((.80, y - .50, .22), (.80, y - .06, 1.30), .55, 4, OLIVE_IN)
    p.decal((.80, y - .038, 1.80), (1, 0, 0), (0, 0, 1), .30, .30, "danger", off=.004)
    p.decal((-.30, w + .023, 2.35), (-1, 0, 0), (0, 0, 1), .85, .85, "emblem", off=.004)
    p.decal((1.0, w + .023, 2.35), (-1, 0, 0), (0, 0, 1), 1.05, .262, "n102", off=.004)
    for x in (.95,):
        p.box(x - .35, x + .35, w, w + .28, 1.62, 2.08, OLIVE_IN, .02)
        p.box(x - .30, x + .30, w + .27, w + .285, 1.67, 2.03, GAP, 0)
        for k in range(6):
            p.box(x - .30, x + .30, w + .275, w + .295, 1.68 + k * .06, 1.705 + k * .06, OLIVE_IN, .002)
    p.lathe([(.22, 0), (.22, .10), (.25, .11), (.16, .20), (0, .22)], OLIVE_IN, (1.2, .6, z1), ALONG_Z, 16)
    p.lathe([(.12, 0), (.12, .24), (.18, .25), (.18, .30), (0, .34)], OLIVE_IN, (1.25, -.7, z1), ALONG_Z, 12)
    net(p, (-.55, -.95, z1 + .12), (-.55, .95, z1 + .12), .12, CANVAS_G, 21, 4)
    p.rail([(x0 + .06, -w + .06, z1), (x0 + .06, w - .06, z1), (x1 - .06, w - .06, z1)], .28, OLIVE_IN, 1.0, .014, 1)
    # mast: pedestal with ribs, motor, cable, work platform
    c = (-2.3, 0)
    p.lathe([(.62, 0), (.62, .07), (.46, .10), (.34, .30), (.30, .60), (.30, 1.45), (.40, 1.52), (.44, 1.56), (.44, 1.72), (.36, 1.76), (0, 1.76)], OLIVE, (*c, 1.28), ALONG_Z, 24)
    for i in range(8):
        a = i * math.pi / 4 + .2
        p.hull([(c[0] + r * math.cos(a) - .012 * math.sin(a) * t, r * math.sin(a) + .012 * math.cos(a) * t, z) for z, rr in ((1.36, (.30, .56)), (1.92, (.28, .32))) for r, t in ((rr[0], -1), (rr[1], -1), (rr[1], 1), (rr[0], 1))], OLIVE, .003)
        p.bolts([(c[0] + .55 * math.cos(a + .4), .55 * math.sin(a + .4), 1.35)], (0, 0, 1), IRON, .018, .02)
    p.box(-2.75, -2.45, .30, .62, 2.05, 2.55, OLIVE_IN, .02)
    p.lathe([(.12, 0), (.13, .02), (.13, .34), (.09, .38)], DARK, (-2.60, .46, 2.55), ALONG_Z, 14)
    p.tube(bend([(-2.60, .55, 2.1), (-2.60, .75, 1.7), (-1.6, .8, 1.32), (-.92, .8, 1.5)], .14, 4), .028, RUBBER, 7)
    p.tube(bend([(-2.02, -.20, 2.2), (-1.7, -.35, 1.6), (-1.3, -.4, 1.32), (-.92, -.4, 1.45)], .14, 4), .022, RUBBER, 7)
    p.rail([(-3.80, -1.16, 1.28), (-3.80, 1.16, 1.28)], .85, OLIVE_IN, 1.2, .016)
    for s in (1, -1):
        p.rail([(-3.80, s * 1.16, 1.28), (-1.25, s * 1.16, 1.28)], .85, OLIVE_IN, 1.25, .016)
        p.decal((-2.4, s * 1.221, 1.24), (-s, 0, 0), (0, 0, 1), 1.4, .09, "stripe", off=.003)
    barrel(p, (-3.35, .70, 1.28))
    crate(p, T((-3.30, -.70, 1.28)) @ RZ(8), .60, .75, .45)


def radar_antenna(p):
    """dish of tubes and wire mesh, 5 m wide, with its horn on a bent arm; turns about z"""
    p.lathe([(.36, 0), (.36, .10), (.24, .14), (.20, .42), (0, .42)], OLIVE, rot=ALONG_Z, sides=20)
    p.box(-.35, .22, -.28, .28, .20, .55, OLIVE_IN, .025, seg=2)
    zc, F = 1.40, 1.55
    dish = lambda y, z: -.55 + (y * y + (z - zc) ** 2 * 1.3) / (4 * F)      # noqa: E731
    H = lambda y: .92 * math.sqrt(max(0, 1 - abs(y / 2.52) ** 2.6))      # noqa: E731
    ys = [-2.5 + 5 * i / 20 for i in range(21)]
    # skin: closed sheet, ribs behind it; the far version has the same, so nothing changes at the step
    for a, b in zip(ys, ys[1:]):
        for k in range(4):
            v = [(-1 + k * .5), (-1 + (k + 1) * .5)]
            q = [(y, zc + H(y) * t) for y, t in ((a, v[0]), (b, v[0]), (b, v[1]), (a, v[1]))]
            pts = [(dish(y, z), y, z) for y, z in q]
            if (Vector(pts[0]) - Vector(pts[3])).length < 1e-3 and (Vector(pts[1]) - Vector(pts[2])).length < 1e-3:
                continue
            for f in (1, -1):
                bm = K.bmesh.new()
                o = [Vector(c) + Vector((-.020 if f < 0 else .020, 0, 0)) for c in pts]
                vs = [bm.verts.new(c) for c in (o if f > 0 else o[::-1])]
                try:
                    bm.faces.new(vs)
                except ValueError:
                    bm.free()
                    continue
                K.bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
                p.add(bm, OLIVE, recalc=False)
    rim = [(dish(y, zc + H(y)), y, zc + H(y)) for y in ys] + [(dish(y, zc - H(y)), y, zc - H(y)) for y in ys[::-1][1:-1]]
    p.tube(rim, .040, OLIVE, 8, closed=True)
    for z in (-.55, 0, .55):
        q = [(dish(y, zc + z) - .02, y, zc + z) for y in ys if H(y) > abs(z)]
        p.tube(q, .018, OLIVE, 6)
    for y in (-2.0, -1.4, -.75, 0, .75, 1.4, 2.0):
        h = H(y)
        front = [(dish(y, zc + h * t) - .02, y, zc + h * t) for t in (-1, -.5, 0, .5, 1)]
        p.tube(front, .020, OLIVE, 6)
        d = .42 * (1 - abs(y) / 2.6) + .10
        back = [(front[0][0], y, front[0][2]), (-.55 - d, y, zc - h * .45), (-.55 - d, y, zc + h * .45), (front[4][0], y, front[4][2])]
        p.tube(back, .016, OLIVE, 5)
        for i in (1, 2, 3):
            p.tube([front[i], (-.55 - d, y, zc + h * .45 * (i - 2))], .011, OLIVE, 5)
    for z in (-.38, .38):
        p.tube([(-.55 - (.42 * (1 - abs(y) / 2.6) + .10), y, zc + z * (H(y) / .92)) for y in (-2.0, -1.4, -.75, 0, .75, 1.4, 2.0)], .018, OLIVE, 6)
    for s in (1, -1):
        p.tube([(-.10, s * .22, .50), (-1.02, s * .72, zc - .36)], .035, OLIVE, 7)
        p.tube([(-.10, s * .22, .50), (-1.02, s * .60, zc + .36)], .030, OLIVE, 7)
    p.tube(bend([(.05, 0, .42), (1.05, 0, .55), (1.22, 0, zc - .20)], .30, 5), .045, OLIVE, 8)
    p.hull([(1.05, -.16, zc - .20), (1.24, -.09, zc - .12), (1.24, .09, zc - .12), (1.05, .16, zc - .20), (1.05, -.16, zc + .20), (1.24, -.09, zc + .12), (1.24, .09, zc + .12), (1.05, .16, zc + .20)], CREAM, .01)
    p.box(1.22, 1.42, -.08, .08, zc - .12, zc + .10, OLIVE_IN, .015)
    p.tube(bend([(1.40, 0, zc - .05), (1.55, 0, zc - .30), (1.0, 0, .48), (.1, .1, .50)], .15, 4), .016, BLACK, 5)
    p.lamp((-.60, 0, zc + .98), (0, 0, 1), .05, "tail", BLACK, sides=10)
    p.box(-1.25, -.95, -.30, .30, zc - .25, zc + .15, OLIVE_IN, .02)                       # counterweight
    p.decal((-1.252, 0, zc - .05), (0, -1, 0), (0, 0, 1), .32, .32, "emblem", off=.004)


def radar_far(p):
    """the antenna from far away: the same outline with few thick tubes and no wire, which would fall apart into dots"""
    p.lathe([(.36, 0), (.24, .14), (.20, .42), (0, .42)], OLIVE, rot=ALONG_Z, sides=8)
    p.box(-.35, .22, -.28, .28, .20, .55, OLIVE_IN, 0)
    zc, F = 1.40, 1.55
    dish = lambda y, z: -.55 + (y * y + (z - zc) ** 2 * 1.3) / (4 * F)      # noqa: E731
    H = lambda y: .92 * math.sqrt(max(0, 1 - abs(y / 2.52) ** 2.6))      # noqa: E731
    ys = [-2.5, -2.3, -2.0, -1.4, -.7, 0, .7, 1.4, 2.0, 2.3, 2.5]
    rim = [(dish(y, zc + H(y)), y, zc + H(y)) for y in ys] + [(dish(y, zc - H(y)), y, zc - H(y)) for y in ys[::-1][1:-1]]
    p.tube(rim, .046, OLIVE, 6, closed=True)
    p.sheet([[(dish(y, zc + H(y) * t), y, zc + H(y) * t) for t in (-1, -.5, 0, .5, 1)] for y in ys], OLIVE, .040)
    for z in (-.55, 0, .55):
        p.tube([(dish(y, zc + z), y, zc + z) for y in ys if H(y) > abs(z)], .030, OLIVE, 4)
    for y in (-2.0, -1.4, -.7, 0, .7, 1.4, 2.0):
        h, d = H(y), .42 * (1 - abs(y) / 2.6) + .10
        front = [(dish(y, zc + h * t), y, zc + h * t) for t in (-1, 0, 1)]
        p.tube(front, .030, OLIVE, 4)
        p.tube([front[0], (-.55 - d, y, zc - h * .45), (-.55 - d, y, zc + h * .45), front[2]], .024, OLIVE, 4)
    for s in (1, -1):
        p.tube([(-.10, s * .22, .50), (-1.02, s * .72, zc - .36)], .040, OLIVE, 4)
        p.tube([(-.10, s * .22, .50), (-1.02, s * .60, zc + .36)], .036, OLIVE, 4)
    p.tube(bend([(.05, 0, .42), (1.05, 0, .55), (1.22, 0, zc - .20)], .30, 2), .050, OLIVE, 5)
    p.hull([(1.05, -.16, zc - .20), (1.24, -.09, zc - .12), (1.24, .09, zc - .12), (1.05, .16, zc - .20), (1.05, -.16, zc + .20), (1.24, -.09, zc + .12), (1.24, .09, zc + .12), (1.05, .16, zc + .20)], CREAM, 0)
    p.box(1.22, 1.42, -.08, .08, zc - .12, zc + .10, OLIVE_IN, 0)
    p.box(-1.25, -.95, -.30, .30, zc - .25, zc + .15, OLIVE_IN, 0)
