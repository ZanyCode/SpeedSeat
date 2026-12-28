"""Quick pictures of the Cessna in Blender: blender -b Tools/out/cessna/cessna.blend -P Tools/preview_cessna.py -- <folder> [view ...]
Cabin (views c_...): the same with cockpit.blend; the fuselage is taken from cessna.blend beside it."""
import math
import os
import sys

import bpy
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
out, want = a[0], a[1:]
sc = bpy.context.scene
w = bpy.data.worlds.new("P")
w.use_nodes = True
nt = w.node_tree
bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
g = nt.nodes.new("ShaderNodeTexGradient")
m = nt.nodes.new("ShaderNodeMapping")
m.inputs["Rotation"].default_value = (0, math.radians(90), 0)
tc = nt.nodes.new("ShaderNodeTexCoord")
r = nt.nodes.new("ShaderNodeValToRGB")
r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (0.10, 0.12, 0.07, 1), (0.25, 0.42, 0.75, 1)
r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.0, 0.5
e = r.color_ramp.elements.new(0.02)
e.color = (0.75, 0.82, 0.9, 1)
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
nt.links.new(sep.outputs[2], r.inputs[0])
nt.links.new(r.outputs[0], bg.inputs[0])
bg.inputs[1].default_value = 0.9
sc.world = w
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.rotation_euler = (math.radians(38), math.radians(12), math.radians(-60))
sun.data.energy = 4.0
sun.data.angle = 0.01
sc.collection.objects.link(sun)
cam = bpy.data.objects.new("PCam", bpy.data.cameras.new("PCam"))
sc.collection.objects.link(cam)
sc.camera = cam
VIEWS = {
    "front": ((8.2, 4.6, 1.2), (0.4, 0.0, 0.2), 42), "side": ((-1.2, 13.0, 0.6), (-1.6, 0, 0.3), 40), "nose": ((4.4, 1.9, 0.75), (1.5, 0, 0.15), 38),
    "noseR": ((4.2, -2.2, 0.0), (1.4, 0, 0.0), 40), "root": ((2.6, 3.2, 1.55), (0.0, 0.5, 0.9), 40), "tail": ((-8.4, 3.6, 1.6), (-3.8, 0, 0.6), 40), "low": ((3.2, 3.6, -0.9), (0.2, 0.3, 0.3), 45),
    "inlet": ((3.7, 0.95, 0.22), (2.2, 0.20, 0.0), 14), "chin": ((3.9, 0.35, -0.38), (2.1, 0.0, -0.30), 15), "tip": ((3.4, 2.9, 0.9), (0.6, 2.15, 1.1), 10),
    "roof": ((-3.0, 2.0, 2.4), (-0.9, 0.3, 1.1), 28),
    "top": ((-4.5, 3.8, 5.2), (-0.8, 0, 0.5), 45), "door": ((0.6, 3.6, 0.6), (0.0, 0.5, 0.35), 40),
}
EYE = (-0.05, 0.28, 0.84)
CABIN = {
    "c_panel": (EYE, (0.80, 0.20, 0.36), 80), "c_six": ((0.20, 0.28, 0.42), (0.80, 0.28, 0.31), 50), "c_radio": ((0.20, -0.08, 0.40), (0.80, -0.08, 0.31), 50), "c_low": ((0.1, 0.1, 0.45), (0.80, 0.10, 0.05), 65),
    "c_seal": (EYE, (1.05, 0.22, 0.66), 26), "c_right": (EYE, (0.55, -0.50, 0.40), 85), "c_left": (EYE, (0.35, 0.60, 0.35), 90), "c_back": ((0.45, 0.0, 0.72), (-1.2, 0.0, 0.10), 90), "c_up": (EYE, (0.75, 0.0, 0.98), 90), "c_compass": ((0.45, 0.05, 0.70), (0.955, 0, 0.655), 24),
}
if bpy.data.filepath.endswith("cockpit.blend"):
    VIEWS = CABIN
    with bpy.data.libraries.load(os.path.join(os.path.dirname(bpy.data.filepath), "cessna.blend")) as (src, dst):
        dst.objects = [n for n in src.objects if n.endswith("Airframe")]
    for o in dst.objects:
        sc.collection.objects.link(o)
    for o in bpy.data.objects:
        o.hide_render |= o.name == "SM_Cessna_Pilot"
    cam.data.clip_start = 0.02
for n in ("PropDisc",):
    if n in bpy.data.objects:
        bpy.data.objects[n].hide_render = True
for o in bpy.data.objects:
    if o.name.startswith("D_"):
        o.hide_render = True
try:
    sc.render.engine = "BLENDER_EEVEE"
except TypeError:
    sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.view_settings.view_transform = "AgX"
for k, (loc, at, fov) in VIEWS.items():
    if want and k not in want:
        continue
    cam.location = loc
    cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.angle = math.radians(fov)
    sc.render.filepath = os.path.join(out, k + ".png")
    bpy.ops.render.render(write_still=True)
