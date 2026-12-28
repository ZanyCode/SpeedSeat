"""Buildings, airfield, harbour, vehicles of Isla Velocidad (Blender, procedural; the people: build_people.py).

Run:  blender -b -P Tools/build_buildings.py -- [out_dir] [name,name...]
Models: build_houses.py, build_airfield.py, build_props.py, all made with kitmesh.K (one material for everything).
Axes: +X = front, +Y = left, +Z up, metres, origin on the ground in the middle. Writes <out>/kit/mesh/<name>.fbx, the reduced models
to lod1/ and lod2/ beside it, and <out>/kit/mesh/kit.json (footprint, triangles). Content/Python/kit.py imports them to
/Game/Flight/Buildings. The lighthouse (a landmark with its own materials) still goes to <out>/buildings/.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_airfield  # noqa: E402
import build_houses  # noqa: E402
import build_props  # noqa: E402
import kitmesh  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROOT = ARGS[0] if ARGS and ("/" in ARGS[0] or "\\" in ARGS[0]) else os.path.join(HERE, "out")
ONLY = [n for a in ARGS if a != ROOT for n in a.split(",")]
OUT = os.path.join(ROOT, "buildings")
KIT_OUT = os.path.join(ROOT, "kit", "mesh")
os.makedirs(OUT, exist_ok=True)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)

# name: number of models (3 = with two reduced ones, 1 = flat things that need none)
MODELS = {build_houses: "house_small house_small_b house_cottage house_cottage_b house_two_b house_stilt house_two house_block house_colonial annex shed hut_fisher shop church market distillery hotel school warehouse gas_station beach_bar",
          build_airfield: "hangar hangar_small terminal tower fuel_station fuel_truck windsock papi runway_light approach_light flood_mast container cones ground_gear plane_low plane_twin stand_kit hose paving SM_Cessna_Hulls",
          build_props: "boat_fishing trestles drift boat_dinghy boat_yacht pier pier_head scooter car pickup water_tank fence_garden fence_picket wall_garden wall_5 fence fence_yard lamp_post wire bench bin_barrel crate_stack laundry_line chicken kerb tree_ring well domino_table vendor net_heap"}
FLAT = {"paving", "SM_Cessna_Hulls"}
NO_HULLS = {"stand_kit", "hose", "drift", "wire", "kerb", "laundry_line", "chicken", "cones", "paving", "runway_light", "approach_light"}
ONE_HULL = {"fence", "fence_yard", "fence_garden", "fence_picket", "bench", "scooter", "bin_barrel", "crate_stack", "container", "ground_gear"}            # the block around it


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


def main():
    path = os.path.join(KIT_OUT, "kit.json")
    kit = json.load(open(path)) if ONLY and os.path.exists(path) else {}
    for mod, names in MODELS.items():
        for name in names.split():
            if ONLY and name not in ONLY:
                continue
            tris, foot = [], []
            for lod in range(1 if name in FLAT else 3):
                k = kitmesh.K(name, lod)
                k.crooked = 0.030 if name.startswith(("house_", "annex", "shed", "hut_")) else 0.014 if mod is build_houses else 0.0
                getattr(mod, name)(k)
                ob = k.mesh()
                tris.append(kitmesh.triangles(ob))
                if not foot:                              # where the walls meet the ground (the box also holds the eaves)
                    low = [q for q in k.straight if q.z < 0.05]
                    foot = [round(v, 2) for v in (min(q.x for q in low), min(q.y for q in low), max(q.x for q in low), max(q.y for q in low))] if low else []
                if lod == 0:
                    bb = k.straight
                    lo, hi = [min(c[i] for c in bb) for i in range(3)], [max(c[i] for c in bb) for i in range(3)]
                    hulls = [] if name in NO_HULLS else k.solids()
                    if name in ONE_HULL:
                        hulls = [[Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]]
                kitmesh.export(ob, os.path.join(KIT_OUT, *(() if lod == 0 else (f"lod{lod}",)), f"{name}.fbx"), hulls if lod == 0 else ())
                bpy.data.objects.remove(ob, do_unlink=True)
            kit[name] = {"size": [round(hi[0] - lo[0], 2), round(hi[1] - lo[1], 2)], "box": [round(v, 2) for v in (*lo, *hi)], "foot": foot, "tris": tris, "hulls": len(hulls)}
            print("KIT", name, tris, kit[name]["size"], "hulls", len(hulls), flush=True)
    json.dump(kit, open(path, "w"), indent=1)
    if not ONLY or "lighthouse" in ONLY:
        lighthouse()
    print("KIT_DONE", len(kit))


main()
