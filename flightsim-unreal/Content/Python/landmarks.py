"""Meshes and materials of the big landmarks (Tools/build_landmarks.py, Tools/landmark_materials.json).

One master material with parameters, one instance per slot: textures (colour, normal, occlusion/roughness/metal), growth and wear from
the vertex colours (R occlusion, G 1 - growth, B 1 - wear), moss on upward faces, and for things in the sea a wet band with algae at
the waterline (z = 0). places.build_eggs() calls load(); a test scene can do the same without the island.
"""
import hashlib
import json
import os

import unreal

import build_level as B

ROOT = B.PROJ
SRC = os.path.join(ROOT, "Tools", "out", "landmarks")
MESHES = "/Game/Flight/Landmarks"
TEX = "/Game/Flight/Textures/Landmarks"
MATS = "/Game/Flight/Materials/Landmarks"
MEL, EAL, AT = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
P = unreal.MaterialProperty


def _stamp_file(name):
    return os.path.join(ROOT, "Saved", "import_stamps", "landmarks_" + name + ".txt")


def _fresh(name, now):
    """True when the asset on disk was made from exactly this"""
    s = _stamp_file(name)
    return os.path.exists(s) and open(s).read() == now


def _save(asset, name, now):
    """remember the source only when the asset really reached the disk (another editor may hold the file: next time again)"""
    s = _stamp_file(name)
    os.makedirs(os.path.dirname(s), exist_ok=True)
    if EAL.save_loaded_asset(asset, False):
        open(s, "w").write(now)
    else:
        if os.path.exists(s):
            os.remove(s)
        B.log(f"landmarks: {name} could not be saved (another editor holds the file?), imported again next time")


def texture(rel, kind, size):
    path = os.path.join(ROOT, rel)
    name = "T_Lm_" + os.path.splitext(os.path.basename(path))[0].replace("T_Lm", "")
    full = f"{TEX}/{name}"
    if not os.path.exists(path):                 # a clone without the downloads uses the committed asset
        return unreal.load_asset(full)
    now = f"{os.path.getmtime(path)} {size} 2"
    if not EAL.does_asset_exist(full) or not _fresh(name, now):
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = path, TEX, name
        t.automated = t.replace_existing = True
        t.save = False
        AT.import_asset_tasks([t])
        a = unreal.load_asset(full)
        if kind == "D":                          # the import takes pale textures for normal maps
            a.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
            a.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
            a.set_editor_property("flip_green_channel", False)
        if kind == "N":
            a.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            a.set_editor_property("flip_green_channel", True)
            a.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
        if kind == "R":
            a.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
            a.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
        a.set_editor_property("srgb", kind == "D")
        a.set_editor_property("max_texture_size", size)
        _save(a, name, now)
    return unreal.load_asset(full)


