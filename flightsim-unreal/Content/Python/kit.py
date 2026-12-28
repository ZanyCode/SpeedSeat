"""Materials and meshes of the village and the airfield (used by places.py, village.py and the test scenes).

  textures()   Tools/out/kit/*.png -> /Game/Flight/Kit/TA_Kit_C, TA_Kit_N (surfaces of the buildings), TA_Ground_C, TA_Ground_N
  kit_material(), glass_material()   the two materials of every model (what a face looks like is in its vertices, Tools/kitmesh.py)
  ground_material(...)               deferred decal that draws streets, yards and fields from a map (Tools/make_village.py)
  runway_material(), apron_material()
  meshes()     Tools/out/kit/mesh/*.fbx with their LODs -> /Game/Flight/Kit/Meshes
"""
import hashlib
import json
import math
import os
import time

import unreal

import build_level as B

EAL, MEL, MP = B.EAL, B.MEL, unreal.MaterialProperty
KIT = os.path.join(B.TOOLS_OUT, "kit")
HOME = "/Game/Flight/Kit"
DEST = "/Game/Flight/Kit/Meshes"
# distances in metres at which the two reduced models take over: (small things, houses)
DIST = {"small": (22.0, 70.0), "house": (55.0, 170.0), "large": (90.0, 260.0)}
SMALL = {"chicken", "scooter", "vendor", "crate_stack", "bench", "bin_barrel", "kerb", "cones", "runway_light", "fence_garden", "fence_picket", "wall_garden", "wall_5", "fence_yard", "laundry_line", "boat_dinghy", "water_tank", "tree_ring", "well"}
LARGE = {"hangar", "hotel", "church", "tower", "terminal", "distillery", "school", "warehouse", "hangar_small", "boat_yacht", "windsock"}


def _stamp(name, files, version=""):
    """True when the files are newer than the last import"""
    p = os.path.join(B.PROJ, "Saved", "import_stamps", "kit_" + name + ".txt")
    now = ";".join(str(os.path.getmtime(f)) for f in files) + version
    if os.path.exists(p) and open(p).read() == now:
        return False, p, now
    return True, p, now


def _done(p, now):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(now)


