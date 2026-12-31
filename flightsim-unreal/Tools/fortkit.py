"""Mesh builder of the military island: kitmesh.K with three more materials and light worked out in advance (Blender; used by build_fort_buildings.py).

  M_Kit, M_KitGlass   outside, as in the village
  M_FortIn            rooms: not lit by the engine. The light of the lamps is in the vertices (bake()), with shadows and one bounce: the same on Niedrig with
                      DirectX 11 as on Kino, and it costs nothing.  UV3 = light red, green; UV4 = light blue, share of the open sky (fades at night)
  M_FortPrint(In)     signs, screens, posters (Tools/make_fort_prints.py), outside / in rooms
  M_FortMesh          wire mesh, barbed wire tape and camouflage nets (UV1.x = kind); full of holes
  M_FortYard          trodden earth, gravel, chalk lines: flat, with a ragged edge (UVLightA = how much, kind 0 gravel 1 chalk 2 bare earth)
  M_FortPaving        concrete of the airfield
  M_FortEarth         heaped earth and grass (ground textures of the island by world position)
Set k.inside = True for faces that belong to a room.
"""
import json
import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import kitmesh
from fort_buildings_places import ROOM_THINGS
from fort_surfaces import ROOM, SIZE, SLICE
from kitmesh import FAR, GLASS, St  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
PRINTS = json.load(open(os.path.join(HERE, "out", "fort", "prints.json")))
for _n, _i in SLICE.items():
    kitmesh.INDEX[_n], kitmesh.TILE[_n] = _i, SIZE.get(_n) or kitmesh.TILE[_n[2:]]
SLOTS = ("M_Kit", "M_KitGlass", "M_FortIn", "M_FortPrint", "M_FortPrintIn", "M_FortMesh", "M_FortEarth", "M_FortYard", "M_FortPaving", "M_FortPool", "M_FortSkin")
MESH = {"wire": 0, "tape": 1, "net": 2}


class Glow(St):
    """a lamp or a screen: shines by itself. light: 1 = as bright as something white in the sun"""
    def __init__(self, col=(1.0, 0.92, 0.78), light=2.5):
        super().__init__("smooth", col, dirt=False)
        self.light = light

    def but(self, **k):
        s = Glow(self.col, self.light)
        s.__dict__.update(k)
        return s


EARTH = St("smooth", (0.3, 0.3, 0.2), dirt=False)
EARTH.earth = True


def L_(v, n):
    return tuple(v[i] for i in range(n))


