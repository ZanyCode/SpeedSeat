"""Material of the meadow that the game computes blade by blade (Source/SpeedSeatFlight/FieldGrass.*).

  UnrealEditor.exe SpeedSeatFlight.uproject /Engine/Maps/Entry -ExecutePythonScript=<abs path>/build_field_grass.py
  (env SSF_QUIT=1 closes the editor afterwards; no level build, about a minute)

All shape is in the vertex shader below: the mesh only brings the root of each blade, a place along / across it and dice.
Needs T_CrownNoise, T_GroundCover, T_TreeShade and T_IslandColor from build_level.py.
"""
import json
import os

import unreal

from mown_strip import MOWN

PROJ = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
PKG, NAME = "/Game/Flight/FieldGrass", "M_FieldGrass"
meta = json.load(open(os.path.join(PROJ, "Tools", "out", "island_meta.json")))
X0 = float(meta["landscape_location_cm"][0])
EXTENT = (meta["size"] - 1) * meta["spacing_m"] * 100.0

VERTEX = MOWN % "Root.xy" + r"""
// --- place ---
float2 cell = floor(Root.xy / 125.0);
float tileRnd = frac(52.9829189 * frac(dot(cell, float2(0.06711056, 0.00583715))));
float rank = Uv1.x, kind = Uv2.x, t = Uv0.x, s = Uv0.y;
float ra = frac(Uv1.y + tileRnd * 7.31), rb = frac(ra * 57.31 + rank * 13.7), rc = frac(rb * 71.7 + ra * 3.1);
float d = length(Rel);
float2 f = frac(Root.xy / H4);
// the same two triangles as the landscape
float2 rise = f.x >= f.y ? float2(H1 - H0, H3 - H1) : float2(H3 - H2, H2 - H0);
float ground = H0 + rise.x * f.x + rise.y * f.y;
float3 groundN = normalize(float3(-lerp(H1 - H0, H3 - H2, f.y) / H4, -lerp(H2 - H0, H3 - H1, f.x) / H4, 1.0));
float n1 = Noise.SampleLevel(NoiseSampler, Root.xy / 2300.0, 0).r;
float n2 = Noise.SampleLevel(NoiseSampler, Root.yx / 11000.0 + 0.37, 0).r;
float n3 = Noise.SampleLevel(NoiseSampler, Root.xy / 610.0 + 0.61, 0).r;
float n4 = Noise.SampleLevel(NoiseSampler, Root.yx / 1500.0 + 0.13, 0).r;
float2 kinds = Cover.SampleLevel(CoverSampler, (Root.xy - X0) / Extent, 0).rg;
// savanna: dry open land, where the colour map is more red than green (the same rule as in landscape_material, build_level.py)
float3 land = Col.SampleLevel(ColSampler, (Root.xy - X0) / Extent, 0).rgb;
float dryland = smoothstep(0.90, 1.02, land.r / max(land.g, 0.004));
float cover = lerp(kinds.x, saturate(kinds.x + kinds.y), dryland);          // the map counts half of the dry land as light forest

// under the closed roof of the forest no grass grows; the brownish forest floor would count as savanna
float roof = Shade.SampleLevel(ShadeSampler, (Root.xy - X0) / Extent, 0).r;
// (a group of palms lets grass through, thinner and lower; 0.78 is one palm crown, WriteTreeShade)
cover *= 1.0 - smoothstep(0.80, 0.97, roof);
float under = smoothstep(0.55, 0.85, roof);

// weeds on the gravel along the concrete: both edges of the runway and the rim of the apron, in groups with bare stretches, not where the
// taxiway joins them (metres in the frame of the runway, mown_strip.py)
float2 toApron = abs(float2(rAlong + 330.0, rAcross + 74.25)) - float2(127.0, 33.75);
float off = length(max(toApron, 0.0));
// the strip along the runway runs out unevenly into the mown grass: with a straight end it was a band
float rim = max(smoothstep(14.9, 15.2, abs(rAcross)) * (1.0 - smoothstep(16.0, 23.0, abs(rAcross) + (n4 - 0.5) * 9.0)) * step(abs(rAlong), 650.0), step(0.05, off) * (1.0 - smoothstep(1.2, 2.0, off)));
if (rAcross < 0.0 && rAcross > -44.0 && abs(rAlong + 300.0) < 14.0) rim = 0.0;
// the foot of the halls (village.py AIRFIELD): 1 m at the back and the sides, in front only beside the doors
if (rAcross < -108.0 && rAcross > -156.0 && rAlong > -484.0 && rAlong < -212.0)
{
    const float4 Hall[5] = { float4(-262.0, -142.0, 11.0, 11.0), float4(-275.1, -134.3, 2.1, 2.8), float4(-222.0, -136.5, 7.5, 6.5), float4(-380.0, -123.5, 9.6, 5.1), float4(-478.0, -118.0, 2.7, 2.7) };
    const float Open[5] = { 7.5, 99.0, 5.3, 99.0, 0.0 };      // half width of the free part of the front
    for (int i = 0; i < 5; ++i)
    {
        float2 e = abs(float2(rAlong, rAcross) - Hall[i].xy) - Hall[i].zw;
        float o = max(e.x, e.y);
        if (o < 0.05) { rim = 0.0; break; }
        if (o < 1.0 && !(rAcross > Hall[i].y + Hall[i].w && abs(rAlong - Hall[i].x) < Open[i])) rim = max(rim, 1.0 - o * 0.6);
    }
}
// concrete lead-ins of the hangars, fuel station, front of the terminal
if (rAcross < -106.0 && rAcross > -131.0 && ((rAlong > -273.0 && rAlong < -251.0) || (rAcross > -125.0 && rAlong > -229.0 && rAlong < -215.0)
    || (rAcross > -120.0 && ((rAlong > -343.0 && rAlong < -309.0) || (rAlong > -398.0 && rAlong < -362.0))))) rim = 0.0;
rim *= smoothstep(0.50, 0.66, n3 * 0.7 + n4 * 0.45);
// the mower does not reach round the edge lamps (places.py: every 1300 / 21 m, 16.5 m beside the centre line)
float2 lampAt = float2((abs(frac((rAlong + 650.0) / 61.905 + 0.5) - 0.5)) * 61.905, abs(rAcross) - 16.5);
float lamp = abs(rAlong) < 655.0 && abs(rAcross) < 20.0 ? smoothstep(0.16, 0.26, length(lampAt)) * (1.0 - smoothstep(0.5, 1.7, length(lampAt) + (n3 - 0.5) * 0.8)) : 0.0;
rim = max(rim, lamp);
cover = max(cover, rim);

// --- how many, how big ---
float keep = pow(300.0 / max(d, 1.0), 1.35) * min(1.0, pow(4000.0 / max(d, 1.0), 1.5));                    // FieldGrass.cpp: Near
float grow = saturate((keep - rank) / (0.15 * min(keep, 1.0)));
float edge = Far * min(1.0, 0.60 + 0.25 * n2 + 0.40 * n1);      // ragged over tens of metres: seen from standing height an even end was a straight line
float fade = saturate((d - edge * 0.28) / (edge * 0.70));
float thin = saturate((1.0 - fade) * 1.8 - rc * 0.8);
grow *= smoothstep(0.25, 0.65, cover + (rb - 0.5) * 0.35);
// no lawn: tussocks that stand out, low matted places between them, single blades far above the rest
float tussock = smoothstep(0.42, 0.72, n3) * (0.35 + 0.65 * n4);
float canopy = (6.0 + 12.0 * n1 + 8.0 * n2 * n2) * lerp(0.62, 2.0, tussock);
// mown some days ago: uneven, tussocks that came up again, worn patches
float regrown = smoothstep(0.47, 0.62, n3 * 0.62 + n4 * 0.40);
canopy = lerp(canopy, 4.0 + 5.0 * n4 + 19.0 * regrown * (0.4 + 0.6 * n1), mown);
grow *= 1.0 - mown * (1.0 - rim) * 0.9 * smoothstep(0.60, 0.66, n2 * 0.35 + n4 * 0.75);
canopy = lerp(canopy, 11.0 + 26.0 * n4 * n4 + 8.0 * n3 + 16.0 * lamp, rim);      // clumps the mower does not reach
// savanna grass stands in tall tufts with bare ground between them
// clumps: one in most cells of a turned and bent net of 1.35 m, each with its own size, height and colour; between them low, thin straw
float wild = dryland * (1.0 - mown) * (1.0 - rim);
float2 net = float2(Root.x * 0.829 - Root.y * 0.559, Root.x * 0.559 + Root.y * 0.829) / 135.0 + float2(n3, n4) * 1.6 + float2(n1, n2) * 3.0;
float2 cid = floor(net), at = frac(net);
float3 cr = frac(sin(float3(dot(cid, float2(127.1, 311.7)), dot(cid, float2(269.5, 183.3)), dot(cid, float2(419.2, 371.9)))) * 43758.547);
float2 out2 = at - (0.36 + 0.28 * cr.yz);
float cR = 0.24 + 0.20 * cr.x, cd = length(out2) / cR;
float here = step(cr.y, 0.42 + 0.75 * n2 + 0.35 * tussock + 0.4 * smoothstep(0.04, 0.25, roof));      // whole stretches without any; closer round trunks and bushes
float clump = wild * here * (1.0 - smoothstep(0.75, 1.25, cd + (rb - 0.5) * 0.35));
float clumpH = lerp(28.0, 88.0, cr.z * cr.z * 0.6 + 0.4 * n1) * (1.0 + 0.35 * smoothstep(0.04, 0.25, roof));
canopy = lerp(canopy, lerp(3.5 + 5.0 * n1, clumpH * (1.0 - 0.35 * saturate(cd)), clump), wild);
grow *= lerp(1.0, max(clump, step(rb, 0.10 + 0.32 * n4)), wild);
// turned back out of the net: the way from the middle of the clump
float2 outw = float2(out2.x * 0.829 + out2.y * 0.559, -out2.x * 0.559 + out2.y * 0.829) / cR;
// in the distance whole tufts drop out one by one, each at its own distance and getting lower: the savanna has no line where its grass stops
float own = edge * (0.26 + 0.74 * pow(frac(cr.y * 7.3 + cr.x * 3.1), 1.2));
float gone = smoothstep(0.62, 1.0, d / own + (rb - 0.5) * 0.16);
grow *= lerp(thin, 1.0 - gone, wild);
canopy *= 1.0 - 0.35 * gone * wild;
// just outside the mown strip the grass was never cut: taller tufts along its edge
float offCut = min(max(abs(rAcross) - 54.0 - edgeW, abs(rAlong) - 706.0), max(abs(rAlong + 352.5) - 164.0 - edgeA, abs(rAcross + 100.0) - 67.0 - edgeA));
canopy *= 1.0 + 0.9 * step(0.0, offCut) * (1.0 - smoothstep(5.0, 15.0, offCut + (n4 - 0.5) * 6.0)) * smoothstep(0.38, 0.62, n3);
// on sand: beach grass, fewer, taller and broader blades instead of a pale fuzz
float sandy = smoothstep(0.16, 0.30, dot(land, float3(0.30, 0.59, 0.11))) * (1.0 - mown) * (1.0 - rim);
grow *= 1.0 - sandy * step(0.42, rb * 0.5 + rc * 0.5 + 0.15 * tussock);
canopy *= 1.0 + 1.1 * sandy;
canopy *= 1.0 - 0.45 * under;
canopy *= 1.0 - 0.80 * smoothstep(0.05, 0.85, fade) * wild;      // lower and lower into the distance: at full height the last tufts drew a line across the savanna
canopy *= 1.0 - 0.35 * Calm * mown * (1.0 - rim);
grow *= 1.0 - Calm * max(mown, rim);      // too few and too broad for a lawn: the painted ground alone is calmer
float H = canopy * (0.35 + 0.62 * rb + 0.75 * pow(rc, 7.0) * (1.0 - mown));
float W = (1.0 - 0.38 * Calm * wild) * 0.25 * lerp(lerp(0.85, 1.35, tussock), 1.45, clump) * Wide * (1.0 + 1.1 * sandy) * pow(max(1.0, d / 540.0), 1.22) * (0.65 + 0.7 * rc) * (1.0 + 0.6 * mown * saturate(d / 1200.0));
float ang = Uv2.y + tileRnd * 6.2832;
float2 dir = float2(cos(ang), sin(ang));
// whole patches lie over to one side
float lodge = 6.2832 * n4 * 2.0;
dir = normalize(dir + float2(cos(lodge), sin(lodge)) * 1.1 * smoothstep(0.45, 0.8, n1) * (1.0 - mown) + outw * 2.2 * clump);
float b = lerp(0.2 + 1.15 * ra * ra + 0.45 * n1, 0.12 + 0.75 * saturate(cd) + 0.35 * ra, clump);      // upright in the middle, hanging over at the rim

// the player, or cut short around a parked model plane, with a ragged edge
float2 away = Root.xy - Push.xy;
float press = Push.w > 0.0 ? (1.0 - smoothstep(0.45, 1.0, length(away) / Push.w)) * step(abs(Root.z - Push.z), Push.w * 1.2 + 25.0) : 0.0;
grow *= 1.0 - Mown * saturate(press * 1.6 + (rb - 0.5) * 0.7 + (n3 - 0.5) * 0.9 - 0.15) * step(0.001, press);

// --- the curve of the blade ---
float3 p, tn;
float w;
if (kind > 0.5 && kind < 1.5)
{   // old blades lying in the sward
    float L = 6.0 + 7.0 * rb;
    p = float3(dir * L * t, 0.6 + 1.6 * rc * sin(3.1416 * t));
    tn = float3(dir, 0.0);
    w = W * 1.5 * (1.0 - t * t);
}
else
{
    bool stem = kind > 1.5;
    if (stem) { H = lerp(H * 1.3 + 6.0, H, mown); b *= 0.45; }
    p = float3(dir * H * b * 0.8 * t * t, H * (t - 0.33 * b * t * t));
    tn = float3(dir * b * 1.6 * t, 1.0 - 0.66 * b * t);
    w = W * (1.0 - pow(t, 2.4)) * (0.65 + 0.35 * saturate(t * 4.0));
    if (stem) w = (t > 0.69 && t < 0.95) ? max(0.17, W * 0.62) : W * 0.34 * (1.0 - 0.5 * t);
    // wind: gusts run over the meadow, every blade also trembles for itself
    float2 windDir = float2(0.86, 0.51);
    float gust = Noise.SampleLevel(NoiseSampler, (Root.xy - windDir * Time * 330.0) / 5200.0, 0).r;
    float sway = (gust * gust * 0.75 + 0.05 * sin(Time * (2.6 + 2.2 * ra) + ra * 40.0)) * t * t;
    float2 lean = windDir * sway * H * (stem ? 0.55 : 0.8);
    p.xy += lean;
    p.z -= dot(lean, lean) / (2.2 * H);
    // pressed down by the player
    p.xy += normalize(away + 0.01) * press * H * 0.75 * t;
    p.z *= lerp(1.0, 0.22, press);
}

// --- width and light ---
float3 toCam = -Rel / max(d, 1.0);
float3 side = float3(-dir.y, dir.x, 0.0);
float2 r2 = normalize(float2(-Rel.y, Rel.x) + 0.001);
if (dot(side.xy, r2) < 0.0) r2 = -r2;
side.xy = normalize(lerp(side.xy, r2, 0.65 * saturate(d / 900.0)));   // far blades show their flat side
float3 n = normalize(cross(side, tn));
if (dot(n, toCam) < 0.0) n = -n;
n = normalize(n + side * s * 0.6);
Nrm = normalize(lerp(n, groundN, lerp(0.45, 0.85, saturate(d / 2500.0))));
if (kind > 2.5)
{   // the felt: dives under the ground where the meadow ends
    // only under closed meadow (kinds.x; "cover" also counts light forest on brownish ground): in thin grass it lay over the leaf litter and stones of the landscape like flat clay
    // nor where the shade thins the blades: without them it was a smooth olive sheet under groups of palms
    float up = smoothstep(-0.05, 0.05, kinds.x - 0.66 - (n3 - 0.5) * 0.20) * (1.0 - smoothstep(0.30, 0.50, roof)) * saturate((1.0 - fade) * 12.0) * (1.0 - smoothstep(0.55, 0.9, dryland)) * (1.0 - mown) * (1.0 - step(0.01, rim)) * (1.0 - Mown * step(0.001, press));      // the lawn is painted on the ground already; none in the clearing around the parked model plane
    OutA = float4(0.0, 1.0, n1, cover);
    OutB = float4(kind, fade, 0.0, 0.0);
    Nrm = groundN;
    if (up < 0.02) return float3(0.0, 0.0, ground - 800.0);      // 14 cm were not enough where the drawn landscape is coarser than the sheet
    return float3(0.0, 0.0, ground + lerp(-14.0, lerp(1.4, 0.5, mown) + d * 0.0012, up));
}
float deep = saturate(p.z / max(min(canopy, H) * 0.85, 1.0));      // a short blade is not dark up to its tip
float ao = lerp(lerp(0.16, 1.0, deep), 0.8, 0.45 * saturate(d / 4000.0));
ao = lerp(ao, 1.0, fade);
ao = lerp(ao, 0.85, max(lerp(0.70, 0.30, wild) * Calm, 0.45 * mown * (1.0 - rim)));      // few broad blades (Niedrig) and mown ones shade no foot: they were dark spikes
float dry = step(clump > 0.5 ? cr.x * 0.6 + rc * 0.4 : rc, lerp(0.20 + 0.34 * saturate(n2 * 1.6 - 0.45) + 0.22 * tussock + 0.70 * mown * smoothstep(0.44, 0.60, n2 * 0.55 + n4 * 0.45), lerp(0.90, step(frac(cr.x * 5.7 + cr.z * 2.3), 0.76), clump), dryland));
OutA = float4(t, ao, saturate(ra * 0.5 + n1 * 0.45 + n4 * 0.35 - 0.1), dry);
OutB = float4(kind, fade, s, lerp(rb, cr.x * 0.75 + rb * 0.25, clump));
// a clump is dense at its foot: the roots move towards its middle
float2 pull = -outw * cR * 135.0 * 0.38 * clump;
return p * grow + side * w * s * grow + float3(pull, ground - 0.4 - dot(pull, groundN.xy) / groundN.z);
"""