def _array(name, prefix, suffix, srgb):
    path = f"{HOME}/{name}"
    files = sorted(os.path.join(KIT, f) for f in os.listdir(KIT) if f.startswith(prefix) and f.endswith(suffix + ".png"))
    new, stamp, now = _stamp(name, files, ";2")
    if EAL.does_asset_exist(path) and not new:
        return unreal.load_asset(path)
    src = B.import_files(files, f"{HOME}/Slices", replace=True)
    for t in src:
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
        t.set_editor_property("srgb", srgb)
        EAL.save_loaded_asset(t)
    a = unreal.load_asset(path) if EAL.does_asset_exist(path) else B.AT.create_asset(name, HOME, unreal.Texture2DArray, unreal.Texture2DArrayFactory())
    a.set_editor_property("source_textures", src[:1])                # the array is only built anew when the list changes, not when the pictures in it do
    a.set_editor_property("source_textures", src)
    a.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
    a.set_editor_property("srgb", srgb)
    for k, v in (("address_x", unreal.TextureAddress.TA_WRAP), ("address_y", unreal.TextureAddress.TA_WRAP), ("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)):
        try:
            a.set_editor_property(k, v)
        except Exception as e:  # noqa: BLE001
            B.log(f"kit texture {name}: {k}: {e}")
    EAL.save_loaded_asset(a)
    _done(stamp, now)
    B.log(f"kit texture {name}: {len(src)} slices")
    return a


_T = {}


def textures():
    if not _T:
        _T.update(kc=_array("TA_Kit_C", "K", "_C", True), kn=_array("TA_Kit_N", "K", "_N", False), gc=_array("TA_Ground_C", "G", "_C", True), gn=_array("TA_Ground_N", "G", "_N", False),
                  noise=B.tex(os.path.join(B.TOOLS_OUT, "kit", "T_GroundNoise.png"), "/Game/Flight/Kit/Textures", srgb=False),
                  cracks=B.tex(os.path.join(B.TOOLS_OUT, "kit", "T_PavingCracks.png"), "/Game/Flight/Kit/Textures", srgb=False))
    return _T


def cached(name, recipe, make):
    """one material per recipe, like build_level.cached_material"""
    key = hashlib.md5(repr(recipe).encode()).hexdigest()[:10]
    full = f"/Game/Flight/Materials/Cache/{name}_{key}"
    if EAL.does_asset_exist(full):
        m = unreal.load_asset(full)
        if m:
            return m
    B._MAT_TARGET[0] = full
    try:
        m = B.new_material(full)
    finally:
        B._MAT_TARGET[0] = None
    if m is None:                                    # another editor saved the same recipe in the meantime: take its file from disk
        file = os.path.join(B.PROJ, "Content", *full.split("/")[2:]) + ".uasset"
        for _ in range(20):
            if os.path.exists(file):
                unreal.AssetRegistryHelpers.get_asset_registry().scan_files_synchronous([file.replace(os.sep, "/")], True)
                m = unreal.load_asset(full)
                if m:
                    B.log(f"kit: {name} was made by another editor, loaded")
                    return m
            time.sleep(1.0)
        raise RuntimeError(f"kit: {full} can be neither created nor loaded")
    make(m)
    B.finish(m)
    return m


def _sample(m, t, uv, y, srgb):
    e = B.expr(m, unreal.MaterialExpressionTextureSample, -700, y)
    e.set_editor_property("texture", t)
    e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR if srgb else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    e.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    a, o = uv if isinstance(uv, tuple) else (uv, "")
    if not MEL.connect_material_expressions(a, o, e, "UVs"):
        B.log("kit: uv not connected")
    return e


def _uv(m, i, y=0):
    e = B.expr(m, unreal.MaterialExpressionTextureCoordinate, -1500, y)
    e.set_editor_property("coordinate_index", i)
    return e


def _custom3(m, i, y):
    e = B.expr(m, unreal.MaterialExpressionPerInstanceCustomData3Vector, -1500, y)
    e.set_editor_property("data_index", i)
    e.set_editor_property("const_default_value", unreal.LinearColor(-1, -1, -1, 1))
    return e


KIT_COL = """
float s = round(1.0 - U1.y), below = 1.0 - U2.y;                                    // the import turns V upside down
float3 inst = s < 1.5 ? D0 : (s < 2.5 ? D1 : D2);
float3 paint = (s > 0.5 && inst.x >= 0.0) ? inst : VC.rgb * VC.rgb;
float weather = U2.x < 49.0 ? 1.0 : 0.0;
float over = s > 0.5 ? smoothstep(0.12, 0.44, frac(PR * 9.13 + s * 0.31) * 0.42 + Na.r * 0.62) : 0.0;      // flakes painted over, rims included: not the same ones everywhere
float3 c = lerp(C.rgb, float3(0.80, 0.80, 0.80), over * smoothstep(0.0, 0.25, 1.0 - C.a)) * lerp(float3(1, 1, 1), paint, max(C.a, over));
float n = Na.r, st = Nb.r;
c *= 1.0 + (n - 0.5) * 0.22 * weather;                                              // faded and freshly painted parts
if (U1.x < 0.5) c = lerp(c, c * float3(0.62, 0.55, 0.44), weather * 0.34 * smoothstep(0.25, 0.95, n * 0.55 + st * 0.45));      // hands, rain and dust on painted timber
float2 fo = 0;
if (abs(U1.x - 12.0) < 0.5 && s > 1.5 && inst.x >= 0.0) {                           // clothes and washing: printed patterns and folds, by instance
  float2 q = U0 * 0.30;                                                             // metres on the cloth
  float r = frac(PR * 17.31 + s * 0.377), r2 = frac(r * 23.7), k = floor(r * 8.0);
  float3 other = r2 < 0.45 ? float3(0.60, 0.58, 0.52) : (r2 < 0.65 ? float3(0.03, 0.05, 0.12) : (r2 < 0.85 ? float3(0.58, 0.38, 0.06) : float3(0.40, 0.05, 0.05)));
  if (dot(abs(other - inst), 1.0) < 0.25) other = inst * 0.35;
  float w = max(fwidth(q.x), fwidth(q.y)), a = 0.0, p = 0.05;
  if (k == 2.0) { p = 0.045; a = smoothstep(-w, w, abs(frac(q.y / p) - 0.5) * p - 0.15 * p); }
  else if (k == 3.0) { p = 0.06; float2 g = smoothstep(-w, w, (abs(frac(q / p) - 0.5) - 0.25) * p); a = (g.x + g.y) * 0.5; }
  else if (k == 4.0) { p = 0.055; float2 g = frac(q / p + float2(0.5 * fmod(abs(floor(q.y / p)), 2.0), 0)) - 0.5; a = smoothstep(w, -w, length(g) * p - 0.014); }
  else if (k >= 5.0 && k < 7.0) { p = k > 5.5 ? 0.15 : 0.075; float2 id = floor(q / p), g = frac(q / p) - 0.5; float h = frac(sin(dot(id, float2(12.99, 78.23))) * 43758.5);
    g += (float2(h, frac(h * 7.7)) - 0.5) * 0.36; float an = atan2(g.y, g.x) + h * 6.28; a = smoothstep(w, -w, (length(g) - 0.17 - 0.11 * cos(an * 5.0)) * p);
    a *= 1.0 - 0.7 * smoothstep(w, -w, (length(g) - 0.07) * p); }
  a = lerp(a, 0.4 * step(1.5, k) * step(k, 6.5), saturate(w / p * 3.0 - 0.5));
  c = lerp(c, C.rgb * other, a);
  float f1 = q.x * 42.0 + 2.4 * sin(q.y * 9.0 + PR * 40.0) + 1.5 * sin(q.y * 23.0 + q.x * 11.0), fa = saturate(1.6 - fwidth(f1) * 0.7) * smoothstep(0.2, 0.7, 0.5 + 0.5 * sin(q.y * 7.0 + q.x * 13.0 + PR * 9.0));
  c *= 1.0 - 0.22 * fa * (0.5 - 0.5 * sin(f1));
  fo = float2(cos(f1), 0.25 * cos(f1)) * 0.30 * fa;
}
if (U1.x > 2.5 && U1.x < 4.5) {                                                      // corrugated and box profile sheets
  float2 q = U1.x > 3.5 ? float2(U0.x * 2.0, 0.0) : float2(U0.x * 2.0, U0.y);          // every sheet has its own age
  float2 id = floor(q); float h = frac(sin(dot(id, float2(12.99, 78.23)) + PR * 37.0) * 43758.5);
  c *= 0.84 + 0.30 * h; c = lerp(c, dot(c, 0.333).xxx * float3(1.06, 1.0, 0.92), 0.30 * frac(h * 7.3));
  if (U1.x > 3.5) {
    c *= lerp(0.80, 1.05, N.a);                                                        // the hollows of the profile stay darker from afar as well
    float x = U0.x * 2.0 / 0.33, col = floor(x), row = floor(U2.x / 1.45), down_ = 1.0 - frac(U2.x / 1.45);      // screws every 33 cm in rows
    float r1 = frac(sin(dot(float2(col, row), float2(39.3, 11.1)) + PR * 11.0) * 43758.5), len = 0.12 + 0.75 * frac(r1 * 17.0);
    float run = step(0.52, r1) * exp(-pow((frac(x) - 0.5) / (0.06 + 0.05 * down_), 2.0)) * saturate(1.0 - down_ / len);
    run = max(run, 0.75 * smoothstep(0.55, 1.05, n * 0.30 + st * 0.35 + 0.50 * saturate(1.0 - (U2.x - 0.8) / 0.9)));      // and from below, above the masonry
    c = lerp(c, float3(0.165, 0.070, 0.030) * (0.7 + 0.6 * C.g), run * 0.72 * weather);
    fo += (float2(n, st) - 0.5) * 0.45;                                                // dents
  }
}
float drip = smoothstep(0.60, 0.90, st) * smoothstep(1.8, 0.1, below) * smoothstep(0.35, 0.65, n) * weather;     // dark streaks below the eaves
c *= 1.0 - (U1.x > 2.5 && U1.x < 4.5 ? 0.28 : 0.60) * drip;
float touch = weather * smoothstep(0.55, 0.85, U2.x) * smoothstep(1.75, 1.15, U2.x) * smoothstep(0.25, 0.95, n);      // hands, shoulders, bicycles
c = lerp(c, c * float3(0.70, 0.64, 0.56), touch * 0.45);
float splash = weather * saturate(1.0 - U2.x / (0.55 + 0.35 * n)); splash *= splash;                 // earth thrown up by the rain
c = lerp(c, float3(0.150, 0.105, 0.065) * (0.7 + 0.6 * C.g), splash * 0.85);
float mould = weather * smoothstep(0.45, 1.05, n * 0.55 + st * 0.35 + 0.35 * saturate(1.0 - U2.x / 0.7)) * (abs(U1.x - 7.0) < 0.5 || abs(U1.x - 2.0) < 0.5 || abs(U1.x - 10.0) < 0.5 ? 1.0 : 0.25);
c = lerp(c, c * float3(0.42, 0.46, 0.36), mould * 0.55);                            // green-black growth on masonry near the ground
float mas = abs(U1.x - 7.0) < 0.5 || abs(U1.x - 2.0) < 0.5 || abs(U1.x - 10.0) < 0.5 ? weather : 0.0, tide = 0.30 + 0.55 * n + 0.22 * st;      // damp rises in masonry and leaves a pale rim of salt
c = lerp(c, c * float3(0.56, 0.54, 0.47), mas * smoothstep(tide, tide - 0.14, U2.x) * 0.72);
c = lerp(c, dot(c, 0.333).xxx + 0.10, mas * 0.38 * smoothstep(0.07, 0.0, abs(U2.x - tide - 0.02)) * smoothstep(0.35, 0.65, st));
c *= lerp(0.66, 1.0, saturate(below / 0.55));
c *= lerp(0.55, 1.0, VC.a);
R = saturate(N.b + splash * 0.2);
A = VC.a * lerp(0.6, 1.0, N.a);
float2 t = (N.rg * 2.0 - 1.0) * (U1.x > 3.5 && U1.x < 4.5 ? 1.7 : ((U1.x > 0.5 && U1.x < 2.5) || (U1.x > 5.5 && U1.x < 11.0) ? 1.65 : 1.0)) + fo;      // plaster, boards and stone in relief
Nrm = float3(t, sqrt(saturate(1.0 - dot(t, t))));
return c;
"""


BOUNCE = """
float3 n = normalize(N);
float side = saturate(0.42 - 0.58 * n.z) * lerp(1.0, 0.45, saturate(dot(n, S.xyz) * 3.0));      // undersides most, the side in the sun hardly needs it
return B * Ao * float3(0.360, 0.285, 0.195) * T.rgb * side * saturate(S.z * 1.15) * (1.0 - Night) * 3.18 * G;"""


def _fine(m, high=1.0, low=0.0, x=-1000, y=1900):
    """high on Mittel and better, low on Niedrig: a constant in each compiled shader, so an if with it costs nothing"""
    g = B.expr(m, unreal.MaterialExpressionQualitySwitch, x, y)
    MEL.connect_material_expressions(B.const(m, high, x - 200, y), "", g, "Default")
    MEL.connect_material_expressions(B.const(m, low, x - 200, y + 80), "", g, "Low")
    return g


def shade_bounce(m, base, ao=None, high=0.62, low=0.16, x=-600, y=1500):
    """Light that sunlit sand throws back into the shade: connect the result to the emissive colour. Without it porches, walls and faces in
    the shade are nearly black on Hoch, where the sky light is shadowed; Niedrig has an unshadowed sky and gets only a little of it.
    base, ao = (expression, output). Follows the sun, 0 at night, no texture, about 12 instructions."""
    def vec(name, dy):
        e = B.expr(m, unreal.MaterialExpressionCollectionParameter, x - 400, y + dy)
        e.set_editor_property("collection", B.flight_mpc())
        e.set_editor_property("parameter_name", name)
        return e
    return B.custom_node(m, BOUNCE, {"B": base, "Ao": ao or (B.const(m, 1.0), ""), "N": (B.expr(m, unreal.MaterialExpressionPixelNormalWS, x - 400, y), ""), "S": (vec("SunDir", 100), ""),
                                     "T": (vec("SunTint", 200), ""), "Night": (B.night_param(m, x - 400, y + 300), ""), "G": (_fine(m, high, low, x - 400, y + 400), "")}, {}, x)


def kit_material():
    T = textures()

    def make(m):
        u0, u1, u2 = _uv(m, 0), _uv(m, 1, 100), _uv(m, 2, 200)
        wp = B.expr(m, unreal.MaterialExpressionWorldPosition, -1500, 300)
        uvs = B.hlsl(m, "return float3(U0, round(U1.x));", {"U0": u0, "U1": u1}, x=-1100)
        na = B.hlsl(m, "float3 p = LWCToFloat(P) * 0.01; return float2(p.x + p.y * 0.83, p.z * 1.4 + p.y * 0.3) / 7.0;", {"P": wp}, "FLOAT2", -1100, 300)
        nb = B.hlsl(m, "float3 p = LWCToFloat(P) * 0.01; return float2((p.x + p.y) / 4.2, p.z / 23.0 + (p.x - p.y) * 0.02);", {"P": wp}, "FLOAT2", -1100, 400)
        vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1500, 500)
        va = B.expr(m, unreal.MaterialExpressionAppendVector, -1300, 500)
        MEL.connect_material_expressions(vc, "", va, "A")
        MEL.connect_material_expressions(vc, "A", va, "B")
        c4 = lambda e, y: _join(m, e, y)      # noqa: E731
        c = B.custom_node(m, KIT_COL, {"C": (c4(_sample(m, T["kc"], uvs, 0, True), 0), ""), "N": (c4(_sample(m, T["kn"], uvs, 200, False), 200), ""), "Na": (_sample(m, T["noise"], na, 400, False), "R"),
                                       "Nb": (_sample(m, T["noise"], nb, 500, False), "R"), "VC": (va, ""), "U0": (u0, ""), "PR": (B.expr(m, unreal.MaterialExpressionPerInstanceRandom, -1500, 1000), ""), "U1": (u1, ""), "U2": (u2, ""), "D0": (_custom3(m, 0, 700), ""),
                                       "D1": (_custom3(m, 3, 800), ""), "D2": (_custom3(m, 6, 900), "")}, {"R": "FLOAT1", "A": "FLOAT1", "Nrm": "FLOAT3"})
        B.out(m, c, MP.MP_BASE_COLOR, "return")
        B.out(m, c, MP.MP_ROUGHNESS, "R")
        B.out(m, c, MP.MP_AMBIENT_OCCLUSION, "A")
        B.out(m, c, MP.MP_NORMAL, "Nrm")
        B.out(m, B.const(m, 0.4), MP.MP_SPECULAR)
        B.out(m, shade_bounce(m, (c, "return"), (c, "A")), MP.MP_EMISSIVE_COLOR)
    return cached("M_Kit", (KIT_COL, BOUNCE, 5), make)


def _join(m, e, y):
    """RGB and A of a texture as one float4"""
    a = B.expr(m, unreal.MaterialExpressionAppendVector, -550, y)
    MEL.connect_material_expressions(e, "RGB", a, "A")
    MEL.connect_material_expressions(e, "A", a, "B")
    return a


GLASS = """
float h = 1.0 - P.y;                                                                // height in the pane
if (U1.x > 2.5) { E = 0; return lerp(float3(0.014, 0.017, 0.018), float3(0.10, 0.135, 0.16), saturate(h * h * 0.9 + 0.25 * P.x * (1.0 - P.x))); }      // panes of a car: the sky in them
float r = frac(U1.x * 7.13 + PR * 5.7), shop = U1.x > 1.5 && U1.x < 2.1 ? 1.0 : 0.0; bool plain = U1.x > 2.1;      // plain: hall, tower, office - no curtains, no goods
float q = frac(r * 13.7);
float w = 0.16 + 0.22 * frac(r * 29.3);                                             // curtains drawn to the sides
float side = min(P.x, 1.0 - P.x);
float cur = (1.0 - shop) * step(0.15, r) * smoothstep(w + 0.01, w - 0.01, side + 0.02 * sin(h * 5.0));
cur = plain ? 0.0 : max(cur, (1.0 - shop) * step(0.80, r));                                        // a few closed
float fold = 0.72 + 0.28 * sin(P.x * 75.0 + r * 20.0);
float3 cloth = lerp(float3(0.42, 0.38, 0.30), lerp(float3(0.30, 0.12, 0.09), float3(0.12, 0.22, 0.26), step(0.5, q)), step(0.45, q));
float3 wallc = r < 0.33 ? float3(0.60, 0.50, 0.32) : (r < 0.66 ? float3(0.34, 0.50, 0.48) : float3(0.62, 0.42, 0.34));
// the room behind the pane: a ray through floor, ceiling, walls, with a piece of furniture on the way
float2 sz = shop > 0.5 ? float2(2.6, 1.9) : float2(1.0, 1.3);
float3 ro = float3(P.x * sz.x, h * sz.y, 0.0), rd = float3(-dot(V.xy, float2(N.y, -N.x)), -V.z, max(dot(N, V), 0.06));
float2 rx = float2(-0.5 - 1.1 * r, sz.x + 0.4 + 1.3 * q); float fl = lerp(-1.0, -0.6, shop), ce = sz.y + 0.5, dp = 2.3 + 1.2 * frac(r * 91.7);
float3 wall_ = float3((rd.x > 0.0 ? rx.y : rx.x) - ro.x, (rd.y > 0.0 ? ce : fl) - ro.y, dp) / (rd + 1.3e-5);
float th = min(wall_.x, min(wall_.y, wall_.z));
float tf = (dp - lerp(0.75, 1.1, shop)) / rd.z;                                      // front of a counter, a sofa, a table
float3 pf = ro + rd * tf; float fu = pf.y - fl, fw_ = pf.x - lerp(rx.x, rx.y, 0.25 + 0.4 * q);
bool furn = !plain && tf < th && fu < lerp(0.75 + 0.3 * step(0.5, frac(r * 17.0)), 0.95, shop) && abs(fw_) < lerp(0.75, 1.5, shop);
float3 ph = furn ? pf : ro + rd * th; float up_ = ph.y - fl;
float3 room = wallc;
if (furn) room = shop > 0.5 ? lerp(float3(0.10, 0.27, 0.25), float3(0.34, 0.22, 0.12), step(0.88, fu)) * (0.8 + 0.2 * step(0.06, frac(fw_ * 5.0))) : lerp(float3(0.30, 0.15, 0.09), float3(0.16, 0.24, 0.28), step(0.5, q)) * (0.65 + 0.5 * step(0.42, fu));
else if (th == wall_.y) room = rd.y > 0.0 ? float3(0.58, 0.55, 0.48) : float3(0.27, 0.17, 0.10) * (0.8 + 0.3 * step(0.08, frac(ph.x * 6.0)));
else {
  float2 wp = th == wall_.z ? float2(ph.x - rx.x, up_) : float2(ph.z + 0.3, up_);
  if (shop > 0.5) {                                                                  // shelves with tins and packets
    float row = floor(wp.y / 0.42), it = floor(wp.x / 0.13 + frac(row * 0.37)); float2 g = frac(float2(it, row) * float2(0.61803, 0.7548) + frac(it * 0.0713 + row * 0.31) * 7.0 + r);
    float ih = 0.16 + 0.17 * frac(g.x * 3.7 + g.y), iy = wp.y - row * 0.42;
    float3 ic = g.x < 0.25 ? float3(0.55, 0.08, 0.05) : (g.x < 0.45 ? float3(0.62, 0.45, 0.08) : (g.x < 0.62 ? float3(0.09, 0.28, 0.13) : (g.x < 0.8 ? float3(0.08, 0.20, 0.42) : float3(0.62, 0.58, 0.48))));
    room = wp.y > 2.15 ? wallc : lerp(float3(0.10, 0.075, 0.05), lerp(ic, float3(0.66, 0.63, 0.56), step(abs(iy - ih * 0.55), 0.035)), step(iy, ih) * step(0.10, frac(wp.x / 0.13 + frac(row * 0.37))) * step(0.12, g.y));
    room = iy > 0.385 && wp.y < 2.15 ? float3(0.36, 0.25, 0.15) : room;
  } else if (!plain) {
    room = wp.y < 0.85 ? wallc * float3(0.62, 0.70, 0.72) : wallc;
    float2 pi_ = abs(wp - float2(0.95 + q, 1.55)) - float2(0.24, 0.18);               // a picture in its frame
    room = max(pi_.x, pi_.y) < 0.0 ? (max(pi_.x, pi_.y) > -0.03 ? float3(0.20, 0.12, 0.06) : lerp(float3(0.12, 0.30, 0.36), float3(0.55, 0.45, 0.28), step(wp.y, 1.50))) : room;
    float2 do_ = float2(abs(wp.x - 2.15 - 0.4 * q), wp.y);                            // a door, half of them open onto a dim passage
    room = do_.x < 0.50 && do_.y < 2.08 ? (do_.x > 0.42 || do_.y > 2.0 ? float3(0.56, 0.52, 0.42) : (frac(r * 53.0) < 0.5 ? float3(0.10, 0.075, 0.05) : float3(0.24, 0.15, 0.08) * (0.8 + 0.3 * step(0.05, abs(do_.y - 1.0))))) : room;
  }
}
room *= lerp(1.0, 0.42, saturate(ph.z / 3.6)) * (0.62 + 0.38 * smoothstep(0.0, 0.35, min(up_, min(ph.x - rx.x, rx.y - ph.x))));      // light comes from the window, corners are dim
float lit = shop > 0.5 ? step(0.25, frac(PR * 3.3)) : step(0.16, frac(r * 3.1));
float3 warm = q < 0.62 ? float3(30.0, 16.0, 5.5) : (q < 0.88 ? float3(20.0, 8.0, 1.8) : float3(13.0, 12.0, 8.5));      // bulbs, dim lamps, a few neon tubes
float shut_ = max(cur, 0.0);
E = Lamps * lit * warm * (0.40 + 1.05 * frac(r * 51.7) * frac(r * 51.7)) * lerp(0.55 + 0.45 * h, 1.0, shop) * lerp(0.25 + 1.9 * room, 0.35 * fold * (0.6 + 1.2 * cloth), shut_) * lerp(1.0, 0.6, shop);
float fres = 0.10 + 0.84 * pow(1.0 - saturate(dot(N, V)), 3.0);
E += (1.0 - saturate(Lamps)) * room * 0.34 * (1.0 - shut_) * (1.0 - fres);          // by day: what falls in through the windows
float3 c = lerp(room * 0.10, cloth * fold * 0.75, cur);
float cl = 0.5 + 0.5 * sin(P.x * 3.1 + h * 5.3 + r * 40.0 + 1.3 * sin(h * 7.0 + r * 9.0));      // sky and clouds in the glass, more towards the top
float3 rv = reflect(-V, N);                                                          // what stands across the street: ground, a line of trees and roofs, sky
float tl = 0.16 + 0.10 * sin(rv.x * 7.0 + rv.y * 9.0 + r * 3.0) + 0.05 * sin(rv.x * 23.0 - rv.y * 17.0);
float3 mir = lerp(float3(0.42, 0.47, 0.52), float3(0.13, 0.23, 0.38), saturate(rv.z * 1.7));
mir = lerp(float3(0.030, 0.042, 0.022), mir, smoothstep(tl - 0.02, tl + 0.02, rv.z));
mir = lerp(float3(0.20, 0.165, 0.12), mir, smoothstep(-0.03, 0.01, rv.z));
c = lerp(c, mir, fres);
return c + 0.5 * lerp(float3(0.050, 0.072, 0.100), float3(0.135, 0.145, 0.155), smoothstep(0.35, 0.75, cl)) * (0.24 + 0.72 * h) * smoothstep(0.15, 0.55, h + 0.35 * P.x);
"""


def glass_material():
    def make(m):
        pr = B.expr(m, unreal.MaterialExpressionPerInstanceRandom, -1200, 300)
        c = B.custom_node(m, GLASS, {"P": (_uv(m, 0), ""), "U1": (_uv(m, 1, 100), ""), "PR": (pr, ""), "Lamps": (B.night_param(m, -1200, 400, "Lamps"), ""),
                                      "N": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, -1200, 500), ""), "V": (B.expr(m, unreal.MaterialExpressionCameraVectorWS, -1200, 600), "")}, {"E": "FLOAT3"})
        B.out(m, c, MP.MP_BASE_COLOR, "return")
        B.out(m, c, MP.MP_EMISSIVE_COLOR, "E")
        B.out(m, B.const(m, 0.09), MP.MP_ROUGHNESS)
    return cached("M_KitGlass", (GLASS, 4), make)


