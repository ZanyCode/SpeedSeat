"""Imports what belongs to the jeep course (maps, gate, boards, fence, banners, flags, marshal post, tyres, gravel, stones and clods from
Tools/out/course) and makes its materials.

    python Tools/make_course_textures.py; blender -b -P Tools/build_course_props.py
    python Tools/dev/ssf.py py Content/Python/import_course.py          (SSF_COURSE=material: only the material of the ground, SSF_PARTS=Course_Tape,..: only these props, over the old ones)

Everything goes to /Game/Flight/Jeep/Course, which holds nothing else and is emptied first; the car is import_jeep.py. A running game keeps
the files it shows open, so try things in a folder of your own: SSF_KIT=Trial here and for the test scene, -dpcvars=ssf.CourseKit=Trial for the game.
The ground of the course ends in the look of the landscape: M_JeepCourse contains the landscape's own shader (ground_node() in
build_level.py), so run this again after a change there.
"""
import glob
import os
import time
import traceback

import unreal

import build_level as B

DEST = "/Game/Flight/Jeep/" + os.environ.get("SSF_KIT", "Course")
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "out", "course")
FILES = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), *DEST.split("/")[2:])
MEL, EAL, AT, P = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialProperty
MUL, ADD, SUB = unreal.MaterialExpressionMultiply, unreal.MaterialExpressionAdd, unreal.MaterialExpressionSubtract
C1, C2, C3, C4 = (getattr(unreal.CustomMaterialOutputType, f"CMOT_FLOAT{k}") for k in range(1, 5))

CUT, LOOSE = "xfltaax", "xgindh1"      # Megascans surfaces: Dry Rocky Sand on broken faces, Desert Western Detail Sand Coarse on loose earth

LODS = {   # share of the triangles and screen size of LOD 0, 1, 2, ...
    "Course_Gate": ((1.0, 1.0), (0.40, 0.35), (0.15, 0.10)), "Course_GateTop": ((1.0, 1.0), (0.40, 0.35), (0.15, 0.10)), "Course_Arrow": ((1.0, 1.0), (0.35, 0.10)), "Course_Fence": ((1.0, 1.0), (0.45, 0.20), (0.15, 0.07)),
    "Course_Post": ((1.0, 1.0), (0.45, 0.30), (0.15, 0.10)), "Course_TyreWall": ((1.0, 1.0), (0.35, 0.22), (0.10, 0.07)),
    **{f"Course_Banner_{k}": ((1.0, 1.0), (0.25, 0.12)) for k in range(1, 9)}, **{f"Course_Cloth_{k}": ((1.0, 1.0), (0.35, 0.15)) for k in (1, 2, 3)}, "Course_Awning": ((1.0, 1.0), (0.4, 0.15)), "Course_Tape": ((1.0, 1.0), (0.3, 0.12)), **{f"Course_Flag_{k}": ((1.0, 1.0), (0.35, 0.15)) for k in (1, 2)},
    "Course_Tyres_A": ((1.0, 1.0), (0.30, 0.16), (0.08, 0.05)), "Course_Tyres_B": ((1.0, 1.0), (0.30, 0.16), (0.08, 0.05)), "Course_Tyres_C": ((1.0, 1.0), (0.30, 0.16), (0.08, 0.05)),
    "Course_Gravel_A": ((1.0, 1.0), (0.45, 0.12), (0.20, 0.06)), "Course_Gravel_B": ((1.0, 1.0), (0.45, 0.12), (0.20, 0.06)),
    "Course_Stones": ((1.0, 1.0), (0.30, 0.07), (0.10, 0.025)), "Course_Clods": ((0.8, 1.0), (0.25, 0.09), (0.08, 0.035)),
    "Course_Crumbs": ((1.0, 1.0), (0.5, 0.03)), "Course_Rubble": ((1.0, 1.0), (0.35, 0.10), (0.15, 0.04)),
}


def log(s):
    unreal.log_warning("[build_level] course: " + s)


def import_file(path, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = path, DEST
    t.automated = t.replace_existing = t.save = True
    t.options = options
    AT.import_asset_tasks([t])
    return unreal.load_asset(f"{DEST}/{os.path.splitext(os.path.basename(path))[0]}")


def picture(name, linear=False, normal=False, clamp="", fine=False):
    t = import_file(os.path.join(SRC, name + ".png"))
    if fine:       # four masks that have nothing to do with each other
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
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
    # waits for the shaders; a material that does not compile shows a checkerboard in the game and says so only in the log
    if MEL.get_statistics(m).num_pixel_shader_instructions <= 0:
        raise RuntimeError(f"{m.get_name()} does not compile, see 'Failed to compile' in the log")
    return on_disk(m)


def on_disk(asset, limit=90):
    """Saves until the file is there: while a running game has the old file open, Windows keeps its name taken after it was deleted
    and the save fails with nothing but a line in the log"""
    f = os.path.join(FILES, asset.get_name() + ".uasset")
    t0 = time.time()
    while not os.path.exists(f):
        if time.time() - t0 > limit:
            raise RuntimeError(f"{asset.get_name()} could not be written, a running program still has the old file")
        time.sleep(3)
        EAL.save_loaded_asset(asset, False)
    return asset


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


def timber(name, T):
    """weathered wood; vertex colour = tint, its alpha = how much earth sticks to it"""
    m = material(name)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1200, 0)
    w = B.sample(m, T["T_Course_Wood"], None, -1200, 300)
    n = B.sample(m, T["T_Course_Wood_N"], None, -1200, 600, normal=True)
    r = B.expr(m, unreal.MaterialExpressionPerInstanceRandom, -1200, 900)
    # close up the same wood again, much smaller and turned end for end: fibres and cracks between the broad grain
    fuv = code(m, C2, "return float2(U.x * 5.3 + U.y * .31, U.y * -3.1);", -1500, 1100, U=coords(m, 0, -1700, 1100))
    f, fn = B.wsample(m, T["T_Course_Wood"], fuv, -1200, 1100), B.wsample(m, T["T_Course_Wood_N"], fuv, -1200, 1300, normal=True)
    d = code(m, C1, "float l = dot(W, float3(.3, .59, .11)); return saturate((A * 1.35 + (.22 - l) * 1.3 - .25) * 1.6) * .85;", -900, 300, A=(vc, "A"), W=(w, "RGB"))
    B.out(m, code(m, C3, "float k = dot(F, float3(.3, .59, .11)) / .16; W *= lerp(1, clamp(k, .45, 1.6), .55);\nreturn lerp(C * W * lerp(.88, 1.12, R), float3(.235, .148, .097) * (.7 + 1.2 * dot(W, float3(.3, .59, .11))), D);", -600, 0, C=vc, W=(w, "RGB"), D=d, R=r, F=(f, "RGB")), P.MP_BASE_COLOR)
    B.out(m, code(m, C3, "return normalize(float3((N.xy + F.xy * float2(.8, -.8)) * lerp(1.1, .5, D), N.z));", -600, 600, N=(n, "RGB"), D=d, F=(fn, "RGB")), P.MP_NORMAL)
    B.out(m, B.const(m, 0.86, -600, 300), P.MP_ROUGHNESS)
    B.out(m, B.const(m, 0.3, -600, 400), P.MP_SPECULAR)
    return done(m)


