"""Mesh builder of the village and airfield kit (Blender; used by build_buildings.py and build_people.py).

Every model has at most two materials: M_Kit (all opaque surfaces, two texture arrays) and M_KitGlass (windows). What a face looks
like is in its vertices, so a whole building is one or two draw calls:
  UV0  texture position (1 = one tile of the slice)
  UV1  x = slice of the texture array (make_kit_textures.SLICES), y = tint: 0 none, 1..3 = colour of the instance (wall, roof, accent)
  UV2  x = height above the ground, y = distance below the eave (metres; 50 = no weathering): splash dirt and shade in the material
  colour  RGB = square root of the paint colour, A = baked shade
Axes: +X front, +Y left, +Z up, metres, origin on the ground. LODs are built, not reduced: the same function runs with k.lod = 0, 1, 2
and leaves out what cannot be seen from that distance.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from make_kit_textures import INDEX, SIGNS, SLICES, TILE  # noqa: E402

WALL, ROOF, ACC = 1, 2, 3
FAR = 50.0


class St:
    """surface style: slice, paint colour (linear), tint index"""
    def __init__(self, sl, col=(1, 1, 1), tint=0, dirt=True, scale=1.0, swap=False):
        self.sl, self.col, self.tint, self.dirt, self.scale, self.swap = sl, col, tint, dirt, scale, swap

    def but(self, **k):
        s = St(self.sl, self.col, self.tint, self.dirt, self.scale, self.swap)
        s.__dict__.update(k)
        return s


CLAP = St("clap", (0.75, 0.62, 0.40), WALL)
PLAST = St("plaster", (0.80, 0.66, 0.45), WALL)
BOARDW = St("boards", (0.55, 0.6, 0.55), WALL)
CORR = St("corr", (0.42, 0.16, 0.11), ROOF)
ZINC = St("corr", (0.52, 0.54, 0.55))
SHUT = St("boards", (0.10, 0.32, 0.30), ACC)
DOOR = St("boards", (0.16, 0.30, 0.28), ACC)
TRIM = St("smooth", (0.80, 0.78, 0.72))
WOOD = St("wood", (1, 1, 1))
WOODL = St("wood", (1.0, 1.0, 1.0))
CONC = St("concrete", (0.42, 0.41, 0.38))
BLOCK = St("block", (0.46, 0.44, 0.40))
STONE = St("stone", (1, 1, 1))
THATCH = St("thatch", (1, 1, 1))
METAL = St("smooth", (0.35, 0.36, 0.37))
DARKM = St("smooth", (0.05, 0.05, 0.055))
WHITE = St("smooth", (0.80, 0.80, 0.77))
RUST = St("rust", (0.45, 0.46, 0.46))
BLACK = St("smooth", (0.02, 0.02, 0.022))
INSIDE = St("smooth", (0.035, 0.030, 0.026), dirt=False)
CLOTH = St("cloth", (0.8, 0.8, 0.78), dirt=False)
GLASS = "GLASS"


class K:
    def __init__(self, name, lod=0, seed=1):
        self.name, self.lod = name, lod
        self.bm = bmesh.new()
        self.uv = [self.bm.loops.layers.uv.new(n) for n in ("UVMap", "UVSlice", "UVWear")]
        self.cl = self.bm.loops.layers.float_color.new("Col")
        self.shade, self.lit = self.bm.faces.layers.int.new("lit"), {}      # shade_as
        self.m = Matrix.Identity(4)
        self.stack = []
        self.eave = None                 # height of the eave for the shade under it
        self.base = 0.0
        self.ao = 1.0
        self.rnd = random.Random(seed)
        self.hulls, self.quiet = [], 0       # convex collision shapes (lists of points), only for LOD 0

    # ---- frame
    def push(self, x=0, y=0, z=0, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
        self.stack.append(self.m.copy())
        self.m = self.m @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(pitch), 4, "Y") \
            @ Matrix.Rotation(math.radians(roll), 4, "X") @ Matrix.Scale(scale, 4)
        return self

    def pop(self):
        self.m = self.stack.pop()

    # ---- collision
    def solid(self, pts):
        """convex collision shape around the points (own frame)"""
        if self.lod == 0 and not self.quiet:
            self.hulls.append([self.m @ Vector(p) for p in pts])

    def block(self, x0, x1, y0, y1, z0, z1):
        self.solid([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])

    def solids(self, most=48):
        """the shapes worth keeping: none inside another one, the largest first"""
        S = []
        for h in self.hulls:
            lo, hi = Vector([min(p[i] for p in h) for i in range(3)]), Vector([max(p[i] for p in h) for i in range(3)])
            S.append(((hi - lo).length, lo, hi, h, math.prod(max(0.01, v) for v in hi - lo)))
        S.sort(key=lambda s: -s[4])
        res = []
        for s in S:
            full = lambda q: len(q[3]) == 8 and all(min(abs(p[i] - q[1][i]), abs(p[i] - q[2][i])) < 0.002 for p in q[3] for i in range(3))      # noqa: E731
            if not any(full(q) and all(s[1][i] > q[1][i] - 0.03 and s[2][i] < q[2][i] + 0.03 for i in range(3)) for q in res):
                res.append(s)
        return [s[3] for s in sorted(res, key=lambda s: -s[0])[:most]]

    # ---- faces
    def shade_as(self, f, n):
        """the light falls on this face as if it looked to n (own frame): narrow edges that would flicker far away"""
        if f:
            self.lit[len(self.lit) + 1] = tuple((self.m.to_3x3() @ Vector(n)).normalized())
            f[self.shade] = len(self.lit)

    def poly(self, vs, st, uv=None, smooth=False, ao=None, grain=None, fall=None):
        """a flat face; vs counter-clockwise seen from outside. uv: explicit texture positions. grain: direction of the planks"""
        w = [self.m @ Vector(v) for v in vs]
        n = Vector((0, 0, 0))
        for i in range(1, len(w) - 1):
            n += (w[i] - w[0]).cross(w[i + 1] - w[0])
        if n.length < 1e-9:
            return None
        n.normalize()
        try:
            f = self.bm.faces.new([self.bm.verts.new(v) for v in w])
        except ValueError:
            return None
        f.smooth = smooth
        glass = st == GLASS
        f.material_index = 1 if glass else 0
        if glass:
            for i, l in enumerate(f.loops):
                l[self.uv[0]].uv = uv[i]
                l[self.uv[1]].uv = (self.rnd_pane, 0)
                l[self.uv[2]].uv = (FAR, FAR)
                l[self.cl] = (1, 1, 1, ao if ao is not None else self.ao)
            return f
        sl = INDEX[st.sl]
        if uv is None:
            if abs(n.z) > 0.95:
                t, b = Vector((1, 0, 0)), Vector((0, 1, 0))
            else:
                t = Vector((0, 0, 1)).cross(n).normalized()
                b = n.cross(t)
            if grain is not None:
                g = (self.m.to_3x3() @ Vector(grain)).normalized()
                g = g - n * g.dot(n)
                if g.length > 1e-3:
                    t = g.normalized()
                    b = n.cross(t)
            if st.swap:
                t, b = b, -t
            k = 1.0 / (TILE[st.sl] * st.scale)
            uv = [((v.dot(t)) * k + self.uo[0], (v.dot(b)) * k + self.uo[1]) for v in w]
        a = self.ao if ao is None else ao * self.ao
        c = tuple(math.sqrt(max(0.0, min(1.0, x))) for x in st.col)
        for i, l in enumerate(f.loops):
            l[self.uv[0]].uv = uv[i]
            l[self.uv[1]].uv = (sl, st.tint)
            z = w[i].z - self.base
            l[self.uv[2]].uv = ((max(0.0, z), max(0.0, self.eave - w[i].z) if self.eave is not None and w[i].z < self.eave + 0.05 else FAR) if st.dirt else (FAR, FAR))
            l[self.cl] = (*c, a * fall[i] if fall else a)
        return f

    uo = (0.0, 0.0)
    rnd_pane = 0.0
    crooked = 0.0                       # metres

    def box(self, x0, x1, y0, y1, z0, z1, st, top=True, bottom=False, ao=None, skip=""):
        """block; skip: sides to leave out, e.g. 'x-' """
        P = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        d = {"x-": (0, 1, 3, 2), "x+": (4, 6, 7, 5), "y-": (0, 4, 5, 1), "y+": (2, 3, 7, 6), "t": (1, 5, 7, 3), "b": (0, 2, 6, 4)}
        size = (x1 - x0, y1 - y0, z1 - z0)
        by = sorted(size)
        if (by[1] > 0.55 and by[2] > 0.7 and by[0] > 0.025) or (size[2] > 1.4 and min(size[0], size[1]) > 0.07) or (by[2] > 3.0 and by[1] > 0.12):
            self.block(x0, x1, y0, y1, z0, z1)
        g = None
        old = self.uo
        if st.sl == "wood":
            k = max(range(3), key=lambda i: size[i])
            g = tuple(1.0 if i == k else 0.0 for i in range(3))
            self.uo = (self.rnd.random(), self.rnd.random())
        if self.lod == 0 and (st.sl in ("concrete", "plaster", "block", "stone")) and not skip and top and by[0] > 0.10 and by[2] < 9:
            e = min(0.022, by[0] * 0.12)                            # broken edges: they catch the light
            ring = lambda m, z: [(x0 + m, y0 + m + e, z), (x0 + m + e, y0 + m, z), (x1 - m - e, y0 + m, z), (x1 - m, y0 + m + e, z),      # noqa: E731
                                 (x1 - m, y1 - m - e, z), (x1 - m - e, y1 - m, z), (x0 + m + e, y1 - m, z), (x0 + m, y1 - m - e, z)]
            A, B_, C_ = ring(0, z0), ring(0, z1 - e), ring(e, z1)
            for i in range(8):
                j = (i + 1) % 8
                self.poly([A[i], A[j], B_[j], B_[i]], st if i % 2 == 1 or st.sl != "smooth" else st.but(col=tuple(v * 0.70 + 0.02 for v in st.col), tint=0 if st.tint == 0 else st.tint), ao=ao, grain=g)      # edges worn by hands
                self.poly([B_[i], B_[j], C_[j], C_[i]], st, ao=ao)
            self.poly(C_, st, ao=ao)
            if bottom:
                self.poly(A[::-1], st, ao=ao)
            return
        if self.lod == 0 and st.sl in ("smooth", "wood") and not self.quiet and by[2] > 1.0 and 0.085 < by[0] and by[1] < 0.75:
            m = max(range(3), key=lambda i: size[i])                # posts and beams: planed edges along their length, worn there
            lo, hi, e = (x0, y0, z0), (x1, y1, z1), min(0.014, by[0] * 0.12)
            u, v = (m + 1) % 3, (m + 2) % 3
            worn = st.but(col=tuple(q * 0.62 + 0.03 for q in st.col)) if st.sl == "smooth" and st.tint == 0 else st

            def at(a_, b_, w_):
                q = [0.0, 0.0, 0.0]
                q[u], q[v], q[m] = a_, b_, w_
                return tuple(q)
            r = [(lo[u] + e, lo[v]), (hi[u] - e, lo[v]), (hi[u], lo[v] + e), (hi[u], hi[v] - e), (hi[u] - e, hi[v]), (lo[u] + e, hi[v]), (lo[u], hi[v] - e), (lo[u], lo[v] + e)]
            for i in range(8):
                (a1, b1), (a2, b2) = r[i], r[(i + 1) % 8]
                self.poly([at(a1, b1, lo[m]), at(a2, b2, lo[m]), at(a2, b2, hi[m]), at(a1, b1, hi[m])], worn if i % 2 else st, grain=g, ao=ao)
            names = (("x-", "x+"), ("y-", "y+"), ("b", "t"))[m]
            for w_, s, ring_ in ((lo[m], names[0], r[::-1]), (hi[m], names[1], r)):
                if s not in skip and not (s == "t" and not top) and not (s == "b" and not bottom):
                    self.poly([at(a1, b1, w_) for a1, b1 in ring_], st, grain=g, ao=ao)
            self.uo = old
            return
        for s, f in d.items():
            if s in skip or (s == "t" and not top) or (s == "b" and not bottom):
                continue
            self.poly([P[i] for i in f], st, grain=g, ao=ao)
        self.uo = old

    def beam(self, a, b, w, h, st, up=(0, 0, 1)):
        """a square bar from a to b"""
        a, b, up = Vector(a), Vector(b), Vector(up)
        d = (b - a).normalized()
        if abs(d.dot(up)) > 0.98:
            up = Vector((1, 0, 0))
        s = d.cross(up).normalized() * (w / 2)
        u = s.cross(d).normalized() * (h / 2)
        q = lambda p: [p - s - u, p + s - u, p + s + u, p - s + u]      # noqa: E731
        A, B = q(a), q(b)
        if (b - a).length > 1.4 and min(w, h) > 0.05 and abs(d.z) > 0.9:
            self.solid(A + B)
        for i in range(4):
            j = (i + 1) % 4
            self.poly([A[j], A[i], B[i], B[j]], st, grain=d)
        if self.lod == 0:
            self.poly(A, st)
            self.poly(B[::-1], st)

    def cyl(self, c, r0, r1, h, st, n=12, cap=True, bottom=False, axis="z", smooth=True, vscale=1.0, arc=1.0):
        n = max(5, int(n * (1.0, 0.6, 0.4)[self.lod])) if n > 5 else n
        cx, cy, cz = c

        def p(r, a, t):
            x, y = r * math.cos(a), r * math.sin(a)
            return {"z": (cx + x, cy + y, cz + t), "x": (cx + t, cy + x, cz + y), "y": (cx + y, cy + t, cz + x)}[axis]
        if (h > 1.2 and max(r0, r1) > 0.035) or max(r0, r1) > 0.4:
            self.solid([p(r, math.pi * (i + 0.5) / 4, t) for r, t in ((r0, 0), (max(r1, 0.01), h)) for i in range(8)])
        per = 2 * math.pi * max(r0, r1) / TILE.get(getattr(st, "sl", "smooth"), 2)
        hh = h / TILE.get(getattr(st, "sl", "smooth"), 2)
        for k in range(int(n * arc)):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            self.poly([p(r0, a0, 0), p(r0, a1, 0), p(r1, a1, h), p(r1, a0, h)][:4] if r1 > 1e-4 else [p(r0, a0, 0), p(r0, a1, 0), p(0, 0, h)], st,
                      [(k / n * per, 0), ((k + 1) / n * per, 0), ((k + 1) / n * per, hh), (k / n * per, hh)][:4 if r1 > 1e-4 else 3], smooth)
        if cap and r1 > 1e-4:
            self.poly([p(r1, 2 * math.pi * k / n, h) for k in range(n)], st)
        if bottom:
            self.poly([p(r0, -2 * math.pi * k / n, 0) for k in range(n)], st)

    def lathe(self, c, prof, st, n=14):
        """turned body from (radius, height) pairs"""
        if max(p[0] for p in prof) > 0.4:
            self.solid([(c[0] + max(r, 0.01) * math.cos(math.pi * (i + 0.5) / 4), c[1] + max(r, 0.01) * math.sin(math.pi * (i + 0.5) / 4), c[2] + z) for r, z in prof for i in range(8)])
        self.quiet += 1
        for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
            if r0 < 1e-4:                    # closed at the bottom: rarely seen
                continue
            self.cyl((c[0], c[1], c[2] + z0), r0, r1, z1 - z0, st, n, cap=False)
        self.quiet -= 1

    def loft(self, rings, st, smooth=True, close=True, uvk=None, ends=(False, False)):
        """rings: lists of points of equal length; faces between neighbours"""
        T = TILE[st.sl]
        run = [0.0]
        for a, b in zip(rings[:-1], rings[1:]):
            run.append(run[-1] + max((Vector(p) - Vector(q)).length for p, q in zip(a, b)) / T)
        m = len(rings[0])
        span = [max(p[i] for r in rings for p in r) - min(p[i] for r in rings for p in r) for i in range(3)]
        if max(span) > 1.5 and min(span) > 0.3:                 # hull of a boat, body of a car: in three pieces
            cut = sorted({round(i * (len(rings) - 1) / 3) for i in range(4)})
            for a, b in zip(cut[:-1], cut[1:]):
                self.solid([p for r in rings[a:b + 1] for p in r])
        for i in range(len(rings) - 1):
            A, B = rings[i], rings[i + 1]
            s = 0.0
            for j in range(m if close else m - 1):
                k = (j + 1) % m
                d = max((Vector(A[j]) - Vector(A[k])).length, (Vector(B[j]) - Vector(B[k])).length) / T
                self.poly([A[j], A[k], B[k], B[j]], st, [(run[i], s), (run[i], s + d), (run[i + 1], s + d), (run[i + 1], s)], smooth)
                s += d
        if ends[0]:
            self.poly(list(reversed(rings[0])), st)
        if ends[1]:
            self.poly(rings[-1], st)

    def sheet(self, pts, th, st, under=None, edge=None, grain=None):
        """roof plane with a thickness; pts counter-clockwise from above"""
        a_, b_ = Vector(pts[0]), Vector(pts[-1])        # the hip end of a roof has three corners
        rows = int((b_ - a_).length / 2.1) if self.lod == 0 and st != GLASS and st.sl == "corr" and grain is None else 0
        if rows > 1:                                    # rows of sheets, each lies on the one below it
            c_, d_ = Vector(pts[1]), Vector(pts[2])
            up_ = (c_ - a_).cross(b_ - a_).normalized() * 0.022
            if up_.z < 0:
                up_ = -up_
            old = self.uo
            out_ = ((a_ - b_) if len(pts) > 3 else ((a_ + c_) * 0.5 - b_)).normalized() * 0.055      # the wavy end of the sheets over the gutter
            m_, un_ = max(2, int((c_ - a_).length / 0.062)), up_.normalized()
            wave = [a_.lerp(c_, i / m_) + up_ + un_ * (0.011 if i % 2 else -0.011) for i in range(m_ + 1)]
            for p_, q_ in zip(wave[:-1], wave[1:]):
                self.poly([p_ + out_, q_ + out_, q_, p_], st, ao=0.95)
                self.poly([p_ + out_ - un_ * 0.006, q_ + out_ - un_ * 0.006, q_ + out_, p_ + out_], st.but(sl="smooth"), ao=0.7)
            tilt = 0.0
            for r_ in range(rows):
                tilt, was = self.rnd.uniform(-0.010, 0.022), tilt                 # no sheet lies quite like the next
                t0, t1 = r_ / rows, (r_ + 1) / rows
                lo = [a_.lerp(b_, t0) + up_ * (1 + max(0, tilt) * 40), c_.lerp(d_, t0) + up_ * (1 + max(0, -tilt) * 40)]
                self.uo = (old[0], self.rnd.random())
                self.poly([lo[0], lo[1], c_.lerp(d_, t1), *([a_.lerp(b_, t1)] if len(pts) > 3 or t1 < 1 else [])], st)
                self.poly([lo[0] - up_ * 1.6, lo[1] - up_ * 1.6, lo[1], lo[0]], st, ao=0.85)            # hardly darker: a black edge breaks into dashes from afar
            self.uo = old
        else:
            self.poly(pts, st, grain=grain)
        self.solid([(p[0], p[1], p[2] - t) for p in pts for t in (0, max(th, 0.12))])
        if self.lod == 2:
            self.poly(list(reversed(pts)), under or st, ao=0.45)
            return
        v = [Vector(p) for p in pts]
        low = [p - Vector((0, 0, th)) for p in v]
        self.poly(list(reversed(low)), under or st, ao=0.45)
        for i in range(len(v)):
            j = (i + 1) % len(v)
            self.poly([low[i], low[j], v[j], v[i]], edge or st)

    def sign(self, name, w, h, x=0, y=0, z=0, both=False):
        """board facing +x"""
        u0, v0, u1, v1 = SIGNS[name]
        st = St("signs", dirt=False)
        self.box(x - 0.04, x - 0.002, y - w / 2, y + w / 2, z, z + h, WHITE.but(col=(0.25, 0.2, 0.15), dirt=False))
        self.poly([(x, y - w / 2, z), (x, y + w / 2, z), (x, y + w / 2, z + h), (x, y - w / 2, z + h)], st, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        if both:
            self.poly([(x - 0.045, y + w / 2, z), (x - 0.045, y - w / 2, z), (x - 0.045, y - w / 2, z + h), (x - 0.045, y + w / 2, z + h)], st, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])

    # ---- walls with openings
    def wall(self, p0, p1, z0, z1, st, ops=(), reveal=0.16, trim=TRIM, shut=SHUT, corner=None):
        """from p0 to p1 (x, y), outside on the right hand. ops: dicts u (centre from p0), z, w, h, kind
        (window, door, open, shop, louvre, garage), s = shutters: 0 none, 1 open, 2 one half closed, 3 closed"""
        p0, p1 = Vector((p0[0], p0[1])), Vector((p1[0], p1[1]))
        d = (p1 - p0)
        L = d.length
        d.normalize()
        n = Vector((d.y, -d.x))

        def P(u, z, o=0.0):
            q = p0 + d * u + n * o
            return (q.x, q.y, z)

        def rect(u0, u1, a, b, s, o=0.0, **k):
            return self.poly([P(u0, a, o), P(u1, a, o), P(u1, b, o), P(u0, b, o)], s, **k)

        def bar(u0, u1, a, b, o0, o1, s, **k):
            """block on the wall between the depths o0 (in) and o1 (out)"""
            if self.lod == 2:
                return rect(u0, u1, a, b, s, o1)
            F = [P(u0, a, o1), P(u1, a, o1), P(u1, b, o1), P(u0, b, o1)]
            B = [P(u0, a, o0), P(u1, a, o0), P(u1, b, o0), P(u0, b, o0)]
            g = (d.x, d.y, 0) if (u1 - u0) > (b - a) else (0, 0, 1)
            gr = g if s.sl == "wood" else None
            self.poly(F, s, grain=gr, **k)
            for i in range(4):
                j = (i + 1) % 4
                if self.lod and i == 0:
                    continue
                self.poly([B[i], B[j], F[j], F[i]], s, grain=gr, **k)

        ops = [dict(o) for o in ops]
        gate = next((o for o in ops if o.get("kind") == "none"), None)                  # an opening one can drive through
        for u0, u1, a, b in [(0, L, z0, z1)] if gate is None else [(0, gate["u"] - gate["w"] / 2, z0, z1), (gate["u"] + gate["w"] / 2, L, z0, z1),
                                                                   (0, L, gate["z"] + gate["h"], z1)]:
            if u1 - u0 > 0.1 and b - a > 0.1:
                self.solid([P(u, z, o) for u in (u0, u1) for z in (a, b) for o in (0.0, -0.2)])
        if self.lod < 2:
            us = sorted({0.0, L} | {o["u"] + s * o["w"] / 2 for o in ops for s in (-1, 1)})
            zs = sorted({z0, z1} | {v for o in ops for v in (o["z"], o["z"] + o["h"])})
            hole = lambda u, z: any(abs(u - o["u"]) < o["w"] / 2 and o["z"] < z < o["z"] + o["h"] for o in ops)      # noqa: E731
            for a, b in zip(zs[:-1], zs[1:]):
                if b - a < 1e-6:
                    continue
                run = None
                sills = [o for o in ops if o.get("kind", "window") in ("window", "shop", "louvre") and abs(o["z"] - b) < 1e-3 and b - a > 0.3]
                for u0, u1 in zip(us[:-1], us[1:]):
                    if self.lod == 0 and any(abs((u0 + u1) / 2 - o["u"]) < o["w"] / 2 for o in sills) and not hole((u0 + u1) / 2, (a + b) / 2):
                        if run is not None:
                            rect(run, u0, a, b, st)
                            run = None
                        m_ = max(a, b - 0.75)             # dirt that runs down from the sill
                        if m_ > a + 1e-3:
                            rect(u0, u1, a, m_, st)
                        rect(u0, u1, m_, b, st, fall=(1.0, 1.0, 0.56, 0.56))
                        continue
                    if hole((u0 + u1) / 2, (a + b) / 2):
                        if run is not None:
                            rect(run, u0, a, b, st)
                        run = None
                    elif run is None:
                        run = u0
                if run is not None:
                    rect(run, L, a, b, st)
            if self.lod == 0 and st.sl == "plaster" and st.dirt and L > 1.5:
                bare = St("concrete", (0.40, 0.35, 0.28))      # corners rubbed off (both walls of a corner get the same ones), render fallen from the foot of the wall
                for end, q in ((0.0, p0), (L, p1)):
                    c_ = random.Random(round(q.x * 20) * 7919 + round(q.y * 20))
                    s_ = 1 if end == 0 else -1
                    for _ in range(4):
                        z, h_, w_ = z0 + 0.1 + (z1 - z0 - 0.3) * c_.random() ** 1.7, c_.uniform(0.05, 0.22), c_.uniform(0.010, 0.026)
                        f_ = [(0, -h_)] + [(w_ * (1 - abs(v)) ** 0.5 * c_.uniform(0.45, 1.1), v * h_) for v in (-0.75, -0.45, -0.2, 0.1, 0.4, 0.7)] + [(0, h_)]
                        t_ = [P(end + s_ * u, min(z1, max(z0, z + v)), 0.003) for u, v in f_]
                        self.poly(t_ if s_ > 0 else t_[::-1], bare)
                c_ = random.Random(round((p0.x + p1.y) * 31 + (p0.y - p1.x) * 17))
                for _ in range(int(L / 3.2) + 1):
                    u, w_, h_ = c_.uniform(0.5, L - 0.5), c_.uniform(0.14, 0.42), c_.uniform(0.10, 0.30)
                    if any(abs(u - o["u"]) < o["w"] / 2 + w_ + 0.15 and o["z"] < z0 + 1.0 for o in ops):
                        continue
                    m_ = 16                               # rises from the foot of the wall with a ragged upper edge; render breaks off in flakes
                    t_ = [math.sin(math.pi * q_ / m_) ** 0.45 * h_ * c_.uniform(0.62, 1.15) for q_ in range(m_ + 1)]
                    x_ = [u - w_ + 2 * w_ * (q_ + (c_.uniform(-0.3, 0.3) if 0 < q_ < m_ else 0)) / m_ for q_ in range(m_ + 1)]
                    for d_, o_, s_ in ((0.012, 0.0025, St("concrete", (0.22, 0.19, 0.15))), (0.0, 0.005, bare)):      # the broken edge in shade, the bare wall
                        for q_ in range(m_):
                            self.poly([P(x_[q_], z0 + 0.002, o_), P(x_[q_ + 1], z0 + 0.002, o_), P(x_[q_ + 1], z0 + 0.002 + t_[q_ + 1] + d_ * (0 < q_ + 1 < m_), o_), P(x_[q_], z0 + 0.002 + t_[q_] + d_ * (q_ > 0), o_)], s_)
        else:
            rect(0, L, z0, z1, st)
        for o in ops:
            u, z, w, h, kind, sh = o["u"], o["z"], o["w"], o["h"], o.get("kind", "window"), o.get("s", 0)
            a, b, c, e = u - w / 2, u + w / 2, z, z + h
            if kind == "window" and sh == 1:              # not every window alike; by its place, so that every LOD agrees
                d_ = (abs(p0.x * 3.7 + p0.y * 5.3 + u * 7.9 + z * 11.3) * 1.618) % 1.0
                sh = 1 if d_ < 0.62 else 2 if d_ < 0.84 else 3 if d_ < 0.93 else 0
            r = 0.0 if self.lod == 2 else reveal
            self.rnd_pane = self.rnd.random() if kind == "window" else (o.get("pane", 2.0) if kind == "shop" else self.rnd.random())
            if self.lod < 2:
                self.poly([P(a, c), P(b, c), P(b, c, -r), P(a, c, -r)], trim, ao=0.8)
                self.poly([P(b, e), P(a, e), P(a, e, -r), P(b, e, -r)], trim, ao=0.45)
                self.poly([P(a, e), P(a, c), P(a, c, -r), P(a, e, -r)], trim, ao=0.65)
                self.poly([P(b, c), P(b, e), P(b, e, -r), P(b, c, -r)], trim, ao=0.65)
            lift = 0.02 if self.lod == 2 else -r
            if kind in ("window", "shop"):
                if sh == 3:
                    rect(a, b, c, e, shut, lift)
                else:
                    self.poly([P(a, c, lift), P(b, c, lift), P(b, e, lift), P(a, e, lift)], GLASS, [(0, 0), (1, 0), (1, 1), (0, 1)])
                    if self.lod == 0:
                        fw = 0.05
                        for q in ((a, a + fw, c, e), (b - fw, b, c, e), (a, b, c, c + fw), (a, b, e - fw, e)):
                            bar(*q, -r, -r + 0.05, trim)
                        nv, nh = (max(1, round(w / 0.9)), 1) if kind == "shop" else (1 if w < 0.7 else 2, o.get("nh", 2))
                        for i in range(1, nv):
                            m_ = a + w * i / nv
                            bar(m_ - 0.022, m_ + 0.022, c, e, -r, -r + 0.045, trim)
                        for i in range(1, nh):
                            m_ = c + h * i / nh
                            bar(a, b, m_ - 0.016, m_ + 0.016, -r, -r + 0.04, trim)
                    elif self.lod == 1 and w > 0.7:
                        rect(u - 0.03, u + 0.03, c, e, trim, -r + 0.03)
            elif kind == "door":
                was = self.uo                             # every door with its own flaked paint
                self.uo = (was[0], self.rnd.random())
                rect(a, b, c, e, o.get("leaf", DOOR), lift)
                if self.lod == 0:
                    for q in ((a + 0.08, b - 0.08, c + 0.15, c + h * 0.42), (a + 0.08, b - 0.08, c + h * 0.5, c + h * 0.93)):
                        bar(q[0], q[1], q[2], q[3], -r, -r + 0.025, o.get("leaf", DOOR), ao=0.9)
                    bar(b - 0.13, b - 0.09, c + h * 0.44, c + h * 0.5, -r, -r + 0.07, METAL)
                self.uo = was
            elif kind == "open":
                if self.lod == 2:
                    rect(a, b, c, e, St("smooth", (0.10, 0.085, 0.065), dirt=False), lift)
                else:                                 # a room behind it: floor, walls, ceiling, a door and a picture at the back
                    D_, m_, zt = o.get("deep", 2.4), 0.5, e + 0.25
                    A_, B_, fl, wl = max(0.25, a - m_), min(L - 0.25, b + m_), St("wood", dirt=False), St("plaster", o.get("room", (0.62, 0.52, 0.36)), dirt=False)
                    self.poly([P(A_, c + 0.005, -r), P(B_, c + 0.005, -r), P(B_, c + 0.005, -D_), P(A_, c + 0.005, -D_)], fl, ao=0.6)
                    self.poly([P(A_, zt, -D_), P(B_, zt, -D_), P(B_, zt, -r), P(A_, zt, -r)], wl, ao=0.35)
                    rect(A_, B_, c, zt, wl, -D_, ao=0.5)
                    self.poly([P(A_, c, -r), P(A_, c, -D_), P(A_, zt, -D_), P(A_, zt, -r)], wl, ao=0.45)
                    self.poly([P(B_, c, -D_), P(B_, c, -r), P(B_, zt, -r), P(B_, zt, -D_)], wl, ao=0.45)
                    for u0, u1 in ((A_, a), (b, B_)):     # inside of the outer wall
                        self.poly([P(u1, c, -r), P(u0, c, -r), P(u0, zt, -r), P(u1, zt, -r)], wl, ao=0.35)
                    self.poly([P(b, e, -r), P(a, e, -r), P(a, zt, -r), P(b, zt, -r)], wl, ao=0.35)
                    rect(A_, B_, c, c + 0.9, St("smooth", (0.16, 0.24, 0.22), dirt=False), -D_ + 0.01, ao=0.6)      # dado
                    m_ = A_ + (B_ - A_) * 0.68
                    rect(m_ - 0.46, m_ + 0.46, c, min(c + 2.1, e - 0.05), St("smooth", (0.55, 0.50, 0.40), dirt=False), -D_ + 0.02, ao=0.6)
                    rect(m_ - 0.39, m_ + 0.39, c, min(c + 2.03, e - 0.12), St("boards", (0.18, 0.12, 0.07), dirt=False), -D_ + 0.03, ao=0.6)
                    m_ = A_ + (B_ - A_) * 0.24
                    rect(m_ - 0.30, m_ + 0.30, c + 1.25, c + 1.75, St("wood", dirt=False), -D_ + 0.02, ao=0.6)
                    rect(m_ - 0.25, m_ + 0.25, c + 1.30, c + 1.70, St("smooth", (0.10, 0.30, 0.38), dirt=False), -D_ + 0.03, ao=0.7)
                if self.lod == 0 and o.get("leaf"):   # the leaf stands open against the wall
                    bar(a - w * 0.95, a - 0.03, c, e, 0.03, 0.08, o["leaf"])
            elif kind == "louvre":
                rect(a, b, c, e, shut, lift, ao=0.35)
                if self.lod == 0:
                    m_ = int(h / 0.09)
                    for i in range(m_):
                        q = c + h * i / m_
                        self.poly([P(a, q, -0.01), P(b, q, -0.01), P(b, q + 0.07, -r * 0.8), P(a, q + 0.07, -r * 0.8)], shut)
            elif kind == "garage":
                rect(a, b, c, e, o.get("leaf", St("box", (0.5, 0.52, 0.52), swap=True)), lift, ao=0.9)
            # casing, sill, shutters outside
            if o.get("casing", True) and kind != "garage":
                t = o.get("t", 0.10)
                if self.lod < 2:
                    bar(a - t, a, c, e + t, 0, 0.03, trim)
                    bar(b, b + t, c, e + t, 0, 0.03, trim)
                    bar(a - t, b + t, e, e + t * 1.15, 0, 0.045, trim)
                    if kind in ("window", "shop", "louvre"):
                        bar(a - t - 0.03, b + t + 0.03, c - 0.07, c, 0, 0.09, trim)
                else:
                    rect(a - t, b + t, c - t, e + t, trim, 0.01)
            if sh in (1, 2) and kind == "window":
                sw = w / 2
                t = o.get("t", 0.10)
                for side in (-1, 1):
                    if sh == 2 and side == 1 and self.lod < 2:              # this half is closed in front of the pane
                        bar(u, b, c, e, -0.03, 0.01, shut)
                        continue
                    s0, s1 = (a - t - sw, a - t) if side < 0 else (b + t, b + t + sw)
                    s0, s1 = max(s0, 0.02), min(s1, L - 0.02)
                    if self.lod == 0:
                        fr = 0.06
                        bar(s0, s0 + fr, c, e, 0.02, 0.06, shut)
                        bar(s1 - fr, s1, c, e, 0.02, 0.06, shut)
                        for q in (c, c + h / 2 - fr / 2, e - fr):
                            bar(s0 + fr, s1 - fr, q, q + fr, 0.02, 0.055, shut)
                        rect(s0, s1, c, e, shut, 0.022, ao=0.5)
                        m_ = int(h / 0.085)
                        for i in range(m_):
                            q = c + h * i / m_
                            if q < c + fr or q > e - fr * 1.6 or abs(q - c - h / 2) < fr:
                                continue
                            self.poly([P(s0 + fr, q, 0.052), P(s1 - fr, q, 0.052), P(s1 - fr, q + 0.075, 0.026), P(s0 + fr, q + 0.075, 0.026)], shut)
                    else:
                        bar(s0, s1, c, e, 0, 0.04, shut)
        if corner is not None and self.lod < 2:
            bar(0, 0.11, z0, z1, 0, 0.03, corner)
            bar(L - 0.11, L, z0, z1, 0, 0.03, corner)

    def body(self, x0, x1, y0, y1, z0, z1, st, ops=None, **k):
        """four walls; ops: {"x+": [...], "y+": ..., "x-": ..., "y-": ...}, u counted from the left end seen from outside"""
        ops = ops or {}
        self.block(x0, x1, y0, y1, z0, z1)
        self.quiet += 1
        for s, a, b in (("x+", (x1, y0), (x1, y1)), ("y+", (x1, y1), (x0, y1)), ("x-", (x0, y1), (x0, y0)), ("y-", (x0, y0), (x1, y0))):
            self.wall(a, b, z0, z1, st, ops.get(s, ()), **k)
        self.quiet -= 1

    # ---- roofs
    def gable(self, x0, x1, y0, y1, ze, zr, st, wall, over=0.45, end=0.35, th=0.05, axis="x", fascia=TRIM, rafters=True, gutter=True, wall_ends=True, vent=True):
        """ridge along x (or y); walls are x0..x1, y0..y1"""
        if axis == "y":
            self.push(yaw=90)
            self.gable(y0, y1, -x1, -x0, ze, zr, st, wall, over, end, th, "x", fascia, rafters, gutter, wall_ends, vent)
            self.pop()
            return
        ym, half = (y0 + y1) / 2, (y1 - y0) / 2
        k = (zr - ze) / half
        X0, X1 = x0 - end, x1 + end
        zl = ze - over * k + 0.03
        ev, self.eave = self.eave, None
        for s in (-1, 1):
            E, R = ym + s * (half + over), ym
            pts = [(X0, E, zl), (X1, E, zl), (X1, R, zr + 0.03), (X0, R, zr + 0.03)]
            self.sheet(pts if s < 0 else [pts[1], pts[0], pts[3], pts[2]], th, st, under=WOOD)
            if self.lod < 2:
                f0, f1 = sorted((E - s * 0.03, E))
                self.box(X0, X1, f0, f1, zl - th - 0.13, zl - th + 0.02, fascia)
                for X in (X0, X1 - 0.03):                                   # barge boards
                    self.sheet_bar((X, E, zl - th), (X, R, zr + 0.03 - th), 0.03, 0.15, fascia)
            if self.lod == 0 and rafters:
                m = max(2, int((x1 - x0) / 0.75))
                for i in range(m + 1):
                    x = x0 + 0.04 + (x1 - x0 - 0.08) * i / m
                    self.beam((x, ym + s * (half - 0.05), ze + 0.05 * k - th - 0.02), (x, E - s * 0.05, zl + 0.05 * k - th - 0.06), 0.05, 0.10, WOOD)
            if gutter and self.lod < 2:
                self.gutter((X0 + 0.02, E + s * 0.06, zl - 0.05), (X1 - 0.02, E + s * 0.06, zl - 0.05))
                if self.lod == 0:
                    self.pipe([(x0 + 0.08, E + s * 0.06, zl - 0.1), (x0 + 0.08, ym + s * (half + 0.06), zl - 0.1 - over * 0.7), (x0 + 0.08, ym + s * (half + 0.06), self.base + 0.15)], 0.035, WHITE)
        if self.lod < 2:
            for s in (-1, 1):                                               # ridge cap
                a = [(X0, ym + s * 0.16, zr + 0.055 - 0.16 * k), (X1, ym + s * 0.16, zr + 0.055 - 0.16 * k), (X1, ym, zr + 0.06), (X0, ym, zr + 0.06)]
                self.poly(a if s < 0 else [a[1], a[0], a[3], a[2]], st.but(sl="smooth"))
        self.eave = ev
        if wall_ends:
            for X, s in ((x1, 1), (x0, -1)):
                t = [(X, y0, ze), (X, y1, ze), (X, ym, zr - 0.02)]
                self.poly(t if s > 0 else [t[1], t[0], t[2]], wall)
                if vent and self.lod < 2 and zr - ze > 1.0:
                    self.push(X, ym, ze + (zr - ze) * 0.42, 0 if s > 0 else 180)
                    self.box(0, 0.03, -0.27, 0.27, -0.27, 0.27, TRIM)
                    self.poly([(0.035, -0.2, -0.2), (0.035, 0.2, -0.2), (0.035, 0.2, 0.2), (0.035, -0.2, 0.2)], SHUT, ao=0.4)
                    self.pop()

    def sheet_bar(self, a, b, w, h, st):
        """plank standing under the line a-b (barge board): width w along x, height h downwards"""
        a, b = Vector(a), Vector(b)
        dx, dz = Vector((w, 0, 0)), Vector((0, 0, -h))
        A = [a + dz, a + dz + dx, a + dx, a]
        B = [b + dz, b + dz + dx, b + dx, b]
        if (b - a).y < 0:
            A, B = B, A
        for i in range(4):
            j = (i + 1) % 4
            self.poly([A[j], A[i], B[i], B[j]], st)

    def hip(self, x0, x1, y0, y1, ze, zr, st, over=0.5, th=0.05, fascia=TRIM, rafters=True, gutter=True, flat=0.0):
        """hip roof on the walls x0..x1, y0..y1; the eave edge lies lower by the overhang"""
        half = min(x1 - x0, y1 - y0) / 2
        k = (zr - ze) / half
        X0, X1, Y0, Y1, z = x0 - over, x1 + over, y0 - over, y1 + over, ze - over * k + 0.03
        r = half + over - flat
        wide = (X1 - X0) >= (Y1 - Y0)
        zt = z + k * r
        A, B = ((X0 + r, Y0 + r), (X1 - r, Y1 - r))
        q = [(X0, Y0, z), (X1, Y0, z), (X1, Y1, z), (X0, Y1, z)]
        t = [(A[0], A[1], zt), (B[0], A[1], zt), (B[0], B[1], zt), (A[0], B[1], zt)]
        ev, self.eave = self.eave, None
        for i in range(4):
            j = (i + 1) % 4
            pts = [q[i], q[j]] + ([t[j], t[i]] if (Vector(t[i]) - Vector(t[j])).length > 0.02 else [t[i]])
            self.sheet(pts, th, st, under=WOOD)
            if self.lod < 2 and st.sl != "thatch":
                self.beam(tuple(Vector(q[i]) + Vector((0, 0, 0.02))), tuple(Vector(t[i]) + Vector((0, 0, 0.02))), 0.16, 0.03, st.but(sl="smooth"))      # hip cap
        if self.lod < 2:
            if wide and B[0] - A[0] > 0.05 or not wide and B[1] - A[1] > 0.05:
                self.beam((A[0], A[1], zt + 0.02), (B[0], B[1], zt + 0.02) if flat == 0 else (B[0], A[1], zt + 0.02), 0.22, 0.03, st if st.sl == "thatch" else st.but(sl="smooth"))
            for a, b in (((X0, X1), (Y0, Y0 + 0.03)), ((X0, X1), (Y1 - 0.03, Y1)), ((X0, X0 + 0.03), (Y0, Y1)), ((X1 - 0.03, X1), (Y0, Y1))):
                self.box(*a, *b, z - th - 0.13, z - th + 0.02, fascia)
        if self.lod == 0 and rafters:
            for ax, lo, hi, e0, e1 in (("y", x0, x1, y0, y1), ("x", y0, y1, x0, x1)):
                m = max(2, int((hi - lo) / 0.8))
                for i in range(m + 1):
                    v = lo + 0.04 + (hi - lo - 0.08) * i / m
                    for e, s in ((e0, -1), (e1, 1)):
                        a, b = (v, e - s * 0.05, ze + 0.05 * k - th - 0.02), (v, e + s * (over - 0.05), z + 0.05 * k - th - 0.06)
                        if ax == "x":
                            a, b = (a[1], a[0], a[2]), (b[1], b[0], b[2])
                        self.beam(a, b, 0.05, 0.10, WOOD)
        if gutter and self.lod < 2:
            self.gutter((X1 + 0.06, Y0, z - 0.05), (X1 + 0.06, Y1, z - 0.05))
            self.gutter((X0 - 0.06, Y1, z - 0.05), (X0 - 0.06, Y0, z - 0.05))
            if self.lod == 0:
                self.pipe([(X0 - 0.06, Y0 + 0.1, z - 0.1), (x0 - 0.06, y0 + 0.1, z - 0.1 - over * 0.8), (x0 - 0.06, y0 + 0.1, self.base + 0.15)], 0.035, WHITE)
        self.eave = ev

    def lean(self, x0, x1, y0, y1, z0, z1, st, th=0.05, fascia=TRIM, rafters=True):
        """roof falling towards +x: height z0 at x0 (wall), z1 at x1"""
        ev, self.eave = self.eave, None
        self.sheet([(x0, y0, z0), (x1, y0, z1), (x1, y1, z1), (x0, y1, z0)], th, st, under=WOOD, grain=(0, 1, 0))
        if self.lod < 2:
            self.box(x1 - 0.03, x1, y0, y1, z1 - th - 0.12, z1 - th + 0.02, fascia)
        if self.lod == 0 and rafters:
            m = max(2, int((y1 - y0) / 0.8))
            for i in range(m + 1):
                y = y0 + 0.05 + (y1 - y0 - 0.1) * i / m
                self.beam((x0, y, z0 - th - 0.04), (x1 - 0.05, y, z1 - th - 0.04), 0.05, 0.09, WOOD)
        self.eave = ev

    # ---- parts
    def gutter(self, a, b, st=None):
        st = st or WHITE.but(dirt=False)
        a, b = Vector(a), Vector(b)
        s = (b - a).normalized().cross(Vector((0, 0, 1))) * 0.055
        if self.lod:
            self.beam(a, b, 0.1, 0.07, st)
            return
        prof = [(-1, 0.0), (-0.75, -0.055), (0, -0.08), (0.75, -0.055), (1, 0.0)]
        A = [a + s * u + Vector((0, 0, v)) for u, v in prof]
        B = [b + s * u + Vector((0, 0, v)) for u, v in prof]
        for i in range(4):
            self.poly([A[i], A[i + 1], B[i + 1], B[i]], st, smooth=True)
            self.poly([A[i + 1], A[i], B[i], B[i + 1]], st, ao=0.4)

    def pipe(self, pts, r, st, n=6):
        n = 4 if self.lod else n
        for a, b in zip(pts[:-1], pts[1:]):
            a, b = Vector(a), Vector(b)
            d = (b - a).normalized()
            u = d.cross(Vector((0.31, 0.17, 0.93))).normalized()
            v = d.cross(u)
            R = [[p + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r for i in range(n)] for p in (a, b)]
            for i in range(n):
                j = (i + 1) % n
                self.poly([R[0][i], R[0][j], R[1][j], R[1][i]], st, smooth=True)

    def cable(self, a, b, sag=0.4, r=0.012, st=BLACK, n=6):
        if self.lod == 2:
            return
        n = 3 if self.lod else n
        a, b = Vector(a), Vector(b)
        pts = [a.lerp(b, i / n) - Vector((0, 0, sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]
        self.pipe(pts, r, st, 3)

    def rail(self, a, b, z, st=TRIM, h=0.95, gap=0.14, thick=0.035, cross=False):
        """railing with balusters between two points"""
        a, b = Vector((a[0], a[1], z)), Vector((b[0], b[1], z))
        L = (b - a).length
        if L < 0.15:
            return
        up = Vector((0, 0, 1))
        self.beam(a + up * h, b + up * h, 0.07, 0.05, st)
        if self.lod == 2:
            return
        self.beam(a + up * 0.12, b + up * 0.12, 0.05, 0.05, st)
        if self.lod == 0:
            if cross:
                m = max(1, round(L / 1.1))
                for i in range(m):
                    p, q = a.lerp(b, i / m), a.lerp(b, (i + 1) / m)
                    self.beam(p + up * 0.14, q + up * (h - 0.03), 0.03, 0.045, st)
                    self.beam(p + up * (h - 0.03), q + up * 0.14, 0.03, 0.045, st)
            else:
                m = max(2, round(L / gap))
                d = (b - a).normalized()
                s = d.cross(up) * (thick / 2)
                e = d * (thick / 2)
                for i in range(1, m):
                    p = a.lerp(b, i / m)
                    c = [p - s - e, p + s - e, p + s + e, p - s + e]
                    for u in range(4):
                        w = (u + 1) % 4
                        f = self.poly([c[u] + up * 0.14, c[w] + up * 0.14, c[w] + up * (h - 0.02), c[u] + up * (h - 0.02)], st)
                        if u in (0, 2):             # seen along the railing: the narrow side as bright as the front that looks away from the house
                            out = s if (self.m.to_3x3() @ s).dot(self.m @ a.lerp(b, 0.5)) > 0 else -s
                            self.shade_as(f, out)
        else:
            m = max(1, round(L / 0.5))
            for i in range(1, m):
                p = a.lerp(b, i / m)
                self.beam(p + up * 0.14, p + up * h, 0.05, 0.05, st)

    def bracket(self, x, y, z, dirs, st=TRIM, s=0.42):
        """gingerbread corner pieces at a post under a beam; dirs: list of (dx, dy)"""
        if self.lod:
            return
        for dx, dy in dirs:
            n = 5
            arc = [(s * (1 - math.sin(math.pi / 2 * i / n)), s * (1 - math.cos(math.pi / 2 * i / n))) for i in range(n + 1)]
            nx, ny = -dy * 0.02, dx * 0.02
            for sgn in (1, -1):
                pts = [(x + nx * sgn, y + ny * sgn, z)] + [(x + dx * (s - u) + nx * sgn, y + dy * (s - u) + ny * sgn, z - v) for u, v in arc]
                # corner at the post, along the beam and down the post, with a hollow curve
                pts = [(x + nx * sgn, y + ny * sgn, z), (x + dx * s + nx * sgn, y + dy * s + ny * sgn, z)] + \
                      [(x + dx * s * (1 - math.sin(t)) + nx * sgn, y + dy * s * (1 - math.sin(t)) + ny * sgn, z - s * (1 - math.cos(t))) for t in [math.pi / 2 * i / n for i in range(1, n + 1)]]
                self.poly(pts if sgn < 0 else list(reversed(pts)), st)

    def steps(self, x, y, w, z, st=CONC, run=0.28, rise=0.18, side=None):
        """steps from the ground (z = 0) up to z, descending towards +x"""
        m = max(1, round(z / rise))
        for i in range(m):
            self.box(x + i * run, x + (i + 1) * run, y - w / 2, y + w / 2, -0.5, z * (m - i) / (m + 0.0) - z / m * 0.0, st, skip="x-" if i else "")
        if side and self.lod < 2:
            for s in (-1, 1):
                self.beam((x, y + s * w / 2, z + 0.9), (x + m * run, y + s * w / 2, 0.95), 0.05, 0.05, side)
                self.beam((x + m * run, y + s * w / 2, 0), (x + m * run, y + s * w / 2, 0.95), 0.06, 0.06, side)

    def slab(self, x0, x1, y0, y1, z0, z1, st, b=0.0):
        self.box(x0, x1, y0, y1, z0, z1, st)

    def ac(self, x, y, z):
        """air conditioner on the wall, facing +x"""
        self.box(x, x + 0.32, y - 0.42, y + 0.42, z, z + 0.58, WHITE)
        if self.lod == 0:
            self.cyl((x + 0.321, y - 0.1, z + 0.29), 0.23, 0.23, 0.012, DARKM, 14, axis="x")
            self.cyl((x + 0.33, y - 0.1, z + 0.29), 0.06, 0.05, 0.02, WHITE, 8, axis="x")
            for s in (-0.3, 0.3):
                self.box(x, x + 0.36, y + s - 0.02, y + s + 0.02, z - 0.04, z, METAL)
                self.beam((x, y + s, z - 0.30), (x + 0.33, y + s, z - 0.03), 0.03, 0.03, METAL)
            self.pipe([(x + 0.05, y + 0.42, z + 0.1), (x + 0.03, y + 0.5, z + 0.05), (x + 0.03, y + 0.5, z - 0.25), (x - 0.05, y + 0.5, z - 0.3)], 0.02, WHITE)      # into the wall

    def dish(self, x, y, z, yaw=30.0):
        if self.lod == 2:
            return
        self.push(x, y, z, yaw)
        self.pipe([(0, 0, 0), (0, 0, 0.45), (0.12, 0, 0.55)], 0.022, METAL)
        self.push(0.15, 0, 0.6, 0, 65)
        rs = [(0.02, 0), (0.2, 0.03), (0.36, 0.1)]
        for a, b in zip(rs[:-1], rs[1:]):
            self.cyl((0, 0, a[1]), a[0], b[0], b[1] - a[1], WHITE, 14, cap=False)
            n = max(5, int(14 * (1, 0.6, 0.4)[self.lod]))
            for i in range(n):
                p = [2 * math.pi * (i + q) / n for q in (0, 1)]
                self.poly([(b[0] * math.cos(p[0]), b[0] * math.sin(p[0]), b[1]), (b[0] * math.cos(p[1]), b[0] * math.sin(p[1]), b[1]),
                           (a[0] * math.cos(p[1]), a[0] * math.sin(p[1]), a[1]), (a[0] * math.cos(p[0]), a[0] * math.sin(p[0]), a[1])], WHITE, [(0, 0), (.1, 0), (.1, .1), (0, .1)], True)
        self.beam((0.34, 0, 0.1), (0.02, 0, 0.42), 0.02, 0.02, METAL)
        self.box(-0.03, 0.05, -0.03, 0.03, 0.4, 0.5, WHITE)
        self.pop()
        self.pop()

    def tank(self, x, y, z, r=0.55, h=1.15, st=None):
        """black plastic rain water tank with ribs"""
        st = st or St("smooth", (0.025, 0.027, 0.03))
        prof = [(r, 0)]
        if self.lod == 0:
            for i in range(4):
                a = h * 0.78 * (i + 0.5) / 4
                prof += [(r, a), (r * 1.035, a + 0.03), (r * 1.035, a + 0.09), (r, a + 0.12)]
        prof += [(r, h * 0.8), (r * 0.75, h * 0.93), (r * 0.3, h), (r * 0.3, h * 1.05)]
        self.push(x, y, z)
        self.lathe((0, 0, 0), prof, st, 18)
        self.cyl((0, 0, h * 1.02), r * 0.32, r * 0.32, 0.05, st, 12)
        self.pop()

    def bottle(self, x, y, z=0):
        """gas bottle: foot ring, two pressed halves with a weld between them, collar round the valve, paint worn at the edges"""
        g, bare = St("smooth", (0.50, 0.13, 0.05)), St("rust", (0.40, 0.36, 0.33))
        if self.lod:
            self.lathe((x, y, z), [(0.15, 0), (0.15, 0.42), (0.10, 0.52), (0.05, 0.55), (0.05, 0.62)], g, 10)
            return
        n = 20
        self.lathe((x, y, z), [(0.128, 0), (0.128, 0.05)], bare, n)
        self.lathe((x, y, z), [(0.10, 0.03), (0.135, 0.05), (0.150, 0.075), (0.153, 0.10)], g.but(col=(0.36, 0.10, 0.05)), n)
        self.lathe((x, y, z), [(0.153, 0.10), (0.153, 0.262), (0.157, 0.266), (0.157, 0.280), (0.153, 0.284), (0.153, 0.42), (0.145, 0.46), (0.120, 0.495), (0.075, 0.515), (0.03, 0.52)], g, n)
        self.lathe((x, y, z), [(0.1535, 0.33), (0.1535, 0.40)], St("smooth", (0.62, 0.60, 0.54)), n)        # printed band
        for i in range(9):                                # scratches and chips
            a, h, w = self.rnd.uniform(0, 6.28), self.rnd.choice((0.10, 0.266, 0.12, 0.20, 0.30)), self.rnd.uniform(0.05, 0.16)
            q = [(x + 0.1585 * math.cos(a + s * w), y + 0.1585 * math.sin(a + s * w), z + h + t * self.rnd.uniform(0.004, 0.016)) for s, t in ((-1, -1), (1, -1), (0.8, 1), (-0.7, 1))]
            self.poly(q, bare)
        for a0 in (0.35, math.pi + 0.35):                 # collar with two openings for the hands
            m = 6
            for i in range(m):
                a, b = a0 + (math.pi - 0.7) * i / m, a0 + (math.pi - 0.7) * (i + 1) / m
                q = [(x + 0.095 * math.cos(t), y + 0.095 * math.sin(t), z + v) for t, v in ((a, 0.50), (b, 0.50), (b, 0.62), (a, 0.62))]
                self.poly(q, g, smooth=True)
                self.poly(q[::-1], g, ao=0.6, smooth=True)
        self.lathe((x, y, z), [(0.099, 0.612), (0.099, 0.628), (0.088, 0.628)], g, n)
        self.cyl((x, y, z + 0.51), 0.017, 0.014, 0.085, St("smooth", (0.45, 0.33, 0.12)), 8)
        self.cyl((x, y, z + 0.588), 0.032, 0.032, 0.016, DARKM, 10, bottom=True)
        self.cyl((x, y, z + 0.555), 0.010, 0.010, 0.045, St("smooth", (0.45, 0.33, 0.12)), 6, axis="x")

    def crate(self, x, y, z, w=0.55, d=0.38, h=0.28, fill=None, yaw=0.0, size=0.07):
        self.push(x, y, z, yaw)
        if self.lod:
            self.box(-w / 2, w / 2, -d / 2, d / 2, 0, h, WOOD)
        else:
            for s in (-1, 1):
                for i in range(3):
                    q = h * i / 3
                    a, b = sorted((s * d / 2, s * (d / 2 - 0.015)))
                    self.box(-w / 2, w / 2, a, b, q + 0.012, q + h / 3 - 0.012, WOOD)
                    a, b = sorted((s * w / 2, s * (w / 2 - 0.015)))
                    self.box(a, b, -d / 2, d / 2, q + 0.012, q + h / 3 - 0.012, WOOD)
            self.poly([(-w / 2, -d / 2, 0.02), (w / 2, -d / 2, 0.02), (w / 2, d / 2, 0.02), (-w / 2, d / 2, 0.02)], WOOD, ao=0.4)
        if fill:
            self.heap(0, 0, h * 0.72, w * 0.46, d * 0.44, fill, size)
        self.pop()

    def heap(self, x, y, z, a, b, col, size=0.07, high=0.1):
        """fruit: a dome of small lumps"""
        st = St("smooth", col, dirt=False)
        if self.lod:
            self.poly([(x - a, y - b, z + high * 0.6), (x + a, y - b, z + high * 0.6), (x + a, y + b, z + high * 0.6), (x - a, y + b, z + high * 0.6)], st)
            return
        self.poly([(x - a, y - b, z), (x + a, y - b, z), (x + a, y + b, z), (x - a, y + b, z)], st, ao=0.3)
        r = size / 2
        for q in (0, 1):                                  # two layers, the upper one in the gaps of the lower one
            na, nb = int(2 * a / size) - q, int(2 * b / size) - q
            for i in range(na):
                for j in range(nb):
                    if q and self.rnd.random() < 0.22:    # some are sold
                        continue
                    c = (x + (i - (na - 1) / 2) * size + self.rnd.uniform(-1, 1) * size * 0.06, y + (j - (nb - 1) / 2) * size + self.rnd.uniform(-1, 1) * size * 0.06, z + r + q * size * 0.72)
                    f = self.rnd.uniform(0.75, 1.15)
                    self.ball(c, r * self.rnd.uniform(0.93, 1.03), St("smooth", tuple(min(1, v * f) for v in col), dirt=False), q == 1)

    def ball(self, c, r, st, whole=True, n=8):
        """round fruit; whole=False leaves out what lies hidden"""
        rows = [math.radians(v) for v in ((-62, -25, 15, 55, 90) if whole else (-10, 25, 60, 90))]
        P = [[(c[0] + r * math.cos(v) * math.cos(2 * math.pi * i / n), c[1] + r * math.cos(v) * math.sin(2 * math.pi * i / n), c[2] + r * math.sin(v)) for i in range(n)] for v in rows[:-1]] + [[(c[0], c[1], c[2] + r * 0.96)]]
        for lo, hi in zip(P[:-1], P[1:]):
            for i in range(n):
                j = (i + 1) % n
                q = [lo[i], lo[j], hi[0]] if len(hi) == 1 else [lo[i], lo[j], hi[j], hi[i]]
                self.poly(q, st, [(0, 0), (.02, 0), (.02, .02), (0, .02)][:len(q)], True)

    def tyre(self, x, y, z, r, w, hub=METAL):
        """wheel, axle along y, centre at (x, y, z): rubber with round shoulders and grooves, steel rim lying inside it, bolts"""
        n = (16 if r > 0.18 else 12) if self.lod == 0 else 10
        rub, tread = St("smooth", (0.030, 0.029, 0.028), dirt=False), St("smooth", (0.014, 0.014, 0.014), dirt=False)
        hub = hub.but(dirt=False)

        def band(prof, st, smooth=True):                  # (radius, offset along y)
            for (r0, o0), (r1, o1) in zip(prof[:-1], prof[1:]):
                for i in range(n):
                    a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
                    q = [(x + r0 * math.cos(a), y + o0, z + r0 * math.sin(a)), (x + r1 * math.cos(a), y + o1, z + r1 * math.sin(a)),
                         (x + r1 * math.cos(b), y + o1, z + r1 * math.sin(b)), (x + r0 * math.cos(b), y + o0, z + r0 * math.sin(b))]
                    self.poly(q, st, smooth=smooth)
        h, ri = w / 2, r * 0.60
        if self.lod == 2:
            band([(0.001, -h), (r, -h), (r, h), (0.001, h)], rub, False)
            return
        if self.lod == 1:
            band([(ri, -h * 0.86), (r * 0.94, -h * 0.95), (r, -h * 0.6), (r, h * 0.6), (r * 0.94, h * 0.95), (ri, h * 0.86)], rub)
            band([(0.001, -h * 0.40), (ri, -h * 0.86)], hub)
            band([(ri, h * 0.86), (0.001, h * 0.40)], hub)
            return
        band([(ri, -h * 0.86), (r * 0.80, -h), (r * 0.94, -h * 0.90), (r, -h * 0.62), (r, h * 0.62), (r * 0.94, h * 0.90), (r * 0.80, h), (ri, h * 0.86)], rub)
        if self.lod == 0 and r > 0.18:
            for o in (-0.34, 0.0, 0.34):                  # grooves of the tread
                band([(r * 1.004, h * o - w * 0.035), (r * 1.004, h * o + w * 0.035)], tread)
        # rim: flange, well, disc, hub cap, on both sides
        band([(0.001, -h * 0.62), (r * 0.20, -h * 0.62), (r * 0.22, -h * 0.50), (r * 0.44, -h * 0.46), (r * 0.54, -h * 0.60), (ri * 1.02, -h * 0.90)], hub)
        band([(ri * 1.02, h * 0.90), (r * 0.54, h * 0.60), (r * 0.44, h * 0.46), (r * 0.22, h * 0.50), (r * 0.20, h * 0.62), (0.001, h * 0.62)], hub)
        if self.lod == 0 and r > 0.2:
            for i in range(5):
                a = 2 * math.pi * i / 5 + 0.3
                for s_ in (-1, 1):
                    q = (x + r * 0.32 * math.cos(a), y + s_ * h * 0.52, z + r * 0.32 * math.sin(a))
                    self.box(q[0] - r * 0.035, q[0] + r * 0.035, q[1] - 0.008, q[1] + 0.008, q[2] - r * 0.035, q[2] + r * 0.035, DARKM.but(dirt=False), bottom=True)

    def chamfer(self, x0, x1, y0, y1, z0, z1, st, e=0.03, bottom=True):
        """box with rounded edges for sheet metal, cases and bags"""
        if self.lod:
            self.box(x0, x1, y0, y1, z0, z1, st, bottom=bottom)
            return
        self.block(x0, x1, y0, y1, z0, z1)

        def ring(m, z):
            c = e * 1.2
            return [(x0 + m, y0 + c + m, z), (x0 + c + m, y0 + m, z), (x1 - c - m, y0 + m, z), (x1 - m, y0 + c + m, z), (x1 - m, y1 - c - m, z), (x1 - c - m, y1 - m, z), (x0 + c + m, y1 - m, z), (x0 + m, y1 - c - m, z)]
        R = [ring(e, z0), ring(0, z0 + e), ring(0, z1 - e), ring(e * 0.35, z1 - e * 0.35), ring(e, z1)]
        for a, b in zip(R[:-1], R[1:]):
            for i in range(8):
                j = (i + 1) % 8
                self.poly([a[i], a[j], b[j], b[i]], st, smooth=True)
        self.poly(R[-1], st)
        if bottom:
            self.poly(R[0][::-1], st)

    def quoins(self, x0, x1, y0, y1, z0, z1, st=None, h=0.36, big=0.52, small=0.30):
        """hewn corner stones, long and short in turn"""
        if self.lod > 1:
            return
        self.quiet += 1
        n = max(1, round((z1 - z0) / h))
        dz = (z1 - z0) / n
        for cx, sx in ((x0, 1), (x1, -1)):
            for cy, sy in ((y0, 1), (y1, -1)):
                for i in range(n):
                    a, b = (v_ * self.rnd.uniform(0.84, 1.18) for v_ in ((big, small) if i % 2 else (small, big)))
                    g = self.rnd.uniform(0.82, 1.12)
                    s = st or St("concrete", (0.56 * g, 0.46 * g, 0.31 * g))
                    o = 0.025 + self.rnd.uniform(0, 0.012)
                    X, Y = sorted((cx - sx * o, cx + sx * a)), sorted((cy - sy * o, cy + sy * b))
                    self.box(X[0], X[1], Y[0], Y[1], z0 + i * dz + 0.004, z0 + (i + 1) * dz - 0.004, s, bottom=True)
        self.quiet -= 1

    # ---- output
    def mesh(self):
        bm = self.bm
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
        self.straight = [v.co.copy() for v in bm.verts]      # footprints are taken from here, so that the plan of the village stays as it is
        if self.crooked:                                  # nothing in the village is quite straight: walls lean, eaves and ridges sag a little
            q, h = self.crooked, sum(map(ord, self.name)) * 0.7
            for v in bm.verts:
                x, y, z = v.co
                up = max(0.0, min(1.0, z / 2.5))
                v.co.x += q * up * (0.8 * math.sin(y * 0.55 + h) + 0.45 * math.sin(y * 1.9 + z * 0.9 + h * 2.0))
                v.co.y += q * up * (0.8 * math.sin(x * 0.60 + h * 1.3) + 0.45 * math.sin(x * 2.1 + z * 0.8 + h))
                v.co.z += q * up * (0.7 * math.sin(x * 0.75 + y * 0.35 + h * 0.6) + 0.5 * math.sin(y * 1.25 - x * 0.4 + h))
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        if self.lit:                                                     # export writes them, kit.py does not calculate new ones
            ns = []
            for p in me.polygons:
                own = self.lit.get(me.attributes["lit"].data[p.index].value)
                ns += [own] * p.loop_total if own else [me.corner_normals[i].vector[:] for i in p.loop_indices]
            me.normals_split_custom_set(ns)
        for s in ("M_Kit", "M_KitGlass"):
            me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        if not any(p.material_index == 1 for p in me.polygons):
            me.materials.pop(index=1)
        return ob


def triangles(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def export(ob, path, hulls=()):
    """hulls: point lists; they become the simple collision shapes UCX_<name>_<nn>"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    extra = []
    for i, pts in enumerate(hulls):
        bm = bmesh.new()
        for p in pts:
            bm.verts.new(p)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.004)
        out = bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=[g for g in {*out["geom_interior"], *out["geom_unused"]} if isinstance(g, bmesh.types.BMVert)], context="VERTS")
        me = bpy.data.meshes.new(f"UCX_{ob.name}_{i:02d}")
        bm.to_mesh(me)
        bm.free()
        u = bpy.data.objects.new(me.name, me)
        bpy.context.collection.objects.link(u)
        u.select_set(True)
        extra.append(u)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True, mesh_smooth_type="FACE",
                             add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR", use_triangles=True)
    for u in extra:
        bpy.data.objects.remove(u, do_unlink=True)


