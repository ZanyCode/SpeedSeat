"""Small open off-road car, forklift, trailers."""
from common import *
from lorry import fender, planks

W = .74                      # half width of the car's tub


def car_wheel(p):
    wheel(p, (0, 0, 0), .38, .20, .21, OLIVE_IN, 22, 1, 5, 28)


def arch(cx, r, a0, a1, z0=.38, n=10):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), z0 + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def car(p):
    """boxy open tourer with pressed ribs, folding screen, folded hood, spare wheel on the nose"""
    frame(p, -1.80, 1.75, .33, .36, .46, (-1.6, -.6, .4, 1.5))
    for x in (1.22, -1.18):
        axle(p, x, .38, .56, .045)
        springs(p, x, .47, .42, .8, 4)
    p.tube([(.7, .1, .42), (-1.15, .1, .38)], .028, IRON, 7)
    p.tube(bend([(.9, -.2, .40), (.2, -.30, .34), (-1.3, -.30, .36), (-1.92, -.42, .34)], .1, 3), .025, RUST, 7)
    p.lathe([(.07, -.25), (.085, -.23), (.085, .23), (.07, .25)], RUST, (-.75, -.30, .35), ALONG_X, 12)
    # side sheets with wheel cut-outs and low door openings
    side = [(-1.86, .52)] + arch(-1.18, .47, 163, 17)[::1] + [(-.60, .40), (.66, .40)] + arch(1.22, .47, 163, 20) + [(1.80, .56), (1.84, .86), (1.70, .955), (.72, 1.04)]
    side += [(.60, 1.06), (.52, .98), (.44, .66), (.38, .60), (-.28, .60), (-.34, .66), (-.40, .92), (-.46, .98), (-1.80, .98), (-1.86, .92)]
    for s in (1, -1):
        y0, y1 = min(s * W, s * (W - .022)), max(s * W, s * (W - .022))
        p.plate(side, "xz", y0, y1, OLIVE, .006)
        p.tube([(x, s * (W - .010), z + .004) for x, z in ((.72, 1.04), (.60, 1.06), (.52, .98), (.44, .66), (.38, .60), (-.28, .60), (-.34, .66), (-.40, .92), (-.46, .98), (-1.80, .98))], .013, OLIVE, 6)
        for x0, x1, z in ((-.56, .54, .50), (-1.78, -.52, .88), (.58, 1.72, .885)):                    # swages
            p.box(x0, x1, min(s * W, s * (W + .010)), max(s * W, s * (W + .010)), z - .022, z + .022, OLIVE, .009)
        for i in range(3):
            p.box(-.44 + i * .32, -.20 + i * .32, min(s * W, s * (W + .008)), max(s * W, s * (W + .008)), .545, .575, OLIVE, .007)
        # flat wings with an edge turned down
        for cx in (1.22, -1.18):
            fender(p, cx, .38, .475, W - .06, W + .11, 22 if cx > 0 else 14, 168 if cx < 0 else 160, OLIVE, .014, 12, .045)
        p.tube([(-.52, s * .55, .40), (-.45, s * (W + .08), .36), (.48, s * (W + .08), .36), (.55, s * .55, .40)], .022, DARK, 7)      # step tube
        # canvas door strap, handles, mirror, lamps
        p.tube([(.50, s * (W - .01), .92), (.05, s * (W + .005), .86), (-.40, s * (W - .01), .90)], .014, CANVAS_G, 4, flat=.25)
        p.handle((-.60, s * .70, .985), (-.86, s * .70, .985), (0, 0, .07), BLACK, .011)
        p.lamp((1.845, s * .53, .80), (1, 0, 0), .085, "head", OLIVE, .012, .07, 18)
        p.lamp((1.83, s * .69, .70), (1, 0, 0), .035, "amber", OLIVE, .008, .04, 12)
        p.lamp((-1.875, s * .62, .76), (-1, 0, 0), .045, "tail", BLACK, .008, .03, 12)
        p.lamp((-1.875, s * .62, .64), (-1, 0, 0), .035, "amber", BLACK, .008, .03, 12)
        p.decal((.06, s * (W + .001), .455), (-s, 0, 0), (0, 0, 1), .30, .075, "n071", off=.004)
    # bonnet: falls to the front, ribs, strap catches; nose sheet with slots
    rows = [[(x, y, z + .035 * (1 - (y / W) ** 2)) for y in (-W + .012, -.60, -.35, 0, .35, .60, W - .012)] for x, z in ((.62, 1.045), (.95, 1.020), (1.3, .990), (1.60, .955), (1.74, .925), (1.81, .885), (1.835, .82))]
    p.sheet(rows, OLIVE, .016)
    for y in (-.42, -.21, .21, .42):
        p.hull([(.70, y - .02, 1.040 + .02), (1.56, y - .02, .968 + .02), (1.56, y + .02, .968 + .02), (.70, y + .02, 1.040 + .02), (.70, y - .012, 1.078), (1.56, y - .012, 1.000), (1.56, y + .012, 1.000), (.70, y + .012, 1.078)], OLIVE, .004)
    p.box(1.81, 1.842, -W + .02, W - .02, .52, .83, OLIVE, .010)
    for i in range(9):
        p.box(1.838, 1.846, -.20 + i * .05 - .012, -.20 + i * .05 + .012, .60, .74, GAP, 0)
    was = p.m
    p.m = was @ T((1.18, 0, 1.10)) @ RY(5) @ RX(90)
    wheel(p, (0, 0, 0), .35, .18, .20, OLIVE_IN, 18, 1, 5, 22)
    p.m = was
    # bumpers of bent tube, tow hooks, plates
    p.tube(bend([(1.72, -.55, .50), (1.96, -.60, .50), (1.96, .60, .50), (1.72, .55, .50)], .08, 4), .034, OLIVE, 10)
    p.tube(bend([(1.95, -.34, .50), (1.95, -.34, .86), (1.95, .34, .86), (1.95, .34, .50)], .09, 4), .022, OLIVE, 8)
    p.tube(bend([(-1.72, -.55, .50), (-1.95, -.62, .50), (-1.95, .62, .50), (-1.72, .55, .50)], .08, 4), .034, OLIVE, 10)
    p.decal((1.996, 0, .50), (0, 1, 0), (0, 0, 1), .36, .09, "plate", off=.004)
    p.box(1.975, 1.996, -.18, .18, .455, .545, OLIVE, .002)
    # tail: sheet, spare can, shovel, plate
    p.box(-1.872, -1.848, -W + .01, W - .01, .46, .98, OLIVE, .010)
    p.decal((-1.874, -.22, .62), (0, -1, 0), (0, 0, 1), .36, .09, "plate", off=.004)
    p.decal((-1.874, -.36, .82), (0, -1, 0), (0, 0, 1), .22, .22, "sticker", off=.004)
    jerrycan(p, T((-1.965, .22, .555)))
    p.box(-2.07, -1.87, .02, .42, .54, .56, DARK, .004)
    for z in (.70, .88):
        p.tube(bend([(-1.87, .03, z), (-2.065, .03, z), (-2.065, .41, z), (-1.87, .41, z)], .03, 3), .010, CANVAS_G.but(chip=0), 5, flat=.5)
    # floor, tunnel, bulkhead, dash board
    p.box(-1.84, .66, -W + .02, W - .02, .44, .47, DARK, 0)
    p.box(-1.84, .60, -.12, .12, .47, .60, DARK, .02)
    p.box(.60, .64, -W + .02, W - .02, .44, 1.05, OLIVE_IN, .004)
    p.box(.44, .62, -W + .03, W - .03, .86, 1.05, OLIVE_IN, .025, seg=2)
    p.decal((.438, .38, .955), (0, -1, 0), (0, 0, 1), .42, .155, "dash")
    p.handle((.44, -.20, 1.0), (.44, -.56, 1.0), (-.05, 0, 0), BLACK, .011)
    p.decal((.437, -.38, .92), (0, -1, 0), (0, 0, 1), .13, .13, "map")
    steering(p, (.42, .38, 1.13), .19, 48, column=.42)
    for y in (.02, .10):
        p.tube([(.22, y, .58), (.14, y, .86 if y > .05 else .78)], .009, BLACK, 5)
        p.ball((.14, y, .87 if y > .05 else .79), .024, BLACK, seg=8)
    # windscreen in a hinged frame
    a, b = Vector((.60, 0, 1.06)), Vector((.46, 0, 1.52))
    for s in (1, -1):
        p.tube([a + Vector((0, s * .70, 0)), b + Vector((0, s * .68, 0))], .018, OLIVE, 7)
        p.lathe([(.035, -.02), (.035, .02)], IRON, a + Vector((0, s * .715, .02)), sides=10)
        p.panel([(a.x, .02 if s > 0 else -.69, a.z + .03), (a.x, .69 if s > 0 else -.02, a.z + .03), (b.x, .665 if s > 0 else -.02, b.z - .01), (b.x, .02 if s > 0 else -.665, b.z - .01)], GLASS, 0)
        p.tube([(a.x - .012 + .02, s * .22, a.z + .05), (.545, s * .46, 1.30)], .007, RUBBER, 4)
    p.tube([a + Vector((0, -.70, .02)), a + Vector((0, .70, .02))], .016, OLIVE, 7)
    p.tube([b + Vector((0, -.68, 0)), b + Vector((0, .68, 0))], .018, OLIVE, 7)
    p.tube([a + Vector((0, 0, 0)), b], .012, OLIVE, 6)
    mirror_arm(p, (.56, .72, 1.10), (.02, .16, 0), .16, .13)
    # seats of canvas over tubes, back bench, roll bar, hood folded behind
    for y in (.38, -.38):
        seat(p, .22, y, .84, .50, SEATC, OLIVE_IN, .55)
    p.box(-1.32, -.78, -.64, .64, .70, .86, SEATC, .035, seg=2)
    p.cbox((-1.36, 0, 1.08), (.10, 1.28, .48), SEATC, .035, RY(-12), seg=2)
    p.box(-1.30, -.80, -.62, .62, .47, .70, DARK, .01)
    p.tube(bend([(-.62, .66, .98), (-.68, .64, 1.56), (-.68, -.64, 1.56), (-.62, -.66, .98)], .14, 5), .026, OLIVE, 10)
    for s in (1, -1):
        p.tube([(-.67, s * .60, 1.45), (-1.45, s * .68, .98)], .020, OLIVE, 7)
    net(p, (-1.66, -.72, 1.06), (-1.66, .72, 1.06), .105, CANVAS, 5, 4)
    net(p, (-1.78, -.70, 1.00), (-1.78, .70, 1.00), .06, CANVAS, 15, 4)
    # private things: map on the bonnet side, aerial, fire extinguisher, thermos, a guitar case
    p.tube([(-1.70, -.70, .98), (-1.74, -.71, 1.9), (-1.88, -.70, 2.7)], [.008, .006, .003], BLACK, 5)
    p.lathe([(.022, 0), (.018, .10), (.008, .12)], BLACK, (-1.70, -.70, .97), ALONG_Z, 8)
    p.lathe([(.05, 0), (.055, .02), (.055, .30), (.02, .34), (.02, .37)], RED, (.30, -.66, .48), ALONG_Z, 12)
    crate(p, T((-1.60, .30, .48)) @ RZ(3), .30, .42, .30, batten=(.16, .15, .08))
    p.tube([(-.5, -(W + .035), .72), (.42, -(W + .035), .72)], .016, WOODC, 6)                              # shovel at the side
    p.cbox((-.70, -(W + .035), .72), (.26, .020, .19), IRON, .006)
    p.decal((-1.62, W + .001, .74), (-1, 0, 0), (0, 0, 1), .30, .30, "emblem", off=.004)
    p.decal((-1.62, -W - .001, .74), (1, 0, 0), (0, 0, 1), .30, .30, "emblem", off=.004)


