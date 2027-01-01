"""Trailers of the camp: field kitchen, drinking water, searchlight, boats. Origin on the ground under the axle; towing eye in front at 0.90 m."""
import math

from kit import (BLACKP, CAMO, CANVAS, DARK, GLASS, LAMP, LAMPO, LAMPR, OLIVE, RED, RUBBER, S, STEEL, TREAD, WHITE, WOOD, YELLOW, inset, model, rect,
                 soften)
from vehicles_landing import inflatable
from vehicles_lorry import BRASS, HOOP, MAHOGANY, OAK, ROPE, STICK, _sq, bucket, coil, duck, jerrycan, ladder, manhole, tank, tyre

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
        t.tube([(0, 0, 1.10), (0, .0, 1.14), (.12, 0, 1.14), (.12, 0, 1.22)], .010, STEEL, 5)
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
    for i in range(4):
        x = -w * .30 + w * .20 * i
        t.box(x - .012, x + .012, -h * .32, -h * .05, .036, .040, LAMPO if glow else BLACKP, e=0)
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
    for s in t.sides():
        for x in (X0, X1):
            t.rod((x, .58, Z - .03), (x, .58, Z + .25), .026, CAMO, 8)
            t.tube([(x, .58, Z + .1), (x, .58, 1.55), (x, Y, E)], .018, STEEL.but(col=(.32, .31, .28)), 7, bend=.20)
        n = 7
        for i in range(n):
            w = (X1 - X0) / n
            o = [(0, 0), (0, -.10), (w * .25, -.15), (w * .5, -.165), (w * .75, -.15), (w, -.10), (w, 0)]
            with t.on((X1 - w * i, Y + .01, E - .035 * math.sin(math.pi * (i + .5) / n)), (-1, 0, 0), (0, 0, 1)):
                t.plate(o, .008, (CANVAS, S("canvas", (.48, .22, .05), wear=0))[i % 2], e=0, z=-.004)

    def roof(u, v, k=0.0):
        y = 2 * v - 1
        x = X0 + (X1 - X0) * u
        return (x, Y * y, E + (H - E) * (1 - abs(y) ** 1.25) - .055 * math.sin(math.pi * u) * (.3 + abs(y)) - .04 * math.sin(math.pi * abs(y)) - k)
    t.grid(roof, 10, 16, CANVAS, smooth=70)
    t.grid(lambda u, v: roof(u, 1 - v, (.012, .03, .09)[t.lod]), 8, 10, CANVAS.dark(.6), smooth=70)
    for x in (X0, X1):
        t.tube([(x, Y * (i / 8 - 1), roof(0, i / 16)[2] - .02) for i in range(17)], .016, STEEL.but(col=(.32, .31, .28)), 6)
    t.tube([(X0, 0, H - .02), (X1, 0, H - .02)], .016, STEEL.but(col=(.32, .31, .28)), 6)
    with t.at(.83, 0, H - .04):                                       # sheet where the hot pipe goes through
        t.turn([(.27, -.03), (.27, .02), (.10, .09)], HOOP, 16, caps=False)
    with t.at(X1 - .02, .60, 1.50):                                   # menu
        with t.on((.0, .0, 0), (.25, 1, 0), (0, 0, 1)):
            t.plate(rect(-.02, .56, -.16, .16, .01), .018, WOOD, e=.005)
            t.decal("w_menu", (.27, 0, .019), (1, 0, 0), (0, 1, 0), .52, .27)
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
    with t.on((1.245, 0, .96), (0, 1, 0), (0, 0, 1)):
        stove_door(t, .44, .34)
    with t.at(.72, 0, 1.385):
        t.plate(rect(-.50, .50, -.42, .42, .10), .03, TIN, e=.008)
    kettle(t, .74, 0, 1.41, .35, 68, 0)
    # barrel: cascabel in the stove, rings, muzzle swell; lid ajar
    e = 48
    with t.at(.10, 0, 1.06, yaw=180, pitch=-e):
        t.turn([(.10, -.16), (.235, -.10), (.245, .0), (.235, .10), (.262, .12), (.262, .18), (.225, .20), (.205, .75), (.228, .77), (.228, .84), (.198, .86), (.170, 1.62), (.190, 1.64), (.190, 1.69), (.172, 1.71), (.185, 1.84), (.222, 1.93), (.222, 1.98),
                (.155, 2.0)], BRONZE, 26, axis="x", caps=False)
        t.turn([(.158, 1.985), (.0, 1.986)], BLACKP.but(shade=.3), 20, axis="x", caps=False)
        for s in t.sides():
            t.decal("w_gulasch", (1.22, .21, 0), (-1, 0, 0), (0, 0, 1), .74, bend=True)
        with t.at(2.02, 0, .20, pitch=-28):                           # rain lid on a hinge
            with t.at(0, 0, -.20):
                t.turn([(0, 0), (.225, 0), (.225, .02), (0, .05)], HOOP, 20, axis="x", caps=False)
            t.rod((.01, -.06, .03), (.01, .06, .03), .016, BRASS, 7)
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
        dough = S("plaster", (.72, .62, .42), wear=0)
        t.box(-.14, .15, -.34, .34, 0, .03, WOOD, e=.005)
        for lay, (nx, ny) in enumerate(((2, 5), (1, 4))):
            for i in range(nx):
                for j in range(ny):
                    t.ball(((i - (nx - 1) / 2) * .125, (j - (ny - 1) / 2) * .125, .092 + .095 * lay), .063, dough, 10)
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
    tank(t, -1.22, 1.05, A, B, C, CAMO, (-1.02, .86), n=26)
    for x in (-.85, .68):
        q = [(y, C + .01 - B * max(0, 1 - (abs(y) / A) ** 2.5) ** .4) for y in [-.60 + 1.2 * i / 10 for i in range(11)]]
        with t.on((x + .05, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate([(-.52, Z), (.52, Z), *q[::-1]], .10, CAMO, e=.006, z=-.10)
    wh = S("paint", (.16, .30, .40))
    for s in t.sides():
        t.decal("wasser", (-.28, A, C + .06), (-1, 0, 0), (0, 0, 1), 1.15, bend=True)
        t.decal("w_durst", (-.28, A, C - .24), (-1, 0, 0), (0, 0, 1), .85, bend=True)
        t.decal("emblem", (.58, A, C + .05), (-1, 0, 0), (0, 0, 1), .34, bend=True)
        t.tube([(-.95, .60, C + B - .10), (-.95, .72, C + B + .02), (.78, .72, C + B + .02), (.78, .60, C + B - .10)], .013, wh, 6, bend=.06)      # rail
    manhole(t, -.12, 0, C + B + .01, .24, wh)
    t.tube([(.55, 0, C + B - .02), (.55, 0, C + B + .16), (.55, .12, C + B + .16), (.55, .12, C + B + .08)], .020, STEEL, 7, bend=.04)
    tap_rail(t, -1.50, 0, .98, 5, .58)
    ladder(t, (1.24, -.30, Z), (1.14, -.30, C + B - .10), .30, 4, wh, .014)
    # hand pump on the frame in front, hose, filter drum
    with t.at(1.12, .26, Z):
        t.turn([(.10, 0), (.10, .02), (.06, .04), (.06, .34), (.075, .35), (.075, .39), (.02, .42), (.012, .56)], RED, 12)
        t.tube([(0, 0, .52), (-.05, 0, .56), (.20, 0, .62), (.40, 0, .58)], .011, DARK, 6)
        t.tube([(0, .06, .22), (0, .16, .22), (0, .22, .12), (-.10, .25, .05)], .022, RUBBER, 7, bend=.04)
    with t.at(1.62, 0, .86):
        coil(t, .17, 3, .020, RUBBER)
    t.box(1.36, 1.88, -.17, .17, .80, .855, WOOD, e=.006)
    bucket(t, -1.66, .30, 0, full=S("plastic", (.10, .14, .16), 3, wear=0))
    with t.at(1.15, -.02, C + .30):
        t.tube([(-.02, -.10, .0), (.06, -.10, .0), (.06, -.10, .06)], .007, STEEL, 5)
        towel = S("canvas", (.50, .47, .38), wear=0)
        t.grid(lambda u, v: (.065 + .012 * math.sin(u * 14), -.20 + .20 * u, -.48 + .50 * v), 8, 3, towel, smooth=70, thick=.008)


@model(4.2)
def water_trailer(t):
    """drinking water in the largest can on the island: 2.1 m long, on one axle"""
    Z = .68
    chassis(t, -1.35, 1.25, .46, Z, r=.42, y=.82, eye=2.45)
    st = S("paint", (.30, .36, .38))
    H, L, w = 1.55, 1.10, .46
    o = soften([(-L, 0), (L, 0), (L, H - .30), (L - .55, H), (-L, H)], [.14, .14, .16, .20, .16], 4)
    with t.at(-.02, 0, Z + .03):
        t.prism(o, -w, w, st, e=.05)
        for s in t.sides():
            t.prism([(a * 1.006, b * 1.004) for a, b in o], .0, .025, st, e=.008)      # weld around the middle
            with t.on((0, w, 0), (-1, 0, 0), (0, 0, 1)):
                fr = soften([(-.86, .22), (.86, .22), (.86, H - .22), (-.52, H - .22), (-.86, H - .40)], .10)
                t.plate(fr, .030, st, e=.012, back=False, holes=[inset(fr, .09)])
                for a, b in (((-.72, .36), (.72, H - .36)), ((-.72, H - .52), (.72, .36))):
                    with t.at(*a, 0, yaw=math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))):
                        t.plate(rect(0, math.dist(a, b), -.05, .05, .05), .032 if a[1] < .5 else .029, st, e=.012, back=False)
                t.decal("wasser", (0, .12, .002), (1, 0, 0), (0, 1, 0), .92)
                t.decal("emblem", (0, .76, .034), (1, 0, 0), (0, 1, 0), .44)
                t.decal("w_durst", (-.06, H - .11, .002), (1, 0, 0), (0, 1, 0), .95)
        for y in (-.27, 0, .27):                                      # its three handles
            t.tube([(-.80, y, H - .03), (-.74, y, H + .20), (.10, y, H + .20), (.16, y, H - .03)], .038, st, 9, bend=.09)
        with t.at(.86, 0, H - .13, pitch=29):                         # cap with lever
            t.turn([(.17, -.04), (.17, .05), (.21, .06), (.21, .13), (.17, .15), (0, .16)], BRASS, 20, caps=False)
            t.tube([(-.21, -.08, .10), (-.30, -.08, .14), (-.30, .08, .14), (-.21, .08, .10)], .016, STEEL, 6, bend=.04)
    for x in (-.95, .85):                                             # straps that hold it down
        t.box(x - .03, x + .03, -w - .012, w + .012, Z - .01, Z + .05, DARK, e=.004)
        for q in t.sides():
            t.box(x - .03, x + .03, w + .002, w + .016, Z - .04, Z + .24, DARK, e=.003)
    tap_rail(t, -1.34, 0, .98, 3, .34)
    bucket(t, -1.50, .25, 0)
    with t.at(1.62, 0, .86):
        coil(t, .17, 3, .020, RUBBER)
    t.box(1.36, 1.88, -.17, .17, .80, .855, WOOD, e=.006)
    duck(t, -1.52, -.26, .0, .26, 150, n=.6)
    t.solid([(a, y, b + Z) for a, b in ((-L, 0), (L, 0), (L, H - .3), (L - .55, H), (-L, H)) for y in (-w, w)])


