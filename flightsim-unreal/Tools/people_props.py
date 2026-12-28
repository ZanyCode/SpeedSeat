"""What the people wear and carry that is not part of the avatars: straw hats, caps, basket, bag, crate, broom, headset.

Every function gets the Person (posed body, rest body) and returns pieces: (points, texture points, faces [(points, texture points)], texture,
options). Points in metres, the same frame as the person.
"""
import math

import numpy as np
from mathutils import Matrix, Vector, noise

import people_mh as MH

TAU = 2 * math.pi


def skull(w, rx, ry, n=2.5):
    """a head from above is rounder than a box and fuller than an ellipse"""
    r = (abs(math.cos(w)) ** n + abs(math.sin(w)) ** n) ** (-1 / n)
    return Vector((rx * math.cos(w) * r, ry * math.sin(w) * r, 0))


def lathe(prof, n, tu=1.0, vs=1.0, warp=None, full=False):
    """rings (radius x, radius y, z); texture: once around = tu, along the profile by length * vs"""
    V, T, F = [], [], []
    s = 0.0
    for i, (rx, ry, z) in enumerate(prof):
        if i:
            a = prof[i - 1]
            s += math.hypot((rx + ry - a[0] - a[1]) / 2, z - a[2])
        for k in range(n + 1):
            w = TAU * k / n
            p = (skull(w, rx, ry) if full else Vector((rx * math.cos(w), ry * math.sin(w), 0))) + Vector((0, 0, z))
            V.append(warp(p, i, w) if warp else p)
            T.append((k / n * tu, s * vs))
    m = n + 1
    for i in range(len(prof) - 1):
        for k in range(n):
            q = [i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k]
            F.append((q, q))
    return V, T, F


def tube(pts, r, n=8, tu=1.0, vs=4.0, flat=1.0):
    V, T, F = [], [], []
    s = 0.0
    pts = [Vector(p) for p in pts]
    up = None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        up = (up - d * d.dot(up)).normalized() if up else d.orthogonal().normalized()
        side = d.cross(up)
        if i:
            s += (p - pts[i - 1]).length
        rr = r[i] if hasattr(r, "__len__") else r
        for k in range(n + 1):
            w = TAU * k / n
            V.append(p + up * math.cos(w) * rr + side * math.sin(w) * rr * flat)
            T.append((k / n * tu, s * vs))
    m = n + 1
    for i in range(len(pts) - 1):
        for k in range(n):
            q = [i * m + k, i * m + k + 1, (i + 1) * m + k + 1, (i + 1) * m + k]
            F.append((q, q))
    for i, rev in ((0, True), (len(pts) - 1, False)):
        q = [i * m + k for k in range(n)]
        F.append((q[::-1] if rev else q, q[::-1] if rev else q))
    return V, T, F


def box(c, size, vs=3.0, M=None):
    V, T, F = [], [], []
    x, y, z = (Vector(v) for v in ((size[0] / 2, 0, 0), (0, size[1] / 2, 0), (0, 0, size[2] / 2)))
    for a, b, d in ((x, y, z), (y, x, -z), (y, z, x), (z, y, -x), (z, x, y), (x, z, -y)):
        k = len(V)
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            V.append(Vector(c) + d + a * i + b * j)
            T.append((.5 + i * a.length * vs, .5 + j * b.length * vs))
        F.append(([k, k + 1, k + 2, k + 3],) * 2)
    return ([M @ v for v in V] if M else V), T, F


def join(*ps):
    V, T, F = [], [], []
    for v, t, f in ps:
        k = len(V)
        V += list(v)
        T += list(t)
        F += [([i + k for i in a], [i + k for i in b]) for a, b in f]
    return V, T, F


def moved(p, M):
    return [M @ Vector(v) for v in p[0]], p[1], p[2]


def head_frame(P, level=.072):
    """rest points of the head, the matrix of its pose, and the ellipse of the skull `level` below the crown"""
    M = Matrix(P.M[P.rig.names.index("head")].tolist())
    B = P.V[:13380]
    top = B[:, 2].max()
    ring = B[(np.abs(B[:, 2] - (top - level)) < .016) & (np.abs(B[:, 1]) < .2)]
    return M, top, ring[:, 0].min(), ring[:, 0].max(), np.abs(ring[:, 1]).max()


