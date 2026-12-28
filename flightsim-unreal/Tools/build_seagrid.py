"""Grid of the sea that follows the camera (Blender): blender.exe -b -P Tools/build_seagrid.py   -> Tools/out/sea/SM_SeaGrid.fbx

Square rings around the origin: 1 m cells up to 48 m, then 2, 4, 8, 16 m, each ring twice as wide; from 768 m on large cells up to 196 km. The vertex
shader of the sea (build_level.py: water_material) moves it with the camera in steps of 16 m, so its points always lie at the same places of the world
and the waves do not swim. Ring borders are stitched (no cracks). About 37 000 points, 75 000 triangles.
"""
import os

import bmesh
import bpy

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "sea")
LEVELS = [(0, 48, 1), (48, 96, 2), (96, 192, 4), (192, 384, 8), (384, 768, 16)]
while LEVELS[-1][1] < 190000:
    h = LEVELS[-1][1]
    LEVELS.append((h, 2 * h, h // 2))

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bm = bmesh.new()
V = {}


def v(x, y):
    if (x, y) not in V:
        V[(x, y)] = bm.verts.new((x, -y, 0.0))
    return V[(x, y)]


for k, (inner, outer, s) in enumerate(LEVELS):
    fine = LEVELS[k - 1][2] if k else s
    for x in range(-outer, outer, s):
        for y in range(-outer, outer, s):
            if inner and -inner <= x < inner and -inner <= y < inner:
                continue
            pts, c = [], [(x, y), (x + s, y), (x + s, y + s), (x, y + s)]
            for (ax, ay), (bx, by) in zip(c, c[1:] + c[:1]):          # the points of the finer ring on a common edge belong to this cell too
                pts.append((ax, ay))
                if inner and ((ax == bx and abs(ax) == inner and max(abs(ay), abs(by)) <= inner) or (ay == by and abs(ay) == inner and max(abs(ax), abs(bx)) <= inner)):
                    n = s // fine
                    pts += [(ax + (bx - ax) * i // n, ay + (by - ay) * i // n) for i in range(1, n)]
            f = bm.faces.new([v(*p) for p in pts])
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4], ngon_method="EAR_CLIP")
uv = bm.loops.layers.uv.new("UVMap")
for f in bm.faces:            # not used by the material, but texture streaming takes the resolution of the sea maps (10 km) from it
    for lo in f.loops:
        lo[uv].uv = (lo.vert.co.x / 10080, -lo.vert.co.y / 10080)
me = bpy.data.meshes.new("SM_SeaGrid")
bm.to_mesh(me)
print("SEAGRID points", len(me.vertices), "faces", len(me.polygons))
me.materials.append(bpy.data.materials.new("M_Water"))
ob = bpy.data.objects.new("SM_SeaGrid", me)
bpy.context.collection.objects.link(ob)
ob.select_set(True)
bpy.context.view_layer.objects.active = ob
os.makedirs(OUT, exist_ok=True)
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SM_SeaGrid.fbx"), use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True,
                         mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
