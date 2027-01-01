"""Builds the level of the military island: /Game/Maps/Tormenta (plan: Tools/dev/FORT.md). Start it with

    python Tools/dev/ssf.py fort landscape,nature        stages one by one, `all` for everything
    python Tools/dev/ssf.py fort buildings

Stages: landscape, landmaterial (only the material of the ground), sea, nature, roads, buildings, models, vehicles, people, life, effects. A stage replaces only
what it placed itself (actors in the folder Fort/<stage>). All but the first two call build(c) of the module fort_<stage>.py next to
this file, when there is one. What `c` offers:

    c.meta, c.layout             Tools/out/fort_meta.json (WORLD metres), Tools/fort_layout.json (local metres)
    c.world(x, y)                local metres -> world metres
    c.H(x, y)                    height of the ground in metres at WORLD metres
    c.normal(x, y)               its upward normal (x, y, z), c.slope(x, y) in degrees
    c.spawn(cls, (x, y, z), (pitch, yaw, roll), label)       place in WORLD METRES; the actor gets the folder of the stage
    c.mesh(mesh, (x, y, z), yaw=0, scale=1, label=None, materials=None, collide=True, cull=0, shadow=True)      one static mesh actor
    c.instances(mesh, [(x, y, z, yaw, scale), ...], label, collide=False, cull=0, shadow=True, materials=None)      many of one mesh, one draw call
                                 (or unreal.Transform in cm instead of the tuples); cull in metres
    c.BL                         the module build_level (material helpers), c.G its shared textures, c.log(text)
"""
import array
import hashlib
import importlib
import json
import math
import os
import sys
import time
import traceback
import types

import unreal

HERE = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Python")
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import build_level as BL  # noqa: E402

OUT = BL.TOOLS_OUT
MAP = os.environ.get("SSF_FORT_MAP") or "/Game/Maps/Tormenta"          # another name: a copy to try things on, see it with -fortmap=<name>
MATS = "/Game/Flight/Fort/Terrain"
STAGES = ("landscape", "landmaterial", "sea", "nature", "roads", "buildings", "models", "vehicles", "people", "life", "effects")
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
log = BL.log
_tex = BL.tex


def tex(path, dest="/Game/Flight/Textures", srgb=True, normal=False):
    """like build_level.tex, but textures of the main island are only loaded here, never imported again"""
    name = os.path.splitext(os.path.basename(path))[0]
    if name.startswith("T_Fort"):
        return _tex(path, MATS, srgb, normal)
    return unreal.load_asset(f"{dest}/{name}") or _tex(path, dest, srgb, normal)


BL.tex = tex
BL.tree_shade_texture = lambda: unreal.load_asset("/Game/Flight/Textures/T_TreeShade")


