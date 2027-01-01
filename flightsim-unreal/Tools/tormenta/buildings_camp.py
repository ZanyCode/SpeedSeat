"""Buildings of the camp: Nissen hut, hospital tent, wash house, command post, radio station, field post office, beach bar. Each brings its surroundings with it."""
import math

from kit import (BLACKP, BLOCK, BURLAP, CANVAS, CONC, CORR, CORRG, DARK, EARTH, GREY, LAMP, LAMPR, OLIVE, PANE, PLAST, PLY, RED, RUBBER, S, STEEL, V, WHITE,
                 WOOD, WOODP, YELLOW, model, rect, soften)
from vehicles_wheeled import stamp

ROPE = S("burlap", (.52, .44, .30), wear=0)
CREAM = S("painted_wood", (.62, .54, .38), wear=0)
TEAL = S("painted_wood", (.10, .26, .25), wear=0)
GREENW = S("painted_wood", (.085, .115, .055), wear=0)
OCHREW = S("painted_wood", (.50, .33, .13), wear=0)
LEAF = S("plastic", (.075, .145, .035), wear=0)
STRAW = S("plastic", (.34, .27, .11), wear=0)
FLOWER = S("plastic", (.55, .07, .03), wear=0)
LINEN = S("canvas", (.66, .64, .57), wear=0)
CUSHION = S("canvas", (.10, .24, .26), wear=0)
OCHRE = S("canvas", (.55, .40, .14), wear=0)
ENAMEL = S("paint", (.62, .62, .56), wear=.7)
BRASS = S("steel", (.50, .33, .12), wear=0)
CORRF = S("corr", (.235, .285, .175), wear=0)          # faded green sheets


WALLP = S("painted_wood", (.60, .57, .46), wear=0)     # whitewashed boards inside
LEADF = S("steel", (.24, .25, .26), wear=0)            # lead and zinc


# ---------------------------------------------------------------- tools
def rod(t, *a, **k):
    t.rod(*a, **k)


def tube(t, *a, **k):
    t.tube(*a, **k)


def face(t, x, y, z=0.0, yaw=0):
    """frame of a wall that looks towards yaw: x to the right as seen from outside, y up, z outwards"""
    a = math.radians(yaw)
    return t.on((x, y, z), (-math.sin(a), math.cos(a), 0), (0, 0, 1))


def block(t, x0, x1, y0, y1, z0, z1):
    t.solid([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])


