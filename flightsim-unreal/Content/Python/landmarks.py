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
if "x0" not in B.MAP:          # the level script runs as __main__: `build_level` is then a second copy whose map of the sea is empty, and everything afloat was made for a flat sea
    _m = json.load(open(os.path.join(B.TOOLS_OUT, "island_meta.json")))
    _d = unreal.load_asset("/Game/Flight/Textures/T_WaterDepth")
    if _d:
        B.MAP.update(x0=_m["landscape_location_cm"][0], extent=(_m["size"] - 1) * _m["spacing_m"] * 100.0, depth=_d)
SWELL = hasattr(B, "sea_height") and "x0" in B.MAP          # the sea has a height (and the map of the sea is loaded): the foam rides on it
STATE = f"s{B.MAP['x0']}{B.MAP['extent']}".encode() if SWELL else b""          # part of the names of the materials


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


def _exclude_offsets(e):
    """a position from before the World Position Offset (so that what is drawn on a floating body moves with it)"""
    for prop, val in (("world_position_shader_offset", "WorldPositionIncludedOffsets"), ("included_offsets", "PositionIncludedOffsets"), ("local_position_shader_offset", "PositionIncludedOffsets")):
        try:
            en = getattr(unreal, val)
            e.set_editor_property(prop, next(getattr(en, k) for k in dir(en) if "EXCLUDE" in k and "ALL" in k or k.endswith("EXCLUDE_OFFSETS")))
            return e
        except Exception:  # noqa: BLE001
            pass
    return e


def _sea(m, x, y, reach=1.0):
    """How a body stands in the sea, the same for all of them. Below sea_height() it turns into the colour of the water at that place within
    `reach` metres (the bottle is smaller), so the refraction of the sea has nothing left to tear. Opaque: no mask, no dither.
    -> depth below the surface (m), (colour, share), offset that lets a body ride on the swell at its origin"""
    ex = lambda c, dy=0: B.expr(m, getattr(unreal, "MaterialExpression" + c), x, y + dy)      # noqa: E731
    wp = ex("WorldPosition")
    if SWELL:
        h = ex("VertexInterpolator", 100)
        MEL.connect_material_expressions(B.sea_height(m, _exclude_offsets(ex("WorldPosition", 200)), x - 400, y + 200), "", h, "")
        heave = B.hlsl(m, "return float3(0, 0, H);", {"H": B.sea_height(m, ex("ActorPositionWS", 700), x - 400, y + 700)}, "FLOAT3", x + 200, y + 700)
        bed = B.sample(m, B.MAP["depth"], B.hlsl(m, f"return (LWCToFloat(P).xy - {B.MAP['x0']:.1f}) / {B.MAP['extent']:.1f};", {"P": wp}, "FLOAT2", x, y + 400), x + 200, y + 400, linear=True)
        bed.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
        bed = (bed, "R")
    else:
        h, heave, bed = B.const(m, 0.0, x, y + 100), B.const(m, (0.0, 0.0, 0.0), x, y + 700), B.const(m, 1.0, x, y + 400)
    d = B.hlsl(m, "return (H - LWCToFloat(P).z) * 0.01;", {"H": h, "P": wp}, "FLOAT1", x + 300, y)
    to = B.hlsl(m, """float deep = Q * Q * 30.0, under = max(deep - max(D, 0.0), 0.0);
float3 c = lerp(float3(0.003, 0.045, 0.085), float3(0.55, 0.50, 0.40), exp(-under * float3(0.80, 0.16, 0.10)) * smoothstep(16.0, 3.0, deep));
return float4(c, smoothstep(0.0, REACH, D));""".replace("REACH", f"{reach:.2f}"), {"Q": bed, "D": d}, "FLOAT4", x + 500, y + 200)
    return d, to, heave


def _sea_key():
    src = open(__file__, encoding="utf-8").read()
    return src[src.index("def _exclude_offsets"):src.index("def _sea_key")].encode() + STATE + (B.sea_height_code("w").encode() if SWELL else b"")          # new waves: new materials


