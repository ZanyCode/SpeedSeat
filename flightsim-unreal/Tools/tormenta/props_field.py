"""Defences, guard posts and the training ground: things that fill the open ground, many of them in rows."""
import math

from kit import (BLACKP, BURLAP, CANVAS, DARK, EARTH, GLASS, GREY, LAMP, LAMPR, OLIVE, PLY, RED, RUBBER, RUST, S, STEEL, V, WHITE, WOOD, WOODP, YELLOW, area2, model,
                 rect, soften)

TIMBER = S("painted_wood", (.30, .245, .175), wear=0)          # grey, sun-bleached wood
TIMBER2 = S("painted_wood", (.225, .17, .11), wear=0)
BAND = S("painted_wood", (.55, .33, .05), wear=0)               # the yellow tops of the obstacle course
CUT = S("plywood", wear=0)                                      # sawn end
ROPE = S("burlap", (.62, .47, .27), wear=0)
GEO = S("canvas", (.46, .38, .25), wear=0)                      # cloth in the baskets
WIRE = S("steel", (.42, .41, .39), wear=0)
RWIRE = S("steel", (.26, .17, .12), wear=0)
LEAF = S("canvas", (.13, .19, .055), wear=0)
STRAW = S("canvas", (.40, .33, .14), wear=0)
THATCH = S("burlap", (.50, .36, .15), wear=0)
SAND = S("plaster", (.60, .47, .29), wear=0)
REDP, WHITEP = S("painted_wood", (.40, .045, .03), wear=0), S("painted_wood", (.66, .63, .55), wear=0)
OLDCONC = S("concrete", (.47, .435, .36), wear=0, scale=.75)
GOLD = S("paint", (.62, .36, .05), wear=0)


# ------------------------------------------------------------ shared pieces
def log(t, a, b, r, r2=None, st=TIMBER, n=9, bow=0.0, rings=1):
    """round timber with the grain along it, bevelled sawn ends; bow = how far its middle is off the line"""
    a, b, r2, rings = V(a), V(b), r if r2 is None else r2, min(rings, 2 - t.lod)
    L, x, m = (b - a).length, (b - a).normalized(), t.seg(n)
    k = 1 / 1.6
    q = [(0, .86), (.02 / L, 1)] if not t.lod else [(0, 1)]
    P = q + [(i / (rings + 1), 1) for i in range(1, rings + 1)] + [(1 - u, f) for u, f in reversed(q)]
    sd = t.rnd.random()
    t.begin()
    with t.on(a, x, x.orthogonal()):
        R = []
        for u, f in P:
            rr, off = (r + (r2 - r) * u) * f, bow * math.sin(math.pi * u)
            R.append([(u * L, rr * math.cos(2 * math.pi * j / m) + off, rr * math.sin(2 * math.pi * j / m)) for j in range(m)])
        per = 2 * math.pi * r * k / m
        for i, (A, B) in enumerate(zip(R[:-1], R[1:])):
            for j in range(m):
                p = (j + 1) % m
                u0, u1 = P[i][0] * L * k + sd, P[i + 1][0] * L * k + sd
                t.poly([A[j], A[p], B[p], B[j]], st, uv=[(u0, j * per), (u0, (j + 1) * per), (u1, (j + 1) * per), (u1, j * per)], smooth=60)
        t.poly(R[0][::-1], CUT.but(shade=.7))
        t.poly(R[-1], CUT.but(shade=.7))
    t.end()


def post(t, x, y, h, r=.075, st=TIMBER, band=True, z=0.0, lean=(0, 0), solid=True):
    """round post with the yellow top of the obstacle course"""
    top = (x + lean[0], y + lean[1], h)
    log(t, (x, y, z), top, r * 1.05, r, st, 9, bow=t.rnd.uniform(-.012, .012))
    if band and t.lod < 2:
        d = V(top) - V((x, y, z))
        u = d.normalized()
        t.rod(V(top) - u * .30, V(top) - u * .13, r * 1.03, BAND, 9, caps=False)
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
        t.rod(c - x * w / 2, c + x * w / 2, r + .008, ROPE, 8, caps=False)
        return
    with t.on(c, x, x.orthogonal()):
        P = [((-.5 + i / (n * 7)) * w, (r + .008) * math.cos(i * math.pi / 3.5), (r + .008) * math.sin(i * math.pi / 3.5)) for i in range(n * 7 + 1)]
        t.tube(P, .009, ROPE, 3)


def sack(t, x, y, z, yaw=0, L=.60, W=.34, H=.19, st=BURLAP, nu=5, nv=6):
    """filled sandbag with few triangles, for walls of many"""
    r = t.rnd
    st = st.but(col=tuple(c * r.uniform(.80, 1.12) for c in st.col))
    nu, nv = ((nu, nv), (2, 4), (1, 4))[t.lod]
    ph = r.uniform(0, 6)
    with t.at(x, y, z, yaw=yaw + r.uniform(-4, 4), roll=r.uniform(-4, 4)):
        R = []
        for i in range(nu + 1):
            u = -1 + 2 * i / nu
            f = max(.45, (1 - abs(u) ** 3.2) ** .5) if t.lod < 2 else .9
            ring = []
            for j in range(nv):
                a = 2 * math.pi * (j + .5) / nv
                c, s = math.cos(a), math.sin(a)
                q = (abs(c) ** 3 + abs(s) ** 3) ** (-1 / 3) * (1 + .05 * math.sin(3 * a + ph + 3 * u))
                ring.append((u * L / 2, q * c * W / 2 * (.6 + .4 * f), H / 2 + q * s * H / 2 * f - .015 * (1 - u * u) * (s > 0)))
            R.append(ring)
        t.loft(R, st, smooth=80)


def inner(t, prof, st, n, **k):
    """inside of a hollow turned body; prof runs from the rim inwards or from the bottom to the rim, towards smaller positions"""
    w = [p[1] for p in prof]
    t.turn([(0, min(w) - .001)] + prof if prof[0][0] == 0 else prof + [(0, max(w) + .001)], st, n, caps=False, **k)


def weed(t, x, y, z, n=9, h=.22, st=LEAF):
    """tuft of grass: bent blades with both sides"""
    if t.lod == 2:
        return
    t.begin()
    for i in range(0, n, 1 + t.lod):
        a, k = i * 2.4 + t.rnd.random(), t.rnd.uniform(.5, 1.1)
        c, s, w = math.cos(a), math.sin(a), .0075
        p = [(x - s * w, y + c * w, z), (x + s * w, y - c * w, z)]
        m = [(x + c * h * .16 * k + s * w * .8, y + s * h * .16 * k - c * w * .8, z + h * .62 * k), (x + c * h * .16 * k - s * w * .8, y + s * h * .16 * k + c * w * .8, z + h * .62 * k)]
        e = (x + c * h * .48 * k, y + s * h * .48 * k, z + h * .95 * k)
        for q in ([*p, *m], [m[1], m[0], e]):
            t.poly(q, st)
            t.poly(q[::-1], st)
    t.end()


def heap(t, x, y, rx, ry, h, st=EARTH, z=-.03, nu=10, nv=3, power=1.6):
    """loose soil at the foot of something, thin towards its rim"""
    if t.lod == 2:
        return
    ph = t.rnd.uniform(0, 6)

    nu = t.seg(nu)

    def ring(v):
        A = [2 * math.pi * i / nu for i in range(nu)]
        q = [(1 - v) * (1 + .13 * math.sin(3 * a + ph) + .07 * math.sin(7 * a + ph * 2)) for a in A]
        return [(x + rx * k * math.cos(a), y + ry * k * math.sin(a), z + h * (1 - (1 - v) ** power)) for a, k in zip(A, q)]
    t.loft([ring(i / (nv + .4)) for i in range(nv + 1)], st, smooth=80, caps=(False, True))