# ---------------------------------------------------------------- ground material
def fort_hlsl():
    """GROUND_HLSL of the main island; what differs on this one"""
    end = "OutN = Nw; OutR = rough;\nreturn saturate(col);"
    assert BL.GROUND_HLSL.count(end) == 1
    # grey rock and gravel in the blue light of the sky looked violet: volcanic stone is a warm grey
    used = """float2 rg = float2(ddx(Bs.b), ddy(Bs.b)); float rd = px.x * py.y - px.y * py.x;
if (max(yard, Bs.b) > 0.01)
{   // used ground (Tools/make_fort_ground.py): rolled gravel in yard, quay and round the houses, trodden earth in the camp, tyre tracks, oil
    float nearby = 1 - smoothstep(30.0, 140.0, d);
    float relief = 1 - smoothstep(110.0, 460.0, d); float4 dips = G.C(Macro, q, qx, qy, 19.0);          // hollows and swells of 2 to 10 m, seen by their slopes
    float wear = (dips.b - 0.28) * 0.30 * relief + (G.C(Crown, q, qx, qy, 61.0).r - 0.45) * 0.26 + (G.C(Crown, r, rx, ry, 143.0).r - 0.45) * 0.26 + (m1.b - 0.28) * 0.35 * nearby + (m2.b - 0.3) * 0.45;          // fields of 60 to 140 m turned against each other, nothing that comes back in rows
    wear *= lerp(0.45, 1.0, nearby);          // from the air the fields read as camouflage
    float g0 = clamp(G.L(gv), 0.35, 1.9), press = smoothstep(0.17, 0.42, Bs.b), berm = smoothstep(0.12, 0.03, Bs.b) * smoothstep(0.3, 0.8, yard), oil = smoothstep(0.52, 0.85, Bs.b + (g0 - 1) * 0.12) * lerp(0.30, 1.0, nearby), lush = smoothstep(0.12, 0.34, Bs.a + (dips.b - 0.28) * 0.35 + (m1.b - 0.28) * 0.25 + (g0 - 1) * 0.08) * (1 - press);
    float3 stone = lerp(float3(0.330, 0.245, 0.145), float3(0.250, 0.182, 0.105), smoothstep(-0.16, 0.20, wear)) * clamp(gv, 0.3, 2.0);
    float3 soil = lerp(float3(0.312, 0.222, 0.136), float3(0.232, 0.163, 0.098), smoothstep(-0.16, 0.18, wear)) * lerp(1.0.xxx, clamp(gv, 0.5, 1.5), 0.55);
    float gr = smoothstep(0.30, 0.70, Bs.r + (g0 - 1) * 0.40 + wear * 0.6);          // stones spread out at the edge instead of a blurred line
    float3 bc = lerp(soil, stone, gr);
    bc = lerp(bc, soil * 0.62, press * lerp(0.62, 0.85, smoothstep(0.35, 0.8, g0)));          // wheels press the stones into the earth
    bc = lerp(bc, float3(0.360, 0.275, 0.170) * clamp(gv * gv, 0.25, 2.1), berm * 0.75);          // what they push aside lies as a pale bank of loose stones
    bc *= lerp(1.0, lerp(1.10, 0.84, smoothstep(0.12, 0.50, dips.b)), relief * 0.8);          // dust in the light on the swells, dirt in the hollows
    float low = G.C(Crown, p, px, py, 83.0).r * 0.55 + G.C(Crown, r, rx, ry, 37.0).r * 0.45 + (m1.b - 0.28) * 0.07 - (g0 - 1) * 0.012 + press * 0.03;
    float flat = smoothstep(0.985, 0.996, Nv.z) * smoothstep(0.5, 0.9, yard) * smoothstep(0.35, 0.75, press) * (1 - smoothstep(40.0, 65.0, d));          // dry weather: a handful of puddles, only in wheel ruts, gone from 65 m on
    float damp = smoothstep(0.62, 0.78, low) * flat, pool = smoothstep(0.76, 0.86, low) * flat;
    bc *= lerp(1.0, 0.50, damp); bc = lerp(bc, float3(0.080, 0.058, 0.034), pool * 0.6);          // mud that dries from the rim, hardly any standing water
    bc = lerp(bc, lerp(float3(0.110, 0.104, 0.044), float3(0.180, 0.150, 0.078), smoothstep(-0.1, 0.15, wear)) * clamp(gv, 0.6, 1.4), lush * 0.50);          // islands where grass stands
    bc *= lerp(1.0.xxx, float3(0.26, 0.25, 0.25), oil);
    float on = smoothstep(0.30, 0.62, yard + (g0 - 1) * 0.30 + wear * 0.7 + (m1.b - 0.28) * 0.8 * nearby);          // frayed by the stones themselves
    col = lerp(col, bc, on); rough = lerp(rough, lerp(lerp(0.92, 0.62, damp), 0.86, oil), on); rough = lerp(rough, 0.62, pool * on);          // wet mud, no mirror: flat pieces of sky on the ground looked like cut paper
    float2 rs = abs(rd) > 1e-9 && oil < 0.5 ? float2(rg.x * py.y - rg.y * px.y, rg.y * px.x - rg.x * py.x) / rd : 0;          // ruts are pressed in: their sides catch the light
    rs *= min(1.0, 1.2 / max(length(rs), 0.01)) * 0.62 * relief;
    rs += mul(dips.rg * 2 - 1, R1) * 0.34 * relief + (m1.rg * 2 - 1) * 0.16;
    Nw = normalize(lerp(Nw, normalize(Nv + float3(rs + gn * 1.5 * (1 - 0.55 * press) * (1 - 0.7 * pool) * (1 - 0.5 * oil), 0)), on));
}
"""
    track = """{   // the levelled ground at the silo and on the summit lies outside the map of the used ground: worked out here
    float2 pa = abs(wp.xy - float2(2260.0, 11060.0)) - 45.0, pb = abs(wp.xy - float2(2320.0, 11620.0)) - 30.0;
    float pd = min(max(pa.x, pa.y), max(pb.x, pb.y)) + (m2.b - 0.3) * 13.0 + (m1.b - 0.3) * 5.0, pi_ = smoothstep(1.5, -2.5, pd) * (1 - smoothstep(0.05, 0.30, Ms.b));
    if (pi_ > 0) { float pg = smoothstep(0.24, 0.40, m2.b * 0.7 + m1.b * 0.3) * smoothstep(-2.0, -8.0, pd); Bs = lerp(Bs, float4(pg, 1 - pg, 0.14 + 0.05 * smoothstep(0.35, 0.2, m2.b), 0.10 + 0.24 * smoothstep(-15.0, -6.0, pd) * smoothstep(0.2, 0.4, m1.b + m2.b * 0.4)), pi_); }
}
float yard = max(Bs.r, Bs.g);
float3 gv = 1; float2 gn = 0;
if (max(yard, Ms.b) > 0.01 && d < 420.0)
{   // scanned gravel, laid in turned hexagons so that nothing repeats; a larger copy carries on where the stones are too small to see
    float3 gm = G.Mean(GravT);
#if SSF_LOW
    float gf = 1 - smoothstep(60.0, 160.0, d);
    if (gf > 0) { gv = lerp(1.0.xxx, G.Two(GravT, p, px, py, 2.6) / gm, gf); gn = G.N(GravN, p, px, py, 2.6) * gf; }
#else
    float gf = 1 - smoothstep(18.0, 70.0, d), gw = 1 - smoothstep(140.0, 420.0, d); float3 hc; float2 hn;
    G.Hex(GravT, GravN, q, qx, qy, 9.0, hc, hn); gv = lerp(1.0.xxx, hc / gm, gw * 0.75); gn = mul(hn, R1) * gw * 0.6;
    if (gf > 0) { G.Hex(GravT, GravN, p, px, py, 2.3, hc, hn); gv = lerp(gv, hc / gm * lerp(1.0.xxx, gv, 0.35), gf); gn = lerp(gn, hn + gn * 0.3, gf); }
#endif
}
{   // tracks: pale dust, two darker ruts, gravel and tufts between and beside them; the sea keeps the foot of the rock dark and wet
    float lat = abs(Rd * 2 - 1) * 9.0, edge = lat + (m1.b - 0.3) * 0.8 + (m2.b - 0.3) * 0.7, on = smoothstep(3.9, 2.5, edge) * smoothstep(0.15, 0.4, Ms.b) * (1 - smoothstep(0.2, 0.7, yard));
    if (on > 0.01)
    {   // two sunken wheel ruts with gravel pushed up beside them, grass on the ridge between, broken shoulders
        float g1 = clamp(G.L(gv), 0.3, 2.0), x = lat - 1.02 + (m2.b - 0.3) * 0.22, ragged = (g1 - 1) * 0.13 + (m1.b - 0.3) * 0.16, rut = smoothstep(0.36, 0.25, abs(x) + ragged) * smoothstep(0.05, 0.22, m1.b + m2.b * 0.5 + 0.06), berm = smoothstep(0.24, 0.0, abs(abs(x) - 0.50 + ragged)) * smoothstep(0.45, 1.05, g1);
        float mid = smoothstep(0.62, 0.30, lat + (g1 - 1) * 0.12) * smoothstep(0.16, 0.34, m1.b * 0.7 + m2.b * 0.5), side = smoothstep(1.9, 3.0, lat + (g1 - 1) * 0.35);
        float3 tc = lerp(float3(0.310, 0.246, 0.168), float3(0.205, 0.157, 0.107), rut) * lerp(1.0, 1.34, berm);
        tc *= lerp(1.0, clamp(g1 * g1, 0.25, 2.1), lerp(0.85, 0.45, rut));
        tc = lerp(tc, lerp(float3(0.060, 0.070, 0.022), float3(0.150, 0.140, 0.055), saturate(m1.b * 1.8)) * lerp(0.75, 1.25, G.Pick), max(mid * 0.42 * smoothstep(0.7, 1.2, g1 + m1.b), side * 0.35 * smoothstep(0.2, 0.5, m1.b)));
        const float e = 1.2 / 2048.0;          // which way is across: two more looks at the map (derivatives of its 256 steps came out as a dot pattern)
        float2 gl = float2(TrackT.SampleLevel(TrackTSampler, TUv + float2(e, 0), 0).r - TrackT.SampleLevel(TrackTSampler, TUv - float2(e, 0), 0).r, TrackT.SampleLevel(TrackTSampler, TUv + float2(0, e), 0).r - TrackT.SampleLevel(TrackTSampler, TUv - float2(0, e), 0).r) * (Rd > 0.5 ? 3.05 : -3.05);
        gl /= max(length(gl), 1.0);
        float dip = (smoothstep(0.08, 0.28, abs(x)) * smoothstep(0.55, 0.36, abs(x)) - 0.4 * smoothstep(0.50, 0.60, abs(x)) * smoothstep(0.85, 0.65, abs(x))) * sign(x) * 1.0;          // the sides of the rut
        tc *= 1 - 0.18 * rut;
        col = lerp(col, tc, on * 0.95); rough = lerp(rough, 0.88, on); Nw = normalize(lerp(Nw, normalize(Nv + float3(gn * lerp(1.1, 0.35, rut) - gl * dip * (1 - smoothstep(60.0, 220.0, d)), 0)), on));
    }
    float litter = smoothstep(0.35, 0.8, Ms.r) * (1 - wSand);      // the floor of the wood: warm fallen leaves, not blue mud
    col = lerp(col, col * float3(1.95, 1.50, 1.02), litter);
    float zone = G.C(Crown, p, px, py, 137.0).r * 0.6 + G.C(Crown, q, qx, qy, 390.0).r * 0.4, bare = smoothstep(0.2, 0.7, wLava);      // flows of different age: rust, pale ash, black
    col *= lerp(1.0.xxx, lerp(lerp(float3(0.62, 0.62, 0.64), 1.0.xxx, smoothstep(0.30, 0.42, zone)), lerp(float3(1.38, 1.30, 1.14), float3(1.24, 1.00, 0.82), smoothstep(0.35, 0.6, m2.b)), smoothstep(0.50, 0.66, zone)), bare);
    float steep = smoothstep(0.86, 0.66, Nv.z) * (1 - wSand);
    if (steep > 0.01)
    {   // beds of the cliffs: ochre tuff, rust, ash and dark flows on top of each other, bent a little and of uneven height
        float2 bz = float2(wp.z / 95.0 + (G.C(Crown, q, qx, qy, 760.0).r + (m2.b - 0.3) * 0.12) * 0.35, 0.37), bx = float2(d * 0.00004 + 0.030, 0), by = float2(0, 0.030);          // blurred to beds of 5 to 15 m: thin ones ran round every bulge like the grain of wood
        float bed = Crown.SampleGrad(G.S, bz, bx, by).r;
        col *= lerp(1.0.xxx, lerp(lerp(float3(0.74, 0.73, 0.73), float3(1.20, 1.02, 0.86), smoothstep(0.30, 0.42, bed)), float3(1.42, 1.32, 1.12), smoothstep(0.50, 0.62, bed)), steep * 0.85);
    }
    float wz = (1 - smoothstep(2.4, 6.0, wp.z + (m2.b - 0.3) * 6.0)) * smoothstep(-1.0, 0.0, wp.z) * (1 - wSand) * smoothstep(0.93, 0.80, Nv.z);
    col *= lerp(1.0, 0.42, wz); rough = lerp(rough, 0.42, wz);
    float wash = smoothstep(1.5, 0.1, wp.z - (m2.b - 0.2) * 3.4) * smoothstep(-0.6, 0.0, wp.z) * smoothstep(0.22, 0.46, m1.b + m2.b * 0.4) * steep;          // white water running off the foot of the rock
    col = lerp(col, float3(0.62, 0.66, 0.68), wash * 0.75);
}
"""
    src = BL.GROUND_HLSL
    # beach: one even fall from dry sand over dark to a gloss at the water (blotches of noise read as camouflage); finer, warmer sand without cracks
    i, j = src.index("float wetZ = "), src.index("dn *= 1 - 0.80 * film * wSand;")
    src = src[:i] + """float wetZ = wp.z + (G.C(Crown, q, qx, qy, 61.0).r - 0.42) * 0.30 + (G.C(Crown, p, px, py, 19.0).r - 0.42) * 0.08 + (G.Pick - 0.5) * 0.04, under = smoothstep(-0.8, -0.2, wp.z);
    float wetS = (0.22 * smoothstep(1.9, 1.0, wetZ) + 0.78 * smoothstep(0.90, 0.42, wetZ)) * under, film = smoothstep(0.78, 0.38, wetZ) * under;
    sc = lerp(sc, float3(0.455, 0.375, 0.265) * (0.90 + 0.14 * big + 0.05 * rip) * lerp(1.0, clamp(G.L(sc) / 0.40, 0.6, 1.4), 0.35), 0.72);
    col = lerp(col, sc * lerp(1.0.xxx, float3(0.53, 0.50, 0.45), wetS), wSand); rough = lerp(rough, lerp(0.55, 0.13, film), smoothstep(0.1, 0.55, wetS) * wSand); dn *= 1 - max(0.35, 0.85 * wetS) * wSand;
    if (wSand > 0.3 && d < 500.0)
    {   // what the sea leaves: a line of weed, shells and splinters at the reach of the last high water, threads of foam where the last sheets of water stopped
        float br = G.C(Crown, q, qx, qy, 23.0).r, st = clamp(G.L(G.C(DryT, p, px, py, 1.9).rgb / G.Mean(DryT)), 0.0, 3.0), k = 1 - smoothstep(250.0, 500.0, d), wd = 0.05 + d * 0.0006;
        float weed = smoothstep(wd + 0.07, 0.0, abs(wetZ - 1.52 + (br - 0.5) * 0.10)) * smoothstep(1.05, 1.65, st + (m1.b - 0.28) * 1.6) + 0.6 * smoothstep(wd, 0.0, abs(wetZ - 1.16 + (br - 0.5) * 0.08)) * smoothstep(1.2, 1.8, st + (m1.b - 0.28) * 1.6);
        col = lerp(col, float3(0.062, 0.046, 0.026), saturate(weed) * k * wSand * 0.82); rough = lerp(rough, 0.9, saturate(weed) * k);
        float fo = smoothstep(wd * 0.9, 0.0, abs(wetZ - 0.80 + (br - 0.5) * 0.05)) * smoothstep(1.25, 1.75, st + (m1.b - 0.28) * 1.2) + 0.7 * smoothstep(wd * 0.8, 0.0, abs(wetZ - 0.56 + (br - 0.5) * 0.06)) * smoothstep(1.35, 1.9, st + (m1.b - 0.28) * 1.5);
        col = lerp(col, float3(0.62, 0.64, 0.62), saturate(fo) * under * k * wSand * 0.42);
    } """ + src[j:].replace("dn *= 1 - 0.80 * film * wSand;", "", 1)
    # broken rock instead of soft clouds on the slopes: blocks of metres laid on from the side, at every distance (Tools/fort_crags.py makes the ledges)
    for a, b in (("ax.x + (m2.b - 0.3) * 0.15 > ax.y;", "ax.x + (m2.b - 0.3) * 0.30 + (m1.b - 0.3) * 0.35 + (m1.r - 0.5) * 0.25 > ax.y;"),      # a ragged change of sides, not a straight cut
                 ("float flank = smoothstep(120.0, 420.0, d) *", "float flank = 0.0 *"),
                 ("    float rub = basalt * (1 - SSF_ROCK)", """    { float3 blk = lerp(G.C(RokT, s, sx, sy, 43.0).rgb / G.Mean(RokT), coneA, up); float ff = smoothstep(50.0, 240.0, d);
      a = lerp(a, pow(max(blk, 0.02), 1.5) * lerp(1.0.xxx, a, 0.75), lerp(0.6, 0.9, ff) * smoothstep(8.0, 20.0, wp.z)); nn += G.N(RokN, s, sx, sy, 43.0) * (1 - up) * 1.1; }
    float rub = basalt * (1 - SSF_ROCK)"""),
                 ("G.Add(DryT, DryN, wMead * dry, 2.0, 5.3,", "G.Add(DryT, DryN, wMead * dry, 1.7, 2.9,")):          # straw as long as a cow read as swirls from the air
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    i, j = src.index("if (strw > 0.02)"), src.index("g = lerp(g, stw, 0.88 * strw);")
    nap = src[i:j]
    for a, b in (("/ 210.0", "/ 74.0"), ("/ 34.0", "/ 15.0"), ("/ 31.0", "/ 12.0"), ("/ 6.5", "/ 3.1"), ("(s1 - 0.5) * 0.60", "(s1 - 0.5) * 0.42"), ("(s0 - 0.5) * 0.55", "(s0 - 0.5) * 0.40")):
        assert a in nap, a
        nap = nap.replace(a, b)
    src = src[:i] + nap + src[j:]
    i, j = src.index("// ---- wet gravel of the stream beds"), src.index("// ---- lava: ropy flows")          # beside the roads: the same scanned gravel, not pebbles with pale lichen
    bed = src[i:j].replace("PebT", "GravT").replace("PebN", "GravN").replace("float3(0.115, 0.100, 0.078)", "float3(0.190, 0.152, 0.106)").replace("lerp(rough, 0.62, e)", "lerp(rough, 0.85, e)")
    assert "GravN" in bed and "0.190" in bed
    src = src[:i] + bed + src[j:]
    return src.replace(end, track + "{ float hi = max(col.r, max(col.g, col.b)), lo = min(col.r, min(col.g, col.b)); col *= lerp(1.0.xxx, lerp(float3(1.06, 1.05, 0.74), float3(1.12, 0.98, 0.78), smoothstep(0.85, 0.6, Nv.z)), 1 - smoothstep(0.25, 0.55, (hi - lo) / max(hi, 0.001))); }\n" + used + end)


