"""What the people wear and carry that is not in the MakeHuman packs: straw hats, head scarves, vest, basket, bag, crate, broom, headset.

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


def head_frame(P):
    """rest points of the head, the matrix of its pose, and the ellipse of the skull 7 cm below the crown"""
    M = Matrix(P.M[P.rig.names.index("head")].tolist())
    B = P.V[:13380]
    top = B[:, 2].max()
    ring = B[(np.abs(B[:, 2] - (top - .072)) < .016) & (np.abs(B[:, 1]) < .2)]
    return M, top, ring[:, 0].min(), ring[:, 0].max(), np.abs(ring[:, 1]).max()


def straw_hat(P, brim=.085, tip=7.0, band=(.04, .025, .02), tex="straw", shift=0.0, crown=.10):
    M, top, x0, x1, hy = head_frame(P)
    cx, rx, ry = (x0 + x1) / 2, (x1 - x0) / 2 + .007, hy + .008
    base = Matrix.Translation((cx, 0, top - .062 + shift)) @ Matrix.Rotation(math.radians(tip), 4, "Y")

    def warp(p, i, w):
        r = math.hypot(p.x / rx, p.y / ry)
        k = max(0.0, r - 1.05)
        p.z += k * (.012 * math.sin(2 * w + 1) + .010 * math.sin(3 * w + .4) + .02 * abs(math.sin(w)) ** 2)      # an old hat is not flat
        if i >= 6:                                             # dent along the top of the crown
            p.z -= .016 * math.exp(-(p.y / .022) ** 2)
        return p
    b = brim
    c = crown
    prof = [(rx + b, ry + b, -.020), (rx + b * .66, ry + b * .66, -.010), (rx + b * .33, ry + b * .33, -.003), (rx + .004, ry + .004, .004), (rx, ry, .030), (rx * .97, ry * .97, c * .62), (rx * .90, ry * .88, c * .90),
            (rx * .74, ry * .70, c), (rx * .40, ry * .36, c * 1.01), (.001, .001, c * 1.0)]
    outer = lathe(prof, 36, 2.0, 7.0, warp=warp, full=True)
    under = lathe([(rx - .002, ry - .002, .010), (rx + b * .33, ry + b * .33, -.007), (rx + b * .66, ry + b * .66, -.014), (rx + b, ry + b, -.0235), (rx + b, ry + b, -.020)], 36, 2.0, 7.0, warp=lambda p, i, w: warp(p, 0, w), full=True)
    ribbon = lathe([(rx + .0035, ry + .0035, .007), (rx + .0025, ry + .0025, .033)], 36, 6.0, 6.0, full=True)
    K = M @ base
    return [(*moved(join(outer, under), K), tex, {}), (*moved(ribbon, K), "plain", {"paint": band})]


def cap(P, col=(.03, .05, .10)):
    """baseball cap without a print"""
    M, top, x0, x1, hy = head_frame(P)
    cx, rx, ry = (x0 + x1) / 2, (x1 - x0) / 2 + .006, hy + .006
    K = M @ Matrix.Translation((cx, 0, top - .070)) @ Matrix.Rotation(math.radians(5), 4, "Y")
    q = [(1.0, -.012), (1.01, .010), (.985, .034), (.90, .056), (.76, .070), (.58, .080), (.36, .086), (.15, .088), (.001, .088)]
    crown = lathe([(rx * a, ry * a, z) for a, z in q], 32, 8, 8, full=True)
    V, T, F = [], [], []
    n, m = 14, 5
    for layer, dz in ((0, 0.0), (1, -.004)):
        for i in range(m + 1):
            for k in range(n + 1):
                w = math.radians(-62 + 124 * k / n)
                t = i / m
                e = skull(w, rx, ry)
                x = e.x + t * .072 * (math.cos(w * .55) ** 1.5)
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
    return [(*moved(join(crown, (V, T, F)), K), "plain", {"paint": col})]


def scarf(P, tex="madras", opt=None):
    """cloth tied around the head, knot at the back"""
    M, top, x0, x1, hy = head_frame(P)
    d = MH.data()
    B = P.V
    front, back = Vector((x1, 0, top - .058)), Vector((x0, 0, top - .150))
    n = (front - back).cross(Vector((0, 1, 0))).normalized()
    if n.z < 0:
        n = -n
    knot = Vector((x0 - .012, 0, top - .135))
    import bmesh
    bm, ids = bmesh.new(), {}
    for g, f, t in d["FT"]:
        c = B[f].mean(0)
        if g != "body" or c[2] < top - .22 or abs(c[1]) > hy + .006:
            continue
        for i in f:
            if i not in ids:
                ids[i] = bm.verts.new(B[i])
        bm.faces.new([ids[i] for i in f])
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=back, plane_no=n, clear_inner=True)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True, smooth=.5)
    bm.verts.index_update()
    V, F, T = [v.co.copy() for v in bm.verts], [([v.index for v in f.verts],) * 2 for f in bm.faces], []
    edge = [v.index for v in bm.verts if any(len(e.link_faces) == 1 for e in v.link_edges)]
    bm.free()
    cen = Vector(((x0 + x1) / 2, 0, top - .10))
    q = []
    for v in V:
        e = (v - cen).normalized()
        h = max(0.0, (v - back).dot(n))
        to = (v - knot)
        ang = math.atan2(to.y, to.z + .001)
        o = .010 + .006 * min(1, h / .05) + .0045 * math.sin(ang * 13 + 3 * noise.noise(v * 20)) * min(1, to.length / .06) * math.exp(-to.length / .16) + .003 * noise.noise(v * 30)
        q.append(v + e * o)
        T.append((.5 + math.atan2(e.y, e.x + .3) * .16 * 2.2, .5 + e.z * .22 * 2.2))
    parts = [(q, T, F)]
    k = 40
    ring = {}
    for i in edge:                                             # the hem, once around (without the ears' and other small holes)
        v = q[i]
        if abs((v - back).dot(n)) < .025:
            w = int((math.atan2(v.y, v.x - cen.x) + math.pi) / TAU * k) % k
            if w not in ring or (v - cen).length > (ring[w] - cen).length:
                ring[w] = v
    line = [ring[w] for w in sorted(ring)]
    line = [sum((line[(i + j) % len(line)] for j in (-1, 0, 1)), Vector()) / 3 for i in range(len(line))]
    line.append(line[0])
    parts.append(tube(line, .0065, 6, .1, 1.6))
    ball = lathe([(.001, .001, -.020), (.017, .022, -.012), (.022, .028, 0), (.017, .022, .012), (.001, .001, .020)], 10, .3, 3)
    parts.append(moved(ball, Matrix.Translation(knot + Vector((-.008, 0, 0)))))
    for s in (-1, 1):
        parts.append(tube([knot, knot + Vector((-.02, .018 * s, -.03)), knot + Vector((-.022, .030 * s, -.075)), knot + Vector((-.012, .036 * s, -.115))], [.010, .015, .020, .012], 8, .2, 2.0, .25))
    return [(*moved(join(*parts), M), tex, dict(opt or {}))]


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
            b = lathe([(.001, .001, -s), (s * .75, s * .75, -s * .66), (s, s, 0), (s * .75, s * .75, s * .66), (.001, .001, s * .93)], 9, 1, 1)
            fr.append(moved(b, K @ Matrix.Translation((d * math.cos(a), d * math.sin(a) * .85, h * .82 + g.uniform(0, .02)))))
        res.append((*join(*fr), "plain", {"paint": c}))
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
            p = lathe([(.001, .001, -s), (s * .75, s * .75, -s * .66), (s, s, 0), (s * .75, s * .75, s * .66), (.001, .001, s * .92)], 9, 1, 1)
            fr.append(moved(p, K @ Matrix.Translation((g.uniform(-1, 1) * (x / 2 - .06), g.uniform(-1, 1) * (y / 2 - .06), z - .035 + g.uniform(0, .02)))))
        res.append((*join(*fr), "plain", {"paint": c}))
    return res


def broom(P, a, b):
    """a: upper end, b: foot of the bristles"""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    e = b - d * .32
    st = tube([a, a.lerp(e, .5), e], .0125, 8, .3, 3)
    side = d.cross(Vector((0, 0, 1))).normalized()
    V, T, F = tube([e - d * .02, e + d * .05, e + d * .16, b], [.016, .032, .055, .075], 14, 3, 6, .4)
    return [(*st, "wood", {}), (V, T, F, "straw", {})]


def headset(P, col=(.02, .02, .022), mic=True):
    M, top, x0, x1, hy = head_frame(P)
    ear = P.V[:13380]
    e = ear[(ear[:, 2] > top - .16) & (ear[:, 2] < top - .09)]
    cx = float(e[np.abs(e[:, 1]) > hy - .002][:, 0].mean()) if len(e) else (x0 + x1) / 2 - .01
    cz = top - .125
    ps = []
    for s in (-1, 1):
        cup = lathe([(.001, .001, .034), (.020, .024, .034), (.030, .037, .028), (.033, .041, .012), (.034, .043, .004), (.029, .037, -.004), (.001, .001, -.004)], 16, 1, 5)
        ps.append(moved(cup, Matrix.Translation((cx, s * (hy + .004), cz)) @ Matrix.Rotation(math.radians(-90 * s), 4, "X")))
    ps.append(tube([(cx, (hy + .030) * math.cos(a), cz + .02 + (top + .012 - cz - .02) * math.sin(a)) for a in np.linspace(0, math.pi, 17)], .012, 8, .5, 4, .35))
    if mic:
        y = hy + .034
        ps.append(tube([(cx, y, cz - .02), (cx + .05, y - .004, cz - .045), (x1 - .01, y - .03, cz - .058), (x1 + .018, .030, cz - .052)], .003, 6, .1, 2))
        ps.append(moved(lathe([(.001, .001, -.012), (.009, .009, -.006), (.010, .010, .004), (.001, .001, .012)], 8, 1, 2), Matrix.Translation((x1 + .018, .028, cz - .052))))
    return [(*moved(join(*ps), M), "plain", {"paint": col})]
