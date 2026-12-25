"""Preview renders of the Eurofighter: blender -b Tools/out/eurofighter/eurofighter.blend -P Tools/preview_eurofighter.py -- [view ...]"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.dirname(bpy.data.filepath)
sc = bpy.context.scene
ids = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in ids else "BLENDER_EEVEE_NEXT"
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 0.45
w = bpy.data.worlds.new("Sky")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.42, 0.58, 0.82, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
sc.world = w
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 4.0
sun.data.angle = 0.01
sun.rotation_euler = (math.radians(42), math.radians(12), math.radians(-25))
sc.collection.objects.link(sun)
# runway, 3.2 degrees nose-up stance like the drawing
me = bpy.data.meshes.new("G")
me.from_pydata([(-300, -300, 0), (300, -300, 0), (300, 300, 0), (-300, 300, 0)], [], [(0, 1, 2, 3)])
g = bpy.data.objects.new("G", me)
sc.collection.objects.link(g)
gm = bpy.data.materials.new("Tarmac")
gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.10, 0.10, 0.105, 1)
gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
me.materials.append(gm)
tilt = math.atan2(15, 266)
gm_p = Vector(((1452 - 1478) * 0.0157, 0, (250 - 390) * 0.0157))
g.matrix_world = Matrix.Translation(gm_p) @ Matrix.Rotation(tilt, 4, "Y")
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
sc.collection.objects.link(cam)
sc.camera = cam
VIEWS = {  # position, target, lens, resolution, ortho scale
    "hero": ((16.5, -12.5, 1.9), (0.9, 0, 0.35), 40, (1600, 900), 0),
    "rear": ((-15, -9.5, 5.2), (-0.8, 0, 0.3), 48, (1600, 900), 0),
    "front": ((19, 1.5, -0.6), (0, 0, 0.1), 60, (1600, 900), 0),
    "side": ((0.9, -40, 0.4), (0.9, 0, 0.4), 50, (1600, 640), 17.5),
    "top": ((0.9, 0, 40), (0.9, 0, 0), 50, (1600, 1100), 17.5),
    "cockpit": ((8.8, -4.4, 3.4), (4.6, 0, 0.7), 60, (1600, 900), 0),
    "eye": ((4.71, 0, 1.0676), (5.71, 0, 0.72), 17, (1600, 900), 0),
    "eyeup": ((4.71, 0, 1.0676), (5.71, 0, 1.0), 17, (1600, 900), 0),
    "eyeleft": ((4.71, 0, 1.0676), (5.3, 0.45, 0.62), 17, (1600, 900), 0),
    "fly": ((13.5, 9.5, -4.6), (0.3, 0, 0.2), 48, (1600, 900), 0),
}
cam.data.clip_start = 0.02
for v in argv or VIEWS:
    pos, tgt, lens, res, ortho = VIEWS[v]
    air = v in ("fly", "side", "top")
    g.hide_render = air
    inside = v.startswith("eye")
    bpy.data.objects["Pilot"].hide_render = inside
    for n in ("Interior", "Stick", "Throttle"):
        bpy.data.objects[n].hide_render = not inside
    for n in ("GearL", "GearR", "GearN"):
        bpy.data.objects[n].hide_render = v == "fly"
    cam.location = pos
    dirv = Vector(tgt) - Vector(pos)
    cam.rotation_euler = dirv.to_track_quat("-Z", "Y").to_euler()
    cam.data.type = "ORTHO" if ortho else "PERSP"
    cam.data.ortho_scale = ortho or 1
    cam.data.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(OUT, f"preview_{v}.png")
    bpy.ops.render.render(write_still=True)