def strand(t, pts, r=.006, st=WIRE, n=3):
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
    return b * (1 - (2 * u - 1) ** 2) ** .8 * (v ** .5 * (1 - v) ** .45 * 1.75) * (1 + .25 * math.sin(sd * 3.1 + u * 4 + v * 3)) + .012 * math.sin(u * 9 + sd) * math.sin(v * 8 + sd) * (1 - (2 * u - 1) ** 2)


def _basket_side(t, p, q, z0, z1, sd):
    """cloth between two corners (outside on the right of p -> q), bulging, with the wire mesh over it"""
    p, q = V((*p, 0)), V((*q, 0))
    d = (q - p).normalized()
    n = V((d.y, -d.x, 0))
    at = lambda u, v, o=0: p.lerp(q, u) + V((0, 0, z0 + (z1 - z0) * v)) + n * (_bulge(u, v, sd) + o)      # noqa: E731
    t.grid(at, 4, 5, GEO.but(col=tuple(c * (.92 + .16 * ((sd * .37) % 1)) for c in GEO.col)), smooth=70)
    if t.lod == 2:
        return
    k = (.8, .5)[t.lod]                                         # its inner side above the filling
    t.grid(lambda u, v: at(1 - u, k).lerp(at(1 - u, 1), (.55, .8)[t.lod] * (1 - v) + v) - n * .03, 4, 1, GEO.dark(.6), smooth=70)

    def strip(P, s):                                            # a wire as a small roof on the cloth
        for A, B in zip(P[:-1], P[1:]):
            m = n * .010
            for f in ([A - s, B - s, B + m, A + m], [A + m, B + m, B + s, A + s]) if t.lod == 0 else ([A - s + m, B - s + m, B + s + m, A + s + m],):
                t.poly(f, WIRE, smooth=0)
    m, h = (4, 5) if t.lod == 0 else (2, 2)
    t.begin()
    for i in range(1, 6):
        strip([at(u / m, i / 6, .001) for u in range(m + 1)], V((0, 0, .005)))
    for i in range(1, 6):
        strip([at(i / 6, v / h, .001) for v in range(h + 1)][::-1], d * .005)
    t.end()


def _basket_row(t, x0, n, z0, h, w, sd, ends=(True, True)):
    """n baskets of 1 m along x from x0, w deep, filled"""
    z1, W = z0 + h, w / 2
    for i in range(n):
        a, b = x0 + i, x0 + i + 1
        _basket_side(t, (a, -W), (b, -W), z0, z1, sd + i)
        _basket_side(t, (b, W), (a, W), z0, z1, sd + i + 7)
    if ends[0]:
        _basket_side(t, (x0, W), (x0, -W), z0, z1, sd + 20)
    if ends[1]:
        _basket_side(t, (x0 + n, -W), (x0 + n, W), z0, z1, sd + 21)

    def soil(u, v):                                             # the same height at both ends of a row, so that pieces fit
        x, y = u * n, (2 * v - 1)
        m = (1 - y ** 4)
        i = min(n - 1, int(x))
        q = x - i
        w = W - .012 + .9 * _bulge(q if y < 0 else 1 - q, .94, sd + i + (0 if y < 0 else 7))      # follows the bulging cloth
        e = .9 * _bulge(v, .94, sd + 20) * ((u == 1 and ends[1]) - (u == 0 and ends[0]))
        return (x0 + x + e, y * w, z1 - .07 + m * (.055 + .05 * math.sin(2 * math.pi * x / n + 1) * math.sin(math.pi * u) + .06 * math.sin(math.pi * u) ** .5 + .035 * math.sin(2 * math.pi * x + y * 3) * abs(math.sin(math.pi * x))))
    t.grid(soil, n * 4, 5, EARTH, smooth=80)
    for s in (-1, 1):                                           # cloth folded over the top wire
        t.tube([(x0 + i / 2, s * (W + (.012 if i % 2 else -.004)), z1 + (.012 * math.sin(i * 2.3 + sd) if 0 < i < 2 * n else 0)) for i in range(2 * n + 1)], .026, GEO.dark(.85), 5)
    for k, e in enumerate(ends):                                # the same over the closed ends
        if e:
            t.tube([(x0 + n * k, -W + w * i / 2, z1 + (.010 if i == 1 else 0)) for i in range(3)], .024, GEO.dark(.85), 5)
    for i in range(n + 1):                                      # coil springs that join the panels
        for s in (-1, 1):
            if t.lod == 0:
                m = 10
                t.tube([(x0 + i + .018 * math.cos(k * 2.3), s * (W + .004) + .018 * math.sin(k * 2.3), z0 + h * k / m) for k in range(m + 1)], .008, WIRE, 3)


def _spill(t, x, y, z, s, w=.55, drop=.42):
    """soil running over the edge at (x, y, z) towards side s of y"""
    path = [(-.28, .015), (-.10, .055), (.02, .045), (.10, -.07), (.135, -.22), (.115, -.34)]

    def fn(u, v):
        k = v * 5
        i = min(4, int(k))
        o, h = (path[i][j] + (path[i + 1][j] - path[i][j]) * (k - i) for j in (0, 1))
        m = math.sin(math.pi * u) ** .6
        return (x + s * (.5 - u) * -w * (1 - .45 * v) + .03 * math.sin(v * 7), y + s * (o * (1 if o < 0 else m) + (m - 1) * .07), z + h * (drop / .34 if h < 0 else m))
    t.grid(fn, 6, 7, EARTH, smooth=80)


@model(3.0)
def basket_wall(t):
    """row of earth-filled wire baskets, 3 m long (x) and 1.1 m deep, 1.4 m high; pieces continue at x = +-1.5, corner: basket_corner"""
    _basket_row(t, -1.5, 3, -.02, 1.42, 1.06, 1)
    _spill(t, -.55, -.53, 1.40, -1, .62)
    _spill(t, .85, .53, 1.40, 1, .8, .55)
    heap(t, -.6, -.66, .55, .30, .13)
    heap(t, .9, .68, .70, .34, .17)
    weed(t, .45, -.20, 1.44, 8, .30)
    weed(t, -1.0, .25, 1.45, 6, .22, STRAW)
    t.solid([(x, y, z) for x in (-1.5, 1.5) for y in (-.58, .58) for z in (0, 1.45)])


@model(3.0)
def basket_wall_b(t):
    """high row of baskets, 3 m long: a second row on two thirds of the depth, 2.2 m high; continues at x = +-1.5"""
    _basket_row(t, -1.5, 3, -.02, 1.22, 1.30, 3)
    _basket_row(t, -1.5, 3, 1.20, 1.0, .80, 9)
    _spill(t, .5, -.40, 2.20, -1, .7, .6)
    _spill(t, -.9, .65, 1.20, 1, .7, .5)
    heap(t, -.9, .78, .6, .30, .14)
    weed(t, .9, .55, 1.20, 8, .3)
    weed(t, -.3, 0, 2.28, 8, .28)
    t.solid([(x, y, z) for x in (-1.5, 1.5) for y in (-.7, .7) for z in (0, 1.25)])
    t.solid([(x, y, z) for x in (-1.5, 1.5) for y in (-.45, .45) for z in (1.2, 2.25)])


