"""Coarsest step of the scanned pallet: plain boxes with slats twice as thick, which still cover a pixel at 30 m on the low setting (the scan's own are 2 cm).
blender -b -P Tools/make_fort_pallet_far.py -- <pallet.fbx, exported from Unreal with its steps>   writes Tools/out/fort/mesh/pallet_far.fbx, read by fort_props.py"""
import os
import sys

import bmesh
import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=sys.argv[-1])
ob = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("LOD0"))
V = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
lo, hi = V.min(0), V.max(0)
uv = ob.data.uv_layers[0].data
A = [p for p in ob.data.polygons if (ob.matrix_world.to_3x3() @ p.normal).normalized().z > 0.95]
best = max(A, key=lambda p: p.area)                                      # a piece of clean board in the texture
c = np.array([uv[i].uv for i in best.loop_indices])
print("PALLET", lo.round(3), hi.round(3), "uv", c.round(3).tolist())


L, S = (0, 1) if hi[0] - lo[0] > hi[1] - lo[1] else (1, 0)
H, W = hi[2] - lo[2], hi[L] - lo[L]
top = [(lo[S] + (hi[S] - lo[S]) * (i * 0.218), lo[S] + (hi[S] - lo[S]) * (i * 0.218 + 0.128)) for i in range(5)]
B = [(lo[L], hi[L], a, b, hi[2] - 0.30 * H, hi[2]) for a, b in top]
B += [(lo[L] + W * u - 0.045 * W, lo[L] + W * u + 0.045 * W, a, b, lo[2] + 0.02 * H, hi[2] - 0.30 * H) for u in (0.05, 0.5, 0.95) for a, b in (top[0], top[len(top) // 2], top[-1])]          # blocks
B += [(lo[L], hi[L], a, b, lo[2], lo[2] + 0.24 * H) for a, b in (top[0], top[-1])]
bm = bmesh.new()
u = bm.loops.layers.uv.new("UVMap")
m0 = c.mean(0)
for x0, x1, y0, y1, z0, z1 in B:
    P = [(x, y, z) if L == 0 else (y, x, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    v = [bm.verts.new(p) for p in P]
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        f = bm.faces.new([v[i] for i in f])
        for lp, k in zip(f.loops, range(4)):
            lp[u].uv = m0 + (c[k % len(c)] - m0) * 0.7
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new("pallet_far")
bm.to_mesh(me)
me.materials.append(bpy.data.materials.new("M"))
o = bpy.data.objects.new("pallet_far", me)
bpy.context.scene.collection.objects.link(o)
bpy.ops.object.select_all(action="DESELECT")
o.select_set(True)
bpy.ops.export_scene.fbx(filepath=os.path.join(HERE, "out", "fort", "mesh", "pallet_far.fbx"), use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True, mesh_smooth_type="FACE",
                         add_leaf_bones=False, bake_space_transform=True, use_triangles=True)          # as in kitmesh.py
print("PALLET", sum(len(p.vertices) - 2 for p in me.polygons), "triangles", [round(v, 3) for v in o.dimensions])
