"""Cessna 172 cockpit: interior shell, instrument panel, glareshield, seats, yoke and gauge parts.

Run:  blender -b -P Tools/build_cockpit.py -- <out_dir>
Uses cockpit_layout.json from make_panel.py. Blender axes like build_cessna.py (+X forward, +Y left,
+Z up, metres, origin = CG). Exports FBX parts and writes Source/SpeedSeatFlight/CockpitLayout.h
(gauge centres in Unreal centimetres) for the game.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(HERE, "out", "cessna")
L = json.load(open(os.path.join(HERE, "out", "cessna", "cockpit_layout.json")))
PX, W, Z0, Z1 = L["panel_x"], L["width"], L["z0"], L["z1"]

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


def mat(name):
    return bpy.data.materials.get(name) or bpy.data.materials.new(name)


class B:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.slots = []

    def s(self, n):
        if n not in self.slots:
            self.slots.append(n)
        return self.slots.index(n)

    def quad(self, vs, uvs, m):
        f = self.bm.faces.new([self.bm.verts.new(v) for v in vs])
        f.material_index = self.s(m)
        for l, uv in zip(f.loops, uvs):
            l[self.uv].uv = uv
        return f

    def box(self, c, size, m, uvscale=1.0):
        cx, cy, cz = c
        sx, sy, sz = (v / 2 for v in size)
        P = [(cx + dx * sx, cy + dy * sy, cz + dz * sz) for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)]
        faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        for f in faces:
            self.quad([P[i] for i in f], [(0, 0), (uvscale, 0), (uvscale, uvscale), (0, uvscale)], m)

    def disc(self, c, r, m, seg=48, normal_x=-1, ring_inner=None):
        """Disc / ring in the Y-Z plane facing -X (aft). UV maps the unit square."""
        cx, cy, cz = c
        if ring_inner is None:
            centre = self.bm.verts.new((cx, cy, cz))
        pts = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            pts.append((math.cos(a), math.sin(a)))
        for k in range(seg):
            a0, a1 = pts[k], pts[(k + 1) % seg]
            if ring_inner is None:
                vs = [(cx, cy - a0[0] * r, cz + a0[1] * r), (cx, cy - a1[0] * r, cz + a1[1] * r)]
                f = self.bm.faces.new([centre, self.bm.verts.new(vs[0]), self.bm.verts.new(vs[1])])
                uvs = [(0.5, 0.5), (0.5 + a0[0] * 0.5, 0.5 - a0[1] * 0.5), (0.5 + a1[0] * 0.5, 0.5 - a1[1] * 0.5)]
            else:
                ri = ring_inner
                vs = [(cx, cy - a0[0] * ri, cz + a0[1] * ri), (cx, cy - a0[0] * r, cz + a0[1] * r),
                      (cx, cy - a1[0] * r, cz + a1[1] * r), (cx, cy - a1[0] * ri, cz + a1[1] * ri)]
                f = self.bm.faces.new([self.bm.verts.new(v) for v in vs])
                uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
            f.material_index = self.s(m)
            for l, uv in zip(f.loops, uvs):
                l[self.uv].uv = uv

    def export(self, name):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-6)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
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


# ---------------------------------------------------------------- interior ---
b = B()
# panel face (textured), slightly concave look via two angled halves is overkill: flat face
y0, y1 = W / 2, -W / 2
b.quad([(PX, y0, Z0), (PX, y1, Z0), (PX, y1, Z1), (PX, y0, Z1)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_PanelFace")  # Blender V up; FBX import flips
# panel body behind the face
b.box((PX + 0.12, 0, (Z0 + Z1) / 2), (0.24, W, Z1 - Z0), "M_Panel")
# glareshield: rounded lip over the panel
for k in range(6):
    a0, a1 = math.pi * k / 12, math.pi * (k + 1) / 12
    r = 0.06
    za0, xa0 = Z1 + r * math.sin(a0), PX - 0.04 + r * math.cos(a0)
    za1, xa1 = Z1 + r * math.sin(a1), PX - 0.04 + r * math.cos(a1)
    b.quad([(xa0 - 0.06, y0, za0), (xa0 - 0.06, y1, za0), (xa1 - 0.06, y1, za1), (xa1 - 0.06, y0, za1)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_Panel")
b.quad([(PX - 0.1, y0, Z1 + 0.06), (PX - 0.1, y1, Z1 + 0.06), (PX + 0.3, y1, Z1 + 0.06), (PX + 0.3, y0, Z1 + 0.06)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_Panel")
# lower panel / pedestal
b.box((PX - 0.05, 0.0, -0.18), (0.25, 0.22, 0.32), "M_Panel")
# floor, side walls, roof liner, rear bulkhead (inside of the cabin)
b.box((-0.4, 0, -0.50), (2.6, 1.08, 0.04), "M_Carpet", 4.0)
for side in (1, -1):
    y = side * 0.55
    # lower wall below the windows
    b.quad([(1.0, y, -0.48), (-1.8, y, -0.48), (-1.8, y, 0.42), (1.0, y, 0.42)][:: (1 if side < 0 else -1)], [(0, 0), (2, 0), (2, 1), (0, 1)], "M_Liner")
    # door frame posts
    b.box((0.62, y * 0.98, 0.72), (0.06, 0.04, 0.62), "M_Liner")
    b.box((-0.55, y * 0.98, 0.72), (0.06, 0.04, 0.62), "M_Liner")
    # armrest
    b.box((-0.2, y * 0.93, 0.05), (0.7, 0.06, 0.06), "M_Seat")
b.quad([(1.0, 0.56, 1.03), (1.0, -0.56, 1.03), (-1.8, -0.56, 1.03), (-1.8, 0.56, 1.03)], [(0, 0), (1, 0), (1, 2), (0, 2)], "M_Liner")
b.quad([(-1.8, 0.56, -0.48), (-1.8, -0.56, -0.48), (-1.8, -0.56, 1.03), (-1.8, 0.56, 1.03)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_Liner")
# wing root / spar carry-through over the heads
b.box((0.35, 0, 1.0), (0.3, 1.1, 0.07), "M_Liner")
# seats
for sy in (0.27, -0.27):
    for sx in (-0.2, -1.1):
        b.box((sx, sy, -0.26), (0.5, 0.44, 0.14), "M_Seat")
        b.box((sx - 0.29, sy, 0.12), (0.12, 0.44, 0.65), "M_Seat")
        b.box((sx - 0.31, sy, 0.53), (0.1, 0.26, 0.16), "M_Seat")
# throttle and mixture knobs
b.box((PX - 0.14, 0.02, 0.06), (0.1, 0.012, 0.012), "M_Metal")
b.box((PX - 0.19, 0.02, 0.06), (0.03, 0.035, 0.035), "M_Knob")
b.box((PX - 0.12, -0.03, 0.06), (0.08, 0.012, 0.012), "M_Metal")
b.box((PX - 0.16, -0.03, 0.06), (0.03, 0.03, 0.03), "M_KnobRed")
# compass on the glareshield
b.box((PX - 0.05, 0.0, Z1 + 0.11), (0.06, 0.07, 0.06), "M_Panel")
b.export("SM_Cessna_Interior")

# ---------------------------------------------------------------- yoke ---
y = B()
# pivot at the panel, column runs aft; the whole part moves fore/aft and rotates about X
y.box((-0.11, 0, 0), (0.22, 0.022, 0.022), "M_Metal")
y.box((-0.225, 0, 0), (0.025, 0.05, 0.07), "M_Panel")
for side in (1, -1):
    y.box((-0.23, side * 0.085, 0.0), (0.022, 0.12, 0.022), "M_Panel")
    y.box((-0.23, side * 0.15, 0.04), (0.026, 0.026, 0.09), "M_Panel")
y.export("SM_Cessna_Yoke")

# ---------------------------------------------------------------- gauge parts (unit size) ---
n = B()
n.quad([(0, 0.03, -0.15), (0, -0.03, -0.15), (0, -0.012, 0.88), (0, 0.012, 0.88)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_Needle")
n.export("SM_Gauge_Needle")
d = B()
d.disc((0, 0, 0), 1.0, "M_GaugeDisc", 48)
d.export("SM_Gauge_Disc")
r = B()
r.disc((0, 0, 0), 1.3, "M_Panel", 48, ring_inner=0.92)
r.export("SM_Gauge_Bezel")

# ---------------------------------------------------------------- layout header for the game ---
src = os.path.normpath(os.path.join(HERE, "..", "Source", "SpeedSeatFlight", "CockpitLayout.h"))
lines = ["// Generated by Tools/build_cockpit.py from cockpit_layout.json - do not edit.", "#pragma once", "",
         "struct FCockpitGauge { const TCHAR* Name; float X, Y, Z, R; float Min, Max, A0, A1; int32 Kind; };",
         "// Kind: 0 = needle dial, 1 = attitude indicator, 2 = heading card",
         f"static constexpr float CockpitPanelX = {PX * 100:.2f}f;",
         f"static constexpr float CockpitYokeY = {-0.28 * 100:.2f}f, CockpitYokeYRight = {0.28 * 100:.2f}f, CockpitYokeZ = {0.07 * 100:.2f}f;",
         "static const FCockpitGauge CockpitGauges[] = {"]
for g in L["gauges"]:
    sc = L["scales"].get(g["name"], {"min": 0, "max": 1, "a0": 0, "a1": 0})
    kind = {"dial": 0, "ai": 1, "card": 2}[g["kind"]]
    lines.append(f'\t{{ TEXT("{g["name"]}"), {(PX - 0.004) * 100:.2f}f, {-g["y"] * 100:.2f}f, {g["z"] * 100:.2f}f, {g["r"] * 100:.2f}f, '
                 f'{float(sc["min"]):.1f}f, {float(sc["max"]):.1f}f, {float(sc["a0"]):.1f}f, {float(sc["a1"]):.1f}f, {kind} }},')
lines.append("};")
open(src, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
print("COCKPIT_DONE")