def straw_hat(P, brim=.070, tip=-3.0, band=(.04, .025, .02), tex="straw", shift=0.0, crown=.088, paint=None, dent=.007, droop=0.0, asleep=False):
    """sits on forehead and ears: the brim begins 7 cm below the crown of the head"""
    M, top, x0, x1, hy = head_frame(P, .088)
    cx, rx, ry = (x0 + x1) / 2, (x1 - x0) / 2 + .003, hy + .003
    base = Matrix.Translation((cx, 0, top - .071 + shift)) @ Matrix.Rotation(math.radians(tip), 4, "Y")
    if asleep:                                                 # lies on the face
        base = Matrix.Translation((x1 - .004, 0, top - .118)) @ Matrix.Rotation(math.radians(97), 4, "Y")

    def warp(p, i, w):
        r = math.hypot(p.x / rx, p.y / ry)
        k = max(0.0, r - 1.05)
        p.z += k * (.012 * math.sin(2 * w + 1) + .010 * math.sin(3 * w + .4) + .02 * abs(math.sin(w)) ** 2)      # an old hat is not flat
        p.z -= droop * k * k
        if i >= 6:                                             # dent along the top of the crown
            p.z -= dent * math.exp(-(p.y / .022) ** 2)
        return p
    b = brim
    c = crown
    prof = [(rx + b, ry + b, -.020), (rx + b * .66, ry + b * .66, -.010), (rx + b * .33, ry + b * .33, -.003), (rx + .004, ry + .004, .004), (rx, ry, .030), (rx * .97, ry * .97, c * .62), (rx * .90, ry * .88, c * .90),
            (rx * .74, ry * .70, c), (rx * .40, ry * .36, c * 1.01), (.001, .001, c * 1.0)]
    outer = lathe(prof, 36, 2.0, 7.0, warp=warp, full=True)
    under = lathe([(rx - .002, ry - .002, .010), (rx + b * .33, ry + b * .33, -.007), (rx + b * .66, ry + b * .66, -.014), (rx + b, ry + b, -.0235), (rx + b, ry + b, -.020)], 36, 2.0, 7.0, warp=lambda p, i, w: warp(p, 0, w), full=True)
    ribbon = lathe([(rx + .0035, ry + .0035, .007), (rx + .0025, ry + .0025, .033)], 36, 6.0, 6.0, full=True)
    K = M @ base
    return [(*moved(join(outer, under), K), tex, {"paint": paint} if paint else {}), (*moved(ribbon, K), "plain", {"paint": band})]


def cap(P, col=(.03, .05, .10), lift=0.0, tip=5):
    """baseball cap without a print: six panels with stitched seams, a button, soft folds in the cloth"""
    M, top, x0, x1, hy = head_frame(P)
    cx, rx, ry = (x0 + x1) / 2, (x1 - x0) / 2 + .006, hy + .006
    K = M @ Matrix.Translation((cx, 0, top - .070 + lift)) @ Matrix.Rotation(math.radians(tip), 4, "Y")
    q = [(1.0, -.012), (1.012, -.002), (1.006, .012), (.99, .026), (.955, .042), (.89, .056), (.77, .068), (.61, .076), (.42, .081), (.22, .084), (.001, .085)]
    crown = lathe([(rx * a, ry * a, z) for a, z in q], 48, 8, 8, full=True)
    g = np.random.default_rng(int(abs(col[0] * 1e4)) + 7)
    ph = g.uniform(0, 6.28, 6)

    def soft(v):
        """panels bulge between the seams, the cloth sinks in behind the stiff front"""
        w, h = math.atan2(v.y / ry, v.x / rx), max(0.0, v.z) / .085
        r = math.hypot(v.x / rx, v.y / ry)
        k = 1 + .016 * abs(math.sin(3 * w)) * min(1, r * 2) * min(1, h * 4) - .008
        k += (.010 * math.sin(5 * w + 7 * h + ph[0]) + .008 * math.sin(9 * w - 11 * h + ph[1])) * min(1, h * 2) * (.35 if math.cos(w) > .4 else 1)
        z = v.z - .010 * max(0, -math.cos(w)) * h * r - (.006 * math.exp(-((v.x / rx + .15) / .22) ** 2) * h) + .003 * math.sin(3 * v.x / rx + 4 * v.y / ry + ph[2]) * h
        return Vector((v.x * k, v.y * k, z))
    crown = ([soft(Vector(v)) for v in crown[0]], *crown[1:])
    prof = lambda t: (float(np.interp(t, np.linspace(0, 1, len(q)), [a for a, _ in q])), float(np.interp(t, np.linspace(0, 1, len(q)), [z for _, z in q])))      # noqa: E731
    seams = [tube([soft(Vector((rx * prof(t)[0] * math.cos(w), ry * prof(t)[0] * math.sin(w), prof(t)[1]))) for t in np.linspace(.03, .97, 11)], .0017, 5, .2, 8) for w in np.arange(6) * math.pi / 3]
    knob = moved(lathe([(.007, .007, 0), (.0065, .0065, .003), (.001, .001, .005)], 8, 1, 1), Matrix.Translation(soft(Vector((0, 0, .085)))))
    V, T, F = [], [], []
    n, m = 14, 5
    for layer, dz in ((0, 0.0), (1, -.004)):
        for i in range(m + 1):
            for k in range(n + 1):
                w = math.radians(-62 + 124 * k / n)
                t = i / m
                e = skull(w, rx, ry)
                x = e.x + t * .078 * (math.cos(w * .55) ** 1.5)
                y = e.y * (1 - .10 * t)
                V.append(Vector((x - .002, y, -.010 - t * (.9 * y * y / .07 * .16 + .014) + dz)))
                T.append((k / n * 2, t))
        o = layer * (m + 1) * (n + 1)
        for i in range(m):
            for k in range(n):
                f = [o + i * (n + 1) + k, o + (i + 1) * (n + 1) + k, o + (i + 1) * (n + 1) + k + 1, o + i * (n + 1) + k + 1]
                F.append((f if not layer else f[::-1],) * 2)
    o = (m + 1) * (n + 1)
    for k in range(n):
        f = [m * (n + 1) + k, o + m * (n + 1) + k, o + m * (n + 1) + k + 1, m * (n + 1) + k + 1]
        F.append((f, f))
    dark = tuple(.62 * c for c in col)
    row = [tube([V[i * (n + 1) + k] + Vector((0, 0, .0006)) for k in range(1, n)], .0009, 4, .2, 6) for i in (2, 4)]      # stitching on the peak
    return [(*moved(join(crown, (V, T, F), knob), K), "plain", {"paint": col, "tris": 1500, "rough": .95}), (*moved(join(*seams, *row), K), "plain", {"paint": dark, "tris": 700, "rough": .95})]


