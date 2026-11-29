"""Easter-egg models (Blender, procedural): galleon, wreck, letters, racing-seat throne, turtle, rubber duck,
bottle, Electra, kraken, UFO, sea arch, Taino ruin, Catalina, F1 car, hammock, shark fin, observatory, rings,
rainbow. Same conventions as build_buildings.py (+X front, +Y left, +Z up, metres, origin on the ground/water).

Run:  blender -b -P Tools/build_eggs.py
Writes Tools/out/eggs/*.fbx (material slot names -> Content/Python/places.py EGG_MATS).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "out", "eggs")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

from build_buildings import B, hull, mat  # noqa: E402  (re-uses the builder; importing also rebuilds the kit, harmless)



def export_b(b, name):
    bmesh.ops.remove_doubles(b.bm, verts=b.bm.verts, dist=1e-5)
    me = bpy.data.meshes.new(name)
    b.bm.to_mesh(me)
    b.bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for sl in b.slots:
        me.materials.append(mat(sl))
    _export(ob, name)


def _export(ob, name):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                             apply_unit_scale=True, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
    bpy.data.objects.remove(ob, do_unlink=True)


def text_mesh(name, text, size, extrude, slot, align="CENTER"):
    """Extruded 3D letters standing upright (text in the Y-Z plane, readable from +X)."""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "BOTTOM"
    ob = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(ob)
    ob.rotation_euler = (math.radians(90), 0, math.radians(-90))  # stand up, face +X
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target="MESH")
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    ob.data.materials.clear()
    ob.data.materials.append(mat(slot))
    return ob


def flat_text_mesh(name, text, size, slot):
    """Letters lying flat on the ground (readable from above, top = +X)."""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.size = size
    cu.extrude = 0.05
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    ob = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(ob)
    ob.rotation_euler = (0, 0, math.radians(90))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target="MESH")
    ob = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    ob.data.materials.clear()
    ob.data.materials.append(mat(slot))
    return ob


def blob(b, c, r, m, seg=10, rings=6, sx=1.0, sy=1.0, sz=1.0, rough=0.0, seed=0):
    """Ellipsoid / rock lump."""
    cx, cy, cz = c
    pts = []
    for i in range(rings + 1):
        th = math.pi * i / rings
        row = []
        for k in range(seg):
            ph = 2 * math.pi * k / seg
            d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
            rr = r * (1 + rough * noise.noise(d * 2.2 + Vector((seed, seed, seed))))
            row.append((cx + d.x * rr * sx, cy + d.y * rr * sy, cz + d.z * rr * sz))
        pts.append(row)
    for i in range(rings):
        for k in range(seg):
            a, b_, c_, d_ = pts[i][k], pts[i][(k + 1) % seg], pts[i + 1][(k + 1) % seg], pts[i + 1][k]
            b.poly([d_, c_, b_, a], m)


def tube(b, pts, r0, r1, m, n=8):
    """Tapered tube along a polyline."""
    rings = []
    L = len(pts)
    for i, p in enumerate(pts):
        p = Vector(p)
        t = (Vector(pts[min(i + 1, L - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        r = r0 + (r1 - r0) * i / (L - 1)
        rings.append([p + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * r for k in range(n)])
    for i in range(L - 1):
        for k in range(n):
            b.poly([rings[i][k], rings[i][(k + 1) % n], rings[i + 1][(k + 1) % n], rings[i + 1][k]], m)


# ------------------------------------------------------------------ galleon ---
def galleon(name="egg_galleon", wreck=False):
    b = B()
    hull(b, 34.0, 9.0, 4.5, "M_ShipHull")
    b.block(-17, -10, -4, 4, 0.4, 4.0, "M_ShipHull")        # stern castle
    b.block(10, 15, -3.2, 3.2, 0.4, 2.4, "M_ShipHull")       # forecastle
    b.block(-17.2, -16.8, -3, 3, 1.5, 3.5, "M_ShipGold")      # stern windows / gold trim
    masts = [(-6, 26), (3, 30), (11, 22)]
    for i, (x, h) in enumerate(masts):
        if wreck and i == 1:
            b.cyl((x, 0, 0), 0.4, 0.35, h * 0.35, "M_WoodDark", 8)
            continue
        if wreck and i == 2:
            continue
        b.cyl((x, 0, 0), 0.45, 0.25, h, "M_WoodDark", 8)
        if not wreck:
            for yard_h, w in ((h * 0.45, 16), (h * 0.75, 12)):
                b.block(x - 0.2, x + 0.2, -w / 2, w / 2, yard_h, yard_h + 0.35, "M_WoodDark")
                # billowing sail: curved quad strip
                for k in range(6):
                    y0, y1 = -w / 2 + w * k / 6, -w / 2 + w * (k + 1) / 6
                    bulge0 = 1.6 * math.sin(math.pi * k / 6)
                    bulge1 = 1.6 * math.sin(math.pi * (k + 1) / 6)
                    zt, zb = yard_h - 0.1, yard_h - h * 0.27
                    b.poly([(x + 0.3 + bulge0 * 0.4, y0, zt), (x + 0.3 + bulge1 * 0.4, y1, zt), (x + 0.3 + bulge1, y1, zb), (x + 0.3 + bulge0, y0, zb)], "M_Sail")
                    b.poly([(x + 0.3 + bulge0, y0, zb), (x + 0.3 + bulge1, y1, zb), (x + 0.3 + bulge1 * 0.4, y1, zt), (x + 0.3 + bulge0 * 0.4, y0, zt)], "M_Sail")
    b.cyl((17, 0, 2.0), 0.3, 0.1, 10, "M_WoodDark", 6)  # bowsprit (rough)
    if not wreck:
        b.poly([(-6, 0, 27), (-6, -2.6, 26), (-6, -2.6, 24.6), (-6, 0, 25.6)], "M_FlagBlack")
        b.poly([(-6, 0, 25.6), (-6, -2.6, 24.6), (-6, -2.6, 26), (-6, 0, 27)], "M_FlagBlack")
    for k in range(8 if not wreck else 0):
        b.cyl((-12 + k * 3.4, 4.55, 1.4), 0.25, 0.25, 0.01, "M_Metal", 8)
    export_b(b, name)


# ------------------------------------------------------------------ simple eggs ---
def throne():
    b = B()
    s = 6.0  # 12 m tall racing seat
    b.block(-1.2 * s, 1.0 * s, -0.9 * s, 0.9 * s, 0, 0.55 * s, "M_SeatShell")
    b.block(-1.25 * s, -0.95 * s, -0.95 * s, 0.95 * s, 0.4 * s, 2.0 * s, "M_SeatShell")   # backrest
    for side in (1, -1):
        b.block(-1.1 * s, 0.9 * s, side * 0.75 * s - 0.12 * s, side * 0.75 * s + 0.12 * s, 0.4 * s, 0.85 * s, "M_SeatShell")  # bolsters
        b.block(-1.2 * s, -0.9 * s, side * 0.7 * s - 0.15 * s, side * 0.7 * s + 0.15 * s, 0.9 * s, 1.7 * s, "M_SeatShell")
    b.block(-0.93 * s, -0.9 * s, -0.55 * s, 0.55 * s, 0.7 * s, 1.8 * s, "M_SeatCloth")
    b.block(-0.9 * s, 0.85 * s, -0.55 * s, 0.55 * s, 0.55 * s, 0.6 * s, "M_SeatCloth")
    b.block(-1.0 * s, -0.95 * s, -0.25 * s, 0.25 * s, 1.75 * s, 1.95 * s, "M_SeatShell")   # head rest holes frame
    b.block(-1.3 * s, 1.1 * s, -1.0 * s, 1.0 * s, -0.3, 0.0, "M_ShipGold")                 # golden base
    export_b(b, "egg_throne")


def turtle():
    b = B()
    blob(b, (0, 0, 0.6), 4.0, "M_TurtleShell", 14, 7, 1.25, 1.0, 0.45, rough=0.05)
    blob(b, (5.4, 0, 0.6), 1.1, "M_TurtleSkin", 10, 6, 1.3, 0.9, 0.8)
    for sx, sy in ((2.5, 1), (2.5, -1), (-3, 1), (-3, -1)):
        blob(b, (sx, sy * 4.4, 0.3), 1.0, "M_TurtleSkin", 8, 5, 1.8 if sx > 0 else 1.0, 0.6, 0.25)
    export_b(b, "egg_turtle")


def duck():
    b = B()
    blob(b, (0, 0, 2.0), 3.2, "M_DuckYellow", 16, 8, 1.3, 1.0, 0.8)
    blob(b, (2.6, 0, 5.0), 1.9, "M_DuckYellow", 14, 8)
    blob(b, (4.5, 0, 4.7), 0.9, "M_DuckBeak", 10, 6, 1.4, 1.0, 0.45)
    for s in (1, -1):
        blob(b, (3.9, s * 0.9, 5.6), 0.25, "M_Black", 8, 5)
    blob(b, (-3.6, 0, 3.4), 1.0, "M_DuckYellow", 10, 6, 1.0, 0.6, 1.0)
    export_b(b, "egg_duck")


def bottle():
    b = B()
    b.cyl((0, 0, 0), 0.5, 0.5, 1.8, "M_BottleGlass", 12)
    b.cyl((0, 0, 1.8), 0.5, 0.18, 0.5, "M_BottleGlass", 12)
    b.cyl((0, 0, 2.3), 0.18, 0.18, 0.5, "M_BottleGlass", 12)
    b.cyl((0, 0, 2.8), 0.17, 0.17, 0.25, "M_Wood", 8)
    b.cyl((0, 0, 0.4), 0.3, 0.3, 1.0, "M_Paper", 8)
    export_b(b, "egg_bottle")


def electra():
    """Lockheed Electra 10E silhouette, half buried in the sand."""
    b = B()
    tube(b, [(-6, 0, 1.6), (-3, 0, 1.9), (2, 0, 2.0), (4.8, 0, 1.8), (5.8, 0, 1.6)], 0.4, 0.75, "M_Aluminium", 10)
    b.block(-1.5, 1.2, -8.3, 8.3, 1.2, 1.45, "M_Aluminium")      # wing
    for s in (1, -1):
        b.cyl((1.0, s * 2.6, 1.3), 0.55, 0.45, 0.01, "M_Aluminium", 10)
        tube(b, [(-0.6, s * 2.6, 1.35), (2.2, s * 2.6, 1.35)], 0.55, 0.45, "M_Aluminium", 10)
        b.block(-6.2, -5.4, s * 2.4 - 0.1, s * 2.4 + 0.1, 1.8, 3.4, "M_Aluminium")   # twin fins
    b.block(-6.6, -5.0, -2.6, 2.6, 1.8, 2.0, "M_Aluminium")
    b.block(3.3, 4.6, -0.5, 0.5, 2.3, 2.6, "M_TowerGlass")
    export_b(b, "egg_electra")


def kraken():
    b = B()
    blob(b, (0, 0, 2.0), 5.0, "M_Kraken", 16, 8, 1.0, 1.0, 1.3, rough=0.08)
    for s in (1, -1):
        blob(b, (3.6, s * 2.2, 4.0), 1.0, "M_KrakenEye", 10, 6)
        blob(b, (4.5, s * 2.4, 4.1), 0.4, "M_Black", 8, 5)
    export_b(b, "egg_kraken_head")
    # one tentacle (placed and animated 8x by the game)
    b = B()
    pts = [(0, 0, -1)]
    for i in range(1, 12):
        t = i / 11
        pts.append((t * 14, math.sin(t * 4) * 2.0 * t, 1.5 + math.sin(t * math.pi) * 6 - t * 2))
    tube(b, pts, 1.1, 0.12, "M_Kraken", 10)
    export_b(b, "egg_tentacle")


def ufo():
    b = B()
    b.cyl((0, 0, 0), 2.0, 9.0, 1.0, "M_UfoMetal", 24, cap=False)
    b.cyl((0, 0, 1.0), 9.0, 2.5, 1.4, "M_UfoMetal", 24)
    blob(b, (0, 0, 2.4), 2.8, "M_UfoDome", 16, 8, 1, 1, 0.7)
    for k in range(12):
        a = 2 * math.pi * k / 12
        blob(b, (8.2 * math.cos(a), 8.2 * math.sin(a), 0.9), 0.4, "M_UfoLight", 8, 4)
    # tractor beam (translucent cone)
    b.cyl((0, 0, -60), 9.0, 2.0, 60, "M_UfoBeam", 20, cap=False)
    export_b(b, "egg_ufo")


def sea_arch():
    """Natural rock arch, 60 m wide opening ~30 m wide / 35 m high (fly through!)."""
    b = B()
    n, k = 26, 10
    path = []
    for i in range(n + 1):
        t = i / n
        a = math.pi * t
        path.append((0.0, -32 * math.cos(a), max(0.0, 50 * math.sin(a)) - 6))
    rings = []
    for i, p in enumerate(path):
        t = i / n
        th = 9.5 + 9 * (1 - math.sin(math.pi * t)) ** 2
        ring = []
        for j in range(k):
            a = 2 * math.pi * j / k
            v = Vector((math.cos(a) * th * 1.3, 0, math.sin(a) * th))
            # local frame: x = across (thickness), z = radial
            tang = Vector((0, math.sin(math.pi * t), math.cos(math.pi * t)))
            rad = Vector((0, -math.cos(math.pi * t), math.sin(math.pi * t)))
            pos = Vector(p) + Vector((1, 0, 0)) * v.x + rad * v.z
            pos += Vector((noise.noise(pos * 0.08) * 4, noise.noise(pos * 0.08 + Vector((5, 5, 5))) * 4, noise.noise(pos * 0.08 + Vector((9, 9, 9))) * 4))
            ring.append(pos)
        rings.append(ring)
    for i in range(n):
        for j in range(k):
            b.poly([rings[i][j], rings[i][(j + 1) % k], rings[i + 1][(j + 1) % k], rings[i + 1][j]], "M_ArchRock")
    for foot in (0, n):
        b.poly(rings[foot] if foot else rings[foot][::-1], "M_ArchRock")
    export_b(b, "egg_sea_arch")


def ruin():
    b = B()
    for i in range(4):
        s = 16 - i * 3.2
        b.block(-s / 2, s / 2, -s / 2, s / 2, i * 1.6, i * 1.6 + 1.6, "M_RuinStone")
    b.block(-2, 2, -2, 2, 6.4, 9.0, "M_RuinStone")
    b.block(7.9, 9.5, -1.5, 1.5, 0, 6.4, "M_RuinStone")       # stair ramp (rough)
    rnd = random.Random(5)
    for k in range(14):
        a = rnd.uniform(0, 6.28)
        r = rnd.uniform(10, 18)
        blob(b, (math.cos(a) * r, math.sin(a) * r, 0.5), rnd.uniform(0.6, 1.6), "M_RuinStone", 6, 4, 1.4, 1.0, 0.7)
    for k in range(6):
        a = 2 * math.pi * k / 6
        b.block(math.cos(a) * 13 - 0.6, math.cos(a) * 13 + 0.6, math.sin(a) * 13 - 0.6, math.sin(a) * 13 + 0.6, 0, rnd.uniform(1.5, 4.0), "M_RuinStone")
    export_b(b, "egg_ruin")


def catalina():
    b = B()
    hull(b, 19.0, 3.0, 2.4, "M_CatalinaBlue")
    b.block(-3, 3, -0.8, 0.8, 0, 3.8, "M_CatalinaBlue")          # pylon
    b.block(-2.2, 1.2, -16, 16, 3.8, 4.2, "M_CatalinaBlue")       # parasol wing
    for s in (1, -1):
        tube(b, [(-1.5, s * 3.2, 3.8), (2.6, s * 3.2, 3.8)], 0.7, 0.6, "M_CatalinaBlue", 10)
    b.block(-9.6, -8.4, -0.15, 0.15, 0, 4.0, "M_CatalinaBlue")
    b.block(-9.8, -8.0, -3, 3, 2.4, 2.6, "M_CatalinaBlue")
    export_b(b, "egg_catalina")


def f1_car():
    b = B()
    b.block(-2.4, 2.6, -0.45, 0.45, 0.1, 0.55, "M_F1Red")
    b.block(-1.0, 0.8, -0.8, 0.8, 0.1, 0.5, "M_F1Red")            # sidepods
    b.block(2.4, 2.9, -0.9, 0.9, 0.05, 0.12, "M_F1Red")           # front wing
    b.block(-2.6, -2.2, -0.6, 0.6, 0.75, 0.95, "M_F1Red")         # rear wing
    b.block(-2.5, -2.3, -0.05, 0.05, 0.4, 0.8, "M_Black")
    b.block(-0.6, 0.0, -0.3, 0.3, 0.55, 0.85, "M_Black")          # halo / airbox
    for x in (-1.7, 1.6):
        for s in (1, -1):
            b.cyl((x, s * 0.78, 0.34), 0.34, 0.34, 0.01, "M_Tire", 12)
            for kk in range(12):
                a0, a1 = 2 * math.pi * kk / 12, 2 * math.pi * (kk + 1) / 12
                b.poly([(x + 0.34 * math.cos(a0), s * 0.6, 0.34 + 0.34 * math.sin(a0)), (x + 0.34 * math.cos(a1), s * 0.6, 0.34 + 0.34 * math.sin(a1)),
                        (x + 0.34 * math.cos(a1), s * 0.98, 0.34 + 0.34 * math.sin(a1)), (x + 0.34 * math.cos(a0), s * 0.98, 0.34 + 0.34 * math.sin(a0))], "M_Tire")
    export_b(b, "egg_f1")


def hammock():
    b = B()
    for s in (1, -1):
        b.cyl((s * 2.6, 0, 0), 0.15, 0.15, 2.2, "M_Wood", 8)
    pts = [(-2.5, 0, 1.6), (-1.2, 0, 0.9), (0, 0, 0.75), (1.2, 0, 0.9), (2.5, 0, 1.6)]
    for i in range(4):
        (x0, _, z0), (x1, _, z1) = pts[i], pts[i + 1]
        b.poly([(x0, -0.5, z0), (x1, -0.5, z1), (x1, 0.5, z1), (x0, 0.5, z0)], "M_Hammock")
        b.poly([(x0, 0.5, z0), (x1, 0.5, z1), (x1, -0.5, z1), (x0, -0.5, z0)], "M_Hammock")
    blob(b, (0, 0, 1.0), 0.9, "M_Shirt", 8, 5, 1.0, 0.4, 0.3)     # sleeping pilot
    blob(b, (1.1, 0, 1.15), 0.26, "M_Skin", 8, 5)
    b.block(0.95, 1.3, -0.3, 0.3, 1.35, 1.45, "M_PilotCap")
    b.block(-3.4, -3.3, -0.4, 0.4, 0, 1.5, "M_Wood")
    b.block(-3.35, -3.25, -0.6, 0.6, 1.0, 1.5, "M_Sign")
    export_b(b, "egg_hammock")


def shark_fin():
    b = B()
    pts = [(-0.8, 0, -0.3), (0.9, 0, -0.3), (-0.4, 0, 1.3)]
    for s in (0.06, -0.06):
        b.poly([(x, s, z) for x, _, z in (pts if s > 0 else pts[::-1])], "M_Shark")
    b.poly([(-0.8, 0.06, -0.3), (-0.8, -0.06, -0.3), (-0.4, -0.06, 1.3), (-0.4, 0.06, 1.3)], "M_Shark")
    b.poly([(0.9, -0.06, -0.3), (0.9, 0.06, -0.3), (-0.4, 0.06, 1.3), (-0.4, -0.06, 1.3)], "M_Shark")
    export_b(b, "egg_shark_fin")


def observatory():
    b = B()
    b.cyl((0, 0, 0), 6.0, 6.0, 5.0, "M_ChurchWall", 20)
    for i in range(7):
        a0, a1 = math.pi / 2 * i / 7, math.pi / 2 * (i + 1) / 7
        for k in range(20):
            p0, p1 = 2 * math.pi * k / 20, 2 * math.pi * (k + 1) / 20
            if abs(math.sin(p0)) < 0.18 and math.cos(p0) > 0 and i > 1:
                continue   # the slot
            r0, r1 = 6.2 * math.cos(a0), 6.2 * math.cos(a1)
            z0, z1 = 5 + 6.2 * math.sin(a0), 5 + 6.2 * math.sin(a1)
            b.poly([(r0 * math.cos(p0), r0 * math.sin(p0), z0), (r0 * math.cos(p1), r0 * math.sin(p1), z0),
                    (r1 * math.cos(p1), r1 * math.sin(p1), z1), (r1 * math.cos(p0), r1 * math.sin(p0), z1)], "M_Dome")
    tube(b, [(0, 0, 6), (4.5, 0, 10.5)], 0.8, 0.6, "M_Black", 10)
    b.opening("x-", 6.0, 0, 0, 1.2, 2.2, "door")
    export_b(b, "egg_observatory")


def ring():
    b = B()
    n = 24
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        for r0, r1, z in ((14, 15.5, 0.0),):
            pass
        tube(b, [(0, 15 * math.cos(a0), 15 + 15 * math.sin(a0)), (0, 15 * math.cos(a1), 15 + 15 * math.sin(a1))], 0.7, 0.7, "M_RingOrange", 8)
    export_b(b, "egg_ring")


def rainbow():
    b = B()
    cols = ["M_RbRed", "M_RbOrange", "M_RbYellow", "M_RbGreen", "M_RbBlue", "M_RbViolet"]
    n = 40
    for ci, c in enumerate(cols):
        r0 = 40 - ci * 1.6
        r1 = r0 - 1.6
        for k in range(n):
            a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
            q = [(0, -r0 * math.cos(a0), r0 * math.sin(a0)), (0, -r0 * math.cos(a1), r0 * math.sin(a1)),
                 (0, -r1 * math.cos(a1), r1 * math.sin(a1)), (0, -r1 * math.cos(a0), r1 * math.sin(a0))]
            b.poly(q, c)
            b.poly(q[::-1], c)
    export_b(b, "egg_rainbow")


def letters():
    ob = text_mesh("egg_letters", "SPEEDSEAT", 26.0, 1.6, "M_LetterWhite")
    _export(ob, "egg_letters")
    ob = flat_text_mesh("egg_hello_pilot", "HELLO PILOT", 6.0, "M_SandText")
    _export(ob, "egg_hello_pilot")
    ob = flat_text_mesh("egg_cane_logo", "SPEEDSEAT", 34.0, "M_CaneDark")
    _export(ob, "egg_cane_logo")


for f in (galleon, throne, turtle, duck, bottle, electra, kraken, ufo, sea_arch, ruin, catalina, f1_car, hammock, shark_fin,
          observatory, ring, rainbow, letters):
    f()
galleon("egg_wreck", wreck=True)
print("EGGS_DONE")