def _master(kind="land"):
    """land = stands on the ground (does not know the sea, so new waves do not build it again), sea = stands in the sea, afloat = rides on it"""
    src = open(__file__, encoding="utf-8").read()
    key = hashlib.md5(src[src.index("def _master"):src.rindex("def instance")].encode() + kind.encode() + (_sea_key() if kind != "land" else b"")).hexdigest()[:8]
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
    lp = _exclude_offsets(B.expr(m, E.MaterialExpressionLocalPosition, -1600, 900))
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

    def tri_switch(a, b, x, y, name="Tri"):
        t_ = B.expr(m, E.MaterialExpressionStaticSwitchParameter, x, y)
        t_.set_editor_property("parameter_name", name)
        t_.set_editor_property("default_value", False)
        MEL.connect_material_expressions(a, "", t_, "True")
        MEL.connect_material_expressions(b, "", t_, "False")
        return t_
    sw = tri_switch(tri_d, sw, -500, 50)
    if kind == "land":
        sd, heave = B.hlsl(m, "return LWCToFloat(P).z * -0.01;", {"P": wp}, "FLOAT1", -2000, 3000), None
        sto = B.expr(m, E.MaterialExpressionConstant4Vector, -2000, 3200)
        sto.set_editor_property("constant", E.LinearColor(0, 0, 0, 0))
    else:
        sd, sto, heave = _sea(m, -2600, 3000, 0.6 if kind == "afloat" else 1.0)
    line = B.const(m, float(kind != "land"), -2000, 3400)
    if kind == "afloat":
        B.out(m, heave, P.MP_WORLD_POSITION_OFFSET)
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
float z = -SD + (N0.r - 0.5) * 0.55;
float algae = Sea * smoothstep(0.38, 0.02, z), damp = max(Sea * smoothstep(1.15, 0.30, z), LINE * smoothstep(0.80, 0.10, z));          // wet band above the water
c = lerp(c, float3(0.030, 0.036, 0.016) * lerp(0.6, 1.5, detail), algae * 0.85);
c *= lerp(1.0, 0.55, damp * (1.0 - algae));
c *= lerp(0.55, 1.0, VC.r);
float ln = LINE * smoothstep(0.09, 0.02, abs(SD - 0.03 + (N0.r - 0.5) * 0.12)) * smoothstep(0.45, 0.62, N1.r);          // wet edge with bits of foam
c = lerp(lerp(c, float3(0.62, 0.68, 0.70), ln * 0.75), ST.rgb, ST.a);
return float4(c, max(damp, Wet));""", {"SD": sd, "ST": sto, "LINE": line, "D": (sw, ""), "N0": noise, "N1": fine, "VC": (vc, ""), "WN": wn, **{k: q[k] for k in ("UseTex", "Desat", "Tint", "Macro", "Up", "Growth", "Wear", "Sea", "Wet", "Soft")}},
                 "FLOAT4", -400, 0)
    B.out(m, B.mask(m, col, "rgb", -100, 0), P.MP_BASE_COLOR)
    rough = B.hlsl(m, "float r = lerp(1.0, R.g, UseTex) * Rough + (N1.r - 0.5) * 0.45 * Macro; return lerp(clamp(lerp(r, r * 0.42, C.w), 0.06, 1.0), 1.0, ST.a);",
                   {"R": (r, "RGB"), "C": col, "ST": sto, "UseTex": q["UseTex"], "Rough": q["Rough"], "N1": fine, "Macro": q["Macro"]}, "FLOAT1", -100, 300)
    B.out(m, rough, P.MP_ROUGHNESS)
    B.out(m, B.hlsl(m, "return saturate(max(Metal, 0.0) + UseTex * R.b * step(0.0, Metal)) * VC.b;", {"R": (r, "RGB"), "UseTex": q["UseTex"], "Metal": q["Metal"], "VC": vc}, "FLOAT1", -100, 450), P.MP_METALLIC)
    B.out(m, B.hlsl(m, "return VC.r * lerp(1.0, R.r, UseTex);", {"R": (r, "RGB"), "VC": vc, "UseTex": q["UseTex"]}, "FLOAT1", -100, 600), P.MP_AMBIENT_OCCLUSION)
    B.out(m, tri_switch(tn, B.hlsl(m, "return normalize(float3(N.xy * Bump * UseTex, N.z));", {"N": (n, "RGB"), "Bump": q["Bump"], "UseTex": q["UseTex"]}, "FLOAT3", -100, 750), 0, 750), P.MP_NORMAL)
    B.out(m, B.hlsl(m, "return D * (Glow < 0.0 ? -Glow * Day * smoothstep(0.10, 0.55, SUN.z) : Glow);", {"SUN": B.expr(m, E.MaterialExpressionSkyAtmosphereLightDirection, -500, 1200), "D": B.mask(m, col, "rgb", -300, 900), "Glow": q["Glow"], "Day": B.day_factor(m, -400, 1100, 0.0)}, "FLOAT3", -100, 900), P.MP_EMISSIVE_COLOR)
    B.finish(m)
    return m


REBUILT = [0]


def instance(slot, s, sets):
    name = "MI_Lm_" + slot[2:]
    master = _master("afloat" if s.get("afloat") else "sea" if s.get("sink", s.get("sea", 0.0) > 0.6) else "land")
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
    if True:
        o = mi.get_editor_property("base_property_overrides")
        o.set_editor_property("override_two_sided", bool(s.get("two") or s.get("alpha")))
        o.set_editor_property("two_sided", bool(s.get("two") or s.get("alpha")))
        o.set_editor_property("override_blend_mode", bool(s.get("alpha")))
        o.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED if s.get("alpha") else unreal.BlendMode.BLEND_OPAQUE)
        mi.set_editor_property("base_property_overrides", o)
    MEL.update_material_instance(mi)
    _save(mi, name, now)
    REBUILT[0] += 1
    if REBUILT[0] % 8 == 0:                      # a hundred in one go took 50 GB
        unreal.SystemLibrary.collect_garbage()
    return mi


# the bottle, seen from outside: v = look in the axes of the bottle (z along it), p = where it enters. Built in Tools/build_landmarks.py (bottle).
_GLASS_HEAD = """const float c = 0.19081, s = 0.98163;          // the bottle leans 79 degrees
float3 l = LWCToFloat(L) * 0.01; l.z -= 0.26;
float3 p = float3(c * l.x - s * l.z, l.y, s * l.x + c * l.z + 0.75);
float3 v = -normalize(float3(c * V.x - s * V.z, V.y, s * V.x + c * V.z)), sun = normalize(float3(c * S.x - s * S.z, S.y, s * S.x + c * S.z));
float r0 = max(length(p.xy), 0.02), a = max(length(v.xy), 0.04);
float2 d = v.xy / max(length(v.xy), 1e-4);
float b = abs(p.x * d.y - p.y * d.x) / r0;                              // 0 = through the middle, 1 = along the wall
"""
GLASS_LOW = _GLASS_HEAD + """float2 o = p.xy - float2(0.24, 0.0);
float B_ = dot(o, d), D_ = B_ * B_ - (dot(o, o) - 0.0484), t = -B_ - sqrt(max(D_, 0.0)), z = p.z + v.z / a * t;
float3 col = float3(0.010, 0.060, 0.022) * (1.0 + 0.8 * b);
if (D_ > 0.0 && t > 0.0 && z > -0.45 && z < 1.10) col = float3(0.40, 0.34, 0.17) * (0.45 + 0.75 * saturate(dot(float3((o + d * t) / 0.22, 0.0), sun)));
col = lerp(col, float3(0.004, 0.030, 0.012), smoothstep(0.80, 0.90, b));
return col + float3(0.20, 0.62, 0.28) * smoothstep(0.93, 0.96, b) * smoothstep(1.0, 0.975, b) * 0.6;"""
GLASS = _GLASS_HEAD + """float3 w = -normalize(W);
float wob = N_(p.xz * float2(0.9, 0.35))_N.r - 0.5;                       // blown by hand: the wall is not even
b = saturate(b + wob * 0.05 * smoothstep(0.3, 0.8, b));
float3 behind = lerp(float3(0.030, 0.120, 0.060), float3(0.34, 0.50, 0.40), smoothstep(-0.12, 0.35, w.z));
float wall = 1.0 / sqrt(max(1.0 - b * b * 0.93, 0.02));                  // how much glass is in the way
float3 thru = exp(-float3(1.30, 0.44, 1.25) * wall);
float m = dot(p.xy, d), ri = r0 * 0.90;                                  // the far wall
float tf = m > 0.0 ? 0.06 : -m + sqrt(max(ri * ri - r0 * r0 + m * m, 0.0));
float3 q = p + v / a * tf;
float2 nf = q.xy / max(length(q.xy), 1e-3);
float3 nw = normalize(float3(nf, wob * 0.15));
float focus = pow(saturate(dot(nw, -sun)), 6.0);                         // light that the near wall gathers on the far one
float3 far = behind * (0.45 + 0.25 * wob) + float3(0.10, 0.30, 0.08) * (focus + 0.35 * pow(saturate(dot(nw, -sun)), 1.5));
far += float3(1.0, 1.0, 0.8) * pow(saturate(dot(reflect(v, nw), sun)), 90.0) * 1.2;
float3 col = far;
float2 o = p.xy - float2(0.24, 0.0);                                     // the letter lies on the lower wall
float B_ = dot(o, d), D_ = B_ * B_ - (dot(o, o) - 0.0484), t = -B_ - sqrt(max(D_, 0.0));
float z = p.z + v.z / a * t;
float2 n = (o + d * t) / 0.22;
float ang = atan2(n.y, n.x);
float3 old = N_(float2(ang * 0.10, z * 0.35))_N.rgb, fib = N_(float2(ang * 0.9, z * 2.2))_N.rgb;
float lo = -0.45 + 0.05 * sin(ang * 2.0 + 0.7) + 0.035 * (fib.r - 0.5), hi = 1.10 + 0.06 * sin(ang * 1.0 + 2.2) + 0.035 * (fib.g - 0.5);          // torn, curled ends
float3 paper = lerp(float3(0.74, 0.58, 0.34), float3(0.40, 0.25, 0.11), smoothstep(0.45, 0.75, old.r) * 0.75) * (0.80 + 0.40 * fib.r);
float e = v.z > 0.0 ? -0.45 : 1.10, te = (e - p.z) / (abs(v.z) < 1e-3 ? 1e-3 : v.z);
float2 oe = o + v.xy * te;
float hit = 0.0;
if (D_ > 0.0 && t > 0.0 && z > lo && z < hi)
{
    hit = 1.0;
    float ends = min(z - lo, hi - z);
    paper *= lerp(0.45, 1.0, smoothstep(0.0, 0.05, ends)) + 0.5 * smoothstep(0.025, 0.0, ends);          // brown towards the ends, a bright torn edge
    float row = (ang + 3.1416) * 0.22 / 0.056, ri_ = floor(row), wy = frac(row) - 0.5 + 0.13 * sin(z * 190.0 + ri_ * 3.0) * (0.6 + 0.6 * sin(z * 67.0 + ri_));
    float word = step(0.24, frac(sin(floor(z * 10.0 + 0.5 * sin(ri_ * 5.0)) * 12.99 + ri_ * 78.23) * 43758.55));
    float ink = smoothstep(0.22, 0.10, abs(wy)) * word * smoothstep(-0.36, -0.32, z) * smoothstep(1.0, 0.96, z) * step(0.12, abs(z - 0.325));
    paper = lerp(paper, float3(0.055, 0.030, 0.016), ink * 0.62);
    float seam = ang - 0.4 - 0.10 * sin(z * 4.0);                        // the free edge of the sheet stands off a little: light on it, shadow beside it
    paper *= 1.0 - 0.65 * smoothstep(0.30, 0.0, seam) * step(0.0, seam);
    paper += float3(0.25, 0.20, 0.12) * smoothstep(0.05, 0.0, abs(seam + 0.03));
    float rib = smoothstep(0.075, 0.065, abs(z - 0.325));
    paper = lerp(paper, float3(0.42, 0.010, 0.008) * (0.7 + 0.5 * fib.g), rib);
    paper *= 1.0 - 0.5 * smoothstep(0.12, 0.075, abs(z - 0.325)) * (1.0 - rib);
    col = paper * (0.20 + 1.05 * saturate(dot(float3(n, 0.0), sun)));
}
else if (te > 0.0 && te * a < tf && dot(oe, oe) < 0.0484)
{
    hit = 1.0;
    float re = length(oe) / 0.22, ring = 0.5 + 0.5 * sin((re * 7.0 + atan2(oe.y, oe.x) / 6.2832) * 6.2832);          // the end of the roll: layers of paper round a hole
    col = float3(0.62, 0.48, 0.28) * (re < 0.42 ? 0.04 : 0.12 + 0.55 * ring);
}
else col *= 1.0 - 0.6 * smoothstep(0.5, -0.1, D_ * -9.0 + 0.2);           // the letter shades the glass round it
col *= hit > 0.5 ? lerp(float3(0.66, 0.72, 0.52), thru * 1.6, 0.25) : thru;
col += float3(0.004, 0.030, 0.011) * (0.6 + focus);
float bot = smoothstep(-0.46, -0.58, p.z);                               // the thick bottom
col = lerp(col, float3(0.012, 0.110, 0.040) * (0.5 + 0.8 * saturate(p.x / 0.5) + 0.5 * wob), bot);
col = lerp(col, float3(0.003, 0.028, 0.011), smoothstep(0.78, 0.90, b) * (1.0 - bot));          // edge: first the dark of much glass, then the line where the sky runs round in it
col += float3(0.30, 0.85, 0.42) * smoothstep(0.925, 0.955, b) * smoothstep(0.995, 0.97, b) * (1.0 - bot) * (0.35 + 0.65 * saturate(-p.x / r0 * 0.7 + 0.5));
return hit > 0.5 ? col : float3(col.r, col.g * 0.80, col.b * 0.85) * 0.80;"""


def special(kind):
    """the few surfaces that are not solid: bottle glass, flame, smoke, what lies on the ground (decals)"""
    src = open(__file__, encoding="utf-8").read()          # (a running editor builds the code it loaded: change the file only between two jobs)
    key = hashlib.md5(src[src.index("def special"):src.rindex("def camp_fire")].encode() + (_sea_key() if kind in ("foam", "glass", "shark") else b"") + ((GLASS + GLASS_LOW).encode() if kind == "glass" else b"")).hexdigest()[:8]
    name = f"M_Lm{kind.capitalize()}_{key}"
    full = f"{MATS}/{name}"
    if EAL.does_asset_exist(full):
        return unreal.load_asset(full)
    m = AT.create_asset(name, MATS, unreal.Material, unreal.MaterialFactoryNew())
    ex = lambda c, x=-900, y=0: B.expr(m, getattr(unreal, "MaterialExpression" + c), x, y)      # noqa: E731
    NOISE = unreal.load_asset("/Game/Flight/Textures/T_CrownNoise")
    if kind in ("glass", "shark"):               # float in the sea; the shark can be made out down to a metre
        _, sink, heave = _sea(m, -2200, 1500, 0.18 if kind == "glass" else 1.3)
        B.out(m, heave, P.MP_WORLD_POSITION_OFFSET)
    if kind == "glass":                          # the bottle: opaque, so that no sea shows inside. The surface reflects, the shader follows the look through the glass
        ins = {"L": _exclude_offsets(ex("LocalPosition")), "UV": ex("TextureCoordinate", -900, 500)}          # to the rolled letter or the far wall (built in Tools/build_landmarks.py, bottle)
        for i, (k_, c_) in enumerate((("N", "VertexNormalWS"), ("V", "CameraVectorWS"), ("S", "SkyAtmosphereLightDirection"))):
            w_ = ex(c_, -1200, 100 + 100 * i)
            t_ = ex("Transform", -900, 100 + 100 * i)
            t_.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
            t_.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
            MEL.connect_material_expressions(w_, "", t_, "")
            ins[k_] = t_
            if k_ == "V":
                ins["W"] = w_
        ins["Tx"] = B.tex_object(m, NOISE, -900, 700)
        k = B.hlsl(m, GLASS.replace("N_(", "Tx.SampleLevel(TxSampler, ").replace(")_N", ", 0)"), ins, "FLOAT3", -400, 0)
        # Niedrig: the same bottle without tracing the letter and its texture
        k = B.qswitch(m, k, B.hlsl(m, GLASS_LOW, {q_: ins[q_] for q_ in "LVS"}, "FLOAT3", -400, 200), -300, 0)
        B.out(m, B.op(m, unreal.MaterialExpressionMultiply, k, B.hlsl(m, "return D * pow(1.0 - S.a, 3.0);", {"D": B.day_factor(m, -400, 300, 0.02), "S": sink}, "FLOAT1", -250, 300), -100, 0), P.MP_EMISSIVE_COLOR)
        B.out(m, B.hlsl(m, "return lerp(float3(0.004, 0.022, 0.009), S.rgb, S.a);", {"S": sink}, "FLOAT3", 0, 100), P.MP_BASE_COLOR)
        B.out(m, B.hlsl(m, "return lerp(0.05, 1.0, S.a);", {"S": sink}, "FLOAT1", 0, 300), P.MP_ROUGHNESS)
        B.out(m, B.const(m, 0.65, 0, 400), P.MP_SPECULAR)
    elif kind == "shark":                        # drawn in the axes of the body (metres, +x to the nose), so nothing is stretched. Vertex colour: 1 - green = how far down the flank, 1 - blue = mouth
        lp, vc = _exclude_offsets(ex("LocalPosition")), ex("VertexColor", -900, 100)
        two = [B.sample(m, NOISE, B.hlsl(m, f"float3 l = LWCToFloat(L) * 0.01; return {q};", {"L": lp}, "FLOAT2", -700, 200 + 100 * i), -500, 200 + 200 * i, linear=True)
               for i, q in enumerate(("float2(l.x * 0.31, l.z * 0.5 + abs(l.y) * 0.35)", "float2(l.x * 1.9, l.z * 2.6 + l.y * 2.2)"))]
        ins = {"L": lp, "C": (vc, ""), "A": (two[0], "RGB"), "F": (two[1], "RGB")}
        k = B.hlsl(m, """float3 l = LWCToFloat(L) * 0.01;
