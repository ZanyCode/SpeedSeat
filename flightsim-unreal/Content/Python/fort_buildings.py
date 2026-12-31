"""Buildings, harbour, bunker, submarine pen, silo and what there is to discover on Isla Tormenta (stage `buildings` of build_fort.py).

Models: Tools/build_fort_buildings.py -> /Game/Flight/Fort/Buildings; prints: Tools/make_fort_prints.py; places: Tools/fort_buildings_places.py.
The rooms below the ground are not lit by the engine (material M_FortIn: light worked out in Blender), so they look the same on
`Niedrig` with DirectX 11; they are drawn only near the player (cull distance) and lie in holes of the landscape.
"""
import hashlib
import importlib
import json
import math
import os
import sys

import unreal

import build_level as B
import kit

EAL, MEL, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
DEST = "/Game/Flight/Fort/Buildings"
SRC = os.path.join(B.TOOLS_OUT, "fort")
TOOLS = os.path.dirname(B.TOOLS_OUT)
sys.path.insert(0, TOOLS)
import fort_buildings_places as P  # noqa: E402

importlib.reload(P)
# metres at which a room is drawn, from the ball around it (0 inside); Niedrig takes 0.8 of it. What can be seen from outside through its
# opening (door, mouth, shaft) reaches far, else the opening shows the sea behind it; the others only have to cover the way to their door
INSIDE = {"bunker": 1500, "crewrooms": 60, "secret": 120, "tunnel": 420, "silo": 1500, "pen": 3000, "pen_stairs": 160}
LOD_DIST = {"small": (25.0, 80.0), "prop": (40.0, 150.0), "house": (70.0, 230.0), "large": (120.0, 380.0)}
SMALL = {"veg", "campfire", "stones", "planter", "signpost", "shade", "drums", "guardhouse", "barrier_post", "barrier_arm", "halt_sign", "guard_seat", "tool_cart", "step_ladder", "tray_table", "fence_sec", "flagpole", "flag", "goal", "scoreboard", "genset", "crates", "tyres"}
LARGE = {"hq", "fort_tower", "water_tower", "shelter_1", "shelter_2", "shelter_3", "shelter_4", "store", "workshop", "radome", "portal", "pen_portal", "silo_top", "crane_base", "crane_top", "mast"}
NO_SHADOW = {"turning", "aisle", "bays_5", "bays_4", "kerb", "camp_paths", "camp_ground", "paving", *INSIDE}


# ------------------------------------------------------------------ materials ---
def cached(name, recipe, make):
    full = f"{DEST}/Mat/{name}_{hashlib.md5(repr(recipe).encode()).hexdigest()[:10]}"
    m = unreal.load_asset(full) if EAL.does_asset_exist(full) else None
    if m:
        return m
    B._MAT_TARGET[0] = full
    try:
        m = B.new_material(full)
    finally:
        B._MAT_TARGET[0] = None
    make(m)
    B.finish(m)
    return m


_BALL = [0.0, 0.0, 0.0]                      # mirror ball of the disco in the world, metres (set by build)
MIRROR = """
float3 ball = 0; { float3 q = LWCToFloat(P) * 0.01 - Ball; float l2 = dot(q, q);                 // spots of the mirror ball: soft, on whatever stands there, wandering slowly
  if (l2 > 1.0 && l2 < 196.0) {
    float l = sqrt(l2); float3 d = q / l; float v = acos(clamp(d.z, -1.0, 1.0)) / 3.14159 * 15.0, row = floor(v), wide = sin((row + 0.5) / 15.0 * 3.14159), n = max(3.0, round(30.0 * wide));
    float u = frac(atan2(d.y, d.x) / 6.28318 + Time * 0.008) * n, id = floor(u); float3 h = frac(sin(float3(id * 12.99 + row * 78.23, id * 39.35 + row * 11.14, id * 73.16 + row * 52.24)) * 43758.5);
    float2 e = (float2(u - id, v - row) - 0.5 - (h.xy - 0.5) * 0.45) * float2(6.28318 * wide / n, 3.14159 / 15.0); float r = 0.022 + 0.022 * h.y;
    float2 rim = saturate((0.5 - abs(float2(u - id, v - row) - 0.5)) * 6.0); rim *= rim * (3.0 - 2.0 * rim);      // the glow ends inside its own cell
    ball = (h.z > 0.45 ? 1.0 : 0.0) * rim.x * rim.y * (exp(-dot(e, e) / (r * r)) + 0.07 * exp(-dot(e, e) / (r * r * 5.0))) * saturate(-dot(normalize(VN), d) * 3.0) * lerp(float3(1.0, 0.92, 0.80), h.x < 0.33 ? float3(1.0, 0.45, 0.62) : h.x < 0.66 ? float3(0.5, 0.7, 1.0) : float3(1.0, 0.82, 0.45), 0.6);
  } }
"""
IN_COL = MIRROR + """
float below = 1.0 - U2.y;                                                          // the import turns V upside down
float3 L = float3(U3.x, 1.0 - U3.y, U4.x); float sky = saturate(1.0 - U4.y);
float3 paint = VC.rgb * VC.rgb;
if (below > 6.5 && below < 7.5) return paint * U3.x * 3.18 + ball * 0.9;              // lamps
L += sky * float3(0.36, 0.42, 0.50) * lerp(1.0, 0.03, Night);
L *= pow(clamp(dot(L, 0.333) / 0.38, 0.12, 2.5), 0.28);                                     // dark corners darker, pools of light brighter
L += ball * 2.6;
float k = S - 20.0, up = saturate(abs(VN.z) * 2.5 - 1.2); float3 p = LWCToFloat(P) * 0.01;
float mix2 = smoothstep(0.42, 0.62, Na.r); if (k < 3.5) { C = lerp(C, C2, mix2 * (k < 1.5 ? 0.45 : 0.85)); }          // a second, larger look of the same surface in patches: no repeating stain
float hide = k > 11.5 && k < 12.5 ? 1.0 - 0.55 * smoothstep(0.7, 1.6, sin(p.x * 0.61 + 1.3 * sin(p.z * 0.9)) + sin(p.y * 0.47 + 1.7 * sin(p.z * 0.7 + p.x * 0.23))) : 0.0;      // sheets: rust only in some places, so that the pattern does not repeat
C.a = lerp(C.a, 1.0, hide); C.rgb = lerp(C.rgb, float3(0.74, 0.74, 0.74) * N.a, hide * saturate(1.0 - C.g / max(C.r, 0.01)) * 2.0 > 0.12 ? hide : 0.0);
float3 c = C.rgb * lerp(float3(1, 1, 1), paint, C.a) * lerp(0.80, 1.0, VC.a) * (0.93 + 0.14 * Na.r) * lerp(0.55, 1.0, N.a);
if (k > 1.5 && k < 3.5) {                                                                 // concrete: boards of the formwork, cut joints in floors, tie holes
  float3 an = abs(VN); bool fl = an.z > 0.6;
  float2 sz = fl ? float2(3.0, 3.0) : float2(2.5, 1.25), q = (fl ? p.xy : float2(an.x > an.y ? p.y : p.x, p.z)) / sz, w = fwidth(q) * sz + 1e-4;
  float2 e = (0.5 - abs(frac(q) - 0.5)) * sz; bool straight = fl || max(an.x, an.y) > 0.985;
  float2 id = floor(q); if (!straight) id.x = 0.0;
  float j = smoothstep(0.012 + w.y, 0.003, e.y) * saturate(0.03 / w.y); if (straight) j = max(j, smoothstep(0.012 + w.x, 0.003, e.x) * saturate(0.03 / w.x));
  float2 h = (abs(frac(q) - 0.5) - 0.28) * sz; float hole = (!fl && straight) ? smoothstep(0.030 + w.x, 0.018, length(h)) * saturate(0.03 / w.x) : 0.0;
  float hs = frac(sin(dot(id, float2(12.99, 78.23))) * 43758.5);                            // no two panels alike: some new and pale, some old and damp
  c *= (0.93 + 0.12 * hs) * (1.0 - 0.55 * max(j, hole)); c *= hs > 0.90 ? float3(1.05, 1.045, 1.02) : hs < 0.10 ? float3(0.90, 0.93, 0.93) : float3(1, 1, 1);
  if (!fl) {                                                                                // water that came through the joints and ran down, mud at the foot
    float a = p.x + p.y * 0.83, run_ = smoothstep(1.15, 1.75, sin(a * 1.31) + sin(a * 3.7 + 1.0) * 0.6 + (Na.r - 0.5) * 1.4) * (0.45 + 0.55 * frac(q.y));
    c *= lerp(float3(1, 1, 1), float3(0.55, 0.52, 0.46), run_ * 0.75);
  }
}
float hh = p.z - 60.0;
if (k < 1.5 && up < 0.5 && hh > 0.0 && hh < 2.95) {                                       // painted walls of the crew rooms: mud from mops and boots at the foot, rubbed by chairs and beds, yellow under the ceiling
  float a = p.x + p.y * 0.83; float2 q = float2(a * 1.3 + floor(hh * 13.0) * 0.37, hh * 13.0), id = floor(q), f_ = frac(q);
  float hs = frac(sin(dot(id, float2(12.99, 78.23))) * 43758.5), at = smoothstep(0.06, 0.20, hh) * smoothstep(1.15, 0.75, hh);
  float rub = step(0.80, hs) * at * smoothstep(0.0, 0.25, f_.x) * smoothstep(1.0, 0.5, f_.x) * smoothstep(0.36, 0.12, abs(f_.y - 0.5 + 0.15 * sin(a * 9.0)));
  c *= lerp(float3(0.60, 0.53, 0.43), float3(1, 1, 1), smoothstep(0.08, 0.35 + 0.45 * Na.r, hh)) * (1.0 - 0.38 * rub);
  c *= lerp(float3(1, 1, 1), float3(0.88, 0.82, 0.70), smoothstep(2.1, 2.9, hh + 0.5 * (Na.r - 0.5)));
}
if (k > 8.5 && k < 9.5) {                                                                 // cloth: the weave catches the light, rubbed spots
  c *= (0.86 + 0.28 * Na.r) * (0.90 + 0.20 * frac(dot(floor(p.xy * 160.0), float2(0.5, 0.5))) * saturate(0.02 / max(fwidth(p.x) + fwidth(p.y), 1e-5)));
}
float2 n = N.rg * 2.0 - 1.0; float rough = N.b;
float3 V = normalize(LWCToFloat(Cam) - LWCToFloat(P)), T0 = up > 0.5 ? float3(1, 0, 0) : normalize(cross(float3(0, 0, 1), VN)), B0 = up > 0.5 ? float3(0, 1, 0) : float3(0, 0, 1);
float3 M = normalize(VN + (T0 * n.x + B0 * n.y) * 0.9);
c *= up > 0.5 ? 1.0 + n.x * 0.55 + n.y * 0.35 : 1.0 + n.y * 0.75 + n.x * 0.25;              // relief: the lamps hang above
float3 r = reflect(-V, M); float F = 0.04 + 0.96 * pow(1.0 - saturate(dot(V, M)), 5.0), g = saturate(1.0 - rough);
float lamp = smoothstep(0.35, 0.98, r.z) * g * g * 2.2 + 0.35 * g;                             // sheen of the ceiling lamps and of the bright walls
if (k > 9.5 && k < 10.5) {                                                                // blown-up skin: mirrors the rows of lamps as bright streaks
  float2 e = p.xy + r.xy / max(r.z, 0.08) * 6.0; e = (frac(e / float2(8.0, 6.0)) - 0.5) * float2(8.0, 6.0);
  lamp = lamp * 0.8 + step(0.0, r.z) * (exp(-e.x * e.x / 1.6 - e.y * e.y / 0.10) * 9.0 + exp(-dot(e, e) / 3.0) * 1.2) * saturate(1.3 - rough * 2.0); F += 0.05;
}
return (c * L + F * lamp * dot(L, 0.333) * 1.6 * (up > 0.5 && VN.z < 0.0 ? 0.0 : 1.0)) * 3.18 * Level;
"""
PRINT_COL = """
if (1.0 - U2.y > 6.5 && 1.0 - U2.y < 7.5) return T.rgb * U3.x * 3.18;                 // screens
float3 L = float3(U3.x, 1.0 - U3.y, U4.x) + saturate(1.0 - U4.y) * float3(0.36, 0.42, 0.50) * lerp(1.0, 0.03, Night);
L *= pow(clamp(dot(L, 0.333) / 0.38, 0.12, 2.5), 0.28);
return T.rgb * L * 3.18 * Level;
"""
LEVEL = 1.0


