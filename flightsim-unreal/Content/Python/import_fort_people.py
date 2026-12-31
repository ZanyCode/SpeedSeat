"""The garrison (Tools/build_fort_people.py) in the game: textures, the material with the bones in the vertex shader, meshes with four LODs.

    python Tools/dev/ssf.py py Content/Python/import_fort_people.py            (SSF_ONLY=soldier_a,...)

SSF_FORT_TRIAL=<folder> takes a trial build (FORT_PEOPLE_OUT of build_fort_people.py) and writes to a folder of its own: nothing of the game changes.

Custom data of an instance (Tools/fort_people.json describes it): 0-2 skin, 3-5 top, 6-8 lower part (linear, negative = the figure's own),
top 2,2,2 = a sailor's striped shirt,
9 first row of the clip, 10 its number of rows, 11 phase, 12 loops per second, 13 equipment (bits), 14 row it comes from (-1 none), 15 time of the change.
"""
import glob
import json
import math
import os

import unreal

import build_level as B
import import_people as IP
import kit

EAL, MEL, MP = B.EAL, B.MEL, unreal.MaterialProperty
TRIAL = os.environ.get("SSF_FORT_TRIAL")
SRC = TRIAL or os.path.join(B.TOOLS_OUT, "fort_people")
HOME = "/Game/Flight/Fort/People" + ("Trial" if TRIAL else "")
MARK = "trial_" if TRIAL else ""
STRIPES = (2.0, 2.0, 2.0)
DIST = (7.0, 24.0, 70.0)
NDATA = 16

# matrices of up to four bones, two rows and, while a clip changes, the row it comes from
BONES = """
struct FB
{
    Texture2D T;
    void row(float4 ix, float4 w, int r, float k, inout float4 a, inout float4 b, inout float4 c)
    {
        for (int i = 0; i < 4; ++i)
        {
            if (w[i] < 0.004) continue;
            int x = int(ix[i]) * 3; float f = w[i] * k;
            a += T.Load(int3(x, r, 0)) * f; b += T.Load(int3(x + 1, r, 0)) * f; c += T.Load(int3(x + 2, r, 0)) * f;
        }
    }
};
FB S; S.T = T;
float4 e = float4(U1.xy, U2.xy) + 0.0001, ix = floor(e), w = max(e - ix - 0.0001, 0.0);
w /= max(dot(w, 1.0), 0.001);
float row0 = max(D3.x, 0.0), n = max(D3.y, 1.0);
float f = frac(D3.z + max(D4.x, 0.0) * Clock) * n, i0 = min(floor(f), n - 1.0), i1 = fmod(i0 + 1.0, n), k = n > 1.5 ? f - i0 : 0.0;
float4 a = 0, b = 0, c = 0;
float old = D5.x >= 0.0 ? 1.0 - smoothstep(0.0, 0.2, Clock - D5.y) : 0.0;
S.row(ix, w, int(row0 + i0), (1.0 - k) * (1.0 - old), a, b, c);
if (k > 0.0) S.row(ix, w, int(row0 + i1), k * (1.0 - old), a, b, c);
if (old > 0.0) S.row(ix, w, int(D5.x), old, a, b, c);
"""
FACE = """
// eyeballs (1, 2), upper lids (3, 4) and jaw (5), only in the first LOD; the last pixel of a row: gaze left, gaze down, mouth, visitor (fort_people_clips.FACE)
[branch] if (U3.y > 0.5)
{
    int kind = int(floor(U3.y + 0.001)), X = COLUMN; float wt = saturate((U3.y - kind) / 0.99), seed = frac(D3.z * 7.31 + 0.13);
    float4 F = T.Load(int3(X, int(row0 + i0), 0)) * (1.0 - k) * (1.0 - old);
    if (k > 0.0) F += T.Load(int3(X, int(row0 + i1), 0)) * k * (1.0 - old);
    if (old > 0.0) F += T.Load(int3(X, int(D5.x), 0)) * old;
    float3 at = kind == 5 ? Jaw : ((kind == 1 || kind == 3) ? EyeL.xyz : EyeR.xyz);
    at.z -= 1.0;
    float left = 0.0, down = 0.0;
    if (kind == 5)
    {
        float say = 0.30 + 0.70 * abs(sin(Clock * 7.1 + seed * 9.0) * sin(Clock * 2.3 + seed * 5.0));
        float open = F.z > 1.0 ? F.z - 1.0 : (F.z > 0.0 ? F.z * say : -F.z * (0.5 + 0.5 * sin(Clock * 8.0)));
        down = wt * 0.115 * open;
    }
    else
    {
        // the eyes jump a little every second or two, and go to a visitor who is near and not too far aside
        float hop = floor(Clock * 0.7 + seed * 10.0);
        left = F.x + (frac(sin(hop * 12.99 + seed * 78.2) * 437.5) - 0.5) * 0.14; down = F.y + (frac(sin(hop * 39.3 + seed * 11.1) * 437.5) - 0.5) * 0.05;
        float3 me = float3(dot(a.xyz, at) + a.w, dot(b.xyz, at) + b.w, dot(c.xyz, at) + c.w);
        float3 d = Cam * float3(0.01, -0.01, 0.01) + (LP * float3(0.01, -0.01, 0.01) - float3(0, 0, 1)) - me;
        float3 h = a.xyz * d.x + b.xyz * d.y + c.xyz * d.z;
        float vl = atan2(h.y, max(h.x, 0.001)), vd = -atan2(h.z, max(length(h.xy), 0.001));
        float see = h.x > 0.0 ? saturate(F.w) * (1.0 - smoothstep(4.0, 6.5, length(d))) * (1.0 - smoothstep(0.50, 0.75, abs(vl))) * (1.0 - smoothstep(0.35, 0.55, abs(vd))) : 0.0;
        see *= smoothstep(-0.55, -0.45, sin(Clock * 0.5 + seed * 6.28));
        left = lerp(left, clamp(vl, -0.52, 0.52), see); down = lerp(down, clamp(vd, -0.38, 0.38), see);
        float t = frac(Clock / (3.4 + 2.2 * seed) + seed);
        float shut = max(1.0 - smoothstep(0.0, 0.018, abs(t - 0.02)), saturate(-F.w));
        // looking down the lid comes at most half way: 14 degrees shut some eyes, so with a share of the gaze (24 degrees) they were closed
        if (kind > 2) { float all = kind == 3 ? EyeL.w : EyeR.w; down = wt * lerp(down < 0.0 ? max(down, -0.2) * 0.6 : all * 0.5 * saturate(down / 0.42), all, shut); left = 0.0; }
    }
    float3 v = p - at; float s1, c1, s2, c2;
    sincos(down, s1, c1); sincos(left, s2, c2);
    v = float3(v.x * c1 + v.z * s1, v.y, v.z * c1 - v.x * s1);
    p = at + float3(v.x * c2 - v.y * s2, v.x * s2 + v.y * c2, v.z);
}
"""
MOVE = BONES + """
float3 p0 = LP * float3(0.01, -0.01, 0.01) - float3(0, 0, 1), p = p0;                // metres, Y to the left as in Blender, about a point 1 m up
""" + FACE + """
float3 q = float3(dot(a.xyz, p) + a.w, dot(b.xyz, p) + b.w, dot(c.xyz, p) + c.w);
float g = round(U3.x), m = max(D4.y, 0.0);
bool gone = g > 0.5 ? frac(floor(m / exp2(g - 1.0)) * 0.5) < 0.25 : (g < -0.5 ? fmod(m, HATBITS.0) > 0.5 : false);      // equipment he does not have; hair under a hat
if (gone) q = 0;
return (q - p0) * float3(100, -100, 100);
"""
TURN = BONES + """
float3 v = V * float3(1, -1, 1);
return normalize(float3(dot(a.xyz, v), dot(b.xyz, v), dot(c.xyz, v)) + float3(0, 0, 0.00001)) * float3(1, -1, 1);
"""

