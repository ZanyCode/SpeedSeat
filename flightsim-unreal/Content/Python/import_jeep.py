"""Imports the jeep (Tools/build_jeep.py -> Tools/out/jeep) and makes their materials.

    python Tools/make_jeep_textures.py
    blender -b -P Tools/build_jeep.py
    UnrealEditor-Cmd.exe SpeedSeatFlight.uproject -ExecutePythonScript=Content/Python/import_jeep.py

Touches neither the level nor any other asset. The course is import_course.py. Everything goes to /Game/Flight/Jeep/Car.
The helpers for materials are those of build_level.py. SSF_QUIT=1 closes the editor.
"""
import glob
import os
import re
import time
import traceback

import unreal

import build_level as B

DEST = "/Game/Flight/Jeep/Car"
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "out", "jeep")
MEL, EAL, AT, P = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
MUL, ADD, SUB = unreal.MaterialExpressionMultiply, unreal.MaterialExpressionAdd, unreal.MaterialExpressionSubtract
C1, C2, C3, C4 = (getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{k}") for k in range(1, 5))

LODS = {   # share of the triangles and screen size of LOD 0, 1, 2, ...; outlines near the eye (rims, hub) are thinned out little; all of it close up: about 70,000
    "Body": ((0.485, 1.0), (0.24, 0.34), (0.09, 0.15), (0.03, 0.05)), "Wheel": ((1.0, 1.0), (0.46, 0.18), (0.30, 0.055), (0.07, 0.018)),
    "Steering": ((1.0, 1.0), (0.28, 0.20), (0.15, 0.06)),      # from outside the wheel shows its second step
    "Lamps": ((0.55, 1.0), (0.22, 0.20)),
    "Axle": ((0.65, 1.0), (0.30, 0.15)), "Spring": ((1.0, 1.0), (0.45, 0.06), (0.14, 0.025)), "Legs": ((1.0, 1.0), (0.30, 0.25), (0.08, 0.06)), "Glass": ((1.0, 1.0), (0.25, 0.15)),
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


def picture(name, linear=False, normal=False, clamp="", exact=False):
    t = import_file(os.path.join(SRC, name + ".png"))
    if normal:
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    if exact:                                                                                  # a height: the steps of a packed picture would show in the lacquer
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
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


def dusty(name, T, normal=None, bump=1.0, wood=False):
    """Vertex colour = colour with baked shade, its alpha = how much dust lies here (the picture decides where exactly);
    second UV = roughness, 1 - metal (Unreal turns v around)."""
    m = material(name)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1200, 0)
    g = B.sample(m, T["T_Jeep_Grunge"], coords(m, 0, -1400, 300), -1200, 300, linear=True)
    mud = B.sample(m, T["T_Jeep_Mud"], coords(m, 2, -1400, 1700), -1200, 1700, linear=True)
    # x: everything that covers the surface, y: how much of it is caked mud (thrown up, or thick in the picture of the vertices), not a film of dust
    dirt = code(m, C2, """float q = G.r - .5, p = G.g - .5;
float film = saturate(A * 1.1 + p * .50 + q * .22 + (M.g - .42) * .55 * step(.01, A) - .10) * saturate(A * 7) * .60;
float cake = max(smoothstep(.34, .66, M.r + q * .34) * .94, smoothstep(.66, 1.02, A + p * .55 + q * .40) * .80) * step(.01, A);
return float2(1 - (1 - film) * (1 - cake), cake);""", -900, 300, A=(vc, "A"), G=(g, "RGB"), M=(mud, "RGB"))
    d = B.mask(m, dirt, "r", -750, 300)
    earth = "lerp(float3(.310, .185, .108), float3(.150, .078, .042), D.y * (.55 + .35 * G.g)) * lerp(.80, 1.18, G.r)"
    if wood:
        w = B.sample(m, T["T_Jeep_Wood"], coords(m, 0, -1400, 650), -1200, 650)
        base = code(m, C3, "return lerp(C * W * 1.5, float3(.25, .165, .098), D * .8);", -600, 0, C=vc, W=(w, "RGB"), D=d)
    else:
        # cloth: the threads show in the colour too
        thread = "1" if name != "M_JeepFabric" else "lerp(.50, 1.18, saturate((W.z - .80) * 5))"
        extra = {"W": (B.sample(m, normal, coords(m, 0, -1400, 1300, 4.0), -1200, 1300, normal=True), "RGB")} if name == "M_JeepFabric" else {}
        base = code(m, C3, f"return lerp(C * {thread}, {earth}, D.x);",
                    -600, 0, C=vc, D=dirt, G=(g, "RGB"), **extra)
    B.out(m, base, P.MP_BASE_COLOR)
    # light from the sunlit ground in wheel wells and footwell (fourth UV)
    B.out(m, code(m, C3, "return (B + .004) * clamp(K.x, 0, 2.5) * float3(1.0, .80, .62) * .30 * D;", -600, 1900, B=base, K=coords(m, 3, -900, 1900), D=B.day_factor(m, -900, 2050, 0.0)), P.MP_EMISSIVE_COLOR)
    s = coords(m, 1, -1200, 900)
    B.out(m, code(m, C1, "return saturate(max(S.x + (G.g - .5) * .12 + G.b * .10, D));", -600, 300, S=s, G=(g, "RGB"), D=d), P.MP_ROUGHNESS)
    if not wood:
        B.out(m, code(m, C1, "return saturate(1 - S.y) * (1 - D);", -600, 500, S=s, D=d), P.MP_METALLIC)
    B.out(m, code(m, C1, "return .5 * (1 - D * .8);", -600, 600, D=d), P.MP_SPECULAR)
    if normal:
        n = B.sample(m, normal, coords(m, 0, -1400, 1100, {"M_JeepFabric": 4.0}.get(name, 5.0)), -1200, 1100, normal=True)
        B.out(m, code(m, C3, f"return normalize(float3(N.xy * {bump:.2f} * (1 - D * .7), N.z));", -600, 1100, N=(n, "RGB"), D=d), P.MP_NORMAL)
    return done(m)


def lacquer(name, T):
    """The painted sheets: clear coat with fine scratches at three sizes, chips down to primer and rust where a sheet ends or folds, dust that
    lies in joints and round fittings, panels bleached towards their middle, mud from the wheels. No clouds of colour.
    T_Jeep_Wear knows the creases and edges as seen from the side and from above; fourth UV, v = 1 here: it holds."""
    m = material(name)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1500, 0)
    s, k = coords(m, 1, -1500, 150), coords(m, 3, -1500, 250)
    g = B.sample(m, T["T_Jeep_Grunge"], coords(m, 0, -1700, 400), -1500, 400, linear=True)
    mud = B.sample(m, T["T_Jeep_Mud"], coords(m, 2, -1700, 700), -1500, 700, linear=True)
    wear = B.sample(m, T["T_Jeep_Wear"], coords(m, 2, -1700, 1000), -1500, 1000, linear=True)
    q = B.sample(m, T["T_Jeep_Paint"], coords(m, 0, -1700, 1300, 2.0), -1500, 1300, linear=True)
    q2 = B.sample(m, T["T_Jeep_Paint"], code(m, C2, "return float2(U.x * .77 + U.y * .64, U.y * .77 - U.x * .64) * 4.7;", -1700, 1600, U=coords(m, 0, -1900, 1600)), -1500, 1600, linear=True)
    n = B.sample(m, T["T_Jeep_Paint_N"], coords(m, 0, -1700, 1900, 2.0), -1500, 1900, normal=True)
    # x covered, y caked mud, z bare: 0 paint, .5 primer, 1 rust; w scratches
    st = code(m, C4, """float q = G.r - .5, crease = W.r * K.y, edge = max(W.g * K.y, saturate(1 - S.y) * .85);      // Unreal turns v around
float film = saturate(A * .95 + (Q.b - .5) * .55 + (M.g - .42) * .60 + q * .55 - .26) * saturate(A * 7) * .46;
float joint = smoothstep(.22, .62, crease + (Q.b - .5) * .55 + q * .20) * .78 * step(.01, A);
float cake = max(smoothstep(.30, .62, M.r + q * .30) * .97, smoothstep(.72, .95, A + q * .75) * .90) * step(.01, A);      // thick, with a clear rim
// chips: along edges and folds only where the noise lets them, and where the wheels throw stones; two sizes, never one sieve over the whole sheet
float some = smoothstep(.46, .66, G.r + (W.r - .2) * .15), hit = smoothstep(.10, .45, M.r) * (1 - smoothstep(.55, .85, M.r));
edge = max(W.g * K.y, pow(saturate(1 - S.y), 5) * .9) * some;
float c = max(edge * .56 + lerp(Q.g, Q2.g, .35) * .50, hit * .22 + Q.g * .72);
float bare = .5 * smoothstep(.86, .875, c) + .5 * smoothstep(.945, .965, c);
return float4(1 - (1 - film) * (1 - cake) * (1 - joint), cake, bare, saturate(max(Q.r, Q2.r * .55)));""", -1000, 500,
              A=(vc, "A"), G=(g, "RGB"), M=(mud, "RGB"), W=(wear, "RGB"), Q=(q, "RGB"), Q2=(q2, "RGB"), S=s, K=k)
    base = code(m, C3, """float3 p = lerp(C, dot(C, .333) * float3(2.35, .98, .30), W.b * K.y * .05);      // bleached, still orange
p = lerp(p, p * 1.35 + .035, D.w * .55);
p = lerp(p, float3(.27, .20, .15) * lerp(.7, 1.1, G.r), saturate(D.z * 2));
p = lerp(p, lerp(float3(.060, .032, .020), float3(.170, .062, .022), G.r), saturate(D.z * 2 - 1));
float3 e = lerp(float3(.310, .185, .108), float3(.165, .083, .044), D.y * (.62 + .30 * G.g)) * lerp(.72, 1.22, G.r);
return lerp(p, e, D.x);""", -600, 0, C=vc, D=st, W=(wear, "RGB"), G=(g, "RGB"), K=k)
    B.out(m, base, P.MP_BASE_COLOR)
    B.out(m, code(m, C3, "return (B + .004) * clamp(K.x, 0, 2.5) * float3(1.0, .80, .62) * .30 * D;", -600, 1900, B=base, K=k, D=B.day_factor(m, -900, 2050, 0.0)), P.MP_EMISSIVE_COLOR)
    B.out(m, code(m, C1, "return saturate(max(.30 + D.w * .20 + saturate(D.z * 2) * .4, max(D.x * 1.1, D.y)));", -600, 300, D=st), P.MP_ROUGHNESS)
    B.out(m, code(m, C1, "return .5 * (1 - D.x * .85);", -600, 600, D=st), P.MP_SPECULAR)
    # dents and mud with body: height in metres, its slope from the neighbouring pixels, turned into the space of the picture of normals
    B.out(m, code(m, C3, """float h = B.r * .0032 + D.y * (.0035 + .0050 * (G.r - .3) + .0022 * M.b);
float3 n = Parameters.TangentToWorld[2], px = ddx(X), py = ddy(X), r1 = cross(py, n), r2 = cross(n, px); float det = dot(px, r1);
float3 g = sign(det) * (ddx(h) * r1 + ddy(h) * r2) / max(abs(det), 1e-9) * 100;
g *= min(1, 1.1 / max(length(g), 1e-4));
float3 t = normalize(mul(Parameters.TangentToWorld, normalize(n - g)));
return normalize(float3(t.xy + N.xy * .42 * (1 - D.x * .6), max(t.z, .2)));""", -600, 1100, N=(n, "RGB"), D=st, G=(g, "RGB"), M=(mud, "RGB"),
        B=(B.sample(m, T["T_Jeep_Dents"], coords(m, 2, -1700, 2200), -1500, 2200, linear=True), "RGB"), X=B.expr(m, unreal.MaterialExpressionWorldPosition, -900, 2300)), P.MP_NORMAL)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    B.out(m, code(m, C1, "return saturate(1 - (D.x - D.y) * .75) * saturate(1 - D.y * 1.3) * (1 - saturate(D.z * 2));", -600, 700, D=st), P.MP_CUSTOM_DATA0)
    B.out(m, code(m, C1, "return saturate(.035 + D.w * .20 + D.x * .42);", -600, 800, D=st), P.MP_CUSTOM_DATA1)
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
    B.out(m, code(m, C3, """float g = saturate(1 - S.y); 
bool print = (U.x < .5 && U.y < .25) || (U.x > .5 && U.x < .75 && U.y > .0625 && U.y < .1875);      // the instruments: their print is to be read in the shade too
return T * g * (.10 + saturate(L) * (g > .5 ? 14.0 : 2.2)) + (print ? T * T * .30 * D : 0);""", -600, 500, T=(t, "RGB"), S=s, L=lamps, U=coords(m, 0, -1200, 900), D=B.day_factor(m, -1200, 1050, 0.0)), P.MP_EMISSIVE_COLOR)
    n = B.sample(m, T["T_Jeep_Atlas_N"], None, -1200, 1300, normal=True)                  # flat but for the tyres: letters, ribs, sipes
    B.out(m, n, P.MP_NORMAL, "RGB")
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
    film = B.expr(m, unreal.MaterialExpressionScalarParameter, -900, 1100)                    # UJeepRig::UpdateMirrors: 1, on Hoch more
    film.set_editor_property("parameter_name", "Film")
    film.set_editor_property("default_value", 1.0)
    # u from 2 to 3: the domed glasses of the dials, clean, with the bright sky mirrored in their upper half
    d = code(m, C2, """float2 q = (frac(U) - .5) * 2; bool dial = U.x > 1.5;
float r = length(q), sky = smoothstep(.98, .90, r) * (smoothstep(1.18, 1.26, length(q - float2(.22, .62))) * smoothstep(.2, -.9, q.y) + .55 * smoothstep(.90, .97, r) * step(q.y, .1));      // a window of sky with a clear edge, a bright rim
return float2(dial ? 0 : T * Film, dial ? saturate(sky) : 0);""", -700, 100, Film=film, T=(t, "R"), U=coords(m, 0, -900, 500))
    ahead = B.expr(m, unreal.MaterialExpressionTransform, -900, 700)
    ahead.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    ahead.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    MEL.connect_material_expressions(B.const(m, (1.0, 0.0, 0.0), -1100, 700), "", ahead, "")
    B.out(m, code(m, C3, "return lerp(lerp(float3(.012, .016, .018), float3(.40, .33, .25), saturate(D.x * 1.4)), float3(.55, .66, .80), D.y);", -500, 0, D=d), P.MP_BASE_COLOR)
    B.out(m, code(m, C1, "return .04 + D.x * .5;", -500, 150, D=d), P.MP_ROUGHNESS)
    # against the light every grain glows a little: seen from the seat, too
    B.out(m, code(m, C3, "return float3(.40, .34, .27) * D.x * .16 * L;", -500, 1300, D=d, L=B.day_factor(m, -900, 1250, 0.0)), P.MP_EMISSIVE_COLOR)
    # from outside the sun lights up every grain: there half of it is enough
    B.out(m, code(m, C1, "return saturate(.03 + D.x * (dot(V, X) > 0 ? .10 : .46) + D.y * .30 + F * .25);", -500, 300, D=d, X=ahead, V=B.expr(m, unreal.MaterialExpressionCameraVectorWS, -900, 900), F=fr), P.MP_OPACITY)
    return done(m)