def fruit(s, n=12):
    """round, a little flat at the stalk"""
    return lathe([(max(.001, s * math.sin(a)), max(.001, s * math.sin(a)), -s * math.cos(a) * (1 if a < 2 else .95)) for a in np.linspace(0, math.pi, 8)], n, 1, 1)


def basket(P, at, r=.17, h=.17, fill=((.55, .24, .02), (.42, .05, .02), (.25, .33, .04)), handle=True, M=None):
    K = M or Matrix.Translation(at)
    f = lambda z: .74 + .26 * (z / h) ** .7      # noqa: E731
    out = lathe([(.001, .001, 0), (r * .72, r * .62, 0)] + [(r * f(z), r * .86 * f(z), z) for z in (0.0, h * .33, h * .66, h)] + [(r * 1.03, r * .89, h + .012), (r * .97, r * .83, h + .012), (r * .90, r * .77, h * .7)], 24, 4, 7)
    parts = [out]
    if handle:
        parts.append(tube([(0, r * .86 * math.cos(a), h + r * 1.05 * math.sin(a)) for a in np.linspace(0, math.pi, 13)], .008, 6, .2, 6))
    res = [(*moved(join(*parts), K), "wicker", {})]
    import random
    g = random.Random(4)
    for c in fill:
        fr = []
        for _ in range(4):
            a, d, s = g.uniform(0, TAU), g.uniform(0, r * .55), g.uniform(.032, .042)
            fr.append(moved(fruit(s), K @ Matrix.Translation((d * math.cos(a), d * math.sin(a) * .85, h * .82 + g.uniform(0, .02)))))
        res.append((*join(*fr), "plain", {"paint": c, "tris": 170 * len(fr)}))
    return res


def bag(P, hand, tex="madras"):
    """shopping bag that hangs from the hand"""
    h = Vector(hand)
    prof = []
    for z, a, b in ((0, .13, .055), (.02, .155, .075), (.16, .165, .080), (.28, .150, .050), (.34, .140, .022)):
        prof.append((a, b, z))
    q = lathe([(.001, .001, 0)] + prof, 20, 2, 2.2, warp=lambda p, i, w: Vector((p.x, p.y, p.z)) + Vector((noise.noise(p * 14), noise.noise(p * 14 + Vector((5, 0, 0))), 0)) * .012)
    K = Matrix.Translation(h + Vector((0, 0, -.485)))
    st = [tube([(-.07, y, .33), (-.055, y * .6, .41), (-.012, y * .2, .482), (.012, y * .2, .482), (.055, y * .6, .41), (.07, y, .33)], .006, 6, .1, 2) for y in (-.022, .022)]
    return [(*moved(join(q, *st), K), tex, {})]


