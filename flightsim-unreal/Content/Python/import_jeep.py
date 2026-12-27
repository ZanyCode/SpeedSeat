"""Imports the jeep and the props of its course (Tools/build_jeep.py -> Tools/out/jeep) and makes their materials.

    python Tools/make_jeep_textures.py
    blender -b -P Tools/build_jeep.py
    UnrealEditor-Cmd.exe SpeedSeatFlight.uproject -ExecutePythonScript=Content/Python/import_jeep.py

Needs the ground textures build_level.py has imported, touches neither the level nor any existing asset: the course itself
is built by AJeepCourse when the game starts. Everything goes to /Game/Flight/Jeep/Kit.
The helpers for materials are those of build_level.py. SSF_QUIT=1 closes the editor.
"""
import glob
import os
import time
import traceback

import unreal

import build_level as B

DEST = "/Game/Flight/Jeep/Kit"
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "out", "jeep")
MEL, EAL, AT, P = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
MUL, ADD, SUB = unreal.MaterialExpressionMultiply, unreal.MaterialExpressionAdd, unreal.MaterialExpressionSubtract
C1, C2, C3, C4 = (getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{k}") for k in range(1, 5))

LODS = {   # share of the triangles and screen size of LOD 0, 1, 2, ...
    "Body": ((0.58, 1.0), (0.30, 0.38), (0.10, 0.14), (0.03, 0.05)), "Wheel": ((0.62, 1.0), (0.34, 0.16), (0.10, 0.06), (0.03, 0.02)),
    "Driver": ((0.62, 1.0), (0.30, 0.16), (0.08, 0.05)), "Hand": ((0.75, 1.0), (0.25, 0.05)), "Steering": ((0.80, 1.0), (0.25, 0.10)),
    "Forearm": ((1.0, 1.0), (0.25, 0.05)), "UpperArm": ((1.0, 1.0), (0.25, 0.05)), "Lamps": ((1.0, 1.0), (0.25, 0.20)),
    "Axle": ((1.0, 1.0), (0.25, 0.15)), "Spring": ((1.0, 1.0), (0.20, 0.10)),
    "Gate": ((1.0, 1.0), (0.35, 0.30), (0.10, 0.08)), "TyreStack": ((1.0, 1.0), (0.30, 0.10), (0.08, 0.03)), "Arrow": ((1.0, 1.0), (0.30, 0.10)),
}


def log(s):
    unreal.log_warning("[build_level] jeep: " + s)


def import_file(path, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = path, DEST
    t.automated = t.replace_existing = t.save = True
    t.options = options
    AT.import_asset_tasks([t])
    return unreal.load_asset(f"{DEST}/{os.path.splitext(os.path.basename(path))[0]}")


def picture(name, linear=False, normal=False, clamp=""):
    t = import_file(os.path.join(SRC, name + ".png"))
    if normal:
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    if linear or normal:
        t.set_editor_property("srgb", False)
    for ax in clamp:
        t.set_editor_property("address_" + ax, unreal.TextureAddress.TA_CLAMP)
    EAL.save_loaded_asset(t)
    return t


def material(name):
    return AT.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())


def done(m):
    B.finish(m)
    return m


def code(m, out, text, x, y, **inputs):
    """a few lines of HLSL; inputs: expression or (expression, pin)"""
    e = B.expr(m, unreal.MaterialExpressionCustom, x, y)
    e.set_editor_property("code", text)
    e.set_editor_property("output_type", out)
    pins = []
    for k in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", k)
        pins.append(pin)
    e.set_editor_property("inputs", pins)
    for k, v in inputs.items():
        src, pin = v if isinstance(v, tuple) else (v, "")
        if not MEL.connect_material_expressions(src, pin, e, k):
            raise RuntimeError(f"{m.get_name()}: cannot connect {k}")
    return e


def coords(m, channel, x, y, tile=1.0):
    e = B.expr(m, unreal.MaterialExpressionTextureCoordinate, x, y)
    e.set_editor_property("coordinate_index", channel)
    e.set_editor_property("u_tiling", tile)
    e.set_editor_property("v_tiling", tile)
    return e


def dusty(name, T, coat=False, normal=None, bump=1.0, wood=False):
    """Vertex colour = colour with baked shade, its alpha = how much dust lies here (the picture decides where exactly);
    second UV = roughness, 1 - metal (Unreal turns v around)."""
    m = material(name)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1200, 0)
    g = B.sample(m, T["T_Jeep_Grunge"], coords(m, 0, -1400, 300), -1200, 300, linear=True)
    d = code(m, C1, "return min(saturate((A * 1.45 + G.r * .75 + G.g * .55 - 1.15) * 1.25), .82);", -900, 300, A=(vc, "A"), G=(g, "RGB"))
    if wood:
        w = B.sample(m, T["T_Jeep_Wood"], coords(m, 0, -1400, 650), -1200, 650)
        base = code(m, C3, "return lerp(C * W * 1.5, float3(.25, .165, .098), D * .8);", -600, 0, C=vc, W=(w, "RGB"), D=d)
    else:
        base = code(m, C3, "return lerp(C, float3(.27, .178, .105) * lerp(.62, 1.25, G.r), D);", -600, 0, C=vc, D=d, G=(g, "RGB"))
    B.out(m, base, P.MP_BASE_COLOR)
    s = coords(m, 1, -1200, 900)
    B.out(m, code(m, C1, "return saturate(max(S.x + (G.g - .5) * .12 + G.b * .10, D));", -600, 300, S=s, G=(g, "RGB"), D=d), P.MP_ROUGHNESS)
    if not wood:
        B.out(m, code(m, C1, "return saturate(1 - S.y) * (1 - D);", -600, 500, S=s, D=d), P.MP_METALLIC)
    B.out(m, code(m, C1, "return .5 * (1 - D * .8);", -600, 600, D=d), P.MP_SPECULAR)
    if normal:
        n = B.sample(m, normal, coords(m, 0, -1400, 1100, 8.0 if name == "M_JeepFabric" else 5.0), -1200, 1100, normal=True)
        B.out(m, code(m, C3, f"return normalize(float3(N.xy * {bump:.2f} * (1 - D * .7), N.z));", -600, 1100, N=(n, "RGB"), D=d), P.MP_NORMAL)
    if coat:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
        B.out(m, code(m, C1, "return saturate(1 - D * 1.3);", -600, 700, D=d), P.MP_CUSTOM_DATA0)
        B.out(m, code(m, C1, "return saturate(.05 + G.g * .10 + G.b * .25 + D * .5);", -600, 800, G=(g, "RGB"), D=d), P.MP_CUSTOM_DATA1)
    return done(m)