def street_glow(k, col, strength, near=6.0, grow=0.0019):
    """glow of a street lamp while the lamps are on: small, about 1.5 pixels at least"""
    def make(m):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        wp, cam = B.expr(m, unreal.MaterialExpressionWorldPosition, -1000, 400), B.expr(m, unreal.MaterialExpressionCameraPositionWS, -1000, 300)
        nrm = B.expr(m, unreal.MaterialExpressionVertexNormalWS, -1000, 500)
        g = B.hlsl(m, """float f = saturate(dot(normalize(N), normalize(LWCToFloat(C) - LWCToFloat(P))));
return pow(f, 20.0) + pow(f, 3.0) * 0.03;""", {"N": nrm, "C": cam, "P": wp}, "FLOAT1", x=-600, y=0)
        em = B.op(m, unreal.MaterialExpressionMultiply, B.const(m, tuple(c * strength for c in col), -600, -100), B.night_param(m, -600, 120, "Lamps"), -400, 50)
        B.out(m, B.op(m, unreal.MaterialExpressionMultiply, em, g, -200, 0), MP.MP_EMISSIVE_COLOR)
        push = B.hlsl(m, f"return N * ({near} + {grow} * length(LWCToFloat(C) - LWCToFloat(P)));", {"N": nrm, "C": cam, "P": wp}, x=-600, y=400)
        B.out(m, push, MP.MP_WORLD_POSITION_OFFSET)
    return cached(f"M_StreetGlow{k}", (k, col, strength, 1) if (near, grow) == (6.0, 0.0019) else (k, col, strength, near, grow, 1), make)


# ------------------------------------------------------------------ ground ---
# what lies where: Map = distance to sand street, to asphalt, trodden earth, tilled soil (make_village.py)
G_WEIGHT = """
float n = Na.r, f = Nb.r;
float dS = Map.r * 8.0, dA = Map.g * 8.0;
float g0 = (Ht - 0.5) * 1.1;                                                        // stones and lumps of the surface decide the edge: grains, not contour lines
float e = (n - 0.5) * 1.1 + (f - 0.5) * 0.9 + g0;
float sand = smoothstep(3.25, 1.75, dS + e);
float asph = smoothstep(2.78, 2.46, dA + (f - 0.5) * 0.62 + (n - 0.5) * 0.40 + g0 * 0.42);
float hole = smoothstep(0.86, 0.90, n * 0.6 + f * 0.42 + g0 * 0.10) * smoothstep(1.7, 2.3, dA + (n - 0.5) * 0.4);         // holes in the asphalt, more at the sides
asph *= 1.0 - hole;
float verge = smoothstep(4.7, 2.7, dA + e);
float earth = smoothstep(0.18, 0.86, Map.b + (n - 0.5) * 0.34 + (f - 0.5) * 0.12 + g0 * 0.10) * 0.92;
float field = smoothstep(0.36, 0.66, Map.a + (f - 0.5) * 0.30 + (n - 0.5) * 0.34 * step(0.33, Map.a));
float dirt = saturate(Map.a / 0.32) * (1.0 - smoothstep(0.36, 0.44, Map.a));          // what gathers at walls, fences and hedges
float base = max(sand, verge);
float3 p = LWCToFloat(P);
float zz = p.z * 0.01 + (n - 0.5) * 0.10;                                           // what the sea leaves on the beach: a fresh line and an older one above it
float wr = SandSlice < 0.5 && base < 0.1 && field < 0.1 ? max(smoothstep(0.050, 0.012, abs(zz - 0.98 - 0.10 * sin(p.x * 0.0011 + p.y * 0.0017))), 0.6 * smoothstep(0.035, 0.010, abs(zz - 1.40 - 0.12 * sin(p.x * 0.0007 - p.y * 0.0013)))) * smoothstep(0.35, 0.65, 0.5 + 0.28 * sin(p.x * 0.0031 + p.y * 0.0023) + 0.22 * sin(p.y * 0.0079 - p.x * 0.0047) + (f - 0.5) * 0.5) * 0.75 : 0.0;
W = float4(base, asph, max(earth, wr), field);
// steep = no ground. Beside a figure or a post the neighbouring pixels lie on it and not on the ground: that looked like a wall, the decal had a hole
// there, and a bright line ran round everything. Neighbours further away than the ground can explain count as flat.
float3 px = ddx(p), py = ddy(p), g = normalize(cross(px, py)), ve = Parameters.WorldPosition_CamRelative - ResolvedView.TranslatedWorldCameraOrigin;
float one = length(ve) * 2.0 * ResolvedView.ViewSizeAndInvSize.z / ResolvedView.ViewToClip[0][0];
if (length(px) > 2.0 * one || length(py) * max(abs(ve.z) / length(ve), 0.05) > 1.5 * one) g.z = 1.0;
O = saturate(max(max(asph, dirt * smoothstep(0.20, 0.75, dirt * 0.6 + n * 0.5 + (f - 0.5) * 0.12)), max(field, max(base + earth, wr) * 1.7))) * smoothstep(0.50, 0.75, abs(g.z));
float pl = length(p.xy * 0.01 - Plaza.xy) + e * 0.9 < Plaza.z ? 1.0 : 0.0;
if (pl > 0.5) SandSlice = 5.0;
float slice = asph > 0.5 ? 1.0 : (base > 0.5 ? SandSlice : (earth > field ? 2.0 : 3.0));
return float3(p.xy / (slice == 1.0 ? 135.0 : 240.0), slice);
"""
CRACK = """
struct FCr
{
    float aw;
    float Tri(float x) { return abs(frac(x) - 0.5) * 4.0 - 1.0; }
    float Way(float t, float j) { float3 s = sin(float3(t * 0.31 + j, t * 0.97 + j * 3.1, 0) * 6.283), o = sin(float3(j, j * 3.1, 0) * 6.283); return s.x - o.x + 0.40 * (s.y - o.y) + 0.10 * (Tri(t * 3.3 + j * 7.7) - Tri(j * 7.7)); }
    // one crack: starts at o, runs in direction g, thinner towards its end; j = which way it wanders, a line of short straight pieces
    float Seg(float2 p, float2 o, float g, float len, float w, float j)
    {
        float2 d = float2(cos(g), sin(g)), q = p - o;
        float t = dot(q, d), s = dot(q, float2(-d.y, d.x)) - 0.16 * Way(t, j);
        float ww = w * saturate(1.25 - t / len);
        return smoothstep(ww + aw, ww * 0.3, abs(s)) * saturate(ww * 2.5 / aw) * step(0.0, t) * smoothstep(len, len * 0.8, t);
    }
    // a main crack with two branches
    float Tree(float2 p, float2 o, float g, float len, float w, float j, float h)
    {
        float2 d = float2(cos(g), sin(g));
        float r = Seg(p, o, g, len, w, j);
        r = max(r, Seg(p, o + d * len * 0.30 + float2(-d.y, d.x) * 0.16 * Way(len * 0.30, j), g + 0.55 + 0.5 * h, len * 0.45, w * 0.7, j + 0.31));
        return max(r, Seg(p, o + d * len * 0.55 + float2(-d.y, d.x) * 0.16 * Way(len * 0.55, j), g - 0.50 - 0.6 * h, len * 0.35, w * 0.6, j + 0.67));
    }
};
FCr Cr;
"""

