"""Cockpit of the Eurofighter as the pilot sees it: tub, side walls, panels with their switches, head-up display, glareshield,
canopy bow with mirrors, sills, ejection seat, stick and throttle, inner side of the canopy.

Run:  python Tools/make_eurofighter_panel.py
      blender -b -P Tools/build_eurofighter_cockpit.py -- [out_dir] [--noao] [--shots eye,down,...]

Panels and places come from eurofighter_layout.py, the canopy and the skin from eurofighter_shape.py. Nearly everything uses one
material (M_EfCockpit: atlas x vertex colour, which holds tint and baked occlusion). Writes cockpit_parts.json.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eurofighter_layout as L  # noqa: E402
import eurofighter_shape as Q  # noqa: E402
from cessna_mesh import Mesh  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = args[0] if args and not args[0].startswith("-") else os.path.join(HERE, "out", "eurofighter")
SHOTS = args[args.index("--shots") + 1].split(",") if "--shots" in args else []
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
random.seed(5)
SLOTS = ["M_EfCockpit", "M_EfMfdL", "M_EfMfdC", "M_EfMfdR", "M_EfHudGlass", "M_EfCanopyIn", "M_EfMirror"]
CK, ML, MC, MR, HG, CI = range(6)
BLACK, DARK, GUN, GREY, MID, LIGHT, OLIVE, RED, YEL, STEEL = ((0.030, 0.030, 0.032), (0.060, 0.062, 0.066), (0.095, 0.100, 0.106), (0.16, 0.17, 0.18), (0.26, 0.27, 0.28),
                                                              (0.62, 0.62, 0.60), (0.13, 0.135, 0.095), (0.70, 0.03, 0.02), (0.85, 0.60, 0.06), (0.75, 0.75, 0.74))
WHITE = (1, 1, 1)


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True                       # like the game
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def img(file, data=False):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(OUT, file))
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        return t
    if name == "M_EfCockpit":
        vc = nt.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        x = nt.nodes.new("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", "MULTIPLY"
        x.inputs[0].default_value = 1.0
        t = img("T_Ef_Cockpit.png")
        nt.links.new(t.outputs[0], x.inputs[6])
        nt.links.new(vc.outputs[0], x.inputs[7])
        nt.links.new(x.outputs[2], b.inputs["Base Color"])
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(img("T_Ef_Cockpit_ORM.png", True).outputs[0], sep.inputs[0])
        nt.links.new(sep.outputs[1], b.inputs["Roughness"])
        nt.links.new(sep.outputs[2], b.inputs["Metallic"])
        s2, c2, inv = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeCombineColor"), nt.nodes.new("ShaderNodeInvert")
        nt.links.new(img("T_Ef_Cockpit_N.png", True).outputs[0], s2.inputs[0])
        nt.links.new(s2.outputs[0], c2.inputs[0])
        nt.links.new(s2.outputs[1], inv.inputs["Color"])
        nt.links.new(inv.outputs[0], c2.inputs[1])
        nt.links.new(s2.outputs[2], c2.inputs[2])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(c2.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    elif name.startswith("M_EfMfd"):
        t = img(f"T_Ef_Mfd{name[-1]}.png")
        b.inputs["Base Color"].default_value = (0.004, 0.005, 0.006, 1)
        nt.links.new(t.outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = 1.2
        b.inputs["Roughness"].default_value = 0.25
    else:
        b.inputs["Base Color"].default_value = (0.05, 0.09, 0.07, 1)
        b.inputs["Alpha"].default_value = 0.10 if name == "M_EfHudGlass" else 0.02
        b.inputs["Roughness"].default_value = 0.03
        m.surface_render_method = "BLENDED"
    return m


MATS = [material(n) for n in SLOTS]


def B(f, r, u):
    """(forward, right, up) from the eye -> aircraft axes"""
    return Vector((L.EYE[0] + f, L.EYE[1] - r, L.EYE[2] + u))


def D(f, r, u):
    return Vector((f, -r, u))


def frame(o, x, y):
    x, y = x.normalized(), y.normalized()
    return Matrix.Translation(o) @ Matrix((x, y, x.cross(y))).transposed().to_4x4()


class Ck(Mesh):
    """`mat` is the name of a surface pattern of the atlas ("paint", "rubber", ...) or the number of another slot"""
    M = Matrix()

    def face(self, vs, mat, colour=WHITE, uvfn=None, smooth=True):
        if isinstance(mat, str):
            if uvfn is None:
                uvfn = self.tile(mat, [v.co for v in vs])
            mat = CK
        return super().face(vs, mat, colour, uvfn or (lambda p: (0.5, 0.5)), smooth)

    def tile(self, name, ps):
        x, y, w, h = L.REG[name]
        t = L.TILE.get(name, 0.2)
        tx_, ty_ = t, t * h / w
        a, b, c = ps[0], ps[1], ps[2]
        n = (b - a).cross(c - a)
        if n.length < 1e-12 and len(ps) > 3:
            n = (c - a).cross(ps[3] - a)
        k = max(range(3), key=lambda i: abs(n[i]))
        i, j = [(1, 2), (0, 2), (0, 1)][k]
        cen = sum(ps, Vector()) / len(ps)
        ci, cj = math.floor(cen[i] / tx_), math.floor(cen[j] / ty_)
        cl = lambda v: min(max(v, 0.004), 0.996)      # noqa: E731
        return lambda p: ((x + cl(p[i] / tx_ - ci) * w) / L.ATLAS, 1 - (y + (1 - cl(p[j] / ty_ - cj)) * h) / L.ATLAS)

    def place(self, M, fn, *a, **k):
        """build with fn in local axes, then move it into the frame M"""
        n = len(self.bm.verts)
        fn(*a, **k)
        self.bm.verts.ensure_lookup_table()
        for v in self.bm.verts[n:]:
            v.co = M @ v.co

    def rbox(self, c, size, r, mat, colour, xf=None, seg=2, puff=0.0, cuts=7, uvfn=None):
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        for v in t.verts:
            v.co = Vector(v.co[k] * size[k] for k in range(3))
        if puff:
            bmesh.ops.subdivide_edges(t, edges=t.edges[:], cuts=cuts, use_grid_fill=True)
            h = Vector(size) / 2
            for v in t.verts:
                p = v.co
                q = Vector(max(0.0, abs(p[k]) - (h[k] - r)) for k in range(3))
                if q.length > r * 0.999:
                    base = Vector(math.copysign(min(abs(p[k]), h[k] - r), p[k]) for k in range(3))
                    v.co = base + (p - base).normalized() * r
                for k in range(3):
                    if abs(abs(p[k]) - h[k]) < 1e-6:
                        a, b = [i for i in range(3) if i != k]
                        v.co[k] += math.copysign(puff * max(0, 1 - (p[a] / h[a]) ** 2) ** 0.7 * max(0, 1 - (p[b] / h[b]) ** 2) ** 0.7, p[k])
        elif r:
            seg = 1 if r < 0.0026 else seg                       # nobody counts the corners of a push button
            bmesh.ops.bevel(t, geom=t.edges[:] + t.verts[:], offset=min(r, min(size) * 0.48), segments=seg, affect="EDGES", profile=0.5)
        self.merge(t, mat, colour, uvfn, Matrix.Translation(c) @ (xf or Matrix()), bool(r or puff))

    def knob(self, o, r, h, mat, colour, axis=(0, 0, 1), n=14, knurl=0.0, dome=0.06):
        prof = [(0, r), (h * 0.10, r * 1.0), (h * 0.82, r * 0.96), (h * 0.96, r * 0.86), (h * (1 + dome), 0.0)]
        n0 = len(self.bm.verts)
        self.lathe(prof, o, axis, mat, colour, n=n)
        if knurl:
            self.bm.verts.ensure_lookup_table()
            ax = Vector(axis).normalized()
            for i, v in enumerate(self.bm.verts[n0:]):
                if i // n in (1, 2) and i % 2:
                    d = v.co - Vector(o)
                    v.co -= (d - ax * d.dot(ax)).normalized() * knurl

    def sheet(self, panel, x0, y0, x1, y1, z=0.0, nx=1, ny=1, colour=WHITE, thick=0.0, side=GUN):
        """flat piece of a panel's print, facing +z; thick: with edges"""
        pu = lambda p: L.uv(panel, p.x, p.y)      # noqa: E731
        vs = [[self.bm.verts.new((x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny, z)) for i in range(nx + 1)] for j in range(ny + 1)]
        for j in range(ny):
            for i in range(nx):
                self.face((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]), CK, colour, pu, False)
        if thick:
            a = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            for (ax, ay), (bx, by) in zip(a, a[1:] + a[:1]):
                q = [self.bm.verts.new(p) for p in ((ax, ay, z - thick), (bx, by, z - thick), (bx, by, z), (ax, ay, z))]
                self.face(q, "paint", side, None, False)

    def sweep(self, path, sec, mat, colour, up=(0, 0, 1), caps=True, smooth=True, close=True):
        """profile `sec` (a = across, b = along `up`) along points; up: one vector or one per point"""
        path = [Vector(p) for p in path]
        rings = []
        for i, p in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            u = Vector(up[i] if isinstance(up, list) else up)
            u = (u - t * u.dot(t)).normalized()
            s = t.cross(u)
            rings.append([p + s * a + u * b for a, b in sec])
        return self.rings(rings, mat, colour, None, close, (caps, caps), smooth)


def rsec(w, h, r, n=3):
    """rounded rectangle around 0, counterclockwise"""
    out = []
    for sx_, sy_, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            out.append((sx_ * (w / 2 - r) + r * math.cos(a), sy_ * (h / 2 - r) + r * math.sin(a)))
    return out


# ------------------------------------------------------------------ switches in panel axes (x right, y up, z towards the pilot) ---
k = Ck()


def toggle(x, y, up=True, colour=STEEL, cap=None):
    k.lathe([(0, 0.0062), (0.0022, 0.0062), (0.0026, 0.0045), (0.0040, 0.0043), (0.0044, 0.0028)], (x, y, 0), (0, 0, 1), "metal", MID, n=6)
    d = Vector((0, 0.42 if up else -0.42, 1)).normalized()
    k.tube([(x, y, 0.003), Vector((x, y, 0.003)) + d * 0.010, Vector((x, y, 0.003)) + d * 0.0165, Vector((x, y, 0.003)) + d * 0.0185], [0.0013, 0.0017, 0.0027, 0.0015], "metal" if not cap else "plastic", cap or colour, n=8, axis=(1, 0, 0))


