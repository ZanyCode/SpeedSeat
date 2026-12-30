"""Bonneted 6x6 lorry in three versions, its wheel."""
from common import *


def fender(p, x, z, r, y0, y1, a0, a1, look=OLIVE, t=.02, n=12, skirt=.07):
    """mudguard: a strip bent round the wheel at x, z from angle a0 to a1 (0 = forwards, 90 = up)"""
    pts, n, e = [], max(2 * n, 24), min(.055, .3 * (y1 - y0))
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pts.append((x + r * math.cos(a), z + r * math.sin(a)))
    for s in (1, -1):
        rows = []
        for (px, pz) in pts:
            d = Vector((x - px, 0, z - pz)).normalized()
            ys = [y0, y0 + .02] + [y1 - e + e * math.sin(math.pi / 8 * k) for k in range(5)] + [y1]
            dn = [0, 0] + [e * (1 - math.cos(math.pi / 8 * k)) for k in range(5)] + [max(skirt, e + .005)]
            rows.append([(px + d.x * q, s * y, pz + d.z * q) for y, q in zip(ys, dn)])
        p.sheet(rows, look, t)
        p.tube([r_[-1] for r_ in rows], t * .75, look, 6)                                          # rolled edge


def chassis(p):
    frame(p, -3.62, 3.30, .42, .80, 1.00, (-3.55, -2.9, -2.0, -1.0, 0.1, 1.2, 2.2, 3.2))
    for x in (2.55, -1.35, -2.65):
        axle(p, x, .56, .84)
    springs(p, 2.55, .72, .52)
    springs(p, -2.0, .74, .52, 1.35, 7)
    p.tube([(1.5, .0, .78), (.4, 0, .74)], .16, DARK, 10)
    p.tube([(.4, 0, .74), (-1.15, 0, .60)], .045, IRON, 8)
    p.tube([(-1.55, 0, .58), (-2.45, 0, .58)], .04, IRON, 8)
    # tank, battery box, air bottles, tool box
    p.lathe([(.24, -.42), (.27, -.40), (.27, .40), (.24, .42)], OLIVE, (-.15, .78, .74), ALONG_X, 18)
    for x in (-.40, .10):
        p.lathe([(.276, -.02), (.282, 0), (.276, .02)], IRON, (x, .78, .74), ALONG_X, 18)
    p.lathe([(.05, 0), (.05, .05), (0, .055)], IRON, (-.15, .92, .96), RX(60), 10)
    p.box(-.62, .30, -1.06, -.56, .56, 1.02, OLIVE, .012)
    p.box(-.60, .28, -1.075, -1.06, .60, .98, OLIVE, .006)
    p.handle((-.24, -1.075, .80), (-.08, -1.075, .80), (0, -.03, 0), BLACK, .008)
    p.lathe([(.08, -.35), (.10, -.32), (.10, .32), (.08, .35)], DARK, (-.95, -.62, .72), ALONG_X, 12, mirror=True)
    # steps
    for s in (1, -1):
        p.box(.78, 1.42, s * 1.12 - .13, s * 1.12 + .05, .50, .53, DARK, .004)
        for x in (.80, 1.40):
            p.box(x - .02, x + .02, s * 1.09 - .02, s * 1.09 + .02, .53, .98, DARK, .003)
    # front bumper with hooks, winch, lamps in guards, crank hole
    p.box(3.42, 3.56, -1.12, 1.12, .74, .98, OLIVE, .02, seg=2)
    p.box(3.20, 3.45, -.42, .42, .72, .96, DARK, .01)
    p.lathe([(.055, -.26), (.09, -.25), (.09, -.235), (.055, -.23), (.055, .23), (.09, .235), (.09, .25), (.055, .26)], IRON, (3.60, 0, .88), sides=12)
    for s in (1, -1):
        p.tube(bend([(3.55, s * .72, .90), (3.70, s * .72, .90), (3.70, s * .72, .80), (3.60, s * .72, .79)], .04, 3), .018, RED, 8)
    p.decal((3.565, .74, .86), (0, 1, 0), (0, 0, 1), .62, .12, "stripe")
    p.decal((3.565, -.74, .86), (0, 1, 0), (0, 0, 1), .62, .12, "stripe")
    # rear cross member, towing jaw, mud flaps, lamps
    p.box(-3.72, -3.62, -1.10, 1.10, .80, 1.02, DARK, .008)
    p.box(-3.86, -3.70, -.10, .10, .84, .96, IRON, .015)
    p.lathe([(.05, -.07), (.05, .07)], IRON, (-3.86, 0, .90), ALONG_Z, 10)
    for s in (1, -1):
        p.box(-3.30, -3.285, s * 1.0 - .17, s * 1.0 + .17, .38, .98, RUBBER, .002)
        p.lamp((-3.735, s * .98, .90), (-1, 0, 0), .055, "tail", BLACK, sides=12)
        p.lamp((-3.735, s * .82, .90), (-1, 0, 0), .045, "amber", BLACK, sides=12)
    p.decal((-3.722, -.45, .91), (0, -1, 0), (0, 0, 1), .42, .105, "plate")
    # exhaust upright behind the cab
    p.tube(bend([(1.5, -.35, .75), (.42, -.45, .72), (.42, -1.12, .74), (.42, -1.12, 1.25)], .12, 3), .035, RUST, 8)
    p.lathe([(.05, 0), (.085, .03), (.085, .85), (.05, .88)], RUST, (.42, -1.12, 1.22), ALONG_Z, 14)
    p.tube(bend([(.42, -1.12, 2.08), (.42, -1.12, 2.80), (.30, -1.12, 2.88)], .08, 3), .038, RUST, 10)
    was = p.m
    for i in range(7):      # guard with slots
        p.box(.335, .505, -1.225, -1.218, 1.30 + i * .11, 1.36 + i * .11, DARK, .002)