# ------------------------------------------------------------------ searchlights
def genset(t, L, B, H):
    """motor and generator under a hood: louvres, panel, exhaust; origin on the floor in the middle"""
    t.box(-L / 2, L / 2, -B / 2, B / 2, 0, .06, DARK, e=.008)
    o = [(-B / 2, .06), (B / 2, .06), (B / 2, H - .10), (B / 2 - .10, H), (-B / 2 + .10, H), (-B / 2, H - .10)]
    t.loft([[(x, y, z) for y, z in o] for x in (-L / 2 + .02, L / 2 - .02)], CAMO, smooth=30)
    for s in t.sides():
        with t.on((0, B / 2, .06), (-1, 0, 0), (0, 0, 1)):
            for i in range(7 if t.lod == 0 else 0):
                y = .10 + .055 * i
                t.box(-L * .36, L * .05, y, y + .012, 0, .018, CAMO, e=.004)
                t.box(-L * .35, L * .04, y - .018, y, 0, .002, BLACKP.but(shade=.4), e=0)
            t.plate(rect(L * .10, L * .40, .08, H - .24, .03), .010, CAMO, e=.005, back=False)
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
        genset(t, 1.40, .96, .86)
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
        t.rod((0, 0, 0), (0, 0, .30), .04, STEEL, 9)
        for z in (.05, .30):
            t.box(-.03, .03, -.72, .72, z - .025, z + .025, CAMO, e=.006)
            for y in (-.55, 0, .55):
                with t.at(-.06, y, z + .02, yaw=180 + y * 40, pitch=24):
                    t.loft([[(x, a * w, b * h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for x, w, h in ((-.10, .08, .05), (.06, .20, .115), (.10, .20, .115))], CAMO, smooth=20, caps=(True, False))
                    t.box(.07, .095, -.185, .185, -.10, .10, LAMP, e=.004)
    t.keep = False
    for a in (55, 180, 305):                                          # guys
        b = math.radians(a)
        t.tube([(mx, 0, 4.5), (mx + 2.0 * math.cos(b), 2.0 * math.sin(b), .05)], .007, STEEL, 4)
        with t.at(mx + 2.0 * math.cos(b), 2.0 * math.sin(b), 0, yaw=a, pitch=-25):
            t.rod((0, 0, -.05), (0, 0, .14), .014, STEEL, 5)
    t.tube([(mx + .17, .17, Z + .2), (mx + .30, .30, 1.0), (mx + .22, .28, 1.9), (mx + .15, .15, 2.7)], .016, RUBBER, 6)
    for s in t.sides():
        t.decal("w_licht", (.50, .482, Z + .30), (-1, 0, 0), (0, 0, 1), .5)
    t.solid([(x, y, z) for x in (mx - .2, mx + .2) for y in (-.2, .2) for z in (Z, 5.7)])
    t.solid([(x, y, z) for x in (-.6, .8) for y in (-.5, .5) for z in (Z, 1.6)])


# ------------------------------------------------------------------ boat trailers
def cradle(t, x0, x1, b, Z):
    """keel rollers and padded side supports"""
    for x in (x0 + .2, x0 + 1.2, x1 - .3):
        with t.at(x, 0, Z + .06):
            t.turn([(.035, -.13), (.075, -.12), (.045, 0), (.075, .12), (.035, .13)], S("plastic", (.62, .20, .03), wear=0), 14, axis="y")
            for y in (-.15, .15):
                t.box(-.03, .03, y - .006, y + .006, -.10, .04, STEEL, e=0)
    for s in t.sides():
        t.rod((x0 + .25, b - .02, Z + .15), (x0 + .25, b - .02, Z - .05), .02, STEEL, 7)
        t.rod((x1 - .5, b - .02, Z + .17), (x1 - .5, b - .02, Z - .05), .02, STEEL, 7)
        t.box(x0 + .10, x1 - .35, b - .06, b + .04, Z + .10, Z + .17, CANVAS.dark(.6), e=.02)


def bow_post(t, x, Z, h):
    """post with hand winch and the strap to the bow"""
    t.prism([(x - .05, Z - .08), (x + .05, Z - .08), (x + .02, Z + h), (x - .05, Z + h)], -.045, .045, CAMO, e=.008)
    with t.at(x - .02, 0, Z + h + .02):
        t.turn([(.09, -.05), (.03, -.04), (.03, .04), (.09, .05)], STEEL, 14, axis="y", caps=True)
        t.tube([(0, .05, 0), (0, .12, 0), (.12, .12, .08), (.12, .20, .08)], .009, STEEL, 5)
        t.rod((.12, .17, .08), (.12, .27, .08), .016, BLACKP, 7)


@model(6.2)
def boat_trailer(t):
    """long trailer with the inflatable boat and its motor on rollers, 6 m; at the quay or on the beach"""
    Z = .58
    chassis(t, -1.75, 2.15, .50, Z, r=.36, y=.98, w=.20, eye=3.45, legs=False)
    cradle(t, -1.75, 2.15, .50, Z)
    bow_post(t, 2.55, .80, .55)
    with t.at(.10, 0, Z + .31):
        inflatable(t)
    for x in (-.95, .95):                                             # belts over the tubes
        t.tube([(x, -.52, Z), (x, -1.06, Z + .42), (x, -.72, Z + .74), (x, .72, Z + .74), (x, 1.06, Z + .42), (x, .52, Z)], .012, S("canvas", (.55, .20, .03), wear=0), 5, bend=.12)
    t.box(-2.55, -2.52, -.62, .62, Z - .05, Z + .09, WHITE, e=.005)   # lamp board behind the motor
    t.decal("stripes_rw", (-2.552, 0, Z + .02), (0, -1, 0), (0, 0, 1), .62, .10)
    for s in t.sides():
        t.ball((-2.555, .48, Z + .02), .045, LAMPR, 10, squash=(.4, 1, 1))
        t.tube([(-1.75, .42, Z - .05), (-2.50, .42, Z - .02)], .016, STEEL, 6)