float k = 1.0 - C.g, mouth = 1.0 - C.b;                                 // 0 = back, 1 = belly
float e = k + (A.r - 0.5) * 0.16 + (F.r - 0.5) * 0.10;
float3 c = lerp(float3(0.115, 0.130, 0.135), float3(0.200, 0.215, 0.205), smoothstep(0.05, 0.52, e));
c = lerp(c, float3(0.60, 0.61, 0.56), smoothstep(0.50, 0.68, e));
float bar = sin(l.x * 11.0 + (A.r - 0.5) * 2.6 + k * 1.5);              // the tiger's bars, strongest on the flank in front of the tail
c *= 1.0 - 0.30 * smoothstep(0.0, 0.9, bar) * smoothstep(0.06, 0.22, k) * smoothstep(0.62, 0.42, k) * smoothstep(1.45, 0.6, l.x);
float g = (1.66 - l.x + 0.10 * k) / 0.088;                              // five gill slits
float slit = smoothstep(0.20, 0.06, abs(frac(g) - 0.5)) * step(0.0, g) * step(g, 5.0) * smoothstep(0.30, 0.36, k) * smoothstep(0.70, 0.62, k);
c *= 1.0 - 0.85 * slit;
c = lerp(c, float3(0.055, 0.012, 0.012), smoothstep(0.3, 0.7, mouth));
c *= 0.86 + 0.28 * F.r;
return float4(c, slit);""", ins, "FLOAT4", -200, 0)
        B.out(m, B.hlsl(m, "return lerp(K.rgb, S.rgb, S.a * 0.92);", {"K": k, "S": sink}, "FLOAT3", -50, 0), P.MP_BASE_COLOR)
        B.out(m, B.hlsl(m, "return 0.16 + 0.16 * F.r;", {"F": (two[1], "RGB")}, "FLOAT1", -100, 300), P.MP_ROUGHNESS)
        B.out(m, B.hlsl(m, "return C.r;", {"C": (vc, "")}, "FLOAT1", -100, 400), P.MP_AMBIENT_OCCLUSION)
    elif kind == "foam":                         # at the waterline of what stands in the sea: egg_wash_* (Tools/build_landmarks.py, foam)
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", True)
        wp, tm, vc = ex("WorldPosition"), ex("Time", -900, 100), ex("VertexColor", -900, 200)
        F = unreal.load_asset("/Game/Flight/Textures/T_Foam")
        a, b = (B.sample(m, F, B.hlsl(m, f"float2 p = LWCToFloat(P).xy * 0.01; return {q};", {"P": wp, "T": tm}, "FLOAT2", -700, 150 * i), -500, 200 * i, linear=True)
                for i, q in enumerate(("p / 3.7 + float2(0.021, -0.013) * T", "p.yx / 9.1 + float2(-0.011, 0.008) * T")))
        slow = B.sample(m, NOISE, B.hlsl(m, "return LWCToFloat(P).xy / 1300.0 + float2(0.004, 0.003) * T;", {"P": wp, "T": tm}, "FLOAT2", -700, 400), -500, 400, linear=True)
        ins = {"A": (a, "RGB"), "Q": (b, "RGB"), "C": (vc, ""), "S": (slow, "RGB")}
        # vertex colour: green = distance to the outline of the body (0.5 = on it, 1 = `wide` metres outside), blue = wide / 8, 1 - red = wake; UV.x = dark body under the surface.
        # From the water up: a veil in the colour of the sea that hides where the refraction tears the outline, the dark body, then foam in threads that thins out
        bed = B.sample(m, B.MAP["depth"], B.hlsl(m, f"return (LWCToFloat(P).xy - {B.MAP['x0']:.1f}) / {B.MAP['extent']:.1f};", {"P": wp}, "FLOAT2", -700, 800), -500, 800, linear=True) if SWELL else None
        if bed:
            bed.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
        ins.update(UV=ex("TextureCoordinate", -900, 900), Bed=(bed, "R") if bed else B.const(m, 1.0, -500, 800))
        head = """float wide = C.b * 8.0, u = (C.g - 0.5) * 2.0, e = u * wide, n = A.r * 0.62 + Q.r * 0.38;
