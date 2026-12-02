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

    def quad(self, vs, uvs, m, smooth=False):
        f = self.bm.faces.new([self.bm.verts.new(v) for v in vs])
        f.material_index = self.s(m)
        f.smooth = smooth          # curved parts (tubes, knobs, glareshield) shaded round instead of in facets (main critic R12)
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

    def rbox(self, c, size, r, m, seg=2, uvscale=1.0):
        """Box with rounded edges (bevel radius r), shaded smooth: seats, pedestal, door upholstery (main critic R19:
        the cockpit read as primitives)."""
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        for v in t.verts:
            v.co = Vector((c[0] + v.co.x * size[0], c[1] + v.co.y * size[1], c[2] + v.co.z * size[2]))
        r_ = min(r, min(size) * 0.45)
        bmesh.ops.bevel(t, geom=list(t.edges) + list(t.verts), offset=r_, segments=seg, affect="EDGES", profile=0.5)
        for f in t.faces:
            vs = [tuple(v.co) for v in f.verts]
            n = f.normal
            # box projection along the dominant normal axis, 1 UV = 1 m * uvscale
            ax = max(range(3), key=lambda i: abs(n[i]))
            uu, vv = [(1, 2), (0, 2), (0, 1)][ax]
            self.quad(vs, [(v[uu] * uvscale, v[vv] * uvscale) for v in vs], m, True)
        t.free()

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

    def export(self, name, clamp_to_skin=False):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=1e-6)
        if clamp_to_skin:
            # keep the cabin inside the fuselage skin: side walls, trims and pillars poked through the curved skin
            # near the roof and the floor and showed outside as dark slabs and loose bars (Cessna close-ups)
            for v in self.bm.verts:
                lim = skin_half_width(v.co.x, v.co.z) - 0.015
                if abs(v.co.y) > lim:
                    v.co.y = math.copysign(max(lim, 0.0), v.co.y)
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


# ---------------------------------------------------------------- helpers ---
# fuselage sections of build_cessna.py: (x, half width, top z, bottom z, superellipse exponent)
FUS = [(2.30, 0.30, 0.18, -0.30, 2.2), (2.22, 0.42, 0.30, -0.42, 2.4), (2.00, 0.48, 0.42, -0.50, 2.6), (1.60, 0.53, 0.55, -0.55, 2.8),
       (1.25, 0.56, 0.62, -0.56, 3.0), (0.90, 0.57, 0.84, -0.57, 3.2), (0.55, 0.57, 1.02, -0.57, 3.4), (0.20, 0.57, 1.06, -0.57, 3.4),
       (-0.60, 0.56, 1.06, -0.56, 3.4), (-1.30, 0.53, 1.04, -0.52, 3.2), (-1.90, 0.45, 0.92, -0.42, 3.0), (-2.60, 0.34, 0.72, -0.26, 2.8)]


def skin_half_width(x, z):
    """Inner half width of the fuselage at x, height z (linear between the sections, superellipse across)."""
    x = min(max(x, FUS[-1][0]), FUS[0][0])
    for a, b in zip(FUS, FUS[1:]):
        if b[0] <= x <= a[0]:
            t = (a[0] - x) / (a[0] - b[0])
            w, top, bot, e = (a[k] + (b[k] - a[k]) * t for k in range(1, 5))
            break
    zc, hz = (top + bot) / 2, (top - bot) / 2
    q = min(abs(z - zc) / hz, 1.0)
    return w * (1 - q ** e) ** (1 / e)
def tube(b, pts, r, m, n=10):
    """Round tube along a polyline (yoke horns, grab handles)."""
    rings = []
    for i, p in enumerate(pts):
        p = Vector(p)
        t = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        rings.append([p + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * r for k in range(n)])
    for i in range(len(pts) - 1):
        for k in range(n):
            b.quad([rings[i][k], rings[i][(k + 1) % n], rings[i + 1][(k + 1) % n], rings[i + 1][k]], [(0, 0), (1, 0), (1, 1), (0, 1)], m, True)
    for end, rr in ((0, rings[0][::-1]), (1, rings[-1])):
        f = b.bm.faces.new([b.bm.verts.new(v) for v in rr])
        f.material_index = b.s(m)


def cyl_x(b, c, r, depth, m, n=16):
    """Cylinder along X (knobs, trim wheel seen from the side use cyl_y)."""
    cx, cy, cz = c
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p = lambda a, x: (x, cy + r * math.cos(a), cz + r * math.sin(a))
        b.quad([p(a0, cx), p(a1, cx), p(a1, cx - depth), p(a0, cx - depth)], [(0, 0), (1, 0), (1, 1), (0, 1)], m, True)
    f = b.bm.faces.new([b.bm.verts.new((cx - depth, cy + r * math.cos(2 * math.pi * k / n), cz + r * math.sin(2 * math.pi * k / n))) for k in range(n)])
    f.material_index = b.s(m)