def _night(m):
    return B.night_param(m, -1500, 1500, "Night"), ""


def _unlit(m):
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)


_S = {}


def surfaces():
    """the texture array of Tools/make_fort_surfaces.py, with the noise of the kit"""
    if not _S:
        keep = kit.KIT, kit.HOME
        kit.KIT, kit.HOME = os.path.join(SRC, "surf"), f"{DEST}/Textures"
        try:
            _S.update(fc=kit._array("TA_FortSurf_C", "S", "_C", True), fn=kit._array("TA_FortSurf_N", "S", "_N", False))
        finally:
            kit.KIT, kit.HOME = keep
        _S["noise"] = kit.textures()["noise"]
    return _S


SKIN_COL = """
float k = round(U1.x) - 20.0, a = Na.r, b = Nb.r;
float3 paint = VC.rgb * VC.rgb, c = C.rgb * lerp(float3(1, 1, 1), paint, C.a) * lerp(0.6, 1.0, N.a);
float wet = U2.x < 49.0 ? 1.0 : 0.0;
float mix2 = smoothstep(0.42, 0.62, a); if (k < 3.5) { C = lerp(C, C2, mix2 * 0.85); c = C.rgb * lerp(float3(1, 1, 1), paint, C.a) * lerp(0.6, 1.0, N.a); }          // a second, larger look of the same surface in patches: no repeating stain
if (k < 1.5) {                                                                                // render: water runs down from the eaves, mud splashes up from the ground
  float eave = 1.0 - U2.y, run_ = smoothstep(0.52, 0.78, V.r) * smoothstep(1.9, 0.0, eave);
  c *= (0.90 + 0.20 * a) * (1.0 - 0.42 * run_) * (1.0 - 0.22 * smoothstep(0.35, 0.0, eave));
  c = lerp(c, float3(0.24, 0.185, 0.12), 0.50 * wet * smoothstep(0.55, 0.0, U2.x + (b - 0.5) * 0.7));
}
if (k > 7.5 && k < 8.5) {                                                                    // canvas: bleached by the sun, stained by rain, dusty at the foot
  c *= 0.84 + 0.34 * a; c = lerp(c, dot(c, 0.333).xxx * float3(1.18, 1.08, 0.88), 0.35 * smoothstep(0.4, 0.8, b));
  c = lerp(c, float3(0.21, 0.165, 0.11), 0.55 * wet * smoothstep(0.55, 0.0, U2.x + (b - 0.5) * 0.5));
}
if (k > 1.5 && k < 3.5) {                                                                    // concrete: boards, joints, tie holes, rust below some of them, water from above
  float3 n0 = normalize(VN), an = abs(n0), p = LWCToFloat(P) * 0.01; bool fl = an.z > 0.6;
  float2 sz = fl ? float2(3.5, 3.5) : float2(2.5, 1.25), q = (fl ? p.xy : float2(an.x > an.y ? p.y : p.x, p.z)) / sz, w = fwidth(q) * sz + 1e-4;
  bool st = fl ? k > 2.5 : max(an.x, an.y) > 0.985; float2 id = floor(q); if (!st) id.x = 0.0;
  float2 e = (0.5 - abs(frac(q) - 0.5)) * sz; bool line_ = fl ? st : true;
  float j = line_ ? smoothstep(0.014 + w.y, 0.004, e.y) * saturate(0.03 / w.y) : 0.0; if (st) j = max(j, smoothstep(0.014 + w.x, 0.004, e.x) * saturate(0.03 / w.x));
  float2 h = (frac(q) - 0.5) * sz; h.x = abs(h.x) - 0.28 * sz.x; float hy = abs(h.y) - 0.28 * sz.y;
  float hole = !fl && st ? smoothstep(0.032 + w.x, 0.018, length(float2(h.x, hy))) * saturate(0.03 / w.x) : 0.0;
  float rnd = frac(sin(dot(id + step(0.0, frac(q.x) - 0.5) * 7.0, float2(12.99, 78.23))) * 43758.5);
  float run = !fl && st && rnd > 0.62 ? smoothstep(0.045, 0.0, abs(h.x + 0.01 * sin(p.z * 23.0))) * smoothstep(-0.95, -0.35, h.y - 0.35) * step(h.y, 0.36) * (0.35 + 0.65 * b) : 0.0;
  c *= (0.90 + 0.20 * frac(rnd * 7.3)) * (0.86 + 0.30 * a) * (1.0 - 0.60 * max(j, hole));
  c = lerp(c, float3(0.20, 0.085, 0.030), 0.55 * run);
  if (!fl) c *= 1.0 - 0.38 * smoothstep(0.55, 0.85, V.r) * (0.5 + 0.5 * b);                    // dark tracks of rain
  else c = lerp(c, float3(0.055, 0.050, 0.045), 0.45 * smoothstep(0.66, 0.80, a * 0.6 + b * 0.4));          // spilled things
}
R = N.b; Nrm = float3((N.rg * 2.0 - 1.0) * float2(1.0, 1.0), 1.0);
if (k > 9.5 && k < 10.5) R = N.b * 0.8;                                                    // the skin of the inflatables shines
A = lerp(0.55, 1.0, VC.a); c *= lerp(0.75, 1.0, VC.a);
return c;
"""


def skin_material():
    """the surfaces of the rooms in the open, lit by the engine: canvas, concrete, rubber"""
    T = surfaces()

    def make(m):
        U = [kit._uv(m, i, 100 * i) for i in range(3)]
        uvs = B.hlsl(m, "return float3(U0, max(round(U1.x) - 20.0, 0.0));", {"U0": U[0], "U1": U[1]}, x=-1100)
        wp = B.expr(m, unreal.MaterialExpressionWorldPosition, -1500, 700)
        q = lambda d, y: (kit._sample(m, T["noise"], B.hlsl(m, f"float3 p = LWCToFloat(P) * 0.01; return float2(p.x + p.y * 0.83, p.z * 1.4 + p.y * 0.3) / {d};", {"P": wp}, "FLOAT2", -1100, y), y, False), "R")      # noqa: E731
        va = B.expr(m, unreal.MaterialExpressionAppendVector, -1300, 500)
        vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1500, 500)
        MEL.connect_material_expressions(vc, "", va, "A")
        MEL.connect_material_expressions(vc, "A", va, "B")
        uv2 = B.hlsl(m, "return float3(U0 * float2(0.43, 0.61) + 0.37, max(round(U1.x) - 20.0, 0.0));", {"U0": U[0], "U1": U[1]}, x=-1100, y=1400)
        c = B.custom_node(m, SKIN_COL, {"C": (kit._join(m, kit._sample(m, T["fc"], uvs, 0, True), 0), ""), "N": (kit._join(m, kit._sample(m, T["fn"], uvs, 200, False), 200), ""), "Na": q(5.0, 400), "Nb": q(1.1, 900), "C2": (kit._join(m, kit._sample(m, T["fc"], uv2, 1400, True), 1400), ""),
                                        "V": (kit._sample(m, T["noise"], B.hlsl(m, "float3 p = LWCToFloat(P) * 0.01; return float2((p.x + p.y) / 2.3, p.z / 26.0);", {"P": wp}, "FLOAT2", -1100, 1200), 1200, False), "R"),
                                        "VN": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, -1500, 900), ""), "P": (wp, ""), "VC": (va, ""), "U1": (U[1], ""), "U2": (U[2], "")}, {"R": "FLOAT1", "A": "FLOAT1", "Nrm": "FLOAT3"})
        B.out(m, c, MP.MP_BASE_COLOR, "return")
        B.out(m, c, MP.MP_ROUGHNESS, "R")
        B.out(m, c, MP.MP_AMBIENT_OCCLUSION, "A")
        B.out(m, c, MP.MP_NORMAL, "Nrm")
        B.out(m, B.const(m, 0.4), MP.MP_SPECULAR)
        B.out(m, kit.shade_bounce(m, (c, "return"), (c, "A")), MP.MP_EMISSIVE_COLOR)
    return cached("M_FortSkin", (SKIN_COL, kit.BOUNCE, 2), make)


