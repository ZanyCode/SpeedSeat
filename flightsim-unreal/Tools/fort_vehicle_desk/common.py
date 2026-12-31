"""Paints and parts that several vehicles share (y to the left)."""
import math
import random

from mathutils import Vector

import fort_vehicle_kit as K
from fort_vehicle_kit import ALONG_X, ALONG_Z, ATLASL, RX, RY, RZ, T, Look, bend, rrect

L = Look
OLIVE = L((.105, .108, .050), .38)
OLIVE_IN = OLIVE.but(chip=.5)                                   # painted, no patches of ochre
DARK = L((.058, .062, .038), .62, chip=.5)                      # shaded olive: frames, hollow places
BLACK = L((.022, .022, .021), .30, chip=.45)
RUBBER = L((.024, .023, .022), .90, chip=0)
STEEL = L((.46, .45, .43), .30, .97, chip=0)
IRON = L((.20, .19, .18), .46, .85, chip=0)
RUST = L((.13, .062, .034), .92, chip=0)
GAP = L((.006, .006, .006), .95, chip=0)
CANVAS = L((.205, .175, .105), .95, chip=0, mat="M_FortCanvas")
CANVAS_G = L((.105, .105, .058), .95, chip=0, mat="M_FortCanvas")
SEATC = L((.110, .062, .034), .34, chip=0)                      # brown vinyl
SEATC.tidy = True
ROPE = L((.34, .27, .17), .95, chip=0)
GLASS = L((.02, .028, .024), .05, chip=0, mat="M_FortGlass")
PANE = L((.003, .006, .007), .05, chip=0, mat="M_FortPane")                       # dark window that one cannot look through
CREAM = L((.50, .46, .36), .45, chip=.5)
RED = L((.36, .040, .022), .42, chip=.5)
YELLOW = L((.47, .27, .035), .42, chip=1)
WOODC = L((.23, .175, .115), .9, chip=0)
BRASS = L((.45, .32, .12), .4, .9, chip=0)