def cyl_y(b, c, r, width, m, n=16):
    cx, cy, cz = c
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p = lambda a, y: (cx + r * math.cos(a), y, cz + r * math.sin(a))
        b.quad([p(a0, cy - width / 2), p(a1, cy - width / 2), p(a1, cy + width / 2), p(a0, cy + width / 2)], [(0, 0), (1, 0), (1, 1), (0, 1)], m, True)
    for yy in (cy - width / 2, cy + width / 2):
        f = b.bm.faces.new([b.bm.verts.new((cx + r * math.cos(2 * math.pi * k / n), yy, cz + r * math.sin(2 * math.pi * k / n))) for k in range(n)])
        f.material_index = b.s(m)


# ---------------------------------------------------------------- interior ---
b = B()
y0, y1 = W / 2, -W / 2
# panel face (textured), with a 2 cm deep frame around it
b.quad([(PX, y0, Z0), (PX, y1, Z0), (PX, y1, Z1), (PX, y0, Z1)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_PanelFace")  # Blender V up; FBX import flips
# 3 mm behind the face: its front was at exactly PX too, so labels, lamps and the radio stack flickered or vanished
# (z-fighting, backlog 49)
b.box((PX + 0.123, 0, (Z0 + Z1) / 2), (0.24, W + 0.04, Z1 - Z0 + 0.04), "M_Panel")
for zz in (Z0 - 0.01, Z1 + 0.01):
    b.box((PX - 0.012, 0, zz), (0.025, W + 0.04, 0.02), "M_PanelTrim")
for yy in (y0 + 0.01, y1 - 0.01):
    b.box((PX - 0.012, yy, (Z0 + Z1) / 2), (0.025, 0.02, Z1 - Z0 + 0.04), "M_PanelTrim")
# glareshield: padded hump over the whole panel, rounded towards the pilot, rising to the windshield
prof = []
for k in range(17):
    a = math.pi * 0.5 * k / 16
    prof.append((PX - 0.07 + 0.07 * (1 - math.cos(a)) - 0.0, Z1 + 0.012 + 0.07 * math.sin(a)))
prof += [(PX + 0.10, Z1 + 0.085), (PX + 0.30, Z1 + 0.12), (PX + 0.38, Z1 + 0.13)]
prof = [(PX - 0.07, Z1 - 0.01)] + prof
NY = 16
for i in range(len(prof) - 1):
    (xa, za), (xb, zb) = prof[i], prof[i + 1]
    for j in range(NY):
        ya, yb = y0 - W * j / NY, y0 - W * (j + 1) / NY
        bulge = lambda yv: 0.012 * math.cos(math.pi * yv / W)   # slightly higher in the middle
        b.quad([(xa, ya, za + bulge(ya)), (xa, yb, za + bulge(yb)), (xb, yb, zb + bulge(yb)), (xb, ya, zb + bulge(ya))], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_Glareshield", True)
# whiskey compass on a short post, centre of the glareshield
b.box((PX - 0.04, 0.0, Z1 + 0.105), (0.02, 0.02, 0.05), "M_Panel")
b.box((PX - 0.06, 0.0, Z1 + 0.15), (0.07, 0.075, 0.06), "M_Panel")
b.quad([(PX - 0.096, 0.03, Z1 + 0.13), (PX - 0.096, -0.03, Z1 + 0.13), (PX - 0.096, -0.03, Z1 + 0.17), (PX - 0.096, 0.03, Z1 + 0.17)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_CompassFace")
# lower panel, centre pedestal with throttle quadrant, trim wheel, fuel selector
b.rbox((PX - 0.02, 0.0, -0.06), (0.16, 0.26, 0.12), 0.02, "M_Panel")
b.rbox((PX - 0.08, 0.0, -0.30), (0.34, 0.2, 0.36), 0.03, "M_Panel")
cyl_y(b, (PX - 0.16, 0.0, -0.2), 0.11, 0.02, "M_TrimWheel", 20)            # elevator trim wheel
for kk in range(12):
    a = 2 * math.pi * kk / 12
    b.box((PX - 0.16 + 0.112 * math.cos(a), 0.0, -0.2 + 0.112 * math.sin(a)), (0.01, 0.024, 0.01), "M_Knob")
b.rbox((PX - 0.19, 0.0, -0.46), (0.12, 0.16, 0.02), 0.006, "M_PanelTrim")  # fuel selector plate
b.rbox((PX - 0.19, 0.0, -0.44), (0.09, 0.022, 0.025), 0.009, "M_KnobRed")
# throttle (black), mixture (red) plungers, carb heat
for (yy, mk, ln) in ((0.03, "M_Knob", 0.12), (-0.05, "M_KnobRed", 0.09), (0.11, "M_Knob", 0.07)):
    cyl_x(b, (PX - 0.005, yy, 0.03), 0.006, ln, "M_Metal", 8)
    cyl_x(b, (PX - 0.005 - ln, yy, 0.03), 0.018, 0.022, mk, 14)
# rudder pedals (two pairs) on the floor
for py in (0.37, 0.19, -0.19, -0.37):
    tube(b, [(PX + 0.02, py, -0.12), (PX - 0.04, py, -0.22), (PX - 0.10, py, -0.30)], 0.012, "M_Metal", 8)   # pedal arm
    for k in range(6):                                                                                    # tread plate, tilted back
        z_ = -0.27 - k * 0.03
        b.rbox((PX - 0.11 - k * 0.012, py, z_), (0.018, 0.10, 0.026), 0.006, "M_Pedal")
    b.rbox((PX - 0.09, py, -0.245), (0.03, 0.10, 0.04), 0.01, "M_Metal")                                   # toe brake
# firewall / footwell behind the pedals (otherwise the ground shows through under the panel)
b.box((PX + 0.16, 0.0, -0.25), (0.04, 1.1, 0.52), "M_Carpet", 2.0)
b.box((PX + 0.05, 0.0, -0.02), (0.22, 1.1, 0.04), "M_Panel")
# floor, carpet
b.box((-0.3, 0, -0.50), (2.8, 1.08, 0.04), "M_Carpet", 4.0)   # reaches the firewall
for side in (1, -1):
    y = side * 0.55
    sgn = 1 if side < 0 else -1
    # lower wall / door panel below the windows
    b.quad([(1.2, y, -0.52), (-1.8, y, -0.52), (-1.8, y, 0.42), (1.2, y, 0.42)][::sgn], [(0, 0), (2, 0), (2, 1), (0, 1)], "M_Liner")
    b.box((1.1, y * 0.99, -0.05), (0.2, 0.02, 0.95), "M_Liner")   # footwell side wall up to the panel
    # door upholstery panel: inset panel, armrest with grab handle, door handle, map pocket
    b.rbox((0.05, y * 0.982, 0.05), (1.04, 0.03, 0.64), 0.012, "M_DoorPanel")
    for k in range(5):                                   # pleated upholstery strips
        b.rbox((-0.33 + k * 0.19, y * 0.962, 0.12), (0.16, 0.014, 0.36), 0.006, "M_Seat")
    b.rbox((0.12, y * 0.955, -0.17), (0.6, 0.05, 0.16), 0.02, "M_DoorPanel")      # map pocket
    cyl_y(b, (0.40, y * 0.95, 0.26), 0.028, 0.03, "M_Metal", 14)                   # window crank base
    tube(b, [(0.40, y * 0.935, 0.26), (0.46, y * 0.93, 0.29), (0.48, y * 0.925, 0.31)], 0.007, "M_Metal", 8)
    tube(b, [(0.13, y * 0.945, 0.07), (0.1, y * 0.94, 0.085), (-0.38, y * 0.94, 0.085), (-0.42, y * 0.945, 0.07)], 0.032, "M_Seat", 14)
    tube(b, [(0.15, y * 0.95, 0.20), (0.1, y * 0.93, 0.26), (-0.1, y * 0.93, 0.26), (-0.15, y * 0.95, 0.20)], 0.012, "M_Knob")
    tube(b, [(0.36, y * 0.95, 0.18), (0.40, y * 0.935, 0.185), (0.46, y * 0.935, 0.185)], 0.009, "M_Metal", 8)   # door handle
    # window frame trim around the side window (x -1.85..0.55, z 0.42..0.98)
    b.box((-0.65, y * 0.975, 0.43), (2.4, 0.03, 0.03), "M_PanelTrim")
    # door posts as slim round tubes along the skin (graphics Cessna close-up: the boxes, squeezed into the curved
    # skin, became two thick black diagonal bars across the windshield)
    tube(b, [(0.60, side * (skin_half_width(0.60, 0.45) - 0.03), 0.45), (0.58, side * (skin_half_width(0.58, 0.75) - 0.03), 0.75),
             (0.55, side * (skin_half_width(0.55, 0.97) - 0.03), 0.97)], 0.018, "M_Pillar", 8)
    tube(b, [(-0.55, side * (skin_half_width(-0.55, 0.45) - 0.03), 0.45), (-0.55, side * (skin_half_width(-0.55, 0.97) - 0.03), 0.97)],
         0.022, "M_Pillar", 8)
# roof liner, rear bulkhead, centre windshield post
b.quad([(0.52, 0.52, 1.03), (0.52, -0.52, 1.03), (-1.8, -0.52, 1.03), (-1.8, 0.52, 1.03)], [(0, 0), (1, 0), (1, 2), (0, 2)], "M_Liner")
tube(b, [(1.17, 0.0, 0.66), (0.86, 0.0, 0.86), (0.55, 0.0, 1.00)], 0.012, "M_Pillar", 8)    # thin centre windshield post
b.quad([(-1.8, 0.56, -0.48), (-1.8, -0.56, -0.48), (-1.8, -0.56, 1.03), (-1.8, 0.56, 1.03)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_Liner")
# wing carry-through with overhead console: air vents, dome light, speaker
b.box((0.35, 0, 1.0), (0.3, 1.1, 0.07), "M_Liner")
b.box((0.2, 0, 0.955), (0.45, 0.16, 0.04), "M_Panel")
for vy in (0.4, -0.4):
    cyl_x(b, (0.5, vy, 0.96), 0.03, 0.04, "M_Metal", 12)
b.box((0.05, 0.0, 0.93), (0.08, 0.08, 0.01), "M_DomeLight")
# seats: cushions with side bolsters, backrests, headrests
for sy in (0.27, -0.27):
    for sx in (-0.2, -1.1):
        b.rbox((sx, sy, -0.26), (0.5, 0.42, 0.12), 0.04, "M_Seat")
        for bs in (1, -1):
            b.rbox((sx, sy + bs * 0.19, -0.19), (0.48, 0.05, 0.06), 0.02, "M_SeatEdge")
        b.rbox((sx - 0.29, sy, 0.12), (0.11, 0.42, 0.65), 0.04, "M_Seat")
        for bs in (1, -1):
            b.rbox((sx - 0.26, sy + bs * 0.19, 0.12), (0.06, 0.05, 0.6), 0.02, "M_SeatEdge")
        b.rbox((sx - 0.31, sy, 0.55), (0.09, 0.24, 0.16), 0.035, "M_Seat")
        b.box((sx - 0.31, sy, 0.43), (0.03, 0.03, 0.08), "M_Metal")
b.export("SM_Cessna_Interior", clamp_to_skin=True)

# ---------------------------------------------------------------- yoke ---
y = B()
# pivot at the panel, column runs aft; the whole part moves fore/aft and rotates about X
cyl_x(y, (0.0, 0.0, 0.0), 0.014, 0.21, "M_Metal", 12)
cyl_x(y, (-0.205, 0.0, 0.0), 0.034, 0.04, "M_Yoke", 20)                   # round hub with the logo plate
cyl_x(y, (-0.243, 0.0, 0.0), 0.024, 0.004, "M_PanelTrim", 20)
for side in (1, -1):
    # ram-horn grip: a smooth curve out sideways, then up and slightly back
    horn = []
    for k in range(13):
        t = k / 12
        a = t * math.pi * 0.62
        horn.append((-0.225 - 0.02 * t, side * (0.02 + 0.14 * math.sin(a)), -0.012 + 0.11 * (1 - math.cos(a)) ** 1.3))
    tube(y, horn, 0.012, "M_Yoke", 12)
    tube(y, horn[7:], 0.0165, "M_Grip", 12)                                    # rubber grip on the upper horn
    cyl_y(y, (-0.234, side * 0.075, 0.012), 0.006, 0.012, "M_KnobRed", 10)   # PTT switch
y.export("SM_Cessna_Yoke")

# ---------------------------------------------------------------- gauge parts (unit size) ---
n = B()
n.quad([(0, 0.03, -0.15), (0, -0.03, -0.15), (0, -0.012, 0.88), (0, 0.012, 0.88)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_Needle")
n.export("SM_Gauge_Needle")
d = B()
d.disc((0, 0, 0), 1.0, "M_GaugeDisc", 48)
d.export("SM_Gauge_Disc")
r = B()
# bezel: flat ring on the panel plus a short black tube towards the pilot (instruments sit recessed)
r.disc((0, 0, 0), 1.18, "M_PanelTrim", 48, ring_inner=1.0)
for k in range(48):
    a0, a1 = 2 * math.pi * k / 48, 2 * math.pi * (k + 1) / 48
    q = lambda a, x, rr: (x, -math.cos(a) * rr, math.sin(a) * rr)
    r.quad([q(a0, 0.0, 1.0), q(a1, 0.0, 1.0), q(a1, -0.32, 1.0), q(a0, -0.32, 1.0)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_Panel")
    r.quad([q(a0, -0.32, 1.0), q(a1, -0.32, 1.0), q(a1, -0.32, 1.12), q(a0, -0.32, 1.12)], [(0, 0), (1, 0), (1, 1), (0, 1)], "M_PanelTrim")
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