def painted(name, T):
    """printed cloth and painted boards, dusty where the vertex colour's alpha says so; the sun shines through the cloth"""
    m = material(name)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    t = B.sample(m, T["T_Course_Signs"], None, -900, 0)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -900, 300)
    c = code(m, C3, "return lerp(T * C, float3(.250, .160, .104), saturate(A * 1.1) * .75);", -500, 0, T=(t, "RGB"), C=vc, A=(vc, "A"))
    B.out(m, c, P.MP_BASE_COLOR)
    B.out(m, B.op(m, MUL, c, B.const(m, 0.55, -500, 200), -250, 150), P.MP_SUBSURFACE_COLOR)
    B.out(m, B.const(m, 0.78, -300, 300), P.MP_ROUGHNESS)
    B.out(m, B.const(m, 0.3, -300, 400), P.MP_SPECULAR)
    return done(m)


# U = east, V = south, S along the track, D across it (+ = outside), as in JeepCourseShape.h; metres. Every map is read once over the whole
# course (Tools/make_course_textures.py), scanned surfaces give the grain. SSF_LOW: Niedrig.
COURSE_HLSL = """
struct FEarth
{
    SamplerState S; float D; float2 c, cx, cy, q, qx, qy;
    float L(float3 a) { return dot(a, float3(0.3, 0.59, 0.11)); }
    float3 Mean(Texture2D t) { return max(t.SampleLevel(S, float2(0.5, 0.5), 12).rgb, 0.004); }
    // a scanned surface as ratio to its mean (a) and slope (n): near one size, further away a turned, larger copy of it
    void Get(Texture2D T, Texture2D NT, float tile, float far_, out float3 a, out float2 n)
    {
        float3 m = Mean(T); a = 1; n = 0;
        float fn = 1 - smoothstep(14.0, 55.0, D), ff = 1 - smoothstep(160.0, 420.0, D);
#if SSF_LOW
        if (D < 120.0) { fn = 1 - smoothstep(35.0, 120.0, D); a = lerp(a, T.SampleGrad(S, c / tile, cx / tile, cy / tile).rgb / m, fn); n = (NT.SampleGrad(S, c / tile, cx / tile, cy / tile).rg * 2 - 1) * fn; }
#else
        if (D < 420.0) { a = lerp(a, T.SampleGrad(S, q / far_, qx / far_, qy / far_).rgb / m, ff * 0.8); n = mul(NT.SampleGrad(S, q / far_, qx / far_, qy / far_).rg * 2 - 1, float2x2(0.799, -0.602, 0.602, 0.799)) * ff * 0.8; }
        if (D < 55.0) { float3 b = T.SampleGrad(S, c / tile, cx / tile, cy / tile).rgb / m; a = lerp(a, b * lerp(1.0.xxx, a, 0.5), fn); n = lerp(n, (NT.SampleGrad(S, c / tile, cx / tile, cy / tile).rg * 2 - 1) + n * 0.5, fn); }
#endif
        // the pale stones of the scans would look like spots of paint: what is brighter than the earth is held back
        float l = L(a); a = clamp(a * (l > 1.0 ? (1 + (l - 1) / (1 + 1.0 * (l - 1))) / l : 1), 0.05, 2.0);
    }
};
OutN = normalize(VN); OutR = 0.92;
if (Cov < 0.004) return 0;
// the sampler of a texture: anisotropic, unlike the shared ones; the ground is seen at a flat angle
FEarth E; E.S = LatTSampler; E.D = Dist * 0.01;
float3 wp = LWCToFloat(P) * 0.01;
float2 c = float2(wp.y - EAST, NORTH - wp.x), cx = float2(PX.y, -PX.x) * 0.01, cy = float2(PY.y, -PY.x) * 0.01;
E.c = c; E.cx = cx; E.cy = cy;
float2x2 R1 = float2x2(0.799, -0.602, 0.602, 0.799);
E.q = mul(R1, c) + 17.0; E.qx = mul(R1, cx); E.qy = mul(R1, cy);
// ---- place along and across the track
float along, across; float2 dir, outw;
if (abs(c.x) > STRAIGHT)
{
    float2 r = c - float2(sign(c.x) * STRAIGHT, 0); float l = max(length(r), 0.1);
    across = l - RADIUS; outw = r / l; dir = float2(-outw.y, outw.x);
    along = c.x > 0 ? 2 * STRAIGHT + atan2(r.x, -r.y) * RADIUS : 4 * STRAIGHT + 3.14159265 * RADIUS + atan2(-r.x, r.y) * RADIUS;
}
else if (c.y < 0) { along = c.x + STRAIGHT; across = -c.y - RADIUS; dir = float2(1, 0); outw = float2(0, -1); }
else { along = 3 * STRAIGHT - c.x + 3.14159265 * RADIUS; across = c.y - RADIUS; dir = float2(-1, 0); outw = float2(0, 1); }
float2 tx = float2(dot(cx, dir), dot(cx, outw)), ty = float2(dot(cy, dir), dot(cy, outw));
float side = abs(across);
// ---- its own maps
float2 lu = c / float2(LANDU, LANDV) + 0.5;
float4 lm = LandM.SampleGrad(E.S, lu, cx / float2(LANDU, LANDV), cy / float2(LANDU, LANDV));
float2 ln = LandN.SampleGrad(E.S, lu, cx / float2(LANDU, LANDV), cy / float2(LANDU, LANDV)).rg * 2 - 1;
float2 hu = (c - float2(HILLU, HILLV)) / HILL;
float hill = saturate(min(min(hu.x, hu.y), min(1 - hu.x, 1 - hu.y)) * HILL / 1.2);
float4 hm = float4(1, 0, 0.5, 0); float2 hn = 0;
if (hill > 0)
{
    hm = MndM.SampleGrad(E.S, hu, cx / HILL, cy / HILL);
    hn = MndN.SampleGrad(E.S, hu, cx / HILL, cy / HILL).rg * 2 - 1;
    hn /= sqrt(max(1 - dot(hn, hn), 0.10));      // the whole slope, the mesh only knows the plain shape
    ln = lerp(ln, hn, hill); lm.r = lerp(lm.r, 0.5, hill); lm.b = lerp(lm.b, 0.5, hill); lm.a = lerp(lm.a, 0.55 * hm.a, hill);
}
float4 tm = float4(0.5, 0, 0, 0); float2 tn = 0;
// near the eye the edges of the ruts break along the grains of the scan
float2 torn = 0;
#if !SSF_LOW
if (E.D < 40.0 && side < 7.9) torn = ((CloN.SampleGrad(E.S, c / 0.83, cx / 0.83, cy / 0.83).rg * 2 - 1) * 0.075 + (LatN.SampleGrad(E.S, E.q / 0.31, E.qx / 0.31, E.qy / 0.31).rg * 2 - 1) * 0.030) * (1 - smoothstep(18.0, 40.0, E.D));
#endif
if (side < 7.9)
{
    float t = (along + torn.x) / LENGTH * 4.0, row = min(floor(t), 3.0);
    float2 k = float2(4.0 / LENGTH * KEEP, 1.0 / WIDE / 4.0);
    float2 uv = float2((1 - KEEP) * 0.5 + (t - row) * KEEP, (row + (across + torn.y) / WIDE + 0.5) / 4.0);
    tm = TrkM.SampleGrad(E.S, uv, tx * k, ty * k);
    float2 n = TrkN.SampleGrad(E.S, uv, tx * k, ty * k).rg * 2 - 1;
    tn = dir * n.x + outw * n.y;
}
float on = 1 - smoothstep(5.2, 7.2, side + (tm.r - 0.5) * 1.5 + (lm.r - 0.5));       // the track proper
bool field = c.x > 42.0 && c.x < 84.0 && abs(c.y) < 27.0;
float rock = field ? lm.a : 0, gravel = lerp(field ? 0 : lm.a, tm.a, on), packed = tm.g * on, tone = lerp(lm.b, tm.b, on), damp = saturate(2.6 * tone - 1.6), polish = smoothstep(0.52, 0.72, tone) * (1 - damp), dust = saturate(1 - 2.1 * tone), hollow = lerp(lm.r, tm.r, on);
float4 m1 = Macro.SampleGrad(E.S, c / 47.0, cx / 47.0, cy / 47.0), m2 = Macro.SampleGrad(E.S, E.q / 173.0, E.qx / 173.0, E.qy / 173.0);
float dry = saturate(0.5 + (m1.b - 0.35) * 0.35 + (m2.b - 0.35) * 0.6);
float calm = smoothstep(25.0, 140.0, E.D);      // ruts get fainter with the distance, they never end
// ---- the grain
float3 a; float2 n;
E.Get(LatT, LatN, 1.9, 5.7, a, n);
a = max(lerp(1.0.xxx, a, 1.35), 0.05); n *= 1.25;
#if !SSF_LOW
float near = lerp(16.0, 40.0, hill);
if (E.D < near)
{
    float w = 1 - smoothstep(near * 0.3, near, E.D); float3 b = CloT.SampleGrad(E.S, E.q / 0.47, E.qx / 0.47, E.qy / 0.47).rgb;
    n += mul(CloN.SampleGrad(E.S, E.q / 0.47, E.qx / 0.47, E.qy / 0.47).rg * 2 - 1, float2x2(0.799, -0.602, 0.602, 0.799)) * 0.8 * w; a *= lerp(1.0, clamp(E.L(b) / E.L(E.Mean(CloT)), 0.45, 1.6), 0.6 * w);
}
#endif
#if !SSF_LOW
if (E.D < 6.0)
{
    float w = 1 - smoothstep(2.0, 6.0, E.D); float2 u = c / 0.29; float3 b = LooT.SampleGrad(E.S, u, cx / 0.29, cy / 0.29).rgb;
    n += (LooN.SampleGrad(E.S, u, cx / 0.29, cy / 0.29).rg * 2 - 1) * 0.7 * w; a *= lerp(1.0, clamp(E.L(b) / E.L(E.Mean(LooT)), 0.5, 1.6), 0.55 * w);
}
#endif
// wet and dusty ground ends at a grain, never in a soft stain; wet only where the wheels have pressed it
damp = smoothstep(0.30, 0.62, damp * (0.35 + 0.65 * tm.g * on) + (E.L(a) - 1) * 0.28);
dust = saturate(dust + (E.L(a) - 1) * 0.6 * dust);
// what the mesh knows of itself (AJeepCourse::BuildStrip): sky, loose earth, broken faces
float3 vc = pow(saturate(Vc.rgb), 2.2);
float loose = 1 - vc.g, broken = 1 - vc.b;
float fresh = saturate(hm.b * 2 - 1) * hill, crest = saturate(1 - hm.b * 2) * hill, wet = hm.g * hill;
float rim = on * saturate(1 - abs(tm.g - 0.36) * 3.4) * (1 - smoothstep(30.0, 90.0, E.D));
loose = max(loose, 0.85 * rim);
broken = max(broken, fresh); loose = max(loose, hill * (1 - wet) * max(hm.a, 0.42 * (1 - crest)));
packed *= 1 - 0.9 * loose; polish *= 1 - loose; damp *= 1 - loose; gravel *= 1 - 0.7 * max(loose, broken);
// the border of what the tyres have pressed breaks along the grain, not in a soft shade
packed = lerp(smoothstep(0.26, 0.60, packed + (E.L(a) - 1) * 0.30), packed, smoothstep(12.0, 60.0, E.D));
#if !SSF_LOW
float crumbly = saturate(1 - packed * 1.6) * lerp(1.0, 0.55, on);
if (crumbly > 0.02)
{
    float3 b; float2 bn; E.Get(CloT, CloN, 1.55, 4.7, b, bn);
    float w = smoothstep(0.25, 0.75, crumbly + (E.L(b) - 1) * 0.35);
    a = lerp(a, b, w); n = lerp(n, bn * 1.25, w);
}
#endif
if (loose > 0.03 && E.D < 160.0)
{
    float3 b; float2 bn; E.Get(LooT, LooN, 1.15, 3.7, b, bn);
    float w = smoothstep(0.2, 0.7, loose + (E.L(b) - 1) * 0.30);
    a = lerp(a, b, w); n = lerp(n, bn * 1.7, w);
}
if (broken > 0.03 && E.D < 160.0)
{
    float3 b; float2 bn; E.Get(CutT, CutN, 1.45, 4.9, b, bn);
    float w = smoothstep(0.2, 0.7, broken + (E.L(b) - 1) * 0.30);
    a = lerp(a, b, w); n = lerp(n, bn * 1.7, w);
}
#if !SSF_LOW
// torn faces of the hill are too steep for a picture from above: there it comes from the side
float face = hill * smoothstep(0.75, 1.15, length(hn)) * (1 - smoothstep(50.0, 120.0, E.D));
if (face > 0.02)
{
    float2 zd = float2(PX.z, PY.z) * 0.01; float k = smoothstep(0.35, 0.65, abs(hn.x) / max(abs(hn.x) + abs(hn.y), 0.01));
    float2 u1 = float2(c.x, wp.z) / 1.45, u2 = float2(c.y, wp.z) / 1.45 + 0.37;
    float2 x1 = float2(cx.x, zd.x) / 1.45, y1 = float2(cy.x, zd.y) / 1.45, x2 = float2(cx.y, zd.x) / 1.45, y2 = float2(cy.y, zd.y) / 1.45;
    float3 b = lerp(CutT.SampleGrad(E.S, u1, x1, y1).rgb, CutT.SampleGrad(E.S, u2, x2, y2).rgb, k) / E.Mean(CutT);
    float2 b1 = CutN.SampleGrad(E.S, u1, x1, y1).rg * 2 - 1, b2 = CutN.SampleGrad(E.S, u2, x2, y2).rg * 2 - 1;
    a = lerp(a, clamp(b, 0.05, 1.7), face); n = lerp(n, 1.6 * lerp(float2(b1.x, b1.y * sign(hn.y)), float2(b2.y * sign(hn.x), b2.x), k), face);
}
#endif
// the treads of the last tyres, only where one has pressed the earth; part of the ground, so they end where the rut ends
if (packed > 0.10 && E.D < 40.0)
{
    float foot = max(length(tx), length(ty)), w = smoothstep(0.15, 0.6, packed + (m1.r - 0.5) * 0.6) * saturate(1.7 - foot / 0.022) * (1 - smoothstep(22.0, 40.0, E.D)) * (1 - 0.6 * smoothstep(5.0, 6.0, side)) * lerp(0.12, 1.0, smoothstep(0.50, 0.33, tm.r + (tm.a - 0.3) * 0.15));      // in the beds only
    float v = (abs(frac(across / 0.27) - 0.5) - 0.25) * 4, t = along / 0.098 + v * 0.55, bar = sin(6.2832 * t);
    float cut = smoothstep(-0.25, 0.25, bar + (E.L(a) - 1) * 0.8);
    n = n * (1 - 0.3 * w) + dir * cos(6.2832 * t) * 0.55 * w; a *= 1 - 0.30 * w * (1 - cut) + 0.06 * w;
}
float3 earth = lerp(float3(0.178, 0.103, 0.066), float3(0.262, 0.172, 0.115), dry);
earth = lerp(earth, float3(0.172, 0.098, 0.063), packed * 0.50 * (1 - 0.55 * calm));
earth = lerp(earth, float3(0.138, 0.077, 0.050), polish * 0.75);
earth = lerp(earth, float3(0.335, 0.232, 0.158), saturate(dust * 1.25 + (E.L(a) - 1) * 0.25 * dust));
earth = lerp(earth, float3(0.088, 0.050, 0.034), damp * 0.85);
earth = lerp(earth, float3(0.250, 0.150, 0.096), loose * 0.6);
earth = lerp(earth, float3(0.168, 0.088, 0.056), broken * 0.65);
if (hill > 0)
{
    float g1 = E.L(a) - 1;
    float3 h = float3(0.225, 0.128, 0.080);
    h = lerp(h, float3(0.350, 0.240, 0.162), smoothstep(0.30, 0.75, crest + g1 * 0.5) * 0.85);
    h = lerp(h, float3(0.155, 0.068, 0.040), smoothstep(0.25, 0.60, fresh + g1 * 0.3));
    h = lerp(h, float3(0.290, 0.180, 0.115), 0.6 * hm.a * (1 - fresh));
    h = lerp(h, float3(0.098, 0.054, 0.036), smoothstep(0.20, 0.75, wet + g1 * 0.3) * 0.9);
    earth = lerp(earth, h, hill);
}
float3 col = earth * lerp(E.L(a).xxx, a, 0.18);      // (some scans have olive grains)
float rough = lerp(lerp(0.97, 0.70, max(packed, 0.8 * polish)), 0.55, damp * 0.9);
// ---- stones on top: they stand out of the earth, so the brightest of the scan come first
if (gravel > 0.03)
{
    float3 b; float2 bn; E.Get(RkyT, RkyN, 1.25, 4.3, b, bn);
    float w = smoothstep(0.42, 0.78, gravel * 0.85 + (E.L(b) - 1) * 0.42);
    float3 g = lerp(earth * 1.05, float3(0.215, 0.158, 0.115), 0.5) * lerp(E.L(b).xxx, b, 0.25);
    col = lerp(col, g, w); n = lerp(n, bn * 1.2, w); rough = lerp(rough, 0.86, w);
}
// ---- single stones that lie on it: each has the density it needs in the map, so the pattern never comes twice
#if SSF_LOW
const float gritFar = 55.0;
#else
const float gritFar = 110.0;
#endif
if (E.D < gritFar)
{
    float4 g = GriM.SampleGrad(E.S, c / 6.0, cx / 6.0, cy / 6.0); float2 gn = GriN.SampleGrad(E.S, c / 6.0, cx / 6.0, cy / 6.0).rg * 2 - 1;
    float much = lerp(0.42 + 0.45 * lm.a + 0.25 * lm.r, 0.32 + 0.62 * tm.a + 0.5 * (tm.r - 0.5), on) * (1 - 0.88 * packed) + (m1.g - 0.5) * 0.22;
    float here = smoothstep(-0.03, 0.05, much - g.g) * (1 - smoothstep(gritFar * 0.6, gritFar, E.D)), top = here * smoothstep(0.03, 0.22, g.r);
    col *= lerp(1.0, g.a, here * (1 - top));
    float3 s = lerp(float3(0.120, 0.072, 0.050), float3(0.275, 0.190, 0.130), g.b) * lerp(1.0, E.L(a), 0.35);
    col = lerp(col, lerp(s, earth, 0.30), top); n = lerp(n, gn * 1.5, top); rough = lerp(rough, 0.82, top);
}
if (rock > 0.02)
{
    float3 b; float2 bn; E.Get(RokT, RokN, 3.1, 7.9, b, bn);
    float w = smoothstep(0.35, 0.65, rock + (E.L(b) - 1) * 0.3);
    col = lerp(col, float3(0.175, 0.128, 0.094) * b * lerp(0.7, 1.2, dry), w); n = lerp(n, bn * 1.3, w); rough = lerp(rough, 0.85, w);
}
// light does not reach the bottom of ruts and gullies
col *= saturate(vc.r + (1 - vc.r) * (0.35 + (E.L(a) - 1) * 0.8)) * lerp(1.0, max(hm.r * hm.r * 0.35 + hm.r * 0.65, 0.40), hill);
col *= lerp(1.0, clamp(0.35 + 1.3 * hollow, 0.45, 1.30), 0.80 * (1 - 0.55 * calm * on));
float2 s = lerp(ln, tn, on) + n * max(1.25 * hill, lerp(0.75, 1.0, on * (1 - smoothstep(6.0, 30.0, E.D)))) * (1 - smoothstep(60.0, 400.0, E.D) * 0.6);
OutN = normalize(normalize(VN) + float3(-s.y, s.x, 0));
OutR = rough;
return saturate(col);
"""
SHAPE = {"NORTH": "600.0", "EAST": "(-1640.0)", "STRAIGHT": "80.0", "RADIUS": "50.0", "LENGTH": "634.159265", "WIDE": "16.0", "KEEP": "0.96875", "LANDU": "312.0", "LANDV": "180.0", "HILLU": "(-75.4)", "HILLV": "(-32.4)", "HILL": "64.8"}