def _master():
    src = open(__file__, encoding="utf-8").read()
    key = hashlib.md5(src[src.index("def _master"):src.index("def instance")].encode()).hexdigest()[:8]
    full = f"{MATS}/M_Landmark_{key}"
    if EAL.does_asset_exist(full):
        return unreal.load_asset(full)
    m = AT.create_asset(f"M_Landmark_{key}", MATS, unreal.Material, unreal.MaterialFactoryNew())
    E = unreal

    def par(name, v, y):
        if isinstance(v, tuple):
            e = B.expr(m, E.MaterialExpressionVectorParameter, -1600, y)
            e.set_editor_property("default_value", E.LinearColor(*v, 1))
        else:
            e = B.expr(m, E.MaterialExpressionScalarParameter, -1600, y)
            e.set_editor_property("default_value", v)
        e.set_editor_property("parameter_name", name)
        return e

    def tpar(name, asset, uv, kind, y):
        e = B.expr(m, E.MaterialExpressionTextureSampleParameter2D, -1000, y)
        e.set_editor_property("parameter_name", name)
        e.set_editor_property("texture", E.load_asset(asset))
        e.set_editor_property("sampler_type", kind)
        MEL.connect_material_expressions(uv, "", e, "UVs")
        return e
    tc = B.expr(m, E.MaterialExpressionTextureCoordinate, -1800, 0)
    uv = B.hlsl(m, "return UV * float2(1.0, V) / S;", {"UV": tc, "S": par("Size", 1.0, 60), "V": par("VScale", 1.0, 120)}, "FLOAT2", -1300, 0)
    ST = E.MaterialSamplerType
    d = tpar("D", "/Engine/EngineMaterials/DefaultDiffuse", uv, ST.SAMPLERTYPE_COLOR, 0)
    n = tpar("N", "/Engine/EngineMaterials/DefaultNormal", uv, ST.SAMPLERTYPE_NORMAL, 300)
    r = tpar("R", f"{TEX}/T_Lm_mossy_rock_arm_1k", uv, ST.SAMPLERTYPE_MASKS, 600)
    lp = B.expr(m, E.MaterialExpressionLocalPosition, -1600, 900)
    NOISE = E.load_asset("/Game/Flight/Textures/T_CrownNoise")
    nuv = "float3 l = LWCToFloat(L) * 0.01; return float2(l.x + l.z * 0.37, l.y + l.z * 0.71) * %s;"
    noise = B.sample(m, NOISE, B.hlsl(m, nuv % "0.043", {"L": lp}, "FLOAT2", -1300, 900), -1000, 900, linear=True)
    fine = B.sample(m, NOISE, B.hlsl(m, nuv % "0.37", {"L": lp}, "FLOAT2", -1300, 1000), -1000, 1000, linear=True)
    vc = B.expr(m, E.MaterialExpressionVertexColor, -1000, 1100)
    wp = B.expr(m, E.MaterialExpressionWorldPosition, -1000, 1200)
    wn = B.expr(m, E.MaterialExpressionVertexNormalWS, -1000, 1300)
    names = {"UseTex": 1.0, "Desat": 0.0, "Macro": 0.4, "Up": 0.0, "Sea": 0.0, "Rough": 1.0, "Metal": 0.0, "Bump": 1.0, "Wet": 0.0, "Glow": 0.0}
    q = {k: par(k, v, 1400 + 80 * i) for i, (k, v) in enumerate(names.items())}
    q["Tint"], q["Growth"], q["Wear"] = par("Tint", (1.0, 1.0, 1.0), 2300), par("Growth", (0.05, 0.09, 0.02), 2400), par("Wear", (0.4, 0.38, 0.34), 2500)
    # xyz = colour, w = how wet
    col = B.hlsl(m, """float3 c = lerp(1.0, D, UseTex);
float lum = dot(c, float3(0.3, 0.59, 0.11));
c = lerp(c, lum, Desat) * Tint;
c *= lerp(1.0, lerp(0.55, 1.45, saturate((N0.r - 0.25) * 1.8)), Macro);
float detail = saturate(lum * 2.2);
float g = saturate((1.0 - VC.g) * 1.3 + Up * smoothstep(0.35, 0.95, WN.z));
g = smoothstep(0.28, 0.62, g + (N0.r - 0.5) * 0.35 + (N1.r - 0.5) * 0.5 + (0.5 - detail) * 0.35) * step(0.001, (1.0 - VC.g) + Up);
c = lerp(c, Growth * lerp(0.55, 1.6, detail), g * 0.88);
float w = 1.0 - VC.b;
w = smoothstep(0.42, 0.58, w + (N1.r - 0.5) * 1.1) * step(0.02, w);
c = lerp(c, Wear * lerp(0.7, 1.15, detail), w);
float z = LWCToFloat(P).z * 0.01 + (N0.r - 0.5) * 0.55;
float algae = Sea * smoothstep(0.38, 0.02, z), damp = Sea * smoothstep(1.15, 0.30, z);
c = lerp(c, float3(0.030, 0.036, 0.016) * lerp(0.6, 1.5, detail), algae * 0.85);
c *= lerp(1.0, 0.55, damp * (1.0 - algae));
c *= lerp(0.55, 1.0, VC.r);
return float4(c, max(damp, Wet));""", {"D": (d, "RGB"), "N0": (noise, "RGB"), "N1": (fine, "RGB"), "VC": (vc, ""), "WN": wn, "P": wp, **{k: q[k] for k in ("UseTex", "Desat", "Tint", "Macro", "Up", "Growth", "Wear", "Sea", "Wet")}},
                 "FLOAT4", -400, 0)
    B.out(m, B.mask(m, col, "rgb", -100, 0), P.MP_BASE_COLOR)
    rough = B.hlsl(m, "float r = lerp(1.0, R.g, UseTex) * Rough; return clamp(lerp(r, r * 0.42, C.w), 0.06, 1.0);",
                   {"R": (r, "RGB"), "C": col, "UseTex": q["UseTex"], "Rough": q["Rough"]}, "FLOAT1", -100, 300)
    B.out(m, rough, P.MP_ROUGHNESS)
    B.out(m, B.hlsl(m, "return saturate(max(Metal, 0.0) + UseTex * R.b * step(0.0, Metal)) * VC.b;", {"R": (r, "RGB"), "UseTex": q["UseTex"], "Metal": q["Metal"], "VC": vc}, "FLOAT1", -100, 450), P.MP_METALLIC)
    B.out(m, B.hlsl(m, "return VC.r * lerp(1.0, R.r, UseTex);", {"R": (r, "RGB"), "VC": vc, "UseTex": q["UseTex"]}, "FLOAT1", -100, 600), P.MP_AMBIENT_OCCLUSION)
    B.out(m, B.hlsl(m, "return normalize(float3(N.xy * Bump * UseTex, N.z));", {"N": (n, "RGB"), "Bump": q["Bump"], "UseTex": q["UseTex"]}, "FLOAT3", -100, 750), P.MP_NORMAL)
    B.out(m, B.hlsl(m, "return D * Glow;", {"D": B.mask(m, col, "rgb", -300, 900), "Glow": q["Glow"]}, "FLOAT3", -100, 900), P.MP_EMISSIVE_COLOR)
    B.finish(m)
    return m


