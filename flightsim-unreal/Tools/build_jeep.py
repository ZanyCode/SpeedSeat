"""Builds the jeep and the props of its course in Blender and exports one FBX per part (like build_eurofighter.py).

Run:  python Tools/make_jeep_textures.py
      blender -b -P Tools/build_jeep.py [-- --render]

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on import). Origin = centre of gravity, 0.68 m above the
ground (FJeepModel::RestHeight). Own design, no brand marks. Positions used by UJeepRig are printed at the end.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

RENDER = "--render" in sys.argv
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "jeep")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

MATS = {}


def mat(name, color, rough=0.5, metal=0.0, alpha=1.0, emit=0.0, image=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if image:
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(OUT, image))
        m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
    MATS[name] = m


mat("M_JeepPaint", (0.62, 0.22, 0.03), 0.35)
mat("M_JeepBlack", (0.02, 0.02, 0.021), 0.7)
mat("M_JeepSteel", (0.45, 0.45, 0.44), 0.4, 1.0)
mat("M_JeepRubber", (0.022, 0.022, 0.022), 0.9)
mat("M_JeepSeat", (0.10, 0.075, 0.05), 0.8)
mat("M_JeepGlass", (0.05, 0.06, 0.06), 0.04, 0.0, 0.15)
mat("M_JeepHead", (1.0, 0.95, 0.85), 0.2, emit=1.0)
mat("M_JeepTail", (0.9, 0.03, 0.02), 0.3, emit=0.4)
mat("M_JeepAmber", (0.95, 0.35, 0.02), 0.3)
mat("M_JeepShirt", (0.10, 0.22, 0.38), 0.9)
mat("M_JeepTrousers", (0.16, 0.13, 0.09), 0.9)
mat("M_JeepSkin", (0.50, 0.30, 0.20), 0.6)
mat("M_JeepHat", (0.55, 0.47, 0.32), 0.9)
mat("M_JeepNeedle", (0.95, 0.25, 0.04), 0.4, emit=0.3)
mat("M_JeepWood", (0.30, 0.20, 0.11), 0.85)
mat("M_JeepTyreWhite", (0.75, 0.74, 0.70), 0.7)
mat("M_JeepDials", (1, 1, 1), 0.5, image="T_Jeep_Dials.png")
mat("M_JeepSigns", (1, 1, 1), 0.6, image="T_Jeep_Signs.png")


class Part:
    """Collects simple shapes of one exported mesh; every shape is its own object until join()."""

    def __init__(self, name):
        self.name, self.obs = name, []

    def add(self, bm, material, sharp=35, bevel=0.0, seg=2):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        me.materials.append(MATS[material])
        if not me.uv_layers:
            me.uv_layers.new()
        if bevel:
            b = ob.modifiers.new("b", "BEVEL")
            b.width, b.segments, b.limit_method, b.angle_limit = bevel, seg, "ANGLE", math.radians(30)
            b.harden_normals = False
        bpy.context.view_layer.objects.active = ob
        for x in bpy.context.selected_objects:
            x.select_set(False)
        ob.select_set(True)
        for md in list(ob.modifiers):
            bpy.ops.object.modifier_apply(modifier=md.name)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(sharp))
        self.obs.append(ob)
        return ob

    def box(self, x0, x1, y0, y1, z0, z1, material, bevel=0.012, mirror=False, m=None):
        for s in ((1, -1) if mirror else (1,)):
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1)
            for v in bm.verts:
                v.co = Vector((x0 if v.co.x < 0 else x1, s * (y0 if v.co.y < 0 else y1), z0 if v.co.z < 0 else z1))
                if m:
                    v.co = m @ v.co
            self.add(bm, material, bevel=bevel)

    def hull(self, pts, material, bevel=0.012, mirror=False):
        """Eight corners: the lower four and the upper four, both in the same order."""
        for s in ((1, -1) if mirror else (1,)):
            bm = bmesh.new()
            v = [bm.verts.new((p[0], s * p[1], p[2])) for p in pts]
            n = len(pts) // 2
            bm.faces.new(v[:n])
            bm.faces.new(v[n:])
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((v[i], v[j], v[n + j], v[n + i]))
            self.add(bm, material, bevel=bevel)

    def tube(self, pts, r, material, sides=12, mirror=False):
        for s in ((1, -1) if mirror else (1,)):
            bm = bmesh.new()
            P = [Vector((p[0], s * p[1], p[2])) for p in pts]
            rings, up = [], None
            for i, p in enumerate(P):
                t = ((P[min(i + 1, len(P) - 1)] - p).normalized() + (p - P[max(i - 1, 0)]).normalized()).normalized()
                a = (up - t * up.dot(t)).normalized() if up else t.orthogonal().normalized()
                up = a
                b = t.cross(a)
                rings.append([bm.verts.new(p + (a * math.cos(2 * math.pi * k / sides) + b * math.sin(2 * math.pi * k / sides)) * r) for k in range(sides)])
            for A, B in zip(rings, rings[1:]):
                for k in range(sides):
                    bm.faces.new((A[k], A[(k + 1) % sides], B[(k + 1) % sides], B[k]))
            bm.faces.new(rings[0])
            bm.faces.new(rings[-1])
            self.add(bm, material, sharp=50)

    def lathe(self, prof, material, m=Matrix(), sides=48, sharp=35, mirror=False):
        """Profile (radius, along) turned around the local Y axis, then moved by m."""
        for s in ((1, -1) if mirror else (1,)):
            bm = bmesh.new()
            rings = []
            for r, y in prof:
                if r < 1e-4:
                    rings.append([bm.verts.new(m @ Vector((0, y, 0)))])
                else:
                    rings.append([bm.verts.new(m @ Vector((r * math.cos(2 * math.pi * k / sides), y, r * math.sin(2 * math.pi * k / sides)))) for k in range(sides)])
            for A, B in zip(rings, rings[1:]):
                for k in range(sides):
                    j = (k + 1) % sides
                    f = [A[k % len(A)], A[j % len(A)], B[j % len(B)], B[k % len(B)]]
                    f = list(dict.fromkeys(f))
                    if len(f) > 2:
                        bm.faces.new(f)
            if s < 0:
                for v in bm.verts:
                    v.co.y *= -1
            self.add(bm, material, sharp=sharp)

    def ball(self, c, r, material, scale=(1, 1, 1), mirror=False):
        for s in ((1, -1) if mirror else (1,)):
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=1)
            for v in bm.verts:
                v.co = Vector((c[0] + v.co.x * r * scale[0], s * c[1] + v.co.y * r * scale[1], c[2] + v.co.z * r * scale[2]))
            self.add(bm, material, sharp=80)

    def quad(self, corners, uv, material):
        """Corners: lower left, lower right, upper right, upper left as seen from the front; uv = (u0, v0, u1, v1), v up."""
        bm = bmesh.new()
        f = bm.faces.new([bm.verts.new(c) for c in corners])
        lay = bm.loops.layers.uv.verify()
        u0, v0, u1, v1 = uv
        for l, t in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            l[lay].uv = t
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        me.materials.append(MATS[material])
        self.obs.append(ob)

    def finish(self, at=(0, 0, 0)):
        for x in bpy.context.selected_objects:
            x.select_set(False)
        for ob in self.obs:
            ob.data.uv_layers[0].name = "UVMap"
            ob.select_set(True)
        bpy.context.view_layer.objects.active = self.obs[0]
        bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        ob.name = "SM_Jeep_" + self.name
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + ".fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                                 bake_space_transform=True, mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, apply_unit_scale=True)
        print("PART", ob.name, "tris", sum(len(p.vertices) - 2 for p in ob.data.polygons), "at", at)
        ob.location = at
        return ob


R = 0.38                       # wheel
AX, TY, HUB = 1.22, 0.78, -0.30
GROUND = -0.68

# ------------------------------------------------------------------ body ---
b = Part("Body")
W = 0.64                       # half width of the tub
b.box(-1.70, 1.66, 0.30, 0.40, -0.24, -0.13, "M_JeepBlack", mirror=True)                       # frame rails
for x in (-1.4, -0.5, 0.35, 1.45):
    b.box(x - 0.05, x + 0.05, -0.32, 0.32, -0.23, -0.14, "M_JeepBlack")
b.box(-0.30, 0.55, -0.22, 0.22, -0.30, -0.10, "M_JeepBlack", 0.03)                             # gearbox
b.box(-1.66, 0.62, -W, W, -0.13, -0.09, "M_JeepBlack")                                         # floor
# side walls: high behind the seats, low at the doors
prof = [(-1.68, -0.13), (0.60, -0.13), (0.60, 0.50), (0.46, 0.50), (0.38, 0.16), (0.28, 0.07), (-0.28, 0.07), (-0.40, 0.16), (-0.48, 0.44), (-1.68, 0.44)]
for s in (1, -1):
    bm = bmesh.new()
    lo = [bm.verts.new((x, s * W, z)) for x, z in prof]
    hi = [bm.verts.new((x, s * (W - 0.045), z)) for x, z in prof]
    bm.faces.new(lo)
    bm.faces.new(hi)
    for i in range(len(prof)):
        j = (i + 1) % len(prof)
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    b.add(bm, "M_JeepPaint", bevel=0.01)
b.box(-1.70, -1.655, -W, W, -0.13, 0.44, "M_JeepPaint")                                        # tail gate
b.box(-1.66, -0.50, 0.42, W - 0.03, -0.10, 0.20, "M_JeepBlack", mirror=True)                   # inner wheel houses
# bonnet with a raised middle, grille with horizontal bars
b.hull([(0.58, -0.62, -0.05), (0.58, 0.62, -0.05), (1.60, 0.50, -0.02), (1.60, -0.50, -0.02), (0.58, -0.62, 0.49), (0.58, 0.62, 0.49), (1.60, 0.50, 0.42), (1.60, -0.50, 0.42)], "M_JeepPaint", 0.035)
b.hull([(0.70, -0.30, 0.47), (0.70, 0.30, 0.47), (1.50, 0.24, 0.42), (1.50, -0.24, 0.42), (0.74, -0.27, 0.515), (0.74, 0.27, 0.515), (1.46, 0.21, 0.465), (1.46, -0.21, 0.465)], "M_JeepPaint", 0.012)
b.box(1.585, 1.63, -0.50, 0.50, 0.00, 0.40, "M_JeepBlack", 0.02)
for i in range(4):
    b.box(1.62, 1.65, -0.27, 0.27, 0.06 + 0.08 * i, 0.10 + 0.08 * i, "M_JeepPaint", 0.008)
rx = Matrix.Rotation(math.radians(-90), 4, "Z")      # lathe axis Y -> +X
b.lathe([(0.0, 0.0), (0.115, 0.0), (0.12, 0.045), (0.105, 0.055), (0.10, 0.03)], "M_JeepSteel", Matrix.Translation((1.61, 0.385, 0.24)) @ rx, 32, mirror=True)
b.box(1.60, 1.66, 0.42, 0.50, 0.05, 0.10, "M_JeepAmber", 0.008, mirror=True)
# wings over the wheels
for x0, x1 in ((0.66, 1.76), (-1.76, -0.68)):
    c = AX if x0 > 0 else -AX
    bm = bmesh.new()
    path = [(c - 0.56, -0.02), (c - 0.44, 0.24), (c - 0.30, 0.325), (c + 0.30, 0.325), (c + 0.44, 0.24), (c + 0.56, 0.02 if x0 > 0 else -0.02)]
    for s in (1, -1):
        bm = bmesh.new()
        A = [[bm.verts.new((x, s * y, z + dz)) for y, dz in ((0.60, 0), (0.93, -0.012), (0.93, 0.025), (0.60, 0.035))] for x, z in path]
        for P, Q in zip(A, A[1:]):
            for k in range(4):
                bm.faces.new((P[k], P[(k + 1) % 4], Q[(k + 1) % 4], Q[k]))
        bm.faces.new(A[0])
        bm.faces.new(A[-1])
        b.add(bm, "M_JeepBlack", bevel=0.008)
b.box(-0.62, 0.62, 0.62, 0.80, -0.20, -0.16, "M_JeepBlack", 0.015, mirror=True)               # side steps
# bumpers, winch, hooks
b.box(1.68, 1.80, -0.78, 0.78, -0.12, 0.02, "M_JeepBlack", 0.025)
b.box(1.60, 1.72, 0.28, 0.40, -0.16, 0.02, "M_JeepBlack", mirror=True)
b.lathe([(0, -0.16), (0.05, -0.16), (0.05, 0.16), (0, 0.16)], "M_JeepSteel", Matrix.Translation((1.71, 0, 0.07)), 20)
b.box(1.66, 1.76, 0.16, 0.24, 0.01, 0.14, "M_JeepBlack", mirror=True)
b.tube([(1.80, 0.52, -0.05), (1.87, 0.52, -0.05), (1.87, 0.60, -0.05), (1.80, 0.60, -0.05)], 0.014, "M_JeepTail", 8, mirror=True)
b.box(-1.82, -1.72, -0.78, 0.78, -0.12, 0.00, "M_JeepBlack", 0.02)
b.box(-1.73, -1.69, 0.50, 0.61, 0.10, 0.30, "M_JeepTail", 0.01, mirror=True)
b.box(-1.725, -1.70, 0.52, 0.59, 0.03, 0.08, "M_JeepHead", 0.005, mirror=True)
b.quad([(-1.735, 0.46, -0.115 + 0.13), (-1.735, 0.12, 0.015), (-1.735, 0.12, 0.10), (-1.735, 0.46, 0.10)], (0.5, 0.625, 1.0, 0.75), "M_JeepSigns")
b.box(-1.74, -1.70, -0.10, 0.10, 0.10, 0.40, "M_JeepBlack")                                   # carrier of the spare wheel
# windscreen frame
WS0, WS1 = (0.50, 0.50), (0.29, 1.09)
b.tube([(WS0[0], 0.60, WS0[1]), (WS1[0] + 0.01, 0.585, WS1[1] - 0.05), (WS1[0], 0.54, WS1[1]), (WS1[0], -0.54, WS1[1]), (WS1[0] + 0.01, -0.585, WS1[1] - 0.05), (WS0[0], -0.60, WS0[1])], 0.024, "M_JeepBlack", 10)
b.box(0.46, 0.60, -0.62, 0.62, 0.44, 0.505, "M_JeepPaint", 0.015)
# roll cage
hoop = [(-0.72, 0.60, 0.30), (-0.72, 0.60, 1.02), (-0.72, 0.56, 1.10), (-0.72, 0.48, 1.14), (-0.72, -0.48, 1.14), (-0.72, -0.56, 1.10), (-0.72, -0.60, 1.02), (-0.72, -0.60, 0.30)]
b.tube(hoop, 0.030, "M_JeepBlack", 12)
b.tube([(-0.72, 0.58, 1.06), (-0.20, 0.57, 1.11), (WS1[0], 0.56, WS1[1] - 0.01)], 0.026, "M_JeepBlack", 10, mirror=True)
b.tube([(-0.72, 0.58, 1.04), (-1.10, 0.58, 0.88), (-1.58, 0.58, 0.40)], 0.026, "M_JeepBlack", 10, mirror=True)
for y in (-0.33, -0.11, 0.11, 0.33):                                                          # lamps on the cage
    b.lathe([(0.0, 0.0), (0.06, 0.0), (0.075, 0.05), (0.068, 0.055), (0.06, 0.045)], "M_JeepBlack", Matrix.Translation((WS1[0] + 0.01, y, WS1[1] + 0.09)) @ rx, 20)
    b.box(WS1[0] - 0.022, WS1[0] + 0.016, y - 0.016, y + 0.016, WS1[1] - 0.005, WS1[1] + 0.105, "M_JeepBlack", 0.004)   # its foot on the bar
b.tube([(WS1[0] - 0.012, -0.40, WS1[1] + 0.09), (WS1[0] - 0.012, 0.40, WS1[1] + 0.09)], 0.011, "M_JeepBlack", 8)      # rail behind the lamps
b.tube([(WS1[0] - 0.012, 0.40, WS1[1] + 0.09), (WS1[0] - 0.004, 0.45, WS1[1] + 0.005)], 0.011, "M_JeepBlack", 8, mirror=True)
# dashboard, instruments, seats, levers
b.hull([(0.40, -0.60, 0.26), (0.40, 0.60, 0.26), (0.56, 0.60, 0.26), (0.56, -0.60, 0.26), (0.36, -0.60, 0.475), (0.36, 0.60, 0.475), (0.56, 0.60, 0.50), (0.56, -0.60, 0.50)], "M_JeepBlack", 0.02)
DY, DZ, DX = 0.32, 0.485, 0.335
b.box(DX + 0.004, 0.42, DY - 0.175, DY + 0.175, DZ - 0.085, DZ + 0.085, "M_JeepBlack", 0.015)
b.quad([(DX, DY + 0.16, DZ - 0.08), (DX, DY - 0.16, DZ - 0.08), (DX, DY - 0.16, DZ + 0.08), (DX, DY + 0.16, DZ + 0.08)], (0, 0, 1, 1), "M_JeepDials")
b.box(0.345, 0.40, -0.46, -0.16, 0.33, 0.43, "M_JeepSteel", 0.01)                             # glove box
b.tube([(0.42, -0.10, 0.50), (0.36, -0.10, 0.54), (0.36, -0.50, 0.54), (0.42, -0.50, 0.50)], 0.013, "M_JeepBlack", 8)
SW = Vector((0.17, DY, 0.50))
TILT = math.radians(24)
axis = Vector((math.cos(TILT), 0, -math.sin(TILT)))
b.tube([tuple(SW + axis * 0.03), tuple(SW + axis * 0.34)], 0.022, "M_JeepBlack", 10)
for s in (1, -1):
    y = s * DY
    lean = Matrix.Translation((-0.44, 0, 0.10)) @ Matrix.Rotation(math.radians(-14), 4, "Y") @ Matrix.Translation((0.44, 0, -0.10))
    b.box(-0.45, 0.02, y - 0.22, y + 0.22, 0.00, 0.13, "M_JeepSeat", 0.04)
    b.box(-0.56, -0.44, y - 0.22, y + 0.22, 0.06, 0.66, "M_JeepSeat", 0.045, m=lean)
    b.box(-0.55, -0.46, y - 0.12, y + 0.12, 0.68, 0.86, "M_JeepSeat", 0.035, m=lean)
    b.box(-0.42, -0.02, y - 0.17, y + 0.17, -0.09, 0.02, "M_JeepBlack")
b.tube([(0.10, 0.02, -0.08), (0.06, 0.02, 0.18), (0.04, 0.02, 0.25)], 0.010, "M_JeepSteel", 8)
b.ball((0.04, 0.02, 0.27), 0.028, "M_JeepBlack")
b.tube([(-0.05, -0.06, -0.08), (-0.10, -0.06, 0.10)], 0.012, "M_JeepBlack", 8)
b.box(-1.60, -1.22, -0.36, 0.36, -0.09, 0.14, "M_JeepWood", 0.01)                             # box in the back
b.box(-1.15, -0.86, -0.36, -0.10, -0.09, 0.33, "M_JeepTail", 0.03)                            # petrol can
b.tube([(-1.0, -0.23, 0.33), (-1.0, -0.23, 0.37)], 0.03, "M_JeepBlack", 10)
for y, z in ((0.60, 0.62), (-0.60, 0.62)):                                                    # mirrors
    s = 1 if y > 0 else -1
    b.tube([(0.47, y, 0.54), (0.50, y + s * 0.14, 0.62)], 0.009, "M_JeepBlack", 8)
    b.box(0.485, 0.52, y + s * 0.10, y + s * 0.27, 0.58, 0.72, "M_JeepBlack", 0.015)
    b.box(0.481, 0.484, y + s * 0.115, y + s * 0.255, 0.595, 0.705, "M_JeepSteel", 0)
b.finish()

g = Part("Glass")
bm = bmesh.new()
f = bm.faces.new([bm.verts.new(p) for p in ((WS0[0], 0.575, WS0[1]), (WS0[0], -0.575, WS0[1]), (WS1[0], -0.55, WS1[1]), (WS1[0], 0.55, WS1[1]))])
g.add(bm, "M_JeepGlass")
g.finish()

l = Part("Lamps")
l.lathe([(0.0, 0.05), (0.06, 0.045), (0.10, 0.03)], "M_JeepHead", Matrix.Translation((1.61, 0.385, 0.24)) @ rx, 32, mirror=True)
for y in (-0.33, -0.11, 0.11, 0.33):
    l.lathe([(0.0, 0.055), (0.04, 0.052), (0.064, 0.045)], "M_JeepHead", Matrix.Translation((WS1[0] + 0.01, y, WS1[1] + 0.09)) @ rx, 20)
l.finish()

# ------------------------------------------------------------------ wheel, outer side = +Y ---
w = Part("Wheel")
w.lathe([(0.215, -0.115), (0.30, -0.13), (0.345, -0.125), (0.362, -0.105), (0.366, 0.0), (0.362, 0.105), (0.345, 0.125), (0.30, 0.13), (0.215, 0.115)], "M_JeepRubber", sides=64)
for k in range(26):                                                                            # knobbly tread
    a = 2 * math.pi * k / 26
    for y, da in ((-0.095, 0), (-0.033, 0.5), (0.033, 0), (0.095, 0.5)):
        m = Matrix.Rotation(-(a + da * 2 * math.pi / 26), 4, "Y")
        w.box(-0.030, 0.030, y - 0.027, y + 0.027, 0.350, R + 0.002, "M_JeepRubber", 0, m=m)
w.lathe([(0.0, 0.03), (0.055, 0.035), (0.06, 0.075), (0.045, 0.085), (0.0, 0.085)], "M_JeepBlack", sides=24)
w.lathe([(0.055, 0.03), (0.10, 0.045), (0.165, 0.02), (0.195, 0.03), (0.215, 0.118), (0.228, 0.120), (0.222, 0.09), (0.205, 0.0), (0.215, -0.118), (0.20, -0.118), (0.19, 0.0), (0.05, 0.0)], "M_JeepSteel", sides=48)
for k in range(5):
    a = 2 * math.pi * k / 5
    w.lathe([(0.0, 0.06), (0.013, 0.058), (0.013, 0.03)], "M_JeepBlack", Matrix.Translation((0.085 * math.cos(a), 0, 0.085 * math.sin(a))), 8)
for k in range(8):
    a = 2 * math.pi * k / 8
    w.lathe([(0.0, 0.034), (0.018, 0.034), (0.018, 0.020)], "M_JeepBlack", Matrix.Translation((0.145 * math.cos(a), 0, 0.145 * math.sin(a))), 12)
wheel = w.finish()

ax = Part("Axle")                                                                              # origin in the middle between the hubs
ax.tube([(0, -0.72, 0), (0, 0.72, 0)], 0.042, "M_JeepBlack", 12)
ax.ball((0, 0.10, 0), 0.13, "M_JeepBlack", (0.9, 1, 1))
for s in (1, -1):
    ax.lathe([(0, -0.03), (0.13, -0.03), (0.13, 0.03), (0, 0.03)], "M_JeepSteel", Matrix.Translation((0, s * 0.67, 0)), 24)
axle = ax.finish()

sp = Part("Spring")                                                                            # 1 m tall, scaled by the rig
sp.tube([(0.055 * math.cos(t * 0.45), 0.055 * math.sin(t * 0.45), t / 84) for t in range(85)], 0.009, "M_JeepTail", 6)
sp.tube([(0, 0, 0), (0, 0, 1)], 0.022, "M_JeepSteel", 10)
spring = sp.finish()

# ------------------------------------------------------------------ steering wheel, turns around its own X axis ---
st = Part("Steering")
n = 40
ring = [(0, 0.185 * math.cos(2 * math.pi * k / n), 0.185 * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
st.tube(ring, 0.015, "M_JeepBlack", 10)
st.lathe([(0, -0.02), (0.045, -0.02), (0.05, 0.03), (0, 0.035)], "M_JeepBlack", rx, 24)
for a in (0, 180, 270):
    c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
    st.tube([(0.012, 0.03 * c, 0.03 * s_), (0.0, 0.18 * c, 0.18 * s_)], 0.010, "M_JeepSteel", 8)
steering = st.finish()

nd = Part("Needle")                                                                            # points up, turns around X
nd.hull([(0, -0.0035, -0.012), (0, 0.0035, -0.012), (0.002, 0.0035, -0.012), (0.002, -0.0035, -0.012), (0, -0.001, 0.056), (0, 0.001, 0.056), (0.002, 0.001, 0.056), (0.002, -0.001, 0.056)], "M_JeepNeedle", 0)
nd.lathe([(0, 0), (0.008, 0), (0.008, -0.004), (0, -0.004)], "M_JeepBlack", rx, 14)
nd.finish()

# ------------------------------------------------------------------ driver ---
d = Part("Driver")
y = DY
d.ball((-0.30, y, 0.42), 0.17, "M_JeepShirt", (0.72, 1.0, 1.65))
d.ball((-0.28, y, 0.18), 0.17, "M_JeepTrousers", (1.0, 1.0, 0.6))
for s in (1, -1):
    d.tube([(-0.25, y + s * 0.09, 0.19), (0.12, y + s * 0.11, 0.26), (0.18, y + s * 0.11, 0.20), (0.34, y + s * 0.10, -0.04)], 0.062, "M_JeepTrousers", 12)
    d.box(0.29, 0.52, y + s * 0.10 - 0.045, y + s * 0.10 + 0.045, -0.09, -0.01, "M_JeepBlack", 0.02)
    sh = Vector((-0.29, y + s * 0.18, 0.60))
    hand = SW + Vector((-0.01, s * 0.175, 0.03))
    el = Vector((-0.09, y + s * 0.27, 0.42))
    d.ball(tuple(sh), 0.068, "M_JeepShirt")
    d.tube([tuple(sh), tuple(el)], 0.050, "M_JeepShirt", 12)
    d.ball(tuple(el), 0.050, "M_JeepShirt")
    d.tube([tuple(el), tuple(hand)], 0.036, "M_JeepSkin", 12)
    d.ball(tuple(hand), 0.045, "M_JeepSkin")
d.tube([(-0.29, y, 0.66), (-0.27, y, 0.76)], 0.055, "M_JeepSkin", 12)
d.ball((-0.25, y, 0.84), 0.105, "M_JeepSkin", (1, 0.86, 1.15))
up = Matrix.Rotation(math.radians(90), 4, "X")            # lathe axis Y -> +Z
d.lathe([(0.0, 0.125), (0.075, 0.12), (0.098, 0.09), (0.112, 0.015), (0.20, 0.0), (0.20, -0.006), (0.0, -0.006)], "M_JeepHat", Matrix.Translation((-0.25, y, 0.875)) @ up, 28)
d.box(-0.165, -0.13, y - 0.075, y + 0.075, 0.835, 0.870, "M_JeepBlack", 0.01)                  # sunglasses
driver = d.finish()

# ------------------------------------------------------------------ course props, origin on the ground ---
q = Part("Gate")
for s in (1, -1):
    q.tube([(0, s * 7.2, -1.0), (0, s * 7.2, 5.6)], 0.16, "M_JeepWood", 14)
    q.tube([(-1.5, s * 7.2, -0.6), (0, s * 7.2, 3.2)], 0.09, "M_JeepWood", 10)
    q.tube([(1.5, s * 7.2, -0.6), (0, s * 7.2, 3.2)], 0.09, "M_JeepWood", 10)
q.tube([(0, -7.6, 5.35), (0, 7.6, 5.35)], 0.13, "M_JeepWood", 12)
q.tube([(0, -7.3, 3.75), (0, 7.3, 3.75)], 0.07, "M_JeepWood", 10)
q.box(-0.03, 0.03, -3.05, 3.05, 3.80, 5.30, "M_JeepBlack", 0)
q.quad([(-0.05, 3.0, 3.82), (-0.05, -3.0, 3.82), (-0.05, -3.0, 5.28), (-0.05, 3.0, 5.28)], (0, 0.75, 1, 1), "M_JeepSigns")
q.quad([(0.05, -3.0, 3.82), (0.05, 3.0, 3.82), (0.05, 3.0, 5.28), (0.05, -3.0, 5.28)], (0, 0.75, 1, 1), "M_JeepSigns")
q.finish((0, 30, 0))

t = Part("TyreStack")
for i in range(3):
    m = Matrix.Translation((0.02 * (i % 2), 0.015 * i, 0.12 + 0.235 * i)) @ up
    t.lathe([(0.20, -0.10), (0.30, -0.118), (0.36, -0.10), (0.38, 0.0), (0.36, 0.10), (0.30, 0.118), (0.20, 0.10), (0.24, 0.0), (0.20, -0.10)], "M_JeepTyreWhite" if i == 1 else "M_JeepRubber", m, 24)
t.finish((0, 35, 0))

a = Part("Arrow")                                                                              # read from -X, points to the right (-Y)
for s in (1, -1):
    a.tube([(0.05, s * 0.8, -0.5), (0.05, s * 0.8, 1.75)], 0.05, "M_JeepWood", 10)
a.box(-0.015, 0.015, -1.0, 1.0, 0.75, 1.70, "M_JeepBlack", 0)
a.quad([(-0.03, 0.97, 0.77), (-0.03, -0.97, 0.77), (-0.03, -0.97, 1.68), (-0.03, 0.97, 1.68)], (0, 0.5, 0.5, 0.75), "M_JeepSigns")
a.finish((0, 38, 0))

print("steering at", tuple(SW), "tilt deg", math.degrees(TILT), "dials", DX, DY, DZ, "+-0.08")

if RENDER:
    def put(src, loc, rot=(0, 0, 0), scale=(1, 1, 1)):
        o = src.copy()
        bpy.context.collection.objects.link(o)
        o.location, o.rotation_euler, o.scale = loc, rot, scale
    wheel.location = (AX, TY, HUB)
    put(wheel, (-AX, TY, HUB))
    put(wheel, (AX, -TY, HUB), (0, 0, math.pi))
    put(wheel, (-AX, -TY, HUB), (0, 0, math.pi))
    put(wheel, (-1.90, 0, 0.22), (0, 0, math.pi / 2))
    axle.location = (AX, 0, HUB)
    put(axle, (-AX, 0, HUB))
    spring.location = (0, 0, -50)
    steering.location, steering.rotation_euler = SW, (0, TILT, 0)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, GROUND))
    bpy.context.object.data.materials.append(MATS["M_JeepHat"])
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.rotation_euler = 3.5, (0.7, 0.3, 0.6)
    bpy.context.collection.objects.link(sun)
    world = bpy.context.scene.world or bpy.data.worlds.new("w")
    bpy.context.scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.6, 0.8, 1)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.collection.objects.link(cam)
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 960, 600
    for name, loc, at, fov in (("front", (4.2, 3.2, 1.3), (0, 0, 0.1), 40), ("back", (-4.6, 2.6, 1.9), (0, 0, 0.1), 40), ("cockpit", (-0.22, 0.32, 0.83), (0.6, 0.26, 0.66), 85), ("props", (-14, 30, 3), (0, 32, 2), 70)):
        driver.hide_render = name == "cockpit"
        cam.location = loc
        cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam.data.angle = math.radians(fov)
        cam.data.clip_start = 0.02
        sc.render.filepath = os.path.join(OUT, f"preview_{name}.png")
        bpy.ops.render.render(write_still=True)