def guard(x, y):
    st = lambda p: ((L.REG["stripes"][0] + 20 + (p.x - x + 0.01) * 5200) / L.ATLAS, 1 - (L.REG["stripes"][1] + 20 + (p.y - y + 0.013) * 5200) / L.ATLAS)      # noqa: E731
    pts = [(-0.0115, 0.001), (-0.0115, 0.014), (-0.0085, 0.0165), (0.006, 0.0165), (0.0115, 0.010), (0.0115, 0.001)]      # side view (y, z)
    a = [k.bm.verts.new((x - 0.0085, y + p, q)) for p, q in pts]
    b = [k.bm.verts.new((x + 0.0085, y + p, q)) for p, q in pts]
    for i in range(len(pts) - 1):
        k.face((a[i], b[i], b[i + 1], a[i + 1])[::-1], CK, WHITE, st, True)
    k.face(a[::1], CK, WHITE, st, False), k.face(b[::-1], CK, WHITE, st, False)
    k.tube([(x - 0.0095, y + 0.0112, 0.002), (x + 0.0095, y + 0.0112, 0.002)], 0.0019, "metal", MID, n=6)


def rotary(x, y, n, i=0):
    r = 0.0098
    k.lathe([(0, r * 1.18), (0.0016, r * 1.18), (0.0022, r * 1.05)], (x, y, 0), (0, 0, 1), "metal", DARK, n=20)
    k.knob((x, y, 0.0018), r, 0.0125, "plastic", BLACK, n=20, knurl=0.0008)
    a = math.radians(-135 + 270 * ((i % n) / max(n - 1, 1))) if n else i
    c, s = math.sin(a), math.cos(a)
    q = [(x + c * r * f + s * g, y + s * r * f - c * g, 0.01535) for f, g in ((0.15, -0.0007), (0.80, -0.0007), (0.80, 0.0007), (0.15, 0.0007))]
    k.face([k.bm.verts.new(p) for p in q], "paint", (1, 1, 1), None, False)
    k.face([k.bm.verts.new(p) for p in q[::-1]], "paint", (1, 1, 1), None, False)


def push(panel, x, y, a=0.0095, b=None, h=0.0042):
    b = b or a
    t = bmesh.new()
    bmesh.ops.create_cube(t, size=1.0)
    for v in t.verts:
        v.co = Vector((x + v.co.x * 2 * a, y + v.co.y * 2 * b, h / 2 + v.co.z * h))
    bmesh.ops.bevel(t, geom=t.edges[:] + t.verts[:], offset=0.0011, segments=1, affect="EDGES", profile=0.5)
    k.merge(t, CK, WHITE, lambda p: L.uv(panel, p.x, p.y), None, True)


def breaker(x, y, i):
    k.lathe([(0, 0.0060), (0.0025, 0.0060), (0.0030, 0.0040)], (x, y, 0), (0, 0, 1), "metal", MID, n=8)
    t_ = 0.0065 if i % 9 else 0.0095
    k.lathe([(0.002, 0.0036), (0.002 + t_ * 0.9, 0.0034), (0.002 + t_, 0.0)], (x, y, 0), (0, 0, 1), "plastic", BLACK, n=8)


def ring_gauge(x, y):
    k.lathe([(0.0, 0.0425), (0.0045, 0.0425), (0.0065, 0.0405), (0.0060, 0.0365), (0.0005, 0.0355)], (x, y, 0), (0, 0, 1), "plastic", BLACK, n=36)


def gear_lever(x, y):
    k.rbox((x, y, 0.0012), (0.018, 0.064, 0.0024), 0.001, "plastic", BLACK)
    a, b = Vector((x, y - 0.018, 0)), Vector((x, y - 0.020, 0.052))
    k.tube([a, b], 0.0042, "metal", STEEL, n=10)
    k.lathe([(-0.0085, 0.001), (-0.0085, 0.0125), (-0.0065, 0.0155), (0.0065, 0.0155), (0.0085, 0.0125), (0.0085, 0.001)], b, (1, 0, 0), "plastic", (0.75, 0.05, 0.035), n=24)


def big_lever(x, y, colour):
    k.rbox((x, y, 0.002), (0.030, 0.092, 0.004), 0.0015, "paint", DARK)
    k.tube([(x, y - 0.030, 0.0), (x, y - 0.028, 0.026), (x, y - 0.004, 0.036)], [0.006, 0.006, 0.005], "metal", STEEL, n=10)
    k.rbox((x, y + 0.004, 0.037), (0.034, 0.030, 0.014), 0.005, "stripes" if colour == YEL else "plastic", WHITE if colour == YEL else colour, seg=3)


PLATE_H = (0.0030, 0.0055, 0.0040)


def switches(panel):
    for i, (p, kind, x, y, tx_) in enumerate(L.ITEMS):
        if p != panel:
            continue
        up_ = next((PLATE_H[j % 3] for j, q in enumerate(L.PLATES) if q[0] == p and q[6] == 1 and q[1] < x < q[3] and q[2] < y < q[4]), 0) if panel in ("cl", "cr") else 0
        n0 = len(k.bm.verts)
        switch(i, panel, kind, x, y, tx_)
        if up_:
            k.bm.verts.ensure_lookup_table()
            for v in k.bm.verts[n0:]:
                v.co.z += up_


def switch(i, panel, kind, x, y, tx_):
    if 1:
        if kind == "T":
            toggle(x, y, tx_[1] not in ("AUS", "NACHT", "SICHER") and i % 5 != 3)
        elif kind == "G":
            guard(x, y)
        elif kind == "K":
            if panel in ("cl", "cr") and i % 3 == 0:      # bar knob, grey
                k.lathe([(0, 0.0112), (0.0018, 0.0112), (0.0024, 0.0098)], (x, y, 0), (0, 0, 1), "metal", DARK, n=20)
                k.rbox((x, y, 0.0080), (0.0062, 0.0205, 0.0125), 0.0016, "plastic", GREY, Matrix.Rotation(math.radians((i * 37) % 120 - 60), 4, "Z"))
            else:
                rotary(x, y, tx_[1], i * 3 + 1)
        elif kind == "P":
            push(panel, x, y)
        elif kind == "S":
            breaker(x, y, i)
        elif kind == "R":
            ring_gauge(x, y)
        elif kind == "L":
            gear_lever(x, y) if tx_[0] == "gear" else big_lever(x, y, YEL if tx_[0] == "canopy" else GREY)
        elif kind == "W":
            k.lathe([(-0.0055, 0.004), (-0.0055, 0.0105), (0.0055, 0.0105), (0.0055, 0.004)], (x, y, -0.0040), (1, 0, 0), "knurl", GUN, n=22)
        elif kind == "V":
            zz = ((i * 5) % 7 - 3) * 0.005
            k.rbox((x, y + zz, 0.0035), (0.0032, 0.004, 0.007), 0.0008, "metal", DARK)
            k.rbox((x, y + zz, 0.0085), (0.0125, 0.0085, 0.0055), 0.0016, "plastic", GREY if i % 2 else BLACK)
        elif kind == "D" and panel != "ped":
            for s in (-1, 1):
                k.rbox((x + s * (tx_[1] / 2 + 0.002), y, 0.002), (0.0035, 0.024, 0.004), 0.001, "metal", DARK)


# ------------------------------------------------------------------ main panel ---
c, s = math.cos(L.TILT), math.sin(L.TILT)
PU, PN = D(s, 0, c), D(-c, 0, s)
PC = B(*L.MP_C)
MP = frame(PC, D(0, 1, 0), PU)


