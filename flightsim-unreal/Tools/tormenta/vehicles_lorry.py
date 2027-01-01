"""Heavy bonneted 6x6 lorry and its versions. Same places of wheels, seats and load floor as SM_FortLorry_* (fort_vehicles.json), so it can replace
them. Models ending in _body are without wheels: the game turns and steers lorry_wheel in the places WHEELS."""
import math

from mathutils import Vector

from kit import (BLACKP, BURLAP, CAMO, CANVAS, CANVASC, DARK, GLASS, LAMP, LAMPO, LAMPR, OLIVE, PANE, PLASTIC, PLY, RED, RUBBER, S, STEEL, TREAD, WHITE, WOOD, YELLOW, inset,
                 model, rect, soften)

LEATHER = S("plastic", (.10, .052, .028), wear=0)
INSIDE = S("paint", (.085, .090, .050), wear=.3)
ROPE = S("burlap", (.55, .47, .32), wear=0)
WEB = S("canvas", (.13, .115, .075), wear=0)
BRASS = S("steel", (.55, .36, .11), wear=0)
DUCKY = S("plastic", (.86, .50, .035), wear=0)
STICK = S("plastic", (.215, .135, .070), wear=0)                        # round wood: boards would run around it
OAK = S("wood", wear=0)
HOOP = S("rust", (.16, .15, .13), wear=0)
MAHOGANY = S("painted_wood", (.20, .062, .022), wear=0)
BEAK = S("plastic", (.75, .17, .02), wear=0)
AX = ((2.55, True), (-1.35, False), (-2.65, False))
R = .56