float gap = smoothstep(0.30, 0.70, S.g);
float t = lerp(0.16, 0.92, pow(saturate(u), 0.60)) + gap * 0.18;
float lace = smoothstep(t, t + 0.20, n) * smoothstep(1.0, 0.75, u);
float w = min(wide * 0.10, 0.16) * (0.35 + 1.3 * S.r);
float ring = smoothstep(w, w * 0.3, abs(e - w * 0.3)) * smoothstep(0.75, 0.35, gap - n * 0.4);
float s = 1.0 - C.r, trail = smoothstep(1.0 - s * 0.72, 1.18 - s * 0.72, n) * smoothstep(0.02, 0.2, s);
float k = saturate(max(max(lace, ring), trail)) * 0.90;
float veil = 0.72 * smoothstep(0.75, 0.0, u) * smoothstep(-1.0, -0.2, u), body = saturate(UV.x) * 0.40;
float under = 1.0 - (1.0 - veil) * (1.0 - body), a = k + (1.0 - k) * under;
"""
        B.out(m, B.op(m, unreal.MaterialExpressionMultiply, B.hlsl(m, head + """float deep = Bed * Bed * 30.0;
float3 sea = lerp(float3(0.003, 0.045, 0.085), float3(0.55, 0.50, 0.40), exp(-deep * float3(0.80, 0.16, 0.10)) * smoothstep(16.0, 3.0, deep)) * float3(0.55, 0.72, 0.80);
sea = lerp(sea, sea * 0.22 + float3(0.004, 0.012, 0.016), body);
return lerp(sea, lerp(float3(0.50, 0.64, 0.68), float3(0.82, 0.86, 0.88), n), k / max(a, 0.01));""", ins, "FLOAT3", -300, 0), B.day_factor(m, -300, 300, 0.02), -100, 0), P.MP_EMISSIVE_COLOR)
        B.out(m, B.hlsl(m, head + "return a;", ins, "FLOAT1", -300, 400), P.MP_OPACITY)
        if SWELL:                                # rides on the swell
            flat = ex("WorldPosition", -900, 600)
            flat.set_editor_property("world_position_shader_offset", unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
            B.out(m, B.hlsl(m, "return float3(0, 0, H);", {"H": B.sea_height(m, flat, -700, 600)}, "FLOAT3", -300, 600), P.MP_WORLD_POSITION_OFFSET)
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
        v, r = ("float2(UV.x * 1.1, UV.y * 0.30 - T * 0.42)", "float2(UV.x * 2.6 + 0.3, UV.y * 0.75 - T * 0.80)") if kind == "flame" else ("float2(UV.x * 0.5, UV.y * 0.8 - T * 0.05)", "float2(UV.x * 1.0 + 0.3, UV.y * 1.7 - T * 0.09)")
        a, b = (B.sample(m, NOISE, B.hlsl(m, f"return {q};", {"UV": uv, "T": tm}, "FLOAT2", -700, 100 * i), -500, 200 * i, linear=True) for i, q in enumerate((v, r)))
        ins = {"UV": uv, "A": (a, "RGB"), "Q": (b, "RGB"), "N": ex("VertexNormalWS", -900, 300), "V": ex("CameraVectorWS", -900, 400)}
        rim = "float f = saturate(dot(normalize(N), V)); f = f * f * (3.0 - 2.0 * f); float n = A.r * 0.6 + Q.r * 0.4; float h = UV.y;\n"          # soft towards the outline of the shell
        if kind == "flame":
            k = B.hlsl(m, rim + "float k = smoothstep(0.22 + h * 0.50, 1.05 + h * 0.45, n + f * 0.42) * f * f * (1.0 - h * h); return float3(1.0, 0.20 + 0.50 * k, 0.015 + 0.32 * k * k) * (k * 2.2 + k * k * 4.5);", ins, "FLOAT3", -200, 0)
            B.out(m, k, P.MP_EMISSIVE_COLOR)
        else:
            k = B.hlsl(m, rim + "return smoothstep(-0.25, 1.10, n) * f * f * smoothstep(0.0, 0.18, h) * pow(1.0 - h, 1.5) * 0.62;", ins, "FLOAT1", -200, 200)
            B.out(m, k, P.MP_OPACITY)
            B.out(m, B.op(m, unreal.MaterialExpressionMultiply, B.const(m, (0.42, 0.42, 0.44), -400, 0), B.day_factor(m, -400, 0, 0.02), -100, 0), P.MP_EMISSIVE_COLOR)
    else:                                        # "camp", "path", "apron": decals
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
        if kind == "camp":
            s = B.sample(m, texture("Tools/out/textures/landmarks/T_LmCampGround_D.png", "D", 1024), None, -600, 0)
            B.out(m, s, P.MP_BASE_COLOR, "RGB")
            B.out(m, s, P.MP_OPACITY, "A")
        elif kind == "shade":                    # soft shadow on the sea floor under what swims
            B.out(m, B.const(m, (0.0, 0.012, 0.018), -400, 0), P.MP_BASE_COLOR)
            B.out(m, B.hlsl(m, "float2 q = (UV - 0.5) * 2.0; float r = length(q); return pow(saturate(1.0 - r), 1.4) * 0.62;", {"UV": ex("TextureCoordinate")}, "FLOAT1", -200, 300), P.MP_OPACITY)
        elif kind == "contact":                  # where something heavy lies on the sand: dark next to it, gone a little further out
            B.out(m, B.const(m, (0.070, 0.050, 0.032), -400, 0), P.MP_BASE_COLOR)
            z = B.sample(m, NOISE, B.hlsl(m, "return LWCToFloat(P).xy / 500.0;", {"P": ex("WorldPosition")}, "FLOAT2", -700, 200), -500, 200, linear=True)
            B.out(m, B.hlsl(m, "float2 q = abs(UV - 0.5) * 2.0; float r = pow(q.x * q.x * q.x + q.y * q.y * q.y, 0.3333) + (N.r - 0.5) * 0.35; return smoothstep(1.0, 0.45, r) * 0.72;", {"UV": ex("TextureCoordinate", -900, 300), "N": (z, "RGB")}, "FLOAT1", -200, 300), P.MP_OPACITY)
        elif kind == "prints":                   # a trail of footprints in the sand, 26 x 3 m, that fades at both ends
            B.out(m, B.const(m, (0.085, 0.062, 0.040), -400, 0), P.MP_BASE_COLOR)
            z = B.sample(m, NOISE, B.hlsl(m, "return UV * float2(4.0, 0.5);", {"UV": ex("TextureCoordinate")}, "FLOAT2", -700, 200), -500, 200, linear=True)
            B.out(m, B.hlsl(m, """float a = UV.x * 26.0, k = 0.0;          // (x runs along the decal)