PANE_SKY = """
float3 n = normalize(N + 0.035 * float3(sin(P.y * 0.021 + P.z * 0.013), sin(P.x * 0.017), sin(P.x * 0.011 + P.y * 0.019) * 0.6)), v = normalize(V), r = reflect(-v, n);          // panes are never quite even
float F = 0.115 + 0.885 * pow(1.0 - saturate(dot(n, v)), 3.2);
float3 sky = lerp(float3(0.62, 0.70, 0.76), float3(0.15, 0.32, 0.62), saturate(r.z * 1.6));
sky = lerp(sky, float3(0.95, 0.95, 0.93), 0.16 * smoothstep(0.25, 1.0, 0.5 + 0.25 * sin(r.x * 7.0 + r.z * 9.0) + 0.25 * sin(r.y * 9.0 - r.z * 5.0 + 1.0)));      // clouds
sky *= 0.62;                                                                              // panes with dust on them: the sky in them stays behind the curtains
float tree = 0.10 + 0.05 * sin(atan2(r.y, r.x) * 23.0) + 0.03 * sin(atan2(r.y, r.x) * 71.0);
sky = lerp(float3(0.035, 0.050, 0.025), sky, smoothstep(tree - 0.06, tree + 0.10, r.z));
return E + sky * F * 1.5 * (1.0 - 0.97 * Night);
"""

PANE_IN = """
float3 n = normalize(N), v = normalize(V); float h = 1.0 - UV.y, r = frac(U1.x * 7.13 + PR * 5.7), q = frac(r * 13.7);
bool car = U1.x > 2.5, plain = U1.x > 2.1;
if (car) { E = 0; return lerp(float3(0.014, 0.017, 0.018), float3(0.10, 0.135, 0.16), saturate(h * h * 0.9)); }
float2 t = float2(dot(v.xy, float2(-n.y, n.x)), v.z) / max(dot(n, v), 0.18);               // what hangs 12 cm behind the glass moves a little against the frame
float2 p = float2(UV.x, h) + t * float2(0.10, -0.08);
float fold = 0.70 + 0.30 * sin(p.x * 61.0 + r * 20.0 + 1.5 * sin(p.y * 3.0 + r * 9.0));
float w = r < 0.22 ? 0.0 : (q < 0.30 ? 0.52 : 0.14 + 0.16 * frac(r * 29.3));
float cur = plain ? 0.0 : smoothstep(w + 0.012, w - 0.012, min(p.x, 1.0 - p.x) + 0.02 * sin(p.y * 5.0));
float down = plain ? 0.25 + 0.55 * frac(r * 31.0) : 0.0, slat = frac(p.y * 17.0);           // office, hall, tower: blind let down to its own height
float blind = step(1.0 - down, p.y);
float3 cloth = q < 0.45 ? float3(0.34, 0.31, 0.23) : (q < 0.75 ? float3(0.13, 0.16, 0.09) : float3(0.25, 0.10, 0.07));
float depth = saturate(0.35 + 0.65 * p.y);
float3 room = float3(0.016, 0.015, 0.012) * depth;                                          // by day a room is a dark hole, with a pale sill below
room = lerp(room, float3(0.060, 0.054, 0.042), smoothstep(0.075, 0.055, p.y));
float3 c = lerp(room, cloth * fold * 0.42, cur);
c = lerp(c, float3(0.40, 0.39, 0.33) * lerp(0.35, 0.80, smoothstep(0.0, 0.55, slat)), blind);
float lit = step(0.16, frac(r * 3.1));
float3 warm = q < 0.62 ? float3(30.0, 16.0, 5.5) : (q < 0.88 ? float3(20.0, 8.0, 1.8) : float3(13.0, 12.0, 8.5));
float glow = 0.13 + 0.55 * exp(-dot((p - float2(0.5 + 0.3 * (q - 0.5), 0.80)) * float2(1.0, 1.4), (p - float2(0.5 + 0.3 * (q - 0.5), 0.80)) * float2(1.0, 1.4)) / 0.10);
E = Lamps * lit * warm * (0.40 + 1.05 * frac(r * 51.7) * frac(r * 51.7)) * (0.55 + 0.45 * h) * lerp(glow, 0.22 * fold * (0.6 + 1.2 * cloth), max(cur, blind));
return c;
"""


def pane_material():
    """window glass of the main island (room and curtains behind it) with the sky, clouds and trees in it, for every graphics setting"""
    def make(m):
        pr = B.expr(m, unreal.MaterialExpressionPerInstanceRandom, -1200, 300)
        nv = {"N": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, -1200, 500), ""), "V": (B.expr(m, unreal.MaterialExpressionCameraVectorWS, -1200, 600), "")}
        c = B.custom_node(m, PANE_IN, {"UV": (kit._uv(m, 0), ""), "U1": (kit._uv(m, 1, 100), ""), "PR": (pr, ""), "Lamps": (B.night_param(m, -1200, 400, "Lamps"), ""), **nv}, {"E": "FLOAT3"})
        wp = B.hlsl(m, "return LWCToFloat(W);", {"W": B.expr(m, unreal.MaterialExpressionWorldPosition, -1400, 700)}, x=-1200, y=700)
        e = B.hlsl(m, PANE_SKY, {"E": (c, "E"), **nv, "P": wp, "Night": _night(m)}, x=-200, y=300)
        B.out(m, c, MP.MP_BASE_COLOR, "return")
        B.out(m, e, MP.MP_EMISSIVE_COLOR)
        B.out(m, B.const(m, 0.35), MP.MP_ROUGHNESS)
    return cached("M_FortPane", (PANE_IN, PANE_SKY, 3), make)


def inside_material():
    T = surfaces()

    def make(m):
        _unlit(m)
        U = [kit._uv(m, i, 100 * i) for i in range(5)]
        uvs = B.hlsl(m, "return float3(U0, max(round(U1.x) - 20.0, 0.0));", {"U0": U[0], "U1": U[1]}, x=-1100)
        wp = B.expr(m, unreal.MaterialExpressionWorldPosition, -1500, 700)
        na = B.hlsl(m, "float3 p = LWCToFloat(P) * 0.01; return (abs(VN.z) > 0.6 ? p.xy : float2(p.x + p.y * 0.83, p.z * 1.4 + p.y * 0.3)) / 7.0;", {"P": wp, "VN": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, -1500, 850), "")}, "FLOAT2", -1100, 300)
        vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1500, 500)
        va = B.expr(m, unreal.MaterialExpressionAppendVector, -1300, 500)
        MEL.connect_material_expressions(vc, "", va, "A")
        MEL.connect_material_expressions(vc, "A", va, "B")
        vec = B.expr(m, unreal.MaterialExpressionConstant3Vector, -1500, 1700)
        vec.set_editor_property("constant", unreal.LinearColor(*_BALL, 0.0))
        uv2 = B.hlsl(m, "return float3(U0.yx * 0.43 + 0.37, max(round(U1.x) - 20.0, 0.0));", {"U0": U[0], "U1": U[1]}, x=-1100, y=1400)
        c = B.hlsl(m, IN_COL, {"C2": (kit._join(m, kit._sample(m, T["fc"], uv2, 1400, True), 1400), ""), "C": (kit._join(m, kit._sample(m, T["fc"], uvs, 0, True), 0), ""), "N": (kit._join(m, kit._sample(m, T["fn"], uvs, 200, False), 200), ""), "Na": (kit._sample(m, T["noise"], na, 400, False), "R"), "Cam": B.expr(m, unreal.MaterialExpressionCameraPositionWS, -1500, 1100),
                               "S": B.hlsl(m, "return round(U1.x);", {"U1": U[1]}, "FLOAT1", -1100, 180), "P": wp, "VN": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, -1500, 950), ""), "VC": va, "U2": U[2], "U3": U[3], "U4": U[4], "Night": _night(m), "Level": B.const(m, LEVEL), "Time": (B.expr(m, unreal.MaterialExpressionTime, -1500, 1600), ""),
                               "Ball": (vec, "")})
        B.out(m, c, MP.MP_EMISSIVE_COLOR)
    return cached("M_FortIn", (IN_COL, LEVEL, 7, tuple(round(v, 2) for v in _BALL)), make)


def _print_tex(name, srgb=True):
    """own folder: B.tex of build_fort.py puts everything called T_Fort* to the terrain"""
    f = os.path.join(SRC, name + ".png")
    new, stamp, now = kit._stamp("fort_" + name, [f])
    path = f"{DEST}/Textures/{name}"
    if new or not EAL.does_asset_exist(path):
        B.import_files([f], f"{DEST}/Textures", replace=True)
        t = unreal.load_asset(path)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
        t.set_editor_property("srgb", srgb)
        EAL.save_loaded_asset(t)
        kit._done(stamp, now)
    t = unreal.load_asset(path)
    if not t.get_editor_property("never_stream"):              # its UVs are not UV0 (metres), by which the engine would choose the size
        t.set_editor_property("never_stream", True)
        EAL.save_loaded_asset(t)
    return t


def print_material(inside=False):
    t = _print_tex("T_FortPrints")

    def make(m):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("opacity_mask_clip_value", 0.45)
        s = kit._sample(m, t, kit._uv(m, 0), 0, True)
        B.out(m, s, MP.MP_OPACITY_MASK, "A")
        if inside:
            _unlit(m)
            c = B.hlsl(m, PRINT_COL, {"T": (s, "RGB"), "U2": kit._uv(m, 2, 200), "U3": kit._uv(m, 3, 300), "U4": kit._uv(m, 4, 400), "Night": _night(m), "Level": B.const(m, LEVEL)})
            B.out(m, c, MP.MP_EMISSIVE_COLOR)
            return
        B.out(m, B.hlsl(m, "return T.rgb * 0.88;", {"T": (s, "RGB")}), MP.MP_BASE_COLOR)
        B.out(m, B.const(m, 0.62), MP.MP_ROUGHNESS)
        B.out(m, B.const(m, 0.35), MP.MP_SPECULAR)
    return cached("M_FortPrintIn" if inside else "M_FortPrint", (PRINT_COL, LEVEL, inside, 3), make)