def wheel(p, c, R, W, rim, rl=OLIVE_IN, lugs=24, side=1, bolts=8, sides=28, yaw=0.0, holes=None, slim=False):
    """tyre with round shoulders, raised rings, lettering and lugs; pressed disc with real hand holes, nuts, hub; it looks to side * y;
    slim: one of many that are part of a vehicle, saves where nobody looks (inner wall, bevel of the disc)"""
    was = p.m
    p.m = was @ T(c) @ RZ(yaw) @ (RZ(180) if side < 0 else K.Matrix())
    b, r = (.945 if lugs else 1.0) * R, rim
    sides = max(sides, 28)
    h = R - r                                                                                   # height of the side wall
    wall = [(.06, .44), (.14, .475), (.27, .505), (.285, .522), (.33, .524), (.345, .512), (.52, .528), (.66, .528), (.76, .508)]
    out = [(r, W * .33), (r, W * .40)] + [(r + h * a, W * y) for a, y in wall] + [(b - .028 * R, W * .465), (b, W * .40)]
    p.lathe(out + [(q, -y) for q, y in ([out[-1], out[-2], out[8], out[1]] if slim else out[::-1])], RUBBER, sides=sides, caps=False)
    for i in range(lugs):
        for s in (1, -1):
            a0 = 2 * math.pi * (i + (.25 if s < 0 else -.25)) / lugs
            w = 2 * math.pi / lugs
            low = [(.02 * W, .00, b - .02), (.02 * W, .40, b - .02), (W * .50, .78, R * .87), (W * .50, .34, R * .87)]
            top = [(.03 * W, .03, R), (.03 * W, .37, R), (W * .455, .74, R * .992), (W * .455, .38, R * .992)]
            pts = [(rr * math.cos(a0 + w * a), s * y, rr * math.sin(a0 + w * a)) for y, a, rr in low + top]
            p.hull(pts, RUBBER, 0)
    # rim: flange, lock ring, well
    p.lathe([(r * 1.03, W * .37), (r * 1.06, W * .42), (r * 1.05, W * .445), (r * 1.00, W * .445), (r * .985, W * .42), (r * .965, W * .42), (r * .955, W * .36), (r * .90, W * .30), (r * .885, W * .10), (r * .93, W * .05), (r * 1.0, W * .30)], rl, sides=sides, caps=False)
    # disc with hand holes, dark brake drum behind
    n = holes or (8 if R > .5 else 6 if R > .3 else 5)
    ring = lambda q: [(q * math.cos(2 * math.pi * i / sides), q * math.sin(2 * math.pi * i / sides)) for i in range(sides)]      # noqa: E731
    cut = []
    for i in range(n):
        a = 2 * math.pi * (i + .5) / n
        u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        cut.append([(r * (.725 * u[0] + .085 * math.cos(t) * u[0] + .125 * math.sin(t) * v[0]), r * (.725 * u[1] + .085 * math.cos(t) * u[1] + .125 * math.sin(t) * v[1])) for t in (2 * math.pi * k / 10 for k in range(10))])
    p.plate(ring(r * .905), "xz", W * .06, W * .06 + .012 * R / .56, rl, 0 if slim else .004 * R / .56, cut)
    p.lathe([(r * .93, -W * .32), (r * .86, -W * .10), (r * .80, -W * .02), (0, -W * .02)], BLACK.but(chip=0), sides=18)
    y0 = W * .06 + .012 * R / .56
    p.lathe([(r * .585, y0 - .003), (r * .56, y0 + W * .05), (r * .50, y0 + W * .09), (r * .335, y0 + W * .10), (r * .315, y0 + W * .20), (r * .29, y0 + W * .24), (r * .20, y0 + W * .26), (0, y0 + W * .27)], rl, sides=24)
    p.bolts([(r * .43 * math.cos(2 * math.pi * i / bolts), y0 + W * .092, r * .43 * math.sin(2 * math.pi * i / bolts)) for i in range(bolts)], (0, 1, 0), IRON, .0165 * R / .56, .026 * R / .56)
    if R > .3:
        p.bolts([(r * .245 * math.cos(2 * math.pi * (i + .5) / 6), y0 + W * .245, r * .245 * math.sin(2 * math.pi * (i + .5) / 6)) for i in range(6)], (0, 1, 0), IRON, .008 * R / .56, .010 * R / .56)
        p.tube([(r * .86, W * .10, 0), (r * .80, W * .20, .0)], .006, BRASS, 5)                       # valve
        for a in (90, 270):                                                                          # name moulded into the side
            def on(u, v, a=a):
                t = math.radians(a + (u - .5) * 88)
                q = r + h * (.40 + .28 * v)
                return q * math.cos(t), W * (.516 + .012 * min(1, v * 2)) + .004, q * math.sin(t)
            p.wrap(on, "tyre", 7, 2, ATLASL.but(colour=(.085, .083, .080), rough=.8))
    p.m = was


def wheel_far(p, R, W, rim, rl=OLIVE_IN, sides=22):
    """the wheel for the far distance steps: few faces, but round; a reduced one turns into an octagon because the lugs eat the triangles"""
    p.lathe([(rim, W * .40), (R * .80, W * .52), (R * .93, W * .50), (R * .99, W * .36), (R * .99, -W * .36), (R * .93, -W * .50), (R * .80, -W * .52), (rim, -W * .30)], RUBBER, sides=sides, caps=False)
    p.lathe([(rim * 1.04, W * .40), (rim * .95, W * .40), (rim * .88, W * .10), (rim * .58, W * .10), (rim * .50, W * .20), (rim * .30, W * .20), (rim * .26, W * .34), (0, W * .36)], rl, sides=14, caps=False)
    p.lathe([(rim * 1.01, -W * .30), (0, -W * .20)], BLACK.but(chip=0), sides=12, caps=False)