def ground_input(m, x, y):
    """the inputs both shaders share, as in landscape_material()"""
    wp = B.expr(m, unreal.MaterialExpressionWorldPosition, x, y)
    rel = B.expr(m, unreal.MaterialExpressionWorldPosition, x, y + 200)
    rel.set_editor_property("world_position_shader_offset", unreal.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE)
    ddx, ddy = B.expr(m, unreal.MaterialExpressionDDX, x + 200, y + 200), B.expr(m, unreal.MaterialExpressionDDY, x + 200, y + 300)
    MEL.connect_material_expressions(rel, "", ddx, "")
    MEL.connect_material_expressions(rel, "", ddy, "")
    return {"P": (wp, ""), "VN": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, x, y + 400), ""), "PX": (ddx, ""), "PY": (ddy, ""),
            "Dist": (B.expr(m, unreal.MaterialExpressionPixelDepth, x, y + 500), "")}


def shader(m, name, text, ins, textures, y):
    """HLSL with the outputs colour, OutN (world normal) and OutR (roughness); textures: name -> (asset, sampler type)"""
    c = B.expr(m, unreal.MaterialExpressionCustom, -600, y)
    c.set_editor_property("output_type", C3)
    c.set_editor_property("description", name)
    c.set_editor_property("code", text)
    outs = []
    for n, k in (("OutN", C3), ("OutR", C1)):
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", n)
        o.set_editor_property("output_type", k)
        outs.append(o)
    c.set_editor_property("additional_outputs", outs)
    ins = dict(ins)
    for k, (n, (t, kind)) in enumerate(textures.items()):
        if not t:
            raise RuntimeError(f"{name}: texture {n} is missing")
        e = B.expr(m, unreal.MaterialExpressionTextureObject, -1300, y + k * 90)
        e.set_editor_property("texture", t)
        e.set_editor_property("sampler_type", getattr(unreal.MaterialSamplerType, "SAMPLERTYPE_" + kind))
        ins[n] = (e, "")
    pins = []
    for n in ins:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", n)
        pins.append(i)
    c.set_editor_property("inputs", pins)
    for n, (e, o) in ins.items():
        if not MEL.connect_material_expressions(e, o, c, n):
            raise RuntimeError(f"{name}: cannot connect {n}")
    return c