COLOUR = """
float3 c = C.rgb;
float3 top = D1.x >= 0.0 ? D1 : Top;
[branch] if (D1.x > 1.5)                                                           // stripes, round the body and round the sleeves
{
    float side = abs(YZ.x), along = YZ.y - 0.3 - 0.42 * max(side - 0.05, 0.0) * saturate((YZ.y - Arm.y + 0.06) / 0.08);
    float t = (side - Arm.x) * Arm.z + (YZ.y - Arm.y) * Arm.w;
    if (t > 0.025 && side > Arm.x - 0.02) along = t + 0.012;
    float f = along / 0.046, wide = max(fwidth(YZ.x) + fwidth(YZ.y), 0.0005) / 0.046;
    top = lerp(float3(0.60, 0.58, 0.52), float3(0.030, 0.040, 0.060), Gear > 0.5 ? 1.0 : lerp(saturate((0.27 - abs(frac(f) - 0.5)) / wide + 0.5), 0.54, saturate(wide * 1.6 - 0.6)));
}
float3 low = D2.x >= 0.0 ? D2 : Low;
c *= lerp(1.0, Gain * top, VC.r) * lerp(1.0, Gain * low, VC.g);
float3 skin = D0.x >= 0.0 ? clamp(pow(D0 / float3(0.17, 0.085, 0.05), 0.45), 0.72, 1.32) : 1.0;
c *= lerp(1.0, skin, VC.b * (1.0 - Gear));
float sk = VC.b * (1.0 - Gear), eye = step(VC.a, 0.2) * (1.0 - Gear) * Ball;
float2 t = (N.rg * 2.0 - 1.0) * float2(1.0, -1.0);
float gl = 0.0;
Gl = 0.0;
[flatten] if (eye > 0.5)                                                           // the eye is drawn, not photographed: sharp at any distance
{
    float3 e = YZ.x > 0.0 ? EyeL.xyz : EyeR.xyz, d = normalize(float3(YZ.z, YZ.xy) - e);
    float3 ax = float3(0.9945, YZ.x > 0.0 ? 0.105 : -0.105, 0.0);
    float a = acos(clamp(dot(d, ax), -1.0, 1.0)) / 0.355, w = max(fwidth(a), 0.01);
    float2 q = float2(dot(d, float3(-ax.y, ax.x, 0.0)), d.z);
    float rays = 0.5 + 0.25 * sin(atan2(q.y, q.x) * 23.0) + 0.25 * sin(atan2(q.y, q.x) * 41.0 + 2.0);
    float3 ball = lerp(float3(0.50, 0.44, 0.40), float3(0.42, 0.20, 0.15), smoothstep(1.7, 3.0, a)) * White;
    float3 ir = Iris * lerp(0.60 + 0.7 * rays * smoothstep(0.25, 0.6, a), 0.22, smoothstep(0.74, 0.98, a)) * (1.0 + 0.9 * saturate(-q.y * 4.0));      // light gathers at the bottom
    ir *= 0.02 + 0.98 * smoothstep(0.42 - 0.5 * w, 0.46 + 0.5 * w, a);
    c = lerp(ir, ball, smoothstep(1.0 - max(w, 0.07), 1.0 + max(w, 0.05), a));
    c *= lerp(1.0, 0.30, smoothstep(-0.04, 0.26, d.z)) * lerp(1.0, 0.55, smoothstep(0.26, 0.62, abs(q.x)));                             // the upper lid and its lashes throw a shadow
    float2 g = q / 0.348 - float2(0.30, 0.16);                                      // the sky in it, over the edge of the pupil
    Gl = (1.0 - smoothstep(0.10, 0.10 + max(w, 0.06), length(g))) * 1.7 * saturate(0.13 / w);      // from afar it would fill the iris
    t = 0.0;
}
else if (sk > 0.5)
{
    t += (Pore.rg * 2.0 - 1.0) * float2(0.55, -0.55);
    c *= 0.86 + 0.28 * Pore.b;
    gl = (0.5 - Pore.b) * 0.30;
}
float3 nt = float3(t, sqrt(saturate(1.0 - dot(t, t))));
float ao = N.b * lerp(1.0, VC.b, Gear);
c *= lerp(1.0, ao, 0.22 - 0.1 * VC.b * (1.0 - Gear));
// the normal turned with the bones: Wn and Wt come from the vertex shader
float3 wn = normalize(Wn), wt = normalize(Wt - wn * dot(Wt, wn));
float3 wb = cross(wn, wt) * (determinant(Parameters.TangentToWorld) < 0.0 ? -1.0 : 1.0);
float side = Parameters.TwoSidedSign;
Nrm = normalize(wt * nt.x + wb * nt.y + wn * nt.z) * side;
A = ao;
R = clamp((VC.a - sk * 0.07) * N.a + gl, 0.08, 1.0);                                 // skin has a sheen where forehead, nose and cheekbones face the light
if (eye > 0.5) R = 0.20;
S = (0.35 + 0.07 * sk) * (VC.a > 0.9 ? 0.45 : 1.0) * (1.0 - 0.72 * step(0.5, eye));      // the whole sky in the ball made it shine out of a dark face
if (dot(Room, 1.0) > 0.001) S = 0.0;                                               // below the ground: LIGHT does it all
Own = c;
return dot(Room, 1.0) > 0.001 ? 0.0 : c;
"""

