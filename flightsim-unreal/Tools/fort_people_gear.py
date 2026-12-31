"""What the garrison wears and carries: caps, berets, helmets, glasses, vests, rucksacks, aprons, crates, mugs ... Each piece has a number;
the bits of an instance's custom data decide which ones are seen. All pieces share one picture, T_fort_gear (make_fort_people_textures.py).

A piece: dict(V points, F [(points, texture points)], T texture points in metres, sw part of the picture, tint 0/1/2 colour of the instance's
top or lower part, rough, bone (None = follows the body below it), tris).
"""
import math

import bmesh
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

import people_props as PP

TAU = 2 * math.pi
IDS = {n: i + 1 for i, n in enumerate("cap beret helmet chef sailor officer headset glasses vest backpack scarf fork crate wrench cards mug ladle binoculars clipboard apron moustache badge towel rod tray".split())}
HATS = sum(1 << (IDS[n] - 1) for n in ("cap", "beret", "helmet", "chef", "sailor", "officer"))
# part of the picture (x, y, size) in 1/8 of its edge, and how many metres that edge covers
SW = {"camo": (0, 0, 4, .62), "ochre": (4, 0, 2, .40), "olive": (6, 0, 2, .40), "web": (4, 2, 2, .22), "white": (6, 2, 2, .40), "wood": (0, 4, 2, .62), "leather": (2, 4, 2, .30),
      "black": (4, 4, 1, .20), "metal": (5, 4, 1, .20), "lens": (6, 4, 1, .10), "cards": (7, 4, 1, .125), "emblem": (0, 6, 1, .07), "hair": (1, 6, 1, .09), "paper": (2, 6, 1, .32), "pass": (4, 6, 1, .08), "gold": (3, 6, 1, .10), "enamel": (4, 5, 1, .30), "hazard": (5, 5, 1, .30), "stencil": (6, 5, 2, .34)}


def piece(p, sw, gear, tint=0, rough=.8, bone=None, tris=None, uv=None):
    V, T, F = p
    return dict(V=[Vector(v) for v in V], T=[(float(a), float(b)) for a, b in T], F=[(list(a), list(b)) for a, b in F], sw=sw, gear=gear, tint=tint, rough=rough, bone=bone, tris=tris, fit=uv)


def metres(p):
    """texture points as metres on the surface (the shapes of people_props count in turns and lengths)"""
    V, T, F = p
    su = sv = n = 0
    for f, t in F:
        for i in range(len(f)):
            a, b, c, d = f[i], f[(i + 1) % len(f)], t[i], t[(i + 1) % len(f)]
            L = (Vector(V[a]) - Vector(V[b])).length
            du, dv = abs(T[c][0] - T[d][0]), abs(T[c][1] - T[d][1])
            if du > 4 * dv and du > 1e-6:
                su += L
                n += du
            elif dv > 4 * du and dv > 1e-6:
                sv += L
                n += 0
    U = sum(abs(T[t[i]][0] - T[t[(i + 1) % len(t)]][0]) for f, t in F for i in range(len(t)) if abs(T[t[i]][0] - T[t[(i + 1) % len(t)]][0]) > 4 * abs(T[t[i]][1] - T[t[(i + 1) % len(t)]][1]))
    W = sum(abs(T[t[i]][1] - T[t[(i + 1) % len(t)]][1]) for f, t in F for i in range(len(t)) if abs(T[t[i]][1] - T[t[(i + 1) % len(t)]][1]) > 4 * abs(T[t[i]][0] - T[t[(i + 1) % len(t)]][0]))
    a, b = su / max(U, 1e-6), sv / max(W, 1e-6)
    return V, [(t[0] * a, t[1] * b) for t in T], F


def solid(size, r=.008, seg=2, M=None, taper=1.0, puff=0.0):
    """box with round edges; texture points by the main direction of each face, in metres"""
    b = bmesh.new()
    bmesh.ops.create_cube(b, size=1.0)
    for v in b.verts:
        k = taper if v.co.z > 0 else 1.0
        v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2]))
    r = min(r, min(size) * .45)
    bmesh.ops.bevel(b, geom=b.edges[:], offset=r, segments=seg, affect="EDGES", profile=.5)
    if puff:
        bmesh.ops.subdivide_edges(b, edges=[e for e in b.edges if e.calc_length() > .03], cuts=2, use_grid_fill=True)
        for v in b.verts:
            q = [max(0.0, 1 - (2 * v.co[i] / size[i]) ** 2) for i in range(3)]
            v.co += v.normal * puff * max(q[1] * q[2] if abs(v.normal.x) > .7 else 0, q[0] * q[2] if abs(v.normal.y) > .7 else 0, q[0] * q[1] if abs(v.normal.z) > .7 else 0)
    b.normal_update()
    V, T, F = [], [], []
    b.verts.ensure_lookup_table()
    V = [(M @ v.co if M else v.co.copy()) for v in b.verts]
    for f in b.faces:
        n = f.normal
        a = max(range(3), key=lambda i: abs(n[i]))
        t = []
        for v in f.verts:
            c = v.co
            t.append(len(T))
            T.append((c.y, c.z) if a == 0 else (c.x + .3, c.z) if a == 1 else (c.y, c.x + .3))
        F.append(([v.index for v in f.verts], t))
    b.free()
    return V, T, F


def moved(p, M):
    return PP.moved(p, M)