MESH_A = """
float w = max(fwidth(U.x), fwidth(U.y)) + 1e-4, a;
float ign = frac(52.9829189 * frac(dot(Pix, float2(0.06711056, 0.00583715))));
if (K < 0.5) {                                                                        // wire mesh, 6 cm, wire 3.5 mm
  float2 q = float2(U.x + U.y, U.x - U.y) / 0.085; float2 d = (0.5 - abs(frac(q) - 0.5)) * 0.085;
  float l = min(d.x, d.y); a = smoothstep(0.0035 + w, 0.0018, l);
  a = lerp(a, 0.20, saturate(w / 0.022 - 0.25));
} else if (K < 1.5) {                                                                 // coil of tape from afar
  float x = U.x / 0.5; a = smoothstep(0.02 + w, 0.0, abs(abs(sin(x * 6.283)) * 0.23 - abs(U.y - 0.25))); a = lerp(a, 0.22, saturate(w / 0.05 - 0.3));
} else {                                                                               // camouflage net: leaves of cloth
  float2 q = U / 0.16; float2 id = floor(q); float h = frac(sin(dot(id, float2(12.99, 78.23))) * 43758.5), h2 = frac(h * 73.1);
  float2 g = frac(q) - 0.5; float an = h * 6.28; g = float2(g.x * cos(an) - g.y * sin(an), g.x * sin(an) + g.y * cos(an));
  a = step(length(g * float2(1.0, 0.62)), 0.36 + 0.16 * h2) * step(0.16, h2) ; a = lerp(a, 0.62, saturate(w / 0.10 - 0.4));
}
return a > ign * 0.98 + 0.01 ? 1.0 : 0.0;
"""


def mesh_material():
    def make(m):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        u, k = kit._uv(m, 0), B.hlsl(m, "return round(U1.x);", {"U1": kit._uv(m, 1, 100)}, "FLOAT1", -1100, 100)
        sp = B.expr(m, unreal.MaterialExpressionScreenPosition, -1500, 300)
        pix = B.hlsl(m, "return SP * View.ViewSizeAndInvSize.xy;", {"SP": (sp, "ViewportUV")}, "FLOAT2", -1100, 300)
        B.out(m, B.hlsl(m, MESH_A, {"U": u, "K": k, "Pix": pix}, "FLOAT1"), MP.MP_OPACITY_MASK)
        B.out(m, B.hlsl(m, """if (K < 1.5) { float w = max(fwidth(U.x), fwidth(U.y)); return lerp(float3(0.30, 0.31, 0.31), float3(0.105, 0.110, 0.095), saturate(w / 0.022 - 0.2)); }          // from afar the wire is only a veil: bright dots would sparkle
float2 id = floor(U / 0.16); float h = frac(sin(dot(floor(id / 5.0 + 0.3 * sin(id.yx)), float2(39.3, 11.1))) * 43758.5);
return h < 0.4 ? float3(0.085, 0.105, 0.040) : (h < 0.75 ? float3(0.135, 0.125, 0.060) : float3(0.200, 0.155, 0.090));""", {"U": u, "K": k}, x=-500, y=300), MP.MP_BASE_COLOR)
        B.out(m, B.const(m, 0.75), MP.MP_ROUGHNESS)
        B.out(m, B.const(m, 0.3), MP.MP_SPECULAR)
    return cached("M_FortMesh", (MESH_A, 4), make)


GROUND_IN = {"Cg": 4, "Ce": 2, "Cs": 0}
# the used ground as build_fort.py lays it (USED there): kept in step by hand; Bs = T_FortBase, Cm = colour map, Gr = its gravel, W = world position in metres
PLACE_COL = """
float2 wa = abs(W - float2(2260.0, 11060.0)) - 45.0, wb = abs(W - float2(2320.0, 11620.0)) - 30.0;
float4 Bp = lerp(Bs, float4(0.35, 0.65, 0.14, 0.12), smoothstep(2.0, -3.0, min(max(wa.x, wa.y), max(wb.x, wb.y)) + (k - 0.45) * 12.0));
float3 g1 = Gr.rgb / max(Gm.rgb, 0.01); float gl = dot(g1, float3(0.30, 0.59, 0.11)), yard = max(Bp.r, Bp.g);
float3 gv = clamp(g1, 0.35, 1.9);
float3 open_ = Cm.rgb * float3(0.95, 0.86, 0.89) * lerp(0.80, 1.15, f) * lerp(1.0.xxx, gv, 0.35);          // outside the used ground: the colour map of the island
float3 soil = lerp(float3(0.300, 0.213, 0.130), float3(0.244, 0.172, 0.103), smoothstep(0.30, 0.65, k)) * lerp(1.0.xxx, clamp(gv, 0.5, 1.5), 0.55);
float3 stone = lerp(float3(0.315, 0.233, 0.138), float3(0.265, 0.194, 0.112), smoothstep(0.30, 0.65, k)) * gv;
float3 used = lerp(soil, stone, smoothstep(0.30, 0.70, Bp.r + (gl - 1.0) * 0.4));
used = lerp(used, float3(0.145, 0.127, 0.061) * clamp(gv, 0.6, 1.4), smoothstep(0.12, 0.34, Bp.a) * 0.5);
float3 place = lerp(open_, used, smoothstep(0.30, 0.62, yard + (gl - 1.0) * 0.2));
"""
EARTH_COL = """
float3 n = normalize(VN); float f = Nb.r, k = Na.r;
""" + PLACE_COL + """
float3 e = Ce.rgb * 0.95, s = Cg.rgb * 0.75, c;
float grass = smoothstep(0.12, 0.70, k * 0.45 + f * 0.40 + (n.z - 0.6) * 0.5);
float3 g = lerp(float3(0.115, 0.115, 0.045), float3(0.235, 0.190, 0.105), smoothstep(0.35, 0.7, f * 0.5 + k * 0.5)) * (0.55 + 0.9 * dot(Cg.rgb, 0.5));      // dry island grass
c = lerp(lerp(e, s, 0.35), g, grass * 0.62);
float foot = smoothstep(0.75, 0.15, Va + (f - 0.5) * 0.55 + (k - 0.5) * 0.35 + (gl - 1.0) * 0.10);
c = lerp(c, c * 0.22 + place * 0.84, 0.80);                                                          // the bank is the soil of the place, only drier
c = lerp(c, place, foot);
c = lerp(c, c * float3(0.80, 0.84, 0.70), smoothstep(0.55, 0.75, f) * (1.0 - foot) * 0.6);          // damp and moss in patches
R = 0.95;
return c;
"""
YARD_COL = """
float kind = round(1.0 - U3.y), a = saturate(U3.x), f = Nb.r, k = Na.r;
float t = a + (k - 0.5) * 0.45 + (f - 0.5) * 0.45, dn = InterleavedGradientNoise(Parameters.SvPosition.xy, View.StateFrameIndexMod8);          // soft edges: the temporal filter smooths the dither
""" + PLACE_COL + """
O = kind > 0.5 && kind < 1.5 ? step(0.30, a) * step(0.34, f * 0.6 + k * 0.4) : step(dn + 0.01, smoothstep(0.22, 0.85, t + (gl - 1.0) * 0.12));
R = 0.94;
if (kind > 0.5 && kind < 1.5) return float3(0.62, 0.61, 0.57);                          // chalk
float3 gr = lerp(dot(Cg.rgb, 0.333), Cg.rgb, 0.6) * float3(1.20, 1.10, 0.92) * (0.80 + 0.35 * k), ea = lerp(Ce.rgb, Cs.rgb * float3(0.62, 0.52, 0.38), 0.45) * (0.72 + 0.35 * f);
if (kind > 3.5) return place * lerp(0.97, 1.05, f);                                              // drifted sand and soil: the ground of the place
if (kind > 2.5) { R = lerp(0.80, 0.45, smoothstep(0.7, 1.1, t)); return ea * lerp(0.74, 0.20, smoothstep(0.70, 1.25, t)); }          // oil, soaked in
return kind > 1.5 ? lerp(ea * lerp(0.86, 0.60, smoothstep(0.45, 1.05, t)), place * lerp(0.88, 0.72, smoothstep(0.45, 1.05, t)), 0.75) : lerp(gr, ea, smoothstep(0.42, 0.66, k * 0.75 + f * 0.25) * 0.75);
"""


def _ground(m, code, extra, outs):
    T = kit.textures()
    wp = B.expr(m, unreal.MaterialExpressionWorldPosition, -1600, 0)
    q = lambda c, y, kind="FLOAT2": B.hlsl(m, c, {"P": wp}, kind, -1300, y)      # noqa: E731
    ins = {n: (kit._sample(m, T["gc"], q(f"return float3(LWCToFloat(P).xy / {tile:.1f}, {i:.1f});", 100 * i, "FLOAT3"), 100 * i, True), "RGB") for n, i, tile in (("Cg", 4, 210.0), ("Ce", 2, 260.0), ("Cs", 0, 240.0))}
    ins["Na"] = (kit._sample(m, T["noise"], q("return LWCToFloat(P).xy / 900.0;", 700), 700, False), "R")
    ins["Nb"] = (kit._sample(m, T["noise"], q("float2 p = LWCToFloat(P).xy / 190.0; return float2(p.x * 0.8 + p.y * 0.6, p.y * 0.8 - p.x * 0.6);", 800), 800, False), "R")
    ins.update(extra)
    c = B.custom_node(m, code, ins, outs)
    B.out(m, c, MP.MP_BASE_COLOR, "return")
    B.out(m, c, MP.MP_ROUGHNESS, "R")
    B.out(m, B.const(m, 0.25), MP.MP_SPECULAR)
    return c


