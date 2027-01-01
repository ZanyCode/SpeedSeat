"""Boats for the beach: landing craft and rubber boats. Origin on the water line in the middle."""
import math

from mathutils import Vector

from kit import (BLACKP, DARK, GLASS, LAMP, LAMPR, NAVY, PANE, PLASTIC, RED, RUBBER, S, STEEL, TREAD, WHITE, WOOD, YELLOW, inset, model, rect, soften)
from vehicles_lorry import BRASS, INSIDE, LEATHER, ROPE, STICK, bucket, coil, duck, jerrycan, ladder, scuff, window

GUM = S("canvas", (.135, .145, .118), scale=.6, wear=0)                # rubberised cloth
GUMD = S("plastic", (.045, .048, .045), wear=0)
GUMO = S("canvas", (.60, .29, .040), scale=.6, wear=0)
COWL = S("plastic", (.56, .27, .035), wear=0)
HULL = S("paint", (.125, .165, .195))
ANTI = S("rust", (.26, .045, .03), wear=0)
DECK = S("tread", (.10, .125, .13), wear=.6)


GEL = S("plastic", (.40, .42, .39), wear=0)                            # moulded fibreglass
WEB = S("burlap", (.62, .24, .035), scale=.5, wear=0)                 # webbing of lashing straps


# ------------------------------------------------------------------ helpers, also for the trailers
def spline(P, k):
    """smooth line through points of any dimension, k steps from one to the next"""
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        for q in [j / k for j in range(k)]:
            out.append(tuple(.5 * (2 * f + (g - e) * q + (2 * e - 5 * f + 4 * g - h) * q * q + (3 * f - e - 3 * g + h) * q ** 3) for e, f, g, h in zip(a, b, c, d)))
    return out + [tuple(P[-1])]


def taut(P, a, b):
    """way of a strap from a over the points P (all in a plane) to b: counter-clockwise half of their convex hull"""
    Q = sorted({(round(p[0], 5), round(p[1], 5)) for p in [*P, a, b]})
    turn = lambda o, p, q: (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])      # noqa: E731
    half = []
    for S_ in (Q, Q[::-1]):
        h = []
        for p in S_:
            while len(h) > 1 and turn(h[-2], h[-1], p) <= 1e-7:
                h.pop()
            h.append(p)
        half += h[:-1]
    i = half.index((round(a[0], 5), round(a[1], 5)))
    half = half[i:] + half[:i]
    return half[:half.index((round(b[0], 5), round(b[1], 5))) + 1]