def bonnet(p):
    """long nose with a flat top, louvres, grille, headlamps on the wings"""
    def ring(x, w, zt, zb, r=.10):
        y = [(-w, zb), (-w, zt - r)] + [(-w + r * (1 - math.cos(a)), zt - r + r * math.sin(a)) for a in (math.pi / 8 * i for i in range(1, 4))] + [(-w + r, zt), (0, zt + .025), (w - r, zt)] + \
            [(w - r + r * math.sin(a), zt - r + r * math.cos(a)) for a in (math.pi / 8 * i for i in range(1, 4))] + [(w, zt - r), (w, zb)]
        return [(x, a, b) for a, b in y]
    rows = [ring(x, w, zt, 1.02) for x, w, zt in ((1.86, .66, 1.86), (2.20, .645, 1.85), (2.60, .62, 1.825), (3.00, .59, 1.79), (3.30, .57, 1.75), (3.42, .56, 1.71), (3.46, .53, 1.66))]
    p.loft(rows, OLIVE)
    p.box(1.88, 3.40, -.012, .012, 1.80, 1.878, OLIVE, .004)                                    # hinge down the middle, falls with the lid
    # grille with its bars, behind it darkness
    p.box(3.452, 3.468, -.42, .42, 1.06, 1.60, GAP, 0)
    for i in range(11):
        y = -.40 + .08 * i
        p.box(3.462, 3.492, y - .013, y + .013, 1.05, 1.61, OLIVE, .005)
    for z in (1.04, 1.61):
        p.box(3.455, 3.50, -.45, .45, z - .02, z + .02, OLIVE, .006)
    for s in (1, -1):
        p.box(3.455, 3.50, s * .44 - .02, s * .44 + .02, 1.04, 1.61, OLIVE, .006)
    p.decal((3.502, 0, 1.33), (0, 1, 0), (0, 0, 1), .36, .36, "emblem")
    # louvres in the sides, catches
    for s in (1, -1):
        for i in range(8):
            x = 2.10 + i * .115
            y = .652 - .055 * (x - 1.86) / 1.0
            p.box(x - .030, x + .030, s * (y - .002) - .004, s * (y - .002) + .004, 1.315, 1.605, GAP, 0)            # the slot, over it a lip pressed outwards, open to the back
            p.sheet([[(x + .058, s * y, z), (x + .040, s * (y + .010 * h), z), (x + .018, s * (y + .024 * h), z), (x - .010, s * (y + .003 + .030 * h), z)] for z, h in ((1.295, 0), (1.305, .55), (1.325, .9), (1.36, 1), (1.56, 1), (1.595, .9), (1.615, .55), (1.625, 0))], OLIVE, .003)
        for x in (2.02, 3.15):
            y = .652 - .055 * (x - 1.86)
            p.handle((x, s * y, 1.20), (x, s * y, 1.10), (0, s * .03, 0), BLACK, .008)
    # wings over the front wheels, running down to the step
    fender(p, 2.55, .60, .74, .56, 1.20, 12, 152, n=14)
    for s in (1, -1):
        p.box(1.42, 1.92, s * .90 - .30, s * .90 + .30, .90, .935, OLIVE, .01)
        p.box(3.24, 3.44, min(s * .5, s * 1.16), max(s * .5, s * 1.16), .96, .985, OLIVE, .008)
        p.lamp((3.34, s * .86, 1.34), (1, 0, 0), .115, "head", OLIVE, .018, .13, 18)
        p.tube([(3.24, s * .86, 1.10), (3.27, s * .86, 1.25)], .025, OLIVE, 8)
        p.lamp((3.20, s * 1.08, 1.37), (1, 0, 0), .05, "amber", OLIVE, .010, .06, 12)
        for k in (-.06, 0, .06):                                                                   # guard before the lamp
            p.tube(bend([(3.30, s * .86 + k, 1.21), (3.40, s * .86 + k, 1.22), (3.40, s * .86 + k, 1.46), (3.30, s * .86 + k, 1.47)], .03, 2), .006, BLACK, 5, cap=False)
        p.tube([(3.28, s * 1.17, 1.05), (3.30, s * 1.19, 1.62)], .008, BLACK, 5)                       # width markers
        p.ball((3.30, s * 1.19, 1.63), .022, CREAM, seg=8)