for (int j = -1; j <= 1; j++)
{
    float i = floor(a / 0.85) + j, side = fmod(abs(i), 2.0) * 2.0 - 1.0, h = frac(sin(i * 12.9898) * 43758.5453);
    float2 q = float2(a - (i + 0.5) * 0.85 - (h - 0.5) * 0.14, (UV.y - 0.5) * 3.0 - 0.55 * sin(i * 0.36) - 0.25 * sin(i * 0.93) - side * 0.17);
    q.y -= side * q.x * 0.16;                                             // toes point outwards
    float sole = length(float2(q.x - 0.065, q.y) / float2(0.155, 0.090)), heel = length(float2(q.x + 0.140, q.y) / float2(0.080, 0.068));
    k = max(k, smoothstep(1.25, 0.60, min(sole, heel)) * lerp(0.55, 1.0, h));
}
return k * smoothstep(0.0, 7.0, a) * smoothstep(26.0, 17.0, a) * smoothstep(0.15, 0.45, N.r + 0.15) * 0.95;""", {"UV": ex("TextureCoordinate", -900, 300), "N": (z, "RGB")}, "FLOAT1", -200, 300), P.MP_OPACITY)
        elif kind in ("forest", "yard"):        # soft-edged round patches: litter with moss under the trees at the ruin; dense short grass in the keeper's yard
            wp, uv = ex("WorldPosition"), ex("TextureCoordinate", -900, 300)
            tx = "leaves_forest_ground_diff_2k" if kind == "forest" else "aerial_grass_rock_diff_2k"
            # three turned copies of different size, mixed by a slow noise: one copy showed its squares from the air
            sz = 310.0 if kind == "forest" else 420.0
            three = [B.sample(m, unreal.load_asset("/Game/Flight/Textures/" + tx), B.hlsl(m, f"float2 p = LWCToFloat(P).xy / {sz * k_}; return float2(p.x * {c_} - p.y * {s_}, p.x * {s_} + p.y * {c_}) + {i * 0.37};", {"P": wp}, "FLOAT2", -700, 80 * i), -500, 80 * i)
                     for i, (k_, c_, s_) in enumerate(((1.0, 0.927, 0.375), (1.73, 0.454, 0.891), (3.37, -0.588, 0.809)))]
            mixer = B.sample(m, NOISE, B.hlsl(m, "return LWCToFloat(P).yx / 2300.0 + 0.41;", {"P": wp}, "FLOAT2", -700, 600), -500, 600, linear=True)
            g = B.hlsl(m, """float a = smoothstep(0.38, 0.62, M.r), b = smoothstep(0.38, 0.62, M.g);