def webbing(t, pts, w, st=WEB, th=.007, axis=(1, 0, 0)):
    """flat strap along points, its width w along axis"""
    a, P, rings = Vector(axis).normalized(), [Vector(p) for p in pts], []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        n = d.cross(a).normalized() * th / 2
        rings.append([p + a * u * w / 2 + n * v for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    t.loft(rings, st, smooth=60)


def lash(t, x, P, a, b, w=.05, st=WEB):
    """strap across the load at x: P = outline of the load (y, z), a and b = its hooks; with a ratchet on the left side"""
    L = taut(P, a, b)
    webbing(t, [(x, *p) for p in L], w, st)
    for p, q in ((L[0], L[1]), (L[-1], L[-2])):
        d = Vector((0, q[0] - p[0], q[1] - p[1])).normalized()
        with t.on((x, *p), d, (1, 0, 0)):
            t.tube([(.03, 0, 0), (-.02, 0, 0), (-.045, 0, .012), (-.04, 0, .035)], .008, STEEL, 5)
            t.box(.015, .035, -w * .65, w * .65, -.008, .008, STEEL, e=0)
    p, q = (Vector((x, *v)) for v in L[:2])
    d = (q - p).normalized()
    with t.on(p + d * min(.16, (q - p).length * .5), d, (-1, 0, 0)):     # z is outwards
        for y in (-1, 1):
            t.box(-.07, .07, y * w * .62 - .003, y * w * .62 + .003, .0, .035, STEEL, e=0)
        t.rod((-.01, -w * .6, .018), (-.01, w * .6, .018), .014, STEEL, 8)
        t.box(-.06, .085, -w * .5, w * .5, .032, .042, DARK, e=0)


# ------------------------------------------------------------------ rubber boats
def outboard(t, tilt=0):
    """motor hung over the transom: origin on its upper edge, leg down to -0.95 m; tilt: swung up aft, in degrees"""
    t.box(-.035, .05, -.10, .10, .0, .035, DARK, e=.008)                 # clamp over the edge of the transom
    for y in (-.07, .07):
        t.prism([(.045, -.20), (.065, -.20), (.065, .03), (.045, .03)], y - .025, y + .025, DARK, e=.004)
        t.prism([(-.16, -.02), (-.04, -.22), (-.035, .03), (-.09, .09), (-.14, .07)], y - .012, y + .012, DARK, e=.004)
        t.rod((.05, y, -.14), (.10, y, -.14), .012, STEEL, 7)
        t.rod((.10, y - .03, -.14), (.10, y + .03, -.14), .008, STEEL, 5)
    t.rod((-.10, -.10, .045), (-.10, .10, .045), .018, STEEL, 9)
    nr = (28, 16, 10)[t.lod]
    with t.at(0, 0, 0, pitch=tilt):

        def ring(z, x0, x1, w):
            return [((x0 + x1) / 2 + (x1 - x0) / 2 * _p(math.cos(a), .8), w * _p(math.sin(a), .8), z) for a in [2 * math.pi * i / nr for i in range(nr)]]
        t.loft([ring(.08, -.42, .05, .12), ring(.11, -.46, .08, .15), ring(.27, -.47, .07, .155), ring(.285, -.46, .065, .148)], BLACKP, smooth=50)
        n0 = len(t.F)
        hood = [(.290, 1.02), (.300, 1.035), (.325, 1.03), (.328, 1.015), (.375, 1.00), (.378, 1.012), (.43, .97), (.47, .90), (.505, .78), (.53, .60), (.545, .38), (.55, .15)]
        full = lambda z, f, o=0.0: ring(z, -.20 - .27 * f - .05 * (z - .29) - o, -.20 + .27 * f - .36 * max(0, z - .33) - o, .157 * f)      # noqa: E731
        t.loft([full(*q) for q in hood[2:5]], BLACKP, smooth=50, caps=(False, False))      # black band with the name
        for q in (hood[:3], hood[4:]):
            t.loft([full(*v) for v in q], COWL, smooth=55, caps=(False, len(q) > 3))
        scuff(t, n0, .10)
        t.loft([ring(.282, -.476, .076, .161), ring(.294, -.476, .076, .161)], RUBBER, smooth=50)      # joint of the hood
        for i in range(3):                                            # air intake at its back
            t.box(-.474 + .003 * i * i, -.40, -.070, .070, .385 + .020 * i, .396 + .020 * i, GUMD, e=.003)
        t.tube([(.02, -.05, .44), (.045, -.05, .475), (.045, .05, .475), (.02, .05, .44)], .010, BLACKP, 6, bend=.02)
        for s in t.sides():                                           # air slots, catch of the hood
            for i in range(5 if t.lod == 0 else 0):
                t.box(-.40 + .040 * i, -.378 + .040 * i, .140, .162, .15, .23, GUMD, e=.003)
            t.box(-.09, -.03, .140, .166, .235, .285, STEEL, e=.005)
            t.box(-.08, -.04, .150, .170, .275, .325, STEEL, e=.005)
            t.decal("w_plopp", (-.20, .17, .352), (-1, 0, 0), (0, 0, 1), .34, bend=True)
            t.decal("n8", (-.20, .165, .438), (-1, 0, 0), (0, -.25, 1), .115, bend=True)
            t.decal("m_scuff", (-.27, .165, .45), (-1, 0, 0), (0, -.25, 1), .30, .12, bend=True)
            t.decal("run_oil", (-.10, .165, .20), (-1, 0, 0), (0, 0, 1), .14, .12, bend=True)
        t.loft([[(x, y, z) for x, y in ((a, 0), ((a + b) / 2, -w), (b, 0), ((a + b) / 2, w))] for z, a, b, w in ((-.80, -.33, -.12, .035), (-.30, -.34, -.10, .045), (.09, -.36, -.06, .07))], BLACKP, smooth=60)
        t.prism([(-.52, -.56), (-.10, -.56), (-.12, -.53), (-.50, -.53)], -.09, .09, BLACKP, e=.005)
        with t.at(-.22, 0, -.80):
            t.turn([(.02, -.24), (.050, -.20), (.055, -.05), (.040, .12), (0, .18)], BLACKP, 12, axis="x")
            t.prism([(-.10, .0), (.06, .0), (-.04, -.22), (-.10, -.20)], -.008, .008, BLACKP, e=.003)
            for i in range(3):                                        # propeller
                with t.at(-.26, 0, 0, roll=120 * i):
                    t.grid(lambda u, v: (.03 - .06 * u, -.075 * math.sin(math.pi * (.12 + .8 * v)) + .15 * u * math.sin(math.pi * (.12 + .8 * v)), .03 + .13 * v), 3, 4, BRASS, thick=.006)
            t.turn([(0, -.33), (.03, -.29), (.032, -.23)], BRASS, 10, axis="x")
        T_ = [(.06, .03, .12), (.30, .05, .17), (.55, .05, .18), (.68, .05, .18)] if not tilt else [(.06, .03, .12), (.13, .05, .17), (.15, .05, .42), (.15, .05, .55)]      # tiller, folded up
        t.tube(T_[:3], [.022, .018, .017], BLACKP, 8)
        t.rod(T_[2], T_[3], .022, RUBBER, 9)
        t.rod((.07, -.05, .21), (.10, -.05, .21), .025, RED, 8)


def _p(v, k):
    return math.copysign(abs(v) ** k, v)


def hose(y0, n=1):
    """line of the big tube, from the left stern around the bow: list of (x, y, z)"""
    L = [(-2.25, .70, .13), (-2.0, .70, .13), (-1.2, .71, .13), (-.3, .71, .135), (.5, .69, .15), (1.1, .62, .19), (1.55, .49, .25), (1.86, .30, .32), (1.99, .10, .36)]
    return L + [(x, -y, z) for x, y, z in reversed(L)]


RAD = [.07, .20, .235, .235, .235, .225, .21, .20, .195]


SEAMS = (2.2, 3, 4, 5, 6, 7.2)                                        # where the lengths of cloth are glued, in points of hose() from the stern


def bag_skin(t, straps):
    """the big tube in one skin: cloth puckers at the glued seams, creases on the inside of the bow, swells beside the straps (their x)"""
    P = [(*p, r) for p, r in zip(hose(0), RAD + RAD[::-1])]
    N, k = len(P) - 1, 40
    Q = spline(P, k)
    run = [0.0]
    for p, q in zip(Q, Q[1:]):
        run.append(run[-1] + math.dist(p[:3], q[:3]))
    L = run[-1]
    seams = [run[round(i * k)] for i in (*SEAMS, *[N - i for i in SEAMS])]
    x0 = [run[i] for i in range(1, len(Q)) for x in straps if (Q[i][0] - x) * (Q[i - 1][0] - x) <= 0]
    bow = (run[round(6.3 * k)], run[round(9.7 * k)])
    step = (.11, .22, .45)[t.lod]
    at = {round(L * i / round(L / step), 4) for i in range(round(L / step) + 1)}
    if t.lod == 0:
        m = round((bow[1] - bow[0]) / .024)
        at |= {round(bow[0] + (bow[1] - bow[0]) * i / m, 4) for i in range(m + 1)}
        at = {s for s in at if all(abs(s - q) > .10 for q in seams)} | {round(q + d, 4) for q in seams for d in (-.10, -.055, -.022, -.017, .017, .022, .055, .10)}
        at |= {round(q + d, 4) for q in x0 for d in (-.09, -.06, -.032, 0, .032, .06, .09)}
    elif t.lod == 1:
        at |= {round(q + d, 4) for q in seams for d in (-.02, .02)}
    at = sorted(at)
    n = (28, 16, 10)[t.lod]
    R, j = [], 0
    for s in at:
        while j < len(run) - 2 and run[j + 1] < s:
            j += 1
        f = (s - run[j]) / max(1e-9, run[j + 1] - run[j])
        p, r = Vector(Q[j][:3]).lerp(Vector(Q[j + 1][:3]), f), Q[j][3] + (Q[j + 1][3] - Q[j][3]) * f
        d = (Vector(Q[min(j + 2, len(Q) - 1)][:3]) - Vector(Q[max(j - 1, 0)][:3])).normalized()
        out = Vector((-d.y, d.x, 0)).normalized()                     # away from the middle of the boat
        up = d.cross(out)
        near, i = min((abs(s - q), i) for i, q in enumerate(seams))
        bend = max(0, min(1, (s - bow[0]) / .25, (bow[1] - s) / .25))
        ring = []
        for a in [2 * math.pi * v / n for v in range(n)]:
            q = r
            if t.lod == 0:
                q += .003 * math.sin(2 * a + s * 3.1) - .007 * math.exp(-(near / .045) ** 2) + .0045 * math.sin(9 * a + 2.1 * i + math.copysign(1, s - seams[i])) * math.exp(-near / .055) * (near > .018)
                q += .005 * (near < .018)                             # the strip itself
                inner = max(0, .30 - math.cos(a + .25)) / 1.3
                q += .012 * bend * inner ** 1.3 * math.sin(2 * math.pi * s / .125 + 1.6 * math.sin(3 * a) + 1.1 * math.sin(s * 9))
                for v in x0:
                    q += .011 * math.exp(-((abs(s - v) - .062) / .025) ** 2) - .004 * (abs(s - v) < .033)
            ring.append(p + (out * math.cos(a) + up * math.sin(a)) * q)
        R.append(ring)
    t.begin()
    for (s0, A), (s1, B) in zip(zip(at, R), zip(at[1:], R[1:])):
        m = (s0 + s1) / 2
        ochre = seams[4] < m < seams[10]
        st = GUMO if ochre else GUM
        glued = min(abs(m - q) for q in seams) < .019
        if glued and t.lod < 2:
            st = GUMO.dark(.62) if ochre else GUM.dark(.50)
        u = 1 / (.9 * st.scale)
        for i in range(n):
            e, a = (i + 1) % n, 2 * math.pi * (i + .5) / n
            rub = .02 + .12 * math.sin(a) + .09 * math.sin(m * 2.3) * math.cos(a) + .12 * glued      # rubbed on top, where people climb in
            t.poly([A[i], A[e], B[e], B[i]], st, uv=[(v * u, w * .22 * 2 * math.pi / n * u) for v, w in ((s0, i), (s0, i + 1), (s1, i + 1), (s1, i))], smooth=70, worn=max(0, rub))
    t.poly(R[0][::-1], GUM), t.poly(R[-1], GUM)
    t.end(True)
    pads = [(run[round(a * k)], run[round(b * k)]) for a, b in ((7.36, 7.88), (8.12, 8.64))]      # ribbed chafing pads where one climbs over the bow
    for p, q in pads if t.lod < 2 else ():
        idx = [i for i, s in enumerate(at) if p <= s <= q]
        lo, hi = round(n * .075), round(n * .39)

        def up(i, j):
            c = Vector(R[i][(j + n // 2) % n]).lerp(R[i][j], .5)
            v = (R[i][j] - c).normalized()
            return R[i][j] + v * (.001 if i in (idx[0], idx[-1]) or j in (lo, hi) else .0115 if i % 2 else .006)
        t.begin()
        for a, b in zip(idx, idx[1:]):
            for j in range(lo, hi):
                t.poly([up(a, j), up(a, j + 1), up(b, j + 1), up(b, j)], GUMD, uv=[(at[i], g * .05) for i, g in ((a, j), (a, j + 1), (b, j + 1), (b, j))], smooth=50, worn=.10)
        t.end(True)
    return Q[::10], [(Vector(Q[min(i + 1, len(Q) - 1)][:3]) - Vector(Q[max(i - 1, 0)][:3])).normalized() for i in range(0, len(Q), 10)]


def patch(t, x, side, a, w, h, st, yaw=0.0):
    """piece of cloth glued on the straight part of the tube; a = height round the tube in degrees"""
    c, q = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def fn(u, v):
        d, e = w * (u - .5), h * (v - .5)
        k = 1 - .16 * (2 * u - 1) ** 2 * (2 * v - 1) ** 2             # rounded corners
        d, e = (d * c - e * q) * k, (d * q + e * c) * k
        b, r = math.radians(a) + e / .24, .2435 + .0015 * math.sin(40 * u) * math.sin(31 * v)
        return (x - d * side, side * (.71 + r * math.cos(b)), .13 + r * math.sin(b))
    n0 = len(t.F)
    t.grid(fn, 8, 6, st, smooth=60, thick=.005)
    scuff(t, n0, .35)


def loose_rope(t, r=.15, d=.012):
    """painter thrown down in the bow: turns that lie across each other, one end over the boards"""
    P, turns = [], 4
    for i in range(turns * 9 + 1):
        a, k = 2 * math.pi * i / 9, i / 9
        q = r * (1 + .16 * math.sin(2.1 * k + 1) + .07 * math.sin(2 * a + 2.3 * k))
        P.append((q * math.cos(a) * 1.12 + .028 * math.sin(2.9 * k), q * math.sin(a) + .030 * math.cos(3.7 * k), d + .016 * k + .012 * math.sin(2 * a + 2.6 * k) + .010))
    x, y, z = P[-1]
    P += [(x + .01, y + .10, .045), (x - .09, y + .17, d + .006), (x - .24, y + .13, d), (x - .34, y + .20, d), (x - .47, y + .17, d)]
    P = spline(P, (3, 1, 1)[t.lod])
    t.tube(P, d, ROPE.but(scale=.35), 7)
    p, q = Vector(P[-1]), Vector(P[-2])
    t.rod(q, p + (p - q) * .6, d * 1.35, GUMD, 7)                     # whipped end


def inflatable(t, motor=True, console=False, tilt=52, straps=()):
    """4.5 m, grey-green tubes of rubberised cloth, ochre bow, wooden thwarts, grab line, patches"""
    Q, dirs = bag_skin(t, straps)
    k = 4
    strake = []                                                       # rubbing strake low around the whole boat
    for q, d in zip(Q[k:-k:(1, 2, 4)[t.lod]], dirs[k:-k:(1, 2, 4)[t.lod]]):
        n = Vector((-d.y, d.x, 0)).normalized() * q[3] * .91
        strake.append((q[0] + n.x, q[1] + n.y, q[2] - q[3] * .43))
    t.tube(strake, [.010] + [.027] * (len(strake) - 2) + [.010], GUMD, 7)
    for s in t.sides():
        H = []                                                        # grab line in bows between its patches
        for i, x in enumerate((-1.75, -1.15, -.55, .05, .65)):
            y, z = (.71 if x < .3 else .68), (.13 if x < .3 else .155)
            a = math.radians(52)
            H.append((x, y + .245 * math.cos(a), z + .245 * math.sin(a)))
            with t.on((x, y + .233 * math.cos(a), z + .233 * math.sin(a)), (-1, 0, 0), (0, -math.sin(a), math.cos(a))):
                t.turn([(.062, -.004), (.058, .006), (.0, .008)], GUMD, 14, caps=False)
                t.tube([(-.018, 0, .0), (-.018, 0, .018), (.018, 0, .018), (.018, 0, .0)], .005, STEEL, 4)
        L = []
        for a, b in zip(H[:-1], H[1:]):
            L += [a] + [(a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q + .075 * (4 * q * (1 - q)) ** .8, a[2] + (b[2] - a[2]) * q - .055 * (4 * q * (1 - q))) for q in [j / 10 for j in range(1, 10)]]
        t.tube(L + [H[-1]], .011, ROPE.but(scale=.4), 6)
        t.decal("w_plopp", (-.25, .96, .128), (-1, 0, 0), (0, 0, 1), 1.08, bend=True)
        t.decal("emblem", (.98, .92, .24), (-.95, .17, 0), (0, 0, 1), .22, bend=True)
        for x in (-1.25, .75):                                        # sand and salt along the lower side, marks of the quay
            t.decal("m_dreck", (x, .975, .02), (-1, 0, 0), (0, .25, 1), 1.9, .17, bend=True)
        t.decal("m_scuff", (-1.0, .96, .17), (-1, 0, 0), (0, 0, 1), .8, .20, bend=True)
        t.decal("m_scuff", (1.67, .72, .36), (-.80, .60, 0), (0, 0, 1), .55, .16, bend=True)
        # transom knees
        t.prism([(-1.80, -.05), (-1.45, -.05), (-1.74, .40), (-1.80, .40)], .36, .39, WOOD, e=.005)
    with t.at(1.99, 0, .36):
        t.turn([(.07, .170), (.07, .195), (.05, .203), (0, .203)], GUMD, 14, axis="x", caps=False)
        t.tube([(.17, -.05, .02), (.25, -.05, .03), (.25, .05, .03), (.17, .05, .02)], .010, STEEL, 6, bend=.03)
        t.tube(spline([(.24, 0, .03), (.262, .01, -.10), (.235, .05, -.20), (.16, .13, -.235), (.12, .25, -.15), (.03, .30, .06), (-.10, .24, .20), (-.24, .14, .17), (-.42, .08, -.04)], 5), .011, ROPE.but(scale=.4), 6)
    with t.at(1.30, -.02, .30):
        loose_rope(t)
    patch(t, .30, 1, 62, .19, .15, GUM.dark(.62), 8), patch(t, -1.02, -1, 30, .15, .15, GUMO, -14)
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
    for a in (35, -35):
        c, q = math.cos(math.radians(a)), math.sin(math.radians(a))

        def strip(u, v):
            x, y = .26 * (u - .5), .075 * (v - .5) * min(1, 9 * min(u, 1 - u) + .45)
            b = math.radians(6) + (x * q + y * c) / .235
            e = .241 + .004 * (a > 0)
            return (-1.43 + x * c - y * q, -.71 - e * math.cos(b), .13 + e * math.sin(b))
        t.grid(strip, 10, 3, S("plastic", (.62, .42, .28), wear=0), smooth=60, thick=.004)
    if motor:
        with t.at(-1.84, 0, .44):
            outboard(t, tilt)
    if console:
        pulpit(t)
    else:
        for x in (-.95, .30):
            t.box(x - .12, x + .12, -.53, .53, .30, .33, WOOD, e=.008, grain=(0, 1, 0))
            for s in t.sides():
                t.box(x - .05, x + .05, .44, .52, .16, .30, GUMD, e=.01)
    t.solid([(x, y, z) for x in (-2.2, .9) for y in (-.95, .95) for z in (-.17, .38)] + [(2.1, y, .4) for y in (-.3, .3)])


def pulpit(t):
    """steering stand with screen and instruments, jockey seat and a bow of pipe with lamps"""
    rr = lambda z, x0, x1, w, r=.07: [(x, y, z) for x, y in rect(x0, x1, -w, w, r, 3)]      # noqa: E731
    SHADE = S("glass", (.16, .22, .23), wear=0)
    with t.at(.05, 0, .045):
        n0 = len(t.F)
        t.loft([rr(*q) for q in ((0, -.20, .37, .30), (.025, -.20, .37, .30), (.035, -.16, .33, .26), (.44, -.123, .283, .26))], GEL, smooth=40)
        t.loft([rr(*q) for q in ((.452, -.121, .281, .26), (.52, -.12, .265, .26), (.79, -.18, .15, .28), (.83, -.17, .13, .27), (.845, -.14, .10, .24))], GEL, smooth=40)
        scuff(t, n0, lambda h: .35 if h < .11 else .05)
        t.loft([rr(*q) for q in ((.438, -.125, .285, .262), (.454, -.125, .285, .262))], GUMD, smooth=40)      # joint of the two mouldings
        t.loft([rr(*q) for q in ((.385, -.132, .292, .267), (.415, -.130, .289, .265))], COWL, smooth=40)
        with t.on((.305, 0, .225), (0, 1, 0), (-.05, 0, .42)):        # hatch in front with hinges, sign and what one must not press
            t.plate(rect(-.215, .215, -.185, .150, .045), .010, GUMD, e=.003, back=False)
            n0 = len(t.F)
            t.plate(rect(-.200, .200, -.170, .135, .04), .024, GEL, e=.007, back=False)
            scuff(t, n0, .08)
            t.bolts([(x, y) for x in (-.18, .18) for y in (-.15, -.02, .115)], .010)
            for x in (-.12, .12):
                t.rod((x - .035, .147, .018), (x + .035, .147, .018), .012, STEEL, 8)
                t.decal("run_rust", (x, .085, .0245), (1, 0, 0), (0, 1, 0), .06, .09)
            t.plate(rect(-.165, .165, -.055, .118, .015), .007, S("plastic", (.74, .46, .05), wear=0), e=.002, z=.024, back=False)
            t.decal("c_nicht", (0, .072, .0315), (1, 0, 0), (0, 1, 0), .165, .084)
            t.decal("c_druecken", (0, -.010, .0315), (1, 0, 0), (0, 1, 0), .30, .086)
            with t.at(0, -.110, .024):
                t.turn([(.050, 0), (.050, .010), (.036, .014), (.036, .020)], STEEL, 24, caps=False)
                t.turn([(.034, .014), (.044, .026), (.044, .034), (.034, .046), (.018, .052), (0, .053)], S("plastic", (.55, .02, .012), wear=0), 24, caps=False)
            for x in (-.15, .15):
                t.box(x - .018, x + .018, -.168, -.125, .022, .036, STEEL, e=.004)
        with t.on((.210, 0, .645), (0, 1, 0), (-.115, 0, .27)):       # slope: emblem, rail to hold on
            t.decal("emblem", (0, .0, .002), (1, 0, 0), (0, 1, 0), .22)
            t.decal("m_scuff", (-.02, -.09, .002), (1, 0, 0), (0, 1, 0), .44, .10)
            for s in (-1, 1):
                t.tube([(s * .20, -.10, -.01), (s * .20, -.10, .07), (s * .20, .11, .07), (s * .20, .11, -.01)], .011, STEEL, 7, bend=.03)
                for y in (-.10, .11):
                    with t.at(s * .20, y, 0):
                        t.turn([(.024, 0), (.022, .005), (.0, .006)], STEEL, 12, caps=False)
                    t.decal("run_rust", (s * .20, y - .055, .002), (1, 0, 0), (0, 1, 0), .045, .07)
        for s in t.sides():
            for i in range(5):
                t.box(-.05, .16, .255, .266, .10 + .045 * i, .118 + .045 * i, GUMD, e=.003)
            t.decal("m_nass", (.05, .27, .33), (-1, 0, 0), (0, 0, 1), .36, .12, bend=True)
        # screen: tinted, in a rubber edge, held by the bow of pipe
        P = [(.13, -.255), (.155, -.15), (.165, 0), (.155, .15), (.13, .255)]
        lo, hi = [(x, y, .835 - .25 * max(0, x - .13)) for x, y in P], [(x - .085, y * .90, 1.16) for x, y in P]
        t.grid(lambda u, v: tuple(a + (b - a) * v for a, b in zip(lo[round(u * 4)], hi[round(u * 4)])), 4, 1, SHADE, smooth=60) if t.lod == 0 else t.poly([lo[0], lo[4], hi[4], hi[0]], SHADE)
        t.tube([*lo, *hi[::-1]], .009, RUBBER, 6, closed=True)
        t.tube([(.06, -.262, .80), (.03, -.262, 1.19), (.03, .262, 1.19), (.06, .262, .80)], .013, STEEL, 8, bend=.10)
        for y in (-.235, .235):
            t.box(.030, .062, y - .012, y + .012, 1.10, 1.125, STEEL, e=.003)
        # binnacle: dials that look up at the driver, switches below
        BOARD = S("plastic", (.030, .031, .032), wear=0)
        t.prism(soften([(-.225, .815), (.055, .815), (.055, .975), (.020, 1.005), (-.035, .995), (-.225, .865)], [.01, .01, .03, .02, .02, .02]), -.235, .235, GUMD, e=.010)
        x = Vector((.195, 0, .135)).normalized()                       # along the slope, upwards
        with t.on(Vector((-.130, 0, .930)) + Vector((-x.z, 0, x.x)) * .001, (0, -1, 0), x):
            t.plate(rect(-.215, .215, -.095, .098, .02), .006, BOARD, e=.002, back=False)
            t.decal("gauges", (0, .018, .0062), (1, 0, 0), (0, 1, 0), .40, .20)
            for i in (-1, 0, 1):
                with t.at(i * .1335, .018, .006):
                    t.turn([(.057, 0), (.064, 0), (.064, .010), (.056, .012), (.055, .002)], STEEL, 24, caps=False)
            for i in range(6):
                with t.at(-.165 + .066 * i, -.072, .006):
                    t.turn([(.011, 0), (.011, .004), (.005, .005)], STEEL, 8, caps=False)
                    t.rod((0, 0, .003), (0, .008 * (-1) ** (i // 2), .024), .0045, STEEL, 6)
                    t.box(-.013, .013, .016, .024, 0, .0015, (RED, WHITE, WHITE, LAMPR, WHITE, YELLOW)[i], e=0)
        with t.on((-.155, .02, .62), (0, -1, 0), (.25, 0, 1)):         # wheel on its column
            t.rod((0, 0, -.03), (0, 0, .07), .028, BLACKP, 12)
            ring = [(math.cos(a), math.sin(a)) for a in [math.pi / 12 * i for i in range(24)]]
            t.tube([(.175 * c, .175 * s, .095) for c, s in ring], .015, LEATHER, 8, closed=True)
            for a in (.52, 2.62, 4.71):
                with t.at(0, 0, 0, yaw=math.degrees(a)):
                    t.prism([(.02, .070), (.168, .089), (.168, .096), (.02, .079)], -.016, .016, STEEL, e=.002)
            t.turn([(.045, .066), (.045, .082), (.030, .090), (0, .091)], BLACKP, 18, caps=False)
            t.turn([(.022, .088), (.020, .094), (0, .095)], RED, 14, caps=False)
        t.box(-.165, .02, -.335, -.268, .70, .83, BLACKP, e=.015)      # throttle on the right
        with t.at(-.07, -.335, .765, pitch=-28):
            t.turn([(.0, -.022), (.042, -.022), (.046, -.012), (.046, 0)], STEEL, 20, axis="y", caps=False)
            t.box(-.012, .012, -.020, -.006, 0, .17, STEEL, e=.004)
            t.rod((0, -.055, .175), (0, .030, .175), .021, RED, 12, e=.006)
        t.tube([(-.06, -.30, .71), (-.05, -.31, .52), (.05, -.29, .40), (.10, -.25, .36)], .010, RUBBER, 6, bend=.05)
    with t.at(-.78, 0, .045):                                         # seat one rides on
        n0 = len(t.F)
        t.loft([rr(*q) for q in ((0, -.45, .33, .20), (.02, -.45, .33, .20), (.03, -.42, .30, .17), (.38, -.39, .27, .15))], GEL, smooth=40)
        t.loft([rr(*q) for q in ((.395, -.41, .29, .17), (.45, -.41, .29, .17))], GEL, smooth=40)
        scuff(t, n0, lambda h: .35 if h < .11 else .06)
        t.loft([rr(*q) for q in ((.378, -.392, .272, .152), (.397, -.392, .272, .152))], GUMD, smooth=40)      # seal under the lid
        for x in (-.16, .04):                                         # hinges in front of the box
            t.box(.285, .300, x + .02, x + .10, .34, .44, STEEL, e=.003)
        for s in t.sides():                                           # catch and hinges of the lid, air slots, piping of the cushion
            t.box(-.10, -.02, .150, .172, .33, .43, STEEL, e=.005)
            for i in range(4):
                t.box(.06 + .035 * i, .078 + .035 * i, .155, .168, .10, .26, GUMD, e=.003)
            t.decal("run_rust", (-.06, .175, .27), (-1, 0, 0), (0, 0, 1), .09, .13, bend=True)
            t.decal("m_scuff", (-.20, .175, .16), (-1, 0, 0), (0, 0, 1), .36, .13, bend=True)
            t.tube([(-.38, .176, .545), (.27, .176, .545)], .007, GUMO, 5)
        for x0, x1 in ((-.42, -.19), (-.185, .045), (.05, .30)):      # cushion in three rolls
            t.box(x0, x1, -.18, .18, .45, .575, LEATHER, e=.040)
        for y in (-.09, .09):
            t.tube([(-.33, y, .43), (-.44, y, .47), (-.47, y, .80)], .012, STEEL, 7, bend=.06)
        for z in (.60, .725):
            t.box(-.47, -.40, -.17, .17, z, z + .12, LEATHER, e=.030)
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
    if t.lod == 2:                                                    # loose from the sides: the red must not spread up when it is thinned out
        under = [[(x, y * .995, z - .01) for x, y, z in r] for r in under]
    t.loft(under, ANTI, close=False, smooth=35)
    for s in t.sides():
        t.loft([[(q[0], cut(q, max(wl, q[2])), max(wl, q[2])), (q[0], cut(q, .7), .7), (q[0], q[5], q[3])] for q in St], HULL, close=False, smooth=35)
        q = St[-1]                                                    # front end of the hollow side
        t.poly([(q[0], WELL, -.02), (q[0], q[4], q[1]), (q[0], cut(q, q[2]), q[2]), (q[0], q[5], q[3]), (q[0], WELL, q[3])], HULL)
        for z, w in ((.78, .05), (TOP - .06, .055)):                  # rubbing strakes
            t.tube([(x, y + .01, z + (zt - TOP) * (z > 1)) for x, _, _, zt, _, y in St], w, RUBBER if z > 1 else HULL, 7)
        for x in (-4.6, -2.9, -1.2, .5, 2.2, 3.35):                    # upright pads between the strakes
            t.box(x - .07, x + .07, 2.17, 2.235, .30, .76, HULL, e=.015)
        for x in (-3.75, -2.05, -.35, 1.35):                           # weld seams of the plates, scuppers with what ran out of them
            t.box(x - .008, x + .008, 2.16, 2.199, .14, .74, HULL.dark(1.15), e=0)
            t.box(x - .008, x + .008, 2.18, 2.206, .84, 1.28, HULL.dark(1.15), e=0)
        for x in (-4.1, -.75, .95, 3.0):
            with t.on((x, 2.196, .90), (-1, 0, 0), (0, 0, 1)):
                t.plate(rect(-.13, .13, -.035, .035, .03), .012, HULL, e=.004, holes=[rect(-.10, .10, -.018, .018, .015)], back=False)
                t.box(-.10, .10, -.018, .018, -.002, .003, BLACKP, e=0)
            t.decal("m_nass", (x, 2.25, .62), (-1, 0, 0), (0, 0, 1), .34, .50, bend=True)
        for x in (-6.2, -3.3, 2.0, 4.9):                              # scum along the water line
            t.decal("m_dreck", (x, 2.25, .24), (-1, 0, 0), (0, 0, 1), 2.2, .24, bend=True)
        t.box(St[-1][0] - .02, St[-1][0] + .012, WELL + .02, 2.10, .30, TOP + .16, STEEL, e=.004)      # worn plate at the bow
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
            for i in range(4):
                t.decal("m_dreck", (1.25 + 2.3 * i, FLOOR + .20, .003), (1, 0, 0), (0, 1, 0), 2.2, .42)
                t.decal("m_nass", (1.0 + 2.28 * i, TOP - .42, .003), (1, 0, 0), (0, 1, 0), .50, .60)
            for i in range(0 if t.lod else 6):                         # rings and life line along the wall
                with t.at(.76 + 1.52 * i, 1.02, .05):
                    t.tube([(.05 * math.cos(a), .05 * math.sin(a) - .05, .012) for a in [math.pi / 4 * j for j in range(8)]], .009, STEEL, 4, closed=True)
            t.tube([(.76 + 1.52 * (i / 8), .97 - .10 * (1 - (2 * (i % 8) / 8 - 1) ** 2), .065) for i in range(41)], .012, ROPE, 5)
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
    for y in (-.78, .78):                                             # where the lorries rolled
        for x in (-.9, 1.6, 3.8) if t.lod < 2 else ():
            t.decal("grime", (x, y, FLOOR), (1, 0, 0), (0, 1, 0), 4.6, .30)
    for i in range(0 if t.lod else 6):
        for y in (-1.1, 1.1):
            with t.at(-2.6 + 1.5 * i, y, FLOOR):
                t.turn([(.07, 0), (.06, .012), (0, .014)], STEEL, 10, caps=False)
                t.tube([(.05 * math.cos(a), .05 * math.sin(a), .02) for a in [math.pi / 3 * i for i in range(6)]], .008, DARK, 3, closed=True)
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
            t.box(-1.45, 1.45, .16 + .205 * i, .20 + .205 * i, 0, .025, DARK, e=.006, skip="b")
        with t.at(0, 0, -.03):
            for x in (-1.62, -.83, -.02, .79, 1.58):                  # stiffeners on the outside
                t.box(x, x + .04, .05, L - .06, -.10, 0, HULL, e=.008)
            for y in (.06, .78, 1.50, L - .10):
                t.box(-1.62, 1.62, y, y + .04, -.085, 0, HULL, e=.008)
        t.box(-1.52, 1.52, .80, 1.46, -.150, -.125, YELLOW, e=.006)   # board across the stiffeners
        t.decal("w_ramp", (0, 1.13, -.1505), (-1, 0, 0), (0, 1, 0), 2.95, .62)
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
    t.tube([p(i / 16) for i in range(17)], .008, ROPE, 5)
    d = ((b[0] - a[0]), (b[1] - a[1]), 0)

    def cloth(rows, st, ph, nu=8, nv=7):
        """hangs in folds: rows = [(y, left, right)] from the line down"""
        def fn(u, v):
            k = v * (len(rows) - 1)
            i = min(int(k), len(rows) - 2)
            y, x0, x1 = (rows[i][j] + (rows[i + 1][j] - rows[i][j]) * (k - i) for j in range(3))
            x = x0 + (x1 - x0) * u
            return (x + .012 * math.sin(9 * v + ph), y - .020 * v * math.sin(u * 7 + ph) - .012 * (1 - v) * abs(math.sin(math.pi * 2 * u)), (.010 + .034 * v ** .7) * math.sin(x * 30 + ph + 1.8 * v) + .05 * v * v)
        t.grid(fn, nu, nv, st, smooth=75, thick=.004)
    for i, c in enumerate(((.55, .57, .58), (.50, .09, .07), (.56, .33, .05), (.13, .22, .30))):
        st = S("canvas", c, wear=0)
        with t.on(p((.16, .44, .64, .84)[i]), d, (.04, 0, 1)):
            if i == 0:                                                # shirt
                cloth([(.01, -.20, .20), (-.16, -.20, .20), (-.40, -.21, .20), (-.62, -.22, .22)], st, .4)
                for q in (-1, 1):
                    t.grid(lambda u, v: (q * (.19 + .19 * u), -.01 - .17 * u - .15 * v * (1 - .2 * u), .02 * math.sin(5 * v + 4 * u) + .02 * u), 4, 4, st, smooth=75, thick=.004)
            elif i == 1:                                              # shorts
                cloth([(.01, -.20, .20), (-.10, -.22, .22), (-.22, -.235, .235)], st, 1.0, 8, 4)
                for q in (-1, 1):
                    with t.at(0, -.215, .005):
                        cloth([(0, *sorted((q * .01, q * .235))), (-.10, *sorted((q * .03, q * .25))), (-.19, *sorted((q * .05, q * .27)))], st, 1.0 + q, 5, 3)
            elif i == 2:                                              # a single sock
                t.tube(spline([(0, .01, 0), (.0, -.12, .01), (0, -.26, .02), (.03, -.33, .03), (.12, -.37, .03)], 3), .036, st, 8)
                t.tube([(0, .012, 0), (0, -.035, .002)], .041, S("canvas", (.55, .55, .5), wear=0), 8)
            else:                                                     # towel
                cloth([(.01, -.25, .25), (-.30, -.24, .25), (-.60, -.25, .24)], st, 2.2, 10, 7)
                for y in (-.47, -.52):
                    t.grid(lambda u, v: (-.245 + .49 * u, y - .022 * v, (.010 + .034 * (-y / .6) ** .7) * math.sin((-.245 + .49 * u) * 30 + 2.2 - 1.8 * y / .6) + .05 * (y / .6) ** 2 + .009), 10, 1, S("canvas", (.6, .58, .5), wear=0), smooth=75)
            for x in (-.15, .15) if i != 2 else (0,):
                t.box(x - .009, x + .009, -.045, .040, -.014, .016, WOOD, e=.003)


def porthole(t, r=.15):
    """round window in the xy plane"""
    t.turn([(r + .035, 0), (r + .035, .014), (r + .01, .026), (r - .01, .026), (r - .012, .006)], BRASS, 22, caps=False)
    t.turn([(r - .010, .006), (0, .010)], PANE, 20, caps=False)
    t.bolts([((r + .020) * math.cos(a), (r + .020) * math.sin(a)) for a in [math.pi / 3 * i for i in range(6)]], .010, n=5, h=.026)


def crate(t, x, y, z, yaw=0):
    """wooden box of boards, 0.8 x 0.5 x 0.45"""
    with t.at(x, y, z, yaw=yaw):
        t.box(-.37, .37, -.22, .22, .02, .42, WOOD, e=0)
        for i in range(3):
            a, b = .03 + .135 * i, .155 + .135 * i
            for s in (-1, 1):
                t.box(-.385, .385, *sorted((s * .22, s * .238)), a, b, WOOD, e=.004 if s > 0 else 0)
                t.box(*sorted((s * .37, s * .388)), -.238, .238, a, b, WOOD, e=0)
            t.box(-.39, .39, -.24 + .162 * i, -.084 + .162 * i, .42, .440, WOOD, e=.004)
        for s in (-1, 1):
            for x_ in (-.30, .30):
                t.box(x_ - .035, x_ + .035, *sorted((s * .238, s * .256)), 0, .44, WOOD, e=.004 if s > 0 else 0, grain=(0, 0, 1))
        for s in t.sides():
            t.decal("enten", (0, .2385, .225), (-1, 0, 0), (0, 0, 1), .50)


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


def tower_back(t, Y, H):
    """fittings on the back and the outer side of the tall bridge: watertight door, air grilles, ladder, cables, lamp"""
    W = HULL.dark(1.25)
    with t.on((-6.052, Y, TOP), (0, -1, 0), (0, 0, 1)):               # lower storey, seen from behind: x to the right, y up
        t.plate(rect(-.80, -.06, .08, 1.16, .16), .028, HULL, e=.008, back=False)
        t.plate(rect(-.74, -.12, .14, 1.10, .12), .050, W, e=.012, back=False)
        for y in (.30, .94):                                          # hinges
            t.box(-.84, -.66, y - .030, y + .030, .046, .066, STEEL, e=.005)
            t.rod((-.82, y - .05, .050), (-.82, y + .05, .050), .020, STEEL, 9)
        with t.at(-.43, .62, .05):                                    # hand wheel of the bolts
            t.rod((0, 0, 0), (0, 0, .07), .022, STEEL, 10)
            t.tube([(.13 * math.cos(a), .13 * math.sin(a), .07) for a in [math.pi / 9 * i for i in range(18)]], .013, RED, 7, closed=True)
            for a in (0, 2.094, 4.189):
                t.rod((0, 0, .07), (.13 * math.cos(a), .13 * math.sin(a), .07), .009, RED, 6)
        for x, y in ((-.70, .22), (-.16, .22), (-.16, .62), (-.16, 1.02), (-.70, 1.02)):
            t.box(x - .035, x + .035, y - .012, y + .012, .048, .068, STEEL, e=.003)
        t.decal("b_ruhe", (-.43, .935, .0515), (1, 0, 0), (0, 1, 0), .50, .135)
        t.decal("run_rust", (-.43, .33, .0515), (1, 0, 0), (0, 1, 0), .26, .30)
        for y in (.24, .74):                                          # air grilles of the engine room
            t.plate(rect(.14, .72, y, y + .36, .03), .030, HULL, e=.007, holes=[rect(.18, .68, y + .04, y + .32, .02)], back=False)
            t.box(.18, .68, y + .04, y + .32, .001, .004, BLACKP.but(shade=.5), e=0)
            for i in range(6 if t.lod < 2 else 0):
                with t.at(.43, y + .062 + .047 * i, .014, roll=35):
                    t.box(-.25, .25, -.018, .018, -.002, .003, W, e=0)
            t.decal("run_rust", (.30, y - .09, .003), (1, 0, 0), (0, 1, 0), .24, .20), t.decal("run_oil", (.58, y - .07, .003), (1, 0, 0), (0, 1, 0), .20, .16)
        for x in (.84, .91):                                          # cables in their clips, up to the mast
            t.tube([(x, .10, .03), (x, 1.13, .03), (x, 1.17, .13), (x, 1.33, .13), (x - .02, 1.38, -.02), (x - .02, 3.18, -.02)], .016, (BLACKP, RUBBER)[x > .9], 7, bend=.04)
        for y in (.35, .70, 1.05):
            t.box(.805, .945, y - .012, y + .012, .0, .052, STEEL, e=.003)
        t.decal("m_dreck", (-.1, .12, .004), (1, 0, 0), (0, 1, 0), 1.7, .24)
        for s in (-1, 1):
            t.box(s * 1.02 - .02, s * 1.02 + .02, .02, 1.22, -.02, .012, HULL.dark(1.15), e=.004)
    with t.on((-6.002, Y, TOP + H + .02), (0, -1, 0), (0, 0, 1)):      # wheelhouse
        ladder(t, (.68, .02, .10), (.68, 2.35, .10), .34, 8, WHITE, .016, (1, 0, 0))
        for s in (-1, 1):
            for y in (.18, 1.72):
                t.rod((.68 + s * .17, y, 0), (.68 + s * .17, y, .10), .012, WHITE, 6)
            t.tube([(.68 + s * .17, 2.34, .10), (.68 + s * .17, 2.42, -.05), (.68 + s * .17, 2.12, -.38)], .016, WHITE, 7, bend=.08)
        t.box(-.96, .96, .0, .10, 0, .014, HULL, e=.004)
        t.box(-.96, .40, .74, .765, 0, .010, WHITE, e=.003)           # butt strap between the sheets, with rivets
        t.bolts([(-.90 + .10 * i, .7525) for i in range(13)], .009, WHITE, h=.016)
        t.tube([(-.52, .62, .0), (-.52, .62, .07), (.34, .62, .07), (.34, .62, .0)], .014, STEEL, 7, bend=.03)      # grab rail
        for x, w in ((-.28, .20), (.24, .17)):
            t.decal("run_rust", (x, .80, .002), (1, 0, 0), (0, 1, 0), w, .32)
        with t.at(-.68, .36, 0):                                      # mushroom vent in the wall
            t.turn([(.13, 0), (.13, .03), (.10, .05), (.10, .09), (.17, .10), (.17, .125), (.12, .155), (0, .17)], HULL, 24, caps=False)
            t.decal("run_rust", (0, -.24, .002), (1, 0, 0), (0, 1, 0), .18, .22)
        t.box(-.06, .14, .22, .46, 0, .08, GEL, e=.012)               # junction box with its cable
        t.decal("s_24v", (.04, .34, .081), (1, 0, 0), (0, 1, 0), .16)
        t.tube([(.10, .22, .04), (.10, .14, .04), (.30, .14, .03), (.91, .14, .0)], .012, BLACKP, 6, bend=.05)
        with t.at(-.16, 1.80, .0):                                    # deck lamp in its cage
            t.box(-.05, .05, -.04, .04, 0, .05, DARK, e=.006)
            with t.on((0, 0, .05), (1, 0, 0), (0, .5, .87)):
                t.turn([(.05, -.02), (.075, 0), (.08, .09), (.065, .09), (0, .07)], WHITE, 20, caps=False, sts=[WHITE, WHITE, STEEL, LAMP])
    with t.on((-5.0, Y - 1.052, TOP), (1, 0, 0), (0, 0, 1)):           # outer side: rail, hose box, streaks
        t.tube([(-.85, .52, 0), (-.85, .52, .07), (.85, .52, .07), (.85, .52, 0)], .015, WHITE, 7, bend=.03)
        t.box(-.18, .18, .60, 1.02, .0, .12, RED, e=.014)
        t.box(-.15, .15, .63, .99, .118, .130, RED.dark(.8), e=.005)
        for x in (-.5, .5):
            t.decal("run_rust", (x, .52, .003), (1, 0, 0), (0, 1, 0), .22, .26)
        t.decal("m_nass", (0, 1.06, .004), (1, 0, 0), (0, 1, 0), 1.8, .34)


def freight(t):
    """lashings of the boxes, drums on the other side, and what lorries, rain and boots left on the floor of the hold"""
    WEBB = S("burlap", (.62, .24, .035), scale=.5, wear=0)
    for x, z in ((2.72, .90), (3.08, .90), (3.74, .90), (4.58, .45)):      # straps from the wall to rings in the floor
        P = [(-1.38 + a * .272, FLOOR + b) for a in (-1, 1) for b in (.02, z + .006)]
        lash(t, x, P, (-.84, FLOOR + .02), (-1.69, FLOOR + .05), .055, WEBB)
        with t.at(x, -.84, FLOOR):
            t.turn([(.06, 0), (.05, .012), (0, .014)], STEEL, 12, caps=False)
    for i, st in enumerate((RED, NAVY, RED.dark(.8))):  # drums
        with t.at(2.75 + .62 * i, 1.36, FLOOR, yaw=50 * i):
            n0 = len(t.F)
            t.turn([(.285, 0), (.285, .03), (.275, .04), (.275, .27), (.288, .295), (.275, .32), (.275, .55), (.288, .575), (.275, .60), (.275, .82), (.285, .83), (.285, .85), (.268, .85), (.262, .825), (0, .825)], st, 26, caps=False)
            scuff(t, n0, .07)
            with t.at(.17, 0, .825):
                t.turn([(.032, 0), (.032, .012), (.022, .018), (0, .018)], STEEL, 12, caps=False)
            t.decal("run_rust", (0, .29, .70), (-1, 0, 0), (0, 0, 1), .20, .20, bend=True), t.decal("run_rust", (0, -.29, .44), (1, 0, 0), (0, 0, 1), .24, .22, bend=True)
    for z in (.36, .68) if t.lod < 2 else ():                                              # belt round all of them, to the wall
        webbing(t, [(2.38, 1.70, FLOOR + z), (2.46, 1.36, FLOOR + z), (2.54, 1.16, FLOOR + z), (2.74, 1.070, FLOOR + z), (4.00, 1.070, FLOOR + z), (4.20, 1.16, FLOOR + z), (4.28, 1.36, FLOOR + z), (4.36, 1.70, FLOOR + z)], .05, WEBB, axis=(0, 0, 1))
    MUD, WET = S("plastic", (.050, .036, .024), wear=0), S("plastic", (.02, .025, .03), 3, wear=0)
    LINE = S("paint", (.62, .36, .05), wear=.8)
    for y in (-.76, .98):                                             # lane for the lorries, rubbed off where they drive
        for i in range(8):
            n0 = len(t.F)
            a, b = -1.3 + .92 * i, -1.3 + .92 * i + (.78, .55, .78, .70)[i % 4]
            t.poly([(a, y - .05, FLOOR + .0015), (b, y - .05, FLOOR + .0015), (b, y + .05, FLOOR + .0015), (a, y + .05, FLOOR + .0015)], LINE)
            scuff(t, n0, .45)
    for x in (-1.85, .15, 2.15, 4.15):                                # butt straps of the floor plates, two bolted covers
        t.box(x - .045, x + .045, -WELL, WELL, FLOOR - .01, FLOOR + .006, HULL, e=.002, skip="b")
    for x, y in ((-1.1, .45), (3.1, .10)):
        with t.at(x, y, FLOOR):
            t.plate(rect(-.36, .36, -.28, .28, .07), .008, HULL.dark(1.3), e=.003, back=False)
            t.bolts([(.31 * a, .23 * b) for a, b in ((-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0))], .014, h=.016)
    if t.lod < 2:                                                     # print of the lorry's tyres, thinner and thinner
        t.begin()
        r = t.rnd
        for y in (-.62, .86):
            for i in range(64):
                x = XH - .1 - .135 * i
                if r.random() < .10 + .011 * i or abs(x - 1.2) < .85 and abs(y - .2) < .75:
                    continue
                for s in (-1, 1):
                    a, b, c = r.uniform(.0, .05), r.uniform(.12, .15), r.uniform(.045, .065)
                    q = [(x + .05, y + s * a, FLOOR + .0035), (x + .05 - c, y + s * a, FLOOR + .0035), (x - .05 - c, y + s * b, FLOOR + .0035), (x - .05, y + s * b, FLOOR + .0035)]
                    t.poly(q if s < 0 else q[::-1], MUD)
        t.end(True)
        for x, y, a, b, p in ((-.55, -.55, .62, .36, .4), (4.9, .30, .62, .38, 2.2), (-1.9, 1.15, .42, .28, 4.0), (2.45, .30, .36, .22, 5.1)):      # puddles
            o = []
            for i in range(26):
                q = 2 * math.pi * i / 26
                k = 1 + .16 * math.sin(2 * q + p) + .12 * math.sin(3 * q + 2 * p) + .06 * math.sin(5 * q)
                o.append((x + a * k * math.cos(q), y + b * k * math.sin(q), FLOOR + .0045))
            t.poly(o, WET)
            t.loft([[(x + (u - x) * 1.13, y + (v - y) * 1.17, FLOOR + .002) for u, v, _ in o], o], DECK.dark(.45), caps=(False, False))
    for x, y, w in ((-.2, .95, 1.5), (3.3, -.15, 1.6), (4.6, -.35, 1.3), (-2.0, -.3, 1.2)):
        t.decal("m_scuff", (x, y, FLOOR), (1, .12, 0), (-.12, 1, 0), w, .42)


@model(14.0)
def landing_craft_b(t):
    """landing craft on the beach: ramp down, tall bridge on its right side; 14 m, origin on the water line"""
    hull(t), ramp(t, -7), aft(t)
    Y, H = -.92, 1.25                                                 # bridge: middle of its width, height of its base
    t.plate([(x, y + Y) for x, y in rect(-6.05, -3.85, -1.05, 1.05, .12)], H, HULL, e=.02, z=TOP)
    t.box(-6.12, -3.70, Y - 1.14, Y + 1.14, TOP + H, TOP + H + .04, DECK, e=.01)
    with t.on((-3.85, Y, TOP), (0, 1, 0), (0, 0, 1)):                 # front: name, two portholes, pipe, fire extinguisher
        t.box(-.62, .62, .18, .50, 0, .02, NAVY.dark(.5), e=.005)
        t.decal("w_name", (0, .34, .021), (1, 0, 0), (0, 1, 0), 1.2)
        t.tube([(.92, -.0, .05), (.92, H + .02, .05)], .030, HULL, 8)
        t.decal("m_nass", (-.55, .28, .003), (1, 0, 0), (0, 1, 0), .45, .55)
    for y in (-.50, .0, .50):
        with t.on((-3.85, Y + y, TOP + .86), (0, 1, 0), (0, 0, 1)):
            porthole(t)
    for x in (-5.5, -4.5):
        with t.on((x, Y - 1.05, TOP + .80), (1, 0, 0), (0, 0, 1)):
            porthole(t)
    tower_back(t, Y, H)
    with t.on((-4.45, Y + 1.05, TOP), (-1, 0, 0), (0, 0, 1)):         # steel door to the engine, with its six levers
        t.plate(rect(-.34, .34, .14, 1.12, .14), .030, HULL, e=.008, back=False)
        t.plate(rect(-.29, .29, .19, 1.07, .10), .050, HULL.dark(1.25), e=.010, back=False)
        for x in (-.31, .31):
            for y in (.30, .62, .95):
                t.box(x - .05, x + .05, y - .012, y + .012, .045, .065, STEEL, e=.003)
        t.decal("s_nicht", (0, .72, .051), (1, 0, 0), (0, 1, 0), .50)
    with t.at(0, 0, 0, flip=True):                                    # mirrored: its door is at the stairs
        z = house(t, -6.0, -3.95, 1.0, TOP + H + .02, 1.95, y0=-Y)
    mast(t, -5.3, Y, z + .09, 1.9)
    with t.at(-4.15, Y - .6, z + .10):                                # search lamp on the roof
        t.rod((0, 0, 0), (0, 0, .16), .02, WHITE, 7)
        with t.at(0, 0, .28, pitch=10):
            t.turn([(0, -.14), (.05, -.14), (.12, -.10), (.15, .05), (.14, .08), (0, .06)], WHITE, 16, axis="x", caps=False, sts=[WHITE, WHITE, WHITE, STEEL, LAMP])
    y0, y1 = Y + 1.14, Y + 1.84                                       # landing before the door, stairs down to the bow side
    t.box(-6.12, -5.12, y0, y1, TOP + H, TOP + H + .04, TREAD, e=.008)
    for x in (-6.06, -5.18):
        t.rod((x, y1 - .05, TOP), (x, y1 - .05, TOP + H), .030, HULL, 8)
    for y in (y0 + .04, y1 - .04):
        t.prism([(-3.98, TOP), (-3.80, TOP), (-5.02, TOP + H + .03), (-5.14, TOP + H + .03), (-5.14, TOP + H - .10)], y - .02, y + .02, HULL, e=.004)
    for i in range(6):
        t.box(-4.22 - .175 * i, -3.96 - .175 * i, y0 + .06, y1 - .06, TOP + .16 + .185 * i, TOP + .185 + .185 * i, TREAD, e=.004)
    R_ = [(-3.92, y1 - .04, TOP + .02), (-3.92, y1 - .04, TOP + .88), (-5.10, y1 - .04, TOP + H + .90), (-6.08, y1 - .04, TOP + H + .90), (-6.08, y0 + .04, TOP + H + .90)]
    t.tube(R_, .018, WHITE, 7, bend=.08)
    for x in (-6.08, -5.12):
        t.rod((x, y1 - .04, TOP + H), (x, y1 - .04, TOP + H + .90), .016, WHITE, 6)
    t.tube([(-6.08, y1 - .04, TOP + H + .45), (-5.12, y1 - .04, TOP + H + .45)], .008, STEEL, 5)
    flag(t, -6.95, -.25, TOP + .30)
    washing(t, (-5.3, -.5, z + 1.2), (-6.9, 1.9, TOP + .9))
    with t.at(-2.5, -1.05, FLOOR):
        coil(t, .30, 5, .030, ROPE)
    bucket(t, -2.9, .45, FLOOR)
    for i in range(3):
        jerrycan(t, -3.12, -.15 - .2 * i, FLOOR, 90, (RED, NAVY, NAVY)[i])
    t.keep = True
    n0 = len(t.F)
    duck(t, 1.2, .2, FLOOR, 1.5, 0, 1.3)                                   # freight, lashed down as the rules ask for
    t.keep = False
    scuff(t, n0, lambda h: .03 + .14 * max(0, min(1, (1.05 - h) / .6)))      # dirty where it stood in the harbour
    for x in (-.22, -.03):
        w = .385 * (1 - (x / .5) ** 2) ** .5 * 1.5 * 1.06 + .015
        P = [(w * math.copysign(abs(math.cos(a)) ** .85, math.cos(a)), .435 + (.465 + 1.9 * max(0, -.12 - x) ** 1.6) * math.sin(a)) for a in [math.pi / 12 * i for i in range(-3, 16)]]
        with t.at(1.2, .2, FLOOR):
            lash(t, x * 1.5, P, (.92, .03), (-.92, .03), .08, S("burlap", (.05, .09, .15), scale=.5, wear=0))
    for a in (40, 140, 220, 320):                                     # chocks
        with t.at(1.2 + .66 * math.cos(math.radians(a)), .2 + .55 * math.sin(math.radians(a)), FLOOR, yaw=a):
            t.prism([(-.05, 0), (.16, 0), (.16, .05), (-.02, .16)], -.10, .10, WOOD, e=.006)
    for y, n in ((-1.38, 3), (-1.0, 2)):                              # boxes along the wall
        for i in range(n):
            crate(t, 2.9 + .84 * i, y if n == 3 else -1.38, FLOOR + (.0 if n == 3 else .45), 3 * (i % 2) - 1)
    freight(t)
