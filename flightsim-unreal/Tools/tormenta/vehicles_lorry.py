"""Heavy bonneted 6x6 lorry and its versions. Same places of wheels, seats and load floor as SM_FortLorry_* (fort_vehicles.json), so it can replace
them. Models ending in _body are without wheels: the game turns and steers lorry_wheel in the places WHEELS."""
import math
import random

from mathutils import Vector, noise

from kit import (BLACKP, BURLAP, CAMO, CANVAS, CANVASC, DARK, DECAL, GLASS, LAMP, LAMPO, LAMPR, OLIVE, PANE, PLASTIC, PLY, RED, RUBBER, S, STEEL, TREAD, WHITE, WOOD, YELLOW, inset,
                 model, rect, soften)
from textures import DECALS, decal_uv

LEATHER = S("plastic", (.10, .052, .028), wear=0)
INSIDE = S("paint", (.085, .090, .050), wear=.3)
ROPE = S("burlap", (.55, .47, .32), wear=0)
WEB = S("canvas", (.13, .115, .075), wear=0)
BRASS = S("steel", (.55, .36, .11), wear=0)
DUCKY = S("plastic", (.86, .50, .035), wear=0)
STICK = S("plastic", (.215, .135, .070), wear=0)                        # round wood: boards would run around it
OAK = S("wood", wear=0)
WALNUT = S("painted_wood", (.115, .040, .016), wear=.5, shade=.8)
MUD = S("plaster", (.105, .070, .040), wear=0, shade=.55)
WORN = CAMO.but(wear=1.0)                                               # parts that are touched and knocked every day
HOOP = S("rust", (.16, .15, .13), wear=0)
MAHOGANY = S("painted_wood", (.20, .062, .022), wear=0)
BEAK = S("plastic", (.75, .17, .02), wear=0)
AX = ((2.55, True), (-1.35, False), (-2.65, False))
R = .56

_x, _y, _w, _h = DECALS["leer"]                                       # the same lettering in two lines
DECALS["leer_1"], DECALS["leer_2"] = (_x, _y, 148, _h), (_x + 148, _y, _w - 148, _h)


