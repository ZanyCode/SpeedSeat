"""Paints and parts that several vehicles share (y to the left)."""
import math
import random

from mathutils import Vector

import fort_vehicle_kit as K
from fort_vehicle_kit import ALONG_X, ALONG_Z, ATLASL, RX, RY, RZ, T, Look, bend, rrect

L = Look
OLIVE = L((.105, .108, .050), .78)
OLIVE_IN = OLIVE.but(chip=.5)                                   # painted, no patches of ochre
DARK = L((.050, .054, .032), .75, chip=.5)                      # shaded olive: frames, hollow places
BLACK = L((.022, .022, .021), .55, chip=.45)
RUBBER = L((.026, .025, .024), .88, chip=0)
STEEL = L((.42, .41, .39), .42, .95, chip=0)
IRON = L((.16, .15, .14), .60, .75, chip=0)
RUST = L((.13, .062, .034), .92, chip=0)
GAP = L((.006, .006, .006), .95, chip=0)
CANVAS = L((.205, .175, .105), .95, chip=0, mat="M_FortCanvas")
CANVAS_G = L((.105, .105, .058), .95, chip=0, mat="M_FortCanvas")
SEATC = L((.095, .070, .042), .85, chip=0, mat="M_FortCanvas")
ROPE = L((.34, .27, .17), .95, chip=0)
GLASS = L((.02, .028, .024), .05, chip=0, mat="M_FortGlass")
PANE = L((.012, .017, .017), .06, chip=0)                       # dark window that one cannot look through
CREAM = L((.50, .46, .36), .7, chip=.5)
RED = L((.36, .040, .022), .6, chip=.5)
YELLOW = L((.47, .27, .035), .65, chip=1)
WOODC = L((.23, .175, .115), .9, chip=0)
BRASS = L((.45, .32, .12), .4, .9, chip=0)


def wheel(p, c, R, W, rim, rl=OLIVE_IN, lugs=24, side=1, bolts=8, sides=28, yaw=0.0):
    """tyre with lugs, dished rim, hub; rim looks to side * y"""
    was = p.m
    p.m = was @ T(c) @ RZ(yaw) @ (RZ(180) if side < 0 else K.Matrix())
    b = .945 * R
    prof = [(rim, W * .33), (rim * 1.04, W * .42), (rim * 1.10, W * .45), (R * .80, W * .525), (R * .87, W * .53), (R * .92, W * .50), (b, W * .42), (b, -W * .42), (R * .92, -W * .50), (R * .80, -W * .525), (rim * 1.06, -W * .44), (rim, -W * .33)]
    p.lathe(prof, RUBBER, sides=sides)
    for i in range(lugs):
        for s in (1, -1):
            a0 = 2 * math.pi * (i + (.25 if s < 0 else -.25)) / lugs
            q = []
            for r, y, da in ((b - .01, .02, .10), (b - .01, .02, .52), (b - .01, W * .46, .82), (R * .90, W * .515, .84), (R * .90, W * .515, .42), (b - .01, W * .46, .40)):
                pass
            w = 2 * math.pi / lugs
            low = [(.02 * W, .00, b - .02), (.02 * W, .40, b - .02), (W * .50, .78, R * .87), (W * .50, .34, R * .87)]
            top = [(.03 * W, .03, R), (.03 * W, .37, R), (W * .455, .74, R * .992), (W * .455, .38, R * .992)]
            pts = [(rr * math.cos(a0 + w * a), s * y, rr * math.sin(a0 + w * a)) for y, a, rr in low + top]
            p.hull(pts, RUBBER, 0)
    r = rim
    p.lathe([(r * 1.04, W * .36), (r * 1.05, W * .43), (r * .99, W * .44), (r * .94, W * .37), (r * .90, W * .10), (r * .60, W * .02), (r * .54, W * .06), (r * .50, W * .22), (r * .34, W * .26), (r * .30, W * .40), (r * .22, W * .44), (0, W * .45)], rl, sides=sides - 6)
    p.lathe([(r * .98, -W * .30), (r * .9, -W * .1), (r * .3, -W * .05), (0, -W * .05)], DARK, sides=16)
    p.bolts([(r * .43 * math.cos(2 * math.pi * i / bolts), W * .24, r * .43 * math.sin(2 * math.pi * i / bolts)) for i in range(bolts)], (0, 1, 0), IRON, .013 * R / .56, .016)
    for i in range(6):
        a = 2 * math.pi * (i + .5) / 6
        p.lathe([(r * .115, 0), (r * .105, .003), (0, .003)], GAP, (r * .75 * math.cos(a), W * .062, r * .75 * math.sin(a)), sides=8)
    p.m = was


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


def seat(p, x, y, z, w=.46, look=SEATC, frame_=DARK, back=.55):
    """cushion with its front edge at x, back leaning"""
    p.box(x - .46, x, y - w / 2, y + w / 2, z - .10, z, look, .035, seg=2)
    p.cbox((x - .50, y, z + back / 2 - .02), (.09, w * .96, back), look, .035, RY(-11), seg=2)
    p.box(x - .44, x - .04, y - w / 2 + .03, y + w / 2 - .03, z - .22, z - .10, frame_, .006)


def steering(p, at, r=.21, tilt=62, look=BLACK, column=.5):
    m = T(at) @ RY(-(90 - tilt)) @ K.Matrix()
    was, p.m = p.m, p.m @ m
    p.tube([(r * math.cos(2 * math.pi * i / 18), r * math.sin(2 * math.pi * i / 18), 0) for i in range(18)], .013, look, 6, closed=True)
    for i in range(3):
        a = 2 * math.pi * i / 3 + math.pi / 2
        p.tube([(0, 0, -.02), (r * math.cos(a), r * math.sin(a), 0)], .010, look, 5)
    p.lathe([(.04, 0), (.035, .03), (0, .035)], look, (0, 0, -.02), ALONG_Z, 10)
    p.tube([(0, 0, -.02), (0, 0, -column)], .022, look, 8)
    p.m = was


def mirror_arm(p, foot, out, h=.34, w=.17, look=BLACK):
    f, o = Vector(foot), Vector(out)
    e = f + o
    p.tube(bend([f, (e.x, e.y, f.z), (e.x, e.y, f.z + .30)], .05, 3), .010, look, 6)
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
