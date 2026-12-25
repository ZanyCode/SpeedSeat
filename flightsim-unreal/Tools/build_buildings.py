"""Buildings, airport and harbour kit for Isla Velocidad (Blender, procedural, no external assets).

Run:  blender -b -P Tools/build_buildings.py -- [out_dir]
Axes like the other Blender tools: +X = front of the building, +Y = left, +Z up, metres,
origin = centre of the footprint at ground level. Material slot names are mapped to Unreal
materials in Content/Python/build_level.py (BUILDING_MATS); slots ending in a variant-able name
(M_Wall, M_Roof, M_Shutter, M_Door, M_Hull) get a random colour per placed building.
Writes <out>/buildings/*.fbx and <out>/buildings/kit.json (footprints for the placement).
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 1 else os.path.join(HERE, "out"), "buildings")
os.makedirs(OUT, exist_ok=True)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)


def mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


class B:
    """Mesh builder with box-projected UVs (1 UV unit = 2 m) and a local transform."""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.slots = []
        self.off = Vector((0, 0, 0))
        self.rot = 0.0

    def s(self, n):
        if n not in self.slots:
            self.slots.append(n)
        return self.slots.index(n)

    def tf(self, v):
        c, s_ = math.cos(self.rot), math.sin(self.rot)
        return Vector((v[0] * c - v[1] * s_ + self.off.x, v[0] * s_ + v[1] * c + self.off.y, v[2] + self.off.z))

    def poly(self, vs, m, uvs=None):
        vv = [self.tf(v) for v in vs]
        try:
            f = self.bm.faces.new([self.bm.verts.new(v) for v in vv])
        except ValueError:
            return None
        f.material_index = self.s(m)
        n = (vv[1] - vv[0]).cross(vv[2] - vv[0])
        ax = max(range(3), key=lambda i: abs(n[i]))
        for i, l in enumerate(f.loops):
            if uvs:
                l[self.uv].uv = uvs[i]
            else:
                p = vs[i]
                a, b_ = [(1, 2), (0, 2), (0, 1)][ax]
                l[self.uv].uv = (p[a] * 0.5, p[b_] * 0.5)
        return f

    def box(self, c, size, m, top=True, bottom=False):
        cx, cy, cz = c
        sx, sy, sz = (v / 2 for v in size)
        P = [(cx + dx * sx, cy + dy * sy, cz + dz * sz) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6)]
        if top:
            faces.append((1, 5, 7, 3))
        if bottom:
            faces.append((0, 2, 6, 4))
        for f in faces:
            self.poly([P[i] for i in f], m)

    def block(self, x0, x1, y0, y1, z0, z1, m, top=True):
        self.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), m, top)

    def cyl(self, c, r0, r1, h, m, n=12, cap=True):
        cx, cy, cz = c
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            p = lambda r, a, z: (cx + r * math.cos(a), cy + r * math.sin(a), z)
            self.poly([p(r0, a0, cz), p(r0, a1, cz), p(r1, a1, cz + h), p(r1, a0, cz + h)], m,
                      [(k / n * 4, 0), ((k + 1) / n * 4, 0), ((k + 1) / n * 4, h * 0.5), (k / n * 4, h * 0.5)])
        if cap and r1 > 0:
            self.poly([(cx + r1 * math.cos(2 * math.pi * k / n), cy + r1 * math.sin(2 * math.pi * k / n), cz + h) for k in range(n)], m)

    def gable(self, x0, x1, y0, y1, ze, zr, roof, wall, over=0.4, along_x=True):
        """Gable roof, ridge along X (or Y); gable ends filled with `wall`."""
        if along_x:
            ym = (y0 + y1) / 2
            dz = (zr - ze) / ((y1 - y0) / 2) * over
            X0, X1 = x0 - over, x1 + over
            self.poly([(X0, y0 - over, ze - dz), (X1, y0 - over, ze - dz), (X1, ym, zr), (X0, ym, zr)], roof)
            self.poly([(X1, y1 + over, ze - dz), (X0, y1 + over, ze - dz), (X0, ym, zr), (X1, ym, zr)], roof)
            self.poly([(X0, ym, zr), (X1, ym, zr), (X1, y0 - over, ze - dz), (X0, y0 - over, ze - dz)], roof)  # underside
            self.poly([(X1, ym, zr), (X0, ym, zr), (X0, y1 + over, ze - dz), (X1, y1 + over, ze - dz)], roof)
            self.poly([(x1, y0, ze), (x1, y1, ze), (x1, ym, zr)], wall)
            self.poly([(x0, y1, ze), (x0, y0, ze), (x0, ym, zr)], wall)
        else:
            xm = (x0 + x1) / 2
            dz = (zr - ze) / ((x1 - x0) / 2) * over
            Y0, Y1 = y0 - over, y1 + over
            self.poly([(x1 + over, Y0, ze - dz), (x1 + over, Y1, ze - dz), (xm, Y1, zr), (xm, Y0, zr)], roof)
            self.poly([(x0 - over, Y1, ze - dz), (x0 - over, Y0, ze - dz), (xm, Y0, zr), (xm, Y1, zr)], roof)
            self.poly([(xm, Y0, zr), (xm, Y1, zr), (x1 + over, Y1, ze - dz), (x1 + over, Y0, ze - dz)], roof)
            self.poly([(xm, Y1, zr), (xm, Y0, zr), (x0 - over, Y0, ze - dz), (x0 - over, Y1, ze - dz)], roof)
            self.poly([(x0, y0, ze), (x1, y0, ze), (xm, y0, zr)], wall)
            self.poly([(x1, y1, ze), (x0, y1, ze), (xm, y1, zr)], wall)

    def hip(self, x0, x1, y0, y1, ze, h, roof, over=0.5):
        X0, X1, Y0, Y1 = x0 - over, x1 + over, y0 - over, y1 + over
        z = ze - 0.15
        w, d = X1 - X0, Y1 - Y0
        r = min(w, d) / 2
        if w >= d:
            a, b_ = (X0 + r, (Y0 + Y1) / 2, ze + h), (X1 - r, (Y0 + Y1) / 2, ze + h)
        else:
            a, b_ = ((X0 + X1) / 2, Y0 + r, ze + h), ((X0 + X1) / 2, Y1 - r, ze + h)
        if w >= d:
            self.poly([(X0, Y0, z), (X1, Y0, z), b_, a], roof)
            self.poly([(X1, Y1, z), (X0, Y1, z), a, b_], roof)
            self.poly([(X1, Y0, z), (X1, Y1, z), b_], roof)
            self.poly([(X0, Y1, z), (X0, Y0, z), a], roof)
        else:
            self.poly([(X1, Y0, z), (X1, Y1, z), b_, a], roof)
            self.poly([(X0, Y1, z), (X0, Y0, z), a, b_], roof)
            self.poly([(X0, Y0, z), (X1, Y0, z), a], roof)
            self.poly([(X1, Y1, z), (X0, Y1, z), b_], roof)
        self.poly([(X0, Y0, z), (X0, Y1, z), (X1, Y1, z), (X1, Y0, z)], roof)  # soffit

    def pyramid(self, cx, cy, half, ze, h, roof):
        p = [(cx - half, cy - half, ze), (cx + half, cy - half, ze), (cx + half, cy + half, ze), (cx - half, cy + half, ze)]
        top = (cx, cy, ze + h)
        for i in range(4):
            self.poly([p[i], p[(i + 1) % 4], top], roof)

    def opening(self, side, coord, u, z, w, h, kind="window", shutters=True):
        """Window or door on a wall. side: 'x+','x-','y+','y-'; coord = wall position; u = position along the wall."""
        def P(n, uu, zz):
            # n: offset out of the wall
            if side == "x+":
                return (coord + n, uu, zz)
            if side == "x-":
                return (coord - n, -uu, zz)
            if side == "y+":
                return (-uu, coord + n, zz)
            return (uu, coord - n, zz)

        def quad(n, u0, u1, z0, z1, m):
            self.poly([P(n, u0, z0), P(n, u1, z0), P(n, u1, z1), P(n, u0, z1)], m)

        fill = "M_WindowGlass" if kind == "window" else "M_Door"
        quad(0.02, u - w / 2, u + w / 2, z, z + h, fill)
        t = 0.09
        quad(0.05, u - w / 2 - t, u + w / 2 + t, z + h, z + h + t, "M_Trim")
        quad(0.05, u - w / 2 - t, u - w / 2, z, z + h, "M_Trim")
        quad(0.05, u + w / 2, u + w / 2 + t, z, z + h, "M_Trim")
        if kind == "window":
            quad(0.07, u - w / 2 - t, u + w / 2 + t, z - t, z, "M_Trim")
            quad(0.03, u - 0.02, u + 0.02, z, z + h, "M_Trim")
            if shutters:
                quad(0.06, u - w / 2 - t - w / 2, u - w / 2 - t, z, z + h, "M_Shutter")
                quad(0.06, u + w / 2 + t, u + w / 2 + t + w / 2, z, z + h, "M_Shutter")

    def export(self, name):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-5)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        for sl in self.slots:
            me.materials.append(mat(sl))
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                                 apply_unit_scale=True, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
        bpy.data.objects.remove(ob, do_unlink=True)


KIT = {}


def reg(name, sx, sy, kind):
    KIT[name] = {"size": [sx, sy], "kind": kind}


def walls(b, x0, x1, y0, y1, z0, z1, m="M_Wall"):
    b.block(x0, x1, y0, y1, z0, z1, m, top=False)


def row_windows(b, side, coord, length, z, w=0.9, h=1.2, n=None, skip=None, shutters=True):
    n = n or max(1, int(length / 2.6))
    for i in range(n):
        if skip is not None and i == skip:
            continue
        u = -length / 2 + length * (i + 0.5) / n
        b.opening(side, coord, u, z, w, h, "window", shutters)


def railing(b, x0, x1, y0, y1, z, along_x=True, m="M_Trim"):
    """Veranda railing along a line (x0..x1 at y0, or y0..y1 at x0)."""
    if along_x:
        b.block(x0, x1, y0 - 0.04, y0 + 0.04, z + 0.9, z + 0.98, m)
        n = int((x1 - x0) / 0.25)
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            b.block(x - 0.025, x + 0.025, y0 - 0.025, y0 + 0.025, z, z + 0.9, m)
    else:
        b.block(x0 - 0.04, x0 + 0.04, y0, y1, z + 0.9, z + 0.98, m)
        n = int((y1 - y0) / 0.25)
        for i in range(n + 1):
            y = y0 + (y1 - y0) * i / n
            b.block(x0 - 0.025, x0 + 0.025, y - 0.025, y + 0.025, z, z + 0.9, m)


# ------------------------------------------------------------------ houses ---
def house_small(name="house_small", w=7.0, d=6.0):
    b = B()
    b.block(-d / 2 - 0.1, d / 2 + 0.1, -w / 2 - 0.1, w / 2 + 0.1, 0, 0.45, "M_Concrete")
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0.45, 3.2)
    b.hip(-d / 2, d / 2, -w / 2, w / 2, 3.2, 1.6, "M_Roof", 0.55)
    b.opening("x+", d / 2, -1.0, 0.45, 0.95, 2.1, "door")
    b.opening("x+", d / 2, 1.6, 1.4, 0.9, 1.2)
    row_windows(b, "y+", w / 2, d, 1.4, n=2)
    row_windows(b, "y-", w / 2, d, 1.4, n=2)
    row_windows(b, "x-", d / 2, w, 1.4, n=2)
    # front steps
    b.block(d / 2 + 0.1, d / 2 + 0.6, -1.6, -0.4, 0, 0.25, "M_Concrete")
    b.export(name)
    reg(name, d + 1.2, w + 1.2, "house")


def house_stilt():
    b = B()
    w, d, f = 6.0, 5.0, 1.3
    for x in (-d / 2, 0, d / 2):
        for y in (-w / 2, 0, w / 2):
            b.block(x - 0.12, x + 0.12, y - 0.12, y + 0.12, 0, f, "M_Wood")
    for x in (d / 2 + 1.6,):
        for y in (-w / 2, w / 2):
            b.block(x - 0.1, x + 0.1, y - 0.1, y + 0.1, 0, f + 2.6, "M_Wood")
    b.block(-d / 2 - 0.1, d / 2 + 1.7, -w / 2 - 0.1, w / 2 + 0.1, f - 0.15, f, "M_Wood")
    walls(b, -d / 2, d / 2, -w / 2, w / 2, f, f + 2.6)
    b.gable(-d / 2, d / 2 + 1.6, -w / 2, w / 2, f + 2.6, f + 4.3, "M_Roof", "M_Wall", 0.4)
    railing(b, d / 2 + 1.6, d / 2 + 1.6, -w / 2, w / 2 - 1.2, f, along_x=False)
    b.opening("x+", d / 2, 1.8, f, 0.9, 2.0, "door")
    b.opening("x+", d / 2, -1.2, f + 0.9, 1.0, 1.1)
    row_windows(b, "y+", w / 2, d, f + 0.9, n=2)
    row_windows(b, "y-", w / 2, d, f + 0.9, n=2)
    # stairs
    for i in range(6):
        b.block(d / 2 + 1.7 + i * 0.28, d / 2 + 1.98 + i * 0.28, 1.9, 2.8, f - (i + 1) * 0.22, f - (i + 1) * 0.22 + 0.06, "M_Wood")
    b.export("house_stilt")
    reg("house_stilt", d + 4.0, w + 1.0, "house")


def house_two():
    b = B()
    w, d = 8.0, 7.0
    b.block(-d / 2 - 0.1, d / 2 + 0.1, -w / 2 - 0.1, w / 2 + 0.1, 0, 0.4, "M_Concrete")
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0.4, 6.2)
    b.gable(-d / 2, d / 2, -w / 2, w / 2, 6.2, 8.0, "M_Roof", "M_Wall", 0.5, along_x=False)
    b.block(-d / 2 + 0.05, d / 2 - 0.05, -w / 2 - 0.02, w / 2 + 0.02, 3.25, 3.4, "M_Trim")
    # balcony on the upper floor
    b.block(d / 2, d / 2 + 1.4, -w / 2 + 0.5, w / 2 - 0.5, 3.25, 3.45, "M_Concrete")
    railing(b, d / 2 + 1.4, d / 2 + 1.4, -w / 2 + 0.5, w / 2 - 0.5, 3.45, along_x=False)
    b.opening("x+", d / 2, 0.0, 0.4, 1.0, 2.2, "door")
    b.opening("x+", d / 2, -2.3, 1.4, 1.0, 1.3)
    b.opening("x+", d / 2, 2.3, 1.4, 1.0, 1.3)
    for u in (-2.3, 0.0, 2.3):
        b.opening("x+", d / 2, u, 3.45, 1.0, 2.1, "door" if u == 0 else "window")
    for z in (1.4, 4.3):
        row_windows(b, "y+", w / 2, d, z, n=2)
        row_windows(b, "y-", w / 2, d, z, n=2)
        row_windows(b, "x-", d / 2, w, z, n=3)
    b.export("house_two")
    reg("house_two", d + 2.5, w + 1.0, "house")


def house_colonial():
    b = B()
    w, d = 11.0, 8.0
    b.block(-d / 2 - 0.2, d / 2 + 2.6, -w / 2 - 0.2, w / 2 + 0.2, 0, 0.6, "M_Concrete")
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0.6, 6.8)
    # two-storey veranda with columns
    for y in (-w / 2, -w / 4, 0, w / 4, w / 2):
        b.block(d / 2 + 2.2, d / 2 + 2.45, y - 0.12, y + 0.12, 0.6, 6.8, "M_Trim")
    b.block(d / 2, d / 2 + 2.5, -w / 2 - 0.1, w / 2 + 0.1, 3.6, 3.8, "M_Wood")
    railing(b, d / 2 + 2.4, d / 2 + 2.4, -w / 2, w / 2, 3.8, along_x=False)
    b.hip(-d / 2, d / 2 + 2.5, -w / 2, w / 2, 6.8, 2.2, "M_Roof", 0.6)
    for z in (0.6, 3.8):
        for u in (-3.8, -1.3, 1.3, 3.8):
            b.opening("x+", d / 2, u, z + (0.0 if abs(u) == 1.3 else 0.8), 1.1, 2.3 if abs(u) == 1.3 else 1.5, "door" if abs(u) == 1.3 else "window")
        row_windows(b, "y+", w / 2, d, z + 0.9, n=3, h=1.5)
        row_windows(b, "y-", w / 2, d, z + 0.9, n=3, h=1.5)
        row_windows(b, "x-", d / 2, w, z + 0.9, n=4, h=1.5)
    b.block(d / 2 + 2.6, d / 2 + 3.4, -1.2, 1.2, 0, 0.3, "M_Concrete")
    b.export("house_colonial")
    reg("house_colonial", d + 4.4, w + 1.4, "house")


def hut_fisher():
    b = B()
    w, d = 4.0, 3.5
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0, 2.3, "M_Wood")
    b.gable(-d / 2, d / 2, -w / 2, w / 2, 2.3, 4.2, "M_Thatch", "M_Wood", 0.6)
    b.opening("x+", d / 2, 0.6, 0, 0.9, 1.9, "door")
    b.opening("y+", w / 2, 0.0, 1.0, 0.7, 0.7, shutters=False)
    # nets on poles
    for y in (-w / 2 - 1.5, -w / 2 - 3.5):
        b.block(1.4, 1.5, y - 0.05, y + 0.05, 0, 2.0, "M_Wood")
    b.poly([(1.45, -w / 2 - 1.5, 1.9), (1.45, -w / 2 - 3.5, 1.9), (1.45, -w / 2 - 3.5, 0.6), (1.45, -w / 2 - 1.5, 0.6)], "M_Net")
    b.export("hut_fisher")
    reg("hut_fisher", d + 1.2, w + 4.5, "hut")


def church():
    b = B()
    w, d = 9.0, 18.0
    b.block(-d / 2 - 0.3, d / 2 + 0.3, -w / 2 - 0.3, w / 2 + 0.3, 0, 0.5, "M_Stone")
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0.5, 7.0, "M_ChurchWall")
    b.gable(-d / 2, d / 2, -w / 2, w / 2, 7.0, 10.5, "M_RoofRed", "M_ChurchWall", 0.5)
    for i in range(5):
        x = -d / 2 + 2.5 + i * 3.2
        for side in ("y+", "y-"):
            b.opening(side, w / 2, x if side == "y-" else -x, 2.2, 1.1, 3.0, shutters=False)
    # bell tower in front
    tx = d / 2 + 2.0
    walls(b, tx - 2.0, tx + 2.0, -2.0, 2.0, 0.0, 15.0, "M_ChurchWall")
    b.block(tx - 2.2, tx + 2.2, -2.2, 2.2, 15.0, 15.4, "M_Trim")
    b.pyramid(tx, 0, 2.2, 15.4, 4.0, "M_RoofRed")
    b.block(tx - 0.06, tx + 0.06, -0.06, 0.06, 19.4, 21.2, "M_Metal")
    b.block(tx - 0.06, tx + 0.06, -0.5, 0.5, 20.4, 20.55, "M_Metal")
    for side, c in (("x+", tx + 2.0), ("y+", 2.0), ("y-", 2.0)):
        b.opening(side, c, 0.0 if side == "x+" else (-tx if side == "y+" else tx), 11.5, 1.2, 2.2, shutters=False)
    b.opening("x+", tx + 2.0, 0.0, 0.0, 1.8, 3.2, "door")
    b.export("church")
    reg("church", d + 5.0, w + 1.0, "church")


def market():
    b = B()
    w, d = 8.0, 14.0
    b.block(-d / 2, d / 2, -w / 2, w / 2, 0, 0.25, "M_Concrete")
    for x in (-d / 2 + 0.3, -d / 6, d / 6, d / 2 - 0.3):
        for y in (-w / 2 + 0.3, w / 2 - 0.3):
            b.block(x - 0.15, x + 0.15, y - 0.15, y + 0.15, 0.25, 3.6, "M_Wood")
    b.gable(-d / 2, d / 2, -w / 2, w / 2, 3.6, 5.6, "M_Roof", "M_Wood", 0.6)
    for i, x in enumerate((-d / 3, 0, d / 3)):
        b.block(x - 1.5, x + 1.5, -1.8, -0.8, 0.25, 1.1, "M_Wood")
        b.block(x - 1.5, x + 1.5, 0.8, 1.8, 0.25, 1.1, "M_Wood")
        b.block(x - 1.3, x + 1.3, -1.7, -0.9, 1.1, 1.35, "M_Fruit" if i % 2 == 0 else "M_FruitGreen")
        b.block(x - 1.3, x + 1.3, 0.9, 1.7, 1.1, 1.35, "M_FruitGreen" if i % 2 == 0 else "M_Fruit")
    b.export("market")
    reg("market", d + 1.5, w + 1.5, "market")


def distillery():
    b = B()
    w, d = 10.0, 20.0
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0, 6.0, "M_Stone")
    b.gable(-d / 2, d / 2, -w / 2, w / 2, 6.0, 8.5, "M_MetalRoof", "M_Stone", 0.4)
    b.cyl((-d / 2 + 2.0, w / 2 + 1.4, 0), 1.0, 0.7, 17.0, "M_Brick", 12)
    b.opening("x+", d / 2, 0.0, 0, 3.0, 3.6, "door")
    row_windows(b, "y+", w / 2, d, 2.4, n=5, shutters=False)
    row_windows(b, "y-", w / 2, d, 2.4, n=5, shutters=False)
    for i in range(6):
        b.cyl((d / 2 + 1.2, -w / 2 + 1.0 + i * 1.0, 0), 0.38, 0.38, 0.95, "M_Wood", 10)
    b.export("distillery")
    reg("distillery", d + 3.0, w + 3.5, "big")


def hotel():
    b = B()
    w, d, fl = 24.0, 11.0, 3.1
    b.block(-d / 2 - 0.2, d / 2 + 0.2, -w / 2 - 0.2, w / 2 + 0.2, 0, 0.4, "M_Concrete")
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0.4, 0.4 + 3 * fl, "M_HotelWall")
    top = 0.4 + 3 * fl
    b.block(-d / 2, d / 2, -w / 2, w / 2, top, top + 0.1, "M_Concrete")
    b.block(-d / 2 - 0.1, d / 2 + 0.1, -w / 2 - 0.1, w / 2 + 0.1, top, top + 0.9, "M_Trim", top=False)
    for k in range(3):
        z = 0.4 + k * fl
        if k > 0:
            b.block(d / 2, d / 2 + 1.5, -w / 2 + 0.3, w / 2 - 0.3, z - 0.15, z, "M_Concrete")
            railing(b, d / 2 + 1.5, d / 2 + 1.5, -w / 2 + 0.3, w / 2 - 0.3, z, along_x=False, m="M_Trim")
        for u in range(8):
            uu = -w / 2 + w * (u + 0.5) / 8
            b.opening("x+", d / 2, uu, z + (0 if k > 0 or u in (3, 4) else 0.9), 1.6, 2.3 if (k > 0 or u in (3, 4)) else 1.4, "door" if (k > 0 or u in (3, 4)) else "window", shutters=False)
        row_windows(b, "x-", d / 2, w, z + 0.9, n=8, shutters=False)
    b.block(d / 2 + 0.1, d / 2 + 0.25, -4.0, 4.0, top + 0.95, top + 2.3, "M_Sign")
    b.export("hotel")
    reg("hotel", d + 3.0, w + 1.0, "big")


def school():
    b = B()
    walls(b, -3.5, 3.5, -10, 10, 0, 3.4)
    b.hip(-3.5, 3.5, -10, 10, 3.4, 1.8, "M_Roof", 0.8)
    walls(b, -14, -3.5, 6.5, 10, 0, 3.4)
    b.gable(-14, -3.5, 6.5, 10, 3.4, 5.0, "M_Roof", "M_Wall", 0.6)
    row_windows(b, "x+", 3.5, 20, 1.0, n=7, h=1.6, w=1.4, skip=3, shutters=False)
    b.opening("x+", 3.5, 0.0, 0, 1.6, 2.3, "door")
    row_windows(b, "x-", 3.5, 20, 1.0, n=7, h=1.6, w=1.4, shutters=False)
    b.block(9, 9.1, -6, -5.9, 0, 7, "M_Metal")  # flag pole
    b.poly([(9.05, -6.0, 6.9), (9.05, -7.6, 6.9), (9.05, -7.6, 5.9), (9.05, -6.0, 5.9)], "M_Flag")
    b.export("school")
    reg("school", 19.0, 22.0, "big")


def shop():
    b = B()
    w, d = 8.0, 7.0
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0, 6.4)
    b.block(-d / 2, d / 2, -w / 2, w / 2, 6.4, 6.5, "M_Concrete")
    b.block(-d / 2 - 0.1, d / 2 + 0.1, -w / 2 - 0.1, w / 2 + 0.1, 6.4, 7.1, "M_Trim", top=False)
    b.opening("x+", d / 2, -2.2, 0, 2.6, 2.4, "window", shutters=False)
    b.opening("x+", d / 2, 1.8, 0, 1.4, 2.4, "door")
    for u in (-2.3, 0, 2.3):
        b.opening("x+", d / 2, u, 3.9, 1.0, 1.4)
    b.poly([(d / 2, -w / 2, 3.1), (d / 2, w / 2, 3.1), (d / 2 + 1.6, w / 2, 2.6), (d / 2 + 1.6, -w / 2, 2.6)], "M_Awning")
    b.block(d / 2 + 0.05, d / 2 + 0.15, -2.5, 2.5, 3.3, 3.8, "M_Sign")
    b.export("shop")
    reg("shop", d + 2.0, w + 0.5, "house")


def warehouse():
    b = B()
    w, d = 14.0, 20.0
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0, 6.0, "M_MetalWall")
    b.gable(-d / 2, d / 2, -w / 2, w / 2, 6.0, 7.8, "M_MetalRoof", "M_MetalWall", 0.3)
    b.opening("x+", d / 2, 0, 0, 5.0, 4.6, "door")
    b.export("warehouse")
    reg("warehouse", d + 1.0, w + 1.0, "big")


def gas_station():
    b = B()
    b.block(-6, 6, -6, 6, 0, 0.1, "M_Concrete")
    for x in (-3, 3):
        for y in (-2.5, 2.5):
            b.block(x - 0.2, x + 0.2, y - 0.2, y + 0.2, 0.1, 4.6, "M_Trim")
    b.block(-4.5, 4.5, -4, 4, 4.6, 5.3, "M_Sign")
    for y in (-1.2, 1.2):
        b.block(-0.4, 0.4, y - 0.3, y + 0.3, 0.1, 1.7, "M_Pump")
    walls(b, -5.5, -3.2, -6, 0, 0, 3.4)
    b.block(-5.5, -3.2, -6, 0, 3.4, 3.6, "M_Concrete")
    b.opening("x+", -3.2, -3, 0, 2.2, 2.3, "window", shutters=False)
    b.export("gas_station")
    reg("gas_station", 13.0, 13.0, "big")


def beach_bar():
    b = B()
    n = 8
    for k in range(n):
        a = 2 * math.pi * k / n
        b.block(3.2 * math.cos(a) - 0.1, 3.2 * math.cos(a) + 0.1, 3.2 * math.sin(a) - 0.1, 3.2 * math.sin(a) + 0.1, 0, 2.8, "M_Wood")
    b.cyl((0, 0, 2.7), 4.6, 0.05, 2.4, "M_Thatch", 8, cap=False)
    b.cyl((0, 0, 2.7), 4.6, 4.6, 0.01, "M_Thatch", 8, cap=True)
    b.cyl((0, 0, 0), 2.0, 2.0, 1.1, "M_Wood", 8)
    for k in range(10):
        a = 2 * math.pi * k / 10
        b.cyl((2.5 * math.cos(a), 2.5 * math.sin(a), 0), 0.18, 0.18, 0.75, "M_Shutter", 6)
    b.block(-0.3, 0.3, -0.3, 0.3, 0, 2.7, "M_Wood")
    b.export("beach_bar")
    reg("beach_bar", 10.0, 10.0, "bar")


# ------------------------------------------------------------------ airport ---
def tower():
    b = B()
    walls(b, -2.5, 2.5, -2.5, 2.5, 0, 12.0, "M_Concrete")
    for z in (3, 6, 9):
        b.opening("x+", 2.5, 0, z - 1.3, 0.8, 1.0, shutters=False)
        b.opening("y+", 2.5, 0, z - 1.3, 0.8, 1.0, shutters=False)
    b.opening("x+", 2.5, 0.8, 0, 1.0, 2.2, "door")
    b.block(-3.8, 3.8, -3.8, 3.8, 12.0, 12.4, "M_Concrete")
    railing(b, -3.8, 3.8, -3.8, -3.8, 12.4)
    railing(b, -3.8, 3.8, 3.8, 3.8, 12.4)
    # glass cab, slanted panes
    c0, c1 = 3.0, 3.4
    pts0 = [(-c0, -c0), (c0, -c0), (c0, c0), (-c0, c0)]
    pts1 = [(-c1, -c1), (c1, -c1), (c1, c1), (-c1, c1)]
    for i in range(4):
        a, bb = pts0[i], pts0[(i + 1) % 4]
        A, BB = pts1[i], pts1[(i + 1) % 4]
        b.poly([(a[0], a[1], 13.4), (bb[0], bb[1], 13.4), (BB[0], BB[1], 16.0), (A[0], A[1], 16.0)], "M_TowerGlass")
        b.poly([(a[0], a[1], 12.4), (bb[0], bb[1], 12.4), (bb[0], bb[1], 13.4), (a[0], a[1], 13.4)], "M_Concrete")
    b.block(-3.9, 3.9, -3.9, 3.9, 16.0, 16.5, "M_Trim")
    b.block(-0.05, 0.05, -0.05, 0.05, 16.5, 20.0, "M_Metal")
    b.block(-0.15, 0.15, -0.15, 0.15, 19.8, 20.1, "M_LampRed")
    b.export("tower")
    reg("tower", 8.0, 8.0, "airport")


def hangar():
    b = B()
    w, d, h = 26.0, 30.0, 9.5
    n = 12
    # arched roof along X (door at +X)
    prof = [(-w / 2 + w * i / n, h * 0.55 + h * 0.45 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    for i in range(n):
        (y0, z0), (y1, z1) = prof[i], prof[i + 1]
        b.poly([(-d / 2, y0, z0), (d / 2, y0, z0), (d / 2, y1, z1), (-d / 2, y1, z1)], "M_MetalRoof")
        b.poly([(d / 2, y0, z0), (-d / 2, y0, z0), (-d / 2, y1, z1), (d / 2, y1, z1)], "M_MetalRoof")
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0, h * 0.55, "M_MetalWall")
    # back gable
    for i in range(n):
        (y0, z0), (y1, z1) = prof[i], prof[i + 1]
        b.poly([(-d / 2, y1, z1), (-d / 2, y0, z0), (-d / 2, y0, h * 0.55), (-d / 2, y1, h * 0.55)], "M_MetalWall")
    # front: door panels, one slid open
    for i in range(n):
        (y0, z0), (y1, z1) = prof[i], prof[i + 1]
        b.poly([(d / 2, y0, max(z0, 7.0)), (d / 2, y1, max(z1, 7.0)), (d / 2, y1, 7.0), (d / 2, y0, 7.0)], "M_MetalWall")
    b.block(d / 2 + 0.05, d / 2 + 0.25, -w / 2, -w / 2 + 6.5, 0, 7.0, "M_HangarDoor")
    b.block(d / 2 + 0.35, d / 2 + 0.55, -w / 2 + 5.5, -w / 2 + 12.0, 0, 7.0, "M_HangarDoor")
    b.block(d / 2 + 0.05, d / 2 + 0.25, w / 2 - 6.5, w / 2, 0, 7.0, "M_HangarDoor")
    b.block(d / 2 - 0.1, d / 2 + 0.6, -w / 2, w / 2, 7.0, 7.3, "M_Trim")
    b.block(-d / 2, d / 2, -w / 2, w / 2, 0, 0.05, "M_Concrete")
    b.block(d / 2 - 0.2, d / 2 + 0.3, -6, 6, 8.0, 9.2, "M_Sign")
    b.export("hangar")
    reg("hangar", d + 1.0, w + 1.0, "airport")


def terminal():
    b = B()
    w, d = 30.0, 12.0
    walls(b, -d / 2, d / 2, -w / 2, w / 2, 0, 5.0, "M_Wall")
    b.block(-d / 2 - 1.5, d / 2 + 2.5, -w / 2 - 1.0, w / 2 + 1.0, 5.0, 5.4, "M_Trim")
    b.block(-d / 2, d / 2, -w / 2, w / 2, 5.0, 5.05, "M_Concrete")
    b.poly([(d / 2 + 0.03, -w / 2 + 1, 0.3), (d / 2 + 0.03, w / 2 - 1, 0.3), (d / 2 + 0.03, w / 2 - 1, 4.4), (d / 2 + 0.03, -w / 2 + 1, 4.4)], "M_TowerGlass")
    for y in range(-14, 15, 3):
        b.block(d / 2 + 2.2, d / 2 + 2.4, y - 0.1, y + 0.1, 0, 5.0, "M_Trim")
    row_windows(b, "x-", d / 2, w, 1.2, n=8, shutters=False)
    b.block(d / 2 + 2.4, d / 2 + 2.55, -7, 7, 5.5, 6.8, "M_Sign")
    b.export("terminal")
    reg("terminal", d + 4.0, w + 2.0, "airport")


def windsock():
    b = B()
    b.cyl((0, 0, 0), 0.08, 0.06, 6.0, "M_Metal", 8)
    n = 5
    for i in range(n):
        x0, x1 = 0.2 + i * 0.7, 0.2 + (i + 1) * 0.7
        r0, r1 = 0.45 - i * 0.05, 0.45 - (i + 1) * 0.05
        z0, z1 = 5.6 - i * 0.12, 5.6 - (i + 1) * 0.12
        for k in range(10):
            a0, a1 = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10
            m = "M_SockOrange" if i % 2 == 0 else "M_SockWhite"
            q = [(x0, r0 * math.cos(a0), z0 + r0 * math.sin(a0)), (x1, r1 * math.cos(a0), z1 + r1 * math.sin(a0)),
                 (x1, r1 * math.cos(a1), z1 + r1 * math.sin(a1)), (x0, r0 * math.cos(a1), z0 + r0 * math.sin(a1))]
            b.poly(q, m)
            b.poly(q[::-1], m)
    b.export("windsock")
    reg("windsock", 4.0, 1.5, "airport")


def fuel_truck():
    b = B()
    b.block(1.6, 3.6, -1.1, 1.1, 0.6, 2.6, "M_TruckCab")
    b.block(3.3, 3.62, -1.0, 1.0, 1.5, 2.4, "M_TowerGlass")
    b.block(-3.6, 3.6, -0.9, 0.9, 0.5, 0.8, "M_Metal")
    b.rot = 0
    tank = B()
    for k in range(16):
        a0, a1 = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
        r = 1.05
        b.poly([(-3.5, r * math.cos(a0), 1.9 + r * math.sin(a0)), (1.4, r * math.cos(a0), 1.9 + r * math.sin(a0)),
                (1.4, r * math.cos(a1), 1.9 + r * math.sin(a1)), (-3.5, r * math.cos(a1), 1.9 + r * math.sin(a1))], "M_Tank")
    b.poly([(1.4, 1.05 * math.cos(2 * math.pi * k / 16), 1.9 + 1.05 * math.sin(2 * math.pi * k / 16)) for k in range(16)], "M_Tank")
    b.poly([(-3.5, 1.05 * math.cos(-2 * math.pi * k / 16), 1.9 + 1.05 * math.sin(-2 * math.pi * k / 16)) for k in range(16)], "M_Tank")
    tank.bm.free()
    for x in (-2.6, -1.4, 2.6):
        for y in (-1.0, 1.0):
            for k in range(10):
                a0, a1 = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10
                r = 0.5
                yy = y + (0.15 if y > 0 else -0.15)
                b.poly([(x + r * math.cos(a0), y, 0.5 + r * math.sin(a0)), (x + r * math.cos(a1), y, 0.5 + r * math.sin(a1)),
                        (x + r * math.cos(a1), yy, 0.5 + r * math.sin(a1)), (x + r * math.cos(a0), yy, 0.5 + r * math.sin(a0))], "M_Tire")
            b.poly([(x + 0.5 * math.cos(2 * math.pi * k / 10), y + (0.15 if y > 0 else -0.15), 0.5 + 0.5 * math.sin(2 * math.pi * k / 10)) for k in range(10)], "M_Tire")
    b.export("fuel_truck")
    reg("fuel_truck", 7.5, 2.5, "vehicle")


def papi():
    b = B()
    for i in range(4):
        y = i * 9.0
        b.block(-0.4, 0.4, y - 0.5, y + 0.5, 0, 0.5, "M_Concrete")
        b.block(0.38, 0.42, y - 0.3, y - 0.05, 0.15, 0.4, "M_LampRed")
        b.block(0.38, 0.42, y + 0.05, y + 0.3, 0.15, 0.4, "M_LampWhite")
    b.export("papi")
    reg("papi", 1.0, 28.0, "airport")


def runway_light():
    b = B()
    b.cyl((0, 0, 0), 0.06, 0.06, 0.35, "M_Metal", 6)
    b.cyl((0, 0, 0.35), 0.1, 0.08, 0.12, "M_LampWhite", 8)
    b.export("runway_light")
    reg("runway_light", 0.3, 0.3, "light")


def fence():
    b = B()
    for i in range(6):
        x = -10 + i * 4
        b.block(x - 0.04, x + 0.04, -0.04, 0.04, 0, 2.0, "M_Metal")
    for z in (0.5, 1.1, 1.7):
        b.block(-10, 10, -0.015, 0.015, z, z + 0.03, "M_Metal")
    b.export("fence")
    reg("fence", 20.0, 0.2, "fence")


# ------------------------------------------------------------------ harbour ---
def pier():
    b = B()
    L, W = 10.0, 3.0
    b.block(-L / 2, L / 2, -W / 2, W / 2, 1.2, 1.4, "M_Wood")
    for x in (-L / 2 + 0.3, 0, L / 2 - 0.3):
        for y in (-W / 2 + 0.15, W / 2 - 0.15):
            b.block(x - 0.15, x + 0.15, y - 0.15, y + 0.15, -3.0, 1.2, "M_WoodDark")
    for y in (-W / 2, W / 2):
        b.block(-L / 2, L / 2, y - 0.06, y + 0.06, 1.4, 1.55, "M_WoodDark")
    b.export("pier")
    reg("pier", L, W, "pier")


def hull(b, L, Wd, H, m="M_Hull"):
    """Boat hull: lofted U sections along X, bow at +X."""
    n, k = 12, 8
    rings = []
    for i in range(n + 1):
        t = i / n
        x = -L / 2 + L * t
        wf = math.sin(math.pi * min(1.0, (1 - t) * 1.6 + 0.25)) if t > 0.4 else 0.92 + 0.08 * t / 0.4
        wf = max(0.04, wf)
        half = Wd / 2 * wf
        depth = H * (0.85 + 0.15 * (1 - t)) * (0.4 + 0.6 * math.sqrt(wf))
        sheer = H * 0.15 * t * t
        ring = []
        for j in range(k + 1):
            a = math.pi * j / k
            ring.append((x, -half * math.cos(a), -depth * math.sin(a) ** 0.7 + sheer))
        rings.append(ring)
    for i in range(n):
        for j in range(k):
            b.poly([rings[i][j], rings[i + 1][j], rings[i + 1][j + 1], rings[i][j + 1]], m if j not in (0, k - 1) else m)
    # deck
    for i in range(n):
        b.poly([rings[i][k], rings[i + 1][k], rings[i + 1][0], rings[i][0]], "M_Deck")
    b.poly([rings[0][j] for j in range(k + 1)][::-1], m)


def boats():
    b = B()
    hull(b, 7.0, 2.4, 1.0)
    b.block(-1.5, 0.6, -0.8, 0.8, 0.1, 1.7, "M_Trim")
    b.block(-1.6, 0.7, -0.9, 0.9, 1.7, 1.8, "M_Roof")
    b.block(0.55, 0.62, -0.6, 0.6, 0.9, 1.5, "M_TowerGlass")
    b.export("boat_fishing")
    reg("boat_fishing", 7.0, 2.4, "boat")
    b = B()
    hull(b, 11.0, 3.4, 1.4, "M_HullWhite")
    b.block(-2.5, 1.0, -1.0, 1.0, 0.15, 1.0, "M_HullWhite")
    b.block(0.95, 1.02, -0.8, 0.8, 0.5, 0.95, "M_TowerGlass")
    b.cyl((1.5, 0, 0.1), 0.08, 0.06, 14.0, "M_Metal", 8)
    b.block(-3.8, 1.5, -0.06, 0.06, 2.0, 2.15, "M_Metal")
    b.block(-3.6, 1.4, -0.22, 0.22, 2.15, 2.5, "M_SailCover")
    b.export("boat_yacht")
    reg("boat_yacht", 11.0, 3.4, "boat")
    b = B()
    hull(b, 3.6, 1.4, 0.5, "M_Hull")
    b.block(-0.2, 0.2, -0.6, 0.6, -0.1, 0.05, "M_Wood")
    b.export("boat_dinghy")
    reg("boat_dinghy", 3.6, 1.4, "boat")


def lighthouse():
    b = B()
    h = 22.0
    n = 6
    for i in range(n):
        z0, z1 = h * i / n, h * (i + 1) / n
        r0, r1 = 2.6 - 1.0 * i / n, 2.6 - 1.0 * (i + 1) / n
        b.cyl((0, 0, z0), r0, r1, z1 - z0, "M_LightRed" if i % 2 else "M_Trim", 16, cap=False)
    b.cyl((0, 0, h), 2.4, 2.4, 0.3, "M_Concrete", 16)
    for k in range(16):
        a = 2 * math.pi * k / 16
        b.block(2.3 * math.cos(a) - 0.03, 2.3 * math.cos(a) + 0.03, 2.3 * math.sin(a) - 0.03, 2.3 * math.sin(a) + 0.03, h + 0.3, h + 1.3, "M_Metal")
    b.cyl((0, 0, h + 0.3), 1.2, 1.2, 2.2, "M_TowerGlass", 12, cap=False)
    b.cyl((0, 0, h + 2.5), 1.4, 0.15, 1.3, "M_LightRed", 12)
    b.opening("x+", 2.6, 0, 0, 1.0, 2.1, "door")
    b.export("lighthouse")
    reg("lighthouse", 6.0, 6.0, "landmark")


def car():
    b = B()
    b.block(-2.0, 2.0, -0.85, 0.85, 0.35, 0.95, "M_Wall")          # body (colour variant)
    b.block(-1.1, 0.7, -0.78, 0.78, 0.95, 1.45, "M_Wall")
    b.block(0.69, 0.72, -0.7, 0.7, 1.0, 1.4, "M_WindowGlass")
    b.block(-1.13, -1.1, -0.7, 0.7, 1.0, 1.4, "M_WindowGlass")
    for s_ in (1, -1):
        b.block(-1.0, 0.6, s_ * 0.79 - 0.01, s_ * 0.79 + 0.01, 1.0, 1.4, "M_WindowGlass")
    for x in (-1.3, 1.3):
        for y in (-0.8, 0.8):
            b.cyl((x, y - 0.1 * (1 if y > 0 else -1), 0.34), 0.34, 0.34, 0.01, "M_Tire", 10)
            b.block(x - 0.32, x + 0.32, y - 0.12, y + 0.12, 0.02, 0.66, "M_Tire")
    b.block(2.0, 2.05, -0.6, 0.6, 0.55, 0.75, "M_Trim")
    b.export("car")
    reg("car", 4.2, 1.9, "prop")


def water_tank():
    b = B()
    for x in (-0.6, 0.6):
        for y in (-0.6, 0.6):
            b.block(x - 0.05, x + 0.05, y - 0.05, y + 0.05, 0, 2.2, "M_Metal")
    b.block(-0.75, 0.75, -0.75, 0.75, 2.2, 2.3, "M_Wood")
    b.cyl((0, 0, 2.3), 0.75, 0.75, 1.5, "M_Tank", 14)
    b.export("water_tank")
    reg("water_tank", 1.6, 1.6, "prop")


def fence_garden():
    b = B()
    for i in range(11):
        y = -5 + i
        b.block(-0.04, 0.04, y - 0.05, y + 0.05, 0, 1.0, "M_Trim")
    for z in (0.3, 0.8):
        b.block(-0.03, 0.03, -5, 5, z, z + 0.08, "M_Trim")
    b.export("fence_garden")
    reg("fence_garden", 0.2, 10.0, "prop")


def person(name, stride):
    """A villager, about 1.7 m: legs, body, arms, head. stride > 0: walking (legs and arms apart along x)."""
    b = B()
    for s_ in (1, -1):
        lx = s_ * stride
        b.block(lx - 0.07, lx + 0.07, s_ * 0.1 - 0.07, s_ * 0.1 + 0.07, 0.0, 0.86, "M_Pants")
        b.block(lx - 0.06 + 0.04, lx + 0.1, s_ * 0.1 - 0.06, s_ * 0.1 + 0.06, 0.0, 0.07, "M_Hair")      # shoes
        ax = -s_ * stride * 0.8
        b.block(ax - 0.05, ax + 0.05, s_ * 0.25 - 0.05, s_ * 0.25 + 0.05, 0.78, 1.42, "M_Skin")         # arm
        b.block(ax - 0.06, ax + 0.06, s_ * 0.25 - 0.06, s_ * 0.25 + 0.06, 1.18, 1.44, "M_Shirt")       # sleeve
    b.block(-0.11, 0.11, -0.2, 0.2, 0.82, 1.46, "M_Shirt")
    b.cyl((0, 0, 1.46), 0.05, 0.05, 0.06, "M_Skin", 6)
    b.cyl((0, 0, 1.52), 0.1, 0.095, 0.2, "M_Skin", 8)
    b.cyl((0, 0, 1.66), 0.105, 0.06, 0.08, "M_Hair", 8)
    b.export(name)
    reg(name, 0.5, 0.6, "life")


def chicken():
    b = B()
    b.block(-0.13, 0.11, -0.08, 0.08, 0.14, 0.32, "M_Feather")
    b.block(0.08, 0.17, -0.05, 0.05, 0.28, 0.42, "M_Feather")
    b.block(0.17, 0.22, -0.015, 0.015, 0.34, 0.37, "M_Fruit")                  # beak
    b.block(0.1, 0.15, -0.01, 0.01, 0.42, 0.46, "M_LightRed")                 # comb
    b.block(-0.2, -0.12, -0.05, 0.05, 0.25, 0.4, "M_Feather")                 # tail
    for y in (-0.04, 0.04):
        b.block(-0.01, 0.01, y - 0.01, y + 0.01, 0.0, 0.15, "M_Fruit")
    b.export("chicken")
    reg("chicken", 0.4, 0.2, "life")


def laundry_line():
    """Two posts, a line, five pieces of washing (colour variants)."""
    b = B()
    for y in (-2.5, 2.5):
        b.block(-0.04, 0.04, y - 0.04, y + 0.04, 0.0, 1.9, "M_Wood")
    b.block(-0.006, 0.006, -2.5, 2.5, 1.84, 1.85, "M_Trim")
    for k, (y0, w, h) in enumerate(((-2.2, 0.6, 0.7), (-1.4, 0.5, 0.5), (-0.7, 0.8, 0.9), (0.4, 0.45, 0.6), (1.2, 0.9, 0.55))):
        b.block(-0.01, 0.01, y0, y0 + w, 1.84 - h, 1.84, "M_Cloth" if k % 2 == 0 else "M_Sign")
    b.export("laundry_line")
    reg("laundry_line", 0.2, 5.2, "prop")


for f in (car, water_tank, fence_garden, chicken, laundry_line):
    f()
person("person_stand", 0.0)
person("person_walk", 0.16)

for f in (house_small, house_stilt, house_two, house_colonial, hut_fisher, church, market, distillery, hotel, school, shop,
          warehouse, gas_station, beach_bar, tower, hangar, terminal, windsock, fuel_truck, papi, runway_light, fence, pier,
          boats, lighthouse):
    f()
house_small("house_cottage", 6.0, 5.0)
reg("house_cottage", 6.2, 7.2, "house")

json.dump(KIT, open(os.path.join(OUT, "kit.json"), "w"), indent=1)
print("BUILDINGS_DONE", len(KIT))