BASE = (-1000.0, -600.0, 1600.0)          # Tools/make_fort_ground.py: corner (local m) and side of the square with the used ground

GRAVEL = "/Game/Fab/Megascans/Surfaces/Gravel_Ground_ufmpcers/Medium/ufmpcers_tier_2/Textures/T_ufmpcers_2K_"


def map_texture(name, srgb, kind="TC_BC7"):
    kind = getattr(unreal.TextureCompressionSettings, kind)
    t = tex(os.path.join(OUT, "textures", name + ".png"), srgb=srgb)
    clamp = unreal.TextureAddress.TA_CLAMP
    if t.address_x != clamp or not t.never_stream or t.compression_settings != kind:
        t.set_editor_property("address_x", clamp)
        t.set_editor_property("never_stream", True)          # the grass is placed from these maps: from a blurred mip it grew on runway, slabs and in the houses
        t.set_editor_property("address_y", clamp)
        t.set_editor_property("compression_settings", kind)
        t.set_editor_property("srgb", srgb)
        EAL.save_loaded_asset(t)
    return t


def grass_types(maps, ground, ext):
    """The grass types of the main island with materials that take their colour from the map of this island (outside
    their own map those blades were white). Same meshes, so the only cost is three materials."""
    src = open(os.path.join(HERE, "build_level.py"), encoding="utf-8").read()
    src = src[src.index("def ground_grass_material"):]
    src = src[:src.index("\ndef ", 10)]
    assert src.count("(x0, x0)") == 1
    # dark roots that stand 6 cm in the ground: on this pale sand their feet were a grey haze with a cut edge
    for a, b in (("0.95 if near else 0.72", "0.45"), ("smoothstep(m, h, 0.02, 0.5,", "smoothstep(m, h, 0.0, 0.34,"), ("wind_wpo(m, 0.5)", "wind_wpo(m, 0.5)\n    SINK(m)")):
        assert src.count(a) == 1, a
        src = src.replace(a, b)

    def sink(m):
        prop = unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET
        old = MEL.get_material_property_input_node(m, prop)
        BL.out(m, BL.op(m, unreal.MaterialExpressionAdd, old, BL.const(m, (0.0, 0.0, -6.0), -300, 1500), -150, 1500), prop)

    env = dict(vars(BL), SINK=sink)
    exec(src.replace("(x0, x0)", "tuple(x0)"), env)                                   # x0 of this island: a corner, not a square round the origin
    key = hashlib.md5((src + repr((ground, ext))).encode()).hexdigest()[:8]
    blades = BL.card_texture(os.path.join(BL.CARD_DIR, "T_Card_Grass.png"))
    swap = {}
    dry = dict(mean=(0.25, 0.18, 0.09), fresh=0.0)
    for name, kw in (("M_GroundGrass", {}), ("M_GroundGrassDry", dict(dry, tip=(1.20, 1.06, 0.88))), ("M_GroundGrassFar", dict(dry, tip=(1.08, 1.0, 0.87), reach=(8000.0, 6500.0), near=2200.0))):
        full = f"{MATS}/Mat/{name}_Fort_{key}"
        if not EAL.does_asset_exist(full):
            BL._MAT_TARGET[0] = full
            try:
                env["ground_grass_material"](full, blades, maps[0], (ground[0], ground[1]), ext, tex(os.path.join(BL.TOOLS_OUT, "textures", "T_CrownNoise.png"), srgb=False), **kw)
            finally:
                BL._MAT_TARGET[0] = None
        swap[name] = unreal.load_asset(full)
    pebble = f"{MATS}/Mat/M_FortPebble_1"          # stones of the yard's own gravel: the grey ones of the beach looked blue on it
    if not EAL.does_asset_exist(pebble):
        BL._MAT_TARGET[0] = pebble
        try:
            m = BL.new_material(pebble)
            g = BL.sample(m, unreal.load_asset(GRAVEL + "B"), BL.world_uv(m, 90.0, -1300, 0), -1000, 0)
            BL.out(m, BL.hlsl(m, "return clamp(G * 1.25, 0.06, 0.6) * float3(1.0, 0.80, 0.55) * lerp(0.7, 1.25, R);", {"G": (g, "RGB"), "R": BL.expr(m, unreal.MaterialExpressionPerInstanceRandom, -1000, 300)}), unreal.MaterialProperty.MP_BASE_COLOR)
            BL.out(m, BL.const(m, 0.9, -500, 300), unreal.MaterialProperty.MP_ROUGHNESS)
            BL.finish(m)
        finally:
            BL._MAT_TARGET[0] = None
    pebble = unreal.load_asset(pebble)
    res = {}
    for nm in ("Meadow", "Forest", "Savanna", "Beach", "Yard", "Stones"):
        of = {"Yard": "Savanna", "Stones": "Beach"}.get(nm, nm)
        path = f"{MATS}/GT_Fort{nm}"
        gt = unreal.load_asset(path) if EAL.does_asset_exist(path) else EAL.duplicate_asset("/Game/Flight/Vegetation/Ground/GT_" + of, path)
        vs = unreal.load_asset("/Game/Flight/Vegetation/Ground/GT_" + of).get_editor_property("grass_varieties")
        new = []
        for v in vs:
            if nm == "Stones":          # loose stones on the used ground, only near by
                mesh = v.get_editor_property("grass_mesh").get_name()
                if "Pebbles" not in mesh and "Stones" not in mesh:
                    continue
                BL._set(v, "grass_density", 14.0 if "Pebbles" in mesh else 4.0)
                BL._set(v, "end_cull_distance", 1200 if "Pebbles" in mesh else 2600)
                v.set_editor_property("cast_dynamic_shadow", False)
                v.set_editor_property("scale_x", unreal.FloatInterval(0.35, 1.0))
            if nm == "Beach" and "Tuft" in v.get_editor_property("grass_mesh").get_name():          # single tufts on bare sand looked dropped
                continue
            mats = [s.material_interface for s in v.get_editor_property("grass_mesh").static_materials]
            to = [next((swap[k] for k in sorted(swap, key=len, reverse=True) if m and m.get_name().split("_Fort")[0].startswith(k + "_") or m and m.get_name() == k), m) for m in mats]
            if nm == "Stones":
                to = [pebble] * len(mats)
            if to != mats:
                v.set_editor_property("override_materials", to)
            if nm == "Yard":          # weeds beside fences and roads stay below the knee
                for k in ("scale_x", "scale_y", "scale_z"):
                    s = v.get_editor_property(k)
                    v.set_editor_property(k, unreal.FloatInterval(s.min * 0.5, s.max * 0.45))
            if nm == "Forest":          # the floor of the wood was bare between the plants
                BL._set(v, "grass_density", float(getattr(v.get_editor_property("grass_density"), "default", v.get_editor_property("grass_density"))) * 1.6)
            new.append(v)
        if nm == "Beach":          # branches washed up
            for v in unreal.load_asset("/Game/Flight/Vegetation/Ground/GT_Savanna").get_editor_property("grass_varieties"):
                if "Twigs" in v.get_editor_property("grass_mesh").get_name():
                    BL._set(v, "grass_density", 2.0)
                    BL._set(v, "end_cull_distance", 4000)
                    v.set_editor_property("scale_x", unreal.FloatInterval(1.2, 3.2))
                    new.append(v)
        gt.set_editor_property("grass_varieties", new)
        EAL.save_loaded_asset(gt)
        res[nm] = gt
    log("stones on used ground: " + ", ".join(v.get_editor_property("grass_mesh").get_name() for v in res["Stones"].get_editor_property("grass_varieties")))
    log(f"grass types: {sum(1 for g in res.values() for v in g.get_editor_property('grass_varieties') if v.get_editor_property('override_materials'))} kinds take the colour of this island")
    return res


