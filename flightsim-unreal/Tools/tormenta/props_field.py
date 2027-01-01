"""Defences, guard posts and the training ground: things that fill the open ground, many of them in rows."""
import math
import random

from kit import (BLACKP, BURLAP, CANVAS, DARK, EARTH, GLASS, GREY, LAMP, LAMPR, OLIVE, PLY, RED, RUBBER, RUST, S, STEEL, TREAD, V, WHITE, WOOD, WOODP, YELLOW, area2, inset, model,
                 rect, soften)

TIMBER = S("painted_wood", (.30, .245, .175), wear=0)          # grey, sun-bleached wood
TIMBER2 = S("painted_wood", (.225, .17, .11), wear=0)
BAND = S("paint", (.55, .33, .05), wear=0)                      # the yellow tops of the obstacle course
ROPE = S("burlap", (.62, .47, .27), wear=0, scale=.35)          # so small that the cloth looks like twisted rope
TRUNK = S("log", wear=0)                                        # what log() makes of TIMBER and TIMBER2
GEO = S("canvas", (.46, .38, .25), wear=0)                      # cloth in the baskets
WIRE = S("steel", (.42, .41, .39), wear=0)
RWIRE = S("steel", (.26, .17, .12), wear=0)
LEAF = S("canvas", (.13, .19, .055), wear=0)
STRAW = S("canvas", (.40, .33, .14), wear=0)
THATCH = S("burlap", (.50, .36, .15), wear=0)
SAND = S("plaster", (.60, .47, .29), wear=0)
REDP, WHITEP = S("painted_wood", (.40, .045, .03), wear=0), S("painted_wood", (.66, .63, .55), wear=0)
OLDCONC = S("cast", (.47, .435, .365), wear=0, scale=.55)
GOLD = S("steel", (.95, .56, .10), wear=0)

ZINC = S("rust", (.17, .16, .145), wear=0)                      # old galvanized wire
CAST_ = S("cast", (.44, .38, .29), wear=0)                     # pebbles
OLIVEB, TANB = S("painted_wood", (.125, .140, .060), wear=0), S("painted_wood", (.33, .23, .11), wear=0)      # boards with old paint
PIPE = S("steel", (.30, .30, .28), wear=0)                    # stove pipe
TYRE = S("rubber", (.55, .55, .55), wear=0)

# ------------------------------------------------------------ shared pieces
def log(t, a, b, r, r2=None, st=TIMBER, n=9, bow=0.0, rings=1, band=None, tread=False):
    """round timber: crooked, never quite round, with stubs of branches and sawn ends, dirty at its foot. bow = how far its middle is off the line;
    band = (from, to): painted stretch, in metres from b; tread: worn light on top"""
    a, b, r2 = V(a), V(b), r if r2 is None else r2
    L, x = (b - a).length, (b - a).normalized()
    if st.sl in ("painted_wood", "wood") and r >= .022 and L > 1.1 * r:
        st = TRUNK.but(shade=(.74 if st is TIMBER2 else .97) * t.rnd.uniform(.88, 1.03))
    m, rnd = t.seg(n + 2 if r > .05 else n), t.rnd
    k = 1 / (.8 if st.sl == "log" else 1.6)
    far, lean_ = (.55, .17) if st.sl == "log" else (1, 0)        # drawn out and wound slowly round the trunk, so that no pattern comes back in a row
    up = L * x.z > .3 and a.z < .25                             # stands on the ground
    U = {0.0, 1.0} | {i / (rings + 1) for i in range(1, min(rings, 2 - t.lod) + 1)}
    if t.lod == 0:
        q = min(6, int(L / .5)) if r > .03 else 1
        U |= {(i + rnd.uniform(-.2, .2)) / (q + 1) for i in range(1, q + 1)} | {.016 / L, 1 - .016 / L}
    if t.lod < 2:
        U |= ({1 - w / L for w in band} if band else set()) | ({min(.4, .16 / x.z / L), min(.5, .34 / x.z / L)} if up else set())
    U = sorted(U)
    U = [u for i, u in enumerate(U) if i == 0 or u == 1 or u - U[i - 1] > .012 / L and 1 - u > .012 / L]
    ph = [rnd.uniform(0, 6.28) for _ in range(5)]
    c0, sd = min(.016, .010 * L) * (r > .03), rnd.random()
    with t.on(a, x, x.orthogonal()):
        R = []
        for i, u in enumerate(U):
            q = (r + (r2 - r) * u) * (.86 if t.lod == 0 and u in (0, 1) else 1 + .03 * math.sin(u * L * 4 + ph[0]))
            w = math.sin(math.pi * u)
            ox, oy = bow * w + c0 * w * math.sin(u * L * 2.6 + ph[1]), c0 * w * math.cos(u * L * 2.1 + ph[2])
            R.append([(u * L, q * (1 + e) * math.cos(f) + ox, q * (1 + e) * math.sin(f) + oy) for f, e in
                      ((2 * math.pi * j / m, .035 * math.sin(4 * math.pi * j / m + ph[3] + u * L) + .02 * math.sin(6 * math.pi * j / m + ph[4] + u * L * 2)) for j in range(m))])
        t.begin()
        per = 2 * math.pi * r * k / m
        for i, (A, B) in enumerate(zip(R[:-1], R[1:])):
            h = (1 - (U[i] + U[i + 1]) / 2) * L
            s = BAND if band and t.lod < 2 and band[1] < h < band[0] else st
            z = a.z + (L - h) * x.z
            if up and s is st and t.lod < 2:
                s = st.but(shade=st.shade * (.58 if z < .14 else .78 if z < .32 else 1))
            for j in range(m):
                p = (j + 1) % m
                u0, u1, e = U[i] * L * k * far + sd, U[i + 1] * L * k * far + sd, s
                if tread:
                    nz = (t.m.to_3x3() @ V((0, math.cos(2 * math.pi * (j + .5) / m), math.sin(2 * math.pi * (j + .5) / m)))).z
                    e = s.but(shade=min(1, s.shade * (.80 + .34 * max(0, nz) ** 2)))
                t.poly([A[j], A[p], B[p], B[j]], e, uv=[(u, q * per + u * lean_) for u, q in ((u0, j), (u0, j + 1), (u1, j + 1), (u1, j))], smooth=60)
        end = WOOD.but(shade=min(1, st.shade * 1.1))
        t._end(R[0][::-1], end)
        t._end(R[-1], end)
        t.end()
        if t.lod == 0 and .055 < r < .15 and up:
            for _ in range(1 if L < 1.5 else 2):                # sawn-off branches
                u, f = rnd.uniform(.25, .7), rnd.uniform(0, 6.28)
                d, o = V((.35, math.cos(f), math.sin(f))).normalized(), V((u * L, bow * math.sin(math.pi * u), 0))
                t.rod(o + d * r * .7, o + d * (r + .030), r * .36, st, 7, r2=r * .26)


def post(t, x, y, h, r=.075, st=TIMBER, band=True, z=0.0, lean=(0, 0), solid=True):
    """round post with the yellow top of the obstacle course"""
    top = (x + lean[0], y + lean[1], h)
    log(t, (x, y, z), top, r * 1.05, r, st, 9, bow=t.rnd.uniform(-.012, .012), band=(.30, .13) if band else None)
    if solid:
        t.solid([(x + a * r, y + b * r, q) for a in (-1, 1) for b in (-1, 1) for q in (z, h)])


def under(t):
    """sides to skip for flat boxes: in LOD 2 the lower one, or the reduction may keep it instead of the upper one"""
    return "b" if t.lod == 2 else ""


def rope(t, pts, r, n=6, closed=False, shade=1.0, caps=True):
    """laid rope: three strands that wind round it"""
    n0 = len(t.F)
    t.tube(pts, r, TWINE.but(shade=shade), n, closed=closed, caps=caps)
    k, c = 1 / 1.824, t.rnd.random()
    for i in range(n0, len(t.F)):
        f = t.F[i]
        if len(f[1]) == 4:
            t.F[i] = (f[0], [((a / (2 * math.pi * r * k) * 3 + b / k / (r * 5.5) * 3) / 24 + c, .35 + b * .03) for a, b in f[1]], *f[2:])


def frayed(t, a, b, r):
    """open end of a rope of radius r at b, which comes from a"""
    if t.lod:
        return
    x = (V(b) - V(a)).normalized()
    u, b = x.orthogonal().normalized(), V(b) - x * .01
    for i in range(7):
        d = (u * math.cos(i * .9) + x.cross(u) * math.sin(i * .9)) * r
        t.tube([b + d * .5, b + x * r * 2 + d * 1.1, b + x * r * (3.2 + i % 3) + d * (1.6 + .5 * (i % 2)) - V((0, 0, r * .8))], [r * .32, r * .28, r * .10], ROPE, 3)


def board(t, a, b, up, w, th, k=0, shade=1.0, broken=(False, False)):
    """one sawn board from a to b (middle of its back), w high along up, th thick towards (b - a) x up; its edges are not quite straight, broken ends are splintered.
    k: which board of the wood surface; the whole length lies between two of the joints drawn there"""
    a, b = V(a), V(b)
    L, r = (b - a).length, t.rnd
    joint = (.566, .788, .088, .390, .556, .497, .535, .903, .722, .955)[k % 10]
    st = WOOD.but(shade=shade)
    U = [0, 1] if t.lod else sorted([0, 1, .02 / L, 1 - .02 / L] + [(i + r.uniform(-.25, .25)) / (int(L / .6) + 1) for i in range(1, int(L / .6) + 1)])
    C = (-.5, .5) if t.lod or not any(broken) else (-.5, -.28, -.06, .15, .34, .5)
    tip = [[r.uniform(-.03, .05) + (.13 if j % 2 else -.05) for j in range(len(C))] if q and not t.lod else [0] * len(C) for q in broken]
    wob, ph = (0 if t.lod else .0045), r.uniform(0, 6)
    s0, v0 = r.uniform(.03, .05), 1 - (k % 10 + .5) / 10
    k0 = min(.90, L / 1.6) / L

    def P(i, j, z):
        u, c = U[i], C[j]
        x = u * L + (tip[1][j] if i == len(U) - 1 else 0) - (tip[0][j] if i == 0 else 0)
        return (x, c * w + wob * math.sin(u * L * 2.3 + ph + (c > 0) * 2) * 2 * c - (.004 * math.copysign(1, c) if i in (0, len(U) - 1) and abs(c) == .5 and not t.lod else 0), z)
    uv = lambda p: ((joint + s0 + p[0] * k0) % 1 + (1 if (joint + s0) % 1 > (joint + s0 + p[0] * k0) % 1 else 0), v0 + p[1] / w * .078)      # noqa: E731
    with t.on(a, b - a, up):
        t.begin()
        n, m = len(U) - 1, len(C) - 1
        for i in range(n):
            for j in range(m):
                q = [P(i, j, th), P(i + 1, j, th), P(i + 1, j + 1, th), P(i, j + 1, th)]
                t.poly(q, st, uv=[uv(p) for p in q], smooth=0)
                q = [P(i, j, 0), P(i, j + 1, 0), P(i + 1, j + 1, 0), P(i + 1, j, 0)]
                t.poly(q, st.but(shade=shade * .8), uv=[uv(p) for p in q], smooth=0)
            for j, f in ((0, 1), (m, -1)):
                q = [P(i, j, 0), P(i + 1, j, 0), P(i + 1, j, th), P(i, j, th)][::f]
                t.poly(q, st.but(shade=shade * .7), uv=[(uv(p)[0], v0 + .02 * p[2] / th) for p in q], smooth=0)
        for i, f in ((0, -1), (n, 1)):
            for j in range(m):
                q = [P(i, j, 0), P(i, j + 1, 0), P(i, j + 1, th), P(i, j, th)][::f]
                t.poly(q, WOOD.but(shade=min(1, shade * (1.25 if broken[f > 0] else .75))), smooth=0)
        t.end()


def plank(t, x0, x1, y0, y1, z0, z1, e=.007, **k):
    """board of weathered wood, no two of the same shade"""
    st = t.rnd.choice((TIMBER, TIMBER, TIMBER2, WOOD))
    t.box(x0, x1, y0, y1, z0, z1, st.but(shade=t.rnd.uniform(.72, 1)), e=e, skip=under(t) if z1 - z0 < .08 else "", **k)


TWINE = S("corr", (.50, .36, .20), wear=0)                      # the waves of the sheet, wound round a bar, are the strands of a rope
def knot(t, p, d, r):
    """lump of a knot round a rope of radius r at p, with its loose end"""
    if t.lod == 2:
        return
    p, d = V(p), V(d).normalized()
    a = d.orthogonal().normalized()
    b = d.cross(a)
    for s, w in ((-1, a + b), (1, a - b)):
        c, x = p + d * s * r * .8, (d * 1.6 + w * s).normalized()
        y = x.orthogonal().normalized()
        z = x.cross(y)
        rope(t, [c + (y * math.cos(k) + z * math.sin(k)) * r * 1.35 for k in (i * math.pi / 2.5 for i in range(5))], r * .9, 3, closed=True)
    if t.lod == 0:
        rope(t, [p, p + a * r * 3 + V((0, 0, -r * 2)), p + a * r * 4 + b * r + V((0, 0, -r * 7))], r * .8, 3)


def foot(t, x, y, r=.30, h=.10, stones=3):
    """where a post stands in the ground: dug up, damp earth, trodden down unevenly, with stones and clods"""
    if t.lod == 2:
        return
    n, ph, rnd = t.seg(16), t.rnd.uniform(0, 6), t.rnd
    R = []
    for q, z in ((1, -.02), (.80, .012), (.58, .10), (.36, .62), (.20, 1.0)):
        R.append([(x + r * q * k * math.cos(a), y + r * q * k * math.sin(a), z if z < 0 else z * h * (1 + .25 * math.sin(a * 3 + ph * 2 + q * 5))) for a, k in
                  ((a, 1 + .20 * math.sin(2 * a + ph) + .11 * math.sin(3 * a + 2 * ph) + .06 * math.sin(7 * a + ph * 3 + q * 4)) for a in (2 * math.pi * i / n for i in range(n)))])
    for i, s in enumerate((EARTH.but(shade=.80), EARTH.but(shade=.45), EARTH.but(shade=.15), EARTH.but(shade=.05))):
        t.loft(R[i:i + 2], s, smooth=80, caps=(False, i == 3))
    for i in range(stones if t.lod == 0 else 0):
        a, q = ph + i * 2.4, r * rnd.uniform(.42, .75)
        stone(t, x + q * math.cos(a), y + q * math.sin(a), h * .15, rnd.uniform(.030, .055))


def stone(t, x, y, z, r, st=CAST_, n=8):
    """rounded field stone, no two alike"""
    ph, rnd = t.rnd.uniform(0, 6), t.rnd
    m, k = t.seg(n), 4 if t.lod == 0 else 3
    w, h = rnd.uniform(.75, 1), rnd.uniform(.55, .75)
    with t.at(x, y, z, yaw=rnd.uniform(0, 360), pitch=rnd.uniform(-10, 10)):
        t.loft([[(q * r * 1.15 * math.cos(a), q * w * r * math.sin(a), h * r * math.sin(b) * (1 + .10 * math.sin(a * 2 + ph))) for a, q in
                 ((a, math.cos(b) * (1 + .10 * math.sin(2 * a + ph + b) + .07 * math.sin(3 * a + 2 * ph + b * 2))) for a in (2 * math.pi * i / m for i in range(m)))]
                for b in (math.radians(-60 + 140 * j / k) for j in range(k + 1))], st.but(shade=rnd.uniform(.75, 1)), smooth=80)


def lash(t, c, axis, r, w=.09, n=5):
    """turns of rope round a joint"""
    if t.lod == 2:
        return
    c, x = V(c), V(axis).normalized()
    if t.lod:
        t.rod(c - x * w / 2, c + x * w / 2, r + .010, ROPE, 8, caps=False)
        return
    q, d = r * 1.03 + .008, min(.012, w / n * .55)
    with t.on(c, x, x.orthogonal()):
        rope(t, [((-.5 + i / (n * 10)) * w, q * math.cos(i * math.pi / 5), q * math.sin(i * math.pi / 5)) for i in range(n * 10 + 1)], max(.0130, d * 1.1))


def cross(t, p, d, r, q, e, s, k=2, a=.0135):
    """rope of radius a holding two crossing bars together, pulled tight round both, k turns on each diagonal; bar = middle, direction, radius"""
    if t.lod == 2:
        return
    p, q, d, e = V(p), V(q), V(d).normalized(), V(e).normalized()
    n = d.cross(e).normalized()
    c, g = (p + q) / 2, (q - p).dot(n) / 2
    for w in ((d + e).normalized(), (d - e).normalized()):
        v = n.cross(w)
        if abs(d.dot(v)) < .62:                                 # too flat an angle, the rope would slip off
            continue
        for i in range(k if t.lod == 0 else 1):
            o = (i - (k - 1) / 2) * a * 1.95
            P = []                                              # both bars cut by the plane of the rope, and the line round the two
            for x, h, m, mid in ((d, -g, r, p), (e, g, s, q)):
                f = max(.25, abs(x.dot(v)))
                along = (mid - c).dot(w) + (o - (mid - c).dot(v)) * x.dot(w) / x.dot(v) if abs(x.dot(v)) > .1 else 0
                P += [(along + (m * 1.03 + .006) / f * math.cos(b * math.pi / 5), h + (m * 1.03 + .006) * math.sin(b * math.pi / 5)) for b in range(10)]
            P.sort()
            H = []
            for S_ in (P, P[::-1]):
                L = []
                for z in S_:
                    while len(L) > 1 and (L[-1][0] - L[-2][0]) * (z[1] - L[-2][1]) - (L[-1][1] - L[-2][1]) * (z[0] - L[-2][0]) <= 0:
                        L.pop()
                    L.append(z)
                H += L[:-1]
            rope(t, [c + v * o + w * x + n * y for x, y in H], a, 4, closed=True)


def smooth_line(P, k=4):
    """points of a soft curve through the points P"""
    P = [V(p) for p in P]
    Q = [P[0] * 2 - P[1], *P, P[-1] * 2 - P[-2]]
    return [(b * 2 + (c - a) * u + (a * 2 - b * 5 + c * 4 - d) * u * u + (b * 3 - a - c * 3 + d) * u ** 3) / 2
            for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:]) for u in (i / k for i in range(k))] + [P[-1]]