BOUNCE = (.18, .10)                                         # made-up light from sunlit ground on Hoch and Niedrig, little: it knows no cloud and no house, more makes people in the shade glow orange

LIGHT = """
float3 v = normalize(V), n = normalize(N);
float3 to = normalize(v + float3(float2(-v.y, v.x) * 0.16, 0.13));                 // where the ball has to face for the sky to be seen in it: a little above and beside the middle, clear of the lid
float eye = step(VC.a, 0.2) * (1.0 - Gear);
float sk = VC.b * (1.0 - Gear);
float glint = (smoothstep(0.9930, 0.9965, dot(n, to)) + 0.25 * smoothstep(0.985, 0.992, dot(n, normalize(v - float3(float2(-v.y, v.x) * 0.20, 0.14))))) * eye * 0.5 + Gl;
float3 c = lerp(C, dot(C, float3(0.3, 0.6, 0.1)).xxx, 0.35 * sk);
Lamp = 0;
if (dot(Room, 1.0) > 0.001)                                                        // rooms without light of the engine: lamps above, a little from the side
{
    float up = normalize(Fine).z, side = dot(normalize(Fine).xy, float2(0.6, 0.8));
    Lamp = Own * Room * (0.62 + 0.42 * up + 0.16 * side) * lerp(0.55, 1.0, AO) * 3.18 * (1.0 + 0.25 * sk);
    return glint * 0.45;
}
float night = saturate((Night - 0.35) * 2.0);                                       // lamps are on: windows and lanterns light no face by themselves on Niedrig, dark ones were black holes
Lamp = lerp(Own, max(Own, float3(0.15, 0.090, 0.060)), sk) * float3(1.0, 0.78, 0.52) * night * FILL * (0.35 + 0.65 * sk) * (0.70 + 0.30 * normalize(Fine).z) * lerp(0.5, 1.0, AO);
return c * (1.0 + .20 * sk) + glint * 1.0;
""".replace("FILL", "0.24")