def cab(p):
    x0, x1, w, z0, zb, zt = .55, 1.86, 1.14, .94, 1.80, 2.56
    xt = 1.72                                                                                   # the windscreen leans back
    # floor, back wall, doors with openings
    p.box(x0, x1, -w + .03, w - .03, z0, z0 + .04, DARK, .004)
    hole = [(.10, .56), (.875, .56), (.83, .93), (.10, .93)]
    for s in (1, -1):
        c = [(x1, s * w, z0), (x0, s * w, z0), (x0, s * (w - .04), zt), (xt, s * (w - .04), zt)] if s > 0 else [(x0, s * w, z0), (x1, s * w, z0), (xt, s * (w - .04), zt), (x0, s * (w - .04), zt)]
        h = [(1 - u, v) for u, v in hole] if s < 0 else hole
        if s < 0:
            h = [(u, v) for u, v in hole]
        else:
            h = [(1 - u, v) for u, v in hole][::-1]
        p.panel(c, OLIVE, .03, [h], .006)
        hh = [min(q[0] for q in h), max(q[0] for q in h)]
        g = lambda u, v: Vector(c[0]).lerp(Vector(c[1]), u).lerp(Vector(c[3]).lerp(Vector(c[2]), u), v) - Vector((0, s * .018, 0))      # noqa: E731
        p.panel([g(*h[i]) for i in (range(4) if s < 0 else (3, 2, 1, 0))], GLASS, 0)
        p.tube([g(*q) + Vector((0, s * .020, 0)) for q in h], .013, RUBBER, 6, closed=True)               # rubber round the pane
        for a_, b_ in (((x1, s * (w - .012), z0), (x1, s * (w - .012), zb)), ((x1, s * (w - .012), zb), (xt, s * (w - .050), zt)), ((x0 + .012, s * (w - .012), z0), (x0 + .012, s * (w - .050), zt))):
            p.tube([a_, b_], .026, OLIVE, 10)                                                              # round corners of the pressed cab
        # joints of the door, hinges, handle, grab rail, pressed swage
        for a, b in (((x0 + .10, z0 + .03), (x0 + .10, zt - .05)), ((x1 - .07, z0 + .03), (x1 - .07, zb - .02)), ((x0 + .10, z0 + .03), (x1 - .07, z0 + .03))):
            lean = lambda q: (q[0], s * (w - .04 * (q[1] - z0) / (zt - z0)), q[1])      # noqa: E731
            p.line([lean(a), lean(b)], .016)
            p.tube([lean(a), lean(b)], .005, RUBBER, 4)
        p.rivets([(x0 + .05, s * (w - .001), z0 + .06), (x0 + .05, s * (w - .038), zt - .06)], .11)
        p.rivets([(x1 - .025, s * (w - .001), z0 + .06), (x1 - .025, s * (w - .02), zb - .05)], .11)
        p.run((x0 + .17, s * w, 1.51), (x0 + .175, s * w, 1.30), .018)
        p.box(x0 + .16, x1 - .14, s * w - .004, s * w + .010, 1.60, 1.66, OLIVE, .008)
        for z in (1.12, 1.68):
            p.lathe([(.016, -.07), (.018, -.066), (.018, -.024), (.015, -.022), (.015, .022), (.018, .024), (.018, .066), (.016, .07)], OLIVE, (x1 - .07, s * (w + .010), z), ALONG_Z, 12)
            p.box(x1 - .20, x1 - .07, s * w - .004, s * w + .009, z - .045, z + .045, OLIVE, .006, seg=2)      # leaf of the hinge
            p.bolts([(x1 - .17, s * (w + .009), z), (x1 - .115, s * (w + .009), z - .022), (x1 - .115, s * (w + .009), z + .022)], (0, s, 0), IRON, .008, .006)
            p.run((x1 - .115, s * w, z - .05), (x1 - .118, s * w, z - .24), .020)
        p.tube(bend([(x0 + .17, s * w, 1.52), (x0 + .17, s * (w + .035), 1.52), (x0 + .32, s * (w + .035), 1.52), (x0 + .32, s * w, 1.52)], .02, 2), .010, BLACK, 6)
        p.tube(bend([(x0 + .03, s * w, 1.25), (x0 + .03, s * (w + .05), 1.25), (x0 + .03, s * (w + .05), 2.05), (x0 + .03, s * w, 2.05)], .03, 3), .012, OLIVE, 6)
        mirror_arm(p, (x1 - .05, s * (w - .012), 1.90), (.19, s * .21, 0))
        p.decal((1.20, s * (w + .001), 1.33), (-s, 0, 0), (0, 0, 1), .40, .40, "emblem", off=.006)
    p.panel([(x0, w - .02, z0), (x0, -w + .02, z0), (x0, -w + .05, zt), (x0, w - .05, zt)], OLIVE, .03, [[(.33, .60), (.67, .60), (.67, .88), (.33, .88)]], .006)
    p.panel([(x0 + .012, .37, 1.90), (x0 + .012, -.37, 1.90), (x0 + .012, -.37, 2.38), (x0 + .012, .37, 2.38)], GLASS, 0)
    # fire wall, windscreen frame with two panes
    p.box(x1 - .03, x1, -w + .02, w - .02, z0, zb, OLIVE, .006)
    c = [(x1, -w + .01, zb - .02), (x1, w - .01, zb - .02), (xt, w - .05, zt), (xt, -w + .05, zt)]
    hs = [[(.055, .16), (.475, .16), (.475, .86), (.065, .86)], [(.525, .16), (.945, .16), (.935, .86), (.525, .86)]]
    p.panel(c, OLIVE, .035, hs, .008)
    f = lambda u, v, d=.015: Vector(c[0]).lerp(Vector(c[1]), u).lerp(Vector(c[3]).lerp(Vector(c[2]), u), v) - Vector((d, 0, 0))      # noqa: E731
    for h in hs:
        p.panel([f(*q) for q in h], GLASS, 0)
        p.tube([f(*q, -.004) for q in h], .011, RUBBER, 5, closed=True)
    for y in (.52, -.52):
        p.tube([f(.5 + y * .30, .12, -.012), f(.5 + y * .74, .62, -.012)], .006, BLACK, 4)
        p.tube([f(.5 + y * .42, .30, -.016), f(.5 + y * .84, .80, -.016)], .009, RUBBER, 4)
    p.box(x1 - .02, x1 + .24, -.62, .62, zb - .03, zb + .012, OLIVE, .012)                           # cowl
    # roof: crowned, with a gutter, hatch ring, rolled net, marker lamps
    rows = []
    for i in range(7):
        t = i / 6
        x = x0 - .04 + (xt + .14 - x0 + .04) * t
        d = .05 * (abs(2 * t - 1) ** 3)
        rows.append([(x, y, zt + .085 - d - .055 * abs(y / 1.13) ** 3) for y in (-1.13, -1.09, -.9, -.5, 0, .5, .9, 1.09, 1.13)])
    p.sheet(rows, OLIVE, .03)
    p.box(x0 - .03, xt + .10, -1.115, 1.115, zt - .035, zt + .015, OLIVE, .012)
    p.lathe([(.34, 0), (.34, .05), (.30, .07), (.29, .02), (0, .02)], OLIVE_IN, (1.12, -.42, zt + .07), ALONG_Z, 20)
    net(p, (.80, .16, zt + .16), (1.62, .16, zt + .16), .11, CANVAS_G, 4)
    for y in (-.9, .9):
        p.lamp((xt + .145, y, zt + .03), (1, 0, 0), .032, "amber", OLIVE_IN, .008, .03, 10)
    # inside: bench, dash, wheel, levers
    for y in (-.55, .55):
        seat(p, 1.28, y, 1.52, .56, back=.62)
    p.box(1.60, 1.80, -1.05, 1.05, 1.50, 1.80, DARK, .02)
    gauges(p, (1.598, .55, 1.66), .50, .19)
    p.decal((1.598, .55, 1.66), (0, -1, 0), (0, 0, 1), .50, .19, "dash")
    steering(p, (1.46, .55, 1.72), .22, 50)
    p.tube([(1.35, .12, 1.0), (1.28, .12, 1.55)], .012, BLACK, 6)
    p.ball((1.28, .12, 1.57), .028, BLACK, seg=8)
    p.box(1.50, 1.70, -.72, -.42, 1.795, 1.80, CREAM, .001)