float3 c = lerp(lerp(G0, G1, a), G2, 0.25 + 0.45 * b);
return lerp(c, dot(c, 0.333) * 0.35 + 0.10, 0.35);""", {"M": (mixer, "RGB"), **{f"G{i}": (t_, "RGB") for i, t_ in enumerate(three)}}, "FLOAT3", -350, 100)
            z = B.sample(m, NOISE, B.hlsl(m, "return LWCToFloat(P).xy / 5300.0;", {"P": wp}, "FLOAT2", -700, 200), -500, 200, linear=True)
            y_ = B.sample(m, NOISE, B.hlsl(m, "return LWCToFloat(P).yx / 1100.0;", {"P": wp}, "FLOAT2", -700, 400), -500, 400, linear=True)
            ins = {"G": g, "N": (z, "RGB"), "F": (y_, "RGB"), "UV": uv}
            green = "smoothstep(0.35, 0.65, N.r * 0.6 + F.r * 0.4)" if kind == "forest" else "lerp(0.7, 1.0, smoothstep(0.3, 0.6, N.r * 0.5 + F.r * 0.5))"
            a_, b_ = ("float3(0.85, 0.80, 0.62)", "float3(0.34, 0.52, 0.12)") if kind == "forest" else ("float3(1.05, 0.95, 0.55)", "float3(0.50, 0.74, 0.20)")
            B.out(m, B.hlsl(m, f"float l = dot(G, 0.333); return lerp(lerp(l.xxx, G, 0.7) * 1.3 * {a_}, l * {b_} * 1.35, {green}) * (0.75 + 0.5 * F.r);", ins, "FLOAT3", -200, 0), P.MP_BASE_COLOR)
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
                # laid out in the world, not by the decal's UV (its axes are swapped: the bed lay across the word). q = metres along and across the word;
                # the mask of the letters (Tools/make_landmark_textures.py cane) covers 250 x 62.5 m
                v_ = json.load(open(os.path.join(B.TOOLS_OUT, "island_meta.json")))["pois"]["village"]["pos"]
                y_ = B.sample(m, NOISE, B.hlsl(m, "return LWCToFloat(P).yx / 4100.0;", {"P": wp}, "FLOAT2", -700, 400), -500, 400, linear=True)
                q_ = f"float2 w = LWCToFloat(P).xy * 0.01 - float2({v_[0] - 0.38 * 520:.2f}, {v_[1] + 0.93 * 520:.2f}); float2 q = float2(dot(w, float2(0.92718, 0.37461)), dot(w, float2(-0.37461, 0.92718)));\n"
                k_ = B.sample(m, texture("Tools/out/textures/landmarks/T_LmCane_R.png", "R", 1024), B.hlsl(m, q_ + "return saturate(q / float2(250.0, 62.5) + 0.5);", {"P": wp}, "FLOAT2", -700, 600), -500, 600, linear=True)
                k_.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
                f2_ = B.sample(m, NOISE, B.hlsl(m, "return LWCToFloat(P).xy / 1270.0 + 0.31;", {"P": wp}, "FLOAT2", -700, 800), -500, 800, linear=True)
                ins.update(F=(y_, "RGB"), F2=(f2_, "RGB"), K=(k_, "RGB"), P=wp)
                edge = q_ + """float2 e = abs(q) - float2(118.0, 30.0); float d = -(length(max(e, 0.0)) + min(max(e.x, e.y), 0.0)) + 3.0 + clamp((F.r - 0.5) * 24.0, -7.0, 7.0) + clamp((F2.r - 0.5) * 16.0, -5.0, 5.0);          // metres inside the edge of the field, eaten into by the meadow