@model(2.6)
def basket_corner(t):
    """corner of the basket wall: its rows continue at x = 1.5 (along x) and at y = 1.5 (along y), 1.4 m high"""
    _basket_row(t, -.53, 2, -.02, 1.42, 1.06, 5, ends=(True, True))
    with t.at(0, .53, 0, yaw=90):
        _basket_row(t, 0, 1, -.02, 1.42, 1.06, 12, ends=(False, True))
    _spill(t, .95, .53, 1.40, 1, .6)
    heap(t, 1.0, .72, .42, .34, .15)
    heap(t, -.60, -.62, .55, .40, .16)
    bucket(t, .78, .92, 0, fill=EARTH)
    shovel(t, (.70, 1.25, .01), (.50, 1.05, 1.12))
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
        R.append([(x, y * (1 - i * 3), z) for y, z in ((-.30 + d, b), (.30, b), (.30, max(.08, b + .01)), (.14, .33), (.088, .775), (.062 - c * .3, .81 - c), (-.062, .81 - c * .45), (-.088, .775 - c * .2), (-.14, .33), (-.30 + d * .7, max(.08, b + .01)))])
    t.loft(R, OLDCONC, smooth=28)
    t.prism([(.99, .12), (1.03, .15), (1.03, .52), (.99, .55)], -.03, .03, OLDCONC, e=.008)
    with t.on((-1.002, 0, 0), (0, -1, 0), (0, 0, 1)):
        t.plate(rect(-.04, .04, .10, .58), .003, OLDCONC.but(shade=.3), e=0)
    for s in t.sides():
        t.decal("stripes_rw", (0, .1135, .555), (-1, 0, 0), (0, -.052, .442), 1.86, .34)
    for x in (-.52, .52):
        t.tube([(x - .065, 0, .79), (x - .06, 0, .86), (x + .06, 0, .865), (x + .065, 0, .79)], .010, RUST, 5, bend=.03)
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
    for i in range(3):
        d, n = E[i], E[(i + 1) % 3]
        o = c + n * .078
        ibeam(t, o - d * L, o + d * L, n, .15, .14)
        t.solid([o + d * L * k + E[(i + j) % 3] * q * .08 for k in (-1, 1) for j in (1, 2) for q in (-1, 1)])
        # gusset with bolts on the joint
        with t.on(c + n * .158 + d * .0, d, E[(i + 2) % 3]):
            t.plate([(-.17, -.17), (.17, -.17), (.17, .05), (.05, .17), (-.17, .17)], .012, RUST, e=.004)
            t.bolts([(-.12, -.12), (.12, -.12), (-.12, .12), (0, 0)], .016)
    for k in range(3):
        heap(t, *(c + E[(k + 1) % 3] * .078 - E[k] * L).xy, .20, .17, .09)
    o = c + E[1] * .078 + E[0] * .72 + E[1] * .076
    for j, st in ((0, RED), (.17, S("canvas", (.5, .5, .46), wear=0))):
        sock(t, o + E[0] * (j - .05), st)


def sock(t, p, st):
    """a sock hanging over an edge at p"""
    if t.lod == 2:
        return
    p = V(p)
    t.loft([[p + V(((a * w) + dx, b * .014 + dy, z)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))][::-1] for z, w, dx, dy in ((.012, .045, 0, 0), (-.10, .045, 0, .012), (-.17, .05, .015, .016), (-.215, .065, .05, .02), (-.245, .04, .085, .02))], st, smooth=60)


@model(3.0)
def hedgehog_b(t):
    """wooden rider: crossed pointed stakes on a beam, 3 m, with wire"""
    log(t, (-1.5, 0, .72), (1.5, 0, .72), .09, .08, rings=2)
    for i in range(6):
        x = -1.25 + .5 * i
        for s in (-1, 1):
            a, b = V((x + s * .06, -s * .62, 0)), V((x + s * .06, s * .58, 1.42))
            log(t, a, b, .045, .038, TIMBER2, 7)
            d = (b - a).normalized()
            if t.lod < 2:
                t.rod(b - d * .005, b + d * .16, .036, CUT, 7, r2=.004)
        lash(t, (x, 0, .72), (1, 0, 0), .09, .09, 3)
    for y, z in ((-.5, 1.26), (.5, 1.26), (0, 1.0)):
        barbed(t, [(-1.3 + .26 * i, y + .02 * math.sin(i), z + .03 * math.sin(i * 2)) for i in range(11)])


def barbed(t, P, every=.22, r=.006, st=RWIRE):
    """wire with barbs (LOD 0)"""
    strand(t, P if t.lod < 2 else [P[0], P[-1]], r, st)
    if t.lod:
        return
    t.begin()
    acc = 0
    for a, b in zip(P[:-1], P[1:]):
        a, b = V(a), V(b)
        L = (b - a).length
        while acc < L:
            c, d = a.lerp(b, acc / L), (b - a).normalized()
            for w in (d.orthogonal(), d.cross(d.orthogonal())):
                q = [c - w * .032 + d * .010, c + d * .004, c + w * .032 - d * .010, c - d * .004]
                t.poly(q, st)
                t.poly(q[::-1], st)
            acc += every
        acc -= L
    t.end()


def _tooth(t, x, y, w, h, yaw=0, tilt=0, st=OLDCONC, sd=0):
    """truncated pyramid, cast in two steps, edges broken"""
    with t.at(x, y, -.05, yaw=yaw, pitch=tilt):
        R, few = [], ((0, 1, 2, 3, 4, 5, 6), (0, 1, 2, 6), (0, 1, 6))[t.lod]
        for i, (z, k) in enumerate(((0, 1), (.20, 1), (.225, .90), (.55, .68), (.80, .515), (.965, .405), (1, .36))):
            if i not in few:
                continue
            a = w / 2 * k
            o = soften(rect(-a, a, -a, a), .05 * (1 if i < 6 else .8), 1) if t.lod < 2 else rect(-a, a, -a, a)
            R.append([(p + .014 * math.sin(j * 2.7 + i * 1.3 + sd), q + .014 * math.cos(j * 1.9 + i * 2.1 + sd), z * h - (.07 if j == int(sd * 3) % 8 and i in (4, 5) else 0)) for j, (p, q) in enumerate(o)])
        t.loft(R, st, smooth=25)
        t.tube([(-.07, .02, h - .02), (-.06, .02, h + .07), (.06, 0, h + .08), (.07, 0, h - .02)], .011, RUST, 5, bend=.04)
        t.solid([p for r in (R[0], R[1], R[-1]) for p in r])


@model(3.9)
def dragon_teeth(t):
    """group of three concrete teeth against vehicles, 3.8 m along x, for rows with 1.3 m between the teeth"""
    _tooth(t, -1.30, .10, 1.10, .98, 4, 0, sd=1)
    _tooth(t, .02, -.14, 1.06, 1.06, -7, 0, OLDCONC.but(shade=.9), sd=2.3)
    _tooth(t, 1.32, .08, 1.12, .92, 11, 9, sd=4.1)
    heap(t, -1.3, .1, .78, .74, .09)
    heap(t, 0, -.14, .74, .72, .08)
    heap(t, 1.4, .08, .80, .76, .14)
    for x, y in ((-.68, .48), (.62, -.60), (1.95, -.3), (-1.95, -.25)):
        weed(t, x, y, 0, 8, .30, STRAW if x < 0 else LEAF)
    t.decal("n1", (-1.33, -.318, .53), (1, .07, 0), (0, .36, .93), .2)