def planks(p, x0, x1, y0, y1, z, n, look=WOODC, t=.035, along="x", seed=2):
    g = random.Random(seed)
    w = ((y1 - y0) if along == "x" else (x1 - x0)) / n
    if t > .02 and n > 3:
        p.box(x0 + .02, x1 - .02, y0 + .02, y1 - .02, z - t - .004, z - t + .004, DARK, 0)                # no light through the gaps
    for i in range(n):
        k = g.uniform(.72, 1.2)
        c = look.but(colour=tuple(v * k for v in look.colour))
        a = (y0 if along == "x" else x0) + i * w
        h = g.uniform(0, .004)
        if along == "x":
            p.box(x0, x1, a + .004, a + w - .004, z - t, z + h, c, .003)
        else:
            p.box(a + .004, a + w - .004, y0, y1, z - t, z + h, c, .003)


def bed(p, tail=True, number="n417"):
    x0, x1, w, z, h = -3.66, .46, 1.20, 1.25, .60
    for x in (-3.4, -2.75, -2.1, -1.45, -.8, -.15, .3):
        p.box(x - .035, x + .035, -w + .02, w - .02, 1.03, z - .035, DARK, .004)
    planks(p, x0, x1, -w + .03, w - .03, z, 9)
    for s in (1, -1):
        p.box(x0, x1, s * w - .035, s * w + .035, z - .12, z - .02, OLIVE, .010)
        for i in range(3):                                                                       # side boards, a hand wide gap between them
            z0 = z + .02 + i * .195
            p.box(x0 + .02, x1 - .02, s * w - .018, s * w + .014, z0, z0 + .175, OLIVE, .006)
        for x in (-3.55, -2.75, -1.95, -1.15, -.35, .36):
            p.box(x - .035, x + .035, s * (w + .024) - .014, s * (w + .024) + .014, z - .14, z + h + .02, OLIVE, .005)
            p.bolts([(x, s * (w + .038), z + .11), (x, s * (w + .038), z + .30), (x, s * (w + .038), z + .50)], (0, s, 0), IRON, .012, .008)
            p.run((x, s * (w + .038), z + .10), (x + .004, s * (w + .038), z - .12), .022)
            p.run((x, s * (w + .038), z + .49), (x - .003, s * (w + .038), z + .33), .018)
        for x in (-3.15, -2.35, -1.55, -.75):
            p.tube(bend([(x - .04, s * (w + .035), z - .07), (x - .04, s * (w + .07), z - .09), (x + .04, s * (w + .07), z - .09), (x + .04, s * (w + .035), z - .07)], .015, 2), .007, IRON, 5)
    p.box(x1 - .035, x1, -w, w, z, z + h + .25, OLIVE, .008)
    for y in (-.9, -.3, .3, .9):
        p.box(x1, x1 + .035, y - .03, y + .03, z, z + h + .23, OLIVE, .005)
    if tail:
        for i in range(3):
            z0 = z + .02 + i * .195
            p.box(x0 - .025, x0 + .012, -w + .02, w - .02, z0, z0 + .175, OLIVE, .006)
        for y in (-.85, 0, .85):
            p.box(x0 - .045, x0 - .018, y - .035, y + .035, z - .10, z + h, OLIVE, .005)
            p.lathe([(.018, -.06), (.018, .06)], IRON, (x0 - .035, y, z - .02), sides=8)
        for s in (1, -1):
            p.tube([(x0 - .03, s * (w - .06), z + h - .05), (x0 + .04, s * (w + .04), z + h - .05)], .009, IRON, 5)
        p.decal((x0 - .027, .42, z + .30), (0, -1, 0), (0, 0, 1), .74, .185, number, nu=3, off=.004)
        p.decal((x0 - .027, -.45, z + .30), (0, -1, 0), (0, 0, 1), .30, .30, "sticker", off=.004)