def ground_material(c, hole=False, rock=False):
    """The ground of the main island with the maps of this one. `hole`: masked, only for the few components with an opening."""
    t = c.G["t"]
    with open(os.path.join(OUT, "textures", "T_FortCover.png"), "rb") as f:
        if f.read(26)[25] != 6:
            raise RuntimeError("T_FortCover.png has no alpha: grass would grow in the rooms. First: python Tools/fort_grass.py mask")
    maps = [map_texture(n, s) for n, s in (("T_FortColor", True), ("T_FortMasks", False), ("T_FortCover", False), ("T_FortBase", False))]
    track = map_texture("T_FortTrack", False, "TC_GRAYSCALE")
    # a point of the ground lies in the middle of its pixel (the maps were up to 1.2 m off, the ruts beside the road)
    step = c.meta["spacing_m"] * 100.0
    m0 = [v - step / 2 for v in c.meta["landscape_location_cm"][:2]]
    ext = c.meta["size"] * step
    code = fort_hlsl()
    src = open(os.path.join(HERE, "build_fort.py"), encoding="utf-8").read()
    own = src[src.index("def ground_material"):src.index("# ---- end of the ground material")]
    key = hashlib.md5((own + code + BL.CLIFF_HLSL + BL._recipe_source("ground_node") + repr((m0, ext, hole, rock))).encode()).hexdigest()[:10]
    full = f"{MATS}/Mat/M_Fort{'Hole' if hole else 'Rock' if rock else 'Ground'}_{key}"
    if EAL.does_asset_exist(full):
        return unreal.load_asset(full)
    keep, BL.GROUND_HLSL = BL.GROUND_HLSL, code
    BL._MAT_TARGET[0] = full
    try:
        m = BL.new_material(full)
        m.set_editor_property("tangent_space_normal", False)
        E, expr, op, const = unreal, BL.expr, BL.op, BL.const
        wp = expr(m, E.MaterialExpressionWorldPosition, -2400, 0)
        uv = op(m, E.MaterialExpressionDivide, op(m, E.MaterialExpressionSubtract, BL.mask(m, wp, "rg", -2250, 0), const(m, (m0[0], m0[1]), -2250, 80), -2100, 0), const(m, ext, -2100, 80), -1950, 0)
        cm, ms, gc = (BL.wsample(m, x, uv, -1700, 200 * k) for k, x in enumerate(maps[:3]))
        b0 = [c.layout["centre"][k] * 100.0 + BASE[k] * 100.0 for k in (0, 1)]
        inside = expr(m, E.MaterialExpressionSaturate, -1800, 160)          # the shared sampler wraps
        MEL.connect_material_expressions(op(m, E.MaterialExpressionDivide, op(m, E.MaterialExpressionSubtract, BL.mask(m, wp, "rg", -2250, 160), const(m, tuple(b0), -2250, 240), -2100, 160), const(m, BASE[2] * 100.0, -2100, 240), -1950, 160), "", inside, "")
        bs = BL.wsample(m, maps[3], inside, -1700, 800)
        rd = BL.wsample(m, track, uv, -1700, 1000)
        rd.set_editor_property("sampler_type", E.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
        for s, x in ((cm, 0), (ms, 1), (gc, 1), (bs, 1)):
            s.set_editor_property("sampler_type", E.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR if x else E.MaterialSamplerType.SAMPLERTYPE_COLOR)
        rel = expr(m, E.MaterialExpressionWorldPosition, -2400, 700)
        rel.set_editor_property("world_position_shader_offset", E.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE)
        ddx, ddy = expr(m, E.MaterialExpressionDDX, -2100, 700), expr(m, E.MaterialExpressionDDY, -2100, 800)
        MEL.connect_material_expressions(rel, "", ddx, "")
        MEL.connect_material_expressions(rel, "", ddy, "")
        ins = {"P": (wp, ""), "VN": (expr(m, E.MaterialExpressionVertexNormalWS, -2100, 900), ""), "PX": (ddx, ""), "PY": (ddy, ""),
               "Dist": (expr(m, E.MaterialExpressionPixelDepth, -2100, 1000), ""), "Cm": (cm, "RGB"), "CmA": (cm, "A"), "Ms": (ms, "RGB"), "MsA": (ms, "A"), "Gc": (gc, "RGB"), "GcA": (const(m, 0.0, -2100, 1100), ""), "Rd": (rd, "R"), "Bs": (bs, "RGBA"), "Ts": (ms, "G")}
        for k, (n, kind) in enumerate((("B", "COLOR"), ("N", "NORMAL"))):          # gravel of yard and tracks, only on this island
            g = expr(m, E.MaterialExpressionTextureObject, -1500, 1200 + k * 90)
            g.set_editor_property("texture", unreal.load_asset(GRAVEL + n))
            g.set_editor_property("sampler_type", getattr(E.MaterialSamplerType, "SAMPLERTYPE_" + kind))
            ins["Grav" + "TN"[k]] = (g, "")
        g = expr(m, E.MaterialExpressionTextureObject, -1500, 1400)
        g.set_editor_property("texture", track)
        g.set_editor_property("sampler_type", E.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
        ins["TrackT"], ins["TUv"] = (g, ""), (uv, "")
        hi, lo = BL.ground_node(m, t, ins, False, 0, rock), BL.ground_node(m, t, ins, True, 2000, rock)
        for name, prop in (("return", E.MaterialProperty.MP_BASE_COLOR), ("OutN", E.MaterialProperty.MP_NORMAL), ("OutR", E.MaterialProperty.MP_ROUGHNESS)):
            q = expr(m, E.MaterialExpressionQualitySwitch, -200, 0)
            MEL.connect_material_expressions(hi, name, q, "Default")
            MEL.connect_material_expressions(lo, name, q, "Low")
            BL.out(m, q, prop)
        BL.out(m, const(m, 0.3, -500, 1000), E.MaterialProperty.MP_SPECULAR)
        # grass, litter and shells of the main island (its grass types) where the ground is not too steep
        soil = BL.tchan(m, BL.wsample(m, t["macro"], BL.world_uv(m, 6400.0, -2400, 1300), -1700, 1300), "a", -1500, 1300)
        kinds = BL.hlsl(m, """float dry = smoothstep(0.90, 1.02, Cm.r / max(Cm.g, 0.004)) * (1 - smoothstep(0.2, 0.6, Ms.r)) * (1 - Ms.a), flat = smoothstep(0.70, 0.82, N.z) * (1 - smoothstep(0.2, 0.6, Ms.b)) * (1 - smoothstep(0.3, 0.7, Ms.a));
float4 w = float4(Gc.r * (1 - dry) * (1 - Soil) * (1 - smoothstep(0.6, 0.9, Gc.g)), Gc.g * (1 - dry), saturate(Gc.r + Gc.g) * dry * (1 - Soil * 0.85), 0) * (1 - smoothstep(0.15, 0.5, Gc.b)) * flat + float4(0, 0, 0, Gc.b * step(1.2, P.z * 0.01));
return w * smoothstep(0.10, 0.16, w) * smoothstep(0.62, 0.92, Bs.a) * step(0.98, Free);""",
                        {"Free": (gc, "A"), "Bs": (bs, "RGBA"), "Cm": cm, "Ms": (ms, "RGBA"), "Gc": gc, "Soil": soil, "N": ins["VN"][0], "P": BL.hlsl(m, "return LWCToFloat(P);", {"P": wp}, "FLOAT3", -1300, 1500)}, "FLOAT4", -1100, 1300)
        pads_ = """float2 a = abs(P.xy * 0.01 - float2(2260.0, 11060.0)) - 45.0, b = abs(P.xy * 0.01 - float2(2320.0, 11620.0)) - 30.0, c = P.xy * 0.01;
float pd = min(max(a.x, a.y), max(b.x, b.y)), nz = sin(c.x * 0.55 + 1.7 * sin(c.y * 0.21)) * sin(c.y * 0.48 + 1.3 * sin(c.x * 0.17));
"""
        pos = BL.hlsl(m, "return LWCToFloat(P);", {"P": wp}, "FLOAT3", -1300, 1900)
        low = BL.hlsl(m, pads_ + "return max(smoothstep(0.20, 0.42, Bs.a) * (1 - smoothstep(0.62, 0.85, Bs.a)) * (1 - Ms.a) * (1 - Ms.r), smoothstep(-12.0, -6.0, pd + nz * 3) * smoothstep(1.0, -2.0, pd) * smoothstep(0.0, 0.35, nz) * (1 - smoothstep(0.05, 0.2, Ms.b))) * smoothstep(0.70, 0.82, N.z) * step(0.98, Free);", {"Free": (gc, "A"), "P": pos, "Bs": (bs, "RGBA"), "Ms": (ms, "RGBA"), "N": ins["VN"][0]}, "FLOAT1", -1100, 1600)
        stones = BL.hlsl(m, pads_ + "return max(smoothstep(0.045, 0.085, Bs.a) * (1 - smoothstep(0.55, 0.70, Bs.a)) * smoothstep(0.2, 0.6, max(Bs.r, Bs.g)) * (1 - 0.8 * smoothstep(0.1, 0.4, Bs.b)), smoothstep(0.0, -3.0, pd) * smoothstep(-0.5, -0.1, -nz) * smoothstep(-28.0, -16.0, pd)) * smoothstep(0.90, 0.97, N.z) * step(0.98, Free);", {"Free": (gc, "A"), "P": pos, "Bs": (bs, "RGBA"), "N": ins["VN"][0]}, "FLOAT1", -1100, 1800)
        go = expr(m, E.MaterialExpressionLandscapeGrassOutput, -600, 2400)
        gts, types_ = [], grass_types(maps, m0, ext)
        for nm, ch in (("Meadow", "r"), ("Forest", "g"), ("Savanna", "b"), ("Beach", "a"), ("Yard", "low"), ("Stones", "stones")):
            gi = E.GrassInput()
            gi.set_editor_property("name", nm)
            gi.set_editor_property("grass_type", types_[nm])
            gts.append((gi, nm, ch))
        go.set_editor_property("grass_types", [g[0] for g in gts])
        for _, nm, ch in gts:
            MEL.connect_material_expressions({"low": low, "stones": stones}.get(ch) or BL.mask(m, kinds, ch, -850, 1400), "", go, nm)
        if hole:
            m.set_editor_property("blend_mode", E.BlendMode.BLEND_MASKED)
            BL.out(m, expr(m, E.MaterialExpressionLandscapeVisibilityMask, -500, 1200), E.MaterialProperty.MP_OPACITY_MASK)
        BL.finish(m)
        return m
    finally:
        BL.GROUND_HLSL = keep
        BL._MAT_TARGET[0] = None
# ---- end of the ground material


# ---------------------------------------------------------------- what the stages get
def context():
    c = types.SimpleNamespace()
    c.meta = json.load(open(os.path.join(OUT, "fort_meta.json"), encoding="utf-8"))
    c.layout = json.load(open(os.path.join(BL.PROJ, "Tools", "fort_layout.json"), encoding="utf-8"))
    n, sp = c.meta["size"], c.meta["spacing_m"]
    x0, y0 = (v / 100.0 for v in c.meta["landscape_location_cm"][:2])
    raw = array.array("H", open(os.path.join(OUT, "fort_height.r16"), "rb").read())       # rows = y
    kz = c.meta["z_scale"] / 12800.0

    def hgt(j, i):
        return (raw[j * n + i] - 32768) * kz

    def H(x, y):
        """like the landscape: two triangles per quad, diagonal from corner 0,0 to 1,1"""
        u, v = min(max((x - x0) / sp, 0), n - 1.001), min(max((y - y0) / sp, 0), n - 1.001)
        i, j = int(u), int(v)
        fu, fv = u - i, v - j
        a, d = hgt(j, i), hgt(j + 1, i + 1)
        if fu > fv:
            b = hgt(j, i + 1)
            return a + (b - a) * fu + (d - b) * fv
        b = hgt(j + 1, i)
        return a + (b - a) * fv + (d - b) * fu

    def normal(x, y, r=1.5):
        dx, dy = (H(x + r, y) - H(x - r, y)) / (2 * r), (H(x, y + r) - H(x, y - r)) / (2 * r)
        k = 1 / math.sqrt(1 + dx * dx + dy * dy)
        return -dx * k, -dy * k, k

    def spawn(cls, at, rot=(0, 0, 0), label=None):
        return BL.spawn(cls, (at[0] * 100, at[1] * 100, at[2] * 100), rot, label)

    def dress(comp, mesh, materials, collide, cull, shadow):
        comp.set_static_mesh(mesh)
        for i, m in enumerate(materials or ()):
            if m:
                comp.set_material(i, m)
        if collide:
            comp.set_collision_profile_name("BlockAll")
        else:
            comp.set_collision_profile_name("NoCollision")
            comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        comp.set_editor_property("cast_shadow", bool(shadow))

    def mesh_actor(mesh, at, yaw=0.0, scale=1.0, label=None, materials=None, collide=True, cull=0, shadow=True):
        mesh = unreal.load_asset(mesh) if isinstance(mesh, str) else mesh
        a = spawn(unreal.StaticMeshActor, at, (0, yaw, 0), label or mesh.get_name())
        dress(a.static_mesh_component, mesh, materials, collide, cull, shadow)
        if cull:
            a.static_mesh_component.set_cull_distance(cull * 100.0)
        a.set_actor_scale3d(unreal.Vector(*scale) if isinstance(scale, (tuple, list)) else unreal.Vector(scale, scale, scale))
        return a

    def instances(mesh, places, label, collide=False, cull=0, shadow=True, materials=None):
        mesh = unreal.load_asset(mesh) if isinstance(mesh, str) else mesh
        if not places:
            return None
        xf = [p if isinstance(p, unreal.Transform) else unreal.Transform(unreal.Vector(p[0] * 100, p[1] * 100, p[2] * 100), unreal.Rotator(roll=0, pitch=0, yaw=p[3]), unreal.Vector(p[4], p[4], p[4])) for p in places]
        k = xf[0].translation
        a = BL.spawn(unreal.StaticMeshActor, (k.x, k.y, k.z), (0, 0, 0), label)
        sds, lib = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
        root = sds.k2_gather_subobject_data_for_instance(a)[0]
        h, _ = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.HierarchicalInstancedStaticMeshComponent))
        comp = lib.get_object(lib.get_data(h))
        dress(comp, mesh, materials, collide, cull, shadow)
        if cull:
            comp.set_cull_distances(int(cull * 80), int(cull * 100))
        comp.add_instances(xf, False, True)
        return a

    c.H, c.normal, c.slope = H, normal, lambda x, y: math.degrees(math.acos(min(1.0, normal(x, y)[2])))
    c.world = lambda x, y: (x + c.meta["centre"][0], y + c.meta["centre"][1])
    c.spawn, c.mesh, c.instances, c.log, c.BL = spawn, mesh_actor, instances, log, BL
    c.G = BL.load_shared()
    c.ground = lambda **k: ground_material(c, **k)
    return c


