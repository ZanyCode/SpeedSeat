"""Preview renders of the easter-egg / life FBX files for the content review (Blender, Eevee, daylight).

Run:  blender -b -P Tools/preview_eggs.py -- <out_png_dir> [name ...]
Imports Tools/out/eggs/*.fbx (and Tools/out/life/*.fbx), colours the slots like the game does (places.py colour tables +
Tools/out/eggs/egg_colors.json for new slots), puts a 1.8 m figure next to the model and renders a 3/4 view.
Headless Linux needs EGL (libegl1 + mesa); set EGL_PLATFORM=surfaceless.
"""
import ast
import glob
import json
import math
import os
import re
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DST = argv[0] if argv else os.path.join(HERE, "out", "preview")
ONLY = set(argv[1:])
os.makedirs(DST, exist_ok=True)

# ---- colour tables from places.py (read-only, parsed, the file imports unreal) ----
src = open(os.path.join(ROOT, "Content", "Python", "places.py"), encoding="utf-8").read()
COL, EMI = {}, {}
for name in ("FIXED", "EGG_COLORS"):
    m = re.search(rf"^{name} = (\{{.*?\n\}})", src, re.S | re.M)
    if m:
        COL.update(ast.literal_eval(m.group(1)))
for name in ("EGG_EMISSIVE", "EMISSIVE"):
    m = re.search(rf"^{name} = (\{{.*?\}})\n", src, re.S | re.M)
    if m:
        EMI.update(ast.literal_eval(m.group(1)))
m = re.search(r"LIFE_COL = (\{.*?\})\n", src, re.S)
if m:
    COL.update(ast.literal_eval(m.group(1)))
for js in glob.glob(os.path.join(HERE, "out", "*", "egg_colors.json")):
    d = json.load(open(js))
    for k, v in d.get("colors", {}).items():
        COL[k] = (tuple(v[0]), v[1])
    for k, v in d.get("emissive", {}).items():
        EMI[k] = tuple(v)

WATER = {"egg_galleon", "egg_wreck", "egg_catalina", "egg_duck", "egg_kraken_head", "egg_turtle", "egg_sea_arch", "egg_shark_fin",
         "egg_bottle", "egg_tentacle", "egg_tentacle_boat"}
UNDERWATER = {"egg_catalina"}
# camera overrides: centre, radius, azimuth, elevation (letters face -X; the UFO beam would dwarf the saucer)
VIEW = {"egg_letters": ((0, 0, 14), 70, 200, 12), "egg_ufo": ((0, 0, -18), 50, 35, 8)}


def material(slot):
    m = bpy.data.materials.new("P_" + slot)
    m.use_backface_culling = bool(os.environ.get("BFC"))
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if slot in EMI:
        c = EMI[slot]
        bsdf.inputs["Base Color"].default_value = (*c, 1)
        bsdf.inputs["Emission Color"].default_value = (*c, 1)
        bsdf.inputs["Emission Strength"].default_value = 2.5
        if "Beam" in slot:
            bsdf.inputs["Alpha"].default_value = 0.25
            m.surface_render_method = "BLENDED"
    else:
        c, r = COL.get(slot, ((1.0, 0.0, 1.0), 0.5))     # magenta = slot without a colour in the game
        bsdf.inputs["Base Color"].default_value = (*c, 1)
        bsdf.inputs["Roughness"].default_value = r
        if slot in ("M_UfoMetal", "M_Aluminium", "M_Metal"):
            bsdf.inputs["Metallic"].default_value = 1.0
        if "Glass" in slot or slot == "M_UfoDome":
            bsdf.inputs["Alpha"].default_value = 0.55
            m.surface_render_method = "BLENDED"
    return m


