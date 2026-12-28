"""Picture in the two mirrors of the Eurofighter: seat, pilot, spine and fin as the pilot's eye sees them in the glass, with
transparent sky. The material puts a horizon behind it that follows the aircraft, so the scene is never drawn twice.

Run after build_eurofighter.py and build_eurofighter_cockpit.py:  blender -b -P Tools/make_eurofighter_mirrors.py
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eurofighter_layout as L  # noqa: E402

OUT = os.path.join(HERE, "out", "eurofighter")
WIDE = 0.19                                                # < 1: slightly convex glass, shows more than a flat one
UP = -0.08                                                  # tangent of the angle by which the picture looks higher
W, H = 0.115, 0.049                                        # glass of one mirror, metres (build_eurofighter_cockpit.py)
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "eurofighter.blend"))
with bpy.data.libraries.load(os.path.join(OUT, "cockpit.blend")) as (src, dst):
    dst.objects = [n for n in src.objects if n in ("Interior", "Stick", "Throttle")]
sc = bpy.context.scene
for o in dst.objects:
    sc.collection.objects.link(o)
for o in sc.objects:
    o.hide_render = o.name in ("Canopy", "Flame", "Glow", "Lights") or o.type != "MESH"
ids = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in ids else "BLENDER_EEVEE_NEXT"
sc.view_settings.view_transform = "Standard"
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1024, round(1024 * H / W), 200
w = sc.world = bpy.data.worlds.new("Sky")
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value, bg.inputs[1].default_value = (0.55, 0.68, 0.85, 1), 0.8
sun = bpy.data.objects.new("MirrorSun", bpy.data.lights.new("MirrorSun", "SUN"))
sun.data.energy = 4.5
sun.rotation_euler = (math.radians(32), math.radians(24), 0)
sc.collection.objects.link(sun)
cam = bpy.data.objects.new("MirrorCam", bpy.data.cameras.new("MirrorCam"))
sc.collection.objects.link(cam)
sc.camera = cam
for i, rows in enumerate(json.load(open(os.path.join(OUT, "cockpit_parts.json")))["mirrors"]):
    M = Matrix(rows)
    e = M.inverted() @ Vector(L.EYE)                       # the eye seen from the mirror; its image lies behind the glass
    R = M.to_3x3()
    X, Y, Z = -R.col[0], R.col[1], -R.col[2]
    cam.matrix_world = Matrix.Translation(M @ Vector((e.x, e.y, -e.z))) @ Matrix((X, Y, Z)).transposed().to_4x4()
    cam.data.sensor_width = 36
    cam.data.lens = 36 * e.z / W * WIDE
    # turned a little outwards and down: less pilot, more wing, spine and fin (the material raises its horizon by the same angle, UP)
    cam.data.shift_x, cam.data.shift_y = e.x / W * WIDE + (-0.30 if i == 0 else 0.30), -e.y / W * WIDE + UP * e.z / W * WIDE
    print("MIRROR", i, "distance", round(e.z, 3))
    cam.data.clip_start, cam.data.clip_end = e.z + 0.03, 60
    sc.render.filepath = os.path.join(OUT, f"mirror_{i}.png")
    bpy.ops.render.render(write_still=True)
# both into one picture of 1024 x 1024: left mirror above, right mirror below (rows count from the bottom in Blender)
both = np.zeros((1024, 1024, 4), np.float32)
for i in (0, 1):
    im = bpy.data.images.load(os.path.join(OUT, f"mirror_{i}.png"))
    w_, h_ = im.size
    a = np.array(im.pixels[:], np.float32).reshape(h_, w_, 4)
    a[..., :3] *= a[..., 3:]
    a = a.reshape(h_, 1024, w_ // 1024, 4).mean(2)
    c = np.cumsum(np.concatenate([np.zeros((1, 1024, 4), np.float32), a]), axis=0)
    e = np.linspace(0, h_, 513)
    k = np.minimum(e.astype(int), h_ - 1)
    c = c[k] + (c[k + 1] - c[k]) * (e - k)[:, None, None]
    a = np.diff(c, axis=0) / (h_ / 512)
    a[..., :3] /= np.maximum(a[..., 3:], 1e-4)
    both[512 * i:512 * (i + 1)] = a
im = bpy.data.images.new("T_Ef_Mirror", 1024, 1024, alpha=True)
im.pixels = both.ravel().tolist()
im.filepath_raw, im.file_format = os.path.join(OUT, "T_Ef_Mirror.png"), "PNG"
im.save()
print("MIRRORS_DONE")