# ---------------------------------------------------------------- stages
def stage_landscape(c):
    m = c.meta
    land = unreal.IslandBuilderLibrary.create_landscape_with_holes(
        os.path.join(OUT, "fort_height.r16"), os.path.join(OUT, "fort_holes.r8"), m["size"], unreal.Vector(*m["landscape_location_cm"]),
        unreal.Vector(m["spacing_m"] * 100, m["spacing_m"] * 100, m["z_scale"]), ground_material(c), ground_material(c, hole=True), "Tormenta", -48.0)
    if not land:
        raise RuntimeError("no landscape")
    land.set_folder_path("Fort/landscape")
    land.tags = [unreal.Name("Fort")]


def stage_landmaterial(c):
    for a in actors():
        if isinstance(a, unreal.LandscapeProxy):
            a.set_editor_property("landscape_material", ground_material(c))
            a.set_editor_property("landscape_hole_material", ground_material(c, hole=True))


def actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def clear(name):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = [a for a in actors() if (str(a.get_folder_path()) + "/").startswith(f"Fort/{name}/") or name == "landscape" and isinstance(a, unreal.LandscapeProxy)]
    for a in old:
        eas.destroy_actor(a)
    if old:
        log(f"fort {name}: removed {len(old)} actors")


def landscape():
    return next((a for a in actors() if isinstance(a, unreal.Landscape)), None)