def mirror(name, T):
    """Shows a picture taken backwards from the car (100 degrees wide), laid on the glass left to right like a mirror
    that is set for the driver, with the horizon above its middle. On Hoch it is a live one from
    UJeepRig::UpdateMirrors (RearIn, RearOut, Live = 1), otherwise a still picture taken in the game. Doors: u from 1 to 2."""
    m = material(name)
    live = B.expr(m, unreal.MaterialExpressionScalarParameter, -1500, 600)
    live.set_editor_property("parameter_name", "Live")
    uv = code(m, C2, """float2 q = frac(S) - .5; bool door = S.x >= 1;
return float2(.5 - q.x * (door ? .44 : .66), (door ? .55 : .52) + q.y * (door ? .52 : .27));""", -1200, 0, S=coords(m, 0, -1500, 0))
    pic = []
    for k, n in enumerate(("RearIn", "RearOut")):
        t = B.expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -900, 300 * k)
        t.set_editor_property("parameter_name", n)
        t.set_editor_property("texture", T["T_Jeep_" + n])
        MEL.connect_material_expressions(uv, "", t, "UVs")
        pic.append(t)
    seen = code(m, C3, """float3 t = lerp(A, B, step(1.0, S.x));
float2 e = abs(frac(S) - .5) * 2; float rim = smoothstep(1.0, .93, max(e.x, e.y));        // the glass is ground at its edge
return lerp(t * 1.5 * D, t, L) * .86 * lerp(.35, 1, rim);""", -400, 0, A=(pic[0], "RGB"), B=(pic[1], "RGB"), S=coords(m, 0, -900, 700), L=live, D=B.day_factor(m, -900, 900, 0.02))
    B.out(m, B.const(m, 0.004, -400, 200), P.MP_BASE_COLOR)
    B.out(m, B.const(m, 0.08, -400, 300), P.MP_ROUGHNESS)
    B.out(m, B.const(m, 0.35, -400, 400), P.MP_SPECULAR)
    B.out(m, seen, P.MP_EMISSIVE_COLOR)
    return done(m)