def course(name, T):
    """The earth of the course (COURSE_HLSL) over the landscape's own shader: T_Course_Land_M.g says how much of the earth lies here, and where
    it thins out the mesh looks exactly like the landscape next to it. Opaque: nothing dithered, no edge."""
    t = B.load_shared()["t"]
    m = material(name)
    m.set_editor_property("tangent_space_normal", False)
    ins = ground_input(m, -2600, 0)
    wp = ins["P"][0]
    scan = lambda folder, q, c: unreal.load_asset(f"/Game/Fab/Megascans/Surfaces/{folder}_{q}/Medium/{q}_tier_2/Textures/T_{q}_2K_{c}")      # noqa: E731
    rocky = ("Desert_Outback_Ground_Dirt_Rocky_09", "xisbchvs")
    # how much earth: the map, torn by the stones of the gravel scan
    cuv = code(m, C2, f"float3 w = LWCToFloat(P) * 0.01; return float2((w.y - {SHAPE['EAST']}) / {SHAPE['LANDU']}, ({SHAPE['NORTH']} - w.x) / {SHAPE['LANDV']}) + 0.5;", -2200, -600, P=wp)
    lm = B.wsample(m, T["T_Course_Land_M"], cuv, -1900, -600)
    brk = B.wsample(m, scan(*rocky, "B"), code(m, C2, "return LWCToFloat(P).xy / 310.0;", -2200, -400, P=wp), -1900, -400)
    cov = code(m, C1, "float n = saturate(dot(B, float3(0.3, 0.59, 0.11)) * 2.6) - 0.5; return smoothstep(0.18, 0.82, G + n * 0.34 * saturate(4.0 * G * (1.0 - G)));", -1500, -500, G=(lm, "G"), B=(brk, "RGB"))
    ins["Cov"] = (cov, "")
    ins["Vc"] = (B.expr(m, unreal.MaterialExpressionVertexColor, -2600, 900), "")
    N_, C_, L_ = "NORMAL", "COLOR", "LINEAR_COLOR"
    new = lambda q, c: next((unreal.load_asset(p.split(".")[0]) for p in EAL.list_assets("/Game/Fab/Megascans/Surfaces", recursive=True) if p.split("/")[-1].split(".")[0].lower().startswith(f"t_{q}_") and p.split(".")[0].endswith("_" + c)), None)      # noqa: E731
    peb = lambda a: unreal.load_asset(f"/Game/Flight/Textures/{a}")      # noqa: E731
    tex = {"LandN": (T["T_Course_Land_N"], N_), "LandM": (T["T_Course_Land_M"], L_), "MndN": (T["T_Course_Mound_N"], N_), "MndM": (T["T_Course_Mound_M"], L_), "TrkN": (T["T_Course_Track_N"], N_), "TrkM": (T["T_Course_Track_M"], L_),
           "LatT": (peb("red_laterite_soil_stones_diff_2k"), C_), "LatN": (peb("red_laterite_soil_stones_nor_gl_2k"), N_),
           "CutT": (new(CUT, "B"), C_), "CutN": (new(CUT, "N"), N_), "LooT": (new(LOOSE, "B"), C_), "LooN": (new(LOOSE, "N"), N_),
           "CloT": (scan("Soil", "olxjG0", "B"), C_), "CloN": (scan("Soil", "olxjG0", "N"), N_), "RkyT": (scan(*rocky, "B"), C_), "RkyN": (scan(*rocky, "N"), N_),
           "RokT": (t["rock_d"], C_), "RokN": (t["rock_n"], N_), "Macro": (t["macro"], L_), "GriN": (T["T_Course_Grit_N"], N_), "GriM": (T["T_Course_Grit_M"], L_)}
    # the landscape, exactly as landscape_material() feeds it, left out where the earth covers it
    shifted = B.op(m, SUB, B.mask(m, wp, "rg", -2250, 1500), B.const(m, (t["x0"], t["x0"]), -2250, 1580), -2100, 1500)
    muv = B.op(m, unreal.MaterialExpressionDivide, shifted, B.const(m, t["extent"], -2100, 1580), -1950, 1500)
    cm, ms, gc = (B.wsample(m, t[k], muv, -1700, 1500 + 200 * i) for i, k in enumerate(("colormap", "masks", "groundcover")))
    shade = B.wsample(m, t["treeshade"], muv, -1700, 2100)
    lin = dict(ins, Cm=(cm, "RGB"), CmA=(cm, "A"), Ms=(ms, "RGB"), MsA=(ms, "A"), Gc=(gc, "RGB"), GcA=(gc, "A"), Ts=(shade, "R"))
    defs = "".join(f"#undef {k}\n#define {k} {v}\n" for k, v in SHAPE.items())
    done_ = {}
    for low in (0, 1):
        head = f"#undef SSF_LOW\n#define SSF_LOW {low}\n"
        e = shader(m, f"Course {low}", head + defs + COURSE_HLSL + "".join(f"#undef {k}\n" for k in SHAPE), ins, tex, 3000 + 2500 * low)
        g = B.ground_node(m, t, lin, low, 8000 + 2500 * low)      # the landscape's own node, so that a change there arrives here
        g.set_editor_property("code", "OutN = normalize(VN); OutR = 0.92; if (Cov > 0.996) return 0;\n" + g.get_editor_property("code"))
        for o in ("return", "OutN", "OutR"):
            q = B.expr(m, unreal.MaterialExpressionLinearInterpolate, -300, 3000 + 2500 * low)
            MEL.connect_material_expressions(g, o, q, "A")
            MEL.connect_material_expressions(e, o, q, "B")
            MEL.connect_material_expressions(cov, "", q, "Alpha")
            done_[o, low] = q
    for o, p in (("return", P.MP_BASE_COLOR), ("OutN", P.MP_NORMAL), ("OutR", P.MP_ROUGHNESS)):
        B.out(m, B.qswitch(m, done_[o, 0], done_[o, 1], 0, 0), p)
    B.out(m, B.const(m, 0.3, 0, 400), P.MP_SPECULAR)
    return done(m)