def simple_mat(name, col, rough=0.6, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


def figure(x, y, z):
    """1.8 m reference figure (orange, so it stands out)."""
    mt = simple_mat("figure", (0.95, 0.35, 0.05), 0.6)
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(radius=0.16, depth=0.85, location=(x, y, z + 0.425))
    parts.append(bpy.context.object)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=0.62, location=(x, y, z + 1.17))
    parts.append(bpy.context.object)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(x, y, z + 1.68))
    parts.append(bpy.context.object)
    for p in parts:
        p.data.materials.append(mt)


def render(path, name):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    bpy.ops.import_scene.fbx(filepath=path)
    if name.endswith("_body"):      # birds: show the body with both wings (the game mirrors the wing with scale Y = -1)
        wp = path.replace("_body.fbx", "_wing.fbx")
        for sy in (1, -1):
            bpy.ops.import_scene.fbx(filepath=wp)
            for o in bpy.context.selected_objects:
                o.scale.y *= sy
                o.rotation_euler.x += math.radians(12) * sy
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    lo = Vector((1e9, 1e9, 1e9))
    hi = -lo
    for o in obs:
        for i, ms in enumerate(o.material_slots):
            slot = ms.material.name.split(".")[0] if ms.material else "M_None"
            o.material_slots[i].material = material(slot)
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector(map(min, lo, w))
            hi = Vector(map(max, hi, w))
    size = hi - lo
    ext = max(size.x, size.y, size.z, 2.0)
    # ground / water
    water = name in WATER
    wz = lo.z + 3.6 if name in UNDERWATER else 0.0
    bpy.ops.mesh.primitive_plane_add(size=ext * 12, location=((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, wz if water else lo.z))
    g = bpy.context.object
    g.data.materials.append(simple_mat("water", (0.05, 0.45, 0.5), 0.08, 0.55) if water else simple_mat("ground", (0.55, 0.5, 0.4), 0.9))
    if water:
        bpy.ops.mesh.primitive_plane_add(size=ext * 12, location=((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + 0.6 if name in UNDERWATER else min(lo.z, 0) - 0.5))
        bpy.context.object.data.materials.append(simple_mat("seabed", (0.75, 0.7, 0.55), 0.9))
    fz = 0.0 if water and lo.z < 0 else lo.z
    if name in UNDERWATER:
        fz = lo.z + 0.6
    if ext > 4.0:
        figure(hi.x + 1.0, hi.y + 1.0, fz)
    # sun + sky
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(40), math.radians(10), math.radians(-30)))
    bpy.context.object.data.energy = 4.0
    bpy.context.object.data.angle = math.radians(2)
    w = bpy.context.scene.world or bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.7, 0.9, 1)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    # camera: 3/4 from front-left, above
    c = (lo + hi) / 2
    radius = (hi - lo).length / 2 + 1.0
    az, el = math.radians(35), math.radians(22)
    if name in VIEW:
        cc, radius, azd, eld = VIEW[name]
        c, az, el = Vector(cc), math.radians(azd), math.radians(eld)
    d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    fov = math.radians(40)
    dist = radius / math.sin(fov / 2) * 0.95
    bpy.ops.object.camera_add(location=c + d * dist)
    cam = bpy.context.object
    cam.data.angle = fov
    cam.data.clip_end = dist * 20
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.eevee.taa_render_samples = 16
    sc.view_settings.view_transform = "AgX"
    sc.render.filepath = os.path.join(DST, name + ".png")
    bpy.ops.render.render(write_still=True)
    return size


sizes = {}
for path in sorted(glob.glob(os.path.join(HERE, "out", "eggs", "*.fbx")) + glob.glob(os.path.join(HERE, "out", "life", "*.fbx"))):
    name = os.path.splitext(os.path.basename(path))[0]
    if name.endswith("_wing"):
        continue
    if ONLY and name not in ONLY:
        continue
    s = render(path, name)
    sizes[name] = [round(s.x, 1), round(s.y, 1), round(s.z, 1)]
    print("PREVIEW", name, sizes[name])
json.dump(sizes, open(os.path.join(DST, "sizes.json"), "w"), indent=1)
print("PREVIEW_DONE")
