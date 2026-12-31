"""Imports the vehicles of the military island (Tools/build_fort_vehicles.py -> Tools/out/fort_vehicles) and makes their materials.

    python Tools/make_fort_vehicle_textures.py
    blender -b -P Tools/build_fort_vehicles.py
    python Tools/dev/ssf.py py Content/Python/import_fort_vehicles.py [ONLY=Launcher,Rocket] [MATS=1]

Everything goes to /Game/Flight/Fort/Vehicles; touches no level. One material for all metal and paint (M_FortMetal), one for cloth, one for
signs and lamps (T_Fort_Atlas), one for glass; each vehicle has an instance with its own pictures of wear and its colours (groups.json).
MATS=1 makes the materials anew, otherwise only when RECIPE changes.
"""
import json
import os
import re
import traceback

import unreal

import build_level as B

DEST = "/Game/Flight/Fort/Vehicles"
PROJ = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
SRC = os.path.join(PROJ, "Tools", "out", "fort_vehicles")
STAMPS = os.path.join(PROJ, "Saved", "import_stamps", "fort_vehicles.json")
MEL, EAL, AT, P = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
C1, C2, C3, C4 = (getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{k}") for k in range(1, 5))
RECIPE = 1
# size in the package: these masks at half their size (big plain bodies, details are real shapes there); patches of camouflage are distances and stay sharp at 512
HALF = re.compile(r"T_Fort_(Sub|Radar|Launcher|TrailerCovered|Boat|LorryFuel|Heli|LauncherWreck)_Mask|T_Fort_Detail_N|.*_Camo")
ONLY = [x for x in os.environ.pop("ONLY", "").split(",") if x]
ERR = []


def log(s):
    unreal.log_warning("[build_level] fort_vehicles: " + s)


def stamps():
    try:
        return json.load(open(STAMPS))
    except (OSError, ValueError):
        return {}


DONE = stamps()


def import_file(path, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = path, DEST
    t.automated = t.replace_existing = t.save = True
    t.options = options
    AT.import_asset_tasks([t])
    return unreal.load_asset(f"{DEST}/{os.path.splitext(os.path.basename(path))[0]}")


def picture(name, kind="colour"):
    """kind: colour, data, normal, grey; imported again only when the file changed"""
    f, p = os.path.join(SRC, name + ".png"), f"{DEST}/{name}"
    if not os.path.exists(f):
        return unreal.load_asset(p) if EAL.does_asset_exist(p) else None
    s = f"{os.path.getmtime(f)} {kind}" + (" bc1" if kind == "data" else "") + (" full" if name.endswith(("_Mask", "_Camo")) else "") + (" half" if HALF.fullmatch(name) else "")
    if EAL.does_asset_exist(p) and DONE.get(name) == s:
        return unreal.load_asset(p)
    t = import_file(f)
    C = unreal.TextureCompressionSettings
    t.set_editor_property("compression_settings", {"normal": C.TC_NORMALMAP, "grey": C.TC_ALPHA}.get(kind, C.TC_DEFAULT))
    t.set_editor_property("srgb", kind == "colour")
    if kind == "data":
        t.set_editor_property("compression_no_alpha", True)         # half the memory
    if name == "T_Fort_Atlas" or kind == "grey" or name.endswith("_Mask"):
        for ax in "xy":
            t.set_editor_property("address_" + ax, unreal.TextureAddress.TA_CLAMP)
    if name.endswith(("_Mask", "_Camo")):
        t.set_editor_property("never_stream", True)                 # streaming goes by UV0 (metres) and would keep an eighth of the size of these
    t.set_editor_property("max_texture_size", (1024 if name.endswith("_Mask") else 512) if HALF.fullmatch(name) else 0)
    EAL.save_loaded_asset(t)
    DONE[name] = s
    return t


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


def param_tex(m, name, texture, uv, x, y, kind):
    e = B.expr(m, unreal.MaterialExpressionTextureSampleParameter2D, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("texture", texture)
    e.set_editor_property("sampler_type", getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))
    MEL.connect_material_expressions(uv, "", e, "UVs")
    return e


def scalar(m, name, v, x, y):
    e = B.expr(m, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", float(v))
    return e


def vector(m, name, v, x, y):
    e = B.expr(m, unreal.MaterialExpressionVectorParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", unreal.LinearColor(*v, 1))
    return e


def plain(name):
    """for the stand-ins"""
    m = AT.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
    B.out(m, B.expr(m, unreal.MaterialExpressionVertexColor, -600, 0), P.MP_BASE_COLOR)
    B.out(m, B.const(m, .8, -400, 200), P.MP_ROUGHNESS)
    B.finish(m)
    return m


SM = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
LAST = {"Boat_Body": 2600, "Submarine": 2000, "Launcher": 2500, "Launcher_Wreck": 2500}                       # triangles of the last step where the usual number is too few


BIG = ("Heli_Body", "Trailer_Covered", "Submarine", "Radar_Body", "Lorry_Tarp", "Boat_Body")          # the first reduced step of these is smaller, to save space


def lod_steps(tris, name=""):
    """checked by Tools/dev/check_fort_lods.py: with fewer triangles the last step loses mirrors, masts and half a boat"""
    s = [(1.0, 1.0)]
    last = 1.0
    a, b = (.65, .6) if "_Load" in name else (.27 if name[7:] in BIG else .38 if "Launcher" in name else .33, .15)                      # loads are small and stand on something: fewer triangles would show
    if re.search("Fly_|Launcher_[ART]", name):                                                   # small to begin with: fewer lose their fins and rails
        a, b = .75, .50
    for k, share, screen in ((1, a, .28), (2, b, .11), (3, 1400 if "_Load" in name else LAST.get(name[7:], 1500 if tris > 9000 else 520) / tris, .02 if "Wheel" in name else .035)):
        share = min(share, last * .6)
        last = share
        if tris * share > 150 or k == 1 and tris > 400:
            s.append((max(share, 220 / tris), screen))
    return s


# whose body a part goes with: both change their detail at the same distance, or one wheel of a row is a smooth disc beside another with bolts and lugs
OWNER = {"Lorry_Wheel": "Lorry_Open", "Car_Wheel": "Car_Body", "Lorry_LoadA": "Lorry_Open", "Lorry_LoadB": "Lorry_Open", "Lorry_LoadC": "Lorry_Open", "Forklift_Fork": "Forklift_Body",
         "Launcher_Table": "Launcher", "Launcher_Arm": "Launcher", "Launcher_Rocket": "Launcher", "Launcher_Wash": "Launcher"}
LARGE = ("Heli_Body", "Heli_Rotor", "Heli_TailRotor", "Submarine", "Boat_Body", "Boat_Lines", "Launcher_Wreck")      # far enough as they are


def distances(q, name):
    """screen sizes where the steps begin (share of the height of the picture; Niedrig switches 1.6 times nearer)"""
    n, part = q.get_num_lods(), name[7:]
    if n < 2 or part in LARGE or part.startswith("Fly_") or part == "Radar_Antenna":
        return
    s = [1.0, .20, .075, .028]
    if part in OWNER:
        k = q.get_bounds().sphere_radius / unreal.load_asset(f"{DEST}/SM_Fort{OWNER[part]}").get_bounds().sphere_radius
        s = [1.0] + [round(x * k, 4) for x in s[1:]]
    if [round(x, 3) for x in SM.get_lod_screen_sizes(q)] != [round(x, 3) for x in s[:n]]:
        SM.set_lod_screen_sizes(q, s[:n])


def mesh(name, slots, info):
    f = os.path.join(SRC, name + ".fbx")
    s = f"{os.path.getmtime(f)} slim5" + ("b" if name[7:] in BIG else "c" if re.search("Fly_|Launcher_[ART]", name) else "")
    p = f"{DEST}/{name}"
    fresh = not (EAL.does_asset_exist(p) and DONE.get(name) == s)
    if fresh:
        o = unreal.FbxImportUI()
        o.import_materials = o.import_textures = o.import_as_skeletal = False
        d = o.static_mesh_import_data
        d.combine_meshes = True
        d.generate_lightmap_u_vs = False
        d.auto_generate_collision = bool(info.get("boxes"))            # off = the import drops the UCX_ bodies too
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        old = unreal.load_asset(p) if EAL.does_asset_exist(p) else None
        if old and sorted(str(x.material_slot_name).split(".")[0] for x in old.static_materials) != sorted(info.get("mats", [])):
            EAL.delete_asset(p)                      # an import over an older mesh keeps its slots
        elif old:
            SM.remove_collisions(old)                # an import adds its bodies to the older ones
        if not import_file(f, o):
            ERR.append(name)
            return
    q = unreal.load_asset(p)
    for i, sm in enumerate(q.static_materials):
        key = str(sm.material_slot_name).split(".")[0]
        if slots.get(key):
            q.set_material(i, slots[key])
        else:
            ERR.append(f"{name}: no material for {key}")
    if fresh:
        r = unreal.StaticMeshReductionOptions()
        r.auto_compute_lod_screen_size = False
        r.reduction_settings = [unreal.StaticMeshReductionSettings(a, b) for a, b in lod_steps(q.get_num_triangles(0), name)]
        SM.set_lods(q, r)
        far = f"{name}_Far"
        if os.path.exists(os.path.join(SRC, far + ".fbx")):                 # lattice: a version of its own instead of a reduced one, which falls into pieces
            wheel = "Wheel" in name                                          # wheels: one reduced step, then the round simple one
            r.reduction_settings = [unreal.StaticMeshReductionSettings(1.0, 1.0)] + ([unreal.StaticMeshReductionSettings(.40, .17)] if wheel else []) + [unreal.StaticMeshReductionSettings(1.0, .045 if wheel else .30)]
            SM.set_lods(q, r)
            f_ = import_file(os.path.join(SRC, far + ".fbx"), o)
            for i, sm in enumerate(f_.static_materials):                     # the slots of the near version are found again by their material
                f_.set_material(i, slots[str(sm.material_slot_name).split(".")[0]])
            if SM.set_lod_from_static_mesh(q, 2 if wheel else 1, unreal.load_asset(f"{DEST}/{far}"), 0, True) < 0:
                ERR.append(far)
            EAL.delete_asset(f"{DEST}/{far}")
        for k in range(q.get_num_lods()):                                # half the indices: the mirrored ones are only a short cut for mirrored vehicles
            bs = SM.get_lod_build_settings(q, k)
            bs.set_editor_property("build_reversed_index_buffer", False)
            SM.set_lod_build_settings(q, k, bs)
        collide(q, info)
        DONE[name] = s
    distances(q, name)
    EAL.save_loaded_asset(q)
    b = q.get_bounding_box()
    log(f"{name} {[q.get_num_triangles(k) for k in range(q.get_num_lods())]} triangles, {len(q.static_materials)} materials, min {[round(v) for v in b.min.to_tuple()]} max {[round(v) for v in b.max.to_tuple()]}")


def collide(q, info):
    """bodies that came with the file (UCX_), none for loose parts, else one box round the whole"""
    n = info.get("boxes")
    if n is None:
        SM.remove_collisions(q)
        SM.add_simple_collisions(q, unreal.ScriptCollisionShapeType.BOX)
    elif not n:
        SM.remove_collisions(q)
    elif SM.get_convex_collision_count(q) + SM.get_simple_collision_count(q) != n:
        ERR.append(f"{q.get_name()}: {SM.get_convex_collision_count(q) + SM.get_simple_collision_count(q)} collision bodies instead of {n}")
    q.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)


def main():
    try:
        G = json.load(open(os.path.join(SRC, "groups.json")))
    except (OSError, ValueError):
        G = {}
    names = sorted(f[:-4] for f in os.listdir(SRC) if f.startswith("SM_") and f.endswith(".fbx") and not f.endswith("_Far.fbx"))
    if ONLY:
        names = [n for n in names if any(re.search(x, n) for x in ONLY)]
    std = None
    if any(n not in G for n in names):
        std = unreal.load_asset(f"{DEST}/M_FortStandin") if EAL.does_asset_exist(f"{DEST}/M_FortStandin") else plain("M_FortStandin")
    if G:
        import importlib
        import fort_vehicle_materials as M
        importlib.reload(M)
        M.make(globals(), G)
    for n in names:
        try:
            info = G.get(n, {"mats": ["M_FortMetal"]})
            mesh(n, {k: std for k in ("M_FortMetal",)} if n not in G else M.slots(n), info)
        except Exception:  # noqa: BLE001
            ERR.append(n)
            unreal.log_error(f"[fort_vehicles] {n}: " + traceback.format_exc())
    os.makedirs(os.path.dirname(STAMPS), exist_ok=True)
    json.dump(DONE, open(STAMPS, "w"), indent=1)
    log(f"DONE {len(names)} parts" + (", FAILED: " + "; ".join(ERR) if ERR else ""))


try:
    main()
except Exception:  # noqa: BLE001
    unreal.log_error("[fort_vehicles] FAILED: " + traceback.format_exc())
