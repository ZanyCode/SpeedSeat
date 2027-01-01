"""Special models of the story campaign "Omas Stuhl": the flying seat, its spindles, the bean tin, the button and the lever."""
import math

import textures as TX
from kit import BLACKP, DECAL, LAMP, LAMPO, LAMPR, RED, RUBBER, S, STEEL, V, WHITE, inset, model, rect, soften
from vehicles_landing import spline
from vehicles_lorry import scuff

ALU = S("steel", (.95, .96, .97), wear=0)
IRON = S("plastic", (.10, .105, .11), wear=.8)            # enamel: smooth, worn at the edges only
SHELL = S("burlap", (.15, .155, .17), scale=.7, wear=0)     # woven carbon
LEATHER, WEAVE, OCHRE = S("cast", (.085, .086, .097), scale=.35, wear=0), S("canvas", (.16, .165, .18), wear=0), S("canvas", (.78, .36, .035), wear=0)
BELT, THREAD = S("canvas", (.66, .27, .025), wear=0), S("plastic", (.72, .60, .38), wear=0)
SUN = S("plastic", (.72, .43, .035), wear=.8)
POLISH, BRASS, GREASE = S("steel", (1, 1, 1), scale=6, wear=0), S("steel", (1, .50, .12), scale=8, wear=0), S("plastic", (.060, .040, .018), wear=0)
BLUE, GREEN = S("paint", (.05, .15, .42)), S("paint", (.05, .30, .09))
GLOW = S("plastic", (.10, .75, .35), 2, wear=0)
TIN = S("steel", (1, .99, .95), scale=5, wear=0)
PAPER, CREAM = S("plastic", (.72, .05, .03), wear=0), S("plastic", (.72, .64, .44), wear=0)      # print of the label and its back
SAUCE, BEAN = S("plastic", (.42, .085, .02), wear=0), S("plastic", (.34, .105, .035), wear=0)


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def ring(r, z, n):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]


def circle(r, n, x=0.0, y=0.0):
    return [(p[0] + x, p[1] + y) for p in ring(r, 0, n)]


def skin(t, P, us, vs, st, smooth=55, worn=None):
    """curved sheet over P(u, v) at the given u and v (outside = du x dv); st(u, v) -> surface of a face"""
    t.begin()
    G = [[V(P(u, v)) for v in vs] for u in us]
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1):
            s = st((us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2) if callable(st) else st
            t.poly([G[i][j], G[i + 1][j], G[i + 1][j + 1], G[i][j + 1]], s, smooth=smooth, worn=worn((us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2) if worn else 0)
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
        t.turn([(r * .92, z0), (r * .92, z1)], st.but(scale=8), 26)
        return
    m = t.seg(36)
    n = round((z1 - z0) / pitch) * m
    at = lambda i, q, f: V((q * math.cos(2 * math.pi * i / m), q * math.sin(2 * math.pi * i / m), min(z1, max(z0, z0 + pitch * (i / m + f - 1)))))      # noqa: E731
    side = st.but(col=tuple(c * .80 for c in st.col))
    wave = lambda i, a: a * (math.sin(2 * math.pi * i / m * 2.27) + .6 * math.sin(2 * math.pi * i / m * 5.13 + 1))      # noqa: E731
    k = 2 * math.pi * r / m                        # streaks of the steel run along the thread

    def prof(i):
        """grease lies thick in the groove, its edge creeps up the flanks; the upper flank carries the load and is rubbed bright"""
        g, h = .815 + wave(i, .018), .80 + wave(i + 9, .016)
        return [(r * g, .17 * (g - .74) / .26), (r * .975, .155), (r, .185), (r, .485), (r * .975, .515), (r * h, .50 + .17 * (1 - h) / .26), (r * (.775 + wave(i + 4, .006)), .84), (r * g, 1 + .17 * (g - .74) / .26)]
    sts = (side, st, st, st, side, core, core)
    t.begin()
    for i in range(n + m):
        A, B = prof(i), prof(i + 1)
        for j, s in enumerate(sts):
            q = [at(i, *A[j]), at(i + 1, *B[j]), at(i + 1, *B[j + 1]), at(i, *A[j + 1])]
            if (q[0] - q[3]).length + (q[1] - q[2]).length > 1e-4:
                t.poly(q, s, smooth=50, uv=[(a * k / (TX.TILE[s.sl] * 5), b * .05 + .11 * j) for a, b in ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1))])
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


def puff(u, v, v0, step):
    """wings are sewn from stuffed panels, with a few creases across them"""
    a = abs(u)
    return (.060 * abs(math.sin(math.pi * (v - v0) / step)) ** .55 + .014 * math.sin(v * 11 + 5 * math.sin(a * 9))) * ease((a - SPLIT - .03) / .12) * ease((1 - a) / .10)


def back(u, z):
    x, w, b = curve(BACK, z)
    return V((x - wing(u, b) - puff(u, z, 4.42, .84) * ease((7.4 - z) / .3) - (.02 + .055 * pleat(z, 4.0, 7.36, .42)) * ease((SPLIT - abs(u)) / .10), u * w, z + .06 * wing(u, b)))


def pan(u, x):
    z, w, b = curve(PAN, x)
    return V((x, u * w, max(3.60, z + wing(u, b) + puff(u, x, -1.46, .88) * ease((x + 2.3) / .4) + (.02 + .050 * pleat(x, -1.9, 1.18, .44)) * ease((SPLIT - abs(u)) / .10))))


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
    scuff = lambda u, v: .38 if .66 < abs(u) < .86 else 0      # noqa: E731

    def col(u, v):
        a = abs(u)
        return LEATHER if a > SPLIT else OCHRE if .30 < a < .42 else WEAVE
    skin(t, back, us[::-1], zs, lambda u, z: LEATHER if z > 7.40 else col(u, z), worn=scuff)
    skin(t, lambda x, u: pan(u, x), xs, us, lambda x, u: col(u, x), worn=lambda x, u: scuff(u, x))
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