def main_panel():
    k.sheet("mp", -0.47, -0.215, 0.47, 0.165, 0, 24, 10, thick=0.02)
    for sg in (-1, 1):
        k.rbox((sg * 0.485, -0.06, -0.012), (0.05, 0.50, 0.02), 0, "paint", GUN)
    switches("mp")
    for name, (x, y) in L.SCREENS.items():
        w, h_ = L.BEZEL
        o = L.SCREEN / 2 + 0.001
        # raised frame with a sloping inner edge around the glass
        out_, z1 = [(-w / 2, -h_ / 2), (w / 2, -h_ / 2), (w / 2, h_ / 2), (-w / 2, h_ / 2)], 0.013
        rows = [[(x + a, y + b, 0) for a, b in out_], [(x + a, y + b, z1 - 0.002) for a, b in out_], [(x + a * 0.985, y + b * 0.985, z1) for a, b in out_],
                [(x + math.copysign(o + 0.003, a), y + math.copysign(o + 0.003, b), z1) for a, b in out_], [(x + math.copysign(o, a), y + math.copysign(o, b), z1 - 0.006) for a, b in out_]]
        k.rings(rows, CK, WHITE, lambda p: L.uv("mp", p.x, p.y), True, (False, False), False)
        g_ = L.SCREEN / 2
        q = [k.bm.verts.new((x + a * (g_ + 0.002), y + b * (g_ + 0.002), z1 - 0.0055)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        k.face(q, {"L": ML, "C": MC, "R": MR}[name], WHITE, lambda p, x=x, y=y: (0.5 + (p.x - x) / (2 * g_ + 0.004), 0.5 + (p.y - y) / (2 * g_ + 0.004)), False)
        n = len(k.bm.verts)
        for i in range(6):
            for sg in (-1, 1):
                push("mp", x + sg * L.KEY_X, y + (i - 2.5) * L.KEY_STEP, 0.0058, 0.0094, 0.005)
            push("mp", x + (i - 2.5) * L.KEY_STEP, y + L.KEY_Y, 0.0126, 0.0062, 0.005)
        k.bm.verts.ensure_lookup_table()
        for v in k.bm.verts[n:]:
            v.co.z += z1


k.place(MP, main_panel)

# pedestal
pt = PC + PU * -0.215 + PN * 0.030
pu = D(math.sin(math.radians(30)), 0, math.cos(math.radians(30)))
PED = frame(pt - pu * 0.30, D(0, 1, 0), pu)


def pedestal():
    k.sheet("ped", -0.15, 0.0, 0.15, 0.30, 0, 6, 6)
    for sg in (-1, 1):
        q = [(sg * 0.15, -0.12, 0), (sg * 0.15, 0.30, 0), (sg * 0.15, 0.30, -0.20), (sg * 0.15, -0.12, -0.40)]
        k.face([k.bm.verts.new(p) for p in (q if sg > 0 else q[::-1])], "paint", GUN, None, False)
    k.rbox((0, 0.302, -0.02), (0.30, 0.012, 0.05), 0.003, "paint", DARK)
    k.rbox((0, -0.06, -0.012), (0.30, 0.12, 0.02), 0.003, "paint", GUN)
    switches("ped")


k.place(PED, pedestal)

# ------------------------------------------------------------------ tub: walls, floor, bulkheads ---


def px_(f):
    return Q.px_of(L.EYE[0] + f)


def sill(f):
    """half width and height (from the eye) of the canopy's rail"""
    p = px_(f)
    w = Q.canopy_half(p)
    return w, Q.skin_z(p, w) - L.EYE[2]


CONS_R = 0.487
FS = [-0.70, -0.62, -0.5, -0.345, -0.15, 0.05, 0.25, 0.45, 0.62, 0.75, 0.9, 1.05, 1.2, 1.35, 1.5]
for sg in (-1, 1):
    rows = []
    for f in FS:
        w, z = sill(f)
        w -= 0.012
        lo = min(CONS_R + 0.012, w + 0.10)
        rows.append([B(f, sg * w, z + 0.03), B(f, sg * (w + 0.004), z - 0.02), B(f, sg * lo, L.CONSOLE_Z + 0.01), B(f, sg * lo, L.CONSOLE_Z - 0.2), B(f, sg * (lo - 0.05), -1.0)])
    k.rings(rows, "paint", GUN, None, False, (False, False), True, flip=sg > 0)
    # printed side wall between console and rail
    pan = "wl" if sg < 0 else "wr"
    n = 12
    wrow = []
    for i in range(n + 1):
        f = -0.345 + i / n
        w, z = sill(min(f, 0.66))
        a, b = B(f, sg * (CONS_R - 0.003), L.CONSOLE_Z + 0.004), B(f, sg * (min(w - 0.030, CONS_R - 0.004)), z - 0.022)
        wrow.append([a, b])
    for i in range(n):
        x0, x1 = (i / n, (i + 1) / n) if sg < 0 else (1 - i / n, 1 - (i + 1) / n)
        vs = [k.bm.verts.new(p) for p in (wrow[i][0], wrow[i + 1][0], wrow[i + 1][1], wrow[i][1])]
        uvs = {vs[0]: (x0, 0.0), vs[1]: (x1, 0.0), vs[2]: (x1, 0.17), vs[3]: (x0, 0.17)}
        f_ = k.face(vs if sg < 0 else vs[::-1], CK, WHITE, None, False)
        for lp in f_.loops:
            lp[k.uv].uv = L.uv(pan, *uvs[lp.vert])
    # switches of the wall, in the average plane
    m0, m1 = (wrow[2][0] + wrow[9][0]) / 2, (wrow[2][1] + wrow[9][1]) / 2
    up_ = m1 - m0
    org = B(-0.345 if sg < 0 else 0.655, sg * (CONS_R - 0.004), L.CONSOLE_Z + 0.004)
    WM = frame(org, D(1 if sg < 0 else -1, 0, 0), up_)
    WM = WM @ Matrix.Diagonal((1, up_.length / 0.17, 1, 1))
    k.place(WM, switches, pan)
    # window rail: painted beam, rubber seal, hooks and rivets
    path = [B(f, sg * (sill(f)[0] - 0.034), sill(f)[1] + 0.004) for f in (-0.66, -0.5, -0.35, -0.2, -0.05, 0.1, 0.25, 0.4, 0.55, 0.7, 0.85, 1.0, 1.15, 1.3, 1.45, 1.55)]
    k.sweep(path, rsec(0.062, 0.046, 0.012), "paint", GREY)
    k.tube([p + Vector((0, sg * 0.008, 0.026)) for p in path], 0.009, "rubber", BLACK, n=8)
    for f in (-0.42, -0.12, 0.18, 0.48):
        w, z = sill(f)
        k.rbox(B(f, sg * (w - 0.050), z + 0.030), (0.075, 0.020, 0.030), 0.004, "metal", MID)
        k.rbox(B(f + 0.018, sg * (w - 0.060), z + 0.026), (0.026, 0.014, 0.014), 0.003, "metal", STEEL)
    for i in range(26):
        f = -0.6 + i * 0.05
        w, z = sill(f)
        if min(abs(f - q) for q in (-0.42, -0.12, 0.18, 0.48)) > 0.05:
            k.lathe([(0, 0.0045), (0.0012, 0.004), (0.002, 0.0)], B(f, sg * (w - 0.052), z + 0.0268), (0, 0, 1), "metal", MID, n=8)

for sg in (-1, 1):                              # footwell: heel plates, runners of the pedals, cable looms
    k.rbox(B(0.66, sg * 0.205, -0.984), (0.30, 0.13, 0.012), 0.004, "paint", MID)
    for q in range(7):
        k.rbox(B(0.54 + q * 0.04, sg * 0.205, -0.976), (0.010, 0.115, 0.006), 0.002, "rubber", BLACK)
    for q in (-0.060, 0.060):
        k.rbox(B(0.92, sg * 0.205 + q, -0.965), (0.42, 0.018, 0.034), 0.004, "metal", MID)
    for q, col in ((0.0, (0.55, 0.42, 0.10)), (0.020, BLACK), (0.040, (0.30, 0.31, 0.30))):
        k.tube([B(0.40, sg * 0.268, -0.72 - q), B(0.70, sg * 0.268, -0.74 - q), B(1.00, sg * 0.268, -0.70 - q)], 0.007, "hose", col, n=7)
    for f in (0.50, 0.66, 0.82):
        k.rbox(B(f, sg * 0.270, -0.752), (0.016, 0.014, 0.070), 0.003, "metal", STEEL)
k.rings([[B(f, r, -0.99) for f in (-0.7, -0.2, 0.3, 0.8, 1.5)] for r in (-0.55, -0.2, 0.2, 0.55)], "paint", GREY, None, False, (False, False), False, flip=True)
for f, rows in ((1.36, 1), (-0.66, -1)):
    ys, zs = [-0.56, -0.28, 0, 0.28, 0.56], [-1.0, -0.7, -0.5, -0.44 if rows > 0 else -0.37]
    k.rings([[B(f - (0.10 if rows < 0 and z < -0.6 else 0), y, z) for y in ys] for z in zs], "paint", GUN, None, False, (False, False), False, flip=rows > 0)
k.rbox(B(-0.78, 0, -0.385), (0.30, 0.86, 0.03), 0.01, "paint", DARK)            # shelf behind the seat
for sg in (-1, 1):
    k.rbox(B(-0.80, sg * 0.22, -0.33), (0.22, 0.26, 0.09), 0.015, "paint", GUN)

# ------------------------------------------------------------------ consoles ---
CON = {}
for sg, pan in ((-1, "cl"), (1, "cr")):
    r0 = -CONS_R if sg < 0 else CONS_R - 0.20
    M = frame(B(-0.345, r0, L.CONSOLE_Z), D(0, 1, 0), D(1, 0, 0))
    CON[pan] = M

    def console(pan=pan, sg=sg):
        k.sheet(pan, 0, 0, 0.20, 0.965, 0, 5, 24)
        xi = 0.20 if sg < 0 else 0.0
        d = 1 if sg < 0 else -1
        sec = [(xi, 0.0), (xi + d * 0.006, -0.0015), (xi + d * 0.010, -0.007), (xi + d * 0.011, -0.016), (xi + d * 0.011, -0.20), (xi + d * 0.004, -0.44)]
        k.rings([[(a, y, b) for a, b in sec] for y in (0, 0.2, 0.45, 0.7, 0.965)], "paint", GUN, None, False, (False, False), True, flip=sg > 0)
        for y in (0.965, 0.0):                   # front and rear end
            q = [(0, y, 0), (0.2, y, 0), (0.2, y, -0.44), (0, y, -0.44)]
            k.face([k.bm.verts.new(p) for p in (q if y == 0 else q[::-1])], "paint", GUN, None, False)
        for i, (pn, x0, y0, x1, y1, title, tn) in enumerate(L.PLATES):      # each box has its own front plate, some stand higher than others
            if pn == pan and tn == 1:
                push(pan, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, PLATE_H[i % 3])
        switches(pan)
        for i in range(4):                       # fasteners along the side
            k.lathe([(0, 0.006), (0.0015, 0.005), (0.002, 0)], (xi + d * 0.011, 0.12 + i * 0.24, -0.06), (d, 0, 0), "metal", MID, n=10)
        k.rbox((xi + d * 0.014, 0.48, -0.15), (0.008, 0.36, 0.12), 0.003, "paint", GREY)
    k.place(M, console)

# throttle track: rubber lips of the slot
TH = (0.095, 0.595)
k.place(CON["cl"], lambda: [k.rbox((0.095 + q * 0.0095, 0.595, 0.001), (0.0175, 0.284, 0.004), 0.0015, "rubber", BLACK) for q in (-1, 1)])

# ------------------------------------------------------------------ glareshield ---
GQ = [-1.16, -1.10, -1.0, -0.9, -0.78, -0.64, -0.5, -0.36, -0.22, -0.08, 0.08, 0.22, 0.36, 0.5, 0.64, 0.78, 0.9, 1.0, 1.10, 1.16]


def glare_z(q):
    a = abs(q)
    return -0.198 - 0.066 * min(a, 1) ** 2.8 - (0.75 * max(a - 1, 0))


rows = []
LIP = [(0.80, -0.040), (0.66, -0.030), (0.614, -0.026), (0.598, -0.020), (0.592, -0.012), (0.596, -0.004), (0.606, 0.0)]
FW = [0.66, 0.74, 0.84, 0.95, 1.07, 1.19, 1.31, 1.43, 1.55]
for q in GQ:
    row = []
    for f, dz in LIP + [(f, 0.0) for f in FW]:
        w = min(0.455, sill(max(f, 0.6))[0] - 0.045)
        drop = 0.150 * max(0.0, (f - 0.66) / 0.89) ** 1.35
        lip = 0.018 * (1 - min(abs(q), 1) ** 2) * max(0, 1 - (f - 0.59) / 0.2)          # the middle of the edge comes further aft
        bend = 0.105 * min(abs(q), 1) ** 5 * max(0.0, 1 - (f - 0.59) / 0.32)             # the ends run forward to the bow
        row.append(B(f - lip * 0.6 + bend, math.copysign(min(abs(q), 1) * w + max(abs(q) - 1, 0) * 0.12, q), glare_z(q) + dz - drop))
    rows.append(row)
k.rings(rows, "glare", DARK, None, False, (False, False), True)
edge_path = [r[4] + Vector((-0.002, 0, 0.001)) for r in rows]
k.tube(edge_path, 0.0055, "rubber", BLACK, n=8)
for off in (0.055, 0.062):                                         # double seam behind the edge
    for a, b in zip(rows, rows[1:]):
        n_ = 5
        for i in range(n_):
            p0, p1 = a[7].lerp(a[8], off / 0.08 - 0.55).lerp(b[7].lerp(b[8], off / 0.08 - 0.55), i / n_), a[7].lerp(a[8], off / 0.08 - 0.55).lerp(b[7].lerp(b[8], off / 0.08 - 0.55), (i + 0.62) / n_)
            u = D(0.0011, 0, 0)
            z = Vector((0, 0, 0.0012))
            k.face([k.bm.verts.new(p) for p in (p0 - u + z, p0 + u + z, p1 + u + z, p1 - u + z)], "paint", MID, None, False)

# ------------------------------------------------------------------ head-up display ---
HM = frame(B(0.668, 0, -0.213), D(0, 1, 0), D(math.sin(math.radians(16)), 0, math.cos(math.radians(16))))
sec = []
for f, w, z0, z1 in ((0.668, 0.110, -0.225, -0.1605), (0.674, 0.114, -0.226, -0.1555), (0.70, 0.116, -0.23, -0.1535), (0.92, 0.112, -0.24, -0.160), (0.99, 0.104, -0.25, -0.176), (1.06, 0.090, -0.27, -0.215), (1.08, 0.08, -0.28, -0.25)):
    sec.append([B(f, a, (z0 + z1) / 2 + b) for a, b in rsec(2 * w, z1 - z0, 0.014, 3)])
k.rings(sec, "paint", BLACK, None, True, (True, True), True)
k.place(HM, lambda: (k.sheet("hud", -0.104, 0.003, 0.104, 0.050, 0.0025, 4, 1, thick=0.003, side=BLACK), [k.place(Matrix.Translation((0, 0, 0.0025)), switches, "hud")]))
lx, ly, lw, lh = L.REG["lens"]
lens = lambda p: ((lx + lw * (0.5 + (L.EYE[1] - p.y) / 0.20 * 0.96)) / L.ATLAS, 1 - (ly + lh * (0.5 - (p.x - L.EYE[0] - 0.825) / 0.18 * 0.96)) / L.ATLAS)      # noqa: E731
ring = lambda e, dz: [B(0.825 + b, a, -0.1555 - (b + 0.09) * 0.035 + dz) for a, b in rsec(0.186 - e, 0.166 - e, 0.018, 4)]      # noqa: E731
k.rings([ring(0, 0.001), ring(0.002, 0.0065), ring(0.008, 0.0075), ring(0.014, 0.004)], "paint", BLACK, None, True, (False, False), True)
k.face([k.bm.verts.new(p) for p in ring(0.014, 0.004)], CK, WHITE, lens, False)

HU = D(-math.sin(L.HUD_TILT), 0, math.cos(L.HUD_TILT))
HC = B(*L.HUD_C)
GM = frame(HC, D(0, 1, 0), HU)                 # x right, y up the glass, z towards the pilot
gw, gh = L.HUD_W / 2, L.HUD_H / 2


def glass_outline(e=0.0, r=0.045, n=8):
    """rounded upper corners, lower corners cut towards the projector"""
    a = gw + e
    pts = [(a * 0.86, -gh - e), (a, -gh * 0.45)]
    for i in range(n + 1):
        t = math.radians(90 * i / n)
        pts.append((a - r + r * math.cos(t), gh + e - r + r * math.sin(t)))
    return pts + [(-x, y) for x, y in reversed(pts)]


def combiner():
    o = glass_outline()
    guv = lambda p: (0.5 + p.x / (2 * gw), 0.5 + p.y / (2 * gh))      # noqa: E731
    k.face([k.bm.verts.new((x, y, 0.0)) for x, y in o], HG, WHITE, guv, False)
    # bright cut edge of the glass, then the thin frame around it
    k.rings([[(x, y, z) for x, y in glass_outline(e)] for z, e in ((0.0035, 0.0005), (0.0050, 0.0022), (0.0045, 0.0048), (-0.0045, 0.0050), (-0.0052, 0.0022), (-0.0035, 0.0005))], "metal", BLACK, None, True, (False, False), True, flip=False)


k.place(GM, combiner)
for sg in (-1, 1):                              # side supports: plates that grow out of the housing and hold the glass
    gl = lambda v, off=0.0: (0.62 - math.sin(L.HUD_TILT) * v + off * math.cos(L.HUD_TILT), -0.052 + math.cos(L.HUD_TILT) * v + off * math.sin(L.HUD_TILT))      # noqa: E731
    poly = [gl(-gh * 0.98, -0.004), gl(-gh * 0.4, -0.006), gl(gh * 0.52, -0.005), gl(gh * 0.54, 0.0), gl(gh * 0.05, 0.022), gl(-gh * 0.35, 0.055), (0.80, -0.165), (0.90, -0.200), (0.90, -0.235), (0.70, -0.225)]
    rr = [[B(f, sg * (r + (0 if z > -0.15 else -0.0)), z) for f, z in poly] for r in (gw + 0.004, gw + 0.0125)]
    k.rings(rr, "paint", BLACK, None, True, (True, True), False, flip=sg < 0)
    k.rbox(B(0.80, sg * 0.150, -0.213), (0.19, 0.085, 0.030), 0.008, "paint", BLACK)
    for v in (-0.30, 0.10):
        q = gl(gh * v, 0.004)
        k.lathe([(0, 0.0036), (0.0016, 0.003), (0.0018, 0)], B(q[0], sg * (gw + 0.0125), q[1]), D(0, sg, 0), "metal", STEEL, n=8)
        k.lathe([(0, 0.0036), (0.0016, 0.003), (0.0018, 0)], B(q[0], sg * (gw + 0.004), q[1]), D(0, -sg, 0), "metal", STEEL, n=8)
# standby compass on the glareshield, right of the display
k.rbox(B(0.70, 0.262, -0.197), (0.05, 0.052, 0.045), 0.010, "paint", BLACK, seg=3)
k.lathe([(0, 0.0205), (0.003, 0.0205), (0.0035, 0.018), (0.0015, 0.0175)], B(0.675, 0.262, -0.194), D(-1, 0, 0), "metal", MID, n=24)

# ------------------------------------------------------------------ canopy bow, mirrors, inner side of the glass ---
fine, bow = Q.canopy_section(Q.BOW, 601, 0.022), []
ln = [0.0]
for (y0, z0), (y1, z1) in zip(fine, fine[1:]):
    ln.append(ln[-1] + math.hypot(y1 - y0, z1 - z0))
for i in range(81):                             # even steps: the arc has no corners
    j = min(range(601), key=lambda j_: abs(ln[j_] - ln[-1] * i / 80))
    bow.append(fine[j])
bf = Q.sx(Q.BOW)
path = [Vector((bf, y, z + 0.006)) for y, z in bow]
cen = Vector((bf, 0, bow[0][1]))
ups = [(p - cen).normalized() + Vector((0, 0, 1e-4)) for p in path]
k.sweep(path, rsec(0.034, 0.021, 0.008), "paint", GREY, up=ups)
k.sweep([p - u * 0.0118 for p, u in zip(path, ups)], rsec(0.018, 0.004, 0.0018, 2), "rubber", BLACK, up=ups)
k.sweep([p + u * 0.0118 + Vector((-0.013, 0, 0)) for p, u in zip(path, ups)], rsec(0.012, 0.008, 0.003, 2), "rubber", BLACK, up=ups)      # seal against the glass
k.sweep([p + u * 0.002 + Vector((-0.0176, 0, 0)) for p, u in zip(path, ups)], rsec(0.0024, 0.010, 0.001, 1), "paint", GUN, up=ups)         # clamping strip with its bolts
for i in range(2, 79, 2):
    k.lathe([(0, 0.0024), (0.0008, 0.0022), (0.0012, 0.0012), (0.0012, 0.0)], path[i] + ups[i] * 0.002 + Vector((-0.0188, 0, 0)), (-1, 0, 0), "metal", DARK, n=8)
for i in range(6, 76, 4):
    for a in (-0.0128, 0.0128):
        k.lathe([(0, 0.0020), (0.0007, 0.0017), (0.0010, 0)], path[i] - ups[i] * 0.0104 + Vector((a, 0, 0)), -ups[i], "metal", MID, n=6)
MIRRORS = []
for sg in (-1, 1):                              # angle strip behind the joint of panel and side wall: there one could see out through a slit
    k.rbox(B(0.716, sg * 0.462, -0.42), (0.006, 0.100, 0.200), 0, "paint", BLACK)
for sg in (-1, 1):                              # mirrors and grab handles
    i = 22 if sg > 0 else 58                    # path runs from left (+y) to right
    p, u = path[i], ups[i]
    c_ = p - u * 0.046 + Vector((-0.035, 0, 0))
    k.tube([p - u * 0.012, p - u * 0.030 + Vector((-0.004, 0, 0)), c_ + Vector((0.020, 0, 0))], 0.006, "metal", DARK, n=8)
    aim = (Vector(L.EYE) - c_).normalized() + Vector((-1, sg * -0.045, -0.018)).normalized()      # shows what is behind the tail
    zv = aim.normalized()
    xv = Vector((0, 0, 1)).cross(zv).normalized()
    MM = Matrix.Translation(c_) @ Matrix((xv, zv.cross(xv), zv)).transposed().to_4x4()

    def mirror():
        k.rings([[(x, y, z) for x, y in rsec(w, h_, r, 4)] for w, h_, r, z in ((0.070, 0.028, 0.012, -0.022), (0.112, 0.050, 0.014, -0.010), (0.124, 0.058, 0.014, 0.0), (0.124, 0.058, 0.014, 0.005), (0.116, 0.050, 0.011, 0.005), (0.115, 0.049, 0.011, 0.001))],
                "paint", BLACK, None, True, (True, False), True)
        # picture of what is behind (make_eurofighter_mirrors.py): upper half = left mirror
        f_ = k.face([k.bm.verts.new((x, y, 0.001)) for x, y in rsec(0.115, 0.049, 0.011, 4)], SLOTS.index("M_EfMirror"), WHITE, None, False)
        for lp in f_.loops:
            c = lp.vert.co
            lp[k.uv].uv = (0.5 - c.x / 0.115, (0.75 if sg > 0 else 0.25) + c.y / 0.049 * 0.5)
    MIRRORS.append([list(r) for r in MM])
    k.place(MM, mirror)
    j = 6 if sg > 0 else 74
    a, b = path[j], path[j + (6 if sg > 0 else -6)]
    na, nb = -ups[j], -ups[j + (6 if sg > 0 else -6)]
    k.tube([a + na * 0.012, a + na * 0.034 + (b - a) * 0.08, b + nb * 0.034 - (b - a) * 0.08, b + nb * 0.012], 0.0062, "rubber", DARK, n=8)

secs = [p for p in [1014, 1020, 1030, 1042, 1056, 1070, 1084, 1096, Q.BOW, 1120, 1135, 1150, 1165, 1180, 1195, 1210, 1225, 1240, 1252, 1262]]
rows = [[Vector((Q.sx(p), y, z)) for y, z in Q.canopy_section(p, 33, 0.010)] for p in secs]
cg = Ck()
vr = [[cg.bm.verts.new(p) for p in r] for r in rows]
for i, (a, b) in enumerate(zip(vr, vr[1:])):
    for j in range(32):
        f_ = cg.face((a[j], a[j + 1], b[j + 1], b[j]), CI, WHITE, None, True)
        for lp, (ii, jj) in zip(f_.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
            lp[cg.uv].uv = ((L.EYE[0] - rows[ii][0].x) * 0.5 + 0.5, jj / 32)
cg.bm.normal_update()
f0 = cg.bm.faces[:][len(cg.bm.faces) // 2]
if (Vector(L.EYE) - f0.calc_center_median()).dot(f0.normal) < 0:
    bmesh.ops.reverse_faces(cg.bm, faces=cg.bm.faces[:])

# ------------------------------------------------------------------ ejection seat ---
SEATC, PADC = (0.17, 0.175, 0.16), (0.14, 0.145, 0.115)
k.rbox(B(0.12, 0, -0.80), (0.50, 0.46, 0.15), 0.02, "paint", GUN)
k.rbox(B(0.10, 0, -0.705), (0.44, 0.37, 0.09), 0.035, "fabric", PADC, puff=0.014)
for sg in (-1, 1):
    k.rbox(B(0.10, sg * 0.212, -0.705), (0.46, 0.055, 0.115), 0.024, "leather", SEATC, seg=4)
rx = Matrix.Rotation(math.radians(-19), 4, "Y")
k.rbox(B(-0.245, 0, -0.37), (0.10, 0.36, 0.60), 0.035, "fabric", PADC, rx, puff=0.014)
for sg in (-1, 1):
    k.rbox(B(-0.27, sg * 0.215, -0.38), (0.16, 0.05, 0.70), 0.015, "paint", GUN, rx)
k.rbox(B(-0.41, 0, -0.03), (0.12, 0.25, 0.20), 0.04, "leather", (0.10, 0.045, 0.03), rx, puff=0.010)
k.rbox(B(-0.49, 0, -0.015), (0.15, 0.27, 0.21), 0.03, "paint", GREY, rx, seg=3)
for sg in (-1, 1):
    k.rbox(B(-0.47, sg * 0.152, -0.02), (0.09, 0.030, 0.18), 0.012, "paint", GUN, rx)


def strap(pts, w=0.042, up=(0, 0, 1), colour=(0.20, 0.21, 0.17)):
    x_, y_, w_, h_ = L.REG["web"]
    pts = [Vector(p) for p in pts]
    ln = [0.0]
    for a, b in zip(pts, pts[1:]):
        ln.append(ln[-1] + (b - a).length)
    prev = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side_ = t.cross(Vector(up[i] if isinstance(up, list) else up)).normalized() * w / 2
        nn = side_.cross(t).normalized() * 0.0016
        cur = [k.bm.verts.new(q) for q in (p - side_ + nn, p + side_ + nn, p + side_ - nn, p - side_ - nn)]
        if prev:
            for a, b, u0, u1 in ((0, 1, 0.02, 0.98), (1, 2, 0.95, 0.99), (2, 3, 0.98, 0.02), (3, 0, 0.01, 0.05)):
                f_ = k.face((prev[a], cur[a], cur[b], prev[b]), CK, colour, None, True)
                v0 = (ln[i - 1] / (w * 4)) % 1
                v1 = v0 + (ln[i] - ln[i - 1]) / (w * 4)
                if v1 > 1:
                    v0, v1 = v0 - (v1 - 1), 1.0
                for lp, (u, v) in zip(f_.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                    lp[k.uv].uv = ((x_ + u * w_) / L.ATLAS, 1 - (y_ + v * h_) / L.ATLAS)
        prev = cur


for sg in (-1, 1):                              # lap straps lie on the cushion, shoulder straps on the back
    strap([B(-0.10, sg * 0.20, -0.66), B(-0.02, sg * 0.165, -0.636), B(0.07, sg * 0.10, -0.634), B(0.13, sg * 0.045, -0.636)])
    strap([B(-0.335, sg * 0.085, -0.10), B(-0.265, sg * 0.090, -0.17), B(-0.205, sg * 0.095, -0.34), B(-0.145, sg * 0.095, -0.52), B(-0.07, sg * 0.080, -0.615), B(0.06, sg * 0.055, -0.632), B(0.12, sg * 0.028, -0.634)], up=(1, 0, 0.45))
    k.rbox(B(0.035, sg * 0.125, -0.628), (0.030, 0.054, 0.007), 0.002, "metal", STEEL, Matrix.Rotation(sg * math.radians(32), 4, "Z"))
    strap([B(0.24, sg * 0.18, -0.648), B(0.30, sg * 0.155, -0.655), B(0.338, sg * 0.15, -0.70), B(0.345, sg * 0.15, -0.80), B(0.35, sg * 0.15, -0.93)], 0.030, up=(1, 0, 0.5), colour=(0.10, 0.12, 0.16))
k.lathe([(0, 0.030), (0.006, 0.032), (0.012, 0.030), (0.015, 0.024), (0.0155, 0.0)], B(0.145, 0, -0.640), (0, 0, 1), "metal", MID, n=28)
k.lathe([(0, 0.021), (0.004, 0.021), (0.0055, 0.018), (0.006, 0)], B(0.145, 0, -0.625), (0, 0, 1), "plastic", (0.65, 0.05, 0.03), n=20)

# firing handle: striped loop at the front edge of the seat
pts = []
for i in range(33):
    a = math.radians(-60 + 300 * i / 32)
    pts.append(B(0.335 - 0.012 * (1 + math.sin(a)), 0.047 * math.cos(a) * (1 - 0.12 * math.sin(a)), -0.625 + 0.043 * math.sin(a)))
N = 12
hr = []
for i, p in enumerate(pts):
    t = (pts[min(i + 1, 32)] - pts[max(i - 1, 0)]).normalized()
    u = Vector((1, 0, 0)) - t * t.x
    u.normalize()
    v = t.cross(u)
    hr.append([p + (u * math.cos(2 * math.pi * j / N) + v * math.sin(2 * math.pi * j / N)) * 0.0078 for j in range(N)])
vr = [[k.bm.verts.new(p) for p in r] for r in hr]
sx_, sy_, sw_, sh_ = L.REG["stripes"]
for i in range(32):
    for j in range(N):
        f_ = k.face((vr[i][j], vr[i][(j + 1) % N], vr[i + 1][(j + 1) % N], vr[i + 1][j]), CK, WHITE, None, True)
        for lp, (a, b) in zip(f_.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
            lp[k.uv].uv = ((sx_ + 4 + sw_ * 0.98 * ((a - (i // 16) * 16) / 16)) / L.ATLAS, 1 - (sy_ + 8 + sh_ * 0.25 * b / N) / L.ATLAS)
k.rbox(B(0.335, 0, -0.685), (0.030, 0.075, 0.050), 0.008, "paint", BLACK, seg=3)


def sign(rect, M, w, h_):
    x_, y_, _, _ = L.REG["seat"]
    a, b, c_, d = rect
    vs = [k.bm.verts.new(M @ Vector(p)) for p in ((-w / 2, -h_ / 2, 0), (w / 2, -h_ / 2, 0), (w / 2, h_ / 2, 0), (-w / 2, h_ / 2, 0))]
    f_ = k.face(vs, CK, WHITE, None, False)
    for lp, (u, v) in zip(f_.loops, ((a, d), (c_, d), (c_, b), (a, b))):
        lp[k.uv].uv = ((x_ + u) / L.ATLAS, 1 - (y_ + v) / L.ATLAS)


sign((20, 20, 440, 330), frame(B(0.40, -CONS_R + 0.20 + 0.0125, -0.66), D(1, 0, 0), D(0, 0, 1)), 0.080, 0.059)
sign((470, 150, 900, 330), frame(B(0.40, CONS_R - 0.20 - 0.0125, -0.66), D(-1, 0, 0), D(0, 0, 1)), 0.080, 0.034)

# ------------------------------------------------------------------ hoses, pedals ---


def curve(pts, n=8):
    pts = [Vector(p) for p in pts]
    out = []
    for i in range(len(pts) - 1):
        a, b, c_, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for j in range(n):
            t = j / n
            out.append(((b * 2) + (c_ - a) * t + (a * 2 - b * 5 + c_ * 4 - d) * t * t + (b * 3 - a - c_ * 3 + d) * t**3) * 0.5)
    return out + [pts[-1]]


p = curve([B(-0.16, -0.275, -0.62), B(-0.02, -0.262, -0.600), B(0.10, -0.232, -0.612), B(0.17, -0.17, -0.625), B(0.13, -0.10, -0.628), B(0.02, -0.075, -0.622)], 14)
k.tube(p, [0.0145 if i % 2 else 0.0122 for i in range(len(p))], "rubber", (0.10, 0.105, 0.09), n=12)      # oxygen hose
p = curve([B(-0.20, 0.27, -0.62), B(-0.05, 0.258, -0.605), B(0.12, 0.236, -0.63), B(0.20, 0.215, -0.66)], 6)
k.tube(p, 0.007, "hose", STEEL, n=8)
for sg in (-1, 1):
    M = frame(B(0.845, sg * 0.205, -0.925), D(0, 1, 0), D(math.sin(math.radians(28)), 0, math.cos(math.radians(28))))

    def pedal():
        k.rbox((0, 0.06, 0), (0.095, 0.155, 0.014), 0.005, "metal", MID)
        for j in range(5):
            k.rbox((0, 0.0 + j * 0.028, 0.010), (0.080, 0.010, 0.008), 0.003, "rubber", BLACK)
        k.tube([(0, -0.02, -0.01), (0, -0.05, -0.16)], 0.014, "metal", DARK, n=10)
    k.place(M, pedal)

# ------------------------------------------------------------------ stick (own part, pivot at the floor) ---
SB = B(0.44, 0, -0.78)
STICK_TURN, THR_PITCH = -20, 4                            # how the hands sit on the grips, degrees
st = Ck()
st.lathe([(0.0, 0.062), (0.012, 0.064), (0.016, 0.058), (0.028, 0.060), (0.034, 0.050), (0.046, 0.052), (0.052, 0.042), (0.064, 0.043), (0.070, 0.032), (0.082, 0.032), (0.090, 0.017)], SB, (0, 0, 1), "rubber", BLACK, n=24)
st.tube([SB + Vector((0, 0, 0.05)), SB + Vector((-0.004, 0, 0.175))], 0.0135, "metal", MID, n=14)
SEC = [  # height, forward offset, half depth, half width, corners (2 = round, 4 = nearly square)
    (0.156, 0.000, 0.020, 0.020, 2.2), (0.160, 0.000, 0.030, 0.026, 2.6), (0.166, 0.000, 0.034, 0.030, 2.8), (0.175, 0.000, 0.035, 0.031, 2.8), (0.180, 0.000, 0.032, 0.028, 2.6), (0.186, 0.000, 0.0255, 0.0220, 2.4),
    (0.198, 0.001, 0.0240, 0.0195, 2.3), (0.207, 0.002, 0.0242, 0.0195, 2.3), (0.216, 0.003, 0.0248, 0.0198, 2.3), (0.225, 0.0035, 0.0252, 0.0202, 2.3), (0.234, 0.0045, 0.0254, 0.0205, 2.3), (0.243, 0.005, 0.0252, 0.0206, 2.3),
    (0.252, 0.006, 0.0248, 0.0205, 2.3), (0.261, 0.007, 0.0244, 0.0202, 2.3), (0.270, 0.0085, 0.0240, 0.0200, 2.3), (0.279, 0.010, 0.0238, 0.0202, 2.4), (0.288, 0.0115, 0.0242, 0.0212, 2.6), (0.297, 0.012, 0.0262, 0.0235, 3.0),
    (0.306, 0.012, 0.0292, 0.0265, 3.4), (0.318, 0.011, 0.0315, 0.0290, 3.6), (0.334, 0.009, 0.0318, 0.0298, 3.7), (0.346, 0.007, 0.0305, 0.0292, 3.7), (0.352, 0.0062, 0.0288, 0.0277, 3.6), (0.3548, 0.006, 0.0262, 0.0252, 3.4), (0.3552, 0.006, 0.0010, 0.0010, 2)]
n = 28
SLOPE = 0.62                                            # the head slopes towards the pilot, so that he sees its buttons


def grip(z, f, a, b, q, t, out=0.0):
    c_, s_ = math.cos(t), math.sin(t)
    x_, y_ = (a + out) * math.copysign(abs(c_) ** (2 / q), c_), (b + out) * math.copysign(abs(s_) ** (2 / q), s_)
    w = max(0.0, c_) ** 0.7 * max(0.0, min(1.0, (z - 0.186) / 0.008, (0.284 - z) / 0.008))
    x_ -= 0.0034 * w * (0.5 + 0.5 * math.cos((z - 0.186) / 0.0327 * 2 * math.pi))                  # three finger grooves in front
    x_ -= 0.0030 * max(0.0, -c_) * math.exp(-((z - 0.236) / 0.022) ** 2)                              # swells into the palm
    y_ -= 0.012 * max(0.0, -s_) ** 2 * math.exp(-((z - 0.172) / 0.0075) ** 2)                         # shelf for the edge of the right hand
    y_ += 0.004 * max(0.0, s_) * max(0.0, min(1.0, (z - 0.300) / 0.012))                              # the head reaches over to the thumb's side
    k_ = max(0.0, min(1.0, (z - 0.300) / 0.045))
    return SB + Vector((f - 0.010 + x_, y_, z + SLOPE * x_ * k_ + (0.18 * x_ * (1 - k_) if z > 0.20 else 0)))


rr = [[grip(*s_, 2 * math.pi * i / n) for i in range(n)] for s_ in SEC]
st.rings(rr, "plastic", DARK, None, True, (True, True), True)
# checkered rubber inlays: a palm plate behind and one for the finger tips, with a rim
for j0, j1, i0, i1 in ((10, 19, 6, 15), (4, 8, 7, 15), (21, 25, 7, 15)):
    vs = [[st.bm.verts.new(grip(*SEC[i], 2 * math.pi * j / n, 0.0009)) for j in range(j0, j1)] for i in range(i0, i1)]
    for i in range(len(vs) - 1):
        for j in range(len(vs[0]) - 1):
            st.face((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]), "knurl", (0.20, 0.20, 0.21), None, True)
    rim = [(i, j0) for i in range(i0, i1)] + [(i1 - 1, j) for j in range(j0, j1)] + [(i, j1 - 1) for i in range(i1 - 1, i0 - 1, -1)] + [(i0, j) for j in range(j1 - 1, j0 - 1, -1)]
    st.tube([grip(*SEC[i], 2 * math.pi * j / n, 0.0004) for i, j in rim], 0.0009, "rubber", BLACK, n=4)
back = Vector((-SLOPE, 0, 1)).normalized()
hx, hy = Vector((1, 0, SLOPE)).normalized(), Vector((0, 1, 0))
hd = SB + Vector((-0.004, 0.002, 0.3552))
at_ = lambda x_, y_, h_=0.0: hd + hx * x_ + hy * y_ + back * h_      # noqa: E731
st.place(frame(at_(0, 0, 0.0003), -hy, hx), lambda: st.rbox((0, 0, 0), (0.045, 0.050, 0.0016), 0.0007, "metal", (0.10, 0.10, 0.11)))       # face plate
for x_, y_, col in ((0.012, 0.0, BLACK), (-0.013, -0.0125, (0.16, 0.16, 0.17))):                       # trim hat, sensor hat: a post with a four-way cap
    st.lathe([(0, 0.0088), (0.0020, 0.0086), (0.0024, 0.0060)], at_(x_, y_), back, "metal", GUN, n=16)
    st.lathe([(0.002, 0.0032), (0.0065, 0.0032), (0.0070, 0.0066), (0.0092, 0.0070), (0.0100, 0.0052), (0.0094, 0.0)], at_(x_, y_), back, "rubber", col, n=16)
    for t in range(4):
        c_, s_ = math.cos(t * math.pi / 2), math.sin(t * math.pi / 2)
        st.place(frame(at_(x_ + 0.0050 * c_, y_ + 0.0050 * s_, 0.0098), -hy, hx), lambda: st.rbox((0, 0, 0), (0.0030, 0.0030, 0.0016), 0.0006, "rubber", (0.24, 0.24, 0.25)))
st.lathe([(0, 0.0074), (0.0030, 0.0074), (0.0034, 0.0056), (0.0015, 0.0054)], at_(-0.012, 0.0135), back, "metal", GUN, n=16)       # weapon release in its collar
st.lathe([(0.001, 0.0050), (0.0040, 0.0050), (0.0050, 0.0040), (0.0053, 0.0)], at_(-0.012, 0.0135), back, "plastic", (0.62, 0.035, 0.02), n=14)
st.lathe([(0, 0.0042), (0.0030, 0.0042), (0.0036, 0.0030), (0.0037, 0.0)], at_(0.012, 0.0165), back, "plastic", GREY, n=12)
st.lathe([(0, 0.0042), (0.0030, 0.0042), (0.0036, 0.0030), (0.0037, 0.0)], at_(0.012, -0.0165), back, "plastic", (0.55, 0.42, 0.04), n=12)
for x_, y_ in ((0.0205, 0.0205), (0.0205, -0.0205), (-0.0205, 0.0215), (-0.0205, -0.0215)):                 # its four screws
    st.lathe([(0.0008, 0.0014), (0.0013, 0.0012), (0.0013, 0.0)], at_(x_, y_), back, "metal", MID, n=8)
tr = [SB + Vector(q_) for q_ in ((0.034, 0, 0.312), (0.046, 0, 0.306), (0.048, 0, 0.294), (0.043, 0, 0.281), (0.040, 0, 0.274))]
st.tube(tr, [0.0050, 0.0060, 0.0056, 0.0050, 0.0030], "metal", (0.30, 0.30, 0.31), n=10, axis=(0, 1, 0))
st.tube([SB + Vector(q_) for q_ in ((0.036, 0, 0.316), (0.058, 0, 0.312), (0.063, 0, 0.292), (0.055, 0, 0.266), (0.030, 0, 0.262))], 0.0022, "metal", GUN, n=6, axis=(0, 1, 0))      # trigger guard
st.tube([SB + Vector(q_) for q_ in ((0.014, 0.004, 0.206), (0.034, 0.005, 0.201), (0.040, 0.005, 0.186), (0.034, 0.004, 0.170))], [0.0036, 0.0042, 0.0042, 0.0030], "metal", MID, n=8, axis=(0, 1, 0))      # paddle
st.knob(SB + Vector((-0.002, 0.0325, 0.326)), 0.0052, 0.0050, "plastic", GREY, (0, 1, 0), 12)                 # button on the left side of the head
for z in (0.206, 0.268):                                # the two halves are bolted together
    st.lathe([(0, 0.0030), (0.0010, 0.0028), (0.0004, 0.0016), (0.0004, 0.0)], grip(*min(SEC, key=lambda s_: abs(s_[0] - z)), math.pi / 2, 0.0002), (0, 1, 0), "metal", MID, n=10)
cable_ = [SB + Vector(q_) for q_ in ((-0.020, 0.012, 0.166), (-0.034, 0.020, 0.150), (-0.030, 0.022, 0.115), (-0.022, 0.016, 0.070))]
st.tube(cable_, 0.0032, "hose", BLACK, n=6)

# ------------------------------------------------------------------ throttle (own part, pivot in the console) ---
TB = CON["cl"] @ Vector((TH[0], TH[1], -0.035))
th = Ck()
for sg in (-1, 1):
    th.tube([TB + Vector((0, sg * 0.0065, 0)), TB + Vector((0, sg * 0.0065, 0.095))], 0.0050, "metal", MID, n=8)
for sg, w in ((1, 0.050), (-1, 0.044)):         # two grips side by side, each with two finger grooves in front and below, the back arched for the palm
    cy = sg * (w / 2 + 0.0012)
    secs_ = []
    for a, k1 in ((-0.5, 0.72), (-0.485, 0.86), (-0.45, 0.96), (-0.38, 1.0), (-0.31, 1.0), (-0.25, 1.0), (-0.19, 1.0), (-0.12, 1.0), (-0.05, 1.0), (0.0, 1.0), (0.05, 1.0), (0.12, 1.0), (0.19, 1.0), (0.25, 1.0), (0.31, 1.0), (0.38, 1.0), (0.45, 0.96), (0.485, 0.86), (0.5, 0.72)):
        ring_ = []
        gv = 0.5 + 0.5 * math.cos((a - 0.25) * 4 * math.pi)      # 1 in the middle of a groove
        for i in range(22):
            t = 2 * math.pi * i / 22
            x_, z_ = math.copysign(abs(math.cos(t)) ** 0.75, math.cos(t)) * 0.046, math.copysign(abs(math.sin(t)) ** 0.75, math.sin(t)) * 0.0235
            fw = max(0.0, x_ / 0.046) ** 1.5
            x_ -= 0.0046 * gv * fw
            z_ += 0.009 * math.cos(x_ / 0.046 * 1.5) - 0.16 * x_ + (0.0036 * gv * max(0.0, x_ / 0.046 + 0.2) if z_ < 0 else -0.0014 * gv * fw)
            ring_.append(TB + Vector((x_ * k1, cy + a * w, 0.118 + z_ * k1)))
        secs_.append(ring_)
    th.rings(secs_, "plastic", DARK if sg > 0 else GUN, None, True, (True, True), True)
    for j0, j1 in ((7, 11),):                               # rubber on the back of the grip
        vs = [[th.bm.verts.new(secs_[i][j] + Vector((-0.0006, 0, 0.0009))) for j in range(3, 9)] for i in range(3, 16)]
        for i in range(len(vs) - 1):
            for j in range(len(vs[0]) - 1):
                th.face((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]), "knurl", (0.20, 0.20, 0.21), None, True)
th.rbox(TB + Vector((0.004, -0.0520, 0.1045)), (0.052, 0.018, 0.006), 0.0026, "plastic", GUN)                 # shelf for the thumb
fr = Vector((1, 0, 0.1)).normalized()
th.knob(TB + Vector((0.043, 0.030, 0.128)), 0.0075, 0.010, "rubber", BLACK, fr, 14, 0.0008)
th.knob(TB + Vector((0.043, 0.010, 0.122)), 0.0060, 0.008, "plastic", GREY, fr, 14)
th.knob(TB + Vector((0.043, -0.020, 0.124)), 0.0070, 0.009, "knurl", DARK, fr, 14, 0.0006)
for q_, r, col in (((0.018, -0.0462, 0.128), 0.0072, BLACK), ((-0.004, -0.0462, 0.124), 0.0058, (0.75, 0.05, 0.03)), ((-0.022, -0.0462, 0.121), 0.0052, GREY)):      # thumb side, towards the pilot
    th.knob(TB + Vector(q_), r, 0.0075, "plastic", col, (0, -1, 0), 14, 0.0006)
th.rbox(TB + Vector((0.004, 0.0, 0.092)), (0.050, 0.052, 0.014), 0.004, "paint", BLACK)

# ------------------------------------------------------------------ the pilot as he sees himself: thighs and knees in the interior, each hand with its forearm on its lever ---
lg, hs, ht = Ck(), Ck(), Ck()                           # parts of their own, shown only with -mithaenden
PL = np.load(os.path.join(OUT, "pilot.npz"))             # build_eurofighter_pilot.py


def piece(m, name, region, M, mirror=False):
    """a part of the pilot with its own area of the atlas"""
    x, y, w, h = L.REG[region]
    fl = Vector((1, -1, 1)) if mirror else Vector((1, 1, 1))
    vs = [m.bm.verts.new(M @ Vector(v[i] * fl[i] for i in range(3))) for v in PL[name + "_v"].tolist()]
    fs = []
    for f_, t_ in zip(PL[name + "_f"].tolist(), PL[name + "_t"].tolist()):
        q_ = [(vs[i], ((x + min(max(t[0], 0.003), 0.997) * w) / L.ATLAS, 1 - (y + (1 - min(max(t[1], 0.003), 0.997)) * h) / L.ATLAS)) for i, t in zip(f_, t_) if i >= 0]
        if mirror:
            q_ = q_[::-1]
        at = {tuple(round(c, 6) for c in v.co): uv for v, uv in q_}
        f = m.face([v for v, _ in q_], CK, WHITE, lambda p, at=at: at[tuple(round(c, 6) for c in p)])
        fs.append(f)
    return vs


def sleeve(m, wrist, to, up):
    """forearm in its sleeve: the cuff covers the edge of the glove"""
    d = (Vector(to) - Vector(wrist)).normalized()
    s = Vector(up).cross(-d).normalized()
    piece(m, "sleeve", "sleeve", Matrix.Translation(Vector(wrist) - d * 0.012) @ Matrix((-d, s, (-d).cross(s))).transposed().to_4x4())


piece(lg, "leg", "leg", Matrix())
piece(lg, "leg", "leg", Matrix.Translation(Vector((0, 2 * L.EYE[1], 0))), True)
# right hand closed round the stick: rod = grip, fingers forward and round to the left, thumb on top; back of the hand to the right
gr = Matrix.Translation(SB + Vector((-0.001, 0, 0.243))) @ Matrix.Rotation(math.radians(STICK_TURN), 4, "Z")
Mh = gr @ Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_4x4()
piece(hs, "stick", "glove", Mh)
wr_, el_ = (Mh @ Vector(p) for p in PL["stick_arm"].tolist())
sleeve(hs, wr_, B(0.06, 0.245, -0.50), (0, 0, 1))
# left hand on the two grips: rod across, fingers over the front, thumb towards the pilot
Mt_ = Matrix.Translation(TB + Vector((-0.002, 0.002, 0.121))) @ Matrix.Rotation(math.radians(THR_PITCH), 4, "Y") @ Matrix(((1, 0, 0), (0, 1, 0), (0, 0, 1))).to_4x4()
piece(ht, "throttle", "glove", Mt_, True)
wl_, el_ = (Mt_ @ Vector((p[0], -p[1], p[2])) for p in PL["throttle_arm"].tolist())
sleeve(ht, wl_, wl_ + Vector((-0.30, 0.055, 0.02)), (0, 0, 1))
# hose of the anti-g trousers, from the left thigh to the console, in its corrugated cover
gs_ = curve([B(0.16, -0.205, -0.555), B(0.17, -0.245, -0.545), B(0.13, -0.285, -0.555), B(0.04, -0.300, -0.60), B(-0.02, -0.300, -0.68)], 7)
lg.tube(gs_, [0.0125 + 0.0016 * (i % 2) for i in range(len(gs_))], "rubber", (0.20, 0.21, 0.19), n=10)
lg.tube([gs_[0] + Vector((0.004, -0.020, -0.004)), gs_[0] + Vector((0, 0.004, 0))], [0.019, 0.017], "metal", MID, n=12)
# kneeboard with the check list, strapped to the right thigh
top_ = max(v[2] for v in PL["leg_v"].tolist() if abs(v[0] - L.EYE[0] - 0.285) < 0.06)
Kb = Matrix.Translation(Vector((L.EYE[0] + 0.285, L.EYE[1] - 0.152, top_ + 0.001))) @ Matrix.Rotation(math.radians(-8), 4, "Z") @ Matrix.Rotation(math.radians(3), 4, "Y") @ Matrix.Rotation(math.radians(-90), 4, "Z")


def board():
    lg.rbox((0, 0, 0), (0.122, 0.172, 0.006), 0.0028, "plastic", (0.09, 0.09, 0.085))
    lg.sheet("card", 0.0, 0.0, 0.112, 0.158, 0, 1, 1)
    lg.rbox((0, 0.076, 0.007), (0.070, 0.016, 0.006), 0.002, "metal", MID)


n_ = len(lg.bm.verts)
board()
lg.bm.verts.ensure_lookup_table()
for v in lg.bm.verts[n_:]:
    if v.co.z == 0 and 0 <= v.co.x <= 0.1121 and 0 <= v.co.y <= 0.1581 and len(v.link_faces) == 1:
        v.co = Vector((v.co.x - 0.056, v.co.y - 0.083, 0.0036))
    v.co = Kb @ v.co
k_, k = k, lg                                          # strap() sews on whatever `k` is
for y_ in (0.055, -0.055):
    strap([Kb @ Vector((x_, y_, z_)) for x_, z_ in ((-0.098, -0.075), (-0.090, -0.035), (-0.060, -0.004), (0.060, -0.004), (0.084, -0.035), (0.092, -0.075))], 0.022, [Kb.to_3x3() @ Vector(q) for q in ((-1, 0, 0), (-1, 0, 0.3), (0, 0, 1), (0, 0, 1), (1, 0, 0.3), (1, 0, 0))], (0.14, 0.15, 0.12))
k = k_

# lit gear lamps, a little above the dark print
lamp = Ck()


def lamps():
    for i, x in enumerate((-0.439, -0.422, -0.405)):
        y = 0.016 if i == 1 else 0.006
        q = [lamp.bm.verts.new((x + a * 0.0078, y + b * 0.0082, 0.0008)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f_ = lamp.face(q, CK, WHITE, None, False)
        for lp, (a, b) in zip(f_.loops, ((-1, -1), (1, -1), (1, 1), (-1, 1))):
            lp[lamp.uv].uv = L.uv("lamp", 0.011 + i * 0.022 + a * 0.0078, 0.012 + b * 0.0082)


lamp.place(MP, lamps)

# ------------------------------------------------------------------ occlusion, export ---
bpy.ops.object.select_all(action="DESELECT")


ANGLES = Q.body_angles(46)
SKIN = {}


def room(x, z):
    """half width that is free inside the skin at a place of the cockpit"""
    px = round(Q.px_of(x))
    if px not in SKIN:
        SKIN[px] = Q.body_ring(px, ANGLES), Q.canopy_section(max(px, 1013), 65)[:33] if 1012 < px < 1266 else None
    ring, can = SKIN[px]
    if can and z >= can[0][1]:
        w = 0.0
        for (y0, z0), (y1, z1) in zip(can, can[1:]):
            if z0 <= z <= z1:
                w = y0 + (y1 - y0) * (z - z0) / max(z1 - z0, 1e-9)
        return max(w - 0.015, 0.0)
    ws = [y0 + (y1 - y0) * (z - z0) / (z1 - z0 + 1e-12) for (y0, z0), (y1, z1) in zip(ring, ring[1:]) if min(z0, z1) <= z <= max(z0, z1)]
    w = max(ws) if ws else 0.0
    if can and z > can[0][1] - 0.10:
        w = min(w, can[0][0] - 0.01)
    return max(w - 0.02, 0.0)


def face_viewer(bm, name):
    """the game draws one side only: closed shapes face outwards, open shells towards where they are seen from"""
    from mathutils.bvhtree import BVHTree
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    e = Vector(L.EYE)
    seats = [e, e + Vector((-0.1, 0.12, -0.05)), e + Vector((-0.1, -0.12, -0.05)), e + Vector((0.12, 0, 0.12)), e + Vector((-0.05, 0, -0.35)), e + Vector((0.5, 0, 0.9)), e + Vector((1.6, 0, 0.5)), e + Vector((0.3, 0.9, 0.9)), e + Vector((0.3, -0.9, 0.9)),
             e + Vector((-1.2, 0, 0.6))]
    seen, flipped = set(), 0
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        part, stack, closed = [], [f0], True
        seen.add(f0.index)
        while stack:
            f = stack.pop()
            part.append(f)
            for ed in f.edges:
                if len(ed.link_faces) != 2:
                    closed = False
                for g in ed.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        if closed:
            c = part[0].calc_center_median()
            vote = sum(f.normal.dot(f.calc_center_median() - c) * f.calc_area() for f in part)
        else:
            vote = 0.0
            for k, q in enumerate(seats):
                for f in part[::max(1, len(part) // 60)]:
                    c = f.calc_center_median()
                    for p in [c] + ([c.lerp(v.co, 0.85) for v in f.verts] if len(part) < 4 else []):      # something may stand in front of the middle
                        d = p - q
                        hit = tree.ray_cast(q, d.normalized(), d.length + 0.01)
                        if hit[2] == f.index:
                            vote -= math.copysign(f.calc_area(), f.normal.dot(d)) * (4 if k < 5 else 1)
        if vote < 0:
            for f in part:
                f.normal_flip()
            flipped += len(part)
    print("COCKPIT", name, "turned faces:", flipped, "of", len(bm.faces))


def finish(mesh, name, pivot=(0, 0, 0), ao=True, floor=0.22, hide=()):
    if name == "Interior":                              # nothing may stand out of the fuselage or the canopy
        moved = 0
        for v in mesh.bm.verts:
            y = room(v.co.x, v.co.z)
            if abs(v.co.y) > y:
                v.co.y = math.copysign(y, v.co.y)
                moved += 1
        print("COCKPIT kept inside the skin:", moved, "points")
    if name in ("Interior", "Stick", "Throttle"):
        face_viewer(mesh.bm, name)
    me = bpy.data.meshes.new(name)
    mesh.bm.to_mesh(me)
    mesh.bm.free()
    for x in MATS:
        me.materials.append(x)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    if ao and "--noao" not in args:
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.samples = 96
        sc.render.bake.target = "VERTEX_COLORS"
        sc.world = sc.world or bpy.data.worlds.new("W")
        sc.world.light_settings.distance = 0.40
        for o in bpy.data.objects:
            o.hide_render = o is not ob
        a = me.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
        me.color_attributes.active_color = a
        me.color_attributes.render_color_index = me.color_attributes.find("AO")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="AO")
        ob.select_set(False)
        col, ao_ = me.color_attributes["Col"], me.color_attributes["AO"]
        for p in me.polygons:
            for li in p.loop_indices:
                c = me.vertices[me.loops[li].vertex_index].co
                lit = 0.42 * min(max((L.EYE[2] - 0.62 - c.z) / 0.12, 0), 1) if name == "Interior" and c.x > L.EYE[0] + 0.35 else 0.0      # lamps below the panel
                v = min(1.0, max(floor, lit) + (1.10 - max(floor, lit)) * ao_.data[li].color[0])
                q = col.data[li].color
                col.data[li].color = (q[0] * v, q[1] * v, q[2] * v, 1)
        me.color_attributes.remove(me.color_attributes["AO"])
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.color_attributes.render_color_index = 0
        for o in bpy.data.objects:
            o.hide_render = False
    used = sorted({p.material_index for p in me.polygons})
    idx = [used.index(p.material_index) for p in me.polygons]
    me.materials.clear()
    for i in used:
        me.materials.append(MATS[i])
    for p, i in zip(me.polygons, idx):
        p.material_index = i
    me.transform(Matrix.Translation(-Vector(pivot)))
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_Eurofighter_{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True, mesh_smooth_type="FACE",
                             add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR")
    ob.select_set(False)
    ob.location = pivot
    me.calc_loop_triangles()
    print("COCKPIT", name, len(me.loop_triangles), "tris", [m_.name for m_ in me.materials])
    return ob


# the glass of the display must not shade the cockpit
g_ = Ck()
gl_ = [f for f in k.bm.faces if f.material_index == HG]
for f in gl_:
    q = g_.face([g_.bm.verts.new(v.co) for v in f.verts], HG, WHITE, None, False)
    for a, b in zip(q.loops, f.loops):
        a[g_.uv].uv = b[k.uv].uv
bmesh.ops.delete(k.bm, geom=gl_, context="FACES")
finish(k, "Interior")
finish(st, "Stick", SB, floor=0.45)
finish(th, "Throttle", TB, floor=0.45)
finish(lg, "Legs", floor=0.45)
finish(hs, "HandStick", SB, floor=0.45)
finish(ht, "HandThrottle", TB, floor=0.45)
finish(lamp, "GearLamps", ao=False)
finish(g_, "HudGlass", ao=False)
finish(cg, "CanopyIn", ao=False)
cm = lambda v: [round(v[0] * 100, 2), round(-v[1] * 100, 2), round(v[2] * 100, 2)]      # noqa: E731
json.dump({"eye": cm(L.EYE), "hud": cm(HC), "hud_up": [round(HU.x, 5), 0, round(HU.z, 5)], "hud_half": [gw * 100, gh * 100], "stick": cm(SB), "throttle": cm(TB), "mirrors": MIRRORS},
          open(os.path.join(OUT, "cockpit_parts.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "cockpit.blend"))

# ------------------------------------------------------------------ previews ---
VIEWS = {"eye": (0, 0, 80), "down": (0, -28, 80), "left": (-55, -30, 80), "right": (55, -30, 80), "low": (0, -52, 70), "stick": (0, -46, 32), "thr": (-52, -50, 36), "panel": (0, -36, 50), "back": (150, -10, 90), "up": (0, 25, 90)}
CLOSE = {"h1": ((-0.32, 0.22, 0.50), (0, 0, 0.26)), "h2": ((0.10, 0.36, 0.42), (0, 0, 0.25)), "h3": ((-0.30, -0.28, 0.45), (0, 0, 0.25)), "h4": ((0.38, 0.05, 0.36), (0, 0, 0.25)), "t1": ((-0.35, 0.10, 0.62), (0.0, 0.39, 0.30))}      # the right hand from around: place and target from the foot of the stick
if SHOTS:
    sc = bpy.context.scene
    ids = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in ids else "BLENDER_EEVEE_NEXT"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = 0.9
    w = sc.world = bpy.data.worlds.new("Sky")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.58, 0.82, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.angle = 4.0, 0.01
    sun.rotation_euler = (math.radians(38), math.radians(-28), 0)
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start = 0.02
    cam.location = L.EYE
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    for o in bpy.data.objects:
        o.hide_render = o.name in ("Legs", "HandStick", "HandThrottle") and "--hands" not in args
    for v in SHOTS:
        yaw, pitch, fov = VIEWS.get(v, (0, 0, 40))
        cam.data.angle = math.radians(fov)
        a, b = math.radians(-yaw), math.radians(pitch)
        cam.rotation_euler = Vector((math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b))).to_track_quat("-Z", "Y").to_euler()
        if v in CLOSE:
            cam.location = SB + Vector(CLOSE[v][0])
            cam.rotation_euler = (Vector(CLOSE[v][1]) - Vector(CLOSE[v][0])).to_track_quat("-Z", "Y").to_euler()
        else:
            cam.location = L.EYE
        sc.render.filepath = os.path.join(OUT, f"ck_{v}.png")
        bpy.ops.render.render(write_still=True)
print("COCKPIT_DONE")
