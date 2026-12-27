"""Quick pictures of the landmarks with their real textures (Blender, Eevee).
   blender -b -P Tools/preview_landmarks.py -- <png folder> <mesh[:azimuth[:elevation[:zoom]]]> ...      (all without names)"""
import glob
import json
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(HERE, "out", "landmarks")
argv = sys.argv[sys.argv.index("--") + 1:]
DST = argv[0]
os.makedirs(DST, exist_ok=True)
J = json.load(open(os.path.join(HERE, "landmark_materials.json")))


def material(slot):
    m = bpy.data.materials.new("P_" + slot)
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    s = J["slots"].get(slot)
    if not s:
        b.inputs["Base Color"].default_value = (1, 0, 1, 1)
        return m
    if "special" in s:                       # glass, flame, smoke: only hinted at
        b.inputs["Base Color"].default_value = {"glass": (0.01, 0.05, 0.02, 1), "flame": (1, 0.3, 0.02, 1)}.get(s["special"], (0.5, 0.5, 0.5, 1))
        b.inputs["Roughness"].default_value, b.inputs["Alpha"].default_value = 0.07, 0.3
        m.surface_render_method = "BLENDED"
        return m
    tint = s.get("tint", [1, 1, 1])
    b.inputs["Metallic"].default_value = s.get("metal", 0.0)
    vc = N.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    sep = N.new("ShaderNodeSeparateColor")
    L.new(vc.outputs[0], sep.inputs[0])

    def mix(kind, a, bb, fac=1.0):
        x = N.new("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", kind
        for i, v in ((0, fac), (6, a), (7, bb)):
            if hasattr(v, "links"):
                L.new(v, x.inputs[i])
            else:
                x.inputs[i].default_value = v if i == 0 else (*v, 1)
        return x.outputs[2]
    if s.get("set"):
        t = J["sets"][s["set"]]
        uv = N.new("ShaderNodeUVMap")
        mp = N.new("ShaderNodeMapping")
        k = 1.0 / s.get("size", t["size"])
        mp.inputs["Scale"].default_value = (k, k * s.get("vscale", 1.0), 1)
        L.new(uv.outputs[0], mp.inputs[0])
        im = {}
        for c in "DNR":
            if c in t:
                e = N.new("ShaderNodeTexImage")
                e.image = bpy.data.images.load(os.path.join(ROOT, t[c]), check_existing=True)
                if c != "D":
                    e.image.colorspace_settings.name = "Non-Color"
                L.new(mp.outputs[0], e.inputs[0])
                im[c] = e
        col = im["D"].outputs[0]
        if s.get("desat"):
            h = N.new("ShaderNodeHueSaturation")
            h.inputs["Saturation"].default_value = 1 - s["desat"]
            L.new(col, h.inputs["Color"])
            col = h.outputs[0]
        col = mix("MULTIPLY", col, tint)
        if "N" in im:
            nm = N.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = s.get("bump", 1.0)
            L.new(im["N"].outputs[0], nm.inputs["Color"])
            L.new(nm.outputs[0], b.inputs["Normal"])
        if "R" in im:
            sr = N.new("ShaderNodeSeparateColor")
            L.new(im["R"].outputs[0], sr.inputs[0])
            mu = N.new("ShaderNodeMath")
            mu.operation = "MULTIPLY"
            mu.inputs[1].default_value = s.get("rough", 1.0)
            L.new(sr.outputs[1], mu.inputs[0])
            L.new(mu.outputs[0], b.inputs["Roughness"])
    else:
        rgb = N.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = (*tint, 1)
        col = rgb.outputs[0]
        b.inputs["Roughness"].default_value = s.get("rough", 0.6)
    inv = [N.new("ShaderNodeMath") for _ in range(2)]
    for i, x in enumerate(inv):
        x.operation = "SUBTRACT"
        x.inputs[0].default_value = 1
        L.new(sep.outputs[1 + i], x.inputs[1])
    col = mix("MIX", col, s.get("growth", [0.05, 0.09, 0.02]), inv[0].outputs[0])
    col = mix("MIX", col, s.get("wear", [0.4, 0.38, 0.34]), inv[1].outputs[0])
    ao = N.new("ShaderNodeCombineColor")
    for i in range(3):
        L.new(sep.outputs[0], ao.inputs[i])
    col = mix("MULTIPLY", col, ao.outputs[0], 0.8)
    L.new(col, b.inputs["Base Color"])
    if s.get("alpha") and s.get("set"):
        L.new(im["D"].outputs[1], b.inputs["Alpha"])
    return m


def flat(name, c, r, a=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = r
    b.inputs["Alpha"].default_value = a
    if a < 1:
        m.surface_render_method = "BLENDED"
    return m


WATER = ("kraken", "tentacle", "galleon", "wreck", "electra", "shark", "turtle", "duck", "catalina", "foam", "arch", "bottle")
for spec in argv[1:] or [os.path.splitext(os.path.basename(f))[0] for f in sorted(glob.glob(SRC + "/*.fbx"))]:
    w = spec.split(":")
    name, az, el, zoom = w[0], float(w[1]) if len(w) > 1 else 25, float(w[2]) if len(w) > 2 else 20, float(w[3]) if len(w) > 3 else 1.0
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, name + ".fbx"), colors_type="LINEAR")
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in [o for o in bpy.context.scene.objects if o.name.startswith("UCX_")]:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        for i, ms in enumerate(o.material_slots):
            o.material_slots[i].material = material(ms.material.name.split(".")[0])
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
    ext = max(hi - lo)
    wet = any(k in name for k in WATER)
    bpy.ops.mesh.primitive_plane_add(size=ext * 14, location=(0, 0, 0))
    bpy.context.object.data.materials.append(flat("w", (0.02, 0.16, 0.2), 0.1, 0.8) if wet else flat("g", (0.09, 0.13, 0.04), 0.9))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=1.8, location=(hi.x + 0.8, (lo.y + hi.y) / 2, 0.9))
    bpy.context.object.data.materials.append(flat("p", (0.8, 0.2, 0.03), 0.6))
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(42), math.radians(8), math.radians(az + 50)))
    bpy.context.object.data.energy = 4.5
    bpy.context.object.data.angle = 0.01
    wd = bpy.data.worlds.new("w")
    bpy.context.scene.world = wd
    wd.use_nodes = True
    bg = next(n for n in wd.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.5, 0.65, 0.9, 1)
    bg.inputs[1].default_value = 0.8
    c = (lo + hi) / 2
    if wet:
        c.z = max(c.z, 0)
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    bpy.ops.object.camera_add(location=c + d * ((hi - lo).length / 2) / math.sin(math.radians(20)) * 0.85 / zoom)
    cam = bpy.context.object
    cam.data.angle = math.radians(40)
    cam.data.clip_end = 5000
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = "AgX"
    sc.render.filepath = os.path.join(DST, f"{name}_{int(az)}.png")
    bpy.ops.render.render(write_still=True)
    print("PREVIEW", name, [round(x, 1) for x in lo], [round(x, 1) for x in hi], flush=True)