def lit(m, n, up):
    """What is a hand high gets its light from the bright ground all round it. A shadow side as dark as that of a house would read as a hole, so
    the normals of small lumps lean upwards by `up`."""
    m.set_editor_property("tangent_space_normal", False)
    t = B.expr(m, unreal.MaterialExpressionTransform, -400, 600)
    t.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT)
    t.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    src, pin = n if isinstance(n, tuple) else (n, "")
    if not MEL.connect_material_expressions(src, pin, t, ""):
        raise RuntimeError(f"{m.get_name()}: cannot connect the normal")
    B.out(m, code(m, C3, "return normalize(normalize(N) + float3(0, 0, U));", -200, 600, N=t, U=up), P.MP_NORMAL)


def loose(name, T):
    """gravel, stones, clods, tyres: vertex colour with the grain of a scan, earth where its alpha says so; each one a little different"""
    m = material(name)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1200, 0)
    # heaps of earth (alpha 1) carry the grain of the ground they lie on, in its size; the rest its own
    uv = code(m, C2, "return A > .8 ? P.xy / 95 : U;", -1400, 450, A=(vc, "A"), P=B.expr(m, unreal.MaterialExpressionWorldPosition, -1700, 450), U=coords(m, 0, -1700, 300, 2.0))
    t = B.sample(m, unreal.load_asset("/Game/Fab/Megascans/Surfaces/Soil_olxjG0/Medium/olxjG0_tier_2/Textures/T_olxjG0_2K_B"), uv, -1200, 300)
    n = B.sample(m, unreal.load_asset("/Game/Fab/Megascans/Surfaces/Soil_olxjG0/Medium/olxjG0_tier_2/Textures/T_olxjG0_2K_N"), uv, -1200, 600, normal=True)
    rnd = B.expr(m, unreal.MaterialExpressionPerInstanceRandom, -1200, 900)
    tx = B.expr(m, unreal.MaterialExpressionTextureObject, -1500, 1100)
    tx.set_editor_property("texture", unreal.load_asset("/Game/Fab/Megascans/Surfaces/Soil_olxjG0/Medium/olxjG0_tier_2/Textures/T_olxjG0_2K_B"))
    B.out(m, code(m, C3, """float3 w = float3(.3, .59, .11);
float g = clamp(dot(T, w) / max(dot(Tx.SampleLevel(TxSampler, float2(.5, .5), 12).rgb, w), .004), .35, 1.7);
float e = saturate((A * 1.35 + (g - 1) * .5 - .35) * 1.5);
return lerp(C * lerp(.75, 1.2, saturate(g * .6)), float3(.222, .137, .087) * lerp(g, g * g, .6) * clamp(dot(C, w) / .185, .4, 1.5), e * .85) * lerp(.85, 1.2, R);""", -600, 0, T=(t, "RGB"), C=vc, A=(vc, "A"), R=rnd, Tx=tx), P.MP_BASE_COLOR)
    lit(m, code(m, C3, "return normalize(float3(N.xy * 1.3, N.z));", -600, 600, N=(n, "RGB")), code(m, C1, "return saturate(A * 1.4) * .38;", -600, 750, A=(vc, "A")))
    B.out(m, code(m, C1, "return lerp(.72, .95, saturate(A * 1.5));", -600, 300, A=(vc, "A")), P.MP_ROUGHNESS)
    B.out(m, B.const(m, 0.25, -600, 400), P.MP_SPECULAR)
    return done(m)


