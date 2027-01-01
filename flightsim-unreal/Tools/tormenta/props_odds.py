"""Everyday things and ground furniture of the camp: paths, building site corners, supply points and what people do after work."""
import contextlib
import functools
import math

import textures as TX
from kit import (BLACKP, BLOCK, BURLAP, CANVAS, CORR, CORRG, DARK, EARTH, GREY, LAMP, OLIVE, PLY, RED, RUBBER, RUST, S, STEEL, V, WHITE, WOODP, YELLOW, area2, inset, model, rect, soften)



class Bare(S):
    """wood, which takes no paint colour: dark() works through the shade instead"""
    def but(self, **k):
        s = Bare(self.sl, self.col, self.look, self.scale, self.wear, self.shade)
        s.__dict__.update(k)
        return s

    def dark(self, f=.7):
        return self.but(shade=max(.05, min(1, ((.42 + .58 * self.shade) * f - .42) / .58)))


WOOD = Bare("wood", wear=0, shade=.9)
ROPE = S("burlap", (.50, .40, .24), wear=0)
CONC = S("concrete", (.43, .41, .365), wear=0)                 # greyer than kit.CONC, so that it stands out from the sand
LIME = S("plaster", (.74, .72, .66), wear=0)                   # whitewashed stones
STONE = S("concrete", (.50, .46, .39), scale=.5, wear=0)
SANDY = EARTH
SOIL = S("plaster", (.085, .050, .028), scale=.35, wear=0)
LEAF = S("plastic", (.115, .200, .035), wear=0)
DRY = S("plastic", (.34, .29, .11), wear=0)
GALV = S("steel", (.52, .54, .54), wear=0)
SHEET = S("canvas", (.60, .58, .52), wear=0)
KHAKI = S("canvas", (.215, .200, .095), wear=0)
SKIN = S("plastic", (.58, .29, .17), wear=0)
WATER = S("plastic", (.035, .13, .13), 3, wear=0)            # dark and shiny, mirrors the sky
LEATHER = S("plastic", (.10, .052, .028), wear=0)
OLDWOOD = WOOD.dark(.72)


def prop(size, **k):
    """model written with its width along x and its front towards -y; it is turned so that the front faces +X"""
    def deco(f):
        @functools.wraps(f)
        def g(t):
            with t.at(yaw=90):
                f(t)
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


def beam(t, a, b, w, h, st, up=(0, 0, 1), e=.006):
    """squared bar from a to b, w wide and h high"""
    a, b = V(a), V(b)
    x, up = b - a, V(up)
    if up.cross(x).length < .05 * x.length:
        up = V((0, 1, 0))
    with t.on(a, x, up.cross(x)):
        t.box(0, x.length, -w / 2, w / 2, -h / 2, h / 2, st, e=e)


def log(t, a, b, r, st=WOOD, n=8, r2=None):
    """round timber with the grain along it, sawn flat at the ends"""
    a, b, r2 = V(a), V(b), r if r2 is None else r2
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
        t.poly(A[::-1], st.dark(.8))
        t.poly(B, st.dark(1.05))