def instance(slot, s, sets, master):
    name = "MI_Lm_" + slot[2:]
    full = f"{MATS}/{name}"
    now = json.dumps([master.get_name(), s, sets.get(s.get("set"))], sort_keys=True)
    if EAL.does_asset_exist(full) and _fresh(name, now):
        for c in "DNR" if s.get("set") else "":
            if c in sets[s["set"]]:
                texture(sets[s["set"]][c], c, s.get("max", sets[s["set"]].get("max", 2048)))
        return unreal.load_asset(full)
    mi = unreal.load_asset(full) if EAL.does_asset_exist(full) else AT.create_asset(name, MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, master)
    t = sets.get(s.get("set"))
    num = {"UseTex": 1.0 if t else 0.0, "Desat": s.get("desat", 0.0), "Macro": s.get("macro", 0.35 if t else 0.15), "Up": s.get("up", 0.0), "Sea": s.get("sea", 0.0),
           "Rough": s.get("rough", 1.0 if t else 0.6), "Metal": s.get("metal", 0.0 if t and "R" in t else -0.001 if t else 0.0), "Bump": s.get("bump", 1.0), "Wet": s.get("wet", 0.0) * 0.6,
           "Glow": s.get("glow", 0.0), "Size": s.get("size", t["size"] if t else 1.0), "VScale": s.get("vscale", 1.0)}
    for k, v in num.items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in (("Tint", s.get("tint", [1, 1, 1])), ("Growth", s.get("growth", [0.05, 0.09, 0.02])), ("Wear", s.get("wear", [0.4, 0.38, 0.34]))):
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1))
    if t:
        for c in "DNR":
            if c in t:
                MEL.set_material_instance_texture_parameter_value(mi, c, texture(t[c], c, s.get("max", t.get("max", 2048))))
    if s.get("two") or s.get("alpha"):
        o = mi.get_editor_property("base_property_overrides")
        o.set_editor_property("override_two_sided", True)
        o.set_editor_property("two_sided", True)
        if s.get("alpha"):
            o.set_editor_property("override_blend_mode", True)
            o.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        mi.set_editor_property("base_property_overrides", o)
    MEL.update_material_instance(mi)
    _save(mi, name, now)
    return mi


