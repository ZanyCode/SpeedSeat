"""Special models of the story campaign "Omas Stuhl": the flying seat, its spindles, the bean tin, the button and the lever."""
import math

import textures as TX
from kit import BLACKP, DECAL, LAMP, LAMPO, LAMPR, RED, RUBBER, S, STEEL, V, WHITE, model, rect, soften

ALU = S("steel", (.95, .96, .97), wear=0)
IRON = S("paint", (.10, .105, .11), wear=.8)
SHELL = S("plastic", (.10, .105, .115), wear=0)
LEATHER, WEAVE, OCHRE = S("plastic", (.075, .076, .086), wear=0), S("canvas", (.16, .165, .18), wear=0), S("canvas", (.78, .36, .035), wear=0)
BELT, THREAD = S("canvas", (.66, .27, .025), wear=0), S("plastic", (.72, .60, .38), wear=0)
SUN = S("paint", (.72, .43, .035), wear=.8)
BLUE, GREEN = S("paint", (.05, .15, .42)), S("paint", (.05, .30, .09))
GLOW = S("plastic", (.10, .75, .35), 2, wear=0)
TIN = S("steel", (1, .99, .95), wear=0)
PAPER = S("paint", (.42, .13, .075), wear=0)               # worn print of the label
SAUCE, BEAN = S("plastic", (.42, .085, .02), wear=0), S("plastic", (.34, .105, .035), wear=0)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ring(r, z, n):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]


def circle(r, n, x=0.0, y=0.0):
    return [(p[0] + x, p[1] + y) for p in ring(r, 0, n)]


