"""Builds the level of the military island: /Game/Maps/Tormenta (plan: Tools/dev/FORT.md). Start it with

    python Tools/dev/ssf.py fort landscape,nature        stages one by one, `all` for everything
    python Tools/dev/ssf.py fort buildings

Stages: landscape, landmaterial (only the material of the ground), sea, nature, roads, buildings, vehicles, people, life, effects. A stage replaces only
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
MAP = "/Game/Maps/Tormenta"
MATS = "/Game/Flight/Fort/Terrain"
STAGES = ("landscape", "landmaterial", "sea", "nature", "roads", "buildings", "vehicles", "people", "life", "effects")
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
    used = """if (max(yard, Bs.b) > 0.01)
{   // used ground (Tools/make_fort_ground.py): rolled gravel in yard, quay and round the houses, trodden earth in the camp, tyre tracks, oil
    float far = 1 - smoothstep(25.0, 110.0, d), wear = (G.C(Crown, q, qx, qy, 61.0).r - 0.45) * 0.55 + (G.C(Crown, p, px, py, 17.0).r - 0.45) * 0.35 + (m2.b - 0.3) * 0.3;          // fields of 60 and 17 m, not spots
    float3 s1 = G.C(PebT, q, qx, qy, 0.62).rgb / G.Mean(PebT), s2 = G.C(SoilT, p, px, py, 2.3).rgb / G.Mean(SoilT);
    float grain = lerp(1.0, clamp(dot(s1, 0.333), 0.45, 1.7), 0.75 * far);          // stones of 2 to 6 cm; only their brightness, the scan is spotted with lichen
    float3 stone = lerp(float3(0.262, 0.236, 0.198), float3(0.176, 0.160, 0.138), smoothstep(-0.10, 0.16, wear)) * grain;
    float3 soil = lerp(float3(0.236, 0.186, 0.130), float3(0.162, 0.126, 0.090), smoothstep(-0.12, 0.14, wear)) * lerp(1.0.xxx, clamp(s2, 0.55, 1.5), 0.7 * lerp(0.4, 1.0, far));
    float gr = smoothstep(0.25, 0.75, Bs.r + (grain - 1) * 0.35 + wear * 0.5);          // stones spread out at the edge instead of a blurred line
    float3 bc = lerp(soil, stone, gr);
    float press = smoothstep(0.03, 0.40, Bs.b);
    bc = lerp(bc, soil * 0.62, press * 0.80);          // wheels press the stones into the earth
    float oil = smoothstep(0.52, 0.85, Bs.b + (grain - 1) * 0.12);
    bc *= lerp(1.0.xxx, float3(0.26, 0.25, 0.25), oil);
    float on = smoothstep(0.15, 0.6, yard + wear * 0.6);
    col = lerp(col, bc, on); rough = lerp(rough, lerp(0.92, 0.45, oil), on); Nw = normalize(lerp(Nw, Nv, on * (0.55 + 0.3 * oil)));
}
"""
    track = """float yard = max(Bs.r, Bs.g);
{   // tracks: pale dust, two darker ruts, gravel and tufts between and beside them; the sea keeps the foot of the rock dark and wet
    float lat = abs(Rd * 2 - 1) * 9.0, edge = lat + (m1.b - 0.3) * 2.2 + (m2.b - 0.3) * 1.6, on = smoothstep(4.0, 2.9, edge) * smoothstep(0.15, 0.4, Ms.b) * (1 - smoothstep(0.2, 0.7, yard));
    if (on > 0.01)
    {
        float3 g1 = lerp(1.0.xxx, dot(G.C(PebT, q, qx, qy, 0.75).rgb / G.Mean(PebT), 0.333).xxx, 0.8);
        float rut = smoothstep(0.55, 0.15, abs(lat - 1.0 + (m2.b - 0.3) * 0.5)), mid = smoothstep(0.65, 0.15, lat) * smoothstep(0.22, 0.42, m1.b + m2.b * 0.4), side = smoothstep(2.0, 3.2, lat);
        float3 tc = lerp(float3(0.330, 0.262, 0.178), float3(0.205, 0.160, 0.112), max(rut, side * 0.6));
        tc = lerp(tc, float3(0.120, 0.118, 0.050), mid * 0.65) * lerp(1.0.xxx, clamp(g1, 0.4, 1.8), lerp(0.95, 0.35, rut) * (1 - 0.7 * smoothstep(60.0, 300.0, d)));
        col = lerp(col, tc, on * 0.92); rough = lerp(rough, 0.88, on); Nw = normalize(lerp(Nw, Nv, on * 0.6));
    }
    float litter = smoothstep(0.35, 0.8, Ms.r) * (1 - wSand);      // the floor of the wood: warm fallen leaves, not blue mud
    col = lerp(col, col * float3(1.95, 1.50, 1.02), litter);
    float zone = G.C(Crown, p, px, py, 137.0).r * 0.6 + G.C(Crown, q, qx, qy, 390.0).r * 0.4, bare = smoothstep(0.2, 0.7, wLava);      // flows of different age: rust, pale ash, black
    col *= lerp(1.0.xxx, lerp(lerp(float3(0.62, 0.62, 0.64), 1.0.xxx, smoothstep(0.30, 0.42, zone)), lerp(float3(1.45, 1.36, 1.18), float3(1.55, 1.05, 0.72), smoothstep(0.35, 0.6, m2.b)), smoothstep(0.50, 0.66, zone)), bare);
    float drift = smoothstep(0.30, 0.05, abs(wp.z - 1.05 - (m2.b - 0.3) * 1.6)) * smoothstep(0.34, 0.62, m1.b + (G.Pick - 0.5) * 0.5) * wSand;      // weed and bits of wood where the last tide ended
    col *= lerp(1.0.xxx, float3(0.46, 0.38, 0.27), drift);
    float wz = (1 - smoothstep(1.2, 3.4, wp.z + (m2.b - 0.3) * 4.0)) * smoothstep(-1.0, 0.0, wp.z) * (1 - wSand) * smoothstep(0.93, 0.80, Nv.z);
    col *= lerp(1.0, 0.42, wz); rough = lerp(rough, 0.42, wz);
}
"""
    return BL.GROUND_HLSL.replace(end, track + "{ float hi = max(col.r, max(col.g, col.b)), lo = min(col.r, min(col.g, col.b)); col *= lerp(1.0.xxx, float3(1.06, 1.05, 0.74), 1 - smoothstep(0.25, 0.55, (hi - lo) / max(hi, 0.001))); }\n" + used + end)


BASE = (-1000.0, -600.0, 1600.0)          # Tools/make_fort_ground.py: corner (local m) and side of the square with the used ground


def map_texture(name, srgb):
    t = tex(os.path.join(OUT, "textures", name + ".png"), srgb=srgb)
    clamp = unreal.TextureAddress.TA_CLAMP
    if t.address_x != clamp or not t.never_stream or t.compression_settings != unreal.TextureCompressionSettings.TC_BC7:
        t.set_editor_property("address_x", clamp)
        t.set_editor_property("never_stream", True)          # the grass is placed from these maps: from a blurred mip it grew on runway, slabs and in the houses
        t.set_editor_property("address_y", clamp)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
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
    res = {}
    for nm in ("Meadow", "Forest", "Savanna", "Beach", "Yard"):
        of = "Savanna" if nm == "Yard" else nm
        path = f"{MATS}/GT_Fort{nm}"
        gt = unreal.load_asset(path) if EAL.does_asset_exist(path) else EAL.duplicate_asset("/Game/Flight/Vegetation/Ground/GT_" + of, path)
        vs = unreal.load_asset("/Game/Flight/Vegetation/Ground/GT_" + of).get_editor_property("grass_varieties")
        new = []
        for v in vs:
            if nm == "Beach" and "Tuft" in v.get_editor_property("grass_mesh").get_name():          # single tufts on bare sand looked dropped
                continue
            mats = [s.material_interface for s in v.get_editor_property("grass_mesh").static_materials]
            to = [next((swap[k] for k in sorted(swap, key=len, reverse=True) if m and m.get_name().split("_Fort")[0].startswith(k + "_") or m and m.get_name() == k), m) for m in mats]
            if to != mats:
                v.set_editor_property("override_materials", to)
            if nm == "Yard":          # weeds beside fences and roads stay below the knee
                for k in ("scale_x", "scale_y", "scale_z"):
                    s = v.get_editor_property(k)
                    v.set_editor_property(k, unreal.FloatInterval(s.min * 0.5, s.max * 0.45))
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
    log(f"grass types: {sum(1 for g in res.values() for v in g.get_editor_property('grass_varieties') if v.get_editor_property('override_materials'))} kinds take the colour of this island")
    return res


def ground_material(c, hole=False, rock=False):
    """The ground of the main island with the maps of this one. `hole`: masked, only for the few components with an opening."""
    t = c.G["t"]
    maps = [map_texture(n, s) for n, s in (("T_FortColor", True), ("T_FortMasks", False), ("T_FortCover", False), ("T_FortBase", False))]
    m0 = c.meta["landscape_location_cm"]
    ext = (c.meta["size"] - 1) * c.meta["spacing_m"] * 100.0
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
        for s, x in ((cm, 0), (ms, 1), (gc, 1), (bs, 1)):
            s.set_editor_property("sampler_type", E.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR if x else E.MaterialSamplerType.SAMPLERTYPE_COLOR)
        rel = expr(m, E.MaterialExpressionWorldPosition, -2400, 700)
        rel.set_editor_property("world_position_shader_offset", E.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE)
        ddx, ddy = expr(m, E.MaterialExpressionDDX, -2100, 700), expr(m, E.MaterialExpressionDDY, -2100, 800)
        MEL.connect_material_expressions(rel, "", ddx, "")
        MEL.connect_material_expressions(rel, "", ddy, "")
        ins = {"P": (wp, ""), "VN": (expr(m, E.MaterialExpressionVertexNormalWS, -2100, 900), ""), "PX": (ddx, ""), "PY": (ddy, ""),
               "Dist": (expr(m, E.MaterialExpressionPixelDepth, -2100, 1000), ""), "Cm": (cm, "RGB"), "CmA": (cm, "A"), "Ms": (ms, "RGB"), "MsA": (ms, "A"), "Gc": (gc, "RGB"), "GcA": (const(m, 0.0, -2100, 1100), ""), "Rd": (gc, "A"), "Bs": (bs, "RGBA"), "Ts": (ms, "G")}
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
return w * smoothstep(0.10, 0.16, w) * smoothstep(0.62, 0.92, Bs.a);""",
                        {"Bs": (bs, "RGBA"), "Cm": cm, "Ms": (ms, "RGBA"), "Gc": gc, "Soil": soil, "N": ins["VN"][0], "P": BL.hlsl(m, "return LWCToFloat(P);", {"P": wp}, "FLOAT3", -1300, 1500)}, "FLOAT4", -1100, 1300)
        low = BL.hlsl(m, "return smoothstep(0.20, 0.42, Bs.a) * (1 - smoothstep(0.62, 0.85, Bs.a)) * smoothstep(0.70, 0.82, N.z) * (1 - Ms.a) * (1 - Ms.r);", {"Bs": (bs, "RGBA"), "Ms": (ms, "RGBA"), "N": ins["VN"][0]}, "FLOAT1", -1100, 1600)
        go = expr(m, E.MaterialExpressionLandscapeGrassOutput, -600, 2400)
        gts, types_ = [], grass_types(maps, m0, ext)
        for nm, ch in (("Meadow", "r"), ("Forest", "g"), ("Savanna", "b"), ("Beach", "a"), ("Yard", "")):
            gi = E.GrassInput()
            gi.set_editor_property("name", nm)
            gi.set_editor_property("grass_type", types_[nm])
            gts.append((gi, nm, ch))
        go.set_editor_property("grass_types", [g[0] for g in gts])
        for _, nm, ch in gts:
            MEL.connect_material_expressions(BL.mask(m, kinds, ch, -850, 1400) if ch else low, "", go, nm)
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


def main():
    want = os.environ.get("SSF_STAGE", "all")
    names = [s for s in STAGES if s != "landmaterial"] if want == "all" else [s.strip() for s in want.split(",")]
    for n in names:
        if n not in STAGES:
            raise SystemExit(f"unknown stage {n}: " + ", ".join(STAGES))
    c = context()
    if EAL.does_asset_exist(MAP):
        unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    else:
        unreal.EditorLevelLibrary.new_level(MAP)
    if not unreal.EditorLevelLibrary.get_editor_world().get_path_name().startswith(MAP):
        raise RuntimeError("the level is not open: " + unreal.EditorLevelLibrary.get_editor_world().get_path_name())
    failed = []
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
    # leave the map: an editor that has it open keeps the others from saving it
    unreal.EditorLoadingAndSavingUtils.load_map("/Engine/Maps/Entry")
    log("Tormenta saved" + (", FAILED stages: " + ", ".join(failed) if failed else ""))


if __name__ == "__main__":
    main()
