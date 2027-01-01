"""Modelling tools of the Isla Tormenta models (Blender; models: vehicles*.py, buildings*.py, props*.py; driver: build.py).

Every model has at most three materials, whatever it is made of: M_Torm (all opaque surfaces, two texture arrays), M_TormGlass and
M_TormDecal (markings). What a face looks like is in its vertices, so a model is one to three draw calls:
  UV0  texture position (1 = one tile of the slice; in T_Decals for markings)
  UV1  x = slice (textures.SLICES), y = look: 0 painted, 1 camouflage, 2 lamp (glows at night), 3 dark shiny pane
  UV2  camouflage position in metres on two slanted axes, so that the pattern runs around corners without a seam
  UV3  x = height above the ground in metres, y = how much the paint is worn off here (edges)
  colour  RGB = square root of the paint colour (linear), A = baked shade
Axes: +X front, +Y left, +Z up, metres, origin on the ground. The same function builds all LODs (t.lod 0, 1, 2): bevels vanish, round
things get fewer sides and parts smaller than CUT of the model's size are dropped by themselves. `if t.lod == 0:` is for extras.
"""
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, geometry
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import textures as TX  # noqa: E402

ROOT = os.path.join(HERE, "..", "out", "tormenta")
TEX = TX.OUT
CUT = (0.0, 0.028, 0.10)                       # parts smaller than this share of the model's size are left out per LOD
V = Vector


class S:
    """surface: slice, paint colour (linear), look (0 paint, 1 camouflage, 2 lamp, 3 pane), texture scale, how much its edges are worn"""
    def __init__(self, sl, col=(1, 1, 1), look=0, scale=1.0, wear=0.5, shade=1.0):
        self.sl, self.col, self.look, self.scale, self.wear, self.shade = sl, col, look, scale, wear, shade

    def but(self, **k):
        s = S(self.sl, self.col, self.look, self.scale, self.wear, self.shade)
        s.__dict__.update(k)
        return s

    def dark(self, f=0.7):
        return self.but(col=tuple(c * f for c in self.col))


OLIVE_, TAN_, EARTH_, SAND_ = (0.105, 0.108, 0.050), (0.300, 0.190, 0.075), (0.066, 0.069, 0.036), (0.40, 0.31, 0.19)      # as fort_vehicle_desk/common.py
CAMO_COLS = (TAN_, EARTH_)                      # second and third colour; the first is the paint colour of the face
CAMO = S("paint", OLIVE_, 1)
OLIVE = S("paint", OLIVE_)
TAN = S("paint", TAN_)
GREY = S("paint", (0.20, 0.215, 0.21))
NAVY = S("paint", (0.145, 0.185, 0.215))
YELLOW = S("paint", (0.60, 0.34, 0.035))
RED = S("paint", (0.36, 0.035, 0.022))
WHITE = S("paint", (0.66, 0.64, 0.57))
BLACKP = S("paint", (0.022, 0.022, 0.021))
STEEL = S("steel", (0.55, 0.54, 0.52), wear=0)
DARK = S("steel", (0.13, 0.125, 0.12), wear=0.2)     # chassis, springs, engine
RUST = S("rust", OLIVE_, wear=0.8)
RUBBER = S("rubber", wear=0)
CANVAS = S("canvas", (0.235, 0.205, 0.115), wear=0)
CANVASC = S("canvas", OLIVE_, 1, wear=0)
CORR = S("corr", (0.52, 0.53, 0.52), wear=0)
CORRG = S("corr", (0.13, 0.16, 0.085), wear=0)
CONC = S("concrete", (0.60, 0.57, 0.50), wear=0)
PLAST = S("plaster", (0.66, 0.50, 0.28), wear=0)
WOOD = S("wood", wear=0)
WOODP = S("painted_wood", (0.10, 0.12, 0.05), wear=0)
BURLAP = S("burlap", (0.44, 0.34, 0.20), wear=0)
PLY = S("plywood", wear=0)
EARTH = S("earth", wear=0)
TREAD = S("tread", (0.14, 0.145, 0.10), wear=0.6)
BRICK = S("brick", wear=0)
CAST = S("cast", (0.50, 0.47, 0.41), wear=0)              # smooth precast concrete (CONC shows the boards of its formwork)
LOG = S("log", wear=0)                                    # round wood; rod and tube of 4 cm radius and more turn WOOD into it by themselves
BLOCK = S("block", (0.58, 0.54, 0.45), wear=0)
PLASTIC = S("plastic", (0.05, 0.05, 0.05), wear=0)
PANE = S("plastic", (0.02, 0.03, 0.035), 3, wear=0)      # window that needs no room behind it
LAMP = S("plastic", (0.85, 0.80, 0.66), 2, wear=0)
LAMPR = S("plastic", (0.55, 0.03, 0.02), 2, wear=0)
LAMPO = S("plastic", (0.75, 0.24, 0.02), 2, wear=0)
GLASS = S("glass", (0.5, 0.6, 0.58), wear=0)             # transparent: needs something behind it


def rect(x0, x1, y0, y1, r=0.0, n=3):
    """outline, counter-clockwise, with rounded corners; r may be four radii (from x0 y0 counter-clockwise)"""
    R = r if isinstance(r, (tuple, list)) else (r,) * 4
    out = []
    for (cx, cy, sx, sy, a0), q in zip(((x0, y0, 1, 1, 180), (x1, y0, -1, 1, 270), (x1, y1, -1, -1, 0), (x0, y1, 1, -1, 90)), R):
        if q <= 1e-5:
            out.append((cx, cy))
        else:
            out += [(cx + sx * q + q * math.cos(math.radians(a0 + 90 * i / n)), cy + sy * q + q * math.sin(math.radians(a0 + 90 * i / n))) for i in range(n + 1)]
    return out


def soften(pts, r, n=3):
    """rounds the corners of any outline; r = one radius or one per corner"""
    out, m = [], len(pts)
    for i, p in enumerate(pts):
        q = r[i] if isinstance(r, (list, tuple)) else r
        a, b, c = V((*pts[i - 1], 0)), V((*p, 0)), V((*pts[(i + 1) % m], 0))
        u, w = a - b, c - b
        d = min(q, u.length * .48, w.length * .48)
        if d < 1e-4:
            out.append(tuple(p))
            continue
        A, B = b + u.normalized() * d, b + w.normalized() * d
        for k in range(n + 1):
            t = k / n
            z = A * (1 - t) ** 2 + b * 2 * t * (1 - t) + B * t * t
            out.append((z.x, z.y))
    return out