def forklift(p):
    Y = YELLOW
    p.hull([(-1.12, -.52, .30), (.55, -.52, .24), (.55, .52, .24), (-1.12, .52, .30), (-1.16, -.52, .98), (-.20, -.52, .98), (-.20, .52, .98), (-1.16, .52, .98)], Y, .05, seg=3)
    p.hull([(-1.30, -.50, .34), (-1.05, -.52, .30), (-1.05, .52, .30), (-1.30, .50, .34), (-1.24, -.48, 1.08), (-1.05, -.52, 1.10), (-1.05, .52, 1.10), (-1.24, .48, 1.08)], IRON.but(colour=(.05, .05, .048), metal=.3, chip=.45), .05, seg=3)      # counterweight
    p.box(-.20, .62, -.52, .52, .24, .42, Y, .02)
    p.box(.42, .66, -.50, .50, .42, 1.02, Y, .04, seg=2)
    p.decal((.419, 0, .86), (0, -1, 0), (0, 0, 1), .40, .15, "dash")
    p.decal((-1.281, 0, .72), (0, -1, 0), (0, 0, 1), .84, .14, "stripe", off=.012)
    for s in (1, -1):
        for i in range(6):
            p.box(-.95 + i * .10, -.90 + i * .10, min(s * .515, s * .527), max(s * .515, s * .527), .62, .84, GAP, 0)
        p.decal((-.62 + .02, s * .521, .46), (-s, 0, 0), (0, 0, 1), .56, .14, "lift", off=.004)
        wheel(p, (.48, s * .47, .32), .32, .22, .17, CREAM, 18, s, 6, 20)
        wheel(p, (-1.02, s * .42, .26), .26, .17, .13, CREAM, 14, s, 6, 18)
        # mast: two channels, chain, cylinder
        p.box(.86, .98, min(s * .30, s * .40), max(s * .30, s * .40), .10, 2.18, BLACK, .008)
        p.box(.98, 1.05, min(s * .26, s * .33), max(s * .26, s * .33), .12, 2.10, DARK, .006)
        p.lathe([(.035, 0), (.035, 1.55), (.02, 1.56), (.02, 1.95)], STEEL, (.93, s * .20, .16), ALONG_Z, 10)
        p.tube([(.72, s * .35, .75), (.92, s * .35, 1.05)], .035, STEEL, 8)
        for a, b in (((.55, .48, .98), (.42, .46, 2.12)), ((-1.02, .48, 1.05), (-.92, .46, 2.12))):                       # guard over the driver
            p.tube([(a[0], s * a[1], a[2]), (b[0], s * b[1], b[2])], .028, BLACK, 8)
        p.lamp((.44, s * .40, 2.02), (1, 0, 0), .06, "white", BLACK, .010, .06, 12)
    for z in (.30, 1.15, 2.12):
        p.box(.88, .97, -.32, .32, z, z + .08, BLACK, .008)
    p.box(-.95, .45, -.49, .49, 2.11, 2.15, BLACK, .012)
    for i in range(6):
        p.box(-.85 + i * .22, -.72 + i * .22, -.40, .40, 2.145, 2.16, Y, .004)
    seat(p, .02, 0, 1.08, .48, BLACK.but(rough=.7), back=.42)
    steering(p, (.24, 0, 1.22), .16, 55, column=.35)
    p.lathe([(.10, 0), (.15, .03), (.15, .55), (.10, .58)], L((.42, .41, .37), .5, chip=.75), (-1.10, -.30, 1.24), RZ(0) , 16)      # gas bottle
    p.lamp((-.90, 0, 2.17), (0, 0, 1), .055, "amber", BLACK, .008, .03, 12)


