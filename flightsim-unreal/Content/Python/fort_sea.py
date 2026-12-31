"""Stage "sea" of the military island (build_fort.py): its water.

The sea of the main island reads its maps (distance to the shore, reef, depth) only inside that island's square. Here the same material is made
once more, with a second square: T_FortSea and T_FortDepth (Tools/make_seamaps.py fort). A branch picks one pair of maps, so a pixel reads as
many textures as before. The recipe is taken from build_level.water_material and changed on the way into the shader: the main island's own sea,
its material and its map stay as they are. The game shows this sea instead of the other one while the camera is near (FortLevel.cpp).
The modelled breakers: Tools/build_breakers.py fort.
"""
import hashlib
import os

import unreal

import build_level as BL


def maps():
    import build_fort as F
    out = []
    for n, c in (("T_FortSea", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP), ("T_FortDepth", unreal.TextureCompressionSettings.TC_GRAYSCALE)):
        t = F.tex(os.path.join(BL.TOOLS_OUT, "textures", n + ".png"), srgb=False)
        if t.compression_settings != c or t.address_x != unreal.TextureAddress.TA_CLAMP or t.srgb:
            for k, v in (("compression_settings", c), ("srgb", False), ("address_x", unreal.TextureAddress.TA_CLAMP), ("address_y", unreal.TextureAddress.TA_CLAMP)):
                t.set_editor_property(k, v)
            unreal.EditorAssetLibrary.save_loaded_asset(t)
        out.append(t)
    return out


def patch(code, own, sea2, depth2, square, main):
    """HLSL of the main island's sea -> the same with two squares. `own`: which texture the name M is in this node ("sea" / "depth")"""
    x0, ext = f"{main['x0']:.1f}", f"{main['extent']:.1f}"
    fx, fy, fe = square
    n = 0

    def swap(old, new, most=9):
        nonlocal code, n
        k = code.count(old)
        if k:
            code = code.replace(old, new)
            n += k
    pick = "[branch] if (FORT) {a} = Texture2DSample{lv}({t}2, {t}Sampler, uv{l}); else {a} = Texture2DSample{lv}({t}, {t}Sampler, uv{l});"
    for w in ("LWCToFloat(P).xy", "w", "p * 100.0"):
        old = f"({w} - {x0}) / {ext}"
        if f"uv = {old}" in code:
            i = code.index(f"uv = {old}")
            i = code.rindex("float2", 0, i)
            code = code[:i] + f"bool FORT = ({w}).y > 700000.0; " + code[i:]
            swap(old, f"FORT ? ({w} - float2({fx:.1f}, {fy:.1f})) / {fe:.1f} : {old}")
    if own:          # pixel shader; derivatives before the branch
        for a, tail in (("float4 s = Texture2DSample(M, MSampler, uv);", "s"), ("float d = Texture2DSample(M, MSampler, uv).r;", "d")):
            r = ".r" if tail == "d" else ""
            swap(a, f"float2 gx = ddx(uv), gy = ddy(uv); {a.split()[0]} {tail}; [branch] if (FORT) {tail} = Texture2DSampleGrad(M2, MSampler, uv, gx, gy){r}; else {tail} = Texture2DSampleGrad(M, MSampler, uv, gx, gy){r};")
    for a in ("float4 S = Texture2DSampleLevel(M, MSampler, uv, 0);", "S = Texture2DSampleLevel(M, MSampler, uv, 0);"):          # vertex shader
        if a in code:
            swap(a, a.split("S = ")[0] + "S; if (FORT) S = Texture2DSampleLevel(M2, MSampler, uv, 0); else S = Texture2DSampleLevel(M, MSampler, uv, 0);" if a.startswith("float4") else
                 "if (FORT) S = Texture2DSampleLevel(M2, MSampler, uv, 0); else S = Texture2DSampleLevel(M, MSampler, uv, 0);")
            break
    for a in ("float D = Texture2DSampleLevel(DM, DMSampler, uv, 0).r;", "D = Texture2DSampleLevel(DM, DMSampler, uv, 0).r;"):
        if a in code:
            swap(a, ("float D; " if a.startswith("float") else "") + "if (FORT) D = Texture2DSampleLevel(DM2, DMSampler, uv, 0).r; else D = Texture2DSampleLevel(DM, DMSampler, uv, 0).r;")
            break
    a = "float c = Texture2DSampleBias(M, MSampler, (g - X0) / EX, clamp(0.5 + D * 0.25, 0.0, 2.0)).g;"
    swap(a, f"""float c; {{ bool FORT = LWCToFloat(P).y > 700000.0; float2 q = FORT ? (g - float2({fx:.1f}, {fy:.1f})) / {fe:.1f} : (g - X0) / EX; float k2 = exp2(clamp(0.5 + D * 0.25, 0.0, 2.0)); float2 gx = ddx(q) * k2, gy = ddy(q) * k2;
[branch] if (FORT) c = Texture2DSampleGrad(M2, MSampler, q, gx, gy).g; else c = Texture2DSampleGrad(M, MSampler, q, gx, gy).g; }}""")
    return code, n