def pictures(name, T):
    """dials, plate, lamps, stickers: second UV = roughness, 1 - glow; lamps and dials shine once the lights are on"""
    m = material(name)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("opacity_mask_clip_value", 0.45)
    t = B.sample(m, T["T_Jeep_Atlas"], None, -1200, 0)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1200, 300)
    s = coords(m, 1, -1200, 500)
    B.out(m, B.op(m, MUL, t, vc, -600, 0, "RGB", ""), P.MP_BASE_COLOR)
    B.out(m, t, P.MP_OPACITY_MASK, "A")
    B.out(m, code(m, C1, "return S.x;", -600, 300, S=s), P.MP_ROUGHNESS)
    lamps = B.night_param(m, -1200, 700, "Lamps")
    B.out(m, code(m, C3, "float g = saturate(1 - S.y); return T * g * (.10 + saturate(L) * (g > .5 ? 14.0 : 2.2));", -600, 500, T=(t, "RGB"), S=s, L=lamps), P.MP_EMISSIVE_COLOR)
    return done(m)


def painted(name, T):
    m = material(name)
    m.set_editor_property("two_sided", True)
    t = B.sample(m, T["T_Jeep_Signs"], None, -900, 0)
    B.out(m, B.op(m, MUL, t, B.expr(m, unreal.MaterialExpressionVertexColor, -900, 300), -500, 0, "RGB", ""), P.MP_BASE_COLOR)
    B.out(m, B.const(m, 0.75, -300, 300), P.MP_ROUGHNESS)
    return done(m)


def glass(name, T):
    """clear, with the dust the wipers do not reach"""
    m = material(name)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property("two_sided", True)
    t = B.sample(m, T["T_Jeep_Glass"], None, -900, 0, linear=True)
    fr = B.expr(m, unreal.MaterialExpressionFresnel, -900, 300)
    fr.set_editor_property("exponent", 5.0)
    fr.set_editor_property("base_reflect_fraction", 0.04)
    B.out(m, code(m, C3, "return lerp(float3(.012, .016, .018), float3(.40, .31, .22), saturate(D * 1.4));", -500, 0, D=(t, "R")), P.MP_BASE_COLOR)
    B.out(m, code(m, C1, "return .04 + D * .5;", -500, 150, D=(t, "R")), P.MP_ROUGHNESS)
    B.out(m, code(m, C1, "return saturate(.03 + D * .12 + F * .25);", -500, 300, D=(t, "R"), F=fr), P.MP_OPACITY)
    return done(m)