# the colour of the far open land in the landscape material (FAR_MEADOW in build_level.py): the blades end in it
COLOR = "const float3 FAR_MEADOW = float3(1.08, 1.14, 1.06);\n" + MOWN % "Xy.xy" + r"""
float t = A.x, ao = A.y, hue = A.z, dry = A.w, kind = B.x, fade = B.y, s = B.z, r = B.w;
float dryland = smoothstep(0.90, 1.02, Ground.r / max(Ground.g, 0.004));      // as in the vertex shader
Ground = lerp(Ground, dot(Ground, float3(0.30, 0.59, 0.11)).xxx, 0.25);      // the ground material calms the meadow by the same share
float3 Sand = Ground;      // the far blades still turn into the real ground
Ground *= min(1.0, 0.17 / max(dot(Ground, float3(0.30, 0.59, 0.11)), 0.01));      // on white sand the grass itself was white
float3 green = lerp(float3(0.036, 0.092, 0.014), float3(0.125, 0.195, 0.036), hue);
green = lerp(green, Ground * float3(1.80, 1.90, 1.45), 0.62);
green = lerp(green, Ground * lerp(float3(1.25, 1.18, 1.05), float3(1.65, 1.55, 1.30), hue), 0.55 * mown);
green *= lerp(0.8, 1.2, t);
float3 straw = lerp(float3(0.26, 0.21, 0.095), float3(0.38, 0.32, 0.17), r);
straw = lerp(straw, Ground * lerp(1.0, 1.5, r), 0.5 * dryland) * lerp(1.0, lerp(0.55, 1.25, r) * lerp(0.42, 1.08, smoothstep(0.0, 0.6, t)), dryland);
// at the jeep course: straw as yellow as that of the tufts there, dark at the foot
float2 way = Xy.xy - float2(60000.0, -164000.0);
float course = (1.0 - smoothstep(17000.0, 25000.0, length(way * float2(1.4, 1.0)))) * dryland * (1.0 - mown);
straw = lerp(straw, lerp(float3(0.255, 0.190, 0.062), float3(0.42, 0.325, 0.125), r) * lerp(0.30, 1.06, smoothstep(0.0, 0.55, t)), 0.85 * course);
float3 c = lerp(green, straw, max(dry, 0.9 * course) * saturate(0.35 + t + course));
c = lerp(c, straw * 0.9, (1.0 - dry) * smoothstep(0.86, 1.0, t) * step(0.55, r) * (1.0 - 0.8 * mown));   // brown tips
if (kind > 0.5 && kind < 1.5) c = lerp(float3(0.10, 0.085, 0.04), float3(0.24, 0.19, 0.09), r);
if (kind > 1.5) c = lerp(float3(0.13, 0.17, 0.05), float3(0.24, 0.185, 0.095), smoothstep(0.55, 0.72, t));
if (kind > 2.5)
{
    // the close-up meadow ground of the landscape, in the shade of the blades
    float3 felt = Texture2DSample(Felt, FeltSampler, Xy.xy / 170.0).rgb * float3(0.17, 0.22, 0.16);
    felt = lerp(felt, dot(felt, float3(0.4, 0.5, 0.1)) * float3(0.86, 1.12, 0.34), 0.75);   // old, matted grass, not bare soil
    felt *= 0.55 + 0.9 * Texture2DSample(Noise, NoiseSampler, Xy.yx / 310.0).r;
    // seen from the air: the grain and the dark gaps of the grass that is too far away for blades
    float g1 = Texture2DSample(Noise, NoiseSampler, Xy.xy / 95.0).r, g2 = Texture2DSample(Noise, NoiseSampler, Xy.yx / 430.0 + 0.3).r;
    float grain = lerp(lerp(0.5, 1.3, smoothstep(0.25, 0.75, g1)) * lerp(0.72, 1.22, smoothstep(0.3, 0.7, g2)), 1.0, saturate(fade * 1.15));
    // towards the edge of the meadow it takes the colour of the bare ground, in patches
    float thin = max(1.0 - smoothstep(0.40, 0.95, dry + (g2 - 0.5) * 0.5), max(saturate(dryland * 1.7), mown));
    // never without a texture: the flat ground colour looks like clay
    float3 bare = Ground * lerp(0.62, 1.38, saturate(0.5 * g1 + 0.5 * Texture2DSample(Noise, NoiseSampler, Xy.yx / 37.0).r));
    return lerp(grain, 1.0, thin) * lerp(felt, bare * lerp(float3(1.25, 1.0, 1.05), lerp(FAR_MEADOW, float3(1.14, 1.0, 1.1), mown), fade), saturate(max(fade * 1.6, thin)));
}
c *= lerp(0.78, 1.0, saturate(abs(s) * 1.6));                                         // midrib
c *= ao * 1.4;
// on dry land in the straw of the far ground (GROUND_HLSL in build_level.py has the same colour)
float3 away = lerp(Sand * lerp(FAR_MEADOW, float3(1.10, 1.10, 1.10), mown), float3(0.240, 0.195, 0.105) * lerp(0.82, 1.18, r), dryland * (1.0 - mown));
// single blades in the colour of the ground under them: on the mown strip and on Niedrig they lay on it like confetti
float own = max(mown * lerp(0.45, 0.88, Calm), Calm * lerp(lerp(0.75, 0.25, dryland), lerp(0.35, 0.10, dryland), saturate(t * 1.6)));
c = lerp(c, away * lerp(0.82, 1.14, r * 0.5 + t * 0.5), own * (1.0 - step(0.5, kind) * 0.3));
away = lerp(away, float3(0.285, 0.220, 0.092) * lerp(0.75, 1.2, r), 0.6 * course);
return lerp(c, away, pow(fade, 0.65));
"""