@model(3.9)
def dragon_teeth_b(t):
    """the same group at the dentist: one tooth has a gold crown, and the brush stands ready"""
    _tooth(t, -1.30, .10, 1.10, .98, 4, 0, sd=1)
    _tooth(t, .02, -.14, 1.06, 1.06, -7, 0, OLDCONC.but(shade=.9), sd=2.3)
    _tooth(t, 1.34, .05, 1.08, .94, 11, 0, GOLD, sd=4.1)
    heap(t, -1.3, .1, .78, .74, .09)
    heap(t, 1.34, .05, .76, .74, .07)
    for s in (-1, 1):
        t.decal("f_zahn", (-1.31 - s * .005, .10 - s * .405, .56), (s, .07 * s, 0), (0, s * .36, .93), .46)
    # brush of 1.9 m, leaning on the middle tooth
    a, b = V((.50, .98, .03)), V((.16, -.02, 1.52))
    with t.on(a, b - a, (1, .3, 0)):
        k = (1, 2, 4)[t.lod]
        t.loft([[(1.86 * i / 12, p, q + .05 * math.sin(i / 12 * 5)) for p, q in (soften(rect(-w, w, -.026, .026), .018, 1) if t.lod == 0 else rect(-w, w, -.026, .026))] for i, w in ((j, .045 + .018 * math.cos(j * 1.05) + (.03 if j > 9 else 0)) for j in range(0, 13, k))], S("plastic", (.50, .05, .04), wear=0), smooth=60)
        if t.lod:
            t.box(1.39, 1.82, -.06, .06, -.155, -.005, S("canvas", (.55, .60, .62), wear=0))
        for i in range(6) if t.lod == 0 else ():
            for j in (-1, 0, 1):
                x = 1.42 + .075 * i
                t.box(x - .028, x + .028, j * .042 - .018, j * .042 + .018, -.16 + .012 * (i % 2), -.005, S("canvas", (.62, .64, .62) if j else (.16, .36, .55), wear=0), e=.006)


@model(3.6)
def dragon_teeth_c(t):
    """three cast four-legged breakwater blocks, 1.5 m, for the shore"""
    def tetra(x, y, z, yaw, pitch, roll, s=1.0):
        with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll, scale=s):
            for d in ((0, 0, 1), (.943, 0, -.333), (-.471, .816, -.333), (-.471, -.816, -.333)):
                d = V(d)
                with t.on((0, 0, 0), d, d.orthogonal()):
                    t.turn([(.30, .10), *([(.255, .42)] if t.lod == 0 else []), *([(.20, .76)] if t.lod < 2 else []), (.175, .80), (0, .80)], OLDCONC, 14, axis="x", caps=False, smooth=40)
    tetra(-.95, 0, .33, 20, 0, 0)
    tetra(.95, .15, .33, 75, 0, 0)
    tetra(.05, .05, 1.0, 50, 180, 12, .95)


# ------------------------------------------------------------ wire
def _picket(t, x, y, h=1.25, lean=(0, 0)):
    """screw picket: bar with eyes for the wire"""
    q = lambda z: (x + lean[0] * z / h, y + lean[1] * z / h, z)      # noqa: E731
    t.rod((x, y, 0), q(h), .014, RUST, 6)
    for z in (h * .36, h * .68, h - .05) if t.lod == 0 else ():
        p = q(z)
        t.tube([(p[0] + .035 * math.cos(a), p[1] + .012 * a / 6.3, p[2] + .035 * math.sin(a)) for a in (i * math.pi / 3 for i in range(7))], .008, RUST, 4)


def _coil(t, x0, x1, y, z, r, turns, n=13, st=WIRE, sag=.05, barb=True):
    """loose helix that begins and ends at its lowest point"""
    turns, n = ((turns, n), (max(3, round(turns * .6)), 9), (max(2, round(turns * .36)), 5))[t.lod]
    P = []
    for i in range(turns * n + 1):
        u = i / (turns * n)
        a = -math.pi / 2 + 2 * math.pi * turns * u
        k = 1 + .05 * math.sin(u * 23) * math.sin(math.pi * u)
        P.append((x0 + (x1 - x0) * u + .05 * math.sin(a * 1.0 + 1.6), y + r * k * math.cos(a), z + r + r * k * math.sin(a) - sag * abs(math.sin(2 * math.pi * u))))
    strand(t, P, (.006, .008, .013)[t.lod], st)
    if t.lod == 0 and barb:
        t.begin()
        for i in range(0, len(P) - 1, 2):
            a, b = V(P[i]), V(P[i + 1])
            d = (b - a).normalized()
            w = d.cross(V((1, 0, 0))).normalized()
            for q in ([a - w * .03, a + d * .012, a + w * .03], [a - V((.03, 0, 0)), a + d * .012, a + V((.03, 0, 0))]):
                t.poly(q, st)
                t.poly(q[::-1], st)
        t.end()


@model(4.0)
def wire_coil(t):
    """barbed wire obstacle: one coil of 0.95 m on screw pickets, 4 m along x; pieces continue at x = +-2, end: wire_end"""
    _coil(t, -2, 2, 0, .0, .47, 17)
    for x in (-1.0, 1.0):
        _picket(t, x, 0, 1.18, (.05 * x, .03))
    for z in (.42, .80, 1.10):
        barbed(t, [(-2, 0, z), (-1, .02, z + .02), (0, .01, z - .035), (1, .02, z + .01), (2, 0, z)], .3)


@model(1.6)
def wire_end(t):
    """end of a wire_coil row, 1.2 m: the coil is staked down, with a warning sign; the row goes on at x = -0.6 (yaw 180 for the other end)"""
    _coil(t, -.6, .30, 0, 0, .47, 4)
    _picket(t, .32, 0, 1.18, (.06, 0))
    for z in (.42, .80, 1.10):
        barbed(t, [(-.6, 0, z), (.33, .0, z)], .3)
    for s in (-1, 1):
        t.tube([(.36, 0, 1.12), (.95, s * .28, .05)], .005, WIRE, 3)
        t.rod((.99, s * .30, -.05), (.93, s * .27, .16), .014, RUST, 6)
    sign(t, "warn_tri", .37, 0, .72, 0, .30, WHITEP, .012, 6)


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
        t.turn([(.150, .0), (.138, .02), (.130, .07), (.100, .125), (.05, .155), (0, .162)], st, 14, caps=False, smooth=70)
        inner(t, [(0, .145), (.09, .11), (.122, .06), (.142, .0), (.150, 0)], DARK.but(shade=.5), 14)


def boot(t, x, y, z, yaw=0, pitch=0, roll=0, st=S("plastic", (.10, .055, .03), wear=0)):
    """army boot standing on its sole, toe towards +x of its frame"""
    if t.lod == 2:
        return
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll):
        def ring(q, z0, w, h):
            return [(q, w * math.cos(a), z0 + h * (.5 + .5 * math.sin(a))) for a in (i * math.pi / 4 for i in range(8))]
        t.loft([ring(-.12, .02, .034, .09), ring(-.05, .02, .040, .10), ring(.04, .02, .042, .10), ring(.11, .02, .046, .075), ring(.165, .02, .030, .05)], st, smooth=70)
        t.loft([[(-.055 + .070 * k * math.cos(a), .042 * k * math.sin(a), h) for a in (i * math.pi / 4 for i in range(8))] for h, k in ((.05, 1), (.16, .92), (.27, 1.08), (.275, .92), (.20, .80))], st, smooth=70, caps=(False, True))
        t.plate([(-.125, -.036), (.02, -.036), (.10, -.048), (.16, -.036), (.18, 0), (.16, .036), (.10, .048), (.02, .036), (-.125, .036)], .024, RUBBER, e=.004)