def mirror(name, T):
    """No second view of the world (too dear): the sky comes from the sky light, the land from a picture around the jeep."""
    m = material(name)
    r = B.expr(m, unreal.MaterialExpressionReflectionVectorWS, -1400, 0)
    uv = code(m, C2, "float3 r = normalize(R); return float2(atan2(r.y, r.x) / 6.2832 * 2, saturate((20 - degrees(asin(r.z))) / 60));", -1200, 0, R=r)
    t = B.sample(m, T["T_Jeep_Mirror"], uv, -1000, 0)
    t.set_editor_property("mip_value_mode", unreal.TextureMipValueMode.TMVM_MIP_LEVEL)
    MEL.connect_material_expressions(B.const(m, 1.0, -1200, 200), "", t, "MipValue")
    B.out(m, code(m, C3, "return .80 * (1 - A);", -500, 0, A=(t, "A")), P.MP_BASE_COLOR)
    B.out(m, B.const(m, 1.0, -500, 100), P.MP_METALLIC)
    B.out(m, B.const(m, 0.05, -500, 200), P.MP_ROUGHNESS)
    B.out(m, code(m, C3, "return T * A * 1.5 * D;", -500, 300, T=(t, "RGB"), A=(t, "A"), D=B.day_factor(m, -900, 400, 0.02)), P.MP_EMISSIVE_COLOR)
    return done(m)


def course(name, T):
    """Vertex colour: R = the track with its ruts, G = boulders, B = heaped earth, A = cover: towards 0 the earth thins out in patches and
    the landscape below shows, whatever it looks like. Second UV: along the track and across it (T_Jeep_Track)."""
    m = material(name)
    wp = B.expr(m, unreal.MaterialExpressionWorldPosition, -2200, 0)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1600, 1500)
    ground = lambda asset: unreal.load_asset(f"/Game/Flight/Textures/{asset}")      # noqa: E731

    def world(asset, tile, y, normal=False):
        return B.sample(m, ground(asset), code(m, C2, f"return P.xy / {tile:.1f};", -1900, y, P=wp), -1600, y, normal=normal)
    ruts = coords(m, 1, -1900, 100)
    td, tn = B.sample(m, T["T_Jeep_Track_D"], ruts, -1600, 100), B.sample(m, T["T_Jeep_Track_N"], ruts, -1600, 300, normal=True)
    soil, soil_n = world("red_laterite_soil_stones_diff_2k", 420.0, 500), world("red_laterite_soil_stones_nor_gl_2k", 420.0, 700, True)
    wide = world("red_laterite_soil_stones_diff_2k", 2630.0, 900)
    rock, rock_n = world("rock_face_03_diff_2k", 500.0, 1100), world("rock_face_03_nor_gl_2k", 500.0, 1300, True)
    # the ruts end in a ragged line: the relief of the picture shifts the border
    mask = code(m, C1, "return smoothstep(.25, .75, V.r + (H - .55) * .9 * (1 - V.r) * V.r * 4);", -1200, 100, V=vc, H=(td, "A"))
    base = code(m, C3, """float grey = dot(S, float3(.3, .6, .1)), big = dot(W, float3(.3, .6, .1));
float3 s = lerp(grey.xxx, S, .40) * lerp(.70, 1.35, saturate(big * 5)) * float3(2.1, 2.2, 1.75);
float3 k = min(K, .46);
float3 t = lerp(dot(k, float3(.3, .6, .1)).xxx, k, .38) * lerp(.72, 1.22, saturate(big * 5)) * float3(1.02, .96, .80);
float3 r = lerp(dot(R, float3(.3, .6, .1)).xxx, R, .3) * float3(.72, .64, .55);
return lerp(lerp(s, t, M), r, V.g);""", -800, 100, S=(soil, "RGB"), W=(wide, "RGB"), K=(td, "RGB"), R=(rock, "RGB"), M=mask, V=vc)
    B.out(m, base, P.MP_BASE_COLOR)
    B.out(m, code(m, C3, "float3 a = lerp(lerp(S, K, M), R, V.g); return normalize(float3(a.xy, max(a.z, .2)));", -800, 500, S=(soil_n, "RGB"), K=(tn, "RGB"), R=(rock_n, "RGB"), M=mask, V=vc), P.MP_NORMAL)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    edge = code(m, C1, "float n = lerp(dot(S, float3(.3, .6, .1)) * 2.2, dot(W, float3(.3, .6, .1)) * 2.2, .55); return saturate((A * 1.9 - .45 - saturate(n)) * 3.0 + .5);", -800, 900,
                S=(soil, "RGB"), W=(wide, "RGB"), A=(vc, "A"))
    # full cover never gets holes
    edge = code(m, C1, "return max(E, saturate(A * 8 - 7));", -600, 900, E=edge, A=(vc, "A"))
    dither = B.expr(m, unreal.MaterialExpressionMaterialFunctionCall, -400, 900)
    dither.set_material_function(unreal.load_asset("/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA"))
    if not MEL.connect_material_expressions(edge, "", dither, "Alpha Threshold"):
        raise RuntimeError("course: cannot connect the dither")
    B.out(m, dither, P.MP_OPACITY_MASK)
    B.out(m, B.const(m, 0.93, -400, 700), P.MP_ROUGHNESS)
    B.out(m, B.const(m, 0.18, -400, 800), P.MP_SPECULAR)
    return done(m)