def seams(t):
    """cross seams of the wings with their stitches, and a patch that somebody has sewn on"""
    def stitches(at, n, w=.012):
        t.begin()
        for j in range(n):
            p, q, r = at((j + .2) / n), at((j + .75) / n), at((j + .5) / n)
            d = (q[0] - p[0]).normalized()
            m = r[1].cross(d) * w
            t.poly([p[0] - m, q[0] - m, q[0] + m, p[0] + m], THREAD)
        t.end()
    for P, sg, vs in ((back, "x", (4.42, 5.26, 6.10, 6.94)), (pan, "z", (-1.46, -.58, .30))):
        for v in vs:
            for s in (-1, 1):
                at = lambda u, dv, h: (P(s * u, v + dv) + normal(P, s * u, v + dv, sg) * h, normal(P, s * u, v + dv, sg))      # noqa: E731
                n = (12, 5, 2)[t.lod]
                t.tube([at(.60 + .32 * i / n, 0, .0)[0] for i in range(n + 1)], [.006] + [.020] * (n - 1) + [.006], LEATHER.dark(.45), 5)
                if t.lod == 0:
                    for o in (-.07, .07):
                        stitches(lambda k: at(.60 + .32 * k, o, .016), 11)
    for s, v0, v1, st in ((1, 5.42, 5.90, S("burlap", (.60, .10, .05), scale=.5, wear=0)), (-1, 4.60, 5.06, S("burlap", (.10, .28, .45), scale=.5, wear=0))):
        at = lambda u, v, h: (back(s * u, v) + normal(back, s * u, v, "x") * h, normal(back, s * u, v, "x"))      # noqa: E731
        t.grid(lambda a, b: at(.70 + .13 * (a if s < 0 else 1 - a), v0 + (v1 - v0) * b, .022)[0], 5, 5, st)
        if t.lod == 0:
            for f in (lambda k: at(.706 + .118 * k, v0 + .03, .034), lambda k: at(.706 + .118 * k, v1 - .03, .034), lambda k: at(.708, v0 + (v1 - v0) * k, .034), lambda k: at(.822, v0 + (v1 - v0) * k, .034)):
                stitches(f, 7, .014)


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
    for z in (7.78, 7.92, 8.06, 8.20):                      # pressed ribs, joint of the two halves of the shell, rivets round the edge
        t.tube([shell(-.50 + .1 * i, z) for i in range(11)], [.01] + [.045] * 9 + [.01], IRON, 6)
    for z in (4.72, 6.28):
        t.tube([shell(-.97 + .097 * i, z) for i in range(21)], .022, BLACKP, 5)
        for i in range(12):
            u = -.88 + .16 * i
            p = shell(u, z + .10)
            bolt(t, p, (1, u * .6, 0), .028)
    for s in (-1, 1):
        for i in range(13):
            z = 4.2 + .38 * i
            bolt(t, shell(s * .93, z), (.75, s * .66, 0), .032)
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
        with t.on((1.13, 1.768, 3.24), (-1, .087, 0), (0, 0, 1)):
            t.plate(rect(-.80, .80, -.15, .15, .03), .016, SUN, e=.005)
            t.decal("c_wunder", (0, 0, .016), (1, 0, 0), (0, 1, 0), 1.5, .27)
            t.bolts([(a, b) for a in (-.775, .775) for b in (-.11, .11)], .018, h=.03)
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
        cushions(t), seams(t), hard_parts(t), belts(t), wheel(t), pedals(t), frame(t), plumbing(t, top), extras(t)
        for s in t.sides():
            socket(t, -2.3, 1.90, 3.08)
            nozzle(t, 2.3, 1.48, top)
            nozzle(t, -3.74, .95, top)
        socket(t, 2.25, 0, 2.91)
        t.solid([(x, y, z) for x in (-2.42, 1.9) for y in (-1.9, 1.9) for z in (3.07, 4.3)])
        t.solid([(x, y, 4.0) for x in (.8, 1.8) for y in (-1.5, 1.5)] + [(x, y, 7.3) for x in (1.2, 2.6) for y in (-1.7, 1.7)] + [(x, y, 9.36) for x in (2.3, 3.0) for y in (-.7, .7)])
        t.solid([(x, y, z) for x in (-5.05, -3.0) for y in (-1.15, 1.15) for z in (2.9, 4.9)])