def tarp(p):
    """canvas over five bows, sagging between them, laced to the hooks; its rear flap is rolled up"""
    x0, x1, w, zl, zt = -3.70, .50, 1.305, 1.62, 3.02
    bows = [x0 + .06, x0 + 1.06, x0 + 2.08, x0 + 3.10, x1 - .06]
    half = [(w, zl), (w + .004, zl + .17), (w + .002, zl + .34), (w - .002, zl + .51), (w - .010, zl + .68), (w - .022, zl + .83), (w - .040, zl + .96), (w - .075, zl + 1.08), (w - .135, zl + 1.185),
            (w - .225, zl + 1.268), (w - .35, zl + 1.325), (w - .52, zl + 1.362), (w - .75, zl + 1.39), (w - 1.02, zl + 1.42), (0, zl + 1.435)]
    line = half + [(-y, z) for y, z in half[-2::-1]]

    def skin(x, y, z):
        """the cloth where it would be stretched flat at (x, y, z)"""
        j = max(0, min(3, sum(x > b for b in bows) - 1))
        t = max(0, min(1, (x - bows[j]) / (bows[j + 1] - bows[j])))
        sag = math.sin(math.pi * t) ** .8
        top = K.sstep(zl + .95, zl + 1.36, z)
        n1 = K.noise.noise(Vector((x * 1.9, y * 1.3, z * .9)))                       # broad waves
        n2 = K.noise.noise(Vector((x * 6.5 + z * 1.4, y * 2.0, z * .8 + 7)))         # pulls from the hooks up to the roof
        n3 = K.noise.noise(Vector((x * 6.5 - z * 2.2, y * 2.4, z * 1.1 + 31)))
        d = .055 * top * sag + (1 - top) * .012 * sag + .014 * n1 + .015 * n2 + .009 * n3
        lift = (.040 * sag * (1 - .3 * math.sin(x * 9)) - .02) if z == zl else 0
        return x, y - math.copysign(1, y) * d * (1 - top) * min(1, abs(y) * 4), z - d * top + lift
    n = 62
    p.sheet([[skin(x0 + (x1 - x0) * i / n, y, z) for y, z in line] for i in range(n + 1)], CANVAS, .008)
    for z in (zl + .035, zl + .055):                                                              # hem, twice stitched
        for s in (1, -1):
            p.tube([Vector(skin(x0 + (x1 - x0) * i / 30, s * w, z)) + Vector((0, s * .0045, .022)) for i in range(31)], .003, CANVAS.but(colour=(.13, .11, .065)), 4, cap=False)
    for b in bows[1:-1]:
        for d_ in (-.016, .016):
            p.line([skin(b + d_, y, z + .003) for y, z in line], .007, "weld")                              # double seams
    dark_c = CANVAS.but(colour=(.150, .135, .080))
    p.sheet([[Vector(skin(-.95 + .42 * i / 5, -w, zl + .42 + .34 * j / 4)) + Vector((0, -.007, 0)) for j in range(5)] for i in range(6)], dark_c, .003)      # a patch
    for b in bows:
        p.tube([(b, y * .945, z - .035) for y, z in line], .020, DARK, 6)
    def section(_):
        return line

    def beside(x, z, s, off=.013):
        """point on the side of the cloth"""
        for a, b in zip(half, half[1:]):
            if a[1] <= z <= b[1]:
                y = a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1])
                break
        q = skin(x, s * y, z + 1e-4)
        return q[0], q[1] + s * off, q[2]
    for x in [x0 + .42 * i + .15 for i in range(10)]:
        for s in (1, -1):
            p.tube([(x, s * (w + .018), zl + .05), (x + .05, s * (w + .035), 1.40), (x + .02, s * (w + .055), 1.17)], .006, ROPE, 4, cap=False)
            p.lathe([(.018, 0), (.016, .004), (.008, .004)], BRASS, (x, s * (w + .013), zl + .06), RZ(0 if s > 0 else 180), 8)
    # front wall and the rolled up flap at the back, hem stitched
    f = [(y * .985, z - .01) for y, z in section(0)]
    p.plate([(y, max(z - .02, 1.80)) for y, z in f], "yz", x1 - .05, x1 - .042, CANVAS, 0)
    net(p, (x0 - .02, -1.05, zt - .17), (x0 - .02, 1.05, zt - .17), .085, CANVAS, 9, 4)
    for s in (1, -1):
        rows = [[(x0 + .002 - .02 * math.sin(k * 2.1 + z * 3), s * (w - .02 - .17 * k / 3 * (1 - .5 * (z - zl) / 1.4)), z) for k in range(4)] for z in (zl - .05, zl + .3, zl + .6, zl + .9, zt - .22)]
        p.sheet(rows, CANVAS, .008)
    # benches
    for s in (1, -1):
        planks(p, x0 + .10, x1 - .10, min(s * .75, s * 1.13), max(s * .75, s * 1.13), 1.68, 3, seed=5)
        for x in (-3.3, -2.2, -1.1, .1):
            p.box(x - .02, x + .02, s * .80 - .02, s * .80 + .02, 1.25, 1.65, DARK, .003)
    # stencils on the cloth
    for s in (1, -1):
        p.wrap(lambda u, v: beside(-1.62 - s * (u - .5) * 1.10, 1.985 + .275 * v, s), "n417", 14, 4)
        p.wrap(lambda u, v: beside(-2.95 - s * (u - .5) * .50, 1.87 + .50 * v, s), "emblem", 8, 6)