def skin(t, P, us, vs, st, smooth=55):
    """curved sheet over P(u, v) at the given u and v (outside = du x dv); st(u, v) -> surface of a face"""
    t.begin()
    G = [[V(P(u, v)) for v in vs] for u in us]
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            s = st((us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2) if callable(st) else st
            t.poly([G[i][j], G[i + 1][j], G[i + 1][j + 1], G[i][j + 1]], s, smooth=smooth)
    t.end()


def few(t, seq, *steps):
    """every n-th value of a list in the far LODs, with both ends"""
    n = (1, *steps)[t.lod]
    return [v for i, v in enumerate(seq) if i % n == 0 or i == len(seq) - 1]


def beam(t, a, b, w, h, st, up=(0, 0, 1), e=.03):
    """square bar from a to b, w wide, h high towards up"""
    a, b = V(a), V(b)
    with t.on(a, b - a, up):
        t.box(0, (b - a).length, -h / 2, h / 2, -w / 2, w / 2, st, e=e, solid=False)


def bolt(t, p, n, r=.05, st=STEEL):
    """washer and hexagon head; only near"""
    if t.lod == 0:
        with t.on(p, V(n).orthogonal(), V(n).cross(V(n).orthogonal())):
            t.turn([(r * 1.5, 0), (r, r * .3), (r * .92, r), (0, r)], st, 6, caps=False, smooth=0)


def strap(t, pts, wide, out, st, th=.03):
    """belt of some thickness along pts; wide = half its width as a vector, out = direction of its face; each one value or one per point"""
    one = lambda q, i: V(q[i]) if isinstance(q, list) else V(q)      # noqa: E731
    R = [[V(p) - one(wide, i), V(p) + one(wide, i), V(p) + one(wide, i) + one(out, i) * th, V(p) - one(wide, i) + one(out, i) * th] for i, p in enumerate(pts)]
    a, b, c = R[0][0], R[0][1], R[0][2]
    if (b - a).cross(c - b).dot(V(pts[1]) - V(pts[0])) < 0:
        R = [r[::-1] for r in R]
    t.loft(R, st, smooth=35)


def band(t, name, P, a0, a1, z0, z1, n, rows=1):
    """marking around a turned body: P(angle, z) -> point; the whole picture between the angles (radians) a0 and a1. Stays in all LODs"""
    u0, v0, u1, v1, _ = TX.decal_uv(name)
    t.begin()
    for i in range(n):
        for j in range(rows):
            c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            pts = [t._w(P(a0 + (a1 - a0) * x / n, z0 + (z1 - z0) * y / rows)) for x, y in c]
            t.F.append((pts, [(u0 + (u1 - u0) * x / n, v0 + (v1 - v0) * y / rows) for x, y in c], DECAL, 60, 0, t.prim, 2))
    t.end(True)


def clean(t):
    """for models that fly or hang: no dust from the ground, which the material puts on everything below 1.5 m"""
    make = t.mesh

    def mesh(*a):
        ob = make(*a)
        for q in ob.data.uv_layers["UVWear"].data:
            q.uv[0] += 3
        return ob
    t.mesh, t.floor = mesh, False


def stripes(t, r, z0, z1, n, reps=2):
    """warning stripes around a cylinder with n sides (n a multiple of reps)"""
    for i in range(reps):
        band(t, "stripes", lambda a, z: ((r + .006) * math.cos(a), (r + .006) * math.sin(a), z), 2 * math.pi * i / reps, 2 * math.pi * (i + 1) / reps, z0, z1, n // reps)


def coil(t, r, z0, z1, pitch, st, core):
    """trapezoidal thread, really wound"""
    if t.lod == 2:
        t.turn([(r * .92, z0), (r * .92, z1)], st, 10)
        return
    m = t.seg(13)
    n = round((z1 - z0) / pitch) * m
    at = lambda i, q, f: V((q * math.cos(2 * math.pi * i / m), q * math.sin(2 * math.pi * i / m), min(z1, max(z0, z0 + pitch * (i / m + f - 1)))))      # noqa: E731
    prof = [(r * .74, 0), (r, .17), (r, .50), (r * .74, .67), (r * .74, 1)]
    t.begin()
    for i in range(n + m):
        for (q0, f0), (q1, f1) in zip(prof[:-1], prof[1:]):
            q = [at(i, q0, f0), at(i + 1, q0, f0), at(i + 1, q1, f1), at(i, q1, f1)]
            if (q[0] - q[3]).length + (q[1] - q[2]).length > 1e-4:
                t.poly(q, st if q0 == q1 == r else core, smooth=50)
    t.end()


def spring(t, a, b, r, wire, turns, st):
    a, b = V(a), V(b)
    d = b - a
    x = d.normalized().orthogonal().normalized()
    y = d.normalized().cross(x)
    if t.lod == 2:
        t.rod(a, b, r, st, 6)
        return
    k = (7, 5)[t.lod] * turns
    t.tube([a + d * (i / k) + (x * math.cos(2 * math.pi * turns * i / k) + y * math.sin(2 * math.pi * turns * i / k)) * r for i in range(k + 1)], wire, st, 4)


# ================================================================== the giant seat. Measures as in ../fort_seat.py (front to -x, frame at z = 3.07)
# backrest: height -> middle of the face x, half width, depth of the wings; pan: x -> height, half width, depth of the wings
BACK = [(3.95, 1.02, 1.40, .28), (4.5, 1.20, 1.62, .62), (5.2, 1.42, 1.74, .92), (6.0, 1.68, 1.76, .96), (6.7, 1.90, 1.80, .72), (7.25, 2.06, 1.66, .44), (7.62, 2.17, 1.34, .34), (7.95, 2.26, 1.10, .44), (8.5, 2.40, 1.06, .56), (9.0, 2.53, .94, .42), (9.32, 2.62, .66, .16)]
PAN = [(-2.42, 3.62, 1.36, .02), (-2.36, 3.92, 1.58, .10), (-2.0, 4.10, 1.70, .30), (-1.4, 4.14, 1.75, .46), (-.4, 4.05, 1.78, .62), (.6, 3.96, 1.78, .74), (1.35, 3.98, 1.66, .70)]
SPLIT = .55                                                 # seam between middle and wings, as a share of the half width
BASE, MID, SCALE = .97, -.72, 1.12                          # lowest point of the nozzles, x of the origin, and the size of the whole
US = [-1, -.97, -.92, -.86, -.80, -.73, -.66, -.60, -.55, -.50, -.42, -.30, -.15, 0, .15, .30, .42, .50, .55, .60, .66, .73, .80, .86, .92, .97, 1]


def curve(T, v):
    """smooth line through the rows (v, a, b, ...)"""
    i = next((i for i in range(len(T) - 1) if v <= T[i + 1][0]), len(T) - 2)
    p = [T[max(i - 1, 0)], T[i], T[i + 1], T[min(i + 2, len(T) - 1)]]
    d = p[2][0] - p[1][0]
    u = min(1.0, max(0.0, (v - p[1][0]) / d))
    m = lambda a, b, k: (b[k] - a[k]) / max(1e-6, b[0] - a[0]) * d      # noqa: E731
    return [(2 * u**3 - 3 * u**2 + 1) * p[1][k] + (u**3 - 2 * u**2 + u) * m(p[0], p[2], k) + (3 * u**2 - 2 * u**3) * p[2][k] + (u**3 - u**2) * m(p[1], p[3], k) for k in range(1, len(T[0]))]


def wing(u, b):
    """how far a cushion stands out at u (-1..1): flat middle, full wing, falling off at the edge"""
    a = abs(u)
    return b * ease((a - SPLIT) / .27) - (b + .42) * ease((a - .80) / .20) ** 1.6 - .045 * math.exp(-((a - SPLIT) / .035) ** 2)


def pleat(v, v0, v1, step):
    return abs(math.sin(math.pi * (v - v0) / step)) ** .55 if v0 < v < v1 else 0.0


def back(u, z):
    x, w, b = curve(BACK, z)
    return V((x - wing(u, b) - (.02 + .055 * pleat(z, 4.0, 7.36, .42)) * ease((SPLIT - abs(u)) / .10), u * w, z + .06 * wing(u, b)))


def pan(u, x):
    z, w, b = curve(PAN, x)
    return V((x, u * w, max(3.60, z + wing(u, b) + (.02 + .050 * pleat(x, -1.9, 1.18, .44)) * ease((SPLIT - abs(u)) / .10))))


def belly(u, x):
    """underside of the pan, meets the cushion at its edge"""
    e = pan(1, x)
    return V((x, u * e.y, e.z - .09 * (1 - abs(u) ** 4)))


def shell(u, z):
    """hard back of the seat, with two pressed ribs"""
    x, w, _ = curve(BACK, max(3.98, z))
    rib = .07 * math.exp(-((abs(u) - .62) / .07) ** 2) * ease((z - 4.1) / .5) * ease((8.9 - z) / .8)
    return V((x + .30 + .42 * math.sqrt(max(0.0, 1 - u * u * .94)) * (1 - .55 * ease((z - 7.0) / 2.3)) + rib, u * w, z))


def normal(P, u, v, sign):
    a, b = P(min(1.0, u + .02), v) - P(max(-1.0, u - .02), v), P(u, v + .03) - P(u, v - .03)
    n = a.cross(b).normalized()
    return n if (n.x if sign == "x" else -n.z) < 0 else -n


def cushions(t):
    us = (US, [-1, -.92, -.80, -.66, -.55, -.42, -.15, .15, .42, .55, .66, .80, .92, 1], [-1, -.80, -.55, .55, .80, 1])[t.lod]
    f = ((0, .14, .50, .86), (0, .5), (0,))[t.lod]
    zs = [3.98] + [4.0 + .42 * (k + q) for k in range(8) for q in f] + few(t, [7.42, 7.62, 7.80, 7.95, 8.15, 8.35, 8.55, 8.75, 8.92, 9.06, 9.18, 9.30], 2, 4)
    xs = few(t, [-2.42, -2.39, -2.36, -2.28, -2.18, -2.05], 2, 4) + [-1.9 + .44 * (k + q) for k in range(7) for q in f] + [1.18, 1.33]
    def col(u, v):
        a = abs(u)
        return LEATHER if a > SPLIT else OCHRE if .30 < a < .42 else WEAVE
    skin(t, back, us[::-1], zs, lambda u, z: LEATHER if z > 7.40 else col(u, z))
    skin(t, lambda x, u: pan(u, x), xs, us, lambda x, u: col(u, x))
    for P, a, b, sg in ((back, 3.98, 9.28, "x"), (pan, -2.42, 1.33, "z")):
        for s in (-1, 1):
            at = lambda q, o, h: P(s * SPLIT + o, q) + normal(P, s * SPLIT + o, q, sg) * h      # noqa: E731
            n = (18, 10, 5)[t.lod]
            t.tube([at(a + (b - a) * j / n, 0, .03) for j in range(n + 1)], .036, OCHRE, 6)
            if t.lod == 0:                                  # double seam
                t.begin()
                for j in range(30):
                    for o in (-.055, .055):
                        q0, q1 = (a + (b - a) * (j + k) / 30 for k in (.18, .72))
                        p, q, m = at(q0, o, .014), at(q1, o, .014), normal(P, s * SPLIT + o, (q0 + q1) / 2, sg)
                        w = m.cross((q - p).normalized()) * .013
                        t.poly([p - w, q - w, q + w, p + w], THREAD)
                t.end()


def hard_parts(t):
    """shell, belly, edges between them and the cushions"""
    us = few(t, [-1 + i / 10 for i in range(21)], 2, 5)
    n = (22, 11, 5)[t.lod]
    zs = [3.70 + 5.60 * j / n for j in range(n + 1)]
    skin(t, shell, us, zs, SHELL)
    hem = lambda u, z: back(u, max(3.98, z))      # noqa: E731
    for s in (-1, 1):                                       # lip between cushion and shell
        skin(t, lambda k, z: hem(s, z).lerp(shell(s, z), k if s < 0 else 1 - k) if s > 0 else shell(s, z).lerp(hem(s, z), 1 - k), (0, 1), zs, SHELL)
    skin(t, lambda u, k: shell(u, 9.30).lerp(back(u, 9.30), k), us, (0, 1), SHELL)
    skin(t, lambda u, k: back(u, 3.98).lerp(shell(u, 3.70), k), us, (0, 1), SHELL)
    xs = few(t, [-2.42 + 3.75 * i / 10 for i in range(11)], 2, 5)
    skin(t, lambda u, x: belly(u, x), us, xs[::-1], SHELL)
    skin(t, lambda u, k: pan(u, -2.42).lerp(belly(u, -2.42), k), us, (0, 1), SHELL)
    skin(t, lambda u, k: belly(u, 1.33).lerp(pan(u, 1.33), k), us, (0, 1), SHELL)
    o = .015
    t.tube([shell(-1, z) + V((0, -o, 0)) for z in zs] + [shell(u, 9.30) + V((0, 0, o)) for u in us[1:-1]] + [shell(1, z) + V((0, o, 0)) for z in zs[::-1]], .05, OCHRE, 5)
    for z, q in ((4.45, .55), (6.1, .80)):
        for y in (-q, q):
            p = shell(y / curve(BACK, z)[1], z)
            bolt(t, p - V((.01, 0, 0)), (1, y * .3, -.2), .085)
    t.decal("c_speedseat", shell(0, 7.30), (0, 1, 0), (.28, 0, 1), 1.72, bend=True, lift=.03)
    t.decal("c_xxl", shell(0, 6.72), (0, 1, 0), (.28, 0, 1), 1.50, bend=True, lift=.02)
    t.decal("emblem", shell(0, 5.40), (0, 1, 0), (.30, 0, 1), 1.25, bend=True, lift=.02)
    t.decal("emblem", back(0, 8.45) - V((.02, 0, 0)), (0, -1, 0), (.24, 0, 1), .95, bend=True, lift=.02)
    # a crocheted doily on top: this was once somebody's good armchair
    u0, v0, u1, v1, _ = TX.decal_uv("lace")
    path = [lambda u: back(u, 9.02) + V((-.05, 0, 0)), lambda u: back(u, 9.20) + V((-.06, 0, .03)), lambda u: back(u, 9.30).lerp(shell(u, 9.30), .25) + V((0, 0, .09)), lambda u: shell(u, 9.30) + V((.03, 0, .09)), lambda u: shell(u, 9.18) + V((.09, 0, 0)),
            lambda u: shell(u, 8.95) + V((.05, 0, 0)), lambda u: shell(u, 8.70) + V((.05, 0, 0)), lambda u: shell(u, 8.42) + V((.05, 0, 0))]
    K = [0, .18, .29, .44, .53, .68, .84, 1]
    t.begin()
    for i in range(8):
        a, b = -.62 + .155 * i, -.62 + .155 * (i + 1)
        for j in range(7):
            c = [(a, j), (b, j), (b, j + 1), (a, j + 1)][::-1]
            t.F.append(([t._w(path[q](u)) for u, q in c], [(u0 + (u1 - u0) * (.5 - u / 1.24), v0 + (v1 - v0) * K[q]) for u, q in c], DECAL, 60, 0, t.prim, 2))
    t.end()


def belts(t):
    for s in t.sides():
        x = curve(BACK, 7.4)[0]
        H = [(x - .03, 7.64), (x - .13, 7.58), (x - .12, 7.35)] + [(curve(BACK, z)[0] - .13, z) for z in (7.0, 6.6, 6.2, 5.8, 5.4, 5.0)] + [(1.02, 4.66), (.72, 4.42), (.42, 4.30), (.20, 4.27)]
        H = few(t, H, 2, 4)
        Y = [.60 * (1 - .72 * ease((7.0 - z) / 2.6)) for _, z in H]
        N = []
        for i in range(len(H)):
            (xa, za), (xb, zb) = H[max(0, i - 1)], H[min(len(H) - 1, i + 1)]
            d = V((xb - xa, 0, zb - za)).normalized()
            N.append(V((d.z, 0, -d.x)))                     # towards the driver
        strap(t, [(p[0], y, p[1]) for p, y in zip(H, Y)], (0, .19, 0), N, BELT)
        for o in (-.15, .15):
            strap(t, [V((p[0], y + o, p[1])) + n * .025 for p, y, n in zip(H, Y, N)], (0, .012, 0), N, THREAD, .008) if t.lod == 0 else None
        q = curve(BACK, 6.35)[0] - .17
        t.box(q - .05, q + .07, .25, .79, 6.27, 6.50, STEEL, e=.02)
        t.box(q - .07, q - .05, .33, .71, 6.33, 6.44, RED, e=.01)
        with t.on((x - .01, .60, 7.64), (0, -1, 0), (.24, 0, 1)):      # eyelet of the belt in the backrest
            t.plate(rect(-.29, .29, -.13, .13, .13, 4), .07, RUBBER, e=.02)
        L = [(1.02, .995), (.95, .93), (.80, .84), (.66, .74), (.52, .62), (.38, .48), (.26, .32), (.16, .12)]
        m = [normal(pan, u, a, "z") for a, u in L]
        strap(t, [pan(u, a) + n * .03 for (a, u), n in zip(L, m)], [V((.17, 0, 0))] * len(L), m, BELT)
        p = pan(1, 1.02)
        t.box(.80, 1.24, p.y - .03, p.y + .05, p.z - .10, p.z + .10, STEEL, e=.02)          # anchor of the lap belt
        bolt(t, (1.02, p.y + .05, p.z), (0, 1, 0), .06)
    with t.at(.12, 0, curve(PAN, .1)[0] + .10):              # lock
        t.turn([(.26, 0), (.28, .05), (.28, .20), (.24, .24), (.13, .24)], STEEL, 20, caps=False)
        t.turn([(.13, .23), (.13, .30), (.10, .33), (0, .33)], RED, 14, caps=False)


def wheel(t):
    """race wheel on a motor with cooling fins; local x, y in the plane of the wheel, z towards the driver"""
    ax = V((.955, 0, .297)).normalized()
    c = V((-2.02, 0, 6.05))
    with t.on(c, (0, 1, 0), V((-ax.z, 0, ax.x))):
        rim = lambda a: (1.12 * math.cos(a), max(-.66, min(.80, .92 * math.sin(a))), 0)      # noqa: E731
        n = (32, 18, 12)[t.lod]
        t.tube([rim(2 * math.pi * i / n) for i in range(n)], .105, WEAVE.dark(.6), 8, closed=True)
        for a0, a1 in ((-42, 50), (130, 222)):              # leather grips
            m = (11, 6, 4)[t.lod]
            t.tube([rim(math.radians(a0 + (a1 - a0) * i / m)) for i in range(m + 1)], [.11] + [.142] * (m - 1) + [.11], LEATHER, 10)
        t.tube([(-.07, .80, 0), (.07, .80, 0)], .12, SUN, 10)
        for a in (-.72, .72):
            t.box(min(a, a * 1.45), max(a, a * 1.45), -.06, .09, -.045, .045, ALU, e=.02)
        o = [(-.98, .10), (-.66, .34), (-.36, .44), (.36, .44), (.66, .34), (.98, .10), (.96, -.12), (.62, -.20), (.40, -.52), (-.40, -.52), (-.62, -.20), (-.96, -.12)]
        t.plate(soften(o, .05), .12, SHELL, e=.02, z=-.06)
        t.box(-.30, .30, .10, .37, .05, .11, RUBBER, e=.02)
        t.box(-.26, .26, .13, .34, .10, .115, GLOW.but(col=(.02, .07, .04)), e=0)
        t.decal("gauges", (0, .235, .116), (1, 0, 0), (0, 1, 0), .44, .20)
        if t.lod == 0:
            for i in range(9):
                t.box(-.28 + .065 * i, -.24 + .065 * i, .385, .42, .05, .085, (GLOW, LAMPR, S("plastic", (.10, .25, .9), 2, wear=0))[i // 3], e=0)
        for a, b, st in ((-.52, .20, RED), (.52, .20, GREEN), (-.70, .08, SUN), (.70, .08, BLUE), (-.50, .02, WHITE), (.50, .02, SUN)):
            with t.at(a, b, .06):
                t.turn([(.07, 0), (.07, .02), (.052, .022), (.045, .07)], st, 8, smooth=30)
        for a in (-.24, 0, .24):
            with t.at(a, -.32, .06):
                t.turn([(.10, 0), (.10, .02), (.075, .022), (.068, .09)], IRON, 14, smooth=30)
                t.box(-.008, .008, 0, .066, .09, .098, SUN, e=0)
        with t.at(0, -.07, .06):
            t.turn([(.17, 0), (.17, .015), (.15, .025)], ALU, 18)
            t.bolts([(.11 * math.cos(a), .11 * math.sin(a)) for a in (.3, 1.35, 2.4, 3.45, 4.5, 5.55)], .022)
        for s in t.sides():                                 # shift paddles
            with t.on((0, 0, -.19), (0, 1, 0), (-1, 0, 0)):
                t.plate([(.16, -.52), (.24, -.98), (.02, -1.02), (-.08, -.56)], .05, ALU, e=.015)
        t.turn([(.24, -.06), (.24, -.10), (.16, -.12), (.16, -.64)][::-1], STEEL, 16)
        P = [(.40, -1.58), (.48, -1.52), (.48, -1.43)]
        for i in range(5):
            z = -1.42 + i * .125
            P += [(.42, z), (.42, z + .055), (.52, z + .06), (.52, z + .12)]
        t.turn(P + [(.47, -.72), (.47, -.66), (.40, -.60)], IRON, 20, smooth=30)
        t.turn([(.475, -1.53), (.485, -1.52), (.485, -1.45), (.475, -1.44)], RED, 20, caps=False)
        t.decal("warn_tri", (0, 0, -1.58), (-1, 0, 0), (0, 1, 0), .42)
        with t.at(0, 0, -.60):
            t.bolts([(.32 * math.cos(a), .32 * math.sin(a)) for a in (.5, 1.55, 2.6, 3.64, 4.69, 5.74)], .035)
    m = c - ax * 1.05
    for s in t.sides():                                     # fork and posts
        t.rod((m.x, .42, m.z), (m.x, .78, m.z), .24, ALU, 16, e=.03)
        beam(t, (m.x - .02, .66, m.z + .10), (-3.15, .80, 3.28), .18, .34, ALU, up=(1, 0, 0), e=.04)
        beam(t, (m.x - .10, .70, m.z - .55), (-2.35, 1.90, 3.32), .12, .16, ALU, up=(1, 0, 0), e=.03)
        bolt(t, (m.x, .78, m.z), (0, 1, 0), .11)
        t.box(-3.42, -2.88, .62, .98, 3.27, 3.33, SUN, e=.02)
        for x in (-3.36, -2.94):
            bolt(t, (x, .93, 3.33), (0, 0, 1), .045)
    beam(t, (-3.10, -.76, 4.45), (-3.10, .76, 4.45), .13, .13, ALU)
    a = c - ax * 1.56 + V((0, 0, -.28))
    t.tube([a, a + V((-.22, .05, -.22)), (-3.50, .15, 5.0), (-3.46, .42, 4.4), (-3.42, .50, 3.8), (-3.0, .55, 3.28)], .05, RUBBER, 7, bend=.3)
    t.tube([a + V((0, .18, 0)), a + V((-.24, .24, -.2)), (-3.58, .32, 4.9), (-3.55, .56, 4.3), (-3.50, .62, 3.8), (-3.1, .70, 3.28)], .032, RED, 6, bend=.3)


def pedals(t):
    """plate with three drilled pedals, each with spring and damper"""
    t.box(-5.05, -3.0, -1.15, 1.15, 3.10, 3.29, ALU, e=.03, solid=False)
    for x in (-3.22, -4.1, -4.9):
        for y in (-1.04, 1.04):
            bolt(t, (x, y, 3.29), (0, 0, 1), .05)
    t.box(-3.98, -3.45, -.92, .55, 3.28, 3.31, RUBBER, e=.01)
    t.decal("stripes", (-5.055, 0, 3.195), (0, -1, 0), (0, 0, 1), 1.9, .15)
    for y, w, lean, st in ((-.72, .42, .30, BLUE), (0, .56, .36, SUN), (.72, .42, .42, RED)):
        foot, top = V((-4.62, y, 3.38)), V((-4.62 - .55 * lean, y, 4.95))
        d = (top - foot).normalized()
        face = V((d.z, 0, -d.x))
        for s in (-.10, .10):
            beam(t, foot + V((0, s, 0)), top + V((0, s, 0)) - d * .2, .05, .15, ALU, up=(1, 0, 0), e=.012)
        t.rod(foot - V((0, .25, 0)), foot + V((0, .25, 0)), .085, STEEL, 12)
        for s in (-.20, .20):
            t.prism([(foot.x - .17, 3.28), (foot.x + .17, 3.28), (foot.x + .10, 3.50), (foot.x - .10, 3.50)], y + s - .03, y + s + .03, IRON, e=.01)
        with t.on(top - d * .50 + face * .10, (0, 1, 0), d):
            holes = [circle(.048, 6, w * ((i + (.5 if j % 2 else 1)) / 3 - .5), .15 * (j - 2)) for j in range(5) for i in range(3 if j % 2 else 2)] if t.lod == 0 else ()
            with t.warp(lambda p: (p.x, p.y, p.z + .05 * math.cos(p.y * 3.4))):
                t.plate(rect(-w / 2, w / 2, -.43, .43, .07), .05, STEEL, e=0, holes=holes)
        a, b = foot + d * .78 - face * .08, V((-5.0, y, 3.34))
        t.rod(a, b, .035, STEEL, 7)
        t.rod(a.lerp(b, .5), b, .065, IRON, 9)
        spring(t, a.lerp(b, .08), a.lerp(b, .90), .11, .024, 6, st)


def frame(t):
    t.box(1.94, 2.56, -1.98, 1.98, 2.90, 3.07, IRON, e=.03, solid=False)                                     # carries the rear nozzles
    for s in t.sides():
        beam(t, (-3.25, 2.0, 3.24), (3.05, 1.45, 3.24), .30, .34, ALU, e=.045)
        beam(t, (-5.00, .95, 3.00), (1.94, .95, 3.00), .22, .20, IRON)
        beam(t, (1.75, 1.50, 3.38), (2.42, 1.12, 6.1), .15, .30, ALU, up=(1, 0, 0), e=.035)                # struts up to the shell
        t.prism([(1.45, 3.405), (2.25, 3.405), (2.02, 3.85), (1.72, 3.85)], 1.62, 1.67, SUN, e=.012)
        for x, z in ((1.68, 3.52), (1.98, 3.52), (1.85, 3.74)):
            bolt(t, (x, 1.67, z), (0, 1, 0), .05)
        for x in (-2.3, 0, 2.25):
            w = 2.0 - .55 * (x + 3.25) / 6.3
            for o in (-.24, .24):
                bolt(t, (x + o, w + .15 - o * .09, 3.24), (0, 1, 0), .055)
        t.decal("c_wunder", (1.13, 1.775, 3.24), (-1, .087, 0), (0, 0, 1), 1.5, .27)
    for x, w in ((-2.3, 1.95), (0, 1.70), (2.25, 1.50)):
        t.box(x - .21, x + .21, -w, w, 3.10, 3.34, ALU, e=.04, solid=False)
    for x in (-1.5, .9):                                    # rails of the seat
        t.box(x - .11, x + .11, -1.45, 1.45, 3.34, 3.56, IRON, e=.03, solid=False)
        for s in t.sides():
            t.box(x - .16, x + .16, 1.30, 1.62, 3.32, 3.44, IRON, e=.02)
    with t.on((3.06, 0, 3.24), (0, 1, 0), (0, 0, 1)):        # tail: bumper with lamps and plate
        t.box(-1.50, 1.50, -.15, .15, -.10, .06, ALU, e=.035, solid=False)
        t.decal("stripes", (0, 0, .061), (1, 0, 0), (0, 1, 0), 2.0, .22)
        for s in (-1.24, 1.24):
            with t.at(s, 0, .05):
                t.turn([(.13, 0), (.13, .05), (.11, .06), (.08, .09), (0, .10)], IRON, 14, sts=[IRON, IRON, LAMPR, LAMPR], caps=False)
    for s in t.sides():                                     # toy headlamps under the pedals
        with t.on((-5.02, .62, 2.93), (0, -1, 0), (0, 0, 1)):
            t.turn([(.06, -.24), (.17, -.14), (.20, .04), (.20, .10), (.17, .11), (.16, .07), (0, .05)], SUN, 16, sts=[SUN] * 3 + [STEEL, STEEL, LAMP], caps=False)
        t.rod((-4.90, .62, 3.02), (-4.90, .62, 3.12), .05, IRON, 8)


def socket(t, x, y, z):
    """nut in which a spindle was screwed: flange below the frame, open thread"""
    with t.at(x, y, z):
        t.turn([(.52, 0), (.54, -.03), (.54, -.13), (.50, -.17), (.38, -.19), (.36, -.24), (.24, -.24), (.24, -.02), (0, -.02)], SUN, 18, caps=False, smooth=30, sts=[SUN] * 6 + [BLACKP, BLACKP])
        for i in range(6):
            a = math.pi / 3 * i + .5
            bolt(t, (.45 * math.cos(a), .45 * math.sin(a), -.165), (0, 0, -1), .04)


def nozzle(t, x, y, top):
    """toy rocket: flange, ball joint, red chamber, striped bell. Opening at z = BASE"""
    n = 20
    with t.at(x, y, 0):
        t.box(-.44, .44, -.44, .44, top - .08, top, SUN, e=.02, solid=False)
        for a, b in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            bolt(t, (a * .34, b * .34, top - .08), (0, 0, -1), .055)
        t.turn([(.30, top - .08), (.24, top - .14), (.24, top - .22), (.40, top - .33), (.52, top - .54), (.52, top - .76), (.42, top - .90), (.27, top - .99)], RED, n, caps=False, sts=[IRON, IRON] + [RED] * 5)
        t.turn([(.525, top - .60), (.545, top - .61), (.545, top - .71), (.525, top - .72)], WHITE, n, caps=False)
        t.turn([(.28, top - .97), (.37, top - .99), (.37, top - 1.07), (.28, top - 1.09)], SUN, n, caps=False, smooth=30)
        zb, zt = BASE, top - 1.06
        R = lambda f: .29 + .47 * f ** .68      # noqa: E731
        k = (4, 3, 2)[t.lod]
        out = [(R(i / k), zt + (zb + .05 - zt) * i / k) for i in range(k + 1)]
        r = out[-1][0]
        lip = [(r + .035, zb + .045), (r + .03, zb), (r - .03, zb + .015)]
        inn = [(R(i / 4) - .035, zt + (zb + .04 - zt) * i / 4) for i in (3, 1)] + [(.20, zt - .10)]
        t.turn(out + lip + inn, RED, n, caps=False, sts=[RED] * k + [SUN] * 3 + [BLACKP.but(col=(.05, .04, .035))] * 3)
        for f in (.2, .6):                                  # white rings lie on top, so that the far models keep them
            a, b = (V((R(q), zt + (zb + .05 - zt) * q, 0)) for q in (f, f + .2))
            t.turn([(a.x + .014, a.y), (b.x + .014, b.y)], WHITE, n, caps=False)
        t.turn([(.25, zt - .11), (.13, zt - .13), (0, zt - .13)], LAMPO, 12, caps=False)


def plumbing(t, top):
    """tank of fizzy pop between the nozzles, hoses to each of them"""
    with t.at(0, 0, 2.36):
        t.turn([(0, -2.72), (.20, -2.70), (.38, -2.60), (.47, -2.44), (.50, -2.25), (.50, .85), (.47, 1.04), (.38, 1.20), (.20, 1.30), (0, 1.32)], WHITE, 22, axis="x", caps=False, sts=[RED] * 4 + [WHITE] + [RED] * 4)
        for x in (-2.0, .2):
            t.turn([(.512, x - .07), (.518, x - .05), (.518, x + .05), (.512, x + .07)], IRON, 22, axis="x", caps=False)
            t.box(x - .09, x + .09, -.36, .36, .36, .76, IRON, e=.02, solid=False)
        for s in t.sides():
            t.decal("c_brause", (-.90, .5, 0), (-1, 0, 0), (0, 0, 1), 1.9, .36, bend=True)
        t.decal("c_brause", (-.90, 0, -.5), (-1, 0, 0), (0, -1, 0), 1.9, .36, bend=True)
        t.rod((-2.68, 0, 0), (-2.82, 0, 0), .11, STEEL, 12, e=.02)
    for s in t.sides():
        t.tube([(-2.72, .05, 2.36), (-2.90, .18, 2.36), (-3.10, .50, top - .66), (-3.30, .72, top - .66)], .06, RUBBER, 8, bend=.14)
        t.tube([(1.10, .18, 2.30), (1.30, .50, 2.22), (1.50, 1.0, top - .66), (1.86, 1.28, top - .66)], .06, RUBBER, 8, bend=.2)


def extras(t):
    """mug in a holder, rope ladder, fire extinguisher"""
    with t.at(-.95, -2.30, 3.30):
        t.tube([(.30 * math.cos(a), .30 * math.sin(a), .22) for a in [math.pi * i / 6 for i in range(12)]], .03, IRON, 6, closed=True)
        t.box(-.06, .06, .22, .44, .10, .25, IRON, e=.015)
        t.turn([(.20, .02), (.25, .05), (.26, .12), (.26, .60), (.275, .62), (.25, .625), (.24, .54), (0, .54)], WHITE, 18, caps=False, sts=[WHITE] * 4 + [BLUE, WHITE, S("plastic", (.035, .014, .006), wear=0)])
        t.turn([(0, .02), (.21, .02)], IRON, 12, caps=False)
        t.tube([(-.25, 0, .52), (-.46, 0, .50), (-.46, 0, .22), (-.25, 0, .20)], .035, BLUE, 7, bend=.12)
        t.decal("emblem", (0, -.26, .33), (1, 0, 0), (0, 0, 1), .34, bend=True)
    for s in (-.28, .28):                                   # rope ladder, blown back a little
        t.tube([(-.25 + s, 1.98, 3.42), (-.25 + s, 2.10, 3.25), (-.15 + s, 2.05, 2.60), (.05 + s, 2.0, 1.95), (.35 + s, 1.98, 1.35)], .022, THREAD, 5, bend=.3)
    for i, (x, y, z) in enumerate(((-.20, 2.07, 2.86), (-.10, 2.04, 2.44), (.03, 2.015, 2.02), (.20, 1.99, 1.64))):
        t.rod((x - .36, y, z), (x + .36, y, z + .02 * (-1) ** i), .035, S("wood", wear=0), 7)
    with t.at(.05, -1.98, 3.42):
        t.turn([(.13, .0), (.15, .03), (.15, .55), (.12, .64), (.05, .68), (.05, .76)], RED, 14)
        t.box(-.10, .05, -.02, .02, .76, .79, BLACKP, e=.006)
        t.box(-.18, .18, .10, .22, .12, .18, IRON, e=.01)


@model(10.5)
def camp_seat(t):
    """SpeedSeat XXL, the wonder weapon: giant racing seat on four toy rockets, 9.4 m high, front to +x; flies, so it is finished from below too"""
    clean(t)
    top = 2.90
    with t.at(yaw=180, scale=SCALE), t.at(-MID, 0, -BASE):
        cushions(t), hard_parts(t), belts(t), wheel(t), pedals(t), frame(t), plumbing(t, top), extras(t)
        for s in t.sides():
            socket(t, -2.3, 1.90, 3.08)
            nozzle(t, 2.3, 1.48, top)
            nozzle(t, -3.74, .95, top)
        socket(t, 2.25, 0, 2.91)
        t.solid([(x, y, z) for x in (-2.42, 1.9) for y in (-1.9, 1.9) for z in (3.07, 4.3)])
        t.solid([(x, y, 4.0) for x in (.8, 1.8) for y in (-1.5, 1.5)] + [(x, y, 7.3) for x in (1.2, 2.6) for y in (-1.7, 1.7)] + [(x, y, 9.36) for x in (2.3, 3.0) for y in (-.7, .7)])
        t.solid([(x, y, z) for x in (-5.05, -3.0) for y in (-1.15, 1.15) for z in (2.9, 4.9)])


# ================================================================== spindle
@model(4.3)
def camp_spindle(t):
    """threaded spindle of the seat with its motor, 4 m, upright, origin in its middle; the flange at the top fits the three nuts below the seat"""
    clean(t)
    n = (26, 16, 12)[t.lod]
    nn = (26, 29.1, 34.3)[t.lod]                   # so that the body gets n sides too
    with t.at(0, 0, -2):
        # bearing block, with a striped skirt
        bell = [(.84, 0), (.87, .03), (.87, .13), (.83, .17), (.70, .19), (.68, .21), (.68, .49), (.62, .56), (.56, .76), (.48, .84), (.38, .86), (.38, .94), (.30, .96), (.20, .96)]
        t.turn(bell if t.lod < 2 else [(.87, 0), (.87, .15), (.68, .20), (.68, .49), (.56, .76), (.38, .94)], SUN, nn, smooth=35)
        stripes(t, .69, .225, .475, n)
        for i in range(8):
            a = math.pi / 4 * i + .2
            bolt(t, (.775 * math.cos(a), .775 * math.sin(a), .178), (0, 0, 1), .05)
        # motor beside it, belt cover between them
        with t.at(1.16, 0, 0):
            P = [(.34, .02), (.37, .05), (.37, .16)]
            for i in range(5):
                z = .17 + .17 * i
                P += [(.33, z), (.33, z + .07), (.41, z + .075), (.41, z + .155)]
            P += [(.37, 1.02), (.37, 1.12), (.30, 1.19), (.10, 1.20)]
            t.turn(P if t.lod < 2 else [(.40, .02), (.40, 1.12), (.28, 1.20)], IRON, 18, smooth=30)
            t.turn([(.376, 1.03), (.382, 1.04), (.382, 1.10), (.376, 1.11)], RED, 14, caps=False)
            t.box(-.15, .15, .30, .52, .45, .80, SUN, e=.03)
            t.tube([(0, .50, .62), (0, .68, .62), (-.05, .80, .35), (-.20, .84, .07), (-.50, .80, .06)], .05, RUBBER, 8, bend=.15)
            t.decal("s_24v", (.0, .522, .62), (-1, 0, 0), (0, 0, 1), .26)
        with t.at(0, 0, .60):
            o = soften([(.30, -.34), (1.16, -.24), (1.42, -.12), (1.42, .12), (1.16, .24), (.30, .34)], .1)
            t.plate(o, .22, SUN, e=.03)
        coil(t, .262, .94, 3.62, .235, ALU, STEEL.but(col=(.60, .58, .54)))
        # nut: red wiper ring, barrel, flange that is screwed to the seat
        t.turn([(.27, 3.10), (.35, 3.12), (.35, 3.23), (.27, 3.25)], RED, 20, smooth=30)
        nut = [(.30, 3.24), (.42, 3.24), (.45, 3.28), (.45, 3.66), (.58, 3.69), (.605, 3.72), (.605, 3.85), (.58, 3.88), (.44, 3.90), (.40, 3.93), (.40, 4.0)]
        t.turn(nut if t.lod < 2 else [(.45, 3.24), (.45, 3.66), (.605, 3.72), (.605, 3.85), (.40, 4.0)], SUN, 26, smooth=35)
        for i in range(6):
            a = math.pi / 3 * i + .5
            bolt(t, (.515 * math.cos(a), .515 * math.sin(a), 3.69), (0, 0, -1), .045)
            with t.on((.45 * math.cos(a), .45 * math.sin(a), 3.47), (-math.sin(a), math.cos(a), 0), (0, 0, 1)):
                t.box(-.05, .05, -.13, .13, -.02, .035, SUN, e=.015)        # claws for the giant spanner
        t.rod((.44, 0, 3.36), (.53, 0, 3.36), .03, STEEL, 8)                # grease nipple
        t.solid([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (0, 4)])


# ================================================================== bean tin
@model(2.9)
def camp_tin(t):
    """oversized bean tin, body 2 m high, origin in its middle, lid rolled up with its key, dented. Lies about or is thrown"""
    clean(t)
    R, n = .72, (28, 20, 12)[t.lod]

    def body(a, z, lift=0.0):
        r = R + lift
        q = (z + .02) / .2323                               # beads in the sheet; the joint of the label lies in a groove
        if abs(z) < .84:
            r -= .016 * math.cos(2 * math.pi * q) + .004
        da = (a - math.radians(-62) + math.pi) % (2 * math.pi) - math.pi        # dent from the last landing
        g = math.exp(-(da / .30) ** 2 - ((z + .22) / .26) ** 2)
        r -= .17 * g - .030 * math.exp(-(da / .5) ** 2 - ((z + .22) / .45) ** 2)
        return (r * math.cos(a), r * math.sin(a), z)
    A = [2 * math.pi * i / n for i in range(n + 1)]
    skin(t, body, A, [-.92, -.84] + few(t, [-.717 + .0581 * i for i in range(25)], 2, 6) + [.84, .92], lambda a, z: PAPER if -.717 < z < .677 and t.lod < 2 else TIN, 60)
    for m in (-1, 1):                                       # rolled seams at both ends
        t.turn([(R - .06, m * .93), (R - .03, m * 1.0), (R + .02, m * .995), (R + .032, m * .94), (R, m * .91)][::m], TIN, n, caps=False, smooth=70)
    t.turn([(0, -.95), (R - .28, -.95), (R - .25, -.935), (R - .06, -.935)][::-1], TIN, n, caps=False)
    k = n // 2
    lift = (.006, .012, .035)[t.lod]
    for a in (-math.pi / 2, math.pi / 2):
        for name, z0, z1 in (("bean_lo", -.717, -.02), ("bean_up", -.02, .677)):
            band(t, name, lambda q, z: body(q, z, lift), a, a + math.pi, z0, z1, k, (12, 6, 2)[t.lod])
    # contents
    t.turn([(0, .93), (R * .5, .925), (R - .01, .88)][::-1], SAUCE, n, caps=False)
    t.turn([(R - .012, .80), (R - .05, .93)][::-1], TIN.dark(.8), n, caps=False)
    N = 18 if t.lod == 0 else 11
    for i in range(N):
        r, a = (R - .14) * math.sqrt((i + .5) / N), i * 2.4
        x, y = r * math.cos(a), r * math.sin(a)
        if x < -.12:
            continue
        with t.at(x, y, .925 + .12 * max(0, 1 - r / .5) + t.rnd.uniform(0, .03), yaw=t.rnd.uniform(0, 360), roll=t.rnd.uniform(-25, 25), pitch=t.rnd.uniform(-20, 20)), t.warp(lambda p: (p.x, p.y + 3.0 * p.x * p.x, p.z)):
            t.ball((0, 0, 0), .062, BEAN.dark(t.rnd.uniform(.7, 1.3)), 8, squash=(1.75, 1.05, .9))

    def drip(u, v):                                         # sauce over the edge
        z = .55 + .47 * v
        a = math.radians(24) + (u - .5) * (.13 + .21 * v * v) * min(1, v / .14) ** .5
        x, y, _ = body(a, min(.9, z), .016 + (.030 if z < .9 else .042) * math.sin(math.pi * u))
        return (x, y, z)
    t.grid(drip, 6, 7, SAUCE)
    # lid rolled up by a key
    W = lambda x: math.sqrt(max(0, (R - .05) ** 2 - x * x))      # noqa: E731
    x0 = -.28
    skin(t, lambda x, v: (x, W(x) * (2 * v - 1), .945), few(t, [-R + .05, -.63, -.55, -.42, x0], 2, 2), (0, .25, .5, .75, 1), TIN)
    P = []
    for i in range((40, 18, 8)[t.lod] + 1):             # spiral
        a = i / (40, 18, 8)[t.lod] * 2 * math.pi * 2.3
        r = .155 - .032 * a / (2 * math.pi)
        P.append((x0 + r * math.sin(a), .945 + .155 - r * math.cos(a)))
    L = len(P) - 1
    skin(t, lambda i, v: (P[i][0], (W(x0) - .09 * i / L + .01 * math.sin(i)) * (2 * v - 1), P[i][1]), range(L + 1), (0, 1), TIN, 50)
    skin(t, lambda i, v: (P[i][0] + (x0 - P[i][0]) * .05, (W(x0) - .09 * i / L) * (1 - 2 * v), P[i][1] + (1.10 - P[i][1]) * .05), range(L + 1), (0, 1), TIN.dark(.8), 50)
    t.rod((x0, -.86, 1.10), (x0, .80, 1.10), .028, STEEL, 8)
    t.tube([(x0, -.84, 1.10), (x0 - .15, -.98, 1.10), (x0 - .13, -1.20, 1.10), (x0 + .13, -1.20, 1.10), (x0 + .15, -.98, 1.10)], .030, STEEL, 8, bend=.09, closed=True)
    t.solid([p for z in (-1, 1) for p in ring(R, z, 10)])


# ================================================================== button
def striped_edge(t, w, h, b, z):
    """frame of warning stripes on a plate w x h around its middle, b wide"""
    for s in (-1, 1):
        t.decal("stripes", (0, s * (h - b) / 2, z), (s, 0, 0), (0, s, 0), w, b)
        t.decal("stripes", (s * (w - b) / 2, 0, z), (0, -s, 0), (s, 0, 0), h - 2 * b, b)


def mushroom(t, r, z):
    """the button itself on a collar: local z towards the viewer"""
    t.turn([(r * 1.42, z), (r * 1.42, z + .05), (r * 1.34, z + .08), (r * 1.14, z + .085), (r * 1.10, z + .05), (r * .8, z + .05)], STEEL, 36, caps=False, smooth=35)
    t.turn([(r * .80, z + .04), (r * .80, z + .12)], BLACKP, 24, caps=False)
    t.turn([(r * .78, z + .11), (r * .97, z + .115), (r, z + .135), (r, z + .17), (r * .96, z + .20), (r * .84, z + .228), (r * .62, z + .248), (r * .34, z + .258), (0, z + .262)], S("plastic", (.55, .012, .008), wear=0), 36, caps=False, smooth=70)


@model(1.9)
def camp_button(t):
    """big red button on a striped wall plate, 1.2 x 1.32 m, back at x = 0; its cage hangs open. For the command post or a bunker"""
    clean(t)
    with t.on((0, 0, 0), (0, 1, 0), (0, 0, 1)):             # local x to the right, y up, z off the wall
        t.plate(rect(-.60, .60, -.66, .66, .05), .045, SUN, e=.012)
        striped_edge(t, 1.14, 1.26, .13, .045)
        t.bolts([(a * .535, b * .595) for a in (-1, 1) for b in (-1, 1)], .032)
        t.plate(rect(-.42, .42, -.49, .21, .06), .09, IRON, e=.02, z=.045)
        with t.at(0, -.14, 0):
            mushroom(t, .225, .135)
        t.plate(rect(-.40, .40, .255, .625, .03), .018, WHITE, e=.006, z=.062)
        for a in (-.36, .36):
            t.rod((a, .44, .044), (a, .44, .064), .03, STEEL, 8)
        t.decal("c_druecken", (0, .44, .081), (1, 0, 0), (0, 1, 0), .72)
        # cage over the button, swung down: somebody has already been here
        for s in (-1, 1):
            t.rod((s * .30, -.505, .15), (s * .40, -.505, .15), .022, STEEL, 8)
            t.box(min(s * .345, s * .375), max(s * .345, s * .375), -.53, -.48, .125, .15, STEEL, e=.006)
        with t.at(0, -.505, .15, roll=-38):
            t.tube([(-.33, 0, 0), (-.33, .02, .36), (.33, .02, .36), (.33, 0, 0)], .016, SUN, 7, bend=.08)
            for x in (-.165, 0, .165):
                t.tube([(x, .0, .0), (x, .02, .36)], .010, SUN, 6)
            t.tube([(-.33, .01, .18), (.33, .01, .18)], .010, SUN, 6)


# ================================================================== lever
def floor_plate(t, w, d, st=SUN):
    t.box(-w / 2, w / 2, -d / 2, d / 2, 0, .035, st, e=.010, solid=False)
    for x in (-1, 1):
        for y in (-1, 1):
            bolt(t, (x * (w / 2 - .06), y * (d / 2 - .06), .035), (0, 0, 1), .022)


def handle(t, L, r0):
    """red lever along local z with latch and rod; L = length"""
    t.loft([[(x * r0 * 1.7 * k, y * r0 * .9 * k, z) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for z, k in ((-.05, 1), (L * .45, .85), (L - .34, .62))], RED, smooth=20)
    t.turn([(.030, L - .36), (.030, L - .30)], STEEL, 12)
    t.turn([(.034, L - .31), (.040, L - .29), (.034, L - .22), (.040, L - .15), (.034, L - .09), (.040, L - .03), (.032, L - .004), (0, L)], RUBBER, 14, caps=False)
    for z in (.62, .78):                                    # latch: rod, guides, spring, trigger
        t.box(.03, .085, -.018, .018, z * L - .012, z * L + .012, STEEL, e=.004)
    t.rod((.068, 0, .40), (.068, 0, L - .33), .009, STEEL, 6)
    spring(t, (.068, 0, .46), (.068, 0, .60 * L), .018, .004, 7, STEEL)
    t.tube([(.030, 0, L - .345), (.085, 0, L - .33), (.098, 0, L - .24), (.082, 0, L - .07)], .010, STEEL, 7, bend=.03)


def fan(a0, a1, r, n):
    return [(r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def warning(t, x, z):
    """sign on two stalks in front of the lever, leaning back"""
    for s in (-.19, .19):
        t.tube([(x, s, .03), (x, s, z - .10), (x - .02, s, z)], .011, STEEL, 7, bend=.03)
    with t.on((x + .005, 0, z), (0, 1, 0), (-.25, 0, 1)):
        t.plate(rect(-.31, .31, -.15, .15, .025), .012, SUN, e=.004)
        t.decal("c_ziehen", (0, 0, .012), (1, 0, 0), (0, 1, 0), .60, .275, lift=.003)


@model(1.6)
def camp_lever(t):
    """red floor lever in a toothed quadrant on a base plate, 1.4 m high, sign towards +x. For the command post or a bunker"""
    floor_plate(t, .96, .62)
    with t.at(0, 0, .15):
        n = (14, 7, 4)[t.lod]
        slot = fan(52, 128, .50, n) + fan(128, 52, .435, n)
        teeth = []
        for i in range(25 if t.lod == 0 else 9):
            a = 140 - 100 * i / (24 if t.lod == 0 else 8)
            teeth += [((.60 if i % 2 else .578) * math.cos(math.radians(a)), (.60 if i % 2 else .578) * math.sin(math.radians(a)))]
        o = teeth + [(.13, -.10), (-.13, -.10)]
        for s in t.sides():
            t.prism(o, .035, .055, IRON, e=.005, holes=[slot[::-1]])
            t.prism([(-.24, -.115), (.24, -.115), (.24, -.095), (.12, -.07), (-.12, -.07), (-.24, -.095)], .035, .20, IRON, e=.006)
            for x in (-.17, .17):
                bolt(t, (x, .13, -.085), (0, 0, 1), .020)
        t.rod((0, -.085, 0), (0, .085, 0), .045, STEEL, 14, e=.008)
        t.box(-.19, .19, -.061, -.055, .19, .255, WHITE, e=.002)
        t.decal("c_scale", (0, -.061, .2225), (1, 0, 0), (0, 0, 1), .37, .058, lift=.002)
        with t.at(pitch=-24):
            handle(t, 1.34, .034)
            t.box(-.012, .012, -.056, .056, .445, .49, STEEL, e=.003)
    warning(t, .37, .235)