# ================================================================== spindle
def motor(t, n):
    """upright motor on the +x side of the foot: fins, fan cover with grille, terminal box; its cable goes into the foot"""
    enamel = S("plastic", (.085, .15, .18), wear=.8)
    t.plate(soften([(.60, -.30), (1.34, -.30), (1.56, -.12), (1.56, .12), (1.34, .30), (.60, .30)], .08), .05, SUN, e=.012)
    # gear case between motor and spindle: two cast halves, bolted together round their flange
    def case(o):
        a = [math.radians(-100 + 200 * i / 14) for i in range(15)]
        return [(.34, -.47 - o)] + [(1.16 + (.40 + o) * math.cos(q), (.40 + o) * math.sin(q)) for q in a] + [(.34, .47 + o)]
    CAST_ = S("paint", (.052, .066, .070), wear=.8)
    t.plate(case(.0), .17, CAST_, e=.020, z=.235)
    t.plate(case(.045), .040, CAST_.dark(1.25), e=.008, z=.325)
    t.plate(case(-.005), .13, CAST_, e=.030, z=.365)
    for i in range(0 if t.lod else 17):
        q = case(.018)[i]
        if q[0] > .64:
            bolt(t, (q[0], q[1], .365), (0, 0, 1), .018)
    for s in (-1, 1):
        for x in (.72, .90):
            bolt(t, (x, s * (.455 - .11 * (x - .34)), .365), (0, 0, 1), .018)
            with t.on((x + .09, s * (.455 - .11 * (x - .25)), .30), (0, s, 0), (0, 0, 1)):      # ribs below the flange
                t.plate([(-.03, -.06), (.02, -.06), (.05, .024), (-.03, .024)], .022, CAST_, z=-.011, e=.004)
    with t.on((.745, 0, .494), (0, 1, 0), (-1, 0, 0)):                # window on the gear wheels: bright brass behind a bolted ring
        t.turn([(.128, 0), (.128, .016), (.116, .022), (.096, .022), (.092, .004)], STEEL, 32, caps=False)
        t.turn([(.094, .003), (0, .003)], GREASE, 24, caps=False)
        for x, r, n_ in ((-.030, .060, 14), (.062, .030, 8)):
            o = [(x + r * (1.16 if i % 4 in (1, 2) else .92) * math.cos(2 * math.pi * (i + .5) / (4 * n_)), r * (1.16 if i % 4 in (1, 2) else .92) * math.sin(2 * math.pi * (i + .5) / (4 * n_))) for i in range(4 * n_)]
            t.plate(o, .010, BRASS, z=.004, e=.002, back=False)
            with t.at(x, 0, .014):
                t.turn([(r * .35, 0), (r * .35, .006), (0, .007)], STEEL, 12, caps=False)
        for a in range(6 if t.lod == 0 else 0):
            bolt(t, (.106 * math.cos(a * 1.047), .106 * math.sin(a * 1.047), .021), (0, 0, 1), .008)
    for s in (-1, 1):
        t.decal("run_oil", (1.02, s * .46, .27), (-s, 0, 0), (0, 0, 1), .22, .14, bend=True)
    with t.at(1.16, 0, 0):
        for a in (-.9, .9):
            bolt(t, (.34 * math.cos(a), .34 * math.sin(a), .05), (0, 0, 1), .032)
        if t.lod == 2:
            t.turn([(.38, .04), (.38, 1.10), (.28, 1.18)], enamel, 15)
        else:
            t.turn([(.27, .04), (.33, .05), (.345, .08), (.345, .20), (.32, .24), (.315, .27)], enamel, 40, caps=False)
            t.turn([(.31, .20), (.31, 1.0)], enamel.dark(.6), 32, caps=False)
        t.turn([(.36, .49), (.395, .492), (.405, .50), (.405, .535), (.395, .545), (.36, .547)], SUN, 40, caps=False, smooth=30)        # clamp of the arm
        for i in range(36 if t.lod == 0 else 0):
            a = 2 * math.pi * i / 36
            with t.on((0, 0, 0), (math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0)):
                t.box(.30, .392, -.009, .009, .547, .985, enamel, e=0, skip=("x-",))
        t.turn([(.36, .97), (.395, .975), (.405, .99), (.405, 1.09), (.395, 1.13), (.37, 1.163), (.335, 1.18), (.30, 1.18), (.29, 1.165), (.29, 1.12), (0, 1.12)], enamel, 40, caps=False, smooth=50, sts=[enamel] * 8 + [BLACKP] * 2)
        t.turn([(.406, 1.03), (.410, 1.035), (.410, 1.065), (.406, 1.07)], RED, 40, caps=False)
        for r in (.10, .16, .22, .28) if t.lod == 0 else ():     # grille of the fan
            t.tube([(x, y, 1.168) for x, y, _ in ring(r, 0, 24)], .008, POLISH, 4, closed=True)
        for i in range(6):
            a = math.pi / 3 * i
            t.rod((0, 0, 1.158), (.31 * math.cos(a), .31 * math.sin(a), 1.158), .009, POLISH, 5)
            bolt(t, (.34 * math.cos(a + .5), .34 * math.sin(a + .5), 1.178), (0, 0, 1), .014)
        t.turn([(.06, 1.15), (.06, 1.175), (.045, 1.183), (0, 1.185)], RED, 16, caps=False)
        # terminal box with lid and cable
        t.box(-.15, .15, .30, .49, .60, .90, enamel, e=.02)
        t.box(-.165, .165, .49, .525, .585, .915, SUN, e=.012)
        for x in (-.135, .135):
            for z in (.615, .885):
                bolt(t, (x, .525, z), (0, 1, 0), .012)
        t.decal("s_24v", (0, .526, .80), (-1, 0, 0), (0, 0, 1), .24)
        t.decal("c_type", (0, .526, .685), (-1, 0, 0), (0, 0, 1), .20, lift=.005)
        t.rod((-.07, .41, .61), (-.07, .41, .53), .042, STEEL, 12)
    a, b = V((.50, .44, .36)), V((.70, .60, .36))
    t.tube([(1.09, .41, .56), (1.09, .42, .40), (1.06, .52, .20), (.90, .66, .22), b, a], .026, RUBBER, 10, bend=.12)
    t.rod(a, a.lerp(b, .45), .045, STEEL, 12, e=.006)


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
        for i in range(6):                                  # ribs of the casting
            a = math.pi / 3 * i + math.pi / 6
            with t.on((0, 0, 0), (math.cos(a), math.sin(a), 0), (0, 0, 1)):
                t.plate([(.60, .53), (.70, .50), (.70, .56), (.645, .74), (.52, .87), (.40, .90), (.40, .84)], .05, SUN, z=-.025, e=.012)
        for s in t.sides():                                 # filler plug for the oil
            with t.on((0, .645, .60), (-1, 0, 0), (0, -.28, 1)):
                t.turn([(.075, -.02), (.075, .03), (.06, .04), (.06, .035)], STEEL, 24, caps=False)
                t.turn([(.055, .03), (.045, .075), (0, .08)], BRASS, 6, caps=False, smooth=0)
            t.decal("s_oel", (-.20, .59, .68), (-1, -.3, 0), (0, -.5, 1), .22, bend=True, lift=.01)
        motor(t, n)
        coil(t, .262, .94, 3.62, .235, POLISH.but(scale=1), GREASE)
        t.turn([(.27, .95), (.36, .955), (.38, .98), (.38, 1.03), (.35, 1.06), (.27, 1.07)], RUBBER, 36, smooth=40)        # wiper at the foot
        m = (48, 20, 8)[t.lod]                              # what it wiped off: a roll of old grease that runs down over the foot
        blobs = lambda a, k: 1 + k * (math.sin(3 * a + 1) + .7 * math.sin(7 * a) + .5 * math.sin(13 * a + 2))      # noqa: E731
        t.loft([[(q * blobs(a, k) * math.cos(a), q * blobs(a, k) * math.sin(a), z + dz * math.sin(5 * a)) for a in [2 * math.pi * i / m for i in range(m)]]
                for q, k, z, dz in ((.345, .015, 1.050, 0), (.335, .02, 1.085, .006), (.300, .02, 1.112, .010), (.240, .01, 1.118, .010), (.195, 0, 1.10, 0))], GREASE, smooth=80, caps=(False, False))
        slope = [(.345, 1.075), (.386, 1.03), (.392, .965), (.392, .895), (.43, .868), (.485, .848), (.525, .80), (.565, .755), (.592, .655), (.624, .565)]
        for i, (a, e) in enumerate(((31, 8), (52, 5), (112, 6), (163, 8), (181, 4), (232, 9), (296, 5), (325, 7))):      # drips, thick at the end
            p = [((q + .002) * math.cos(math.radians(a + 1.5 * math.sin(j + i))), (q + .002) * math.sin(math.radians(a + 1.5 * math.sin(j + i))), z) for j, (q, z) in enumerate(slope[:e])]
            w = .008 + .004 * (i % 3)
            t.tube(spline(p, 2), [w * (2.2 if j == 0 else .9 + .1 * math.sin(j) if j < 2 * e - 4 else (1.15, 1.35, .7)[j - 2 * e + 4]) for j in range(2 * e - 1)], GREASE, 9)
        # lock nut of brass: six flats, corners turned off above and below
        flats = [(.455 * math.cos(math.pi / 3 * i), .455 * math.sin(math.pi / 3 * i)) for i in range(6)]
        if t.lod < 2:
            hexa = soften(flats, .05, 4)
            t.loft([[(x * f, y * f, z) for x, y in hexa] for z, f in ((2.90, .80), (2.925, .965), (2.945, 1), (3.075, 1), (3.095, .965), (3.115, .80))], BRASS, smooth=32)
            for i in range(6):
                a = math.pi / 3 * (i + .5)
                with t.on((.394 * math.cos(a), .394 * math.sin(a), 3.01), (-math.sin(a), math.cos(a), 0), (0, 0, 1)):
                    t.decal("m_scuff", (0, 0, .002), (1, 0, 0), (0, 1, 0), .38, .12)
        else:
            t.turn([(.27, 2.93), (.445, 2.95), (.445, 3.07), (.27, 3.10)], BRASS, 15)
        # head: wiper, cast barrel with ribs up to the flange that is screwed to the seat
        n0 = len(t.F)
        t.turn([(.27, 3.10), (.34, 3.11), (.35, 3.13), (.35, 3.20), (.34, 3.23), (.27, 3.23)], RED, 36, smooth=40)
        nut = [(.30, 3.20), (.385, 3.20), (.410, 3.215), (.418, 3.245), (.410, 3.275), (.40, 3.29), (.425, 3.66), (.455, 3.700), (.58, 3.715), (.605, 3.735), (.605, 3.85), (.58, 3.875), (.44, 3.885), (.40, 3.90), (.40, 3.985), (.385, 4.0), (.31, 4.0), (.295, 3.985), (.295, 3.93), (0, 3.93)]
        t.turn(nut if t.lod < 2 else [(.41, 3.22), (.42, 3.66), (.605, 3.72), (.605, 3.85), (.40, 4.0)], SUN, 40, smooth=35)
        t.turn([(.262, 3.92), (.262, 3.96), (.235, 3.985), (.05, 3.985), (.03, 3.965), (0, 3.965)], POLISH, 28, caps=False, smooth=40)      # upper end of the spindle
        for i in range(9):
            a = 2 * math.pi * (i + .5) / 9
            if i % 3 == 1:                                  # every third one gives way to the name plate
                P = lambda u, z: ((.462 + .012 * (z - 3.47)) * math.cos(u), (.462 + .012 * (z - 3.47)) * math.sin(u), z)      # noqa: E731
                w = .62
                with t.at(0, 0, 0, yaw=math.degrees(a)):
                    t.turn([(.40, 3.325), (.452, 3.330), (.460, 3.340), (.460, 3.600), (.452, 3.610), (.40, 3.615)], BLACKP, 24, caps=False, arc=(-math.degrees(w) - 3, math.degrees(w) + 3))
                    for u in (-w - .05, w + .05):           # its thick ends with a screw each
                        with t.at(0, 0, 0, yaw=math.degrees(u)):
                            t.box(.40, .470, -.030, .030, 3.33, 3.61, SUN, e=.010)
                            for z in (3.38, 3.56):
                                bolt(t, (.470, 0, z), (1, 0, 0), .014)
                band(t, "c_speedseat", lambda u, z: P(u, z), a - w, a + w, 3.335, 3.605, 14)
                continue
            with t.on((0, 0, 0), (math.cos(a), math.sin(a), 0), (0, 0, 1)):
                t.plate(soften([(.38, 3.28), (.440, 3.28), (.455, 3.42), (.50, 3.60), (.585, 3.69), (.585, 3.74), (.38, 3.74)], .03, 2), .046, SUN, z=-.023, e=.012)
        scuff(t, n0, .05)
        for i in range(12):                                 # screws of the flange, with their nuts above
            a = math.pi / 6 * i + .087
            if t.lod == 0:
                with t.at(.535 * math.cos(a), .535 * math.sin(a), 0):
                    t.turn([(.046, 3.712), (.046, 3.700), (.032, 3.700), (.032, 3.668), (.026, 3.662), (0, 3.662)], STEEL, 6, caps=False, smooth=0)
                    t.turn([(.040, 3.872), (.040, 3.886), (.030, 3.886), (.030, 3.912), (.016, 3.914), (.016, 3.930), (0, 3.932)], STEEL, 6, caps=False, smooth=0)
        c, q = math.cos(.35), math.sin(.35)
        t.rod((.40 * c, .40 * q, 3.245), (.475 * c, .475 * q, 3.245), .020, BRASS, 10)      # grease nipple
        t.ball((.487 * c, .487 * q, 3.245), .020, BRASS, 10)
        t.solid([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (0, 4)])