def arc(x, z, r, a0, a1, n):
    return [(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), z + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def scuff(t, n0, w):
    """wears off the faces built since n0: w = how much, or a function(height of the face above the ground)"""
    for i in range(n0, len(t.F)):
        f = t.F[i]
        t.F[i] = (*f[:4], w(sum(p.z for p in f[0]) / len(f[0])) if callable(w) else w, *f[5:])


def rivets(t, pts, r, st=CAMO, h=.006):
    """round heads at (x, y) of the frame, few faces; h = their top"""
    for x, y in pts if t.lod == 0 else ():
        t.begin()
        q = [(x + r * math.cos(a), y + r * math.sin(a), h - r * .8) for a in [2 * math.pi * i / 5 for i in range(5)]]
        for a, b in zip(q, q[1:] + q[:1]):
            t.poly([a, b, (x, y, h)], st, smooth=80, worn=st.wear)
        t.end()


def curve(pts, k=4):
    """smooth line through the points, k pieces from one to the next (hoses)"""
    P = [Vector(p) for p in (pts[0], *pts, pts[-1])]
    return [(b * 2 + (c - a) * q + (a * 2 - b * 5 + c * 4 - d) * q * q + (b * 3 - a - c * 3 + d) * q ** 3) / 2 for a, b, c, d in zip(P, P[1:], P[2:], P[3:]) for q in [i / k for i in range(k)]] + [P[-1]]


def mud(t, P, L, H, n, seed=1, r=.05):
    """dried splashes on a surface P(u, v), in metres along its dirty edge and away from it: thick at the edge, single drops further up"""
    if t.lod:
        return
    g = random.Random(seed)
    for _ in range(n):
        v = H * g.random() ** 2.4
        u, k = L * g.random(), r * (1 - .7 * v / H) * (.15 + g.random() ** 2.5)
        c = Vector(P(u, v))
        nrm = (Vector(P(u + .01, v)) - c).cross(Vector(P(u, v + .01)) - c).normalized()
        rim = []
        for a in [2 * math.pi * i / 7 for i in range(7)]:
            q = k * g.uniform(.65, 1.15)
            rim.append(Vector(P(max(0, min(L, u + q * math.cos(a))), max(0, v + q * 1.5 * math.sin(a)))) - nrm * .0012)
        t.begin()
        for a, b in zip(rim, rim[1:] + rim[:1]):
            t.poly([a, b, c + nrm * (.003 + .05 * k)], MUD, smooth=80)
        t.end()


def chassis(t):
    for s in t.sides():
        t.prism([(-3.62, .80), (-3.0, .76), (2.0, .76), (2.4, .82), (3.42, .82), (3.42, 1.0), (-3.62, 1.0)], .36, .43, DARK, e=.008)
    for x in (-3.5, -2.0, -.9, .3, 1.5, 3.2):
        t.box(x - .05, x + .05, -.40, .40, .80, .96, DARK, e=0)
    for x, steer in AX:
        t.rod((x, -.86, R), (x, .86, R), .07, DARK, 10)
        t.ball((x, .05 if steer else 0, R), .19, DARK, 12, squash=(1, .8, 1))
        for s in t.sides():
            for i in range(4):                                    # leaf spring
                L = .58 - .12 * i
                t.tube([(x + L * q, .50, R + .13 - .022 * i + (.17 - .012 * i) * q * q) for q in (-1, 0, 1)], .018, DARK, 4)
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
    def skin(u, v, inner=0.0):
        a = math.radians(a1 + (a0 - a1) * v)
        w = 1 - u
        y = y0 + (y1 - y0) * w
        fall = crown * max(0, (w - .35) / .65) ** 2.2
        q = r - inner - fall - (lip * max(0, (w - .93) / .07))
        return (x + q * math.cos(a), y, R + q * math.sin(a))
    t.grid(skin, 7, 12, st, thick=.008, back=DARK)
    if t.lod == 2:
        t.grid(lambda u, v: skin(1 - u, v, .05), 4, 14, DARK)
    n0 = len(t.F)
    t.tube([(x + (r - crown - lip) * math.cos(math.radians(a0 + (a1 - a0) * i / 16)), y1, R + (r - crown - lip) * math.sin(math.radians(a0 + (a1 - a0) * i / 16))) for i in range(17)], .011, st, 6)
    scuff(t, n0, 1.0)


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
    t.loft([ring(3.22, .625, .98, 1.70, .17, .04), ring(3.31, .610, .98, 1.68, .165, .038), ring(3.33, .585, 1.00, 1.655, .15, .035)], CAMO, caps=(False, True), smooth=40, worn=.30)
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
    t.loft([ring(2.088, .776, 1.02, 1.851, .20, .041), ring(2.078, .778, 1.02, 1.853, .20, .041)], BLACKP.but(shade=.3), caps=(False, False), smooth=40)      # gap in front of the scuttle
    t.tube([(2.07, 0, 1.888), (2.60, 0, 1.845), (3.0, 0, 1.79), (3.25, 0, 1.738)], .009, CAMO, 6)                      # hinge of the bonnet
    for s in t.sides():
        # pressed louvres in the side of the bonnet
        with t.on((2.95, .664, 1.20), (-1, .125, 0), (0, 0, 1)):
            for i in range(9 if t.lod == 0 else 0):
                x = .14 + i * .085
                t.grid(lambda u, v: (x + .05 * u, .02 + .34 * v, .004 + .022 * math.sin(math.pi * min(1, u * 1.15)) * (1 - abs(2 * v - 1) ** 6)), 2, 4, CAMO)
            for x in (.30, .78):
                t.box(x - .02, x + .02, .41, .50, .0, .022, STEEL, e=.006)
                t.tube([(x, .38, .010), (x, .44, .035), (x, .49, .024)], .008, STEEL, 5)
        with t.on((3.20, .630, 1.06), (-1, .125, 0), (0, 0, 1)):                                    # rivets along the lower edge and the rear joint
            rivets(t, [(.06 + .104 * i, .50 if i % 2 else .53) for i in range(11)], .008, CAMO, h=.006)
        with t.on((2.145, .766, 1.30), (-1, .14, 0), (0, 0, 1)):
            rivets(t, [(0, .075 * i) for i in range(5)], .008, CAMO, h=.010)
        fender(t, 2.55, .74, .66, 1.215, 8, 158)

        def wing(u, v):                                                                            # the skin of the mudguard again, for the mud on it
            a, w = math.radians(10) + u / .74, 1 - (v + .06) / .555
            q = .741 - .05 * max(0, (w - .35) / .65) ** 2.2 - .055 * max(0, (w - .93) / .07)
            return (2.55 + q * math.cos(a), 1.155 - v, R + q * math.sin(a))
        mud(t, wing, 1.88, .42, 26, 3 + s, .030)
        mud(t, lambda u, v: (2.95 - u, .668 + .125 * u, 1.17 + .125 * math.sin(math.pi * min(1, u / .8)) + v), .80, .30, 9, 7 + s, .035)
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
            mud(t, lambda u, v: (.02 + u, .02 + v, .0005), 1.2, .34, 9, 11 + s)
            t.decal("s_24v", (.90, .20, .016), (1, 0, 0), (0, 1, 0), .24)
        t.box(.62, 1.86, .76, 1.20, .545, .575, TREAD, e=.008)
        n0 = len(t.F)
        t.tube([(1.86, .78, .555), (1.86, 1.20, .555), (.62, 1.20, .555), (.62, .78, .555)], .022, CAMO, 7, bend=.05)
        scuff(t, n0, 1.0)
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
    t.loft([[(a, y, z0), (a, y, z1), (b - c, y, z1), (b, y, z1 - c), (b, y, z0 + c), (b - c, y, z0)] for y, a, b, z0, z1, c in Q], CAMO, smooth=40, worn=.16)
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
            t.plate(rect(y0 - .012, y1 + .012, .073, .717, .07), .010, RUBBER, e=.004, holes=[rect(y0 + .012, y1 - .012, .097, .693, .05)])
            c = (y0 + y1) / 2                                         # wiper, parked flat along the lower rim
            t.box(c - .30, c + .30, .128, .142, .014, .030, BLACKP, e=.003)
            t.plate([(c - .335, .040), (c - .315, .026), (c + .03, .136), (c - .03, .148)], .008, BLACKP, e=.002, z=.030)
            with t.at(c - .322, .036, 0):
                t.turn([(.020, .010), (.020, .040), (.012, .046)], DARK, 8)
    for s in t.sides():
        # posts and door
        t.panel((X1, W, 1.02), (X0, W, 1.02), (X0, W, ZB), (X1, W, ZB), .02, CAMO.but(shade=.85), e=.006)
        with t.on((X1 - .05, W + .002, 1.07), (-1, 0, 0), (0, 0, 1)):              # door, lower half: pressed panel, hinges, handle
            t.plate(rect(-.011, 1.061, -.011, .80, (.11, .06, .01, .01)), .003, BLACKP.but(shade=.3), e=0, back=False)      # gap all round
            t.plate(rect(0, 1.05, 0, .79, (.10, .05, .01, .01)), .022, WORN, e=.010)
            t.plate(soften([(.14, .12), (.92, .12), (.92, .40), (.14, .40)], .05), .008, WORN, e=.007, z=.022, back=False)
            rivets(t, [(.06 + .155 * i, .045) for i in range(7)] + [(1.01, .18 + .14 * i) for i in range(3)], .009, CAMO, h=.029)
            mud(t, lambda u, v: (.02 + u, .004 + v, .0225), 1.0, .34, 11, 17 + s)
            for y in (.12, .62):
                t.rod((-.005, y - .05, .02), (-.005, y + .05, .02), .014, CAMO, 8)
                t.box(0, .11, y - .028, y + .028, .020, .030, CAMO, e=.004)
            t.box(.86, .99, .645, .705, .020, .030, STEEL, e=.006)
            t.tube([(.88, .675, .03), (.88, .675, .062), (.97, .675, .062), (.97, .675, .03)], .010, STEEL, 7, bend=.018)
        with t.on((X1 - .05, W + .005, ZB + .028), (-1, 0, 0), (0, -lean / .78, 1)):          # upper half with the window
            o = soften([(.02, 0), (1.05, 0), (1.05, .68), (.19, .68)], [.02, .02, .10, .10])
            h = soften([(.105, .055), (.975, .055), (.975, .605), (.245, .605)], .07)
            t.plate(o, .024, WORN, e=.010, holes=[h])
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
    with t.at(1.63, -.36, 1.82, yaw=18):                                                            # the crew's lucky charm on the dashboard
        for q, e, b, st in (((0, 0, .05), .075, .75, DUCKY), ((.035, 0, .135), .046, 1, DUCKY), ((.080, 0, .130), .022, .45, BEAK)):
            t.ball(q, e, st, 9, squash=(1.1, .85, b))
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
    N = 12                                                            # columns of cloth from bow to bow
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
        sag = m ** .7 * (.078 + .020 * math.sin(i * 2.3 + v * 5))
        top = max(0, min(1, (z - 2.45) / .4))
        low = max(0, min(1, (z - 1.6) / .35))
        pull = (math.sin(2 * math.pi * (2.3 * abs(q - .5) + 1.25 * (z - 2.1) + .37 * i)) * .046 + math.sin(2 * math.pi * (3.6 * q - .9 * z + .2 * i)) * .014) * (.35 + .65 * low) * (1 - .55 * top) * m ** .6      # folds slant down from the bows
        pull *= min(1, .12 + max(0, min(math.hypot((x - a) / b, (z - 2.08) / .26) for a, b in ((-.10, .32), (-2.14, .46))) - .8) * 1.6)      # smooth under the markings
        foot = math.exp(-max(0, z - Z0) / .22)
        pull += foot * (.014 - .058 * math.sin(2 * math.pi * q) ** 2)      # drawn tight at the eyelets, bulging between them
        side = -1 if y < 0 else 1
        hem = -.022 * math.cos(math.pi * 4 * q) * (1 - low) * (v in (0, 1))
        r = math.hypot(y, z - 2.0) or 1
        return (x, y - side * (sag * (1 - top) * low + pull) + out * y / r, z - sag * top * 1.15 + hem + out * max(0, z - 2.0) / r)
    for i, k in enumerate((1.0, .86, 1.08, .93)):                     # lengths of cloth, not all equally old
        a, b = cols[0] if i == 0 else bows[i], cols[-1] if i == 3 else bows[i + 1]
        t.grid(lambda u, v: cloth(a + (b - a) * u, v), N, 26, CANVAS.dark(k), smooth=75)
        t.grid(lambda u, v: cloth(a + (b - a) * u, 1 - v, (-.075, -.08, -.12)[t.lod]), N, 26, CANVAS.dark(.45), smooth=75)      # lining
    t.grid(lambda u, v: cloth(X0, v, -.08 * (1 - u)), 1, 20, CANVAS.dark(.7), smooth=75)      # hem that closes the gap at the back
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
        t.decal("emblem", (-.10, W1 + .03, 2.08), (-1, 0, 0), (0, 0, 1), .50, bend=True, lift=.026)
        t.decal("t214", (-2.14, W1 + .03, 2.08), (-1, 0, 0), (0, 0, 1), .72, bend=True, lift=.026)
    if t.lod == 0:                                                    # mended with what was there
        t.grid(lambda u, v: cloth(-1.40 + .34 * u, .09 + .09 * v, .004), 5, 4, CANVAS.but(col=(.36, .15, .06), scale=.7), smooth=75)
    # front wall and rolled-up rear curtain
    with t.on((X1 - .04, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.plate([(prof(i / 20)[0] * .992, prof(i / 20)[1] - (.006 if 0 < i < 20 else 0)) for i in range(21)], .012, CANVAS.dark(.8), e=0, z=-.012)
    t.tube([(X0 + .03, y, 2.68 + .05 * math.cos(y * 1.3) - .02 * abs(math.sin(y * 9))) for y in [-.98 + 1.96 * i / 12 for i in range(13)]], [.06] + [.085 + .008 * math.sin(i * 2.4) for i in range(11)] + [.06], CANVAS.dark(.85), 10)
    for y in (-.5, .5):
        t.tube([(X0 - .065, y, 2.78), (X0 - .070, y, 2.60), (X0 + .02, y, 2.575)], .010, LEATHER, 4)
        t.tube([(X0 - .066, y, 2.60), (X0 - .072, y, 2.40)], .009, LEATHER, 4)
    light = WOOD.but(shade=2.0)
    crate(t, -3.18, .30, Z, .62, .80, .48, 92, st=light)              # what the army needs most
    crate(t, -3.20, .26, Z + .48, .74, .56, .42, 88, sign="socken", st=light)
    crate(t, -3.10, -.45, Z, .60, .62, .44, 84, lid=False, st=light)
    t.bag(-3.10, -.45, Z + .30, 80, L=.50, W=.40, H=.26)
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
FINE = RUBBER.but(shade=.75, scale=.45)
DRUM, NUT = S("cast", (.085, .068, .052), wear=0, scale=.5), S("rust", (.17, .14, .11), wear=0)                # brake drum from behind
TOP, FLANK, WALL, GROOVE = (RUBBER.but(shade=k) for k in (.0, .06, .12, .34))      # the shade keeps the dust of the surface down; dirt stays in the grooves


def tyre(t, x, y, side=1, r=R, w=.34, lugs=17, rim=RIM, z=None, fine=False):
    """wheel with cross-country tyre, outside towards side * y; fine: for near views, with real holes in the disc"""
    near = t.lod == 0
    fine = fine and near
    h, ri, b = w / 2, r * .56, r * (.955 if near else .985)
    d, n, m = b - ri, 56 if fine else 24 if near else 40, 40 if fine or not near else 18
    plain = [(0, .70), (.10, .90), (.50, 1.0), (.91, .84), (1, .50)]                    # carcass: share of its height, of half its width
    wall = [(0, .70), (.05, .84), (.13, .915), (.20, .935), (.215, .97), (.25, .985), (.36, 1.045), (.48, 1.075), (.60, 1.07), (.68, 1.035), (.76, .98), (.85, .87), (.92, .74), (.97, .60), (1, .40)] if fine else [(0, .70), (.10, .92), (.17, .94), (.21, .90), (.50, 1.0), (.72, 1.0), (.91, .84), (1, .50)] if near else plain
    with t.at(x, y, r if z is None else z, flip=side < 0):
        if t.lod == 2:                                                # few faces, but round
            t.turn([(ri, -h * .78), (ri + d * .6, -h), (b, -h * .62), (b, h * .62), (ri + d * .6, h), (ri, h * .78)], RUBBER, 44, axis="y", caps=False, smooth=45)
            t.turn([(0, h), (ri * .20, h * .55), (ri * .88, h * .24), (ri * 1.05, h * .84)], rim, 40, axis="y", caps=False, smooth=35)
            t.turn([(0, -h), (0, -h * .55), (ri * .68, -h * .50), (ri * .90, 0), (ri * 1.05, -h * .84)], rim, 40, axis="y", caps=False, smooth=35, sts=[DARK, DARK, DARK, rim])
            return
        C = [(ri + d * q, -h * f) for q, f in (wall if fine else plain)] + [(ri + d * q, h * f) for q, f in wall[::-1]]
        t.turn(C, RUBBER, n, axis="y", caps=False, smooth=70 if fine else 45, sts=[(FINE if fine else GROOVE) if min(a[0], b_[0]) > ri + d * .85 else FINE if fine else WALL for a, b_ in zip(C[:-1], C[1:])])
        # from behind: axle stub, brake drum, back of the disc, rim with its flange (the first point only sets the direction)
        back = [(0, -h), (0, -h * .80), (ri * .15, -h * .80), (ri * .17, -h * .66), (ri * .27, -h * .64), (ri * .28, -h * .52), (ri * .66, -h * .50), (ri * .70, -h * .44), (ri * .70, -h * .34), (ri * .67, -h * .32), (ri * .67, -h * .27),
                (ri * .70, -h * .25), (ri * .70, -h * .02), (ri * .90, -h * .02), (ri * .90, -h * .40), (ri * .965, -h * .74), (ri * 1.07, -h * .86), (ri * 1.085, -h * .78)]
        t.turn([b_ for i, b_ in enumerate(back) if fine or i in (0, 1, 4, 6, 12, 13, 15, 17)], rim, 40 if fine else 14, axis="y", caps=False, smooth=35, sts=[DRUM if fine else DARK] * (12 if fine else 4) + [rim] * (5 if fine else 3))
        hub = [(0, h * .92), (ri * .15, h * .90), (ri * .19, h * .82), (ri * .20, h * .56), (ri * .41, h * .50), (ri * .44, h * .24)]
        hub = hub if fine else hub[:1] + hub[2:]
        edge = [(ri * .90, h * .24), (ri * .95, h * .36), (ri * .965, h * .74), (ri * 1.05, h * .87), (ri * 1.085, h * .86), (ri * 1.085, h * .76)]
        if fine:
            t.turn(hub, rim, 32, axis="y", caps=False, smooth=35)
            t.turn([(0, h), (0, 0), (ri * .90, 0), *edge], rim, m, axis="y", caps=False, smooth=35, sts=[DARK] * 2 + [rim] * 6)
            ring = lambda c, e, k, q=1.0: [(c[0] + e * math.cos(a), c[1] + e * q * math.sin(a)) for a in [2 * math.pi * i / k for i in range(k)]]      # noqa: E731
            with t.on((0, h * .24, 0), (1, 0, 0), (0, 0, -1)):
                t.plate(ring((0, 0), ri * .92, m), .010, rim, e=.003, z=-.010, holes=[ring((ri * .68 * math.cos(a), ri * .68 * math.sin(a)), ri * .115, 16) for a in [math.pi / 4 * (i + .5) for i in range(8)]])
            t.rod((ri * .70, h * .20, ri * .50), (ri * .66, h * .78, ri * .47), .006, BRASS, 6)                # valve
            n0 = len(t.F)                                             # split lock ring that holds the tyre
            t.tube([(ri * 1.035 * math.sin(a), h * .875, ri * 1.035 * math.cos(a)) for a in [.06 + 6.16 * i / 40 for i in range(41)]], .0085, rim, 5)
            scuff(t, n0, .8)
            for i in range(10):                                       # back of the brake drum: nuts on washers, cooling ribs between them
                a = math.pi / 5 * i
                with t.on((ri * .50 * math.sin(a), -h * .508, ri * .50 * math.cos(a)), (1, 0, 0), (0, 0, 1)):
                    t.turn([(r * .042, 0), (r * .042, r * .008)], NUT, 10, smooth=0)
                    t.turn([(r * .030, r * .008), (r * .030, r * .034), (r * .024, r * .040)], NUT, 6, smooth=0)
                with t.on((0, -h * .505, 0), (math.sin(a + .314), 0, math.cos(a + .314)), (math.cos(a + .314), 0, -math.sin(a + .314))):
                    t.box(ri * .34, ri * .63, -.005, .005, -.002, .014, DRUM, e=0)
                with t.on((ri * .22 * math.sin(a), -h * .645, ri * .22 * math.cos(a)), (1, 0, 0), (0, 0, 1)):
                    t.turn([(r * .016, 0), (r * .013, r * .016)], NUT, 6, smooth=0)
        else:
            t.turn([*hub, *edge], rim, m, axis="y", caps=False, smooth=35)
        if not near:
            return
        for i in range(8):
            a, c = math.pi / 4 * i, math.pi / 4 * (i + .5)
            with t.on((ri * .31 * math.sin(a), h * .51, ri * .31 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                if fine:
                    t.turn([(r * .046, 0), (r * .046, r * .007)], STEEL, 10, smooth=0)
                t.turn([(r * .032, 0), (r * .032, r * .034), (r * .025, r * .042)], STEEL, 6, smooth=0) if fine else t.turn([(r * .032, 0), (r * .027, r * .038)], STEEL, 5, smooth=0)
            if not fine:                                              # holes in the disc as dark insets
                with t.on((ri * .67 * math.sin(c), h * .24 + .003, ri * .67 * math.cos(c)), (1, 0, 0), (0, 0, -1)):
                    t.poly([(ri * .115 * math.cos(q), ri * .115 * math.sin(q), 0) for q in [math.pi / 4 * k for k in range(8)]], BLACKP.but(shade=.4))
        # lugs: bars of even section that follow the carcass from the middle over the shoulder and run out on the sidewall.
        # Places: share of the height and half width of the carcass, height of the lug, slant, share of its width
        path = [(1, .03, .001, 1.10, .50), (1, .065, .019, 1.02, .86), (1, .13, .026, .90, 1), (1, .36, .027, .50, 1), (.985, .52, .027, .27, 1), (.95, .68, .027, .10, 1), (.89, .82, .026, -.03, 1), (.82, .92, .021, -.11, .97), (.75, .99, .011, -.16, .88), (.69, 1.035, .001, -.19, .66)] if fine else [(1, .03, .026, 1.0, 1), (1, .26, .026, .66, 1), (1, .50, .027, .36, 1), (.955, .72, .029, .10, 1), (.90, .855, .027, -.04, 1), (.82, .945, .016, -.12, .92), (.72, 1.0, .002, -.17, .6)]
        path = path if fine else [path[i] for i in (0, 2, 4, 6)]
        P = [(h * f, ri + d * q) for q, f, *_ in path]
        N = [(0, 1)]
        for i in range(1, len(P)):
            a, c = P[i - 1], P[min(i + 1, len(P) - 1)]
            k = math.hypot(c[0] - a[0], c[1] - a[1])
            N.append(((a[1] - c[1]) / k, (c[0] - a[0]) / k))
        cross = [(-1.44, 0), (-1.15, .15), (-1.0, .76), (-.83, 1), (.83, 1), (1.0, .76), (1.15, .15), (1.44, 0)] if fine else [(-1.2, 0), (-.88, 1), (.88, 1), (1.2, 0)]
        m = len(cross)
        for i in range(lugs):
            for s in (-1, 1):
                a, da, rows = 2 * math.pi * (i + (.5 if s > 0 else 0)) / lugs, math.pi / lugs * .47, []
                for (y_, r_), (ny, nr), (_, _, H, sk, k) in zip(P, N, path):
                    row = []
                    for e, q in cross:
                        g, c = H * q * r / R * (1 - .5 * max(0, noise.noise((i * 1.7 + e * 1.3, s * 9 + y_ * 30, 4)) - .05) if fine else 1) - (0 if q else .003 if fine else .010), a + sk * math.pi / lugs + e * da * k
                        row.append(((r_ + nr * g) * math.sin(c), s * (y_ + ny * g), (r_ + nr * g) * math.cos(c)))
                    rows.append(row)
                t.begin()
                for A, B in zip(rows[:-1], rows[1:]):
                    for j in range(m - 1):
                        f = [A[j], A[j + 1], B[j + 1], B[j]]
                        t.poly(f if s > 0 else f[::-1], FINE if fine else FLANK if j in (0, m - 2) else TOP, smooth=55 if fine else 30)
                t.poly(rows[0][::-1] if s > 0 else rows[0], FINE if fine else FLANK)
                t.end()
        if fine:
            sidewall(t, r, ri, d, h, wall, rim)
            return
        # raised letters on the sidewall: the marking bent into an arc, readable on both sides of the lorry
        u0, v0, u1, v1, _ = decal_uv("w_reifen")
        sg, K = 1 if t.m.determinant() > 0 else -1, 5
        for a0 in (0, math.pi):
            for i in range(K):
                q = []
                for k, e in ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1)):
                    a, rr = a0 - sg * d * 4.4 / r * (k / K - .5), ri + d * (.25 + .40 * e)
                    q.append(((rr * math.sin(a), h * (.945 + .06 * e) + .003, rr * math.cos(a)), (u0 + (u1 - u0) * k / K, v0 + (v1 - v0) * e)))
                q = q[::sg]
                t.poly([c[0] for c in q], DECAL, uv=[c[1] for c in q], smooth=60)
                t.F[-1] = (*t.F[-1][:6], 2)


def sidewall(t, r, ri, d, h, wall, rim):
    """markings, dust, rust and mud of the near wheel, on both sides"""
    bulge = lambda q: next(a[1] + (b[1] - a[1]) * (q - a[0]) / (b[0] - a[0]) for a, b in zip(wall, wall[1:]) if q <= b[0])      # noqa: E731

    def band(name, a0, half, q0, q1, side, K=8, rows=(0, .5, 1), lift=.0022, on=None):
        """marking bent into an arc of 2 * half degrees round a0 (0 = top), from q0 to q1 of the height of the sidewall"""
        u0, v0, u1, v1, _ = decal_uv(name)
        sg = side if t.m.determinant() > 0 else -side
        for i in range(K):
            for e0, e1 in zip(rows, rows[1:]):
                q = []
                for k, e in ((i, e0), (i + 1, e0), (i + 1, e1), (i, e1)):
                    w = q0 + (q1 - q0) * e
                    a, rr = math.radians(a0) - sg * math.radians(half) * (2 * k / K - 1), ri + d * w
                    q.append(((rr * math.sin(a), side * ((on or h * bulge(w)) + lift), rr * math.cos(a)), (u0 + (u1 - u0) * k / K, v0 + (v1 - v0) * e)))
                q = q[::sg * side]
                t.poly([c[0] for c in q], DECAL, uv=[c[1] for c in q], smooth=60)
                t.F[-1] = (*t.F[-1][:6], 2)
    for side in (1, -1):
        band("v_dust", 172, 75, .26, .40, side, 10, (0, 1), lift=.0016)       # dust that stuck above the bead
        for a in (0, 180):
            band("w_reifen", a, 42, .275, .625, side, 9)
        band("s_luft", 90, 12, .33, .57, side, 4), band("w_plopp", 270, 20, .33, .57, side, 6)
        for a in (50, 125, 225, 312):                                     # scuffs from the kerb
            band("m_scuff", a, 24, .22, .655, side, 5, lift=.0030)
    for a, half in ((20, 26), (118, 30), (235, 28)):                      # paint off the flange of the rim and round the holes
        band("v_chips", a, half, -.035, .035, 1, 8, (0, 1), on=h * .872, lift=.0016)
    for i in range(8):                                                    # rust has run from under the nuts
        a = math.pi / 4 * i
        with t.on((ri * .31 * math.sin(a), h * .51 + .0012, ri * .31 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
            t.turn([(r * (.058 + .008 * (i % 3)), 0), (r * .044, .0012)], S("rust", (.30, .13, .06), wear=0), 10, caps=False)
    for x, z, w, k in ((.0, .125, .22, .10), (-.16, -.11, .20, .10), (.15, -.12, .22, .11)):      # worn disc
        t.decal("v_chips", (x, h * .24 + .0012, z), (-1, 0, 0), (0, 0, 1), w, k)
    t.decal("run_rust", (0, h * .24 + .0016, -.19), (-1, 0, 0), (0, 0, 1), .22, .16)
    rnd = random.Random(3)                                                # mud dried in the corner between disc and rim, thickest at the bottom
    for a0, a1, k in ((142, 218, .62), (262, 290, .35)):
        n = max(4, round((a1 - a0) / 5))
        R_ = []
        for i in range(n + 1):
            a, f = math.radians(a0 + (a1 - a0) * i / n), k * math.sin(math.pi * i / n) ** .6 * rnd.uniform(.65, 1.15) + .03
            R_.append([((ri * q) * math.sin(a), h * y, (ri * q) * math.cos(a)) for q, y in ((.895 - .16 * f, .245), (.895 - .09 * f, .25 + .10 * f), (.91 + .01 * f, .26 + .20 * f), (.965, .36 + .22 * f), (.99, .30))])
        t.loft(R_, MUD, smooth=70)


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
    tyre(t, 0, 0, z=0, fine=True)


# ------------------------------------------------------------------ things that lie, stand and hang about; also for the trailers
def locker(t, x0, x1, z0, z1, y, deep, n=1, st=CAMO, sign=None, lift=0):
    """tool chest: n doors to +y, lid hinged at the inner edge (lift = degrees it stands open), hasps, drop handles at the ends"""
    L, c, h = x1 - x0, (x0 + x1) / 2, z1 - z0
    if lift:
        t.box(x0, x1, y - deep, y, z0, z0 + .03, st, e=.006)
        for a, b in ((y - deep, y - deep + .02), (y - .02, y)):
            t.box(x0, x1, a, b, z0, z1, st, e=.006)
        for a in (x0, x1 - .02):
            t.box(a, a + .02, y - deep + .02, y - .02, z0, z1, st, e=.006)
    else:
        t.box(x0, x1, y - deep, y, z0, z1, st, e=.014)
    with t.at(c, y - deep, z1, roll=lift):                            # lid with a folded rim and pressed ribs
        t.box(-L / 2 - .014, L / 2 + .014, -.008, deep + .016, -.030, .022, st, e=.010)
        for a in (.25, .5, .75):
            t.box(-L / 2 + .05, L / 2 - .05, deep * a - .018, deep * a + .018, .020, .030, st, e=0)
        for x in (-L * .34, 0, L * .34):
            t.rod((x - .05, -.016, .0), (x + .05, -.016, .0), .013, STEEL, 5)
            t.box(x - .035, x + .035, -.014, .07, .020, .027, STEEL, e=0)
    for q in (-1, 1):
        x = c + q * L * .32                                           # hasp and padlock
        t.box(x - .020, x + .020, y + .014, y + .024, z1 - .075, z1 + .005, STEEL, e=0)
        t.tube([(x, y + .018, z1 - .050), (x, y + .040, z1 - .050), (x, y + .040, z1 - .075)], .005, STEEL, 4)
        t.box(x - .020, x + .020, y + .028, y + .050, z1 - .115, z1 - .072, BRASS, e=.005)
        e = x0 if q < 0 else x1                                       # handle
        for a in (-.07, .07):
            t.box(min(e, e + q * .014), max(e, e + q * .014), y - deep / 2 + a - .02, y - deep / 2 + a + .02, z0 + h * .56, z0 + h * .68, STEEL, e=0)
        t.tube([(e + q * .018, y - deep / 2 + a, z0 + b) for a, b in ((-.07, h * .62), (-.07, h * .40), (.07, h * .40), (.07, h * .62))], .009, STEEL, 4)
    w = L / n
    for i in range(n):
        with t.on((x1 - i * w, y, z0), (-1, 0, 0), (0, 0, 1)):
            t.plate(rect(.03, w - .03, .025, h - .125, .03), .010, st, e=.006, back=False)
            if sign and i == 0:
                t.decal(sign, (w / 2, (h - .10) / 2, .011), (1, 0, 0), (0, 1, 0), min(.5, w - .12))


def chain(t, pts, n, r=.010, st=DARK):
    """n links of a chain along points"""
    P = [Vector(p) for p in pts]
    run = [0]
    for a, b in zip(P[:-1], P[1:]):
        run.append(run[-1] + (b - a).length)
    L = run[-1] / n
    for i in range(n):
        w = L * (i + .5)
        k = max(j for j in range(len(P) - 1) if run[j] <= w)
        d = (P[k + 1] - P[k]).normalized()
        o = P[k] + d * (w - run[k])
        side = d.orthogonal() if abs(d.z) > .95 else d.cross(Vector((0, 0, 1)))
        with t.on(o, d, side if i % 2 else d.cross(side)):
            t.tube([(a * L, b * L, 0) for a, b in ((-.66, 0), (-.42, .34), (.42, .34), (.66, 0), (.42, -.34), (-.42, -.34))], r, st, 4, closed=True)


def shackle(t, x, y, z, yaw=0, s=1.0):
    """lying on its side"""
    with t.at(x, y, z, yaw=yaw, scale=s):
        t.tube([(.10, .045, .02), (0, .055, .02), (-.06, .030, .02), (-.075, 0, .02), (-.06, -.030, .02), (0, -.055, .02), (.10, -.045, .02)], .016, YELLOW, 6)
        t.rod((.10, -.085, .02), (.10, .075, .02), .014, STEEL, 7)
        t.rod((.10, .065, .02), (.10, .090, .02), .024, STEEL, 6)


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
    n0 = len(t.F)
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
        if n > 1.2:                                                   # seam of the mould, and the plug where the air goes in
            seam = [body(.5, .5 + .5 * i / 8) for i in range(9)] + [(.25 - .246 * math.cos(a), 0, .735 + .246 * math.sin(a)) for a in [math.radians(-20 + 18 * i) for i in range(11)]]
            t.tube(seam, .0045, st.dark(.85), 5)
            scuff(t, n0, lambda h: .10 + .75 * max(0, min(1, 1 - (h - z - 1.27) / .62)) ** 1.5)      # handled, and dirty where it stood
            a, b, c = (Vector(body(*q)) for q in ((.535, .50), (.545, .50), (.535, .52)))
            with t.on(a, b - a, c - a) as f:
                up = 1 if f.m.to_3x3() @ Vector((0, 0, 1)) @ a > 0 else -1
            with t.on(a, (b - a) * up, c - a):
                t.turn([(.062, -.02), (.062, .006), (.050, .013), (.030, .013), (.029, .026), (.040, .029), (.040, .042), (0, .044)], BEAK, 18, caps=False)
                t.tube([(.040, 0, .036), (.075, -.02, .034), (.085, -.05, .018), (.055, -.05, .008)], .007, BEAK, 5)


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
        for q in t.sides():                                           # roped at the neck, belted over the tail
            t.tube([(.62, .33, 1.16), (1.02, 1.13, .46)], .014, ROPE, 5)
        neck = lambda z, k=0.0: [(.49 + (.345 + k) * math.cos(a), (.335 + k) * math.sin(a), z) for a in [i * math.pi / 9 for i in range(18)]]      # noqa: E731
        t.tube(neck(1.185, .030), .017, ROPE, 6, closed=True)         # the rubber swells on both sides of rope and belt
        for z in (1.132, 1.240):
            t.tube(neck(z), .054, DUCKY, 6, closed=True)

        def round_(x, out):                                           # over the back across the body, at x of its length
            P = []
            for i in range(-9, 10):
                c = -x / .5 + (1 + x / .5) * min(1, abs(i) / 9 * 1.0) ** 1.6 * .93
                q = math.acos(min(1, c) ** (1 / .85)) * (1 if abs(i) < 9 else .6)
                a = math.acos(max(-1, x / .5 / c))
                z = .29 + .30 * math.sin(q) + (max(0, -.12 - x) ** 1.6 * 1.25 * (.5 + .5 * math.sin(q)) ** .5)
                y = (.385 * c * math.sin(a) * (1 - .12 * math.cos(a)) + out * .8) * (1 if i > 0 else -1 if i else 0)
                P.append((x * S_, y * S_, (z + out) * S_ + .09))
            return P
        A, B = round_(-.415, .010), round_(-.365, .010)
        t.grid(lambda u, v: tuple(A[round(v * 18)][k] * (1 - u) + B[round(v * 18)][k] * u for k in range(3)), 1, 18, WEB, smooth=70, thick=.006) if t.lod == 0 else None
        for x in (-.440, -.340):
            t.tube(round_(x, -.008), [.012] + [.046] * 17 + [.012], DUCKY, 6)
        for q in t.sides():
            e = A[-1]
            t.tube([(e[0] + .05, e[1], e[2]), (-.95, 1.13, .46)], .016, WEB, 4)
            t.box(-.99, -.91, 1.02, 1.09, .50, .58, STEEL, e=.006)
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
    enamel, hide = S("plastic", (.74, .73, .67), wear=0), S("plastic", (.12, .018, .013), wear=.5)
    with t.at(-2.75, -.42, Z):                                        # bathtub on feet
        def tub(k, dz):
            return lambda u, v: ((.80 - .10 * (1 - v) ** 2 - k) * _sq(math.cos(2 * math.pi * u), .72) + .06 * v * (math.cos(2 * math.pi * u) < 0) * -1, (.39 - .13 * (1 - v) ** 2 - k) * _sq(math.sin(2 * math.pi * u), .72), .14 + dz + (.50 - dz) * v ** .8)
        n0 = len(t.F)
        t.grid(tub(0, 0), 26, 7, enamel, smooth=70)
        t.grid(lambda u, v: tub(.03, .05)(u, 1 - v), 26, 7, enamel, smooth=70)
        t.tube([tub(.012, 0)(i / 26, 1) for i in range(26)], .032, enamel, 7, closed=True)
        scuff(t, n0, lambda h: .30 if h > Z + .625 else .05)          # chipped enamel
        t.plate([(.70 * _sq(math.cos(a), .72) - .0, .26 * _sq(math.sin(a), .72)) for a in [2 * math.pi * i / 22 for i in range(22)]], .03, enamel, e=0, z=.13)
        for sx in (-.48, .48):
            for q in t.sides():
                t.tube([(sx, .22, .20), (sx * 1.1, .33, .12), (sx * 1.1, .31, .035), (sx * 1.1, .37, .025)], [.05, .035, .025, .03], gold, 7)
        t.tube([(.72, 0, .62), (.72, 0, .86), (.58, 0, .90), (.54, 0, .80)], .022, gold, 8, bend=.07)
        for q in t.sides():
            t.rod((.72, .10, .70), (.72, .10, .76), .035, enamel, 8)
        t.rod((.72, -.10, .68), (.72, .10, .68), .018, gold, 7)
        duck(t, -.20, .02, .47, .34, 30, n=.6)
        rnd = random.Random(8)                                        # foam, stowed wet: a heap of many bubbles
        foam = S("plastic", (.80, .81, .80), wear=0)
        t.grid(lambda u, v: (-.62 + 1.16 * u, -.27 + .54 * v, .44 + .20 * (max(0, math.sin(math.pi * u) * math.sin(math.pi * v)) ** .5) * (.72 + .18 * math.sin(u * 13 + v * 5) + .14 * math.sin(v * 17 - u * 23) + .10 * math.sin(u * 41 + v * 31))),
               18, 9, foam, smooth=80)
        for i in range(34 if t.lod == 0 else 0):
            a, q = rnd.uniform(0, 6.28), rnd.random() ** .5
            u, v, k = .5 + .46 * q * math.cos(a), .5 + .46 * q * math.sin(a), rnd.uniform(.018, .055)
            t.ball((-.62 + 1.16 * u, -.27 + .54 * v, .44 + .15 * (math.sin(math.pi * u) * math.sin(math.pi * v)) ** .5), k, foam, 6 if k < .035 else 8)
    with t.at(-1.30, .46, Z, yaw=-155):                               # wing chair
        t.box(-.36, .38, -.40, .40, .14, .30, hide, e=.03)
        t.box(-.26, .40, -.27, .27, .30, .47, hide, e=.06)
        t.grid(lambda u, v: (-.20 + .58 * u, -.25 + .50 * v, .472 + (.040 - .022 * abs(math.sin(9 * v + 3 * u)) ** 6 - .020 * abs(math.sin(7 * u - 4 * v)) ** 8) * min(1, 7 * min(u, 1 - u, v, 1 - v)) ** .5), 14, 12, hide, smooth=70)      # sat-in cushion
        with t.at(-.30, 0, .30, pitch=-12):
            with t.on((.06, 0, 0), (0, 1, 0), (0, 0, 1)):
                t.plate(soften([(-.36, 0), (.36, 0), (.37, .72), (.20, .88), (-.20, .88), (-.37, .72)], .12, 4), .16, hide, e=.05, z=-.16)
            with t.on((-.100, 0, 0), (0, -1, 0), (0, 0, 1)):          # nails round the back
                rivets(t, [(.325 * q, .06 + .085 * i) for q in (-1, 1) for i in range(8)] + [(.325 * math.cos(a) * (.8 + .2 * abs(math.cos(a))), .66 + .185 * math.sin(a)) for a in [math.pi * i / 9 for i in range(1, 9)]], .012, gold, .010)
            def pad(u, v):
                d = abs(math.sin(math.pi * 3 * (u + v)) * math.sin(math.pi * 3 * (u - v))) ** .45 if t.lod == 0 else .7
                rim = min(1, 9 * min(u, 1 - u, v, 1 - v)) ** .5
                return (.062 + rim * (.020 + .050 * d), (u - .5) * .64 * (1 - .42 * max(0, (v - .72) / .28) ** 2), .16 + .68 * v)
            t.grid(pad, 20, 20, hide, smooth=70)
            for i, k in ((2, 1), (4, 1), (1, 2), (3, 2), (5, 2), (2, 3), (4, 3), (1, 4), (3, 4), (5, 4), (2, 5), (4, 5)) if t.lod == 0 else ():
                t.ball((.088, (i / 6 - .5) * .64, .16 + .68 * k / 6), .015, gold, 6)
        for q in t.sides():
            t.box(-.30, .36, .28, .42, .28, .58, hide, e=.05)
            t.box(-.34, .02, .33, .41, .55, .98, hide, e=.035)
            n1 = len(t.F)
            t.tube([(-.24, .35, .60), (.0, .35, .598), (.36, .35, .60)], .092, hide, 12)      # worn arm
            scuff(t, n1, .55)
            for x in (-.30, .32):
                t.rod((x, .34, 0), (x, .34, .15), .022, STICK, 7, r2=.038)
    with t.at(-.02, -.62, Z):                                         # grandfather clock, lashed upright; shows the time to both sides
        cw = WALNUT

        def mould(z, *steps):                                         # profile running round the case: (sticks out, height)
            for o, h in steps:
                t.box(-.15 - o, .15 + o, -.19 - o, .19 + o, z, z + h, cw, e=.008)
                z += h
        mould(0, (.075, .09), (.055, .03), (.045, .36), (.065, .03), (.030, .03))
        t.box(-.145, .145, -.185, .185, .54, 1.62, cw, e=.010)
        mould(1.62, (.030, .03), (.065, .03), (.045, .52), (.065, .025), (.095, .035), (.075, .02))
        for yaw in (0, 180):
            with t.at(0, 0, 0, yaw=yaw):
                with t.on((-.195, 0, 0), (0, -1, 0), (0, 0, 1)):
                    with t.at(0, 1.94, 0):
                        t.turn([(.222, 0), (.222, .016), (.205, .026), (.188, .010), (0, .010)], gold, 28, caps=False)
                        t.decal("dial", (0, 0, .012), (1, 0, 0), (0, 1, 0), .37)
                    for x in (-.218, .218):                           # little columns beside the dial
                        t.turn([(.026, 1.685), (.026, 1.71), (.016, 1.725), (.018, 1.94), (.016, 2.155), (.026, 2.17), (.026, 2.195)], gold, 10, axis="y")
                    o = [(-.27, 2.28), (.27, 2.28), (.27, 2.33), (.20, 2.345), (.13, 2.40), (.085, 2.47), (.045, 2.475), (.03, 2.44), (.045, 2.40), (.03, 2.36), (-.03, 2.36), (-.045, 2.40), (-.03, 2.44),
                         (-.045, 2.475), (-.085, 2.47), (-.13, 2.40), (-.20, 2.345), (-.27, 2.33)]
                    t.plate(o, .035, cw, e=.010, z=-.005, grain=(1, 0, 0))             # swan neck pediment
                with t.on((-.145, 0, 0), (0, -1, 0), (0, 0, 1)):
                    t.plate(rect(-.12, .12, .64, 1.52, .03), .006, S("plastic", (.55, .47, .33), wear=0), e=0)
                    t.plate(rect(-.108, .108, .65, 1.51, .05, 4), .002, GLASS, e=0, z=.016, back=False)
                    t.plate(rect(-.145, .145, .61, 1.55, .03), .018, cw, e=.005, grain=(0, 1, 0), holes=[rect(-.108, .108, .65, 1.51, .05, 4)])
                    t.rod((0, 1.46, .010), (.03, .90, .010), .006, gold, 5)
                    t.ball((.03, .86, .006), .062, gold, 14, squash=(1, 1, .25))
        for y in (-.26, 0, .26):
            t.turn([(.02, 2.27), (.012, 2.33 + .10 * (y == 0)), (.03, 2.36 + .10 * (y == 0)), (.034, 2.385 + .10 * (y == 0)), (.022, 2.41 + .10 * (y == 0)), (0, 2.45 + .10 * (y == 0))], gold, 12, caps=False) if y == 0 else t.ball((0, y * .92, 2.37), .032, gold, 10)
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
    t.tube([(-.20, -1.14, 1.72), (-.20, -.86, Z + 1.45), (-.20, -.38, Z + 1.45), (-.20, .6, 1.74), (-.20, 1.14, 1.72)], .010, ROPE, 5)


def _sq(v, k):
    return math.copysign(abs(v) ** k, v)


def palm(t, h=1.25, n=9):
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
    tank(t, X0, X1, A, B, C, CAMO, (X0 + .10, -2.14, -.52, X1 - .10))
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
        t.decal("w_6000", (-1.33, A + .01, C + .10), (-1, 0, 0), (0, 0, 1), 1.5, bend=True)
        t.decal("emblem", (-.16, A + .01, C + .08), (-1, 0, 0), (0, 0, 1), .46, bend=True)
        t.decal("warn_tri", (-2.46, A + .01, C + .06), (-1, 0, 0), (0, 0, 1), .44, bend=True)
        for x0, x1 in ((X0 + .16, -2.19), (-2.09, -.57), (-.47, X1 - .16)):      # weld along the middle of each ring
            t.tube([(x0, *oval(0, A + .001, B + .001, C, 28)[1][1:]), (x1, *oval(0, A + .001, B + .001, C, 28)[1][1:])], .006, CAMO, 4)
        # suction hoses in their trays
        t.tube([(X1 - .05, 1.10, 1.30), (X0 + .22, 1.10, 1.30)], .062, RUBBER, 10)
        for x in (X1 - .05, X0 + .22):
            t.rod((x - .04, 1.10, 1.30), (x + .04, 1.10, 1.30), .078, BRASS, 12, e=.01)
        for x in (.0, -.95, -1.85, -2.5):
            t.tube([(x, .90, 1.20), (x, 1.10, 1.205), (x, 1.19, 1.25), (x, 1.19, 1.33)], .014, CAMO, 5)
    def skin(x, q, out=0.0):
        c, d = math.cos(math.radians(q)), math.sin(math.radians(q))
        return (x, (A + out) * _sq(c, .8), C + (B + out) * _sq(d, .8))
    primer = S("paint", (.20, .050, .028), wear=.8)                   # a hole was mended here, paint is on order
    t.grid(lambda u, v: skin(-.66 - .40 * u, 34 + 20 * v, .010), 2, 5, primer, smooth=50, thick=.010)
    for u in (.06, .36, .66, .94) if t.lod == 0 else ():
        for v in (.08, .92):
            t.ball(skin(-.66 - .40 * u, 34 + 20 * v, .010), .012, primer, 6)
    for x in (-2.05, -.35):
        manhole(t, x, 0, top + .03)
    t.tube([(-1.2, .0, top), (-1.2, 0, top + .24), (-1.2, .12, top + .24), (-1.2, .12, top + .15)], .028, STEEL, 8, bend=.06)
    y = -.40                                                          # handrail, on one side only: economy measure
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
    def ring(x0, x1, y0, y1, e, th, z=0.0):
        t.plate(rect(x0, x1, y0, y1, .012, 1), th, CAMO, e=.006, z=z, holes=[rect(x0 + e, x1 - e, y0 + e, y1 - e)], back=False)

    def louvres(x, y, w, h, n):                                       # vent: dark field, slats that lean outwards, frame
        t.plate(rect(x, x + w, y, y + h), .003, BLACKP.but(shade=.5), e=0, back=False)
        for i in range(n):
            q = y + h * (i + .15) / n
            t.grid(lambda u, v: (x + w * (1 - u), q + h / n * .95 * v, .004 + .022 * (1 - v)), 1, 1, CAMO, thick=.004)
        ring(x - .02, x + w + .02, y - .02, y + h + .02, .025, .024)
    for s in t.sides():                                               # side walls: frame, riveted seam, vent, strap of the roof
        with t.on((b - .01, w, z0), (-1, 0, 0), (0, 0, 1)):
            L, H = b - a - .01, z1 - z0
            ring(0, L, 0, H, .05, .014)
            rivets(t, [(x, y) for x in (.025, L - .025) for y in [.10 + .17 * i for i in range(7)]] + [(x, y) for x in (.2, .4) for y in (.025, H - .025)], .009, CAMO, h=.018)
            if s > 0:                                                 # on the right side is the ladder
                louvres(.14, .62, .34, .36, 6)
                t.plate(rect(.13, .49, .12, .48, .03), .010, CAMO, e=.005, back=False)
                for y in (.20, .40):
                    t.rod((.125, y - .035, .012), (.125, y + .035, .012), .011, STEEL, 7)
                t.box(.43, .47, .27, .33, .010, .026, STEEL, e=.004)
    with t.on((a, 0, z0), (0, -1, 0), (0, 0, 1)):                     # frame of the opening and gutter over the doors
        t.plate(rect(-w, w, 0, z1 - z0, .02), .020, CAMO, e=.006, holes=[rect(-w + .05, -.035, .05, 1.15, .02), rect(.035, w - .05, .05, 1.15, .02)])
        rivets(t, [(x, y) for x in (-w + .025, 0, w - .025) for y in [.12 + .16 * i for i in range(7)]], .009, CAMO, h=.024)
    with t.on((a - .04, 0, z1), (0, -1, 0), (0, 0, 1)):
        t.box(-w - .02, w + .02, -.012, .0, -.03, .035, CAMO, e=.003)

    def door(t):                                                      # door that lies in its frame: strap hinges, turning latch, gauges, vent
        t.plate(rect(.060, 1.055, .005, 1.085, .03), .030, CAMO, e=.008)
        ring(.075, 1.04, .02, 1.07, .022, .008, z=.030)
        for y in (.14, .56, .96):
            t.rod((.045, y - .05, .028), (.045, y + .05, .028), .016, STEEL, 8)
            t.box(.05, .21, y - .022, y + .022, .030, .040, STEEL, e=.004)
            t.bolts([(.11, y), (.18, y)], .010, h=.048)
        with t.at(.975, .60, .030):
            t.plate(rect(-.045, .045, -.075, .075, .02), .010, STEEL, e=.004)
            t.rod((0, 0, .01), (0, 0, .05), .016, STEEL, 10)
            t.tube([(0, .055, .052), (0, -.13, .052)], .013, BLACKP, 8)
        t.plate(rect(.27, .87, .775, 1.045, .03), .012, BLACKP, e=.005, z=.030, back=False)
    with t.at(a, -w + .01, z0 + .055):
        with t.on((0, 1.085, 0), (0, -1, 0), (0, 0, 1)):
            door(t)
            t.decal("gauges", (.57, .91, .043), (1, 0, 0), (0, 1, 0), .54)
            t.decal("b_treibstoff", (.57, .655, .031), (1, 0, 0), (0, 1, 0), .66)
            t.plate(rect(.095, 1.020, .075, .565, .02), .004, BLACKP, e=.002, z=.030, back=False)
            t.decal("leer_1", (.558, .435, .035), (1, 0, 0), (0, 1, 0), .38)
            t.decal("leer_2", (.558, .205, .035), (1, 0, 0), (0, 1, 0), .90)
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
    oil = S("plastic", (.012, .011, .009), wear=0)                    # diesel that ran out below the reel
    t.plate([(a + .10 + .25 * math.cos(q) * (1 + .18 * math.sin(3 * q)), .42 + .30 * math.sin(q) * (1 + .15 * math.sin(5 * q + 1))) for q in [math.pi / 9 * i for i in range(18)] if a + .10 + .25 * math.cos(q) * (1 + .18 * math.sin(3 * q)) > a + .004],
            .003, oil, e=0, z=z0 + .05, back=False)
    with t.on((a - .021, 0, 0), (0, -1, 0), (0, 0, 1)):
        for y, w_, l in ((-.30, .020, .05), (-.38, .032, .10), (-.47, .016, .07), (-.56, .024, .11), (-.64, .012, .04)):
            t.plate([(y - w_, z0 + .062), (y - w_ * .7, z0 + .05 - l * .6), (y - w_ * .25, z0 + .05 - l), (y + w_ * .25, z0 + .05 - l), (y + w_ * .6, z0 + .05 - l * .5), (y + w_, z0 + .062)], .002, oil, e=0, back=False)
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
    X0, X1, C = -3.20, .20, 2.14
    xm, hl = (X0 + X1) / 2, (X1 - X0) / 2
    rad = lambda x: .90 - .17 * ((x - xm) / hl) ** 2      # noqa: E731
    n, m = (34, 17, 12)[t.lod], (10, 5, 3)[t.lod]
    t.begin()
    rows = ((3, .39), (5, .497), (9, .955), (7, .902), (4, .556), (8, .722))      # boards of the texture of one colour, and where their joint is
    for j in range(n):                                                # staves: each one board from end to end, so the texture is stretched between two joints
        a0, a1 = 2 * math.pi * j / n, 2 * math.pi * (j + 1) / n
        k, joint = rows[t.rnd.randrange(6)]
        st = OAK.but(shade=t.rnd.uniform(.40, .62))
        for i in range(m):
            f0, f1 = i / m, (i + 1) / m
            xa, xb = X0 + (X1 - X0) * f0, X0 + (X1 - X0) * f1
            P = [(x, rad(x) * math.cos(a), C + rad(x) * math.sin(a)) for x, a in ((xa, a0), (xa, a1), (xb, a1), (xb, a0))]
            u0, u1, v0, v1 = joint + .02 + .96 * f0, joint + .02 + .96 * f1, (9 - k) / 10 + .004, (10 - k) / 10 - .004
            t.poly(P, st.but(shade=st.shade * .25) if i == 0 and math.sin(a0) < -.55 else st, uv=[(u0, v0), (u0, v1), (u1, v1), (u1, v0)], smooth=40)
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
    with t.at(X0 - .075, 0, C - .43, scale=1.35):                             # brass tap: rosette, body, spout bent down, wooden cross handle
        t.turn([(0, -.050), (.050, -.050), (.085, -.022), (.095, -.020), (.095, .02)], BRASS, 20, axis="x", caps=False)
        t.tube([(.0, 0, 0), (-.07, 0, 0), (-.13, 0, .002), (-.18, 0, -.012), (-.205, 0, -.055), (-.21, 0, -.13), (-.21, 0, -.145)], [.036, .034, .046, .036, .032, .030, .040], BRASS, 14)
        with t.at(-.13, 0, 0):
            t.turn([(.048, -.055), (.048, .045), (.034, .060), (.030, .080), (.018, .088), (.018, .150)], BRASS, 14)
        with t.at(-.13, 0, .155):
            t.turn([(.016, -.13), (.026, -.12), (.022, -.03), (.022, .03), (.026, .12), (.016, .13)], STICK, 10, axis="y")
    bucket(t, X0 - .25, 0, Z, r=.16, h=.20)
    with t.on((X0 - .0545, 0, C - .43), (0, -1, 0), (0, 0, 1)):           # what ran down below the tap
        for y, w_, l in ((-.10, .022, .20), (.02, .05, .30), (.12, .016, .16)):
            t.plate([(y - w_, -.02), (y - w_ * .8, -l * .5), (y - w_ * .3, -l), (y + w_ * .3, -l * .97), (y + w_ * .7, -l * .5), (y + w_, -.02)], .002, S("plastic", (.030, .017, .010), wear=0), e=0, back=False)
    with t.on((X0 - .052, 0, C), (0, -1, 0), (0, 0, 1)):
        t.decal("w_rum", (0, .345, 0), (1, 0, 0), (0, 1, 0), .92, lift=.002)
    for s in t.sides():
        t.decal("w_rum", (-1.53, .9, C + .17), (-1, 0, 0), (0, 0, 1), 1.46, bend=True, lift=.014)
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
        t.turn([(r + (.010 if i % 2 else 0), -w / 2 + .012 + (w - .024) * i / 12) for i in range(13)], STEEL, 13, axis="y", caps=False, smooth=70)
        t.rod((0, w / 2 + .05, 0), (0, w / 2 + .30, 0), r * .75, DARK, 14, e=.015)
        t.box(-.22, .22, -w / 2 - .08, w / 2 + .30, -r * 2.0 - .03, -r * 2.0, DARK, e=.005)


def steel_deck(t):
    """plate floor with lockers below its edges and folded supports"""
    deck(t, TREAD)
    for s in t.sides():
        locker(t, XR + .06, -2.60, Z, Z + .34, W - .02, .40, 1, lift=62 if s > 0 else 0)
        locker(t, -1.30, XF - .04, Z, Z + .34, W - .02, .40, 2, sign="b_werkstatt")
        t.box(-3.20, -3.02, .40, 1.13, .80, .96, CAMO, e=.012)        # support: arm, leg, foot
        with t.at(-3.49, 1.06, 0):
            t.box(-.085, .085, -.085, .085, .58, 1.12, CAMO, e=.012)
            t.rod((0, 0, .34), (0, 0, .60), .05, STEEL, 12)
            t.turn([(.16, .28), (.16, .30), (.07, .35)], DARK, 14)
            t.decal("stripes", (-.089, 0, .84), (0, -1, 0), (0, 0, 1), .15, .36)
    chain(t, [(-3.20, .95, Z + .12), (-3.20, 1.02, Z + .33), (-3.20, 1.205, Z + .37), (-3.19, 1.225, Z + .20), (-3.16, 1.24, 1.14)], 10)      # sling chains in and over the open chest
    for i in range(2):
        chain(t, [(-3.42 + .22 * i, .86 + .05 * i, Z + .15), (-3.30 + .22 * i, 1.00, Z + .24), (-3.15 + .18 * i, .92, Z + .17)], 5)
    for i, (y, z, l) in enumerate(((-1.06, 0, 1.06), (-.88, 0, .98), (-.97, .165, 1.02))):      # baulks to put under things, strapped
        with t.at(-1.95 + .02 * i, y, Z + z, yaw=1.5 * i - 1):
            t.box(-l / 2, l / 2, -.08, .08, 0, .16, WOOD, e=.012)
    for x in (-2.25, -1.65):
        t.tube([(x, -1.155, Z), (x, -1.155, Z + .15), (x, -1.06, Z + .335), (x, -.88, Z + .335), (x, -.785, Z + .15), (x, -.785, Z)], .012, WEB, 4)
    for x, y, yaw, k in ((-1.62, .98, 20, 1.3), (-1.84, .92, -70, 1.3), (-2.06, 1.02, 130, 1.0)):
        shackle(t, x, y, Z, yaw, k)
    t.solid([(x, y, z) for x in (-3.7, .45) for y in (-1.2, 1.2) for z in (.5, 1.55)])


def crane(t):
    """turntable with a telescopic jib over the tail"""
    steel_deck(t)
    px, pz = -.75, 2.52
    with t.at(-.95, 0, Z):
        t.turn([(.67, 0), (.67, .030), (.59, .036), (.56, .040), (.56, .115), (.61, .118), (.61, .175), (.59, .190), (0, .215)], DARK, 32, sts=[CAMO, CAMO] + [DARK] * 3 + [CAMO] * 3)
        t.bolts([(.63 * math.cos(a), .63 * math.sin(a)) for a in [math.pi / 6 * i for i in range(12)]], .024, h=.056)
        t.bolts([(.56 * math.cos(a), .56 * math.sin(a)) for a in [math.pi / 6 * i for i in range(12)]], .020, h=.212)
        for i in range(30 if t.lod == 0 else 0):                      # teeth of the slewing ring
            with t.at(yaw=12 * i):
                t.box(.555, .595, -.018, .018, .045, .112, STEEL.but(col=(.30, .29, .27)), e=0, skip="x-bt")
        t.box(-.77, .77, -.77, .77, .002, .024, CAMO, e=.006)         # base plate on the frame, with gussets at the corners
        for a in range(4):
            with t.at(yaw=45 + 90 * a):
                t.prism([(.60, .024), (1.00, .024), (1.00, .045), (.66, .17), (.60, .17)], -.016, .016, CAMO, e=.005)
        t.bolts([(a * .70, b) for a in (-1, 1) for b in (-.70, 0, .70)] + [(0, -.70), (0, .70)], .026, h=.050)
    for s in t.sides():                                               # cheeks of the crane post with folded edges, feet and ribs
        o = [(-1.42, 1.46), (-.42, 1.46), (-.50, 1.85), (-.55, 2.62), (-.72, 2.74), (-.92, 2.66), (-1.05, 2.05)]
        eye = rect(-1.00, -.76, 1.74, 1.96, .07)
        t.prism(soften(o, .05), .20, .25, CAMO, e=.008, holes=[eye])
        t.prism(inset(eye, -.030), .245, .266, CAMO, e=.005, holes=[eye])
        t.prism(soften([(-.90, 2.06), (-.62, 2.06), (-.64, 2.38), (-.72, 2.44), (-.84, 2.40)], .03), .245, .290, CAMO, e=.010)      # box welded on under the bearing
        for line in (o[1:4], [o[0], o[6], o[5]]):
            t.loft([[(x - .020, .17, z), (x + .020, .17, z), (x + .020, .345, z), (x - .020, .345, z)] for x, z in line], CAMO, smooth=20)
        t.box(-1.44, -.40, .20, .42, 1.462, 1.486, CAMO, e=.005)
        t.tube([(-1.40, .257, 1.490), (-.44, .257, 1.490)], .010, DARK, 5)      # weld
        for a, b in ((-.94, 2.16), (-.86, 2.24)):                     # hydraulic hoses from the post over the bearing to the jib
            t.tube(curve([(a + .05, .27, b - .55), (a, .36, b - .42), (a + .02, .38, b + .05), (a + .05, .38, 2.66), (a - .14, .34, 2.82), (a - .32, .225, 2.72)], 3), .017, BLACKP, 6)
            t.rod((a + .05, .25, b - .55), (a + .05, .29, b - .55), .026, BRASS, 7)
        for x in (-1.26, -.92, -.58):
            with t.on((x - .010, 0, 0), (0, 1, 0), (0, 0, 1)):
                t.plate([(.25, 1.48), (.41, 1.48), (.41, 1.52), (.27, 1.72), (.25, 1.72)], .020, CAMO, e=.004)
        with t.on((0, 0, 1.486), (1, 0, 0), (0, 1, 0)):
            t.bolts([(x, .375) for x in (-1.34, -1.17, -1.01, -.83, -.67, -.49)], .020)
        with t.on((px, .25, pz), (1, 0, 0), (0, 0, -1)):              # plate of the jib's bearing
            t.turn([(.13, 0), (.13, .020), (.095, .028), (.095, .045), (0, .050)], STEEL, 20, caps=False)
            t.bolts([(.112 * math.cos(a), .112 * math.sin(a)) for a in [math.pi / 3 * i for i in range(6)]], .012, h=.034)
    t.box(-.56, -.53, -.21, .21, 1.50, 2.50, CAMO, e=.005)
    with t.at(px, 0, pz):
        t.turn([(.085, -.30), (.085, .30)], STEEL, 14, axis="y")
    with t.at(px, 0, pz, yaw=180, pitch=-27):                         # jib, x along it
        def sec(x, w, z0, z1):
            c = .03
            return [(x, y, z) for y, z in ((-w + c, z0), (w - c, z0), (w, z0 + c), (w, z1 - c), (w - c, z1), (-w + c, z1), (-w, z1 - c), (-w, z0 + c))]
        t.loft([sec(-.35, .15, -.10, .12), sec(.1, .18, -.20, .17), sec(1.2, .18, -.21, .17), sec(2.45, .17, -.15, .16)], CAMO, smooth=20)
        t.loft([sec(2.40, .19, -.17, .18), sec(2.56, .19, -.17, .18)], CAMO, smooth=20)
        t.loft([sec(2.555, .1275, -.1125, .1225), sec(2.66, .1275, -.1125, .1225)], BLACKP.but(shade=.5), caps=(False, False), smooth=20)      # grease
        t.loft([sec(2.50, .125, -.11, .12), sec(3.70, .125, -.11, .12)], YELLOW, smooth=20)
        t.loft([sec(3.58, .145, -.13, .14), sec(3.70, .145, -.13, .14)], YELLOW, smooth=20)
        for s in t.sides():
            t.prism(soften([(3.62, -.12), (3.80, -.26), (4.00, -.22), (4.02, -.04), (3.80, .12), (3.62, .13)], .05), .085, .115, YELLOW, e=.006)
            with t.on((0, .178, 0), (-1, 0, 0), (0, 0, 1)):           # doubling plate at the root of the jib
                t.plate([(-.44, -.13), (.05, -.10), (.05, .10), (-.36, .13)], .014, CAMO, e=.005, z=.004, back=False)
                t.bolts([(-.36, -.08), (-.32, .08), (-.20, -.08), (-.20, .08)], .014, h=.030)
            t.decal("w_kran", (1.44, .185, 0), (-1, 0, 0), (0, 0, 1), 1.7, lift=.006)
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
    d = (Vector(mid) - Vector(foot)).normalized()
    for q, r in ((.06, .098), (.94, .098)):                           # collars, and two hoses from the post
        m = Vector(foot).lerp(Vector(mid), q)
        t.rod(m - d * .035, m + d * .035, r, DARK, 16, e=.006)
    for y, q in ((-.07, .12), (.07, .86)):
        m = Vector(foot).lerp(Vector(mid), q) + Vector((.09, 0, .06))
        t.rod(m + Vector((-.05, y * .5, -.04)), m + Vector((.02, y, .02)), .020, BRASS, 8)
        t.tube(curve([m + Vector((.01, y, .01)), m + Vector((.10, y, .07)), ((m.x - .62) / 2 + .02, y * 1.6, m.z - .10), (-.66, y * 1.8, 1.72), (-.56, y * 1.8, 1.72)], 3), .016, BLACKP, 6)
    for y in (-.022, .022):
        t.tube([(tip[0] - .02, y, tip[2]), (tip[0] - .02, y, tip[2] - 1.05)], .009, STEEL, 5)
    hook(t, tip[0] - .02, 0, tip[2] - .90, .95)
    # seat of the crane driver on the left of the post
    with t.at(-.72, .60, 1.47):
        t.box(-.52, .42, -.34, .18, -.03, 0, TREAD, e=.006)
        for x in (-.30, .20):
            t.box(x - .03, x + .03, -.34, .14, -.075, -.03, CAMO, e=.005)
        t.box(-.12, .22, -.24, .14, .24, .34, LEATHER, e=.04)
        t.rod((.05, -.04, 0), (.05, -.04, .26), .05, DARK, 10)
        t.box(.20, .29, -.23, .13, .36, .80, LEATHER, e=.04)
        t.prism([(-.52, 0), (-.34, 0), (-.34, .40), (-.30, .62), (-.44, .70), (-.52, .66)], -.28, .14, CAMO, e=.012)      # control stand
        with t.on((-.45, -.07, .688), (0, -1, 0), (.14, 0, -.08)):
            t.plate(rect(-.19, .19, -.145, -.012, .015), .006, BLACKP, e=.002)
            for i, c in enumerate((RED, YELLOW, RED, YELLOW)):        # levers in their slots
                x = -.135 + .09 * i
                t.rod((x, -.075, .0), (x + .0, -.075 + .05 * (-1) ** i, .17), .009, STEEL, 6)
                t.ball((x, -.075 + .052 * (-1) ** i, .185), .027, c, 7)
        with t.on((-.337, -.07, .22), (0, 1, 0), (0, 0, 1)):
            t.decal("gauges", (0, .08, .003), (1, 0, 0), (0, 1, 0), .34)
        t.decal("s_last", (-.43, .142, .36), (-1, 0, 0), (0, 0, 1), .15)
        t.tube([(.38, .16, 0), (.38, .16, .62), (-.25, .16, .62), (-.25, .16, 0)], .014, YELLOW, 6, bend=.08)
    with t.at(-.64, -.36, 2.72):                                      # work lamp
        t.rod((0, 0, -.22), (0, 0, .05), .012, DARK, 6)
        t.turn([(.03, .10), (.08, .05), (.095, -.04), (.085, -.05), (0, -.04)][::-1], YELLOW, 16, axis="x", caps=False, sts=[LAMP, STEEL, YELLOW, YELLOW])
    with t.at(-2.10, 0, Z):
        coil(t, .26, 3, .026, ROPE)
    bucket(t, -2.95, .30, Z, r=.14)
    towbar(t)
    t.solid([(x, y, z) for x in (-1.5, -.3) for y in (-.5, .5) for z in (1.5, 2.9)])


def towbar(t):
    """A-shaped tow bar lashed down on the deck"""
    with t.at(-2.55, -.28, Z + .05, yaw=4):
        for s in t.sides():
            t.rod((-.70, .03, .0), (.90, .26, .0), .035, YELLOW, 7)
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
    n = max(2, round((x1 - x0) / .045))
    t.grid(lambda u, v: (x1 - (x1 - x0) * u, y + .014 * math.cos(u * n * math.pi), z0 + (z1 - z0) * v), n if t.lod == 0 else 3, 1, st, smooth=70)


def window(t, w, h, r=.06, frame=CAMO):
    """fitted into a hole w x h of a wall in the xy plane: rubber, glass, rain strip"""
    o = rect(-w / 2, w / 2, -h / 2, h / 2, r)
    t.plate(o, .004, GLASS, e=0, z=-.012)
    t.plate(inset(o, -.018), .012, RUBBER, e=0, holes=[inset(o, .012)], back=False)
    t.box(-w / 2 - .05, w / 2 + .05, h / 2 + .03, h / 2 + .045, 0, .05, frame, e=.004)


def geranium(t, x, y, z, h, col):
    """plant with arched leaves and heads of small blossoms, h high"""
    rnd = t.rnd
    with t.at(x, y, z, yaw=rnd.uniform(0, 360)):
        for i in range(10 if t.lod == 0 else 5):
            a, q, k = 2.4 * i, h * rnd.uniform(.25, .75), rnd.uniform(.05, .085)
            c, s, o = math.cos(a), math.sin(a), .018 + .03 * (i % 3) / 2
            g = S("canvas", ((.045, .125, .022), (.07, .16, .03), (.035, .095, .025))[i % 3], wear=0)
            P = lambda u, v, w: (c * (o + u) - s * v, s * (o + u) + c * v, q + w)      # noqa: E731
            m = [P(0, 0, 0), P(k * .5, 0, .012), P(k, 0, -.012)]
            for e in (k * .48, -k * .48):
                f = [m[0], P(k * .35, e, .022), P(k * .85, e * .8, .002), m[2], m[1]]
                t.poly(f if e < 0 else f[::-1], g, smooth=80)
        for i in range(2):
            a, r, q = 2.6 * i + 1, .035 + .02 * i, h * (1.0 - .18 * i)
            p = (r * math.cos(a), r * math.sin(a), q)
            t.rod((0, 0, 0), p, .0035, S("canvas", (.06, .13, .03), wear=0), 4)
            for j in range(6 if t.lod == 0 else 1):                   # blossoms
                b = 1.05 * j
                e = (.0 if j == 0 else .022) * 1.0
                t.ball((p[0] + e * math.cos(b), p[1] + e * math.sin(b), p[2] + (.016 if j == 0 else .004)), .016 if t.lod == 0 else .035, col.but(col=tuple(v * (.8 + .1 * (j % 4)) for v in col.col)), 6, squash=(1, 1, .7))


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
                    z = .64 if x == 2.60 else .10                     # the lettering has a sheet of its own
                    t.box(x - .022, x + .022, z, H1 - H0, 0, .012, CAMO, e=0)
                    rivets(t, [(x, z + .06 + .19 * i) for i in range(5 if z > .5 else 8)], .009, CAMO, h=.018)
            rivets(t, [(.10 + .235 * i, y) for i in range(17) for y in (.05, 1.585)], .010, CAMO, h=.021)
            t.plate(rect(0, L, 1.57, 1.60), .010, CAMO, e=.004, back=False)
            with t.at(1.48, .30, 0):                                  # vent with slats
                t.plate(rect(-.15, .15, -.14, .14), .003, BLACKP.but(shade=.5), e=0, back=False)
                for i in range(6):
                    q = -.135 + .045 * i
                    t.grid(lambda u, v: (.15 - .30 * u, q + .043 * v, .004 + .024 * (1 - v)), 1, 1, CAMO, thick=.004)
                t.plate(rect(-.18, .18, -.17, .17, .02), .026, CAMO, e=.006, holes=[rect(-.15, .15, -.14, .14)], back=False)
            for x in (.35, 1.9, 3.4):                                 # rope rail for the camouflage net
                t.box(x - .012, x + .012, 1.64, 1.67, 0, .035, CAMO, e=0)
            t.tube([(.1, 1.655, .035), (L - .1, 1.655, .035)], .010, CAMO, 5)
            t.decal("w_werkstatt", (2.80, .31, .002), (1, 0, 0), (0, 1, 0), 2.16)
            mud(t, lambda u, v: (.03 + u, .102 + v, .0005), L - .06, .26, 18, 5 + s, .035)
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
            t.box(-.34, .34, -.07, .07, .055, .075, S("earth", wear=0), e=0)
            for i in range(7):
                geranium(t, -.29 + .097 * i, .025 * (-1) ** i, .07, .17 + .05 * (i * 5 % 3) / 2, S("plastic", ((.62, .03, .03), (.70, .16, .22), (.66, .62, .55))[i % 3], wear=0))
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
        t.grid(lambda u, v: (x - .022 + .044 * u, *arch(v, .012)), 1, 12, CAMO, smooth=50, thick=.012 if t.lod == 0 else 0)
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
    if not opened:                                                    # spare wheel and awning are in use when the workshop is at work
        with t.at(-.45, -.25, top + .02):                                 # spare wheel lying flat
            t.turn([(.30, .0), (.50, .0), (.55, .05), (.56, .12), (.55, .25), (.50, .31), (.34, .30), (.32, .24)], RUBBER, 26, caps=False)
            t.turn([(.32, .05), (.32, .20), (.24, .12), (.08, .12), (.08, .17), (0, .17)], RIM, 20, caps=False)
        t.tube([(-2.9 + .012 * math.sin(i * 2), -.60 + .1 * i, top + .13) for i in range(13)], [.07] + [.115 + .01 * math.sin(i * 2.6) for i in range(11)] + [.07], CANVAS, 11)
        for y in (-.35, .30):
            t.tube([(-2.9 + .128 * math.cos(a), y, top + .13 + .128 * math.sin(a)) for a in [math.radians(-30 + 30 * i) for i in range(9)]], .010, LEATHER, 4)
        jerrycan(t, -1.15, -.55, top + .02, 90)
        jerrycan(t, -1.33, -.55, top + .02, 90, RED)
    for x, y in ((-1.55, .35), (-2.2, -.35)):                         # mushroom vents
        with t.at(x, y, top):
            t.turn([(.10, -.03), (.10, .08), (.19, .07), (.19, .09), (.13, .15), (0, .17)], CAMO, 13, caps=False)
    t.rod((.0, .55, top), (.0, .55, top + .42), .045, HOOP, 12)        # stove pipe of the crew
    with t.at(.0, .55, top + .42):
        t.turn([(.10, .0), (0, .09)], HOOP, 14, caps=True)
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
    lit, cream = S("paint", (.80, .76, .64), wear=0, shade=2.4), S("paint", (.74, .70, .58), wear=.1, shade=2.4)      # lighter than the shade would leave them: the work lamps are on
    t.box(x0 - .05, x1 + .05, B - .39, B - .36, z0 - .05, z1 + .10, lit, e=0)
    for x in (x0 - .05, x1 + .03):
        t.box(x, x + .02, B - .37, B - .04, z0 - .05, z1 + .10, cream, e=0)
    t.box(x0 - .05, x1 + .05, B - .37, B - .04, z1 + .06, z1 + .08, cream, e=0)
    t.box(x0 - .05, x1 + .05, B - .37, B - .04, z0 - .05, z0 - .02, WOOD.but(shade=1.6), e=.005)
    for x in (x0 + .55, x1 - .62):                                    # lamps that hang in the opening
        with t.at(x, B - .10, z1 - .15):
            t.rod((0, 0, .08), (0, 0, .22), .005, BLACKP, 4)
            t.turn([(.10, -.02), (.085, .02), (.035, .065), (.022, .10), (0, .10)], RED, 14, caps=False)
            t.turn([(.088, -.005), (.035, .055), (0, .055)][::-1], WHITE.but(shade=3), 14, caps=False)
            t.ball((0, 0, .0), .040, LAMP, 8)
    bright = STEEL.but(shade=2.2)
    with t.on((x1 - .84, B - .06, z1 + .05), (-1, 0, 0), (0, 0, 1)):      # the big ones hang in front: pipe wrench, hand saw, fork spanner
        t.rod((-.1, 0, 0), (1.0, 0, 0), .010, STEEL, 6)
        with t.at(.02, 0, 0):
            t.plate([(-.024, -.46), (.024, -.46), (.028, -.13), (-.028, -.13)], .024, RED.but(shade=2), e=.006, z=-.012)
            t.plate([(-.028, -.15), (.028, -.15), (.035, -.03), (.085, .0), (.085, .035), (-.03, .03)], .036, bright, e=.006, z=-.018)
            t.plate([(-.05, -.16), (-.032, -.16), (-.032, -.085), (.085, -.060), (.085, -.030), (-.05, -.060)], .030, bright, e=.005, z=-.015)
        with t.at(.38, -.02, 0):
            t.plate([(-.07, -.50), (.0, -.50), (.07, -.10), (-.07, -.10)], .004, bright, e=0)
            t.plate(soften([(-.075, -.13), (.085, -.13), (.085, .02), (-.075, .02)], .03), .030, OAK.but(shade=1.8), e=.008, z=-.013, holes=[rect(-.04, .05, -.09, -.02, .02)])
        with t.at(.78, 0, 0):
            t.plate([(-.022, -.50), (.022, -.50), (.022, -.06), (.07, .0), (.065, .055), (.03, .055), (.03, .01), (-.03, .01), (-.03, .055), (-.065, .055), (-.07, .0), (-.022, -.06)], .016, bright, e=.004, z=-.008)
    with t.on((x1, B - .36, z0), (-1, 0, 0), (0, 0, 1)):
        for i in range(8):                                            # spanners by size, one is missing as always
            if i != 5:
                x, h = .16 + .095 * i, .16 + .028 * i
                t.box(x - .010, x + .010, .62 - h, .62, .0, .010, STEEL, e=0)
                for y, s in ((.62 - h, .020), (.62, .026)):
                    with t.at(x, y, 0):
                        t.turn([(s, 0), (s, .012), (s * .5, .012)], STEEL, 6, caps=False)
        for i, c in enumerate((RED, YELLOW, BLACKP, RED)):            # screwdrivers
            t.rod((1.05 + .07 * i, .60, .03), (1.05 + .07 * i, .48, .03), .016, c, 7)
            t.rod((1.05 + .07 * i, .48, .03), (1.05 + .07 * i, .36, .03), .006, STEEL, 5)
        for x, a in ((1.50, 0), (1.72, 8)):                           # hammers
            with t.at(x, .36, .03, yaw=a):
                t.box(-.013, .013, 0, .27, -.012, .012, WOOD, e=.004)
                t.box(-.065, .065, .25, .30, -.02, .02, DARK, e=.006)
        t.tube([(1.95 + .11 * math.cos(a), .48 + .11 * math.sin(a), .03) for a in [math.pi / 5 * i for i in range(10)]], .020, BLACKP, 6, closed=True)
        t.tube([(1.95 + .10 * math.cos(a), .47 + .12 * math.sin(a), .065) for a in [math.pi / 5 * i for i in range(10)]], .012, YELLOW, 5, closed=True)
        t.decal("b_ruhe", (2.27, .60, .001), (1, 0, 0), (0, 1, 0), .44)
    for i, c in enumerate((RED, OLIVE, YELLOW, BLACKP, OLIVE)):       # tins
        with t.at(x0 + .15 + .15 * i, B - .17, z0 - .02):
            t.turn([(.055, 0), (.055, .14), (0, .14)], c, 10, caps=False)
    # flap, hinged at its upper edge, held by two gas struts
    a = math.radians(-3)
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
    # awning on two poles with guys: lengths of cloth sewn together, sagging between the poles
    X0, X1, yo, zo = x0 - .15, x1 + .20, B + 2.55, 2.48
    W1, n, rust = X1 - X0, 9, S("canvas", (.50, .24, .05), wear=0)

    def sail(u, v, out=0.0):
        m = math.sin(math.pi * u)
        k = min(u, 1 - u)
        fold = .030 * math.sin(math.pi * (7 * u + 1.6 * v)) * v * (1 - v) * 2
        a = math.atan2(1 - v, k * 1.1 + 1e-6)                                                         # creases that spread from the heads of the poles
        fold += .050 * (abs(math.sin(5 * a)) ** 1.5 - .5) * math.exp(-math.hypot(k * 1.1, 1 - v) / .30) * min(1, 8 * math.hypot(k, 1 - v)) * (k > 0)
        belly = .21 * math.sin(math.pi * v) ** .9 * (.45 + .55 * m) - .016 * abs(math.sin(math.pi * n * u)) * min(1, 6 * (1 - v) + .4)
        return (X1 - W1 * u, ax + (yo - .20 * m ** .8 - ax) * v, az - .03 + (zo - az + .03) * v - belly - .17 * m ** .9 * v * v + fold + out)
    for i in range(n):
        c = (CANVAS, rust)[i % 2]
        t.grid(lambda u, v: sail((i + u) / n, v), 3, 8, c.dark((1, .84, 1.1, .92)[i * 5 % 4]), smooth=75, thick=.005, back=c.dark(.6))
        if i and t.lod == 0:                                          # seam
            t.grid(lambda u, v: sail(i / n + (u - .5) * .012, v, .006), 1, 9, CANVAS.dark(.7), smooth=75)

        def flounce(u, v):                                            # scalloped valance, hanging in folds
            x, y, z = sail((i + u) / n, 1)
            return (x, y + .004 + .05 * v * math.sin(2 * math.pi * u + i) * .5, z - v * (.13 + .09 * math.sin(math.pi * u)))
        t.grid(flounce, 6, 2, (rust, CANVAS)[i % 2], smooth=75)
    for u in (0, 1):
        t.tube([sail(u, i / 9) for i in range(10)], .013, CANVAS.dark(.8), 5)
    for x, q in ((X0 + .03, -1), (X1 - .03, 1)):
        t.tube([(x + .10 * q, yo + .06, 0), (x + .065 * q, yo + .055, zo * .35), (x + .015 * q, yo + .035, zo * .7), (x, yo, zo), (x - .01 * q, yo - .012, zo + .10)], [.027, .026, .023, .020, .016], STICK, 8)      # cut in the wood, none is straight
        t.tube([(x, yo, zo + .05), (x + .55 * q, yo + .85, .03)], .007, ROPE, 4)
        t.rod((x + .55 * q, yo + .85, .10), (x + .51 * q, yo + .79, -.05), .014, STEEL, 5)
    # stool, oil drip, a wheel under repair
    with t.at(x0 + .8, B + 1.15, 0):
        t.turn([(.17, .44), (.17, .47), (.15, .48), (0, .48)], LEATHER, 14, caps=True)
        for i in range(3):
            b = 2.1 * i + .4
            t.rod((.19 * math.cos(b), .19 * math.sin(b), 0), (.10 * math.cos(b), .10 * math.sin(b), .45), .013, STEEL, 6)
    with t.at(x1 - 1.05, B + 1.35, 0, yaw=25):                         # wheel under repair, lying on two blocks, tyre lever in its bead
        for x in (-.24, .24):
            t.box(x - .07, x + .07, -.42, .42, 0, .10, WOOD, e=.010)
        with t.at(0, 0, .27, roll=90):
            tyre(t, 0, 0, z=0)
        t.tube([(.28, .10, .43), (.36, .13, .47), (.66, .24, .60)], .013, STEEL, 7)
    t.solid([(x1 - 1.05 + .55 * math.cos(a), B + 1.35 + .55 * math.sin(a), z) for a in [math.pi / 4 * i for i in range(8)] for z in (0, .44)])
    with t.at(x1 - .02, B + 1.55, 0, yaw=130):                        # trolley jack
        for s in t.sides():
            t.prism([(-.34, .05), (.28, .04), (.34, .09), (.30, .15), (-.20, .20), (-.34, .17)], .10, .118, RED, e=.005)
        t.box(-.30, .0, -.10, .10, .06, .17, DARK, e=.02)
        t.prism([(-.10, .12), (-.06, .08), (.30, .25), (.27, .31)], -.055, .055, RED, e=.008)
        with t.at(.28, 0, .30):
            t.turn([(.035, -.05), (.035, .0), (.075, .008), (.075, .030), (.055, .020), (0, .018)], STEEL, 14)
        for x, r in ((.27, .055), (-.28, .045)):
            t.rod((x, -.145, r), (x, .145, r), r, DARK, 12)
        t.tube([(-.28, 0, .15), (-.40, 0, .32), (-.88, 0, .92)], .014, STEEL, 7)
        t.rod((-.78, 0, .795), (-.89, 0, .933), .020, BLACKP, 8)
    bucket(t, x0 + .42, B + .85, 0, full=S("plastic", (.01, .01, .009), wear=0))
    # steps
    with t.at(-3.72, -.36, 0):
        for i in range(4):
            t.box(-.14 - .22 * i, .09 - .22 * i, -.32, .32, .86 - .22 * i, .89 - .22 * i, TREAD, e=.004)
        for q in (-1, 1):
            t.prism([(.05, .98), (-.93, 0), (-.84, 0), (.09, .90)], q * .34 - .012, q * .34 + .012, CAMO, e=.004)
        t.tube([(-.80, .37, .05), (-.80, .37, .86), (.13, .37, 1.80), (.19, .37, 1.80)], .016, CAMO, 7, bend=.07)      # handrail on one side, clear of the sign
        t.rod((-.36, .37, .50), (-.36, .37, 1.30), .012, CAMO, 6)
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
