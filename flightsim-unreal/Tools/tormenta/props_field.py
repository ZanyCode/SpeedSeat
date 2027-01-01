"""Defences, guard posts and the training ground: things that fill the open ground, many of them in rows."""
import math
import random

from kit import (BLACKP, BURLAP, DARK, EARTH, GLASS, GREY, LAMP, LAMPR, OLIVE, PLY, RED, RUBBER, RUST, S, STEEL, TREAD, V, WHITE, WOOD, WOODP, YELLOW, area2, inset, model,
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
WHITEP = S("painted_wood", (.66, .63, .55), wear=0)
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


def _in(q, x, y):
    """is the point inside the outline q"""
    hit = False
    for (a, b), (c, d) in zip(q, q[1:] + q[:1]):
        if (b > y) != (d > y) and x < a + (y - b) / (d - b) * (c - a):
            hit = not hit
    return hit


def _blot(r, x, y, a, b, n=9):
    """ragged spot, a x b in its half axes"""
    return [(x + a * k * math.cos(f), y + b * k * math.sin(f)) for f, k in (((i + r.uniform(-.3, .3)) * 2 * math.pi / n, r.uniform(.5, 1.15)) for i in range(n))]


def inlay(t, outline, loops, pick):
    """flat face in the xy plane of the frame that is cut along the loops; pick(x, y) -> surface of each piece. Paint and stains lie in the face itself, nothing stands off"""
    from mathutils.geometry import delaunay_2d_cdt
    P, E = [], []
    for q in (outline, *loops):
        n = len(P)
        P += [V(a).to_2d() for a in q]
        E += [(n + i, n + (i + 1) % len(q)) for i in range(len(q))]
    W, _, T_, *_ = delaunay_2d_cdt(P, E, [], 0, 1e-5)
    t.begin()
    for f in T_:
        q = [W[i] for i in f]
        if area2(q) < 0:
            q.reverse()
        x, y = sum(a.x for a in q) / 3, sum(a.y for a in q) / 3
        if area2(q) > 1e-8 and _in(outline, x, y):
            t.poly([(a.x, a.y, 0) for a in q], pick(x, y))
    t.end()


def twist(t, c, d, r, n=3, st=RWIRE, w=.0024):
    """binding wire, n turns tight round a wire or two at c that run along d"""
    c, d = V(c), V(d).normalized()
    u = d.orthogonal().normalized()
    v = d.cross(u)
    t.tube([c + (u * math.cos(a) + v * math.sin(a)) * r + d * w * 2.1 * (a / 6.283 - n / 2) for a in (i * math.pi / 3 for i in range(n * 6 + 1))] + [c + u * (r + .016) + d * .012], w, st, 3)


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
    k: which board of the surface, weathered wood with fine grain; the whole length lies between two of the joints drawn there"""
    a, b = V(a), V(b)
    L, r = (b - a).length, t.rnd
    joint = (.055, .640, .215, .410, .705, .080, .130, .635, .030, .775)[k]
    st = S("painted_wood", r.choice(((.40, .36, .30), (.36, .31, .24), (.44, .41, .36), (.33, .30, .26), (.29, .215, .14))), wear=0, shade=shade)
    fresh = S("painted_wood", (.66, .50, .30), wear=0, shade=1.1)      # where it has split
    U = [0, 1] if t.lod else sorted([0, 1, .02 / L, 1 - .02 / L] + [(i + r.uniform(-.25, .25)) / (int(L / .6) + 1) for i in range(1, int(L / .6) + 1)])
    C = (-.5, .5) if t.lod or not any(broken) else (-.5, -.40, -.33, -.21, -.13, .02, .09, .22, .29, .41, .5)
    tip = [[(.04 + .36 * r.random() ** 1.6 if j % 2 else r.uniform(-.07, .05)) for j in range(len(C))] if q and not t.lod else [0] * len(C) for q in broken]
    if not t.lod:
        U = sorted(U + [.10 / L] * broken[0] + [1 - .10 / L] * broken[1])
    split = [r.uniform(-.07, .10) for _ in C]                   # the bare wood begins just as unevenly
    wob, ph = (0 if t.lod else .0045), r.uniform(0, 6)
    s0, v0 = r.uniform(.03, .05), 1 - (k + .5) / 10
    back = .86 * 1.6                                            # the grain runs to and fro between two joints of the picture, never stretched; each board starts somewhere else
    off, flip = r.uniform(.1, back - .1), r.choice((-1, 1))
    U = sorted(U + [(back * i - off) / L for i in range(1, int((L + off) / back + 1)) if .02 < back * i - off < L - .02])

    def P(i, j, z):
        u, c = U[i], C[j]
        x = u * L + (tip[1][j] if i == len(U) - 1 else 0) - (tip[0][j] if i == 0 else 0)
        if not t.lod:
            x += split[j] * (bool(broken[0] and i == 1) - bool(broken[1] and i == len(U) - 2))
        return (x, c * w + wob * math.sin(u * L * 2.3 + ph + (c > 0) * 2) * 2 * c - (.004 * math.copysign(1, c) if i in (0, len(U) - 1) and abs(c) == .5 and not t.lod else 0), z)
    uv = lambda p: (joint + s0 + abs(((p[0] + off) / 1.6 + .86) % 1.72 - .86), v0 + flip * p[1] / w * .078)      # noqa: E731
    with t.on(a, b - a, up):
        t.begin()
        n, m = len(U) - 1, len(C) - 1
        for i in range(n):
            new = not t.lod and (broken[0] and i == 0 or broken[1] and i == n - 1)
            for j in range(m):
                q = [P(i, j, th), P(i + 1, j, th), P(i + 1, j + 1, th), P(i, j + 1, th)]
                t.poly(q, fresh if new else st, uv=[uv(p) for p in q], smooth=0)
                q = [P(i, j, 0), P(i, j + 1, 0), P(i + 1, j + 1, 0), P(i + 1, j, 0)]
                t.poly(q, st.but(shade=shade * .8), uv=[uv(p) for p in q], smooth=0)
            for j, f in ((0, 1), (m, -1)):
                q = [P(i, j, 0), P(i + 1, j, 0), P(i + 1, j, th), P(i, j, th)][::f]
                t.poly(q, st.but(shade=shade * .7), uv=[(uv(p)[0], v0 + .02 * p[2] / th) for p in q], smooth=0)
        for i, f in ((0, -1), (n, 1)):
            for j in range(m):
                q = [P(i, j, 0), P(i, j + 1, 0), P(i, j + 1, th), P(i, j, th)][::f]
                t.poly(q, fresh if broken[f > 0] else WOOD.but(shade=shade * .75), smooth=0)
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
def _bulge(u, v, sd, b=.100):
    """the soil pushes the whole panel out, most in its lower third, and here and there in lumps several fields wide"""
    v = max(0, min(1, v))
    rim = max(0, math.sin(math.pi * u)) ** .6 * max(0, math.sin(math.pi * v ** .62)) ** .8
    a, c = .30 + .40 * abs(math.sin(sd * 2.7)), .22 + .22 * abs(math.sin(sd * 1.9))
    belly = math.exp(-((u - a) / .42) ** 2 - ((v - c) / .34) ** 2)
    lump = sum(h * math.exp(-((u - p) / .20) ** 2 - ((v - q) / .15) ** 2) for h, p, q in
               ((.030, .5 + .33 * math.sin(sd * 5.3), .62 + .12 * math.sin(sd * 3.7)), (-.026, .5 + .30 * math.sin(sd * 4.1 + 2), .55 + .2 * math.sin(sd * 6.1)), (.026, .5 + .36 * math.sin(sd * 7.7 + 1), .25)))
    return rim * (b * (.30 + .85 * belly) + lump)


def _tear(t, at, c, w, v0, v1, H, W, sd):
    """torn cloth low in a basket: soil behind the hole, a lip of cloth rolled outwards round it. The heap of what ran out is made by the model"""
    def hole(a, f=1.0):                                         # outline: a slit, wide below, ragged
        s, k = math.sin(a), math.cos(a)
        r = f * (1 + .13 * math.sin(a * 3 + sd) + .10 * math.sin(a * 7 + sd * 2))
        return c + w / 2 * k * r * (1 - .45 * max(0, s)) / W, (v0 + v1) / 2 + (v1 - v0) / 2 * s * r
    n = 18 if t.lod == 0 else 9
    A = [2 * math.pi * i / n for i in range(n)]
    dark, soil = EARTH.but(shade=.30), EARTH.but(shade=.85)
    R = [[at(*hole(a, f), o * (1 if math.sin(a) < .2 else .35)) for a in A] for f, o in ((1.02, .010), (.62, .026), (.05, .034))]
    t.begin()
    for (P, Q), lay in zip(zip(R[:-1], R[1:]), (0, 1)):
        for i in range(n):
            j, h = (i + 1) % n, math.sin(A[i] + math.pi / n)
            t.poly([P[i], P[j], Q[j], Q[i]], dark if h > .45 else EARTH.but(shade=.55) if h > .1 else soil, smooth=60)
    t.end()
    t.begin()                                                   # the lip: up from the cloth, over, and down to the soil
    lip = lambda i: 1 + .55 * abs(math.sin(i * 2.3 + sd)) * (1.5 if math.sin(A[i % n]) < 0 else 1)      # noqa: E731
    L = [[at(*hole(a, f * (1 + .05 * g * q)), o * g) for i, a in enumerate(A) for g in (lip(i),)] for f, o, q in ((1.13, .004, 1), (1.09, .018, 1), (1.02, .026, 0), (.96, .012, 0))]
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
    """cloth between two corners (outside on the right of p -> q), bulging behind a welded wire mesh that cuts creases into it; its top edge is turned over the wire.
    tear = (u, width, from, to as share of the height): hole in the cloth; tone: how the sun has changed the cloth; press: how much it bulges"""
    p, q = V((*p, 0)), V((*q, 0))
    d = (q - p).normalized()
    n, W, H = V((d.y, -d.x, 0)), (q - p).length, z1 - z0
    N, M = (6, 9) if t.lod < 2 else (4, 5)                      # fields of the mesh
    dip = _dip(sd) if t.lod < 2 else 0
    at = lambda u, v, o=0: p.lerp(q, u) + V((0, 0, z0 + H * v - dip * math.sin(math.pi * u) * v ** 3)) + n * (_bulge(u, v, sd) * press + o)      # noqa: E731
    tint = .84 + .16 * ((sd * .37) % 1)
    pale = .80 + .42 * ((sd * .618) % 1)                        # no two have been in the sun for the same time
    geo = GEO.but(col=tuple(a * b * pale for a, b in zip(GEO.col, tone)))

    def cloth(u, v):                                            # a little between the wires, in some fields hardly at all
        i, j = min(N - 1, int(u * N + 1e-6)), min(M - 1, int(v * M + 1e-6))
        a, b = min(1, max(0, u * N - i)), min(1, max(0, v * M - j))
        k = max(0, math.sin(math.pi * a)) * max(0, math.sin(math.pi * b)) * min(1, (1 - v) / .12)
        o = .003 + .017 * abs(math.sin(i * 5.1 + j * 3.7 + sd)) * (1.3 - .8 * v)
        if tear:
            k *= min(1, max(0, math.hypot((u - tear[0]) * W / tear[1] * 2, (v - (tear[2] + tear[3]) / 2) / (tear[3] - tear[2]) * 2) - 1.15))
        return at(u, v, o * k)

    def dirt(u, v):                                             # splashed up from the ground, runs of water from the edge, clouds
        if t.lod == 2:
            return geo.but(shade=tint * (.86 if v < .3 else 1))
        x = u * W
        low = min(1, .25 + v / (.42 + .05 * math.sin(x * 3 + sd)))
        s = tint * (.55 + .45 * low) * (1 + .03 * math.sin(x * 3 + sd))
        return geo.but(shade=min(1.05, s), col=tuple((a * low + b * (1 - low)) * min(1, s + .25) for a, b in zip(geo.col, (.33, .23, .13))))
    skin(t, cloth, N * (2, 2, 4)[t.lod], M * (2, 2, 3)[t.lod], dirt, W, H, smooth=85)
    if t.lod == 2:
        return

    def strip(P, s):                                            # a round wire, its two outer sides
        for A, B in zip(P[:-1], P[1:]):
            m = n * .0062
            t.poly([A - s, B - s, B + m, A + m], ZINC, smooth=80)
            t.poly([A + m, B + m, B + s, A + s], ZINC, smooth=80)
    t.begin()
    for j in range(1, M):
        strip([at(i / N, j / M, .001) for i in range(N + 1)], V((0, 0, .0030)))
    for i in range(1, N):
        strip([at(i / N, j / M, .004) for j in range(M + 1)][::-1], d * .0030)
    t.end()

    def hem(u, v):                                              # from under its ragged edge outside over the top wire to the soil: a fold as thick as a finger
        k = min(1, 8 * u, 8 * (1 - u))
        i = min(4, int(v * 5 + 1e-6))
        f = v * 5 - i
        drop = .085 + .010 * math.sin(u * 5 + sd * 3) + .006 * math.sin(u * 19 + sd) + .004 * math.sin(u * 53)
        out = .020 + .005 * math.sin(u * 11 + sd)
        L = [at(u, 1 - (drop - .012) / H, .003), at(u, 1 - drop / H, .004 + out * k), at(u, 1 - .012 / H, .006 + (out + .006) * k), at(u, 1, -.008) + V((0, 0, .018)), at(u, 1, -.034), at(u, 1, -.036) - V((0, 0, .06))]
        return L[i].lerp(L[i + 1], f)
    t.grid(hem, 16, 5, geo.but(shade=tint * .95), smooth=80)
    for i in range(26 if t.lod == 0 else 0):                    # threads of its frayed edge
        u = (i + t.rnd.uniform(.2, .8)) / 26
        a, l = hem(u, .2), t.rnd.uniform(.012, .034)
        t.poly([a - d * .003 + V((0, 0, .004)), a - V((0, 0, l)) + d * t.rnd.uniform(-.008, .008) + n * .002, a + d * .003 + V((0, 0, .004))], geo.but(shade=tint * .85))
    if tear:
        _tear(t, at, *tear, H, W, sd)


def _spring(t, x, y, z0, z1, coil=True):
    """joint of two panels: bar in a spiral of wire"""
    if t.lod == 2:
        return
    t.rod((x, y, z0), (x, y, z1 + .04), .010, ZINC, 5)
    if coil and t.lod == 0:
        n = round((z1 - z0) / .115) * 5
        t.tube([(x + .018 * math.cos(k * 1.2566), y + .018 * math.sin(k * 1.2566), z0 + (z1 - z0) * k / n) for k in range(n + 1)], .0040, ZINC, 3)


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
            stone(t, r * q * math.cos(b) - back, r * 1.15 * q * math.sin(b), max(0, h * (1 - q)) + s * .2, s, n=6)


@model(3.0)
def basket_wall(t):
    """row of earth-filled wire baskets, 3 m long (x) and 1.1 m deep, 1.4 m high; pieces continue at x = +-1.5, corner: basket_corner"""
    t.fix = False                                               # all sheets face outwards
    _basket_row(t, -1.5, 3, -.02, 1.42, 1.06, 1, tear={(2, 1): (.55, .26, .20, .47)})
    _spilt(t, .95, .60, 90, .40, .52)
    t.decal("n4", (-.02, -.66, .86), (1, 0, 0), (0, 0, 1), .30, bend=True, lift=.010)      # stencilled on the cloth
    weed(t, .45, -.20, 1.44, 8, .30)
    weed(t, -1.0, .25, 1.45, 6, .22, STRAW)
    weed(t, -1.35, -.62, 0, 8, .24, STRAW)
    t.solid([(x, y, z) for x in (-1.5, 1.5) for y in (-.58, .58) for z in (0, 1.45)])


@model(2.6)
def basket_corner(t):
    """corner of the basket wall: its rows continue at x = 1.5 (along x) and at y = 1.5 (along y), 1.4 m high"""
    t.fix = False                                               # all sheets face outwards
    _basket_row(t, -.53, 2, -.02, 1.42, 1.06, 5, ends=(True, True), tear={(0, 1): False, (1, 1): (.42, .24, .18, .44)})
    with t.at(0, .53, 0, yaw=90):
        _basket_row(t, 0, 1, -.02, 1.42, 1.06, 12, ends=(False, True), tone=(1.10, 1.08, 1.06))
    _spilt(t, 1.05, .60, 90, .36, .46)
    bucket(t, .74, 1.32, 0, fill=EARTH)
    shovel(t, (1.02, 1.02, .05), (.73, 1.20, 1.12))
    weed(t, -.1, .1, 1.47, 9, .30)
    weed(t, -.60, -.62, 0, 9, .26, STRAW)
    t.solid([(x, y, z) for x in (-.55, 1.5) for y in (-.57, .57) for z in (0, 1.45)])
    t.solid([(x, y, z) for x in (-.57, .57) for y in (.5, 1.55) for z in (0, 1.45)])


# ------------------------------------------------------------ concrete and steel
PALE, SIGNAL = S("cast", (.80, .77, .69), wear=0, scale=.55), S("cast", (.50, .045, .030), wear=0, scale=.55)      # paint that has soaked into the concrete


@model(2.1)
def barrier_block(t):
    """concrete road barrier, 2 m long (x), 0.81 m high, set end to end with tongue and groove"""
    r, near = t.rnd, t.lod == 0
    notch = ((-.68, -.34), (.34, .68))
    bits = lambda n, a, b: [(r.uniform(-.97, .97), r.uniform(a, b), r.uniform(.014, .045)) for _ in range(n)]      # noqa: E731
    big = [(-.62, .055, .070), (-.55, .030, .040), (.21, .032, .055), (.95, .11, .065), (.88, .040, .050)]      # where a piece is missing: along the top, and at the foot of each side
    tops = big + bits(13, .006, .018) if near else []
    feet = {1: [(.86, .085, .065), (.79, .030, .030), (.10, .035, .05), (-.25, .060, .045), (-.96, .05, .05)] + bits(9, .007, .022), -1: [(-.93, .08, .065), (.20, .05, .04), (.97, .04, .05)] + bits(9, .007, .022)} if near else {1: [], -1: []}
    chip = lambda x, C: max([max(0, 1 - abs(x - c) / w) * k for c, k, w in C] or [0])      # noqa: E731
    X = {-1.0, 1.0} | ({x + o for q in notch for x in q for o in (-.001, .001)} if t.lod < 2 else set()) | ({-.985, .985} if near else set())
    X |= {round(min(.985, max(-.985, c + o * w)), 3) for C in (tops, feet[1], feet[-1]) for c, _, w in C for o in (-1, -.35, .2, 1)}
    X = sorted(X)
    lean = (.088 - .14) / (.775 - .33)

    def side(x, s):
        c, d, k = chip(x, tops) * (1 if s > 0 else .5), chip(x, feet[s]), .964 if near and abs(x) == 1 else 1
        b = .095 if any(a < x < e for a, e in notch) else 0
        z = .775 - c * .75
        return [V((x, y * k, q)) for y, q in ((.30 - d, b), (.30 - d * .7, .11 + d * .35), (.3 - .16 / .22 * .07, .18), (.14, .33), (.14 + lean * (z - .33), z), (.062 - c * .25, .81 - c))]
    R = {s: [side(x, s) for x in X] for s in (1, -1)}
    up = V((0, lean, 1))
    L = up.length
    t.begin()
    for s in t.sides():
        for i, (A, B) in enumerate(zip(R[s][:-1], R[s][1:])):
            end = near and i in (0, len(X) - 2)
            for k in range(5):
                if k in (2, 3) and not end:
                    continue
                broken = k in (0, 1) and feet[s] and max(chip((A[0].x + B[0].x) / 2, feet[s]), 0) > .005 or k == 4 and chip((A[0].x + B[0].x) / 2, tops) > .004
                t.poly([A[k], A[k + 1], B[k + 1], B[k]], OLDCONC.but(shade=.80 if broken else (.78, .86, .92, 1, 1.03)[k]))
        m = slice(1, -1) if near else slice(None)
        Q = R[s][m]
        with t.on((0, .14, .33), (-1, 0, 0), (0, -.16, .22)):   # the slope
            g = .15 * math.hypot(.16, .22) / .22
            inlay(t, [(-q[3].x, 0) for q in Q][::-1] + [(-q[2].x, -g) for q in Q], [], lambda x, y: OLDCONC.but(shade=.93))
        # the steep face: stripes; the paint has come off in fine flakes, in clusters and along the edges
        with t.on((0, .14, .33), (-1, 0, 0), up):
            O = [(-q[3].x, 0) for q in Q] + [(-q[4].x, (q[4].z - .33) * L) for q in Q][::-1]
            v0, v1, a = .085, .385, .925
            if t.lod:
                band = [(-a, v0), (a, v0), (a, v1), (-a, v1)]
            else:
                rough = lambda p, q, n: [(p[0] + (q[0] - p[0]) * i / n + r.uniform(-.002, .002), p[1] + (q[1] - p[1]) * i / n + r.choice((0, .001, -.001, .002, -.003))) for i in range(n)]      # noqa: E731
                band = rough((-a, v0), (a, v0), 46) + rough((a, v0), (a, v1), 7) + rough((a, v1), (-a, v1), 46) + rough((-a, v1), (-a, v0), 7)
            bars = [[(x, v0 - .03), (x + .145, v0 - .03), (x + .145 + .22, v1 + .03), (x + .22, v1 + .03)] for x in (-1.20 + .29 * i for i in range(8))]
            gone = []
            for i in range(15 if near else 0):
                x, y = ((r.uniform(-a, a), v0), (r.uniform(-a, a), v1), (r.uniform(-a, a), r.uniform(v0, v0 + .14)), (r.choice((-a, a)), r.uniform(v0, v1)), (.62, v1))[i % 5]
                for _ in range(r.randint(4, 9)):
                    b = .0022 + .015 * r.random() ** 3
                    gone.append(_blot(r, x + r.gauss(0, .040), y + r.gauss(0, .014), b * r.uniform(1, 1.9), b, 6 if b < .006 else 9))

            def pick(x, y):
                if not _in(band, x, y):
                    return OLDCONC
                if any(_in(q, x, y) for q in gone):
                    return OLDCONC.but(shade=.88)
                return (SIGNAL if any(_in(q, x, y) for q in bars) else PALE).but(shade=1 if y > .2 else .95)
            inlay(t, O, [band, *bars, *gone], pick)
    P, N = R[1], R[-1]
    M = [[V((p.x, -p.y, p.z)) for p in q] for q in N]
    for A, B, C, D in zip(P[:-1], P[1:], M[:-1], M[1:]):
        t.poly([A[5], C[5], D[5], B[5]], OLDCONC.but(shade=.80 if chip((A[0].x + B[0].x) / 2, tops) > .012 else 1))
        t.poly([C[0], A[0], B[0], D[0]], OLDCONC.but(shade=.6))
    for A, C, f in ((P[0], M[0], -1), (P[-1], M[-1], 1)):
        for a, b in ((0, 3), (3, 5)):
            t.poly((A[a:b + 1] + C[a:b + 1][::-1])[::f], OLDCONC.but(shade=.95))
    t.end()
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
    for x in (-.52, .52):
        t.tube([(x - .065, 0, .79), (x - .06, 0, .86), (x + .06, 0, .865), (x + .065, 0, .79)], .010, RUST, 7, bend=.03)
    for s, zz in ((-1, (.655, .70)), (1, (.635, .68))) if t.lod < 2 else ():      # loops of both blocks lie over each other, a pin goes through them
        for z in zz:
            t.tube([(s * .97, -.045, z), (s * 1.045, -.045, z), (s * 1.075, 0, z), (s * 1.045, .045, z), (s * .97, .045, z)], .0075, RUST, 6, bend=.03)
    if near:
        t.tube([(1.046, 0, .56), (1.046, 0, .76), (1.046, .05, .785)], .009, RUST, 7, bend=.02)
        for y, a in ((-.015, .05), (.030, .02)):                # reinforcement in the broken corner
            t.tube([(.86, y, .735), (.95, y, .742), (.985 + a * .3, y + .01, .775 + a)], .006, RUST, 5, bend=.03)
        for i in range(5):                                      # what broke off there
            a = i * 2.1
            stone(t, .93 + .10 * math.cos(a), .43 + .09 * math.sin(a), .004, .014 + .004 * i, OLDCONC)
    for s in (-1, 1):
        drift(t, lambda u, v: (-1.02 + 2.04 * u, s * (.44 + .07 * math.sin(u * 9 + s) - .20 * v), .060 * v * (.6 + .4 * math.sin(u * 7 + s * 2))), 16, 3)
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


def _tooth(t, x, y, w, h, yaw=0, tilt=0, st=OLDCONC, sd=0, chips=(), marks=()):
    """heavy truncated pyramid on an upright foot, cast in one piece: bevelled edges, seams of the formwork, a lifting loop that rusts.
    chips: (edge 0-3, height as share, length, width) flat breaks along an edge, height 1 = the corner at the top; marks: (side 0-3, decal, width)"""
    foot, top, r, e = .16, .36, t.rnd, .024
    nicks = [(k, r.uniform(.1, .93), r.uniform(.035, .075), e + r.uniform(.008, .018)) for k in range(4) for _ in range(3)]
    half = lambda z: w / 2 * (1 if z < foot else 1 - (1 - top) * (z - foot) / (h - foot))      # noqa: E731
    z1 = h - e
    fresh, seam = st.but(shade=st.shade * .80), st.but(shade=st.shade * .42)
    RUSTY = st.but(col=(.33, .17, .075))
    W = []                                                      # how wide the bevel is, from the foot to the top
    for k in range(4):
        q = [(foot, e)]
        for _, f, l, b in sorted(c for c in (*chips, *nicks) if c[0] == k and t.lod == 0):
            z = foot + (z1 - foot) * f
            if z - l > q[-1][0] + .005 and (f == 1 or z + l * .6 < z1 - .18):
                q += [(z + l * m, e + (b - e) * g * r.uniform(.8, 1.15)) for m, g in ((-1, 0), (-.72, .55), (-.50, .42), (-.25, 1.1), (0, 1.15), (.22, .66), (.55, 0)) if f < 1 or m <= 0]
        W.append(q if q[-1][0] >= z1 - 1e-6 else q + [(z1, e)])
    turn = lambda k, p: V(((p[0], -p[1], -p[0], p[1])[k % 4], (p[1], p[0], -p[1], -p[0])[k % 4], p[2]))      # noqa: E731
    with t.at(x, y, -.03, yaw=yaw, pitch=tilt, roll=tilt * .4):
        t.begin()
        up = V((half(h) - half(foot), 0, h - foot))
        k1 = up.length / (h - foot)
        for s in range(4):
            A, B = W[s], W[s - 1]
            a = half(foot)
            t.poly([turn(s, p) for p in ((a, -a + e, -.12), (a, a - e, -.12), (a, a - e, foot), (a, -a + e, foot))], st.but(shade=st.shade * .84), seed=sd)
            t.poly([turn(s, (a, a - e, -.12)), turn(s + 1, (a, -a + e, -.12)), turn(s + 1, (a, -a + e, foot)), turn(s, (a, a - e, foot))], st.but(shade=st.shade * .84), seed=sd)
            for (za, wa), (zb, wb) in zip(A[:-1], A[1:]):
                f = [turn(s, (half(za), half(za) - wa, za)), turn(s + 1, (half(za), wa - half(za), za)), turn(s + 1, (half(zb), wb - half(zb), zb)), turn(s, (half(zb), half(zb) - wb, zb))]
                t.poly(f, fresh if max(wa, wb) > e else st, seed=sd)
            with t.at(yaw=s * 90):
                with t.on((a, 0, foot), (0, 1, 0), up):         # the side, with the seams in it
                    O = [(half(z) - b, (z - foot) * k1) for z, b in A] + [(b - half(z), (z - foot) * k1) for z, b in B[::-1]]
                    H, holes, loops = (z1 - foot) * k1, [], []
                    cuts = [H * (f + .015 * math.sin(f * 20 + sd + s)) for f in (.25, .50, .75)]
                    if t.lod == 0:
                        loops = [[(x, c - r.uniform(.002, .0055)) for x in (-a, -a * .4, a * .3, a)] + [(x, c + r.uniform(.002, .0055)) for x in (a, a * .5, -a * .2, -a)] for c in cuts]
                        for _ in range(4):                      # air holes sit in clusters
                            cx, cy = r.uniform(-.7, .7) * half(foot), r.uniform(.08, .92) * H
                            holes += [_blot(r, cx + r.gauss(0, .07), cy + r.gauss(0, .035), b, b * .8, 6) for b in (.003 + .012 * r.random() ** 3 for _ in range(7))]
                    tone = [1 - .24 * abs(math.sin(i * 2.7 + sd * 3 + s)) for i in range(4)]

                    def pick(x, y):
                        if any(_in(q, x, y) for q in holes):
                            return st.but(shade=.30)
                        if any(_in(q, x, y) for q in loops):
                            return seam
                        return st.but(shade=st.shade * tone[sum(y > c for c in cuts)])
                    inlay(t, O, loops + holes, pick)
        wt = [q[-1][1] for q in W]
        b = half(z1) - e * .8
        cap = []
        for s in range(4):
            g, a0, a1 = half(z1), wt[s - 1], wt[s]
            p = [turn(s, (b, a0 - b, h)), turn(s, (b, b - a1, h))]
            cap += p
            t.poly([turn(s, (g, a0 - g, z1)), turn(s, (g, g - a1, z1)), p[1], p[0]], st, seed=sd)
            t.poly([turn(s, (g, g - a1, z1)), turn(s + 1, (g, a1 - g, z1)), turn(s + 1, (b, a1 - b, h)), p[1]], fresh if a1 > e else st, seed=sd)
        rust = [_blot(r, c, 0, .034, .040, 10) for c in (-.075, .075)] if t.lod == 0 else []
        with t.at(0, 0, h):
            inlay(t, [(p.x, p.y) for p in cap], rust, lambda x, y: RUSTY if any(_in(q, x, y) for q in rust) else st)
        t.end()
        for s, name, ww in marks:
            with t.at(yaw=s * 90):
                z = .56 * h
                t.decal(name, (half(z), 0, z), (0, 1, 0), up, ww, lift=.0025)
        t.tube([(-.075, .0, h - .06), (-.070, .0, h + .09), (.070, 0, h + .095), (.075, 0, h - .06)], .014, S("rust", (.20, .11, .06), wear=0), 10, bend=.05)
        t.solid([(a * half(z), b * half(z), z) for z in (-.12, foot, h) for a in (-1, 1) for b in (-1, 1)])


@model(3.9)
def dragon_teeth(t):
    """group of three concrete teeth against vehicles, 3.8 m along x, for rows with 1.3 m between the teeth; somebody has painted a smile on one"""
    _tooth(t, -1.30, .10, 1.10, .98, 4, -4, sd=1, chips=((3, 1, .13, .075), (0, .42, .09, .055), (1, .7, .06, .045)), marks=((0, "n1", .22),))
    _tooth(t, .02, -.14, 1.06, 1.10, -9, 2, OLDCONC.but(shade=.92), sd=2.3, chips=((0, .66, .08, .060), (1, 1, .10, .060), (3, .30, .10, .050)), marks=((1, "f_zahn", .40), (3, "n2", .24)))
    with t.at(0, 0, -.10):
        _tooth(t, 1.34, .08, 1.12, .94, 16, 13, OLDCONC.but(shade=.97), sd=4.1, chips=((0, 1, .16, .095), (2, .5, .09, .060), (3, .72, .07, .05)), marks=((3, "n3", .22),))
    for x, y, rx, ry, h in ((-1.3, .1, .98, .92, .32), (0, -.14, .94, .90, .30), (1.48, .08, 1.0, .96, .40)):
        heap(t, x, y, rx, ry, h, nu=24, nv=5)
    for x, y, r in ((1.42, .98, .050), (1.56, 1.06, .032), (1.30, 1.10, .026), (-.58, -.82, .034)):
        stone(t, x, y, r * .25, r, OLDCONC, 12)
    for x, y in ((-.68, .62), (.62, -.76), (-2.16, -.25)):
        weed(t, x, y, 0, 8, .30, STRAW if x < 0 else LEAF)


# ------------------------------------------------------------ wire
def _picket(t, x, y, h=1.10, lean=(0, 0), eyes=(.05, .50, .955)):
    """screw picket: bar with eyes for the wire"""
    q = lambda z: (x + lean[0] * z / h, y + lean[1] * z / h, z)      # noqa: E731
    t.rod((x, y, -.03), q(h), .015, RUST, 7)
    for z in eyes if t.lod == 0 else ():
        p = q(z)
        t.tube([(p[0] + .034 * math.cos(a), p[1] + .014 * a / 6.3, p[2] + .034 * math.sin(a)) for a in (i * math.pi / 4 for i in range(9))], .007, RUST, 4)


def _coil(t, x0, x1, y, z, r, turns, n=36, st=ZINC, barb=7, pack=1.0, tail=(), hand=1, lean=.43):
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
            if (a - b).length < .034:
                d = (at(m * .4 + .01) - at(m * .4 - .01)).normalized()
                twist(t, (a + b) / 2, d, .5 * (a - b).length + .0065)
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
    at = _coil(t, -.6, .29, 0, 0, .47, 9, n=48, barb=12, pack=1.5, tail=[(X + .030 * math.cos(a), .030 * math.sin(a), .010 + .0019 * a) for a in (i * math.pi / 4 for i in range(4, 40))] if t.lod == 0 else ())
    BAR = S("rust", (.17, .095, .055), wear=0)                   # hardly any paint left
    t.rod((X, 0, -.05), (X + .01, 0, 1.46), .022, BAR, 14, e=.003)
    if t.lod == 0:
        t.turn([(.0, 0), (.055, 0), (.055, .008), (.0, .008)], BAR, 16)
        for a in (.13, .37, .63, .87):                          # the last turn is tied to the post all the way up
            p = at(8 + a)
            q = V((X + .006 * p.z, 0, p.z + .02))
            t.tube([p, p.lerp(q, .5) + V((0, 0, .01)), q + V((-.02, .02, 0))], .0035, RWIRE, 3)
            wound(t, q.x, 0, q.z - .02, .0255, 4)
            twist(t, p, at(8 + a + .01) - at(8 + a - .01), .0085)
        wound(t, X + .006, 0, .93, .026, 7)
    barbed(t, hang((-.6, .015, .955), (X, .02, .955), .012, 4), .24)
    barbed(t, hang((-.6, .015, .05), (X, .02, .05), .0, 3), .24)
    for i in (1, 3, 5) if t.lod == 0 else ():
        p = at(i + .5)
        twist(t, (p.x, .008, p.z + .002), (1, 0, 0), .011, 4)
    for s in (-1, 1):                                           # held by two wires below the sign
        a, b = V((X + .01, 0, .88)), V((.97, s * .46, .10))
        strand(t, [a, b], .0055, RWIRE)
        t.rod(b + V((.035, s * .025, -.16)), b + V((-.015, -s * .010, .07)), .017, BAR, 9)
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
        k = lambda: r.randrange(10)      # noqa: E731
        a, b, th = -W - r.uniform(-.02, .09), W + r.uniform(-.02, .09), r.uniform(.040, .046)
        tilt = [r.uniform(-.004, .004) for _ in range(3)]
        if 1.28 < z < 1.46:
            h = .178                                            # as high as a boot can jam in
        zz = z + h / 2
        if 1.28 < z < 1.46:                                     # this one has broken: a foothold for everybody who came later
            board(t, (0, a, zz), (0, -.70, zz - .012), (0, 0, 1), h, th, 6, 1, (False, True))
            board(t, (0, .98, zz - .03), (0, b, zz), (0, 0, 1), h, th, 2, 1, (True, False))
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
            board(t, (x, -W - r.uniform(-.03, .05), 1.632), (x, W + r.uniform(-.03, .05), 1.632), (-1, 0, 0), .185, .045, (2, 6, 5, 0)[i], (1, .85, .9, 1.1)[i])
    t.solid([(x, y, z) for x in (-.96, -.14) for y in (-W, W) for z in (1.56, 1.69)])
    with t.at(-1.0, 1.15, 0, pitch=0):
        for y in (-.22, .22):
            log(t, (-.55, y, 0), (.0, y, 2.0), .035, n=7)
        for i in range(5):
            u = .17 + i * .165
            log(t, (-.55 + .55 * u, -.28, 2 * u), (-.55 + .55 * u, .28, 2 * u), .024, n=6)
    number(t, (.05, -1.62, 2.52), (0, 1, 0), (0, 0, 1), 1, .34)
    sign(t, "f_bahn", .048, .675, 2.46, w=1.02)
    helmet(t, -.085, -W + .12, H + .175, yaw=20, pitch=7, roll=13)
    if t.lod < 2:                                               # jammed in the gap and caught on a nail by its laces; its owner went on without it
        boot(t, .078, -.44, foot + .003, 180, -13)
    if t.lod == 0:
        t.tube([(.045, -.40, foot + .30), (.085, -.40, foot + .305), (.092, -.40, foot + .322)], .0045, RUST, 6, bend=.008)
        for o in (-.022, .020):
            t.tube(smooth_line([(.108, -.44 + o, foot + .215), (.098, -.425 + o * .8, foot + .262), (.078, -.402 + o * .2, foot + .312)], 3), .0042, S("canvas", (.34, .28, .16), wear=0), 4)
    for s, x in ((1, .30), (-1, -.42)):                         # the sand in front is trodden, some has blown against the foot
        drift(t, lambda u, v: (x + (.28 + .10 * math.sin(u * 11)) * (1 - 2 * v) * s * (1 if v < .5 else .9), -2.1 + 4.2 * u, .10 * math.sin(math.pi * v) * (.5 + .5 * math.sin(u * 8 + s))), 16, 4, stones=5)
    weed(t, .15, .9, 0, 8, .22)
    weed(t, -.25, -1.95, 0, 9, .28, STRAW)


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


def tyre(t, x, y, z, r=.42, w=.24, yaw=0, pitch=0, roll=0, n=28, paint=None, text=None, fill=.1):
    """old tyre lying on its side, its lower half in the ground: fine tread of ribs and sipes with dust in the grooves, bead and letters on the sidewall;
    paint: colour of its upper side; fill: height of the sand in it, as share of half its width"""
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll):
        h = w / 2
        rub, dust = RUBBER.but(shade=.40), EARTH.but(shade=.12)
        side = paint or RUBBER.but(shade=.50)
        if t.lod:
            t.turn([(r, -.5 * h), (r, .5 * h), (.88 * r, h), (.70 * r, h), (.58 * r, .9 * h), (.58 * r, .2 * h)] if t.lod == 1 else [(r, -.4 * h), (r * .97, .7 * h), (.86 * r, h), (.58 * r, h), (.58 * r, .2 * h)], rub, 24, caps=False, sts=[rub, rub, side, side, rub] if t.lod == 1 else [rub, rub, side, rub])
        else:
            P = [(1, -.40), (1, .02), (.970, .05), (1, .08), (1, .42), (.970, .45), (.992, .48), (.955, .80), (.885, 1.0), (.78, 1.03), (.705, .985), (.690, 1.01), (.60, .93), (.565, .60), (.60, .05)]
            t.turn([(q * r, v * h) for q, v in P], rub, n, caps=False, smooth=40, sts=[rub, dust, dust, rub, dust, dust, rub, rub, side, side, side, side, rub, rub])
            t.begin()
            m = round(r * 92)
            for i in range(m):                                  # sipes, slanted from rib to rib
                a = 2 * math.pi * i / m
                for (q0, v0), (q1, v1), o, lean, wide in (((1, -.38), (1, .02), 0, .06, .008), ((1, .08), (1, .42), .5, -.06, .008), ((.992, .48), (.955, .80), .25, .03, .016)):
                    a0 = a + o * 2 * math.pi / m
                    a1 = a0 + lean
                    k = wide / 2 / r
                    C = lambda f, q, v: ((q * r + .0025) * math.cos(f), (q * r + .0025) * math.sin(f), v * h)      # noqa: E731
                    t.poly([C(a0 - k, q0, v0), C(a0 + k, q0, v0), C(a1 + k, q1, v1), C(a1 - k, q1, v1)], RUBBER.but(shade=.05))
            t.end()
        t.turn([(.64 * r, fill * h), (.40 * r, (fill + .02) * h), (.20 * r, (fill + .14) * h), (0, (fill + .17) * h)], EARTH, 14, caps=False, smooth=80)
        if text:
            for a in (0, 180):
                with t.at(0, 0, 0, yaw=a):
                    t.decal(text, (0, -.79 * r, 1.03 * h), (1, 0, 0), (0, 1, 0), .44 * r, lift=.007)


@model(5.6)
def tyre_steps(t):
    """obstacle 6: two rows of old tyres of three sizes to run through, 5 m along x, 1.9 m wide, trodden into the sand, held by timber"""
    # x, y, radius, width, height of the middle, roll, sand in it, paint, letters
    T_ = [(-2.12, -.43, .45, .25, .085, 2, .30, None, "s_last"), (-2.16, .47, .38, .21, .100, -2, .0, WHITE, None),
          (-1.24, -.49, .37, .20, .085, -3, .55, None, "s_luft"), (-1.20, .43, .45, .25, .060, 2, .10, None, "s_last"),
          (-.36, -.44, .44, .25, .105, -3, .15, YELLOW, None), (-.42, .50, .32, .17, .095, 9, .2, None, None),
          (.50, -.45, .38, .21, .070, 2, .75, None, "s_luft"), (.44, .44, .45, .25, .090, -2, .0, None, "s_last"),
          (1.34, -.42, .45, .25, .070, -2, .35, None, "s_last"), (1.28, .50, .37, .20, .110, -10, .1, None, "s_luft"),
          (2.16, -.50, .33, .17, .070, 4, .4, RED.dark(.55), None), (2.18, .42, .44, .25, .075, 2, .6, None, None)]
    for i, (x, y, r, w, z, roll, fill, paint, text) in enumerate(T_):
        tyre(t, x, y, z + .02, r, w, i * 47, 0, roll, round(17 + r * 20), paint, text, fill)

    def sand(u, v):                                             # trodden between them, piled up against each
        x, y = -2.74 + 5.48 * u, -.93 + 1.86 * v
        z = .030 + .014 * math.sin(x * 5 + y * 3) * math.sin(y * 6 - x * 2) + .007 * math.sin(x * 13 + y * 11)
        for a, b, r, w, c, *_ in T_:
            q = math.hypot(x - a, y - b) - r
            z += (.060 + .030 * math.sin(3 * math.atan2(y - b, x - a) + a)) * math.exp(-(q / .11) ** 2)
        return (x, y, z)
    t.grid(sand, 40, 14, EARTH, smooth=80)
    for s in (-1, 1):
        log(t, (-2.75, s * .98, .07), (2.75, s * .97, .07), .08, .07, TIMBER, 9, rings=2, bow=.02)
        for x in (-2.5, -.1, 2.45):
            log(t, (x, s * 1.09, 0), (x, s * 1.09, .34), .038, .034, TIMBER2, 7)
    for x in (-2.82, 2.82):
        log(t, (x, -1.1, .065), (x, 1.1, .065), .07, .07, TIMBER2, 9)
    for x, y in ((-2.66, 1.12), (.9, -1.10), (2.95, -.60)):
        weed(t, x, y, 0, 7, .2, STRAW)
    sign(t, "n6", 2.80, -1.28, .70, 0, .30, YELLOW)
    post(t, 2.75, -1.28, .95, .05, solid=False)
    foot(t, 2.75, -1.28, .20, .07, 2)
    for s in (-1, 1):
        t.solid([(x, y, z) for x in (-2.55, 2.55) for y in (s * .05, s * .87) for z in (0, .18)])


REDSOCK, WHITESOCK = S("burlap", (.50, .04, .03), wear=0, scale=.5), S("burlap", (.78, .76, .70), wear=0, scale=.5)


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


@model(2.3)
def searchlight(t):
    """searchlight of 0.9 m on a stand with handwheels, 2.1 m high, shines towards +X; somebody stuck a rubber duck to the glass"""
    WORN = OLIVE.but(wear=1)                                    # the stand is carried, kicked and set down hard: bare metal at its edges
    weld = lambda a, b: t.tube([V(a).lerp(V(b), k / 7) + V([t.rnd.uniform(-.0012, .0012) for _ in range(3)]) for k in range(8)], [.0055 + .0012 * (k % 2) for k in range(8)], OLIVE.dark(.62), 5) if t.lod == 0 else None      # noqa: E731
    for i in range(4):                                          # legs: welded box sections on hinges, with screw jacks
        with t.at(0, 0, 0, yaw=45 + 90 * i):
            sec = lambda x, z, w, h: [(x, w, z - h), (x, w, z + h), (x, -w, z + h), (x, -w, z - h)][::-1]      # noqa: E731
            t.loft([sec(.08 if t.lod == 2 else .20, .42, .042, .060), sec(.50, .345, .036, .046), sec(.82, .225, .030, .032)], WORN, smooth=0, worn=1)
            if t.lod < 2:
                for s in (-1, 1):                               # cheeks on the column with the hinge bolt
                    t.prism([(.10, .33), (.24, .36), (.28, .42), (.24, .48), (.10, .51)], *sorted((s * .046, s * .060)), WORN, e=.004)
                    weld((.139, s * .061, .345), (.139, s * .061, .495))
                    with t.on((.235, s * .060, .42), (1, 0, 0), (0, 0, s)):
                        t.turn([(.024, 0), (.024, .010), (.014, .010), (.014, .018)], STEEL, 8, smooth=0)
                t.rod((.82, 0, .145), (.82, 0, .295), .040, RUST, 12, e=.006)
            t.rod((.82, 0, .02), (.82, 0, .36), .019, STEEL, 8)
            if t.lod == 2:
                continue
            with t.at(.82, 0, 0):
                t.turn([(.11, 0), (.11, .014), (.045, .030), (.035, .055)], RUST, 16, smooth=30)
                t.rod((-.085, 0, .345), (.085, 0, .345), .010, STEEL, 6)
            if t.lod == 0:
                with t.on((.36, 0, .433), (.32, 0, -.08), (0, 1, 0)):      # welded stiffener
                    t.plate([(-.11, -.008), (.115, -.008), (.115, .008), (-.11, .008)], .018, OLIVE, e=.004)
    t.turn([(.12, .27), (.14, .29), (.14, .52), (.165, .53), (.165, .555), (.115, .565), (.105, .72), (.13, .735), (.20, .74), (.20, .775)] if t.lod < 2 else [(.14, .28), (.14, .52), (.11, .70), (.2, .775), (.2, .845)], OLIVE, 24, smooth=30)
    if t.lod < 2:
        t.turn([(.165, .775), (.165, .80), (.21, .80), (.21, .838), (.0, .838)], STEEL.dark(.7), 24, caps=False, smooth=30)
    if t.lod == 0:
        for i in range(8):
            a = i * math.pi / 4 + .2
            for r, z in ((.152, .555), (.185, .838)):
                with t.at(r * math.cos(a), r * math.sin(a), z):
                    t.turn([(.013, 0), (.011, .010)], STEEL, 6, smooth=0)
    # yoke of bent sheet: channel below, arms with folded rims
    t.box(-.10, .10, -.575, .575, .840, .856, WORN, e=.004, skip=under(t))
    for s in (-1, 1):
        with t.on((s * .098, 0, .8825), (0, s, 0), (0, 0, 1)):  # holes make it lighter
            t.plate(rect(-.575, .575, -.0425, .0425, .012, 2), .012, WORN, e=.0045, holes=[oval(x, .004, .034, .019, 14) for x in (-.45, -.33, -.21, .21, .33, .45)])
        for y in (-.27, .27):
            weld((s * .094, y - .29, .859), (s * .094, y + .29, .859))
    arm = [(-.11, .845), (.11, .845), (.11, .93), (.075, 1.36), (.060, 1.49), (.0, 1.535), (-.060, 1.49), (-.075, 1.36), (-.11, .93)]
    for s in t.sides():
        t.prism(arm, .562, .574, WORN, e=0, holes=[oval(0, z, a, a * 1.25, 18) for z, a in ((1.045, .046), (1.175, .038), (1.285, .030))])
        if t.lod < 2:
            for a, b in zip(arm[1:-1], arm[2:]):                # rim
                d = V((b[0] - a[0], 0, b[1] - a[1]))
                with t.on((a[0], .574, a[1]), d, (0, 1, 0)):
                    t.box(-.003, d.length + .003, -.013, .034, -.005, .009, WORN, e=.004)      # laps over the edge of the plate
            weld((-.108, .581, .852), (.108, .581, .852))
            with t.on((0, .574, 1.44), (-1, 0, 0), (0, 0, 1)):  # bearing, grease has come out of it
                t.plate([(a * .083 * (1 + .10 * math.sin(i * 2.3)), b * .078 * (1 + .12 * math.sin(i * 1.7)) - (.045 if b < -.8 else 0)) for i, (a, b) in enumerate((math.cos(k * .2618), math.sin(k * .2618)) for k in range(24))], .0015, S("plastic", (.035, .027, .016), wear=0), e=0)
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
        t.turn([(.06, -.17), (.11, -.161), (.17, -.145), (.225, -.120), (.27, -.090), (.315, -.049), (.35, .0), (.378, .060), (.395, .12), (.408, .19), (.410, .262)][::1 + t.lod], S("steel", (.86, .89, .92), wear=0), 48, axis="x", caps=False, smooth=80)      # silvered mirror
        t.turn([(.065, -.172), (.065, -.15), (.045, -.14), (.045, -.06), (.055, -.055), (.055, -.03), (.03, -.02)], S("steel", (.80, .50, .16), wear=0), 16, axis="x", smooth=35)      # lamp holder
        t.turn([(.025, -.02), (.038, .0), (.060, .05), (.062, .085), (.045, .115), (0, .13)], LAMP, 14, axis="x", caps=False, smooth=80)
        for a in (.5, 2.6, 4.7) if t.lod < 2 else ():           # it is held by three struts
            t.rod((-.045, .050 * math.cos(a), .050 * math.sin(a)), (.20, .395 * math.cos(a), .395 * math.sin(a)), .006, STEEL, 6)
        t.turn([(.0, .292), (.15, .289), (.28, .280), (.408, .264)][::-1] if t.lod == 0 else [(.408, .264), (0, .285)], GLASS, 28, axis="x", caps=False, smooth=80)
        if t.lod == 0:                                          # ring that holds the glass, with its screws
            t.turn([(.412, .283), (.408, .290), (.388, .290), (.384, .284), (.384, .272)], STEEL, 44, axis="x", caps=False, smooth=35)
            for i in range(16):
                a = (i + .5) * math.pi / 8
                with t.on((.290, .398 * math.cos(a), .398 * math.sin(a)), (0, -math.sin(a), math.cos(a)), (0, -math.cos(a), -math.sin(a))):
                    t.turn([(.0085, 0), (.0075, .004), (0, .005)], DARK, 8, caps=False, smooth=30)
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
        if t.lod < 2:                                           # lid of the lamp at the back with its type plate
            t.turn([(.150, -.345), (.150, -.372), (.142, -.380), (.0, -.380)], OLIVE.dark(.85), 28, axis="x", caps=False, smooth=30)
            with t.on((-.380, 0, 0), (0, -1, 0), (0, 0, 1)):
                t.plate(rect(-.100, .100, -.050, .050, .008, 1), .003, STEEL, e=.001)
                t.decal("f_typ", (0, 0, .003), (1, 0, 0), (0, 1, 0), .19, lift=.001)
                t.bolts([(a * .090, b * .040) for a in (-1, 1) for b in (-1, 1)], .005, h=.005)
                t.bolts([(.125 * math.cos(a), .125 * math.sin(a)) for a in (i * math.pi / 4 + .39 for i in range(8))], .010, h=.008)
        for k in range(8) if t.lod == 0 else ():                # cooling slots under little hoods, sheets lapped and riveted between them
            a = (k + .5) * math.pi / 4
            c, q = math.cos(a), math.sin(a)
            with t.on((-.17, .40 * c, .40 * q), (0, q, -c), (-.10, -.10 * c, -.10 * q)):
                for i in range(4):
                    y = .034 + i * .025
                    g = .060 - .010 * i
                    t.poly([(-g, y - .003, .001), (g, y - .003, .001), (g, y + .012, .001), (-g, y + .012, .001)], BLACKP.but(shade=.3))
                    t.loft([[(x, y - .003, 0), (x * .94, y + .010, .013), (x * .94, y + .013, .011), (x, y + .001, 0)] for x in (-g, g)], OLIVE, smooth=0)
        for k in range(8) if t.lod < 2 else ():
            a = k * math.pi / 4
            c, q = math.cos(a), math.sin(a)
            with t.on((-.17, .40 * c, .40 * q), (0, q, -c), (-.10, -.10 * c, -.10 * q)):
                t.box(-.017, .017, .002, .141, -.002, .0035, OLIVE.dark(.88), e=.002)
                t.bolts([(0, .020 + .034 * i) for i in range(4)], .0065, h=.0075)
        if t.lod == 0:
            t.turn([(.402, -.176), (.407, -.170), (.420, -.118), (.416, -.112)], OLIVE.dark(.88), 44, axis="x", caps=False, smooth=30)
            for i in range(28):
                a = i * math.pi / 14
                with t.on((-.143, .4135 * math.cos(a), .4135 * math.sin(a)), (1, 0, 0), (0, -math.sin(a), math.cos(a))):
                    t.turn([(.0065, 0), (.004, .004)], STEEL, 5, smooth=0)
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