def stone(name):
    """scattered along the track: a scanned boulder, small, in the colour of the earth"""
    m = material(name)
    root = "/Game/Fab/Megascans/3D/Tundra_Icelandic_Rock_Boulder_Volcanic_Medium_32_yibmaat/Medium/SM_yibmaat_tier_2/Textures/T_yibmaat_2k_"
    t = B.sample(m, unreal.load_asset(root + "B"), None, -900, 0)
    B.out(m, code(m, C3, "return dot(T, float3(.3, .6, .1)) * float3(2.6, 1.95, 1.40) + float3(.05, .03, .015);", -500, 0, T=(t, "RGB")), P.MP_BASE_COLOR)
    B.out(m, B.sample(m, unreal.load_asset(root + "N"), None, -900, 300, normal=True), P.MP_NORMAL, "RGB")
    B.out(m, B.const(m, 0.9, -500, 400), P.MP_ROUGHNESS)
    B.out(m, B.const(m, 0.2, -500, 500), P.MP_SPECULAR)
    return done(m)


def dust(name, T):
    """whirled up earth: unlit (vertex colour), soft where it meets the ground"""
    m = material(name)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    t = B.sample(m, T["T_Jeep_Dust"], None, -900, 0)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -900, 300)
    B.out(m, code(m, C3, "return T * C * 2.0 * D;", -500, 0, T=(t, "RGB"), C=vc, D=B.day_factor(m, -900, 500, 0.02)), P.MP_EMISSIVE_COLOR)
    fade = B.expr(m, unreal.MaterialExpressionDepthFade, -300, 300)
    fade.set_editor_property("fade_distance_default", 45.0)
    MEL.connect_material_expressions(B.op(m, MUL, t, vc, -500, 300, "A", "A"), "", fade, "Opacity")
    B.out(m, fade, P.MP_OPACITY)
    return done(m)


def tyre_track(name, T):
    """multiplies the ground, so sun and shadow stay right; moved a little towards the eye so that it never sinks in"""
    m = material(name)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MODULATE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    t = B.sample(m, T["T_Jeep_TyreTrack"], None, -900, 0, linear=True)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -900, 300)
    B.out(m, code(m, C3, "return lerp(1, T * 2 * float3(1.02, 1, .97), saturate(A * B));", -500, 0, T=(t, "RGB"), A=(t, "A"), B=(vc, "A")), P.MP_EMISSIVE_COLOR)
    wp, cam = B.expr(m, unreal.MaterialExpressionWorldPosition, -900, 600), B.expr(m, unreal.MaterialExpressionCameraPositionWS, -900, 750)
    B.out(m, code(m, C3, "float3 d = C - P; float l = length(d); return d / max(l, 1) * min(l * .012, 14);", -500, 600, P=wp, C=cam), P.MP_WORLD_POSITION_OFFSET)
    return done(m)


ERRORS = []


def attempt(make, name, *a, **k):
    """one broken material does not hide the errors of the next ones"""
    try:
        return make(name, *a, **k)
    except Exception:  # noqa: BLE001
        ERRORS.append(name)
        unreal.log_error(f"[jeep] {name}: " + traceback.format_exc())


