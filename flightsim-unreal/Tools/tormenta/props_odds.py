"""Everyday things and ground furniture of the camp: paths, building site corners, supply points and what people do after work."""
import contextlib
import functools
import math

from mathutils import noise

import textures as TX
from kit import (BLACKP, BURLAP, CANVAS, CORR, CORRG, DARK, EARTH, GLASS, GREY, LAMP, LAMPO, OLIVE, PLY, RED, RUBBER, RUST, S, STEEL, V, WHITE, WOODP, YELLOW, model, rect, soften)



class Bare(S):
    """wood, which takes no paint colour: dark() works through the shade instead"""
    def but(self, **k):
        s = Bare(self.sl, self.col, self.look, self.scale, self.wear, self.shade)
        s.__dict__.update(k)
        return s

    def dark(self, f=.7):
        return self.but(shade=max(.05, min(1, ((.42 + .58 * self.shade) * f - .42) / .58)))


WOOD = Bare("wood", wear=0, shade=.9)
ROPE = S("burlap", (.46, .36, .21), scale=.3, wear=0)
CONC = S("cast", (.38, .375, .35), wear=0)                      # greyer than the sand
LIME = S("plaster", (.74, .72, .66), wear=0)                   # whitewashed stones
STONE = S("cast", (.43, .395, .33), wear=0)
SANDY = EARTH
SOIL = Bare("earth", scale=.6, wear=0, shade=.10)
LEAF = S("plastic", (.115, .200, .035), wear=0)
DRY = S("plastic", (.34, .29, .11), wear=0)
GALV = S("steel", (.52, .54, .54), wear=0)
SHEET = S("canvas", (.60, .58, .52), wear=0)
KHAKI = S("canvas", (.215, .200, .095), wear=0)
SKIN = S("plastic", (.58, .29, .17), wear=0)
WATER = S("plastic", (.035, .13, .13), 3, wear=0)            # dark and shiny, mirrors the sky
LEATHER = S("plastic", (.10, .052, .028), wear=0)
OLDWOOD = WOOD.dark(.72)
DRIFT = Bare("earth", wear=0, shade=.66)                        # blown sand on the ground, no paler than the ground


def split(t):
    """cuts bent quads into triangles: the back skin that kit._outside adds would be folded along the other diagonal and show through"""
    out = []
    for f in t.F:
        q = f[0]
        if len(q) == 4:
            n = (q[1] - q[0]).cross(q[2] - q[0])
            if n.length > 1e-9 and abs((q[3] - q[0]).dot(n.normalized())) > .0008:
                m = min(range(4), key=lambda i: round(q[i].x * .31 + q[i].y * .53 + q[i].z * .79, 5))      # front and back skin get the same diagonal
                out += [([q[(i + m) % 4] for i in k], [f[1][(i + m) % 4] for i in k], *f[2:]) for k in ((0, 1, 2), (0, 2, 3))]
                continue
        out.append(f)
    t.F = out


def bent(f):
    """the same for models written along X"""
    @functools.wraps(f)
    def g(t):
        f(t)
        split(t)
    return g


def prop(size, **k):
    """model written with its width along x and its front towards -y; it is turned so that the front faces +X"""
    def deco(f):
        @functools.wraps(f)
        def g(t):
            with t.at(yaw=90):
                f(t)
            split(t)
        return model(size, **k)(g)
    return deco


# ------------------------------------------------------------------ shared pieces
@contextlib.contextmanager
def whole(t):
    """small pieces that the far models keep or drop together"""
    t.begin()
    try:
        yield
    finally:
        t.end()


JOINT = {"wood": (.565, .79, .09, .39, .555, .50, .535, .90, .72, .955), "painted_wood": (.058, .64, .215, .41, .705, .078, .13, .635, .028, .775)}

def grained(t, n0, g, rows=None):
    """lays all faces since n0 on one single board of the wood texture, without its butt joints; g = direction of the grain, ends show growth rings"""
    fs = [i for i in range(n0, len(t.F)) if t.F[i][2].sl in JOINT]
    if not fs:
        return
    g, sl = (t.m.to_3x3() @ V(g)).normalized(), t.F[fs[0]][2].sl
    row, k = t.rnd.choice(rows or range(10)), 1 / TX.TILE[sl]
    U = [p.dot(g) * k for i in fs for p in t.F[i][0]]
    lo, L = min(U), max(1e-6, max(U) - min(U))
    f = min(1, .96 / L)
    u0, span = JOINT[sl][row] + .02 + t.rnd.random() * (.96 - L * f), .088
    for i in fs:
        q, _, st, *rest = t.F[i]
        n = sum(((a - q[0]).cross(b - q[0]) for a, b in zip(q[1:-1], q[2:])), V()).normalized()
        if abs(n.dot(g)) > .8:
            a = n.orthogonal().normalized()
            b, c = n.cross(a), sum(q, V()) / len(q)
            uv = [(.5 + (p - c).dot(a) * 3, .5 + (p - c).dot(b) * 3) for p in q]
            t.F[i] = (q, uv, st.but(sl="endgrain") if sl == "wood" else st, *rest)
            continue
        b = n.cross(g).normalized()
        W = [p.dot(b) * k for p in q]
        m, e = (min(W) + max(W)) / 2, min(1, span / max(1e-6, max(W) - min(W)))
        t.F[i] = (q, [(u0 + (p.dot(g) * k - lo) * f, .95 - .1 * row + (w - m) * e) for p, w in zip(q, W)], st, *rest)


def timber(t, x0, x1, y0, y1, z0, z1, st, e=.006, rows=None, skip=""):
    """squared timber or plank in one piece, the grain along its longest side"""
    s = (x1 - x0, y1 - y0, z1 - z0)
    n0 = len(t.F)
    t.box(x0, x1, y0, y1, z0, z1, st, e=e, skip=skip, solid=False)
    grained(t, n0, [1.0 if s[i] == max(s) else 0.0 for i in range(3)], rows)


def twine(t, pts, r, st=ROPE):
    """laid rope of three strands along a smooth line"""
    P = [V(p) for p in pts]
    if t.lod:
        t.tube(P[::3] + [P[-1]], r, st, 5)
        return
    L = sum((b - a).length for a, b in zip(P[:-1], P[1:]))
    n = max(4, round(L / (r * 1.45)))
    Q, i, done = [], 0, 0.0
    for k in range(n + 1):
        s = L * k / n
        while i < len(P) - 2 and done + (P[i + 1] - P[i]).length < s:
            done += (P[i + 1] - P[i]).length
            i += 1
        Q.append(P[i].lerp(P[i + 1], min(1, (s - done) / max(1e-6, (P[i + 1] - P[i]).length))))
    x = (Q[1] - Q[0]).normalized()
    u, rings = x.orthogonal().normalized(), []
    for k, p in enumerate(Q):
        x = (Q[min(n, k + 1)] - Q[max(0, k - 1)]).normalized()
        u = (u - x * u.dot(x)).normalized()
        w = x.cross(u)
        rings.append([p + (u * math.cos(a) + w * math.sin(a)) * (r * 1.06 if j % 2 else r * .84) for j in range(6) for a in [j * 1.0472 + k * .72]])
    t.loft(rings, st, smooth=35)


def mound(t, x, y, z, rx, ry, h, st=DRIFT, n=10, yaw=0, soft=1.7, rough=.16, sink=.012, peak=1.5):
    """loose stuff that runs out softly: its rim slopes under the surface it lies on. soft: 1 steep .. 2.5 flat run-out"""
    a, b, c, u0 = [t.rnd.uniform(0, 6) for _ in range(4)]
    n = (n, max(4, n // 2), 4)[t.lod]
    k = 1 / (TX.TILE[st.sl] * st.scale)

    def fn(i, j):
        p, q = 2 * i / n - 1, 2 * j / n - 1
        m = max(abs(p), abs(q))
        s = m / max(1e-6, math.hypot(p, q))
        p, q = p * s, q * s
        o = math.atan2(q, p)
        e = 1 + m * (.11 * math.sin(3 * o + a) + .07 * math.sin(5 * o + b) + .04 * math.sin(9 * o + c))
        d = 1 + rough * (math.sin(4 * p + a) * math.sin(5 * q + b) + .5 * math.sin(11 * p + c) * math.cos(9 * q + a))
        return V((rx * p * e, ry * q * e, h * max(0, 1 - m ** peak) ** soft * d - sink - .03 * (m > .999)))
    with t.at(x, y, z, yaw=yaw), whole(t):
        P = [[fn(i, j) for j in range(n + 1)] for i in range(n + 1)]
        for i in range(n):
            for j in range(n):
                q = [P[i][j], P[i + 1][j], P[i + 1][j + 1], P[i][j + 1]]
                t.poly(q, st, uv=[(p.x * k + u0, p.y * k + u0) for p in q], smooth=80)


def blade(t, P, w, st, n, under=.7):
    """feather, strip of peel and the like: bent ribbon along P, w wide, its flat side towards n; slightly roofed, seen from both sides"""
    if t.lod == 2:
        return
    P, n = [V(p) for p in P], V(n)
    m, rows = len(P) - 1, []
    for i, p in enumerate(P):
        d = (P[min(m, i + 1)] - P[max(0, i - 1)]).normalized()
        s = d.cross(n).normalized() * w / 2 * (.55, 1, 1, .85, .12)[round(4 * i / m)]
        rows.append([p - s, p + s.cross(d) * .3, p + s])
    with whole(t):
        for A, B in zip(rows[:-1], rows[1:]):
            for j in (0, 1):
                q = [A[j], A[j + 1], B[j + 1], B[j]]
                t.poly(q[::-1], st, smooth=60)
                t.poly(q, st.dark(under), smooth=60)


def torso(t, R, st, n=12):
    """body of a bird through the rings (x, z, height, width, tilt of the ring); returns the surface as a function of (u from tail to beak, angle)"""
    def fn(u, a):
        i = max(0, min(len(R) - 1.001, u * (len(R) - 1)))
        k = int(i)
        f = i - k
        f = f * f * (3 - 2 * f) * .4 + f * .6
        x, z, r, w, q = [p + (o - p) * f for p, o in zip(R[k], R[k + 1])]
        q = math.radians(q)
        return V((x - r * math.sin(q) * math.sin(a), r * w * math.cos(a), z + r * math.cos(q) * math.sin(a)))
    m = round((len(R) - 1) * (1.4 if t.lod == 0 else 1))
    t.loft([[fn(i / m, j * 6.2832 / n) for j in range(n)] for i in range(m + 1)], st, smooth=80)
    return fn


def plumage(t, fn, us, vs, L, w, st, mid, lift=.004, vary=.10):
    """overlapping small feathers on the surface fn(u, v), pointing to smaller u; mid: a point inside the body"""
    if t.lod:
        return
    R = t.rnd
    dv = vs[1] - vs[0]
    for i, u in enumerate(us):
        for v in vs:
            v += dv * .5 * (i % 2) + R.uniform(-.1, .1) * dv
            p, d = V(fn(u, v)), (V(fn(max(0, u - .03), v)) - V(fn(min(1, u + .03), v))).normalized()
            s = V(fn(u, v + dv * .05)) - V(fn(u, v - dv * .05))
            s = (s - d * s.dot(d)).normalized()
            n = s.cross(d)
            if n.dot(p - V(mid)) < 0:
                n = -n
            l, g = L * R.uniform(.85, 1.15), R.uniform(1 - vary, 1 + vary)
            c = st.but(col=tuple(q * g for q in st.col))
            root, tip = p + n * .001, p + d * l + n * lift
            for k in (1, -1):
                q = [root, p + d * l * .35 + s * w * .5 * k + n * lift * .2, p + d * l * .78 + s * w * .42 * k + n * lift * .6, tip]
                t.poly(q if (q[1] - q[0]).cross(q[3] - q[0]).dot(n) > 0 else q[::-1], c, smooth=25)


def beam(t, a, b, w, h, st, up=(0, 0, 1), e=.006):
    """squared bar from a to b, w wide and h high"""
    a, b = V(a), V(b)
    x, up = b - a, V(up)
    if up.cross(x).length < .05 * x.length:
        up = V((0, 1, 0))
    with t.on(a, x, up.cross(x)):
        n0 = len(t.F)
        t.box(0, x.length, -w / 2, w / 2, -h / 2, h / 2, st, e=e)
        grained(t, n0, (1, 0, 0))


def log(t, a, b, r, st=WOOD, n=12, r2=None):
    """round timber with the grain along it, sawn flat at the ends"""
    a, b, r2 = V(a), V(b), r if r2 is None else r2
    st = st.but(sl="log", scale=.8 if r < .03 else 1) if st.sl == "wood" else st
    n = n if t.lod == 0 else 6 if t.lod == 1 else 4
    x = (b - a).normalized()
    u = x.orthogonal().normalized()
    w = x.cross(u)
    A, B = [[c + (u * math.cos(6.2832 * j / n) + w * math.sin(6.2832 * j / n)) * q for j in range(n)] for c, q in ((a, r), (b, r2))]
    k = 1 / (TX.TILE[st.sl] * st.scale)
    o, L, per = t.rnd.random(), (b - a).length * k, 6.2832 * r / n * k
    with whole(t):
        for j in range(n):
            i = (j + 1) % n
            t.poly([A[j], A[i], B[i], B[j]], st, uv=[(o, o + j * per), (o, o + j * per + per), (o + L, o + j * per + per), (o + L, o + j * per)], smooth=70)
        t._end(A[::-1], st.dark(.8))
        t._end(B, st.dark(1.05))


def hang(a, b, sag, n=8):
    """points of a rope or cable from a to b"""
    a, b = V(a), V(b)
    return [a.lerp(b, i / n) - V((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]


def lash(t, x, y, z, r, turns=4, w=.011):
    """rope wound round a post of radius r, with a hanging end"""
    k = 14 * turns if t.lod == 0 else 5 * turns
    P = [(x + (r + w * .8) * math.cos(6.2832 * turns * i / k), y + (r + w * .8) * math.sin(6.2832 * turns * i / k), z + 2 * w * turns * (i / k - .5)) for i in range(k + 1)]
    a, b, c = P[0]
    t.tube([(a + .01, b - .02, c - .16), (a + .012, b - .012, c - .05), *P], w, ROPE, 5)


def curve(pts, n=5):
    """smooth line through the points"""
    P = [V(p) for p in pts]
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        for k in range(n):
            f = k / n
            out.append((b * 2 + (c - a) * f + (a * 2 - b * 5 + c * 4 - d) * f * f + (b * 3 - a - c * 3 + d) * f ** 3) / 2)
    return out + [P[-1]]


def board(t, name, w, x, y, z, posts=0.0, frame=.02, st=WOOD, yaw=0, roll=0, th=.018):
    """sign with its middle at z facing -y; posts: length of two stakes down into the ground"""
    h = w / TX.decal_uv(name)[4]
    with t.at(x, y, z, yaw=yaw, pitch=roll):
        with t.on((0, 0, 0), (1, 0, 0), (0, 0, 1)):
            t.plate(rect(-w / 2 - frame, w / 2 + frame, -h / 2 - frame, h / 2 + frame), th, st, e=.004, grain=(1, 0, 0))
            t.decal(name, (0, 0, th), (1, 0, 0), (0, 1, 0), w)
        if posts:
            for s in (-1, 1):
                t.box(s * w * .36 - .02, s * w * .36 + .02, .0, .035, -posts, h / 2 - .01, OLDWOOD, e=.004)


def rock(t, x, y, z, r, st, squash=.75, n=8):
    """rounded boulder, no two alike; whitewashed ones are bare at the foot"""
    R = t.rnd
    n = n if t.lod < 2 else 5
    a, b, c, e, yaw = R.uniform(0, 6), R.uniform(0, 6), R.uniform(0, 6), R.uniform(.80, 1.0), R.uniform(0, 6)
    g = R.uniform(.82, 1.08)
    lats = (-42, -8, 24, 52, 76) if n > 6 else (-25, 15, 55)

    def ring(lat):
        out, w = [], math.radians(lat)
        for j in range(n):
            q = j * 6.2832 / n + .25 * w
            k = r * (1 + .09 * math.sin(2 * q + a) + .06 * math.sin(3 * q + b + w * 2) + .05 * math.sin(5 * q + c - w * 3))
            p, s = k * math.cos(w) ** .8 * math.cos(q), k * math.cos(w) ** .8 * math.sin(q) * e
            h = z + squash * k * math.sin(w) * (1 + .13 * math.sin(q + c))
            out.append((x + p * math.cos(yaw) - s * math.sin(yaw) + r * .10 * math.sin(w) * math.cos(b), y + p * math.sin(yaw) + s * math.cos(yaw), h))
        return out
    st = st.but(col=tuple(v * g for v in st.col))
    rings = [ring(v) for v in lats]
    k, u0 = r / (TX.TILE[st.sl] * st.scale), R.random()
    foot = STONE.but(col=(.30, .25, .18)) if st.sl == "plaster" and n > 5 else st
    with whole(t):                                                     # the texture runs on over all rows without a seam
        for i, (A, B) in enumerate(zip(rings[:-1], rings[1:])):
            v0, v1 = math.radians(lats[i]) * k, math.radians(lats[i + 1]) * k
            for j in range(n):
                q, a0, a1 = (j + 1) % n, u0 + j * 6.2832 / n * k, u0 + (j + 1) * 6.2832 / n * k
                t.poly([A[j], A[q], B[q], B[j]], st if i else foot, uv=[(a0, v0), (a1, v0), (a1, v1), (a0, v1)], smooth=80)
        c, v0 = sum((V(p) for p in rings[-1]), V()) / n + V((0, 0, r * .02)), math.radians(lats[-1]) * k
        for j in range(n):
            t.poly([rings[-1][j], rings[-1][(j + 1) % n], c], st, uv=[(u0 + j * 6.2832 / n * k, v0), (u0 + (j + 1) * 6.2832 / n * k, v0), (u0 + (j + .5) * 6.2832 / n * k, v0 + .25 * k)], smooth=80)


def disc(u, v, r, h):
    """square grid drawn to a disc of radius r with the height h(x, y)"""
    p, q = 2 * u - 1, 2 * v - 1
    m = max(abs(p), abs(q))
    k = m / max(1e-6, math.hypot(p, q))
    return (r * p * k, r * q * k, h(r * p * k, r * q * k))


def crumple(t, x, y, z, r, h, st):
    """a heap of cloth"""
    a = t.rnd.uniform(0, 6)
    t.grid(lambda u, v: V((x, y, z)) + V(disc(u, v, r, lambda p, q: h * (1 - (p * p + q * q) / (r * r)) ** .5 * (.8 + .25 * math.sin(p * 7 / r + a) * math.cos(q * 6 / r + a)) if p * p + q * q < r * r * .999 else 0)), 9, 9, st, smooth=60)


def heap(t, x, y, rx, ry, h, st, n=10, peak=1.5, rough=.05):
    """pile of loose stuff, its rim goes below the ground"""
    R = t.rnd
    a, b = R.uniform(0, 6), R.uniform(0, 6)

    def fn(u, v):
        p, q = 2 * u - 1, 2 * v - 1
        m = max(abs(p), abs(q))
        r = m                                                     # square grid drawn to a disc
        k = m / max(1e-6, math.hypot(p, q))
        p, q = p * k, q * k
        edge = 1 + .07 * math.sin(3 * math.atan2(q, p) + a) + .05 * math.sin(5 * math.atan2(q, p) + b)
        z = h * (1 - r) ** (1 / peak) * (1 + rough * 2 * math.sin(p * 5 + a) * math.sin(q * 6 + b)) - .05 * (r > .99)
        return (x + rx * p * edge, y + ry * q * edge, z)
    t.grid(fn, n, n, st, smooth=70)


def tuft(t, x, y, z=0.0, n=7, h=.16, st=LEAF, w=.0048, lean=.8):
    """grass (thin) or leaves with a midrib (w from .01), bent outwards, visible from both sides; not in LOD 2"""
    if t.lod == 2:
        return
    R, broad = t.rnd, w >= .018 and t.lod == 0
    a0 = R.uniform(0, 6)
    with whole(t):
        for i in range(n + (0 if broad else 6) if t.lod == 0 and n > 1 else max(3, n // 2) if n > 1 else 1):
            a = a0 + i * 2.4 + R.uniform(-.5, .5)
            f = R.uniform(.35, 1.0) ** .7
            H, L = h * 1.30 * (1.25 - .45 * f) * R.uniform(.75, 1.1), h * lean * 1.15 * f
            c, s, tw = math.cos(a), math.sin(a), R.uniform(-.35, .35)
            g = st.but(col=tuple(v * k for v, k in zip(st.col, (R.uniform(.7, 1.45), R.uniform(.75, 1.15), R.uniform(.6, 1.1)))))
            rows = []
            for q, k in ((0, .45), (.38, .95), (.74, .80), (1, .06)) if t.lod == 0 else ((0, .9), (.6, 1), (1, .1)):
                out, up = .010 + L * q ** 1.7, H * (q - .30 * f * q ** 3)           # the tip hangs
                px, py = x + c * out - s * tw * L * q * q, y + s * out + c * tw * L * q * q
                e = [(px + d * s * w * k, py - d * c * w * k, z + up) for d in (1, -1)]
                rows.append([e[0], (px + c * w * k * .25, py + s * w * k * .25, z + up - w * k * .45), e[1]] if broad else e)
            for A, B in zip(rows[:-1], rows[1:]):
                for j in range(len(A) - 1):
                    o = [A[j], A[j + 1], B[j + 1], B[j]]
                    t.poly(o, g, smooth=60)
                    t.poly(o[::-1], g.dark(.8), smooth=60)


def flower(t, x, y, z, h, st, r=.045, leaf=True):
    """stem, a leaf and a blossom of round petals: open, daisy or cup; not in LOD 2"""
    if t.lod == 2:
        return
    R = t.rnd
    dx, dy = R.uniform(-.05, .05), R.uniform(-.05, .05)
    t.tube([(x, y, z), (x + dx * .3, y + dy * .3, z + h * .55), (x + dx, y + dy, z + h)], .0045, LEAF, 4, caps=False)
    if leaf and t.lod == 0:
        tuft(t, x, y, z, 1, h * .75, LEAF, .015, .9)
    kind = 2 if st.col[2] > .2 and st.col[1] < .2 else 1 if st.col[2] > .4 else 0
    k, rise, wide = ((5, .25, .40), (7, .10, .21), (5, 1.15, .42))[kind]
    r *= (1, .9, .75)[kind] * R.uniform(.85, 1.1)
    g = st.but(col=tuple(v * R.uniform(.8, 1.1) for v in st.col))
    with t.at(x + dx, y + dy, z + h, yaw=R.uniform(0, 72), pitch=R.uniform(-28, 28), roll=R.uniform(-5, 35)), whole(t):
        for i in range(k if t.lod == 0 else 4):
            a = i * 6.2832 / (k if t.lod == 0 else 4)
            c, s, f = math.cos(a), math.sin(a), R.uniform(.90, 1.08)

            def P(q, d, dz=0.0):                                        # q along, d across the petal
                out = r * f * (q if kind < 2 else .62 * math.sin(min(1, q) * 2.0))
                up = r * (rise * q * (1.25 - (.9 * q if kind < 2 else .1)) + dz)
                return (out * c - d * r * wide * s, out * s + d * r * wide * c, up)
            A, M, T_ = P(.06, 0), P(.62, 0, -.05), P(1.0, 0, -.03)
            for d in (1, -1):
                q = [A, P(.58, d), P(.90, d * .72), T_, M][::d]
                t.poly(q, g, smooth=50)
                t.poly(q[::-1], g.dark(.65), smooth=50)
        if kind < 2:
            m = r * (.20 if kind == 0 else .30)
            t.turn([(m, .0), (m * .8, m * .55), (0, m * .8)], S("plastic", (.60, .34, .03) if kind else (.30, .16, .03), wear=0), 7, caps=False)


def bush(t, x, y, z, r=.17, h=.34):
    """plants in LOD 2"""
    with t.at(x, y, z), whole(t):
        t.turn([(r * .8, 0), (r, h * .45), (0, h)], LEAF.dark(.55), 7, caps=False)


def pail(t, x, y, z, st=GALV, r=.14, h=.26, fill=None, yaw=0, pitch=0, roll=0, n=22, handle=True):
    """bucket, hollow, with rolled rim, foot ring and lugs, its bail lying on one side"""
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll), whole(t):
        b = r * .74
        if t.lod == 2:
            t.turn([(b, 0), (r, h), (b, h * .8)], st, 14, caps=True)
            return
        c = b + (r - b) * .80
        t.turn([(0, .018), (b - .010, .018), (b - .007, 0), (b + .003, 0), (b + .002, .022), (c - .002, h * .80 - .008), (c + .005, h * .80), (c + .001, h * .80 + .008), (r - .001, h - .012), (r + .008, h - .008), (r + .009, h), (r + .001, h + .004), (r - .007, h - .004), (b - .012, .030), (0, .030)], st, n, caps=False)
        if fill:
            t.turn([(r - .012, h * .80), (r * .4, h * .84), (0, h * .86)], fill, n, caps=False)
        for s in (-1, 1) if t.lod == 0 else ():
            with t.on((s * (r + .002), 0, h - .035), (0, s, 0), (0, 0, 1)):
                t.plate(rect(-.020, .020, -.022, .022, .010), .005, st.dark(.8), e=0)
        if handle:
            a = [math.radians(180 * i / 8) for i in range(9)]
            t.tube([((r + .008) * math.cos(q), -.8 * r * math.sin(q), h - .032 + r * .35 * math.sin(q)) for q in a], .004, STEEL, 4)


def drum(t, st, h=.88, r=.29, top=True, n=18, rings=True):
    """oil drum standing in the frame, with rolled ribs; top False: open and hollow"""
    k = .013 if rings else 0
    p = [(0, .02), (r - .02, .02), (r - .014, 0), (r + .004, .004), (r, .025)]
    for q in (.335, .665):
        p += [(r, h * q - .028), (r + k, h * q), (r, h * q + .028)]
    p += [(r, h - .022), (r + .006, h - .004), (r - .012, h), (r - .018, h - .018)]
    p += [(0, h - .020)] if top else [(r - .02, .04), (0, .04)]
    if not top:
        p[0] = (0, .004)
        p[1] = (r - .02, .004)
    t.turn(p, st, n, caps=False)
    if top:
        t.rod((r * .6, 0, h - .022), (r * .6, 0, h - .004), .035, STEEL, 8, e=.004)


def crate(t, x, y, z, L=.80, W=.34, H=.28, st=WOODP, yaw=0, mark=None, handles=True):
    """ammunition box: boards, battens round the ends, rope handles"""
    with t.at(x, y, z, yaw=yaw):
        if t.lod == 2:
            t.box(-L / 2, L / 2, -W / 2, W / 2, 0, H, st, skip="b")
            return
        t.box(-L / 2, L / 2, -W / 2, W / 2, .0, H - .030, st, e=.005)
        t.box(-L / 2 - .008, L / 2 + .008, -W / 2 - .008, W / 2 + .008, H - .027, H, st, e=.005)
        for s in (-1, 1):
            for f in (-1, 1):
                a = f * W / 2
                t.box(s * L * .36 - .03, s * L * .36 + .03, min(a, a + f * .016), max(a, a + f * .016), .0, H - .032, st.dark(.85), e=.003)
            if handles:
                t.tube([(s * (L / 2), -.07, H * .62), (s * (L / 2 + .035), -.04, H * .48), (s * (L / 2 + .035), .04, H * .48), (s * (L / 2), .07, H * .62)], .009, ROPE, 5)
        if mark:
            t.decal(mark, (0, -W / 2, H * .48), (1, 0, 0), (0, 0, 1), L * .56)


def sack(t, x, y, z, yaw=0, L=.52, W=.30, H=.15, st=BURLAP, sag=.02):
    """filled bag with fewer faces than T.bag, for piles"""
    if t.lod:
        t.bag(x, y, z, yaw=yaw, L=L, W=W, H=H, st=st, sag=sag)
        return
    R = t.rnd
    a, b, g, n, m = R.uniform(0, 6), R.uniform(0, 6), R.uniform(.82, 1.1), 7, 8
    st = st.but(col=tuple(v * g for v in st.col))
    rings = []
    for i in range(n + 1):
        u = -1 + 2 * i / n
        f, e = max(.0, 1 - abs(u) ** 4) ** .5, abs(u) ** 6
        rg = []
        for j in range(m):
            q = 6.2832 * (j + .5) / m
            c, s = math.cos(q), math.sin(q)
            k = (abs(c) ** 2.8 + abs(s) ** 2.8) ** (-1 / 2.8)
            lump = 1 + .05 * math.sin(3 * q + a + u * 3) + .035 * math.sin(u * 6 + b)
            rg.append((u * L / 2 * (1 - .03 * abs(s)), k * c * W / 2 * max(.72, f ** .35) * lump, H * .46 + k * s * H / 2 * max(.10, f) * lump - sag * (1 - u * u) * (s > 0) * (1 + .5 * math.sin(a)) - .10 * H * e))
        rings.append(rg)
    with t.at(x, y, z, yaw=yaw + R.uniform(-4, 4), roll=R.uniform(-3, 3)):
        t.loft(rings, st, smooth=80)


def helmet(t, x, y, z, st=OLIVE, k=1.0, yaw=0, pitch=0, roll=0, n=18):
    """steel helmet, hollow; roll=180 puts it upside down, with its chin strap hanging out"""
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll, scale=(1.12 * k, k, k)):
        if t.lod == 2:
            t.turn([(0, .150), (.15, -.012), (.150, -.004), (.115, .11), (0, .165)], st, 14, caps=False)
            return
        t.turn([(0, .150), (.095, .115), (.128, .0), (.158, -.012), (.160, -.004), (.137, .016), (.130, .070), (.108, .122), (.060, .155), (0, .165)], st, n, caps=False)
        if roll == 180 and t.lod == 0:
            for s in (-1, 1):
                t.grid(lambda u, v: (.05 + (u - .5) * .022 + .01 * v, s * (.135 + .032 * math.sin(min(1, v * 1.6) * 1.6)), -.006 - .035 * math.sin(min(1, v * 4) * 1.57) + .17 * v), 1, 6, LEATHER, thick=.003)


def gull(t, x, y, z, yaw=0, peck=0, k=1.0):
    """standing gull; peck = degrees the body leans forward"""
    white, wing, beak = S("plastic", (.66, .66, .63), wear=0), S("plastic", (.21, .23, .25), wear=0), S("plastic", (.70, .30, .03), wear=0)
    with t.at(x, y, z, yaw=yaw, scale=k), whole(t):
        if t.lod == 2:
            t.rod((-.33, 0, .17), (.05, 0, .19), .02, wing, 12, r2=.085)
            t.rod((.05, 0, .19), (.20, 0, .34), .085, white, 12, r2=.03)
            t.rod((0, 0, 0), (0, 0, .15), .012, beak, 4, caps=False)
            return
        for s in (-1, 1):                                                # knee, three toes with their web
            t.tube([(-.005, s * .034, .13), (-.022, s * .036, .072), (0, s * .035, .006)], [.011, .007, .006], beak, 6)
            for q in (-26, 0, 26):
                c, d = math.cos(math.radians(q)), math.sin(math.radians(q))
                t.tube([(0, s * .035, .007), (.030 * c, s * .035 + .030 * d, .009), (.054 * c, s * .035 + .054 * d, -.004)], [.006, .005, .002], beak, 4)
            f = [(0, s * .035, .007), (.045, s * .035 - .021, .003), (.046, s * .035, .005), (.045, s * .035 + .021, .003)]
            t.poly(f, beak.dark(.8))
        with t.at(0, 0, .18, pitch=peck):
            torso(t, [(-.25, .035, .010, 2.2, 0), (-.17, .022, .042, 1.25, 0), (-.08, .005, .070, 1.05, 0), (.0, .0, .083, 1, 5), (.070, .020, .076, .98, 25), (.118, .055, .058, .98, 48), (.140, .095, .045, 1, 60), (.153, .128, .041, 1, 42), (.182, .146, .040, .95, 12), (.212, .142, .029, .92, 0), (.234, .136, .013, .9, 0)], white)

            def ring(px, r, dz):
                return [(px, r * .8 * math.cos(a), dz + r * math.sin(a)) for a in [j * math.pi / 4 for j in range(8)]]
            t.loft([ring(.226, .015, .134), ring(.262, .012, .131), ring(.285, .011, .126), ring(.300, .004, .112)], beak, smooth=60)
            t.ball((.276, 0, .117), .0062, RED.but(sl="plastic"), 6, squash=(1.2, .9, .8))
            for i in range(5):                                          # tail
                blade(t, [(-.20, (i - 2) * .012, .035), (-.27, (i - 2) * .018, .038), (-.33, (i - 2) * .023, .036)], .030, white, (0, 0, 1))
            for s in t.sides():
                def fold(u, v):
                    px, h = -.33 + .41 * u, math.sin(math.pi * min(1, .14 + .86 * u) ** .75) ** .6
                    a = math.radians(64 - 96 * v)
                    body = .086 * max(.25, 1 - ((px + .02) / .30) ** 2)
                    return V((px, (body + .006) * math.cos(a) * (.6 + .4 * h) + .004, .012 + .035 * (1 - u) + (body + .006) * math.sin(a) * h))
                t.grid(fold, 8, 4, wing.dark(.85), thick=.004, smooth=75)
                for i in range(4):                                      # dark wing tips with white ends
                    a, b = V((-.17, .046 - .008 * i, .030 + .012 * i)), V((-.405 + .038 * i, .012, .052 + .010 * i))
                    blade(t, [a, a.lerp(b, .3) + V((0, .010, 0)), a.lerp(b, .6) + V((0, .010, 0)), a.lerp(b, .87), b], .030, BLACKP.but(sl="plastic"), (0, 1, .6))
                    blade(t, [a.lerp(b, .93) + V((0, .003, .002)), b + V((0, .003, .002))], .016, white, (0, 1, .6))
                plumage(t, fold, (.34, .46, .58, .70, .81, .91), (.12, .34, .56, .78), .072, .046, wing.but(col=(.26, .28, .30)), (-.05, 0, .01), .003, .06)
                t.ball((.196, .034, .156), .0085, YELLOW.but(sl="plastic"), 8)
                t.ball((.1975, .037, .1565), .0068, BLACKP, 8)


def shovel(t, H=1.30, st=STEEL):
    """spade standing on its blade along z, blade towards -y"""
    with whole(t):
        t.grid(lambda u, v: ((u - .5) * .23 * min(1, .25 + 1.5 * (v ** .6)), -.030 * (1 - (2 * u - 1) ** 2) - .02 * (1 - v), .30 * v), 4, 4, st, thick=.005)
        log(t, (0, .0, .22), (0, .03, H - .12), .016, WOOD, 6)
        t.tube([(0, .03, H - .13), (-.055, .03, H - .06), (-.055, .03, H)], .010, WOOD, 5)
        t.tube([(0, .03, H - .13), (.055, .03, H - .06), (.055, .03, H)], .010, WOOD, 5)
        t.rod((-.07, .03, H), (.07, .03, H), .014, WOOD, 6)


def bottle(t, x, y, z, st=S("plastic", (.05, .10, .03), wear=0)):
    """beer bottle with label and crown cap"""
    with t.at(x, y, z):
        t.turn([(.030, 0), (.033, .004), (.034, .012), (.034, .145), (.031, .165), (.016, .200), (.0135, .215), (.0135, .242), (.016, .244), (.0155, .252), (0, .252)], st, 14, caps=False)
        if t.lod == 0:
            t.turn([(.0346, .050), (.0346, .118)], S("plastic", (.62, .56, .40), wear=0), 14, caps=False)
            t.turn([(.0349, .070), (.0349, .096)], RED.but(sl="plastic"), 14, caps=False)
            t.turn([(.0165, .243), (.0150, .255), (0, .256)], YELLOW.but(sl="plastic"), 10, caps=False)


def chain(t, a, b, r=.014):
    """chain of oval links from a to b"""
    a, b = V(a), V(b)
    n = max(2, round((b - a).length / (r * 2.9)))
    if t.lod:
        t.tube([a, b], r * .5, STEEL, 3)
        return
    for i in range(n):
        c = a.lerp(b, (i + .5) / n)
        t.tube([c + V(((r * math.cos(q) if i % 2 else 0), (0 if i % 2 else r * math.cos(q)), r * 1.75 * math.sin(q))) for q in [k * .7854 for k in range(8)]], r * .26, STEEL, 4, closed=True)


# ------------------------------------------------------------------ ground
def plug(t, a, d, r, col):
    """big round power plug at a, looking along d, on a cable of radius r"""
    with t.on(a, d, (0, 0, 1)):
        t.turn([(r, -.16), (r * 1.5, -.15), (r * 1.6, -.11), (.040, -.085), (.044, -.06), (.044, .0), (.056, .008), (.058, .022), (.056, .034), (.050, .04), (.050, .11), (.0455, .11), (.0455, .05), (0, .05)], BLACKP, 16, axis="x", caps=False, sts=[BLACKP] * 5 + [col] * 8)
        t.box(-.02, .09, -.010, .010, .050, .064, col, e=0)
        for i in range(5 if t.lod == 0 else 0):
            q = i * 1.2566
            t.rod((.05, .025 * math.cos(q), .025 * math.sin(q)), (.098, .025 * math.cos(q), .025 * math.sin(q)), .0045, S("steel", (.6, .4, .12), wear=0), 5)


def bridge_lid(t, L=.79):
    """lid of the cable bridge, its long side along y, hinged on the left: tread plate with two grip holes, warning stripes, scuffed by tyres"""
    st = S("tread", (.62, .33, .02), wear=.7)
    hole = [[(x + .0, y) for x, y in rect(-.060, .060, s * L * .25 - .016, s * L * .25 + .016, .014)] for s in (-1, 1)]
    t.plate(rect(-.215, .215, -L / 2, L / 2, .010), .019, st, e=.005, holes=hole, back=True)
    for s in (-1, 1):
        t.decal("stripes", (0, s * L * .42, .019), (1, 0, 0), (0, 1, 0), .42, .095)
        if t.lod == 0:
            for x in (-.19, .19):
                with t.at(x, s * L * .31, .019):
                    t.turn([(.012, 0), (.011, .003), (0, .003)], DARK, 8, caps=False)
    mark = S("tread", (.20, .115, .02), wear=0)                            # tyre marks across it
    for a in (-.10, .17) if t.lod == 0 else ():
        for i in range(8):
            x, y = -.20 + i * .050 + t.rnd.uniform(-.004, .004), a + .02 * math.sin(i * .9)
            for s in (-1, 1):
                q = [(x, y + s * .010, .0196), (x + .018, y + s * .010, .0196), (x + .034, y + s * .052, .0196), (x + .016, y + s * .052, .0196)]
                t.poly(q if s > 0 else q[::-1], mark)
    for y in (-.28, 0, .28) if t.lod < 2 else ():                         # knuckles of the hinge
        t.rod((-.222, y - .05, .010), (-.222, y + .05, .010), .011, DARK, 8)


@model(4.2)
@bent
def duckboards_b(t):
    """4 m of raised plank walk, 1.0 m wide, with a rope on posts, along X; pieces continue each other"""
    R = t.rnd
    X = (-1.6, -.8, 0, .8, 1.6)
    for x in X:
        timber(t, x - .05, x + .05, -.58, .58 if x in X[1::2] else .74, .12, .22, OLDWOOD, e=.008)
        for y in (-.45, .45):
            log(t, (x, y, -.1), (x, y, .13), .06, OLDWOOD)
    for i, y in enumerate((-.40, -.20, .0, .20, .40)):
        cut = ((-2, -.8, .8, 2), (-2, .0, 2), (-2, -1.6, .8, 2), (-2, .8, 2), (-2, -.8, 1.35, 2))[i]
        for k, (a, b) in enumerate(zip(cut[:-1], cut[1:])):
            short = i == 4 and k == 1                                    # its end has broken off
            new = i == 2 and k == 1                                      # repaired with a fresh board
            dz, w = R.uniform(-.005, .005) + .008 * new, .092 - R.uniform(.0, .010)
            walked = 1.12 if 1 <= i <= 3 else .84                        # worn bright in the middle
            with t.at((a + b) / 2, y, 0, yaw=R.uniform(-.22, .22), roll=R.uniform(-1.2, 1.2)):
                h = (b - a) / 2 - .006
                timber(t, -h, h - .13 * short, -w, w, .222, .256 + dz, WOOD.dark(1.25 if new else walked * R.uniform(.82, 1.06)), e=.008, rows=(3, 4, 5) if new else (0, 2, 6, 1, 8) if walked > 1 else (1, 4, 7, 9))
                for q in range(6 if short else 0):                       # splinters
                    v = -w + w * 2 * (q + .5) / 6
                    timber(t, h - .14, h - .13 + R.uniform(.02, .12), v - w / 6, v + w / 6 - .002, .222, .254, WOOD.dark(.95), e=.002, rows=(3, 4))
            for x in X if t.lod == 0 else ():                             # nails
                for d in (-.055, .055):
                    if a + .03 < x + d * .2 < b - .03 and not (short and x > 1.2):
                        with t.at(x + d * .2, y + d, .255 + dz):
                            t.turn([(.008, 0), (.006, .004)], DARK, 6)
    for x, y, a, b, h in ((-1.3, -.30, .42, .030, .010), (-.35, .30, .36, .028, .009), (.62, -.10, .40, .032, .010), (1.25, .10, .34, .030, .011), (-.75, .10, .30, .026, .009)):      # blown sand on the boards
        mound(t, x, y, .256, a, b, h, DRIFT, 9, R.uniform(-1, 1), 1.0, .5, .002)
    P = []
    for i, x in enumerate(X[::2]):                                       # posts bolted to the bearers, the rope wound round them
        d, h = (.03, -.04, .02)[i], 1.02 + .03 * i
        log(t, (x + .085, .65, -.1), (x + .085 + d, .66, h), .042, OLDWOOD, 14, r2=.037)
        t.rod((x - .07, .65, .17), (x + .14, .65, .17), .010, STEEL, 6)
        c = V((x + .085 + d * .85, .659, h - .13))
        P.append(c)
        twine(t, [c + V((.054 * math.cos(q), .054 * math.sin(q), .066 * f - .033)) for f in [j / 36 for j in range(37)] for q in [f * 6.2832 * 2.3]], .015)
    for a, b, sag in ((P[0], P[1], .15), (P[1], P[2], .21)):
        twine(t, hang(a - V((0, .054, 0)), b - V((0, .054, 0)), sag, 16), .015)
    for c, s in ((P[0], -1), (P[2], 1)):                                  # loose ends: a knot, and the strands come apart
        q = curve([c + V((s * .050, -.02, .01)), c + V((s * .080, -.035, -.06)), c + V((s * .066, -.025, -.22)), c + V((s * .085, -.015, -.36))], 5)
        twine(t, q, .015)
        k = q[6]
        twine(t, [k + V((.027 * math.cos(a), .027 * math.sin(a), .018 * math.sin(a * .5 + 1) + .004 * a - .012)) for a in [j * .45 for j in range(25)]], .013)
        for j in range(9 if t.lod == 0 else 0):
            a = j * .7
            t.tube([q[-1], q[-1] + V((.012 * math.cos(a), .012 * math.sin(a), -.03)), q[-1] + V((R.uniform(.02, .035) * math.cos(a), R.uniform(.02, .035) * math.sin(a), -R.uniform(.05, .085)))], .0035, ROPE, 3)
    for x, y, a, b, h, yw in ((-1.45, .82, .60, .26, .11, 12), (-1.75, .55, .30, .34, .08, 0), (.10, .78, .42, .24, .09, -18), (1.66, .80, .50, .28, .12, 8), (.9, -.62, .62, .24, .10, 5), (-.75, -.60, .40, .20, .07, -8)):
        mound(t, x, y, 0, a, b, h, DRIFT, 10, yw, 1.8, .2)
    for x, y in ((-1.2, .80), (.34, .74), (1.35, .84), (1.15, -.66)):
        tuft(t, x + .05, y, .03, 9, .22, DRY)
        tuft(t, x - .08, y - .05, .02, 7, .15, LEAF)
    t.solid([(a, b, c) for a in (-2, 2) for b in (-.5, .5) for c in (-.05, .26)])


def cone(t, x, y, yaw=0, tip=0):
    """traffic cone, .5 m; tip 90: knocked over, resting on the edge of its foot and on its point"""
    orange, white = S("plastic", (.62, .11, .015), wear=0), S("plastic", (.60, .58, .52), wear=0)
    with t.at(x, y, .146 if tip else 0, yaw=yaw, pitch=tip * 1.16), whole(t):
        if t.lod == 2:
            t.turn([(.20, .0), (.10, .03), (.086, .17), (.065, .28), (.048, .36), (.020, .49), (0, .49)], orange, 8, caps=False)
            return
        t.plate(rect(-.15, .15, -.15, .15, .035), .028, BLACKP, e=.006)
        t.turn([(.125, .028), (.112, .045), (.086, .17), (.065, .28), (.048, .36), (.024, .485), (.018, .495), (0, .495)], orange, 20, caps=False, sts=[orange, orange, white, orange, white, orange, orange])


def duck(t, x, y, z, k=1.0, yaw=0):
    """rubber duck"""
    y_ = S("plastic", (.78, .48, .03), wear=0)
    with t.at(x, y, z, yaw=yaw, scale=k), whole(t):
        t.loft([[(px, w * math.cos(a), z_ + h * math.sin(a)) for a in [j * 6.2832 / 12 for j in range(12)]] for px, z_, w, h in ((-.098, .082, .008, .004), (-.082, .064, .030, .012), (-.060, .046, .046, .030), (-.025, .036, .056, .038), (.020, .036, .055, .040), (.052, .038, .038, .032), (.068, .040, .010, .010))], y_, smooth=80)
        t.ball((.032, 0, .095), .037, y_, 12)
        t.ball((.070, 0, .088), .017, S("plastic", (.72, .16, .02), wear=0), 10, squash=(1.25, 1, .42))
        for s in t.sides():                                             # wings
            t.ball((-.018, .050, .046), .032, y_, 8, squash=(1.25, .35, .7))
        for s in (-1, 1):
            t.ball((.060, s * .020, .106), .006, BLACKP, 4)


def patch(t, fn, nu, nv, st, smooth=75, lid=None, fine=False):
    """one skin like t.grid, but st(u, v) may give each face its own surface. lid: dark inner floor of an open cloth tube (u runs round) at v = lid"""
    if t.lod:
        nu = max(4, round(nu * (.5, .3)[t.lod - 1]))
        nv = nv if fine else max(3, round(nv * (.5, .3)[t.lod - 1]))
    at = st if callable(st) else lambda u, v: st
    P = [[V(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
    lu, lv, o = [t.rnd.random()], [t.rnd.random()], range
    for i in o(nu):
        lu.append(lu[-1] + max((P[i + 1][j] - P[i][j]).length for j in o(nv + 1)))
    for j in o(nv):
        lv.append(lv[-1] + max((P[i][j + 1] - P[i][j]).length for i in o(nu + 1)))
    with whole(t):
        for i in o(nu):
            for j in o(nv):
                s = at((i + .5) / nu, (j + .5) / nv)
                k = 1 / (TX.TILE[s.sl] * s.scale)
                t.poly([P[i][j], P[i + 1][j], P[i + 1][j + 1], P[i][j + 1]], s, uv=[(lu[a] * k, lv[b] * k) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], smooth=smooth)
        if lid is not None:
            t.poly([V(fn(i / nu, lid)) for i in range(nu)][::-1], at(.5, .5).dark(.25))


def stone(t, x, y, z, r, squash=.75, st=LIME, n=16, m=8):
    """field stone with worn flat sides, no two alike; whitewashed by brush, so the paint ends in a ragged line above the dirty foot and flakes off"""
    R = t.rnd
    N = [V((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, .8))).normalized() for _ in range(11)]
    N = [(q, R.uniform(.74, 1.0)) for q in N] + [(V((0, 0, 1)), R.uniform(.7, 1.0))]
    a, yaw, e, g, o = R.uniform(0, 6), R.uniform(0, 6), R.uniform(.72, 1.0), R.uniform(.72, 1.04), V((R.uniform(0, 90), 0, 0))

    def body(q, w, lift=0):
        d = V((math.cos(w) * math.cos(q), math.cos(w) * math.sin(q), math.sin(w)))
        k = (sum(max(0, d.dot(p) / h) ** 8 for p, h in N) + .01) ** -.125                   # planes with rounded edges between them
        k = r * (min(k, 1.12) * (1 + .09 * noise.noise(d * 2.1 + o)) + .012 * noise.noise(d * 7 + o)) + lift
        p = V((d.x * k, d.y * k * e, d.z * k * squash))
        return V((x + p.x * math.cos(yaw) - p.y * math.sin(yaw), y + p.x * math.sin(yaw) + p.y * math.cos(yaw), z + p.z))

    def fn(u, v):
        q = 6.2832 * u
        v += .05 * (math.sin(2 * q + a) + .6 * math.sin(5 * q + a * 2)) * math.sin(math.pi * v) ** 2
        return body(q, math.radians(-38 + 128 * v))
    wash_, foot = st.but(col=tuple(v * g for v in st.col)), STONE.but(col=(.27, .215, .145))
    thin_ = wash_.but(col=tuple((v * .62 + w * .38) for v, w in zip(wash_.col, foot.col)))
    lime = st.sl == "plaster"
    patch(t, fn, n, m, lambda u, v: wash_ if not lime or v > .36 else foot if v < .25 else thin_, 85, fine=t.lod == 1)
    for i in range(R.choice((1, 2, 3)) if lime and t.lod == 0 else 0):                 # bare places
        q, w, c = R.uniform(0, 6.3), R.uniform(.15, 1.15), R.choice((STONE, STONE.dark(.8), foot))
        splat(t, lambda p, h: body(q + p / r / max(.35, math.cos(w)), w + h / r, .0016), r * R.uniform(.08, .26), c, 11)


def chunk(t, x, y, z, L, W, H, st=CONC, yaw=0, pitch=0, roll=0, n=(7, 4, 6), bite=.05):
    """cast block that has been thrown about: its edges and corners are broken away unevenly; z = its underside"""
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll), whole(t):
        if t.lod:
            t.box(-L / 2, L / 2, -W / 2, W / 2, 0, H, st, solid=False)
            return
        h, o = (L / 2, W / 2, H / 2), V((t.rnd.uniform(0, 90), 3, 7))

        def at(p):
            p = V(p)
            d = sorted(h[i] - abs(p[i]) for i in range(3))
            f = math.exp(-(d[1] / .020) ** 2) * (.006 + bite * max(0, noise.noise(p * 11 + o) + .12)) + math.exp(-((d[1] + d[2]) / .05) ** 2) * bite * max(0, noise.noise(p * 3 + o) + .2)
            return p - p.normalized() * (f * 1.6 + .0025 * noise.noise(p * 40)) + V((0, 0, H / 2))
        for a in range(3):
            u, v = (a + 1) % 3, (a + 2) % 3
            U, W_ = [[-h[k], -h[k] + .022, *[-h[k] + 2 * h[k] * i / n[k] for i in range(1, n[k])], h[k] - .022, h[k]] for k in (u, v)]
            for s in (-1, 1):
                for i in range(len(U) - 1):
                    for j in range(len(W_) - 1):
                        q = []
                        for c, d in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                            p = [0, 0, 0]
                            p[a], p[u], p[v] = s * h[a], U[c], W_[d]
                            q.append(at(p))
                        t.poly(q if s > 0 else q[::-1], st, smooth=38)


def folds(R, n, amp, calm=(), steps=(1, 2, 2, 3)):
    """crisp folds along the n columns of a cloth: piecewise straight function of u from 0 to 1, ridges and valleys of uneven width; calm: columns that stay flat"""
    K, s = [(0, 0.0)], 1
    while K[-1][0] < n:
        K.append((min(n, K[-1][0] + R.choice(steps)), s * amp * R.uniform(.25, 1)))
        s = -s
    A = []
    for (i, a), (j, b) in zip(K[:-1], K[1:]):
        A += [a + (b - a) * k / (j - i) for k in range(j - i)]
    A.append(K[-1][1])
    for c in calm:
        A[c] = 0.0
    return graph(A)


def graph(T_):
    """u from 0 to 1 -> value between the entries of the list"""
    def f(u):
        q = max(0, min(len(T_) - 1 - 1e-6, u * (len(T_) - 1)))
        return T_[int(q)] + (T_[int(q) + 1] - T_[int(q)]) * (q - int(q))
    return f


def leaf(t, x, y, z, a, L, w, up, st, both=False, rib=False):
    """one thin arched leaf, folded along its midrib (rib: paler strip), growing from (x, y, z) in the direction a (radians); pale towards the tip"""
    c, s, rows, turn = math.cos(a), math.sin(a), [], t.rnd.uniform(-.25, .25)
    D = (1, .10, -.10, -1) if rib and t.lod == 0 else (1, 0, -1)
    for q, k in ((0, .22), (.20, .78), (.45, 1), (.72, .74), (1, .03)) if t.lod == 0 else ((0, .4), (.55, 1), (1, .05)):
        h, o = z + up * (2.3 * q - 2.1 * q * q), turn * L * q * q
        rows.append([(x + c * L * q - s * o + d * s * w * k, y + s * L * q + c * o - d * c * w * k, h + (abs(d) > .5) * w * k * .32) for d in D])
    for i, (A, B) in enumerate(zip(rows[:-1], rows[1:])):
        for j in range(len(D) - 1):
            f = (.55, .85, 1.08, 1.3)[i] * (1.0 if j == 0 else .86)
            g = st.but(col=tuple(v * f for v in st.col)) if len(D) == 3 or j != 1 else st.but(col=(st.col[0] * 1.9, st.col[1] * 1.6, st.col[2] * 2))
            q = [B[j], B[j + 1], A[j + 1], A[j]]
            t.poly(q, g, smooth=85)
            if both:
                t.poly(q[::-1], g.dark(.7), smooth=85)


def bloom(t, x, y, z, h, kind, col, r, lean=(0, 0), bud=False):
    """stem and blossom with thin curved petals, darker in the throat. kind: 0 hibiscus, 1 daisy, 2 marigold; bud: still closed"""
    R = t.rnd
    X, Y, Z = x + lean[0], y + lean[1], z + h
    t.tube([(x, y, z), (x + lean[0] * .35, y + lean[1] * .35, z + h * .6), (X, Y, Z)], .0042, LEAF.dark(.8), 3, caps=False)
    g = R.uniform(.82, 1.12)
    tone = lambda k: S("plastic", tuple(v * k * g for v in col), wear=0)      # noqa: E731
    tilt = R.uniform(15, 75) if kind == 0 else R.uniform(6, 44)
    with t.at(X, Y, Z, yaw=math.degrees(math.atan2(lean[1], lean[0])) + R.uniform(-50, 50)), t.at(pitch=tilt):
        if bud:
            b = r * (.40 if kind == 0 else .34)
            t.turn([(b * .3, -b * .3), (b * .8, b * .5), (b * .72, b * 1.1)], LEAF, 6, caps=False, smooth=80)
            t.turn([(b * .72, b * 1.1), (b * .62, b * 1.9), (0, b * (3.2 if kind == 0 else 2.1))], tone(.9), 6, caps=False, smooth=80)
            return
        for n, size, wide, rise, turn in (((5, 1, .50, .62, 0),), ((10, 1, .145, .16, 0),), ((8, 1, .23, .10, 0), (7, .76, .26, .36, .5), (5, .50, .32, .62, .2)))[kind]:
            n = n if t.lod == 0 else 4
            for i in range(n):
                a = (i + turn) * 6.2832 / n + R.uniform(-.06, .06)
                c, s, f, v = math.cos(a), math.sin(a), size * r * R.uniform(.90, 1.06), R.uniform(-.12, .12)
                rows, P = [], (((.04, .16), (.34, .70), (.66, 1), (.90, .86), (1.0, .42)), ((.10, .6), (.55, 1), (.88, .8), (1.0, .25)), ((.15, .7), (.72, 1), (1.0, .55)))[kind]
                for j, (q, k) in enumerate(P if t.lod == 0 else (P[0], P[2], P[-1])):
                    o, zz = f * q, f * (rise * 1.8 * q - (rise + .50 + v) * q * q)          # cup at the bottom, the edge rolls outwards
                    wv = (.10 * f * (j > 1) * math.sin(j * 1.9 + i)) if kind == 0 else 0
                    rows.append([(c * o + d * s * f * wide * k, s * o - d * c * f * wide * k, zz - .10 * f * abs(d) * k + wv * d) for d in ((1, 0, -1) if kind == 0 else (1, -1))])
                for j, (A, B) in enumerate(zip(rows[:-1], rows[1:])):
                    g_ = tone(((.28, .85, 1.0, 1.25), (.75, .95, 1.05), (.72, 1.1))[kind][j])
                    for m in range(len(A) - 1):
                        o = [B[m], B[m + 1], A[m + 1], A[m]]
                        t.poly(o, g_, smooth=85)
                        if kind == 0:                                     # stands high enough to be seen from below
                            t.poly(o[::-1], g_.dark(.75), smooth=85)
        if kind == 0:
            t.tube([(0, 0, 0), (.1 * r, 0, .45 * r), (.30 * r, 0, .80 * r)], [r * .04, r * .04, r * .08], S("plastic", (.72, .42, .05), wear=0), 4)
        elif kind == 1:
            t.ball((0, 0, .03 * r), .24 * r, S("plastic", (.66, .36, .02), wear=0), 6, squash=(1, 1, .6), lo=0)


def plant(t, x, y, z, kind, col, k=1.0, blooms=3, leaves=7):
    """a whole plant: dark heart, a crown of arched leaves, its blossoms and a bud; its faces look up, without back sides"""
    R = t.rnd
    g = LEAF.but(col=tuple(v * f for v, f in zip(((.045, .135, .022), (.070, .19, .040), (.050, .165, .020))[kind], (R.uniform(.8, 1.2), R.uniform(.85, 1.1), 1))))
    with whole(t):
        for i in range(leaves + 2 * (kind == 2) if t.lod == 0 else 4):
            a = i * 2.4 + R.uniform(-.3, .3)
            q = R.uniform(.7, 1.1) * k
            leaf(t, x + .02 * math.cos(a), y + .02 * math.sin(a), z + .01 + .007 * i * k, a, (.16, .13, .14)[kind] * q, (.027, .014, .018)[kind] * q, (.05 + .014 * i) * q, g, k > 1.4, kind == 0)
        a0 = R.uniform(0, 6)
        for i in range(blooms + 1 if t.lod == 0 else 1):
            a, bud = a0 + i * 2.2, i == blooms and blooms > 1
            q = (.085 if blooms > 1 else .01) * k
            bloom(t, x + q * .4 * math.cos(a), y + q * .4 * math.sin(a), z + .03, (.20, .15, .14)[kind] * k * R.uniform(.7, 1.15) * (.8 if bud else 1), kind, col, (.052, .042, .036)[kind] * k, (q * math.cos(a), q * math.sin(a)), bud)


def boot(t, k=1.0, laces=True):
    """army boot on its sole at the origin, toe towards +x, its laces undone"""
    if t.lod == 2:
        return
    hide, sole, lace = S("plastic", (.060, .036, .021), wear=0), RUBBER, S("canvas", (.42, .34, .20), wear=0)
    with t.at(scale=k), whole(t):
        def ring(z, x0, x1, w, pinch=0.0):
            P = []
            for a in [j * math.pi / 8 for j in range(16)]:
                x = x0 + (x1 - x0) * (.5 - .5 * math.cos(a))
                P.append((x, w * math.copysign(abs(math.sin(a)) ** .85, math.sin(a)) * (1 - pinch * math.exp(-((x - .02) / .05) ** 2)) * (1 + .10 * math.exp(-((x - .11) / .05) ** 2)), z))
            return P
        t.loft([ring(.0, -.022, -.108, .041), ring(.020, -.022, -.108, .041)], sole, smooth=40)                       # heel
        t.loft([ring(.0, .202, .035, .044), ring(.020, .206, .035, .046)], sole, smooth=40)                           # tread
        t.loft([ring(.014, .207, -.108, .048, .22), ring(.030, .207, -.108, .048, .22)], sole, smooth=40)
        t.loft([ring(.030, .203, -.104, .0455, .22), ring(.035, .203, -.104, .0455, .22)], lace.dark(.7), smooth=40)      # welt seam
        t.loft([ring(.034, .194, -.095, .039, .2), ring(.055, .198, -.098, .042, .2), ring(.080, .184, -.097, .042, .12), ring(.100, .145, -.093, .041), ring(.118, .108, -.088, .040), ring(.140, .078, -.083, .039),
                ring(.158, .066, -.086, .043), ring(.172, .060, -.080, .040), ring(.190, .057, -.086, .044), ring(.235, .058, -.090, .048), ring(.262, .068, -.094, .053), ring(.266, .064, -.090, .049), ring(.20, .04, -.07, .034)], hide, smooth=55, caps=(False, False))
        t.poly(ring(.205, .05, -.08, .042), BLACKP.but(shade=.3))
        t.loft([ring(.085, .035, -.101, .0425), ring(.088, .03, -.103, .0435), ring(.150, -.03, -.092, .030), ring(.152, -.03, -.088, .028)], hide.dark(.7), smooth=40, caps=(False, False))      # heel cap
        t.grid(lambda u, v: (.050 + .034 * v - .02 * (2 * u - 1) ** 2, (u - .5) * .058, .235 + .062 * v), 3, 3, hide.dark(.8), thick=.004)
        if t.lod == 0 and laces:
            A = ((.150, .102), (.120, .118), (.090, .138), (.073, .163), (.065, .190), (.066, .218))
            for i, (x, z) in enumerate(A):
                w = .020 + .001 * i
                t.tube([(x - .016, -w, z - .002), (x + .004, -w * .3, z + .004), (x + .004, w * .3, z + .004), (x - .016, w, z - .002)], .0032, lace, 4)
                if i:
                    p = A[i - 1]
                    t.tube([(p[0] - .012, -w, p[1]), (x - .012, w, z)], .003, lace, 3)
            for s in (-1, 1):
                t.tube(curve([(.062, s * .02, .22), (.085, s * .035, .20), (.082, s * .05, .13), (.10, s * .062, .06), (.13, s * (.085 if s > 0 else .07), .004)], 2), .003, lace, 3)


def fuse_box(t):
    """steel cabinet on a pipe, .9 m high, standing against a wall at x = 0, its door towards +x: gap round the door, hinges, padlock, rust below them"""
    R, run = t.rnd, S("rust", (.30, .16, .07), wear=0)
    t.box(0, .165, -.17, .17, .52, .98, GREY, e=.008, solid=False)
    t.box(.160, .168, -.157, .157, .533, .967, BLACKP.but(shade=.5), e=0, solid=False)              # shadow in the gap
    with t.on((.168, 0, .75), (0, 1, 0), (0, 0, 1)):
        t.plate(rect(-.148, .148, -.208, .208, .012), .016, GREY.but(col=(.24, .255, .245), wear=.9), e=.004)
        t.plate(rect(-.122, .122, -.182, .182, .010), .003, GREY.but(col=(.24, .255, .245), wear=.9), e=.0015, z=.016)
    t.panel((-.005, -.19, 1.03), (-.005, .19, 1.03), (.205, .19, .985), (.205, -.19, .985), .008, GREY.dark(.8), e=.002)      # rain roof
    t.box(.196, .205, -.19, .19, .962, .984, GREY.dark(.8), e=.001)
    t.box(0, .16, -.165, .165, .975, 1.0, GREY.dark(.7), e=0, solid=False)
    for z in (.61, .88):                                                 # hinges
        for k in (-1, 0, 1):
            t.rod((.186, -.158, z + k * .026 - .012), (.186, -.158, z + k * .026 + .012), .012, DARK if k else STEEL, 10)
        t.box(.184, .191, -.150, -.085, z - .024, z + .024, DARK, e=.002)
        if t.lod == 0:
            with t.on((.191, -.117, z), (0, 1, 0), (0, 0, 1)):
                t.bolts([(-.018, 0), (.018, 0)], .007, STEEL, 6)
    t.box(.186, .196, .070, .165, .735, .765, DARK, e=.002)              # hasp and padlock
    t.tube([(.200, .100, .745), (.212, .100, .768), (.212, .136, .768), (.200, .136, .745), (.200, .136, .705), (.200, .100, .705)], .005, STEEL, 5, bend=.01)
    t.box(.190, .214, .090, .146, .665, .715, S("steel", (.55, .36, .10), wear=0), e=.006)
    t.decal("warn_tri", (.187, -.005, .815), (0, 1, 0), (0, 0, 1), .15)
    for y, z, w in ((-.120, .585, .016), (-.098, .585, .008), (-.112, .855, .011), (.118, .66, .014), (.10, .66, .006), (.02, .574, .007)) if t.lod == 0 else ():
        L = R.uniform(.05, .13) if z > .8 else z - .548
        streak(t, [(V((.1875 - .003 * (z - L * i / 5 < .568), y + .003 * math.sin(i * 1.7 + y * 90), z - L * i / 5)), V((1, 0, 0))) for i in range(6)], w, run)
    for q in (-.055, 0, .055):                                           # glands of the cables
        with t.at(.041, q, 0):
            t.turn([(.027, 1.0), (.027, 1.045), (.021, 1.060)], BLACKP, 10, caps=False)
    t.tube([(.09, 0, .54), (.09, 0, .10)], .035, GALV, 16)
    with t.at(.09, 0, .508):
        t.turn([(.036, 0), (.052, 0), (.052, .014), (.036, .014)], DARK, 14, caps=False)
    chunk(t, .10, .01, -.10, .34, .36, .27, CONC.dark(.82), R.uniform(-9, 9), R.uniform(-4, 4), R.uniform(-4, 4), (5, 5, 4), .07)
    with t.at(.09, 0, .165):
        t.plate(rect(-.075, .075, -.075, .075, .012), .010, RUST, e=.002, z=.0)
        t.bolts([(a * .055, b * .055) for a in (-1, 1) for b in (-1, 1)], .010, STEEL, 6, .020)


@prop(4.0)
def cable_bridge_b(t):
    """cables over a path, 2.9 m of clear way, 1.9 m high below the sign: two trestles with knee braces, big insulators, fuse boxes, warning lamps
    and a sign on chains; one cable hangs through, a gull does not mind; front +X"""
    Y, ZC = (-.27, .0, .27), 2.992                                       # cables lie in the neck of the insulators
    glaze = S("plastic", (.17, .060, .025), wear=0)
    for s in (-1, 1):
        x = s * 1.6
        for a in (-1, 1):
            beam(t, (x, a * .485, .06), (x, a * .10, 2.80), .11, .11, OLDWOOD, up=(1, 0, 0), e=.012)
            with t.at(x, a * .49, 0, yaw=t.rnd.uniform(-7, 7)):
                t.plate(rect(-.17, .17, -.17, .17, .03), .15, CONC, e=.018, z=-.06)
                t.plate(rect(-.085, .085, -.085, .085, .01), .012, RUST, e=.003, z=.088)          # foot plate of the shoe
                t.bolts([(p * .068, q * .068) for p in (-1, 1) for q in (-1, 1)], .011, STEEL, 6, .112)
            mound(t, x + .04 * a, a * .58, 0, .46, .40, .135, DRIFT, 12, 30 * a, 1.5, .25)
            for f in (-1, 1) if t.lod < 2 else ():                       # steel shoes
                beam(t, (x + f * .059, a * .484, .09), (x + f * .059, a * .432, .44), .07, .008, RUST, up=(0, 1, 0), e=.002)
                for z in (.20, .36) if t.lod == 0 else ():
                    t.rod((x + f * .06, a * (.495 - z * .138), z), (x + f * .078, a * (.495 - z * .138), z), .013, STEEL, 6, e=0)
        for z, b in ((.72, .46), (1.78, .30)):
            for f in (-1, 1):
                timber(t, x + f * .073 - .016, x + f * .073 + .016, -b, b, z - .06, z + .06, WOOD.dark(.9 + .1 * f), e=.006)
                for a in (-1, 1) if t.lod == 0 else ():
                    t.rod((x + f * .085, a * (.50 - z * .138), z), (x + f * .101, a * (.50 - z * .138), z), .014, STEEL, 6, e=0)
        timber(t, x - .07, x + .07, -.38, .38, 2.68, 2.79, OLDWOOD, e=.01)
        for y in Y:
            with t.at(x, y, 2.78):
                t.turn([(.018, 0), (.018, .035), (.050, .038), (.068, .050), (.066, .062), (.034, .078), (.036, .088), (.060, .098), (.062, .110), (.032, .126), (.034, .136), (.053, .146), (.054, .158), (.028, .176), (.030, .192), (.019, .212), (.030, .230), (.026, .250), (0, .256)], glaze, 15)
                t.tube([(.022 * math.cos(q), .022 * math.sin(q), .212) for q in [j * .7854 for j in range(8)]], .005, STEEL, 4, closed=True)
        # the cables go down on the outer side, over the cross boards, into a fuse box
        for i, y in enumerate(Y):
            q = (i - 1) * .055
            t.tube(curve([(x - s * .10, y - .03, ZC - .006), (x, y - .038, ZC), (x + s * .13, y * .95, 2.90), (x + s * .17, y * .6, 2.50), (x + s * .125, q * 1.2, 2.0), (x + s * .112, q, 1.78), (x + s * .125, q, 1.3), (x + s * .13, q, .98)], 3), .018, RUBBER, 7)
        for z in (1.72, 1.84):
            t.box(x + s * .088 if s > 0 else x - .134, x + .134 if s > 0 else x - .088, -.10, .10, z - .012, z + .012, STEEL, e=.003)
        with t.at(x + s * .089, 0, 0, yaw=0 if s > 0 else 180):
            fuse_box(t)
        mound(t, x + s * .24, .04, 0, .40, .34, .07, DRIFT, 10, 0, 1.4, .25)
        for a in (-1, 1):                                                # knee braces to the long beam and to the cross beam
            if a < 0:
                beam(t, (x - s * .03, -.245, 1.86), (x - s * .70, -.245, 2.60), .09, .055, OLDWOOD, up=(0, 1, 0), e=.006)
                for p, z in ((x - s * .075, 1.91), (x - s * .655, 2.55)) if t.lod == 0 else ():
                    t.rod((p, -.27, z), (p, -.286, z), .016, STEEL, 6, e=0)
        for f in (-1, 1):                                                # diagonals between the cross boards, one on each side
            beam(t, (x + f * .070, -f * .36, .80), (x + f * .070, f * .25, 1.70), .085, .026, WOOD.dark(.85), up=(1, 0, 0), e=.004)
        with t.at(s * 1.93, -.21, 2.66):                                 # warning lamp on the end of the beam
            t.turn([(.075, 0), (.075, .018), (.055, .030), (.055, .045)], DARK, 18)
            t.turn([(.048, .045), (.052, .11), (.040, .155), (0, .175)], LAMPO, 18, caps=False)
            for a in (0, 60, 120) if t.lod == 0 else ():
                with t.at(yaw=a):
                    t.tube([(-.064, 0, .03), (-.064, 0, .13), (-.035, 0, .185), (.035, 0, .185), (.064, 0, .13), (.064, 0, .03)], .0045, STEEL, 4, bend=.02)
            t.tube([(-s * .05, 0, .02), (-s * .16, .0, .012), (-s * .25, .03, .012), (-s * .28, .05, -.02)], .009, RUBBER, 5)
    for y, sag in zip(Y, (.15, .40, .11)):
        t.tube(hang((-1.52, y - .035, ZC - .006), (1.52, y - .035, ZC - .006), sag, 20), .018, RUBBER, 8)
    low = hang((-1.52, -.035, ZC - .006), (1.52, -.035, ZC - .006), .40, 20)
    for i, k in ((15, 1), (6, 0)):                                       # the one that hangs too low: taped joint, tag on a wire
        p, d = low[i], (low[i + 1] - low[i - 1]).normalized()
        t.tube([p - d * .10, p - d * .09, p - d * .03, p + d * .03, p + d * .09, p + d * .10], [.019, .028, .031, .029, .028, .019], S("canvas", (.50, .47, .40), wear=0), 10)
        if k:
            t.tube([p + V((-.05, 0, 0)), p + V((0, 0, .032)), p + V((.05, 0, 0)), p + V((.05, 0, -.14)), p + V((-.05, 0, -.14))], .0035, STEEL, 4, closed=True)
            with t.on(p + V((0, .003, -.235)), (1, 0, 0), (0, 0, 1)):
                t.plate(rect(-.125, .125, -.115, .115, .02), .008, YELLOW, e=.002)
                t.decal("warn_tri", (0, 0, .008), (1, 0, 0), (0, 1, 0), .20)
                t.decal("warn_tri", (0, 0, 0), (-1, 0, 0), (0, 1, 0), .20)
    beam(t, (-2.02, -.21, 2.61), (2.02, -.21, 2.61), .08, .10, OLDWOOD, e=.008)               # beam for the sign, on the trestles
    gull(t, -.95, -.21, 2.66, -70)
    board(t, "b_hochspannung", 1.05, .0, -.22, 2.24, st=WOOD, frame=.035, th=.025)
    with t.on((0, -.2198, 2.225), (-1, 0, 0), (0, 0, 1)):                    # its other side: larger, in two lines
        t.plate(rect(-.585, .585, -.215, .215, .02), .020, WOOD, e=.004, grain=(1, 0, 0))
        t.plate(rect(-.560, .560, -.190, .190, .02), .004, S("paint", (.50, .27, .018), wear=.6), e=.0015, z=.020)
        for z in (-.172, .172) if t.lod == 0 else ():
            t.box(-.54, .54, z - .004, z + .004, .024, .0250, BLACKP, e=0)
        for (a, b), z in (((26, 229), .082), ((229, 484), -.082)):
            t.decal("b_besuch", (0, z, .024), (1, 0, 0), (0, 1, 0), (b - a) * .00385, .162)
            if t.decals and t.lod < 2:                                       # cut out of the marking with a single line
                o = list(t.decals[-1])
                u0, v0, u1, v1 = o[6]
                o[6] = (u0 + (u1 - u0) * a / 512, v1 - (v1 - v0) * 85 / 128, u0 + (u1 - u0) * b / 512, v1 - (v1 - v0) * 43 / 128)
                t.decals[-1] = tuple(o)
    for a in (-.515, .515):
        t.box(a - .016, a + .016, -.252, -.193, 2.33, 2.447, RUST, e=.003)     # strap round the upper edge
        for z in (2.35, 2.40):
            for y, e in ((-.252, -.262), (-.193, -.183)) if t.lod == 0 else ():
                t.rod((a, y, z), (a, e, z), .009, STEEL, 6, e=0)
        t.box(a - .025, a + .025, -.258, -.162, 2.552, 2.565, RUST, e=.003)
        chain(t, (a, -.215, 2.445), (a, -.215, 2.555))
    for x, y, n in ((-1.25, .55, 7), (1.95, -.60, 8), (1.30, -.72, 6), (-1.9, .40, 6)):
        tuft(t, x, y, 0, n, .20, DRY)
        tuft(t, x + .07, y + .05, 0, 6, .13, LEAF)
    for s in (-1, 1):
        t.solid([(s * 1.6 + a, b, c) for a in (-.1, .1) for b, c in ((-.55, 0), (.55, 0), (-.15, 2.8), (.15, 2.8))])
        t.solid([(s * 1.78 + a, b, c) for a in (-.1, .1) for b in (-.18, .18) for c in (0, 1)])


@model(6.0)
@bent
def cable_bridge(t):
    """ramp over cables, 3.2 m long and 1 m wide: yellow lids with tread over four channels; on one side the cables come from a power box, on the other they end in coils; drive over it along X"""
    R = t.rnd
    for i in range(4):
        y0 = -1.6 + .8 * i
        with t.at(0, y0 + .4, 0, yaw=R.uniform(-.8, .8)):
            for s in (0, 1):
                with t.at(yaw=180 * s):
                    t.prism([(.20, -.03), (.52, -.03), (.52, .008), (.24, .085), (.20, .085)], -.392, .392, RUBBER.but(shade=1), e=.006)
                    for k in range(5 if t.lod == 0 else 0):           # grip bars on the ramp
                        q = .275 + k * .045
                        beam(t, (q, -.36, .085 - (q - .24) * .275), (q, .36, .085 - (q - .24) * .275), .016, .012, RUBBER.but(shade=(.75, 1)[k % 2]), up=(0, 0, 1), e=0)
                    for a in (-.25, .25) if t.lod == 0 else ():          # arrows of reflecting foil: wheels here
                        for b in (.30, .37):
                            z = lambda x: .0935 - (x - .24) * .275              # noqa: E731
                            t.poly([(b + .05, a - .10, z(b + .05)), (b + .08, a - .10, z(b + .08)), (b + .03, a, z(b + .03)), (b, a, z(b))], WHITE)
                            t.poly([(b, a, z(b)), (b + .03, a, z(b + .03)), (b + .08, a + .10, z(b + .08)), (b + .05, a + .10, z(b + .05))], WHITE)
            for q in (-.20, -.10, .0, .10, .20):
                t.box(q - .012, q + .012, -.392, .392, -.03, .070, RUBBER, e=0)
            if i != 2:
                with t.at(0, 0, .071):
                    bridge_lid(t)
    with t.at(.70, .44, .045, yaw=9, pitch=12.5):                      # the open lid leans on the ramp
        bridge_lid(t)
    for x, y, a, b, h in ((.60, -.95, .34, .85, .070), (.58, 1.25, .28, .55, .055), (-.60, .45, .36, 1.25, .075), (-.58, -1.25, .28, .50, .05)):      # sand blown against the ramps
        mound(t, x, y, 0, a, b, h, DRIFT, 11, R.uniform(-4, 4), 1.5, .4)
    C = (RUBBER, S("plastic", (.50, .11, .02), wear=0), RUBBER, S("plastic", (.05, .10, .19), wear=0))
    F = (YELLOW, RED, GREY, S("plastic", (.05, .12, .28), wear=0))
    # power box on the +y side: every cable ends in a socket
    with t.at(.0, 2.62, 0, yaw=4):
        for x in (-.34, .34):
            t.tube([(x, -.20, .02), (x, -.20, .80), (x, .20, .80), (x, .20, .02)], .016, DARK, 8, bend=.05)
            t.tube([(x, -.26, .016), (x, .26, .016)], .018, DARK, 8)
        t.box(-.30, .30, -.15, .15, .16, .70, S("plastic", (.05, .05, .05), wear=0), e=.03, solid=True)
        t.box(-.31, .31, -.16, .16, .46, .51, YELLOW.but(sl="plastic"), e=.008)
        for s in (-1, 1):
            for z in (.24, .62):
                t.box(s * .31 - .035, s * .31 + .035, -.03, .03, z - .015, z + .015, DARK, e=.004)
        t.decal("warn_tri", (-.17, -.151, .60), (1, 0, 0), (0, 0, 1), .15)
        t.box(-.02, .24, -.166, -.148, .53, .67, GREY.dark(1.2), e=.006)                     # fuses behind a flap
        for i in range(5 if t.lod == 0 else 0):
            t.box(.005 + i * .044, .035 + i * .044, -.176, -.164, .565, .635, BLACKP if i != 3 else RED, e=.002)
        helmet(t, .12, .02, .712, yaw=-65)
        for k in range(4):
            x = -.21 + .14 * k
            plug(t, (x, -.27, .31), (.0, 1, .04), (.022, .028, .020, .024)[k], F[k])
            t.rod((x, -.175, .315), (x, -.145, .315), .062, F[k].dark(.8), 18)
    for k, (x, r, st) in enumerate(zip((-.15, -.05, .05, .15), (.022, .028, .020, .024), C)):
        q = -.21 + .14 * k
        t.tube(curve([(x, -.02, .03), (x, 1.0, .03), (x, 1.60, .03), (x * 1.3 + .03 * (k % 2), 1.78, r), (q - .03 + .05 * (k % 2), 1.98, r), (q, 2.13, .07), (q - .01, 2.22, .24), (q - .012, 2.33, .305)], 3), r, st, 8)
        if k in (0, 3):                                                 # two run on under the sand
            t.tube(curve([(x, .0, .03), (x, -1.0, .03), (x, -1.64, .03), (x * 1.5, -1.9, r), (x * 1.8 + .05, -2.2, r), (x * 1.5, -2.55, r), (x * 1.6, -2.85, -.02), (x * 1.6, -3.0, -.06)], 2), r, st, 8)
            continue
        e = -1 if k == 1 else 1                                         # and two are coiled up
        cx, cy, a0 = e * .62, (-2.35, -2.50)[k - 1], (.3, 2.84)[k - 1]
        turns, m = (2.7, 3.6)[k - 1], 16
        coil = []
        for i in range(int(turns * m) + 1):
            a, h = a0 - e * 6.2832 * i / m, i / m
            rr = .27 + .018 * math.sin(h * 9) - .022 * (int(h) % 2)
            coil.append((cx + rr * math.cos(a), cy + rr * math.sin(a), r + 2 * r * .86 * max(0, h - .15)))
        x1, y1, z1 = coil[-1]
        a = a0 - e * 6.2832 * turns
        out = V((math.sin(a) * e, -math.cos(a) * e, 0))
        P = curve([(x, .0, .03), (x, -1.0, .03), (x, -1.64, .03), (x + e * .06, -1.92, r), (x + e * .13, cy + .08, r), coil[1]], 3)
        end = [V(coil[-1]) + out * .10 + V((0, 0, .01)), V(coil[-1]) + out * .22 + V((0, 0, -.01)), V(coil[-1]) + out * .34 + V((0, 0, .046 - z1))]
        t.tube(P + coil[2:] + curve([coil[-1]] + end, 3)[1:], r, st, 8)
        plug(t, end[-1] + out * .12 + V((0, 0, .012)), out + V((0, 0, -.03)), r, F[k])
    mound(t, .0, -2.95, 0, .62, .40, .13, DRIFT, 14, 6, 1.5, .25)
    tuft(t, .28, -2.95, .05, 9, .22, DRY)
    tuft(t, -.34, -2.84, .03, 7, .14, LEAF)
    cone(t, .66, -1.95, 10)
    cone(t, -.66, 1.95, 30)
    cone(t, .80, 1.75, 65, 90)
    t.solid([(x, y, z) for x in (-.5, .5) for y in (-1.6, 1.6) for z in (-.03, .0)] + [(x, y, .09) for x in (-.22, .22) for y in (-1.6, 1.6)])


BLOSSOM = [S("plastic", c, wear=0) for c in ((.62, .03, .03), (.74, .40, .02), (.62, .58, .50), (.50, .08, .30))]


@prop(3.2)
def kerb_bed(t):
    """round flower bed, 2.8 m, edged with whitewashed field stones, planted in rings; the sign asks for a salute"""
    R = t.rnd
    t.fix = False                                                       # nobody sees the leaves from below
    heap(t, 0, 0, 1.28, 1.28, .22, SOIL, 16, 1.9, .10)
    if t.lod == 2:                                                      # the stones as one ring, a few plants
        t.tube([(1.30 * math.cos(a * .5236), 1.30 * math.sin(a * .5236), .06) for a in range(12)], .13, LIME, 9, closed=True)
        for a in range(7):
            bush(t, .72 * math.cos(a * .9 + 1), .72 * math.sin(a * .9 + 1), .02, .30, .32)
        t.rod((0, .05, .1), (0, .05, .5), .16, LIME, 9)
        helmet(t, 0, .05, .665, OLIVE, 1.25, roll=180)
        bush(t, 0, .05, .6)
        board(t, "o_beet", .92, 0, -.86, .42, .5, yaw=-3)
        return
    with whole(t):
        a = 0
        while a < 6.15:                                                   # large and small ones, each against the last
            q, d = min(R.choice((.075, .11, .135, .16, .19)) * R.uniform(.9, 1.1), (6.283 - a) * .66), R.uniform(1.27, 1.34)
            stone(t, d * math.cos(a + q / 1.31), d * math.sin(a + q / 1.31), .035, q * 1.20, R.uniform(.68, .92))
            mound(t, (d + q * .7) * math.cos(a + q / 1.31), (d + q * .7) * math.sin(a + q / 1.31), 0, q * 1.1, q * .8, .035, DRIFT, 5, math.degrees(a) + 90, 1.4, .3)
            a += 2 * q / 1.31
        for i in range(14):                                               # clods
            a, q = R.uniform(0, 6.3), R.uniform(.45, 1.1)
            rock(t, q * math.cos(a), q * math.sin(a), .19 * (1 - q * .75), R.uniform(.02, .045), SOIL, .6, 5)
    red, pink, white, orange, yellow = (.55, .012, .012), (.62, .07, .17), (.72, .70, .62), (.78, .23, .01), (.80, .45, .02)
    for n, q, kind, cols, k, m in ((8, .38, 0, (red, pink), 1.25, 2), (12, .69, 2, (orange, yellow), 1.20, 2), (16, 1.01, 1, (white,), 1.10, 2)):
        for i in range(n):
            a = (i + .5 * (n % 2)) * 6.2832 / n + R.uniform(-.08, .08)
            d = q + R.uniform(-.05, .05)
            x, y = d * math.cos(a), d * math.sin(a)
            if y < -.70 and abs(x) < .55:                                 # stays below the sign
                plant(t, x, y, .05, kind, cols[i % len(cols)], .98, 2)
            else:
                plant(t, x, y, .20 * (1 - d * .8), kind, cols[i % len(cols)], k * R.uniform(.9, 1.1), m)
    with whole(t):                                                        # low green between them
        for i in range(70 if t.lod == 0 else 16):
            a, d = i * 2.4, .30 + .80 * math.sqrt((i + .5) / (70 if t.lod == 0 else 16))
            x, y = d * math.cos(a), d * math.sin(a)
            g = LEAF.but(col=(R.uniform(.035, .075), R.uniform(.12, .19), .022))
            for k in range(3):
                leaf(t, x, y, .205 * (1 - d * .78), a + k * 2.0944 + R.uniform(-.3, .3), R.uniform(.12, .17), R.uniform(.026, .036), R.uniform(.03, .07), g)
    t.turn([(.16, .1), (.15, .45), (.17, .47), (.17, .50), (0, .50)], LIME, 20)
    helmet(t, 0, .05, .665, OLIVE, 1.25, roll=179.9, n=24)
    with t.at(0, .05, .60):
        t.turn([(.14, .03), (0, .06)], SOIL, 12, caps=False)
        plant(t, 0, 0, .05, 0, red, 1.45, 6, 13)
    board(t, "o_beet", .92, 0, -.86, .42, .5, yaw=-3)
    t.solid([(1.42 * math.cos(a * .785), 1.42 * math.sin(a * .785), z) for a in range(8) for z in (0, .16)])
    t.solid([(x, y, z) for x in (-.17, .17) for y in (-.12, .22) for z in (0, .9)])


# ------------------------------------------------------------------ building site
def barrow(t, col=S("paint", (.10, .16, .07)), load=None):
    """wheelbarrow along +x (wheel in front), standing on its legs; load: surface of what lies in it, its dried rest clings to the tray"""
    rim = S("paint", (.50, .48, .42), wear=.8)
    with whole(t):
        for s in t.sides():
            t.tube([(-.72, .27, .60), (-.40, .26, .44), (.30, .17, .30), (.62, .075, .20), (.66, .075, .20)], .016, DARK, 6, bend=.12)
            t.rod((-.74, .272, .607), (-.60, .267, .537), .021, RUBBER, 10)
            t.tube([(-.28, .25, .40), (-.24, .25, .016), (-.06, .25, .016), (-.02, .23, .36)], .013, DARK, 6, bend=.05)
            t.tube([(.58, .075, .21), (.50, .16, .40), (.44, .20, .50)], .010, DARK, 6)           # stay to the front of the tray
        with t.at(.62, 0, .20):
            t.turn([(.128, -.030), (.136, -.040), (.165, -.046), (.188, -.036), (.196, -.018), (.198, 0), (.196, .018), (.188, .036), (.165, .046), (.136, .040), (.128, .030)], RUBBER, 26, axis="y", caps=False, smooth=60)
            for i in range(22 if t.lod == 0 else 0):                       # tread
                for s in (-1, 1):
                    a = (i + .5 * (s > 0)) * .2856
                    with t.on((.1975 * math.cos(a), s * .019, .1975 * math.sin(a)), (-math.sin(a), s * .35, math.cos(a)), (0, 1, 0)):
                        t.box(-.009, .009, -.017, .017, -.008, .006, RUBBER, e=0, skip="b" if s < 0 else "t")
            t.turn([(.128, -.030), (.136, -.036), (.131, -.040), (.120, -.026), (.112, -.010), (.072, -.018), (.040, -.030), (.032, -.052), (.0, -.052)][::-1], rim, 20, axis="y", caps=False, smooth=40)
            t.turn([(.128, .030), (.136, .036), (.131, .040), (.120, .026), (.112, .010), (.072, .018), (.040, .030), (.032, .052), (.0, .052)], rim, 20, axis="y", caps=False, smooth=40)
            for i in range(6 if t.lod == 0 else 0):                         # holes in the pressed disc
                a = i * 1.0472
                for s in (-1, 1):
                    with t.on((.092 * math.cos(a), s * .0152, .092 * math.sin(a)), (1, 0, 0), (0, 0, -s)):
                        t.turn([(.015, 0), (.013, .002)], BLACKP.but(shade=.2), 8, caps=True, smooth=0)
            t.rod((0, -.085, 0), (0, .085, 0), .011, STEEL, 8)

        def pan(u, v):
            a = 2 * math.pi * u
            q = (abs(math.cos(a)) ** 3.0 + abs(math.sin(a)) ** 3.0) ** (-1 / 3.0)
            k = .50 + .53 * v ** .55
            return (.02 + .46 * k * q * math.cos(a) + .10 * v * math.cos(a) * (math.cos(a) > 0), .31 * k * q * math.sin(a), .36 + .27 * v ** 1.1 + .03 * v * max(0, math.cos(a)))
        t.grid(pan, 28, 4, col, thick=.006, back=col.dark(.7), smooth=80)
        t.tube([pan(i / 28, 1) for i in range(28)], .011, col, 6, closed=True)
        t.plate([(.02 + .25 * c, .17 * q) for c, q in ((1, -.8), (1, .8), (.8, 1), (-.8, 1), (-1, .8), (-1, -.8), (-.8, -1), (.8, -1))], .01, col, z=.352)
        if load:
            dry = S("cast", (.40, .385, .35), scale=.6, wear=0)
            h = [t.rnd.uniform(0, 6) for _ in range(3)]

            def crust(u, v):                                             # dried rest inside, with runs up to the edge
                e = .66 + .10 * math.sin(6.2832 * 2 * u + h[0]) + .07 * math.sin(6.2832 * 5 * u + h[1])
                x, y, z = pan(u, max(.02, min(1, v * e)))
                k = .945 + .020 * v
                return (.02 + (x - .02) * k, y * k, z + .012 * (1 - v))
            if t.lod == 0:
                t.grid(lambda u, v: crust(1 - u, v), 28, 3, dry, smooth=70)
            mound(t, .02, 0, .40, .33, .20, .14, load, 9, 0, 1.0, .22, .0, 2.2)


def cement_bag(t, x, y, z, yaw=0, mark=True, st=S("canvas", (.46, .42, .34), scale=1.5, wear=0)):
    """paper sack with glued square ends, dusty, no two dented alike"""
    R, L, W, H = t.rnd, .60, .38, .13
    a, g = R.uniform(0, 6), R.uniform(.85, 1.08)
    st = st.but(col=tuple(v * g for v in st.col))
    n, rings = (6 if t.lod == 0 else 3), []
    for i in range(n + 1):
        u = -1 + 2 * i / n
        f = (1 - abs(u) ** 5) ** .5 if abs(u) < 1 else 0
        h = H * max(.34, f) * (1 + .06 * math.sin(u * 5 + a))
        w = W / 2 * (1 + .03 * math.sin(u * 7 + a)) * (1 - .05 * abs(u) ** 4)
        m, d = .47 * H + .006 * math.sin(u * 4 + a), .012 * math.sin(u * 9 + a)
        rings.append([(u * L / 2, p * w, m + q * h / 2 + (d if q > 0 and abs(p) < .9 else 0)) for p, q in ((.82, -1), (1, -.45), (1.02, .30), (.86, .86), (.35, 1), (-.35, 1), (-.86, .86), (-1.02, .30), (-1, -.45), (-.82, -1))])
    with t.at(x, y, z, yaw=yaw, roll=R.uniform(-2, 2)):
        t.loft(rings, st, smooth=60)
        if t.lod < 2:
            if mark:
                t.decal("o_zement", (0, 0, H), (1, 0, 0), (0, 1, 0), .44, .17, bend=True)
            for s in (-1, 1):
                t.decal("o_zement", (0, s * W * .55, H * .50), (s * -1, 0, 0), (0, 0, 1), .30, .062, lift=.007)


def pallet(t, L=1.2, W=.8):
    """wooden pallet with its middle at the origin, top at .144"""
    for y in (-W / 2 + .05, 0, W / 2 - .05):
        t.box(-L / 2, L / 2, y - .05, y + .05, 0, .022, OLDWOOD, e=0)
        for x in (-L / 2 + .07, 0, L / 2 - .07):
            t.box(x - .07, x + .07, y - .05, y + .05, .022, .10, OLDWOOD, e=0)
    n = 6
    for i in range(n):
        x = -L / 2 + i * (L - .13) / (n - 1)
        t.box(x, x + .13, -W / 2, W / 2, .10, .144, OLDWOOD.dark(t.rnd.uniform(.9, 1.3)), e=.004, skip="b")


def mixer(t, col=S("paint", (.55, .20, .02))):
    """drum concrete mixer, mouth tilted towards -y; wheels behind"""
    dry = S("cast", (.40, .385, .35), scale=.6, wear=0)
    R = t.rnd
    for s in (-1, 1):
        t.tube([(s * .50, -.42, .02), (s * .42, -.06, 1.02)], .026, DARK, 10)
        t.tube([(s * .50, .46, .28), (s * .42, -.02, 1.02)], .026, DARK, 10)
        t.rod((s * .49, -.36, .16), (s * .49, .40, .36), .018, DARK, 8)
        t.box(s * .50 - .06, s * .50 + .06, -.50, -.34, -.02, .025, DARK, e=.006)
        with t.at(s * .61, .46, .25):
            t.turn([(.16, -.045), (.20, -.056), (.235, -.050), (.25, -.03), (.252, 0), (.25, .03), (.235, .050), (.20, .056), (.16, .045)], RUBBER, 24, axis="x", caps=False, smooth=60)
            for i in range(26 if t.lod == 0 else 0):
                a = i * 6.2832 / 26
                with t.on((0, .2505 * math.cos(a), .2505 * math.sin(a)), (0, -math.sin(a), math.cos(a)), (1, 0, 0)):
                    t.box(-.012, .012, -.032, .032, -.006, .006, RUBBER, e=0, skip="t")
            for q in (-1, 1):
                t.turn([(.165, q * .038), (.150, q * .030), (.140, q * .012), (.08, q * .022), (.05, q * .035), (.045, q * .060), (0, q * .060)][::-q], col, 18, axis="x", caps=False)
        t.box(s * .44 - .05, s * .44 + .05, -.09, .03, .95, 1.09, DARK, e=.015)
    t.rod((-.68, .46, .25), (.68, .46, .25), .022, DARK, 8)
    t.rod((-.48, -.38, .12), (.48, -.38, .12), .020, DARK, 8)
    with t.at(0, -.03, 1.02, roll=52):                                  # drum: axis = its own z
        p = [(.0, -.44), (.16, -.44), (.24, -.40), (.36, -.16), (.385, -.10), (.40, -.10), (.40, -.04), (.385, -.04), (.385, .10), (.37, .16), (.235, .48), (.250, .50), (.250, .525), (.232, .525), (.222, .49), (.355, .15), (.36, -.08), (.20, -.36), (0, -.38)]
        t.turn(p, col, 32, caps=False, sts=[col] * 4 + [DARK] * 3 + [col] * 5 + [dry.dark(.9)] * 6)

        def skin(a, z, d=.004):
            r = .385 if z < .10 else .385 - .015 * (z - .10) / .06 if z < .16 else .37 - .135 * (min(z, .48) - .16) / .32
            return V(((r + d) * math.cos(a), (r + d) * math.sin(a), z))
        if t.lod == 0:
            for i in range(28):                                       # toothed ring
                with t.at(0, 0, -.07, yaw=i * 360 / 28):
                    t.box(.398, .418, -.018, .018, -.028, .028, DARK, e=0, skip="x-")
            h = [R.uniform(0, 6) for _ in range(4)]

            def crust(u, v):                                         # slopped over the mouth, it ran down the drum
                a = 6.2832 * u
                l = .07 + .035 * math.sin(3 * a + h[0]) + .02 * math.sin(4 * a + h[1]) + .10 * max(0, math.sin(5 * a + h[2])) ** 3 + .07 * max(0, math.sin(8 * a + h[3])) ** 3
                return skin(a, .482 - l * v, .010 - .008 * v)
            t.grid(crust, 72, 2, dry, smooth=60)
            t.turn([(.256, .492), (.262, .508), (.256, .530), (.240, .534)], dry, 32, caps=False)
            for i in range(30):                                       # splashes
                a, z = R.uniform(0, 6.28), .42 - .36 * R.random() ** 1.3
                splat(t, lambda p, q: skin(a + p / .36, z + q * 1.5, .003), R.choice((.006, .009, .012, .016, .022)), dry, 9)
        for i in range(3):
            with t.at(yaw=120 * i):
                t.panel((.23, -.01, -.25), (.36, .05, .12), (.20, .12, .12), (.12, .05, -.25), .008, dry, e=0)
    with t.at(.66, .02, .0):                                            # motor housing
        t.box(-.15, .15, -.20, .20, .62, 1.14, col, e=.035)
        t.box(-.156, .156, -.206, .206, .965, .975, col.dark(.6), e=0, solid=False)          # joint of the hood
        for y in (-.14, .14):
            t.box(.150, .164, y - .018, y + .018, .945, .995, STEEL, e=.003)
        for i in range(5):
            t.box(.150, .156, -.13, .13, .70 + i * .045, .72 + i * .045, BLACKP, e=0)
        t.decal("warn_tri", (.15, .0, 1.05), (0, 1, 0), (0, 0, 1), .13)
        for i in range(7 if t.lod == 0 else 0):
            y, z = R.uniform(-.17, .17), R.uniform(.66, 1.08)
            splat(t, lambda p, q: V((.1525, y + p, z + q)), R.uniform(.005, .013), dry, 8)
            x = R.uniform(-.11, .11)
            splat(t, lambda p, q: V((x + p, -.2025, z + q)), R.uniform(.005, .015), dry, 8)
        t.tube(curve([(.05, .18, .64), (.06, .34, .3), (.14, .5, .02), (.5, .7, .016), (.9, .55, .016)], 4), .011, RUBBER, 6)
    with t.at(-.60, .0, 1.02):                                          # tilting wheel
        t.tube([(0, .24 * math.cos(i * .2244), .24 * math.sin(i * .2244)) for i in range(28)], .013, DARK, 8, closed=True)
        for i in range(3):
            t.rod((0, 0, 0), (0, .24 * math.cos(i * 2.094), .24 * math.sin(i * 2.094)), .009, DARK, 6, caps=False)
        t.rod((-.02, 0, 0), (.18, 0, 0), .025, DARK, 10)


@prop(4.6)
def cement_corner(t):
    """building corner, 4.4 x 3 m: concrete mixer, sand heap with shovel, cement bags on a pallet, wheelbarrow, and a pair of boots stuck in the fresh slab"""
    R = t.rnd
    with t.at(.10, .30, 0, yaw=-14):
        mixer(t)
    sand = S("cast", (.47, .385, .255), scale=.5, wear=0)
    mound(t, -1.45, .55, 0, 1.25, 1.10, .78, sand, 20, 0, 1.25, .07, .012, 1.25)
    for x, y, a, b, h in ((-.72, .10, .30, .24, .10), (-2.05, .0, .34, .22, .09), (-1.05, 1.42, .40, .25, .10), (-1.0, -.42, .18, .14, .05)):      # slipped off, shovelled over
        mound(t, x, y, 0, a, b, h, sand, 7, R.uniform(0, 90), 1.5, .3)
    for i in range(6 if t.lod == 0 else 0):
        a = R.uniform(2.6, 6.6)
        rock(t, -1.45 + 1.15 * math.cos(a), .55 + 1.02 * math.sin(a), .0, R.uniform(.018, .04), STONE, .7, 7)
    with t.at(-1.24, .05, .22, yaw=20, pitch=-6, roll=12):
        shovel(t)
    with t.at(1.50, .55, 0, yaw=6):
        pallet(t)
        for j in range(3):
            for i, x in enumerate((-.30, .32)):
                for y in (-.20, .20):
                    if j == 2 and i == 1 and y > 0:
                        continue
                    cement_bag(t, x, y, .144 + j * .118, t.rnd.uniform(-4, 4), j == 2 or j == 1 and i == 1)
    cement_bag(t, 1.15, -.35, 0, 62, False)
    with t.at(-.35, -1.05, 0, yaw=-155):
        barrow(t, load=CONC.dark(.8))
    for x, y, r in ((-.55, -.62, .13), (.05, -.72, .16), (-.86, -1.45, .10)):      # spilled concrete
        mound(t, x, y, 0, r * 1.3, r, .035, S("cast", (.44, .43, .40), wear=0), 8, R.uniform(0, 90), .8, .3, .006, 3)
    with t.at(.78, -1.15, 0, yaw=6):                                     # fresh slab, already jumped on
        for a, b, c, d in ((-.62, .62, -.42, -.38), (-.62, .62, .38, .42), (-.62, -.58, -.38, .38), (.58, .62, -.38, .38)):
            timber(t, a, b, c, d, -.02, .10, WOOD, e=.006)
        t.box(-.58, .58, -.38, .38, -.02, .070, CONC.dark(.62), e=0, skip="b")
        for x, y in ((-.12, -.09), (.10, .10)):
            mound(t, x + .03, y + .03, .070, .17, .10, .03, CONC.dark(.62), 8, 82, 1.0, .2, .004)
            with t.at(x, y, .068, yaw=82):
                boot(t)
        board(t, "o_beton", .95, .0, -.47, .36, .38)
    pail(t, -.78, -.28, .0, fill=CONC.dark(.7), yaw=40)
    t.solid([(x, y, z) for x in (-.5, .8) for y in (-.3, .8) for z in (0, 1.5)])
    t.solid([(-2.3, .5, 0), (-.6, .5, 0), (-1.4, -.2, 0), (-1.4, 1.3, 0), (-1.45, .55, .75)])


def coupling(t, x, y, z):
    """scaffold clamp: forged half shells round both tubes, each closed by a flap with bolt and nut"""
    if t.lod == 0:
        st, bolt = S("steel", (.34, .27, .17), wear=0), STEEL
        t.rod((x, y, z - .026), (x, y, z + .026), .036, st, 8)
        t.rod((x - .026, y - .050, z), (x + .026, y - .050, z), .036, st, 8)
        t.box(x + .024, x + .066, y - .012, y + .012, z - .022, z + .022, st, e=0)
        t.box(x - .022, x + .022, y - .062, y - .038, z + .026, z + .066, st, e=0)
        t.rod((x + .052, y - .034, z), (x + .052, y + .030, z), .007, bolt, 5)
        t.rod((x + .052, y - .030, z), (x + .052, y - .014, z), .014, bolt, 6, smooth=0)
        t.rod((x, y - .090, z + .052), (x, y - .024, z + .052), .007, bolt, 5)
        t.rod((x, y - .084, z + .052), (x, y - .066, z + .052), .014, bolt, 6, smooth=0)


def dust_sheet(t, x0, x1, rail, low, net, back=0.0, lift=0.0):
    """canvas laced to a tube (y = -.50, height rail) by its eyelets, low metres long; back: further off the tubes; lift: its right lower corner is tied up by that much"""
    def sheet(u, v):
        d, e = 1 - v, (u * 6) % 1                                          # hangs in bows between the ties, folds start at the eyelets
        bow = math.sin(math.pi * e)
        ray = .034 * math.exp(-d * 2.2) * abs(math.cos(math.pi * u * 6)) ** 3 * min(1, d * 9)
        f = (.022 + .045 * d) * math.asin(math.sin(u * 37.7 + 1.5 + rail + .8 * math.sin(d * 4))) * .64 + .018 * math.asin(math.sin(u * 83 - d * 9)) * .64 * d
        up = max(0, (u - .45) / .55) ** 1.4 * d * lift
        drop = (low + .05 * math.sin(u * 9 + rail) - .85 * max(0, u - .80) * (lift == 0)) * d - up
        return (x0 + (x1 - x0) * u + .03 * math.sin(d * 5) * d, -.545 - back - .03 * d - (f + ray) * min(1, d * 5) - .09 * math.sin(math.pi * d) * math.sin(math.pi * u) - .16 * up, rail - .05 - .085 * bow * (1 - d) ** 3 - drop)
    dirt = [a * .5 + b * .5 for a, b in zip(net.col, (.27, .21, .125))]

    patch(t, sheet, 48, 10, lambda u, v: net.but(col=tuple(a + (b - a) * max(0, 1 - v * 3.4) for a, b in zip(net.col, dirt))), 50, fine=True)
    for v in (.008, .945):
        sewn(t, sheet, .002, .998, v, v + .045, net.dark(.7), .005, 46, 1)
    sewn(t, sheet, .496, .505, .01, .99, net.dark(.7), .004, 1, 10)
    sewn(t, sheet, .60, .70, .25, .47, KHAKI, .006, 4, 3)                    # patch
    for i in range(7 if t.lod == 0 else 0):                                # ties round the rail
        q = sheet(min(.985, max(.015, i / 6)), .97)
        brass = YELLOW.but(sl="steel")
        with t.at(q[0], q[1] - .006, q[2]):
            t.turn([(0, -.001), (.013, -.001), (.013, -.005), (.021, -.008), (.030, -.003), (.030, .002)][::-1], brass, 10, axis="y", caps=False, sts=[brass] * 3 + [BLACKP] * 2)
        for o in (-.010, .010):
            t.tube([(q[0], q[1] - .012, q[2]), (q[0] + o, -.535 - back, rail - .02), (q[0] + o, -.505, rail + .035), (q[0] + o, -.466, rail + .005), (q[0] + o, -.49, rail - .04), (q[0], q[1] + .010, q[2])], .006, ROPE, 4)
        t.tube([(q[0], -.542 - back, rail), (q[0] + .03, -.565 - back, rail - .04), (q[0] + .035, -.57 - back, rail - .11)], .005, ROPE, 4)
    if lift and t.lod == 0:                                                # corner tied to the standard
        q = V(sheet(.985, .03))
        twine(t, curve([q, q.lerp(V((2.45, -.50, q.z + .18)), .5) + V((0, -.02, -.02)), (2.45, -.485, q.z + .18)], 4), .008)
        lash(t, 2.45, -.45, q.z + .18, .029, 3, .008)


@prop(5.6)
def scaffold(t):
    """tube scaffold for a wall, 5 m wide, 1 m deep, platforms at 2.0 and 4.0 m; its back (+X of the world is the front) goes 0.25 m from the wall"""
    R = t.rnd
    TU, CP = GALV, .027
    X, Y = (-2.45, 0.0, 2.45), (-.45, .45)
    for i, x in enumerate(X):
        for y in Y:
            top = 5.05 if y < 0 else 4.15
            t.rod((x, y, .03), (x, y, top + .04 * i), CP, TU, 8)
            t.rod((x, y, 0.0), (x, y, .03), .016, STEEL, 6)
            t.box(x - .07, x + .07, y - .07, y + .07, .035, .045, STEEL, e=0)
            t.box(x - .18, x + .18, y - .12, y + .12, -.02, .035, OLDWOOD, e=.006)
        for z in (.35, 1.93, 3.93):
            t.rod((x, -.62, z), (x, .58, z), CP, TU, 8)
            for y in Y:
                coupling(t, x + .03, y, z)
    for z in (1.88, 3.88):
        for y in Y:
            t.rod((-2.62, y - .05, z), (2.62, y - .05, z), CP, TU, 8)
            for x in X:
                coupling(t, x, y - .04, z)
    for z in (2.45, 2.95, 4.45, 4.95):                                  # guard rails in front
        t.rod((-2.62, -.50, z), (2.62, -.50, z), CP, TU, 8)
        for x in X:
            coupling(t, x, -.48, z)
    t.rod((-2.45, -.53, .25), (0, -.53, 1.95), CP, TU, 8)
    t.rod((0, -.53, 2.05), (2.45, -.53, 3.9), CP, TU, 8)
    t.rod((0, -.53, .25), (2.45, -.53, 1.95), CP, TU, 8)
    for x, z in ((-2.45, .25), (0, 1.95), (0, 2.05), (2.45, 3.9), (0, .25), (2.45, 1.95)):
        coupling(t, x, -.50, z)
    for lev, z in enumerate((1.957, 3.957)):
        for k in range(4):
            y = -.44 + k * .235
            for a, b in ((-2.6, -.03 + R.uniform(-.1, .2)), (.0, 2.62)):
                if lev == 0 and k >= 2 and a < -1:                    # opening for the ladder
                    a = -1.62
                if lev == 1 and k == 1 and a < -1:
                    a, b = -2.75, .15
                with t.at(0, 0, z + (.0 if a < -.5 else .005)):
                    t.box(a + R.uniform(-.05, .03), b + R.uniform(-.03, .06) - (.22 if a < -.5 else -.0), y + .005, y + .225, .0, .042, WOOD.dark(R.uniform(.72, 1.1)), e=.006)
        t.box(-2.6, 2.6, -.475, -.445, z + .045, z + .20, WOOD.dark(.9), e=.005)
    with t.at(-2.05, .30, 0, pitch=-5.5):                               # ladder through the hatch
        for y in (-.20, .20):
            log(t, (0, y, .0), (0, y, 3.05), .030, WOOD, 6)
        for i in range(10):
            log(t, (0, -.20, .25 + i * .29), (0, .20, .25 + i * .29), .016, OLDWOOD, 5)
    # gin wheel with a bucket
    t.rod((1.3, .3, 4.95), (1.3, -1.05, 4.95), CP, TU, 8)
    t.rod((1.3, -.45, 4.2), (1.3, -.45, 5.0), CP, TU, 8)
    coupling(t, 1.3, -.48, 4.93)
    with t.at(1.3, -.95, 4.74):
        t.turn([(.05, -.03), (.13, -.03), (.10, 0), (.13, .03), (.05, .03)], DARK, 16, axis="x", caps=True)
        t.tube([(0, 0, 0), (-.045, 0, .0), (-.045, 0, .15), (.0, 0, .19)], .008, DARK, 4)
    t.tube([(1.3, -1.06, 4.74), (1.3, -1.06, 1.62)], .010, ROPE, 5)
    t.tube([(1.3, -.84, 4.74), (1.30, -.80, 2.9), (1.25, -.56, 2.47)], .010, ROPE, 5)
    t.tube([(1.19, -1.06, 1.36), (1.22, -1.06, 1.55), (1.3, -1.06, 1.63), (1.38, -1.06, 1.55), (1.41, -1.06, 1.36)], .006, STEEL, 4)
    pail(t, 1.3, -1.06, 1.12, r=.15, h=.28, fill=CONC, yaw=90, handle=False)
    pail(t, .55, .05, 4.005, yaw=30)
    for i, (x, y, k, a) in enumerate(((-1.55, .06, 0, 4), (-1.50, .05, 1, 94), (-1.62, .04, 2, -5), (-.86, .12, 0, 82), (-.84, .08, 1, 7))):      # cement
        cement_bag(t, x, y, 4.0 + .125 * k, a, i in (2, 4))
    bottle(t, -2.2, .1, 4.004)
    for i, (y, k) in enumerate(((.18, 0), (.275, 0), (.37, 0), (.20, 1), (.30, 1))):                       # squared timber
        a = R.uniform(-.1, .1)
        timber(t, .75 + a, 2.35 + a, y - .042, y + .042, 4.004 + k * .084, 4.086 + k * .084, WOOD.dark(R.uniform(.8, 1.15)), e=.005)
    clay = lambda: S("cast", tuple(v * R.uniform(.75, 1.2) for v in (.27, .085, .045)), wear=0)      # noqa: E731
    if t.lod == 2:
        t.box(1.55, 2.25, -.18, .22, 1.999, 2.30, clay(), skip="b", solid=False)
    for k in range(5 if t.lod < 2 else 0):                              # bricks, laid loosely crosswise, the upper ones already taken
        for i in range((6, 6, 6, 4, 2)[k]):
            across = k % 2
            x, y = (1.66 + .26 * (i % 3), -.10 + .25 * (i // 3)) if across else (1.60 + .125 * i, 0)
            if across:
                with t.at(x + R.uniform(-.015, .015), y + R.uniform(-.02, .02), 2.0 + k * .073, yaw=R.uniform(-5, 5)):
                    t.box(-.12, .12, -.0575, .0575, 0, .071, clay(), e=.004)
            else:
                for y in (-.10, .15):
                    if (i + k) % 7 == 5:
                        continue
                    with t.at(x + R.uniform(-.008, .008), y + R.uniform(-.015, .015), 2.0 + k * .073, yaw=R.uniform(-4, 4)):
                        t.box(-.0575, .0575, -.12, .12, 0, .071, clay(), e=.004)
    for x, y, yaw, L in ((1.38, -.22, 35, .24), (1.30, .10, -20, .24), (1.16, -.10, 70, .13), (1.02, .22, 10, .10), (2.42, -.15, 80, .24)):      # fallen and broken ones
        chunk(t, x, y, 2.0, L, .115, .071, clay(), yaw, 0, 0, (4, 3, 2), .035 if L < .2 else .012)
    with t.at(.55, .0, 2.0, yaw=8):                                      # mortar tub with a shovel
        q = lambda a, b, z: [(x, y, z) for x, y in rect(-a, a, -b, b, .07, 3)]      # noqa: E731
        t.loft([q(.27, .17, 0), q(.33, .22, .23), q(.355, .245, .235), q(.355, .245, .25), q(.32, .21, .248), q(.30, .195, .15)], BLACKP.but(sl="plastic"), smooth=50, caps=(True, False))
        t.grid(lambda u, v: (-.315 + .63 * u, -.205 + .41 * v, .165 + .05 * math.sin(u * 3.1) * math.sin(v * 3.1) + .012 * math.sin(u * 17) * math.sin(v * 13)), 8, 6, CONC.dark(.8))
        with t.at(.05, .02, .19, yaw=25, pitch=-62):
            shovel(t, 1.15)
    for x in X:                                                          # red and white paint on the standards
        for y in Y:
            for i in range(7 if t.lod < 2 else 0):
                t.rod((x, y, .42 + i * .19), (x, y, .42 + (i + 1) * .19), CP + .0016, S("steel", (.50, .035, .02) if i % 2 == 0 else (.68, .66, .60), wear=0), 8, caps=False)
    for z in (2.45, 2.95, 4.45, 4.95, 1.88, 3.88):                        # yellow ends of the ledgers
        for a in (-1, 1):
            y = -.50
            t.rod((a * 2.62, y, z), (a * 2.50, y, z), CP + .002, S("steel", (.62, .36, .03), wear=0), 8)
    dust_sheet(t, .10, 2.25, 4.95, 1.2, S("canvas", (.19, .22, .13), wear=0))
    dust_sheet(t, .16, 2.18, 1.88, 1.25, S("canvas", (.47, .41, .29), wear=0), .035, .62)
    with t.on((-1.2, -.535, 2.70), (1, 0, 0), (0, 0, 1)):
        t.plate(rect(-.56, .56, -.155, .155, .025), .012, RUST, e=.003)                          # the back is bare and rusty
        t.plate(rect(-.56, .56, -.155, .155, .025), .006, BLACKP, e=.002, z=.012)
        for x in (-.48, .48):                                            # straps on the back, screwed on, hooked over the rail
            t.box(x - .020, x + .020, -.30, .275, -.007, -.0005, GALV.dark(.8), e=.001)
            t.tube([(x, .255, -.004), (x, .285, -.035), (x, .265, -.066), (x, .235, -.062)], .010, GALV.dark(.8), 6)
            for y in (-.11, .11) if t.lod == 0 else ():
                t.rod((x, y, -.007), (x, y, -.017), .012, STEEL, 6, smooth=0)
        t.plate(rect(-.53, .53, -.135, .135, .02), .004, YELLOW, z=.018, e=.002)
        t.decal("o_nicht", (0, 0, .022), (1, 0, 0), (0, 1, 0), 1.0)
    for x in (-1.68, -.72):                                              # wired to both rails
        t.tube([(x, -.47, 2.96), (x, -.53, 2.965), (x, -.557, 2.90), (x, -.557, 2.52), (x, -.53, 2.43), (x, -.47, 2.44)], .005, STEEL, 4, closed=True)
    for x in (-2.45, 0, 2.45):
        t.solid([(a, b, c) for a in (x - .06, x + .06) for b in (-.5, .5) for c in (0, 2)])
    for z in (1.9, 3.9):
        t.solid([(a, b, c) for a in (-2.6, 2.6) for b in (-.47, .5) for c in (z, z + .1)])


PIPE = S("cast", (.37, .36, .33), scale=1.6, wear=0)


def pipe(t, x, y, z, L, r, th=.06, socket=True):
    """concrete pipe along y from y, socket at the front; mould seams along it, pieces broken out of the rims"""
    with t.at(x, y, z):
        if t.lod == 2:
            n = 20 if L < 2 else 17
            t.turn([(r - th, 0), (r + .02, 0), (r, L)], PIPE, n, axis="y", caps=False)
            for a, b in (((r - th, .05), (0, .05)), ((0, L), (r, L))):
                t.turn([b, a] if b[0] else [a, b], BLACKP.but(shade=.15), n, axis="y", caps=False)
            return
        R = t.rnd
        q = r + .035 if socket else r
        k = .20 if socket else .01
        g, w, a0 = R.uniform(.72, 1.10), R.uniform(.94, 1.03), R.uniform(0, 1)
        st = PIPE.but(col=(PIPE.col[0] * g, PIPE.col[1] * g, PIPE.col[2] * g * w))
        bites = [(R.uniform(0, 1), R.uniform(.010, .030), R.uniform(.018, .042), f) for f in (0, 0, 0, 1, 1)]      # place, width, depth, which rim
        prof = ((r - th, L), (r - th, .02), (r - th + .012, 0), (q - .012, 0), (q, .012), (q, k), (r, k + .06), (r, L * .6), (r, L - .012), (r - .010, L), (r - th, L))

        def fn(u, v):
            i = round(v * 10)
            rr, yy = prof[i]
            for c, b, d, f in bites:
                e = abs((u - c + .5) % 1 - .5) / b
                e = max(0, 1 - e * e) ** .5 * (1 + .10 * math.sin(u * 150 + c * 50))
                if f == 0 and i in (3, 4):
                    rr, yy = rr - d * .8 * e * (i == 3), yy + d * e * (1 if i == 4 else .15)
                elif f and i in (8, 9):
                    rr, yy = rr - d * .6 * e * (i == 9), yy - d * e * (i == 8)
            a = -6.2832 * (u + a0)
            return (rr * math.cos(a), yy, rr * math.sin(a))
        patch(t, fn, 64, 10, st, 34, fine=True)
        if t.lod == 0:
            for s in (0, .5):                                                # seams left by the mould
                a = 6.2832 * (a0 + s + .13)
                c, d = math.cos(a), math.sin(a)
                for r1, y0, y1 in ((r, k + .07, L - .014), (q, .016, k - .004)):
                    e = V((-d, 0, c))
                    p = [V((c * f, yy, d * f)) + e * o for yy in (y0, y1) for o, f in ((-.009, r1 - .002), (0, r1 + .004), (.009, r1 - .002))]
                    for j in (0, 1):
                        t.poly([p[j + 3], p[j + 4], p[j + 1], p[j]], st.dark(.97), smooth=60)


@prop(3.8)
def pipe_stack_b(t):
    """six concrete pipes, 2.4 m long, stacked 3-2-1 on timbers between wedges, 2.9 m wide; the sockets face +X"""
    r = .40
    for y in (-.75, .75):
        t.box(-1.55, 1.55, y - .07, y + .07, -.02, .10, OLDWOOD, e=.01)
        for s in (-1, 1):
            with t.at(s * 1.093, y, .10, yaw=0 if s > 0 else 180):
                if t.lod < 2:
                    t.prism([(-.10, 0), (.24, 0), (.24, .22)], -.06, .06, WOOD, e=.006)
    w = 2 * r + .075                                                    # the sockets touch
    for j in range(3):
        for i in range(3 - j):
            if t.lod < 2 and i == 2 - j:                                 # stencil on the open side
                with t.at((i - (2 - j) / 2) * w, 0, .10 + r + j * w * .866):
                    a = math.radians((68, 62, 30)[j])
                    c = (r * math.sin(a), -.60 + .25 * (j % 2), r * math.cos(a))
                    t.decal("dn800", c, (0, 1, 0), (-math.cos(a), 0, math.sin(a)), .42, bend=True)
            pipe(t, (i - (2 - j) / 2) * w, -1.2 + t.rnd.uniform(-.06, .06) + .04 * j, .10 + r + j * w * .866, 2.4, r)
    t.solid([(x, y, z) for x in (-1.3, 1.3) for y in (-1.2, 1.2) for z in (0, .9)] + [(x, y, 1.9) for x in (-.4, .4) for y in (-1.2, 1.2)])


@prop(4.0)
def pipe_stack(t):
    """three large concrete pipes, 1.3 m in diameter, as sleeping quarters: mattress, curtain, lantern and door bell; 4 x 2 m, openings face +X"""
    r = .66
    for y in (-.65, .65):
        t.box(-2.0, 2.0, y - .08, y + .08, -.02, .09, OLDWOOD, e=.01)
        for x, f in ((-.72, 1), (-.72, -1), (.72, -1), (.72, 1)):
            with t.at(x + f * .287, y, .09, yaw=0 if f > 0 else 180):
                t.prism([(-.10, 0), (.16, 0), (.16, .16)], -.07, .07, WOOD, e=.006)
    P = ((-.72, .0, .09 + r), (.72, .05, .09 + r), (.0, .02, .09 + r + 1.44 * .866))
    for i, (x, y, z) in enumerate(P):
        pipe(t, x, -.95 + y, z, 1.9, r, .075)
    x, y, z = P[1]                                                       # bedroom
    blue, tick = S("canvas", (.10, .16, .24), wear=0), S("canvas", (.16, .22, .32), wear=0)

    def mattress(u, v):                                                    # striped, with a rounded edge and a hollow
        q = 6.2832 * u
        c, s = math.cos(q), math.sin(q)
        k = (abs(c) ** 5 + abs(s) ** 5) ** -.2
        f = (1 - (2 * v - 1) ** 14) ** .5
        return (x + .455 * c * k, -.90 + 1.72 * v, z - .335 + .075 * s * k * f - .03 * (s > 0) * math.exp(-(c * k * 1.6) ** 2) + .006 * math.sin(v * 24) * math.sin(q * 3) * (s > 0))
    patch(t, mattress, 30, 16, lambda u, v: tick if int(u * 30) % 3 == 1 else SHEET, 55)

    def quilt(u, v):                                                       # thrown back; its end hangs out over the rim of the pipe
        p = 2 * u - 1
        s = -.36 + 1.90 * (1 - v) - .10 * math.sin(p * 2.2)                # from the front edge inwards
        out = max(0, -s)
        over = .085 * (1 - p ** 4) + .030 * math.sin(p * 6 + s * 2.5) + .022 * math.sin(s * 8 + p * 2) + .010 * math.sin(p * 11 - s * 6)
        px = x + .19 + .27 * p
        rim = z - .235
        if out:
            b = min(1, out * 9)
            return (px + .015 * math.sin(out * 9), -.95 - .055 * math.sin(b * 1.57) - .022 * math.sin(p * 7.5 + 1) * b, rim + over * (1 - b) - max(0, out - .05) - .018 * math.sin(p * 6) * b)
        return (px, -.95 + s, rim + over * min(1, s * 6) + .06 * max(0, p - .5))
    wool = S("canvas", (.20, .10, .035), wear=0)
    t.grid(quilt, 20, 28, wool, thick=.014, smooth=85, back=wool.dark(.7))
    for v in (.90, .96):                                                   # stripes at the end
        sewn(t, quilt, .004, .996, v - .018, v + .018, SHEET, .004, 18, 1)
    with t.at(x - .17, -.64, z - .215, yaw=-9, roll=6):

        def pillow(u, v):                                                  # plump, pinched at the corners
            q, w = 6.2832 * u, math.pi * (v - .5)
            a, b = math.cos(q) * math.cos(w), math.sin(q) * math.cos(w)
            k = (abs(a) ** 4 + abs(b) ** 4 + 1e-9) ** -.25 * math.cos(w) ** .5
            e = math.hypot(a, b)
            dent = .035 * (v > .5) * math.exp(-((a * k - .1) ** 2 + (b * k) ** 2) * 5)
            return (.235 * a * k, .16 * b * k, .075 * math.sin(w) * (1.1 - .3 * e) - dent + .006 * math.sin(a * 13 + b * 9) + .035)
        patch(t, pillow, 24, 12, WHITEC, 70)
    t.tube([(x - .62, -1.0, z + .36), (x + .62, -1.0, z + .36)], .011, STEEL, 7)
    for s in (-1, 1):                                                      # hooks of the rod
        t.tube([(x + s * .60, -.94, z + .40), (x + s * .60, -1.0, z + .40), (x + s * .60, -1.0, z + .345)], .008, STEEL, 5)

    def drape(x0, x1, L0, L1, m, ph):
        """curtain from x0 to x1 on rings, L0 and L1 long at its edges, m folds"""
        def fn(u, v):
            d = 1 - v                                                       # from the rod down
            f = math.sin(6.2832 * m * (u + .05 * math.sin(u * 9 + ph)))
            deep = (.018 + .034 * d) * (.75 + .35 * math.sin(u * 7 + ph))
            L = L0 + (L1 - L0) * u
            return (x0 + (x1 - x0) * u * (1 + .10 * d) + .02 * math.sin(d * 4 + u * 9) * d, -1.0 + deep * f - .02 * d, z + .335 - .012 * (1 - math.cos(6.2832 * m * u)) * (v > .99) - L * d - .018 * d * math.sin(u * 23 + ph))
        t.grid(fn, 8 * m, 8, blue, smooth=80)
        for i in range(m + 1 if t.lod == 0 else 0):
            q = x0 + (x1 - x0) * i / m
            t.tube([(q, -1.0 + .021 * math.cos(k * .7854), z + .352 + .021 * math.sin(k * .7854)) for k in range(8)], .003, STEEL, 4, closed=True)
    drape(x + .42, x + .58, .90, .62, 3, 0)
    drape(x - .60, x - .46, .58, .80, 3, 2)
    board(t, "o_belegt", .34, x + .02, -1.02, z + .50, st=WOOD)
    for s in (-1, 1):                                                      # hangs from two hooks in the rim
        t.tube([(x + .02 + s * .13, -1.01, z + .54), (x + .02 + s * .12, -.985, z + .64), (x + .02 + s * .12, -.93, z + .64)], .006, STEEL, 5)
    x, y, z = P[0]
    board(t, "o_frei", .34, x, -1.0, z + .50, st=WOOD)
    for s in (-1, 1):
        t.tube([(x + s * .13, -.99, z + .54), (x + s * .12, -.975, z + .64), (x + s * .12, -.93, z + .64)], .006, STEEL, 5)
    crate(t, x + .1, -.45, z - .585, .5, .3, .2)
    with t.at(x + .1, -.5, z - .385):                                      # lantern
        lantern(t)
    with t.at(1.55, -1.12, 0, yaw=-50):
        boot(t, 1.1)
    with t.at(1.74, -1.02, 0, yaw=-78):
        boot(t, 1.1)
    gull(t, .0, -.6, P[2][2] + r - .004, -100)
    for x, y, z in P:
        for s in (-1, 1):
            t.solid([(x + s * a, b, z + c) for a in (.50, r + .03) for b in (-.95, .95) for c in (-.45, .45)])
        t.solid([(x + a, b, z + c) for a in (-.5, .5) for b in (-.95, .95) for c in (-r, -.5)])
        t.solid([(x + a, b, z + c) for a in (-.5, .5) for b in (-.95, .95) for c in (.5, r)])


def lantern(t):
    """storm lantern, .30 m high"""
    if t.lod == 2:
        return
    with whole(t):
        t.turn([(.07, 0), (.075, .01), (.075, .05), (.035, .065), (.035, .08)], RED, 12)
        t.turn([(.035, .08), (.05, .12), (.046, .16), (.032, .185)], LAMP, 10, caps=False)
        t.turn([(.045, .185), (.05, .195), (.03, .235), (.03, .25), (0, .255)], RED, 12)
        for s in (-1, 1):
            t.tube([(s * .07, 0, .03), (s * .085, 0, .06), (s * .085, 0, .17), (s * .04, 0, .22)], .006, RED, 4, bend=.02)
        t.tube([(-.085, 0, .14), (-.07, .0, .28), (0, 0, .33), (.07, 0, .28), (.085, 0, .14)], .003, STEEL, 3)


@prop(4.4)
def plank_stack(t):
    """sawn timber on sleepers, 4 x 1.3 m, 1.1 m high, half under a tarpaulin held by blocks; ends of the planks face both ways along Y"""
    R = t.rnd
    for x in (-1.5, 0, 1.5):
        t.box(x - .07, x + .07, -.62, .62, -.02, .12, OLDWOOD, e=.01)
    z = .12
    for j in range(6):
        n, h = ((5, .055), (5, .055), (8, .10), (5, .055), (8, .10), (5, .055))[j]
        w = 1.16 / n
        for i in range(n):
            a, b = R.uniform(-.17, .10), R.uniform(-.10, .17)
            timber(t, -1.95 + a, 1.95 + b, -.58 + i * w + .006, -.58 + (i + 1) * w - .006, z, z + h, WOOD.dark(R.uniform(.66, 1.12)), e=.005)
        z += h
        for x in (-1.5, 0, 1.5):
            timber(t, x - .02, x + .02, -.58, .58, z, z + .028, OLDWOOD, e=0)
        z += .028
    y = -.60                                                               # the last layer: single planks, warped, not two alike
    for w, gap, a, b, yaw, tw in ((.17, .035, -.16, .05, .5, 1.6), (.13, .060, .22, -.10, -.9, -2.2), (.19, .030, -.05, .12, .3, 1.2), (.12, .075, -.30, .02, 1.1, -1.8), (.16, .040, .10, .06, -.5, 2.4), (.15, .0, -.12, -.05, .2, -1.4)):
        with t.at(0, y + w / 2, z, yaw=yaw), t.warp(lambda p, tw=tw, w=w: V((p.x, p.y, p.z + p.y * math.tan(math.radians(tw * p.x * 1.2)) + .006 * abs(tw) * w * p.x * p.x))):
            n0, st = len(t.F), WOOD.dark(R.uniform(.70, 1.15))
            e0, e1, h = R.uniform(-.02, .02), R.uniform(-.02, .02), .045
            X = [-1.95 + a + (3.9 + b - a) * i / 6 for i in range(7)] if t.lod == 0 else [-1.95 + a, 1.95 + b]
            X = [(p + (e0 if i == 0 else 0), p - (e0 if i == 0 else 0)) for i, p in enumerate(X)]
            with whole(t):
                for (p0, p1), (q0, q1) in zip(X[:-1], X[1:]):
                    for q in ([(p0, -w / 2, h), (q0, -w / 2, h), (q1, w / 2, h), (p1, w / 2, h)], [(p0, -w / 2, 0), (q0, -w / 2, 0), (q0, -w / 2, h), (p0, -w / 2, h)], [(q1, w / 2, 0), (p1, w / 2, 0), (p1, w / 2, h), (q1, w / 2, h)]):
                        t.poly(q, st)
                for (p0, p1), s in ((X[0], -1), (X[-1], 1)):
                    q = [(p0, -w / 2, 0), (p1, w / 2, 0), (p1, w / 2, h), (p0, -w / 2, h)]
                    t.poly(q if s > 0 else q[::-1], st)
                if t.lod == 0:                                              # split end
                    c, L = R.uniform(-.2, .2) * w, R.uniform(.25, .5)
                    t.poly([(X[0][0] - .001, c - .006, h + .0012), (X[0][0] + L, c + .01, h + .0012), (X[0][0] - .001, c + .006, h + .0012)], BLACKP.but(sl="wood", shade=.25))
            grained(t, n0, (1, 0, 0))
        y += w + gap
    z += .045
    # tarpaulin: its columns run from one hem over the stack to the other and are the lines of the folds, close together where a rope pulls them in
    C, N, M = (.35, 1.45), 54, 30
    col = [-.45 + 2.75 * i / N for i in range(N + 1)]
    for c in C:
        k = min(range(N + 1), key=lambda i: abs(col[i] - c))
        col[k] = c
    at, calm = graph(col), [col.index(c) for c in C]
    side_, top_ = [[folds(R, N, q, calm, (2, 3, 4, 5, 7)[:k]) for q, k in ((.050, 3), (.085, 5))] for _ in range(2)], [folds(R, N, .020, calm) for _ in range(2)]
    hem = [folds(R, N, .035) for _ in range(2)]
    lump = [graph([R.uniform(-.007, .007) for _ in range(M + 1)]) for _ in range(5)]
    B, E = .62, [0, .05, .12, .20, .30, .40, .50, .60, .70, .78, .85]
    V_ = [-B - q for q in E[:0:-1]] + [-B + 1.24 * i / 10 for i in range(11)] + [B + q for q in E[1:]]
    qv, M = graph(V_), len(V_) - 1

    def skin(u, v):
        x, q = at(u), qv(v)
        side, s, k = max(0, abs(q) - B), 1 if q > 0 else -1, int(q > 0)
        e = min((abs(x - c), c) for c in C)
        g = max(0, 1 - e[0] / .42)
        x += (e[1] - x) * g * .55 * math.exp(-side / .22) * min(1, abs(q) / B)          # gathered at the rope, spread below and in the middle
        pull = 1 - math.exp(-((x - e[1]) / .05) ** 2)
        w = max(0, min(1, (side - .16) * 2.6 + .35 * math.sin(x * 5 + s)))                 # small folds from the edge run together into few large ones
        fan = (side_[k][0](u) * (1 - w) + side_[k][1](u) * w) * min(1, side * 7)
        out = .035 + .11 * side * pull + fan * pull - .020 * (1 - pull)
        dent = math.exp(-((x - .90) ** 2 + (q - .06) ** 2) / .075)                     # sags between the ropes
        zz = z + .052 + (top_[0](u) * (1 - abs(q) / B) + top_[1](u) * abs(q) / B) * pull * (1 - dent) + lump[int(u * 24) % 5](v) * (1 - dent) - .012 * (1 - pull) - .036 * dent
        over = max(0, x - 2.13)
        if side:
            zz = z + .046 - side - .010 * (1 - pull)
        zz -= over * 1.5 + .03 * max(0, .06 - u) * 16
        return V((min(x, 2.15) + .04 * over, q if not side else s * (B + out), max(.022 + .012 * math.sin(x * 9 + s) + max(0, hem[k](u)), zz)))
    old, pale, mud = KHAKI.but(col=(.185, .175, .085)), KHAKI.but(col=(.30, .275, .155)), KHAKI.but(col=(.27, .21, .125))

    def worn(u, v):
        x, q = at(u), qv(v)
        side, s_ = abs(q) - B, 1 if q > 0 else -1
        m = .5 * noise.noise(V((x * 1.7, s_ * 3, 4)))
        f = max(0, min(1, (side - .50 + m) * 3.2))                                   # splashes from the ground
        w = .55 * max(0, 1 - abs(side + .03) * 5)                                 # bleached along the upper edge
        c = [(a + (b - a) * w) * (1 - f) + d * f for a, b, d in zip(old.col, pale.col, mud.col)]
        return old.but(col=tuple(c))
    patch(t, skin, N, M, worn, 17, fine=True)
    for a, b in ((.004, .030), (.970, .996)) if t.lod == 0 else ():                  # hems
        patch(t, lambda u, v: skin(u, a + (b - a) * v) + V((0, -.005 if a < .5 else .005, .002)), N, 1, old.dark(.72), 26)
    for x in C:                                                            # weights on a rope
        u, over_ = (calm[C.index(x)]) / N, []
        for k in range(33):                                               # lies in its groove
            q = skin(u, .06 + .88 * k / 32)
            s = 1 if k > 16 else -1
            over_.append(q + (V((0, 0, .012)) if abs(q.y) < B else V((0, s * .012, .003))))
        y0, y1 = over_[0].y - .10, over_[-1].y + .10
        L = curve([(x, y0, .285), *over_, (x, y1, .285)], 2)
        twine(t, L, .0125)
        for y, s in ((y0 - .03, -1), (y1 + .03, 1)):                          # broken lumps of concrete, the rope is tied to an iron eye
            chunk(t, x + R.uniform(-.02, .02), y, -.02, .36, .20, .24, CONC.dark(R.uniform(.72, .95)), R.uniform(-16, 16), R.uniform(-5, 5), R.uniform(-4, 4), (8, 4, 6), .085)
            t.tube([(x - .035, y, .18), (x - .035, y, .275), (x + .035, y, .275), (x + .035, y, .18)], .0085, RUST, 8, bend=.03)
            if t.lod == 0:
                twine(t, [(x + .024 * math.cos(a), y + .004 * (a - 9) * s, .276 + .024 * math.sin(a)) for a in [i * .45 for i in range(43)]], .0105)
                twine(t, curve([(x, y - s * .03, .285), (x + .035, y + s * .01, .30), (x + .07, y + s * .05, .265), (x + .085, y + s * .09, .19), (x + .12, y + s * .115, .07), (x + .17, y + s * .12, .015)], 4), .0105)
    for i in range(9 if t.lod == 0 else 0):                                 # brass eyelets in the hem
        for v, s in ((.034, -1), (.966, 1)):
            q = skin((i + .5) / 9, v)
            with t.at(q[0], q[1] + s * .006, q[2] + .012):
                t.turn([(0, -.003), (.014, -.003), (.014, .004), (.020, .007), (.029, .004), (.030, -.004)][::s], YELLOW.but(sl="steel"), 10, axis="y", caps=False, sts=[BLACKP if k in ((0, 1) if s > 0 else (3, 4)) else YELLOW.but(sl="steel") for k in range(5)])
    pail(t, -1.3, -.1, z + .006, yaw=50)
    with t.at(-1.9, -.95, 0, yaw=24):
        timber(t, -.02, 1.9, -.09, .09, .0, .05, WOOD, e=.006)
    t.solid([(x, y, c) for x in (-2, 2) for y in (-.6, .6) for c in (0, z)])


SPOOL = WOOD.dark(.9)


def stand(t, h):
    """jack stand under the axle of a cable drum (axle along y, its middle h above the ground at the origin)"""
    steel = YELLOW.but(wear=.8)
    for a in (-1, 1):
        beam(t, (a * .44, 0, .05), (a * .055, 0, h - .30), .06, .06, steel, up=(0, 1, 0), e=.008)
        t.box(a * .47 - .075, a * .47 + .075, -.13, .13, -.01, .022, steel, e=.006)          # feet
        for y in (-.09, .09) if t.lod == 0 else ():
            with t.at(a * .47, y, .022):
                t.turn([(.016, 0), (.015, .012)], STEEL, 6, smooth=0)
        with t.on((0, -.006, 0), (1, 0, 0), (0, 0, 1)):                                     # gussets welded in
            q = [(a * .06, h - .33), (a * .165, h - .47), (a * .06, h - .47)]
            t.plate(q if a > 0 else q[::-1], .012, steel, e=0, z=-.012)
            q = [(a * .46, .05), (a * .30, .05), (a * .365, .20)]
            t.plate(q if a < 0 else q[::-1], .012, steel, e=0, z=-.012)
    t.box(-.42, .42, -.025, .025, .04, .09, steel, e=.008)
    beam(t, (-.27, 0, .30), (.27, 0, .30), .045, .045, steel, up=(0, 1, 0), e=.006)
    t.box(-.055, .055, -.055, .055, h - .50, h - .26, steel, e=.010)                          # nut, screw, handle bar
    t.turn([(.050, h - .26), (.050, h - .235), (.030, h - .232)], DARK, 16, caps=False)
    t.turn([(.024, h - .62), *[(q, h - .24 + .019 * i + d) for i in range(8) for q, d in ((.021, 0), (.027, .009))], (.024, h - .09)] if t.lod == 0 else [(.025, h - .62), (.025, h - .09)], STEEL, 10)
    t.rod((-.17, -.028, h - .165), (.17, .028, h - .165), .010, STEEL, 8)
    for s in (-1, 1):
        t.ball((s * .17, s * .028, h - .165), .016, STEEL, 8)
    t.box(-.075, .075, -.05, .05, h - .095, h - .062, steel, e=.006)                         # bearing shell and its clamp
    with t.at(0, 0, h):
        for st, lo, hi, w in ((steel, 90, 270, .05), (DARK, -90, 90, .035)):
            t.turn([(.041, -w), (.062, -w), (.062, w), (.041, w), (.041, -w)], st, 24, axis="y", caps=False, arc=(lo, hi), smooth=30)
        for s in (-1, 1):
            t.box(s * .083 - .024, s * .083 + .024, -.035, .035, -.014, -.001, steel, e=.002)
            t.box(s * .083 - .024, s * .083 + .024, -.035, .035, .001, .012, DARK, e=.002)
            t.rod((s * .085, 0, .012), (s * .085, 0, .030), .013, STEEL, 6)
        beam(t, (-.055, 0, -.075), (-.045, 0, -.045), .09, .03, steel, up=(0, 1, 0), e=0)


def splat(t, fn, r, st, nu=12):
    """dried splash on a curved surface: fn(a, b) -> point for small distances a, b in metres, slightly above the surface"""
    h = [t.rnd.uniform(0, 6) for _ in range(2)]
    P = [fn(q * math.cos(a), q * math.sin(a)) for j in range(nu) for a in [j * 6.2832 / nu] for q in [r * (1 + .16 * math.sin(2 * a + h[0]) + .12 * math.sin(3 * a + h[1]))]]
    c = fn(0, 0)
    for j in range(nu):
        t.poly([c, P[j], P[(j + 1) % nu]], st, smooth=70)


def spool(t, R0=.62, W=.62, r=.30, cable=S("rubber", (1, 1, 1), wear=0), full=.44, mark=None):
    """cable drum along y, its axis at the origin: flanges of planks, staves, turns of cable"""
    R = t.rnd
    for s in t.sides():
        n = 48 if t.lod == 0 else 14
        with t.on((0, W / 2 - .05, 0), (-1, 0, 0), (0, 0, 1)):
            if t.lod < 2:                                                # planks in one piece from edge to edge
                m = max(6, round(2 * R0 / .15))
                for i in range(m):
                    a, b = -R0 + 2 * R0 * i / m, -R0 + 2 * R0 * (i + 1) / m - .004
                    V_ = [a + (b - a) * j / (6 if t.lod == 0 and i in (0, 1, m - 2, m - 1) else 2) for j in range(7 if t.lod == 0 and i in (0, 1, m - 2, m - 1) else 3)]
                    h = [max(.0, R0 * R0 - v * v) ** .5 - .003 + R.uniform(-.004, .0) for v in V_]
                    o = [(x, v) for x, v in zip(h, V_)] + [(-x, v) for x, v in zip(h[::-1], V_[::-1])]
                    o = [p for k, p in enumerate(o) if math.dist(p, o[k - 1]) > .004]
                    d, n0 = R.uniform(0, .004), len(t.F)
                    t.plate(o, .046 + d, SPOOL.dark(R.uniform(.86, 1.04) * (.80 if i in (0, m - 1) else 1)), e=0)
                    grained(t, n0, (1, 0, 0), (1, 3, 4, 5, 7, 8))
            else:
                t.plate([(R0 * math.cos(i * 6.2832 / n), R0 * math.sin(i * 6.2832 / n)) for i in range(n)], .05, SPOOL, e=0, grain=(1, 0, 0))
            for q in (-R0 * .5, R0 * .5):
                b = math.sqrt(R0 * R0 - (abs(q) + .07) ** 2) - .02
                timber(t, q - .065, q + .065, -b, b, .050, .078, SPOOL.dark(.82), e=.006, rows=(1, 4, 7, 9))
                for i in range(4 if t.lod == 0 else 0):                   # nails
                    with t.at(q + .03 * (-1) ** i, -b + .05 + (2 * b - .1) * i / 3, .078):
                        t.turn([(.009, 0), (.007, .004)], DARK, 5)
            t.turn([(.105, .05), (.105, .080), (.085, .084), (.050, .084), (.045, .0)], DARK, 20, caps=False)
            if t.lod == 0:
                for i in range(6):
                    with t.at(r * .78 * math.cos(i * 1.047 + .52), r * .78 * math.sin(i * 1.047 + .52), .05):
                        t.turn([(.030, .003), (0, .004)], DARK, 9, caps=False)
                        t.turn([(.018, .004), (.017, .016)], STEEL, 6, smooth=0)
                t.turn([(R0 + .004, .012), (R0 + .004, .036)], RUST, n, caps=False, smooth=30)      # steel band
            if mark and s > 0:
                t.decal(mark, (0, R0 * .36, .079), (1, 0, 0), (0, 1, 0), R0 * .75)
    a = W / 2 - .05
    t.solid([(R0 * math.cos(i * .785), y, R0 * math.sin(i * .785)) for i in range(8) for y in (-W / 2, W / 2)])
    if full:
        d = .064 * R0 / .85                                              # one bead for each turn of the cable
        n = max(5, round(2 * a / d))
        w = 2 * a / n
        p = [(full + q * w * .5, -a + (i + f) * w) for i in range(n) for f, q in ((0, 0), (.25, .9), (.75, .9))]
        t.turn([*p, (full, a)] if t.lod == 0 else [(full + w * .4, -a), (full + w * .4, a)], cable, 28 if R0 > .5 else 16, axis="y", caps=False, smooth=75)
    else:
        n = 16 if t.lod < 2 else 8
        for i in range(n):                                                # staves
            q = [(r * math.sin(k * 6.2832 / n), y, r * math.cos(k * 6.2832 / n)) for k, y in ((i, -a), (i + 1, -a), (i + 1, a), (i, a))]
            n0 = len(t.F)
            t.poly(q[::-1] if (V(q[1]) - V(q[0])).cross(V(q[2]) - V(q[1])).dot(V((q[0][0], 0, q[0][2]))) < 0 else q, SPOOL.dark(t.rnd.uniform(.72, 1.1)), grain=(0, 1, 0))
            grained(t, n0, (0, 1, 0))


@prop(4.0)
def cable_drums_b(t):
    """large cable drum on two jack stands, its cable unrolled in loops on the ground, and an empty drum leaning beside it; 3.6 m wide, front +X"""
    with t.at(-.5, .2, .98):
        spool(t, .85, .80, .36, full=.62, mark="b_strom")
        t.rod((0, -.78, 0), (0, .78, 0), .040, STEEL, 16)
        for s in (-1, 1):
            t.turn([(.041, s * .52 - .02), (.058, s * .52 - .018), (.058, s * .52 + .018), (.041, s * .52 + .02)], DARK, 16, axis="y", caps=False)       # set collars
    for y in (-.45, .85):
        with t.at(-.5, y, 0, yaw=0 if y < 0 else 180):
            stand(t, .98)
    r, C = .030, V((1.30, -.45, 0))
    P = [(-.95, .0, 1.47), (-.72, .0, 1.60), (-.5, .0, 1.648), (-.28, .0, 1.635), (-.02, .0, 1.57), (.22, -.01, 1.42), (.37, -.02, 1.18), (.43, -.03, .85), (.47, -.04, .50), (.53, -.05, .22), (.68, -.07, .060), (.92, -.06, .032)]
    m = 14
    loops = []
    for i in range(int(2.55 * m) + 1):                                     # loops, none like the other, they cross each other
        a, k = 1.75 - 6.2832 * i / m, i / m
        q = (.50 + .05 * math.sin(k * 8 + 1) - .07 * (k > 1) * min(1, (k - 1) * 3)) * (1 + .10 * math.sin(2 * a + k))
        over = max(0, math.sin(k * 6.2832 * 1.0 + .4)) ** 2 * min(1, max(0, k - .6) * 3)
        loops.append(C + V((q * 1.12 * math.cos(a) + .06 * k, q * .84 * math.sin(a) - .05 * k, r + 2 * r * over * (1 + (k > 1.7)))))
    t.tube(curve(P + loops, 2), r, RUBBER, 9)
    a, b = loops[-2], loops[-1]
    with t.on(b, b - a, (0, 0, 1)):                                          # shrunk cap with a pulling eye
        t.turn([(r, -.05), (r * 1.25, -.045), (r * 1.25, .06), (r * .8, .085), (0, .09)], RED.but(sl="plastic"), 16, axis="x", caps=False)
        t.tube([(.075 + .038 * (1 - math.cos(q)), 0, .030 * math.sin(q)) for q in [j * .5236 for j in range(12)]], .007, STEEL, 6, closed=True)
    with t.at(.75, .9, .585, yaw=10, roll=-14):
        spool(t, .55, .5, .2, full=0)
    for s in (-1, 1):                                                      # chocks
        with t.at(.75 + s * .30, .78, 0, yaw=10 if s > 0 else 190):
            t.prism([(-.06, -.01), (.16, -.01), (.16, .12)], -.10, .10, WOOD.but(sl="log"), e=.004)
    mound(t, -.95, -.50, 0, .30, .24, .07, DRIFT, 8, 20, 1.5)
    for x, y in ((-1.45, .30), (.12, 1.05), (1.35, .55)):
        tuft(t, x, y, 0, 8, .20, DRY)
        tuft(t, x + .09, y - .05, 0, 6, .13, LEAF)


def parasol(t, H, r, cols, n=8, drop=.32):
    """sunshade on a pole: cloth that hangs slack between the ribs, scalloped fringe, ribs and stretchers below"""
    t.rod((0, 0, -.1), (0, 0, H + .05), .020, WOOD if r < 1.1 else GALV, 12)
    hub = H - drop * r * 1.05 - .16
    with whole(t):
        t.turn([(.021, hub - .05), (.038, hub - .045), (.038, hub + .02), (.021, hub + .025)], BLACKP, 12, caps=False)
        for i in range(n):
            a0, a1 = 6.2832 * i / n, 6.2832 * (i + 1) / n
            st = cols[i % len(cols)].but(sl="canvas", wear=0)

            def sec(u, v, k=0.0):
                a, m = a0 + (a1 - a0) * u, math.sin(math.pi * u)
                q = r * v * (math.cos((a1 - a0) / 2) / math.cos(a - (a0 + a1) / 2) * .5 + .5 - .050 * m * v * v)
                return V((q * math.cos(a), q * math.sin(a), H - drop * r * v ** 1.30 - .085 * r * m ** .8 * v * (1.35 - .6 * v) - k))
            t.grid(lambda u, v: sec(v, max(u, .02)), 5, 6, st, smooth=75, thick=.003, back=st.dark(.55))

            def fringe(u, v):
                p, a = sec(u, 1), a0 + (a1 - a0) * u
                w = .012 * math.sin(u * 6.2832 * 2 + i) * v
                return p + V((w * math.cos(a), w * math.sin(a), .002 - v * (.075 + .050 * math.sin(math.pi * u) ** .6)))
            t.grid(lambda u, v: fringe(u, 1 - v), 6, 1, st, smooth=75, thick=.002, back=st.dark(.6))
            if t.lod < 2:
                t.tube([fringe(u / 6, 1) for u in range(7)], .006, cols[(i + 1) % len(cols)].but(sl="canvas", wear=0), 3)      # binding
                t.tube([sec(0, v, .012) for v in (.03, .25, .5, .75, 1)], .006, STEEL, 5)          # rib
                t.ball(sec(0, 1, .010), .012, BLACKP, 6)
                t.tube([(.036 * math.cos(a0), .036 * math.sin(a0), hub), sec(0, .55, .016)], .005, STEEL, 5, caps=False)
        t.turn([(.05, H - .012), (.045, H + .012), (.018, H + .03)], cols[0].but(sl="canvas", wear=0), 12, caps=False)
        t.ball((0, 0, H + .065), .028, WOOD, 12)


# ------------------------------------------------------------------ supply
def jerrycan(t, x, y, z, yaw=0, st=OLIVE):
    with t.at(x, y, z, yaw=yaw), whole(t):
        if t.lod == 2:
            t.box(-.17, .17, -.08, .08, 0, .46, st, skip="b")
            return
        t.prism(soften([(-.17, 0), (.17, 0), (.17, .36), (.08, .45), (-.17, .45)], .035, 2), -.08, .08, st, e=.014)
        for s in (-1, 1) if t.lod < 2 else ():
            for a in (-1, 1):
                beam(t, (-a * .11, s * .082, .08), (a * .11, s * .082, .32), .012, .016, st, up=(0, s, 0), e=0)
        for y_ in (-.045, 0, .045) if t.lod < 2 else ():
            t.tube([(-.13, y_, .445), (-.12, y_, .49), (.02, y_, .49), (.03, y_, .445)], .008, st, 5)
        with t.at(.125, 0, .41, pitch=45):
            t.turn([(.032, -.02), (.032, .03), (0, .035)], DARK, 8)


def floodlight(t, x, y, z, yaw, pitch=18):
    """lamp of a light mast, shining towards local +x"""
    with t.at(x, y, z, yaw=yaw, pitch=pitch), whole(t):
        t.box(-.10, .05, -.19, .19, -.13, .13, GREY, e=.025)
        t.box(.05, .075, -.21, .21, -.15, .15, BLACKP, e=.01)
        t.box(.072, .082, -.175, .175, -.115, .115, LAMP, e=.004)
        for i in range(6 if t.lod == 0 else 0):
            t.box(-.135, -.10, -.16 + i * .06, -.15 + i * .06, -.10, .10, GREY, e=0)
        if t.lod < 2:
            t.tube([(0, -.21, 0), (0, -.24, 0), (0, -.24, -.20), (0, .24, -.20), (0, .24, 0), (0, .21, 0)], .012, DARK, 5)


@prop(6.0)
def generator_light(t):
    """light mast, 5.6 m high, on a two-wheel generator cart with outriggers and a cable reel; 2.6 x 2.4 m, front +X"""
    body = S("paint", (.52, .29, .03))
    t.box(-.95, .95, -.50, .50, .46, .56, DARK, e=.01)
    # rounded hood
    o = soften([(-.50, 0), (.50, 0), (.50, .72), (.34, .86), (-.34, .86), (-.50, .72)], [.01, .01, .1, .1, .1, .1])
    with t.on((-.92, 0, .56), (0, 1, 0), (0, 0, 1)):
        t.plate(o, 1.42, body, e=.02, smooth=50)
    for s in (-1, 1):
        with t.on((0, s * .501, .60), (-s, 0, 0), (0, 0, 1)):
            for x0 in (-.42 if s > 0 else -.38, .22 if s > 0 else .30):
                t.plate(rect(x0 - .30, x0 + .30, .04, .58, .03), .012, body, e=.006)
            for i in range(8 if t.lod == 0 else 0):
                t.box((.06 if s > 0 else .12), (.46 if s > 0 else .52), .12 + i * .05, .145 + i * .05, .010, .024, DARK, e=0)
            t.tube([(-.52 + .1 * (s < 0), .32, .012), (-.52 + .1 * (s < 0), .32, .04), (-.40 + .1 * (s < 0), .32, .04), (-.40 + .1 * (s < 0), .32, .012)], .009, STEEL, 5)
    for x in (-.55, .15, .40) if t.lod < 2 else ():                       # seams over the bonnet, hinges along it, latches
        t.tube([(x, .505, .62), (x, .505, 1.28), (x, .34, 1.424), (x, -.34, 1.424), (x, -.505, 1.28), (x, -.505, .62)], .007, body.dark(.45), 4, bend=.09)
    for s in (-1, 1) if t.lod == 0 else ():
        for x in (-.75, -.35, .0, .28):
            t.rod((x - .05, s * .425, 1.363), (x + .05, s * .425, 1.363), .013, DARK, 7)
        for x in (-.72, .0):
            t.box(x - .02, x + .02, s * .515 - .010, s * .515 + .010, .60, .68, STEEL, e=.003)
        t.decal("y_run", (-.30, s * .5145, .80), (0, 0, -1), (-s, 0, 0), .34, .55)
    t.box(-.34, -.10, -.5180, -.5135, .98, 1.10, STEEL, e=.002)             # maker's plate
    t.tube([(-.25, -.12, 1.42), (-.25, -.12, 1.50), (-.25, .12, 1.50), (-.25, .12, 1.42)], .014, DARK, 7, bend=.04)
    t.decal("warn_tri", (-.64, -.515, 1.05), (1, 0, 0), (0, 0, 1), .18)
    t.decal("s_24v", (-.22, -.515, .74), (1, 0, 0), (0, 0, 1), .22)
    t.decal("panel", (-.925, 0, 1.02), (0, -1, 0), (0, 0, 1), .56)
    t.tube([(-.6, .2, 1.40), (-.6, .2, 1.60), (-.72, .2, 1.68)], .035, RUST, 8, bend=.05)
    t.rod((-.1, -.66, .33), (-.1, .66, .33), .035, DARK, 8)
    for s in (-1, 1):
        with t.at(-.1, s * .64, .33):
            t.turn([(.19, -.085), (.29, -.10), (.325, -.075), (.33, 0), (.325, .075), (.29, .10), (.19, .085)], RUBBER, 24, axis="y", caps=False)
            q = s
            prof = [(.20, -.07), (.18, -.03), (.08, .03 * q), (.07, .06 * q), (0, .065 * q)] if q > 0 else [(0, -.065), (.07, -.06), (.08, -.03), (.18, .03), (.20, .07)]
            t.turn(prof, body, 16, axis="y", caps=False)
            t.turn([(.0, -.05), (.19, -.05)] if q > 0 else [(.19, .05), (0, .05)], DARK, 12, axis="y", caps=False)
        t.grid(lambda u, v: (-.1 + .42 * math.cos(math.pi * (1 - u) * .84 + .25), s * (.52 + .24 * (v if s > 0 else 1 - v)), .33 + .42 * math.sin(math.pi * (1 - u) * .84 + .25)), 8, 1, body, thick=.008)
    # drawbar with jockey wheel, outriggers
    beam(t, (-.95, -.32, .50), (-1.75, 0, .48), .07, .07, DARK)
    beam(t, (-.95, .32, .50), (-1.75, 0, .48), .07, .07, DARK)
    t.tube([(-1.78, -.05, .48), (-1.92, -.05, .48), (-1.92, .05, .48), (-1.78, .05, .48)], .016, DARK, 6, bend=.04)
    t.rod((-1.62, 0, .12), (-1.62, 0, .72), .028, STEEL, 8)
    with t.at(-1.62, 0, .10):
        t.turn([(.03, -.03), (.09, -.03), (.10, 0), (.09, .03), (.03, .03)], RUBBER, 12, axis="y")
    for x in (-.80, .80):
        for s in (-1, 1):
            t.rod((x, s * .46, .51), (x, s * 1.10, .51), .030, DARK, 6)
            t.rod((x, s * 1.10, .03), (x, s * 1.10, .72), .024, STEEL, 7)
            with t.at(x, s * 1.10, 0):
                t.turn([(.10, -.01), (.10, .015), (.03, .045)], DARK, 10)
                t.rod((-.07, 0, .72), (.07, 0, .72), .010, STEEL, 5)
    # mast: three telescoping lattice-free tubes with collars and guy wires
    t.box(.60, .90, -.13, .13, .56, .80, DARK, e=.015)
    for z0, z1, r in ((.6, 2.3, .062), (2.2, 3.9, .048), (3.8, 5.35, .034)):
        t.rod((.75, 0, z0), (.75, 0, z1), r, GALV, 10)
        t.rod((.75, 0, z1 - .08), (.75, 0, z1), r + .018, DARK, 10)
    t.rod((.75, -.72, 5.28), (.75, .72, 5.28), .026, GALV, 8)
    for y, yw in ((-.60, -112), (-.20, -94), (.20, 94), (.60, 112)):
        floodlight(t, .75, y, 5.50, yw)
    for a in ((.80, 1.10, .74), (.80, -1.10, .74), (-.80, 1.10, .74), (-.80, -1.10, .74)):
        b = V((.75, 0, 3.86))
        t.rod(a, b, .007, STEEL, 4)
        t.rod(V(a).lerp(b, .05), V(a).lerp(b, .13), .018, DARK, 6)            # turnbuckle
    with t.at(.84, .0, 1.25):                                            # winch
        t.turn([(.07, -.06), (.07, -.05), (.035, -.05), (.035, .05), (.07, .05), (.07, .06)], DARK, 10, axis="y")
        t.tube([(0, .06, 0), (0, .11, 0), (.10, .11, .05), (.10, .19, .05)], .009, STEEL, 5)
    t.tube(curve([(-.9, -.3, .80), (-1.05, -.45, .5), (-1.1, -.8, .05), (-.6, -1.25, .02), (.1, -1.3, .02), (.4, -1.05, .02)], 5), .016, S("plastic", (.50, .12, .02), wear=0), 6)
    jerrycan(t, -1.15, .75, 0, 20)
    jerrycan(t, -1.20, .52, 0, 8)
    t.solid([(x, y, z) for x in (-.95, .95) for y in (-.7, .7) for z in (0, 1.45)])
    t.solid([(x, y, z) for x in (.68, .82) for y in (-.07, .07) for z in (1.4, 5.4)])


def extinguisher(t, x, y, z):
    with t.at(x, y, z), whole(t):
        t.turn([(.06, 0), (.072, .015), (.072, .40), (.055, .45), (.025, .47), (.025, .51), (0, .515)], RED, 14)
        t.box(-.018, .018, -.10, .03, .50, .525, BLACKP, e=.004)
        t.box(-.016, .016, -.11, .02, .545, .560, BLACKP, e=.004)
        t.tube([(.02, 0, .50), (.10, -.01, .46), (.105, -.02, .25), (.085, -.03, .12)], .010, RUBBER, 5, bend=.04)
        t.rod((.085, -.03, .12), (.082, -.032, .04), .014, BLACKP, 6, r2=.022)
        t.turn([(.0735, .20), (.0735, .30)], WHITE, 14, arc=(-140, -40), caps=False)


def axe(t, x, y, z, roll=0):
    """fire axe lying against a wall, handle down"""
    with t.at(x, y, z):
        with t.on((0, 0, 0), (math.cos(math.radians(roll)), 0, math.sin(math.radians(roll))), (0, 0, 1)):
            t.box(-.018, .018, -.72, .09, -.014, .014, WOOD, e=.006)
            t.plate(soften([(.03, .00), (.03, .07), (.09, .08), (.17, .125), (.175, .04), (.17, -.055), (.09, -.005)], .006, 1), .022, STEEL, e=.008, z=-.011)
            t.plate([(-.03, .065), (-.03, .01), (-.15, .025), (-.15, .035)], .022, STEEL, e=.006, z=-.011)


def binlid(t):
    """domed lid of a dustbin with pressed ring and handle, its rim at z = -.03"""
    t.turn([(.222, -.03), (.252, -.034), (.258, -.022), (.252, .0), (.215, .020), (.205, .019), (.19, .030), (.10, .05), (0, .06)], GALV, 26, caps=False, sts=[GALV] * 2 + [S("rust", (.42, .43, .42), wear=.4)] + [GALV] * 5)
    t.tube([(-.07, 0, .05), (-.055, 0, .095), (.055, 0, .095), (.07, 0, .05)], .009, GALV, 6)


def tin(t, x, y, z, col, yaw=0, roll=90, r=.040, h=.105):
    """opened food tin with a paper label and its lid bent up"""
    bare = S("steel", (.60, .57, .50), wear=0)
    with t.at(x, y, z, yaw=yaw, roll=roll), whole(t):
        t.turn([(0, .003), (r - .003, .003), (r, 0), (r + .001, .006), (r - .001, .010), (r - .001, h - .010), (r + .001, h - .005), (r, h), (r - .003, h - .002), (r - .003, .006), (0, .006)], bare, 14, caps=False, sts=[bare] * 4 + [col] + [bare] * 3 + [bare.dark(.5)] * 2)
        if t.lod == 0:
            t.turn([(r + .0004, h * .36), (r + .0004, h * .66)], S("plastic", (.66, .62, .50), wear=0), 14, caps=False)
            with t.at(0, r, h, roll=68):
                t.plate([((r - .004) * math.cos(a), -r + (r - .004) * math.sin(a)) for a in [j * .5236 for j in range(12)]], .002, bare, e=0)


def sheet_of_paper(t, x, y, z, name, w=.24, yaw=0):
    """page of print, blown about and curled up at two corners"""
    h, a = w * 1.33, t.rnd.uniform(0, 6)
    with t.at(x, y, z, yaw=yaw):
        t.grid(lambda u, v: ((u - .5) * w, (v - .5) * h, .008 + .020 * abs(u - .5) * (1 + math.sin(v * 5 + a)) + .05 * max(0, u + v - 1.45) ** 1.3 + .05 * max(0, .55 - u - v) ** 1.3), 6, 6, WHITE.but(sl="canvas", wear=0), smooth=70, thick=.0015)
        t.decal(name, (0, 0, .03), (1, 0, 0), (0, 1, 0), w * .96, h * .96, bend=True, lift=.002)


@prop(3.0)
def fire_point(t):
    """fire point, 2.6 m wide and 2.3 m high: whitewashed plank wall under a small roof with numbered buckets, axe, hook and extinguisher, sand box in front; front +X"""
    R = t.rnd
    red, lime = S("painted_wood", (.36, .035, .022), wear=0), S("painted_wood", (.70, .67, .58), wear=0)
    for x in (-1.15, 1.15):
        timber(t, x - .05, x + .05, .03, .13, -.1, 2.16, OLDWOOD, e=.008)
    for i in range(8):
        timber(t, -1.24 + R.uniform(-.01, .01), 1.24 + R.uniform(-.01, .01), 0, .03, .52 + i * .185, .52 + i * .185 + .182, lime.dark(R.uniform(.84, 1.02) * (.82 if i == 0 else 1)), e=.006)
    t.solid([(x, y, z) for x in (-1.25, 1.25) for y in (0, .13) for z in (0, 2.3)])
    for a, b, c, d in ((-1.26, 1.26, .47, .535), (-1.26, 1.26, 1.985, 2.045), (-1.27, -1.205, .535, 1.985), (1.205, 1.27, .535, 1.985)):      # red frame
        timber(t, a, b, -.022, .0, c, d, red, e=.005)
    with t.at(0, .02, 2.16, roll=-16):                                   # corrugated roof, folded down to the front
        t.grid(lambda u, v: (-1.42 + 2.84 * u, -.38 + .76 * v, .06 + .012 * math.cos(u * 2.84 / .076 * 6.283)), 74, 1, CORRG, thick=.006, smooth=70) if t.lod == 0 else t.box(-1.42, 1.42, -.38, .38, .05, .07, CORRG, e=0)
        for y in (-.30, .26):
            timber(t, -1.36, 1.36, y - .025, y + .025, .0, .046, OLDWOOD, e=.005)
    for x in (-1.15, 1.15):
        beam(t, (x, .04, 1.72), (x, -.27, 2.215), .05, .05, OLDWOOD)
    t.decal("o_sand", (.28, -.665, .30), (1, 0, 0), (0, 0, 1), 1.05)
    # numbered buckets on hooks, one is a flowerpot by now
    for i, x in enumerate((-.94, -.56, -.18)):
        t.box(x - .035, x + .035, -.008, .0, 1.80, 1.90, DARK, e=.002)
        t.tube([(x, .0, 1.86), (x, -.13, 1.86), (x, -.155, 1.885), (x, -.16, 1.91)], .010, DARK, 7, bend=.02)
        t.tube([(x - .146, -.172, 1.475), (x - .135, -.165, 1.60), (x - .085, -.150, 1.76), (x - .02, -.140, 1.868), (x + .02, -.140, 1.868), (x + .085, -.150, 1.76), (x + .135, -.165, 1.60), (x + .146, -.172, 1.475)], .005, STEEL, 5)
        pail(t, x, -.175, 1.26, RED, r=.135, h=.25, handle=False, fill=SANDY if i == 1 else SOIL if i == 2 else None)
        t.decal(f"n{i + 1}", (x, -.175 - .118, 1.375), (1, 0, 0), (0, -.14, 1), .105, bend=True)
        t.rod((x - .05, -.012, 1.35), (x + .05, -.012, 1.35), .010, DARK, 6)                    # rest against the wall
    for k in range(5):
        flower(t, -.18 + .07 * math.cos(k * 1.26), -.175 + .07 * math.sin(k * 1.26), 1.47, .15 + .06 * (k % 2), BLOSSOM[k % 2], .06, False)
    tuft(t, -.18, -.175, 1.47, 8, .15, LEAF, .014, 1.2)
    t.box(.90, 1.14, -.006, .004, .95, 1.56, red, e=.002)                     # red fields behind the tools: what is missing shows
    extinguisher(t, 1.02, -.10, .98)
    for z in (1.10, 1.32):
        t.tube([(.94, .0, z), (.94, -.10, z), (1.02, -.178, z), (1.10, -.10, z), (1.10, 0, z)], .006, STEEL, 5, bend=.03)
    with t.on((.40, -.002, 1.72), (1, 0, 0), (0, 0, 1)):
        t.plate([(-.045, -.60), (.045, -.60), (.045, -.03), (.09, -.03), (.175, -.085), (.205, -.07), (.21, .05), (.20, .155), (.165, .155), (.09, .105), (.045, .115), (-.045, .115), (-.045, .09), (-.175, .06), (-.175, -.0), (-.045, -.015)], .006, red, e=0)
    axe(t, .40, -.03, 1.72, 0)
    for z in (1.62, 1.22):
        t.tube([(.345, 0, z), (.345, -.058, z), (.455, -.058, z), (.455, 0, z)], .007, DARK, 5, bend=.015)
    log(t, (.76, -.05, .72), (.76, -.05, 1.80), .018, WOOD, 10)          # hook pole
    with t.on((.76, -.05, 1.80), (0, 0, 1), (1, 0, 0)):
        t.turn([(.022, -.10), (.022, .0), (.014, .02), (.010, .14), (.001, .17)], DARK, 10, axis="x")
    t.tube(curve([(.76, -.05, 1.82), (.81, -.05, 1.855), (.845, -.05, 1.82), (.835, -.05, 1.775)], 4), [.011] * 10 + [.008, .005, .003], DARK, 7)
    for z in (1.28, 1.66):
        t.tube([(.725, 0, z), (.725, -.075, z), (.795, -.075, z), (.795, 0, z)], .007, DARK, 5, bend=.015)
    # sand box, its lid thrown open against the wall and held by chains
    with t.at(.28, -.385, 0):
        for x in (-.60, .60):
            timber(t, x - .04, x + .04, -.25, .25, -.01, .045, OLDWOOD, e=.006)
        for j in range(3):
            z = .045 + j * .172
            timber(t, -.68, .68, -.275, -.245, z, z + .169, red.dark(R.uniform(.85, 1.05)), e=.005)
            timber(t, -.68, .68, .24, .27, z, z + .169, red.dark(R.uniform(.85, 1.05)), e=.005)
            for s in (-1, 1):
                timber(t, s * .665 - .015, s * .665 + .015, -.245, .24, z, z + .169, red.dark(R.uniform(.85, 1.05)), e=.005)
        for s in (-1, 1):                                                # corner irons, handles
            t.box(s * .665 - .020, s * .665 + .020, -.281, -.275, .05, .55, DARK, e=.002)
            t.tube([(s * .68, -.08, .38), (s * .72, -.07, .36), (s * .72, .07, .36), (s * .68, .08, .38)], .011, ROPE, 7)
        mound(t, 0, 0, .30, .535, .20, .17, SANDY, 14, 0, .8, .18, 0, 3)
        t.box(-.65, .65, -.245, .24, .28, .315, SANDY, e=0, skip="b", solid=False)
        t.solid([(x, y, z) for x in (-.68, .68) for y in (-.27, .27) for z in (0, .55)])
        with t.at(0, .292, .575, roll=-93):
            for j in range(3):
                timber(t, -.70, .70, -.585 + j * .194, -.585 + j * .194 + .191, 0, .025, red.dark(R.uniform(.9, 1.1)), e=.005)
            for x in (-.45, .45):                                       # battens inside, strap hinges outside
                timber(t, x - .045, x + .045, -.55, -.05, -.024, 0, red.dark(.85), e=.005)
                for y in (-.48, -.30, -.12) if t.lod == 0 else ():
                    with t.at(x, y, -.024, roll=180):
                        t.turn([(.009, 0), (.007, .005)], DARK, 6)
        for x in (-.45, .45):
            t.rod((x - .055, .282, .572), (x + .055, .282, .572), .013, DARK, 10)
            t.box(x - .045, x + .045, .269, .277, .43, .565, DARK, e=.002)
        for s in (-1, 1):
            chain(t, (s * .655, -.10, .53), (s * .655, .262, .93), .012)
            for y, z in ((-.10, .535), (.268, .93)):
                t.ball((s * .655, y, z), .014, DARK, 7)
    with t.at(-.12, -.40, .40, yaw=20, pitch=-4, roll=-14):
        shovel(t, 1.1)
    for x, y in ((-1.18, -.05), (1.22, .16), (-.62, .0)):
        tuft(t, x, y, 0, 8, .20, DRY)
        tuft(t, x + .09, y - .07, 0, 7, .13, LEAF)
    mound(t, -.52, -.42, 0, .28, .22, .06, DRIFT, 8, 20, 1.5)


@prop(2.6)
def fire_point_b(t):
    """fire cart: water barrel on two spoked wheels with a hand pump, hose, buckets and axe; 2.4 x 1.3 m, front +X"""
    if t.lod == 2:
        red = RED.but(sl="painted_wood")
        with t.at(.1, 0, .92):
            t.turn([(.32, -.60), (.39, 0), (.32, .60)], red, 20, axis="x")
        for s in (-1, 1):
            beam(t, (-1.45, s * .34, .58), (.85, s * .34, .58), .06, .07, OLDWOOD)
            with t.at(.1, s * .56, .46):
                for a, b in (((.46, .01), (.36, .01)), ((.36, -.01), (.46, -.01))):
                    t.turn([a, b][::-1] if a[1] > 0 else [a, b][::-1], DARK, 24, axis="y", caps=False)
                t.box(-.40, .40, -.01, .01, -.03, .03, red)
                t.box(-.03, .03, -.01, .01, -.40, .40, red)
        t.rod((-.25, 0, 1.28), (-.25, 0, 1.62), .07, S("steel", (.5, .30, .08), wear=0), 6)
        beam(t, (-.70, 0, 1.52), (.25, 0, 1.78), .04, .05, DARK)
        return
    with t.at(.1, 0, .92):
        t.turn([(0, -.58), (.30, -.58), (.30, -.60), (.33, -.60), (.37, -.35), (.385, 0), (.37, .35), (.33, .60), (.30, .60), (.30, .58), (0, .58)], RED.but(sl="painted_wood"), 30, axis="x", caps=False)
        for x in (-.50, -.22, .22, .50):
            r = .385 - .05 * (abs(x) / .6) ** 2
            t.turn([(r - .01, x - .025), (r + .008, x - .022), (r + .008, x + .022), (r - .01, x + .025)], DARK, 30, axis="x", caps=False)
        t.decal("y_meer", (0, -.36, .15), (1, 0, 0), (0, .5, 1), .41, bend=True)
    for s in (-1, 1):
        beam(t, (-1.45, s * .34, .58), (.85, s * .34, .58), .06, .07, OLDWOOD)
        with t.at(.1, s * .56, .46):
            t.turn([(.40, -.03), (.46, -.03), (.46, .03), (.40, .03), (.40, -.03)], DARK, 40, axis="y", caps=False, smooth=30)
            for i in range(10):
                a = i * .6283
                t.rod((.05 * math.sin(a), 0, .05 * math.cos(a)), (.41 * math.sin(a), 0, .41 * math.cos(a)), .020, RED.but(sl="painted_wood"), 5, caps=False)
            t.rod((0, -.07, 0), (0, .07, 0), .07, DARK, 10)
    t.rod((.1, -.6, .46), (.1, .6, .46), .03, DARK, 8)
    t.rod((-1.42, -.40, .58), (-1.42, .40, .58), .022, OLDWOOD, 7)
    t.box(-.75, -.68, -.05, .05, .0, .56, OLDWOOD, e=.008)
    beam(t, (-.715, -.38, .565), (-.715, .38, .565), .06, .05, OLDWOOD)
    for x in (-.25, .45):                                                # cradles under the barrel
        q = .385 - .05 * (abs(x - .1) / .6) ** 2 + .006
        o = [(q * math.cos(math.radians(a)), .92 + q * math.sin(math.radians(a))) for a in range(205, 336, 13)]
        with t.at(x - .03, 0, 0), t.on((0, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate([(-.40, .60), (.40, .60), (.40, .74), *o[::-1], (-.40, .74)], .06, OLDWOOD, e=.006, grain=(1, 0, 0))
    brass = S("steel", (.5, .30, .08), wear=0)                           # hand pump: cylinder, fork, rocker with two handles
    with t.at(-.25, 0, 1.26):
        t.turn([(.14, 0), (.14, .03), (.085, .045), (.075, .07), (.075, .33), (.088, .335), (.088, .37), (.05, .385), (.022, .39), (.022, .42), (0, .42)], brass, 20, caps=False, smooth=35)
        for i in range(6 if t.lod == 0 else 0):
            t.rod((.115 * math.cos(i * 1.047), .115 * math.sin(i * 1.047), .03), (.115 * math.cos(i * 1.047), .115 * math.sin(i * 1.047), .046), .012, STEEL, 6)
        t.rod((0, 0, .38), (.0, 0, .50), .014, STEEL, 7)
        for s in (-1, 1):
            t.box(.16, .21, s * .035 - .008, s * .035 + .008, .0, .58, DARK, e=.004)
        t.rod((.185, -.06, .55), (.185, .06, .55), .016, STEEL, 7)
    beam(t, (-.72, 0, 1.66), (.58, 0, 1.96), .04, .055, DARK)
    for x, z in ((-.70, 1.665), (.56, 1.955)):
        t.rod((x, -.26, z), (x, .26, z), .020, WOOD, 8)
    t.tube(curve([(-.18, .06, 1.42), (-.18, .20, 1.42), (-.18, .31, 1.30), (.15, .44, 1.10), (.55, .40, .90), (.70, .20, .80), (.655, -.02, .76)], 5), .022, BURLAP, 7)
    for i in range(4):
        t.tube([(.62 + .03 * (i % 2), -.02 + (.21 - .02 * i) * math.cos(k * .3142), .95 + .03 * i + (.21 - .02 * i) * math.sin(k * .3142)) for k in range(20)], .022, BURLAP, 7, closed=True)
    pail(t, -1.0, -.45, 0, RED)
    pail(t, -1.3, -.62, 0, RED, yaw=50)
    t.solid([(x, y, z) for x in (-.45, .65) for y in (-.62, .62) for z in (0, 1.3)])
    t.solid([(x, y, z) for x in (-1.5, -.45) for y in (-.38, .38) for z in (.5, .65)])


def bin_(t, lid=0, dent=None, name=None):
    """ribbed steel dustbin, .68 high, with handles, rusty at the foot; lid 0 on, 1 missing, 2 askew; dent: [(angle, height, depth, width)]"""
    with whole(t):
        if t.lod == 2:
            t.turn([(.19, 0), (.235, .63), (.01, .68)] if lid != 1 else [(.19, 0), (.235, .63), (.20, .63), (.17, .1), (0, .1)], GALV, 17, caps=False)
            return

        def push(p):
            a, k = math.atan2(p.y, p.x), 1
            for q, h, d, w in dent or ():
                e = (a - q + 9.4248) % 6.2832 - 3.1416
                k -= d * math.exp(-(e / w) ** 2 - ((p.z - h) / (w * .30)) ** 2)
            return V((p.x * k, p.y * k, p.z - .10 * (1 - k) * (p.z > .55)))
        R_ = S("rust", (.42, .43, .42), wear=.4)
        p, st = [(.0, .012), (.185, .012), (.19, 0), (.20, .004)], [R_, DARK, R_]
        for z in (.12, .30, .48):
            r = .20 + .03 * z / .6
            p += [(r, z - .02), (r + .010, z), (r, z + .02)] + ([(r + .004, z + .09)] if dent else [])
            st += [GALV] * (4 if dent else 3)
        p += [(.232, .62), (.244, .63), (.245, .642), (.236, .648), (.222, .635), (.212, .45), (.20, .25), (.19, .05), (0, .05)]
        st += [GALV] * 4 + [GALV.dark(.7)] * 3 + [RUST.dark(.5)] * 2
        with t.warp(push) if dent else contextlib.nullcontext():
            t.turn(p, GALV, 24, caps=False, sts=(st + [GALV] * 99)[:len(p) - 1])
            h = [t.rnd.uniform(0, 6) for _ in range(3)]

            def rot(u, v):                                               # rust creeping up from the foot
                a = 6.2832 * u
                z = .004 + v * (.050 + .018 * math.sin(3 * a + h[0]) + .012 * math.sin(7 * a + h[1]) + .012 * math.sin(13 * a + h[2]))
                return V(((.2012 + .05 * z) * math.cos(a), (.2012 + .05 * z) * math.sin(a), z))
            t.grid(rot, 40, 1, R_, smooth=70)
            for s in (-1, 1):
                t.tube([(s * .225, -.06, .50), (s * .27, -.05, .46), (s * .27, .05, .46), (s * .225, .06, .50)], .009, GALV, 6)
        if lid != 1:
            with t.at(0, 0, .640) if lid == 0 else t.at(.06, -.03, .655, pitch=11, roll=7):
                binlid(t)


@prop(3.2)
def dustbins(t):
    """four dustbins on a concrete slab before a plank screen, 2.9 m wide; one is being inspected by a gull, its content lies about; front +X"""
    R = t.rnd
    t.box(-1.40, 1.40, -.45, .50, -.05, .07, CONC, e=.02)
    for x in (-1.36, 0, 1.36):
        timber(t, x - .04, x + .04, .52, .60, -.1, 1.42, OLDWOOD, e=.006)
    for z in (.35, 1.12):
        timber(t, -1.44, 1.44, .48, .52, z, z + .09, OLDWOOD, e=.005)
    for i in range(19 if t.lod < 2 else 0):
        x = -1.43 + i * .151
        if i == 13:
            continue
        timber(t, x, x + .138, .455, .48, .10, 1.34 + R.uniform(-.03, .03), WOODP.dark(R.uniform(.9, 1.35)), e=.004)
    t.solid([(x, y, z) for x in (-1.44, 1.44) for y in (.45, .6) for z in (0, 1.35)])
    if t.lod == 2:
        for a, b in ((-1.43, .52), (.68, 1.43)):
            t.box(a, b, .455, .48, .10, 1.34, WOODP, solid=False)
    board(t, "b_muell", .92, -.62, .44, 1.08)
    for i, (x, y, l, d) in enumerate(((-1.02, .10, 0, [(4.2, .22, .16, .9)]), (-.42, .14, 2, [(4.9, .42, .34, .75), (3.4, .12, .20, .8)]), (.20, .10, 1, [(5.1, .20, .10, .7)]))):
        with t.at(x, y, .07, yaw=0, roll=(0, 2, 0)[i], pitch=(0, 3, 0)[i]):
            bin_(t, l, d)
    with t.at(.20, .10, .56):                                            # the open one is full to the brim
        mound(t, 0, 0, .0, .21, .21, .09, S("plastic", (.05, .05, .055), wear=0), 9, 0, .6, .3, 0, 3)
        for i, (c, n) in enumerate((((.50, .04, .02), 0), ((.05, .13, .30), 1), ((.62, .36, .03), 2))):
            tin(t, .11 * math.cos(i * 2.1 + .6), .11 * math.sin(i * 2.1 + .6), .085, S("plastic", c, wear=0), i * 80, 60)
        with t.at(-.04, .02, .11, yaw=35, pitch=-20):
            fishbone(t)
    gull(t, .20, -.128, .722, 72, 24)
    with t.at(1.02, .02, .07 + .245, yaw=-28):                            # the raided one lies on its side, run over once
        with t.at(0, .25, 0, roll=90):
            bin_(t, 1, [(1.57, .50, .42, .9), (.6, .25, .18, .7)])
    # torn bag in the mouth of the bin and what fell out
    bag = S("plastic", (.030, .032, .038), wear=0)
    h = [R.uniform(0, 6) for _ in range(3)]

    def skin(u, v):                                                       # v: from the ground up to the gathered neck
        a = 6.2832 * u
        r = .17 * math.sin(.55 + 2.45 * v) ** .75 + .012
        r *= 1 + (.05 + .22 * v ** 3) * math.sin(7 * a + h[0]) + .05 * math.sin(3 * a + h[1]) + .04 * math.sin(13 * a + v * 6 + h[2])
        return (.80 + r * 1.15 * math.cos(a) + .06 * v, -.60 + r * math.sin(a), -.01 + .25 * v ** .8 + .015 * math.sin(5 * a + v * 7))
    t.grid(skin, 30, 9, bag, smooth=50)
    for i in range(7 if t.lod < 2 else 0):                                  # tuft above the knot
        a = i * .9
        blade(t, [(.86, -.60, .22), (.86 + .035 * math.cos(a), -.60 + .035 * math.sin(a), .27), (.86 + .075 * math.cos(a), -.60 + .075 * math.sin(a), .29 + .02 * (i % 2))], .055, bag.dark(1.5), (math.cos(a), math.sin(a), .5), 1)
    t.tube([(.86 + .022 * math.cos(i * 1.05), -.60 + .022 * math.sin(i * 1.05), .225) for i in range(6)], .006, RED.but(sl="plastic"), 5, closed=True)
    for i, (x, y, c, yw, ro) in enumerate(((.33, -.74, (.52, .04, .02), 30, 90), (1.10, -.84, (.05, .14, .32), 115, 90), (.70, -.98, (.64, .36, .03), 200, 90), (.16, -.60, (.10, .26, .06), -20, 0))):
        tin(t, x, y, .040 if ro else 0, S("plastic", c, wear=0), yw, ro)
    sheet_of_paper(t, .42, -1.02, 0, "p_speise", .25, 24)
    sheet_of_paper(t, 1.16, -.56, 0, "p_tanz", .24, -38)
    with t.at(.02, -.86, .0, yaw=25, scale=1.5):
        fishbone(t)
    peel = S("plastic", (.66, .42, .03), wear=0)
    for i in range(4 if t.lod < 2 else 0):                                  # banana skin
        a = i * 1.5 + .4
        c, s = math.cos(a), math.sin(a)
        blade(t, [(1.42 + .008 * c, -.78 + .008 * s, .060), (1.42 + .04 * c, -.78 + .04 * s, .058), (1.42 + .085 * c, -.78 + .085 * s, .026), (1.42 + .13 * c, -.78 + .13 * s, .008), (1.42 + .16 * c, -.78 + .16 * s, .012)], .045, peel, (c * .4, s * .4, 1), 1.35)
    t.rod((1.42, -.78, .05), (1.425, -.775, .095), .009, peel.dark(.5), 7, r2=.006)
    with t.at(-.18, -.42, .24, roll=66):
        binlid(t)
    t.solid([(x, y, z) for x in (-1.25, .45) for y in (-.15, .38) for z in (0, .72)])
    t.solid([(x, y, z) for x in (.75, 1.3) for y in (-.35, .35) for z in (0, .55)])


def fishbone(t):
    bone = S("plastic", (.62, .58, .48), wear=0)
    with whole(t):
        t.rod((-.12, 0, .012), (.10, 0, .012), .005, bone, 4)
        t.ball((.12, 0, .014), .032, bone, 7, squash=(1.3, .8, .5))
        for i in range(5):
            t.rod((-.08 + i * .035, -.032 + .003 * i, .012), (-.08 + i * .035, .032 - .003 * i, .012), .003, bone, 3)
        t.plate([(-.11, 0), (-.16, -.04), (-.145, 0), (-.16, .04)][::-1], .006, bone, e=0, z=.01)


@prop(3.4)
def water_point(t):
    """water point: two barrels lying on a trestle below a sign, taps over a zinc trough, mirrors and towels; 3 x 1.4 m, 2.5 m high, front +X"""
    for x in (-1.25, 0, 1.25):
        for y in (.05, .75):
            log(t, (x, y, -.1), (x, y, 1.05), .05, OLDWOOD, 12)
        beam(t, (x, -.04, 1.07), (x, .84, 1.07), .09, .09, OLDWOOD)
        beam(t, (x + .055, .05, .25), (x + .055, .75, .85), .025, .09, WOOD)
    for y in (.16, .64):
        beam(t, (-1.45, y, 1.155), (1.45, y, 1.155), .09, .08, OLDWOOD)
    beam(t, (-1.35, .80, .30), (1.35, .80, .95), .09, .025, WOOD)
    blue, rusty = S("paint", (.045, .13, .21)), S("rust", (.10, .06, .03), wear=0)
    for x in (-.70, .70):
        with t.at(x - .55, .40, 1.50, pitch=90):
            drum(t, blue if x < 0 else OLIVE, 1.10, .36, n=28)
        if t.lod < 2:
            for e in (-.548, .548):                                       # rusty rims, the bung on top
                ring_(t, x + e, .40, 1.50, .368, rusty)
            t.rod((x + .22, .40, 1.845), (x + .22, .40, 1.880), .045, rusty, 12, e=.006)
            t.rod((x + .22, .40, 1.875), (x + .22, .40, 1.900), .028, STEEL, 6)
        for a in (-.3, .3):
            for s in (-1, 1):
                with t.at(x + a, .40 + s * .24, 1.19, yaw=0 if s > 0 else 180):
                    with t.at(yaw=90):
                        t.prism([(-.06, 0), (.13, 0), (.13, .15)], -.05, .05, WOOD, e=.005)
    for i in range(10 if t.lod == 0 else 0):                                # water and rust streaks
        x = (-.70, .70)[i % 2] + (-.49, -.25, .03, .26, .48)[i // 2]
        a0, N = (70, 50, 82, 60, 44)[(i * 2) % 5], []
        for k in range(6):                                                  # down the front of the drum
            a = math.radians(a0 - (55 + 9 * (i % 3)) * k / 5)
            n = V((0, -math.cos(a), math.sin(a)))
            N.append((V((x, .40, 1.50)) + n * .361, n))
        streak(t, N, .006 + .003 * (i % 3), S("rust", (.10, .05, .025), wear=0))
    for x in (-.09, .09):                                                  # sign between the barrels
        beam(t, (x, .16, 1.19), (x, .16, 2.36), .05, .05, OLDWOOD)
    for z in (2.10, 2.27):
        t.box(-.66, .66, .105, .135, z - .080, z + .080, WOOD.dark(.8 if z > 2.2 else .95), e=.006)
    with t.on((0, .105, 2.185), (1, 0, 0), (0, 0, 1)):
        t.plate(rect(-.61, .61, -.115, .115, .02), .006, blue, e=.002)
        t.decal("o_trink", (0, 0, .006), (1, 0, 0), (0, 1, 0), 1.18)
        t.bolts([(x, y) for x in (-.585, .585) for y in (-.09, .09)], .010)
    brass = S("steel", (.55, .34, .09), wear=0)
    t.tube([(-1.2, -.10, 1.02), (1.2, -.10, 1.02)], .020, GALV, 9)
    for x in (-.70, .70):                                                  # flange, elbow, valve with its wheel, tee
        c = V((x, .40, 1.50))
        d = (V((x, .10, 1.28)) - c).normalized()
        p = c + d * .355
        t.rod(p, p + d * .022, .058, rusty, 14, e=.004)
        for i in range(6 if t.lod == 0 else 0):
            u = V((math.cos(i * 1.047), 0, 0)) + d.cross(V((1, 0, 0))) * math.sin(i * 1.047)
            t.rod(p + u * .044 + d * .018, p + u * .044 + d * .032, .008, STEEL, 6, smooth=0)
        q = p + d * .07
        t.rod(p + d * .02, p + d * .05, .030, GALV, 8, smooth=0)
        t.tube([p + d * .01, q, (x, -.10, q.z - .01), (x, -.10, 1.02)], .018, GALV, 9, bend=.05)
        t.rod((x, -.10, 1.095), (x, -.10, 1.175), .030, brass, 8, smooth=0)
        t.rod((x, -.10, 1.135), (x, -.185, 1.135), .010, brass, 7)
        t.tube([(x + .042 * math.cos(i * .5236), -.180, 1.135 + .042 * math.sin(i * .5236)) for i in range(12)], .006, RED, 5, closed=True)
        for a in (0, 1.571):
            t.rod((x - .042 * math.cos(a), -.180, 1.135 - .042 * math.sin(a)), (x + .042 * math.cos(a), -.180, 1.135 + .042 * math.sin(a)), .004, RED, 4)
        t.rod((x - .045, -.10, 1.02), (x + .045, -.10, 1.02), .028, GALV, 9)
    for x in (-1.2, 1.2):
        t.rod((x - .02, -.10, 1.02), (x + .02, -.10, 1.02), .028, GALV, 6, smooth=0)
        t.tube([(x * .92, -.10, 1.042), (x * .92, .0, 1.05), (x * .92, .12, 1.10)], .008, STEEL, 5)
    for i, x in enumerate((-1.0, -.5, .0, .5, 1.0)):
        t.tube([(x, -.10, 1.0), (x, -.20, 1.0), (x, -.235, .965), (x, -.235, .93)], .013, brass, 7)
        t.rod((x, -.165, 1.0), (x, -.165, 1.045), .008, brass, 5)
        t.box(x - .035, x + .035, -.172, -.158, 1.042, 1.056, brass if i != 3 else RED, e=.003)
    # zinc trough with drain
    with t.at(0, -.30, 0):
        def tr(u, v):
            q = [(-.25, .70), (-.22, .56), (-.12, .50), (.12, .50), (.22, .56), (.25, .70)][round(v * 5)]
            return (-1.25 + 2.5 * u, q[0], q[1])
        t.grid(tr, 2, 5, GALV, thick=.010, back=GALV.dark(.8), smooth=60) if t.lod == 0 else t.box(-1.25, 1.25, -.24, .24, .52, .69, GALV, e=0, solid=False)
        for s in (-1, 1):
            with t.on((s * 1.25, 0, 0), (0, s, 0), (0, 0, 1)):
                t.plate([(-.25, .71), (-.22, .55), (-.12, .49), (.12, .49), (.22, .55), (.25, .71)], .012, GALV, e=0)
        t.box(-1.24, 1.24, -.19, .19, .535, .545, WATER, e=0)
        for s in (-1, 1):
            t.tube([(-1.27, s * .25, .70), (1.27, s * .25, .70)], .014, GALV, 6)
            beam(t, (s * 1.0, -.24, 0), (s * 1.0, .10, .50), .05, .05, OLDWOOD, up=(1, 0, 0))
            beam(t, (s * 1.0, .24, 0), (s * 1.0, -.10, .50), .05, .05, OLDWOOD, up=(1, 0, 0))
        t.tube([(.6, 0, .50), (.6, 0, .25), (.9, -.15, .06), (1.2, -.5, .03)], .022, RUBBER, 6, bend=.1)
    pail(t, -1.55, -.35, 0, yaw=30, fill=WATER)
    for i, (x, st) in enumerate(((-1.38, SHEET), (1.38, S("canvas", (.34, .07, .045), wear=0)))):
        t.rod((x, .05, 1.0), (x, -.14, 1.04), .008, DARK, 5)
        t.grid(lambda u, v: (x + (.05 + .06 * (1 - v) ** .5) * (2 * u - 1), -.125 - .02 * math.sin(u * 12) * (1 - v) - .01, 1.03 - .46 * (1 - v)), 8, 4, st, thick=.008, smooth=70)
    duck(t, .25, -.32, .535, 1.0, 40)
    t.solid([(x, y, z) for x in (-1.4, 1.4) for y in (0, .8) for z in (0, 1.85)])
    t.solid([(x, y, z) for x in (-1.25, 1.25) for y in (-.55, -.05) for z in (0, .7)])


def mudguard(t, x, a0, a1, col):
    """rounded sheet over the tyre of a wheel with its axle at x, .335 high, from angle a0 to a1, with stays"""
    R0 = .335
    t.grid(lambda u, v: (x + (.349 - .016 * abs(2 * v - 1) ** 2.2) * math.cos(a0 + (a1 - a0) * u), -.031 * (2 * v - 1), R0 + (.349 - .016 * abs(2 * v - 1) ** 2.2) * math.sin(a0 + (a1 - a0) * u)), 11, 2, col, thick=.0025, back=col.dark(.6), smooth=80)
    for q in (a1 - .25, a0 + .18):
        for s in (-1, 1):
            t.tube([(x, s * .046, R0), (x + .20 * math.cos(q), s * .040, R0 + .20 * math.sin(q)), (x + .334 * math.cos(q), s * .031, R0 + .334 * math.sin(q))], .0035, STEEL, 4, caps=False)


def drive(t, col):
    """chain wheel, chain, sprocket and chain guard of a bicycle, on its right side"""
    O, Q, r, q = V((-.10, 0, .30)), V((-.54, 0, .335)), .092, .034
    with t.on((O.x, .048, O.z), (1, 0, 0), (0, 0, 1)):
        o = [((r + (.004 if i % 2 else -.003)) * math.cos(i * 6.2832 / (28 if t.lod == 0 else 12)), (r + (.004 if i % 2 else -.003)) * math.sin(i * 6.2832 / (28 if t.lod == 0 else 12))) for i in range(28 if t.lod == 0 else 12)]
        t.plate(o, .004, STEEL, e=0, z=-.002, holes=[[(.055 * math.cos(k * 1.2566) + .020 * math.cos(j * 1.5708), .055 * math.sin(k * 1.2566) + .020 * math.sin(j * 1.5708)) for j in range(4)] for k in range(5)] if t.lod == 0 else ())
    with t.at(Q.x, 0, Q.z):
        t.turn([(0, .040), (q + .003, .044), (q + .003, .050), (.014, .052), (0, .052)], DARK, 14, axis="y", caps=False)
    for s in (1, -1):                                                     # links, drawn as alternating plates
        a, b = Q + V((.0, .048, s * (q + .003))), O + V((-.01, .048, s * (r + .002)))
        n = 8 if t.lod == 0 else 1
        for i in range(n):
            beam(t, a.lerp(b, i / n), a.lerp(b, (i + 1) / n), .008 if i % 2 else .005, .010, S("steel", (.20, .19, .18), wear=0), e=0)
    G = [(-.60, .362), (-.58, .388), (-.13, .412), (-.08, .415), (-.03, .400), (.005, .365), (.018, .315), (.012, .270), (-.004, .262), (-.006, .315), (-.022, .350), (-.055, .378), (-.10, .385), (-.52, .366)]
    with t.on((0, .060, 0), (-1, 0, 0), (0, 0, 1)):                       # half guard: over the upper run, round the chain wheel
        t.plate([(-x, z) for x, z in G], .005, col, e=0, z=-.0025)
    for x, z in ((-.50, .372), (-.06, .392)):
        t.rod((x, .030, z), (x, .060, z), .005, STEEL, 5)


def squeeze(t, x, y, z, col):
    """squeeze bottle for sauce, with its nozzle and a label"""
    c, white = S("plastic", col, wear=0), S("plastic", (.64, .60, .50), wear=0)
    with t.at(x, y, z), whole(t):
        t.turn([(.026, 0), (.031, .004), (.032, .030), (.028, .065), (.029, .090), (.032, .112), (.029, .132), (.021, .142)], c, 16, caps=False)
        t.turn([(.024, .140), (.024, .158), (.018, .164), (.011, .172), (.0045, .212), (.003, .216), (0, .216)], white if col[1] < .1 else RED.but(sl="plastic", wear=0), 14, caps=False)
        if t.lod == 0:
            t.turn([(.0325, .034), (.0288, .064), (.0296, .088)], white, 16, caps=False)
            t.turn([(.0305, .054), (.0293, .064), (.0294, .074)], c.dark(.6), 16, caps=False)


def bicycle(t, col, rack=None):
    """army bicycle along +x, wheels .68 m, upright"""
    R0 = .335
    if t.lod == 2:
        with whole(t):
            for x in (-.54, .54):
                with t.at(x, 0, R0):
                    for s in (-1, 1):
                        t.turn([(.27, s * .012), (.345, s * .012)][::-s], RUBBER, 20, axis="y", caps=False)
            for a, b in (((-.10, 0, .30), (-.25, 0, .90)), ((-.23, 0, .76), (.34, 0, .80)), ((-.10, 0, .30), (.37, 0, .70)), ((.33, 0, .90), (.54, 0, R0)), ((.25, -.28, .93), (.25, .28, .93))):
                t.rod(a, b, .018, col, 4, caps=False)
            if rack:
                t.box(-.76, -.36, -.16, .16, .71, .88, WOOD if rack == "crate" else CANVAS)
        return
    with whole(t):
        for x in (-.54, .54):
            with t.at(x, 0, R0):
                t.tube([(.318 * math.cos(i * .2618), 0, .318 * math.sin(i * .2618)) for i in range(24)], .018, RUBBER, 4, closed=True)
                t.turn([(.302, -.012), (.292, 0), (.302, .012)], STEEL, 24, axis="y", caps=False)
                t.rod((0, -.045, 0), (0, .045, 0), .020, STEEL, 6)
                if t.lod < 2:
                    for i in range(6 if t.lod == 0 else 3):
                        a = i * 1.0472 * (1 if t.lod == 0 else 2)
                        t.rod((0, .02 if i % 2 else -.02, 0), (.298 * math.cos(a), 0, .298 * math.sin(a)), .0028, STEEL, 3, caps=False)
            mudguard(t, x, *((.25, 3.60) if x < 0 else (.80, 3.45)), col)
        bb, st_, hd, hl = (-.10, 0, .30), (-.24, 0, .80), (.33, 0, .84), (.375, 0, .70)
        for a, b, r in ((bb, st_, .016), ((-.215, 0, .74), (.345, 0, .795), .014), (bb, hl, .017), (hd, hl, .019), (st_, (-.265, 0, .88), .013)):
            t.rod(a, b, r, col, 6, caps=False)
        for s in (-1, 1):
            t.rod((-.10, s * .035, .30), (-.54, s * .05, R0), .009, col, 5)
            t.rod((-.225, s * .018, .75), (-.54, s * .05, R0), .008, col, 5)
            t.tube([(.378, s * .03, .69), (.44, s * .045, .56), (.54, s * .05, R0)], .011, col, 5)
            t.tube([(.315, 0, .92), (.34, s * .12, .95), (.24, s * .27, .93), (.16, s * .28, .92)], .010, STEEL, 4)
            t.rod((.20, s * .276, .925), (.10, s * .285, .915), .015, LEATHER, 6)
        t.rod(hd, (.318, 0, .925), .012, STEEL, 6)
        t.loft([[(x, y * w, z + zz) for y, zz in ((-1, -.01), (1, -.01), (.7, .03), (-.7, .03))][::-1] for x, w, z in ((-.40, .075, .905), (-.33, .085, .90), (-.22, .035, .895), (-.12, .018, .89))], LEATHER, smooth=60)
        drive(t, col)
        for s, q in ((1, 1), (-1, -1)):
            t.rod((-.10, s * .07, .30), (-.10 + q * .15, s * .07, .30 - q * .07), .008, STEEL, 5)
            t.box(-.10 + q * .15 - .045, -.10 + q * .15 + .045, min(s * .08, s * .17), max(s * .08, s * .17), .29 - q * .07, .31 - q * .07, RUBBER, e=0)
        for s in (-1, 1):                                                # carrier
            t.tube([(-.26, s * .05, .70), (-.82, s * .06, .70)], .006, STEEL, 4)
            t.rod((-.72, s * .06, .70), (-.55, s * .055, R0), .005, STEEL, 4, caps=False)
        for x in (-.35, -.5, -.65, -.80):
            t.rod((x, -.06, .70), (x, .06, .70), .005, STEEL, 4, caps=False)
        with t.at(.44, 0, .83):
            t.turn([(.01, -.05), (.045, .0), (.045, .03), (0, .035)], STEEL, 8, axis="x", sts=[STEEL, STEEL, LAMP])
        t.rod((.37, 0, .80), (.42, 0, .83), .008, STEEL, 4)
    if rack == "crate":
        t.box(-.76, -.36, -.15, .15, .71, .725, OLDWOOD, e=0)
        for s in (-1, 1):
            for z in (.74, .84):
                t.box(-.76, -.36, min(s * .137, s * .15), max(s * .137, s * .15), z, z + .075, WOOD, e=0)
                t.box(-.56 + s * .2 - .006, -.56 + s * .2 + .006, -.15, .15, z, z + .075, WOOD, e=0)
        rock(t, -.50, .03, .78, .10, S("burlap", (.55, .33, .12), wear=0), .7, 6)
    elif rack == "roll":
        t.rod((-.56, -.24, .78), (-.56, .24, .78), .075, CANVAS, 10, e=.02)
        for y in (-.13, .13):
            t.rod((-.56, y - .015, .78), (-.56, y + .015, .78), .078, LEATHER, 10)


@prop(3.6)
def bike_rack(t):
    """bicycle shed: lean-to roof of corrugated sheet over a hoop rack, 3.4 x 2.1 m, 2.3 m high, with four bicycles and the front wheel of a fifth; front +X"""
    R = t.rnd
    for x in (-1.62, 1.62):
        log(t, (x, .85, -.1), (x, .85, 1.98), .05, OLDWOOD, 14)
        log(t, (x, -.75, -.1), (x, -.75, 2.24), .05, OLDWOOD, 14)
        beam(t, (x, -1.05, 2.33), (x, 1.05, 1.99), .07, .10, OLDWOOD)
        beam(t, (x, -.75, 1.75), (x, -.25, 2.14), .05, .06, OLDWOOD)
        for y in (.85, -.75):
            mound(t, x + .02, y, 0, .24, .20, .07, DRIFT, 8, 30 * x, 1.4, .25)
    timber(t, -.20, -.13, .83, .895, -.1, 2.03, OLDWOOD, e=.006)              # stud behind the boards
    for y, z in ((-.95, 2.38), (.0, 2.225), (.92, 2.075)):
        timber(t, -1.78, 1.78, y - .03, y + .03, z - .03, z + .02, OLDWOOD, e=.005)
    for k in range(4 if t.lod < 2 else 0):                              # overlapping sheets
        x0 = -1.85 + k * .90
        st = (CORRG, CORRG.dark(1.2), CORR.dark(.8), CORRG)[k]

        def sh(u, v):
            y = -1.18 + 2.36 * v
            return (x0 + 1.0 * u, y, 2.245 - .1625 * y + .016 + .010 * math.cos(u / .0769 * 6.2832) + .004 * (k % 2) + .006 * math.sin(y * 3 + k))
        if t.lod == 0:
            t.grid(sh, 39, 1, st, back=st.dark(.5), smooth=70)
        else:
            a, b, c, d = [(p[0], p[1], 2.245 - .1625 * p[1] + .03) for p in ((x0, -1.18), (x0 + .9, -1.18), (x0 + .9, 1.18), (x0, 1.18))]
            t.panel(a, b, c, d, .02, st, e=0)
    if t.lod == 2:
        t.panel((-1.85, -1.18, 2.47), (1.75, -1.18, 2.47), (1.75, 1.18, 2.09), (-1.85, 1.18, 2.09), .02, CORRG, e=0)
    # back wall: whatever boards were left over; bleached at the top, dirty below; one broke, one hangs on its last nail
    z = .14
    for i, (h, gap, col, f) in enumerate(((.15, .02, (.10, .12, .05), .62), (.11, .035, (.10, .12, .05), .8), (.18, .02, (.115, .135, .06), .95), (.12, .05, None, .95), (.15, .02, (.13, .15, .075), 1), (.10, .03, (.155, .17, .09), 1), (.17, .04, (.17, .185, .105), 1), (.12, .02, (.20, .21, .13), 1), (.14, .03, (.22, .225, .15), 1))):
        st = S("painted_wood", col, wear=0).dark(f * R.uniform(.92, 1.08)) if col else WOOD.dark(.95)
        if t.lod == 2:
            if i % 2 == 0:
                t.box(-1.7, 1.7, .895, .925, z, z + .22, st, e=0, solid=False)
            z += h + gap
            continue
        a, b = -1.70 + R.uniform(-.06, .05), 1.70 + R.uniform(-.05, .06)
        if i == 2:                                                      # broken off right of the stud
            timber(t, a, .34, .90, .925, z, z + h, st, e=.005)
            for q in range(5):
                timber(t, .33, .34 + R.uniform(.03, .15), .902, .923, z + h * q / 5, z + h * (q + 1) / 5 - .002, WOOD.dark(.9), e=.002)
            with t.at(1.02, 1.12, .016, yaw=-17):                         # the piece lies behind the shed
                timber(t, -.62, .62, -h / 2, h / 2, -.01, .015, st, e=.005)
        elif i == 6:                                                    # in two lengths, one slipped
            timber(t, a, -.18, .90, .925, z, z + h, st, e=.005)
            with t.at(1.55, -.027, z + h / 2, pitch=-4.5):
                timber(t, -1.70, .12, .90, .925, -h / 2, h / 2, st.dark(.88), e=.005)
        else:
            timber(t, a, b, .90, .925, z + R.uniform(-.006, .006), z + h, st, e=.005)
        for x in (-1.62, 1.62) if t.lod == 0 else ():              # nails with their rust
            for q in (.25, .75):
                t.rod((x, .899, z + h * q), (x, .895, z + h * q), .008, RUST, 5)
        z += h + gap
    for y in (.20, .62):                                                # rack
        t.rod((-1.55, y, .03), (1.55, y, .03), .020, GALV, 10)
    for i in range(5 if t.lod < 2 else 0):
        for s in (-.045, .045):
            x = -1.28 + i * .64 + s
            t.tube([(x, .20, .03), (x, .20, .42), (x, .62, .42), (x, .62, .03)], .0125, GALV, 5, bend=.0)
    cols = (S("paint", (.10, .11, .05)), S("paint", (.05, .11, .17)), None, S("paint", (.30, .19, .07)), RED)
    for i, c in enumerate(cols):
        x = -1.28 + i * .64
        if c is None and t.lod == 2:
            continue
        if c is None:                                                   # somebody was quicker: only the front wheel is left
            with t.at(x, .40, .335), whole(t):
                t.tube([(0, .318 * math.cos(k * .2244), .318 * math.sin(k * .2244)) for k in range(28)], .018, RUBBER, 6, closed=True)
                t.turn([(.302, -.012), (.292, 0), (.302, .012)], STEEL, 28, axis="x", caps=False)
                t.rod((-.045, 0, 0), (.045, 0, 0), .020, STEEL, 8)
                for k in range(8 if t.lod == 0 else 0):
                    a = k * .7854
                    t.rod((.02 if k % 2 else -.02, 0, 0), (0, .298 * math.cos(a), .298 * math.sin(a)), .0028, STEEL, 3, caps=False)
            t.tube([(x - .06, .33, .30), (x + .05, .30, .22), (x + .10, .45, .28), (x - .05, .48, .42), (x - .10, .40, .38)], .012, STEEL, 6, closed=True)
            continue
        with t.at(x + .005, -.10 + R.uniform(-.03, .03), 0, yaw=90 + R.uniform(-1.5, 1.5), roll=R.uniform(-2, 2)):
            bicycle(t, c, ("crate", None, None, "roll", None)[i])
    for x, y in ((-.6, 1.0), (1.72, .75)):
        tuft(t, x, y, 0, 8, .22, DRY)
        tuft(t, x + .10, y + .05, 0, 6, .15, LEAF)
    t.solid([(x, y, z) for x in (-1.7, 1.7) for y in (.85, .95) for z in (0, 2)])
    t.solid([(x, y, z) for x in (-1.45, 1.45) for y in (-.95, .75) for z in (0, 1.0)])


PAPERS = ("p_gesucht", "p_dienst", "p_tanz", "p_speise", "p_entlaufen", "p_befehl", "p_urlaub", "p_socke")


def paper(t, name, x, z, y, w=.21, tilt=0, curl=0.0):
    """sheet pinned to a board that faces -y; its lower edge bends away from the board"""
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    if t.lod == 0:
        t.decal(name, (x, y, z), (c, 0, s), (-s, 0, c), w, lift=.005)
        with t.on((x - s * w * .6, y - .005, z + c * w * .6), (1, 0, 0), (0, 0, 1)):
            t.turn([(.009, 0), (.010, .006), (.004, .012), (0, .012)], RED, 6) if t.rnd.random() < .6 else t.turn([(.009, 0), (.010, .006), (.004, .012), (0, .012)], S("paint", (.05, .11, .3)), 6)
    else:
        t.decal(name, (x, y, z), (c, 0, s), (-s, 0, c), w, lift=.008)


@prop(2.8)
def notice_board(t):
    """notice board under a shingle roof, 2.4 m wide, 2.6 m high, papers on both sides, with a boot scraper bench; front +X"""
    R = t.rnd
    for x in (-1.0, 1.0):
        t.box(x - .06, x + .06, -.06, .06, -.1, 2.22, OLDWOOD, e=.01)
        beam(t, (x, -.04, 1.86), (x, -.40, 2.16), .05, .06, OLDWOOD)
        beam(t, (x, .04, 1.86), (x, .40, 2.16), .05, .06, OLDWOOD)
        for s in (-1, 1):                                                # rafters, seen in the gables
            beam(t, (x, 0, 2.48), (x, s * .56, 2.10), .05, .07, OLDWOOD)
    t.box(-.94, .94, -.022, .022, .88, 1.94, PLY, e=0, solid=False)
    for s in (-1, 1):
        for a, b, c, d in ((-.94, .94, .86, .93), (-.94, .94, 1.90, 1.97), (-.94, -.87, .93, 1.90), (.87, .94, .93, 1.90)):
            t.box(a, b, min(s * .022, s * .05), max(s * .022, s * .05), c, d, WOODP.dark(1.2), e=.006, solid=False)
    beam(t, (-1.15, 0, 2.505), (1.15, 0, 2.505), .05, .05, OLDWOOD)
    for s in (-1, 1):                                                   # shingles in five rows
        for j in range(5):
            y0, z0 = .66 - .128 * j, 2.075 + .0868 * j
            x = -1.22 - (.07 if j % 2 else 0)
            while x < 1.20:
                w = R.uniform(.13, .22)
                x1 = min(1.24, x + w)
                x0 = max(-1.24, x)
                if x1 - x0 > .03:
                    with t.at((x0 + x1) / 2, s * y0, z0 + .012, yaw=0 if s < 0 else 180):
                        with t.at(roll=34.5 + R.uniform(-1, 1.5)):
                            hw = (x1 - x0) / 2 - .003
                            t.box(-hw, hw, R.uniform(-.012, .01), .19, 0, .016, WOOD.dark(R.uniform(.55, .95)), e=0, skip="b", grain=(0, 1, 0))
                x += w
        t.panel(*(((-1.2, -.63, 2.085), (1.2, -.63, 2.085), (1.2, 0, 2.505), (-1.2, 0, 2.505)) if s < 0 else ((1.2, .63, 2.085), (-1.2, .63, 2.085), (-1.2, 0, 2.505), (1.2, 0, 2.505))), .015, OLDWOOD, e=0)
    board(t, "o_brett", .90, 0, -.06, 2.10)
    spots = ((-.70, 1.58, -3), (-.42, 1.62, 2), (-.12, 1.57, 1), (.20, 1.62, -4), (.55, 1.56, 2), (-.60, 1.18, 4), (-.25, 1.20, -2), (.10, 1.17, 3), (.42, 1.20, -3), (.70, 1.17, 1))
    for i, (x, z, q) in enumerate(spots):
        paper(t, PAPERS[i % 8] if i < 8 else ("p_gesucht", "p_urlaub")[i - 8], x, z, -.022, R.uniform(.20, .25), q)
    with t.at(yaw=180):
        t.decal("map", (-.35, -.022, 1.42), (1, 0, 0), (0, 0, 1), .84)
        for i, (x, z, q) in enumerate(((.35, 1.62, 3), (.65, 1.55, -2), (.40, 1.2, -4), (.70, 1.15, 2))):
            paper(t, PAPERS[(i * 3 + 2) % 8], x, z, -.022, .22, q)
    # lamp over the board, bench
    for x in (-.55, .55):
        for y in (-.62, -.34):
            log(t, (x, y, -.08), (x, y, .40), .04, OLDWOOD, 7)
    t.box(-.85, .85, -.68, -.28, .40, .45, WOOD, e=.01)
    bottle(t, .62, -.42, .45)
    helmet(t, -.55, -.48, .465, yaw=40)
    t.solid([(x, y, z) for x in (-1.06, 1.06) for y in (-.06, .06) for z in (0, 2.3)])
    t.solid([(x, y, z) for x in (-.85, .85) for y in (-.68, -.28) for z in (0, .45)])


def streak(t, N, w, st):
    """run of rust or dirty water along the points and normals N, ending in a point"""
    P = [(p + n * .002, n.cross(N[-1][0] - N[0][0]).normalized() * w * (1 + .25 * math.sin(i * 2.1)) * (1 - i / (len(N) - 1)) ** .7) for i, (p, n) in enumerate(N)]
    for (p, a), (q, b) in zip(P[:-1], P[1:]):
        t.poly([p - a, p + a, q + b, q - b], st, smooth=60)


def sticker(t, name, a, z, w, h, r, curl=0.0, tilt=0.0, lift=.003, col=(.62, .58, .47), torn=False):
    """poster glued to a column of radius r at the angle a (degrees): paper with wrinkles, a corner that comes off, torn when it is an old one"""
    R = t.rnd
    if t.lod == 2:
        return
    ph, c, s, side = R.uniform(0, 6), math.cos(math.radians(tilt)), math.sin(math.radians(tilt)), R.choice((-1, 1))
    k = R.uniform(.72, 1.05)
    st = S("canvas", tuple(v * k for v in col), scale=1.6, wear=0)
    jag = [R.uniform(0, 1) for _ in range(40)]

    def fn(u, v):
        p, q = (2 * u - 1), (2 * v - 1)
        if torn:                                                          # ragged outline, one corner gone
            i = int((math.atan2(q, p) / 6.2832 + .5) * 24) % 24
            f = 1 - .42 * jag[i] * max(abs(p), abs(q)) ** 3
            p, q = p * f, q * f
        x, y = p * w / 2, q * h / 2
        x, y = x * c - y * s, x * s + y * c
        d = max(0, p * side - q - 1.05)                                     # the corner that lifts
        out = lift + .0035 * max(0, math.sin(p * 4 + q * 7 + ph)) ** 3 + curl * d ** 1.6
        g = math.radians(a) + (x - .25 * curl * d * side) / r
        return ((r + out) * math.cos(g), (r + out) * math.sin(g), z + y + .20 * curl * d)
    patch(t, fn, 8, 8, st, 50)
    if name:
        t.decal(name, (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z), (-c * math.sin(math.radians(a)), c * math.cos(math.radians(a)), s), (s * math.sin(math.radians(a)), -s * math.cos(math.radians(a)), c), w * .96, h * .96, bend=True, lift=.0025)


def ring_(t, x, y, z, r, st):
    """rolled rim of a lying drum"""
    with t.at(x, y, z):
        t.turn([(r - .014, -.008), (r, -.006), (r + .004, 0), (r, .006), (r - .014, .008)], st, 28, axis="x", caps=False)


PAPERCOL = {"p_tanz": (.72, .27, .02), "p_socke": (.81, .60, .11), "p_urlaub": (.19, .43, .51), "b_besuch": (.81, .43, .025), "b_tanz": (.81, .43, .025), "b_hunde": (.76, .74, .66)}


@prop(3.2)
def notice_board_b(t):
    """advertising column, 1.2 m thick and 3.1 m high, posters pasted over older ones, with a small tin roof and a gull; front +X"""
    R = t.rnd
    roof = CORRG.but(sl="paint")
    t.turn([(.72, -.05), (.72, .12), (.70, .16), (.64, .18)], CONC, 36, caps=False)
    t.turn([(.60, .15), (.60, 2.35)], S("plaster", (.50, .44, .33), wear=0), 40, caps=False)
    t.turn([(.60, .17), (.64, .18), (.64, .30), (.60, .32)], WOODP.dark(1.1), 40, caps=False, smooth=30)
    t.turn([(.60, 2.28), (.635, 2.285), (.64, 2.32), (.665, 2.34), (.68, 2.44), (.70, 2.455), (.78, 2.50), (.815, 2.55), (.82, 2.575), (.80, 2.585)], S("paint", (.10, .13, .06)), 48, caps=False, smooth=35)
    t.turn([(.805, 2.57), (.60, 2.72), (.36, 2.84), (.14, 2.92), (.10, 3.0), (0, 3.02)], roof, 48, caps=False, smooth=35)
    for i in range(12 if t.lod == 0 else 0):
        a = i * .5236
        t.tube([(r * math.cos(a), r * math.sin(a), z + .008) for r, z in ((.80, 2.575), (.60, 2.72), (.36, 2.84), (.15, 2.92))], .010, roof, 4)
        a += .26
        t.ball((.815 * math.cos(a), .815 * math.sin(a), 2.56), .011, STEEL, 5)
    t.turn([(.03, 3.0), (.03, 3.06), (.07, 3.10), (.07, 3.16), (.0, 3.22)], S("steel", (.55, .34, .09), wear=0), 16)
    for i in range(15):                                                  # what is left of older posters
        sticker(t, None, i * 97 + R.uniform(-14, 14), .55 + 1.55 * ((i * .618) % 1), R.uniform(.40, .70), R.uniform(.36, .62), .60, 0, R.uniform(-5, 5), .001 + .0006 * (i % 3), ((.52, .48, .38), (.30, .38, .40), (.50, .30, .10), (.42, .12, .07))[i % 4], True)
    #    name, angle, height, width, curl, tilt
    for i, (n, a, z, w, h, c, q) in enumerate((("p_urlaub", 12, 1.86, .46, .61, .05, -2), ("p_dienst", 50, 1.74, .30, .40, .03, 3), ("p_tanz", -32, 1.30, .50, .66, .07, 2), ("b_hunde", 32, 1.33, .58, .145, .02, -2),
                                               ("p_gesucht", 78, 1.14, .36, .48, .06, -4), ("p_speise", 22, .86, .32, .42, .05, 4), ("p_entlaufen", -18, .68, .34, .45, .04, -3), ("p_socke", -62, 1.84, .24, .32, .06, 5), ("b_besuch", -70, 1.56, .50, .125, .02, 1),
                                               ("p_befehl", 62, .62, .28, .37, .05, 2), ("p_gesucht", -98, 1.20, .30, .40, .05, 2), ("p_speise", 112, 1.78, .38, .50, .06, -3), ("b_tanz", 128, 1.34, .60, .094, .02, 2), ("p_entlaufen", 150, .92, .44, .58, .07, -2),
                                               ("p_dienst", -128, 1.76, .40, .53, .05, -2), ("p_befehl", 172, 1.66, .34, .45, .04, 4), ("p_tanz", -152, 1.08, .36, .48, .06, -4), ("p_urlaub", -112, .66, .30, .40, .05, 3), ("p_socke", -172, .62, .30, .40, .05, -3), ("p_socke", 104, .74, .24, .32, .06, 6))):
        sticker(t, n, a, z, w * 1.14, h * 1.14, .60, c, q, .004 + .0045 * (i % 4), PAPERCOL.get(n, (.62, .58, .47)))
    for i in range(9 if t.lod == 0 else 0):                              # rain runs down below the roof
        a = i * .70 + R.uniform(-.2, .2)
        h = R.uniform(.22, .55)
        n = V((math.cos(a), math.sin(a), 0))
        streak(t, [(n * .602 + V((0, 0, 2.29 - h * k / 4)), n) for k in range(5)], R.uniform(.012, .030), S("plaster", (.38, .33, .24), wear=0))
    for a in (-90, 90):
        q = math.radians(a)
        t.decal("o_brett", (.67 * math.cos(q), .67 * math.sin(q), 2.39), (-math.sin(q), math.cos(q), 0), (0, 0, 1), .62, .10, bend=True)
    gull(t, .0, -.02, 3.215, -70, -4)


# ------------------------------------------------------------------ after work
def piece(t, fn, nu, nv, st):
    t.grid(fn, nu, nv, st, smooth=80, thick=.005, back=st.dark(.85))


def wash(t, kind, x, y, z, st, k=1.0, ph=0.0, blow=.10, dots=None):
    """garment hanging from a line at the height z, its middle at x, blown towards -y. kinds: jacket, trousers, pants, sock, towel"""
    trim = st.dark(.72)

    def sheet(x0, x1, w0, w1, z0, z1, nu=5, nv=6, dx=0.0, hem=True):
        """piece between two heights; x0..x1 its upper edge, w0..w1 its lower one"""
        nu, nv = (round(nu * 1.3), round(nv * 1.25)) if t.lod == 0 else (nu, nv)

        def fn(u, v):
            w = 1 - v
            a, b = x0 + (x1 - x0) * u, w0 + (w1 - w0) * u
            zz = z0 + (z1 - z0) * v
            total = max(.01, z - zz)
            px = a + (b - a) * w + dx * (z1 - zz)
            pull = math.exp(-total * 5) * .035 * math.cos(px * 15)         # drawn up at the pegs
            return (x + px * k + .012 * math.sin(total * 9 + ph), y - blow * total ** 1.5 * (1.2 + .5 * math.sin(px * 5 + ph)) - .032 * min(1, total * 3) * math.sin(px * 19 + ph + total * 4) - .014 * math.sin(px * 37 + ph - total * 7), zz - .012 * math.sin(math.pi * u) * (v > .99 and z1 > z - .001) - pull * .4 - .012 * math.sin(px * 23 + ph) * (v < .01 and hem))
        piece(t, fn, nu, nv, st)
        return fn
    with whole(t):
        if kind == "jacket":                                             # on a hanger, its front open at the neck
            b = lambda h: y - blow * max(0, -.2 - h) ** 1.3 * 1.1      # noqa: E731
            f = garment(t, [(x, b(h), z + h * k, w * k, d * k) for h, w, d in ((-.92, .285, .095), (-.78, .268, .088), (-.64, .245, .080), (-.50, .258, .092), (-.36, .272, .100), (-.26, .268, .092), (-.205, .235, .074), (-.165, .150, .060), (-.135, .080, .052))], st, 20, 12, .010, ph, lid=.03)
            for s in (-1, 1):
                def arm(u, v, s=s):
                    q, h = 6.2832 * u, 1 - v
                    px = s * (.205 + .15 * min(1, h * 1.5) ** .6 + .02 * h)
                    w = (.066 - .012 * h) * (1 + .05 * math.sin(q * 2 + h * 9 + ph)) + .006 * math.sin(h * 24 + ph + q)
                    return (x + k * (px + w * math.cos(q) * .92), b(-.2 - .55 * h) - .012 * s * math.sin(ph) + k * (w * .80 * math.sin(q) - .03 * h * h), z + k * (-.175 - .62 * h - (.06 * math.cos(q) * s * v ** 4)))
                patch(t, arm, 10, 9, lambda u, v: trim if v < .12 else st, 70, .05)
                if t.lod == 0:
                    sewn(t, f, *sorted((.75 + s * .035, .75 + s * .125)), .56, .71, st.dark(.86), .010)     # chest pocket and flap
                    sewn(t, f, *sorted((.75 + s * .030, .75 + s * .130)), .67, .73, trim, .015, 2, 1)
                    sewn(t, f, *sorted((.75 + s * .040, .75 + s * .165)), .09, .31, st.dark(.86), .013)
                    sewn(t, f, *sorted((.75 + s * .035, .75 + s * .170)), .27, .34, trim, .019, 2, 1)
                    button(t, f, .75 + s * .08, .685, YELLOW.but(sl="steel"), .008)
                    button(t, f, .75 + s * .10, .285, YELLOW.but(sl="steel"), .008)
                    p = [V((x + s * k * q, y - .004, z + k * h)) for q, h in ((.105, -.143), (.225, -.190))]       # shoulder strap
                    t.grid(lambda u, v: p[0].lerp(p[1], u) + V((0, (v - .5) * .046, .012)), 2, 1, trim, thick=.005)
            sewn(t, f, .742, .768, .02, .90, trim, .008, 1, 5)
            for v in (.10, .25, .40, .53, .66, .79):
                button(t, f, .755, v, YELLOW.but(sl="steel"), .010)

            def collar(u, v):                                             # stands at the neck and falls over, points in front
                q = math.radians(282 + 336 * u)
                e = abs(2 * u - 1) ** 5
                o, h = ((0, -.160), (.004, -.098), (.018, -.096), (.046 + .016 * e, -.148 - .045 * e))[round(v * 3)]
                return (x + k * (.078 + o) * math.cos(q), y + k * (.056 + o) * math.sin(q) - .010 * e, z + k * h)
            patch(t, collar, 14, 3, st.dark(.85), 50, fine=True)
            if t.lod < 2:
                t.tube(curve([(x - .21 * k, y, z - .185 * k), (x - .07, y, z - .125), (x, y, z - .10), (x + .07, y, z - .125), (x + .21 * k, y, z - .185 * k)], 2), .012, WOOD, 6)
                t.tube([(x, y, z - .10), (x, y, z - .035), (x + .02, y, z - .018), (x + .024, y, z), (x, y, z + .016), (x - .02, y, z + .004)], .004, STEEL, 5)
        elif kind == "trousers":
            b = lambda h: y - blow * max(0, -h) ** 1.4 * .9      # noqa: E731
            f = garment(t, [(x, b(h), z + h * k, w * k, d * k) for h, w, d in ((-.34, .220, .062), (-.24, .228, .066), (-.12, .214, .056), (0, .196, .026))], st, 20, 5, .009, ph, dip=.022, lid=.1)
            for s in (-1, 1):
                sw = .018 * s + .03 * math.sin(ph + s)
                g = garment(t, [(x + k * (s * (.110 + .010 * i) + sw * i * i / 9), b(-1.03 + .25 * i) + .012 * s * math.sin(ph) * (3 - i), z + k * (-1.03 + .25 * i), q * k, d * k) for i, (q, d) in enumerate(((.100, .044), (.103, .050), (.108, .055), (.108, .060)))][:3] + [(x + s * k * .112, b(-.30), z - .29 * k, .108 * k, .060 * k)], st, 12, 8, .009, ph + s, .014, lid=.05)
                if t.lod == 0:
                    sewn(t, g, 0 if s > 0 else .37, .16 if s > 0 else .53, .56, .84, st.dark(.86), .016)
                    sewn(t, g, -.01 if s > 0 else .36, .17 if s > 0 else .54, .79, .88, trim, .021, 2, 1)
                    sewn(t, g, 0, .9999, .015, .05, trim, .003, 10, 1)
                    sewn(t, f, *sorted((.75 + s * .085, .75 + s * .135)), .35, .80, trim, .004, 1, 2)
            if t.lod == 0:
                sewn(t, f, 0, .9999, .86, .995, trim, .004, 18, 1)
                sewn(t, f, .745, .785, .20, .87, trim, .006, 1, 3)
                button(t, f, .765, .93, STEEL, .010)
                for u in (.66, .84, .99, .51, .25):
                    sewn(t, f, u - .008, u + .008, .83, .998, st.dark(.55), .012, 1, 1)
        elif kind == "pants":
            F = [(sheet(-.27, .27, -.31, .31, z - .25 * k, z, 8, 3, hem=False), 8, 3)]
            for s in (-1, 1):
                F.append((sheet(*((-.31, -.012, -.34, -.05) if s < 0 else (.012, .31, .05, .34)), z - .46 * k, z - .22 * k, 4, 3), 4, 2))
            if dots and t.lod < 2:
                for f, n, m in F:
                    for i in range(n):
                        for j in range(m):
                            u, v = (i + (.3 if j % 2 else .72)) / n, (j + .5) / m
                            c = V(f(u, v))
                            du, dv = (V(f(u + .01, v)) - c).normalized(), (V(f(u, v + .01)) - c).normalized()
                            nn = du.cross(dv)
                            r = .023 * k
                            t.poly([V(f(u + .0, v)) + nn * .009 + (du * math.cos(a * .698) + dv * math.sin(a * .698)) * r for a in range(9)], dots)
        elif kind == "sock":                                             # flat and limp, pegged at the cuff
            line = curve([(*q, 0) for q in ((0, .012), (0, -.07), (.002, -.17), (.006, -.25), (.030, -.305), (.075, -.345), (.118, -.378), (.150, -.402), (.158, -.408))], 2)
            rad = (.051, .050, .050, .047, .045, .044, .043, .045, .050, .056, .053, .048, .045, .043, .038, .024, .004)
            line = [(q[0], q[1]) for q in line]

            def tube(u, v):
                i = round(v * 16)
                a, b, c = line[max(0, i - 1)], line[i], line[min(16, i + 1)]
                d = V((c[0] - a[0], c[1] - a[1], 0)).normalized()
                q = -6.2832 * u
                rib = .0016 * (-1) ** round(u * 14) * (i < 5)
                e = rad[i] * math.copysign(abs(math.cos(q)) ** .7, math.cos(q)) * (1.13 if 7 <= i <= 10 and math.cos(q) < 0 else 1)      # the heel stands out
                limp = .012 * math.sin(i * .55 + ph) + .006 * math.sin(e * 60 + ph + i * .4)
                return (x + (b[0] - d.y * e) * k, y + (.0075 + rib + .004 * (i < 3)) * math.sin(q) + limp + blow * b[1] * .9, z + (b[1] + d.x * e) * k)
            band = dots or trim

            def knit(u, v):
                i, back = int(v * 16), math.cos(6.2832 * u) < -.15
                return band if i >= 13 or 7 <= i <= 9 and back else band if i in (1, 3) else trim if i < 5 and round(u * 14 - .5) % 2 else st
            patch(t, tube, 14, 16, knit, 55, fine=True)
        elif kind == "towel":                                             # thrown over the line, the front longer
            def cloth(u, v):
                p = (2 * u - 1) * .27
                h = -.80 + .80 * v / .6 if v < .6 else -.52 * (v - .6) / .4
                s = -1 if v < .6 else 1
                d = min(1, abs(h) * 2.2)
                w = .018 * math.sin(p * 27 + ph) + .010 * math.sin(p * 51 + ph * 2 + h * 5)
                return (x + p * (1 - .05 * d) + .012 * math.sin(h * 7 + ph), y + s * .009 + w * d + s * .010 * d - blow * abs(h) ** 1.5 * (1 if s < 0 else .6), z + .008 + h - .010 * math.sin(p * 9 + ph) * d)
            patch(t, cloth, 14, 20, lambda u, v: trim if int(v * 20) in (1, 2, 4, 17, 18) else st, 65)
        if t.lod == 0 and kind in ("trousers", "pants", "towel"):
            for s in (-1, 1):
                peg(t, x + s * (.17 if kind == "trousers" else .21) * k, y, z)
        elif kind == "sock":
            peg(t, x, y, z)


CAMOC = S("canvas", OLIVE.col, 1, wear=0)
WHITEC = S("canvas", (.62, .61, .56), wear=0)
REDC = S("canvas", (.46, .035, .028), wear=0)


def garment(t, S_, st, n=18, nv=12, folds=.010, ph=0.0, crease=0.0, dip=0.0, lid=.05):
    """cloth tube through the sections (x, y, z, half width, half depth) from its open lower end up; returns its surface fn(u, v), the front (-y) is at u = .75"""
    m = len(S_) - 1

    def sec(v):
        i = min(m - 1, int(v * m))
        f = v * m - i
        a, b, c, d = S_[max(0, i - 1)], S_[i], S_[i + 1], S_[min(m, i + 2)]
        return [(q * 2 + (r - p) * f + (p * 2 - q * 5 + r * 4 - s) * f * f + (q * 3 - p - r * 3 + s) * f ** 3) / 2 for p, q, r, s in zip(a, b, c, d)]

    def fn(u, v):
        x, y, z, w, d = sec(v)
        q = 6.2832 * u
        c, s = math.cos(q), math.sin(q)
        k = folds * (math.sin(5 * q + ph + 5 * v) + .7 * math.sin(8 * q + 2 * ph - 9 * v) + .6 * math.sin(v * 21 + ph + 2 * c)) * (1.15 - v)
        dd = d + k + crease * math.exp(-((abs(s) - 1) / .05) ** 2)
        return (x + (w + k * .5) * c, y + math.copysign(abs(s) ** .8, s) * dd, z - dip * (1 - c * c) * v ** 6)
    patch(t, fn, n, nv, st, 70, lid)
    return fn


def sewn(t, f, u0, u1, v0, v1, st, lift=.007, nu=2, nv=2):
    """piece of cloth sewn on the surface f(u, v): pocket, flap, seam, waistband"""
    if t.lod:
        return
    U = [0, .07, *[.07 + .86 * i / nu for i in range(1, nu)], .93, 1]
    W = [0, .07, *[.07 + .86 * i / nv for i in range(1, nv)], .93, 1]

    def g(a, b):
        i, j = round(a * (nu + 2)), round(b * (nv + 2))
        u, v = u0 + (u1 - u0) * U[i], v0 + (v1 - v0) * W[j]
        p, e = V(f(u, v)), .004
        n = (V(f(u + e, v)) - V(f(u - e, v))).cross(V(f(u, v + e)) - V(f(u, v - e))).normalized()
        return p + n * (lift if 0 < i < nu + 2 and 0 < j < nv + 2 else -.002)
    t.grid(g, nu + 2, nv + 2, st, smooth=45)


def button(t, f, u, v, st, r=.009):
    p = V(f(u, v))
    if t.lod == 0:
        with t.at(p.x, p.y, p.z):
            t.turn([(0, -.010), (r, -.008), (r, .002)], st, 7, axis="y", caps=False)


def peg(t, x, y, z):
    """clothes peg, its two legs astride the line"""
    if t.lod == 0:
        for s in (-1, 1):
            t.panel((x - .007, y + s * .006, z - .045), (x + .007, y + s * .006, z - .045), (x + .007, y + s * .016, z + .035), (x - .007, y + s * .016, z + .035), .007, WOOD, e=0)


@prop(5.2)
def washing_line(t):
    """washing line of 4.8 m between two T-posts with two lines: uniforms, socks and one pair of spotted pants; basket below; front +X"""
    for s in (-1, 1):
        x = s * 2.35
        log(t, (x + s * .05, 0, -.1), (x - s * .02, 0, 2.28), .055, OLDWOOD, 12)
        beam(t, (x - s * .01, -.62, 2.18), (x - s * .01, .62, 2.18), .07, .08, OLDWOOD)
        for a in (-1, 1):
            beam(t, (x, 0, 1.82), (x, a * .42, 2.15), .04, .05, OLDWOOD)
        t.tube([(x + s * .03, 0, 2.1), (x + s * .55, 0, .0)], .008, ROPE, 4)
        log(t, (x + s * .60, 0, .12), (x + s * .52, 0, -.06), .022, OLDWOOD, 5)
    L = lambda x, sag=.13: 2.215 - sag * (1 - (x / 2.35) ** 2)              # noqa: E731
    for y in (-.52, .52):
        t.tube([(x, y, L(x)) for x in [-2.35 + 4.7 * i / 10 for i in range(11)]], .005, WHITE, 4)
    wool, moss = S("canvas", (.50, .44, .33), wear=0), S("canvas", (.13, .16, .07), wear=0)
    for i, (k, x, st, q, d) in enumerate((("jacket", -1.72, KHAKI, .95, None), ("trousers", -1.0, CAMOC, 1.0, None), ("pants", -.28, REDC, 1.05, WHITE.but(sl="canvas")), ("sock", .25, wool, 1.05, REDC), ("sock", .47, moss, 1.05, wool), ("sock", .70, wool, 1.05, moss),
                                          ("jacket", 1.33, CAMOC, .95, None), ("sock", 1.90, REDC, 1.05, wool), ("sock", 2.09, wool, 1.05, REDC))):
        wash(t, k, x, -.52, L(x), st, q, i * 1.3, .10, d)
    for i, (k, x, st, q) in enumerate((("towel", -1.5, WHITEC, 1), ("trousers", -.75, KHAKI, 1), ("towel", .9, S("canvas", (.07, .16, .25), wear=0), 1), ("trousers", 1.6, CAMOC, 1))):
        wash(t, k, x, .52, L(x), st, q, i * 1.9, .12)
    # wicker basket, prop pole
    with t.at(.55, -.95, 0, yaw=15):
        wick = S("burlap", (.40, .25, .10), scale=.25, wear=0)
        t.turn([(.215, .0), (.285, .265), (.27, .265), (.205, .02), (0, .02)], wick.dark(.5), 16, caps=False)
        for k in range(9 if t.lod == 0 else 0):                           # rows of willow
            q = .222 + .0078 * k
            t.tube([((q + .006 * (-1) ** (m + k)) * math.cos(m * .3307), (q + .006 * (-1) ** (m + k)) * math.sin(m * .3307), .015 + .030 * k) for m in range(19)], .015, wick.dark(.85 + .25 * (k % 2)), 4, closed=True)
        t.tube([(.29 * math.cos(m * .3307), .29 * math.sin(m * .3307), .275) for m in range(19)], .018, wick, 6, closed=True)
        for s in (-1, 1):
            t.tube([(s * .285, -.08, .27), (s * .315, -.05, .35), (s * .315, .05, .35), (s * .285, .08, .27)], .012, wick, 6, bend=.03)
        crumple(t, 0, 0, .19, .17, .09, WHITEC)
        crumple(t, .08, .04, .23, .13, .09, KHAKI)
        crumple(t, -.06, .07, .24, .12, .08, CAMOC)
        t.grid(lambda u, v: (-.05 + .09 * u, -.20 - .13 * v, .32 + .02 * math.sin(3.14 * v) - .20 * max(0, v - .45) ** 1.2), 2, 6, REDC, thick=.01, smooth=70)
    log(t, (.05, -.95, .0), (.05, -.54, 2.10), .018, WOOD, 6)
    t.solid([(x, y, z) for x in (-2.42, -2.3) for y in (-.06, .06) for z in (0, 2.2)])
    t.solid([(x, y, z) for x in (2.3, 2.42) for y in (-.06, .06) for z in (0, 2.2)])


def chair(t, x, y, yaw=0, st=KHAKI):
    """folding camp chair, its front towards -y; canvas that sags, hemmed and wrapped round the rails"""
    hem = st.dark(.62)
    with t.at(x, y, 0, yaw=yaw), whole(t):
        for s in (-1, 1):
            beam(t, (s * .24, -.24, .0), (s * .24, .22, .46), .025, .035, WOOD, up=(1, 0, 0), e=.004)
            beam(t, (s * .21, .24, .0), (s * .21, -.22, .46), .025, .035, WOOD, up=(1, 0, 0), e=.004)
            beam(t, (s * .24, .18, .42), (s * .24, .30, .90), .025, .035, WOOD, up=(1, 0, 0), e=.004)
            t.rod((s * .195, .0, .23), (s * .262, .0, .23), .010, STEEL, 7)                # pivot
        for y_, z in ((-.22, .45), (.22, .45), (.20, .06)):
            t.rod((-.24, y_, z), (.24, y_, z), .013, WOOD, 8)

        def seat(u, v):
            m = math.sin(math.pi * v)
            k = .205 - .022 * m                                         # the sides are drawn in where it sags
            p = 2 * u - 1
            return (k * p, -.235 + .47 * v, .468 - .085 * m ** .8 * (1 - .35 * abs(p) ** 2.5) + .005 * m * math.sin(p * 9 + v * 5) + .004 * math.sin(v * 21) * abs(p) ** 3)
        t.grid(seat, 8, 8, st, thick=.006, back=st.dark(.7), smooth=75)

        def back(u, v):
            p, m = 2 * u - 1, math.cos(math.pi * (u - .5))
            return (.252 * p, .238 + .075 * v + .060 * m ** .8 * (1 - .25 * abs(2 * v - 1)), .665 + .225 * v - .020 * m * (2 * v - 1) + .004 * math.sin(p * 11 + v * 6))
        t.grid(back, 8, 4, st, thick=.006, back=st.dark(.85), smooth=75)
        if t.lod < 2:
            for y_ in (-.22, .22):                                      # loops round the rails
                t.rod((-.198, y_, .451), (.198, y_, .451), .020, st, 10)
            for s in (-1, 1):
                t.tube([(s * .245, .222, .655), (s * .245, .322, .895)], .026, st, 10)
        for v0, v1 in ((.10, .125), (.875, .90)) if t.lod == 0 else ():     # seams
            t.grid(lambda u, v: V(seat(u, v0 + (v1 - v0) * v)) + V((0, 0, .0022)), 8, 1, hem, smooth=75)
        for v0, v1 in ((.10, .13), (.87, .90)) if t.lod == 0 else ():
            t.grid(lambda u, v: V(back(u, v0 + (v1 - v0) * v)) + V((0, -.0022, 0)), 8, 1, hem, smooth=75)
            t.grid(lambda u, v: V(back(1 - u, v0 + (v1 - v0) * v)) + V((0, .0085, 0)), 8, 1, hem, smooth=75)


def table(t, x, y, yaw=0, L=1.6, W=.72, H=.74, benches=False):
    """table of planks on crossed legs, long side along x"""
    R = t.rnd
    with t.at(x, y, 0, yaw=yaw):
        n = 5
        for i in range(n):
            t.box(-L / 2 + R.uniform(-.015, .015), L / 2 + R.uniform(-.015, .015), -W / 2 + i * W / n + .003, -W / 2 + (i + 1) * W / n - .003, H - .035, H, WOOD.dark(R.uniform(.8, 1.1)), e=.006, solid=False)
        for s in (-1, 1):
            for a in (-1, 1):
                beam(t, (s * L * .36 + a * .02, a * W * .46, 0), (s * L * .36 + a * .02, -a * W * .40, H - .035), .035, .07, OLDWOOD, up=(1, 0, 0))
        beam(t, (-L * .36, 0, H * .48), (L * .36, 0, H * .48), .035, .07, OLDWOOD)
        t.solid([(a, b, c) for a in (-L / 2, L / 2) for b in (-W / 2, W / 2) for c in (0, H)])
        if benches:
            for s in (-1, 1):
                t.box(-L / 2, L / 2, s * (W / 2 + .34) - .12, s * (W / 2 + .34) + .12, .42, .455, WOOD, e=.006, solid=False)
                for a in (-1, 1):
                    t.box(a * L * .36 - .025, a * L * .36 + .025, s * (W / 2 + .34) - .10, s * (W / 2 + .34) + .10, 0, .42, OLDWOOD, e=.005)
                t.solid([(a, s * (W / 2 + .34) + b, c) for a in (-L / 2, L / 2) for b in (-.12, .12) for c in (0, .45)])


SAUSAGE = S("plastic", (.34, .085, .025), wear=0)


def sausage(t, x, y, z, yaw=0, k=1.0):
    with t.at(x, y, z, yaw=yaw, scale=k):
        t.tube([(-.075, .012, 0), (-.06, .005, 0), (0, -.008, 0), (.06, .005, 0), (.075, .012, 0)], [.007, .015, .016, .015, .007], SAUSAGE.dark(t.rnd.uniform(.5, 1.1)), 6)


def plate_(t, x, y, z, food=0):
    """enamel plate with a blue rim, r = .125; food: 0 empty but used, 1 sausage with potato salad and mustard, 2 a bone"""
    rim, sauce = S("plastic", (.04, .07, .17), wear=0), S("plastic", (.30, .05, .015), wear=0)
    with t.at(x, y, z, yaw=t.rnd.uniform(-40, 40)):
        t.turn([(.085, 0), (.122, .010), (.125, .014), (.118, .0145), (.080, .005), (0, .005)], WHITE.but(sl="plastic", wear=0), 18, caps=False, sts=[WHITE.but(sl="plastic", wear=0), rim, rim] + [WHITE.but(sl="plastic", wear=0)] * 2)
        if t.lod == 2:
            return
        mound(t, .015, -.02, .006, .055, .036, .004, sauce, 4, 20, .5, .3, .001, 4)
        if food == 1:
            sausage(t, -.02, -.030, .022, 12, .9)
            mound(t, .025, .040, .004, .058, .040, .038, S("plastic", (.60, .48, .20), wear=0), 7, 30, .7, .55, 0, 2.5)
            for i in range(5 if t.lod == 0 else 0):
                t.ball((.02 + .022 * math.cos(i * 1.9), .04 + .016 * math.sin(i * 1.9), .036), .004, LEAF, 5)
            mound(t, -.065, .022, .005, .018, .014, .010, S("plastic", (.62, .36, .02), wear=0), 6, 0, .7)
        elif food == 2:
            t.rod((-.05, .0, .018), (.05, .012, .018), .007, S("plastic", (.62, .56, .44), wear=0), 7)
            for a, b in ((-.055, -.007), (-.053, .007), (.055, .004), (.052, .019)):
                t.ball((a, b, .019), .0105, S("plastic", (.62, .56, .44), wear=0), 8)
        if t.lod == 0:                                                   # knife and fork
            for s, l in ((-1, .0), (1, .0)):
                with t.at(s * .030 + .02, -.035, .027, yaw=90 + s * 9, pitch=-4):
                    t.box(-.135, -.035, -.007, .007, -.004, .004, LEATHER, e=0, skip="b")
                    if s > 0:
                        t.plate([(-.035, -.005), (.055, -.006), (.075, .004), (.06, .008), (-.035, .006)], .002, STEEL, e=0, z=-.001)
                    else:
                        t.box(-.035, .035, -.003, .003, -.0015, .0015, STEEL, e=0)
                        t.box(.033, .040, -.011, .011, -.0015, .0015, STEEL, e=0)
                        for q in (-.0095, -.0032, .0032, .0095):
                            t.box(.040, .072, q - .0013, q + .0013, -.0015, .0015, STEEL, e=0)


@prop(4.6)
def barbecue(t):
    """barbecue place, 4.2 x 2.6 m: grill made of half an oil drum with its lid open, a laid plank table with benches, camp chairs, and the sign of the grill master; front +X"""
    R = t.rnd
    coat = S("paint", (.30, .045, .025), wear=.9)
    soot, crust = S("cast", (.030, .027, .025), scale=.5, wear=0), S("rust", (.12, .10, .09), wear=0)
    with t.at(-1.15, .45, 0):                                            # grill
        for s in (-1, 1):
            for a in (-1, 1):
                t.rod((s * .36, a * .30, 0), (s * .36, -a * .10, .78), .018, DARK, 8)
            t.rod((s * .36, -.17, .28), (s * .36, .17, .28), .012, DARK, 8)
        t.rod((-.36, 0, .28), (.36, 0, .28), .012, DARK, 8)
        o = [(.30 * math.cos(math.radians(180 + 10 * i)), .30 * math.sin(math.radians(180 + 10 * i))) for i in range(19)]

        def shell():
            """half a drum, open to the top, its axis along x: painted outside, sooty inside, rusty at every edge"""
            for q, st in ((.291, soot), (.300, coat)):
                t.grid(lambda u, v: (.46 - .92 * v, q * math.cos(math.pi * (1 + (u if st is soot else 1 - u))), q * math.sin(math.pi * (1 + (u if st is soot else 1 - u)))), 18, 1, st, smooth=80)
            for s in (-1, 1):
                with t.on((s * .46, 0, 0), (0, s, 0), (0, 0, 1)):
                    t.plate(o, .008, coat, e=0, z=-.008)
                with t.on((s * .449, 0, 0), (0, -s, 0), (0, 0, 1)):
                    t.plate([(.97 * a, .97 * b) for a, b in o], .003, soot, e=0)
                t.tube([(s * .462, 1.012 * a, 1.012 * b) for a, b in o[::2]], .009, crust, 4)           # rim of the drum
                t.tube([(s * .16, 1.018 * a, 1.018 * b) for a, b in o[::2]], .009, coat, 4)             # pressed rings
                t.rod((-.46, s * .298, .002), (.46, s * .298, .002), .008, crust, 7)               # sawn edge
        with t.at(0, 0, .92):
            shell()
            mound(t, 0, 0, -.15, .44, .245, .09, S("cast", (.34, .32, .30), scale=.5, wear=0), 8, 0, .6, .5, 0, 4)      # ash
            fire, coal = S("plastic", (.85, .17, .015), 2, wear=0), S("cast", (.045, .042, .040), scale=.4, wear=0)
            for i in range(54 if t.lod == 0 else 16 if t.lod == 1 else 0):
                x, y = R.uniform(-.41, .41), R.uniform(-.21, .21)
                r = R.uniform(.016, .030)
                with t.at(x, y, -.064 - .5 * y * y + R.uniform(0, .022), yaw=R.uniform(0, 180), pitch=R.uniform(-40, 40), roll=R.uniform(-40, 40)):
                    t.box(-r * 1.4, r * 1.4, -r, r, -r * .8, r * .8, (fire, coal, coal.but(col=(.30, .28, .26)), fire.but(col=(.60, .06, .01)))[i % 4], e=0)
            for i in range(16 if t.lod == 0 else 0):
                x = -.43 + i * .0573
                t.rod((x, -.295, .006), (x, .295, .006), .0045, DARK if i % 3 else STEEL, 5, caps=False)
            for y in (-.28, 0, .28):
                t.rod((-.46, y, -.003), (.46, y, -.003), .006, DARK, 6, caps=False)
            for i in range(9):
                sausage(t, -.33 + (i % 3) * .2 + R.uniform(-.02, .02), -.18 + (i // 3) * .13, .026, 90 + R.uniform(-15, 15) if i % 4 else 30)
            with t.at(0, .305, .012, roll=-72), t.at(0, -.30, 0, roll=180):      # lid, folded back on its hinges
                shell()
                t.tube([(-.16, .22, -.215), (-.16, .27, -.265), (.16, .27, -.265), (.16, .22, -.215)], .009, DARK, 7, bend=.02)
                t.rod((-.11, .27, -.265), (.11, .27, -.265), .016, WOOD, 10)
            for s in (-1, 1):
                t.box(s * .30 - .03, s * .30 + .03, .300, .318, -.09, .0, DARK, e=.003)
                t.rod((s * .30 - .035, .314, .006), (s * .30 + .035, .314, .006), .011, STEEL, 8)
        for i in range(3):                                                # side shelf
            timber(t, .50, .88, -.24 + i * .16, -.083 + i * .16, .885, .91, WOOD.dark(R.uniform(.8, 1.05)), e=.005)
        for y in (-.17, .17):
            beam(t, (.47, y, .68), (.84, y, .872), .03, .03, DARK)
            beam(t, (.47, y, .872), (.86, y, .872), .03, .022, DARK)
        plate_(t, .68, .10, .91)
        for i in range(4):
            sausage(t, .66 + .02 * i, .07 + .025 * i, .938 + (.02 if i == 3 else 0), 20 + i * 8)
        squeeze(t, .57, -.15, .91, (.42, .025, .015))
        squeeze(t, .66, -.18, .91, (.66, .38, .02))
        for i, x in enumerate((-.3, -.18)):                               # fork and turner on hooks
            t.rod((x, -.325, .78), (x, -.33, .58), .007, STEEL, 6)
            t.rod((x, -.325, .79), (x, -.327, .68), .013, WOOD, 8)
            if i:
                t.box(x - .035, x + .035, -.333, -.329, .47, .58, STEEL, e=.001)
            else:
                t.tube([(x - .022, -.33, .46), (x - .022, -.33, .58), (x + .022, -.33, .58), (x + .022, -.33, .46)], .005, STEEL, 5)
            t.tube([(x, -.292, .80), (x, -.335, .80), (x, -.335, .775)], .005, STEEL, 5)
        t.rod((.10, -.298, .935), (.10, -.298, .945), .012, DARK, 7)
    table(t, .85, .05, -6, 1.75, .74, .75, True)
    with t.at(.85, .05, .75, yaw=-6):
        for x, y, f in ((-.55, -.2, 1), (-.05, -.22, 2), (.5, .18, 0), (.0, .2, 1)):
            plate_(t, x, y, 0, f)
        bottle(t, .25, -.05, 0)
        bottle(t, .33, .03, 0, S("plastic", (.16, .07, .02), wear=0))
        squeeze(t, .22, .10, 0, (.42, .025, .015))
        with t.at(-.3, .05, 0):
            lantern(t)
        loaf = S("cast", (.42, .22, .075), scale=.5, wear=0)
        with t.at(.62, -.15, 0, yaw=24):                                   # board with a cut loaf
            timber(t, -.18, .18, -.10, .10, 0, .018, WOOD, e=.005, rows=(3, 4))
            t.loft([[(x, w * math.cos(a), .020 + .052 * k + .052 * k * math.sin(a) * (1 if math.sin(a) > 0 else .9)) for a in [j * .5236 for j in range(12)]] for x, w, k in ((-.13, .02, .35), (-.12, .045, .75), (-.08, .060, 1), (-.02, .064, 1.06), (.05, .060, 1))], loaf, smooth=70, caps=(True, False))
            t.poly([(.0505, .059 * math.cos(a), .072 + .051 * math.sin(a)) for a in [j * .5236 for j in range(12)]], S("cast", (.66, .55, .36), scale=.4, wear=0))
            for i in range(3 if t.lod == 0 else 0):
                x = -.085 + i * .045
                t.tube([(x, -.040, .108), (x + .012, 0, .128), (x + .024, .040, .108)], .006, loaf.dark(1.5), 5)
            with t.at(.085, .01, .026, pitch=80):
                t.turn([(.050, 0), (.050, .010)], S("cast", (.66, .55, .36), scale=.4, wear=0), 14)
    chair(t, -1.80, -.80, 50)
    chair(t, -.62, -1.05, -32)
    board(t, "o_grill", 1.05, -1.15, 1.04, 1.84, 1.94)
    crate(t, -2.0, .40, 0, .46, .34, .34, yaw=90, mark="kartoffeln")
    helmet(t, 1.35, .72, .47, yaw=60)
    mound(t, -1.12, .40, 0, .34, .24, .035, S("cast", (.20, .19, .18), wear=0), 9, 0, 1.3, .3)      # ash under the grill
    for x, y in ((-1.72, 1.02), (2.0, .55)):
        tuft(t, x, y, 0, 8, .20, DRY)
        tuft(t, x + .08, y - .05, 0, 6, .14, LEAF)
    t.solid([(x, y, z) for x in (-1.65, -.30) for y in (.15, .8) for z in (0, 1.2)])


FLAM = S("plastic", (.74, .12, .17), wear=0)


def flamingo(t, x, y, z, yaw=0, k=1.0):
    """inflatable flamingo ring, 1.1 m long, its neck towards +x: welded seams, creases, valve, blown-up feathers"""
    R, seam = t.rnd, S("plastic", (.70, .105, .155), wear=0)
    with t.at(x, y, z, yaw=yaw, scale=k), whole(t):
        n = 34 if t.lod == 0 else 16
        fat = [.165 * (1 + .012 * math.sin(i * 2.5) + .010 * math.sin(i * 1.1 + 1)) for i in range(n + 1)]
        ring = lambda i, q=.36, h=.10: (q * 1.12 * math.cos(6.2832 * i / n), q * math.sin(6.2832 * i / n), h)      # noqa: E731
        t.tube([ring(i) for i in range(n)], fat, FLAM, 13, closed=True)
        if t.lod == 0:
            for a, b in ((.36 + .160, .36 + .180), (.36 - .160, .36 - .177)):                       # welded flange outside and inside, puckered
                for i in range(n):
                    w = [.006 * math.sin(j * 2.6) for j in (i, i + 1)]
                    p = [ring(i, a, .10), ring(i, b, .10 + w[0]), ring(i + 1, b, .10 + w[1]), ring(i + 1, a, .10)]
                    t.poly(p, seam, smooth=70)
                    t.poly(p[::-1], seam, smooth=70)
            for i in range(0, n, 2):                                     # creases that run from the seam
                u = .44 + .18 * R.random()
                c = [ring(i, .36 + (.165 + .0012) * math.cos(q), .10 + (.165 + .0012) * math.sin(q)) for q in (.12, .12 + u * .5, .12 + u)]
                t.tube(c, [.0032, .0024, .0005], FLAM.dark(.86), 4)
        neck = curve([(.38, 0, .16), (.50, 0, .36), (.44, 0, .62), (.36, 0, .84), (.42, 0, 1.02), (.56, 0, 1.03)], 4)
        m = len(neck) - 1
        rad = [(.125 - .060 * min(1, i / (m * .7))) * (1 + .030 * math.cos(i * 2.1)) for i in range(m + 1)]
        t.tube(neck, rad, FLAM, 14)
        for s in (-1, 1) if t.lod == 0 else ():                            # seam down the neck, back and front
            for i in range(m):
                q = []
                for j, e in ((i, 0), (i, 1), (i + 1, 1), (i + 1, 0)):
                    d = (V(neck[min(m, j + 1)]) - V(neck[max(0, j - 1)])).normalized()
                    o = V((d.z, 0, -d.x)) * s
                    q.append(V(neck[j]) + o * (rad[j] * .97 + .008 * e) + V((0, .004 * e * math.sin(j * 2.4), 0)))
                t.poly(q, seam, smooth=70)
                t.poly(q[::-1], seam, smooth=70)
        t.ball((.585, 0, 1.02), .092, FLAM, 20, squash=(1.2, .92, .95))
        t.tube([(.66, 0, 1.01), (.72, 0, 1.0), (.765, 0, .97), (.785, 0, .93)], [.056, .047, .039, .030], WHITE.but(sl="plastic", wear=0), 14)
        t.tube([(.78, 0, .945), (.795, 0, .90), (.775, 0, .865)], [.0325, .026, .008], BLACKP, 12)
        for s in t.sides():
            t.ball((.622, .074, 1.045), .026, WHITE.but(sl="plastic", wear=0), 14, squash=(1, .5, 1))
            t.ball((.627, .0845, 1.045), .014, BLACKP, 10, squash=(1, .45, 1))
            for i in range(3 if t.lod == 0 else 0):
                a = math.radians(55 + 32 * i)
                t.tube([(.622 + .024 * math.cos(a), .084, 1.045 + .024 * math.sin(a)), (.622 + .046 * math.cos(a), .088, 1.045 + .046 * math.sin(a))], .0035, BLACKP, 4)
            # wing: three blown-up feathers, the top one over the others
            for (x1, y1, z1, r1), g in (((-.40, .565, .235, .060), 1.0), ((-.485, .530, .335, .068), 1.10), ((-.500, .475, .445, .070), 1.22)):
                a, b = V((.235, .40, .185 + .05 * (z1 - .2))), V((x1, y1, z1))
                P = [a.lerp(b, q) + V((0, .050 * math.sin(math.pi * q), .020 * math.sin(math.pi * q) + .04 * q * q)) for q in [j / 10 for j in (0, 1, 2, 4, 6, 8, 9, 10)]]
                prof = [.030, .062, .082, .100, .096, .074, .052, .018]
                st = FLAM.but(col=tuple(min(.9, c * g + .02 * (g - 1)) for c in FLAM.col))
                rings = []
                for j, (p, w) in enumerate(zip(P, prof)):
                    w *= r1 / .075
                    rings.append([p + V((0, .050 * w / .1 * math.cos(q), w * math.sin(q))) for q in [-i * .6283 for i in range(10)]])
                t.loft(rings, st, smooth=80)
                if t.lod == 0:                                           # its welded edge
                    for e in (1, -1):
                        t.tube([p + V((0, 0, e * w * r1 / .075)) for p, w in zip(P, prof)], .0045, seam, 3)
                    for j in (3, 4, 5):                                   # printed barbs
                        p, w = P[j], prof[j] * r1 / .075
                        t.tube([p + V((.03, .050 * w / .1 * .80 + .002, .6 * w)), p + V((-.012, .050 * w / .1 + .0015, .0)), p + V((.03, .050 * w / .1 * .80 + .002, -.6 * w))], .0035, seam.dark(.7), 3)
        for d, g in ((-.07, 1.0), (.07, 1.0), (0, 1.15)):                    # tail
            a, b = V((-.42, d * .6, .17)), V((-.62 - .05 * (d == 0), d * 1.7, .40 + .10 * (d == 0)))
            t.loft([[a.lerp(b, q) + V((w * .55 * math.sin(o), w * math.cos(o), w * .35 * math.sin(o))) for o in [i * .7854 for i in range(8)]] for q, w in ((0, .05), (.2, .075), (.45, .088), (.7, .078), (.9, .050), (1, .016))], FLAM.but(col=tuple(c * g for c in FLAM.col)), smooth=80)
        with t.at(-.20, -.385, .262, roll=24):                            # valve with its plug on a strap
            t.turn([(.030, -.004), (.029, .003), (.014, .005), (.012, .022), (.008, .024), (.008, .010), (0, .010)], WHITE.but(sl="plastic", wear=0), 14, caps=False)
            t.tube([(.014, 0, .008), (.030, .01, .016), (.045, .012, .008)], .003, WHITE, 4)
            t.ball((.050, .013, .008), .010, WHITE.but(sl="plastic", wear=0), 8)


def deckchair(t, x, y, yaw, a, b):
    """deckchair with striped canvas, facing local -y"""
    with t.at(x, y, 0, yaw=yaw), whole(t):
        for s in (-1, 1):
            beam(t, (s * .30, -.52, .02), (s * .30, .52, .92), .03, .045, WOOD, up=(1, 0, 0), e=.005)
            beam(t, (s * .265, .50, .02), (s * .265, -.50, .42), .03, .045, WOOD, up=(1, 0, 0), e=.005)
            beam(t, (s * .30, .30, .74), (s * .29, .47, .08), .018, .03, WOOD, up=(1, 0, 0), e=0)
        for p in ((-.50, .42), (.52, .92), (-.52, .03), (.50, .03)):
            t.rod((-.31, p[0], p[1]), (.31, p[0], p[1]), .016, WOOD, 6)
        for i in range(5):
            st = (a if i % 2 == 0 else b)
            t.grid(lambda u, v: (-.245 + .098 * (i + u), -.50 + 1.02 * v, .435 + .50 * v - .30 * math.sin(math.pi * v ** .8) + .010 * math.sin(math.pi * (i + u) / 5)), 1, 7, st, thick=.007, back=st.dark(.8), smooth=70)


@prop(4.6)
def flamingo_pool(t):
    """paddling pool of three inflated rings with a flamingo in it, two deckchairs, parasol and ducks in formation; 4.4 x 3 m, front +X"""
    R0, R = 1.12, t.rnd
    with t.at(-.45, -.15, 0):
        for i, c in enumerate((S("plastic", (.05, .22, .42), wear=0), S("plastic", (.72, .70, .62), wear=0), S("plastic", (.70, .33, .02), wear=0))):
            n = 32 if t.lod == 0 else 16
            t.tube([((R0 + .012 * (i == 1)) * math.cos(6.2832 * k / n), (R0 + .012 * (i == 1)) * math.sin(6.2832 * k / n), .10 + .175 * i) for k in range(n)], [.105 * (1 + .010 * math.sin(k * 2.7 + i)) for k in range(n + 1)], c, 10, closed=True)
            if t.lod == 0 and i < 2:                                     # weld between the rings
                t.turn([(R0 + .030, .183 + .175 * i), (R0 + .062, .1875 + .175 * i), (R0 + .030, .192 + .175 * i)], c.dark(.6), 32, caps=False)
        with t.at(R0 * .80, -R0 * .70, .28, yaw=-41):                       # valve
            t.turn([(.0, .118), (.026, .116), (.030, .100)][::-1], WHITE, 12, axis="x", caps=False)
        floor = S("plastic", (.07, .58, .80), wear=0)
        t.grid(lambda u, v: disc(u, v, R0 - .04, lambda p, q: .035 + .010 * math.sin(p * 7 + 1) * math.sin(q * 6)), 12, 12, floor, smooth=70)
        t.turn([(R0 - .125, .03), (R0 - .125, .392), (R0 - .070, .397)][::-1], floor, 48 if t.lod == 0 else 24, caps=False)       # liner up to the water line
        light = S("plastic", (.55, .92, .95), wear=0)
        for i in range(30 if t.lod == 0 else 0):                            # net of light on the floor: wobbly rings that touch
            a, q = i * 2.39996, .97 * ((i + .5) / 30) ** .5
            cx, cy, h0, h1 = q * math.cos(a), q * math.sin(a), R.uniform(0, 6), R.uniform(0, 6)
            e = [(.155 * (1 + .18 * math.sin(3 * b + h0) + .12 * math.sin(4 * b + h1)), .008 + .006 * math.sin(2 * b + h1)) for b in [j * .6283 for j in range(10)]]
            P = [[(cx + (r - w * d) * math.cos(j * .6283), cy + (r - w * d) * math.sin(j * .6283)) for j, (r, w) in enumerate(e)] for d in (-1, 1)]
            if max(math.hypot(*p) for p in P[0]) > 1.05:
                continue
            for j in range(10):
                k = (j + 1) % 10
                t.poly([(x, y, .050) for x, y in (P[1][j], P[0][j], P[0][k], P[1][k])], light)

        def water(p, q):
            m = math.hypot(p, q)
            return .395 + .006 * math.sin(p * 11 + q * 5) * math.cos(q * 12 - p * 4) + .006 * math.sin(m * 24) * max(0, 1 - m) + .004 * math.sin(p * 23 - q * 17)
        t.grid(lambda u, v: disc(u, v, R0 - .120, water), 18, 18, GLASS, smooth=80)
        foam = S("plastic", (.62, .78, .78), wear=0)
        t.turn([(R0 - .078, .397), (R0 - .052, .402)][::-1], foam, 48, caps=False)        # bright line where the water meets the ring
        flamingo(t, .12, .12, .33, -62, .95)
        for x, y, k, a in ((-.62, -.50, 1.3, 210), (-.42, -.68, .9, 225), (-.25, -.80, .9, 235)):
            duck(t, x, y, .375, k, a)
            if t.lod == 0:
                with t.at(x, y, .397):
                    t.turn([(.135 * k, .0), (.125 * k, .006), (.115 * k, .0)], foam.dark(.9), 22, caps=False)
        t.solid([((R0 + .1) * math.cos(a * .7854), (R0 + .1) * math.sin(a * .7854), z) for a in range(8) for z in (0, .55)])
    deckchair(t, 1.55, .55, -38, REDC, WHITEC)
    deckchair(t, 1.35, -.75, -72, S("canvas", (.05, .17, .30), wear=0), WHITEC)
    with t.at(1.95, -.05, 0, pitch=-6):
        parasol(t, 2.35, 1.15, (S("canvas", (.60, .30, .03), wear=0), WHITEC))
    mound(t, 1.95, -.05, 0, .26, .24, .10, DRIFT, 10, 0, 1.3, .2)
    board(t, "o_schwimm", 1.05, -1.02, 1.18, 1.05, 1.15, yaw=8)
    crate(t, 1.72, -1.15, 0, .46, .36, .34, yaw=10)
    with t.at(1.70, -1.15, .34):
        t.turn([(.032, 0), (.042, .12), (.038, .12), (.03, .01), (0, .01)], S("plastic", (.60, .28, .03), wear=0), 16, caps=False)
        t.rod((.0, .01, .02), (.03, .02, .19), .004, REDC, 6)
        duck(t, .14, .03, .0, .6, 120)


def bat(t, x, y, z, yaw, st):
    with t.at(x, y, z, yaw=yaw):
        t.plate([(.085 * math.cos(a * .5236), .078 * math.sin(a * .5236)) for a in range(12)], .012, st, e=.003)
        t.box(-.19, -.075, -.014, .014, -.004, .018, WOOD, e=.004)


@prop(3.8)
def table_tennis(t):
    """table tennis on two doors and ammunition boxes, 2.7 x 1.5 m, net of barrier mesh, score board, a ball; 3.6 x 2.4 m, front +X"""
    R = t.rnd
    for s in (-1, 1):
        for i, (a, mk) in enumerate(((-.42, "munition"), (.42, "enten"))):
            with t.at(s * .86, a, 0, yaw=(0 if a < 0 else 180)):
                crate(t, 0, 0, 0, .80, .40, .36, yaw=R.uniform(-4, 4), mark=mk)
                crate(t, R.uniform(-.03, .03), 0, .36, .80, .36, .34, yaw=R.uniform(-5, 5), mark=("socken", "kokos")[i])
    # two doors side by side, hinges, handles and letter box still on them
    for s in (-1, 1):
        d = S("painted_wood", (.075, .15, .11) if s < 0 else (.07, .14, .20), wear=0)
        with t.at(s * .692, 0, .70):
            t.box(-.683, .683, -.76, .76, .0, .035, d, e=.008, solid=False)
            for y0, y1 in ((-.70, -.08), (.08, .70)):
                t.box(-.60, .60, y0, y1, -.012, .0, d.dark(.8), e=.004, solid=False)
            for a, b, c, e_ in ((-.683, .683, -.76, -.735), (-.683, .683, .735, .76), (-.012, .012, -.735, .735), ((.66 if s > 0 else -.683), (.683 if s > 0 else -.66), -.735, .735)):
                t.box(a, b, c, e_, .035, .0365, WHITE, e=0, skip="b", solid=False)
            if s > 0:                                                    # handle
                t.rod((.55, .66, .035), (.55, .66, .075), .012, STEEL, 7)
                t.rod((.55, .66, .075), (.44, .66, .078), .011, STEEL, 7)
                t.ball((.44, .66, .078), .013, STEEL, 6)
            t.decal(*(("b_dusche", (-.34, .42, .0355)) if s < 0 else ("b_ruhe", (.30, -.45, .0355))), (1, 0, 0), (0, 1, 0), .42)
            for y in (-.55, .55):
                t.rod((s * .69, y - .05, .02), (s * .69, y + .05, .02), .012, STEEL, 7)
    for y in (-.84, .84):                                                # net
        t.rod((0, y, .66), (0, y, .90), .012, DARK, 6)
        t.box(-.03, .03, min(y, y * .93), max(y, y * .93), .66, .76, DARK, e=.004)
    t.box(-.004, .004, -.84, .84, .875, .892, WHITE, e=0, solid=False)
    if t.lod == 0:
        for i in range(29):
            t.rod((0, -.81 + i * .058, .742), (0, -.81 + i * .058, .88), .0028, OLIVE, 3, caps=False)
        for z in (.775, .81, .845):
            t.rod((0, -.84, z), (0, .84, z), .0028, OLIVE, 3, caps=False)
    bat(t, -1.05, -.35, .737, 200, RED)
    bat(t, .90, .25, .737, 20, BLACKP)
    t.ball((.35, -.30, .757), .02, WHITE.but(sl="plastic", wear=0), 9)
    # score: 41 to 3 for the others
    with t.at(-.2, 1.25, 0, yaw=-4):
        for s in (-1, 1):
            beam(t, (s * .34, -.03, 0), (s * .24, .04, 1.40), .035, .04, WOOD, up=(1, 0, 0))
        beam(t, (0, .42, 0), (0, .07, 1.30), .035, .04, WOOD, up=(1, 0, 0))
        with t.at(0, -.01, .98, roll=-3):
            t.box(-.46, .46, -.02, .0, -.30, .30, WOOD, e=.005, solid=False)
            t.decal("o_punkte", (0, -.02, 0), (1, 0, 0), (0, 0, 1), .86)
    crate(t, 1.55, 1.05, 0, .62, .36, .40, yaw=-20, mark="zerbrechlich")
    bottle(t, 1.45, 1.05, .40)
    with t.at(1.70, 1.08, .40):
        rock(t, 0, 0, .03, .13, WHITEC, .35, 7)
    t.solid([(x, y, z) for x in (-1.38, 1.38) for y in (-.76, .76) for z in (0, .74)])


def hammock(t, a, b, st, sag=.55, w=.5, col2=None):
    """hammock between two points: striped cloth, gathered to a bunch at both ends, deepest where somebody has been lying"""
    a, b = V(a), V(b)
    d = (b - a).normalized()
    n = d.cross(V((0, 0, 1))).normalized()                                # to the right of the way from a to b
    col2 = col2 or WHITEC

    def mid(q):
        return a.lerp(b, q) - V((0, 0, sag * 4 * q * (1 - q)))

    def fn(u, v):
        q = .13 + .74 * u
        k = max(0, math.sin(math.pi * u))
        s = 1 - 2 * v
        ww = w * (.11 + .89 * k ** .62)
        drop = .24 * (1 - s * s) * k ** .8 + .05 * math.exp(-((u - .42) / .13) ** 2 - (s / .5) ** 2)
        pleat = .034 * (1 - k) ** 1.3 * math.sin(s * 19) + .016 * (1 - k * .5) * math.asin(math.sin(s * 9 + u * 8)) * .64
        return mid(q) + n * (s * ww) + V((0, 0, .10 * k - drop + pleat + .010 * k * math.sin(u * 23 + s * 3)))
    m = 18
    patch(t, fn, 18, m, lambda u, v: col2 if int(v * m) in (2, 5, 6, 11, 12, 15) else st.dark(.6) if int(v * m) in (0, m - 1) else st, 60)
    for u, e in ((0, a), (1, b)):
        ring = e.lerp(mid(.13 if u == 0 else .87), .28)
        if t.lod < 2:
            for v in (0, .2, .4, .6, .8, 1) if t.lod == 0 else (0, 1):
                t.tube([fn(.03 if u == 0 else .97, v), fn(u, v), ring], .0055, ROPE, 4)
            c = fn(u, .5)
            with t.on(c, d, n):                                             # bound where the cords begin
                t.turn([(.050, -.03), (.060, -.015), (.060, .015), (.050, .03)], ROPE, 10, axis="x", caps=False)
        t.tube([ring, e], .010, ROPE, 6)
        if t.lod == 0:
            t.ball(tuple(ring), .022, ROPE, 8)
    return fn


def blanket(t, f, u0, u1, s0, hang_, st, stripe, bump=None):
    """woollen blanket in the hammock f(u, v) from s0 (-1 far rim .. 1 near rim) over the near rim and hang_ metres down; bump(u, s): height of who lies below"""
    fold, low = folds(t.rnd, 22, .026), folds(t.rnd, 22, .016)
    bump = bump or (lambda u, s: 0)

    def fn(a, b):
        u, c = u0 + (u1 - u0) * a, b / .62
        if c <= 1:
            s = s0 + (1 - s0) * c
            return V(f(u, (1 - s) / 2)) + V((0, 0, .014 + bump(u, s) + fold(a) * .5 * math.sin(math.pi * min(1, c * .9 + .1))))
        d = (b - .62) / .38
        p = V(f(u, 0))
        n = V(f(u, 0)) - V(f(u, .25))
        n = V((n.x, n.y, 0)).normalized()
        return p + n * (.022 + .02 * math.sin(min(1, d * 6) * 1.57) + fold(a) * min(1, d * 2.5) * 1.3) + V((0, 0, .014 + bump(u, 1) * (1 - d) ** 3 + fold(a) * .5 * math.sin(math.pi) - d * (hang_ + low(a))))
    patch(t, fn, 22, 16, lambda a, b: stripe if int(a * 22) in (2, 3, 18, 19) else st, 48, fine=True)
    for j in range(23 if t.lod == 0 else 0):                                # fringe
        p = fn(min(1, j / 22 + .001), 1)
        t.tube([p + V((0, 0, .006)), p + V((t.rnd.uniform(-.012, .012), 0, -.045))], .0045, stripe, 3)


def sleeper(t, f):
    """somebody asleep in the hammock f: helmet over the face, a belly under the blanket, two feet and an arm that hangs over the rim"""
    sock, sleeve = S("canvas", (.50, .44, .33), wear=0), KHAKI.dark(.8)
    up = lambda u, s=0.0: V(f(u, (1 - s) / 2))      # noqa: E731
    sack(t, *(up(.17) + V((0, 0, .0))), -10, .36, .30, .14, WHITEC, 0)
    h = up(.20) + V((0, 0, .215))
    t.ball(h, .098, SKIN, 16, squash=(1.15, .95, 1))
    helmet(t, h.x - .01, h.y, h.z + .015, OLIVE, 1.0, yaw=6, pitch=-7, roll=7, n=22)
    t.ball(up(.30) + V((0, 0, .13)), .17, sleeve, 14, squash=(1, 1.25, .8))                   # shoulders
    blanket(t, f, .33, .84, -.80, .30, S("canvas", (.24, .25, .235), wear=0), S("canvas", (.52, .10, .06), wear=0),
            lambda u, s: (.19 + .17 * math.exp(-((u - .45) / .085) ** 2) + .05 * math.exp(-((u - .68) / .05) ** 2)) * max(0, 1 - (s / .86) ** 2) ** .55)
    for i, s in enumerate((-.26, .22)):                                       # feet, one toe looks out
        p = up(.865, s) + V((0, 0, .03))
        lean = (-.05, .07)[i]
        t.tube(curve([p + V((-.10, 0, .05)), p + V((-.02, 0, .045)), p + V((.02, lean * .3, .09)), p + V((.030, lean * .7, .17)), p + V((.035, lean, .245)), p + V((.030, lean, .272))], 2), [.050, .050, .051, .051, .050, .048, .046, .047, .046, .036, .012], sock if i else REDC, 12)
        if i:
            t.ball(p + V((.03, lean - .012, .272)), .021, SKIN, 10, squash=(1, 1, 1.3))
    p = V(f(.315, 0))
    A = curve([p + V((0, .13, .07)), p + V((.005, .03, .065)), p + V((.01, -.045, .0)), p + V((.02, -.06, -.16)), p + V((.045, -.055, -.27)), p + V((.055, -.075, -.44))], 3)
    t.tube(A[:12], [.055, .056, .058, .058, .058, .057, .056, .055, .053, .051, .050, .052], sleeve, 12)
    t.tube(A[11:], [.040, .038, .034, .028, .026], SKIN, 10)
    w = A[-1]
    t.ball(w + V((.004, -.004, -.045)), .042, SKIN, 12, squash=(.95, .5, 1.25))
    for i in range(4 if t.lod == 0 else 0):
        q = w + V((-.026 + .020 * i, -.006, -.080))
        t.tube([q, q + V((-.002, -.010, -.045)), q + V((0, -.002 + .008, -.078 + .010 * abs(i - 1.5)))], [.0115, .0105, .008], SKIN, 6)
    if t.lod == 0:
        t.tube([w + V((-.030, -.004, -.02)), w + V((-.052, -.014, -.055)), w + V((-.050, -.020, -.085))], [.013, .012, .009], SKIN, 6)


@prop(5.2)
def hammocks(t):
    """two hammocks between three posts under an awning of buttoned shelter halves, 5 x 2.2 m, 2.6 m high; one is taken: the sleeper's arm hangs
    down to the bottle; boots, lantern, blanket and a book; front +X"""
    R = t.rnd
    P = ((-2.3, .15), (.05, -.25), (2.3, .20))
    for x, y in P:
        log(t, (x, y, -.1), (x + R.uniform(-.04, .04), y, 2.45), .075, OLDWOOD, 14, .06)
        for z in (1.50, 2.36):
            lash(t, x, y, z, .068 if z < 2 else .060, 3)
    f = hammock(t, (-2.22, .14, 1.52), (-.03, -.23, 1.52), S("canvas", (.44, .10, .035), wear=0), .52, .46, S("canvas", (.62, .47, .22), wear=0))
    sleeper(t, f)
    bottle(t, -1.53, -.36, 0)
    f = hammock(t, (.13, -.24, 1.52), (2.22, .19, 1.52), S("canvas", (.06, .16, .17), wear=0), .50, .46)
    p = f(.20, .5)                                                         # somebody's cushion and book
    sack(t, p.x, p.y, p.z + .01, 10, .40, .26, .13, WHITEC, 0)
    blanket(t, f, .50, .86, -.35, .36, S("canvas", (.34, .24, .10), wear=0), S("canvas", (.50, .07, .04), wear=0))
    p = f(.38, .42)
    with t.at(p.x, p.y, p.z + .03, yaw=30):
        for s in t.sides():
            t.grid(lambda u, v: (-.09 + .18 * v, .125 * u, .012 + .022 * math.sin(math.pi * u ** .6)), 4, 1, WHITEC, thick=.014, back=RED)

    # awning: every row of its net runs from the ridge to an edge, so the lines from the posts to the guy ropes are sharp; slack between them
    K = 15
    bay = [.5 - .5 * math.cos(math.pi * i / K) * (1 - .35 * math.sin(math.pi * i / K) ** 2) for i in range(K + 1)]
    ridge = [-2.42, *[-2.3 + 2.35 * q for q in bay], *[.05 + 2.25 * q for q in bay[1:]], 2.42]
    edge = [-2.62, *[-2.5 + 2.5 * q for q in bay], *[2.5 * q for q in bay[1:]], 2.62]
    slack = [0, *[4 * q * (1 - q) for q in bay], *[4 * q * (1 - q) for q in bay[1:]], 0]
    N, M = len(ridge) - 1, 16
    X0, X1, Y0, SL = graph(ridge), graph(edge), graph([.15, *[.15 - .40 * q for q in bay], *[-.25 + .45 * q for q in bay[1:]], .20]), graph(slack)
    post = (1, K + 1, N - 1)
    F = [folds(R, N, .085, post, (1, 2, 2)) for _ in range(2)]

    def sail(u, v):
        s, w = (1 if v > .5 else -1), SL(u)
        r = abs(2 * v - 1)
        x, y = X0(u) + (X1(u) - X0(u)) * r, Y0(u) + (s * (1.18 - .25 * w * (1 if s < 0 else .8)) - Y0(u)) * r
        near = math.exp(-w * 2.2)                                          # folds fan out from the ropes and from the tops of the posts
        fold_ = F[s > 0](u) * (r ** .8 * (.35 + .9 * near)) * (1 - .35 * r)
        z = 2.475 - .15 * w - (.54 + .05 * w) * r - .13 * w * math.sin(math.pi * r) + fold_ + .012 * math.sin(r * 9 + u * 40) * w * r
        return V((x, y, z))
    wash_ = [CAMOC, S("canvas", (.21, .185, .100), wear=0), CAMOC.but(col=(.16, .165, .085)), S("canvas", (.095, .105, .050), wear=0), CAMOC.but(col=(.13, .125, .05))]
    cuts = [0, 7, 13, 19, 25, N]

    def cloth(u, v):                                                       # ten pieces, bleached along the ridge, water marks below
        k = next(i for i in range(5) if u * N < cuts[i + 1])
        st, r = wash_[(k * 2 + (3 if v > .5 else 0)) % 5], abs(2 * v - 1)
        return st.dark((1.22, 1.16, 1.08, 1.0, .97, .93, .86, .74)[min(7, int(r * 8))])
    patch(t, sail, N, M, cloth, 10, fine=True)
    for k in cuts[1:-1] if t.lod == 0 else ():                                # flap of each seam with its buttons
        patch(t, lambda w, v: sail((k - .13 + .26 * w) / N, v) + V((0, 0, .007)), 1, M, CAMOC.dark(.55).but(look=0), 24)
        for i in range(1, M, 2):
            p = sail(k / N, (i + .5) / M)
            t.ball(p + V((0, 0, .009)), .014, WHITEC.dark(.6), 7, squash=(1, 1, .5), lo=0)
    for v0, v1 in ((.002, .022), (.978, .998)) if t.lod == 0 else ():
        patch(t, lambda u, w: sail(u, v0 + (v1 - v0) * w) + V((0, 0, .006)), N, 1, CAMOC.dark(.6).but(look=0), 24)
    for k in post:
        for s, v in ((-1, .018), (1, .982)):
            e = sail(k / N, v)
            g = V((e.x * 1.10, s * 1.95, .0))
            t.tube([e + V((0, -s * .03, .016)), e + V((0, s * .05, -.01)), g + V((0, 0, .10))], .0085, ROPE, 6)
            t.ball(e + V((0, s * .05, -.008)), .020, ROPE, 8)
            d = e.lerp(g, .30)                                            # wooden tensioner
            t.box(d.x - .016, d.x + .016, d.y - .012, d.y + .012, d.z - .05, d.z + .05, WOOD, e=.004)
            log(t, g + V((0, s * .03, .16)), g - V((0, s * .02, .08)), .024, OLDWOOD, 9)
    for k in range(0, N + 1, 2) if t.lod == 0 else ():
        for v in (.030, .970):
            e = sail(k / N, v)
            with t.at(e.x, e.y, e.z + .008, roll=-26 if v > .5 else 26):
                t.turn([(.013, .006), (.027, .005), (.029, 0)], YELLOW.but(sl="steel"), 8, caps=False)
    with t.at(.05, -.34, 1.02):
        t.tube([(0, .06, .42), (0, -.05, .42), (0, -.05, .33)], .008, DARK, 4)
        with t.at(0, -.05, .0):
            lantern(t)
    crate(t, -.25, .55, 0, .70, .36, .34, yaw=12, mark="feldpost")
    bottle(t, -.35, .52, .34)
    for x, y, a in ((-1.45, -.72, 200), (-1.28, -.75, 212), (1.35, -.55, 190)):
        with t.at(x, y, 0, yaw=a):
            boot(t)
    with t.at(1.62, -.62, .046, yaw=40, roll=90):
        boot(t)
    helmet(t, 2.3, .20, 2.47, pitch=-8)
    for x, y in P:
        t.solid([(x + a, y + b, z) for a in (-.08, .08) for b in (-.08, .08) for z in (0, 2.4)])


def gnome(t, x, y, z, yaw=0, k=1.0, coat=(.08, .11, .05), arm="side", beard=.60, belly=1.0, kind=0, cap=False, sarge=False):
    """glazed garden gnome, .62 m high, with a steel helmet (cap: its own red cap), facing -y; arm: side, salute, rifle (a broom), rod (fishing);
    kind of beard: 0 long and pointed, 1 round, 2 forked"""
    st, skin = S("plastic", coat, wear=0), SKIN
    wh, brass = S("plastic", (beard, beard * .96, beard * .86), wear=0), YELLOW.but(sl="steel")
    with t.at(x, y, z, yaw=yaw, scale=k), whole(t):
        if t.lod == 2:
            t.turn([(.10, 0), (.135, .20), (.07, .42)], st, 14, caps=False)
            t.turn([(.10, .40), (.13, .47), (0, .63)], RED if cap else OLIVE, 14, caps=False)
            t.poly([(-.08, -.115, .40), (0, -.155, .20), (.08, -.115, .40)], wh)
            return
        ph = t.rnd.uniform(0, 6)
        for s in (-1, 1):                                               # boots, trousers
            t.ball((s * .056, -.034, .036), .055, BLACKP.but(sl="plastic"), 9, squash=(.85, 1.35, .68))
            t.box(s * .056 - .045, s * .056 + .045, -.104, .032, 0, .014, LEATHER, e=0, skip="b")
            t.rod((s * .055, .0, .05), (s * .050, .0, .16), .050, KHAKI, 10, r2=.058, caps=False)
        prof = ((.06, .122), (.132, .108), (.146, .135), (.142, .175), (.126, .208), (.126, .245), (.139, .275), (.134, .318), (.108, .355), (.062, .385))

        def rad(h):
            for (r0, h0), (r1, h1) in zip(prof[1:-1], prof[2:]):
                if h <= h1:
                    return (r0 + (r1 - r0) * max(0, (h - h0) / (h1 - h0))) * (1 + (belly - 1) * math.exp(-((h - .24) / .10) ** 2))
            return .06

        def coat_(u, v):                                                  # drawn in by the belt: creases above it, pleats below
            r, h = prof[round(v * 9)]
            q = 6.2832 * u
            r = r if h < .125 and r < .1 else rad(h) + .0045 * math.sin(9 * q + ph) * (h < .17) + .004 * math.sin(11 * q + ph) * (.24 < h < .29) + .003 * math.sin(4 * q + h * 60)
            return (r * math.cos(q), r * math.sin(q), h)
        patch(t, coat_, 18, 9, st, 60, fine=True)
        r = rad(.226) + .004
        t.turn([(r, .204), (r + .008, .208), (r + .008, .244), (r, .248)], LEATHER, 16, caps=False, smooth=40)
        for a, b, c, d in ((-.026, .026, .200, .208), (-.026, .026, .244, .252), (-.026, -.018, .208, .244), (.018, .026, .208, .244)):
            t.box(a, b, -r - .016, -r - .004, c, d, brass, e=0)
        t.turn([(.066, .372), (.084, .392), (.088, .402), (.074, .404)], st.dark(.7), 14, caps=False, smooth=40)          # collar
        if t.lod == 0:
            for h in (.150, .180) + ((.275, .300, .325) if sarge else ()):       # buttons
                for a in (-.030, .030) if sarge else (0,):
                    t.ball((a, -rad(h) - .004, h), .0085, brass, 5, squash=(1, .6, 1))
            for s in (-1, 1):
                with t.at(yaw=s * 52):
                    if sarge:
                        t.box(-.030, .030, -rad(.155) - .012, -rad(.155) + .01, .135, .185, st.dark(.8), e=.005)
                        t.box(-.034, .034, -rad(.18) - .018, -rad(.18) + .01, .172, .192, st.dark(.6), e=.005)
                    else:
                        t.box(-.030, .030, -rad(.226) - .034, -rad(.226), .190, .245, LEATHER.dark(.8), e=.006, skip="y+")
                        t.box(-.032, .032, -rad(.226) - .038, -rad(.226), .228, .252, LEATHER, e=0)
        if sarge:                                                         # braces, back seam, slit of the coat; the ladle of the man who also cooks
            for s in (-1, 1):
                P = []
                for a, h in ((-38, .385), (10, .375), (50, .345), (72, .30), (80, .235)):
                    w = math.radians(90 + s * (90 - a) * (1 if a < 50 else .8))
                    P.append((w, h))
                t.tube([V(((rad(p.y) + .003) * math.cos(p.x), (rad(p.y) + .003) * math.sin(p.x), p.y)) for p in curve([(*p, 0) for p in P], 2)], .011, LEATHER, 5)
                t.ball((s * .034, rad(.180) + .002, .180), .010, brass, 7, squash=(1, .6, 1))
            t.panel((.006, rad(.19) + .009, .112), (-.006, rad(.19) + .009, .112), (-.006, rad(.19) + .006, .20), (.006, rad(.19) + .006, .20), .02, st.dark(.3), e=0)
            t.rod((.060, rad(.226) + .012, .170), (.088, rad(.30) + .016, .400), .006, GALV, 6)
            with t.at(.054, rad(.2) + .022, .150, roll=75):
                t.turn([(0, -.020), (.022, -.014), (.032, .004), (.028, .004), (.018, -.008), (0, -.012)], GALV, 12, caps=False)
        # head
        t.ball((0, -.005, .452), .083, skin, 12, squash=(1, .96, 1.08))
        t.ball((0, -.106, .442), .030, S("plastic", (.62, .20, .12), wear=0), 10, squash=(.95, 1.05, .92))
        for s in (-1, 1):
            t.ball((s * .047, -.066, .434), .025, S("plastic", (.60, .22, .14), wear=0), 6)
            t.ball((s * .034, -.072, .480), .0185, WHITE.but(sl="plastic"), 8)
            t.ball((s * .031, -.086, .479), .0100, BLACKP.but(sl="plastic"), 7)
            t.ball((s * .084, .0, .452), .022, skin, 6, squash=(.6, .8, 1.2))
            lift = .010 if sarge else 0
            t.tube(curve([(s * .010, -.088, .497 - lift), (s * .034, -.093, .509), (s * .066, -.070, .496 + lift)], 2), [.006, .010, .012, .010, .005], wh, 5)
            t.tube(curve([(0, -.098, .418), (s * .032, -.108, .416), (s * .066, -.090, .404), (s * (.100 if sarge else .084), -.070, .425 if sarge else .388)], 2), [.009, .013, .015, .014, .011, .008, .003], wh, 5)      # moustache
        rows = {0: ((.175, .004, .004), (.215, .026, .018), (.265, .050, .027), (.32, .072, .032), (.375, .084, .038), (.415, .078, .040), (.440, .070, .03)),
                1: ((.285, .01, .01), (.292, .048, .024), (.315, .076, .034), (.345, .090, .040), (.38, .090, .042), (.415, .080, .040), (.440, .070, .03)),
                2: ((.27, .06, .012), (.285, .074, .024), (.31, .078, .030), (.34, .082, .034), (.38, .086, .040), (.415, .078, .040), (.440, .070, .03))}[kind]

        def hair(u, v):
            h, wx, wy = rows[round(v * 6)]
            q = 6.2832 * u
            f = 1 + .07 * math.sin(9 * q + h * 30) * (v < .9)
            yy = -rad(h) - .010 if h < .33 else -rad(.33) - .010 + (rad(.33) - .042) * (h - .33) / .11
            zz = h - (.055 * abs(math.cos(q)) if kind == 2 and v < .2 else 0)          # forked below
            return (wx * f * math.cos(q) + .010 * math.sin(h * 40 + ph) * (kind == 0) * (h < .3), yy + wy * f * math.sin(q), zz)
        patch(t, hair, 16, 6, lambda u, v: wh, 60, fine=True)
        if cap:
            t.turn([(.090, .497), (.098, .505), (.098, .520), (.088, .525)], wh, 16, caps=False)
            patch(t, lambda u, v: ((.090 * (1 - v) ** .8 + .004 * math.sin(v * 16)) * math.cos(6.2832 * u), .01 + .075 * v * v + (.090 * (1 - v) ** .8) * math.sin(6.2832 * u), .518 + .20 * v - .03 * v ** 4), 14, 8, S("plastic", (.50, .025, .02), wear=0), 70, fine=True)
        else:
            with t.at(0, .008, .520, roll=-9, scale=(.76, .80, .76)):
                t.turn([(.10, .0), (.155, -.014), (.160, -.006), (.137, .014), (.130, .065), (.108, .118), (.065, .152), (0, .165)], OLIVE.but(sl="plastic") if sarge else OLIVE, 18, caps=False)
            if sarge:
                t.decal("n1", (0, -.107, .575), (1, 0, 0), (0, .25, 1), .05, bend=True)
            for s in (-1, 1):
                t.tube([(s * .096, -.005, .505), (s * .092, -.03, .45), (s * .075, -.055, .405)], .005, LEATHER, 3)
        arms = {"side": ((.155, -.02, .16), (.155, -.02, .16)), "salute": ((.155, -.02, .16), (.105, -.085, .508)), "rifle": ((.155, -.02, .16), (.115, -.115, .27)), "rod": ((.10, -.15, .25), (.13, -.16, .29))}[arm]
        for s, h in zip((1, -1), arms):
            e = (s * .168, .012, .26) if h[2] < .2 else (s * .215, -.03, .385) if h[2] > .4 else (s * .178, -.03, .25)
            q = curve([(s * .088, 0, .342), e, (s * h[0], h[1], h[2])], 3)
            t.tube(q, [.040, .043, .041, .042, .038, .034, .033], st, 8)
            d = (V(q[-1]) - V(q[-2])).normalized()
            p = V(q[-1])
            t.rod(p - d * .006, p + d * .016, .037, st.dark(.6) if not sarge else brass, 10)
            t.ball(tuple(p + d * .030), .028, skin, 7)
            if arm == "salute" and s < 0:                                  # flat hand at the brim
                t.box(-h[0] - .004, -h[0] + .060, h[1] - .034, h[1] - .020, h[2] + .010, h[2] + .040, skin, e=.006)
            if sarge:
                for i in range(3 if t.lod == 0 else 0):                    # stripes on the sleeve
                    m = V(q[1]).lerp(V(q[3]), .25 + .28 * i)
                    dd = (V(q[3]) - V(q[1])).normalized()
                    t.rod(m - dd * .005, m + dd * .005, .0445, brass, 10)
        if arm == "rifle":                                               # a broom, shouldered
            t.rod((-.12, -.13, .20), (-.135, .03, .64), .010, WOOD, 6)
            t.rod((-.135, .026, .63), (-.139, .046, .67), .024, RED, 9)
            t.rod((-.139, .046, .665), (-.144, .075, .76), .026, BURLAP.but(col=(.5, .33, .10), scale=.4), 10, r2=.055)
        elif arm == "rod":
            t.tube(curve([(-.12, -.10, .20), (-.13, -.22, .42), (-.10, -.42, .68), (-.04, -.62, .74)], 3), .007, WOOD, 5)
            t.tube([(-.04, -.62, .74), (-.04, -.63, .16)], .002, WHITE, 3)
            with t.at(-.04, -.63, .0):                                     # what bit: a boot
                with t.at(0, 0, .16, pitch=-62):
                    with t.at(-.06, 0, -.10):
                        boot(t, .42, False)


@prop(3.6)
def garden_gnomes(t):
    """parade of garden gnomes with steel helmets before their sergeant, on a small gravel square with whitewashed stones; one fishes instead; 3.2 x 2 m, front +X"""
    R = t.rnd
    t.grid(lambda u, v: (-1.50 + 3 * u, -.85 + 1.7 * v, (.035 if .01 < u < .99 and .01 < v < .99 else -.03) + .006 * math.sin(u * 31) * math.sin(v * 23)), 10, 6, SANDY)
    if t.lod == 2:
        for a, b, c, d in ((-1.55, 1.55, .80, .92), (-1.55, -.5, -.92, -.80), (.6, 1.55, -.92, -.80), (-1.56, -1.44, -.8, .8), (1.44, 1.56, -.8, .8)):
            t.box(a, b, c, d, -.02, .09, LIME, skip="b", solid=False)
    with whole(t) if t.lod < 2 else contextlib.nullcontext():
        for i in range(12 if t.lod < 2 else 0):
            for y in (-.86, .86):
                if not (y < 0 and 4 <= i <= 7):
                    stone(t, -1.5 + 3 * i / 11, y, .02, .095 * R.uniform(.85, 1.15), .85, LIME, 9, 4)
        for i in range(1, 6 if t.lod < 2 else 1):
            for x in (-1.5, 1.5):
                stone(t, x, -.86 + 1.72 * i / 6, .02, .095 * R.uniform(.85, 1.15), .85, LIME, 9, 4)
    green, grey, ochre = (.075, .105, .045), (.13, .15, .15), (.36, .22, .05)
    #       x     y    yaw  size  coat   arm      beard belly kind
    G = ((-1.02, .05, -3, 1.06, green, "rifle", .62, .88, 0), (-.36, .07, 2, .88, ochre, "rifle", .42, 1.22, 1), (.26, .04, 4, .98, grey, "rifle", .60, 1.02, 2),
         (-.98, .52, 3, .90, grey, "rifle", .50, 1.18, 1), (-.33, .54, -2, 1.08, green, "salute", .64, .95, 0))
    for x, y, a, k, c, arm, b, w, kind in G:
        gnome(t, x, y, .035, a, k, c, arm, b, w, kind)
    gnome(t, .55, .55, .035, 62, .96, (.045, .11, .19), "rod", .64, 1.12, 0, cap=True)
    crate(t, -.28, -.57, .03, .36, .26, .16, yaw=3, mark=None, handles=False)
    gnome(t, -.28, -.57, .19, 180, 1.18, (.045, .07, .13), "salute", .66, 1.20, 1, sarge=True)
    log(t, (1.15, .15, -.05), (1.15, .15, 1.75), .022, WHITE.but(sl="painted_wood"), 7)           # flagpole with somebody's pants
    t.ball((1.15, .15, 1.77), .035, YELLOW, 8)
    wash(t, "pants", .93, .15, 1.68, REDC, .62, 1.0, .05, WHITE.but(sl="canvas"))
    t.tube([(1.15, .15, 1.70), (.74, .15, 1.685)], .004, ROPE, 4)
    gnome(t, 1.13, -.20, .035, -20, .95, green, "salute", .5, 1.0, 2)
    board(t, "o_zwerge", .95, .72, -.98, .34, .42, yaw=-4)
    t.solid([(x, y, z) for x in (-1.2, .7) for y in (-.15, .75) for z in (0, .66)])
    t.solid([(x, y, z) for x in (-.45, -.05) for y in (-.75, -.4) for z in (0, .85)])
    t.solid([(x, y, z) for x in (1.0, 1.3) for y in (-.35, .2) for z in (0, .66)])


def feathers(t, fn, rows, n, st, mid, arc=(0, 6.2832), lift=.0035, reach=1.6):
    """coat of small round feathers: rows of scalloped strips on fn(u, a), each row lying over the next one towards smaller u. st(u, a): surface; mid(u): a point inside"""
    R, m = t.rnd, n * 3
    for i, u in enumerate(rows):
        du = (u - rows[i - 1]) if i else rows[1] - u
        o, A, B = .5 * (i % 2) / n, [], []
        for j in range(m + 1):
            a = arc[0] + (arc[1] - arc[0]) * (j / m + o * (arc[1] - arc[0] > 6.2))
            p, q = V(fn(u, a)), V(fn(max(0, u - du * reach * (.66 if j % 3 == 0 else 1)), a))
            A.append(p)
            B.append(q + (q - mid(max(0, u - du))).normalized() * lift)
        for j in range(m):
            if j % 3 == 0:
                g = R.uniform(.93, 1.07)
            a = arc[0] + (arc[1] - arc[0]) * j / m
            s, k = st(u, a), g * (1.05 if j % 3 == 1 else .97)
            q = [A[j], A[j + 1], B[j + 1], B[j]]
            out = (A[j] + B[j + 1]) / 2 - mid(u)
            t.poly(q if (q[1] - q[0]).cross(q[3] - q[0]).dot(out) > 0 else q[::-1], s.but(col=tuple(c * k for c in s.col)), smooth=80)


def hen(t, x, y, z, yaw=0, st=S("plastic", (.55, .50, .40), wear=0), cock=False, peck=0, k=1.0, perch=False):
    """hen, or a cock with sickle feathers, facing local +x, .45 m high"""
    comb, leg = S("plastic", (.50, .02, .015), wear=0), S("plastic", (.60, .33, .05), wear=0)
    k *= .80 if cock else .90
    with t.at(x, y, z, yaw=yaw, scale=k), whole(t):
        if t.lod == 2:
            t.rod((-.30 if cock else -.22, 0, .27), (.06, 0, .19), .06, st.dark(.6), 12, r2=.10)
            t.rod((.04, 0, .19), (.14, 0, .42), .09, st, 12, r2=.04)
            t.rod((0, 0, 0), (0, 0, .15), .015, leg, 4, caps=False)
            return
        for s in (-1, 1):                                                # thigh, shank, toes
            t.tube([(-.005, s * .045, .160), (-.012, s * .045, .115), (-.015, s * .044, .075)], [.042, .032, .012], st.dark(.9), 10)
            t.tube([(-.015, s * .044, .09), (-.005, s * .042, .010)], .0085, leg, 7)
            for q in (-32, 0, 32, 180):
                c, d, l = math.cos(math.radians(q)), math.sin(math.radians(q)), .025 if q == 180 else .050
                if perch:                                            # the claws close over the ridge
                    l *= 1.5
                    t.tube([(-.005, s * .042, .012), (-.005 + l * c * .5, s * .042 + l * d * .7, .009 - .012 * abs(c)), (-.005 + l * c, s * .042 + l * d, .002 - l * .95 * abs(c)), (-.005 + l * c * 1.12, s * .042 + l * d, -.012 - l * 1.05 * abs(c))], [.0085, .0085, .007, .002], leg, 6)
                    continue
                t.rod((-.005, s * .042, .010), (-.005 + l * c, s * .042 + l * d, .003), .006, leg, 4, r2=.0025, caps=False)
        with t.at(0, 0, .17, pitch=peck):
            fn = torso(t, [(-.215, .155, .020, .6, -35), (-.175, .120, .058, .75, -32), (-.115, .065, .090, .9, -25), (-.045, .020, .108, .95, -10), (.035, .015, .106, .94, 15), (.090, .050, .084, .92, 40), (.120, .100, .060, .92, 62), (.133, .150, .044, .95, 76), (.142, .190, .037, .95, 70), (.157, .222, .037, .9, 42), (.182, .232, .028, .85, 10), (.199, .229, .009, .8, 0)], st)
            hackle = st.but(col=tuple(min(.8, c * q) for c, q in zip(st.col, (1.9, 2.6, 2.0) if cock else (1.18, 1.16, 1.1))))
            mid = lambda u: (fn(u, 0) + fn(u, 3.1416)) / 2                       # noqa: E731
            coat = lambda u, a: hackle if u > .46 + .05 * math.sin(a * 3) else st.dark(1.12) if math.sin(a) < -.4 else st      # noqa: E731
            if t.lod == 0:
                feathers(t, fn, (.06, .12, .18, .24, .30, .36, .42, .48, .54, .60, .66, .73, .80, .87), 12, coat, mid)
            t.loft([[(.192, .010 * math.cos(a), .226 + .011 * math.sin(a)) for a in [j * 1.0472 for j in range(6)]], [(.215, .006 * math.cos(a), .221 + .007 * math.sin(a)) for a in [j * 1.0472 for j in range(6)]], [(.232, .0015 * math.cos(a), .211 + .002 * math.sin(a)) for a in [j * 1.0472 for j in range(6)]]], leg, smooth=50)
            c = 1 if cock else .62                                        # comb with five points, wattles
            C = [(.198, .250), (.199, .262), (.189, .272), (.180, .262), (.172, .284), (.163, .266), (.153, .288), (.146, .264), (.134, .280), (.131, .258), (.120, .262), (.124, .242), (.160, .252)]
            with t.on((0, .004, 0), (-1, 0, 0), (0, 0, 1)):
                t.plate([(-px, .250 + (pz - .250) * c) for px, pz in C], .008, comb, e=0)
            for s in t.sides():
                t.ball((.186, .011, .206 - .010 * c), .012, comb, 6, squash=(.7, .5, 1.2 + .6 * c))
                t.ball((.180, .0225, .238), .0085, leg, 6, squash=(1, .5, 1))
                t.ball((.1815, .0250, .238), .0058, BLACKP, 5, squash=(1, .6, 1))
                cx, cz = -.035, .030

                def wing(u, v):
                    p, q = 2 * u - 1, 2 * v - 1
                    return V((cx + .105 * p, .078 + .034 * max(0, 1 - p * p * .9 - q * q * .9) ** .5, cz + .020 * -p + .058 * q * (1 - .35 * max(0, -p))))
                if t.lod:
                    t.ball((cx, .080, cz), .09, st.dark(.72), 10, squash=(1.2, .35, .7))
                t.grid(lambda u, v: wing(1 - u, v), 5, 4, st.dark(.72), smooth=75) if t.lod == 0 else None
                for i in range(4):                                       # flight feathers
                    blade(t, [(cx - .02, .104, cz + .030 - .024 * i), (cx - .09, .098, cz + .040 - .021 * i), (cx - .165 + .018 * i, .070, cz + .050 - .020 * i)], .034, st.dark(.55), (0, 1, .3))
                if t.lod == 0:
                    span = lambda u, a: wing(u, .5 + .5 * a * max(0, 1 - (2 * u - 1) ** 2) ** .5)      # noqa: E731
                    feathers(t, span, (.22, .36, .50, .64, .78, .93), 5, lambda u, a: st.dark(.62 + .2 * u), lambda u: V((cx + .1 * (2 * u - 1), 0, cz)), (-1, 1), .004)
            green, rust = S("plastic", (.02, .065, .05), wear=0), st.dark(.5)
            if cock:
                for i in range(9):                                      # sickles
                    b, h = (i - 4) / 4, 1 - .55 * abs((i - 4) / 4)
                    P = curve([(-.16, b * .018, .145), (-.235, b * .045, .18 + .15 * h), (-.34, b * .075, .17 + .17 * h), (-.42, b * .095, .06 + .15 * h), (-.445, b * .105, -.02 + .11 * h)], 2)
                    blade(t, P, .040, green if i % 3 else rust, (.15, 1 if b >= 0 else -1, 0), .8)
                for i in range(8):                                      # saddle hangs over the flanks
                    b = -1 if i % 2 else 1
                    blade(t, [(-.10 - .014 * i, b * .045, .135), (-.15 - .012 * i, b * .072, .105), (-.175 - .012 * i, b * .078, .045)], .020, hackle, (-.3, b, .3), .8)
            else:
                for i in range(7):                                      # steep fan
                    b = (i - 3) / 3
                    blade(t, [(-.165, b * .020, .125), (-.215, b * .036, .195 - .020 * abs(b)), (-.262 + .012 * abs(b), b * .044, .262 - .045 * abs(b))], .052, st.dark(.52 if i % 2 else .68), (.3, 1 if b >= 0 else -1, .25), .8)


def mesh_fence(t, a, b, h):
    """hexagonal wire netting between two points on the ground (a marking seen from both sides), with a tension wire above and below"""
    a, b = V(a), V(b)
    L = (b - a).length
    d = (b - a) / L
    st = STEEL.but(col=(.42, .43, .42))
    if t.lod == 2:
        return
    for z in (.03, h):
        t.tube(hang(a + V((0, 0, z)), b + V((0, 0, z)), .006, 2), .0035, st, 3, caps=False)
    n, m = max(1, round(L / .34)), max(1, round(h / .34))
    for i in range(n):
        for j in range(m):
            c = a + d * L * (i + .5) / n + V((0, 0, .03 + (h - .03) * (j + .5) / m))
            for s in (-1, 1):
                t.decal("o_draht", c, d * s, (0, 0, 1), L / n, (h - .03) / m, lift=.001)


@prop(4.2)
def chicken_coop(t):
    """chicken coop on legs with a ladder and a run of wire with a gate, 4 x 1.7 m, 1.9 m high; straw and a hen inside, a cock on the roof who is the reason for the sign; front +X"""
    R = t.rnd
    wl, straw = S("painted_wood", (.38, .06, .035), wear=0), S("plastic", (.66, .48, .15), wear=0)
    white, brown = S("plastic", (.55, .50, .40), wear=0), S("plastic", (.30, .12, .04), wear=0)
    with t.at(-1.05, .15, 0):
        for x in (-.62, .62):
            for y in (-.48, .48):
                timber(t, x - .035, x + .035, y - .035, y + .035, -.05, .55, OLDWOOD, e=.006)
                mound(t, x, y, 0, .20, .17, .06, DRIFT, 8, 40 * x, 1.4, .25)
        t.box(-.72, .72, -.58, .58, .50, .55, OLDWOOD, e=.006, solid=False)
        # front with the hatch, sides, back: boards
        xs = [-.68 + i * .136 for i in range(11)]
        if t.lod == 2:
            t.box(-.68, .68, -.55, .55, .55, 1.20, wl, skip="b", solid=False)
            for s in (-1, 1):
                with t.on((s * .68, 0, 0), (0, s, 0), (0, 0, 1)):
                    t.poly([(-.55, 1.2, 0), (.55, 1.2, 0), (0, 1.62, 0)], wl)
            t.box(-.40, .0, -.56, -.55, .56, .98, BLACKP, solid=False)
            t.box(-.50, .20, .55, .86, .60, .90, wl.dark(.8), skip="b", solid=False)
        for i, (a, b) in enumerate(zip(xs[:-1], xs[1:])) if t.lod < 2 else ():
            for y, s in ((-.55, -1), (.53, 1)):
                hole = s < 0 and 2 <= i <= 4
                z0 = .96 if hole else .55
                if s < 0 and 6 <= i <= 8:                                # window
                    timber(t, a + .002, b - .002, y, y + .022, .55, .78, wl.dark(R.uniform(.8, 1.15)), e=0)
                    z0 = 1.08
                timber(t, a + .002, b - .002, y, y + .022, z0, 1.20, wl.dark(R.uniform(.8, 1.15)), e=0)
        if t.lod < 2:                                                    # inside: bright boards, straw, perches, nests
            lit = S("plaster", (.50, .36, .20), wear=0)
            for j in range(4):
                timber(t, -.66, .66, -.32, -.30, .56 + j * .15, .56 + j * .15 + .145, S("painted_wood", (.72, .66, .52), wear=0), e=0)
            t.box(-.66, .66, -.52, -.32, .552, .560, lit, e=0, solid=False)
            mound(t, -.20, -.42, .56, .18, .12, .09, straw, 10, 0, .7, .5, 0, 3)
            mound(t, .34, -.42, .56, .20, .10, .16, straw, 10, 0, .5, .3, 0, 3)
            for i in range(26 if t.lod == 0 else 0):                         # stalks, some hang over the sill
                x, y = R.uniform(-.38, -.02), R.uniform(-.60, -.42)
                a = R.uniform(-1.2, 1.2)
                t.tube([(x, y, .60 + R.uniform(-.01, .03)), (x + .07 * math.sin(a), y - .05 * math.cos(a), .605 + R.uniform(-.01, .02)), (x + .12 * math.sin(a), y - .10 * math.cos(a), .575 - R.uniform(0, .04))], .0025, straw.dark(R.uniform(.7, 1.3)), 3)
            log(t, (-.66, -.42, .87), (.10, -.42, .87), .016, WOOD, 8)
            hen(t, .33, -.42, .66, -84, white, False, 0, .90)               # looks out of the window
            for x in (-.395, .0):                                         # slides of the hatch, drawn up with a cord
                timber(t, x - .012, x + .012, -.590, -.575, .55, 1.19, OLDWOOD, e=.002)
            timber(t, -.385, -.01, -.588, -.577, 1.0, 1.185, WOOD.dark(.9), e=.003)
            t.ball((-.20, -.594, 1.10), .014, DARK, 7)
            dirt, nail = S("earth", (1, 1, 1), scale=.5, wear=0, shade=.62), S("rust", (.3, .2, .1), wear=0)
            for i in range(10):                                          # splashes along the foot of the boards, nails, rust below them
                a, b = -.68 + i * .136 + .004, -.68 + (i + 1) * .136 - .004
                h = [.55 + R.uniform(.03, .11) for _ in range(5)]
                t.poly([(b, .5528, .551), (a, .5528, .551), *[(a + (b - a) * j / 4, .5528, h[j]) for j in range(5)]], dirt)
                for z in (.60, .99) if t.lod == 0 else ():
                    with t.on(((a + b) / 2, .552, z), (-1, 0, 0), (0, 0, 1)):
                        t.turn([(.008, 0), (.006, .003), (0, .004)], nail, 6, caps=False)
            red2 = wl.dark(.8)                                           # nest box: the eggs are taken from outside under its lid
            for x0, x1 in ((-.50, -.478), (.178, .20)):
                with t.on((x1, 0, 0), (0, 1, 0), (0, 0, 1)):
                    t.plate([(.55, .62), (.86, .62), (.86, .83), (.55, .95)], .022, red2, e=.003, z=-.022 + .022 * (x0 > 0))
            for j, (z0, z1) in enumerate(((.62, .722), (.726, .83))):
                timber(t, -.50, .20, .84, .862, z0, z1, wl.dark((.75, 1.1)[j]), e=.003)
            t.box(-.50, .20, .55, .86, .60, .622, OLDWOOD, e=.004, solid=False)
            for x in (-.40, .10):                                        # brackets
                beam(t, (x, .56, .40), (x, .82, .60), .035, .035, OLDWOOD)
                timber(t, x - .0175, x + .0175, .552, .58, .36, .60, OLDWOOD, e=.003)
            with t.on((-.15, .553, .965), (-1, 0, 0), (0, .335, -.125)):
                t.plate(rect(-.39, .39, .0, .36, .006), .018, WOOD.dark(.95), e=.004, grain=(1, 0, 0))
                t.plate(rect(-.395, .395, .30, .368, .004), .020, CORR.dark(.7).but(sl="steel"), e=.002, z=.001)
                for x in (-.26, .26):                                    # strap hinges
                    t.plate([(x - .022, -.01), (x + .022, -.01), (x + .010, .22), (x - .010, .22)], .006, RUST, e=.001, z=.018)
                    t.rod((x - .035, -.004, .022), (x + .035, -.004, .022), .010, DARK, 8)
                    t.bolts([(x, .03), (x, .11), (x, .19)], .007, STEEL, 6, .030)
            t.box(-.175, -.125, .862, .870, .74, .80, DARK, e=.002)      # hasp with a wooden pin
            t.rod((-.15, .868, .80), (-.15, .888, .765), .008, WOOD, 6)
            timber(t, .30, .60, .5535, .570, .70, .84, S("painted_wood", (.30, .36, .33), wear=0), e=.003)      # patch from another colour of board
            for x, z in ((.325, .73), (.325, .81), (.575, .73), (.575, .81)) if t.lod == 0 else ():
                with t.on((x, .570, z), (-1, 0, 0), (0, 0, 1)):
                    t.turn([(.009, 0), (.007, .004), (0, .005)], nail, 6, caps=False)
            if t.lod == 0:                                               # straw hangs out below the lid
                for i in range(7):
                    x = R.choice((-.38, -.30, .06)) + R.uniform(-.07, .07)
                    t.tube([(x, .80, .855), (x + R.uniform(-.04, .04), .90, .84), (x + R.uniform(-.06, .06), .92, .77)], .0025, straw.dark(R.uniform(.7, 1.3)), 3)
        for s in (-1, 1):
            with t.on((s * .68, 0, 0), (0, s, 0), (0, 0, 1)):
                for i in range(8 if t.lod == 0 else 0):
                    a, b = -.55 + i * .1375, -.55 + (i + 1) * .1375
                    h = [.55 + R.uniform(.02, .10) for _ in range(4)]
                    t.poly([(a + .003, .551, .0206), (b - .003, .551, .0206), *[(b - .003 - (b - a - .006) * j / 3, h[j], .0206) for j in range(4)]], S("earth", (1, 1, 1), scale=.5, wear=0, shade=.62))
                for i in range(8 if t.lod < 2 else 0):
                    a, b = -.55 + i * .1375, -.55 + (i + 1) * .1375
                    f = lambda q: 1.20 + (.55 - abs(q)) * .76                 # noqa: E731
                    n0 = len(t.F)
                    t.plate([(a + .002, .55), (b - .002, .55), (b - .002, f(b)), (a + .002, f(a))], .02, wl.dark(R.uniform(.8, 1.15)), e=.004)
                    grained(t, n0, (0, 1, 0))
        for x0, x1, z0, z1 in () if t.lod == 2 else ((-.43, -.39, .55, .98), (.0, .04, .55, .98), (-.43, .04, .96, 1.0), (.10, .14, .76, 1.10), (.52, .56, .76, 1.10), (.08, .58, .745, .785), (.10, .56, 1.07, 1.11)):
            timber(t, x0, x1, -.575, -.55, z0, z1, WHITE.but(sl="painted_wood"), e=.004)
        for u in (0, 1) if t.lod < 2 else ():                              # curtains, drawn aside
            t.grid(lambda p, v: (.145 + .30 * u + (.075 - .018 * math.sin(v * 3.14)) * p, -.538 + .010 * math.sin(p * 15), .795 + .27 * v), 8, 4, REDC.but(col=(.62, .30, .28)), smooth=70, thick=.002)
        for s in (-1, 1):                                                # tin roof with a fold at the ridge
            with t.at(0, 0, 1.655):
                with t.at(yaw=0 if s < 0 else 180):
                    t.grid(lambda u, v: (-.86 + 1.72 * u, -.78 + .79 * v, -.60 + .605 * v + .008 * math.cos(u * 1.72 / .0769 * 6.2832)), 44 if t.lod == 0 else 2, 1, CORR, thick=.006, back=CORR.dark(.4), smooth=70)
        t.panel((-.88, -.13, 1.57), (.88, -.13, 1.57), (.88, 0, 1.685), (-.88, 0, 1.685), .008, CORR.dark(.8), e=0)
        t.panel((.88, .13, 1.57), (-.88, .13, 1.57), (-.88, 0, 1.685), (.88, 0, 1.685), .008, CORR.dark(.8), e=0)
        beam(t, (-.20, -.60, .55), (-.20, -1.28, .01), .24, .022, WOOD)   # ladder
        for i in range(6 if t.lod < 2 else 0):
            q = (i + .7) / 6.6
            t.box(-.32, -.08, -.60 - .68 * q - .012, -.60 - .68 * q + .012, .575 - .54 * q, .597 - .54 * q, OLDWOOD, e=0)
        t.solid([(x, y, z) for x in (-.7, .7) for y in (-.57, .57) for z in (.1, 1.6)])
    hen(t, -.75, .15, 1.688, -100, S("plastic", (.36, .10, .02), wear=0), True, 0, 1.0, True)
    # run
    G0, G1 = -.45, .25                                                    # the gate, a little open
    P = [(-1.75, -.45), (-1.75, -1.40), (G0, -1.40), None, (G1, -1.40), (1.10, -1.40), (2.0, -1.40), (2.0, -.35), (2.0, .75), (.85, .75), (-.33, .75)]
    for p in P:
        if p:
            log(t, (*p, -.1), (*p, .98 + R.uniform(-.02, .04)), .030, OLDWOOD, 12, r2=.026)
    for a, b in zip(P[:-1], P[1:]):
        if a and b:
            mesh_fence(t, (*a, 0), (*b, 0), .90)
    with t.at(G0 + .035, -1.40, 0, yaw=-24):
        w, gate = G1 - G0 - .09, WOOD.dark(.92)
        for a, b, c, d in ((0, .045, .06, .94), (w - .045, w, .06, .94), (.045, w - .045, .06, .105), (.045, w - .045, .895, .94)):
            timber(t, a, b, -.014, .014, c, d, gate, e=.004)
        beam(t, (.05, -.002, .11), (w - .05, -.002, .89), .020, .035, gate, up=(0, 1, 0))
        mesh_fence(t, (.02, .016, .03), (w - .02, .016, .03), .86)
        for z in (.20, .80):
            t.box(-.035, .11, -.020, -.014, z - .014, z + .014, DARK, e=.002)
            t.rod((-.018, -.012, z - .03), (-.018, -.012, z + .03), .009, DARK, 8)
        t.tube([(w - .022, -.02, .60), (w - .022, -.05, .60), (w - .022, -.05, .50), (w - .022, -.02, .50)], .006, DARK, 6, bend=.015)
        t.box(w - .06, w + .045, -.022, -.016, .68, .70, DARK, e=.002)
    board(t, "b_hunde", .92, 1.38, -1.445, .72)
    for i, (x, y, a, p) in enumerate(((.45, -.70, 200, 40), (.95, -.1, 60, 0), (1.45, -.85, 150, 45))):
        hen(t, x, y, 0, a, (white, brown)[i % 2], False, p)
    helmet(t, 1.0, -.62, .025, OLIVE, 1.0, roll=180)                     # feeding bowl
    mound(t, 1.0, -.62, .05, .115, .10, .05, S("earth", (1, 1, 1), scale=.2, wear=0), 8, 0, .8, .3, 0, 3)
    for i in range(18 if t.lod == 0 else 0):                                # scattered corn
        a, q = R.uniform(0, 6.28), R.uniform(.16, .50)
        t.ball((1.0 + q * math.cos(a), -.62 + q * math.sin(a), .004), .007, straw.dark(1.4), 5)
    for i in range(3):
        t.ball((.55 + .07 * i, .45 + .03 * (i % 2), .03), .028, WHITE.but(sl="plastic", wear=0), 10, squash=(1.25, 1, 1))
    mound(t, .62, .46, 0, .20, .15, .03, straw, 8, 0, .8, .5)
    for x, y, n in ((-1.80, -.95, 8), (2.05, -1.0, 7)):
        tuft(t, x, y, 0, n, .22, DRY)
        tuft(t, x + .07, y + .03, 0, 6, .15, LEAF)
    t.solid([(-1.75, -1.42, 0), (2.0, -1.42, 0), (2, -1.38, 0), (-1.75, -1.38, 0), (-1.75, -1.42, 1), (2.0, -1.42, 1), (2, -1.38, 1), (-1.75, -1.38, 1)])
    t.solid([(x, y, z) for x in (1.98, 2.02) for y in (-1.4, .75) for z in (0, 1)])
    t.solid([(x, y, z) for x in (-.33, 2) for y in (.73, .77) for z in (0, 1)])


def heart(cx, cz, r):
    """outline of a heart, counter-clockwise"""
    return [(cx + r * .0625 * 16 * math.sin(a) ** 3, cz + r * .0625 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))) for a in [-i * 6.2832 / 16 for i in range(16)]]


def privy(t, paint, door=0.0, name="o_frei", lean=0.0, roof=CORRG):
    """wooden field toilet, 1.0 x 1.05 m, 2.3 m high, door towards -y, opened by so many degrees"""
    R = t.rnd
    with t.at(0, 0, 0, pitch=lean):
        for x in (-.46, .46) if t.lod < 2 else ():
            for y in (-.48, .48):
                h = 2.26 if y < 0 else 2.04
                t.box(x - .04, x + .04, y - .04, y + .04, -.05, h, OLDWOOD, e=.006)
        for s in (-1, 1):
            with t.on((s * .47, 0, 0), (0, s, 0), (0, 0, 1)):
                if t.lod == 2:
                    t.plate([(-.52, .06), (.52, .06), (.52, 2.14 - s * .114), (-.52, 2.14 + s * .114)], .022, paint, grain=(0, 1, 0))
                for i in range(6 if t.lod < 2 else 0):                   # side walls, boards upright
                    a, b = -.52 + i * .1733, -.52 + (i + 1) * .1733
                    f = lambda q: 2.14 - s * q * .22                     # noqa: E731
                    t.plate([(a + .002, .06), (b - .002, .06), (b - .002, f(b)), (a + .002, f(a))], .022, paint.dark(R.uniform(.75, 1.15)), e=.004, grain=(0, 1, 0))
        if t.lod == 2:
            t.box(-.49, .49, .495, .517, .06, 2.02, paint, solid=False, grain=(0, 0, 1))
        for i in range(6 if t.lod < 2 else 0):
            a = -.49 + i * .1633
            t.box(a + .002, a + .161, .495, .517, .06, 2.02, paint.dark(R.uniform(.75, 1.15)), e=.004, solid=False)
        t.box(-.50, .50, -.515, -.485, 2.06, 2.24, paint, e=.006, solid=False)
        t.box(-.50, -.415, -.515, -.485, .06, 2.06, paint.dark(.9), e=.006, solid=False)
        t.box(.415, .50, -.515, -.485, .06, 2.06, paint.dark(.9), e=.006, solid=False)
        t.box(-.48, .48, -.50, .50, .04, .09, OLDWOOD, e=.006, solid=False)
        with t.at(0, 0, 2.205, roll=-12.2):                               # roof
            t.grid(lambda u, v: (-.62 + 1.24 * u, -.72 + 1.44 * v, .012 * math.cos(u * 1.24 / .0775 * 6.2832) + .008), 32 if t.lod == 0 else 2, 1, roof, thick=.006, back=roof.dark(.4), smooth=70)
            for y in (-.50, .50) if t.lod < 2 else ():
                t.box(-.56, .56, y - .03, y + .03, -.055, -.008, OLDWOOD, e=.005)
        with t.at(-.41, -.512, .10, yaw=-door):                           # door on its left post
            with t.on((0, 0, 0), (1, 0, 0), (0, 0, 1)):
                t.plate(rect(.005, .815, 0, 1.95), .026, paint.dark(1.05), e=.006, holes=[heart(.41, 1.56, .105)], grain=(0, 1, 0))
                if t.lod == 0:
                    for i in range(1, 5):
                        for z0, z1 in (((0, 1.40), (1.72, 1.95)) if i in (2, 3) else ((0, 1.95),)):
                            t.box(.005 + i * .162 - .003, .005 + i * .162 + .003, z0 + .01, z1 - .01, .0255, .0268, BLACKP, e=0, skip="b")
                for z in (.28, 1.22) if t.lod < 2 else ():
                    t.box(.03, .79, z - .05, z + .05, -.024, .0, OLDWOOD, e=.005)
                    t.box(.0, .30, z - .018, z + .018, .026, .032, DARK, e=.003)
                if t.lod < 2:
                    t.tube([(.74, .88, .026), (.74, .88, .065), (.74, 1.02, .065), (.74, 1.02, .026)], .010, STEEL, 5)
                t.decal(name, (.41, 1.30, .0265), (1, 0, 0), (0, 1, 0), .36)
        if door > 20:                                                    # bench, lid, paper, reading matter
            t.box(-.44, .44, .02, .48, .09, .50, WOOD.dark(.8), e=.006, solid=False)
            with t.at(0, .0, .50):
                t.box(-.45, .45, -.01, .48, 0, .03, WOOD, e=.008, solid=False)
                with t.at(0, .24, .03):
                    t.turn([(.10, .0), (.105, .004), (.17, .012), (.18, .0)], WOOD.dark(1.1), 14, caps=False)
                    t.turn([(.0, .003), (.10, .003)][::-1], BLACKP.but(shade=.2), 14, caps=False)
                    with t.at(0, .20, .02, roll=78):
                        t.plate([(.17 * math.cos(a * .5236), .17 * math.sin(a * .5236) + .17) for a in range(12)], .02, WOOD, e=.005)
            t.rod((.30, .10, .56), (.42, .10, .56), .055, WHITEC, 10)
            t.decal("p_urlaub", (0, .49, 1.45), (1, 0, 0), (0, 0, 1), .28)
        for s in (-1, 1):
            t.solid([(s * .5 + a, b, z) for a in (-.03, .03) for b in (-.52, .52) for z in (0, 2.2)])
        t.solid([(a, b, z) for a in (-.5, .5) for b in (.48, .53) for z in (0, 2.1)])
        if door < 20:
            t.solid([(a, b, z) for a in (-.5, .5) for b in (-.54, -.48) for z in (0, 2.1)])


@prop(4.2)
def toilets(t):
    """three wooden field toilets with hearts in their doors, 3.9 m wide, 2.5 m high; the middle one is open, the one of the general has curtains of its own; front +X"""
    privy_at = ((-1.32, .03, 2, WOODP.dark(1.3), 0, "o_belegt", -1.0), (.0, .0, -1, WOOD, 104, "o_frei", .6), (1.34, -.03, -3, S("painted_wood", (.34, .24, .09), wear=0), 0, "o_general", 0))
    for x, y, yw, st, d, nm, ln in privy_at:
        with t.at(x, y, 0, yaw=yw):
            privy(t, st, d, nm, ln, CORRG if x < 0 else CORR.dark(.9) if x == 0 else RUST.but(sl="corr", col=(.45, .16, .07)))
    for i, x in enumerate((-1.32, 0, 1.34)):                              # a step before each door
        t.box(x - .36, x + .36, -.86, -.58, -.02, .07, CONC if i < 2 else REDC, e=.01)
    with t.at(1.62, .62, 0):                                              # vent pipe with a hat
        t.rod((0, 0, -.05), (0, 0, 2.75), .045, GALV, 10)
        t.turn([(.10, 2.80), (.10, 2.81), (0, 2.88)], GALV, 10)
        for a in (0, 2.1, 4.2):
            t.rod((.04 * math.cos(a), .04 * math.sin(a), 2.72), (.08 * math.cos(a), .08 * math.sin(a), 2.81), .005, STEEL, 4)
    pail(t, -.68, -.72, 0, fill=S("plaster", (.66, .65, .6), wear=0))       # lime
    for p in ((-1.95, -.3), (-.66, .2), (.68, .1), (2.0, .3), (1.9, -.6)):
        tuft(t, p[0], p[1], 0, 8, .2, LEAF if p[0] < 0 else DRY)