def shade(name, T):
    """the ground under the car gets less light from the sky, least where the tyres stand; UV = metres, vertex alpha = strength (JeepTrail.cpp)"""
    m = material(name)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MODULATE)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -900, 300)
    B.out(m, code(m, C3, """float2 q = abs(P), o = q - float2(1.45, .52);
float body = 1 - smoothstep(-.45, .55, length(max(o, 0)) + min(max(o.x, o.y), 0));
float2 w = (q - float2(1.22, .78)) / float2(.26, .19);
float dark = 1 - (1 - .66 * body * B) * (1 - .78 * exp(-dot(w, w)));
dark *= smoothstep(2.4, 2.0, q.x) * smoothstep(1.5, 1.2, q.y);
float sun = 0;
if (R > .01 && S.z > .03)
{   // Niedrig: the shadow of the car itself, swept from the sill up to the roof (metres)
    float2 s = -float2(dot(S.xy, F), dot(S.xy, float2(-F.y, F.x))) / max(S.z, .3);
    float d = 9, c = 9;
    for (int i = 0; i < 7; i++)
    {
        float h = lerp(.30, 1.08, i / 6.0); float2 b = abs(P - s * h) - float2(i < 1 ? 1.45 : 1.72, i < 1 ? .66 : .78);
        d = min(d, length(max(b, 0)) + min(max(b.x, b.y), 0));
        float2 t = abs(P - s * (h - .30) * .97), k = abs(t - float2(1.22, .80)) - float2(.36, .13);
        d = min(d, length(max(k, 0)) + min(max(k.x, k.y), 0));
        float2 u = abs(P + float2(.45 + .10 * i / 6.0, 0) - s * lerp(1.08, 1.72, i / 6.0)), g = float2(.80, .62);
        c = min(c, length(u - g) - .03);
        if (i > 5) c = min(c, abs(max(u.x - g.x, u.y - g.y)) - .03);
    }
    sun = max(1 - smoothstep(-.03, .07, d), .75 * (1 - smoothstep(-.02, .05, c))) * .60 * smoothstep(.03, .15, S.z) * R;
    sun *= smoothstep(3.6, 3.1, q.x) * smoothstep(2.8, 2.3, q.y);
}
return lerp(1, float3(.03, .028, .03), saturate(dark * A)) * (1 - sun * A);""", -500, 0, P=coords(m, 0, -900, 0), A=(vc, "A"), R=(vc, "R"), B=(vc, "G"), F=coords(m, 1, -900, 150),
        S=B.mask(m, B.night_param(m, -1300, 450, "SunDir"), "rgb", -1100, 450)), P.MP_EMISSIVE_COLOR)
    wp, cam = B.expr(m, unreal.MaterialExpressionWorldPosition, -900, 600), B.expr(m, unreal.MaterialExpressionCameraPositionWS, -900, 750)
    B.out(m, code(m, C3, "float3 d = C - P; float l = length(d); return d / max(l, 1) * min(l * .010, 12);", -500, 600, P=wp, C=cam), P.MP_WORLD_POSITION_OFFSET)
    return done(m)


