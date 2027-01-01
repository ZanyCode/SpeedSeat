"""Defences, guard posts and the training ground: things that fill the open ground, many of them in rows."""
import math
import random

from kit import (BLACKP, BURLAP, CANVAS, DARK, EARTH, GLASS, GREY, LAMP, LAMPR, OLIVE, PLY, RED, RUBBER, RUST, S, STEEL, TREAD, V, WHITE, WOOD, WOODP, YELLOW, area2, model,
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
REDW, WHITEW = S("paint", (.40, .045, .03), wear=.3), S("paint", (.62, .60, .53), wear=.3)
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
                u0, u1, e = U[i] * L * k + sd, U[i + 1] * L * k + sd, s
                if tread:
                    nz = (t.m.to_3x3() @ V((0, math.cos(2 * math.pi * (j + .5) / m), math.sin(2 * math.pi * (j + .5) / m)))).z
                    e = s.but(shade=min(1, s.shade * (.80 + .34 * max(0, nz) ** 2)))
                t.poly([A[j], A[p], B[p], B[j]], e, uv=[(u0, j * per), (u0, (j + 1) * per), (u1, (j + 1) * per), (u1, j * per)], smooth=60)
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


def plank(t, x0, x1, y0, y1, z0, z1, e=.007, **k):
    """board of weathered wood, no two of the same shade"""
    st = t.rnd.choice((TIMBER, TIMBER, TIMBER2, WOOD))
    t.box(x0, x1, y0, y1, z0, z1, st.but(shade=t.rnd.uniform(.72, 1)), e=e, skip=under(t) if z1 - z0 < .08 else "", **k)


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
        t.tube([((-.5 + i / (n * 10)) * w, q * math.cos(i * math.pi / 5), q * math.sin(i * math.pi / 5)) for i in range(n * 10 + 1)], max(.0125, d), ROPE, 4)


def cross(t, p, d, r, q, e, s, k=2):
    """rope holding two crossing bars together, pulled tight round both, k turns on each diagonal; bar = middle, direction, radius"""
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
            o = (i - (k - 1) / 2) * .026
            P = []                                              # both bars cut by the plane of the rope, and the line round the two
            for x, h, m, mid in ((d, -g, r, p), (e, g, s, q)):
                f = max(.25, abs(x.dot(v)))
                along = (mid - c).dot(w) + (o - (mid - c).dot(v)) * x.dot(w) / x.dot(v) if abs(x.dot(v)) > .1 else 0
                P += [(along + (m * 1.03 + .008) / f * math.cos(a * math.pi / 5), h + (m * 1.03 + .008) * math.sin(a * math.pi / 5)) for a in range(10)]
            P.sort()
            H = []
            for S_ in (P, P[::-1]):
                L = []
                for z in S_:
                    while len(L) > 1 and (L[-1][0] - L[-2][0]) * (z[1] - L[-2][1]) - (L[-1][1] - L[-2][1]) * (z[0] - L[-2][0]) <= 0:
                        L.pop()
                    L.append(z)
                H += L[:-1]
            t.tube([c + v * o + w * a + n * b for a, b in H], .0135, ROPE, 4, closed=True)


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
                    q *= 1 + .075 * abs(u) ** 1.5 * math.sin(a * 5 + ph) + .03 * math.sin(7 * u + 2 * a + ph)
                ring.append((u * L / 2 + .02 * math.sin(ph + c * 2) * abs(u), q * c * W / 2 * w, H * (.36 + .14 * f) + q * s * H / 2 * f - .022 * math.cos(u * 2.2 + ph * .2) * (s > 0)))
            R.append(ring)
        t.loft(R, st, smooth=80)
        if fine:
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


def _dip(sd):
    """how far the edge of the cloth hangs through between its corners"""
    return .022 + .018 * math.sin(sd * 2.3)


def _basket_side(t, p, q, z0, z1, sd, spill=None):
    """cloth between two corners (outside on the right of p -> q), pressed through the wire mesh in cushions; its top edge is turned over the wire.
    spill = (u, width, length as share of the height): soil that ran over the edge"""
    p, q = V((*p, 0)), V((*q, 0))
    d = (q - p).normalized()
    n, W, H = V((d.y, -d.x, 0)), (q - p).length, z1 - z0
    N, M = 5, max(4, round(H / .235))                           # cells of the mesh
    dip = _dip(sd) if t.lod < 2 else 0
    at = lambda u, v, o=0: p.lerp(q, u) + V((0, 0, z0 + H * v - dip * math.sin(math.pi * u) * v ** 3)) + n * (_bulge(u, v, sd) + o)      # noqa: E731
    tint = .93 + .14 * ((sd * .37) % 1)
    st = lambda u, v: GEO.but(shade=min(1, tint * (.60 if v < .10 else .80 if v < .20 else .93 if v < .5 else 1)))      # noqa: E731   damp below
    skin(t, lambda u, v: at(u, v, .016 * abs(math.sin(math.pi * N * u) * math.sin(math.pi * M * v)) ** .6 if t.lod == 0 else 0), 2 * N, 2 * M, st, W, H)
    if t.lod == 2:
        return

    def strip(P, s):                                            # a wire, flat on the cloth
        for A, B in zip(P[:-1], P[1:]):
            m = n * .007
            t.poly([A - s + m, B - s + m, B + s + m, A + s + m], WIRE, smooth=0)
    t.begin()
    k = 2 if t.lod == 0 else 1
    for j in range(1, M):
        strip([at(i / N / k, j / M, .004) for i in range(N * k + 1)], V((0, 0, .0045)))
    for i in range(1, N):
        strip([at(i / N, j / M / k, .004) for j in range(M * k + 1)][::-1], d * .0045)
    t.end()
    if t.lod == 0:                                              # ends of the wires look out above
        for i in range(1, N):
            a = at(i / N, .97, .012)
            t.tube([a, a + V((0, 0, .075 + .02 * math.sin(i * 5 + sd))) + d * .01 * math.sin(i * 3 + sd) - n * .012], .0045, WIRE, 3)

    def hem(u, v):                                              # from its ragged edge outside over the top wire to the soil
        k = min(1, 5 * u, 5 * (1 - u))
        i = min(3, int(v * 4 + 1e-6))
        f = v * 4 - i
        drop = .055 + .016 * math.sin(u * 8 + sd * 3) + .007 * math.sin(u * 21 + sd)
        L = [at(u, 1 - drop / H, .006 + .014 * k), at(u, 1, .006 + .016 * k), at(u, 1, -.008) + V((0, 0, .016)), at(u, 1, -.03), at(u, 1, -.034) - V((0, 0, .06))]
        return L[i].lerp(L[i + 1], f) if i < 4 else L[4]
    t.grid(hem, 10, 4, GEO.but(shade=.86), smooth=75)
    if spill:
        c, w, L = spill

        def run(u, v):                                          # thin at its sides, where it sinks into the cloth, and at its end
            k = math.sin(math.pi * u) ** .8
            y = v / .82
            o = .046 * k * min(1, .25 + 1.6 * y) + .007 * math.sin(u * 13 + v * 19) - .014
            x = c + ((u - .5) * w * (.35 + .65 * min(1, y) ** .8) + .025 * math.sin(v * 8 + sd) * (1 - v)) / W
            if y <= 1:
                return at(x, 1 - L * (1 - y) * (.72 + .28 * k), o)
            return at(x, 1, o - (v - .82) * 1.3) + V((0, 0, .030 * k))
        t.grid(run, 8, 11, EARTH, smooth=80)


def _spring(t, x, y, z0, z1, coil=True):
    """joint of two panels: bar in a spiral of wire"""
    if t.lod == 2:
        return
    t.rod((x, y, z0), (x, y, z1 + .04), .010, WIRE, 4)
    if coil and t.lod == 0:
        n = round((z1 - z0) / .12) * 5
        t.tube([(x + .019 * math.cos(k * 1.2566), y + .019 * math.sin(k * 1.2566), z0 + (z1 - z0) * k / n) for k in range(n + 1)], .0045, WIRE, 3)


def _basket_row(t, x0, n, z0, h, w, sd, ends=(True, True), spill=()):
    """n baskets of 1 m along x from x0, w deep, filled. spill: {(number, side of y): (place, width, length)}"""
    z1, W, spill = z0 + h, w / 2, dict(spill)
    for i in range(n):
        a, b = x0 + i, x0 + i + 1
        _basket_side(t, (a, -W), (b, -W), z0, z1, sd + i, spill.get((i, -1)))
        if spill.get((i, 1)) is not False:                      # False: another row stands there
            _basket_side(t, (b, W), (a, W), z0, z1, sd + i + 7, spill.get((i, 1)))
    if ends[0]:
        _basket_side(t, (x0, W), (x0, -W), z0, z1, sd + 20)
    if ends[1]:
        _basket_side(t, (x0 + n, -W), (x0 + n, W), z0, z1, sd + 21)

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
        if y > 0 and spill.get((i, 1)) is False:                # goes on into the other row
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


@model(3.0)
def basket_wall(t):
    """row of earth-filled wire baskets, 3 m long (x) and 1.1 m deep, 1.4 m high; pieces continue at x = +-1.5, corner: basket_corner"""
    _basket_row(t, -1.5, 3, -.02, 1.42, 1.06, 1, spill={(0, -1): (.72, .42, .50), (2, 1): (.5, .60, .68)})
    heap(t, -.75, -.72, .50, .30, .17)
    heap(t, 1.0, .74, .62, .36, .24)
    weed(t, .45, -.20, 1.44, 8, .30)
    weed(t, -1.0, .25, 1.45, 6, .22, STRAW)
    weed(t, -1.35, -.62, 0, 8, .24, STRAW)
    t.solid([(x, y, z) for x in (-1.5, 1.5) for y in (-.58, .58) for z in (0, 1.45)])


@model(3.0)
def basket_wall_b(t):
    """high row of baskets, 3 m long: a second row on two thirds of the depth, 2.2 m high; continues at x = +-1.5"""
    _basket_row(t, -1.5, 3, -.02, 1.22, 1.30, 3, spill={(0, 1): (.42, .55, .62)})
    _basket_row(t, -1.5, 3, 1.15, 1.05, .80, 9, spill={(2, -1): (.45, .50, .70)})
    heap(t, .95, -.50, .34, .15, .13, z=1.17)
    heap(t, -.9, .82, .6, .34, .22)
    weed(t, .2, .55, 1.20, 8, .3)
    weed(t, -.3, 0, 2.28, 8, .28)
    weed(t, 1.3, -.72, 0, 8, .26, STRAW)
    t.solid([(x, y, z) for x in (-1.5, 1.5) for y in (-.7, .7) for z in (0, 1.25)])
    t.solid([(x, y, z) for x in (-1.5, 1.5) for y in (-.45, .45) for z in (1.2, 2.25)])


@model(2.6)
def basket_corner(t):
    """corner of the basket wall: its rows continue at x = 1.5 (along x) and at y = 1.5 (along y), 1.4 m high"""
    _basket_row(t, -.53, 2, -.02, 1.42, 1.06, 5, ends=(True, True), spill={(0, 1): False, (1, 1): (.42, .50, .55)})
    with t.at(0, .53, 0, yaw=90):
        _basket_row(t, 0, 1, -.02, 1.42, 1.06, 12, ends=(False, True))
    heap(t, 1.05, .78, .42, .36, .20)
    heap(t, -.60, -.66, .55, .40, .16)
    bucket(t, .78, 1.10, 0, fill=EARTH)
    shovel(t, (.72, 1.38, .01), (.57, 1.12, 1.12))
    weed(t, -.1, .1, 1.47, 9, .30)
    t.solid([(x, y, z) for x in (-.55, 1.5) for y in (-.57, .57) for z in (0, 1.45)])
    t.solid([(x, y, z) for x in (-.57, .57) for y in (.5, 1.55) for z in (0, 1.45)])


# ------------------------------------------------------------ concrete and steel
def _chip(x, chips, w=.07):
    return max([max(0, 1 - abs(x - c) / w) * k for c, k in chips] or [0])


@model(2.1)
def barrier_block(t):
    """concrete road barrier, 2 m long (x), 0.81 m high, set end to end with tongue and groove"""
    notch = ((-.68, -.34), (.34, .68))
    chips = ((-.62, .075), (.21, .05), (.93, .11))
    X = [(-1.0, .012), (-.985, 0)] + [(x + o, 0) for q in notch for x in q for o in (-.001, .001)] + [(c + o, 0) for c, _ in chips for o in (-.06, -.01, .045)] + [(.985, 0), (1.0, .012)]
    R = []
    if t.lod:
        chips, X = (), [(-1.0, 0), (1.0, 0)] + ([(x + o, 0) for q in notch for x in q for o in (-.001, .001)] if t.lod == 1 else [])
    for x, i in sorted(X):
        b = .095 if any(a < x < c for a, c in notch) else 0
        c, d = _chip(x, chips), _chip(x, ((-.95, .06), (.5, .035), (-.15, .04)) if t.lod == 0 else ())
        R.append([(x, y * (1 - i * 3), z) for y, z in ((-.30 + d, b), (.30, b), (.30, .11), (.14, .33), (.088, .775), (.062 - c * .3, .81 - c), (-.062, .81 - c * .45), (-.088, .775 - c * .2), (-.14, .33), (-.30 + d * .7, .11))])
    low = [[p if k in (0, 1, 2, 9) else (p[0], p[1] + ((r[2][1] if k == 3 else r[9][1]) - p[1]) * .62, r[2][2] + .22 * .38) for k, p in enumerate(r) if k in (0, 1, 2, 3, 8, 9)] for r in R]
    t.loft(low, OLDCONC.but(shade=.72), smooth=28)              # damp and dusty foot
    t.loft([[(*r[3][:2], .33), *r[4:8], (*r[8][:2], .33), (r[8][0], low[i][4][1], low[i][4][2]), (r[3][0], low[i][3][1], low[i][3][2])] for i, r in enumerate(R)], OLDCONC, smooth=28)
    t.prism([(.99, .12), (1.03, .15), (1.03, .52), (.99, .55)], -.03, .03, OLDCONC, e=.008)
    with t.on((-1.002, 0, 0), (0, -1, 0), (0, 0, 1)):
        t.plate(rect(-.04, .04, .10, .58), .003, OLDCONC.but(shade=.3), e=0)
    bare, r = OLDCONC.but(shade=.9), t.rnd
    for s in t.sides():
        if t.lod:
            t.decal("stripes_rw", (0, .1135, .555), (-1, 0, 0), (0, -.052, .442), 1.86, .34)
            continue
        with t.on((0, .1138, .555), (-1, 0, 0), (0, -.052, .442)):      # painted by hand: no edge is straight, and lorries have been here
            w, N = .148, 12
            lo, hi = ([(-.89 + j * w / 3, k * .165 + r.uniform(-.008, .008)) for j in range(3 * N + 1)] for k in (-1, 1))
            for i in range(N):
                t.poly([(x - .07, y, .0015) for x, y in lo[3 * i:3 * i + 4]] + [(x + .07, y, .0015) for x, y in hi[3 * i:3 * i + 4][::-1]], (REDW, WHITEW)[i % 2])
            for i in range(34):                                 # bare concrete, most of it along the edges and at the ends
                e = i % 4
                x, y = (r.uniform(-.9, .88), (.16, -.16, -.13, r.uniform(-.14, .14))[e]) if i < 26 else (r.choice((-.93, .90)) + r.uniform(-.05, .05), r.uniform(-.15, .15))
                a, b = r.uniform(.012, .05) * (1.6 if i > 25 else 1), r.uniform(.007, .020)
                t.poly([(x + a * q * math.cos(k * .6283) + .3 * b * math.sin(k * .6283), y + b * q * math.sin(k * .6283), .003) for k, q in ((k, r.uniform(.55, 1.15)) for k in range(10))], bare)

        for x in (-.52, .52):
            t.decal("m_nass", (x, .104, .635), (-1, 0, 0), (0, -.052, .442), .24, .26, lift=.008)
    for x in (-.52, .52):
        t.tube([(x - .065, 0, .79), (x - .06, 0, .86), (x + .06, 0, .865), (x + .065, 0, .79)], .010, RUST, 7, bend=.03)
    for y, a in ((-.01, .10), (.035, .07)):                     # reinforcement in the broken corner
        t.tube([(.88, y, .715), (.96, y, .72), (1.0 + a * .4, y + .01, .74 + a * .3)], .007, RUST, 5)
    weed(t, .2, .31, 0, 7, .17, STRAW)
    weed(t, -.9, -.30, 0, 6, .14)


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


def _tooth(t, x, y, w, h, yaw=0, tilt=0, st=OLDCONC, sd=0, chips=4, top=None):
    """truncated pyramid, cast in two steps, damp at its foot, edges broken; top: other surface above the step"""
    Z = ((0, 1), (.20, 1), (.222, .90), (.36, .81), (.50, .715), (.64, .62), (.78, .53), (.88, .46), (.965, .405), (1, .36))
    few = (range(10), (0, 1, 2, 8, 9), (0, 1, 9))[t.lod]
    with t.at(x, y, -.05, yaw=yaw, pitch=tilt, roll=tilt * .4):
        def point(i, c, j):                                     # ring, corner, place along the side to the next corner
            z, k = Z[i]
            a = w / 2 * k
            m = .045 * (1 if i < 8 else .8)
            s = ((-1, -1), (1, -1), (1, 1), (-1, 1))
            (p, q), (p1, q1) = s[c], s[(c + 1) % 4]
            f = (m / (2 * a), .36, .64, 1 - m / (2 * a))[j]
            P = V(((p + (p1 - p) * f) * a, (q + (q1 - q) * f) * a, z * h))
            if t.lod == 0:
                P += V((math.sin(c * 7 + j * 2.7 + i * 1.3 + sd), math.cos(c * 5 + j * 1.9 + i * 2.1 + sd), 0)) * .006
                e = c if j < 2 else (c + 1) % 4                 # the edge next to the point
                for n in range(chips):
                    i0, c0 = (1, 4, 8, 7, 1, 6)[n], int(sd * 2.7 + n * 2.9) % 4
                    if i0 == i and c0 == e:
                        b = (.07, .05, .085, .03, .05, .04)[n] * (1 if j in (0, 3) else .25)
                        P += V((-s[e][0] * b, -s[e][1] * b, -b * .55 if i > 7 or i == 1 else 0))
            return P
        R = [[point(i, c, j) for c in range(4) for j in ((0, 1, 2, 3) if t.lod == 0 else (0, 3) if t.lod == 1 else (0,))] for i in few]
        cut = 2 if t.lod < 2 else 1                             # rings up to the step
        t.loft(R[:cut + 1], (st if top is None else OLDCONC).but(shade=.66), smooth=32, caps=(True, False))
        t.loft(R[cut:], top or st, smooth=32, caps=(False, True))
        t.tube([(-.07, .02, h - .02), (-.06, .02, h + .07), (.06, 0, h + .08), (.07, 0, h - .02)], .012, RUST, 7, bend=.04)
        if t.lod == 0 and top is None:                          # rust that ran from the eye
            for a in (0, 90, 180, 270):
                with t.at(yaw=a):
                    t.decal("m_nass", (w * .245, .05, h * .78), (0, 1, 0), (-.30 * w / h, 0, .5), .24, h * .36, lift=.016)

        t.solid([p for r in (R[0], R[1], R[-1]) for p in r])


@model(3.9)
def dragon_teeth(t):
    """group of three concrete teeth against vehicles, 3.8 m along x, for rows with 1.3 m between the teeth"""
    t.fix = False                                               # closed bodies; second skins would show through the broken edges
    _tooth(t, -1.30, .10, 1.10, .98, 4, -4, sd=1, chips=6)
    _tooth(t, .02, -.14, 1.06, 1.10, -9, 2, OLDCONC.but(shade=.88), sd=2.3, chips=3)
    with t.at(0, 0, -.13):
        _tooth(t, 1.34, .08, 1.12, .94, 16, 14, sd=4.1, chips=5)
    heap(t, -1.3, .1, .80, .76, .13)
    heap(t, 0, -.14, .76, .74, .10)
    heap(t, 1.45, .08, .86, .80, .26)
    for a in range(7 if t.lod == 0 else 0):                     # what broke off
        x, y, q = -.72 + .22 * math.cos(a * 2.3) + .05 * a, .72 + .15 * math.sin(a * 2.3), .03 + .013 * (a % 4)
        t.loft([[(x + q * k * math.cos(f + a) * (1 + .3 * math.sin(f * 2 + a)), y + q * k * math.sin(f + a), z * q) for f in (i * 1.2566 for i in range(5))] for z, k in ((-.1, .9), (.5, 1), (1.1, .6))], OLDCONC, smooth=0)
    for x, y in ((-.68, .48), (.62, -.60), (1.95, -.3), (-1.95, -.25)):
        weed(t, x, y, 0, 8, .30, STRAW if x < 0 else LEAF)
    t.decal("n1", (-1.33, -.318, .53), (1, .07, 0), (0, .36, .93), .24, lift=.02)


@model(3.9)
def dragon_teeth_b(t):
    """the same group at the dentist: one tooth has a gold crown, and the brush stands ready"""
    t.fix = False                                               # as in dragon_teeth
    _tooth(t, -1.30, .10, 1.10, .98, 4, 0, sd=1, chips=2)
    _tooth(t, .02, -.14, 1.06, 1.06, -7, 3, OLDCONC.but(shade=.88), sd=2.3, chips=5)
    _tooth(t, 1.34, .05, 1.08, .94, 11, 0, sd=4.1, chips=1, top=GOLD)
    heap(t, -1.3, .1, .78, .74, .10)
    heap(t, 0, -.14, .74, .72, .09)
    heap(t, 1.34, .05, .78, .76, .10)
    for s in (-1, 1) if t.lod < 2 else ():                      # a smile, painted with a broad brush
        with t.on((-1.30 + s * .025, .10 - s * .362, .54), (s, .07 * s, 0), (0, s * .335, .94)):
            ink = BLACKP.but(wear=.0)
            for k in (-1, 1):
                t.poly([(k * .085 + .034 * math.cos(a), .085 + .062 * math.sin(a), .010) for a in (i * .5236 for i in range(12))], ink)
            A = [math.radians(198 + 144 * i / 12) for i in range(13)]
            for i in range(12):
                w = [.020 * math.sin(math.pi * (j + .7) / 13.4) ** .5 for j in (i, i + 1)]
                t.poly([((.185 + f * w[j]) * math.cos(A[i + j]), .035 + (.175 + f * w[j]) * math.sin(A[i + j]), .010) for f, j in ((1, 0), (1, 1), (-1, 1), (-1, 0))], ink)
    # brush of 1.9 m, leaning on the middle tooth
    a, b = V((.56, 1.00, .03)), V((.16, -.02, 1.52))
    red, n = S("plastic", (.62, .035, .03), wear=0), (16, 6, 3)[t.lod]
    with t.on(a, b - a, (1, .3, 0)):
        def width(x):                                           # grip, neck, head
            return (.062 + .020 * math.sin(min(1, x / .95) * math.pi) if x < .95 else .034 + .028 * max(0, 1 - (x - .95) / .14) ** 2 if x < 1.25 else .034 + .052 * min(1, (x - 1.25) / .12) ** .7)
        R = []
        for i in range(n + 1):
            x = 1.90 * i / n
            w, h = width(x), .038 - .016 * min(1, max(0, (x - .8) / .4))
            k = .55 if i in (0, n) and t.lod == 0 else 1
            R.append([(x, w * k * math.copysign(abs(math.cos(f)) ** .7, math.cos(f)), h * k * math.copysign(abs(math.sin(f)) ** .7, math.sin(f)) + .05 * math.sin(x / 1.9 * 5)) for f in (2 * math.pi * (j + .5) / (12, 6, 4)[t.lod] for j in range((12, 6, 4)[t.lod]))])
        t.loft(R, red, smooth=60)
        z = lambda x: .05 * math.sin(x / 1.9 * 5)      # noqa: E731
        for s in (-1, 1):
            t.decal("general", (.48, 0, z(.48) + s * .04), (1, 0, 0), (0, s, 0), .62, .105, bend=True, lift=.006)
        white, blue = S("plaster", (.74, .76, .74), wear=0), S("plaster", (.10, .30, .55), wear=0)
        if t.lod:
            t.box(1.38, 1.86, -.075, .075, -.25, -.06, white)
        for i in range(9) if t.lod == 0 else ():
            for j in range(4):
                x, y = 1.385 + .055 * i, (j - 1.5) * .038
                t.rod((x, y, z(x) - .01), (x + .006 * math.sin(i * 5 + j), y * 1.12, z(x) - .175 - .014 * (i % 2) - .012 * (j in (0, 3))), .022, blue if j in (1, 2) and 1 < i < 7 else white, 8, r2=.029, smooth=70)


@model(3.6)
def dragon_teeth_c(t):
    """three cast four-legged breakwater blocks, 1.5 m, for the shore"""
    D = [V(d).normalized() for d in ((0, 0, 1), (.943, 0, -.333), (-.471, .816, -.333), (-.471, -.816, -.333))]
    n, prof = (24, 12, 6)[t.lod], ((.18, .30, .42, .58, .76, .797) if t.lod == 0 else (.42, .78) if t.lod == 1 else (.79,))

    def tetra(x, y, z, yaw, pitch, roll, s=1.0, dark=1.0):
        with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll, scale=s):
            for d in D:
                o = [e for e in D if e is not d]
                u = (o[0] - d * o[0].dot(d)).normalized()       # the same angles for all legs, so that their seams fit
                w = d.cross(u)
                t.begin()
                rows = []
                for j in range(n):
                    e = u * math.cos(2 * math.pi * j / n) + w * math.sin(2 * math.pi * j / n)
                    base = lambda q: .262 - .078 * q - (.022 if q > .79 else 0)      # noqa: E731
                    lo, hi = .0, .5
                    for _ in range(24):                         # where the leg meets its neighbours
                        q = (lo + hi) / 2
                        p = d * q + e * (base(q) + .05)
                        lo, hi = (lo, q) if all((d - f).dot(p) > 0 for f in o) else (q, hi)
                    R = [(hi, base(hi) + .05)] + [(max(q, hi + .02 * (i + 1)), 0) for i, q in enumerate(prof)]
                    R = [(q, base(q) + .05 * math.exp(-((q - hi) / .085))) for q, _ in R]
                    rows.append([d * q + e * r for q, r in R])
                for i in range(len(prof)):
                    for j in range(n):
                        q = [rows[j][i], rows[(j + 1) % n][i], rows[(j + 1) % n][i + 1], rows[j][i + 1]]
                        h = min((t.m @ p).z for p in q)
                        g = OLDCONC.but(shade=dark * (.60 if h < .10 else .76 if h < .24 else 1))
                        v = [(j / n, q[0].dot(d)), ((j + 1) / n, q[1].dot(d)), ((j + 1) / n, q[2].dot(d)), (j / n, q[3].dot(d))]
                        t.poly(q, g, uv=[(a + s, b / 1.5 + s * 3) for a, b in v], smooth=75)
                t.poly([r[-1] for r in rows], OLDCONC.but(shade=dark * .9))
                t.end()

                t.solid([r[i] for r in rows[::max(1, n // 6)] for i in (0, -1)])
    tetra(-.95, 0, .245, 20, 0, 0)
    tetra(.95, .15, .22, 75, 3, 0, dark=.9)
    tetra(.05, .05, .96, 50, 180, 12, .95)
    for x, y, r in ((-.95, 0, .95), (.95, .15, .95)):
        heap(t, x, y, r * .55, r * .5, .09)
    weed(t, -.1, -.75, 0, 9, .3, STRAW)
    weed(t, .15, .8, 0, 8, .26)


# ------------------------------------------------------------ wire
def _picket(t, x, y, h=1.25, lean=(0, 0)):
    """screw picket: bar with eyes for the wire"""
    q = lambda z: (x + lean[0] * z / h, y + lean[1] * z / h, z)      # noqa: E731
    t.rod((x, y, -.03), q(h), .013, RUST, 6)
    for z in (h * .36, h * .68, h - .05) if t.lod == 0 else ():
        p = q(z)
        t.tube([(p[0] + .030 * math.cos(a), p[1] + .012 * a / 6.3, p[2] + .030 * math.sin(a)) for a in (i * math.pi / 3 for i in range(7))], .007, RUST, 3)


def _coil(t, x0, x1, y, z, r, turns, n=20, st=ZINC, sag=.04, barb=3, pack=1.0):
    """roll of barbed wire pulled apart: round turns of unequal size that lean and bunch; begins and ends at its lowest point.
    barb: every so many points; pack > 1: the turns lie closer together towards x1"""
    turns, n = ((turns, n), (max(3, round(turns * .6)), 10), (max(2, round(turns * .36)), 6))[t.lod]
    ph, P = t.rnd.uniform(0, 6), []
    w = (x1 - x0) / turns
    for i in range(turns * n + 1):
        u = i / (turns * n)
        e = min(1, 6 * u, 6 * (1 - u))                          # the ends fit to the next piece
        a = -math.pi / 2 + 2 * math.pi * turns * u
        k = 1 + e * (.045 * math.sin(u * turns * 2.1 + ph) + .03 * math.sin(u * turns * 5.3 + ph))
        px = x0 + (x1 - x0) * (1 - (1 - u) ** pack)
        px += e * w * (.55 * math.sin(a + 1.6 + math.sin(u * 9 + ph)) + .5 * math.sin(u * turns * 1.9 + ph))
        P.append((px, y + r * k * 1.03 * math.cos(a) + .03 * e * math.sin(u * 17 + ph), max(.004, z + r * .97 * k * (1 + math.sin(a)) - sag * e * (1 + math.sin(a)) * math.sin(u * 11 + ph) ** 2)))
    strand(t, P, (.0048, .007, .012)[t.lod], st)
    if t.lod == 0 and barb:
        t.begin()
        for i in range(1, len(P) - 1, barb):
            barbs(t, V(P[i]), (V(P[i + 1]) - V(P[i])).normalized(), st, .030)
        t.end()
    return lambda *q: min(P, key=lambda p: math.dist(p, q))     # nearest point of the coil, to tie something to it


@model(4.0)
def wire_coil(t):
    """barbed wire obstacle: one coil of 0.95 m on screw pickets, 4 m along x; pieces continue at x = +-2, end: wire_end"""
    near = _coil(t, -2, 2, 0, .0, .47, 12, 21, barb=6)
    for x in (-1.0, 1.0):
        _picket(t, x, 0, 1.18, (.05 * x, .03))
    for z, e in ((.42, .06), (.80, .50), (1.12, .90)):          # from picket to picket, then down to the coil, wound round it
        for s in (-1, 1):
            strand(t, hang((s * 1.03, .02, z), near(s * 1.75, (.0, .40, 0)[int(z * 2.6) % 3], e), .025, 3), .0048, RWIRE)
        barbed(t, hang((-1.03, .02, z), (1.03, .02, z), .035, 5), .42)


@model(1.6)
def wire_end(t):
    """end of a wire_coil row, 1.2 m: the coil is pushed together and tied to a picket with a warning sign; the row goes on at x = -0.6 (yaw 180 for the other end)"""
    near = _coil(t, -.6, .30, 0, 0, .47, 7, 22, pack=1.7)
    _picket(t, .33, 0, 1.24, (.03, 0))
    for z, e in ((.45, .06), (.84, .93)):
        barbed(t, hang((.34, 0, z), near(-.34, 0, e), .02, 3), .22)
    for z, y in ((.90, .03), (.30, .0), (.06, .02)) if t.lod == 0 else ():      # tied to the picket with soft wire
        t.tube([(.33 + .028 * math.cos(a), y + .035 * math.sin(a), z + .004 * a) for a in (i * math.pi / 3 for i in range(13))], .004, RWIRE, 3)
    for s in (-1, 1):                                           # held by two wires below the sign
        strand(t, [(.345, 0, .47), (.90, s * .42, .09)], .0045, RWIRE)
        t.rod((.93, s * .44, -.05), (.875, s * .40, .15), .014, RUST, 6)
    sign(t, "warn_tri", .375, 0, 1.0, 0, .34, WHITEP, .014, 5)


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


def net(t, fn, nu, nv, r=.017, k=6):
    """climbing net on the surface fn(u, v): nu and nv ropes, a thick one round the border, knots where they cross"""
    r = r * (1, 1.15, 1.7)[t.lod]
    nu, nv, k = ((nu, nv, k), (nu // 2 + 1, nv // 2 + 1, k // 2), (nu // 4 + 1, nv // 4 + 1, 2))[t.lod]
    rope = ROPE.but(scale=.45)
    for m, far, g in ((nu, nv, lambda a, b: fn(a, b)), (nv, nu, lambda a, b: fn(b, a))):
        for i in range(m):
            t.tube([g(i / (m - 1), j / k) for j in range(k + 1)], r * (1.3 if i in (0, m - 1) else 1), rope.but(shade=t.rnd.uniform(.8, 1)), 6)
    for i in range(nu) if t.lod == 0 else ():
        for j in range(nv):
            u, v = i / (nu - 1), j / (nv - 1)
            # the ropes are straight between k points: the knot sits on them, not on the surface
            p = (_on_line(lambda q: fn(u, q), v, k) + _on_line(lambda q: fn(q, v), u, k)) / 2
            d = (V(fn(min(1, u + .05), min(1, v + .05))) - V(fn(max(0, u - .05), max(0, v - .05)))).normalized()
            q = r * 2.1
            t.rod(p - d * q * 1.3, p, 0, rope.but(shade=.85), 4, r2=q, caps=False, smooth=95)
            t.rod(p, p + d * q * 1.3, q, rope.but(shade=.85), 4, r2=0, caps=False, smooth=95)


def hang(a, b, sag, n=6):
    a, b = V(a), V(b)
    return [a.lerp(b, i / n) - V((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]


@model(4.4)
def climbing_wall(t):
    """obstacle 1: plank wall to climb with ropes, 4 m wide, 3 m high, climbed from +X; platform and ladder behind"""
    W, H = 2.0, 3.0
    for y in (-W + .12, 0, W - .12):
        post(t, -.09, y, H + .28, .085)
        log(t, (-1.75, y, 0), (-.14, y, 2.45), .065, .055, TIMBER2, 8)
    z = .10
    for a, b in ((.10, 1.28), (1.47, 2.94)) if t.lod == 2 else ():
        t.box(0, .045, -W, W, a, b, TIMBER)
    while z < H - .1 and t.lod < 2:                                           # boards, one is missing for the foot, one is new
        h = t.rnd.uniform(.17, .21)
        if not 1.28 < z < 1.42:
            a, b = t.rnd.uniform(-.05, .03), t.rnd.uniform(-.03, .05)
            if 2.1 < z < 2.3:
                plank(t, 0, .045, -W - a, -.32, z, z + h)
                t.box(0, .045, -.29, W + b, z, z + h, WOOD, e=.007)
            else:
                plank(t, 0, .045, -W - a, W + b, z, z + h)
            if t.lod == 0:
                with t.on((.045, 0, z + h / 2), (0, 1, 0), (0, 0, 1)):
                    t.bolts([(y, o) for y in (-W + .12, 0, W - .12) for o in (-.05, .05)], .008, DARK, 5)
        z += h + .012
    log(t, (.02, -W - .22, H + .06), (.02, W + .22, H + .04), .085, .075, TIMBER, 10)
    t.solid([(x, y, z) for x in (-.18, .08) for y in (-W, W) for z in (0, H + .14)])
    for i, y in enumerate((-1.25, .05, 1.3)):                   # climbing ropes with knots, their ends lie in a loose coil
        lash(t, (.02, y, H + .05), (0, 1, 0), .09, .09, 3)
        f = (1, -1, 1)[i]
        P = [(.115, y, H + .02), (.135, y + .01, 2.2), (.125, y - .015, 1.3), (.15, y + .02, .40), (.20, y + .03 * f, .10), (.30, y + .10 * f, .024)]
        P += [(.36 + (.20 - .007 * k) * math.sin(k * .9), y + f * (.32 - (.22 - .007 * k) * math.cos(k * .9)), .024 + .0045 * k) for k in range(1, 17 if t.lod == 0 else 7)]
        t.tube(P[:3] + smooth_line(P[3:], 2) if t.lod == 0 else P, .021, ROPE, 6)
        for k, z in enumerate((2.50, 1.90, 1.30, .72) if t.lod < 2 else ()):
            if t.lod:
                t.ball((.135, y, z), .045, ROPE, 6)
                continue
            with t.at(.133, y, z, yaw=k * 70 + i * 40, pitch=12):      # overhand knot
                t.tube([((.027 + .012 * math.cos(1.5 * a)) * math.cos(a), (.027 + .012 * math.cos(1.5 * a)) * math.sin(a), .030 * math.sin(1.5 * a)) for a in (4 * math.pi * j / 15 for j in range(15))], .019, ROPE, 4, closed=True)
    # platform behind, ladder down
    for y in (-W + .12, 0, W - .12):
        t.box(-.95, -.14, y - .11, y - .06, 1.52, 1.64, TIMBER2, e=.006)
    n = (4, 4, 1)[t.lod]
    for i in range(n):
        plank(t, -.96 + i * .8 / n, -.96 + (i + 1) * .8 / n - .012, -W, W, 1.64, 1.685)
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
    boot(t, .32, -1.55, 0, 200)


    weed(t, .15, .9, 0, 8, .22)


@model(5.0)
def rope_net(t):
    """obstacle 2: net over a frame of crossed logs, 4.4 m wide (y), 3.7 m high, climbed from +X over to -X"""
    H, W, B = 3.45, 2.2, 1.55
    pole = lambda s, y, z: V((s * (B - (B + .18) * z / (H + .32)), y + .075 * s, z))      # noqa: E731
    for y in (-W, W):
        for s in (-1, 1):
            log(t, pole(s, y, 0), pole(s, y, H + .32), .095, .08, rings=2, bow=.02)
            t.solid([(s * B + a, y + b, 0) for a in (-.1, .1) for b in (-.15, .15)] + [(a, y + b, H) for a in (-.1, .1) for b in (-.15, .15)])
        log(t, (-1.30, y - .17 * (1 if y > 0 else -1), .78), (1.30, y - .17 * (1 if y > 0 else -1), .78), .06, .055, TIMBER2)
        for s in (-1, 1):
            heap(t, s * B, y, .28, .28, .10)
            p = pole(s, y, .78)
            lash(t, p, (0, 0, 1), .125, .10, 3)
        if t.lod < 2:                                           # both poles and the top log bound together
            m = (8, 6)[t.lod]
            for c, rx, ry, e in ((3.30, .135, .185, .17), (3.50, .175, .195, .09)):
                n = (5, 2)[t.lod] if c < 3.4 else 2
                t.tube([(rx * math.cos(a) * (1 + .03 * math.sin(a * 1.3)), y + ry * math.sin(a), c + e * (a / (2 * math.pi * n) - .5)) for a in (2 * math.pi * i / m for i in range(n * m + 1))], (.016, .03)[t.lod], ROPE.but(scale=.45), 4)
    log(t, (0, -W - .42, H + .11), (0, W + .42, H + .13), .10, .09, TIMBER, 10, rings=2)
    for s in (-1, 1):
        t.rod((0, s * (W + .24), H + .12), (0, s * (W + .37), H + .12), .102, BAND, 10, caps=False)
        log(t, (s * (B + .02), -W - .2, .12), (s * (B + .02), W + .2, .12), .07, .065, TIMBER2)

        def fn(u, v):
            q = math.sin(math.pi * v) * (.11 + .15 * math.sin(math.pi * u) + .05 * math.sin(u * 15 + s) * math.sin(v * 8))
            return (s * (.11 + (B - .07) * (1 - v)) - s * q * .8, (-W + .20 + (2 * W - .40) * u) * (1 - .035 * math.sin(math.pi * v)) + .03 * math.sin(v * 9 + u * 11) * math.sin(math.pi * v),
                    .14 + H * v - q * .5 + .035 * math.sin(u * 13 + v * 9) * math.sin(math.pi * v))
        net(t, fn, 12, 10, .0165, 7)
        t.solid([(s * x + o, y, z) for x, z in ((B - .05, .1), (.05, H)) for y in (-W, W) for o in (-.03, .03)])
        if t.lod == 0:
            for i in range(12):                                 # hung over the top log and tied to the lower one
                p = fn(i / 11, 1)
                t.tube([(p[0], p[1], p[2]), (s * .112, p[1], H + .13), (0, p[1], H + .232), (-s * .05, p[1] + .02, H + .215)], .0165, ROPE.but(scale=.45), 5)
                if i % 2 == 0:
                    p = fn(i / 11, 0)
                    t.tube([(s * (B + .02) + .085 * math.cos(a), p[1] + .008 * a, .12 + .085 * math.sin(a)) for a in (k * math.pi / 3 for k in range(8))], .011, ROPE, 3)
            for g in (-1, 1):                                   # loops round the poles at its edges
                for j in range(1, 9):
                    e = V(fn(.5 + .5 * g, j / 9))
                    c = pole(s, g * W, e.z)
                    d, o = (pole(s, g * W, 2) - pole(s, g * W, 1)).normalized(), V((0, 1, 0))
                    w = d.cross(o)
                    t.tube([e, c + w * s * .095 - o * g * .04], .012, ROPE, 3, caps=False)
                    t.tube([c + o * math.cos(k) * .100 + w * math.sin(k) * .100 + d * .003 * k for k in (i * math.pi / 4 for i in range(11))], .012, ROPE, 3)
    sign(t, "n2", 1.13, W + .09, 1.18, 0, .30, YELLOW)


def _halflog(t, x, y0, y1, z, r):
    """split trunk as a step along y, its flat side up at height z"""
    n = (8, 5)[min(1, t.lod)]
    ring = lambda y, k=1: [(x + r * k * math.cos(a), y, z + r * .72 * k * math.sin(a)) for a in (-math.pi * i / n for i in range(n + 1))]      # noqa: E731
    Y = (y0, y0 + .2, (y0 + y1) / 2, y1 - .2, y1)
    bark, k = TRUNK.but(shade=.62), 1 / .8
    t.begin()
    for a, b in zip(Y[:-1], Y[1:]):
        A, B = ring(a), ring(b)
        for i in range(n):
            t.poly([A[i], B[i], B[i + 1], A[i + 1]][::-1], bark, uv=[(a * k, i * .06), (b * k, i * .06), (b * k, i * .06 + .06), (a * k, i * .06 + .06)][::-1], smooth=60)
        t.poly([A[n], B[n], B[0], A[0]][::-1], WOOD.but(shade=.80 if a in (Y[0], Y[3]) else .97), grain=(0, 1, 0), smooth=0)
    t._end(ring(y0), WOOD)
    t._end(ring(y1)[::-1], WOOD)
    t.end()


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
                lash(t, (x, s * .62, 1.47), (0, 0, 1), .092, .07, 3)
            heap(t, x, s * .62, .24, .24, .10, nv=2)
            cross(t, (x, s * .62, R(x) + .01), (0, 0, 1), .080, (x, s * .495, R(x)), (1, 0, -.2 * (1 if x > 0 else -1 if x < 0 else 0)), .062)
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


def _trestle(t, x, y, h, yaw, r=.062, rb=.105, up=.34):
    """two crossed logs, lashed; the beam of radius rb lies with its middle at height h in their fork"""
    k = math.tan(math.radians(43))
    zc = h - (rb + r) / math.sin(math.radians(43)) + .03        # a little notched
    with t.at(x, y, 0, yaw=yaw):
        D = []
        for s in (-1, 1):
            a, b = V((s * r * .8, s * (zc + .03) * k, -.03)), V((s * r * .8, -s * up * k, zc + up))
            log(t, a, b, r * 1.08, r * .94, TIMBER2, 8)
            D.append((V((s * r * .8, 0, zc)), b - a, r))
            heap(t, a.x, a.y, .17, .17, .06, nv=2)
        cross(t, *D[0], *D[1], 2)


@model(6.4)
def balance_beams(t):
    """obstacle 4: three beams in a zigzag, 6 m along x, 0.6 to 1.0 m high, the middle one on the ends of the others; a step at each end"""
    A, B, C, E = V((-3.15, -.62, .60)), V((-.95, .66, .70)), V((.90, -.62, .80)), V((3.15, .50, .64))
    d0, d1, d2 = (B - A).normalized(), (C - B).normalized(), (E - C).normalized()
    ends = ((A - d0 * .1, B + d0 * .26, .112, .100), (B - d1 * .30 + V((0, 0, .175)), C + d1 * .30 + V((0, 0, .175)), .105, .096), (C - d2 * .26, E + d2 * .1, .100, .112))
    for a, b, r, r2 in ends:
        log(t, a, b, r, r2, TIMBER, 11, rings=2, bow=.0, tread=True)
        n = d0.cross(V((0, 0, 1))).normalized()
        t.solid([p + n * s * .09 + V((0, 0, z)) for p in (a, b) for s in (-1, 1) for z in (-.1, .1)])
    for p, d, q in ((B, d0, d1), (C, d2, d1)):
        cross(t, p, d, .100, p + V((0, 0, .175)), q, .100, 4)
    for u in (.42, .58):                                        # rope for the grip of wet boots
        lash(t, (B.lerp(C, u) + V((0, 0, .175))), d1, .104, .16, 5)
    for p, d in ((A + d0 * .28, d0), (B - d0 * .42, d0), (C + d2 * .42, d2), (E - d2 * .28, d2)):
        _trestle(t, p.x, p.y, p.z, math.degrees(math.atan2(d.y, d.x)))
    for p, d, h in ((A, d0, .32), (E, -d2, .34)):               # stumps to step up
        x, y = (p - d * .42).xy
        log(t, (x, y, -.02), (x, y, h), .19, .165, TIMBER2, 13)
        heap(t, x, y, .34, .32, .09, nv=2)
    post(t, 3.10, .98, 1.15, .05, band=True, solid=False)
    sign(t, "n4", 3.155, .98, .78, 0, .28, YELLOW)
    weed(t, .9, -1.1, 0, 9, .3)
    weed(t, -1.2, 1.1, 0, 9, .24, STRAW)
    weed(t, 3.0, 1.1, 0, 8, .26, STRAW)
    boot(t, .25, .35, 0, 120, 0, 90)


@model(6.0)
def balance_beams_b(t):
    """obstacle 4: a log that swings on ropes between two frames, 5 m along x, log 0.55 m high"""
    for s in (-1, 1):
        D = []
        for q in (-1, 1):
            a, b = V((s * 2.05 + q * .06, q * 1.10, 0)), V((s * 2.05 + q * .06, -q * .20, 2.75))
            log(t, a, b, .08, .07, TIMBER, 9, bow=.01, band=(.28, .11))
            D.append((a.lerp(b, 1.1 / 1.3), b - a, .072))
            heap(t, s * 2.05, q * 1.10, .26, .26, .11, nv=2)
            t.solid([(s * 2.05 + a, q * 1.1 + b, 0) for a in (-.1, .1) for b in (-.1, .1)] + [(s * 2.05 + a, b, 2.4) for a in (-.1, .1) for b in (-.1, .1)])
        cross(t, *D[0], *D[1], 2)
        lash(t, (s * 1.90, 0, 2.535), (1, 0, 0), .083, .07, 3)
        lash(t, (s * 2.20, 0, 2.535), (1, 0, 0), .083, .07, 3)
    log(t, (-2.45, 0, 2.54), (2.45, 0, 2.53), .085, .075, TIMBER, 10, rings=2)
    with t.at(0, 0, 0, yaw=5):
        log(t, (-2.0, 0, .52), (2.0, 0, .58), .13, .115, TIMBER2, 12, rings=2, bow=.0, tread=True)
        t.solid([(x, y, z) for x in (-2, 2) for y in (-.1, .1) for z in (.44, .69)])
    c = math.radians(5)
    for s in (-1, 1):
        x = s * 1.35
        o = V((x * math.cos(c), x * math.sin(c), .55 + .02 * s))
        d, w = V((math.cos(c), math.sin(c), 0)), V((-math.sin(c), math.cos(c), 0))
        r = .124 - .004 * s + .020
        # one rope: down from the beam, twice round the log, up again, tied with a knot above it
        k = (20, 10, 6)[t.lod]
        ring = [o + w * r * math.cos(a) + V((0, 0, r * math.sin(a))) + d * (.045 * (i / k - .5)) for i, a in ((i, .55 - (4 * math.pi - math.pi + 1.1) * i / k) for i in range(k + 1))]
        up = [V((x + .02, .096, 2.44)), V((x + .02, .06, 2.625)), V((x + .02, 0, 2.64))]
        t.tube([*up[::-1], up[0].lerp(ring[0], .5) + w * .012, *ring], .019, ROPE, 6)
        t.tube([V((x - .02, 0, 2.64)), V((x - .02, -.06, 2.625)), V((x - .02, -.096, 2.44)), V((x - .02, -.096, 2.44)).lerp(ring[-1], .5) - w * .012, ring[-1]], .019, ROPE, 6)
        for q in (-1, 1):
            e = V((x + q * .02, q * .096, 2.44)).lerp(ring[0] if q > 0 else ring[-1], .90)
            if t.lod == 0:
                t.tube([e + V(((.022 + .010 * math.cos(1.5 * a)) * math.cos(a), (.022 + .010 * math.cos(1.5 * a)) * math.sin(a), .026 * math.sin(1.5 * a))) for a in (4 * math.pi * j / 18 for j in range(18))], .017, ROPE, 5, closed=True)
                t.tube([e, e + w * q * .05 + V((0, 0, -.02)), e + w * q * .075 + V((.01, 0, -.11)), e + w * q * .07 + V((.02, 0, -.19))], .014, ROPE, 5)
        lash(t, (x, 0, 2.535), (1, 0, 0), .083, .11, 4)
        for k, h in ((0, .42), (1, .22)):
            x = s * (2.42 + .38 * k)
            log(t, (x, 0, -.02), (x, 0, h), .18, .160, TIMBER2, 12)
            heap(t, x, 0, .30, .30, .08, nv=2)
    with t.at(2.195, .41, 1.50):
        sign(t, "n4", .0, .0, .0, 0, .28, YELLOW)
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
    """obstacle 5: pit of sand under low wires, 6 x 3 m (x, y), wires 0.45 m high, with tins that tell on you"""
    X, Y = 3.0, 1.5
    for y in (-Y, Y):
        log(t, (-X - .1, y, .07), (.02, y + .02, .075), .10, .09, TIMBER, 9, rings=1, bow=.02)
        log(t, (.04, y - .02, .07), (X + .1, y, .07), .09, .10, TIMBER2, 9, bow=.02)
    for x in (-X, X):
        log(t, (x, -Y - .18, .13), (x, Y + .18, .14), .085, .08, TIMBER, 9)
    way = lambda x: .38 * math.sin(x * 1.15)      # noqa: E731   the furrow of everybody before you

    def sand(u, v):
        x, y = -X + 2 * X * u, -Y + 2 * Y * v
        d = y - way(x)
        g = math.exp(-(d / .34) ** 4) * (1 + .22 * math.sin(x * 9) * math.copysign(1, d) * min(1, abs(d) * 6))      # elbows, left and right in turn
        bank = math.exp(-((abs(d) - .50) / .15) ** 2) * (.050 + .030 * math.sin(x * 4.3 + d) + .018 * math.sin(x * 11 + 1))
        return (x, y, .135 - .105 * g + bank + .010 * math.sin(x * 7 + y * 3) * math.sin(y * 6 - x) + .008 * math.sin(x * 15 - y * 11) * math.sin(y * 17 + x * 4))
    deep = EARTH.but(shade=.74)
    skin(t, sand, 46, 20, lambda u, v: deep if abs(-Y + 2 * Y * v - way(-X + 2 * X * u)) < .30 else EARTH, 6, 3, smooth=80)

    xs = [-2.55, -1.5, -.5, .5, 1.5, 2.55]
    for i, x in enumerate(xs):
        for s in (-1, 1):
            log(t, (x, s * 1.30, 0), (x + .02, s * 1.32, .62), .040, .036, TIMBER2, 7, band=(.12, .02))
            lash(t, (x + .02, s * 1.32, .46), (0, 0, 1), .036, .03, 2)
        barbed(t, hang((x + .02, -1.32, .50), (x + .02, 1.32, .50), .035, 4), .3)
    for i, (a, b) in enumerate(zip(xs[:-1], xs[1:])):
        s = 1 if i % 2 else -1
        barbed(t, hang((a + .02, s * 1.32, .55), (b + .02, -s * 1.32, .55), .03, 3), .3)
    for s in (-1, 1):
        barbed(t, [(x + .02, s * 1.335, .47 - .03 * (i % 2)) for i, x in enumerate(sorted(xs + [-2, -1, 0, 1, 2]))], .3)
    _tins(t, (-.48, -.45, .48))
    _tins(t, (1.52, .5, .48))
    helmet(t, -1.05, .95, .13, 30, 16, -14)
    sign(t, "n5", X + .02, 1.62, .80, 0, .26, YELLOW)
    post(t, X - .03, 1.62, 1.05, .05, solid=False)
    for x, y in ((-2.7, 1.72), (.4, -1.72), (2.2, 1.7), (-1.4, -1.68)):
        heap(t, x, y, .42, .17, .10, nv=2)
        weed(t, x + .1, y, .02, 9, .24, STRAW if x < 0 else LEAF)
    t.solid([(x, y, z) for x in (-X, X) for y in (-Y, Y) for z in (0, .1)])


def tyre(t, x, y, z, r=.42, w=.24, yaw=0, pitch=0, roll=0, n=22, paint=None):
    """old tyre lying on its side, hollow, with tread blocks and a worn sidewall, sand in it; paint: colour of its upper side"""
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll):
        h, n = w / 2, (n, 12, 8)[t.lod]
        ring = lambda q, v: [(q * r * math.cos(2 * math.pi * j / n), q * r * math.sin(2 * math.pi * j / n), v * h) for j in range(n)]      # noqa: E731
        if t.lod:
            t.loft([ring(.95 if t.lod == 1 else 1, -1)] + ([ring(1, -.3), ring(1, .4)] if t.lod == 1 else []) + [ring(.86, 1)], TYRE, caps=(False, False))
            t.loft([ring(.86, 1), ring(.56, .9)], paint or TYRE, caps=(False, False))
            if t.lod == 1:
                t.loft([ring(.56, .9), ring(.80, -1)], TYRE.but(shade=.3), caps=(False, False))
            else:
                t.poly(ring(.56, .9), BLACKP.but(shade=.4))
            return
        t.loft([ring(.90, -1), ring(.965, -.5), ring(.955, .74)], TYRE.but(shade=.55), smooth=50, caps=(False, False))       # bottom of the grooves
        t.loft([ring(.955, .74), ring(.87, .97), ring(.80, 1.0), ring(.775, .93)], TYRE, smooth=40, caps=(False, False))
        t.loft([ring(.775, .93), ring(.70, .97), ring(.61, .85), ring(.59, .93), ring(.565, .60)], paint or TYRE, smooth=40, caps=(False, False))
        t.loft([ring(.565, .60), ring(.84, -.45)], TYRE.but(shade=.3), smooth=50, caps=(False, False))
        t.loft([ring(.86, -.52 + t.rnd.uniform(-.2, .2)), ring(.35, -.40)], EARTH, caps=(False, True))
        for j in range(n):                                      # tread: blocks that reach over the shoulder, two rows set off
            for v0, v1, o in ((.04, .97, 0), (-.97, -.04, .5)):
                a, b = (2 * math.pi * (j + o + e) / n for e in (.13, .87))
                P = lambda g, q, v: (q * r * math.cos(g), q * r * math.sin(g), v * h)      # noqa: E731
                hi = v0 > 0
                A, B = [P(a, 1.0, v0), P(a, .995, v0 + .68 * (v1 - v0) if hi else v1), P(a, .885, .985)], [P(b, 1.0, v0), P(b, .995, v0 + .68 * (v1 - v0) if hi else v1), P(b, .885, .985)]
                t.poly([A[0], B[0], B[1], A[1]], TYRE)
                if hi:
                    t.poly([A[1], B[1], B[2], A[2]], TYRE)
                    t.poly([P(a, .95, v0), A[0], A[1], P(a, .93, .74)], TYRE.but(shade=.6))
                    t.poly([B[0], P(b, .95, v0), P(b, .93, .74), B[1]], TYRE.but(shade=.6))


@model(5.6)
def tyre_steps(t):
    """obstacle 6: two rows of old tyres to run through, 5 m along x, 1.9 m wide, held by timber"""
    for i in range(6):
        for s in (-1, 1):
            x, y = -2.1 + i * .84 + (.10 if s > 0 else -.10), s * .44
            k = (i * 2 + (s > 0)) % 12
            tyre(t, x, y + t.rnd.uniform(-.02, .02), .115 + (.05 if k == 7 else 0), t.rnd.uniform(.405, .425), .23, yaw=k * 17, roll=(-9 if k == 7 else t.rnd.uniform(-2, 2)),
                 paint={2: WHITE, 5: YELLOW, 8: RED, 11: WHITE}.get(k))
    for s in (-1, 1):
        log(t, (-2.75, s * .98, .07), (2.75, s * .97, .07), .08, .07, TIMBER, 9, rings=2, bow=.02)
        for x in (-2.5, -.1, 2.45):
            log(t, (x, s * 1.09, 0), (x, s * 1.09, .34), .038, .034, TIMBER2, 7)
    for x in (-2.82, 2.82):
        log(t, (x, -1.1, .065), (x, 1.1, .065), .07, .07, TIMBER2, 9)
    heap(t, 1.16, .44, .30, .30, .15, nv=2)                     # one tyre has become a flower bed
    weed(t, 1.16, .45, .08, 9, .24)
    for a in range(6):
        c, d = .13 * math.cos(a * 2.1 + .4), .13 * math.sin(a * 2.1 + .4)
        flower(t, 1.16 + c, .44 + d, .08, (.26, .36, .22, .40, .30, .34)[a], S("canvas", ((.62, .05, .035), (.80, .48, .03), (.80, .76, .68))[a % 3], wear=0), (c * .7 + .03, d * .7))
    for x, y in ((-2.66, .99), (.9, -1.02), (2.62, -.80)):
        weed(t, x, y, 0, 7, .2, STRAW)
    sign(t, "n6", 2.80, -1.28, .70, 0, .30, YELLOW)
    post(t, 2.75, -1.28, .95, .05, solid=False)
    for s in (-1, 1):
        t.solid([(x, y, z) for x in (-2.55, 2.55) for y in (s * .05, s * .87) for z in (0, .22)])


def _mud(t, L=3.45, B=2.65, hx=.55, hy=.30):
    """thrown-up earth in slumps round a pool of mud"""
    def ground(u, v):
        x, y = (2 * u - 1), (2 * v - 1)
        m = max(abs(x), abs(y))
        k = m / max(1e-6, math.hypot(x, y))                     # the square grid drawn to an oval
        x, y = x * k, y * k
        r = math.hypot(x, y)
        a = math.atan2(y, x)
        q = r * 1.15 * (1 + .05 * math.sin(5 * a + 1) + .035 * math.sin(9 * a) + .02 * math.sin(17 * a))      # its edge: no oval, runs out flat
        c2 = (x / max(r, 1e-6)) ** 2
        h = (hy + (hx - hy) * c2) * (1 + .13 * math.sin(7 * a + 1) + .07 * math.sin(13 * a))
        s = max(0, min(1, (1.02 - q) / .32))
        z = -.05 + (h + .05) * s * s * (3 - 2 * s) if q > .70 else -.05 + (h + .05) * max(0, min(1, (q - .46) / .24)) ** 1.3
        return (x * L, y * B, z + (.018 * math.sin(x * 19 + y * 13) + .014 * math.sin(x * 31 - y * 23)) * (q < .96) * (q > .5))

    def st(u, v):
        z = ground(u, v)
        q = max(abs(2 * u - 1), abs(2 * v - 1))
        return MUD if q < .60 and z[2] < .13 else WET if q < .64 and z[2] < .24 else EARTH      # wet where the mud reaches
    skin(t, ground, 32, 32, st, 2 * L, 2 * B, smooth=80)
    t.grid(lambda u, v: ((2 * u - 1) * L * .52, (2 * v - 1) * B * .52, .10 + .016 * math.sin(u * 17 + v * 9) * math.sin(v * 14 + u * 5) + .008 * math.sin(u * 37 - v * 21)), 18, 13, MUD, smooth=80)
    for x, y, r in ((-1.3, .55, .44), (.35, -.95, .60), (1.35, .45, .46), (-.35, .15, .20), (-1.3, -.50, .40), (.45, .30, .16), (-.3, -.75, .24), (.1, .95, .5)):      # lumps that look out of the mud
        heap(t, x, y, r, r * .7, .15, MUD, .06, 9, 2)
    for x, y, r in ((.95, -.25, .36), (-.75, -.15, .30), (-.55, .62, .22), (1.0, 1.0, .26)) if t.lod < 2 else ():      # water that stands on it
        t.poly([(x + r * (1 + .25 * math.sin(a * 2 + x) + .12 * math.sin(a * 3)) * math.cos(a), y + r * .6 * (1 + .2 * math.cos(a * 3 + y)) * math.sin(a), .117) for a in (i * .3491 for i in range(18))], PUDDLE)
    for i in range(11 if t.lod == 0 else 0):                    # bubbles
        x, y, r = 1.25 * math.sin(i * 2.4), -.78 + .5 * math.cos(i * 3.9) * (1 if i % 3 else -2.6), .022 + .016 * (i % 4)
        t.ball((x, y, .105), r, MUD.but(shade=.85), 10, squash=(1, 1, .8), lo=0)


FOAM = S("plastic", (.68, .74, .76), wear=0)
MUD = S("rubber", wear=0)                                       # with the dust of everything low it is the darkest wet brown there is
PUDDLE = S("plastic", (.050, .030, .016), 3, wear=0)
WET = S("plaster", (.150, .096, .055), wear=0)                  # earth that has soaked up mud
REDSOCK, WHITESOCK = S("burlap", (.50, .04, .03), wear=0, scale=.5), S("burlap", (.78, .76, .70), wear=0, scale=.5)


@model(6.2)
def mud_trench_bridge(t):
    """obstacle 7: plank bridge with one rope to hold, over a pool of mud between banks of earth, 6 m along x"""
    _mud(t)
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
        lash(t, (x, .62, 1.40), (0, 0, 1), .065, .05, 2)
    t.tube(hang(P[0], P[1], .13) + hang(P[1], P[2], .10)[1:], .019, ROPE, 5)
    for a in (-1, 1):                                           # guys to the side, clear of the number
        t.tube([(2.2 * a, .66, 1.40), (2.72 * a, 1.72, .18)], .017, ROPE, 5)
        log(t, (2.74 * a, 1.76, -.05), (2.69 * a, 1.66, .30), .035, n=7)
    boot(t, .42, -.68, .36, 30, 155)                           # a dive, seen from above
    t.solid([(x, y, .45) for x in (1.9, 2.3) for y in (-1.2, 1.2)] + [(x, y, 0) for x in (1.5, 2.9) for y in (-1.5, 1.5)])
    t.solid([(-x, y, .45) for x in (1.9, 2.3) for y in (-1.2, 1.2)] + [(-x, y, 0) for x in (1.5, 2.9) for y in (-1.5, 1.5)])
    with t.at(2.35, -1.15, .0, yaw=-12):
        for y in (-.30, .30):
            log(t, (0, y, .1), (0, y, 1.18), .035, n=7)
        sign(t, "f_schlamm", .035, 0, .98, 0, .74)
    helmet(t, -.55, -.55, .08, 20, 12, 10)
    weed(t, -2.0, -1.2, .25, 9, .3)
    weed(t, 1.1, 1.72, .12, 9, .3, STRAW)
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
    """corrugated sheets falling from x0 (height z0) to x1 (z1), in lengths with overlap, with real waves at the eaves"""
    n = max(1, round((y1 - y0) / 1.02))
    for i in range(n):
        st = S("rust", (.16, .20, .10), wear=0) if i % 5 == 1 else S("paint", (.105, .145, .07), wear=0)
        a, b = y0 + (y1 - y0) * i / n - .03, y0 + (y1 - y0) * (i + 1) / n + .03
        o, k = (.010 if i % 2 else 0), t.rnd.uniform(-.04, .04)
        m = 2 if t.lod else round((b - a) / pitch) * 4

        def fn(u, v):
            y = a + (b - a) * v
            return (x0 + k + (x1 - x0) * u, y, z0 + (z1 - z0) * u + o + (.020 * math.sin(2 * math.pi * y / pitch) if t.lod == 0 else .01))
        t.grid(fn, 2, m, st.but(col=tuple(c * t.rnd.uniform(.85, 1.1) for c in st.col)), smooth=60, thick=.004, back=st.dark(.7))


def coat(t, x, y, z, st=S("canvas", (.14, .145, .07), wear=0)):
    """jacket hanging by its collar on a hook at (x, y, z), in front of +x; folds run down from the shoulders"""
    if t.lod == 2:
        return
    m = (28, 12)[t.lod]
    ph = t.rnd.uniform(0, 6)

    def ring(q, w, d, dx=0, f=0.0, dz=0.0):
        """w = half width, d = depth, f = depth of the folds"""
        out = []
        for i in range(m):
            a = -2 * math.pi * i / m
            k = 1 + f * math.sin(7 * a + ph + q * 1.5) + f * .6 * math.sin(4 * a + ph * 2 - q * 2)
            out.append((x + .03 + dx + d * (.5 + .5 * math.cos(a) * k), y + w * math.sin(a) * (1 + f * .25 * math.cos(5 * a + ph)), z - q - dz * abs(math.sin(a)) ** 1.5 + f * .05 * math.sin(3 * a + ph)))
        return out
    t.loft([ring(.015, .045, .05), ring(.05, .060, .07), ring(.075, .11, .08, 0, .03, .03), ring(.10, .175, .085, 0, .05, .05), ring(.20, .165, .10, 0, .10, .02), ring(.36, .145, .11, .01, .16),
            ring(.52, .165, .13, .01, .24), ring(.68, .195, .15, .005, .30), ring(.765, .205, .155, 0, .33), ring(.77, .19, .14, .005, .33)], st, smooth=75)
    for s in (-1, 1):                                           # empty sleeves, wrinkled at the elbow, one a little forward
        P = [(x + .07, y + s * .135, z - .115), (x + .075, y + s * .195, z - .19), (x + .085, y + s * .215, z - .32), (x + .10 + .02 * (s > 0), y + s * .208, z - .42),
             (x + .12 + .05 * (s > 0), y + s * .215, z - .55), (x + .125 + .07 * (s > 0), y + s * .20, z - .665)]
        t.tube(P, [.045, .058, .048, .041, .046, .049], st, 10)
        t.tube([P[-1], V(P[-1]) + V((.004, 0, -.045))], .053, st.dark(.75), 10)
    if t.lod:
        return
    for s in (-1, 1):                                           # collar, pocket flaps, buttons
        t.grid(lambda u, v: (x + .085 + .028 * v + .015 * u, y + s * (.012 + .062 * u), z - .01 - .03 * u - .075 * v * (1 - .35 * u)), 3, 2, st.dark(.8), thick=.005)
        with t.on((x + .172, y + s * .085, z - .50), (-.25 * s, 1, 0), (0, 0, 1)):
            t.plate([(-.045, -.035), (0, -.05), (.045, -.035), (.045, .01), (-.045, .01)], .012, st.dark(.8), e=.003)
    for i in range(4):
        with t.on((x + .122 + .018 * i, y, z - .18 - .135 * i), (0, 1, 0), (0, 0, 1)):
            t.turn([(.011, 0), (.009, .016)], GOLD, 7, smooth=0)
    t.tube([(x + .055, y - .02, z - .02), (x + .03, y, z + .025), (x + .055, y + .02, z - .02)], .005, st, 4)
    t.tube([(x - .03, y, z + .035), (x + .025, y, z + .015), (x + .045, y, z + .020), (x + .050, y, z + .045)], .007, STEEL, 5)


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
            plank(t, .78 + i * .17, .94 + i * .17, *sorted((.006 * s, s * (Y + .1))), .98, 1.02)
    for y in (-3.6, -1.9, 0, 1.9, 3.6):
        for x in (.84, 1.20):
            t.box(x - .035, x + .035, y - .035, y + .035, 0, .98, TIMBER2, e=.006, skip="tb" if t.lod else "")
        if t.lod == 2:
            continue
        t.box(.84, 1.20, y - .02, y + .02, .42, .50, TIMBER2, e=.005)
    t.solid([(x, y, z) for x in (.75, 1.3) for y in (-Y - .1, Y + .1) for z in (0, 1.02)])
    for i in range(4):
        y = -2.92 + i * 1.95
        if i < 3:
            sack(t, 1.06, y + .02, 1.02, 90, .58, .36, .17, nu=10, nv=12)
            sack(t, 1.07, y - .03, 1.165, 84, .50, .30, .15, nu=10, nv=12) if i == 1 else None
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


def camo_net(t, f, n=40, lines=9):
    """f(u, v) -> point of the net, outside = du x dv. Cloth cut with many slits and pulled apart: wavy strips that hold together here and there,
    their free edges curl; on a net of ropes, with a hem. Far models: fewer and larger holes, then a sheet"""
    if t.lod == 2:
        t.grid(f, 28, 28, LEAVES[1], smooth=80)
        t.grid(lambda u, v: V(f(1 - u, v)) - V((0, 0, .05)), 28, 28, LEAVES[3], smooth=80)
        return
    n = (n, 20)[t.lod]
    m = round(n * 1.25)
    r = t.rnd
    for i in range(lines) if t.lod == 0 else (0, lines - 1):
        for g in (lambda k: f(i / (lines - 1), k), lambda k: f(k, i / (lines - 1))):
            b = i in (0, lines - 1)
            q = (18 if b else 10) if t.lod == 0 else 8
            t.tube([V(g(k / q)) - V((0, 0, .02)) for k in range(q + 1)], .017 if b else .007, ROPE.dark(.5), 4 if b else 3)
    N = [[None] * (m + 1) for _ in range(n + 1)]                # normal and the two edges of the cut on every node of the border between strips
    for i in range(n + 1):
        run = r.randint(0, 2)
        for j in range(m + 1):
            u = min(1, max(0, (i + (r.uniform(-.28, .28) if 0 < i < n else 0)) / n))
            v = min(1, max(0, (j + (r.uniform(-.30, .30) if 0 < j < m else 0)) / m))
            p, e = V(f(u, v)), .012
            a, b = V(f(min(1, u + e), v)) - V(f(max(0, u - e), v)), V(f(u, min(1, v + e))) - V(f(u, max(0, v - e)))
            k = a.cross(b).normalized()
            run = 0 if run >= r.choice((1, 1, 1, 2)) else run + 1       # 0: the strips hold together here
            if i in (0, n):
                g = [r.uniform(-.05, .10)] * 2                  # uneven hem
            else:
                g = (0, 0) if run == 0 else (r.uniform(.08, .36), r.uniform(.08, .36))
            d = a.normalized() * (V(f(min(1, u + .5 / n), v)) - V(f(max(0, u - .5 / n), v))).length
            h = (lambda q: p + d * q + k * (r.uniform(-.03, .055) if run else r.uniform(-.01, .015)))      # noqa: E731
            N[i][j] = (h(-g[0]), h(g[1]))
    t.begin()
    for i in range(n):
        for j in range(m):
            a, b, c, d = N[i][j][1], N[i + 1][j][0], N[i + 1][j + 1][0], N[i][j + 1][1]
            p = (a + c) / 2
            st = LEAVES[int((math.sin(p.x * 2.1 + 1 + math.sin(p.y * 1.7)) + math.sin(p.y * 2.3 + p.x) + 2) * 1.0 + r.uniform(0, .8)) % 5]
            for q in (([a, b, c], [a, c, d]) if (i + j) % 2 else ([a, b, d], [b, c, d])):
                t.poly(q, st, smooth=50)
                t.poly(q[::-1], st.dark(.8), smooth=50)
    for _ in range((420, 90)[t.lod]):                           # torn tongues that hang down or stand up
        i, j = r.randint(0, n - 1), r.randint(0, m - 1)
        edge = r.random() < .3
        i = r.choice((0, n - 1)) if edge else i
        p = V(N[i][j][1]) if i < n - 1 else V(N[n][j][0])
        L, a = r.uniform(.09, .20) * (1, 1.8)[t.lod], r.uniform(0, 6.3)
        x, w = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0)) * r.uniform(.02, .045) * (1, 1.8)[t.lod]
        dz = V((0, 0, -1)) if edge or r.random() < .6 else V((0, 0, .45))
        b, e = p + x * L * .35 + dz * L * .45, p + x * L * .42 + dz * L * 1.05
        st = r.choice(LEAVES)
        for q in ([p - w * .7, p + w * .7, b + w, b - w], [b - w, b + w, e]):
            t.poly(q, st, smooth=60)
            t.poly(q[::-1], st.dark(.8), smooth=60)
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
    """camouflage net on five poles over a table with a map, 6 x 6 m, 3 m high in the middle; open towards +X"""
    poles = [(0, 0, 3.0), (2.25, 2.1, 2.35), (2.25, -2.15, 2.4), (-2.3, 2.15, 2.1), (-2.2, -2.1, 2.05)]
    poles[0] = (-.35, .15, 3.05)

    def f(u, v):
        x, y = (3.1 * (q + .13 * math.sin(math.pi * q)) for q in (2 * u - 1, 2 * v - 1))      # finer where it hangs down
        z = s = 0
        for px, py, h in poles:                                 # cloth held up by points: pulled peaks, sagging between them
            d = math.hypot(x - px, y - py)
            w = 1 / (d + .12) ** 1.6
            z += w * (h - .36 * min(d, 1.5) ** .75)
            s += w
        z /= s
        e = max(abs(x), abs(y)) / 3.1
        side = max(0, (e - .76) / .24)
        drop = (.25 if x > abs(y) else 1.05 if -x > abs(y) else .62)
        q = math.atan2(y, x)
        z -= side ** 1.3 * drop * (1 + .25 * math.sin(q * 9)) + .05 * math.sin(x * 3.1 + y) * math.sin(y * 2.7)
        pull = 1 - .09 * (1 - abs(math.sin(2 * q)) ** .7) * side
        return (x * pull, y * pull, max(.35, z))
    camo_net(t, f)
    for i, (x, y, h) in enumerate(poles):
        log(t, (x + (0 if i == 0 else .05), y, 0), (x, y, h - .02), .042, .036, TIMBER, 8, bow=.015)
        t.rod((x, y, h - .05), (x, y, h + .10), .012, STEEL, 6)
        t.solid([(x + a, y + b, z) for a in (-.05, .05) for b in (-.05, .05) for z in (0, h)])
        if i:
            s, c = (1 if x > 0 else -1), (1 if y > 0 else -1)
            for dx, dy in ((1.25, .25), (.25, 1.25)):
                a = V((x + s * dx, y + c * dy, .04))
                t.tube([(x, y, h + .03), a], .010, ROPE, 4)
                log(t, a + V((s * .06, c * .06, -.08)), a + V((-s * .04, -c * .04, .16)), .022, n=5, st=TIMBER2)
    with t.at(.45, 0, 0):
        _camp(t)
    with t.at(-.35, .15, 2.05):                                 # lamp at the middle pole
        t.tube([(0, 0, .30), (.18, 0, .32), (.24, 0, .24)], .009, DARK, 5, bend=.05)
        with t.at(.24, 0, 0):
            t.turn([(0, .24), (.03, .23), (.12, .13), (.11, .13), (.02, .215), (0, .22)], OLIVE, 12, caps=False)
            t.ball((0, 0, .155), .035, LAMP, 8)


# ------------------------------------------------------------ gun pit
def _pit(t, r=2.35, rows=4):
    """ring of sandbags, open for 1 m towards -X"""
    gap = .30
    for k in range(rows):
        rr = r - .035 * k
        n = (21, 21, 11)[t.lod]
        for i in range(n + (1 if k % 2 else 0)):
            a = gap + (2 * math.pi - 2 * gap) * (i + (0 if k % 2 else .5)) / n
            a = math.pi + min(max(a, gap + .05), 2 * math.pi - gap - .05)
            if k == rows - 1 and i in ((5, 6, 15) if t.lod < 2 else (3,)):               # some are missing, one has slid down
                continue
            sack(t, rr * math.cos(a), rr * math.sin(a), .170 * k - .01, math.degrees(a) + 90, .70 * 21 / n, .38, .19, nv=6, nu=8 if k == rows - 1 else 5)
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
        lash(t, (.895, 0, .18), (0, 0, 1), .135, .16, 4)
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


@model(5.4)
def gun_pit_b(t):
    """the same pit with a battery of gramophone horns that blows soap bubbles"""
    _pit(t)
    _mount(t)
    with t.at(-.02, 0, .98, pitch=-35):
        t.rod((.0, -.24, 0), (0, .24, 0), .045, STEEL, 10)
        for y in (-.24, .24):
            for z in (.0, .50):
                with t.at(0, y, z):
                    horn(t, 1.35, .24, YELLOW, RED)
        t.box(-.55, -.05, -.34, .34, -.14, .64, OLIVE, e=.03)
        t.decal("dial", (-.552, .12, .40), (0, -1, 0), (0, 0, 1), .22)
        for y in (-.24, .24):                                   # clamps that tie the horns together
            t.box(.52, .56, y - .025, y + .025, .06, .44, STEEL, e=.006)
        for z in (.0, .50):
            t.box(.80, .84, -.17, .17, z - .02, z + .02, STEEL, e=.006)
    with t.at(-.75, -1.35, 0):                                  # drum of suds, paddle, hose to the blower
        t.turn([(0, 0), (.28, 0), (.29, .02), (.29, .28), (.302, .30), (.29, .32), (.29, .56), (.302, .58), (.29, .60), (.29, .84), (.30, .86), (.275, .86), (.27, .74), (0, .74)], WHITE, 20, caps=False, smooth=35)
        for i in range(11):
            a = i * 2.4
            t.ball((.19 * (i / 11) ** .5 * math.cos(a), .19 * (i / 11) ** .5 * math.sin(a), .75 + .05 * (i % 3)), .085 - .003 * i, FOAM, 8)
        t.ball((.27, .12, .84), .07, FOAM, 8)
        t.ball((.31, .13, .70), .05, FOAM, 7, squash=(.6, 1, 1.5))
        log(t, (.05, -.05, .30), (-.22, -.12, 1.35), .018, n=6, st=WOOD)
    sign(t, "f_seife", -.75 + .315, -1.35, .42, 0, .50, WHITEP, .01)
    t.tube([(-.60, -1.20, .80), (-.45, -1.05, 1.02), (-.55, -.60, .60), (-.42, -.25, .62), (-.30, -.10, .98)], .030, RUBBER, 8, bend=.16)
    t.solid([(x, y, z) for x in (-.9, .95) for y in (-.5, .5) for z in (0, 1.1)])
    crate(t, .45, -1.55, 0, yaw=75, mark="enten")
    bucket(t, .2, 1.55, fill=FOAM)
    sign(t, "f_abwehr", 2.53, 0, .40, 0, 1.15, YELLOW)
    for y in (-.42, .42):                                       # hung over the top row
        t.tube([(2.54, y, .46), (2.515, y, .59), (2.38, y, .672), (2.24, y, .670), (2.10, y, .58)], .010, ROPE, 5, bend=.05)


def horn(t, L, r, st, inside=None, r0=.05):
    """horn along +x, its throat at x = 0, hollow"""
    q = [(r0 + (r - r0) * (i / 7) ** 2.4, L * i / 7) for i in ((0, 1, 2, 3, 4, 5, 6, 7), (0, 3, 5, 7), (0, 5, 7))[t.lod]]
    t.begin()                                                   # kept or dropped as a whole
    t.turn([(0, -.0)] + q + [(r + .012, L + .004), (r + .008, L + .016), (r - .012, L + .008)], st, 18, axis="x", caps=False, smooth=60)
    if t.lod == 2:
        t.turn([(r * .95, L - .01), (0, L - .01)], inside or BLACKP, 18, axis="x", caps=False)
    else:
        inner(t, [(r - .012, L + .008)] + [(a * .94, b) for a, b in q[t.lod < 1 or 1:]][::-1] + [(0, q[1][1])], inside or BLACKP, 18, axis="x", smooth=60)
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
    log(t, (0, 0, -.1), (0, 0, H), .145, .11, TIMBER2, 12, rings=4, bow=.03)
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
    sign(t, "f_sirene", .155, 0, 2.10, 0, .84, REDP, .015, -3)
    for s in (-1, 1):
        a = V((-2.0, s * 1.5, .0))
        t.tube([(0, 0, 5.9), a], .007, WIRE, 3)
        t.rod(a + V((.05, -s * .04, -.1)), a + V((-.06, s * .05, .20)), .02, RUST, 6)
    heap(t, 0, 0, .42, .42, .14)


@model(2.3)
def searchlight(t):
    """searchlight of 0.9 m on a stand with handwheels, 2.1 m high, shines towards +X; somebody glued a paper duck to the glass"""
    for i in range(4):                                          # splayed feet with screw jacks
        a = math.pi / 4 + i * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        t.tube([(.10 * c, .10 * s, .42), (.45 * c, .45 * s, .34), (.80 * c, .80 * s, .16)], .035, OLIVE, 8, bend=.1)
        t.rod((.80 * c, .80 * s, .02), (.80 * c, .80 * s, .30), .018, STEEL, 7)
        if t.lod == 2:
            continue
        with t.at(.80 * c, .80 * s, 0):
            t.turn([(.10, 0), (.10, .015), (.03, .04)], OLIVE, 12)
            t.rod((-.07, 0, .30), (.07, 0, .30), .010, STEEL, 5)
    t.turn([(.13, .28), (.16, .32), (.16, .44), (.12, .50), (.10, .70), (.20, .74), (.20, .80)] if t.lod < 2 else [(.16, .28), (.16, .44), (.10, .70), (.2, .8)], OLIVE, 18, smooth=40)
    if t.lod < 2:
        t.turn([(.17, .80), (.17, .84)], STEEL, 18)
    t.box(-.10, .10, -.56, .56, .84, .92, OLIVE, e=.014, skip=under(t))
    for s in t.sides():
        t.prism([(-.11, .84), (.11, .84), (.06, 1.50), (.0, 1.56), (-.06, 1.50)], .53, .57, OLIVE, e=.008)
        t.rod((0, .47, 1.44), (0, .62, 1.44), .045, STEEL, 12, e=.006)
    with t.on((0, .62, 1.44), (1, 0, 0), (0, 0, 1)):
        t.tube([(.13 * math.cos(a * .5236), .13 * math.sin(a * .5236), -.05) for a in range(0, 12, t.lod + 1)], .011, BLACKP, 5, closed=True)
        for a in range(3) if t.lod < 2 else ():
            t.rod((0, 0, 0), (.13 * math.cos(a * 2.1), .13 * math.sin(a * 2.1), -.05), .007, STEEL, 4)
    with t.at(0, 0, 1.44, pitch=-18):
        R = .44
        t.turn([(0, -.37), (.14, -.365), (.16, -.33), (.30, -.27), (.40, -.17), (R, -.05), (R, .22), (R + .03, .225), (R + .03, .30), (R - .03, .30), (R - .04, .26)] if t.lod == 0 else
               [(0, -.37), (.30, -.27), (R, -.05), (R + .01, .30), (R - .04, .30), (R - .04, .26)], OLIVE, 30, axis="x", caps=False, smooth=35)
        inner(t, [(.40, .26), (.38, .05), (.28, -.10), (.12, -.17), (0, -.18)] if t.lod == 0 else [(.40, .26), (.28, -.10), (0, -.18)], S("steel", (.9, .9, .86), wear=0), 24, axis="x", smooth=80)
        t.ball((.02, 0, 0), .06, LAMP, 10)
        t.rod((-.15, 0, 0), (.0, 0, 0), .03, DARK, 8)
        t.turn([(.0, .262), (.405, .262)][::-1], GLASS, 24, axis="x", caps=False)
        for y in (-.24, .24) if t.lod < 2 else ():              # bars in front of the glass
            h = math.sqrt(.42 ** 2 - y * y)
            t.box(.275, .290, y - .006, y + .006, -h, h, OLIVE, e=.003)
        for x in (-.02, .15) if t.lod < 2 else ():              # bands and cooling roof
            t.turn([(R + .006, x - .015), (R + .006, x + .015)], OLIVE.dark(.7), 30, axis="x", caps=False)
        t.box(-.14, .12, -.13, .13, R - .03, R + .09, OLIVE, e=.02)
        for i in range(4) if t.lod < 2 else ():
            t.box(-.14 + .065 * i, -.11 + .065 * i, -.137, .137, R + .02, R + .07, BLACKP, e=0)
        for s in (-1, 1) if t.lod < 2 else ():
            t.tube([(-.30, s * .22, .10), (-.44, s * .22, .10), (-.44, s * .22, -.10), (-.30, s * .22, -.10)], .012, BLACKP, 6, bend=.03)
            with t.on((.262, s * .44, .16), (0, 1, 0), (0, 0, 1)):
                t.box(-.02, .03, -.03, .03, 0, .05, STEEL, e=.005)
        duck = soften([(-.44, .84), (-.30, .74), (.0, .78), (.10, .88), (.06, 1.02), (.12, 1.22), (.30, 1.24), (.42, 1.14), (.55, 1.08), (.54, 1.02), (.38, .98), (.36, .94), (.40, .70), (.26, .50), (-.20, .48), (-.40, .60)], .07, 2)
        with t.on((.266, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate([(a * .34 - .01, (b - .84) * .34) for a, b in duck[::1 + t.lod]], .003, BLACKP, e=0)
    if t.lod < 2:
        t.tube([(-.12, .1, .60), (-.40, .22, .10), (-.62, .25, .018), (-.95, .05, .018), (-.90, -.35, .018), (-.60, -.38, .020), (-.62, -.02, .030), (-1.0, .15, .030)], .016, BLACKP, 6, bend=.16)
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
            t.box(x - .035, x + .035, y - .035, y + .035, .07, H, CREAM, e=.006)

    def stripes(o, d, w, slope=1.0):             # boards side by side, each painted in slanted bands that meet in a V
        o, d = V(o), V(d)
        n = 7 if t.lod == 0 else 2
        k, band = w / n, (.30, .30, .60)[t.lod]
        with t.on(o, d, (0, 0, 1)):
            for i in range(n):
                a, b = i * k + .002, (i + 1) * k - .002
                f = lambda x: slope * abs(x - w / 2)      # noqa: E731
                j, lo, hi = -6, .10, H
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
                    t.box(a, b if t.lod == 0 else w, .10, H, 0, .0235, TIMBER2, e=0, skip="t")
        t.solid([o, o + d * w, o + V((0, 0, H)), o + d * w + V((0, 0, H)), *(p + V((0, 0, 1)).cross(d) * .05 for p in (o, o + d * w, o + V((0, 0, H)), o + d * w + V((0, 0, H))))])
    stripes((-W, -W, 0), (1, 0, 0), 2 * W)
    stripes((W, W, 0), (-1, 0, 0), 2 * W)
    stripes((-W, W, 0), (0, -1, 0), 2 * W)
    # front: posts and an arched head board
    k = (10, 6, 2)[t.lod]
    with t.on((W, 0, 0), (0, 1, 0), (0, 0, 1)):
        arch = [(.44 * math.cos(a), 1.66 + .34 * math.sin(a)) for a in (i * math.pi / k for i in range(k + 1))]
        t.plate([(-W - .024, .10), (-.44, .10), *arch[::-1], (.44, .10), (W + .024, .10), (W + .024, H), (-W - .024, H)], .026, OCHRE, e=.005, grain=(0, 1, 0))
    # roof: four curved faces like a helmet of boards, with a gutter board and a coconut on top
    N = (6, 3, 1)[t.lod]

    def rr(k):
        u = k / N
        r = (W + .17) * (1 - u) ** .75 + .035
        return [(x * r, y * r, H + .0 + .66 * u ** 1.25) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    t.loft([[(x * .93, y * .93, H) for x, y, _ in rr(0)], rr(0)], CREAM, smooth=0, caps=(True, False))
    t.loft([rr(k) for k in range(N + 1)], GREENP, smooth=25, caps=(False, True))
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)) if t.lod == 0 else ():           # ridge strips
        t.tube([V(rr(k)[((-1, -1), (1, -1), (1, 1), (-1, 1)).index((a, b))]) for k in range(N + 1)], .018, OCHRE, 5)
    coconut(t, 0, 0, H + .745, .085)
    sign(t, "b_wache", W + .026, 0, 2.065, 0, .50, GREENP, .0)
    with t.at(-.12, 0, .10):
        _inside(t)
    t.solid([(x, y, z) for x in (-W, W + .1) for y in (-W, W) for z in (0, .10)])
    # telephone at the back wall, cap on a nail, lantern outside
    with t.at(-W + .035, .28, 1.32):
        t.box(0, .08, -.085, .085, -.14, .12, BLACKP, e=.015)
        t.tube([(.10, -.12, .07), (.13, -.10, .09), (.13, .10, .09), (.10, .12, .07)], .018, BLACKP, 7, bend=.03)
        t.ball((.085, 0, -.02), .045, STEEL, 10, squash=(.35, 1, 1))
        t.tube([(.06, .05, -.14), (.07, .07, -.32), (.05, -.02, -.36), (.06, -.06, -.14)], .006, BLACKP, 4, bend=.04)
    if t.lod == 0:
        helmet(t, -W + .14, -.25, 1.55, 0, 78, 0)
    with t.at(W + .05, W - .07, 1.62):
        t.tube([(-.03, 0, .16), (.08, 0, .18), (.08, 0, .10)], .008, DARK, 5, bend=.03)
        with t.at(.08, 0, 0):
            t.turn([(0, .11), (.025, .105), (.07, .075), (.05, .07), (.05, -.05), (.06, -.055), (.06, -.075), (0, -.08)], DARK, 10, caps=False, sts=[DARK, DARK, DARK, LAMP, DARK, DARK, DARK])
    weed(t, -.70, .35, 0, 9, .25)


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
        for k, (q, s2) in enumerate(((0, st), (-.035, TIMBER2))):
            def fn(u, v):
                z = z0 + (z1 - z0) * u
                b = b0 + (b1 - b0) * (1 - v) if k == 0 else b0 - .005 + (b1 - b0 + .010) * v
                r = R(z) + q
                return (r * math.cos(b), r * math.sin(b), z)
            t.grid(fn, 7, 1, s2.but(shade=t.rnd.uniform(.8, 1)), smooth=30)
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
    # hat: three layers of straw, ragged rim
    for k, (r0, r1, z0, z1) in enumerate(((1.06, .62, 2.06, 2.42), (.78, .34, 2.34, 2.68), (.46, .03, 2.58, 2.98)) if t.lod < 2 else ((1.06, .03, 2.06, 2.98),)):
        m = (56, 18, 10)[t.lod]
        rag = [t.rnd.uniform(-.04, .04) + (.022 if j % 2 else -.022) for j in range(m)]
        ring = lambda r, z, j: (r * math.cos(2 * math.pi * j / m), r * math.sin(2 * math.pi * j / m), z)      # noqa: E731
        lo = [ring(r0 + rag[j] * .6, z0 + rag[j] * .7, j) for j in range(m)]
        mid = [ring((r0 + r1) / 2 + .03 + rag[j] * .2, (z0 + z1) / 2 + .03, j) for j in range(m)]
        hi = [ring(r1, z1, j) for j in range(m)]
        t.loft([[ring(r0 * .80, z0 + .07, j) for j in range(m)], lo, mid, hi], THATCH.but(shade=.90 + .05 * k), smooth=35, caps=(True, True))
    coconut(t, 0, 0, 3.02, .085)
    sign(t, "b_wache", R(1.95) + .004, 0, 1.935, 0, .46, GREENP, .012)
    with t.at(-.10, .05, .07):
        _inside(t)
    with t.at(-.70, .0, 1.30):
        t.box(0, .09, -.085, .085, -.14, .12, BLACKP, e=.015)
        t.tube([(.11, -.12, .07), (.14, -.10, .09), (.14, .10, .09), (.11, .12, .07)], .018, BLACKP, 7, bend=.03)
        t.ball((.095, 0, -.02), .045, STEEL, 10, squash=(.35, 1, 1))
    helmet(t, .60 * math.cos(2.4), .60 * math.sin(2.4), 1.50, math.degrees(2.4) + 180, 75)
    weed(t, -.75, .45, 0, 9, .28)
    weed(t, .3, -.80, 0, 7, .2, STRAW)


# ------------------------------------------------------------ road
def _spikes(t, x, y0, y1):
    """folding steel grid with spikes, pulled out along y"""
    n = 9 if t.lod < 2 else 4
    d = (y1 - y0) / n
    for i in range(n):
        for s in (-1, 1):
            a, b = V((x - s * .20, y0 + d * i, .035 + .011 * s)), V((x + s * .20, y0 + d * (i + 1), .035 + .011 * s))
            with t.on((a + b) / 2, b - a, V((0, 0, 1)).cross(b - a)):
                L = (b - a).length / 2
                t.box(-L - .02, L + .02, -.020, .020, -.005, .005, YELLOW if (i + (s > 0)) % 3 else RUST, e=.002, skip=under(t))
        for q in (-.20, 0, .20) if t.lod < 2 else ():
            p = (x + q, y0 + d * (i + (.5 if q == 0 else 0)), .02)
            t.rod(p, (p[0], p[1], .062), .016, STEEL, 6)
            t.rod((p[0], p[1], .06), (p[0], p[1], .145), .011, STEEL, 5, r2=.001)


@model(3.6)
def road_spikes_sign(t):
    """at the edge of a road: signpost with boards that disagree, and a spike grid, 2.6 m of it pulled out along +y"""
    log(t, (0, -.9, -.1), (.05, -.93, 2.95), .075, .065, TIMBER, 10, rings=2, bow=.02)
    t.rod((.047, -.93, 2.70), (.049, -.93, 2.84), .069, BAND, 10, caps=False)
    t.solid([(a * .08, -.92 + b * .08, z) for a in (-1, 1) for b in (-1, 1) for z in (0, 2.9)])
    for name, z, yaw, off, w, st, tilt in (("b_kommando", 2.52, 24, .24, .92, WHITEP, 3), ("b_dusche", 2.20, -30, -.22, .88, WHITEP, -4), ("b_hunde", 1.90, 12, .20, .84, WHITEP, 2)):
        with t.at(.035, -.92, z, yaw=yaw, roll=tilt):
            s, h = (1 if off > 0 else -1), w / 8 + .025         # pointed board
            with t.on((.078, off, 0), (0, 1, 0), (0, 0, 1)):
                t.plate([(-s * (w / 2 + .03), -h), (s * (w / 2 + .02), -h), (s * (w / 2 + .16), 0), (s * (w / 2 + .02), h), (-s * (w / 2 + .03), h)], .022, TIMBER2, e=.005)
                t.decal(name, (0, 0, .022), (1, 0, 0), (0, 1, 0), w)
                t.bolts([(-off - .02, h * .8), (-off + .02, -h * .8)], .011)
    with t.at(.105, -.92, 1.42):
        with t.on((0, 0, 0), (0, 1, 0), (0, 0, 1)):             # round sign: 5
            t.plate(oval(0, 0, .25, .25, 24), .008, RED, e=.003)
            t.plate(oval(0, 0, .19, .19, 22), .003, WHITE, e=0, z=.008, back=False)
            t.decal("f_tempo5", (0, 0, .0115), (1, 0, 0), (0, 1, 0), .30)
    sign(t, "f_schritt", .115, -.92, 1.02, 0, .86, YELLOW, .012, 1)
    for i in range(9) if t.lod < 2 else ():                     # whitewashed stones round the foot, one has gone for a walk
        a = i * .698
        t.ball((.05 + .42 * math.cos(a) + (.30 if i == 1 else 0), -.92 + .42 * math.sin(a), .035), t.rnd.uniform(.075, .10), S("concrete", (.85, .84, .78), wear=0), 7, squash=(1.1, .9, .75))
    weed(t, .15, -.80, 0, 12, .34)
    weed(t, -.12, -1.05, 0, 10, .28, STRAW)
    _spikes(t, .1, -.25, 2.35)
    t.box(-.20, .40, -.42, -.27, .0, .16, OLIVE, e=.015)        # box it is pulled from
    t.tube([(.1, 2.36, .04), (.1, 2.62, .05), (.03, 2.72, .05), (.17, 2.72, .05), (.1, 2.62, .05)], .010, ROPE, 4)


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
    _spikes(t, .95, -1.5, 1.5)
    for s in (-1, 1):
        sack(t, .40, s * 1.15, .0, 90)
        sack(t, -.40, s * 1.15, .0, 95)