def load(p):
    """crates, barrels, a carpet, a hen house of the kitchen: what a bored garrison drives around"""
    g = random.Random(5)
    z = 1.255
    for x, y, a, s in ((-.25, .55, 2, (1.0, .95, .72)), (-.25, -.55, -3, (1.05, .95, .78)), (-1.42, .58, 1, (1.05, .85, .72)), (-1.38, -.52, 4, (.95, .90, .55))):
        crate(p, T((x, y, z)) @ RZ(a), *s)
    crate(p, T((-.30, .10, z + .80)) @ RZ(8), .80, 1.15, .50, "wood")
    crate(p, T((-1.40, .50, z + .74)) @ RZ(-6), .70, .60, .42)
    for i, (x, y) in enumerate(((-2.28, .82), (-2.28, .20), (-2.90, .80))):
        barrel(p, (x, y, z), (OLIVE_IN, L((.10, .035, .025), .6, chip=.5), OLIVE_IN)[i])
    barrel(p, (-2.42, -.80, z), L((.075, .10, .13), .6, chip=.5))
    net(p, (-3.45, -.35, z + .13), (-2.0, -.25, z + .13), .13, L((.23, .055, .040), .95, chip=0, mat="M_FortCanvas"), 3, 3)      # the carpet for the officers' mess
    net(p, (-1.85, -.95, z + .68), (-.95, -.95, z + .70), .10, CANVAS_G, 6)
    for i in range(3):
        jerrycan(p, T((-3.42, -.30 - i * .22, z)) @ RZ(90 + g.uniform(-4, 4)))
    # a deck chair and a parasol, folded, on top
    p.cbox((-.35, -.62, z + .85), (1.15, .55, .05), L((.42, .30, .12), .9, chip=0, mat="M_FortCanvas"), .01, RY(3) @ RZ(6))
    for y in (-.36, -.88):
        p.cbox((-.35, y, z + .86), (1.25, .035, .045), WOODC, .006, RY(3) @ RZ(6))
    p.tube([(-1.75, .15, z + 1.36), (-1.3, .13, z + 1.36), (.05, .05, z + 1.38), (.40, .03, z + 1.38)], [.02, .055, .075, .02], L((.36, .06, .035), .95, chip=0, mat="M_FortCanvas"), 10)
    p.tube([(-1.95, .16, z + 1.36), (.52, .02, z + 1.38)], .014, WOODC, 6)
    # straps over the load
    for x in (-.55, -1.60):
        pts = [(x, 1.25, z + .16), (x, 1.25, z + .60), (x, 1.20, z + .635), (x, 1.05, z + .76), (x + .02, .72, z + (1.32 if x > -1 else 1.19)), (x, -.55, z + (1.32 if x > -1 else .82)), (x, -1.02, z + .76), (x, -1.20, z + .635), (x, -1.25, z + .60), (x, -1.25, z + .16)]
        p.tube(pts, .020, ROPE.but(colour=(.30, .17, .05)), 4, flat=.25, cap=False)
    for s in (1, -1):
        p.decal((-1.55, s * 1.234, 1.54), (-s, 0, 0), (0, 0, 1), .84, .21, "n208", nu=1, off=.006)