def _place(m):
    """what the ground of the island is at this spot: used ground (T_FortBase) and colour map"""
    wp = B.expr(m, unreal.MaterialExpressionWorldPosition, -1600, 1100)
    base = kit._sample(m, unreal.load_asset("/Game/Flight/Fort/Terrain/T_FortBase"), B.hlsl(m, "return saturate((LWCToFloat(P).xy * 0.01 - float2(500.0, 10400.0)) / 1600.0);", {"P": wp}, "FLOAT2", -1300, 1100), 1100, False)
    cmap = kit._sample(m, unreal.load_asset("/Game/Flight/Fort/Terrain/T_FortColor"), B.hlsl(m, "return (LWCToFloat(P).xy - float2(-102000.0, 848000.0)) / 504000.0;", {"P": wp}, "FLOAT2", -1300, 1500), 1500, True)
    grav = kit._sample(m, unreal.load_asset("/Game/Fab/Megascans/Surfaces/Gravel_Ground_ufmpcers/Medium/ufmpcers_tier_2/Textures/T_ufmpcers_2K_B"), B.hlsl(m, "return LWCToFloat(P).xy / 260.0;", {"P": wp}, "FLOAT2", -1300, 1300), 1300, True)
    mean = kit._sample(m, grav.get_editor_property("texture"), B.hlsl(m, "return LWCToFloat(P).xy / 260.0;", {"P": wp}, "FLOAT2", -1300, 1900), 1900, True)          # its mean colour, from the smallest mip
    mean.set_editor_property("mip_value_mode", unreal.TextureMipValueMode.TMVM_MIP_LEVEL)
    mean.set_editor_property("const_mip_value", 14)
    return {"Bs": (base, "RGBA"), "Cm": (cmap, "RGB"), "Gr": (grav, "RGB"), "Gm": (mean, "RGB"), "W": (B.hlsl(m, "return LWCToFloat(P).xy * 0.01;", {"P": wp}, "FLOAT2", -1300, 1700), "")}


def earth_material():
    def make(m):
        _ground(m, EARTH_COL, {"VN": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, -1000, 900), ""), **_place(m), "Va": (B.expr(m, unreal.MaterialExpressionVertexColor, -1000, 1000), "A")}, {"R": "FLOAT1"})
    return cached("M_FortEarth", (EARTH_COL, 10), make)


def yard_material():
    def make(m):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        c = _ground(m, YARD_COL, {"U3": (kit._uv(m, 3, 900), ""), **_place(m)}, {"R": "FLOAT1", "O": "FLOAT1"})
        B.out(m, c, MP.MP_OPACITY_MASK, "O")
    return cached("M_FortYard", (YARD_COL, 9), make)


def _pave_code():
    """the concrete of the main airfield, with the lines of this one. a = metres along the runway from its middle, l = to the south"""
    A = kit.APRON
    head = A[:A.index("// oil and fuel where the aircraft stand")]
    oil = A[A.index("{ float2 oc = float2(a, l) / 11.0"):A.index("float tw = 0.13")]
    tail = """
float y = 99.0;
#define SEG(x0, y0, x1, y1) { float2 b = float2((x1) - (x0), (y1) - (y0)), g = float2(a - (x0), l - (y0)); y = min(y, length(g - b * saturate(dot(g, b) / dot(b, b)))); }
#define ARC(cx, cy, sx, sy, r) { float2 g = float2((a - (cx)) * (sx), (l - (cy)) * (sy)); if (g.x > 0.0 && g.y > 0.0) y = min(y, abs(length(g) - (r))); }
static const float ST[3] = {30.0, 180.0, 320.0}, SH[4] = {505.0, 560.0, 615.0, 670.0};
SEG(100.0, -13.0, 100.0, -80.0) ARC(112.0, -80.0, -1.0, -1.0, 12.0) ARC(88.0, -80.0, 1.0, -1.0, 12.0) SEG(-28.0, -92.0, 385.0, -92.0)
for (int i = 0; i < 3; i++) { SEG(ST[i], -92.0, ST[i], -122.0) SEG(ST[i] - 2.2, -122.0, ST[i] + 2.2, -122.0) }
SEG(590.0, -13.0, 590.0, -118.0) ARC(602.0, -118.0, -1.0, -1.0, 12.0) ARC(578.0, -118.0, 1.0, -1.0, 12.0) SEG(505.0, -130.0, 670.0, -130.0)
for (int j = 0; j < 4; j++) SEG(SH[j], -130.0, SH[j], -166.0)
float tw = 0.13 + 0.05 * f + aw * 0.5, tr = 0.0;
tr = exp(-pow((abs(l + 92.0) - 1.25) / tw, 2.0)) * step(-28.0, a) * step(a, 385.0) + exp(-pow((abs(a - 100.0) - 1.25) / tw, 2.0)) * step(-86.0, l) + exp(-pow((abs(a - 590.0) - 1.25) / tw, 2.0)) * step(-124.0, l) + exp(-pow((abs(l + 130.0) - 1.25) / tw, 2.0)) * step(500.0, a);
c *= 1.0 - 0.40 * (0.13 / tw) * saturate(tr) * lerp(0.62, 1.0, smoothstep(0.30, 0.65, n * 0.6 + k * 0.4));
float ly = smoothstep(0.085 + aw * 0.5, 0.085 - aw * 0.5, y) * saturate(0.2 / aw);
float aa_ = max(fwidth(a), 0.012), al_ = max(fwidth(l), 0.012), at_ = min(abs(a - 100.0), abs(a - 590.0));
float hl = -l - 27.0, hi = floor(hl / 0.70), hf = (frac(hl / 0.70) - 0.5) * 0.70, dash = smoothstep(0.45 + aa_ * 0.5, 0.45 - aa_ * 0.5, abs(frac(a / 1.8) - 0.5) * 1.8);
float hold = smoothstep(0.16 + al_ * 0.5, 0.16 - al_ * 0.5, abs(hf)) * step(0.0, hi) * step(hi, 3.0) * (hi < 1.5 ? dash : 1.0) * step(at_, 12.0);
hold = lerp(hold, 0.42 * step(0.0, hl) * step(hl, 2.80) * step(at_, 12.0), saturate(al_ * 4.0 - 0.9));
ly = max(ly, saturate(hold));
float wear = smoothstep(0.66, 0.36, f * 0.6 + k * 0.4);
c = lerp(c, float3(0.62, 0.39, 0.025) * (0.8 + 0.4 * n), max(ly * (1.0 - 0.45 * wear), hold * 0.92) * 0.95 * (1.0 - smoothstep(0.10, 0.45, crack)));
R = lerp(0.88, 0.55, saturate(oil) * 0.8);
return c * float3(1.03, 1.0, 0.93);
"""
    return head + "float oil = 0.0;\n" + oil + tail


def _meta():
    return {"runway": dict(center=[P.RUNWAY["x"] + 1500.0, P.RUNWAY["y"] + 11000.0], elevation=P.RUNWAY["z"], length=P.RUNWAY["length"], width=P.RUNWAY["width"], heading_deg=90.0)}


def paving_material():
    return kit._paved("M_FortApron", _pave_code(), _meta(), lambda m, s, ns, wp, rw, h: {"Cc": (s(5, 300.0, 500), "RGB"), "Nw": ns("return LWCToFloat(P).yx / 52000.0 + 0.11;", 600)})


def runway_material():
    keep = kit.RUNWAY
    kit.RUNWAY = keep.replace("abs(a + 300.0)", "min(abs(a - 100.0), abs(a - 590.0))").replace("smoothstep(14.5, 12.0,", "smoothstep(17.0, 13.0,")
    if kit.RUNWAY == keep:
        raise RuntimeError("kit.RUNWAY has changed: the place of the taxiways is not found")
    try:
        return kit.runway_material(_meta(), _print_tex("T_FortNumbers", False))
    finally:
        kit.RUNWAY = keep


POOL_COL = """
float3 p = LWCToFloat(P) * 0.01, v = normalize(LWCToFloat(P) - LWCToFloat(C));                       // local: x from the mouth, y across
float2 q = float2(p.x - 2005.0, p.y - 10670.0);
float dist = length(LWCToFloat(P) - LWCToFloat(C)) * 0.01;
float2 g = (Wa.rg - 0.5) * 1.0 + (Wb.rg - 0.5) * 0.8; g *= 0.055 * saturate(1.2 - dist / 140.0);
float3 n = normalize(float3(g, 1.0)), r = reflect(v, n); r.z = max(r.z, 0.02);
float F = 0.02 + 0.98 * pow(1.0 - saturate(dot(-v, n)), 5.0);
float t = (12.6 - 0.3) / r.z; float2 h = q + r.xy * t;                                                // where the mirrored ray meets the lamps
float2 e = float2(frac((h.x - 2.0) / 12.0 + 0.5) - 0.5, 0) * 12.0; e.y = abs(h.y) - 15.5;
float in_ = step(0.0, h.x) * step(h.x, 104.0);
float lamp = exp(-dot(e, e) / 0.55) * in_ * 5.0 + exp(-dot(e, e) / 14.0) * in_ * 0.10;
float tw = r.y == 0 ? 1e4 : (sign(r.y) * 22.0 - q.y) / r.y, zw = 0.3 + r.z * max(tw, 0.0);             // or the side wall
float rib = lerp(0.72, 1.0, step(0.14, abs(frac((q.x + r.x * tw - 8.0) / 12.0 + 0.5) - 0.5)));
float3 room = zw < 16.5 ? (zw < 2.0 ? float3(0.020, 0.021, 0.016) : float3(0.135, 0.118, 0.085) * rib * saturate(zw / 9.0 + 0.25)) : float3(0.045, 0.040, 0.030);
float tm = r.x < -0.001 ? -q.x / r.x : 1e5;                                                             // or out of the mouth into the open
float3 sky = float3(0.42, 0.52, 0.62) * lerp(1.0, 0.03, Night);
float out_ = 1.0 - smoothstep(0.62, 1.38, tm / max(min(tw > 0 ? tw : 1e5, t * 1.3), 0.01));     // no hard line where wall and mouth meet: the water is never that still
float3 c = lerp(room + lamp * float3(1.0, 0.82, 0.56), sky, out_) * F;
c += float3(0.0045, 0.0085, 0.0075) + sky * 0.06 * exp(-max(q.x, 0.0) / 12.0) * float3(0.2, 0.8, 0.9);      // the water itself, lighter towards the mouth
float oil = smoothstep(0.56, 0.70, Na.r) * 0.35; c *= 1.0 + oil * (cos(float3(0.0, 2.1, 4.2) + Na.r * 60.0 + r.z * 9.0) * 0.35 - 0.2);
float2 s = q - float2(SUBX, SUBY); s.x *= SUBD;                                                         // along the boat, bow at +x
float xb = s.x, hw = 0.0;                                                                                 // half width of the hull at the height of the water
static const float2 HL[11] = {float2(-23.4, 0.0), float2(-23.0, 0.58), float2(-20.0, 1.55), float2(-17.0, 2.20), float2(-10.0, 2.68), float2(8.0, 2.74), float2(16.0, 2.62), float2(22.0, 2.14), float2(25.0, 1.40), float2(26.3, 0.72), float2(26.8, 0.0)};
for (int i = 0; i < 10; i++) if (xb >= HL[i].x && xb < HL[i + 1].x) hw = lerp(HL[i].y, HL[i + 1].y, (xb - HL[i].x) / (HL[i + 1].x - HL[i].x));
float side_ = min(abs(abs(s.y) - hw), max(0.0, abs(xb - 1.7) - 25.1) + 0.3 * abs(s.y)), wob = (Wa.r - 0.5) * 0.5 + (Wb.g - 0.5) * 0.4 + (Na.r - 0.5) * 0.7;
float in2 = step(-24.2, xb) * step(xb, 27.6);
float lace = smoothstep(0.42, 0.62, Na.r * 0.55 + Wb.r * 0.45 + 0.20 * exp(-side_ * 4.0));
float foam = in2 * (0.90 * smoothstep(0.30 + 0.25 * wob, 0.05, side_) + 0.60 * lace * smoothstep(1.30 + 1.2 * wob, 0.10, side_));
float wall_ = 12.0 - abs(q.y);                                                                           // edge of the quays
foam += 0.35 * lace * smoothstep(0.50 + 0.6 * wob, 0.05, wall_) * step(0.0, wall_);
float3 day = lerp(float3(0.060, 0.056, 0.044), float3(0.30, 0.34, 0.36) * lerp(1.0, 0.04, Night), saturate(1.0 - q.x / 34.0));
c *= 1.0 - 0.55 * in2 * smoothstep(2.2, 0.0, side_);                                                     // the hull takes the light from the water beside it
c = lerp(c, day, saturate(foam) * smoothstep(150.0, 60.0, dist));
return c * 3.18;
"""


