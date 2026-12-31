"""Small open off-road car, forklift, trailers."""
from common import *
from lorry import fender, planks

W = .74                      # half width of the car's tub


def car_wheel(p):
    wheel(p, (0, 0, 0), .38, .20, .21, OLIVE_IN, 22, 1, 5, 34)


def car_wheel_far(p):
    wheel_far(p, .38, .20, .21)


def arch(cx, r, a0, a1, z0=.38, n=10):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), z0 + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def car(p):
    """boxy open tourer with pressed ribs, folding screen, folded hood, spare wheel on the nose"""
    frame(p, -1.80, 1.75, .33, .36, .46, (-1.6, -.6, .4, 1.5))
    contact(p, [(x, s * .70, .45, .22, .80) for x in (1.22, -1.18) for s in (1, -1)] + [(0, 0, 1.95, .85, .50)])
    for x in (1.22, -1.18):
        axle(p, x, .38, .56, .045)
        springs(p, x, .47, .42, .8, 4)
    p.tube([(.7, .1, .42), (-1.15, .1, .38)], .028, IRON, 7)
    p.tube(bend([(.9, -.2, .40), (.2, -.30, .34), (-1.3, -.30, .36), (-1.92, -.42, .34)], .1, 3), .025, RUST, 7)
    p.lathe([(.07, -.25), (.085, -.23), (.085, .23), (.07, .25)], RUST, (-.75, -.30, .35), ALONG_X, 12)
    # side sheets with wheel cut-outs and low door openings
    for s in (1, -1):
        for x, z in ((.70, .97), (1.76, .62), (-.55, .70), (-1.80, .92)):
            p.run((x, s * W, z - .01), (x + .003, s * W, z - .17), .014)
    side = [(-1.86, .52)] + arch(-1.18, .47, 163, 17, n=22)[::1] + [(-.60, .40), (.66, .40)] + arch(1.22, .47, 163, 20, n=22) + [(1.80, .56), (1.84, .86), (1.70, .955), (.72, 1.04)]
    side += [(.60, 1.06), (.52, .98), (.44, .66), (.38, .60), (-.28, .60), (-.34, .66), (-.40, .92), (-.46, .98), (-1.80, .98), (-1.86, .92)]
    for s in (1, -1):
        y0, y1 = min(s * W, s * (W - .022)), max(s * W, s * (W - .022))
        p.plate(side, "xz", y0, y1, OLIVE, .008, seg=2)
        o = s * (W + .0015)
        for a, b, z0, z1 in ((.655, .661, .42, 1.03), (-.505, -.499, .42, .96), (-.505, .661, .432, .438), (1.70, 1.706, .58, .95)):      # joints of the panels
            p.box(a, b, min(o, o - s * .004), max(o, o - s * .004), z0, z1, GAP, 0)
        p.bolts([(x, s * W, z) for x, z in ((.70, .46), (.70, .72), (.70, .97), (1.76, .62), (-.55, .46), (-.55, .70), (-1.80, .60), (-1.80, .92), (-.20, .46), (.10, .46), (.40, .46))], (0, s, 0), IRON, .008, .006)
        for x in (.80, 1.52):                                                                     # rubber catches of the bonnet
            p.box(x - .018, x + .018, min(s * W, s * (W + .016)), max(s * W, s * (W + .016)), .90, .985 - .06 * (x - .8), RUBBER, .005)
            p.lathe([(.016, 0), (.016, .02), (0, .022)], IRON, (x, s * W, .895), RZ(0 if s > 0 else 180), 8)
        p.tube([(x, s * (W - .010), z + .004) for x, z in ((.72, 1.04), (.60, 1.06), (.52, .98), (.44, .66), (.38, .60), (-.28, .60), (-.34, .66), (-.40, .92), (-.46, .98), (-1.80, .98))], .013, OLIVE, 6)
        for x0, x1, z in ((-.56, .54, .50), (-1.78, -.52, .88), (.58, 1.72, .885)):                    # swages
            p.box(x0, x1, min(s * W, s * (W + .010)), max(s * W, s * (W + .010)), z - .022, z + .022, OLIVE, .009)
        for i in range(3):
            p.box(-.44 + i * .32, -.20 + i * .32, min(s * W, s * (W + .008)), max(s * W, s * (W + .008)), .545, .575, OLIVE, .007)
        # flat wings with an edge turned down
        for cx in (1.22, -1.18):
            fender(p, cx, .38, .475, W - .06, W + .12, 22 if cx > 0 else 14, 168 if cx < 0 else 160, OLIVE, .007, 14, .050) if s > 0 else None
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
    BON = ((.62, 1.045), (.95, 1.024), (1.3, .998), (1.60, .970), (1.74, .952), (1.80, .938), (1.832, .915), (1.848, .885), (1.852, .832))

    def lid(x, y):                                                                               # crown runs out towards the front: straight edge over the nose sheet
        for (a, za), (b, zb) in zip(BON, BON[1:]):
            if a <= x <= b:
                return za + (zb - za) * (x - a) / (b - a) + .035 * (1 - (y / W) ** 2) * min(1, (1.852 - x) / .45)
    p.sheet([[(x, -W + .008, lid(x, W) - .028), (x, -W + .008, lid(x, W) - .006)] + [(x, y, lid(x, y)) for y in (-W + .016, -.60, -.35, 0, .35, .60, W - .016)] + [(x, W - .008, lid(x, W) - .006), (x, W - .008, lid(x, W) - .028)] for x, _ in BON], OLIVE, .005)
    p.rivets([(1.76, -.66, lid(1.76, .66)), (1.76, .66, lid(1.76, .66))], .11, .007, real=True)
    for s in (1, -1):                                                                             # cheek that closes the rolled front edge at the side
        p.plate([(1.66, .80), (1.838, .80), (1.848, .832), (1.844, .885), (1.828, .912), (1.798, .934), (1.74, .948), (1.66, .960)], "xz", min(s * (W - .010), s * (W - .018)), max(s * (W - .010), s * (W - .018)), OLIVE, 0)
    p.line([(1.70, y, lid(1.70, y)) for y in (-.72, -.4, 0, .4, .72)], .007)
    for y in (-.42, -.21, .21, .42):
        rib = []                                                                                 # pressed ribs that follow the sheet
        for x, h in ((.70, -.001), (.73, .009), (.95, .009), (1.3, .009), (1.56, .009), (1.59, -.001)):
            rib.append([(x, y + d, lid(x, y + d) + (h if abs(d) < .015 else -.002)) for d in (-.022, -.013, .013, .022)])
        p.loft(rib, OLIVE, caps=(False, False), closed=False)
    p.panel([(1.842, -W + .02, .52), (1.842, W - .02, .52), (1.842, W - .02, .83), (1.842, -W + .02, .83)], OLIVE, .032, [[(.29, .16), (.71, .16), (.71, .86), (.29, .86)]], .008)
    p.box(1.770, 1.790, -.36, .36, .54, .82, GAP, 0)
    for i in range(10):                                                                          # pressed bars before the radiator
        p.box(1.812, 1.848, -.27 + i * .06 - .012, -.27 + i * .06 + .012, .56, .80, OLIVE, .007, seg=2)
    p.bolts([(1.842, s * y, z) for s in (1, -1) for y, z in ((.36, .56), (.36, .79), (.69, .56), (.62, .92 - .12))], (1, 0, 0), IRON, .008, .006)
    for s in (1, -1):
        p.box(.70, 1.72, s * (W - .012) - .003, s * (W - .012) + .003, .955, .96, GAP, 0)
        p.lathe([(.013, -.05), (.013, .05)], OLIVE, (.64, s * .45, 1.072), sides=8)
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
    p.box(-1.84, .66, -W + .02, W - .02, .44, .47, OLIVE_IN, 0)
    for s in (1, -1):
        for i in range(7):
            p.box(-.30 + i * .125, -.24 + i * .125, s * .40 - .20, s * .40 + .20, .47, .479, OLIVE_IN, .003)
    p.box(-1.84, .60, -.12, .12, .47, .60, DARK, .02)
    p.box(.60, .64, -W + .02, W - .02, .44, 1.05, OLIVE_IN, .004)
    p.box(.44, .62, -W + .03, W - .03, .86, 1.05, OLIVE_IN, .025, seg=2)
    p.decal((.438, .38, .955), (0, -1, 0), (0, 0, 1), .42, .155, "dash")
    gauges(p, (.438, .38, .955), .42, .155)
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
    rolls(p, T((-1.05, 0, .78)), 1.28, .54, .15, 11, SEATC)
    rolls(p, T((-1.36, 0, 1.08)) @ RY(-12) @ RY(90), 1.28, .48, .11, 11, SEATC)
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
    # housing of sheet metal with arches over the rear wheels, lid with hinges and strap, cast weight behind
    arch = [(-1.02 + .33 * math.cos(math.radians(q)), .26 + .33 * math.sin(math.radians(q))) for q in range(105, -1, -15)]
    p.box(-1.10, -.22, -.30, .30, .22, .62, DARK, .01)
    p.box(-1.08, -.24, -.49, .49, .60, .96, Y, .01)
    p.box(-1.15, -.17, -.535, .535, .955, .995, Y, .016, seg=2)
    p.tube([(-1.12, -.53, .955), (-.18, -.53, .955)], .008, RUBBER, 5)
    p.tube([(-1.12, .53, .955), (-.18, .53, .955)], .008, RUBBER, 5)
    W_ = IRON.but(colour=(.05, .05, .048), metal=.3, chip=.45)
    p.hull([(-1.30, -.48, .56), (-1.10, -.52, .56), (-1.10, .52, .56), (-1.30, .48, .56), (-1.24, -.47, 1.08), (-1.10, -.52, 1.10), (-1.10, .52, 1.10), (-1.24, .47, 1.08)], W_, .035, seg=3)
    p.box(-1.29, -1.08, -.30, .30, .30, .60, W_, .03, seg=2)
    p.lathe([(.05, 0), (.05, .02), (.03, .02), (.03, -.02), (0, -.02)], IRON, (-1.292, 0, .44), RZ(90), 14)                     # tow pin
    p.tube([(-1.31, 0, .36), (-1.31, 0, .56)], .014, STEEL, 8)
    p.box(-1.335, -1.28, -.05, .05, .37, .39, W_, .004)
    for y in (-.38, .38):
        p.lathe([(.045, 0), (.045, .010), (.026, .012), (.024, -.03), (0, -.03)], GAP, (-1.262, y, .88), RZ(90) @ RX(-6), 12)
    p.box(-.20, .62, -.52, .52, .24, .30, Y, .012)
    p.box(-.18, .42, -.50, .50, .30, .315, RUBBER, .003)
    p.box(.42, .66, -.34, .34, .28, .80, Y, .02)
    p.box(.40, .66, -.50, .50, .74, 1.02, Y, .025, seg=2)
    p.tube(bend([(.41, -.49, 1.022), (.41, .49, 1.022)], .02, 2), .010, RUBBER, 5)
    for s in (1, -1):
        q = [(-1.12, .97), *arch, (-.21, .26), (-.21, .97)]
        p.plate(q, "xz", min(s * .500, s * .522), max(s * .500, s * .522), Y, .005)
        p.tube([(x, s * .522, z) for x, z in arch], .012, Y, 6)                                    # rolled edge of the arch
        # panel over the engine: raised, bolted, with real louvres
        p.box(-.90, -.34, min(s * .522, s * .530), max(s * .522, s * .530), .585, .915, Y, .004)
        p.bolts([(x, s * .530, z) for x in (-.88, -.62, -.36) for z in (.605, .895)], (0, s, 0), IRON, .010, .007)
        for i in range(5):
            z = .645 + i * .047
            p.box(-.84, -.40, s * .531 - .001, s * .531 + .001, z, z + .024, GAP, 0)
            p.sheet([[(x, s * (.531 + .020 * h), z + .034), (x, s * (.531 + .016 * h), z + .014), (x, s * (.531 + .002 * h), z + .004)][::-1] for x, h in ((-.85, 0), (-.83, 1), (-.41, 1), (-.39, 0))], Y, .003)
        for x in (-.98, -.34):                                                                      # hinges and strap of the lid
            p.lathe([(.011, -.05), (.011, .05)], IRON, (x, s * .542, .962), ALONG_X, 8)
            p.box(x - .045, x + .045, min(s * .522, s * .528), max(s * .522, s * .528), .90, .955, IRON, .003)
        # sheet over the front wheel, step with tread, streaks
        r = [(.48 + .375 * math.cos(math.radians(q)), .32 + .375 * math.sin(math.radians(q))) for q in range(20, 171, 15)]
        p.sheet([[(x, s * .34, z), (x, s * .60, z), (.48 + (x - .48) * .95, s * .612, .32 + (z - .32) * .95)] for x, z in r], Y, .010)
        p.box(-.20, .06, min(s * .52, s * .66), max(s * .52, s * .66), .225, .245, IRON, .004)
        for i in range(4):
            p.box(-.18 + i * .065, -.165 + i * .065, min(s * .53, s * .65), max(s * .53, s * .65), .245, .251, IRON, 0)
        p.run((-.62, s * .53, .60), (-.625, s * .53, .42), .05)
        p.run((-.36, s * .53, .60), (-.36, s * .53, .44), .02)
    # hydraulics: three levers, block with hoses up the mast; pedals, extinguisher at the post
    for i, c_ in enumerate((RED, YELLOW, BLACK)):
        p.tube([(.50, -.20 - i * .07, 1.0), (.40, -.20 - i * .07, 1.20)], .008, STEEL, 6)
        p.ball((.40, -.20 - i * .07, 1.205), .020, c_, seg=8)
    for y in (-.10, .10):
        p.tube(bend([(.62, y, .60), (.78, y, .55), (.80, y * .8, 1.10), (.83, y * .8, 1.95), (.90, y * .8, 2.08)], .10, 4), .013, RUBBER, 6)
        p.lathe([(.020, -.02), (.020, .02)], BRASS, (.64, y, .597), ALONG_X, 6)
    for y in (.10, .22):
        p.hull([(.36, y - .035, .42), (.38, y - .035, .42), (.38, y + .035, .42), (.36, y + .035, .42), (.42, y - .035, .50), (.44, y - .035, .50), (.44, y + .035, .50), (.42, y + .035, .50)], RUBBER, .004)
    p.lathe([(.045, 0), (.050, .01), (.050, .26), (.02, .30), (.02, .34), (0, .34)], RED, (.52, .535, 1.10), ALONG_Z, 14)
    for z in (1.16, 1.30):                                                                      # clamps on the post
        p.lathe([(.054, -.010), (.054, .010)], BLACK, (.52, .535, z), ALONG_Z, 14)
        p.box(.50, .54, .47, .52, z - .010, z + .010, BLACK, 0)
    p.decal((.661, .16, .90), (0, 1, 0), (0, 0, 1), .30, .10, "data", off=.003)
    p.decal((.419, 0, .86), (0, -1, 0), (0, 0, 1), .40, .15, "dash")
    p.decal((-1.281, 0, .72), (0, -1, 0), (0, 0, 1), .84, .14, "stripe", off=.012)
    for s in (1, -1):
        p.decal((-.47, s * .523, .46), (-s, 0, 0), (0, 0, 1), .44, .11, "lift", off=.004)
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
    p.lathe([(.10, 0), (.15, .03), (.15, .55), (.10, .58)], L((.42, .41, .37), .36, chip=.5), (-1.10, -.30, 1.24), RZ(0) , 24)      # gas bottle
    p.lathe([(.03, 0), (.03, .05), (.045, .06), (.045, .09), (.02, .10), (0, .10)], BRASS, (-1.10, .28, 1.24), sides=10)
    p.lathe([(.095, 0), (.10, .02), (.10, .12), (.090, .12), (.088, .02)], L((.42, .41, .37), .36, chip=.5), (-1.10, .27, 1.24), sides=18, caps=False)
    p.tube(bend([(-1.10, .35, 1.24), (-1.10, .43, 1.24), (-.98, .44, 1.08), (-.90, .40, .98)], .06, 3), .012, RUBBER, 6)
    for y in (-.17, .13):
        p.lathe([(.152, -.018), (.157, -.016), (.157, .016), (.152, .018)], IRON, (-1.10, y, 1.24), sides=24)
        p.box(-1.22, -.98, y - .03, y + .03, 1.085, 1.13, BLACK, .006)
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
        sack(p, (1.18 - (i // 3) * .42, -.70 + (i % 3) * .70, 1.045), 90 + g.uniform(-9, 9), 1.0, g.uniform(.82, 1.12), i)
    for i in range(5):
        sack(p, (1.02 - (i // 2) * .40, -.38 + (i % 2) * .74, 1.225), 90 + g.uniform(-16, 16), .98, g.uniform(.82, 1.12), i + 20)
    crate(p, T((-1.05, .45, .965)) @ RZ(4), .80, .90, .60)
    crate(p, T((-1.10, -.52, .965)) @ RZ(-3), .85, .80, .42, "wood")
    for i in range(16):
        p.ball((-1.42 + (i % 4) * .20 + g.uniform(-.02, .02), -.82 + (i // 4) * .19, 1.40 + g.uniform(-.01, .03)), .092, L((.55, .20, .02), .6, chip=0), seg=12)


def drape(p):
    """a tarpaulin that Blender lets fall over the shape of a racing seat; returns the height of the cloth"""
    import bpy
    from mathutils.bvhtree import BVHTree
    sc, made = bpy.context.scene, []

    def solid(c, s, rot=None, r=.05):
        bpy.ops.mesh.primitive_cube_add(size=1, location=c)
        o = bpy.context.object
        o.scale = s
        if rot:
            o.rotation_euler = rot.to_euler()
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments = r, 2
        o.modifiers.new("c", "COLLISION")
        o.collision.thickness_outer, o.collision.cloth_friction = .02, 6
        made.append(o)
    solid((0, 0, .80), (5.36, 2.26, .24), r=.01)                                                # floor of the trailer
    solid((.35, 0, 1.45), (1.35, 1.05, .50), RY(-6), .10)                                        # seat
    for s in (1, -1):
        solid((.35, s * .52, 1.68), (1.25, .16, .52), RY(-6), .07)                                # its sides
        solid((-.62, s * .46, 2.35), (.34, .16, 1.10), RY(-12), .07)
    solid((-.62, 0, 2.20), (.24, .95, 1.50), RY(-12), .08)                                       # back
    solid((-.80, 0, 3.08), (.24, .46, .40), RY(-12), .09)                                        # head rest
    solid((1.62, 0, 1.38), (.20, .72, .80), RY(-28), .06)                                        # pedals
    solid((.98, 0, 2.02), (.12, .46, .40), RY(-30), .06)                                         # wheel
    nx, ny = 84, 58
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=nx, y_subdivisions=ny, size=1, location=(-.45, 0, 3.45))
    c = bpy.context.object
    c.scale = (6.8, 4.6, 1)
    bpy.ops.object.transform_apply(location=True, scale=True)
    for v in c.data.vertices:
        v.co.z += .03 * K.noise.noise(v.co * 1.3)
    m = c.modifiers.new("cloth", "CLOTH")
    t = m.settings
    t.quality, t.mass, t.air_damping = 5, .9, 1.5
    t.tension_stiffness = t.compression_stiffness = 25
    t.shear_stiffness, t.bending_stiffness = 12, 1.2
    m.collision_settings.collision_quality, m.collision_settings.distance_min, m.collision_settings.friction = 2, .02, 6
    m.collision_settings.use_self_collision, m.collision_settings.self_distance_min = True, .035
    end = 150
    m.point_cache.frame_start, m.point_cache.frame_end = 1, end
    sc.frame_start, sc.frame_end = 1, end
    import time
    t0 = time.time()
    for f in range(1, end + 1):
        sc.frame_set(f)
        if f % 30 == 0:
            print("PART cloth frame", f, round(time.time() - t0), "s", flush=True)
    ev = c.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    V = [ev.matrix_world @ v.co for v in me.vertices]
    F = [list(q.vertices) for q in me.polygons]
    ev.to_mesh_clear()
    print("PART cloth", [round(min(v[i] for v in V), 2) for i in range(3)], [round(max(v[i] for v in V), 2) for i in range(3)])
    nu = nx + 1                                                                                  # sheets end low on both sides, never pulled up into a corner
    if len(V) == nu * (ny + 1):
        for i in range(nu):
            for step in (1, -1):
                col = [(j if step > 0 else ny - j) * nu + i for j in range(7)]
                e = V[col[0]].copy()
                if -2.55 < e.x < 2.25:
                    d = Vector((0, math.copysign(1.215, e.y) - e.y, min(0, .775 - e.z)))
                    for j, k in enumerate(col):
                        V[k] += d * (1 - j / 7) ** 1.5
    else:
        print("PART cloth: other number of points", len(V), nu * (ny + 1))
    keep = [(max(-2.62, min(2.32, v.x)), max(-1.21, min(1.21, v.y)), max(.72, v.z)) for v in V]
    bm = K.bmesh.new()
    vs = [bm.verts.new(q) for q in keep]
    for f in F:
        bm.faces.new([vs[k] for k in f])
    for _ in range(3):                                                                           # creases as narrow as the mesh
        K.bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in bm.verts:                                                                           # clear of the edge of the trailer
        if abs(v.co.y) > 1.02 and v.co.z < .99:
            if abs(v.co.y) < 1.17 and v.co.z > .90:
                v.co.z = .985
            else:
                v.co.y = math.copysign(1.215, v.co.y)
    K.bmesh.ops.dissolve_degenerate(bm, dist=1e-3, edges=bm.edges[:])
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0:
        K.bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    for _ in range(2):                                                                           # the hem runs evenly
        b_ = [(v, sum((e.other_vert(v).co for e in v.link_edges if e.is_boundary), Vector()) / 2) for v in bm.verts if v.is_boundary and sum(e.is_boundary for e in v.link_edges) == 2]
        for v, q in b_:
            v.co = v.co.lerp(q, .5)
    me = bpy.data.meshes.new("fine")                                                             # finer, then fewer triangles where it is flat
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("fine", me)
    bpy.context.collection.objects.link(o)
    o.modifiers.new("s", "SUBSURF").levels = 1
    q = o.modifiers.new("d", "DECIMATE")
    q.ratio = .52
    bpy.context.view_layer.update()
    bm = K.bmesh.new()
    bm.from_mesh(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
    bpy.data.objects.remove(o, do_unlink=True)
    for v in bm.verts:                                                                           # smoothing cut the corner over the edge board
        if .72 < v.co.z < .965 and 1.0 < abs(v.co.y) < 1.20:
            if abs(v.co.y) > 1.10:
                v.co.y = math.copysign(1.205, v.co.y)
            else:
                v.co.z = .965
    bm.normal_update()
    print("PART cloth faces", len(bm.faces))
    tree = BVHTree.FromBMesh(bm)

    def lay(x, y):
        h = tree.ray_cast(Vector((x, y, 6)), Vector((0, 0, -1)))
        return h[0]
    for y in (-.62, .58):                                                                        # seams along the sheet
        for d in (-.018, .018):
            q = [lay(-2.45 + i * .06, y + d) for i in range(78)]
            p.line([v for v in q if v], .008, "weld")
    # hem all round, eyelets of brass
    rim = [e for e in bm.edges if e.is_boundary]
    loop = [rim[0].verts[0], rim[0].verts[1]]
    while loop[-1] is not loop[0]:
        nx = [e.other_vert(loop[-1]) for e in loop[-1].link_edges if e.is_boundary and e.other_vert(loop[-1]) is not loop[-2]]
        if not nx:
            break
        loop.append(nx[0])
    cl = CANVAS_G.but(colour=(.060, .072, .036))
    p.tube([v.co.copy() for v in loop[:-1]], .013, cl, 6, closed=True, flat=.6)
    for v in loop[2:-2:11]:
        inn = [e.other_vert(v).co - v.co for e in v.link_edges if not e.is_boundary]
        if inn and v.normal.length > .5:
            q = v.co + sum(inn, Vector()).normalized() * .055
            hit = tree.find_nearest(q)
            p.lathe([(.030, 0), (.028, .007), (.016, .007)], BRASS, hit[0] + hit[1] * .002, hit[1].to_track_quat("Y", "Z").to_matrix().to_4x4(), 10)
    p.add(bm, CANVAS_G.but(colour=(.085, .100, .052)), recalc=False)
    for o in (*made, c):
        bpy.data.objects.remove(o, do_unlink=True)
    sc.frame_set(1)

    def top(x, y):
        h = tree.ray_cast(Vector((x, y, 6)), Vector((0, 0, -1)))[0]
        return h.z if h else .93
    return top


def sack(p, c, yaw, s=1.0, tone=1.0, seed=0, look=(.29, .23, .14)):
    """filled sack: flat below, bulging, tied ears and a seam along the end"""
    was, p.m = p.m, p.m @ T(c) @ RZ(yaw)
    q = L(tuple(v * tone for v in look), .95, chip=0, mat="M_FortCanvas")
    rows = []
    for i in range(13):
        t = -1 + 2 * i / 12
        e = max(.0, 1 - abs(t) ** 3.4)
        w, h = .19 * s * (.42 + .58 * e ** .5), .125 * s * (.16 + .84 * e ** .6)
        r = []
        for k in range(16):
            a = 2 * math.pi * k / 16
            ca, sa = math.cos(a), math.sin(a)
            n = K.noise.noise(Vector((t * 3 + seed, ca * 1.6, sa * 1.6 + seed * 3)))
            z = h * math.copysign(abs(sa) ** .8, sa) * (1 + .16 * n)
            r.append((.33 * s * t, w * math.copysign(abs(ca) ** .8, ca) * (1 + .12 * n), max(z, -.075 * s)))
        rows.append(r)
    p.loft(rows, q)
    for e in (1, -1):
        p.tube([(e * .335 * s, -.10 * s, .0), (e * .345 * s, 0, .004), (e * .335 * s, .10 * s, .0)], .010, ROPE, 5)
        for y in (-.10, .10):
            p.hull([(e * .31 * s, y * s - .02, -.015), (e * .39 * s, y * s - .035, -.012), (e * .39 * s, y * s + .035, -.012), (e * .31 * s, y * s + .02, -.015),
                    (e * .31 * s, y * s - .02, .015), (e * .39 * s, y * s - .035, .008), (e * .39 * s, y * s + .035, .008), (e * .31 * s, y * s + .02, .015)], q, .006)
    p.m = was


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

    top = drape(p)
    for x in (-1.62, -.02, 1.20):                                                              # ropes over it, taut: close enough together that none cuts through a fold
        n = 114
        ys = [-1.14 + 2.28 * j / n for j in range(n + 1)]
        h = [max(top(x + d, y + e) for d in (-.02, 0, .02) for e in (-.012, 0, .012)) for y in ys]
        for k in range(7):                                                                    # taut over folds, but it lies on the cloth in the hollows
            for j in range(1, n):
                h[j] = max(h[j], (h[j - 1] + h[j + 1]) / 2)
        lift = [.006 * min(3, math.hypot(1, (h[min(j + 1, n)] - h[max(j - 1, 0)]) / (ys[min(j + 1, n)] - ys[max(j - 1, 0)]))) for j in range(n + 1)]      # half the rope, square to the slope
        pts = [Vector((x, y, z + l)) for y, z, l in zip(ys, h, lift)]
        keep = [pts[0]]                                                                         # only the bends
        for a, b in zip(pts[1:], pts[2:]):
            if (b - a).angle(a - keep[-1]) > .05 or (a - keep[-1]).length > .25:
                keep.append(a)
        pts = [tuple(q) for q in keep + [pts[-1]]]
        p.tube([*bend([(x, -1.08, .74), (x, -1.235, .80), (x, -1.228, .985), pts[0]], .10, 4), *pts[1:-1], *bend([pts[-1], (x, 1.228, .985), (x, 1.235, .80), (x, 1.08, .74)], .10, 4)], .014, ROPE, 6)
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
        p.decal((.25, s * .716, .86), (-s, 0, 0), (0, 0, 1), .50, .125, "n533", off=.003)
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
