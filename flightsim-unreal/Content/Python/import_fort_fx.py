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
light *= lerp(0.45, 1.22, saturate(a.g * 1.7));      // folds
float2 e = frac(U0 * float2(8.0, 4.0)) * 2.0 - 1.0;
float alpha = 0.0, ball = 0.0;
if (S.x > -0.5)
{
    // soft smoke; a slow noise only frays its edge and opens a few thin places. S.x = glow + 0.25 + 4 * number of the puff (0.25: these numbers are rounded on the way)
    float num = floor(S.x * 0.25);
    float2 at = float2(frac(num * 0.618), frac(num * 0.381));
    float n = Texture2DSampleLevel(N, NSampler, e * 0.20 + at + float2(0.0, Time * 0.025), 2.0).r * 0.6 + Texture2DSampleLevel(N, NSampler, e * 0.47 - at + float2(Time * 0.02, Time * 0.045), 2.0).r * 0.4;
    alpha = a.a * C.a * soft * lerp(1.0, smoothstep(0.25, 0.75, n + (a.a - 0.45) * 0.55), lerp(0.75, 0.30, saturate((abs(S.y) - 230.0) / 120.0)));      // the large ones of the fight stay closed
    light *= 0.80;      // never brighter than the clouds behind it
    if (S.x > 63.5)      // a fireball: M.y = how hot. Fire shows in the thick places and in the cracks of the soot, less and less
    {
        float hot = saturate(M.y), big = Texture2DSampleLevel(N, NSampler, e * 0.16 + at * 1.7 + float2(0.0, Time * 0.03), 1.0).r;
        ball = saturate((a.a * 0.70 + (big * 0.65 + n * 0.35 - 0.5) * 2.6 + (a.g - 0.35) * 0.55) * (0.35 + 0.95 * hot) - (1.0 - hot) * 0.75) * smoothstep(0.0, 0.12, hot);
        light *= 1.0 - 0.8 * ball;
        alpha = max(alpha, a.a * C.a * soft * ball);
        alpha = lerp(alpha, smoothstep(0.10, 0.42, a.a) * C.a * soft, smoothstep(0.15, 0.55, hot));      // a hot ball is solid and has an edge, like a drawn one
    }
    light += float3(1.0, 0.36, 0.09) * max(S.x - 0.3 - 4.0 * num, 0.0) * Fire * 0.25 * (b.g + 0.3 * all);
}
light += float3(1.0, 0.88, 0.70) * max(-M.y, 0.0) * (0.5 * all + 0.5 * a.g);      // lamps beside it
float r2 = saturate(1.0 - dot(e, e));
float shape = 0.0;
if (S.x < -5.5)      // ring of foam on the water
{
    float r = length(e), w = Texture2DSampleLevel(N, NSampler, e * 0.55 + 0.3, 0.0).r;
    alpha = saturate(1.0 - abs(r - 0.74 - 0.10 * (w - 0.5)) / 0.15) * saturate(0.35 + 1.3 * w) * C.a;
    light = SunCol.rgb * max(Sun.z, 0.0) * 0.45 + SkyCol.rgb * 0.75;
}
else if (S.x < -4.5)      // shock ring
{
    float r = length(e);
    shape = saturate(1.0 - abs(r - 0.86) / (r < 0.86 ? 0.11 : 0.05));
    shape *= shape;
}
else if (S.x < -2.5)      // glare of a lamp, uneven all round; under -3.5 its long broken reflection on the water
{
    float r = length(e);
    float2 uw = S.x < -3.5 ? float2(e.x * 0.05 + abs(S.y), e.y * 4.2 + Time * 0.07) : e / max(r, 0.01) * 0.11 + 0.37;
    float w = Texture2DSampleLevel(N, NSampler, uw, S.x < -3.5 ? 0.0 : 2.0).r;
    float w2 = Texture2DSampleLevel(N, NSampler, float2(abs(S.y) * 1.7 + e.x * 0.11, e.y * 9.5 - Time * 0.11), 0.0).r;
    float q = S.x < -3.5 ? abs(e.x + (w - 0.5) * 0.9) * lerp(3.4, 1.5, w2) : 0.0;      // single glints of uneven width on the slopes of the waves, not a column
    shape = S.x < -3.5 ? saturate(1.0 - q * q) * saturate(1.0 - e.y * e.y) * (0.04 + smoothstep(0.42, 0.95, w * 0.55 + w2 * 0.45 + 0.12 * (1.0 - abs(e.y)))) : r2 * r2 * lerp(0.35, 1.45, w * w) / (1.0 + 34.0 * r * r);
}
float h = (S.x < -2.5 ? shape : S.x < -1.5 ? r2 * r2 * r2 : b.a) * max(M.y, 0.0);      // sparks and coals are a few pixels wide, there the atlas is only a flat square
float3 glow = S.x < -0.5 ? tint * h : (float3(1.0, 0.17, 0.016) * h + float3(1.0, 0.50, 0.10) * h * h * 1.6 + float3(0.95, 0.85, 0.50) * h * h * h * h * 1.5) * C.a;
glow *= Fire * soft;
if (ball > 0.0) glow = (float3(1.0, 0.14, 0.012) * ball * 0.50 + float3(1.0, 0.44, 0.06) * ball * ball * 0.52 + float3(1.0, 0.78, 0.36) * pow(ball, 7.0) * 0.40) * Fire * alpha;
float cover = S.x < -0.5 ? 0.0 : saturate(h * 1.7) * C.a * soft;      // a flame hides what is behind it, or it turns pale before the sky
return float4(tint * light * alpha + glow, max(alpha, cover));
"""


# the foam behind a boat: R = pixel of the flat band from the camera (cm), W = the same in the world. The sea that is really seen there lies on the same ray at the depth SD
WAKE = """
float3 d = R * (SD / max(PD, 1.0) - 1.0);
float2 dir = normalize(Tx.xy), side = float2(-dir.y, dir.x), w = (W.xy + d.xy) * 0.01;
float s = U0.x - dot(d.xy, dir) * 0.01, y = abs(U0.y + dot(d.xy, side) * 0.01), z = (W.z + d.z) * 0.01;
float fast = saturate(U1.y), age = U1.x * clamp(s / max(U0.x, 0.5), 0.0, 1.5) * (0.40 + 0.60 * fast), beam = U2.x, len = U2.y;
float on = smoothstep(1.7, 1.0, abs(z)) * step(-1.0, s) * smoothstep(23.0, 16.0, age);
on *= 1.0 - smoothstep(0.50, 0.40, y / beam) * smoothstep(len, len * 0.92, s) * smoothstep(0.0, len * 0.25, s);      // the hull itself
on *= 1.0 - smoothstep(0.25, 0.55, z) * smoothstep(0.75, 0.62, y / beam) * smoothstep(-1.0, 0.0, s) * smoothstep(len + 1.5, len + 0.5, s);      // what stands up out of the water there is the ship
float big = Texture2DSampleLevel(F, FSampler, w / 19.0, 1.0).g, huge = Texture2DSampleLevel(F, FSampler, w.yx / 47.0 + 0.4, 2.0).g;
float2 bent = w + (float2(big, huge) - 0.5) * 5.0;      // three sizes, turned and bent, so that no cell comes twice the same
float a1 = Texture2DSample(F, FSampler, bent / 8.3 + 0.2).r, a2 = Texture2DSample(F, FSampler, float2(bent.x * 0.80 - bent.y * 0.60, bent.x * 0.60 + bent.y * 0.80) / 3.1).r;
float flat_ = saturate((length(ddx(w)) + length(ddy(w))) * 0.45);      // from afar and seen flat the holes are smaller than a pixel: white water, not dashes
float lace = lerp(a1 * 0.58 + a2 * 0.42, 0.52, flat_ * 0.8), torn = lerp(0.45, 1.18, smoothstep(0.25, 0.65, huge * 0.6 + big * 0.4));
float b = s - len * 0.90;
float wc = beam * (0.46 + 0.58 * (1.0 - exp(-max(b, 0.0) / (6.0 * beam)))) * (0.70 + 0.65 * big);
float core = smoothstep(wc * 1.15, wc * 0.35, y) * smoothstep(0.0, 1.5, b);
float c = core * (1.25 * exp(-age / 5.0) + 0.55 * exp(-age / 11.0) * torn);
float ya = beam * 0.34 * saturate(s / (len * 0.22)) + 0.30 * max(s - len * 0.18, 0.0) + (big - 0.5) * 0.10 * min(s, 14.0);
float o = y - ya, wa = 0.60 + 0.085 * min(s, 60.0);
float arm = (o > 0.0 ? exp(-o * o / (0.16 * wa * wa)) : exp(o / (1.25 * wa))) * smoothstep(-0.5, 0.8, s) * exp(-max(age - 1.2, 0.0) / 6.0) * saturate(0.60 + fast * 1.0) * lerp(1.0, torn, saturate(s / 20.0));
float ws = 0.07 * s + 1.2, eo = (y - 0.33 * s) / ws;      // the waves that run out to both sides, one behind the other
float env = exp(-eo * eo) * smoothstep(2.0, 12.0, s) * smoothstep(125.0, 50.0, s) * saturate(0.55 + fast) * on;
float cr = sin((y * 0.82 - s * 0.57) * 6.2832 / (2.2 + 4.0 * fast) + (big - 0.5) * 3.0) * env;
float edge = max(max(c, arm * 0.95), saturate(cr - 0.35) * 0.9 * exp(-age / 6.0)), t = 0.98 - edge * 1.15;      // closed where it is churned, then holes, at last a thin veil: what is left of the lace fades instead of standing there as white flakes
float foam = smoothstep(t - 0.12 - 0.25 * flat_, t + 0.46 + 0.45 * flat_, lace) * smoothstep(0.10, 0.75, edge) * on;
float milk = saturate(core * exp(-age / 6.0) * (0.72 + 0.28 * fast) + arm * 0.30) * on * (0.6 + 0.5 * big);      // air under the surface: turquoise and dull
float3 L = SunCol.rgb * (0.27 * saturate(Sun.z) + 0.03) + SkyCol.rgb * 0.42;
float f = foam * (0.60 + 0.36 * edge);
float4 o4 = float4(L * (float3(0.86, 0.90, 0.91) * (0.82 + 0.25 * a2) * f + float3(0.19, 0.47, 0.49) * milk * (1.0 - f)), f + milk * 0.62 * (1.0 - f));
return o4 + (1.0 - o4.a) * float4(SkyCol.rgb * float3(0.11, 0.17, 0.20) * max(cr, 0.0) + L * float3(0.004, 0.020, 0.035) * max(-cr, 0.0), 0.32 * max(cr, 0.0) + 0.42 * max(-cr, 0.0));
"""


# a lamp at night: D0 = this side of its box from the lamp (cm), R = from the camera; the surface behind lies on the same ray. As a light of the engine: candela / d2 * colour / pi
GLOW = """
float3 d = float3(U0, U1.x) + R * (SD / max(PD, 1.0) - 1.0);
float dd = dot(d, d), q = dd / (U2.x * U2.x), w = saturate(U3.y < 0.0 ? 1.0 - q : 1.0 - q * q);
if (w <= 0.0) return float3(0, 0, 0);
float3 to = d / sqrt(max(dd, 1.0)), n = normalize(Nrm.xyz + 1e-4);
float cone = U3.x < -1.5 ? 1.0 : saturate((dot(normalize(Dir), to) - U3.x) / max(U2.y - U3.x, 1e-3));
float3 base = Base.rgb;
bool own = max(base.r, max(base.g, base.b)) < 0.006;
if (own) base = U3.y > 1e4 ? 0.05 : 0.0;      // the arc in the workshop, whose walls carry their light in them and have no colour here
return base * C.rgb * ((U3.y < 0.0 ? U1.y : U1.y * 1e4 / (dd + U3.y)) * w * w * cone * cone * (U3.x < -1.5 ? 1.0 : 0.90 + 0.10 * sin(to.x * 23.0 + 5.0 * sin(to.y * 9.0)) * sin(to.y * 19.0 + 4.0 * sin(to.x * 11.0))) * (own || dot(Nrm.xyz, Nrm.xyz) < 0.1 ? 0.5 : U3.x < -1.5 ? saturate((dot(n, -to) + 0.3 + step(0.2, C.b) * exp(-dd / 9e4)) / 1.3) : saturate(dot(n, -to))) / 3.14159);
"""

# the fixed lamps of the base together: the map (FortEffects.cpp, MakeLampMap) holds direction times strength one metre over the ground, and the height of the ground
LAMP_MAP = """
float3 d = (float3(U0, U1.x) + R * (SD / max(PD, 1.0) - 1.0)) * 0.01;      // metres from the middle of the map
float2 uv = d.xy / float2(760.0, 1340.0) + 0.5;
float4 l = Texture2DSampleLevel(M, MSampler, saturate(uv), 0.0);
float e = length(l.xyz), h = d.z - l.w;
float3 base = Base.rgb;
if (max(base.r, max(base.g, base.b)) < 0.006) base = 0.0;      // rooms carry their light in them
float side = dot(Nrm.xyz, Nrm.xyz) < 0.1 ? 0.5 * e : max(dot(Nrm.xyz, l.xyz) + 0.3 * e, 0.0) / 1.3;
float3 tint = lerp(float3(1.0, 0.60, 0.25), float3(0.74, 0.88, 1.0), Texture2DSampleLevel(W, WSampler, saturate(uv), 0.0).r);      // amber lamps, white masts
return base * tint * side * U1.y * smoothstep(15.0, 5.0, h) * smoothstep(-6.0, -2.0, h) / 3.14159;
"""


def texture(name, wrap=False):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = os.path.join(SRC, name + ".png"), DEST, name
    t.automated = t.replace_existing = t.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    x = unreal.load_asset(f"{DEST}/{name}")
    x.set_editor_property("srgb", False)
    x.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
    x.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_EFFECTS)
    for side in ("address_x", "address_y"):
        x.set_editor_property(side, unreal.TextureAddress.TA_WRAP if wrap else unreal.TextureAddress.TA_CLAMP)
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
    m.set_editor_property("enable_responsive_aa", True)      # sparks a pixel wide are smeared to blobs by the smoothing over time otherwise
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
        "N": B.tex_object(m, texture("T_FortNoise", True), -900, 1260), "Time": B.expr(m, E.MaterialExpressionTime, -900, 1340),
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



def wake_material():
    path = f"{DEST}/M_FortWake"
    m = unreal.load_asset(path) or unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_FortWake", DEST, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ALPHA_COMPOSITE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("disable_depth_test", True)        # the waves in front of the flat band carry its foam instead of hiding it
    E = unreal
    rel = B.expr(m, E.MaterialExpressionWorldPosition, -900, 0)
    rel.set_editor_property("world_position_shader_offset", E.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE)
    wp = B.hlsl(m, "return LWCToFloat(P);", {"P": B.expr(m, E.MaterialExpressionWorldPosition, -1100, 100)}, "FLOAT3", -900, 100)
    r = B.hlsl(m, WAKE, {
        "R": rel, "W": wp, "F": B.tex_object(m, unreal.load_asset("/Game/Flight/Textures/T_SeaFoam"), -900, 200),
        "U0": uv(m, 0, 300), "U1": uv(m, 1, 380), "U2": uv(m, 2, 460), "Tx": B.expr(m, E.MaterialExpressionVertexTangentWS, -900, 620),
        "SD": B.expr(m, E.MaterialExpressionSceneDepth, -900, 780), "PD": B.expr(m, E.MaterialExpressionPixelDepth, -900, 860),
        "Sun": vector(m, "SunDir", (0, 0, 1, 0), 940), "SunCol": vector(m, "SunCol", (3, 2.9, 2.8, 0), 1020), "SkyCol": vector(m, "SkyCol", (0.6, 0.8, 1.1, 0), 1100)}, "FLOAT4")
    B.out(m, B.mask(m, r, "rgb", -250, 0), MP.MP_EMISSIVE_COLOR)
    B.out(m, B.mask(m, r, "a", -250, 200), MP.MP_OPACITY)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    s = MEL.get_statistics(m)
    unreal.log(f"[fort_fx] M_FortWake: {s.num_pixel_shader_instructions} pixel, {s.num_vertex_shader_instructions} vertex instructions")




# the simulated flames: how hot -> deep orange, yellow, nearly white; hot gas hides a little of what is behind it
FIRE = """
float2 cell = frac(U0 * float2(8.0, 4.0));
float up = 1.0 - cell.y, seed = S.x;
// noise that climbs with the gas: it pushes the tongue sideways and eats dark gaps into it, more the higher it gets
float n1 = Texture2DSampleLevel(N, NSampler, float2(cell.x * 0.35 + seed, cell.y * 0.42 + Time * 0.62 + seed * 1.7), 1.0).r;
float n2 = Texture2DSampleLevel(N, NSampler, float2(cell.x * 0.80 - seed * 2.3, cell.y * 0.75 + Time * 1.15 + seed), 1.0).r;
float2 push = float2(clamp(cell.x + (n1 - 0.45) * 0.30 * up, 0.01, 0.99) - cell.x, 0.0) / float2(8.0, 4.0);
float h = lerp(Texture2DSample(T, TSampler, U0 + push).r, Texture2DSample(T, TSampler, U1 + push).r, M.x);
h = saturate(h * 1.12 - smoothstep(0.30, 0.75, n2 * 0.6 + n1 * 0.4) * (0.22 + 0.55 * up));
float soft = saturate((SD - PD) / max(abs(S.y), 1.0));
float3 c = float3(1.0, 0.13, 0.010) * h * 1.3 + float3(1.0, 0.46, 0.06) * h * h * 2.3 + float3(1.0, 0.80, 0.38) * pow(h, 6.0) * 1.1;
return float4(c * M.y * soft * 2.3, saturate(h * 1.4) * 0.34 * soft);
"""


def fire_material():
    path, t = f"{DEST}/M_FortFire", texture("T_FortFire")
    m = unreal.load_asset(path) or unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_FortFire", DEST, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ALPHA_COMPOSITE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    E = unreal
    r = B.hlsl(m, FIRE, {"N": B.tex_object(m, unreal.load_asset("/Game/Flight/Textures/T_SeaFoam"), -900, 20), "Time": B.expr(m, E.MaterialExpressionTime, -900, 700), "T": B.tex_object(m, t, -900, 100), "U0": uv(m, 0, 300), "U1": uv(m, 1, 380), "M": uv(m, 2, 460), "S": uv(m, 3, 540),
                         "SD": B.expr(m, E.MaterialExpressionSceneDepth, -900, 780), "PD": B.expr(m, E.MaterialExpressionPixelDepth, -900, 860)}, "FLOAT4")
    B.out(m, B.mask(m, r, "rgb", -250, 0), MP.MP_EMISSIVE_COLOR)
    B.out(m, B.mask(m, r, "a", -250, 200), MP.MP_OPACITY)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    s = MEL.get_statistics(m)
    unreal.log(f"[fort_fx] M_FortFire: {s.num_pixel_shader_instructions} pixel, {s.num_vertex_shader_instructions} vertex instructions")


def glow_material(name="M_FortGlow", code=GLOW, lamps=False):
    path = f"{DEST}/{name}"
    m = unreal.load_asset(path) or unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("disable_depth_test", True)
    E = unreal
    rel = B.expr(m, E.MaterialExpressionWorldPosition, -900, 0)
    rel.set_editor_property("world_position_shader_offset", E.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE)

    def scene(which, y):
        e = B.expr(m, E.MaterialExpressionSceneTexture, -900, y)
        e.set_editor_property("scene_texture_id", which)
        return e
    more = {}
    if lamps:
        t = B.expr(m, E.MaterialExpressionTextureObjectParameter, -900, 1260)
        t.set_editor_property("parameter_name", "Lamps")
        t.set_editor_property("texture", unreal.load_asset(f"{DEST}/T_FortFxB"))      # stands in until the game has made the map
        t.set_editor_property("sampler_type", E.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        more["M"] = t
        t = B.expr(m, E.MaterialExpressionTextureObjectParameter, -900, 1360)
        t.set_editor_property("parameter_name", "Cold")
        t.set_editor_property("texture", unreal.load_asset(f"{DEST}/T_FortFxB"))
        t.set_editor_property("sampler_type", E.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        more["W"] = t
    r = B.hlsl(m, code, {**more,
        "R": rel, "U0": uv(m, 0, 300), "U1": uv(m, 1, 380), "U2": uv(m, 2, 460), "U3": uv(m, 3, 540), "Dir": B.expr(m, E.MaterialExpressionVertexNormalWS, -900, 620),
        "SD": B.expr(m, E.MaterialExpressionSceneDepth, -900, 780), "PD": B.expr(m, E.MaterialExpressionPixelDepth, -900, 860), "C": B.expr(m, E.MaterialExpressionVertexColor, -900, 940),
        "Base": scene(E.SceneTextureId.PPI_BASE_COLOR, 1020), "Nrm": scene(E.SceneTextureId.PPI_WORLD_NORMAL, 1140)}, "FLOAT3")
    B.out(m, r, MP.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    s = MEL.get_statistics(m)
    unreal.log(f"[fort_fx] {name}: {s.num_pixel_shader_instructions} pixel, {s.num_vertex_shader_instructions} vertex instructions")


material(texture("T_FortFxA"), texture("T_FortFxB"))
wake_material()
unreal.log("[fort_fx] DONE")
glow_material()
glow_material("M_FortLampMap", LAMP_MAP, True)
fire_material()
