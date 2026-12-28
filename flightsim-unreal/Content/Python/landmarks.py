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
    import saving
    if not saving.save(asset):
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
    key = hashlib.md5(src[src.index("def _master"):src.rindex("def instance")].encode()).hexdigest()[:8]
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

    def solid(freq, step, y):
        """noise in all three directions from the flat texture: slices in x/y, another place of the texture for every slice in z (one
        slanted projection drew growth and chipped paint as diagonal strokes over walls)"""
        two = [B.sample(m, NOISE, B.hlsl(m, f"float3 l = LWCToFloat(L) * 0.01; float k = floor(l.z / {step}) + {i}.0; return l.xy * {freq} + float2(0.387, 0.713) * k;", {"L": lp}, "FLOAT2", -1300, y + 50 * i),
                        -1000, y + 50 * i, linear=True) for i in (0, 1)]
        return B.hlsl(m, f"float t = frac(LWCToFloat(L).z * 0.01 / {step}); t = t * t * (3.0 - 2.0 * t); return saturate((lerp(A, B, t) - 0.5) * (1.0 + 0.8 * t * (1.0 - t)) + 0.5);",
                      {"L": lp, "A": (two[0], "RGB"), "B": (two[1], "RGB")}, "FLOAT3", -800, y)
    noise, fine = solid(0.043, 1.9, 900), solid(0.37, 0.24, 1020)
    vc = B.expr(m, E.MaterialExpressionVertexColor, -1000, 1100)
    wp = B.expr(m, E.MaterialExpressionWorldPosition, -1000, 1200)
    wn = B.expr(m, E.MaterialExpressionVertexNormalWS, -1000, 1300)
    names = {"UseTex": 1.0, "Desat": 0.0, "Macro": 0.4, "Up": 0.0, "Sea": 0.0, "Rough": 1.0, "Metal": 0.0, "Bump": 1.0, "Wet": 0.0, "Glow": 0.0, "Soft": 0.0}
    q = {k: par(k, v, 1400 + 80 * i) for i, (k, v) in enumerate(names.items())}
    q["Tint"], q["Growth"], q["Wear"] = par("Tint", (1.0, 1.0, 1.0), 2300), par("Growth", (0.05, 0.09, 0.02), 2400), par("Wear", (0.4, 0.38, 0.34), 2500)
    # large plastered surfaces: a second, larger and turned sample hides that the texture repeats (a switch: only they pay for it)
    big = B.expr(m, E.MaterialExpressionTextureSampleParameter2D, -1000, 150)
    big.set_editor_property("parameter_name", "D")
    big.set_editor_property("texture", E.load_asset("/Engine/EngineMaterials/DefaultDiffuse"))
    MEL.connect_material_expressions(B.hlsl(m, "return float2(UV.x * 0.31 + UV.y * 0.17, UV.y * 0.31 - UV.x * 0.17) + 0.37;", {"UV": uv}, "FLOAT2", -1300, 150), "", big, "UVs")
    mixed = B.hlsl(m, """float k = smoothstep(0.35, 0.65, N0.r + (N1.r - 0.5) * 0.5);
return lerp(A, B, 0.25 + 0.6 * k);""", {"A": (d, "RGB"), "B": (big, "RGB"), "N0": noise, "N1": fine}, "FLOAT3", -800, 100)
    sw = B.expr(m, E.MaterialExpressionStaticSwitchParameter, -600, 50)
    sw.set_editor_property("parameter_name", "Break")
    sw.set_editor_property("default_value", False)
    MEL.connect_material_expressions(mixed, "", sw, "True")
    MEL.connect_material_expressions(d, "RGB", sw, "False")
    # rounded shapes without good UVs: colour and relief from three sides (a switch as well)
    ln = B.expr(m, E.MaterialExpressionTransform, -1300, 1500)
    ln.set_editor_property("transform_source_type", E.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    ln.set_editor_property("transform_type", E.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
    MEL.connect_material_expressions(wn, "", ln, "")
    tri = {}
    for i, (ax, q_) in enumerate((("X", "l.y, -l.z"), ("Y", "l.x, -l.z"), ("Z", "l.x, -l.y"))):
        tuv = B.hlsl(m, f"float3 l = LWCToFloat(L) * 0.01 / S; return float2({q_});", {"L": lp, "S": par("Size", 1.0, 60)}, "FLOAT2", -1300, 1600 + 60 * i)
        tri["D" + ax] = (tpar("D", "/Engine/EngineMaterials/DefaultDiffuse", tuv, ST.SAMPLERTYPE_COLOR, 1600 + 60 * i), "RGB")
        tri["N" + ax] = (tpar("N", "/Engine/EngineMaterials/DefaultNormal", tuv, ST.SAMPLERTYPE_NORMAL, 1800 + 60 * i), "RGB")
    wgt = "float3 w = pow(abs(normalize(G)), 5.0); w /= w.x + w.y + w.z; "
    tri_d = B.hlsl(m, wgt + "return DX * w.x + DY * w.y + DZ * w.z;", {"G": ln, **{k: v for k, v in tri.items() if k[0] == "D"}}, "FLOAT3", -700, 1600)
    tri_n = B.hlsl(m, wgt + "return normalize(normalize(G) + (w.x * float3(0, NX.x, -NX.y) + w.y * float3(NY.x, 0, -NY.y) + w.z * float3(NZ.x, -NZ.y, 0)) * K);",
                   {"G": ln, "K": par("Bump", 1.0, 1400), **{k: v for k, v in tri.items() if k[0] == "N"}}, "FLOAT3", -700, 1800)
    tn = B.expr(m, E.MaterialExpressionTransform, -500, 1800)
    tn.set_editor_property("transform_source_type", E.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    tn.set_editor_property("transform_type", E.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    MEL.connect_material_expressions(tri_n, "", tn, "")

    def tri_switch(a, b, x, y):
        t_ = B.expr(m, E.MaterialExpressionStaticSwitchParameter, x, y)
        t_.set_editor_property("parameter_name", "Tri")
        t_.set_editor_property("default_value", False)
        MEL.connect_material_expressions(a, "", t_, "True")
        MEL.connect_material_expressions(b, "", t_, "False")
        return t_
    sw = tri_switch(tri_d, sw, -500, 50)
    # xyz = colour, w = how wet
    col = B.hlsl(m, """float3 c = lerp(1.0, D, UseTex);
float lum = dot(c, float3(0.3, 0.59, 0.11));
c = lerp(c, lum, Desat) * Tint;
c *= lerp(1.0, lerp(0.55, 1.45, saturate((N0.r - 0.25) * 1.8)), Macro);
float detail = saturate(lum * 2.2);
float g = saturate((1.0 - VC.g) * 1.3 + Up * (smoothstep(0.35, 0.95, WN.z) + 0.9 * saturate(1.15 - VC.r * 1.3)));          // on what looks up and out of the joints
g = smoothstep(0.28, 0.62, g + (N0.r - 0.5) * 0.35 + (N1.r - 0.5) * 0.5 + (0.5 - detail) * 0.35) * step(0.001, (1.0 - VC.g) + Up);
c = lerp(c, Growth * lerp(0.55, 1.6, detail), g * 0.88);
float w = 1.0 - VC.b;
w = smoothstep(lerp(0.42, 0.05, Soft), lerp(0.58, 0.95, Soft), w + (N1.r - 0.5) * lerp(1.1, 0.15, Soft)) * step(0.02, w);
c = lerp(c, Wear * lerp(0.7, 1.15, detail), w);
float z = LWCToFloat(P).z * 0.01 + (N0.r - 0.5) * 0.55;
float algae = Sea * smoothstep(0.38, 0.02, z), damp = Sea * smoothstep(1.15, 0.30, z);
c = lerp(c, float3(0.030, 0.036, 0.016) * lerp(0.6, 1.5, detail), algae * 0.85);
c *= lerp(1.0, 0.55, damp * (1.0 - algae));
c = lerp(c, float3(0.004, 0.030, 0.050), step(0.6, Sea) * smoothstep(-0.2, -3.0, z) * 0.92);          // what goes on below the surface fades into the depth
c *= lerp(0.55, 1.0, VC.r);
return float4(c, max(damp, Wet));""", {"D": (sw, ""), "N0": noise, "N1": fine, "VC": (vc, ""), "WN": wn, "P": wp, **{k: q[k] for k in ("UseTex", "Desat", "Tint", "Macro", "Up", "Growth", "Wear", "Sea", "Wet", "Soft")}},
                 "FLOAT4", -400, 0)
    B.out(m, B.mask(m, col, "rgb", -100, 0), P.MP_BASE_COLOR)
    rough = B.hlsl(m, "float r = lerp(1.0, R.g, UseTex) * Rough + (N1.r - 0.5) * 0.45 * Macro; return clamp(lerp(r, r * 0.42, C.w), 0.06, 1.0);",
                   {"R": (r, "RGB"), "C": col, "UseTex": q["UseTex"], "Rough": q["Rough"], "N1": fine, "Macro": q["Macro"]}, "FLOAT1", -100, 300)
    B.out(m, rough, P.MP_ROUGHNESS)
    B.out(m, B.hlsl(m, "return saturate(max(Metal, 0.0) + UseTex * R.b * step(0.0, Metal)) * VC.b;", {"R": (r, "RGB"), "UseTex": q["UseTex"], "Metal": q["Metal"], "VC": vc}, "FLOAT1", -100, 450), P.MP_METALLIC)
    B.out(m, B.hlsl(m, "return VC.r * lerp(1.0, R.r, UseTex);", {"R": (r, "RGB"), "VC": vc, "UseTex": q["UseTex"]}, "FLOAT1", -100, 600), P.MP_AMBIENT_OCCLUSION)
    B.out(m, tri_switch(tn, B.hlsl(m, "return normalize(float3(N.xy * Bump * UseTex, N.z));", {"N": (n, "RGB"), "Bump": q["Bump"], "UseTex": q["UseTex"]}, "FLOAT3", -100, 750), 0, 750), P.MP_NORMAL)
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
    num = {"UseTex": s.get("usetex", 1.0) if t else 0.0, "Desat": s.get("desat", 0.0), "Macro": s.get("macro", 0.35 if t else 0.15), "Up": s.get("up", 0.0), "Sea": s.get("sea", 0.0),
           "Rough": s.get("rough", 1.0 if t else 0.6), "Metal": s.get("metal", 0.0 if t and "R" in t else -0.001 if t else 0.0), "Bump": s.get("bump", 1.0), "Wet": s.get("wet", 0.0) * 0.6,
           "Glow": s.get("glow", 0.0), "Soft": s.get("soft", 0.0), "Size": s.get("size", t["size"] if t else 1.0), "VScale": s.get("vscale", 1.0)}
    for k, v in num.items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
    MEL.set_material_instance_static_switch_parameter_value(mi, "Break", bool(s.get("break")))
    MEL.set_material_instance_static_switch_parameter_value(mi, "Tri", bool(s.get("tri")))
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


def special(kind):
    """the few surfaces that are not solid: bottle glass, flame, smoke, what lies on the ground (decals)"""
    src = open(__file__, encoding="utf-8").read()          # (a running editor builds the code it loaded: change the file only between two jobs)
    key = hashlib.md5(src[src.index("def special"):src.rindex("LODS = ((")].encode()).hexdigest()[:8]
    name = f"M_Lm{kind.capitalize()}_{key}"
    full = f"{MATS}/{name}"
    if EAL.does_asset_exist(full):
        return unreal.load_asset(full)
    m = AT.create_asset(name, MATS, unreal.Material, unreal.MaterialFactoryNew())
    ex = lambda c, x=-900, y=0: B.expr(m, getattr(unreal, "MaterialExpression" + c), x, y)      # noqa: E731
    NOISE = unreal.load_asset("/Game/Flight/Textures/T_CrownNoise")
    if kind == "glass":                          # thin, no refraction: the green comes from the inner wall behind it. Unlit (lit it cost 1750 instructions):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)          # a sky that brightens towards the horizon, and the sun as a point of light
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        ins = {"N": ex("VertexNormalWS"), "V": ex("CameraVectorWS", -900, 100), "L": ex("SkyAtmosphereLightDirection", -900, 200)}
        head = "float3 n = normalize(N); float c = saturate(dot(n, V)); float F = 0.04 + 0.80 * pow(1.0 - c, 3.0);\n"
        k = B.hlsl(m, head + """float3 r = reflect(-V, n);
float3 sky = lerp(float3(0.62, 0.72, 0.80), float3(0.10, 0.22, 0.45), saturate(r.z)) * step(-0.05, r.z) + float3(0.01, 0.05, 0.10) * step(r.z, -0.05);
float sun = pow(saturate(dot(r, normalize(L))), 350.0);
return (float3(0.010, 0.060, 0.022) + sky * F + sun * 6.0) / max(lerp(0.22, 0.85, F), 0.01);""", ins, "FLOAT3", -400, 0)
        B.out(m, B.op(m, unreal.MaterialExpressionMultiply, k, B.day_factor(m, -400, 300, 0.02), -100, 0), P.MP_EMISSIVE_COLOR)
        B.out(m, B.hlsl(m, head + "return saturate(lerp(0.22, 0.85, F));", ins, "FLOAT1", -300, 400), P.MP_OPACITY)
    elif kind == "foam":                         # churned water and wakes: flat meshes just above the surface; the strength is in the vertex colour (1 - green)
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", True)
        wp, tm, vc = ex("WorldPosition"), ex("Time", -900, 100), ex("VertexColor", -900, 200)
        F = unreal.load_asset("/Game/Flight/Textures/T_Foam")
        a, b = (B.sample(m, F, B.hlsl(m, f"float2 p = LWCToFloat(P).xy * 0.01; return {q};", {"P": wp, "T": tm}, "FLOAT2", -700, 150 * i), -500, 200 * i, linear=True)
                for i, q in enumerate(("p / 3.7 + float2(0.021, -0.013) * T", "p.yx / 9.1 + float2(-0.011, 0.008) * T")))
        ins = {"A": (a, "RGB"), "Q": (b, "RGB"), "C": (vc, "")}
        head = "float s = 1.0 - C.g; float n = A.r * 0.6 + Q.r * 0.4; float k = saturate((s * 1.25 - (1.0 - n)) * 2.4);\n"
        B.out(m, B.op(m, unreal.MaterialExpressionMultiply, B.hlsl(m, head + "return lerp(float3(0.30, 0.48, 0.55), float3(0.80, 0.85, 0.87), k);", ins, "FLOAT3", -300, 0), B.day_factor(m, -300, 300, 0.02), -100, 0), P.MP_EMISSIVE_COLOR)
        B.out(m, B.hlsl(m, head + "return saturate(k * 0.80 + s * s * 0.16);", ins, "FLOAT1", -300, 400), P.MP_OPACITY)
    elif kind == "eye":                          # the kraken's: iris and slit lie behind a wet cornea and move against it (UV: -1 .. 1 over the eyeball)
        ins = {"UV": ex("TextureCoordinate"), "N": ex("VertexNormalWS", -900, 100), "V": ex("CameraVectorWS", -900, 200), "L": ex("SkyAtmosphereLightDirection", -900, 300)}
        head = """float3 n = normalize(N), t = normalize(cross(float3(0, 0, 1), n) + float3(1e-4, 0, 0)), b = cross(n, t);
float2 e = float2(UV.x, 1.0 - UV.y);          // the import turns V over
float2 p = e - float2(dot(V, t), dot(V, b)) / max(dot(V, n), 0.35) * 0.16;          // the iris lies deeper than the surface
float r = length(p * float2(1.0, 1.12)), a = atan2(p.y, p.x);
float fib = 0.5 + 0.5 * sin(a * 46.0 + sin(a * 17.0) * 2.0 + r * 5.0); fib = lerp(fib, 0.5 + 0.5 * sin(a * 101.0 + r * 9.0), 0.4);
float slit = length(float2(p.x / 0.50, (p.y + 0.05 * cos(p.x * 6.0)) / 0.17));
float pupil = 1.0 - smoothstep(0.92, 1.06, slit);
"""
        col = B.hlsl(m, head + """float3 c = lerp(float3(0.95, 0.50, 0.05), float3(0.42, 0.10, 0.012), smoothstep(0.25, 0.80, r));
c *= lerp(0.45, 1.25, fib) * lerp(1.0, 1.7, exp(-abs(slit - 1.25) * 5.0));
c = lerp(c, float3(0.05, 0.012, 0.010), smoothstep(0.72, 0.92, r));          // dark ring, then the wet skin of the socket
c *= 1.0 - 0.55 * smoothstep(0.15, 0.75, e.y);                              // shade of the lid
float glow = saturate(dot(-p, float2(dot(normalize(L), t), dot(normalize(L), b))) * 1.6);          // light that falls in gathers on the far side
return c * (1.0 + 1.6 * glow * step(r, 0.8)) * (1.0 - pupil);""", ins, "FLOAT3", -300, 0)
        B.out(m, col, P.MP_BASE_COLOR)
        B.out(m, B.op(m, unreal.MaterialExpressionMultiply, B.hlsl(m, "return C * 0.10;", {"C": col}, "FLOAT3", -200, 200), B.day_factor(m, -400, 300, 0.03), -100, 200), P.MP_EMISSIVE_COLOR)
        B.out(m, B.const(m, 0.11, 0, 300), P.MP_ROUGHNESS)
        B.out(m, B.const(m, 0.45, 0, 400), P.MP_SPECULAR)
    elif kind == "beam":
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", True)
        B.out(m, B.hlsl(m, "return float3(0.10, 0.42, 0.24) * 0.10 * pow(abs(dot(normalize(N), V)), 1.5) * smoothstep(-60.0, -5.0, LWCToFloat(L).z * 0.01);",
                        {"N": ex("VertexNormalWS"), "V": ex("CameraVectorWS", -900, 100), "L": ex("LocalPosition", -900, 200)}, "FLOAT3", -200, 0), P.MP_EMISSIVE_COLOR)
    elif kind in ("flame", "smoke"):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE if kind == "flame" else unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", False)
        uv, tm = ex("TextureCoordinate"), ex("Time", -900, 100)
        v, r = ("float2(UV.x * 0.5, UV.y * 0.22 - T * 0.35)", "float2(UV.x * 1.0 + 0.3, UV.y * 0.45 - T * 0.6)") if kind == "flame" else ("float2(UV.x * 0.5, UV.y * 0.8 - T * 0.05)", "float2(UV.x * 1.0 + 0.3, UV.y * 1.7 - T * 0.09)")
        a, b = (B.sample(m, NOISE, B.hlsl(m, f"return {q};", {"UV": uv, "T": tm}, "FLOAT2", -700, 100 * i), -500, 200 * i, linear=True) for i, q in enumerate((v, r)))
        ins = {"UV": uv, "A": (a, "RGB"), "Q": (b, "RGB"), "N": ex("VertexNormalWS", -900, 300), "V": ex("CameraVectorWS", -900, 400)}
        rim = "float f = saturate(dot(normalize(N), V)); f = f * f * (3.0 - 2.0 * f); float n = A.r * 0.6 + Q.r * 0.4; float h = UV.y;\n"          # soft towards the outline of the shell
        if kind == "flame":
            k = B.hlsl(m, rim + "float k = smoothstep(0.30 + h * 0.45, 0.85 + h * 0.40, n + f * 0.35) * f * f * (1.0 - h * h); return float3(1.0, 0.26 + 0.34 * k, 0.03 + 0.20 * k * k) * k * 6.0;", ins, "FLOAT3", -200, 0)
            B.out(m, k, P.MP_EMISSIVE_COLOR)
        else:
            k = B.hlsl(m, rim + "return smoothstep(0.10 + h * 0.15, 1.10, n + 0.14) * f * f * smoothstep(0.0, 0.18, h) * (1.0 - h) * (1.0 - h) * 1.9;", ins, "FLOAT1", -200, 200)
            B.out(m, k, P.MP_OPACITY)
            B.out(m, B.op(m, unreal.MaterialExpressionMultiply, B.const(m, (0.42, 0.42, 0.44), -400, 0), B.day_factor(m, -400, 0, 0.02), -100, 0), P.MP_EMISSIVE_COLOR)
    else:                                        # "camp", "path", "apron": decals
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
        if kind == "camp":
            s = B.sample(m, texture("Tools/out/textures/landmarks/T_LmCampGround_D.png", "D", 1024), None, -600, 0)
            B.out(m, s, P.MP_BASE_COLOR, "RGB")
            B.out(m, s, P.MP_OPACITY, "A")
        elif kind in ("forest", "yard"):        # soft-edged round patches: litter with moss under the trees at the ruin; dense short grass in the keeper's yard
            wp, uv = ex("WorldPosition"), ex("TextureCoordinate", -900, 300)
            tx = "leaves_forest_ground_diff_2k" if kind == "forest" else "aerial_grass_rock_diff_2k"
            g = B.sample(m, unreal.load_asset("/Game/Flight/Textures/" + tx), B.hlsl(m, "return LWCToFloat(P).xy / %s;" % ("310.0" if kind == "forest" else "420.0"), {"P": wp}, "FLOAT2", -700, 0), -500, 0)
            z = B.sample(m, NOISE, B.hlsl(m, "return LWCToFloat(P).xy / 5300.0;", {"P": wp}, "FLOAT2", -700, 200), -500, 200, linear=True)
            y_ = B.sample(m, NOISE, B.hlsl(m, "return LWCToFloat(P).yx / 1100.0;", {"P": wp}, "FLOAT2", -700, 400), -500, 400, linear=True)
            ins = {"G": (g, "RGB"), "N": (z, "RGB"), "F": (y_, "RGB"), "UV": uv}
            green = "smoothstep(0.35, 0.65, N.r * 0.6 + F.r * 0.4)" if kind == "forest" else "lerp(0.7, 1.0, smoothstep(0.3, 0.6, N.r * 0.5 + F.r * 0.5))"
            a_, b_ = ("float3(0.85, 0.80, 0.62)", "float3(0.34, 0.52, 0.12)") if kind == "forest" else ("float3(1.05, 0.95, 0.55)", "float3(0.50, 0.74, 0.20)")
            B.out(m, B.hlsl(m, f"float l = dot(G, 0.333); return lerp(lerp(l.xxx, G, 0.7) * {a_}, l * {b_} * 1.35, {green}) * (0.75 + 0.5 * F.r);", ins, "FLOAT3", -200, 0), P.MP_BASE_COLOR)
            B.out(m, B.hlsl(m, "float r = length(UV - 0.5) * 2.0; return smoothstep(1.0, 0.62, r + (N.r - 0.5) * 0.55 + (F.r - 0.5) * 0.35) * 0.93;", ins, "FLOAT1", -200, 300), P.MP_OPACITY)
        elif kind in ("gravel", "field"):       # trodden gravel in front of a door; ploughed soil under the letters of cane
            wp, uv = ex("WorldPosition"), ex("TextureCoordinate", -900, 300)
            g = B.sample(m, unreal.load_asset("/Game/Flight/Textures/red_laterite_soil_stones_diff_2k"), B.hlsl(m, "return LWCToFloat(P).xy / %s;" % ("260.0" if kind == "gravel" else "900.0"), {"P": wp}, "FLOAT2", -700, 0), -500, 0)
            z = B.sample(m, NOISE, B.hlsl(m, "return LWCToFloat(P).xy / %s;" % ("900.0" if kind == "gravel" else "17000.0"), {"P": wp}, "FLOAT2", -700, 200), -500, 200, linear=True)
            ins = {"G": (g, "RGB"), "N": (z, "RGB"), "UV": uv}
            if kind == "gravel":
                B.out(m, B.hlsl(m, "float l = dot(G, 0.333); return lerp(l.xxx, G, 0.15) * float3(1.9, 1.75, 1.5) * (0.8 + 0.4 * N.r);", ins, "FLOAT3", -200, 0), P.MP_BASE_COLOR)
                B.out(m, B.hlsl(m, "float r = length(UV - 0.5) * 2.0; return smoothstep(1.0, 0.72, r + (N.r - 0.5) * 0.5 + (0.5 - dot(G, 0.333)) * 0.25) * 0.9;", ins, "FLOAT1", -200, 300), P.MP_OPACITY)
            else:
                B.out(m, B.hlsl(m, "float f = 0.88 + 0.12 * sin((UV.x * 58.0 + (N.r - 0.5) * 1.6) * 6.2832 / 1.6) * smoothstep(0.30, 0.55, N.r); return lerp(dot(G, 0.333).xxx, G, 0.55) * float3(1.7, 1.35, 0.95) * f * (0.8 + 0.4 * N.r);", ins, "FLOAT3", -200, 0), P.MP_BASE_COLOR)
                B.out(m, B.hlsl(m, "float2 e = min(UV, 1.0 - UV) * float2(58.0, 256.0); float d = min(e.x, e.y) + (N.r - 0.5) * 12.0 + (dot(G, 0.333) - 0.3) * 9.0; return smoothstep(5.0, 11.0, d) * 0.9;", ins, "FLOAT1", -200, 300), P.MP_OPACITY)
        else:
            wp = ex("WorldPosition")
            g = B.sample(m, unreal.load_asset(f"{TEX}/T_Lm_forrest_ground_01_diff_1k"), B.hlsl(m, "return LWCToFloat(P).xy / 210.0;", {"P": wp}, "FLOAT2", -700, 0), -500, 0)
            k = B.sample(m, texture("Tools/out/textures/landmarks/T_LmGroundMask_R.png", "R", 512), None, -500, 300, linear=True)
            k.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
            tint = "float3(1.05, 0.86, 0.62)" if kind == "path" else "float3(0.66, 0.60, 0.44)"
            B.out(m, B.hlsl(m, f"return lerp(dot(G, 0.333).xxx, G, 0.6) * {tint} * (0.75 + 0.5 * K.b);", {"G": (g, "RGB"), "K": (k, "RGB")}, "FLOAT3", -200, 0), P.MP_BASE_COLOR)
            B.out(m, B.hlsl(m, "return K.%s * 0.92;" % ("r" if kind == "path" else "g"), {"K": (k, "RGB")}, "FLOAT1", -200, 300), P.MP_OPACITY)
        B.out(m, B.const(m, 0.95, 0, 500), P.MP_ROUGHNESS)
    B.finish(m)
    EAL.save_loaded_asset(m, False)
    return m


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
    lods_ = LODS if tris > 3000 else LODS[:3] if tris > 600 else LODS[:1]
    op.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in lods_]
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
                s = J["slots"][slot]
                cache[slot] = special(s["special"]) if "special" in s else instance(slot, s, J["sets"], master)
            if m.get_material(i) != cache[slot]:
                m.set_material(i, cache[slot])
                changed = True
        if changed and not EAL.save_loaded_asset(m, False) and os.path.exists(_stamp_file("mesh_" + name)):
            os.remove(_stamp_file("mesh_" + name))
    return res
