"""Cockpit and crew of the Apache: shapes, and a list of everything that is written or screwed onto them (apache_pit.py paints it).

Made for the eye in the front seat (HeliRig.cpp, UHeliRig::Eye): both displays lie just below the hood, so that they are seen while
looking ahead. The rear seat gets the same furniture with less detail, it is only seen through the glass.
Called by build_apache.py with its helpers.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

# what a face is made of: apache_pit.py paints by this number
KINDS = ["Tub", "Panel", "Bezel", "Key", "Knob", "Hood", "Grip", "Cloth", "Seat", "Belt", "Vest", "Helmet", "Visor", "Skin", "Glove", "Steel",
         "Yellow", "RedK", "Warn", "Caution", "Floor", "Tread", "Stripe", "Hose", "Guard", "Liner", "Dark", "Olive", "Advise", "Shell", "Box", "Paper"]
GLASS = 0.164                  # side of a display
SIGNS, SCREWS, LINES = [], [], []      # (text, frame, u, v, height, colour name) / (place, normal, radius) / (frame, u0, v0, u1, v1, width, colour name)


class Frame:
    """a plane to put things on: u to the right of whoever looks at it, v up, w towards him"""
    def __init__(self, o, r, up):
        self.o, self.r, self.up = Vector(o), Vector(r).normalized(), Vector(up).normalized()
        self.n = self.r.cross(self.up)
        self.m = Matrix((self.r, self.up, self.n)).transposed()

    def p(self, u, v, w=0.0):
        return self.o + self.r * u + self.up * v + self.n * w

    def sub(self, u, v, w=0.0, turn=0.0):
        a = math.radians(turn)
        return Frame(self.p(u, v, w), self.r * math.cos(a) + self.up * math.sin(a), self.up * math.cos(a) - self.r * math.sin(a))


def build(g):
    part, obj, tube, lathe, rot, loft, ball = (g[k] for k in ("part", "obj", "tube", "lathe", "rot", "loft", "ball"))
    S = {"dens": 1.0, "fine": True}

    def done(o, dens=None):
        a = o.data.attributes.new("Dens", "FLOAT", "FACE")
        a.data.foreach_set("value", np.full(len(o.data.polygons), S["dens"] * (dens or 1.0), np.float32))
        return o

    def block(F, c, size, look, bevel=0.15, seg=1, dens=None):
        return done(g["box"](F.p(*c), size, look, bevel, F.m, seg), dens)

    def raw(faces_of, look, sharp=40, dens=None, recalc=True):
        bm = bmesh.new()
        faces_of(bm)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        return done(obj(bm, look, sharp, recalc), dens)

    def cap(F, u, v, w, su, sv, h, look, top=0.72, dens=None):
        """button: a block that gets narrower, open at the back"""
        def f(bm):
            lo = [bm.verts.new(F.p(u + a * su / 2, v + b * sv / 2, w)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            i = min(su, sv) * (1 - top) / 2
            hi = [bm.verts.new(F.p(u + a * (su / 2 - i), v + b * (sv / 2 - i), w + h)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            bm.faces.new(hi)
            for k in range(4):
                bm.faces.new((lo[k], lo[(k + 1) % 4], hi[(k + 1) % 4], hi[k])).material_index = 1
        return raw(f, look, 20, dens, recalc=False)

    def turned(F, u, v, w, profile, look, n=12, dens=None):
        """turned part that stands on the frame; profile: (height, radius), may begin and end at any radius"""
        def f(bm):
            rings = [[bm.verts.new(F.p(u + r * math.cos(2 * math.pi * k / n), v + r * math.sin(2 * math.pi * k / n), w + h)) for k in range(n)] for h, r in profile]
            for a, b in zip(rings, rings[1:]):
                for k in range(n):
                    bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
            bm.faces.new(rings[-1])
        return raw(f, look, 40, dens, recalc=False)

    def pipe(pts, r, look, n=8, dens=None, steps=0):
        """steps: rounded through the points"""
        pts = [Vector(p) for p in pts]
        if steps:
            q = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
            out, rr = [], []
            for i in range(1, len(q) - 2):
                for k in range(steps):
                    t = k / steps
                    a, b, c, d = q[i - 1:i + 3]
                    out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
                    if isinstance(r, (list, tuple)):
                        rr.append(r[i - 1] * (1 - t) + r[i] * t)
            pts = out + [pts[-1]]
            r = rr + [r[-1]] if rr else r
        rr = r if isinstance(r, (list, tuple)) else [r] * len(pts)
        rings, side = [], None
        for i, p in enumerate(pts):      # the ring is carried along, so that nothing twists in the bends
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            side = d.orthogonal().normalized() if side is None else (side - d * side.dot(d)).normalized()
            o = d.cross(side)
            rings.append([p + (side * math.cos(2 * math.pi * k / n) + o * math.sin(2 * math.pi * k / n)) * rr[i] for k in range(n)])
        return done(obj(loft(rings), look), dens)

    def strap(pts, width, side, look="Belt", th=0.0035, dens=None):
        """belt through the points; side: its width direction (one vector or one for every point)"""
        pts = [Vector(p) for p in pts]
        sides = [Vector(s).normalized() for s in side] if isinstance(side, list) else [Vector(side).normalized()] * len(pts)
        rings = []
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            s = sides[i]
            n = d.cross(s).normalized()
            rings.append([p + s * a * width / 2 + n * b * th / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        return done(obj(loft(rings), look, 40), dens)

    def sign(F, text, u, v, h=0.0042, c="Ink"):
        if S["fine"]:
            SIGNS.append((text, F, u, v, h, c))

    def line(F, u0, v0, u1, v1, w=0.0007, c="Ink"):
        if S["fine"]:
            LINES.append((F, u0, v0, u1, v1, w, c))

    def screw(F, u, v, w=0.0, r=0.0032):
        if S["fine"]:
            SCREWS.append((F.p(u, v, w), F.n, r))

    # ------------------------------------------------------------ things on panels
    def toggle(F, u, v, text=None, on=1, sub=None):
        turned(F, u, v, 0, [(0.0, 0.0065), (0.003, 0.0065), (0.0032, 0.0046), (0.006, 0.0044)], "Steel", 8)
        K = F.sub(u, v, 0.004)
        t = Vector((0, 0.34 * on, 1)).normalized()
        a, b = K.p(0, 0, 0), K.p(0, t.y * 0.019, t.z * 0.019)
        pipe([a, a.lerp(b, 0.75), b], [0.0017, 0.0026, 0.0031], "Steel", 6)
        if text:
            sign(F, text, u, v + 0.0145)
        if sub:
            sign(F, sub, u, v - 0.0145)

    def knob(F, u, v, r=0.011, text=None, ticks=9, at=-40.0, h=0.014):
        n = 14 if S["fine"] else 8
        turned(F, u, v, 0, [(0, r * 1.18), (0.0025, r * 1.18), (0.0026, r), (h * 0.9, r * 0.90), (h, r * 0.78)], "Knob", n)
        K = F.sub(u, v, h * 0.55, at)
        block(K, (0, r * 0.60, h * 0.30), (r * 0.30, r * 0.95, h * 0.62), "Knob", 0.2)
        line(F.sub(u, v, h, at), 0, r * 0.25, 0, r * 0.95, 0.0011)
        for k in range(ticks):
            a = math.radians(-135 + 270 * k / max(ticks - 1, 1))
            line(F, u + math.sin(a) * r * 1.38, v + math.cos(a) * r * 1.38, u + math.sin(a) * r * 1.68, v + math.cos(a) * r * 1.68, 0.0006)
        if text:
            sign(F, text, u, v + r * 1.68 + 0.0052)

    def guard(F, u, v, text=None):
        """switch under a red cover"""
        block(F, (u, v, 0.0065), (0.013, 0.030, 0.013), "Guard", 0.22)
        block(F, (u, v - 0.0165, 0.004), (0.016, 0.005, 0.007), "Steel", 0.2)
        if text:
            sign(F, text, u, v + 0.0215)

    def breaker(F, u, v):
        turned(F, u, v, 0, [(0, 0.0052), (0.0022, 0.0050), (0.0023, 0.0034), (0.0085, 0.0034), (0.009, 0.0028)], "Key", 7)

    def key(F, u, v, text=None, su=0.0125, sv=0.0105, look="Key", h=0.0045, size=0.0042):
        cap(F, u, v, 0, su, sv, h, look)
        if text:
            sign(F.sub(0, 0, h), text, u, v, size)

    def tile(F, u, v, su, sv, text, look="Dark", size=0.0042, c=None):
        """window of a lamp with a word in it"""
        cap(F, u, v, 0, su, sv, 0.003, look, 0.86)
        sign(F.sub(0, 0, 0.003), text, u, v, size, c or {"Warn": "Lit", "Caution": "LitA"}.get(look, "Dim"))

    def unit(F, u, v, su, sv, title=None, th=0.006, look="Panel"):
        """face plate of one box: screws in the corners, its name at the top; gives back its own frame"""
        block(F, (u, v, th / 2 - 0.001), (su - 0.0025, sv - 0.0025, th), look, 0.16)
        K = F.sub(u, v, th - 0.001)
        for a in (-1, 1):
            for b in (-1, 1):
                screw(K, a * (su / 2 - 0.0085), b * (sv / 2 - 0.0085))
        if title:
            sign(K, title, 0, sv / 2 - 0.0090, 0.0046)
        return K

    # ------------------------------------------------------------ main panel
    def display(F, u, v, name):
        """frame with keys around the glass; the picture itself belongs to the part Screens"""
        B, t, K = GLASS + 0.064, 0.032, F.sub(u, v, 0)
        for a in (-1, 1):
            block(K, (a * (B / 2 - t / 2), 0, 0.007), (t, B, 0.018), "Bezel", 0.18)
            block(K, (0, a * (B / 2 - t / 2), 0.007), (B - 2 * t + 0.002, t, 0.018), "Bezel", 0.18)
            # the glass lies deeper: slopes that lead down to it
            for h in (0, 1):
                def f(bm, a=a, h=h):
                    G, o, i = GLASS / 2, GLASS / 2 + 0.0015, GLASS / 2 - 0.0035
                    q = [(a * o, -o, 0.0155), (a * o, o, 0.0155), (a * i, i, 0.0045), (a * i, -i, 0.0045)]
                    bm.faces.new([bm.verts.new(K.p(*((y, x, w) if h else (x, y, w)))) for x, y, w in (q if (a < 0) == (h == 0) else q[::-1])][::1])
                raw(f, "Tread", recalc=False)
        T = K.sub(0, 0, 0.016)
        R = B / 2 - t / 2 + 0.001
        for k in range(6):
            x = (k - 2.5) * 0.0265
            key(T, x, R, None)
            key(T, x, -R, None)
            sign(T, ("FLUG", "KARTE", "WAFFEN", "MOTOR", "FUNK", "SYS")[k], x, R - 0.0104, 0.0046)
            sign(T, ("T1", "T2", "T3", "T4", "T5", "T6")[k], x, -R + 0.0104, 0.0046)
            line(T.sub(0, 0, 0.0045), x - 0.003, R, x + 0.003, R, 0.0009)
            line(T.sub(0, 0, 0.0045), x - 0.003, -R, x + 0.003, -R, 0.0009)
        for k in range(6):
            y = (k - 2.35) * 0.0262
            for a in (-1, 1):
                key(T, a * R, y, None, 0.0105, 0.0125)
                line(T.sub(0, 0, 0.0045), a * R, y - 0.003, a * R, y + 0.003, 0.0009)
                sign(T, ("L" if a < 0 else "R") + str(6 - k), a * (R - 0.0097), y, 0.0038)
        for a in (-1, 1):
            turned(T, a * R, -R, 0, [(0, 0.0078), (0.009, 0.0070), (0.010, 0.0060)], "Knob", 12)
            line(T.sub(0, 0, 0.010), a * R, -R + 0.001, a * R, -R + 0.006, 0.0010)
            screw(T, a * R, R, 0, 0.0034)
        sign(T, "HELL", -R + 0.0005, -R + 0.0135, 0.0040)
        sign(T, "KONT", R - 0.0005, -R + 0.0135, 0.0040)

    def dash(shift, hw):
        up = math.radians(25)
        F = Frame(Vector((3.600, 0, 0.247)) + shift, (0, -1, 0), (math.sin(up), 0, math.cos(up)))
        S["dens"] = 3.7 if S["fine"] else 0.5
        # the plate, its corners cut to the shape of the fuselage
        pts = [(-hw, 0.130), (hw, 0.130), (hw, -0.06), (hw - 0.05, -0.155), (0.105, -0.185), (-0.105, -0.185), (-hw + 0.05, -0.155), (-hw, -0.06)]
        def plate(bm):
            a, b = [bm.verts.new(F.p(u, v, -0.004)) for u, v in pts], [bm.verts.new(F.p(u, v, -0.05)) for u, v in pts]
            bm.faces.new(a[::-1])
            for i in range(len(pts)):
                bm.faces.new((a[i], a[(i + 1) % len(pts)], b[(i + 1) % len(pts)], b[i]))
        raw(plate, "Tub", dens=0.4)
        for s in (-1, 1):
            display(F, 0.160 * s, 0, "")
        # middle: warnings, captions, keys
        M = unit(F, 0, 0.0, 0.082, 0.232, None, 0.010)
        tile(M, -0.0185, 0.096, 0.034, 0.021, "WARNUNG", "Warn", 0.0046)
        tile(M, 0.0185, 0.096, 0.034, 0.021, "ACHTUNG", "Caution", 0.0046)
        caps = ("ROTOR", "TREIBST", "TRIEBW 1", "TRIEBW 2", "GETRIEBE", "HYDR", "HECKROT", "GENERAT", "FACKELN", "KANONE", "TÜREN", "GELÄNDE")
        for k, t in enumerate(caps):
            tile(M, (-0.0185, 0.0185)[k % 2], 0.0735 - 0.0125 * (k // 2), 0.034, 0.0108, t, "Advise", 0.0051)
        line(M, -0.034, -0.0050, 0.034, -0.0050, 0.0009)
        for k in range(12):
            key(M, (k % 3 - 1) * 0.0195, -0.0195 - 0.0150 * (k // 3), "123456789C0E"[k], 0.0155, 0.0115, size=0.0062)
        line(M, -0.034, -0.0790, 0.034, -0.0790, 0.0009)
        for a in (-1, 1):
            toggle(M, 0.020 * a, -0.0965, None, a)
        sign(M, "LICHT", -0.020, -0.0840, 0.0036)
        sign(M, "PUMPE", 0.020, -0.0840, 0.0036)
        # left and right of the displays
        W = hw - 0.283
        for s in (-1, 1):
            c = s * (0.281 + W / 2)
            K = unit(F, c, 0.036, W, 0.118, "FEUER" if s < 0 else "NOT", 0.008)
            if s < 0:
                for k, t in enumerate(("T1", "T2")):
                    tile(K, (-0.021, 0.021)[k], 0.030, 0.027, 0.022, t, "Warn", 0.0080, "Lit")
                sign(K, "LÖSCHEN", 0, 0.0115, 0.0040)
                guard(K, -0.022, -0.012, None)
                guard(K, 0.022, -0.012, None)
                sign(K, "FL 1", -0.022, -0.0355, 0.0040)
                sign(K, "FL 2", 0.022, -0.0355, 0.0040)
            else:
                block(K, (0, 0.012, 0.004), (0.074, 0.036, 0.008), "Bezel", 0.25)
                for k in (-1, 1):
                    block(K, (0.027 * k, 0.012, 0.016), (0.010, 0.016, 0.022), "Steel", 0.25)
                pipe([K.p(-0.0225, 0.012, 0.027), K.p(-0.0220, 0.012, 0.027), K.p(0.0220, 0.012, 0.027), K.p(0.0225, 0.012, 0.027)], [0.0070, 0.0086, 0.0086, 0.0070], "Stripe", 16)
                sign(K, "ABWERFEN", 0, 0.0345, 0.0050)
                toggle(K, -0.021, -0.022, None, 1)
                toggle(K, 0.021, -0.022, None, -1)
                sign(K, "RADAR", -0.021, -0.0400, 0.0040)
                sign(K, "LASER", 0.021, -0.0400, 0.0040)
            # air nozzle below
            n = 18 if S["fine"] else 10
            V = F.sub(s * (hw - 0.064), -0.066, 0)
            turned(V, 0, 0, 0, [(0, 0.037), (0.008, 0.037), (0.012, 0.033), (0.011, 0.028), (0.002, 0.026)], "Bezel", n)
            for k in range(5):
                block(V, (0, (k - 2) * 0.0095, 0.006), (0.050 - 0.006 * abs(k - 2), 0.0016, 0.010), "Knob", 0.1)
            turned(V, 0, 0, 0.004, [(0, 0.006), (0.010, 0.005)], "Knob", 8)
        # lower edge: a row of switches
        L = unit(F, 0, -0.1445, 0.44, 0.046, None, 0.007)
        names = ("BATT", "GEN 1", "GEN 2", "PITOT", "ENTEIS", "SCHEIBE", "LANDEL", "POSIT", "BLITZ", "KABINE")
        for k, t in enumerate(names):
            u = (k - 4.5) * 0.0405
            toggle(L, u, -0.004, t, 1 if k % 4 else -1)
            sign(L, "AUS", u + 0.0130, -0.0115, 0.0040)
        for u in (-0.081, 0.081):
            line(L, u, -0.016, u, 0.016, 0.0007)
        return F

    def hood(shift, hw):
        """padded hood over the panel: its lip throws shade on the displays and its back falls away below the view"""
        S["dens"] = 1.7 if S["fine"] else 0.5
        prof = [(3.655, 0.383, 0), (3.560, 0.404, 0), (3.480, 0.4165, 0), (3.4655, 0.4165, 1), (3.4595, 0.4200, 1), (3.4595, 0.4260, 1), (3.4655, 0.4300, 1), (3.480, 0.4300, 1), (3.530, 0.4210, 0), (3.60, 0.404, 0), (3.72, 0.366, 0), (3.84, 0.322, 0), (3.94, 0.283, 0), (4.03, 0.246, 0)]
        ys = np.sin(np.linspace(-1, 1, 41 if S["fine"] else 13) * math.pi / 2)
        rings = []
        for x, z, _ in prof:
            w = hw - 0.055 * max(0, (x - 3.46) / 0.57)
            rings.append([Vector((x + 0.020 * abs(y) ** 3 * (x < 3.56), y * w, z - 0.095 * abs(y) ** 5 * (1 - 0.35 * max(0, (x - 3.6) / 0.43)))) + shift for y in ys])
        def f(bm):
            vs = [[bm.verts.new(p) for p in r] for r in rings]
            for a, b in zip(vs, vs[1:]):
                for i in range(len(a) - 1):
                    bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
        raw(f, "Hood", 75, recalc=False)
        # seam along the lip and two across
        for x, z in ((3.4635, 0.4155),):
            r = [Vector((x + 0.020 * abs(y) ** 3, y * hw * 0.985, z - 0.094 * abs(y) ** 5)) + shift for y in ys]
            pipe(r, 0.0038, "Tread", 7)
            if S["fine"]:      # two rows of stitches
                for x, z in ((3.476, 0.4306), (3.494, 0.4284)):
                    way = [Vector((x + 0.020 * abs(y) ** 3, y * hw * 0.985, z - 0.095 * abs(y) ** 5)) + shift for y in np.linspace(-0.98, 0.98, 110)]
                    for a, b in zip(way, way[1:]):
                        A = Frame(a, (b - a), (1, 0, 0) if (b - a).y > 0 else (-1, 0, 0))
                        if A.n.z < 0:
                            A = Frame(a, (a - b), (1, 0, 0))
                        line(A, 0, 0, (b - a).length * 0.62 * (1 if A.r.dot(b - a) > 0 else -1), 0, 0.0009, "Thread")
        if S["fine"]:
            for s in (-1, 1):
                r = [Vector((x, s * 0.205, z - 0.0005)) + shift for x, z, _ in prof[7:]]
                pipe(r, 0.0020, "Hood", 5)
        # sensor for the helmet and a little level, left and right on the hood
        for s in (-1, 1):
            B = Frame(Vector((3.575, 0.33 * s, 0.397)) + shift, (0, -1, 0), (1, 0, -0.18))
            block(B, (0, 0.004, -0.004), (0.046, 0.034, 0.008), "Steel", 0.2)      # foot
            block(B, (0, 0, 0.010), (0.044, 0.030, 0.020), "Bezel", 0.25, 2)
            block(B, (0, -0.0158, 0.010), (0.030, 0.003, 0.011), "Dark", 0.2)
            pipe([B.p(0.020 * s, 0.010, 0.006), B.p(0.034 * s, 0.022, -0.002), B.p(0.040 * s, 0.060, -0.010)], 0.0028, "Hose", 6, steps=2)

    # ------------------------------------------------------------ boxes at the sides
    def consoles(shift, hw, x0, x1):
        S["dens"] = 3.6 if S["fine"] else 0.4
        z, W = 0.02, 0.140
        for s in (1, -1):
            C = Frame(Vector(((x0 + x1) / 2, s * (hw - W / 2), z)) + shift, (0, -1, 0), (1, 0, 0))
            L = x1 - x0
            block(C, (0, 0, -0.012), (W, L, 0.020), "Tub", 0.15, dens=0.3)
            block(C, (-0.018 * s, 0, -0.13), (W - 0.036, L, 0.22), "Tub", 0.05, dens=0.2)
            top = L / 2
            if s == 1:      # left: levers of the engines, keyboard, autopilot
                K = unit(C, 0, top - 0.075, W - 0.004, 0.150)
                sign(K, "TRIEBWERKE", 0, -0.066, 0.0046)
                for a, t in ((-1, "1"), (1, "2")):
                    block(K, (0.024 * a, -0.005, 0.0005), (0.010, 0.096, 0.002), "Dark", 0.1)
                    G = K.sub(0.024 * a, 0.022)
                    pipe([G.p(0, 0, -0.01), G.p(0, 0.002, 0.030)], 0.0045, "Steel", 6)
                    block(G, (0, 0.003, 0.038), (0.026, 0.020, 0.026), "Grip", 0.3, 2)
                    sign(G.sub(0, 0.003, 0.051), t, 0, 0, 0.0100)
                    for v, w in ((0.045, "FLUG"), (0.0, "LEER"), (-0.045, "AUS")):
                        sign(K, w, 0.0565 * a, v - 0.005, 0.0042)
                        line(K, 0.032 * a, v - 0.005, 0.038 * a, v - 0.005, 0.0008)
                K = unit(C, 0, top - 0.2175, W - 0.004, 0.131, "TASTATUR")
                for k, t in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ.-/<"):
                    key(K, (k % 6 - 2.5) * 0.0195, 0.030 - 0.0165 * (k // 6), t, 0.0155, 0.0125, size=0.0062)
                K = unit(C, 0, top - 0.345, W - 0.004, 0.120, "FLUGHILFE")
                for k, t in enumerate(("HÖHE", "KURS", "SCHWEB")):
                    key(K, (k - 1) * 0.036, 0.026, t, 0.032, 0.016, size=0.0052)
                knob(K, -0.034, -0.020, 0.0115, "TRIMM", at=10)
                guard(K, 0.010, -0.022, "NOT AUS")
                toggle(K, 0.044, -0.022, "HILFE", 1)
                K = unit(C, 0, -top + (L - 0.409) / 2, W - 0.004, L - 0.411, "SAUERSTOFF")
                v = (L - 0.411) / 2 - 0.045
                turned(K, 0, v - 0.016, 0, [(0, 0.030), (0.006, 0.030), (0.007, 0.027), (0.004, 0.026)], "Bezel", 20)      # pressure gauge
                turned(K, 0, v - 0.016, 0.0036, [(0, 0.0262), (0.0004, 0.0258)], "Dark", 20)
                G = K.sub(0, v - 0.016, 0.0041)
                for k in range(11):
                    a = math.radians(-130 + 26 * k)
                    line(G, math.sin(a) * (0.019 if k % 5 else 0.016), math.cos(a) * (0.019 if k % 5 else 0.016), math.sin(a) * 0.0235, math.cos(a) * 0.0235, 0.0009)
                line(G, 0, 0, 0.0125, 0.0105, 0.0016)
                sign(G, "BAR", 0, -0.011, 0.0045)
                toggle(K, -0.045, v - 0.014, "VERSORG", 1)
                toggle(K, 0.045, v - 0.014, "MISCH", -1)
                knob(K, -0.030, v - 0.085, 0.0150, "FLUSS", 7, 60)
                guard(K, 0.030, v - 0.085, "NOTFALL")
                for k in range(10):
                    breaker(K, (k % 5 - 2) * 0.022, v - 0.135 - 0.022 * (k // 5))
            else:           # right: radio, navigation, lights, air
                K = unit(C, 0, top - 0.066, W - 0.004, 0.132, "FUNK 1")
                block(K, (0, 0.030, 0.002), (0.088, 0.022, 0.006), "Bezel", 0.2)
                cap(K, 0, 0.030, 0.0052, 0.074, 0.014, 0.0005, "Dark", 0.98)
                sign(K.sub(0, 0, 0.0058), "243.000  TURM", 0, 0.030, 0.0085, "Digit")
                for k, a in enumerate((-70, 30, 110)):
                    knob(K, (k - 1) * 0.040, -0.026, 0.0110, ("LAUT", "KANAL", "RAUSCH")[k], at=a)
                K = unit(C, 0, top - 0.198, W - 0.004, 0.130, "FUNK 2")
                block(K, (0, 0.030, 0.002), (0.088, 0.022, 0.006), "Bezel", 0.2)
                cap(K, 0, 0.030, 0.0052, 0.074, 0.014, 0.0005, "Dark", 0.98)
                sign(K.sub(0, 0, 0.0058), "121.500  ISLA", 0, 0.030, 0.0085, "Digit")
                for k, a in enumerate((-20, 90, -110)):
                    knob(K, (k - 1) * 0.040, -0.026, 0.0110, ("LAUT", "KANAL", "RAUSCH")[k], at=a)
                K = unit(C, 0, top - 0.327, W - 0.004, 0.126, "BELEUCHTUNG")
                for k, t in enumerate(("TAFEL", "ANZEIGE", "FLUT")):
                    knob(K, (k - 1) * 0.040, 0.014, 0.0100, t, at=20 + 50 * k)
                for k, t in enumerate(("NAV", "FORM", "TEST", "NACHT")):
                    toggle(K, (k - 1.5) * 0.030, -0.036, t, 1 if k % 2 else -1)
                K = unit(C, 0, -top + (L - 0.391) / 2, W - 0.004, L - 0.393, "KLIMA")
                v = (L - 0.393) / 2 - 0.050
                knob(K, -0.034, v - 0.010, 0.0140, "WÄRME", 9, -60)
                knob(K, 0.034, v - 0.010, 0.0140, "GEBLÄSE", 9, 80)
                sign(K, "KALT    WARM", -0.034, v - 0.036, 0.0036)
                for k, t in enumerate(("SCHEIBE", "FÜSSE", "HELM", "AUTO")):
                    key(K, (k % 2 - 0.5) * 0.056, v - 0.062 - 0.022 * (k // 2), t, 0.050, 0.0165, size=0.0052)
                turned(K, -0.030, v - 0.135, 0, [(0, 0.016), (0.004, 0.016), (0.005, 0.012), (0.002, 0.011)], "Steel", 16)      # sockets of helmet and lamp
                turned(K, 0.030, v - 0.135, 0, [(0, 0.016), (0.004, 0.016), (0.005, 0.012), (0.002, 0.011)], "Steel", 16)
                sign(K, "HELM", -0.030, v - 0.111, 0.0044)
                sign(K, "LAMPE", 0.030, v - 0.111, 0.0044)

    def walls(shift, room):
        """what hangs on the side walls between console and window"""
        x0, x1, hw0, hw1, sill0, sill1, floor = room
        S["dens"] = 1.0 if S["fine"] else 0.35
        hw = lambda x: hw0 + (hw1 - hw0) * (x - x0) / (x1 - x0)
        sill = lambda x: sill0 + (sill1 - sill0) * (x - x0) / (x1 - x0)
        low = floor + 0.55
        for s in (1, -1):
            d = Vector((1, s * (hw1 - hw0) / (x1 - x0), 0)).normalized()
            slope = lambda x: Vector((x, s * (hw(x) - 0.002), 0))
            # rounded rail below the window, ribs and padded panels between them
            pipe([Vector((x, s * (hw(x) - 0.040), sill(x) - 0.004)) for x in np.linspace(x0, x1 - 0.02, 7)], 0.028, "Hood", 12)
            pipe([Vector((x, s * (hw(x) - 0.006), sill(x) + 0.010)) for x in np.linspace(x0, x1 - 0.02, 7)], 0.021, "Tread", 8)      # closes the gap to the window frame
            n = 6
            for k in range(n + 1):
                x = x0 + 0.03 + (x1 - x0 - 0.10) * k / n
                F = Frame((x, s * (hw(x) - 0.012), (sill(x) + low) / 2), d * s, (0, 0, 1))
                block(F, (0, 0, 0), (0.022, sill(x) - low - 0.03, 0.030), "Tub", 0.25)
                if k < n:
                    xm = x + (x1 - x0 - 0.10) / n / 2
                    w = (x1 - x0 - 0.10) / n - 0.034
                    h = sill(xm) - low - 0.06
                    F = Frame((xm, s * (hw(xm) - 0.006), (sill(xm) + low) / 2 - 0.005), d * s, (0, 0, 1))
                    block(F, (0, 0, 0), (w, h, 0.018), "Liner", 0.45, 2, dens=2.1)
                    for a in (-1, 1):
                        for b in (-1, 1):
                            screw(F, a * (w / 2 - 0.013), b * (h / 2 - 0.013), 0.009, 0.0045)
            # cables along the wall
            for j, r in enumerate((0.0065, 0.0045, 0.0055)):
                pipe([Vector((x, s * (hw(x) - 0.026 - 0.002 * j), low + 0.020 + 0.013 * j + 0.004 * math.sin(x * 19 + j * 2))) for x in np.linspace(x0 + 0.05, x1 - 0.1, 9)], r, "Hose", 6)
            if not S["fine"]:
                continue
            at = lambda x, z, w=0.040: Frame((x, s * (hw(x) - w), z), d * s, (0, 0, 1))
            if s == 1:      # door lever with its plate; map pocket
                F = at(3.34, 0.190)
                S["dens"] = 2.7
                K = unit(F, 0, 0, 0.150, 0.082, "TÜR", 0.006, "Box")
                turned(K, -0.030, -0.008, 0, [(0, 0.021), (0.004, 0.021), (0.005, 0.016), (0.014, 0.0155), (0.0155, 0.0135)], "Steel", 20)
                turned(K, -0.030, -0.008, 0.0155, [(0, 0.0078), (0.005, 0.0078), (0.006, 0.0066)], "Tread", 6)      # bolt
                for k in range(9):      # its way, as an arc
                    a, b = math.radians(-38 + 9 * k), math.radians(-38 + 9 * k + 6)
                    line(K, -0.030 + 0.046 * math.cos(a), -0.008 + 0.046 * math.sin(a), -0.030 + 0.046 * math.cos(b), -0.008 + 0.046 * math.sin(b), 0.0016)
                pipe([K.p(-0.030, -0.008, 0.010), K.p(-0.012, -0.005, 0.012), K.p(0.000, -0.002, 0.026), K.p(0.014, 0.000, 0.030)], [0.0070, 0.0066, 0.0060, 0.0060], "Steel", 10, steps=3)
                pipe([K.p(0.012, 0.000, 0.030), K.p(0.015, 0.000, 0.030), K.p(0.055, 0.004, 0.030), K.p(0.060, 0.0045, 0.030)], [0.0070, 0.0086, 0.0092, 0.0070], "Yellow", 12)
                for k in range(4):
                    pipe([K.p(0.021 + 0.009 * k, 0.0006 + 0.0009 * k, 0.030), K.p(0.024 + 0.009 * k, 0.0009 + 0.0009 * k, 0.030)], 0.0097, "Yellow", 12)
                sign(K, "AUF", 0.052, 0.020, 0.0060)
                sign(K, "ZU", 0.052, -0.022, 0.0060)
                S["dens"] = 1.0
                F = at(3.02, 0.165)
                for k, (u, v, a) in enumerate(((-0.035, 0.040, 3), (0.030, 0.034, -4), (0.000, 0.046, 1))):      # folded maps
                    Q = F.sub(u, v, 0.004 + 0.0035 * k, a)
                    block(Q, (0, 0, 0), (0.095, 0.120, 0.003), "Paper", 0.2, dens=1.6)
                    sign(Q.sub(0, 0, 0.0015), ("KARTE 2", "TORMENTA", "ISLA NORD")[k], 0, 0.050, 0.0085, "Black")
                    line(Q.sub(0, 0, 0.0015), -0.040, 0.043, 0.040, 0.043, 0.0010, "Black")
                block(F, (0, -0.022, 0.010), (0.205, 0.108, 0.022), "Olive", 0.35, 2, dens=1.6)
                block(F, (0, 0.029, 0.021), (0.209, 0.012, 0.006), "Belt", 0.3, dens=1.6)      # hem
                for a in (-1, 1):
                    block(F, (0.062 * a, -0.014, 0.0225), (0.024, 0.100, 0.004), "Belt", 0.3, dens=1.6)
                    block(F, (0.062 * a, -0.006, 0.0255), (0.032, 0.020, 0.006), "Steel", 0.3)
                block(F, (0, -0.045, 0.0220), (0.070, 0.030, 0.002), "Box", 0.2, dens=2)
                sign(F.sub(0, 0, 0.0230), "KARTEN", 0, -0.045, 0.0110)
            else:           # lamp on a coiled cord, breakers, hose of the mask
                F = at(3.36, 0.185)
                S["dens"] = 2.7
                K = unit(F, 0, 0, 0.170, 0.090, "SICHERUNGEN", 0.006, "Box")
                for a in range(8):
                    for b in range(3):
                        breaker(K, (a - 3.5) * 0.0185, 0.016 - 0.0195 * b)
                        sign(K, str(3 + (a * 7 + b * 5) % 9), (a - 3.5) * 0.0185, 0.0075 - 0.0195 * b, 0.0034)
                S["dens"] = 1.0
                F = at(3.10, 0.235)
                block(F, (0, 0, 0.006), (0.05, 0.04, 0.03), "Box", 0.25)
                c = F.p(0, 0.01, 0.05)
                e = c + Vector((0.055, 0.016, 0.012))
                pipe([c - (e - c) * 0.3, c, c, e, e, e + (e - c) * 0.12], [0.012, 0.014, 0.017, 0.017, 0.020, 0.019], "Knob", 12)
                coil = [F.p(-0.016, -0.004, 0.030), F.p(-0.016, -0.014, 0.026)] + [F.p(-0.02 + 0.0085 * math.cos(t) - 0.0006 * t, -0.022 - 0.00122 * t, 0.016 + 0.0085 * math.sin(t)) for t in np.arange(0, 2 * math.pi * 15, math.pi / 3.5)] + [F.p(-0.085, -0.150, 0.010), F.p(-0.090, -0.170, -0.004)]
                pipe(coil, 0.0027, "Hose", 5)
                pipe([(2.70, -0.42, 0.20), (2.73, -0.37, 0.17), (2.78, -0.31, 0.10), (2.86, -0.275, 0.02), (2.95, -0.262, -0.10), (2.93, -0.25, -0.22)], 0.013, "Hose", 12, steps=5)

    # ------------------------------------------------------------ seat, floor, feet
    def seat(x, floor, shift_y=0.0):
        S["dens"] = 0.8 if S["fine"] else 0.4
        back = math.radians(-9)
        B = Frame((x - 0.255, 0, floor + 0.34), (0, -1, 0), (math.sin(back), 0, math.cos(back)))      # front of the back rest
        P = Frame((x - 0.02, 0, floor + 0.335), (0, -1, 0), (1, 0, 0.10))                              # top of the pan
        block(B, (0, 0.33, -0.060), (0.50, 0.80, 0.050), "Shell", 0.25, 2)
        for s in (-1, 1):
            block(B, (0.262 * s, 0.26, 0.02), (0.022, 0.56, 0.20), "Shell", 0.4, 2)                     # side wings
            block(P, (0.232 * s, -0.02, -0.035), (0.030, 0.44, 0.11), "Shell", 0.35, 2)
        for k in range(4):                                                                           # cushions in segments
            h = (0.155, 0.155, 0.155, 0.140)[k]
            block(B, (0, 0.085 + 0.162 * k, -0.018), (0.40 - 0.012 * k, h, 0.060), "Seat", 0.40, 3)
        for k in range(2):
            for s in (-1, 1):
                block(P, (0.102 * s, -0.105 + 0.205 * k, -0.022), (0.198, 0.200, 0.066), "Seat", 0.40, 3)
        block(P, (0, 0.215, -0.050), (0.40, 0.055, 0.05), "Seat", 0.45, 2)
        block(B, (0, 0.745, -0.015), (0.27, 0.15, 0.075), "Seat", 0.40, 3)                            # head rest
        block(P, (0, -0.02, -0.17), (0.34, 0.36, 0.22), "Dark", 0.1)
        for s in (-1, 1):
            strap([B.p(0.055 * s, 0.70, 0.030), B.p(0.070 * s, 0.60, 0.022), B.p(0.082 * s, 0.35, 0.018), B.p(0.075 * s, 0.12, 0.022), P.p(0.050 * s, -0.10, 0.030), P.p(0.022 * s, 0.01, 0.028)], 0.045, (0, 1, 0), dens=1.0)
            strap([P.p(0.215 * s, -0.16, 0.0), P.p(0.16 * s, -0.10, 0.025), P.p(0.09 * s, -0.01, 0.030), P.p(0.03 * s, 0.025, 0.028)], 0.045, [(1, 0, 0.1), (0.9, 0.2 * s, 0), (0.8, 0.5 * s, 0), (0.8, 0.6 * s, 0)], dens=1.0)
            block(B, (0.080 * s, 0.24, 0.024), (0.056, 0.030, 0.008), "Steel", 0.3)
        strap([P.p(0, 0.02, 0.028), P.p(0, 0.13, 0.022), P.p(0, 0.235, 0.0), P.p(0, 0.255, -0.06)], 0.045, (0, 1, 0), dens=1.0)
        D = P.sub(0, 0.02, 0.030)
        turned(D, 0, 0, 0, [(0, 0.027), (0.009, 0.027), (0.012, 0.024)], "Steel", 20, dens=1.6)
        turned(D, 0, 0, 0.012, [(0, 0.019), (0.004, 0.019), (0.006, 0.016)], "Knob", 16, dens=2.0)
        block(D, (0, 0, 0.020), (0.006, 0.030, 0.006), "RedK", 0.3)
        sign(D.sub(0, 0, 0.0180), "AUF", 0.0092, 0, 0.0040)

    def floor_(x0, x1, floor, hw):
        S["dens"] = 0.7 if S["fine"] else 0.3
        F = Frame(((x0 + x1) / 2, 0, floor + 0.006), (0, -1, 0), (1, 0, 0))
        n = 4
        for k in range(n):
            for s in (-1, 1):
                v = ((k + 0.5) / n - 0.5) * (x1 - x0 - 0.1)
                block(F, (s * hw * 0.47, v, 0), (hw * 0.90, (x1 - x0 - 0.1) / n - 0.008, 0.012), "Floor", 0.2)
                for a in (-1, 1):
                    for b in (-1, 1):
                        screw(F, s * hw * 0.47 + a * hw * 0.40, v + b * ((x1 - x0 - 0.1) / n / 2 - 0.02), 0.006, 0.006)
        for s in (-1, 1):      # pedals: plate with a tread, heel rest, lever
            A = Frame((x1 - 0.36, 0.205 * s, floor + 0.19), (0, -1, 0), (0.50, 0, 0.87))
            block(A, (0, 0, 0), (0.105, 0.150, 0.014), "Steel", 0.3)
            for k in range(6):
                block(A, (0, -0.055 + 0.022 * k, 0.009), (0.088, 0.010, 0.007), "Tread", 0.3)
            pipe([A.p(0, -0.06, -0.01), A.p(0, -0.10, -0.06), (x1 - 0.30, 0.205 * s, floor + 0.02)], 0.013, "Steel", 8)
            pipe([A.p(0.045 * s, 0.02, -0.01), A.p(0.045 * s, 0.05, -0.11), (x1 - 0.08, 0.23 * s, floor + 0.20)], 0.009, "Steel", 8)

    def pedestal(shift):
        """between the knees, below the panel"""
        S["dens"] = 3.6 if S["fine"] else 0.4
        F = Frame(Vector((3.508, 0, -0.052)) + shift, (0, -1, 0), (math.sin(math.radians(14)), 0, math.cos(math.radians(14))))
        block(F, (0, -0.17, -0.055), (0.200, 0.58, 0.10), "Tub", 0.10, dens=0.2)
        K = unit(F, 0, 0.060, 0.186, 0.100, "WAFFEN", 0.007)
        guard(K, -0.070, -0.003, "HAUPT")
        for k, t in enumerate(("KANONE", "RAKETE", "LENK", "FACKEL")):
            key(K, -0.030 + 0.0335 * k, 0.014, t, 0.0300, 0.0165, size=0.0052)
            tile(K, -0.030 + 0.0335 * k, -0.006, 0.0300, 0.0105, "BEREIT", "Advise", 0.0056, "Digit")
        sign(K, "SCHARF", -0.070, -0.0345, 0.0040)
        for k in range(4):
            toggle(K, -0.030 + 0.0335 * k, -0.030, None, 1 if k % 3 else -1)
        K = unit(F, 0, -0.045, 0.186, 0.106, "NAVIGATION", 0.007)
        block(K, (-0.040, 0.004, 0.002), (0.086, 0.060, 0.007), "Bezel", 0.15)
        cap(K, -0.040, 0.004, 0.0056, 0.074, 0.048, 0.0005, "Dark", 0.99)
        Q = K.sub(0, 0, 0.0062)
        for k, t in enumerate(("PISTE     09", "TORMENTA  E", "11.0 KM", "KURS 084")):
            sign(Q, t, -0.040, 0.020 - 0.0108 * k, 0.0066, "Digit")
        for k in range(9):
            key(K, 0.034 + 0.0185 * (k % 3), 0.024 - 0.0155 * (k // 3), ("N", "+", "-", "W", "OK", "O", "S", "<", ">")[k], 0.0150, 0.0120, size=0.0058)
        for k, t in enumerate(("WEG", "ZIEL", "HEIM", "MARKE")):
            key(K, -0.068 + 0.0195 * k, -0.0375, t, 0.0172, 0.0095, size=0.0038)
        knob(K, 0.066, -0.032, 0.0080, None, 7, 30, 0.011)
        K = unit(F, 0, -0.150, 0.186, 0.096, None, 0.007)      # cover of the wiring with a grille and two plugs
        block(K, (-0.018, 0.004, 0.0005), (0.116, 0.056, 0.003), "Dark", 0.1)
        for k in range(6):
            block(K.sub(-0.018, -0.018 + 0.0092 * k, 0.003, 0), (0, 0, 0), (0.116, 0.0042, 0.006), "Bezel", 0.3)
        for k in (-1, 1):
            turned(K, 0.066, 0.004 + 0.018 * k, 0, [(0, 0.011), (0.006, 0.011), (0.007, 0.0085), (0.002, 0.008)], "Steel", 14)

    def stick():
        """origin = its lower end"""
        S["dens"] = 1.9
        part("Stick")
        turned(Frame((0, 0, -0.02), (0, -1, 0), (1, 0, 0)), 0, 0, 0, [(0, 0.055), (0.015, 0.050), (0.030, 0.040), (0.038, 0.042), (0.055, 0.030), (0.062, 0.032), (0.080, 0.020), (0.095, 0.017)], "Tread", 18, dens=0.6)      # rubber boot
        pipe([(0, 0, 0.05), (0.006, 0, 0.16), (-0.020, 0, 0.24)], 0.0125, "Steel", 12, dens=0.6, steps=3)
        pipe([(-0.016, 0, 0.225), (-0.030, 0, 0.255), (-0.038, 0, 0.30), (-0.034, 0, 0.345), (-0.020, 0, 0.375)], [0.0175, 0.0215, 0.0195, 0.0225, 0.0240], "Grip", 14, steps=3)
        for k in range(4):      # hollows of the fingers
            turned(Frame((-0.008 - 0.002 * k, 0, 0.262 + 0.021 * k), (0, 1, 0), (0, 0, 1)), 0, 0, 0, [(0, 0.016), (0.0045, 0.013), (0.0055, 0.006)], "Grip", 10, dens=0.6)
        H = Frame((-0.030, 0, 0.392), (0, -1, 0), (0.55, 0, 0.83))      # head, looks at the pilot
        block(H, (0, 0, 0), (0.064, 0.052, 0.040), "Grip", 0.30, 3)
        T = H.sub(0, 0, 0.020)
        turned(T, -0.014, 0.008, 0, [(0, 0.0088), (0.003, 0.0084), (0.004, 0.004), (0.008, 0.004), (0.009, 0.0066), (0.012, 0.0060)], "Knob", 10)
        turned(T, 0.014, 0.010, 0, [(0, 0.0076), (0.0035, 0.0070), (0.005, 0.0055)], "RedK", 12)
        turned(T, 0.016, -0.012, 0, [(0, 0.0055), (0.003, 0.0050), (0.004, 0.004)], "Yellow", 10)
        cap(T, -0.014, -0.014, 0, 0.012, 0.009, 0.004, "Key")
        pipe([(0.008, 0, 0.375), (0.022, 0, 0.362), (0.020, 0, 0.340), (0.010, 0, 0.330)], 0.0045, "RedK", 8, steps=2)      # trigger
        pipe([(-0.005, 0.016, 0.20), (0.008, 0.020, 0.12), (0.010, 0.018, 0.04)], 0.0035, "Hose", 6)
        part("Collective")      # origin = its hinge, points forward and up; lifts around Y
        pipe([(0, 0, 0), (0.20, 0, 0.028), (0.30, 0, 0.05)], 0.0135, "Steel", 12, dens=0.6)
        pipe([(0.265, 0, 0.043), (0.275, 0, 0.045), (0.40, 0, 0.068), (0.41, 0, 0.070)], [0.017, 0.0215, 0.0225, 0.019], "Grip", 14)
        for k in range(7):
            x = 0.285 + 0.016 * k
            A = Frame((x, 0, 0.045 + (x - 0.275) * 0.184), (0, 1, 0), (-0.18, 0, 0.98))
            turned(A, 0, 0, 0, [(0, 0.0238), (0.005, 0.0238)], "Grip", 12, dens=0.5)
        H = Frame((0.438, 0, 0.092), (0, -1, 0), (0.92, 0, -0.10))
        block(H, (0, 0, -0.004), (0.062, 0.066, 0.040), "Grip", 0.30, 3)
        T = H.sub(0, 0, 0.016)
        toggle(T, -0.016, 0.012, None, 1)
        turned(T, 0.014, 0.014, 0, [(0, 0.0076), (0.0035, 0.0070), (0.005, 0.0055)], "Yellow", 12)
        turned(T, 0.0, -0.014, 0, [(0, 0.0088), (0.003, 0.0084), (0.004, 0.004), (0.008, 0.004), (0.009, 0.0066), (0.012, 0.0060)], "Knob", 10)

    def tub(x0, x1, floor, hw0, hw1, sill0, sill1):
        def f(bm):
            P = lambda x, y, z: bm.verts.new((x, y, z))
            lo = [P(x0, hw0 - 0.10, floor), P(x1, hw1 - 0.10, floor), P(x1, -hw1 + 0.10, floor), P(x0, -hw0 + 0.10, floor)]
            mi = [P(x0, hw0, floor + 0.45), P(x1, hw1, floor + 0.45), P(x1, -hw1, floor + 0.45), P(x0, -hw0, floor + 0.45)]
            hi = [P(x0, hw0 - 0.01, sill0), P(x1, hw1 - 0.01, sill1), P(x1, -hw1 + 0.01, sill1), P(x0, -hw0 + 0.01, sill0)]
            bm.faces.new(lo)
            for a, b in ((lo, mi), (mi, hi)):
                for i in range(4):
                    bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        raw(f, "Tub", 20, 0.5, recalc=False)
        if S["fine"]:      # frames and a stringer of the side walls
            for s in (-1, 1):
                wall = lambda x, v: Frame((x, s * (hw0 + (hw1 - hw0) * (x - x0) / (x1 - x0) - 0.10 + 0.10 * v / 0.45 - 0.004), floor + v), (1, 0, 0) if s > 0 else (-1, 0, 0), (0, 0.10 * s, 0.45))
                for x in (3.42, 3.60, 3.78):
                    F = wall(x, 0.24)
                    block(F, (0, 0, 0.004), (0.030, 0.44, 0.016), "Tub", 0.25, dens=0.8)
                    for k in range(8):
                        screw(F, 0, -0.19 + 0.054 * k, 0.012, 0.0040)
                F = wall(3.62, 0.22)
                block(F, (0, 0, 0.002), (0.60, 0.022, 0.012), "Tub", 0.25, dens=0.8)
                pipe([wall(x, 0.285 + 0.006 * math.sin(x * 23)).p(0, 0, 0.018) for x in np.linspace(3.35, 3.92, 9)], 0.0055, "Hose", 7)
                pipe([wall(x, 0.300 + 0.006 * math.sin(x * 19)).p(0, 0, 0.018) for x in np.linspace(3.35, 3.92, 9)], 0.0042, "Hose", 7)

    # ------------------------------------------------------------ both seats
    part("Cockpit")
    EYE, REAR = Vector(g["EYE"]), Vector(g["EYE_REAR"])
    none, back = Vector((0, 0, 0)), REAR - EYE
    tub(2.66, 4.03, -0.52, 0.475, 0.435, 0.345, 0.24)
    dash(none, 0.405)
    hood(none, 0.440)
    pedestal(none)
    consoles(none, 0.428, 2.72, 3.44)
    walls(none, (2.66, 4.03, 0.475, 0.435, 0.345, 0.24, -0.52))
    seat(2.98, -0.52)
    floor_(2.66, 4.03, -0.52, 0.37)
    # base of the windscreen: duct for the warm air with its slots
    S["dens"] = 1.0
    D = Frame((3.985, 0, 0.268), (0, -1, 0), (0.95, 0, -0.30))
    block(D, (0, 0, -0.006), (0.70, 0.050, 0.020), "Box", 0.3, 2)
    for k in range(15):
        block(D, ((k - 7) * 0.044, 0, 0.0040), (0.032, 0.008, 0.0016), "Dark", 0.1)
    # window frames: a second, narrower frame inside with a rubber seal on both sides and screws
    sf, sm, gt, ge, pt = (Vector(g[k]) for k in ("SILL_F", "SILL_M", "G_TOP", "G_END", "P_TOP"))
    flip = lambda p: Vector((p.x, -p.y, p.z))
    S["dens"] = 1.9
    bars = [(f(a), f(b), r) for f in (lambda p: p, flip) for a, b, r in ((sf, gt, 0.027), (gt, ge, 0.027), (sm, ge, 0.027), (sf, sm, 0.027), (Vector((3.30, 0.452, 0.315)), Vector((3.15, 0.307, 0.88)), 0.018))]
    bars += [(flip(p), p, 0.027) for p in (gt, ge)]
    for a, b, r in bars:
        d = (b - a).normalized()
        h = d.cross(Vector((0, 0, 1))).normalized()
        e = d.cross(h)
        mid = (a + b) / 2
        to = EYE - mid
        for n, side, half, wide in ((h, e, r * 1.05, r * 1.5), (e, h, r * 0.75, r * 2.1)):      # both faces that are seen from the seat
            if n.dot(to) < 0:
                n = -n
            if n.dot(to.normalized()) < 0.22:
                continue
            F = Frame(mid + n * half, d.cross(n) if d.cross(n).cross(d).dot(n) > 0 else n.cross(d), d)
            L = (b - a).length - 0.075
            block(F, (0, 0, 0.003), (wide * 0.62, L, 0.010), "Tread" if abs(n.z) < 0.6 and max(a.z, b.z) < 0.5 else "Box", 0.3)      # a narrow strip of it in the sun looked like a slit
            for k in (-1, 1):
                block(F, (k * wide * 0.42, 0, 0.001), (wide * 0.15, L, 0.008), "Tread", 0.35)
            m = max(2, int(L / 0.050))
            for k in range(m):
                screw(F, 0, ((k + 0.5) / m - 0.5) * L, 0.008, 0.0034)
            for v in ((round(m * 0.25) / m - 0.5) * L, (round(m * 0.75) / m - 0.5) * L):      # joints halfway between two screws
                line(F.sub(0, 0, 0.008), -wide * 0.30, v, wide * 0.30, v, 0.0012, "Black")
    for s in (1, -1):      # rubber lip along the sill
        pipe([Vector((p.x, (p.y - 0.031) * s, p.z + 0.018)) for p in (sf, sf.lerp(sm, 0.5), sm)], 0.011, "Tread", 8)
    # handles to climb in, at the posts of the windscreen
    for s in (1, -1):
        a, b = Vector((3.86, 0.385 * s, 0.42)), Vector((3.69, 0.335 * s, 0.63))
        o = Vector((-0.034, -0.034 * s, -0.012))
        pipe([a, a + o, a.lerp(b, 0.15) + o * 1.5, a.lerp(b, 0.85) + o * 1.5, b + o, b], 0.0085, "Knob", 10, steps=4)
    # wall between the seats, glass shield on it
    W = Frame((2.63, 0, 0.18), (0, -1, 0), (0, 0, 1))
    block(W, (0, 0.03, 0), (0.95, 0.74, 0.035), "Tub", 0.2, dens=0.5)
    S["fine"] = False
    tub(1.24, 2.60, -0.20, 0.52, 0.50, 0.53, 0.36)
    dash(back, 0.405)
    hood(back + Vector((0, 0, -0.01)), 0.440)
    pedestal(back)
    consoles(back, 0.455, 2.72, 3.44)
    walls(none, (1.24, 2.60, 0.52, 0.50, 0.53, 0.36, -0.20))
    seat(1.66, -0.20)
    floor_(1.24, 2.60, -0.20, 0.40)
    R = Frame((1.27, 0, 0.72), (0, -1, 0), (0, 0, 1))
    block(R, (0, 0, 0), (0.86, 0.96, 0.05), "Tub", 0.2, dens=0.5)
    for k in range(3):
        block(R, ((k - 1) * 0.26, 0.20, 0.03), (0.22, 0.30, 0.03), "Liner", 0.4, 2)

    # ------------------------------------------------------------ pictures of the displays
    part("Screens")      # of both seats, side by side: UV u 0..0.5 left one, 0.5..1 right one
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    up = math.radians(25)
    for sh in (none, back):
        F = Frame(Vector((3.600, 0, 0.247)) + sh, (0, -1, 0), (math.sin(up), 0, math.cos(up)))
        for i, u in enumerate((-0.160, 0.160)):
            h = GLASS / 2 - 0.002
            f = bm.faces.new([bm.verts.new(F.p(u + a * h, b * h, 0.0050)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            for l, t in zip(f.loops, ((0, 0), (0.5, 0), (0.5, 1), (0, 1))):
                l[uv].uv = (t[0] + 0.5 * i, t[1])
    me = bpy.data.meshes.new("screens")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("screens", me)
    bpy.context.collection.objects.link(o)
    g["PARTS"]["Screens"].append(o)
    S["fine"] = True
    stick()

    # ------------------------------------------------------------ crew
    def figure(x, floor):
        """a friendly person with a helmet, belted in"""
        zs = floor + 0.345
        S["dens"] = 0.48
        body = g["body"]
        done(body([(x - 0.24, (0.10, zs + 0.02), (0.15, zs + 0.08), (0.18, zs + 0.40), (0.09, zs + 0.52)), (x - 0.10, (0.15, zs), (0.19, zs + 0.08), (0.215, zs + 0.42), (0.08, zs + 0.545)), (x + 0.05, (0.11, zs + 0.03), (0.15, zs + 0.10), (0.155, zs + 0.38), (0.06, zs + 0.49))], 8, "Vest", 0.08, seg=3))
        C = Frame((x + 0.052, 0, zs + 0.25), (0, 1, 0), (-0.12, 0, 1))
        for u, v, a, b, d in ((0.075, 0.02, 0.075, 0.10, 0.032), (-0.075, 0.02, 0.075, 0.10, 0.032), (0.075, -0.10, 0.085, 0.09, 0.038), (-0.075, -0.10, 0.085, 0.09, 0.038), (0.070, 0.12, 0.055, 0.055, 0.026)):
            block(C, (u, v, 0.005), (a, b, d), "Vest", 0.28, 2)
            block(C, (u, v + b * 0.32, 0.007 + d / 2), (a * 1.02, b * 0.34, 0.005), "Vest", 0.3)
        for s in (1, -1):
            strap([(x - 0.06, 0.055 * s, zs + 0.56), (x + 0.045, 0.085 * s, zs + 0.47), (x + 0.085, 0.062 * s, zs + 0.30), (x + 0.10, 0.030 * s, zs + 0.13)], 0.042, (0, 1, 0))
            pipe([(x - 0.10, 0.095 * s, zs + 0.05), (x + 0.10, 0.115 * s, zs + 0.095), (x + 0.30, 0.13 * s, zs + 0.105), (x + 0.42, 0.13 * s, zs + 0.03), (x + 0.56, 0.125 * s, zs - 0.18)], [0.088, 0.088, 0.072, 0.072, 0.052], "Cloth", 12, steps=3)
            pipe([(x + 0.55, 0.125 * s, zs - 0.15), (x + 0.59, 0.125 * s, zs - 0.24)], [0.056, 0.052], "Tread", 12)
            pipe([(x + 0.55, 0.125 * s, zs - 0.245), (x + 0.64, 0.125 * s, zs - 0.235), (x + 0.72, 0.125 * s, zs - 0.215), (x + 0.75, 0.125 * s, zs - 0.21)], [0.046, 0.046, 0.038, 0.020], "Tread", 10)
            hand = (x + 0.19, 0.015, zs + 0.085) if s < 0 else (x + 0.20, 0.30, zs - 0.02)
            pipe([(x - 0.09, 0.185 * s, zs + 0.455), (x - 0.07, 0.25 * s, zs + 0.34), (x - 0.03, 0.27 * s, zs + 0.19), (x + 0.07, 0.24 * s if s < 0 else 0.29, zs + 0.13), hand], [0.066, 0.060, 0.053, 0.046, 0.034], "Cloth", 12, steps=3)
            e = Vector(hand)
            H = Frame(e, (0, -1, 0), (0.9, 0, 0.2))
            block(H, (0, 0.012, 0), (0.070, 0.075, 0.045), "Glove", 0.42, 2)
            for k in range(4):
                u = -0.026 + 0.0175 * k
                pipe([H.p(u, 0.045, 0.006), H.p(u, 0.066, -0.004), H.p(u, 0.060, -0.026), H.p(u, 0.040, -0.034)], 0.0092, "Glove", 7)
        pipe([(x - 0.085, 0, zs + 0.50), (x - 0.055, 0, zs + 0.64)], [0.066, 0.056], "Skin", 12)
        pipe([(x - 0.090, 0, zs + 0.52), (x - 0.080, 0, zs + 0.565)], [0.088, 0.070], "Cloth", 14)
        c = Vector((x - 0.03, 0, zs + 0.715))
        def shell(bm, r, keep, sub=3, sc=(1.06, 0.95, 1.0)):
            bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if not keep(v.co / r)], context="VERTS")
            bm.transform(Matrix.Translation(c + Vector((0, 0, 0.015))) @ Matrix.Diagonal((*sc, 1)))
        def face(bm):
            bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.092)
            for v in bm.verts:      # chin, jaw, nose
                q = v.co / 0.092
                v.co.x += 0.020 * max(0, q.x) * max(0, -q.z) ** 1.5 + 0.022 * math.exp(-((q.y / 0.20) ** 2 + ((q.z + 0.12) / 0.26) ** 2)) * (q.x > 0.5)
                v.co.y *= 1 - 0.26 * max(0, -q.z) ** 1.5
            bm.transform(Matrix.Translation(c + Vector((0.018, 0, -0.022))) @ Matrix.Diagonal((1, 0.84, 1.16, 1)))
        raw(face, "Skin", 80)
        raw(lambda bm: shell(bm, 0.137, lambda q: not (q.z < -0.62 or (q.x > 0.42 and q.z < -0.02) or (q.x > 0.15 and q.z < -0.45))), "Helmet", 70, recalc=False)
        raw(lambda bm: shell(bm, 0.143, lambda q: q.x > 0.22 and -0.34 < q.z < 0.42 and abs(q.y) < 0.90), "Visor", 70, recalc=False)
        raw(lambda bm: shell(bm, 0.146, lambda q: q.x > 0.10 and 0.30 < q.z < 0.62 and abs(q.y) < 0.92), "Helmet", 70, recalc=False)
        for s in (1, -1):
            E = Frame(c + Vector((-0.005, 0.122 * s, -0.035)), (-s, 0, 0), (0, 0, 1))
            turned(E, 0, 0, -0.01, [(0, 0.050), (0.022, 0.048), (0.030, 0.038), (0.032, 0.02)], "Helmet", 16)
            strap([c + Vector((0.02, 0.105 * s, -0.07)), c + Vector((0.05, 0.060 * s, -0.125)), c + Vector((0.055, 0.0, -0.135))], 0.018, (1, 0, 0.3))
        pipe([c + Vector((0.02, 0.138, -0.055)), c + Vector((0.095, 0.095, -0.090)), c + Vector((0.122, 0.030, -0.085))], 0.0045, "Hose", 6, steps=3)
        block(Frame(c + Vector((0.124, 0.018, -0.084)), (0, 1, 0), (0, 0, 1)), (0, 0, 0), (0.030, 0.018, 0.014), "Dark", 0.35)
        M = Frame(c + Vector((0.155, -0.046, 0.010)), (0, 1, 0), (0, 0, 1))      # the little display before one eye
        pipe([M.p(-0.055, -0.02, -0.06), M.p(-0.035, -0.012, -0.010), M.p(0, 0, 0)], 0.008, "Dark", 8)
        block(M, (0, 0, 0), (0.034, 0.040, 0.016), "Dark", 0.25)
        pipe([c + Vector((-0.10, -0.08, -0.06)), c + Vector((-0.15, -0.13, -0.18)), c + Vector((-0.12, -0.19, -0.33))], 0.009, "Hose", 8, steps=3)

    def sleeve(pts, radii, look="Cloth", n=16, seed=0):
        """cloth over an arm or leg: many rings with folds, tighter ones in the bends"""
        pts = [Vector(p) for p in pts]
        steps = 7
        q = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
        way, rr = [], []
        for i in range(1, len(q) - 2):
            bend = [max(0.0, 1 - (q[j] - q[j - 1]).normalized().dot((q[j + 1] - q[j]).normalized())) if 1 < j < len(q) - 2 else 0 for j in (i, i + 1)]
            for k in range(steps):
                t = k / steps
                a, b, c, d = q[i - 1:i + 3]
                way.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
                near = bend[0] * (1 - t) ** 2 + bend[1] * t ** 2
                rr.append((radii[i - 1] * (1 - t) + radii[i] * t, 0.018 + 0.11 * min(1, near * 2)))
        way.append(pts[-1])
        rr.append((radii[-1], 0.03))
        rings, side = [], None
        for i, p in enumerate(way):
            d = (way[min(i + 1, len(way) - 1)] - way[max(i - 1, 0)]).normalized()
            side = d.orthogonal().normalized() if side is None else (side - d * side.dot(d)).normalized()
            o = d.cross(side)
            ring = []
            for k in range(n):
                a = 2 * math.pi * k / n
                r, f = rr[i]
                r *= 1 + f * (math.sin(i * 1.9 + 2.2 * math.sin(a + seed) + seed) * 0.6 + 0.4 * math.sin(i * 3.1 + 2 * a + seed * 2))
                ring.append(p + (side * math.cos(a) + o * math.sin(a)) * r)
            rings.append(ring)
        return done(obj(loft(rings), look, 70))

    def fist(o, a, p, q, grip, elbow, upper, press, turn=-50):
        """gloved hand around a grip: o its middle, a along it towards the thumb, p the side of the palm, q where the fingers go round"""
        o, a, p, q = Vector(o), Vector(a).normalized(), Vector(p).normalized(), Vector(q).normalized()
        at = lambda deg, r, t: o + (p * math.cos(math.radians(deg)) + q * math.sin(math.radians(deg))) * r + a * t
        wrist = at(turn, 0.100, -0.030)
        for k in range(4):
            t, w = 0.028 - 0.0232 * k, (0.0112, 0.0116, 0.0112, 0.0100)[k]
            r = grip + w * 0.85
            reach = (150, 165, 160, 140)[k]
            lift = 0.006 if k == 0 else 0      # first finger rests on the trigger
            pipe([at(-14, r + 0.010, t), at(22, r + 0.013, t + lift * 0.4), at(66, r + 0.008, t + lift), at(reach - 42, r + 0.003, t + lift), at(reach, r, t + lift)], [w * 1.10, w * 1.16, w * 1.02, w, w * 0.80], "Glove", 10, steps=3)
            pipe([wrist.lerp(at(-14, r + 0.010, t), 0.12), at(-38, r + 0.027, t * 0.9), at(-14, r + 0.009, t)], [0.0195, 0.0180, w * 1.14], "Glove", 10, steps=3)      # back of the hand
            K = Frame(at(8, r + 0.0215, t + lift * 0.2), a, -p * math.sin(math.radians(8)) + q * math.cos(math.radians(8)))
            block(K, (0, 0, -0.003), (0.0160, 0.022, 0.007), "Tread", 0.45, 2)
            for g_ in (40, 84):      # seams across the fingers
                pipe([at(g_ - 2, r + 0.0075, t + lift * 0.8), at(g_ + 2, r + 0.0070, t + lift * 0.8)], w * 1.09, "Tread", 10)      # knuckle guard
        pipe([at(-58, 0.066, -0.016), at(-60, 0.046, 0.016), at(-88, 0.036, 0.040), press[0], press[1]], [0.021, 0.0200, 0.0152, 0.0130, 0.0104], "Glove", 10, steps=3)      # thumb
        out = (wrist - Vector(elbow)).normalized()
        pipe([wrist + out * 0.012, wrist, wrist - out * 0.045], [0.030, 0.0325, 0.0365], "Glove", 14)
        pipe([wrist - out * 0.018, wrist - out * 0.032], [0.0365, 0.0380], "Tread", 14)      # its strap
        e, u = Vector(elbow), Vector(upper)
        sleeve([wrist - out * 0.040, (wrist - out * 0.05).lerp(e, 0.45), e, e.lerp(u, 0.5), u], [0.0430, 0.050, 0.057, 0.061, 0.066], seed=a.x * 2)
        pipe([wrist - out * 0.038, wrist - out * 0.056], [0.0460, 0.0465], "Cloth", 14)      # hem

    def lap():
        """what the player sees of himself: the front seat, looking down"""
        x, floor = 2.98, -0.52
        zs = floor + 0.345
        S["dens"] = 0.9
        part("PilotLap")
        for s in (1, -1):
            hip, thigh, knee, shin, foot = Vector((x - 0.08, 0.100 * s, zs + 0.060)), Vector((x + 0.16, 0.130 * s, zs + 0.092)), Vector((x + 0.395, 0.168 * s, zs + 0.070)), Vector((x + 0.50, 0.190 * s, zs - 0.07)), Vector((3.565, 0.205 * s, floor + 0.165))
            sleeve([hip, thigh, knee, shin, foot], [0.088, 0.083, 0.070, 0.063, 0.053], n=18, seed=1.3 * s)
            pipe([foot + Vector((-0.012, 0, 0.040)), foot + Vector((0.010, 0, -0.045))], [0.059, 0.056], "Tread", 14)      # boot on the pedal
            sole = Frame(Vector((3.640, 0.205 * s, floor + 0.168)), (0, -1, 0), (0.50, 0, 0.87))
            pipe([foot + Vector((0.0, 0, -0.03)), sole.p(0, -0.035, 0.050), sole.p(0, 0.030, 0.046), sole.p(0, 0.085, 0.036)], [0.052, 0.049, 0.044, 0.026], "Tread", 12, steps=3)
            for k in range(5):
                block(sole, (0, -0.045 + 0.020 * k, 0.095 - 0.002 * k), (0.044, 0.0045, 0.006), "Belt", 0.3)
            pipe([hip + Vector((0, 0.058 * s, 0.066)), thigh + Vector((0, 0.062 * s, 0.056)), knee + Vector((0.01, 0.052 * s, 0.048)), shin + Vector((0.045, 0.045 * s, 0.01))], 0.0034, "Belt", 5, steps=5)      # seam of the trousers
            # pocket on the thigh with a flap
            T = Frame(thigh + Vector((0.07, 0.064 * s, 0.058)), (0, -1, 0.85 * s), (1, 0.16 * s, -0.10))
            if s > 0:
                block(T, (0, 0, 0), (0.082, 0.120, 0.010), "Cloth", 0.4, 2)
                block(T, (0, -0.040, 0.007), (0.086, 0.042, 0.005), "Cloth", 0.35)
                block(T, (0, -0.030, 0.011), (0.030, 0.014, 0.004), "Belt", 0.3)
            else:      # kneeboard
                B = Frame(thigh + Vector((0.100, 0, 0.088)), (0, -1, 0), (1, 0, -0.07))
                block(B, (0, 0, 0), (0.112, 0.160, 0.008), "Box", 0.3)
                block(B, (0, -0.006, 0.005), (0.096, 0.136, 0.002), "Paper", 0.1, dens=3.2)
                block(B, (0, 0.070, 0.008), (0.060, 0.016, 0.010), "Steel", 0.3)
                P = B.sub(0, 0, 0.0062)
                sign(P, "STARTLISTE", 0, 0.048, 0.0078, "Black")
                line(P, -0.040, 0.040, 0.040, 0.040, 0.0010, "Black")
                for k, t in enumerate(("TREIBSTOFF", "TRIEBWERK 1", "TRIEBWERK 2", "ROTOR 100 %", "WAFFEN", "FUNK TURM")):
                    sign(P, t, -0.006, 0.030 - 0.0145 * k, 0.0062, "Black")
                    for a, b in (((0.031, 0), (0.035, -0.004)), ((0.035, -0.004), (0.041, 0.005))) if k < 4 else ():
                        line(P, a[0], 0.030 - 0.0145 * k + a[1], b[0], 0.030 - 0.0145 * k + b[1], 0.0012, "Black")
                strap([thigh + Vector((0.10, 0.082, -0.01)), thigh + Vector((0.10, 0.058, 0.070)), thigh + Vector((0.10, -0.058, 0.070)), thigh + Vector((0.10, -0.082, -0.01))], 0.030, (1, 0, 0))
        part("HandStick")      # moves with the stick, same origin
        fist((-0.036, 0, 0.312), (0.10, 0, 1), (-0.5, -0.87, 0), (0.87, -0.5, 0), 0.0215, (-0.262, -0.262, 0.245), (-0.330, -0.215, 0.60), ((-0.066, 0.004, 0.360), (-0.040, 0.014, 0.392)))
        part("HandLever")      # moves with the lever, same origin
        fist((0.325, 0, 0.056), (1, 0, 0.19), (0, 0.75, 0.66), (0, 0.66, -0.75), 0.0220, (0.045, 0.062, 0.145), (0.075, -0.075, 0.47), ((0.385, 0.010, 0.100), (0.415, -0.008, 0.100)))

    lap()
    part("PilotRear")
    figure(1.66, -0.20)
    part("PilotFront")      # the same person, on the same place of the atlas: apache_pit.py gives it the finished mesh
    figure(2.98, -0.52)