def inset(pts, e):
    """outline moved inwards by e (counter-clockwise outline)"""
    n, out = len(pts), []
    for i in range(n):
        a, b, c = V((*pts[i - 1], 0)), V((*pts[i], 0)), V((*pts[(i + 1) % n], 0))
        d0, d1 = (b - a), (c - b)
        d0 = d0.normalized() if d0.length > 1e-9 else d1.normalized()
        d1 = d1.normalized() if d1.length > 1e-9 else d0
        n0, n1 = V((-d0.y, d0.x, 0)), V((-d1.y, d1.x, 0))
        m = n0 + n1
        k = m.length
        m = m / k if k > 1e-6 else n0
        q = b + m * min(e / max(.35, m.dot(n0)), e * 2.5)
        out.append((q.x, q.y))
    return out


def area2(p):
    return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))


def model(size, blocks=True):
    """marks a function(t) as a model; size = its largest dimension in metres (decides what the far models drop); blocks: has collision"""
    def deco(f):
        f.is_model, f.size, f.blocks = True, size, blocks
        return f
    return deco


class T:
    """builder of one model in one LOD"""
    def __init__(self, name, lod=0, size=6.0, seed=1):
        self.name, self.lod, self.size = name, lod, size
        self.F = []                              # (points, uv, surface, smooth angle, worn, prim, material)
        self.m = Matrix.Identity(4)
        self.stack, self.hulls, self.warps = [], [], []
        self.rnd = random.Random(seed)
        self.prim, self.depth = 0, 0
        self.keep = False                        # True: parts are not dropped for being small
        self.decals = []
        self.fix = True                          # parts built inside out are turned, open sheets get a back side (_outside)
        self.floor = True                        # the ground shades the model from below

    # ------------------------------------------------------------ frame: with t.at(x, y, z, yaw=...):
    def at(self, x=0, y=0, z=0, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0, flip=False):
        """frame for the parts built inside the with block; angles in degrees (pitch > 0: nose down); flip mirrors y"""
        m = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(pitch), 4, "Y") @ Matrix.Rotation(math.radians(roll), 4, "X")
        m = m @ (Matrix.Diagonal((*scale, 1)) if isinstance(scale, tuple) else Matrix.Scale(scale, 4))
        if flip:
            m = m @ Matrix.Diagonal((1, -1, 1, 1))
        return _Frame(self, m)

    def on(self, o, x, y):
        """frame on a plane: origin o, local x axis along x, local y near y, local z = x cross y (out of the plane)"""
        o, x, y = V(o), V(x).normalized(), V(y)
        z = x.cross(y).normalized()
        y = z.cross(x)
        return _Frame(self, Matrix(((x.x, y.x, z.x, o.x), (x.y, y.y, z.y, o.y), (x.z, y.z, z.z, o.z), (0, 0, 0, 1))))

    def sides(self):
        """for s in t.sides(): builds the same on both sides (+y as written, then mirrored)"""
        for f in (False, True):
            with self.at(flip=f):
                yield -1 if f else 1

    def warp(self, fn):
        """with t.warp(fn): fn(Vector in the present frame) -> point, bends everything built inside"""
        return _Warp(self, fn)

    def _w(self, p):
        p = self.m @ V(p)
        for inv, m, fn in reversed(self.warps):
            p = m @ V(fn(inv @ p))
        return p

    # ------------------------------------------------------------ faces
    def begin(self):
        if self.depth == 0:
            self.start = len(self.F)
            self.prim += 1
        self.depth += 1

    def end(self, keep=False):
        self.depth -= 1
        if self.depth == 0 and self.lod and not (self.keep or keep):
            pts = [p for f in self.F[self.start:] for p in f[0]]
            if pts:
                d = math.dist([min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)])
                if d < CUT[self.lod] * self.size:
                    del self.F[self.start:]

    def poly(self, pts, st, uv=None, smooth=0, worn=0.0, grain=None, seed=0.0):
        """one flat face, counter-clockwise seen from outside; smooth: angle up to which it is rounded into its neighbours"""
        self.begin()
        w = [self._w(p) for p in pts]
        if self.m.determinant() < 0:
            w.reverse()
            pts = list(pts)[::-1]
            uv = uv[::-1] if uv else None
        if uv is None and st.sl != "glass":
            L = [V(p) for p in pts]
            n = _normal(L)
            if self.m.determinant() < 0:
                n = -n
            if grain is not None:
                g = V(grain)
                t = g - n * g.dot(n)
                t = t.normalized() if t.length > 1e-4 else n.orthogonal().normalized()
                b = n.cross(t)
            elif abs(n.z) > .8:
                t, b = V((1, 0, 0)), V((0, 1, 0))
            elif abs(n.x) > abs(n.y):
                t, b = V((0, 1, 0)), V((0, 0, 1))
            else:
                t, b = V((1, 0, 0)), V((0, 0, 1))
            sc = V([self.m.col[i].to_3d().length for i in range(3)])
            k = 1 / (TX.TILE[st.sl] * st.scale)
            o = (seed * 7.31) % 1, (seed * 3.77) % 1
            uv = [(sum(p[i] * t[i] * sc[i] for i in range(3)) * k + o[0], sum(p[i] * b[i] * sc[i] for i in range(3)) * k + o[1]) for p in L]
        elif uv is None:
            uv = [(0, 0)] * len(w)
        self.F.append((w, uv, st, smooth, worn, self.prim, 1 if st.sl == "glass" else 0))
        self.end()

    # ------------------------------------------------------------ solids
    def box(self, x0, x1, y0, y1, z0, z1, st, e=0.012, skip="", grain=None, solid=None):
        """block with rounded edges (e = width of the bevel, 0 = sharp); skip: sides to leave out, e.g. "b" bottom, "x-", "t" """
        self.begin()
        s = (x1 - x0, y1 - y0, z1 - z0)
        if min(s) < 0:
            raise ValueError(f"{self.name}: box with negative size {s}")
        if solid or solid is None and sorted(s)[1] > .5 and sorted(s)[2] > .7:
            self.solid([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])
        e = 0 if self.lod else min(e, min(s) * .35)
        sd = self.rnd.random()
        if grain is None and st.sl in ("wood", "painted_wood"):
            k = max(range(3), key=lambda i: s[i])
            grain = [1.0 if i == k else 0.0 for i in range(3)]
        lo, hi = (x0, y0, z0), (x1, y1, z1)
        name = (("x-", "x+"), ("y-", "y+"), ("b", "t"))
        kw = dict(grain=grain, seed=sd, smooth=50 if e else 0)
        for a in range(3):
            u, v = (a + 1) % 3, (a + 2) % 3
            for k in (0, 1):
                if name[a][k] in skip:
                    continue
                q = []
                for pu, pv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    p = [0, 0, 0]
                    p[a] = (lo, hi)[k][a]
                    p[u], p[v] = (hi[u] - e if pu else lo[u] + e), (hi[v] - e if pv else lo[v] + e)
                    q.append(tuple(p))
                self.poly(q if k else q[::-1], st, **kw)
        if e:
            for a in range(3):                   # edges along a
                u, v = (a + 1) % 3, (a + 2) % 3
                for ku in (0, 1):
                    for kv in (0, 1):
                        if name[u][ku] in skip or name[v][kv] in skip:
                            continue
                        def pt(w, on_u):
                            p = [0, 0, 0]
                            p[a] = w
                            p[u] = (lo, hi)[ku][u] + (0 if on_u else (e, -e)[ku])
                            p[v] = (lo, hi)[kv][v] + ((e, -e)[kv] if on_u else 0)
                            return tuple(p)
                        q = [pt(lo[a] + e, True), pt(hi[a] - e, True), pt(hi[a] - e, False), pt(lo[a] + e, False)]
                        self.poly(q if ku != kv else q[::-1], st, worn=st.wear, **kw)
            for kx in (0, 1):
                for ky in (0, 1):
                    for kz in (0, 1):
                        if name[0][kx] in skip or name[1][ky] in skip or name[2][kz] in skip:
                            continue
                        c = [(lo, hi)[k][i] for i, k in enumerate((kx, ky, kz))]
                        d = [(e, -e)[k] for k in (kx, ky, kz)]
                        q = [(c[0], c[1] + d[1], c[2] + d[2]), (c[0] + d[0], c[1], c[2] + d[2]), (c[0] + d[0], c[1] + d[1], c[2])]
                        self.poly(q if (kx + ky + kz) % 2 else q[::-1], st, worn=st.wear, **kw)
        self.end()

    def plate(self, outline, h, st, e=0.008, holes=(), z=0.0, back=True, inner=None, smooth=40, grain=None):
        """an outline in the xy plane of the frame, h thick in z, with rounded edges, and holes cut through (lists of points).
        For panels use it inside `with t.on(...)`: z is then outwards."""
        self.begin()
        if area2(outline) < 0:
            outline = outline[::-1]
        holes = [q if area2(q) > 0 else q[::-1] for q in holes]
        if self.lod == 2:
            holes = [q for q in holes if abs(area2(q)) / 2 > (CUT[2] * self.size) ** 2 * .7]
        e = 0 if self.lod else min(e, h * .45)
        sd = self.rnd.random()
        kw = dict(seed=sd, grain=grain)

        def cap(o, hs, zz, up):
            loops = [[V((*p, 0)) for p in q] for q in [o, *[q[::-1] for q in hs]]]
            if not hs and len(o) <= 24 and _convex(o):
                self.poly([(*p, zz) for p in (o if up else o[::-1])], st, smooth=smooth if e else 0, **kw)
                return
            flat = [p for q in loops for p in q]
            for tri in geometry.tessellate_polygon(loops):
                q = [flat[i] for i in tri]
                a = (q[1] - q[0]).cross(q[2] - q[0]).z
                if abs(a) < 1e-10:
                    continue
                if (a > 0) != up:
                    q.reverse()
                self.poly([(p.x, p.y, zz) for p in q], st, smooth=smooth if e else 0, **kw)
        o1 = inset(outline, e) if e else outline
        h1 = [inset(q, -e) if e else q for q in holes]
        cap(o1, h1, z + h, True)
        if back:
            cap(outline, holes, z, False)
        for q, qi, hole in [(outline, o1, False)] + [(a, b, True) for a, b in zip(holes, h1)]:
            n = len(q)
            s2 = inner if hole and inner else st
            run = [0.0]
            for i in range(n):
                run.append(run[-1] + math.dist(q[i], q[(i + 1) % n]))
            k = 1 / (TX.TILE[s2.sl] * s2.scale) if s2.sl != "glass" else 1
            for i in range(n):
                j = (i + 1) % n
                a, b = ((*q[i], z), (*q[j], z)), ((*q[j], z + h - e), (*q[i], z + h - e))
                f = [*a, *b]
                u = [(run[i] * k, 0), (run[i + 1] * k, 0), (run[i + 1] * k, h * k), (run[i] * k, h * k)]
                self.poly(f[::-1] if hole else f, s2, uv=u[::-1] if hole else u, smooth=smooth)
                if e:
                    f = [b[1], b[0], (*qi[j], z + h), (*qi[i], z + h)]
                    self.poly(f[::-1] if hole else f, s2, smooth=max(50, smooth), worn=s2.wear, seed=sd)
        self.end()

    def prism(self, outline, y0, y1, st, e=0.01, holes=(), **k):
        """a side view (x, z) given thickness from y0 to y1"""
        with self.on((0, y1, 0), (1, 0, 0), (0, 0, 1)):        # local z = -y
            self.plate(outline, y1 - y0, st, e=e, holes=holes, **k)

    def panel(self, a, b, c, d, th, st, e=0.006, r=0.0, holes=(), **k):
        """flat plate through the corners a b c d (counter-clockwise from outside), th thick inwards. Holes as (u0, u1, v0, v1[, radius])
        in metres from a along ab and up"""
        a, b, c, d = V(a), V(b), V(c), V(d)
        with self.on(a, b - a, d - a) as f:
            inv = f.m.inverted()
            q = [(p.x, p.y) for p in (inv @ v for v in (a, b, c, d))]
            hs = [rect(h[0], h[1], h[2], h[3], h[4] if len(h) > 4 else .03, 1 if self.lod else 3) for h in holes]
            self.plate(soften(q, r, 1 if self.lod else 3) if r else q, th, st, e=e, holes=hs, z=-th, **k)

    def seg(self, n):
        return max((4 if n < 7 else 5) if self.lod < 2 else 3 if n < 9 else 5, int(round(n * (1, .55, .35)[self.lod])))

    def lengthwise(self, n0):
        """wood: turns the grain of the faces since n0 from round the bar to along it, all round on one board"""
        row = (self.prim * 7) % 10
        W = [i for i in range(n0, len(self.F)) if self.F[i][2].sl in ("wood", "painted_wood") and len(self.F[i][1]) == 4]
        for i in [i for i in range(n0, len(self.F)) if self.F[i][2].sl == "log" and len(self.F[i][1]) == 4]:
            f = self.F[i]
            self.F[i] = (f[0], [(q[1] + row * .17, q[0] + row * .31) for q in f[1]], *f[2:])
        if W:
            lo, hi = min(q[0] for i in W for q in self.F[i][1]), max(q[0] for i in W for q in self.F[i][1])
            for i in W:
                f = self.F[i]
                self.F[i] = (f[0], [(q[1] + row * .17, (row + .12 + .76 * (q[0] - lo) / max(1e-6, hi - lo)) / 10) for q in f[1]], *f[2:])

    def _end(self, q, st):
        """flat end of a round bar; round wood shows its rings"""
        uv = None
        if st.sl in ("log", "wood"):
            st = st.but(sl="endgrain")
            uv = [(.5 + .48 * math.cos(2 * math.pi * i / len(q)), .5 + .48 * math.sin(2 * math.pi * i / len(q))) for i in range(len(q))]
        self.poly(q, st, uv=uv, smooth=0)

    def rod(self, a, b, r, st, n=10, r2=None, caps=True, e=0.0, smooth=50):
        """round bar or cone from a to b"""
        r2 = r if r2 is None else r2
        a, b = V(a), V(b)
        L = (b - a).length
        if L < 1e-6:
            return
        if st.sl == "wood" and max(r, r2) >= .04 and L > 3 * r:
            st = st.but(sl="log")
        prof = [(r, 0), (r2, L)]
        if e and not self.lod:
            prof = [(r - e, 0), (r, e), (r2, L - e), (r2 - e, L)]
        x = (b - a).normalized()
        with self.on(a, x, x.orthogonal()):
            n0 = len(self.F)
            self.turn(prof, st, n, axis="x", caps=caps, smooth=smooth, wear_ends=bool(e))
            if L > 3 * r:
                self.lengthwise(n0)

    def turn(self, prof, st, n=16, axis="z", caps=True, smooth=50, arc=(0, 360), wear_ends=False, sts=None):
        """turned body: prof = [(radius, position along the axis), ...] from one end to the other. sts: a surface for each ring of faces"""
        self.begin()
        full = arc[1] - arc[0] >= 359.9
        big = max(p[0] for p in prof)
        m = self.seg(n)
        A = [math.radians(arc[0] + (arc[1] - arc[0]) * i / m) for i in range(m + 1)]
        ax = {"x": lambda r, a, w: (w, r * math.cos(a), r * math.sin(a)), "y": lambda r, a, w: (r * math.sin(a), w, r * math.cos(a)), "z": lambda r, a, w: (r * math.cos(a), r * math.sin(a), w)}[axis]
        up = prof[-1][1] >= prof[0][1]
        run = [0]
        for p, q in zip(prof[:-1], prof[1:]):
            run.append(run[-1] + math.dist(p, q))
        sd = self.rnd.random()
        if full and big > .35 and run[-1] > .5:
            self.solid([ax(p[0], math.radians(45 * i), p[1]) for p in (prof[0], prof[-1], max(prof)) for i in range(8)])
        for i, ((r0, w0), (r1, w1)) in enumerate(zip(prof[:-1], prof[1:])):
            s = sts[i] if sts else st
            k = 1 / (TX.TILE[s.sl] * s.scale) if s.sl != "glass" else 1
            tiles = max(1, round(2 * math.pi * big * k)) if full and 2 * math.pi * big * k > .7 else 2 * math.pi * big * k * (arc[1] - arc[0]) / 360
            worn = s.wear if wear_ends and i in (0, len(prof) - 2) else 0
            for j in range(m):
                q = [ax(r0, A[j], w0), ax(r0, A[j + 1], w0), ax(r1, A[j + 1], w1), ax(r1, A[j], w1)]
                u = [(j / m * tiles + sd, run[i] * k), ((j + 1) / m * tiles + sd, run[i] * k), ((j + 1) / m * tiles + sd, run[i + 1] * k), (j / m * tiles + sd, run[i + 1] * k)]
                if r0 < 1e-5:
                    q, u = q[1:], u[1:]
                elif r1 < 1e-5:
                    q, u = q[:3], u[:3]
                self.poly(q if up else q[::-1], s, uv=u if up else u[::-1], smooth=smooth, worn=worn)
        if caps and full:
            for (r, w), top in ((prof[0], False), (prof[-1], True)):
                if r > 1e-5:
                    q, s = [ax(r, a, w) for a in A[:-1]], (sts[-1] if top else sts[0]) if sts else st
                    self._end(q if top == up else q[::-1], s)
        self.end()

    def tube(self, pts, r, st, n=8, bend=0.0, closed=False, caps=True):
        """pipe along points; bend = radius in the corners; r = number or one per point (without bend)"""
        self.begin()
        n0 = len(self.F)
        P = [V(p) for p in pts]
        if st.sl == "wood" and (r if isinstance(r, (int, float)) else max(r)) >= .04:
            st = st.but(sl="log")
        if bend and len(P) > 2:
            Q = [P[0]] if not closed else []
            k = (5, 2, 1)[self.lod]
            idx = range(len(P)) if closed else range(1, len(P) - 1)
            for i in idx:
                a, b, c = P[i - 1], P[i], P[(i + 1) % len(P)]
                d = min(bend, (a - b).length * .48, (c - b).length * .48)
                A, B = b + (a - b).normalized() * d, b + (c - b).normalized() * d
                Q += [A * (1 - t) ** 2 + b * 2 * t * (1 - t) + B * t * t for t in [j / k for j in range(k + 1)]]
            P = Q + ([P[-1]] if not closed else [])
            P = [p for i, p in enumerate(P) if i == 0 or (p - P[i - 1]).length > 1e-5]
        if closed:
            P.append(P[0].copy())
        m = self.seg(n) if r is None or not isinstance(r, (int, float)) or r > .012 else max(3, min(n, (6, 4, 3)[self.lod]))
        t0 = (P[1] - P[0]).normalized()
        u = t0.orthogonal().normalized()
        R, run = [], 0.0
        k = 1 / (TX.TILE[st.sl] * st.scale)
        for i, p in enumerate(P):
            t = ((P[min(i + 1, len(P) - 1)] - p).normalized() + (p - P[max(i - 1, 0)]).normalized())
            if closed and i in (0, len(P) - 1):
                t = (P[1] - P[0]).normalized() + (P[-1] - P[-2]).normalized()
            t = t.normalized() if t.length > 1e-6 else t0
            u = (u - t * u.dot(t)).normalized()
            w = t.cross(u)
            rr = r[min(i, len(r) - 1)] if isinstance(r, (list, tuple)) else r
            run += (p - P[i - 1]).length if i else 0
            R.append(([p + (u * math.cos(2 * math.pi * j / m) + w * math.sin(2 * math.pi * j / m)) * rr for j in range(m)], run * k))
        if closed:                                # no twist at the joint
            R[-1] = (R[0][0], R[-1][1])
        per = 2 * math.pi * (r if isinstance(r, (int, float)) else max(r)) * k
        for (A, ua), (B, ub) in zip(R[:-1], R[1:]):
            for j in range(m):
                q = (j + 1) % m
                self.poly([A[j], A[q], B[q], B[j]], st, uv=[(j / m * per, ua), ((j + 1) / m * per, ua), ((j + 1) / m * per, ub), (j / m * per, ub)], smooth=70)
        if caps and not closed:
            self._end(R[0][0][::-1], st)
            self._end(R[-1][0], st)
        self.lengthwise(n0)
        self.end()

    def loft(self, rings, st, smooth=45, close=True, caps=(True, True), worn=0.0):
        """skin over rings of equal point count (each counter-clockwise seen from the side the rings advance to)"""
        self.begin()
        R = [[V(p) for p in r] for r in rings]
        m = len(R[0])
        k = 1 / (TX.TILE[st.sl] * st.scale) if st.sl != "glass" else 1
        sd = self.rnd.random()
        run = [0.0]
        for A, B in zip(R[:-1], R[1:]):
            run.append(run[-1] + sum((p - q).length for p, q in zip(A, B)) / m * k)
        for i, (A, B) in enumerate(zip(R[:-1], R[1:])):
            s = sd
            for j in range(m if close else m - 1):
                q = (j + 1) % m
                d = max((A[j] - A[q]).length, (B[j] - B[q]).length) * k
                if d > 1e-7 or True:
                    f = [A[j], A[q], B[q], B[j]]
                    u = [(s, run[i]), (s + d, run[i]), (s + d, run[i + 1]), (s, run[i + 1])]
                    f2, u2 = [], []
                    for p, w in zip(f, u):
                        if not f2 or min((p - g).length for g in f2) > 1e-5:
                            f2.append(p)
                            u2.append(w)
                    if len(f2) > 2:
                        self.poly(f2, st, uv=u2, smooth=smooth, worn=worn)
                s += d
        if close:
            if caps[0]:
                self.poly(R[0][::-1], st)
            if caps[1]:
                self.poly(R[-1], st)
        self.end()

    def grid(self, fn, nu, nv, st, smooth=60, thick=0.0, back=None, uv=None):
        """curved sheet: fn(u, v) -> point, u and v from 0 to 1, outside = du x dv. thick: second skin that far inside; back: its surface"""
        self.begin()
        nu, nv = max(1, round(nu * (1, .5, .25)[self.lod])), max(1, round(nv * (1, .5, .25)[self.lod]))
        P = [[V(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
        k = 1 / (TX.TILE[st.sl] * st.scale) if st.sl != "glass" else 1
        lu = np.cumsum([0] + [max((P[i + 1][j] - P[i][j]).length for j in range(nv + 1)) for i in range(nu)]) * k
        lv = np.cumsum([0] + [max((P[i][j + 1] - P[i][j]).length for i in range(nu + 1)) for j in range(nv)]) * k
        sd = self.rnd.random()
        for i in range(nu):
            for j in range(nv):
                q, idx = [], ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                for a, b in idx:
                    q.append(P[a][b])
                u = [(lu[a] + sd, lv[b] + sd) for a, b in idx]
                self.poly(q, st, uv=u, smooth=smooth)
                if (back or thick) and self.lod < 2:
                    n = _normal(q) * thick
                    self.poly([p - n for p in q][::-1], back or st, uv=u[::-1], smooth=smooth)
        if thick and self.lod < 2:
            N = lambda i, j: _normal([P[min(i, nu - 1)][min(j, nv - 1)], P[min(i, nu - 1) + 1][min(j, nv - 1)], P[min(i, nu - 1) + 1][min(j, nv - 1) + 1], P[min(i, nu - 1)][min(j, nv - 1) + 1]]) * thick      # noqa: E731
            rim = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nv)] + [(i, nv) for i in range(nu, 0, -1)] + [(0, j) for j in range(nv, 0, -1)]
            for a, b in zip(rim, rim[1:] + rim[:1]):
                p, q = P[a[0]][a[1]], P[b[0]][b[1]]
                self.poly([p - N(*a), q - N(*b), q, p], st)
        self.end()

    def ball(self, c, r, st, n=12, squash=(1, 1, 1), lo=-90, hi=90):
        """sphere or dome (lo..hi = degrees of latitude)"""
        k = max(3, self.seg(n) // 2)
        with self.at(*c, scale=squash):
            a = [math.radians(lo + (hi - lo) * i / k) for i in range(k + 1)]
            self.turn([(max(0, r * math.cos(q)) if abs(math.cos(q)) > 1e-6 else 0, r * math.sin(q)) for q in a], st, n, caps=lo > -89)

    def bolts(self, pts, r, st=None, n=6, h=None):
        """bolt heads at local points (x, y) of the plane z = 0 of the frame, only in LOD 0"""
        if self.lod:
            return
        for x, y in pts:
            self.turn([(r, 0), (r * .8, h or r * .7)], st or STEEL, n, caps=True, smooth=0) if (x, y) == (0, 0) else self._bolt(x, y, r, st or STEEL, n, h or r * .7)

    def _bolt(self, x, y, r, st, n, h):
        with self.at(x, y, 0):
            self.turn([(r, 0), (r * .8, h)], st, n, smooth=0)

    def bag(self, x, y, z, yaw=0, L=0.52, W=0.30, H=0.17, st=BURLAP, sag=0.02):
        """a filled sandbag lying at (x, y, z)"""
        r = self.rnd
        g = r.uniform(.82, 1.12)
        st = st.but(col=tuple(c * g for c in st.col))
        nu, nv = ((12, 8), (6, 6), (1, 4))[self.lod]
        with self.at(x, y, z, yaw=yaw + r.uniform(-4, 4), roll=r.uniform(-3, 3)):
            ph, rings = r.uniform(0, 6), []
            for i in range(nu + 1):
                u = -1 + 2 * i / nu
                f = max(0.0, 1 - abs(u) ** 3.6) ** .5 if self.lod < 2 else .88
                f = max(f, .34)
                fz = max(f * (1 - .10 * abs(u)), .14)
                rg = []
                for j in range(nv):
                    a = 2 * math.pi * (j + .5) / nv
                    c, s = math.cos(a), math.sin(a)
                    q = (abs(c) ** 3.0 + abs(s) ** 3.0) ** (-1 / 3.0)
                    w = 1 + .035 * math.sin(3 * a + ph + u * 4) + .03 * math.sin(u * 7 + ph)
                    rg.append((u * L / 2, q * c * W / 2 * (.55 + .45 * f) * w, H / 2 + q * s * H / 2 * fz * w - sag * (1 - u * u) * (s > 0)))
                rings.append(rg)
            self.loft(rings, st, smooth=80)

    def wheel(self, x, y, z, r, w, rim=None, side=1, lugs=22, rim_r=0.56, bolts=8, tread="lug", dish=0.25):
        """wheel with its axle along y, outside towards side * y. tread: lug (cross-country), road, smooth"""
        rim = rim or OLIVE
        h = w / 2
        ri = r * rim_r
        n = 28
        with self.at(x, y, z, flip=side < 0):
            d = r * (.045 if tread == "lug" else .015) if self.lod == 0 else 0
            b = r - d
            if self.lod == 2:
                self.turn([(ri, h * .9), (r * .95, h), (r, h * .7), (r, -h * .7), (r * .95, -h), (ri, -h * .9)][::-1], RUBBER, 32, axis="y", caps=False)
                self.turn([(ri, h * .5), (ri * .2, h * .75), (0, h * .75)], rim, 20, axis="y", caps=False)
                self.turn([(0, -h * .5), (ri, -h * .5)], DARK, 16, axis="y", caps=False)
                return
            self.begin()
            self.turn([(ri, -h * .72), (ri * 1.05, -h * .90), (b * .80, -h), (b * .95, -h * .93), (b, -h * .72), (b, h * .72), (b * .95, h * .93), (b * .80, h), (ri * 1.05, h * .90), (ri, h * .72)], RUBBER, n, axis="y", caps=False, smooth=45)
            self.end(True)
            if self.lod == 0 and tread == "lug":
                for i in range(lugs):
                    for s in (-1, 1):
                        a = 2 * math.pi * (i + (.5 if s > 0 else 0)) / lugs
                        da = math.pi / lugs * .50
                        skew = .55 * 2 * math.pi / lugs
                        def P(rr, yy, aa):
                            return (rr * math.sin(aa), yy, rr * math.cos(aa))
                        Y = [(s * h * .04, skew, b * .99, r), (s * h * .72, 0, b * .99, r), (s * h * .99, -skew * .12, b * .87, r * .935)]
                        rows = [[P(q0, yy, a + sk - da), P(q1, yy, a + sk - da * .8), P(q1, yy, a + sk + da * .8), P(q0, yy, a + sk + da)] for yy, sk, q0, q1 in Y]
                        self.begin()
                        for A, B in zip(rows[:-1], rows[1:]):
                            for j in range(3):
                                f = [A[j], A[j + 1], B[j + 1], B[j]]
                                self.poly(f if s > 0 else f[::-1], RUBBER, smooth=30)
                        self.poly(rows[0] if s > 0 else rows[0][::-1], RUBBER)
                        self.poly(rows[-1][::-1] if s > 0 else rows[-1], RUBBER)
                        self.end()
            elif self.lod == 0 and tread == "road":
                for o in (-.42, 0, .42):
                    self.turn([(b + .0015, o * h - w * .02), (b + .0015, o * h + w * .02)], RUBBER.but(shade=.35), n, axis="y", caps=False)
            f = h * .72
            dz = f - w * dish                     # the disc lies inside the rim
            self.turn([(ri * .98, f), (ri * 1.03, f + h * .10), (ri * .97, f + h * .10), (ri * .90, f * .6), (ri * .86, dz), (ri * .66, dz + h * .10), (ri * .42, dz + h * .16), (ri * .40, dz + h * .30), (ri * .20, dz + h * .36), (ri * .18, dz + h * .62), (0, dz + h * .66)][::-1], rim, 24, axis="y", caps=False, smooth=35)
            self.turn([(0, -f * .9), (ri * .30, -f * .9), (ri * .32, -f * .55), (ri * .60, -f * .55), (ri * .62, -f * .10), (ri * .97, -f * .10), (ri * .99, -f)], DARK, 20, axis="y", caps=False, smooth=35)      # hub, drum, rim from behind
            if self.lod == 0:
                for i in range(bolts):
                    a = 2 * math.pi * i / bolts
                    with self.on((ri * .30 * math.sin(a), dz + h * .33, ri * .30 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                        self.turn([(r * .028, 0), (r * .024, r * .035)], STEEL, 6, smooth=0)
                for i in range(8):                # holes in the disc, as dark insets
                    a = 2 * math.pi * (i + .5) / 8
                    with self.on((ri * .76 * math.sin(a), dz + h * .075, ri * .76 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                        self.turn([(r * .050, .0), (r * .046, .004)], BLACKP.but(shade=.4), 9, smooth=0)

    def decal(self, name, c, x, y, w, h=None, bend=False, lift=0.004):
        """marking centred at c, x = direction of reading, y = up in the picture, w metres wide. bend: follows a curved surface. Not in LOD 2"""
        if self.lod == 2 and w < self.size * .16:
            return
        u0, v0, u1, v1, asp = TX.decal_uv(name)
        h = h or w / asp
        mirrored = self.m.determinant() < 0
        x, y = V(x).normalized(), V(y)
        n = x.cross(y).normalized()
        y = n.cross(x)
        m = self.m.copy()
        o, X, Y = m @ V(c), m.to_3x3() @ x, m.to_3x3() @ y
        if mirrored:
            X = -X                                # letters stay readable on the other side
        N = X.cross(Y).normalized()
        self.decals.append((o, X, Y, N, w, h, (u0, v0, u1, v1), bend, lift))

    def solid(self, pts):
        """convex collision shape around the points"""
        if self.lod == 0:
            self.hulls.append([self._w(p) for p in pts])

    def take(self, ob, st, smooth=45):
        """adds the faces of any Blender object (with its modifiers); st = surface, or a function(face centre, normal) -> surface. Removes the object"""
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me = ev.to_mesh()
        self.begin()
        for p in me.polygons:
            s = st(ob.matrix_world @ p.center, p.normal) if callable(st) else st
            self.poly([ob.matrix_world @ me.vertices[i].co for i in p.vertices], s, smooth=smooth)
        self.end()
        ev.to_mesh_clear()
        bpy.data.objects.remove(ob, do_unlink=True)

    # ------------------------------------------------------------ result
    def mesh(self, shade=True):
        """the finished Blender object"""
        F = self.F
        twin = self._outside() if F and self.fix else len(F)
        bvh = BVHTree.FromPolygons([p for f in F for p in f[0]], _runs([len(f[0]) for f in F])) if F else None
        for o, X, Y, N, w, h, (u0, v0, u1, v1), bend, lift in self.decals:
            nx, ny = ((10, 6) if self.lod == 0 else (4, 2)) if bend else (1, 1)
            self.prim += 1
            P = []
            for i in range(nx + 1):
                for j in range(ny + 1):
                    p = o + X * (w * (i / nx - .5)) + Y * (h * (j / ny - .5))
                    if bend:
                        hit = bvh.ray_cast(p + N * .25, -N, .8)
                        p = hit[0] + hit[1] * lift if hit[0] else p
                    else:
                        p = p + N * lift
                    P.append(p)
            for i in range(nx):
                for j in range(ny):
                    idx = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                    F.append(([P[a * (ny + 1) + b] for a, b in idx], [(u0 + (u1 - u0) * a / nx, v0 + (v1 - v0) * b / ny) for a, b in idx], DECAL, 60 if bend else 0, 0, self.prim, 2))
        # rounded normals inside each part, large faces count most
        key = lambda f, p: (f[5], round(p.x * 2000), round(p.y * 2000), round(p.z * 2000))      # noqa: E731
        nor = [_normal(f[0]) for f in F]
        size = [_area(f[0]) for f in F]
        around = {}
        for i, f in enumerate(F):
            if f[3]:
                for p in f[0]:
                    around.setdefault(key(f, p), []).append(i)
        good = [i for i in range(len(F)) if size[i] > 1e-9]
        LN = []
        for i in good:
            f = F[i]
            c = math.cos(math.radians(f[3])) if f[3] else 2
            for p in f[0]:
                if not f[3]:
                    LN.append(nor[i])
                    continue
                s = V((0, 0, 0))
                for j in around[key(f, p)]:
                    if nor[j].dot(nor[i]) > c - 1e-4:
                        s += nor[j] * (size[j] ** .75)
                LN.append(s.normalized() if s.length > 1e-9 else nor[i])
        me = bpy.data.meshes.new(self.name)
        index, verts, faces = {}, [], []
        for i in good:
            q = []
            for p in F[i][0]:
                k = (round(p.x * 5000), round(p.y * 5000), round(p.z * 5000), i >= twin)      # a back side is reduced by itself
                if k not in index:
                    index[k] = len(verts)
                    verts.append(p)
                q.append(index[k])
            faces.append(q)
        if any(len(set(q)) != len(q) for q in faces):        # corners that fall together: the rest of the face stays
            n, ln, gd, fc = 0, [], [], []
            for i, q in zip(good, faces):
                k = [c for c in range(len(q)) if q[c] not in q[:c]]
                if len(k) > 2:
                    f = F[i]
                    F[i] = ([f[0][c] for c in k], [f[1][c] for c in k], *f[2:])
                    ln += [LN[n + c] for c in k]
                    gd.append(i)
                    fc.append([q[c] for c in k])
                n += len(q)
            LN, good, faces = ln, gd, fc
        me.from_pydata(verts, [], faces)
        UV = [me.uv_layers.new(name=n) for n in ("UVMap", "UVSlice", "UVCamo", "UVWear")]
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        n = len(LN)
        uv = np.zeros((4, n, 2), np.float32)
        cc = np.ones((n, 4), np.float32)
        n = 0
        ao = self._shade(bvh, [F[i] for i in good], LN) if shade else [1.0] * len(LN)
        for i in good:
            pts, u, st, _, worn, _, _ = F[i]
            sl = TX.INDEX.get(st.sl, 0)
            rgb = [math.sqrt(max(0, min(1, v))) for v in st.col]
            for p, q in zip(pts, u):
                uv[0, n] = q
                uv[1, n] = (sl, st.look)
                uv[2, n] = (p.x + .6 * p.y, p.z + .5 * p.y)
                uv[3, n] = (p.z + (0 if self.floor else 1.5), worn)          # no dust from the ground on parts that hang or stand elsewhere
                cc[n] = (*rgb, ao[n] * st.shade)
                n += 1
        for k in range(4):
            UV[k].uv.foreach_set("vector", uv[k].ravel())
        col.data.foreach_set("color", cc.ravel())
        me.polygons.foreach_set("use_smooth", [True] * len(faces))
        used = sorted({F[i][6] for i in good})
        for s in used:
            nm = ("M_Torm", "M_TormGlass", "M_TormDecal")[s]
            me.materials.append(bpy.data.materials.get(nm) or bpy.data.materials.new(nm))
        me.polygons.foreach_set("material_index", [used.index(F[i][6]) for i in good])
        me.update()
        me.normals_split_custom_set([tuple(v) for v in LN])
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        return ob

    def _outside(self):
        """Unreal draws only the front of a face. Looks at the model from many sides: parts of which only backs are seen are turned,
        sheets seen from both sides get a second skin. Returns the number of faces before these"""
        F = []
        for f in self.F:                          # bent quads become triangles, front and back skin along the same diagonal
            q = f[0]
            if len(q) == 4:
                n = (q[1] - q[0]).cross(q[2] - q[0])
                if n.length > 1e-9 and abs((q[3] - q[0]).dot(n.normalized())) > .0008:
                    m = min(range(4), key=lambda i: round(q[i].x * .31 + q[i].y * .53 + q[i].z * .79, 5))
                    F += [([q[(i + m) % 4] for i in t], [f[1][(i + m) % 4] for i in t], *f[2:]) for t in ((0, 1, 2), (0, 2, 3))]
                    continue
            F.append(f)
        self.F = F
        P = [p for f in F for p in f[0]]
        bvh = BVHTree.FromPolygons(P, _runs([len(f[0]) for f in F]))
        lo, hi = V([min(p[i] for p in P) for i in range(3)]), V([max(p[i] for p in P) for i in range(3)])
        c, R = (lo + hi) / 2, (hi - lo).length / 2
        nor = [_normal(f[0]) for f in F]
        m, n = (26, 80) if self.lod else (38, 90)
        st, seen = R / m, {}
        for k in range(n):
            z = (.0 if self.floor else -.9) + (.97 if self.floor else 1.87) * (k + .5) / n      # things on the ground are not seen from below
            r = math.sqrt(max(0, 1 - z * z))
            d = V((r * math.cos(k * 2.399963), r * math.sin(k * 2.399963), z))
            u = d.orthogonal().normalized()
            w = d.cross(u)
            o = c + d * (R * 1.5)
            for i in range(-m, m + 1):
                for j in range(-m, m + 1):
                    h = bvh.ray_cast(o + u * (i * st) + w * (j * st), -d)
                    if h[0] is not None:
                        q = seen.setdefault(h[2], [0, 0])
                        a = nor[h[2]].dot(d)
                        q[a < 0] += abs(a) > .02
        spot = lambda f: tuple(sorted((round(p.x * 1000), round(p.y * 1000), round(p.z * 1000)) for p in f[0]))      # noqa: E731
        at, part = {}, {}
        for i, f in enumerate(F):
            at[spot(f)] = at.get(spot(f), 0) + 1
            part.setdefault(f[5], []).append(i)
        N = len(F)
        for idx in part.values():
            idx = [i for i in idx if F[i][6] == 0]
            s = [i for i in idx if i in seen and at[spot(F[i])] == 1]
            front, back = sum(seen[i][0] for i in s), sum(seen[i][1] for i in s)
            if back < 3:
                continue
            rev = lambda f: (f[0][::-1], f[1][::-1], *f[2:])      # noqa: E731
            back_ = lambda f, n: ([p - n * .002 for p in f[0]][::-1], f[1][::-1], *f[2:])      # noqa: E731
            if front < back * .04:
                for i in idx:
                    F[i] = rev(F[i])
            else:                                 # the faces seen from behind and what touches them
                hit = {i for i in s if seen[i][1]}
                near = {(round(p.x * 500), round(p.y * 500), round(p.z * 500)) for i in hit for p in F[i][0]}
                F += [back_(F[i], nor[i]) for i in idx if at[spot(F[i])] == 1 and (i in hit or any((round(p.x * 500), round(p.y * 500), round(p.z * 500)) in near for p in F[i][0]))]
        return N

    def _shade(self, bvh, F, LN):
        """share of the sky each corner sees, by rays up to a quarter of the model's size"""
        rays, g = (20, 12, 8)[self.lod], 2.399963
        D = []
        for i in range(rays):
            z = math.sqrt((i + .5) / rays)
            r = math.sqrt(1 - z * z)
            D.append((r * math.cos(i * g), r * math.sin(i * g), z))
        reach = max(.5, min(3.0, self.size * .28))
        memo, out, n = {}, [], 0
        for f in F:
            c = sum(f[0], V((0, 0, 0))) / len(f[0])
            fn = _normal(f[0])
            for p in f[0]:
                N = LN[n]
                n += 1
                k = (round(p.x * 200), round(p.y * 200), round(p.z * 200), round(N.x * 4), round(N.y * 4), round(N.z * 4))
                if k not in memo:
                    o = p + (c - p).normalized() * min(.03, (c - p).length * .25) + fn * .004
                    a = N.orthogonal().normalized()
                    b = N.cross(a)
                    s = 0.0
                    for x, y, z in D:
                        d = a * x + b * y + N * z
                        hit = bvh.ray_cast(o, d, reach)
                        t = hit[3] if hit[0] else reach
                        if self.floor and d.z < -.02 and o.z > 0:
                            t = min(t, max(o.z / -d.z, reach * .25))
                        s += (t / reach) ** .6
                    memo[k] = min(1.0, .12 + .95 * s / rays)
                out.append(memo[k])
        return out


DECAL = S("decal", (1, 1, 1), wear=0)


class _Frame:
    def __init__(self, t, m):
        self.t, self.m = t, m

    def __enter__(self):
        self.t.stack.append(self.t.m)
        self.t.m = self.t.m @ self.m
        return self

    def __exit__(self, *a):
        self.t.m = self.t.stack.pop()


class _Warp:
    def __init__(self, t, fn):
        self.t, self.fn = t, fn

    def __enter__(self):
        self.t.warps.append((self.t.m.inverted(), self.t.m.copy(), self.fn))

    def __exit__(self, *a):
        self.t.warps.pop()


def _normal(w):
    n = V((0, 0, 0))
    for i in range(1, len(w) - 1):
        n += (w[i] - w[0]).cross(w[i + 1] - w[0])
    return n.normalized() if n.length > 1e-14 else V((0, 0, 1))


def _area(w):
    n = V((0, 0, 0))
    for i in range(1, len(w) - 1):
        n += (w[i] - w[0]).cross(w[i + 1] - w[0])
    return n.length / 2


def _convex(o):
    n = len(o)
    return all((o[i - 1][0] - o[i - 2][0]) * (o[i][1] - o[i - 1][1]) - (o[i - 1][1] - o[i - 2][1]) * (o[i][0] - o[i - 1][0]) > -1e-9 for i in range(n))


def _runs(ns):
    r, k = [], 0
    for n in ns:
        r.append(tuple(range(k, k + n)))
        k += n
    return r


def thin(ob, most):
    """reduces a far model to so many triangles (edges collapse); the near ones are built, not reduced"""
    n = triangles(ob)
    if n <= most:
        return ob
    md = ob.modifiers.new("thin", "DECIMATE")
    md.ratio = most / n
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    old, ob.data = ob.data, me
    me.name = old.name
    bpy.data.meshes.remove(old)
    if "custom_normal" in me.attributes:          # they belong to the faces before
        me.attributes.remove(me.attributes["custom_normal"])
    me.set_sharp_from_angle(angle=math.radians(40))
    return ob


def triangles(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)