SEG7 = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def marks(p, at, z0, z1, step=.2, h=.10, look=None, first=0):
    """draught marks: numbers in stencil strokes and ticks up the side; at(u, z) = point of the skin u metres to the reader's right"""
    look = look or L((.62, .60, .52), .6, chip=0)
    pt = {"a": ((0, 1), (1, 1)), "b": ((1, 1), (1, .5)), "c": ((1, .5), (1, 0)), "d": ((0, 0), (1, 0)), "e": ((0, .5), (0, 0)), "f": ((0, 1), (0, .5)), "g": ((0, .5), (1, .5))}
    n, z = first, z0
    while z < z1:
        for i, c in enumerate(str(n)):
            for k in SEG7[c]:
                q = [at((i * .85 + .5 * x) * h, z + y * h) for x, y in pt[k]]
                p.paint([q[0].lerp(q[1], .06), q[0].lerp(q[1], .94)], h * .17, look)
        p.paint([at(-.9 * h, z), at(-.3 * h, z)], h * .16, look)
        n, z = n + 2, z + step


def loop(q, r=.05, n=3):
    """closed outline with round corners, for a closed tube"""
    q = [Vector(v) for v in q]
    m = (q[0] + q[-1]) / 2
    return bend([m, *q, m], r, n)[:-1]


def axle(p, x, z, half, r=.075, look=DARK):
    p.tube([(x, -half, z), (x, half, z)], r, look, 10)
    p.ball((x, 0, z), .21, look, (1, .95, 1), 12)
    p.lathe([(.235, -.03), (.235, .03)], look, (x, 0, z), sides=14)
    for s in (1, -1):
        p.lathe([(.19, -.06), (.19, .05)], IRON, (x, s * (half - .02), z), sides=14)


def springs(p, x, z, y, ln=1.1, leaves=5, look=IRON):
    """leaf spring, highest at the ends"""
    for s in (1, -1):
        for i in range(leaves):
            h = ln / 2 * (1 - .15 * i)
            pts = [(x + h * t, s * y, z - i * .014 + .09 * t * t * (h / (ln / 2)) ** 2) for t in (-1, -.5, 0, .5, 1)]
            for a, b in zip(pts, pts[1:]):
                p.hull([(a[0], a[1] - .035, a[2]), (b[0], b[1] - .035, b[2]), (b[0], b[1] + .035, b[2]), (a[0], a[1] + .035, a[2]),
                        (a[0], a[1] - .035, a[2] + .011), (b[0], b[1] - .035, b[2] + .011), (b[0], b[1] + .035, b[2] + .011), (a[0], a[1] + .035, a[2] + .011)], look, 0)
        p.box(x - .06, x + .06, s * y - .05, s * y + .05, z - .10, z + .03, DARK, .004)


def frame(p, x0, x1, y, z0, z1, cross, look=DARK, t=.05):
    """two rails with an open side and cross members"""
    for s in (1, -1):
        p.box(x0, x1, s * y - .008, s * y + .008, z0, z1, look, 0)
        for z in (z0, z1):
            p.box(x0, x1, min(s * y, s * (y - .07)), max(s * y, s * (y - .07)), z - .006, z + .006, look, 0)
    for x in cross:
        p.box(x - .04, x + .04, -y, y, z0 + .02, z1 - .02, look, .004)


def jerrycan(p, m, look=OLIVE_IN):
    was, p.m = p.m, p.m @ m
    p.box(-.085, .085, -.175, .175, 0, .42, look, .025, seg=2)
    for s in (1, -1):
        p.hull([(s * .086, -.13, .06), (s * .086, .13, .06), (s * .086, .13, .35), (s * .086, -.13, .35), (s * .094, -.10, .10), (s * .094, .10, .10), (s * .094, .10, .31), (s * .094, -.10, .31)], look, 0)
    for y in (-.045, 0, .045):
        p.tube(bend([(y, -.10, .42), (y, -.10, .465), (y, .06, .465), (y, .06, .42)], .02, 2), .010, look, 5)
    p.lathe([(.035, 0), (.035, .035), (0, .04)], look, (0, .13, .415), RX(70), 8)
    p.m = was