def fork(p):
    for z in (.10, .46):
        p.box(-.02, .05, -.46, .46, z - .05, z + .05, BLACK, .008)
    for s in (1, -1):
        p.box(-.02, .04, s * .20 - .02, s * .20 + .02, .05, .95, BLACK, .006)
        p.tube([(0, s * .42, .46), (0, s * .42, .98)], .016, BLACK, 6)
        y = s * .26
        p.box(.05, .095, y - .06, y + .06, -.02, .55, IRON, .006)
        p.hull([(.05, y - .06, -.05), (1.18, y - .05, -.035), (1.18, y + .05, -.035), (.05, y + .06, -.05), (.05, y - .06, 0), (1.18, y - .05, -.022), (1.18, y + .05, -.022), (.05, y + .06, 0)], IRON, .004)
    p.tube([(0, -.42, .98), (0, .42, .98)], .016, BLACK, 6)
    p.tube([(-.02, 0, .10), (-.02, 0, .95)], .014, IRON, 5)


def trailer_base(p, x0, x1, w, z, xs, r, tw, eye, track):
    frame(p, x0 + .05, x1 - .05, .40, z - .20, z - .04, (x0 + .2, (x0 + x1) / 2, x1 - .2))
    for x in xs:
        p.tube([(x, -track, r), (x, track, r)], .05, DARK, 8)
        springs(p, x, r + .10, .55, .8, 4)
        for s in (1, -1):
            wheel(p, (x, s * track, r), r, tw, r * .52, OLIVE_IN, 18, s, 6, 22)
    for s in (1, -1):
        p.tube([(x1 - .10, s * .38, z - .12), (eye - .30, s * .06, z - .10)], .045, OLIVE, 8)
    p.tube([(eye - .35, 0, z - .10), (eye - .10, 0, z - .10)], .04, IRON, 8)
    p.tube([(eye + .07 * math.cos(a) - .05, .07 * math.sin(a), z - .10) for a in (i * math.pi / 6 for i in range(12))], .022, IRON, 6, closed=True)
    p.lathe([(.03, 0), (.03, .5), (.05, .5), (.05, .54)], IRON, (eye - .65, .14, .30), ALONG_Z, 8)
    p.lathe([(.09, 0), (.09, .015), (.03, .03)], IRON, (eye - .65, .14, .28), ALONG_Z, 10)
    p.box(x0 - .04, x0 + .02, -w, w, z - .22, z - .06, DARK, .008)
    for s in (1, -1):
        p.lamp((x0 - .045, s * (w - .12), z - .14), (-1, 0, 0), .045, "tail", BLACK, sides=12)
        p.lamp((x0 - .045, s * (w - .25), z - .14), (-1, 0, 0), .035, "amber", BLACK, sides=12)
        p.tube(bend([(x1 - .1, s * .2, z - .1), (eye - .7, s * .08, z - .22), (eye - .2, s * .05, z - .02)], .1, 3), .010, RUBBER, 5)