def dust(name, T):
    """whirled up earth: unlit (vertex colour), soft where it meets the ground"""
    m = material(name)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    t = B.sample(m, T["T_Jeep_Dust"], None, -900, 0)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -900, 300)
    # the vertex normals bulge towards the eye (JeepTrail.cpp): a side in the sun, a side in the shade of the cloud
    B.out(m, code(m, C3, """float lit = smoothstep(-.55, .85, dot(normalize(N), S.xyz));
return T * C * 2.0 * D * lerp(float3(.50, .53, .60), float3(1.20, 1.14, 1.04), lit);""", -500, 0, T=(t, "RGB"), C=vc, D=B.day_factor(m, -900, 500, 0.02),
        N=B.expr(m, unreal.MaterialExpressionVertexNormalWS, -900, 700), S=B.mask(m, B.night_param(m, -1100, 850, "SunDir"), "rgb", -900, 850)), P.MP_EMISSIVE_COLOR)
    fade = B.expr(m, unreal.MaterialExpressionDepthFade, -300, 300)
    fade.set_editor_property("fade_distance_default", 28.0)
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
    B.out(m, code(m, C3, "return lerp(1, max(T * 2, .62) * float3(1.02, 1, .97), saturate(A * B));", -500, 0, T=(t, "RGB"), A=(t, "A"), B=(vc, "A")), P.MP_EMISSIVE_COLOR)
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