def crate(p, m, sx, sy, sz, key="crate", look=ATLASL, batten=(.20, .19, .105)):
    """wooden box: pictures of boards, real battens"""
    was, p.m = p.m, p.m @ m
    q = look.but(rough=.9)
    n = L(batten, .9, chip=0)
    p.decal((sx / 2, 0, sz / 2), (0, 1, 0), (0, 0, 1), sy, sz, "wood" if key == "wood" else key, q, 0)
    p.decal((-sx / 2, 0, sz / 2), (0, -1, 0), (0, 0, 1), sy, sz, "wood" if key == "wood" else key, q, 0)
    p.decal((0, sy / 2, sz / 2), (-1, 0, 0), (0, 0, 1), sx, sz, key, q, 0)
    p.decal((0, -sy / 2, sz / 2), (1, 0, 0), (0, 0, 1), sx, sz, key, q, 0)
    p.decal((0, 0, sz), (0, -1, 0), (1, 0, 0), sy, sx, "wood", q.but(colour=(.8, .86, .62) if key == "crate" else (1, 1, 1)), 0)
    for s in (1, -1):
        for t in (1, -1):
            p.box(s * sx / 2 - .012, s * sx / 2 + .012, t * sy / 2 - (.07 if t > 0 else 0), t * sy / 2 + (.07 if t < 0 else 0), 0, sz + .004, n, .003)
            p.box(s * sx / 2 - (.07 if s > 0 else 0), s * sx / 2 + (.07 if s < 0 else 0), t * sy / 2 - .012, t * sy / 2 + .012, 0, sz + .004, n, .003)
        p.box(s * sx / 2 - .05, s * sx / 2 + .014, -sy / 2, sy / 2, sz - .002, sz + .016, n, .003)
        p.tube(bend([(s * (sx / 2 + .012), -.09, sz * .55), (s * (sx / 2 + .03), -.09, sz * .47), (s * (sx / 2 + .03), .09, sz * .47), (s * (sx / 2 + .012), .09, sz * .55)], .03, 2), .012, ROPE, 5)
    p.m = was


def barrel(p, at, look=OLIVE_IN, lying=0, r=.29, h=.88):
    rot = ALONG_Z if not lying else RZ(90 if lying == 2 else 0)
    p.lathe([(r * .93, .015), (r * .97, 0), (r, .0), (r, .03), (r * .985, .04), (r * .985, h * .31), (r * 1.03, h * .33), (r * .985, h * .35), (r * .985, h * .64), (r * 1.03, h * .66), (r * .985, h * .68), (r * .985, h - .04), (r, h - .03), (r, h), (r * .97, h), (r * .95, h - .02), (0, h - .02)], look, at, rot, 18)
    p.lathe([(.035, 0), (.035, .02), (0, .022)], IRON, Vector(at) + (rot @ Vector((r * .6, h - .02, 0))), rot, 6)


def cloth(p, rows, look=CANVAS, thick=.006, **k):
    p.sheet(rows, look, thick, **k)


