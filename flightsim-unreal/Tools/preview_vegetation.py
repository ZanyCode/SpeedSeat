"""Renders a lineup of the vegetation FBXs with their textures (quick visual check)."""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.join(HERE, "out", "vegmesh")
TEX = os.path.join(HERE, "out", "veg")
OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(HERE, "out", "veg_lineup.png")
TEXMAP = {"M_Bark": "T_Bark.png", "M_PalmTrunk": "T_PalmTrunk.png", "M_LeafPalm": "T_PalmFrond.png", "M_LeafCluster": "T_LeafCluster.png",
          "M_LeafCluster2": "T_LeafCluster2.png", "M_LeafFlame": "T_LeafFlame.png", "M_LeafPink": "T_LeafPink.png",
          "M_LeafFern": "T_FernFrond.png", "M_LeafBanana": "T_BananaLeaf.png", "M_LeafGrass": "T_GrassBlades.png"}
COLORS = {"M_Agave": (0.35, 0.45, 0.35), "M_Cactus": (0.2, 0.35, 0.15), "M_Coconut": (0.3, 0.22, 0.1)}

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
files = sorted(f for f in os.listdir(MESH) if f.endswith(".fbx"))
x = 0.0
for f in files:
    bpy.ops.import_scene.fbx(filepath=os.path.join(MESH, f))
    for ob in bpy.context.selected_objects:
        ob.location.x = x
        for slot in ob.material_slots:
            m = slot.material
            if not m:
                continue
            base = m.name.split(".")[0]
            m.use_nodes = True
            nt = m.node_tree
            bsdf = nt.nodes.get("Principled BSDF")
            if base in TEXMAP:
                t = nt.nodes.new("ShaderNodeTexImage")
                t.image = bpy.data.images.load(os.path.join(TEX, TEXMAP[base]), check_existing=True)
                nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
                if base.startswith("M_Leaf"):
                    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
                    m.blend_method = "CLIP" if hasattr(m, "blend_method") else m.blend_method
            elif base in COLORS:
                bsdf.inputs["Base Color"].default_value = (*COLORS[base], 1)
        dims = ob.dimensions
        x += max(dims.x, 4) + 3
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
bpy.context.collection.objects.link(cam)
cam.location = (x / 2, -x * 0.5, 16)
cam.rotation_euler = (math.radians(88), 0, 0)
cam.data.lens = 35
bpy.context.scene.camera = cam
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 4
sun.rotation_euler = (math.radians(45), 0, math.radians(30))
bpy.context.collection.objects.link(sun)
w = bpy.data.worlds.new("W")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.7, 0.9, 1)
bpy.context.scene.world = w
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x = 2400
sc.render.resolution_y = 700
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("PREVIEW_DONE")
