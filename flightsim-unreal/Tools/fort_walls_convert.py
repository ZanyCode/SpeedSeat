"""Blender: Tools/out/fort_walls/*.fbx (Content/Python/export_fort_walls.py) -> *.npz with vertices (m) and triangles for Tools/fort_walls.py"""
import glob
import os

import bpy
import numpy as np
from bpy_extras import image_utils

image_utils.load_image = lambda *a, **k: bpy.data.images.new("none", 4, 4)          # the files name textures that are not there
for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "fort_walls", "*.fbx"))):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.import_scene.fbx(filepath=f)
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    ob.data.calc_loop_triangles()
    m = np.array(ob.matrix_world)
    v = (m[:3, :3] @ np.array([x.co for x in ob.data.vertices]).T).T + m[:3, 3]
    np.savez(f[:-4] + ".npz", v=v, t=np.array([x.vertices for x in ob.data.loop_triangles]))
    print(os.path.basename(f), len(v))
