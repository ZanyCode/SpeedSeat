"""Boats for the beach: landing craft and rubber boats. Origin on the water line in the middle."""
import math

from kit import (BLACKP, DARK, GLASS, LAMP, LAMPR, NAVY, PANE, PLASTIC, RED, RUBBER, S, STEEL, TREAD, WHITE, WOOD, inset, model, rect, soften)
from vehicles_lorry import BRASS, INSIDE, LEATHER, ROPE, STICK, bucket, coil, duck, jerrycan, window

GUM = S("plastic", (.115, .125, .105), wear=0)
GUMD = S("plastic", (.045, .048, .045), wear=0)
GUMO = S("plastic", (.56, .27, .035), wear=0)
HULL = S("paint", (.125, .165, .195))
ANTI = S("rust", (.26, .045, .03), wear=0)
DECK = S("tread", (.10, .125, .13), wear=.6)


# ------------------------------------------------------------------ rubber boats
def outboard(t, tilt=0):
    """motor hung over the transom: origin on its upper edge, leg down to -0.95 m"""
    with t.at(0, 0, 0, pitch=tilt):
        t.box(-.10, .05, -.10, .10, -.22, .05, DARK, e=.012)
        for y in (-.07, .07):
            t.rod((.05, y, -.14), (.10, y, -.14), .012, STEEL, 7)
            t.rod((.10, y - .03, -.14), (.10, y + .03, -.14), .008, STEEL, 5)

        def ring(z, x0, x1, w):
            return [((x0 + x1) / 2 + (x1 - x0) / 2 * _p(math.cos(a), .8), w * _p(math.sin(a), .8), z) for a in [2 * math.pi * i / 16 for i in range(16)]]
        t.loft([ring(.08, -.42, .05, .12), ring(.11, -.46, .08, .15), ring(.27, -.47, .07, .155), ring(.285, -.46, .065, .148)], BLACKP, smooth=50)
        t.loft([ring(.285, -.47, .07, .156), ring(.43, -.45, .04, .145), ring(.50, -.38, -.03, .105), ring(.515, -.30, -.10, .06)], GUMO, smooth=50)
        t.decal("n8", (-.20, .160, .35), (-1, 0, 0), (0, 0, 1), .10, bend=True)
        t.loft([[(x, y, z) for x, y in ((a, 0), ((a + b) / 2, -w), (b, 0), ((a + b) / 2, w))] for z, a, b, w in ((-.80, -.33, -.12, .035), (-.30, -.34, -.10, .045), (.09, -.36, -.06, .07))], BLACKP, smooth=60)
        t.prism([(-.52, -.56), (-.10, -.56), (-.12, -.53), (-.50, -.53)], -.09, .09, BLACKP, e=.005)
        with t.at(-.22, 0, -.80):
            t.turn([(.02, -.24), (.050, -.20), (.055, -.05), (.040, .12), (0, .18)], BLACKP, 12, axis="x")
            t.prism([(-.10, .0), (.06, .0), (-.04, -.22), (-.10, -.20)], -.008, .008, BLACKP, e=.003)
            for i in range(3):                                        # propeller
                with t.at(-.26, 0, 0, roll=120 * i):
                    t.grid(lambda u, v: (.03 - .06 * u, -.075 * math.sin(math.pi * (.12 + .8 * v)) + .15 * u * math.sin(math.pi * (.12 + .8 * v)), .03 + .13 * v), 3, 4, BRASS, thick=.006)
            t.turn([(0, -.33), (.03, -.29), (.032, -.23)], BRASS, 10, axis="x")
        t.tube([(.06, .03, .12), (.30, .05, .17), (.55, .05, .18)], [.022, .018, .017], BLACKP, 8)
        t.rod((.55, .05, .18), (.68, .05, .18), .022, RUBBER, 9)
        t.rod((.07, -.05, .21), (.10, -.05, .21), .025, RED, 8)


def _p(v, k):
    return math.copysign(abs(v) ** k, v)


def hose(y0, n=1):
    """line of the big tube, from the left stern around the bow: list of (x, y, z)"""
    L = [(-2.25, .70, .13), (-2.0, .70, .13), (-1.2, .71, .13), (-.3, .71, .135), (.5, .69, .15), (1.1, .62, .19), (1.55, .49, .25), (1.86, .30, .32), (1.99, .10, .36)]
    return L + [(x, -y, z) for x, y, z in reversed(L)]


RAD = [.07, .20, .235, .235, .235, .225, .21, .20, .195]


