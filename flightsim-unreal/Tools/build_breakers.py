"""Breaking waves of beach and reef (Blender): blender.exe -b -P Tools/build_breakers.py   -> Tools/out/breakers/SM_Breaker_*.fbx

Reads Tools/out/sea/breakers.json (Tools/make_seamaps.py). Flat ribbons: every point lies on the line of its chunk, the vertex shader (build_level.py:
breaker_code) finds the crest from there, gives the wave its shape and lets it run in. The two or three waves that are under way at once are ribbons of
their own. Origin 0, metres; Blender's +Y is Unreal's -Y. All numbers are in U (V stays 0):
  UV0 = row 0 (behind the wave) .. 15 (in front of it), UV1 = x and UV2 = y of the direction it runs in, UV3 = wave + 10 for the reef
Chunks are put together in squares of 400 m, one mesh each, so far ones are not drawn.
"""
import json
import math
import os

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "breakers")
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    os.remove(os.path.join(OUT, f))
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
cells = {}
for c in json.load(open(os.path.join(HERE, "out", "sea", "breakers.json"))):
    x, y = (sum(p[k] for p in c["p"]) / len(c["p"]) for k in (0, 1))
    cells.setdefault((c["kind"], math.floor(x / 400), math.floor(y / 400)), []).append(c["p"])
total = 0
for q, ((kind, _, _), chunks) in enumerate(sorted(cells.items())):
    bm = bmesh.new()
    uv = [bm.loops.layers.uv.new(f"UV{k}") for k in range(4)]
    for pts in chunks:
        for wave in range(2 + kind):
            # the rows lie a little apart, so that no face is empty (the shader takes the middle line back: 1 cm a row)
            vs = [[bm.verts.new((x + dx * 0.01 * r, -(y + dy * 0.01 * r), 0.0)) for r in range(16)] for x, y, dx, dy in pts]
            for i in range(len(pts) - 1):
                for r in range(15):
                    idx = [(i, r), (i + 1, r), (i + 1, r + 1), (i, r + 1)]
                    f = bm.faces.new([vs[a][b] for a, b in idx])
                    f.smooth = True
                    f.normal_update()
                    for lo, (a, b) in zip(f.loops, idx):
                        for k, v in enumerate((b, pts[a][2], pts[a][3], wave + 10 * kind)):
                            lo[uv[k]].uv = (v, 0.0)
                    if f.normal.z < 0:
                        f.normal_flip()
    name = f"SM_Breaker_{'BR'[kind]}{q:03d}"
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    total += 2 * len(me.polygons)
    me.materials.append(bpy.data.materials.get("M_Water") or bpy.data.materials.new("M_Water"))
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                             apply_unit_scale=True, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
    bpy.data.objects.remove(ob, do_unlink=True)
print(f"BREAKERS {len(cells)} meshes, {total} triangles")