def crate(P, at, size=(.34, .48, .22), yaw=0.0):
    K = Matrix.Translation(at) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    x, y, z = size
    t = .012
    b = [box((0, 0, t / 2), (x, y, t))]
    for k in range(3):
        w = z / 3 - .012
        c = z * (k + .5) / 3
        b += [box((sx * (x / 2 - t / 2), 0, c), (t, y, w)) for sx in (-1, 1)] + [box((0, sy * (y / 2 - t / 2), c), (x - 2 * t, t, w)) for sy in (-1, 1)]
    b += [box((sx * (x / 2 - .025), sy * (y / 2 - .025), z / 2), (.026, .026, z)) for sx in (-1, 1) for sy in (-1, 1)]
    res = [(*moved(join(*b), K), "wood", {})]
    import random
    g = random.Random(8)
    for c in ((.62, .33, .02), (.55, .20, .02), (.38, .40, .04)):
        fr = []
        for _ in range(8):
            s = g.uniform(.036, .046)
            fr.append(moved(fruit(s), K @ Matrix.Translation((g.uniform(-1, 1) * (x / 2 - .06), g.uniform(-1, 1) * (y / 2 - .06), z - .035 + g.uniform(0, .02)))))
        res.append((*join(*fr), "plain", {"paint": c, "tris": 170 * len(fr)}))
    return res


def broom(P, a, b):
    """a: upper end, b: foot of the bristles; a flat bundle of single stalks, sewn twice"""
    import random
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    e = b - d * .34
    st = tube([a, a.lerp(e, .5), e + d * .06], .0125, 10, .3, 3)
    side = d.cross(Vector((0, 0, 1))).normalized()
    flat = d.cross(side)
    g = random.Random(3)
    stalks = []
    for k in range(76):
        u, v = g.uniform(-1, 1), g.uniform(-1, 1)
        w = side * u * .013 + flat * v * .009
        o = side * (u * .085 + g.uniform(-.008, .008)) + flat * (v * .022 + g.uniform(-.006, .006))
        q = [e + w, e + d * .09 + w * 1.7 + o * .12, e + d * .22 + o * .62, b + o - d * g.uniform(0, .025)]
        q[3].z = max(q[3].z, .004)
        stalks.append(tube(q, [.0045, .0045, .0035, .002], 4, .3, 6))
    core = tube([e - d * .01, e + d * .03, e + d * .12, e + d * .2], [.015, .021, .030, .034], 12, 2, 5, .5)
    sew = [tube([e + d * t + side * math.cos(w) * x + flat * math.sin(w) * y for w in np.linspace(0, TAU, 17)], .0028, 4, .1, 2) for t, x, y in ((.045, .026, .016), (.105, .036, .020))]
    return [(*st, "wood", {}), (*join(core, *stalks), "straw", {"tris": 2600}), (*join(*sew), "plain", {"paint": (.25, .03, .02), "tris": 260})]


def headset(P, col=(.02, .02, .022), mic=True):
    M, top, x0, x1, hy = head_frame(P)
    ear = P.V[:13380]
    e = ear[(ear[:, 2] > top - .16) & (ear[:, 2] < top - .09)]
    cx = float(e[np.abs(e[:, 1]) > hy - .002][:, 0].mean()) if len(e) else (x0 + x1) / 2 - .01
    cz = top - .125
    if hasattr(P.rig, "J"):                                    # ears of the avatars
        q = e[np.abs(e[:, 1]) > np.abs(e[:, 1]).max() - .006]
        cx, cz, hy = float(q[:, 0].mean()) - .004, float(q[:, 2].mean()) - .006, float(np.abs(e[:, 1]).max()) - .012
    ps = []
    for s in (-1, 1):
        cup = lathe([(.001, .001, .034), (.020, .024, .034), (.030, .037, .028), (.033, .041, .012), (.034, .043, .004), (.029, .037, -.004), (.001, .001, -.004)], 16, 1, 5)
        ps.append(moved(cup, Matrix.Translation((cx, s * (hy + .004), cz)) @ Matrix.Rotation(math.radians(-90 * s), 4, "X")))
    ps.append(tube([(cx, (hy + .030) * math.cos(a), cz + .02 + (top + (.004 if hasattr(P.rig, 'J') else .012) - cz - .02) * math.sin(a)) for a in np.linspace(0, math.pi, 17)], .012, 8, .5, 4, .35))
    if mic:
        y = hy + .034
        ps.append(tube([(cx, y, cz - .02), (cx + .05, y - .004, cz - .045), (x1 - .01, y - .03, cz - .058), (x1 + .018, .030, cz - .052)], .003, 6, .1, 2))
        ps.append(moved(lathe([(.001, .001, -.012), (.009, .009, -.006), (.010, .010, .004), (.001, .001, .012)], 8, 1, 2), Matrix.Translation((x1 + .018, .028, cz - .052))))
    return [(*moved(join(*ps), M), "plain", {"paint": col})]