def stone(name, scan="Tundra_Icelandic_Rock_Boulder_Volcanic_Medium_32_yibmaat", tint=".225, .145, .098"):
    """scattered along the track: a scanned boulder, small, in the colour of the earth"""
    m = material(name)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    q = scan.split("_")[-1]
    root = f"/Game/Fab/Megascans/3D/{scan}/Medium/" + (f"SM_{q}_tier_2/Textures/T_{q}_2k_" if scan.startswith("Tundra") else f"{q}_tier_2/Textures/T_{q}_2K_")
    t = B.sample(m, unreal.load_asset(root + "B"), None, -900, 0)
    tx = B.expr(m, unreal.MaterialExpressionTextureObject, -900, 700)
    tx.set_editor_property("texture", unreal.load_asset(root + "B"))
    B.out(m, code(m, C3, """float3 w = float3(.3, .59, .11);
return clamp(dot(T, w) / max(dot(Tx.SampleLevel(TxSampler, float2(.5, .5), 12).rgb, w), .004), .3, 1.35) * float3(TINT);""".replace("TINT", tint), -500, 0, T=(t, "RGB"), Tx=tx), P.MP_BASE_COLOR)
    lit(m, (B.sample(m, unreal.load_asset(root + "N"), None, -900, 300, normal=True), "RGB"), B.const(m, 0.45, -500, 700))
    B.out(m, B.const(m, 0.9, -500, 400), P.MP_ROUGHNESS)
    B.out(m, B.const(m, 0.2, -500, 500), P.MP_SPECULAR)
    return done(m)


