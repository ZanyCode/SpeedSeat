"""Imports the jeep and the props of its course (Tools/build_jeep.py -> Tools/out/jeep) and makes their materials.

    python Tools/make_jeep_textures.py
    blender -b -P Tools/build_jeep.py
    UnrealEditor-Cmd.exe SpeedSeatFlight.uproject -ExecutePythonScript=Content/Python/import_jeep.py

Needs the ground textures build_level.py has imported, touches neither the level nor any existing asset: the course itself
is built by AJeepCourse when the game starts. Everything goes to /Game/Flight/Jeep. SSF_QUIT=1 closes the editor.
"""
import glob
import os
import traceback

import unreal

DEST = "/Game/Flight/Jeep"
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "out", "jeep")
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
MP = unreal.MaterialProperty


def log(s):
    unreal.log_warning("[jeep] " + s)


def import_file(path, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = path, DEST
    t.automated = t.replace_existing = t.save = True
    t.options = options
    AT.import_asset_tasks([t])
    return unreal.load_asset(f"{DEST}/{os.path.splitext(os.path.basename(path))[0]}")


def material(name):
    return AT.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())


def finish(m):
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def num(m, v, y=0):
    if isinstance(v, tuple):
        e = MEL.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, y)
        e.set_editor_property("constant", unreal.LinearColor(v[0], v[1], v[2], 1))
    else:
        e = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -400, y)
        e.set_editor_property("r", v)
    return e


def node(m, cls, x, y, **inputs):
    e = MEL.create_material_expression(m, cls, x, y)
    for k, v in inputs.items():
        src, pin = v if isinstance(v, tuple) else (v, "")
        if not MEL.connect_material_expressions(src, pin, e, k):
            raise RuntimeError(f"{m.get_name()}: cannot connect {cls.__name__}.{k}")
    return e


