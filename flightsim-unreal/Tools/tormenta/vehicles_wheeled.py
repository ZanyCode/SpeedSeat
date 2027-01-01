"""Wheeled vehicles of the garrison: troop carrier, scout car, bus, motorcycle with sidecar, ambulance, airfield tug and baggage cart."""
import math

import bpy
from mathutils import Vector as V

from kit import (BLACKP, BURLAP, CAMO, CANVAS, CANVASC, DARK, DECAL, GLASS, GREY, LAMP, LAMPO, LAMPR, OLIVE, PANE, PLASTIC, RED, RUBBER, S, STEEL, TREAD, WHITE, WOOD, YELLOW,
                 inset, model, rect, soften)
from textures import TILE, decal_uv
from vehicles_lorry import arc, fender, scuff

LEATHER = S("plastic", (.12, .055, .026), wear=0)
CREAM = S("paint", (.50, .46, .34), wear=.3)
MINT = S("paint", (.22, .30, .24), wear=.3)
DUCK = S("plastic", (.80, .46, .015), wear=0)
BEAK = S("plastic", (.75, .16, .01), wear=0)
PINK = S("plastic", (.70, .16, .22), wear=0)
ROPE = S("burlap", (.55, .47, .32), wear=0)
HOT = S("rust", (.16, .15, .13), wear=0)
RIM = OLIVE.but(col=(.095, .098, .048))
BRASS = S("steel", (.62, .42, .14), wear=0)
RUBBERB = S("plastic", (.018, .018, .018), wear=0)
EARTHY = S("earth", wear=0)
CHROME = S("steel", (1, 1, .98), wear=0)
GAP = BLACKP.but(shade=.35, wear=0)
UP = (0, 0, 1)


# ------------------------------------------------------------------ shapes
def facets(t, P, faces, st, e=.016):
    """welded hull of flat plates, symmetric to y = 0: P = {name: point with y >= 0}, "a-" is the mirrored a; faces = names counter-clockwise from
    outside, built on both sides. Every joint gets a rubbed bevel"""
    P = {k: V(p) for k, p in P.items()}
    P.update({k + "-": V((p.x, -p.y, p.z)) for k, p in list(P.items()) if p.y > 1e-6})
    other = lambda k: k[:-1] if k[-1] == "-" else k + "-" if k + "-" in P else k      # noqa: E731
    F = []
    for f in faces:
        g = [other(k) for k in f[::-1]]
        F += [f] if set(g) == set(f) else [f, g]
    if t.lod:
        t.begin()
        for f in F:
            t.poly([P[k] for k in f], st)
        t.end()
        return
    edge = {(f[i - 1], f[i]): j for j, f in enumerate(F) for i in range(len(f))}
    Q, N = [], []
    for f in F:
        p = [P[k] for k in f]
        n = sum(((p[i] - p[0]).cross(p[i + 1] - p[0]) for i in range(1, len(p) - 1)), V((0, 0, 0))).normalized()
        q = {}
        for i, k in enumerate(f):
            a, c = f[i - 1], f[(i + 1) % len(f)]
            u, w = n.cross(P[k] - P[a]).normalized(), n.cross(P[c] - P[k]).normalized()
            eu, ew = e * ((k, a) in edge), e * ((c, k) in edge)
            d = u.dot(w)
            s = 1 - d * d
            q[k] = P[k] + (u * ((eu - ew * d) / s) + w * ((ew - eu * d) / s) if s > .02 else u * max(eu, ew))
        Q.append(q)
        N.append(n)
    t.begin()
    for f, q in zip(F, Q):
        t.poly([q[k] for k in f], st, smooth=50)
    for (a, b), j in edge.items():
        k = edge.get((b, a))
        if k is not None and j < k:
            t.poly([Q[j][b], Q[j][a], Q[k][a], Q[k][b]], st, smooth=60, worn=st.wear)
    for k in P:
        at = [j for j, f in enumerate(F) if k in f]
        if len(at) > 2:
            n = sum((N[j] for j in at), V((0, 0, 0))).normalized()
            u = n.orthogonal().normalized()
            w = n.cross(u)
            pts = sorted((Q[j][k] for j in at), key=lambda p: math.atan2((p - P[k]).dot(w), (p - P[k]).dot(u)))
            t.poly(pts, st, smooth=60, worn=st.wear)
    t.end()


def lump(t, a, b, c, st, p=3.0, n=(16, 10), wob=0.0, fn=None):
    """stuffed body around the origin of the frame, half axes a b c; p = 2 ball, 4 and more = cushion; wob = how lumpy; fn bends it"""
    ph = t.rnd.uniform(0, 6)
    g = lambda q: math.copysign(abs(q) ** (2 / p), q) if abs(q) > 1e-9 else 0      # noqa: E731

    def skin(u, v):
        x, y = 2 * math.pi * u, math.pi * (v - .5)
        k = 1 + wob * (math.sin(3 * x + ph) * math.cos(y) + .7 * math.sin(5 * x + 4 * y + ph) * math.cos(y))
        w = max(.04, g(math.cos(y)))
        q = (a * g(math.cos(x)) * w * k, b * g(math.sin(x)) * w * k, c * g(math.sin(y)) * k)
        return fn(*q) if fn else q
    t.grid(skin, *n, st, smooth=80)
    for v, d in ((1, 1), (0, -1)):
        t.poly([skin(i / 8 * d, v) for i in range(8)], st)


def room(t, outline, x0, x1, st, floor=None):
    """inside of a hull: outline (y, z) from x0 (open) to x1 (wall), seen from inside"""
    m = V((0, sum(p[0] for p in outline) / len(outline), sum(p[1] for p in outline) / len(outline)))
    n = len(outline)
    Q = [[(x0, *outline[i]), (x0, *outline[i - 1]), (x1, *outline[i - 1]), (x1, *outline[i])] for i in range(n)] + [[(x1, *p) for p in outline]]
    t.begin()
    for q in Q:
        a = [V(p) for p in q]
        c = sum(a, V((0, 0, 0))) / len(a)
        out = (a[1] - a[0]).cross(a[2] - a[0])
        aim = V((x0 - x1, 0, 0)) if q is Q[-1] else V((0, m.y - c.y, m.z - c.z))
        t.poly(q if out.dot(aim) > 0 else q[::-1], floor if floor and abs(out.normalized().z) > .9 and c.z < m.z else st)
    t.end()


def seam(t, pts, r=.007, st=CAMO):
    """weld along a joint"""
    if t.lod == 0:
        t.tube(pts, r, st.but(shade=.9), 5)


def rivets(t, pts, r=.011, st=CAMO):
    """round heads at ((point), (normal)), only close by"""
    if t.lod == 0:
        for p, n in pts:
            x = V(n).orthogonal()
            with t.on(p, x, V(n).cross(x)):
                t.turn([(r, 0), (0, r * .75)], st, 5, smooth=80, caps=False)


# ------------------------------------------------------------------ surfaces
def stamp(t, F, c, x, y, w, h, name=None, st=None, shape=None, lift=.003, deep=.3, lo=.25):
    """lays a marking (name) or a patch (st) exactly on the faces F (a part of t.F), cut at its outline: follows every fold and dent. c, x, y, w, h as in
    t.decal; shape: convex outline inside of 0..1; lift below .004, or the faces under it get dark"""
    m = t.m.to_3x3()
    o, X, Y = t.m @ V(c), (m @ V(x)).normalized(), m @ V(y)
    N = X.cross(Y).normalized()
    if t.m.determinant() < 0:
        X = -X
    Y = (Y - X * Y.dot(X)).normalized()
    N = N if t.m.determinant() > 0 else -N
    u0, v0, u1, v1 = decal_uv(name)[:4] if name else (0, 0, w / TILE[st.sl], h / TILE[st.sl])
    S_ = shape or [(0, 0), (1, 0), (1, 1), (0, 1)]
    t.prim += 1
    new = []
    for f in F:
        P = f[0]
        q = [((p - o).dot(X) / w + .5, (p - o).dot(Y) / h + .5, p) for p in P]
        if max(a[0] for a in q) < 0 or min(a[0] for a in q) > 1 or max(a[1] for a in q) < 0 or min(a[1] for a in q) > 1 or abs((P[0] - o).dot(N)) > deep:
            continue
        k = min(range(len(P)), key=lambda i: round(P[i].x * .31 + P[i].y * .53 + P[i].z * .79, 5))      # the same diagonal as kit.T._outside
        q = q[k:] + q[:k]
        for i in range(1, len(q) - 1):
            n = (q[i][2] - q[0][2]).cross(q[i + 1][2] - q[0][2])
            if n.length < 1e-10 or abs(n.normalized().dot(N)) < lo:
                continue
            r = [q[0], q[i], q[i + 1]]
            if n.dot(N) < 0:
                r = r[::-1]
            for (ax, ay), (bx, by) in zip(S_, S_[1:] + S_[:1]):
                side = lambda p: (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)      # noqa: B023, E731
                out = []
                for p, g in zip(r, r[1:] + r[:1]):
                    a, b = side(p), side(g)
                    if a >= 0:
                        out.append(p)
                    if a * b < 0:
                        e = a / (a - b)
                        out.append((p[0] + (g[0] - p[0]) * e, p[1] + (g[1] - p[1]) * e, p[2].lerp(g[2], e)))
                r = out
                if len(r) < 3:
                    break
            if len(r) > 2:
                new.append(([p[2] + N * lift for p in r], [(u0 + (u1 - u0) * p[0], v0 + (v1 - v0) * p[1]) for p in r], st or DECAL, 75, 0, t.prim, 0 if st else 2))
    t.F += new


def dents(D):
    """for t.warp: shallow dents in sheet metal, D = [(middle, radius, push)]"""
    D = [(V(c), r, V(d)) for c, r, d in D]
    return lambda p: p + sum((d * math.exp(-((p - c).length / r) ** 2) for c, r, d in D), V((0, 0, 0)))


def polish(t, n0):
    """the faces since n0 show only the smoothest spot of their surface: enamel, a mirror"""
    at = {"plastic": (.511, .783), "steel": (.712, .0635)}
    for i in range(n0, len(t.F)):
        f = t.F[i]
        if f[2].sl in at:
            a, b = at[f[2].sl]
            t.F[i] = (f[0], [(a + .004 * (u % 1), b + .004 * (v % 1)) for u, v in f[1]], *f[2:])


# ------------------------------------------------------------------ fittings and gear (each in the frame it is called in)
def lens(t, r, st=CHROME, n=22, deep=False):
    """lamp of radius r looking along +x: bright rim, hollow mirror with a bulb in it, flat ribbed glass; deep: for lamps at eye level"""
    t.begin()
    if deep and t.lod == 0:
        n0, k = len(t.F), [CHROME.but(shade=s, col=(c, c, c * .97)) for s, c in ((1, 1), (1, .96), (.85, .80), (.7, .60), (.4, .34))]
        t.turn([(r * a, r * b) for a, b in ((1, -.10), (1.07, -.05), (1.08, .08), (1.03, .16), (.95, .17), (.93, .04), (.88, -.10), (.76, -.30), (.58, -.48), (.36, -.60), (.17, -.65), (.16, -.34), (.10, -.32))],
               st, n, axis="x", caps=False, smooth=50, sts=[st] * 5 + k + [BRASS, BRASS])
        polish(t, n0)
        t.ball((-r * .24, 0, 0), r * .13, LAMP, 10)
        t.turn([(r * .95, r * .10), (r * .80, r * .20), (r * .45, r * .30), (0, r * .34)], GLASS, n, axis="x", caps=False)
        for i in range(-3, 4):                                            # flutes of the glass
            y = i * .24
            P = [(r * (.35 - .25 * (y * y + z * z)), r * y, r * z) for z in [math.sqrt(.82 - y * y) * (j / 3 - 1) for j in range(7)]]
            for a, b in zip(P, P[1:]):
                t.poly([(a[0], a[1] - r * .020, a[2]), (a[0], a[1] + r * .020, a[2]), (b[0], b[1] + r * .020, b[2]), (b[0], b[1] - r * .020, b[2])], GLASS)
        t.end()
        return
    t.turn([(r * a, r * b) for a, b in ((1, -.10), (1.07, -.05), (1.07, .08), (.96, .14), (.89, .02), (.62, -.26), (.20, -.40), (.18, -.08), (0, -.01))],
           st, n, axis="x", caps=False, smooth=50, sts=[st] * 4 + [CHROME, CHROME, LAMP, LAMP])
    if t.lod == 0:
        t.turn([(r * .93, r * .11), (r * .62, r * .171), (0, r * .22)], GLASS, n, axis="x", caps=False)
        dome = lambda y, z: V((r * (.114 + .11 * (1 - (y * y + z * z) / .865)) + .002, r * y, r * z))      # noqa: E731
        for i in range(-3, 4):                                            # ribs: a second layer of glass in strips
            y = i * .25
            h = math.sqrt(.84 - y * y)
            for a, b in ((-h, 0), (0, h)):
                t.poly([dome(y + d, z) for d, z in ((-.06, a), (.06, a), (.06, b), (-.06, b))], GLASS)
    t.end()


def headlamp(t, r=.12, st=OLIVE, cage=True, post=.16, deep=False):
    """round lamp looking along +x on a foot below it"""
    if post:
        t.rod((-.02, 0, -r - post + .05), (-.02, 0, -r * .7), .026, st, 8)
        t.turn([(.05, -r - post + .035), (.05, -r - post + .055), (.028, -r - post + .07)], st, 10)
    t.turn([(.0, -r * 1.25), (r * .24, -r * 1.22), (r * .48, -r * 1.10), (r * .74, -r * .82), (r * .90, -r * .48), (r, -r * .06)], st, 22, axis="x", caps=False, smooth=70)
    lens(t, r, deep=deep)
    if cage and t.lod == 0:
        for y in (-.5, 0, .5):
            k = r * (1.12 - .3 * abs(y))
            t.tube([(r * .1, y * r, k), (r * .8, y * r, k * .75), (r * .95, y * r, 0), (r * .8, y * r, -k * .75), (r * .1, y * r, -k)], .005, DARK, 4)


def gap(t, pts, r=.0035):
    """open joint between two sheets"""
    if t.lod == 0:
        t.tube(pts, r, GAP, 4, caps=False)


def louvre(t, skin, x0, x1, z0, z1, st, lift=.024):
    """slot in a sheet with a lip over its rear half, open to the front; skin(x, z, k) = point k outside of the sheet, left side"""
    if t.lod:
        return
    t.grid(lambda u, v: skin(x1 + (x0 - x1) * u, z0 + (z1 - z0) * v, .0015), 1, 2, GAP)
    xm = x0 + (x1 - x0) * .55
    t.grid(lambda u, v: skin(xm + (x0 - xm) * u, z0 - .006 + (z1 - z0 + .012) * v, .0015 + lift * (1 - u) ** .8 * (1 - abs(2 * v - 1) ** 6)), 2, 5, st, thick=.003, back=GAP)


def tail_lamp(t):
    """lamp group on a bracket, looking along +z of the frame, reading direction x"""
    t.plate(rect(-.14, .14, -.055, .055, .02), .045, DARK, e=.01)
    for x, l in ((-.085, LAMPR), (0, LAMPO), (.085, LAMPR)):
        t.turn([(.036, .045), (.034, .056), (.018, .068), (0, .070)], l, 10, caps=False)


def hatch(t, r=.30, lift=0.0, st=CAMO, deep=.05):
    """round domed lid on a collar, hinge at -x; lift = opening angle; deep = how far one sees down into the open hatch"""
    t.turn([(r + .055, 0), (r + .05, .035), (r + .01, .045), (r - .03, .045), (r - .035, .0)], st, 24, caps=False)
    if lift:
        t.turn([(r - .035, .04), (r - .035, .004 - deep), (0, .003 - deep)][::-1], MINT, 20, caps=False)
    with t.at(-r - .05, 0, .06, pitch=-lift):
        with t.at(r + .05, 0, 0):
            t.turn([(0, .0), (r - .02, .0), (r + .012, -.006), (r + .020, .006), (r + .020, .026), (r + .006, .038), (r * .86, .056), (r * .55, .080), (r * .25, .092), (0, .095)][0 if lift else 2:], st, 24, caps=False, smooth=40)
            rivets(t, [((r * .93 * math.cos(a * .524 + .26), r * .93 * math.sin(a * .524 + .26), .046), (0, 0, 1)) for a in range(12)], .012, st)
            t.tube([(.09, -.07, .065), (.10, -.06, .12), (.10, .06, .12), (.09, .07, .065)], .010, STEEL, 6)
            if lift:
                t.tube([((r - .012) * math.cos(a * .2618), (r - .012) * math.sin(a * .2618), -.004) for a in range(24)], .010, RUBBERB, 5, closed=True)      # seal
                c = r * .72

                def pad(u, v):                                            # stitched cushion: eight fields round a button
                    a, q = 2 * math.pi * u, 1 - v
                    f = abs(math.sin(4 * a)) ** .5 * min(1, q * 3)
                    return (c * q * math.cos(a), -c * q * math.sin(a), -.006 - .046 * (1 - q ** 6) ** .5 * (.62 + .38 * f) * (1 - .45 * math.exp(-(q / .12) ** 2)))
                t.grid(pad, 32, 6, LEATHER, smooth=50)
                t.tube([(c * math.cos(a * .2618), c * math.sin(a * .2618), -.010) for a in range(24)], .007, LEATHER.dark(.6), 5, closed=True)
                t.turn([(0, -.044), (.020, -.040), (.022, -.030)], BRASS, 10, caps=False)
                for d in (-1, 1):                                         # latch: bar over the rim with a grip
                    with t.at(yaw=d * 38):
                        t.box(r * .76, r + .01, -.016, .016, -.026, -.006, STEEL, e=.005)
                        t.rod((r * .80, 0, -.02), (r * .80, 0, -.070), .009, STEEL, 7)
                        t.ball((r * .80, 0, -.078), .017, RED, 9)
        for y in (-.12, .12):                                             # hinge arms, bent over the collar
            t.tube([(0, y, .0), (.05, y, .050), (.15, y, .072)], .019, st, 6)
    for y in (-.12, .12):
        t.box(-r - .085, -r - .01, y - .050, y - .024, .0, .078, st, e=.008)
        t.box(-r - .085, -r - .01, y + .024, y + .050, .0, .078, st, e=.008)
    t.rod((-r - .05, -.19, .06), (-r - .05, .19, .06), .015, STEEL, 10)


def teacher(t, r=.26):
    """what sticks out of an open hatch: back of a stitched seat, loudhailer on a hook, rolled map"""
    with t.at(-.10, 0, .05, pitch=-10):
        lump(t, .045, r * .72, .17, LEATHER, 4, (20, 10), fn=lambda x, y, z: (x + .9 * y * y, y * (1 - .8 * max(0, z) ** 1.3), z))
        for y in (-.07, .0, .07):
            t.tube([(.050 + .9 * y * y, y, z) for z in (-.14, 0, .11)], .005, LEATHER.dark(.6), 4)
    with t.at(.10, -.10, .06, pitch=-52, yaw=-35):
        t.turn([(.020, -.06), (.024, -.05), (.026, .02), (.040, .09), (.085, .20), (.092, .205), (.088, .212), (.078, .195), (.034, .09), (.0, .05)], RED, 22, axis="x", caps=False, sts=[BLACKP, BLACKP, WHITE, RED, RED, RED, WHITE, WHITE, WHITE])
        t.tube([(-.02, 0, -.02), (-.01, 0, -.08), (.03, 0, -.08), (.04, 0, -.03)], .009, BLACKP, 6, bend=.02)
    with t.at(.12, .13, .04, roll=-12, pitch=14):
        t.turn([(.026, -.1), (.026, .15), (.020, .146), (.013, .152), (0, .146)], S("canvas", (.52, .46, .30), wear=0), 14, caps=False)
        t.turn([(.0275, .06), (.0275, .075)], RED, 14, caps=False)


def periscope(t, st=CAMO):
    """viewing block looking along +x"""
    t.prism([(-.08, 0), (.06, 0), (.045, .11), (-.05, .11), (-.08, .07)], -.085, .085, st, e=.010)
    with t.on((.058, 0, .025), (0, 1, 0), (-.12, 0, 1)):
        t.plate(rect(-.065, .065, .0, .060, .008), .004, PANE, e=0)
    t.prism([(.02, .112), (.085, .100), (.085, .110), (.02, .124)], -.09, .09, st, e=0)


def jerrycan(t, st=OLIVE):
    """standing can, 34 x 16 x 46 cm, pressed sides"""
    with t.on((0, .078, 0), (-1, 0, 0), UP):
        o = soften([(-.17, 0), (.17, 0), (.17, .36), (.10, .43), (-.17, .43)], .035)
        t.plate(o, .156, st, e=.022, z=-.156)
        for z, f in ((.0, 1), (-.156, -1)):
            if t.lod == 0:
                for a, b in (((-.12, .06), (.12, .32)), ((.12, .06), (-.12, .32))):
                    t.rod((*a, z), (*b, z), .011, st, 6)
    for y in (-.045, 0, .045):
        t.tube([(-.09, y, .42), (-.07, y, .475), (.07, y, .475), (.09, y, .42)], .009, st, 5)
    with t.at(.145, 0, .40, pitch=42):
        t.turn([(.028, 0), (.028, .05), (.034, .05), (.034, .07), (.0, .075)], st.dark(.6), 10, caps=False)


def roll(t, a, b, r, st=CANVAS, strap=LEATHER, garnish=False, n=3):
    """rolled tarpaulin or net from a to b with straps"""
    a, b = V(a), V(b)
    L, x = (b - a).length, b - a
    ph = t.rnd.uniform(0, 6)
    with t.on(a, x, (0, 0, 1) if abs(x.normalized().z) < .9 else (1, 0, 0)):
        pinch = lambda s: 1 - .13 * sum(math.exp(-((s * L - L * (i + .5) / n) / .035) ** 2) for i in range(n))      # noqa: E731

        def skin(u, v):
            s, q = u, 2 * math.pi * v
            k = r * pinch(s) * (1 + .055 * math.sin(5 * q + 9 * s * L + ph) + .04 * math.sin(17 * s * L + 2 * q)) * (1 - .10 * abs(2 * s - 1) ** 8)
            return (s * L, k * math.cos(q), -.03 * r + k * math.sin(q))
        t.grid(skin, max(8, int(L * 9)), 10, st, smooth=80)
        for s, d in ((0, -1), (1, 1)):                                    # rolled layers at the ends
            with t.on((s * L, 0, -.03 * r), (0, 1, 0), (0, 0, d)):
                t.turn([(r * .96, -.03), (r * .80, .010), (r * .62, -.008), (r * .45, .012), (r * .24, -.004), (0, .012)], st.dark(.8), 8, caps=False)
        for i in range(n):
            s = (i + .5) / n * L
            t.turn([(r * .92, s - .018), (r * .96, s - .016), (r * .96, s + .016), (r * .92, s + .018)], strap, 10, axis="x", caps=False)
            if t.lod == 0:
                with t.at(s, r * .2, r * .93, roll=-12):
                    t.box(-.025, .025, -.022, .022, 0, .012, STEEL, e=.004)
        if garnish and t.lod == 0:                                        # strips of cloth knotted into the net
            for i in range(int(L * 9)):
                s, q = t.rnd.uniform(.02, .98), t.rnd.uniform(-.6, 3.7)
                k = r * pinch(s) * 1.0
                with t.at(s * L, k * math.cos(q), k * math.sin(q), roll=math.degrees(q) - 90 + t.rnd.uniform(-35, 35), yaw=t.rnd.uniform(-60, 60)):
                    c = t.rnd.choice((CANVASC.but(look=0, col=(.09, .10, .04)), CANVAS, CANVASC.but(look=0, col=(.16, .12, .06))))
                    t.grid(lambda u, v: (-.05 + .10 * u, -.015 + .030 * v, .004 + .022 * math.sin(u * 3.1 + i)), 2, 1, c, back=c)


def rucksack(t, st=CANVAS):
    """hanging on a wall (wall = plane x z at y = 0, sticking out to +y), 34 cm wide"""
    with t.at(0, .11, .0):
        lump(t, .17, .10, .22, st, 4.5, (12, 7), .025)
    with t.at(0, .125, .14):
        lump(t, .178, .105, .085, st.dark(.85), 4, (12, 5), .02)
    for x in (-.085, .085):
        with t.at(x, .215, -.07):
            lump(t, .062, .035, .075, st.dark(.92), 4, (8, 3))
        t.box(x - .012, x + .012, .218, .232, .03, .16, LEATHER, e=.003)
        t.box(x - .017, x + .017, .226, .238, .045, .075, STEEL, e=.004)
    with t.at(0, .11, .262):
        q = BURLAP.but(col=(.30, .27, .20))
        t.turn([(0, -.196), (.030, -.206), (.056, -.198), (.060, -.13), (.052, -.10), (.062, -.06), (.062, .06), (.052, .10), (.060, .13), (.056, .198), (.030, .206), (0, .196)], q, 9, axis="x", caps=False, smooth=60)
        for x in (-.10, .10):
            t.turn([(.0545, x - .012), (.0545, x + .012)], LEATHER, 9, axis="x", caps=False)


def shovel(t, L=1.05):
    """on a plane, handle along +x, held by two clips"""
    t.rod((0, 0, .03), (L - .27, 0, .03), .016, WOOD, 8)
    t.tube([(0, -.05, .03), (-.03, -.05, .03), (-.03, .05, .03), (0, .05, .03), (0, -.05, .03)], .011, WOOD, 6)
    t.rod((L - .34, 0, .03), (L - .22, 0, .03), .020, STEEL, 8)
    t.grid(lambda u, v: (L - .25 + .27 * u, (-.10 + .20 * v) * (1 - .55 * max(0, u - .55) ** 1.5 * 2), .018 + .030 * (2 * v - 1) ** 2), 4, 4, STEEL, thick=.004)
    for x in (.18, L - .42):
        t.box(x - .015, x + .015, -.03, .03, 0, .052, DARK, e=.006)


def axe(t):
    t.rod((0, 0, .03), (.72, 0, .03), .015, WOOD, 8)
    with t.at(.68, 0, .012):
        t.plate([(-.03, -.035), (.03, -.035), (.035, .05), (.075, .13), (-.065, .13), (-.032, .05)], .034, RED, e=.010)
    for x in (.12, .50):
        t.box(x - .015, x + .015, -.03, .03, 0, .050, DARK, e=.006)


def shackle(t, st=RED):
    """towing eye on a plane, hanging along -y"""
    t.box(-.055, .055, -.055, .055, 0, .022, DARK, e=.008)
    for x in (-.03, .03):
        t.box(x - .012, x + .012, -.035, .035, .02, .085, DARK, e=.006)
    t.rod((-.058, 0, .060), (.058, 0, .060), .014, STEEL, 8)
    t.tube([(-.048, 0, .060), (-.060, -.10, .070), (-.03, -.15, .072), (.03, -.15, .072), (.060, -.10, .070), (.048, 0, .060)], .014, st, 6)


def rail(t, pts, r=.012, st=CAMO):
    """grab rail or step iron: bent bar"""
    t.tube(pts, r, st, 5, bend=.035)


def duck(t, s=1.0):
    """bath duck, 1 m long at scale 1, looking along +x"""
    n = 1 if s > .5 else .6
    q = lambda a, b: (int(a * n), int(b * n))      # noqa: E731
    with t.at(scale=s):
        def body(x, y, z):
            k = max(0, (-x - .15) / .35)
            return (x, y * (1 - .55 * k), z + .35 * k * k + .03 * max(0, x))
        with t.at(0, 0, .25):
            lump(t, .50, .33, .25, DUCK, 2.3, q(24, 14), fn=body)
        if s > .5 and t.lod == 0:                                         # seam of the mould over back, tail and breast; grime above the foot
            ring = [body(.503 * math.cos(a), 0, .253 * math.sin(a)) for a in [math.radians(g) for g in range(-170, 191, 10)]]
            t.tube([(x, 0, z + .25) for x, _, z in ring], .0035, DUCK.dark(.84), 4)
            t.tube([(.27 + .217 * math.cos(a), 0, .60 + .217 * math.sin(a)) for a in [math.radians(g) for g in range(-5, 226, 11)]], .0035, DUCK.dark(.84), 4)
            for y in t.sides():
                t.decal("m_dreck", (.02, .30, .17), (-1, 0, 0), (0, .15, 1), .80, .22, bend=True)
                t.decal("m_scuff", (.16, .20, .60), (-1, .1, 0), UP, .26, .12, bend=True)
                t.decal("m_scuff", (-.24, .25, .40), (-1, 0, 0), UP, .36, .16, bend=True)
        t.keep = s > .5                                                   # the head belongs to the outline
        t.ball((.27, 0, .60), .215, DUCK, q(20, 0)[0])
        t.keep = False
        with t.at(.47, 0, .575):
            lump(t, .11, .105, .028, BEAK, 2.3, q(16, 8), fn=lambda x, y, z: (x, y, z + .045 + .25 * x * x))
            lump(t, .085, .085, .020, BEAK.dark(.8), 2.3, q(14, 7), fn=lambda x, y, z: (x, y, z - .005 - .2 * x * x))
        for y in t.sides():
            t.ball((.420, .115, .665), .036, BLACKP, q(10, 0)[0])
            if n == 1:
                t.ball((.447, .122, .680), .011, WHITE, 6)
            with t.at(-.03, .295, .30, yaw=7, roll=-12):
                lump(t, .24, .045, .13, DUCK.but(col=(.72, .39, .012)), 2.2, q(16, 8), fn=lambda x, y, z: (x, y, z + .5 * max(0, -x) ** 2 * 3))


def parasol(t, h=2.0, r=1.05, c=(RED, WHITE)):
    """beach parasol with eight panels that sag between the ribs"""
    t.rod((0, 0, 0), (0, 0, h + .05), .020, WOOD, 10)
    t.ball((0, 0, h + .07), .032, WOOD, 8)
    for i in range(8):
        a = math.radians(45 * i)

        def sheet(u, v):
            q = a + math.radians(45) * u
            v *= .975                                                     # the knob closes the middle
            d = (1 - v) * r * (1 - .055 * math.sin(math.pi * u))
            return (d * math.cos(q), d * math.sin(q), h - .42 * ((1 - v) ** 1.7) * r - .05 * math.sin(math.pi * u) * (1 - v))
        t.grid(sheet, 3, 4, S("canvas", c[i % 2].col, wear=0), smooth=70, thick=.004)
        t.grid(lambda u, v: (r * (1 - .055 * math.sin(math.pi * u)) * math.cos(a + .7854 * u), r * (1 - .055 * math.sin(math.pi * u)) * math.sin(a + .7854 * u), h - .42 * r - .05 * math.sin(math.pi * u) - (.11 - .05 * abs(2 * u - 1) ** 2) * (1 - v)),
               4, 1, S("canvas", c[(i + 1) % 2].col, wear=0), thick=.004)
        if t.lod == 0:
            t.tube([(r * v * math.cos(a), r * v * math.sin(a), h - .012 - .42 * v ** 1.7 * r) for v in (0, .25, .5, .75, 1)], .006, STEEL, 4)
            t.rod((0, 0, h - .55), (r * .5 * math.cos(a), r * .5 * math.sin(a), h - .03 - .42 * .5 ** 1.7 * r), .005, STEEL, 4)


def deckchair(t, c=(YELLOW, WHITE)):
    """folding chair with striped cloth, looking along +x, 0.55 m wide"""
    for y in (-.27, .27):
        t.rod((.48, y, .02), (-.52, y, .86), .018, WOOD, 6)
        t.rod((-.42, y * .9, .02), (.40, y * .9, .42), .018, WOOD, 6)
        t.rod((-.46, y * .93, .02), (-.30, y * .93, .665), .013, WOOD, 6)
    for p in ((.40, .42), (-.50, .845), (-.42, .03), (.44, .05)):
        t.rod((p[0], -.28, p[1]), (p[0], .28, p[1]), .014, WOOD, 6)
    n = 5 if t.lod < 2 else 1
    for i in range(n):
        y0 = -.23 + .46 * i / n
        t.grid(lambda u, v: (-.50 + .90 * v, y0 + .46 / n * (1 - u), .845 - .425 * v - .30 * math.sin(math.pi * v) * (1 - .25 * v)), 1, 10, S("canvas", c[i % 2].col, wear=0), smooth=80, thick=.005)