def net(t, fn, nu, nv, r=.013, k=6):
    """rope net on the surface fn(u, v): nu and nv lines"""
    r = r * (1, 1.25, 2)[t.lod]
    nu, nv, k = ((nu, nv, k), (nu // 2 + 1, nv // 2 + 1, k // 2), (nu // 4 + 1, nv // 4 + 1, 2))[t.lod]
    for i in range(nu):
        t.tube([fn(i / (nu - 1), j / k) for j in range(k + 1)], r, ROPE, 3)
    for j in range(nv):
        t.tube([fn(i / k, j / (nv - 1)) for i in range(k + 1)], r, ROPE, 3)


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
    for i, y in enumerate((-1.25, .05, 1.3)):                   # climbing ropes with knots
        lash(t, (.02, y, H + .05), (0, 1, 0), .09, .08, 3)
        e = (.0, .5, 0)[i]
        P = [(.115, y, H + .02), (.14, y + .01, 2.2), (.13, y - .015, 1.3), (.15 + e * .2, y + .02, .25), (.20 + e, y + .10 * (i - 1), .025), (.42 + e, y + .06, .02)]
        t.tube(P, .018, ROPE, 5)
        for z in (2.55, 2.1, 1.65, 1.2, .75):
            t.ball((.137, y, z), .036, ROPE, 6, squash=(1, 1, .9))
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
    helmet(t, -.09, -W + .12, H + .25, yaw=20, roll=8)
    boot(t, .32, -1.55, 0, 200)
    for y, z, w in ((-1.15, .75, .7), (.0, .95, .6), (1.35, .6, .75)):
        t.decal("grime", (.049, y, z), (0, 1, 0), (0, 0, 1), w)
    weed(t, .15, .9, 0, 8, .22)


@model(5.0)
def rope_net(t):
    """obstacle 2: net over a frame of crossed logs, 4.4 m wide (y), 3.7 m high, climbed from +X over to -X"""
    H, W, B = 3.45, 2.2, 1.55
    for y in (-W, W):
        for s in (-1, 1):
            o = .075 * s
            k = .18
            log(t, (s * B, y + o, 0), (-s * k, y + o, H + .32), .095, .08, rings=2, bow=.02)
            d = (V((-s * k, y + o, H + .32)) - V((s * B, y + o, 0))).normalized()
            p = V((-s * k, y + o, H + .32))
            t.rod(p - d * .28, p - d * .11, .084, BAND, 9, caps=False)
            t.solid([(s * B + a, y + b, 0) for a in (-.1, .1) for b in (-.15, .15)] + [(a, y + b, H) for a in (-.1, .1) for b in (-.15, .15)])
        log(t, (-1.12, y - .17 * (1 if y > 0 else -1), .78), (1.12, y - .17 * (1 if y > 0 else -1), .78), .06, .055, TIMBER2)
        lash(t, (0, y, H - .07), (0, 1, 0), .13, .16, 4)
        for s in (-1, 1):
            heap(t, s * B, y, .28, .28, .10)
    log(t, (0, -W - .35, H + .11), (0, W + .35, H + .13), .10, .09, TIMBER, 10, rings=2)
    for s in (-1, 1):
        log(t, (s * (B + .02), -W - .2, .12), (s * (B + .02), W + .2, .12), .07, .065, TIMBER2)

        def fn(u, v):
            q = math.sin(math.pi * v) * (.10 + .14 * math.sin(math.pi * u)) + .02 * math.sin(u * 17 + v * 5)
            return (s * (.10 + (B - .07) * (1 - v)) - s * q * .8, (-W + .18 + (2 * W - .36) * u) * (1 - .03 * math.sin(math.pi * v)), .14 + H * v - q * .5)
        net(t, fn, 13, 11)
        t.solid([(s * x + o, y, z) for x, z in ((B - .05, .1), (.05, H)) for y in (-W, W) for o in (-.03, .03)])
        if t.lod == 0:
            for i in range(13):
                p = fn(i / 12, 1)
                t.tube([(p[0], p[1], p[2]), (s * .108, p[1], H + .13), (0, p[1], H + .225), (-s * .05, p[1] + .02, H + .21)], .013, ROPE, 3)
    sign(t, "n2", 1.13, W + .09, 1.18, 0, .26, YELLOW)


@model(5.6)
def monkey_bars(t):
    """obstacle 3: bars to swing along, 5 m along x, rising to 2.75 m in the middle; a glove did not make it"""
    R = lambda x: 2.70 - .50 * (x / 2.5) ** 2      # noqa: E731
    for x in (-2.5, 0, 2.5):
        for s in (-1, 1):
            post(t, x, s * .62, R(x) + .30, .08, lean=(0, 0))
            if x:
                log(t, (x - .95 * (1 if x > 0 else -1), s * .62, 0), (x - .05 * (1 if x > 0 else -1), s * .62, 1.5), .05, .045, TIMBER2, 7)
            heap(t, x, s * .62, .22, .22, .08, nv=2)
        lash(t, (x, .62, R(x)), (0, 0, 1), .085, .10, 3)
        lash(t, (x, -.62, R(x)), (0, 0, 1), .085, .10, 3)
    for s in (-1, 1):
        for a, b in ((-2.72, .12), (-.12, 2.72)):
            log(t, (a, s * .50, R(a)), (b, s * .50, R(b)), .062, .055, TIMBER, 8, bow=0)
    for i in range(0, 13, 1 if t.lod < 2 else 2):
        x = -2.3 + i * 4.6 / 12
        q = abs(x)
        z = R(2.72) + (R(.0) - R(2.72)) * (2.72 - q) / 2.72
        t.rod((x, -.57, z + .02), (x, .57, z + .02), .019, STEEL.but(col=(.40, .36, .32)), 7)
    for s in (-1, 1):                                           # steps
        for k, h in ((0, .62), (1, .30)):
            x = s * (2.62 + .30 * k)
            for y in (-.32, .32) if t.lod < 2 else ():
                log(t, (x, y, 0), (x, y, h), .055, n=7)
            t.box(x - .13, x + .13, -.50, .50, h, h + .05, TIMBER2, e=.008, skip=under(t))
            t.solid([(x + a, b, z) for a in (-.13, .13) for b in (-.5, .5) for z in (0, h + .05)])
    glove(t, (.19, .18, R(.3) - .03))
    sign(t, "n3", 2.59, -.62, 1.55, 0, .26, YELLOW)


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


def _trestle(t, x, y, h, yaw, r=.07):
    """two crossed logs that carry a beam at height h"""
    with t.at(x, y, 0, yaw=yaw):
        for s in (-1, 1):
            log(t, (s * .05, s * (h * .55 + .12), -.02), (s * .05, -s * .30, h + .28), r, r * .9, TIMBER2, 8)
        lash(t, (0, 0, h - .10), (1, 0, 0), .10, .16, 3)


@model(6.4)
def balance_beams(t):
    """obstacle 4: three beams in a zigzag, 6 m along x, 0.5 to 1.0 m high, with a step at each end"""
    P = [(-3.0, -.55, .50), (-1.05, .62, .72), (.95, -.60, .95), (3.0, .45, .60)]
    for i in range(3):
        a, b = V(P[i]), V(P[i + 1])
        d = (b - a).normalized()
        log(t, a - d * .22, b + d * .22, .115, .10, TIMBER, 11, rings=2, bow=.02)
        n = d.cross(V((0, 0, 1))).normalized()
        t.solid([p + n * s * .09 + V((0, 0, z)) for p in (a, b) for s in (-1, 1) for z in (-.1, .1)])
        for u in range(8) if t.lod == 0 else ():                # notches of worn grip, rope wound round one beam
            if i == 1:
                q = a.lerp(b, .36 + u * .04)
                lash(t, q, d, .104, .08, 2)
    for i, (x, y, z) in enumerate(P):
        d = V(P[min(i + 1, 3)]) - V(P[max(i - 1, 0)])
        _trestle(t, x, y, z - .04, math.degrees(math.atan2(d.y, d.x)))
    for x, y, h in ((-3.45, -.80, .28), (3.45, .62, .30)):     # stumps to step up
        log(t, (x, y, -.02), (x, y, h), .17, .16, TIMBER2, 12)
        heap(t, x, y, .28, .28, .06, nv=2)
    sign(t, "n4", -3.0, -1.13, .62, 180, .26, YELLOW)
    post(t, -2.95, -1.13, .95, .05, band=True, solid=False)
    weed(t, .9, -.9, 0, 9, .3)
    weed(t, -1.2, 1.1, 0, 9, .24, STRAW)
    boot(t, .25, .35, 0, 120, 0, 90)


@model(6.0)
def balance_beams_b(t):
    """obstacle 4: a log that swings on ropes between two frames, 5 m along x, log 0.55 m high"""
    for s in (-1, 1):
        for q in (-1, 1):
            log(t, (s * 2.05 + q * .05, q * 1.10, 0), (s * 2.05 + q * .05, -q * .20, 2.75), .08, .07, TIMBER, 9, bow=.01)
            p, d = V((s * 2.05 + q * .05, -q * .20, 2.75)), V((0, -q * 1.3, 2.75)).normalized()
            t.rod(p - d * .28, p - d * .11, .074, BAND, 9, caps=False)
            heap(t, s * 2.05, q * 1.10, .24, .24, .09, nv=2)
            t.solid([(s * 2.05 + a, q * 1.1 + b, 0) for a in (-.1, .1) for b in (-.1, .1)] + [(s * 2.05 + a, b, 2.4) for a in (-.1, .1) for b in (-.1, .1)])
    log(t, (-2.45, 0, 2.47), (2.45, 0, 2.46), .085, .075, TIMBER, 10, rings=2)
    for s in (-1, 1):
        lash(t, (s * 2.05, 0, 2.43), (1, 0, 0), .13, .22, 4)
    with t.at(0, 0, 0, yaw=5):
        log(t, (-2.0, 0, .52), (2.0, 0, .58), .13, .115, TIMBER2, 12, rings=2, bow=.0)
        t.solid([(x, y, z) for x in (-2, 2) for y in (-.1, .1) for z in (.44, .69)])
    c = math.radians(5)
    for s in (-1, 1):
        for q in (-1, 1):
            x = s * 1.35
            bx, by = x * math.cos(c), x * math.sin(c)
            z = .55 + .02 * s
            t.tube([(x + q * .03, q * .02, 2.56), (x, q * .095, 2.44), (bx, by + q * .145, z + .05), (bx, by + q * .10, z - .13), (bx, by, z - .155)], .020, ROPE, 5)
        lash(t, (s * 1.35, 0, 2.465), (1, 0, 0), .085, .10, 3)
        for k, h in ((0, .42), (1, .22)):
            x = s * (2.42 + .36 * k)
            log(t, (x, 0, -.02), (x, 0, h), .165, .155, TIMBER2, 11)
            heap(t, x, 0, .24, .24, .05, nv=2)
    sign(t, "n4", 2.15, .50, 1.55, 0, .26, YELLOW)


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

    def sand(u, v):
        x, y = -X + 2 * X * u, -Y + 2 * Y * v
        c = .38 * math.sin(x * 1.15)                            # the furrow of everybody before you
        g = math.exp(-((y - c) / .36) ** 2)
        return (x, y, .150 - .125 * g + .060 * math.exp(-((abs(y - c) - .55) / .2) ** 2) + .018 * math.sin(x * 7 + y * 3) * math.sin(y * 6 - x))
    t.grid(sand, 24, 14, SAND, smooth=80)
    xs = [-2.55, -1.5, -.5, .5, 1.5, 2.55]
    for i, x in enumerate(xs):
        for s in (-1, 1):
            log(t, (x, s * 1.30, 0), (x + .02, s * 1.32, .62), .038, .034, TIMBER2, 7)
            t.rod((x + .02, s * 1.32, .50), (x + .02, s * 1.32, .60), .037, BAND, 7, caps=False)
        barbed(t, hang((x + .02, -1.32, .50), (x + .02, 1.32, .50), .035, 4), .3)
    for i, (a, b) in enumerate(zip(xs[:-1], xs[1:])):
        s = 1 if i % 2 else -1
        barbed(t, hang((a + .02, s * 1.32, .55), (b + .02, -s * 1.32, .55), .03, 3), .3)
    for s in (-1, 1):
        barbed(t, [(x + .02, s * 1.335, .47 - .03 * (i % 2)) for i, x in enumerate(sorted(xs + [-2, -1, 0, 1, 2]))], .3)
    _tins(t, (-.48, -.45, .48))
    _tins(t, (1.52, .5, .48))
    helmet(t, -.95, .72, .12, 30, 6)
    sign(t, "n5", X + .02, 1.62, .80, 0, .26, YELLOW)
    post(t, X - .03, 1.62, 1.05, .05, solid=False)
    t.solid([(x, y, z) for x in (-X, X) for y in (-Y, Y) for z in (0, .1)])


def tyre(t, x, y, z, r=.42, w=.24, yaw=0, pitch=0, roll=0, n=20, paint=None):
    """old tyre lying on its side, hollow, with a notched tread; paint: colour of its upper side"""
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll):
        h, n = w / 2, (n, 10, 6)[t.lod]
        ring = lambda q, v, d=0: [((q - d * (j % 2)) * r * math.cos(2 * math.pi * j / n), (q - d * (j % 2)) * r * math.sin(2 * math.pi * j / n), v * h) for j in range(n)]      # noqa: E731
        d = .045
        if t.lod:
            t.loft([ring(.95 if t.lod == 1 else 1, -1)] + ([ring(1, -.3), ring(1, .4)] if t.lod == 1 else []) + [ring(.86, 1)], RUBBER, caps=(False, False))
            t.loft([ring(.86, 1), ring(.56, .9)], paint or RUBBER, caps=(False, False))
            if t.lod == 1:
                t.loft([ring(.56, .9), ring(.80, -1)], RUBBER.but(shade=.3), caps=(False, False))
            else:
                t.poly(ring(.56, .9), RUBBER.but(shade=.25))
            return
        t.loft([ring(.80, -1), ring(.96, -.80, d), ring(1, -.35), ring(1, .35), ring(.96, .80, d), ring(.80, 1)], RUBBER, smooth=35, caps=(False, False))
        t.loft([ring(.80, 1), ring(.56, .90), ring(.58, .55)], paint or RUBBER, smooth=35, caps=(False, False))
        t.loft([ring(.58, .55), ring(.86, .30), ring(.80, -1)], RUBBER.but(shade=.35), smooth=50, caps=(False, False))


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
    weed(t, 1.16, .45, .02, 12, .42)                            # one tyre has become a flower bed
    heap(t, 1.16, .44, .30, .30, .10, nv=2)
    for a in range(3):
        t.ball((1.16 + .09 * math.cos(a * 2.1), .44 + .09 * math.sin(a * 2.1), .34 + .05 * a), .028, (RED, YELLOW, WHITE)[a], 6)
        t.rod((1.16, .44, .05), (1.16 + .09 * math.cos(a * 2.1), .44 + .09 * math.sin(a * 2.1), .33 + .05 * a), .005, LEAF, 4)
    sign(t, "n6", 2.80, -1.28, .70, 0, .26, YELLOW)
    post(t, 2.75, -1.28, .95, .05, solid=False)
    for s in (-1, 1):
        t.solid([(x, y, z) for x in (-2.55, 2.55) for y in (s * .05, s * .87) for z in (0, .22)])


def _mud(t, L=3.0, B=2.3, hx=.55, hy=.30):
    """ring of thrown-up earth with a pool of mud in it"""
    def ground(u, v):
        x, y = (2 * u - 1), (2 * v - 1)
        m = max(abs(x), abs(y))
        k = m / max(1e-6, math.hypot(x, y)) ** 1.0              # the square grid drawn to an oval
        x, y = x * k, y * k
        r = math.hypot(x, y)
        c2 = (x / max(r, 1e-6)) ** 2
        h = (hy + (hx - hy) * c2) * (1 + .18 * math.sin(7 * math.atan2(y, x) + 1))
        z = -.06 + (h + .06) * max(0, min(1, (1 - r) / .30)) ** .8 if r > .70 else -.05 + (h + .05) * max(0, min(1, (r - .46) / .24)) ** 1.3
        return (x * L, y * B, z + .015 * math.sin(x * 19 + y * 13) * (r < .97))
    t.grid(ground, 24, 24, EARTH, smooth=80)
    t.grid(lambda u, v: ((2 * u - 1) * L * .60, (2 * v - 1) * B * .60, .10 + .008 * math.sin(u * 23 + v * 9) * math.sin(v * 17)), 8, 6, MUD, smooth=80)
    for x, y, r in ((-1.3, .55, .44), (.35, -.95, .60), (1.35, .45, .46), (-.35, .15, .20), (-1.3, -.50, .40), (.45, .30, .16), (-.3, -.75, .24), (.1, .95, .5)):      # lumps that look out of the puddle
        heap(t, x, y, r, r * .7, .13, EARTH.but(shade=.45), .04, 9, 2)


FOAM = S("plastic", (.68, .74, .76), wear=0)
MUD = S("plastic", (.060, .036, .018), 3, wear=0)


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
    for a in range(2):
        t.tube([(2.2 * (2 * a - 1), .64, 1.40), (2.9 * (2 * a - 1), .75, .05)], .017, ROPE, 5)
        log(t, (2.9 * (2 * a - 1), .75, -.02), (2.86 * (2 * a - 1), .73, .22), .03, n=6)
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
    sign(t, "n7", 2.29, .60, 1.05, 0, .24, YELLOW)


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
        t.ball((0, 0, 0), r, HUSK, 9, squash=(1.12, 1, .98))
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
    """jacket on a hook at (x, y, z), hanging down in front of +x"""
    if t.lod == 2:
        return
    def ring(q, w, d, dx=0):
        return [(x + .02 + dx + d * (.5 + .5 * math.cos(a)) * (1 + .18 * math.cos(3 * a)), y + w * math.sin(a), z - q) for a in (-i * math.pi / 5 for i in range(10))]
    t.loft([ring(.0, .03, .03), ring(.06, .10, .06), ring(.14, .19, .09), ring(.40, .18, .12), ring(.72, .20, .13), ring(.74, .17, .10)], st, smooth=70)
    for s in (-1, 1):
        t.tube([(x + .07, y + s * .17, z - .13), (x + .09, y + s * .225, z - .40), (x + .11, y + s * .215, z - .66)], .047, st, 7)
    t.rod((x - .02, y, z + .01), (x + .05, y, z + .03), .008, STEEL, 5)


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
            sack(t, 1.13, y + .02, 1.02, 90, .56, .30, .15)
            sack(t, 1.16, y - .03, 1.155, 84, .48, .26, .13) if i == 1 else None
        sign(t, f"n{i + 1}", 1.77 - .05, y, 2.80, 0, .25, YELLOW, .03)
        t.box(-.42, .55, y - .42, y + .42, .0, .028, S("canvas", (.10, .11, .055), wear=0), e=.010, skip=under(t)) if i != 2 else None
    # lane 4: cushion, thermos, mug - the lane of somebody with time
    t.box(.86, 1.22, 2.70, 3.10, 1.02, 1.13, S("canvas", (.42, .07, .09), wear=0), e=.045)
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
    heap(t, .42, 0, .34, 2.9, .17, nu=18, nv=2)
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
    weed(t, .55, -1.7, .05, 8, .24)
    weed(t, .50, 1.9, .05, 8, .26, STRAW)


LAMPO_ = S("paint", (.62, .16, .02), wear=0)


@model(4.0)
def target_row_b(t):
    """moving target: the general in a tank of cardboard boxes, on a trolley on rails of 4 m, pulled by a rope"""
    for s in (-1, 1):
        ibeam(t, (s * .38, -2.0, .10), (s * .38, 2.0, .10), (0, 0, 1), .10, .07, RUST)
    for i in range(0, 8, 1 if t.lod < 2 else 2):
        y = -1.9 + i * .54
        t.box(-.55, .55, y - .07, y + .07, -.02, .05, TIMBER2, e=.008, skip=under(t))
    with t.at(0, -.25, 0):
        for s in (-1, 1):
            for q in (-.55, .55) if t.lod < 2 else ():
                with t.at(s * .38, q, .25):
                    t.turn([(0, -.025), (.10, -.025), (.10, .025), (0, .025)], RUST, 14, axis="x", caps=False)
        n = (5, 5, 1)[t.lod]
        for i in range(n):
            plank(t, -.50 + i / n, -.50 + (i + 1) / n - .01, -.95, .95, .34, .375)
        t.box(-.38, .40, -.85, .85, .375, .86, CARD, e=.015)
        t.box(-.30, .30, -.45, .40, .86, 1.20, CARD, e=.015)
        t.rod((0, .38, 1.04), (.0, 1.42, 1.04), .05, S("plastic", (.55, .50, .40), wear=0), 12)
        for i in range(4) if t.lod < 2 else ():
            with t.on((.402, -.60 + i * .40, .56), (0, 1, 0), (0, 0, 1)):
                t.plate(oval(0, 0, .16, .16, (16, 9, 5)[t.lod]), .012, BLACKP, e=.003)
                if t.lod < 2:
                    t.plate(oval(0, 0, .09, .09, (12, 7)[t.lod]), .006, WHITE, e=.002, z=.012)
        t.decal("emblem", (.302, -.02, 1.03), (0, 1, 0), (0, 0, 1), .26)
        t.turn([(.0, 1.20), (.47, 1.20), (.47, 1.235), (0, 1.235)], CARD, 20, caps=False)
        with t.at(.02, -.03, .62):
            general(t, 0, ((.18, .88), (-.30, 1.74)), 0, arms=False)
        with t.at(0, .40, 1.04):                                # muzzle of the cardboard tube
            t.turn([(.062, .96), (.062, 1.025), (.045, 1.025), (.045, 1.0)], BLACKP, 12, axis="y", caps=False)
    t.tube([(0, -2.1, .28), (0, -1.2, .36)], .010, ROPE, 4)
    t.tube([(0, .70, .36), (0, 2.1, .28)], .010, ROPE, 4)


# ------------------------------------------------------------ camouflage net
LEAVES = [S("canvas", c, wear=0) for c in ((.085, .105, .042), (.13, .15, .060), (.20, .17, .075), (.060, .080, .034), (.27, .20, .095))]


def camo_net(t, f, scraps=1330, lines=11):
    """f(u, v) -> point of the net, outside = du x dv; ropes, and scraps of cloth knotted into it. Far models: fewer and larger scraps, then a sheet"""
    if t.lod == 2:
        t.grid(f, 28, 28, LEAVES[1], smooth=80)
        t.grid(lambda u, v: V(f(1 - u, v)) - V((0, 0, .05)), 28, 28, LEAVES[3], smooth=80)
        return
    for i in range(lines) if t.lod == 0 else (0, lines - 1):
        for g in (lambda k: f(i / (lines - 1), k), lambda k: f(k, i / (lines - 1))):
            m = 9 if t.lod == 0 else 6
            t.tube([g(k / m) for k in range(m + 1)], .011 if i in (0, lines - 1) else .006, ROPE.dark(.6), 3)
    n = (scraps, round(scraps * .225))[t.lod]
    big = (1, 1.85)[t.lod]
    c = round(math.sqrt(n))
    t.begin()
    for i in range(c):
        for j in range(c):
            u, v = (min(1, max(0, (q + t.rnd.uniform(-.1, 1.1)) / c)) for q in (i, j))
            p = V(f(u, v))
            e = .01
            a = (V(f(min(1, u + e), v)) - V(f(max(0, u - e), v))).normalized()
            b = (V(f(u, min(1, v + e))) - V(f(u, max(0, v - e)))).normalized()
            m = a.cross(b).normalized()
            k = t.rnd.uniform(0, 6.3)
            x = a * math.cos(k) + b * math.sin(k) + m * t.rnd.uniform(-.35, .35)
            y = m.cross(x) + m * t.rnd.uniform(-.5, .5)
            L, B = t.rnd.uniform(.13, .25) * big, t.rnd.uniform(.055, .115) * big
            o = p + m * t.rnd.uniform(-.02, .03)
            q = [o - x * L - y * B * .3 - m * .03, o - y * B + x * L * .15, o + x * L + y * B * .2 - m * .05, o + y * B - x * L * .2]
            st = LEAVES[int((math.sin(p.x * 1.7 + 1) + math.sin(p.y * 1.9 + p.x) + 2) * 1.0 + t.rnd.uniform(0, 1.2)) % 5]
            for h in ([q[0], q[1], q[2]], [q[0], q[2], q[3]]):
                t.poly(h, st)
                t.poly(h[::-1], st.dark(.75))
    t.end()


def folding_chair(t, x, y, yaw=0, st=CANVAS):
    """camp chair of crossed bars with cloth, looks towards +x"""
    if t.lod == 2:
        return
    with t.at(x, y, 0, yaw=yaw):
        for s in (-1, 1):
            t.tube([(.22, s * .23, .0), (-.20, s * .23, .44), (-.27, s * .23, .86)], .012, DARK, 6, bend=.06)
            t.rod((-.22, s * .21, .0), (.22, s * .21, .45), .012, DARK, 6)
        t.grid(lambda u, v: (-.18 + .40 * u, -.22 + .44 * v, .45 - .035 * math.sin(math.pi * v)), 2, 4, st, thick=.008)
        t.grid(lambda u, v: (-.215 - .055 * u - .03 * math.sin(math.pi * v), .22 - .44 * v, .56 + .28 * u), 2, 4, st, thick=.008)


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
        x, y = -3.1 + 6.2 * u, -3.1 + 6.2 * v
        z = s = 0
        for px, py, h in poles:                                 # cloth held up by points: pulled peaks, sagging between them
            d = math.hypot(x - px, y - py)
            w = 1 / (d + .12) ** 1.6
            z += w * (h - .36 * min(d, 1.5) ** .75)
            s += w
        z /= s
        e = max(abs(x), abs(y)) / 3.1
        side = max(0, (e - .76) / .24)
        drop = (.25 if x > abs(y) else 1.05 if -x > abs(y) else .80)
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
            sack(t, rr * math.cos(a), rr * math.sin(a), .170 * k - .01, math.degrees(a) + 90, .70 * 21 / n, .38, .19, nv=6, nu=4)
    sack(t, 1.75, .55, 0, 40)
    for a0 in range(18):
        a = math.pi + gap + (2 * math.pi - 2 * gap) * (a0 + .5) / 18
        b = .5 * (2 * math.pi - 2 * gap) / 18 + .02
        t.solid([(q * math.cos(a + s * b), q * math.sin(a + s * b), z) for q in (r - .2, r + .2) for s in (-1, 1) for z in (0, .66)])
    heap(t, 0, 0, 1.9, 1.9, .05, nu=18, nv=2)


def _mount(t):
    """turntable with handwheels and a tractor seat"""
    t.turn([(.95, .0), (.95, .09), (.90, .12), (.72, .12), (.70, .17), (.66, .20), (0, .20)] if t.lod == 0 else [(.95, 0), (.95, .1), (.70, .13), (.66, .2), (0, .2)], GREY.dark(.5), 26, caps=False, smooth=35)
    t.bolts([(0, 0)], .01)
    if t.lod == 0:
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
    TREE = S("painted_wood", (.27, .175, .095), wear=0)
    with t.at(-.02, 0, .98, pitch=-24):
        for s in (-1, 1):                                       # rails that carry the sledge
            t.box(-1.55, 1.02, *sorted((s * .10, s * .20)), -.05, .05, TIMBER2, e=.010)
        for x in (-1.35, -.55, .30):
            t.box(x - .04, x + .04, -.23, .23, -.095, -.05, DARK, e=.006)
        t.rod((.0, -.24, 0), (0, .24, 0), .045, STEEL, 10)
        # the fork: trunk between the rails, two arms with the bark still on
        log(t, (.86, 0, -.42), (.90, 0, .26), .115, .125, TREE, 11)
        for s in (-1, 1):
            arm = [(.89, s * .02, .14), (.90, s * .20, .40), (.92, s * .42, .66), (.93, s * .50, .96), (.92, s * .51, 1.16)]
            n, k = t.seg(10), 1 / 1.6
            t.begin()
            R = []
            for i, (p, r) in enumerate(zip(arm, (.115, .105, .09, .08, .072))):
                d = (V(arm[min(i + 1, 4)]) - V(arm[max(i - 1, 0)])).normalized()
                u = d.cross(V((1, 0, 0))).normalized()
                w = d.cross(u)
                R.append([V(p) + (u * math.cos(2 * math.pi * j / n) + w * math.sin(2 * math.pi * j / n)) * r for j in range(n)])
            for i in range(4):
                for j in range(n):
                    q = (j + 1) % n
                    t.poly([R[i][j], R[i][q], R[i + 1][q], R[i + 1][j]], TREE, uv=[(i * .2, j * .07), (i * .2, j * .07 + .07), (i * .2 + .2, j * .07 + .07), (i * .2 + .2, j * .07)], smooth=70)
            t.poly(R[-1], CUT)
            t.end()
            lash(t, (.925, s * .508, 1.06), (0, 0, 1), .074, .09, 3)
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
    sign(t, "f_abwehr", 2.27, 0, .50, 0, 1.15, YELLOW)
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
    sign(t, "f_abwehr", 2.27, 0, .50, 0, 1.15, YELLOW)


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