def info():
    return json.load(open(os.path.join(TRIAL, "clips.json") if TRIAL else os.path.join(B.PROJ, "Tools", "fort_people.json"), encoding="utf-8"))


def _bones_default():
    return _bones(sorted(glob.glob(os.path.join(SRC, "T_*_B.exr")))[0])


def _bones(path):
    """float picture without any filter or smaller versions, always in memory"""
    name = os.path.splitext(os.path.basename(path))[0]
    asset = f"{HOME}/{name}"
    new, stamp, now = kit._stamp(MARK + "fort_" + name, [path], ";3")
    if new or not EAL.does_asset_exist(asset):
        B.import_files([path], HOME, replace=True)
        kit._done(stamp, now)
    t = unreal.load_asset(asset)
    ch = False
    for k, v in {"srgb": False, "compression_settings": unreal.TextureCompressionSettings.TC_HDR, "mip_gen_settings": unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, "filter": unreal.TextureFilter.TF_NEAREST,
                 "never_stream": True, "lod_group": unreal.TextureGroup.TEXTUREGROUP_COLOR_LOOKUP_TABLE, "address_x": unreal.TextureAddress.TA_CLAMP, "address_y": unreal.TextureAddress.TA_CLAMP,
                 "power_of_two_mode": unreal.TexturePowerOfTwoSetting.NONE}.items():
        if t.get_editor_property(k) != v:
            t.set_editor_property(k, v)
            ch = True
    if ch:
        EAL.save_loaded_asset(t)
    return t


OLD = {"face": {"eyes": [[.094, .032, 1.687], [.094, -.032, 1.687]], "shut": [14, 14], "jaw": [.025, 0, 1.619]}, "arm": [.17, 1.42, .55, -.83], "bones": 59}      # for a build from before the faces moved


def _face():
    """eyes, jaw and arm of the first figure: defaults of the material"""
    return OLD | json.load(open(sorted(p for p in glob.glob(os.path.join(SRC, "*.json")) if os.path.basename(p) not in ("clips.json", "fort_gear.json"))[0]))


def _rgba(m, e):
    a = B.expr(m, unreal.MaterialExpressionAppendVector, -1600, 3800)
    MEL.connect_material_expressions(e, "", a, "A")
    MEL.connect_material_expressions(e, "A", a, "B")
    return a