def grass_heights():
    """the grass of the landscape has to stand on the ground: saved from half loaded height textures it hung in the sky (round 14)"""
    for a in actors():
        if isinstance(a, unreal.Landscape):
            n = unreal.IslandBuilderLibrary.rebuild_grass(a, 6)          # Meadow, Forest, Savanna, Beach, Yard, Stones
            if n:
                raise RuntimeError(f"NOT saved: the landscape's grass of {n} components does not stand on the ground or does not grow at all")
            log("grass of the landscape stands on the ground")


def save_map():
    save = unreal.EditorLevelLibrary.save_current_level
    ok = save()
    marker = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Overhaul", "queue", "saving")
    t0 = time.time()
    try:
        while not ok and time.time() - t0 < 90:
            if os.path.isdir(os.path.dirname(marker)):
                open(marker, "w").close()
            time.sleep(5)
            ok = save()
    finally:
        if os.path.exists(marker):
            os.remove(marker)
    if not ok:
        raise RuntimeError("the map could NOT be saved, another program holds Content/Maps/Tormenta.umap")


def main():
    want = os.environ.get("SSF_STAGE", "all")
    names = [s for s in STAGES if s != "landmaterial"] if want == "all" else [s.strip() for s in want.split(",")]
    for n in names:
        if n not in STAGES:
            raise SystemExit(f"unknown stage {n}: " + ", ".join(STAGES))
    c = context()
    if not EAL.does_asset_exist(MAP) and "SSF_FORT_MAP" in os.environ:
        w = unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Tormenta")
        if not unreal.EditorLoadingAndSavingUtils.save_map(w, MAP):
            raise RuntimeError("no copy of the map")
    if EAL.does_asset_exist(MAP):
        unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    else:
        unreal.EditorLevelLibrary.new_level(MAP)
    if not unreal.EditorLevelLibrary.get_editor_world().get_path_name().startswith(MAP):
        raise RuntimeError("the level is not open: " + unreal.EditorLevelLibrary.get_editor_world().get_path_name())
    failed = []
    before = unreal.IslandBuilderLibrary.grass_fingerprint(landscape()) if landscape() else ""
    for n in names:
        t0 = time.time()
        fn = {"landscape": stage_landscape, "landmaterial": stage_landmaterial}.get(n)
        if not fn:
            if not os.path.exists(os.path.join(HERE, f"fort_{n}.py")):
                log(f"fort {n}: no module fort_{n}.py yet")
                continue
            try:
                sys.modules.pop(f"fort_{n}", None)
                fn = importlib.import_module(f"fort_{n}").build
            except Exception:  # noqa: BLE001
                log(f"fort {n} FAILED: " + traceback.format_exc())
                failed.append(n)
                continue
        if n != "landmaterial":
            clear(n)
        BL.STAGE[0] = f"Fort/{n}"
        try:
            fn(c)
        except Exception:  # noqa: BLE001        the other stages go on, and what they built is saved
            if len(names) == 1:
                raise
            log(f"fort {n} FAILED: " + traceback.format_exc())
            failed.append(n)
        finally:
            BL.STAGE[0] = None
        log(f"fort {n}: {time.time() - t0:.0f} s")
    grass_heights()
    after = unreal.IslandBuilderLibrary.grass_fingerprint(landscape()) if landscape() else ""
    log(f"grass of the landscape: {before} -> {after}")
    if before and before != after and not {"landscape", "landmaterial"} & set(names):
        raise RuntimeError("NOT saved: the landscape's grass came out differently, but no stage of the ground ran")
    save_map()
    for again in range(4):          # saving bakes the grass once more where Unreal thinks it is out of date: what lies in the file has to be what was checked
        stored = unreal.IslandBuilderLibrary.grass_fingerprint(landscape()) if landscape() else ""
        if stored == after:
            break
        if again == 3:
            raise RuntimeError("SAVED, but the landscape's grass changes with every save: do not use this map")
        log(f"grass of the landscape baked again by the save: {after} -> {stored}")
        grass_heights()
        after = unreal.IslandBuilderLibrary.grass_fingerprint(landscape())
        save_map()
    if before and before != after and not {"landscape", "landmaterial"} & set(names):
        raise RuntimeError("SAVED, but the save changed the landscape's grass, and no stage of the ground ran: do not use this map")
    # leave the map: an editor that has it open keeps the others from saving it
    unreal.EditorLoadingAndSavingUtils.load_map("/Engine/Maps/Entry")
    log("Tormenta saved" + (", FAILED stages: " + ", ".join(failed) if failed else ""))


if __name__ == "__main__":
    main()