def clear(limit=30):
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
        "T_Jeep_Atlas": {}, "T_Jeep_Atlas_N": dict(normal=True), "T_Jeep_Grunge": dict(linear=True), "T_Jeep_Mud": dict(linear=True, clamp="xy"), "T_Jeep_Wear": dict(linear=True, clamp="xy"),
        "T_Jeep_Paint": dict(linear=True), "T_Jeep_Dents": dict(linear=True, clamp="xy", exact=True), "T_Jeep_Paint_N": dict(normal=True), "T_Jeep_Fabric_N": dict(normal=True), "T_Jeep_Plastic_N": dict(normal=True), "T_Jeep_Wood": {},
        "T_Jeep_Dust": dict(clamp="xy"), "T_Jeep_TyreTrack": dict(linear=True, clamp="x"),
        "T_Jeep_Signs": dict(clamp="xy"), "T_Jeep_RearIn": dict(clamp="xy"), "T_Jeep_RearOut": dict(clamp="xy"), "T_Jeep_Glass": dict(linear=True, clamp="xy")}.items()}
    slots = {
        "M_JeepPaint": attempt(lacquer, "M_JeepPaint", T), "M_JeepParts": attempt(dusty, "M_JeepParts", T, normal=T["T_Jeep_Plastic_N"], bump=0.45),
        "M_JeepFabric": attempt(dusty, "M_JeepFabric", T, normal=T["T_Jeep_Fabric_N"], bump=0.9), "M_JeepWood": attempt(dusty, "M_JeepWood", T, wood=True),
        "M_JeepAtlas": attempt(pictures, "M_JeepAtlas", T), "M_JeepSigns": attempt(painted, "M_JeepSigns", T), "M_JeepGlass": attempt(glass, "M_JeepGlass", T), "M_JeepMirror": attempt(mirror, "M_JeepMirror", T),
    }
    attempt(dust, "M_JeepDust", T)
    attempt(tyre_track, "M_JeepTyreTrack", T)
    attempt(shade, "M_JeepShade", T)
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    files = [f for f in sorted(glob.glob(os.path.join(SRC, "SM_Jeep_*.fbx"))) if not re.search("Gate|TyreStack|Arrow|Driver|Hand|Forearm|UpperArm", f)]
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