def clear(limit=300):
    """removes the last import; an editor that is open keeps files it has read, so let go of them first and try again"""
    t0 = time.time()
    while True:
        old = [str(a) for a in EAL.list_assets(DEST)] if EAL.does_directory_exist(DEST) else []
        if not old or time.time() - t0 > limit:
            return old
        for a in old:
            unreal.load_asset(a)
        try:
            unreal.IslandBuilderLibrary.release_asset_files()
        except AttributeError:
            pass
        EAL.delete_directory(DEST)
        unreal.SystemLibrary.collect_garbage()
        if [a for a in EAL.list_assets(DEST)]:
            time.sleep(5)


def main():
    # from scratch: emptying the materials of an earlier run crashes the 5.9 editor
    left = clear()
    if left:
        raise RuntimeError(f"another program keeps these open, nothing was imported: {left}")
    T = {n: picture(n, **k) for n, k in {
        "T_Jeep_Atlas": {}, "T_Jeep_Grunge": dict(linear=True), "T_Jeep_Fabric_N": dict(normal=True), "T_Jeep_Plastic_N": dict(normal=True), "T_Jeep_Wood": {},
        "T_Jeep_Track_D": dict(clamp="y"), "T_Jeep_Track_N": dict(normal=True, clamp="y"), "T_Jeep_Dust": dict(clamp="xy"), "T_Jeep_TyreTrack": dict(linear=True, clamp="x"),
        "T_Jeep_Signs": dict(clamp="xy"), "T_Jeep_Mirror": dict(clamp="y"), "T_Jeep_Glass": dict(linear=True, clamp="xy")}.items()}
    slots = {
        "M_JeepPaint": attempt(dusty, "M_JeepPaint", T, coat=True), "M_JeepParts": attempt(dusty, "M_JeepParts", T, normal=T["T_Jeep_Plastic_N"], bump=0.25),
        "M_JeepFabric": attempt(dusty, "M_JeepFabric", T, normal=T["T_Jeep_Fabric_N"], bump=0.9), "M_JeepWood": attempt(dusty, "M_JeepWood", T, wood=True),
        "M_JeepAtlas": attempt(pictures, "M_JeepAtlas", T), "M_JeepSigns": attempt(painted, "M_JeepSigns", T), "M_JeepGlass": attempt(glass, "M_JeepGlass", T), "M_JeepMirror": attempt(mirror, "M_JeepMirror", T),
    }
    attempt(course, "M_JeepCourse", T)
    attempt(stone, "M_JeepStone")
    attempt(dust, "M_JeepDust", T)
    attempt(tyre_track, "M_JeepTyreTrack", T)
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    files = sorted(glob.glob(os.path.join(SRC, "SM_Jeep_*.fbx")))
    n = 0
    for f in files:
        o = unreal.FbxImportUI()
        o.import_materials = o.import_textures = o.import_as_skeletal = False
        d = o.static_mesh_import_data
        d.combine_meshes = True
        d.generate_lightmap_u_vs = d.auto_generate_collision = False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        mesh = import_file(f, o)
        name = os.path.splitext(os.path.basename(f))[0]
        if not mesh:
            unreal.log_error(f"[jeep] {name} was not imported")
            continue
        for i, sm in enumerate(mesh.static_materials):
            key = str(sm.material_slot_name).split(".")[0]
            if slots.get(key):
                mesh.set_material(i, slots[key])
            else:
                unreal.log_error(f"[jeep] {name}: no material for slot {key}")
        steps = LODS.get(name.replace("SM_Jeep_", ""))
        if steps:
            r = unreal.StaticMeshReductionOptions()
            r.auto_compute_lod_screen_size = False
            r.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in steps]
            sme.set_lods(mesh, r)
        EAL.save_loaded_asset(mesh)
        b = mesh.get_bounding_box()
        log(f"{name} {[mesh.get_num_triangles(k) for k in range(mesh.get_num_lods())]} triangles, {len(mesh.static_materials)} materials, min {[round(v) for v in b.min.to_tuple()]} max {[round(v) for v in b.max.to_tuple()]}")
        n += 1
    log(f"DONE {n} of {len(files)} parts" + (", FAILED: " + ", ".join(ERRORS) if ERRORS else ""))


try:
    main()
except Exception:  # noqa: BLE001
    unreal.log_error("[jeep] FAILED: " + traceback.format_exc())
if os.environ.get("SSF_QUIT") == "1":
    unreal.SystemLibrary.quit_editor()