def grid(P, thick=.0, inward=None):
    """surface from rows of points, with an edge that goes down by `thick`"""
    m, n = len(P), len(P[0])
    V = [Vector(q) for r in P for q in r]
    T, s = [], 0.0
    for i in range(m):
        s += (Vector(P[i][n // 2]) - Vector(P[i - 1][n // 2])).length if i else 0
        u = 0.0
        for k in range(n):
            u += (Vector(P[i][k]) - Vector(P[i][k - 1])).length if k else 0
            T.append((u, s))
    F = [([i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k],) * 2 for i in range(m - 1) for k in range(n - 1)]
    if thick:
        rim = [k for k in range(n)] + [i * n + n - 1 for i in range(1, m)] + [(m - 1) * n + k for k in range(n - 2, -1, -1)] + [i * n for i in range(m - 2, 0, -1)]
        c = len(V)
        for j in rim:
            i, k = divmod(j, n)
            V.append(V[j] - Vector(inward[i][k]) * thick)
            T.append((T[j][0], T[j][1] + thick))
        L = len(rim)
        for a in range(L):
            b = (a + 1) % L
            q = [rim[b], rim[a], c + a, c + b]
            F.append((q, q))
    return V, T, F


class Fitter:
    """casts rays onto the clothed body in its rest pose"""

    def __init__(self, P):
        self.P = P
        self.mv = P.rig.move
        X, F = [], []
        for o, k, _ in P.obs:
            if k == "scan":
                c = len(X)
                X += [v.co.copy() for v in o.data.vertices]
                F += [[c + i for i in p.vertices] for p in o.data.polygons]
        self.tree = BVHTree.FromPolygons(X, F)
        self.X = np.array([tuple(v) for v in X])
        self.j = lambda b: P.rig.joint(b) + self.mv
        self.head = P.rig.joint("head") + self.mv
        import people_rb as RB
        H = RB.Avatar(P.spec.get("head") or P.spec["body"])
        A = RB.Avatar(P.spec["body"])
        self.eyes = H.V[H.eyes] + np.array(A.J["neck01"] - H.J["neck01"]) + np.array(self.mv)

    def hit(self, a, d, off):
        h = self.tree.ray_cast(Vector(a), Vector(d).normalized())
        return None if h[0] is None else (h[0] - Vector(d).normalized() * off, h[1])

    def panel(self, ys, zs, side, off, thick, bulge=0.0):
        """cloth over chest (side 1) or back (-1): smoothed so that it hangs instead of clinging"""
        D = np.full((len(zs), len(ys)), np.nan)
        for i, z in enumerate(zs):
            for k, y in enumerate(ys):
                h = self.hit((side * .8, y(z) if callable(y) else y, z), (-side, 0, 0), 0)
                if h:
                    D[i, k] = h[0].x * side
        m = np.nanmedian(D)
        D = np.where(np.isnan(D), m, D)
        L = D.copy()
        for _ in range(8):
            q = np.pad(L, 1, mode="edge")
            L = np.maximum(D, (q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 4)
        P = [[Vector((side * (L[i, k] + off + bulge * math.sin(math.pi * k / (len(ys) - 1))), y(z) if callable(y) else y, z)) for k, y in enumerate(ys)] for i, z in enumerate(zs)]
        if side < 0:
            P = [r[::-1] for r in P]
        return P

    def strap(self, pts, dirs, w, off, sw="web", gear=0, tint=0, thick=.003, far=.35):
        """webbing along points on the body: every point is pushed along its direction onto the cloth, from `far` metres away"""
        C = []
        for p, d in zip(pts, dirs):
            d = Vector(d).normalized()
            h = self.hit(Vector(p) + d * (far[len(C)] if isinstance(far, list) else far), -d, off)
            C.append((h[0] if h else Vector(p) + d * off, d))
        G, N = [], []
        for i, (c, d) in enumerate(C):
            t = (C[min(i + 1, len(C) - 1)][0] - C[max(i - 1, 0)][0]).normalized()
            s = t.cross(d).normalized()
            G.append([c - s * w / 2, c, c + s * w / 2])
            N.append([d, d, d])
        # grid() looks outwards when the rows run so that u x v points along d
        n = (G[0][2] - G[0][0]).cross(G[1][1] - G[0][1])
        if n.dot(C[0][1]) < 0:
            G, N = [r[::-1] for r in G], [r[::-1] for r in N]
        return piece(grid(G, thick, N), sw, gear, tint, .85)


# ---------------------------------------------------------------- on the head

def crown_of(P):
    M, top, x0, x1, hy = PP.head_frame(P)
    return M, top, x0, x1, hy


def seat(P, B, up=.038, tip=-6, roll=0.0):
    """frame of a hat: X to the front, origin in the middle of its band, `up` metres above the eyes; and the radii of an oval head.
    What is made in this frame is pulled onto the real head by `fit`"""
    M, top, x0, x1, hy = crown_of(P)
    B.oval = (x1 - x0) / 2, hy
    B.K = Matrix.Translation(((x0 + x1) / 2, 0, float(B.eyes[:, 2].mean()) + up)) @ Matrix.Rotation(math.radians(tip), 4, "Y") @ Matrix.Rotation(math.radians(roll), 4, "X")
    return (B.K, *B.oval)


def fit(P, B, pieces, gap=.0035):
    """band as wide as this head with its hair at every angle, crown as high as this skull; then nothing of the head is left outside"""
    K, (rx, ry), n = B.K, B.oval, 72
    I = K.inverted()

    def reach(a, z):
        d = Vector((math.cos(a), math.sin(a), 0))
        h = B.tree.ray_cast(K @ (d * .22 + Vector((0, 0, z))), (K.to_3x3() @ -d).normalized())
        return .22 - h[3] if h[0] and h[3] < .19 else np.nan
    A = np.linspace(0, TAU, n, endpoint=False)
    R = np.nanmax(np.array([[reach(a, z) for a in A] for z in (0.0, .008, .016, .024)]), 0)
    base = np.array([1 / max(1e-6, 1) * PP.skull(a, rx, ry).length for a in A])
    dirs = np.array([math.atan2(PP.skull(a, rx, ry).y, PP.skull(a, rx, ry).x) for a in A]) % TAU
    R = np.interp(dirs, A, np.where(np.isnan(R), base, R), period=TAU)
    q = np.clip((R + gap) / base, .82, 1.22)
    for _ in range(3):                                         # cloth is stretched: it bridges hollows, it does not follow every lock
        q = np.maximum(q, (np.roll(q, 1) + np.roll(q, -1)) / 2)
    q = (np.roll(q, 1) + 2 * q + np.roll(q, -1)) / 4
    h = B.tree.ray_cast(K @ Vector((0, 0, .3)), (K.to_3x3() @ Vector((0, 0, -1))).normalized())
    top = .3 - h[3] if h[0] else .08
    zs = max((I @ v).z for p in pieces for v in p["V"])
    k = max(1.0, (top + .007 - .016) / max(zs - .016, .01))
    mid = K @ Vector((0, 0, -.02))
    for p in pieces:
        out = []
        for v in p["V"]:
            v = I @ v
            a = float(np.interp(math.atan2(v.y, v.x) % TAU, dirs, q, period=TAU))
            r = math.hypot(v.x, v.y)
            if r > rx:                                         # peak and wide tops keep their own reach beyond the band
                f = (rx * a + r - rx) / r
            else:
                f = a
            v = Vector((v.x * f, v.y * f, .016 + (v.z - .016) * k if v.z > .016 else v.z))
            v = K @ v
            d = v - mid
            L = d.length
            d /= L
            h = B.tree.ray_cast(mid + d * .4, -d)
            w = .4 - h[3] + (.0055 if p["sw"] == "emblem" else .003) if h[0] else 0
            out.append(mid + d * w if L < w < L + .03 else v)
        p["V"] = out
    print("STEP hat", P.name, "band", q.min().round(2), q.max().round(2), "height x", round(k, 2), flush=True)
    return pieces


def peak(rx, ry, long, drop, half=66, bend=.10, thick=.0035):
    """peak of a cap: starts at the band, curved down at the sides"""
    V, T, F = [], [], []
    n, m = 16, 5
    for layer, dz in ((0, 0.0), (1, -thick)):
        for i in range(m + 1):
            for k in range(n + 1):
                w = math.radians(-half + 2 * half * k / n)
                t = i / m
                e = PP.skull(w, rx, ry)
                d = long * math.cos(w * .68) ** 1.2 * t
                V.append(Vector((e.x + d, e.y * (1 - .06 * t), .006 - drop * d - bend * e.y * e.y / .08 * t + dz)))
                T.append((k / n * .2, t * .06))
        o = layer * (m + 1) * (n + 1)
        for i in range(m):
            for k in range(n):
                f = [o + i * (n + 1) + k, o + (i + 1) * (n + 1) + k, o + (i + 1) * (n + 1) + k + 1, o + i * (n + 1) + k + 1]
                F.append((f if not layer else f[::-1],) * 2)
    o = (m + 1) * (n + 1)
    for k in range(n):
        f = [m * (n + 1) + k, o + m * (n + 1) + k, o + m * (n + 1) + k + 1, m * (n + 1) + k + 1]
        F.append((f, f))
    return V, T, F


def cap(P, B):
    """field cap: soft crown that falls in a little, seam round the top, short peak"""
    g = IDS["cap"]
    K, rx, ry = seat(P, B)
    sw = P.spec.get("cap", "camo")

    def warp(p, i, w):
        k = max(0.0, min(1.0, p.z / .06))
        p.z += .006 * k * math.cos(w) - .004 * k * noise.noise(Vector((p.x * 22, p.y * 22, 1.5)))
        f = 1 + .022 * k * noise.noise(Vector((math.cos(w) * 2.2, math.sin(w) * 2.2, p.z * 30)))
        return Vector((p.x * f, p.y * f, p.z))
    prof = [(rx * .985, ry * .985, -.001), (rx + .001, ry + .001, 0), (rx + .001, ry + .001, .020), (rx * 1.012, ry * 1.012, .034), (rx * 1.005, ry * 1.005, .052), (rx * .97, ry * .97, .064), (rx * .90, ry * .90, .071), (rx * .62, ry * .62, .077), (rx * .3, ry * .3, .079), (.001, .001, .079)]
    r = [piece(metres(moved(PP.lathe(prof, 44, 1, 1, warp=warp, full=True), K)), sw, g, 1, .92, "head", 900)]
    r.append(piece(metres(moved(PP.tube([warp(PP.skull(w, rx * 1.004 + .001, ry * 1.004 + .001) + Vector((0, 0, .0215)), 0, w) for w in np.linspace(0, TAU, 41)], .0011, 4, 1, 1), K)), "olive", g, 0, .95, "head", 160))
    r.append(piece(metres(moved(peak(rx, ry, .058, .34, 60, .16), K)), sw, g, 1, .92, "head", 260))
    r.append(badge(K @ Matrix.Translation((rx + .003, 0, .041)), .032, g, "head"))
    return r


def beret(P, B):
    """felt: a narrow leather band on the head, the cloth lies close and falls over the right ear"""
    g = IDS["beret"]
    K, rx, ry = seat(P, B, .040, -7, -3)

    def warp(p, i, w):
        k = max(0.0, min(1.0, (p.z - .012) / .05))
        s = max(0.0, math.cos(w + math.pi * .56))              # right side, a little to the back
        r = min(1.0, math.hypot(p.x / rx, p.y / ry))
        p.y -= .016 * k * r
        p.z -= .050 * k * s ** 1.1 * r
        q = 1 + .20 * k * s ** 1.5 * r
        p.x, p.y = p.x * q, p.y * q
        return p + Vector((math.cos(w), math.sin(w), .6)) * .005 * k * noise.noise(p * 24)
    prof = [(rx * .985, ry * .985, -.001), (rx, ry, 0), (rx + .001, ry + .001, .014), (rx * 1.02, ry * 1.02, .026), (rx * 1.04, ry * 1.04, .040), (rx * 1.02, ry * 1.02, .054), (rx * .92, ry * .92, .067), (rx * .72, ry * .72, .076), (rx * .45, ry * .45, .080), (rx * .2, ry * .2, .081), (.001, .001, .081)]
    r = [piece(metres(moved(PP.lathe(prof, 48, 1, 1, warp=warp, full=True), K)), P.spec.get("beret", "olive"), g, 0, .97, "head", 1000)]
    r.append(piece(metres(moved(PP.lathe([(rx + .0012, ry + .0012, -.003), (rx + .0022, ry + .0022, .003), (rx + .0012, ry + .0012, .009)], 40, 1, 1, full=True), K)), "leather", g, 0, .7, "head", 200))
    r.append(badge(K @ Matrix.Translation(PP.skull(.45, rx + .007, ry + .007) + Vector((0, 0, .034))) @ Matrix.Rotation(.45, 4, "Z"), .030, g, "head"))
    return r


def badge(K, d, g, bone):
    """round enamel badge with the storm bird, looks along +X"""
    V, T, F = [], [], []
    n = 16
    for r, x in ((1.0, 0.0), (1.0, .0022), (.93, .0034), (0.0, .0040)):
        for k in range(n):
            a = TAU * k / n
            V.append(K @ Vector((x, r * d / 2 * math.cos(a), r * d / 2 * math.sin(a))))
            T.append((.5 + .47 * r * math.cos(a), .5 + .47 * r * math.sin(a)))
    for i in range(3):
        for k in range(n):
            q = [i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k]
            F.append((q, q))
    return piece((V, T, F), "emblem", g, 0, .35, bone, None, True)


def helmet(P, B):
    """light helmet with a cloth cover: guards and flight deck"""
    g = IDS["helmet"]
    M, top, x0, x1, hy = crown_of(P)
    cx, rx, ry = (x0 + x1) / 2 - .002, (x1 - x0) / 2 + .023, hy + .024
    K = M @ Matrix.Translation((cx, 0, top - .085)) @ Matrix.Rotation(math.radians(2), 4, "Y")

    def warp(p, i, w):
        k = max(0.0, 1 - p.z / .055) if p.z < .055 else 0.0
        ear, brow = math.sin(w) ** 2, max(0, math.cos(w))
        p.z += k * (-.020 * ear - .024 * max(0, -math.cos(w)) + .012 * brow)      # lower over ears and neck
        p.x += .010 * k * brow ** 3
        p += Vector((p.x, p.y, p.z)).normalized() * .0016 * noise.noise(p * 30)
        return p
    prof = [(rx * 1.045, ry * 1.045, -.012), (rx * 1.05, ry * 1.05, -.009), (rx * 1.02, ry * 1.02, .004), (rx * 1.0, ry * 1.0, .028), (rx * .975, ry * .975, .052), (rx * .90, ry * .90, .076), (rx * .75, ry * .75, .096), (rx * .52, ry * .52, .109), (rx * .26, ry * .26, .115), (.001, .001, .116)]
    inner = [(a * .955, b * .955, z - (.004 if i > 2 else 0)) for i, (a, b, z) in enumerate(prof[:6])]
    r = [piece(metres(moved(PP.lathe(prof, 40, 1, 1, warp=warp, full=True), K)), "camo", g, 1, .9, "head", 1000)]
    q = moved(PP.lathe([prof[0]] + inner, 32, 1, 1, warp=warp, full=True), K)
    r.append(piece(metres((q[0], q[1], [(f[::-1], t[::-1]) for f, t in q[2]])), "black", g, 0, .9, "head", 240))
    band = [warp(v, 0, w) for w in np.linspace(0, TAU, 49) for v in (PP.skull(w, rx * 1.005, ry * 1.005) + Vector((0, 0, .022)),)]
    r.append(piece(metres(moved(PP.tube(band, .0075, 6, 1, 1, .32), K)), "web", g, 0, .85, "head", 260))
    j = B.head + Vector((0, 0, 0))
    chin = Vector((B.eyes[:, 0].max() - .012, 0, B.eyes[:, 2].mean() - .112))
    for s in (1, -1):                                          # chin strap along the jaw
        a = Vector((cx + .012, s * (hy + .006), top - .118))
        pts = [a, Vector((cx + .020, s * (hy + .000), top - .150)), Vector((cx + .040, s * (hy - .016), top - .188)), chin + Vector((-.012, s * .026, -.006)), chin + Vector((-.002, 0, -.008))]
        o = []
        for p in pts[1:]:
            d = Vector((p.x - j.x, p.y, 0)).normalized()
            h = B.hit(p + d * .12, -d, .0035)
            o.append(h[0] if h and (h[0] - p).length < .04 else p)
        r.append(piece(metres(PP.tube([a] + o, .0065, 6, 1, 1, .28)), "web", g, 0, .85, "head", 90))
    return r


def chef(P, B):
    g = IDS["chef"]
    K, rx, ry = seat(P, B)

    def warp(p, i, w):
        if i >= 3:
            k = min(1, (i - 2) / 3)
            m = 1 + .045 * math.sin(11 * w) * k + .07 * noise.noise(Vector((math.cos(w) * 1.7, math.sin(w) * 1.7, i * .6))) * k
            p.x *= m
            p.y *= m
            p.x -= .018 * k
            p.z += .012 * k * math.sin(2 * w + .6)
        return p
    prof = [(rx * .98, ry * .98, 0), (rx, ry, .001), (rx * 1.0, ry * 1.0, .058), (rx * 1.16, ry * 1.18, .076), (rx * 1.34, ry * 1.38, .100), (rx * 1.30, ry * 1.34, .124), (rx * 1.0, ry * 1.02, .140), (rx * .55, ry * .55, .146), (.001, .001, .145)]
    return [piece(metres(moved(PP.lathe(prof, 48, 1, 1, warp=warp, full=True), K)), "white", g, 0, .92, "head", 1100)]


def sailor(P, B):
    """round white cap with a turned-up rim, a dark ribbon with two tails"""
    g = IDS["sailor"]
    K, rx, ry = seat(P, B, .050, -7, 3)
    prof = [(rx * .98, ry * .98, 0), (rx, ry, .001), (rx, ry, .028), (rx * 1.17, ry * 1.17, .037), (rx * 1.20, ry * 1.20, .044), (rx * 1.10, ry * 1.10, .053), (rx * .6, ry * .6, .058), (.001, .001, .058)]
    r = [piece(metres(moved(PP.lathe(prof, 40, 1, 1, full=True, warp=lambda p, i, w: p + Vector((0, 0, .004 * math.sin(3 * w) * (i > 2)))), K)), "white", g, 0, .9, "head", 700)]
    r.append(piece(metres(moved(PP.lathe([(rx + .001, ry + .001, .002), (rx + .0022, ry + .0022, .013), (rx + .001, ry + .001, .025)], 40, 1, 1, full=True), K)), "black", g, 0, .7, "head", 160))
    for s in (-1, 1):
        a = Vector((-rx - .002, .012 * s, .012))
        r.append(piece(metres(moved(PP.tube([a, a + Vector((-.012, .008 * s, -.035)), a + Vector((-.006, .016 * s, -.080)), a + Vector((-.012, .020 * s, -.118))], .010, 6, 1, 1, .12), K)), "black", g, 0, .7, "head", 60))
    r.append(badge(K @ Matrix.Translation((rx + .003, 0, .016)), .024, g, "head"))
    return r


def officer(P, B):
    """peaked cap: wide ochre top, dark band, gold cord, badge"""
    g = IDS["officer"]
    K, rx, ry = seat(P, B, .040, -4)

    def warp(p, i, w):
        k = min(1, max(0, (p.z - .036) / .03))
        p.z += .024 * k * max(0, math.cos(w)) ** 1.5 - .008 * k * max(0, -math.cos(w))
        return p
    prof = [(rx, ry, .036), (rx * 1.10, ry * 1.12, .052), (rx * 1.26, ry * 1.30, .070), (rx * 1.27, ry * 1.31, .074), (rx * 1.24, ry * 1.28, .077), (rx * .8, ry * .8, .080), (rx * .4, ry * .4, .081), (.001, .001, .081)]
    r = [piece(metres(moved(PP.lathe(prof, 48, 1, 1, warp=warp, full=True), K)), "ochre", g, 0, .9, "head", 700)]
    r.append(piece(metres(moved(PP.tube([warp(PP.skull(w, rx * 1.272, ry * 1.312) + Vector((0, 0, .073)), 3, w) for w in np.linspace(0, TAU, 49)], .0022, 5, 1, 1), K)), "black", g, 0, .7, "head", 200))
    r.append(piece(metres(moved(PP.lathe([(rx * .98, ry * .98, 0), (rx + .001, ry + .001, 0), (rx + .001, ry + .001, .037)], 40, 1, 1, full=True), K)), "black", g, 0, .85, "head", 160))
    r.append(piece(moved(peak(rx, ry, .052, .62, 66, .03), K), "lens", g, 0, .25, "head", 260, True))
    r.append(piece(metres(moved(PP.tube([PP.skull(w, rx + .004, ry + .004) + Vector((0, 0, .008)) for w in np.linspace(-1.25, 1.25, 21)], .0036, 6, 1, 1), K)), "gold", g, 0, .4, "head", 160))
    r.append(badge(K @ Matrix.Translation((rx + .008, 0, .044)) @ Matrix.Rotation(math.radians(-22), 4, "Y"), .042, g, "head"))
    return r


def headset(P, B):
    q = PP.headset(P)[0]
    return [piece(metres(q[:3]), "black", IDS["headset"], 0, .55, "head", 900)]


def eye_line(B):
    E = B.eyes
    f = E[:, 0].max()
    l = E[E[:, 1] > np.median(E[:, 1])] if False else E[E[:, 1] > E[:, 1].mean()]
    y = float(l[:, 1].min() + l[:, 1].max()) / 2 - float(E[:, 1].mean())
    return float(f), float(E[:, 1].mean()), y, float(E[:, 2].min() + E[:, 2].max()) / 2


def glasses(P, B, ids="glasses"):
    """sunglasses with drop-shaped lenses, thin frame, bows to the ears"""
    g = IDS[ids]
    f, my, ey, z = eye_line(B)
    x = f + .016
    r = []
    wrap = lambda y: x - 1.9 * max(0, abs(y - my) - .014) ** 2 * 3.2      # noqa: E731
    for s in (1, -1):
        c = my + s * (ey + .001)
        ring = []
        for a in np.linspace(0, TAU, 21)[:-1]:
            dy, dz = .0265 * math.cos(a), .0205 * math.sin(a)
            dy *= 1 - .10 * (math.sin(a) < 0) * -math.sin(a)
            dz -= .004 + .004 * math.cos(a) * -1 * (math.sin(a) < 0) * math.sin(a)
            y = c + s * dy
            ring.append(Vector((wrap(y), y, z + dz)))
        n = len(ring)
        mid = sum(ring, Vector()) / n + Vector((.0035, 0, 0))
        V = [mid] + [mid.lerp(q, .6) + Vector((.0012, 0, 0)) for q in ring] + ring
        T = [((v.y - c) / .06 * .9 + .5, (v.z - z) / .06 * .9 + .55) for v in V]
        F = []
        for k in range(n):
            j = (k + 1) % n
            a, b = [0, 1 + k, 1 + j], [1 + k, 1 + n + k, 1 + n + j, 1 + j]
            F += [((a, a)), ((b, b))] if s > 0 else [((a[::-1], a[::-1])), ((b[::-1], b[::-1]))]
        r.append(piece((V, T, F), "lens", g, 0, .10, "head", None, True))
        r.append(piece(metres(PP.tube(ring + ring[:1], .0011, 5, 1, 1)), "black", g, 0, .3, "head", 120))
        o = max(ring, key=lambda q: q.y * s) + Vector((0, 0, .008))
        ear = B.hit((B.head.x + .004, s * .3, z - .004), (0, -s, 0), .004)
        e = ear[0] if ear else Vector((B.head.x, s * .08, z))
        m = B.hit((o.x * .5 + e.x * .5, s * .3, z + .002), (0, -s, 0), .004)
        h = m[0] if m else (o + e) / 2
        h.y = s * max(abs(h.y), abs(o.y * .5 + e.y * .5))
        r.append(piece(metres(PP.tube([o, h, e, e + Vector((-.014, 0, -.012))], .0016, 5, 1, 1)), "black", g, 0, .4, "head", 60))
    r.append(piece(metres(PP.tube([Vector((wrap(my + q * ey * .42), my + q * ey * .42, z + .006 + .003 * (1 - q * q))) for q in (-1, -.5, 0, .5, 1)], .0012, 5, 1, 1)), "black", g, 0, .3, "head", 50))
    return r


def moustache(P, B):
    """bushy, in locks that start under the nose, sweep outwards and turn up a little"""
    g = IDS["moustache"]
    f, my, ey, z = eye_line(B)
    r = []
    rnd = np.random.default_rng(5)
    for s in (1, -1):
        for k in range(9):
            a, b = .001 + .0026 * k * .8, min(.040, .016 + .0034 * k + .010 * rnd.random())
            up = (k % 3 - 1) * .0030
            C, R = [], []
            for t in np.linspace(0, 1, 6):
                y = my + s * (a + (b - a) * t)
                q = abs(y - my) / .040
                zz = z - .0525 + up * (1 - .5 * t) - .0085 * math.sin(math.pi * min(1, q * .75)) * t ** .6 + .010 * max(0, q - .72) / .28 * t
                h = B.hit((f + .2, y, zz), (-1, 0, 0), 0)
                p = h[0] if h and h[0].x > f - .05 else Vector((f - .012, y, zz))
                C.append(p + Vector((.0004 + .0022 * math.sin(math.pi * min(1, t + .12)) * (1 - .6 * q), 0, 0)))
                R.append(.0021 * math.sin(math.pi * (.16 + .80 * t)) ** .7 + .0002)
            r.append(piece(metres(PP.tube(C, R, 5, 1, 1, .9)), "hair", g, 0, .95, "head", 60))
    return r


# ---------------------------------------------------------------- on the body

def body_frame(B):
    sh, hip, neck = B.j("upperarm01.L"), B.j("upperleg01.L"), B.j("neck01")
    return sh, hip, neck


def over_shoulder(B, y0, y1, gear, w=.045, off=.010, sw="web", z0=None, z1=None):
    """straps from the front of the chest over the shoulders to the back"""
    sh, hip, neck = body_frame(B)
    top = sh.z + .015
    z0, z1 = z0 or sh.z - .10, z1 or sh.z - .10
    r = []
    for s in (1, -1):
        pts, dirs = [], []
        for t in np.linspace(0, 1, 6):
            pts.append((.0, s * (y1 + (y0 - y1) * t), z0 + (top - .02 - z0) * t)), dirs.append((1, 0, .1 + .5 * t))
        for a in np.linspace(35, 145, 7):
            pts.append((sh.x, s * y0, top - .04)), dirs.append((math.cos(math.radians(a)), 0, math.sin(math.radians(a))))
        for t in np.linspace(1, 0, 6):
            pts.append((.0, s * (y1 + (y0 - y1) * t), z1 + (top - .02 - z1) * t)), dirs.append((-1, 0, .1 + .5 * t))
        r.append(B.strap(pts, dirs, w, off, sw, gear, thick=.006, far=[.24] * 6 + [.12] * 7 + [.24] * 6))      # near: otherwise wide hair catches the strap
    return r


def on(B, side, y, z, off, size, yaw=0.0):
    """frame of a pouch on chest or back: X away from the body"""
    h = B.hit((side * .8, y, z), (-side, 0, 0), off)
    p = h[0] if h else Vector((side * .13, y, z))
    n = Vector((side, h[1].y * .7 if h else 0, 0)).normalized()
    M = Matrix((n, Vector((0, 0, 1)).cross(n), Vector((0, 0, 1)))).transposed().to_4x4()
    M.translation = p + n * size[0] / 2
    return M @ Matrix.Rotation(math.radians(yaw), 4, "Z")


def pouch(M, size, g, sw="olive", flap=.42):
    """bag with a flap, a strap and a buckle"""
    x, y, z = size
    r = [piece(solid(size, .010, 2, M, 1.03, .004), sw, g, 0, .9, None, 150)]
    r.append(piece(solid((x * 1.10, y * 1.06, z * flap), .009, 2, M @ Matrix.Translation((.001, 0, z * (.5 - flap / 2) + .004)), .97), sw, g, 0, .92, None, 110))
    r.append(piece(solid((.004, .022, z * .62), .0015, 1, M @ Matrix.Translation((x * .55 + .003, 0, .0))), "web", g, 0, .85, None, 44))
    r.append(piece(solid((.006, .026, .017), .002, 1, M @ Matrix.Translation((x * .55 + .006, 0, -z * .10))), "black", g, 0, .5, None, 44))
    return r


def vest(P, B):
    """work vest of webbing: front and back panel, straps, pouches, radio"""
    g = IDS["vest"]
    sh, hip, neck = body_frame(B)
    zs = np.linspace(hip.z + .19, sh.z - .075, 9)
    w = sh.y * .80
    ys = np.linspace(-w, w, 13)
    side = P.spec.get("vest", "ochre")
    r = []
    for s in (1, -1):
        G = B.panel(ys, zs, s, .011, .010, .002)
        r.append(piece(grid(G, .012, [[Vector((s, 0, 0))] * len(ys)] * len(zs)), side, g, 0, .9))
        for z in (zs[1] + .01, zs[4], zs[7] - .012):           # webbing across
            pts = [(0, y, z) for y in np.linspace(-w * .97, w * .97, 9)]
            r.append(B.strap(pts, [(s, 0, 0)] * 9, .026, .024, "web", g, thick=.004))
    for z in (zs[1], zs[5]):                                   # round the sides
        for s in (1, -1):
            a = np.radians(np.linspace(38, 142, 9)) * s
            r.append(B.strap([(-.005, 0, z)] * 9, [(math.cos(q), math.sin(q), 0) for q in a], .040, .008, "web", g, thick=.005))
    r += over_shoulder(B, sh.y * .52, sh.y * .56, g, .055, .009, side)
    z = zs[2] + .035
    for y, sz in ((w * .58, (.040, .085, .125)), (0.0, (.036, .085, .115)), (-w * .60, (.040, .080, .125))):
        r += pouch(on(B, 1, y, z, .018, sz), sz, g)
    M = on(B, 1, w * .56, zs[7] - .035, .020, (.032, .055, .11))      # radio on the left shoulder
    r.append(piece(solid((.030, .050, .105), .007, 2, M), "black", g, 0, .55, None, 110))
    r.append(piece(metres(moved(PP.tube([(0, .014, .05), (0, .014, .10), (.002, .015, .17)], [.0055, .0045, .003], 7, 1, 1), M)), "black", g, 0, .6, None, 60))
    r.append(piece(metres(moved(PP.tube([(.012, -.010, .05), (.030, -.030, .035), (.034, -.055, -.02), (.020, -.075, -.075)], .0028, 5, 1, 1), M)), "black", g, 0, .6, None, 50))
    G = B.panel(np.linspace(-.066, .066, 5), np.linspace(zs[7] - .055, zs[7] + .012, 4), -1, .026, 0)
    r.append(piece(grid(G), "stencil", g, 0, .8, None, None, True))
    return r


def backpack(P, B):
    """rucksack with a rolled mat, side pockets and straps"""
    g = IDS["backpack"]
    sh, hip, neck = body_frame(B)
    z = sh.z - .20
    h = B.hit((-.8, 0, z), (1, 0, 0), .014)
    x = h[0].x if h else -.14
    K = Matrix.Translation((x - .085, 0, z)) @ Matrix.Rotation(math.pi, 4, "Z")
    r = [piece(solid((.165, .30, .40), .045, 3, K, .90, .016), "olive", g, 0, .92, "spine02", 420),
         piece(solid((.185, .29, .12), .040, 3, K @ Matrix.Translation((.004, 0, .165)), .94, .010), "olive", g, 0, .92, "spine02", 200),
         piece(solid((.060, .20, .17), .020, 2, K @ Matrix.Translation((.095, 0, -.085)), 1, .008), "ochre", g, 0, .92, "spine02", 160)]
    for s in (-1, 1):
        r.append(piece(solid((.10, .055, .20), .020, 2, K @ Matrix.Translation((0, s * .165, -.08)), 1, .006), "ochre", g, 0, .92, "spine02", 130))
        r.append(piece(solid((.004, .024, .26), .0015, 1, K @ Matrix.Translation((.097, s * .085, .08)) @ Matrix.Rotation(math.radians(-7), 4, "Y")), "web", g, 0, .85, "spine02", 40))
        r.append(piece(solid((.009, .030, .020), .002, 1, K @ Matrix.Translation((.104, s * .085, .02))), "metal", g, 0, .4, "spine02", 40))
    roll = PP.lathe([(.001, .001, -.19), (.052, .052, -.19), (.058, .058, -.18), (.058, .058, .18), (.052, .052, .19), (.001, .001, .19)], 16, 1, 1)
    r.append(piece(metres(moved(roll, K @ Matrix.Translation((.005, 0, .272)) @ Matrix.Rotation(math.pi / 2, 4, "X"))), "camo", g, 1, .95, "spine02", 200))
    r += over_shoulder(B, sh.y * .50, sh.y * .62, g, .050, .026, "web", sh.z - .27, sh.z - .09)
    return r


def scarf(P, B):
    """neckerchief in ochre, loosely tied, a corner over the chest"""
    g = IDS["scarf"]
    neck = B.j("neck01")
    r = []
    n, m = 32, 7
    G = []
    for i in range(m):
        t = i / (m - 1)
        row = []
        for k in range(n + 1):
            a = TAU * k / n
            d = Vector((math.cos(a), math.sin(a), 0))
            z = neck.z + .070 - .060 * t - .018 * max(0, math.cos(a)) + .010 * max(0, -math.cos(a))
            h = B.tree.ray_cast(Vector((neck.x + .012, 0, z)) + d * .30, -d)
            R = min(.30 - h[3], .115) if h[0] else .07
            R = max(R, .062)
            f = .010 + .013 * math.sin(math.pi * t) + .0045 * math.sin(t * 13 + 3 * math.sin(a * 2 + 1) + a) + .003 * noise.noise(Vector((a * 2, t * 4, 3)))
            row.append(Vector((neck.x + .012, 0, z)) + d * (R + f))
        G.append(row[::-1])
    r.append(piece(grid(G), "ochre", g, 0, .95, None, 420))
    top = neck.z + .004
    G = []
    for v in np.linspace(0, 1, 6):                             # the corner
        half = .062 * (1 - v) + .004
        row = []
        for u in np.linspace(-1, 1, 7):
            h = B.hit((.6, u * half, top - .125 * v), (-1, 0, 0), .016 + .007 * (1 - v) + .003 * math.sin(u * 5 + v * 3))
            row.append(h[0] if h else Vector((.1, u * half, top - .125 * v)))
        G.append(row)
    G = G[::-1]
    r.append(piece(grid(G, .003, [[Vector((1, 0, 0))] * 7] * 6), "ochre", g, 0, .95, None, 120))
    return r


def apron(P, B):
    """the cook's: bib, strings, a cloth in the string"""
    g = IDS["apron"]
    sh, hip, neck = body_frame(B)
    kn = B.j("lowerleg01.L").z
    top = sh.z - .11
    waist = hip.z + .13
    half = lambda z: .115 + .075 * min(1, max(0, (top - .03 - z) / .14)) if z > waist else .19 + .02 * (waist - z)      # noqa: E731
    zs = np.linspace(kn + .10, top, 18)
    ys = [(lambda z, u=u: u * half(z)) for u in np.linspace(-1, 1, 15)]
    G = B.panel(ys, zs, 1, .012, 0)
    for i, z in enumerate(zs):                                 # hangs free below the belt, in soft folds
        if z < waist:
            x = max(G[i][k].x for k in range(4, 11))
            for k, q in enumerate(G[i]):
                u = k / 14 * 2 - 1
                q.x = max(q.x, x - .055 * u * u) + .006 * math.sin(u * 8 + 1) * min(1, (waist - z) / .2)
    r = [piece(grid(G, .003, [[Vector((1, 0, 0))] * 15] * 18), "white", g, 0, .92, None, 420),
         piece(grid([[q - Vector((.003, 0, 0)) for q in row[::-1]] for row in G]), "white", g, 0, .92, None, 260)]      # seen from behind between the legs and beside the hips
    a = np.radians(np.linspace(55, 305, 21))
    tie = waist + .035
    r.append(B.strap([(-.005, 0, tie)] * 21, [(math.cos(q), math.sin(q), 0) for q in a], .026, .017, "white", g, thick=.004))
    for y, z, w, l, t in ((.034, .004, .026, .060, 14), (-.034, .004, .026, .060, -14), (.022, -.075, .022, .125, 80), (-.018, -.090, .022, .150, -84), (0, 0, .024, .024, 0)):      # the bow at the back
        M = on(B, -1, y, tie + z, .021, (.006, l, w)) @ Matrix.Rotation(math.radians(t), 4, "X")
        r.append(piece(solid((.006, l, w), .002, 1, M), "white", g, 0, .92, None, 24))
    pts = [(0, .10, top), (0, .092, top + .05), (0, .070, neck.z - .005), (0, .052, neck.z + .02), (0, .0, neck.z + .042), (0, -.052, neck.z + .02), (0, -.070, neck.z - .005), (0, -.092, top + .05), (0, -.10, top)]
    d = [(1, .1, .1), (1, .3, .3), (.4, .6, .9), (-.5, .8, .6), (-1, 0, .4), (-.5, -.8, .6), (.4, -.6, .9), (1, -.3, .3), (1, -.1, .1)]
    n = np.linspace(0, len(pts) - 1, 41)
    many = lambda L: [Vector(np.array([np.interp(t, range(len(L)), [q[i] for q in L]) for i in range(3)])) for t in n]      # noqa: E731
    r.append(B.strap(many(pts), many(d), .024, .013, "white", g, thick=.003))
    return r


def badge_(P, B):
    """pass on a clip at the chest pocket"""
    sh, hip, neck = body_frame(B)
    a, b = .035, .031
    M = on(B, 1, sh.y * .52, sh.z - .155, .004, (.003, 2 * a, 2 * b))
    face = ([M @ Vector((.0016, y, z)) for y, z in ((-a, -b), (a, -b), (a, b), (-a, b))], [(0, 0), (1, 0), (1, 1), (0, 1)], [((0, 1, 2, 3), (0, 1, 2, 3))])
    return [piece(solid((.002, 2 * a, 2 * b), .001, 1, M), "white", IDS["badge"], 0, .4, None, 44), piece(face, "pass", IDS["badge"], 0, .4, None, None, True), piece(solid((.006, .014, .012), .001, 1, M @ Matrix.Translation((.001, 0, b + .004))), "metal", IDS["badge"], 0, .35, None, 12)]


# ---------------------------------------------------------------- in the hands (own frame, moved by the bone "held")

def crate(P, B):
    x, y, z = .34, .48, .24
    t = .014
    b = [PP.box((0, 0, t / 2), (x, y, t))]
    for k in range(3):
        w = z / 3 - .010
        c = z * (k + .5) / 3
        b += [PP.box((sx * (x / 2 - t / 2), 0, c), (t, y, w)) for sx in (-1, 1)] + [PP.box((0, sy * (y / 2 - t / 2), c), (x - 2 * t, t, w)) for sy in (-1, 1)]
    b += [PP.box((sx * (x / 2 - .024), sy * (y / 2 - .024), z / 2), (.030, .030, z)) for sx in (-1, 1) for sy in (-1, 1)]
    b += [PP.box((sx * .085, 0, z + .005), (.150, y * .985, .012)) for sx in (-1, 1)]
    V, T, F = PP.join(*b)
    T = [((a - .5) / 3, (c - .5) / 3) for a, c in T]
    g = IDS["crate"]
    r = [piece((V, T, F), "wood", g, 0, .85, "held")]
    G = [[(x / 2 + .0012, y0, z0) for y0 in (-.08, .08)] for z0 in (.045, .205)]
    r.append(piece(grid(G), "stencil", g, 0, .85, "held", None, True))
    return r


def wrench(P, B):
    """combination spanner: X = along the handle"""
    g = IDS["wrench"]
    pts = [(-.055, 0, 0), (.0, 0, 0), (.10, 0, 0), (.165, 0, 0)]
    r = [piece(metres(PP.tube(pts, [.009, .0075, .0075, .010], 8, 1, 1, .5)), "metal", g, 0, .32, "held")]
    ring = [(-.070 + .0145 * math.cos(a), .0145 * math.sin(a), 0) for a in np.linspace(0, TAU, 13)]
    r.append(piece(metres(PP.tube(ring, .0055, 6, 1, 1)), "metal", g, 0, .32, "held"))
    jaw = [(.180 + .020 * math.cos(a), .020 * math.sin(a), 0) for a in np.linspace(.75, TAU - .75, 11)]
    r.append(piece(metres(PP.tube(jaw, .0075, 6, 1, 1)), "metal", g, 0, .32, "held"))
    return r


def cards(P, B):
    g = IDS["cards"]
    r = []
    for k in range(5):
        a = math.radians((k - 2) * 17)
        M = Matrix.Translation((-.0016 * k, 0, 0)) @ Matrix.Rotation(-a, 4, "X") @ Matrix.Translation((0, 0, .058))
        for s in (1, -1):                                      # back away from the player, faces towards him
            q = [M @ Vector((s * .0002, y, z)) for y, z in ((-.030, -.045), (.030, -.045), (.030, .045), (-.030, .045))]
            t = [(.02 + .02 * k + (0 if s > 0 else 0), 0)]
            u0 = 0.0 if s > 0 else .5
            T = [(u0 + .03, .04), (u0 + .47, .04), (u0 + .47, .96), (u0 + .03, .96)]
            i = [0, 1, 2, 3] if s > 0 else [3, 2, 1, 0]
            r.append(piece((q, T, [(i, i)]), "cards", g, 0, .5, "held", None, True))
    return r


def mug(P, B):
    """enamel mug; origin at the grip, upright"""
    g = IDS["mug"]
    K = Matrix.Translation((.005, .0, .0))
    a = PP.lathe([(.001, .001, -.043), (.036, .036, -.043), (.039, .039, -.040), (.040, .040, .042), (.0415, .0415, .044), (.038, .038, .043), (.037, .037, .026), (.001, .001, .026)], 20, 1, 1)
    r = [piece(metres(moved(a, K)), "enamel", g, 0, .25, "held", 240)]
    r.append(piece(metres(moved(PP.tube([(0, -.038, .026), (0, -.062, .022), (0, -.068, .0), (0, -.060, -.020), (0, -.039, -.026)], .0042, 6, 1, 1), K)), "enamel", g, 0, .25, "held", 60))
    return r


def ladle(P, B):
    g = IDS["ladle"]
    r = [piece(metres(PP.tube([(0, 0, -.10), (0, 0, .05), (0, 0, .30)], [.006, .005, .005], 7, 1, 1)), "wood", g, 0, .8, "held")]
    r.append(piece(metres(moved(PP.lathe([(.001, .001, .040), (.026, .026, .034), (.038, .038, .015), (.040, .040, .0), (.036, .036, .002), (.022, .022, .026), (.001, .001, .032)], 14, 1, 1), Matrix.Translation((.030, 0, .30)))), "metal", g, 0, .3, "held"))
    return r


def binoculars(P, B):
    """X = where they look, origin in the middle between the eyepieces"""
    g = IDS["binoculars"]
    r = []
    for s in (1, -1):
        q = PP.lathe([(.001, .001, -.045), (.014, .014, -.045), (.016, .016, -.030), (.017, .017, -.012), (.024, .024, .005), (.026, .026, .055), (.028, .028, .060), (.028, .028, .075), (.024, .024, .074), (.001, .001, .066)], 16, 1, 1)
        r.append(piece(metres(moved(q, Matrix.Translation((0, s * .034, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))), "black", g, 0, .6, "held", 260))
    r.append(piece(solid((.05, .030, .018), .005, 2, Matrix.Translation((.02, 0, .004))), "black", g, 0, .6, "held", 90))
    return r


def tray_(P, B):
    """of the canteen: tray, plate, mug, bread; its near edge at the hands. Number 25 is the last one a float can tell apart, and not from a cap: nobody has both"""
    g = IDS["tray"]
    T = Matrix.Translation
    r = [piece(solid((.30, .42, .010), .004, 1, T((.10, 0, 0))), "metal", g, 0, .4, "held", 44)]
    r += [piece(solid((.020, .42, .022), .004, 1, T((x, 0, .008))), "metal", g, 0, .4, "held", 12) for x in (-.045, .245)]
    r.append(piece(PP.tube([Vector((.11, .06, .006)), Vector((.11, .06, .022))], [.075, .105], 12, 1, 1, 1), "white", g, 0, .3, "held", 40))
    r.append(piece(PP.tube([Vector((.11, .06, .020)), Vector((.11, .06, .034)), Vector((.11, .06, .046))], [.085, .070, .002], 9, 1, 1, 1), "leather", g, 0, .6, "held", 36))
    r.append(piece(PP.tube([Vector((.15, -.12, .006)), Vector((.15, -.12, .090)), Vector((.15, -.12, .088)), Vector((.15, -.12, .070))], [.036, .038, .033, .002], 10, 1, 1, 1), "enamel", g, 0, .35, "held", 50))
    return r


def clipboard(P, B):
    g = IDS["clipboard"]
    G = [[(x, y, .0032) for y in (.100, -.100)] for x in (-.135, .135)]
    return [piece(solid((.31, .225, .005), .002, 1), "wood", g, 0, .7, "held"), piece(grid(G), "paper", g, 0, .8, "held", None, True), piece(solid((.030, .09, .014), .003, 1, Matrix.Translation((.140, 0, .006))), "metal", g, 0, .3, "held")]


def towel(P, B):
    """beach towel under a sunbather, its frame lies on the ground"""
    g = IDS["towel"]
    top = lambda x, y: .010 + .005 * math.sin(x * 9 + y * 4) * math.sin(y * 11)      # noqa: E731
    r = []
    for a, b, sw in ((-1.05, -.78, "ochre"), (-.78, .62, "white"), (.62, .86, "ochre")):
        xs, ys = np.linspace(a, b, 4 if sw == "ochre" else 9), np.linspace(-.42, .42, 7)
        G = [[(x, -y + .012 * math.sin(x * 7), top(x, y)) for y in ys] for x in xs]
        r.append(piece(grid(G, .012, [[Vector((0, 0, 1))] * 7] * len(xs)), sw, g, 0, .95, "held"))
    return r


def rod(P, B):
    """fishing rod along Z with a reel; the line is too thin to be drawn without flicker"""
    g = IDS["rod"]
    return [piece(metres(PP.tube([(0, 0, -.22), (0, 0, .34)], [.013, .012], 7, 1, 1)), "leather", g, 0, .7, "held"),
            piece(metres(PP.tube([(0, 0, .34), (0, 0, 1.0), (.02, 0, 1.7), (.07, 0, 2.3)], [.010, .009, .0075, .006], 6, 1, 1)), "wood", g, 0, .6, "held"),
            piece(metres(moved(PP.lathe([(.001, .001, -.03), (.032, .032, -.03), (.032, .032, -.022), (.018, .018, -.02), (.018, .018, .02), (.032, .032, .022), (.032, .032, .03), (.001, .001, .03)], 12, 1, 1), Matrix.Translation((-.05, 0, .16)) @ Matrix.Rotation(math.pi / 2, 4, "X"))), "metal", g, 0, .35, "held")]


def fork(P, B):
    """X = from the hand to the tines (0.13 m), Z = up when it lies on a plate"""
    g = IDS["fork"]
    r = [piece(metres(PP.tube([(-.060, 0, 0), (-.02, 0, .001), (.05, 0, .003), (.085, 0, 0)], [.0056, .0054, .0034, .0036], 6, 1, 1, 1.6)), "metal", g, 0, .3, "held")]
    r.append(piece(solid((.018, .021, .0022), .001, 1, Matrix.Translation((.093, 0, 0))), "metal", g, 0, .3, "held"))
    for y in (-.0085, -.0028, .0028, .0085):
        r.append(piece(metres(PP.tube([(.100, y, 0), (.115, y, .001), (.130, y, .004)], [.0015, .0014, .0007], 4, 1, 1)), "metal", g, 0, .3, "held"))
    return r


MAKE = {"tray": tray_, "towel": towel, "rod": rod, "cap": cap, "beret": beret, "helmet": helmet, "chef": chef, "sailor": sailor, "officer": officer, "headset": headset, "glasses": glasses, "vest": vest, "backpack": backpack, "scarf": scarf, "fork": fork, "crate": crate, "wrench": wrench,
        "cards": cards, "mug": mug, "ladle": ladle, "binoculars": binoculars, "clipboard": clipboard, "apron": apron, "moustache": moustache, "badge": badge_}


def place(p, seed):
    """texture points into the piece's part of the picture, every island somewhere else, never over the edge"""
    x, y, s, m = SW[p["sw"]]
    T = np.array(p["T"], float)
    e = .02 if s > 1 else .04
    if p["fit"]:
        lo, hi = (np.zeros(2), np.ones(2)) if np.ptp(T, 0).max() > .5 else (T.min(0), T.max(0))
        T = (T - lo) / np.maximum(hi - lo, 1e-6)
    else:
        T = T / m
        size = np.ptp(T, 0)
        if size[0] > size[1] * 1.5 and size[0] > 1 - 2 * e and size[1] < 1 - 2 * e and size[1] * 1 < size[0]:
            pass
        k = min(1.0, (1 - 2 * e) / max(size[0], 1e-6)), min(1.0, (1 - 2 * e) / max(size[1], 1e-6))
        T = (T - T.min(0)) * k
        g = np.random.default_rng(seed)
        T = T + g.random(2) * np.maximum(1 - 2 * e - np.ptp(T, 0), 0)
        T = T + e
        T = np.clip(T, e, 1 - e)
    return np.stack([(T[:, 0] * s + x) / 8, 1 - (y + s * (1 - T[:, 1])) / 8], 1)      # the picture counts from the top


def build(P):
    """objects of all pieces of this figure"""
    import bpy
    B = Fitter(P)
    import fort_people_detail as FD
    obs = []
    mat = bpy.data.materials.get("Gear") or bpy.data.materials.new("Gear")
    from mathutils import geometry      # noqa: F401
    for name in ["always", *P.spec["gear"]]:
        made = (FD.boots(P, B) if not P.spec.get("shoes_white") else []) + FD.patches(P, B) if name == "always" else MAKE[name](P, B)
        if name in ("cap", "beret", "chef", "sailor", "officer"):
            made = fit(P, B, made)
        for i, p in enumerate(made):
            me = bpy.data.meshes.new(f"{P.name}_{name}{i}")
            me.from_pydata([tuple(v) for v in p["V"]], [], [f for f, _ in p["F"]])
            T = place(p, len(obs) * 7 + 1)
            uv = me.uv_layers.new(name="Atlas")
            uv.data.foreach_set("uv", np.array([T[j] for _, t in p["F"] for j in t], np.float32).ravel())
            c = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
            c.data.foreach_set("color", np.tile(np.array((p["tint"] == 1, p["tint"] == 2, 1.0, p["rough"]), np.float32), len(me.loops)))
            me.materials.append(mat)
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            me.validate()
            ob = bpy.data.objects.new(me.name, me)
            bpy.context.collection.objects.link(ob)
            ob["gear"], ob["bone"], ob["want"] = p["gear"], p["bone"] or "", p["tris"] or 0
            obs.append(ob)
    return obs