def materials(c):
    sea2, depth2 = maps()
    m0 = c.meta["landscape_location_cm"]
    square = (m0[0], m0[1], (c.meta["size"] - 1) * c.meta["spacing_m"] * 100.0)
    G, tx = c.G, c.G["tx"]
    sea = [BL.tex(os.path.join(tx, n + ".png"), srgb=False) for n in ("T_SeaRipA", "T_SeaRipB", "T_SeaRipC", "T_SeaFoam", "T_SeaBed", "T_ReefBed")]
    depth1 = BL.MAP["depth"]
    raw, total = BL.hlsl, [0]
    key = hashlib.md5((BL._recipe_source("water_material") + open(os.path.abspath(__file__), encoding="utf-8").read() + repr((square, sorted((k, str(v)) for k, v in BL.MAP.items() if isinstance(v, (int, float)))))).encode()).hexdigest()[:8]

    def hlsl(m, code, ins, kind="FLOAT3", x=-500, y=0):
        tag = {k: v for k, v in ins.items() if k in ("M", "DM")}
        own = None
        end = "float a = max(max(beach, reef)"
        if end in code:          # no white caps in the lagoon (from the air they were an even sprinkle of dots); at the cliffs the swell runs up and falls back in lace
            code = code.replace(end, """if (LWCToFloat(P).y > 700000.0)
{
    caps *= (1.0 - smoothstep(-10.0, 15.0, S.z)) * smoothstep(120.0, 420.0, S.x) * 0.70 * smoothstep(0.28, 0.66, l) * smoothstep(49000.0, 69000.0, length(LWCToFloat(P).xy - float2(165000.0, 1065000.0)));          // softer than the open sea at the main island, none in the harbour bay
    if (caps > 0.004) { float gust = Texture2DSampleLevel(F, FSampler, w / float2(560.0, 230.0) + float2(0.0011, 0.0004) * T, 3.0).g * 0.65 + Texture2DSampleLevel(F, FSampler, w.yx / float2(1900.0, 1300.0) + 0.37, 3.0).g * 0.35; caps *= lerp(0.04, 1.55, smoothstep(0.46, 0.60, gust)); }          // a gust breaks many crests side by side, between two gusts there are hardly any
    float cliff = smoothstep(0.07, 0.20, thin / (S.x * 100.0 + 80.0)) * step(0.0, S.x) * smoothstep(49000.0, 69000.0, length(LWCToFloat(P).xy - float2(165000.0, 1065000.0))), beat = 0.5 + 0.5 * sin(T * 0.65 - S.x * 0.5 + N.x * 9.0), reach = 21.0 + 32.0 * beat * soft2 + 6.0 * N.x;          // the rock stands 5 to 9 m in front of the shore of the map
    contact = max(contact, smoothstep(reach, reach * 0.30, S.x) * saturate(l * 2.1 - 0.08 + 0.35 * beat + 0.75 * smoothstep(15.0, 5.0, S.x + 5.0 * N.x - 4.0 * beat)) * cliff * 0.95);
    float run = 1.0 + 9.0 * smoothstep(0.38, 0.68, N.x) * (0.45 + 0.55 * sin(T * 0.42 + N.x * 14.0)) + 3.0 * soft2;          // on the beach the last sheet of water runs up in tongues: wide here, a thread there
    beach = max(beach * lerp(0.35, 1.0, smoothstep(0.30, 0.55, soft2 + (N.x - 0.5) * 0.6)), smoothstep(run, run * 0.35, S.x) * step(0.0, S.x) * saturate(l * 2.4 - 0.85) * (1.0 - cliff) * 0.80);
}
""" + end)
        if "M" in tag:
            e = tag["M"][0] if isinstance(tag["M"], tuple) else tag["M"]
            own = "depth" if e.get_editor_property("texture") == depth1 else "sea"
            code, n = patch(code, own, sea2, depth2, square, BL.MAP)
            total[0] += n
            ins = dict(ins)
            if "M2" in code:
                ins["M2"] = BL.tex_object(m, depth2 if own == "depth" else sea2, x - 300, y + 60)
            if "DM2" in code:
                ins["DM2"] = BL.tex_object(m, depth2, x - 300, y + 120)
        return raw(m, code, ins, kind, x, y)

    BL.hlsl = hlsl
    out = []
    try:
        for name, strip in (("M_Ocean", False), ("M_Breaker", True)):
            total[0] = 0
            os.environ["SSF_NO_MAT_CACHE"] = "1"
            # the recipe is part of the name: a material that the open map used cannot be replaced
            path = f"/Game/Flight/Fort/Terrain/Mat/{name}_Fort_{key}"
            if unreal.EditorAssetLibrary.does_asset_exist(path):
                out.append(unreal.load_asset(path))
                continue
            BL._MAT_TARGET[0] = path
            out.append(BL.water_material(path, *sea, strip=strip))
            c.log(f"sea: {name}_Fort, {total[0]} places changed")
            if total[0] < 7:
                raise RuntimeError("water_material has changed: patch() in fort_sea.py finds only %d places" % total[0])
    finally:
        BL.hlsl = raw
        BL._MAT_TARGET[0] = None
        os.environ.pop("SSF_NO_MAT_CACHE", None)
    return out