ERRORS = []


def attempt(make, name, *a, **k):
    """one broken material does not hide the errors of the next ones"""
    try:
        return make(name, *a, **k)
    except Exception:  # noqa: BLE001
        ERRORS.append(name)
        unreal.log_error(f"[course] {name}: " + traceback.format_exc())


def clear(limit=30):
    """removes the last import; an editor that is open keeps files it has read, so let go of them first and try again"""
    t0 = time.time()
    while True:
        old = [str(a) for a in EAL.list_assets(DEST)] if EAL.does_directory_exist(DEST) else []
        old = old or [os.path.basename(f) for f in glob.glob(os.path.join(FILES, "*.uasset"))]      # gone for the editor, still on the disk
        if not old or time.time() - t0 > limit:
            return old
        for a in old:
            if a.startswith("/"):
                unreal.load_asset(a)
        try:
            unreal.IslandBuilderLibrary.release_asset_files()
        except AttributeError:
            pass
        EAL.delete_directory(DEST)
        unreal.SystemLibrary.collect_garbage()
        for f in glob.glob(os.path.join(FILES, "*.uasset")):
            try:
                os.remove(f)
            except OSError:
                time.sleep(1)


MAPS = {"T_Course_Land_N": dict(normal=True, clamp="xy"), "T_Course_Land_M": dict(linear=True, fine=True, clamp="xy"),
        "T_Course_Mound_N": dict(normal=True, clamp="xy"), "T_Course_Mound_M": dict(linear=True, fine=True, clamp="xy"),
        "T_Course_Track_N": dict(normal=True, clamp="xy"), "T_Course_Track_M": dict(linear=True, fine=True, clamp="xy"),
        "T_Course_Grit_N": dict(normal=True), "T_Course_Grit_M": dict(linear=True, fine=True),
        "T_Course_Wood": {}, "T_Course_Wood_N": dict(normal=True), "T_Course_Signs": dict(clamp="xy")}