def trailer_cargo(p):
    trailer_base(p, -2.0, 1.6, 1.1, .96, (-.75, .28), .45, .27, 2.7, .98)
    planks(p, -1.98, 1.58, -1.06, 1.06, .96, 8)
    for s in (1, -1):
        for i in range(2):
            p.box(-1.98, 1.58, s * 1.09 - .016, s * 1.09 + .016, .98 + i * .22, 1.18 + i * .22, OLIVE, .006)
        for x in (-1.9, -1.0, -.1, .7, 1.5):
            p.box(x - .03, x + .03, min(s * 1.10, s * 1.13), max(s * 1.10, s * 1.13), .85, 1.42, OLIVE, .004)
        p.decal((-.55, s * 1.107, 1.19), (-s, 0, 0), (0, 0, 1), .80, .20, "n533", off=.004)
    for x in (-1.99, 1.58):
        for i in range(2):
            p.box(x - .016, x + .016, -1.08, 1.08, .98 + i * .22, 1.18 + i * .22, OLIVE, .006)
    p.decal((-2.008, 0, 1.28), (0, -1, 0), (0, 0, 1), 1.5, .15, "stripe", off=.004)
    # sacks of potatoes, crates, a crate of oranges
    g = random.Random(3)
    for i in range(9):
        x, y = 1.15 - (i % 3) * .10 - (i // 3) * .52, -.62 + (i % 3) * .62
        p.ball((x, y, 1.15 + g.uniform(-.02, .03)), 1, L((.27, .215, .13), .95, chip=0, mat="M_FortCanvas"), (.27, .33, .19), 12)
    for i in range(4):
        p.ball((.75 + g.uniform(-.1, .1) - (i // 2) * .5, -.3 + (i % 2) * .6, 1.42), 1, L((.29, .23, .145), .95, chip=0, mat="M_FortCanvas"), (.27, .32, .17), 12)
    crate(p, T((-1.05, .45, .965)) @ RZ(4), .80, .90, .60)
    crate(p, T((-1.10, -.52, .965)) @ RZ(-3), .85, .80, .42, "wood")
    for i in range(16):
        p.ball((-1.42 + (i % 4) * .20 + g.uniform(-.02, .02), -.82 + (i // 4) * .19, 1.40 + g.uniform(-.01, .03)), .092, L((.55, .20, .02), .6, chip=0), seg=8)


def trailer_covered(p):
    """under the tarpaulin: feet, a back, a head rest ... whoever has seen a racing seat knows it"""
    trailer_base(p, -2.7, 2.7, 1.15, .86, (-1.55, -.55), .42, .26, 3.9, 1.0)
    trailer_wheels = (1.75,)
    for x in trailer_wheels:
        p.tube([(x, -1.0, .42), (x, 1.0, .42)], .05, DARK, 8)
        for s in (1, -1):
            wheel(p, (x, s * 1.0, .42), .42, .26, .22, OLIVE_IN, 18, s, 6, 22)
    planks(p, -2.68, 2.68, -1.12, 1.12, .92, 9, L((.24, .20, .14), .9, chip=0))
    for s in (1, -1):
        p.box(-2.70, 2.70, s * 1.13 - .03, s * 1.13 + .03, .80, .93, OLIVE, .01)
        for i in range(4):
            p.decal((-1.95 + i * 1.3, s * 1.161, .865), (-s, 0, 0), (0, 0, 1), .9, .09, "redwhite" if i % 2 else "redwhite", off=.004)

    def top(x, y):
        """height of the cloth over what stands below"""
        def block(x0, x1, y0, y1, h, soft):
            d = max(max(x0 - x, x - x1), max(y0 - y, y - y1), 0) if not (x0 < x < x1 and y0 < y < y1) else 0
            dx, dy = max(x0 - x, x - x1, 0), max(y0 - y, y - y1, 0)
            d = math.hypot(dx, dy)
            return h * math.exp(-(d / soft) ** 1.6) if d else h
        h = max(block(-.35, 1.15, -.42, .42, .98, .34), block(-.85, -.42, -.44, .44, 2.05, .26), block(-.86, -.48, -.20, .20, 2.42, .20),
                block(-.45, .75, .44, .56, 1.28, .14), block(-.45, .75, -.56, -.44, 1.28, .14), block(1.35, 1.75, -.34, .34, 1.35, .28), block(-1.2, 1.9, -.85, .85, .34, .22))
        return h
    rows = []
    nx, ny = 58, 40
    for i in range(nx + 1):
        x = -1.72 + 3.95 * i / nx
        row = []
        for j in range(ny + 1):
            y = -1.10 + 2.20 * j / ny
            q = Vector((x, y, 0))
            e = min(x + 1.72, 2.23 - x, y + 1.10, 1.10 - y)
            f = K.noise.noise(q * 2.2) * .5 + K.noise.noise(q * 5.5) * .3
            z = .95 + top(x, y) + .010 * f
            z = max(z, .945 + .012 * (1 + f)) if e > .05 else .935
            row.append((x + .012 * f, y + .010 * f, z))
        rows.append(row)
    p.sheet(rows, CANVAS_G.but(colour=(.075, .092, .050)), .006)
    for x in (-1.15, -.10, 1.20):                                                              # ropes over it
        pts = []
        for j in range(25):
            y = -1.14 + 2.28 * j / 24
            pts.append((x, y, .97 + max(top(x + d, max(-1.1, min(1.1, y))) for d in (-.03, .03)) + .02 if abs(y) < 1.12 else .90))
        for k in range(3):                                                                       # taut: never below the line between its neighbours
            for j in range(1, 24):
                a, b, c = pts[j - 1], pts[j], pts[j + 1]
                pts[j] = (b[0], b[1], max(b[2], (a[2] + c[2]) / 2))
        p.tube(pts, .016, ROPE, 5)
    was = p.m
    # sign on a peg: nobody must know
    p.box(2.42, 2.45, -.42, .42, 1.02, 1.32, WOODC, .006)
    for y in (-.3, .3):
        p.box(2.40, 2.42, y - .02, y + .02, .92, 1.32, WOODC, .003)
    p.decal((2.452, 0, 1.17), (0, 1, 0), (0, 0, 1), .78, .195, "secret", off=.003)
    p.decal((2.398, 0, 1.17), (0, -1, 0), (0, 0, 1), .78, .195, "secret", off=.022)
    p.m = was


def trailer_generator(p):
    trailer_base(p, -1.3, 1.0, .72, .62, (-.15,), .38, .22, 1.9, .86)
    p.box(-1.28, .98, -.70, .70, .60, 1.72, OLIVE, .05, seg=3)
    p.box(-1.32, 1.02, -.74, .74, 1.70, 1.76, OLIVE, .02)
    for s in (1, -1):
        fender(p, -.15, .38, .47, .72, 1.0, 10, 170, OLIVE, .012, 9, .04)if s > 0 else None
        for i in range(2):
            x = -.70 + i * .98
            p.box(x - .43, x + .43, min(s * .70, s * .715), max(s * .70, s * .715), .68, 1.64, OLIVE, .008)
            p.decal((x, s * .7155, 1.38), (-s, 0, 0), (0, 0, 1), .62, .36, "louvre", ATLASL.but(colour=(.12, .125, .058), rough=.75), off=.002)
            p.handle((x + .24, s * .715, .95), (x + .24, s * .715, 1.07), (0, s * .03, 0), BLACK, .008)
        p.decal((-.72, s * .716, .90), (-s, 0, 0), (0, 0, 1), .30, .30, "danger", off=.003)
        p.decal((.25, s * .716, .86), (-s, 0, 0), (0, 0, 1), .50, .125, "n071", off=.003)
    p.box(.98, 1.0, -.55, .55, .75, 1.60, OLIVE_IN, .004)
    p.decal((1.001, .10, 1.25), (0, 1, 0), (0, 0, 1), .64, .32, "panel", off=.003)
    for y in (-.30, -.12, .06, .24):
        p.lathe([(.045, 0), (.045, .05), (.03, .05), (.03, .02), (0, .02)], (RED, BLACK, L((.03, .07, .20), .6, chip=.5), BLACK)[int((y + .31) / .18)], (1.0, y, .92), ALONG_X, 10)
    p.tube(bend([(1.05, .24, .92), (1.35, .30, .60), (1.30, .55, .05), (.6, 1.1, .03), (-.6, 1.3, .03), (-1.4, 1.2, .03)], .25, 5), .022, RUBBER, 6)
    p.lathe([(.05, 0), (.05, .22), (.075, .22), (.075, .58), (.05, .60), (.045, .72)], RUST, (-.95, -.35, 1.75), ALONG_Z, 12)
    p.box(-.25, .45, -.40, .40, 1.75, 1.83, OLIVE_IN, .015)
    # lamp on a mast that can be cranked up
    p.lathe([(.05, 0), (.05, 1.45), (.035, 1.46), (.035, 2.3), (.02, 2.31), (.02, 2.95)], OLIVE_IN, (.80, -.55, 1.72), ALONG_Z, 10)
    p.tube([(.80, -1.05, 4.62), (.80, -.05, 4.62)], .022, BLACK, 6)
    for y in (-.95, -.68, -.42, -.15):
        p.cbox((.82, y, 4.68), (.16, .23, .23), BLACK, .02, RY(28))
        p.decal(Vector((.82, y, 4.68)) + (RY(28) @ Vector((.081, 0, 0))), (0, 1, 0), RY(28) @ Vector((0, 0, 1)), .20, .20, "white", ATLASL.but(rough=.2), off=.003)