G_COLOR = CRACK + """
float3 c = Cf.rgb;
float3 p = LWCToFloat(P) * 0.01;
float dS = Map.r * 8.0, dA = Map.g * 8.0;
float v = dot(p.xy, FDir) / 1.05;                                                   // furrows, one direction for all fields
float far = saturate(1.35 - fwidth(v) * 4.5);                                        // too fine to draw from far away
v += (Na.r - 0.5) * 0.35;
float hoed = smoothstep(0.62, 0.92, Map.a) * smoothstep(0.26, 0.58, Na.r * 0.7 + Nb.r * 0.3);      // plots lying fallow and the rims have hardly any furrows left
far *= hoed;
float rid = 0.5 + 0.5 * cos(6.28318 * v) * far;
c *= lerp(0.50, 1.25, rid);
float bed = floor(v / 7.0), bh = frac(sin(bed * 12.99) * 43758.5);                    // strips of seven furrows, worked on different days: still readable from the air
c *= lerp(0.80, 1.20, bh) * (1.0 - 0.35 * smoothstep(0.07, 0.02, abs(frac(v / 7.0) - 0.5)) * saturate(1.5 - fwidth(v) * 0.5));
float margin = smoothstep(0.92, 0.62, Map.a + (Nb.r - 0.5) * 0.35);
float gro = frac(p.x / 61.0 + 0.35 * sin(p.y / 47.0)) ;                              // dry and moist patches, weeds and seedlings
c *= float3(1.12, 1.06, 0.92) * lerp(0.78, 1.30, saturate(Na.r * 1.5 - 0.25)) * lerp(0.92, 1.10, smoothstep(0.0, 0.5, abs(gro - 0.5)));
c = lerp(c, float3(0.115, 0.150, 0.040) * (0.7 + 0.6 * Nb.r), saturate(smoothstep(0.50, 0.72, Nb.r * 0.65 + Na.r * 0.45) * lerp(0.35, 0.60, rid) + margin * 0.62 + 0.45 * step(0.72, bh) * smoothstep(0.35, 0.6, Nb.r)));
c = lerp(Ce.rgb * (0.86 + 0.28 * Na.r) * lerp(0.62, 1.22, Ht), c, saturate(W.w * 1.2 / max(W.w + W.z, 0.001) - 0.1) * step(0.02, W.w));      // furrows and weeds only on the fields
float3 s = Cs.rgb * (0.86 + 0.28 * Na.r);
s *= lerp(0.52, 1.28, smoothstep(0.12, 0.88, Ht));                                                // grains and small stones stand out
s = lerp(s, float3(0.105, 0.085, 0.055), 0.45 * smoothstep(0.72, 0.80, Nk.r) * smoothstep(0.45, 0.7, Nb.r));        // bits of leaves and dry grass
float pw = fwidth(p.x) + fwidth(p.y), foot = 0.0;
float stony = smoothstep(0.30, 0.75, Na.r * 0.80 + Nb.r * 0.20) * 0.75 + 0.15;                // gravel comes through where wheels, feet and rain carry the sand away
float stone = smoothstep(0.35, 0.80, Cg.a) * stony * 0.75;
s = lerp(s, Cg.rgb * (0.80 + 0.35 * Nb.r), stone * 0.80);
[branch] if (Q > 0.5 && pw < 0.04) {      // footprints; Q = 0 on Niedrig, where this part is not even compiled
float2 fc = p.xy / 0.62, fi = floor(fc);                                             // footprints
float4 fh = frac(sin(float4(dot(fi, float2(127.1, 311.7)), dot(fi, float2(269.5, 183.3)), dot(fi, float2(419.2, 371.9)), dot(fi, float2(77.7, 157.3)))) * 43758.547);
float2 fd; sincos(fh.x * 6.283, fd.y, fd.x);
float2 fq = (frac(fc) - 0.35 - 0.3 * fh.yz) * 0.62; fq = float2(dot(fq, fd), dot(fq, float2(-fd.y, fd.x)));
float fe = length(fq / float2(0.125, 0.043 - 0.012 * cos(fq.x * 24.0 + 0.8))), ffar = saturate(1.6 - pw * 40.0);
foot = 0.7 * step(0.68, fh.w) * ffar * (smoothstep(1.0, 0.75, fe) - 0.55 * smoothstep(1.35, 1.1, fe) * smoothstep(0.85, 1.0, fe)) * smoothstep(0.62, 0.40, stony);
}
s *= 1.0 - 0.17 * foot;
float2 pq = p.xy - Plaza.xy;                                                        // the plaza: old stone slabs in rings, sand in the joints and at the rim
float pr = length(pq), pj = pr + ((Na.r - 0.5) * 1.7 + (Nb.r - 0.5) * 0.9) * 0.9;
if (pj < Plaza.z) {
  float ring = floor(pr / 1.1), nn = max(3.0, floor(6.28318 * (ring + 0.5) / 1.3));
  float an = (atan2(pq.y, pq.x) / 6.28318 + 0.5) * nn + frac(ring * 0.37);
  float2 jt = float2(0.5 - abs(frac(pr / 1.1) - 0.5), (0.5 - abs(frac(an) - 0.5)) * 1.15);
  float id = frac(sin(dot(float2(ring, floor(an)), float2(12.99, 78.23))) * 43758.5), aw = max(fwidth(pr), 0.008);
  s = Cs.rgb * float3(0.98, 0.90, 0.78) * (0.66 + 0.40 * id) * (0.80 + 0.40 * Na.r);
  float jo = smoothstep(0.030 + aw, 0.012, min(jt.x, jt.y)) * saturate(0.06 / aw);
  s = lerp(s, Ce.rgb * 0.75, jo * 0.8);
  s = lerp(s, float3(0.36, 0.29, 0.205) * 0.9, smoothstep(0.42, 0.95, Nb.r * 0.6 + Na.r * 0.45 + (Ht - 0.5) * 0.5 + smoothstep(Plaza.z - 5.0, Plaza.z, pj) * 0.35 - 0.10) * 0.62);
}
float rut = smoothstep(0.50, 0.10, abs(dS - 0.82 + (Na.r - 0.5) * 0.55 + (Nb.r - 0.5) * 0.18)) * step(0.02, dS) * step(0.0, Plaza.z);          // wheel tracks (streets only, not round the gravel of the airfield): packed, darker
s *= 1.0 - 0.56 * rut * lerp(0.55, 1.0, smoothstep(0.30, 0.6, Na.r + 0.15));
float2 rn = 0;
if (Q > 0.5 && dS < 2.4 && dS > 0.02 && Plaza.z > 0.0) {                               // the ruts are pressed in, their rims pushed up: slope across the street
  float2 px_ = ddx(p.xy), py_ = ddy(p.xy); float dt_ = px_.x * py_.y - px_.y * py_.x, sx_ = ddx(dS), sy_ = ddy(dS);
  float2 gd = float2(py_.y * sx_ - px_.y * sy_, px_.x * sy_ - py_.x * sx_) / (abs(dt_) < 1e-9 ? 1e-9 : dt_);
  gd /= max(length(gd), 0.3);
  float rx = (dS - 0.82 + (Na.r - 0.5) * 0.55 + (Nb.r - 0.5) * 0.18) / 0.20;
  rn = gd * (-1.15 * rx * exp(-rx * rx) + 0.22 * sin(rx * 2.2) * exp(-0.35 * rx * rx)) * smoothstep(0.12, 0.45, Na.r + 0.15);
  s *= 1.0 - 0.30 * smoothstep(0.75, 1.05, abs(rx)) * smoothstep(1.7, 1.15, abs(rx));      // the broken rim throws a line of shade
}
float crest = step(0.0, Plaza.z) * (smoothstep(0.42, 0.10, dS + (Nb.r - 0.5) * 0.4) + 0.8 * smoothstep(0.25, 0.05, abs(dS - 1.45 + (Na.r - 0.5) * 0.8)));      // loose gravel between and beside the wheels
s = lerp(s, Cg.rgb * float3(0.96, 0.88, 0.76) * (0.72 + 0.5 * Ht), saturate(crest) * smoothstep(0.24, 0.50, Cg.a) * 0.92);
c = lerp(c, Cg.rgb * float3(0.86, 0.76, 0.66), stone * 0.65 * W.z * (1.0 - W.w));
c = lerp(c, float3(0.070, 0.050, 0.026) * (0.6 + 0.9 * Nb.r), W.z * smoothstep(1.75, 1.45, p.z) * step(p.z, 1.75) * step(Map.b, 0.12) * (1.0 - W.w));     // seaweed, bits of wood
c *= 1.0 - 0.17 * foot * W.z * (1.0 - W.w);
float trod = smoothstep(0.78, 0.96, Map.b);                                          // paths: packed, paler and smoother than the yard round them
c = lerp(c, lerp(c * lerp(0.80, 1.0, Na.r), (c * 0.45 + Cs.rgb * 0.55) * 1.02, trod), W.z * (1.0 - W.w));
s = lerp(s, Ce.rgb * 1.12, smoothstep(1.7, 2.6, dS) * step(dS, 7.9) * 0.20);
c = lerp(c, s, W.x);
c = lerp(c, Cs.rgb * float3(0.62, 0.60, 0.56) * (0.6 + 0.8 * Ht), (1.0 - W.y) * smoothstep(3.10, 2.70, dA + (Nb.r - 0.5) * 0.5) * 0.30);     // gravel along the asphalt
c = lerp(c, Cs.rgb * 0.9 * lerp(0.80, 1.08, Ht), (1.0 - W.y) * (1.0 - W.w) * smoothstep(3.9, 2.6, dA + (Na.r - 0.5) * 1.6 + (Nb.r - 0.5) * 0.9 + (Ht - 0.5) * 1.0) * 0.85);
float dirt = saturate(Map.a / 0.32) * (1.0 - smoothstep(0.36, 0.44, Map.a));
float dm = smoothstep(0.14, 0.72, dirt * 0.95 + (Na.r - 0.5) * 0.50 + (Nb.r - 0.5) * 0.25);
c = lerp(c, lerp(float3(0.088, 0.066, 0.042), float3(0.060, 0.066, 0.026), smoothstep(0.45, 0.70, Nb.r) * smoothstep(0.5, 0.95, dirt)) * (0.45 + 1.0 * Ht), dm * 0.84);                // damp earth, dust and rotten leaves
float2 pt = rn;                                                                       // slope of the ruts, stones and pebbles
[branch] if (Q > 0.5 && pw < 0.14 && W.y < 0.9) {      // single stones of 2 to 7 cm, more beside the wheels and at walls
  float2 bc = p.xy / 0.40, bi = floor(bc);
  float4 bh_ = frac(sin(float4(dot(bi, float2(127.1, 311.7)), dot(bi, float2(269.5, 183.3)), dot(bi, float2(419.2, 371.9)), dot(bi, float2(77.7, 157.3)))) * 43758.547);
  float2 bp = (frac(bc) - 0.25 - 0.5 * bh_.yz) * 0.40; float ba = atan2(bp.y, bp.x), br_ = (0.013 + 0.034 * bh_.x * bh_.x) * (1.0 + 0.18 * sin(ba * 2.0 + bh_.w * 40.0) + 0.13 * sin(ba * 3.0 + bh_.x * 20.0) + 0.05 * sin(ba * 7.0 + bh_.y * 30.0));
  float bd = length(bp) / br_, on_ = step(bh_.w, 0.10 + 0.40 * stony * saturate(crest + 0.2) + 0.38 * dirt) * saturate(1.7 - pw * 12.0) * (W.w > 0.5 ? 0.3 : 1.0), bw = max(pw * 12.0, 0.06);
  c *= 1.0 - 0.55 * on_ * smoothstep(1.55, 0.8, length(bp + float2(0.007, 0.005)) / br_);
  float bin = on_ * smoothstep(1.0 + bw, 1.0 - bw, bd);
  c = lerp(c, Cg.rgb * lerp(float3(0.52, 0.50, 0.48), float3(1.25, 1.20, 1.12), bh_.y) * (0.75 + 0.5 * Nk.r), bin);
  pt = lerp(pt, bp / br_ * 1.1, bin);
}
[branch] if (Q > 0.5 && pw < 0.05 && W.y < 0.9) {      // pebbles everywhere, dry leaves only near walls and hedges: each with its own outline, light side and shadow
  float2 lc = p.xy / 0.085, li = floor(lc);
  float4 lh = frac(sin(float4(dot(li, float2(127.1, 311.7)), dot(li, float2(269.5, 183.3)), dot(li, float2(419.2, 371.9)), dot(li, float2(77.7, 157.3)))) * 43758.547);
  float2 ld; sincos(lh.x * 6.283, ld.y, ld.x);
  float2 lp = (frac(lc) - 0.35 - 0.3 * lh.yz) * 0.085, lq = float2(dot(lp, ld), dot(lp, float2(-ld.y, ld.x)));
  float lfar = saturate(1.6 - pw * 45.0), lw = max(pw * 40.0, 0.10);
  bool leaf = lh.z < 0.30 + 0.45 * dirt && dirt > 0.12;
  if (leaf) {
    float u = lq.x / 0.030, bend = lq.y - 0.006 * (u * u - 0.4) * (lh.w - 0.3), half_ = 0.0105 * (0.6 + 0.6 * lh.y) * pow(saturate(1.0 - u * u), 0.8) * (1.0 - 0.35 * u);
    float in_ = smoothstep(0.0025 + pw * 0.4, -0.0005 - pw * 0.4, abs(bend) - half_) * step(abs(u), 1.0) * step(lh.w, 0.25 + 0.6 * dirt);
    float3 lcol = lerp(float3(0.150, 0.090, 0.040), float3(0.070, 0.046, 0.026), lh.y) * (0.75 + 0.5 * step(0.0, bend)) * (1.0 - 0.45 * smoothstep(0.0016, 0.0004, abs(bend)));
    c = lerp(c, lcol, in_ * lfar * 0.9);
  } else {
    float an = atan2(lq.y, lq.x), rr = (0.0045 + 0.011 * lh.y * lh.y) * (1.0 + 0.16 * sin(an * 2.0 + lh.w * 9.0) + 0.12 * sin(an * 3.0 + lh.x * 20.0) + 0.06 * sin(an * 5.0 + lh.z * 30.0));
    float le = length(lq) / rr, dens = step(lh.w, 0.10 + 0.75 * stony * smoothstep(0.25, 0.7, Nb.r) + 0.25 * dirt);
    float shp = length(lp + float2(0.0035, 0.0025)) / rr;                                // ground in its shadow and pressed down round it
    c *= 1.0 - 0.45 * dens * lfar * smoothstep(1.45, 0.9, shp);
    float in_ = dens * lfar * smoothstep(1.0 + lw, 1.0 - lw, le);
    c = lerp(c, Cg.rgb * lerp(float3(0.80, 0.72, 0.62), float3(1.10, 1.02, 0.92), lh.x) * (0.85 + 0.35 * Ht), in_ * 0.9);
    pt += lp / max(rr, 0.001) * in_ * 0.9;
  }
}
float3 a = Ca.rgb / (1.0 + dot(Ca.rgb, 1.0) * 1.6) * (1.22 + 0.16 * Na.r);           // stones stand out less, the binder is worn unevenly
[branch] if (W.y > 0.02 && pw < 1.0) {
float2 mr = float2(dot(p.xy, FDir), dot(p.xy, float2(-FDir.y, FDir.x))) / 7.5, mi = floor(mr);       // pieces dug up and closed again
float4 mh = frac(sin(float4(dot(mi, float2(127.1, 311.7)), dot(mi, float2(269.5, 183.3)), dot(mi, float2(419.2, 371.9)), dot(mi, float2(77.7, 157.3)))) * 43758.547);
float2 mq = abs((frac(mr) - 0.35 - 0.3 * mh.xy) * 7.5) - float2(0.5 + 1.5 * mh.z, 0.35 + 0.6 * frac(mh.z * 7.3));
float md = max(mq.x, mq.y) + (Nb.r - 0.5) * 0.10 + (Nk.r - 0.5) * 0.06, mend = step(0.45, mh.w);
a = lerp(a, a * (mh.x > 0.40 ? 0.62 : 1.22) * (0.80 + 0.40 * Nk.r) * (0.85 + 0.30 * Na.r), mend * smoothstep(0.02 + pw * 0.4, -0.02 - pw * 0.4, md) * 0.9);
a = lerp(a, float3(0.018, 0.017, 0.016), mend * smoothstep(0.045 + pw * 0.5, 0.012, abs(md)) * 0.70 * saturate(0.06 / max(pw, 0.001)) * smoothstep(0.15, 0.55, Nk.r));
float2 om = mr * 1.7 + 0.3, oi = floor(om), ow = (frac(om) - 0.5) * 4.4; float oh = frac(sin(dot(oi, float2(127.1, 311.7))) * 43758.547), oil = smoothstep(0.75, 0.10, length(ow) + (Nb.r - 0.5) * 0.9) * smoothstep(2.1, 1.5, max(abs(ow.x), abs(ow.y))) * step(0.6, oh);
a = lerp(a, float3(0.020, 0.018, 0.016), oil * 0.65);
}
[branch] if (W.y > 0.02) {
  Cr.aw = max(pw, 0.005);
  float2 ci = floor(p.xy / 6.0), cp = p.xy - ci * 6.0;
  float4 ch = frac(sin(float4(dot(ci, float2(127.1, 311.7)), dot(ci, float2(269.5, 183.3)), dot(ci, float2(419.2, 371.9)), dot(ci, float2(77.7, 157.3)))) * 43758.547);
  float2 co = float2(1.6 + 2.8 * ch.x, 1.6 + 2.8 * ch.y); float cg = ch.z * 6.283, cj = ch.w * 7.0;
  float crack = step(0.22, ch.w) * Cr.Tree(cp, co, cg, 2.6, 0.009, cj, ch.x) * lerp(0.45, 1.0, smoothstep(0.30, 0.55, Nk.r));
  a = lerp(a, a * 0.28, crack * 0.85);
}
a = lerp(a, a * 0.62, smoothstep(0.42, 0.08, abs(dA - 0.95 - 0.30 * (Na.r - 0.5))) * 0.62 * smoothstep(0.25, 0.65, Nb.r * 0.6 + Nk.r * 0.4));
a *= lerp(1.12, 0.90, Na.r);
a = lerp(a, a * 0.60, smoothstep(1.9, 2.45, dA + (Nb.r - 0.5) * 0.9) * 0.45);                        // broken, damp rim                       // polished by the wheels
a = lerp(a, Cs.rgb * 0.9, smoothstep(1.95, 2.60, dA + (Na.r - 0.5) * 1.3 + (Nb.r - 0.5) * 0.5 + (Ht - 0.5) * 0.9) * 0.80);                    // sand blown over the edges
c = lerp(c, a, W.y);
float2 t = (N.rg * 2.0 - 1.0) * lerp(1.45, 0.7, W.y) + pt * (1.0 - W.y);
float slope = -sin(6.28318 * v) * 0.55 * far * W.w * (1.0 - max(W.x, max(W.y, W.z)));
t += FDir * slope;
Nrm = normalize(float3(t, 1.0));
R = lerp(0.93, 0.80, W.y);
return c;
"""