class FK(kitmesh.K):
    tufts = None                     # places for grass on heaped earth: x, y, z, random number, normal of the bank
    bags = None                      # walls of scanned sandbags: x, y, z, direction, length, height
    grid = 1.1                       # metres between the points that hold light
    most = 200                       # collision shapes

    def __init__(self, name, lod=0, seed=1):
        super().__init__(name, lod, seed)
        self.uv += [self.bm.loops.layers.uv.new(n) for n in ("UVLightA", "UVLightB")]
        self.inside, self.lamps, self.sky = False, [], (0.30, 0.38, 0.50)
        self.ambient = 0.012
        self.closed = False              # no sky to be seen from inside
        self.glow = {}
        self.ghosts = [(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z + 0.012, z + h) for _, x, y, z, _, _, w, d, h in ROOM_THINGS.get(name, ())]

    def solids(self, most=48):
        return super().solids(self.most)

    def poly(self, vs, st, uv=None, smooth=False, ao=None, grain=None, fall=None):
        if self.inside and st != GLASS and len(vs) == 4 and self.grid and not isinstance(st, Glow):
            v = [Vector(p) for p in vs]
            a, b = max((v[1] - v[0]).length, (v[2] - v[3]).length), max((v[3] - v[0]).length, (v[2] - v[1]).length)
            n, m = max(1, math.ceil(a / self.grid - 0.2)), max(1, math.ceil(b / self.grid - 0.2))
            if n * m > 1:
                q = lambda A, s, t: (A[0] * (1 - s) + A[1] * s) * (1 - t) + (A[3] * (1 - s) + A[2] * s) * t      # noqa: E731
                w = [Vector(p) for p in uv] if uv is not None else None
                for i in range(n):
                    for j in range(m):
                        c = ((i / n, j / m), ((i + 1) / n, j / m), ((i + 1) / n, (j + 1) / m), (i / n, (j + 1) / m))
                        self._one([q(v, *p) for p in c], st, [tuple(q(w, *p)) for p in c] if w else None, smooth, ao, grain, None)
                return None
        return self._one(vs, st, uv, smooth, ao, grain, fall)

    def pipe(self, pts, r, st, n=6):
        """one tube through all points: the pieces meet in a mitre, both ends are closed"""
        P = [Vector(p) for p in pts]
        P = [p for i, p in enumerate(P) if i == 0 or (p - P[i - 1]).length > 1e-4]
        if len(P) < 3 or self.lod:
            return super().pipe(pts, r, st, n)
        D = [(b - a).normalized() for a, b in zip(P[:-1], P[1:])]
        u = D[0].cross(Vector((0.31, 0.17, 0.93))).normalized()
        R = []
        for i, p in enumerate(P):
            a, b = D[max(0, i - 1)], D[min(len(D) - 1, i)]
            m = (a + b).normalized() if (a + b).length > 0.2 else a
            v = a.cross(u).normalized()
            ring = []
            for j in range(n):
                q = (u * math.cos(2 * math.pi * j / n) + v * math.sin(2 * math.pi * j / n)) * r
                ring.append(p + q - a * max(-3 * r, min(3 * r, q.dot(m) / max(0.3, a.dot(m)))))      # slid along the first piece into the plane of the mitre
            R.append(ring)
            u = (u - b * u.dot(b)).normalized() if abs(u.dot(b)) < 0.98 else b.cross(Vector((0.31, 0.17, 0.93))).normalized()
        for A, B in zip(R[:-1], R[1:]):
            for j in range(n):
                q = (j + 1) % n
                self.poly([A[j], A[q], B[q], B[j]], st, smooth=True)
        self.poly(R[0][::-1], st)
        self.poly(R[-1], st)

    def bedding(self, x0, x1, y0, y1, z, st, amp=0.02, drop=0.0, seed=0, n=10, m=6, puff=0.0, stripe=None):
        """cloth that lies on something: folds of height amp, hangs down by drop over the long sides, puff: thicker in the middle (pillow)"""
        a_, b_ = seed * 1.7, seed * 0.9
        def P(i, j):
            s, t = i / n, j / m
            x, y = x0 + (x1 - x0) * s, y0 + (y1 - y0) * t
            e = min(1.0, 5 * s, 5 * (1 - s)) * min(1.0, 5 * t, 5 * (1 - t))
            f = math.sin(9 * s + 5 * t + a_) * 0.45 + math.sin(4 * s - 11 * t + b_) * 0.35 + abs(math.sin(7 * s + 3.0 * math.sin(4 * t + a_) + b_)) * 0.7
            return Vector((x + 0.012 * math.sin(8 * t + a_), y, z + amp * f * (0.35 + 0.65 * e) + puff * (e ** 0.5)))
        g, self.grid = self.grid, 0
        for i in range(n):
            for j in range(m):
                self.poly([P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)], stripe if stripe and i in (1, n - 2) else st, smooth=True)
            for j, o in ((0, -1), (m, 1)) if drop else ():
                w = lambda i_, h: P(i_, j) + Vector((0, o * (0.012 + 0.012 * math.sin(i_ * 1.9 + a_) * h), -(drop * (1 + 0.16 * math.sin(i_ * 0.8 + b_)) * h)))      # noqa: E731
                for h0, h1 in ((0.0, 0.5), (0.5, 1.0)):
                    q = [w(i, h1), w(i + 1, h1), w(i + 1, h0), w(i, h0)]
                    self.poly(q if o < 0 else q[::-1], stripe if stripe and i in (1, n - 2) else st, smooth=True)
        for i, o in ((0, -1), (n, 1)):
            for j in range(m):
                q = [P(i, j), P(i, j + 1), P(i, j + 1) - Vector((0, 0, 0.05 + amp)), P(i, j) - Vector((0, 0, 0.05 + amp))]
                self.poly(q if o < 0 else q[::-1], st, smooth=True)
        self.grid = g

    def _one(self, vs, st, uv, smooth, ao, grain, fall):
        if self.tufts is not None and getattr(st, "earth", False) and self.lod == 0:
            w = [self.m @ Vector(v) for v in vs]
            for i in range(1, len(w) - 1):
                n_ = (w[i] - w[0]).cross(w[i + 1] - w[0])
                if n_.length < 1e-6 or n_.normalized().z < 0.3:
                    continue
                r, area = random.Random(len(self.tufts) * 7 + round(w[i].x * 100)), n_.length / 2
                for _ in range(int(area * 0.55 + r.random())):
                    a, b = r.random(), r.random()
                    a, b = (1 - a, 1 - b) if a + b > 1 else (a, b)
                    p = w[0] + (w[i] - w[0]) * a + (w[i + 1] - w[0]) * b
                    for t in ((w[1], w[2], w[3]), (w[3], w[0], w[1])) if len(w) == 4 else ():          # a bent face may be split along the other diagonal: the lower surface counts, else the tuft hangs
                        e, g = t[1] - t[0], t[2] - t[0]
                        d = e.x * g.y - e.y * g.x
                        if abs(d) > 1e-6:
                            q = p - t[0]
                            u, v = (q.x * g.y - q.y * g.x) / d, (e.x * q.y - e.y * q.x) / d
                            if u > -1e-3 and v > -1e-3 and u + v < 1.001:
                                p.z = min(p.z, t[0].z + u * e.z + v * g.z)
                    self.tufts.append([round(v, 2) for v in (*p, r.random(), *n_.normalized())])
        if not self.inside and st != GLASS and st.sl == "concrete" and self.lod < 2 and not isinstance(st, Glow) and not getattr(st, "earth", False):      # cast concrete of the rooms in the open too
            w = [self.m @ Vector(v) for v in vs[:3]]
            new = "f_floor" if abs((w[1] - w[0]).cross(w[2] - w[0]).normalized().z) > 0.6 else "f_conc"
            uv = [(u * kitmesh.TILE["concrete"] / kitmesh.TILE[new], v * kitmesh.TILE["concrete"] / kitmesh.TILE[new]) for u, v in uv] if uv is not None else None
            st = st.but(sl=new, col=tuple(min(1.0, v * 1.12) for v in st.col))
        if not self.inside and st != GLASS and st.sl == "plaster" and self.lod < 2 and not isinstance(st, Glow):      # the scanned render of the rooms
            f_ = kitmesh.TILE["plaster"] / kitmesh.TILE["f_wall"]
            uv = [(u * f_, v * f_) for u, v in uv] if uv is not None else None
            st = st.but(sl="f_wall", col=tuple(min(1.0, v * 1.1) for v in st.col))
        if self.inside and st != GLASS and not isinstance(st, Glow) and st.sl not in SLICE:
            w = [self.m @ Vector(v) for v in vs[:3]]
            flat = abs((w[1] - w[0]).cross(w[2] - w[0]).normalized().z) > 0.6
            new = ("f_floor" if flat else "f_conc") if st.sl == "concrete" else ROOM[st.sl]
            if uv is not None:
                f_ = kitmesh.TILE[st.sl] / kitmesh.TILE[new]
                uv = [(u * f_, v * f_) for u, v in uv]
            st = st.but(sl=new)
        f = super().poly(vs, st, uv, smooth, ao, grain, fall)
        if f is None:
            return None
        if getattr(st, "earth", False):
            f.material_index = 6
        elif st != GLASS and self.inside:
            f.material_index = 2
        elif isinstance(st, Glow):
            f.material_index = 2
        elif st != GLASS and st.sl in SLICE:
            f.material_index = 10                         # the same surfaces in the open
        if isinstance(st, Glow):
            for i, l in enumerate(f.loops):
                l[self.uv[3]].uv = (st.light, st.light)
                l[self.uv[4]].uv = (st.light, 0)
                l[self.uv[2]].uv = (FAR, 7.0)                 # 7 = shines by itself: bake() leaves it alone
        return f

    def box(self, x0, x1, y0, y1, z0, z1, st, top=True, bottom=False, ao=None, skip=""):
        """in rooms everything is seen at arm's length: rounded edges, a little lighter where hands and boots have worn the paint"""
        by = sorted((x1 - x0, y1 - y0, z1 - z0))
        if not self.inside or self.lod or skip or not top or isinstance(st, Glow) or st.sl not in ("smooth", "wood", "cloth", "f_bare", "f_steel", "f_plank", "f_cotton") or by[0] < 0.035 or by[2] > 9 or by[2] < 0.2:
            return super().box(x0, x1, y0, y1, z0, z1, st, top, bottom, ao, skip)
        if (by[1] > 0.55 and by[2] > 0.7) or (z1 - z0 > 1.4 and min(x1 - x0, y1 - y0) > 0.07) or (by[2] > 3.0 and by[1] > 0.12):
            self.block(x0, x1, y0, y1, z0, z1)
        size, old, g = (x1 - x0, y1 - y0, z1 - z0), self.uo, None
        if st.sl in ("wood", "f_plank"):
            i_ = max(range(3), key=lambda i: size[i])
            g = tuple(1.0 if i == i_ else 0.0 for i in range(3))
            self.uo = (self.rnd.random(), self.rnd.random())
        e = min(0.07, by[0] * 0.30) if st.sl in ("cloth", "f_cotton") else min(0.022, by[0] * 0.2)
        worn = st.but(col=tuple(min(1.0, v * 1.35 + 0.015) for v in st.col)) if st.sl in ("smooth", "f_steel", "f_bare") else st

        def ring(m, z):
            a, b = m, m + e
            return [(x0 + a, y0 + b, z), (x0 + b, y0 + a, z), (x1 - b, y0 + a, z), (x1 - a, y0 + b, z), (x1 - a, y1 - b, z), (x1 - b, y1 - a, z), (x0 + b, y1 - a, z), (x0 + a, y1 - b, z)]
        R = ([ring(e, z0), ring(0, z0 + e)] if bottom else [ring(0, z0)]) + [ring(0, z1 - e), ring(e, z1)]
        soft = st.sl == "cloth"
        for n, (A, B) in enumerate(zip(R[:-1], R[1:])):
            for i in range(8):
                j = (i + 1) % 8
                self.poly([A[i], A[j], B[j], B[i]], worn if i % 2 == 0 or n == len(R) - 2 else st, smooth=soft, ao=ao, grain=g)
        self.poly(R[-1], st, ao=ao, grain=g)
        if bottom:
            self.poly(R[0][::-1], st, ao=ao, grain=g)
        self.uo = old

    # ---- prints
    def print_(self, name, c, right, up, w=None, h=None, light=0.0, tilt=None):
        """picture `name` with its middle at c; right, up = directions; w or h in metres; light > 0: a screen"""
        u0, v0, u1, v1, asp = PRINTS[name]
        w = w or h * asp
        h = h or w / asp
        c, r, u = Vector(c), Vector(right).normalized() * w / 2, Vector(up).normalized() * h / 2
        P = [c - r - u, c + r - u, c + r + u, c - r + u]
        T = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        n, m = (max(1, math.ceil(w / self.grid)), max(1, math.ceil(h / self.grid))) if self.inside and not light else (1, 1)
        for i in range(n):
            for j in range(m):
                q = lambda A, s, t: tuple((A[0][k] * (1 - s) + A[1][k] * s) * (1 - t) + (A[3][k] * (1 - s) + A[2][k] * s) * t for k in range(len(A[0])))      # noqa: E731
                k_ = ((i / n, j / m), ((i + 1) / n, j / m), ((i + 1) / n, (j + 1) / m), (i / n, (j + 1) / m))
                f = kitmesh.K.poly(self, [q(P, *s) for s in k_], St("smooth", dirt=False), [q(T, *s) for s in k_], ao=1.0)
                if f is None:
                    continue
                f.material_index = 4 if self.inside or light else 3
                for l in f.loops:
                    if light:
                        l[self.uv[3]].uv, l[self.uv[4]].uv, l[self.uv[2]].uv = (light, light), (light, 0), (FAR, 7.0)

    def plate(self, name, c, right, up, w=None, h=None, th=0.03, back=St("smooth", (0.12, 0.12, 0.11), dirt=False)):
        """a print on a sheet of metal"""
        asp = PRINTS[name][4]
        w = w or h * asp
        h = h or w / asp
        c, r, u = Vector(c), Vector(right).normalized(), Vector(up).normalized()
        n = r.cross(u)
        A = [c + r * s * w / 2 + u * t * h / 2 for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        B = [p - n * th for p in A]
        g, self.grid = self.grid, 0
        for i in range(4):
            j = (i + 1) % 4
            self.poly([B[i], B[j], A[j], A[i]], back)
        self.poly(B[::-1], back)
        self.grid = g
        self.print_(name, c + n * 0.004, r, u, w, h)

    # ---- full of holes
    def web(self, vs, kind, size=None, both=True):
        """wire mesh, camouflage net: a flat face; texture position in metres"""
        v = [Vector(p) for p in vs]
        r = (v[1] - v[0]).normalized()
        n = (v[1] - v[0]).cross(v[-1] - v[0]).normalized()
        u = n.cross(r)
        uv = [((p - v[0]).dot(r), (p - v[0]).dot(u)) for p in v]
        f = kitmesh.K.poly(self, vs, St("smooth", dirt=False), uv, ao=1.0)
        if f:
            f.material_index = 5
            for l in f.loops:
                l[self.uv[1]].uv = (MESH[kind], 0)

    def yard(self, vs, a, kind=0, z=0.02):
        """flat piece of ground; a: how much of it is there, for each corner (0 at a ragged edge)"""
        zs = z if isinstance(z, (list, tuple)) else [z] * len(vs)
        f = kitmesh.K.poly(self, [(x, y, h) for (x, y), h in zip(vs, zs)], St("smooth", dirt=False), [(x, y) for x, y in vs], ao=1.0)
        if f:
            f.material_index = 7
            for l, v in zip(f.loops, a):
                l[self.uv[3]].uv = (v, kind)

    def strip(self, pts, w, kind=0, z=0.02, soft=0.8, end=True):
        """path along pts, w wide, with soft edges"""
        P = [Vector(p) for p in pts]
        D = [(b - a).normalized() for a, b in zip(P[:-1], P[1:])]
        N = []
        for i in range(len(P)):
            d = (D[max(0, i - 1)] + D[min(len(D) - 1, i)]).normalized()
            n = Vector((-d.y, d.x))
            N.append(n / max(0.5, n.dot(Vector((-D[min(len(D) - 1, i)].y, D[min(len(D) - 1, i)].x)))))
        q = [(-w / 2 - soft, 0.0), (-w / 2 + soft, 1.0), (w / 2 - soft, 1.0), (w / 2 + soft, 0.0)]
        for i in range(len(P) - 1):
            for (s0, a0), (s1, a1) in zip(q[:-1], q[1:]):
                self.yard([P[i] + N[i] * s0, P[i + 1] + N[i + 1] * s0, P[i + 1] + N[i + 1] * s1, P[i] + N[i] * s1], (a0, a0, a1, a1), kind, z)

    # ---- furniture
    def workbench(self, x, y, z, L, D=0.8, H=0.90, yaw=0.0, col=(0.10, 0.14, 0.085), seed=0):
        """steel bench along y, front to +x: four legs, two blocks of drawers, a shelf below, thick planks, a vice"""
        self.push(x, y, z, yaw)
        G, W, M, K_ = St("f_steel", col, dirt=False), St("wood", (0.80, 0.62, 0.42), dirt=False), St("f_bare", (0.50, 0.51, 0.50), dirt=False), St("smooth", (0.06, 0.06, 0.06), dirt=False)
        self.block(-D / 2, D / 2, -L / 2, L / 2, 0, H)
        self.quiet += 1
        for sx in (-1, 1):
            for sy in (-1, 1):
                a, b = sx * (D / 2 - 0.06), sy * (L / 2 - 0.08)
                self.box(a - 0.035, a + 0.035, b - 0.035, b + 0.035, 0, H - 0.07, G)
        for i in range(4):
            v = -D / 2 + (i + 0.5) * D / 4
            self.box(v - D / 8 + 0.004, v + D / 8 - 0.004, -L / 2, L / 2, H - 0.07, H, W, bottom=True)
        self.box(-D / 2 + 0.05, D / 2 - 0.05, -L / 2 + 0.1, L / 2 - 0.1, 0.18, 0.21, G, bottom=True)
        for s in (-1, 1) if L > 2.5 else (1,):
            c = s * (L / 2 - 0.42)
            self.box(-D / 2 + 0.08, D / 2 - 0.05, c - 0.27, c + 0.27, 0.24, H - 0.07, G, bottom=True)
            for j, (h0, h1) in enumerate(((0.26, 0.45), (0.46, 0.63), (0.64, 0.81))):
                h1 = min(h1, H - 0.085)
                self.box(D / 2 - 0.05, D / 2 - 0.03, c - 0.255, c + 0.255, h0, h1, G.but(col=tuple(v * 1.18 for v in col)), bottom=True)
                self.pipe([(D / 2 - 0.03, c - 0.09, h1 - 0.06), (D / 2 - 0.005, c - 0.08, h1 - 0.06), (D / 2 - 0.005, c + 0.08, h1 - 0.06), (D / 2 - 0.03, c + 0.09, h1 - 0.06)], 0.007, M, 5)
        r = random.Random(seed + 3)
        for i in range(int(L / 0.6)):                                  # boxes and cans on the lower shelf
            c, w = -L / 2 + 0.35 + i * 0.6, r.uniform(0.12, 0.2)
            if abs(abs(c) - (L / 2 - 0.42)) < 0.45:
                continue
            if r.random() < 0.5:
                self.box(-0.2, 0.12, c - w, c + w, 0.21, 0.21 + r.uniform(0.14, 0.32), r.choice((G, W, M, St("f_steel", (0.34, 0.06, 0.04), dirt=False))), bottom=True)
            else:
                self.cyl((r.uniform(-0.1, 0.1), c, 0.21), 0.11, 0.11, r.uniform(0.18, 0.28), r.choice((M, St("f_steel", (0.45, 0.28, 0.04), dirt=False))), 12)
        v = L / 2 - 1.05                                                # vice
        self.box(D / 2 - 0.20, D / 2 + 0.02, v - 0.07, v + 0.07, H, H + 0.05, K_)
        self.box(D / 2 - 0.12, D / 2 - 0.07, v - 0.09, v + 0.09, H + 0.05, H + 0.16, G)
        self.box(D / 2 - 0.02, D / 2 + 0.03, v - 0.09, v + 0.09, H + 0.05, H + 0.16, G, bottom=True)
        self.pipe([(D / 2 - 0.12, v, H + 0.08), (D / 2 + 0.14, v, H + 0.08)], 0.014, M, 8)
        self.pipe([(D / 2 + 0.13, v - 0.10, H + 0.03), (D / 2 + 0.13, v + 0.10, H + 0.13)], 0.007, M, 6)
        self.quiet -= 1
        self.pop()

    def bottle(self, x, y, z, h, col, label=None):
        """glass bottle: shoulders, neck, cork, paper label"""
        G = St("f_vinyl", col, dirt=False)
        self.lathe((x, y, z), [(0.034, 0), (0.040, 0.006), (0.040, h * 0.56), (0.030, h * 0.68), (0.0145, h * 0.78), (0.0135, h * 0.95), (0.017, h * 0.955), (0.017, h), (0, h)], G, 12)
        self.lathe((x, y, z + h * 0.16), [(0.0412, 0), (0.0412, h * 0.28)], label or St("cloth", (0.62, 0.57, 0.42), dirt=False), 12)
        self.cyl((x, y, z + h), 0.011, 0.012, 0.018, St("wood", (0.6, 0.42, 0.25), dirt=False), 8)

    # ---- light
    def lamp(self, p, power=1.0, col=(1.0, 0.90, 0.74), r=0.15, shade=0.0, aim=None):
        """power: light on a surface 1 m away, 1 = the sun; shade: 1 = under a shade that lets nothing out to the side and upwards; aim: direction of a spotlight"""
        self.lamps.append((self.m @ Vector(p), power, Vector(col), r, shade, (self.m.to_3x3() @ Vector(aim)).normalized() if aim else None))

    def tube(self, x, y, z, along="x", L=1.5, power=1.6, col=(1.0, 0.95, 0.84), box=True, n=2):
        """neon tube below a ceiling at z"""
        s, self.inside = self.inside, True
        self.quiet += 1
        a, b = (L / 2, 0.09) if along == "x" else (0.09, L / 2)
        w_, d_ = St("f_bare", (0.62, 0.62, 0.58), dirt=False), St("smooth", (0.10, 0.10, 0.10), dirt=False)
        T = (lambda u, v, h: (x + u, y + v, z + h)) if along == "x" else (lambda u, v, h: (x - v, y + u, z + h))
        sec = lambda u: [T(u, v, h) for v, h in ((-0.17, -0.095), (-0.165, -0.085), (-0.06, -0.035), (-0.05, 0.03), (0.05, 0.03), (0.06, -0.035), (0.165, -0.085), (0.17, -0.095), (0.055, -0.045), (-0.055, -0.045))]      # noqa: E731
        self.loft([sec(-L / 2 - 0.05)[::-1], sec(L / 2 + 0.05)[::-1]], w_, smooth=False, ends=(True, True))      # reflector of sheet steel with two tubes in sockets
        for v in (-0.075, 0.075):
            for u0, u1, r_, s_ in ((-L / 2 + 0.03, L / 2 - 0.03, 0.019, Glow(col, 3.4)), (-L / 2 - 0.03, -L / 2 + 0.03, 0.024, d_), (L / 2 - 0.03, L / 2 + 0.03, 0.024, d_)):
                self.pipe([T(u0, v, -0.105), T(u1, v, -0.105)], r_, s_, 8)
        self.quiet -= 1
        self.inside = s
        for i in range(n):
            t = (i + 0.5) / n * 2 - 1
            self.lamp((x + (a * t if along == "x" else 0), y + (b * t if along == "y" else 0), z - 0.24), power / n * 1.15, col, 0.3, 0.55)

    def cage(self, p, n=(0, 0, -1), power=1.0, col=(1.0, 0.80, 0.52)):
        """bulkhead lamp on a wall or ceiling, n = away from it"""
        p, n = Vector(p), Vector(n).normalized()
        q = n.orthogonal().normalized()
        self.quiet += 1
        b, iron = n.cross(q), St("smooth", (0.14, 0.15, 0.14), dirt=False)
        ring = lambda r, h: [p + n * h + (q * math.cos(math.pi * i / 9) + b * math.sin(math.pi * i / 9)) * r for i in range(18)]      # noqa: E731
        self.loft([ring(0.16, 0.0), ring(0.16, 0.035), ring(0.125, 0.06)], iron, smooth=False, ends=(False, True))
        self.loft([ring(0.095, 0.05), ring(0.10, 0.10), ring(0.075, 0.155), ring(0.03, 0.175)], Glow(col, 2.6), ends=(False, True))
        for t in (0.0, math.pi / 2):                                   # wire guard
            w = q * math.cos(t) + b * math.sin(t)
            self.pipe([p + w * 0.13 + n * 0.05, p + w * 0.115 + n * 0.14, p + n * 0.20, p - w * 0.115 + n * 0.14, p - w * 0.13 + n * 0.05], 0.008, iron, 4)
        self.quiet -= 1
        self.lamp(p + n * 0.45, power * 1.25, col, 1.05)                    # wide: a point this close to the wall lit single corners of the mesh

    rays = 28
    mood = None                                                       # function of a point: 0 plain .. 1 strong contrast

    def bake(self, ob, rays=None, bounce=True):
        """light of the lamps and of the sky on every face of a room"""
        rays, me = rays or self.rays, ob.data
        idx = np.empty(len(me.polygons), int)
        me.polygons.foreach_get("material_index", idx)
        faces = [i for i in range(len(idx)) if idx[i] in (2, 4)]
        if not faces:
            return
        lampy = bool(self.lamps)
        co = [v.co.copy() for v in me.vertices]
        pts, sides = [tuple(v) for v in co], [tuple(p.vertices) for p in me.polygons]
        for x0, x1, y0, y1, z0, z1 in self.ghosts:                       # things that Unreal puts there: only their shadow
            b = len(pts)
            pts += [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
            sides += [tuple(b + i for i in f) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3))]
        tree = BVHTree.FromPolygons(pts, sides, epsilon=0.0)
        wear, col = me.uv_layers["UVWear"].data, me.color_attributes["Col"].data
        A, B = me.uv_layers["UVLightA"].data, me.uv_layers["UVLightB"].data
        albedo, own = [], []
        for p in me.polygons:
            c = col[p.loop_start].color
            a = Vector((c[0] ** 2, c[1] ** 2, c[2] ** 2)) * 0.62
            if p.material_index in (3, 4):
                a = Vector((0.3, 0.3, 0.28))
            albedo.append(a)
            own.append(A[p.loop_start].uv[0] if abs(wear[p.loop_start].uv[1] - 7.0) < 0.01 else 0.0)
        rnd = random.Random(5)

        def direct(p, n):
            s = Vector((0, 0, 0))
            for q, pw, c, r, shade, aim in self.lamps:
                d = q - p
                l2 = d.length_squared
                if l2 > pw * 900.0:
                    continue
                l = math.sqrt(l2)
                cos = d.dot(n) / l
                if cos <= 0:
                    continue
                e = pw * cos / (l2 + r * r + (0.25 if n.z > -0.7 else 2.5))      # a ceiling right above its lamp: soft, without the edge of the lamp's own shadow
                if shade:                                              # d.z / l: 1 = straight below the lamp
                    t_ = min(1.0, max(0.0, (d.z / l - 0.05) / 0.75))
                    e *= 1.0 - shade * (1.0 - t_ * t_ * (3 - 2 * t_))
                if aim:                                                # cone of about 30 degrees with a soft edge
                    t_ = min(1.0, max(0.0, (-d.dot(aim) / l - 0.76) / 0.16))
                    e *= 0.015 + 0.985 * t_ * t_ * (3 - 2 * t_)
                if e < 0.0015:
                    continue
                hit = 0
                for k in range(2):
                    h = min(r, 0.3)
                    t = q + Vector((rnd.uniform(-h, h), rnd.uniform(-h, h), rnd.uniform(-h, h) * 0.3)) - p
                    if tree.ray_cast(p, t.normalized(), t.length - (0.06 if n.z > -0.7 else min(0.45, t.length * 0.9)))[0] is None:
                        hit += 1
                s += c * (e * hit / 2)
            return s
        soft = {}                                                      # normals of the smooth faces round a point, so that light runs on over them
        for p in me.polygons:
            if p.use_smooth:
                for v in p.vertices:
                    soft[v] = soft.get(v, Vector((0, 0, 0))) + p.normal * p.area
        seen = {}

        def face_light(i):
            if i not in seen:
                p = me.polygons[i]
                seen[i] = direct(p.center + p.normal * 0.02, p.normal) if not own[i] else Vector((0, 0, 0))
            return seen[i]
        D = [(math.acos(math.sqrt((k + 0.5) / rays)) * 0.98, k * 2.39996) for k in range(rays)]
        memo, hid, near_ = {}, set(), {}
        for i in faces:
            if own[i]:
                continue
            p = me.polygons[i]
            for li in p.loop_indices:
                vi = me.loops[li].vertex_index
                v, n = co[vi], p.normal
                if p.use_smooth and soft[vi].length > 1e-9 and soft[vi].normalized().dot(n) > 0.6:
                    n = soft[vi].normalized()
                key = (round(v.x, 2), round(v.y, 2), round(v.z, 2), round(n.x, 1), round(n.y, 1), round(n.z, 1))
                if key not in memo:
                    s = v + (p.center - v) * min(0.35, 0.09 / max(0.02, (p.center - v).length)) + n * 0.015
                    e, sky = direct(s, n) if lampy else Vector((0, 0, 0)), 0.0
                    t = n.orthogonal().normalized()
                    b = n.cross(t)
                    g = Vector((0, 0, 0))
                    spin = rnd.uniform(0, 6.28)
                    near = close = 0.0
                    under = any(abs(q.x - v.x) < 1.0 and abs(q.y - v.y) < 1.0 and v.z - 0.6 < q.z < v.z for q, *_ in self.lamps) if n.z < -0.7 else False
                    top_, m_ = n.z < -0.7, self.mood(v) if self.mood else 0.0
                    for th, ph in D:
                        d = n * math.cos(th) + (t * math.cos(ph + spin) + b * math.sin(ph + spin)) * math.sin(th)
                        loc, _, fi, dist = tree.ray_cast(s, d, 160.0)
                        if loc is None and (self.closed(s) if callable(self.closed) else self.closed):              # an opening into the next room, which is another mesh
                            g += Vector((0.16, 0.135, 0.10))
                        elif loc is None:
                            sky += 1.0 if d.z > 0.0 else 0.35
                        else:
                            if top_ and dist < 0.32 and under:                          # housing of the lamp, a sign: no black blot round it
                                g += Vector((0.20, 0.18, 0.14))
                                continue
                            if fi >= len(own) or me.polygons[fi].material_index != 3:
                                near += max(0.0, 1.0 - dist / 0.9)
                                close += max(0.0, 1.0 - dist / 0.35)
                            if fi >= len(own):
                                g += Vector((0.05, 0.045, 0.035))
                            elif own[fi]:
                                g += Vector(me_col(col, me, fi)) * min(own[fi], 1.5) * 0.12
                            elif bounce:
                                q = face_light(fi)
                                a = albedo[fi]
                                g += Vector((q.x * a.x, q.y * a.y, q.z * a.z))
                    k = 1.0 / rays
                    amb = self.ambient * (1.0 - 0.75 * near * k) * (1.0 - 0.35 * m_)
                    e = (e + g * k * 1.7 + Vector((amb, amb, amb))) * (1.0 - (0.05 if top_ else 0.34 + 0.30 * m_) * min(1.0, 1.5 * close * k))        # a little darker where things touch: more spread over the coarse mesh as a smudge
                    if m_:                                               # rooms with a mood: pools of light under the lamps, dark corners, shadow below the furniture
                        e *= max(0.22, min(1.9, (e.x + e.y + e.z) / 1.26)) ** (0.50 * m_)
                        if n.z > 0.7:
                            e *= 1.0 - 0.50 * m_ * min(1.0, 1.7 * near * k)
                    memo[key] = (e.x, e.y, e.z, sky * k)
                    if p.area > 0.03:                                    # behind a board, a clock, a pipe on the wall: dark, but the coarse mesh would smear it out over half a metre
                        o_ = tree.ray_cast(v + (p.center - v) * 0.01 + n * 0.002, n, 0.24 if top_ else 0.14)
                        if o_[0] is None and abs(n.z) < 0.3:                # right beside the edge of a board as well
                            for du, dw in ((0.07, 0), (-0.07, 0), (0, 0.07), (0, -0.07)):
                                o_ = tree.ray_cast(v + t * du + b * dw + n * 0.002, n, 0.09)
                                if o_[0] is not None:
                                    break
                        if o_[0] is not None:
                            hid.add(key)
                near_.setdefault(i, []).append((li, key))
        nb = {}
        for L in near_.values():
            for _, a in L:
                if a in hid:
                    nb.setdefault(a, set()).update(b for _, b in L if b != a)
        for _ in range(6):                                                # such places take the light of the open wall next to them
            new = {a: [memo[b] for b in B_ if b not in hid] for a, B_ in nb.items() if a in hid}
            new = {a: v for a, v in new.items() if v}
            for a, v in new.items():
                memo[a] = tuple(sum(q[j] for q in v) / len(v) for j in range(4))
                hid.discard(a)
            if not new:
                break
        for L in near_.values():
            for li, key in L:
                r_ = memo[key]
                A[li].uv, B[li].uv = (r_[0], r_[1]), (r_[2], r_[3])

    def mesh(self):
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
        self.straight = [v.co.copy() for v in bm.verts]
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        for s in SLOTS:
            me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        self.bake(ob)
        used = {p.material_index for p in me.polygons}
        for i in reversed(range(len(SLOTS))):
            if i not in used:
                me.materials.pop(index=i)
        return ob


def me_col(col, me, fi):
    c = col[me.polygons[fi].loop_start].color
    return (c[0] ** 2, c[1] ** 2, c[2] ** 2)