def arc(x, z, r, a0, a1, n):
    return [(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), z + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def chassis(t):
    for s in t.sides():
        t.prism([(-3.62, .80), (-3.0, .76), (2.0, .76), (2.4, .82), (3.42, .82), (3.42, 1.0), (-3.62, 1.0)], .36, .43, DARK, e=.008)
    for x in (-3.5, -2.0, -.9, .3, 1.5, 3.2):
        t.box(x - .05, x + .05, -.40, .40, .80, .96, DARK, e=0)
    for x, steer in AX:
        t.rod((x, -.86, R), (x, .86, R), .07, DARK, 10)
        t.ball((x, .05 if steer else 0, R), .19, DARK, 12, squash=(1, .8, 1))
        for s in t.sides():
            for i in range(5):                                    # leaf spring
                L = .58 - .09 * i
                t.tube([(x + L * q, .50, R + .13 - .018 * i + (.17 - .012 * i) * q * q) for q in (-1, -.4, .4, 1)], .016, DARK, 4)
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
    t.grid(skin, 8, 14, st, thick=.008, back=DARK)
    if t.lod == 2:
        t.grid(lambda u, v: skin(1 - u, v), 4, 14, DARK)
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
    flare = [(2.06, .782, 1.852, .037), (1.96, .815, 1.858, .036), (1.87, .88, 1.862, .033), (1.805, .97, 1.862, .025), (1.772, 1.085, 1.842, .004)]
    t.loft([ring(x, w, 1.02, z + .004, .19, l) for x, w, z, l in flare[::-1]], CAMO, caps=(False, False), smooth=60)      # the scuttle widens to the cab
    t.tube([(2.07, 0, 1.888), (2.60, 0, 1.845), (3.0, 0, 1.79), (3.25, 0, 1.738)], .009, CAMO, 6)                      # hinge of the bonnet
    for s in t.sides():
        # pressed louvres in the side of the bonnet
        with t.on((2.95, .664, 1.20), (-1, .125, 0), (0, 0, 1)):
            for i in range(9 if t.lod == 0 else 0):
                x = .14 + i * .085
                t.grid(lambda u, v: (x + .05 * u, .02 + .34 * v, .004 + .022 * math.sin(math.pi * min(1, u * 1.15)) * (1 - abs(2 * v - 1) ** 6)), 3, 4, CAMO)
                t.box(x + .046, x + .052, .04, .34, .0, .006, BLACKP.but(shade=.3), e=0)
            for x in (.30, .78):
                t.box(x - .02, x + .02, .41, .50, .0, .022, STEEL, e=.006)
                t.tube([(x, .38, .010), (x, .44, .035), (x, .49, .024)], .008, STEEL, 5)
        fender(t, 2.55, .74, .66, 1.215, 8, 158)
        # running board and its flank between wing and cab
        t.grid(lambda v, u: (1.865 - .05 * u, .76 + .44 * v, .82 - .28 * u * u), 2, 4, CAMO, thick=.01)
        t.prism([(1.83, .56), (1.83, 1.04), (.62, 1.04), (.62, .56)], .70, .76, DARK, e=0)
        with t.on((1.84, .785, .56), (-1, 0, 0), (0, 0, 1)):                                       # battery box with a foothold
            hole = rect(.16, .50, .25, .40, .03)
            t.plate(rect(0, 1.24, .01, .47, .03), .02, CAMO, e=.008, z=-.02, holes=[hole])
            t.plate(inset(hole, -.022), .014, CAMO, e=.006, holes=[hole], back=False)
            t.plate(rect(.64, 1.16, .07, .41, .04), .014, CAMO, e=.007, back=False)
            for x in (.74, 1.06):
                t.box(x - .022, x + .022, .33, .40, .012, .034, STEEL, e=.005)
            t.decal("s_24v", (.90, .20, .016), (1, 0, 0), (0, 1, 0), .24)
        t.box(.62, 1.86, .76, 1.20, .545, .575, TREAD, e=.008)
        t.tube([(1.86, .78, .555), (1.86, 1.20, .555), (.62, 1.20, .555), (.62, .78, .555)], .022, CAMO, 7, bend=.05)
        for x in (.75, 1.70):
            t.prism([(x - .03, .50), (x + .03, .50), (x + .03, .545), (x - .03, .545)], .44, 1.16, DARK, e=.006)
        # lamps on the mudguard, in a guard of bars
        with t.at(3.02, .90, 1.34):
            t.rod((-.02, 0, -.20), (-.02, 0, -.06), .035, CAMO, 10)
            t.turn([(.03, -.17), (.085, -.12), (.115, -.04), (.122, .02), (.122, .045), (.108, .055), (.100, .035), (0, .025)], CAMO, 16, axis="x", sts=[CAMO] * 5 + [STEEL, LAMP])
            if t.lod == 0:
                for a in (-.055, .0, .055):
                    t.tube([(.0, a, .122), (.075, a, .105), (.105, a, .05), (.105, a, -.05), (.075, a, -.105), (.0, a, -.122)], .005, DARK, 4)
        with t.at(2.86, 1.10, 1.285):
            t.turn([(.035, -.05), (.045, 0), (.045, .03), (0, .04)], CAMO, 12, axis="x", sts=[CAMO, CAMO, LAMPO])
        t.rod((2.55, 1.12, 1.26), (2.62, 1.19, 1.62), .006, BLACKP, 5)                              # width marker
        t.ball((2.62, 1.19, 1.63), .022, S("plastic", (.7, .68, .6), wear=0), 8)
    # bumper, winch, hooks
    Q = [(-1.21, 3.20, 3.26, .80, .93, .012), (-1.18, 3.24, 3.38, .76, .95, .018), (-1.08, 3.34, 3.50, .72, .97, .022), (-.96, 3.40, 3.57, .70, .98, .026)]      # swept-back ends
    Q += [(-y, *q) for y, *q in reversed(Q)]
    t.loft([[(a, y, z0), (a, y, z1), (b - c, y, z1), (b, y, z1 - c), (b, y, z0 + c), (b - c, y, z0)] for y, a, b, z0, z1, c in Q], CAMO, smooth=40)
    for s in t.sides():
        t.decal("stripes", (3.573, .69, .84), (0, 1, 0), (0, 0, 1), .50, .13)
        t.tube([(3.56, .34, .92), (3.70, .34, .92), (3.70, .34, .80), (3.62, .34, .78)], .017, RED, 6, bend=.045)
        t.box(3.555, 3.58, .29, .39, .87, .97, RED, e=.006)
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
        with t.on((X1 + .005, W - .01, ZB), (-1, 0, 0), (0, -lean / .78, 1)):
            t.plate([(0, 0), (1.205, 0), (1.205, .784), (.19, .784)], .03, CAMO.but(shade=.7), e=0, z=-.03, holes=[[(.10, .05), (1.12, .05), (1.12, .72), (.25, .72)]])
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
    t.grid(roof, 13, 14, CAMO, smooth=55)
    t.panel((X0, W - lean, ZR - .03), (X0, -W + lean, ZR - .03), (X1 - .18, -W + lean, ZR - .03), (X1 - .18, W - lean, ZR - .03), .01, INSIDE, e=0)
    e = [(X0 - .035, -W + lean - .032), (X1 - .15, -W + lean - .032), (X1 - .15, W - lean + .032), (X0 - .035, W - lean + .032)]
    t.tube([(x, y, ZR - .012) for x, y in e], .016, CAMO, 6, bend=.08, closed=True)
    with t.at(1.35, .55, ZR + .15):                                  # ventilator and horn
        t.box(-.14, .14, -.12, .12, -.03, .035, CAMO, e=.02)
    with t.at(1.62, -.62, ZR + .13):
        t.turn([(.018, -.34), (.020, -.08), (.035, -.02), (.065, .03), (.070, .035), (.05, .02), (0, .0)], STEEL, 14, axis="x", caps=False)
    t.tube([(.80 + .012 * math.sin(i * 2.2), -.86 + 1.72 * i / 12, ZR + .195) for i in range(13)], [.07] + [.108 + .012 * math.sin(i * 2.7) for i in range(1, 12)] + [.07], CANVASC.but(scale=.6), 12)      # rolled camouflage net
    for y in (-.55, 0, .55):
        t.tube([(.80 + .126 * math.cos(a), y, ZR + .195 + .126 * math.sin(a)) for a in [math.radians(-40 + 32.5 * i) for i in range(9)]], .010, LEATHER, 4)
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


def rear(t):
    """what every version has behind the cab: cross bar with lamps, mud flaps, towing jaw, mudguard over both rear wheels"""
    path = [(-3.33, .60), (-3.33, .80), (-3.26, 1.00), (-3.12, 1.12), (-2.90, 1.165), (-1.10, 1.165), (-.88, 1.12), (-.74, 1.00), (-.67, .80), (-.67, .60)]
    for s in t.sides():
        t.loft([[(x, 1.20, z), (x, .80, z)] for x, z in path], CAMO.but(shade=.9), close=False, smooth=50)
        t.loft([[(x + .008 * (1 if x < -2 else -1), y, z - .008) for y in (.80, 1.20)] for x, z in path], DARK, close=False, smooth=50)
        t.tube([(x, 1.195, z - .006) for x, z in path], .012, CAMO, 5)
        t.box(-3.345, -3.325, .82, 1.18, .30, .72, RUBBER, e=.004)
        with t.at(-3.66, .98, .94):
            t.box(-.03, .04, -.18, .16, -.07, .07, DARK, e=.010)
            for y, l in ((-.105, LAMPR), (.0, LAMPO), (.10, LAMP)):
                with t.at(-.028, y, 0):
                    t.turn([(.036, -.010), (.040, -.020), (.047, -.018), (.047, .0)], STEEL, 10, axis="x", caps=False)
                    t.ball((-.006, 0, 0), .037, l, 8, squash=(.4, 1, 1))
        t.tube([(-3.70, .44, .88), (-3.84, .44, .88), (-3.84, .44, .78), (-3.74, .44, .76)], .017, RED, 6, bend=.04)
    t.box(-3.70, -3.58, -1.14, 1.14, .82, 1.04, DARK, e=.012)
    t.box(-3.78, -3.68, -.10, .10, .83, 1.00, DARK, e=.02)            # towing jaw
    t.tube([(-3.76, -.07, .91), (-3.90, -.07, .91), (-3.90, .07, .91), (-3.76, .07, .91)], .022, DARK, 8, bend=.05)
    t.rod((-3.84, 0, .82), (-3.84, 0, 1.02), .016, STEEL, 8)


XR, XF, W, Z = -3.62, .42, 1.20, 1.25                                 # load bed: rear, front, half width, floor


def deck(t, st=None):
    """load floor on cross members; st: steel plate instead of planks"""
    for x, w in ((-3.45, 1.15), (-2.65, .78), (-2.0, 1.15), (-1.35, .78), (-.5, 1.15), (.25, 1.15)):
        t.box(x - .04, x + .04, -w, w, 1.0, 1.168, DARK, e=0)
    if st:
        t.box(XR + .03, XF - .03, -W + .03, W - .03, 1.172, Z, st, e=.006)
    for i in range(0 if st else 12):
        y = -W + .03 + i * .195
        t.box(XR + .03, XF - .03, y, y + .188, 1.172, Z - .005 + t.rnd.uniform(0, .006), WOOD, e=.005, skip="b")
    for s in t.sides():
        t.box(XR, XF, W - .03, W, 1.13, 1.238, CAMO, e=.012)
    for x0, x1 in ((XR, XR + .03), (XF - .03, XF)):
        t.box(x0, x1, -W + .03, W - .03, 1.13, 1.238, CAMO, e=.01)


def boards(t):
    """drop sides of pressed steel, tailboard with chains"""
    for s in t.sides():
        for x0, x1 in ((XR + .05, -1.64), (-1.58, XF - .05)):
            with t.on((x1, W, 1.24), (-1, 0, 0), (0, 0, 1)):
                L = x1 - x0
                t.plate(rect(0, L, 0, .50, .02), .028, CAMO, e=.010, z=-.028)
                for y in (.10, .25, .40):
                    t.plate(rect(.10, L - .10, y - .032, y + .032, .032, 3), .014, CAMO, e=.006, back=False)
                for x in (.22, L - .22):
                    t.box(x - .03, x + .03, -.06, .045, .0, .020, CAMO, e=.005)
                    t.rod((x - .05, -.02, .016), (x + .05, -.02, .016), .014, STEEL, 7)
        for x in (XR + .02, -1.61, XF - .02):
            t.box(x - .028, x + .028, W - .035, W + .018, 1.14, 1.80, CAMO, e=.008)
            t.tube([(x + .03, W + .022, 1.60), (x - .05, W + .030, 1.60), (x - .05, W + .030, 1.50)], .009, STEEL, 5)      # bolt that holds the sides
        t.tube([(XR + .05, W - .06, 1.70), (XR - .02, W - .14, 1.56), (XR - .045, W - .16, 1.44)], .011, STEEL, 5)
    t.panel((XF - .05, W - .03, Z), (XF - .05, -W + .03, Z), (XF - .05, -W + .03, 1.78), (XF - .05, W - .03, 1.78), .03, CAMO, e=.01)
    with t.on((XR, 0, 1.24), (0, -1, 0), (0, 0, 1)):
        t.plate(rect(-W + .03, W - .03, 0, .50, .02), .028, CAMO, e=.010)
        for y in (.10, .25, .40):
            t.plate(rect(-W + .16, W - .16, y - .032, y + .032, .032, 3), .014, CAMO, e=.006, z=.028, back=False)
        t.decal("t214", (.62, .25, .046), (1, 0, 0), (0, 1, 0), .62)


def tarp(t):
    """canvas over bows: sags between them, pulled down at the side by a rope, belted at the bows"""
    X0, X1, W1, Z0, ZT = -3.66, .46, 1.240, 1.56, 2.92
    bows = [X0 + .05, -2.66, -1.62, -.58, X1 - .05]
    N = 8                                                             # columns of cloth from bow to bow
    cols = [X0] + [bows[i] + (bows[i + 1] - bows[i]) * k / N for i in range(4) for k in range(N)][1:] + [X1]

    def prof(v):                                                      # around the arch: side up, over, side down
        pts = [(W1 + .004, Z0), (W1 + .002, 2.20), (W1 - .06, 2.52), (W1 - .24, 2.76), (W1 - .60, 2.88), (0, ZT), (-W1 + .60, 2.88), (-W1 + .24, 2.76), (-W1 + .06, 2.52), (-W1 - .002, 2.20), (-W1 - .004, Z0)]
        s = v * (len(pts) - 1)
        i = min(int(s), len(pts) - 2)
        f = s - i
        p0, p1, p2, p3 = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(len(pts) - 1, i + 2)]
        return tuple(.5 * (2 * p1[k] + (p2[k] - p0[k]) * f + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * f * f + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * f ** 3) for k in (0, 1))

    def cloth(x, v, out=0.0):
        y, z = prof(1 - v)
        i = max(0, min(3, sum(b <= x for b in bows) - 1))
        q = max(0, min(1, (x - bows[i]) / (bows[i + 1] - bows[i])))
        m = math.sin(math.pi * q)
        sag = m ** .7 * (.060 + .016 * math.sin(i * 2.3 + v * 5))
        top = max(0, min(1, (z - 2.45) / .4))
        low = max(0, min(1, (z - 1.6) / .35))
        pull = math.sin(math.pi * 2 * q + (z - 2.1) * 4.5) * .016 * low * (1 - top) * m      # slanting folds from bow to bow
        side = -1 if y < 0 else 1
        hem = -.022 * math.cos(math.pi * 4 * q) * (1 - low) * (v in (0, 1))
        r = math.hypot(y, z - 2.0) or 1
        return (x, y - side * (sag * (1 - top) * low + pull) + out * y / r, z - sag * top * 1.15 + hem + out * max(0, z - 2.0) / r)
    at = lambda u: cols[0] + (cols[-1] - cols[0]) * u if t.lod else cols[round(u * (len(cols) - 1))]      # noqa: E731
    t.grid(lambda u, v: cloth(at(u), v), len(cols) - 1, 20, CANVAS, smooth=75)
    t.grid(lambda u, v: cloth(X0 + (X1 - .05 - X0) * u, 1 - v, (-.022, -.06, -.12)[t.lod]), 16, 14, CANVAS.dark(.45), smooth=75)      # lining
    for x in (X0, X1):
        t.tube([cloth(x, i / 20, -.011) for i in range(21)], .014, CANVAS, 5)
    for x in bows[:-1] if t.lod == 0 else ():
        t.tube([(x + .015, prof(i / 10)[0] * .968, prof(i / 10)[1] - .045) for i in range(11)], .018, STEEL.but(col=(.3, .29, .26)), 5)
    for x in bows[1:-1] if t.lod == 0 else ():                        # webbing straps with a buckle
        t.grid(lambda u, v: cloth(x - .025 + .05 * u, v, .006), 1, 24, WEB, smooth=75)
        for s in t.sides():
            t.box(x - .034, x + .034, W1 + .004, W1 + .022, 1.66, 1.73, STEEL, e=.005)
            t.box(x - .02, x + .02, W1 + .002, W1 + .010, 1.40, 1.60, WEB, e=0)
    for s in t.sides():
        if t.lod == 0:                                                # rope from the eyelets of the hem to hooks on the drop sides
            P = []
            for i in range(4):
                for k in (0, .25, .5, .75):
                    x = bows[i] + (bows[i + 1] - bows[i]) * k
                    P.append((x, W1 + .016, 1.585) if k in (0, .5) else (x, W + .030, 1.44))
                    if k in (.25, .75):
                        t.box(x - .012, x + .012, W - .002, W + .034, 1.425, 1.437, STEEL, e=0)
            t.tube(P, .006, ROPE, 4)
        t.decal("emblem", (-.10, W1 + .03, 2.08), (-1, 0, 0), (0, 0, 1), .50, bend=True)
        t.decal("t214", (-2.14, W1 + .03, 2.08), (-1, 0, 0), (0, 0, 1), .72, bend=True)
    if t.lod == 0:                                                    # mended with what was there
        t.grid(lambda u, v: cloth(-1.40 + .34 * u, .09 + .09 * v, .004), 5, 4, CANVAS.but(col=(.36, .15, .06), scale=.7), smooth=75)
    # front wall and rolled-up rear curtain
    with t.on((X1 - .04, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.plate([(prof(i / 20)[0] * .992, prof(i / 20)[1] - (.006 if 0 < i < 20 else 0)) for i in range(21)], .012, CANVAS.dark(.8), e=0, z=-.012)
    t.tube([(X0 + .03, y, 2.68 + .05 * math.cos(y * 1.3) - .02 * abs(math.sin(y * 9))) for y in [-.98 + 1.96 * i / 12 for i in range(13)]], [.06] + [.085 + .008 * math.sin(i * 2.4) for i in range(11)] + [.06], CANVAS.dark(.85), 10)
    for y in (-.5, .5):
        t.tube([(X0 - .065, y, 2.78), (X0 - .070, y, 2.60), (X0 + .02, y, 2.575)], .010, LEATHER, 4)
        t.tube([(X0 - .066, y, 2.60), (X0 - .072, y, 2.40)], .009, LEATHER, 4)
    # benches
    for s in t.sides():
        for i in range(3):
            t.box(X0 + .1, X1 - .1, .68 + i * .13, .79 + i * .13, 1.655, 1.68, WOOD, e=.006)
        for x in (-3.3, -2.0, -.7, .2):
            t.box(x - .02, x + .02, .72, 1.05, 1.25, 1.655, DARK, e=0)


def spare(t):
    t.tube([(.62, -1.02, 1.15), (.48, -1.10, 1.25), (.48, -1.10, 2.75)], .045, S("rust", (.16, .15, .13), wear=0), 10, bend=.08)            # exhaust up behind the cab
    with t.at(.48, -1.10, 0):
        t.turn([(.05, 1.42), (.085, 1.46), (.085, 2.16), (.05, 2.20)], S("rust", (.16, .15, .13), wear=0), 16)
        t.turn([(.086, 1.52), (.096, 1.52), (.096, 2.10), (.086, 2.10)], STEEL.but(col=(.30, .29, .27)), 16, arc=(200, 340), caps=False)
        with t.at(0, 0, 2.75, pitch=35):
            t.turn([(.055, 0), (.055, .012), (0, .016)], STEEL, 10)


WHEELS = [(x, s * 1.0) for x, _ in AX for s in (1, -1)]
RIM = OLIVE.but(col=(.095, .098, .048))


def tyre(t, x, y, side=1, r=R, w=.34, lugs=17, rim=RIM, z=None):
    """wheel with cross-country tyre, outside towards side * y"""
    h, b, ri = w / 2, r * (.955 if t.lod == 0 else .985), r * .56
    with t.at(x, y, r if z is None else z, flip=side < 0):
        t.turn([(ri, -h * .72), (ri * 1.05, -h * .9), (b * .80, -h), (b * .95, -h * .93), (b, -h * .72), (b, h * .72), (b * .95, h * .93), (b * .80, h), (ri * 1.05, h * .9), (ri, h * .72)], RUBBER, 26, axis="y", caps=False, smooth=45)
        t.turn([(0, h * .88), (ri * .18, h * .84), (ri * .20, h * .58), (ri * .41, h * .50), (ri * .43, h * .36), (ri * .84, h * .22), (ri * .90, h * .43), (ri * .97, h * .84), (ri * 1.03, h * .80)], rim, 20, axis="y", caps=False, smooth=35)
        t.turn([(0, -h * .32), (ri * .7, -h * .32), (ri, -h * .76), (ri, -h * .30)], DARK, 16, axis="y", caps=False)
        if t.lod:
            return
        for i in range(8):                                            # nuts, holes in the disc as dark insets
            a, c = math.pi / 4 * i, math.pi / 4 * (i + .5)
            with t.on((ri * .30 * math.sin(a), h * .52, ri * .30 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                t.turn([(r * .028, 0), (r * .024, r * .05)], STEEL, 5, smooth=0)
            n = Vector((math.sin(c) * .2, 1, math.cos(c) * .2))
            with t.on((ri * .66 * math.sin(c), h * .30 + .004, ri * .66 * math.cos(c)), (math.cos(c), 0, -math.sin(c)), n.cross(Vector((math.cos(c), 0, -math.sin(c))))):
                t.poly([(r * .055 * math.cos(q), r * .055 * math.sin(q), 0) for q in [math.pi / 4 * k for k in range(8)]], BLACKP.but(shade=.4))
        for i in range(lugs):
            for s in (-1, 1):
                a, da = 2 * math.pi * (i + (.5 if s > 0 else 0)) / lugs, math.pi / lugs * .52
                sk = .5 * 2 * math.pi / lugs
                rows = [[(q * math.sin(a + k + o), s * h * f, q * math.cos(a + k + o)) for q, o in ((lo, -da), (hi, -da * .8), (hi, da * .8), (lo, da))]
                        for f, k, lo, hi in ((.04, sk, b, r), (.74, 0, b, r), (1.0, -sk * .12, b * .87, r * .93))]
                t.begin()
                for A, B in zip(rows[:-1], rows[1:]):
                    for j in range(3):
                        f = [A[j], A[j + 1], B[j + 1], B[j]]
                        t.poly(f if s > 0 else f[::-1], RUBBER, smooth=30)
                t.poly(rows[0][::-1] if s > 0 else rows[0], RUBBER)
                t.poly(rows[-1] if s > 0 else rows[-1][::-1], RUBBER)
                t.end()


def truck(t, *parts, wheels=True):
    """chassis and cab with these parts behind the cab"""
    for f in (chassis, tank_side, nose, cab, spare, rear, *parts):
        f(t)
    for x, y in WHEELS if wheels else ():
        tyre(t, x, y, side=y)
    t.solid([(x, y, z) for x in (.45, 1.78) for y in (-1.15, 1.15) for z in (.5, 2.75)])
    t.solid([(x, y, z) for x in (1.78, 3.6) for y in (-1.2, 1.2) for z in (.4, 1.8)])


def block(t, z):
    t.solid([(x, y, q) for x in (-3.7, .45) for y in (-1.22, 1.22) for q in (.5, z)])


def covered(t):
    deck(t), boards(t), tarp(t), block(t, 2.9)


@model(7.6)
def lorry(t):
    """6x6 lorry with canvas cover and benches, complete with wheels"""
    truck(t, covered)


@model(7.6)
def lorry_body(t):
    """lorry without its wheels"""
    truck(t, covered, wheels=False)


@model(1.12)
def lorry_wheel(t):
    """wheel of all lorries: origin in the middle, rim outwards to +y"""
    t.floor = False
    tyre(t, 0, 0, z=0)


# ------------------------------------------------------------------ things that lie, stand and hang about; also for the trailers
def locker(t, x0, x1, z0, z1, y, deep, n=1, st=CAMO, sign=None):
    """tool locker whose n doors open to +y"""
    t.box(x0, x1, y - deep, y, z0, z1, st, e=.014)
    w = (x1 - x0) / n
    for i in range(n):
        with t.on((x1 - i * w, y, z0), (-1, 0, 0), (0, 0, 1)):
            h = z1 - z0
            t.plate(rect(.03, w - .03, .03, h - .03, .03), .012, st, e=.006, back=False)
            t.box(w / 2 - .035, w / 2 + .035, h - .10, h - .05, .012, .030, STEEL, e=.005)
            for x in (.12, w - .12):
                t.rod((x - .035, .03, .014), (x + .035, .03, .014), .010, STEEL, 6)
            if sign and i == 0:
                t.decal(sign, (w / 2, h * .45, .013), (1, 0, 0), (0, 1, 0), min(.5, w - .12))


def jerrycan(t, x, y, z, yaw=0, st=OLIVE):
    """20 litre can, 0.35 x 0.16 x 0.47"""
    with t.at(x, y, z, yaw=yaw):
        t.prism(soften([(-.17, 0), (.17, 0), (.17, .40), (.06, .43), (-.17, .43)], .035, 2), -.08, .08, st, e=.018)
        for s in t.sides():
            with t.on((0, .08, 0), (-1, 0, 0), (0, 0, 1)):
                for a, b in (((-.11, .08), (.11, .34)), ((-.11, .34), (.11, .08))):
                    t.tube([(*a, .0), (*b, .0)], .010, st, 5)
        for y2 in (-.05, 0, .05):
            t.tube([(-.13, y2, .425), (-.12, y2, .465), (.02, y2, .465), (.03, y2, .425)], .008, st, 5)
        t.rod((.115, 0, .40), (.14, 0, .45), .028, STEEL, 8)


def bucket(t, x, y, z, st=STEEL, r=.15, h=.28, tilt=0, full=None):
    with t.at(x, y, z, roll=tilt):
        t.turn([(0, .012), (r * .72, .012), (r * .97, h), (r * 1.05, h + .006), (r * 1.05, h - .012), (r, h - .012), (r * .75, 0), (0, 0)][::-1], st, 14, caps=False)
        t.tube([(r * math.cos(a), .01, h - .02 - r * .55 * math.sin(a)) for a in [math.pi * i / 8 for i in range(9)]], .005, DARK, 4)
        if full:
            t.turn([(r * .90, h * .78), (0, h * .80)], full, 14, caps=False)


def coil(t, r, turns, d, st, seg=14, axis="z"):
    """hose or rope lying in rings; r = radius of the ring, d = of the hose"""
    P = []
    for i in range(turns * seg + 1):
        a, k = 2 * math.pi * i / seg, i / seg
        q = r + d * 1.1 * math.sin(k * 2.4)
        P.append((q * math.cos(a), q * math.sin(a), d + k * d * 1.35))
    t.tube(P if axis == "z" else [(c, a, b) if axis == "x" else (a, c, b) for a, b, c in P], d, st, 6)


def ladder(t, a, b, w, n, st=STEEL, r=.018, across=(0, 1, 0)):
    """two rails from a to b (middle of the foot and of the head), w apart along across, n rungs"""
    def P(q, s):
        return tuple(a[i] + (b[i] - a[i]) * q + across[i] * s * w / 2 for i in range(3))
    for s in (-1, 1):
        t.tube([P(0, s), P(1, s)], r, st, 7)
    for i in range(n):
        t.rod(P((i + .5) / n, -1), P((i + .5) / n, 1), r * .8, st, 6)


def crate(t, x, y, z, L, B, H, yaw=0, sign=None, lid=True, st=WOOD):
    """box of boards with frames at the ends; lid=False: open"""
    with t.at(x, y, z, yaw=yaw):
        a, b = L / 2, B / 2
        if lid:
            t.box(-a + .02, a - .02, -b + .02, b - .02, .03, H - .03, st, e=0, skip="t")
            t.box(-a, a, -b, b, H - .03, H, st, e=.006)
        else:
            for q in t.sides():
                t.box(-a + .02, a - .02, b - .04, b - .02, .03, H, st, e=0)
            for q in (-1, 1):
                t.box(min(q * (a - .02), q * (a - .04)), max(q * (a - .02), q * (a - .04)), -b + .04, b - .04, .03, H, st, e=0)
            t.box(-a + .04, a - .04, -b + .04, b - .04, .03, .05, st, e=0)
        for q in t.sides():
            for x0 in (-a, a - .09):
                t.box(x0, x0 + .09, b - .02, b, .0, H - .03 * lid, st, e=.005)
            t.box(-a + .09, a - .09, b - .02, b, .0, .09, st, e=.005)
            t.box(-a + .09, a - .09, b - .02, b, H - .03 * lid - .09, H - .03 * lid, st, e=.005)
            if sign:
                t.decal(sign, (0, b - .018, H * .48), (-1, 0, 0), (0, 0, 1), L * .74)


def blob(t, fn, nu, nv, st, smooth=80):
    """closed body from fn(u around, v from below to above)"""
    nu, nv = max(6, round(nu * (1, .6, .4)[t.lod])), max(4, round(nv * (1, .6, .5)[t.lod]))
    t.loft([[fn(i / nu, .03 + .94 * j / nv) for i in range(nu)] for j in range(nv + 1)], st, smooth=smooth)


def duck(t, x, y, z, s=1.0, yaw=0, n=1.0, st=DUCKY):
    """rubber duck, s = its length"""
    def body(u, v):
        a, q = 2 * math.pi * u, math.radians(-90 + 180 * v)
        c = max(0, math.cos(q)) ** .85
        px, py, pz = .50 * c * math.cos(a), .385 * c * math.sin(a) * (1 - .12 * math.cos(a)), .29 + .30 * math.sin(q)
        if px < -.12:
            pz += (-.12 - px) ** 1.6 * 1.25 * (.5 + .5 * math.sin(q)) ** .5
        return (px, py, max(pz, .025 * (1 - c)))
    with t.at(x, y, z, yaw=yaw, scale=s):
        blob(t, body, round(22 * n), round(12 * n), st)
        t.ball((.25, 0, .735), .245, st, max(8, round(20 * n)), squash=(1, .96, .98))
        t.tube([(.25 + .17 * math.cos(a), .165 * math.sin(a), .535) for a in [i * math.pi / 8 for i in range(16)]], .035, st, 6, closed=True) if n > .8 else None
        for w in t.sides():
            def wing(u, v):
                a, q = 2 * math.pi * u, v
                px, pz = -.07 + .27 * q * math.cos(a) * (1.12 if math.cos(a) < 0 else 1), .36 + .15 * q * math.sin(a) + (.10 * q if math.cos(a) < 0 else 0) * -math.cos(a)
                return (px, .33 + .09 * (1 - q * q) ** .5 - .03 * q, pz)
            t.loft([[wing(-i / 14, q) for i in range(14)] for q in ((1, .8, .5, .15) if t.lod == 0 else (1, .4))], st, smooth=80)
            t.ball((.43, .115, .80), .036, BLACKP, 8)
            if n > .8:
                t.ball((.458, .125, .815), .012, WHITE, 6)
        t.ball((.475, 0, .735), .125, BEAK, max(8, round(14 * n)), squash=(1.05, 1.0, .30))
        t.ball((.455, 0, .685), .10, BEAK, max(8, round(14 * n)), squash=(1.0, .95, .28))


def load(t, *parts):
    deck(t), boards(t)
    for f in parts:
        f(t)
    block(t, 2.4)


# ------------------------------------------------------------------ open lorry
def giant_duck(t):
    """the great secret of the island, roped down, and its small relations in crates"""
    S_ = 1.95
    with t.at(-2.05, 0, Z):
        duck(t, 0, 0, .09, S_, n=1.35)
        for a in range(10):                                           # mat of tyres' worth of sacks that keep it from rolling
            q = 2 * math.pi * a / 10 + .2
            t.bag(.96 * math.cos(q), .84 * math.sin(q), 0, yaw=math.degrees(q) + 90, L=.50, W=.26, H=.17)
        for q in t.sides():                                           # roped at the neck and at the tail
            t.tube([(.62, .33, 1.16), (1.02, 1.13, .46)], .014, ROPE, 5)
            t.tube([(-.90, .03, 1.26), (-1.48, 1.13, .46)], .014, ROPE, 5)
        t.tube([(.49 + .375 * math.cos(a), .365 * math.sin(a), 1.185) for a in [i * math.pi / 9 for i in range(18)]], .016, ROPE, 5, closed=True)
        with t.at(-.70, .16, 1.06):                                   # valve
            t.rod((0, 0, -.1), (-.02, .01, .05), .035, BEAK, 8)
    for x, y, yaw in ((.02, -.72, 2), (.0, .36, -3)):
        crate(t, x, y, Z, .62, .72 if y < 0 else 1.2, .52, yaw, sign=None)
    crate(t, .0, -.66, Z + .52, .60, .70, .46, 4, lid=False)
    crate(t, -.02, .40, Z + .52, .60, .86, .40, -5)
    with t.on((-.335, .42, Z + .72), (.06, -1, 0), (0, 0, 1)):
        t.decal("enten", (0, 0, .012), (1, 0, 0), (0, 1, 0), .66)
    for x, y, yaw, k in ((-.10, -.80, 200, .30), (.12, -.52, 140, .27), (-.14, -.46, 215, .27), (.13, -.84, 90, .28)):
        duck(t, x, y, Z + .52 + .25, k, yaw, n=.55)


def household(t):
    """the general moves house: bath, armchair, palm, clock, standard lamp"""
    red, gold = S("canvas", (.30, .035, .03), wear=0), BRASS
    enamel = S("plastic", (.74, .73, .67), wear=0)
    with t.at(-2.75, -.42, Z):                                        # bathtub on feet
        def tub(k, dz):
            return lambda u, v: ((.80 - .10 * (1 - v) ** 2 - k) * _sq(math.cos(2 * math.pi * u), .72) + .06 * v * (math.cos(2 * math.pi * u) < 0) * -1, (.39 - .13 * (1 - v) ** 2 - k) * _sq(math.sin(2 * math.pi * u), .72), .14 + dz + (.50 - dz) * v ** .8)
        t.grid(tub(0, 0), 26, 7, enamel, smooth=70)
        t.grid(lambda u, v: tub(.03, .05)(u, 1 - v), 26, 7, enamel, smooth=70)
        t.tube([tub(.012, 0)(i / 26, 1) for i in range(26)], .032, enamel, 7, closed=True)
        t.plate([(.70 * _sq(math.cos(a), .72) - .0, .26 * _sq(math.sin(a), .72)) for a in [2 * math.pi * i / 22 for i in range(22)]], .03, enamel, e=0, z=.13)
        for sx in (-.48, .48):
            for q in t.sides():
                t.tube([(sx, .22, .20), (sx * 1.1, .33, .12), (sx * 1.1, .31, .035), (sx * 1.1, .37, .025)], [.05, .035, .025, .03], gold, 7)
        t.tube([(.72, 0, .62), (.72, 0, .86), (.58, 0, .90), (.54, 0, .80)], .022, gold, 8, bend=.07)
        for q in t.sides():
            t.rod((.72, .10, .70), (.72, .10, .76), .035, enamel, 8)
        t.rod((.72, -.10, .68), (.72, .10, .68), .018, gold, 7)
        duck(t, -.20, .02, .47, .34, 30, n=.6)
        for i in range(7):                                            # foam, stowed wet
            t.ball((-.45 + .17 * i, .10 * math.sin(i * 2.1), .47), .13 + .03 * math.sin(i * 1.7), WHITE, 10, squash=(1, 1, .7))
    with t.at(-1.30, .46, Z, yaw=-155):                               # wing chair
        t.box(-.36, .38, -.40, .40, .14, .30, red, e=.03)
        t.box(-.26, .40, -.27, .27, .30, .47, red, e=.06)
        with t.at(-.30, 0, .30, pitch=-12):
            with t.on((.06, 0, 0), (0, 1, 0), (0, 0, 1)):
                t.plate(soften([(-.36, 0), (.36, 0), (.37, .72), (.20, .88), (-.20, .88), (-.37, .72)], .12, 4), .16, red, e=.05, z=-.16)
                for i in range(7 if t.lod == 0 else 0):
                    t.ball((-.20 + .20 * (i % 3) if i < 6 else 0, .30 + .22 * (i // 3), .0), .018, gold, 6)
        for q in t.sides():
            t.box(-.30, .36, .28, .42, .28, .58, red, e=.05)
            t.rod((-.26, .35, .60), (.38, .35, .60), .085, red, 12)
            t.box(-.34, .02, .33, .41, .55, .98, red, e=.035)
            for x in (-.30, .32):
                t.rod((x, .34, 0), (x, .34, .15), .022, STICK, 7, r2=.038)
    with t.at(-.02, -.62, Z):                                         # grandfather clock, lashed upright
        t.box(-.18, .18, -.25, .25, 0, .42, MAHOGANY, e=.012)
        t.box(-.14, .14, -.18, .18, .42, 1.42, MAHOGANY, e=.012)
        t.box(-.18, .18, -.25, .25, 1.42, 1.96, MAHOGANY, e=.012)
        t.prism([(-.19, 1.96), (.19, 1.96), (.19, 2.0), (-.19, 2.0)], -.27, .27, MAHOGANY, e=.01)
        with t.on((-.18, 0, 0), (0, -1, 0), (0, 0, 1)):
            with t.at(0, 1.69, 0):
                t.turn([(.215, 0), (.215, .016), (.190, .020), (.182, .008), (0, .008)], gold, 24, caps=False)
                t.decal("dial", (0, 0, .010), (1, 0, 0), (0, 1, 0), .35)
        with t.on((-.14, 0, 0), (0, -1, 0), (0, 0, 1)):
            t.plate(rect(-.12, .12, .52, 1.32, .03), .008, PANE, e=0)
            t.plate(rect(-.14, .14, .50, 1.34, .03), .016, MAHOGANY, e=.004, holes=[rect(-.11, .11, .53, 1.31, .03)])
            t.rod((0, 1.25, .012), (.03, .75, .012), .006, gold, 5)
            t.ball((.03, .72, .014), .05, gold, 12, squash=(1, 1, .25))
        with t.on((0, 0, 2.0), (0, 1, 0), (0, 0, 1)):                 # broken pediment
            for q in t.sides():
                t.plate([(.03, 0), (.27, 0), (.27, .05), (.10, .15), (.03, .13)], .10, MAHOGANY, e=.01, z=-.05)
    with t.at(.02, .55, Z):                                           # standard lamp
        t.turn([(.19, 0), (.19, .03), (.06, .06), (.022, .10), (.022, .75), (.035, .80), (.022, .85), (.018, 1.55), (.0, 1.56)], gold, 14, caps=False)
        t.turn([(.27, 1.34), (.15, 1.70)], S("canvas", (.62, .44, .20), wear=0), 18, caps=False)
        t.turn([(.27, 1.34), (.15, 1.70)][::-1], S("canvas", (.35, .25, .12), wear=0), 18, caps=False)
        for z, r in ((1.34, .272), (1.70, .152)):
            t.tube([(r * math.cos(a), r * math.sin(a), z) for a in [i * math.pi / 9 for i in range(18)]], .010, red, 5, closed=True)
        t.ball((0, 0, 1.50), .05, LAMP, 8)
    with t.at(-2.55, .68, Z):                                         # palm in its tub
        palm(t)
    with t.at(-.62, -.62, Z, yaw=8):                                  # carpet roll on two suitcases
        for i, (L, B, H, c) in enumerate(((.62, .44, .22, (.16, .07, .03)), (.52, .38, .18, (.10, .11, .06)))):
            z = (0, .22)[i]
            t.box(-L / 2, L / 2, -B / 2, B / 2, z, z + H, S("plastic", c, wear=0), e=.03)
            for x in (-L * .28, L * .28):
                t.box(x - .02, x + .02, -B / 2 - .004, B / 2 + .004, z - .0, z + H + .004, LEATHER, e=.003)
        t.tube([(-.07, -.02, .40), (-.07, -.02, .45), (.07, -.02, .45), (.07, -.02, .40)], .010, LEATHER, 6, bend=.03)
    t.tube([(-.20, -1.14, 1.72), (-.20, -.90, Z + 1.25), (-.20, -.34, Z + 1.25), (-.20, .6, 1.74), (-.20, 1.14, 1.72)], .010, ROPE, 5)


def _sq(v, k):
    return math.copysign(abs(v) ** k, v)


def palm(t, h=1.25, n=9, seed=3):
    """potted palm: woven tub, leaning trunk, feathered leaves"""
    rnd = t.rnd
    t.turn([(.20, 0), (.25, .18), (.26, .38), (.235, .385), (.23, .33), (0, .33)], BURLAP.but(col=(.30, .17, .07)), 16, caps=False, sts=[BURLAP.but(col=(.30, .17, .07))] * 4 + [S("earth", wear=0)])
    trunk = [(0, 0, .30), (.03, .01, .30 + h * .35), (.02, .03, .30 + h * .7), (-.02, .04, .30 + h)]
    t.tube(trunk, [.055, .045, .04, .045], S("rust", (.20, .13, .07), wear=0), 9)
    leaf = S("canvas", (.055, .115, .022), wear=0)
    for i in range(n):
        a, el = 360 * i / n + rnd.uniform(-12, 12), rnd.uniform(.25, .75)
        L = rnd.uniform(.75, .95)
        with t.at(-.02, .04, .30 + h, yaw=a):
            def mid(q):
                return (L * q * (1 - .18 * q), 0, L * (el * 1.3 * q - 1.15 * q * q))
            t.keep = True
            t.tube([mid(k / 6) for k in range(7)], [.012, .010, .009, .008, .006, .005, .003], leaf, 4)
            for k in range(1, 11 if t.lod == 0 else 5):
                q = k / (10.6 if t.lod == 0 else 4.6)
                w = .30 * math.sin(math.pi * (q * .88 + .10)) ** .7
                b = .034 if t.lod == 0 else .07
                p = mid(q)
                for s in (1, -1):                                     # leaflets seen from both sides
                    f = [(p[0] - b, 0, p[2]), (p[0] + b * .8, 0, p[2] - .01), (p[0] + w * .75, s * w, p[2] - w * .55)]
                    t.poly(f, leaf, smooth=0), t.poly(f[::-1], leaf.dark(.8), smooth=0)
            t.keep = False


@model(7.6)
def lorry_open(t):
    """lorry with low drop sides; carries the giant rubber duck"""
    truck(t, lambda t: load(t, giant_duck))


@model(7.6)
def lorry_open_body(t):
    """lorry_open without its wheels"""
    truck(t, lambda t: load(t, giant_duck), wheels=False)


@model(7.6)
def lorry_open_b(t):
    """lorry with low drop sides; the general moves house"""
    truck(t, lambda t: load(t, household))


# ------------------------------------------------------------------ tankers
def oval(x, a, b, zc, n=28, e=2.5):
    """ring of a tank across x: half width a, half height b"""
    return [(x, a * _sq(math.cos(q), 2 / e), zc + b * _sq(math.sin(q), 2 / e)) for q in [2 * math.pi * (i + .5) / n for i in range(n)]]


def tank(t, x0, x1, a, b, zc, st, bands=(), n=28, e=2.5, bst=STEEL):
    """lying tank with dished ends and raised bands"""
    n = (n, n // 2, 10)[t.lod]
    ends = ((.11, .62), (.085, .82), (.04, .955), (0, 1))
    t.loft([oval(x0 - d, a * k, b * k, zc, n, e) for d, k in ends] + [oval(x1 + d, a * k, b * k, zc, n, e) for d, k in ends[::-1]], st, smooth=55)
    for x in bands:
        t.loft([oval(x + d, a + h, b + h, zc, n, e) for d, h in ((-.03, -.01), (-.03, .012), (.03, .012), (.03, -.01))], bst, caps=(False, False), smooth=30)
    t.solid([p for x in (x0 - .05, x1 + .05) for p in oval(x, a, b, zc, 8, e)])


def manhole(t, x, y, z, r=.26, st=CAMO):
    with t.at(x, y, z):
        t.turn([(r, -.06), (r, .07), (r + .035, .07), (r + .035, .10), (r, .105), (r * .9, .135), (0, .155)], st, 20, caps=False)
        for i in range(6 if t.lod == 0 else 0):
            a = math.pi / 3 * i
            with t.at(math.cos(a) * (r + .03), math.sin(a) * (r + .03), .05, yaw=math.degrees(a)):
                t.box(-.018, .018, -.014, .014, 0, .09, STEEL, e=0)
        t.tube([(-.08, 0, .145), (-.08, 0, .19), (.08, 0, .19), (.08, 0, .145)], .010, STEEL, 6, bend=.03)


def reel(t, x, y, z, r=.27, w=.34, hose=BLACKP):
    """hose reel with its axle along y"""
    with t.at(x, y, z):
        for q in (-1, 1):
            t.tube([(r * math.cos(a), q * w / 2, r * math.sin(a)) for a in [math.pi / 9 * i for i in range(18)]], .011, RED, 5, closed=True)
            for a in range(0, 180, 45):
                c, d = math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r
                t.rod((-c, q * w / 2, -d), (c, q * w / 2, d), .009, RED, 5)
        t.turn([(r * .8 + (.014 if i % 2 else -.006), -w * .46 + w * .92 * i / 14) for i in range(15)], hose, 18, axis="y", smooth=70)


def nozzle(t, x, y, z, yaw=0):
    """pump nozzle hanging by its guard, with a piece of hose"""
    with t.at(x, y, z, yaw=yaw):
        t.tube([(0, 0, 0), (.10, 0, .02), (.24, 0, -.07), (.30, 0, -.14)], [.028, .026, .016, .014], STEEL, 8)
        t.tube([(-.02, 0, -.01), (.02, 0, -.08), (.12, 0, -.06), (.13, 0, .01)], .008, BLACKP, 5, bend=.02)
        t.tube([(0, 0, 0), (-.07, 0, -.05), (-.10, 0, -.22), (-.06, .02, -.42), (.06, .05, -.48), (.16, .09, -.38), (.19, .12, -.15)], .018, BLACKP, 7, bend=.08)


def tanker(t):
    """oval steel tank, catwalk, pump cabinet with an open door"""
    deck_frame(t)
    X0, X1, A, B, C = -2.88, .30, 1.17, .70, 1.95
    tank(t, X0, X1, A, B, C, CAMO, (X0 + .10, -1.85, -.80, X1 - .10))
    for x in (-2.55, -1.32, -.02):                                    # saddles that fit the belly
        q = [(y, C + .01 - B * max(0, 1 - (abs(y) / A) ** 2.5) ** .4) for y in [-.86 + 1.72 * i / 12 for i in range(13)]]
        with t.on((x + .04, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate([(-.50, .99), (.50, .99), *q[::-1]], .08, DARK, e=0, z=-.08)
    top = C + B
    t.box(X0 + .15, X1 - .10, -.34, .34, top + .03, top + .055, TREAD, e=.004)
    for x in (X0 + .25, -1.9, -.9, X1 - .2):
        t.box(x - .03, x + .03, -.34, .34, top - .03, top + .032, DARK, e=0)
    for s in t.sides():
        t.tube([(X0 + .15, .36, top + .06), (X1 - .10, .36, top + .06)], .014, CAMO, 5)
        t.decal("w_6000", (-1.33, A + .01, C + .10), (-1, 0, 0), (0, 0, 1), 1.9, bend=True)
        t.decal("emblem", (-.28, A + .01, C + .08), (-1, 0, 0), (0, 0, 1), .46, bend=True)
        t.decal("b_rauchen", (-2.42, A + .01, C - .12), (-1, 0, 0), (0, 0, 1), .62, bend=True)
        t.decal("grime", (-2.05, A, C + .42), (1, 0, 0), (0, 0, 1), .5, .5, bend=True)
        # suction hoses in their trays
        t.tube([(X1 - .05, 1.10, 1.30), (X0 + .22, 1.10, 1.30)], .062, RUBBER, 10)
        for x in (X1 - .05, X0 + .22):
            t.rod((x - .04, 1.10, 1.30), (x + .04, 1.10, 1.30), .078, BRASS, 12, e=.01)
        for x in (.0, -.95, -1.85, -2.5):
            t.tube([(x, .90, 1.20), (x, 1.10, 1.205), (x, 1.19, 1.25), (x, 1.19, 1.33)], .014, CAMO, 5)
    for x in (-2.05, -.35):
        manhole(t, x, 0, top + .03)
    t.tube([(-1.2, .0, top), (-1.2, 0, top + .24), (-1.2, .12, top + .24), (-1.2, .12, top + .15)], .028, STEEL, 8, bend=.06)
    for y in (-.40,):                                                 # handrail, on one side only: economy measure
        t.tube([(X0 + .15, y, top), (X0 + .15, y, top + .55), (X1 - .15, y, top + .55), (X1 - .15, y, top - .02)], .018, YELLOW, 7, bend=.12)
        for x in (-1.9, -.9):
            t.rod((x, y, top - .01), (x, y, top + .55), .014, YELLOW, 6)
    # cabinet at the back: walls, floor, roof; the left door stands open
    a, b, z0, z1, w = XR - .02, X0 - .16, 1.06, 2.28, 1.12
    t.box(a, b, -w, w, z0, z0 + .05, CAMO, e=.01)
    t.box(b - .03, b, -w, w, z0 + .05, z1, INSIDE, e=.005)
    for s in t.sides():
        t.box(a, b - .03, w - .03, w, z0 + .05, z1, CAMO, e=.008)
    t.box(a, b - .03, -.02, .02, z0 + .05, z1, CAMO, e=.005)
    t.loft([[(x, y, z) for y, z in ((-w - .03, z1), (w + .03, z1), (w + .03, z1 + .02), (w * .5, z1 + .07), (-w * .5, z1 + .07), (-w - .03, z1 + .02))] for x in (a - .05, b + .01)], CAMO, smooth=40)
    def door(t):                                                      # noqa: E306
        t.plate(rect(.01, 1.08, .0, 1.16, .03), .022, CAMO, e=.008)
        t.plate(rect(.12, .97, .12, 1.04, .05), .010, CAMO, e=.006, z=.022, back=False)
        t.box(.94, 1.02, .55, .66, .022, .045, STEEL, e=.006)
        for y in (.15, 1.0):
            t.rod((.0, y - .05, .02), (.0, y + .05, .02), .014, STEEL, 7)
    with t.at(a, -w + .01, z0 + .055, yaw=0):
        with t.on((0, 1.085, 0), (0, -1, 0), (0, 0, 1)):
            door(t)
            t.decal("leer", (.545, .60, .034), (1, 0, 0), (0, 1, 0), .74)
            t.decal("b_treibstoff", (.545, .86, .034), (1, 0, 0), (0, 1, 0), .62)
    t.box(a - .01, a + .13, .03, w - .03, z1 - .16, z1, CAMO, e=.02)  # rolled-up shutter, its last slats and the strap
    for i in range(3):
        t.box(a, a + .02, .04, w - .04, z1 - .215 - .05 * i, z1 - .168 - .05 * i, STEEL, e=.006)
    t.box(a - .012, a + .03, .50, .62, z1 - .36, z1 - .315, LEATHER, e=.006)
    t.decal("s_oel", (b - .034, .30, z1 - .28), (0, -1, 0), (0, 0, 1), .22)
    reel(t, (a + b) / 2 - .02, .32, z0 + .42)
    with t.at((a + b) / 2, .78, z0 + .05):                            # pump, meter, pipes
        t.turn([(.16, 0), (.16, .03), (.07, .06), (.07, .12), (.15, .16), (.17, .22), (.15, .30), (.06, .33), (.06, .42)], RED, 14)
        t.tube([(0, 0, .40), (0, 0, .72), (.10, 0, .72)], .035, STEEL, 8, bend=.07)
        t.tube([(-.12, 0, .22), (-.16, -.15, .22), (-.16, -.28, .22)], .030, BRASS, 8, bend=.06)
        t.box(-.06, .14, -.17, .17, .74, 1.02, OLIVE, e=.02)
        t.decal("gauges", (-.064, 0, .88), (0, -1, 0), (0, 0, 1), .32)
    nozzle(t, a + .03, .33, z0 + .92, yaw=90)
    bucket(t, a - .12, .62, .74, r=.12, h=.24)                        # catches the drips
    t.tube([(a - .12, .62, .92), (a - .12, .62, 1.07), (a + .03, .62, 1.10)], .007, STEEL, 5)
    lx, ly = a + .36, -w - .07                                        # ladder on the right side, its rail leads to the catwalk
    ladder(t, (lx, ly, 1.0), (lx, ly, z1 + .02), .34, 6, YELLOW, across=(1, 0, 0))
    for z in (1.2, 2.05):
        for x in (lx - .17, lx + .17):
            t.rod((x, ly, z), (x, -w + .01, z), .011, YELLOW, 5)
    t.tube([(lx + .17, ly, z1), (lx + .17, ly, z1 + .50), (lx + .17, -.50, z1 + .50), (b + .30, -.40, top - .02)], .016, YELLOW, 6, bend=.12)
    t.solid([(x, y, z) for x in (-3.7, -2.9) for y in (-1.2, 1.2) for z in (.5, 2.3)])
    t.solid([(x, y, z) for x in (-3.5, .45) for y in (-1.2, 1.2) for z in (.5, 1.35)])


def deck_frame(t):
    """bare cross members for bodies that bring their own floor"""
    for x, w in ((-3.45, 1.10), (-2.65, .78), (-2.0, 1.12), (-1.35, .78), (-.5, 1.12), (.25, 1.12)):
        t.box(x - .04, x + .04, -w, w, .98, 1.06, DARK, e=0)


def barrel(t):
    """the rum barrel that became a tank"""
    deck(t)
    X0, X1, C = -3.30, .16, 2.14
    xm, hl = (X0 + X1) / 2, (X1 - X0) / 2
    rad = lambda x: .90 - .17 * ((x - xm) / hl) ** 2      # noqa: E731
    n, m = (34, 17, 12)[t.lod], (10, 5, 3)[t.lod]
    t.begin()
    for j in range(n):                                                # staves: each one board of the texture
        a0, a1, off = 2 * math.pi * j / n, 2 * math.pi * (j + 1) / n, t.rnd.random()
        for i in range(m):
            xa, xb = X0 + (X1 - X0) * i / m, X0 + (X1 - X0) * (i + 1) / m
            P = [(x, rad(x) * math.cos(a), C + rad(x) * math.sin(a)) for x, a in ((xa, a0), (xa, a1), (xb, a1), (xb, a0))]
            w = 34 / n
            t.poly(P, OAK, uv=[(xa / 1.6 + off, j * w / 10), (xa / 1.6 + off, (j + 1) * w / 10), (xb / 1.6 + off, (j + 1) * w / 10), (xb / 1.6 + off, j * w / 10)], smooth=40)
    t.end()
    for q, x in ((-1, X0), (1, X1)):
        r = rad(x)
        with t.on((x, 0, C), (0, q, 0), (0, 0, 1)):
            t.turn([(r, -.08), (r, .0), (r - .045, .0), (r - .045, -.07)], OAK, 30, caps=False, smooth=20)
            t.plate([((r - .04) * math.cos(a), (r - .04) * math.sin(a)) for a in [2 * math.pi * i / 28 for i in range(28)]], .03, OAK, e=0, z=-.085, grain=(0, 1, 0), back=False)
            t.box(-r + .06, r - .06, -.09, .09, -.055, -.015, OAK, e=.01)
    with t.at(0, 0, C):
        for f in (-.985, -.80, -.45, .45, .80, .985):
            x = xm + hl * f
            t.turn([(rad(x - .035) - .004, x - .035), (rad(x - .035) + .012, x - .035), (rad(x + .035) + .012, x + .035), (rad(x + .035) - .004, x + .035)], HOOP, 34, axis="x", caps=False, smooth=30)
    for x in (-2.6, -.55):                                            # cradle and chain
        q = [(y, C + .004 - (rad(x) ** 2 - y * y) ** .5) for y in [-.62 + 1.24 * i / 10 for i in range(11)]]
        with t.on((x + .11, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate([(-.95, Z), (.95, Z), (.80, q[-1][1]), *q[::-1], (-.80, q[0][1])], .22, WOOD, e=.012, z=-.22, grain=(1, 0, 0))
    for x in (-2.86, -.28):
        t.tube([(x, 1.15, 1.26), *[(x, (rad(x) + .016) * math.cos(a), C + (rad(x) + .016) * math.sin(a)) for a in [math.radians(-12 + 20.4 * i) for i in range(11)]], (x, -1.15, 1.26)], .016, DARK, 5)
    with t.at(-1.57, 0, C + .90):                                     # bung and filler
        t.turn([(.19, -.03), (.19, .05), (.15, .06), (.13, .13), (.10, .14), (.10, .20), (0, .22)], BRASS, 16, caps=False)
    with t.at(X0 - .03, 0, C - .46):                                  # the tap
        t.turn([(.07, .10), (.07, .03), (.05, .0), (.045, -.18), (.06, -.20), (.06, -.27), (0, -.28)][::-1], BRASS, 14, axis="x", caps=False)
        t.rod((-.20, 0, -.16), (-.20, 0, .10), .040, BRASS, 12, r2=.030)
        t.box(-.225, -.175, -.12, .12, .10, .145, MAHOGANY, e=.015)
    bucket(t, X0 - .17, 0, Z, STICK, r=.17, h=.24)
    with t.on((X0 - .018, 0, C + .36), (0, -1, 0), (0, 0, 1)):
        t.decal("w_rum", (0, .04, .0), (1, 0, 0), (0, 1, 0), 1.10)
    for s in t.sides():
        t.decal("w_rum", (-1.57, .9, C + .30), (-1, 0, 0), (0, 0, 1), 1.5, bend=True)
        t.decal("emblem", (-2.64, .9, C + .08), (-1, 0, 0), (0, 0, 1), .44, bend=True)
        for x0, x1 in ((XR + .04, -2.4), (-2.3, -.9), (-.8, XF - .04)):      # low rail so that nothing rolls off
            t.box(x0, x1, W - .07, W - .03, Z + .05, Z + .20, WOOD, e=.008)
        for x in (XR + .2, -2.35, -.85, XF - .2):
            t.box(x - .035, x + .035, W - .03, W + .015, 1.15, Z + .24, CAMO, e=.008)
    with t.at(.16, -.86, Z):
        coil(t, .17, 4, .020, BLACKP)
    jerrycan(t, .17, .92, Z, 90)
    jerrycan(t, -.03, .92, Z, 90, RED)
    ladder(t, (-.62, -1.15, Z), (-.62, -.72, C + .72), .36, 6, WOOD, .022, across=(1, 0, 0))
    t.solid([(x, y, z) for x in (-3.7, .45) for y in (-1.2, 1.2) for z in (.5, 1.4)])
    t.solid([(x, .88 * math.cos(a), C + .88 * math.sin(a)) for x in (X0, X1) for a in [math.pi * i / 4 for i in range(8)]])


@model(7.6)
def lorry_fuel(t):
    """tanker with oval tank, catwalk and pump cabinet"""
    truck(t, tanker)


@model(7.6)
def lorry_fuel_body(t):
    """lorry_fuel without its wheels"""
    truck(t, tanker, wheels=False)


@model(7.6)
def lorry_fuel_b(t):
    """tanker made of a huge rum barrel"""
    truck(t, barrel)


# ------------------------------------------------------------------ recovery cranes
def hook(t, x, y, z, s=1.0, st=YELLOW):
    """hook block hanging with its top at z"""
    t.keep = True                                                     # the cable must not end in the air in the far models
    with t.at(x, y, z, scale=s):
        for q in t.sides():
            t.prism(soften([(-.13, -.02), (.13, -.02), (.16, -.20), (.07, -.40), (-.07, -.40), (-.16, -.20)], .05), .045, .065, st, e=.006)
        with t.at(0, 0, -.17):
            t.turn([(.135, -.040), (.105, -.012), (.105, .012), (.135, .040)], DARK, 16, axis="y")
        t.rod((0, -.085, -.17), (0, .085, -.17), .028, STEEL, 10)
        t.rod((0, 0, -.36), (0, 0, -.47), .035, STEEL, 10)
        P = [(0, -.45), (0, -.54), (-.05, -.60), (-.13, -.68), (-.12, -.80), (-.02, -.865), (.09, -.83), (.13, -.74), (.12, -.68)]
        t.tube([(a, 0, b) for a, b in P], [.032, .034, .038, .046, .050, .048, .038, .026, .012], RED, 9)
    t.keep = False


def winch(t, x, y, z, w=.5, r=.13, axis="y"):
    """drum with cable between two cheeks, motor on one side"""
    with t.at(x, y, z, yaw=0 if axis == "y" else 90):
        for q in (-1, 1):
            t.turn([(.02, q * w / 2 - .012), (r * 1.55, q * w / 2 - .012), (r * 1.55, q * w / 2 + .012), (.02, q * w / 2 + .012)], CAMO, 18, axis="y", caps=False)
            t.prism([(-.17, -r * 2.0), (.17, -r * 2.0), (.06, .06), (-.06, .06)], q * (w / 2 + .035) - .015, q * (w / 2 + .035) + .015, CAMO, e=.006)
        t.turn([(r + (.010 if i % 2 else 0), -w / 2 + .012 + (w - .024) * i / 16) for i in range(17)], STEEL, 16, axis="y", caps=False, smooth=70)
        t.rod((0, w / 2 + .05, 0), (0, w / 2 + .30, 0), r * .75, DARK, 14, e=.015)
        t.box(-.22, .22, -w / 2 - .08, w / 2 + .30, -r * 2.0 - .03, -r * 2.0, DARK, e=.005)


def steel_deck(t):
    """plate floor with lockers below its edges and folded supports"""
    deck(t, TREAD)
    for s in t.sides():
        locker(t, XR + .06, -2.60, Z, Z + .34, W - .02, .40, 1)
        locker(t, -1.30, XF - .04, Z, Z + .34, W - .02, .40, 2, sign="b_werkstatt")
        t.box(-3.20, -3.02, .40, 1.13, .80, .96, CAMO, e=.012)        # support: arm, leg, foot
        with t.at(-3.49, 1.06, 0):
            t.box(-.085, .085, -.085, .085, .58, 1.12, CAMO, e=.012)
            t.rod((0, 0, .34), (0, 0, .60), .05, STEEL, 12)
            t.turn([(.16, .28), (.16, .30), (.07, .35)], DARK, 14)
            t.decal("stripes", (-.089, 0, .84), (0, -1, 0), (0, 0, 1), .15, .36)
    t.solid([(x, y, z) for x in (-3.7, .45) for y in (-1.2, 1.2) for z in (.5, 1.55)])


def crane(t):
    """turntable with a telescopic jib over the tail"""
    steel_deck(t)
    px, pz = -.75, 2.52
    with t.at(-.95, 0, Z):
        t.turn([(.56, 0), (.56, .07), (.52, .09), (.52, .14), (.58, .15), (.58, .21), (0, .215)], DARK, 28)
        t.bolts([(.535 * math.cos(a), .535 * math.sin(a)) for a in [math.pi / 8 * i for i in range(16)]], .018, h=.085)
    for s in t.sides():                                               # cheeks of the crane post
        t.prism(soften([(-1.42, 1.46), (-.42, 1.46), (-.50, 1.85), (-.55, 2.62), (-.72, 2.74), (-.92, 2.66), (-1.05, 2.05)], .05), .21, .25, CAMO, e=.008, holes=[rect(-1.02, -.74, 1.72, 2.02, .08)])
    t.box(-.56, -.53, -.21, .21, 1.50, 2.50, CAMO, e=.005)
    with t.at(px, 0, pz):
        t.turn([(.085, -.30), (.085, .30)], STEEL, 14, axis="y")
    with t.at(px, 0, pz, yaw=180, pitch=-27):                         # jib, x along it
        def sec(x, w, z0, z1):
            c = .03
            return [(x, y, z) for y, z in ((-w + c, z0), (w - c, z0), (w, z0 + c), (w, z1 - c), (w - c, z1), (-w + c, z1), (-w, z1 - c), (-w, z0 + c))]
        t.loft([sec(-.35, .15, -.10, .12), sec(.1, .18, -.20, .17), sec(1.2, .18, -.21, .17), sec(2.45, .17, -.15, .16)], CAMO, smooth=20)
        t.loft([sec(2.40, .19, -.17, .18), sec(2.56, .19, -.17, .18)], CAMO, smooth=20)
        t.loft([sec(2.50, .125, -.11, .12), sec(3.70, .125, -.11, .12)], YELLOW, smooth=20)
        t.loft([sec(3.58, .145, -.13, .14), sec(3.70, .145, -.13, .14)], YELLOW, smooth=20)
        for s in t.sides():
            t.prism(soften([(3.62, -.12), (3.80, -.26), (4.00, -.22), (4.02, -.04), (3.80, .12), (3.62, .13)], .05), .085, .115, YELLOW, e=.006)
            t.decal("w_kran", (1.40, .185, 0), (-1, 0, 0), (0, 0, 1), 1.7, lift=.006)
            t.decal("stripes", (3.10, .127, 0), (-1, 0, 0), (0, 0, 1), .8, .15)
        for x, z in ((3.90, -.12), (3.74, .06)):
            with t.at(x, 0, z):
                t.turn([(.115, -.045), (.085, -.012), (.085, .012), (.115, .045)], DARK, 16, axis="y")
                t.rod((0, -.13, 0), (0, .13, 0), .022, STEEL, 8)
        t.tube([(.05, .0, .30), (3.74, .0, .150)], .009, STEEL, 5)     # cable over the jib
        t.prism([(.9, .16), (1.1, .16), (1.03, .26), (.97, .26)], -.02, .02, CAMO, e=.004)
        for s in t.sides():
            t.tube([(-.2, .20, -.05), (.5, .205, -.08), (2.3, .195, -.05)], .012, BLACKP, 5)      # hydraulic pipes
        winch(t, .02, 0, .42, .30, .09)
        ram = (1.25, 0, -.24)
        t.box(1.14, 1.36, -.10, .10, -.27, -.19, CAMO, e=.01)
        head = tuple(t.m @ Vector(ram))
        tip = tuple(t.m @ Vector((3.99, 0, -.16)))
    foot = (-1.28, 0, 1.62)
    mid = tuple(foot[i] + (head[i] - foot[i]) * .58 for i in range(3))
    t.rod(foot, mid, .085, CAMO, 16, e=.012)
    t.rod(mid, head, .050, STEEL, 12)
    t.rod((foot[0], -.20, foot[2]), (foot[0], .20, foot[2]), .05, DARK, 10)
    for y in (-.022, .022):
        t.tube([(tip[0] - .02, y, tip[2]), (tip[0] - .02, y, tip[2] - 1.05)], .009, STEEL, 5)
    hook(t, tip[0] - .02, 0, tip[2] - .90, .95)
    # seat of the crane driver on the left of the post
    with t.at(-.72, .62, 1.47):
        t.box(-.30, .42, -.36, .22, -.03, 0, TREAD, e=.006)
        t.box(-.12, .22, -.20, .20, .24, .34, LEATHER, e=.04)
        t.rod((.05, 0, 0), (.05, 0, .26), .05, DARK, 10)
        t.box(.20, .29, -.19, .19, .36, .78, LEATHER, e=.04)
        for i in range(4):
            y = -.15 + .10 * i
            t.tube([(-.30, y, 0), (-.30, y, .44), (-.25 - .03 * (i % 2), y, .62)], .008, STEEL, 5)
            t.ball((-.25 - .03 * (i % 2), y, .64), .024, (RED, BLACKP, YELLOW, BLACKP)[i], 8)
        t.tube([(.38, .20, 0), (.38, .20, .62), (-.25, .20, .62), (-.25, .20, 0)], .014, YELLOW, 6, bend=.08)
    with t.at(-.64, -.36, 2.72):                                      # work lamp
        t.rod((0, 0, -.22), (0, 0, .05), .012, DARK, 6)
        t.turn([(.03, .10), (.08, .05), (.095, -.04), (.085, -.05), (0, -.04)][::-1], YELLOW, 16, axis="x", caps=False, sts=[LAMP, STEEL, YELLOW, YELLOW])
    with t.at(-2.10, 0, Z):
        coil(t, .26, 4, .022, ROPE)
    bucket(t, -2.95, .30, Z, r=.14)
    towbar(t)
    t.solid([(x, y, z) for x in (-1.5, -.3) for y in (-.5, .5) for z in (1.5, 2.9)])


def towbar(t):
    """A-shaped tow bar lashed down on the deck"""
    with t.at(-2.55, -.28, Z + .05, yaw=4):
        for s in t.sides():
            t.rod((-.70, .03, .0), (.90, .26, .0), .035, YELLOW, 9)
        t.tube([(-.70 - .08 * math.cos(a), .08 * math.sin(a), 0) for a in [math.pi / 5 * i for i in range(10)]], .022, DARK, 7, closed=True)
        t.rod((.55, -.21, 0), (.55, .21, 0), .022, YELLOW, 7)


@model(7.6)
def lorry_crane(t):
    """recovery lorry: telescopic jib on a turntable, seat and levers of the crane driver"""
    truck(t, crane)


@model(7.6)
def lorry_crane_body(t):
    """lorry_crane without its wheels"""
    truck(t, crane, wheels=False)


# ------------------------------------------------------------------ workshop
def curtain(t, x0, x1, z0, z1, y, st):
    """gathered cloth behind a window, seen from +y"""
    n = max(2, round((x1 - x0) / .035))
    t.grid(lambda u, v: (x1 - (x1 - x0) * u, y + .014 * math.cos(u * n * math.pi), z0 + (z1 - z0) * v), n if t.lod == 0 else 3, 1, st, smooth=70)


def window(t, w, h, r=.06, frame=CAMO):
    """fitted into a hole w x h of a wall in the xy plane: rubber, glass, rain strip"""
    o = rect(-w / 2, w / 2, -h / 2, h / 2, r)
    t.plate(o, .004, GLASS, e=0, z=-.012)
    t.plate(inset(o, -.018), .012, RUBBER, e=.004, holes=[inset(o, .012)], back=False)
    t.box(-w / 2 - .05, w / 2 + .05, h / 2 + .03, h / 2 + .045, 0, .05, frame, e=.004)


def workshop(t, opened=False):
    """box body with rolled roof edges, windows, rear door; opened: flap up over the bench, awning out, steps down"""
    deck_frame(t)
    X0, X1, H0, H1, B, r = -3.58, .38, 1.10, 2.86, 1.20, .20
    L = X1 - X0
    cloth = S("canvas", (.42, .060, .045), wear=0)
    holes = {1: [(.28, .98), (1.55, 2.35), (2.85, 3.65)], -1: [(.28, .98), (1.55, 2.35), (2.85, 3.65)]}
    t.box(X0, X1, -B + .04, B - .04, H0 - .03, H0 + .03, DARK, e=0)
    flap = (1.18, 3.72, .72, 1.58)
    for s in t.sides():
        up = opened and s > 0
        with t.on((X1, B, H0), (-1, 0, 0), (0, 0, 1)):
            win = [(a, b) for a, b in holes[s] if not (up and a > 1)]
            hs = [rect(a, b, .86, 1.44, .06) for a, b in win] + ([rect(*flap, .03)] if up else [])
            t.plate(rect(0, L, 0, H1 - H0), .035, CAMO, e=0, z=-.035, holes=hs)
            for a, b in win:
                with t.at((a + b) / 2, 1.15, 0):
                    window(t, b - a, .58)
            edge = 1.10 if up else L - .06
            for y in (.52, .62):                                      # pressed beads below the windows
                t.plate(rect(.06, edge, y - .018, y + .018, .018, 2), .010, CAMO, e=.004, back=False)
            t.plate(rect(.0, L, .0, .10), .014, CAMO, e=.005, back=False)
            for x in (.022, 1.265 if not up else 1.14, 2.60, L - .022):      # cover strips over the joints of the sheets
                if not (up and x == 2.60):
                    t.box(x - .022, x + .022, .10, H1 - H0, 0, .012, CAMO, e=.004)
                    t.bolts([(x, .2 + .35 * i) for i in range(5)], .009, CAMO, n=5)
            for x in (.35, 1.9, 3.4):                                 # rope rail for the camouflage net
                t.box(x - .012, x + .012, 1.64, 1.67, 0, .035, CAMO, e=0)
            t.tube([(.1, 1.655, .035), (L - .1, 1.655, .035)], .010, CAMO, 5)
            t.decal("w_werkstatt", (2.60, .31, .002), (1, 0, 0), (0, 1, 0), 1.55)
            t.decal("emblem", (.62, .32, .004), (1, 0, 0), (0, 1, 0), .34)
        for a, b in win:
            x0, x1 = X1 - b, X1 - a
            k = .42 if a < 1 else .24 + .1 * (a > 2)
            curtain(t, x1 - (x1 - x0) * k - .03, x1 + .03, H0 + .82, H0 + 1.50, B - .075, cloth)
            curtain(t, x0 - .03, x0 + (x1 - x0) * (.55 - k) + .03, H0 + .82, H0 + 1.50, B - .075, cloth)
        # lockers under the floor, in front of the wheels is the tank; behind them nothing but air
        t.box(X0 + .02, X1 - .02, B - .10, B - .04, 1.0, H0, CAMO, e=.006)
    if not opened:                                                    # flower box of the crew
        with t.at(X1 - .63, -B - .11, H0 + .68):
            t.box(-.36, .36, -.09, .09, -.10, .07, WOOD, e=.01)
            for x in (-.25, .25):
                t.box(x - .015, x + .015, .0, .115, -.13, -.10, DARK, e=0)
            for i in range(9):
                x, y = -.30 + .075 * i, .03 * math.sin(i * 2.4)
                t.ball((x, y, .11), .055, S("canvas", (.06, .12, .025), wear=0), 7)
                t.ball((x + .01, y - .03, .165 + .02 * math.sin(i * 1.9)), .034, S("plastic", ((.6, .05, .04), (.7, .42, .04), (.62, .58, .52))[i % 3], wear=0), 7, squash=(1, 1, .7))
    # roof: rolled edges, slightly crowned, ribs across
    def arch(v, out=0.0):
        a = v * 2 - 1
        k = abs(a)
        sg = 1 if a > 0 else -1
        if k > .7:
            q = (k - .7) / .3 * math.pi / 2
            return (sg * (B - r + (r + out) * math.sin(q)), H1 + (r + out) * math.cos(q))
        return (sg * (B - r) * k / .7, H1 + r + out + .05 * (1 - (k / .7) ** 2))
    t.grid(lambda u, v: (X0 + L * u, *arch(v)), 2, 20, CAMO, smooth=50, thick=.02, back=INSIDE)
    for x in (X0 + .03, X0 + .99, X0 + 1.98, X0 + 2.97, X1 - .03):
        t.grid(lambda u, v: (x - .022 + .044 * u, *arch(v, .012)), 1, 20, CAMO, smooth=50, thick=.012 if t.lod == 0 else 0)
    for s in t.sides():
        t.tube([(X0, B + .012, H1 + .005), (X1, B + .012, H1 + .005)], .013, CAMO, 5)
    shape = [(-B, H0), (B, H0), (B, H1)] + [arch(1 - i / 20) for i in range(1, 20)] + [(-B, H1)]
    with t.on((X1, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.plate(shape, .03, CAMO, e=0, z=-.03)
    door = rect(-.06, .78, H0 + .06, H1 + .02, .06)
    with t.on((X0, 0, 0), (0, -1, 0), (0, 0, 1)):                     # rear wall with the door
        t.plate([(-y, z) for y, z in shape][::-1], .035, CAMO, e=0, z=-.035, holes=[door])
        t.plate(inset(door, -.03), .014, CAMO, e=.005, holes=[inset(door, .002)], back=False)
        win = rect(.14, .58, H0 + .95, H0 + 1.50, .05)
        t.plate(inset(door, .006), .03, CAMO, e=.008, z=-.02, holes=[win])
        with t.at(.36, H0 + 1.225, .012):
            window(t, .44, .55, .05)
        t.plate(rect(.06, .66, H0 + .20, H0 + .74, .05), .010, CAMO, e=.005, z=.010, back=False)
        for z in (H0 + .22, H0 + .95, H1 - .15):
            t.rod((-.055, z - .05, .02), (-.055, z + .05, .02), .015, STEEL, 7)
        t.tube([(.70, H0 + .78, .01), (.70, H0 + .78, .05), (.70, H0 + .94, .05), (.70, H0 + .94, .01)], .010, STEEL, 6, bend=.02)
        t.decal("b_werkstatt", (.36, H0 + .47, .021), (1, 0, 0), (0, 1, 0), .56)
        t.decal("druecken", (-.58, 2.02, .003), (1, 0, 0), (0, 1, 0), .62)
        with t.at(-.58, 1.86, 0):                                     # the button under the warning
            t.turn([(.055, 0), (.055, .02), (.036, .024), (.036, .05), (0, .056)], RED, 14, caps=False, sts=[YELLOW, YELLOW, RED, RED])
        t.tube([(.86, H0 + .5, 0), (.86, H0 + .5, .06), (.86, H1 - .1, .06), (.86, H1 - .1, 0)], .014, STEEL, 6, bend=.04)
    ladder(t, (X0 - .11, .88, 1.10), (X0 - .11, .88, H1 + r + .22), .36, 9, CAMO)      # to the roof, in front of the left rear corner
    for z in (1.25, 2.1, 2.85):
        for y in (.70, 1.06):
            t.rod((X0 - .11, y, z), (X0 + .01, y, z), .010, CAMO, 5)
    top = H1 + r + .03
    for s in t.sides():                                               # roof rack
        t.tube([(X0 + .10, .84, top + .18), (X1 - .15, .84, top + .18)], .016, CAMO, 6)
        for x in (X0 + .12, -2.6, -1.5, -.5, X1 - .17):
            t.rod((x, .84, top - .03), (x, .84, top + .18), .012, CAMO, 5)
    for x in (X0 + .10, X1 - .15):
        t.tube([(x, -.84, top + .18), (x, .84, top + .18)], .016, CAMO, 6)
    with t.at(-.45, -.25, top + .02):                                 # spare wheel lying flat
        t.turn([(.30, .0), (.50, .0), (.55, .05), (.56, .12), (.55, .25), (.50, .31), (.34, .30), (.32, .24)], RUBBER, 26, caps=False)
        t.turn([(.32, .05), (.32, .20), (.24, .12), (.08, .12), (.08, .17), (0, .17)], RIM, 20, caps=False)
    t.tube([(-2.9 + .012 * math.sin(i * 2), -.60 + .1 * i, top + .13) for i in range(13)], [.07] + [.115 + .01 * math.sin(i * 2.6) for i in range(11)] + [.07], CANVAS, 11)
    for y in (-.35, .30):
        t.tube([(-2.9 + .128 * math.cos(a), y, top + .13 + .128 * math.sin(a)) for a in [math.radians(-30 + 30 * i) for i in range(9)]], .010, LEATHER, 4)
    for x, y in ((-1.55, .35), (-2.2, -.35)):                         # mushroom vents
        with t.at(x, y, top):
            t.turn([(.10, -.03), (.10, .08), (.19, .07), (.19, .09), (.13, .15), (0, .17)], CAMO, 18, caps=False)
    t.rod((.0, .55, top), (.0, .55, top + .42), .045, HOOP, 12)        # stove pipe of the crew
    with t.at(.0, .55, top + .42):
        t.turn([(.10, .0), (0, .09)], HOOP, 14, caps=True)
    jerrycan(t, -1.15, -.55, top + .02, 90)
    jerrycan(t, -1.33, -.55, top + .02, 90, RED)
    # awning box along the left roof edge
    ax, az = B + .09, H1 + .10
    t.rod((X0 + .10, ax, az), (X1 - .10, ax, az), .075, CANVAS, 12)
    for x in (X0 + .07, X1 - .10):
        t.box(x, x + .03, B - .05, ax + .09, az - .09, az + .10, CAMO, e=.006)
    t.grid(lambda u, v: (X0 + .07 + (L - .14) * u, ax + .095 * math.cos(math.radians(150 - 150 * v)), az + .095 * math.sin(math.radians(150 - 150 * v))), 2, 8, CAMO, smooth=60, thick=.006)
    if opened:
        camp(t, X1 - flap[1], X1 - flap[0], H0 + flap[2], H0 + flap[3], B, ax, az)
    else:                                                             # steps folded under the door
        ladder(t, (X0 - .15, -.36, 1.12), (X0 - .15, -.36, 1.62), .50, 3, TREAD)
    t.solid([(x, y, z) for x in (X0, .45) for y in (-1.22, 1.22) for z in (.5, H1 + r)])


def camp(t, x0, x1, z0, z1, B, ax, az):
    """what stands around when the workshop works: flap, bench, tools, awning on two poles, steps"""
    L = x1 - x0
    # hollow behind the flap: peg wall with tools, shelf
    t.box(x0 - .05, x1 + .05, B - .62, B - .59, z0 - .05, z1 + .10, PLY, e=0)
    for x in (x0 - .05, x1 + .03):
        t.box(x, x + .02, B - .60, B - .04, z0 - .05, z1 + .10, INSIDE, e=0)
    t.box(x0 - .05, x1 + .05, B - .60, B - .04, z0 - .05, z0 - .02, WOOD, e=.005)
    with t.on((x1, B - .59, z0), (-1, 0, 0), (0, 0, 1)):
        for i in range(8):                                            # spanners by size, one is missing as always
            if i != 5:
                x, h = .16 + .095 * i, .16 + .028 * i
                t.box(x - .010, x + .010, .62 - h, .62, .0, .010, STEEL, e=.003)
                for y, s in ((.62 - h, .020), (.62, .026)):
                    with t.at(x, y, 0):
                        t.turn([(s, 0), (s, .012), (s * .5, .012)], STEEL, 7, caps=False)
        for i, c in enumerate((RED, YELLOW, BLACKP, RED)):            # screwdrivers
            t.rod((1.05 + .07 * i, .60, .03), (1.05 + .07 * i, .48, .03), .016, c, 7)
            t.rod((1.05 + .07 * i, .48, .03), (1.05 + .07 * i, .36, .03), .006, STEEL, 5)
        for x, a in ((1.50, 0), (1.72, 8)):                           # hammers
            with t.at(x, .36, .03, yaw=a):
                t.box(-.013, .013, 0, .27, -.012, .012, WOOD, e=.004)
                t.box(-.065, .065, .25, .30, -.02, .02, DARK, e=.006)
        t.tube([(1.95 + .11 * math.cos(a), .48 + .11 * math.sin(a), .03) for a in [math.pi / 7 * i for i in range(14)]], .020, BLACKP, 6, closed=True)
        t.tube([(1.95 + .10 * math.cos(a), .47 + .12 * math.sin(a), .065) for a in [math.pi / 7 * i for i in range(14)]], .012, YELLOW, 5, closed=True)
        t.decal("general", (2.28, .58, .004), (1, 0, 0), (0, 1, 0), .36)
    for i, c in enumerate((RED, OLIVE, YELLOW, BLACKP, OLIVE)):       # tins
        with t.at(x0 + .15 + .15 * i, B - .48, z0 - .02):
            t.turn([(.055, 0), (.055, .14), (.050, .145), (0, .14)], c, 12, caps=False)
    # flap, hinged at its upper edge, held by two gas struts
    a = math.radians(-13)
    with t.on((x1, B + .02, z1), (-1, 0, 0), (0, math.cos(a), math.sin(a))):
        t.plate(rect(0, L, 0, z1 - z0, .03), .025, CAMO, e=.006, z=0)
        for y in (.10, .50):
            t.box(.05, L - .05, y, y + .03, -.03, 0, CAMO, e=0)
        for x in (.5, L - .5):                                        # lamps
            t.box(x - .25, x + .25, .24, .32, -.05, 0, LAMP, e=.01)
    for x in (x0 + .05, x1 - .05):
        t.rod((x, B - .03, z1 - .45), (x, B + .02 + .55 * math.cos(a), z1 + .55 * math.sin(a) - .01), .012, STEEL, 6)
    # bench folded out of the wall
    t.box(x0 + .05, x1 - .05, B, B + .58, z0 - .09, z0 - .04, WOOD, e=.008)
    for x in (x0 + .25, x1 - .25):
        t.rod((x, B + .52, z0 - .09), (x, B, z0 - .55), .016, STEEL, 6)
    with t.at(x0 + .45, B + .40, z0 - .04):                           # vise
        t.turn([(.09, 0), (.09, .025), (.05, .04), (.05, .10)], DARK, 14)
        t.box(-.06, .06, -.16, .05, .09, .15, CAMO.but(look=0, col=(.06, .10, .12)), e=.012)
        t.box(-.075, .075, .0, .045, .13, .20, DARK, e=.006)
        t.box(-.075, .075, .10, .145, .07, .20, DARK, e=.008)
        t.rod((0, .0, .115), (0, .24, .115), .014, STEEL, 8)
        t.rod((-.09, .22, .115), (.09, .22, .115), .007, STEEL, 5)
        t.rod((.0, .072, .135), (.0, .072, .33), .030, STEEL, 9)      # a pipe to be bent
    with t.at(x1 - .45, B + .25, z0 - .04, yaw=170):                  # radio and coffee pot
        t.box(-.17, .17, -.06, .06, 0, .20, S("plastic", (.20, .055, .02), wear=0), e=.02)
        t.decal("dial", (.07, -.061, .11), (1, 0, 0), (0, 0, 1), .13)
        t.box(-.14, -.01, -.064, -.058, .04, .16, BURLAP, e=0)
        t.rod((.14, 0, .2), (.26, 0, .62), .004, STEEL, 4)
    with t.at(x1 - .95, B + .30, z0 - .04):
        t.turn([(.075, 0), (.06, .14), (.045, .17), (.02, .19), (0, .195)], RED, 14, caps=False)
        t.tube([(.065, 0, .05), (.12, 0, .09), (.13, 0, .15)], [.018, .012, .009], RED, 6)
        t.tube([(-.055, 0, .15), (-.12, 0, .14), (-.11, 0, .05), (-.07, 0, .04)], .008, BLACKP, 5)
    duck(t, x0 + 1.05, B + .30, z0 - .04, .20, 100, n=.6)
    # awning on two poles with guys
    X0, X1, yo, zo = x0 - .15, x1 + .20, B + 2.55, 2.15
    W1 = X1 - X0
    t.grid(lambda u, v: (X1 - W1 * u, ax + (yo - ax) * v, az - .03 + (zo - az + .03) * v - .10 * math.sin(math.pi * v) * (1 - .35 * abs(math.cos(math.pi * 2 * u))) - .03 * math.sin(math.pi * u) * v), 14, 9, CANVAS, smooth=75, thick=.006, back=CANVAS.dark(.6))
    n = 9
    for i in range(n):                                                # scalloped valance
        xa = X1 - W1 * i / n
        o = [(0, 0), (0, -.13), (W1 / n * .2, -.19), (W1 / n * .5, -.215), (W1 / n * .8, -.19), (W1 / n, -.13), (W1 / n, 0)]
        with t.on((xa, yo + .004, zo - .03 * math.sin(math.pi * (i + .5) / n)), (-1, 0, 0), (0, 0, 1)):
            t.plate(o, .008, (CANVAS, S("canvas", (.50, .24, .05), wear=0))[i % 2], e=0, z=-.004)
    for x, q in ((X0 + .03, -1), (X1 - .03, 1)):
        t.rod((x, yo, 0), (x, yo, zo + .10), .022, STICK, 8)
        for dx, dy in ((.55 * q, .85),):
            t.tube([(x, yo, zo + .05), (x + dx, yo + dy, .03)], .007, ROPE, 4)
            t.rod((x + dx, yo + dy, .10), (x + dx - .04 * q, yo + dy - .06, -.05), .014, STEEL, 5)
    # stool, oil drip, a wheel under repair, the coat on its hook
    with t.at(x0 + .8, B + 1.15, 0):
        t.turn([(.17, .44), (.17, .47), (.15, .48), (0, .48)], LEATHER, 14, caps=True)
        for i in range(3):
            b = 2.1 * i + .4
            t.rod((.19 * math.cos(b), .19 * math.sin(b), 0), (.10 * math.cos(b), .10 * math.sin(b), .45), .013, STEEL, 6)
    with t.at(x1 - .30, B + .22, .55, roll=12):
        t.turn([(.28, -.14), (.50, -.17), (.55, -.12), (.56, 0), (.55, .12), (.50, .17), (.28, .14)], RUBBER, 26, axis="y", caps=False)
        t.turn([(.29, .0), (.29, .14), (.26, .10), (.20, .03), (0, .03)], RIM, 20, axis="y", caps=False)
        t.turn([(.0, -.03), (.20, -.03), (.26, -.10), (.29, -.14), (.29, .0)], DARK, 20, axis="y", caps=False)
    bucket(t, x0 + 1.5, B + .85, 0, full=S("plastic", (.01, .01, .009), wear=0))
    with t.at(-3.50, B + .03, 2.45):                                  # coat on a hook at the rear corner
        t.tube([(0, -.03, .02), (0, .05, .02), (0, .06, .06)], .007, STEEL, 5)
        coat = S("canvas", (.10, .115, .06), wear=0)
        def body(u, v):
            a_ = 2 * math.pi * u
            w = .05 + .15 * min(1, v * 3.2) ** .6 + .05 * v
            return (w * math.cos(a_) * (1 + .06 * math.sin(5 * a_) * v), .055 + (.035 + .035 * v) * math.sin(a_) * (1 + .25 * math.sin(6 * a_) * v), .03 - .92 * v)
        t.loft([[body(-i / 20, k / 8) for i in range(20)] for k in range(9)], coat, smooth=70)
        for q in (-1, 1):
            t.tube([(q * .15, .06, -.10), (q * .235, .065, -.36), (q * .225, .09, -.64)], [.062, .052, .048], coat, 8)
    # steps
    with t.at(-3.72, -.36, 0):
        for i in range(4):
            t.box(-.14 - .22 * i, .09 - .22 * i, -.32, .32, .86 - .22 * i, .89 - .22 * i, TREAD, e=.004)
        for q in (-1, 1):
            t.prism([(.05, .98), (-.93, 0), (-.84, 0), (.09, .90)], q * .34 - .012, q * .34 + .012, CAMO, e=.004)
        t.tube([(-.86, -.37, .05), (-.86, -.37, .95), (.05, -.37, 1.95), (.13, -.37, 1.95)], .016, YELLOW, 7, bend=.1)
    t.solid([(x, y, z) for x in (x0, x1) for y in (B, B + .6) for z in (z0 - .12, z0)])
    for x in (X0 + .03, X1 - .03):
        t.solid([(x + a, yo + b, z) for a in (-.04, .04) for b in (-.04, .04) for z in (0, zo)])
    t.solid([(-3.68, y, z) for y in (-.7, 0) for z in (.0, .98)] + [(-4.6, y, 0) for y in (-.7, 0)])


@model(7.6)
def lorry_workshop(t):
    """rolling workshop, ready to drive: box body with windows, roof rack, awning box"""
    truck(t, workshop)


@model(7.6)
def lorry_workshop_body(t):
    """lorry_workshop without its wheels"""
    truck(t, workshop, wheels=False)


@model(8.5)
def lorry_workshop_b(t):
    """rolling workshop at work: flap open over the bench, awning out, steps down; stands still"""
    truck(t, lambda t: workshop(t, True))