def material(cut=False, gear=False):
    hats = max(int(info().get("hats", 0)), 1)

    def make(m):
        m.set_editor_property("tangent_space_normal", False)
        if cut:
            m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
            m.set_editor_property("two_sided", True)
            m.set_editor_property("opacity_mask_clip_value", 0.35)
        first = os.path.basename(sorted(glob.glob(os.path.join(SRC, "T_*_B.exr")))[0])[2:-6]
        s = []
        for i, n in enumerate("CN"):
            e = B.expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -1000, i * 300)
            e.set_editor_property("parameter_name", n)
            e.set_editor_property("texture", _texture(first, n))
            e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR if n == "C" else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            s.append(e)
        bt = B.expr(m, unreal.MaterialExpressionTextureObjectParameter, -1800, 2400)
        bt.set_editor_property("parameter_name", "B")
        bt.set_editor_property("texture", _bones_default())
        bt.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        p = {}
        for i, n in enumerate(("Top", "Low")):
            e = B.expr(m, unreal.MaterialExpressionVectorParameter, -1000, 600 + i * 200)
            e.set_editor_property("parameter_name", n)
            e.set_editor_property("default_value", unreal.LinearColor(.2, .17, .1, 1))
            p[n] = (e, "")
        gain = B.expr(m, unreal.MaterialExpressionScalarParameter, -1000, 1000)
        gain.set_editor_property("parameter_name", "Gain")
        gain.set_editor_property("default_value", 2.0)
        vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1300, 1000)
        va = B.expr(m, unreal.MaterialExpressionAppendVector, -1000, 1100)
        MEL.connect_material_expressions(vc, "", va, "A")
        MEL.connect_material_expressions(vc, "A", va, "B")
        # ---- vertex shader
        ins = {"T": bt, "Clock": B.expr(m, unreal.MaterialExpressionTime, -1800, 2500)}
        for i in (1, 2, 3):
            e = B.expr(m, unreal.MaterialExpressionTextureCoordinate, -1800, 2500 + i * 100)
            e.set_editor_property("coordinate_index", i)
            if i < 3:
                ins[f"U{i}"] = e
            else:
                gu = e
        for n, i in (("D3", 9), ("D4", 12), ("D5", 14)):
            if i < 14:
                ins[n] = kit._custom3(m, i, 2900 + i * 30)
            else:                                              # the last two one by one
                q = []
                for j in (14, 15):
                    e = B.expr(m, unreal.MaterialExpressionPerInstanceCustomData, -1800, 3300 + j * 60)
                    e.set_editor_property("data_index", j)
                    e.set_editor_property("const_default_value", -1.0)
                    q.append(e)
                a = B.expr(m, unreal.MaterialExpressionAppendVector, -1600, 3400)
                MEL.connect_material_expressions(q[0], "", a, "A")
                MEL.connect_material_expressions(q[1], "", a, "B")
                ins[n] = a
        lp = B.expr(m, unreal.MaterialExpressionLocalPosition, -1800, 3600)

        def turn(e, a, b, x):
            t = B.expr(m, unreal.MaterialExpressionTransform, x, 3000)
            t.set_editor_property("transform_source_type", a)
            t.set_editor_property("transform_type", b)
            if not MEL.connect_material_expressions(e, "", t, ""):
                B.log("fort people: transform not connected")
            return t
        WL = (unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, unreal.MaterialVectorCoordTransform.TRANSFORM_INSTANCE)      # not TRANSFORM_LOCAL: it leaves out the turn of the instance, the way back does not
        LW = (unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        wp = B.expr(m, unreal.MaterialExpressionWorldPosition, -2400, 3500)          # from this point to the camera, in the frame of the figure
        wp.set_editor_property("world_position_shader_offset", unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        sub = B.expr(m, unreal.MaterialExpressionSubtract, -2100, 3500)
        MEL.connect_material_expressions(B.expr(m, unreal.MaterialExpressionCameraPositionWS, -2400, 3400), "", sub, "A")
        MEL.connect_material_expressions(wp, "", sub, "B")
        cam = turn(sub, *WL, -1900)
        where = {}
        f = _face()["face"]
        for n, v in (("EyeL", (*f["eyes"][0], .5)), ("EyeR", (*f["eyes"][1], .5)), ("Jaw", (*f["jaw"], 0)), ("Arm", _face()["arm"])):
            e = B.expr(m, unreal.MaterialExpressionVectorParameter, -1800, 3800)
            e.set_editor_property("parameter_name", n)
            e.set_editor_property("default_value", unreal.LinearColor(*v))
            where[n] = e
        arm = where.pop("Arm")
        where["EyeL"], where["EyeR"] = (_rgba(m, where[n]) for n in ("EyeL", "EyeR"))
        yz = B.expr(m, unreal.MaterialExpressionVertexInterpolator, -700, 3300)      # height and side in the rest pose, for the stripes
        MEL.connect_material_expressions(B.hlsl(m, "return float3(-LP.y, LP.z, LP.x) * 0.01;", {"LP": lp}, "FLOAT3", x=-1200, y=3300), "", yz, "VS")
        w = B.hlsl(m, MOVE.replace("HATBITS", str(2 ** hats.bit_length())).replace("COLUMN", str(_face()["bones"] * 3)), {**ins, "U3": gu, "LP": lp, "Cam": cam, **where}, x=-1200, y=2400)
        B.out(m, turn(w, *LW, -900), MP.MP_WORLD_POSITION_OFFSET)
        dirs = []
        for cls in (unreal.MaterialExpressionVertexNormalWS, unreal.MaterialExpressionVertexTangentWS):
            v = turn(B.expr(m, cls, -1800, 3700), *WL, -1500)
            v = turn(B.hlsl(m, TURN, {**ins, "V": v}, x=-1200, y=3000), *LW, -900)
            i = B.expr(m, unreal.MaterialExpressionVertexInterpolator, -700, 3000)
            if not MEL.connect_material_expressions(v, "", i, "VS"):
                B.log("fort people: interpolator not connected")
            dirs.append(i)
        room = B.expr(m, unreal.MaterialExpressionVectorParameter, -1000, 1500)       # custom primitive data 0-2 of the component: light of a room, 0 = outdoors
        room.set_editor_property("parameter_name", "Room")
        room.set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))
        room.set_editor_property("use_custom_primitive_data", True)
        room.set_editor_property("primitive_data_index", 0)
        iris = B.expr(m, unreal.MaterialExpressionVectorParameter, -1000, 1700)
        iris.set_editor_property("parameter_name", "Iris")
        iris.set_editor_property("default_value", unreal.LinearColor(.10, .05, .025, 1))
        pu = B.expr(m, unreal.MaterialExpressionTextureCoordinate, -1500, 1800)
        pu.set_editor_property("u_tiling", 21.0)
        pu.set_editor_property("v_tiling", 42.0)
        pore = B.expr(m, unreal.MaterialExpressionTextureSample, -1000, 1800)
        pore.set_editor_property("texture", _pores())
        pore.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        MEL.connect_material_expressions(pu, "", pore, "UVs")
        c = B.custom_node(m, COLOUR, {"YZ": (yz, ""), "EyeL": (where["EyeL"], ""), "EyeR": (where["EyeR"], ""), "Iris": (iris, ""), "White": (iris, "A"), "Pore": (pore, "RGB"), "Ball": (B.const(m, 0.0 if cut else 1.0), ""), "Arm": (_rgba(m, arm), ""), "Room": (room, ""), "C": (s[0], "RGB"), "N": (s[1], "RGBA"), "VC": (va, ""), **p, "Gain": (gain, ""), "Gear": (B.const(m, 1.0 if gear else 0.0), ""), "Wn": (dirs[0], ""), "Wt": (dirs[1], ""),
                                      "D0": (kit._custom3(m, 0, 1200), ""), "D1": (kit._custom3(m, 3, 1300), ""), "D2": (kit._custom3(m, 6, 1400), "")}, {"R": "FLOAT1", "A": "FLOAT1", "S": "FLOAT1", "Nrm": "FLOAT3", "Own": "FLOAT3", "Gl": "FLOAT1"})
        B.out(m, c, MP.MP_BASE_COLOR, "return")
        for q, n in ((MP.MP_ROUGHNESS, "R"), (MP.MP_AMBIENT_OCCLUSION, "A"), (MP.MP_SPECULAR, "S"), (MP.MP_NORMAL, "Nrm")):
            B.out(m, c, q, n)
        if cut:
            B.out(m, s[0], MP.MP_OPACITY_MASK, "A")
        lit = B.custom_node(m, LIGHT, {"C": (c, "return"), "VC": (va, ""), "Gear": (B.const(m, 1.0 if gear else 0.0), ""), "N": (dirs[0], ""), "V": (B.expr(m, unreal.MaterialExpressionCameraVectorWS, -1300, 1900), ""),
                                       "Room": (room, ""), "Own": (c, "Own"), "Fine": (c, "Nrm"), "AO": (c, "A"), "Gl": (c, "Gl"), "Night": (B.night_param(m, -1300, 2100, "Lamps"), "")}, {"Lamp": "FLOAT3"}, -300)
        e = kit.shade_bounce(m, (lit, "return"), high=BOUNCE[0], low=BOUNCE[1])
        sm = B.expr(m, unreal.MaterialExpressionAdd, 0, 1900)
        MEL.connect_material_expressions(e, "", sm, "A")
        MEL.connect_material_expressions(lit, "Lamp", sm, "B")
        B.out(m, sm, MP.MP_EMISSIVE_COLOR)
    return kit.cached("M_FortPeople" + ("Cut" if cut else "") + ("Gear" if gear else ""), (COLOUR, LIGHT, MOVE, TURN, cut, gear, hats, _face()["bones"], 1, *BOUNCE), make)