def build(c):
    ocean, breaker = materials(c)
    a = BL.sea_grid(ocean)
    a.set_actor_label("FortOcean")
    a.tags = [unreal.Name("Ocean"), unreal.Name("FortOcean")]
    a.set_actor_hidden_in_game(True)          # FortLevel.cpp shows it instead of the other sea
    folder = os.path.join(BL.TOOLS_OUT, "breakers_fort")
    if not os.path.isdir(folder):
        c.log("sea: no breakers yet (Tools/build_breakers.py fort)")
        return
    n = 0
    for name, mesh in sorted(BL.import_fbx_folder(folder, "/Game/Flight/Fort/Terrain/Breakers").items()):
        s = BL.spawn(unreal.StaticMeshActor, (0, 0, 0), label=name).static_mesh_component
        s.set_static_mesh(mesh)
        s.set_material(0, breaker)
        s.set_collision_profile_name("NoCollision")
        for k, v in (("cast_shadow", False), ("affect_distance_field_lighting", False), ("affect_dynamic_indirect_lighting", False), ("world_position_offset_writes_velocity", True),
                     ("bounds_scale", 1.35), ("ld_max_draw_distance", 100.0 * (BL.BREAKER_REACH["_R" in name] + 300.0))):
            s.set_editor_property(k, v)
        n += mesh.get_num_triangles(0)
    c.log(f"sea: breakers {n} triangles")