def simple(name, color, rough=0.5, metal=0.0, emit=0.0, texture=None):
    m = material(name)
    if texture:
        t = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -500, 0)
        t.set_editor_property("texture", texture)
        MEL.connect_material_property(t, "RGB", MP.MP_BASE_COLOR)
        if emit:
            MEL.connect_material_property(node(m, unreal.MaterialExpressionMultiply, -200, 300, A=(t, "RGB"), B=num(m, emit, 380)), "", MP.MP_EMISSIVE_COLOR)
    else:
        MEL.connect_material_property(num(m, color), "", MP.MP_BASE_COLOR)
        if emit:
            MEL.connect_material_property(num(m, tuple(c * emit for c in color), 300), "", MP.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(num(m, rough, 100), "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(num(m, metal, 200), "", MP.MP_METALLIC)
    return finish(m)


def glass(name):
    m = material(name)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property("two_sided", True)
    MEL.connect_material_property(num(m, (0.02, 0.03, 0.035)), "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(num(m, 0.04, 100), "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(num(m, 0.06, 200), "", MP.MP_OPACITY)
    return finish(m)


def course(name):
    """Vertex colour: R = packed earth of the track, G = boulders, B = heaped earth, A = cover:
    towards 0 the earth thins out in patches and the landscape below shows, whatever it looks like."""
    m = material(name)
    wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -2200, 0)
    xy = node(m, unreal.MaterialExpressionComponentMask, -2050, 0, **{"": wp})
    xy.set_editor_property("r", True)
    xy.set_editor_property("g", True)
    xy.set_editor_property("b", False)
    xy.set_editor_property("a", False)
    vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, -1200, 900)

    def tex(asset, tile, y, normal=False):
        t = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -1500, y)
        t.set_editor_property("texture", unreal.load_asset(f"/Game/Flight/Textures/{asset}"))
        if normal:
            t.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MEL.connect_material_expressions(node(m, unreal.MaterialExpressionDivide, -1800, y, A=xy, B=num(m, float(tile), y + 50)), "", t, "UVs")
        return t

    def tint(t, c, grey, y):
        d = node(m, unreal.MaterialExpressionDesaturation, -1200, y, **{"": t if isinstance(t, tuple) else (t, "RGB"), "Fraction": num(m, grey, y + 60)})
        return node(m, unreal.MaterialExpressionMultiply, -1000, y, A=d, B=num(m, c, y + 90))

    def mix(a, b, chan, x, y):
        return node(m, unreal.MaterialExpressionLinearInterpolate, x, y, A=a, B=b, Alpha=(vc, chan))

    soil = tint(tex("forest_ground_04_diff_2k", 400, 200), (1.10, 0.76, 0.50), 0.65, 200)
    # two scales of the same texture hide the tiling of the long straights
    sand = tint((node(m, unreal.MaterialExpressionLinearInterpolate, -1350, 430, A=(tex("coast_sand_01_diff_2k", 330, 400), "RGB"),
                     B=(tex("coast_sand_01_diff_2k", 1730, 560), "RGB"), Alpha=num(m, 0.5, 620)), ""), (0.86, 0.56, 0.34), 0.45, 420)
    rock = tint(tex("rock_face_03_diff_2k", 500, 700), (0.62, 0.58, 0.52), 0.75, 700)
    base = mix(mix(soil, sand, "R", -500, 200), rock, "G", -300, 300)
    MEL.connect_material_property(base, "", MP.MP_BASE_COLOR)
    n1, n2, n3 = (tex(a, s, y, True) for a, s, y in (("forest_ground_04_nor_gl_2k", 400, 1000), ("coast_sand_01_nor_gl_2k", 330, 1200), ("rock_face_03_nor_gl_2k", 500, 1400)))
    # the textures are made for OpenGL (green up); world X / Y projection on a mesh without tangents: only the relief matters
    MEL.connect_material_property(mix(mix((n1, "RGB"), (n2, "RGB"), "R", -500, 1000), (n3, "RGB"), "G", -300, 1100), "", MP.MP_NORMAL)
    # edge: 1.7 * cover - 0.7 * patches, dithered
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    patches = node(m, unreal.MaterialExpressionSaturate, -900, 1750, **{"": node(m, unreal.MaterialExpressionMultiply, -1050, 1750, A=(tex("coast_sand_01_diff_2k", 610, 1750), "R"), B=num(m, 1.6, 1800))})
    edge = node(m, unreal.MaterialExpressionSubtract, -700, 1750, A=node(m, unreal.MaterialExpressionMultiply, -850, 1650, A=(vc, "A"), B=num(m, 1.7, 1700)),
                B=node(m, unreal.MaterialExpressionMultiply, -800, 1850, A=patches, B=num(m, 0.7, 1900)))
    dither = MEL.create_material_expression(m, unreal.MaterialExpressionMaterialFunctionCall, -500, 1750)
    dither.set_material_function(unreal.load_asset("/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA"))
    if not MEL.connect_material_expressions(node(m, unreal.MaterialExpressionSaturate, -600, 1750, **{"": edge}), "", dither, "Alpha Threshold"):
        raise RuntimeError("course: cannot connect the dither")
    MEL.connect_material_property(dither, "", MP.MP_OPACITY_MASK)
    MEL.connect_material_property(num(m, 0.92, 1500), "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(num(m, 0.2, 1600), "", MP.MP_SPECULAR)
    return finish(m)


def main():
    # from scratch: emptying the materials of an earlier run crashes the 5.9 editor
    if EAL.does_directory_exist(DEST):
        EAL.delete_directory(DEST)
    t = {n: import_file(os.path.join(SRC, n + ".png")) for n in ("T_Jeep_Dials", "T_Jeep_Signs")}
    slots = {
        "M_JeepPaint": simple("M_JeepPaint", (0.62, 0.22, 0.03), 0.35),
        "M_JeepBlack": simple("M_JeepBlack", (0.02, 0.02, 0.021), 0.7),
        "M_JeepSteel": simple("M_JeepSteel", (0.45, 0.45, 0.44), 0.4, 1.0),
        "M_JeepRubber": simple("M_JeepRubber", (0.022, 0.022, 0.022), 0.9),
        "M_JeepSeat": simple("M_JeepSeat", (0.10, 0.075, 0.05), 0.8),
        "M_JeepGlass": glass("M_JeepGlass"),
        "M_JeepHead": simple("M_JeepHead", (1.0, 0.95, 0.85), 0.2, emit=2.0),
        "M_JeepTail": simple("M_JeepTail", (0.6, 0.02, 0.015), 0.35, emit=0.1),
        "M_JeepAmber": simple("M_JeepAmber", (0.9, 0.3, 0.02), 0.3),
        "M_JeepShirt": simple("M_JeepShirt", (0.10, 0.22, 0.38), 0.9),
        "M_JeepTrousers": simple("M_JeepTrousers", (0.16, 0.13, 0.09), 0.9),
        "M_JeepSkin": simple("M_JeepSkin", (0.50, 0.30, 0.20), 0.6),
        "M_JeepHat": simple("M_JeepHat", (0.55, 0.47, 0.32), 0.9),
        "M_JeepNeedle": simple("M_JeepNeedle", (0.95, 0.25, 0.04), 0.4, emit=0.5),
        "M_JeepWood": simple("M_JeepWood", (0.30, 0.20, 0.11), 0.85),
        "M_JeepTyreWhite": simple("M_JeepTyreWhite", (0.75, 0.74, 0.70), 0.7),
        "M_JeepDials": simple("M_JeepDials", None, 0.5, emit=0.25, texture=t["T_Jeep_Dials"]),
        "M_JeepSigns": simple("M_JeepSigns", None, 0.6, texture=t["T_Jeep_Signs"]),
    }
    course("M_JeepCourse")
    files = sorted(glob.glob(os.path.join(SRC, "SM_Jeep_*.fbx")))
    done = 0
    for f in files:
        o = unreal.FbxImportUI()
        o.import_materials = o.import_textures = o.import_as_skeletal = False
        d = o.static_mesh_import_data
        d.combine_meshes = True
        d.generate_lightmap_u_vs = d.auto_generate_collision = False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        mesh = import_file(f, o)
        name = os.path.splitext(os.path.basename(f))[0]
        if not mesh:
            unreal.log_error(f"[jeep] {name} was not imported")
            continue
        for i, sm in enumerate(mesh.static_materials):
            key = str(sm.material_slot_name).split(".")[0]
            if key in slots:
                mesh.set_material(i, slots[key])
            else:
                unreal.log_error(f"[jeep] {name}: no material for slot {key}")
        EAL.save_loaded_asset(mesh)
        b = mesh.get_bounding_box()
        log(f"{name} min {[round(v) for v in b.min.to_tuple()]} max {[round(v) for v in b.max.to_tuple()]}")
        done += 1
    log(f"DONE {done} of {len(files)} parts")


try:
    main()
except Exception:  # noqa: BLE001
    unreal.log_error("[jeep] FAILED: " + traceback.format_exc())
if os.environ.get("SSF_QUIT") == "1":
    unreal.SystemLibrary.quit_editor()