def _pores():
    """small tiling picture of pores and fine lines for every bare skin (Tools/make_fort_people_textures.py --pores): normal in RG, height in B"""
    path, asset = os.path.join(SRC, "T_fort_pores.png"), f"{HOME}/T_fort_pores"
    if os.path.exists(path):
        new, stamp, now = kit._stamp(f"{MARK}fort_T_pores", [path], ";1")
        if new or not EAL.does_asset_exist(asset):
            B.import_files([path], HOME, replace=True)
            t = unreal.load_asset(asset)
            t.set_editor_property("srgb", False)
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
            t.set_editor_property("compression_no_alpha", True)
            EAL.save_loaded_asset(t)
            kit._done(stamp, now)
    return unreal.load_asset(asset)


def shade_material():
    """soft dark spot on the ground under the feet; darkens whatever light there is, so it fits day, night and rooms"""
    def make(m):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", True)
        uv = B.expr(m, unreal.MaterialExpressionTextureCoordinate, -900, 0)
        B.out(m, B.const(m, (0.0, 0.0, 0.0)), MP.MP_EMISSIVE_COLOR)
        B.out(m, B.hlsl(m, "float r = saturate(1.0 - length(UV * 2.0 - 1.0)); return 0.66 * smoothstep(0.0, 0.72, r);", {"UV": uv}, "FLOAT1"), MP.MP_OPACITY)
    return kit.cached("M_FortFootShade", ("foot shade", 4), make)


