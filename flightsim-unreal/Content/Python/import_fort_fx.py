"""Imports the atlas of smoke, spray and lamps of Isla Tormenta (Tools/make_fort_fx.py) and builds its material.

    SSF_AGENT=fort_effects python Tools/dev/ssf.py py Content/Python/import_fort_fx.py
"""
import os

import unreal

import build_level as B

DEST = "/Game/Flight/Fort/Effects"
SRC = os.path.join(B.PROJ, "Tools", "out", "fort_fx")
MEL, EAL, MP = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.MaterialProperty

# light: six pictures of the same smoke, each lit from one side; the sun is the mixture of the three it stands between
SHADER = """
float4 a = lerp(Texture2DSample(TA, TASampler, U0), Texture2DSample(TA, TASampler, U1), M.x);
float4 b = lerp(Texture2DSample(TB, TBSampler, U0), Texture2DSample(TB, TBSampler, U1), M.x);
float3 X = normalize(Tx), Z = normalize(Tz), Y = cross(Z, X);
float side = S.y < 0.0 ? -1.0 : 1.0, soft = saturate((SD - PD) / max(abs(S.y), 1.0));
soft *= soft * (3.0 - 2.0 * soft);
float3 l = float3(dot(Sun.xyz, X) * side, dot(Sun.xyz, Y), -dot(Sun.xyz, Z));
float3 p = max(l, 0.0), q = max(-l, 0.0);
float direct = dot(p * p, a.rgb) + dot(q * q, b.rgb) + 0.9 * b.b * pow(q.z, 5.0);      // thin smoke before the sun shines
float all = (a.r + a.g + a.b + b.r + b.g + b.b) / 6.0;
float3 tint = C.rgb;
float3 light = SunCol.rgb * direct + SkyCol.rgb * (0.65 * a.g + 0.55 * all) + (SunCol.rgb * max(Sun.z, 0.0) * 0.10 + SkyCol.rgb * 0.15) * b.g;
light += float3(1.0, 0.36, 0.09) * max(S.x, 0.0) * Fire * 0.25 * (b.g + 0.3 * all);
float alpha = a.a * C.a * soft;
float h = b.a * M.y;
float3 glow = S.x < -0.5 ? tint * h : (float3(1.0, 0.20, 0.025) * h + float3(1.0, 0.55, 0.13) * h * h * 1.4 + float3(0.7, 0.8, 0.6) * h * h * h * h) * C.a;
glow *= Fire * soft;
float cover = S.x < -0.5 ? 0.0 : saturate(h * 1.3) * C.a * soft;      // a flame hides what is behind it, or it turns pale before the sky
return float4(tint * light * alpha + glow, max(alpha, cover));
"""


def texture(name):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = os.path.join(SRC, name + ".png"), DEST, name
    t.automated = t.replace_existing = t.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    x = unreal.load_asset(f"{DEST}/{name}")
    x.set_editor_property("srgb", False)
    x.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
    x.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_EFFECTS)
    x.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    x.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    EAL.save_loaded_asset(x)
    return x


def vector(m, name, v, y):
    e = B.expr(m, unreal.MaterialExpressionVectorParameter, -900, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", unreal.LinearColor(*v))
    return e


def uv(m, i, y):
    e = B.expr(m, unreal.MaterialExpressionTextureCoordinate, -900, y)
    e.set_editor_property("coordinate_index", i)
    return e


def material(ta, tb):
    path = f"{DEST}/M_FortFx"
    m = unreal.load_asset(path) or unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_FortFx", DEST, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ALPHA_COMPOSITE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("apply_cloud_fogging", True)
    E = unreal
    col = B.expr(m, E.MaterialExpressionVertexColor, -900, 0)
    rgba = B.expr(m, E.MaterialExpressionAppendVector, -750, 0)
    MEL.connect_material_expressions(col, "", rgba, "A")
    MEL.connect_material_expressions(col, "A", rgba, "B")
    r = B.hlsl(m, SHADER, {
        "TA": B.tex_object(m, ta, -900, 100), "TB": B.tex_object(m, tb, -900, 200),
        "U0": uv(m, 0, 300), "U1": uv(m, 1, 380), "M": uv(m, 2, 460), "S": uv(m, 3, 540), "C": rgba,
        "Tx": B.expr(m, E.MaterialExpressionVertexTangentWS, -900, 620), "Tz": B.expr(m, E.MaterialExpressionVertexNormalWS, -900, 700),
        "SD": B.expr(m, E.MaterialExpressionSceneDepth, -900, 780), "PD": B.expr(m, E.MaterialExpressionPixelDepth, -900, 860),
        "Sun": vector(m, "SunDir", (0, 0, 1, 0), 940), "SunCol": vector(m, "SunCol", (3, 2.9, 2.8, 0), 1020), "SkyCol": vector(m, "SkyCol", (0.6, 0.8, 1.1, 0), 1100),
        "Fire": B.scalar_param(m, "Fire", 6.0, -900, 1180)}, "FLOAT4")
    B.out(m, B.mask(m, r, "rgb", -250, 0), MP.MP_EMISSIVE_COLOR)
    B.out(m, B.mask(m, r, "a", -250, 200), MP.MP_OPACITY)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    s = MEL.get_statistics(m)
    unreal.log(f"[fort_fx] M_FortFx: {s.num_pixel_shader_instructions} pixel, {s.num_vertex_shader_instructions} vertex instructions, {s.num_pixel_texture_samples} samples")


material(texture("T_FortFxA"), texture("T_FortFxB"))
unreal.log("[fort_fx] DONE")