def inflatable(t, motor=True, console=False):
    """4.5 m, grey-green tubes, ochre bow, wooden thwarts, grab line, patches"""
    P, r = hose(0), RAD + RAD[::-1]
    t.tube(P, r, GUM, 16)
    for s in t.sides():                                               # rubbing strake along the outside, seams around
        t.tube([(x + .0, y + q * .98, z - .01) for (x, y, z), q in zip(P[1:6], RAD[1:6])], [.012] + [.026] * 3 + [.014], GUMD, 6)
        for x, q in ((-1.55, .235), (-.55, .237), (.45, .235)):
            y, z = (.705, .13) if x < 0 else (.695, .149)
            t.tube([(x, y + (q + .003) * math.cos(a), z + (q + .003) * math.sin(a)) for a in [math.pi / 9 * i for i in range(18)]], .007, GUMD, 4, closed=True)
        H = []                                                        # grab line in bows between its patches
        for i, x in enumerate((-1.75, -1.15, -.55, .05, .65)):
            y, z = (.71 if x < .3 else .68), (.13 if x < .3 else .155)
            k = math.radians(52)
            H.append((x, y + .245 * math.cos(k), z + .245 * math.sin(k)))
            with t.on((x, y + .233 * math.cos(k), z + .233 * math.sin(k)), (-1, 0, 0), (0, -math.sin(k), math.cos(k))):
                t.plate(rect(-.05, .05, -.035, .035, .03, 2), .006, GUMD, e=.002, back=False)
                t.tube([(-.018, 0, .0), (-.018, 0, .018), (.018, 0, .018), (.018, 0, .0)], .005, STEEL, 4)
        L = []
        for a, b in zip(H[:-1], H[1:]):
            L += [a] + [(a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q + .095 * math.sin(math.pi * q), a[2] + (b[2] - a[2]) * q - .11 * math.sin(math.pi * q)) for q in (.25, .5, .75)]
        t.tube(L + [H[-1]], .009, ROPE, 5)
        t.decal("w_plopp", (-.25, .96, .10), (-1, 0, 0), (0, 0, 1), .95, bend=True)
        t.decal("emblem", (.98, .92, .22), (-.95, .17, 0), (0, 0, 1), .24, bend=True)
        # transom knees
        t.prism([(-1.80, -.05), (-1.45, -.05), (-1.74, .40), (-1.80, .40)], .36, .39, WOOD, e=.005)
    # ochre bow: second skin over the front
    i0, i1 = 6, len(P) - 7
    t.tube([P[i] for i in range(i0, i1 + 1)], [r[i] + .006 for i in range(i0, i1 + 1)], GUMO, 16, caps=False)
    with t.at(1.99, 0, .36):
        t.tube([(.17, -.05, .02), (.25, -.05, .03), (.25, .05, .03), (.17, .05, .02)], .010, STEEL, 6, bend=.03)
        t.tube([(.24, 0, .03), (.28, .01, -.15), (.24, .06, -.28), (.10, .16, -.22), (-.06, .19, .05), (-.16, .10, .20)], .010, ROPE, 5)
    with t.at(1.30, -.02, .30):
        coil(t, .15, 3, .012, ROPE)
    # bottom: shallow V of cloth, floor boards
    def keel(u, v):                                                   # outside is below
        x = -1.85 + 3.55 * u
        w = .60 if x < .6 else .60 * (1 - ((x - .6) / 1.12) ** 2.2 * .86)
        y = (2 * v - 1)
        zk = -.17 + .36 * max(0, (x - .4) / 1.3) ** 2
        ze = .0 + .15 * max(0, (x - .3) / 1.4) ** 1.6
        return (x, -y * w, ze + (zk - ze) * (1 - abs(y)) ** .8)
    t.grid(keel, 12, 10, GUMD, smooth=50)
    t.grid(lambda u, v: tuple(a + b for a, b in zip(keel(u, 1 - v), (0, 0, .012))), 12, 10, GUMD, smooth=50)
    for i in range(6):
        x = -1.72 + .47 * i
        w = .52 if x < .5 else .44
        t.box(x, x + .455, -w, w, .02, .045, WOOD, e=.006, grain=(0, 1, 0))
    t.box(1.10, 1.50, -.27, .27, .06, .085, WOOD, e=.006, grain=(0, 1, 0))
    t.box(-1.83, -1.79, -.50, .50, -.12, .44, WOOD, e=.008)           # transom
    for s in t.sides():                                               # oars lashed on the tubes
        with t.at(-.55, .60, .385, yaw=1.5):
            t.rod((-.95, 0, 0), (.65, 0, 0), .017, STICK, 7)
            t.loft([[(x, a * w, b * h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x, w, h in ((.60, .018, .016), (.75, .07, .009), (1.15, .075, .007), (1.20, .05, .006))], WOOD, smooth=30)
            for x in (-.6, .3):
                t.tube([(x, .024 * math.cos(a), .024 * math.sin(a)) for a in [math.pi / 4 * i for i in range(8)]], .007, LEATHER, 4, closed=True)
        with t.at(-1.0, .55, .315):                                   # valve
            t.turn([(.035, -.02), (.035, .012), (.022, .022), (0, .024)], BLACKP, 10, caps=False)
    # fuel tank and its hose
    with t.at(-1.48, -.28, .045):
        t.box(-.16, .16, -.14, .14, 0, .22, RED, e=.035)
        t.turn([(.04, .22), (.04, .25), (0, .255)], BLACKP, 10)
        t.tube([(.0, .05, .22), (.0, .05, .30), (-.20, .15, .26), (-.37, .24, .50)], .011, BLACKP, 5, bend=.08)
    # the wound: two strips of plaster, crossed
    with t.on((-.05, -.71 - .205, .13 + .125), (1, 0, 0), (0, .52, .85)):
        for a in (35, -35):
            with t.at(0, 0, .0 + .003 * (a > 0), yaw=a):
                t.plate(rect(-.12, .12, -.035, .035, .03, 2), .006, S("plastic", (.62, .42, .28), wear=0), e=.002, back=False)
    if motor:
        with t.at(-1.84, 0, .44):
            outboard(t)
    if console:
        pulpit(t)
    else:
        for x in (-.95, .30):
            t.box(x - .12, x + .12, -.53, .53, .30, .33, WOOD, e=.008, grain=(0, 1, 0))
            for s in t.sides():
                t.box(x - .05, x + .05, .44, .52, .16, .30, GUMD, e=.01)
    t.solid([(x, y, z) for x in (-2.2, .9) for y in (-.95, .95) for z in (-.17, .38)] + [(2.1, y, .4) for y in (-.3, .3)])


def pulpit(t):
    """steering stand with screen, jockey seat and a bow of pipe with lamps"""
    with t.at(.05, 0, .045):
        t.loft([[(x0, -w, z), (x1, -w, z), (x1, w, z), (x0, w, z)] for z, x0, x1, w in ((0, -.15, .32, .26), (.45, -.10, .28, .26), (.80, -.16, .14, .28))], NAVY, smooth=20)
        t.tube([(.12, -.27, .80), (.10, -.25, 1.12), (.10, .25, 1.12), (.12, .27, .80)], .012, STEEL, 6, bend=.10)
        t.panel((.125, -.25, .81), (.125, .25, .81), (.105, .23, 1.10), (.105, -.23, 1.10), .006, GLASS, e=0)
        t.decal("gauges", (-.165, 0, .70), (0, -1, 0), (-.1, 0, 1), .30)
        with t.on((-.19, 0, .55), (0, -1, 0), (.25, 0, 1)):
            t.tube([(.15 * math.cos(a), .15 * math.sin(a), .05) for a in [math.pi / 7 * i for i in range(14)]], .012, PLASTIC, 6, closed=True)
            for a in (0, 2.1, 4.2):
                t.rod((0, 0, .03), (.15 * math.cos(a), .15 * math.sin(a), .05), .007, STEEL, 5)
        t.rod((-.19, -.20, .60), (-.24, -.20, .74), .010, STEEL, 6)
        t.ball((-.24, -.20, .76), .025, RED, 8)
    with t.at(-.78, 0, .045):                                         # seat one rides on
        t.loft([[(x0, -w, z), (x1, -w, z), (x1, w, z), (x0, w, z)] for z, x0, x1, w in ((0, -.42, .30, .17), (.44, -.38, .26, .14))], NAVY, smooth=20)
        t.box(-.42, .30, -.17, .17, .44, .56, LEATHER, e=.05)
        t.box(-.46, -.38, -.15, .15, .50, .78, LEATHER, e=.035)
    t.tube([(-1.58, .50, .05), (-1.66, .48, 1.30), (-1.66, -.48, 1.30), (-1.58, -.50, .05)], .024, STEEL, 9, bend=.20)
    for s in t.sides():
        t.tube([(-1.65, .48, .95), (-1.15, .47, .07)], .016, STEEL, 7)
        with t.at(-1.62, .24, 1.36):
            t.turn([(0, -.07), (.03, -.07), (.065, -.03), (.07, .03), (.06, .035), (0, .03)], BLACKP, 12, axis="x", caps=False, sts=[BLACKP, BLACKP, BLACKP, STEEL, LAMP])
    t.rod((-1.66, 0, 1.32), (-1.66, 0, 1.42), .012, STEEL, 6)
    t.ball((-1.66, 0, 1.44), .035, LAMPR, 8)
    t.rod((-1.66, -.40, 1.32), (-1.75, -.42, 2.35), .006, BLACKP, 4)


@model(4.6)
def rubber_boat(t):
    """inflatable boat with outboard motor, thwarts and oars, 4.5 m; origin on the water line"""
    inflatable(t)


@model(4.6)
def rubber_boat_b(t):
    """fast inflatable boat with steering stand, jockey seat and lamp bow, 4.5 m; origin on the water line"""
    inflatable(t, console=True)


# ------------------------------------------------------------------ landing craft
WELL, TOP, FLOOR = 1.72, 1.35, .18                                    # half width of the hold, height of the sides, floor of the hold
XH = 6.05                                                             # hinge of the ramp


def lifebuoy(t, r=.33):
    """ring in the xy plane with four red bands"""
    for i in range(4):
        for k, st in ((0, WHITE), (1, RED)):
            a0, a1 = math.pi / 2 * i + (.95 if k else 0), math.pi / 2 * i + (1.571 if k else .95)
            n = 5 if k == 0 else 3
            t.tube([(r * math.cos(a0 + (a1 - a0) * j / n), r * math.sin(a0 + (a1 - a0) * j / n), .06) for j in range(n + 1)], .058, st, 8, caps=False)


def hull(t):
    """flat bottom that rises to the ramp, square stern, hold between two hollow sides"""
    #       x     bottom  bilge  side   half widths: bottom, side
    St = [(-7.0, -.30, -.10, TOP, 1.95, 2.14), (-6.6, -.55, -.32, TOP, 2.00, 2.18), (-5.4, -.70, -.46, TOP, 2.02, 2.20), (3.2, -.70, -.46, TOP, 2.02, 2.20), (4.6, -.58, -.34, TOP + .03, 2.00, 2.20), (5.5, -.34, -.10, TOP + .10, 1.97, 2.18), (6.25, .02, .22, TOP + .22, 1.95, 2.14)]

    def cut(s, z):                                                    # half width of the side at height z
        x, zb, zc, zt, wb, wt = s
        return wt - .03 * max(0, 1 - (z - zc) / 1.6)
    wl = .12
    under = [[(s[0], -cut(s, max(wl, s[2])), max(wl, s[2])), (s[0], -cut(s, s[2]), s[2]), (s[0], -s[4], s[1]), (s[0], 0, s[1] - .01), (s[0], s[4], s[1]), (s[0], cut(s, s[2]), s[2]), (s[0], cut(s, max(wl, s[2])), max(wl, s[2]))] for s in St]
    t.loft(under, ANTI, close=False, smooth=35)
    for s in t.sides():
        t.loft([[(q[0], cut(q, max(wl, q[2])), max(wl, q[2])), (q[0], cut(q, .7), .7), (q[0], q[5], q[3])] for q in St], HULL, close=False, smooth=35)
        q = St[-1]                                                    # front end of the hollow side
        t.poly([(q[0], WELL, -.02), (q[0], q[4], q[1]), (q[0], cut(q, q[2]), q[2]), (q[0], q[5], q[3]), (q[0], WELL, q[3])], HULL)
        for z, w in ((.78, .05), (TOP - .06, .055)):                  # rubbing strakes
            t.tube([(x, y + .01, z + (zt - TOP) * (z > 1)) for x, _, _, zt, _, y in St], w, RUBBER if z > 1 else HULL, 7)
        for x in (-4.6, -2.9, -1.2, .5, 2.2, 3.35):                    # upright pads between the strakes
            t.box(x - .07, x + .07, 2.17, 2.235, .30, .76, HULL, e=.015)
        for x in (-5.4, -2.0, 1.4):                                   # old tyres as fenders
            with t.at(x, 2.33, .62):
                t.turn([(.20, .09), (.18, .0), (.20, -.09), (.33, -.10), (.38, -.05), (.38, .05), (.33, .10), (.20, .09)], RUBBER, 20, axis="y", caps=False)
                t.tube([(-.03, -.04, .30), (-.03, -.10, .74), (.03, -.10, .74), (.03, -.04, .30)], .010, ROPE, 4)
        t.decal("w_l13", (4.15, 2.19, .58), (-1, 0, 0), (0, 0, 1), 1.10, bend=True)
        t.decal("w_draught", (5.62, 2.17, .42), (-1, .03, 0), (0, 0, 1), .28, bend=True)
        t.decal("emblem", (2.85, 2.20, 1.02), (-1, 0, 0), (0, 0, 1), .44, bend=True)
        # hold: inner wall with ribs, walkway on top with flush hatches
        with t.on((-3.3, WELL, 0), (1, 0, 0), (0, 0, 1)):
            t.plate([(0, FLOOR - .2), (9.55, FLOOR - .2), (9.55, TOP + .22), (8.8, TOP + .10), (7.9, TOP + .03), (6.5, TOP), (0, TOP)], .01, HULL, e=0, z=-.01, back=False)
            for i in range(12):
                t.box(.35 + .76 * i, .41 + .76 * i, FLOOR - .01, TOP - .10, 0, .05, HULL, e=.008)
            t.box(.02, 9.5, TOP - .12, TOP - .05, 0, .06, HULL, e=.01)
        t.loft([[(x, y, zt), (x, WELL, zt)] for x, _, _, zt, _, y in St], DECK, close=False, smooth=30)
        for x in (-2.4, .1, 2.5):
            with t.on((x, 1.95, TOP), (1, 0, 0), (0, 1, 0)):
                t.plate(rect(-.28, .28, -.17, .17, .05), .018, HULL, e=.006, back=False)
                t.tube([(-.05, 0, .018), (-.05, 0, .045), (.05, 0, .045), (.05, 0, .018)], .008, STEEL, 5)
        R_ = [(-3.3 + 1.5 * i, 2.10) for i in range(6)]               # handrail of pipe with one wire
        t.tube([(x, y, TOP + .85) for x, y in R_], .018, WHITE, 7)
        t.tube([(x, y, TOP + .45) for x, y in R_], .007, STEEL, 4)
        for x, y in R_:
            t.rod((x, y, TOP), (x, y, TOP + .85), .016, WHITE, 6)
        for x in (4.9, -6.3):                                         # bollards
            z = TOP if x < 0 else TOP + .06
            for dx in (-.13, .13):
                with t.at(x + dx, 1.96, z):
                    t.turn([(.055, -.02), (.050, .17), (.072, .19), (.072, .22), (0, .225)], DARK, 12, caps=False)
        t.solid([(x, y, z) for x in (-3.5, 6.2) for y in (WELL, 2.2) for z in (-.6, TOP)])
    t.box(XH - .01, XH + .09, -WELL, WELL, FLOOR - .25, FLOOR - .01, HULL, e=.01)
    # floor of the hold with lashing rings
    t.box(-3.4, XH, -WELL, WELL, FLOOR - .05, FLOOR, DECK, e=0, skip="b")
    for i in range(0 if t.lod else 6):
        for y in (-1.1, 1.1):
            with t.at(-2.6 + 1.5 * i, y, FLOOR):
                t.turn([(.07, 0), (.06, .012), (0, .014)], STEEL, 10, caps=False)
                t.tube([(.05 * math.cos(a), .05 * math.sin(a), .02) for a in [math.pi / 4 * i for i in range(8)]], .008, DARK, 4, closed=True)
    t.solid([(x, y, z) for x in (-7.0, 4.0) for y in (-2.1, 2.1) for z in (-.7, FLOOR)])
    t.solid([(x, y, z) for x in (4.0, XH) for y in (-2.1, 2.1) for z in (0, FLOOR)])


def ramp(t, angle):
    """bow ramp; angle from lying flat ahead (0) to upright (90)"""
    a = math.radians(angle)
    L, c, s = 2.25, math.cos(a), math.sin(a)
    o = (XH + .12, 0, .12)
    with t.on(o, (0, -1, 0), (c, 0, s)):                              # its z looks aft and up: the side one walks on
        t.plate([(-1.66, 0), (1.66, 0), (1.66, L - .1), (1.56, L), (-1.56, L), (-1.66, L - .1)], .03, HULL, e=.008, z=-.03)
        for i in range(10 if t.lod < 2 else 0):
            t.box(-1.45, 1.45, .16 + .205 * i, .20 + .205 * i, 0, .025, DARK, e=.006)
        with t.at(0, 0, -.03):
            for x in (-1.62, -.83, -.02, .79, 1.58):                  # stiffeners on the outside
                t.box(x, x + .04, .05, L - .06, -.10, 0, HULL, e=.008)
            for y in (.06, .78, 1.50, L - .10):
                t.box(-1.62, 1.62, y, y + .04, -.085, 0, HULL, e=.008)
        t.decal("w_ramp", (0, 1.16, -.118), (-1, 0, 0), (0, 1, 0), 2.6)
        for q in (-1, 1):
            t.tube([(q * 1.60, L - .25, 0), (q * 1.60, L - .25, .09), (q * 1.60, L - .12, .09), (q * 1.60, L - .12, 0)], .016, STEEL, 6, bend=.03)
        t.solid([(x, y, z) for x in (-1.66, 1.66) for y in (0, L) for z in (-.12, .0)])
    for i in range(9):
        y = -1.6 + .37 * i
        t.rod((o[0], y, o[2] - .01), (o[0], y + .20, o[2] - .01), .035, DARK, 9)
    for q in t.sides():                                               # chain from the winch over a post
        tip = (o[0] + (L - .18) * c - .09 * s, 1.60, o[2] + (L - .18) * s + .09 * c)
        t.box(5.55, 5.67, 1.84, 1.96, TOP, TOP + .80, HULL, e=.012)
        with t.at(5.61, 1.78, TOP + .72):
            t.turn([(.10, -.035), (.07, -.01), (.07, .01), (.10, .035)], DARK, 14, axis="y")
            t.rod((0, -.05, 0), (0, .08, 0), .02, STEEL, 7)
        t.tube([tip, (5.63, 1.78, TOP + .80)], .013, STEEL, 5)
        t.tube([(5.56, 1.78, TOP + .79), (4.85, 1.90, TOP + .22)], .013, STEEL, 5)
        with t.at(4.72, 1.92, TOP + .20):
            t.turn([(.16, -.14), (.16, -.12), (.09, -.11), (.095, .11), (.16, .12), (.16, .14)], DARK, 14, axis="y")
            t.box(-.14, .14, -.15, .15, -.19, -.15, DARK, e=.005)
            for y in (-.16, .145):
                t.box(-.05, .05, y, y + .015, -.16, .05, DARK, e=.003)


def aft(t):
    """engine deck: bulkhead, hatch, exhausts, rails, things of the crew"""
    x0, x1 = -6.98, -3.3
    t.box(x1 - .03, x1, -WELL, WELL, FLOOR - .05, TOP, HULL, e=.006)
    t.box(-7.0, x1, -WELL, WELL, TOP - .02, TOP, DECK, e=0, skip="b")
    t.poly([(-7.0, -2.14, TOP), (-7.0, -2.125, .7), (-7.0, -2.114, .12), (-7.0, 2.114, .12), (-7.0, 2.125, .7), (-7.0, 2.14, TOP)][::-1], HULL)
    t.poly([(-7.0, -2.114, .12), (-7.0, -2.11, -.10), (-7.0, -1.95, -.30), (-7.0, 1.95, -.30), (-7.0, 2.11, -.10), (-7.0, 2.114, .12)][::-1], ANTI)
    t.decal("w_name", (-7.0, 0, .72), (0, -1, 0), (0, 0, 1), 1.7)
    for s in t.sides():
        t.rod((-7.10, 1.35, .42), (-6.9, 1.35, .42), .075, DARK, 12)  # exhaust
        t.decal("grime", (-7.003, 1.35, .62), (0, -1, 0), (0, 0, 1), .7, .7)
        R_ = [(-3.35, 2.05), (-4.9, 2.05), (-6.90, 2.02), (-6.92, .55)]
        t.tube([(x, y, TOP + .85) for x, y in R_], .018, WHITE, 7, bend=.10)
        t.tube([(x, y, TOP + .45) for x, y in R_], .007, STEEL, 4)
        for x, y in ((-4.1, 2.05), (-4.9, 2.05), (-5.9, 2.04), (-6.88, 1.98), (-6.92, 1.25), (-6.92, .55)):
            t.rod((x, y, TOP), (x, y, TOP + .85), .016, WHITE, 6)
        with t.at(-6.95, 1.60, TOP + .46, yaw=-90):
            with t.on((0, 0, 0), (1, 0, 0), (0, 0, 1)):
                lifebuoy(t) if s > 0 else None
        with t.at(-7.15, .72, -.62):                                  # propeller, rudder
            t.turn([(.0, -.06), (.05, -.03), (.06, .08)], BRASS, 10, axis="x")
            for i in range(4):
                with t.at(0, 0, 0, roll=90 * i):
                    t.grid(lambda u, v: (.05 - .10 * u, (-.11 + .22 * u) * math.sin(math.pi * (.15 + .8 * v)), .05 + .22 * v), 2, 4, BRASS, thick=.008)
            t.rod((.10, 0, 0), (1.4, 0, .12), .035, STEEL, 8)
            t.prism(soften([(-.50, -.24), (-.14, -.24), (-.10, .40), (-.40, .40)], .05), -.018, .018, ANTI, e=.006)
            t.rod((-.24, 0, .38), (-.24, 0, .75), .03, DARK, 7)
    for x in (-3.08,):                                                # ladder down into the hold
        for y in (.95, 1.33):
            t.rod((x - .10, y, FLOOR), (x - .10, y, TOP + .7), .018, WHITE, 6)
        for i in range(5):
            t.rod((x - .10, .95, .42 + .22 * i), (x - .10, 1.33, .42 + .22 * i), .014, WHITE, 6)
    with t.on((-6.32, 0, TOP), (1, 0, 0), (0, 1, 0)):                 # engine hatch
        t.plate(rect(-.38, .38, -.62, .62, .06), .12, HULL, e=.015)
        for i in range(5):
            t.box(-.26, .26, -.48 + .20 * i, -.42 + .20 * i, .12, .145, BLACKP, e=.006)
    t.solid([(x, y, z) for x in (-7.0, -3.3) for y in (-2.1, 2.1) for z in (-.3, TOP)])


def house(t, x0, x1, w, z0, h, y0=0):
    """wheelhouse: thin walls with real windows, overhanging roof, stand and wheel inside"""
    rake, lo, hi = .16, h * .47, h * .88
    with t.at(0, y0, z0):
        for s in t.sides():
            with t.on((x1, w, 0), (-1, 0, 0), (0, 0, 1)):
                L = x1 - x0
                o = [(0, 0), (L, 0), (L, h), (rake, h)]
                n = max(1, round(L / .85))
                hs = [rect(.22 + (L - .30) / n * i, .22 + (L - .30) / n * (i + 1) - .12, lo, hi, .07) for i in range(n)]
                if s < 0:                                             # door on the right side, at the back
                    door = rect(L - .82, L - .10, .10, h - .10, .08)
                    hs = [q for q in hs if max(p[0] for p in q) < L - .84] or [rect(.22, L - .95, lo, hi, .07)]
                    t.plate(o, .03, WHITE, e=0, z=-.03, holes=hs + [door])
                    t.plate(inset(door, -.035), .016, HULL, e=.005, holes=[inset(door, .004)], back=False)
                    win = rect(L - .68, L - .24, lo + .02, hi - .06, .10)
                    t.plate(inset(door, .008), .025, WHITE, e=.006, z=-.022, holes=[win])
                    with t.at(L - .46, (lo + hi - .04) / 2, .0):
                        window(t, .44, hi - lo - .08, .10, WHITE)
                    t.tube([(L - .74, h * .42, 0), (L - .74, h * .42, .05), (L - .74, h * .50, .05), (L - .74, h * .50, 0)], .010, STEEL, 5, bend=.02)
                else:
                    t.plate(o, .03, WHITE, e=0, z=-.03, holes=hs)
                for q in hs:
                    a, b = min(p[0] for p in q), max(p[0] for p in q)
                    with t.at((a + b) / 2, (lo + hi) / 2, 0):
                        window(t, b - a, hi - lo, .07, WHITE)
                t.box(0, L, 0, .10, 0, .014, HULL, e=.004)
        k = math.hypot(rake, h)
        with t.on((x1, 0, 0), (0, 1, 0), (-rake, 0, h)):              # front, leaning back
            hs = [rect(-w + .09 + (2 * w - .18) / 3 * i + .04, -w + .09 + (2 * w - .18) / 3 * (i + 1) - .04, lo, hi, .06) for i in range(3)]
            t.plate(rect(-w, w, 0, k), .03, WHITE, e=0, z=-.03, holes=hs)
            for q in hs:
                a, b = min(p[0] for p in q), max(p[0] for p in q)
                with t.at((a + b) / 2, (lo + hi) / 2, 0):
                    window(t, b - a, hi - lo, .06, WHITE)
                    t.rod((0, (hi - lo) / 2 - .02, .03), (.14, -.08, .016), .007, BLACKP, 4)
            t.box(-w, w, 0, .10, 0, .014, HULL, e=.004)
            t.decal("emblem", (0, lo * .56, .002), (1, 0, 0), (0, 1, 0), min(.5, lo * .6))
        with t.on((x0, 0, 0), (0, -1, 0), (0, 0, 1)):
            q = rect(-.34, .34, lo + .05, hi - .02, .07)
            t.plate(rect(-w, w, 0, h), .03, WHITE, e=0, z=-.03, holes=[q])
            with t.at(0, (lo + hi + .03) / 2, 0):
                window(t, .68, hi - lo - .07, .07, WHITE)
        if t.lod == 2:                                                # far away the holes are gone: dark panes instead
            t.keep = True
            for s in t.sides():
                t.box(x0 + .25, x1 - rake - .15, w, w + .01, lo, hi, PANE, e=0)
            with t.on((x1, 0, 0), (0, 1, 0), (-rake, 0, h)):
                t.plate(rect(-w + .12, w - .12, lo, hi), .01, PANE, e=0)
            t.keep = False
        # roof: crowned sheet with a visor
        X0, X1, W = x0 - .10, x1 + .14, w + .12
        t.grid(lambda u, v: (X0 + (X1 - X0) * u, W * (2 * v - 1), h + .05 + .07 * (1 - (2 * v - 1) ** 2)), 2, 10, HULL, smooth=50, thick=.03, back=WHITE)
        t.tube([(X0, -W, h + .035), (X1, -W, h + .035), (X1, W, h + .035), (X0, W, h + .035)], .026, HULL, 6, bend=.06, closed=True)
        t.box(x0 + .03, x1 - .03, -w + .03, w - .03, .0, .03, DECK, e=0)
        t.box(x0 + .03, x1 - rake - .02, -w + .03, w - .03, h - .01, h + .01, INSIDE, e=0)
        t.box(x1 - .55, x1 - .10, -w + .04, w - .04, .03, lo - .06, NAVY, e=.02)      # steering stand
        t.decal("panel", (x1 - .32, -.25, lo - .055), (0, -1, 0), (1, 0, 0), .6)
        with t.on((x1 - .60, .25, lo - .15), (0, -1, 0), (0, 0, 1)):
            t.tube([(.26 * math.cos(a), .26 * math.sin(a), .04) for a in [math.pi / 9 * i for i in range(18)]], .016, STICK, 6, closed=True)
            for i in range(6):
                a = math.pi / 3 * i
                t.rod((0, 0, .04), (.34 * math.cos(a), .34 * math.sin(a), .04), .012, STICK, 5)
        t.solid([(x, y, z) for x in (x0, x1) for y in (-w, w) for z in (0, h)])
    return z0 + h


def mast(t, x, y, z, h=2.3):
    """mast with crossbar, lamps, radar scanner, flag line"""
    with t.at(x, y, z):
        t.rod((0, 0, 0), (0, 0, h), .045, WHITE, 10, r2=.030)
        for q in t.sides():
            t.rod((-.55, .40, 0), (0, .02, h * .62), .020, WHITE, 6)
        t.rod((0, -.62, h * .80), (0, .62, h * .80), .016, WHITE, 6)
        t.box(-.02, .36, -.10, .10, h * .55, h * .55 + .03, WHITE, e=.005)
        with t.at(.22, 0, h * .55 + .03):
            t.turn([(.11, 0), (.11, .10), (.04, .13), (.04, .17), (0, .17)], WHITE, 14, caps=False)
            with t.at(0, 0, .20, yaw=35):
                t.box(-.045, .045, -.52, .52, -.03, .05, WHITE, e=.015)
        for zz, l in ((h + .03, LAMP), (h * .90, LAMPR)):
            with t.at(.0 if zz > h else .07, 0, zz):
                t.turn([(.04, -.02), (.045, 0), (.04, .01), (.04, .08), (.045, .09), (0, .11)], l, 10, caps=False, sts=[BLACKP, BLACKP, l, BLACKP, BLACKP])
        t.rod((0, .60, h * .80), (0, .60, h * .80 + 1.5), .007, BLACKP, 4)


def cargo(t):
    """what the crew keeps on the engine deck: deck chair, sunshade, washing line"""
    with t.at(-6.15, -1.28, TOP, yaw=160):                            # deck chair
        for q in t.sides():
            t.tube([(.48, .27, .0), (-.48, .27, .86)], .016, STICK, 6)
            t.tube([(-.42, .24, .0), (.40, .24, .36)], .016, STICK, 6)
        for x, z in ((.40, .36), (-.48, .86)):
            t.rod((x, -.29, z), (x, .29, z), .016, STICK, 6)
        for i in range(5):
            y0 = -.21 + .084 * i
            st = S("canvas", ((.48, .07, .04), (.60, .56, .46))[i % 2], wear=0)
            t.grid(lambda u, v: (.40 - .88 * u, y0 + .084 * v, .36 + .50 * u - .25 * math.sin(math.pi * u) ** .9), 8, 1, st, smooth=70, thick=.006)
    with t.at(-5.62, -1.72, TOP):                                     # sunshade
        t.turn([(.16, 0), (.16, .05), (.03, .08)], DARK, 12)
        t.rod((0, 0, 0), (-.10, .06, 2.05), .018, STICK, 7)
        with t.at(-.10, .06, 1.98, roll=-8, pitch=-8):
            n = 10
            for i in range(n):
                a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
                st = S("canvas", ((.60, .28, .03), (.62, .58, .48))[i % 2], wear=0)
                f = [(.95 * math.cos(a), .95 * math.sin(a), -.25), (.95 * math.cos(b), .95 * math.sin(b), -.25), (0, 0, .10)]
                m = [(.5 * math.cos(a), .5 * math.sin(a), -.045), (.5 * math.cos(b), .5 * math.sin(b), -.045)]
                for g in ([f[0], f[1], m[1], m[0]], [m[0], m[1], f[2]]):
                    t.poly(g, st, smooth=50), t.poly([(p[0], p[1], p[2] - .005) for p in g][::-1], st.dark(.6), smooth=50)
            t.ball((0, 0, .12), .025, STICK, 7)
    with t.at(-6.55, -.95, TOP):
        t.box(-.22, .22, -.18, .18, 0, .34, WOOD, e=.008)
        t.turn([(.035, .34), (.03, .46), (.012, .50), (.012, .56)], S("plastic", (.25, .32, .10), wear=0), 9)
        with t.at(.10, .06, .34):
            t.turn([(0, 0), (.035, 0), (.04, .09), (.036, .09), (.03, .01), (0, .012)], WHITE, 9, caps=False)


def flag(t, x, y, z):
    """ensign of the garrison on a short staff, blowing aft"""
    t.rod((x, y, z), (x - .30, y, z + 1.5), .016, STICK, 7, r2=.011)
    t.ball((x - .305, y, z + 1.53), .028, BRASS, 8)
    def cloth(u, v, o=0.0):
        k = .07 * u * math.sin(u * 7 + v * 1.5) + o
        return (x - .17 - .10 * v - .85 * u, y + k, z + .88 + .55 * v - .10 * u * u)
    st = S("canvas", (.62, .27, .03), wear=0)
    t.grid(lambda u, v: cloth(1 - u, v, -.003), 12, 4, st, smooth=70), t.grid(lambda u, v: cloth(u, v, .003), 12, 4, st, smooth=70)
    for s in (1, -1):
        t.decal("emblem", (x - .66, y + s * .05, z + 1.13), (-s, 0, 0), (0, 0, 1), .42, bend=True)


def washing(t, a, b):
    """line with the crew's washing between two points"""
    def p(q):
        return tuple(a[i] + (b[i] - a[i]) * q - (.14 * math.sin(math.pi * q) if i == 2 else 0) for i in range(3))
    t.tube([p(i / 8) for i in range(9)], .005, ROPE, 4)
    d = ((b[0] - a[0]), (b[1] - a[1]), 0)
    shapes = (([(-.20, 0), (-.34, -.14), (-.26, -.22), (-.19, -.17), (-.19, -.60), (.19, -.60), (.19, -.17), (.26, -.22), (.34, -.14), (.20, 0), (.08, -.05), (-.08, -.05)], (.55, .57, .58)),
              ([(-.20, 0), (-.27, -.38), (-.05, -.40), (0, -.20), (.05, -.40), (.27, -.38), (.20, 0)], (.50, .09, .07)),
              ([(-.06, 0), (-.06, -.30), (.10, -.38), (.14, -.30), (.05, -.22), (.05, 0)], (.56, .33, .05)),
              ([(-.24, 0), (-.24, -.52), (.24, -.52), (.24, 0)], (.13, .22, .30)))
    for i, (o, c) in enumerate(shapes):
        q = (.16, .44, .64, .84)[i]
        with t.on(p(q), d, (.04, 0, 1)):
            t.plate(o, .012, S("canvas", c, wear=0), e=0, z=-.006, smooth=20)
            for x in (-.12, .10) if i != 2 else (0,):
                t.box(x - .008, x + .008, -.04, .035, -.012, .014, WOOD, e=0)


@model(14.0)
def landing_craft(t):
    """flat landing craft with bow ramp and wheelhouse aft, 14 m; origin on the water line in the middle; stands at the quay or off the beach"""
    hull(t), ramp(t, 68), aft(t), cargo(t)
    z = house(t, -5.75, -3.85, 1.05, TOP, 2.05)
    mast(t, -5.05, 0, z + .09)
    with t.at(-4.05, .70, z + .10):                                   # search lamp and horn
        t.rod((0, 0, 0), (0, 0, .16), .02, WHITE, 7)
        with t.at(0, 0, .28, pitch=10):
            t.turn([(0, -.14), (.05, -.14), (.12, -.10), (.15, .05), (.14, .08), (0, .06)], WHITE, 16, axis="x", caps=False, sts=[WHITE, WHITE, WHITE, STEEL, LAMP])
    with t.at(-4.10, -.62, z + .16):
        t.turn([(.02, -.30), (.02, -.05), (.035, .05), (.08, .14), (.085, .14), (.06, .08), (0, .02)], BRASS, 12, axis="x", caps=False)
    with t.on((-4.80, 1.06, TOP + .46), (-1, 0, 0), (0, 0, 1)):
        lifebuoy(t, .28)
    flag(t, -6.95, -.25, TOP + .30)
    washing(t, (-5.15, .25, z + 1.75), (-6.9, 1.9, TOP + .9))
    with t.at(-2.5, -1.05, FLOOR):
        coil(t, .30, 5, .030, ROPE)
    bucket(t, -2.9, .45, FLOOR)
    for i in range(3):
        jerrycan(t, -3.12, -.15 - .2 * i, FLOOR, 90, (RED, NAVY, NAVY)[i])
    with t.at(5.61, -1.90, TOP + .80):                                # bell of the sea cow
        t.tube([(0, 0, 0), (0, 0, .30), (0, .22, .30), (0, .22, .24)], .014, DARK, 6, bend=.06)
        with t.at(0, .22, .24):
            t.turn([(.10, -.17), (.085, -.14), (.06, -.05), (.05, -.01), (0, 0)], BRASS, 14, caps=False)
            t.ball((0, 0, -.17), .022, DARK, 6)


@model(14.0)
def landing_craft_b(t):
    """landing craft on the beach: ramp down, tall bridge on its right side; 14 m, origin on the water line"""
    hull(t), ramp(t, -7), aft(t)
    t.box(-6.0, -4.05, -1.98, -.72, TOP, TOP + 1.25, HULL, e=.03)
    with t.on((-4.05, -1.35, TOP), (0, 1, 0), (0, 0, 1)):
        t.decal("w_name", (0, .7, .004), (1, 0, 0), (0, 1, 0), 1.0)
    z = house(t, -6.0, -3.95, .72, TOP + 1.25, 1.95, y0=-1.35)
    mast(t, -5.3, -1.35, z + .09, 1.9)
    for y in (-.50, -.12):                                            # steps to the bridge
        t.prism([(-6.35, TOP), (-6.25, TOP), (-5.05, TOP + 1.25), (-5.15, TOP + 1.25)], y - .02, y + .02, HULL, e=.004)
    for i in range(6):
        t.box(-6.20 + .19 * i, -5.98 + .19 * i, -.48, -.14, TOP + .17 + .20 * i, TOP + .195 + .20 * i, TREAD, e=.004)
    flag(t, -6.95, -.25, TOP + .30)
    washing(t, (-5.3, -.9, z + 1.2), (-6.9, 1.9, TOP + .9))
    with t.at(-2.5, -1.05, FLOOR):
        coil(t, .30, 5, .030, ROPE)
    duck(t, 1.2, .2, FLOOR, 1.5, 10)