def pool_code():
    import fort_vehicle_places as V
    x, y, yaw = next(t[2:5] for t in V.PLACES if t[0] == "submarine")
    return POOL_COL.replace("SUBX", f"{x - 505.0:.2f}").replace("SUBY", f"{y + 330.0:.2f}").replace("SUBD", "-1.0" if abs(yaw) > 90 else "1.0")


def pool_material():
    """still harbour water in the pen: unlit, it mirrors the hall by calculation (lamps, walls, the mouth), so it looks the same on every setting"""
    T = kit.textures()

    def make(m):
        _unlit(m)
        wp, tm = B.expr(m, unreal.MaterialExpressionWorldPosition, -1700, 0), B.expr(m, unreal.MaterialExpressionTime, -1700, 200)
        uv = lambda s, dx, dy, y: B.hlsl(m, f"return LWCToFloat(P).xy / {s:.1f} + float2({dx}, {dy}) * T;", {"P": wp, "T": tm}, "FLOAT2", -1400, y)      # noqa: E731
        rip = lambda s, dx, dy, y: (kit._sample(m, unreal.load_asset("/Game/Flight/Textures/T_SeaRipB"), uv(s, dx, dy, y), y, False), "RGB")      # noqa: E731
        c = B.hlsl(m, pool_code(), {"P": wp, "C": B.expr(m, unreal.MaterialExpressionCameraPositionWS, -1700, 400), "Wa": rip(610.0, 0.012, 0.007, 0), "Wb": rip(270.0, -0.017, 0.013, 300),
                                 "Na": (kit._sample(m, T["noise"], uv(1500.0, 0.0006, 0.0004, 600), 600, False), "R"), "Night": _night(m)})
        B.out(m, c, MP.MP_EMISSIVE_COLOR)
    return cached("M_FortPool", (pool_code(), 4), make)


MAKERS = {"M_Kit": kit.kit_material, "M_KitGlass": pane_material, "M_FortIn": inside_material, "M_FortPrint": print_material, "M_FortPrintIn": lambda: print_material(True),
          "M_FortMesh": mesh_material, "M_FortEarth": earth_material, "M_FortYard": yard_material, "M_FortPaving": paving_material, "M_FortPool": pool_material, "M_FortSkin": skin_material}


# ------------------------------------------------------------------ meshes ---
def meshes():
    src = os.path.join(SRC, "mesh")
    info = json.load(open(os.path.join(src, "fort.json")))
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    mats, res = {}, {}

    def dress(ms):
        """materials after the names of the slots; True when something changed"""
        changed = False
        for i, sm in enumerate(ms.static_materials):
            slot = str(sm.material_slot_name).split(".")[0]
            slot = slot if slot in MAKERS else next((k_ for k_ in sorted(MAKERS, key=len, reverse=True) if slot.startswith(k_)), "M_Kit")
            mats[slot] = mats.get(slot) or MAKERS[slot]()
            if sm.material_interface != mats[slot]:
                ms.set_material(i, mats[slot])
                changed = True
        return changed
    for name in sorted(info):
        files = [f for f in (os.path.join(src, *d, name + ".fbx") for d in ((), ("lod1",), ("lod2",))) if os.path.exists(f)]
        if len(info[name]["tris"]) == 1:
            files = files[:1]
        hulls = info[name]["hulls"]
        new, stamp, now = kit._stamp("fort_" + name, files, f";{3 if name in NO_SHADOW else 4 if len(files) > 1 and len(info[name]['mats']) > 1 else 2};{hulls}")
        path = f"{DEST}/{name}"
        mesh = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
        dirty = new or not mesh
        if dirty:
            if mesh:
                sme.remove_lods(mesh)
            mesh = kit._import(files[0], DEST, hulls > 0)
            if not mesh:
                raise RuntimeError(f"fort: {name} was not imported")
            ns = mesh.get_editor_property("nanite_settings")
            if ns.enabled:
                ns.enabled = False
                mesh.set_editor_property("nanite_settings", ns)

            def settings(ms):
                bs = sme.get_lod_build_settings(ms, 0)
                for k_, v in (("use_full_precision_u_vs", name in INSIDE or name.endswith("_ground")), ("recompute_normals", False), ("generate_lightmap_u_vs", False)):
                    bs.set_editor_property(k_, v)
                if name in NO_SHADOW:                                    # rooms that are not lit, flat ground: nothing reads their distance fields
                    bs.set_editor_property("distance_field_resolution_scale", 0.0)
                sme.set_lod_build_settings(ms, 0, bs)
            settings(mesh)
            dress(mesh)
            for k_, f in enumerate(files[1:], 1):
                low = kit._import(f, f"{DEST}/Tmp{k_}")
                settings(low)
                dress(low)                               # the parts of a LOD find their slot by the material
                if sme.set_lod_from_static_mesh(mesh, k_, low, 0, True) != k_:
                    B.log(f"fort: LOD {k_} of {name} failed")
                EAL.delete_loaded_asset(low)
            if len(files) > 1:
                sme.set_lod_screen_sizes(mesh, B.lod_screens(mesh, LOD_DIST["prop" if name in ("tyres", "reels") else "small" if name in SMALL else "large" if name in LARGE else "house"]))
            have = sme.get_convex_collision_count(mesh) + sme.get_simple_collision_count(mesh)
            if have != hulls:
                B.log(f"fort: {name} has {have} collision shapes instead of {hulls}")
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX if have else unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        dirty = dress(mesh) or dirty
        if dirty:
            if not EAL.save_loaded_asset(mesh):
                raise RuntimeError(f"fort: {name} could not be saved")
            kit._done(stamp, now)
        res[name] = mesh
    for d in (1, 2):
        if EAL.does_directory_exist(f"{DEST}/Tmp{d}"):
            EAL.delete_directory(f"{DEST}/Tmp{d}")
    B.log(f"fort: {len(res)} meshes")
    return res


# ------------------------------------------------------------------ discoveries ---
B_, S_, E_ = P.BUNKER, P.SILO, P.PEN
# id, name, local x, y, z, radius m. Radii are small: found on foot, never from the air (a room is always deeper than that)
EGGS = [
    ("tormenta_seat", "Die Wunderwaffe: SpeedSeat XXL", B_[0] + 97.0, B_[1] - 7.5, B_[2] - 11.5, 12.0),
    ("tormenta_gnome", "Der wahre Kommandant", B_[0] + 50.0, B_[1] - 7.5, B_[2] + 1.2, 3.5),
    ("tormenta_chess", "Schwarz ist seit März am Zug", B_[0] + 54.6, B_[1] + 4.6, B_[2] + 1.2, 2.2),
    ("tormenta_excuses", "Die amtliche Liste der Ausreden", B_[0] + 59.6, B_[1] + 6.4, B_[2] + 1.5, 2.2),
    ("tormenta_beans", "Bohnenvorrat bis 2087", B_[0] + 71.6, B_[1] + 7.4, B_[2] + 1.2, 3.2),
    ("tormenta_jet", "Die aufblasbare Luftwaffe", -735.0 + 17.0, 710.0, 18.0, 9.0),
    ("tormenta_nest", "Start verschoben: Es wird gebrütet", S_[0], S_[1], S_[2] - 19.0, 9.5),
    ("tormenta_disco", "Die Radarkuppel hat Tanzabend", 841.0, 640.0, 264.0, 6.0),
    ("tormenta_score", "Garnison 0, Fischer 14", -515.0, 225.0, 24.0, 7.0),
]


def beside_planks(dx, dy, g, up):
    """a tuft on the ring round a launcher (fort_outside.emplacement): (move x, y, size), or None where it would hang over the planks. Up = height above the pad"""
    x, y = dx * math.cos(g) + dy * math.sin(g), dx * math.sin(g) - dy * math.cos(g)
    a = (math.floor(math.atan2(y, x) / (math.pi / 8)) + 0.5) * math.pi / 8          # its one of the 16 pieces of wall
    v = 12.5 - (x * math.cos(a) + y * math.sin(a))                                   # across the wall: outer planks at -0.60, inner ones at 0.10
    if up > 0.80 and -0.60 < v < 0.10:                                                # on top only a hand's breadth of earth shows between the two beams
        mx, my = (v + 0.19) * math.cos(a), (v + 0.19) * math.sin(a)
        return mx * math.cos(g) + my * math.sin(g), mx * math.sin(g) - my * math.cos(g), 0.55
    if -0.80 < v < 0.65:
        return None
    if v < 0 and up > 0.20 and v > -1.6 and abs(math.atan2(y, x)) < 1.178 + 0.05:          # the crib beside the entrance has no bank of earth outside
        return None
    return 0.0, 0.0, 1.0