def _texture(name, kind):
    path, asset = os.path.join(SRC, f"T_{name}_{kind}.png"), f"{HOME}/T_{name}_{kind}"
    if os.path.exists(path):                                   # not B.tex: build_fort.py replaces it by one that never imports a changed picture again
        new, stamp, now = kit._stamp(f"{MARK}fort_T_{name}_{kind}", [path], ";1")
        if new or not EAL.does_asset_exist(asset):
            B.import_files([path], HOME, replace=True)
            kit._done(stamp, now)
    t = unreal.load_asset(asset)
    ch = t.srgb != (kind == "C")
    if ch:
        t.set_editor_property("srgb", kind == "C")
    j = os.path.join(SRC, name + ".json")
    solid = kind == "C" and (name == "fort_gear" or os.path.exists(j) and "Cut" not in json.load(open(j)).get("slots", ("Cut",)))      # no hair cards: half the size without alpha
    for k, v in {"compression_settings": unreal.TextureCompressionSettings.TC_DEFAULT if solid else unreal.TextureCompressionSettings.TC_BC7, "compression_no_alpha": solid, "max_texture_size": 2048 if kind == "C" else 512, "lod_group": unreal.TextureGroup.TEXTUREGROUP_WORLD}.items():
        if t.get_editor_property(k) != v:
            t.set_editor_property(k, v)
            ch = True
    if ch:
        EAL.save_loaded_asset(t)
    return t


def _white(i):
    """how bright the white of the eye is: beside dark skin a photo shows it far darker than paper"""
    s = i.get("skin", {}).get("face", (.5, .25, .16))
    return min(.78, .36 + 1.25 * (.3 * s[0] + .6 * s[1] + .1 * s[2]))


def _instance(name, slot, i):
    gear = slot == "Gear"
    path = f"{HOME}/MI_{name}" + ("" if slot == "Body" else "_" + slot)
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else B.AT.create_asset(path.rsplit("/", 1)[1], HOME, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    p = material(slot == "Cut", gear)
    if mi.get_editor_property("parent") != p:
        MEL.set_material_instance_parent(mi, p)
    src = "fort_gear" if gear else name
    MEL.set_material_instance_texture_parameter_value(mi, "C", _texture(src, "C"))
    MEL.set_material_instance_texture_parameter_value(mi, "N", _texture(src, "N"))
    MEL.set_material_instance_texture_parameter_value(mi, "B", _bones(os.path.join(SRC, f"T_{name}_B.exr")))
    for k in ("top", "low"):
        MEL.set_material_instance_vector_parameter_value(mi, k.title(), unreal.LinearColor(*i.get(k, (.2, .17, .1)), 1))
    f = i.get("face", OLD["face"])
    for k, v in (("EyeL", (*f["eyes"][0], math.radians(f["shut"][0]))), ("EyeR", (*f["eyes"][1], math.radians(f["shut"][1]))), ("Jaw", (*f["jaw"], 0)), ("Arm", i.get("arm", OLD["arm"]))):
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v))
    MEL.set_material_instance_vector_parameter_value(mi, "Iris", unreal.LinearColor(*i.get("iris", (.10, .05, .025)), _white(i)))
    MEL.set_material_instance_scalar_parameter_value(mi, "Gain", float(i.get("gain", 2.0)))
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    return mi