def hang(a, b, sag, n=8):
    """points of a rope or cable from a to b"""
    a, b = V(a), V(b)
    return [a.lerp(b, i / n) - V((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]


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


def rock(t, x, y, z, r, st, squash=.75, n=7):
    """rounded stone, no two alike"""
    R = t.rnd
    n = n if t.lod < 2 else 5
    K = [R.uniform(.82, 1.15) for _ in range(n)]
    a0 = R.uniform(0, 6)
    rings = []
    for lat, q in ((-50, .70), (0, 1.0), (38, .84), (68, .46)) if n > 6 else ((-20, .92), (22, .97), (62, .55)):
        rings.append([(x + r * q * K[j] * math.cos(a0 + j * 6.283 / n), y + r * q * K[(j + 2) % n] * math.sin(a0 + j * 6.283 / n), z + r * squash * math.sin(math.radians(lat)) * R.uniform(.92, 1.08)) for j in range(n)])
    g = R.uniform(.85, 1.1)
    t.loft(rings, st.but(col=tuple(c * g for c in st.col)), smooth=75, caps=(False, True))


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
    """grass or leaves, bent outwards, visible from both sides; not in LOD 2"""
    if t.lod == 2:
        return
    with whole(t):
        for i in range(n + 5 if t.lod == 0 and n > 1 else max(3, n // 2)):
            a = i * 2.4 + t.rnd.uniform(-.4, .4)
            H, L = h * 1.25 * t.rnd.uniform(.7, 1.15), h * lean * t.rnd.uniform(.5, 1)
            c, s = math.cos(a), math.sin(a)
            p = [(x + c * .012, y + s * .012, z), (x + c * L * .4, y + s * L * .4, z + H * .7), (x + c * L, y + s * L, z + H)]
            g = st.dark(t.rnd.uniform(.75, 1.15))
            A, B = [[(q[0] + k * s * ww, q[1] - k * c * ww, q[2]) for q, ww in zip(p, (w, w * .9, .001))] for k in (1, -1)]
            for f in ([A[0], B[0], B[1], A[1]], [A[1], B[1], p[2]]):
                t.poly(f, g, smooth=60)
                t.poly(f[::-1], g, smooth=60)


def flower(t, x, y, z, h, st, r=.045, leaf=True):
    """stem, a leaf and a blossom; not in LOD 2"""
    if t.lod == 2:
        return
    dx, dy = t.rnd.uniform(-.03, .03), t.rnd.uniform(-.03, .03)
    t.rod((x, y, z), (x + dx, y + dy, z + h), .005, LEAF, 4, caps=False)
    if leaf and t.lod == 0:
        tuft(t, x, y, z, 1, h * .75, LEAF, .016, .9)
    with t.at(x + dx, y + dy, z + h, pitch=t.rnd.uniform(-25, 25), roll=t.rnd.uniform(-5, 30)):
        k = 5
        P = [(r * (1 if j % 2 else .45) * math.cos(j * math.pi / k), r * (1 if j % 2 else .45) * math.sin(j * math.pi / k), .012 if j % 2 else 0) for j in range(2 * k)]
        for j in range(2 * k):
            a, b = P[j], P[(j + 1) % (2 * k)]
            t.poly([(0, 0, .004), a, b], st, smooth=0)
            t.poly([b, a, (0, 0, -.006)], st.dark(.7), smooth=0)
        t.turn([(r * .32, .002), (r * .2, .012), (0, .015)], S("plastic", (.55, .33, .03), wear=0), 5, caps=False)


def bush(t, x, y, z, r=.17, h=.34):
    """plants in LOD 2"""
    with t.at(x, y, z), whole(t):
        t.turn([(r * .8, 0), (r, h * .45), (0, h)], LEAF.dark(.55), 7, caps=False)


def pail(t, x, y, z, st=GALV, r=.14, h=.26, fill=None, yaw=0, pitch=0, roll=0, n=12, handle=True):
    """bucket, hollow, with its bail lying on one side"""
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll), whole(t):
        b = r * .74
        if t.lod == 2:
            t.turn([(b, 0), (r, h), (b, h * .8)], st, 14, caps=True)
            return
        t.turn([(0, .008), (b - .004, 0), (b, .006), (r, h - .008), (r + .009, h), (r - .006, h), (b - .012, .018), (0, .018)], st, n, caps=False)
        if fill:
            t.turn([(r - .012, h * .80), (r * .4, h * .84), (0, h * .86)], fill, n, caps=False)
        if handle:
            a = [math.radians(180 * i / 6) for i in range(7)]
            t.tube([((r + .004) * math.cos(q), -.8 * r * math.sin(q), h - .03 + r * .35 * math.sin(q)) for q in a], .004, STEEL, 4)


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
    lod, keep = t.lod, t.keep
    t.lod, t.keep = max(1, lod), keep or lod == 0
    t.bag(x, y, z, yaw=yaw, L=L, W=W, H=H, st=st, sag=sag)
    t.lod, t.keep = lod, keep


def helmet(t, x, y, z, st=OLIVE, k=1.0, yaw=0, pitch=0, roll=0, n=13):
    """steel helmet, hollow; roll=180 puts it upside down"""
    with t.at(x, y, z, yaw=yaw, pitch=pitch, roll=roll, scale=(1.12 * k, k, k)):
        if t.lod == 2:
            t.turn([(0, .150), (.15, -.012), (.150, -.004), (.115, .11), (0, .165)], st, 14, caps=False)
            return
        t.turn([(0, .150), (.095, .115), (.128, .0), (.158, -.012), (.160, -.004), (.137, .016), (.130, .070), (.108, .122), (.060, .155), (0, .165)], st, n, caps=False)


def gull(t, x, y, z, yaw=0, peck=0, k=1.0):
    """standing gull; peck = degrees the body leans forward"""
    white, wing, beak = S("plastic", (.66, .66, .63), wear=0), S("plastic", (.19, .21, .23), wear=0), S("plastic", (.70, .30, .03), wear=0)
    with t.at(x, y, z, yaw=yaw, scale=k), whole(t):
        if t.lod == 2:
            t.rod((-.33, 0, .17), (.05, 0, .19), .02, wing, 12, r2=.085)
            t.rod((.05, 0, .19), (.20, 0, .34), .085, white, 12, r2=.03)
            t.rod((0, 0, 0), (0, 0, .15), .012, beak, 4, caps=False)
            return
        for s in (-1, 1):
            t.rod((0, s * .035, .0), (-.01, s * .035, .13), .006, beak, 4, caps=False)
            t.box(-.012, .05, s * .035 - .022, s * .035 + .022, 0, .006, beak, e=0)
        with t.at(0, 0, .18, pitch=peck):
            def ring(px, r, dz, w=1.0):
                return [(px, r * w * math.cos(a), dz + r * math.sin(a)) for a in [j * math.pi / 4 for j in range(8)]]
            t.loft([ring(-.27, .012, .03, 2.6), ring(-.17, .045, .02, 1.3), ring(-.04, .082, .0), ring(.08, .072, .02), ring(.13, .045, .075), ring(.155, .042, .115), ring(.19, .043, .14), ring(.225, .022, .137)], white, smooth=80)
            t.loft([ring(.222, .016, .134), ring(.285, .010, .128), ring(.30, .004, .110)], beak, smooth=60)
            for s in t.sides():
                t.loft([[(px, .066 * w + (.012 if q else 0), dz + (.055 if j < 2 else -.045) * h * (1 if j in (0, 1) else 1)) for j, q in ((0, 0), (1, 1), (2, 1), (3, 0))][::-1] for px, w, dz, h in ((-.33, .25, .035, .18), (-.20, .8, .03, .7), (-.04, 1.18, .015, 1), (.07, 1.02, .02, .55))], wing, smooth=70)
                t.ball((.205, .036, .150), .008, BLACKP, 5)


def shovel(t, H=1.30, st=STEEL):
    """spade standing on its blade along z, blade towards -y"""
    with whole(t):
        t.grid(lambda u, v: ((u - .5) * .23 * min(1, .25 + 1.5 * (v ** .6)), -.030 * (1 - (2 * u - 1) ** 2) - .02 * (1 - v), .30 * v), 4, 4, st, thick=.005)
        log(t, (0, .0, .22), (0, .03, H - .12), .016, WOOD, 6)
        t.tube([(0, .03, H - .13), (-.055, .03, H - .06), (-.055, .03, H)], .010, WOOD, 5)
        t.tube([(0, .03, H - .13), (.055, .03, H - .06), (.055, .03, H)], .010, WOOD, 5)
        t.rod((-.07, .03, H), (.07, .03, H), .014, WOOD, 6)


def bottle(t, x, y, z, st=S("plastic", (.05, .10, .03), wear=0)):
    with t.at(x, y, z):
        t.turn([(.032, 0), (.034, .01), (.034, .15), (.014, .20), (.013, .25)], st, 8)


# ------------------------------------------------------------------ ground
def clip(poly, a, b, c):
    """part of a polygon where a x + b y <= c"""
    out = []
    for i, p in enumerate(poly):
        q = poly[i - 1]
        dp, dq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if (dp < 0) != (dq < 0):
            f = dq / (dq - dp)
            out.append((q[0] + (p[0] - q[0]) * f, q[1] + (p[1] - q[1]) * f))
        if dp < 0:
            out.append(p)
    return out


def slab(t, pts, z, tilt=1.2, st=CONC, th=.11):
    """one slab of a path, a little sunk and tilted, top about z"""
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    R = t.rnd
    if t.lod == 2:
        t.poly([(*q, z - .02) for q in (pts if area2(pts) > 0 else pts[::-1])], st.dark(.7))
        return
    g = R.uniform(.50, .88)                                             # dust makes them lighter again
    with t.at(cx, cy, z - th, yaw=R.uniform(-.8, .8), pitch=R.uniform(-tilt, tilt), roll=R.uniform(-tilt, tilt)):
        o = [(p[0] - cx, p[1] - cy) for p in pts]
        if area2(o) < 0:
            o.reverse()
        t.plate(inset(soften(o, .03, 1 if t.lod else 2), .008), th, st.but(col=(st.col[0] * g, st.col[1] * g, st.col[2] * g * R.uniform(.95, 1.02))), e=.012, back=False)


@model(4.2)
def slab_path(t):
    """4 m of crazy paving from broken slabs, 1.5 m wide, along X; pieces continue each other"""
    R = t.rnd
    P = []
    for i in range(7):
        for j in range(3):
            P.append((-2 + (i + .5) * 4 / 7 + R.uniform(-.16, .16), -.75 + (j + .5) * .5 + R.uniform(-.13, .13)))
    wob = lambda s, x: .70 + .05 * math.sin(x * 4.2 + s) + .03 * math.sin(x * 9 + s)      # noqa: E731
    for i, p in enumerate(P):
        o = [(-2, -.8), (2, -.8), (2, .8), (-2, .8)]
        for k, q in enumerate(P):
            if k != i:
                a, b = q[0] - p[0], q[1] - p[1]
                o = clip(o, a, b, a * (p[0] + q[0]) / 2 + b * (p[1] + q[1]) / 2 - .012 * math.hypot(a, b))
        o = clip(clip(o, 0, 1, wob(0, p[0])), 0, -1, wob(2, p[0]))
        slab(t, o, .045 + R.uniform(-.012, .014), 1.6, CONC if i % 4 else STONE)
    for k in range(9):
        x = -1.8 + k * .44
        tuft(t, x, (.76 if k % 2 else -.78) + R.uniform(-.03, .03), 0, 6, .11, LEAF if k % 3 else DRY)
    for x, y in ((-1.45, .1), (-.3, -.2), (.55, .22), (1.4, -.1)):
        tuft(t, x, y, 0, 5, .07)
    t.solid([(a, b, c) for a in (-2, 2) for b in (-.75, .75) for c in (-.05, .05)])


@model(4.2)
def duckboards(t):
    """4 m of duckboards, 1.1 m wide, along X; pieces continue each other. One slat is broken, one replaced by a road sign"""
    R = t.rnd
    for k, (x0, dy, yw) in enumerate(((-2.0, .015, .5), (.0, -.02, -.6))):
        with t.at(x0, dy, 0, yaw=yw):
            for y in (-.36, .36):
                t.box(.01, 1.99, y - .035, y + .035, -.03, .065, OLDWOOD, e=.006, skip="b")
            n = 13
            for i in range(n):
                x = .012 + i * 1.985 / n
                w = R.uniform(.118, .132)
                if k == 0 and i == 8:                              # broken slat, its halves hang into the gap
                    for s in (-1, 1):
                        with t.at(x, s * .36, .088, roll=s * 7):
                            t.prism([(0, -.011), (w, -.011), (w, .011), (0, .011)], min(s * .19, -s * .29), max(s * .19, -s * .29), WOOD, e=.003)
                    continue
                if k == 1 and i == 5:
                    t.box(x - .01, x + w, -.60, .54, .067, .079, WHITE, e=.003)
                    t.decal("stripes_rw", (x + w / 2 - .005, -.03, .079), (0, 1, 0), (-1, 0, 0), 1.10, w - .01)
                    continue
                g = R.uniform(.72, 1.08)
                with t.at(x, 0, .067, yaw=R.uniform(-1.2, 1.2), roll=R.uniform(-.5, .5)):
                    t.box(0, w, -.55 + R.uniform(-.02, .02), .55 + R.uniform(-.02, .02), 0, .026, WOOD.dark(g), e=.004)
                if t.lod == 0:
                    for y in (-.36, .36):
                        with t.at(x + w / 2, y, .093):
                            t.bolts([(0, 0)], .007, DARK, 5, .004)
    for p in ((-1.5, .58), (-.4, -.6), (.9, .60), (1.7, -.62)):
        tuft(t, p[0], p[1], 0, 6, .15, DRY)
    t.solid([(a, b, c) for a in (-2, 2) for b in (-.55, .55) for c in (-.05, .093)])


@model(4.2)
def duckboards_b(t):
    """4 m of raised plank walk, 1.0 m wide, with a rope on posts, along X; pieces continue each other"""
    R = t.rnd
    for x in (-1.5, -.5, .5, 1.5):
        t.box(x - .05, x + .05, -.58, .58, .12, .22, OLDWOOD, e=.008)
        for y in (-.45, .45):
            log(t, (x, y, -.1), (x, y, .13), .06, OLDWOOD)
    for i, y in enumerate((-.40, -.20, .0, .20, .40)):
        cut = (-2, -.5 + (.35 if i % 2 else 0) * 2 - .2, 2)
        for a, b in zip(cut[:-1], cut[1:]):
            t.box(a + .006, b - .006, y - .092, y + .092, .222, .258 + R.uniform(-.003, .005), WOOD.dark(R.uniform(.75, 1.1)), e=.006)
    for x in (-1.5, .5):
        log(t, (x, .60, -.1), (x + .03, .62, 1.0), .035, OLDWOOD)
    t.tube(hang((-2, .625, .86), (-1.475, .625, .90), .03, 3) + hang((-1.475, .625, .90), (.525, .625, .90), .16)[1:] + hang((.525, .625, .90), (2, .625, .86), .12, 6)[1:], .013, ROPE, 6)
    t.solid([(a, b, c) for a in (-2, 2) for b in (-.5, .5) for c in (-.05, .26)])


def cone(t, x, y, yaw=0, tip=0):
    """traffic cone, .5 m; tip 90: knocked over"""
    orange, white = S("plastic", (.62, .11, .015), wear=0), S("plastic", (.60, .58, .52), wear=0)
    with t.at(x, y, .13 if tip else 0, yaw=yaw, pitch=tip * .87), whole(t):
        t.box(-.15, .15, -.15, .15, 0, .03, BLACKP, e=.006)
        t.turn([(.115, .03), (.086, .17), (.065, .28), (.048, .36), (.022, .49), (0, .495)], orange, 14, caps=False, sts=[orange, white, orange, white, orange])


def duck(t, x, y, z, k=1.0, yaw=0):
    """rubber duck"""
    y_ = S("plastic", (.78, .48, .03), wear=0)
    with t.at(x, y, z, yaw=yaw, scale=k), whole(t):
        t.ball((0, 0, .035), .055, y_, 8, squash=(1.25, 1, .8))
        t.rod((-.055, 0, .045), (-.085, 0, .075), .026, y_, 6, r2=.006)
        t.ball((.035, 0, .095), .036, y_, 8)
        t.ball((.072, 0, .090), .016, S("plastic", (.72, .16, .02), wear=0), 6, squash=(1.2, 1, .45))
        for s in (-1, 1):
            t.ball((.060, s * .020, .106), .006, BLACKP, 4)


def trough(t, w=.50, h=.20):
    """4 m of concrete channel, open at the top, with water in it"""
    for s in t.sides():
        for x0, x1 in ((-2, -.01), (.01, 2)):
            with t.at(x0, 0, 0):
                t.prism([(0, -.05), (x1 - x0, -.05), (x1 - x0, h), (0, h)], w / 2, w / 2 + .13, CONC, e=.012)
            if t.lod < 2:
                t.prism([(x0, -.05), (x1, -.05), (x1, h - .035), (x0, h - .035)], w / 2 - .035, w / 2 + .002, CONC.dark(.85), e=.006)
    t.box(-2, 2, -w / 2 + .03, w / 2 - .03, -.05, .020, CONC.dark(.5), e=0, skip="b")
    t.box(-2, 2, -w / 2 + .034, w / 2 - .034, .020, .050, WATER, e=0, skip="b")
    for a, b in ((-w / 2 - .13, -w / 2), (w / 2, w / 2 + .13)):
        t.solid([(x, y, z) for x in (-2, 2) for y in (a, b) for z in (-.05, h)])


@model(4.2)
def drain_channel(t):
    """4 m of concrete drain with steel gratings, along X; pieces continue each other. One grate is missing, a duck is not"""
    trough(t)
    for x0 in (-2, -1, 1):
        with t.at(x0 + .01, 0, .168):
            if t.lod == 2:
                t.box(0, .98, -.245, .245, 0, .03, STEEL.but(col=(.16, .145, .13)), skip="b")
                continue
            for y in (-.245, .215):
                t.box(0, .98, y, y + .030, 0, .030, STEEL.but(col=(.30, .27, .24)), e=.004)
            for i in range(15):
                x = .008 + i * .95 / 14
                t.box(x, x + .016, -.215, .215, .002, .030, STEEL.but(col=(.34, .30, .26)), e=0, skip="y-y+")
    with t.at(.42, .0, .205, yaw=8):                                   # plank over the hole
        t.box(-.11, .11, -.52, .50, 0, .035, WOOD, e=.006)
    duck(t, .78, .05, .045, 1.25, 200)
    log(t, (.16, -.44, -.1), (.13, -.47, .78), .018, OLDWOOD, 6)          # somebody has marked the place, with a boot
    with t.at(.13, -.45, .79, yaw=-60, roll=168):
        boot(t)
    for p in ((-1.7, .42), (-.6, -.42), (1.1, .42), (1.6, -.43)):
        tuft(t, p[0], p[1], 0, 7, .15, LEAF)


def boot(t, k=1.0):
    """army boot on its sole at the origin, toe towards +x"""
    if t.lod == 2:
        return
    with t.at(scale=k), whole(t):
        def ring(z, x0, x1, w):
            return [(x0 + (x1 - x0) * (.5 - .5 * math.cos(a)), w * math.sin(a), z) for a in [j * math.pi / 4 for j in range(8)]]
        t.loft([ring(0, .20, -.10, .046), ring(.022, .20, -.10, .046)], RUBBER, smooth=40)
        t.loft([ring(.022, .195, -.092, .043), ring(.065, .185, -.09, .043), ring(.10, .09, -.085, .042), ring(.16, .045, -.082, .044), ring(.25, .05, -.088, .050), ring(.252, .035, -.073, .036), ring(.15, .03, -.07, .034)], LEATHER, smooth=60, caps=(False, True))


def masonry(t, x0, x1, z0, z1, y0, y1, hole=None, top=None, course=.17):
    """wall of roughly squared stones, front towards -y; hole = (x, z, radius), top(x) = height"""
    R = t.rnd
    t.prism([(x0 + .02, z0), (x1 - .02, z0), (x1 - .02, z1 - .02), (x0 + .02, z1 - .02)], y0 + .05, y1, CONC.dark(.42) if t.lod < 2 else STONE, e=0, holes=[[(hole[0] + hole[2] * math.cos(a * .393), hole[1] + hole[2] * math.sin(a * .393)) for a in range(0, 16, 1 if t.lod < 2 else 2)]] if hole else ())
    if t.lod == 2:
        return
    n = round((z1 - z0) / course)
    for j in range(n):
        h = (z1 - z0) / n
        x = x0
        while x < x1 - .02:
            w = R.uniform(.22, .40)
            if x1 - x - w < .16:
                w = x1 - x
            o = [(x + .006, z0 + j * h + .006), (x + w - .006, z0 + j * h + .006), (x + w - .006, z0 + (j + 1) * h - .006), (x + .006, z0 + (j + 1) * h - .006)]
            mx, mz = x + w / 2, z0 + (j + .5) * h
            x += w
            if hole:
                d = math.hypot(mx - hole[0], mz - hole[1])
                if d < hole[2] + .02:
                    continue
                if d < hole[2] + .30:                                # cut along the ring
                    a, b = (hole[0] - mx) / d, (hole[1] - mz) / d
                    o = clip(o, a, b, a * hole[0] + b * hole[1] - hole[2] - .02)
                if len(o) < 3:
                    continue
            g = R.uniform(.72, 1.12)
            with t.on((0, y0 + .055, 0), (1, 0, 0), (0, 0, 1)):
                t.plate(soften(o, .025, 1), .055 + R.uniform(-.008, .018), STONE.but(col=(.50 * g, .46 * g * R.uniform(.95, 1.02), .385 * g)), e=.014, back=False)


@prop(3.6)
def culvert(t):
    """pipe end in a headwall of stones, 3.4 m wide, with an earth bank behind it and a wet bed in front; front +X"""
    r, zc = .42, .50
    masonry(t, -1.25, 1.25, -.05, 1.24, -.18, .18, (0, zc, r + .075))
    for x0, x1 in ((-1.32, -.45), (-.44, .42), (.43, 1.32)):
        t.box(x0, x1, -.26, .22, 1.24, 1.34 + t.rnd.uniform(0, .01), CONC, e=.02)
    with t.at(0, 0, zc):
        t.turn([(r, .9), (r, -.32), (r + .085, -.32), (r + .085, .1)] if t.lod == 2 else [(r, .9), (r, -.30), (r + .015, -.32), (r + .07, -.32), (r + .085, -.30), (r + .085, .1)], CONC.dark(.9), 22, axis="y", caps=False)
        t.turn([(r, .9), (0, .9)], BLACKP.but(col=(.004, .004, .004), shade=0), 22, axis="y", caps=False)
    for s in (-1, 1):
        with t.at(s * 1.25, -.13, 0, yaw=-s * 62 if s > 0 else 62 + 180):
            pts = [(0, -.05), (.95, -.05), (.95, .32), (0, 1.12)] if s > 0 else [(0, -.05), (0, 1.12), (-.95, .32), (-.95, -.05)]
            t.prism(pts, -.09, .09, CONC, e=.02)
    for i in range(14 if t.lod < 2 else 0):
        s, v = (-1 if i % 2 else 1), i / 13
        rock(t, s * (.50 + t.rnd.uniform(-.08, .10)) + .1 * math.sin(v * 4) * (1 - v), -1.75 + 1.25 * v, .01, t.rnd.uniform(.07, .16), STONE)
    rock(t, .12, -1.05, .02, .10, STONE)
    t.grid(lambda u, v: ((.62 + .10 * math.sin(v * 7) - .14 * v) * (2 * u - 1) + .1 * math.sin(v * 4) * (1 - v), -1.95 + 1.68 * v, .022 - .05 * (abs(2 * u - 1) > .99 or v < .01)), 8, 7, SOIL)       # wet bed
    t.grid(lambda u, v: ((.36 + .07 * math.sin(v * 9)) * (2 * u - 1) * min(1, .25 + 2.5 * v) + .1 * math.sin(v * 4) * (1 - v), -1.72 + 1.42 * v, .034), 4, 7, WATER)

    def bank(u, v):
        x = (-1.95 + 3.9 * u) * (1 - .12 * max(0, v - .5))
        w = max(0, v - .12) / .88
        top = 1.25 * min(1, (1 - w) * 1.45) * min(1, max(0, (1.95 - abs(x)) / .78)) ** .9
        return (x, .14 + 1.75 * w, -.06 if v < .01 else max(-.05, top + .03 * math.sin(u * 17 + v * 9) - .03))
    t.grid(bank, 14, 8, SANDY, smooth=70)
    for p in ((-1.0, .5, 1.12), (.6, .42, 1.18), (1.15, .6, .85), (-.3, .9, .88), (-.75, -.55, 0), (.8, -.62, 0), (.95, -1.1, 0), (-.9, -1.3, 0)):
        tuft(t, p[0], p[1], p[2], 9, .26, LEAF if p[1] < 0 else DRY)
    gull(t, .85, -.02, 1.345, -60, -4)
    t.solid([(x, y, z) for x in (-1.3, 1.3) for y in (-.26, .2) for z in (0, 1.34)])
    t.solid([(-1.5, .2, 0), (1.5, .2, 0), (-1.2, .2, 1.25), (1.2, .2, 1.25), (-1.2, .75, 1.2), (1.2, .75, 1.2), (-1.5, 1.6, 0), (1.5, 1.6, 0)])


@prop(4.0)
def cable_bridge_b(t):
    """cables over a path, 2.9 m of clear way, 2.6 m high: two braced posts, spreader with insulators and a warning; front +X"""
    for s in (-1, 1):
        x = s * 1.6
        for a in (-1, 1):
            beam(t, (x, a * .50, -.1), (x, a * .10, 2.80), .10, .10, OLDWOOD, up=(1, 0, 0), e=.01)
        beam(t, (x + .07, -.40, .70), (x + .07, .40, .70), .03, .11, WOOD)
        beam(t, (x - .07, -.24, 1.75), (x - .07, .24, 1.75), .03, .11, WOOD)
        t.box(x - .06, x + .06, -.34, .34, 2.68, 2.78, OLDWOOD, e=.01)
        for y in (-.27, .0, .27):
            with t.at(x, y, 2.78):
                t.turn([(.014, 0), (.014, .04), (.036, .045), (.040, .07), (.025, .085), (.038, .10), (.030, .14), (0, .15)], S("plastic", (.50, .40, .28), wear=0), 8)
    for y, sag in ((-.27, .16), (.0, .22), (.27, .12)):
        t.tube([(-1.95, y * 1.6, -.02), (-1.72, y, 1.6)] + hang((-1.62, y - .035, 2.87), (1.62, y - .035, 2.87), sag, 10) + [(1.72, y, 1.6), (1.95, y * 1.6, -.02)], .018, RUBBER, 6)
    board(t, "b_hochspannung", .80, -.1, -.33, 2.36, st=WOOD)
    for a in (-.38, .18):
        t.tube([(a, -.315, 2.46), (a, -.305, 2.80)], .005, STEEL, 4)
    for s in (-1, 1):
        t.solid([(s * 1.6 + a, b, c) for a in (-.08, .08) for b, c in ((-.55, 0), (.55, 0), (-.15, 2.8), (.15, 2.8))])
        t.solid([(s * 1.9 + a, b, c) for a in (-.08, .08) for b in (-.45, .45) for c in (0, .4)])


@model(3.4)
def cable_bridge(t):
    """ramp over cables, 3.2 m long and 1 m wide: yellow lids with tread over four channels, cables run out on both sides along Y; drive over it along X"""
    R = t.rnd
    for i in range(4):
        y0 = -1.6 + .8 * i
        with t.at(0, y0 + .4, 0, yaw=R.uniform(-.8, .8)):
            for s in (0, 1):
                with t.at(yaw=180 * s):
                    t.prism([(.20, -.03), (.52, -.03), (.52, .008), (.24, .085), (.20, .085)], -.392, .392, RUBBER.but(shade=1), e=.006)
                    for k in range(5 if t.lod == 0 else 0):           # grip bars on the ramp
                        q = .275 + k * .045
                        beam(t, (q, -.36, .085 - (q - .24) * .275), (q, .36, .085 - (q - .24) * .275), .016, .012, RUBBER, up=(0, 0, 1), e=0)
            for q in (-.20, -.10, .0, .10, .20):
                t.box(q - .012, q + .012, -.392, .392, -.03, .070, RUBBER, e=0)
            if i != 2:
                t.box(-.215, .215, -.395, .395, .071, .090, S("tread", (.62, .33, .02), wear=.4), e=.005)
                t.decal("stripes", (0, .31, .090), (1, 0, 0), (0, 1, 0), .42, .13)
                t.decal("stripes", (0, -.31, .090), (1, 0, 0), (0, 1, 0), .42, .13)
    with t.at(.62, .42, .0, yaw=12, pitch=0):                          # the open lid
        t.box(-.215, .215, -.395, .395, .0, .019, S("tread", (.62, .33, .02), wear=.4), e=.005)
    for k, (x, r, st) in enumerate(((-.15, .022, RUBBER), (-.05, .028, S("plastic", (.45, .10, .02), wear=0)), (.05, .020, RUBBER), (.15, .024, S("plastic", (.05, .09, .16), wear=0)))):
        q = R.uniform(-.2, .2)
        t.tube(curve([(x * 3 + q, -2.5, .02), (x * 1.6 - q * .4, -2.05, r), (x, -1.66, .03), (x, -.5, .03), (x, .8, .03), (x, 1.66, .03), (x * 1.7 + q, 2.1, r), (x * 2.5 - q, 2.5, .02)], 4), r, st, 6)
    cone(t, .42, -1.86, 10)
    helmet(t, .42, -1.86, .40, yaw=35, roll=6)
    cone(t, -.40, 1.90, 30)
    cone(t, .78, 1.55, 65, 90)
    t.solid([(x, y, z) for x in (-.5, .5) for y in (-1.6, 1.6) for z in (-.03, .0)] + [(x, y, .09) for x in (-.22, .22) for y in (-1.6, 1.6)])


BLOSSOM = [S("plastic", c, wear=0) for c in ((.62, .03, .03), (.74, .40, .02), (.62, .58, .50), (.50, .08, .30))]


@prop(3.2)
def kerb_bed(t):
    """round flower bed, 2.8 m, edged with whitewashed stones; helmets serve as flowerpots, the sign asks for a salute"""
    R = t.rnd
    heap(t, 0, 0, 1.28, 1.28, .22, SOIL, 10, 1.9, .06)
    if t.lod == 2:                                                      # the stones as one ring, a few plants
        t.tube([(1.30 * math.cos(a * .5236), 1.30 * math.sin(a * .5236), .06) for a in range(12)], .13, LIME, 9, closed=True)
        for a in range(5):
            bush(t, .75 * math.cos(a * 1.26 + 1), .75 * math.sin(a * 1.26 + 1), .05)
        t.rod((0, .05, .1), (0, .05, .5), .16, LIME, 9)
        helmet(t, 0, .05, .665, OLIVE, 1.25, roll=180)
        bush(t, 0, .05, .6)
        board(t, "o_beet", .92, 0, -.86, .42, .5, yaw=-3)
        return
    with whole(t):
        n = 24
        for i in range(n):
            a = i * 6.283 / n
            rock(t, 1.30 * math.cos(a), 1.30 * math.sin(a), .03, .165 * R.uniform(.9, 1.08), LIME, .85)
    with whole(t):
        for i in range(34):
            a, q = i * 2.4, .28 + .80 * math.sqrt((i + .5) / 34)
            x, y = q * math.cos(a), q * math.sin(a)
            if y < -.55 and abs(x) < .6:
                continue
            z = .20 * (1 - q * .8)
            if i % 3 == 0:
                tuft(t, x, y, z, 7, .22, LEAF, .022, 1.1)
            else:
                flower(t, x, y, z, R.uniform(.18, .30), BLOSSOM[int(q * 3.9) % 4], .085)
    for x, y, z in ((0, .05, .24),):                                     # cartridge-like stand with the largest pot
        t.turn([(.16, .1), (.15, .45), (.17, .47), (.17, .50), (0, .50)], LIME, 14)
        helmet(t, x, y, .665, OLIVE, 1.25, roll=180)
        with t.at(x, y, .60):
            t.turn([(.14, .03), (0, .06)], SOIL, 12, caps=False)
            for i in range(7):
                a = i * .9
                flower(t, .08 * math.cos(a), .08 * math.sin(a), .04, .16 + .10 * (i % 2), BLOSSOM[1 if i % 2 else 0], .075, False)
            tuft(t, 0, 0, .03, 9, .20, LEAF, .02, 1.1)
    board(t, "o_beet", .92, 0, -.86, .42, .5, yaw=-3)
    t.solid([(1.42 * math.cos(a * .785), 1.42 * math.sin(a * .785), z) for a in range(8) for z in (0, .16)])
    t.solid([(x, y, z) for x in (-.17, .17) for y in (-.12, .22) for z in (0, .9)])


@prop(4.4)
def kerb_bed_b(t):
    """long flower bed, 4 x 0.9 m, between whitewashed stones, for along a wall: three helmets as flowerpots on posts"""
    R = t.rnd
    t.grid(lambda u, v: (-1.95 + 3.9 * u, -.42 + .84 * v, .13 * (1 - (2 * v - 1) ** 4) * (1 - (2 * u - 1) ** 10) + .015 * math.sin(u * 30 + v * 7) - .02), 14, 5, SOIL)
    if t.lod == 2:
        t.box(-2, 2, -.4, .4, -.02, .08, SOIL, skip="b")
        for y in (-.45, .45):
            t.box(-2.12, 2.12, y - .09, y + .09, -.02, .13, LIME, skip="b")
        for x in (-1.25, 0, 1.25):
            z = .12 * (x == 0)
            t.box(x - .04, x + .04, .01, .09, 0, .6 + z, OLDWOOD, skip="bt")
            helmet(t, x, .05, .72 + z, OLIVE, 1.1, roll=180)
            bush(t, x, .05, .66 + z)
            bush(t, x - .5, 0, .08)
            bush(t, x + .2, -.15, .08)
        return
    with whole(t):
        for i in range(15):
            for y in (-.45, .45):
                rock(t, -2.0 + i * 4 / 14, y, .02, .135 * R.uniform(.9, 1.1), LIME, .85, 6)
        for x in (-2.05, 2.05):
            for y in (-.16, .16):
                rock(t, x, y, .02, .14, LIME, .85, 6)
    with whole(t):
        for i in range(38):
            x, y = -1.8 + 3.6 * i / 37, R.uniform(-.28, .28)
            if i % 3 == 0:
                tuft(t, x, y, .10, 7, .22, LEAF, .022, 1.1)
            else:
                flower(t, x, y, .10, R.uniform(.16, .28), BLOSSOM[(i // 7) % 4], .080)
    for x in (-1.25, 0, 1.25):
        log(t, (x, .05, 0), (x, .05, .58 + .12 * (x == 0)), .045, OLDWOOD)
        with t.at(x, .05, .72 + .12 * (x == 0)):
            helmet(t, 0, 0, 0, OLIVE, 1.1, roll=180)
            t.turn([(.13, -.03), (0, .0)], SOIL, 12, caps=False)
            tuft(t, 0, 0, -.01, 8, .20, LEAF, .02, 1.1)
            for i in range(5):
                flower(t, .07 * math.cos(i * 1.3), .07 * math.sin(i * 1.3), -.01, .15 + .08 * (i % 2), BLOSSOM[int(x + 2) % 4], .07, False)
    board(t, "o_beet", .80, .62, -.36, .36, .45)
    t.solid([(x, y, z) for x in (-2.15, 2.15) for y in (-.55, .55) for z in (0, .14)])
    for x in (-1.25, 0, 1.25):
        t.solid([(x + a, .05 + b, z) for a in (-.14, .14) for b in (-.14, .14) for z in (0, .9)])


# ------------------------------------------------------------------ building site
def barrow(t, col=S("paint", (.10, .16, .07)), load=None):
    """wheelbarrow along +x (wheel in front), standing on its legs"""
    with whole(t):
        for s in t.sides():
            t.tube([(-.72, .27, .60), (-.40, .26, .44), (.30, .17, .30), (.62, .055, .20)], .016, DARK, 6, bend=.12)
            t.rod((-.74, .272, .607), (-.60, .267, .537), .021, RUBBER, 6)
            t.tube([(-.28, .25, .40), (-.24, .25, .016), (-.06, .25, .016), (-.02, .23, .36)], .013, DARK, 5, bend=.05)
        with t.at(.62, 0, .20):
            t.turn([(.13, -.035), (.18, -.042), (.20, -.02), (.20, .02), (.18, .042), (.13, .035)], RUBBER, 16, axis="y", caps=False)
            t.turn([(.135, -.03), (.03, -.045), (.03, .045), (.135, .03)], STEEL, 12, axis="y", caps=False)
            t.rod((0, -.06, 0), (0, .06, 0), .012, DARK, 6)

        def pan(u, v):
            a = 2 * math.pi * u
            q = (abs(math.cos(a)) ** 3.5 + abs(math.sin(a)) ** 3.5) ** (-1 / 3.5)
            k = .50 + .53 * v ** .55
            return (.02 + .46 * k * q * math.cos(a) + .10 * v * math.cos(a) * (math.cos(a) > 0), .31 * k * q * math.sin(a), .36 + .27 * v ** 1.1)
        t.grid(pan, 20, 3, col, thick=.006, back=col.dark(.7), smooth=80)
        t.plate([(.02 + .25 * c, .17 * q) for c, q in ((1, -.8), (1, .8), (.8, 1), (-.8, 1), (-1, .8), (-1, -.8), (-.8, -1), (.8, -1))], .01, col, z=.352)
        if load:
            heap(t, .04, 0, .44, .28, .17, load, 7)


def cement_bag(t, x, y, z, yaw=0, mark=True, st=S("burlap", (.50, .47, .40), scale=3, wear=0)):
    sack(t, x, y, z, yaw, .60, .38, .13, st, .0)
    if mark:
        t.decal("stripes_rw", (x, y, z + .131), (math.cos(math.radians(yaw + 90)), math.sin(math.radians(yaw + 90)), 0), (-math.cos(math.radians(yaw)), -math.sin(math.radians(yaw)), 0), .22, .05, bend=True)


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
    for s in (-1, 1):
        t.tube([(s * .50, -.42, .02), (s * .42, -.06, 1.02)], .026, DARK, 6)
        t.tube([(s * .50, .46, .28), (s * .42, -.02, 1.02)], .026, DARK, 6)
        t.rod((s * .49, -.36, .16), (s * .49, .40, .36), .018, DARK, 6)
        t.box(s * .50 - .06, s * .50 + .06, -.50, -.34, -.02, .025, DARK, e=.006)
        with t.at(s * .61, .46, .25):
            t.turn([(.16, -.045), (.235, -.055), (.25, -.03), (.25, .03), (.235, .055), (.16, .045)], RUBBER, 18, axis="x", caps=False)
            t.turn([(.165, -.03), (.06, -.015 - .02 * s), (.06, .015 - .02 * s), (.165, .03)], col, 14, axis="x", caps=False)
        t.box(s * .44 - .05, s * .44 + .05, -.09, .03, .95, 1.09, DARK, e=.015)
    t.rod((-.66, .46, .25), (.66, .46, .25), .022, DARK, 8)
    t.rod((-.48, -.38, .12), (.48, -.38, .12), .020, DARK, 6)
    with t.at(0, -.03, 1.02, roll=52):                                  # drum: axis = its own z
        p = [(.0, -.44), (.16, -.44), (.24, -.40), (.36, -.16), (.385, -.10), (.40, -.10), (.40, -.04), (.385, -.04), (.385, .10), (.37, .16), (.235, .48), (.250, .50), (.250, .525), (.232, .525), (.222, .49), (.355, .15), (.36, -.08), (.20, -.36), (0, -.38)]
        t.turn(p, col, 20, caps=False, sts=[col] * 4 + [DARK] * 3 + [col] * 6 + [RUST.but(shade=.7)] * 5)
        if t.lod == 0:
            for i in range(24):                                       # toothed ring
                a = i * 6.283 / 24
                with t.at(0, 0, -.07, yaw=math.degrees(a)):
                    t.box(.398, .418, -.018, .018, -.028, .028, DARK, e=0, skip="x-")
        for i in range(3):
            with t.at(yaw=120 * i):
                t.panel((.23, -.01, -.25), (.36, .05, .12), (.20, .12, .12), (.12, .05, -.25), .008, RUST, e=0)
    with t.at(.66, .02, .0):                                            # motor housing
        t.box(-.15, .15, -.20, .20, .62, 1.14, col, e=.035)
        for i in range(5):
            t.box(.150, .156, -.13, .13, .70 + i * .045, .72 + i * .045, BLACKP, e=0)
        t.decal("warn_tri", (.15, .0, 1.02), (0, 1, 0), (0, 0, 1), .15)
        t.tube(curve([(.05, .18, .64), (.06, .34, .3), (.14, .5, .02), (.5, .7, .016), (.9, .55, .016)], 4), .011, RUBBER, 5)
    with t.at(-.60, .0, 1.02):                                          # tilting wheel
        t.tube([(0, .24 * math.cos(i * .5236), .24 * math.sin(i * .5236)) for i in range(12)], .013, DARK, 6, closed=True)
        for i in range(3):
            t.rod((0, 0, 0), (0, .24 * math.cos(i * 2.094), .24 * math.sin(i * 2.094)), .009, DARK, 5, caps=False)
        t.rod((-.02, 0, 0), (.18, 0, 0), .025, DARK, 8)


@prop(4.6)
def cement_corner(t):
    """building corner, 4.4 x 3 m: concrete mixer, sand heap with shovel, cement bags under a sheet, wheelbarrow, and a pair of boots stuck in the fresh slab"""
    with t.at(.10, .30, 0, yaw=-14):
        mixer(t)
    heap(t, -1.45, .55, 1.0, .85, .72, SANDY, 12, 1.35)
    with t.at(-1.30, .15, .16, yaw=20, pitch=-6, roll=12):
        shovel(t)
    with t.at(1.50, .55, 0, yaw=6):
        pallet(t)
        for j in range(4):
            for i, x in enumerate((-.30, .32)):
                for y in (-.20, .20):
                    if j == 3 and i == 1:
                        continue
                    cement_bag(t, x, y, .144 + j * .118, t.rnd.uniform(-4, 4), j == 3)
    cement_bag(t, 1.15, -.35, 0, 62, False)
    with t.at(-.35, -1.05, 0, yaw=-155):
        barrow(t, load=CONC.dark(.8))
    with t.at(.78, -1.15, 0, yaw=6):                                     # fresh slab, already jumped on
        for a, b, c, d in ((-.62, .62, -.42, -.38), (-.62, .62, .38, .42), (-.62, -.58, -.38, .38), (.58, .62, -.38, .38)):
            t.box(a, b, c, d, -.02, .10, WOOD, e=.006)
        t.box(-.58, .58, -.38, .38, -.02, .070, CONC.dark(.62), e=0, skip="b")
        for x, y in ((-.12, -.09), (.10, .10)):
            with t.at(x, y, .068, yaw=82):
                boot(t)
        board(t, "o_beton", .95, .0, -.47, .36, .38)
    pail(t, -.78, -.28, .0, fill=CONC.dark(.7), yaw=40)
    t.solid([(x, y, z) for x in (-.5, .8) for y in (-.3, .8) for z in (0, 1.5)])
    t.solid([(-2.2, .5, 0), (-.7, .5, 0), (-1.4, -.1, 0), (-1.4, 1.2, 0), (-1.45, .55, .7)])


def coupling(t, x, y, z):
    if t.lod == 0:
        t.box(x - .036, x + .036, y - .036, y + .036, z - .036, z + .036, STEEL.but(col=(.22, .20, .18)), e=.008)


@prop(5.6)
def scaffold(t):
    """tube scaffold for a wall, 5 m wide, 1 m deep, platforms at 2.0 and 4.0 m; its back (+X of the world is the front) goes 0.25 m from the wall"""
    R = t.rnd
    TU, CP = GALV, .024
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
    with t.at(-1.2, .2, 4.004):                                          # lunch: a cushion of cement bag, a bottle
        cement_bag(t, 0, 0, 0, 10)
        bottle(t, .45, -.1, 0)
    with t.at(2.2, .15, 1.999, yaw=90):
        for i in range(5):
            t.box(-.12 + .01 * (i % 2), .12 + .01 * (i % 2), -.06, .06, i * .073, i * .073 + .07, S("plaster", (.40, .13, .065), wear=0), e=.005)
    # dust sheet laced to one bay
    net = S("canvas", (.17, .20, .115), wear=0)
    t.grid(lambda u, v: (.12 + 2.2 * u, -.545 - (.10 + .03 * math.sin(u * 14)) * math.sin(math.pi * min(1, v * 1.02)) * (1 - abs(2 * u - 1) ** 3) - .06 * (1 - v) * math.sin(u * 9), 4.97 - .03 * math.sin(math.pi * u * 4) ** 2 - (.90 + .05 * math.sin(u * 7)) * (1 - v)), 14, 6, net, smooth=75, thick=.006, back=net.dark(.7))
    board(t, "s_nicht", .9, -1.2, -.52, 2.70, st=BLACKP)
    for x in (-2.45, 0, 2.45):
        t.solid([(a, b, c) for a in (x - .06, x + .06) for b in (-.5, .5) for c in (0, 2)])
    for z in (1.9, 3.9):
        t.solid([(a, b, c) for a in (-2.6, 2.6) for b in (-.47, .5) for c in (z, z + .1)])


PIPE = S("concrete", (.40, .385, .345), scale=.8, wear=0)


def pipe(t, x, y, z, L, r, th=.06, socket=True):
    """concrete pipe along y from y, socket at the front"""
    with t.at(x, y, z):
        if t.lod == 2:
            n = 20 if L < 2 else 17
            t.turn([(r - th, 0), (r + .02, 0), (r, L)], PIPE, n, axis="y", caps=False)
            for a, b in (((r - th, .05), (0, .05)), ((0, L), (r, L))):
                t.turn([b, a] if b[0] else [a, b], BLACKP.but(shade=.15), n, axis="y", caps=False)
            return
        q = r + .035 if socket else r
        k = .20 if socket else .01
        t.turn([(r - th, .02), (r - th, L), (r, L), (r, k + .06), (q, k), (q, 0), (r - th + .015, 0), (r - th, .02)][::-1], PIPE.dark(t.rnd.uniform(.85, 1.1)), 24, axis="y", caps=False, smooth=35)


@prop(3.8)
def pipe_stack_b(t):
    """six concrete pipes, 2.4 m long, stacked 3-2-1 on timbers between wedges, 2.9 m wide; the sockets face +X"""
    r = .40
    for y in (-.75, .75):
        t.box(-1.55, 1.55, y - .07, y + .07, -.02, .10, OLDWOOD, e=.01)
        for s in (-1, 1):
            with t.at(s * 1.30, y, .10, yaw=0 if s > 0 else 180):
                if t.lod < 2:
                    t.prism([(-.10, 0), (.24, 0), (.24, .22)], -.06, .06, WOOD, e=.006)
    w = 2 * r + .075                                                    # the sockets touch
    for j in range(3):
        for i in range(3 - j):
            pipe(t, (i - (2 - j) / 2) * w, -1.2 + t.rnd.uniform(-.06, .06) + .04 * j, .10 + r + j * w * .866, 2.4, r)
    t.solid([(x, y, z) for x in (-1.3, 1.3) for y in (-1.2, 1.2) for z in (0, .9)] + [(x, y, 1.9) for x in (-.4, .4) for y in (-1.2, 1.2)])


@prop(4.0)
def pipe_stack(t):
    """three large concrete pipes, 1.3 m in diameter, as sleeping quarters: mattress, curtain, lantern and door bell; 4 x 2 m, openings face +X"""
    r = .66
    for y in (-.65, .65):
        t.box(-2.0, 2.0, y - .08, y + .08, -.02, .09, OLDWOOD, e=.01)
        for x, f in ((-1.02, 1), (-1.02, -1), (1.02, -1), (1.02, 1)):
            with t.at(x + f * .42, y, .09, yaw=0 if f > 0 else 180):
                t.prism([(-.10, 0), (.16, 0), (.16, .16)], -.07, .07, WOOD, e=.006)
    P = ((-.72, .0, .09 + r), (.72, .05, .09 + r), (.0, .02, .09 + r + 1.44 * .866))
    for i, (x, y, z) in enumerate(P):
        x *= (1.0 if i < 2 else 1)
        pipe(t, x, -.95 + y, z, 1.9, r, .075)
    x, y, z = P[1]                                                       # bedroom
    blue = S("canvas", (.10, .16, .24), wear=0)
    t.grid(lambda u, v: (x + .44 * (2 * u - 1), -.90 + 1.75 * v, z - .41 + .11 * (1 - (2 * u - 1) ** 4) * (1 - (2 * v - 1) ** 12) ** .5 + .008 * math.sin(u * 9 + v * 14)), 8, 10, SHEET, smooth=70)
    t.grid(lambda u, v: (x + .47 * (2 * u - 1), -.30 + 1.15 * v, z - .37 + .14 * (1 - (2 * u - 1) ** 4) + .025 * math.sin(u * 7 + v * 11) * math.sin(v * 8)), 8, 8, KHAKI, thick=.015, smooth=70)
    sack(t, x, -.66, z - .30, 4, .50, .30, .14, SHEET, 0)
    t.tube([(x - .60, -.99, z + .36), (x + .60, -.99, z + .36)], .010, STEEL, 5)
    t.grid(lambda u, v: (x + .22 + .36 * u, -.99 + .035 * math.sin(u * 26), z + .36 - (1.02 - .55 * u) * (1 - v)), 16, 4, blue, thick=.006, smooth=70)
    t.grid(lambda u, v: (x - .58 + .13 * u, -.99 + .03 * math.sin(u * 20), z + .36 - (.55 + .1 * u) * (1 - v)), 8, 4, blue, thick=.006, smooth=70)
    board(t, "o_belegt", .34, x + .02, -1.02, z + .52, st=WOOD)
    x, y, z = P[0]
    board(t, "o_frei", .34, x, -1.0, z + .52, st=WOOD)
    crate(t, x + .1, -.45, z - .585, .5, .3, .2)
    with t.at(x + .1, -.5, z - .385):                                      # lantern
        lantern(t)
    with t.at(1.55, -1.12, 0, yaw=70):
        boot(t)
    with t.at(1.70, -1.05, 0, yaw=95):
        boot(t)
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


def tarp(t, fn, nu, nv, st=KHAKI):
    """canvas sheet with thickness"""
    t.grid(fn, nu, nv, st, smooth=75, thick=.008, back=st.dark(.6))


@prop(4.4)
def plank_stack(t):
    """sawn timber on sleepers, 4 x 1.3 m, 1.1 m high, half under a tarpaulin held by blocks; ends of the planks face both ways along Y"""
    R = t.rnd
    for x in (-1.5, 0, 1.5):
        t.box(x - .07, x + .07, -.62, .62, -.02, .12, OLDWOOD, e=.01)
    z = .12
    for j in range(7):
        n, h = ((5, .055), (5, .055), (8, .10), (5, .055), (8, .10), (5, .055), (4, .05))[j]
        w = 1.16 / n
        for i in range(n):
            a, b = R.uniform(-.14, .06), R.uniform(-.06, .14)
            t.box(-1.95 + a, 1.95 + b, -.58 + i * w + .006, -.58 + (i + 1) * w - .006, z, z + h, WOOD.dark(R.uniform(.70, 1.12)), e=.005)
        z += h
        if j < 6:
            for x in (-1.5, 0, 1.5):
                t.box(x - .02, x + .02, -.58, .58, z, z + .028, OLDWOOD, e=0)
            z += .028

    def skin(u, v):
        x = -.45 + 2.75 * u
        q = (2 * v - 1) * 1.42
        over = max(0, x - 2.11)
        side = max(0, abs(q) - .62)
        sag = .018 * math.sin(x * 4.2) * math.sin(q * 5) + .012 * math.sin(x * 9 + q * 4)
        s = 1 if q > 0 else -1
        f = .035 * math.sin(x * 10.5 + s) * min(1, side * 2.5)
        zz = z + .035 + sag - side * (1 - .05 * math.sin(x * 3)) - over * 1.6 - .02 * max(0, (.1 - u)) * 5
        return (min(x, 2.14) + .05 * over, (q if side == 0 else s * (.64 + .06 * side + f)), max(.05, zz))
    tarp(t, skin, 26, 22)
    for x in (.35, 1.45):                                               # weights on a rope
        t.tube(curve([(x, -.80, .44), (x, -.70, .62), (x, -.655, z - .05), (x + .01, -.56, z + .075), (x, 0, z + .068), (x - .01, .56, z + .075), (x, .655, z - .05), (x, .70, .62), (x, .80, .44)], 3), .009, ROPE, 5)
        for s in (-1, 1):
            with t.at(x, s * .82, .22, yaw=R.uniform(-20, 20)):
                t.box(-.10, .10, -.06, .06, 0, .22, BLOCK.but(sl="concrete", col=(.4, .385, .34)), e=.01)
    pail(t, -1.3, -.1, z, yaw=50)
    with t.at(-1.9, -.95, 0, yaw=24):
        t.box(-.02, 1.9, -.09, .09, .0, .05, WOOD, e=.006)
    t.solid([(x, y, c) for x in (-2, 2) for y in (-.6, .6) for c in (0, z)])


SPOOL = WOOD.dark(.9)


def spool(t, R0=.62, W=.62, r=.30, cable=S("rubber", (1, 1, 1), wear=0), full=.44, mark=None):
    """cable drum along y, its axis at the origin: flanges of planks, staves, layers of cable"""
    for s in t.sides():
        n = 24 if t.lod == 0 else 12
        o = [(R0 * math.cos(i * 6.2832 / n), R0 * math.sin(i * 6.2832 / n)) for i in range(n)]
        with t.on((0, W / 2 - .05, 0), (-1, 0, 0), (0, 0, 1)):
            t.plate(o, .05, SPOOL, e=.008, grain=(1, 0, 0), holes=[[(.045 * math.cos(i * .785), .045 * math.sin(i * .785)) for i in range(8)]])
            for q in (-R0 * .5, R0 * .5):
                b = math.sqrt(R0 * R0 - (abs(q) + .07) ** 2) - .02
                t.box(q - .06, q + .06, -b, b, .050, .072, SPOOL.dark(.8), e=.005)
            t.turn([(.095, .05), (.095, .078), (.050, .078), (.045, .0)], DARK, 12, caps=False)
            if t.lod == 0:
                for i in range(6):
                    with t.at(r * .72 * math.cos(i * 1.047), r * .72 * math.sin(i * 1.047), .05):
                        t.bolts([(0, 0)], .020, STEEL, 4, .03)
            if mark and s > 0:
                t.decal(mark, (0, .22, .078), (1, 0, 0), (0, 1, 0), R0 * .75)
    a = W / 2 - .05
    t.solid([(R0 * math.cos(i * .785), y, R0 * math.sin(i * .785)) for i in range(8) for y in (-W / 2, W / 2)])
    if full:
        n = 8
        p = []
        for i in range(n):
            y0, y1 = -a + 2 * a * i / n, -a + 2 * a * (i + 1) / n
            p += [(full - .014, y0), (full + .014, (y0 + y1) / 2)]
        t.turn([*p, (full - .012, a)] if t.lod == 0 else [(full, -a), (full, a)], cable, 18, axis="y", caps=False, smooth=75)
    else:
        t.turn([(r, -a), (r, a)], SPOOL, 14, axis="y", caps=False, smooth=20)


@prop(4.0)
def cable_drums(t):
    """three cable drums, 3.6 x 2 m: one full, one on its side as a card table with two box seats, one small; front +X"""
    R = t.rnd
    with t.at(-1.05, .45, .78, yaw=-64):
        spool(t, .78, .70, .36, full=.60)
        t.tube(curve([(-.55, -.1, -.24), (-.70, -.1, -.45), (-.95, -.13, -.70), (-1.5, -.2, -.755), (-1.9, .15, -.755), (-1.6, .5, -.755)], 5), .022, RUBBER, 6)
    for a in (-1, 1):
        with t.at(-1.05, .45, 0, yaw=-64):
            with t.at(a * .42, 0, 0, yaw=0 if a > 0 else 180):
                t.prism([(-.16, -.01), (.16, -.01), (.16, .16)], -.35, .35, WOOD, e=.006)
    with t.at(.62, -.05, .36, roll=90):                                  # card table
        spool(t, .60, .72, .22, full=0)
    with t.at(.62, -.05, .720):
        for i in range(9 if t.lod == 0 else 0):
            a = i * 2.2
            with t.at(.16 * math.cos(a) * (.5 + .5 * (i % 2)), .34 * math.sin(a) * (.5 + .5 * (i % 2)), .002 + i * .0006, yaw=i * 67):
                t.box(-.03, .03, -.044, .044, 0, .0015, WHITE if i % 3 else RED, e=0)
        bottle(t, .05, .42, 0)
        bottle(t, .15, .38, 0, S("plastic", (.16, .07, .02), wear=0))
        for x, y in ((-.16, -.14), (.1, -.46)):
            with t.at(x, y, 0):
                t.turn([(.036, 0), (.040, .09), (.035, .09), (.031, .01), (0, .01)], WHITE, 10, caps=False)
    crate(t, .45, -1.02, 0, .62, .36, .42, yaw=8, mark="kokos")
    crate(t, 1.55, .15, 0, .62, .36, .42, yaw=84)
    helmet(t, 1.55, .12, .434, yaw=30)
    with t.at(-.10, .95, .30, yaw=20):
        spool(t, .30, .36, .14, S("plastic", (.55, .13, .02), wear=0), .22)


@prop(4.0)
def cable_drums_b(t):
    """large cable drum on jacks with the cable running out through a ladder of rollers, and an empty drum leaning against it; 3.6 m wide, front +X"""
    with t.at(-.5, .2, .98):
        spool(t, .85, .80, .36, full=.62, mark="b_strom")
        t.rod((0, -.75, 0), (0, .75, 0), .035, STEEL, 10)
    for y in (-.45, .85):
        for a in (-1, 1):
            beam(t, (-.5 + a * .42, y, -.02), (-.5, y, .96), .07, .07, YELLOW, up=(0, 1, 0))
        t.box(-1.0, 0, y - .05, y + .05, -.02, .06, YELLOW, e=.01)
        t.box(-.60, -.40, y - .05, y + .05, .88, .97, YELLOW, e=.01)
    t.tube(curve([(-.5, .1, 1.60), (.1, .08, 1.45), (.7, .05, .6), (1.3, .05, .06), (2.0, .2, .03), (2.3, -.3, .03), (1.5, -.7, .03)], 5), .03, RUBBER, 7)
    with t.at(.75, .9, .58, yaw=10, roll=-14):
        spool(t, .55, .5, .2, full=0)


BRICK = S("plaster", (.37, .115, .060), scale=.5, wear=0)


BRICKS = S("block", (.34, .115, .06), scale=.6, wear=0)         # whole walls of them, from LOD 1


def brick(t, x, y, z, yaw=0, L=.24, W=.115, H=.071, pitch=0):
    g = t.rnd.uniform(.72, 1.2)
    with t.at(x, y, z, yaw=yaw, pitch=pitch):
        t.box(-L / 2, L / 2, -W / 2, W / 2, 0, H, BRICK.dark(g), e=0, skip="b")


def brick_block(t, nx, ny, nz):
    """bricks packed on a pallet: only the outer ones are built, each layer turned against the last"""
    X, Y = nx * .245, ny * .245
    if t.lod:
        t.box(-X / 2, X / 2, -Y / 2, Y / 2, .144, .144 + nz * .073, BRICKS, skip="b", solid=False)
        return
    t.box(-X / 2 + .05, X / 2 - .05, -Y / 2 + .05, Y / 2 - .05, .144, .144 + nz * .073 - .01, BRICK.dark(.35), e=0, solid=False)
    for j in range(nz):
        for i in range(nx):
            for k in range(ny):
                if j < nz - 1 and 0 < i < nx - 1 and 0 < k < ny - 1:
                    continue
                cx, cy = -X / 2 + (i + .5) * .245, -Y / 2 + (k + .5) * .245
                turn = (i + j + k) % 2
                for s in (-1, 1):
                    q = t.rnd.uniform(-.004, .004)
                    brick(t, cx + (s * .061 if turn else q), cy + (q if turn else s * .061), .144 + j * .073, 90 if turn else 0)


@prop(3.4)
def brick_pallets(t):
    """pallet of bricks and what the bricklayers built in the break: an armchair with a stool, a cushion and a parasol; 3.2 x 1.5 m, front +X"""
    R = t.rnd
    with t.at(-.95, .15, 0, yaw=5):
        pallet(t)
        brick_block(t, 5, 3, 7)
        for i in range(7):
            brick(t, -.46 + (i % 4) * .125, -.2 + .25 * (i // 4), .144 + 7 * .073, 90 + R.uniform(-4, 4))
    with t.at(.75, .25, 0, yaw=-10):
        def course(x0, x1, y0, y1, z, off):                            # one layer of a wall one brick thick
            along = x1 - x0 > y1 - y0
            a, b = (x0, x1) if along else (y0, y1)
            c = (y0 + y1) / 2 if along else (x0 + x1) / 2
            x = a - (.125 if off else 0)
            while x < b - .02:
                p, q = max(a, x), min(b, x + .245)
                if q - p > .03:
                    m = (p + q) / 2
                    brick(t, *((m, c) if along else (c, m)), z, 0 if along else 90, q - p - .008)
                x += .25
        for j in range(13 if t.lod == 0 else 0):
            z = j * .075
            if j < 5:                                                   # seat
                course(-.34, .34, -.38, -.26, z, j % 2)
            if j < 8:
                for s in (-1, 1):
                    course(s * .40 - .06, s * .40 + .06, -.38, .30, z, j % 2)
            course(-.46 + .03 * max(0, j - 9) ** 1.5, .46 - .03 * max(0, j - 9) ** 1.5, .30, .42, z, j % 2)
        t.box(-.34, .34, -.26, .30, 0, .36, BRICKS if t.lod else BRICK.dark(.5), e=0)
        for x0, x1, y0, y1, z in ((-.45, -.35, -.37, .29, .59), (.35, .45, -.37, .29, .59), (-.44, .44, .31, .41, .74), (-.36, .36, .31, .41, .89)):      # mortar
            q = .01 if t.lod else 0
            t.box(x0 - q, x1 + q, y0 - q, y1 + q, 0, z + q, BRICKS if t.lod else BRICK.dark(.45), e=0, solid=False)
        t.grid(lambda u, v: (-.32 + .64 * u, -.36 + .64 * v, .365 + .17 * ((1 - (2 * u - 1) ** 6) * (1 - (2 * v - 1) ** 6)) ** .5 - .05 * math.exp(-18 * ((u - .5) ** 2 + (v - .5) ** 2))), 10, 10, S("canvas", (.05, .15, .22), wear=0), smooth=75)
        for i in range(8):                                               # foot stool
            brick(t, -.12 + .25 * (i % 2) if (i // 2) % 2 else 0, -.95 + (0 if (i // 2) % 2 else -.06 + .125 * (i % 2)), (i // 2) * .073, 90 if (i // 2) % 2 else 0, .245 if (i // 2) % 2 else .48)
        bottle(t, .40, -.10, .60)
        with t.at(.62, .30, 0, pitch=-5, roll=7):
            parasol(t, 2.15, .95, (RED, WHITE))
    for x, y, yw in ((-.20, -.70, 20), (.12, -.92, 100), (-.42, -1.0, 65), (-.12, -1.14, -15)):
        brick(t, x, y, 0, yw)
    with t.at(-.05, -.80, .071, yaw=52):
        brick(t, .02, .02, 0, 0, pitch=0)
    t.solid([(x, y, z) for x in (.25, 1.25) for y in (-.2, .75) for z in (0, .6)])
    t.solid([(x, y, z) for x in (-1.55, -.35) for y in (-.3, .6) for z in (0, .66)])


def parasol(t, H, r, cols, n=8, drop=.32):
    """sunshade on a pole with a scalloped valance, cloth seen from both sides"""
    t.rod((0, 0, -.1), (0, 0, H + .06), .018, WOOD if r < 1.1 else GALV, 7)
    with whole(t):
        for i in range(n):
            a0, a1 = 6.2832 * i / n, 6.2832 * (i + 1) / n
            st = cols[i % len(cols)].but(sl="canvas", wear=0)

            def sec(u, v, k=1.0):
                a = a0 + (a1 - a0) * u
                edge = 1 - .045 * math.sin(math.pi * u) * v
                q = r * v * edge
                return (q * math.cos(a), q * math.sin(a), H - drop * r * v ** 1.35 - .03 * r * math.sin(math.pi * u) * v)
            t.grid(lambda u, v: sec(v, max(u, .02)), 4, 2, st, smooth=40, thick=.006, back=st.dark(.5))
            p = [sec(u, 1) for u in (0, .5, 1)]
            for k in (0, 1):
                f = [p[k], p[k + 1], (p[k + 1][0], p[k + 1][1], p[k + 1][2] - .10 - .03 * (k == 0)), (p[k][0], p[k][1], p[k][2] - .10 - .03 * (k == 1))]
                t.poly(f[::-1], st)
                t.poly(f, st.dark(.5))
            t.rod((0, 0, H - drop * r * .9), (.62 * r * math.cos(a0), .62 * r * math.sin(a0), H - drop * r * .62 ** 1.35 - .025), .005, STEEL, 4, caps=False)
        t.ball((0, 0, H + .06), .03, WOOD, 8)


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
        t.rod(a, (.75, 0, 3.86), .004, STEEL, 3)
    with t.at(.84, .0, 1.25):                                            # winch
        t.turn([(.07, -.06), (.07, -.05), (.035, -.05), (.035, .05), (.07, .05), (.07, .06)], DARK, 10, axis="y")
        t.tube([(0, .06, 0), (0, .11, 0), (.10, .11, .05), (.10, .19, .05)], .009, STEEL, 5)
    t.tube(curve([(-.9, -.3, .80), (-1.05, -.45, .5), (-1.1, -.8, .05), (-.6, -1.25, .02), (.1, -1.3, .02), (.4, -1.05, .02)], 5), .016, S("plastic", (.50, .12, .02), wear=0), 6)
    jerrycan(t, -1.15, .75, 0, 20)
    jerrycan(t, -1.20, .52, 0, 8)
    t.solid([(x, y, z) for x in (-.95, .95) for y in (-.7, .7) for z in (0, 1.45)])
    t.solid([(x, y, z) for x in (.68, .82) for y in (-.07, .07) for z in (1.4, 5.4)])


@prop(5.0)
def generator_light_b(t):
    """small generator in a tube frame, feeding three floodlights on a wooden tripod with a sun hat; 3 x 2 m, 3.6 m high, front +X"""
    for i, a in enumerate((90, 210, 330)):
        q = math.radians(a)
        log(t, (.5 + 1.0 * math.cos(q), .1 + 1.0 * math.sin(q), -.05), (.5 - .12 * math.cos(q), .1 - .12 * math.sin(q), 3.3), .045, OLDWOOD, 8, .035)
    with t.at(.5, .1, 2.95):
        t.turn([(.13, -.06), (.15, -.02), (.15, .02), (.13, .06)], ROPE, 10)
    t.rod((.5, .1, 2.6), (.5, .1, 3.55), .03, GALV, 8)
    t.rod((-.15, .1, 3.35), (1.15, .1, 3.35), .025, GALV, 8)
    for x, yw in ((-.02, -115), (.5, -90), (1.02, -65)):
        floodlight(t, x, .06, 3.58, yw)
    with t.at(-1.0, 0, 0):
        for s in (-1, 1):
            t.tube([(-.45, s * .28, .03), (.45, s * .28, .03), (.45, s * .28, .62), (-.45, s * .28, .62)], .02, DARK, 7, bend=.07, closed=True)
        for x in (-.3, .3):
            for z in (.03, .62):
                t.rod((x, -.28, z), (x, .28, z), .016, DARK, 6)
        t.box(-.40, .0, -.20, .20, .06, .36, GREY, e=.03)
        with t.at(.2, 0, .24):
            t.turn([(.10, -.2), (.16, -.18), (.17, 0), (.16, .18), (.10, .2)], DARK, 16, axis="y")
            for i in range(6 if t.lod < 2 else 0):
                t.turn([(.17, -.14 + i * .05), (.185, -.13 + i * .05), (.17, -.12 + i * .05)], DARK, 14, axis="y", caps=False)
        t.box(-.36, .34, -.22, .22, .42, .60, RED, e=.045)
        t.rod((0, 0, .60), (0, 0, .64), .04, DARK, 8)
        t.decal("gauges", (-.2, -.205, .22), (1, 0, 0), (0, 0, 1), .30)
    t.tube(curve([(-1.0, -.22, .2), (-.8, -.6, .02), (-.1, -.7, .02), (.3, -.3, .02), (.46, .06, .6), (.47, .05, 1.8), (.48, .06, 2.7)], 5), .014, S("plastic", (.50, .12, .02), wear=0), 6)
    for i in range(3 if t.lod < 2 else 1):
        t.tube([((.20 + .012 * i) * math.cos(k * .5236), -.55 + (.20 + .012 * i) * math.sin(k * .5236), .014 + .026 * i) for k in range(12)], .013, S("plastic", (.50, .12, .02), wear=0), 5, closed=True)
    jerrycan(t, -1.65, .1, 0, 75)
    for a in (90, 210, 330):
        t.solid([(.5 + q * math.cos(math.radians(a)) + d, .1 + q * math.sin(math.radians(a)) + d, z) for q, z in ((1, 0), (0, 3)) for d in (-.05, .05)])
    t.solid([(x, y, z) for x in (-1.45, -.55) for y in (-.3, .3) for z in (0, .65)])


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
            t.box(-.018, .018, -.72, .09, -.014, .014, RED.but(sl="painted_wood"), e=.006)
            t.plate(soften([(.03, .00), (.03, .07), (.09, .08), (.17, .125), (.175, .04), (.17, -.055), (.09, -.005)], .006, 1), .022, STEEL, e=.008, z=-.011)
            t.plate([(-.03, .065), (-.03, .01), (-.15, .025), (-.15, .035)], .022, STEEL, e=.006, z=-.011)


@prop(3.0)
def fire_point(t):
    """fire point, 2.6 m wide and 2.3 m high: red plank board under a small roof with buckets, axe, hook and extinguisher, sand box in front; front +X"""
    R = t.rnd
    red = S("painted_wood", (.36, .035, .022), wear=0)
    for x in (-1.15, 1.15):
        t.box(x - .05, x + .05, .03, .13, -.1, 2.16, OLDWOOD, e=.008)
    for i in range(8):
        t.box(-1.24 + R.uniform(-.01, .01), 1.24 + R.uniform(-.01, .01), 0, .03, .52 + i * .185, .52 + i * .185 + .1845, red.dark(R.uniform(.85, 1.1)), e=.006, solid=False)
    t.solid([(x, y, z) for x in (-1.25, 1.25) for y in (0, .13) for z in (0, 2.3)])
    with t.at(0, .02, 2.16, roll=-16):                                   # corrugated roof, folded down to the front
        t.grid(lambda u, v: (-1.42 + 2.84 * u, -.38 + .76 * v, .06 + .012 * math.cos(u * 2.84 / .076 * 6.283)), 74, 1, CORRG, thick=.006, smooth=70) if t.lod == 0 else t.box(-1.42, 1.42, -.38, .38, .05, .07, CORRG, e=0)
        for y in (-.30, .26):
            t.box(-1.36, 1.36, y - .025, y + .025, .0, .046, OLDWOOD, e=.005)
    for x in (-1.15, 1.15):
        beam(t, (x, .03, 1.78), (x, -.26, 2.08), .05, .05, OLDWOOD)
    t.decal("o_sand", (.28, -.60, .30), (1, 0, 0), (0, 0, 1), 1.0)
    # buckets on hooks, one is a flowerpot by now
    for i, x in enumerate((-.94, -.56, -.18)):
        t.tube([(x, .0, 1.86), (x, -.10, 1.86), (x, -.12, 1.91)], .010, DARK, 5)
        t.tube([(x - .135, -.155, 1.50), (x - .10, -.12, 1.72), (x, -.085, 1.872), (x + .10, -.12, 1.72), (x + .135, -.155, 1.50)], .005, STEEL, 4)
        pail(t, x, -.155, 1.26, RED, r=.135, h=.25, handle=False, yaw=0, fill=SANDY if i == 1 else SOIL if i == 2 else None)
    for k in range(5):
        flower(t, -.18 + .07 * math.cos(k * 1.26), -.155 + .07 * math.sin(k * 1.26), 1.47, .15 + .06 * (k % 2), BLOSSOM[k % 2], .06, False)
    tuft(t, -.18, -.155, 1.47, 8, .15, LEAF, .014, 1.2)
    extinguisher(t, 1.02, -.10, .98)
    for z in (1.10, 1.32):
        t.tube([(.94, .0, z), (.94, -.10, z), (1.02, -.178, z), (1.10, -.10, z), (1.10, 0, z)], .006, STEEL, 4, bend=.03)
    axe(t, .46, -.03, 1.72, 0)
    for z in (1.62, 1.20):
        t.tube([(.42, 0, z), (.42, -.055, z), (.50, -.055, z), (.50, 0, z)], .006, STEEL, 4)
    log(t, (-1.0, -.05, .92), (.62, -.05, .92), .018, WOOD, 6)          # hook pole
    t.tube([(.62, -.05, .92), (.74, -.05, .92), (.80, -.05, .88), (.78, -.05, .82)], .012, STEEL, 5)
    for x in (-.80, .34):
        t.tube([(x, 0, .88), (x, -.08, .88), (x, -.08, .95)], .009, DARK, 5)
    # sand box with a sloping lid, a little open
    with t.at(.28, -.33, 0):
        for a, b, c, d in ((-.68, .68, -.27, -.24), (-.68, .68, .24, .27), (-.68, -.65, -.24, .24), (.65, .68, -.24, .24)):
            t.box(a, b, c, d, .03, .46 if c < 0 and a < -.6 and b > .6 else .56, red, e=.006, solid=False)
        t.grid(lambda u, v: (-.65 + 1.3 * u, -.24 + .48 * v, .36 + .07 * math.sin(u * 3.1) * math.sin(v * 3.1) + .02 * math.sin(u * 14 + v * 6)), 8, 4, SANDY)
        t.solid([(x, y, z) for x in (-.68, .68) for y in (-.27, .27) for z in (0, .5)])
        with t.at(0, .28, .575, roll=-52):
            t.box(-.72, .72, -.62, .0, 0, .025, red, e=.006, solid=False)
    with t.at(-.15, -.42, .24, yaw=20, pitch=-4, roll=-12):
        shovel(t, 1.1)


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
        t.turn([(0, -.58), (.30, -.58), (.30, -.60), (.33, -.60), (.37, -.35), (.385, 0), (.37, .35), (.33, .60), (.30, .60), (.30, .58), (0, .58)], RED.but(sl="painted_wood"), 22, axis="x", caps=False)
        for x in (-.50, -.22, .22, .50):
            r = .385 - .05 * (abs(x) / .6) ** 2
            t.turn([(r - .01, x - .025), (r + .008, x - .022), (r + .008, x + .022), (r - .01, x + .025)], DARK, 22, axis="x", caps=False)
        t.decal("wasser", (0, -.36, .17), (1, 0, 0), (0, .5, 1), .37, bend=True)
    for s in (-1, 1):
        beam(t, (-1.45, s * .34, .58), (.85, s * .34, .58), .06, .07, OLDWOOD)
        with t.at(.1, s * .56, .46):
            t.turn([(.40, -.03), (.46, -.03), (.46, .03), (.40, .03), (.40, -.03)], DARK, 28, axis="y", caps=False, smooth=30)
            for i in range(10):
                a = i * .6283
                t.rod((.05 * math.sin(a), 0, .05 * math.cos(a)), (.41 * math.sin(a), 0, .41 * math.cos(a)), .020, RED.but(sl="painted_wood"), 5, caps=False)
            t.rod((0, -.07, 0), (0, .07, 0), .07, DARK, 10)
    t.rod((.1, -.6, .46), (.1, .6, .46), .03, DARK, 8)
    t.rod((-1.42, -.40, .58), (-1.42, .40, .58), .022, OLDWOOD, 7)
    t.box(-.75, -.68, -.05, .05, .0, .56, OLDWOOD, e=.008)
    t.rod((-.25, 0, 1.28), (-.25, 0, 1.62), .07, S("steel", (.5, .30, .08), wear=0), 12)
    beam(t, (-.70, 0, 1.52), (.25, 0, 1.78), .04, .05, DARK)
    t.rod((-.25, 0, 1.6), (-.25, 0, 1.70), .02, STEEL, 6)
    for i in range(4):
        t.tube([(.62 + .03 * (i % 2), -.02 + (.21 - .02 * i) * math.cos(k * .5236), .95 + .03 * i + (.21 - .02 * i) * math.sin(k * .5236)) for k in range(12)], .022, BURLAP, 6, closed=True)
    pail(t, -1.0, -.45, 0, RED)
    pail(t, -1.3, -.62, 0, RED, yaw=50)
    t.solid([(x, y, z) for x in (-.45, .65) for y in (-.62, .62) for z in (0, 1.3)])
    t.solid([(x, y, z) for x in (-1.5, -.45) for y in (-.38, .38) for z in (.5, .65)])


def bin_(t, lid=0, dent=0, name=None):
    """ribbed steel dustbin, .68 high, with handles; lid 0 on, 1 missing, 2 askew"""
    with whole(t):
        if t.lod == 2:
            t.turn([(.19, 0), (.235, .63), (.01, .68)] if lid != 1 else [(.19, 0), (.235, .63), (.20, .63), (.17, .1), (0, .1)], GALV, 17, caps=False)
            return
        n = 20
        p = [(.0, .012), (.185, .012), (.19, 0), (.20, .012)]
        for z in (.12, .30, .48):
            r = .20 + .03 * z / .6
            p += [(r, z - .02), (r + .010, z), (r, z + .02)]
        p += [(.232, .62), (.244, .63), (.238, .645), (.222, .635), (.19, .05), (0, .05)]
        t.turn(p, GALV, n, caps=False)
        for s in (-1, 1):
            t.tube([(s * .225, -.06, .50), (s * .27, -.05, .46), (s * .27, .05, .46), (s * .225, .06, .50)], .009, GALV, 5)
        if lid != 1:
            with t.at(0, 0, .640) if lid == 0 else t.at(.06, -.03, .655, pitch=11, roll=7):
                t.turn([(.222, -.03), (.252, -.032), (.256, -.02), (.250, .0), (.19, .028), (.10, .05), (0, .06)], GALV, n, caps=False)
                t.tube([(-.06, 0, .05), (-.05, 0, .09), (.05, 0, .09), (.06, 0, .05)], .009, GALV, 5)


@prop(3.2)
def dustbins(t):
    """four dustbins on a concrete slab before a plank screen, 2.9 m wide; one is being inspected by a gull, its content lies about; front +X"""
    R = t.rnd
    t.box(-1.40, 1.40, -.45, .50, -.05, .07, CONC, e=.02)
    for x in (-1.36, 0, 1.36):
        t.box(x - .04, x + .04, .52, .60, -.1, 1.42, OLDWOOD, e=.006)
    for z in (.35, 1.12):
        t.box(-1.44, 1.44, .48, .52, z, z + .09, OLDWOOD, e=.005)
    for i in range(19 if t.lod < 2 else 0):
        x = -1.43 + i * .151
        if i == 13:
            continue
        t.box(x, x + .138, .455, .48, .10, 1.34 + R.uniform(-.03, .03), WOODP.dark(R.uniform(.9, 1.35)), e=.004, solid=False)
    t.solid([(x, y, z) for x in (-1.44, 1.44) for y in (.45, .6) for z in (0, 1.35)])
    if t.lod == 2:
        for a, b in ((-1.43, .52), (.68, 1.43)):
            t.box(a, b, .455, .48, .10, 1.34, WOODP, solid=False)
    board(t, "b_muell", .92, -.62, .44, 1.08)
    for i, (x, y, l) in enumerate(((-1.02, .10, 0), (-.42, .14, 0), (.20, .10, 1))):
        with t.at(x, y, .07, yaw=i * 50 + 12):
            bin_(t, l)
    with t.at(.20, .10, .58):                                            # heap of paper and a fish in the open one
        for i in range(4):
            rock(t, .09 * math.cos(i * 1.6), .09 * math.sin(i * 1.6), .03, .09, (SHEET, WHITE.but(sl="canvas"), BURLAP, KHAKI)[i], .7, 6)
    gull(t, .20, -.11, .715, 72, 24)
    with t.at(1.02, .02, .07 + .245, yaw=-28, pitch=0):                   # the raided one lies on its side
        with t.at(0, .25, 0, roll=90):
            bin_(t, 1)
    for i, (x, y, r, st) in enumerate(((.86, -.52, .09, SHEET), (1.05, -.40, .11, S("plastic", (.035, .035, .04), wear=0)), (.72, -.68, .07, BURLAP), (1.18, -.70, .06, WHITE.but(sl="canvas")), (.50, -.60, .05, KHAKI))):
        rock(t, x, y, .0 if y < -.46 else .07, r, st, .75, 6)
    can = S("steel", (.55, .50, .40), wear=0)
    for x, y, yw in ((.35, -.72, 30), (.98, -.86, 100), (.62, -.92, 160)):
        with t.at(x, y, .036, yaw=yw):
            t.turn([(.0, -.05), (.036, -.05), (.036, .05), (.03, .05), (.03, -.04), (0, -.04)], can, 10, axis="x", caps=False)
    with t.at(.45, -.98, .0, yaw=25):
        fishbone(t)
    with t.at(-.18, -.42, .24, roll=66):
        t.turn([(0, .045), (.18, .018), (.222, -.03), (.252, -.032), (.256, -.02), (.250, .0), (.19, .028), (.10, .05), (0, .06)], GALV, 20, caps=False)
        t.tube([(-.06, 0, .05), (-.05, 0, .09), (.05, 0, .09), (.06, 0, .05)], .009, GALV, 5)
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
def dustbins_b(t):
    """large waste skip with sloping ends, 2.6 m wide, and two bins beside it, covered with a sheet because its content is secret; front +X"""
    o = [(-1.0, .05), (1.0, .05), (1.35, 1.05), (-1.35, 1.05)]
    t.prism(o, -.62, -.60, RUST.but(col=(.10, .14, .08)), e=.005)
    t.prism(o, .60, .62, RUST.but(col=(.10, .14, .08)), e=.005)
    for s in (-1, 1):
        t.panel(*(((1.0, -.6, .05), (1.0, .6, .05), (1.35, .6, 1.05), (1.35, -.6, 1.05)) if s > 0 else ((-1.0, .6, .05), (-1.0, -.6, .05), (-1.35, -.6, 1.05), (-1.35, .6, 1.05))), .02, RUST.but(col=(.10, .14, .08)), e=0)
        t.rod((s * 1.20, -.72, .62), (s * 1.20, .72, .62), .035, DARK, 8)
    for x in (-.5, .5):
        t.box(x - .05, x + .05, -.665, -.62, .05, 1.0, RUST.but(col=(.10, .14, .08)), e=.008)
    t.tube([(-1.36, -.63, 1.05), (1.36, -.63, 1.05), (1.36, .63, 1.05), (-1.36, .63, 1.05)], .03, DARK, 6, closed=True)
    t.box(-1.0, 1.0, -.6, .6, 0, .05, DARK, e=0)

    def sheet(u, v):                                                    # lies over the rim and hangs down outside
        p, q = 2 * u - 1, 2 * v - 1
        m = max(abs(p), abs(q))
        hang_ = max(0, m - .84) / .16
        x, y = max(-1.43, min(1.43, p * 1.70)), max(-.70, min(.70, q * .833))
        z = 1.10 + .26 * max(0, 1 - (m / .84) ** 3) + .05 * math.sin(u * 11 + 1) * math.sin(v * 8) * (m < .8) - hang_ * (.24 + .05 * math.sin(p * 9 + q * 7))
        return (x + .03 * hang_ * p, y + (.03 * hang_ * q + .02 * hang_ * math.sin(p * 14)), z)
    t.grid(sheet, 24, 16, KHAKI, thick=.01, smooth=75)
    t.decal("b_muell", (0, -.62, .48), (1, 0, 0), (0, 0, 1), .84)
    with t.at(1.75, -.1, 0):
        bin_(t, 2)
    gull(t, .3, 0, 1.38, -70)
    t.solid([(x, y, z) for x in (-1.3, 1.3) for y in (-.68, .68) for z in (0, 1.2)])
    t.solid([(x, y, z) for x in (1.5, 2.0) for y in (-.35, .15) for z in (0, .7)])


@prop(3.4)
def water_point(t):
    """water point: two barrels lying on a trestle, taps over a zinc trough, mirrors and towels; 3 x 1.4 m, 2.2 m high, front +X"""
    for x in (-1.25, 0, 1.25):
        for y in (.05, .75):
            log(t, (x, y, -.1), (x, y, 1.05), .05, OLDWOOD, 8)
        beam(t, (x, -.04, 1.07), (x, .84, 1.07), .09, .09, OLDWOOD)
        beam(t, (x + .055, .05, .25), (x + .055, .75, .85), .025, .09, WOOD)
    for y in (.16, .64):
        beam(t, (-1.45, y, 1.155), (1.45, y, 1.155), .09, .08, OLDWOOD)
    beam(t, (-1.35, .80, .30), (1.35, .80, .95), .09, .025, WOOD)
    blue = S("paint", (.045, .13, .21))
    for x in (-.70, .70):
        with t.at(x - .55, .40, 1.50, pitch=90):
            drum(t, blue if x < 0 else OLIVE, 1.10, .36, n=20)
        for a in (-.3, .3):
            for s in (-1, 1):
                with t.at(x + a, .40 + s * .24, 1.19, yaw=0 if s > 0 else 180):
                    with t.at(yaw=90):
                        t.prism([(-.06, 0), (.13, 0), (.13, .15)], -.05, .05, WOOD, e=.005)
    t.decal("o_trink", (-.70, .04, 1.52), (1, 0, 0), (0, 0, 1), .80, bend=True)
    brass = S("steel", (.55, .34, .09), wear=0)
    t.tube([(-1.2, -.10, 1.02), (1.2, -.10, 1.02)], .020, GALV, 7)
    for x in (-.70, .70):
        t.tube([(x, .10, 1.28), (x, -.10, 1.24), (x, -.10, 1.02)], .018, GALV, 7, bend=.05)
    for i, x in enumerate((-1.0, -.5, .0, .5, 1.0)):
        t.tube([(x, -.10, 1.0), (x, -.20, 1.0), (x, -.235, .965), (x, -.235, .93)], .013, brass, 6)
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
                t.tube([(.318 * math.cos(i * .3927), 0, .318 * math.sin(i * .3927)) for i in range(16)], .018, RUBBER, 4, closed=True)
                t.turn([(.302, -.012), (.292, 0), (.302, .012)], STEEL, 16, axis="y", caps=False)
                t.rod((0, -.045, 0), (0, .045, 0), .020, STEEL, 6)
                if t.lod < 2:
                    for i in range(6 if t.lod == 0 else 3):
                        a = i * 1.0472 * (1 if t.lod == 0 else 2)
                        t.rod((0, .02 if i % 2 else -.02, 0), (.298 * math.cos(a), 0, .298 * math.sin(a)), .0028, STEEL, 3, caps=False)
            a0, a1 = ((20, 175) if x < 0 else (35, 150))
            t.grid(lambda u, v: (x + .350 * math.cos(math.radians(a1 + (a0 - a1) * u)), .030 * (2 * v - 1), R0 + .350 * math.sin(math.radians(a1 + (a0 - a1) * u))), 8, 1, col, thick=.006)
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
        with t.at(-.10, .045, .30):                                      # chain wheel, guard, pedals
            t.turn([(.095, -.004), (.095, .004)], DARK, 14, axis="y", smooth=0)
        t.prism([(-.56, .29), (-.06, .20), (-.01, .24), (.01, .30), (-.01, .36), (-.06, .40), (-.56, .375)], .050, .058, col, e=0)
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
        log(t, (x, .85, -.1), (x, .85, 1.98), .05, OLDWOOD, 8)
        log(t, (x, -.75, -.1), (x, -.75, 2.24), .05, OLDWOOD, 8)
        beam(t, (x, -1.05, 2.33), (x, 1.05, 1.99), .07, .10, OLDWOOD)
        beam(t, (x, -.75, 1.75), (x, -.25, 2.14), .05, .06, OLDWOOD)
    for y, z in ((-.95, 2.38), (.0, 2.225), (.92, 2.075)):
        t.box(-1.78, 1.78, y - .03, y + .03, z - .03, z + .02, OLDWOOD, e=.005)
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
    for i in range(5):                                                  # back wall, planks with gaps
        if t.lod == 2:
            z = .30 + i * .30
            t.poly([(-1.7, .9, z), (1.7, .9, z), (1.7, .9, z + .2), (-1.7, .9, z + .2)], WOODP)
            t.poly([(-1.7, .9, z + .2), (1.7, .9, z + .2), (1.7, .9, z), (-1.7, .9, z)], WOODP)
            continue
        t.box(-1.70, 1.70, .90, .925, .30 + i * .30, .30 + i * .30 + .20, WOODP.dark(R.uniform(.9, 1.3)), e=.005, solid=False)
    for y in (.20, .62):                                                # rack
        t.rod((-1.55, y, .03), (1.55, y, .03), .020, GALV, 7)
    for i in range(5 if t.lod < 2 else 0):
        for s in (-.045, .045):
            x = -1.28 + i * .64 + s
            t.tube([(x, .20, .03), (x, .20, .42), (x, .62, .42), (x, .62, .03)], .0125, GALV, 4)
    cols = (S("paint", (.10, .11, .05)), S("paint", (.05, .11, .17)), None, S("paint", (.30, .19, .07)), RED)
    for i, c in enumerate(cols):
        x = -1.28 + i * .64
        if c is None and t.lod == 2:
            continue
        if c is None:                                                   # somebody was quicker: only the front wheel is left
            with t.at(x, .40, .335), whole(t):
                t.tube([(0, .318 * math.cos(k * .3927), .318 * math.sin(k * .3927)) for k in range(16)], .018, RUBBER, 5, closed=True)
                t.turn([(.302, -.012), (.292, 0), (.302, .012)], STEEL, 16, axis="x", caps=False)
                t.rod((-.045, 0, 0), (.045, 0, 0), .020, STEEL, 6)
                for k in range(8 if t.lod == 0 else 0):
                    a = k * .7854
                    t.rod((.02 if k % 2 else -.02, 0, 0), (0, .298 * math.cos(a), .298 * math.sin(a)), .0028, STEEL, 3, caps=False)
            t.tube([(x - .06, .33, .30), (x + .05, .30, .22), (x + .10, .45, .28), (x - .05, .48, .42), (x - .10, .40, .38)], .012, STEEL, 5, closed=True)
            continue
        with t.at(x + .005, -.10 + R.uniform(-.03, .03), 0, yaw=90 + R.uniform(-1.5, 1.5), roll=R.uniform(-2, 2)):
            bicycle(t, c, ("crate", None, None, "roll", None)[i])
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


@prop(3.2)
def notice_board_b(t):
    """advertising column, 1.2 m thick and 3.1 m high, full of announcements, with a small tin roof and a gull; front +X"""
    t.turn([(.72, -.05), (.72, .12), (.70, .16), (.64, .18)], CONC, 24, caps=False)
    t.turn([(.60, .15), (.60, 2.35)], S("plaster", (.56, .50, .38), wear=0), 28, caps=False)
    t.turn([(.60, .17), (.64, .18), (.64, .30), (.60, .32)], WOODP.dark(1.1), 28, caps=False, smooth=30)
    t.turn([(.60, 2.30), (.66, 2.34), (.68, 2.44), (.78, 2.50), (.80, 2.56), (.79, 2.58)], S("paint", (.10, .13, .06)), 28, caps=False, smooth=35)
    t.turn([(.80, 2.56), (.60, 2.72), (.36, 2.84), (.14, 2.92), (.10, 3.0), (0, 3.02)], CORRG.but(sl="paint"), 28, caps=False, smooth=35)
    for i in range(12 if t.lod == 0 else 0):
        a = i * .5236
        t.tube([(r * math.cos(a), r * math.sin(a), z + .008) for r, z in ((.79, 2.57), (.60, 2.72), (.36, 2.84), (.15, 2.92))], .010, CORRG.but(sl="paint"), 4)
    t.turn([(.03, 3.0), (.03, 3.06), (.07, 3.10), (.07, 3.16), (.0, 3.22)], S("steel", (.55, .34, .09), wear=0), 12)
    R = t.rnd
    for j in range(3):                                                  # papers overlap around the column
        for i in range(9):
            a = math.radians(i * 40 + j * 17 + R.uniform(-4, 4))
            n = PAPERS[(i * 3 + j * 2) % 8]
            c = (.60 * math.cos(a), .60 * math.sin(a), .68 + j * .58 + R.uniform(-.06, .06))
            q = R.uniform(-.07, .07)
            t.decal(n, c, (-math.sin(a), math.cos(a), q), (q * math.sin(a), -q * math.cos(a), 1), R.uniform(.28, .36), bend=True)
    for a in (-90, 90):
        q = math.radians(a)
        t.decal("o_brett", (.67 * math.cos(q), .67 * math.sin(q), 2.39), (-math.sin(q), math.cos(q), 0), (0, 0, 1), .62, .10, bend=True)
    gull(t, .0, -.02, 3.215, -70, -4)


# ------------------------------------------------------------------ after work
def piece(t, fn, nu, nv, st):
    t.grid(fn, nu, nv, st, smooth=75, thick=.010, back=st.dark(.8))


def wash(t, kind, x, y, z, st, k=1.0, ph=0.0, blow=.10, dots=None):
    """garment hanging from a line at the height z, its middle at x, blown towards -y. kinds: shirt, trousers, pants, sock, towel"""
    def sheet(x0, x1, w0, w1, z0, z1, nu=5, nv=6, dx=0.0):
        """piece between two heights; x0..x1 its upper edge, w0..w1 its lower one"""
        def fn(u, v):
            w = 1 - v
            a, b = x0 + (x1 - x0) * u, w0 + (w1 - w0) * u
            d = (z1 - (z0 + (z1 - z0) * v))
            total = max(.01, z - (z0 + (z1 - z0) * v))
            px = a + (b - a) * w + dx * d
            return (x + px * k, y - blow * total ** 1.5 * 1.5 - .030 * total * math.sin(px * 16 + ph + total * 5) - .010 * math.sin(px * 31 + ph), z0 + (z1 - z0) * v - .012 * math.sin(math.pi * u) * (v > .99))
        piece(t, fn, nu, nv, st)
        return fn
    with whole(t):
        if kind == "shirt":                                              # upside down, pegged at the hem
            f = sheet(-.27, .27, -.25, .25, z - .62 * k, z, 6, 7)
            for s in (-1, 1):
                sheet(*((-.25, -.10, -.50, -.36) if s < 0 else (.10, .25, .36, .50)), z - 1.02 * k, z - .46 * k, 3, 5)
            p = [V(f(u, .05)) for u in (.36, .5, .64)]
            t.tube([p[0] + V((0, -.004, .03)), p[0] + V((0, -.02, -.05)), p[1] + V((0, -.03, -.09)), p[2] + V((0, -.02, -.05)), p[2] + V((0, -.004, .03))], .016, st.dark(.85), 5)
            for s in (-.13, .13):                                        # pockets
                a = [V(f(.5 + s / .5 + d / .5, v)) + V((0, -.010, 0)) for d, v in ((-.06, .30), (.06, .30), (.06, .52), (-.06, .52))]
                t.poly(a, st.dark(.8))
        elif kind == "trousers":
            sheet(-.22, .22, -.235, .235, z - .30 * k, z, 6, 3)
            for s in (-1, 1):
                sheet(*((-.235, -.005, -.26, -.07) if s < 0 else (.005, .235, .07, .26)), z - 1.02 * k, z - .29 * k, 3, 6)
        elif kind == "pants":
            F = [(sheet(-.27, .27, -.31, .31, z - .24 * k, z, 8, 3), 8, 3)]
            for s in (-1, 1):
                F.append((sheet(*((-.31, -.012, -.34, -.05) if s < 0 else (.012, .31, .05, .34)), z - .46 * k, z - .23 * k, 4, 3), 4, 2))
            if dots and t.lod < 2:
                for f, n, m in F:
                    for i in range(n):
                        for j in range(m):
                            u, v = (i + (.3 if j % 2 else .72)) / n, (j + .5) / m
                            c = V(f(u, v))
                            du, dv = (V(f(u + .01, v)) - c).normalized(), (V(f(u, v + .01)) - c).normalized()
                            nn = du.cross(dv)
                            r = .023 * k
                            t.poly([c + nn * .005 + (du * math.cos(a * 1.047) + dv * math.sin(a * 1.047)) * r for a in range(6)], dots)
        elif kind == "sock":
            def tube(u, v):
                q = [(0, 0), (0, -.14), (.0, -.27), (.055, -.345), (.15, -.37)][round(v * 4)]
                r = (.045, .042, .040, .042, .018)[round(v * 4)]
                a = 6.2832 * u
                n = (1, 0) if v < .55 else (.7, .7) if v < .9 else (.2, 1)
                return (x + (q[0] + r * math.cos(a) * n[0]) * k, y + .022 * math.sin(a) + blow * q[1] * 1.1, z + (q[1] + r * math.cos(a) * n[1]) * k)
            t.grid(tube, 6, 4, st, smooth=75)
        elif kind == "towel":
            sheet(-.26, .26, -.26, .26, z - .86 * k, z, 6, 7)
        if t.lod == 0 and kind != "sock":
            for s in (-1, 1):
                t.box(x + s * .21 * k - .007, x + s * .21 * k + .007, y - .016, y + .016, z - .035, z + .04, WOOD, e=0)
        elif t.lod == 0:
            t.box(x - .007, x + .007, y - .05, y + .05, z - .03, z + .04, WOOD, e=0)


CAMOC = S("canvas", OLIVE.col, 1, wear=0)
WHITEC = S("canvas", (.62, .61, .56), wear=0)
REDC = S("canvas", (.46, .035, .028), wear=0)


@prop(5.2)
def washing_line(t):
    """washing line of 4.8 m between two T-posts with two lines: uniforms, socks and one pair of spotted pants; basket below; front +X"""
    for s in (-1, 1):
        x = s * 2.35
        log(t, (x + s * .05, 0, -.1), (x - s * .02, 0, 2.28), .055, OLDWOOD, 8)
        beam(t, (x - s * .01, -.62, 2.18), (x - s * .01, .62, 2.18), .07, .08, OLDWOOD)
        for a in (-1, 1):
            beam(t, (x, 0, 1.82), (x, a * .42, 2.15), .04, .05, OLDWOOD)
        t.tube([(x + s * .03, 0, 2.1), (x + s * .55, 0, .0)], .008, ROPE, 4)
        log(t, (x + s * .60, 0, .12), (x + s * .52, 0, -.06), .022, OLDWOOD, 5)
    L = lambda x, sag=.13: 2.215 - sag * (1 - (x / 2.35) ** 2)              # noqa: E731
    for y in (-.52, .52):
        t.tube([(x, y, L(x)) for x in [-2.35 + 4.7 * i / 10 for i in range(11)]], .005, WHITE, 4)
    R = t.rnd
    for i, (k, x, st, q) in enumerate((("shirt", -1.75, CAMOC, .95), ("trousers", -1.02, CAMOC, 1.0), ("pants", -.25, REDC, 1.05), ("sock", .32, WHITEC, 1), ("sock", .52, KHAKI, 1), ("sock", .72, REDC, 1), ("shirt", 1.25, KHAKI, .95), ("sock", 1.86, WHITEC, 1), ("sock", 2.05, WHITEC, 1))):
        wash(t, k, x, -.52, L(x), st, q, i * 1.3, .12, WHITE.but(sl="canvas"))
    for i, (k, x, st, q) in enumerate((("towel", -1.5, WHITEC, 1), ("trousers", -.75, KHAKI, 1), ("towel", .9, S("canvas", (.07, .16, .25), wear=0), 1), ("trousers", 1.6, CAMOC, 1))):
        wash(t, k, x, .52, L(x), st, q, i * 1.9, .12)
    # wicker basket, prop pole
    with t.at(.55, -.95, 0, yaw=15):
        t.turn([(0, .01), (.22, .0), (.29, .26), (.31, .27), (.30, .285), (.27, .27), (.21, .03), (0, .03)], BURLAP.but(col=(.42, .26, .11), scale=.7), 16, caps=False)
        crumple(t, 0, 0, .19, .17, .09, WHITEC)
        crumple(t, .08, .04, .23, .13, .09, KHAKI)
        crumple(t, -.06, .07, .24, .12, .08, CAMOC)
        t.grid(lambda u, v: (-.05 + .09 * u, -.20 - .13 * v, .32 + .02 * math.sin(3.14 * v) - .20 * max(0, v - .45) ** 1.2), 2, 6, REDC, thick=.01, smooth=70)
    log(t, (.05, -.95, .0), (.05, -.54, 2.10), .018, WOOD, 6)
    t.solid([(x, y, z) for x in (-2.42, -2.3) for y in (-.06, .06) for z in (0, 2.2)])
    t.solid([(x, y, z) for x in (2.3, 2.42) for y in (-.06, .06) for z in (0, 2.2)])



def chair(t, x, y, yaw=0, st=KHAKI):
    """folding camp chair, canvas seat and back, its front towards -y"""
    with t.at(x, y, 0, yaw=yaw), whole(t):
        for s in (-1, 1):
            beam(t, (s * .24, -.24, .0), (s * .24, .22, .46), .025, .035, WOOD, up=(1, 0, 0), e=.004)
            beam(t, (s * .21, .24, .0), (s * .21, -.22, .46), .025, .035, WOOD, up=(1, 0, 0), e=.004)
            beam(t, (s * .24, .18, .42), (s * .24, .30, .90), .025, .035, WOOD, up=(1, 0, 0), e=.004)
        for y_, z in ((-.22, .45), (.22, .45), (.20, .06)):
            t.rod((-.24, y_, z), (.24, y_, z), .012, WOOD, 5)
        t.grid(lambda u, v: (-.22 + .44 * u, -.22 + .44 * v, .46 - .045 * math.sin(math.pi * u) * math.sin(math.pi * min(1, v * .9 + .05))), 4, 4, st, thick=.008, smooth=75)
        t.grid(lambda u, v: (-.25 + .50 * u, .245 + .07 * v + .035 * math.sin(math.pi * u), .68 + .21 * v), 4, 2, st, thick=.008, back=st, smooth=75)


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


def plate_(t, x, y, z):
    with t.at(x, y, z):
        t.turn([(.06, 0), (.11, .016), (.11, .02), (.06, .008), (0, .008)], WHITE, 12, caps=False)


@prop(4.6)
def barbecue(t):
    """barbecue place, 4.2 x 2.6 m: grill made of half an oil drum with its lid open, a plank table with benches, camp chairs, and the sign of the grill master; front +X"""
    R = t.rnd
    with t.at(-1.15, .45, 0):                                            # grill
        for s in (-1, 1):
            for a in (-1, 1):
                t.rod((s * .36, a * .30, 0), (s * .36, -a * .10, .78), .018, DARK, 6)
        red = S("rust", (.34, .035, .02), wear=0)
        o = [(.30 * math.cos(math.radians(180 + 18 * i)), .30 * math.sin(math.radians(180 + 18 * i))) for i in range(11)]
        with t.at(0, 0, .92):
            t.grid(lambda u, v: (.46 - .92 * v, .30 * math.cos(math.pi * (1 + u)), .30 * math.sin(math.pi * (1 + u))), 12, 1, red, thick=.01, back=RUST.dark(.4), smooth=60)
            for s in (-1, 1):
                with t.on((s * .46, 0, 0), (0, s, 0), (0, 0, 1)):
                    t.plate(o, .012, red, e=.004, z=-.012)
            t.box(-.45, .45, -.25, .25, -.17, -.10, S("plaster", (.06, .055, .05), scale=.3, wear=0), e=0)
            for i in range(9 if t.lod == 0 else 0):
                rock(t, R.uniform(-.4, .4), R.uniform(-.2, .2), -.10, .035, S("plastic", (.45, .06, .01), 2, wear=0) if i % 2 else BLACKP, .8, 5)
            for i in range(15 if t.lod == 0 else 0):
                x = -.43 + i * .0614
                t.rod((x, -.295, .005), (x, .295, .005), .0045, STEEL, 4, caps=False)
            for y in (-.28, 0, .28):
                t.rod((-.46, y, -.003), (.46, y, -.003), .006, STEEL, 4, caps=False)
            for i in range(9):
                sausage(t, -.33 + (i % 3) * .2 + R.uniform(-.02, .02), -.18 + (i // 3) * .13, .026, 90 + R.uniform(-15, 15) if i % 4 else 30)
            # lid, folded back on hinges
            with t.at(0, .30, .01, roll=-72):
                t.grid(lambda u, v: (-.46 + .92 * u, -.30 - .30 * math.cos(math.pi * v), .30 * math.sin(math.pi * v)), 1, 12, red, thick=.01, back=RUST.dark(.45), smooth=60)
                for s in (-1, 1):
                    with t.on((s * .46, -.30, 0), (0, s, 0), (0, 0, 1)):
                        t.plate([(-a, -b) for a, b in o], .012, red, e=.004, z=-.012)
                t.tube([(-.15, -.56, .16), (-.15, -.62, .19), (.15, -.62, .19), (.15, -.56, .16)], .010, WOOD, 6)
            for s in (-1, 1):
                t.box(s * .30 - .03, s * .30 + .03, .29, .33, -.05, .03, STEEL, e=.004)
        t.box(.50, .86, -.24, .24, .88, .91, WOOD, e=.006)                 # side shelf
        beam(t, (.48, 0, .66), (.82, 0, .88), .03, .03, DARK)
        plate_(t, .68, .05, .91)
        for i in range(4):
            sausage(t, .66 + .02 * i, .02 + .025 * i, .935 + (.02 if i == 3 else 0), 20 + i * 8)
        bottle(t, .58, -.16, .91, S("plastic", (.40, .03, .02), wear=0))
        for i, x in enumerate((-.3, -.18)):                               # tongs and fork on hooks
            t.rod((x, -.325, .78), (x, -.33, .42), .007, STEEL, 4)
            t.box(x - .02, x + .02, -.335, -.325, .36, .43, STEEL, e=.003)
            t.tube([(x, -.292, .80), (x, -.33, .80), (x, -.33, .775)], .005, STEEL, 4)
    table(t, .85, .05, -6, 1.75, .74, .75, True)
    with t.at(.85, .05, .75, yaw=-6):
        for x, y in ((-.55, -.2), (-.05, -.22), (.5, .18), (.0, .2)):
            plate_(t, x, y, 0)
        sausage(t, -.05, -.22, .025, 30)
        bottle(t, .25, -.05, 0)
        bottle(t, .33, .03, 0, S("plastic", (.16, .07, .02), wear=0))
        with t.at(-.3, .05, 0):
            lantern(t)
        rock(t, .62, -.15, .05, .085, S("burlap", (.55, .33, .12), wear=0), .7, 8)   # loaf
    chair(t, -1.80, -.80, 50)
    chair(t, -.62, -1.05, -32)
    board(t, "o_grill", .95, -1.15, 1.04, 1.62, 1.72)
    crate(t, -2.0, .40, 0, .46, .34, .34, yaw=90, mark="kartoffeln")
    helmet(t, 1.35, .72, .47, yaw=60)
    t.solid([(x, y, z) for x in (-1.65, -.30) for y in (.15, .8) for z in (0, 1.2)])


FLAM = S("plastic", (.74, .12, .17), wear=0)


def flamingo(t, x, y, z, yaw=0, k=1.0):
    """inflatable flamingo ring, 1.1 m long, its neck towards +x"""
    with t.at(x, y, z, yaw=yaw, scale=k), whole(t):
        n = 16
        t.tube([(.36 * math.cos(6.2832 * i / n) * 1.12, .36 * math.sin(6.2832 * i / n), .10) for i in range(n)], .165, FLAM, 10, closed=True)
        neck = curve([(.38, 0, .16), (.50, 0, .36), (.44, 0, .62), (.36, 0, .84), (.42, 0, 1.02), (.56, 0, 1.03)], 3)
        m = len(neck) - 1
        t.tube(neck, [.125 - .060 * min(1, i / (m * .7)) for i in range(m + 1)], FLAM, 9)
        t.ball((.585, 0, 1.02), .092, FLAM, 11, squash=(1.2, .92, .95))
        t.tube([(.66, 0, 1.01), (.75, 0, .985), (.785, 0, .93)], [.055, .042, .030], WHITE.but(sl="plastic", wear=0), 7)
        t.tube([(.78, 0, .945), (.795, 0, .90), (.775, 0, .865)], [.0325, .026, .008], BLACKP, 7)
        for s in t.sides():
            t.ball((.625, .078, 1.045), .022, WHITE.but(sl="plastic", wear=0), 7)
            t.ball((.632, .094, 1.047), .012, BLACKP, 6)
            t.loft([[(px, .34 + .10 * w * c, .22 + dz + .10 * w * s_) for c, s_ in ((1, 0), (.5, .87), (-.5, .87), (-1, 0), (-.5, -.87), (.5, -.87))][::-1] for px, w, dz in ((-.42, .15, .16), (-.28, .7, .09), (-.05, 1.1, .03), (.14, .8, .0), (.22, .2, .0))], FLAM.dark(1.12), smooth=70)
        t.loft([[(px, .11 * w * math.cos(a), dz + .08 * w * math.sin(a)) for a in [j * 1.0472 for j in range(6)]] for px, w, dz in ((-.66, .2, .50), (-.56, .8, .36), (-.40, 1.1, .20))], FLAM.dark(1.12), smooth=70)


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
def flamingo_pool_b(t):
    """paddling pool of three inflated rings with a flamingo in it, two deckchairs, parasol and a diving board with a duck; 4.4 x 3 m, front +X"""
    R0 = 1.12
    with t.at(-.45, -.15, 0):
        for i, c in enumerate((S("plastic", (.05, .22, .42), wear=0), S("plastic", (.72, .70, .62), wear=0), S("plastic", (.70, .33, .02), wear=0))):
            n = 26 if t.lod == 0 else 14
            t.tube([((R0 + .012 * (i == 1)) * math.cos(6.2832 * k / n), (R0 + .012 * (i == 1)) * math.sin(6.2832 * k / n), .10 + .175 * i) for k in range(n)], .105, c, 9, closed=True)
        t.grid(lambda u, v: disc(u, v, R0 - .01, lambda p, q: .395 + .010 * math.sin(p * 9 + q * 4) * math.cos(q * 8 - p * 3)), 14, 14, POOL, smooth=70)
        flamingo(t, .12, .12, .34, -62, .95)
        duck(t, -.62, -.50, .385, 1.3, 210)
        duck(t, -.42, -.68, .385, .9, 225)
        duck(t, -.25, -.80, .385, .9, 235)
        t.solid([((R0 + .1) * math.cos(a * .7854), (R0 + .1) * math.sin(a * .7854), z) for a in range(8) for z in (0, .55)])
    deckchair(t, 1.55, .55, -38, REDC, WHITEC)
    deckchair(t, 1.35, -.75, -72, S("canvas", (.05, .17, .30), wear=0), WHITEC)
    with t.at(1.95, -.05, 0, pitch=-6):
        parasol(t, 2.35, 1.15, (S("canvas", (.60, .30, .03), wear=0), WHITEC))
    board(t, "o_schwimm", 1.05, -.75, 1.18, 1.05, 1.15, yaw=4)
    crate(t, 1.72, -1.15, 0, .46, .36, .34, yaw=10)
    with t.at(1.70, -1.15, .34):
        t.turn([(.032, 0), (.042, .12), (.038, .12), (.03, .01), (0, .01)], S("plastic", (.60, .28, .03), wear=0), 9, caps=False)
        t.rod((.0, .01, .02), (.03, .02, .19), .004, REDC, 4)
        duck(t, .14, .03, .0, .6, 120)
    with t.at(.70, -1.45, 0, yaw=75):
        boot(t)
    with t.at(.55, -1.42, 0, yaw=88):
        boot(t)


POOL = S("plastic", (.035, .25, .29), wear=0)


@prop(4.6)
def flamingo_pool(t):
    """officers' pool, 3.3 x 2.3 m, of sandbags and a tarpaulin, with a flamingo, a diving board on a drum and a deckchair; 4.6 x 2.6 m, front +X"""
    R = t.rnd
    X, Y = 1.40, .92
    path = []
    for i in range(5):
        path += [(-X + .05 + i * .68, -Y, 0), (-X + .05 + i * .68, Y, 0)]
    for i in range(3):
        path += [(-X - .18, -.56 + i * .56, 90), (X + .18, -.56 + i * .56, 90)]
    for j in range(2):                                                  # the liner hides what is above
        for x, y, a in path:
            off = .27 if j % 2 else 0
            px, py = (x + off - .13, y) if a == 0 else (x, y + off - .13)
            sack(t, px + R.uniform(-.02, .02), py + R.uniform(-.02, .02), j * .145 - .01, a, .68 if a == 0 else .56, .33, .165)
    gr = S("canvas", (.055, .15, .10), wear=0)

    def liner(u, v):                                                   # around the rim: outside fold, over the bags, down to the water
        a = 6.2832 * u
        q = (abs(math.cos(a)) ** 7 + abs(math.sin(a)) ** 7) ** (-1 / 7)
        o, z = ((.31 + .03 * math.sin(u * 50), .22 + .04 * math.sin(u * 37)), (.25, .43), (.10, .475), (-.10, .46), (-.16, .30))[round(v * 4)]
        return ((X + o) * q * math.cos(a), (Y + o) * q * math.sin(a), z + .008 * math.sin(u * 90))
    t.grid(liner, 44, 4, gr, smooth=75)
    t.grid(lambda u, v: ((X - .05) * (2 * u - 1), (Y - .05) * (2 * v - 1), .37 + .010 * math.sin(u * 19 + v * 7) * math.cos(v * 13 - u * 5)), 12, 8, POOL, smooth=70)
    flamingo(t, -.45, .10, .32, -50, 1.0)
    duck(t, .75, -.45, .36, 1.3, 200)
    # diving board on a drum
    with t.at(2.02, .25, 0):
        drum(t, S("paint", (.045, .13, .21)))
    t.box(.62, 2.42, .08, .42, .885, .925, WOOD, e=.008, solid=False)
    sack(t, 2.14, .25, .92, 90)
    board(t, "o_schwimm", 1.10, -.2, 1.34, 1.10, 1.2)
    board(t, "o_general", .42, 1.05, -1.20, .62, .7)
    deckchair(t, 2.15, -.95, -65, REDC, WHITEC)
    with t.at(1.62, -1.45, 0, yaw=80):
        boot(t)
    with t.at(1.45, -1.48, 0, yaw=95):
        boot(t)
    t.solid([(x, y, z) for x in (-1.75, 1.75) for y in (-1.15, 1.15) for z in (0, .46)])
    t.solid([(2.02 + .29 * math.cos(a * .785), .25 + .29 * math.sin(a * .785), z) for a in range(8) for z in (0, .9)])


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


def hammock(t, a, b, st, sag=.55, w=.5):
    """hammock between two points: cloth with a deep fold, cords to the rings"""
    a, b = V(a), V(b)
    d = (b - a).normalized()
    n = d.cross(V((0, 0, 1))).normalized()                                # to the right of the way from a to b
    L = (b - a).length

    def mid(q):
        return a.lerp(b, q) - V((0, 0, sag * 4 * q * (1 - q)))

    def fn(u, v):
        q = .17 + .66 * u
        k = math.sin(math.pi * u)
        s = 1 - 2 * v
        ww = w * (.42 + .58 * k ** .6)
        drop = .20 * (1 - s * s) * (.5 + .5 * k)
        return mid(q) + n * (s * ww) - V((0, 0, drop - .12)) + V((0, 0, .012 * math.sin(s * 14 + u * 5)))
    t.grid(fn, 12, 8, st, smooth=75, thick=.008, back=st.dark(.75))
    for u, e in ((0, a), (1, b)):
        t.rod(fn(u, 0), fn(u, 1), .010, WOOD, 5)
        for v in ((0, .2, .4, .6, .8, 1) if t.lod == 0 else (0, 1)):
            t.tube([fn(u, v), e.lerp(mid(.17 if u == 0 else .83), .25) + V((0, 0, .02)), e], .004, ROPE, 3)
    return fn


@prop(5.2)
def hammocks(t):
    """two hammocks between three posts under a camouflage awning, 5 x 2.2 m, 2.6 m high, with boots, lantern and a book left behind; front +X"""
    R = t.rnd
    P = ((-2.3, .15), (.05, -.25), (2.3, .20))
    for x, y in P:
        log(t, (x, y, -.1), (x + R.uniform(-.04, .04), y, 2.45), .075, OLDWOOD, 9, .06)
        for z in (1.50, 2.36):
            with t.at(x, y, z):
                t.turn([(.076, -.035), (.088, -.015), (.088, .015), (.076, .035)], ROPE, 9)
    hammock(t, (-2.22, .14, 1.50), (-.03, -.23, 1.50), S("canvas", (.50, .13, .04), wear=0), .52, .46)
    f = hammock(t, (.13, -.24, 1.50), (2.22, .19, 1.50), S("canvas", (.10, .20, .19), wear=0), .50, .46)
    # somebody's cushion, hat and book
    p = f(.22, .5)
    sack(t, p.x, p.y, p.z + .01, 10, .42, .28, .13, WHITEC, 0)
    p = f(.55, .5)
    with t.at(p.x, p.y, p.z + .01, yaw=30):
        t.box(-.11, .0, -.08, .08, .0, .012, RED, e=.003)
        t.box(.0, .11, -.08, .08, .0, .012, RED, e=.003)

    def sail(u, v):                                                     # awning: high in the middle, its corners drawn down
        x, y = -2.55 + 5.1 * u, -1.15 + 2.3 * v
        r = abs(2 * v - 1)
        z = 2.47 - .52 * r ** 1.3 - .10 * math.sin(math.pi * min(1, min(abs(x - q[0]) for q in P) / 1.17)) * (1 - r * .5) + .012 * math.sin(x * 9 + y * 6)
        bite = .16 * math.sin(math.pi * ((x + 2.55) / 2.55 % 1)) * r ** 4
        return (x, y - math.copysign(bite, y), z)
    t.grid(sail, 24, 10, CAMOC, smooth=75, thick=.008, back=CAMOC.dark(.7))
    for x in (-2.55, 0, 2.55):
        for s in (-1, 1):
            e = V(sail((x + 2.55) / 5.1, (s + 1) / 2))
            g = V((x * 1.08, s * 1.85, .0))
            t.tube([e, g + V((0, 0, .08))], .006, ROPE, 4)
            log(t, g + V((0, s * .03, .14)), g - V((0, s * .02, .08)), .018, OLDWOOD, 5)
    with t.at(.05, -.34, 1.10):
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
    helmet(t, -2.3, .15, 2.45, pitch=8)
    for x, y in P:
        t.solid([(x + a, y + b, z) for a in (-.08, .08) for b in (-.08, .08) for z in (0, 2.4)])


def gnome(t, x, y, z, yaw=0, k=1.0, coat=(.08, .11, .05), arm="side", beard=.60, belly=1.0):
    """garden gnome, .62 m high, with a steel helmet, facing -y; arm: side, salute, rifle (a broom), flag"""
    st, skin = S("paint", coat, wear=0), SKIN
    wh = S("plaster", (beard, beard * .97, beard * .88), wear=0)
    with t.at(x, y, z, yaw=yaw, scale=k), whole(t):
        if t.lod == 2:
            t.turn([(.10, 0), (.135, .20), (.07, .42)], st, 14, caps=False)
            t.turn([(.10, .40), (.13, .47), (0, .63)], OLIVE, 14, caps=False)
            t.poly([(-.08, -.115, .40), (0, -.155, .20), (.08, -.115, .40)], wh)
            return
        for s in (-1, 1):                                               # boots, trousers
            t.ball((s * .055, -.030, .030), .055, BLACKP, 6, squash=(.85, 1.35, .62))
            t.rod((s * .055, .0, .04), (s * .050, .0, .16), .050, KHAKI.but(sl="paint"), 7, r2=.058, caps=False)
        with t.at(0, 0, 0, scale=(belly, belly, 1)):
            t.turn([(.095, .125), (.130, .17), (.130, .24), (.108, .32), (.055, .385)], st, 9, caps=False, smooth=70)
            t.turn([(.137, .205), (.137, .245)], LEATHER, 9, caps=False)
        t.box(-.022, .022, -.143 * belly, -.13 * belly, .203, .247, YELLOW, e=0)
        t.ball((0, -.005, .435), .078, skin, 7)
        t.ball((0, -.085, .430), .022, S("plastic", (.62, .22, .13), wear=0), 5)
        for s in (-1, 1):
            t.box(s * .030 - .008, s * .030 + .008, -.084, -.068, .442, .462, BLACKP, e=0)
        t.loft([[(wx * math.cos(a), -.040 - dy + wy * math.sin(a), zz) for a in [j * 1.0472 for j in range(6)]] for zz, wx, wy, dy in ((.205, .008, .008, .092), (.28, .052, .030, .088), (.35, .078, .046, .056), (.405, .074, .046, .030), (.425, .05, .03, .028))], wh, smooth=75)
        t.ball((0, -.088, .405), .026, wh, 6, squash=(1.7, .6, .5))       # moustache
        with t.at(0, 0, .462, scale=(.72, .80, .72)):
            t.turn([(.10, .0), (.160, -.010), (.137, .016), (.126, .080), (.075, .148), (0, .165)], OLIVE, 9, caps=False)
        arms = {"side": ((.155, -.02, .16), (.155, -.02, .16)), "salute": ((.155, -.02, .16), (.095, -.085, .495)), "rifle": ((.155, -.02, .16), (.115, -.115, .27)), "flag": ((.155, -.02, .16), (.13, -.13, .30))}[arm]
        for s, h in zip((1, -1), arms):
            e = (s * .165, .01, .26) if h[2] < .2 else (s * .205, -.03, .375) if h[2] > .4 else (s * .175, -.03, .25)
            q = [(s * .080, 0, .345), e, (s * h[0], h[1], h[2])]
            t.tube(curve(q, 2) if h[2] > .4 else q, [.038, .040, .036, .032, .026] if h[2] > .4 else [.036, .036, .028], st, 5)
            t.ball((s * h[0], h[1], h[2]), .030, skin, 5)
        if arm == "rifle":                                               # a broom, shouldered
            t.rod((-.12, -.13, .22), (-.125, .02, .62), .010, WOOD, 5)
            t.rod((-.125, .015, .60), (-.13, .055, .73), .022, BURLAP.but(col=(.5, .33, .10)), 6, r2=.05)


@prop(3.6)
def garden_gnomes(t):
    """parade of nine garden gnomes with steel helmets before their sergeant, on a small gravel square with whitewashed stones; 3.2 x 2 m, front +X"""
    R = t.rnd
    t.grid(lambda u, v: (-1.50 + 3 * u, -.85 + 1.7 * v, (.035 if .01 < u < .99 and .01 < v < .99 else -.03) + .006 * math.sin(u * 31) * math.sin(v * 23)), 10, 6, SANDY)
    if t.lod == 2:
        for a, b, c, d in ((-1.55, 1.55, .80, .92), (-1.55, -.5, -.92, -.80), (.6, 1.55, -.92, -.80), (-1.56, -1.44, -.8, .8), (1.44, 1.56, -.8, .8)):
            t.box(a, b, c, d, -.02, .09, LIME, skip="b", solid=False)
    with whole(t) if t.lod < 2 else contextlib.nullcontext():
        for i in range(12 if t.lod < 2 else 0):
            for y in (-.86, .86):
                if not (y < 0 and 4 <= i <= 7):
                    rock(t, -1.5 + 3 * i / 11, y, .02, .095 * R.uniform(.85, 1.1), LIME, .85, 5)
        for i in range(1, 6 if t.lod < 2 else 1):
            for x in (-1.5, 1.5):
                rock(t, x, -.86 + 1.72 * i / 6, .02, .095 * R.uniform(.85, 1.1), LIME, .85, 5)
    coats = ((.08, .11, .05), (.08, .11, .05), (.08, .11, .05), (.08, .11, .05), (.30, .035, .025))
    for j in range(2):
        for i in range(4):
            dx = R.uniform(-.015, .015)
            odd = (j, i) == (0, 3)
            gnome(t, -.95 + i * .47 + dx, .05 + j * .48 + (-.07 if odd else 0), .035, R.uniform(-4, 4) + (38 if odd else 0), R.uniform(.92, 1.03), coats[4] if (j, i) == (1, 1) else coats[i], "rifle" if not odd else "side", R.uniform(.42, .66), R.uniform(.95, 1.12))
    crate(t, .10 - .35, -.57, .03, .36, .26, .16, yaw=3, mark=None, handles=False)
    gnome(t, .10 - .35, -.57, .19, 180, 1.18, (.045, .07, .13), "salute", .66, 1.22)
    log(t, (1.15, .15, -.05), (1.15, .15, 1.75), .022, WHITE.but(sl="painted_wood"), 7)           # flagpole with somebody's sock
    t.ball((1.15, .15, 1.77), .035, YELLOW, 8)
    wash(t, "pants", .93, .15, 1.68, REDC, .62, 1.0, .05, WHITE.but(sl="canvas"))
    t.tube([(1.15, .15, 1.70), (.74, .15, 1.685)], .004, ROPE, 4)
    gnome(t, 1.15, -.18, .035, -20, .95, coats[0], "salute", .5)
    board(t, "o_zwerge", .80, .72, -.98, .34, .42, yaw=-4)
    t.solid([(x, y, z) for x in (-1.2, .7) for y in (-.15, .75) for z in (0, .66)])
    t.solid([(x, y, z) for x in (-.45, -.05) for y in (-.75, -.4) for z in (0, .85)])
    t.solid([(x, y, z) for x in (1.0, 1.3) for y in (-.35, .2) for z in (0, .66)])


@prop(3.0)
def garden_gnomes_b(t):
    """gnomes guarding a little fort of sandbags with a stove pipe as a gun and a mushroom as a parasol; 2.4 x 1.6 m, front +X"""
    if t.lod == 2:
        t.tube([(.9 * math.cos(math.radians(a)), .2 + .8 * math.sin(math.radians(a)), .10) for a in (200, 235, 270, 305, 340)], .15, BURLAP, 9)
    for j in range(2 if t.lod < 2 else 0):
        for i in range(7 - j):
            a = math.radians(200 + (i + .5 * j) * 140 / 6)
            sack(t, .9 * math.cos(a), .2 + .8 * math.sin(a), j * .11, math.degrees(a) + 90, .40, .22, .125)
    t.rod((0, .12, .325), (.0, -.95, .46), .055, DARK, 12)
    for x in (-.15, .15) if t.lod < 2 else ():                          # wheels of a handcart
        with t.at(x, -.02, .20):
            t.turn([(.16, -.02), (.20, -.02), (.20, .02), (.16, .02), (.16, -.02)], DARK, 14, axis="x", caps=False, smooth=30)
            for k in range(5):
                t.rod((0, 0, 0), (0, .17 * math.cos(k * 1.257), .17 * math.sin(k * 1.257)), .012, WOOD, 4, caps=False)
    t.rod((-.20, -.02, .20), (.20, -.02, .20), .02, DARK, 6)
    beam(t, (0, -.10, .26), (0, .62, .02), .06, .05, OLDWOOD)
    t.box(-.05, .05, -.08, .05, .20, .30, OLDWOOD, e=.006)
    gnome(t, -.35, .15, 0, 20, 1.0, arm="salute")
    gnome(t, .35, .25, 0, -10, 1.05, (.30, .035, .025))
    gnome(t, .75, .75, 0, 30, .9, arm="rifle")
    with t.at(.08, .62, 0):
        t.turn([(.07, 0), (.05, .3), (.055, .85)], WHITE.but(sl="plaster"), 10)
    with t.at(.08, .62, .8):
        t.turn([(.05, 0), (.46, .0), (.42, .14), (.25, .26), (0, .31)] if t.lod < 2 else [(.0, .02), (.46, .0), (.32, .22), (0, .31)], RED, 20)
    t.solid([(x, y, z) for x in (-1.0, 1.0) for y in (-.65, -.1) for z in (0, .26)])
    t.solid([(x, y, z) for x in (-.5, .9) for y in (-.1, .9) for z in (0, .66)])


def hen(t, x, y, z, yaw=0, st=S("plastic", (.55, .50, .40), wear=0), cock=False, peck=0, k=1.0):
    """hen, or a cock with sickle feathers, facing local +x"""
    comb, beak = S("plastic", (.50, .02, .015), wear=0), S("plastic", (.60, .33, .05), wear=0)
    k *= 1.25 if cock else 1
    with t.at(x, y, z, yaw=yaw, scale=k), whole(t):
        if t.lod == 2:
            t.rod((-.30 if cock else -.22, 0, .27), (.06, 0, .19), .06, st.dark(.6), 12, r2=.10)
            t.rod((.04, 0, .19), (.14, 0, .42), .09, st, 12, r2=.04)
            t.rod((0, 0, 0), (0, 0, .15), .015, beak, 4, caps=False)
            return
        for s in (-1, 1):
            t.rod((.0, s * .035, .0), (-.01, s * .035, .12), .007, beak, 4, caps=False)
            t.box(-.02, .05, s * .035 - .02, s * .035 + .02, 0, .007, beak, e=0)
        with t.at(0, 0, .18, pitch=peck):
            def ring(px, r, dz, w=.85):
                return [(px, r * w * math.cos(a), dz + r * math.sin(a)) for a in [j * math.pi / 4 for j in range(8)]]
            t.loft([ring(-.20, .03, .10, .5), ring(-.15, .065, .06), ring(-.06, .10, .0), ring(.05, .098, .0), ring(.11, .070, .05), ring(.135, .042, .11), ring(.145, .036, .16), ring(.165, .030, .185), ring(.18, .012, .185)], st, smooth=80)
            t.rod((.172, 0, .178), (.215, 0, .165), .014, beak, 5, r2=.003)
            t.prism([(.125, .19), (.185, .205), (.192, .235), (.17, .222), (.160, .25), (.145, .225), (.122, .242)], -.007, .007, comb, e=0)
            t.ball((.18, 0, .140), .016, comb, 5, squash=(.7, .8, 1.4))
            for s in t.sides():
                t.ball((-.02, .080, .015), .075, st.dark(.72), 7, squash=(1.35, .35, .8))
                t.ball((.166, .026, .192), .006, BLACKP, 4)
            if cock:
                g = S("plastic", (.03, .08, .055), wear=0)
                for i in range(5):
                    b = (i - 2) * .022
                    t.tube([(-.14, b * .5, .08), (-.24, b, .22 - .02 * abs(i - 2)), (-.33, b * 1.5, .21 - .03 * i), (-.38, b * 2, .10 - .03 * i)], [.022, .024, .018, .004], g if i % 2 else st.dark(.5), 5)
            else:
                t.loft([[(-.16, a, b) for a, b in ((.028, .07), (-.028, .07), (-.02, .11), (.02, .11))], [(-.25, a, b) for a, b in ((.012, .15), (-.012, .15), (-.008, .19), (.008, .19))]], st.dark(.72), smooth=30)


def mesh_fence(t, a, b, h, step=.10):
    """wire netting between two points on the ground, slanted wires"""
    a, b = V(a), V(b)
    L = (b - a).length
    d = (b - a) / L
    st = STEEL.but(col=(.42, .43, .42))
    if t.lod == 2:
        return
    for z in (.04, h):
        t.rod(a + V((0, 0, z)), b + V((0, 0, z)), .004, st, 4, caps=False)
    if t.lod:
        return
    n = int((L + h) / step)
    for i in range(1, n):
        for s in (0, 1):
            x0, z0, x1, z1 = i * step, .0, i * step - h, h
            if x0 > L:
                z0, x0 = x0 - L, L
            if x1 < 0:
                z1, x1 = h + x1, 0
            if s:
                x0, x1 = L - x0, L - x1
            p, q = a + d * x0 + V((0, 0, z0)), a + d * x1 + V((0, 0, z1))
            if (q - p).length > .03:
                w = .0022
                o = d.cross(V((0, 0, 1))) * (.002 if s else -.002)
                e = (q - p).normalized().cross(d.cross(V((0, 0, 1)))) * w
                f = [p + o - e, q + o - e, q + o + e, p + o + e]
                t.poly(f, st)
                t.poly(f[::-1], st)


@prop(4.2)
def chicken_coop(t):
    """chicken coop on legs with a ladder and a run of wire, 4 x 1.7 m, 1.9 m high; five hens, a cock on the roof who is the reason for the sign; front +X"""
    R = t.rnd
    wl = S("painted_wood", (.38, .06, .035), wear=0)
    with t.at(-1.05, .15, 0):
        for x in (-.62, .62):
            for y in (-.48, .48):
                t.box(x - .035, x + .035, y - .035, y + .035, -.05, .55, OLDWOOD, e=.006)
        t.box(-.72, .72, -.58, .58, .50, .55, OLDWOOD, e=.006, solid=False)
        # front with the hatch, sides, back: boards
        xs = [-.68 + i * .136 for i in range(11)]
        if t.lod == 2:
            t.box(-.68, .68, -.55, .55, .55, 1.20, wl, skip="b", solid=False)
            for s in (-1, 1):
                with t.on((s * .68, 0, 0), (0, s, 0), (0, 0, 1)):
                    t.poly([(-.55, 1.2, 0), (.55, 1.2, 0), (0, 1.62, 0)], wl)
            t.box(-.40, .0, -.56, -.55, .56, .98, BLACKP, solid=False)
        for i, (a, b) in enumerate(zip(xs[:-1], xs[1:])) if t.lod < 2 else ():
            for y, s in ((-.55, -1), (.53, 1)):
                hole = s < 0 and 2 <= i <= 4
                z0 = .96 if hole else .55
                if s < 0 and 6 <= i <= 8:                                # window
                    t.box(a + .002, b - .002, y, y + .022, .55, .78, wl.dark(R.uniform(.8, 1.15)), e=0, solid=False)
                    z0 = 1.08
                t.box(a + .002, b - .002, y, y + .022, z0, 1.20, wl.dark(R.uniform(.8, 1.15)), e=0, solid=False)
        t.box(-.66, .66, -.50, -.48, .56, 1.15, BLACKP.but(shade=.35), e=0, solid=False)
        for s in (-1, 1):
            with t.on((s * .68, 0, 0), (0, s, 0), (0, 0, 1)):
                for i in range(8 if t.lod < 2 else 0):
                    a, b = -.55 + i * .1375, -.55 + (i + 1) * .1375
                    f = lambda q: 1.20 + (.55 - abs(q)) * .76                 # noqa: E731
                    t.plate([(a + .002, .55), (b - .002, .55), (b - .002, f(b)), (a + .002, f(a))], .02, wl.dark(R.uniform(.8, 1.15)), e=.004)
        for x0, x1, z0, z1 in () if t.lod == 2 else ((-.43, -.39, .55, .98), (.0, .04, .55, .98), (-.43, .04, .96, 1.0), (.10, .14, .76, 1.10), (.52, .56, .76, 1.10), (.10, .56, .76, .80), (.10, .56, 1.07, 1.11)):
            t.box(x0, x1, -.575, -.55, z0, z1, WHITE.but(sl="painted_wood"), e=.004, solid=False)
        t.grid(lambda u, v: (.14 + .17 * u + .012 * math.sin(v * 9), -.535, .80 + .27 * v), 4, 2, REDC.but(col=(.62, .58, .5)), smooth=70)  # curtain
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
    hen(t, -.75, .12, 1.668, -100, S("plastic", (.36, .10, .02), wear=0), True)
    # run
    C = [(-1.75, -1.40), (2.0, -1.40), (2.0, .75), (-.33, .75)]
    for x, y in (*C, (-.5, -1.40), (.75, -1.40), (2.0, -.35), (.85, .75), (-1.75, -.45)):
        log(t, (x, y, -.1), (x, y, .98), .028, OLDWOOD, 6)
    for a, b in (((-1.75, -.45), (-1.75, -1.40)), ((-1.75, -1.40), (-.5, -1.40)), ((-.5, -1.40), (.75, -1.40)), ((.75, -1.40), (2.0, -1.40)), ((2.0, -1.40), (2.0, -.35)), ((2.0, -.35), (2.0, .75)), ((2.0, .75), (.85, .75)), ((.85, .75), (-.33, .75))):
        mesh_fence(t, (*a, 0), (*b, 0), .88, .125)
    board(t, "b_hunde", .92, 1.38, -1.445, .72)
    for i, (x, y, a, p) in enumerate(((.35, -.75, 200, 40), (.95, -.1, 60, 0), (1.45, -.85, 150, 45), (.15, .2, 300, 0))):
        hen(t, x, y, 0, a, (S("plastic", (.55, .50, .40), wear=0), S("plastic", (.30, .12, .04), wear=0))[i % 2], False, p)
    helmet(t, 1.0, -.62, .025, OLIVE, 1.0, roll=180)                     # feeding bowl
    for i in range(3):
        t.ball((.55 + .07 * i, .45 + .03 * (i % 2), .03), .028, WHITE.but(sl="plastic", wear=0), 7, squash=(1.25, 1, 1))
    t.solid([(-1.75, -1.42, 0), (2.0, -1.42, 0), (2, -1.38, 0), (-1.75, -1.38, 0), (-1.75, -1.42, 1), (2.0, -1.42, 1), (2, -1.38, 1), (-1.75, -1.38, 1)])
    t.solid([(x, y, z) for x in (1.98, 2.02) for y in (-1.4, .75) for z in (0, 1)])
    t.solid([(x, y, z) for x in (-.33, 2) for y in (.73, .77) for z in (0, 1)])


@prop(3.2)
def chicken_coop_b(t):
    """hen house made of an old aircraft fuel tank on trestles, with portholes as nests, perches and a ladder; 2.8 x 1.4 m, front +X"""
    o = [(.03, -1.27), (.14, -1.23), (.29, -1.11), (.42, -.90), (.50, -.66), (.52, -.45), (.52, .45), (.50, .66), (.42, .90), (.29, 1.11), (.14, 1.23), (.03, 1.27)]
    with t.at(0, .1, 1.05):
        t.turn(o, S("paint", OLIVE.col, 1), 20, axis="x")
        for x in (-.55, 0, .55):
            if t.lod == 2:
                with t.on((x, -.512, .05), (1, 0, 0), (0, 0, 1)):
                    t.turn([(.15, .02), (0, .02)][::-1], BLACKP.but(shade=.3), 14, caps=False)
                continue
            t.turn([(.515, x - .22), (.525, x - .215), (.525, x - .20), (.515, x - .195)], DARK, 20, axis="x", caps=False)
            with t.on((x, -.50, .05), (1, 0, 0), (0, 0, 1)):
                t.turn([(0, .025), (.13, .025)][::-1], BLACKP.but(shade=.3), 14, caps=False)
                t.turn([(.13, .0), (.13, .04), (.16, .04), (.16, .0)][::-1], STEEL, 14, caps=False)
    for x in (-.7, .7):
        for s in (-1, 1):
            beam(t, (x, .1 + s * .6, -.05), (x, .1 + s * .25, .72), .07, .07, OLDWOOD, up=(1, 0, 0))
        beam(t, (x, -.45, .60), (x, .65, .60), .07, .08, OLDWOOD)
    t.box(-1.0, 1.0, -.72, -.42, .86, .89, WOOD, e=.005)
    beam(t, (.3, -.70, .88), (.3, -1.5, .01), .24, .022, WOOD)
    board(t, "b_hunde", .9, 0, -.50, 1.62)
    hen(t, -.5, -.58, .89, -80)
    hen(t, .1, .1, 1.57, -110, S("plastic", (.36, .10, .02), wear=0), True)
    hen(t, .9, -1.1, 0, 200, peck=40)
    t.solid([(x, y, z) for x in (-1.0, 1.0) for y in (-.72, .65) for z in (.55, .9)])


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