# ================================================================== bean tin
@model(2.9)
def camp_tin(t):
    """oversized bean tin, body 2 m high, origin in its middle, lid rolled up with its key, dented. Lies about or is thrown"""
    clean(t)
    R, n = .72, (40, 24, 12)[t.lod]

    def body(a, z, lift=0.0):
        r, q = R + lift, (abs(z) - .715) / .095
        if 0 < q < 2:                                       # beads in the sheet, above and below the paper
            r -= .024 * math.sin(math.pi * q) ** 2
        da = (a - math.radians(-62) + math.pi) % (2 * math.pi) - math.pi        # dent from the last landing
        r -= (.13 if t.lod < 2 else 0) * math.exp(-(da / .36) ** 2 - ((z + .22) / .30) ** 2) - .022 * math.exp(-(da / .6) ** 2 - ((z + .22) / .5) ** 2)
        return (r * math.cos(a), r * math.sin(a), z)
    A = [2 * math.pi * i / n for i in range(n + 1)]
    Z0, Z1 = -.708, .700                                    # edges of the label
    bare = lambda a, z: z < -.28 and ((a + math.pi / 2) % math.pi) / math.pi < .19      # noqa: E731, corner torn off
    bead = few(t, [.715 + .0238 * i for i in range(9)], 2, 8)
    rows = [-.925] + [-z for z in bead[::-1]] + few(t, [Z0 + (Z1 - Z0) * i / 12 for i in range(13)], 3) + bead + [.925] if t.lod < 2 else [-.925, .925]
    skin(t, body, A, rows, lambda a, z: PAPER if Z0 < z < Z1 and t.lod < 2 and not bare(a, z) else TIN, 80)
    for m in (-1, 1):                                       # rolled seams at both ends
        if t.lod == 2:
            t.turn([(R - .06, m * .93), (R, m * 1.0), (R + .036, m * .92)][::m], TIN, 34, caps=False, smooth=80)
            continue
        t.turn([(R - .06, m * .93), (R - .045, m * .975), (R - .02, m * .997), (R + .008, m * .998), (R + .030, m * .98), (R + .036, m * .95), (R + .022, m * .922), (R, m * .91)][::m], TIN, n, caps=False, smooth=80)
    t.turn([(0, -.95), (R - .28, -.95), (R - .25, -.935), (R - .06, -.935)][::-3 if t.lod else -1], TIN, n, caps=False)
    lift = (.006, .012, .035)[t.lod]
    zm = (Z0 + Z1) / 2
    for a in (-math.pi / 2, math.pi / 2):
        for name, z0, z1 in (("bean_lo", Z0, zm), ("bean_up", zm, Z1)):
            band(t, name, lambda q, z: body(q, z, lift), a, a + math.pi, z0, z1, n // 2, (6, 2, 1)[t.lod])      # the far ones stay below what thin() allows, it would tear the picture

        def curl(u, v):                                     # paper rolled up along the tear
            k = (.05 + .10 * u, .775 + .17 * u)
            p, c = V(body(a + math.pi * k[0], Z1 + (Z0 - Z1) * k[1], .008)), .015 + .007 * u + .003 * math.sin(9 * u)
            o = V((p.x, p.y, 0)).normalized()
            d = (V((0, 0, -.6)) + o.cross(V((0, 0, 1))) * .8).normalized()
            return p + d * c * math.sin(4.6 * v) + o * c * (1 - math.cos(4.6 * v))
        t.grid(curl, 8, 8, CREAM, smooth=80) if t.lod == 0 else None
    # contents: beans half sunk in sauce
    t.turn([(0, .985), (.22, .98), (.44, .955), (R - .06, .93), (R - .01, .90)][::-1 if t.lod < 2 else -2], SAUCE, n, caps=False, smooth=80)
    N = (26, 5, 0)[t.lod]
    for i in range(N):
        r, a = (R - .15) * math.sqrt((i + .5) / N), i * 2.4
        x, y = r * math.cos(a), r * math.sin(a)
        if x < -.12:
            continue
        with t.at(x, y, .985 - .10 * (r / R) ** 2 + t.rnd.uniform(0, .025), yaw=t.rnd.uniform(0, 360), roll=t.rnd.uniform(-20, 20), pitch=t.rnd.uniform(-12, 12)), t.warp(lambda p: (p.x, p.y + 3.2 * p.x * p.x, p.z)):
            t.turn([(.062 * math.sin(q) ** .8 if 0 < k < 6 else 0, -.108 * math.cos(q)) for k, q in [(k, math.pi * k / 6) for k in range(7)]], BEAN.dark(t.rnd.uniform(.8, 1.35)), 10, axis="x", caps=False, smooth=85)

    def drip(a, low, w, pinch):
        """sauce that ran over the edge: thin skin, thick drop at its end"""
        Q = [(R - .13, .93), (R - .06, .985), (R - .01, 1.010), (R + .03, 1.0), (R + .046, .95), (R + .022, .88), (R + .010, .80)]
        Q += [(R + .010, .80 + (low - .80) * i / 8) for i in range(1, 9)]
        m = len(Q) - 1

        def f(u, v):
            i = min(m, round(v * m))
            p, q = Q[max(0, i - 1)], Q[min(m, i + 1)]
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            nr, nz = (p[1] - q[1]) / d, (q[0] - p[0]) / d
            b = min(1, max(0, (i - 6) / (m - 6)))           # 0..1 along the drop
            k = (1.7 - .7 * min(1, i / 6)) * (1 - pinch * ease(b / .5) + (pinch + .15) * ease((b - .45) / .35)) * (max(0, 1 - ((b - .80) / .20) ** 2) ** .5 if b > .80 else 1)
            h = (.018 + .034 * ease((b - .4) / .4)) * (k if b > .80 else 1)
            c, s = math.cos(math.pi * u), math.sin(math.pi * u)
            r, z = Q[i][0] + nr * h * s, Q[i][1] + nz * h * s
            g = a + w * k * c / R
            if z < .80:
                e = V(body(g, z))
                r += math.hypot(e.x, e.y) - R
            return (r * math.cos(g), r * math.sin(g), z)
        t.grid(f, 8, m, SAUCE, smooth=85) if t.lod < 2 else None
    drip(math.radians(63), .18, .062, .45)
    drip(math.radians(48), .66, .045, .15)
    drip(math.radians(-20), .74, .050, .05)
    # lid rolled up by a key
    W = lambda x: math.sqrt(max(0, (R - .05) ** 2 - x * x))      # noqa: E731
    x0 = -.28
    skin(t, lambda x, v: (x, W(x) * (2 * v - 1), .945), few(t, [-R + .05, -.63, -.55, -.42, x0], 2, 2), (0, .25, .5, .75, 1), TIN, 80)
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
    t.turn([(r * 1.44, z), (r * 1.44, z + .035), (r * 1.42, z + .052), (r * 1.37, z + .064), (r * 1.30, z + .068), (r * 1.17, z + .068), (r * 1.12, z + .062), (r * 1.10, z + .05), (r * 1.10, z + .01), (r * .8, z + .01)], POLISH, 56, caps=False, smooth=50)
    t.turn([(r * 1.10, z + .03), (r * 1.03, z + .055), (r * .96, z + .03), (r * .90, z + .055), (r * .80, z + .05), (r * .80, z + .12)], RUBBER, 36, caps=False, smooth=70)      # rubber bellows
    t.turn([(r * .78, z + .11), (r * .97, z + .115), (r, z + .135), (r, z + .17), (r * .96, z + .20), (r * .84, z + .228), (r * .62, z + .248), (r * .34, z + .258), (0, z + .262)], S("plastic", (.55, .012, .008), wear=0), 48, caps=False, smooth=70)


def slotted(t, x, y, z, r):
    """round screw head with a slot"""
    with t.at(x, y, z, yaw=t.rnd.uniform(0, 180)):
        t.turn([(r, 0), (r, r * .3), (r * .7, r * .55), (0, r * .6)], STEEL, 10, caps=False)
        t.box(-r * .8, r * .8, -r * .12, r * .12, r * .5, r * .64, BLACKP, e=0) if t.lod == 0 else None


def button_back(t):
    """what nobody should see: folded rim, ribs, housing of the switch, cable box; local z away from the front"""
    for s in (-1, 1):
        t.box(min(s * .585, s * .545), max(s * .585, s * .545), -.645, .645, -.005, .045, SUN, e=.008)
        t.box(-.545, .545, min(s * .645, s * .605), max(s * .645, s * .605), -.005, .045, SUN, e=.008)
        for y in (-.44, .44):                               # brackets with their screws
            t.plate(soften([(s * .30, y - .05), (s * .545, y - .05), (s * .545, y + .05), (s * .30, y + .05)], .02), .020, STEEL, z=.030, e=.004)
            with t.at(s * .36, y, .050):
                t.bolts([(.0001, 0), (s * .11, 0)], .024, n=6, h=.018)
    for y in (-.50, .18):
        t.box(-.545, .545, y - .035, y + .035, -.005, .035, SUN, e=.010)
    with t.at(0, -.14, 0):
        t.turn([(.245, -.005), (.245, .030), (.225, .050), (.10, .055), (.10, .075), (.085, .085), (0, .085)], IRON, 36, caps=False, smooth=40)
        t.bolts([(.20 * math.cos(a), .20 * math.sin(a)) for a in (.4, 1.45, 2.5, 3.54, 4.6, 5.63)], .016, h=.062)
    t.box(-.20, .16, .27, .52, -.005, .075, S("plastic", (.30, .32, .31), wear=.8), e=.012)
    t.box(-.21, .17, .26, .53, .072, .084, S("plastic", (.30, .32, .31), wear=.8), e=.005)
    for x in (-.185, .145):
        for y in (.285, .505):
            slotted(t, x, y, .084, .014)
    t.decal("s_24v", (-.02, .43, .084), (1, 0, 0), (0, 1, 0), .22)
    t.decal("c_type", (-.02, .345, .084), (1, 0, 0), (0, 1, 0), .18)
    for x, y, st in ((-.11, -.06, RED), (-.05, -.08, RUBBER), (.05, -.07, BLUE)):          # cables from the box to the switch
        t.rod((x, .262, .038), (x, .235, .038), .022, STEEL, 10)
        t.tube([(x, .25, .038), (x * 1.5, .16, .050), (x * 1.4, .06, .068), (x * .4, y, .070)], .012, st, 7, bend=.06)
    t.tube([(.16, .40, .035), (.28, .40, .035), (.45, .32, .035), (.47, .0, .035), (.47, -.60, .030)], .020, RUBBER, 10, bend=.10)
    for y in (-.05, -.34):
        t.box(.435, .505, y - .015, y + .015, -.003, .060, STEEL, e=.004)


def cage(t):
    """wire cage over the button, hinged at its lower edge and folded down; a chain holds it. Somebody has already been here"""
    hy, hz = -.535, .100
    for s in (-1, 1):
        t.box(s * .24 - .055, s * .24 + .055, hy - .055, hy - .010, .043, .060, STEEL, e=.004)      # leaf on the plate, its knuckle, pin
        t.box(s * .24 - .055, s * .24 + .055, hy - .028, hy - .008, .050, hz, STEEL, e=.004)
        for k in (-1, 0, 1):
            t.rod((s * .24 + k * .040 - .018, hy, hz), (s * .24 + k * .040 + .018, hy, hz), .021, STEEL if k else SUN, 12, e=.003)
    with t.on((0, hy, hz), (1, 0, 0), (0, -.10, 1)):        # lying open: local y away from the wall, local z up
        for s in (-1, 1):
            t.box(s * .24 - .018, s * .24 + .018, .005, .05, -.008, .008, SUN, e=.003)
        loop = lambda w, a, b, z: [(-w, a, z), (w, a, z), (w, b, z), (-w, b, z)]      # noqa: E731
        t.tube(loop(.33, .045, .60, 0), .016, SUN, 8, bend=.06, closed=True)
        for x in (-.22, -.11, 0, .11, .22):
            t.tube([(x, .045, 0), (x, .065, -.11), (x, .58, -.11), (x, .60, 0)], .009, SUN, 6, bend=.05)
        for y in (.16, .27, .38, .49):
            t.tube([(-.33, y, 0), (-.31, y, -.11), (.31, y, -.11), (.33, y, 0)], .009, SUN, 6, bend=.05)
        t.box(-.04, .04, .600, .665, -.006, .006, STEEL, e=.003)        # hasp with an open padlock
        t.box(-.035, .035, .628, .652, -.095, -.040, BRASS, e=.006)
        t.tube([(-.020, .640, -.045), (-.020, .640, .020), (.020, .640, .020), (.020, .640, -.018)], .0065, POLISH, 7, bend=.018)
    a, b = V((.47, -.20, .055)), V((.335, hy - .035, hz + .33))      # chain from the plate to the rim of the cage
    bolt(t, (a.x, a.y, .045), (0, 0, 1), .022)
    n = (16, 6, 2)[t.lod]
    P = [a.lerp(b, i / n) - V((0, .10 * math.sin(math.pi * i / n), 0)) for i in range(n + 1)]
    for i, (p, q) in enumerate(zip(P[:-1], P[1:])):
        if t.lod:
            t.rod(p, q, .008, STEEL, 4)
            continue
        d, side = (q - p).normalized(), V((1, 0, 0)) if i % 2 else V((0, 1, 0))
        w, L = d.cross(side).normalized() * .011, (q - p).length / 2 + .005
        t.tube([(p + q) / 2 + d * L * math.cos(k) + w * math.sin(k) for k in [math.pi / 4 * (h + .5) for h in range(8)]], .0045, STEEL, 4, closed=True)


@model(1.9)
def camp_button(t):
    """big red button on a striped wall plate, 1.2 x 1.32 m, back at x = 0 (ribs and cables stick 9 cm into the wall); its cage is folded down. For the command post or a bunker"""
    clean(t)
    with t.on((0, 0, 0), (0, 1, 0), (0, 0, 1)):             # local x to the right, y up, z off the wall
        t.plate(rect(-.60, .60, -.66, .66, .05), .045, SUN, e=.012)
        striped_edge(t, 1.14, 1.26, .13, .045)
        for a in (-1, 1):
            for b in (-1, 1):
                bolt(t, (a * .535, b * .595, .046), (0, 0, 1), .026)
        t.plate(rect(-.42, .42, -.49, .21, .06), .09, IRON.but(col=(.15, .16, .165)), e=.02, z=.045)
        with t.at(0, -.14, 0):
            mushroom(t, .225, .135)
            for i in range(8):
                a = math.pi / 4 * i + .2
                slotted(t, .278 * math.cos(a), .278 * math.sin(a), .202, .011)
        for a in (-.375, .375):
            for b in (-.445, .165):
                slotted(t, a, b, .135, .018)
        with t.at(-.345, .03, .135):                        # lamp: ready
            t.turn([(.036, 0), (.036, .012), (.029, .016), (.027, .012)], POLISH, 20, caps=False)
            t.turn([(.028, .010), (.026, .030), (.016, .040), (0, .043)], LAMPR, 20, caps=False)
        t.plate(rect(-.40, .40, .255, .625, .03), .018, WHITE.but(sl="plastic"), e=.006, z=.062)
        t.plate(rect(-.385, .385, .270, .610, .022), .004, RED.but(sl="plastic"), e=0, z=.079, holes=[rect(-.370, .370, .285, .595, .016)])
        for a in (-.33, .33):
            for b in (.30, .58):
                t.rod((a, b, .044), (a, b, .064), .02, STEEL, 8)
        t.decal("c_nicht", (0, .520, .080), (1, 0, 0), (0, 1, 0), .32, lift=.0015)
        t.decal("c_druecken", (0, .370, .080), (1, 0, 0), (0, 1, 0), .66, lift=.0015)
        cage(t)
    with t.on((0, 0, 0), (0, -1, 0), (0, 0, 1)):
        button_back(t)
    t.solid([(x, y, z) for x in (0, .25) for y in (-.6, .6) for z in (-.66, .66)])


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


def warning(t, x, y, z):
    """sign on a post beside the lever, held by an arm on the base plate"""
    t.box(x - .05, x + .05, .16, y + .07, .035, .049, SUN, e=.004)
    for q in (.20, .26):
        bolt(t, (x, q, .049), (0, 0, 1), .014)
    t.rod((x, y, .045), (x, y, .075), .045, SUN, 16, r2=.030)
    t.tube([(x, y, .05), (x, y, z + .08)], .019, STEEL, 12)
    with t.on((x + .030, y, z), (0, 1, 0), (-.16, 0, 1)):
        for v in (-.07, .07):
            t.box(-.045, .045, v - .014, v + .014, -.050, -.002, STEEL, e=.004)
        t.plate(rect(-.31, .31, -.15, .15, .025), .012, SUN, e=.004)
        t.plate(rect(-.295, .295, -.135, .135, .018), .004, BLACKP, e=0, z=.011, holes=[rect(-.285, .285, -.125, .125, .013)])
        t.decal("c_auf", (0, .070, .012), (1, 0, 0), (0, 1, 0), .46, lift=.0015)
        t.decal("c_ziehen", (0, -.045, .012), (1, 0, 0), (0, 1, 0), .48, lift=.0015)
        for a in (-.255, .255):
            bolt(t, (a, .0, .012), (0, 0, 1), .010)


@model(1.6)
def camp_lever(t):
    """red floor lever in a toothed quadrant on a base plate, 1.4 m high, sign towards +x. For the command post or a bunker"""
    floor_plate(t, .96, .62)
    cast = S("plastic", (.065, .125, .115), wear=.8)
    with t.at(0, 0, .15):
        n = (18, 7, 4)[t.lod]
        pol = lambda r, a: (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))      # noqa: E731
        slot = fan(50, 130, .50, n) + fan(130, 50, .435, n)
        web = fan(38, 142, .575, n) + [pol(.17, 168), (-.15, -.10), (.15, -.10), pol(.17, 12)]
        k = 48 if t.lod == 0 else 16
        teeth = []
        for i in range(k // 2):                             # hooked teeth with a flat top
            a, w = 141 - 102 * i / (k // 2), 102 / (k // 2)
            teeth += [pol(.590, a), pol(.622, a - .30 * w), pol(.622, a - .55 * w), pol(.590, a - .80 * w)]
        for _ in t.sides():
            t.prism(web, .035, .058, cast, e=.006, holes=[slot[::-1]])
            rim = inset(web, .035)                          # cast rim, ribs, hub
            t.prism(web[n + 1:] + [web[0], rim[0]] + rim[:n:-1] + [rim[n], web[n]], .056, .078, cast, e=.007)
            for a in (76, 104):
                p, q, w = pol(.10, a), pol(.425, a), pol(.011, a - 90)
                t.prism([(p[0] + w[0], p[1] + w[1]), (q[0] + w[0], q[1] + w[1]), (q[0] - w[0], q[1] - w[1]), (p[0] - w[0], p[1] - w[1])], .056, .072, cast, e=.005)
            t.prism(teeth + fan(39, 141, .515, n), .056, .076, POLISH, e=.004)          # toothed segment, screwed on
            for a in (46, 68, 90, 112, 134):
                x, z = pol(.552, a)
                bolt(t, (x, .076, z), (0, 1, 0), .013)
            for name, a, st in (("c_aus", 118, GREEN), ("c_an", 90, SUN), ("c_oh", 62, RED)):      # each at its position of the lever
                x, z = pol(.365, a)
                u, v = V((math.sin(math.radians(a)), 0, -math.cos(math.radians(a)))), V((math.cos(math.radians(a)), 0, math.sin(math.radians(a))))
                with t.on((x, .058, z), -u, v):
                    t.plate(rect(-.083, .083, -.052, .052, .006), .009, st.but(sl="plastic"), e=.002)
                    t.decal(name, (0, 0, .009), (1, 0, 0), (0, 1, 0), .160, .099, lift=.002)
                x, z = pol(.428, a)
                t.prism([pol(.420, a), pol(.436, a + 1.3), pol(.436, a - 1.3)], .057, .064, LAMPO, e=0)
            t.turn([(.095, .056), (.095, .082), (.080, .092), (.055, .094)], cast, 28, axis="y", caps=False, smooth=40)
            t.turn([(.055, .088), (.055, .104), (.046, .112), (0, .113)], POLISH, 24, axis="y", caps=False, smooth=40)
            for i in range(6):
                a = math.pi / 3 * i
                bolt(t, (.074 * math.cos(a), .092, .074 * math.sin(a)), (0, 1, 0), .007)
            t.turn([(.10, .0585), (.135, .0587)], GREASE, 20, axis="y", caps=False, arc=(140, 290))           # grease pressed out of the hub
            t.prism([(-.26, -.115), (.26, -.115), (.26, -.095), (.13, -.06), (-.13, -.06), (-.26, -.095)], .035, .20, cast, e=.006)
            for x in (-.19, .19):
                bolt(t, (x, .14, -.085), (0, 0, 1), .020)
        t.rod((0, -.085, 0), (0, .085, 0), .045, STEEL, 20, e=.008)
        with t.at(pitch=-28):
            handle(t, 1.34, .034)
            t.box(-.012, .012, -.066, .066, .445, .49, POLISH, e=.003)
            t.box(.045, .085, -.082, .082, .610, .640, POLISH, e=.005)        # catch, lies in the teeth
    warning(t, -.30, .56, .60)