def rocks():
    """the boulders of the rock field: grey stone, dusty with the red earth"""
    for n, k in {"M_JeepRock": dict(tint=".215, .190, .165"), "M_JeepRock_B": dict(scan="Tundra_Icelandic_Rock_Boulder_Volcanic_Medium_25_yicrbes", tint=".200, .172, .148")}.items():
        if not EAL.does_asset_exist(f"{DEST}/{n}"):
            attempt(stone, n, **k)


def main():
    if os.environ.get("SSF_COURSE") == "material":
        # only the ground, with the maps as they are now; a material in use cannot be emptied, so it is made again
        T = {n: picture(n, **k) for n, k in MAPS.items() if n.startswith(("T_Course_Land", "T_Course_Mound", "T_Course_Track", "T_Course_Grit"))}
        if EAL.does_asset_exist(f"{DEST}/M_JeepCourse"):
            EAL.delete_asset(f"{DEST}/M_JeepCourse")
        attempt(course, "M_JeepCourse", T)
        rocks()
        return log("DONE material" + (", FAILED: " + ", ".join(ERRORS) if ERRORS else ""))
    parts = [p for p in os.environ.get("SSF_PARTS", "").split(",") if p]
    # from scratch: emptying the materials of an earlier run crashes the 5.9 editor
    left = [] if parts else clear()
    if left:
        raise RuntimeError(f"another program keeps these open, nothing was imported: {left}")
    if parts:
        slots = {k: unreal.load_asset(f"{DEST}/{k}") for k in ("M_CourseLoose", "M_CourseWood", "M_CourseSign")}
    else:
        T = {n: picture(n, **k) for n, k in MAPS.items()}
        slots = {"M_CourseLoose": attempt(loose, "M_CourseLoose", T), "M_CourseWood": attempt(timber, "M_CourseWood", T), "M_CourseSign": attempt(painted, "M_CourseSign", T)}
        attempt(course, "M_JeepCourse", T)
        attempt(stone, "M_JeepStone")
        attempt(stone, "M_JeepStone_B", scan="Tundra_Icelandic_Rock_Boulder_Volcanic_Medium_25_yicrbes")
        attempt(stone, "M_JeepStone_C", scan="Rock_Granite_qktcj")
        attempt(stone, "M_JeepStone_D", scan="Sharp_Rock_qlEdX")
        rocks()
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    files = [os.path.join(SRC, f"SM_{k}.fbx") for k in LODS if not parts or k in parts]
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
            unreal.log_error(f"[course] {name} was not imported")
            continue
        for i, sm in enumerate(mesh.static_materials):
            key = str(sm.material_slot_name).split(".")[0]
            if slots.get(key):
                mesh.set_material(i, slots[key])
            else:
                unreal.log_error(f"[course] {name}: no material for slot {key}")
        steps = LODS.get(name[3:])
        if steps:
            r = unreal.StaticMeshReductionOptions()
            r.auto_compute_lod_screen_size = False
            r.reduction_settings = [unreal.StaticMeshReductionSettings(p, s) for p, s in steps]
            sme.set_lods(mesh, r)
        EAL.save_loaded_asset(mesh)
        b = mesh.get_bounding_box()
        log(f"{name} {[mesh.get_num_triangles(k) for k in range(mesh.get_num_lods())]} triangles, {len(mesh.static_materials)} materials, min {[round(v) for v in b.min.to_tuple()]} max {[round(v) for v in b.max.to_tuple()]}")
        n += 1
    lost = [a for a in ["M_JeepCourse", "M_JeepStone", "M_JeepStone_B", "M_JeepStone_C", "M_JeepStone_D", "M_JeepRock", "M_JeepRock_B", *slots, *MAPS, *("SM_" + k for k in LODS)] if not os.path.exists(os.path.join(FILES, a + ".uasset"))]
    ERRORS.extend(a + " (no file)" for a in lost if a not in ERRORS)
    log(f"DONE {n} of {len(files)} parts" + (", FAILED: " + ", ".join(ERRORS) if ERRORS else ""))


try:
    main()
except Exception:  # noqa: BLE001
    unreal.log_error("[course] FAILED: " + traceback.format_exc())
if os.environ.get("SSF_QUIT") == "1":
    unreal.SystemLibrary.quit_editor()