def exhaust(t, pts, r=.04):
    t.tube(pts, r, HOT, 10, bend=.10)


def skirt(t, x0, x1, zt, zb, wheels, rz, r, y0, y1, st=CAMO):
    """side plate with arches cut out over the wheels"""
    o = [(x0, zt), (x0, zb)]
    a = math.degrees(math.asin(max(-1, min(1, (zb - rz) / r))))
    for x in sorted(wheels):
        o += arc(x, rz, r, 180 - a, a, (10, 6, 4)[t.lod])
    o += [(x1, zb), (x1, zt)]
    with t.on((0, y1, 0), (-1, 0, 0), UP):
        t.plate([(-x, z) for x, z in o], y1 - y0, st, e=.010, z=y0 - y1)
    for x in wheels:                                                      # rolled edge round the arch
        t.tube([(px, y1 - .004, pz) for px, pz in arc(x, rz, r, 180 - a, a, 10)], .012, st, 5)


def wheel(t, x, y, z, r, w, rim, side=1, lugs=0, rim_r=.56, bolts=5, dish=.25, holes=6):
    """wheel like T.wheel, for vehicles that have many of them: a third fewer triangles, nothing missing that can be seen. lugs=0: road tyre"""
    if t.lod == 2:
        return t.wheel(x, y, z, r, w, rim, side=side)
    h, ri, b = w / 2, r * rim_r, r * (.955 if lugs and t.lod == 0 else .99)
    with t.at(x, y, z, flip=side < 0):
        t.begin()
        t.turn([(ri, -h * .85), (b * .93, -h), (b, -h * .72), (b, h * .72), (b * .95, h * .93), (b * .80, h), (ri * 1.05, h * .90), (ri, h * .72)], RUBBER, 26, axis="y", caps=False, smooth=45)
        t.end(True)
        for i in range(lugs if t.lod == 0 else 0):                        # chevron bars, their ends bent over the shoulder
            for s in (-1, 1):
                a, da, skew = 2 * math.pi * (i + (.5 if s > 0 else 0)) / lugs, math.pi / lugs * .50, 1.1 * math.pi / lugs
                rows = [[(q * math.sin(a + sk + d), s * h * yy, q * math.cos(a + sk + d)) for q, d in ((q0, -da), (q1, -da * .8), (q1, da * .8), (q0, da))]
                        for yy, sk, q0, q1 in ((.04, skew, b * .99, r), (.72, 0, b * .97, r), (.99, -skew * .12, b * .78, r * .935))]
                t.begin()
                for A, B in zip(rows, rows[1:]):
                    for j in range(3):
                        f = [A[j], A[j + 1], B[j + 1], B[j]]
                        t.poly(f if s > 0 else f[::-1], RUBBER, smooth=30)
                for q in (rows[0], rows[-1][::-1]):
                    t.poly(q[::-1] if s > 0 else q, RUBBER)
                t.end()
        if not lugs and t.lod == 0:
            for o in (-.42, 0, .42):
                t.turn([(b + .0015, o * h - w * .02), (b + .0015, o * h + w * .02)], RUBBER.but(shade=.35), 26, axis="y", caps=False)
        f = h * .72
        dz = f - w * dish
        t.turn([(ri * .98, f), (ri * 1.03, f + h * .10), (ri * .97, f + h * .10), (ri * .87, dz), (ri * .66, dz + h * .10), (ri * .42, dz + h * .16), (ri * .38, dz + h * .32), (ri * .19, dz + h * .38), (ri * .17, dz + h * .62), (0, dz + h * .66)][::-1], rim, 20, axis="y", caps=False, smooth=35)
        t.turn([(0, -f * .55), (ri * .60, -f * .55), (ri * .62, -f * .10), (ri * .97, -f * .10), (ri * 1.05, -h * .86)], DARK, 16, axis="y", caps=False, smooth=35)
        for i in range(bolts if t.lod == 0 else 0):
            a = 2 * math.pi * i / bolts
            with t.on((ri * .30 * math.sin(a), dz + h * .34, ri * .30 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                t.turn([(r * .028, 0), (r * .022, r * .035), (0, r * .036)], STEEL, 6, smooth=0, caps=False)
        for i in range(holes if t.lod == 0 else 0):
            a = 2 * math.pi * (i + .5) / holes
            with t.on((ri * .76 * math.sin(a), dz + h * .070, ri * .76 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                t.turn([(r * .050, .0), (0, .005)], BLACKP.but(shade=.4), 9, smooth=0, caps=False)


# ------------------------------------------------------------------ eight-wheeled troop carrier
def running8(t, X, r, y, w, tub=.80):
    for i, x in enumerate(X):
        t.rod((x, -y, r), (x, y, r), .055, DARK, 10)
        for s in t.sides():
            t.rod((x + .10, tub - .03, r + .22), (x, y - .18, r - .12), .026, DARK, 6)
            t.rod((x - .10, tub - .03, r + .02), (x, y - .18, r - .12), .026, DARK, 6)
            t.rod((x + .05, tub + .01, r + .42), (x, y - .20, r + .02), .045, DARK, 10)
        for s in (1, -1):
            wheel(t, x, s * y, r, r, w, RIM, side=s, lugs=12, bolts=5, dish=.34)


def troop_room(t, x0, x1, O, zf, wall, bench=.44):
    """inside behind the open ramp: benches, holding straps, lamp, coffee machine, button"""
    room(t, O, x0, x1, MINT.but(col=(.80, .84, .72)), TREAD.but(col=(.40, .41, .36)))
    top = max(p[1] for p in O)
    for s in t.sides():
        for i in range(3):
            t.box(x0 + .12, x1 - .15, wall - bench + .02 + i * .135, wall - bench + .145 + i * .135, zf + .43, zf + .46, WOOD, e=.006)
        for x in (x0 + .25, (x0 + x1) / 2, x1 - .3):
            t.tube([(x, wall - .02, zf + .42), (x, wall - bench + .06, zf + .42), (x, wall - .10, zf + .02)], .014, DARK, 6)
        for i in range(4):
            x = x0 + .45 + i * (x1 - x0 - .8) / 3
            t.tube([(x, .40, top - .005), (x, .40, top - .14)], .009, LEATHER, 4)
            t.tube([(x + .05 * math.cos(a), .40, top - .19 + .055 * math.sin(a)) for a in [k * .785 for k in range(8)]], .009, PLASTIC, 5, closed=True)
    for x in (x0 + .32, (x0 + x1) / 2):                                   # lamps in wire baskets, hanging where one sees them
        t.box(x - .17, x + .17, -.075, .075, top - .035, top - .004, GREY, e=.008)
        t.box(x - .15, x + .15, -.055, .055, top - .105, top - .035, LAMP, e=.025)
        for d in (-.10, 0, .10) if t.lod == 0 else ():
            t.tube([(x + d, -.065, top - .03), (x + d, -.065, top - .115), (x + d, .065, top - .115), (x + d, .065, top - .03)], .005, DARK, 4)
    for s, c in ((1, CASES[0]), (-1, CASES[2])):                          # on the benches beside the door: kit bag and folded blankets
        with t.at(x0 + .34, s * (wall - .22), zf + .46):
            if s > 0:
                with t.at(0, 0, .15):
                    lump(t, .20, .15, .15, CANVAS, 3, (16, 8), .05)
                t.tube([(-.10, .0, .28), (-.07, 0, .36), (.07, 0, .36), (.10, 0, .28)], .010, LEATHER, 5, bend=.03)
            else:
                for i, q in enumerate((RED, WHITE, CANVAS)):
                    t.box(-.19, .19, -.15, .15, .002 + i * .07, .068 + i * .07, S("canvas", q.col, wear=0), e=.026)
    with t.at(x1 - .16, .28, zf):                                         # coffee machine on a shelf
        t.box(-.18, .15, -.26, .26, .66, .69, WOOD, e=.006)
        t.turn([(.10, .69), (.10, .72), (.09, .73), (.09, .98), (.10, .99), (.07, 1.04), (.015, 1.06), (.015, 1.09), (0, 1.10)], STEEL, 16, caps=False)
        t.tube([(-.08, 0, .76), (-.14, 0, .76), (-.14, 0, .73)], .010, BRASS, 6)
        for y in (-.17, .17):
            t.turn([(.032, .69), (.038, .77), (.033, .77), (.028, .70)], WHITE, 10, caps=False)
    with t.on((x1 - .004, -.34, zf + .80), (0, -1, 0), UP):
        t.plate(rect(-.14, .14, -.12, .12, .02), .03, GREY, e=.008)
        t.turn([(.045, .03), (.045, .045), (.032, .047), (.032, .065), (.0, .075)], RED, 14, caps=False)
        t.decal("druecken", (0, -.19, .0), (1, 0, 0), (0, 1, 0), .44)


def ramp(t, x, w, z, L, ang, st=CAMO):
    """tailgate let down on two chains; x z = hinge, L = length"""
    with t.at(x, 0, z, pitch=-ang):
        t.box(-L, -.01, -w, w, -.07, -.015, st, e=.018)
        t.box(-L + .05, -.06, -w + .07, w - .07, -.018, -.008, TREAD, e=0)
        for i in range(5):
            u = -L + .14 + i * (L - .25) / 4
            t.box(u - .018, u + .018, -w + .10, w - .10, -.010, .014, STEEL.but(col=(.3, .29, .27)), e=.006)
        for s in t.sides():
            t.box(-L, -.02, w - .05, w, -.02, .022, st, e=.010)
            t.turn([(.0, w - .25), (.035, w - .25), (.035, w - .05), (.0, w - .05)], STEEL, 10, axis="y", caps=False)
    q = V((x - L * math.cos(math.radians(ang)) * .80, 0, z - L * math.sin(math.radians(ang)) * .80 + .03))
    for s in t.sides():
        a, b = V((x - .03, w - .02, z + .78)), V((q.x, w - .02, q.z))
        n = 11
        P = [a.lerp(b, i / n) - V((0, 0, .10 * math.sin(math.pi * i / n))) for i in range(n + 1)]
        if t.lod == 0:
            for i in range(n):
                d = P[i + 1] - P[i]
                with t.on(P[i], d, (0, 1, 0) if i % 2 else (d.z, 0, -d.x)):
                    k = d.length
                    t.tube([(-.10 * k, .012, 0), (.5 * k, .016, 0), (1.1 * k, .012, 0), (1.1 * k, -.012, 0), (.5 * k, -.016, 0), (-.1 * k, -.012, 0)], .0055, STEEL, 3, closed=True)
        else:
            t.tube(P[::4] + [P[-1]], .014, STEEL, 4)


def side_gear(t, L, H):
    """gear on the side armour; frame: origin at the front lower corner, x backwards, y up, z outwards"""
    for x0, x1 in ((.55, 2.02), (2.08, 3.55), (3.61, 5.08), (5.14, L - .10)):      # bolted extra plates
        o = soften([(x0, .09), (x1, .09), (x1, H - .12), (x0, H - .12)], .05)
        t.plate(o, .022, CAMO, e=.008, back=False)
        rivets(t, [((x, y, .022), (0, 0, 1)) for x in (x0 + .07, (x0 + x1) / 2, x1 - .07) for y in (.16, H - .19)], .020)


@model(7.4)
def troop_carrier(t):
    """eight-wheeled armoured troop carrier, pointed hull of sloped plates, rear ramp down, deckchair and parasol on the roof; 8.3 x 2.9 m, parking area"""
    X, R = (2.22, 1.02, -1.18, -2.38), .56
    P = dict(A=(3.58, .88, 1.24), B=(2.80, 1.40, 1.30), C=(1.85, 1.02, 2.12), D=(-3.5, 1.02, 2.12), E=(-3.5, 1.40, 1.30), F=(-3.5, .82, .62), G=(2.95, .80, .62), H=(2.80, .84, 1.10), I=(-3.5, .84, 1.10))
    facets(t, P, [["A-", "A", "C", "C-"], ["A", "B", "C"], ["B", "E", "D", "C"], ["C", "D", "D-", "C-"], ["A", "A-", "G-", "G"], ["A", "G", "H"], ["A", "H", "B"], ["B", "H", "I", "E"], ["H", "G", "F", "I"], ["G", "G-", "F-", "F"]], CAMO, .018)
    with t.on((-3.5, 0, 0), (0, -1, 0), UP):
        o = [(-.82, .62), (.82, .62), (.84, 1.10), (1.40, 1.30), (1.02, 2.12), (-1.02, 2.12), (-1.40, 1.30), (-.84, 1.10)]
        hole = soften([(-.72, .84), (.72, .84), (.72, 1.94), (-.72, 1.94)], .06)
        t.plate(o, .05, CAMO, e=.014, holes=[hole])
        t.plate(inset(hole, -.05), .018, CAMO, e=.006, z=.05, holes=[hole], inner=RUBBERB)
    troop_room(t, -3.5, -.75, [(-.78, .84), (.78, .84), (.80, 1.16), (1.32, 1.34), (.98, 2.06), (-.98, 2.06), (-1.32, 1.34), (-.80, 1.16)], .84, 1.16)
    ramp(t, -3.56, .74, .84, 1.24, 40)
    running8(t, X, R, 1.16, .36)
    for s in t.sides():
        skirt(t, -3.5, 2.80, 1.33, 1.02, X, R, .665, 1.375, 1.40)
        with t.on((2.80, 1.40, 1.30), (-1, 0, 0), (0, -.38, .82)):
            side_gear(t, 6.3, .904)
            for x in (1.30, 2.80, 4.30):                                  # covered look-out holes
                with t.at(x, .47, .022):
                    t.turn([(.105, 0), (.10, .020), (.07, .030), (0, .034)], CAMO, 18, caps=False)
                    t.rod((-.09, .10, .012), (.09, .10, .012), .016, STEEL, 7)
                    t.box(-.02, .02, -.15, -.085, 0, .025, STEEL, e=0)
            for x in (.66, 2.0, 3.6, 5.9):
                t.box(x - .022, x + .022, .60, .655, .0, .22, DARK, e=.006)
                t.box(x - .022, x + .022, .60, .84, .20, .222, DARK, e=0)
            roll(t, (.60, .735, .125), (3.72, .735, .125), .098, CANVASC.but(look=0, col=(.10, .105, .045)), garnish=True, n=6) if s > 0 else roll(t, (.60, .735, .125), (2.3, .735, .125), .095, CANVAS, n=4)
        t.decal("emblem", (.15, 1.272, 1.62), (-1, 0, 0), (0, -.38, .82), .34, lift=.034)
        t.decal("t377", (1.95, 1.272, 1.62), (-1, 0, 0), (0, -.38, .82), .62, lift=.030)
        with t.on((-2.1, 1.283, 1.55), (-1, 0, 0), (0, -.38, .82)):
            with t.at(0, .03, .02):
                shovel(t)
        for x in (-2.9, -2.46):
            with t.at(x, 1.245, 1.60):
                rucksack(t, CANVAS if x < -2.6 else CANVASC.but(look=0, col=(.115, .12, .055)))
            t.tube([(x, 1.14, 1.92), (x, 1.34, 1.86)], .012, STEEL, 6)
        for x in (1.62, -.08):                                            # steps
            rail(t, [(x - .16, 1.39, .99), (x - .16, 1.43, .72), (x + .16, 1.43, .72), (x + .16, 1.39, .99)], .016, DARK)
        for x in (1.6, -1.0, -3.2):                                       # lifting eyes at the roof edge
            t.tube([(x - .06, 1.0, 2.10), (x - .05, 1.02, 2.20), (x + .05, 1.02, 2.20), (x + .06, 1.0, 2.10)], .016, CAMO, 5)
        with t.on((-3.552, 1.10, 1.40), (0, -1, 0), UP):
            tail_lamp(t)
        with t.on((-3.552, .60, .74), (0, -1, 0), UP):
            shackle(t)
        with t.at(-3.72, 1.02, 1.56, yaw=90):                             # can in a holder beside the ramp
            jerrycan(t)
        t.box(-3.83, -3.55, .83, 1.21, 1.525, 1.555, DARK, e=.006)
        t.tube([(-3.55, .83, 1.72), (-3.83, .83, 1.72), (-3.83, 1.21, 1.72), (-3.55, 1.21, 1.72)], .009, DARK, 5, bend=.02)
    # glacis: wave board, hatches of the two in front, lamps
    g = V((1.85 - 3.58, 0, 2.12 - 1.24))
    with t.on((3.58, 0, 1.24), (0, 1, 0), g):
        t.plate(soften([(-.80, .10), (.80, .10), (.86, .84), (-.86, .84)], .07), .030, CAMO, e=.010, z=.030)
        for x in (-.5, 0, .5):
            t.plate(rect(x - .045, x + .045, .20, .76, .04), .016, CAMO, e=.010, z=.060)
        for x in (-.62, .62):
            t.box(x - .05, x + .05, .05, .16, .0, .075, CAMO, e=.010)
            t.rod((x - .07, .09, .070), (x + .07, .09, .070), .016, STEEL, 8)
            t.rod((x, .70, .06), (x, 1.02, .015), .014, STEEL, 7)
        for x in (-.50, .50):
            with t.at(x, 1.36, 0, yaw=90):
                hatch(t, .255, 0)
        seam(t, [(0, .90 + .09 * i, .002) for i in range(12)], .012)
        for y in (.045, .93):                                             # welds across, bolted rim of the nose
            seam(t, [(-.84 + .14 * i, y, .002) for i in range(13)], .010)
        # splash board: lip and stays, so that it stands off the armour
        t.tube([(-.86, .84, .062), (.86, .84, .062)], .016, CAMO, 8)
        for s in (-1, 1):
            t.tube([(s * .80, .12, .06), (s * .86, .82, .06)], .012, CAMO, 6)
            for y in (.30, .62):
                t.box(s * .75 - .05, s * .75 + .05, y - .03, y + .03, .0, .035, CAMO, e=.006)
        for x in (-.25, .25):
            rail(t, [(x - .07, .70, .05), (x - .07, .70, .10), (x + .07, .70, .10), (x + .07, .70, .05)], .010, STEEL)
        # tow cable in clips around the two hatches, tools in between
        c = STEEL.but(col=(.30, .29, .27))
        t.tube([(.10, .97, .03), (.62, .97, .03), (.93, 1.06, .03), (.93, 1.36, .03), (.90, 1.68, .03), (.62, 1.76, .03), (.14, 1.76, .03), (.10, 1.66, .03)], .017, c, 7, bend=.10)
        for x, y in ((.40, .97), (.93, 1.22), (.91, 1.55), (.40, 1.76)):
            t.box(x - .030, x + .030, y - .030, y + .030, .0, .020, DARK, e=.005)
            t.box(x - .024, x + .024, y - .024, y + .024, .040, .052, DARK, e=.004)
        for x, y, a in ((.10, .97, 180), (.10, 1.63, -90)):
            with t.at(x, y, .032, yaw=a):
                t.tube([(.05 + .060 * math.cos(k * .5236), .038 * math.sin(k * .5236), 0) for k in range(12)], .012, STEEL, 7, closed=True)
                t.rod((-.05, 0, 0), (.02, 0, 0), .024, STEEL, 9)
        with t.at(-.045, 1.02, 0, yaw=90):
            axe(t)
        with t.at(-.93, 1.00, 0, yaw=90):
            shovel(t, .80)
    for y in (-.50, .50):
        for d in (-17, 17) if t.lod == 0 else (0,):
            with t.at(1.78, y + d * .013, 2.12, yaw=d):
                periscope(t)
    for s in t.sides():
        with t.at(3.10, 1.02, 1.56):
            headlamp(t, .105, CAMO, post=.13)
        with t.on((3.36, .52, 1.02), (0, 1, 0), (.63, 0, .62)):
            shackle(t)
        rail(t, [(2.9, 1.26, 1.34), (2.95, 1.33, 1.62), (2.55, 1.30, 1.72), (2.45, 1.26, 1.50)], .013, DARK)
    with t.on((3.45, 0, 1.13), (0, 1, 0), (.63, 0, .62)):
        t.decal("m_kz1", (0, -.12, .005), (1, 0, 0), (0, 1, 0), .46)
    # tow cable along the left roof edge, aerial, horn
    t.tube([(1.7, .93, 2.15), (.9, .96, 2.14), (-.3, .93, 2.145), (-1.6, .96, 2.14), (-2.9, .92, 2.145), (-3.05, .80, 2.145), (-2.9, .70, 2.145), (-1.7, .74, 2.14)], .016, STEEL.but(col=(.28, .27, .25)), 5, bend=.12)
    for p, q in (((1.7, .93, 2.15), 1), ((-1.7, .74, 2.14), 1)):
        with t.at(p[0] + .07, p[1], p[2]):
            t.tube([(.06 * math.cos(a), .035 * math.sin(a), 0) for a in [k * .785 for k in range(8)]], .012, STEEL, 6, closed=True)
    # roof: commander's cupola, engine grille, hatch of the crew with a flower pot lid, deckchair
    with t.at(.95, .42, 2.115):
        t.turn([(.40, 0), (.38, .14), (.33, .16)], CAMO, 26, caps=False)
        for a in range(5):
            with t.at(.33 * math.cos(a * 1.2566), .33 * math.sin(a * 1.2566), .06, yaw=a * 72):
                periscope(t)
        with t.at(0, 0, .15):
            hatch(t, .24, 105, deep=.12)
            teacher(t, .21)
    with t.at(1.0, -.48, 2.12):
        t.plate(rect(-.52, .52, -.34, .34, .05), .035, CAMO, e=.010, holes=[rect(-.46, .46, -.28, .28, .03)])
        t.box(-.46, .46, -.28, .28, .0, .006, BLACKP.but(shade=.3), e=0)
        for i in range(12 if t.lod == 0 else 5):
            x = -.44 + .88 * i / (11 if t.lod == 0 else 4)
            with t.at(x, 0, .020, pitch=-35):
                t.box(-.030, .030, -.28, .28, -.004, .004, CAMO, e=0)
    with t.at(-.55, 0, 2.12):
        hatch(t, .34, 0)
    for x in (.22, -1.28, -2.40):                                         # straps over the joints of the roof plates
        t.box(x - .05, x + .05, -.96, .96, 2.115, 2.132, CAMO, e=.005)
        rivets(t, [((x, -.9 + .2 * i, 2.132), (0, 0, 1)) for i in range(10)], .016)
    for y in (-.33, .33):                                                 # laid out mat, so that nobody slips
        t.box(-2.36, -1.34, y - .30, y + .30, 2.118, 2.126, TREAD, e=0)
    with t.at(-1.95, -.18, 2.125, yaw=150):
        deckchair(t)
    with t.at(-1.55, .52, 2.12, roll=-6, pitch=-4):
        t.turn([(.13, 0), (.12, .05), (.03, .09), (.03, .25)], DARK, 14, caps=False)
        parasol(t, 1.9, 1.0)
    with t.at(-2.55, -.62, 2.125, yaw=8):                                 # cool box with bottles
        t.box(-.22, .22, -.15, .15, 0, .26, S("plastic", (.05, .17, .30), wear=0), e=.02)
        t.box(-.23, .23, -.16, .16, .26, .31, WHITE, e=.015)
        rail(t, [(-.2, -.16, .22), (-.2, -.20, .34), (.2, -.20, .34), (.2, -.16, .22)], .008, STEEL)
    for y, c in ((-.15, (.02, .10, .03)), (-.02, (.10, .05, .01))):
        with t.at(-2.72, y, 2.12):
            t.turn([(.032, 0), (.032, .13), (.012, .18), (.012, .23), (0, .23)], S("plastic", c, wear=0), 10, caps=False)
    with t.at(1.35, .86, 2.10):
        t.turn([(.04, 0), (.03, .10), (.012, .14)], DARK, 8)
        t.tube([(0, 0, .12), (-.02, 0, 1.0), (-.14, 0, 1.9), (-.32, 0, 2.45)], .008, BLACKP, 5)
        t.grid(lambda u, v: (-.31 - .42 * u, .03 * math.sin(u * 7), 2.43 - .18 * (1 - v) * (1 - u) - .09 * u - .05 * u), 6, 2, S("canvas", DUCK.col, wear=0), thick=.004)
    t.solid([(x, y, z) for x in (-3.5, 2.8) for y in (-1.4, 1.4) for z in (.3, 1.35)] + [(3.58, y, 1.24) for y in (-.88, .88)] + [(x, y, 2.12) for x in (-3.5, 1.85) for y in (-1.02, 1.02)])
    t.solid([(x, y, z) for x, z in ((-3.55, .84), (-3.55, .6), (-4.5, .0), (-4.5, .05)) for y in (-.74, .74)])


@model(7.4)
def troop_carrier_b(t):
    """eight-wheeled armoured troop carrier, tall rolled hull with a friendly face, rear ramp down, a big bath duck in the roof ring; 8.2 x 2.9 m"""
    X, R = (2.35, .85, -.75, -2.35), .60
    ZB = 1.16

    def ring(x, w, zt, r, k=.05):
        n = (7, 4, 2)[t.lod]
        q = [(w - .04, ZB), (w, ZB + .10)]
        q += [(w - k - r + r * math.cos(math.radians(90 * i / n)), zt - r + r * math.sin(math.radians(90 * i / n))) for i in range(n + 1)]
        full = q + [(-y, z) for y, z in q[::-1]]
        return [(x, y, z) for y, z in full]
    st = [(-3.45, 1.38, 2.26, .36), (1.95, 1.38, 2.26, .36), (2.40, 1.34, 2.14, .34)]
    t.loft([ring(*q) for q in st], CAMO, caps=(False, False), smooth=40)
    t.loft([ring(2.40, 1.34, 2.14, .34), ring(2.95, 1.26, 1.66, .22)], CAMO, caps=(False, False), smooth=30)
    t.loft([ring(2.95, 1.26, 1.66, .22), ring(3.30, 1.16, 1.58, .22), ring(3.48, 1.06, 1.48, .20), ring(3.55, .96, 1.38, .16)], CAMO, caps=(False, True), smooth=50)
    facets(t, dict(a=(3.40, .84, ZB + .02), b=(3.0, .80, .60), c=(-3.45, .80, .60), d=(-3.45, .84, ZB + .02), e=(2.9, 1.3, ZB + .02), f=(-3.45, 1.34, ZB + .02)),
           [["a", "a-", "b-", "b"], ["a", "b", "c", "d"], ["b", "b-", "c-", "c"], ["a", "d", "f", "e"]], CAMO, .016)
    with t.on((-3.45, 0, 0), (0, -1, 0), UP):
        o = [(-.80, .60), (.80, .60), (.84, ZB - .001)] + [(y, z) for _, y, z in ring(0, 1.38, 2.26, .36)] + [(-.84, ZB - .001)]
        hole = soften([(-.74, .84), (.74, .84), (.74, 2.06), (-.74, 2.06)], .10)
        t.plate(o, .05, CAMO, e=.014, holes=[hole])
        t.plate(inset(hole, -.05), .018, CAMO, e=.006, z=.05, holes=[hole], inner=RUBBERB)
    troop_room(t, -3.45, -.6, [(-.77, .84), (.77, .84), (.80, 1.22), (1.30, 1.26), (1.26, 1.9), (1.0, 2.19), (-1.0, 2.19), (-1.26, 1.9), (-1.30, 1.26), (-.80, 1.22)], .84, 1.20)
    ramp(t, -3.52, .76, .84, 1.28, 39)
    running8(t, X, R, 1.18, .38)
    def strap(x, d=.05, e=.011):                                          # bolted band over a joint of the roof plates
        o = [p for p in ring(x, 1.38, 2.26, .36) if p[2] > 1.87]
        q = [[(x + a, y * (1 + k / 1.35), z + k * (z > 2.0)) for _, y, z in o] for a, k in ((d, 0), (d - .003, e), (.003 - d, e), (-d, 0))]
        t.loft(q, CAMO, close=False, smooth=35, worn=.30)
        rivets(t, [((x + a, -.90 + .225 * i, 2.26 + e), (0, 0, 1)) for a in (-.028, .028) for i in range(9)], .013, CAMO)
    for x in (1.06, -.58, -2.16):
        strap(x)
    bead = lambda x, w, zt, r, k=.006: [(px, y * (1 + k / w), z + k * (z > zt - .1)) for px, y, z in ring(x, w, zt, r) if z > ZB + .05]      # noqa: E731
    for q in ((2.40, 1.34, 2.14, .34), (2.95, 1.26, 1.66, .22)):           # welds where the hull bends
        seam(t, bead(*q, .002), .011)
    flange = [[(x, y, z) for x, y, z in bead(x, 1.16 + .10 * (3.30 - x) / .35, 1.58 + .08 * (3.30 - x) / .35, .22, k)] for x, k in ((3.33, .0), (3.325, .016), (3.275, .016), (3.27, .0))]
    t.loft(flange, CAMO, close=False, smooth=35, worn=.35)                 # the nose is bolted on
    rivets(t, [((3.30, -.84 + .14 * i, 1.596), (.25, 0, 1)) for i in range(13)] + [((3.30, s * 1.155, 1.16 + .08 * i), (.1, s, 0)) for s in (-1, 1) for i in range(3)], .015, CAMO)
    with t.on((3.27, 0, 1.586), (0, 1, 0), (-.35, 0, .08)):                # plates added later below the windows
        for a, b in ((-.94, -.24), (.24, .94)):
            t.plate(soften([(a, .02), (b, .02), (b, .27), (a, .27)], .05), .020, CAMO.but(wear=1), e=.007)
            with t.at(0, 0, .020):
                t.bolts([(x, y) for x in (a + .06, (a + b) / 2, b - .06) for y in (.065, .225)], .015, CAMO, h=.012)
        t.decal("m_scuff", (.52, .15, .0205), (1, 0, 0), (0, 1, 0), .46, .18)
        t.decal("m_nass", (-.55, .15, .0205), (1, 0, 0), (0, 1, 0), .60, .20)
    cable = STEEL.but(col=(.30, .29, .27))                                 # tow cable in clips across the nose
    zn = lambda x: 1.58 - (x - 3.30) * .10 / .18 + .020      # noqa: E731
    t.tube([(3.37, -.78, zn(3.37)), (3.40, -.55, zn(3.40)), (3.43, -.25, zn(3.43)), (3.44, 0, zn(3.44)), (3.43, .25, zn(3.43)), (3.40, .55, zn(3.40)), (3.37, .78, zn(3.37))], .016, cable, 7)
    for y in (-.66, -.22, .22, .66):
        with t.at(3.44 - .11 * y * y, y, zn(3.44 - .11 * y * y) - .020, pitch=29):
            t.box(-.034, .034, -.022, .022, .0, .040, DARK, e=.008)
    for s in t.sides():
        with t.at(3.35, .86, zn(3.35), yaw=105, pitch=0):
            t.tube([(.055 * math.cos(k * .5236), .036 * math.sin(k * .5236), 0) for k in range(12)], .012, STEEL, 6, closed=True)
            t.rod((-.10, 0, 0), (-.04, 0, 0), .023, STEEL, 9)
        seam(t, [(x, .972, 2.262) for x in (-3.42, -1.5, .6, 2.38)], .009)
        for x in (-2.9, -1.0, .9):                                        # dust thrown up over the skirt, water below the racks
            t.decal("m_dreck", (x, 1.37, 1.26), (-1, 0, 0), UP, 1.5, .34, bend=True)
        for x in (1.3, -.9, -1.9):
            t.decal("m_nass", (x, 1.36, 1.75), (-1, 0, 0), UP, .8, .26, bend=True, lift=.006)
        with t.at(-.38, .80, 2.262, yaw=180):
            axe(t) if s > 0 else shovel(t, 1.0)
        for x in (2.15, -1.2, -3.2):                                      # lifting eyes
            t.tube([(x - .06, .97, 2.25), (x - .045, .99, 2.335), (x + .045, .99, 2.335), (x + .06, .97, 2.25)], .016, CAMO, 6, bend=.03)
        skirt(t, -3.45, 2.95, ZB + .12, 1.00, X, R, .70, 1.345, 1.392)
        # windscreen: armoured glass, flap folded up like an eyelid
        with t.on((2.95, 0, 1.66), (0, 1, 0), (-.55, 0, .48)):
            t.plate(rect(.12, .98, .14, .62, .07), .035, CAMO, e=.012, holes=[rect(.19, .91, .21, .55, .05)])
            t.plate(rect(.18, .92, .20, .56, .05), .012, PANE, e=0)
            with t.at(.55, .66, .03):
                t.rod((-.40, 0, 0), (.40, 0, 0), .017, STEEL, 8)
        with t.on((2.43, .55, 2.17), (0, 1, 0), (.50, 0, .10)):
            t.plate(rect(-.42, .42, .0, .40, .06), .030, CAMO, e=.010)
            t.plate(rect(-.30, .30, .10, .30, .04), .012, CAMO, e=.008, z=.030)
        for y in (.25, .85):
            t.rod((2.62, y, 2.02), (2.86, y, 2.24), .011, STEEL, 6)
        with t.at(3.16, 1.02, 1.74):
            headlamp(t, .105, CAMO, post=.10)
        with t.on((3.51, .50, ZB - .05), (0, 1, 0), (.40, 0, .56)):
            shackle(t)
        with t.on((2.6, 1.478, 0), (-1, 0, 0), (0, -.078, 1)):
            for x0, x1 in ((.75, 2.35), (2.45, 4.05), (4.15, 5.95)):
                t.plate(rect(x0, x1, 1.36, 1.84, .05), .022, CAMO, e=.008)
                t.bolts([(a, b) for a in (x0 + .07, (x0 + x1) / 2, x1 - .07) for b in (1.42, 1.78)], .020, CAMO, h=.014)
        t.decal("emblem", (1.05, 1.353, 1.60), (-1, 0, 0), (0, -.078, 1), .36, lift=.03)
        t.decal("t613", (-.65, 1.353, 1.60), (-1, 0, 0), (0, -.078, 1), .70, lift=.03)
        for x in (1.6, .3, -1.0, -2.3, -3.1):
            t.tube([(x, 1.33, 1.90), (x, 1.50, 1.88), (x, 1.50, 2.06)], .013, DARK, 6, bend=.03)
        t.tube([(1.62, 1.50, 2.05), (-3.12, 1.50, 2.05)], .013, DARK, 6)
        if s > 0:
            roll(t, (1.55, 1.40, 2.01), (-.7, 1.40, 2.01), .10, CANVASC.but(look=0, col=(.10, .105, .045)), garnish=True, n=5)
            roll(t, (-.85, 1.40, 2.01), (-2.2, 1.40, 2.01), .09, CANVAS, n=3)
        else:
            roll(t, (1.55, 1.40, 2.01), (.0, 1.40, 2.01), .10, CANVAS, n=4)
            with t.on((.80, 1.370, 1.60), (-1, 0, 0), (0, -.078, 1)):
                axe(t)
        for x in (-2.45, -2.88):
            with t.at(x, 1.40, 1.62):
                rucksack(t, CANVAS if x < -2.6 else CANVASC.but(look=0, col=(.115, .12, .055)))
        rail(t, [(1.44, 1.38, .99), (1.44, 1.42, .74), (1.76, 1.42, .74), (1.76, 1.38, .99)], .016, DARK)
        with t.on((-3.502, 1.12, 1.45), (0, -1, 0), UP):
            tail_lamp(t)
        with t.on((-3.502, .60, .73), (0, -1, 0), UP):
            shackle(t)
    # nose: grille like a smile, number plate
    with t.on((3.552, 0, 1.27), (0, 1, 0), UP):
        o = soften([(-.52, .06), (-.44, -.06), (.44, -.06), (.52, .06)], .03)
        t.plate(o, .004, BLACKP.but(shade=.4), e=0)
        t.plate(inset(o, -.035), .03, CAMO, e=.010, holes=[o])
        for i in range(11 if t.lod == 0 else 5):
            x = -.42 + .84 * i / (10 if t.lod == 0 else 4)
            t.box(x - .010, x + .010, -.06, .06, .004, .024, CAMO, e=.004)
    with t.on((3.22, 0, .90), (0, 1, 0), (.40, 0, .56)):
        t.decal("m_kz2", (0, 0, .035), (1, 0, 0), (0, 1, 0), .46)
    with t.at(3.05, 0, 1.62):
        t.decal("emblem", (.12, 0, .035), (0, 1, 0), (-1, 0, .25), .36, bend=True)
    for y in (-.55, .55):
        with t.at(1.55, y, 2.255):
            hatch(t, .27, 0)
            with t.at(.42, 0, 0):
                periscope(t)
    with t.at(.35, 0, 2.25):                                              # ring that was meant for something else
        t.turn([(.62, 0), (.60, .10), (.54, .12), (.50, .12), (.48, .0)], CAMO, 30, caps=False)
        t.turn([(.0, .02), (.50, .02)], BLACKP, 24, caps=False)
        if t.lod == 0:
            for a in range(16):
                with t.at(.57 * math.cos(a * .3927), .57 * math.sin(a * .3927), .11):
                    t.turn([(.018, 0), (.014, .016)], CAMO, 6)
        with t.at(-.02, 0, .03):
            duck(t, 1.08)
    for s in t.sides():
        with t.on((-3.502, 1.06, 1.80), (0, -1, 0), UP):                  # warning plate on both sides of the ramp
            t.plate(rect(-.27, .27, -.145, .145, .03), .010, YELLOW, e=.004)
            t.decal("m_ente", (0, 0, .010), (1, 0, 0), (0, 1, 0), .52, .26, lift=.002)
    with t.at(-1.4, .0, 2.26):
        t.plate(rect(-.50, .50, -.62, .62, .06), .035, CAMO, e=.012)
        t.box(-.02, .02, -.62, .62, .03, .05, CAMO, e=.006)
        for x in (-.26, .26):
            for y in (-.63, .63):
                t.box(x - .06, x + .06, y - .03, y + .03, .0, .055, CAMO, e=.008)
            rail(t, [(x, -.12, .03), (x, -.12, .09), (x, .12, .09), (x, .12, .03)], .011, STEEL)
    with t.at(-2.65, -.45, 2.265, yaw=4):
        for i in range(3):
            with t.at(-.3 + i * .22, 0, 0, yaw=90):
                jerrycan(t)
    roll(t, (-2.9, .55, 2.36), (-2.1, .62, 2.36), .11, CANVAS.dark(.8), n=2)
    with t.at(1.0, -1.02, 2.12):
        t.turn([(.05, .06), (.03, .16), (.012, .20)], DARK, 8)
        t.tube([(0, 0, .18), (-.02, 0, 1.0), (-.14, 0, 1.9), (-.32, 0, 2.45)], .008, BLACKP, 5)
    t.solid([(x, y, z) for x in (-3.45, 2.3) for y in (-1.38, 1.38) for z in (.3, 2.2)])
    t.solid([(x, y, z) for x in (2.3, 3.5) for y in (-1.2, 1.2) for z in (.4, 1.6)])
    t.solid([(x, y, z) for x, z in ((-3.5, .84), (-3.5, .6), (-4.5, .0), (-4.5, .05)) for y in (-.76, .76)])
    t.solid([(.35 + .6 * math.cos(a), .6 * math.sin(a), z) for a in range(0, 6) for z in (2.2, 3.1)])


# ------------------------------------------------------------------ scout cars
def smooth_rows(rows, x):
    """values of a table (x, a, b ...) at x, rounded between the rows"""
    i = max(0, min(len(rows) - 2, next((j for j in range(len(rows) - 1) if rows[j + 1][0] <= x), len(rows) - 2)))      # rows run from front to back
    p = [rows[max(0, i - 1)], rows[i], rows[i + 1], rows[min(len(rows) - 1, i + 2)]]
    f = (x - p[1][0]) / (p[2][0] - p[1][0])
    d = lambda a, b, k: (b[k] - a[k]) / (b[0] - a[0]) * (p[2][0] - p[1][0]) if b[0] != a[0] else 0      # noqa: E731
    h = lambda k: (2 * f ** 3 - 3 * f ** 2 + 1) * p[1][k] + (f ** 3 - 2 * f ** 2 + f) * d(p[0], p[2], k) + (3 * f ** 2 - 2 * f ** 3) * p[2][k] + (f ** 3 - f ** 2) * d(p[1], p[3], k)      # noqa: E731
    return [h(k) for k in range(1, len(rows[0]))]


def axle(t, x, r, y, n=5, top=.30):
    """live axle on leaf springs"""
    t.rod((x, -y, r), (x, y, r), .05, DARK, 10)
    t.ball((x, .06, r), .14, DARK, 12, squash=(1, .8, 1))
    for s in t.sides():
        for i in range(n):
            L = .42 - .07 * i
            t.tube([(x - L, y * .55, r + top - .10 - .02 * i), (x, y * .55, r + .09 - .012 * i), (x + L, y * .55, r + top - .10 - .02 * i)], .013, DARK, 4, bend=.4)


@model(4.3)
def scout_car(t):
    """small scout car with a round riveted hull, serves as driving school car; 4.3 x 2.2 m, roadside or parking area"""
    R, X = .50, (1.32, -1.30)
    DENTS = [(1.22, 1.15, .13, .016), (1.42, 2.15, .10, .012), (.30, .75, .12, .012), (-1.05, 2.55, .16, .018), (-1.30, .55, .12, .014), (-.25, 2.75, .14, .014), (1.05, .35, .12, .012), (-1.45, 1.75, .14, .014)]      # x, angle, radius, depth
    rows = [(2.06, .34, .70, .98), (1.96, .46, .62, 1.10), (1.55, .62, .55, 1.26), (1.12, .70, .53, 1.50), (.72, .74, .52, 1.80), (.25, .76, .52, 1.90), (-.45, .76, .52, 1.88), (-.95, .72, .53, 1.66), (-1.45, .62, .55, 1.42), (-1.92, .46, .62, 1.24), (-2.06, .34, .70, 1.10)]
    g = lambda q: math.copysign(abs(q) ** (2 / 2.9), q) if abs(q) > 1e-9 else 0      # noqa: E731

    def P(x, a, k=0.0):
        """point of the hull at x, angle a (0 = left, 90 = top), k outside of it"""
        w, z0, z1 = smooth_rows(rows, x)
        a = math.radians(a)
        q = V((x, w * g(math.cos(a)), (z0 + z1) / 2 + (z1 - z0) / 2 * g(math.sin(a))))
        for dx, da, r, h in DENTS:
            b = ((x - dx) / r) ** 2 + ((a - da) * .7 / r) ** 2
            if b < 6:
                q = V((q.x, *(V((q.y, q.z, 0)) - V((math.cos(a), math.sin(a), 0)) * h * math.exp(-b)).xy))
        return q + N(x, math.degrees(a)) * k if k else q

    def N(x, a):
        return (P(x - .01, a) - P(x + .01, a)).cross(P(x, a + 1) - P(x, a - 1)).normalized()

    def plane(x, a):
        """frame on the hull, reading direction level"""
        n = N(x, a)
        side = V(UP).cross(n).normalized()
        return t.on(P(x, a), side, n.cross(side))
    t.grid(lambda u, v: P(2.06 - 4.12 * u, 360 * v), 44, 44, CAMO, smooth=50)
    for x, d in ((2.06, 1), (-2.06, -1)):
        t.poly([P(x, a * 15 * d) for a in range(24)], CAMO)
    for x in (1.72, .80, -.72, -1.62):                                     # straps over the joints of the sheets, riveted
        t.grid(lambda u, v: P(x + .045 - .09 * u, -20 + 220 * v, .009), 1, 30, CAMO, smooth=50)
        for d in (-1, 1):
            t.grid(lambda u, v: P(x + d * .045, -20 + 220 * v, .009 * (u if d < 0 else 1 - u)), 1, 30, CAMO, smooth=50)
        rivets(t, [(P(x + dx, a, .009), N(x, a)) for a in range(-12, 196, 9) for dx in (-.026, .026)], .011)
    # bonnet lid in two halves with a piano hinge, grips and clamps; welds lengthwise over cab and tail
    for s in t.sides():
        t.grid(lambda u, v: P(1.62 - .74 * u, 46 + 42.5 * v, .013), 10, 8, CAMO, smooth=50, thick=.014)
        for x in (1.05, 1.46):
            with plane(x, 42):
                t.box(-.030, .030, -.050, .060, .0, .012, CAMO, e=.004)
                t.box(-.013, .013, -.045, .050, .012, .028, STEEL, e=.005)
                t.rod((-.020, -.03, .022), (.020, -.03, .022), .010, STEEL, 7)
        with plane(1.26, 66):
            rail(t, [(-.06, 0, .01), (-.06, 0, .055), (.06, 0, .055), (.06, 0, .01)], .010, STEEL)
        for i in range(6 if t.lod == 0 else 0):                            # air slots
            x = 1.16 + i * .062
            t.grid(lambda u, v: P(x - .04 * u, 52 + 9 * v, .013 + .020 * u * (1 - abs(2 * v - 1) ** 6)), 2, 5, CAMO, thick=.003, back=BLACKP)
        seam(t, [P(.72 - .11 * i, 58, .003) for i in range(13)], .008)
        seam(t, [P(-1.66 - .05 * i, 58, .003) for i in range(7)], .008)
        seam(t, [P(x, a, .003) for x in (-.36,) for a in range(-20, 59, 6)], .008)
    for i in range(6):
        t.rod(P(1.63 - .125 * i, 90, .018), P(1.63 - .125 * i - .115, 90, .018), .012, STEEL if i % 2 else CAMO, 7)
    for s in (0, 180):                                                     # belt seam
        rivets(t, [(P(x, abs(s - 8), 0), N(x, abs(s - 8))) for x in [1.62 - .1 * i for i in range(32)] if min(abs(x - q) for q in (1.72, .80, -.72, -1.62)) > .07], .011)
    # eyes: two look-out flaps folded up, glass behind
    for s in t.sides():
        with plane(.98, 66):
            t.plate(rect(-.17, .17, -.11, .11, .05), .080, CAMO, e=.010, holes=[rect(-.125, .125, -.065, .065, .03)], z=-.035)
            t.plate(rect(-.13, .13, -.07, .07, .03), .010, PANE, e=0, z=.022)
            t.rod((-.15, .115, .045), (.15, .115, .045), .014, STEEL, 8)
            with t.at(0, .115, .045, roll=58):
                t.plate(rect(-.16, .16, .0, .20, (.01, .01, .05, .05)), .018, CAMO, e=.007)
                t.box(-.05, .05, .05, .065, .018, .024, BLACKP, e=0)
            for x in (-.14, .14):
                t.box(x - .012, x + .012, -.098, -.078, .04, .052, STEEL, e=.003)
        # mudguards, running board with tool box
        for x, a0, a1 in ((X[0], 12, 166), (X[1], 14, 168)):
            with t.at(0, 0, R - .56):
                fender(t, x, .625, .66, 1.14, a0, a1, CAMO, .05, .05)
            for a in (50, 120):
                q = math.radians(a)
                t.rod((x + .60 * math.cos(q), 1.0, R + .58 * math.sin(q)), (x + .5 * math.cos(q), .55, R + .44 * math.sin(q)), .014, DARK, 6)
        t.box(-.62, .68, .70, 1.12, .50, .525, TREAD, e=.008)
        t.box(-.62, .68, 1.105, 1.125, .46, .535, CAMO, e=.006)
        for x in (-.45, .5):
            t.box(x - .02, x + .02, .5, 1.08, .46, .50, DARK, e=.006)
        with t.at(1.72, .70, 1.27):
            headlamp(t, .125, CAMO, post=.30)
        with t.at(X[0] + .12, 1.02, R + .635):
            t.turn([(.025, -.03), (.034, 0), (.034, .02), (.0, .03)], CAMO, 12, axis="x", sts=[CAMO, CAMO, LAMPO])
        with t.on((-2.02, .42, .94), (0, -1, 0), (.1, 0, 1)):
            tail_lamp(t)
        # side door, half-round handles, look-out slit
        t.grid(lambda u, v: P(.42 - .74 * u, -14 + 58 * v, .014), 8, 10, CAMO, smooth=50, thick=.013)
        for a in (0, 30):
            t.rod(P(.44, a, .018), P(.44, a + 9, .018), .015, STEEL, 7)
        with plane(-.22, 22):
            rail(t, [(-.0, -.06, .01), (0, -.06, .05), (0, .06, .05), (0, .06, .01)], .010, STEEL)
        with plane(.10, 39):
            t.plate(rect(-.14, .14, -.045, .045, .02), .030, CAMO, e=.010)
            t.box(-.09, .09, -.008, .008, .030, .032, BLACKP.but(shade=.3), e=0)
        t.decal("emblem", tuple(P(.07, 12, .018)), (-1, 0, 0), (0, -.08, 1), .30, bend=True)
        t.decal("n4", tuple(P(-1.12, 24, .03)), (-1, 0, 0), (0, -.4, 1), .24, .24, bend=True)
        with t.on((1.96, .30, .74), (0, 1, 0), (.2, 0, 1)):
            shackle(t)
    with t.at(.44, 1.0, .525):
        t.box(-.18, .18, -.10, .12, .0, .25, CAMO, e=.016)
        t.box(-.19, .19, -.11, .13, .215, .262, CAMO, e=.012)
        t.box(-.02, .02, .13, .145, .17, .24, STEEL, e=.004)
    with t.at(-.05, .985, .525):
        jerrycan(t)
    for x in (-.42, -.05, .32):
        with t.at(x, -.98, .525):
            jerrycan(t, OLIVE if x else RED)
    t.tube([(-.60, -.88, .74), (-.60, -1.09, .74), (.52, -1.09, .74), (.52, -.88, .74)], .009, DARK, 5, bend=.03)
    # bumpers
    for x, d in ((2.22, 1), (-2.22, -1)):
        t.tube([(x - d * .30, -.98, .60), (x - d * .04, -.72, .60), (x, 0, .60), (x - d * .04, .72, .60), (x - d * .30, .98, .60)], .034, CAMO, 9, bend=.25)
        for y in (-.32, .32):
            t.rod((x - d * .02, y, .60), (x - d * .36, y, .68), .024, DARK, 7)
    with t.on((2.262, 0, .61), (0, 1, 0), UP):
        t.plate(rect(-.24, .24, -.065, .065, .01), .008, WHITE, e=.003, z=-.006)
        t.decal("m_kz3", (0, 0, .002), (1, 0, 0), (0, 1, 0), .46)
    with t.on((2.065, 0, .86), (0, 1, 0), UP):                             # radiator slots as a mouth
        for i in range(5):
            x = -.20 + .10 * i
            t.plate(rect(x - .028, x + .028, -.075, .075, .027), .012, CAMO, e=.006, holes=[rect(x - .016, x + .016, -.062, .062, .015)])
            t.plate(rect(x - .016, x + .016, -.062, .062, .015), .003, BLACKP.but(shade=.3), e=0)
    with t.on((-2.062, 0, .90), (0, -1, 0), UP):                           # flap of the engine with number plate
        t.plate(soften([(-.27, -.10), (.27, -.10), (.27, .08), (.20, .17), (-.20, .17), (-.27, .08)], .04), .025, CAMO, e=.009)
        for x in (-.17, .17):
            t.rod((x - .05, .165, .028), (x + .05, .165, .028), .013, STEEL, 7)
        rail(t, [(-.06, .09, .02), (-.06, .09, .06), (.06, .09, .06), (.06, .09, .02)], .009, STEEL)
        t.plate(rect(-.21, .21, -.085, .025, .01), .006, WHITE, e=.002, z=.025)
        t.decal("m_kz3", (0, -.03, .032), (1, 0, 0), (0, 1, 0), .38)
    # engine louvres, exhaust
    for s in t.sides():
        for i in range(6 if t.lod == 0 else 0):
            x = -1.12 - .075 * i
            t.grid(lambda u, v: P(x - .05 * u, 40 + 24 * v, .004 + .024 * u * (1 - abs(2 * v - 1) ** 6)), 2, 6, CAMO, thick=.003, back=BLACKP)
    exhaust(t, [(-1.55, -.60, .80), (-1.66, -.78, .92), (-1.72, -.80, 1.22), (-2.22, -.74, 1.26)], .032)
    with t.at(-1.78, -.795, 1.226, yaw=-173, pitch=3):
        t.turn([(.034, 0), (.065, .03), (.065, .30), (.034, .33)], HOT, 14, axis="x", caps=False)
    for x in X:
        axle(t, x, R, .86)
        for s in (1, -1):
            t.wheel(x, s * .93, R, R, .27, RIM, side=s, lugs=20, bolts=6)
    # cupola with open lid and the sign of the driving school
    with t.at(-.10, 0, 1.86):
        t.turn([(.44, -.04), (.43, .05), (.405, .24), (.37, .275), (.31, .275)], CAMO, 30, caps=False)
        rivets(t, [((.428 * math.cos(a), .428 * math.sin(a), .07), (math.cos(a), math.sin(a), 0)) for a in [i * .2618 for i in range(24)]], .011)
        for a in range(0, 360, 45):
            with t.at(yaw=a):
                with t.on((.418, 0, .15), (0, 1, 0), (-.13, 0, 1)):
                    t.plate(rect(-.075, .075, -.035, .035, .02), .022, CAMO, e=.008)
                    t.box(-.05, .05, -.007, .007, .022, .024, BLACKP.but(shade=.3), e=0)
        with t.at(0, 0, .27):
            hatch(t, .30, 112, deep=.20)
            teacher(t)
    for y in (-.28, .28):
        t.rod((.72, y, 1.78), (.72, y, 1.98), .012, STEEL, 6)
    t.box(.69, .75, -.44, .44, 1.96, 2.15, WHITE, e=.012)
    t.decal("m_fahrschule", (.75, 0, 2.055), (0, 1, 0), UP, .84)
    t.decal("m_fahrschule", (.69, 0, 2.055), (0, -1, 0), UP, .84)
    for y in (-.30, .30):                                                  # second pair of mirrors for the teacher
        t.tube([(.82, y * 2.0, 1.55), (.95, y * 3.0, 1.62), (.95, y * 3.0, 1.78)], .010, BLACKP, 6, bend=.04)
        with t.at(.95, y * 3.0, 1.84):
            t.turn([(.0, .018), (.085, .012), (.09, 0), (.082, -.006), (.0, -.006)][::-1], BLACKP, 18, axis="x", caps=False, sts=[PANE, BLACKP, BLACKP, BLACKP])
    roll(t, (-.98, -.55, 1.70), (-.98, .55, 1.70), .10, CANVASC.but(look=0, col=(.10, .105, .045)), garnish=True, n=3)
    with t.at(-.62, .48, 1.78):
        t.turn([(.04, 0), (.025, .08), (.012, .11)], DARK, 8)
        t.tube([(0, 0, .1), (-.02, 0, .8), (-.20, 0, 1.7)], .006, BLACKP, 5)
    t.solid([(x, y, z) for x in (-2.1, 2.1) for y in (-1.1, 1.1) for z in (.3, 1.1)])
    t.solid([(x, y, z) for x, z in ((1.9, 1.1), (.75, 1.8), (-.8, 1.8), (-1.9, 1.2)) for y in (-.72, .72)])


def gull(t, st=WHITE):
    """sitting seagull, 45 cm long, looking along +x"""
    wing, beak = S("plastic", (.30, .32, .33), wear=0), S("plastic", (.75, .38, .02), wear=0)
    with t.at(0, 0, .11):
        lump(t, .20, .092, .095, st, 2.1, (18, 10), fn=lambda x, y, z: (x, y * (1 - .6 * max(0, -x / .2)), z + .9 * max(0, -x) ** 2 + .5 * max(0, x) ** 1.6))
        for s in t.sides():
            with t.at(-.055, .074, .045, yaw=9, pitch=10):
                lump(t, .19, .020, .058, wing, 2.1, (16, 8), fn=lambda x, y, z: (x, y, z * (1 - .5 * max(0, -x / .19))))
            with t.at(-.26, .022, .080, yaw=5, pitch=10):
                lump(t, .075, .010, .016, BLACKP, 2.2, (10, 5))
    t.tube([(.11, 0, .15), (.15, 0, .20), (.165, 0, .25), (.170, 0, .285)], [.070, .052, .042, .042], st, 12)
    with t.at(.182, 0, .295):
        lump(t, .058, .043, .043, st, 2, (14, 8))
    t.rod((.228, 0, .292), (.275, 0, .286), .013, beak, 8, r2=.009)
    t.rod((.275, 0, .286), (.292, 0, .270), .009, beak, 6, r2=.003)
    for y in (-.036, .036):
        t.ball((.206, y, .308), .008, BLACKP, 6)


def bent_guard(t, o, y0, y1, st=CAMO):
    """mudguard from y0 to y1 (outside) bent along the side view o, its outer edge turned down and rolled over a wire"""
    sec = [(0, 0), (.80, .0), (.90, -.006), (.965, -.022), (1, -.055)]
    m = V((sum(p[0] for p in o) / len(o), sum(p[1] for p in o) / len(o) - .6))

    def skin(u, v):
        p = o[round(u * (len(o) - 1))]
        w, h = sec[round((1 - v) * 4)]
        n = (V((p[0], p[1])) - m).normalized()
        return (p[0] + n.x * h, y0 + (y1 - y0) * w, p[1] + n.y * h)
    t.grid(lambda u, v: skin(1 - u, 1 - v), len(o) - 1, 4, st, smooth=40, thick=.008)
    t.tube([skin(i / (len(o) - 1), 0) for i in range(len(o))], .013, st, 7)


@model(4.3)
def scout_car_b(t):
    """small scout car of flat slanted plates with a searchlight; a seagull breeds on the roof hatch; 4.4 x 2.2 m, roadside or parking area"""
    R, X = .52, (1.36, -1.36)
    P = dict(A=(2.02, .46, .58), B=(1.98, .46, 1.12), C=(.78, .62, 1.32), D=(.38, 1.0, 1.02), E=(.36, .60, 1.90), F=(-.66, .60, 1.90), G=(-.38, 1.0, 1.02), H=(-.98, .62, 1.40), I=(-2.04, .48, 1.22), J=(-2.0, .48, .60), K=(.66, .62, .52), L=(-.66, .62, .52))
    facets(t, P, [["A-", "A", "B", "B-"], ["B-", "B", "C", "C-"], ["C-", "C", "E", "E-"], ["E", "F", "F-", "E-"], ["H", "H-", "F-", "F"], ["H", "I", "I-", "H-"], ["J", "J-", "I-", "I"], ["A", "A-", "K-", "K"], ["K", "K-", "L-", "L"], ["L", "L-", "J-", "J"],
                  ["A", "K", "C", "B"], ["K", "D", "C"], ["C", "D", "E"], ["D", "G", "F", "E"], ["G", "H", "F"], ["K", "L", "G", "D"], ["G", "L", "H"], ["L", "J", "I", "H"]], CAMO, .018)
    for x in X:
        axle(t, x, R, .88)
        for s in (1, -1):
            t.wheel(x, s * .95, R, R, .30, RIM, side=s, lugs=18, bolts=6)
    # slanted windscreen plate: two flaps, one up, one down
    w = V(P["E"]) - V(P["C"])
    with t.on((.78, 0, 1.32), (0, 1, 0), (w.x, 0, w.z)):
        for y, up in ((-.29, 1), (.29, 0)):
            with t.at(y, .33, 0):
                t.plate(rect(-.23, .23, -.15, .15, .04), .022, CAMO, e=.008, holes=[rect(-.17, .17, -.085, .085, .03)])
                t.plate(rect(-.18, .18, -.095, .095, .03), .008, PANE, e=0)
                t.rod((-.20, .15, .035), (.20, .15, .035), .016, STEEL, 8)
                with t.at(0, .15, .035, roll=70 if up else -178):
                    t.plate(rect(-.21, .21, .0, .27, (.01, .01, .04, .04)), .020, CAMO, e=.008, z=-.01)
                    t.box(-.12, .12, .125, .140, -.014 if not up else .01, .013 if up else -.010, BLACKP.but(shade=.3), e=0)
        t.bolts([(x, y) for x in (-.55, -.05, .05, .55) for y in (.08, .62)], .018, CAMO, h=.012)
    # bonnet: hinged lid with louvres, filler, radiator flaps
    b = V(P["C"]) - V(P["B"])
    with t.on((1.98, 0, 1.12), (0, 1, 0), (b.x, 0, b.z)):
        t.plate(rect(-.40, .40, .12, 1.08, .05), .022, CAMO, e=.009)
        for s in (-1, 1):
            for i in range(8 if t.lod == 0 else 0):
                y = .28 + i * .09
                t.grid(lambda u, v: (s * .22 - .12 + .24 * u, y + .055 * v, .022 + .026 * (1 - v) * (1 - abs(2 * u - 1) ** 6)), 6, 2, CAMO, thick=.003, back=BLACKP)
            t.box(s * .30 - .04, s * .30 + .04, 1.05, 1.14, 0, .045, CAMO, e=.008)
            t.box(s * .30 - .018, s * .30 + .018, .06, .16, 0, .040, STEEL, e=.006)
    with t.on((2.0, 0, .85), (0, 1, 0), (-.04, 0, .54)):
        o = rect(-.36, .36, -.17, .17, .03)
        t.plate(rect(-.40, .40, -.21, .21, .04), .030, CAMO, e=.010, holes=[o])
        t.plate(o, .004, BLACKP.but(shade=.35), e=0)
        for i in range(6 if t.lod == 0 else 3):
            y = -.14 + .28 * i / (5 if t.lod == 0 else 2)
            with t.at(0, y, .018, roll=-40):
                t.box(-.36, .36, -.030, .030, -.004, .004, CAMO, e=0)
    for s in t.sides():
        # mudguards: one bent sheet, rolled outer edge, triangular supports, rubber flap behind
        for x, k in ((X[0], 1), (X[1], -1)):
            o = soften([(x + .63, .80), (x + .50, 1.07), (x + .24, 1.165), (x - .26, 1.165), (x - .52, 1.05), (x - .65, .78)], .09, 4 if t.lod == 0 else 2)
            bent_guard(t, o, .60, 1.13)
            for px, pz, d in ((x + .36, 1.10, 1), (x - .38, 1.09, -1)):
                with t.on((px, .60, pz), (0, 1, 0), UP):
                    t.plate([(0, .02), (0, -.24), (.06, -.24), (.42, .0), (.42, .02)], .012, CAMO, e=.004, z=-.006)
            for y in (.70, .98) if t.lod == 0 else ():                    # stiffening ribs
                t.tube([(px, y, pz + .002) for px, pz in o[2:-2]], .011, CAMO, 5)
            with t.at(x - .645, .87, .80):
                t.box(-.012, .0, -.25, .25, -.30, .02, RUBBERB, e=.004)
                t.box(-.020, -.010, -.25, .25, -.02, .02, STEEL, e=.003)
        with t.at(1.86, .62, 1.10):
            headlamp(t, .11, CAMO, post=.02)
            t.rod((-.03, -.02, -.06), (-.06, -.16, -.10), .024, CAMO, 7)
        # side: small door with handle, step, decals, look-out flap
        u = V(P["E"]) - V(P["D"])
        with t.on((.38, 1.0, 1.02), (-1, 0, 0), (0, u.y, u.z)):
            t.plate(soften([(.06, .07), (.70, .07), (.86, .88), (.06, .88)], .05), .022, CAMO, e=.009)
            for y in (.18, .72):
                t.rod((.055, y - .05, .026), (.055, y + .05, .026), .015, STEEL, 8)
                t.box(.05, .20, y - .022, y + .022, .020, .030, CAMO, e=.004)
            t.plate(rect(.24, .56, .60, .74, .03), .020, CAMO, e=.008, z=.022)
            t.box(.30, .50, .662, .678, .042, .044, BLACKP.but(shade=.3), e=0)
            rail(t, [(.68, .34, .02), (.68, .34, .065), (.68, .48, .065), (.68, .48, .02)], .010, STEEL)
        t.decal("emblem", (.06, 1.0 - .40 * .33, 1.02 + .88 * .33), (-1, 0, 0), (0, u.y, u.z), .28, lift=.03)
        rail(t, [(.18, .82, .68), (.18, 1.02, .46), (-.18, 1.02, .46), (-.18, .82, .68)], .016, DARK)
        with t.on((-2.045, .36, 1.02), (0, -1, 0), (.07, 0, 1)):
            tail_lamp(t)
        for x in (2.05, -2.08):
            with t.on((x - (.02 if x > 0 else -.02), .36, .66), (0, 1 if x > 0 else -1, 0), UP):
                shackle(t)
    # welds along the joints of the plates
    Q = {k: V(p) for k, p in P.items()}
    for s in t.sides():
        for a, b_ in ("DC", "DE", "GF", "GH", "EF", "HF", "CE", "HI", "BC", "DG"):
            p, q = Q[a].lerp(Q[b_], .05), Q[a].lerp(Q[b_], .95)
            o_ = V((0, .006, .004))
            seam(t, [p.lerp(q, i / 7) + o_ + V((0, t.rnd.uniform(-.0015, .0015), t.rnd.uniform(-.0015, .0015))) for i in range(8)], .009)
        # slanted rear quarter: bolted plate with hinged vent; tail side: engine grille
        u, h = Q["H"] - Q["G"], Q["F"] - Q["G"]
        n = h.cross(u).normalized()
        n = n if n.y > 0 else -n
        c = (Q["G"] + Q["H"] + Q["F"]) / 3
        with t.on(c + n * .002, V(UP).cross(n), UP):
            t.plate(soften([(-.13, -.17), (.11, -.14), (.05, .19), (-.05, .19)], .03), .018, CAMO, e=.006)
            t.bolts([(-.10, -.13), (.08, -.11), (.03, .15), (-.03, .15)], .012, CAMO, h=.026)
        u = Q["I"] - Q["H"]
        with t.on((-1.26, .575, 1.26), (-1, 0, 0), UP):
            t.plate(rect(.0, .56, -.06, .045, .02), .020, CAMO, e=.006, z=-.01)
        # stowage on the rear mudguard
        if s > 0:
            with t.at(-1.38, .86, 1.17):
                t.box(-.24, .24, -.16, .16, 0, .24, CAMO, e=.016)
                t.box(-.25, .25, -.17, .17, .205, .262, CAMO, e=.014)
                for x in (-.15, .15):
                    t.box(x - .018, x + .018, .160, .180, .13, .225, STEEL, e=.005)
                    t.box(x - .018, x + .018, -.178, .178, .258, .266, LEATHER, e=.002)
                rail(t, [(-.06, .165, .09), (-.06, .205, .09), (.06, .205, .09), (.06, .165, .09)], .008, STEEL)
        else:
            for x, c in ((-1.22, OLIVE), (-1.45, RED)):
                with t.at(x, .86, 1.17, yaw=90):
                    jerrycan(t, c)
            t.tube([(-1.08, .74, 1.44), (-1.08, 1.06, 1.44), (-1.60, 1.06, 1.44), (-1.60, .74, 1.44), (-1.08, .74, 1.44)], .010, DARK, 5, bend=.03)
            for x in (-1.08, -1.60):
                for y in (.76, 1.04):
                    t.rod((x, y, 1.17), (x, y, 1.44), .009, DARK, 6)
    with t.on((-2.025, 0, .92), (0, -1, 0), (.07, 0, 1)):                 # engine grille at the back, towing hook, number plate
        o = rect(-.20, .20, -.17, .20, .03)
        t.plate(inset(o, -.045), .028, CAMO, e=.009, holes=[o])
        t.plate(o, .004, BLACKP.but(shade=.35), e=0)
        for i in range(8 if t.lod == 0 else 3):
            with t.at(0, -.145 + .32 * i / (7 if t.lod == 0 else 2), .018, roll=40):
                t.box(-.20, .20, -.022, .022, -.004, .004, CAMO, e=0)
        t.bolts([(x, y) for x in (-.222, .222) for y in (-.18, .015, .215)], .012, STEEL, h=.036)
    with t.on((-2.14, 0, .62), (0, -1, 0), UP):
        t.plate(rect(-.21, .21, -.055, .055, .01), .008, WHITE, e=.002)
        t.decal("m_kz3", (0, 0, .009), (1, 0, 0), (0, 1, 0), .38, .095)
        for x in (-.55, .55):
            t.bolts([(x + d, 0) for d in (-.05, .05)], .018, STEEL, h=.014)
    # tow cable laid over the bonnet side, axe on the right flank of the bonnet
    t.tube([(1.90, -.50, 1.16), (1.55, -.56, 1.215), (1.1, -.60, 1.285), (.86, -.61, 1.33), (.86, -.52, 1.335), (1.1, -.49, 1.30), (1.5, -.44, 1.235)], .014, STEEL.but(col=(.28, .27, .25)), 6, bend=.08)
    # spare wheel on the slanted back, tools, net, cans
    d = V(P["I"]) - V(P["H"])
    with t.on((-.98, 0, 1.40), (0, 1, 0), d):
        t.box(-.44, .44, .10, .96, .0, .025, CAMO, e=.010)
        with t.at(0, .53, .155):
            with t.on((0, 0, 0), (1, 0, 0), (0, 0, 1)):
                t.wheel(0, 0, 0, .47, .26, RIM, side=1, lugs=18, bolts=6)
            for a in (45, 225):
                c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
                t.tube([(.58 * c, .58 * s_, -.13), (.485 * c, .485 * s_, .138), (-.485 * c, -.485 * s_, .138), (-.58 * c, -.58 * s_, -.13)], .012, LEATHER, 5, bend=.06)
    # bumper of a channel, winch rope, plate
    t.box(2.06, 2.16, -1.0, 1.0, .56, .70, CAMO, e=.014)
    for y in (-.34, .34):
        t.box(1.96, 2.08, y - .04, y + .04, .58, .68, DARK, e=.008)
    for s in t.sides():
        t.decal("stripes", (2.16, .73, .63), (0, 1, 0), UP, .50, .125)
    t.decal("m_kz3", (2.16, 0, .63), (0, 1, 0), UP, .44)
    t.box(-2.14, -2.04, -.9, .9, .56, .68, CAMO, e=.014)
    # roof: ring, open hatch with nest, searchlight, rack
    with t.at(-.12, .0, 1.90):
        t.turn([(.40, 0), (.39, .09), (.35, .11), (.30, .11)], CAMO, 28, caps=False)
        with t.at(0, 0, .09):
            hatch(t, .26, 100, deep=.08)
        for i in range(70 if t.lod == 0 else 12):                          # nest of twigs in the open hatch
            a, r, z = t.rnd.uniform(0, 6.3), t.rnd.uniform(.15, .25), t.rnd.uniform(.13, .22)
            L = t.rnd.uniform(.10, .18)
            q = V((r * math.cos(a), r * math.sin(a), z))
            h = V((-math.sin(a), math.cos(a), t.rnd.uniform(-.3, .3))) * L * .5
            t.rod(q - h, q + h, .006, WOOD, 4, caps=False)
        t.turn([(0, .12), (.24, .15)], EARTHY, 14, caps=False)
        with t.at(.01, 0, .13, yaw=28):
            gull(t)
    with t.at(.24, -.44, 1.90, yaw=14):
        t.rod((0, 0, 0), (0, 0, .16), .030, DARK, 10)
        t.tube([(0, -.17, .32), (0, -.17, .15), (0, .17, .15), (0, .17, .32)], .014, CAMO, 7, bend=.04)
        with t.at(0, 0, .32, pitch=-8):
            headlamp(t, .15, CAMO, cage=False, post=0)
    roll(t, (-.45, -.52, 1.99), (.05, -.56, 1.99), .075, CANVAS, n=2)
    for s in t.sides():
        with t.at(.27, .40 if s > 0 else .24, 1.90):
            periscope(t)
    with t.at(-.58, .48, 1.90):
        t.turn([(.04, 0), (.025, .08), (.012, .11)], DARK, 8)
        t.tube([(0, 0, .1), (-.02, 0, .8), (-.20, 0, 1.7)], .006, BLACKP, 5)
    t.solid([(x, y, z) for x in (-2.1, 2.1) for y in (-1.1, 1.1) for z in (.3, 1.15)])
    t.solid([(x, y, z) for x, z in ((1.9, 1.1), (.36, 1.95), (-.66, 1.95), (-1.9, 1.2)) for y in (-.60, .60)])


# ------------------------------------------------------------------ motorcycle with sidecar
def spoke_wheel(t, x, y, z, r, rt=.048, n=32):
    """wheel with wire spokes, axle along y"""
    with t.at(x, y, z):
        c = r - rt
        t.turn([(c + rt * (1 + .03 * (abs(a) < 50)) * math.cos(math.radians(a)), rt * .95 * math.sin(math.radians(a))) for a in range(-180, 181, 30)], RUBBER, 32, axis="y", caps=False)
        if t.lod == 0:
            for i in range(44):
                a = 2 * math.pi * i / 44
                for s in (-1, 1):
                    with t.on((r * 1.004 * math.sin(a + .03 * s), s * rt * .30, r * 1.004 * math.cos(a + .03 * s)), (0, 1, 0), (math.cos(a), 0, -math.sin(a))):
                        t.box(-rt * .30, rt * .30, -.010, .010, -.006, .006, RUBBER, e=0, skip="b")
        ri = c - rt * .72
        t.turn([(ri + .012, -.030), (ri - .004, -.028), (ri - .010, -.012), (ri - .010, .012), (ri - .004, .028), (ri + .012, .030)][::-1], STEEL, 32, axis="y", caps=False)
        t.turn([(0, -.062), (.018, -.062), (.05, -.050), (.055, -.045), (.055, -.038), (.036, -.030), (.036, .030), (.055, .038), (.055, .045), (.05, .050), (.018, .062), (0, .062)], DARK, 16, axis="y", caps=False)
        for i in range((n, 14, 8)[t.lod]):
            a = 2 * math.pi * i / (n, 14, 8)[t.lod]
            s = 1 if i % 2 else -1
            b = a + (.35 if i % 4 < 2 else -.35)
            t.keep = True
            t.rod((.05 * math.sin(b), s * .041, .05 * math.cos(b)), ((ri - .004) * math.sin(a), s * .006, (ri - .004) * math.cos(a)), (.0028, .005, .008)[t.lod], STEEL, 3, caps=False)
            t.keep = False


def cycle_guard(t, x, y, z, r, w, a0, a1, st=OLIVE, deep=.05):
    """deep mudguard of a motorcycle; angles from the front (0) over the top (90)"""
    def skin(u, v):
        a, b = math.radians(a1 + (a0 - a1) * v), math.pi * (1 - u)
        k = r - deep + deep * math.sin(b) ** .7
        return (x + k * math.cos(a), y + w * math.cos(math.pi * u), z + k * math.sin(a))
    t.grid(skin, 8, 16, st, smooth=80, thick=.006, back=DARK)
    for s in (-1, 1):
        t.tube([(x + (r - deep) * math.cos(q), y + s * w, z + (r - deep) * math.sin(q)) for q in [math.radians(a0 + (a1 - a0) * i / 14) for i in range(15)]], .006, st, 5)


def motorcycle(t, y, st=OLIVE):
    """boxer engine, sprung saddle; wheels at x = .74 and -.70, r = .34"""
    R = .34
    with t.at(0, y, 0):
        spoke_wheel(t, .76, 0, R, R)
        spoke_wheel(t, -.70, 0, R, R)
        cycle_guard(t, .76, 0, R, .395, .070, 18, 172, st)
        cycle_guard(t, -.70, 0, R, .400, .078, 12, 178, st)
        fr = BLACKP
        for s in t.sides():                                                # frame: double loop
            t.tube([(.42, .03, .86), (.30, .13, .30), (.20, .15, .22), (-.28, .15, .22), (-.68, .085, .33)], .018, fr, 8, bend=.10)
            t.tube([(.42, .03, .90), (-.05, .10, .74), (-.30, .12, .66), (-.68, .085, .36)], .018, fr, 8, bend=.10)
            t.rod((-.50, .11, .48), (-.62, .12, .80), .012, fr, 7)
            t.rod((-.70, .09, .34), (-.84, .10, .72), .010, fr, 6)         # stays of the mudguards
            t.rod((-.70, .09, .34), (-1.05, .08, .46), .008, fr, 6)
            t.rod((.76, .078, .34), (1.05, .074, .56), .007, fr, 6)
            t.rod((.76, .078, .34), (.49, .074, .58), .007, fr, 6)
            # fork: tubes with rubber bellows
            t.rod((.765, .085, .34), (.625, .085, .68), .028, st, 12)
            a, b = V((.625, .085, .68)), V((.545, .085, .875))
            with t.on(a, b - a, (0, 1, 0)):
                k = 9 if t.lod == 0 else 2
                L = (b - a).length
                t.turn([p for i in range(k) for p in ((.030, L * i / k), (.040, L * (i + .5) / k))] + [(.030, L)], RUBBERB, 12, axis="x", caps=False, smooth=20)
            t.rod(b, V((.50, .085, .985)), .024, st, 10)
            # footrest, knee pad
            t.rod((.02, .15, .25), (.02, .30, .25), .012, fr, 7)
            t.rod((.02, .19, .25), (.02, .30, .25), .020, RUBBERB, 8)
            with t.at(.05, .128, .815, yaw=4):
                lump(t, .11, .022, .055, RUBBERB, 3.5, (14, 6))
        for z, x in ((.90, .535), (.985, .50)):
            t.box(x - .03, x + .04, -.11, .11, z - .018, z + .018, st, e=.012)
        t.rod((.45, 0, .84), (.47, 0, 1.01), .032, fr, 10)
        # tank
        def drop(x, yy, z):
            k = (x + .31) / .62
            return (x, yy * (.55 + .62 * k - .22 * max(0, k - .75) * 4 * .5), z * (.8 + .35 * k) + .02 * k)
        with t.at(.15, 0, .815):
            lump(t, .32, .165, .125, st, 2.6, (26, 14), fn=drop)
            with t.at(.08, 0, .148):
                t.turn([(.045, -.01), (.045, .012), (.038, .022), (0, .026)], STEEL, 14, caps=False)
        t.decal("emblem", (.20, .17, .825), (-1, 0, 0), (0, -.15, 1), .13, bend=True)
        t.decal("emblem", (.20, -.17, .825), (1, 0, 0), (0, .15, 1), .13, bend=True)
        # engine: crankcase, two finned cylinders, covers, carburettors, exhausts
        al = STEEL.but(col=(.42, .41, .39))
        with t.at(.16, 0, .40):
            lump(t, .20, .135, .165, al, 3.6, (20, 12))
            t.turn([(.085, .18), (.085, .205), (.07, .215), (.0, .215)], al, 16, axis="x", caps=False)
        t.box(-.24, .02, -.085, .085, .30, .48, al, e=.05)
        t.rod((-.22, -.085, .37), (-.66, -.085, .345), .022, fr, 8)        # shaft
        t.ball((-.70, -.085, .34), .065, al, 12, squash=(1, .7, 1))
        for s in t.sides():
            nf = 9 if t.lod == 0 else 3
            pf = [(.060, .12)]
            for i in range(nf):
                a = .135 + .125 * i / nf
                pf += [(.060, a), (.098, a + .002), (.098, a + .0065), (.060, a + .0085)]
            with t.at(.18, 0, .42):
                t.turn(pf + [(.060, .262), (.085, .265), (.088, .33), (.07, .355), (0, .362)], al, 16, axis="y", caps=False, smooth=25)
                t.rod((-.07, .30, .03), (-.17, .24, .05), .018, al, 8)
                t.rod((-.17, .24, .005), (-.17, .24, .10), .024, al, 9)
                t.tube([(-.17, .24, .06), (-.26, .18, .07), (-.32, .08, .08)], .020, RUBBERB, 8, bend=.04)
            t.tube([(.25, .30, .42), (.33, .30, .40), (.33, .24, .24), (.15, .22, .15), (-.30, .20, .17)], .020, STEEL.but(col=(.32, .27, .22)), 9, bend=.08)
            with t.at(-.30, .20, .17, yaw=178, pitch=4):
                t.turn([(.021, 0), (.042, .05), (.046, .14), (.046, .46), (.030, .56), (.012, .66)], STEEL.but(col=(.36, .33, .30)), 12, axis="x", caps=False)
        # saddle on springs, pillion, rack
        with t.at(-.24, 0, .835):
            lump(t, .17, .135, .040, LEATHER, 2.5, (22, 8), fn=lambda x, yy, z: (x, yy * (1 - .55 * max(0, x / .17)), z + 1.3 * min(0, x + .02) ** 2 * 1.6 + .4 * yy * yy * (x < 0)))
            for s in t.sides():
                for i in range(5 if t.lod == 0 else 0):
                    t.tube([(-.11 + .022 * math.cos(a), .08 + .022 * math.sin(a), -.115 + .017 * (i + a / 6.283)) for a in [k * 1.047 for k in range(7)]], .004, STEEL, 4, caps=False)
                t.rod((-.11, .08, -.13), (-.11, .08, -.02), .008, DARK, 6)
            t.rod((-.11, -.10, -.125), (-.11, .10, -.125), .010, DARK, 6)
        with t.at(-.66, 0, .83):
            lump(t, .13, .125, .045, LEATHER, 3, (18, 8))
        for s in t.sides():
            t.rod((-.56, .09, .76), (-.56, .09, .80), .010, DARK, 6)
            t.rod((-.76, .09, .74), (-.76, .09, .80), .010, DARK, 6)
            t.tube([(-.55, .09, .78), (-1.06, .11, .80), (-1.06, -.11, .80)], .010, DARK, 6, bend=.04)
        # lamp, handlebar, levers, goggles
        with t.at(.66, 0, .93, scale=.90):
            t.turn([(0, -.17), (.030, -.166), (.056, -.150), (.080, -.115), (.094, -.065), (.101, -.01)], st, 28, axis="x", caps=False, smooth=70)
            lens(t, .102, n=26, deep=True)
            for yy in (-.095, .095):
                t.box(-.14, .0, yy - .008, yy + .008, -.02, .02, st, e=.004)
        bar = STEEL
        t.tube([(.26, .40, 1.015), (.40, .30, 1.05), (.49, .12, 1.045), (.51, 0, 1.035), (.49, -.12, 1.045), (.40, -.30, 1.05), (.26, -.40, 1.015)], .0125, bar, 8, bend=.07)
        for s in t.sides():
            t.rod((.345, .34, 1.035), (.255, .404, 1.013), .018, RUBBERB, 9)
            t.tube([(.40, .28, 1.05), (.43, .33, 1.05), (.345, .40, 1.03)], .005, STEEL, 5, bend=.02)
            t.tube([(.41, .28, 1.05), (.52, .16, 1.0), (.60, .10, .90)], .004, RUBBERB, 4, bend=.05)
        t.rod((.39, .29, 1.05), (.37, .36, 1.22), .006, STEEL, 5)          # mirror
        with t.at(.37, .37, 1.26):
            t.turn([(0, -.008), (.048, -.006), (.052, .004), (.02, .016), (0, .018)], STEEL, 16, axis="x", caps=False, sts=[PANE, STEEL, STEEL, STEEL])
        goggles(t, (.335, -.345, 1.035))
        # number plate along the front mudguard, tail lamp
        with t.on((.80, 0, .74), (1, 0, -.10), UP):
            t.plate(soften([(-.16, -.02), (.16, -.035), (.16, .06), (-.16, .075)], .02), .006, BLACKP, e=.002, z=-.003)
            for z, d in ((.003, 1), (-.003, -1)):
                t.decal("m_kz2", (0, .02, z), (d, 0, 0), (0, 1, 0), .28)
        with t.at(-1.06, 0, .60, yaw=180):
            t.turn([(.0, -.05), (.035, -.04), (.035, .0), (.030, .008), (0, .014)], st, 12, axis="x", sts=[st, st, LAMPR, LAMPR], caps=False)
        # leather bag on the free side
        with t.at(-.68, .155, .60):
            lump(t, .15, .050, .12, LEATHER.but(col=(.20, .095, .04)), 5, (16, 8))
            t.grid(lambda u, v: (.145 - .29 * u, .050 + .012 * v, .0 + .125 * v), 4, 3, LEATHER.but(col=(.17, .08, .035)), thick=.006)
            for x in (-.07, .07):
                t.box(x - .010, x + .010, .052, .066, -.05, .10, LEATHER, e=.002)
                t.box(x - .014, x + .014, .058, .070, -.02, .004, BRASS, e=.003)


def goggles(t, p):
    """riding goggles hanging from a bar at p"""
    with t.at(*p):
        for y in (-.035, .035):
            with t.at(.016, y, -.13):
                t.turn([(.026, -.016), (.034, .0), (.034, .012), (.027, .016), (.024, .010), (0, .012)], LEATHER, 14, axis="x", caps=False, sts=[LEATHER, BRASS, BRASS, BRASS, PANE])
        for s in (-1, 1):
            t.grid(lambda u, v: (.004 + .012 * math.sin(3.1 * u), s * (.066 - .05 * u) + .020 * (v - .5), -.125 + .145 * u), 6, 1, RUBBERB, thick=.002)
        t.rod((.006, -.03, .018), (.006, .03, .018), .006, RUBBERB, 5)


def gnome(t, glasses=True):
    """garden gnome with a bent hat, sitting, 0.62 m, looking along +x"""
    skin, blue = S("plastic", (.62, .33, .20), wear=0), S("plastic", (.05, .12, .24), wear=0)
    red, beard = S("plastic", (.50, .03, .02), wear=0), S("plastic", (.74, .72, .66), wear=0)
    with t.at(0, 0, .16):
        lump(t, .12, .15, .16, blue, 2.4, (18, 10))
    t.turn([(.142, .11), (.150, .125), (.142, .14)], LEATHER, 18, caps=False)
    with t.at(.02, 0, .37):
        lump(t, .090, .088, .098, skin, 2.2, (22, 14), fn=lambda x, y, z: (x + .012 * math.exp(-((z + .01) / .03) ** 2) * (x > .03), y * (1 - .6 * max(0, z - .02)), z))
    for s in t.sides():                                                   # cheeks, eyes with lids, bushy brows, ears
        t.ball((.092, .047, .352), .027, skin.but(col=(.68, .25, .16)), 10)
        t.ball((.097, .034, .398), .0165, WHITE, 10)
        t.ball((.1085, .032, .397), .0080, BLACKP, 7)
        t.ball((.094, .034, .403), .0185, skin.dark(.9), 10, lo=22)
        with t.at(.104, .036, .426, yaw=14, roll=12):
            lump(t, .011, .026, .009, beard, 2.2, (12, 8), .10)
        with t.at(.012, .092, .372, yaw=-20):
            lump(t, .020, .011, .030, skin, 2.2, (12, 8))
        t.tube([(.0, .13, .24), (.06, .19, .17), (.15, .10, .16)], .035, blue, 10, bend=.05)
        t.ball((.165, .09, .165), .034, skin, 12)
        for k in range(3):
            t.ball((.190 - .006 * k, .075 + .016 * k, .163), .013, skin, 6)
        t.tube([(.118, .006, .348), (.126, .032, .338), (.114, .062, .336), (.100, .080, .350)], [.011, .014, .011, .004], beard, 9)      # moustache
    with t.at(.122, 0, .368):
        lump(t, .026, .026, .024, skin.but(col=(.70, .22, .15)), 2.1, (16, 10))

    def bush(u, v):                                                       # beard: a shell with strands, pointed below
        a, q = math.radians(-112 + 224 * u), v
        w = (.090 + .020 * math.sin(math.pi * min(1, q * 1.3))) * max(0, 1 - q ** 2.6) ** .5 + .004
        w *= 1 + .085 * math.sin(a * 11 + 4 * q) * min(1, q * 3)
        return (.022 + w * math.cos(a) + .035 * q, w * 1.0 * math.sin(a) + .012 * q * math.sin(5 * q), .372 - .05 * math.cos(a) - .205 * q)
    t.grid(lambda u, v: bush(u, 1 - v), 34, 9, beard, smooth=45)
    # felt hat, its tip bent over
    H = spline([(.008, 0, .415), (-.004, 0, .47), (-.022, 0, .54), (-.030, .012, .60), (-.008, .032, .648), (.040, .052, .655), (.078, .062, .625)], 3)
    R = [.101, .096, .090, .083, .077, .071, .064, .059, .053, .048, .044, .039, .034, .030, .026, .021, .017, .013, .009]
    t.tube(H, [r * (1 + .05 * (i % 3 == 1) * (i > 8)) for i, r in enumerate(R)], red, 22)
    t.turn([(.096, .402), (.108, .406), (.113, .416), (.108, .428), (.098, .432)], red.dark(.8), 24, caps=False)
    if glasses:                                                           # goggles pushed up
        for y in (-.034, .034):
            with t.at(.088, y, .470, pitch=-14):
                t.turn([(.024, -.014), (.030, -.004), (.031, .008), (.025, .012), (.021, .008), (0, .011)], BRASS, 18, axis="x", caps=False, sts=[LEATHER, LEATHER, BRASS, BRASS, PANE])
        t.turn([(.0985, .452), (.0960, .474)], LEATHER, 22, arc=(38, 322), caps=False)


def car_frame(t, y, body):
    """chassis of the sidecar, its wheel and the struts to the motorcycle at y"""
    R, sy = .34, -.98
    spoke_wheel(t, -.34, sy, R, R)
    cycle_guard(t, -.34, sy, R, .395, .072, 10, 172)
    st = BLACKP
    t.tube([(.66, -.28, .30), (.74, -.50, .30), (.58, -.74, .30), (-.80, -.74, .30), (-.90, -.50, .30), (-.80, -.10, .30), (.50, -.10, .30), (.66, -.28, .30)], .022, st, 8, bend=.10)
    t.rod((-.34, -.10, .32), (-.34, sy + .06, .34), .024, st, 8)
    t.rod((.38, -.10, .30), (.38, y - .14, .26), .020, st, 8)              # lower struts
    t.rod((-.46, -.10, .30), (-.46, y - .14, .26), .020, st, 8)
    t.rod((.50, -.13, .30), (.36, y - .06, .80), .016, st, 8)              # upper struts
    t.rod((-.60, -.13, .30), (-.50, y - .11, .58), .016, st, 8)
    for x in (.38, -.46):
        t.ball((x, y - .15, .26), .032, STEEL, 9)
    t.tube([(-.34, sy - .075, .34), (-.02, sy - .07, .52)], .007, st, 5)
    for x in (.34, -.74):                                                  # springs of the body
        for yy in (-.20, -.66):
            t.tube([(x - .14, yy, .33), (x, yy, .375), (x + .14, yy, .33)], .010, DARK, 5, bend=.1)
    with t.at(-.20, sy, .745):
        t.turn([(.0, -.05), (.026, -.03), (.030, .01), (.022, .025), (0, .03)], OLIVE, 12, axis="x", sts=[LAMPR, OLIVE, OLIVE, LAMPO], caps=False)


@model(2.4)
def sidecar(t):
    """motorcycle with a torpedo-shaped sidecar, a garden gnome rides along; 2.3 x 1.7 m, beside guardhouse, workshop, bar"""
    motorcycle(t, .44)
    car_frame(t, .44, None)
    rows = [(1.08, .02, .50, .54), (1.02, .085, .44, .61), (.84, .165, .39, .70), (.50, .225, .36, .80), (.18, .25, .35, .86), (-.35, .26, .35, .86), (-.70, .235, .36, .84), (-.95, .17, .41, .78), (-1.03, .10, .47, .71)]
    g = lambda q, p=2.5: math.copysign(abs(q) ** (2 / p), q) if abs(q) > 1e-9 else 0      # noqa: E731
    cy = -.42

    def P(x, a, k=0.0):
        w, z0, z1 = smooth_rows(rows, x)
        a = math.radians(a)
        return V((x, cy + (w + k) * g(math.cos(a)), (z0 + z1) / 2 + ((z1 - z0) / 2 + k) * g(math.sin(a))))
    lim = lambda x: 0 if x > .20 or x < -.56 else 43 * min(1, math.sin(math.pi * (x + .56) / .76) ** .55 if -.56 < x < .20 else 0)      # noqa: E731

    def skin(u, v):                                                        # the cockpit is the gap at the top
        x = 1.08 - 2.11 * u
        o = lim(x)
        return P(x, 90 + o + (360 - 2 * o) * v)
    t.grid(skin, 44, 30, OLIVE, smooth=60)
    for x, d in ((1.08, 1), (-1.03, -1)):
        t.poly([P(x, d * 24 * i) for i in range(15)], OLIVE)
    t.grid(lambda u, v: P(.34 - 1.04 * u, 90 + lim(.34 - 1.04 * u) + (360 - 2 * lim(.34 - 1.04 * u)) * (1 - v), -.012), 20, 18, LEATHER.dark(.8), smooth=60)
    rim = [P(.20 - .76 * i / 20, 90 + lim(.20 - .76 * i / 20)) for i in range(21)] + [P(-.56 + .76 * i / 20, 90 - lim(-.56 + .76 * i / 20)) for i in range(1, 20)]
    t.tube(rim, .016, LEATHER, 8, closed=True)
    t.tube([P(1.08 - 2.11 * i / 30, 4, .004) for i in range(31)], .007, STEEL, 5)
    t.tube([P(1.08 - 2.11 * i / 30, 176, .004) for i in range(31)], .007, STEEL, 5)

    def out(x, a):
        q = P(x, a, .03) - P(x, a)
        return P(x, a, .006), q.normalized()
    for x in (.62, -.74):                                                  # straps over the joints of the sheets
        t.grid(lambda u, v: P(x + .024 - .048 * u, -24 + 228 * v, .006), 1, 28, OLIVE, smooth=60)
        for d in (-1, 1):
            t.grid(lambda u, v: P(x + d * .024, -24 + 228 * v, .006 * (u if d < 0 else 1 - u)), 1, 28, OLIVE, smooth=60)
        rivets(t, [out(x + dx, a) for a in range(-16, 200, 12) for dx in (-.014, .014)], .0065, OLIVE)
    rivets(t, [(P(x, a), out(x, a)[1]) for x in [.95 - .085 * i for i in range(22)] if min(abs(x - .62), abs(x + .74)) > .05 for a in (14, 166)], .0065, OLIVE)
    seam(t, [P(1.02 - .36 * i / 6, 90, .001) for i in range(7)], .004, OLIVE)
    with t.at(0, cy, 0):                                              # tow eye at the nose, step for the passenger
        t.tube([(1.06, .0, .505), (1.13, .0, .50), (1.15, .0, .525), (1.13, .0, .55), (1.06, .0, .545)], .009, STEEL, 6, bend=.02)
    rail(t, [(.28, cy - .17, .40), (.28, cy - .36, .36), (.10, cy - .36, .36), (.10, cy - .17, .40)], .010, BLACKP)
    with t.at(.20, cy, .845, pitch=-24):                                   # small windscreen in a frame
        t.tube([(0, -.21, 0), (0, -.20, .15), (0, -.12, .215), (0, .12, .215), (0, .20, .15), (0, .21, 0)], .010, STEEL, 6, bend=.05)
        with t.on((0, 0, 0), (0, 1, 0), UP):
            t.plate(soften([(-.205, 0), (.205, 0), (.195, .15), (.12, .21), (-.12, .21), (-.195, .15)], .04), .004, GLASS, e=0)
    with t.at(-.28, cy, .50):
        lump(t, .20, .21, .07, LEATHER, 4, (18, 8))
        with t.at(-.20, 0, .20, pitch=-14):
            lump(t, .06, .21, .20, LEATHER, 4, (16, 10))
    with t.at(-.20, cy, .58):
        gnome(t)
    with t.at(.10, cy - .05, .46):                                         # his blanket
        lump(t, .17, .16, .12, S("canvas", (.34, .05, .03), wear=0), 2.6, (16, 8), .05)
    t.decal("emblem", tuple(P(.45, 172, .0)), (1, 0, 0), (0, .3, 1), .20, bend=True)
    t.decal("n3", tuple(P(.80, 25, .0)), (-1, 0, -.1), (0, -.4, 1), .15, .15, bend=True)
    t.decal("m_wer", tuple(P(-.28, 163, .0)), (1, 0, 0), (0, .3, 1), .52, bend=True)
    with t.on((-1.032, cy, .60), (0, -1, 0), UP):
        t.turn([(.036, 0), (.034, .018), (.020, .030), (0, .033)], LAMPR, 12, caps=False)
    with t.at(.92, cy, .74):
        headlamp(t, .055, OLIVE, cage=False, post=.02)
    # spare wheel on the tail, rolled tent
    with t.at(-.80, cy, .875, pitch=-10):
        with t.on((0, 0, 0), (1, 0, 0), (0, 0, -1)):
            spoke_wheel(t, 0, 0, 0, .31, .045, 24)
        t.rod((0, 0, -.06), (0, 0, .07), .02, STEEL, 8)
    t.solid([(x, .44 + y, z) for x in (-1.08, 1.1) for y in (-.16, .16) for z in (.05, .9)])
    t.solid([(x, y, z) for x in (-1.05, .95) for y in (-1.06, -.16) for z in (.1, .86)])


def foam(t, cy):
    """bath foam: bubbles of many sizes melted into one mass that runs over the rim on the free side"""
    r, white = t.rnd, S("plastic", (.93, .95, .97), wear=0)
    B = [(-.05, 0, .76, .42, .17, .10), (-.30, 0, .78, .17, .15, .10), (.34, .03, .76, .15, .12, .09)]      # x y z and half axes of the body
    for _ in range(40):
        a, q = r.uniform(0, 6.3), r.random() ** .5
        k = r.uniform(.035, .090) * (1.15 - .5 * q)
        B.append((-.06 + .50 * q * math.cos(a), .20 * q * math.sin(a), .835 + .070 * (1 - q * q) + r.uniform(-.015, .03), k, k, k))
    for x0, n, w, long in ((-.10, 44, .15, .26), (.27, 22, .08, .13)):    # two tongues outside: broad at the rim, in single clots below
        for i in range(n):
            f = (i / (n - 1)) ** 1.3
            k = r.uniform(.022, .050) * (1.1 - .45 * f)
            B.append((x0 + w * (1 - .75 * f) * r.uniform(-1, 1) - .04 * f, -.225 - .085 * min(1, f * 4) + .045 * max(0, f - .4) + r.uniform(-.01, .006), .885 - long * max(0, f - .12) + r.uniform(-.01, .01), k, k, k))
    for i in range(40):                                                   # lather along the far rim
        a = .25 + 2.7 * (i + r.random()) / 40
        k = r.uniform(.022, .040)
        B.append((-.06 + .60 * math.cos(a), .235 * math.sin(a) ** .6, .865 + r.uniform(0, .02), k, k, k))
    for _ in range(3):                                                    # flakes on the chassis
        B.append((r.uniform(-.2, .1), r.uniform(-.34, -.30), r.uniform(.36, .40), .03, .03, .022))
    mb = bpy.data.metaballs.new("foam")
    mb.resolution, mb.threshold = (.034, .05, .08)[t.lod], .6
    for x, y, z, a, b, c in B:
        e = mb.elements.new(type="ELLIPSOID")
        e.co, e.radius = (x, y + cy, z), 1.45
        e.size_x, e.size_y, e.size_z = a, b, c
    ob = bpy.data.objects.new("foam", mb)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    n0 = len(t.F)
    t.take(ob, white, smooth=80)
    n1 = len(t.F)
    if t.lod < 2:                                                         # the fine bubbles are a picture of .2 m, laid on in tiles that share their edges
        F, k = t.F[n0:], t.prim + 1
        for i in range(-4, 4):
            for j in range(-3, 4):
                stamp(t, F, (.2 * i, cy + .2 * j * .64, .80 + .2 * j * .77), (1, 0, 0), (0, .64, .77), .2, .2, "v_foam", deep=2, lo=.12, lift=.002)
        t.prim = k
        t.F[n1:] = [(*f[:5], k, 2) for f in t.F[n1:]]
    skin = [(f[0], (f[0][1] - f[0][0]).cross(f[0][-1] - f[0][0])) for f in t.F[n0:n1]]
    skin = [(sum(p, V((0, 0, 0))) / len(p), n.normalized(), n.length) for p, n in skin if n.length > 1e-9]
    skin = [q for q in skin if q[1].dot(t.m.to_3x3() @ V((0, -.4, 1))) > .15]
    if t.lod == 0 and skin:                                               # bubbles in heaps of different sizes on the skin, a few large clear ones
        inv = t.m.inverted()
        W_ = [q[2] for q in skin]
        for _ in range(7):
            p, n, _ = r.choices(skin, W_)[0]
            p, u = inv @ p, n.orthogonal().normalized()
            w = n.cross(u)
            for _ in range(r.randint(2, 5)):                              # half sunk, side by side, large ones with small ones round them
                k, g, q = r.choice((.010, .013, .016, .020, .026)), r.uniform(0, 6.3), r.uniform(.2, 1)
                t.ball(p + (u * math.cos(g) + w * math.sin(g)) * .036 * q - n * k * r.uniform(.1, .5), k, white.but(shade=r.uniform(.9, 1)), 6 if k < .014 else 8)
        for _ in range(22):
            p, n, _ = r.choice(skin)
            p = inv @ p
            k = .010 + .030 * r.random() ** 2
            t.ball((p.x, p.y, p.z + k * .45), k, GLASS, 8 if k < .022 else 12)


@model(2.4)
def sidecar_b(t):
    """motorcycle whose sidecar was replaced by an enamel bathtub; 2.3 x 1.8 m, beside showers, workshop, beach"""
    motorcycle(t, .44)
    car_frame(t, .44, None)
    enamel = S("plastic", (.72, .71, .66), wear=0)
    cy = -.44

    def tub(u, v, k=0.0):
        a, h = 2 * math.pi * u, v
        f = .70 + .30 * h ** .7
        x, y = math.cos(a), math.sin(a)
        e = (abs(x) ** 3 + abs(y) ** 3) ** (-1 / 3)
        bend = .10 * h * h * (x < 0) * abs(x)                             # leaning end for the back
        return (.06 + (x * e * (.66 * f - k)) - bend, cy + y * e * (.30 * f - k), .40 + (.44 + .07 * max(0, -x) ** 3) * h)
    coat = S("plastic", (.80, .78, .71), wear=0)
    n0 = len(t.F)
    t.grid(tub, 48, 10, coat, smooth=80)
    t.grid(lambda u, v: tub(1 - u, .06 + .94 * v, .018), 40, 8, enamel, smooth=80)
    t.poly([tub(1 - i / 24, .0) for i in range(24)], coat)
    t.poly([(x, y, .43) for x, y, _ in [tub(i / 24, .06, .018) for i in range(24)]], enamel)
    lip = lambda u: V(tub(u, 1.0, .008)) + V((0, 0, .004))      # noqa: E731
    t.tube([lip(i / 48) for i in range(48)], .024, enamel, 12, closed=True)
    polish(t, n0)
    for u, w in ((.0, .34), (.86, .50), (.70, .55), (.30, .5), (.5, .34)):       # lime and dirt below the rim
        p = V(tub(u, .80))
        o = p - V((.03, cy, p.z))
        t.decal("m_nass", tuple(p), (-o.y, o.x, 0), UP, w, .15, bend=True, lift=.002)
    t.loft([[tub(i / 40, h, -k) for i in range(40)] for h, k in ((.16, .0), (.16, .006), (.25, .006), (.25, .0))], OLIVE, caps=(False, False), smooth=30)      # steel belt
    t.tube([tub(i / 48, .86, -.002) for i in range(48)], .006, coat, 5, closed=True)
    for u in (.10, .40, .60, .90):                                        # lion feet on the frame, brackets with bolts at the belt
        p = V(tub(u, .22))
        q = (p - V((.02, cy, p.z))).normalized()
        with t.at(p.x, p.y, 0, yaw=math.degrees(math.atan2(q.y, q.x))):
            t.tube([(-.02, 0, .50), (.035, 0, .475), (.045, 0, .42), (.010, 0, .365), (.020, 0, .335)], [.016, .026, .026, .017, .020], BRASS, 10)
            with t.at(.030, 0, .333):
                lump(t, .036, .030, .016, BRASS, 2.4, (12, 6))
            for y in (-.018, 0, .018):
                t.ball((.060, y, .330), .010, BRASS, 7)
            t.box(-.06, .05, -.045, .045, .298, .322, DARK, e=.006)
            t.turn([(.011, .322), (.010, .334)], STEEL, 6) if t.lod == 0 else None
    if t.lod == 0:                                                        # enamel broken off at the rim and along the belt
        for i in range(28):
            u = t.rnd.random()
            on_rim = i < 17
            h = .27 + .10 * (i % 3) ** 2 * t.rnd.random()
            c = lip(u) if on_rim else V(tub(u, h))
            o = V(tub(u, 1.0)) - V((.02, cy, c.z))
            o = V((o.x, o.y, 0)).normalized()
            g = math.radians(t.rnd.uniform(-10, 70)) if on_rim else -.25
            n = o * math.cos(g) + V((0, 0, math.sin(g)))
            r = t.rnd.uniform(.006, .014) * (1.5 if i % 5 == 0 else 1)
            with t.on(c + n * (.0225 if on_rim else .0035), V(UP).cross(n), n.cross(V(UP).cross(n))):
                o = [(r * t.rnd.uniform(.6, 1.3) * math.cos(k * .785) * (1.5 if on_rim else 1), r * t.rnd.uniform(.6, 1.2) * math.sin(k * .785)) for k in range(8)]
                t.poly([(x * 1.28, y * 1.28, .0016) for x, y in o], coat.but(col=(.30, .24, .17)))      # grey ground coat round the bare iron
                t.poly([(x, y, .0026) for x, y in o], BLACKP)
            if not on_rim:
                t.decal("run_rust", tuple(c + n * .004 - V((0, 0, .052))), tuple(V(UP).cross(n)), UP, r * 1.7, .11)
    t.tube([(-.38, cy, .44), (-.38, cy, .36), (-.52, cy, .35), (-.60, cy, .27)], .020, BRASS, 10, bend=.05)      # drain
    # taps, shower, duck, cushion, towel
    with t.at(.66, cy, .86):
        for y in (-.07, .07):
            t.rod((0, y, 0), (0, y, .07), .012, BRASS, 8)
            t.tube([(-.03, y, .085), (.03, y, .085)], .010, BRASS, 6)
            t.tube([(0, y - .03, .085), (0, y + .03, .085)], .010, BRASS, 6)
        t.rod((0, -.08, .03), (0, .08, .03), .012, BRASS, 8)
        t.tube([(0, 0, .03), (0, 0, .62), (-.20, 0, .66), (-.20, 0, .58)], .011, BRASS, 8, bend=.08)
        with t.at(-.20, 0, .53):
            t.turn([(.060, 0), (.058, .012), (.015, .05), (.015, .06)], BRASS, 14)
    with t.at(.24, cy + .02, .80, yaw=35):
        duck(t, .27)
    foam(t, cy)
    t.grid(lambda u, v: (-.30 - .30 * u, cy - .325 + .05 * math.cos(math.pi * min(1, v * 1.4)) - .006 * math.sin(u * 14), .888 - .30 * max(0, v - .15)), 10, 8, S("canvas", RED.col, wear=0), thick=.008)
    t.decal("emblem", (.10, cy - .30, .64), (1, 0, 0), (0, -.1, 1), .22, bend=True, lift=.006)
    with t.at(-.90, cy, .36):
        t.box(-.14, .10, -.26, .26, 0, .04, WOOD, e=.008)
        with t.at(-.02, 0, .04, yaw=90):
            jerrycan(t)
    t.solid([(x, .44 + y, z) for x in (-1.08, 1.1) for y in (-.16, .16) for z in (.05, .9)])
    t.solid([(x, y, z) for x in (-1.05, .75) for y in (-1.06, -.12) for z in (.1, .88)])


# ------------------------------------------------------------------ luggage
CASES = [S("plastic", c, wear=0) for c in ((.20, .085, .035), (.10, .045, .022), (.045, .085, .07), (.24, .035, .025), (.33, .24, .12), (.05, .07, .13))]


def suitcase(t, L=.62, W=.42, H=.19, st=None, straps=True, far=False):
    """lying flat, handle towards +y; the lid closes at 60 % of the height; far: for roofs, where nobody sees the underside and the buckles"""
    st, r = st or CASES[0], .042
    o = rect(-L / 2, L / 2, -W / 2, W / 2, r, 2 if far else 3)
    t.plate(o, H, st, e=.016, smooth=60, back=not far)
    for z in (H * .58, H * .64) if not far else ():                                          # brass edges of lid and body, dark gap between them
        t.plate(inset(o, -.0035), .007, BRASS, e=.002, z=z, back=False)
    t.plate(inset(o, -.001 if not far else -.0035), .006 if not far else .014, BLACKP if not far else BRASS, e=0, z=H * .605, back=False)
    for x in (-1, 1):                                                     # pressed corners that fit the round edges
        for y in (-1, 1):
            a0 = {(1, 1): 0, (-1, 1): 90, (-1, -1): 180, (1, -1): 270}[x, y]
            with t.at(x * (L / 2 - r), y * (W / 2 - r), 0):
                for p in ([(r, H * .78), (r + .003, H * .78), (r + .003, H - .016), (r - .013, H + .002), (.004, H + .002), (.004, H)], [(r - .010, .0), (r + .003, .008), (r + .003, H * .26), (r, H * .26)])[:1 if far else 2]:
                    t.turn(p if not far else p[1:5], LEATHER, 5, arc=(a0 - 4, a0 + 94), caps=False, smooth=40)
        if straps:
            def band(xx):
                return [(xx, y, z) for y, z in rect(-W / 2 - .004, W / 2 + .004, -.001, H + .004, .016, 1 if far else 2)]
            a = x * L * .30
            t.loft([band(a - .013), band(a + .013)], LEATHER, smooth=40)
            if far:
                continue
            with t.on((a, W / 2 + .004, H * .36), (-1, 0, 0), UP):        # buckle and the free end of the strap
                t.tube([(-.019, -.014, .004), (.019, -.014, .004), (.019, .014, .004), (-.019, .014, .004)], .0032, BRASS, 4, closed=True)
                t.box(-.010, .010, -.070, .02, .001, .005, LEATHER.dark(1.25), e=.001)
        with t.on((x * L * .17, W / 2 + .003, H * .615), (-1, 0, 0), UP):  # locks
            if far:
                t.box(-.020, .020, -.026, .020, 0, .010, BRASS, e=0)
                continue
            t.plate(rect(-.020, .020, -.026, .020, .006), .006, BRASS, e=.002)
            t.box(-.011, .011, -.012, .020, .006, .012, BRASS, e=.003)
    for x in (-.065, .065):
        t.box(x - .010, x + .010, W / 2, W / 2 + .010, H * .36, H * .52, BRASS, e=0 if far else .003)
    t.tube([(-.065, W / 2 + .006, H * .44), (-.058, W / 2 + .040, H * .44), (-.03, W / 2 + .052, H * .44), (.03, W / 2 + .052, H * .44), (.058, W / 2 + .040, H * .44), (.065, W / 2 + .006, H * .44)], [.006, .008, .013, .013, .008, .006], LEATHER, 5 if far else 8)


def hatbox(t, r=.20, h=.20, c=PINK):
    t.turn([(r, 0), (r, h * .72)], S("plastic", (.55, .50, .40), wear=0), 16)
    t.turn([(r + .008, h * .66), (r + .008, h - .008), (r - .002, h), (0, h)], c, 16, caps=False)
    t.box(-r - .010, r + .010, -.016, .016, 0, h + .006, c.dark(.5), e=0)
    for s in (-1, 1):
        t.tube([(0, 0, h + .008), (s * .07, .02, h + .05), (s * .10, 0, h + .02), (0, 0, h + .008)], .011, c.dark(.5), 5, bend=.03)


def birdcage(t):
    """brass cage with a yellow bird, 0.6 m high"""
    t.turn([(.17, 0), (.17, .03), (.16, .035), (0, .035)], BRASS, 18, caps=False)
    for z in (.20, .36):
        t.tube([(.155 * math.cos(a * .5236), .155 * math.sin(a * .5236), z) for a in range(12)], .004, BRASS, 4, closed=True)
    n = 14 if t.lod == 0 else 8
    for i in range(n):
        a = 2 * math.pi * i / n
        t.tube([(r * math.cos(a), r * math.sin(a), z) for r, z in ((.155, .03), (.155, .36), (.135, .44), (.08, .50), (0, .525))], .0032, BRASS, 3, caps=False)
    t.tube([(.035 * math.cos(a), 0, .56 + .035 * math.sin(a)) for a in [k * .785 for k in range(8)]], .006, BRASS, 5, closed=True)
    t.rod((-.15, 0, .17), (.15, 0, .17), .005, WOOD, 5)
    with t.at(.02, 0, .225, pitch=-35):
        lump(t, .065, .032, .035, DUCK, 2, (12, 8))
        t.ball((.055, 0, .030), .027, DUCK, 9)
        t.rod((.078, 0, .030), (.096, 0, .024), .008, BEAK, 5, r2=.001)


def spline(P, n):
    """n points per piece of a smooth curve through P"""
    P = [V(p) for p in P]
    Q = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:]):
        out += [(b * 2 + (c - a) * u + (a * 2 - b * 5 + c * 4 - d) * u * u + (b * 3 - a - c * 3 + d) * u ** 3) / 2 for u in [i / n for i in range(n)]]
    return out + [P[-1]]


def flamingo(t, far=False):
    """inflated swimming ring, 0.95 m, lying, neck up"""
    m = 36 if t.lod == 0 else 18
    c = PINK.dark(.72)

    def ring(a, b, k=0.0):                                                # wrinkles at the inner seam, where the foil is too long
        r = .130 * (1 + .030 * math.cos(b) ** 2 * (math.cos(b) < 0) * math.sin(15 * a)) + k
        q = .33 + r * math.cos(b)
        return (q * math.cos(a), q * math.sin(a), .125 + r * .96 * math.sin(b))
    t.grid(lambda u, v: ring(2 * math.pi * u, 2 * math.pi * v), *((26, 10) if far else (m * 4 // 3, 14)), PINK, smooth=80)
    if not far:
        t.tube([ring(2 * math.pi * i / m, 0, .002) for i in range(m)], .0045, c, 4, closed=True)      # welded seam
    N = [(.335, .16, .100), (.395, .27, .092), (.440, .38, .078), (.435, .50, .067), (.395, .61, .059), (.385, .715, .055), (.425, .800, .057), (.500, .835, .064), (.570, .815, .062), (.615, .775, .047)]
    k = 3 if t.lod == 0 and not far else 2
    Q = spline([(x, z, r) for x, z, r in N], k)
    t.tube([(q.x, 0, q.y) for q in Q], [q.z for q in Q], PINK, 12 if far else 18)
    for s in t.sides():
        if not far:
            t.tube([(q.x, q.z + .001, q.y) for q in Q[k:-2 * k]], .0035, c, 4)
        with t.on((.535, .0615, .845), (1, 0, 0), (0, -.25, 1)):          # printed eye
            t.turn([(.020, -.004), (.019, .002), (0, .004)], WHITE, 14, caps=False)
            t.turn([(.011, .002), (.010, .005), (0, .006)], BLACKP, 10, caps=False)
    B = spline([(.600, .788, .049), (.660, .760, .040), (.700, .715, .030), (.708, .665, .016), (.700, .635, .004)], 3)
    t.tube([(q.x, 0, q.y) for q in B[:5]], [q.z for q in B[:5]], S("plastic", (.72, .55, .42), wear=0), 10 if far else 16)
    t.tube([(q.x, 0, q.y) for q in B[4:]], [q.z for q in B[4:]], BLACKP, 10 if far else 16)
    for s in t.sides():
        for L, h, z, g in ((.23, .115, .20, .86), (.16, .080, .235, .74)):
            with t.at(-.10, .445 + (.23 - L) * .3, z, yaw=8, roll=-25):
                lump(t, L, .040, h, PINK.dark(g), 2.2, (12, 6) if far else (16, 8), fn=lambda x, y, z: (x, y, z * (1 + .10 * math.sin(x * 40) * (z < 0)) + .9 * max(0, -x) ** 2))
    with t.at(-.37, 0, .24, pitch=-35):
        lump(t, .11, .07, .035, PINK.dark(.86), 2.2, (16, 8))
    with t.at(.02, -.36, .245):
        t.turn([(.014, -.01), (.013, .012), (.016, .014), (.016, .020), (0, .022)], WHITE, 10, caps=False)


def gramophone(t, far=False):
    """box with crank, record and a brass horn of eight welded petals, 0.55 m wide"""
    t.box(-.20, .20, -.20, .20, 0, .035, WOOD, e=.012)
    t.box(-.17, .17, -.17, .17, .035, .19, WOOD, e=.010)
    t.box(-.19, .19, -.19, .19, .19, .218, WOOD, e=.010)
    for s in t.sides():
        for x in (-.172, .172):
            t.rod((x, .172, .035), (x, .172, .19), .014, WOOD, 8)
        t.turn([(.030, .168), (.030, .176), (.0, .180)], BRASS, 12, axis="y", caps=False) if t.lod == 0 else None
    t.turn([(.145, .218), (.145, .232), (.05, .236), (0, .236)], BLACKP, 26, caps=False)
    t.turn([(.045, .237), (0, .238)], RED, 14, caps=False)
    t.turn([(.045, .215), (.040, .245), (.022, .255), (.020, .30)], BRASS, 14, caps=False)
    with t.at(-.135, -.135, 0):
        t.turn([(.036, .218), (.034, .245), (.020, .255), (.020, .30)], BRASS, 12, caps=False)
    t.tube([(.02, .05, .25), (-.05, -.05, .275), (-.135, -.135, .285)], .011, STEEL, 8)
    A = (-.135, -.135, .30)
    t.tube([A, (-.17, -.15, .36), (-.19, -.10, .43), (-.15, -.045, .47), (-.085, -.0, .50)], [.019, .020, .022, .025, .029], BRASS, 12)
    with t.at(-.10, -.012, .492, pitch=-34, yaw=28):
        def horn(u, v, k=0.0):
            a, q = 2 * math.pi * u, v
            r = .028 + .045 * q + .205 * q ** 3.4 + k
            r *= 1 + (.035 * abs(math.cos(4 * a)) - .012) * q ** 2
            return (.40 * q - .085 * max(0, q - .72) ** 2 * 5, r * math.cos(a), r * math.sin(a))
        t.grid(lambda u, v: horn(1 - u, v), *((20, 5) if far else (32, 10)), BRASS, smooth=70, thick=.004)
        m = 20 if far else 32
        t.tube([horn(i / m, 1) for i in range(m)], .008, BRASS, 4 if far else 6, closed=True)
        if t.lod == 0 and not far:
            for i in range(8):
                t.tube([horn((i + .5) / 8, v, .001) for v in (.15, .4, .6, .75, .88, 1)], .003, BRASS.dark(.7), 4)
    t.tube([(.17, 0, .11), (.25, 0, .11), (.25, 0, .19)], .008, STEEL, 7, bend=.02)
    t.rod((.24, 0, .19), (.31, 0, .19), .013, WOOD, 8)


def potted_palm(t, h=.75):
    """small feather palm in a clay pot"""
    clay = S("plaster", (.40, .14, .06), wear=0)
    t.turn([(.105, 0), (.112, .008), (.150, .195), (.160, .20), (.168, .205), (.168, .245), (.160, .252), (.148, .250), (.142, .215)], clay, 26, caps=False)
    t.turn([(.145, .222), (.08, .236), (0, .240)], EARTHY, 14, caps=False)
    top, r = .22 + h * .36, t.rnd
    n = 12
    t.tube([(.035 * math.sin(2.4 * i / n), .012 * math.sin(3 * i / n), .22 + (top - .22) * i / n) for i in range(n + 1)], [.036 * (1 - .25 * i / n) * (1 + .10 * (i % 2)) for i in range(n + 1)], S("burlap", (.23, .15, .08), wear=0), 11)
    for i in range(9 if t.lod == 0 else 0):                               # stubs of old leaves
        with t.at(.022, .002, top - .05 - .016 * i, yaw=i * 137.5):
            t.rod((.015, 0, -.02), (.055, 0, .03), .011, S("burlap", (.20, .17, .07), wear=0), 5, r2=.006)
    m = 10
    for i in range(m):
        a, el = i * 137.5 + r.uniform(-12, 12), 28 + 52 * (i / (m - 1)) ** .8
        L = h * r.uniform(.60, .76) * (1 - .22 * i / m)
        g = r.uniform(.85, 1.2)
        st = S("canvas", (.055 * g, .135 * g, .026), wear=0) if i else S("canvas", (.24, .18, .05), wear=0)
        ce, se, sag = math.cos(math.radians(el)), math.sin(math.radians(el)), r.uniform(.60, .85)
        rib = lambda u: V((L * u * (ce + .10 * u), 0, L * (u * se - sag * u ** 2.2)))      # noqa: E731
        with t.at(.022, .002, top, yaw=a):
            t.begin()
            if t.lod == 2:
                t.grid(lambda u, v: rib(u) + V((0, (v - .5) * .26 * h * math.sin(math.pi * (.10 + .86 * u)), 0)), 6, 2, st)
            else:
                t.tube([rib(k / 7) for k in range(8)], [.0085 - .0008 * k for k in range(8)], st.but(col=(.13, .17, .05)), 5)
                q = 15 if t.lod == 0 else 8
                for k in range(q):
                    u = .16 + .82 * k / (q - 1)
                    p = rib(u)
                    d = (rib(min(1, u + .02)) - rib(u - .02)).normalized()
                    l = h * .27 * math.sin(math.pi * (.16 + .74 * u)) ** .8
                    for s in (-1, 1):
                        e = (d * (.55 + .9 * u * u) + V((0, s, 0)) + V((0, 0, .30))).normalized()
                        b = d * .5 * (.030 if t.lod == 0 else .05) * (1 - .3 * u)
                        l2 = l * r.uniform(.86, 1.1)
                        A, B, C = p, p + e * l2 * .5, p + e * l2 - V((0, 0, l2 * (.34 + .25 * r.random())))
                        c = V((0, 0, -.006))
                        t.poly([A - b * .5, A + b * .5, B + b, B + c, B - b][::(-1 if s < 0 else 1)], st, smooth=60)
                        t.poly([B - b, B + c, B + b, C][::(-1 if s < 0 else 1)], st, smooth=60)
            t.end(True)


def cello(t):
    """hard case of a cello, lying on its back, 1.3 m along x"""
    o = [(-.62, -.10), (-.60, -.22), (-.42, -.26), (-.24, -.20), (-.12, -.17), (.02, -.20), (.14, -.17), (.22, -.08), (.60, -.06), (.66, 0)]
    o = soften(o + [(x, -y) for x, y in o[-2::-1]], .10, 3)
    t.plate(o, .30, BLACKP, e=.045, smooth=60)
    t.plate(inset(o, -.006), .014, STEEL, e=.003, z=.16, back=False)
    for x, y in ((-.42, -.262), (.05, -.205), (.45, -.07)):
        t.box(x - .03, x + .03, y - .012, y + .02, .13, .20, BRASS, e=.004)
    t.decal("zerbrechlich", (-.28, 0, .30), (1, 0, 0), (0, 1, 0), .40)


def carpet(t, L=1.7, r=.10):
    """rolled carpet along x with fringes"""
    c = S("canvas", (.30, .045, .03), wear=0)
    t.turn([(r, 0), (r, .05), (r * 1.004, .05), (r * 1.004, .10), (r, .10), (r, L - .10), (r * 1.004, L - .10), (r * 1.004, L - .05), (r, L - .05), (r, L)], c, 12, axis="x", caps=False, sts=[c, c, DUCK.but(sl="canvas", col=(.45, .32, .12)), c, c, c, DUCK.but(sl="canvas", col=(.45, .32, .12)), c, c])
    for x, d in ((0, -1), (L, 1)):
        with t.on((x, 0, 0), (0, 1, 0), (0, 0, d)):
            t.turn([(r, 0), (r * .8, -.012), (r * .62, .004), (r * .42, -.012), (r * .22, .004), (0, -.006)], c.dark(.7), 12, caps=False)
    for x in (L * .25, L * .75):
        t.tube([(x, (r + .006) * math.cos(a), (r + .006) * math.sin(a)) for a in [k * .5236 for k in range(12)]], .008, ROPE, 5, closed=True)


def ropes(t, pts, r=.009):
    t.tube(pts, r, ROPE, 4, bend=.06)


# ------------------------------------------------------------------ bodies with a round plan: bus, ambulance
class Shell:
    """skin of a coach body. A point is given by s = metres round the plan (0 = middle of the back, then right side, front, left side), height z
    and k = distance outside of the skin"""
    def __init__(self, x0, x1, w, rr, rf, tum=.07, lean=.20, back=.10, belt=1.36, top=2.30, tuck=.05):
        self.x0, self.x1, self.w, self.rr, self.rf = x0, x1, w, rr, rf
        self.tum, self.lean, self.back, self.belt, self.top, self.tuck = tum, lean, back, belt, top, tuck
        self.a = w - rr
        self.b = self.a + math.pi / 2 * rr
        self.c = self.b + (x1 - rf) - (x0 + rr)
        self.d = self.c + math.pi / 2 * rf
        self.T = 2 * (self.d + w - rf)

    def s(self, x, side):
        """s of the place x on the straight side; side +1 = left"""
        q = self.b + x - self.x0 - self.rr
        return self.T - q if side > 0 else q

    def plan(self, s):
        s %= self.T
        m = s > self.T / 2
        q = self.T - s if m else s
        if q < self.a:
            x, y = self.x0, -q
        elif q < self.b:
            g = (q - self.a) / self.rr
            x, y = self.x0 + self.rr - self.rr * math.cos(g), -self.a - self.rr * math.sin(g)
        elif q < self.c:
            x, y = self.x0 + self.rr + q - self.b, -self.w
        elif q < self.d:
            g = (q - self.c) / self.rf
            x, y = self.x1 - self.rf + self.rf * math.sin(g), -(self.w - self.rf) - self.rf * math.cos(g)
        else:
            x, y = self.x1, -(self.w - self.rf) + q - self.d
        return x, -y if m else y

    def raw(self, s, z):
        x, y = self.plan(s)
        u = max(0, z - self.belt)
        y *= 1 - self.tum * u * u - self.tuck * max(0, self.belt - .55 - z) ** 2 * 4
        f, r = max(0, min(1, (x - self.x1 + 1.1) / 1.1)), max(0, min(1, (self.x0 + .9 - x) / .9))
        x += f * f * (.07 * (1 - (y / self.w) ** 2) - self.lean * u - .16 * max(0, self.belt - .45 - z) ** 1.5) + r * r * (self.back * u * (1 + u) + .14 * max(0, self.belt - .45 - z) ** 1.5)
        return V((x, y, z))

    def __call__(self, s, z, k=0.0):
        p = self.raw(s, z)
        if k:
            n = (self.raw(s + .01, z) - self.raw(s - .01, z)).cross(self.raw(s, z + .01) - self.raw(s, z - .01)).normalized()
            p += n * k
        return p

    def roof(self, s, v, h, k=0.0):
        p = self.raw(s, self.top)
        g = v * math.pi / 2
        c, q = max(0, math.cos(g)) ** .80, math.sin(g) ** .88
        x = max(self.x0 + .85, min(self.x1 - 1.15, p.x))
        return V((x + (p.x - x) * c, p.y * c, self.top + h * q)) - V((0, 0, k))


def patch(t, sh, S_, lo, hi, nv, st, k=0.0, inside=False):
    """piece of the skin between two heights (numbers or functions of s) over the places S_"""
    nv = nv if t.lod == 0 else 1 if t.lod == 2 else max(1, nv // 2)
    at = lambda h, s: h(s) if callable(h) else h      # noqa: E731
    R = [[sh(s, at(lo, s) + (at(hi, s) - at(lo, s)) * j / nv, k) for s in S_] for j in range(nv + 1)]
    t.loft(R if not inside else [r[::-1] for r in R], st, close=False, smooth=45)


def steps(t, a, b, d=.30):
    n = max(1, int(round(abs(b - a) / (d * (1, 1.6, 3)[t.lod]))))
    return [a + (b - a) * i / n for i in range(n + 1)]


def window(t, sh, s0, s1, lo, hi, z0, z1, st, inner, m=.05, r=.09, seal=RUBBER, open_=0.0, k=.045):
    """field of the skin from s0 to s1 and lo to hi with a round-cornered window in a rubber seal. open_ = how far the pane is pushed down"""
    a, b = s0 + m, s1 - m
    n = (4, 2, 2)[t.lod]
    H, O = [], []
    for cx, cz, ox, oz, g0 in ((b - r, z0 + r, s1, lo, 270), (b - r, z1 - r, s1, hi, 0), (a + r, z1 - r, s0, hi, 90), (a + r, z0 + r, s0, lo, 180)):
        for i in range(n + 1):
            g = math.radians(g0 + 90 * i / n)
            p = (cx + r * math.cos(g), cz + r * math.sin(g))
            H.append(p)
            first = i < n / 2
            O.append((ox, oz) if i * 2 == n else (p[0], oz) if first == (g0 in (270, 90)) else (ox, p[1]))
        if g0 in (0, 180):                                                # along the upper and the lower edge, so that it follows the curve
            xs = steps(t, *((b - r, a + r) if g0 == 0 else (a + r, b - r)), .22)[1:-1]
            H += [(x, z1 if g0 == 0 else z0) for x in xs]
            O += [(x, hi if g0 == 0 else lo) for x in xs]
    q = len(H)
    t.begin()
    for i in range(q):
        j = (i + 1) % q
        A = [O[i], O[j], H[j], H[i]]
        A = [p for i_, p in enumerate(A) if i_ == 0 or p != A[i_ - 1]]
        t.poly([sh(*p) for p in A], st, smooth=45)
        if t.lod < 2:
            t.poly([sh(*p, -k) for p in A][::-1], inner, smooth=45)
            t.poly([sh(*H[i]), sh(*H[j]), sh(*H[j], -k), sh(*H[i], -k)], inner, smooth=30)
    t.end()
    if t.lod < 2:
        t.tube([sh(*p, .002) for p in H], .012, seal, 3, closed=True)
    G = steps(t, a - .01, b + .01, .22)
    t.loft([[sh(s, z, -.018) for s in G] for z in (z0 - .01, z1 + .01 - open_)], GLASS, close=False, smooth=60)
    if open_:
        t.tube([sh(s, z1 - open_, -.016) for s in G], .010, STEEL, 5)


def arch_low(t, sh, wheels, rz, r, z0):
    """lower edge of the skirt with round openings over the wheels, and the places s where it has to be sampled"""
    def lo(s):
        x, y = sh.plan(s)
        z = z0
        for w in wheels:
            d = abs(x - w)
            if d < r and abs(y) > sh.w * .9:
                z = max(z, rz + math.sqrt(max(0, r * r - d * d)))
        return z
    d = math.sqrt(max(0, r * r - (z0 - rz) ** 2))
    g = math.degrees(math.acos(d / r)) if z0 > rz else 0
    xs = [w - r * math.cos(math.radians(g + (180 - 2 * g) * i / (14, 8, 6)[t.lod])) for w in wheels for i in range((14, 8, 6)[t.lod] + 1)]
    return lo, xs


def side_places(t, sh, side, x0, x1, xs, d=.45):
    """places s from x0 to x1 on one side, in the direction of s"""
    X = sorted({round(x, 4) for x in [*steps(t, x0, x1, d), *[x for x in xs if x0 < x < x1]]})
    return [sh.s(x, side) for x in (X if side < 0 else X[::-1])]


def hood(t, x, w, z0, z1, k=0.0, p=2.5, lo=-18):
    """section of a bonnet: egg-shaped; k = how far its top leans forward"""
    n, out = (20, 10, 6)[t.lod], []
    for i in range(n + 1):
        a = math.radians(lo + (180 - 2 * lo) * i / n)
        c, s = math.cos(a), math.sin(a)
        out.append((x + k * max(0, s), w * math.copysign(abs(c) ** (2 / p), c), (z0 + z1) / 2 + (z1 - z0) / 2 * math.copysign(abs(s) ** (2 / p), s)))
    return out


def wheel_house(t, x, r, rz, y0, y1):
    """dark tub over a wheel"""
    a = [(x + r * math.cos(math.radians(g)), rz + r * math.sin(math.radians(g))) for g in range(-8, 189, 28 if t.lod else 14)]
    st = DARK.but(shade=.6)
    for p, q in zip(a[:-1], a[1:]):
        t.poly([(p[0], y1, p[1]), (p[0], y0, p[1]), (q[0], y0, q[1]), (q[0], y1, q[1])], st, smooth=60)
    t.poly([(p[0], y0, p[1]) for p in a], st)


def bus_seat(t, st, w=.86):
    """double bench looking along +x, back with a grab rail"""
    t.box(-.19, .23, -w / 2, w / 2, .36, .47, st, e=.035)
    with t.at(-.18, 0, .43, pitch=-12):
        t.box(-.045, .035, -w / 2, w / 2, .0, .47, st, e=.035)
        t.tube([(-.01, -w / 2 + .03, .40), (-.02, -w / 2 + .08, .555), (-.02, w / 2 - .08, .555), (-.01, w / 2 - .03, .40)], .013, STEEL, 5)
    for y in (-w / 2 + .08, w / 2 - .08):
        for x in (-.16, .16):
            t.box(x - .013, x + .013, y - .013, y + .013, 0, .37, DARK, e=0, skip="bt")


def round_hub(t, x, y, r, w, side, cap=CREAM):
    """road wheel with a big hub cap"""
    t.keep = True                                                         # the disc would be too small for the far model of a bus
    wheel(t, x, y, r, r, w, CREAM.but(col=(.30, .31, .23)), side=side, dish=.10, bolts=0)
    t.keep = False
    with t.at(x, y, r, flip=side < 0):
        t.turn([(r * .30, w * .36), (r * .30, w * .43), (r * .24, w * .50), (r * .10, w * .54), (0, w * .545)], STEEL, 16, axis="y", caps=False)


def coach(t, x0, x1, axles, lean, nose):
    """body of the excursion bus between x0 and x1; nose: the front goes into a bonnet"""
    R, W, FL = .46, 1.20, .86
    sh = Shell(x0, x1, W, .62, .70, lean=lean)
    lo, xs = arch_low(t, sh, axles, R, .575, .44)
    belt, top, paint = sh.belt, sh.top, OLIVE
    xa, xb = x1 - 1.50, x1 - .72                                           # door on the right side
    d0, d1 = sh.s(xa, -1), sh.s(xb, -1)
    e0, e1 = sh.s(x0 + .62, -1), sh.s(x1 - .70, -1)
    f0, f1 = sh.T - e0, sh.T - e1
    back = [s - sh.T if s > sh.T / 2 else s for s in steps(t, f0, sh.T, .14)] + steps(t, 0, e0, .14)[1:]
    right = side_places(t, sh, -1, x0 + .62, xa, xs)
    front = [d1] + steps(t, e1, f1, .14)
    left = side_places(t, sh, 1, x0 + .62, x1 - .70, xs)
    for k, inside, st in ((0, False, paint), (-.045, True, CREAM)):
        for S_ in (back, right, front, left):
            patch(t, sh, S_, lo if not inside else FL, belt, 3 - inside, st, k, inside)
    # windows
    z0, z1 = 1.44, 2.13
    n = int(round((xa - (x0 + .62)) / .92))
    wr = [(x0 + .62 + (xa - x0 - .62) * i / n, x0 + .62 + (xa - x0 - .62) * (i + 1) / n) for i in range(n)]
    m = n + 1
    wl = [(x0 + .62 + (x1 - .70 - x0 - .62) * i / m, x0 + .62 + (x1 - .70 - x0 - .62) * (i + 1) / m) for i in range(m)]
    for i, (a, b) in enumerate(wr):
        window(t, sh, sh.s(a, -1), sh.s(b, -1), belt, top, z0, z1, paint, CREAM, open_=(0, .46, .30, 0, .46, .46)[i % 6])
    for i, (a, b) in enumerate(wl):
        window(t, sh, sh.s(b, 1), sh.s(a, 1), belt, top, z0, z1, paint, CREAM, open_=(.30, .46, 0, .46, .46, 0)[i % 6])
    mid = sh.T / 2
    patch(t, sh, [d1, e1], belt, top, 1, paint)
    for a, b in ((e1, mid - .86), (mid - .86, mid), (mid, mid + .86), (mid + .86, f1)):
        window(t, sh, a, b, belt, top, z0 + (.06 if nose else -.06), z1 + .03, paint, CREAM, m=.035, r=.10)
    for a, b in ((-.72, 0), (0, .72)):
        window(t, sh, a, b, belt, top, z0 + .05, z1 - .02, paint, CREAM, m=.05, r=.14)
    for S_ in (steps(t, f0 - sh.T, -.72, .14), steps(t, .72, e0, .14)):
        patch(t, sh, S_, belt, top, 2, paint)
        patch(t, sh, S_, belt, top, 2, CREAM, -.045, True)
    # roof, gutter, ceiling
    ring = steps(t, e0, e1, .5) + steps(t, e1, f1, .2)[1:] + steps(t, f1, f0, .5)[1:] + steps(t, f0, sh.T + e0, .2)[1:-1]
    nv = (7, 5, 3)[t.lod]
    t.loft([[sh.roof(s, v / nv, .46) for s in ring] for v in range(nv + 1)], paint, caps=(False, False), smooth=60)
    if t.lod < 2:
        t.loft([[sh.roof(s, v / 3, .42, .0) + V((0, 0, -.004)) for s in ring][::-1] for v in range(4)], CREAM, caps=(False, False), smooth=60)
    t.tube([sh(s, top, .008) for s in ring], .017, paint, 6, closed=True)
    posts = [(x, 1) for x, _ in wl[1:]] + [(x, -1) for x, _ in wr[1:]] + [(x0 + .62, 1), (x0 + .62, -1)]
    for x, side in posts:                                                  # sheets of the skirt and of the roof: joints with rivets on both sides
        q = sh.s(x, side)
        low = lo(q)
        if low < .60:
            seam(t, [sh(q, low + (belt - .04 - low) * i / 5, .0015) for i in range(6)], .0045, DARK)
            rivets(t, [(sh(q + d, z), sh(q + d, z, 1) - sh(q + d, z)) for d in (-.026, .026) for z in [low + .05 + .10 * i for i in range(9)] if z < belt - .05], .0075, paint)
    for x, _ in wl[1:]:
        rib = [sh.roof(sh.s(x, 1), v / 6, .46, -.004) for v in range(7)]
        t.tube(rib + [V((p.x, -p.y, p.z)) for p in rib[-2::-1]], .011, paint, 6)
    for x, z, side, w, h in ((x0 + 3.15, .575, 1, .62, .17), (x0 + 4.55, .575, 1, .62, .17), (x0 + 3.5, .575, -1, .70, .17), (x0 + .98, .575, -1, .34, .17)):      # lockers under the floor
        with t.on(sh(sh.s(x, side), z, .003), (-side, 0, 0), UP):
            t.plate(rect(-w / 2, w / 2, -h / 2, h / 2, .03), .012, paint, e=.005, z=-.004)
            for d in (-.32, .32):
                t.rod((w * d - .04, h / 2, .010), (w * d + .04, h / 2, .010), .010, STEEL, 7)
            t.box(-.025, .025, -h / 2 + .02, -h / 2 + .05, .006, .020, STEEL, e=.004)
    with t.on(sh(sh.s(x0 + 1.45, 1), 1.20, .0), (-1, 0, 0), UP):           # filler flap
        t.turn([(.085, -.01), (.085, .006), (.078, .011), (0, .014)], paint, 22, caps=False)
        t.box(-.100, -.066, -.022, .022, .004, .018, STEEL, e=.004)
        t.decal("diesel", (.02, -.13, .003), (1, 0, 0), (0, 1, 0), .22)
    for side in (1, -1):                                                   # dust and mud along the sill
        x = x0 + .5
        while x < x1 - .3:
            if not (side < 0 and x > xa - .35) and min(abs(x - w) for w in axles) > .85:
                t.decal("m_dreck", tuple(sh(sh.s(x, side), .60, 0)), (-side, 0, 0), sh(sh.s(x, side), .76) - sh(sh.s(x, side), .44), 1.0, .32, lift=.011)
            x += .92
    for x in (x0 + .55, x1 - 1.35):                                        # ventilators
        p = sh.roof(sh.s(max(x, x0 + .9), 1), 1, .46)
        with t.at(x if x > x0 + .9 else x0 + .9, 0, p.z - .02):
            t.turn([(.10, 0), (.10, .07), (.17, .075), (.165, .10), (.11, .14), (0, .155)], paint, 20, caps=False)
    for z, r, st in ((belt - .02, .016, STEEL), (.70, .013, STEEL)):       # trim, leaves out the door
        pts = [sh(s, z, .006) for s in steps(t, d1, sh.T + d0, .3)]
        if z > 1:
            t.tube(pts, r, st, 4)
        else:
            run = []
            for s in steps(t, d1, sh.T + d0, .15):
                if lo(s) < z - .01:
                    run.append(sh(s, z, .006))
                elif len(run) > 1:
                    t.tube(run, r, st, 4)
                    run = []
                else:
                    run = []
            t.tube(run, r, st, 4)
    for x in axles:
        for s in t.sides():
            t.tube([(x + .575 * math.cos(g), sh.raw(sh.s(x, 1), .9).y + .004, R + .575 * math.sin(g)) for g in [math.radians(a) for a in range(0, 181, 12)]], .016, paint, 6)
            wheel_house(t, x, .58, R, .62, W - .01)
    # floor, chassis
    t.box(x0 + .10, x1 - .08, -W + .05, W - .05, FL - .06, FL, TREAD, e=0)
    t.box(x0 + .35, x1 - .3, -.60, .60, .40, FL - .06, DARK, e=.02)
    for x in axles:
        t.rod((x, -.95, R), (x, .95, R), .06, DARK, 10)
    # door, folded open, steps, pole
    for x in (xa, xb):
        q = sh.s(x, -1)
        t.tube([sh(q, z, -.02) for z in (.45, .9, belt, 1.8, 2.16)], .026, STEEL, 7)
    over = [d0, (d0 + d1) / 2, d1]
    patch(t, sh, over, 2.15, top, 1, paint)
    patch(t, sh, over, 2.15, top, 1, CREAM, -.045, True)
    for i, (x, yaw) in enumerate(((xb - .03, 97), (xb - .09, 83))):
        with t.at(x, -W + (.0 if i == 0 else .02), .47, yaw=yaw):
            with t.on((0, 0, 0), (1, 0, 0), UP):
                o = rect(.02, .40, 0, 1.66, .06)
                h = rect(.075, .345, .62, 1.58, .07)
                t.plate(o, .028, paint, e=.008, holes=[h], z=-.03 * i)
                t.plate(h, .005, GLASS, e=0, z=-.03 * i + .01)
    for i, (z, y) in enumerate(((.46, -1.17), (.66, -.90))):
        t.box(xa + .03, xb - .03, y, -.60, z - .04, z, TREAD, e=.006)
        t.box(xa + .03, xb - .03, y - .008, y + .012, z - .05, z + .004, STEEL, e=.003)
    t.rod((xa - .06, -.68, FL), (xa - .06, -.68, 2.60), .017, STEEL, 8)
    t.tube([(xa - .06, -.68, 1.62), (xa - .06, -1.10, 1.62)], .014, STEEL, 7)
    for y in (-.30, .30):
        t.tube([(x0 + .8, y, 2.56), (x1 - 1.6, y, 2.56)], .013, STEEL, 6)
        for i in range(5 if t.lod == 0 else 0):
            x = x0 + 1.1 + i * 1.0
            t.tube([(x, y, 2.55), (x + .03, y, 2.38), (x + .06, y, 2.32), (x, y, 2.30), (x - .06, y, 2.32), (x - .03, y, 2.38)], .007, LEATHER, 3)
    # seats
    k = 0
    for side in (-1, 1):
        x = x0 + .85
        while x < (xa - .45 if side < 0 else x1 - 1.95):
            c = (CASES[3], CASES[4], CASES[3], CASES[2])[(k * 7 // 3) % 4]
            with t.at(x, side * .68, FL):
                bus_seat(t, c)
            x += .80
            k += 1
    with t.at(x1 - 1.30, .58, FL):                                        # driver
        t.box(-.20, .22, -.24, .24, .30, .44, LEATHER, e=.045)
        with t.at(-.20, 0, .42, pitch=-10):
            t.box(-.06, .05, -.24, .24, .0, .56, LEATHER, e=.045)
        t.rod((0, 0, 0), (0, 0, .32), .05, DARK, 10)
    t.prism([(x1 - .62, FL), (x1 - .62, 1.28), (x1 - .50, 1.40), (x1 - .16, 1.42), (x1 - .16, FL)], -.95, .95, CREAM, e=.03)
    with t.on((x1 - .565, .58, 1.335), (0, -1, 0), (.12, 0, .12)):
        t.decal("gauges", (0, .02, .006), (1, 0, 0), (0, 1, 0), .34)
    with t.on((x1 - .78, .58, 1.52), (0, 1, 0), (.55, 0, .55)):
        t.tube([(.24 * math.cos(a * .2618), .24 * math.sin(a * .2618), 0) for a in range(24)], .014, CREAM, 7, closed=True)
        for a in (.5, 2.64, 4.71):
            t.rod((0, 0, -.03), (.235 * math.cos(a), .235 * math.sin(a), 0), .008, STEEL, 5)
        t.rod((0, 0, -.55), (0, 0, -.01), .022, DARK, 8)
    for x in (wl[2], wl[5]):                                              # curtains
        for d in (0, 1):
            xx = x[0] + .08 if d == 0 else x[1] - .30
            t.grid(lambda u, v: (xx + .22 * (1 - u), W - .115 - .09 * max(0, v - .2) + .014 * math.sin(u * 19), 1.50 + .68 * v), 8, 2, S("canvas", (.42, .06, .04), wear=0), thick=.003)
    # line number over the windscreen, number plates, lamps, traces of the old paint
    q = sh.raw(mid, top)
    with t.on((q.x + .03, 0, top + .13), (0, 1, 0), (-.30, 0, 1)):
        t.plate(rect(-.66, .66, -.12, .12, .05), .10, paint, e=.02, z=-.10)
        t.decal("m_linie", (0, 0, .002), (1, 0, 0), (0, 1, 0), 1.16, .18)
    t.decal("m_rest", tuple(sh(sh.s((x0 + x1) / 2 - .35, 1), 1.10, 0)), (-1, 0, 0), UP, 3.0, .32, lift=.006)
    t.decal("m_rest", tuple(sh(sh.s((x0 + x1) / 2 - .75, -1), 1.10, 0)), (1, 0, 0), UP, 2.6, .30, lift=.006)
    for name, x, z, side, w in (("m_brush", x0 + .95, 1.12, 1, .75), ("m_brush2", x1 - 1.15, 1.16, 1, .62), ("m_brush2", x0 + .9, .90, -1, .7), ("m_brush", xa - .5, .95, -1, .6)):
        t.decal(name, tuple(sh(sh.s(x, side), z, 0)), (-side, 0, 0), UP, w, w * .3, lift=.006)
    t.decal("m_brush", tuple(sh(.0, .98, 0)), (0, -1, 0), UP, .9, .26, bend=True)
    t.decal("m_wer", tuple(sh(.0, .775, 0)), (0, -1, 0), UP, .74, bend=True)
    for s in t.sides():
        q = sh(.86, .84, .0)
        with t.on((q.x - .0, .86, .84), (-.30, -1, 0), UP):
            tail_lamp(t)
        for x in (x0 + .9, (x0 + x1) / 2, x1 - .9)[:3 if s > 0 else 2]:        # not in the door
            t.decal("m_nass", tuple(sh(sh.s(x, 1), 1.24, 0)), (-1, 0, 0), UP, .7, .20, lift=.007)
    with t.on(sh(0, .62, .02), (0, -1, 0), UP):
        t.plate(rect(-.25, .25, -.07, .07, .01), .01, WHITE, e=.003, z=-.01)
        t.decal("m_kz1", (0, 0, .002), (1, 0, 0), (0, 1, 0), .46)
    t.tube([(sh(s, .50, .07)) for s in steps(t, -1.5, 1.5, .12)], .040, STEEL, 9)
    for s in (-.5, .5):
        t.rod(sh(s, .50, .05), sh(s, .50, -.25), .025, DARK, 7)
    with t.on(sh(.5, 1.18, 0), (0, -1, 0), UP):                            # emblem badly placed on the back
        t.decal("emblem", (0, 0, .004), (1, 0, 0), (0, 1, 0), .30, bend=True)
    return sh


def bus_rack(t, x0, x1, zr, W=.86, back=None):
    """roof rack with the luggage of the whole company, ladder at the back"""
    z = zr + .13
    for s in t.sides():
        for h, r in ((.0, .020), (.20, .018)):
            t.tube([(x0, 0, z + h), (x0, W - .16, z + h), (x0 + .16, W, z + h), (x1 - .16, W, z + h), (x1, W - .16, z + h), (x1, 0, z + h)], r, STEEL.but(col=(.36, .36, .33)), 6, bend=.10)
        n = 6
        for i in range(n):                                                # feet: bent outwards down to clamps on the gutter
            x = x0 + .25 + (x1 - x0 - .5) * i / (n - 1)
            t.tube([(x, W, z + .20), (x, W, z + .03), (x, W + .015, z - .05), (x, 1.060, z - .26), (x, 1.100, z - .34), (x, 1.150, z - .535)], .015, DARK, 6)
            t.box(x - .035, x + .035, 1.125, 1.178, z - .60, z - .525, DARK, e=.008)
            t.rod((x, 1.17, z - .56), (x, 1.19, z - .56), .012, STEEL, 6)
    if back:                                                              # ladder from the belt over the round back to the rack
        L = [back(0, 1.30, .01), back(0, 1.34, .09), back(0, 2.20, .09), back.roof(0, .10, .46) + V((-.10, 0, .02)), back.roof(0, .34, .46) + V((-.08, 0, .07)), back.roof(0, .62, .46) + V((-.02, 0, .09)), V((x0 - .01, 0, z + .02))]
        for s in t.sides():
            t.tube([p + V((0, .17, 0)) for p in spline(L, 2)], .016, STEEL.but(col=(.36, .36, .33)), 6)
            with t.at(*(L[0] + V((.0, .17, 0)))):
                t.box(-.012, .012, -.03, .03, -.05, .05, DARK, e=.005)
        for k in range(4):
            p = L[1].lerp(L[2], (k + .35) / 4)
            t.rod(p - V((0, .17, 0)), p + V((0, .17, 0)), .012, STEEL.but(col=(.36, .36, .33)), 7)
        for p in (L[4], L[5]):
            t.rod(p - V((0, .17, 0)), p + V((0, .17, 0)), .012, STEEL.but(col=(.36, .36, .33)), 7)
    for i in range(7):
        y = -W + .09 + i * (2 * W - .18) / 6
        t.box(x0 + .02, x1 - .02, y - .055, y + .055, z - .012, z + .010, WOOD, e=.005)
    z += .012
    L = x1 - x0

    def put(u, y, h=0, yaw=0, **k):
        return t.at(x0 + u, y, z + h, yaw=yaw, **k)
    with put(.50, .40, yaw=4):
        suitcase(t, .74, .50, .22, CASES[0], far=True)
    with put(.52, .36, .22, yaw=-10):
        suitcase(t, .60, .40, .17, CASES[2], far=True)
    with put(.46, -.38, yaw=92):
        suitcase(t, .70, .46, .24, CASES[3], far=True)
    with put(.48, -.40, .24, yaw=30):
        hatbox(t)
    with put(1.30, .42, yaw=-3):                                          # wooden box
        t.box(-.33, .33, -.34, .34, 0, .44, WOOD, e=.008)
        for x in (-.29, .29):
            t.box(x - .035, x + .035, -.355, .355, .0, .455, WOOD, e=.006)
        t.decal("kokos", (0, .342, .22), (-1, 0, 0), UP, .46)
    with put(1.30, .42, .455, yaw=50):
        birdcage(t)
    with put(1.02, -.50, .10):
        carpet(t, 2.0, .10)
    with put(2.02, .44, yaw=2):
        suitcase(t, .64, .46, .20, CASES[4], far=True)
    with put(2.04, .46, .20, yaw=7):
        suitcase(t, .56, .40, .18, CASES[5], far=True)
    with put(2.03, .44, .38, yaw=-12):
        suitcase(t, .46, .32, .14, CASES[1], far=True)
    if L > 3.6:
        with put(3.05, .10, .0, yaw=12):
            flamingo(t, True)
        with put(3.62, -.45, yaw=20):
            gramophone(t, True)
    with put(L / 2 - .1, -.86, .24, roll=98):                             # surfboard tied to the side
        lump(t, 1.15, .27, .030, DUCK, 2.4, (26, 6))
        t.box(-1.05, 1.05, -.012, .012, .026, .034, RED, e=0)
    for u in (.9, 1.7, 2.45):
        ropes(t, [(x0 + u, W, z + .18), (x0 + u, .55, z + .60), (x0 + u, -.1, z + .44), (x0 + u, -.60, z + .25), (x0 + u, -W, z + .18)], .007)


def bus_solid(t, x0, x1):
    t.solid([(x, y, z) for x in (x0 + .1, x1 - .1) for y in (-1.15, 1.15) for z in (.4, 2.2)] + [(x, y, 2.72) for x in (x0 + .8, x1 - .9) for y in (-.5, .5)])


@model(9.0)
def bus(t):
    """old bonneted excursion bus with a round nose, olive by brush, luggage on the roof, door open; 9.1 x 2.5 x 3.6 m, bus stop or parking area"""
    xf = 2.95
    sh = coach(t, -4.45, xf, (-2.55,), .16, True)
    R, xa = .46, 3.35
    for x, r in ((-2.55, 1.0), (xa, .98)):
        for s in (1, -1):
            round_hub(t, x, s * r, R, .25, s)
    t.rod((xa, -.95, R), (xa, .95, R), .055, DARK, 10)
    t.box(2.6, 4.3, -.42, .42, .42, .62, DARK, e=.03)

    rows = [(4.42, .30, .62, 1.16, -.10), (4.40, .40, .56, 1.24, -.08), (4.30, .50, .52, 1.32, -.05), (3.95, .60, .52, 1.405, 0), (3.40, .72, .52, 1.46, 0), (2.90, .90, .52, 1.50, 0), (2.68, .99, .52, 1.52, 0)]
    t.loft([hood(t, *q) for q in rows[::-1]], OLIVE, close=False, smooth=60)
    t.poly(hood(t, *rows[0]), OLIVE)
    for s in t.sides():                                                   # lid edge, louvres, big teardrop wings
        t.tube([(x, w * .985, z0 + (z1 - z0) * .66) for x, w, z0, z1, _ in rows[2:]], .010, STEEL, 5)
        for i in range(7 if t.lod == 0 else 0):
            x = 3.0 + i * .11
            w = .90 - (x - 2.9) / .5 * .18 if x < 3.4 else .72 - (x - 3.4) / .55 * .12
            t.grid(lambda u, v: (x + .07 * (1 - u), w + .004 + .026 * u * (1 - abs(2 * v - 1) ** 6), .84 + .24 * v), 2, 5, OLIVE, thick=.003, back=BLACKP)

        def wing(u, v):
            """pontoon wing: a long drop that ends in the side of the body"""
            b = math.pi / 2 * u
            return (xa + (.66 if v < .5 else 1.02) * math.cos(math.pi * v), .58 + .64 * math.sin(b) ** .8, .40 + .63 * math.sin(math.pi * v) ** .85 - .17 * (1 - math.cos(b)) ** 1.6)
        t.grid(wing, 8, 16, OLIVE, smooth=70, thick=.008, back=DARK)
        t.tube([wing(1, i / 16) for i in range(17)], .012, OLIVE, 4)
        t.box(2.33, 2.80, .80, 1.19, .42, .45, TREAD, e=.008)
        with t.at(3.98, .74, 1.20):
            headlamp(t, .155, STEEL, cage=False, post=.16)
        with t.at(3.62, 1.08, 1.04):
            t.turn([(.0, -.09), (.030, -.06), (.036, 0), (.030, .02), (0, .03)], OLIVE, 12, axis="x", sts=[OLIVE, OLIVE, LAMPO, LAMPO], caps=False)
        p = sh(sh.s(2.1, 1), 1.9, .02)
        t.tube([p, p + V((.28, .14, .10)), p + V((.42, .16, .0)), p + V((.42, .16, -.16))], .012, STEEL, 7, bend=.08)
        with t.at(*(p + V((.42, .17, -.30)))):
            t.box(-.02, .012, -.085, .085, -.15, .15, STEEL, e=.014)
            t.box(-.026, -.020, -.07, .07, -.135, .135, PANE, e=0)
    # oval grille with upright bars, ornament
    with t.on((4.425, 0, .90), (0, 1, 0), (-.10, 0, 1)):
        o = [(.27 * math.cos(a), .24 * math.sin(a)) for a in [2 * math.pi * i / 28 for i in range(28)]]
        t.plate(inset(o, -.035), .035, STEEL, e=.012, holes=[o])
        t.plate(o, .008, BLACKP.but(shade=.4), e=0)
        for i in range(11 if t.lod == 0 else 5):
            x = -.235 + .47 * i / (10 if t.lod == 0 else 4)
            h = .24 * math.sqrt(max(0, 1 - (x / .27) ** 2))
            t.box(x - .008, x + .008, -h, h, .008, .030, STEEL, e=.004)
        t.decal("emblem", (0, 0, .034), (1, 0, 0), (0, 1, 0), .17)
    with t.at(4.28, 0, 1.335):
        duck(t, .17)
    for z in (.42, .54):
        t.tube([(4.05, -1.16, z), (4.42, -1.02, z), (4.66, -.50, z), (4.70, 0, z), (4.66, .50, z), (4.42, 1.02, z), (4.05, 1.16, z)], .032, STEEL, 9, bend=.25)
    for y in (-.42, .42):
        t.box(4.2, 4.66, y - .03, y + .03, .44, .52, DARK, e=.008)
    with t.on((4.715, 0, .48), (0, 1, 0), UP):
        t.plate(rect(-.25, .25, -.07, .07, .01), .01, WHITE, e=.003)
        t.decal("m_kz1", (0, 0, .011), (1, 0, 0), (0, 1, 0), .46)
    bus_rack(t, -3.6, .6, 2.74, back=sh)
    bus_solid(t, -4.45, xf)
    t.solid([(x, y, z) for x, z1 in ((2.9, 1.5), (4.6, 1.1)) for y in (-1.1, 1.1) for z in (.3, z1)])


# ------------------------------------------------------------------ field ambulance
def bell(t):
    """brass bell on a bracket, hangs at the origin"""
    t.turn([(.085, -.10), (.075, -.085), (.058, -.03), (.045, .01), (.02, .03), (0, .034)], BRASS, 16, caps=False)
    t.turn([(0, -.03), (.055, -.04), (.080, -.10)], BRASS.dark(.5), 16, caps=False)
    t.ball((0, 0, -.10), .018, DARK, 7)
    t.tube([(0, -.11, -.10), (0, -.11, .07), (0, 0, .07), (0, 0, .02)], .010, DARK, 6, bend=.03)


def stretcher(t, c=CANVAS):
    """along x, 1.9 m"""
    for y in (-.25, .25):
        t.rod((-1.05, y, 0), (1.05, y, 0), .018, WOOD, 7)
    t.grid(lambda u, v: (-.86 + 1.72 * u, -.25 + .50 * v, .012 - .05 * math.sin(math.pi * v)), 4, 5, c, thick=.004)
    with t.at(-.68, 0, .045):
        lump(t, .15, .20, .05, WHITE.but(sl="canvas"), 3, (12, 6))
    t.grid(lambda u, v: (.0 + .84 * u, -.27 + .54 * v, .030 - .02 * math.sin(math.pi * v) + .006 * math.sin(u * 15)), 8, 5, S("canvas", (.34, .05, .03), wear=0), thick=.02)


def blue_lamp(t):
    t.turn([(.085, 0), (.085, .03), (.07, .035)], DARK, 16)
    t.turn([(.068, .035), (.068, .12), (.05, .15), (0, .16)], S("plastic", (.03, .12, .62), 2, wear=0), 16, caps=False)


@model(5.6)
def ambulance(t):
    """4x4 field ambulance with bonnet and a tall box, one rear door open (stretchers, tea kitchen); 5.6 x 2.3 x 3.0 m, hospital, parking area"""
    R, X = .46, (1.66, -1.45)
    BOX, CAB = S("paint", CREAM.col, wear=.9), OLIVE.but(wear=.9)
    for s in t.sides():
        t.prism([(-2.60, .62), (2.35, .62), (2.35, .74), (-2.60, .74)], .34, .41, DARK, e=.006)
    for x in (-2.4, -.9, .1, 1.1, 2.2):
        t.box(x - .04, x + .04, -.36, .36, .62, .74, DARK, e=.006)
    for x in X:
        axle(t, x, R, .84)
        for s in (1, -1):
            t.wheel(x, s * .88, R, R, .25, RIM, side=s, lugs=20, bolts=6)
    t.rod((1.5, .05, .46), (-1.3, .05, .46), .035, DARK, 8)
    # bonnet and flat grille with slots
    rows = [(2.36, .47, .66, 1.34), (2.30, .50, .66, 1.38), (1.70, .58, .66, 1.43), (1.02, .70, .66, 1.48)]
    nb = len(t.F)
    fine = [rows[3]] + [tuple(a + (b - a) * i / k for a, b in zip(p, q)) for p, q, k in ((rows[3], rows[2], 7), (rows[2], rows[1], 6), (rows[1], rows[0], 1)) for i in range(1, k + 1)] if t.lod == 0 else rows[::-1]
    with t.warp(dents([((1.45, .25, 1.45), .13, (0, 0, -.012)), ((1.92, -.22, 1.41), .10, (.004, 0, -.011)), ((1.75, .52, 1.20), .09, (0, -.010, 0)), ((1.25, -.62, 1.25), .12, (0, .012, 0)), ((2.1, .30, 1.38), .07, (0, 0, -.007))])):
        t.loft([hood(t, *q, p=4.5) for q in fine], CAB, close=False, smooth=50)
    scuff(t, nb, .16)
    if t.lod == 0:
        F = t.F[nb:]
        stamp(t, F, (1.66, 0, 1.46), (1, 0, 0), (0, 1, 0), 1.25, .86, "v_dust", lo=.5)
        for s in (-1, 1):                                                  # paint gone where the lid is lifted and round the catches
            stamp(t, F, (2.22, s * .30, 1.385), (0, s, 0), (1, 0, .1), .46, .11, "v_chips", lo=.5)
            stamp(t, F, (1.55, s * .62, 1.24), (-s, 0, 0), UP, .80, .09, "v_chips")
            stamp(t, F, (1.55, s * .62, .74), (-s, 0, 0), UP, 1.0, .14, "v_chips")
    t.poly(hood(t, *rows[0], p=4.5), CAB)

    def bonnet(x, z, k=0.0):                                               # its left skin
        q, p = next((a, b) for a, b in zip(rows, rows[1:]) if x >= b[0] - 1e-6)
        g = (x - q[0]) / (p[0] - q[0])
        w, lo, hi = (q[j] + (p[j] - q[j]) * g for j in (1, 2, 3))
        return V((x, w * max(0, 1 - abs(2 * (z - lo) / (hi - lo) - 1) ** 4.5) ** (1 / 4.5) + k, z))
    for xa, xb in ((1.035, 1.10), (2.14, 2.19)):                           # bands over the joints of its sheets, rubbed at the edges
        def sec(x, e):
            y, zt = bonnet(x, 1.0).y, next(a[3] + (b[3] - a[3]) * (x - a[0]) / (b[0] - a[0]) for a, b in zip(rows, rows[1:]) if x >= b[0] - 1e-6)
            return hood(t, x, y + e, .66 - e, zt + e, p=4.5)
        t.loft([sec(xa, .0), sec(xa + .004, .008), sec(xb - .004, .008), sec(xb, .0)], CAB, close=False, smooth=30, worn=.30)
    with t.on((2.362, 0, 1.0), (0, 1, 0), UP):
        for i in range(8):
            x = -.315 + .09 * i
            t.plate(rect(x - .026, x + .026, -.21, .23, .026), .014, CAB, e=.006, holes=[rect(x - .015, x + .015, -.198, .218, .015)])
            t.plate(rect(x - .015, x + .015, -.198, .218, .015), .003, BLACKP.but(shade=.3), e=0)
        t.decal("m_kz2", (0, -.285, .004), (1, 0, 0), (0, 1, 0), .34)
    ridge = [(1.03, 1.482), (1.70, 1.432), (2.29, 1.382)]                  # piano hinge of the two bonnet halves
    for i in range(12 if t.lod == 0 else 1):
        n = 12 if t.lod == 0 else 1
        a, b = (next(p[1] + (q[1] - p[1]) * (x - p[0]) / (q[0] - p[0]) for p, q in zip(ridge[:-1], ridge[1:]) if x <= q[0] + 1e-6) for x in (1.03 + 1.26 * i / n, 1.03 + 1.26 * (i + .94) / n))
        t.rod((1.03 + 1.26 * i / n, 0, a + .002), (1.03 + 1.26 * (i + .94) / n, 0, b + .002), .011, CAB, 8)
    for s in t.sides():
        with t.at(0, 0, R - .56):
            n0 = len(t.F)
            fender(t, X[0], .62, .52, 1.10, 6, 160, CAB, .045, .05)
            scuff(t, n0, .14)
            if t.lod == 0:
                F = t.F[n0:]
                stamp(t, F, (X[0], .81, 1.20), (1, 0, 0), (0, 1, 0), .95, .52, "v_dust", lo=.5)
                for a, w in ((38, .5), (75, .6), (120, .6)):               # the rolled edge is knocked most
                    a = math.radians(a)
                    stamp(t, F, (X[0] + .62 * math.cos(a), 1.03, .56 + .62 * math.sin(a)), (-math.sin(a), 0, math.cos(a)), (0, 1, 0), w, .12, "v_chips", lo=.5)
        t.box(.10, 1.06, .74, 1.08, .52, .55, TREAD, e=.008)
        with t.at(2.18, .78, 1.18):
            headlamp(t, .10, CAB, post=.12, deep=True)
        for i in range(8):
            louvre(t, bonnet, 1.17 + i * .085, 1.23 + i * .085, .90, 1.14, CAB)
        t.tube([bonnet(x, 1.205, -.001) for x in (1.10, 1.4, 1.7, 2.0, 2.14)], .007, CAB, 5)      # lid and side wall: rolled edge, dark joint, catches
        gap(t, [bonnet(x, 1.192, .0005) for x in (1.10, 1.4, 1.7, 2.0, 2.14)], .005)
        for x in (1.30, 1.98):
            with t.on(bonnet(x, 1.20), (-1, .15, 0), UP):
                t.box(-.022, .022, -.075, -.040, 0, .016, STEEL, e=.004)
                t.tube([(-.012, -.05, .014), (-.012, .024, .020), (.012, .024, .020), (.012, -.05, .014)], .005, STEEL, 5)
                t.box(-.020, .020, .016, .036, 0, .016, STEEL, e=.004)
        rivets(t, [(bonnet(1.0675, .80 + .07 * i, .008), (0, 1, 0)) for i in range(6)] + [(bonnet(2.165, .80 + .07 * i, .008), (0, 1, 0)) for i in range(7)], .009, CAB)
        t.decal("m_nass", tuple(bonnet(1.55, 1.02)), (-1, .17, 0), UP, 1.0, .30, bend=True)
        t.tube([(.98, 1.0, 1.42), (1.12, 1.22, 1.45), (1.12, 1.22, 1.80)], .010, BLACKP, 6, bend=.05)
        with t.at(1.12, 1.23, 1.76):
            t.box(-.02, .012, -.08, .08, -.14, .14, BLACKP, e=.014)
            t.box(-.026, -.020, -.065, .065, -.125, .125, PANE, e=0)
    t.box(2.44, 2.56, -1.0, 1.0, .58, .74, CAB, e=.02)
    t.decal("v_chips", (2.56, 0, .695), (0, -1, 0), (0, 0, -1), 1.9, .09), t.decal("v_chips", (2.56, .2, .61), (0, 1, 0), UP, 1.5, .06)
    t.decal("v_dust", (2.50, 0, .74), (0, 1, 0), (-1, 0, 0), 1.9, .11)
    for y in (-.36, .36):
        t.box(2.30, 2.46, y - .04, y + .04, .61, .73, DARK, e=.008)
        with t.on((2.56, y * 1.6, .68), (0, 1, 0), UP):
            shackle(t)
    # cab: windscreen, doors, seats
    X0, X1, W, ZB, ZR = .06, 1.02, 1.0, 1.46, 2.12
    t.box(X0, X1, -.96, .96, .70, .76, DARK, e=.008)
    t.panel((X1, -W, .74), (X1, W, .74), (X1, W, ZB), (X1, -W, ZB), .03, CAB, e=.015)
    t.panel((X1, -W, ZB), (X1, W, ZB), (X1 - .13, W - .05, ZR), (X1 - .13, -W + .05, ZR), .035, CAB, e=.012, holes=[(.09, .97, .08, .58, .06), (1.03, 1.91, .08, .58, .06)])
    t.panel((X1 - .020, -.94, ZB + .05), (X1 - .020, .94, ZB + .05), (X1 - .138, .92, ZR - .04), (X1 - .138, -.92, ZR - .04), .004, GLASS, e=0)
    with t.on((X1, 0, ZB), (0, 1, 0), (-.13, 0, .66)):
        for y in (-.47, .47):
            t.plate(rect(y - .45, y + .45, .07, .59, .07), .010, RUBBER, e=.004, holes=[rect(y - .425, y + .425, .095, .565, .05)])
            t.decal("m_dreck", (y, .140, -.010), (1, 0, 0), (0, 1, 0), .84, .09, lift=.0)      # the wipers leave the dirt in the corners
            with t.at(y + .30, .055, .0):                                 # wiper: pivot, arm, blade lying on the glass
                t.turn([(.022, -.002), (.020, .016), (.010, .022), (.010, .034), (0, .036)], STEEL, 12, caps=False)
                with t.at(yaw=168):
                    t.box(.0, .30, -.007, .007, .024, .030, BLACKP, e=.002)
                    t.box(.06, .50, -.005, .005, .014, .024, RUBBERB, e=.001)
                    t.box(.27, .31, -.010, .010, .020, .034, STEEL, e=.003)
    seat = LEATHER.but(col=(.27, .135, .065))                              # light enough to be seen through the glass
    for s in t.sides():
        with t.on((X1 - .04, W, .78), (-1, 0, 0), UP):
            t.plate(soften([(0, .10), (.10, .0), (.90, 0), (.90, .69), (0, .69)], .04), .035, CAB, e=.010, z=-.02)
            t.plate(rect(.12, .78, .12, .38, .04), .008, CAB, e=.006, z=.015, back=False)
            for y in (.20, .58):
                t.rod((-.01, y - .05, .012), (-.01, y + .05, .012), .014, CAB, 8)
            t.tube([(.72, .60, .01), (.72, .60, .05), (.82, .60, .05), (.82, .60, .01)], .010, STEEL, 6, bend=.015)
            for y in (.20, .58):                                           # strap hinges
                t.box(.0, .108, y - .022, y + .022, .0, .024, CAB, e=.004)
                rivets(t, [((x, y, .024), (0, 0, 1)) for x in (.045, .085)], .009, CAB)
            rivets(t, [((.16 + .115 * i, .045, .015), (0, 0, 1)) for i in range(7)] + [((.875, .08 + .11 * i, .015), (0, 0, 1)) for i in range(6)], .008, CAB)
            gap(t, [(x, y, .0) for x, y in ((-.008, .69), (-.008, .10), (.10, -.008), (.908, -.008), (.908, 1.33))], .007)
            t.decal("v_chips", (.45, .045, .0155), (1, 0, 0), (0, 1, 0), .78, .085), t.decal("v_chips", (.845, .36, .0155), (0, 1, 0), (-1, 0, 0), .55, .08)
            t.decal("v_dust", (.46, .25, .024), (1, 0, 0), (0, 1, 0), .62, .22), t.decal("m_dreck", (.46, .80, -.009), (1, 0, 0), (0, 1, 0), .74, .10, lift=.0)
            t.plate(rect(.08, .80, .06, .64, .05), .030, seat.dark(.75), e=.010, z=-.052)      # lining of the door with its pocket and a crank
            t.decal("m_nass", (.46, .60, .0155), (1, 0, 0), (0, 1, 0), .80, .17)
            t.decal("m_scuff", (.70, .52, .0155), (1, 0, 0), (0, 1, 0), .34, .16)
            h = soften([(.09, .76), (.82, .76), (.82, 1.25), (.19, 1.25)], .06)
            t.plate([(.0, .69), (.90, .69), (.90, 1.34), (.12, 1.34)], .025, CAB, e=.008, z=-.02, holes=[h])
            t.plate(h, .004, GLASS, e=0, z=-.014)
        with t.at(.38, .46, .76):
            t.box(-.22, .24, -.24, .24, .14, .40, seat, e=.05)
            with t.at(-.22, 0, .40, pitch=-8):
                t.box(-.06, .02, -.25, .25, 0, .62, seat.dark(.7), e=.04)
                for i in range(4):                                         # stuffed in four rolls, with piping at the top
                    with t.at(.02, -.177 + .118 * i, .30):
                        lump(t, .055, .062, .29, seat, 3, (8, 5))
                t.tube([(.025, -.245, .05), (.03, -.245, .60), (.03, .245, .60), (.025, .245, .05)], .012, seat.dark(.6), 5, bend=.05)
        t.box(.80, .93, .12, .82, 2.02, 2.035, CREAM, e=.004)               # sun visor
    INNER = CAB.but(col=(.040, .044, .026), wear=.3)                       # dark lining of the cab: rear wall with a small window, roof, top of the dashboard
    t.panel((.050, -.94, .78), (.050, .94, .78), (.050, .94, 2.09), (.050, -.94, 2.09), .012, INNER, e=0)
    t.box(.05, .86, -.92, .92, 2.075, 2.095, S("canvas", (.20, .18, .12), wear=0), e=0)
    for z in (.95, 1.42, 1.98):
        t.box(.050, .066, -.92, .92, z - .018, z + .018, INNER, e=.006)
    t.box(.80, 1.0, -.94, .94, 1.16, 1.40, CAB, e=.03)
    t.rod((.83, -.93, 1.40), (.83, .93, 1.40), .045, LEATHER.dark(.6), 10)
    t.box(.83, .99, -.93, .93, 1.39, 1.435, LEATHER.dark(.6), e=.01)
    with t.on((.797, -.46, 1.28), (0, -1, 0), UP):                         # glove box, two knobs
        t.plate(rect(-.24, .24, -.085, .085, .03), .010, INNER, e=.004)
        t.box(-.03, .03, .045, .065, .010, .024, STEEL, e=.003)
    for y in (.10, .0, -.10):
        t.ball((.785, y, 1.26), .018, RED if y > .05 else BLACKP, 8)
    with t.at(.90, -.12, 1.435):                                           # mug and a tin of plasters on top of it
        t.turn([(.036, 0), (.040, .09), (.034, .09), (.032, .05), (0, .05)], WHITE, 12, caps=False)
    with t.at(.90, -.52, 1.435, yaw=14):
        t.box(-.05, .05, -.12, .12, 0, .07, RED, e=.008)
    t.decal("gauges", (.797, .46, 1.29), (0, -1, 0), UP, .34)
    with t.on((.70, .46, 1.52), (0, 1, 0), (.42, 0, .9)):
        t.tube([(.20 * math.cos(a * .2618), .20 * math.sin(a * .2618), 0) for a in range(24)], .013, CREAM, 7, closed=True)
        for a in (.5, 2.64, 4.71):
            t.rod((0, 0, -.02), (.195 * math.cos(a), .195 * math.sin(a), 0), .008, STEEL, 5)
        t.rod((0, 0, -.45), (0, 0, 0), .02, DARK, 7)
    with t.on((.066, 0, 1.70), (0, 1, 0), UP):                             # first aid box on the wall between the seats
        t.box(-.13, .13, -.13, .13, 0, .09, WHITE, e=.012)
        t.decal("redcross", (0, 0, .09), (1, 0, 0), (0, 1, 0), .20)
    # box: rounded tunnel, its nose over the cab
    Z0, Z1, B = 1.0, 2.78, 1.08

    def ring(x, b, z0, z1, rr):
        n = (4, 3, 1)[t.lod]
        return [(x, y, z) for y, z in rect(-b, b, z0, z1, (.03, .03, rr, rr), n)]
    t.loft([ring(x, B, Z0, Z1, .24) for x in (-2.62, .03)], BOX, caps=(False, False), smooth=40)
    t.loft([ring(.03, B, 2.10, Z1, .24), ring(.72, B, 2.10, Z1, .24), ring(.90, B - .03, 2.12, Z1 - .05, .22), ring(1.02, B - .12, 2.17, Z1 - .16, .18), ring(1.06, B - .22, 2.23, Z1 - .26, .12)], BOX, caps=(False, True), smooth=70, worn=.10)
    with t.on((1.06, 0, 2.382), (0, 1, 0), UP):                            # its name board between two rails
        t.plate(rect(-.60, .60, -.095, .095, .012), .012, RED, e=.004)
        t.decal("m_sanka", (0, 0, .012), (1, 0, 0), (0, 1, 0), 1.16, .178)
        for q in (-1, 1):
            t.box(-.62, .62, q * .102 - .008, q * .102 + .008, 0, .022, BOX, e=.004)
        for q in (-1, 1):
            t.decal("v_chips", (q * .50, -.125, .002), (1, 0, 0), (0, 1, 0), .60, .055)
            t.decal("v_chips", (q * .80, 0, .002), (0, -q, 0), (q, 0, 0), .22, .035)
    t.panel((.035, -B, Z0), (.035, B, Z0), (.035, B, 2.12), (.035, -B, 2.12), .03, BOX, e=0)
    for x in (-2.03, -.80):                                                # cover strips over the joints of the sheets, riveted
        q = [V(p) for p in ring(0, B, Z0, Z1, .24)]
        k = q.index(max(q, key=lambda p: (p.y, -p.z)))
        q = q[k:] + q[:k]
        q = [p for p in q if p.z > Z0 + .02]
        t.loft([[(x + d, p.y * (1 + k / B), p.z + k * (p.z > 2.6)) for p in q] for d, k in ((.030, .0), (.028, .007), (-.028, .007), (-.030, .0))], BOX, close=False, smooth=40)
        rivets(t, [((x + d, s * (B + .007), 1.40 + .11 * i), (0, s, 0)) for s in (-1, 1) for d in (-.016, .016) for i in range(11)] + [((x, -.75 + .15 * i, Z1 + .007), (0, 0, 1)) for i in range(11)], .009, BOX)
    for s in t.sides():
        t.tube([(-2.58, B + .002, 1.42), (-.02, B + .002, 1.42)], .006, BOX, 4)      # lower edge of the sheets
        rivets(t, [((-2.55 + .125 * i, B, 1.075), (0, 1, 0)) for i in range(21)], .009, BOX)
        t.tube([(-2.60, B + .010, 2.575), (.70, B + .010, 2.575)], .012, BOX, 5)
        for x, w in ((-.42, .40), (-2.28, .40)):              # dirty water under windows, strips and gutter
            t.decal("m_nass", (x, B, 1.80 if w < .5 else 1.47), (-1, 0, 0), UP, w, .30 if w < .5 else .22, lift=.005)
            t.decal("m_nass", (x, B, 2.47), (-1, 0, 0), UP, w + .1, .18, lift=.005)
        for x in (-2.05, -.60, -1.33):
            t.decal("m_dreck", (x, B, .86), (-1, 0, 0), UP, .7, .26, lift=.016) if abs(x - X[1]) > .5 else None
        t.decal("m_dreck", (-.55, B, 1.13), (-1, 0, 0), UP, 1.0, .24, lift=.004)
        t.decal("m_dreck", (-2.05, B, 1.13), (-1, 0, 0), UP, 1.0, .24, lift=.004)
        t.decal("m_dreck", (.60, W, .90), (-1, 0, 0), UP, .76, .24, lift=.020)
        t.decal("m_nass", (1.060, .40, 2.47), (0, 1, 0), UP, .78, .11, lift=.0025)      # rusty water from the rivets
        for x, w in ((-.42, .8), (-2.25, .7), (-1.3, 1.0)):                # lower edge of the sheets, knocked by kerbs and palm trunks
            t.decal("v_chips", (x, B, 1.045), (-1, 0, 0), UP, w, .09, lift=.0035)
        for x in (.0, -2.56):
            t.decal("v_chips", (x - .05, B, 1.75), (0, 0, -1 if x else 1), (1 if x < 0 else -1, 0, 0), 1.2, .07, lift=.003)
        t.decal("v_dust", (-.35, B, 1.60), (-1, 0, 0), UP, .60, .50, lift=.004), t.decal("v_dust", (-2.3, B, 1.58), (-1, 0, 0), UP, .60, .45, lift=.004)
        with t.on((1.063, .62, 2.50), (0, 1, 0), (-.05, 0, 1)):            # marker lamps on the nose
            t.turn([(.050, -.03), (.046, .012), (.038, .014)], BOX, 16, caps=False)
            t.turn([(.038, .010), (.030, .030), (0, .038)], LAMPO, 14, caps=False)
    with t.on((-.42, -B, 1.62), (1, 0, 0), UP):                            # right side: louvred vent and locker lid
        t.plate(rect(-.17, .17, -.12, .12, .03), .014, BOX, e=.006)
        for i in range(5 if t.lod == 0 else 0):
            t.grid(lambda u, v: (-.13 + .26 * u, -.09 + .036 * i + .026 * v, .014 + .018 * (1 - v) * (1 - abs(2 * u - 1) ** 6)), 5, 2, BOX, thick=.003, back=BLACKP)
    with t.on((-2.28, -B, 1.62), (1, 0, 0), UP):
        t.plate(rect(-.19, .19, -.15, .15, .04), .016, BOX, e=.007)
        for x in (-.11, .11):
            t.rod((x - .035, .152, .014), (x + .035, .152, .014), .011, STEEL, 7)
        t.box(-.03, .03, -.125, -.085, .016, .032, STEEL, e=.006)
    nose = lambda y, z: (1.063 if abs(y) < .8 else 1.03, y, z)      # noqa: E731
    rivets(t, [(nose(-.75 + .125 * i, 2.27), (1, 0, 0)) for i in range(13)] + [(nose(-.75 + .125 * i, 2.49), (1, 0, 0)) for i in range(13) if abs(abs(-.75 + .125 * i) - .62) > .07], .009, BOX)
    for x in (-2.60, .0):                                                  # frames round the ends of the box
        q = [(x, y, z) for y, z in rect(-B - .006, B + .006, Z0, Z1 + .006, (.03, .03, .245, .245), (4, 3, 1)[t.lod])]
        t.tube(q, .020, BOX, 6, closed=True)
    for s in t.sides():
        for z in (1.17, 1.30):
            t.tube([(-2.5, B, z), (-.10, B, z)], .013, BOX, 6)
        skirt(t, -2.60, .0, 1.03, .72, (X[1],), R, .58, B - .03, B, CAB)
        wheel_house(t, X[1], .59, R, .62, B - .01)
        with t.on((-.18, B, .76), (-1, 0, 0), UP):                         # locker under the floor
            t.plate(rect(0, .46, 0, .22, .03), .012, CAB, e=.006)
            t.box(.20, .26, .15, .19, .012, .026, STEEL, e=.004)
        t.decal("redcross", (-1.45, B, 2.02), (-1, 0, 0), UP, .92, lift=.006)
        for x in (-.42, -2.28):                                            # frosted windows with a sliding half
            with t.on((x, B, 2.10), (-1, 0, 0), UP):
                t.plate(rect(-.22, .22, -.19, .19, .07), .022, RUBBERB, e=.007, holes=[rect(-.185, .185, -.155, .155, .05)])
                t.plate(rect(-.185, .185, -.155, .155, .05), .006, PANE, e=0)
                t.box(-.008, .008, -.155, .155, .004, .014, STEEL, e=0)
        with t.on((-1.45, B, 1.295), (-1, 0, 0), UP):                      # board that can be read from afar
            t.plate(rect(-.85, .85, -.125, .125, .015), .022, RED, e=.005)
            t.decal("m_sanka", (0, 0, .022), (1, 0, 0), (0, 1, 0), 1.66, .242)
            rivets(t, [((x, y, .022), (0, 0, 1)) for x in (-.825, .825) for y in (-.10, .10)], .010, STEEL)
        rivets(t, [((-2.42 + .2 * i, B, 2.50), (0, 1, 0)) for i in range(13)], .012, BOX)
    # awning rolled up on the left with its poles
    for x in (-2.3, -.3):
        t.tube([(x, B - .02, 2.50), (x, B + .16, 2.50), (x, B + .16, 2.60)], .012, DARK, 6, bend=.03)
    roll(t, (-2.45, B + .085, 2.60), (-.15, B + .085, 2.60), .085, S("canvas", (.40, .36, .24), wear=0), n=5)
    # back: frame, left door open, right door closed, steps, lamps
    with t.on((-2.62, 0, 0), (0, -1, 0), UP):
        hole = rect(-.70, .70, Z0 + .03, 2.52, (.03, .03, .10, .10))
        t.plate(rect(-B, B, Z0, Z1, (.03, .03, .24, .24), 4), .04, BOX, e=.012, holes=[hole])

    def door(t, cross):
        t.plate(rect(.01, .69, .0, 1.47, .05), .045, BOX, e=.012, holes=[rect(.16, .54, .88, 1.28, .07)])
        t.plate(rect(.16, .54, .88, 1.28, .07), .006, GLASS if not cross else PANE, e=0, z=.018)
        t.plate(rect(.12, .58, .15, .72, .05), .008, BOX, e=.006, z=.045, back=False)
        for y in (.20, .74, 1.30):
            t.box(-.03, .14, y - .025, y + .025, .044, .056, STEEL, e=.004)
            t.rod((.0, y - .04, .05), (.0, y + .04, .05), .015, STEEL, 7)
        t.rod((.62, .30, .062), (.62, 1.18, .062), .010, STEEL, 6)
        t.box(.56, .68, .78, .82, .05, .08, STEEL, e=.006)
    with t.at(-2.66, -.70, Z0 + .04, flip=True):                           # right door, closed
        with t.on((0, 0, 0), (0, -1, 0), UP):
            door(t, True)
    with t.at(-2.68, .70, Z0 + .04, yaw=-112):                              # left door, swung out
        with t.on((0, 0, 0), (0, -1, 0), UP):
            door(t, False)
    room(t, [(-B + .04, Z0 + .03), (B - .04, Z0 + .03), (B - .04, 2.55), (B - .26, 2.72), (-B + .26, 2.72), (-B + .04, 2.55)], -2.62, -.02, WHITE, TREAD.but(col=(.34, .35, .31)))
    for z, c in ((1.38, CANVAS), (2.02, CANVASC.but(look=0, col=(.13, .14, .07)))):
        for y in (-.74, .74) if z < 2 else (-.74,):
            with t.at(-1.42, y, z):
                stretcher(t, c)
            for x in (-2.3, -.5):
                t.box(x - .02, x + .02, min(y, y / .74 * 1.03), max(y, y / .74 * 1.03), z - .06, z - .02, DARK, e=.004)
    with t.at(-.30, .62, Z0 + .03):                                        # tea kitchen
        t.box(-.24, .26, -.38, .38, 0, .80, MINT, e=.02)
        for y in (-.19, .19):
            t.box(-.255, -.238, y - .17, y + .17, .08, .72, MINT, e=.006)
            t.ball((-.265, y * .2, .44), .018, STEEL, 7)
        with t.at(0, -.12, .80):
            t.turn([(.08, 0), (.10, .03), (.10, .12), (.05, .18), (.02, .19), (0, .20)], STEEL, 14, caps=False)
            t.tube([(.0, -.09, .05), (.0, -.16, .08), (.0, -.19, .16)], .012, STEEL, 6)
            t.tube([(0, .09, .05), (0, .15, .09), (0, .09, .15)], .010, BLACKP, 6, bend=.03)
        for y in (.10, .20, .30):
            with t.at(-.08, y, .80):
                t.turn([(.028, 0), (.034, .07), (.029, .07), (.024, .01), (0, .01)], RED if y == .2 else WHITE, 9, caps=False)
    for x in (-2.28, -1.35):                                              # lamps under the roof, a blanket half off the lower stretcher
        t.box(x - .17, x + .17, -.09, .09, 2.685, 2.715, GREY, e=.008)
        t.box(x - .15, x + .15, -.07, .07, 2.60, 2.685, LAMP, e=.025)
    t.grid(lambda u, v: (-2.28 + .62 * u + .02 * math.sin(7 * v), .44 + .02 * math.sin(u * 15) * (1 - v) + .56 * max(0, v - .38), 1.13 + .30 * min(1, v / .38) + .012 * math.sin(u * 15 + 4 * v) - .02 * math.sin(4 * u) * (1 - v)), 16, 8, S("canvas", (.36, .05, .035), wear=0), smooth=80, thick=.006)
    for z, x0, x1 in ((.44, -2.98, -2.66), (.72, -2.86, -2.62)):
        t.box(x0, x1, -.55, .55, z - .03, z, TREAD, e=.008)
    for s in t.sides():
        t.prism([(-2.98, .41), (-2.94, .41), (-2.58, .90), (-2.64, .90)], .55, .575, DARK, e=.004)
        with t.on((-2.66, .88, 1.16), (0, -1, 0), UP):
            tail_lamp(t)
        t.box(-2.74, -2.60, .60, 1.06, .60, .72, CAB, e=.02)
    with t.on((-2.74, -.83, .66), (0, -1, 0), UP):
        t.decal("m_kz2", (0, 0, .002), (1, 0, 0), (0, 1, 0), .38, .095)
    # roof: ventilators, bell, blue lamp, cross for those who look down, stretcher on a rack
    for x in (-2.1, -.55):
        with t.at(x, -.52, Z1 - .01):
            t.turn([(.07, 0), (.07, .08), (.13, .085), (.12, .13), (.05, .17), (0, .175)], BOX, 16, caps=False)
    t.decal("redcross", (-1.415, .25, Z1), (0, -1, 0), (1, 0, 0), 1.0, lift=.006)
    with t.at(.62, 0, Z1 - .012):
        blue_lamp(t)
    with t.at(.60, .50, Z1 + .09):
        bell(t)
    with t.at(.55, -.55, Z1 - .01):
        with t.at(0, 0, .07):
            t.turn([(.0, -.22), (.022, -.21), (.022, .02), (.035, .07), (.078, .13), (.070, .125), (.02, .05), (0, .05)], STEEL, 14, axis="x", caps=False)
            t.box(-.12, .0, -.02, .02, -.08, -.015, DARK, e=.004)
    t.solid([(x, y, z) for x in (-2.62, .03) for y in (-B, B) for z in (.5, Z1)])
    t.solid([(x, y, z) for x in (.03, 1.05) for y in (-1.05, 1.05) for z in (.5, 2.75)])
    t.solid([(x, y, z) for x in (1.05, 2.55) for y in (-1.05, 1.05) for z in (.3, 1.45)])


# ------------------------------------------------------------------ airfield tug and baggage carts
def striped_roof(t, x0, x1, w, z, c, rise=.14, drop=.13, bows=3):
    """sun roof of striped cloth that sags between its bows, with a hemmed, scalloped edge in the same stripes"""
    n = 9 if t.lod < 2 else 1                                             # thinning would smear the stripes: one mixed colour far away
    at = lambda x: (x - x0) / (x1 - x0)      # noqa: E731
    sag = lambda x: .022 * math.sin(math.pi * ((at(x) * (bows - 1)) % 1)) ** 1.0 if 0 < at(x) < 1 else 0      # noqa: E731

    def top(x, y):
        q = y / w
        return z + rise * (1 - q * q) - sag(x) * (1 - .6 * q * q) - .006 * (1 - abs(math.sin(q * 9)))
    hem = lambda u: .55 + .45 * math.sin(math.pi * u) ** .6      # noqa: E731
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        st = S("canvas", c[i % 2].col if n > 1 else tuple((p + q) / 2 for p, q in zip(c[0].col, c[1].col)), wear=0)
        t.grid(lambda u, v: (a + (b - a) * u, -w + 2 * w * v, top(a + (b - a) * u, -w + 2 * w * v)), 2, 10, st, smooth=80, thick=.007)
        ph = t.rnd.uniform(0, 6)
        for s in t.sides():
            def val(u, v):
                x = b - (b - a) * u
                return (x, w + .005 + (1 - v) * (.016 + .014 * math.sin(7 * u + ph)), top(x, w) + .006 - drop * (1 - v) * hem(u))
            t.grid(val, 5, 1, st, thick=.005)
            if t.lod == 0:
                t.tube([val(k / 6, 0) for k in range(7)], .0055, c[(i + 1) % 2].but(sl="canvas", look=0, wear=0), 4)
    m = 6                                                                 # the ends: cloth hanging from the first and last bow
    for x, d, k in ((x0, -1, 0), (x1, 1, n - 1)):
        for i in range(m):
            a, b = -w + 2 * w * i / m, -w + 2 * w * (i + 1) / m
            st, st2 = (S("canvas", c[q % 2].col, wear=0) for q in (k + i, k + i + 1))

            def val(u, v):
                y = d * (a + (b - a) * u) if d > 0 else b - (b - a) * u
                return (x + d * (.006 + .018 * (1 - v)), y, top(x, y) + .004 - drop * .85 * (1 - v) * hem(u))
            t.grid(val, 5, 1, st, thick=.005)
            if t.lod == 0:
                t.tube([val(q / 6, 0) for q in range(7)], .0055, st2, 4)
    for k in range(bows if t.lod < 2 else 0):
        x = x0 + .012 + (x1 - x0 - .024) * k / (bows - 1)
        t.tube([(x, y, top(x, y) - .022) for y in [-w + 2 * w * i / 12 for i in range(13)]], .012, STEEL, 7)


@model(3.2)
def tow_tractor_b(t):
    """airfield tug with round nose and a striped sun roof; 3.0 x 1.75 x 2.1 m, apron, quay, hangar"""
    st = YELLOW
    # frame, weights, bumper
    t.box(-1.30, 1.28, -.38, .38, .33, .50, DARK, e=.02)
    def plan(y):                                                          # front of pressed sheet, round at the ends
        q = max(0, abs(y) - .46) / .26
        return 1.46 - .26 * (1 - math.sqrt(max(0, 1 - q * q)))
    sec = [(-.10, .700), (-.025, .702), (-.004, .700), (.0, .696), (.0, .52), (.010, .505), (.010, .300), (.0, .285), (-.02, .268), (-.10, .262)]
    Y = [-.72 + 1.44 * i / 36 for i in range(37)]
    Y = [math.copysign(.46 + .26 * math.sin((abs(y) - .46) / .26 * math.pi / 2), y) if abs(y) > .46 else y for y in Y]

    def front(u, v):                                                      # the lips go inwards, at the round ends as well
        y, (d, z) = Y[round(u * (len(Y) - 1))], sec[9 - round(v * 9)]
        n = math.copysign(max(0, abs(y) - .46) / .26, y)
        return (plan(y) + d * math.sqrt(max(0, 1 - n * n)), y + d * n, z)
    t.grid(front, 36, 9, st, smooth=32, thick=.010)
    for y in (-.47, .47):                                                  # straps over the joints of the front sheet
        t.box(1.452, 1.469, y - .024, y + .024, .512, .698, st.but(wear=1), e=.005)
        rivets(t, [((1.469, y + d, z), (1, 0, 0)) for d in (-.012, .012) for z in (.55, .605, .66)], .008, STEEL)
    for y in Y[3:-3:3]:
        rivets(t, [((plan(y) + .011, y, .318), (1, 0, 0))], .010, STEEL)
    t.decal("stripes", (1.462, 0, .600), (0, 1, 0), UP, .90, .125, lift=.006)
    t.tube([(plan(y) + .030, y, .40) for y in Y[4:-4]], .050, RUBBERB, 10)
    for y in (-.52, -.26, 0, .26, .52):
        with t.on((plan(y) + .078, y, .40), (0, 1, 0), UP):
            t.turn([(.022, -.01), (.022, .004), (.014, .006), (.014, .016), (0, .018)], STEEL, 10, caps=False)
    t.plate([(1.17, -.712)] + [(plan(y) - .004, y * .994) for y in Y] + [(1.17, .712)], .012, st, e=.003, z=.676)      # shelf behind the front, closes its round ends
    t.box(1.06, 1.36, -.50, .50, .645, .676, st, e=.008)
    for y in (-.47, -.30, .30, .47):
        with t.at(1.37, y, .702):
            t.turn([(.017, -.02), (.017, .002), (.010, .010), (0, .011)], STEEL, 8, caps=False)
    for y in (-.34, .34):
        t.box(1.10, 1.44, y - .03, y + .03, .30, .48, DARK, e=.008)
    t.rod((.95, -.50, .29), (.95, .50, .29), .045, DARK, 9)
    t.rod((-.72, -.60, .43), (-.72, .60, .43), .07, DARK, 10)
    for s in (1, -1):
        t.wheel(.95, s * .58, .29, .29, .17, WHITE.but(col=(.45, .43, .36)), side=s, tread="road", bolts=5)
        t.wheel(-.72, s * .70, .43, .43, .27, WHITE.but(col=(.45, .43, .36)), side=s, lugs=18, bolts=6)
    # bonnet with a round face
    rows = [(1.34, .22, .60, .96), (1.325, .30, .54, 1.03), (1.24, .375, .50, 1.09), (1.05, .41, .48, 1.125), (.60, .425, .48, 1.15), (.10, .44, .48, 1.17)]
    PW = 3.8
    t.loft([hood(t, *q, p=PW) for q in rows[::-1]], st, close=False, smooth=50)
    t.poly(hood(t, *rows[0], p=PW), st)
    at = lambda x: next([a[j] + (b[j] - a[j]) * (x - a[0]) / (b[0] - a[0]) for j in (1, 2, 3)] for a, b in zip(rows, rows[1:]) if x >= b[0] - 1e-6)      # noqa: E731
    for xa, xb in ((.115, .175), (.985, 1.03), (1.215, 1.24)):             # sheets of the bonnet: bands over the joints, rubbed bare at the edges
        band = lambda x, e: hood(t, x, at(x)[0] + e, at(x)[1] - e, at(x)[2] + e, p=PW)      # noqa: E731
        t.loft([band(xa, .0), band(xa + .003, .009), band(xb - .003, .009), band(xb, .0)], st, close=False, smooth=30, worn=.45)
    with t.on((1.345, 0, .785), (0, 1, 0), UP):
        o = rect(-.155, .155, -.15, .16, .10, 5)
        t.plate(inset(o, -.03), .022, STEEL, e=.008, holes=[o])
        t.plate(o, .004, BLACKP.but(shade=.4), e=0)
        for i in range(7 if t.lod == 0 else 4):
            z = -.11 + .23 * i / (6 if t.lod == 0 else 3)
            h = .145 if abs(z) < .07 else .115
            t.box(-h, h, z - .007, z + .007, .004, .018, STEEL, e=.003)
    t.tube([(x, 0, z1 + .004) for x, _, _, z1 in rows[2:]], .010, STEEL, 6)
    with t.at(1.0, 0, 1.13):
        t.turn([(.035, 0), (.035, .03), (.045, .035), (.045, .055), (.0, .065)], STEEL, 12, caps=False)
    for s in t.sides():
        def side(x, z, k=0.0):                                            # the skin of the bonnet
            i = next(j for j in range(len(rows) - 1) if rows[j + 1][0] <= x)
            q, p = rows[i], rows[i + 1]
            g = (x - q[0]) / (p[0] - q[0])
            w, lo, hi = (q[j] + (p[j] - q[j]) * g for j in (1, 2, 3))
            return V((x, w * max(0, 1 - abs(2 * (z - lo) / (hi - lo) - 1) ** PW) ** (1 / PW) + k, z))
        t.grid(lambda u, v: side(.965 - .735 * u, .645 + .27 * v, .010), 8, 3, st.but(wear=1), smooth=60, thick=.010)      # bolted plate with slots
        rivets(t, [(side(x, z, .010), (0, 1, 0)) for x in (.25, .42, .60, .78, .945) for z in (.663, .897)], .010, STEEL)
        for i in range(8):
            louvre(t, lambda x, z, k: side(x, z, .010 + k), .29 + i * .082, .352 + i * .082, .69, .87, st, .026)
        for x0, x1 in ((.98, .18), (1.21, 1.035)):                         # edge of the lid: rolled, dark joint below it
            X = [x0 + (x1 - x0) * i / 5 for i in range(6)]
            t.tube([side(x, .967, .001) for x in X], .007, st, 5)
            gap(t, [side(x, .954, .001) for x in X], .0045)
        for x in (.36, .84):                                               # catches
            with t.on(side(x, .96), (-1, 0, 0), UP):
                t.box(-.022, .022, -.045, -.018, 0, .020, STEEL, e=.004)
                t.tube([(-.013, -.03, .016), (-.013, .040, .020), (.013, .040, .020), (.013, -.03, .016)], .005, STEEL, 5)
                t.box(-.020, .020, .030, .048, 0, .018, STEEL, e=.004)
        t.decal("m_nass", tuple(side(.60, .600)), (-1, 0, 0), UP, .80, .10, bend=True)
        t.decal("m_scuff", tuple(side(1.10, .80)), (-1, 0, 0), UP, .20, .22, bend=True)
        with t.at(1.14, .485, 1.02, scale=.82):
            headlamp(t, .105, st, cage=False, post=0)
            t.tube([(-.03, -.11, -.13), (-.03, -.02, -.155), (-.03, .0, -.10)], .019, st, 9, bend=.03)      # arm on a plate at the bonnet
            t.turn([(.034, -.125), (.032, -.10), (.020, -.092)], STEEL, 12, caps=False)
            with t.on((-.03, -.108, -.13), (-1, 0, 0), UP):
                t.plate(rect(-.05, .05, -.035, .045, .015), .014, st, e=.004, z=-.006)
                for x in (-.034, .034):
                    with t.at(x, .005, .008):
                        t.turn([(.009, 0), (.008, .008)], STEEL, 6)
            t.tube([(-.10, -.01, -.02), (-.15, -.06, -.06), (-.16, -.13, -.09)], .006, RUBBERB, 5)
        with t.at(0, 0, .43 - .56):
            fender(t, -.72, .535, .42, .875, -4, 184, st.but(wear=.9), .045, .04)
            for y, k in ((.53, .5355), (.77, .521)):                       # pressed beads
                t.tube([(-.72 + k * math.cos(a), y, .56 + k * math.sin(a)) for a in [math.radians(g) for g in range(2, 180, 11)]], .007, st, 5)
        t.panel((-.19, .40, .36), (-1.25, .40, .36), (-1.25, .40, .62), (-.19, .40, .62), .02, st, e=.006)
        with t.at(.95, 0, .29 - .56):
            fender(t, 0, .345, .44, .68, 15, 165, st, .02, .02)
        t.box(-.20, .12, .40, .70, .32, .345, TREAD, e=.006)
        with t.on((-1.40, .58, .58), (0, -1, 0), UP):
            tail_lamp(t)
        t.box(-1.36, -1.30, .36, .70, .54, .62, DARK, e=.006)
        for x in (.06, -1.22):                                            # posts of the roof
            t.tube([(x, .46, .50), (x, .58, .80), (x, .60, 1.95)], .017, st, 8, bend=.10)
        rail(t, [(.05, .585, 1.02), (.0, .62, 1.05), (.0, .62, 1.38), (.05, .60, 1.42)], .011, STEEL)
    # dashboard, wheel, pedals, sprung seat
    with t.on((.005, 0, 0), (0, -1, 0), UP):                              # dashboard: sheet with a rolled edge and ribs, round above
        o = soften([(-.47, .48), (.47, .48), (.47, .98), (.36, 1.20), (-.36, 1.20), (-.47, .98)], (.02, .02, .16, .14, .14, .16), 5)
        t.plate(o, .030, st, e=.008, z=-.030)
        t.tube([(x, y, -.015) for x, y in o[6:]], .020, st, 8)
        t.plate(rect(-.24, .30, .93, 1.14, .05), .010, st.dark(.8), e=.004, back=False)
        for x in (-.40, .40):
            t.tube([(x, .55, .002), (x, .90, .002)], .012, st, 7)
        t.plate(rect(-.30, .30, .55, .82, .04), .008, st, e=.005, back=False)
        for x, y in ((-.27, .58), (.27, .58), (-.27, .79), (.27, .79), (-.22, .95), (.28, .95), (-.22, 1.12), (.28, 1.12)):
            with t.at(x, y, .008):
                t.turn([(.009, 0), (.007, .006)], STEEL, 6)
    for s in t.sides():                                                   # brackets from the wall to the frame and under the bonnet
        t.prism([(.03, .50), (.16, .50), (.16, .54), (.05, .80), (.03, .80)], .43, .445, st, e=.004)
    with t.on((-.006, 0, 1.06), (0, -1, 0), UP):
        t.decal("gauges", (.0, .02, .004), (1, 0, 0), (0, 1, 0), .40)
        t.decal("druecken", (-.28, -.16, .004), (1, 0, 0), (0, 1, 0), .24)
        with t.at(-.28, -.08, 0):
            t.turn([(.026, 0), (.026, .012), (.018, .028), (0, .032)], RED, 10, caps=False)
    with t.on((-.17, 0, 1.18), (0, 1, 0), (.50, 0, .86)):
        t.tube([(.19 * math.cos(a * .2618), .19 * math.sin(a * .2618), 0) for a in range(24)], .013, PLASTIC, 7, closed=True)
        for a in (.5, 2.64, 4.71):
            t.rod((0, 0, -.02), (.185 * math.cos(a), .185 * math.sin(a), 0), .007, STEEL, 5)
        t.rod((0, 0, -.40), (0, 0, -.01), .018, DARK, 8)
    t.box(-.62, .04, -.40, .40, .50, .525, TREAD, e=.005)
    for y in (-.16, .16):
        with t.at(-.06, y, .58, pitch=35):
            t.box(-.01, .01, -.04, .04, -.05, .06, RUBBERB, e=.004)
    with t.at(-.60, 0, .525):
        t.tube([(-.18, 0, .02), (.02, 0, .10), (.0, 0, .34)], .022, DARK, 7, bend=.08)
        for i in range(6 if t.lod == 0 else 0):
            t.tube([(.0 + .045 * math.cos(a), .045 * math.sin(a), .16 + .03 * (i + a / 6.283)) for a in [k * 1.047 for k in range(7)]], .007, STEEL, 4, caps=False)
        with t.at(0, 0, .38):
            lump(t, .20, .23, .045, LEATHER, 3, (20, 6), fn=lambda x, y, z: (x, y, z + .5 * y * y + .4 * x * x))
        with t.at(-.20, 0, .46, pitch=-12):
            lump(t, .035, .22, .13, LEATHER, 3, (16, 8), fn=lambda x, y, z: (x + .8 * y * y, y, z + .12))
    # rear deck with tool box, hitch, chocks, forgotten bucket
    t.box(-1.34, -.86, -.40, .40, .50, .70, st, e=.02)
    t.box(-1.30, -.95, -.34, .10, .70, .86, GREY, e=.02)
    t.box(-1.31, -.94, -.35, .11, .84, .875, GREY.dark(.8), e=.01)
    t.decal("s_24v", (-1.125, -.12, .876), (0, -1, 0), (1, 0, 0), .26)
    with t.at(-1.10, .26, .70):
        t.turn([(.085, 0), (.115, .22), (.122, .225), (.110, .22), (.082, .02), (0, .02)], STEEL, 16, caps=False)
        t.tube([(.0, -.115, .21), (.06, -.08, .27), (.085, 0, .29), (.06, .08, .27), (0, .115, .21)], .005, STEEL, 5)
        t.rod((.03, .01, .05), (.10, .06, .42), .010, WOOD, 6)
    for z in (.37, .47):
        t.box(-1.48, -1.30, -.08, .08, z - .013, z + .013, DARK, e=.008)
    t.rod((-1.42, 0, .33), (-1.42, 0, .56), .018, RED, 8)
    t.ball((-1.42, 0, .575), .028, RED, 8)
    with t.on((.18, -.405, .60), (1, 0, 0), UP):                          # exhaust: flange at the bonnet, pipe, silencer upright
        t.plate(rect(-.05, .05, -.05, .05, .015), .016, HOT, e=.004)
        for x in (-.035, .035):
            with t.at(x, 0, .016):
                t.turn([(.010, 0), (.009, .009)], STEEL, 6)
    t.decal("grime", (.30, -.44, .76), (1, 0, 0), UP, .46, .34, bend=True)
    t.decal("grime", (.26, -.43, 1.02), (1, 0, 0), UP, .36, .26, bend=True)
    exhaust(t, [(.18, -.38, .60), (.18, -.535, .60), (.18, -.535, 1.56)], .026)
    with t.at(.18, -.535, 0):
        t.turn([(.027, .74), (.036, .755), (.056, .775), (.058, .80), (.058, 1.20), (.056, 1.225), (.036, 1.245), (.027, 1.26)], HOT, 20, caps=False)
        for z in (.83, 1.17):                                             # clamps
            t.turn([(.059, z - .013), (.063, z - .012), (.063, z + .012), (.059, z + .013)], STEEL, 20, caps=False)
            t.box(-.016, .016, -.085, -.055, z - .012, z + .012, STEEL, e=.003)
        t.tube([(.0, .05, .83), (.0, .12, .84)], .011, STEEL, 6)
        t.turn([(.029, 1.27), (.034, 1.28), (.034, 1.305), (.029, 1.315)], STEEL, 14, caps=False)
        t.grid(lambda u, v: (.074 * math.cos(math.radians(-150 + 120 * u)), .074 * math.sin(math.radians(-150 + 120 * u)), .85 + .29 * v), 7, 1, STEEL, thick=.003)      # heat shield
        with t.at(-.030, 0, 1.565, pitch=-38):
            t.box(-.012, .0, -.012, .012, -.02, .008, STEEL, e=.002)
            with t.at(.034, 0, 0):
                t.turn([(0, 0), (.034, 0), (.034, .006), (0, .010)], STEEL, 16, caps=False)
    # sun roof with beacon and sign
    for s in t.sides():
        t.rod((.10, .60, 1.95), (-1.30, .60, 1.95), .015, st, 7)
    striped_roof(t, -1.42, .28, .70, 1.96, (RED, WHITE))
    with t.at(-.15, 0, 2.085):
        t.turn([(.07, 0), (.07, .03), (.058, .035), (.058, .11), (.04, .145), (0, .15)], LAMPO, 16, caps=False, sts=[DARK, DARK, LAMPO, LAMPO, LAMPO])
    with t.on((-1.445, 0, 1.78), (0, 1, 0), UP):                          # sign: folded sheet, open to the front
        t.plate(rect(-.50, .50, -.12, .12, .015), .012, YELLOW, e=.003, z=-.030)
        for y in (-.113, .113):
            t.box(-.495, .495, y - .006, y + .006, -.02, .012, YELLOW, e=.002)
        for x in (-.40, 0, .40):
            t.box(x - .012, x + .012, -.11, .11, -.018, -.004, STEEL, e=.003)
    t.decal("folgen", (-1.475, 0, 1.78), (0, -1, 0), UP, .96, .20)
    for y in (-.40, .40):
        t.rod((-1.43, y, 1.90), (-1.42, y, 1.97), .008, STEEL, 5)
    t.solid([(x, y, z) for x in (-1.36, 1.5) for y in (-.86, .86) for z in (.2, .95)])
    t.solid([(x, y, z) for x in (-1.45, .3) for y in (-.72, .72) for z in (1.9, 2.1)])


def skis(t, c=RED):
    """a pair with poles, tied together, 1.9 m along x; what for, nobody knows"""
    for y, z in ((-.05, 0), (.05, .01)):
        t.grid(lambda u, v: (-.95 + 1.9 * u, y - .040 + .080 * v, z + .9 * max(0, u - .90) ** 1.5 * 3.2), 16, 1, S("plastic", c.col, wear=0), thick=.014)
        t.box(-.14, .10, y - .035, y + .035, z + .001, z + .03, DARK, e=.006)
    for y in (-.13, .13):
        t.rod((-.60, y, .03), (.55, y * .6, .03), .007, STEEL, 5)
    for x in (-.55, .45):
        t.box(x - .02, x + .02, -.11, .11, -.018, .030, LEATHER, e=.006)


def cart(t):
    """frame, steering axle, wheels, drawbar, floor of planks at z = 0.52"""
    for s in t.sides():
        t.box(-1.38, 1.38, .60, .70, .40, .50, GREY, e=.010)
        for x in (-.92, .92):
            t.box(x - .05, x + .05, .44, .48, .18, .36, DARK, e=.006)
    for x in (-1.38, -.5, .5, 1.30):
        t.box(x, x + .08, -.60, .60, .41, .49, GREY, e=.008)
    with t.at(.92, 0, .36, yaw=14):
        t.turn([(.26, 0), (.26, .025), (.24, .030), (.24, .05)], DARK, 22)
        t.rod((0, -.50, -.15), (0, .50, -.15), .028, DARK, 8)
        t.box(-.06, .06, -.42, .42, -.18, .0, DARK, e=.01)
        for s in (1, -1):
            t.wheel(0, s * .55, -.15, .21, .12, YELLOW, side=s, tread="road", bolts=5)
        for s in t.sides():
            t.rod((.04, .22, -.13), (.72, .03, -.18), .020, DARK, 7)
        t.rod((.70, 0, -.18), (1.25, 0, -.27), .024, DARK, 8)
        with t.at(1.31, 0, -.28):
            t.tube([(.06 * math.cos(a), .06 * math.sin(a), 0) for a in [k * .5236 for k in range(12)]], .016, STEEL, 7, closed=True)
    t.rod((-.92, -.50, .21), (-.92, .50, .21), .028, DARK, 8)
    for s in (1, -1):
        t.wheel(-.92, s * .55, .21, .21, .12, YELLOW, side=s, tread="road", bolts=5)
    for i in range(9):
        y = -.70 + i * .1565
        t.box(-1.40, 1.40, y, y + .148, .50, .525 + t.rnd.uniform(0, .005), WOOD, e=.005)
    for s in t.sides():
        t.box(-1.42, 1.42, .705, .725, .42, .535, YELLOW, e=.006)
        t.decal("m_gepaeck", (.0, .725, .478), (-1, 0, 0), UP, .34, .10)
        for x in (-1.2, 1.2):
            with t.on((x, .727, .48), (-1, 0, 0), UP):
                t.turn([(.032, 0), (.028, .008), (0, .010)], LAMPO, 10, caps=False)


def duck_box(t):
    """open wooden box full of bath ducks"""
    for a, b, c, d in ((-.36, .36, -.28, -.26), (-.36, .36, .26, .28), (-.36, -.34, -.26, .26), (.34, .36, -.26, .26)):
        for z in (0, .125, .25):
            t.box(a, b, c, d, z + .004, z + .118, WOOD, e=.004)
    for x in (-.325, .325):
        for y in (-.245, .245):
            t.box(x - .015, x + .015, y - .015, y + .015, 0, .37, WOOD, e=0)
    t.box(-.34, .34, -.26, .26, .0, .16, DUCK.dark(.4), e=0)
    t.decal("enten", (0, .28, .19), (-1, 0, 0), UP, .58)
    t.decal("enten", (0, -.28, .19), (1, 0, 0), UP, .58)
    for x, y, z, yaw in ((-.20, -.10, .17, 20), (.03, .12, .16, 140), (.20, -.10, .18, -50), (-.02, -.12, .28, 75), (-.17, .13, .20, 200)):
        with t.at(x, y, z, yaw=yaw, roll=(yaw % 23) - 11):
            duck(t, .27)


@model(3.9)
def baggage_cart(t):
    """open baggage cart with end racks, loaded with suitcases, palm, gramophone and ducks; 3.9 x 1.5 m, goes behind tow_tractor_b"""
    cart(t)
    for x, d in ((-1.34, -1), (1.34, 1)):                                  # end racks of bent pipe
        t.tube([(x, -.64, .46), (x, -.64, 1.30), (x, .64, 1.30), (x, .64, .46)], .020, YELLOW, 8, bend=.16)
        for z in (.78, 1.04):
            t.rod((x, -.64, z), (x, .64, z), .014, YELLOW, 7)
        for y in (-.22, .22):
            t.rod((x, y, .50), (x, y, 1.30), .012, YELLOW, 6)
    Z = .53
    with t.at(-1.02, .32, Z, yaw=88):
        suitcase(t, .70, .48, .24, CASES[3])
    with t.at(-1.00, .30, Z + .25, yaw=97):
        suitcase(t, .62, .44, .20, CASES[0])
    with t.at(-1.02, .32, Z + .46, yaw=80):
        suitcase(t, .50, .36, .16, CASES[2])
    with t.at(-1.00, .30, Z + .63, yaw=20):
        hatbox(t)
    with t.at(-1.02, -.36, Z, yaw=91):
        suitcase(t, .66, .46, .22, CASES[5])
    with t.at(-1.02, -.36, Z + .23, yaw=40):
        gramophone(t)
    with t.at(-.20, -.39, Z, yaw=2):
        duck_box(t)
    with t.at(.22, .38, Z, yaw=-3):
        cello(t)
    with t.at(.62, -.40, Z, yaw=-5):
        suitcase(t, .64, .46, .21, CASES[4])
    with t.at(.64, -.40, Z + .22, yaw=6):
        suitcase(t, .56, .40, .18, CASES[1])
    with t.at(1.10, -.36, Z, yaw=170):
        potted_palm(t, 1.0)
    with t.at(.10, .36, Z + .33, yaw=4):
        skis(t)
    with t.at(1.12, .42, Z + .01, yaw=75):
        birdcage(t)
    for x in (-.20, .12):                                                 # rope over cello and skis
        t.tube([(x, .735, .47), (x, .72, .55), (x, .64, .82), (x, .58, .862), (x, .38, .885), (x, .18, .862), (x, .12, .80), (x, .09, .55)], .009, ROPE, 5)
    t.solid([(x, y, z) for x in (-1.42, 1.42) for y in (-.73, .73) for z in (.1, 1.25)])
    t.solid([(x, y, z) for x in (1.42, 2.2) for y in (-.1, .1) for z in (.05, .2)])


def curtain(t, x, d, y, z0, z1, st):
    """cloth on rings, from x towards d, gathered and tied to the post at 45 % of its height"""
    r = t.rnd
    p = [r.uniform(0, 6) for _ in range(4)]

    def skin(u, v):
        tie = math.exp(-((v - .45) / (.10 if v < .45 else .17)) ** 2)
        w = (.40 if v > .45 else .29) * (1 - .78 * tie)                   # wide at the rail, a bundle at the tie, looser below
        q = u + .035 * math.sin(2 * math.pi * u + p[0] + 2 * v) + .02 * math.sin(5 * u + p[1])
        a = 2 * math.pi * 5.5 * q
        deep = (.030 * (1 - .45 * tie) + .012 * max(0, .4 - v)) * (.65 + .35 * math.sin(3.1 * u + p[2]))
        return (x + d * (.03 + w * q + .012 * math.sin(9 * v + p[3]) * (1 - v)), y + deep * math.sin(a + .5 * math.sin(4 * v + p[1])) + .012 * tie,
                z0 + (z1 - z0) * v + (1 - v) ** 8 * (.022 * math.sin(3 * u + p[2]) + .008 * math.sin(a)) - .020 * v ** 12 * (1 - math.cos(2 * a)) * .5)
    t.grid((lambda u, v: skin(1 - u, v)) if d > 0 else skin, 32, 8, st, smooth=80, thick=.004)
    zt = z0 + (z1 - z0) * .45
    c = V((x + d * (.03 + .40 * .22 * .5), y + .012, zt))
    for dz in (-.008, .008):
        t.tube([c + V((.058 * math.cos(a * .5236), .034 * math.sin(a * .5236), dz - .010 * math.cos(a * .5236))) for a in range(12)], .0075, ROPE, 5, closed=True)
    t.tube([c + V((0, .040, 0)), c + V((.01, .052, -.06)), c + V((.006, .046, -.10))], .006, ROPE, 5)
    with t.at(*(c + V((.006, .046, -.17)))):
        t.turn([(.020, 0), (.017, .045), (.008, .062), (.012, .070), (0, .078)], ROPE, 10)
    if t.lod == 0:
        for i in range(7):
            p_ = V((x + d * (.04 + .385 * i / 6), y, z1 + .022))
            t.tube([p_ + V((0, .019 * math.cos(a * 1.0472), .019 * math.sin(a * 1.0472))) for a in range(6)], .0035, BRASS, 3, closed=True)


@model(3.9)
def baggage_cart_b(t):
    """baggage cart with a striped roof and curtains, loaded with suitcases, flamingo and cello; 3.9 x 1.5 x 2.1 m, goes behind tow_tractor_b"""
    cart(t)
    for s in t.sides():
        for x in (-1.34, 1.34):
            t.rod((x, .66, .46), (x, .66, 1.94), .018, YELLOW, 8)
        t.rod((-1.34, .66, 1.94), (1.34, .66, 1.94), .015, YELLOW, 7)
        t.rod((-1.34, .66, .82), (1.34, .66, .82), .010, YELLOW, 6)
        t.rod((-1.34, .70, 1.872), (1.34, .70, 1.872), .009, BRASS, 8)     # rail of the curtains on hooks
        for x in (-1.30, -.45, .45, 1.30):
            t.tube([(x, .66, 1.93), (x, .70, 1.925), (x, .70, 1.88)], .006, STEEL, 5, bend=.015)
        for x, d in ((-1.33, 1), (1.33, -1)):
            curtain(t, x, d, .70, .60, 1.86, S("canvas", (.52, .43, .24), wear=0))
    for x in (-1.34, 1.34):
        t.rod((x, -.66, .82), (x, .66, .82), .012, YELLOW, 7)
        t.rod((x, -.66, 1.10), (x, .66, 1.10), .012, YELLOW, 7)
    striped_roof(t, -1.46, 1.46, .74, 1.95, (S("canvas", (.07, .19, .24), wear=0), WHITE), bows=4)
    Z = .53
    with t.at(-.95, .28, Z, yaw=88):
        suitcase(t, .70, .48, .24, CASES[3])
    with t.at(-.95, .28, Z + .25, yaw=97):
        suitcase(t, .62, .44, .20, CASES[0])
    with t.at(-.97, -.36, Z, yaw=86):
        suitcase(t, .66, .46, .22, CASES[4])
    with t.at(-.95, -.36, Z + .23, yaw=95):
        suitcase(t, .56, .40, .18, CASES[2])
    with t.at(-.95, -.34, Z + .42, yaw=20):
        hatbox(t)
    with t.at(.02, .30, Z, yaw=0):
        cello(t)
    with t.at(.10, -.28, Z, yaw=-20):
        flamingo(t)
    with t.at(1.05, .30, Z, yaw=190):
        potted_palm(t, .85)
    with t.at(1.02, -.38, Z, yaw=90):
        suitcase(t, .60, .46, .21, CASES[5])
    with t.at(1.02, -.38, Z + .22, yaw=60):
        gramophone(t)
    t.solid([(x, y, z) for x in (-1.42, 1.42) for y in (-.73, .73) for z in (.1, 2.05)])
    t.solid([(x, y, z) for x in (1.42, 2.2) for y in (-.1, .1) for z in (.05, .2)])