# ---------------------------------------------------------------- pictures while modelling

def preview_materials(ob, tints):
    """one Blender material per slice, close to what kit.py builds in Unreal"""
    me = ob.data
    kit = os.path.join(HERE, "out", "kit")
    uv1, uv2 = me.uv_layers["UVSlice"].data, me.uv_layers["UVWear"].data
    glass = [p.material_index == 1 for p in me.polygons]
    me.materials.clear()
    for i, s in enumerate(SLICES):
        nm = f"PV_{s[0]}"
        m = bpy.data.materials.get(nm)
        if not m:
            m = bpy.data.materials.new(nm)
            m.use_nodes = True
            nt = m.node_tree
            bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            c, n = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeTexImage")
            c.image = bpy.data.images.load(os.path.join(kit, f"K{i:02d}_{s[0]}_C.png"))
            c.image.alpha_mode = "CHANNEL_PACKED"
            n.image = bpy.data.images.load(os.path.join(kit, f"K{i:02d}_{s[0]}_N.png"))
            n.image.colorspace_settings.name = "Non-Color"
            n.image.alpha_mode = "CHANNEL_PACKED"
            u = nt.nodes.new("ShaderNodeUVMap")
            u.uv_map = "UVMap"
            a = nt.nodes.new("ShaderNodeAttribute")
            a.attribute_name = "Pv"
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.inputs[6].default_value = (1, 1, 1, 1)
            mul = nt.nodes.new("ShaderNodeMix")
            mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
            mul.inputs[0].default_value = 1.0
            nm_ = nt.nodes.new("ShaderNodeNormalMap")
            nm_.uv_map = "UVMap"
            nm_.convention = "DIRECTX"
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            cmb = nt.nodes.new("ShaderNodeCombineColor")
            cmb.inputs[2].default_value = 1.0
            L = nt.links.new
            L(u.outputs[0], c.inputs[0]), L(u.outputs[0], n.inputs[0]), L(c.outputs[1], mix.inputs[0]), L(a.outputs[0], mix.inputs[7])
            L(c.outputs[0], mul.inputs[6]), L(mix.outputs[2], mul.inputs[7]), L(mul.outputs[2], bs.inputs["Base Color"])
            L(n.outputs[0], sep.inputs[0]), L(sep.outputs[0], cmb.inputs[0]), L(sep.outputs[1], cmb.inputs[1]), L(sep.outputs[2], bs.inputs["Roughness"])
            L(cmb.outputs[0], nm_.inputs["Color"]), L(nm_.outputs[0], bs.inputs["Normal"])
        me.materials.append(m)
    g = bpy.data.materials.get("PV_glass")
    if not g:
        g = bpy.data.materials.new("PV_glass")
        g.use_nodes = True
        bs = next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bs.inputs["Base Color"].default_value = (0.02, 0.03, 0.035, 1)
        bs.inputs["Roughness"].default_value = 0.06
    me.materials.append(g)
    col = me.color_attributes["Col"].data
    pv = me.color_attributes.new("Pv", "FLOAT_COLOR", "CORNER").data
    for p in me.polygons:
        p.material_index = len(SLICES) if glass[p.index] else int(round(uv1[p.loop_start].uv[0]))
        for li in p.loop_indices:
            c = col[li].color
            t = int(round(uv1[li].uv[1]))
            r = tints[t - 1] if t and not glass[p.index] else (c[0] ** 2, c[1] ** 2, c[2] ** 2)
            h, e = uv2[li].uv
            k = c[3] * (0.72 + 0.28 * min(1, h / 0.7)) * (0.7 + 0.3 * min(1, e / 0.5))
            pv[li].color = (r[0] * k, r[1] * k, r[2] * k, 1)