def fuel(p):
    """oval tank with catwalk, manholes, hose cupboards"""
    def ring(x, k, n=28):
        return [(x, 1.13 * k * math.copysign(abs(math.cos(a)) ** .86, math.cos(a)), 1.93 + .66 * k * math.copysign(abs(math.sin(a)) ** .86, math.sin(a))) for a in (2 * math.pi * i / n for i in range(n))]
    p.loft([ring(-3.66, .62), ring(-3.63, .84), ring(-3.55, .965), ring(-3.45, 1), ring(-2.4, 1), ring(-1.2, 1), ring(0, 1), ring(.18, 1), ring(.28, .965), ring(.35, .84), ring(.38, .62)], OLIVE)
    for x in (-3.42, -2.45, -.65, .15):
        r = ring(x, 1.012, 28)
        p.tube(r, .020, OLIVE, 5, closed=True)
    for x in (-3.0, -1.55, -.1):
        p.hull([(x - .06, -.75, 1.0), (x + .06, -.75, 1.0), (x + .06, .75, 1.0), (x - .06, .75, 1.0), (x - .05, -.92, 1.50), (x + .05, -.92, 1.50), (x + .05, .92, 1.50), (x - .05, .92, 1.50)], DARK, .008)
    # catwalk, rails, lids
    for s in (1, -1):
        p.box(-3.40, .10, s * .34 - .015, s * .34 + .015, 2.60, 2.64, OLIVE_IN, .004)
    planks(p, -3.40, .10, -.33, .33, 2.63, 4, L((.19, .185, .16), .8, .4, chip=0), .012, seed=3)
    for x in (-2.75, -1.55, -.35):
        p.lathe([(.27, 0), (.27, .10), (.30, .11), (.30, .14), (.25, .165), (0, .175)], OLIVE_IN, (x, 0, 2.60), ALONG_Z, 20)
        p.tube([(x - .22, 0, 2.79), (x + .22, 0, 2.79)], .014, BLACK, 6)
        p.bolts([(x + .28 * math.cos(a), .28 * math.sin(a), 2.74) for a in (i * math.pi / 4 for i in range(8))], (0, 0, 1), IRON, .012, .02)
    p.rail([(-3.38, .36, 2.64), (.08, .36, 2.64)], .42, OLIVE_IN, 1.15, .014, 1)
    p.ladder((-3.78, .62, 1.05), (-3.62, .62, 2.70), .36, 6, OLIVE_IN)
    # side lockers with hose rolls, valves at the back
    for s in (1, -1):
        p.box(-3.30, -.30, s * 1.05 - .15, s * 1.05 + .15, 1.10, 1.34, OLIVE, .012)
        for i in range(4):
            x = -3.10 + i * .74
            p.box(x - .16, x + .50, s * 1.205 - .006, s * 1.205 + .006, 1.13, 1.31, OLIVE, .005)
            p.handle((x + .12, s * 1.21, 1.22), (x + .22, s * 1.21, 1.22), (0, s * .025, 0), BLACK, .006)
        p.tube([(-3.45, s * 1.17, 1.42), (.10, s * 1.17, 1.42)], .055, RUBBER, 8)
    p.box(-3.80, -3.60, -.62, .30, 1.06, 1.62, OLIVE, .012)
    p.box(-3.815, -3.80, -.60, .28, 1.09, 1.59, OLIVE_IN, .005)
    for i, y in enumerate((-.42, -.16, .10)):
        p.lathe([(.035, 0), (.035, .06), (.06, .065), (.06, .09), (.045, .095), (0, .095)], BRASS if i == 1 else IRON, (-3.815, y, 1.24), RZ(90), 12)
        p.tube([(-3.845, y + .055 * math.cos(a), 1.45 + .055 * math.sin(a)) for a in (i_ * math.pi / 6 for i_ in range(12))], .009, RED, 5, closed=True)
        p.tube([(-3.80, y, 1.45), (-3.85, y, 1.45)], .010, IRON, 5)
    def on(x, z, off=.006):
        a = math.asin(min(1, abs(z - 1.93) / .66) ** (1 / .86))
        return x, s * (1.13 * math.cos(a) ** .86 + off), z
    for s in (1, -1):
        for r in (.10, .15, .20) if s < 0 else ():                                                 # rolled hose on a hook at the back
            p.tube([(-3.745, -.93 + r * math.cos(a), 1.42 + r * math.sin(a)) for a in (i_ * math.pi / 9 for i_ in range(18))], .024, RUBBER, 7, closed=True)
        if s < 0:
            p.tube([(-3.60, -.93, 1.60), (-3.79, -.93, 1.60), (-3.80, -.93, 1.66)], .012, IRON, 5)
            p.box(-3.70, -3.60, -1.0, -.62, 1.54, 1.60, OLIVE, .006)
        p.wrap(lambda u, v: on(-1.60 - s * (u - .5) * 1.55, 1.80 + .388 * v, .012), "diesel", 18, 8)
        p.wrap(lambda u, v: on(-2.98 - s * (u - .5) * .46, 1.76 + .46 * v, .012), "fire", 3, 9)
        p.wrap(lambda u, v: on(-.18 - s * (u - .5) * .46, 1.76 + .46 * v, .012), "emblem", 3, 9)
    p.decal((-3.661, -.05, 2.05), (0, -1, 0), (0, 0, 1), .95, .12, "smoke", off=.003)


def body(kind):
    def make(p):
        chassis(p)
        bonnet(p)
        cab(p)
        # spare wheel behind the cab
        if kind != "fuel":
            wheel(p, (-.95, .80, .70), .42, .24, .22, lugs=0, side=1)
        (bed(p), tarp(p)) if kind == "tarp" else (bed(p, number="n208"), load(p)) if kind == "open" else fuel(p)
        fender(p, -1.35, .56, .72, .82, 1.20, 40, 150, DARK, .012, 8, .03) if kind == "fuel" else None
    return make


def lorry_wheel(p):
    wheel(p, (0, 0, 0), .56, .30, .30, OLIVE_IN, 24, 1, 10, 36)