"""
                B.out(m, B.hlsl(m, edge + """float l = dot(G, 0.333), row = 0.5 + 0.5 * sin((q.y + (F.g - 0.5) * 0.7) * 6.2832 / 1.5);
float3 c = lerp(l.xxx, G, 0.45) * float3(0.50, 0.36, 0.25) * (0.42 + 0.80 * row) * (0.75 + 0.5 * F.r);          // dark ploughed soil, furrows along the word
c = lerp(c, float3(0.055, 0.115, 0.018) * (0.5 + 0.9 * row), smoothstep(0.35, 0.65, K.r));          // under the cane
float weed = smoothstep(7.0, 0.5, d + (F2.g - 0.5) * 9.0) * 0.85 + 0.35 * smoothstep(0.55, 0.75, F2.r);          // the outer furrows are overgrown
return lerp(c, float3(0.075, 0.105, 0.028) * (0.6 + 0.8 * F2.b), saturate(weed) * (1.0 - smoothstep(0.35, 0.65, K.r)));""", ins, "FLOAT3", -200, 0), P.MP_BASE_COLOR)
                B.out(m, B.hlsl(m, edge + "return smoothstep(-0.8, 3.2, d + (dot(G, 0.333) - 0.3) * 4.0) * 0.97;", ins, "FLOAT1", -200, 300), P.MP_OPACITY)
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


def camp_fire(spawn, x, y, z, folder="Places/EasterEggs"):
    """the light of the pirates' fire: by day a tint on what lies within two metres, after dusk (tag NightLight, FlightDayNight) on the whole camp"""
    for name, tag, up, candela, radius, far in (("LandmarkCampFire", "NightLight", 1.5, 70.0, 1000.0, 60000.0), ("LandmarkCampGlow", None, 0.7, 2.2, 230.0, 8000.0)):
        li = spawn(unreal.PointLight, (x * 100, y * 100, (z + up) * 100), (0, 0, 0), name)
        for prop, val in (("intensity_units", unreal.LightUnits.CANDELAS), ("intensity", candela), ("attenuation_radius", radius), ("source_radius", 25.0), ("light_color", unreal.Color(r=255, g=128, b=46)),
                          ("cast_shadows", False), ("max_draw_distance", far), ("max_distance_fade_range", far * 0.2), ("mobility", unreal.ComponentMobility.MOVABLE)):
            li.point_light_component.set_editor_property(prop, val)
        if tag:
            li.tags = [unreal.Name(tag)]
        li.set_folder_path(folder)


