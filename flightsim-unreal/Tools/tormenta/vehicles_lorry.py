"""Heavy bonneted 6x6 lorry. Same places of wheels, seats and load floor as SM_FortLorry_* (fort_vehicles.json), so it can replace them."""
import math

from kit import (BLACKP, CAMO, CANVAS, DARK, GLASS, LAMP, LAMPO, LAMPR, OLIVE, PLASTIC, RED, RUBBER, S, STEEL, TREAD, WOOD, YELLOW, model, rect, soften)

LEATHER = S("plastic", (.10, .052, .028), wear=0)
INSIDE = S("paint", (.085, .090, .050), wear=.3)
AX = ((2.55, True), (-1.35, False), (-2.65, False))
R = .56


def arc(x, z, r, a0, a1, n):
    return [(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), z + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def chassis(t):
    for s in t.sides():
        t.prism([(-3.62, .80), (-3.0, .76), (2.0, .76), (2.4, .82), (3.42, .82), (3.42, 1.0), (-3.62, 1.0)], .36, .43, DARK, e=.008)
    for x in (-3.5, -2.0, -.9, .3, 1.5, 3.2):
        t.box(x - .05, x + .05, -.40, .40, .80, .96, DARK, e=.006)
    for x, steer in AX:
        t.rod((x, -.86, R), (x, .86, R), .07, DARK, 10)
        t.ball((x, .05 if steer else 0, R), .19, DARK, 12, squash=(1, .8, 1))
        for s in t.sides():
            for i in range(5):                                    # leaf spring
                L = .58 - .09 * i
                t.tube([(x - L, .50, R + .30 - .03 * i), (x, .50, R + .13 - .018 * i), (x + L, .50, R + .30 - .03 * i)], .016, DARK, 4, bend=.5)
            t.box(x - .05, x + .05, .44, .56, R + .0, R + .17, DARK, e=.01)
            if not steer:
                t.rod((x, .42, R - .05), (-2.0, .42, R + .12), .028, DARK, 6)
    t.rod((1.3, 0, .80), (-1.2, 0, .62), .05, STEEL.but(col=(.2, .19, .18)), 10)
    t.rod((-1.5, 0, .60), (-2.5, 0, .60), .045, STEEL.but(col=(.2, .19, .18)), 10)
    t.box(1.15, 1.75, -.22, .22, .62, .96, DARK, e=.04)
    t.box(2.0, 3.0, -.28, .28, .60, 1.1, DARK, e=.05)             # engine


def tank_side(t):
    """fuel tank on the left, tool box and air bottles on the right"""
    with t.at(-.20, .84, .74):
        t.turn([(.0, -.52), (.20, -.52), (.25, -.50), (.262, -.47), (.262, .47), (.25, .50), (.20, .52), (0, .52)], CAMO, 22, axis="x", caps=False)
        for x in (-.28, .28):
            t.turn([(.270, x - .025), (.274, x), (.270, x + .025)], STEEL.but(col=(.25, .24, .22)), 22, axis="x", caps=False)
            t.box(x - .03, x + .03, -.34, -.12, -.02, .25, DARK)
        t.rod((.10, .10, .22), (.10, .17, .33), .055, OLIVE, 12)
        t.rod((.10, .165, .322), (.10, .185, .352), .064, STEEL, 12, e=.008)
    with t.at(-.22, -.84, .74):
        t.box(-.50, .48, -.24, .22, -.22, .24, CAMO, e=.018)
        with t.on((-.01, -.24, .01), (1, 0, 0), (0, 0, 1)):
            t.plate(rect(-.45, .45, -.19, .19, .03), .012, CAMO, e=.006)
            for x in (-.26, .26):
                t.box(x - .035, x + .035, .09, .15, .012, .032, STEEL, e=.006)
                t.box(x - .012, x + .012, .02, .12, .026, .040, STEEL, e=.004)


def fender(t, x, r, y0, y1, a0, a1, st=CAMO, crown=.05, lip=.055):
    """rounded mudguard, pressed from one sheet: round over the wheel and curved across, with a rolled edge"""
    def skin(u, v):
        a = math.radians(a1 + (a0 - a1) * v)
        w = 1 - u
        y = y0 + (y1 - y0) * w
        fall = crown * max(0, (w - .35) / .65) ** 2.2
        q = r - fall - (lip * max(0, (w - .93) / .07))
        return (x + q * math.cos(a), y, R + q * math.sin(a))
    t.grid(skin, 10, 18, st, thick=.008, back=DARK)
    t.tube([(x + (r - crown - lip) * math.cos(math.radians(a0 + (a1 - a0) * i / 16)), y1, R + (r - crown - lip) * math.sin(math.radians(a0 + (a1 - a0) * i / 16))) for i in range(17)], .011, st, 6)


def nose(t):
    """bonnet, radiator, front mudguards"""
    def ring(x, w, z0, z1, rr, lift):
        q = [(-w, z0), (w, z0), (w, z1 - rr)]
        q += [(w - rr + rr * math.cos(math.radians(a)), z1 - rr + rr * math.sin(math.radians(a))) for a in ((15, 30, 45, 60, 75, 90) if t.lod == 0 else (30, 60, 90) if t.lod == 1 else (45, 90))]
        n = (6, 3, 2)[t.lod]
        q += [((w - rr) * (1 - 2 * i / n), z1 + lift * (1 - (1 - 2 * i / n) ** 2)) for i in range(1, n)]
        q += [(-a, b) for a, b in reversed(q[2:2 + 1 + (6, 3, 2)[t.lod]])]
        return [(x, y, z) for y, z in q]
    X = [(1.74, .80, 1.02, 1.86, .20, .035), (2.10, .77, 1.02, 1.845, .20, .04), (2.60, .71, 1.02, 1.80, .19, .045), (3.00, .655, 1.02, 1.745, .18, .045), (3.22, .625, 1.02, 1.70, .17, .04)]
    t.loft([ring(*q) for q in X], CAMO, caps=(False, False), smooth=40)
    t.loft([ring(3.22, .625, .98, 1.70, .17, .04), ring(3.31, .610, .98, 1.68, .165, .038), ring(3.33, .585, 1.00, 1.655, .15, .035)], CAMO, caps=(False, True), smooth=40)
    # grille: dark recess with upright bars, frame round it
    with t.on((3.335, 0, 1.32), (0, 1, 0), (0, 0, 1)):
        o = soften([(-.47, -.28), (.47, -.28), (.47, .24), (.36, .29), (-.36, .29), (-.47, .24)], .05)
        t.plate(o, .006, BLACKP.but(shade=.5), e=0)
        t.plate(soften([(-.53, -.34), (.53, -.34), (.53, .27), (.40, .345), (-.40, .345), (-.53, .27)], .05), .035, CAMO, e=.012, holes=[o])
        for i in range(13 if t.lod == 0 else 7):
            x = -.42 + .84 * i / (12 if t.lod == 0 else 6)
            t.box(x - .013, x + .013, -.285, .285 - max(0, abs(x) - .34) * .5, .010, .034, CAMO, e=.006)
        t.decal("emblem", (0, .0, .040), (1, 0, 0), (0, 1, 0), .30)
    with t.on((3.10, 0, 1.76), (1, 0, -.19), (0, 1, 0)):
        t.turn([(.03, 0), (.03, .05), (.045, .06), (.045, .075), (.02, .085)], STEEL, 12)            # radiator cap
    for s in t.sides():
        # pressed louvres in the side of the bonnet
        with t.on((1.95, .795, 1.20), (.93, -.10, 0), (0, 0, 1)):
            for i in range(9 if t.lod == 0 else 0):
                x = .10 + i * .085
                t.grid(lambda u, v: (x + .05 * u, .02 + .34 * v, .004 + .022 * math.sin(math.pi * min(1, u * 1.15)) * (1 - abs(2 * v - 1) ** 6)), 4, 6, CAMO)
                t.box(x + .046, x + .052, .04, .34, .0, .006, BLACKP.but(shade=.3), e=0)
            for x in (.30, .78):
                t.box(x - .02, x + .02, .47, .56, .0, .022, STEEL, e=.006)
                t.tube([(x, .44, .012), (x, .50, .035), (x, .55, .024)], .008, STEEL, 5)
        fender(t, 2.55, .74, .66, 1.215, 8, 158)
        # running board and its flank between wing and cab
        t.grid(lambda u, v: (1.865 - .05 * u, .76 + .44 * v, .84 + .0 * u - .28 * u * u - .02), 4, 2, CAMO, thick=.01)
        t.prism([(1.83, .56), (1.83, 1.02), (.62, 1.02), (.62, .94), (.66, .56)], .74, .76, DARK, e=0)
        t.box(.62, 1.86, .76, 1.20, .545, .575, TREAD, e=.008)
        t.box(.62, 1.86, 1.185, 1.205, .50, .585, CAMO, e=.006)
        for x in (.75, 1.70):
            t.box(x - .025, x + .025, .44, 1.16, .50, .545, DARK)
        # lamps on the mudguard, in a guard of bars
        with t.at(3.02, .90, 1.34):
            t.rod((-.02, 0, -.20), (-.02, 0, -.06), .035, CAMO, 10)
            t.turn([(.03, -.17), (.085, -.12), (.115, -.04), (.122, .02), (.122, .045), (.108, .055), (.100, .035), (0, .025)], CAMO, 20, axis="x", sts=[CAMO] * 5 + [STEEL, LAMP])
            if t.lod == 0:
                for a in (-.055, .0, .055):
                    t.tube([(.0, a, .118), (.085, a, .09), (.10, a, 0), (.085, a, -.09), (.0, a, -.118)], .005, DARK, 5, bend=.03)
        with t.at(2.86, 1.10, 1.285):
            t.turn([(.035, -.05), (.045, 0), (.045, .03), (0, .04)], CAMO, 12, axis="x", sts=[CAMO, CAMO, LAMPO])
        t.rod((2.55, 1.12, 1.26), (2.62, 1.19, 1.62), .006, BLACKP, 5)                              # width marker
        t.ball((2.62, 1.19, 1.63), .022, S("plastic", (.7, .68, .6), wear=0), 8)
    # bumper, winch, hooks
    t.prism([(3.40, .70), (3.54, .70), (3.57, .74), (3.57, .94), (3.54, .98), (3.40, .98)], -1.12, 1.12, CAMO, e=.014)
    for s in t.sides():
        t.decal("stripes", (3.573, .78, .84), (0, 1, 0), (0, 0, 1), .58, .14)
        t.tube([(3.56, .34, .92), (3.70, .34, .92), (3.70, .34, .80), (3.62, .34, .78)], .017, RED, 8, bend=.045)
        t.box(3.555, 3.58, .29, .39, .87, .97, RED, e=.006)
        with t.on((3.57, .62, .0), (0, 1, 0), (0, 0, 1)):
            t.bolts([(-.10, .76), (-.10, .92)], .014)
    with t.at(3.66, 0, .86):
        t.turn([(.05, -.17), (.10, -.165), (.10, -.145), (.064, -.14), (.064, .14), (.10, .145), (.10, .165), (.05, .17)], DARK, 16, axis="y", sts=[DARK] * 3 + [STEEL] + [DARK] * 3)
        for y in (-.19, .19):
            t.box(-.10, .05, y - .02, y + .02, -.09, .09, CAMO, e=.01)


def cab(t):
    X0, X1, W, ZB, ZR = .56, 1.76, 1.10, 1.84, 2.62
    lean = .085
    # floor, back wall, cowl
    t.box(X0, X1 + .02, -1.06, 1.06, .98, 1.06, DARK, e=.01)
    t.panel((X0, W, 1.0), (X0, -W, 1.0), (X0, -W, ZB), (X0, W, ZB), .03, CAMO, e=.012)
    t.panel((X0, W, ZB), (X0, -W, ZB), (X0, -W + lean, ZR), (X0, W - lean, ZR), .03, CAMO, e=.012, holes=[(.62, 1.58, .22, .62, .05)])
    t.panel((X0 + .01, .46, ZB + .22), (X0 + .01, -.46, ZB + .22), (X0 + .01, -.46, ZB + .62), (X0 + .01, .46, ZB + .62), .004, GLASS, e=0)
    for i in range(4):
        z = 1.16 + .19 * i
        t.tube([(X0 - .002, -.95, z), (X0 - .002, .95, z)], .014, CAMO, 6)                         # pressed beads
    # cowl between bonnet and windscreen, curved down at the sides
    t.panel((X1, -W, 1.02), (X1, W, 1.02), (X1, W, ZB), (X1, -W, ZB), .03, CAMO, e=.015)
    # windscreen: frame leaning back, two panes
    a, b, c, d = (X1 + .01, -W + .0, ZB - .01), (X1 + .01, W - .0, ZB - .01), (X1 - .19, W - lean, ZR), (X1 - .19, -W + lean, ZR)
    t.panel(a, b, c, d, .035, CAMO, e=.012, holes=[(.13, 1.065, .09, .70, .05), (1.135, 2.07, .09, .70, .05)])
    k = -.012
    t.panel((a[0] + k, -1.0, a[2] + .06), (a[0] + k, 1.0, a[2] + .06), (c[0] + k, .97, ZR - .06), (c[0] + k, -.97, ZR - .06), .004, GLASS, e=0)
    with t.on((X1 + .01, 0, ZB - .01), (0, 1, 0), (-.20, 0, .79)):
        for y0, y1 in ((-.975, -.03), (.03, .975)):
            o = rect(y0, y1, .085, .705, .06)
            t.plate(rect(y0 - .012, y1 + .012, .073, .717, .07), .010, RUBBER, e=.004, holes=[rect(y0 + .012, y1 - .012, .097, .693, .05)])
        for y in (-.50, .50):                                         # wipers
            t.rod((y, .74, .0), (y, .74, .05), .014, DARK, 8)
            t.rod((y, .74, .04), (y + .16, .34, .034), .006, BLACKP, 5)
            t.rod((y + .05, .17, .022), (y + .27, .50, .022), .007, BLACKP, 4)
    for s in t.sides():
        # posts and door
        t.panel((X1, W, 1.02), (X0, W, 1.02), (X0, W, ZB), (X1, W, ZB), .02, CAMO.but(shade=.85), e=.006)
        with t.on((X1 - .05, W + .002, 1.07), (-1, 0, 0), (0, 0, 1)):              # door, lower half: pressed panel, hinges, handle
            o = [(0, 0), (1.05, 0), (1.05, .78), (0, .78)]
            t.plate(rect(0, 1.05, 0, .80, (.10, .05, .01, .01)), .022, CAMO, e=.009)
            t.plate(soften([(.14, .12), (.92, .12), (.92, .40), (.14, .40)], .05), .008, CAMO, e=.007, z=.022, back=False)
            for y in (.12, .62):
                t.rod((-.005, y - .05, .02), (-.005, y + .05, .02), .014, CAMO, 8)
                t.box(0, .11, y - .028, y + .028, .020, .030, CAMO, e=.004)
            t.box(.86, .99, .645, .705, .020, .030, STEEL, e=.006)
            t.tube([(.88, .675, .03), (.88, .675, .062), (.97, .675, .062), (.97, .675, .03)], .010, STEEL, 7, bend=.018)
        with t.on((X1 - .05, W + .005, ZB + .028), (-1, 0, 0), (0, -lean / .78, 1)):          # upper half with the window
            o = soften([(.02, 0), (1.05, 0), (1.05, .68), (.19, .68)], [.02, .02, .10, .10])
            h = soften([(.105, .055), (.975, .055), (.975, .605), (.245, .605)], .07)
            t.plate(o, .024, CAMO, e=.009, holes=[h])
            t.plate(h, .004, GLASS, e=0, z=.008)
            t.plate(inset(h, -.014), .006, RUBBER, e=.003, z=.022, holes=[inset(h, .010)], back=False)
        t.panel((X1 + .005, W - .01, ZB), (X0, W - .01, ZB), (X0, W - lean, ZR), (X1 - .185, W - lean, ZR), .03, CAMO.but(shade=.7), e=0, holes=[(.10, 1.12, .03, .72)])
        t.decal("emblem", (1.24, W + .034, 1.50), (-1, 0, 0), (0, 0, 1), .36)
        # mirror on bent tube
        t.tube([(1.70, W - .01, 1.72), (1.86, W + .24, 1.76), (1.86, W + .24, 2.36), (1.62, W - .05, 2.44)], .010, BLACKP, 6, bend=.06)
        with t.at(1.86, W + .25, 2.10):
            t.box(-.025, .012, -.10, .10, -.17, .17, BLACKP, e=.016)
            t.box(-.030, -.024, -.085, .085, -.155, .155, S("plastic", (.5, .55, .6), 3, wear=0), e=0)
        t.rod((X0 + .02, W + .04, 1.25), (X0 + .02, W + .04, 1.75), .012, STEEL, 7)                    # grab rail
    # roof: one pressed sheet, crowned, with a gutter
    def roof(u, v):
        x, y = -1 + 2 * u, 1 - 2 * v
        ex = 1 - abs(x) ** 7
        ey = 1 - abs(y) ** 7
        xx = (X0 - .03) + (X1 - .155 - X0 + .03) * u
        return (xx, (2 * v - 1) * (W - lean + .03), ZR - .015 + .115 * (max(0, ex) * max(0, ey)) ** .5 + .045 * (1 - x * x) * (1 - y * y))
    t.grid(roof, 16, 18, CAMO, smooth=55)
    t.panel((X0, W - lean, ZR - .03), (X0, -W + lean, ZR - .03), (X1 - .18, -W + lean, ZR - .03), (X1 - .18, W - lean, ZR - .03), .01, INSIDE, e=0)
    e = [(X0 - .035, -W + lean - .032), (X1 - .15, -W + lean - .032), (X1 - .15, W - lean + .032), (X0 - .035, W - lean + .032)]
    t.tube([(x, y, ZR - .012) for x, y in e], .016, CAMO, 6, bend=.08, closed=True)
    with t.at(1.35, .55, ZR + .15):                                  # ventilator and horn
        t.box(-.14, .14, -.12, .12, -.03, .035, CAMO, e=.02)
    with t.at(1.62, -.62, ZR + .13):
        t.turn([(.018, -.34), (.020, -.08), (.035, -.02), (.065, .03), (.070, .035), (.05, .02), (0, .0)], STEEL, 14, axis="x", caps=False)
    for y in (-.25, 0, .25):
        t.ball((1.565, y, ZR + .055), .026, LAMPO, 8, squash=(1, 1.4, .8))
    # inside
    for y in (-.55, .55):
        with t.at(1.0, y, 1.06):
            t.box(-.24, .26, -.25, .25, .12, .40, DARK, e=.02)
            t.box(-.25, .28, -.26, .26, .36, .50, LEATHER, e=.045)
            with t.at(-.26, 0, .48, pitch=-10):
                t.box(-.07, .06, -.26, .26, 0, .60, LEATHER, e=.045)
    t.box(1.50, 1.74, -1.03, 1.03, 1.55, 1.82, INSIDE, e=.03)
    t.decal("gauges", (1.497, .50, 1.70), (0, -1, 0), (0, 0, 1), .44)
    with t.on((1.36, .55, 1.80), (0, 1, 0), (.42, 0, .9)):
        t.tube([(.21 * math.cos(a * .5236), .21 * math.sin(a * .5236), 0) for a in range(12)], .014, PLASTIC, 7, closed=True)
        for a in (0, 2.1, 4.2):
            t.rod((0, 0, -.03), (.20 * math.cos(a + .5), .20 * math.sin(a + .5), 0), .008, STEEL, 5)
        t.rod((0, 0, -.45), (0, 0, -.01), .022, DARK, 8)


def inset(o, e):
    import kit
    return kit.inset(o, e)


def back(t):
    """load bed with steel frame, wooden drop sides, rear lamps"""
    X0, X1, W, Z = -3.62, .42, 1.20, 1.25
    for x in (-3.4, -2.75, -2.0, -1.25, -.5, .25):
        t.box(x - .04, x + .04, -W + .03, W - .03, 1.02, 1.16, DARK, e=.008)
    for i in range(12):                                               # planks of the floor
        y = -W + .03 + i * .195
        t.box(X0 + .03, X1 - .03, y, y + .188, 1.17, Z - .005 + t.rnd.uniform(0, .006), WOOD, e=.006, skip="b")
    for s in t.sides():
        t.box(X0, X1, W - .05, W, 1.06, 1.22, CAMO, e=.014)
        for x0, x1 in ((X0 + .02, -1.64), (-1.58, X1 - .02)):        # two drop sides, pressed steel with beads
            with t.on((x1, W, 1.24), (-1, 0, 0), (0, 0, 1)):
                L = x1 - x0
                t.plate(rect(0, L, 0, .50, .02), .028, CAMO, e=.010, z=-.028)
                for y in (.10, .25, .40):
                    t.plate(rect(.10, L - .10, y - .032, y + .032, .032, 4), .014, CAMO, e=.012, back=False)
                for x in (.22, L - .22):
                    t.box(x - .03, x + .03, -.06, .045, .0, .020, CAMO, e=.005)
                    t.rod((x - .05, -.02, .016), (x + .05, -.02, .016), .014, STEEL, 7)
            t.rod((x0 + .05, W + .022, 1.70), (x0 + .05, W + .05, 1.60), .010, STEEL, 6)
        for x in (X0 + .02, -1.61, X1 - .02):
            t.box(x - .028, x + .028, W - .035, W + .018, 1.10, 1.80, CAMO, e=.008)
        # mudguard over the rear wheels: flat on top, bent down
        pts = [(-3.34, .86), (-3.30, 1.00), (-3.14, 1.15), (-.86, 1.15), (-.70, 1.00), (-.66, .86)]
        for a, b in zip(pts[:-1], pts[1:]):
            t.panel((a[0], .80, a[1]), (b[0], .80, b[1]), (b[0], 1.19, b[1]), (a[0], 1.19, a[1]), .008, CAMO.but(shade=.8), e=0) if a[1] != b[1] else None
        t.box(-3.345, -3.325, .82, 1.18, .42, .90, RUBBER, e=.004)
        # lamps, reflectors
        with t.at(-3.66, .98, .98):
            t.box(-.03, .04, -.15, .13, -.07, .07, DARK, e=.010)
            for y, l in ((-.08, LAMPR), (.0, LAMPO), (.075, LAMP)):
                t.ball((-.032, y, 0), .032, l, 10, squash=(.45, 1, 1))
        t.tube([(-3.70, .44, .84), (-3.84, .44, .84), (-3.84, .44, .76), (-3.74, .44, .74)], .017, RED, 8, bend=.04)
    t.box(-3.70, -3.58, -1.14, 1.14, .84, 1.04, DARK, e=.012)
    with t.on((X0, 0, 1.24), (0, -1, 0), (0, 0, 1)):                  # tailboard
        t.plate(rect(-W + .03, W - .03, 0, .50, .02), .028, CAMO, e=.010)
        for y in (.10, .25, .40):
            t.plate(rect(-W + .16, W - .16, y - .032, y + .032, .032, 4), .014, CAMO, e=.012, z=.028, back=False)
        t.decal("t101", (.62, .25, .046), (1, 0, 0), (0, 1, 0), .62)
    t.box(-3.78, -3.68, -.10, .10, .85, 1.02, DARK, e=.02)            # towing jaw
    t.tube([(-3.76, -.07, .93), (-3.90, -.07, .93), (-3.90, .07, .93), (-3.76, .07, .93)], .022, DARK, 8, bend=.05)
    t.rod((-3.84, 0, .84), (-3.84, 0, 1.04), .016, STEEL, 8)


def tarp(t):
    """canvas over bows: sags between them, lashed at the side with a rope"""
    X0, X1, W, Z0, ZT = -3.66, .46, 1.235, 1.56, 2.92
    bows = [X0 + .05, -2.66, -1.62, -.58, X1 - .05]

    def prof(v):                                                      # around the arch: side up, over, side down
        pts = [(W + .012, Z0), (W + .004, 2.20), (W - .06, 2.52), (W - .24, 2.76), (W - .60, 2.88), (0, ZT), (-W + .60, 2.88), (-W + .24, 2.76), (-W + .06, 2.52), (-W - .004, 2.20), (-W - .012, Z0)]
        s = v * (len(pts) - 1)
        i = min(int(s), len(pts) - 2)
        f = s - i
        p0, p1, p2, p3 = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(len(pts) - 1, i + 2)]
        return tuple(.5 * (2 * p1[k] + (p2[k] - p0[k]) * f + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * f * f + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * f ** 3) for k in (0, 1))

    def skin(u, v):
        x = X0 + (X1 - X0) * u
        y, z = prof(1 - v)
        i = max(j for j in range(len(bows)) if bows[j] <= x + 1e-6) if x > bows[0] else 0
        i = min(i, len(bows) - 2)
        q = max(0, min(1, (x - bows[i]) / (bows[i + 1] - bows[i])))
        sag = math.sin(math.pi * q) ** .8 * (.045 + .012 * math.sin(i * 2.3 + v * 5))
        rip = .010 * math.sin(x * 9 + z * 7 + i) * max(0, 1 - abs(z - 1.9) / .6) + .006 * math.sin(x * 23 + v * 11)
        top = max(0, (z - 2.5) / .42)
        side = -1 if y < 0 else 1
        y2 = y - side * (sag * (1 - top) * max(0, min(1, (z - 1.6) / .3)) + rip)
        hem = .018 * math.sin(x * 11) if v in (0, 1) else 0
        return (x, y2, z - sag * top * 1.2 + hem + rip * .5)
    t.grid(skin, 40, 30, CANVAS, smooth=75, thick=.006, back=CANVAS.dark(.45))
    for x in bows[:1] + bows[1:-1] if t.lod == 0 else ():
        t.tube([(x, prof(i / 12)[0] * .955, prof(i / 12)[1] - .05) for i in range(13)], .018, STEEL.but(col=(.3, .29, .26)), 6)
    for s in t.sides():                                               # lashing
        n = 17
        if t.lod == 0:
            P = []
            for i in range(n):
                x = X0 + .1 + (X1 - X0 - .2) * i / (n - 1)
                P.append((x, W + .030, 1.63 if i % 2 else 1.50))
            t.tube(P, .006, S("burlap", (.55, .47, .32), wear=0), 4)
        t.decal("emblem", (-.10, W + .03, 2.08), (-1, 0, 0), (0, 0, 1), .50, bend=True)
        t.decal("t214", (-1.95, W + .03, 2.08), (-1, 0, 0), (0, 0, 1), .80, bend=True)
    # front wall and rolled-up rear curtain
    t.panel((X1 - .03, -W + .05, Z0), (X1 - .03, W - .05, Z0), (X1 - .03, W - .05, 2.30), (X1 - .03, -W + .05, 2.30), .01, CANVAS.dark(.8), e=0)
    with t.on((X1 - .03, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.plate([(W - .05, 2.28), (W - .10, 2.54), (W - .27, 2.74), (W - .62, 2.85), (0, 2.885), (-W + .62, 2.85), (-W + .27, 2.74), (-W + .10, 2.54), (-W + .05, 2.28)], .01, CANVAS.dark(.8), e=0, z=-.01)
    t.tube([(X0 + .01, y, 2.66 + .05 * math.cos(y * 1.3) - .02 * abs(math.sin(y * 9))) for y in [-.95 + 1.9 * i / 12 for i in range(13)]], .085, CANVAS.dark(.85), 10)
    for y in (-.5, .5):
        t.tube([(X0 - .09, y, 2.72), (X0 - .09, y, 2.56), (X0 - .085, y, 2.40)], .009, LEATHER, 4)
    # benches
    for s in t.sides():
        for i in range(3):
            t.box(X0 + .1, X1 - .1, .68 + i * .13, .79 + i * .13, 1.655, 1.68, WOOD, e=.006)
        for x in (-3.3, -2.0, -.7, .2):
            t.box(x - .02, x + .02, .72, 1.05, 1.25, 1.655, DARK, e=.004)


def spare(t):
    t.tube([(.62, -1.02, 1.15), (.48, -1.10, 1.25), (.48, -1.10, 2.75)], .045, S("rust", (.16, .15, .13), wear=0), 10, bend=.08)            # exhaust up behind the cab
    with t.at(.48, -1.10, 0):
        t.turn([(.05, 1.42), (.085, 1.46), (.085, 2.16), (.05, 2.20)], S("rust", (.16, .15, .13), wear=0), 16)
        t.turn([(.094, 1.52), (.094, 2.10)], STEEL.but(col=(.30, .29, .27)), 16, arc=(200, 340), caps=False)
        with t.at(0, 0, 2.75, pitch=35):
            t.turn([(.055, 0), (.055, .012), (0, .016)], STEEL, 10)


@model(7.6)
def lorry(t):
    """6x6 lorry with canvas cover, complete with wheels"""
    chassis(t), tank_side(t), nose(t), cab(t), back(t), tarp(t), spare(t)
    for x, _ in AX:
        for s in (1, -1):
            t.wheel(x, s * 1.0, R, R, .34, CAMO.but(look=0, col=(.095, .098, .048)), side=s)
    t.solid([(x, y, z) for x in (-3.7, .45) for y in (-1.22, 1.22) for z in (.5, 2.9)])
    t.solid([(x, y, z) for x in (.45, 1.78) for y in (-1.15, 1.15) for z in (.5, 2.75)])
    t.solid([(x, y, z) for x in (1.78, 3.6) for y in (-1.2, 1.2) for z in (.4, 1.8)])
