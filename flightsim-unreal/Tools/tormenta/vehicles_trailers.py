"""Trailers of the camp: field kitchen, drinking water, searchlight, boats. Origin on the ground under the axle; towing eye in front at 0.90 m."""
import math

import bpy

from kit import (BLACKP, CAMO, CANVAS, DARK, GLASS, LAMP, LAMPO, LAMPR, OLIVE, RED, RUBBER, S, STEEL, TREAD, WHITE, WOOD, YELLOW, inset, model, rect,
                 soften)
from vehicles_landing import WEB, inflatable, lash, webbing
from vehicles_lorry import BRASS, HOOP, MAHOGANY, OAK, ROPE, STICK, _sq, bucket, coil, duck, jerrycan, ladder, manhole, oval, tank, tyre

IRON = S("steel", (.20, .195, .185), wear=0)
TIN = S("steel", (.62, .61, .58), wear=0)
BRONZE = S("steel", (.30, .195, .085), wear=0)
ENAMEL = S("plastic", (.60, .62, .60), wear=0)
GOULASH = S("plastic", (.20, .045, .012), wear=0)


def guard(t, x, z, r, y0, y1, a0=0, a1=180, st=CAMO):
    """mudguard: rolled sheet with a turned edge"""
    def skin(u, v, k=0.0):
        a = math.radians(a0 + (a1 - a0) * u)
        q = r - k - .05 * max(0, (v - .7) / .3) ** 2
        return (x + q * math.cos(a), y0 + (y1 - y0) * v, z + q * math.sin(a))
    n = max(6, round((a1 - a0) / 14))
    t.grid(lambda u, v: skin(1 - u, v), n, 5, st, smooth=60)
    t.grid(lambda u, v: skin(u, v, .008), n, 3, DARK, smooth=60)
    t.tube([skin(i / n, 1, .004) for i in range(n + 1)], .010, st, 5)


def chassis(t, x0, x1, b, z, axles=(0,), r=.42, y=.86, w=.24, eye=2.5, guards=True, legs=True):
    """frame with axle, springs, wheels, V-shaped drawbar to the eye, support wheel, tail lamps"""
    for s in t.sides():
        t.prism([(x0, z - .10), (x1, z - .10), (x1, z), (x0, z)], b - .05, b, CAMO, e=.008)
        t.tube([(x1 - .10, b - .03, z - .05), (eye - .30, .06, .90 if z > .8 else .88), (eye - .14, .03, .90)], .042, CAMO, 8, bend=.10)
        for x in axles:
            t.rod((x, 0, r), (x, y - .05, r), .042, DARK, 9)
            for i in range(3):
                L = .46 - .11 * i
                t.tube([(x + L * q, b - .025, r + .07 - .022 * i + (.10 - .01 * i) * q * q) for q in (-1, -.5, 0, .5, 1)], .014, DARK, 4)
            for d in (-.44, .44):
                t.box(x + d - .03, x + d + .03, b - .05, b, r + .13, z - .08, DARK, e=.005)
            if guards:
                guard(t, x, r, r + .09, y - w / 2 - .05, y + w / 2 + .04, 12 if x == axles[0] else 30, 168 if x == axles[-1] else 150)
                for d in (-.3, .3):
                    t.rod((x + d, b - .02, z - .04), (x + d, y - .02, r + ((r + .09) ** 2 - d * d) ** .5 - .018), .012, DARK, 5)
        with t.at(x0 - .015, b - .06, z - .05):
            t.box(-.02, .03, -.16, .14, -.06, .06, DARK, e=.008)
            for q, l in ((-.08, LAMPR), (.06, LAMPO)):
                t.ball((-.022, q, 0), .036, l, 9, squash=(.45, 1, 1))
        if legs:                                                      # corner supports, wound down
            t.rod((x0 + .12, b - .09, .03), (x0 + .12, b - .09, z - .02), .026, STEEL, 9)
            t.rod((x0 + .12, b - .09, z - .34), (x0 + .12, b - .09, z + .01), .036, CAMO, 10)
            with t.at(x0 + .12, b - .09, 0):
                t.turn([(.09, 0), (.09, .014), (.03, .045)], DARK, 12)
    for x in [x0 + .03, *[a + d for a in axles for d in (-.5, .5)], x1 - .05]:
        t.box(x - .03, x + .03, -b + .05, b - .05, z - .09, z - .02, CAMO, e=0)
    for x in axles:
        for s in (1, -1):
            tyre(t, x, s * y, side=s, r=r, w=w, lugs=15)
    with t.at(eye, 0, .90):                                           # eye, its shank, break-away chain
        t.tube([(.075 * math.cos(a), .075 * math.sin(a), 0) for a in [math.pi / 6 * i for i in range(12)]], .024, DARK, 7, closed=True)
        t.rod((-.36, 0, 0), (-.07, 0, 0), .040, DARK, 10)
        t.tube([(-.22, .05, -.02), (-.16, .10, -.14), (-.05, .09, -.20), (.02, .05, -.15)], .009, STEEL, 5)
    with t.at(eye - .52, .0, 0):                                      # support wheel with crank
        t.rod((0, 0, .24), (0, 0, 1.10), .030, STEEL, 9)
        t.rod((0, 0, .62), (0, 0, 1.02), .040, CAMO, 10)
        t.rod((0, 0, 1.08), (0, 0, 1.15), .020, DARK, 8)               # crank
        t.box(-.02, .13, -.016, .016, 1.125, 1.145, STEEL, e=.003)
        t.rod((.115, 0, 1.14), (.115, 0, 1.24), .016, BLACKP, 8)
        q = (eye - .52 - x1 + .10) / (eye - .20 - x1)                   # clamp between the arms of the drawbar
        t.box(-.06, .06, *(s * (b - .03 + (.09 - b) * q) for s in (-1, 1)), z - .08 + (.96 - z) * q, z - .02 + (.96 - z) * q, DARK, e=.006)
        for q in (-1, 1):
            t.box(-.02, .02, q * .05 - .006, q * .05 + .006, .09, .30, DARK, e=0)
        with t.at(0, 0, .13):
            t.turn([(.05, -.04), (.11, -.04), (.13, -.02), (.13, .02), (.11, .04), (.05, .04)], RUBBER, 16, axis="y")
    t.solid([(x, y_, z_) for x in (x0, x1) for y_ in (-y - w / 2, y + w / 2) for z_ in (.3, z)])
    t.solid([(eye, 0, .85), (eye, 0, .95), (x1, -b, z), (x1, b, z), (x1, -b, z - .1), (x1, b, z - .1)])


# ------------------------------------------------------------------ field kitchens
def ladle(t, L=.5, r=.055, fork=False):
    """hanging by its hook at the origin, bowl below"""
    t.tube([(.0, .012, -.02), (0, -.012, .0), (0, .0, -.03), (0, 0, -L)], .007, TIN, 5)
    if fork:
        for y in (-.025, 0, .025):
            t.rod((0, y, -L - .12), (0, y, -L), .005, TIN, 4)
        t.rod((0, -.025, -L), (0, .025, -L), .006, TIN, 4)
    else:
        with t.at(.0, r * .9, -L):
            t.turn([(0, -r), (r * .7, -r * .75), (r, 0), (r * .92, 0), (r * .62, -r * .62), (0, -r * .85)][:3] + [(r * .9, .002), (0, -r * .5 + .06)], TIN, 12, caps=False)


def kettle(t, x, y, z, r=.38, opened=0, hinge=90):
    """cauldron sunk into the stove with a domed lid, hinged at one side; opened in degrees"""
    with t.at(x, y, z, yaw=hinge):                                    # the hinge is at +x now
        t.turn([(r + .07, 0), (r + .07, .03), (r + .02, .05), (r + .02, .13), (r - .01, .135), (r - .03, .12), (r - .03, .005)], IRON, 26, caps=False, sts=[IRON, IRON, TIN, TIN, TIN, TIN])
        t.turn([(r - .02, .03), (0, .04)], GOULASH, 22, caps=False)
        if opened:
            for i in range(11):                                       # meat, potato, something
                a, q = i * 2.4, r * .8 * ((i + .5) / 11) ** .5
                t.ball((q * math.cos(a), q * math.sin(a), .035), .030 + .012 * (i % 3), S("plastic", ((.10, .03, .012), (.55, .36, .10), (.38, .05, .02))[i % 3], wear=0), 7, squash=(1, .8, .55))
        for q in (-.08, .08):
            t.box(r + .00, r + .09, q - .012, q + .012, .02, .19, IRON, e=.004)
        with t.at(r + .05, 0, .16, pitch=opened):
            with t.at(-r - .05, 0, 0):
                P = [(r + .025, -.015), (r + .03, .012), (r * .93, .05), (r * .70, .115), (r * .35, .15), (0, .16)]
                t.turn(P, TIN, 26, caps=False)
                n = t.seg(26)
                t.loft([[(q * math.cos(2 * math.pi * i / n), q * math.sin(2 * math.pi * i / n), z_) for i in range(n)] for q, z_ in ((.02, .145), (r * .69, .10), (r * .92, .038), (r + .027, -.015))], TIN, caps=(True, False))
                t.tube([(-.07, 0, .155), (-.07, 0, .205), (.07, 0, .205), (.07, 0, .155)], .012, STICK, 7, bend=.03)
                if not opened:
                    for a in (110, 180, 250):
                        b = math.radians(a)
                        with t.at((r + .03) * math.cos(b), (r + .03) * math.sin(b), 0, yaw=a):
                            t.box(-.02, .03, -.015, .015, -.05, .035, BRASS, e=.004)
                            t.rod((.02, -.045, .03), (.02, .045, .03), .009, BRASS, 6)
            t.rod((.0, 0, 0), (.16, 0, .05), .012, IRON, 6)           # counterweight
            t.ball((.19, 0, .06), .045, IRON, 10)
            t.rod((0, -.11, 0), (0, .11, 0), .014, IRON, 7)