def ground_material(name, tex_path, frame, furrow_deg=0.0, sand_slice=0, strength=1.0, plaza=(0.0, 0.0, -9.0)):
    """frame: (origin north, east; direction of the columns in degrees; metres covered by columns, by rows)"""
    T = textures()
    mp = B.tex(tex_path, srgb=False)
    for k, v in (("address_x", unreal.TextureAddress.TA_CLAMP), ("address_y", unreal.TextureAddress.TA_CLAMP)):
        if mp.get_editor_property(k) != v:
            mp.set_editor_property(k, v)
            EAL.save_loaded_asset(mp)
    if mp.get_editor_property("compression_settings") != unreal.TextureCompressionSettings.TC_BC7:
        mp.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
        EAL.save_loaded_asset(mp)

    def make(m):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
        wp = B.expr(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
        ox, oy, d, sx, sy = frame
        c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
        muv = B.hlsl(m, f"float2 q = LWCToFloat(P).xy * 0.01 - float2({ox:.3f}, {oy:.3f}); return float2(dot(q, float2({c:.6f}, {s:.6f})) / {sx:.3f}, dot(q, float2({-s:.6f}, {c:.6f})) / {sy:.3f});",
                     {"P": wp}, "FLOAT2", -1300, 0)
        me = B.expr(m, unreal.MaterialExpressionTextureSample, -1100, 0)
        me.set_editor_property("texture", mp)
        me.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        MEL.connect_material_expressions(muv, "", me, "UVs")
        mj = _join(m, me, 0)
        na = _sample(m, T["noise"], B.hlsl(m, "return LWCToFloat(P).xy / 1900.0;", {"P": wp}, "FLOAT2", -1300, 200), 200, False)
        nb = _sample(m, T["noise"], B.hlsl(m, "float2 q = LWCToFloat(P).xy / 310.0; return float2(q.x * 0.8 + q.y * 0.6, q.y * 0.8 - q.x * 0.6);", {"P": wp}, "FLOAT2", -1300, 300), 300, False)
        pz = B.const(m, plaza)
        nk = _sample(m, T["noise"], B.hlsl(m, "return LWCToFloat(P).xy / 47.0;", {"P": wp}, "FLOAT2", -1300, 380), 380, False)
        he = _sample(m, T["gc"], B.hlsl(m, f"return float3(LWCToFloat(P).xy / 240.0, {sand_slice:.1f});", {"P": wp}, x=-1300), 420, True)
        w = B.custom_node(m, G_WEIGHT, {"Plaza": (pz, ""), "Map": (mj, ""), "Na": (na, "R"), "Nb": (nb, "R"), "Ht": (he, "A"), "P": (wp, ""), "SandSlice": (B.const(m, float(sand_slice)), "")}, {"W": "FLOAT4", "O": "FLOAT1"}, -900)
        t2 = lambda k: B.hlsl(m, f"return float3(LWCToFloat(P).xy / {135.0 if k == 1 else 112.0 if k == 4 else 240.0:.1f}, {k:.1f});", {"P": wp}, x=-1000)      # noqa: E731
        f = math.radians(furrow_deg)
        fd = B.hlsl(m, f"return float2({-math.sin(f):.6f}, {math.cos(f):.6f});", {"P": wp}, "FLOAT2")
        cs = {k: (_sample(m, T["gc"], t2(i), 500 + 100 * i, True), "RGB") for k, i in (("Ca", 1), ("Ce", 2), ("Cf", 3))}
        ss = B.hlsl(m, f"""float2 p = LWCToFloat(P).xy; float e = (Na - 0.5) * 1.7 + (Nb - 0.5) * 0.9;
return float3(p / 240.0, length(p * 0.01 - Plaza.xy) + e * 0.9 < Plaza.z ? 5.0 : {sand_slice:.1f});""", {"P": wp, "Na": (na, "R"), "Nb": (nb, "R"), "Plaza": pz}, x=-1000)
        cs["Cg"] = (_join(m, _sample(m, T["gc"], t2(4), 1000, True), 1000), "")
        cs["Cs"] = (_sample(m, T["gc"], ss, 450, True), "RGB")
        col = B.custom_node(m, G_COLOR, {**cs, "N": (_sample(m, T["gn"], (w, "return"), 900, False), "RGB"), "Map": (mj, ""), "Na": (na, "R"), "Nb": (nb, "R"), "Nk": (nk, "R"), "Ht": (he, "A"), "P": (wp, ""), "W": (w, "W"), "FDir": (fd, ""), "Plaza": (pz, ""), "Q": (_fine(m), "")},
                            {"Nrm": "FLOAT3", "R": "FLOAT1"}, -300)
        B.out(m, col, MP.MP_BASE_COLOR, "return")
        B.out(m, col, MP.MP_NORMAL, "Nrm")
        B.out(m, col, MP.MP_ROUGHNESS, "R")
        B.out(m, B.op(m, unreal.MaterialExpressionMultiply, w, B.const(m, float(strength)), a_out="O"), MP.MP_OPACITY)
    return cached("M_Ground" + name, (G_WEIGHT, G_COLOR, tex_path[-24:], frame, furrow_deg, sand_slice, strength, plaza, 4), make)


MOWN = """
float2 q = LWCToFloat(P).xy * 0.01 - Org;
float a = dot(q, Dir), l = dot(q, float2(-Dir.y, Dir.x)), aw = fwidth(l);
float n = Na.r, f = Nb.r, k = Nk.r, z = Nl.r;
float wob = (n - 0.5) * 3.0 + (f - 0.5) * 1.5;
float sl = l < 0.0 ? -1.0 : 1.0;                                                    // the edge wanders: the same numbers as in mown_strip.py
float ew = 4.5 * sin(a * 0.043 + sl * 1.7) + 2.6 * sin(a * 0.117 + sl * 0.6 + 1.3) + 1.4 * sin(a * 0.31 + 2.1), ea = 3.5 * sin(a * 0.071 + 0.4) + 2.0 * sin(l * 0.13 + a * 0.09 + 1.1);
float strip = (1.0 - smoothstep(46.0, 54.0, abs(l) + wob - ew)) * (1.0 - smoothstep(696.0, 706.0, abs(a)));
ea -= wob * 1.5;
float air = 1.0 - smoothstep(0.0, 8.0, max(abs(a + 352.5) - 156.0, abs(l + 100.0) - 59.0) - ea);
O = max(strip, air) * 0.95;
// not on gravel, road and floors, whatever the order of the decals: the map of the airfield's decal and the shoulders of the runway
float2 mu = float2(a - Fr.x, l - Fr.y) / Fr.z;
if (all(mu > 0.0) && all(mu < 1.0)) { float2 g = Air.SampleLevel(AirSampler, mu, 0).rg * 8.0; O *= smoothstep(2.0, 3.4, g.x + (n - 0.5) * 1.1 + (f - 0.5) * 0.9) * smoothstep(3.0, 4.6, g.y + (f - 0.5) * 0.9); }
O *= max(smoothstep(16.2, 17.8, abs(l) + (f - 0.5) * 1.1 + (n - 0.5) * 0.8), smoothstep(665.0, 676.0, abs(a)));
// the colour of the island's map far out of focus: no blotches, one family with the blades around it
float3 c = Tex.SampleLevel(TexSampler, (LWCToFloat(P).xy - X0) / Extent, 3.5).rgb * float3(1.14, 1.0, 1.10);
c = lerp(c, dot(c, float3(0.3, 0.59, 0.11)) * float3(1.12, 1.04, 0.40), 0.45);
c *= lerp(0.84, 1.16, z) * lerp(0.88, 1.12, n);                                      // slow, soft differences
float near = saturate(1.3 - aw * 9.0);
c *= lerp(1.0, lerp(0.62, 1.34, saturate(k * 0.8 + f * 0.45 - 0.12)), near);          // short stubble with dark gaps
float lw_ = l + (n - 0.5) * 1.6 + 1.7 * sin(a * 0.011 + 0.9 * sin(l * 0.05)) + 0.6 * sin(a * 0.037), li_ = floor(lw_ / 5.2 + 0.25 * sin(l * 0.17));      // lanes that drift, some hardly visible, mown on different days
float ln = clamp(sin(lw_ * 3.14159 / 5.2) * 2.0, -1.0, 1.0) * saturate(1.3 - aw * 0.45) * lerp(0.05, 1.0, frac(sin(li_ * 12.99 + floor(a / 170.0 + 0.3 * sin(li_)) * 7.7) * 43758.5)) * 0.75;
float big = 0.5 + 0.27 * sin(a * 0.047 + 1.9 * sin(l * 0.061 + 0.7)) + 0.23 * sin(l * 0.088 + 1.6 * sin(a * 0.033 + 2.0));      // poor and good soil, tens of metres wide: the small noises only fray its borders
c *= lerp(1.14, 1.0, near) * (1.0 + 0.27 * ln * lerp(0.55, 1.0, big) * lerp(1.0, 0.45, near));      // cut grass is paler than the meadow and shows the lanes of the mower
float dry = smoothstep(0.52, 0.86, big * 0.70 + z * 0.22 + n * 0.10 + f * 0.08 + 0.04 * ln), bare = smoothstep(0.70, 0.80, (1.0 - big) * 0.46 + z * 0.28 + n * 0.16 + f * 0.10);      // straw where the soil is thin, earth where it is trodden or burnt
c = lerp(c, float3(0.225, 0.185, 0.082) * (0.70 + 0.6 * k), dry * 0.62);
c = lerp(c, c * float3(0.62, 0.80, 0.60), smoothstep(0.60, 0.80, f * 0.55 + (1.0 - n) * 0.50) * lerp(0.16, 0.50, near));      // lusher clumps
c = lerp(c, float3(0.205, 0.158, 0.100) * (0.70 + 0.6 * k), bare * 0.70);                           // lanes of the mower
float wt = 0.0;                                                                       // where the mower and the car of the airfield drive
wt = max(wt, exp(-pow((abs(l - 20.5 - (z - 0.5) * 2.0) - 0.85) / 0.30, 2.0)));
wt = max(wt, exp(-pow((abs(l + 33.5 - (z - 0.5) * 2.0) - 0.85) / 0.30, 2.0)) * step(-262.0, a) * step(a, 640.0));
c = lerp(c, float3(0.150, 0.112, 0.066) * (0.75 + 0.5 * f), wt * smoothstep(0.30, 0.60, k * 0.5 + n * 0.5) * 0.65);
c = lerp(c, float3(0.245, 0.200, 0.110) * (0.7 + 0.6 * k), smoothstep(5.5, 0.0, abs(l) - 17.0 + (n - 0.5) * 7.0 + (f - 0.5) * 3.0) * 0.55 * step(abs(a), 676.0));      // dust and dry stalks beside the runway
R = 0.94;
return c;
"""


def weed_material(dry=False):
    """grass tufts on trodden ground: dusty colours of their own (M_GroundGrass takes the pale colour of the meadow and glowed here)"""
    blades = unreal.load_asset("/Game/Flight/Textures/Vegetation/T_Card_Grass")
    mean, tip = ((0.25, 0.18, 0.09), (0.215, 0.165, 0.088)) if dry else ((0.105, 0.148, 0.022), (0.072, 0.092, 0.032))

    def make(m):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("opacity_mask_clip_value", 0.4)
        m.set_editor_property("dithered_lod_transition", True)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        leaf = B.sample(m, blades, None, -900, 0)
        c = B.custom_node(m, """float3 rel = clamp(Leaf / Mean, 0.0, 2.2); rel = lerp(rel, dot(rel, 0.333), 0.55);
float3 c = Tip * rel * lerp(float3(0.78, 0.82, 0.90), float3(1.22, 1.12, 0.95), V.y);
c *= lerp(0.38, 1.0, smoothstep(0.0, 0.55, V.x));                             // dark where the blades stand close together: a pale foot looked cut off
Sub = c * float3(0.30, 0.40, 0.14);
return c;""", {"Leaf": (leaf, "RGB"), "Mean": (B.const(m, mean), ""), "Tip": (B.const(m, tip), ""), "V": (B.expr(m, unreal.MaterialExpressionVertexColor, -900, 300), "")}, {"Sub": "FLOAT3"}, -300)
        B.out(m, c, MP.MP_BASE_COLOR, "return")
        B.out(m, c, MP.MP_SUBSURFACE_COLOR, "Sub")
        fade = B.expr(m, unreal.MaterialExpressionPerInstanceFadeAmount, -900, 500)
        B.out(m, B.op(m, unreal.MaterialExpressionMultiply, leaf, fade, -300, 500, "A", ""), MP.MP_OPACITY_MASK)
        B.out(m, B.const(m, 0.95), MP.MP_ROUGHNESS)
        B.out(m, B.const(m, 0.15), MP.MP_SPECULAR)
        m.set_editor_property("tangent_space_normal", False)
        B.out(m, B.const(m, (0.0, 0.0, 1.0)), MP.MP_NORMAL)
        B.wind_wpo(m, 0.4)
    return cached("M_WeedDry" if dry else "M_Weed", (mean, tip, 2), make)


def mown_material(meta, air_path, frame):
    """the mown grass of the airfield: runway strip and the ground around the apron. The same shape as in build_field_grass.py"""
    T, rw = textures(), meta["runway"]
    h = math.radians(rw["heading_deg"])
    col = unreal.load_asset("/Game/Flight/Textures/T_IslandColor")
    x0, ext = float(meta["landscape_location_cm"][0]), (meta["size"] - 1) * meta["spacing_m"] * 100.0

    def make(m):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("material_domain", unreal.MaterialDomain.MD_DEFERRED_DECAL)
        wp = B.expr(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
        ns = lambda c, y: (_sample(m, T["noise"], B.hlsl(m, c, {"P": wp}, "FLOAT2", -1300, y), y, False), "R")      # noqa: E731
        tx = B.expr(m, unreal.MaterialExpressionTextureObject, -1000, 1000)
        tx.set_editor_property("texture", col)
        tx.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
        ma = B.expr(m, unreal.MaterialExpressionTextureObject, -1000, 1100)
        ma.set_editor_property("texture", B.tex(air_path, srgb=False))
        ma.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        c = B.custom_node(m, MOWN, {"Air": (ma, ""), "Fr": (B.const(m, frame), ""), "P": (wp, ""), "Org": (B.const(m, (rw["center"][0], rw["center"][1])), ""), "Dir": (B.const(m, (math.cos(h), math.sin(h))), ""),
                                    "Na": ns("return LWCToFloat(P).xy / 1900.0;", 100), "Nb": ns("float2 q = LWCToFloat(P).xy / 310.0; return float2(q.x * 0.8 + q.y * 0.6, q.y * 0.8 - q.x * 0.6);", 200),
                                    "Nk": ns("return LWCToFloat(P).yx / 62.0 + 0.37;", 300), "Nl": ns("return LWCToFloat(P).yx / 14700.0 + 0.2;", 400),
                                    "Tex": (tx, ""), "X0": (B.const(m, x0), ""), "Extent": (B.const(m, ext), "")}, {"R": "FLOAT1", "O": "FLOAT1"}, -300)
        B.out(m, c, MP.MP_BASE_COLOR, "return")
        B.out(m, c, MP.MP_ROUGHNESS, "R")
        B.out(m, c, MP.MP_OPACITY, "O")
    return cached("M_GroundMown", (MOWN, rw["center"], h, x0, ext, frame, 3), make)


RUNWAY = CRACK + """
float2 q = LWCToFloat(P).xy * 0.01 - Org;
float a = dot(q, Dir), l = dot(q, float2(-Dir.y, Dir.x));
float aw = max(fwidth(l), 0.02), al = abs(l), at = HalfL - abs(a);                   // at: distance from the nearer end
float n = Na.r, f = Nb.r, k = Nk.r;
float3 c = Ca.rgb / (1.0 + dot(Ca.rgb, 1.0) * 1.5) * (1.36 + 0.10 * n);                                 // the binder is worn: stones hardly stand out
c = lerp(c, dot(c, 0.333).xxx * float3(1.06, 1.0, 0.92), 0.6);
float lane = floor(l / 3.75 + 0.5), lh = frac(sin(lane * 12.99 + 3.1) * 43758.5);
c *= (0.955 + 0.09 * lh) * (0.95 + 0.10 * Ns.r);                                       // every lane of the paver has its own tone, wheels polish it lengthwise
// rectangular repairs with a sawn edge, sealed with tar
float2 rs = float2(a / 23.0, l / 7.5 + 0.21), ri = floor(rs), rf = frac(rs) * float2(23.0, 7.5);
float4 rh = frac(sin(float4(dot(ri, float2(127.1, 311.7)), dot(ri, float2(269.5, 183.3)), dot(ri, float2(419.2, 371.9)), dot(ri, float2(77.7, 157.3)))) * 43758.547);
float2 rz = float2(1.2 + 5.0 * rh.z * rh.z, 0.7 + 1.6 * rh.w), rq = abs(rf - float2(8.0 + 7.0 * rh.y, 3.2 + 1.1 * rh.w)) - rz;
float rd = max(rq.x, rq.y) + (k - 0.5) * 0.05 + (f - 0.5) * 0.07, rep = step(0.62, rh.x), rw = rq.x > rq.y ? max(fwidth(a), 0.006) : max(fwidth(l), 0.006);      // rw: width of a pixel across this side
float3 mixr = frac(rh.x * 37.0) > 0.45 ? float3(0.066, 0.065, 0.065) : float3(0.128, 0.123, 0.116);      // another mix: finer grain, its own tone, rolled in stripes
float3 grit = c * dot(mixr, 0.333) / 0.105 * lerp(0.62, 1.42, smoothstep(0.25, 0.75, Ca.a)) * (0.80 + 0.22 * n + 0.18 * k);                 // the same stones, coarser, with the binder washed out in places
grit = lerp(grit, grit * 0.72, smoothstep(0.55, 0.75, n * 0.6 + f * 0.4) + 0.5 * smoothstep(0.35, 0.0, abs(rd)));      // damp and dust along the rim
c = lerp(c, grit, rep * smoothstep(rw * 0.5, -rw * 0.5, rd));
float tarw = 0.034 + 0.050 * smoothstep(0.30, 0.70, f);                               // tar poured into the cut, all the way round, spread unevenly by the broom
c = lerp(c, float3(0.028, 0.027, 0.026) * (0.8 + 0.5 * k), rep * smoothstep(tarw + rw * 0.6, tarw * 0.55 - rw * 0.2, abs(rd)) * saturate(0.4 + 0.10 / rw) * 0.88);
float inrep = rep * step(rd, 0.0) * 0.75;
// joints between the lanes: thin and even, some stretches poured with tar
float jl = abs(l / 3.75 + 0.5 - floor(l / 3.75 + 0.5) - 0.5), seam = (0.5 - jl) * 3.75, pour = smoothstep(0.55, 0.62, frac(sin(floor(a / 31.0 + lane * 0.37) * 78.2 + lane * 3.7) * 4375.5));
c *= 1.0 - (1.0 - inrep) * lerp(0.40, 0.66, pour) * lerp(0.35, 1.0, smoothstep(0.25, 0.60, n * 0.5 + f * 0.5)) * smoothstep(lerp(0.005, 0.014 + 0.012 * f, pour) + aw * 0.7, 0.0, seam) * saturate(0.035 / aw);
// cracks: thin, with branches, in stretches where the ground gives way; the longest are sealed
float worn = lerp(0.45, 1.0, smoothstep(0.34, 0.60, Ns.r * 0.45 + n * 0.55)), crack = max(Ck.r * worn, Ck.g * smoothstep(0.35, 0.65, worn + 0.15)) * (1.0 - inrep);
c = lerp(c, c * 0.30, Ck.r * worn * (1.0 - inrep) * 0.9);
c = lerp(c, float3(0.030, 0.029, 0.028), Ck.g * smoothstep(0.35, 0.65, worn + 0.15) * (1.0 - inrep) * 0.62);
c *= 1.0 - 0.45 * Ck.b * worn;
// paint
float side = a < 0.0 ? 1.0 : -1.0;
#define LINE(x, w) smoothstep((w) + aw * 0.6, (w) - aw * 0.6, abs(x))
float aa = max(fwidth(a), 0.02);
#define SPAN(x, x0, x1) (smoothstep((x0) - aa, (x0) + aa, x) * smoothstep((x1) + aa, (x1) - aa, x))
float p = LINE(al - 13.95, 0.30) * step(0.0, at);
p = max(p, SPAN(at, 6.0, 36.0) * LINE(frac((al - 0.9) / 3.2) * 3.2 - 1.0, 0.85) * step(0.9, al) * step(al, 13.0));
p = max(p, SPAN(frac((a + HalfL - 74.0) / 50.0) * 50.0, 1.0, 31.0) * LINE(l, 0.45) * step(74.0, at));
p = max(p, SPAN(at, 150.0, 195.0) * LINE(al - 6.5, 1.8));
float2 nu = float2(0.5 + l * side / 20.0, 1.0 - (at - 44.0) / 22.0);
if (nu.x > 0.0 && nu.x < 1.0 && nu.y > 0.0 && nu.y < 1.0) p = max(p, Texture2DSampleGrad(Num, NumSampler, float2(nu.x * 0.5 + (a < 0.0 ? 0.0 : 0.5), nu.y), float2(0.5 * ddx(l), ddx(a)) / 21.0, float2(0.5 * ddy(l), ddy(a)) / 21.0).r);
float rub = smoothstep(50.0, 150.0, at) * smoothstep(560.0, 250.0, at) * (exp(-pow((al - 2.3) / 1.3, 2.0)) + 0.45 * exp(-pow(l / 5.0, 2.0)));
rub *= 0.55 + 0.75 * Ns.r;
float wear = smoothstep(0.50, 0.24, Ca.a * 0.62 + f * 0.20 + k * 0.18 - 0.10 * exp(-pow((al - 2.6) / 1.6, 2.0)));      // paint goes from the tops of the stones first
float pa = p * (1.0 - 0.70 * wear) * (1.0 - smoothstep(0.04, 0.22, crack + (0.5 - Ca.a) * 0.10 * step(0.02, crack)));
c = lerp(c, float3(0.47, 0.46, 0.43) * (0.82 + 0.3 * n), pa * 0.93);
c = lerp(c, float3(0.022, 0.021, 0.021), saturate(rub) * 0.72);
// the edge crumbles, gravel and earth on it
float e = min(HalfW - al, at * 0.6);
float taxi = smoothstep(14.5, 12.0, abs(a + 300.0)) * step(l, 0.0);                    // no crumbling edge where the taxiway joins
float ew = e + (n - 0.5) * 1.3 + (f - 0.5) * 0.8 + (k - 0.5) * 0.35, br = smoothstep(0.80, 0.25, ew + (Ca.a - 0.5) * 0.5) * (1.0 - taxi);      // sand lies in the pores first: no flakes with a hard rim
c *= 1.0 - 0.18 * smoothstep(1.3, 0.6, ew) * (1.0 - br) * (1.0 - taxi);
c = lerp(c, lerp(Cg.rgb * (0.52 + 0.36 * n), float3(0.115, 0.125, 0.045) * (0.6 + 0.9 * k), 0.85 * smoothstep(0.36, 0.60, f * 0.7 + n * 0.3)), br);      // sand and grass grow in
c = lerp(c, Cg.rgb * 0.8, smoothstep(2.8, 0.2, e + (n - 0.5) * 1.6) * 0.42 * (1.0 - taxi) * smoothstep(0.30, 0.75, f * 0.6 + (1.0 - Ca.a) * 0.45));
R = lerp(lerp(0.86, 0.62, pa), 0.95, br);
return c;
"""

APRON = CRACK + """
float2 q = LWCToFloat(P).xy * 0.01 - Org;
float a = dot(q, Dir), l = dot(q, float2(-Dir.y, Dir.x));
float2 s = float2(a, l) / 5.0;
float n = Na.r, f = Nb.r, k = Nk.r;
float2 id = floor(s);
float h = frac(sin(dot(id, float2(12.99, 78.23))) * 43758.5), h2 = frac(h * 91.7);
float2 bg = floor(float2(a + 3.0, l) / float2(25.0, 20.0));                           // slabs poured on the same day look alike
float hb = frac(sin(dot(bg, float2(39.3, 11.1))) * 43758.5);
float3 c = Cc.rgb * (0.478 + 0.062 * h + 0.020 * hb) * (0.93 + 0.14 * n) * lerp(float3(1.03, 1.0, 0.94), float3(0.97, 1.0, 1.02), hb);
float2 sp = frac(s) * 5.0; float h3 = frac(h * 311.3), h4 = frac(h * 1733.7);
c *= h2 < 0.05 ? 0.90 : (h2 > 0.965 ? 1.10 : 1.0);                                     // slabs cast anew
float2 pq = (h3 > 0.5 ? float2(sp.x, 5.0 - sp.y) : float2(5.0 - sp.x, sp.y)) - float2(1.0 + 2.2 * h4, 0.7 + 1.6 * h3); float pd = max(pq.x, pq.y), patch_ = step(0.86, frac(h * 53.9));      // a corner broken out and filled with fresh mortar
float awp = max(fwidth(a), 0.004);
c = lerp(c, c * (h4 > 0.4 ? float3(1.13, 1.12, 1.09) : float3(0.72, 0.72, 0.73)) * (0.95 + 0.10 * k), patch_ * smoothstep(awp, -awp, pd));
c *= 1.0 - 0.5 * patch_ * smoothstep(0.022 + awp, 0.006, abs(pd)) * saturate(0.04 / awp);
c *= 0.90 + 0.20 * smoothstep(0.25, 0.75, Nw.r);                                        // broad washes of dust and wear that do not care for the slabs
c = lerp(c, c * float3(0.80, 0.77, 0.70), smoothstep(0.30, 0.80, n * 0.85 + f * 0.15) * 0.45);      // water marks
float2 j2 = (0.5 - abs(frac(s) - 0.5)) * 5.0;
float j = min(j2.x, j2.y), aw = max(max(fwidth(a), fwidth(l)), 0.004);
float jo = smoothstep(0.022 + aw, 0.010, j) * saturate(0.045 / aw) * lerp(0.60, 1.0, smoothstep(0.15, 0.55, n * 0.7 + f * 0.35));
c = lerp(c, lerp(float3(0.035, 0.032, 0.028), float3(0.065, 0.085, 0.025) * (0.7 + 0.8 * k), smoothstep(0.42, 0.52, f)), jo * 0.95);
c = lerp(c, float3(0.085, 0.105, 0.032) * (0.6 + 0.9 * k), smoothstep(0.10, 0.02, j - 0.06 * k) * smoothstep(0.52, 0.62, f * 0.7 + n * 0.3) * 0.75);    // tar or weeds in the joints
c *= 1.0 - 0.26 * smoothstep(0.45, 0.02, j) * k - 0.30 * smoothstep(0.050, 0.020, j);      // the edges are rounded and hold dirt
float chip = smoothstep(0.02, -0.02, j - 0.10 * smoothstep(0.60, 0.84, f * 0.60 + k * 0.40) - 0.03 * Ck.b) * saturate(0.05 / aw);      // spalled edges, the rough inside of the concrete shows
c = lerp(c, float3(0.115, 0.100, 0.080) * (0.55 + 0.9 * k), chip * 0.60);
c = lerp(c, float3(0.300, 0.240, 0.165) * (0.8 + 0.4 * k), smoothstep(0.34, 0.0, j + (n - 0.5) * 0.30 + (k - 0.5) * 0.06) * smoothstep(0.42, 0.80, n * 0.80 + f * 0.20) * 0.62);      // sand blown into the joints
// cracks: thin, with branches, only in some slabs, never across a joint
float cs_ = step(0.60, frac(h * 91.7 + hb)), crack = max(Ck.r, Ck.g * 0.8) * cs_;
c = lerp(c, c * 0.34, Ck.r * cs_ * 0.85);
c = lerp(c, float3(0.040, 0.038, 0.036), Ck.g * cs_ * 0.72);
c *= 1.0 - 0.40 * Ck.b;
// oil and fuel where the aircraft stand, dark tracks of the tyres on the way there
static const float PA[6] = {-436.0, -416.0, -386.0, -368.0, -345.0, -326.0};
float oil = 0.0;                                                                      // only under the engines, soft at the rim, and where the lorry and the hall leak
for (int i = 0; i < 6; i++) { float2 d = float2(a - PA[i] + 0.3 * sin(PA[i]), l + 76.6); d.y *= 0.75; float r_ = length(d) + (n - 0.5) * 0.35 + (f - 0.5) * 0.30; oil += 0.62 * smoothstep(0.95, 0.05, r_) + 0.16 * smoothstep(2.6, 0.4, r_); }
{ float2 d = float2(a + 261.0, (l + 119.0) * 0.8); float r_ = length(d) + (n - 0.5) * 1.1 + (f - 0.5) * 0.5; oil += 0.42 * smoothstep(1.5, 0.1, r_) + 0.18 * smoothstep(6.0, 0.5, r_);
  d = float2(a + 336.0, l + 89.0); oil += 0.45 * smoothstep(1.2, 0.1, length(d) + (n - 0.5) * 0.7 + (f - 0.5) * 0.4); }
{ float2 oc = float2(a, l) / 11.0, oi_ = floor(oc); float4 oh = frac(sin(float4(dot(oi_, float2(127.1, 311.7)), dot(oi_, float2(269.5, 183.3)), dot(oi_, float2(419.2, 371.9)), dot(oi_, float2(77.7, 157.3)))) * 43758.547);      // here and there a drip pan too few: spots of any size, some with a rim left by water
  float2 od = (frac(oc) - 0.2 - 0.6 * oh.xy) * 11.0; float r_ = length(od) + (f - 0.5) * 0.45 + (k - 0.5) * 0.12, sz = 0.12 + 0.95 * oh.z * oh.z, sp_ = step(0.52, oh.w);
  oil += sp_ * (0.75 * smoothstep(sz, sz * 0.35, r_) + 0.22 * smoothstep(sz * 2.4, sz, r_));
  c *= 1.0 - 0.13 * step(0.36, frac(oh.w * 7.3)) * smoothstep(0.10, 0.0, abs(length(od + 1.3) + (n - 0.5) * 1.6 - 1.1 - oh.x)); }
c = lerp(c, float3(0.030, 0.026, 0.022), saturate(oil) * 0.72);
float tw = 0.13 + 0.05 * f + aw * 0.5, tq = 0.13 / tw;                                 // a tyre is a hand and a half wide
float tr = exp(-pow((abs(l + 58.0) - 1.25) / tw, 2.0)) + exp(-pow((abs(l + 57.6 + 0.3 * sin(a * 0.07)) - 1.05) / tw, 2.0)) + exp(-pow((abs(a + 300.0) - 1.25) / tw, 2.0)) * step(-60.0, l);
tr += 0.7 * exp(-pow((abs(a + 262.0) - 1.25) / tw, 2.0)) * step(l, -58.0) + 0.7 * exp(-pow((abs(a + 222.0) - 1.25) / tw, 2.0)) * step(l, -58.0) + 0.5 * exp(-pow((abs(l + 95.0 + 2.0 * sin(a * 0.05)) - 0.9) / tw, 2.0));      // to the hangars, the fuel truck
{ float2 ce = float2(abs(a + 262.0) - 9.0, l + 67.0); tr += step(ce.x, 0.0) * step(0.0, ce.y) * 0.8 * exp(-pow((abs(length(ce) - 9.0) - 1.25) / tw, 2.0)); }      // the turn off the taxi line towards the hall
tr += 0.6 * step(l, -58.0) * step(-130.0, l) * (exp(-pow((a + 262.0) / (tw * 0.7), 2.0)) + exp(-pow((abs(a + 262.25 + 0.2 * sin(l * 0.11)) - 1.32) / tw, 2.0)));      // nose wheel between them, and a second time hardly beside the first
c *= 1.0 - 0.44 * tq * saturate(tr) * lerp(0.62, 1.0, smoothstep(0.30, 0.65, n * 0.6 + k * 0.4));
c = lerp(c, float3(0.045, 0.040, 0.034), 0.22 * exp(-pow((l + 58.0 + 0.5 * (n - 0.5)) / 0.45, 2.0)) * n);      // drops of oil under the engines, in one line
for (int t_ = 0; t_ < 6; t_++) { float2 g = float2(abs(a - PA[t_]) - 4.6, l + 80.0); float2 g2 = float2(a - PA[t_], l + 85.5); float ri = min(length(g), length(g2)); c = lerp(c, float3(0.06, 0.05, 0.045), smoothstep(0.17 + aw, 0.15, ri)); c = lerp(c, float3(0.42, 0.27, 0.03), smoothstep(0.05 + aw, 0.03, abs(ri - 0.26)) * 0.7); }      // rings to tie the aircraft down
// yellow lines
float y = 99.0;
#define SEG(x0, y0, x1, y1) { float2 b = float2((x1) - (x0), (y1) - (y0)), g = float2(a - (x0), l - (y0)); y = min(y, length(g - b * saturate(dot(g, b) / dot(b, b)))); }
SEG(-300.0, -13.0, -300.0, -46.0)
SEG(-446.0, -58.0, -212.0, -58.0)
{ float2 g = float2(a + 312.0, l + 46.0); if (g.x > 0.0 && g.y < 0.0) y = min(y, abs(length(g) - 12.0)); }
{ float2 g = float2(a + 288.0, l + 46.0); if (g.x < 0.0 && g.y < 0.0) y = min(y, abs(length(g) - 12.0)); }
for (int u = 0; u < 6; u++) { SEG(PA[u], -58.0, PA[u], -80.5) SEG(PA[u] - 1.6, -80.5, PA[u] + 1.6, -80.5) }
SEG(-262.0, -58.0, -262.0, -127.0)
SEG(-222.0, -58.0, -222.0, -121.0)
SEG(-222.0, -58.0, -212.0, -58.0)
float ly = smoothstep(0.085 + aw * 0.5, 0.085 - aw * 0.5, y) * saturate(0.2 / aw);
float aa_ = max(fwidth(a), 0.012);
float al_ = max(fwidth(l), 0.012);
float hl = -l - 21.5, hi = floor(hl / 0.70), hf = (frac(hl / 0.70) - 0.5) * 0.70;         // holding position: two dashed lines towards the runway, two solid ones
float dash = smoothstep(0.45 + aa_ * 0.5, 0.45 - aa_ * 0.5, abs(frac(a / 1.8) - 0.5) * 1.8);
float hold = smoothstep(0.16 + al_ * 0.5, 0.16 - al_ * 0.5, abs(hf)) * step(0.0, hi) * step(hi, 3.0) * (hi < 1.5 ? dash : 1.0) * step(abs(a + 300.0), 7.0);
hold = lerp(hold, 0.42 * step(0.0, hl) * step(hl, 2.80) * step(abs(a + 300.0), 7.0), saturate(al_ * 4.0 - 0.9));        // far away one pale band
ly = max(ly, saturate(hold));
float wear = smoothstep(0.66, 0.36, f * 0.6 + k * 0.4);
c = lerp(c, float3(0.62, 0.39, 0.025) * (0.8 + 0.4 * n), max(ly * (1.0 - 0.45 * wear), hold * 0.92) * 0.95 * (1.0 - smoothstep(0.10, 0.45, crack)));
c = lerp(c, float3(0.225, 0.180, 0.120) * (0.55 + 0.5 * k + 0.45 * f), smoothstep(0.97, 0.55, lerp(VA, k, step(VA, 0.99) * 0.35)));      // gravel at the foot of the slab
R = lerp(0.88, 0.55, saturate(oil) * 0.8);
return c;
"""


def _paved(name, code, meta, extra):
    T = textures()
    rw = meta["runway"]
    h = math.radians(rw["heading_deg"])

    def make(m):
        wp = B.expr(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
        P = lambda c, y, k="FLOAT2": B.hlsl(m, c, {"P": wp}, k, -1300, y)      # noqa: E731
        ns = lambda c, y: (_sample(m, T["noise"], P(c, y), y, False), "R")      # noqa: E731
        ins = {"P": (wp, ""), "Org": (B.const(m, (rw["center"][0], rw["center"][1])), ""), "Dir": (B.const(m, (math.cos(h), math.sin(h))), ""),
               "Na": ns("return LWCToFloat(P).xy / 1900.0;", 100), "Nb": ns("float2 q = LWCToFloat(P).xy / 310.0; return float2(q.x * 0.8 + q.y * 0.6, q.y * 0.8 - q.x * 0.6);", 200),
               "Nk": ns("return LWCToFloat(P).yx / 760.0 + 0.37;", 300)}
        s = lambda i, tile, y: _sample(m, T["gc"], P(f"return float3(LWCToFloat(P).xy / {tile:.1f}, {i:.1f});", y, "FLOAT3"), y, True)      # noqa: E731
        ins["Ck"] = (_sample(m, T["cracks"], P("return LWCToFloat(P).xy / 1400.0;", 800), 800, False), "RGB")
        ins.update(extra(m, s, ns, wp, rw, h))
        c = B.custom_node(m, code, ins, {"R": "FLOAT1"}, -300)
        B.out(m, c, MP.MP_BASE_COLOR, "return")
        B.out(m, c, MP.MP_ROUGHNESS, "R")
        sl = 1.0 if name == "M_Runway" else 5.0
        n = _sample(m, T["gn"], P(f"return float3(LWCToFloat(P).xy / 300.0, {sl});", 900, "FLOAT3"), 900, False)
        # the meshes lie turned in the world, their textures do not: hardly visible in the fine grain, so tangent = world
        nn = B.hlsl(m, "float2 t = (N.rg * 2.0 - 1.0) * 0.7; return normalize(float3(t, 1.0));", {"N": (n, "RGB")})
        B.out(m, nn, MP.MP_NORMAL)
        B.out(m, B.const(m, 0.35), MP.MP_SPECULAR)
    return cached(name, (code, rw["center"], rw["heading_deg"], rw["length"], rw["width"], 4), make)


def runway_material(meta, numbers):
    def extra(m, s, ns, wp, rw, h):
        num = B.expr(m, unreal.MaterialExpressionTextureObject, -1000, 1000)
        num.set_editor_property("texture", numbers)
        num.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        c, sn = math.cos(h), math.sin(h)
        return {"Ca": (_join(m, s(1, 170.0, 500), 500), ""), "Cg": (s(4, 220.0, 600), "RGB"), "Num": (num, ""), "HalfL": (B.const(m, rw["length"] / 2), ""), "HalfW": (B.const(m, rw["width"] / 2), ""),
                "Ns": ns(f"float2 q = LWCToFloat(P).xy * 0.01; return float2(dot(q, float2({c:.5f}, {sn:.5f})) / 260.0, dot(q, float2({-sn:.5f}, {c:.5f})) / 33.0);", 700)}
    return _paved("M_Runway", RUNWAY, meta, extra)


def apron_material(meta):
    return _paved("M_Apron", APRON, meta, lambda m, s, ns, wp, rw, h: {"VA": (B.expr(m, unreal.MaterialExpressionVertexColor, -1000, 1000), "A"), "Cc": (s(5, 300.0, 500), "RGB"), "Nw": ns("return LWCToFloat(P).yx / 52000.0 + 0.11;", 600)})


# ------------------------------------------------------------------ meshes ---
def _import(path, dest, shapes=False):
    name = os.path.splitext(os.path.basename(path))[0]
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = path, dest
    t.automated = t.replace_existing = True
    t.save = False                                                  # saved once, with its LODs and materials
    o = unreal.FbxImportUI()
    o.import_materials = o.import_textures = o.import_as_skeletal = False
    d = o.static_mesh_import_data
    d.combine_meshes = True
    d.generate_lightmap_u_vs = False
    d.auto_generate_collision = shapes                              # without it the UCX_ shapes in the file are ignored too
    d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
    t.options = o
    B.AT.import_asset_tasks([t])
    return unreal.load_asset(f"{dest}/{name}")


def meshes(only=None):
    """{name: StaticMesh} of the whole kit; new or changed files are imported"""
    src = os.path.join(KIT, "mesh")
    info = json.load(open(os.path.join(src, "kit.json")))
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    res, held = {}, []
    mk = gl = None
    for name in sorted(info):
        if only and name not in only or name.startswith("person_"):
            continue
        files = [f for f in (os.path.join(src, *d, name + ".fbx") for d in ((), ("lod1",), ("lod2",))) if os.path.exists(f)]
        new, stamp, now = _stamp("mesh_" + name, files, ";2" if info[name].get("hulls") else "")
        mesh = unreal.load_asset(f"{DEST}/{name}") if EAL.does_asset_exist(f"{DEST}/{name}") else None
        mk, gl = mk or kit_material(), gl or glass_material()
        had = mesh
        if new or not mesh:
            if mesh:                                                # an older mesh keeps its settings otherwise
                for k in range(mesh.get_num_lods() - 1, 0, -1):
                    sme.remove_lods(mesh)
                    break
            mesh = _import(files[0], DEST, info[name].get("hulls", 0) > 0)
            if not mesh:
                B.log(f"kit: {name} was not imported")
                continue
            ns = mesh.get_editor_property("nanite_settings")
            if ns.enabled:
                ns.enabled = False
                mesh.set_editor_property("nanite_settings", ns)

            def settings(ms, lod=0):
                bs = sme.get_lod_build_settings(ms, lod)
                bs.set_editor_property("use_full_precision_u_vs", True)
                bs.set_editor_property("recompute_normals", False)
                bs.set_editor_property("generate_lightmap_u_vs", False)
                sme.set_lod_build_settings(ms, lod, bs)
            settings(mesh)
            for k, f in enumerate(files[1:], 1):
                low = _import(f, f"/Game/Flight/Kit/Tmp{k}")
                settings(low)
                if sme.set_lod_from_static_mesh(mesh, k, low, 0, True) != k:
                    B.log(f"kit: LOD {k} of {name} failed")
                EAL.delete_loaded_asset(low)
            if len(files) > 1:
                d = DIST["small" if name in SMALL else "large" if name in LARGE else "house"]
                sme.set_lod_screen_sizes(mesh, B.lod_screens(mesh, d))
            hulls = sme.get_convex_collision_count(mesh) + sme.get_simple_collision_count(mesh)
            if hulls != info[name].get("hulls", 0):
                B.log(f"kit: {name} has {hulls} collision shapes instead of {info[name].get('hulls', 0)}")
            body = mesh.get_editor_property("body_setup")
            if body:
                body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX if hulls else unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            if len(files) > 1 and name not in ("windsock", "runway_light", "pier", "pier_head"):
                mesh.set_editor_property("lod_for_collision", 1)
        dirty = bool(new or not had)
        for i, sm in enumerate(mesh.static_materials):
            want = gl if "Glass" in str(sm.material_slot_name) else mk
            if sm.material_interface != want:
                mesh.set_material(i, want)
                dirty = True
        if dirty:
            if EAL.save_loaded_asset(mesh):
                _done(stamp, now)
            else:
                held.append((name, mesh, stamp, now))
        res[name] = mesh
    import saving
    late = saving.save(*[h[1] for h in held])                       # held by another program
    for h in held:
        if h[1] not in late:
            _done(h[2], h[3])
    held = [h for h in held if h[1] in late]
    for h in held:
        B.log(f"kit: {h[0]} could not be saved (another editor holds the file?)")
    if not only or any(n.startswith("person_") for n in only):       # the people have their own textures
        import import_people
        res.update(import_people.meshes(only))
    B.log(f"kit: {len(res)} meshes")
    return res


def ground_decal(spawn, name, mat, x, y, z, yaw, along, lateral, depth=60.0, order=0):
    """box decal that looks down; along = metres in the direction of yaw, lateral = across it"""
    a = spawn(unreal.DecalActor, (x * 100, y * 100, z * 100), (-90.0, yaw, 0.0), name)
    d = a.decal
    d.set_editor_property("decal_size", unreal.Vector(depth * 100, lateral * 50, along * 50))
    d.set_decal_material(mat)
    d.set_editor_property("sort_order", order)
    d.set_editor_property("fade_screen_size", 0.0)
    return a