def shade(spawn, actor, along, lateral, folder="Places/EasterEggs", below=8.0):
    """soft shadow on the sea floor that swims along with the actor"""
    import kit
    p, yaw = actor.get_actor_location(), actor.get_actor_rotation().yaw
    d = kit.ground_decal(spawn, "LandmarkShade" + actor.get_actor_label(), special("shade"), p.x / 100, p.y / 100, p.z / 100 - below, yaw, along, lateral, 7.0, 4)
    d.root_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    d.set_folder_path(folder)
    k = unreal.AttachmentRule.KEEP_WORLD
    d.attach_to_actor(actor, "", k, k, k, False)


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
    if name == "egg_letters":                    # reduced, they broke into white splinters from afar
        lods_ = LODS[:1]
    if name.startswith("egg_wash"):              # the distance to the outline is in its points
        lods_ = LODS[:1]
    if name.startswith(("egg_tentacle", "egg_kraken")):          # their curves are seen against the sky
        lods_ = ((1.0, 1.0), (0.50, 0.45), (0.20, 0.18), (0.04, 0.06))
    if name in ("egg_catalina", "egg_shark", "egg_electra", "egg_duck", "egg_turtle", "egg_bottle"):          # smooth outlines against bright water
        lods_ = ((1.0, 1.0), (0.50, 0.14), (0.20, 0.07), (0.06, 0.03))
    if name == "egg_galleon":                    # 34 m in radius: the second one takes over at 60 m
        lods_ = ((1.0, 1.0), (0.45, 0.95), (0.16, 0.30), (0.04, 0.08))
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
    return instance("M_Egg" + slot[2:], s, J["sets"])


def _json():
    J = json.load(open(os.path.join(ROOT, "Tools", "landmark_materials.json"), encoding="utf-8"))
    texture(J["sets"]["stone"]["R"], "R", 2048)
    return J


def load(only=None):
    """{name: StaticMesh} with their materials"""
    J = _json()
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
                cache[slot] = special(s["special"]) if "special" in s else instance(slot, s, J["sets"])
            if m.get_material(i) != cache[slot]:
                m.set_material(i, cache[slot])
                changed = True
        if changed and not EAL.save_loaded_asset(m, False) and os.path.exists(_stamp_file("mesh_" + name)):
            os.remove(_stamp_file("mesh_" + name))
    return res