def stove_door(t, w=.36, h=.26, glow=True):
    """cast door in the xy plane, origin in its middle"""
    t.plate(rect(-w / 2 - .03, w / 2 + .03, -h / 2 - .03, h / 2 + .03, .04), .014, IRON, e=.005, back=False)
    t.plate(rect(-w / 2, w / 2, -h / 2, h / 2, .03), .026, IRON.dark(.7), e=.007, z=.012, back=False)
    slots = [rect(x - .014, x + .014, -h * .36, h * .02, .012, 2) for x in [-w * .30 + w * .20 * i for i in range(4)]]
    t.plate(rect(-w / 2 + .03, w / 2 - .05, -h * .42, h * .08, .02), .012, IRON, e=.003, z=.038, holes=slots, back=False, inner=BLACKP)
    t.box(-w * .36, w * .36, -h * .37, h * .03, .037, .0385, S("rust", (.05, .012, .004), shade=.5), e=0)
    for i in range(9 if glow and t.lod == 0 else 0):                  # embers behind the grate: uneven, brightest below
        q = (i * .618) % 1
        t.ball((-w * .30 + w * .20 * (i % 4), -h * .32 + h * .22 * (i // 4) * q, .039), .012 + .006 * q, LAMPO if i % 3 else LAMPR, 6, squash=(1, 1.3, .35))
    t.decal("grime", (-w * .05, h * .24, .0385), (1, 0, 0), (0, 1, 0), w * .8, h * .5)
    for y in (-h * .3, h * .3):
        t.rod((-w / 2 - .01, y - .03, .03), (-w / 2 - .01, y + .03, .03), .012, IRON, 7)
    t.tube([(w * .36, .0, .038), (w * .36, 0, .075), (w * .36 + .09, .03, .075)], .008, IRON, 5)
    t.ball((w * .36 + .10, .03, .075), .018, STICK, 7)


def stovepipe(t, pts, r=.085):
    """pipe of sheet metal: sleeves, collar, rain cap"""
    t.tube(pts, r, IRON, 16, bend=.16)
    a, b = pts[-2], pts[-1]
    n = max(1, int((b[2] - a[2]) / .55))
    for i in range(n):
        with t.at(b[0], b[1], a[2] + (b[2] - a[2]) * (i + .5) / n):
            t.turn([(r, -.03), (r + .012, -.025), (r + .012, .025), (r, .03)], HOOP, 16, caps=False)
    with t.at(*b):
        for i in range(3):
            c = 2.1 * i
            t.rod((r * .95 * math.cos(c), r * .95 * math.sin(c), -.03), (r * .95 * math.cos(c), r * .95 * math.sin(c), .10), .006, IRON, 4)
        t.turn([(r * 1.9, .085), (r * 1.95, .095), (r * .5, .19), (0, .20)], HOOP, 16, caps=False)
        t.turn([(r * 1.9, .084), (r * 1.9, .085)], HOOP, 16)


def logs(t, n, L=.42, r=.055, w=.5):
    """split firewood, stacked; origin in the middle of its foot, logs along x"""
    k = max(1, int(w / (2 * r)))
    for i in range(n):
        row, q = divmod(i, k)
        y = (q - (k - 1) / 2) * 2 * r + (r if row % 2 else 0) * .6
        a = t.rnd.uniform(0, 3)
        e = t.rnd.uniform(-.03, .03)
        ring = [(r * .96 * math.cos(a + b), r * .96 * math.sin(a + b)) for b in (0, .8, 1.6, 2.4, 3.3, 5.0)]
        A, B = ([(x + e, y + p[0], r + row * r * 1.75 + p[1]) for p in ring] for x in (-L / 2, L / 2))
        t.begin()
        for j in range(6):
            t.poly([A[j], A[(j + 1) % 6], B[(j + 1) % 6], B[j]], OAK, grain=(1, 0, 0), seed=i * .37)
        t.poly(A[::-1], STICK.dark(1.5)), t.poly(B, STICK.dark(1.5))
        t.end()


def dishes(t, z):
    """enamel plates, mugs, bread and knife on a shelf; x along it"""
    with t.at(-.55, 0, z):
        for i in range(7):
            t.turn([(.06, .0 + .012 * i), (.115, .022 + .012 * i), (.118, .026 + .012 * i), (.06, .010 + .012 * i), (0, .010 + .012 * i)], ENAMEL, 16, caps=False)
    for i, (x, y) in enumerate(((-.28, .05), (-.18, -.04), (-.16, .08))):
        with t.at(x, y, z, yaw=70 * i):
            t.turn([(0, 0), (.036, 0), (.040, .085), (.036, .085), (.033, .01), (0, .012)], (RED, ENAMEL, OLIVE)[i], 11, caps=False)
            t.tube([(.038, 0, .07), (.065, 0, .065), (.062, 0, .03), (.037, 0, .02)], .005, ENAMEL, 4)
    with t.at(.18, 0, z, yaw=8):
        t.box(-.20, .20, -.12, .12, 0, .022, WOOD, e=.005)
        t.loft([[(x, w * math.cos(a), .022 + h + h * math.sin(a)) for a in [math.pi / 5 * i for i in range(10)]] for x, w, h in ((-.15, .02, .012), (-.13, .05, .035), (.0, .062, .045), (.10, .055, .04))], S("burlap", (.42, .20, .07), wear=0), smooth=60)
        t.box(.12, .135, -.05, .05, .022, .10, S("burlap", (.66, .52, .33), wear=0), e=.004)
        t.box(-.12, .06, -.105, -.08, .022, .026, TIN, e=0)
        t.box(.06, .15, -.105, -.082, .022, .040, MAHOGANY, e=.004)


@model(4.0)
def field_kitchen(t):
    """field kitchen: stove with two kettles on one axle, shelf, canvas roof with the stovepipe through it, 3 m high; between mess and tents"""
    Z = .64
    chassis(t, -1.45, 1.25, .56, Z, r=.42, y=.90, eye=2.45)
    body = rect(-1.05, 1.0, -.56, .56, .10)
    with t.at(0, 0, Z):
        t.plate(rect(-1.45, 1.25, -.56, .56, .02), .02, TREAD, e=.004)
        for x in (-.95, .9):
            for y in (-.42, .42):
                t.box(x - .05, x + .05, y - .05, y + .05, .02, .08, IRON, e=.004)
        t.plate(body, .50, IRON, e=.012, z=.08)
        t.plate(rect(-1.11, 1.06, -.62, .62, .12), .035, TIN, e=.010, z=.58)
        for s in t.sides():                                           # seams with rivets, two fire doors, ash doors
            with t.on((0, .56, .33), (-1, 0, 0), (0, 0, 1)):
                for x in (-.58, .30):
                    with t.at(-x - .14, .06, 0):
                        stove_door(t)
                    with t.at(-x - .14, -.17, 0):
                        t.plate(rect(-.15, .15, -.035, .035, .01), .016, IRON.dark(.8), e=.004, back=False)
                        t.ball((0, 0, .028), .016, BRASS, 7)
                t.box(-.008, .008, -.25, .25, 0, .010, IRON, e=0)
                t.bolts([(.03, -.2 + .1 * i) for i in range(5)] + [(-.03, -.2 + .1 * i) for i in range(5)], .009, IRON)
                t.decal("grime", (.0, .16, .004), (1, 0, 0), (0, 1, 0), .8, .35)
    top = Z + .615
    kettle(t, -.56, -.02, top, .37, 0, -90)
    kettle(t, .28, -.02, top, .37, 72, -90)
    with t.at(.14, .10, top + .05, yaw=40, pitch=-62):                # the ladle stands by itself
        t.rod((-.12, 0, 0), (.62, 0, 0), .011, STICK, 6)
    stovepipe(t, [(.83, .0, top - .02), (.83, 0, 3.05)])
    with t.at(.83, 0, top):
        t.turn([(.15, 0), (.13, .03), (.095, .05)], IRON, 16, caps=False)
    for q in (-1, 1):                                                 # rail around the top: ladles hang from it
        t.tube([(-1.08, q * .66, top + .05), (.66, q * .66, top + .05)], .011, BRASS, 6)
        for x in (-1.05, -.2, .62):
            t.tube([(x, q * .61, top - .02), (x, q * .66, top + .0), (x, q * .66, top + .05)], .009, BRASS, 5)
    for i, x in enumerate((-.95, -.80, -.66, -.50, -.36, .0, .14, .30)):
        with t.at(x, -.675, top + .045, yaw=180):
            ladle(t, (.46, .40, .52, .36, .48, .44, .40, .50)[i], (.055, .045, .06, .035, .05, .05, .045, .055)[i], fork=i in (3, 6))
    # shelf on the left side over the wheel, folded down on two brackets
    with t.at(-.10, .87, 0):
        t.box(-.95, .75, -.20, .20, top - .05, top - .02, WOOD, e=.006)
        for x in (-.75, .55):
            t.tube([(x, -.28, Z + .10), (x, .12, top - .05)], .012, IRON, 5)
        dishes(t, top - .02)
    # firewood behind, water in front
    with t.at(-1.26, 0, Z + .02, yaw=90):
        t.box(-.50, .50, -.16, .16, .0, .03, WOOD, e=.004)
        for x in (-.48, .48):
            t.tube([(x, -.15, .0), (x, -.15, .42), (x, .15, .42), (x, .15, .0)], .012, IRON, 5)
        with t.at(0, 0, .03):
            logs(t, 13, .90, .05, .30)
    jerrycan(t, 1.14, -.33, Z + .02, 90, WHITE)
    with t.at(1.12, .30, Z + .02):                                    # sack of potatoes, open
        t.bag(0, 0, 0, 80, .44, .30, .26)
        for i in range(5):
            t.ball((-.06 + .05 * (i % 3), -.05 + .09 * (i // 3), .28 + .015 * (i % 2)), .036, S("plastic", (.36, .24, .11), wear=0), 7, squash=(1.2, .9, .8))
    # roof of canvas on four poles
    X0, X1, Y, H, E = -1.42, 1.22, 1.12, 2.62, 2.18
    BAR = STEEL.but(col=(.32, .31, .28))
    for s in t.sides():
        for x in (X0, X1):
            t.rod((x, .58, Z - .03), (x, .58, Z + .25), .026, CAMO, 8)
            t.tube([(x, .58, Z + .1), (x, .58, 1.55), (x, Y, E)], .018, STEEL.but(col=(.32, .31, .28)), 7, bend=.20)
        t.tube([(X0, Y, E - .01), (X1, Y, E - .01)], .016, BAR, 7)
        n = 7
        for i in range(n):                                            # valance: each flap hangs a little differently
            w, q = (X1 - X0) / n, t.rnd.uniform(-.02, .06)
            t.grid(lambda u, v: (X0 + w * (i + u), Y + .016 + (q + .025 * math.sin(6 * u + i)) * v * v, E + .005 - v * (.085 + .075 * math.sin(math.pi * u) ** .8)), 8, 4,
                   (CANVAS, S("canvas", (.48, .22, .05), wear=0))[i % 2], smooth=70, thick=.005)

    def roof(u, v, k=0.0):                                            # sags between its three hoops, folds run from the ridge to the eaves
        y = 2 * v - 1
        x = X0 + (X1 - X0) * u
        free = abs(math.sin(2 * math.pi * u)) * (1 - abs(y) ** 8)
        sag = free * (.055 + .030 * math.sin(math.pi * abs(y))) + .012 * free * math.sin(31 * u + 3 * y * abs(y)) + .05 * math.sin(math.pi * abs(y)) * (.6 + .4 * math.cos(4 * math.pi * u))
        return (x, Y * y, E + (H - E) * (1 - abs(y) ** 1.25) - sag - k)
    t.grid(roof, 28, 20, CANVAS, smooth=70)
    t.grid(lambda u, v: roof(u, 1 - v, (.012, .03, .09)[t.lod]), 16, 12, CANVAS.dark(.6), smooth=70)
    for x in (X0, (X0 + X1) / 2, X1):
        t.tube([(x, Y * (i / 8 - 1), roof(0, i / 16)[2] - .02) for i in range(17)], .016, BAR, 6)
    for u in (.245, .495, .745):                                      # seams of the lengths of cloth
        t.grid(lambda a, b: tuple(p + q for p, q in zip(roof(u + .010 * a, b), (0, 0, .004))), 1, 20, CANVAS.dark(.75), smooth=70)
    for s in t.sides():                                               # lashed to the front and back hoops
        for x in (X0 - .004, X1 + .004):
            for i in range(0 if t.lod else 5):
                z_ = roof(0, .56 + .09 * i)[2]
                t.tube([(x + .02 * math.cos(a) * (1 if x > 0 else -1), Y * (.12 + .18 * i), z_ - .012 + .030 * math.sin(a)) for a in [math.pi / 4 * j for j in range(8)]], .005, ROPE, 4, closed=True)
    t.tube([(X0, 0, H - .03), (X1, 0, H - .03)], .016, BAR, 6)
    with t.at(.83, 0, H - .04):                                       # sheet where the hot pipe goes through
        t.turn([(.27, -.03), (.27, .02), (.10, .09)], HOOP, 16, caps=False)
    with t.at(X1 + .035, .50, 1.42):                                  # menu, clamped to the front of the pole
        with t.on((.0, .0, 0), (.10, 1, 0), (0, 0, 1)):
            t.plate(rect(-.04, .76, -.21, .21, .015), .020, WOOD, e=.005)
            t.decal("w_menu", (.36, 0, .021), (1, 0, 0), (0, 1, 0), .72, .36)
            for y in (-.10, .10):
                t.box(.05, .13, y - .012, y + .012, -.06, .002, DARK, e=.003)
    with t.on((X0 - .006, 0, E - .02), (0, -1, 0), (0, 0, 1)):        # name board at the back
        t.plate(rect(-.80, .80, -.10, .10, .02), .02, CAMO, e=.005)
        t.decal("w_gulasch", (0, 0, .021), (1, 0, 0), (0, 1, 0), 1.45)
    bucket(t, -1.05, 1.32, 0, full=S("plastic", (.36, .24, .11), wear=0))
    for x in (X0, X1):
        for y in (-Y, Y):
            t.solid([(x + a, y * .55 + b, z) for a in (-.04, .04) for b in (-.04, .04) for z in (Z, 1.9)])
    t.solid([(x, y, z) for x in (-1.45, 1.2) for y in (-.68, 1.08) for z in (Z, top + .1)])


def spoked(t, x, y, r, side):
    """wooden wheel with an iron tyre"""
    with t.at(x, y, r, flip=side < 0):
        t.turn([(r - .09, -.045), (r - .012, -.045), (r - .012, .045), (r - .09, .045), (r - .095, 0), (r - .09, -.045)][:4], STICK, 32, axis="y", caps=False)
        t.turn([(r - .014, -.05), (r, -.045), (r, .045), (r - .014, .05)], IRON, 32, axis="y", caps=False)
        n = 32 if t.lod == 0 else 16
        for i in range(n):
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            k = r - .09
            t.poly([(k * math.sin(a), .045, k * math.cos(a)), (k * math.sin(b), .045, k * math.cos(b)), (k * math.sin(b), -.045, k * math.cos(b)), (k * math.sin(a), -.045, k * math.cos(a))], WOOD, smooth=40)
        for i in range(12):
            a = math.pi / 6 * i
            c, d = math.sin(a), math.cos(a)
            t.tube([(.07 * c, .03, .07 * d), (r * .5 * c, .015, r * .5 * d), ((r - .08) * c, .0, (r - .08) * d)], [.032, .024, .026], STICK, 6)
        t.turn([(.05, -.16), (.075, -.10), (.10, -.06), (.10, .06), (.075, .10), (.06, .17), (.05, .18), (0, .18)], STICK, 14, axis="y", sts=[IRON, STICK, STICK, STICK, STICK, IRON, IRON])
        for q in (-.06, .06):
            t.turn([(.10, q - .014), (.106, q - .012), (.106, q + .012), (.10, q + .014)], IRON, 14, axis="y", caps=False)


def lettering(t, text, x0, side, radius, w, h):
    """raised letters round a barrel along x: middle at x0, on the side +y or -y, w long and h high"""
    cu = bpy.data.curves.new("letters", "FONT")
    cu.body, cu.align_x, cu.align_y, cu.extrude, cu.resolution_u = text, "CENTER", "CENTER", .05, 2
    ob = bpy.data.objects.new("letters", cu)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.update()
    kx, ky = w / ob.dimensions.x, h / ob.dimensions.y

    def lay(p):
        x = x0 - side * p.x * kx
        r, a = radius(x) + p.z * .14, p.y * ky / radius(x)
        return (x, side * r * math.cos(a), r * math.sin(a))
    with t.warp(lay):
        t.take(ob, S("paint", (.74, .56, .22), wear=.2), smooth=30)


@model(4.6)
def field_kitchen_b(t):
    """the real goulash cannon: an old gun carriage with a stove for a breech and the barrel for a chimney; 2.9 m high"""
    r = .66
    for s in t.sides():
        spoked(t, 0, .80, r, 1)
        t.rod((0, 0, r), (0, .70, r), .045, IRON, 10)
        # cheeks of the carriage run forward and meet at the eye
        t.prism(soften([(-.42, .56), (-.20, 1.22), (.12, 1.22), (.34, .92), (1.45, .78), (1.45, .60), (.20, .50), (-.25, .46)], .07), .44, .50, CAMO, e=.014, holes=[[(.34 + .05 * math.cos(a), .68 + .05 * math.sin(a)) for a in [math.pi / 4 * i for i in range(8)]]])
        t.tube([(1.40, .47, .70), (2.30, .07, .88), (2.50, .03, .90)], .045, CAMO, 8, bend=.1)
        with t.at(-.04, .505, 1.14):                                  # trunnion cap
            t.turn([(.11, 0), (.11, .02), (.07, .03), (.07, .06), (0, .07)], BRASS, 14, axis="y", caps=False)
        t.tube([(-.30, .505, .60), (.30, .505, .56), (1.40, .505, .68)], .012, IRON, 5)
        t.decal("emblem", (1.02, .503, .72), (-1, 0, 0), (0, 0, 1), .22)
    with t.at(2.57, 0, .90):
        t.tube([(.075 * math.cos(a), .075 * math.sin(a), 0) for a in [math.pi / 6 * i for i in range(12)]], .024, DARK, 7, closed=True)
        t.rod((-.40, 0, 0), (-.07, 0, 0), .040, DARK, 10)
    for x, y, z_ in ((1.62, .36, .73), (2.05, .19, .82)):              # cross members of the drawbar
        t.rod((x, -y, z_), (x, y, z_), .026, CAMO, 8)
    t.rod((2.05, 0, .03), (2.05, 0, .84), .028, STEEL, 9)             # leg under the drawbar
    with t.at(2.05, 0, 0):
        t.turn([(.10, 0), (.10, .014), (.03, .045)], DARK, 12)
    t.box(.10, 1.50, -.44, .44, .56, .60, TREAD, e=.006)
    # stove: lying drum with a flat top, fire door in front
    with t.at(.72, 0, .98):
        o = [(.52 * _sq(math.cos(a), .62), .42 * _sq(math.sin(a), .62)) for a in [2 * math.pi * (i + .5) / 24 for i in range(24)]]
        with t.on((0, .42, 0), (1, 0, 0), (0, 0, 1)):
            t.plate(o, .84, IRON, e=.03)
        for y in (-.30, .30):
            with t.on((0, y + .02, 0), (1, 0, 0), (0, 0, 1)):
                t.plate([(p[0] * 1.02, p[1] * 1.02) for p in o], .04, BRASS, e=.006)
        for s in t.sides():                                           # boiler plate on each side: rivets, weld, maker's plate, drain cock, soot
            with t.on((0, .42, 0), (-1, 0, 0), (0, 0, 1)):
                t.plate(rect(-.40, .40, -.28, .28, .07), .012, IRON.dark(1.35), e=.004, back=False)
                t.bolts([(x, y) for x in [-.36 + .09 * i for i in range(9)] for y in (-.25, .25)] + [(x, y) for x in (-.37, .37) for y in (-.16, -.08, 0, .08, .16)], .011, IRON, h=.018)
                t.box(-.007, .007, -.24, .24, .010, .017, TIN.dark(.6), e=0)
                t.plate(rect(-.30, -.10, .05, .17, .012), .018, BRASS, e=.003, back=False)
                t.decal("s_serial", (-.20, .11, .019), (1, 0, 0), (0, 1, 0), .17)
                with t.at(.20, .10, .012):
                    t.turn([(.072, 0), (.072, .022), (.062, .026), (.0, .026)], BRASS, 18, caps=False)
                    t.decal("dial", (0, 0, .027), (1, 0, 0), (0, 1, 0), .118)
                t.rod((.20, -.20, .0), (.20, -.20, .09), .016, BRASS, 8)
                t.tube([(.20, -.20, .07), (.20, -.20, .11), (.20, -.28, .11)], .013, BRASS, 7, bend=.02)
                t.box(.165, .235, -.165, -.150, .06, .075, BRASS, e=.003)
                t.decal("grime", (.02, .16, .013), (1, 0, 0), (0, 1, 0), .75, .30)
        for a in range(2, 22):                                        # rivets along the two hoops
            p = o[a]
            if t.lod == 0 and p[1] > -.30:
                for y in (-.32, .28):
                    t.ball((p[0] * 1.02, y, p[1] * 1.02), .012, BRASS, 6)
    with t.on((1.245, 0, .96), (0, 1, 0), (0, 0, 1)):
        stove_door(t, .44, .34)
        t.decal("grime", (0, .26, .002), (1, 0, 0), (0, 1, 0), .62, .26)
    with t.at(.72, 0, 1.385):
        t.plate(rect(-.50, .50, -.42, .42, .10), .03, TIN, e=.008)
    kettle(t, .74, 0, 1.41, .35, 68, 0)
    # barrel: cascabel in the stove, rings, muzzle swell; lid ajar
    e = 48
    with t.at(.10, 0, 1.06, yaw=180, pitch=-e):
        t.turn([(.10, -.16), (.235, -.10), (.245, .0), (.235, .10), (.262, .12), (.262, .18), (.225, .20), (.205, .75), (.228, .77), (.228, .84), (.198, .86), (.170, 1.62), (.190, 1.64), (.190, 1.69), (.172, 1.71), (.185, 1.84), (.222, 1.93), (.222, 1.98),
                (.155, 2.0)], BRONZE, 26, axis="x", caps=False)
        t.turn([(.158, 1.985), (.0, 1.986)], BLACKP.but(shade=.3), 20, axis="x", caps=False)
        for q in (1, -1):                                             # cast letters, polished by many hands
            lettering(t, "GULASCHKANONE", 1.24, q, lambda x: .205 - .035 * (x - .75) / .87, .74, .150)
        for y in (-.05, .05):                                         # rain lid on a hinge with two lugs and a strap across
            t.prism([(1.95, .19), (2.05, .19), (2.05, .262), (1.99, .262)], y - .010, y + .010, BRASS, e=.003)
        t.rod((2.025, -.085, .240), (2.025, .085, .240), .014, STEEL, 8)
        with t.at(2.025, 0, .24, pitch=-34):
            with t.at(.008, 0, -.24):
                t.turn([(0, 0), (.225, 0), (.225, .02), (.15, .035), (0, .045)], HOOP, 24, axis="x", caps=False)
                t.prism([(.022, .245), (.040, .245), (.055, .0), (.030, -.20), (.018, -.20), (.040, .0)], -.022, .022, BRASS, e=.003)
                t.tube([(.045, -.05, -.10), (.09, -.05, -.10), (.09, .05, -.10), (.045, .05, -.10)], .009, BRASS, 6, bend=.02)
            t.rod((0, -.034, 0), (0, .034, 0), .020, BRASS, 8)
        for x in (.5,):                                               # handles, like dolphins
            for y in (-.07, .07):
                t.tube([(x - .14, y, .20), (x - .08, y, .28), (x + .08, y, .28), (x + .14, y, .20)], .016, BRASS, 6, bend=.04)
    # elevating wheel, ladles, rammer that is a wooden spoon
    with t.at(.42, .56, 1.02):
        t.tube([(.13 * math.cos(a), 0, .13 * math.sin(a)) for a in [math.pi / 7 * i for i in range(14)]], .012, BRASS, 6, closed=True)
        for a in (0, 2.1, 4.2):
            t.rod((0, 0, 0), (.13 * math.cos(a), 0, .13 * math.sin(a)), .008, BRASS, 5)
        t.rod((0, -.14, 0), (0, .02, 0), .018, IRON, 8)
    with t.at(.55, -.545, 1.02, pitch=-4):
        for x in (-.55, .45):
            t.tube([(x, .05, 0), (x, -.02, -.02), (x, -.03, .03)], .008, IRON, 5)
        t.rod((-.75, 0, 0), (.70, 0, 0), .017, STICK, 7)
        t.ball((-.86, 0, 0), .10, STICK, 12, squash=(1.35, .28, 1))
    # dumplings, stacked like cannonballs
    with t.at(1.34, 0, .60):
        dough = S("plastic", (.70, .55, .29), wear=0)
        t.box(-.14, .17, -.37, .37, 0, .03, WOOD, e=.005)
        t.box(.15, .172, -.37, .37, .03, .085, WOOD, e=.004)
        for y in (-1, 1):
            t.box(-.14, .15, *sorted((y * .35, y * .37)), .03, .085, WOOD, e=.004)
        for lay, (nx, ny) in enumerate(((2, 5), (1, 4))):
            for i in range(nx):
                for j in range(ny):
                    k = t.rnd.uniform(.90, 1.06)
                    with t.at((i - (nx - 1) / 2) * .125, (j - (ny - 1) / 2) * .130, .090 + .088 * lay, yaw=t.rnd.uniform(0, 90), roll=t.rnd.uniform(-25, 25)):
                        t.ball((0, 0, 0), .065 * k, dough, 10, squash=(1.06, .97, .88))
    for i, y in enumerate((-.30, -.15, .0, .15, .30)):
        with t.at(-.335 + .0, y, .93, yaw=180 if i % 2 else 160):
            ladle(t, .30 + .05 * (i % 3), .045, fork=i == 2)
    t.tube([(-.33, -.44, .935), (-.33, .44, .935)], .012, BRASS, 6)
    bucket(t, -.62, .42, 0, full=S("plastic", (.10, .14, .16), 3, wear=0))
    t.solid([(x, y, z) for x in (-.6, .6) for y in (-.95, .95) for z in (0, 1.3)])
    t.solid([(x, y, z) for x in (.2, 1.5) for y in (-.5, .5) for z in (.5, 1.5)])
    t.solid([(.1 - 1.5 * a, y, 1.0 + 1.6 * a) for a in (0, 1) for y in (-.25, .25)] + [(-.2 - 1.2 * a, y, .9 + 1.5 * a) for a in (0, 1) for y in (-.25, .25)])


# ------------------------------------------------------------------ drinking water
def tap(t):
    """brass tap at the origin, spout towards -x"""
    t.rod((.04, 0, 0), (-.09, 0, 0), .017, BRASS, 8)
    t.tube([(-.07, 0, 0), (-.12, 0, 0), (-.12, 0, -.07)], .014, BRASS, 7, bend=.03)
    t.rod((-.06, 0, 0), (-.06, 0, .05), .010, BRASS, 6)
    t.box(-.072, -.048, -.045, .045, .048, .060, RED, e=.004)


def mug(t, x, y, z, st):
    with t.at(x, y, z):
        t.tube([(0, 0, .16), (.01, .01, .12), (0, .04, .07)], .003, STEEL, 3)
        t.turn([(0, 0), (.034, 0), (.039, .08), (.035, .08), (.031, .01), (0, .012)], st, 10, caps=False)


def tap_rail(t, x, y, z, n, w):
    """pipe across the back with n taps, gutter, mugs on chains"""
    t.tube([(x + .16, 0, z + .10), (x, 0, z + .10), (x, 0, z)], .030, STEEL, 8, bend=.05)
    t.rod((x, -w, z), (x, w, z), .026, STEEL, 10)
    for i in range(n):
        q = -w + .08 + (2 * w - .16) * i / (n - 1)
        with t.at(x, q, z):
            tap(t)
        if i % 2 and i < n - 1:
            mug(t, x - .03, q + .11, z - .17, (RED, ENAMEL, OLIVE)[i // 2 % 3])
    prof = [(-.24, -.24), (-.20, -.30), (-.04, -.30), (.0, -.24)]
    t.loft([[(x + a, q * w, z + b) for a, b in prof + [(a * .96 - .004, b + .014) for a, b in reversed(prof)]] for q in (1.05, -1.05)], TIN, smooth=30)
    for q in (-.9, .9):
        t.tube([(x + .16, q * w * .8, z - .40), (x + .12, q * w * .8, z), (x, q * w * .8, z)], .014, STEEL, 5)
        t.tube([(x + .02, q * w, z), (x + .02, q * w, z - .32), (x - .22, q * w, z - .315)], .010, STEEL, 5)


@model(4.0)
def water_trailer_b(t):
    """drinking water trailer: oval tank for 1500 litres, five taps and mugs at the back; beside the tents or the mess"""
    Z = .68
    chassis(t, -1.40, 1.20, .52, Z, r=.42, y=.88, eye=2.45)
    C, A, B = Z + .66, .80, .56
    tank(t, -1.22, 1.05, A, B, C, CAMO, (-1.02, .86), n=40)
    for x in (-1.22, -.40, .30, 1.05):                                # welds, rows of rivets beside the two in the middle
        t.loft([oval(x + d, A + h, B + h, C, t.seg(40)) for d, h in ((-.010, -.002), (-.005, .006), (.005, .006), (.010, -.002))], CAMO.dark(.85), caps=(False, False), smooth=60)
    for x in (-.34, .36) if t.lod == 0 else ():
        for p in oval(x, A, B, C, 44):
            if p[2] > C - .42:
                t.ball(p, .009, CAMO, 5)
    for x in (-.85, .68):
        q = [(y, C + .01 - B * max(0, 1 - (abs(y) / A) ** 2.5) ** .4) for y in [-.60 + 1.2 * i / 10 for i in range(11)]]
        with t.on((x + .05, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate([(-.52, Z), (.52, Z), *q[::-1]], .10, CAMO, e=.006, z=-.10)
    wh = S("paint", (.16, .30, .40))
    for s in t.sides():
        t.decal("wasser", (-.28, A, C + .06), (-1, 0, 0), (0, 0, 1), 1.15, bend=True)
        t.decal("w_durst", (-.28, A, C - .20), (-1, 0, 0), (0, 0, 1), 1.22, bend=True)
        t.decal("emblem", (.58, A, C + .05), (-1, 0, 0), (0, 0, 1), .34, bend=True)
        t.tube([(-.95, .60, C + B - .10), (-.95, .72, C + B + .02), (.78, .72, C + B + .02), (.78, .60, C + B - .10)], .013, wh, 6, bend=.06)      # rail
        t.decal("m_nass", (-.12, A * .93, C + .33), (-1, 0, 0), (0, -.35, 1), .62, .30, bend=True)
    manhole(t, -.12, 0, C + B + .01, .24, wh)
    t.tube([(.55, 0, C + B - .02), (.55, 0, C + B + .16), (.55, .12, C + B + .16), (.55, .12, C + B + .08)], .020, STEEL, 7, bend=.04)
    tap_rail(t, -1.50, 0, .98, 5, .58)
    ladder(t, (1.24, -.30, Z), (1.14, -.30, C + B - .10), .30, 4, wh, .014)
    # hand pump on the frame in front, hose, filter drum
    t.box(1.16, 1.48, .12, .44, Z + .0, Z + .035, TREAD, e=.005)
    with t.at(1.33, .29, Z + .035):
        t.turn([(.10, 0), (.10, .02), (.06, .04), (.06, .34), (.075, .35), (.075, .39), (.03, .42), (.03, .46), (.014, .46)], RED, 16)
        t.rod((0, 0, .42), (0, 0, .60), .011, STEEL, 7)
        for y in (-.022, .022):                                       # fork and long lever
            t.prism([(-.10, .36), (-.06, .36), (-.045, .62), (-.085, .62)], y - .005, y + .005, RED, e=.002)
        t.tube([(-.065, 0, .59), (.0, 0, .595), (.20, 0, .55), (.44, 0, .40)], .013, DARK, 7, bend=.08)
        t.rod((.44, 0, .40), (.53, 0, .345), .020, MAHOGANY, 8)
        t.rod((-.065, -.03, .59), (-.065, .03, .59), .010, STEEL, 6)
        t.tube([(0, -.05, .24), (0, -.17, .24), (-.03, -.25, .20), (-.16, -.26, .14)], .022, RUBBER, 8, bend=.05)
    with t.at(1.62, 0, .86):
        coil(t, .17, 3, .020, RUBBER)
    t.box(1.36, 1.88, -.17, .17, .80, .855, WOOD, e=.006)
    bucket(t, -1.66, .30, 0, full=S("plastic", (.10, .14, .16), 3, wear=0))
    with t.at(1.155, .36, C + .02):                                   # gauge glass between two cocks
        for z_ in (-.26, .26):
            t.rod((-.06, 0, z_), (.045, 0, z_), .016, BRASS, 8)
            t.rod((.03, 0, z_ - .03), (.03, 0, z_ + .03), .018, BRASS, 8)
        t.rod((.03, 0, -.24), (.03, 0, .08), .011, S("plastic", (.10, .25, .32), wear=0), 8)
        t.rod((.03, 0, .08), (.03, 0, .24), .011, S("plastic", (.45, .50, .50), wear=0), 8)
    t.decal("m_nass", (1.17, .0, C - .05), (0, 1, 0), (0, 0, 1), .5, .6, bend=True)


@model(4.2)
def water_trailer(t):
    """drinking water in the largest can on the island: 2.1 m long, on one axle"""
    Z = .68
    chassis(t, -1.35, 1.25, .46, Z, r=.42, y=.82, eye=2.45)
    st = S("paint", (.075, .175, .265))
    H, L, w = 1.55, 1.10, .46
    o = soften([(-L, 0), (L, 0), (L, H - .30), (L - .55, H), (-L, H)], [.14, .14, .16, .20, .16], 4)
    with t.at(-.02, 0, Z + .03):
        t.prism(o, -w, w, st, e=.05)
        for s in t.sides():
            t.prism([(a * 1.006, b * 1.004) for a, b in o], .0, .025, st, e=.008)      # weld around the middle
            with t.on((0, w, 0), (-1, 0, 0), (0, 0, 1)):
                fr = soften([(-.80, .20), (.80, .20), (.80, 1.16), (-.80, 1.16)], .10)
                t.plate(fr, .030, st, e=.012, back=False, holes=[inset(fr, .09)])
                for a, b in (((-.68, .32), (.68, 1.04)), ((-.68, 1.04), (.68, .32))):
                    with t.at(*a, 0, yaw=math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))):
                        t.plate(rect(0, math.dist(a, b), -.05, .05, .05), .032 if a[1] < .5 else .029, st, e=.012, back=False)
                t.decal("wasser", (.02, 1.27, .002), (1, 0, 0), (0, 1, 0), 1.24, .20)
                t.decal("emblem", (0, .68, .034), (1, 0, 0), (0, 1, 0), .44)
                t.decal("w_durst", (.14, H - .115, .002), (1, 0, 0), (0, 1, 0), 1.06, .115)
                t.decal("m_dreck", (0, .17, .002), (1, 0, 0), (0, 1, 0), 2.0, .28)
                t.decal("m_nass", (-.45, .80, .002), (1, 0, 0), (0, 1, 0), .42, .5)
        for y in (-.27, 0, .27):                                      # its three handles
            t.tube([(-.80, y, H - .03), (-.74, y, H + .20), (.10, y, H + .20), (.16, y, H - .03)], .038, st, 9, bend=.09)
        with t.at(.86, 0, H - .13, pitch=29):                         # cap with lever
            t.turn([(.17, -.04), (.17, .05), (.21, .06), (.21, .13), (.17, .15), (0, .16)], BRASS, 20, caps=False)
            t.tube([(-.21, -.08, .10), (-.30, -.08, .14), (-.30, .08, .14), (-.21, .08, .10)], .016, STEEL, 6, bend=.04)
        for x0, a in ((L, 1), (-L, -1)):                              # both ends: pressed fields, plate, streaks
            with t.on((x0, 0, 0), (0, a, 0), (0, 0, 1)):
                for q in (-1, 1):
                    f = rect(*sorted((q * .07, q * .36)), .46 if a < 0 else .18, 1.10, .07)
                    t.plate(f, .020, st, e=.008, back=False, holes=[inset(f, .045)])
                t.decal("m_nass", (-.20, .95, .003), (1, 0, 0), (0, 1, 0), .30, .6)
                t.decal("m_dreck", (.0, .20, .003), (1, 0, 0), (0, 1, 0), .8, .24)
        with t.at(L, .215, 0):                                        # gauge glass
            for z_ in (.32, .96):
                t.rod((-.01, 0, z_), (.065, 0, z_), .018, BRASS, 8)
                t.rod((.05, 0, z_ - .035), (.05, 0, z_ + .035), .020, BRASS, 8)
            t.rod((.05, 0, .35), (.05, 0, .76), .013, S("plastic", (.16, .42, .52), wear=0), 8)
            t.rod((.05, 0, .76), (.05, 0, .93), .013, S("plastic", (.50, .55, .55), wear=0), 8)
            t.decal("w_draught", (.003, .075, .62), (0, 1, 0), (0, 0, 1), .11, .46)
    for x, top in ((-.97, H), (.93, H - .30 * .40)):                  # straps that hold it down
        P = [(y * (w + .008 - .05 * k), Z + .03 + top + .010 - .05 * (1 - k)) for y in (-1, 1) for k in (0, 1)]
        t.box(x - .04, x + .04, -w - .07, w + .07, Z - .03, Z + .03, DARK, e=.004)
        lash(t, x, P, (w + .045, Z + .03), (-w - .045, Z + .03), .06)
    tap_rail(t, -1.34, 0, .98, 3, .34)
    bucket(t, -1.50, .25, 0)
    with t.at(1.62, 0, .86):
        coil(t, .17, 3, .020, RUBBER)
    t.box(1.36, 1.88, -.17, .17, .80, .855, WOOD, e=.006)
    duck(t, -1.52, -.26, .0, .26, 150, n=.6)
    t.solid([(a, y, b + Z) for a, b in ((-L, 0), (L, 0), (L, H - .3), (L - .55, H), (-L, H)) for y in (-w, w)])


# ------------------------------------------------------------------ searchlights
def genset(t, L, B, H, st=CAMO):
    """motor and generator under a hood: louvres, panel, exhaust; origin on the floor in the middle"""
    t.box(-L / 2, L / 2, -B / 2, B / 2, 0, .06, DARK, e=.008)
    o = [(-B / 2, .06), (B / 2, .06), (B / 2, H - .10), (B / 2 - .10, H), (-B / 2 + .10, H), (-B / 2, H - .10)]
    t.loft([[(x, y, z) for y, z in o] for x in (-L / 2 + .02, L / 2 - .02)], st, smooth=30)
    with t.on((L / 2 - .02, 0, .06), (0, 1, 0), (0, 0, 1)):           # front: radiator behind slats, door with hinges, lamp, warning
        a, b, top = -B / 2 + .05, B / 2 - .05, H - .20
        t.box(a, a + B * .42, .06, top, 0, .003, BLACKP.but(shade=.4), e=0)
        f = rect(a - .015, a + B * .42 + .015, .045, top + .015, .02)
        t.plate(f, .022, st, e=.005, back=False, holes=[inset(f, .03)])
        for i in range(0 if t.lod else int((top - .10) / .045)):
            t.box(a + .012, a + B * .42 - .012, .085 + .045 * i, .093 + .045 * i, .002, .022, STEEL, e=.002)
        c = a + B * .42 + .05
        t.plate(rect(c, b, .045, top + .015, .03), .018, st, e=.006, back=False)
        for y in (.12, top - .06):
            t.rod((b + .008, y - .035, .014), (b + .008, y + .035, .014), .011, STEEL, 7)
            t.box(b - .07, b, y - .018, y + .018, .018, .024, STEEL, e=.002)
        t.box(c + .025, c + .055, top * .48, top * .48 + .09, .018, .040, STEEL, e=.005)
        t.decal("warn_tri", ((c + b) / 2 + .015, top * .62, .019), (1, 0, 0), (0, 1, 0), min(.17, top * .36))
        t.decal("s_24v", ((c + b) / 2 + .01, top * .26, .019), (1, 0, 0), (0, 1, 0), (b - c) * .62)
        t.decal("m_dreck", (0, .09, .003), (1, 0, 0), (0, 1, 0), B * .9, .12)
        t.rod((0, top + .045, .0), (0, top + .045, .03), .045, BLACKP, 14), t.ball((0, top + .045, .028), .036, LAMP, 12, squash=(1, 1, .4))
    for s in t.sides():
        with t.on((0, B / 2 - .05, H - .05), (-1, 0, 0), (0, -1, 1)):  # catches of the hood on its bevel
            for x in (-L * .3, L * .3):
                t.box(x - .02, x + .02, -.05, .05, .0, .018, STEEL, e=.004)
    for s in t.sides():
        with t.on((0, B / 2, .06), (-1, 0, 0), (0, 0, 1)):
            for i in range(7 if t.lod == 0 else 0):
                y = .10 + .055 * i
                t.box(-L * .36, L * .05, y, y + .012, 0, .018, st, e=.004)
                t.box(-L * .35, L * .04, y - .018, y, 0, .002, BLACKP.but(shade=.4), e=0)
            t.plate(rect(L * .10, L * .40, .08, H - .24, .03), .010, st, e=.005, back=False)
            t.box(L * .34, L * .38, .22, .30, .010, .028, STEEL, e=.004)
    with t.on((-L / 2 + .02, 0, .06), (0, -1, 0), (0, 0, 1)):
        t.decal("panel", (0, H * .55, .002), (1, 0, 0), (0, 1, 0), B * .66)
    t.tube([(L * .25, -B * .22, H - .02), (L * .25, -B * .22, H + .22), (L * .36, -B * .22, H + .30)], .030, HOOP, 9, bend=.06)
    with t.at(-L * .2, B * .1, H):
        t.turn([(.05, -.01), (.05, .03), (0, .04)], BRASS, 12, caps=False)
    t.tube([(-L * .3, 0, H - .02), (-L * .3, 0, H + .06), (L * .1, 0, H + .06), (L * .1, 0, H - .02)], .012, STEEL, 6, bend=.03)


@model(4.6)
def searchlight_trailer(t):
    """searchlight of 1.5 m in a fork on a turntable, with its own generator; on the hill, at the harbour"""
    Z = .74
    chassis(t, -1.50, 1.55, .56, Z, r=.44, y=.92, eye=2.75)
    t.box(-1.50, 1.55, -.56, .56, Z, Z + .03, TREAD, e=.005)
    for s in t.sides():                                               # supports swung out
        for x in (-1.32, .95):
            d = -.25 if x < 0 else .2
            t.tube([(x, .50, Z - .05), (x + d, 1.34, Z - .07)], .045, CAMO, 8)
            t.rod((x + d, 1.34, .04), (x + d, 1.34, Z + .10), .028, STEEL, 9)
            t.box(x + d - .05, x + d + .05, 1.28, 1.40, Z - .16, Z + .0, CAMO, e=.01)
            with t.at(x + d, 1.34, 0):
                t.turn([(.14, 0), (.14, .015), (.04, .05)], DARK, 14)
                t.tube([(0, 0, Z + .10), (0, .0, Z + .14), (.10, 0, Z + .14)], .009, STEEL, 5)
    with t.at(1.08, 0, Z + .03):
        genset(t, .80, .80, .62)
    px = -.48
    with t.at(px, 0, Z + .03):
        t.turn([(.52, 0), (.52, .05), (.46, .07), (.46, .11), (.50, .12), (.50, .17), (0, .18)], DARK, 26, caps=False)
    with t.at(px, 0, Z + .20, yaw=132):                               # turned to the left and back
        hz = 1.14
        t.box(-.20, .20, -.92, .92, .0, .09, CAMO, e=.015)
        for s in t.sides():
            t.prism(soften([(-.20, .06), (.20, .06), (.13, hz - .15), (.13, hz + .06), (0, hz + .15), (-.13, hz + .06), (-.13, hz - .15)], .05), .86, .92, CAMO, e=.010, holes=[rect(-.07, .07, .30, .78, .05)])
            with t.at(0, .92, hz):
                t.turn([(.12, 0), (.12, .03), (.07, .05), (.07, .09), (0, .10)], BRASS, 16, axis="y", caps=False)
        with t.at(0, .99, hz):                                        # hand wheel for the height
            t.turn([(.035, -.08), (.035, .04), (0, .05)], YELLOW, 9, axis="y", caps=False)
            t.tube([(.20 * math.cos(a), .03, .20 * math.sin(a)) for a in [math.pi / 8 * i for i in range(16)]], .013, YELLOW, 6, closed=True)
            for a in (0, 2.1, 4.2):
                t.rod((0, .02, 0), (.20 * math.cos(a), .03, .20 * math.sin(a)), .009, YELLOW, 5)
        with t.at(0, 0, hz, pitch=-34):
            R = .76
            P = [(0, -.62), (.16, -.60), (.18, -.50), (.44, -.44), (.68, -.24), (R, -.02), (R, .36), (R + .035, .37), (R + .035, .43), (R - .01, .44), (R - .01, .385), (R - .04, .38)]
            t.turn(P, CAMO, 36, axis="x", caps=False, sts=[CAMO] * 6 + [BRASS] * 5)
            n = t.seg(36)                                             # hollow mirror and the inside of the rim
            t.loft([[(x, q * math.cos(2 * math.pi * i / n), q * math.sin(2 * math.pi * i / n)) for i in range(n)] for q, x in ((R - .035, .40), (R - .035, .20), (.58, .02), (.32, -.10), (.04, -.14))], MIRROR, caps=(False, False), smooth=70)
            for i in range(12):                                       # ribs over the back of the shell
                a = 2 * math.pi * (i + .5) / 12
                t.tube([(x, q * math.cos(a), q * math.sin(a)) for x, q in ((-.505, .20), (-.452, .44), (-.25, .685), (-.02, .765), (.335, .765))], .014, CAMO, 6)
            for x, q in ((-.452, .435), (-.02, .762)):
                t.tube([(x, q * math.cos(a), q * math.sin(a)) for a in [math.pi / 18 * i for i in range(36)]], .013, CAMO, 6, closed=True)
            with t.on((-.62, 0, 0), (0, -1, 0), (0, 0, 1)):           # lid to the arc lamp: bolts, bar, maker's plate
                t.turn([(.235, -.12), (.235, -.06), (.215, -.05), (.16, .0), (.15, .022), (0, .030)], CAMO, 24, caps=False)
                t.bolts([(.20 * math.cos(a), .20 * math.sin(a)) for a in [math.pi / 5 * i for i in range(10)]], .016, h=.012)
                t.tube([(-.09, .05, .02), (-.09, .05, .07), (.09, .05, .07), (.09, .05, .02)], .012, STEEL, 7, bend=.02)
                t.box(-.075, .075, -.085, -.015, .020, .032, BRASS, e=.003)
                t.decal("s_serial", (0, -.05, .033), (1, 0, 0), (0, 1, 0), .13)
            with t.on((-.66, 0, -.40), (0, -1, 0), (-.25, 0, 1)):      # the warning, large, on brackets
                t.plate(rect(-.66, .66, -.13, .13, .03), .014, YELLOW, e=.004)
                t.decal("w_licht", (0, 0, .0145), (1, 0, 0), (0, 1, 0), 1.28, .235)
                for x in (-.36, .36):
                    t.box(x - .02, x + .02, -.03, .03, -.24, .0, STEEL, e=.004)
                t.bolts([(x, y) for x in (-.62, .62) for y in (-.10, .10)], .012, h=.024)
            for i in range(0 if t.lod else 14):                       # rivets, cooling slots
                a = 2 * math.pi * i / 14
                with t.at(.17, (R + .0) * math.cos(a), (R + .0) * math.sin(a), roll=math.degrees(a) - 90):
                    t.box(-.13, .13, -.012, .012, -.004, .012, CAMO, e=.004)
            with t.at(.385, 0, 0):
                t.turn([(R - .03, 0), (.0, .05)], GLASS, 36, axis="x", caps=False)
            for i in range(-4, 5):                                    # upright slats of the shutter
                y = i * .155
                h = (max(.0, (R - .03) ** 2 - y * y)) ** .5
                t.box(.43, .455, y - .012, y + .012, -h, h, BLACKP, e=.003)
            t.rod((.02, 0, -.62), (.02, 0, .0), .016, STEEL, 7)       # arc lamp in the middle
            with t.at(.05, 0, .0):
                t.turn([(0, -.14), (.05, -.12), (.055, .0), (.04, .05), (0, .07)], LAMP, 14, axis="x", caps=False)
            with t.at(.10, 0, R - .01):                               # chimney for the hot air
                t.turn([(.20, -.05), (.18, .06), (.18, .12)], CAMO, 16, caps=False)
                t.turn([(.24, .13), (.25, .14), (.06, .21), (0, .21)], CAMO, 16, caps=False)
                t.turn([(.10, .0), (.10, .14)], DARK, 12, caps=False)
            for s in t.sides():
                t.tube([(-.30, .62, .34), (-.42, .66, .36), (-.42, .66, -.36), (-.30, .62, -.34)], .016, STEEL, 7, bend=.05)
        t.tube([(-.10, .45, .09), (-.22, .35, .18), (-.30, .10, .50), (-.25, .0, .75)], .020, RUBBER, 7)
    for s in t.sides():
        with t.on((.28, .562, Z - .05), (-1, 0, 0), (0, 0, 1)):
            t.decal("stripes", (.9, .0, .0), (1, 0, 0), (0, 1, 0), 1.0, .08)
    for s in t.sides():
        t.decal("w_licht", (1.08, .402, Z + .575), (-1, 0, 0), (0, 0, 1), .64)
    with t.at(.42, .30, Z + .03):                                     # cable drum
        with t.at(0, 0, .20):
            for q in (-.13, .13):
                t.turn([(0, q - .012), (.19, q - .012), (.19, q + .012), (0, q + .012)], YELLOW, 18, axis="y", caps=False)
            t.turn([(.13 + (.014 if i % 2 else 0), -.118 + .236 * i / 10) for i in range(11)], RUBBER, 16, axis="y", caps=False, smooth=70)
        t.tube([(.12, .05, .28), (.30, .08, .15), (.36, .0, .04), (.55, -.05, .03)], .014, RUBBER, 6)
    t.solid([(x, y, z) for x in (px - .6, px + .6) for y in (-.95, .95) for z in (Z, 2.9)])


MIRROR = S("steel", (.86, .86, .84), 2, wear=0)


@model(6.0)
def searchlight_trailer_b(t):
    """light mast: six floodlights on a pulled-out lattice mast over a generator trailer, 6.3 m high"""
    Z = .70
    chassis(t, -1.20, 1.30, .54, Z, r=.40, y=.86, eye=2.50)
    t.box(-1.20, 1.30, -.54, .54, Z, Z + .03, TREAD, e=.005)
    with t.at(.10, 0, Z + .03):
        genset(t, 1.40, .96, .86, OLIVE)
    for s in t.sides():
        for x, d in ((-1.05, -.55), (1.05, .30)):
            t.tube([(x, .50, Z - .05), (x + d, 1.40, Z - .05)], .038, CAMO, 8)
            t.rod((x + d, 1.40, .04), (x + d, 1.40, Z + .08), .026, STEEL, 9)
            with t.at(x + d, 1.40, 0):
                t.turn([(.14, 0), (.14, .015), (.04, .05)], DARK, 14)
    mx = -.92
    for z0, z1, w, st in ((Z + .03, 2.75, .17, CAMO), (2.35, 4.55, .125, YELLOW), (4.2, 5.75, .085, YELLOW)):
        C = [(mx + a * w, b * w) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for x, y in C:
            t.rod((x, y, z0), (x, y, z1), .018, st, 6)
        n = max(3, round((z1 - z0) / (w * 2.6)))
        for i in range(n):
            a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            for k in range(4):
                p, q = C[k], C[(k + 1) % 4]
                if i % 2:
                    p, q = q, p
                t.rod((*p, a), (*q, b), .009, st, 4)
        for z in (z0, z1):
            t.tube([(*p, z) for p in C], .014, st, 5, closed=True)
    t.box(mx - .22, mx + .22, -.22, .22, Z + .03, Z + .09, DARK, e=.008)
    t.keep = True                                                     # the lamps are what one sees from afar
    with t.at(mx, 0, 5.75):
        t.rod((0, 0, 0), (0, 0, .46), .04, STEEL, 9)
        for z in (.05, .42):
            t.box(-.03, .03, -.80, .80, z - .025, z + .025, CAMO, e=.006)
            for y in (-.55, 0, .55):
                with t.at(-.10, y, z + .02, yaw=180 + y * 40, pitch=24):
                    t.loft([[(x, a * w, b * h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x, w, h in ((-.10, .12, .07), (-.02, .15, .085), (.07, .235, .135), (.12, .235, .135))], OLIVE, smooth=20, caps=(True, False))
                    t.box(.085, .105, -.215, .215, -.115, .115, LAMP, e=.004)
                    for q in (-1, 1):                                 # rim, and a grid before the glass
                        t.box(.10, .135, *sorted((q * .215, q * .245)), -.145, .145, YELLOW, e=.005)
                        t.box(.10, .135, -.245, .245, *sorted((q * .115, q * .145)), YELLOW, e=.005)
                    for q in (-.11, 0, .11) if t.lod == 0 else ():
                        t.rod((.128, q, -.12), (.128, q, .12), .005, STEEL, 4)
                    for q in range(0 if t.lod else 6):                # cooling fins
                        t.box(-.145, -.02, -.105 + .042 * q - .004, -.105 + .042 * q + .004, -.075, .085, OLIVE.dark(.8), e=0)
                    t.tube([(.03, -.20, 0), (.03, -.275, 0), (-.17, -.275, -.02), (-.17, .275, -.02), (.03, .275, 0), (.03, .20, 0)], .014, STEEL, 6, bend=.03)
                    t.tube([(-.10, .04, -.05), (-.17, .06, -.12), (-.16, .12, -.14), (-.10, .20, -.06)], .010, RUBBER, 5)
    t.keep = False
    for a in (55, 180, 305):                                          # guys
        b = math.radians(a)
        g = lambda q, d=0.0: (mx + 2.0 * q * math.cos(b), 2.0 * q * math.sin(b), 4.5 - 4.38 * q - d)      # noqa: E731
        t.tube([g(i / 8, .10 * math.sin(math.pi * i / 8)) for i in range(9)], .009, STEEL, 5)
        t.rod(g(.90, .03), g(.955, .02), .020, BRASS, 8)               # turnbuckle
        with t.at(mx + 2.0 * math.cos(b), 2.0 * math.sin(b), 0, yaw=a):
            t.box(-.14, .14, -.14, .14, .0, .018, DARK, e=.004)
            t.tube([(-.05, 0, .015), (-.04, 0, .10), (.01, 0, .13), (.04, 0, .10), (.05, 0, .015)], .012, STEEL, 6, bend=.03)
            for x, y in ((-.10, -.10), (.10, -.10), (.10, .10), (-.10, .10)):
                t.rod((x * .9, y * .9, -.05), (x * 1.15, y * 1.15, .10), .013, HOOP, 7)
                t.rod((x * 1.14, y * 1.14, .095), (x * 1.16, y * 1.16, .108), .024, HOOP, 7)
        k = g(.80, .055)                                              # rag, so that nobody runs into it
        t.grid(lambda u, v: (k[0] + .02 * math.sin(7 * v), k[1] + (u - .5) * (.10 + .05 * v) + .03 * v, k[2] - .26 * v + .03 * math.sin(6 * u) * v), 4, 5, S("canvas", (.60, .20, .03), wear=0), smooth=70, thick=.004)
    t.tube([(mx + .17, .17, Z + .2), (mx + .30, .30, 1.0), (mx + .22, .28, 1.9), (mx + .15, .15, 2.7)], .016, RUBBER, 6)
    for s in t.sides():
        t.decal("w_licht", (.33, .482, Z + .70), (-1, 0, 0), (0, 0, 1), .84)
    t.solid([(x, y, z) for x in (mx - .2, mx + .2) for y in (-.2, .2) for z in (Z, 5.7)])
    t.solid([(x, y, z) for x in (-.6, .8) for y in (-.5, .5) for z in (Z, 1.6)])


# ------------------------------------------------------------------ boat trailers
def cradle(t, x0, x1, b, Z):
    """keel rollers and padded side supports for the inflatable boat at Z + .31"""
    for x, z in ((x0 + .2, Z + .09), (x0 + 1.2, Z + .09), (1.50, Z + .285)):
        t.box(x - .03, x + .03, -b + .05, b - .05, Z - .09, Z - .03, CAMO, e=.006)
        with t.at(x, 0, z):
            t.turn([(.035, -.13), (.075, -.12), (.045, 0), (.075, .12), (.035, .13)], S("plastic", (.62, .20, .03), wear=0), 18, axis="y")
            t.rod((0, -.17, 0), (0, .17, 0), .014, STEEL, 7)
            for y in (-.15, .15):
                t.box(-.03, .03, y - .006, y + .006, Z - .05 - z, .03, STEEL, e=0)
    for s in t.sides():
        for x in (x0 + .25, x1 - .9):
            t.rod((x, b - .02, Z + .20), (x, b - .02, Z - .07), .022, STEEL, 8)
            t.rod((x, b - .02, Z - .08), (x, b - .02, Z + .06), .034, CAMO, 9)
        t.box(x0 + .10, x1 - .75, b - .07, b + .05, Z + .18, Z + .262, CANVAS.dark(.6), e=.02)


def bow_post(t, x, Z, h):
    """post on the drawbar with a rest for the bow, hand winch and its strap to the ring of the boat"""
    t.box(x - .07, x + .07, -.30, .30, Z - .10, Z - .04, CAMO, e=.006)
    t.prism([(x - .06, Z - .06), (x + .06, Z - .06), (x + .03, Z + h), (x - .05, Z + h)], -.045, .045, CAMO, e=.008)
    t.prism([(x + .05, Z - .05), (x + .20, Z - .05), (x + .05, Z + .22)], -.008, .008, CAMO, e=.003)      # gusset
    t.tube([(x - .02, 0, 1.06), (x - .22, 0, 1.06), (2.345, 0, 1.09)], .024, CAMO, 8, bend=.05)
    with t.at(2.325, 0, 1.105):
        t.turn([(.02, -.13), (.060, -.12), (.040, 0), (.060, .12), (.02, .13)], RUBBER, 16, axis="y")
    with t.at(x - .01, 0, Z + h + .09):
        for y in (-.075, .075):                                       # cheeks, drum with the strap on it, gear wheel, crank
            t.prism(soften([(-.09, -.12), (.09, -.12), (.10, .02), (.04, .09), (-.04, .09), (-.10, .02)], .03), y - .004, y + .004, STEEL, e=.002)
        t.turn([(.02, -.07), (.060, -.068), (.060, .068), (.02, .07)], WEB, 18, axis="y")
        t.turn([(.0, .082), (.085, .082), (.085, .094), (.03, .094), (.03, .11), (0, .11)], DARK, 22, axis="y", caps=False)
        for i in range(0 if t.lod else 22):
            with t.at(0, .082, 0, pitch=360 / 22 * i):
                t.box(-.006, .006, 0, .012, .083, .094, DARK, e=0)
        t.rod((.07, .05, .045), (.07, .135, .045), .012, STEEL, 8)
        t.prism([(.055, .035), (.075, .030), (.215, .10), (.205, .125)], .128, .138, STEEL, e=.003)
        t.rod((.205, .13, .112), (.205, .25, .112), .019, BLACKP, 9)
        webbing(t, [(-.01, 0, .062), (2.40 - x, 0, 1.262 - Z - h - .09)], .05, axis=(0, 1, 0))
        with t.at(2.395 - x, 0, 1.262 - Z - h - .09):
            t.tube([(.01, 0, 0), (-.02, 0, .0), (-.055, 0, .02), (-.04, 0, .05)], .009, STEEL, 6, bend=.015)


@model(6.2)
def boat_trailer(t):
    """long trailer with the inflatable boat and its motor on rollers, 6 m; at the quay or on the beach"""
    Z = .58
    chassis(t, -1.75, 2.15, .50, Z, r=.36, y=.98, w=.20, eye=3.45, legs=False)
    cradle(t, -1.75, 2.15, .50, Z)
    bow_post(t, 2.72, .80, .40)
    with t.at(.10, 0, Z + .31):
        inflatable(t, tilt=0)
    P = [(q * .71 + .245 * math.cos(a), Z + .44 + .245 * math.sin(a)) for q in (-1, 1) for a in [math.pi / 12 * i for i in range(24)]]
    P += [(q * .924 + .034 * math.cos(a), Z + .339 + .034 * math.sin(a)) for q in (-1, 1) for a in [math.pi / 3 * i for i in range(6)]] + [(q * .60, Z + .722) for q in (-1, 1)]
    for x in (-1.10, .62):                                            # lashed down over the tubes
        lash(t, x, P, (.56, Z - .05), (-.56, Z - .05), .06)
    t.box(-2.55, -2.52, -.62, .62, Z - .05, Z + .09, WHITE, e=.005)   # lamp board behind the motor
    t.decal("stripes_rw", (-2.552, 0, Z + .02), (0, -1, 0), (0, 0, 1), .62, .10)
    for s in t.sides():
        t.ball((-2.555, .48, Z + .02), .045, LAMPR, 10, squash=(.4, 1, 1))
        t.tube([(-1.75, .42, Z - .05), (-2.50, .42, Z - .02)], .016, STEEL, 6)