def skin(t, fn, nu, nv, st, lu, lv, smooth=70):
    """like t.grid, lu x lv metres large, with its own surface for each face: st(u, v)"""
    nu, nv = max(1, round(nu * (1, .5, .25)[t.lod])), max(1, round(nv * (1, .5, .25)[t.lod]))
    P = [[V(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
    from textures import TILE
    a, b = t.rnd.random(), t.rnd.random()
    t.begin()
    for i in range(nu):
        for j in range(nv):
            s = st((i + .5) / nu, (j + .5) / nv)
            k = 1 / (TILE[s.sl] * s.scale)
            q = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            for f in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):  # not flat: split here, or a back side made by the kit would be split the other way
                t.poly([P[x][y] for x, y in f], s, uv=[(x / nu * lu * k + a, y / nv * lv * k + b) for x, y in f], smooth=smooth)
    t.end()


def sack(t, x, y, z, yaw=0, L=.60, W=.34, H=.19, st=BURLAP, nu=5, nv=6):
    """filled sandbag with few triangles, for walls of many; the ends are flat where it is sewn. nu >= 8: for near by, with folds and a tied ear"""
    r = t.rnd
    st = st.but(col=tuple(c * r.uniform(.80, 1.12) for c in st.col))
    fine = nu >= 8 and t.lod == 0
    nu, nv = ((nu, nv), (2, 4), (1, 4))[t.lod]
    ph = r.uniform(0, 6)
    with t.at(x, y, z, yaw=yaw + r.uniform(-4, 4), roll=r.uniform(-4, 4)):
        R = []
        for i in range(nu + 1):
            u = -1 + 2 * i / nu
            g = (1 - abs(u) ** 2.6) ** .5 if abs(u) < 1 else 0
            f, w = (max(.24, g), max(.80, .78 + .25 * g)) if t.lod < 2 else (.9, .9)
            ring = []
            for j in range(nv):
                a = 2 * math.pi * (j + .5) / nv
                c, s = math.cos(a), math.sin(a)
                q = (abs(c) ** 2.6 + abs(s) ** 2.6) ** (-1 / 2.6) * (1 + .05 * math.sin(3 * a + ph + 3 * u))
                if fine:                                        # creases that run in from the sewn ends
                    q *= 1 + .12 * abs(u) ** 1.5 * math.sin(a * 5 + ph) + .05 * math.sin(8 * u + 2 * a + ph) * abs(math.sin(a))
                ring.append((u * L / 2 + .02 * math.sin(ph + c * 2) * abs(u), q * c * W / 2 * w, H * (.36 + .14 * f) + q * s * H / 2 * f - .022 * math.cos(u * 2.2 + ph * .2) * (s > 0)))
            R.append(ring)
        t.loft(R, st.but(scale=1.7) if fine else st, smooth=80)
        if fine:
            i = nv // 2 - 1                                     # seam along the side, stitched
            rope(t, [V(ring[0]) + V((0, .004, 0)) for ring in R], .0055, 4)
            rope(t, [V(ring[i]) - V((0, .004, 0)) for ring in R], .0055, 4)
            for s in (-1, 1):                                   # seam along the end, one corner tied off
                t.tube([(s * L * .5, W * .40 * k, H * .41 + .006 * math.sin(k * 9)) for k in (-1, -.5, 0, .5, 1)], .009, st.dark(.7), 4)
            p = V((L * .49, W * .38, H * .42))
            t.rod(p, p + V((.030, .022, .004)), .020, st, 6, r2=.011)
            t.rod(p + V((.030, .022, .004)), p + V((.075, .050, -.012)), .011, st, 6, r2=.026)
            t.rod(p + V((.026, .019, .004)), p + V((.036, .026, .003)), .015, ROPE, 6)


def inner(t, prof, st, n, **k):
    """inside of a hollow turned body; prof runs from the rim inwards or from the bottom to the rim, towards smaller positions"""
    w = [p[1] for p in prof]
    t.turn([(0, min(w) - .001)] + prof if prof[0][0] == 0 else prof + [(0, max(w) + .001)], st, n, caps=False, **k)


def weed(t, x, y, z, n=9, h=.22, st=LEAF):
    """tuft of grass: thin arched blades of different length, some of them dry"""
    if t.lod == 2:
        return
    t.begin()
    n = round(n * 1.6)
    for i in range(0, n, 1 + t.lod):
        a, k, o = i * 2.4 + t.rnd.random(), t.rnd.uniform(.4, 1.15), t.rnd.uniform(.25, .75)
        c, s, w, q0 = math.cos(a), math.sin(a), .0048 * (1 + t.lod), .05 * t.rnd.random()
        X = lambda d, e, up: (x + c * (q0 + h * o * d) - s * w * e, y + s * (q0 + h * o * d) + c * w * e, z + h * k * up)      # noqa: E731
        g = STRAW if i % 5 == 3 else st.but(shade=t.rnd.uniform(.65, 1))
        for q in ([X(0, 1, 0), X(0, -1, 0), X(.30, -1, .68), X(.30, 1, .68)], [X(.30, 1, .68), X(.30, -1, .68), X(1, 0, .86)]):
            t.poly(q, g, smooth=70)
            t.poly(q[::-1], g, smooth=70)
    t.end()


def heap(t, x, y, rx, ry, h, st=EARTH, z=-.03, nu=10, nv=3, power=1.6):
    """loose soil at the foot of something, thin towards its rim"""
    if t.lod == 2:
        return
    ph = t.rnd.uniform(0, 6)
    nu, nv = t.seg(nu + 4), nv + 1

    def ring(v):
        A = [2 * math.pi * i / nu for i in range(nu)]
        q = [(1 - v) * (1 + .14 * math.sin(2 * a + ph) + .09 * math.sin(3 * a + ph * 2 + v * 2) + .04 * math.sin(5 * a + ph)) for a in A]
        return [(x + rx * k * math.cos(a), y + ry * k * math.sin(a), z + h * (v * v * (3 - 2 * v)) ** (1.3 / power) + .05 * h * math.sin(5 * a + v * 9 + ph)) for a, k in zip(A, q)]
    t.loft([ring(i / (nv + .4)) for i in range(nv + 1)], st, smooth=80, caps=(False, True))


def drift(t, fn, nu, nv, stones=0, st=EARTH):
    """blown sand or loose soil: fn(u, v) -> (x, y, height), made uneven with humps of two sizes; the height 0 stays on the ground. Stones lie on it"""
    a, b = t.rnd.uniform(0, 6), t.rnd.uniform(0, 6)

    def g(u, v):
        x, y, z = fn(u, v)
        k = .62 + .38 * math.sin(x * 2.3 + y * 1.9 + a) * math.sin(y * 1.3 + b) + .16 * math.sin(x * 9 + y * 7 + b) * math.sin(y * 11 - x * 5 + a)
        return (x, y, z * k - .025)
    t.grid(g, nu, nv, st, smooth=75)
    for _ in range(stones) if t.lod == 0 else ():
        x, y, z = g(t.rnd.uniform(.05, .95), t.rnd.uniform(.15, .95))
        r = t.rnd.uniform(.014, .042)
        with t.at(x, y, max(0, z) + r * .25, yaw=t.rnd.uniform(0, 360)):
            t.ball((0, 0, 0), r, CAST_.but(shade=t.rnd.uniform(.8, 1.2)), 7, squash=(1.4, 1, .7))


def flower(t, x, y, z, h, col, lean=(0, 0)):
    """blossom with six petals on a stalk with two leaves"""
    if t.lod == 2:
        return
    top = V((x + lean[0], y + lean[1], z + h))
    mid = V((x + lean[0] * .3, y + lean[1] * .3, z + h * .55))
    t.tube([(x, y, z), mid, top], .0045, LEAF, 4)
    n = V((lean[0], lean[1], h * .9)).normalized()
    with t.on(top, n.orthogonal(), n.cross(n.orthogonal())):
        for i in range(6 if t.lod == 0 else 4):
            a = i * 2 * math.pi / (6 if t.lod == 0 else 4)
            P = lambda r, b, q: (r * math.cos(a + b), r * math.sin(a + b), q)      # noqa: E731
            for q in ([P(.006, 0, 0), P(.050, -.48, .016), P(.072, 0, .006), P(.050, .48, .016)],):
                t.poly(q, col, smooth=0)
                t.poly(q[::-1], col.dark(.7), smooth=0)
        t.ball((0, 0, .006), .015, S("burlap", (.30, .13, .02), wear=0), 7, squash=(1, 1, .6))
    for s in (-1, 1):
        a = t.rnd.uniform(0, 6)
        c, d = V((math.cos(a), math.sin(a), 0)) * s, V((-math.sin(a), math.cos(a), 0))
        q = [mid, mid + c * .045 + d * .020 + V((0, 0, .03)), mid + c * .11 + V((0, 0, .012)), mid + c * .045 - d * .020 + V((0, 0, .03))]
        t.poly(q, LEAF)
        t.poly(q[::-1], LEAF)


def strand(t, pts, r=.0045, st=WIRE, n=3):
    """wire; from far away a flat band, seen from both sides"""
    if t.lod < 2:
        t.tube(pts, r, st, n)
        return
    t.begin()
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = V(a), V(b)
        w = (b - a).cross(V((1, .3, 0))).normalized() * r
        q = [a - w, b - w, b + w, a + w]
        t.poly(q, st)
        t.poly(q[::-1], st)
    t.end()


def ibeam(t, a, b, up, h=.14, w=.13, st=RUST, tf=.016, tw=.012, e=.004):
    """rolled steel beam from a to b"""
    a, b = V(a), V(b)
    x = (b - a).normalized().cross(V(up)).normalized()
    y = (b - a).normalized().cross(x)
    if t.lod == 2 and (b - a).length > 3:
        with t.on(a, x, y):
            t.box(-w / 2, w / 2, -h / 2, h / 2, 0, (b - a).length, st, skip="y+")
        return
    H, W, q = h / 2, w / 2, tw / 2
    o = [(-W, -H), (W, -H), (W, -H + tf), (q, -H + tf), (q, H - tf), (W, H - tf), (W, H), (-W, H), (-W, H - tf), (-q, H - tf), (-q, -H + tf), (-W, -H + tf)]
    with t.on(a, x, y):
        t.plate(o, (b - a).length, st, e=e)


def number(t, c, x, y, n, s=.26):
    """enamel plate with the number of the obstacle, screwed on"""
    with t.on(c, x, y):
        t.plate(rect(-s / 2, s / 2, -s / 2, s / 2, .04), .008, YELLOW, e=.003)
        t.decal(f"n{n}", (0, 0, .008), (1, 0, 0), (0, 1, 0), s * .62)
        t.bolts([(a * s * .4, b * s * .4) for a in (-1, 1) for b in (-1, 1)], .008)


def bucket(t, x, y, z=0, st=GREY, fill=None, s=1.0):
    if t.lod == 2:
        return
    with t.at(x, y, z, scale=s):
        t.turn([(0, .012), (.105, .012), (.11, 0), (.145, .27), (.152, .275), (.150, .285), (.140, .280), (.108, .03), (0, .03)], st, 14, caps=False, smooth=40)
        if fill:
            t.turn([(.135, .215), (0, .245)], fill, 12, caps=False)
        t.tube([(.148, 0, .26), (.13, .10, .22), (0, .165, .20), (-.13, .10, .22), (-.148, 0, .26)], .005, DARK, 4)


def shovel(t, a, b, st=DARK):
    """from the tip of the blade a to the grip b"""
    if t.lod == 2:
        return
    a, b = V(a), V(b)
    with t.on(a, b - a, V((0, 0, 1)).cross(b - a)):
        L = (b - a).length
        t.grid(lambda u, v: (.27 * u, (v - .5) * .21 * min(1, .25 + u * 2.4), .035 * (2 * v - 1) ** 2 - .02 * math.sin(math.pi * u)), 4, 4, st, thick=.006)
        log(t, (.24, 0, 0), (L, 0, 0), .017, n=6, st=WOOD)
        log(t, (L, -.06, 0), (L, .06, 0), .016, n=6, st=WOOD)


# ------------------------------------------------------------ baskets
def _bulge(u, v, sd, b=.085):
    v = max(0, min(1, v))
    return b * (1 - (2 * u - 1) ** 2) ** .7 * (v ** .5 * (1 - v) ** .45 * 1.75) * (1 + .25 * math.sin(sd * 3.1 + u * 4 + v * 3)) + .012 * math.sin(u * 9 + sd) * math.sin(v * 8 + sd) * (1 - (2 * u - 1) ** 2)


def _tear(t, at, c, w, v0, v1, H, W, sd):
    """torn cloth low in a basket: soil behind the hole, a lip of cloth rolled outwards round it. The heap of what ran out is made by the model"""
    def hole(a, f=1.0):                                         # outline: a slit, wide below, ragged
        s, k = math.sin(a), math.cos(a)
        r = f * (1 + .13 * math.sin(a * 3 + sd) + .10 * math.sin(a * 7 + sd * 2))
        return c + w / 2 * k * r * (1 - .45 * max(0, s)) / W, (v0 + v1) / 2 + (v1 - v0) / 2 * s * r
    n = 18 if t.lod == 0 else 9
    A = [2 * math.pi * i / n for i in range(n)]
    dark, soil = EARTH.but(shade=.30), EARTH.but(shade=.85)
    R = [[at(*hole(a, f), o * (1 if math.sin(a) < .2 else .35)) for a in A] for f, o in ((1.02, .012), (.62, .040), (.05, .050))]
    t.begin()
    for (P, Q), lay in zip(zip(R[:-1], R[1:]), (0, 1)):
        for i in range(n):
            j, h = (i + 1) % n, math.sin(A[i] + math.pi / n)
            t.poly([P[i], P[j], Q[j], Q[i]], dark if h > .45 else EARTH.but(shade=.55) if h > .1 else soil, smooth=60)
    t.end()
    t.begin()                                                   # the lip: up from the cloth, over, and down to the soil
    lip = lambda i: 1 + .55 * abs(math.sin(i * 2.3 + sd)) * (1.5 if math.sin(A[i % n]) < 0 else 1)      # noqa: E731
    L = [[at(*hole(a, f * (1 + .05 * g * q)), o * g) for i, a in enumerate(A) for g in (lip(i),)] for f, o, q in ((1.24, .004, 1), (1.16, .030, 1), (1.04, .040, 0), (.96, .012, 0))]
    for P, Q, s in zip(L[:-1], L[1:], (.95, .80, .55)):
        for i in range(n):
            j = (i + 1) % n
            t.poly([P[i], P[j], Q[j], Q[i]], GEO.but(shade=s), smooth=50)
    t.end()
    if t.lod == 0:                                              # threads of the weave
        for i in range(7):
            p = at(*hole(1.0 + i * .8 + sd, 1.0), .035)
            t.tube([p, p + (at(c, v1, .05) - at(c, v1, 0)) * .6 + V((.01 * math.sin(i * 3), .01 * math.cos(i * 3), -.03 - .012 * (i % 3))), p + V((.012 * math.sin(i), 0, -.085))], .0022, GEO.but(shade=.9), 3)


def _dip(sd):
    """how far the edge of the cloth hangs through between its corners"""
    return .022 + .018 * math.sin(sd * 2.3)


def _basket_side(t, p, q, z0, z1, sd, tear=None, tone=(1, 1, 1), press=1.0):
    """cloth between two corners (outside on the right of p -> q), pressed through the wire mesh in cushions of different size; its top edge is turned over the wire.
    tear = (u, width, from, to as share of the height): hole in the cloth; tone: how the sun has changed the cloth; press: how much it bulges"""
    p, q = V((*p, 0)), V((*q, 0))
    d = (q - p).normalized()
    n, W, H = V((d.y, -d.x, 0)), (q - p).length, z1 - z0
    N, M = 6, max(4, round(H / .185))                           # cells of the mesh
    dip = _dip(sd) if t.lod < 2 else 0
    at = lambda u, v, o=0: p.lerp(q, u) + V((0, 0, z0 + H * v - dip * math.sin(math.pi * u) * v ** 3)) + n * (_bulge(u, v, sd) * press + o)      # noqa: E731
    tint = .84 + .16 * ((sd * .37) % 1)
    geo = GEO.but(col=tuple(a * b for a, b in zip(GEO.col, tone)))
    puff = lambda u, v: .010 + .030 * abs(math.sin(math.floor(min(u, .999) * N) * 5.1 + math.floor(min(v, .999) * M) * 3.7 + sd)) ** 1.5      # noqa: E731
    if t.lod:
        skin(t, at, N, M, lambda u, v: geo.but(shade=tint), W, H)
    else:
        t.begin()                                               # a cushion in each cell of the mesh
        k = 1 / .9
        for i in range(N):
            for j in range(M):
                C = [(i / N, j / M), ((i + 1) / N, j / M), ((i + 1) / N, (j + 1) / M), (i / N, (j + 1) / M)]
                m = ((i + .5 + .18 * math.sin(i * 3 + j * 5 + sd)) / N, (j + .44 + .12 * math.sin(i * 7 + j + sd)) / M)      # hangs down a little
                # earth has splashed up at the foot; some cells are damp, some bleached
                f = (.46, .68, .86)[j] if j < 3 else 1
                g = geo.but(shade=min(1.05, tint * (f + (1 - f) * .5 * math.sin(i * 2.1 + sd)) * (.90 + .15 * math.sin(i * 1.3 + sd * 2) * math.sin(j * .9 + sd))))
                for a, b in zip(C, C[1:] + C[:1]):
                    t.poly([at(*a), at(*b), at(*m, puff(*m))], g, uv=[(u * W * k + sd * .37, v * H * k + sd * .71) for u, v in (a, b, m)], smooth=80)
        t.end()
    if t.lod == 2:
        return

    def strip(P, s):                                            # a round wire, its two outer sides
        for A, B in zip(P[:-1], P[1:]):
            m = n * .0085
            t.poly([A - s, B - s, B + m, A + m], WIRE, smooth=80)
            t.poly([A + m, B + m, B + s, A + s], WIRE, smooth=80)
    t.begin()
    for j in range(1, M):
        strip([at(i / N, j / M, .002) for i in range(N + 1)], V((0, 0, .0042)))
    for i in range(1, N):
        strip([at(i / N, j / M, .004) for j in range(0, M + 1, 1 + t.lod)][::-1], d * .0042)
    t.end()
    if t.lod == 0:
        t.begin()                                               # where the cloth is sewn: a fold with its stitches, under one of the wires
        u = (1 + int(sd * 1.7) % (N - 1)) / N
        for j in range(2 * M):
            A, B = (at(u, (j // 2) / M).lerp(at(u, (j // 2 + 1) / M), f) for f in (j % 2 / 2, j % 2 / 2 + .5))
            k = geo.but(shade=tint * (.62 if j < 2 else .84))
            for e in (-1, 1):
                Q = [A + d * e * .030 + n * .002, A + n * .0125, B + n * .0125, B + d * e * .030 + n * .002]
                t.poly(Q if e < 0 else Q[::-1], k, smooth=60)
                S_ = A.lerp(B, .3) + d * e * .017 + n * .0078
                t.poly([S_ - d * .002, S_ + d * .002, S_ + d * .002 + V((0, 0, .035)), S_ - d * .002 + V((0, 0, .035))], geo.but(shade=.38), smooth=0)
        t.end()
        for i in range(1, N):                                   # ends of the wires look out above
            a = at(i / N, .97, .012)
            t.tube([a, a + V((0, 0, .075 + .02 * math.sin(i * 5 + sd))) + d * .01 * math.sin(i * 3 + sd) - n * .012], .0040, WIRE, 3)
    def hem(u, v):                                              # from its ragged edge outside over the top wire to the soil
        k = min(1, 5 * u, 5 * (1 - u))
        i = min(3, int(v * 4 + 1e-6))
        f = v * 4 - i
        drop = .055 + .016 * math.sin(u * 8 + sd * 3) + .007 * math.sin(u * 21 + sd)
        L = [at(u, 1 - drop / H, .006 + .014 * k), at(u, 1, .006 + .016 * k), at(u, 1, -.008) + V((0, 0, .016)), at(u, 1, -.03), at(u, 1, -.034) - V((0, 0, .06))]
        return L[i].lerp(L[i + 1], f) if i < 4 else L[4]
    t.grid(hem, 10, 4, geo.but(shade=.80), smooth=75)
    if tear:
        _tear(t, at, *tear, H, W, sd)


def _spring(t, x, y, z0, z1, coil=True):
    """joint of two panels: bar in a spiral of wire"""
    if t.lod == 2:
        return
    t.rod((x, y, z0), (x, y, z1 + .04), .010, WIRE, 5)
    if coil and t.lod == 0:
        n = round((z1 - z0) / .115) * 5
        t.tube([(x + .018 * math.cos(k * 1.2566), y + .018 * math.sin(k * 1.2566), z0 + (z1 - z0) * k / n) for k in range(n + 1)], .0040, WIRE, 3)


def _basket_row(t, x0, n, z0, h, w, sd, ends=(True, True), tear=(), tone=(1, 1, 1), press=1.0):
    """n baskets of 1 m along x from x0, w deep, filled. tear: {(number, side of y): hole as in _basket_side}, False: another row stands there"""
    z1, W, tear = z0 + h, w / 2, dict(tear)
    for i in range(n):
        a, b = x0 + i, x0 + i + 1
        _basket_side(t, (a, -W), (b, -W), z0, z1, sd + i, tear.get((i, -1)), tone, press)
        if tear.get((i, 1)) is not False:
            _basket_side(t, (b, W), (a, W), z0, z1, sd + i + 7, tear.get((i, 1)), tone, press)
    if ends[0]:
        _basket_side(t, (x0, W), (x0, -W), z0, z1, sd + 20, None, tone, press)
    if ends[1]:
        _basket_side(t, (x0 + n, -W), (x0 + n, W), z0, z1, sd + 21, None, tone, press)

    def soil(u, v):                                             # the same height at both ends of a row, so that pieces fit
        x, y = u * n, (2 * v - 1)
        m = 1 - y ** 4
        if t.lod == 2:                                          # without hem: closed at the edge
            return (x0 + x, y * W, z1 + .08 * m * math.sin(math.pi * u))
        i = min(n - 1, int(x))
        q = x - i
        g = sd + i + (0 if y < 0 else 7)
        w = W - .022
        low = _dip(g) * math.sin(math.pi * q) * abs(y) ** 4
        if y > 0 and tear.get((i, 1)) is False:                 # goes on into the other row
            w, low = W + .09, .02 * abs(y)
        e = .022 * ((u == 0 and ends[0]) - (u == 1 and ends[1]))
        if u in (0, 1) and ends[int(u)]:
            low, m = _dip(sd + 20 + u) * math.sin(math.pi * v), 0      # down at the cloth, or one could look under it
        elif u == 0:
            e, low = -.14, .05
        return (x0 + x + e, y * w, z1 - .012 - low + m * (.045 + .05 * math.sin(2 * math.pi * x / n + 1) * math.sin(math.pi * u) + .06 * math.sin(math.pi * u) ** .5 + .03 * math.sin(2 * math.pi * x + y * 3) * abs(math.sin(math.pi * x))
                                                    + .016 * math.sin(x * 11 + sd) * math.sin(y * 7 + x * 3) * math.sin(math.pi * u)))
    t.grid(soil, n * 4, 8, EARTH, smooth=80)
    for i in range(n + 1):
        for s in (-1, 1):
            if (i or ends[0]) and (i < n or ends[1]):
                _spring(t, x0 + i, s * W, z0, z1, coil=i in (0, n))


def _spilt(t, x, y, a, h, r, z=0.0, d=None):
    """soil that has run out of a basket: half a cone against the wall at (x, y), falling towards the angle a; h high, r far; d = how deep it reaches back into the wall"""
    ph = t.rnd.uniform(0, 6)
    back = .05 if d is None else d
    with t.at(x, y, z, yaw=a):
        def f(u, v):
            b = (u - .5) * math.pi * 1.06
            k = (1 - v) * (1 + .13 * math.sin(3 * b + ph) + .07 * math.sin(7 * b + ph * 2))
            g = v ** 1.15 + .03 * math.sin(b * 11 + ph) * math.sin(math.pi * v)
            rough = .020 * math.sin(b * 6 + v * 9 + ph) * math.sin(math.pi * v) + .010 * math.sin(b * 17 - v * 23) * math.sin(math.pi * v)
            return (r * k * math.cos(b) - back, r * 1.15 * k * math.sin(b), h * g + rough - .02 * (1 - v))
        t.grid(f, 20, 9, EARTH, smooth=70)
        for i in range(12 if t.lod == 0 else 0):                # clods and stones have rolled furthest
            b, q = t.rnd.uniform(-1.3, 1.3), t.rnd.uniform(.72, 1.15)
            s = t.rnd.uniform(.010, .026)
            with t.at(r * q * math.cos(b) - back, r * 1.15 * q * math.sin(b), max(0, h * (1 - q)) + s * .3, yaw=i * 50):
                t.ball((0, 0, 0), s, EARTH.but(shade=.8) if i % 3 else CAST_, 7, squash=(1.3, 1, .75))


@model(3.0)
def basket_wall(t):
    """row of earth-filled wire baskets, 3 m long (x) and 1.1 m deep, 1.4 m high; pieces continue at x = +-1.5, corner: basket_corner"""
    t.fix = False                                               # all sheets face outwards
    _basket_row(t, -1.5, 3, -.02, 1.42, 1.06, 1, tear={(2, 1): (.55, .26, .20, .47), (0, -1): (.45, .18, .12, .30)})
    _spilt(t, .95, .60, 90, .40, .52)
    _spilt(t, -1.05, -.60, -90, .24, .34)
    weed(t, .45, -.20, 1.44, 8, .30)
    weed(t, -1.0, .25, 1.45, 6, .22, STRAW)
    weed(t, -1.35, -.62, 0, 8, .24, STRAW)
    t.solid([(x, y, z) for x in (-1.5, 1.5) for y in (-.58, .58) for z in (0, 1.45)])


@model(3.0)
def basket_wall_b(t):
    """high row of baskets, 3 m long: a second row on two thirds of the depth, 2.2 m high; continues at x = +-1.5"""
    t.fix = False                                               # all sheets face outwards
    _basket_row(t, -1.5, 3, -.02, 1.22, 1.30, 3, tear={(2, 1): (.50, .26, .20, .46)}, tone=(.80, .84, .80), press=1.45)
    with t.at(scale=(.965, 1, 1)):                              # the upper row ends a little earlier, its foot has sunk into the soil
        _basket_row(t, -1.5, 3, 1.15, 1.05, .80, 9, tear={(1, -1): (.52, .20, .12, .30)}, tone=(1.16, 1.15, 1.16))
    ph = t.rnd.uniform(0, 6)
    for s in (-1, 1) if t.lod < 2 else ():                      # soil pressed up round the foot of the upper row
        def ridge(u, v):
            x = -1.47 + 2.94 * u
            b = .055 * (1 - (2 * ((u * 3) % 1) - 1) ** 2)
            h = .085 + .030 * math.sin(x * 5 + ph + s) + .018 * math.sin(x * 13 + ph)
            return (-x * s, s * (.385 + b + .20 * (1 - v)), 1.185 + h * (v * v * (3 - 2 * v)) + .010 * math.sin(x * 19 + v * 6))
        t.grid(ridge, 30, 4, EARTH, smooth=75)
        with t.at(s * 1.425, 0, 1.17, yaw=0 if s > 0 else 180):
            t.grid(lambda u, v: (.075 - .10 * v, (u - .5) * .92, .03 + (.050 + .018 * math.sin(u * 17 + ph)) * v), 10, 2, EARTH, smooth=75)
    _spilt(t, 0, -.43, -90, .20, .19, z=1.20, d=.03)
    _spilt(t, 1.0, .75, 90, .36, .46)
    weed(t, -.5, .55, 1.20, 8, .3)
    weed(t, -.3, 0, 2.28, 8, .28)
    weed(t, 1.3, -.72, 0, 8, .26, STRAW)
    t.solid([(x, y, z) for x in (-1.5, 1.5) for y in (-.7, .7) for z in (0, 1.25)])
    t.solid([(x, y, z) for x in (-1.5, 1.5) for y in (-.45, .45) for z in (1.2, 2.25)])


@model(2.6)
def basket_corner(t):
    """corner of the basket wall: its rows continue at x = 1.5 (along x) and at y = 1.5 (along y), 1.4 m high"""
    t.fix = False                                               # all sheets face outwards
    _basket_row(t, -.53, 2, -.02, 1.42, 1.06, 5, ends=(True, True), tear={(0, 1): False, (1, 1): (.42, .24, .18, .44)})
    with t.at(0, .53, 0, yaw=90):
        _basket_row(t, 0, 1, -.02, 1.42, 1.06, 12, ends=(False, True), tone=(1.10, 1.08, 1.06))
    _spilt(t, 1.05, .60, 90, .36, .46)
    bucket(t, .74, 1.32, 0, fill=EARTH)
    shovel(t, (.84, 1.02, .05), (.57, 1.22, 1.12))
    weed(t, -.1, .1, 1.47, 9, .30)
    weed(t, -.60, -.62, 0, 9, .26, STRAW)
    t.solid([(x, y, z) for x in (-.55, 1.5) for y in (-.57, .57) for z in (0, 1.45)])
    t.solid([(x, y, z) for x in (-.57, .57) for y in (.5, 1.55) for z in (0, 1.45)])


# ------------------------------------------------------------ concrete and steel
def _chip(x, chips, w=.07):
    return max([max(0, 1 - abs(x - c) / w) * k for c, k in chips] or [0])


@model(2.1)
def barrier_block(t):
    """concrete road barrier, 2 m long (x), 0.81 m high, set end to end with tongue and groove"""
    notch = ((-.68, -.34), (.34, .68))
    chips = ((-.62, .060), (.21, .032), (.95, .11))
    X = [(-1.0, .012), (-.985, 0)] + [(x + o, 0) for q in notch for x in q for o in (-.001, .001)] + [(c + o, 0) for c, _ in chips for o in (-.06, -.03, -.008, .018, .045)] + [(-.93, 0), (-.96, 0), (.5, 0), (.47, 0), (.985, 0), (1.0, .012)]
    R, r = [], t.rnd
    if t.lod:
        chips, X = (), [(-1.0, 0), (1.0, 0)] + ([(x + o, 0) for q in notch for x in q for o in (-.001, .001)] if t.lod == 1 else [])
    for x, i in sorted(X):
        b = .095 if any(a < x < c for a, c in notch) else 0
        c, d = _chip(x, chips), _chip(x, ((-.95, .07), (.5, .045), (-.15, .03)) if t.lod == 0 else ())
        j = r.uniform(-.008, .008) if c else 0
        R.append([(x, y * (1 - i * 3), z) for y, z in ((-.30 + d, b), (.30, b), (.30, .11), (.14, .33), (.088, .775), (.062 - c * .3 + j, .81 - c), (-.062, .81 - c * .45 + j), (-.088, .775 - c * .2), (-.14, .33), (-.30 + d * .7, .11))])
    low = [[p if k in (0, 1, 2, 9) else (p[0], p[1] + ((r_[2][1] if k == 3 else r_[9][1]) - p[1]) * .62, r_[2][2] + .22 * .38) for k, p in enumerate(r_) if k in (0, 1, 2, 3, 8, 9)] for r_ in R]
    t.loft(low, OLDCONC.but(shade=.86), smooth=28)
    t.loft([[(*q[3][:2], .33), *q[4:8], (*q[8][:2], .33), (q[8][0], low[i][4][1], low[i][4][2]), (q[3][0], low[i][3][1], low[i][3][2])] for i, q in enumerate(R)], OLDCONC, smooth=28)
    # tongue and groove, both with slanting sides, so that the blocks find each other
    t.loft([[(.985 + o, s * (.060 - o * .55), z) for s, z in ((-1, z0 + o * .7), (1, z0 + o * .7), (1, z1 - o), (-1, z1 - o))] for z0, z1 in ((.10, .58),) for o in (0, .058)], OLDCONC.but(shade=.95), smooth=0)
    with t.on((-1.002, 0, 0), (0, -1, 0), (0, 0, 1)):
        if t.lod < 2:
            g = [(-.066, .09), (.066, .09), (.066, .60), (-.066, .60)]
            k = [(a * .55, .345 + (b - .345) * .90) for a, b in g]
            for i in range(4):                                  # seen from outside the groove gets darker inwards
                j = (i + 1) % 4
                t.poly([(*g[i], .001), (*g[j], .001), (*k[j], .001), (*k[i], .001)], OLDCONC.but(shade=(.75, .5, .34, .5)[i]))
            t.poly([(*p, .001) for p in k], OLDCONC.but(shade=.30))
    for s in t.sides():
        t.decal("stripes_rw", (0, .1135, .555), (-1, 0, 0), (0, -.052, .442), 1.86, .30, lift=.0015)
        if t.lod:
            continue
        with t.on((0, .1138, .555), (-1, 0, 0), (0, -.052, .442)):      # the coat has gone first at its edges and where bumpers have been
            for i in range(30):
                e = (1, -1)[i % 2]
                x, y, a, b = r.uniform(-.92, .92), e * r.uniform(.146, .156), r.uniform(.02, .10), r.uniform(.008, .026)
                if i > 23:
                    x, y, a, b = (i % 2 * 2 - 1) * r.uniform(.91, .945), r.uniform(-.13, .13), r.uniform(.015, .035), r.uniform(.03, .07)
                t.poly([(x + a * q * math.cos(k * .5236), y + b * q * math.sin(k * .5236), .0022) for k, q in ((k, r.uniform(.5, 1.1)) for k in range(12))], OLDCONC.but(shade=r.uniform(.93, 1)))
        up = (0, -.052, .442)
        for i, (n, x, z, w, h) in enumerate((("m_scuff", -.45, .50, .9, .12), ("m_scuff", .55, .58, .7, .08), ("run_rust", -.585, .66, .13, .24), ("run_rust", .46, .67, .11, .20), ("m_nass", .05, .68, .5, .20))):
            t.decal(n, (x, .1135 - (z - .555) * .1176, z), (-1, 0, 0), up, w, h, lift=.004 + .0006 * i)
        t.decal("m_dreck", (0, .302, .05), (-1, 0, 0), (0, 0, 1), 1.9, .10, lift=.003)
        t.decal("m_scuff", (.35, .22, .22), (-1, 0, 0), (0, -.16, .22), .8, .12, lift=.003)
    for x in (-.52, .52):
        t.tube([(x - .065, 0, .79), (x - .06, 0, .86), (x + .06, 0, .865), (x + .065, 0, .79)], .010, RUST, 7, bend=.03)
    for s, zz in ((-1, (.655, .70)), (1, (.635, .68))) if t.lod < 2 else ():      # loops of both blocks lie over each other, a pin goes through them
        for z in zz:
            t.tube([(s * .97, -.045, z), (s * 1.045, -.045, z), (s * 1.075, 0, z), (s * 1.045, .045, z), (s * .97, .045, z)], .0075, RUST, 6, bend=.03)
    if t.lod == 0:
        t.tube([(1.046, 0, .56), (1.046, 0, .76), (1.046, .05, .785)], .009, RUST, 7, bend=.02)
        for y, a in ((-.015, .05), (.030, .02)):                # reinforcement in the broken corner
            t.tube([(.86, y, .735), (.95, y, .742), (.985 + a * .3, y + .01, .775 + a)], .006, RUST, 5, bend=.03)
        for i in range(7):                                      # what broke off there
            a = i * 2.1
            with t.at(.93 + .10 * math.cos(a), .42 + .09 * math.sin(a), .008, yaw=a * 50, pitch=20):
                t.box(-.022, .016 + .004 * i, -.014, .016, -.012, .014, OLDCONC.but(shade=.9), e=.007)
    for s in (-1, 1):
        drift(t, lambda u, v: (-1.02 + 2.04 * u, s * (.44 + .07 * math.sin(u * 9 + s) - .20 * v), .075 * v * (.6 + .4 * math.sin(u * 7 + s * 2))), 16, 3)
    weed(t, .2, .33, 0, 7, .17, STRAW)
    weed(t, -.9, -.34, 0, 6, .14)


@model(1.9)
def hedgehog(t):
    """obstacle of three steel beams, 1.25 m high, stands on any three of its six ends; somebody dries socks on it"""
    L = 1.05
    c, s3 = V((0, 0, L * .577 + .02)), 1 / math.sqrt(3)
    E = [V((math.sqrt(2 / 3) * math.cos(a), math.sqrt(2 / 3) * math.sin(a), s3)) for a in (.2, .2 + 2.0944, .2 + 4.18879)]
    weld = RUST.but(shade=.55)
    for i in range(3):
        d, n, e = E[i], E[(i + 1) % 3], E[(i + 2) % 3]
        o = c + n * .078
        ibeam(t, o - d * L, o + d * L, n, .15, .14)
        t.solid([o + d * L * k + E[(i + j) % 3] * q * .08 for k in (-1, 1) for j in (1, 2) for q in (-1, 1)])
        with t.on(c + n * .158, e, d):                          # gusset with bolts on the joint, welded all round
            q = [(-.17, -.19), (.17, -.19), (.17, .06), (.05, .19), (-.17, .19)]
            t.plate(q, .018, RUST, e=.005)
            if t.lod == 0:
                t.tube([(x, y, .004) for x, y in q], .010, weld, 5, closed=True)
                for x, y in ((-.125, -.14), (-.125, 0), (-.125, .14), (-.035, -.14), (-.035, .14), (.045, -.14), (.125, -.14), (.045, .13)):
                    with t.at(x, y, .018):
                        t.turn([(.027, 0), (.027, .004), (0, .004)], RUST.but(shade=.7), 10, caps=False)
                        t.bolts([(0, 0)], .019, DARK, h=.020)
    for k in range(3):
        heap(t, *(c + E[(k + 1) % 3] * .078 - E[k] * L).xy, .26, .22, .10)
    # washing line between two ends, socks with pegs
    a, b = (c + E[(k + 1) % 3] * .078 + E[k] * (L - .10) + V((0, 0, .09)) for k in (0, 2))
    line = hang(a, b, .07, 8)
    t.tube(line, .005, ROPE, 4)
    for k in (0, 2):                                            # twice round the beam
        o, n, e = c + E[(k + 1) % 3] * .078 + E[k] * (L - .10), E[(k + 1) % 3], E[(k + 2) % 3]
        for q in (0, .016):
            t.tube([o + E[k] * q + n * (x * .081) + e * (y * .076) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], .007, ROPE, 5, closed=True)
    for j, (u, st) in enumerate(((.16, REDSOCK), (.37, WHITESOCK), (.58, REDSOCK), (.79, S("burlap", (.07, .11, .24), wear=0, scale=.5)))):
        p = a.lerp(b, u) - V((0, 0, .28 * u * (1 - u)))
        d = (b - a).normalized()
        sock(t, p, d, st, j * 3.1)


def sock(t, p, d, st, ph=0):
    """knitted sock pegged to a line at p that runs along d: cuff, heel and a toe of another colour, a little twisted by the wind"""
    if t.lod == 2:
        return
    p, d = V(p), V((d[0], d[1], 0)).normalized()
    f = V((-d.y, d.x, 0))
    d = (d * math.cos(.25 * math.sin(ph)) + f * math.sin(.25 * math.sin(ph))).normalized()
    f = V((-d.y, d.x, 0))
    rows = ((0, -.01, .050, .010, 0), (0, -.05, .047, .016, 0), (.002, -.055, .043, .016, 0), (.0, -.15, .042, .019, 0), (.006, -.215, .046, .022, .15), (.030, -.262, .056, .024, .75), (.085, -.290, .042, .023, 1.25),
            (.140, -.318, .038, .020, 1.25), (.147, -.321, .037, .020, 1.25), (.180, -.338, .028, .014, 1.25), (.196, -.346, .010, .006, 1.25))
    R = [[p + d * (x + w * math.cos(a) * math.cos(k)) + V((0, 0, z + w * math.cos(a) * math.sin(k))) + f * (h * math.sin(a) + .02 * math.sin(z * 11 + ph)) for a in (-i * math.pi / 5 for i in range(10))] for x, z, w, h, k in rows]
    other = WHITESOCK if st is not WHITESOCK else REDSOCK
    for a, b, s in ((0, 2, other), (2, 7, st), (7, 10, other)):
        t.loft(R[a:b + 1], s, smooth=75, caps=(False, b == 10))
    for s in (-1, 1):                                           # peg
        t.box(*sorted((p.x + s * .016, p.x + s * .004)), p.y - .007, p.y + .007, p.z - .045, p.z + .035, WOOD, e=.002)


@model(3.0)
def hedgehog_b(t):
    """wooden rider: crossed pointed stakes on a beam, 3 m, with wire"""
    r = random.Random(4)                                        # the same stakes in all LODs
    log(t, (-1.5, 0, .72), (1.5, 0, .72), .09, .08, rings=2)
    near = {-1: [], 1: []}
    for i in range(6):
        for s in (-1, 1):
            x = -1.25 + .5 * i + s * .05 + r.uniform(-.05, .05)
            k, dx, R = r.uniform(.86, 1.12), r.uniform(-.07, .07), r.uniform(.038, .050)
            broken = (i, s) == (3, 1)
            a = V((x - dx, -s * .62 * r.uniform(.94, 1.06), 0))
            d = (V((x, 0, .72)) - a).normalized()               # all go through the beam
            b = a + d * (1.80 * k if not broken else 1.25)
            log(t, a, b, R * 1.08, R, TIMBER2, 7, bow=r.uniform(-.015, .015))
            if t.lod < 2:
                if broken:                                      # splinters
                    for j in range(5):
                        w = V((math.cos(j * 1.25), math.sin(j * 1.25) * .6, .2)) * R * .55
                        t.rod(b + w - d * .03, b + w * 1.2 + d * (.05 + .05 * (j * 7 % 3)), .014, WOOD, 4, r2=.002, caps=False)
                else:                                           # hewn with an axe: four flat cuts
                    u = d.orthogonal().normalized()
                    w = d.cross(u)
                    t.begin()
                    e = b + d * r.uniform(.15, .21)
                    P = [b - d * (.02 + .03 * (j % 2)) + (u * math.cos(j * 1.0472 + i) + w * math.sin(j * 1.0472 + i)) * R * .97 for j in range(6)]
                    for j in range(6):
                        t.poly([P[j], P[(j + 1) % 6], e], WOOD.but(shade=1 if j % 2 else .85), grain=d, smooth=0)
                    t.end()
            near[s].append((a, d, R, (b - a).length))
            if s == 1:
                cross(t, (x, 0, .72), (1, 0, 0), .088, a + d * ((.72 - a.z) / d.z), d, R, 1)
            else:
                lash(t, (x, 0, .72), (1, 0, 0), .088, .045, 2)
    for s, h in ((-1, 1.22), (1, 1.20), (1, .98)):              # wire, wound once round each stake
        P, last = [], None
        for a, d, R, l in near[s]:
            z = h + r.uniform(-.05, .05)
            c = a + d * (z / d.z)
            if (c - a).length > l - .05:
                continue
            y = V((0, s, 0)) - d * d.y * s
            y.normalize()
            if last is not None:
                P.append(last.lerp(c, .5) + y * (R + .01) + V((0, 0, -r.uniform(.03, .08))))
            P.append(c + y * (R + .008))
            last = c
            if t.lod == 0:
                v = d.cross(y)
                t.tube([c + (y * math.cos(j * .898) + v * math.sin(j * .898)) * (R + .007) + d * .012 * (j / 7 - .5) for j in range(8)], .006, RWIRE, 4)
        P = smooth_line(P, 4 if t.lod == 0 else 1)
        P += [P[-1] + V((.07, s * .03, -.04)), P[-1] + V((.10, s * .05, -.16)), P[-1] + V((.06, s * .04, -.27))]
        barbed(t, P)
    for x, y in ((-1.2, .55), (.35, -.62), (1.3, .5)):
        weed(t, x, y, 0, 8, .24, STRAW)


def barbs(t, c, d, st, r=.028):
    """four points of a barb wound round the wire at c, d = its direction"""
    k = d.orthogonal().normalized()
    a = t.rnd.uniform(0, 3)
    k = k * math.cos(a) + d.cross(k) * math.sin(a)
    for w, o in ((k, .006), (d.cross(k), -.006)):
        q = [c - w * r - d * .012 + d * o, c - d * .0045 + d * o, c + w * r + d * .012 + d * o, c + d * .0045 + d * o]
        t.poly(q, st)
        t.poly(q[::-1], st)


def barbed(t, P, every=.22, r=.0045, st=RWIRE):
    """wire with barbs (LOD 0)"""
    strand(t, P if t.lod < 2 else [P[0], P[-1]], r, st)
    if t.lod:
        return
    t.begin()
    acc = every / 2
    for a, b in zip(P[:-1], P[1:]):
        a, b = V(a), V(b)
        L = (b - a).length
        while acc < L:
            barbs(t, a.lerp(b, acc / L), (b - a).normalized(), st)
            acc += every
        acc -= L
    t.end()


def _cut(F, p, n):
    """cuts a convex body (faces = (points, kind)) with the plane through p and takes away the side of n; the new face has the kind 1"""
    out, rim = [], []
    for q, kind in F:
        r = []
        for a, b in zip(q, q[1:] + q[:1]):
            i, j = (a - p).dot(n), (b - p).dot(n)
            if i <= 0:
                r.append(a)
            if i * j < 0:
                r.append(a.lerp(b, i / (i - j)))
                rim.append(r[-1])
        if len(r) > 2:
            out.append((r, kind))
    if len(rim) > 2:
        c = sum(rim, V((0, 0, 0))) / len(rim)
        u = n.orthogonal().normalized()
        w = n.cross(u)
        rim.sort(key=lambda a: math.atan2((a - c).dot(w), (a - c).dot(u)))
        r = [a for i, a in enumerate(rim) if (a - rim[i - 1]).length > 1e-4]
        if len(r) > 2:
            out.append((r, 1))
    return out


def _fracture(t, q, st):
    """broken concrete in the outline q: rough, with pebbles in it"""
    from mathutils.geometry import delaunay_2d_cdt
    n = (q[1] - q[0]).cross(q[2] - q[0]).normalized()
    if t.lod:
        t.poly(q, st.but(shade=st.shade * .82))
        return
    r, c = t.rnd, sum(q, V((0, 0, 0))) / len(q)
    u = n.orthogonal().normalized()
    w = n.cross(u)
    O = [a.lerp(b, i / k) for a, b in zip(q, q[1:] + q[:1]) for k in (max(1, round((b - a).length / .05)),) for i in range(k)]
    O2 = [V(((a - c).dot(u), (a - c).dot(w))) for a in O]
    size = max(a.length for a in O2)
    I, s = [], .036
    m = int(size / s) + 1
    for i in range(-m, m + 1):
        for j in range(-m, m + 1):
            p = V(((i + (j % 2) * .5 + r.uniform(-.3, .3)) * s, (j + r.uniform(-.3, .3)) * s * .87))
            if all((b - a).x * (p - a).y - (b - a).y * (p - a).x > .010 * (b - a).length for a, b in zip(O2, O2[1:] + O2[:1])):
                I.append(p)
    W, _, T, *_ = delaunay_2d_cdt([p.to_2d() for p in O2 + I], [], [list(range(len(O2)))], 1, 1e-5)
    D = [0 if i < len(O2) else r.choice((.002, .006, .011, .016)) * min(1, size / .09) for i in range(len(W))]
    P = [c + u * p.x + w * p.y - n * D[i] for i, p in enumerate(W)]
    t.begin()
    for f in T:
        f = [P[i] for i in f]
        if (f[1] - f[0]).cross(f[2] - f[0]).dot(n) < 0:
            f = f[::-1]
        t.poly(f, st.but(shade=st.shade * r.uniform(.78, .88)), smooth=25)
    t.end()
    for i in r.sample(range(len(I)), min(len(I), 5, int(size * 45))):
        a = P[len(O2) + i]
        with t.at(*a, yaw=r.uniform(0, 360)):
            t.ball((0, 0, 0), r.uniform(.009, .016), S("cast", r.choice(((.30, .27, .22), (.22, .22, .21), (.42, .33, .22))), wear=0), 7, squash=(1.3, 1, .8))


def _tooth(t, x, y, w, h, yaw=0, tilt=0, st=OLDCONC, sd=0, breaks=(), marks=()):
    """truncated pyramid on an upright foot, cast in one piece, with the seams of its formwork. breaks: (corner 0-3, at its top or foot, depth in m) knocked off;
    marks: (side 0-3, decal, width)"""
    foot, top, r = .16, .36, t.rnd
    half = lambda z: w / 2 * (1 if z < foot else 1 - (1 - top) * (z - foot) / (h - foot))      # noqa: E731
    with t.at(x, y, -.03, yaw=yaw, pitch=tilt, roll=tilt * .4):
        def ring(a, z, m=.035):
            return [V((c * p, s * q, z)) for c, s, f in ((1, 1, 0), (-1, 1, 1), (-1, -1, 0), (1, -1, 1)) for p, q in (((a, a - m), (a - m, a)) if not f else ((a - m, a), (a, a - m)))]
        R = [ring(a, z) for a, z in ((half(0), -.12), (half(0), foot), (half(h - .022), h - .022), (half(h) - .016, h))]
        F = [([A[i], A[(i + 1) % 8], B[(i + 1) % 8], B[i]], 0) for A, B in zip(R[:-1], R[1:]) for i in range(8)] + [(R[-1], 0), (R[0][::-1], 0)]
        planes, rods = [], []
        for i, (k, above, deep) in enumerate(breaks if t.lod < 2 else ()):
            a = math.radians(45 + 90 * k)
            o, side = V((math.cos(a), math.sin(a), 0)) * 2 ** .5, V((-math.sin(a), math.cos(a), 0))
            z = h if above else foot
            C = o * (half(z) - .02) + V((0, 0, z))
            for j in range(3 if t.lod == 0 else 1):             # three planes, askew to each other
                n = (o * (.53, .40, .66)[j] + side * (0, .45, -.50)[j] + V((0, 0, (1, 1.2, .85)[j] if above else (.10, .22, .02)[j]))).normalized()      # steeper than the edge, or it would go all the way down
                p = C - n * deep * (1, .93, .90)[j]
                planes.append((p, n))
                F = _cut(F, p, n)
            rods.append((C - planes[-1][1] * deep * 1.1, o.normalized(), side, above and deep > .10))
        t.begin()
        for q, kind in F:
            if not kind:
                t.poly(q, st, seed=sd)
        t.end()
        for q, kind in F:
            if kind:
                _fracture(t, q, st)
        sound = lambda p, o=.02: all((p - a).dot(n) < -o for a, n in planes)      # noqa: E731
        for s in range(4) if t.lod == 0 else ():
            turned = lambda p: V(((p.x, -p.y, -p.x, p.y)[s], (p.y, p.x, -p.y, -p.x)[s], p.z))      # noqa: E731
            face = lambda yy, z, o=0: V((half(z) + o, yy, z + o * .5))      # noqa: E731
            with t.at(yaw=s * 90):
                up = face(0, h) - face(0, foot)
                t.begin()
                for k in range(1, 5):                           # fins where the boards of the formwork met, broken off in places
                    z = foot + (h - foot) * (k / 5 + .02 * math.sin(k * 3 + sd + s))
                    a = half(z) - .035
                    m = int(a / .05)
                    for i in range(m):
                        y0, y1 = -a + 2 * a * i / m, -a + 2 * a * (i + 1) / m
                        if r.random() < .10 or not (sound(turned(face(y0, z))) and sound(turned(face(y1, z)))):
                            continue
                        q = [face(y0, z - .004), face(y1, z - .004), face(y1, z, .0028), face(y0, z, .0028)]
                        t.poly(q, st.but(shade=st.shade * .84))
                        t.poly([q[3], q[2], face(y1, z + .004), face(y0, z + .004)], st)
                t.end()
                for yy, f in ((-.42, .32), (.42, .32), (0, .78)):      # holes of the ties, they rust
                    z = f * h
                    p = face(yy * half(z), z, .0015)
                    if not sound(turned(p), .03):
                        continue
                    with t.on(p, (0, 1, 0), up):
                        t.poly([(.014 * math.cos(i * .785), .014 * math.sin(i * .785), 0) for i in range(8)], st.but(shade=.20))
                        t.tube([(.017 * math.cos(i * .785), .017 * math.sin(i * .785), 0) for i in range(8)], .0035, st.but(shade=.85), 3, closed=True)
                    t.decal("run_rust", p - up.normalized() * .085, (0, 1, 0), up, .055, .17, lift=.0055)
                a = half(foot)
                for i, (n, yy, z, ww, hh) in enumerate((("m_dreck", 0, foot + .095, a * 1.58, .20), ("m_nass", a * .15 * math.cos(sd + s), .80 * h, half(.95 * h) * 1.6, .30 * h), ("y_moss", -a * .35 * math.cos(s * 2 + sd), .25, a * .8, .13))):
                    if all(sound(turned(face(yy + e * ww * .45, z)), .0) for e in (-1, 1)):
                        t.decal(n, face(yy, z), (0, 1, 0), up, ww, hh, lift=.0035 + .0006 * i)
                if all(sound(turned(V((a, e * a * .9, .09)))) for e in (-1, 1)):
                    t.decal("m_dreck", (a, 0, .09), (0, 1, 0), (0, 0, 1), a * 1.9, .15, lift=.003)
        for s, name, ww in marks:
            with t.at(yaw=s * 90):
                z = .56 * h
                t.decal(name, (half(z), 0, z), (0, 1, 0), (half(h) - half(foot), 0, h - foot), ww, lift=.0065)
        t.tube([(-.07, .0, h - .08), (-.065, .0, h + .07), (.065, 0, h + .075), (.07, 0, h - .08)], .012, RUST, 8, bend=.04)
        for c, o, side, big in rods if t.lod == 0 else ():      # bent reinforcement looks out of the break
            for k in (-1, 1) if big else ():
                q = c + side * k * .035 - o * .03 - V((0, 0, .03))
                t.tube([q, q + o * .07 + V((0, 0, .05)), q + o * (.13 + .02 * k) + side * .03 * k + V((0, 0, .045 + .02 * k))], .0065, RUST, 6, bend=.03)
        t.solid([p for q in (R[0], R[1], R[-1]) for p in q])


@model(3.9)
def dragon_teeth(t):
    """group of three concrete teeth against vehicles, 3.8 m along x, for rows with 1.3 m between the teeth; somebody has painted a smile on one"""
    t.fix = False                                               # closed bodies
    _tooth(t, -1.30, .10, 1.10, .98, 4, -4, sd=1, breaks=((3, 1, .15), (0, 0, .045)), marks=((0, "n1", .22),))
    _tooth(t, .02, -.14, 1.06, 1.10, -9, 2, OLDCONC.but(shade=.90), sd=2.3, breaks=((1, 1, .13), (3, 0, .05)), marks=((1, "f_zahn", .40), (3, "n2", .24)))
    with t.at(0, 0, -.10):
        _tooth(t, 1.34, .08, 1.12, .94, 16, 13, OLDCONC.but(shade=.96), sd=4.1, breaks=((0, 1, .17), (2, 1, .06)), marks=((3, "n3", .22),))
    for x, y, rx, ry, h in ((-1.3, .1, .84, .80, .13), (0, -.14, .80, .78, .11), (1.45, .08, .88, .82, .24)):
        heap(t, x, y, rx, ry, h, nu=18, nv=4)
    for a in range(9 if t.lod == 0 else 0):                     # what broke off
        q = .020 + .010 * (a % 4)
        with t.at(1.62 + .30 * math.cos(a * 2.3) + .04 * a, .84 + .13 * math.sin(a * 2.3), q * .4, yaw=a * 77, pitch=a * 31):
            F = [([V(p) * q for p in f], 0) for f in (((-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)), ((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)), ((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)),
                                                     ((-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1)), ((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)), ((-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1)))]
            for n in ((1, .8, .5), (-.7, .9, .8), (.4, -1, .9), (-.9, -.6, -.3)):
                n = (V(n) + V([t.rnd.uniform(-.3, .3) for _ in range(3)])).normalized()
                F = _cut(F, n * q * .95, n)
            for f, k in F:
                t.poly(f, OLDCONC.but(shade=.85 if k else 1))
    for x, y in ((-.68, .52), (.62, -.66), (1.95, -.3), (-1.98, -.25)):
        weed(t, x, y, 0, 8, .30, STRAW if x < 0 else LEAF)


@model(3.6)
def dragon_teeth_c(t):
    """three cast four-legged breakwater blocks, 1.5 m, for the shore; the third lies hooked into the legs of the others"""
    D = [V(d).normalized() for d in ((0, 0, 1), (.943, 0, -.333), (-.471, .816, -.333), (-.471, -.816, -.333))]
    n, prof = (24, 12, 6)[t.lod], ((.18, .30, .42, .58, .745, .785, .797) if t.lod == 0 else (.42, .78) if t.lod == 1 else (.79,))

    def tetra(x, y, z, yaw, pitch, roll, s=1.0, dark=1.0, sd=0):
        with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll, scale=s):
            for g, d in enumerate(D):
                o = [e for e in D if e is not d]
                u = (o[0] - d * o[0].dot(d)).normalized()       # the same angles for all legs, so that their seams fit
                w = d.cross(u)
                t.begin()
                rows, hurt = [], set()
                j0 = int(sd * 7 + g * 11) % n
                for j in range(n):
                    e = u * math.cos(2 * math.pi * j / n) + w * math.sin(2 * math.pi * j / n)
                    base = lambda q: .262 - .078 * q - (.026 if q > .79 else .006 if q > .78 else 0)      # noqa: E731
                    lo, hi = .0, .5
                    for _ in range(24):                         # where the leg meets its neighbours
                        q = (lo + hi) / 2
                        p = d * q + e * (base(q) + .05)
                        lo, hi = (lo, q) if all((d - f).dot(p) > 0 for f in o) else (q, hi)
                    R = [(hi, base(hi) + .05)] + [(max(q, hi + .02 * (i + 1)), 0) for i, q in enumerate(prof)]
                    R = [(q, base(q) + .05 * math.exp(-((q - hi) / .085))) for q, _ in R]
                    k = (j - j0) % n
                    if t.lod == 0 and k < (5, 3, 4, 6)[g]:      # a piece has broken out of the rim
                        m = .6 + .5 * math.sin(k * 2.7 + g)
                        R[-3:] = [(.745 - .055 * m, R[-3][1] + .001), (.770 - .045 * m, R[-2][1] * (.90 - .05 * m)), (.797, R[-1][1] * (.80 - .10 * m))]
                        hurt |= {j, (j - 1) % n}
                    rows.append([d * q + e * r for q, r in R])
                for i in range(len(prof)):
                    for j in range(n):
                        q = [rows[j][i], rows[(j + 1) % n][i], rows[(j + 1) % n][i + 1], rows[j][i + 1]]
                        bad = j in hurt and i >= len(prof) - 2
                        v = [(j / n, q[0].dot(d)), ((j + 1) / n, q[1].dot(d)), ((j + 1) / n, q[2].dot(d)), (j / n, q[3].dot(d))]
                        low = min((t.m @ p).z for p in q)
                        t.poly(q, OLDCONC.but(shade=dark * (.74 if bad else .70 if low < .09 else .86 if low < .20 else 1)), uv=[(a * 2 + s + g * .37, b / .825 + sd * 3) for a, b in v], smooth=20 if bad else 75)
                c = sum((r_[-1] for r_ in rows), V((0, 0, 0))) / n
                for j in range(n):
                    t.poly([rows[j][-1], rows[(j + 1) % n][-1], c], OLDCONC.but(shade=dark * .92), uv=[(p.dot(u) + .5, p.dot(w) + .5) for p in (rows[j][-1], rows[(j + 1) % n][-1], c)], smooth=30)
                t.end()
                t.solid([r_[i] for r_ in rows[::max(1, n // 6)] for i in (0, -1)])
    tetra(-.88, 0, .20, 20, 0, 0, sd=1)
    tetra(.84, .15, .17, 75, 5, 0, dark=.92, sd=2.4)
    tetra(-.02, .11, .475, 203.6, 140.2, -53.9, .95, dark=.97, sd=3.1)
    for x, y, a, name in ((-.88, 0, 215, "n7"), (.86, .15, 40, "n8")):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        t.decal(name, (x + .22 * c, y + .22 * s, .68), (-s, c, 0), (0, 0, 1), .25, bend=True, lift=.003)
    for x, y, at in ((-.88, 0, (130, 215)), (.84, .15, (320, 50))) if t.lod == 0 else ():      # green up to where the tide stands
        for a in at:
            c, k = math.cos(math.radians(a)), math.sin(math.radians(a))
            t.decal("y_moss", (x + .36 * c, y + .36 * k, .22), (-k, c, .1 * math.sin(a)), (-.5 * c, -.5 * k, 1), .46, .20, bend=True, lift=.003)
    for x, y, r in ((-.88, 0, .95), (.84, .15, .95)):
        heap(t, x, y, r * .98, r * .92, .10, nu=20, nv=4)
    weed(t, -.1, -.95, 0, 9, .3, STRAW)
    weed(t, .25, 1.0, 0, 8, .26)


# ------------------------------------------------------------ wire
def _picket(t, x, y, h=1.10, lean=(0, 0), eyes=(.05, .50, .955)):
    """screw picket: bar with eyes for the wire"""
    q = lambda z: (x + lean[0] * z / h, y + lean[1] * z / h, z)      # noqa: E731
    t.rod((x, y, -.03), q(h), .015, RUST, 7)
    for z in eyes if t.lod == 0 else ():
        p = q(z)
        t.tube([(p[0] + .034 * math.cos(a), p[1] + .014 * a / 6.3, p[2] + .034 * math.sin(a)) for a in (i * math.pi / 4 for i in range(9))], .007, RUST, 4)


def _coil(t, x0, x1, y, z, r, turns, n=28, st=ZINC, barb=7, pack=1.0, tail=(), hand=1, lean=.43):
    """coil of barbed wire: round springy turns that begin and end at their lowest point; lean > .4: each is clipped to the next at five points
    in two turns. hand -1: wound the other way round; two of different hand cross each other in lozenges, as in real wire rolls. barb: every so many points; pack > 1: closer together towards x1; tail: points the wire goes on to"""
    turns, n = ((turns, n), (max(3, round(turns * .6)), 12), (max(2, round(turns * .36)), 7))[t.lod]
    ph = t.rnd.uniform(0, 6)

    def at(a):
        u = a / turns
        e = max(0, min(1, 5 * u, 5 * (1 - u)))                  # the ends fit to the next piece
        k = 1 + e * (.020 * math.sin(a * 2.1 + ph) + .014 * math.sin(a * 5.3 + ph))
        w = (x1 - x0) * pack * max(.02, 1 - u) ** (pack - 1) / turns
        b = 2 * math.pi * a - math.pi / 2
        return V((x0 + (x1 - x0) * (1 - (1 - u) ** pack) + e * w * (lean * math.cos(5 * math.pi * a) + .10 * math.sin(a * 1.9 + ph)), y + hand * r * k * math.cos(b), z + .005 + r * k * (1 + math.sin(b))))
    P = [at(i / n) for i in range(turns * n + 1)]
    strand(t, P + list(tail), (.0050, .007, .012)[t.lod], st)
    if t.lod == 0:
        t.begin()
        for i in range(2, len(P) - 1, barb):
            barbs(t, P[i], (P[i + 1] - P[i]).normalized(), st, .034)
        t.end()
        for m in range(2, int((turns - 1) / .4), 2) if lean > .4 else ():            # clips
            a, b = at(m * .4), at(m * .4 + 1)
            if (a - b).length < .05:
                d = (at(m * .4 + .01) - at(m * .4 - .01)).normalized()
                t.rod((a + b) / 2 - d * .010, (a + b) / 2 + d * .010, .5 * (a - b).length + .006, RWIRE, 5)
    return at


def wound(t, x, y, z, r, n=4, pitch=.011, st=RWIRE, w=.0035):
    """wire wound tight round an upright bar"""
    if t.lod == 0:
        t.tube([(x + r * math.cos(a), y + r * math.sin(a), z + pitch * a / 6.283) for a in (i * math.pi / 4 for i in range(n * 8 + 1))], w, st, 3)


@model(4.0)
def wire_coil(t):
    """barbed wire obstacle: one coil of 0.95 m on screw pickets, 4 m along x; pieces continue at x = +-2, end: wire_end"""
    at = _coil(t, -2, 2, 0, .0, .47, 11, lean=.10)
    _coil(t, -2, 2, 0, .0, .475, 11, lean=-.10, hand=-1)
    for x in (-1.0, 1.0):
        _picket(t, x, 0, 1.12, (.03 * x, .02))
        wound(t, x * 1.026, .017, .925, .019)
        wound(t, x, 0, .03, .019)
    for z, s in ((.955, .02), (.05, .0)):                       # tension wires along the top and the ground, through the eyes
        for a, b in ((-2, -1.02), (-1.02, 1.02), (1.02, 2)):
            barbed(t, hang((a, .015, z), (b, .015, z), s * (b - a) / 2, 4), .28)
    for i in range(11) if t.lod == 0 else ():             # the turns hang on them
        p = at(i + .5)
        t.rod((p.x, .006, p.z - .012), (p.x, .012, .962), .009, RWIRE, 4)


@model(1.6)
def wire_end(t):
    """end of a wire_coil row, 1.2 m: the coil is pushed together and tied to a post with a warning sign; the row goes on at x = -0.6 (yaw 180 for the other end)"""
    X = .32
    at = _coil(t, -.6, .29, 0, 0, .47, 9, pack=1.5, tail=[(X + .030 * math.cos(a), .030 * math.sin(a), .010 + .0019 * a) for a in (i * math.pi / 4 for i in range(4, 40))] if t.lod == 0 else ())
    t.rod((X, 0, -.05), (X + .01, 0, 1.46), .022, RUST, 9, e=.003)
    if t.lod == 0:
        t.turn([(.0, 0), (.055, 0), (.055, .008), (.0, .008)], RUST, 12)
        for a in (.13, .37, .63, .87):                          # the last turn is tied to the post all the way up
            p = at(8 + a)
            q = V((X + .006 * p.z, 0, p.z + .02))
            t.tube([p, p.lerp(q, .5) + V((0, 0, .01)), q + V((-.02, .02, 0))], .0035, RWIRE, 3)
            wound(t, q.x, 0, q.z - .02, .0255, 4)
            t.rod(p - V((0, 0, .012)), p + V((0, 0, .012)), .009, RWIRE, 4)
        wound(t, X + .006, 0, .93, .026, 7)
    barbed(t, hang((-.6, .015, .955), (X, .02, .955), .012, 4), .24)
    barbed(t, hang((-.6, .015, .05), (X, .02, .05), .0, 3), .24)
    for i in (1, 3, 5) if t.lod == 0 else ():
        p = at(i + .5)
        t.rod((p.x, .006, p.z - .012), (p.x, .012, .962), .009, RWIRE, 4)
    for s in (-1, 1):                                           # held by two wires below the sign
        a, b = V((X + .01, 0, .88)), V((.97, s * .46, .10))
        strand(t, [a, b], .0055, RWIRE)
        t.rod(b + V((.035, s * .025, -.16)), b + V((-.015, -s * .010, .07)), .017, RUST, 7)
        wound(t, b.x, b.y, b.z - .01, .019, 3)
        wound(t, a.x, 0, .88 + s * .025, .026, 3)
    with t.at(X + .010, 0, 1.19, roll=4):                       # sheet metal, clamped to the post
        with t.on((.027, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate(rect(-.20, .20, -.235, .20, .025, 2), .004, S("paint", (.60, .57, .49), wear=.8), e=.0015)
            t.decal("warn_tri", (0, .025, .004), (1, 0, 0), (0, 1, 0), .33)
            t.plate(rect(-.185, .185, -.215, -.145, .008, 1), .002, BLACKP, z=.004, e=0, back=False)
            t.decal("s_nicht", (0, -.18, .006), (1, 0, 0), (0, 1, 0), .36)
            t.bolts([(a * .035, b) for a in (-1, 1) for b in (-.12, .165)], .009, RUST)
        for z in (-.12, .165) if t.lod == 0 else ():
            t.tube([(.022, -.035, z), (-.020, -.030, z), (-.030, 0, z), (-.020, .030, z), (.022, .035, z)], .006, STEEL, 4)


# ------------------------------------------------------------ obstacle course: round timber, yellow tops, a number on each
def sign(t, name, x, y, z, yaw=0, w=.9, st=WHITEP, rim=.02, tilt=0):
    """board facing +x of its frame, its back at x"""
    from textures import decal_uv
    h, o = w / decal_uv(name)[4], (.012 if t.lod < 2 else 0)
    with t.at(x, y, z, yaw=yaw, roll=tilt):
        with t.on((0, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate(rect(-w / 2 - rim, w / 2 + rim, -h / 2 - rim, h / 2 + rim, o, 1), .022, st, e=.005)
            t.decal(name, (0, 0, .022), (1, 0, 0), (0, 1, 0), w)
            t.bolts([(a * w * .42, b * h * .40) for a in (-1, 1) for b in (-1, 1)], .010)


def helmet(t, x, y, z, yaw=0, pitch=0, roll=0, st=OLIVE):
    if t.lod == 2:
        return
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll, scale=(1.14, 1, 1)):
        t.turn([(.150, .0), (.153, .006), (.138, .024), (.133, .07), (.119, .105), (.090, .135), (.05, .155), (0, .162)], st, 20, caps=False, smooth=70)
        inner(t, [(0, .145), (.09, .11), (.122, .06), (.142, .0), (.150, 0)], DARK.but(shade=.5), 20)
        if t.lod == 0:
            t.tube([(.02, -.135, .02), (.05, -.10, -.045), (.06, 0, -.07), (.05, .10, -.045), (.02, .135, .02)], .006, S("canvas", (.10, .07, .03), wear=0), 4)


def boot(t, x, y, z, yaw=0, pitch=0, roll=0, st=S("plastic", (.10, .055, .03), wear=0)):
    """army boot standing on its sole, toe towards +x of its frame"""
    if t.lod == 2:
        return
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll):
        def ring(q, z0, w, h):
            return [(q, w * math.cos(a), z0 + h * (.5 + .5 * math.sin(a))) for a in (i * math.pi / 5 for i in range(10))]
        t.loft([ring(-.12, .02, .034, .09), ring(-.05, .02, .040, .10), ring(.04, .02, .042, .105), ring(.11, .02, .047, .080), ring(.145, .02, .042, .066), ring(.17, .02, .026, .045)], st, smooth=70)
        t.loft([[(-.055 - dx + .070 * k * math.cos(a), .042 * k * math.sin(a), h) for a in (i * math.pi / 5 for i in range(10))] for h, k, dx in ((.05, 1, 0), (.12, .93, 0), (.16, .90, .004), (.20, .97, 0), (.27, 1.08, .006), (.275, .92, .006), (.20, .80, 0))], st, smooth=70, caps=(False, True))
        t.plate([(-.125, -.036), (.02, -.036), (.10, -.048), (.16, -.036), (.18, 0), (.16, .036), (.10, .048), (.02, .036), (-.125, .036)], .024, RUBBER, e=.004)
        if t.lod == 0:                                          # laces, one end hangs
            lace = S("canvas", (.30, .25, .15), wear=0)
            for i in range(5):
                q = i * .027
                t.rod((.030 - .25 * q, -.022, .130 + q), (.030 - .25 * q, .022, .138 + q), .0035, lace, 4)
            t.tube([(.012, .02, .25), (.035, .045, .22), (.03, .055, .15)], .003, lace, 3)


def _on_line(g, v, k):
    """point at v of the polygon through g(0), g(1/k) ... g(1)"""
    i = min(k - 1, int(v * k))
    return V(g(i / k)).lerp(V(g((i + 1) / k)), v * k - i)


def laced(t, a, b, r, e, turns, w=.011):
    """rope wound round the pole from a to b (radius r) and round the edge of a net that runs beside it; e(z) -> point of the edge at height z"""
    a, b, P = V(a), V(b), []
    d = (b - a).normalized()
    n = (8, 6)[min(1, t.lod)]
    for i in range(turns * n + 1):
        c = a.lerp(b, i / (turns * n))
        o = V(e(c.z)) - c
        o = o - d * o.dot(d)
        L, x = o.length, o.normalized()
        k = 2 * math.pi * i / n
        m = (L + .03 - r) / 2                                   # a long ring round both
        P.append(c + x * (m + (m + r + w) * math.cos(k)) + d.cross(x) * (r * (.62 - .38 * math.cos(k)) + w) * math.sin(k))
    rope(t, P, w, 3)


def net(t, fn, nu, nv, r=.017, k=6):
    """climbing net on the surface fn(u, v): nu and nv ropes, a thick one round the border, one wound round the other where they cross"""
    r = r * (1, 1.15, 1.7)[t.lod]
    nu, nv, k = ((nu, nv, k), (nu // 2 + 1, nv // 2 + 1, k // 2), (nu // 4 + 1, nv // 4 + 1, 2))[t.lod]
    for m, far, g in ((nu, nv, lambda a, b: fn(a, b)), (nv, nu, lambda a, b: fn(b, a))):
        for i in range(m):
            rope(t, [g(i / (m - 1), j / k) for j in range(k + 1)], r * (1.3 if i in (0, m - 1) else 1), 5, shade=t.rnd.uniform(.72, 1), caps=False)
    for i in range(nu) if t.lod == 0 else ():
        for j in range(nv):
            u, v = i / (nu - 1), j / (nv - 1)
            # the ropes are straight between k points: the knot sits on them, not on the surface
            p = (_on_line(lambda q: fn(u, q), v, k) + _on_line(lambda q: fn(q, v), u, k)) / 2
            a, b = (V(fn(min(1, u + .05), v)) - V(fn(max(0, u - .05), v))).normalized(), (V(fn(u, min(1, v + .05))) - V(fn(u, max(0, v - .05)))).normalized()
            n = a.cross(b).normalized()
            x = (a + b * (1 if (i + j) % 2 else -1)).normalized()
            rope(t, [p + x * r * 1.5 * math.cos(q) + n * r * 2.1 * math.sin(q) for q in (h * math.pi / 2.5 + .3 for h in range(5))], r * .95, 3, closed=True, shade=.85)


def hang(a, b, sag, n=6):
    a, b = V(a), V(b)
    return [a.lerp(b, i / n) - V((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]


@model(4.4)
def climbing_wall(t):
    """obstacle 1: plank wall to climb with ropes, 4 m wide, 3 m high, climbed from +X; platform and ladder behind"""
    W, H, r = 2.0, 3.0, t.rnd
    Y = (-W + .12, 0, W - .12)
    for y in Y:
        post(t, -.09, y, H + .28, .085)
        log(t, (-1.75, y, 0), (-.14, y, 2.45), .065, .055, TIMBER2, 8)
    z, i = .08, 0
    for a, b in ((.10, 1.28), (1.47, 2.94)) if t.lod == 2 else ():
        t.box(0, .045, -W, W, a, b, TIMBER)
    while z < H - .1 and t.lod < 2:                             # boards from post to post, joined in front of the middle one
        h = r.uniform(.155, .215)
        tone = lambda: r.choice((.72, .85, .95, 1.05, 1.15)) * (.72 if z < .3 else 1)      # noqa: E731   the lowest are damp
        k = lambda: r.choice((0, 2, 6, 2, 6, 3, 4, 9))      # noqa: E731   most of them grey
        a, b, th = -W - r.uniform(-.02, .09), W + r.uniform(-.02, .09), r.uniform(.036, .048)
        tilt = [r.uniform(-.004, .004) for _ in range(3)]
        zz = z + h / 2
        if 1.28 < z < 1.46:                                     # this one has broken: a foothold for everybody who came later
            board(t, (0, a, zz), (0, -.92, zz - .012), (0, 0, 1), h, th, 6, 1, (False, True))
            board(t, (0, 1.62, zz - .03), (0, b, zz), (0, 0, 1), h, th, 6, 1, (True, False))
            spots, foot = ((Y[0], 0), (Y[2], 0)), z
        elif i % 2 or z > 2.6:
            board(t, (0, a, zz + tilt[0]), (0, b, zz + tilt[1]), (0, 0, 1), h, th, k(), tone())
            spots = tuple((y, 0) for y in Y)
        else:
            board(t, (0, a, zz + tilt[0]), (0, -.004, zz + tilt[1]), (0, 0, 1), h, th, k(), tone())
            board(t, (0, .005, zz + tilt[1]), (0, b, zz + tilt[2]), (0, 0, 1), h * r.uniform(.94, 1), th, k(), tone())
            spots = ((Y[0], 0), (-.035, 0), (.035, 0), (Y[2], 0))
        if t.lod == 0:
            with t.on((th, 0, zz), (0, 1, 0), (0, 0, 1)):
                P = [(y + r.uniform(-.012, .012), o + r.uniform(-.008, .008)) for y, _ in spots for o in (-.05, .05)]
                t.bolts(P, .0085, RUST, 6, h=.003)
            for y, o in P[::3]:
                t.decal("run_rust", (th + .001, y, zz + o - .05), (0, 1, 0), (0, 0, 1), .035, .09, lift=.0015)
        z += h + r.choice((.004, .007, .012, .020))
        i += 1
    log(t, (.02, -W - .22, H + .06), (.02, W + .22, H + .04), .085, .075, TIMBER, 10)
    t.solid([(x, y, z) for x in (-.18, .08) for y in (-W, W) for z in (0, H + .14)])
    # climbing ropes with knots: one lies in a heap, one trails away, one has been tied up by a tired man and is frayed
    tails = ([(.20, -1.22, .10), (.34, -1.15, .024), (.56, -1.20, .024), (.66, -1.42, .024), (.50, -1.60, .024), (.28, -1.52, .030), (.25, -1.28, .045), (.45, -1.13, .050), (.60, -1.28, .052), (.48, -1.47, .060), (.34, -1.36, .070), (.50, -1.25, .075), (.74, -1.10, .024), (.95, -1.18, .024)],
             [(.20, .07, .10), (.34, .16, .024), (.55, .10, .024), (.72, .28, .024), (.66, .52, .024), (.86, .66, .024), (1.10, .55, .024), (1.28, .70, .024)],
             [(.14, 1.31, .58)])
    for i, y in enumerate((-1.25, .05, 1.3)):
        lash(t, (.02, y, H + .05), (0, 1, 0), .09, .09, 3)
        P = [(.115, y, H + .02), (.135, y + .01, 2.2), (.125, y - .015, 1.3)] + ([(.15, y + .02, .40)] if i < 2 else [(.13, y, .80)]) + tails[i]
        P = smooth_line(P, (5, 2, 1)[t.lod])
        rope(t, P, .021)
        frayed(t, P[-2], P[-1], .021)
        for k, z in enumerate((2.50, 1.90, 1.30, .72) if t.lod < 2 else ()):
            if t.lod:
                t.ball((.135, y, z), .045, ROPE, 6)
                continue
            with t.at(.133, y, z, yaw=k * 70 + i * 40, pitch=12):      # overhand knot
                rope(t, [((.027 + .012 * math.cos(1.5 * a)) * math.cos(a), (.027 + .012 * math.cos(1.5 * a)) * math.sin(a), .030 * math.sin(1.5 * a)) for a in (4 * math.pi * j / 14 for j in range(14))], .020, 5, closed=True)
    # platform behind, ladder down
    for y in Y:
        log(t, (-1.02, y - .125, 1.585), (.0, y - .125, 1.585), .050, .046, TIMBER2, 8)      # joists, bolted to the posts and the braces
        if t.lod == 0:
            for x in (-.72, -.09):
                t.rod((x, y - .19, 1.585), (x, y + .10, 1.585), .010, RUST, 6)
                t.rod((x, y - .185, 1.585), (x, y - .170, 1.585), .022, RUST, 6)
    n = (4, 4, 1)[t.lod]
    for i in range(n):
        if t.lod:
            plank(t, -.96 + i * .8 / n, -.96 + (i + 1) * .8 / n - .012, -W, W, 1.64, 1.685)
        else:
            x = -.86 + i * .2
            board(t, (x, -W - r.uniform(-.03, .05), 1.632), (x, W + r.uniform(-.03, .05), 1.632), (-1, 0, 0), .185, .045, (2, 6, 3, 0)[i], (1, .85, .9, 1.1)[i])
    t.solid([(x, y, z) for x in (-.96, -.14) for y in (-W, W) for z in (1.56, 1.69)])
    with t.at(-1.0, 1.15, 0, pitch=0):
        for y in (-.22, .22):
            log(t, (-.55, y, 0), (.0, y, 2.0), .035, n=7)
        for i in range(5):
            u = .17 + i * .165
            log(t, (-.55 + .55 * u, -.28, 2 * u), (-.55 + .55 * u, .28, 2 * u), .024, n=6)
    number(t, (.05, -1.62, 2.52), (0, 1, 0), (0, 0, 1), 1, .34)
    sign(t, "f_bahn", .05, .68, 2.50, w=.78)
    helmet(t, -.085, -W + .12, H + .175, yaw=20, pitch=7, roll=13)
    boot(t, .03, -.42, foot + .047 if t.lod < 2 else 1.28, 40, 0, 90)      # lies in the gap, its owner went on without it
    for s, x in ((1, .30), (-1, -.42)):                         # the sand in front is trodden, some has blown against the foot
        drift(t, lambda u, v: (x + (.28 + .10 * math.sin(u * 11)) * (1 - 2 * v) * s * (1 if v < .5 else .9), -2.1 + 4.2 * u, .10 * math.sin(math.pi * v) * (.5 + .5 * math.sin(u * 8 + s))), 16, 4, stones=5)
    weed(t, .15, .9, 0, 8, .22)
    weed(t, -.25, -1.95, 0, 9, .28, STRAW)


def _rag(t, p, w, h, col, sd=0):
    """torn piece of cloth on a wire along y at p, folded over it"""
    k = 1 if t.lod == 0 else .5
    t.grid(lambda u, v: (p[0] + .012 * math.copysign(1, v - .25) + .035 * math.sin(u * 8 + sd) * v, p[1] + (u - .5) * w * (1 - .35 * v) + .03 * math.sin(v * 5 + sd) * v,
                         p[2] + .008 - abs(v - .25) * h * (1 + .30 * math.sin(u * 9 + sd) + .18 * math.sin(u * 23 + sd)) * (1 if v > .25 else .8)), 8 * k, 6 * k, S("canvas", col, wear=0), thick=.004)


def _drawers(t, p, col, cloth="canvas"):
    """long underpants that stayed behind on a wire along y; p = middle of the waistband"""
    st = S(cloth, col, wear=0)
    with t.at(*p, yaw=8):
        n = (18, 10, 6)[t.lod]
        for s in (-1, 1):                                       # a leg, flat and with folds, the knee bent by the wind
            R = []
            for i in range(9 if t.lod == 0 else 4):
                v = i / (8 if t.lod == 0 else 3)
                cy, a, b = s * (.090 + .085 * v), .100 - .030 * v, .042 + .018 * math.sin(v * 7 + s)
                R.append([(.05 * math.sin(v * 3 + s * .6) + b * math.sin(f) * (1 + .25 * math.sin(f * 5 + v * 6)), cy + a * math.cos(f) * (1 + .08 * math.sin(f * 6 + v * 9)), .012 - .50 * v - .018 * math.sin(f * 3 + s) * (v == 1)) for f in (-2 * math.pi * j / n for j in range(n))])
            t.loft(R, st, smooth=70, caps=(True, False))
            inner_ = [[(q[0] * .9, s * .17 + (q[1] - s * .17) * .9, q[2] + e) for q in R[-1]] for e in (.0, .07)]
            t.loft(inner_, st.but(shade=.45), smooth=70, caps=(False, True))
        H = [[((.050 + .010 * math.sin(f * 4 + z * 30)) * k * math.sin(f), .192 * k * math.copysign(abs(math.cos(f)) ** .8, math.cos(f)), z - .012 * math.cos(f) ** 2 * (z > -.1)) for f in (-2 * math.pi * j / n for j in range(n))]
             for z, k in ((.030, .97), (.022, 1.03), (-.012, 1.03), (-.018, .97), (-.07, 1.04), (-.13, 1.06), (-.165, .86), (-.18, .35))]
        t.loft(H, st, smooth=60)                                # hips with the waistband
        for s in (-1, 1) if t.lod < 2 else ():                  # the pegs
            t.rod((-.012, s * .12, -.03), (-.012, s * .12, .055), .009, WOOD, 6)
            t.rod((.012, s * .12, -.03), (.010, s * .12, .055), .009, WOOD, 6)
        heart = [(.040 * math.sin(a) ** 3, .0031 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))) for a in (2 * math.pi * i / 16 for i in range(16))]
        for y, z in ((-.13, -.10), (.10, -.13), (-.15, -.27), (.16, -.30), (-.16, -.42)) if t.lod == 0 else ():
            for s in (-1, 1):
                v = -z / .5
                x = .05 * math.sin(v * 3 + math.copysign(.6, y)) + s * (.055 + .018 * math.sin(v * 7 + math.copysign(1, y)))
                with t.on((x, y, z), (0, s, 0), (0, 0, 1)):
                    t.poly([(a, b, .010) for a, b in heart[::-1]], S("canvas", (.50, .03, .03), wear=0))


@model(5.0)
def rope_net(t):
    """obstacle 2: net over a frame of crossed logs, 4.4 m wide (y), 3.7 m high, climbed from +X over to -X"""
    H, W, B = 3.45, 2.2, 1.55
    pole = lambda s, y, z: V((s * (B - (B + .18) * z / (H + .32)), y + .075 * s, z))      # noqa: E731
    for y in (-W, W):
        for s in (-1, 1):
            log(t, pole(s, y, 0), pole(s, y, H + .32), .095, .08, rings=2, bow=.02)
            t.solid([(s * B + a, y + b, 0) for a in (-.1, .1) for b in (-.15, .15)] + [(a, y + b, H) for a in (-.1, .1) for b in (-.15, .15)])
        q = y - .17 * (1 if y > 0 else -1)
        log(t, (-1.30, q, .78), (1.30, q, .78), .06, .055, TIMBER2)
        for s in (-1, 1):
            foot(t, s * (B + .04), y, .42, .13, 3)
            p = pole(s, y, .78)
            cross(t, p, pole(s, y, 1) - pole(s, y, 0), .093, (p.x, q, .78), (1, 0, 0), .058, 3, .011)
        if t.lod < 2:                                           # both poles and the top log bound together
            m = (9, 6)[t.lod]
            for c, rx, ry, e in ((3.30, .135, .185, .17), (3.50, .175, .195, .09)):
                n = (6, 2)[t.lod] if c < 3.4 else 3
                rope(t, [(rx * math.cos(a) * (1 + .03 * math.sin(a * 1.3)), y + ry * math.sin(a), c + e * (a / (2 * math.pi * n) - .5)) for a in (2 * math.pi * i / m for i in range(n * m + 1))], (.014, .03)[t.lod], 4)
    log(t, (0, -W - .42, H + .11), (0, W + .42, H + .13), .10, .09, TIMBER, 10, rings=2)
    for s in (-1, 1):
        t.rod((0, s * (W + .24), H + .12), (0, s * (W + .37), H + .12), .102, BAND, 10, caps=False)
        log(t, (s * (B + .02), -W - .2, .11), (s * (B + .02), W + .2, .11), .08, .075, TIMBER2)
        for y in (-1.3, .05, 1.25) if t.lod < 2 else ():        # stakes outside, earth heaped against the beam
            log(t, (s * (B + .155), y, -.1), (s * (B + .125), y, .34), .036, .032, TIMBER2, 7)
        for y, w in ((-1.35, .55), (.15, .7), (1.45, .42)) if t.lod < 2 else ():
            heap(t, s * (B + .17), y + .12, .24, w, .11, EARTH.but(shade=.75), nu=14, nv=3)

        def fn(u, v):
            q = math.sin(math.pi * v) * (.11 + .15 * math.sin(math.pi * u) + .05 * math.sin(u * 15 + s) * math.sin(v * 8))
            return (s * (.11 + (B - .07) * (1 - v)) - s * q * .8, (-W + .20 + (2 * W - .40) * u) * (1 - .030 * math.sin(math.pi * v)) + .03 * math.sin(v * 9 + u * 11) * math.sin(math.pi * v),
                    .14 + H * v - q * .5 + .035 * math.sin(u * 13 + v * 9) * math.sin(math.pi * v))
        net(t, fn, 11, 9, .0165, 7)
        t.solid([(s * x + o, y, z) for x, z in ((B - .05, .1), (.05, H)) for y in (-W, W) for o in (-.03, .03)])
        if t.lod == 0:
            for i in range(11):                                 # hung over the top log and wound round the lower one
                p = fn(i / 10, 1)
                rope(t, [(p[0], p[1], p[2]), (s * .112, p[1], H + .13), (s * .06, p[1], H + .218), (0, p[1], H + .232), (-s * .05, p[1] + .02, H + .215)], .0165, 4)
                if i < 10:
                    a, b = fn(i / 10, 0), fn((i + 1) / 10, 0)
                    rope(t, [(s * (B + .02) + .094 * math.cos(k) + (.02 if abs(k - 7.85) < 1 else 0) * -s, a[1] + (b[1] - a[1]) * k / 12.57, .11 + .094 * math.sin(k)) for k in (j * math.pi / 3 for j in range(13))], .010, 3)
        for g in (-1, 1) if t.lod < 2 else ():                  # its edges are laced to the poles
            def edge(z, g=g):
                lo, hi = 0, 1
                for _ in range(12):
                    m = (lo + hi) / 2
                    lo, hi = (m, hi) if fn(.5 + .5 * g, m)[2] < z else (lo, m)
                return _on_line(lambda q: fn(.5 + .5 * g, q), lo, (7, 3)[t.lod])
            laced(t, pole(s, g * W, .30), pole(s, g * W, 3.15), .092, edge, (13, 6)[t.lod])
    sign(t, "n2", 1.13, W + .09, 1.18, 0, .30, YELLOW)
    for x, y in ((1.75, 2.0), (-1.72, -1.6), (1.8, -.7)):
        weed(t, x, y, 0, 8, .24, STRAW if y > 0 else LEAF)


def _halflog(t, x, y0, y1, z, r):
    """split trunk as a step along y, its flat side up at height z: grey like the posts, edges rounded, hollowed and light where the boots go"""
    n = (8, 5)[min(1, t.lod)]
    ring = lambda y, k=1: [(x + r * k * math.cos(a), y, z - .016 + r * .72 * k * math.sin(a)) for a in (-math.pi * i / n for i in range(n + 1))]      # noqa: E731
    Y = [y0 + (y1 - y0) * q for q in ((0, .03, .2, .36, .5, .64, .8, .97, 1) if t.lod == 0 else (0, .5, 1))]
    wear = lambda y: math.exp(-((y - (y0 + y1) / 2 - .04) / .19) ** 2)      # noqa: E731
    bark, k = TRUNK.but(shade=.62), 1 / .8
    t.begin()
    for a, b in zip(Y[:-1], Y[1:]):
        A, B = ring(a, .97 if a == y0 else 1), ring(b, .97 if b == y1 else 1)
        for i in range(n):
            t.poly([A[i], B[i], B[i + 1], A[i + 1]][::-1], bark, uv=[(a * k, i * .06), (b * k, i * .06), (b * k, i * .06 + .06), (a * k, i * .06 + .06)][::-1], smooth=60)
        for i, (p, q) in enumerate(((1, .82), (.82, .28), (.28, -.28), (-.28, -.82), (-.82, -1))):      # top: rounded edge, trodden middle
            h = lambda y, c: (x + r * c, y, z - (.016 if abs(c) == 1 else .002) - (.012 if abs(c) < .5 else .006 if abs(c) < .9 else 0) * wear(y) - (.006 if y in (y0, y1) else 0))      # noqa: E731
            w = wear((a + b) / 2) * (1 if i == 2 else .6 if i in (1, 3) else .2)
            t.poly([h(a, q), h(a, p), h(b, p), h(b, q)], TRUNK.but(shade=.66 + .34 * w), uv=[(a * k, .5 + r * q * k), (a * k, .5 + r * p * k), (b * k, .5 + r * p * k), (b * k, .5 + r * q * k)], smooth=60)
    t._end(ring(y0, .97), WOOD)
    t._end(ring(y1, .97)[::-1], WOOD)
    t.end()
    if t.lod == 0:
        with t.at(x, 0, z - .004):
            t.bolts([(a, s * .32 + b) for s in (-1, 1) for a, b in ((-.045, .012), (.05, -.014))], .010, RUST, 7, .005)


def brace(t, x, y, z, e):
    """tight turns of thin rope round a post and the brace that leans on it, drawn together by turns across"""
    if t.lod == 2:
        return
    n, m = (6, 2)[t.lod], (10, 8)[t.lod]
    P = []
    for i in range(n * m + 1):
        a, h = 2 * math.pi * i / m, z - .075 + .145 * i / (n * m)
        d = max(0, (1.55 - h) * .6)                             # how far the brace is off here
        k = math.cos(a)
        P.append((x - e * (.093 * k if k < 0 else (.055 + d + .045) * k), y + (.093 - .030 * max(0, k)) * math.sin(a), h + .004 * math.sin(a * 2.3)))
    rope(t, P, (.0105, .018)[t.lod], 4)
    if t.lod == 0:
        knot(t, (x, y + .097, z + .01), (0, .2, 1), .0095)
        knot(t, (x, y - .097, z - .01), (0, .2, 1), .0095)


@model(5.6)
def monkey_bars(t):
    """obstacle 3: bars to swing along, 5 m along x, rising to 2.75 m in the middle; a glove did not make it"""
    R = lambda x: 2.70 - .50 * abs(x / 2.5)      # noqa: E731
    for x in (-2.5, 0, 2.5):
        for s in (-1, 1):
            post(t, x, s * .62, R(x) + .30, .08, lean=(0, 0))
            if x:
                e = 1 if x > 0 else -1
                log(t, (x - .95 * e, s * .62, 0), (x - .02 * e, s * .62, 1.55), .05, .045, TIMBER2, 7)
                brace(t, x, s * .62, 1.46, e)
                foot(t, x - .95 * e, s * .62, .22, .07, 2)
            foot(t, x, s * .62, .38, .12, 4)
            cross(t, (x, s * .62, R(x) + .01), (0, 0, 1), .080, (x, s * .495, R(x)), (1, 0, -.2 * (1 if x > 0 else -1 if x < 0 else 0)), .062, 3, .0115)
            knot(t, (x + .07, s * .70, R(x) + .07), (1, 0, .3), .0095)
    for s in (-1, 1):
        for a, b in ((-2.75, .10), (-.0, 2.75)):
            log(t, (a, s * (.495 if a else .485), R(a)), (b, s * .495, R(b)), .062, .056, TIMBER, 8)
    worn, n = STEEL.but(col=(.78, .76, .72)), (13, 13, 7)[t.lod]
    for i in range(n):
        x = -2.3 + i * 4.6 / (n - 1)
        z = R(x) + .018
        t.rod((x, -.59, z), (x, .59, z), .019, STEEL.but(col=(.34, .27, .21)), 8)
        if t.lod == 0:
            t.rod((x, -.27, z), (x, .27, z), .0197, worn, 8, caps=False)      # polished by hands
            for s in (-1, 1):                                   # sleeve on the wood, split pin outside
                t.rod((x, s * .405, z), (x, s * .440, z), .034, RUST.but(shade=.8), 8)
    for s in (-1, 1):                                           # steps
        for k, h in ((0, .62), (1, .30)):
            x = s * (2.68 + .32 * k)
            for y in (-.32, .32) if t.lod < 2 else ():
                log(t, (x, y, 0), (x, y, h + .01), .065, n=8)
            if t.lod == 2:
                t.box(x - .15, x + .15, -.50, .50, h, h + .06, TIMBER2, skip="b")
            else:                                               # half a trunk, trodden light in the middle
                _halflog(t, x, -.50, .50, h + .075, .15)
            t.solid([(x + a, b, z) for a in (-.13, .13) for b in (-.5, .5) for z in (0, h + .05)])
    glove(t, (.19, .18, R(.19) - .03))
    sign(t, "n3", 2.585, -.62, 1.85, 0, .26, YELLOW)
    for x, y, h in ((-2.2, .82, .28), (.25, -.75, .24), (2.3, -.85, .3)):
        weed(t, x, y, 0, 9, h, STRAW if h < .29 else LEAF)


def glove(t, p):
    """forgotten glove holding on to a bar"""
    if t.lod == 2:
        return
    st = S("canvas", (.44, .29, .10), wear=0)
    x, y, z = p
    t.box(x - .016, x + .020, y - .05, y + .05, z - .17, z - .035, st, e=.012)
    for i in range(4):
        q = y - .038 + i * .025
        t.tube([(x + .012, q, z - .05), (x + .045, q, z + .02), (x + .02, q, z + .065), (x - .025, q, z + .05)], .012, st, 5)
    t.box(x - .02, x + .024, y - .058, y + .058, z - .24, z - .16, st.dark(.6), e=.010)


@model(6.0)
def balance_beams_b(t):
    """obstacle 4: a log that swings on ropes between two frames, 5 m along x, log 0.55 m high"""
    for s in (-1, 1):
        D = []
        for q in (-1, 1):
            a, b = V((s * 2.05 + q * .06, q * 1.10, 0)), V((s * 2.05 + q * .06, -q * .20, 2.75))
            log(t, a, b, .08, .07, TIMBER, 11, bow=.01, band=(.28, .11))
            D.append((a.lerp(b, 1.1 / 1.3), b - a, .072))
            heap(t, s * 2.05, q * 1.10, .30, .28, .12, nu=14, nv=3)
            t.solid([(s * 2.05 + a, q * 1.1 + b, 0) for a in (-.1, .1) for b in (-.1, .1)] + [(s * 2.05 + a, b, 2.4) for a in (-.1, .1) for b in (-.1, .1)])
        cross(t, *D[0], *D[1], 2)
        lash(t, (s * 1.90, 0, 2.535), (1, 0, 0), .083, .07, 3)
        lash(t, (s * 2.20, 0, 2.535), (1, 0, 0), .083, .07, 3)
    log(t, (-2.45, 0, 2.54), (2.45, 0, 2.53), .085, .075, TIMBER, 12, rings=2)
    with t.at(0, 0, 0, yaw=5):
        log(t, (-2.0, 0, .52), (2.0, 0, .58), .13, .115, TIMBER2, 16, rings=2, bow=.0, tread=True)
        t.solid([(x, y, z) for x in (-2, 2) for y in (-.1, .1) for z in (.44, .69)])
    c = math.radians(5)
    for s in (-1, 1):
        x = s * 1.35
        o = V((x * math.cos(c), x * math.sin(c), .55 + .02 * s))
        d, w = V((math.cos(c), math.sin(c), 0)), V((-math.sin(c), math.cos(c), 0))
        r = .124 - .004 * s + .016
        # one rope: down from the beam, twice round the log, up again, tied with a knot above it
        k = (28, 10, 6)[t.lod]
        ring = [o + w * r * math.cos(a) + V((0, 0, r * math.sin(a))) + d * (.060 * (i / k - .5)) for i, a in ((i, .55 - (4 * math.pi - math.pi + 1.1) * i / k) for i in range(k + 1))]
        up = [V((x + .02, .096, 2.44)), V((x + .02, .06, 2.625)), V((x + .02, 0, 2.64))]
        rope(t, [*up[::-1], up[0].lerp(ring[0], .5) + w * .012, *ring], .022)
        rope(t, [V((x - .02, 0, 2.64)), V((x - .02, -.06, 2.625)), V((x - .02, -.096, 2.44)), V((x - .02, -.096, 2.44)).lerp(ring[-1], .5) - w * .012, ring[-1]], .022)
        for q in (-1, 1):
            e = V((x + q * .02, q * .096, 2.44)).lerp(ring[0] if q > 0 else ring[-1], .90)
            if t.lod == 0:
                rope(t, [e + V(((.026 + .011 * math.cos(1.5 * a)) * math.cos(a), (.026 + .011 * math.cos(1.5 * a)) * math.sin(a), .030 * math.sin(1.5 * a))) for a in (4 * math.pi * j / 20 for j in range(20))], .020, closed=True)
                P = smooth_line([e, e + w * q * .05 + V((0, 0, -.02)), e + w * q * .085 + V((.01, 0, -.11)), e + w * q * (.080 + .02 * s) + V((.02, 0, -.19 - .05 * (q > 0)))], 3)
                rope(t, P, .019)
                frayed(t, P[-2], P[-1], .019)
        lash(t, (x, 0, 2.535), (1, 0, 0), .083, .11, 4)
        for k, h in ((0, .42), (1, .22)):
            x = s * (2.42 + .38 * k)
            log(t, (x, 0, -.02), (x, 0, h), .18, .160, TIMBER2, 18)
            heap(t, x, 0, .32, .31, .09, nu=14, nv=3)
    # number on a bent sheet, nailed to the leg and tied with wire
    a, b = V((2.11, 1.10, 0)), V((2.11, -.20, 2.75))
    p, v = a.lerp(b, .545), (b - a).normalized()
    with t.on(p + V((.076, 0, 0)), V((1, 0, 0)).cross(v) * -1, v):
        bend = lambda x, y: .006 + 1.1 * x * x * (1 if x > 0 else .35) + .020 * max(0, y / .15) ** 2 * (x + .15) / .15      # noqa: E731
        t.grid(lambda u, v_: ((u - .5) * .30, (v_ - .5) * .30, bend((u - .5) * .30, (v_ - .5) * .30)), 8, 6, YELLOW, thick=.004, back=RUST)
        t.decal("n4", (0, 0, .01), (1, 0, 0), (0, 1, 0), .20, bend=True, lift=.003)
        for y in (-.10, .10) if t.lod == 0 else ():
            with t.at(0, y, .006):
                t.turn([(.011, 0), (.009, .006), (0, .007)], RUST, 8)
            for e in (-.007, .007):                             # the wire goes through two holes and round the leg
                t.tube([(.048, y + e, .012), (.060, y + e, -.02), *((.092 * math.cos(f), y + e, -.078 + .092 * math.sin(f)) for f in (-i * math.pi / 7 + .3 for i in range(10))), (-.060, y + e, -.02), (-.048, y + e, .012)], .0032, ZINC, 4)
            t.tube([(-.050, y, .010), (-.030, y + .006, .022), (.030, y - .006, .022), (.050, y, .010)], .0042, ZINC, 4)
    weed(t, -1.9, .7, 0, 9, .28, STRAW)
    weed(t, 1.6, -.9, 0, 9, .24)


def _tins(t, p, n=3):
    """empty tins on a wire as a bell"""
    if t.lod == 2:
        return
    for i in range(n):
        a = i * 2.1
        with t.at(p[0] + .05 * math.cos(a), p[1] + .05 * math.sin(a), p[2] - .20 - .03 * i, pitch=12 * (i - 1), roll=9):
            t.turn([(0, 0), (.036, 0), (.036, .095), (.031, .095), (.031, .01), (0, .01)], (STEEL, RED, STEEL)[i], 9, caps=False, smooth=40)
        t.rod((p[0], p[1], p[2]), (p[0] + .05 * math.cos(a), p[1] + .05 * math.sin(a), p[2] - .11 - .03 * i), .003, DARK, 3)


@model(6.4)
def crawl_wires(t):
    """obstacle 5: pit of sand under low barbed wires, 6 x 3 m (x, y), wires 0.45 m high, with tins that tell on you; somebody has lost his underpants"""
    X, Y = 3.0, 1.5
    for y in (-Y, Y):                                           # half buried
        log(t, (-X - .1, y, .035), (.0, y + .02, .045), .11, .10, TIMBER, 10, rings=1, bow=.02)
        log(t, (.03, y - .02, .05), (X + .1, y, .03), .10, .115, TIMBER2, 10, bow=.02)
    for x in (-X, X):
        log(t, (x, -Y + .09, .035), (x + .01, Y - .09, .045), .100, .092, TIMBER, 10)
    for x, y in ((-X, -Y - .135), (X - .02, -Y - .14), (-X + .05, Y + .13), (.02, Y + .135), (.0, -Y - .125)):      # pegs hold the logs
        log(t, (x, y, -.02), (x + .01, y, .24), .032, .028, TIMBER2, 7)
    way = lambda x: .38 * math.sin(x * 1.15)      # noqa: E731   the furrow of everybody before you

    def sand(u, v):
        x, y = -X + 2 * X * u, -Y + 2 * Y * v
        d = y - way(x)
        g = math.exp(-(d / .34) ** 4) * (1 + .22 * math.sin(x * 9) * math.copysign(1, d) * min(1, abs(d) * 6))      # elbows, left and right in turn
        bank = math.exp(-((abs(d) - .50) / .15) ** 2) * (.050 + .030 * math.sin(x * 4.3 + d) + .018 * math.sin(x * 11 + 1))
        edge = min(1, (X - abs(x)) / .28, (Y - abs(y)) / .18)   # low where it meets the logs
        return (x, y, .05 + edge * (.075 - .100 * g + bank) + .010 * math.sin(x * 7 + y * 3) * math.sin(y * 6 - x) + .008 * math.sin(x * 15 - y * 11) * math.sin(y * 17 + x * 4))
    deep = EARTH.but(shade=.74)
    skin(t, sand, 40, 18, lambda u, v: deep if abs(-Y + 2 * Y * v - way(-X + 2 * X * u)) < .30 else EARTH, 6, 3, smooth=80)
    for s in (-1, 1):                                           # blown against the logs from outside, as high as their middle and more
        drift(t, lambda u, v: (-X - .25 + (2 * X + .5) * u, s * (Y + .55 + .12 * math.sin(u * 13 + s) - (.50 + .12 * math.sin(u * 13 + s)) * v), (.095 + .025 * math.sin(u * 17 + s)) * v ** 1.4 * min(1, 12 * u, 12 * (1 - u))), 26, 4, stones=6)
        drift(t, lambda u, v: (s * (X + .52 + .10 * math.sin(u * 7 + s) - (.47 + .10 * math.sin(u * 7 + s)) * v), s * (-Y - .2 + (2 * Y + .4) * u), (.095 + .025 * math.sin(u * 9 + s)) * v ** 1.4 * min(1, 9 * u, 9 * (1 - u))), 16, 4, stones=5)

    xs = [-2.55, -1.5, -.5, .5, 1.5, 2.55]
    wire = dict(every=.19, r=.0055)
    for i, x in enumerate(xs):
        for s in (-1, 1):
            t.begin()
            log(t, (x, s * 1.30, 0), (x + .02, s * 1.32, .62), .044, .038, TIMBER2, 7, band=(.12, .02))
            t.end(True)                                         # also from far away, or the wires would hang in the air
            lash(t, (x + .02, s * 1.32, .46), (0, 0, 1), .038, .016, 1)
        barbed(t, hang((x + .02, -1.32, .50), (x + .02, 1.32, .50), (.03, .07, .04)[i % 3], 4), **wire)
        if i < 5:                                               # a second one between the posts
            m = (x + xs[i + 1]) / 2
            barbed(t, hang((m, -1.34, .455), (m + .05, 1.34, .455), (.055, .025)[i % 2], 4), **wire)
    for i, (a, b) in enumerate(zip(xs[:-1], xs[1:])):
        for s in (-1, 1) if i % 2 else (1,):
            barbed(t, hang((a + .02, s * 1.32, .55), (b + .02, -s * 1.32, .55), .035, 3), **wire)
    for s in (-1, 1):
        barbed(t, [(x + .02, s * 1.335, .47 - .03 * (i % 2)) for i, x in enumerate(sorted(xs + [-2, -1, 0, 1, 2]))], **wire)
        barbed(t, [(x + .02, s * 1.345, .30 - .04 * (i % 2)) for i, x in enumerate(sorted(xs + [-2, -1, 0, 1, 2]))], **wire)
    _tins(t, (-.48, -.45, .46))
    _tins(t, (1.52, .5, .44))
    _drawers(t, (2.57, -.35, .485), (.66, .62, .52))
    _rag(t, (1.52, -.72, .49), .20, .30, (.16, .17, .08), 1)
    _rag(t, (.52, .62, .46), .14, .24, (.30, .10, .06), 3)
    _rag(t, (-1.48, .10, .44), .17, .26, (.14, .17, .20), 5)
    helmet(t, -1.05, .95, .13, 30, 16, -14)
    sign(t, "n5", X + .02, 1.62, .80, 0, .26, YELLOW)
    post(t, X - .03, 1.62, 1.05, .05, solid=False)
    for x, y in ((-2.7, 1.85), (.4, -1.80), (2.2, 1.80), (-1.4, -1.85)):
        weed(t, x + .1, y, .02, 9, .24, STRAW if x < 0 else LEAF)
    t.solid([(x, y, z) for x in (-X, X) for y in (-Y, Y) for z in (0, .1)])


def tyre(t, x, y, z, r=.42, w=.24, yaw=0, pitch=0, roll=0, n=29, paint=None, text=None):
    """old tyre lying on its side, hollow, with sand in it: fine tread in three rows over dark grooves, ribs and letters on the sidewall;
    paint: colour of its upper side"""
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll):
        h, n = w / 2, (n, 14, 8)[t.lod]
        ring = lambda q, v: [(q * r * math.cos(2 * math.pi * j / n), q * r * math.sin(2 * math.pi * j / n), v * h) for j in range(n)]      # noqa: E731
        rub, top = RUBBER.but(shade=.42), paint or RUBBER.but(shade=.55)
        if t.lod:
            t.loft([ring(.95 if t.lod == 1 else 1, -1)] + ([ring(1, -.3), ring(1, .4)] if t.lod == 1 else []) + [ring(.86, 1)], rub, caps=(False, False))
            t.loft([ring(.86, 1), ring(.56, .9)], top, caps=(False, False))
            if t.lod == 1:
                t.loft([ring(.56, .9), ring(.80, -1)], BLACKP.but(shade=.3), caps=(False, False))
            else:
                t.poly(ring(.56, .9), BLACKP.but(shade=.4))
            return
        t.loft([ring(.945, -1), ring(.970, .60), ring(.925, .84)], BLACKP.but(shade=.3), smooth=60, caps=(False, False))      # bottom of the grooves
        t.loft([ring(.925, .84), ring(.875, 1.01), ring(.855, .985)], rub, smooth=35, caps=(False, False))
        t.loft([ring(.855, .985), ring(.77, 1.0), ring(.70, .96), ring(.685, 1.0), ring(.61, .90), ring(.56, .55)], top, smooth=35, caps=(False, False))
        t.loft([ring(.56, .55), ring(.84, -.45)], BLACKP.but(shade=.3), smooth=50, caps=(False, False))
        t.loft([ring(.86, -.52 + t.rnd.uniform(-.2, .2)), ring(.35, -.40)], EARTH, caps=(False, True))
        t.begin()
        for j in range(n):                                      # tread: thin blocks, set off from row to row, the outer ones reach over the shoulder
            for o, k, rows in ((0, .78, ((.985, .34), (.985, .60), (.935, .86), (.90, .955))), (.45, .82, ((.995, -.10), (.995, .27))), (.1, .82, ((.965, -1), (.995, -.17))),):
                a, b = 2 * math.pi * (j + o) / n, 2 * math.pi * (j + o + k) / n
                for s, ((q0, v0), (q1, v1)) in enumerate(zip(rows[:-1], rows[1:])):
                    d = .05 * s if o == 0 else 0                # shoulder blocks lean
                    P = lambda g, q, v: (q * r * math.cos(g), q * r * math.sin(g), v * h)      # noqa: E731
                    t.poly([P(a + d, q0, v0), P(b + d, q0, v0), P(b + d + (.05 if o == 0 and s < 2 else 0), q1, v1), P(a + d + (.05 if o == 0 and s < 2 else 0), q1, v1)], rub.but(shade=.62 if s else .50), smooth=35)
        t.end()
        if text:
            for a in (0, 180):
                with t.at(0, 0, 0, yaw=a):
                    t.decal(text, (0, -.775 * r, 1.0 * h), (1, 0, 0), (0, 1, 0), .20)


@model(5.6)
def tyre_steps(t):
    """obstacle 6: two rows of old tyres to run through, 5 m along x, 1.9 m wide, held by timber"""
    for i in range(6):
        for s in (-1, 1):
            x, y = -2.1 + i * .84 + (.10 if s > 0 else -.10), s * .44
            k = (i * 2 + (s > 0)) % 12
            tyre(t, x, y + t.rnd.uniform(-.02, .02), .115 + (.05 if k == 7 else 0), t.rnd.uniform(.405, .425), .23, yaw=k * 17, roll=(-9 if k == 7 else t.rnd.uniform(-2, 2)),
                 paint={2: WHITE, 5: YELLOW, 8: RED, 10: WHITE}.get(k), text={0: "s_luft", 11: "s_last", 9: "s_luft", 3: "s_last", 6: "s_luft"}.get(k))
    for s in (-1, 1):
        log(t, (-2.75, s * .98, .07), (2.75, s * .97, .07), .08, .07, TIMBER, 9, rings=2, bow=.02)
        for x in (-2.5, -.1, 2.45):
            log(t, (x, s * 1.09, 0), (x, s * 1.09, .34), .038, .034, TIMBER2, 7)
    for x in (-2.82, 2.82):
        log(t, (x, -1.1, .065), (x, 1.1, .065), .07, .07, TIMBER2, 9)
    for x, y in ((2.30, -.44), (2.20, .44), (-2.2, .44), (-1.36, -.44), (.32, .44)) if t.lod == 0 else ():      # sand blown against them
        a = t.rnd.uniform(0, 6)
        heap(t, x + .33 * math.cos(a), y + .33 * math.sin(a), .30, .16, .07, nv=2)
    heap(t, 1.16, .44, .30, .30, .15, nv=2)                     # one tyre has become a flower bed
    weed(t, 1.16, .45, .08, 9, .24)
    for a in range(6):
        c, d = .13 * math.cos(a * 2.1 + .4), .13 * math.sin(a * 2.1 + .4)
        flower(t, 1.16 + c, .44 + d, .08, (.26, .36, .22, .40, .30, .34)[a], S("canvas", ((.62, .05, .035), (.80, .48, .03), (.80, .76, .68))[a % 3], wear=0), (c * .7 + .03, d * .7))
    for x, y in ((-2.66, .99), (.9, -1.02), (2.62, -.80)):
        weed(t, x, y, 0, 7, .2, STRAW)
    sign(t, "n6", 2.80, -1.28, .70, 0, .30, YELLOW)
    post(t, 2.75, -1.28, .95, .05, solid=False)
    foot(t, 2.75, -1.28, .20, .07, 2)
    for s in (-1, 1):
        t.solid([(x, y, z) for x in (-2.55, 2.55) for y in (s * .05, s * .87) for z in (0, .22)])


SLICK = S("earth", (.05, .03, .02), 3, wear=0)                  # mud so wet that it shines
def _mud(t, L=3.45, B=2.8, hx=.47, hy=.30):
    """pool of wet mud in a bank of thrown-up earth that runs out into the ground; returns the height of the ground at x, y"""
    sm = lambda a, b, v: (lambda k: k * k * (3 - 2 * k))(max(0, min(1, (v - a) / (b - a))))      # noqa: E731

    def edge(a):                                                # neither pool nor foot is an oval
        return 1 + .05 * math.sin(3 * a + 1) + .04 * math.sin(5 * a) + .025 * math.sin(11 * a + 2)

    def height(x, y):
        x, y = x / L, y / B
        r, a = math.hypot(x, y), math.atan2(y, x)
        q = r * edge(a)
        X, Y = x * L, y * B
        fine = math.sin(X * 7.1 + Y * 4.3) * math.sin(Y * 8.3 - X * 3.1) + .6 * math.sin(X * 15 - Y * 11 + 1) * math.sin(Y * 17 + X * 6)
        h = (hy + (hx - hy) * (x / max(r, 1e-6)) ** 2) * (1 + .14 * math.sin(7 * a + 1) * abs(math.sin(a)) + .08 * math.sin(13 * a))
        bank = h * (sm(.44, .66, q) if q < .66 else (1 - min(1, (q - .66) / .36)) ** 1.9 * (1 + 1.2 * min(1, (q - .66) / .36)))
        rut = .065 * math.sin(X * 3.1 + 1.5 * math.sin(Y * 2.2)) * math.sin(Y * 3.7 + .8 * math.sin(X * 2.0)) + .030 * math.sin(X * 8 + Y * 3) * math.sin(Y * 9 - X * 2)
        floor = (.105 + rut) * (1 - sm(.46, .58, q))
        return bank * (1 + .10 * fine) + floor + .010 * fine * (1 - sm(.9, 1, q)) - .045 * sm(.93, 1.03, q)
    m = (72, 32, 16)[t.lod]
    Q = ((0, .07, .14, .21, .28, .35, .41, .46, .50, .54, .59, .65, .71, .78, .86, .95, 1.06, 1.16), (0, .2, .38, .48, .56, .66, .76, .92, 1.15), (0, .4, .52, .66, .84, 1.12))[t.lod]
    G = [[(L * q / edge(a) * math.cos(a), B * q / edge(a) * math.sin(a)) for a in (2 * math.pi * (j + .5 * (i % 2)) / m for j in range(m))] for i, q in enumerate(Q)]
    t.begin()
    for i in range(len(Q) - 1):
        for j in range(m):
            k = (j + 1) % m
            a, b, c, d = G[i][j], G[i][k], G[i + 1][k], G[i + 1][j]
            for f in (((a, c, b), (a, d, c)) if i % 2 == 0 else ((a, d, b), (b, d, c))):
                if f[0] == f[1] or f[1] == f[2] or f[0] == f[2]:
                    continue
                f = [(x, y, height(x, y)) for x, y in f]
                q, z = (Q[i] + Q[i + 1]) / 2, sum(height(*p) for p in (a, b, c, d)) / 4      # the darker, the nearer to the mud
                s = EARTH.but(shade=.86) if q > .665 else EARTH.but(shade=.55) if q > .62 else EARTH.but(shade=.2) if q > .575 else MUD.but(shade=.6) if q > .535 else SLICK if z < .125 else MUD.but(shade=.25)
                u = [(x * .5 + .3, y * .5 + .1 + p * .25) for x, y, p in f]
                if (V(f[1]) - V(f[0])).cross(V(f[2]) - V(f[0])).z < 0:
                    f, u = f[::-1], u[::-1]
                t.poly(f, s, uv=u, smooth=80)
    t.end()
    z = .098                                                    # water: its shore is where the ground comes out of it
    t.poly([(L * .56 * math.cos(a), B * .56 * math.sin(a), z) for a in (i * math.pi / 12 for i in range(24))], PUDDLE)
    for i in range(40 if t.lod == 0 else 0):                    # clods and stones on the bank
        a, q = i * 2.4, t.rnd.uniform(.60, 1.02)
        x, y = L * q * math.cos(a), B * q * math.sin(a)
        r = t.rnd.uniform(.02, .06) * (1.3 - .5 * q)
        if abs(y) > .62 or abs(x) > 2.8:
            stone(t, x, y, height(x, y) + r * .2, r, EARTH if i % 3 else CAST_, 7)
    return height


MUD = S("rubber", wear=0)                                       # with the dust of everything low it is the darkest wet brown there is
PUDDLE = S("plastic", (.050, .030, .016), 3, wear=0)
REDSOCK, WHITESOCK = S("burlap", (.50, .04, .03), wear=0, scale=.5), S("burlap", (.78, .76, .70), wear=0, scale=.5)


@model(6.2)
def mud_trench_bridge(t):
    """obstacle 7: plank bridge with one rope to hold, over a pool of mud between banks of earth, 6 m along x"""
    H = _mud(t)
    Z = .56
    for s in (-1, 1):
        log(t, (-2.45, s * .32, Z - .02), (2.45, s * .32, Z), .085, .08, TIMBER2, 9, rings=2, bow=-.02)
    n = 21
    for a, b in ((-2.35, .33), (.56, 2.35)) if t.lod == 2 else ():
        t.box(a, b, -.5, .5, Z + .085, Z + .12, TIMBER, skip="b")
    for i in range(n) if t.lod < 2 else ():
        x = -2.35 + 4.7 * i / n
        if i == 12:                                             # missing, its rest hangs at the beam
            with t.at(x + .1, -.34, Z + .08, roll=-28):
                plank(t, -.09, .09, -.16, .16, 0, .035)
            continue
        with t.at(x + .1, 0, Z + .085, yaw=t.rnd.uniform(-3, 3)):
            plank(t, -.097, .097, -.50 + t.rnd.uniform(-.05, .05), .50 + t.rnd.uniform(-.05, .05), 0, .038)
    t.solid([(x, y, z) for x in (-2.45, 2.45) for y in (-.5, .5) for z in (Z - .05, Z + .12)])
    P = []
    for x in (-2.2, 0, 2.2):
        post(t, x, .60, 1.62, .06, lean=(.03 * (x > 0), .05 if not x else 0), z=.1)
        P.append((x, .64, 1.40))
        knot(t, (x, .545, 1.40), (1, 0, 0), .019)
        rope(t, [(x + .083 * math.cos(a), .625 + .085 * math.sin(a), 1.385 + .030 * a / 6.283) for a in (i * math.pi / 5 for i in range(21))], .017, 5)
    rope(t, hang(P[0], P[1], .15, 9) + hang(P[1], P[2], .12, 9)[1:], .020, 7)
    for a in (-1, 1):                                           # guys to the side, clear of the number
        b = V((2.72 * a, 1.74, .20 + max(0, H(2.72 * a, 1.74))))
        rope(t, hang((2.2 * a, .68, 1.40), b, .02, 4), .018, 7)
        rope(t, [(b.x + .052 * math.cos(k), b.y + .052 * math.sin(k), b.z - .02 + .030 * k / 6.283) for k in (i * math.pi / 4 for i in range(13))], .016, 5)
        knot(t, b + V((0, -.06, .03)), b - V((2.2 * a, .68, 1.40)), .018)
        log(t, b + V((.03 * a, .05, -.40)), b + V((-.015 * a, -.03, .12)), .042, .036, n=8)
    boot(t, .42, -.95, H(.42, -.95) + .22, 30, 155)             # a dive, seen from above
    t.solid([(x, y, .45) for x in (1.9, 2.3) for y in (-1.2, 1.2)] + [(x, y, 0) for x in (1.5, 2.9) for y in (-1.5, 1.5)])
    t.solid([(-x, y, .45) for x in (1.9, 2.3) for y in (-1.2, 1.2)] + [(-x, y, 0) for x in (1.5, 2.9) for y in (-1.5, 1.5)])
    with t.at(2.35, -1.15, .0, yaw=-12):
        for y in (-.30, .30):
            log(t, (0, y, .05), (0, y, 1.18), .038, n=8)
        sign(t, "f_schlamm", .035, 0, .98, 0, .74)
    helmet(t, -.75, -.80, H(-.75, -.80) + .01, 20, 12, 10)
    for x, y, s in ((-2.3, -1.3, LEAF), (1.3, 1.9, STRAW), (-3.0, .9, STRAW), (.2, 2.35, LEAF)):
        weed(t, x, y, max(0, H(x, y)) - .01, 9, .3, s)
    sign(t, "n7", 2.29, .61, 1.02, 0, .26, YELLOW)


# ------------------------------------------------------------ shooting range
def crate(t, x, y, z, L=.80, W=.34, H=.28, yaw=0, mark=None, lid=True, st=WOODP):
    """ammunition box, long along y, with battens, latches and rope handles; lid=False: open, lid leaning behind"""
    with t.at(x, y, z, yaw=yaw):
        w, l, k = W / 2, L / 2, .018
        if t.lod:
            t.box(-w, w, -l, l, 0, H, st)
            if mark:
                t.decal(mark, (w + .004, 0, H * .42), (0, 1, 0), (0, 0, 1), L * .56)
            return
        t.box(-w, w, -l, l, .02, .045, st, e=.004)
        for s in (-1, 1):
            t.box(*sorted((s * w, s * (w - k))), -l, l, .0, H - .04, st, e=.004)
            t.box(-w + k, w - k, *sorted((s * l, s * (l - k))), .0, H - .04, st, e=.004)
            for q in (-1, 1):
                t.box(*sorted((s * w, s * (w + .014))), q * l * .72 - .03, q * l * .72 + .03, 0, H - .045, st.dark(.8), e=.003)
            t.tube([(-.07, s * (l + .004), H * .60), (-.06, s * (l + .03), H * .44), (.06, s * (l + .03), H * .44), (.07, s * (l + .004), H * .60)], .010, ROPE, 5)
        if lid:
            t.box(-w - .012, w + .012, -l - .012, l + .012, H - .038, H, st, e=.006)
            for q in (-1, 1):
                t.box(w + .012, w + .020, q * l * .45 - .02, q * l * .45 + .02, H - .10, H - .015, STEEL, e=.003)
        else:
            with t.at(-w - .10, 0, .005, pitch=-14):
                t.box(-.018, .018, -l, l, 0, W, st, e=.005)
        if mark:
            t.decal(mark, (w + .016, 0, H * .42), (0, 1, 0), (0, 0, 1), L * .56)


def coconut(t, x, y, z, r=.085, yaw=0, eyes=True):
    """husked coconut with its three eyes"""
    if t.lod == 2:
        return
    with t.at(x, y, z, yaw=yaw, pitch=t.rnd.uniform(-40, 40)):
        t.ball((0, 0, 0), r, HUSK, 10, squash=(1.12, 1, .98))
        if t.lod == 0 and eyes:
            for a in range(3):
                with t.on((r * 1.06, .024 * math.cos(a * 2.1), .024 * math.sin(a * 2.1)), (0, 1, 0), (0, 0, 1)):
                    t.turn([(.011, .0), (.009, .004)], BLACKP, 6, smooth=0)


HUSK = S("burlap", (.20, .105, .045), wear=0, scale=.8)


def wave_roof(t, x0, x1, y0, y1, z0, z1, pitch=.17):
    """corrugated sheets falling from x0 (height z0) to x1 (z1), in lengths with overlap, with real waves at the eaves; rust has come in from the
    laps, the eaves and the screws and run down the waves"""
    n = max(1, round((y1 - y0) / 1.02))
    a0, a1, rnd = t.rnd.uniform(0, 6), t.rnd.uniform(0, 6), t.rnd
    for i in range(n):
        old = rnd.uniform(-.12, .12)
        green = S("paint", tuple(c * rnd.uniform(.85, 1.15) for c in (.105, .145, .07)), wear=0)
        a, b = y0 + (y1 - y0) * i / n - .03, y0 + (y1 - y0) * (i + 1) / n + .03
        o, k = (.010 if i % 2 else 0), rnd.uniform(-.04, .04)
        m, q = (round((b - a) / pitch) * 4, 7) if t.lod == 0 else (4, 5) if t.lod == 1 else (2, 1)

        def fn(u, v):
            y = a + (b - a) * v
            return (x0 + k + (x1 - x0) * u, y, z0 + (z1 - z0) * u + o + (.020 * math.sin(2 * math.pi * y / pitch) if t.lod == 0 else .01))
        t.begin()
        for c in range(m):                                      # strips of a quarter wave, rust ends at another place in each
            y = a + (b - a) * (c + .5) / m
            lap = math.exp(-min(c, m - 1 - c) / 2.2)
            for d in range(q):
                u = (d + .5) / q
                g = .34 * lap + .42 * math.exp(-(1 - u) * 7) + .22 * math.exp(-u * 9) + .25 * math.sin(y * 2.3 + u * 2.6 + a0) * math.sin(u * 4.1 + y * .9 + a1) + .15 * math.sin(y * 9 + a0) * math.sin(y * 23 + a1) + old
                s = S("rust", (.16, .20, .10), wear=0) if g > .36 else S("rust", (.13, .17, .085), wear=0, shade=.85) if g > .27 and t.lod == 0 else green.but(shade=1 - .25 * max(0, g))
                f = [fn(d / q, c / m), fn((d + 1) / q, c / m), fn((d + 1) / q, (c + 1) / m), fn(d / q, (c + 1) / m)]
                w = [(p[0] / 1.5, p[1] / 1.5) for p in f]
                if (V(f[1]) - V(f[0])).cross(V(f[2]) - V(f[0])).z < 0:
                    f, w = f[::-1], w[::-1]
                t.poly(f, s, uv=w, smooth=60)
            if t.lod < 2:
                f = [V(fn(*p)) - V((0, 0, .004)) for p in ((0, c / m), (1, c / m), (1, (c + 1) / m), (0, (c + 1) / m))]
                t.poly(f if (f[1] - f[0]).cross(f[2] - f[0]).z < 0 else f[::-1], green.dark(.6), smooth=60)
        t.end()
        for x in (.08, .5, .92) if t.lod == 0 else ():          # screws with caps on the crests
            for c in range(3):
                p = fn(x, (c * 2 + 1.25) * pitch / (b - a))
                t.ball((p[0], p[1], p[2] + .004), .012, RUST, 6, lo=0)


def coat(t, x, y, z, st=S("canvas", (.19, .20, .10), wear=0)):
    """jacket hanging limp by its collar on one hook at (x, y, z), in front of +x; all folds run from the hook, the sleeves droop"""
    if t.lod == 2:
        return
    m = (36, 14)[t.lod]
    ph = t.rnd.uniform(0, 6)

    def ring(q, w, d, f=0.0, dy=0.0, hem=0.0):
        """q below the hook, w = half width, d = depth, f = depth of the folds"""
        out = []
        for i in range(m):
            a = -2 * math.pi * i / m
            c, s = math.cos(a), math.sin(a)
            k = f * (math.sin(6 * a + ph + q * 1.2) + .5 * math.sin(11 * a + ph * 2 - q * 2))
            out.append((x + .012 + d * (.5 + .5 * c * (1 + k)), y + dy + w * s * (1 + k * .25), z - q - hem * math.sin(3 * a + ph) - .05 * abs(s) ** 2 * (q < .2) * (q > .04)))
        return out
    t.loft([ring(.0, .028, .030), ring(.030, .046, .050, .05), ring(.060, .060, .062, .10), ring(.095, .088, .070, .18), ring(.16, .125, .078, .26, .004), ring(.26, .138, .082, .34, .008), ring(.40, .128, .084, .40, .012),
            ring(.55, .140, .092, .44, .016), ring(.70, .160, .100, .46, .018, .010), ring(.80, .168, .104, .46, .02, .018), ring(.795, .155, .090, .46, .02, .018), ring(.60, .10, .05, .2, .016)], st, smooth=75)
    for s in (-1, 1):                                           # sleeves: flat, heavy, close to the body
        R = []
        for i, (q, o, dx, a, b) in enumerate(((.125, .070, .050, .030, .030), (.17, .112, .052, .034, .050), (.26, .142, .050, .030, .054), (.38, .156, .052, .028, .050), (.50, .160, .060, .030, .044), (.62, .156, .072, .026, .044), (.73, .150, .080, .027, .046),
                                               (.735, .150, .080, .018, .036))):
            n = (12, 7)[t.lod]
            w = .010 * math.sin(i * 2.3 + s + ph) * (i > 1)
            R.append([(x + dx + w + a * math.cos(k) * (1 + .18 * math.sin(3 * k + i * 1.7)), y + .006 + s * o + .7 * w + b * math.sin(k) * (1 + .12 * math.sin(4 * k + i * 2.1 + ph)), z - q - (.02 * math.sin(k) * s if i < 2 else 0) - s * .01 * i) for k in (-2 * math.pi * j / n for j in range(n))])
        t.loft(R, st.but(shade=.92), smooth=75)
        t.tube([V(p) * 1 for p in R[5]], .006, st.dark(.6), 4, closed=True)      # cuff
    if t.lod:
        return
    for s in (-1, 1):                                           # collar that has folded over, pocket flaps
        t.grid(lambda u, v: (x + .060 + .030 * v + .012 * u, y + s * (.006 + .058 * u), z - .020 - .05 * u - .070 * v * (1 - .45 * u)), 3, 2, st.dark(.8), thick=.005)
        with t.on((x + .119, y + .014 + s * .072, z - .52), (-.35 * s, 1, 0), (0, 0, 1)):
            t.plate([(-.042, -.030), (0, -.045), (.042, -.030), (.042, .012), (-.042, .012)], .010, st.dark(.75), e=.003)
    P = [(x + .086 + .024 * q + .006 * math.sin(q * 9), y + .004 + .020 * q, z - .10 - q) for q in (i * .085 for i in range(9))]
    t.tube(P, .006, st.dark(.6), 4)                             # edge where it buttons, hanging open a little
    for p in P[1::2]:
        with t.on((p[0] + .004, p[1] - .016, p[2]), (0, 1, 0), (0, 0, 1)):
            t.turn([(.012, 0), (.010, .007), (0, .007)], GOLD, 8, smooth=0)
    t.box(x - .004, x + .010, y - .035, y + .035, z - .02, z + .10, WOOD, e=.003)      # hook on a board, the loop of the collar over it
    t.tube([(x + .005, y, z + .06), (x + .050, y, z + .045), (x + .068, y, z + .050), (x + .072, y, z + .080)], .007, STEEL, 6)
    t.tube([(x + .03, y - .022, z - .01), (x + .050, y, z + .055), (x + .03, y + .022, z - .01)], .0045, st.dark(.5), 4)


def _cushion(t, x, y, z, a, b, h, st):
    """fat cushion with piping and a button, somebody sat on it"""
    def f(s):
        def g(u, v):
            p, q = 2 * u - 1, 2 * v - 1
            k = max(0, (1 - abs(p) ** 3.5) * (1 - abs(q) ** 3.5)) ** .5
            return (x + s * a / 2 * p * 1, y + b / 2 * q, z + h * .45 + s * h * .5 * k * (1 - .45 * math.exp(-9 * (p * p + q * q))))
        return g
    t.grid(f(1), 10, 10, st, smooth=80)
    t.grid(f(-1), 6, 6, st, smooth=80)
    e = .03
    t.tube([(*p, z + h * .45) for p in rect(x - a / 2, x + a / 2, y - b / 2, y + b / 2, e, 3)], .009, st.dark(.6), 4, closed=True)
    if t.lod == 0:
        t.ball((x, y, z + h * .72), .016, st.dark(.6), 8, squash=(1, 1, .5))


@model(8.6)
def shooting_range(t):
    """firing line for four, 8 m wide (y), shooting towards +X: roof on posts, counter with sandbags, ammunition boxes, bench"""
    Y = 3.9
    ys = [-Y, -Y / 3, Y / 3, Y]
    for y in ys:
        for x, h in ((1.15, 2.72), (-1.45, 2.30)):
            log(t, (x, y, 0), (x, y, h), .085, .075, TIMBER, 9)
            t.solid([(x + a, y + b, z) for a in (-.08, .08) for b in (-.08, .08) for z in (0, h)])
        log(t, (1.62, y, 2.83), (-1.85, y, 2.27), .062, .055, TIMBER2, 8)
        t.tube([(1.15, y, 2.0), (.50, y, 2.62)], .035, TIMBER2, 6)
    for x, z in ((1.15, 2.84), (-.15, 2.63), (-1.45, 2.42)) if t.lod < 2 else ():    # purlins in two lengths
        for s in (-1, 1):
            t.box(x - .045, x + .045, *sorted((0, s * (Y + .30))), z - .03, z + .05, TIMBER2, e=.006)
    wave_roof(t, 1.75, -1.95, -Y - .32, Y + .32, 2.985, 2.390)
    # counter: planks on trestles, a sandbag and a mat for each lane
    for i in range(3):
        for s in (-1, 1):
            plank(t, .74 + i * .195, .93 + i * .195, *sorted((.006 * s, s * (Y + .1 + .03 * (i % 2)))), .965, 1.02, .010)
    for y in (-3.6, -1.9, 0, 1.9, 3.6):
        for x in (.84, 1.20):
            t.box(x - .050, x + .050, y - .050, y + .050, 0, .965, TIMBER2, e=.010, skip="tb" if t.lod else "")
        if t.lod == 2:
            continue
        t.box(.74, 1.30, y + .050, y + .085, .86, .965, TIMBER2, e=.006)
        t.box(.80, 1.24, y + .050, y + .080, .22, .32, TIMBER2, e=.006)
        t.tube([(.84, y - .065, .28), (1.20, y - .065, .90)], .026, TIMBER2, 7)
    t.solid([(x, y, z) for x in (.75, 1.3) for y in (-Y - .1, Y + .1) for z in (0, 1.02)])
    for i in range(4):
        y = -2.92 + i * 1.95
        if i < 3:
            sack(t, 1.06, y + .02, 1.02, 90, .58, .36, .17, nu=10, nv=12)
            sack(t, 1.07, y - .03, 1.165, 84, .50, .30, .15, nu=10, nv=12) if i == 1 else None
        for k in range(7) if t.lod == 0 else ():                # cut marks and empty cases
            a, b, c = t.rnd.uniform(-.4, .4), t.rnd.uniform(.02, .07), t.rnd.uniform(.78, 1.24)
            with t.at(c, y - .55 + a * .5, 1.0205, yaw=t.rnd.uniform(60, 120)):
                t.box(-b, b, -.0022, .0022, 0, .0012, BLACKP.but(shade=.5), e=0, skip="b")
            if k < 4:
                with t.at(1.0 + a * .5, y + .50 + b, 1.030, yaw=k * 80):
                    t.rod((-.028, 0, 0), (.028, 0, 0), .009, GOLD, 8)
        sign(t, f"n{i + 1}", 1.77 - .05, y, 2.80, 0, .25, YELLOW, .03)
        t.box(-.42, .55, y - .42, y + .42, .0, .028, S("canvas", (.10, .11, .055), wear=0), e=.010, skip=under(t)) if i != 2 else None
    # lane 4: cushion, thermos, mug - the lane of somebody with time
    _cushion(t, 1.05, 2.92, 1.02, .38, .42, .15, S("canvas", (.42, .07, .09), wear=0))
    with t.at(.95, 2.42, 1.02):
        t.turn([(0, 0), (.045, 0), (.047, .01), (.045, .22), (.032, .25), (.037, .26), (.035, .32), (0, .325)], RED, 12, caps=False, sts=[STEEL, STEEL, RED, STEEL, STEEL, WHITE, WHITE])
    for y in (-.95, 2.28):                                      # mugs
        with t.at(1.0, y, 1.02):
            t.turn([(0, 0), (.036, 0), (.040, .085), (.035, .085), (.032, .012), (0, .012)], WHITE, 10, caps=False)
            t.tube([(0, .038, .07), (0, .065, .06), (0, .060, .025), (0, .037, .02)], .005, WHITE, 4)
    # ear defenders on a nail, board, coat, flag
    for s in (-1, 1):
        t.ball((1.05, -Y / 3 + s * .085, 1.70), .046, RED, 9, squash=(1, .55, 1.25))
    t.tube([(1.05, -Y / 3 + .105 * math.cos(a), 1.72 + .125 * math.sin(a)) for a in (i * math.pi / 8 for i in range(9))], .010, BLACKP, 5)
    sign(t, "f_schiess", -1.37, 2.6, 1.72, 0, 1.10, WHITEP)
    for y in (2.05, 3.15):
        t.box(-1.42, -1.37, y - .03, y + .03, 1.35, 2.36, TIMBER2, e=.005)
    # back: half-height boards, bench, boxes
    for i in range(4):
        for a, b in zip(ys[:-1], ys[1:]):
            if a < -1.4 or b > 1.4:
                if not (i == 2 and b > 2):
                    plank(t, -1.56, -1.53, a - .06, b + .06, .12 + i * .21, .30 + i * .21)
    t.solid([(x, y, z) for x in (-1.58, -1.5) for y in (-Y, -Y / 3) for z in (0, .95)])
    t.solid([(x, y, z) for x in (-1.58, -1.5) for y in (Y / 3, Y) for z in (0, .95)])
    t.box(-1.38, -1.08, 1.5, 3.7, .42, .46, TIMBER, e=.008)
    for y in (1.7, 3.5):
        t.box(-1.34, -1.12, y - .03, y + .03, 0, .42, TIMBER2, e=.006)
    for y in ys:
        foot(t, 1.15, y, .26, .07, 2)
        foot(t, -1.45, y, .26, .07, 2)
    crate(t, -1.20, -3.35, 0, yaw=2, mark="munition")
    crate(t, -1.22, -2.42, 0, yaw=-3, mark="kokos")
    crate(t, -1.18, -3.0, .28, yaw=5, mark="enten")
    crate(t, -.55, -3.42, 0, yaw=78, mark="munition", lid=False)
    for i in range(5):
        coconut(t, -.75 + .1 * i, -3.42 + .05 * (i % 2), .13, .08)
    coat(t, -1.37, -Y / 3, 1.85)
    bucket(t, -.95, 1.15)
    log(t, (-.95, 3.98, .12), (-1.36, 3.95, 1.5), .014, n=6, st=WOOD)
    t.box(-1.02, -.86, 3.80, 4.14, .0, .12, S("canvas", (.35, .25, .10), wear=0), e=.02)


def ribbon(pts, w):
    """outline of a band along the points, w = width at each"""
    L, R = [], []
    for i, (x, y) in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        n = (-(b[1] - a[1]) / d * w[i] / 2, (b[0] - a[0]) / d * w[i] / 2)
        L.append((x + n[0], y + n[1]))
        R.append((x - n[0], y - n[1]))
    return R + L[::-1]


def oval(cx, cy, rx, ry, n=18, a0=0):
    return [(cx + rx * math.cos(a0 + 2 * math.pi * i / n), cy + ry * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def _figure(t, y, parts, holes=(), z=.0, turn=0, arm=True):
    """cut-out figure facing +x: parts = (outline, surface, layer); holes = hits as (y, z)"""
    with t.at(0, y, z, yaw=turn):
        if arm:
            t.box(-.045, -.012, -.022, .022, -.30, .45, DARK, e=.004)
        with t.on((0, 0, 0), (0, 1, 0), (0, 0, 1)):
            top = 0
            for o, st, k in parts:
                n = (1, 2, 4)[t.lod]
                if t.lod == 2 and k and abs(area2(o)) < .12:
                    continue
                t.plate(o[::n] if len(o) > 14 else o, .016 if k == 0 else .006, st, e=.003, z=0 if k == 0 else .016 + .005 * (k - 1))
            top = .016 + .005 * max(k for _, _, k in parts) + .002
            for a, b in holes if t.lod == 0 else ():
                with t.at(a, b, top):
                    t.turn([(.030, -.008), (.024, .0015), (.012, .002)], S("plywood", (1, 1, 1), wear=0), 7, smooth=0, sts=[PLY, PLY])
                    t.turn([(.013, .0), (.011, .003)], BLACKP.but(shade=.4), 7, smooth=0)


PINK, PINKD = S("paint", (.72, .17, .22), wear=0), S("paint", (.52, .085, .13), wear=0)
CARD = S("plywood", wear=0, scale=.8)


def flamingo(t, y, holes, turn=0):
    neck = soften([(.20, .80), (.36, .92), (.30, 1.14), (.10, 1.22), (.10, 1.44), (.27, 1.50)], .12, 3)
    n = len(neck)
    _figure(t, y, [
        (soften([(-.50, .88), (-.28, .96), (.05, .98), (.30, .86), (.30, .66), (.10, .54), (-.16, .58)], .10, 3), PINK, 0),
        (ribbon(neck, [.15 - .05 * i / n for i in range(n)]), PINK, 1),
        (soften([(-.44, .84), (-.10, .88), (.14, .78), (.02, .64), (-.18, .66)], .08, 3), PINKD, 1),
        (oval(.27, 1.49, .105, .085, 14), PINK, 2),
        (soften([(.33, 1.55), (.47, 1.49), (.49, 1.33), (.41, 1.36), (.34, 1.43)], .03, 2), BLACKP, 3),
        (oval(.285, 1.515, .022, .022, 8), WHITE, 3)], holes, turn=turn, arm=False)
    with t.at(0, y, 0, yaw=turn):                               # stands on one leg
        t.rod((.008, .0, -.30), (.008, .02, .60), .018, PINKD, 7)
        t.tube([(.008, -.06, .60), (.008, -.16, .36), (.008, -.03, .22)], .015, PINKD, 6)


def general(t, y, holes, turn=0, arms=True):
    """the general, of cardboard: cap too large, moustache, many medals; arms=False: to look out of something"""
    coat_ = S("paint", (.16, .175, .075), wear=0)
    skin = S("paint", (.56, .31, .17), wear=0)
    bust = [(-.36, .62), (.36, .62), (.38, .98), (.22, 1.09), (-.22, 1.09), (-.38, .98)]
    _figure(t, y, [
        (soften([(-.37, .60), (.37, .60), (.40, 1.0), (.22, 1.12), (.15, 1.20), (.24, 1.34), (.22, 1.55), (-.22, 1.55), (-.24, 1.34), (-.15, 1.20), (-.22, 1.12), (-.40, 1.0)], .05, 2), CARD, 0) if not arms else
        (soften([(-.30, .02), (.30, .02), (.33, .50), (.43, .82), (.60, .66), (.47, .46), (.56, .38), (.74, .66), (.50, 1.02), (.22, 1.12), (.15, 1.20), (.24, 1.34), (.22, 1.55), (-.22, 1.55), (-.24, 1.34), (-.15, 1.20), (-.22, 1.12), (-.46, 1.0), (-.56, .42), (-.40, .38)], .05, 2), CARD, 0),
        (soften(bust, .04, 2), coat_, 1) if not arms else
        (soften([(-.285, .04), (.285, .04), (.315, .50), (.42, .87), (.625, .665), (.50, .47), (.55, .42), (.70, .66), (.48, .99), (.20, 1.09), (-.20, 1.09), (-.44, .97), (-.53, .44), (-.41, .41), (-.33, .80)], .04, 2), coat_, 1),
        (soften([(-.16, 1.06), (.16, 1.06), (.21, 1.20), (.20, 1.52), (-.20, 1.52), (-.21, 1.20)], .07, 2), skin, 2),
        (soften([(-.24, 1.46), (.24, 1.46), (.25, 1.53), (.44, 1.72), (.20, 1.84), (-.20, 1.84), (-.44, 1.72), (-.25, 1.53)], .05, 2), coat_.dark(.8), 3),
        (soften([(-.26, 1.44), (.26, 1.44), (.20, 1.39), (-.20, 1.39)], .03, 2), BLACKP, 4),
        *([(rect(-.33, .33, .55, .61), BLACKP, 2), (rect(-.05, .05, .535, .625, .01, 1), YELLOW, 3)] if arms else []),
        *[(oval(.10 + .085 * (i % 3), .92 - .09 * (i // 3), .032, .032, 8), (YELLOW, WHITE, RED)[i % 3], 2) for i in range(6)],
        *[(soften([(s * .25, 1.01), (s * .46, .94), (s * .48, 1.0), (s * .26, 1.07)], .01, 1), YELLOW, 2) for s in (-1, 1)]], holes, turn=turn)
    with t.at(0, y, 0, yaw=turn):
        t.decal("f_general", (.027, 0, 1.28), (0, 1, 0), (0, 0, 1), .36)
        t.decal("emblem", (.032, 0, 1.66), (0, 1, 0), (0, 0, 1), .20)


@model(6.4)
def target_row(t):
    """five targets on springs behind a low wall of planks, 6 m along y, seen from +X: coconut, flamingo, cardboard general, ring target, duck"""
    Y = 3.0
    for s in (-1, 1):
        for x0, hh in ((.30, 3), (-.34, 2)):
            if t.lod == 2:
                t.box(x0, x0 + .035, *sorted((0, s * Y)), .02, .01 + .165 * hh, TIMBER)
            for i in range(hh) if t.lod < 2 else ():
                plank(t, x0, x0 + .035, *sorted((.01 * s, s * Y)), .02 + .165 * i, .175 + .165 * i)
        for y in (.06, 1.45, 2.92):
            log(t, (.25, s * y, 0), (.25, s * y, .56), .045, .04, TIMBER2, 7)
            log(t, (-.28, s * y, 0), (-.28, s * y, .40), .045, .04, TIMBER2, 7)
    for s in (-1, 1):                                           # sand blown against the wall, in front more than behind
        def bank(u, v):
            y = (v - .5) * 6.1
            out = .55 + .22 * math.sin(y * 1.5 + 1) + .10 * math.sin(y * 4.1)
            h = (.30 + .10 * math.sin(y * 1.1 + 2)) * (1 - u) ** 1.9 * min(1, 5 * v, 5 * (1 - v))
            return (.32 + out * u, y, h) if s > 0 else (-.33 - out * .6 * (1 - u), y, h * 0 + .20 * u ** 1.9 * min(1, 5 * v, 5 * (1 - v)))
        drift(t, bank, 6, 40, 16 if s > 0 else 5)
    t.solid([(x, y, z) for x in (-.34, .34) for y in (-Y, Y) for z in (0, .5)])
    t.rod((0, -Y - .1, .20), (0, Y + .1, .20), .022, RUST, 8)   # shaft they fold down on
    for s in (-1, 1):
        t.box(-.30, .30, *sorted((s * (Y - .04), s * Y)), .0, .36, TIMBER2, e=.006)
    with t.at(0, Y + .12, .20):                                 # crank and rope
        t.turn([(.12, 0), (.12, .015), (.09, .03), (.09, .07), (.12, .085), (.12, .10)], RUST, 14, axis="y")
        t.rod((0, .10, 0), (.14, .10, .14), .012, RUST, 6)
        t.rod((.14, .09, .14), (.14, .22, .14), .016, WOOD, 7)
    # coconut in a helmet
    husk = S("burlap", (.24, .125, .05), wear=0)
    _figure(t, -2.4, [(oval(0, .82, .37, .40, 20), husk, 0), (soften([(-.42, .98), (.42, .98), (.34, 1.16), (.16, 1.30), (-.16, 1.30), (-.34, 1.16)], .08, 3), OLIVE, 1), (rect(-.45, .45, .95, 1.01, .025, 2), OLIVE.dark(.7), 2)], ((.24, .60), (-.28, .88), (.10, 1.18)))
    t.decal("f_kokos", (.024, -2.4, .78), (0, 1, 0), (0, 0, 1), .46)
    with t.at(0, 0, .02):
        flamingo(t, -1.25, ())                                  # nobody has ever hit it
    general(t, 0, ((.20, .30), (-.36, .70), (.56, .58), (-.30, 1.74), (.02, .20)), 4)
    _figure(t, 1.25, [(oval(0, .95, .42, .42, 20), PLY, 0), (oval(0, .95, .40, .40, 20), WHITE, 1)], ())
    t.decal("target", (.024, 1.25, .95), (0, 1, 0), (0, 0, 1), .80)
    for a, b in ((.30, 1.22), (-.35, .78), (.33, .70)):
        with t.on((.027, 1.25 + a, b), (0, 1, 0), (0, 0, 1)):
            t.turn([(.020, -.004), (.013, .003)], PLY, 7, smooth=0)
            t.turn([(.011, .0), (.010, .004)], BLACKP, 7, smooth=0)
    duck = soften([(-.44, .84), (-.30, .74), (.0, .78), (.10, .88), (.06, 1.02), (.12, 1.22), (.30, 1.24), (.42, 1.10), (.36, .94), (.40, .70), (.26, .50), (-.20, .48), (-.40, .60)], .09, 3)
    _figure(t, 2.4, [(duck, YELLOW, 0), (soften([(-.26, .70), (.12, .72), (.10, .58), (-.14, .56)], .06, 3), YELLOW.dark(.7), 1), (soften([(.37, 1.08), (.52, 1.06), (.54, 1.01), (.38, .98)], .02, 2), LAMPO_, 1), (oval(.28, 1.11, .035, .035, 8), BLACKP, 1)], ((-.05, .62), (.22, .84)))
    for x, y, n, h, st in ((.50, -1.72, 10, .26, LEAF), (.58, -1.55, 6, .17, STRAW), (.44, -1.86, 5, .14, LEAF), (.47, 1.95, 9, .28, STRAW), (.60, 2.12, 5, .15, LEAF), (-.44, .8, 9, .25, LEAF), (.52, 2.85, 6, .2, LEAF)):
        weed(t, x, y, 0, n, h, st)


LAMPO_ = S("paint", (.62, .16, .02), wear=0)


def _mock_tank(t):
    """mock-up of a tank nailed together from odd boards, open at the back; front = +y, shown side = +x. Its base is at z = 0"""
    boards = (OLIVEB, OLIVEB, OLIVEB.dark(.75), TANB, TIMBER, OLIVEB.dark(1.25))
    prof = [(-.88, .0), (.66, .0), (.94, .20), (.72, .54), (-.88, .54)]      # hull from the side: (y, z)

    def clip(z0, z1):
        """part of the hull side between two heights"""
        def y1(z):
            return .66 + .28 * z / .20 if z < .20 else .94 - .22 * (z - .20) / .34
        zs = [z0] + ([.20] if z0 < .20 < z1 else []) + [z1]
        return [(-.90 + t.rnd.uniform(-.03, .03), z1), (-.90 + t.rnd.uniform(-.03, .03), z0)] + [(y1(z) + .012, z) for z in zs]
    if t.lod == 2:                                              # from far away two closed bodies
        with t.on((.404, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate(prof, .80, OLIVEB, z=-.80)
            t.plate([(-.50, .54), (.44, .54), (.30, .922), (-.50, .922)], .62, OLIVEB.dark(.85), z=-.71)
        return .922
    row = ((.0, .135), (.142, .27), (.278, .405), (.413, .54))
    for i, (a, b) in enumerate(row):
        st = (OLIVEB, OLIVEB.dark(.8), TANB, OLIVEB)[i]
        o = clip(a, b)
        with t.on((.38, 0, 0), (0, 1, 0), (0, 0, 1)):
            if i == 3 and t.lod == 0:                           # top board in two pieces, the joint open
                t.plate([(o[0][0], b), (o[1][0], a), (-.17, a), (-.15, b)], .024, TIMBER.but(shade=.8), e=.005, grain=(1, 0, 0))
                t.plate([(-.135, b), (-.155, a), *o[2:]], .024, st, e=.005, grain=(1, 0, 0))
            else:
                t.plate(o, .024, st.but(shade=t.rnd.uniform(.8, 1)), e=.005, grain=(1, 0, 0))
            t.bolts([(y, (a + b) / 2 + s * .035) for y in (-.82, -.08, .60) for s in (-1, 1)], .007, DARK, 5)
    for y in (-.82, -.08, .60):            # frame behind the boards
        t.box(.335, .378, y - .03, y + .03, .0, .53, TIMBER2, e=.004)
        t.box(-.38, -.335, y - .03, y + .03, .0, .53, TIMBER2, e=.004)
        t.box(-.335, .335, y - .025, y + .025, .47, .53, TIMBER2, e=.004)
    t.box(-.40, -.378, -.88, .66, .41, .53, TIMBER, e=.005)      # open back: one rail and a brace
    t.tube([(-.39, -.80, .04), (-.39, .58, .42)], .022, TIMBER2, 5)
    for (y0, z0), (y1, z1), m in ((prof[1], prof[2], 2), (prof[2], prof[3], 3)):      # front, across
        for i in range(m):
            P = lambda k, x: (x, y0 + (y1 - y0) * k, z0 + (z1 - z0) * k)      # noqa: E731
            a, b = i / m + .012, (i + 1) / m - .012
            t.panel(P(a, .405), P(a, -.40), P(b, -.40), P(b, .405), .022, boards[(i + m) % 6].but(shade=t.rnd.uniform(.8, 1)), e=.004, grain=(1, 0, 0))
    for i in range(3):                      # rear
        m = 3
        t.box(-.40, .40, -.915, -.892, .01 + i * .53 / m, (i + 1) * .53 / m, boards[i + 1], e=.005)
    m = 8
    for i in range(m):                                          # deck
        a, b = -.90 + 1.62 * i / m, -.90 + 1.62 * (i + 1) / m - .008
        t.box(-.41 + t.rnd.uniform(-.015, .015), .415 + t.rnd.uniform(-.01, .015), a, b, .54, .562, boards[(i * 5 + 1) % 6].but(shade=t.rnd.uniform(.75, 1)), e=.005)
    # turret: smaller, with slanted front
    z0, z1 = .562, .90
    for i in range(3):
        m = 3
        a, b = z0 + (z1 - z0) * i / m + .004, z0 + (z1 - z0) * (i + 1) / m - .004
        f = lambda z: .44 - .14 * (z - z0) / (z1 - z0)      # noqa: E731
        with t.on((.29, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate([(-.50, b), (-.50, a), (f(a), a), (f(b), b)], .024, (OLIVEB, TANB, OLIVEB.dark(.8))[i], e=.005, grain=(1, 0, 0))
            t.bolts([(y, (a + b) / 2 + s * .03) for y in (-.45, .26) for s in (-1, 1)], .007, DARK, 5)
        t.panel((.315, f(a), a), (-.30, f(a), a), (-.30, f(b), b), (.315, f(b), b), .022, (OLIVEB.dark(.8), OLIVEB, TIMBER)[i], e=.004, grain=(1, 0, 0))
        t.box(-.30, .30, -.512, -.49, a, b, (TANB, OLIVEB, TIMBER2)[i], e=.005)
    for y in (-.46, .24):
        for x in (-.30, .25):
            t.box(x, x + .04, y - .02, y + .02, z0, z1, TIMBER2, e=.004)
    hole = oval(0, -.08, .212, .287, (18, 10)[t.lod])
    with t.at(0, 0, z1):
        t.plate([(-.33, -.53), (.33, -.53), (.33, .33), (-.33, .33)], .022, OLIVEB, e=.005, holes=[hole], grain=(0, 1, 0))
    return z1 + .022


def _track(t, x, y0, y1, zc, h):
    """band of rubber lugs round four wheels made of sawn discs and old tyres, in front of +x"""
    n = (7, 4, 2)[t.lod]

    def loop(r):
        return [(y1 + r * math.sin(a), zc - r * math.cos(a)) for a in (math.pi * i / n for i in range(n + 1))] + [(y0 - r * math.sin(a), zc + r * math.cos(a)) for a in (math.pi * i / n for i in range(n + 1))]
    with t.on((x, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.plate(loop(h), .085, TYRE.but(shade=.8), e=.004, holes=[loop(h - .022)])
        if t.lod == 0:
            P = loop(h)
            L = [math.dist(P[i], P[(i + 1) % len(P)]) for i in range(len(P))]
            m = round(sum(L) / .085)
            for j in range(m):
                d, i = (j + .5) * sum(L) / m, 0
                while d > L[i]:
                    d, i = d - L[i], i + 1
                p, q = V((*P[i], 0)), V((*P[(i + 1) % len(P)], 0))
                c, e = p.lerp(q, d / L[i]), (q - p).normalized()
                with t.on((c.x, c.y, 0), e, (0, 0, 1)):         # local z = outwards
                    t.box(-.026, .026, -.004, .092, -.004, .016, TYRE, e=0, skip="b")
    for i in range(4):
        y = y0 + (y1 - y0) * i / 3
        R = h - .026
        with t.at(x, y, zc):
            t.turn([(R, .012), (R, .06), (R * .93, .075), (R * .70, .078), (R * .66, .062)], TYRE, 24, axis="x", caps=False, smooth=40)
            t.turn([(0, .060), (R * .25, .060), (R * .67, .060)], (OLIVEB, OLIVEB, TANB, OLIVEB)[i], 24, axis="x", caps=False)
            if t.lod == 0:
                t.turn([(.036, .058), (.036, .085), (.026, .094), (0, .094)], RUST, 12, axis="x", caps=False)
                for k in range(5):
                    a = k * 1.2566 + i
                    t.rod((.058, R * .46 * math.cos(a), R * .46 * math.sin(a)), (.070, R * .46 * math.cos(a), R * .46 * math.sin(a)), .010, STEEL, 6)


@model(4.0)
def target_row_b(t):
    """moving target: the general in a tank nailed together from old boards, on a trolley on rails of 4 m, pulled by a rope"""
    for s in (-1, 1):
        ibeam(t, (s * .38, -2.0, .10), (s * .38, 2.0, .10), (0, 0, 1), .10, .07, RUST)
    for i in range(0, 8, 1 if t.lod < 2 else 2):
        y = -1.9 + i * .54
        t.box(-.55, .55, y - .07, y + .07, -.02, .05, TIMBER2, e=.008, skip=under(t))
    with t.at(0, -.25, 0):
        for s in (-1, 1):
            for q in (-.60, .60) if t.lod < 2 else ():
                with t.at(s * .38, q, .25):                     # flanged wheels in bearings below the floor
                    t.turn([(0, -.025), (.10, -.025), (.10, .018), (.125, .018), (.125, .030), (.05, .030), (.05, .04), (0, .04)], RUST, 18, axis="x", caps=False)
        for q in (-.60, .60):
            t.rod((-.42, q, .25), (.42, q, .25), .018, DARK, 8)
            for s in (-1, 1):
                t.box(*sorted((s * .25, s * .31)), q - .05, q + .05, .22, .345, TIMBER2, e=.005)
        n = (5, 5, 1)[t.lod]
        for i in range(n):
            plank(t, -.50 + i / n, -.50 + (i + 1) / n - .01, -.95, .95, .34, .375)
        with t.at(0, 0, .375):
            top = .375 + _mock_tank(t)
            _track(t, .406, -.62, .58, .195, .185)
            t.solid([(x, y, z) for x in (-.4, .5) for y in (-.9, .9) for z in (0, .56)])
        for x, y, w in ((.431, -.30, .5), (.431, .55, .4)):
            t.decal("grime", (x, y, .83), (0, 1, 0), (0, 0, 1), w)
        # gun: two stove pipes, taped, with a cork on a string
        t.rod((0, .34, 1.10), (0, .42, 1.10), .095, OLIVEB, 16, r2=.075)
        t.rod((0, .38, 1.10), (0, .98, 1.10), .058, PIPE, 18)
        t.rod((0, .93, 1.10), (0, 1.46, 1.10), .050, PIPE.dark(.8), 18)
        with t.at(0, 0, 1.10):
            for a, b in ((.90, .99), (.60, .63)):
                t.turn([(.0595, a), (.0625, a + .004), (.0625, b - .004), (.0595, b)], STRAW, 18, axis="y", caps=False)
            t.turn([(.050, 1.40), (.066, 1.41), (.066, 1.50), (.046, 1.50), (.044, 1.36), (0, 1.36)], BLACKP, 18, axis="y", caps=False)
            if t.lod == 0:
                t.tube(hang((.05, 1.44, -.045), (.06, 1.52, -.30), .05, 6), .004, ROPE, 3)
                t.rod((.06, 1.52, -.30), (.06, 1.52, -.385), .045, S("cast", (.36, .22, .11), wear=0), 12, r2=.036)
        t.decal("emblem", (.3155, -.06, 1.115), (0, 1, 0), (0, 0, 1), .25)
        # hatch: coaming, lid thrown back, the general in it, two struts from his back to the deck
        with t.at(0, -.08, top, scale=(.90, 1.22, 1)):
            t.turn([(.235, -.02), (.235, .045), (.262, .055), (.285, .045), (.285, 0)], OLIVEB.dark(.7), 22, caps=False)
            t.poly([(.24 * math.cos(a), .24 * math.sin(a), -.10) for a in (i * math.pi / 6 for i in range(12))], BLACKP)
        with t.at(-.02, -.08, top - .66, yaw=3, scale=(1, .84, 1)):
            general(t, 0, ((.18, .88), (-.30, 1.74)), 0, arms=False)
        if t.lod < 2:
            for s in (-1, 1):
                t.tube([(-.30, -.08 + s * .16, top + .02), (-.045, -.08 + s * .07, top + .42)], .016, TIMBER2, 5)
            t.box(-.34, -.29, -.30, .14, top, top + .035, TIMBER2, e=.005)
            t.box(-.066, -.040, -.20, .05, top + .40, top + .44, TIMBER2, e=.005)
        for x, y, r in ((-.12, -.55, 8), (-.05, .28, 95)):      # ballast, seen from the open back
            sack(t, x, y, .375, r, .52, .32, .17, nu=8, nv=8)
    t.tube([(0, -2.1, .28), (0, -1.2, .36)], .010, ROPE, 4)
    t.tube([(0, .70, .36), (0, 2.1, .28)], .010, ROPE, 4)


# ------------------------------------------------------------ camouflage net
LEAVES = [S("canvas", c, wear=0) for c in ((.085, .105, .042), (.13, .15, .060), (.20, .17, .075), (.060, .080, .034), (.27, .20, .095))]


def camo_net(t, f, n=(23, 19), calm=()):
    """f(u, v) -> point of the net, outside = du x dv: a mesh of dark cord with a thicker rim, and small scraps of cloth of any shape tied into it,
    curled, in all directions, some hang down at the rim, small ones near the points calm. Far models: fewer and larger scraps, then a sheet"""
    if t.lod == 2:
        t.grid(f, 28, 28, LEAVES[0], smooth=80)
        t.grid(lambda u, v: V(f(1 - u, v)) - V((0, 0, .05)), 28, 28, LEAVES[3], smooth=80)
        return
    r, CORD = t.rnd, S("canvas", (.085, .080, .045), wear=0)
    n = n if t.lod == 0 else (10, 8)

    def frame(u, v):
        e = .01
        a, b = V(f(min(1, u + e), v)) - V(f(max(0, u - e), v)), V(f(u, min(1, v + e))) - V(f(u, max(0, v - e)))
        return V(f(u, v)), a.normalized(), b.normalized(), a.cross(b).normalized()
    t.begin()
    for m, q, g in ((n[0], n[1], lambda a, b: (a, b)), (n[1], n[0], lambda a, b: (b, a))):      # cords: flat bands, seen from above and below
        for i in range(1, m):
            P = []
            for k in range(q + 1):
                p, a, b, c = frame(*g(i / m, k / q))
                w = (a if m == n[0] else b) * (.0055, .012)[t.lod]
                d = a * .05 * r.uniform(-1, 1) + b * .05 * r.uniform(-1, 1)
                P.append((p + d - w, p + d + w))
            for (a, b), (c, d) in zip(P[:-1], P[1:]):
                t.poly([a, b, d, c], CORD, smooth=60)
                t.poly([c, d, b, a], CORD, smooth=60)
    t.end()
    for g in (lambda k: (k, 0), lambda k: (k, 1), lambda k: (0, k), lambda k: (1, k)):
        q = (26, 8)[t.lod]
        t.tube([f(*g(k / q)) for k in range(q + 1)], .011, S("corr", (.16, .13, .07), wear=0), (4, 3)[t.lod], caps=False)
    t.begin()
    count, big = ((1650, 1.0), (300, 2.3))[t.lod]
    for i in range(count):                                      # evenly spread, but never in rows
        u, v = (i * .7548777 + r.uniform(-.01, .01)) % 1, (i * .5698403 + r.uniform(-.01, .01)) % 1
        rim = i % 12 == 0
        if rim:
            u, v = r.choice(((u, .003), (u, .997), (.997, v), (u, .997)))
        p, a, b, c = frame(u, v)
        k = r.uniform(0, 6.3)
        x, y = a * math.cos(k) + b * math.sin(k), b * math.cos(k) - a * math.sin(k)
        L, W = r.uniform(.07, .15) * big, r.uniform(.045, .085) * big
        if min(math.dist(p[:2], q[:2]) for q in calm) < .35:
            L, W = L * .55, W * .55
        if rim:
            L *= .7                                             # rag that hangs from the rim
            x, y, p = V((r.uniform(-.3, .3), r.uniform(-.3, .3), -1)).normalized(), a if v in (.003, .997) else b, p - V((0, 0, L * .55))
            c = x.cross(y).normalized()
        c1, c2, fold = r.uniform(.15, .75) * L, r.uniform(-.35, .6) * L, r.uniform(-.25, .4) * W
        j = lambda q=.28: r.uniform(1 - q, 1 + q)               # noqa: E731
        Q = [[p - x * L * j() - y * W * .7 * j(.5) + c * c1 * j(), p - x * L * j() + y * W * .6 * j(.5) + c * c1 * j()],
             [p - x * L * .1 * j() - y * W * 1.15 * j() + c * fold, p - x * L * .1 * j() + y * W * 1.15 * j() + c * r.uniform(-.01, .03)],
             [p + x * L * j() - y * W * .45 * j(.5) + c * c2 * j(), p + x * L * j() + y * W * .55 * j(.5) + c * c2 * j()]]
        st = LEAVES[int((math.sin(p.x * 2.1 + 1 + math.sin(p.y * 1.7)) + math.sin(p.y * 2.3 + p.x) + 2) * 1.0 + r.uniform(0, 1.0)) % 5].but(shade=r.uniform(.8, 1))
        if i % 3:                                               # most are torn off at one end
            Q = [[Q[0][0], Q[0][1]], [Q[1][0] + x * L * .6, Q[1][1] + x * L * .2]] if i % 2 else [[Q[0][0], Q[1][1]], [Q[2][0], Q[2][1]]]
        for (A, B), (C, D) in zip(Q[:-1], Q[1:]):
            for q in ([A, C, B], [B, C, D]):
                t.poly(q, st, smooth=75)
                t.poly(q[::-1], st.dark(.8), smooth=75)
    t.end()


def folding_chair(t, x, y, yaw=0, st=S("canvas", (.30, .25, .13), wear=0)):
    """camp chair of crossed tubes, looks towards +x; the cloth is worn to the shape of who sat there"""
    if t.lod == 2:
        return
    with t.at(x, y, 0, yaw=yaw):
        for s in (-1, 1):
            t.tube([(.24, s * .25, .0), (-.20, s * .25, .46), (-.29, s * .25, .90)], .013, DARK, 8, bend=.06)
            t.tube([(-.24, s * .225, .0), (.22, s * .225, .47)], .013, DARK, 8)
            t.rod((-.22, s * .25, .66), (.20, s * .25, .68), .020, WOOD, 7)      # arm rest on its strut
            t.rod((.19, s * .25, .68), (.215, s * .237, .46), .010, DARK, 6)
        t.rod((.235, -.25, .02), (.235, .25, .02), .010, DARK, 6)
        t.rod((-.235, -.23, .02), (-.235, .23, .02), .010, DARK, 6)
        t.grid(lambda u, v: (-.20 + .43 * u, -.232 + .464 * v, .475 - (.085 - .03 * u) * math.sin(math.pi * v) ** .8 + .006 * math.sin(v * 19 + u * 6)), 6, 8, st, thick=.007, smooth=70)
        t.grid(lambda u, v: (-.222 - .070 * u - .060 * math.sin(math.pi * v) ** .8, .25 - .50 * v, .56 + .32 * u + .006 * math.sin(v * 15) - .015 * u * math.sin(math.pi * v)), 5, 8, st, thick=.007, smooth=70)


def table(t, x, y, yaw=0, L=1.5, W=.75):
    """trestle table"""
    with t.at(x, y, 0, yaw=yaw):
        for i in range(4):
            plank(t, -W / 2 + i * W / 4, -W / 2 + (i + 1) * W / 4 - .006, -L / 2, L / 2, .71, .74)
        for s in (-1, 1):
            for q in (-1, 1):
                with t.on((q * W * .42, s * L * .36, 0), (-q * W * .84, 0, .70), (0, 1, 0)):
                    t.box(0, math.hypot(W * .84, .70), -.02 + q * .021, .02 + q * .021, -.02, .02, TIMBER2, e=.004)
        t.rod((0, -L * .36, .35), (0, L * .36, .35), .016, TIMBER2, 6)
        t.solid([(a, b, z) for a in (-W / 2, W / 2) for b in (-L / 2, L / 2) for z in (.0, .74)])


def _camp(t):
    """what stands under the net"""
    table(t, .1, .15, 8, 1.7, .85)
    with t.at(.1, .15, .742, yaw=8):
        t.box(-.30, .28, -.55, .40, 0, .004, WHITE, e=0)
        t.decal("map", (-.01, -.075, .005), (0, 1, 0), (-1, 0, 0), .92, .54)
        with t.at(-.18, .62, 0):                                # field radio
            t.box(-.12, .12, -.17, .17, 0, .24, OLIVE, e=.014)
            t.decal("panel", (.121, 0, .13), (0, 1, 0), (0, 0, 1), .28)
            t.rod((-.08, .14, .24), (-.10, .16, 1.0), .005, BLACKP, 4)
        for q in ((.20, .25), (-.24, -.60)):
            with t.at(*q, .004):
                t.turn([(0, 0), (.036, 0), (.040, .085), (.035, .085), (.032, .012), (0, .012)], WHITE, 10, caps=False)
        t.rod((.1, -.2, .004), (.16, -.16, .16), .006, RED, 5)  # flag on the map
        t.poly([(.16, -.16, .16), (.14, -.175, .11), (.16, -.24, .135)], RED)
        t.poly([(.16, -.24, .135), (.14, -.175, .11), (.16, -.16, .16)], RED)
    folding_chair(t, -.85, .2, 5)
    folding_chair(t, .95, -.25, 172)
    with t.at(.75, 1.45, .24, yaw=35, pitch=-96):               # somebody left in a hurry
        folding_chair(t, 0, 0)
    crate(t, -1.45, -1.25, 0, yaw=20, mark="munition")
    crate(t, -1.42, -1.20, .28, yaw=12, mark="feldpost")


@model(7.0)
def net_shelter(t):
    """camouflage net on five poles over a table with a map, 6 x 6 m, 3 m high in the middle; open towards +X, pegged to the ground behind"""
    poles = [(-.35, .15, 3.05), (2.25, 2.1, 2.35), (2.25, -2.15, 2.4), (-2.3, 2.15, 2.15), (-2.3, -2.1, 2.10)]
    X0, Y0 = -2.55, 2.65                                        # from here on the net hangs down

    def roof(x, y):
        z = s = 0
        for px, py, h in poles:                                 # cloth held up by points: pulled peaks, sagging between them
            d = max(0, math.hypot(x - px, y - py) - .17)        # a flat top as wide as the plate
            w = 1 / (d + .08) ** 1.6
            z += w * (h - .005 - .34 * min(d, 1.5) ** .80)
            s += w
        return z / s + .03 * math.sin(x * 3.1 + y) * math.sin(y * 2.7)

    def f(u, v):
        a, b = -4.75 + 7.75 * u, -3.25 + 6.5 * v
        x, y, side = max(a, X0), max(-Y0, min(Y0, b)), 1 if b > 0 else -1
        d, e, g = X0 - a if a < X0 else 0, max(0, abs(b) - Y0), max(0, a - 2.55)
        z = roof(x, y)
        fold = math.sin(b * 6.3 + .8 * math.sin(b * 2.1))       # the folds of the back grow from the poles to the ground
        k = min(1, d / .7)
        drop = d * .97
        if z - drop < .05:                                      # the rest lies on the ground
            x, drop = x - min(.45, .6 * (drop - z + .05)), z - .035 - .03 * max(0, fold) * k
        x -= .30 * min(d, 1.9) - .13 * fold * min(1, d / 1.3)
        y += side * (e * (.35 - .25 * k) + .05 * math.sin(a * 7.5) * min(1, e / .3) * (1 - k))
        x += .75 * e * k                                        # the corner goes round the pole
        z -= drop + e * .93 * (1 - k) * (1 + .12 * math.sin(a * 2.4)) + g * (.75 + .25 * math.sin(b * 2.9 + 1))
        return (x, y, max(.02, z))
    camo_net(t, f, calm=poles)
    for i, (x, y, h) in enumerate(poles):
        log(t, (x + (0 if i == 0 else .05), y, 0), (x, y, h - .02), .060, .052, TIMBER, 10, bow=.015)
        t.rod((x, y, h - .05), (x, y, h + .11), .014, STEEL, 8)
        if t.lod < 2:                                           # plates above and below spread the pull on the net
            with t.at(x, y, 0):
                t.turn([(.0, h - .050), (.10, h - .050), (.10, h - .030), (0, h - .030)], TIMBER2, 12, caps=False)
                t.turn([(.11, h), (.115, h + .006), (.115, h + .022), (.108, h + .028), (0, h + .028)], TIMBER2, 14, smooth=35)
                t.turn([(.030, h + .028), (.030, h + .050), (0, h + .050)], STEEL, 6, smooth=0)
        foot(t, x + (0 if i == 0 else .05), y, .22, .07, 2)
        t.solid([(x + a, y + b, z) for a in (-.05, .05) for b in (-.05, .05) for z in (0, h)])
        if i:
            s, c = (1 if x > 0 else -1), (1 if y > 0 else -1)
            for dx, dy in ((1.45, .30), (.30, 1.45)) if s > 0 else ((.30, 1.45), (-.9, 1.30)):
                a = V((x + s * dx, y + c * dy, .10))
                rope(t, [(x, y, h + .095), a], .014, 6)
                knot(t, a, V((x, y, h)) - a, .013)
                log(t, a + V((s * .07, c * .07, -.16)), a + V((-s * .04, -c * .04, .10)), .030, n=7, st=TIMBER2)
            rope(t, [(x + .030 * math.cos(k), y + .030 * math.sin(k), h + .085 + .012 * k / 6.283) for k in (j * math.pi / 3 for j in range(13))], .011, 4)
    for i in range(7) if t.lod < 2 else ():                     # the back is pegged down
        b = -2.4 + i * .8
        p = V(f(.025, .5 + b / 6.5))
        with t.at(p.x, p.y, 0, pitch=-16):
            t.rod((0, 0, -.1), (0, 0, .20), .019, TIMBER2, 7)
            t.rod((0, 0, .16), (0, 0, .175), .024, TWINE, 7)
    with t.at(.45, 0, 0):
        _camp(t)
    with t.at(-.35, .15, 2.05):                                 # lamp at the middle pole
        t.tube([(0, 0, .30), (.18, 0, .32), (.24, 0, .24)], .009, DARK, 5, bend=.05)
        with t.at(.24, 0, 0):
            t.turn([(0, .24), (.03, .23), (.12, .13), (.11, .13), (.02, .215), (0, .22)], OLIVE, 18, caps=False)
            t.ball((0, 0, .155), .035, LAMP, 10)


# ------------------------------------------------------------ gun pit
def _pit(t, r=2.35, rows=4):
    """ring of sandbags, open for 1 m towards -X"""
    gap, n = .30, (21, 21, 11)[t.lod]
    span = (2 * math.pi - 2 * gap) / n
    for k in range(rows):
        rr = r - .030 * k
        for i in range(n + k % 2):                              # the rows are shifted by half a bag, with half ones at the gap
            w = .5 if k % 2 and i in (0, n) else 1
            a = math.pi + gap + span * (i + (.5 if not k % 2 else .25 if i == 0 else -.25 if i == n else 0))
            if k == rows - 1 and i in ((5, 6, 15) if t.lod < 2 else (3,)):               # some are missing, one has slid down
                continue
            top = k == rows - 1 or k == rows - 2 and i in (5, 6, 7, 15, 16)
            n0 = len(t.F)
            sack(t, rr * math.cos(a), rr * math.sin(a), .164 * k - .01, math.degrees(a) + 90, (rr * span - .012) * w, .37, .182, nv=8, nu=8 if k == rows - 1 else 5 if top else 4)
            if not top:                                         # few faces: round along the bag only, or the sun draws squares on its underside
                t.F[n0:] = [(*f[:3], 34, *f[4:]) for f in t.F[n0:]]
    sack(t, 1.75, .55, 0, 40)
    for a0 in range(18):
        a = math.pi + gap + (2 * math.pi - 2 * gap) * (a0 + .5) / 18
        b = .5 * (2 * math.pi - 2 * gap) / 18 + .02
        t.solid([(q * math.cos(a + s * b), q * math.sin(a + s * b), z) for q in (r - .2, r + .2) for s in (-1, 1) for z in (0, .66)])
    heap(t, 0, 0, 1.9, 1.9, .05, nu=18, nv=2)


def _mount(t):
    """turntable with handwheels and a tractor seat"""
    t.turn([(.95, .0), (.95, .09), (.90, .12), (.72, .12), (.70, .17), (.66, .20), (0, .20)] if t.lod == 0 else [(.95, 0), (.95, .1), (.70, .13), (.66, .2), (0, .2)], GREY.dark(.5), 26, caps=False, smooth=35)
    if t.lod == 0:                                              # chequer plate to stand on
        c = lambda r, n=26: [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]      # noqa: E731
        t.plate(c(.645), .006, TREAD, z=.199)
        t.plate(c(.90), .005, TREAD, z=.119, holes=[c(.725)])
        for a in range(6):                                      # welded ribs
            with t.at(yaw=a * 60 + 30):
                t.box(.70, .76, -.012, .012, .12, .165, GREY.dark(.45), e=.004)
        for i in range(12):
            a = i * math.pi / 6
            with t.at(.82 * math.cos(a), .82 * math.sin(a), .118):
                t.bolts([(0, 0)], .022, STEEL)
    for s in t.sides():
        t.prism([(-.34, .20), (.30, .20), (.12, 1.02), (.02, 1.10), (-.10, 1.08), (-.16, .98)], .24, .29, OLIVE, e=.008, holes=[rect(-.12, .08, .34, .62, .05)])
        t.rod((-.02, .22, .98), (-.02, .36, .98), .07, STEEL, 12, e=.008)
        if t.lod == 0:
            t.prism([(-.40, .20), (.36, .20), (.36, .225), (-.40, .225)], .20, .40, OLIVE, e=.004)
    with t.at(-.55, .48, 0):                                    # seat on a bent spring
        t.tube([(.25, -.18, .22), (-.05, 0, .30), (-.10, 0, .62)], .026, DARK, 7, bend=.10)
        t.grid(lambda u, v: (-.10 + .20 * (1 - 2 * u) * (1 - .15 * (2 * v - 1) ** 2), .21 * (1 - 2 * v) * (1 - .25 * max(0, .5 - u)), .63 + .10 * max(0, 2 * u - 1) ** 2 * 1.6 + .035 * (2 * v - 1) ** 2), 7, 7, RED, thick=.01)
    for x, y, z, k in ((.20, .42, .80, 1), (-.02, .42, .55, .8)) if t.lod < 2 else ():
        with t.on((x, y, z), (1, 0, 0), (0, 0, 1)):
            t.tube([(.17 * k * math.cos(a * math.pi / 8), .17 * k * math.sin(a * math.pi / 8), -.08) for a in range(16)], .012, BLACKP, 5, closed=True)
            for a in range(3):
                t.rod((0, 0, -.06), (.165 * k * math.cos(a * 2.1), .165 * k * math.sin(a * 2.1), -.08), .008, STEEL, 5)
            t.rod((0, 0, .15), (0, 0, -.07), .018, STEEL, 7)
            t.rod((.17 * k, 0, -.08), (.17 * k, 0, -.17), .014, WOOD, 7)


def _pile(t, x, y):
    """pyramid of coconuts on the ground"""
    r = .088
    if t.lod == 2:
        t.rod((x, y, 0), (x, y, .40), .26, HUSK, 4, r2=.08)
    for k, n in enumerate((3, 2, 1)):
        for i in range(n):
            for j in range(n):
                coconut(t, x + (i - (n - 1) / 2) * 2 * r, y + (j - (n - 1) / 2) * 2 * r, r + k * r * 1.42 + .03, r, yaw=t.rnd.uniform(0, 360), eyes=i == n - 1)


@model(5.4)
def gun_pit(t):
    """ring of sandbags, 5 m, with the coconut defence: a slingshot from a whole tree on a turning mount, aiming towards +X"""
    _pit(t)
    _mount(t)
    TREE = TRUNK.but(shade=.80)
    with t.at(-.02, 0, .98, pitch=-24):
        for s in (-1, 1):                                       # rails that carry the sledge
            t.box(-1.55, 1.02, *sorted((s * .10, s * .20)), -.05, .05, TIMBER2, e=.010)
        for x in (-1.35, -.55, .30):
            t.box(x - .04, x + .04, -.23, .23, -.095, -.05, DARK, e=.006)
        t.rod((.0, -.24, 0), (0, .24, 0), .045, STEEL, 10)
        # the fork: trunk between the rails, two arms with the bark still on
        log(t, (.86, 0, -.42), (.90, 0, .27), .115, .128, TREE, 13)
        for s in (-1, 1):
            arm = [(.89, s * .02, .14), (.90, s * .20, .40), (.92, s * .42, .66), (.93, s * .50, .96), (.92, s * .51, 1.16)]
            arm = smooth_line(arm, (4, 2, 1)[t.lod])
            t.tube(arm, [(.120 - .046 * i / (len(arm) - 1)) * (1 + .05 * math.sin(i * 2.1 + s)) for i in range(len(arm))], TREE, 14)
            t.rod((.90, s * .30, .52), (.96, s * .22, .68), .036, TREE, 8, r2=.028)      # sawn-off twig
            lash(t, (.925, s * .508, 1.06), (0, 0, 1), .078, .09, 3)
            # rubber from a lorry's inner tube, tight
            a, b = V((.90, s * .50, 1.06)), V((-1.02, s * .10, .30))
            with t.on(a, b - a, (0, 0, 1)):
                L = (b - a).length
                t.loft([[(L * i / 4, p * w, q) for p, q in ((-1, -.010), (1, -.010), (1, .010), (-1, .010))] for i, w in ((0, .075), (1, .055), (2, .050), (3, .050), (4, .060))], S("plastic", (.30, .095, .05), wear=0), smooth=40)
        lash(t, (.898, 0, .225), (0, 0, 1), .135, .12, 4)
        # the trunk sits in iron: a strap round its front, plates on the rails, a ring at its foot with struts back to the rails
        strap = [(.60, .206), (.985, .206), (1.035, .165), (1.052, .08), (1.055, 0), (1.052, -.08), (1.035, -.165), (.985, -.206), (.60, -.206)]
        back = [(x - .010 if i in (3, 4, 5) else x, y - .010 * (y > .1) + .010 * (y < -.1)) for i, (x, y) in enumerate(strap)]
        for A, B, a, b in zip(strap[:-1], strap[1:], back[:-1], back[1:]):
            t.poly([(*A, -.034), (*A, .034), (*B, .034), (*B, -.034)], DARK, smooth=40)
            t.poly([(*a, .034), (*b, .034), (*B, .034), (*A, .034)], DARK)
            t.poly([(*a, -.034), (*A, -.034), (*B, -.034), (*b, -.034)], DARK)
        for s in (-1, 1):
            with t.on((0, s * .200, 0), (s, 0, 0), (0, 0, 1)):      # local x runs to the front on the left side, to the back on the right one
                t.plate([(x * s, z) for x, z in ((.58, -.050), (.99, -.050), (.99, .050), (.95, .155), (.84, .155), (.70, .050), (.58, .050))], .008, DARK, e=.003)
                t.bolts([(x * s, z) for x, z in ((.64, .032), (.64, -.034), (.75, .0), (.86, .12), (.93, .12))], .015, STEEL)
            with t.at(0, 0, .003 * s):
                a, b = V((.868, s * .128, -.335)), V((.14, s * .206, -.02))
                with t.on(a, b - a, (0, 0, 1)):                 # strut of flat steel
                    t.box(-.03, (b - a).length + .03, -.024, .024, -.005, .005, DARK, e=.003)
                for c in (a, b):
                    t.rod(c, c + V((0, s * .026, 0)), .016, STEEL, 6)
            t.rod((.895, s * .12, .125), (.895, s * .236, .125), .014, STEEL, 6)
        for z in (-.375, -.295):
            x = .863 + .04 * (z + .42) / .69
            with t.at(x, 0, z):
                t.turn([(.112, 0), (.130, 0), (.130, .034), (.112, .034)], DARK, 20, caps=False, smooth=30)
        # pouch with the coconut, held by a hook on the sledge
        t.grid(lambda u, v: (-1.02 - .19 * math.sin(math.pi * v), .135 * math.cos(math.pi * v), .30 + (u - .5) * .22 * (.6 + .4 * math.sin(math.pi * v))), 3, 9, S("plastic", (.16, .075, .03), wear=0), thick=.012)
        coconut(t, -1.06, 0, .30, .118, 0)
        t.box(-1.40, -.98, -.085, .085, .055, .13, OLIVE, e=.012)
        t.tube([(-1.32, 0, .12), (-1.34, 0, .30), (-1.22, 0, .33), (-1.215, 0, .27)], .016, STEEL, 7, bend=.05)
        t.rod((-1.34, 0, .28), (-1.44, 0, .44), .012, RED, 6)
        t.ball((-1.445, 0, .45), .028, RED, 8)
        t.rod((-1.5, -.27, .0), (-1.5, .27, 0), .05, WOOD, 10)  # winch with the rope of the sledge
        t.tube([(-1.5, .0, .055), (-1.40, 0, .09)], .012, ROPE, 5)
        for s in (-1, 1):
            t.rod((-1.5, s * .27, 0), (-1.5 - s * .12, s * .29, s * .16), .012, STEEL, 6)
            t.rod((-1.5 - s * .12, s * .27, s * .16), (-1.5 - s * .12, s * .41, s * .16), .018, WOOD, 7)
        # sight: a colander lid in front, a ring behind
        t.rod((.30, .20, .04), (.30, .44, .48), .013, DARK, 6)
        with t.on((.30, .44, .60), (0, -1, 0), (0, 0, 1)):
            t.tube([(.13 * math.cos(a * .5236), .13 * math.sin(a * .5236), 0) for a in range(12)], .009, BLACKP, 5, closed=True)
            t.tube([(.06 * math.cos(a * .785), .06 * math.sin(a * .785), 0) for a in range(8)], .006, BLACKP, 4, closed=True)
            for a, b in ((1, 0), (0, 1)):
                t.rod((-.13 * a, -.13 * b, 0), (.13 * a, .13 * b, 0), .004, BLACKP, 4)
    t.solid([(x, y, z) for x in (-.9, .95) for y in (-.5, .5) for z in (0, 1.1)])
    _pile(t, -.35, -1.42)
    crate(t, .45, -1.55, 0, yaw=75, mark="kokos", lid=False)
    for i in range(4):
        coconut(t, .22 + .15 * i, -1.56 + .03 * (i % 2), .19, .078, yaw=90 * i)
    sign(t, "f_abwehr", 2.53, 0, .40, 0, 1.15, YELLOW)
    for y in (-.42, .42):                                       # hung over the top row
        t.tube([(2.54, y, .46), (2.515, y, .59), (2.38, y, .672), (2.24, y, .670), (2.10, y, .58)], .010, ROPE, 5, bend=.05)
    bucket(t, .2, 1.55, fill=S("plastic", (.05, .10, .11), 3, wear=0))


def horn(t, L, r, st, inside=None, r0=.05):
    """horn along +x, its throat at x = 0, hollow"""
    q = [(r0 + (r - r0) * (i / 7) ** 2.4, L * i / 7) for i in ((0, 1, 2, 3, 4, 5, 6, 7), (0, 3, 5, 7), (0, 5, 7))[t.lod]]
    t.begin()                                                   # kept or dropped as a whole
    t.turn([(0, -.0)] + q + [(r + .012, L + .004), (r + .008, L + .016), (r - .012, L + .008)], st, 24, axis="x", caps=False, smooth=60)
    if t.lod == 2:
        t.turn([(r * .95, L - .01), (0, L - .01)], inside or BLACKP, 24, axis="x", caps=False)
    else:
        inner(t, [(r - .012, L + .008)] + [(a * .94, b) for a, b in q[t.lod < 1 or 1:]][::-1] + [(0, q[1][1])], inside or BLACKP, 24, axis="x", smooth=60)
    t.end()


# ------------------------------------------------------------ guard and alarm
def _siren(t):
    """motor siren: mushroom roof, stator with slots, motor below; origin at its foot"""
    t.turn([(.07, 0), (.13, .02), (.14, .05), (.14, .30), (.12, .33), (.20, .36), (.27, .38), (.27, .41)], RED, 18, caps=False, smooth=40)
    t.turn([(.20, .41), (.20, .60)], BLACKP, 18, caps=False)
    for i in range(12 if t.lod < 2 else 0):
        a = i * math.pi / 6
        with t.at(.24 * math.cos(a), .24 * math.sin(a), .505, yaw=math.degrees(a)):
            t.box(-.035, .03, -.035, .035, -.10, .10, RED, e=.005)
    t.turn([(.27, .60), (.40, .595), (.41, .605), (.38, .65), (.25, .73), (.08, .775), (.03, .79), (.03, .83), (0, .835)], RED, 20, caps=False, smooth=45)
    t.turn([(.0, .600), (.39, .600)], BLACKP, 18, caps=False)
    if t.lod == 0:
        for i in range(8):
            a = i * math.pi / 4
            with t.on((.14 * math.cos(a), .14 * math.sin(a), .17), (-math.sin(a), math.cos(a), 0), (0, 0, 1)):
                t.box(-.012, .012, -.10, .10, 0, .02, RED, e=.004)


@model(8.0)
def siren_mast(t):
    """wooden mast of 7 m with a motor siren, two loudspeakers and steps; a bird lives in one horn"""
    H = 6.6
    log(t, (0, 0, .17), (0, 0, H), .145, .11, TIMBER2, 12, rings=4, bow=.03)
    t.solid([(a * .14, b * .14, z) for a in (-1, 1) for b in (-1, 1) for z in (0, H)])
    t.turn([(.135, H - .03), (.135, H + .04), (.19, H + .05), (.19, H + .07)], STEEL, 14)
    with t.at(0, 0, H + .07):
        _siren(t)
    # crossarm with two horns, braced
    t.box(-.05, .05, -.95, .95, 5.28, 5.38, TIMBER, e=.008)
    for s in (-1, 1):
        t.tube([(.0, s * .62, 5.28), (.0, s * .12, 4.86)], .014, RUST, 5)
        with t.at(.08, s * .78, 5.12, yaw=s * 24, pitch=9):
            horn(t, .62, .27, GREY, None, .045)
            t.turn([(0, -.22), (.07, -.21), (.085, -.17), (.085, -.02), (.05, 0)], GREY.dark(.6), 12, axis="x", caps=False)
            t.tube([(.10, -.06, .0), (.06, -.06, .17), (.06, .06, .17), (.10, .06, 0)], .012, RUST, 5)
    with t.at(.08, -.78, 5.12, yaw=-24, pitch=9):               # nest
        t.tube([(.46 + .05 * math.cos(a * .9), .15 * math.sin(a * .9), -.13 + .012 * (a % 5)) for a in range(16)], .018, STRAW, 4)
        t.ball((.47, 0, -.05), .055, S("plastic", (.30, .18, .07), wear=0), 8, squash=(1.3, 1, 1))
        t.ball((.545, 0, .015), .034, S("plastic", (.30, .18, .07), wear=0), 7)
        t.rod((.57, 0, .012), (.625, 0, .0), .010, YELLOW, 5, r2=.001)
    for i in range(14):                                         # climbing irons left and right
        z = 1.9 + i * .30
        s = 1 if i % 2 else -1
        t.tube([(-.02, s * .11, z), (-.02, s * .27, z), (-.02, s * .27, z + .05)], .010, RUST, 5, bend=.02)
    # switch box, cable in clips, sign
    with t.at(.135, 0, 1.45):
        t.box(-.02, .15, -.17, .17, -.24, .24, GREY, e=.014)
        t.box(.15, .165, -.15, .15, -.22, .22, GREY, e=.008)
        t.rod((.165, .10, -.02), (.185, .10, -.02), .022, STEEL, 8)
        t.rod((.165, -.02, .08), (.20, -.02, .08), .038, RED, 12, e=.006)
        t.decal("druecken", (.166, 0, -.12), (0, 1, 0), (0, 0, 1), .26)
        t.box(-.02, .19, -.19, .19, .245, .262, GREY, e=.005)
    if t.lod < 2:
        t.tube([(.17, -.08, 1.68), (.155, -.09, 2.1), (.140, -.08, 3.5), (.125, -.075, 4.9), (.10, -.10, 5.20), (.05, -.50, 5.25)], .012, BLACKP, 5)
    sign(t, "f_sirene", .155, 0, 2.44, 0, 1.55, WHITEP, .03, -3)
    for z in (2.20, 2.68) if t.lod < 2 else ():                 # battens that carry the sign
        t.box(.10, .155, -.50, .50, z - .035, z + .035, TIMBER2, e=.006)
    # foot: the pole hangs between two steel channels above the wet ground
    t.turn([(.50, -.05), (.50, .10), (.47, .13), (.20, .15), (0, .15)], OLDCONC, 20, caps=False, smooth=35)
    for s in (-1, 1) if t.lod < 2 else ():
        t.box(-.085, .085, *sorted((s * .150, s * .166)), .12, 1.02, RUST, e=.004)
        for x in (-1, 1):
            t.box(*sorted((x * .085, x * .073)), *sorted((s * .150, s * .215)), .12, 1.02, RUST, e=.003)
        for z in (.45, .88):
            with t.on((0, s * .166, z), (-s, 0, 0), (0, 0, 1)):
                t.turn([(.034, 0), (.034, .006), (.022, .006), (.022, .024), (0, .024)], STEEL.dark(.6), 6, caps=False, smooth=0)
    t.turn([(.128, 5.84), (.128, 5.96)], RUST, 14)
    foot(t, .0, .0, .78, .10, 7)
    for s in (-1, 1):
        a, b = V((-2.0, s * 1.5, .22)), V((-.10, s * .09, 5.9))
        d = (b - a).normalized()
        p, q = a + d * .62, a + d * .92                         # turnbuckle
        t.tube([q, b], .011, DARK, 5)
        t.rod(a, p, .010, STEEL, 6)
        if t.lod < 2:
            with t.on(p, d, d.orthogonal()):
                for y in (-.024, .024):
                    t.box(0, .30, y - .006, y + .006, -.008, .008, STEEL.dark(.7), e=.002)
                for x in (0, .30):
                    t.rod((x - .02, 0, 0), (x + .02, 0, 0), .026, STEEL.dark(.7), 8)
            t.tube([a + V((.035 * math.cos(k), 0, .035 * math.sin(k) - .035)) for k in (i * math.pi / 5 for i in range(10))], .012, RUST, 5, closed=True)
        with t.at(-2.02, s * 1.515, 0, yaw=s * 37 + 4):
            t.box(-.20, .20, -.20, .20, -.05, .165, OLDCONC, e=.02)
        foot(t, -2.02, s * 1.515, .42, .06, 3)


def _shine(a, q):
    """brightness of a mirror in the direction a at q of its radius: streaks that turn with the eye, the ground below, the sky above"""
    return .62 + .24 * math.cos(2 * a - .9) + .16 * math.cos(3 * a + 1.3 + q * 1.5) + .10 * math.cos(7 * a + q * 4)


@model(2.3)
def searchlight(t):
    """searchlight of 0.9 m on a stand with handwheels, 2.1 m high, shines towards +X; somebody stuck a rubber duck to the glass"""
    for i in range(4):                                          # legs: welded box sections on hinges, with screw jacks
        with t.at(0, 0, 0, yaw=45 + 90 * i):
            sec = lambda x, z, w, h: [(x, w, z - h), (x, w, z + h), (x, -w, z + h), (x, -w, z - h)][::-1]      # noqa: E731
            t.loft([sec(.20, .42, .042, .060), sec(.50, .345, .036, .046), sec(.82, .225, .030, .032)], OLIVE, smooth=0)
            if t.lod < 2:
                for s in (-1, 1):                               # cheeks on the column with the hinge bolt
                    t.prism([(.10, .33), (.24, .36), (.28, .42), (.24, .48), (.10, .51)], *sorted((s * .046, s * .060)), OLIVE, e=.003)
                    with t.on((.235, s * .060, .42), (1, 0, 0), (0, 0, s)):
                        t.turn([(.024, 0), (.024, .010), (.014, .010), (.014, .018)], STEEL, 8, smooth=0)
                t.rod((.82, 0, .145), (.82, 0, .295), .040, OLIVE, 12, e=.006)
            t.rod((.82, 0, .02), (.82, 0, .36), .019, STEEL, 8)
            if t.lod == 2:
                continue
            with t.at(.82, 0, 0):
                t.turn([(.11, 0), (.11, .014), (.045, .030), (.035, .055)], OLIVE, 16, smooth=30)
                t.rod((-.085, 0, .345), (.085, 0, .345), .010, STEEL, 6)
            if t.lod == 0:
                with t.on((.36, 0, .433), (.32, 0, -.08), (0, 1, 0)):      # welded stiffener
                    t.plate([(-.11, -.008), (.115, -.008), (.115, .008), (-.11, .008)], .018, OLIVE, e=.004)
    t.turn([(.12, .27), (.14, .29), (.14, .52), (.165, .53), (.165, .555), (.115, .565), (.105, .72), (.13, .735), (.20, .74), (.20, .775)] if t.lod < 2 else [(.14, .28), (.14, .52), (.11, .70), (.2, .775)], OLIVE, 24, smooth=30)
    if t.lod < 2:
        t.turn([(.165, .775), (.165, .80), (.21, .80), (.21, .838), (.0, .838)], STEEL.dark(.7), 24, caps=False, smooth=30)
    if t.lod == 0:
        for i in range(8):
            a = i * math.pi / 4 + .2
            for r, z in ((.152, .555), (.185, .838)):
                with t.at(r * math.cos(a), r * math.sin(a), z):
                    t.turn([(.013, 0), (.011, .010)], STEEL, 6, smooth=0)
    # yoke of bent sheet: channel below, arms with folded rims
    t.box(-.11, .11, -.575, .575, .840, .856, OLIVE, e=.004, skip=under(t))
    for s in (-1, 1):
        t.box(*sorted((s * .11, s * .098)), -.575, .575, .840, .925, OLIVE, e=.004)
    arm = [(-.11, .845), (.11, .845), (.11, .93), (.075, 1.36), (.060, 1.49), (.0, 1.535), (-.060, 1.49), (-.075, 1.36), (-.11, .93)]
    for s in t.sides():
        t.prism(arm, .562, .574, OLIVE, e=.004)
        if t.lod < 2:
            for a, b in zip(arm[1:-1], arm[2:]):                # rim
                d = V((b[0] - a[0], 0, b[1] - a[1]))
                with t.on((a[0], .574, a[1]), d, (0, 1, 0)):
                    t.box(0, d.length, 0, .034, -.0, .010, OLIVE, e=.003, skip="y-")
            with t.on((0, .574, 1.44), (-1, 0, 0), (0, 0, 1)):  # bearing
                t.turn([(.068, 0), (.068, .022), (.048, .028), (.048, .046), (.030, .050)], STEEL.dark(.75), 20, smooth=30)
                t.bolts([(.056 * math.cos(a), .056 * math.sin(a)) for a in (k * math.pi / 3 for k in range(6))], .008, h=.030)
            t.prism([(-.085, .858), (.085, .858), (.0, .99)], .548, .562, OLIVE, e=.003)      # gusset
            with t.on((0, .574, .90), (-1, 0, 0), (0, 0, 1)):
                t.bolts([(a, b) for a in (-.07, .07) for b in (-.025, .03)], .012)
        t.rod((0, .44, 1.44), (0, .565, 1.44), .034, STEEL, 12)
    with t.on((0, .655, 1.44), (1, 0, 0), (0, 0, 1)):           # handwheel
        t.tube([(.14 * math.cos(a * math.pi / 12), .14 * math.sin(a * math.pi / 12), -.02) for a in range(0, 24, t.lod * 2 + 1)], .012, BLACKP, 7, closed=True)
        t.rod((0, 0, -.02), (0, 0, .06), .024, STEEL, 10)
        for a in range(3) if t.lod < 2 else ():
            t.rod((0, 0, .0), (.14 * math.cos(a * 2.1), .14 * math.sin(a * 2.1), -.02), .008, STEEL, 6)
        t.rod((.10, .10, -.02), (.10, .10, -.10), .013, WOOD, 8)
    with t.at(0, 0, 1.44, pitch=-18):
        R = .44
        t.turn([(0, -.37), (.14, -.365), (.16, -.33), (.30, -.27), (.40, -.17), (R, -.05), (R, .22), (R + .025, .225), (R + .030, .235), (R + .030, .290), (R + .020, .305), (R - .03, .305), (R - .035, .26)] if t.lod == 0 else
               [(0, -.37), (.30, -.27), (R, -.05), (R + .01, .30), (R - .04, .30), (R - .04, .26)], OLIVE, 44, axis="x", caps=False, smooth=35)
        m, prof = (44, 20, 10)[t.lod], [(.405, .262), (.395, .12), (.35, .0), (.27, -.09), (.17, -.145), (.06, -.17)]
        prof = prof if t.lod == 0 else prof[::2] + [prof[-1]]
        t.begin()
        for i, ((r0, x0), (r1, x1)) in enumerate(zip(prof[:-1], prof[1:])):      # polished mirror: bright and dark streaks run to its middle
            for j in range(m):
                a, b = 2 * math.pi * j / m, 2 * math.pi * (j + 1) / m
                k = _shine((a + b) / 2, r0 / .4) * (1.0 if i else .72)
                c = (.10 + .92 * k, .12 + .93 * k, .15 + .95 * k)
                t.poly([(x0, r0 * math.cos(a), r0 * math.sin(a)), (x1, r1 * math.cos(a), r1 * math.sin(a)), (x1, r1 * math.cos(b), r1 * math.sin(b)), (x0, r0 * math.cos(b), r0 * math.sin(b))], S("plastic", tuple(min(1, q) for q in c), 2, wear=0, shade=1.8), smooth=80)
        t.end()
        t.turn([(.065, -.172), (.065, -.15), (.045, -.14), (.045, -.06), (.055, -.055), (.055, -.03), (.03, -.02)], S("steel", (.80, .50, .16), wear=0), 16, axis="x", smooth=35)      # lamp holder
        t.turn([(.025, -.02), (.038, .0), (.060, .05), (.062, .085), (.045, .115), (0, .13)], LAMP, 14, axis="x", caps=False, smooth=80)
        for a in (.5, 2.6, 4.7) if t.lod < 2 else ():           # it is held by three struts
            t.rod((-.045, .050 * math.cos(a), .050 * math.sin(a)), (.20, .395 * math.cos(a), .395 * math.sin(a)), .006, STEEL, 6)
        t.turn([(.0, .292), (.15, .289), (.28, .280), (.408, .264)][::-1] if t.lod == 0 else [(.408, .264), (0, .285)], GLASS, 28, axis="x", caps=False, smooth=80)
        if t.lod < 2:
            t.turn([(.412, .262), (.412, .276), (.395, .280), (.395, .266)], RUBBER.but(shade=.4), 32, axis="x", caps=False, smooth=30)      # seal
        for x in (-.02, .13) if t.lod < 2 else ():              # bands
            t.turn([(R, x - .016), (R + .008, x - .014), (R + .008, x + .014), (R, x + .016)], OLIVE.dark(.8), 36, axis="x", caps=False, smooth=30)
        t.box(-.14, .12, -.13, .13, R - .03, R + .075, OLIVE, e=.012)      # chimney with a rain roof
        for i in range(5) if t.lod == 0 else ():
            t.box(-.128 + .052 * i, -.100 + .052 * i, -.134, .134, R + .015, R + .060, BLACKP, e=0)
        if t.lod < 2:
            t.box(-.17, .15, -.16, .16, R + .085, R + .094, OLIVE, e=.003)
            for x in (-.11, .09):
                for y in (-.10, .10):
                    t.rod((x, y, R + .07), (x, y, R + .088), .010, STEEL, 6)
        if t.lod == 0:
            for i in range(12):                                 # rivets round the housing, clips of the front ring
                a = i * math.pi / 6
                with t.on((.185, R * math.cos(a), R * math.sin(a)), (1, 0, 0), (0, -math.sin(a), math.cos(a))):
                    t.turn([(.009, -.002), (.006, .006)], STEEL, 6, smooth=0)
            for i in range(6):
                a = i * math.pi / 3 + .3
                with t.on((.20, (R + .002) * math.cos(a), (R + .002) * math.sin(a)), (1, 0, 0), (0, -math.sin(a), math.cos(a))):
                    t.box(-.03, .095, -.018, .018, .024, .034, STEEL, e=.003)
                    t.box(-.045, -.015, -.022, .022, 0, .034, STEEL, e=.003)
        for s in (-1, 1) if t.lod < 2 else ():
            t.tube([(-.27, s * .22, .10), (-.42, s * .22, .10), (-.42, s * .22, -.10), (-.27, s * .22, -.10)], .013, BLACKP, 7, bend=.04)
        # the duck: yellow film with a black rim
        duck = soften([(-.44, .84), (-.30, .74), (.0, .78), (.10, .88), (.06, 1.02), (.12, 1.22), (.30, 1.24), (.42, 1.14), (.38, .94), (.40, .70), (.26, .50), (-.20, .48), (-.40, .60)], .07, 2)
        with t.on((.296, .13, -.15), (0, 1, 0), (.06, 0, 1)):
            g = .27
            q = [(a * g, (b - .84) * g) for a, b in duck[::1 + t.lod]]
            t.plate(q if t.lod else inset(q if area2(q) > 0 else q[::-1], -.008), .002, BLACKP, e=0)
            t.plate(q, .0035, S("paint", (.85, .52, .02), wear=0), e=0)
            t.plate([((a * .22 + .47) * g, (b * .09 + 1.06 - .84) * g) for a, b in ((-.5, -1), (.5, -.6), (.6, .1), (-.5, 1))], .0045, S("paint", (.70, .13, .01), wear=0), e=0)
            t.plate(oval(.25 * g, .27 * g, .035 * g, .045 * g, 8), .005, BLACKP, e=0)
            t.plate([(a * g, (b - .84) * g) for a, b in ((-.25, .70), (-.05, .60), (.15, .66), (.18, .76), (.0, .70))], .005, S("paint", (.55, .28, .01), wear=0), e=0) if t.lod == 0 else None
    if t.lod < 2:                                               # cable: out of a gland, slack to the ground, one coil, plug
        t.rod((-.13, .03, .40), (-.185, .04, .385), .030, STEEL, 10, e=.005)
        t.rod((-.18, .04, .387), (-.225, .048, .37), .024, RUBBER, 10)
        P = smooth_line([(-.21, .046, .375), (-.33, .07, .30), (-.43, .10, .12), (-.56, .15, .022), (-.78, .22, .020), (-1.02, .10, .020), (-1.08, -.16, .020), (-.90, -.36, .020), (-.66, -.30, .022), (-.58, -.08, .030), (-.70, .12, .046),
                         (-.95, .16, .044), (-1.18, .02, .022), (-1.30, -.22, .020)], 4 if t.lod == 0 else 1)
        t.tube(P, .019, RUBBER.but(shade=.5), 8)
        with t.on((-1.30, -.22, .05), (-.12, -.24, 0), (0, 0, 1)):
            t.turn([(.022, -.01), (.034, .02), (.042, .03), (.042, .11), (.050, .112), (.050, .135), (.040, .135), (.040, .125), (0, .125)], DARK, 14, axis="x", caps=False, smooth=30)
            for a in range(3):
                t.rod((.12, .018 * math.cos(a * 2.1), .018 * math.sin(a * 2.1)), (.155, .018 * math.cos(a * 2.1), .018 * math.sin(a * 2.1)), .006, GOLD, 6)
    t.solid([(a * .5, b * .5, z) for a in (-1, 1) for b in (-1, 1) for z in (0, 1.9)])


GREENP, CREAM, OCHRE = S("painted_wood", (.060, .095, .045), wear=0), S("painted_wood", (.62, .53, .36), wear=0), S("painted_wood", (.56, .30, .045), wear=0)


def _inside(t):
    """what a guard needs: stool, novel, telephone, cap"""
    if t.lod:
        return
    t.turn([(.0, .46), (.165, .46), (.17, .475), (.165, .50), (0, .505)], WOOD, 14, caps=False)
    for a in (.8, 2.9, 5.0):
        t.rod((.13 * math.cos(a), .13 * math.sin(a), .47), (.19 * math.cos(a), .19 * math.sin(a), .03), .016, TIMBER2, 6)
    with t.at(.02, .01, .506, yaw=115):                         # the novel, face down and open
        for s in t.sides():
            t.loft([[(x, y0 + o, z + h) for x, h in ((-.10, 0), (.10, 0), (.10, .008), (-.10, .008))] for y0, z, o in ((.13, .0, 0), (.05, .034, 0), (0.0, .038, 0))], S("plastic", (.50, .48, .42), wear=0), smooth=20)
        t.decal("f_roman", (0, .075, .026), (-1, 0, 0), (0, -.10, .042), .14)


INSIDE = S("painted_wood", (.74, .66, .48), wear=0, shade=1.5)  # light paint, or nothing could be seen in the shade of the box
def _phone(t):
    """red field telephone on a board, out of the wall towards +x"""
    if t.lod == 2:
        return
    c = S("paint", (.62, .045, .025), wear=.4, shade=1.4)
    t.box(0, .018, -.13, .13, -.20, .20, WOOD, e=.004)
    t.box(.018, .095, -.095, .095, -.15, .09, c, e=.018)
    t.tube([(.125, -.13, .070), (.150, -.10, .125), (.150, .10, .125), (.125, .13, .070)], .021, BLACKP, 10, bend=.03)
    for s in (-1, 1):
        t.rod((.060, s * .045, .08), (.145, s * .045, .115), .012, BLACKP, 6)
        with t.on((.118, s * .135, .060), (0, 1, 0), (1, 0, -.4)):
            t.turn([(.036, -.03), (.036, .0), (.028, .016), (0, .016)], BLACKP, 12, smooth=40)
    with t.on((.095, 0, -.03), (0, 1, 0), (0, 0, 1)):
        t.turn([(.062, 0), (.062, .008), (.056, .012), (0, .012)], WHITE.but(shade=1.4), 18, smooth=30)
        for i in range(10) if t.lod == 0 else ():
            a = i * .5236 + .4
            with t.at(.044 * math.cos(a), .044 * math.sin(a), .0125):
                t.turn([(.008, 0), (0, .0008)], BLACKP, 7, smooth=0)
        t.turn([(.020, .012), (.018, .018), (0, .018)], STEEL, 10)
    t.tube([(.06, .06, -.15), (.075, .10, -.34), (.06, .0, -.44), (.07, -.10, -.33), (.10, -.14, -.05), (.122, -.13, .05)], .007, BLACKP, 5, bend=.05)


def _hung_helmet(t):
    """helmet on a hook by its strap, its top towards +x, a white band round it"""
    if t.lod == 2:
        return
    st = S("paint", (.20, .225, .095), wear=.5, shade=1.5)
    t.rod((0, 0, .175), (.08, 0, .185), .008, STEEL, 6)
    t.rod((.08, 0, .185), (.08, 0, .215), .008, STEEL, 6)
    with t.at(.055, 0, 0, pitch=78, scale=(1.14, 1, 1)):
        t.turn([(.158, -.012), (.160, -.004), (.142, .022), (.136, .060), (.134, .062), (.126, .088), (.122, .092), (.098, .128), (.055, .152), (0, .160)], st, 26, caps=False, smooth=60)
        t.turn([(.1385, .058), (.1305, .088)], S("paint", (.75, .73, .66), wear=.4, shade=1.4), 26, caps=False)
        inner(t, [(0, .140), (.10, .10), (.130, .04), (.148, -.012)], BLACKP, 20)
    t.tube([(.055, -.12, .03), (.075, -.05, .165), (.08, .0, .195), (.075, .05, .165), (.055, .12, .03)], .006, S("canvas", (.16, .10, .04), wear=0), 4)


@model(2.9)
def sentry_box(t):
    """guard's box for one, 1.25 m wide, 2.9 m high, with slanted stripes, open towards +X; stool, novel, telephone"""
    W, H = .60, 2.14
    t.box(-W - .05, W + .12, -W - .05, W + .05, .0, .07, TIMBER2, e=.01, skip=under(t))
    if t.lod:
        t.box(-W, W + .10, -W, W, .07, .10, TIMBER, skip="b")
    for i in range(7) if t.lod == 0 else ():
        plank(t, -W + .01, W + .10, -W + i * .1715, -W + i * .1715 + .165, .07, .10)
    for x in (-W + .02, W - .02) if t.lod == 0 else ():         # corner posts
        for y in (-W + .02, W - .02):
            t.box(x - .035, x + .035, y - .035, y + .035, .07, H, INSIDE, e=.006)
    for a, b in (((-W + .018, -W + .036), (-W, W)), ((-W, W), (-W, -W + .018)), ((-W, W), (W - .018, W))) if t.lod == 0 else ():      # skirting, rail
        t.box(*a, *b, .095, .19, CREAM.but(shade=.9), e=.004)
        t.box(*a, *b, 1.02, 1.09, CREAM.but(shade=.9), e=.004)

    def stripes(o, d, w, slope=1.0):             # boards side by side, each painted in slanted bands that meet in a V
        o, d = V(o), V(d)
        n = 7 if t.lod == 0 else 2
        k, band = w / n, (.30, .30, .60)[t.lod]
        with t.on(o, d, (0, 0, 1)):
            for i in range(n):
                a, b = i * k + .002, (i + 1) * k - .002
                f = lambda x: slope * abs(x - w / 2)      # noqa: E731
                j, lo, hi = -6, .05, H
                while min(f(a), f(b)) + band * j < hi:
                    z = [(a, f(a) + band * j), (b, f(b) + band * j), (b, f(b) + band * (j + 1)), (a, f(a) + band * (j + 1))]
                    j += 1
                    for m, c in ((1, lo), (-1, -hi)):           # cut off below the floor and above the eaves
                        cut = []
                        for p, q in zip(z[-1:] + z[:-1], z):
                            if (p[1] * m < c) != (q[1] * m < c):
                                e = (c / m - p[1]) / (q[1] - p[1])
                                cut.append((p[0] + (q[0] - p[0]) * e, c / m))
                            if q[1] * m >= c:
                                cut.append(q)
                        z = cut
                    if len(z) > 2:
                        t.poly([(*p, .024) for p in z], GREENP if j % 2 else OCHRE, grain=(0, 1, 0), seed=i * .13)
                if t.lod == 0 or i == 0:
                    t.box(a, b if t.lod == 0 else w, .05, H, 0, .0235, INSIDE.but(shade=t.rnd.uniform(1.25, 1.5)), e=0, skip="t")
        t.solid([o, o + d * w, o + V((0, 0, H)), o + d * w + V((0, 0, H)), *(p + V((0, 0, 1)).cross(d) * .05 for p in (o, o + d * w, o + V((0, 0, H)), o + d * w + V((0, 0, H))))])
    stripes((-W, -W, 0), (1, 0, 0), 2 * W)
    stripes((W, W, 0), (-1, 0, 0), 2 * W)
    stripes((-W, W, 0), (0, -1, 0), 2 * W)
    # front: posts and an arched head board with a trim
    k = (20, 8, 2)[t.lod]
    with t.on((W, 0, 0), (0, 1, 0), (0, 0, 1)):
        arch = lambda q: [((.44 + q) * math.cos(a), 1.62 + (.36 + q) * math.sin(a)) for a in (i * math.pi / k for i in range(k + 1))]      # noqa: E731
        t.plate([(-W - .024, .10), (-.44, .10), *arch(0)[::-1], (.44, .10), (W + .024, .10), (W + .024, H), (-W - .024, H)], .026, OCHRE, e=.005, grain=(0, 1, 0))
        if t.lod < 2:
            with t.at(0, 0, .026):
                t.plate([(-.44 - .055, .10), (-.445, .10), *arch(.005)[::-1], (.445, .10), (.44 + .055, .10), *arch(.055)], .016, GREENP, e=.004, grain=(0, 1, 0))
    # roof: courses of boards that overlap, curved like a helmet, ridge boards and a coconut on top
    N = (7, 3, 1)[t.lod]
    Q = ((-1, -1), (1, -1), (1, 1), (-1, 1))

    def rr(u, o=0.0, dz=0.0):
        r = (W + .17) * (1 - u) ** .75 + .045 + o
        return [(x * r, y * r, H + .0 + .66 * u ** 1.25 + dz) for x, y in Q]
    t.loft([[(x * .90, y * .90, H) for x, y, _ in rr(0)], rr(0)], CREAM, smooth=0, caps=(True, False))
    for i in range(N):
        t.loft([rr(i / N, -.02, -.006), rr(i / N, .020, -.006), rr(i / N, .022, .012), rr(min(1, (i + 1.06) / N), .002, .006)], GREENP.but(shade=t.rnd.uniform(.72, 1)), smooth=0, caps=(False, i == N - 1))
    for j in range(4) if t.lod == 0 else ():
        for i in range(N):                                      # ridge boards, each over the one below
            a, b = V(rr(i / N, .020, .012)[j]), V(rr(min(1, (i + 1.1) / N), .010, .014)[j])
            t.tube([a - (b - a) * .08 + V((0, 0, .006)), b], [.030, .022], OCHRE, 6)
    t.turn([(.085, H + .655), (.095, H + .67), (.095, H + .69), (.05, H + .705), (.045, H + .73), (0, H + .73)], OCHRE, 14, caps=False, smooth=35)
    coconut(t, 0, 0, H + .795, .085)
    sign(t, "b_wache", W + .044, 0, 2.090, 0, .50, GREENP, .0)
    with t.at(-.12, 0, .10):
        _inside(t)
    t.solid([(x, y, z) for x in (-W, W + .1) for y in (-W, W) for z in (0, .10)])
    with t.at(-W + .002, .17, 1.42):
        _phone(t)
    with t.at(-W + .002, -.25, 1.48):
        _hung_helmet(t)
    with t.at(W + .05, W - .07, 1.62):                          # lantern outside
        t.tube([(-.03, 0, .16), (.08, 0, .18), (.08, 0, .10)], .008, DARK, 5, bend=.03)
        with t.at(.08, 0, 0):
            t.turn([(0, .11), (.025, .105), (.07, .075), (.05, .07), (.05, -.05), (.06, -.055), (.06, -.075), (0, -.08)], DARK, 14, caps=False, sts=[DARK, DARK, DARK, LAMP, DARK, DARK, DARK])
    weed(t, -.70, .35, 0, 9, .25)
    weed(t, .25, -.72, 0, 8, .2, STRAW)


def _hat(t, layers):
    """roof of palm straw in layers (r below, r above, z below, z above): bundles that run down, a thick ragged rim with loose stalks"""
    for k, (r0, r1, z0, z1) in enumerate(layers):
        m, rnd = (60, 18, 10)[t.lod], t.rnd
        st = S("corr", (.62, .43, .17), wear=0, scale=.22, shade=.90 + .05 * k)
        rag = [rnd.uniform(-.035, .035) for _ in range(m)]
        amp = (.016, .01, 0)[t.lod]
        ring = lambda r, z, w=0.0, q=0.0: [((r + rag[j] * q + amp * w * (1 if j % 2 else -1)) * math.cos(2 * math.pi * j / m), (r + rag[j] * q + amp * w * (1 if j % 2 else -1)) * math.sin(2 * math.pi * j / m), z + rag[j] * q * .8) for j in range(m)]      # noqa: E731
        t.loft([ring(r0 * .80, z0 + .07), ring(r0 - .02, z0 - .02, 0, 1)], st.but(shade=.45), smooth=35, caps=(True, False))
        t.loft([ring(r0 - .02, z0 - .02, 0, 1), ring(r0, z0 + .03, 1, 1), ring((r0 * 2 + r1) / 3 + .025, z0 + (z1 - z0) * .36, 1, .5), ring((r0 + r1 * 2) / 3 + .02, z0 + (z1 - z0) * .70, .7, .2), ring(r1, z1, .2)], st, smooth=60, caps=(False, True))
        if t.lod == 0:                                          # loose stalks over the rim
            t.begin()
            for i in range(round(150 * r0)):
                a, w = rnd.uniform(0, 6.283), rnd.uniform(.006, .016)
                L, lift = rnd.uniform(.07, .20), rnd.uniform(.0, .03)
                c, s = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0))
                g = rnd.uniform(-.5, .5)
                p = c * (r0 - .10) + V((0, 0, z0 + .12 + lift))
                q = c * (r0 + .02) + s * g * .05 + V((0, 0, z0 + .03 + lift * .5))
                e = c * (r0 + .02 + L * .35) + s * g * L + V((0, 0, z0 - L * .75))
                x = S("canvas", (.62, .45, .18), wear=0, shade=rnd.uniform(.55, 1))
                for f in ([p - s * w, q - s * w, q + s * w, p + s * w], [q - s * w, e, q + s * w]):
                    t.poly(f, x, smooth=70)
                    t.poly(f[::-1], x, smooth=70)
            t.end()
            if r1 > .1:                                         # the cord that holds the layer, hidden half by the next
                rope(t, [((r1 + .08) * math.cos(b), (r1 + .08) * math.sin(b), z1 - .055 + .01 * math.sin(b * 3)) for b in (j * math.pi / 14 for j in range(28))], .012, 4, closed=True)


@model(2.9)
def sentry_box_b(t):
    """guard's box made of a giant barrel, 1.5 m across, 2.9 m high, open towards +X, under a hat of palm straw; stool, novel, telephone"""
    H, n = 2.15, 15
    R = lambda z: .64 + .13 * math.sin(math.pi * (.10 + .80 * z / H))      # noqa: E731
    a0, a1 = math.radians(38), math.radians(322)
    for i in range(n):
        b0, b1 = a0 + (a1 - a0) * i / n + .004, a0 + (a1 - a0) * (i + 1) / n - .004
        st = (GREENP, OCHRE)[i % 2]
        z0, z1 = .02, H
        for k, (q, s2) in enumerate(((0, st), (-.035, INSIDE.but(shade=1.1)))):
            def fn(u, v):
                z = z0 + (z1 - z0) * u
                b = b0 + (b1 - b0) * (1 - v) if k == 0 else b0 - .005 + (b1 - b0 + .010) * v
                r = R(z) + q
                return (r * math.cos(b), r * math.sin(b), z)
            t.grid(fn, 7, 1, s2.but(shade=s2.shade * t.rnd.uniform(.8, 1)), smooth=30)
        for b, f in ((b0, 1), (b1, -1)):                        # the sides of the staves
            if i in (0, n - 1) or t.lod == 0:
                for m in range(7):
                    za, zb = z0 + (z1 - z0) * m / 7, z0 + (z1 - z0) * (m + 1) / 7
                    p = [((R(z) + o) * math.cos(b), (R(z) + o) * math.sin(b), z) for z, o in ((za, -.035), (za, 0), (zb, 0), (zb, -.035))]
                    t.poly(p if f > 0 else p[::-1], TIMBER2, grain=(0, 0, 1))
        t.solid([((R(z) + o) * math.cos(b), (R(z) + o) * math.sin(b), z) for z in (0, H / 2, H) for o in (-.04, 0) for b in (b0, b1)])
    t.turn([(R(H) - .036, H), (R(H), H)][::-1], TIMBER2, 24, arc=(38, 322), caps=False)
    for z in (.16, .62, 1.52, 1.98):                            # hoops, closed over the door only at the top
        full = z > 1.9
        t.turn([(R(z - .035) + .001, z - .035), (R(z - .035) + .010, z - .034), (R(z + .035) + .010, z + .034), (R(z + .035) + .001, z + .035)] if t.lod == 0 else [(R(z) + .012, z - .035), (R(z) + .012, z + .035)], RUST, 30, arc=(0, 360) if full else (38, 322), caps=False, smooth=30)
    b, c = math.radians(38), math.radians(-38)                  # door posts and head
    for q in (b, c) if t.lod < 2 else ():
        t.tube([((R(z) - .01) * math.cos(q), (R(z) - .01) * math.sin(q), z) for z in (0, .4, .8, 1.2, 1.6, 2.0, H)], .034, TIMBER2, 6)
    t.grid(lambda u, v: (R(1.86 + .29 * v) * math.cos(c + (b - c) * u), R(1.86 + .29 * v) * math.sin(c + (b - c) * u), 1.86 + .09 * math.sin(math.pi * u) * (1 - v) + .29 * v), 8, 1, OCHRE, thick=.035, back=TIMBER2)
    if t.lod == 2:
        t.box(-.55, .58, -.42, .42, .02, .07, TIMBER, skip="b")
    for i in range(7) if t.lod < 2 else ():                     # floor
        x = -.60 + i * .175
        w = math.sqrt(max(.01, .64 ** 2 - min(abs(x), abs(x + .16)) ** 2)) - .05
        plank(t, x, x + .168, -w, w, .02, .07)
    t.solid([(x, y, z) for x in (-.55, .58) for y in (-.45, .45) for z in (0, .07)])
    _hat(t, ((1.06, .62, 2.06, 2.42), (.78, .34, 2.34, 2.68), (.46, .03, 2.58, 2.98)) if t.lod < 2 else ((1.06, .03, 2.06, 2.98),))
    coconut(t, 0, 0, 3.02, .085)
    sign(t, "b_wache", R(1.95) + .004, 0, 1.935, 0, .46, GREENP, .012)
    with t.at(-.10, .05, .07):
        _inside(t)
    with t.at(-R(1.42) + .05, .14, 1.42, yaw=-8):
        _phone(t)
    with t.at(-R(1.48) + .09, -.30, 1.48, yaw=20):
        _hung_helmet(t)
    weed(t, -.75, .45, 0, 9, .28)
    weed(t, .3, -.80, 0, 7, .2, STRAW)


# ------------------------------------------------------------ road
def _spikes(t, x, y0, y1):
    """folding grid of flat steel with rivets and welded spikes, pulled out along y"""
    n = 9 if t.lod < 2 else 4
    d = (y1 - y0) / n
    for i in range(n):
        for s in (-1, 1):
            a, b = V((x - s * .20, y0 + d * i, .024 + .006 * s)), V((x + s * .20, y0 + d * (i + 1), .024 + .006 * s))
            with t.on((a + b) / 2, b - a, V((0, 0, 1)).cross(b - a)):
                L = (b - a).length / 2
                st = S("rust", (.50, .30, .03), wear=0) if (i * 2 + (s > 0)) % 5 < 3 else S("paint", (.56, .33, .03), wear=1.0)
                t.plate(rect(-L - .024, L + .024, -.024, .024, .02, 2) if t.lod == 0 else rect(-L, L, -.022, .022), .007, st, e=.002, z=-.0035)
    for i in range(n + 1) if t.lod < 2 else ():
        for q, k in ((-.20, 0), (.20, 0), (0, .5)):
            if i == n and k:
                continue
            p = (x + q, y0 + d * (i + k), .0)
            with t.at(*p, yaw=i * 23):
                t.turn([(.020, .032), (.020, .042), (.016, .046)], STEEL.dark(.6), 8, smooth=20)
                if k == 0 or i % 2 == 0:                        # spike ground to four edges, with the bead of its weld
                    t.turn([(.0165, .046), (.0135, .050), (.0115, .105), (.001, .155)], STEEL, 4, smooth=0)


@model(3.6)
def road_spikes_sign_b(t):
    """trestle across half the road with a big board, a lantern and the spike grid in front, 3 m along y"""
    for s in (-1, 1):
        for q in (-1, 1):
            log(t, (q * .42, s * 1.15, 0), (-q * .04, s * 1.15, 1.25), .045, .04, TIMBER, 8)
        lash(t, (0, s * 1.15, 1.15), (0, 1, 0), .07, .1, 3)
    for z in (1.12, .55):
        x = .09 if z > 1 else .27
        t.box(x, x + .035, -1.6, 1.6, z - .10, z + .10, WHITEP, e=.006)
        t.decal("stripes_rw", (x + .035, 0, z), (0, 1, 0), (0, 0, 1), 3.1, .19)
    sign(t, "f_sperr", .135, 0, 1.45, 0, 1.15)
    for y in (-.4, .4):
        t.box(.10, .135, y - .03, y + .03, 1.0, 1.72, TIMBER2, e=.005)
    with t.at(.10, 1.45, 1.22):
        t.turn([(0, 0), (.07, 0), (.07, .02), (.05, .03), (.06, .09), (.05, .15), (.065, .16), (.03, .21), (0, .215)], DARK, 12, caps=False, sts=[DARK] * 3 + [LAMPR] * 2 + [DARK] * 3)
        t.tube([(0, -.06, .15), (0, -.07, .26), (0, .07, .26), (0, .06, .15)], .005, DARK, 4, bend=.04)
    _spikes(t, .95, -1.35, 1.5)
    with t.at(.95, -1.60, 0):                                   # case it is pulled from
        t.box(-.27, .27, -.13, .13, .012, .15, OLIVE, e=.012)
        t.box(-.285, .285, -.145, .145, .150, .168, OLIVE, e=.006)
        for x in (-.16, .16) if t.lod < 2 else ():
            t.box(x - .022, x + .022, .130, .148, .085, .160, STEEL, e=.003)
            t.box(x - .03, x + .03, -.15, .15, 0, .014, DARK, e=.003)
        t.tube([(-.285, -.06, .09), (-.33, -.05, .10), (-.33, .05, .10), (-.285, .06, .09)], .009, STEEL, 6, bend=.02)
    for s in (-1, 1):                                           # stretcher between the legs
        log(t, (.33, s * 1.15 - s * .05, .30), (-.34, s * 1.15 - s * .05, .30), .030, n=7, st=TIMBER2)
    for s in (-1, 1):
        sack(t, .40, s * 1.15, .0, 90, nu=9, nv=12)
        sack(t, -.40, s * 1.15, .0, 95, nu=9, nv=12)