def render(obs, path, eye, look, res=(1600, 900), lens=32, sun=(50, 0, 35)):
    sc = bpy.context.scene
    for t in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            sc.render.engine = t
            break
        except TypeError:
            pass
    if "PvSun" not in bpy.data.objects:
        l = bpy.data.lights.new("PvSun", "SUN")
        l.energy, l.angle = 4.0, 0.01
        o = bpy.data.objects.new("PvSun", l)
        o.rotation_euler = tuple(math.radians(v) for v in sun)
        bpy.context.collection.objects.link(o)
        w = sc.world or bpy.data.worlds.new("W")
        sc.world = w
        w.use_nodes = True
        bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs[0].default_value, bg.inputs[1].default_value = (0.45, 0.62, 0.9, 1), 0.7
        bpy.ops.mesh.primitive_plane_add(size=600)
        gr = bpy.context.object
        gm = bpy.data.materials.new("PvGround")
        gm.use_nodes = True
        next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.36, 0.29, 0.19, 1)
        gr.data.materials.append(gm)
        c = bpy.data.objects.new("PvCam", bpy.data.cameras.new("PvCam"))
        bpy.context.collection.objects.link(c)
        sc.camera = c
        sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in sc.view_settings.bl_rna.properties["view_transform"].enum_items] else sc.view_settings.view_transform
    c = bpy.data.objects["PvCam"]
    c.data.lens = lens
    c.location = eye
    c.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