def arcs(cx, cy, r, a0, a1, n):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def sheet(t, a, b, c, d, st, sag=0.0, th=.005, amp=.011):
    """corrugated sheets: outside through a b c d (counter-clockwise), the ribs run from a to d. In LOD 0 the waves are real, in step with the texture"""
    a, b, c, d = V(a), V(b), V(c), V(d)
    n = (b - a).cross(d - a).normalized()
    W, L = (b - a).length, (d - a).length
    N = max(1, round(W / .076))
    m = N * 4 if t.lod == 0 else 1
    k = (3 if t.lod < 2 else 1) if sag else 1
    amp, th = (amp, th) if t.lod == 0 else (0, .022)

    def P(i, j, o):
        u, v = i / m, j / k
        return (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v + n * (amp * (1, 0, -1, 0)[i % 4] + o - sag * 4 * v * (1 - v))
    t.begin()
    o = t.rnd.randrange(24) / 24
    for i in range(m):
        uu = (i / m * N / 24 + o, (i + 1) / m * N / 24 + o)
        for j in range(k):
            vv = (j / k * L / 1.824, (j + 1) / k * L / 1.824)
            q = [P(i, j, 0), P(i + 1, j, 0), P(i + 1, j + 1, 0), P(i, j + 1, 0)]
            uv = [(uu[0], vv[0]), (uu[1], vv[0]), (uu[1], vv[1]), (uu[0], vv[1])]
            t.poly(q, st, uv=uv, smooth=75)
            t.poly([P(i, j + 1, -th), P(i + 1, j + 1, -th), P(i + 1, j, -th), P(i, j, -th)], st.dark(.8), uv=[uv[3], uv[2], uv[1], uv[0]], smooth=75)
        t.poly([P(i, 0, -th), P(i + 1, 0, -th), P(i + 1, 0, 0), P(i, 0, 0)], st)
        t.poly([P(i + 1, k, -th), P(i, k, -th), P(i, k, 0), P(i + 1, k, 0)], st)
    for j in range(k):
        t.poly([P(0, j + 1, -th), P(0, j, -th), P(0, j, 0), P(0, j + 1, 0)], st)
        t.poly([P(m, j, -th), P(m, j + 1, -th), P(m, j + 1, 0), P(m, j, 0)], st)
    t.end()


def wave(x, y):
    """smooth irregular waves of about one metre, -1 to 1"""
    h = lambda i, j: (math.sin(i * 127.1 + j * 311.7) * 43758.5453) % 1 * 2 - 1      # noqa: E731
    i, j = math.floor(x), math.floor(y)
    a, b = soft(0, 1, x - i), soft(0, 1, y - j)
    return (h(i, j) * (1 - a) + h(i + 1, j) * a) * (1 - b) + (h(i, j + 1) * (1 - a) + h(i + 1, j + 1) * a) * b


def room(t, x, y, w, h, z, st, d=.28, side=.12):
    """what one sees through a window: a lit wall, two curtains, something on the sill"""
    t.box(x - w / 2 - side, x + w / 2 + side, y - h / 2 - .06, y + h / 2 + .06, z - d - .03, z - d, PLAST.but(col=(.50, .38, .22)), e=0)
    k = t.rnd.uniform(.26, .36)
    for s in (-1, 1):
        ph = t.rnd.uniform(0, 6)
        def fn(u, v, s=s, ph=ph, k=k * t.rnd.uniform(.8, 1.15)):
            pull = .55 + .45 * abs(v - .35) / .65
            return (x + s * (w / 2 - .01) - s * w * k * pull * (1 - u if s > 0 else u), y - h / 2 + .03 + (h - .05) * v, z - .075 + .022 * math.sin(u * 15 + ph) * (1.2 - .5 * v))
        t.grid(fn, 8, 3, st, smooth=75)
        rod(t, (x + s * w * (.5 - k * .5), y - h * .15 - .012, z - .045), (x + s * w * (.5 - k * .5), y - h * .15 + .012, z - .045), .015, ROPE, 5)
    q = x + w * t.rnd.uniform(-.14, .14)
    with t.on((q, y - h / 2, z - d * .55), (1, 0, 0), (0, 0, -1)):
        kind = t.rnd.randrange(3)
        if kind == 0:
            bottle(t, 0, 0, 0), mug(t, .11, 0, 0, RED)
        elif kind == 1:                                            # cactus in a tin
            t.turn([(.05, 0), (.055, .09), (0, .085)], S("rust", (.30, .08, .04), wear=0), 10)
            t.ball((0, 0, .18), .055, LEAF, 9, squash=(1, 1, 1.9)), t.ball((.06, 0, .21), .028, LEAF, 7, squash=(1, 1, 1.5))
        else:
            coconut(t, 0, 0, 0), mug(t, -.15, 0, 0)


def window(t, x, y, w, h, nx=2, ny=2, st=GREENW, z=-.05, sill=CONC, pane=PANE, curtain=None):
    """window in a hole of a wall, in the frame of the wall (centre x, y); curtain: cloth of the curtains of a room behind it"""
    if t.lod == 2:
        t.keep = True
        t.box(x - w / 2, x + w / 2, y - h / 2, y + h / 2, 0, .02, pane, e=0, skip="b")
        t.keep = False
        return
    if curtain and t.lod == 0:
        room(t, x, y, w, h, z, curtain)
    else:
        t.box(x - w / 2, x + w / 2, y - h / 2, y + h / 2, z - .03, z - .012, pane, e=0, skip="b")
    f, b = .055, .03
    hs = []
    for i in range(nx):
        for j in range(ny):
            pw, ph = (w - 2 * f - (nx - 1) * b) / nx, (h - 2 * f - (ny - 1) * b) / ny
            x0, y0 = x - w / 2 + f + i * (pw + b), y - h / 2 + f + j * (ph + b)
            hs.append(rect(x0, x0 + pw, y0, y0 + ph))
    t.plate(rect(x - w / 2, x + w / 2, y - h / 2, y + h / 2), .045, st, e=.006, z=z - .012, holes=hs, back=False)
    if sill:
        t.box(x - w / 2 - .06, x + w / 2 + .06, y - h / 2 - .06, y - h / 2, -.02, .07, sill, e=.01)


def casing(t, x, y, w, h, st, b=.09, d=.022):
    """boards round a hole in a wall"""
    t.box(x - w / 2 - b, x + w / 2 + b, y + h / 2, y + h / 2 + b, 0, d + .008, st, e=.005)
    for s in (-1, 1):
        q = sorted((x + s * w / 2, x + s * (w / 2 + b)))
        t.box(*q, y - h / 2, y + h / 2, 0, d, st, e=.005)


def door(t, x, y=0.0, w=.95, h=2.05, st=GREENW, frame=WOOD, z=0.0, swing=0, steel=False):
    """plank or steel door in the frame of a wall, hinges on the left; swing: degrees it stands open outwards"""
    t.box(x - w / 2 - .07, x - w / 2, y, y + h + .07, z - .10, z + .035, frame, e=.008)
    t.box(x + w / 2, x + w / 2 + .07, y, y + h + .07, z - .10, z + .035, frame, e=.008)
    t.box(x - w / 2, x + w / 2, y + h, y + h + .07, z - .10, z + .035, frame, e=.008)
    with t.at(x - w / 2, y + .02, z, pitch=-swing):
        if steel:
            t.plate(rect(.006, w - .006, 0, h - .03), .05, st, e=.008, z=-.045)
            for q in (.22, .78):
                t.plate(rect(.12, w - .12, h * q - .30, h * q + .30, .04), .010, st, e=.008, z=.005, back=False)
        else:
            n = 6 if t.lod == 0 else 1
            for i in range(n):
                t.box(.006 + (w - .012) * i / n, .006 + (w - .012) * (i + 1) / n - (.005 if n > 1 else 0), 0, h - .03, -.045, t.rnd.uniform(-.003, .003), st, e=.005)
            for q in (.14, .84):
                t.box(.03, w - .03, h * q - .06, h * q + .06, .0, .026, st, e=.006)
        for q in (.14, .84):
            t.box(.0, .34, h * q - .022, h * q + .022, .026, .034, DARK, e=.003)
            rod(t, (0, h * q - .06, .025), (0, h * q + .06, .025), .016, DARK, 7)
        t.box(w - .13, w - .07, h * .47, h * .47 + .16, .002, .010, DARK, e=.002)
        tube(t, [(w - .10, h * .50, .005), (w - .10, h * .50, .06), (w - .21, h * .50, .06)], .010, STEEL, 6, bend=.02)


def staves(t, prof, n, st, arc=360):
    """barrel of upright boards; prof = [(radius, height)]"""
    t.begin()
    n = (n, max(8, n // 2), 8)[t.lod]
    if max(p[0] for p in prof) > .28:
        t.solid([(p[0] * math.cos(a * .785), p[0] * math.sin(a * .785), p[1]) for p in (prof[0], prof[-1], max(prof)) for a in range(8)])
    for i in range(n):
        a, b = math.radians(arc * i / n), math.radians(arc * (i + 1) / n)
        g, sd = t.rnd.uniform(.90, 1.04), t.rnd.random()
        s = st.but(shade=st.shade * min(1, g))
        for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
            q = [(r0 * math.cos(a), r0 * math.sin(a), z0), (r0 * math.cos(b), r0 * math.sin(b), z0), (r1 * math.cos(b), r1 * math.sin(b), z1), (r1 * math.cos(a), r1 * math.sin(a), z1)]
            if r1 > 1e-4:
                t.poly(q, s, grain=(0, 0, 1) if abs(z1 - z0) > .02 else None, seed=sd)
            else:
                t.poly(q[:3], s, seed=sd)
    t.end()


def hoop(t, r, z, h=.035, st=DARK, n=16, lock=False):
    """iron hoop round a barrel of n staves, lies flat on them; lock: screw clamp"""
    n = (n, max(8, n // 2), 8)[t.lod]
    P = [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    with t.at(0, 0, z - h / 2):
        t.loft([[(x * k, y * k, zz) for x, y in P] for k, zz in ((1 - .01 / r, 0), (1 + .007 / r, 0), (1 + .007 / r, h), (1 - .01 / r, h))], st, smooth=40, caps=(False, False))
        if lock:
            for s in (-1, 1):
                t.box(r + .0, r + .035, s * .05 - .012, s * .05 + .012, -.006, h + .006, st, e=.003)
            rod(t, (r + .020, -.085, h / 2), (r + .020, .085, h / 2), .008, STEEL, 6)


def butt(t, x, y, h=.92, r=.30, z=0.0):
    """rain butt with water in it and a tin mug on the rim"""
    with t.at(x, y, z):
        staves(t, [(r * .86, 0), (r * .97, h * .25), (r, h * .5), (r * .97, h * .75), (r * .88, h), (r * .88 - .025, h), (r * .88 - .025, h - .09)], 16, WOOD)
        t.turn([(r * .88, h - .095), (0, h - .095)][::-1], S("plastic", (.05, .07, .06), 3, wear=0), 16, caps=False, smooth=0) if t.lod else t.poly([(r * .87 * math.cos(a * .3927), r * .87 * math.sin(a * .3927), h - .07) for a in range(16)], S("plastic", (.05, .07, .06), 3, wear=0))
        for q, k in ((.10, .915), (.33, .99), (.67, .99), (.90, .93)):
            hoop(t, r * k, h * q)


def gutter(t, a, b, r=.06, down=None, st=None):
    """half-round gutter from a to b with brackets; down: points of the pipe that follows from b"""
    st = st or S("steel", (.34, .35, .33), wear=0)
    a, b = V(a), V(b)
    L = (b - a).length
    with t.on(a, b - a, V((0, 0, 1)).cross(b - a)):
        t.turn([(r, 0), (r, L), (r - .006, L), (r - .006, 0)], st, 20, axis="x", arc=(180, 360), caps=False)
        for s in (-1, 1):
            rod(t, (0, s * (r - .002), .002), (L, s * (r - .002), .002), .007, st, 5)
        for x in (.004, L - .010):
            t.turn([(0, x), (r, x), (r, x + .006), (0, x + .006)], st, 20, axis="x", arc=(180, 360), caps=False)
        for i in range(int(L / .9) + 1 if t.lod == 0 else 0):
            x = .1 + (L - .2) * i / int(L / .9)
            tube(t, [(x, r + .008, .03)] + [(x, (r + .008) * math.cos(q), (r + .008) * math.sin(q)) for q in (0, -.8, -1.57, -2.35, -3.14)], .006, DARK, 4)
    if down:
        tube(t, [b + (a - b).normalized() * .12 - V((0, 0, r - .01)), *down], .034, st, 10, bend=.10)


def bags(t, path, rows, closed=False, z=0.0, L=.50, W=.29, H=.145, lean=0.0, gap=None):
    """sandbag wall along a path; every second row shifted by half a bag. lean: each row steps back to the left of the path. gap(s, row) -> True leaves one out"""
    P = [V((*p, 0)) for p in path] + ([V((*path[0], 0))] if closed else [])
    seg = list(zip(P[:-1], P[1:]))
    if t.lod == 2:
        for a, b in seg:
            d = (b - a).normalized()
            n = V((-d.y, d.x, 0)) * (W / 2)
            o = n * (2 * lean * rows / W)
            t.loft([[a - n + V((0, 0, z)), b - n + V((0, 0, z)), b + n + V((0, 0, z)), a + n + V((0, 0, z))], [q + o * .5 + V((0, 0, z + rows * H)) for q in (a - n, b - n, b + n, a + n)]], BURLAP, smooth=0)
        return
    for a, b in seg:
        d = (b - a).normalized()
        n = V((-d.y, d.x, 0)) * (W / 2)
        o = n * (2 * lean * rows / W)
        t.solid([(*(q + k).to_2d(), zz) for k, zz in ((V((0, 0, 0)), z), (o, z + rows * H)) for q in (a - n, b - n, b + n, a + n)])
    total = sum((b - a).length for a, b in seg)
    m = max(1, round(total / L))
    for r in range(rows):
        odd = r % 2
        for i in range(m + (1 if odd and not closed else 0)):
            s = (i + .5 if not odd else i if closed or 0 < i < m else .25 if i == 0 else m - .25) * total / m
            if gap and gap(s, r):
                continue
            q = s
            for a, b in seg:
                l = (b - a).length
                if q <= l + 1e-6 or (a, b) == seg[-1]:
                    break
                q -= l
            d = (b - a).normalized()
            p = a + d * q + V((-d.y, d.x, 0)) * lean * r
            short = odd and not closed and i in (0, m)
            sack(t, p.x, p.y, z + r * H, math.degrees(math.atan2(d.y, d.x)), (total / m) * (.5 if short else 1) * 1.05, W, H * 1.26)


def sack(t, x, y, z, yaw=0, L=.52, W=.30, H=.17, st=BURLAP):
    """sandbag as in kit.bag, with half the triangles, for walls of many"""
    r = t.rnd
    g = r.uniform(.78, 1.12)
    st = st.but(col=tuple(c * g for c in st.col))
    nu, nv = ((5, 7), (4, 5), (1, 4))[t.lod]
    with t.at(x, y, z, yaw=yaw + r.uniform(-4, 4), roll=r.uniform(-3, 3)):
        ph, rings = r.uniform(0, 6), []
        for i in range(nu + 1):
            u = -math.cos(math.pi * i / nu) * .5 + (-1 + 2 * i / nu) * .5
            f = max(.36, max(0, 1 - abs(u) ** 3.6) ** .5)
            rg = []
            for j in range(nv):
                a = 2 * math.pi * (j + .5) / nv
                c, s = math.cos(a), math.sin(a)
                q = (abs(c) ** 3 + abs(s) ** 3) ** (-1 / 3)
                w = 1 + .05 * math.sin(3 * a + ph + u * 4)
                rg.append((u * L / 2, q * c * W / 2 * (.55 + .45 * f) * w, H / 2 + q * s * H / 2 * f * w - .018 * (1 - u * u) * (s > 0)))
            rings.append(rg)
        t.loft(rings, st, smooth=80)


def apron(t, x, y, rx, ry, h=.05, st=EARTH, p=3.0):
    """trodden earth round a building: a low heap with an irregular rim that runs out below the ground"""
    n = (36, 20, 12)[t.lod]
    ph = t.rnd.uniform(0, 6)
    def ring(f, z):
        out = []
        for i in range(n):
            a = 2 * math.pi * i / n
            c, s = math.cos(a), math.sin(a)
            q = (abs(c) ** p + abs(s) ** p) ** (-1 / p) * f * (1 + (.05 * math.sin(3 * a + ph) + .035 * math.sin(7 * a + 2 * ph)) * (f > .8))
            out.append((x + rx * q * c, y + ry * q * s, z))
        return out
    t.loft([ring(1.0, -.05), ring(.93, h * .55), ring(.82, h)], st, smooth=70, caps=(False, True))


def duckboard(t, x0, x1, y0, y1, z=0.0, st=WOOD):
    """grating of slats across the walking direction x"""
    for y in (y0 + .08, y1 - .14):
        t.box(x0, x1, y, y + .06, z, z + .05, st, e=.005)
    n = max(2, round((x1 - x0) / .135))
    for i in range(n if t.lod < 2 else 0):
        x = x0 + (x1 - x0) * (i + .5) / n
        t.box(x - .05, x + .05, y0 + t.rnd.uniform(-.02, .02), y1 + t.rnd.uniform(-.02, .02), z + .05, z + .075 + t.rnd.uniform(0, .006), st, e=0, skip="b")
    if t.lod == 2:
        t.box(x0, x1, y0, y1, z + .03, z + .075, st, e=0)


def plant(t, x, y, z, r=.28, n=12, h=.35, flowers=6, st=LEAF, fl=FLOWER):
    """pointed leaves, folded along the middle, that arch outwards, with flowers between them"""
    with t.at(x, y, z):
        t.begin()
        for i in range(n + 4 if t.lod < 2 else n // 2):
            a = i * 2.4 + t.rnd.uniform(-.35, .35)
            l, hh, w = r * t.rnd.uniform(.55, 1.15), h * t.rnd.uniform(.55, 1.15), (.022 + r * .13) * t.rnd.uniform(.75, 1.15)
            c, s, tw, q = math.cos(a), math.sin(a), t.rnd.uniform(-.25, .25), st.but(shade=t.rnd.uniform(.62, 1))
            R = []
            for f, k in ((.04, .10), (.30, .80), (.62, 1), (1.05, 0)) if t.lod == 0 else ((.04, .2), (.55, 1), (1.05, 0)):
                zz = hh * (1.85 * f - 1.15 * f * f)
                R.append([(c * l * f - s * w * k * g, s * l * f + c * w * k * g, zz + .35 * w * k * abs(g) + tw * w * k * g) for g in (-1, 0, 1)])
            for A, B in zip(R[:-1], R[1:]):
                for g in (0, 1):
                    f = [A[g + 1], A[g], B[g], B[g + 1]] if B is not R[-1] else [A[g + 1], A[g], B[1]]
                    t.poly(f, q, smooth=25), t.poly(f[::-1], q.but(shade=q.shade * .75), smooth=25)
        t.end()
        for i in range(flowers if t.lod == 0 else 0):
            a = i * 2.4 + .9
            l = r * t.rnd.uniform(.25, .8)
            hz = h * t.rnd.uniform(.75, 1.05)
            rod(t, (.4 * l * math.cos(a), .4 * l * math.sin(a), 0), (l * math.cos(a), l * math.sin(a), hz - .01), .004, st, 3, caps=False)
            _flower(t, l * math.cos(a), l * math.sin(a), hz, fl)


def _flower(t, x, y, z, st):
    with t.at(x, y, z, pitch=t.rnd.uniform(-25, 25), roll=t.rnd.uniform(-25, 25)):
        t.turn([(.008, -.02), (.042, .006), (.016, .004), (0, .014)], st, 7)


def tuft(t, x, y, z, r=.20, h=.42, n=13, st=None):
    """bunch of grass, the blades bow outwards"""
    st = st or STRAW
    with t.at(x, y, z):
        t.begin()
        for i in range(n if t.lod == 0 else n // 2):
            a, l, hh = i * 2.4 + t.rnd.uniform(-.5, .5), r * t.rnd.uniform(.25, 1.35), h * t.rnd.uniform(.45, 1.1)
            c, s, w, b = math.cos(a), math.sin(a), t.rnd.uniform(.009, .016) if t.lod == 0 else .02, t.rnd.uniform(0, r * .35)
            q, R = st.but(shade=t.rnd.uniform(.6, 1)), []
            for f, k in ((0, .8), (.45, 1), (.8, .65), (1, 0)) if t.lod == 0 else ((0, 1), (.6, 1), (1, 0)):
                d, zz = b + l * f ** 1.7, hh * (1.35 * f - .5 * f ** 3) - .03
                R.append([(c * d - s * w * k * g, s * d + c * w * k * g, zz) for g in (1, -1)])
            for A, B in zip(R[:-1], R[1:]):
                f = (A[0], A[1], B[1], B[0]) if B is not R[-1] else (A[0], A[1], B[0])
                t.poly(f, q, smooth=60), t.poly(f[::-1], q, smooth=60)
        t.end()


def creeper(t, x, y, ground, r=.8, st=LEAF):
    """beach bindweed: runners over the ground with round leaves and a few flowers"""
    for k in range(4 if t.lod == 0 else 0):
        a, p = k * 1.7 + t.rnd.uniform(0, 1), [V((x, y, 0))]
        for i in range(6):
            a += t.rnd.uniform(-.5, .5)
            p.append(p[-1] + V((math.cos(a), math.sin(a), 0)) * r / 6)
        p = [V((q.x, q.y, ground(q.x, q.y) + .015)) for q in p]
        tube(t, p, .006, st.dark(.6), 3)
        t.begin()
        for i in range(13):
            q = p[i // 2].lerp(p[min(6, i // 2 + 1)], i % 2 / 2)
            b, w = a + (1.3 if i % 2 else -1.3) + t.rnd.uniform(-.5, .5), t.rnd.uniform(.045, .085)
            c = q + V((math.cos(b), math.sin(b), 0)) * w
            c.z = ground(c.x, c.y) + .035
            e, n = V((math.cos(b), math.sin(b), t.rnd.uniform(-.1, .35))) * w, V((-math.sin(b), math.cos(b), t.rnd.uniform(-.3, .3))) * w * .9
            t.poly([c - e, c - e * .3 - n + V((0, 0, .012)), c + e * .7 - n * .6, c + e, c + e * .7 + n * .6, c - e * .3 + n + V((0, 0, .012))], st.but(shade=t.rnd.uniform(.6, 1)))
        t.end()
        _flower(t, p[3].x, p[3].y, p[3].z + .07, S("plastic", (.52, .20, .34), wear=0))


def greens(t, ground, spots):
    """patches of wild plants on a heap: spots = [(x, y, radius)], each with grass of several sizes, now and then a shrub or a creeper"""
    for k, (x, y, r) in enumerate(spots if t.lod < 2 else ()):
        m = max(2, round(r * 4.2))
        for i in range(m):
            a, d = i * 2.4 + k, r * math.sqrt((i + .2) / m)
            g = t.rnd.uniform(.6, 1.35) * (1.15 - .45 * d / r)
            px, py = x + d * math.cos(a), y + d * math.sin(a)
            tuft(t, px, py, ground(px, py), .32 * g, .70 * g, round(9 + 6 * g), (STRAW, STRAW, S("plastic", (.17, .20, .06), wear=0))[(i + k) % 3])
        if k % 3 == 0:
            px, py = x + r * .7, y - r * .5
            plant(t, px, py, ground(px, py) - .03, .30, 14, .40, 0, S("plastic", (.17, .23, .08), wear=0))
        if k % 3 == 1:
            creeper(t, x, y, ground, r * 1.6)


def rubble(t, ground, spots, st=S("concrete", (.50, .42, .30), wear=0)):
    """stones half in the ground, big and small ones together"""
    for k, (x, y, r) in enumerate(spots if t.lod == 0 else ()):
        for i in range(2):
            q = r * (1, .45)[i] * t.rnd.uniform(.8, 1.2)
            a = k * 2.1 + i * 2.5
            px, py = x + (i > 0) * r * 1.6 * math.cos(a), y + (i > 0) * r * 1.6 * math.sin(a)
            with t.at(px, py, ground(px, py) + q * .12, yaw=t.rnd.uniform(0, 180), roll=t.rnd.uniform(-20, 20), scale=(1, .75, .6)):
                t.ball((0, 0, 0), q, st.but(shade=t.rnd.uniform(.7, 1)), (8, 6)[i])


def heap(x, y, q, top, foot=-.10):
    """height of a heap of earth; q = share of the way from its crest (0) to its foot (1)"""
    q = min(1.0, max(0.0, q * (1 + .17 * wave(x * .6, y * .6) + .05 * wave(x * 1.9, y * 1.9))))
    edge = math.sin(math.pi * q ** .8)
    return foot + (top - foot) * (1 - soft(0, 1, q ** .85)) + edge * (.25 * wave(x * .9 + 7, y * .9) + .075 * wave(x * 2.7, y * 2.7 + 3)) + .022 * wave(x * 2.3, y * 2.3) * (q < 1)


def tub(t, x, y, z=0.0, r=.30, h=.36, fl=FLOWER):
    """half a barrel as a flower tub"""
    with t.at(x, y, z):
        staves(t, [(r * .9, 0), (r, h), (r - .028, h), (r - .035, h - .06)], 14, WOOD)
        hoop(t, r * .93, h * .2), hoop(t, r * .99, h * .8)
        t.poly([(r * .97 * math.cos(a * .5236), r * .97 * math.sin(a * .5236), h - .05) for a in range(12)], EARTH.but(shade=.6))
        plant(t, 0, 0, h - .06, r * 1.35, 12, .42, 6, fl=fl)


def stones(t, pts, st=WHITE, r=.11):
    """whitewashed stones in a row, half in the ground"""
    for x, y in pts if t.lod < 2 else ():
        q = t.rnd.uniform(.8, 1.25) * r
        with t.at(x, y, q * .25, yaw=t.rnd.uniform(0, 180), scale=(1, .8, .75)):
            t.ball((0, 0, 0), q, st.but(sl="concrete", col=(.95, .93, .86)), 7, lo=-50)


def bucket(t, x, y, z=0.0, st=STEEL, r=.14, tip=0):
    with t.at(x, y, z + (r * .9 if tip else 0), yaw=x * 77, pitch=tip):
        t.turn([(r * .75, 0), (r, .26), (r + .008, .265), (r - .008, .262), (r * .74, .015), (0, .015)], st, 16, smooth=30)
        tube(t, [(r * math.cos(a), .02, .25 - r * 1.0 * math.sin(a) * (1 if not tip else -.9)) for a in [math.pi * i / 8 for i in range(9)]], .005, DARK, 5)


def bench(t, x, y, L=1.5, yaw=0, st=WOOD, back=False, z=0.0):
    """bench of planks along the local x axis"""
    with t.at(x, y, z, yaw=yaw):
        for i in range(3):
            t.box(-L / 2, L / 2, -.18 + i * .125, -.18 + i * .125 + .115, .42, .455, st, e=.007)
        for s in (-1, 1):
            q = s * (L / 2 - .18)
            t.box(q - .03, q + .03, -.17, .17, .37, .42, st, e=.006)
            for v in (-.14, .14):
                t.box(q - .03, q + .03, v - .03, v + .03, 0, .37, st, e=.006)
            if back:
                t.box(q - .03, q + .03, -.22, -.18, .30, .88, st, e=.006)
        t.box(-L / 2 + .2, L / 2 - .2, -.02, .02, .16, .22, st, e=.005)
        if back:
            for q in (.60, .75):
                t.box(-L / 2, L / 2, -.18, -.155, q, q + .11, st, e=.007)


def lamp(t, x, y, z, yaw=0, out=.42):
    """enamel lamp on a bent arm, on a wall"""
    with face(t, x, y, z, yaw):
        t.turn([(.05, 0), (.045, .02), (0, .02)], DARK, 10)
        tube(t, [(0, 0, .01), (0, .22, .06), (0, .24, out), (0, .10, out)], .012, DARK, 7, bend=.13)
        with t.on((0, .10, out), (1, 0, 0), (0, 0, -1)):
            t.turn([(.16, -.10), (.155, -.085), (.07, -.02), (.035, .0), (.03, .05), (0, .055)], GREENW.but(sl="paint"), 16, caps=False)
            t.turn([(0, -.02), (.065, -.025), (.15, -.088), (.16, -.10)][::-1], ENAMEL, 16, caps=False)
            t.ball((0, 0, -.075), .04, LAMP, 8)


def cloth(t, x, y, z, w, h, yaw=0, st=LINEN, fall=.35):
    """towel over a line at height z: front part h long, back part shorter; soft folds that widen downwards, uneven hem"""
    ph, k, skew = t.rnd.uniform(0, 6), t.rnd.uniform(1.3, 1.9), t.rnd.uniform(-.10, .10)
    with t.at(x, y, z, yaw=yaw):
        def fn(u, v):
            s = -h * fall + (h * (1 + fall)) * v
            a = abs(s)
            d = min(1, a / .03)
            side = 1 if s > 0 else -1
            g = min(1, a * 3.2)
            fold = .026 * math.sin(u * 6.283 * k + ph + 1.1 * a) + .012 * math.sin(u * 14 + 2 * ph - 2 * a)
            waist = 1 - .13 * math.sin(math.pi * min(1, a / h * .8 + .1)) * (w > .2)
            return (-w / 2 * waist + w * waist * u + skew * a * .4, -side * d * (.012 + .03 * a) + fold * g * min(1, w * 3), (-a * (1 + .05 * math.sin(u * 5 + ph) * g) + .012 * (1 - d)) - skew * a * (u - .5))
        t.grid(fn, 10 if w > .2 else 2, 9, st, thick=.005, smooth=80)


def curtain(t, x, a, b, z0, z1, st, folds=6):
    """shower curtain in the plane x = const from y = a to b, on rings on a rail a little above z1"""
    ph, m = t.rnd.uniform(0, 6), max(3, round(abs(b - a) / .13))
    def fn(u, v):
        q = u + .035 * math.sin(u * 8 + ph) * u * (1 - u) * 4
        A = (.016 + .034 * (1 - v) ** .7) * (.75 + .45 * math.sin(u * 7 + ph * 2))
        return (x + A * math.sin(q * folds * 6.283 + ph + .7 * math.sin(2.5 * v)) + .05 * (1 - v) * math.sin(u * 3 + ph),
                a + (b - a) * (q + .04 * (1 - v) * math.sin(u * 5 + ph)), z0 + (z1 - z0) * v + .045 * (1 - v) * math.sin(u * 6 + ph) - .025 * abs(math.sin(math.pi * u * m)) * v ** 8)
    t.grid(fn, folds * 5, 6, st, thick=.006, smooth=80)
    for i in range(m + 1 if t.lod == 0 else 0):
        p = fn(i / m, 1)
        tube(t, [(x + .024 * math.cos(k * .785), p[1], z1 + .018 + .03 * math.sin(k * .785)) for k in range(8)], .004, STEEL, 4, closed=True)


def boots(t, x, y, z=0.0, yaw=0):
    for s in (-1, 1):
        with t.at(x, y, z, yaw=yaw + s * 5):
            with t.at(0, s * .075, 0):
                R = [[(-.06 + .05 * c * k + dx, .045 * w * si, zz) for c, si in [(math.cos(a * .785), math.sin(a * .785)) for a in range(8)]] for zz, k, w, dx in ((0, 1, 1, 0), (.10, 1.05, 1, 0), (.20, 1.1, 1, -.005), (.29, 1.2, 1.1, .0))]
                t.loft(R, S("plastic", (.035, .026, .018), wear=0), smooth=60)
                t.loft([[(xx, hw * c, .005 + hh * si) for c, si in ((-1, 0), (-.9, .7), (0, 1), (.9, .7), (1, 0))] for xx, hw, hh in ((-.11, .045, .10), (.0, .047, .10), (.09, .052, .075), (.155, .045, .055), (.18, .02, .035))], S("plastic", (.035, .026, .018), wear=0), smooth=60)
                t.box(-.115, .175, -.05, .05, 0, .018, RUBBER, e=.006)


def crate(t, x, y, z, a=.6, b=.4, h=.35, yaw=0, st=WOOD, text=None, lid=True):
    """box of boards with battens on the corners"""
    with t.at(x, y, z, yaw=yaw):
        n = max(2, round(h / .12))
        for i in range(n if t.lod == 0 else 1):
            m = n if t.lod == 0 else 1
            t.box(-a / 2, a / 2, -b / 2, b / 2, h * i / m + .002, h * (i + 1) / m - .002, st, e=.005)
        for s in (-1, 1):
            for q in (-1, 1):
                v = sorted((q * (b / 2), q * (b / 2 + .018)))
                t.box(s * (a / 2 - .04) - .035, s * (a / 2 - .04) + .035, *v, 0, h, st, e=0)
        if lid:
            t.box(-a / 2 - .012, a / 2 + .012, -b / 2 - .022, b / 2 + .022, h, h + .02, st, e=.005)
        if text:
            for s in (-1, 1):
                v = sorted((s * b / 2, s * (b / 2 + .008)))
                t.box(-a * .36, a * .36, *v, h * .5 - a * .10, h * .5 + a * .10, WALLP, e=0)
                t.decal(text, (0, s * (b / 2 + .008), h * .5), (-s, 0, 0), (0, 0, 1), a * .70)


def drum(t, x, y, z=0.0, st=OLIVE, h=.88, r=.29, open_=False, text=None, turn=0):
    """steel drum with two beads; rims, lid and foot are rusty, text: marking towards the local x axis"""
    with t.at(x, y, z, yaw=turn or x * 50 + y * 31):
        ru = S("rust", tuple(c * .8 for c in st.col), wear=.9)
        b = [(r, h * q + d) if not k else (r + .014, h * q) for q in (.33, .66) for d, k in ((-.02, 0), (0, 1), (.02, 0))]
        prof = [(r - .01, 0), (r + .008, .008), (r, .025), (r, .12), *b, (r, h - .07), (r, h - .025), (r + .008, h - .008), (r - .012, h), (r - .02, h - .02), (0, h - .02)]
        t.turn(prof, st, 24, smooth=35, sts=[ru] * 3 + [st.but(wear=.9)] * (len(prof) - 9) + [ru] * 5)
        if not open_:
            t.turn([(.035, h - .02), (.03, h)], STEEL, 8)
        if text:
            t.decal(text, (r + .002, 0, h * .495), (0, 1, 0), (0, 0, 1), .44, bend=True)


def bottle(t, x, y, z, st=None, r=.036, h=.27):
    with t.at(x, y, z):
        t.turn([(r, 0), (r, h * .55), (r * .4, h * .78), (r * .36, h), (0, h)], st or S("plastic", (.03, .10, .05), 3, wear=0), 8, smooth=50)


def mug(t, x, y, z, st=ENAMEL):
    with t.at(x, y, z, yaw=x * 200):
        t.turn([(.038, 0), (.042, .09), (.037, .09), (.034, .07), (0, .07)], st, 8, smooth=40)
        tube(t, [(.04, 0, .07), (.072, 0, .07), (.072, 0, .03), (.04, 0, .02)], .006, st, 4)


def coconut(t, x, y, z, r=.085, half=False):
    c = S("burlap", (.20, .115, .06), wear=0)
    with t.at(x, y, z, yaw=x * 300):
        if half:
            t.turn([(.02, 0), (r * .8, r * .35), (r, r), (r * .85, r), (r * .5, r * .5), (0, r * .4)], c, 10, sts=[c, c, LINEN, LINEN, LINEN])
        else:
            t.ball((0, 0, r), r, c, 9, squash=(1, 1, 1))


def rope(t, a, b, sag=.0, r=.007, n=8, st=ROPE):
    a, b = V(a), V(b)
    n = n if sag else 1
    tube(t, [a.lerp(b, i / n) - V((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)], r, st, 5)


def peg(t, x, y, yaw=0, st=WOOD, h=.26):
    """tent peg, leaning away from the tent"""
    with t.at(x, y, 0, yaw=yaw, pitch=22):
        t.box(-.022, .022, -.022, .022, -.10, h, st, e=0)


def pigeon(t, x, y, z, yaw=0, st=None):
    st = st or S("canvas", (.34, .36, .40), wear=0)
    with t.at(x, y, z, yaw=yaw):
        t.keep = t.lod < 2
        m = 9 if t.lod == 0 else 5
        t.loft([[(px, w * math.cos(a * 6.2832 / m), pz + h * math.sin(a * 6.2832 / m)) for a in range(m)] for px, pz, w, h in ((-.20, .098, .026, .004), (-.11, .115, .038, .022), (-.05, .124, .055, .048), (.01, .135, .060, .062), (.06, .158, .048, .055), (.090, .195, .029, .034), (.105, .225, .029, .028), (.125, .240, .027, .026), (.145, .236, .014, .014))], st, smooth=80)
        rod(t, (.145, 0, .232), (.175, 0, .224), .008, YELLOW, 5, r2=.001)
        for s in (-1, 1):
            t.ball((.128, s * .024, .245), .005, BLACKP, 5)
            rod(t, (.0, s * .022, 0), (.01, s * .022, .08), .005, RED, 4)
        t.keep = False


def stool(t, x, y, z=0.0, h=.46, st=WOOD):
    """stool with a thick seat, splayed legs and a foot ring"""
    with t.at(x, y, z, yaw=x * 90):
        t.turn([(.155, h - .05), (.175, h - .042), (.178, h - .010), (.168, h), (0, h)], st, 16, caps=True)
        L = [(math.cos(a), math.sin(a)) for a in (.5, 2.07, 3.64, 5.21)]
        for c, s in L:
            rod(t, (.10 * c, .10 * s, h - .045), (.19 * c, .19 * s, 0), .024, st, 7, r2=.019)
        k = .10 + .09 * (1 - .36)
        for i in range(4):
            (a, b), (c, d) = L[i], L[(i + 1) % 4]
            rod(t, (a * k, b * k, h * .36), (c * k, d * k, h * .36), .012, st, 5)


# ---------------------------------------------------------------- Nissen hut
def vault(t, x0, x1, R, zc, a0, st, back=None, laps=3, ends=True):
    """curved corrugated roof along x in overlapping courses, a0 = angle of its lower edge above the horizontal through the centre"""
    full = 180 - 2 * a0
    for k in range(laps):
        b0, b1 = a0 + full * k / laps - (1.2 if k else 0), a0 + full * (k + 1) / laps + (1.2 if k < laps - 1 else 0)
        r0 = R + (.016 if 0 < k < laps - 1 or laps == 1 else 0)
        def fn(u, v, b0=b0, b1=b1, r0=r0, k=k):
            a, x = math.radians(b0 + (b1 - b0) * v), x0 + (x1 - x0) * u
            r = r0 + .007 * math.sin(x * 2.1 + k * 2) * math.sin(a * 5 + x)
            return (x, -r * math.cos(a), zc + r * math.sin(a))
        t.grid(fn, 16, 7, st, thick=.010, back=back or st.dark(.5), smooth=50)
    if ends:
        for x in (x0, x1):
            tube(t, [(x, -p[0], p[1]) for p in arcs(0, zc, R + .004, a0, 180 - a0, 28)], .026, STEEL.but(col=(.30, .31, .28)), 6)


def woodpile(t, x, y, L=1.5, rows=4, yaw=0, d=.42):
    """split firewood stacked between two stakes along the local x axis"""
    with t.at(x, y, 0, yaw=yaw):
        for s in (-1, 1):
            rod(t, (s * L / 2, 0, -.05), (s * (L / 2 + .03), 0, rows * .13 + .18), .028, WOOD, 6)
        if t.lod == 2:
            t.box(-L / 2, L / 2, -d / 2, d / 2, 0, rows * .13, WOOD, e=0)
            return
        for j in range(rows):
            n = int(L / .145) - j % 2
            for i in range(n):
                r, v = t.rnd.uniform(.058, .076), t.rnd.uniform(-.03, .03)
                rod(t, (-L / 2 + .07 + .145 * i + .0725 * (j % 2), -d / 2 + v, .07 + .125 * j), (-L / 2 + .07 + .145 * i + .0725 * (j % 2), d / 2 + v, .07 + .125 * j), r, WOOD, 7)


def stovepipe(t, x, y, z0, z1, r=.065):
    st = S("rust", (.20, .19, .17), wear=0)
    with t.at(x, y, 0):
        rod(t, (0, 0, z0), (0, 0, z1), r, st, 12, caps=False)
        t.turn([(r * 2.3, z0 + .0), (r * 2.1, z0 + .05), (r * 1.05, z0 + .22), (r * 1.05, z0 + .24)], DARK, 14, caps=False)
        for z in (z0 + (z1 - z0) * .5, z1 - .18):
            t.turn([(r, z - .02), (r + .008, z - .018), (r + .008, z + .018), (r, z + .02)], DARK, 12, caps=False)
        t.turn([(r * 2.0, z1 + .05), (r * 1.9, z1 + .065), (.01, z1 + .17), (0, z1 + .17)], st, 14)
        for a in (0, 2.1, 4.2):
            rod(t, (r * math.cos(a), r * math.sin(a), z1 - .04), (r * 1.5 * math.cos(a), r * 1.5 * math.sin(a), z1 + .07), .006, DARK, 4)


def dormer(t, x, yo, z0, z1, yi0, w=1.1, st=GREENW, roof=CORR, arc=(3.0, .22), low=0.0):
    """window that stands out of the curved roof on the left side: face at y = yo, roof rises back to yi0; arc = radius and height of the centre of the
    roof, low = its lower edge in degrees: there sheet lead closes the joint"""
    zb = z1 + (yo - yi0) * .30
    with t.on((x - w / 2, 0, 0), (0, 1, 0), (0, 0, 1)):
        for z in (0, w - .05):
            t.plate([(yi0 - .3, z0), (yo, z0), (yo, z1), (yi0, zb), (yi0 - .3, zb - .3)], .05, st, e=.006, z=z, grain=(0, 1, 0))
    with face(t, x, yo, 0, 90):
        m = (z0 + z1) / 2
        t.plate(rect(-w / 2, w / 2, z0, z1), .05, st, e=.006, z=-.05, holes=[rect(-w / 2 + .12, w / 2 - .12, z0 + .10, z1 - .12)], grain=(0, 1, 0))
        window(t, 0, m - .01, w - .24, z1 - z0 - .22, 2, 1, WOODP.but(col=(.55, .52, .42)), z=-.03, sill=WOOD, curtain=(LINEN, CUSHION, OCHRE)[int(abs(x) * 7) % 3])
        t.box(-w / 2 - .05, w / 2 + .05, z0 - .05, z0 + .02, -.06, .05, DARK, e=.008)
    R, zc = arc
    a0 = a1 = max(low, math.degrees(math.asin((z0 - .05 - zc) / R)))
    while zc + R * math.sin(math.radians(a1)) < z1 + (yo - R * math.cos(math.radians(a1))) * .30:      # up to where the two roofs meet
        a1 += .5
    for s in (-1, 1):                                              # lead on both sides, turned up at the cheek
        xa = x + s * (w / 2 - .01)
        def lead(u, v, s=s, xa=xa):
            a = math.radians(a0 + (a1 - a0) * v)
            k, up = ((0, .10), (.03, .045), (.17, .036), (.19, .014))[round(u * 3)] if t.lod == 0 else ((0, .05), (.17, .02))[round(u)]
            r = R + (up if k else .05 + .05 * (1 - v)) + .005 * math.sin(v * 23 + x)
            return (xa + s * k, r * math.cos(a), zc + r * math.sin(a))
        t.grid((lambda u, v, f=lead: f(1 - u, v)) if s > 0 else lead, 3 if t.lod == 0 else 1, 9, LEADF, smooth=40)
        t.box(x + s * (w / 2 - .02) - .045, x + s * (w / 2 - .02) + .045, yo - .01, yo + .025, z0, z1, WOODP.but(col=(.55, .52, .42)), e=.005)
    sheet(t, (x + w / 2 + .09, yo + .16, z1 - .01), (x - w / 2 - .09, yo + .16, z1 - .01), (x - w / 2 - .09, yi0 - .12, zb + .075), (x + w / 2 + .09, yi0 - .12, zb + .075), roof)
    t.box(x - w / 2 - .02, x + w / 2 + .02, yo + .02, yo + .05, z1 - .10, z1 - .02, st, e=.004)


@model(12.6)
def nissen_hut(t):
    """classic half-round hut of galvanised sheets on a concrete sill, 6 x 12 m, held down by storm cables; STUBE 4"""
    R, Z = 3.0, .22
    apron(t, .3, 0, 7.3, 4.2)
    for s in t.sides():
        t.box(-5.95, 5.95, 2.88, 3.14, -.1, Z + .03, CONC, e=.02)
    t.box(-5.85, 5.90, -3.0, 3.0, -.1, Z - .04, CONC, e=.02)
    vault(t, -6, 6, R, Z, 0, CORR)
    for x, yaw in ((5.78, 0), (-5.78, 180)):
        front = yaw == 0
        with face(t, x, 0, Z, yaw):
            hs = [rect(-2.22, -1.28, .95, 1.85), rect(1.28, 2.22, .95, 1.85)]
            if front:
                hs = [rect(-2.22, -1.28, .95, 1.85), rect(1.28, 2.22, .95, 1.85), rect(-.50, .50, .0, 2.08)]
            t.plate(arcs(0, 0, R - (.03, .05, .16)[t.lod], 0, 180, 24), .06, GREENW, e=0, z=-.06, holes=hs, grain=(0, 1, 0))
            for q in (-1.75, 1.75):
                window(t, q, 1.40, .94, .90, sill=WOOD, curtain=S("canvas", (.50, .16, .07), wear=0) if front else LINEN)
                casing(t, q, 1.40, .94, .90, CREAM)
            for q in (-2.45, -1.0, 1.0, 2.45) if t.lod < 2 else ():
                t.box(q - .035, q + .035, .02, math.sqrt((R - .05) ** 2 - q * q) - .05, 0, .016, GREENW, e=.004)
            with t.at(0, 2.52, 0):
                t.turn([(.23, 0), (.23, .035), (.18, .035), (.18, .006), (0, .006)], CREAM, 18, sts=[CREAM, CREAM, CREAM, BLACKP.but(shade=.5)], smooth=20)
                for i in range(4):
                    t.box(-.17, .17, -.13 + i * .075, -.08 + i * .075, .010, .030, CREAM, e=.004)
            if front:
                door(t, 0, 0, st=CREAM)
                t.decal("c_stube", (1.0, 2.15, .02), (1, 0, 0), (0, 1, 0), .62)
    block(t, 5.7, 5.8, -2.8, 2.8, 0, 2)
    t.solid([(x, -3.05 * math.cos(a * .393), Z + 3.05 * math.sin(a * .393)) for x in (-6, 6) for a in range(9)])
    for s in t.sides():
        for x in ((-3.2, .2, 3.4) if s > 0 else (-1.4, 2.6)):
            dormer(t, x, 2.98, 1.0, 1.95, 2.2)
    for x in (-4.85, -1.5, 1.8, 4.95):                       # storm cables to concrete weights
        tube(t, [(x, -3.35, .25), *[(x, -p[0], p[1]) for p in arcs(0, Z, R + .035, 6, 174, 22)], (x, 3.35, .25)], .010, DARK, 5)
        for s in (-1, 1):
            t.box(x - .22, x + .22, s * 3.38 - .2, s * 3.38 + .2, -.1, .22, CONC, e=.03)
            tube(t, [(x, s * 3.35, .2), (x - .05, s * 3.35, .30), (x + .05, s * 3.35, .30), (x, s * 3.35, .2)], .010, DARK, 5)
    stovepipe(t, -4.0, -.9, 2.95, 4.35)
    for s in (-1, 1):
        rope(t, (-4, -.9 + .05 * s, 4.0), (-4 + .3, -.9 + s * .95, 3.06 if s > 0 else 2.62), r=.005, st=DARK)
    # porch and life at the door
    with face(t, 5.80, 0, 0, 0):
        t.grid(lambda u, v: (1.16 * math.cos(math.radians(128 - 76 * u)), 1.52 + 1.22 * math.sin(math.radians(128 - 76 * u)), .0 + .85 * (1 - v)), 10, 1, CORR, thick=.01)
        for s in (-1, 1):
            tube(t, [(s * .66, 2.05, 0), (s * .66, 2.46, .80)], .016, DARK, 6)
            tube(t, [(s * .66, 2.46, 0), (s * .66, 2.46, .82)], .016, DARK, 6)
        rod(t, (-.68, 2.46, .80), (.68, 2.46, .80), .016, DARK, 6)
    t.box(5.9, 6.75, -.75, .75, -.08, .18, CONC, e=.02)
    duckboard(t, 6.8, 8.4, -.5, .5)
    bench(t, 6.15, 1.85, 1.3, 90)
    boots(t, 6.2, -.95, 0, 20)
    tub(t, 6.25, -1.75)
    for s in t.sides():
        stones(t, [(6.9 + .42 * i, .9 + .10 * i) for i in range(4)])
    bucket(t, 6.3, 2.75)
    bags(t, [(-5.7, -3.75), (-2.2, -3.75)], 4)
    # back wall: repairs, power, ladder on hooks, wood for the stove
    with face(t, -5.78, 0, Z, 180):
        t.box(-.62, .30, .62, 1.30, .016, .034, PLY, e=.004)
        t.bolts([(a, b) for a in (-.57, -.16, .25) for b in (.67, 1.25)], .012, h=.022) if t.lod else [rod(t, (a, b, .03), (a, b, .042), .014, STEEL, 6) for a in (-.57, -.16, .25) for b in (.67, 1.25)]
        t.decal("c_poster", (-.16, .96, .034), (1, 0, 0), (0, 1, 0), .44)
        t.box(.55, .92, 1.25, 1.85, .016, .17, GREY, e=.015), t.decal("warn_tri", (.735, 1.60, .17), (1, 0, 0), (0, 1, 0), .24)
        tube(t, [(.66, 1.25, .06), (.66, .02, .06)], .022, LEADF, 7), tube(t, [(.80, 1.85, .06), (.80, 2.25, .06), (.35, 2.50, .04)], .018, LEADF, 7, bend=.10)
        for z in (.3, .8):
            t.box(.62, .70, z, z + .03, .016, .085, DARK, e=.003)
        for v in (2.02, 2.28):                                     # ladder across the wall
            t.box(-1.55, .45, v - .025, v + .025, .07, .11, WOOD, e=.006)
        for i in range(7):
            rod(t, (-1.4 + .28 * i, 2.02, .09), (-1.4 + .28 * i, 2.28, .09), .014, WOOD, 6)
        for a in (-1.1, .0):
            tube(t, [(a, 2.05, .0), (a, 1.98, .13), (a, 2.06, .14)], .010, DARK, 5)
    woodpile(t, -6.2, .95, 1.5, 4, 90)
    crate(t, -6.25, -.75, 0, .62, .44, .38, 94, text="kartoffeln"), crate(t, -6.22, -.78, .40, .46, .36, .28, 80)
    drum(t, -6.28, -1.62, 0, NAVYB, h=.9)


@model(12.6)
def nissen_hut_b(t):
    """curved hut with low masonry walls and a veranda under the end of its roof, 6.4 x 12 m; hammock, bench, rain butt"""
    W, ZF, ZW = 3.1, .36, 1.45
    R, a0 = 3.40, 24.3
    zc = ZW - R * math.sin(math.radians(a0))
    XF = 3.9                                                       # front wall, the veranda lies before it
    apron(t, .2, 0, 7.2, 4.3)
    t.box(-5.8, XF, -W, W, -.1, ZF, CONC, e=.02)
    block(t, -5.8, XF, -W - .1, W + .1, 0, ZW)
    for s in t.sides():
        xs = [-4.1, -1.3, 1.5]
        cut = [-5.82] + [v for x in xs for v in (x - .55, x + .55)] + [XF + .02]
        for x0, x1 in zip(cut[::2], cut[1::2]):
            t.box(x0, x1, W - .14, W + .05, ZF - .05, 1.30, PLAST, e=.015)
        for x in xs:
            t.box(x - .55, x + .55, W - .14, W + .05, ZF - .05, .92, PLAST, e=.015)
            dormer(t, x, W + .09, .92, 1.90, 2.15, 1.14, GREENW, CORRF, (R, zc), a0 - 4.5)
        t.box(-5.84, XF + .03, W + .04, W + .09, ZF - .1, ZF + .12, OLIVE.but(sl="plaster"), e=.01)
        # veranda: posts, beam, railing
        for x in (XF + .15, 5.75):
            t.box(x - .06, x + .06, W - .22, W - .10, ZF, 1.62, WOOD, e=.01)
        t.box(XF + .2, 5.75, W - .20, W - .12, ZF + .80, ZF + .88, WOOD, e=.008)
        t.box(XF + .2, 5.75, W - .18, W - .14, ZF + .40, ZF + .47, WOOD, e=.006)
        t.box(5.70, 5.80, 1.0, W - .12, ZF + .80, ZF + .88, WOOD, e=.008)
        t.box(5.73, 5.77, 1.0, W - .12, ZF + .40, ZF + .47, WOOD, e=.006)
        t.box(5.69, 5.81, .95, 1.07, ZF, ZF + .95, WOOD, e=.01)
        block(t, 5.68, 5.82, 1.0, W - .1, 0, 1.25)
    vault(t, -6.05, 6.05, R, zc, a0 - 4.5, CORRF, CORR.dark(.6), laps=3)
    for x in (XF + .15, 5.75):                                     # steel ribs under the veranda roof
        tube(t, [(x, -p[0], p[1]) for p in arcs(0, zc, R - (.05, .06, .2)[t.lod], a0 - 2, 182 - a0, 20)], .035, OLIVE, 7)
    t.solid([(x, -q[0], q[1]) for x in (-6, 6) for q in arcs(0, zc, R, a0, 180 - a0, 7)])
    # deck
    for i in range(13 if t.lod < 2 else 1):
        n = 13 if t.lod < 2 else 1
        x0, x1 = XF + .02 + 1.98 * i / n, XF + .02 + 1.98 * (i + 1) / n - (.012 if n > 1 else 0)
        t.box(x0, x1, -W, W, ZF - .05, ZF + t.rnd.uniform(-.004, .004), WOOD, e=.006)
    block(t, XF, 5.9, -W, W, 0, ZF)
    for x in (4.3, 5.75):
        for y in (-2.9, -1, 1, 2.9):
            t.box(x - .09, x + .09, y - .09, y + .09, -.1, ZF - .05, CONC, e=.01)
    t.box(5.84, 5.90, -W, W, ZF - .17, ZF - .03, WOOD, e=.008)
    t.box(5.92, 6.24, -.8, .8, .13, .18, WOOD, e=.008)
    for y in (-.7, .7):
        t.box(5.92, 6.22, y - .04, y + .04, -.05, .13, WOOD, e=.006)
    block(t, 5.9, 6.25, -.8, .8, 0, .18)
    # end walls
    def end(x, yaw, front):
        with face(t, x, 0, 0, yaw):
            o = [(-W + .12, ZF), (W - .12, ZF), (W - .12, ZW)] + arcs(0, zc, R - (.03, .05, .18)[t.lod], a0 + 2, 178 - a0, 20) + [(-W + .12, ZW)]
            hs = [rect(-2.42, -1.22, 1.15, 2.15), rect(1.22, 2.42, 1.15, 2.15)]
            if front:
                hs.append(rect(-.5, .5, ZF, ZF + 2.08))
            t.plate(o, .06, OCHREW, e=0, z=-.06, holes=hs, grain=(0, 1, 0))
            for q in (-1.82, 1.82):
                window(t, q, 1.65, 1.2, 1.0, 3, 2, CREAM, sill=WOOD, curtain=LINEN if front else OCHRE)
                casing(t, q, 1.65, 1.2, 1.0, GREENW)
            if front:
                door(t, 0, ZF, st=GREENW, frame=GREENW)
                t.box(-.85, .85, 2.58, 2.86, .0, .03, WOOD, e=.006)
                t.decal("c_schlaf", (0, 2.72, .03), (1, 0, 0), (0, 1, 0), 1.6)
            else:
                t.decal("emblem", (0, 2.2, 0), (1, 0, 0), (0, 1, 0), 1.1)
    end(XF, 0, True), end(-5.82, 180, False)
    lamp(t, XF, 1.0, 2.55, 0, .35)
    stovepipe(t, -3.6, -1.1, 2.95, 4.15)
    with t.at(1.0, 0, zc + R):                                      # turning ventilator on the ridge
        t.turn([(.20, -.05), (.17, .03), (.15, .10)], STEEL, 16, caps=False)
        t.ball((0, 0, .26), .21, STEEL, 16, squash=(1, 1, .8))
    # hammock across the veranda corner, bench, butt
    A, B = V((XF + .17, 2.84, 1.56)), V((5.70, 2.84, 1.56))
    def ham(u, v):
        p = A.lerp(B, .12 + .76 * u)
        w = .36 * math.sin(math.pi * (.10 + .8 * u)) ** .5
        q = (2 * v - 1)
        return (p.x, p.y - .35 + q * w, p.z - .16 - .42 * math.sin(math.pi * (.06 + .88 * u)) + .30 * q * q * math.sin(math.pi * u))
    t.grid(ham, 12, 8, CANVAS.but(col=(.42, .20, .09)), thick=.008, smooth=75)
    for u, e in ((0, A), (1, B)):
        for v in (0, .5, 1):
            rod(t, ham(u, v), (e.x, e.y - .02, e.z), .006, ROPE, 4)
    bench(t, 4.15, -2.0, 1.5, 90, z=ZF)
    mug(t, 4.15, -1.6, ZF + .455)
    boots(t, 5.2, .75, ZF, -60)
    gutter(t, (2.4, -W - .18, 1.19), (6.0, -W - .18, 1.13), down=[(5.88, -W - .18, 1.02), (5.88, -W - .55, .96), (5.88, -W - .55, .88)])
    butt(t, 5.88, -W - .55, .80)
    tub(t, 6.35, 1.9), tub(t, 6.35, -1.9, fl=S("plastic", (.62, .40, .05), wear=0))
    duckboard(t, 6.4, 8.0, -.5, .5)
    for s in t.sides():                                            # plinth, water pipe with clips, airbricks
        y = W + .05
        rod(t, (-5.6, y + .05, .72), (3.55, y + .05, .72), .022, LEADP, 7), tube(t, [(3.55, y + .05, .72), (3.72, y + .05, .72), (3.72, y + .05, .05)], .022, LEADP, 7, bend=.06)
        for x in (-5.2, -3.2, -2.2, -.2, .7, 2.6):
            t.box(x - .015, x + .015, y, y + .08, .69, .75, DARK, e=.003)
        for x in (-2.7, .1, 2.9):
            t.box(x - .17, x + .17, y, y + .02, .92, 1.12, CONC, e=.006)
            for i in range(4):
                t.box(x - .13 + .075 * i, x - .09 + .075 * i, y + .02, y + .024, .95, 1.09, BLACKP.but(shade=.4), e=0)
    woodpile(t, -2.7, 3.50, 1.3, 3), crate(t, .15, 3.50, 0, .62, .42, .38, 3, text="socken"), drum(t, 2.85, 3.55, 0, NAVYB, h=.9)
    tap(t, .95, W + .10, .72, 90), bucket(t, .95, 3.55)
    bench(t, -2.7, -3.50, 1.5, 180), tub(t, -1.35, -3.52, r=.24, h=.32), crate(t, 2.5, -3.50, 0, .62, .42, .38, -4, text="enten"), crate(t, 2.52, -3.50, .40, .44, .36, .28, 12)
    bucket(t, 4.25, -.95, ZF)
    for s in t.sides():
        stones(t, [(6.95 + .42 * i, .85 + .08 * i) for i in range(3)])


# ---------------------------------------------------------------- field post office
PARCEL = S("canvas", (.42, .25, .115), wear=0, scale=1.7)
POSTY = S("paint", (.68, .40, .035), wear=.9)


def parcel(t, x, y, z, a, b, c, yaw=0, stamp=False):
    """parcel in brown paper, tied up with string"""
    with t.at(x, y, z, yaw=yaw):
        t.box(-a / 2, a / 2, -b / 2, b / 2, 0, c, PARCEL, e=.012)
        t.box(-.008, .008, -b / 2 - .005, b / 2 + .005, .002, c + .006, LINEN, e=0)
        t.box(-a / 2 - .005, a / 2 + .005, -.008, .008, .002, c + .006, LINEN, e=0)
        if stamp:
            t.decal("c_stamp", (a * .30, b * .28, c), (1, 0, 0), (0, 1, 0), .11)


def pigeonholes(t, w, h, nx, ny, d=.28, st=WOOD):
    """shelf with a back, in the frame of a wall (from x = 0, y = 0), sorted post in it"""
    t.box(0, w, 0, h, 0, .02, st, e=0)
    for i in range(nx + 1):
        t.box(w * i / nx - .01, w * i / nx + .01, 0, h, .02, d, st, e=.004)
    for j in range(ny + 1):
        t.box(0, w, h * j / ny - .01, h * j / ny + .01, .02, d + .004, st, e=.004)
    for i in range(nx):
        for j in range(ny):
            k = t.rnd.random()
            if t.lod == 0 and k < .8:
                for q in range(int(k * 9)):
                    t.box(w * i / nx + .03 + q * .018, w * i / nx + .036 + q * .018, h * j / ny + .01, h * j / ny + .01 + t.rnd.uniform(.10, .15), .05, d - .02, LINEN.but(shade=t.rnd.uniform(.7, 1)), e=0)


def mailbag(t, x, y, z=0.0, yaw=0, full=True, text="feldpost"):
    """canvas mail bag with its mouth tied up"""
    with t.at(x, y, z, yaw=yaw):
        P = [(.20, 0, 0, 0), (.30, .03, 0, 0), (.33, .14, .02, 0), (.31, .30, .04, .01), (.24, .46, .09, .03), (.13, .58, .16, .05), (.075, .64, .10, .06), (.11, .70, .28, .09), (.15, .76, .34, .12), (.10, .755, .30, .12), (.05, .68, .1, .09)]
        st = CANVAS.but(col=(.42, .36, .22))
        t.loft([[(r * math.cos(a) * (1 + f * math.sin(a * 7)) + dx, r * .86 * math.sin(a) * (1 + f * math.sin(a * 7)), zz + .012 * math.sin(a * 3) * (zz > .1)) for a in [k * math.pi / 14 for k in range(28)]] for r, zz, f, dx in P], st, smooth=75)
        tube(t, [(.06 + .088 * math.cos(a), .080 * math.sin(a), .64) for a in (0, 1.05, 2.1, 3.14, 4.2, 5.24)], .012, ROPE, 5, closed=True)
        t.decal(text, (.0, -.29, .24), (1, 0, 0), (0, 0, 1), .46, bend=True)


def scales(t, x, y, z, yaw=0):
    """letter scales with a dial"""
    with t.at(x, y, z, yaw=yaw):
        t.loft([[(a, b, 0) for a, b in rect(-.12, .12, -.10, .10, .02)], [(a, b, .05) for a, b in rect(-.11, .11, -.09, .09, .02)], [(a, b, .22) for a, b in rect(-.05, .05, -.05, .05, .02)]], RED, smooth=30)
        t.turn([(.02, .22), (.02, .26), (.14, .27), (.145, .285), (.13, .275), (0, .272)], STEEL, 14)
        t.decal("dial", (.088, 0, .125), (0, 1, 0), (-.25, 0, 1), .11, lift=.012)


def snail(t, x, y, z, yaw=0):
    """the slow post"""
    with t.at(x, y, z, yaw=yaw):
        b = S("plastic", (.30, .21, .11), wear=0)
        t.loft([[(px, w * math.cos(a * 1.0472), .002 + h * (.5 + .5 * math.sin(a * 1.0472))) for a in range(6)] for px, w, h in ((-.13, .006, .01), (-.07, .028, .03), (.02, .032, .045), (.09, .026, .05), (.12, .024, .085), (.145, .010, .08))], b, smooth=80)
        for s in (-1, 1):
            rod(t, (.13, s * .012, .075), (.16, s * .03, .125), .004, b, 5), t.ball((.16, s * .03, .127), .008, BLACKP, 6)
        sh = S("plastic", (.34, .15, .05), wear=0)
        tube(t, [(-.015 + r * math.cos(a), .0, .085 + r * math.sin(a)) for a, r in [(-1.9 + i * .55, .052 * (1 - i / 17)) for i in range(16)]], [.034 * (1 - i / 18) for i in range(16)], sh, 8)


@model(5.4)
def post_office(t):
    """field post office in the shape of a giant yellow letter box: the hatch is the counter, a pigeon loft sits on the top; 3 x 4 m"""
    W, ZF, ZS, X0, X1 = 1.45, .42, 1.95, -1.45, 1.30
    NA = (48, 24, 10)[t.lod]
    apron(t, .4, 0, 2.9, 2.6, .05)
    O = [(-W, ZF), (W, ZF), (W, ZS)] + arcs(0, ZS, W, 0, 180, NA)[1:-1] + [(-W, ZS)]
    grow = lambda e: [(-W - e, ZF - e), (W + e, ZF - e), (W + e, ZS)] + arcs(0, ZS, W + e, 0, 180, NA)[1:-1] + [(-W - e, ZS)]      # noqa: E731
    with t.on((X1, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.plate(O, X1 - X0, POSTY, e=0, z=X0 - X1, holes=[grow(-.05)], inner=CREAM, back=False)
        for z, d in ((-.05, .09), ((X0 - X1) / 2 - .03, .05), (X0 - X1 - .03, .07)):        # rims and riveted joint
            t.plate(grow(.022), d, POSTY, e=.010, z=z, holes=[grow(-.03)], smooth=30)
        if t.lod == 0:
            for z in ((X0 - X1) / 2 - .10, (X0 - X1) / 2 + .09):
                for i in range(23):
                    a = math.radians(4 + 172 * i / 22)
                    p, q = (W * math.cos(a), ZS + W * math.sin(a)), (math.cos(a), math.sin(a))
                    rod(t, (*p, z), (p[0] + q[0] * .010, p[1] + q[1] * .010, z), .013, POSTY, 5)
    # front: opening with the hatch let down, slot, signs
    with t.on((X1 - .03, 0, 0), (0, 1, 0), (0, 0, 1)):
        hole = rect(-1.08, 1.08, 1.20, 2.22, .07)
        t.plate(grow(-.04), .05, POSTY, e=0, z=-.05, holes=[hole], inner=POSTY)
        t.plate(rect(-1.15, 1.15, 1.13, 2.29, .12), .018, POSTY, e=.008, holes=[hole], back=False)
        t.box(-1.0, 1.0, 2.335, 2.835, 0, .035, POSTY, e=.010)        # name over the opening, slot under the counter
        t.decal("c_post", (0, 2.585, .035), (1, 0, 0), (0, 1, 0), 1.92)
        if t.lod == 0:
            for a in (-.96, .96):
                for b in (2.375, 2.795):
                    rod(t, (a, b, .03), (a, b, .045), .016, STEEL, 7)
        t.plate(rect(-.52, .52, .70, .98, .05), .035, POSTY.but(col=(.46, .26, .02)), e=.012, holes=[rect(-.44, .44, .77, .86)] if t.lod < 2 else [])
        t.box(-.44, .44, .76, .87, .0, .006, BLACKP.but(shade=.3), e=0)
        with t.at(0, .895, .035, roll=-50):
            t.box(-.47, .47, -.13, 0, 0, .012, POSTY, e=.004)
        rod(t, (-.48, .90, .038), (.48, .90, .038), .013, DARK, 7)
        t.decal("c_horn", (0, 3.06, 0), (1, 0, 0), (0, 1, 0), .86)
        t.decal("c_einwurf", (0, .62, .002), (1, 0, 0), (0, 1, 0), .56)
        with t.at(0, 1.17, .02, roll=-90):                           # hatch = counter
            t.plate(rect(-1.07, 1.07, -.90, 0, (.14, .14, .02, .02)), .03, POSTY, e=.008, z=-.04)
            for i in range(5):
                t.box(-1.02, 1.02, -.87 + .172 * i, -.87 + .172 * i + .168, -.01, .018, WOOD, e=.005)
        for s in (-1, 1):
            rod(t, (s * 1.0 - .09, 1.17, .02), (s * 1.0 + .09, 1.17, .02), .022, DARK, 8)
            rope(t, (s * 1.02, 1.20, .84), (s * 1.10, 2.10, .03), .02, .009, 6, DARK)
    block(t, X1, X1 + .9, -1.07, 1.07, .9, 1.2)
    block(t, X1 - .1, X1, -W, W, 0, 1.2), block(t, X0, X0 + .08, -W, W, 0, 3.0), block(t, X0, X1, -W, W, 2.5, 3.35)
    for s in (-1, 1):
        block(t, X0, X1, *sorted((s * W, s * (W - .08))), 0, 2.4)
    # back with its door
    with face(t, X0 + .03, 0, 0, 180):
        t.plate([(-a, b) for a, b in grow(-.04)][::-1], .05, POSTY, e=0, z=-.05)
        door(t, .55, ZF + .04, .85, 1.98, POSTY, POSTY, z=.005, steel=True)
        t.decal("b_rauchen", (-.62, 1.7, 0), (1, 0, 0), (0, 1, 0), .8)
        for i in range(2):
            t.box(.05, 1.05, .15 + .14 * i - .04, .15 + .14 * i, .02, .62 - .30 * i, WOOD, e=.008)
            for x in (.10, .96):
                t.box(x, x + .05, 0, .11 + .14 * i, .05, .58 - .30 * i, WOOD, e=.005)
    # floor and feet
    t.box(X0, X1, -W, W, ZF - .02, ZF + .05, WOOD, e=.0)
    for x in (X0 + .25, X1 - .25):
        for y in (-1.1, 1.1):
            t.box(x - .15, x + .15, y - .15, y + .15, -.1, ZF - .03, CONC, e=.02)
    # inside
    xp = -.25                                                      # partition behind the counter, whitewashed: shelf, calendar
    t.box(xp - .05, xp, -1.18, 1.18, ZF, 2.75, WALLP, e=0)
    with face(t, xp, .0, 0, 0):
        with t.at(-.95, 1.16, 0):
            pigeonholes(t, 1.35, 1.2, 6, 6, st=WOOD.but(shade=1))
        t.box(.55, .95, 1.55, 2.05, 0, .02, WOOD, e=.006), t.decal("c_sked", (.75, 1.80, .02), (1, 0, 0), (0, 1, 0), .36)
    mailbag(t, .45, .95, ZF + .45, 200), t.box(.15, .75, .65, 1.25, ZF + .05, ZF + .45, WOOD, e=.01)
    rod(t, (.85, 0, 3.30), (.85, 0, 2.25), .006, BLACKP, 4)
    with t.at(.85, 0, 2.02):
        t.turn([(.20, 0), (.19, .02), (.05, .10), (.03, .14), (0, .14)], GREENW.but(sl="paint"), 22, caps=False)
        t.ball((0, 0, .0), .06, LAMP, 10)
    # on the counter
    zc, xc = 1.215, X1 + .45
    scales(t, xc - .12, .72, zc, 0)
    parcel(t, xc, -.55, zc, .36, .46, .20, 8, True), parcel(t, xc - .02, -.50, zc + .2, .22, .30, .13, -14)
    with t.at(xc + .1, .15, zc, yaw=12):
        t.box(-.11, .11, -.15, .15, 0, .03, S("canvas", (.18, .05, .03), wear=0), e=.006)
        t.turn([(.035, .03), (.03, .06), (.016, .065), (.014, .10), (.022, .13), (0, .14)], WOOD, 10)
    with t.at(xc + .22, .48, zc):
        t.turn([(.05, 0), (.05, .01), (.045, .025), (.02, .05), (.008, .055), (.008, .065), (0, .066)], BRASS, 12)
    # flag: there is post
    with t.on((.75, W + .03, 1.55), (-1, 0, 0), (0, 0, 1)):
        t.turn([(.07, 0), (.07, .04), (.03, .05), (.03, .07), (0, .07)], DARK, 12)
        with t.at(0, 0, .045, yaw=-6):
            t.box(-.03, .03, -.05, 1.15, 0, .016, RED, e=.005)
            t.plate(soften([(-.03, .78), (.48, .78), (.48, 1.15), (-.03, 1.15)], .03), .016, RED, e=.005)
    for s, n in ((1, "c_taube"), (-1, "tormenta")):
        with face(t, 0, s * W, 0, 90 * s):
            t.decal(n, (.28 if s > 0 else 0, 1.25, 0), (1, 0, 0), (0, 1, 0), 1.3 if s > 0 else 1.8)
    # pigeon loft
    zl = ZS + W + .18
    for x in (-.75, .15):
        for s in (-1, 1):
            t.keep = True
            t.box(x - .04, x + .04, s * .48 - .04, s * .48 + .04, zl - .36, zl, GREENW, e=.006)
            t.keep = False
    t.box(-.95, .62, -.68, .68, zl, zl + .05, WOOD, e=.008)
    with t.on((.25, 0, zl + .05), (0, 1, 0), (0, 0, 1)):
        holes = [[(x - .08, y), (x + .08, y)] + arcs(x, y + .11, .08, 0, 180, 6) for x, y in ((-.36, .12), (-.12, .12), (.12, .12), (.36, .12), (-.24, .50), (0, .50), (.24, .50))]
        g = [(-.55, 0), (.55, 0), (.55, .62), (0, 1.02), (-.55, .62)]
        t.plate(g, .03, CREAM, e=.005, z=-.03, holes=holes if t.lod < 2 else [], grain=(1, 0, 0))
        t.plate(g, 1.02, BLACKP.but(shade=.3, sl="plastic"), e=0, z=-1.14) if t.lod < 2 else t.plate(g, 1.1, CREAM, e=0, z=-1.13)
        t.plate(g, .03, CREAM, e=.005, z=-1.17, grain=(1, 0, 0))
        for s in (-1, 1):
            t.box(*sorted((s * .55, s * .58)), 0, .62, -1.17, 0, CREAM, e=.005, grain=(0, 0, 1))
            for z in (0, -1.17):
                t.box(*sorted((s * .52, s * .595)), 0, .62, z - .005, z + .02, GREENW, e=.004)
        for y, w in ((.085, .5), (.465, .36)):
            t.box(-w, w, y, y + .022, 0, .17, WOOD, e=.005)
    for s in t.sides():
        for i in range(4):                                         # boards of the roof overlap
            a, b = (.68 - .165 * i, zl + .60 + .12 * i), (.68 - .165 * i - .20, zl + .60 + .12 * i + .145)
            t.panel((.40, a[0], a[1]), (-1.05, a[0], a[1]), (-1.05, b[0], b[1]), (.40, b[0], b[1]), .022, S("painted_wood", (.27, .075, .04), wear=0), e=.005, grain=(1, 0, 0))
    t.box(-1.07, .42, -.05, .05, zl + 1.085, zl + 1.125, DARK, e=.008)
    dark = S("canvas", (.10, .11, .13), wear=0)
    for p in ((.37, -.30, zl + .157, 20), (.40, .36, zl + .157, -50, dark), (.0, 0, zl + 1.125, 100), (-.5, .02, zl + 1.125, 170, LINEN), (xc + .25, -.98, zc, 160), (.72, W + .10, 2.70, 200, dark)):
        pigeon(t, *p)
    # ladder to the loft, and things waiting
    with t.at(-1.0, -2.13, 0, roll=-15):
        for x in (-.2, .2):
            t.box(x - .025, x + .025, -.02, .02, 0, 3.15, WOOD, e=.006)
        for i in range(10):
            rod(t, (-.2, 0, .25 + .30 * i), (.2, 0, .25 + .30 * i), .016, WOOD, 6)
    duckboard(t, 2.0, 3.3, -.95, .95)
    parcel(t, 1.95, 1.55, 0, .62, .5, .42, 18, True), parcel(t, 1.98, 1.50, .42, .42, .34, .26, -8, True), parcel(t, 1.55, 2.05, 0, .3, .3, .3, 40)
    mailbag(t, 1.75, -1.62, 0, 50)
    mailbag(t, 2.25, -1.85, 0, 110)
    bench(t, -.1, 2.15, 1.3, 180)
    snail(t, -.3, 2.12, .455, 20), parcel(t, .2, 2.12, .455, .22, .16, .10, 10)
    tub(t, 1.05, 2.75, r=.26, h=.32)
    stones(t, [(3.45 + .1 * i, 1.15 + .35 * i) for i in range(3)] + [(3.45 + .1 * i, -1.15 - .35 * i) for i in range(3)])


# ---------------------------------------------------------------- beach bar
SILK = (S("canvas", (.60, .27, .07), wear=0), S("canvas", (.66, .62, .50), wear=0))


def canopy(t, x, y, r, top, edge, n=16, tilt=0.0, hang=.0):
    """parachute hung up at its crown: gores in two colours bulge between the seams, scalloped rim. Returns the points of the seams at the rim"""
    def pt(a, f, b, c=0.0):
        """a: angle, f: share of the radius, b: 0 on a seam .. 1 in the middle of a gore, c: across the gore, -1 to 1"""
        rr = r * f * (1 - .055 * b * f ** 3)
        z = top - (top - edge) * (.62 * f + .38 * f ** 4) - .05 * math.sin(math.pi * f) + .085 * b * math.sin(math.pi * min(1, f * .9)) + .06 * b * f ** 4
        k = round(a * n / 2 / math.pi) * 1.7
        z += b ** .5 * (.020 * math.sin(13 * c + 5 * f + k) * max(0, f - .45) + .016 * math.sin(9 * f - 7 * abs(c) + k) * (1 - f) * f * 3)     # folds run from the seams into the cloth
        return (x + rr * math.cos(a), y + rr * math.sin(a), z + tilt * rr * math.cos(a) + hang * math.sin(a * 3 + 1) * f * f)
    q = 2 * math.pi / n
    for g in range(n):
        t.grid(lambda u, v, g=g: pt(q * (g + v), .07 + .93 * u, 1 - (2 * v - 1) ** 2, 2 * v - 1), 10, 6, SILK[g % 2].but(shade=t.rnd.uniform(.9, 1)), thick=.008, back=SILK[g % 2].dark(.72), smooth=75)
        for f in ((.26, .49, .74) if g % 2 else (.37, .62, .86)) if t.lod == 0 else ():       # sewn joints across
            tube(t, [V(pt(q * (g + i / 6), f, 1 - (i / 3 - 1) ** 2, i / 3 - 1)) + V((0, 0, .002)) for i in range(7)], .006, SILK[g % 2].dark(.55), 3, caps=False)
    rim = [pt(q * g, 1.0, 0) for g in range(n)]
    for g in range(n):
        tube(t, [V(pt(q * g, f, 0)) + V((0, 0, .004)) for f in (.07, .17, .3, .4, .5, .6, .7, .85, 1.0)], .010, SILK[1].dark(.6), 5)
        tube(t, [pt(q * (g + i / 4), 1.0, 1 - (i / 2 - 1) ** 2, i / 2 - 1) for i in range(5)], .012, SILK[1].dark(.6), 5, caps=False)
    tube(t, [pt(2 * math.pi * g / n, .07, 0) for g in range(n)], .02, DARK, 6, closed=True)
    return rim


def bulbs(t, a, b, n, sag=.25):
    """chain of bulbs, a few of them coloured"""
    a, b = V(a), V(b)
    rope(t, a, b, sag, .007, 10, BLACKP)
    for i in range(1, n if t.lod == 0 else 0):
        u = i / n
        p = a.lerp(b, u) - V((0, 0, sag * 4 * u * (1 - u)))
        rod(t, p, p - V((0, 0, .05)), .014, BLACKP, 5)
        with t.at(*(p - V((0, 0, .05))), scale=(1, 1, -1)):       # pear shape
            t.turn([(.016, .0), (.034, .034), (.037, .056), (.022, .084), (0, .091)], (LAMP, S("plastic", (.75, .24, .02), 2, wear=0), LAMP, LAMPR)[i % 4], 9, caps=False, smooth=85)


def spool(t, x, y, r=.45, h=.62):
    """cable drum as a table"""
    with t.at(x, y, 0):
        for z in (0, h - .05):
            t.turn([(r, z), (r, z + .05)], WOOD, 20, smooth=20)
        t.turn([(r * .45, .05), (r * .45, h - .05)], WOOD.dark(.8), 12, caps=False)
        t.turn([(.05, h), (.05, h + .006), (0, h + .006)], BLACKP, 10)


def drink(t, x, y, z):
    coconut(t, x, y, z, .07, True)
    rod(t, (x + .01, y, z + .05), (x + .06, y + .01, z + .19), .005, RED, 5)


@model(7.0)
def bar_hut_b(t):
    """beach bar under a hung-up parachute: round canopy of 6 m on a palm trunk, counter of drums and crates in an arc, lean-to of corrugated sheets behind"""
    apron(t, 0, 0, 3.7, 3.6, .04, p=2.2)
    cx, cy = .35, 0
    # trunk as the mast
    tube(t, [(cx - .06, cy, -.1), (cx + .05, cy, 1.2), (cx - .03, cy, 2.6), (cx, cy, 4.15)], [.15, .13, .11, .10], WOOD.but(col=(1, 1, 1)), 12)
    rim = canopy(t, cx, cy, 3.05, 4.0, 2.45, hang=.10)
    for i, p in enumerate(rim):
        if i in (1, 3, 5, 11, 13, 15):                             # poles at the rim, guyed
            a = 2 * math.pi * i / 16
            b = (cx + 3.15 * math.cos(a), cy + 3.15 * math.sin(a), -.1)
            tube(t, [b, ((b[0] + p[0]) / 2 + .04, (b[1] + p[1]) / 2, p[2] / 2), (p[0] + .05 * math.cos(a), p[1] + .05 * math.sin(a), p[2] + (.95 if i in (1, 15) else .10))], .042, WOOD, 8)
            tube(t, [(p[0] + .05 * math.cos(a) + .052 * math.cos(k), p[1] + .05 * math.sin(a) + .052 * math.sin(k), p[2] + .01 + .008 * k) for k in range(0, 13)], .010, ROPE, 5)
            e = (cx + 4.1 * math.cos(a), cy + 4.1 * math.sin(a), .10)
            rope(t, (p[0], p[1], p[2] + .03), e)
            peg(t, e[0], e[1], math.degrees(a) + 180)
    # lean-to
    xb = -2.55
    for y in (-1.95, -.65, .62, 1.95):                             # frame: posts up to the rim of the canopy, rails, top plate lashed to the cloth
        t.box(xb - .055, xb + .055, y - .055, y + .055, -.1, 2.50, WOOD, e=.01)
        for s in (-1, 1):
            if abs(y + s * .4) < 1.9:
                t.panel((xb - .03, y + s * .03, 2.02), (xb + .03, y + s * .03, 2.02), (xb + .03, y + s * .42, 2.44), (xb - .03, y + s * .42, 2.44), .05, WOOD, e=.005) if s > 0 else t.panel((xb + .03, y - .03, 2.02), (xb - .03, y - .03, 2.02), (xb - .03, y - .42, 2.44), (xb + .03, y - .42, 2.44), .05, WOOD, e=.005)
        tube(t, [(xb + .075 * math.cos(k * .9), y + .075 * math.sin(k * .9), 2.40 + .012 * k) for k in range(15)], .010, ROPE, 5)
    t.box(xb - .05, xb + .05, -2.15, 2.15, 2.44, 2.53, WOOD, e=.01)
    for z in (.22, 1.10, 1.92):
        t.box(xb - .105, xb - .055, -2.02, 2.02, z, z + .09, WOOD, e=.008)
    for i in range(9 if t.lod == 0 else 0):                         # lashing between the top plate and the canopy
        y = -1.6 + .4 * i
        rope(t, (xb, y, 2.50), (xb + .25, y + .1, 2.78 - .10 * abs(y)), r=.006)
    rusty = S("corr", (.35, .12, .07), wear=0)
    sheet(t, (xb - .125, 2.02, .02), (xb - .125, .60, .02), (xb - .125, .60, 2.06), (xb - .125, 2.02, 2.06), CORRG)
    sheet(t, (xb - .145, .68, .05), (xb - .145, -.72, .03), (xb - .145, -.72, 2.10), (xb - .145, .68, 2.12), CORR)
    sheet(t, (xb - .125, -.64, .02), (xb - .125, -2.02, .02), (xb - .125, -2.02, 2.05), (xb - .125, -.64, 2.05), rusty)
    for y in (1.9, 1.3, .64, 0, -.66, -1.3, -1.9) if t.lod == 0 else ():
        for z in (.265, 1.145, 1.965):
            rod(t, (xb - .15, y, z), (xb - .165, y, z), .017, STEEL, 7)
    block(t, xb - .1, xb, -1.9, 1.9, 0, 2)
    with face(t, xb + .05, 0, 0, 0):
        for z in (1.0, 1.42):
            t.box(-1.5, 1.5, z, z + .03, -.02, .24, WOOD, e=.006)
            for x in (-1.3, 0, 1.3):
                t.box(x - .02, x + .02, z - .14, z, -.02, .16, WOOD, e=.004)
        for i in range(17 if t.lod < 2 else 0):
            c = t.rnd.choice([(.07, .26, .11), (.42, .20, .04), (.10, .28, .36), (.55, .52, .42), (.45, .06, .03)])
            x, z = -1.4 + .17 * i, (1.03, 1.45)[i % 2]
            with t.at(x, z, .11, roll=-90):
                bottle(t, 0, 0, 0, S("plastic", c, 3, wear=0), t.rnd.uniform(.03, .042), t.rnd.uniform(.22, .34))
    # bar: an arc of drums with a crate between them, top of planks
    R = 1.75
    ang = [-66, -33, 0, 33, 66]
    for i, a in enumerate(ang):
        q = math.radians(a)
        x, y = cx - 1.05 + R * math.cos(q), R * math.sin(q)
        if i % 2 == 0:
            drum(t, x, y, 0, (OLIVE, YELLOW, NAVYB, RED, TEALP)[i], h=.96)
        else:
            crate(t, x, y, 0, .62, .48, .48, a + 90, text="kokos")
            crate(t, x, y, .50, .62, .46, .45, a + 90 + 4, text="enten")
    def arcpl(r0, r1, a0, a1, z0, z1, st, n):
        for i in range(n):
            b0, b1 = math.radians(a0 + (a1 - a0) * i / n), math.radians(a0 + (a1 - a0) * (i + 1) / n - .5)
            o = [(r0 * math.cos(b0), r0 * math.sin(b0)), (r1 * math.cos(b0), r1 * math.sin(b0)), (r1 * math.cos(b1), r1 * math.sin(b1)), (r0 * math.cos(b1), r0 * math.sin(b1))]
            with t.at(cx - 1.05, 0, 0):
                t.plate(o, z1 - z0, st, e=.006, z=z0, grain=(math.cos(b0), math.sin(b0), 0))
    arcpl(R - .36, R + .42, -80, 80, .98, 1.02, WOOD, 26 if t.lod == 0 else 10)
    for a in (-78, -52, -26, 0, 26, 52):
        q0, q1 = math.radians(a), math.radians(a + 26)
        t.solid([(cx - 1.05 + r * math.cos(q), r * math.sin(q), z) for r in (R - .3, R + .35) for q in (q0, q1) for z in (0, 1.02)])
    bar = lambda a, r=R: (cx - 1.05 + r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))      # noqa: E731
    for a, r in ((-44, R + .2), (4, R + .25), (38, R + .1)):
        drink(t, *bar(a, r), 1.02)
    for a in (-60, -56, 12):
        bottle(t, *bar(a, R - .05), 1.02)
    mug(t, *bar(20), 1.02)
    for a in (-52, -18, 16, 50):
        x, y = bar(a, R + .85)
        stool(t, x, y, 0, .68)
    with t.at(*bar(-22, R + .02), 1.02):                           # shaker and ice bucket
        t.turn([(.045, 0), (.055, .15), (.035, .19), (.03, .23), (0, .24)], STEEL, 12)
    # sign on two ropes, menu, bulbs
    with t.on((rim[1][0] + .10, 0, 2.98), (0, 1, 0), (0, 0, 1)):     # high up between the two front poles, in the sun
        t.box(-1.36, 1.36, -.31, .31, -.03, 0, WOOD, e=.008)
        for s in (-1, 1):
            t.box(-1.36, 1.36, *sorted((s * .31, s * .27)), 0, .018, WOOD, e=.005), t.box(s * 1.14 - .04, s * 1.14 + .04, -.31, .31, -.06, -.03, WOOD, e=.006)
        t.decal("c_bar", (0, 0, 0), (1, 0, 0), (0, 1, 0), 2.16)
    with t.at(2.75, 1.75, 0, yaw=20):                              # menu board on the sand
        for s in (-1, 1):
            with t.at(s * .17, 0, 0, pitch=-s * 11):
                t.box(-.012, .012, -.33, .33, .05, .95, WOOD, e=.006)
                with face(t, s * .012, 0, 0, 0 if s > 0 else 180):
                    t.decal("c_menu", (0, .56, 0), (1, 0, 0), (0, 1, 0), .58, .62)
    bulbs(t, V(rim[1]) + V((0, 0, -.02)), V(rim[15]) + V((0, 0, -.02)), 10, .24)
    bulbs(t, V(rim[1]) + V((0, 0, -.05)), V(rim[5]) + V((0, 0, -.05)), 11, .3), bulbs(t, V(rim[15]) + V((0, 0, -.05)), V(rim[11]) + V((0, 0, -.05)), 11, .3)
    spool(t, 1.9, -2.1)
    drink(t, 1.95, -2.15, .626)
    for x, y in ((1.25, -2.35), (2.45, -1.65)):
        crate(t, x, y, 0, .46, .40, .42, x * 40)
    for i in range(6):
        coconut(t, -1.2 + .19 * (i % 3) + .09 * (i // 3), 2.35 + .15 * (i // 3), .15 * (i // 4))
    board(t, xb - .19, -1.2)
    tub(t, .2, 2.75, fl=S("plastic", (.62, .40, .05), wear=0))
    bucket(t, -1.6, -2.1)


NAVYB = S("paint", (.05, .13, .21))
TEALP = S("paint", (.06, .21, .19))


def board(t, x, y, lean=14):
    """surfboard with a repaired shark bite, leaning against a wall that looks to -x"""
    with t.at(x - .48, y, 0, pitch=lean):
        R = []
        for i in range(13):
            u = i / 12
            w = .27 * (1 - abs(2 * u - 1) ** 2.6) ** .6 + .004
            R.append([(.035 * math.sin(a) * min(1, w * 6) + .10 * max(0, u - .7) ** 1.5, w * math.cos(a) * (.55 if i == 9 and math.cos(a) > 0 else 1), 2.15 * u) for a in [k * math.pi / 4 for k in range(8)]])
        t.loft(R, S("paint", (.62, .58, .46)), smooth=70)
        t.box(-.055, -.038, -.02, .02, .03, 2.0, RED, e=0) if t.lod < 2 else None


@model(7.0)
def bar_hut(t):
    """beach bar under an upturned old rowing boat on drums and crates, with a parachute as an awning to the front; 6 x 6 m"""
    apron(t, .3, 0, 3.7, 3.4, .04, p=2.4)
    XB, L, B, D = -1.15, 2.75, 1.12, .92
    HULL, KEEL = S("painted_wood", (.085, .23, .25), wear=0), S("painted_wood", (.34, .075, .045), wear=0)
    def sec(u):
        """half width, height of the gunwale and of the keel at u = -1 (transom) .. 1 (stem)"""
        w = B * (1 - ((u + .15) / 1.15) ** 2.2) ** .9 if -.15 < u < 1 else .004 if u >= 1 else B * (1 - .30 * ((-u - .15) / .85) ** 2)
        return max(.004, w), 2.12 - .30 * abs(u) ** 2.2 * (1.5 if u > 0 else .6), 2.12 + D - .36 * max(0, u) ** 3 - .05 * u * u
    yy = lambda s, h: s * L + .42 * max(0, s) ** 3 * (1 - 1.9 * max(0, h) ** 1.3)      # the stem rakes: gunwale far out, keel short      # noqa: E731
    PR = [(1.0, 0), (1.03, .17), (1.01, .34), (.95, .51), (.82, .68), (.58, .84), (.28, .95), (.03, 1.0)]
    sharp = lambda p, s: p ** (1 + 1.6 * max(0, s) ** 2) if p < 1 else p       # round amidships, wedge at the bow      # noqa: E731
    def hullp(side, s, k, v, out=0.0):
        (p0, h0), (p1, h1) = PR[k], PR[k + 1]
        w, g, kz = sec(s)
        h = h0 + (h1 - h0) * v
        lap = .018 * (1 - v) + out
        return (XB + side * (w * (sharp(p0, s) * (1 - v) + sharp(p1, s) * v) + lap), yy(s, h), g + (kz - g) * h - .01 * (1 - v) + (lap if k > 4 else 0))
    for side in (-1, 1):
        for k in range(7):                                         # clinker planks, each laps over the next
            fn = lambda u, v, k=k, side=side: hullp(side, -1 + 2 * (u if side > 0 else 1 - u), k, v)      # noqa: E731
            t.grid(fn, 24, 1, KEEL if k > 3 else HULL, thick=.02, back=WOOD.dark(.8), smooth=40)
        tube(t, [(XB + side * (sec(s)[0] + .02), yy(s, 0), sec(s)[1]) for s in [-1 + i / 9 for i in range(19)]], .035, WOOD, 6)      # gunwale
    for y0 in (-2.05, 1.85):                                       # cross beams on the drums, wedges, straps over the keel
        s0 = y0 / L
        w, g, kz = sec(s0)
        x1, zb = max(w + .12, 1.06), min(1.965, g - .005)
        t.box(XB - x1, XB + x1, y0 - .07, y0 + .07, 1.84, zb, WOOD, e=.012)
        for side in (-1, 1):
            with t.on((XB + side * (w + .03), y0 + .06 * side, zb), (side, 0, 0), (0, 0, 1)):
                t.plate([(0, 0), (.15, 0), (0, .13)], .12, WOOD, e=.006)
            P = [V((XB + side * (x1 - .06), y0, zb - .06))] + [V(hullp(side, s0, k, v, .030)) for k in range(7) for v in (0, .5)] + [V((XB, y0, kz + .085))]
            def strap(u, v, P=P, side=side):
                q = u * (len(P) - 1)
                i = min(int(q), len(P) - 2)
                p = P[i].lerp(P[i + 1], q - i)
                return (p.x, y0 + (v - .5) * .075, p.z)
            t.grid(strap if side < 0 else lambda u, v, f=strap: f(1 - u, v), len(P) - 1, 1, OCHRE.dark(.8), thick=.008, smooth=60)
            p = P[1].lerp(P[0], .45)
            t.box(p.x - .03, p.x + .03, y0 - .055, y0 + .055, p.z - .07, p.z + .07, STEEL, e=.008)
    w, g, kz = sec(-1)
    with face(t, XB, -L + .02, 0, -90):                            # transom
        t.plate([(-w * p, g + (kz - g) * h) for p, h in PR] + [(w * p, g + (kz - g) * h) for p, h in reversed(PR)], .04, HULL, e=.006, z=-.02)
        t.decal("t042", (0, g + .42, .02), (1, 0, 0), (0, 1, 0), .9)
    tube(t, [(XB, yy(s, 1), sec(s)[2] + .03) for s in [-1 + i / 8 for i in range(17)]] + [(XB, yy(1, h) + .03, sec(1)[1] + (sec(1)[2] - sec(1)[1]) * h) for h in (.92, .8, .6, .4, .2, 0, -.06)], .045, WOOD, 7)      # keel and stem
    w, g, kz = sec(1)
    tube(t, [(XB + .07 * math.cos(a), yy(1, .3) + .09, g + .30 + .07 * math.sin(a)) for a in [k * .6283 for k in range(10)]], .012, DARK, 6, closed=True)      # ring with the rest of its rope
    tube(t, [(XB + .01, yy(1, .3) + .10, g + .24), (XB + .03, yy(1, .3) + .12, g - .15), (XB - .02, yy(1, .3) + .11, g - .55), (XB + .02, yy(1, .3) + .12, g - .72)], .016, ROPE, 6)
    for s in (-.55, 0, .5):                                        # thwarts seen from below
        w, g, kz = sec(s)
        t.box(XB - w, XB + w, s * L - .12, s * L + .12, g + .16, g + .20, WOOD, e=.006)
    t.solid([(XB + q * sec(s)[0], s * L, z) for s in (-1, 0, .9) for q in (-1, 1) for z in (sec(s)[1], sec(s)[2])])
    # supports: pillars of drums and crates
    for y, c in ((-2.05, (NAVYB, YELLOW)), (1.85, (RED, OLIVE))):
        g = sec(y / L)[1]
        for s in (-1, 1):
            x = XB + s * .70
            drum(t, x, y, 0, c[0] if s > 0 else c[1], h=.94, text="diesel" if s * y < 0 else None, turn=12 + 9 * y)
            drum(t, x, y + .02, .94, c[1] if s > 0 else c[0], h=.90)
    # back wall of sheets
    xb = XB - .98
    for i, (y0, y1, z0, z1, st) in enumerate(((1.75, .48, .0, 2.0, CORRG), (.56, -.72, .05, 2.12, CORR), (-.64, -1.95, .0, 1.98, S("corr", (.35, .12, .07), wear=0)))):
        x = xb - .015 * (i % 2)
        sheet(t, (x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1), st)
    for z in (.5, 1.6):
        t.box(xb + .012, xb + .07, -1.9, 1.75, z, z + .08, WOOD, e=.006)
    block(t, xb - .05, xb + .05, -1.95, 1.75, 0, 2.1)
    with face(t, xb + .07, 0, 0, 0):
        for z in (.98, 1.36):
            t.box(-1.45, 1.45, z, z + .03, -.01, .24, WOOD, e=.006)
        for i in range(18 if t.lod < 2 else 0):
            c = t.rnd.choice([(.07, .26, .11), (.42, .20, .04), (.10, .28, .36), (.55, .52, .42), (.45, .06, .03)])
            with t.at(-1.38 + .16 * i, (1.01, 1.39)[i % 2], .11, roll=-90):
                bottle(t, 0, 0, 0, S("plastic", c, 3, wear=0), t.rnd.uniform(.03, .042), t.rnd.uniform(.22, .30))
    hanging(t, xb + .55, -.75, 1.78), hanging(t, xb + .55, .75, 1.78)
    # counter
    xc = XB + 1.02
    for i, (y, n) in enumerate(((-1.28, "kokos"), (-.55, "enten"), (.18, "munition"), (.95, "kartoffeln"))):
        st = (WOOD, GREENW, WOOD.but(shade=.62), OCHREW)[i]
        crate(t, xc, y, 0, (.70, .66, .72, .62)[i], .44, .48, 90 + (i * 7 % 5 - 2), st, text=n)
        crate(t, xc, y + .03, .50, .68, .44, .46, 90 - (i * 5 % 7 - 3), st=(TEAL, WOOD.but(shade=.7), WOOD, WOOD.but(shade=.85))[i], text=("socken", "kokos", "zerbrechlich", "enten")[i])
    for i in range(3):
        t.box(xc - .34 + .235 * i, xc - .34 + .235 * i + .225, -1.72, 1.50, .985, 1.025, WOOD, e=.008)
    block(t, xc - .34, xc + .36, -1.72, 1.5, 0, 1.02)
    drink(t, xc + .2, -1.1, 1.025), drink(t, xc + .15, .9, 1.025), drink(t, xc + .22, 1.15, 1.025)
    bottle(t, xc - .1, -.3, 1.025), bottle(t, xc - .16, -.18, 1.025, r=.03), mug(t, xc + .1, .35, 1.025)
    with t.at(xc - .05, .15, 1.025):
        t.turn([(.045, 0), (.055, .15), (.035, .19), (.03, .23), (0, .24)], STEEL, 12)
    for y in (-1.25, -.5, .3, 1.05):
        stool(t, xc + .78 + .07 * math.sin(y * 5), y, 0, .68)
    # awning: a cut of the parachute from the gunwale to two oars
    OA = [(3.05, -2.15, 2.30), (3.05, 2.05, 2.24)]
    n = 7
    for g in range(n):
        def aw(u, v, g=g):
            y = (g + v) / n
            b = 1 - (2 * v - 1) ** 2
            s0 = -.72 + 1.40 * y
            w, gz, kz = sec(s0)
            A = V((XB + w + .05, s0 * L, gz + .10))
            e = V(OA[0]).lerp(V(OA[1]), y)
            e.z -= .42 * (4 * y * (1 - y)) ** .8 * 1.0 - .0
            e.x -= .42 * 4 * y * (1 - y) + .09 * (1 - b)
            p = A.lerp(e, u)
            d0, d1 = math.hypot(1 - u, y), math.hypot(1 - u, 1 - y)
            fold = .045 * (math.sin(16 * math.atan2(y, 1.001 - u)) * math.exp(-3.2 * d0) + math.sin(16 * math.atan2(1 - y, 1.001 - u)) * math.exp(-3.2 * d1)) * min(1, 6 * min(d0, d1)) * (t.lod == 0)
            return (p.x, p.y, p.z - .16 * math.sin(math.pi * u) + .06 * b * math.sin(math.pi * min(1, u + .1)) + fold + .012 * math.sin(u * 9 + g * 2.1) * b)
        t.grid(aw, 12, 5, SILK[g % 2].but(shade=t.rnd.uniform(.9, 1)), thick=.007, back=SILK[g % 2].dark(.72), smooth=75)
        tube(t, [aw(1, v / 5) for v in range(6)], .013, SILK[1].dark(.6), 5, caps=False)      # hem
        tube(t, [V(aw(u / 12, 0)) + V((0, 0, .003)) for u in range(13)], .007, SILK[1].dark(.6), 4, caps=False)
        for v in (.02, .5) if t.lod == 0 else ():                  # eyelets, tied to the gunwale
            p, q = V(aw(.025, v)), V(aw(0, v))
            tube(t, [p + V((.022 * math.cos(a), .022 * math.sin(a), .008)) for a in [k * 1.0472 for k in range(6)]], .006, BRASS, 4, closed=True)
            tube(t, [p, p + V((-.05, 0, .05)), q + V((-.10, .01, .10)), q + V((-.17, 0, .03))], .007, ROPE, 4)
    for (x, y, z), s in zip(OA, (-1, 1)):                          # oars
        rod(t, (x + .10, y + s * .06, -.1), (x, y, z + .12), .030, WOOD, 8)
        with t.at(x, y, z + .10):                                  # blade: oval neck that runs out into a thin spoon
            n = (10, 6, 4)[t.lod]
            t.loft([[(d * math.cos(a) + .10 * max(0, h - .35) ** 2, w * math.sin(a), h) for a in [2 * math.pi * k / n for k in range(n)]] for h, d, w in ((0, .030, .030), (.10, .027, .034), (.22, .020, .060), (.34, .014, .082), (.52, .010, .092), (.66, .008, .090), (.73, .007, .074), (.755, .004, .045))], WOOD, smooth=75)
            if t.lod == 0:
                tube(t, [(.034 * math.cos(k), .034 * math.sin(k), -.16 + .006 * k) for k in range(20)], .008, ROPE, 4)
        rope(t, (x, y, z + .04), (x + 1.0, y + s * .55, .1)), peg(t, x + 1.0, y + s * .55, 180 - s * 25)
    bulbs(t, (XB + 1.15, -1.95, 2.0), OA[0], 8, .18), bulbs(t, (XB + 1.1, 1.85, 1.98), OA[1], 8, .18)
    # sign on the keel, seen from far
    with t.on((XB + .42, 0, 3.06), (0, 1, 0), (-.18, 0, 1)):
        t.box(-1.1, 1.1, -.05, .48, -.03, 0, WOOD, e=.008)
        t.decal("c_bar", (0, .215, 0), (1, 0, 0), (0, 1, 0), 2.0)
        for s in (-.8, .8):
            t.box(s - .03, s + .03, -.45, .40, -.07, -.03, WOOD, e=.006)
            rod(t, (s, .36, -.05), (s, -.22, -.52), .015, DARK, 5)
    with t.at(2.35, 2.55, 0, yaw=35):                              # menu board
        for s in (-1, 1):
            with t.at(s * .17, 0, 0, pitch=-s * 11):
                t.box(-.012, .012, -.33, .33, .05, .95, WOOD, e=.006)
                with face(t, s * .012, 0, 0, 0 if s > 0 else 180):
                    t.decal("c_menu", (0, .56, 0), (1, 0, 0), (0, 1, 0), .58, .62)
    spool(t, 2.05, -1.2)
    drink(t, 2.15, -1.2, .626), mug(t, 1.9, -1.05, .626)
    crate(t, 2.1, -2.05, 0, .46, .40, .42, 20), crate(t, 2.85, -1.15, 0, .46, .40, .42, 75)
    chair(t, 2.0, 1.25, -25)
    for i in range(7):
        coconut(t, XB + .2 + .18 * (i % 3) + .09 * (i // 3), 2.75 + .15 * (i // 3) % .3, .15 * (i // 5))
    board(t, xb - .04, .1)
    pigeon(t, XB, -2.3, 3.10, 60, LINEN)
    tub(t, .45, 2.35, fl=S("plastic", (.62, .40, .05), wear=0))
    bucket(t, .1, -2.15)


def chair(t, x, y, yaw=0):
    """deck chair with a sagging cloth"""
    with t.at(x, y, 0, yaw=yaw):
        for s in (-1, 1):
            rod(t, (-.55, s * .30, .95), (.50, s * .30, .02), .020, WOOD, 6)
            rod(t, (-.45, s * .26, .02), (.55, s * .26, .48), .020, WOOD, 6)
        for a in ((-.55, .95), (.55, .48)):
            rod(t, (a[0], -.30, a[1]), (a[0], .30, a[1]), .018, WOOD, 6)
        for k in range(5):
            t.grid(lambda u, v, k=k: (.55 - 1.10 * v, -.24 + .096 * (k + u), .48 + .47 * v - .42 * math.sin(math.pi * v) ** .9 * (1 - .15 * v)), 1, 10, SILK[1] if k % 2 else CUSHION, thick=.006, smooth=70)


# ---------------------------------------------------------------- wash house
LEADP = S("steel", (.36, .37, .36), wear=0)


def tap(t, x, y, z, yaw=0):
    """brass tap on a wall that looks to yaw"""
    with face(t, x, y, z, yaw):
        t.turn([(.022, 0), (.022, .01), (.012, .012), (.012, .05)], BRASS, 8)
        tube(t, [(0, 0, .03), (0, .005, .11), (0, -.055, .11)], .012, BRASS, 7, bend=.03)
        rod(t, (0, 0, .06), (0, .05, .06), .007, BRASS, 5)
        t.box(-.035, .035, .045, .057, .052, .068, RED, e=.004)


def shower(t, x, y, z, yaw=0, top=.25):
    """shower rose on a bent pipe with a pull chain; z = height of the rose, top: how far the pipe starts above it"""
    with face(t, x, y, z, yaw):
        tube(t, [(0, top, .02), (0, top, .32), (0, .07, .32)], .016, LEADP, 7, bend=.06)
        with t.on((0, 0, .32), (1, 0, 0), (0, 0, -1)):
            t.turn([(.095, 0), (.095, .012), (.03, .05), (.02, .08), (0, .08)], BRASS, 16, smooth=30)
        tube(t, [(.06, top, .25), (.10, top - .05, .25), (.10, -.35, .25)], .004, DARK, 4)
        t.ball((.10, -.37, .25), .022, WOOD, 6)


def trough(t, x0, x1, y, z, w=.46, taps=6):
    """long wash trough of sheet steel on trestles along x, a pipe with taps over it"""
    o = [(-w / 2, .0), (w / 2, .0), (w / 2, -.03), (w / 2 - .05, -.20), (-w / 2 + .05, -.20), (-w / 2, -.03)]
    with t.on((x1, y, z), (0, 1, 0), (0, 0, 1)):
        t.plate([(-w / 2, 0), (-w / 2 + .05, -.22), (w / 2 - .05, -.22), (w / 2, 0), (w / 2 - .02, 0), (w / 2 - .065, -.20), (-w / 2 + .065, -.20), (-w / 2 + .02, 0)], x1 - x0, LEADP, e=0, z=x0 - x1)
        for q in (0, x0 - x1 + .015):
            t.plate([(-w / 2, 0), (-w / 2 + .05, -.22), (w / 2 - .05, -.22), (w / 2, 0)], .015, LEADP, e=.004, z=q - .015)
    for s in (-1, 1):
        rod(t, (x0, y + s * w / 2, z), (x1, y + s * w / 2, z), .014, LEADP, 6)
    t.box(x0 + .02, x1 - .02, y - w / 2 + .07, y + w / 2 - .07, z - .12, z - .115, S("plastic", (.10, .15, .14), 3, wear=0), e=0)
    n = max(2, round((x1 - x0) / 1.4) + 1)
    for i in range(n):
        x = x0 + .25 + (x1 - x0 - .5) * i / (n - 1)
        for s in (-1, 1):
            rod(t, (x, y + s * (w / 2 - .06), z - .2), (x, y + s * (w / 2 + .02), -.1), .022, DARK, 6)
        t.box(x - .02, x + .02, y - w / 2 + .05, y + w / 2 - .05, z - .25, z - .22, DARK, e=.004)


def washpipe(t, pts, r=.022):
    tube(t, pts, r, LEADP, 8, bend=.07)


@model(8.6)
def wash_house_b(t):
    """long shower shed, 5 x 8 m, open to the front: cabins with curtains under a lean-to roof, the spare fuel tank of an aeroplane as its water tank"""
    Y, XB, XF, ZF = 3.9, -2.3, 1.1, .16
    apron(t, .3, 0, 3.6, 4.9, .05)
    t.box(XB - .1, XF + .35, -Y - .1, Y + .1, -.1, ZF, CONC, e=.03)
    block(t, XB, XF + .35, -Y, Y, 0, ZF)
    zr = lambda x: 2.52 + (x - XB) * .13      # noqa: E731
    with face(t, XB - .1, 0, 0, 180):
        W3 = (-.62, .98, 2.58)
        t.plate(rect(-Y, Y, ZF, 2.42), .2, BLOCK, e=.012, z=-.2, holes=[rect(c - .45, c + .45, 1.70, 2.14) for c in W3])
        for c in W3:
            window(t, c, 1.92, .9, .44, 3, 1, GREENW)
        rod(t, (-3.5, .42, .07), (3.3, .42, .07), .045, LEADP, 8)                                   # waste pipe to the gully
        for x in (-.62, .34, 1.30, 2.26, 3.22):
            tube(t, [(x, .62, -.01), (x, .62, .07), (x, .42, .07)], .03, LEADP, 7, bend=.04)
        tube(t, [(-3.45, .42, .07), (-3.62, .42, .07), (-3.62, .05, .07)], .045, LEADP, 8, bend=.06)
        t.decal("c_poster", (1.0, 1.25, 0), (1, 0, 0), (0, 1, 0), .5)
        rod(t, (-1.55, 0, .42), (-1.62, 1.5, .03), .015, WOOD, 6), t.box(-1.78, -1.32, -.0, .09, .36, .48, STRAW.but(sl="burlap"), e=.02)
    bench(t, XB - .55, .9, 1.5, -90), drum(t, XB - .55, 2.2, 0, NAVYB, h=.9), crate(t, XB - .5, -.55, 0, .6, .4, .35, 86, text="socken")
    block(t, XB - .1, XB + .1, -Y, Y, 0, 2.4)
    for s in (-1, 1):
        q = sorted((s * Y, s * (Y - .2)))
        with t.on((0, max(q), 0), (1, 0, 0), (0, 0, 1)):
            t.plate([(XB + .1, ZF), (.35, ZF), (.35, 1.9), (XB + .1, 1.9)], .2, BLOCK, e=.01)
        block(t, XB, .35, *q, 0, 1.9)
        t.box(XB + .1, .40, q[0] - .02, q[1] + .02, 1.9, 1.96, CONC, e=.01)
    for y in (-3.6, -1.2, 1.2, 3.6):                               # posts with braces, rafters, purlins
        t.box(XF - .07, XF + .07, y - .07, y + .07, ZF, zr(XF) - .12, GREENW, e=.012)
        t.box(XF - .12, XF + .12, y - .12, y + .12, ZF, ZF + .12, CONC, e=.02)
        for s in (-1, 1):
            tube(t, [(XF, y + s * .04, 2.15), (XF, y + s * .55, zr(XF) - .18)], .035, GREENW, 4)
        t.panel((XB - .2, y - .04, zr(XB - .2) - .10), (XF + .55, y - .04, zr(XF + .55) - .10), (XF + .55, y + .04, zr(XF + .55) - .10), (XB - .2, y + .04, zr(XB - .2) - .10), .11, GREENW, e=.006)
        block(t, XF - .07, XF + .07, y - .07, y + .07, 0, 2.6)
    t.box(XF - .05, XF + .05, -Y, Y, zr(XF) - .32, zr(XF) - .20, GREENW, e=.008)
    for x in (XB - .1, -1.2, -.1, XF - .1, XF + .48):
        t.box(x - .03, x + .03, -Y - .15, Y + .15, zr(x) - .10, zr(x) - .02, GREENW, e=.005)
    sheet(t, (XB - .3, Y + .25, zr(XB - .3)), (XB - .3, -Y - .25, zr(XB - .3)), (XF + .62, -Y - .25, zr(XF + .62)), (XF + .62, Y + .25, zr(XF + .62)), CORRF, th=.006)
    gutter(t, (XB - .36, -Y - .2, zr(XB - .3) - .06), (XB - .36, Y + .25, zr(XB - .3) - .09), down=[(XB - .36, Y + .13, 2.2), (XB - .25, Y + .45, 1.9), (XB - .25, Y + .45, .95)])
    butt(t, XB - .25, Y + .45)
    # cabins: five partitions of planks on feet, curtains on a rail
    n, y0, y1 = 5, -3.7, 1.1
    w = (y1 - y0) / n
    for i in range(n + 1):
        y = y0 + w * i
        if 0 < i:
            t.box(XB + .1, -.95, y - .02, y + .02, ZF + .25, 2.0, TEAL, e=.008)
            t.box(-1.0, -.92, y - .04, y + .04, ZF, 2.12, GREENW, e=.008)
    rod(t, (-.96, y0, 2.08), (-.96, y1, 2.08), .014, STEEL, 6)
    block(t, XB, -.92, y0, y1, 0, 2.1)
    for i in range(n):
        ym, k = y0 + w * (i + .5), (1.0, .35, .92, .30, 1.0)[i]
        st = (S("canvas", (.42, .17, .08), wear=0), LINEN, S("canvas", (.10, .24, .26), wear=0), S("canvas", (.55, .40, .14), wear=0), LINEN)[i]
        a, b = ym - w / 2 + .06, ym - w / 2 + .06 + (w - .12) * k
        curtain(t, -.96, a, b, .50, 2.035, st, 5 if k > .5 else 4)
        shower(t, XB + .1, ym, 2.05, 0, .12)
        t.box(XB + .25, -1.15, ym - .36, ym + .36, ZF, ZF + .03, WOOD, e=.006) if t.lod else duckboard(t, XB + .22, -1.15, ym - .36, ym + .36, ZF)
    washpipe(t, [(XB + .14, -3.75, 2.17), (XB + .14, 3.3, 2.17)])
    washpipe(t, [(XB + .14, 1.5, 2.17), (XB + .14, 1.5, 3.1)])
    with t.at(0, 0, 0):                                            # somebody is singing in there
        for s in (-.10, .10):
            with t.at(-1.45, y0 + w * 2.5 + s, ZF + .05, yaw=8 * s):
                t.loft([[(px, hw * c, hh * si) for c, si in ((-1, 0), (-.8, .7), (0, 1), (.8, .7), (1, 0))] for px, hw, hh in ((-.13, .04, .07), (0, .042, .08), (.08, .05, .05), (.13, .03, .03))], S("plastic", (.42, .24, .15), wear=0), smooth=70)
                rod(t, (-.07, 0, .05), (-.07, 0, .50), .042, S("plastic", (.42, .24, .15), wear=0), 8, r2=.055)
    # wash place on the right: basins on the wall, mirror
    with face(t, XB + .1, 2.55, 0, 0):
        for x in (-.75, .25):
            t.loft([[(a + x, b, .0) for a, b in rect(-.26, .26, .80, 1.0, .05)], [(a + x, b, .36) for a, b in rect(-.27, .27, .86, 1.0, .08)], [(a + x, b, .40) for a, b in rect(-.25, .25, .90, .99, .08)]], ENAMEL, smooth=40)
            t.box(x - .21, x + .21, .985, 1.003, .05, .34, S("plastic", (.10, .15, .14), 3, wear=0), e=0)
            t.box(x - .22, x + .22, 1.35, 1.85, 0, .02, WOOD, e=.006), t.box(x - .19, x + .19, 1.38, 1.82, .02, .024, S("plastic", (.35, .40, .42), 3, wear=0), e=0)
            tube(t, [(x, .86, .2), (x, .5, .2), (x, .45, .0)], .022, LEADP, 7, bend=.06)
        t.decal("c_kalt", (-.75, 1.27, .0), (1, 0, 0), (0, 1, 0), .20), t.decal("c_kaelter", (.25, 1.27, .0), (1, 0, 0), (0, 1, 0), .20)
    for x in (1.8, 2.8):
        tap(t, XB + .1, x, 1.12, 0)
    # trough in front
    with t.at(1.95, 0, 0, yaw=90):
        trough(t, -3.3, 1.4, 0, .88)
        washpipe(t, [(1.25, .30, -.05), (1.25, .30, 1.22), (-3.2, .30, 1.22), (-3.2, .30, -.05)])
        for i in range(6):
            tap(t, -2.8 + .72 * i, .30, 1.22, -90)
        block(t, -3.3, 1.4, -.25, .3, 0, .95)
        t.box(-1.8, -1.66, -.19, -.12, .88, .91, S("plastic", (.50, .20, .14), wear=0), e=.01)
        mug(t, .6, -.19, .895)
    with t.at(2.65, 0, 0, yaw=90):
        duckboard(t, -3.2, -1.0, -.3, .3), duckboard(t, -.9, 1.3, -.3, .3)
    # the tank: streamlined, on two cradles
    xt, zt = -.95, 3.72
    with t.at(xt, .1, zt):
        prof = [(0, -2.35), (.08, -2.25), (.22, -1.95), (.37, -1.45), (.455, -.8), (.47, -.1), (.46, .6), (.39, 1.3), (.26, 1.85), (.10, 2.25), (0, 2.38)]
        al = S("steel", (.60, .60, .57), wear=0)
        t.turn(prof, al, 26, axis="y", caps=False, smooth=60)
        for y in (-1.12, -.42, 1.05):
            r = .475 - .018 * abs(y + .1)
            t.turn([(r - .01, y - .03), (r + .006, y - .025), (r + .006, y + .025), (r - .01, y + .03)], RED if y == -.42 else al.dark(.7), 26, axis="y", caps=False, smooth=30)
        for a in (0, 90):                                          # tail fins, flat and a small upright one
            with t.on((0, 1.55, 0), (0, 1, 0), (math.cos(math.radians(a)), 0, math.sin(math.radians(a)))):
                t.plate([(0, -.52), (.62, -.66), (.80, -.66), (.70, 0), (.80, .66), (.62, .66), (0, .52)] if a == 0 else [(.05, .25), (.75, .0), (.95, .0), (.95, .42), (.80, .46)], .016, RED, e=.005, z=-.008)
        t.turn([(.10, .44), (.10, .52), (.12, .525), (.12, .55), (0, .56)], DARK, 12)
        with t.on((0, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.decal("c_trink", (.33, .04, .475), (1, 0, 0), (0, 1, 0), 1.24, .25, bend=True)
    for y in (-.95, 1.05):
        zb = zt - .47
        t.prism([(xt - .55, zb - .02), (xt + .55, zb - .02), (xt + .50, zb + .30)] + arcs(xt, zt, .475, -22, -158, 9) + [(xt - .50, zb + .30)], y - .05, y + .05, WOOD, e=.008)
        for s in (-1, 1):
            x = xt + s * .45
            t.box(x - .05, x + .05, y - .05, y + .05, zr(x) + .01, zb, WOOD, e=.008)
            t.box(x - .09, x + .09, y - .09, y + .09, zr(x) + .0, zr(x) + .04, WOOD, e=.008)
        rod(t, (xt - .42, y, zr(xt - .42) + .06), (xt + .42, y, zb - .05), .025, WOOD, 5)
    washpipe(t, [(xt, .1, zt - .45), (xt, .1, zr(xt) + .30), (xt + .0, 1.5, zr(xt) + .30), (XB + .14, 1.5, zr(xt) + .30), (XB + .14, 1.5, 2.9)], .03)
    # signs and life
    with face(t, XF + .64, -2.95, 0, 0):                            # at the end of the roof, so that the tank stays in view
        z = zr(XF + .62) + .28
        t.box(-1.05, 1.05, z - .25, z + .25, -.03, 0, WOOD, e=.008)
        for x in (-.8, .8):
            t.box(x - .03, x + .03, z - .45, z + .2, -.07, -.03, DARK, e=.005)
        t.decal("b_dusche", (0, z, 0), (1, 0, 0), (0, 1, 0), 1.95)
    with face(t, .35, Y, 0, 90):
        t.decal("c_seife", (1.2, 1.45, 0), (1, 0, 0), (0, 1, 0), 1.2)
    A, B = (XF + .05, 3.6, 2.05), (3.3, 3.9, 1.95)
    rod(t, (B[0], B[1], -.2), (B[0], B[1], 2.05), .035, WOOD, 7)
    rope(t, A, B, .07), rope(t, B, (4.0, 4.0, .1)), peg(t, 4.0, 4.0, 180)
    for i, (w_, h, st) in enumerate(((.45, .75, LINEN), (.5, .62, S("canvas", (.42, .17, .08), wear=0)), (.42, .8, CUSHION))):
        u = .25 + .24 * i
        p = V(A).lerp(V(B), u)
        cloth(t, p.x, p.y, p.z - .07 * 4 * u * (1 - u) + .006, w_, h, math.degrees(math.atan2(B[1] - A[1], B[0] - A[0])), st)
    boots(t, .62, -2.9, ZF, 10), boots(t, .7, -.9, ZF, -25)
    bucket(t, 1.45, 2.2, 0), bucket(t, .2, 1.9, ZF, S("paint", (.07, .17, .26)))
    bench(t, .55, 2.55, 1.4, 90, z=ZF)
    for y in (-2.0, -.9):
        cloth(t, XF + .09, y, 1.72, .36, .6, 90, LINEN if y < -1.5 else S("canvas", (.55, .40, .14), wear=0), .8)
    rod(t, (XF + .09, -3.6, 1.72), (XF + .09, 1.2, 1.72), .012, ROPE, 5)


# ---------------------------------------------------------------- hospital tent
TENT = S("canvas", (.255, .245, .135), wear=0)
SKIRT = S("canvas", (.13, .125, .075), wear=0)
LINING = S("canvas", (.56, .53, .42), wear=0)           # light inner tent
BLANKET = S("canvas", (.22, .09, .05), wear=0)


def skin(t, fn, st, nu=10, nv=5, hole=None, thick=.008, back=None, low=None):
    """curved canvas like kit.grid, with an opening hole = (u0, u1, v0, v1); u to the right, v up, seen from outside. low: surface of the lowest row"""
    nu, nv = ((nu, nv), (max(2, nu // 2), max(2, nv // 2)), (2, 2))[t.lod]
    U, W = [i / nu for i in range(nu + 1)], [j / nv for j in range(nv + 1)]
    if hole:
        for L, a, b in ((U, hole[0], hole[1]), (W, hole[2], hole[3])):
            for h in (a, b):
                i = min(range(len(L)), key=lambda k: abs(L[k] - h))
                if 0 < i < len(L) - 1 and L[i] not in (hole[0], hole[1], hole[2], hole[3]):
                    L[i] = h
                elif abs(L[i] - h) > 1e-6:
                    L.append(h)
                    L.sort()
    t.begin()
    k = 1 / .9
    P = [[V(fn(u, v)) for v in W] for u in U]
    lu = [0]
    for i in range(len(U) - 1):
        lu.append(lu[-1] + (P[i + 1][0] - P[i][0]).length * k)
    cell = lambda i, j: 0 <= i < len(U) - 1 and 0 <= j < len(W) - 1 and not (hole and hole[0] - 1e-6 <= U[i] and U[i + 1] <= hole[1] + 1e-6 and hole[2] - 1e-6 <= W[j] and W[j + 1] <= hole[3] + 1e-6)      # noqa: E731
    for i in range(len(U) - 1):
        for j in range(len(W) - 1):
            if not cell(i, j):
                continue
            q = [P[i][j], P[i + 1][j], P[i + 1][j + 1], P[i][j + 1]]
            n = (q[1] - q[0]).cross(q[3] - q[0])
            n = n.normalized() * thick if n.length > 1e-9 else V((0, 0, 0))
            uv = [(lu[a], (P[a][b] - P[a][0]).length * k) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            t.poly(q, low if low and not j and not t.lod else st, uv=uv, smooth=70)
            if t.lod < 2:
                t.poly([p - n for p in q][::-1], back or st.dark(.9), uv=uv[::-1], smooth=70)
                for (a, b), (di, dj) in zip(((0, 1), (1, 2), (2, 3), (3, 0)), ((0, -1), (1, 0), (0, 1), (-1, 0))):
                    if 0 <= i + di < len(U) - 1 and 0 <= j + dj < len(W) - 1 and not cell(i + di, j + dj):
                        t.poly([q[a] - n, q[b] - n, q[b], q[a]], st)
    t.end()


def cot(t, x, y, z=0.0, yaw=0, used=False):
    """camp bed on crossed legs, head end at local -x"""
    with t.at(x, y, z, yaw=yaw):
        for s in (-1, 1):
            rod(t, (-.98, s * .33, .42), (.98, s * .33, .42), .020, WOOD, 5)
        for x0 in (-.75, 0, .75):
            rod(t, (x0, -.36, .0), (x0, .33, .42), .016, WOOD, 4, caps=False), rod(t, (x0 + .03, .36, .0), (x0 + .03, -.33, .42), .016, WOOD, 4, caps=False)
        t.grid(lambda u, v: (-.96 + 1.92 * u, -.33 + .66 * v, .43 - .035 * math.sin(math.pi * v)), 4, 4, CANVAS, thick=.008)
        t.loft([[(a, b, zz) for a, b in rect(-.94 + e, .94 - e, -.31 + e, .31 - e, .08, 1)] for zz, e in ((.42, .02), (.44, 0), (.50, 0), (.52, .03))], LINEN, smooth=60)
        t.loft([[(a, b, zz) for a, b in rect(-.92 + e, -.60 - e, -.24 + e, .24 - e, .07, 1)] for zz, e in ((.51, .02), (.545, 0), (.575, .03), (.585, .08))], LINEN, smooth=70)
        if used:
            t.grid(lambda u, v: (-.30 + 1.26 * u, -.37 + .74 * v, .535 + .05 * math.sin(7 * u + 3 * v) * math.sin(math.pi * v) ** .5 - .16 * max(0, abs(2 * v - 1) - .84) / .16), 5, 8, BLANKET, thick=.012, smooth=70)
        else:
            t.box(.35, .90, -.27, .27, .52, .60, BLANKET, e=.03)


def drip(t, x, y, z):
    """stand with a bottle: coconut milk"""
    with t.at(x, y, z):
        for a in (0, 2.1, 4.2):
            rod(t, (0, 0, .06), (.22 * math.cos(a), .22 * math.sin(a), .0), .010, STEEL, 5)
        rod(t, (0, 0, .05), (0, 0, 1.75), .010, STEEL, 6)
        tube(t, [(0, 0, 1.72), (.10, 0, 1.75), (.14, 0, 1.68)], .007, STEEL, 5)
        coconut(t, .14, 0, 1.47, .08)
        tube(t, [(.14, 0, 1.48), (.14, .04, 1.1), (.08, .2, .9), (.05, .36, .62)], .004, LINEN, 4, bend=.1)


def ward(t, x0, x1, w, z, n):
    """rows of cots on both sides, cupboard, drip stands"""
    for i in range(n):
        x = x0 + (x1 - x0) * (i + .5) / n
        for s in (-1, 1):
            cot(t, x, s * (w - 1.10), z, -90 * s, used=(i * 2 + (s > 0)) % 5 == 1)
            if (i + (s > 0)) % 3 == 0:
                drip(t, x + .55, s * (w - .45), z)
            else:
                t.box(x + .44, x + .84, s * (w - .55) - .18, s * (w - .55) + .18, z, z + .50, WOOD, e=.008)
                mug(t, x + .6, s * (w - .5), z + .5)
    with t.at(x0 - .25, .5, z):
        t.box(-.22, .22, -.55, .55, .0, 1.75, WHITE, e=.015)
        t.decal("aidcross", (.222, 0, 1.30), (0, 1, 0), (0, 0, 1), .42)
        for s in (-1, 1):
            t.box(.22, .235, s * .27 - .255, s * .27 + .255, .08, .98, WHITE, e=.006), t.box(.235, .255, s * .05 - .01, s * .05 + .01, .5, .6, STEEL, e=.003)


def hanging(t, x, y, z):
    rod(t, (x, y, z + .45), (x, y, z + .05), .005, BLACKP, 4)
    with t.at(x, y, z):
        t.turn([(.20, -.06), (.19, -.04), (.05, .03), (.03, .07), (0, .07)], GREENW.but(sl="paint"), 16, caps=False)
        t.turn([(0, .02), (.045, .025), (.185, -.045), (.20, -.06)][::-1], ENAMEL, 16, caps=False)
        t.ball((0, 0, -.02), .045, LAMP, 7)


def rolled(t, a, b, r=.065, st=TENT, n=3):
    """rolled-up flap from a to b, tied with n straps"""
    a, b = V(a), V(b)
    tube(t, [a.lerp(b, i / 8) - V((0, 0, .015 * math.sin(i * 3.1))) for i in (0, 2, 4, 6, 8)], r, st, 7)
    for i in range(n):
        p = a.lerp(b, (i + .5) / n)
        d = (b - a).normalized()
        rod(t, p - d * .015, p + d * .015, r + .008, ROPE, 7, caps=False)


def drawn(t, x, y, z1, w, side, st=TENT):
    """entrance curtain gathered to the side with a tie, in the plane x = const; side: to +y or -y"""
    def fn(u, v):
        k = .35 + .65 * (abs(v - .42) / .58) ** .8
        yy = y + side * (w - w * k * (1 - u if side > 0 else u))
        return (x + .045 * math.sin(u * 22) * (.4 + .6 * k), yy, .04 + (z1 - .04) * v)
    t.grid(fn, 14, 6, st, thick=.008, back=st.dark(.7), smooth=75)


def care(t, L, XP):
    """what stands at the entrance of the hospital: wash stand, bench with crutches, sandbags on the skirt"""
    bench(t, L + .75, -2.5, 1.5, 90, WOOD)
    for y in (-3.25, -3.12):                                       # crutches
        with t.at(L + .35, y, 0, pitch=-10):
            for q in (-.05, .05):
                rod(t, (0, q * .2, .3), (0, q, 1.12), .011, WOOD, 5)
            rod(t, (0, 0, 0), (0, 0, .32), .014, WOOD, 5), rod(t, (0, -.09, 1.13), (0, .09, 1.13), .022, LINEN, 7), rod(t, (0, -.05, .75), (0, .05, .75), .013, WOOD, 5)
    with t.at(L + .8, 1.75, 0):                                    # wash stand
        for a in (.5, 2.6, 4.7):
            rod(t, (.20 * math.cos(a), .20 * math.sin(a), 0), (.15 * math.cos(a), .15 * math.sin(a), .78), .012, DARK, 5)
        t.turn([(.12, .72), (.22, .82), (.24, .83), (.225, .825), (.12, .745), (0, .745)], ENAMEL, 18, smooth=50)
        t.turn([(0, .79), (.19, .79)][::-1], S("plastic", (.10, .15, .14), 3, wear=0), 16, caps=False)
    with t.at(XP - .05, -1.15, 0, yaw=12):                         # eye test on an easel
        t.box(-.02, 0, -.28, .28, .95, 1.62, WOOD, e=.006)
        t.decal("c_eyes", (0, 0, 1.285), (0, 1, 0), (0, 0, 1), .54, .64)
        for a, b in (((-.03, -.25, 1.7), (.10, -.32, 0)), ((-.03, .25, 1.7), (.10, .32, 0)), ((-.03, 0, 1.6), (-.45, 0, 0))):
            rod(t, a, b, .016, WOOD, 5)
    duckboard(t, L + .15, L + 2.3, -.6, .6), duckboard(t, L + 2.4, L + 4.0, -.6, .6)
    tub(t, XP + .3, 2.15, fl=S("plastic", (.62, .60, .50), wear=0)), tub(t, XP + .3, -2.15)
    bucket(t, L + .55, 2.95)


@model(16.5)
def hospital_tent(t):
    """big hospital tent on two masts with a swinging roof and scalloped rim, 7 x 14 m, side windows rolled up, open entrance, cots inside"""
    W, L, E, PX, H, RC = 3.4, 6.9, 2.15, 3.3, 5.1, 1.5
    apron(t, .6, 0, 8.6, 4.6, .04, p=3.4)
    t.box(-L + .4, L, -W + .2, W - .2, -.06, .05, PLY, e=.01)
    for x in (-3.1, .7, 4.5):                                      # coconut mats in the aisle
        t.box(x - 1.75, x + 1.75, -.5, .5, .05, .07, BURLAP.but(col=(.36, .24, .12)), e=.006)
    line = rect(-L, L, -W, W, RC, 8)                               # counter-clockwise, resampled by length, starting at the middle of the front
    line = line + line[:1]
    D = [0]
    for a, b in zip(line[:-1], line[1:]):
        D.append(D[-1] + math.dist(a, b))
    def edge(u, grow=0.0):
        """point of the outline at the share u of its length, and its normal; u = 0 in the middle of the front"""
        s = (u * D[-1] + START) % D[-1]
        i = min(next(k for k in range(1, len(D)) if D[k] >= s - 1e-9), len(D) - 1)
        a, b = V((*line[i - 1], 0)), V((*line[i], 0))
        d = (b - a).normalized()
        p = a.lerp(b, (s - D[i - 1]) / max(1e-9, D[i] - D[i - 1]))
        return p + V((d.y, -d.x, 0)) * grow
    START = next(D[k - 1] + (0 - line[k - 1][1]) for k in range(1, len(line)) if line[k][0] > L - .01 and line[k - 1][0] > L - .01 and line[k][1] > 0 > line[k - 1][1])
    def ridge(x):
        q = min(1, abs(x) / PX)
        return 3.95 + (H - 3.95) * q ** 2.2
    def roof(u, v, lift=0.0, folds=1.0):
        """canvas hangs between the seams and has tension folds that run out from the masts and from the guy ropes"""
        e = edge(u, .30)
        c = V((max(-PX, min(PX, e.x * 1.12)), 0, 0))
        zr, s = ridge(c.x), 1 - v
        p = c.lerp(e, s)
        scal = abs(math.sin(math.pi * u * NP))
        a, b = ((u * NP + .5) % 1 - .5) * 1.95, (1 - s) * 3.7
        d = math.hypot(a, b)
        f = .080 * (1 - 2 * abs(math.sin(3.5 * math.atan2(a, b + .02))) ** .7) * math.exp(-d / 1.15) * min(1, d / .35) * scal ** .4      # sharp creases that run out from the guy ropes
        near = soft(PX * .75, PX * 1.15, abs(e.x * 1.12))                # only round the masts the cloth is gathered
        g = 2 * u * NP + .35 * wave(u * 23, 2)
        long = .9 + .45 * wave(math.floor(g) * 3.7, 5)          # folds of different length run down from the mast, sharp on their backs
        f += (.115, .06, 0)[t.lod] * near * (.55 - abs(math.sin(math.pi * g)) ** .75) * math.exp(-(s / long) ** 1.5) * min(1, s * 7) + .022 * wave(u * 61, s * 5) * math.sin(math.pi * s)
        return (p.x, p.y, E - .06 + (zr - E + .06) * (1 - s) ** 1.45 - .07 * scal * s ** 3 - .105 * scal * math.sin(math.pi * s) ** .8 + folds * f + lift)
    NP = 18
    NET = LINEN.but(col=(.36, .36, .30))
    TENTW = TENT.but(scale=2.0)                                 # coarse weave of a heavy canvas
    nr, NV = len(t.F), max(1, round(12 * (1, .5, .25)[t.lod]))
    for i in range(NP):                                            # strips of canvas, bleached more or less, two of them renewed
        g = t.rnd.uniform(.86, 1.16)
        n0 = len(t.F)
        t.grid(lambda u, v, i=i: roof((i + u) / NP, v), 12, 12, TENTW, smooth=50)
        tone = [g * t.rnd.uniform(.95, 1.05) for _ in range(4)]     # four widths of cloth in each strip, the upper ones bleached by the sun, the lowest dirty
        for j in range(n0, len(t.F)):
            f_ = t.F[j]
            h = max(0, min(1, (sum(p.z for p in f_[0]) / len(f_[0]) - E) / 2.6))
            k = ((j - n0) % NV) * 4 // NV
            q = tone[k] * (1 + .30 * h)
            c = (.215, .225, .125) if i in (4, 12) and k < 2 else (.255, .245, .135)
            t.F[j] = (*f_[:2], TENTW.but(col=(c[0] * q * (1 + .10 * h), c[1] * q * (1 + .07 * h), c[2] * q * (1 + .32 * h))), *f_[3:])
    roofF = t.F[nr:]
    if t.lod == 0:
        pt = lambda i, a, v, lift: V(roof((i + math.floor(a * 12) / 12) / NP, v)).lerp(V(roof((i + math.floor(a * 12) / 12 + 1 / 12) / NP, v)), a * 12 % 1) + V((0, 0, lift))      # noqa: E731
        for i in range(NP):                                         # the widths overlap a hand, sewn twice
            for v in (.25, .5):
                row = [[pt(i, min(.9999, k / 12), v + q, .004) for k in range(13)] for q in (-.008, .008)]
                t.loft(row, TENTW.but(col=(.235, .228, .130)), close=False, smooth=50)
            if i:                                                   # leather corner where the guy rope pulls
                p = [V(roof((i + a) / NP, v)) + V((0, 0, .010)) for a, v in ((-.16, 0), (.16, 0), (.05, .10), (-.05, .10))]
                t.poly(p, S("canvas", (.13, .085, .045), wear=0))
        for s in (-1, 1):
            X_, Y_ = (-s, 0, 0), (0, -s * .85, .62)
            for x, y, w, h, turn in ((-4.2, 1.9, .62, .46, .15), (2.05, 2.7, .50, .56, -.2), (4.6, 1.7, .55, .42, .3)):      # patches, each with its darker hem
                x_ = V(X_) * math.cos(turn) + V(Y_).normalized() * math.sin(turn)
                y_ = V(Y_).normalized() * math.cos(turn) - V(X_) * math.sin(turn)
                stamp(t, roofF, (x, s * y, 2.9), x_, y_, w + .06, h + .06, st=TENT.but(col=(.10, .105, .055)), deep=2, lift=.0022)
                stamp(t, roofF, (x, s * y, 2.9), x_, y_, w, h, st=TENT.but(col=(.23, .17, .10) if x < 0 else (.16, .20, .12)), deep=2, lift=.0034)
            stamp(t, roofF, (0, s * (W + .30) * .565, 3.0), X_, (0, -s * .62, .78), 2.6, 2.5, "aidcross", deep=2.5, lift=.0036)      # painted on, runs over every seam
    if t.lod < 2:
        t.grid(lambda u, v: roof(1 - u, v, (-.20, -.28)[t.lod], 0), 30, 4 + 5 * t.lod, LINING, smooth=75)
    def sewn(x, y, lift, side):
        """point on the cloth of the roof above (x, y)"""
        s = y / (W + .30)
        u, v = ((.25 - x / (1.12 - .12 * s) / D[-1]) if side > 0 else (.75 + x / (1.12 - .12 * s) / D[-1])) * NP * 8, (1 - s) * 12
        i, j = math.floor(u), math.floor(v)
        a, b = u - i, v - j
        q = [V(roof(m / NP / 8, n / 12)) for m, n in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
        p = (q[0] * (1 - a) + q[1] * a) * (1 - b) + (q[3] * (1 - a) + q[2] * a) * b
        return p + V((0, side * .5, .85)) * lift
    for side in (-1, 1) if t.lod else ():                           # from afar: round of white cloth with a green cross
        at = lambda x, y, lift, side=side: sewn(-side * x, (W + .30) * .565 - y * .80, lift, side)      # noqa: E731
        m, rings = ((16, (0, .7, 1.3)), (8, (0, 1.3)))[t.lod - 1]
        ring = [[at(r * math.cos(2 * math.pi * i / m), r * math.sin(2 * math.pi * i / m), .010 if r == 1.30 else .030) for i in range(m)] for r in rings]
        far = (.05, .12)[t.lod - 1]                                 # the roof has fewer corners there
        ring = [[p + V((0, side * .5, .85)) * far for p in r] for r in ring]
        t.begin()
        for A, B in zip(ring, ring[1:]):
            for i in range(m):
                t.poly([A[i], B[i], B[(i + 1) % m], A[(i + 1) % m]] if A is not ring[0] else [A[0], B[i], B[(i + 1) % m]], S("canvas", (.66, .62, .54), wear=0), smooth=75, seed=side)
        t.end()
        t.begin()
        c = .25                                     # cells of a cross of five squares
        n = round(2.5 / c) if t.lod < 2 else 0
        for i in range(-n, n):
            for j in range(-n, n):
                p, q = abs(i + .5) * c * .8, abs(j + .5) * c * .8
                if min(p, q) < .2 and max(p, q) < 1.0:
                    k = c * .8
                    t.poly([at(x * k, y * k, .048 + far) for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))], S("canvas", (.03, .20, .085), wear=0), smooth=75, seed=side)
        t.end()
        if t.lod == 2:
            for h, w in ((1.0, .2), (.2, 1.0)):
                t.poly([at(x, y, .22) for x, y in ((-h, -w), (h, -w), (h, w), (-h, w))], S("canvas", (.03, .20, .085), wear=0))
    tube(t, [(x, 0, ridge(x) + .012) for x in [PX * (i / 8 - 1) for i in range(17)]], .020, SKIRT, 5)
    n0, NS = len(t.F), 54                                           # scalloped valance: thin cloth with a dark hem that swings a little between the seams
    t.grid(lambda u, v: (*(edge(u, .31 + (1 - v) * (.022 * math.sin(2 * math.pi * u * NS) + .030 * wave(u * 37, 5)))).to_2d(), roof(u, 0)[2] + .005 - (.17 + .10 * abs(math.sin(math.pi * u * NS)) ** .55) * (1 - v) ** (1 if v > .5 or t.lod else .30)), 216, 2, LINEN.but(col=(.50, .46, .36)), smooth=75)
    for j in range(n0, len(t.F)) if t.lod == 0 else ():
        if (j - n0) % 2 == 0:
            t.F[j] = (*t.F[j][:2], LINEN.but(col=(.15, .135, .08)), *t.F[j][3:])
    tube(t, [V(roof(i / 72, 0)) + V((0, 0, .01)) for i in range(72)], .018, SKIRT, 4, closed=True)
    for i in range(NP):                                            # seams, poles, guy ropes
        u = i / NP
        if t.lod:
            tube(t, [roof(u, v / 12, .002) for v in range(13)], .011, SKIRT, 3, caps=False)
        else:                                                       # double seam: a raised band with a thin dark thread along both edges
            at_ = lambda a, v: V(roof(u, v)).lerp(V(roof(u + math.copysign(1 / 12, a) / NP, v)), abs(a) * 12 * max(.35, 1 - v)) + V((0, 0, .005))      # noqa: B023, E731
            for a, up, c in ((.031, 0, SKIRT), (.026, .003, TENTW.but(col=(.27, .26, .15)))):
                t.loft([[at_(q, v / 12) + V((0, 0, up)) for q in (-a, a)] for v in range(13)], c, close=False, smooth=75)
        p = edge(u)
        if i == 0:
            continue
        rod(t, (p.x, p.y, 0), (p.x, p.y, E - .20), .032, WOOD, 6)
        o = (edge(u, 1) - p).normalized()
        e = p + o * 1.95
        e.z = .10
        rope(t, (p + o * .30).to_2d().to_3d() + V((0, 0, E - .05)), e), peg(t, e.x, e.y, math.degrees(math.atan2(o.y, o.x)) + 180)
    # walls between the poles; window in every one except at the entrance
    for i in range(NP):
        u0, u1 = i / NP, (i + 1) / NP
        if i in (0, NP - 1):
            continue
        straight = abs(edge(u0).x - edge(u1).x) < .01 or abs(edge(u0).y - edge(u1).y) < .01
        def f(u, v, u0=u0, u1=u1, straight=straight):
            k = math.sin(math.pi * u) ** .6
            if straight:                                        # round the window the hem keeps the cloth flat
                k *= 1 - soft(.02, .17, u) * soft(.98, .83, u) * soft(.15, .40, v) * soft(1, .84, v)
            fold = (.075 if straight else .10) * math.sin(u * 17 + i * 2.3 + 1.3 * math.sin(2.6 * v + i)) * (1.3 - .7 * v) + .045 * math.sin(u * 9 - 7 * v + i)      # hangs loose: upright folds and a few slanting ones
            p = edge(u0 + (u1 - u0) * u, .07 * math.sin(math.pi * u) * math.sin(math.pi * min(1, v * 1.15)) + k * fold + .05 * (1 - v) ** 3 * math.sin(u * 5 + i) + .01)
            return (p.x, p.y, .025 * math.sin(u * 9 + i * 1.7) * (1 - v) ** 4 + (E - .17) * v)
        g = t.rnd.uniform(.84, 1.06)
        skin(t, f, TENT.dark(g), 11, 4, (.18, .82, .42, .82) if straight else None, .025, LINING, TENT.but(col=(.19 * g, .155 * g, .088 * g)))
        if straight:
            c = [V(f(a, b)) for a, b in ((.18, .42), (.82, .42), (.82, .82), (.18, .82))]
            o = (c[1] - c[0]).cross(V((0, 0, 1))).normalized()
            at = lambda a, b, d=0.0, c=c, o=o: c[0].lerp(c[1], a).lerp(c[3].lerp(c[2], a), b) + o * d      # noqa: E731
            for p, q in (((-.03, -.05), (1.03, .03)), ((-.03, .97), (1.03, 1.05)), ((-.03, .03), (.025, .97)), ((.975, .03), (1.03, .97))):       # wide hem round the opening
                Q = [at(x, y, .010) for x, y in ((p[0], p[1]), (q[0], p[1]), (q[0], q[1]), (p[0], q[1]))]
                t.loft([[Q[0] - o * .02, Q[1] - o * .02, Q[2] - o * .02, Q[3] - o * .02], Q], TENT.but(col=(.30, .285, .17)), smooth=0)
            if t.lod == 0:                                      # mosquito net
                t.begin()
                n, m = 28, 16
                for k in range(1, n):
                    g = .0018 / 1.37
                    t.poly([at(k / n - g, 0, -.012), at(k / n + g, 0, -.012), at(k / n + g, 1, -.012), at(k / n - g, 1, -.012)], NET)
                for k in range(1, m):
                    g = .0018 / .8
                    t.poly([at(0, k / m - g, -.012), at(1, k / m - g, -.012), at(1, k / m + g, -.012), at(0, k / m + g, -.012)], NET)
                t.end()
            rolled(t, c[3].lerp(c[2], -.02) + o * .07 + V((0, 0, .05)), c[3].lerp(c[2], 1.02) + o * .07 + V((0, 0, .05)), .06, TENT, 2)
        a, b = edge(u0), edge(u1)
        t.solid([(p.x * k, p.y * k, z) for p in (a, b) for k in (.985, 1.005) for z in (0, 2.1)])
    for s in (-1, 1):                                              # masts with pennants
        rod(t, (s * PX, 0, 0), (s * PX, 0, H + .75), .065, WOOD, 10, r2=.045)
        with t.at(s * PX, 0, H - .08):
            t.turn([(.17, 0), (.10, .06), (.07, .12)], SKIRT, 12, caps=False)
        t.solid([(s * PX + a, b, z) for a in (-.07, .07) for b in (-.07, .07) for z in (0, 4)])
    fl = lambda u, v: (PX - .03 - 1.15 * u, .07 * math.sin(u * 7) * u ** .5, H + .0 + .74 * v - .10 * u * u)      # noqa: E731
    t.grid(fl, 8, 3, S("canvas", (.70, .68, .62), wear=0), thick=.008, smooth=75)
    for s in (-1, 1):
        t.decal("aidcross", (PX - .6, s * .03, H + .345), (-s, 0, 0), (0, 0, 1), .60, bend=True, lift=.006)
    t.grid(lambda u, v: (-PX - .03 - .9 * u, .06 * math.sin(u * 8) * u ** .5, H + .30 + .40 * (v - .5) * (1 - .85 * u) + .05), 8, 2, RED.but(sl="canvas"), thick=.008, smooth=75)
    def flap(u, v):
        """mud flap: cloth that lies on the sand round the tent"""
        n, o = u * 46, 1 - v
        q = (1 + u * (NP - 2)) / NP
        p = edge(q, .03 + (.40 + .07 * wave(n, 1)) * o)
        return (p.x, p.y, .11 * v ** 2 + .018 + .022 * (1 + math.sin(n * 2.4 + 2 * o)) * math.sin(math.pi * min(1, o * .8)))
    t.grid(flap, 64, 2, SKIRT.but(col=(.20, .175, .11)), smooth=75)
    for i in range(1, 17, 2):
        p, o = edge((i + .5) / NP, .30), edge((i + .5) / NP, 1) - edge((i + .5) / NP)
        peg(t, p.x, p.y, math.degrees(math.atan2(o.y, o.x)) + 180, h=.15)
    drawn(t, L + .05, -.95, 1.95, .75, -1), drawn(t, L + .05, .95, 1.95, .75, 1)
    # sign over the entrance
    with t.on((L + .46, 0, 2.52), (0, 1, 0), (0, 0, 1)):
        t.box(-.85, .85, -.21, .21, -.015, .012, CREAM, e=.006)
        t.decal("b_lazarett", (0, 0, .012), (1, 0, 0), (0, 1, 0), 1.55)
        for q in (-.7, .7):
            rod(t, (q, -.18, -.03), (q, -.58, -.10), .016, DARK, 5)
    care(t, L, L + 2.0)
    ward(t, -5.2, 6.1, W, .05, 4)
    for s in (-1, 1) if t.lod < 2 else ():                         # white curtains on a rail at the foot of the cots, seen through the windows
        rod(t, (-5.2, s * 1.30, 2.02), (4.9, s * 1.30, 2.02), .012, DARK, 5)
        for x0, x1 in ((-5.1, -3.5), (-2.9, -.4), (.3, 2.1), (2.7, 4.6)):
            t.grid(lambda u, v: (x0 + (x1 - x0) * u, s * (1.30 + .035 * math.sin(u * (x1 - x0) * 21)), .34 + 1.66 * v), 16, 1, LINEN.but(shade=1.6), thick=.006, smooth=75)      # noqa: B023
    for s in (-1, 1):                                              # door flaps, rolled up in layers and tied to the poles
        with t.at(L + .17, s * 2.02, 0, yaw=90 - 35 * s):
            t.grid(lambda u, v: (lambda w, r: (r * math.cos(w), r * math.sin(w), .10 + .015 * w * (1 if v < .5 else -1) * .25 + 1.92 * v))(u * 16.3, (.135 - .030 * (1 - u) * 2.6) * (1 - .13 * math.exp(-((v - .28) / .035) ** 2) - .13 * math.exp(-((v - .76) / .035) ** 2)) * (1 + .03 * math.sin(v * 9 + u * 5))), 26, 7, TENT.but(col=(.27, .26, .145)), thick=.008, back=TENT.dark(.7), smooth=75)
            for z in (.10 + 1.92 * .28, .10 + 1.92 * .76):
                t.turn([(.122, z - .022), (.130, z - .018), (.130, z + .018), (.122, z + .022)], S("canvas", (.13, .085, .045), wear=0), 20, caps=False, smooth=40)
    for s in (-1, 1):                                              # white folding screens catch the light at the entrance
        for i in range(3):
            with t.at(5.15, s * (1.15 + .62 * i), .05, yaw=s * (16 if i % 2 else -16)):
                t.box(-.012, .012, -.30, .30, .18, 1.72, LINEN, e=0), t.box(-.018, .018, -.32, .32, 1.70, 1.74, DARK, e=0)
                for q in (-.31, .31):
                    t.box(-.015, .015, q - .015, q + .015, 0, 1.74, DARK, e=0)
    bags(t, [(-4.6, -W - .28), (-2.6, -W - .28)], 1)
    with t.at(-L - 1.0, 1.2, 0, yaw=180):                          # fan with its air hose into the tent
        for s in (-1, 1):
            t.box(-.55, .45, s * .33 - .03, s * .33 + .03, 0, .08, DARK, e=.01)
        t.box(-.45, .40, -.36, .36, .08, .78, OLIVE, e=.03)
        with t.at(.40, 0, .43):
            t.turn([(.27, 0), (.27, .05), (.24, .05), (.24, .01), (0, .01)], GREY, 20, axis="x", sts=[GREY, GREY, GREY, BLACKP])
            for k in range(6):
                rod(t, (.03, .24 * math.cos(k * .5236), .24 * math.sin(k * .5236)), (.03, -.24 * math.cos(k * .5236), -.24 * math.sin(k * .5236)), .006, STEEL, 4)
        t.decal("vorsicht", (-.02, -.36, .5), (1, 0, 0), (0, 0, 1), .6)
    H0 = [V(p) for p in ((-L - .55, 1.2, .45), (-L - .35, 1.2, .46), (-L - .15, 1.2, .50), (-L + .15, 1.2, .52))]
    n = 10
    P = [H0[0].lerp(H0[3], i / n) + V((0, 0, .04 * math.sin(math.pi * i / n))) for i in range(n + 1)]
    tube(t, P, [.20 if i % 2 else .175 for i in range(n + 1)], CANVAS, 12)
    crate(t, .9, -W - .75, 0, .8, .5, .45, 4, st=CREAM)
    t.decal("aidcross", (.93, -W - 1.01, .23), (1, .07, 0), (0, 0, 1), .30, lift=.025)
    A, B = V((-5.2, W + .18, 1.80)), V((-6.3, W + 2.3, 1.85))       # washed bandages
    rod(t, (B.x, B.y, -.1), (B.x, B.y, 1.95), .03, WOOD, 7), rope(t, A, B, .08)
    for i in range(4):
        u = .2 + .18 * i
        q = A.lerp(B, u)
        cloth(t, q.x, q.y, q.z - .32 * u * (1 - u) + .005, .10, .9 + .25 * (i % 2), 117, LINEN, .8)
    for x in (-1.8, 1.4, 5.2):
        hanging(t, x, 0, 2.7 if x < 5 else 1.95)


# ---------------------------------------------------------------- command post


WHITEC = S("concrete", (.84, .82, .74), wear=0)          # whitewashed vault


def slope(t, edge, foot, ground, nu=14, nv=18, st=EARTH):
    """earth that runs out from the line edge(u) to the line foot(u), at the height ground(x, y)"""
    def fn(u, v):
        a, b = edge(u), foot(u)
        x, y = a[0] + (b[0] - a[0]) * v, a[1] + (b[1] - a[1]) * v
        k = soft(.72, 1, u)                                        # no raised edge at the end
        return (x, y, ground(x, y) * (1 - k) - .10 * k)
    t.grid(fn, nu, nv, st, smooth=80)


def bank(t, x0, x1, y0, y1, fn, nx=20, ny=24, st=EARTH):
    """heap of earth z = fn(x, y)"""
    t.grid(lambda u, v: (x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, fn(x0 + (x1 - x0) * u, y0 + (y1 - y0) * v)), nx, ny, st, smooth=80)


def soft(a, b, v):
    q = max(0.0, min(1.0, (v - a) / (b - a)))
    return q * q * (3 - 2 * q)


def whip(t, x, y, z, h, lean=0, yaw=0):
    """whip antenna on a spring foot"""
    with t.at(x, y, z, yaw=yaw, pitch=lean):
        t.turn([(.07, 0), (.06, .05), (.035, .08), (.035, .20), (.02, .24)], DARK, 10)
        tube(t, [(.02 * i * i * h / 30, 0, .2 + h * i / 6) for i in range(7)], [.014 - .0015 * i for i in range(7)], BLACKP, 5)


def radio(t, x, y, z, yaw=0, w=.56, h=.36):
    """transmitter with dials, in front of it a headset"""
    with t.at(x, y, z, yaw=yaw):
        t.box(-.16, .16, -w / 2, w / 2, 0, h, OLIVE, e=.014)
        t.decal("panel", (.16, 0, h * .55), (0, 1, 0), (0, 0, 1), w * .88, h * .66)
        t.decal("gauges", (.16, 0, h * .12), (0, 1, 0), (0, 0, 1), w * .4) if h > .5 else None
        tube(t, [(.22, -.10, .02), (.22, -.10, .10), (.22, 0, .17), (.22, .10, .10), (.22, .10, .02)], .008, BLACKP, 5, bend=.05)
        for s in (-1, 1):
            with t.on((.22, s * .10, .035), (1, 0, 0), (0, 0, 1)):
                t.turn([(.035, -.015), (.035, .015)], BLACKP, 10)


def phone(t, x, y, z, yaw=0):
    """field telephone with a crank"""
    with t.at(x, y, z, yaw=yaw):
        t.box(-.09, .09, -.14, .14, 0, .13, OLIVE, e=.014)
        tube(t, [(0, -.13, .16), (0, -.10, .185), (0, .10, .185), (0, .13, .16)], .018, BLACKP, 7)
        for s in (-1, 1):
            t.ball((0, s * .13, .16), .034, BLACKP, 8)
        tube(t, [(0, .14, .07), (0, .18, .07), (.05, .18, .10), (.05, .22, .10)], .006, STEEL, 5)


def maptable(t, x, y, z, yaw=0, L=1.9, B=1.15):
    """map table: island, toy fleet, mugs, rulers; the plan is held down by a coconut"""
    with t.at(x, y, z, yaw=yaw):
        for i in range(5):
            t.box(-L / 2, L / 2, -B / 2 + B / 5 * i, -B / 2 + B / 5 * (i + 1) - .006, .80, .835, WOOD, e=.006)
        for sx in (-1, 1):
            for s in (-1, 1):
                tube(t, [(sx * (L / 2 - .2), s * (B / 2 - .08), .80), (sx * (L / 2 - .2), -s * (B / 2 - .08), .0)], .035, WOOD, 4)
        t.box(-L / 2 + .2, L / 2 - .2, -.03, .03, .40, .46, WOOD, e=.006)
        t.box(-.76, .76, -.40, .40, .835, .841, LINEN, e=0)
        t.decal("map", (0, 0, .841), (1, 0, 0), (0, 1, 0), 1.48, .76)
        coconut(t, .66, .30, .841, .07), mug(t, -.72, -.44, .835), mug(t, .80, -.18, .835)
        for px, py, a in ((-.35, .1, 30), (-.18, -.14, 50), (.28, .12, 200)):                    # paper-hat fleet
            with t.at(px, py, .843, yaw=a):
                t.loft([[(-.03, -.016, 0), (.03, -.016, 0), (.03, .016, 0), (-.03, .016, 0)], [(-.055, -.024, .03), (.055, -.024, .03), (.055, .024, .03), (-.055, .024, .03)]], LINEN, smooth=0)
                t.loft([[(-.028, -.008, .03), (.028, -.008, .03), (.028, .008, .03), (-.028, .008, .03)], [(-.002, -.002, .085), (.002, -.002, .085), (.002, .002, .085), (-.002, .002, .085)]], RED, smooth=0)
        t.box(-.15, .25, -.33, -.30, .842, .848, YELLOW, e=0)


def coat(t, x, y, z, yaw=0, st=OLIVE):
    """coat and cap on a hook"""
    st = st.but(sl="canvas", col=(.14, .145, .07))
    with face(t, x, y, z, yaw):
        tube(t, [(0, 0, 0), (0, -.02, .07), (0, .03, .09)], .008, DARK, 5)
        R = []
        for zz, w, d in ((.02, .05, .05), (-.05, .17, .07), (-.12, .21, .085), (-.5, .20, .09), (-1.0, .25, .10), (-1.02, .24, .09)):
            R.append([(w * math.cos(a) * (1 + .05 * math.sin(5 * a)), zz, .075 + d * math.sin(a) * (.8 + .2 * math.cos(4 * a))) for a in [k * math.pi / 6 for k in range(12)]])
        t.loft(R, st, smooth=75)
        for s in (-1, 1):
            tube(t, [(s * .17, -.10, .08), (s * .25, -.35, .09), (s * .24, -.66, .10)], [.055, .055, .045], st, 7)
        with t.on((0, .05, .10), (1, 0, 0), (0, -.5, 1)):
            t.turn([(.10, 0), (.115, .05), (.125, .08), (.10, .10), (0, .10)], st, 14)


def notice(t, x, y, name, w, z, h=None, yaw=0, st=WOOD):
    """board with a marking on two posts; z = its middle"""
    h = h or w * .125 + .10
    with t.at(x, y, 0, yaw=yaw):
        for s in (-1, 1):
            t.box(-.035, .035, s * w * .36 - .035, s * w * .36 + .035, -.15, z + h / 2 + .05, st, e=.008)
        t.box(.035, .065, -w / 2 - .05, w / 2 + .05, z - h / 2, z + h / 2, st, e=.008)
        t.decal(name, (.065, 0, z), (0, 1, 0), (0, 0, 1), w)


def scissor(t, x, y, z, yaw=0):
    """scissor telescope on a tripod, looks along the local x axis"""
    with t.at(x, y, z, yaw=yaw):
        for a in (0, 120, 240):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            rod(t, (.36 * c, .36 * s, -.12), (.05 * c, .05 * s, .52), .020, WOOD, 7), rod(t, (.20 * c, .20 * s, .20), (.0, .0, .14), .008, DARK, 5)
        t.turn([(.07, .48), (.085, .50), (.085, .55), (.045, .57), (.040, .66)], DARK, 16)
        t.box(-.07, .07, -.075, .075, .64, .78, OLIVE, e=.018)
        for s in (-1, 1):
            with t.at(0, s * .045, .70, roll=-s * 17):
                with t.at(0, 0, 0):
                    t.turn([(.050, -.06), (.056, -.03), (.056, .10), (.044, .14), (.040, .62), (.048, .64), (.048, .68)], OLIVE, 16, smooth=40)
                    for q in (.16, .58):
                        t.turn([(.0425, q), (.049, q + .005), (.049, q + .035), (.0425, q + .04)], DARK, 16, caps=False)
                    t.box(-.065, .065, -.056, .056, .66, .81, OLIVE, e=.018)
                    with t.at(0, 0, .735):
                        t.turn([(.046, .06), (.052, .065), (.055, .17), (.049, .17), (.046, .10), (0, .10)], DARK, 18, axis="x", sts=[DARK] * 4 + [S("plastic", (.05, .10, .13), 3, wear=0)])
                    with t.at(0, 0, -.02, yaw=180, pitch=-20):
                        t.turn([(.024, .04), (.024, .12), (.034, .125), (.034, .17), (.0, .165)], BLACKP, 14, axis="x")


def exit_(t, earth):
    """emergency exit at the back of the command post: concrete porch in the slope, steel door, cheek walls that hold back the earth; beside it an air shaft"""
    OLD = CONC.dark(.78)
    for s in t.sides():
        t.prism([(-3.1, -.2), (-3.1, 2.0), (-4.6, 2.0), (-4.68, 1.62), (-5.35, 1.18), (-6.2, .42), (-6.32, .18), (-6.32, -.2)][::-1], .75, 1.0, OLD, e=.025)
        t.solid([(x, y, z) for x, h in ((-3.1, 1.9), (-4.6, 1.9), (-6.3, .3)) for y in (.75, 1.0) for z in (0, h)])
        t.box(-4.58, -3.1, .46, .78, -.1, 2.0, OLD.dark(.9), e=.02, solid=False)
        for x, h in ((-4.9, 1.45), (-5.6, .95)):
            t.decal("y_run", (x, .749, h - .32), (0, 0, -1), (1, 0, 0), .7, .5)
        t.decal("y_run", (-4.60, .88, 1.2), (0, 0, -1), (0, 1, 0), 1.3, .22, lift=.03)
    t.box(-4.86, -3.0, -1.14, 1.14, 1.98, 2.26, OLD, e=.035)
    t.box(-4.9, -4.58, -1.18, 1.18, 2.26, 2.34, OLD.dark(.9), e=.02)
    with t.on((-4.865, 0, 0), (0, -1, 0), (0, 0, 1)):
        t.box(-.90, .90, 2.0, 2.24, 0, .022, WOOD, e=.004), t.decal("c_kopf", (0, 2.12, .022), (1, 0, 0), (0, 1, 0), 1.74)
    rust = S("rust", (.16, .18, .09), wear=.9)
    with t.on((-4.36, 0, .02), (0, -1, 0), (0, 0, 1)):                # door leaf with ribs, hand wheel and hinges
        t.box(-.46, .46, 0, 1.96, -.05, 0, rust, e=.01)
        for z in (.12, .68, 1.24):
            t.plate(rect(-.39, .39, z, z + .50, .05, 2), .025, rust, e=.014, back=False)
        rod(t, (.10, 1.10, .02), (.10, 1.10, .11), .018, STEEL, 7)
        tube(t, [(.10 + .13 * math.cos(a * .5236), 1.10 + .13 * math.sin(a * .5236), .11) for a in range(12)], .013, RED, 6, closed=True)
        for a in (0, 1.0472, 2.0944):
            rod(t, (.10 - .13 * math.cos(a), 1.10 - .13 * math.sin(a), .11), (.10 + .13 * math.cos(a), 1.10 + .13 * math.sin(a), .11), .008, RED, 4)
        for z in (.3, 1.6):
            rod(t, (-.43, z - .09, .02), (-.43, z + .09, .02), .024, DARK, 8)
        t.decal("y_run", (-.2, 1.0, .027), (0, -1, 0), (1, 0, 0), 1.1, .5)
    lamp(t, -4.87, .78, 1.72, 180, .22)
    t.box(-6.25, -4.4, -.74, .74, -.15, .03, CONC.dark(.55), e=.01)
    for s, xs in ((1, (-4.9, -5.3)), (-1, (-4.95, -5.35, -5.75))):      # sandbags on the slope beside the walls
        for i, x in enumerate(xs):
            sack(t, x, s * 1.22, max(earth(x, s * 1.25), 1.44 - 1.05 * max(0, -x - 4.9)) - .04, 4, .44, .28, .17)
    # air shaft: concrete block with a louvre on each side and a lid on feet
    x, y = -2.55, -2.1
    with t.at(x, y, earth(x, y) - .45, yaw=14):
        t.box(-.45, .45, -.45, .45, 0, 1.05, OLD, e=.03)
        for k in range(4):
            with t.at(yaw=90 * k), t.on((.45, 0, 0), (0, 1, 0), (0, 0, 1)):
                t.box(-.30, .30, .58, .96, -.01, .012, BLACKP, e=0)
                for z in (.60, .69, .78, .87):
                    t.panel((-.30, z, .06), (.30, z, .06), (.30, z + .09, .015), (-.30, z + .09, .015), .008, rust, e=0)
                t.decal("y_run", (.05, .44, .002), (0, -1, 0), (1, 0, 0), .34, .5)
        t.box(-.56, .56, -.56, .56, 1.05, 1.16, OLD.dark(.9), e=.03)


@model(10.5)
def command_post_b(t):
    """half-buried command post of concrete, 11 x 12 m with its slopes: round portal with swinging wing walls, earth and an observation cupola on top, map table inside"""
    RI, RO, X0, XF = 2.15, 2.62, -2.9, 1.75
    ZC = .55
    apron(t, 2.6, 0, 3.2, 4.6, .04, p=2.4)
    def arch(r, n=(48, 24, 12)[t.lod]):
        return [(-r, 0), (r, 0)] + arcs(0, ZC, r, 0, 180, n)
    share = lambda x, y: math.sqrt((max(0, abs(y) - 2.65) / 3.1) ** 2 + (max(0, -x - 2.9) / 3.1) ** 2 + (max(0, x - 1.45) / 2.7) ** 2)      # noqa: E731
    def earth(x, y):
        """runs out softly at its foot; the pit in front of the emergency exit stays free"""
        h = heap(x, y, share(x, y), 2.50 + 1.05 * (1 - soft(0, 2.9, abs(y))), -.45)
        h = h if h > .28 else .28 * math.exp((h - .28) / .28) - .035 * soft(.28, -.2, h)
        m = (1 - soft(.76, .99, abs(y))) * (1 - soft(-4.5, -4.25, x))
        return h * (1 - m) - .05 * m
    def bow(u, d=0.0):
        """line of the wing walls in plan, d further outwards"""
        a = u * 1.25
        return XF - .35 + 2.1 * (1 - math.cos(a)) - d * math.sin(a), RO - .15 + 2.1 * math.sin(a) + d * math.cos(a)
    bank(t, -7.0, XF - .25, -6.75, 6.75, earth, 34, 54)
    exit_(t, earth)
    for s in (-1, 1):
        ed, ft = lambda u, s=s: (bow(u, .16)[0], s * bow(u, .16)[1]), lambda u, s=s: (1.35 + 3.3 * u, s * (6.75 - .5 * u))
        slope(t, ed if s > 0 else lambda u, f=ft: f(u), ft if s > 0 else lambda u, f=ed: f(u), earth)
    block(t, X0 - .2, XF, -2.6, 2.6, ZC + RI + .1, ZC + RI + .6)
    for s in (-1, 1):
        t.solid([(x, s * y, z) for x in (-3.0, XF) for y, z in ((RI, 0), (4.0, 0), (RI, 1.9))])
        t.solid([(x, s * y, z) for x in (-3.0, XF) for y, z in ((RI, 1.1), (2.9, 1.1), (1.2, 2.5), (1.4, 3.1))])
    block(t, X0 - .3, X0, -2.4, 2.4, 0, 2.6)
    def broken(y, z):
        """pieces have come off the outer edge of the portal ring"""
        a = math.degrees(math.atan2(z, y))
        return 1 - sum(d * max(0, 1 - ((a - c) / w) ** 2) ** .4 * (.75 + .45 * wave(a * 2.3, c)) for c, w, d in ((38, 5, .085), (121, 7, .10), (154, 3.5, .07), (9, 4, .08)))
    # portal ring, chamfered, with a groove
    with t.on((XF, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.plate(arch(RO), .62, CONC, e=.03, z=-.62, holes=[arch(RI)], inner=CONC)
        t.plate([(a * broken(a, b - ZC), ZC + (b - ZC) * broken(a, b - ZC)) for a, b in arch(RO - .10, (96, 24, 12)[t.lod])], .05, CONC.dark(.92), e=.02, holes=[arch(RI + .10)], back=False)
    m = (40, 20, 10)[t.lod]
    top = [(y, ZC + RO + .44 - .92 * soft(.6, 2.75, abs(y)) ** 1.25) for y in [-2.75 + 5.5 * i / m for i in range(m + 1)]]
    with t.on((XF - .14, 0, 0), (0, 1, 0), (0, 0, 1)):                # head wall that holds back the earth
        t.plate([(2.75, 0), *reversed(top), (-2.75, 0)][::-1], .24, CONC.dark(.84), e=.02, z=-.24, holes=[arch(RO - .04)])
        t.plate([(2.79, top[0][1] - .03), *[(y * 1.015, z + .05 - .075 * max(soft(.34, .12, abs(y + 1.75)), soft(.25, .08, abs(y - 1.1)), soft(.3, .1, abs(y - 2.45))) * (1 + .5 * wave(y * 9, 1))) for y, z in reversed(top)], (-2.79, top[0][1] - .03), *[(y, z - .05) for y, z in top]][::-1], .32, CONC, e=.02, z=-.28)      # coping
    # vault inside (seen from within)
    t.grid(lambda u, v: (X0 + (XF - .6 - X0) * u, RI * math.cos(math.pi * v), ZC + RI * math.sin(math.pi * v)), 4, 28, WHITEC, smooth=60)
    for s in t.sides():
        t.poly([(XF - .6, RI, 0), (X0, RI, 0), (X0, RI, ZC), (XF - .6, RI, ZC)][::-1], WHITEC)
    with t.on((X0, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.plate(arch(RI + .05), .05, PLAST.but(col=(.74, .72, .62)), e=0, z=-.05)
    t.box(X0, XF + .25, -RI - .05, RI + .05, -.1, .03, CONC, e=.01)
    for x in (-1.9, -.6, .7):                                      # steel ribs
        tube(t, [(x, RI * .985 * math.cos(math.radians(a)), ZC + RI * .985 * math.sin(math.radians(a))) for a in range(0, 181, 15)], .035, OLIVE, 5)
    # wing walls: bend outwards and come down in a curve
    for s in t.sides():
        def wing(u, v):
            x, y = bow(u)
            o = bow(u, .26)
            return (x, y, max(.34, earth(*o) + .14) * v if u > .12 else (2.50 + (earth(*bow(.12, .26)) + .14 - 2.50) * u / .12) * v)
        n = 14
        for i in range(n):
            a0, a1 = i / n * 1.25, (i + 1) / n * 1.25
            p, q = wing(i / n, 1), wing((i + 1) / n, 1)
            th = .26
            o = lambda P, a: (P[0] - th * math.sin(a) * 1.0, P[1] + th * math.cos(a) * 1.0, P[2])      # noqa: E731
            pi, qi = o(p, a0), o(q, a1)
            g = lambda P: (P[0], P[1], -.1)      # noqa: E731
            t.begin()
            t.poly([g(q), g(p), p, q][::-1], CONC.dark(.80), smooth=60)
            t.poly([p, q, qi, pi], CONC.dark(.68), smooth=60)
            t.poly([g(pi), g(qi), qi, pi][::-1], CONC, smooth=60)
            if i == n - 1:
                t.poly([g(q), g(qi), qi, q], CONC)
            t.end()
            if i % 5 == 0:
                e = wing(min(1, (i + 5) / n), 1)
                t.solid([(P[0] + k, P[1], z) for P in (p, e) for k in (0, -.15) for z in (0, min(p[2], e[2]))])
        for u, l, w in ((.10, 1.3, .7), (.42, 1.0, .6), (.72, .7, .7)):       # rain from above, damp sand from below
            a, (x, y) = u * 1.25, bow(u)
            z, o = wing(u, 1)[2], (x + .01 * math.sin(a), y - .01 * math.cos(a))
            t.decal("y_run", (*o, z - l / 2), (0, 0, -1), (math.cos(a), math.sin(a), 0), l, w, bend=True, lift=.008)
        for u in (.25, .6):
            a, (x, y) = u * 1.25, bow(u)
            t.decal("y_run", (x + .01 * math.sin(a), y - .01 * math.cos(a), .36), (0, 0, 1), (-math.cos(a), -math.sin(a), 0), .72, 1.2, bend=True, lift=.010)
    with t.on((XF - .14, 0, 0), (0, 1, 0), (0, 0, 1)):
        for y, l, w in ((-2.5, 1.5, .45), (-1.9, .9, .7), (-1.2, .5, .6), (1.15, .5, .6), (1.75, .8, .6), (2.45, 1.7, .5)):
            z = ZC + RO + .38 - .92 * soft(.6, 2.75, abs(y)) ** 1.25
            t.decal("y_run", (y, z - l / 2, .005), (0, -1, 0), (1, 0, 0), l, w)
        for y in (-2.38, 2.38):
            t.decal("y_run", (y, .42, .195), (0, 1, 0), (-1, 0, 0), .84, .26), t.decal("y_run", (y, 1.5, .195), (0, -1, 0), (1, 0, 0), .8, .22)
    # cupola
    zt = earth(-.9, 0) - .25
    with t.at(-.9, 0, zt):
        t.turn([(.95, 0), (.95, .35), (.90, .42)], CONC, 24, smooth=30)
        t.turn([(.78, .40), (.78, .58)], BLACKP.but(shade=.3), 20, caps=False)
        t.turn([(.96, .58), (.98, .62), (.93, .80), (.72, .98), (.38, 1.08), (0, 1.11)], OLIVE, 24, smooth=50)
        for i in range(8):
            a = math.radians(45 * i + 22)
            with t.at(.80 * math.cos(a), .80 * math.sin(a), .40, yaw=45 * i + 22):
                t.box(-.06, .10, -.07, .07, 0, .20, OLIVE, e=.008)
        tube(t, [(-.12, 0, 1.10), (-.12, 0, 1.18), (.12, 0, 1.18), (.12, 0, 1.10)], .012, DARK, 5, bend=.03)
    scissor(t, .75, 0, earth(.75, 0) + .05)
    # inside
    maptable(t, .45, .35, .03, 90 - 5), hanging(t, .75, .3, 1.95), hanging(t, -1.5, -1.2, 1.9)
    stool(t, 1.45, 1.35, .03), stool(t, -.45, -.35, .03), stool(t, -.55, .9, .03)
    with face(t, X0, 0, 0, 0):
        t.box(-1.25, 1.25, .86, 2.12, 0, .025, PLY, e=.006)
        t.decal("map", (0, 1.49, .025), (1, 0, 0), (0, 1, 0), 2.35, 1.14)
        t.decal("emblem", (0, 2.40, .0), (1, 0, 0), (0, 1, 0), .44)
    t.box(-2.8, -.9, -2.05, -1.55, .74, .78, WOOD, e=.006)
    for x in (-2.7, -1.0):
        t.box(x - .03, x + .03, -2.0, -1.6, .03, .74, WOOD, e=.005)
    radio(t, -2.45, -1.82, .78, 90), radio(t, -1.85, -1.82, .78, 90, .44, .30), phone(t, -1.25, -1.82, .78, 90)
    coat(t, .75, -RI * .99, 1.45, 90), boots(t, .9, -1.85, .03, 70)
    # blast door leaf, rolled back on its rail; signs; sandbags
    with t.on((XF + .10, 0, 0), (0, 1, 0), (0, 0, 1)):
        for s in (-1, 1):
            t.decal("stripes", (s * (RI + .235), .42, -.045), (0, 1, 0), (-s, 0, 0), .80, .20)
    with t.on((XF - .14, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.box(-.92, .92, ZC + RO + .03, ZC + RO + .47, .03, .07, WOOD, e=.008)
        for x in (-.7, .7):
            t.box(x - .03, x + .03, ZC + RO + .08, ZC + RO + .42, 0, .03, DARK, e=.005)
        t.decal("b_kommando", (0, ZC + RO + .25, .07), (1, 0, 0), (0, 1, 0), 1.72)
    bags(t, [(2.45, .35), (2.62, 1.2), (2.45, 2.05)], 5, L=.54, H=.155)
    duckboard(t, 2.1, 4.3, -1.3, -.3)
    notice(t, 3.75, -2.35, "b_ruhe", 2.0, 1.05, yaw=-8)
    whip(t, -2.6, -1.2, earth(-2.6, -1.2) - .08, 3.4, 4, 200), whip(t, -2.6, 1.3, earth(-2.6, 1.3) - .08, 2.6, 3, 120)
    with t.at(-2.9, 0, 0):
        rod(t, (0, 0, earth(-2.9, 0) - .15), (0, 0, earth(-2.9, 0) + .5), .10, OLIVE, 12)
        t.turn([(.10, earth(-2.9, 0) + .45), (.21, earth(-2.9, 0) + .49), (.21, earth(-2.9, 0) + .52), (.05, earth(-2.9, 0) + .66), (0, earth(-2.9, 0) + .67)], OLIVE, 14)
    greens(t, earth, [(-4.0, 2.7, .65), (-3.4, 3.4, .55), (.1, 4.0, .55), (-4.1, -2.6, .65), (-3.3, -3.2, .5), (-1.2, -3.5, .5), (2.2, 4.9, .4), (-.4, -4.3, .45), (-5.6, 3.4, .3)])
    for x, y, r in ((-3.7, 2.95, .62), (-4.3, 2.3, .48), (-3.6, -2.75, .60), (.45, 3.8, .5), (-1.5, -3.2, .5)):       # low shrubs in the thick of it
        plant(t, x, y, earth(x, y) - .04, r, 13, r * .95, 3, S("plastic", (.13, .20, .055), wear=0), S("plastic", (.62, .42, .05), wear=0))
    rubble(t, earth, [(-4.6, 2.2, .15), (-2.2, 4.7, .18), (.4, 5.1, .14), (2.9, 5.2, .15), (-5.1, -.6, .13), (-3.2, -4.4, .17), (.9, -4.9, .15), (3.1, -5.1, .12), (-1.3, -3.2, .10), (.5, 3.4, .11), (-3.4, .4, .09), (-.3, -5.3, .2)])
    crate(t, 2.95, 2.6, 0, .62, .42, .36, 80, text="munition"), crate(t, 2.92, 2.65, .385, .5, .36, .28, 100, text="kartoffeln")


# ---------------------------------------------------------------- radio station
MASTW, MASTR = S("paint", (.62, .60, .54), wear=.5), S("paint", (.38, .05, .03), wear=.5)


def mast(t, x, y, z0, z1, a=.42, bay=.62, guys=(), yaw=0, band=2.5, leg=.024, bar=.010):
    """three-sided lattice mast, painted red and white; guys = [(height, radius of the anchors)]"""
    P = [(x + a / math.sqrt(3) * math.cos(math.radians(yaw + 120 * i)), y + a / math.sqrt(3) * math.sin(math.radians(yaw + 120 * i))) for i in range(3)]
    n = round((z1 - z0) / bay)
    k = round((z1 - z0) / band)
    col = lambda z: MASTR if int((z1 - z) / ((z1 - z0) / k)) % 2 == 0 else MASTW      # noqa: E731
    for p in P:
        for i in range(k):
            a0, a1 = z1 - (i + 1) * (z1 - z0) / k, z1 - i * (z1 - z0) / k
            rod(t, (*p, a0), (*p, a1), leg, MASTR if i % 2 == 0 else MASTW, 8, caps=i == 0)
            if leg > .03:                                          # flanges
                rod(t, (*p, a0 - .012), (*p, a0 + .012), leg * 1.9, GREY, 8)
    for i in range(n):
        za, zb = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
        for j in range(3):
            p, q = P[j], P[(j + 1) % 3]
            if i % 2:
                p, q = q, p
            rod(t, (*p, za), (*q, zb), bar, col(za + .01), 5 if bar > .012 else 4, caps=False)
            rod(t, (*p, zb), (*q, zb), bar, col(za + .01), 5 if bar > .012 else 4, caps=False)
    for h, r in guys:
        for i in range(3):
            q = math.radians(yaw + 120 * i)
            e = V((x + r * math.cos(q), y + r * math.sin(q), .16))
            rope(t, (*P[i], h), e, .12, .008, 5, DARK)
            s = V((*P[i], h)).lerp(e, .965)
            tube(t, [s, s.lerp(e, .6)], .022, STEEL, 6)
    for i in range(3) if guys else ():
        q = math.radians(yaw + 120 * i)
        r = guys[0][1]
        with t.at(x + r * math.cos(q), y + r * math.sin(q), 0, yaw=yaw + 120 * i):
            t.box(-.22, .28, -.22, .22, -.15, .14, CONC, e=.03)
            tube(t, [(-.05, 0, .10), (-.05, 0, .22), (.05, 0, .22), (.05, 0, .10)], .014, DARK, 6)
    t.solid([(*p, z) for p in P for z in (z0, min(z1, z0 + 6))])


def rungs(t, a, b, w=.34, step=.3, st=None):
    """steel ladder from a to b (both (x, y, z)), its rungs along y"""
    a, b = V(a), V(b)
    st = st or GREY
    for s in (-1, 1):
        rod(t, a + V((0, s * w / 2, 0)), b + V((0, s * w / 2, 0)), .020, st, 6)
    n = int((b - a).length / step)
    for i in range(n if t.lod < 2 else 0):
        p = a.lerp(b, (i + .5) / n)
        rod(t, p - V((0, w / 2, 0)), p + V((0, w / 2, 0)), .011, st, 5, caps=False)


def reflector(t, r, st=None, kind="solid"):
    """dish that looks along the local x axis, its hub at the origin: solid (ribs, rim, feed on three legs), mesh (bars) or drum (link antenna in a shroud)"""
    st = st or S("paint", (.60, .59, .53), wear=.6)
    d, x0 = r * .32, .14
    if kind == "drum":
        t.turn([(0, -.02), (r * .45, -.02), (r * .62, .05), (r * .98, .20), (r, .23), (r, .20 + r * .75), (r * 1.03, .21 + r * .75), (r * 1.03, .25 + r * .75)], st, 30, axis="x", caps=False, smooth=35)
        t.turn([(r * 1.03, .25 + r * .75), (r * .97, .262 + r * .75), (r * .5, .285 + r * .75), (0, .29 + r * .75)], S("canvas", (.62, .60, .54), wear=0), 30, axis="x", caps=False, smooth=60)
        for k in range(10 if t.lod == 0 else 0):
            a = .628 * k
            rod(t, (.20 + r * .73, r * 1.03 * math.cos(a), r * 1.03 * math.sin(a)), (.27 + r * .75, r * 1.03 * math.cos(a), r * 1.03 * math.sin(a)), .014, DARK, 5)
        return
    P = [(r * i / 7, x0 + d * (i / 7) ** 2) for i in range(8)]
    if kind == "mesh":
        for i in range(-6, 7):
            y = r * i / 6.5
            h = math.sqrt(max(0, 1 - (y / r) ** 2)) * r * .80
            tube(t, [(x0 + d * (y * y + (h * k) ** 2) / r / r, y, h * k) for k in (-1, -.5, 0, .5, 1)], .009, st, 5)
        for z in (-.55, 0, .55):
            h = math.sqrt(1 - (z / .8) ** 2) * r
            tube(t, [(x0 - .02 + d * ((h * k) ** 2 + (z * r) ** 2) / r / r, h * k, z * r) for k in (-1, -.6, -.2, .2, .6, 1)], .018, GREY, 6)
        tube(t, [(x0 + d * (math.cos(a) ** 2 + .64 * math.sin(a) ** 2), r * math.cos(a), r * .8 * math.sin(a)) for a in [k * .2618 for k in range(24)]], .014, st, 6, closed=True)
        rod(t, (x0 - .05, 0, 0), (x0 + r * .95, 0, 0), .020, GREY, 8), t.turn([(.05, x0 + r * .9), (.13, x0 + r * .93), (.13, x0 + r * .96), (.04, x0 + r * 1.04)], DARK, 16, axis="x")
        rod(t, (-.02, 0, 0), (x0, 0, 0), .07, GREY, 12)
        return
    t.turn([(q, w - .018) for q, w in P] + [(q, w) for q, w in reversed(P)][:-1] + [(0, x0)], st, 32, axis="x", smooth=45)
    tube(t, [(x0 + d, r * math.cos(a), r * math.sin(a)) for a in [k * 2 * math.pi / 32 for k in range(32)]], .018, GREY, 6, closed=True)      # rim
    t.turn([(.11, -.08), (.11, .08), (.17, .15)], GREY, 14, axis="x")
    for k in range(10):                                            # deep ribs on the back with a ring between them
        a = math.radians(36 * k)
        with t.at(0, 0, 0, roll=36 * k):
            t.plate([(.0, .09), (P[2][1] - .018, P[2][0]), (P[4][1] - .018, P[4][0]), (P[7][1] - .018, P[7][0] * .985), (P[5][1] - .05, P[5][0]), (-.04, .11)], .014, GREY, e=0, z=-.007)
    tube(t, [(P[4][1] - .05, P[4][0] * math.cos(a), P[4][0] * math.sin(a)) for a in [k * math.pi / 10 for k in range(20)]], .014, GREY, 5, closed=True)
    if t.lod == 0:                                                 # joints of the panels
        for k in range(10):
            a = math.radians(36 * k + 18)
            tube(t, [(w + .002, q * math.cos(a), q * math.sin(a)) for q, w in P[1:]], .004, DARK, 3)
        tube(t, [(P[4][1] + .002, P[4][0] * math.cos(a), P[4][0] * math.sin(a)) for a in [k * math.pi / 15 for k in range(30)]], .004, DARK, 3, closed=True)
    for a in (90, 210, 330):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        rod(t, (x0 + d * .7, r * .84 * c, r * .84 * s), (x0 + r * 1.05, .05 * c, .05 * s), .012, GREY, 6)
    t.turn([(0, x0 + r * .90), (.05, x0 + r * .90), (.085, x0 + r * .95), (.085, x0 + r * 1.08), (.05, x0 + r * 1.16), (0, x0 + r * 1.16)], DARK, 16, axis="x")


def head(t, x, y, z):
    """top of the mast: whip aerials, dipoles, lamp"""
    rod(t, (x, y, z), (x, y, z + 1.0), .018, STEEL, 6)
    for a in (0, 120, 240):
        c, s = math.cos(math.radians(a + 20)), math.sin(math.radians(a + 20))
        tube(t, [(x + .1 * c, y + .1 * s, z - .10), (x + .55 * c, y + .55 * s, z - .10), (x + .55 * c, y + .55 * s, z + .75)], .013, STEEL, 5, bend=.08)
    with t.at(x + .12, y, z + .02):
        t.turn([(.05, 0), (.06, .02), (.06, .12), (.03, .17), (0, .18)], LAMPR, 10, sts=[DARK, LAMPR, LAMPR, LAMPR])


def felt(t, half, x0, x1, z, step=1.0):
    """flat roof covered with strips of roofing felt, half(x) = half its width there: laps with tar, patches, dried puddles, gravel, drifted sand"""
    st = S("concrete", (.215, .205, .19), wear=0)
    n = max(1, round((x1 - x0) / step))
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n + .07 * (i < n - 1)
        X = [a + (b - a) * k / 4 for k in range(5)]
        g = (.92, 1.06, .84, 1.0)[i % 4]
        t.plate([(x, -half(x)) for x in X] + [(x, half(x)) for x in reversed(X)], .010, st.but(col=tuple(c * g for c in st.col)), e=0, z=z + .007 * (i % 2), back=False)
        if i and t.lod < 2:
            xs, w = a + .035 * (1 if i % 2 else 1), half(a) - .01
            m = 12
            E = [(xs + (.035 + .018 * wave(k * 1.7 + i, s * 9.0)) * s, -w + 2 * w * k / m) for s in (1, -1) for k in (range(m + 1) if s > 0 else range(m, -1, -1))]
            t.plate(E, .004, S("plastic", (.035, .033, .030), wear=0), e=0, z=z + .0165, back=False)
    R = t.rnd
    def blob(x, y, r, st, zz, ry=.7):
        k = 16 if t.lod == 0 else 8
        ph = R.uniform(0, 6)
        P = [(x + r * math.cos(a) * (1 + .22 * math.sin(3 * a + ph) + .1 * math.sin(7 * a)), y + r * ry * math.sin(a) * (1 + .18 * math.sin(2 * a + ph))) for a in [2 * math.pi * q / k for q in range(k)]]
        t.plate([(max(x0 + .02, min(x1 - .02, a)), max(-half(a) + .01, min(half(a) - .01, b)) if x0 < a < x1 else b * .8) for a, b in P], .003, st, e=0, z=zz, back=False)
    for k in range(3):
        x = x0 + (x1 - x0) * (.18 + .30 * k)
        y = half(x) * (.55, -.62, .5)[k]
        blob(x, y, .55, st.but(col=(.33, .30, .25)), z + .0172), blob(x + .06, y - .03, .40, st.but(col=(.15, .145, .14)), z + .0200)
    for k in range(3):                                             # square patches with tarred rims
        x = x0 + (x1 - x0) * (.30 + .24 * k)
        y = half(x) * (-.25, .15, -.55)[k]
        with t.at(x, y, z + .017, yaw=(8, -14, 31)[k]):
            t.box(-.27, .27, -.20, .20, 0, .005, S("plastic", (.035, .033, .030), wear=0), e=0), t.box(-.22, .22, -.15, .15, .005, .012, st.but(col=(.26, .25, .22)), e=0)
    for k in range(60 if t.lod == 0 else 0):                       # gravel gathers at the rims
        x = R.uniform(x0 + .1, x1 - .1)
        y = half(x) * (1 - .55 * R.random() ** 2.2) * R.choice((-1, 1)) * .97
        q = R.uniform(.012, .030)
        with t.at(x, y, z + .017 + q * .3, yaw=R.uniform(0, 90), scale=(1, .8, .6)):
            t.ball((0, 0, 0), q, S("concrete", (.55, .50, .42), wear=0), 4)


def cooler(t, x, y, z, yaw=0):
    """air conditioner on two rails, its grille towards the local x axis"""
    with t.at(x, y, z, yaw=yaw):
        for s in (-1, 1):
            t.box(-.30, .30, s * .28 - .03, s * .28 + .03, 0, .07, DARK, e=.006)
        t.box(-.25, .25, -.42, .42, .07, .72, GREY, e=.02)
        with t.at(.25, 0, .395):
            t.turn([(.27, 0), (.27, .02), (.24, .02), (.24, .004), (0, .004)], GREY, 24, axis="x", sts=[GREY, GREY, GREY, BLACKP.but(shade=.5)], smooth=20)
            for k in range(5 if t.lod < 2 else 0):
                with t.at(.010, 0, 0, roll=36 * k):
                    t.box(0, .006, -.25, .25, -.005, .005, STEEL, e=0)
            for q in (.10, .18) if t.lod == 0 else ():
                tube(t, [(.018, q * math.cos(a), q * math.sin(a)) for a in [k * .5236 for k in range(12)]], .004, STEEL, 3, closed=True)
        tube(t, [(-.25, .2, .2), (-.40, .2, .2), (-.40, .2, .03)], .022, S("canvas", (.5, .5, .46), wear=0), 7, bend=.06)


def horn(t, x, y, z, yaw, tilt=8):
    """loudspeaker"""
    with t.at(x, y, z, yaw=yaw, pitch=tilt):
        t.turn([(.06, -.12), (.07, -.10), (.07, 0), (.03, .03), (.05, .15), (.10, .28), (.19, .38), (.20, .385), (.095, .27), (.02, .12), (0, .12)], GREY, 16, axis="x", smooth=50)


@model(14.0)
def radio_station_b(t):
    """radio cabin between the legs of its own lattice tower, on stilts with a gallery, 5 x 5 m, tower 13.5 m with two dishes"""
    apron(t, 0, 0, 3.6, 3.4, .04, p=3)
    A, ZT, ZR = 2.28, 9.5, 4.28
    half = lambda z: A - .21 * z / ZR if z < ZR else 1.36 + (.28 - 1.36) * (min(1, (z - ZR) / (ZT - ZR))) ** .85      # noqa: E731
    IB = S("paint", (.30, .31, .29), wear=.9)
    def beam(a, b, h=.20, w=.13):
        """steel girder (I section) from a to b, its top at the height of the points"""
        a, b = V(a), V(b)
        n = V((0, 0, 1)).cross(b - a)
        with t.on(a, b - a, n):
            L = (b - a).length
            t.box(0, L, -w / 2, w / 2, -.016, 0, IB, e=.004), t.box(0, L, -w / 2, w / 2, -h, -h + .016, IB, e=.004), t.box(0, L, -.008, .008, -h + .016, -.016, IB, e=0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            t.box(sx * A - .32, sx * A + .32, sy * A - .32, sy * A + .32, -.15, .22, CONC, e=.04)
            t.keep = True
            b, q = half(ZR - .01), 1.36
            rod(t, (sx * A, sy * A, .2), (sx * b, sy * b, ZR - .18), .065 * (1, 1, 1.5)[t.lod], MASTW, 10)
            t.keep = False
            t.box(sx * A - .16, sx * A + .16, sy * A - .16, sy * A + .16, .22, .25, DARK, e=.006), t.box(sx * b - .13, sx * b + .13, sy * b - .13, sy * b + .13, ZR - .215, ZR - .19, DARK, e=.005)
            with t.at(sx * q, sy * q, ZR):                         # foot of the tower: plate, gussets, bolts
                t.box(-.15, .15, -.15, .15, 0, .025, DARK, e=.006)
                t.bolts([(c, d) for c in (-.11, .11) for d in (-.11, .11)], .018, h=.045)
                for yaw in (0, 90):
                    with t.at(0, 0, 0, yaw=yaw):
                        t.prism([(-.13, .02), (.13, .02), (.055, .20), (-.055, .20)], -.007, .007, GREY, e=0)
            t.solid([(sx * half(z) + a, sy * half(z) + c, z) for z in (0, 4.2) for a in (-.07, .07) for c in (-.07, .07)])
    b = half(ZR - .01)
    for s in (-1, 1):
        beam((-b - .1, s * b, ZR), (b + .1, s * b, ZR)), beam((s * b, -b, ZR), (s * b, b, ZR)), beam((-b, s * 1.36, ZR), (b, s * 1.36, ZR), .18, .11), beam((s * 1.36, -b, ZR - .002), (s * 1.36, b, ZR - .002), .17, .10)
        for m in (-1, 1):                                          # braces: crossed rods below the cabin floor, knees at the top
            rod(t, (m * half(.25), s * half(.25), .25), (-m * half(1.2), s * half(1.2), 1.2), .018, MASTW, 6), rod(t, (-half(.2), m * half(.25), .25), (-half(1.2), -m * half(1.2), 1.2), .018, MASTW, 6)
            rod(t, (m * half(3.3), s * half(3.3), 3.3), (m * (b - .75), s * b, ZR - .2), .032, MASTW, 7), rod(t, (s * half(3.3), m * half(3.3), 3.3), (s * b, m * (b - .75), ZR - .2), .032, MASTW, 7)
    lev = [ZR, 5.5, 6.6, 7.6, 8.6, ZT]
    for i in range(1, len(lev)):
        a, b, za, zb = half(lev[i - 1]), half(lev[i]), lev[i - 1], lev[i]
        st = MASTR if i % 2 else MASTW
        for s in (-1, 1):
            for m in (-1, 1):
                t.keep = True
                rod(t, (m * a, s * a, za), (m * b, s * b, zb), .046 * (1, 1, 1.5)[t.lod], st, 9, caps=t.lod < 2)
                t.keep = False
                rod(t, (m * a, s * a, za + .05), (-m * b, s * b, zb), .020, st, 5), rod(t, (s * a, m * a, za + .05), (s * b, -m * b, zb), .020, st, 5)
            rod(t, (-b, s * b, zb), (b, s * b, zb), .026, st, 6), rod(t, (s * b, -b, zb), (s * b, b, zb), .026, st, 6)
    mast(t, 0, 0, ZT - .3, 12.9, .36, .5, guys=(), yaw=30, band=1.8)
    head(t, 0, 0, 12.9)
    for i in range(4):
        a = 45 + 90 * i
        e = (4.3 * math.cos(math.radians(a)), 4.3 * math.sin(math.radians(a)), .1)
        rope(t, (.1 * math.cos(math.radians(a)), .1 * math.sin(math.radians(a)), 11.9), e, .12, .008, 5, DARK), t.box(e[0] - .2, e[0] + .2, e[1] - .2, e[1] + .2, -.15, .12, CONC, e=.03)
    # platform and cabin
    Z = 1.45
    for i in range(20 if t.lod < 2 else 1):
        n = 20 if t.lod < 2 else 1
        t.box(-1.95 + 4.45 * i / n, -1.95 + 4.45 * (i + 1) / n - .012, -1.95, 1.95, Z - .05, Z + t.rnd.uniform(-.003, .003), WOOD, e=.006)
    for y in (-1.5, -.5, .5, 1.5):
        t.box(-1.95, 2.5, y - .05, y + .05, Z - .22, Z - .05, WOOD, e=.008)
    for x in (-1.7, 0, 2.3):
        for y in (-1.5, 1.5):
            t.box(x - .07, x + .07, y - .07, y + .07, -.1, Z - .2, WOOD, e=.01), t.box(x - .14, x + .14, y - .14, y + .14, -.15, .10, CONC, e=.02)
    block(t, -1.95, 2.5, -1.95, 1.95, Z - .2, Z)
    W = 1.5
    for yaw, d in ((0, 1.35), (90, W), (180, 1.65), (270, W)):
        L0 = W if yaw in (0, 180) else 1.5
        ox = -.15 if yaw in (90, 270) else 0
        with face(t, *((d if yaw == 0 else -d, 0) if yaw in (0, 180) else (ox, d if yaw == 90 else -d)), Z, yaw):
            hs = {0: [rect(-1.28, -.62, .95, 1.85), rect(.62, 1.28, .95, 1.85), rect(-.44, .44, .0, 2.02)], 180: []}.get(yaw, [rect(-1.1, 1.1, .95, 1.85)])
            t.plate(rect(-L0, L0, 0, 2.3), .07, GREENW, e=.004, z=-.07, holes=hs, grain=(1, 0, 0))
            for s in (-1, 1):
                t.box(s * (L0 - .05) - .06, s * (L0 - .05) + .06, 0, 2.3, 0, .025, CREAM, e=.005)
            if yaw == 0:
                window(t, -.95, 1.4, .66, .9, 2, 1, CREAM, sill=WOOD, curtain=OCHRE), window(t, .95, 1.4, .66, .9, 2, 1, CREAM, sill=WOOD, curtain=OCHRE), door(t, 0, 0, .80, 1.95, CREAM, CREAM)
            elif yaw != 180:
                window(t, 0, 1.4, 2.2, .9, 4, 1, CREAM, sill=WOOD)
            else:
                t.box(-.9, -.3, .9, 1.7, 0, .2, GREY, e=.015), t.decal("warn_tri", (-.6, 1.35, .2), (1, 0, 0), (0, 1, 0), .32)
                t.decal("c_welle", (.1, 2.02, 0), (1, 0, 0), (0, 1, 0), 1.6)
    block(t, -1.65, 1.35, -W, W, Z, Z + 2.5)
    t.box(-1.95, 1.85, -1.80, 1.80, Z + 2.30, Z + 2.42, CREAM, e=.02), felt(t, lambda x: 1.76, -1.9, 1.8, Z + 2.42, .95)
    with face(t, 2.17, 0, 0, 0):                                   # name on the front girder
        for q in (-1.0, 1.0):
            t.box(q - .03, q + .03, ZR - .28, ZR + .30, .0, .03, DARK, e=.005)
        t.box(-1.35, 1.35, ZR - .24, ZR + .36, .03, .065, WOOD, e=.008)
        t.decal("b_funk", (0, ZR + .06, .065), (1, 0, 0), (0, 1, 0), 2.35)
    # railing and stairs
    R = [(1.35, 1.9), (2.45, 1.9), (2.45, -.55)]
    for a, b in zip(R[:-1], R[1:]):
        for h in (.5, 1.0):
            rod(t, (*a, Z + h), (*b, Z + h), .022, MASTW, 6)
        t.solid([(*p, z) for p in (a, b, (a[0] + .05, a[1]), (b[0] + .05, b[1])) for z in (Z, Z + 1)])
    for p in (*R, (2.45, .7), (1.35, -1.9), (2.45, -1.9), (2.45, -1.55)):
        rod(t, (*p, Z - .1), (*p, Z + 1.02), .024, MASTW, 6)
    for h in (.5, 1.0):
        rod(t, (1.35, -1.9, Z + h), (2.45, -1.9, Z + h), .022, MASTW, 6)
    for i in range(7):
        z = Z - .19 * (i + 1)
        t.box(2.52 + .25 * i, 2.52 + .25 * i + .27, -1.5, -.6, z - .04, z, WOOD, e=.007)
    for y in (-1.53, -.60):
        t.panel((2.45, y, Z - .30), (4.15, y, -.08), (4.25, y, .10), (2.50, y, Z - .08), .04, WOOD, e=.006)
        rod(t, (2.5, y, Z + .95), (4.2, y, .98), .022, MASTW, 6), rod(t, (4.15, y, 0), (4.15, y, 1.0), .024, MASTW, 6)
    t.solid([(2.5, -1.5, 0), (2.5, -.6, 0), (4.25, -1.5, 0), (4.25, -.6, 0), (2.5, -1.5, Z), (2.5, -.6, Z), (4.25, -1.5, .1), (4.25, -.6, .1)])
    for sx, sy, z, yaw, kind, r in ((1, 1, 5.35, 25, "solid", .78), (-1, -1, 6.25, 215, "mesh", .74), (1, -1, 7.15, -40, "drum", .46), (-1, 1, 7.9, 140, "drum", .32)):
        h = half(z)                                                # antennas of different kinds, clamped to the legs
        q = math.radians(yaw)
        o = V((sx * h + .52 * math.cos(q), sy * h + .52 * math.sin(q), z))
        with t.at(*o, yaw=yaw):
            rod(t, (-.12, 0, -.34), (-.12, 0, .34), .038, GREY, 10)                         # short pipe the antenna is fixed to
            t.box(-.17, .0, -.08, .08, -.09, .09, DARK, e=.01)
            reflector(t, r, None, kind)
            rod(t, (-.12, 0, -.28), (.10, 0, -.10), .014, STEEL, 6)
        for d in (-.25, .25):
            g = half(z + d)
            p = V((sx * g, sy * g, z + d))
            e = o + V((-.12 * math.cos(q), -.12 * math.sin(q), d))
            rod(t, p, e, .024, DARK, 7)
            with t.at(*p, yaw=45 * sx * sy):
                t.box(-.075, .075, -.065, .065, -.035, .035, DARK, e=.008)
        tube(t, [o + V((-.10 * math.cos(q), -.10 * math.sin(q), -.12)), V((sx * h * .9, sy * h * .9, z - .6)), V((sx * half(5) * .8, sy * half(5) * .8, 5.0)), V((sx * .9, sy * .9, 4.0)), V((-.5, .45, Z + 2.46))], .015, BLACKP, 5, bend=.2)
    t.box(-.85, -.35, .25, .65, Z + 2.44, Z + 2.78, GREY, e=.015)                         # junction box, cooler, vent on the roof
    cooler(t, .95, -.75, Z + 2.44, 0)
    with t.at(-1.2, -.95, Z + 2.43):
        t.turn([(.22, 0), (.22, .03), (.13, .05), (.13, .22), (.23, .25), (.23, .29), (.08, .40), (0, .41)], STEEL, 22)
    rungs(t, (-.45, .0, 4.3), (-.14, 0, 9.4), .32)
    with face(t, -1.65, 0, Z, 180):                                # back wall: louvre, conduits, spare rope, emergency ladder
        t.box(.35, 1.15, 1.0, 1.65, 0, .03, CREAM, e=.006)
        for i in range(6):
            with t.at(.75, 1.08 + .098 * i, .035, roll=-35):
                t.box(-.35, .35, -.05, .05, -.006, .006, CREAM, e=.002)
        tube(t, [(-.72, 1.7, .08), (-.72, 2.28, .08)], .022, LEADF, 7), tube(t, [(-.45, .9, .08), (-.45, .28, .08), (.25, .28, .08), (.25, -.3, .08)], .020, LEADF, 7, bend=.08)
        for i in range(4):
            tube(t, [(-1.15 + (.15 + .01 * i) * math.cos(a), 1.3 + .19 * math.sin(a), .05 + .035 * i) for a in [k * .6283 for k in range(10)]], .017, ROPE, 5, closed=True)
        rod(t, (-1.15, 1.47, 0), (-1.15, 1.50, .20), .014, DARK, 6)
        t.box(-1.45, 1.45, .0, .10, .0, .03, CREAM, e=.005)
    for a in (20, 140, 260):
        horn(t, .25 * math.cos(math.radians(a)), .25 * math.sin(math.radians(a)), 10.3, a)
    bags(t, [(-2.0, -2.75), (.6, -2.75)], 4), tub(t, 4.5, -1.95), tub(t, 4.5, -.1)
    drum(t, -.6, .3, 0), drum(t, -.05, .55, 0, RED), crate(t, .8, .1, 0, .7, .5, .45, 15, text="socken")
    boots(t, 1.75, -.35, Z, 0), bucket(t, 2.7, .6)
    duckboard(t, 4.3, 5.6, -1.5, -.6)