def rolls(p, m, w, d, t, n, look, fine=6):
    """upholstery: n stitched rolls side by side with piping round the rim; d along x, w along y, t thick, middle at m"""
    was, p.m = p.m, p.m @ m
    rows = []
    for i in range(fine * n + 1):
        v = i / (fine * n)
        e = min(1, 3.2 * min(v, 1 - v) * w / t)                                               # round at the two sides
        e = math.sqrt(max(0, 1 - (1 - e) ** 2))
        g = .80 + .20 * abs(math.sin(math.pi * n * v)) ** .55                                    # seams
        ring = []
        for k in range(18):
            a = 2 * math.pi * (k + .5) / 18
            c, s = math.copysign(abs(math.cos(a)) ** .38, math.cos(a)), math.copysign(abs(math.sin(a)) ** .50, math.sin(a))
            f = K.noise.noise(Vector((c * 2.2 + n, v * w * 9, m[0][3] + m[1][3] * 3))) * .10      # sat on for years
            ring.append((d / 2 * c * (.90 + .10 * e), -w / 2 + w * v, t / 2 * s * (g * (.35 + .65 * e) + (f if s > 0 else 0))))
        rows.append(ring)
    p.loft(rows, look)
    e = [(sx * (d / 2 - .006), sy * (w / 2 - .004), t * .05) for sx, sy in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
    p.tube(loop(e, .03, 2), .0075, look.but(colour=tuple(v * .55 for v in look.colour)), 5, closed=True)
    p.m = was


def seat(p, x, y, z, w=.46, look=SEATC, frame_=DARK, back=.55, fine=6):
    """padded seat with its front edge at x, back leaning"""
    rolls(p, T((x - .23, y, z - .05)) @ RY(-3), w, .46, .11, 4, look, fine)
    rolls(p, T((x - .50, y, z + back / 2 - .02)) @ RY(-11) @ RY(90), w * .96, back, .10, 4, look, fine)
    p.cbox((x - .56, y, z + back / 2 - .02), (.012, w * .90, back * .92), frame_, .004, RY(-11))
    p.box(x - .44, x - .04, y - w / 2 + .03, y + w / 2 - .03, z - .22, z - .10, frame_, .006)


def steering(p, at, r=.21, tilt=62, look=BLACK, column=.5):
    m = T(at) @ RY(-(90 - tilt)) @ K.Matrix()
    was, p.m = p.m, p.m @ m
    p.tube([(r * math.cos(2 * math.pi * i / 36), r * math.sin(2 * math.pi * i / 36), 0) for i in range(36)], .013, look, 8, closed=True)
    for i in range(3):
        a = 2 * math.pi * i / 3 + math.pi / 2
        p.tube([(0, 0, -.02), (r * math.cos(a), r * math.sin(a), 0)], .010, look, 5)
    p.lathe([(.04, 0), (.035, .03), (0, .035)], look, (0, 0, -.02), ALONG_Z, 10)
    p.tube([(0, 0, -.02), (0, 0, -column)], .022, look, 8)
    p.m = was


def gauges(p, c, w, h, look=BLACK):
    """rims, glasses and switches over the picture of a dash board seen from behind (looking forwards); c = its middle"""
    c = Vector(c)
    at = lambda u, v, d=0.0: c + Vector((-d, w * (.5 - u), h * (.5 - v)))      # noqa: E731
    for u, v, r in ((.166, .48, .128), (.391, .315, .066), (.547, .315, .066), (.391, .717, .066), (.547, .717, .066)):
        r *= w
        q = at(u, v)
        p.tube([(q.x - .006, q.y + r * math.cos(a), q.z + r * math.sin(a)) for a in (2 * math.pi * i / 20 for i in range(20))], .0045, look, 6, closed=True)
    for i in range(4):
        p.ball(at(.696 + i * .073, .29, .003), .0075, L(((.35, .02, .015), (.42, .22, .02), (.03, .22, .04), (.03, .08, .32))[i], .2, chip=0), seg=8)
        q = at(.696 + i * .073, .64)
        p.hull([(q.x, q.y - .005, q.z - .012), (q.x, q.y + .005, q.z - .012), (q.x, q.y + .005, q.z + .012), (q.x, q.y - .005, q.z + .012), (q.x - .004, q.y - .004, q.z - .010), (q.x - .004, q.y + .004, q.z - .010), (q.x - .013, q.y + .004, q.z + .010), (q.x - .013, q.y - .004, q.z + .010)], CREAM, 0)


def mirror_arm(p, foot, out, h=.34, w=.17, look=BLACK):
    f, o = Vector(foot), Vector(out)
    e = f + o
    f = f - Vector((.05, math.copysign(.05, o.y), 0))                                           # rooted in the frame of the door
    d = e - f                                                                                       # flat bars: a thin pipe is the first thing the distance steps drop, and the mirror hangs in the air
    p.cbox((f.x + d.x / 2, f.y + d.y / 2, f.z + .24), (math.hypot(d.x, d.y) + .02, .022, .030), look, 0, RZ(math.degrees(math.atan2(d.y, d.x))))
    p.cbox((e.x, e.y, f.z + .24), (.035, w, h), look, .012)
    p.cbox((e.x - .019, e.y, f.z + .24), (.003, w * .86, h * .90), L((.62, .64, .66), .06, 1, chip=0), 0)


def ammo(p, at, m=None, look=OLIVE_IN):
    was, p.m = p.m, p.m @ T(at) @ (m or K.Matrix())
    p.box(-.16, .16, -.09, .09, 0, .19, look, .006)
    p.box(-.165, .165, -.095, .095, .165, .195, look, .005)
    p.tube(bend([(-.06, 0, .195), (-.06, 0, .22), (.06, 0, .22), (.06, 0, .195)], .015, 2), .006, look, 5)
    p.m = was


def net(p, a, b, r, look=CANVAS_G, seed=1, straps=3):
    """rolled up camouflage net or tarpaulin from a to b with straps"""
    a, b = Vector(a), Vector(b)
    g = random.Random(seed)
    n = max(6, int((b - a).length / .12))
    side = (b - a).normalized()
    pts = [a.lerp(b, i / n) + Vector((g.uniform(-.012, .012), g.uniform(-.012, .012), g.uniform(-.014, .008))) for i in range(n + 1)]
    p.tube(pts, [r * g.uniform(.88, 1.10) * (.72 if i in (0, n) else 1) for i in range(n + 1)], look, 10, flat=.86)
    for i in range(straps):
        c = a.lerp(b, (i + .5) / straps)
        p.lathe([(r * 1.10, -.018), (r * 1.13, 0), (r * 1.10, .018)], L((.05, .045, .03), .9, chip=0), c, side.to_track_quat("Y", "Z").to_matrix().to_4x4(), 12)


def solid(bm, name="x"):
    """closed shape as an object, for hollow()"""
    import bpy
    me = bpy.data.meshes.new(name)
    K.bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def stack(rings):
    """closed shape from rings of the same number of points"""
    bm = K.bmesh.new()
    v = [[bm.verts.new(q) for q in r] for r in rings]
    n = len(rings[0])
    for a, b in zip(v, v[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(v[0][::-1])
    bm.faces.new(v[-1])
    return bm


def through(c, d):
    """cutter for a window: its four corners pushed out by d and in by d"""
    c = [Vector(q) for q in c]
    n = (c[1] - c[0]).cross(c[3] - c[0]).normalized() * d
    return stack([[q + n for q in c], [q - n for q in c]])


def hollow(body, cuts):
    """body minus rooms and openings, all of them closed shapes"""
    import bpy
    o, made = solid(body, "body"), [solid(c, "cut") for c in cuts]
    for q in made:
        m = o.modifiers.new("cut", "BOOLEAN")
        m.operation, m.solver, m.object = "DIFFERENCE", "EXACT", q
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = K.bmesh.new()
    bm.from_mesh(ev.to_mesh())
    ev.to_mesh_clear()
    for q in (o, *made):
        bpy.data.objects.remove(q, do_unlink=True)
    K.bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
    return bm


def pane(p, c, rim=.014, off=0.0, look=GLASS, rl=RUBBER):
    """clear pane between four corners, with its rubber"""
    c = [Vector(q) for q in c]
    n = (c[1] - c[0]).cross(c[3] - c[0]).normalized() * off
    p.panel([q + n for q in c], look, 0)
    p.tube([q + n for q in c], rim, rl, 5, closed=True)


def contact(p, spots):
    """soft shade on the ground: (x, y, half length, half width, how dark). Low settings have no shadow that fine, the wheels seemed to hang in the air"""
    for i, (x, y, a, b, k) in enumerate(spots):
        bm = K.bmesh.new()
        z = .012 + .004 * (i % 3)
        bm.faces.new([bm.verts.new(q) for q in ((x - a, y - b, z), (x + a, y - b, z), (x + a, y + b, z), (x - a, y + b, z))])
        p.add(bm, GLASS.but(colour=(0, 0, 0), chip=k), recalc=False, uv=lambda co, x=x, y=y, a=a, b=b: (102 + (co.x - x) / a, (co.y - y) / b))


def chock(p, x, y, s, look=YELLOW, w=.13):
    """wedge before a wheel, thick end towards s"""
    p.hull([(x, y - w, 0), (x + s * .24, y - w, 0), (x + s * .24, y + w, 0), (x, y + w, 0), (x + s * .20, y - w, .15), (x + s * .24, y - w, .15), (x + s * .24, y + w, .15), (x + s * .20, y + w, .15)], look, 0)