def expr(m, cls, x=0, y=0):
    return MEL.create_material_expression(m, cls, x, y)


def scalar(m, name, v):
    e = expr(m, unreal.MaterialExpressionScalarParameter)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", v)
    return e


def const(m, v):
    e = expr(m, unreal.MaterialExpressionConstant)
    e.set_editor_property("r", v)
    return e


def custom(m, code, inputs, out_type, extra=()):
    e = expr(m, unreal.MaterialExpressionCustom)
    ins = []
    for n in inputs:
        i = unreal.CustomInput()
        i.set_editor_property("input_name", n)
        ins.append(i)
    e.set_editor_property("inputs", ins)
    outs = []
    for n, t in extra:
        o = unreal.CustomOutput()
        o.set_editor_property("output_name", n)
        o.set_editor_property("output_type", t)
        outs.append(o)
    e.set_editor_property("additional_outputs", outs)
    e.set_editor_property("output_type", out_type)
    e.set_editor_property("code", code)
    for n, (src, pin) in inputs.items():
        if not MEL.connect_material_expressions(src, pin, e, n):
            raise RuntimeError(f"cannot connect {n}")
    return e


def main():
    full = f"{PKG}/{NAME}"
    if EAL.does_asset_exist(full):
        m = unreal.load_asset(full)
        MEL.delete_all_material_expressions(m)
    else:
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, PKG, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("two_sided", True)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property("tangent_space_normal", False)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    W = unreal.WorldPositionIncludedOffsets
    wp = expr(m, unreal.MaterialExpressionWorldPosition)
    wp.set_editor_property("world_position_shader_offset", W.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    root = expr(m, unreal.MaterialExpressionTruncateLWC)
    MEL.connect_material_expressions(wp, "", root, "")
    rel = expr(m, unreal.MaterialExpressionWorldPosition)
    rel.set_editor_property("world_position_shader_offset", W.WPT_CAMERA_RELATIVE_NO_OFFSETS)
    uv = []
    for i in range(3):
        u = expr(m, unreal.MaterialExpressionTextureCoordinate)
        u.set_editor_property("coordinate_index", i)
        uv.append(u)
    data = []
    for i in range(5):
        c = expr(m, unreal.MaterialExpressionPerInstanceCustomData)
        c.set_editor_property("data_index", i)
        c.set_editor_property("const_default_value", 0.0 if i < 4 else 125.0)
        data.append(c)
    noise, cover = expr(m, unreal.MaterialExpressionTextureObject), expr(m, unreal.MaterialExpressionTextureObject)
    noise.set_editor_property("texture", unreal.load_asset("/Game/Flight/Textures/T_CrownNoise"))
    cover.set_editor_property("texture", unreal.load_asset("/Game/Flight/Textures/T_GroundCover"))
    shade = expr(m, unreal.MaterialExpressionTextureObject)
    shade.set_editor_property("texture", unreal.load_asset("/Game/Flight/Textures/T_TreeShade"))
    for e in (noise, cover, shade):
        tx = e.get_editor_property("texture")
        tc = unreal.TextureCompressionSettings
        cs = tx.get_editor_property("compression_settings")
        st = unreal.MaterialSamplerType
        e.set_editor_property("sampler_type", st.SAMPLERTYPE_LINEAR_GRAYSCALE if cs == tc.TC_GRAYSCALE else st.SAMPLERTYPE_MASKS if cs == tc.TC_MASKS else st.SAMPLERTYPE_LINEAR_COLOR)
        unreal.log_warning(f"[field_grass] {tx.get_name()}: {cs}, srgb {tx.get_editor_property('srgb')}")
    felt = expr(m, unreal.MaterialExpressionTextureObject)
    felt.set_editor_property("texture", unreal.load_asset("/Game/Flight/Textures/forrest_ground_01_diff_2k"))
    colour = expr(m, unreal.MaterialExpressionTextureObject)
    colour.set_editor_property("texture", unreal.load_asset("/Game/Flight/Textures/T_IslandColor"))
    push = expr(m, unreal.MaterialExpressionVectorParameter)
    push.set_editor_property("parameter_name", "Push")
    push.set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))
    time = expr(m, unreal.MaterialExpressionTime)
    f3, f4 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT4
    calm = scalar(m, "Calm", 0.0)
    ins = {"Root": (root, ""), "Rel": (rel, ""), "Time": (time, ""), "Uv0": (uv[0], ""), "Uv1": (uv[1], ""), "Uv2": (uv[2], ""),
           "Far": (scalar(m, "Far", 7500.0), ""), "Wide": (scalar(m, "Wide", 1.0), ""), "Calm": (calm, ""), "Push": (push, "RGBA"), "Mown": (scalar(m, "Mown", 0.0), ""),
           "Noise": (noise, ""), "Cover": (cover, ""), "Shade": (shade, ""), "Col": (colour, ""), "X0": (const(m, X0), ""), "Extent": (const(m, EXTENT), "")}
    for i in range(5):
        ins[f"H{i}"] = (data[i], "")
    v = custom(m, VERTEX, ins, f3, (("OutA", f4), ("OutB", f4), ("Nrm", f3)))
    MP = unreal.MaterialProperty
    MEL.connect_material_property(v, "return", MP.MP_WORLD_POSITION_OFFSET)

    def to_pixel(pin):
        e = expr(m, unreal.MaterialExpressionVertexInterpolator)
        if not MEL.connect_material_expressions(v, pin, e, ""):
            raise RuntimeError("cannot connect " + pin)
        return e
    a, b, n = to_pixel("OutA"), to_pixel("OutB"), to_pixel("Nrm")
    # colour of the ground under it
    muv = custom(m, "return (Root.xy - X0) / Extent;", {"Root": (root, ""), "X0": (const(m, X0), ""), "Extent": (const(m, EXTENT), "")},
                 unreal.CustomMaterialOutputType.CMOT_FLOAT2)
    g = expr(m, unreal.MaterialExpressionTextureSample)
    g.set_editor_property("texture", unreal.load_asset("/Game/Flight/Textures/T_IslandColor"))
    MEL.connect_material_expressions(muv, "", g, "UVs")
    col = custom(m, COLOR, {"A": (a, ""), "B": (b, ""), "Ground": (g, "RGB"), "Noise": (noise, ""), "Felt": (felt, ""), "Xy": (root, ""), "Calm": (calm, "")}, f3)
    MEL.connect_material_property(col, "", MP.MP_BASE_COLOR)
    sss = custom(m, "return Col * float3(0.52, 0.70, 0.20) * (Kind.x > 0.5 ? 0.3 : 1.0) * (1.0 - Kind.y);", {"Col": (col, ""), "Kind": (b, "")}, f3)
    MEL.connect_material_property(sss, "", MP.MP_SUBSURFACE_COLOR)
    nn = expr(m, unreal.MaterialExpressionNormalize)
    MEL.connect_material_expressions(n, "", nn, "")
    MEL.connect_material_property(nn, "", MP.MP_NORMAL)
    rough = custom(m, "return lerp(0.48, 0.85, saturate(B.y + (B.x > 2.5 ? 1.0 : B.x > 0.5 ? 0.5 : 0.0) + (1.0 - A.y) * 0.5));", {"A": (a, ""), "B": (b, "")},
                   unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    MEL.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    spec = custom(m, "return lerp(B.x > 2.5 ? 0.0 : 0.38 * A.y, 0.3, B.y * B.y);", {"A": (a, ""), "B": (b, "")}, unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    MEL.connect_material_property(spec, "", MP.MP_SPECULAR)
    occ = custom(m, "return A.y;", {"A": (a, "")}, unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    MEL.connect_material_property(occ, "", MP.MP_AMBIENT_OCCLUSION)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    unreal.log_warning("[field_grass] saved " + full)


# ---------------------------------------------------------------- flowers and insects (FieldFlora.*, FloraShapes.*)
FLORA_VERTEX = MOWN % "float2(C0, C1)" + r"""
float3 root = float3(C0, C1, C2), p = World - root;
bool plant = C6 > 0.0;
float d = length(Rel - p);
float gust = Noise.SampleLevel(NoiseSampler, (root.xy - float2(0.86, 0.51) * Time * 330.0) / 5200.0, 0).r;
float sway = gust * gust * 0.75 + 0.07 * sin(Time * (2.2 + 1.6 * C3) + C3 * 40.0);
float2 lean = float2(0.86, 0.51) * sway * (plant ? Uv0.x * C4 : C4);     // an insect leans like the flower it sits on
float3 q = p;
q.xy += lean;
q.z -= dot(lean, lean) / (2.2 * max(p.z, 6.0));
float ao = 1.0;
if (plant)
{
    float2 away = root.xy - Push.xy;
    float press = Push.w > 0.0 ? (1.0 - smoothstep(0.45, 1.0, length(away) / Push.w)) * step(abs(root.z - Push.z), Push.w * 1.2 + 25.0) : 0.0;
    q.xy += normalize(away + 0.01) * press * max(p.z, 0.0) * 0.6;
    q.z *= lerp(1.0, 0.22, press);
    q *= 1.0 - smoothstep(0.3, 0.6, mown);
    q *= 1.0 - Mown * smoothstep(0.1, 0.45, press + (C3 - 0.5) * 0.25);
    q *= 1.0 - smoothstep(0.76, 0.98, d / C6 + (C3 - 0.5) * 0.12);
    ao = lerp(0.38, 1.0, smoothstep(0.0, 24.0 * C4, p.z + length(p.xy) * 0.25));
}
OutA = float4(ao, C3, C7, plant ? 1.0 : 0.0);
return q - p;
"""

FLORA_COLOR = r"""
float3 c = float3(Uv1.xy, Uv2.x);
float3 leaf = c * lerp(float3(0.92, 0.84, 0.80), float3(1.40, 1.10, 0.90), A.y);
float3 petal = c * lerp(0.88, 1.06, A.y);
return saturate(lerp(c, lerp(leaf, petal, Uv0.y), A.w)) * A.x;
"""


def flora():
    full = f"{PKG}/M_FieldFlora"
    if EAL.does_asset_exist(full):
        m = unreal.load_asset(full)
        MEL.delete_all_material_expressions(m)
    else:
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_FieldFlora", PKG, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("two_sided", True)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    W = unreal.WorldPositionIncludedOffsets
    wp = expr(m, unreal.MaterialExpressionWorldPosition)
    wp.set_editor_property("world_position_shader_offset", W.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    world = expr(m, unreal.MaterialExpressionTruncateLWC)
    MEL.connect_material_expressions(wp, "", world, "")
    rel = expr(m, unreal.MaterialExpressionWorldPosition)
    rel.set_editor_property("world_position_shader_offset", W.WPT_CAMERA_RELATIVE_NO_OFFSETS)
    uv = []
    for i in range(3):
        u = expr(m, unreal.MaterialExpressionTextureCoordinate)
        u.set_editor_property("coordinate_index", i)
        uv.append(u)
    noise = expr(m, unreal.MaterialExpressionTextureObject)
    tx = unreal.load_asset("/Game/Flight/Textures/T_CrownNoise")
    noise.set_editor_property("texture", tx)
    st, tc = unreal.MaterialSamplerType, unreal.TextureCompressionSettings
    cs = tx.get_editor_property("compression_settings")
    noise.set_editor_property("sampler_type", st.SAMPLERTYPE_LINEAR_GRAYSCALE if cs == tc.TC_GRAYSCALE else st.SAMPLERTYPE_MASKS if cs == tc.TC_MASKS else st.SAMPLERTYPE_LINEAR_COLOR)
    push = expr(m, unreal.MaterialExpressionVectorParameter)
    push.set_editor_property("parameter_name", "Push")
    push.set_editor_property("default_value", unreal.LinearColor(0, 0, 0, 0))
    f3, f4 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT4
    ins = {"World": (world, ""), "Rel": (rel, ""), "Time": (expr(m, unreal.MaterialExpressionTime), ""), "Uv0": (uv[0], ""), "Push": (push, "RGBA"), "Mown": (scalar(m, "Mown", 0.0), ""), "Noise": (noise, "")}
    for i in range(8):
        c = expr(m, unreal.MaterialExpressionPerInstanceCustomData)
        c.set_editor_property("data_index", i)
        ins[f"C{i}"] = (c, "")
    v = custom(m, FLORA_VERTEX, ins, f3, (("OutA", f4),))
    MP = unreal.MaterialProperty
    MEL.connect_material_property(v, "return", MP.MP_WORLD_POSITION_OFFSET)
    a = expr(m, unreal.MaterialExpressionVertexInterpolator)
    if not MEL.connect_material_expressions(v, "OutA", a, ""):
        raise RuntimeError("cannot connect OutA")
    col = custom(m, FLORA_COLOR, {"A": (a, ""), "Uv0": (uv[0], ""), "Uv1": (uv[1], ""), "Uv2": (uv[2], "")}, f3)
    MEL.connect_material_property(col, "", MP.MP_BASE_COLOR)
    sss = custom(m, "return Col * lerp(float3(0.50, 0.66, 0.20), float3(0.55, 0.50, 0.50), Uv0.y);", {"Col": (col, ""), "Uv0": (uv[0], "")}, f3)
    MEL.connect_material_property(sss, "", MP.MP_SUBSURFACE_COLOR)
    glow = custom(m, "return float3(Uv1.xy, Uv2.x) * Uv2.y * A.z * 60.0;", {"A": (a, ""), "Uv1": (uv[1], ""), "Uv2": (uv[2], "")}, f3)
    MEL.connect_material_property(glow, "", MP.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(custom(m, "return lerp(0.40, 0.75, saturate(Uv0.y + saturate(Uv1.x * 1.4 - Uv1.y)));", {"Uv0": (uv[0], ""), "Uv1": (uv[1], "")}, unreal.CustomMaterialOutputType.CMOT_FLOAT1), "", MP.MP_ROUGHNESS)      # green leaves shine, petals and straw do not
    MEL.connect_material_property(const(m, 0.42), "", MP.MP_SPECULAR)
    occ = custom(m, "return A.x;", {"A": (a, "")}, unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    MEL.connect_material_property(occ, "", MP.MP_AMBIENT_OCCLUSION)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    unreal.log_warning("[field_grass] saved " + full)


try:
    main()
    flora()
finally:
    if os.environ.get("SSF_QUIT") == "1":
        unreal.SystemLibrary.quit_editor()