LODS = ((1.0, 1.0), (0.45, 0.45), (0.16, 0.18), (0.04, 0.06))      # share of the triangles, screen size


def import_mesh(path):
    name = os.path.splitext(os.path.basename(path))[0]
    full = f"{MESHES}/{name}"
    now = str(os.path.getmtime(path))
    if EAL.does_asset_exist(full) and _fresh("mesh_" + name, now):
        return unreal.load_asset(full)
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = path, MESHES
    t.automated = t.replace_existing = True
    t.save = False
    o = unreal.FbxImportUI()
    o.import_materials = o.import_textures = o.import_as_skeletal = False
    d = o.static_mesh_import_data
    d.combine_meshes, d.generate_lightmap_u_vs = True, False
    d.auto_generate_collision = b"UCX_" in open(path, "rb").read()          # off = the import also drops the UCX_ bodies
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    t.options = o
    AT.import_asset_tasks([t])
    m = unreal.load_asset(full)
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    tris = m.get_num_triangles(0)
    op = unreal.StaticMeshReductionOptions()
    op.auto_compute_lod_screen_size = False
    op.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in (LODS if tris > 3000 else LODS[:3])]
    sub.set_lods(m, op)
    hulls = sub.get_convex_collision_count(m) + sub.get_simple_collision_count(m)          # UCX_ bodies of the FBX, else the mesh itself
    m.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_DEFAULT if hulls else unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    m.set_editor_property("lod_for_collision", 1)
    _save(m, "mesh_" + name, now)
    B.log(f"landmark {name}: {tris} triangles, {m.get_num_lods()} LODs, {hulls} hulls")
    return m


def egg_material(slot):
    """scanned surface for a slot of the older meshes of build_eggs.py (their UVs are metres / 2), None when it has none"""
    J = _json()
    s = J["eggs"].get(slot)
    if not s:
        return None
    s = dict(s)
    if "set" in s:
        s["size"] = s.get("size", J["sets"][s["set"]]["size"]) / 2.0
    return instance("M_Egg" + slot[2:], s, J["sets"], _master())


def _json():
    J = json.load(open(os.path.join(ROOT, "Tools", "landmark_materials.json"), encoding="utf-8"))
    texture(J["sets"]["stone"]["R"], "R", 2048)
    return J


def load(only=None):
    """{name: StaticMesh} with their materials"""
    J = _json()
    master = _master()
    res, cache = {}, {}
    files = sorted(f for f in os.listdir(SRC) if f.endswith(".fbx")) if os.path.isdir(SRC) else []
    for f in files:
        name = f[:-4]
        if only and name not in only:
            continue
        res[name] = import_mesh(os.path.join(SRC, f))
    if not files:
        for a in EAL.list_assets(MESHES, False):
            res[a.split("/")[-1].split(".")[0]] = unreal.load_asset(a)
    for name, m in res.items():
        changed = False
        for i, sm in enumerate(m.static_materials):
            slot = str(sm.material_slot_name).split(".")[0]
            if slot not in cache:
                if slot not in J["slots"]:
                    B.log(f"landmarks: no material for {slot} ({name})")
                    continue
                cache[slot] = instance(slot, J["slots"][slot], J["sets"], master)
            if m.get_material(i) != cache[slot]:
                m.set_material(i, cache[slot])
                changed = True
        if changed and not EAL.save_loaded_asset(m, False) and os.path.exists(_stamp_file("mesh_" + name)):
            os.remove(_stamp_file("mesh_" + name))
    return res