def _figure(name):
    import saving
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    i = json.load(open(os.path.join(SRC, name + ".json")))
    files = [os.path.join(SRC, name + s + ".fbx") for s in ("", "_lod1", "_lod2", "_lod3")]
    asset = f"{HOME}/SM_{name}"
    mesh = unreal.load_asset(asset) if EAL.does_asset_exist(asset) else None
    slots = ["Body"] + [s for s in ("Cut", "Gear", "Shade") if s in i.get("slots", ("Body",))]
    mis = {s: shade_material() if s == "Shade" else _instance(name, s, i) for s in slots}
    new, stamp, now = kit._stamp(MARK + "fort_people_" + name, files, f";{DIST};5")
    if mesh and not new:
        return mesh
    if mesh and mesh.get_num_lods() > 1:
        sme.remove_lods(mesh)

    def settings(ms):
        bs = sme.get_lod_build_settings(ms, 0)
        for k, v in (("recompute_normals", False), ("recompute_tangents", True), ("generate_lightmap_u_vs", False), ("use_full_precision_u_vs", True), ("remove_degenerates", False), ("build_reversed_index_buffer", False)):
            bs.set_editor_property(k, v)
        sme.set_lod_build_settings(ms, 0, bs)

    def dress(ms):
        for k, sm in enumerate(ms.static_materials):
            ms.set_material(k, mis.get(next((s for s in ("Cut", "Gear", "Shade") if s in str(sm.material_slot_name)), "Body"), mis["Body"]))      # a figure that lost its hair cards keeps the empty slot
    tmp = kit._import(files[0], "/Game/Flight/Kit/TmpF")
    if not mesh:
        EAL.rename_loaded_asset(tmp, asset)
        mesh = unreal.load_asset(asset)
        settings(mesh)
    else:
        settings(tmp)
        sme.set_lod_from_static_mesh(mesh, 0, tmp, 0, True)
        settings(mesh)
        EAL.delete_loaded_asset(tmp)
    ns = mesh.get_editor_property("nanite_settings")
    if ns.enabled:
        ns.enabled = False
        mesh.set_editor_property("nanite_settings", ns)
    dress(mesh)
    for k, f in enumerate(files[1:], 1):
        low = kit._import(f, f"/Game/Flight/Kit/TmpF{k}")
        settings(low)
        dress(low)
        if sme.set_lod_from_static_mesh(mesh, k, low, 0, True) != k:
            B.log(f"fort people: LOD {k} of {name} failed")
        EAL.delete_loaded_asset(low)
    # the poses reach further than the rest pose
    mesh.set_editor_property("positive_bounds_extension", unreal.Vector(110, 60, 40))
    mesh.set_editor_property("negative_bounds_extension", unreal.Vector(90, 60, 10))
    sme.set_lod_screen_sizes(mesh, B.lod_screens(mesh, DIST))
    dress(mesh)
    sme.remove_collisions(mesh)
    sme.add_simple_collisions(mesh, unreal.ScriptingCollisionShapeType.CAPSULE)
    try:                                                       # it names the folder of the temporary import, which is gone
        mesh.set_editor_property("asset_import_data", None)
    except Exception as e:                                     # noqa: BLE001
        B.log(f"fort people: import data of {name} stays: {e}")
    if not saving.save(mesh):
        kit._done(stamp, now)
        if "Cut" not in slots and EAL.does_asset_exist(f"{HOME}/MI_{name}_Cut"):
            EAL.delete_asset(f"{HOME}/MI_{name}_Cut")
    b = mesh.get_bounding_box()
    B.log(f"fort people: {name} {[mesh.get_num_triangles(k) for k in range(mesh.get_num_lods())]} uv {mesh.get_num_uv_channels(0) if hasattr(mesh, 'get_num_uv_channels') else '?'} min {[round(v) for v in b.min.to_tuple()]} max {[round(v) for v in b.max.to_tuple()]}")
    return mesh


def meshes(only=None):
    """{name: StaticMesh}; new or changed files are imported, a clone without them uses what lies in Git"""
    res = {}
    for a in EAL.list_assets(HOME, False):
        n = a.rsplit("/", 1)[1].split(".")[0]
        if n.startswith("SM_") and (not only or n[3:] in only):
            res[n[3:]] = unreal.load_asset(a)
    for p in sorted(glob.glob(os.path.join(SRC, "*.json"))):
        n = os.path.basename(p)[:-5]
        if n not in ("fort_gear", "clips") and (not only or n in only):
            try:
                res[n] = _figure(n)
            except Exception as e:                             # noqa: BLE001
                B.log(f"fort people: {n} FAILED: {e!r}")
    B.log(f"fort people: {len(res)} figures")
    return res


def data(clip, look=0, phase=0.0, speed=None, skin=None, top=None, low=None, scale=1.0, J=None):
    """the 16 numbers of an instance. clip: name; look: equipment bits; speed: m/s for walking clips (else the clip's own rate)"""
    c = (J or info())["clips"][clip]
    rate = c["rate"] if speed is None or not c["metres"] else speed / (c["metres"] * scale)
    n = lambda v: list(v) if v else [-1.0, -1.0, -1.0]      # noqa: E731
    return n(skin) + n(top) + n(low) + [float(c["row"]), float(c["frames"]), float(phase), float(rate), float(look), -1.0, -1.0]


def group(mesh, items, label="FortPeople", folder=None, tags=(), room=None):
    """room: light (r, g, b) of a room that the engine does not light. one actor with an instanced component: items = [((x, y, z) metres, yaw, scale, data)]"""
    a = B.spawn(unreal.Actor, (0, 0, 0), label=label)
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    root = sub.k2_gather_subobject_data_for_instance(a)[0]
    h, _ = sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.InstancedStaticMeshComponent, blueprint_context=None))
    c = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(h))
    c.set_static_mesh(mesh)
    c.set_editor_property("num_custom_data_floats", NDATA)
    c.set_editor_property("affect_distance_field_lighting", False)
    for (x, y, z), yaw, s, d in items:
        i = c.add_instance(unreal.Transform(unreal.Vector(x * 100, y * 100, z * 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw), unreal.Vector(s, s, s)), True)
        for k, v in enumerate(d):
            c.set_custom_data_value(i, k, float(v), k == len(d) - 1)
    for k, v in enumerate(room or ()):
        c.set_default_custom_primitive_data_float(k, float(v))
    a.tags = [unreal.Name(t) for t in tags]
    if folder:
        a.set_folder_path(folder)
    return a


if __name__ == "__main__":
    o = os.environ.get("SSF_ONLY", "")
    meshes(set(o.split(",")) if o else None)