# ------------------------------------------------------------------ everything in its place ---
def build(c):
    rx, ry = next((x, y) for n, x, y, *_ in P.HOUSES if n == "radome")
    wx, wy = c.world(rx, ry)
    _BALL[:] = (wx, wy, c.H(wx, wy) + 6.6)
    K = meshes()
    many, walls, grass = {}, [], {}
    model = json.load(open(os.path.join(SRC, "mesh", "fort.json")))

    def put(name, x, y, z=None, yaw=0.0, scale=1.0, single=False, cull=0, label=None, tags=(), movable=False, collide=True):
        """local metres; the same mesh several times becomes one draw call"""
        wx, wy = c.world(x, y)
        z = c.H(wx, wy) if z is None else z
        g = math.radians(yaw)
        for bx, by, bz, a, L, h in model[name].get("bags", ()):                       # walls of sandbags: scans in layers, every second one turned round
            rows, cols = max(1, round(h / 0.38)), max(1, round(L / 3.0))
            for r_ in range(rows):
                for j in range(cols):
                    f, l = bx + (j + 0.5 - cols / 2) * L / cols * math.cos(math.radians(a)), -by - (j + 0.5 - cols / 2) * L / cols * math.sin(math.radians(a))
                    walls.append((wx + f * math.cos(g) - l * math.sin(g), wy + f * math.sin(g) + l * math.cos(g), z + bz + r_ * h / rows - 0.02, yaw - a + 180.0 * (r_ % 2), (L / cols / 3.30, 1.35 - 0.10 * r_, h / rows / 0.39)))
        for i, (bx, by, bz, q, nx, ny, nz) in enumerate(model[name].get("tufts", ())):             # grass on heaped earth
            if name == "paving" and i % 2:
                continue
            gx, gy = wx + bx * math.cos(g) + by * math.sin(g), wy + bx * math.sin(g) - by * math.cos(g)
            clump = math.sin(gx * 0.83 + 1.7 * math.sin(gy * 0.61)) + math.sin(gy * 1.07 - 1.3 * math.sin(gx * 0.47)) + 0.7 * (q - 0.5)          # overgrown in places, bare in others
            low = z + bz - c.H(gx, gy)
            clump += 0.75 * max(0.0, 1.0 - low / 0.9) if nz < 0.995 else 0.0                                         # most grows at the foot, where the bank meets the ground
            if clump < -0.25 or low <= 0.03:
                continue
            if clump > 0.95 and q * 7 % 1 < 0.16 and nz < 0.995:
                grass.setdefault("SM_Bush_B", []).append((gx, gy, z + bz - 0.08, q * 5000 % 360, 0.26 + 0.42 * (q * 31 % 1)))
                continue
            n = unreal.Vector(nx * math.cos(g) + ny * math.sin(g), nx * math.sin(g) - ny * math.cos(g), nz)          # stands on the slope, the whole foot in the earth
            for j in range(1 + (clump > 0.35) + 2 * (clump > 1.0)):
                a_, d_ = q * 40 + j * 2.4, (0.42 if nz >= 0.995 else 0.20) * j ** 0.6          # close together on a slope: past the edge of a bank they hung in the air
                ox, oy = d_ * math.cos(a_), d_ * math.sin(a_)
                kind = "SM_GC_TuftTall" if clump > 0.6 and (q * 17 + j * 0.37) % 1 < 0.6 else "SM_GC_TuftDry"
                t, s_ = math.radians((q * 5000 + j * 97) % 360), (0.50 + 0.55 * ((q * 13 + j * 0.29) % 1.0)) * (0.85 + 0.35 * max(0.0, clump))
                up = -(n.x * ox + n.y * oy) / max(0.3, n.z)
                if name == "emplacement":
                    fit = beside_planks(gx + ox - wx, gy + oy - wy, g, bz + up)
                    if not fit:
                        continue
                    ox, oy, s_ = ox + fit[0], oy + fit[1], s_ * fit[2]
                grass.setdefault(kind, []).append(unreal.Transform(unreal.Vector((gx + ox) * 100, (gy + oy) * 100, (z + bz + up) * 100 - 2.5), unreal.MathLibrary.make_rot_from_zx(n, unreal.Vector(math.cos(t), math.sin(t), 0)), unreal.Vector(s_, s_, s_)))
        if not (single or tags or movable):
            sc = scale if isinstance(scale, tuple) else (scale, scale, scale)
            many.setdefault((name, cull, collide), []).append(unreal.Transform(unreal.Vector(wx * 100, wy * 100, z * 100), unreal.Rotator(roll=0, pitch=0, yaw=yaw), unreal.Vector(*sc)))
            return None
        a = c.mesh(K[name], (wx, wy, z), yaw, scale, label or name, collide=collide, cull=cull or INSIDE.get(name, 0), shadow=name not in NO_SHADOW)
        if movable:
            a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        if tags:
            a.tags = [unreal.Name(t) for t in tags]
        a.static_mesh_component.set_editor_property("receives_decals", False)
        return a

    def mark(tags, x, y, z, yaw=0.0):
        wx, wy = c.world(x, y)
        a = c.spawn(unreal.TargetPoint, (wx, wy, z), (0, yaw, 0), tags[0].replace(":", "_"))
        a.tags = [unreal.Name(t) for t in tags]

    off = lambda x, y, yaw, f, l: (x + f * math.cos(math.radians(yaw)) - l * math.sin(math.radians(yaw)), y + f * math.sin(math.radians(yaw)) + l * math.cos(math.radians(yaw)))      # noqa: E731

    # ---- runway, paved places
    r = P.RUNWAY
    wx, wy = c.world(r["x"], r["y"])
    a = c.mesh("/Engine/BasicShapes/Cube", (wx, wy, r["z"] - 0.06), 90.0, (r["length"], r["width"], 0.2), "FortRunway", [runway_material()], shadow=False)
    b = put("paving", r["x"], r["y"], r["z"] + 0.03, single=True, label="FortApron")
    for q in (a, b):
        q.tags = [unreal.Name("Runway")]
        q.static_mesh_component.component_tags = [unreal.Name("Runway")]
        q.static_mesh_component.set_editor_property("receives_decals", False)
    put("camp_ground", -480, 120, 22.0, single=True, cull=900, collide=False)

    # ---- houses
    for name, x, y, yaw, fx, _, home in P.HOUSES:
        put(name, x, y, None, yaw)
        if home:
            hx, hy = off(x, y, yaw, fx, -1.4 if name == "fort_tower" else 0.9 if name == "guardhouse" else 0.0)
            mark([f"FortHome:{home}"], hx, hy, c.H(*c.world(hx, hy)) + 0.1, yaw)
    mark(["FortHome:bunker"], 470, 330, 60.1, 180)
    mark(["FortHome:shelter_1"], -737, 662, 16.1, 180)
    for name, y in P.SHELTERS:
        put(name, -735.0, y, 16.03, 180.0, single=True)
    put("radar_dish", 806.0, 622.0, c.H(*c.world(806.0, 622.0)) + 6.1, 0.0, tags=["FortRadar:gipfel:9"], movable=True)

    # ---- camp
    put("parade", -440, 60, 22.0, single=True)
    x0, x1, y0, y1 = P.CAMP
    for y in range(int(y0) + 5, int(y1), 10):
        if abs(y - P.GATE_Y) > 6:
            put("fence_sec", x1, y, None, 0.0, cull=700)
        put("fence_sec", x0, y, None, 180.0, cull=700)
    for x in range(int(x0) + 5, int(x1), 10):
        put("fence_sec", x, y1, None, 90.0, cull=700)
        put("fence_sec", x, y0, None, -90.0, cull=700)
    for s in (-1, 1):                                               # rest of the fence beside the gate
        put("fence_sec", x1, P.GATE_Y + s * 7.95, None, 0.0, (1.0, 0.41, 1.0), cull=700)
    put("gate", x1, P.GATE_Y, None, 0.0, single=True)
    for x, y, yaw in ((x1 - 3, y0 + 3, -45), (x1 - 3, y1 - 3, 45), (x0 + 3, y1 - 3, 135), (x0 + 3, y0 + 3, -135)):
        put("watchtower", x, y, None, yaw)
    put("flagpole", -423, 60, 22.0)
    put("flag", -423, 60, 22.0 + 10.6, -65.0, tags=["FortFlag:camp"], movable=True)
    put("campfire", -420, 262, None, 0.0)
    put("goal", -535, 198, 22.0, 90.0)
    put("goal", -535, 252, 22.0, -90.0)
    for x, y, yaw in ((-452, -28, 0), (-516, 645, 90), (812, 652, 30), (722, 84, 0), (-546, 540, 0), (395, 300, 90)):
        put("genset", x, y, None, yaw)
    for x, y, yaw in ((-378, 186, 0), (-379, 210.5, 0), (452, 312, 180), (452, 348, 180)):
        put("sandbags", x, y, None, yaw)
    for x, y, yaw in ((-452, 470, 20), (-538, 616, 90), (-412, 655, 0)):
        put("tyres", x, y, None, yaw)
    for n, bx, by in P.BARRIERS:
        arm, hut, seat, signs = P.GATES[n]
        put("barrier_post", bx, by, None, arm)
        put("barrier_arm", bx, by, c.H(*c.world(bx, by)) + 0.95, arm, tags=[f"FortBarrier:{n}"], movable=True)
        put("guardhouse", *hut, None, arm)
        put("guard_seat", *seat, None, arm)
        g_, h_ = math.radians(arm), math.radians(arm + 90.0)
        for sx, sy in signs:                                               # each faces away from the arm, towards who comes
            side = (sx - bx - 3.9 * math.cos(g_)) * math.cos(h_) + (sy - by - 3.9 * math.sin(g_)) * math.sin(h_)
            put("halt_sign", sx, sy, None, arm + (90.0 if side > 0 else -90.0))

    put("camp_paths", -480, 120, 22.0, single=True, cull=700, collide=False)
    kits, scans = {}, {}
    import fort_props
    importlib.reload(fort_props)
    for name, x, y, yaw in P.PROPS:
        if name in P.GROUPS:
            g = math.radians(yaw)
            for n, dx, dy, dz, a, s_ in P.GROUPS[name]:
                wx, wy = c.world(x + dx * math.cos(g) - dy * math.sin(g), y + dx * math.sin(g) + dy * math.cos(g))
                scans.setdefault(n, []).append((wx, wy, c.H(wx, wy) + dz - 0.015, yaw + a, s_))
        elif name.startswith("kit:"):
            wx, wy = c.world(x, y)
            kits.setdefault(name[4:], []).append((wx, wy, c.H(wx, wy), yaw, 1.0))
        else:
            put(name, x, y, None, yaw, cull=900 if name == "tent" else P.FAR_CULL.get(name, 450))
    for name, x, y, yaw, *up in P.DENSE:                                                             # rows along the ways and at the edges
        wx, wy = c.world(x, y)
        if name.startswith("kit:"):
            kits.setdefault(name[4:], []).append((wx, wy, c.H(wx, wy), yaw, 1.0))
        elif name in P.GROUPS:
            g = math.radians(yaw)
            for n, dx, dy, dz, a, s_ in P.GROUPS[name]:
                px, py = c.world(x + dx * math.cos(g) - dy * math.sin(g), y + dx * math.sin(g) + dy * math.cos(g))
                scans.setdefault(n, []).append((px, py, c.H(px, py) + dz - 0.015, yaw + a, s_))
        else:
            put(name, x, y, c.H(wx, wy) + up[0] if up else None, yaw, cull=P.FAR_CULL.get(name, 450), collide=name not in P.FLAT)
    for name, L in scans.items():
        fort_props.place(c, name, L, "FortScan_" + name, cull=130 if name in ("box_green", "toolbox", "bucket", "jerrycans", "crate_open", "sack") else 320)
    for name, L in kits.items():
        m = unreal.load_asset(f"/Game/Flight/Kit/Meshes/{name}")
        if m:
            c.instances(m, L, "FortKit_" + name, collide=name not in ("laundry_line",), cull=450)
    for i, (x, y) in enumerate(P.WALL_GRASS):                                                       # dry grass where nobody walks: along the walls
        wx, wy = c.world(x, y)
        grass.setdefault(("SM_GC_TuftDry", "SM_GC_TuftDry", "SM_GC_TuftTall")[i % 3], []).append((wx, wy, c.H(wx, wy) - 0.03, i * 137.5 % 360, 0.65 + 0.5 * (i * 0.618 % 1)))
    for x, y, yaw in P.STONES:
        put("stones", x, y, None, yaw, cull=260, collide=False)
    plants, trees = B.loaded_plants(), {}
    for name, x, y, yaw, sc in P.TREES:
        wx, wy = c.world(x, y)
        trees.setdefault(name, []).append((wx, wy, c.H(wx, wy) - 0.05, yaw, sc))
    for name, L in trees.items():
        m = plants.get(name) or plants.get(name[3:]) or unreal.load_asset(f"/Game/Flight/Vegetation/Plants/{name}")
        if not m:
            B.log(f"fort: plant {name} is missing")
            continue
        a = c.instances(m, L, "FortTree_" + name, collide=name[3:7] not in ("Boug", "Agav", "Bush"), cull=600 if name[3:7] == "Bush" else 0)
        co = a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent)[0]
        for k_, v in (("receives_decals", False), ("world_position_offset_disable_distance", 25000), ("affect_distance_field_lighting", False)):
            co.set_editor_property(k_, v)

    # ---- harbour
    q = P.QUAY
    n = round((q["y1"] - q["y0"]) / 20)
    for i in range(n):
        put("quay", q["x"], q["y0"] + 10 + i * 20, q["z"], 0.0)
    cy = -352.0
    put("crane_base", q["x"] - 5.6, cy, q["z"] + 0.05, single=True)
    put("crane_top", q["x"] - 5.6, cy, q["z"] + 9.05, 28.0, tags=["FortCrane:hafen"], movable=True)
    for x, y, yaw in ((-214, -240, 10), (-212, -268, -40), (-210, -392, 80), (-222, -150, 0), (-216, -128, 60)):
        put("crates", x, y, q["z"], yaw)
    put("mole_light", -112, -762, None)

    # ---- lamps on masts, wind sock and lights of the runway come from the kit of the main island
    km = lambda n: unreal.load_asset(f"/Game/Flight/Kit/Meshes/{n}")      # noqa: E731
    flood, sock, light, papi = km("flood_mast"), km("windsock"), km("runway_light"), km("papi")
    W = lambda x, y, yaw=0.0, z=None: (*c.world(x, y), c.H(*c.world(x, y)) if z is None else z, yaw, 1.0)      # noqa: E731
    if flood:
        c.instances(flood, [W(x, y) for x, y in P.FLOODS], "FortFloods", collide=True)
        for i, (x, y) in enumerate(P.FLOODS):
            mark([f"FortLight:mast_{i}"], x, y, c.H(*c.world(x, y)) + 11.0)
    if sock:
        c.instances(sock, [W(-868, 330)], "FortWindsock", collide=True)
    if light:
        L = [W(r["x"] + s * 23.6, r["y"] - 800 + 50 * i, 0.0, r["z"]) for i in range(33) for s in (-1, 1)] + [W(r["x"] - 21 + 6 * i, r["y"] + s * 802, 0.0, r["z"]) for i in range(8) for s in (-1, 1)]
        c.instances(light, L, "FortRunwayLights", cull=900, shadow=False)
    if papi:
        c.instances(papi, [W(r["x"] - 34 - 9 * i, r["y"] + s * 500, 90.0 * s + 180, None) for i in range(4) for s in (-1, 1)], "FortPapi", cull=900)

    # ---- launchers are parked here
    for s in c.layout["launchers"]:
        x, y = s["pos"]
        end = min((p for rd in c.layout["roads"].values() for p in (rd[0], rd[-1])), key=lambda p: math.hypot(p[0] - x, p[1] - y))
        put("emplacement", x, y, None, math.degrees(math.atan2(end[1] - y, end[0] - x)), cull=1800)

    # ---- below the ground
    put("portal", *P.BUNKER, single=True)
    for name in ("bunker", "crewrooms", "secret", "tunnel"):
        put(name, *P.BUNKER, single=True)
    at = {"crewrooms": (*P.BUNKER, 0.0), "pen": (*P.PEN, 0.0), **{n: (x, y, c.H(*c.world(x, y)), yaw) for n, x, y, yaw, *_ in P.HOUSES if n in P.ROOM_THINGS}, **{n: (-735.0, y, 16.03, 180.0) for n, y in P.SHELTERS}}
    for room, L in P.ROOM_THINGS.items():
        many_ = {}
        for n, x, y, z, yaw, s, *_ in L:
            wx, wy = off(*at[room][:2], at[room][3], x, -y)
            many_.setdefault(n, []).append((wx + 1500.0, wy + 11000.0, at[room][2] + z, at[room][3] - yaw, s))
        for n, q in many_.items():
            fort_props.place(c, n, q, f"Fort_{room}_{n}", light=P.ROOM_LIGHT[room], cull=min(INSIDE.get(room, 200), 200), collide=n not in ("switch", "pan", "pot"))
    for name in ("silo_top", "silo"):
        put(name, *P.SILO, single=True)
    put("pen_portal", *P.PEN, single=True)
    put("pen", *P.PEN, single=True)
    for i, (dx, dy) in enumerate(((36, 15), (74, 15), (36, -15), (74, -15))):                             # the rooms carry their light themselves; these are for the submarine, which is lit like things outside
        wx, wy = c.world(P.PEN[0] + dx, P.PEN[1] + dy)
        li = c.spawn(unreal.PointLight, (wx, wy, P.PEN[2] + 11.5), (0, 0, 0), f"FortPenLight_{i}")
        for prop, val in (("mobility", unreal.ComponentMobility.MOVABLE), ("intensity_units", unreal.LightUnits.CANDELAS), ("intensity", 1500.0), ("attenuation_radius", 3200.0), ("source_radius", 60.0),
                          ("light_color", unreal.Color(r=235, g=238, b=240, a=255)), ("cast_shadows", False), ("max_draw_distance", 14000.0), ("max_distance_fade_range", 3000.0)):
            li.point_light_component.set_editor_property(prop, val)
    for name in ("pen_house", "pen_stairs"):
        put(name, *P.PEN_STAIRS, single=True)

    own = {}                                       # the blades take their colour from a map: the one of this island, not that of the main island (blue sea out here)
    for v in unreal.load_asset("/Game/Flight/Fort/Terrain/GT_FortSavanna").get_editor_property("grass_varieties"):
        own[v.get_editor_property("grass_mesh").get_name()] = list(v.get_editor_property("override_materials"))
    for name, L in grass.items():
        a = c.instances(plants[name], L, "FortGrass_" + name, collide=False, cull=350 if "Bush" in name else 140, shadow="Bush" in name)
        h = a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent)[0]
        h.set_editor_property("affect_distance_field_lighting", False)
        if "Bush" not in name:
            if not own.get(name):
                raise RuntimeError(f"no material of this island for {name}")
            h.set_editor_property("override_materials", own[name])
    B.log(f"fort buildings: {sum(map(len, grass.values()))} tufts on the banks")
    fort_props.place(c, "sandbags", walls, "FortSandbagWalls", cull=450, collide=False)      # the collision is in the models
    for (name, cull, collide), L in many.items():
        c.instances(K[name], L, "Fort_" + name, collide=collide, cull=cull, shadow=name not in NO_SHADOW).set_actor_enable_collision(collide)
    for i, name, x, y, z, rad in EGGS:
        mark(["Egg", f"EggId:{i}", f"EggName:{name}", f"EggR:{rad}", "EggAgl:9999"], x, y, z)
    B.log(f"fort buildings: {sum(len(v) for v in many.values())} instances of {len(many)} meshes, {len(EGGS)} discoveries")
