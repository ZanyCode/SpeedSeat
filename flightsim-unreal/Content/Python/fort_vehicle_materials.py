"""Materials of the vehicles of the military island; used by import_fort_vehicles.py (its helpers come in as I).

M_FortMetal   paint, metal, rubber, wood: vertex colour = tint, alpha = how it chips (above .7: gets patches of the second colour);
              UV0 metres, UV1 the vehicle's own picture of wear (Mask: R shade, G worn edges, B dust), UV2 roughness and 1 - metal
M_FortCanvas  the same for cloth: weave and folds, no chips, drawn from both sides
M_FortAtlas   signs, lamps, panels (masked);  M_FortGlass  panes with dust
One instance of the first two per group of groups.json.
"""
import unreal

RECIPE = 6
I = None
INFO = {}
SHARED = {}
GROUPS = {}


def surface(name, T, cloth):
    B, P, code, coords = I["B"], I["P"], I["code"], I["coords"]
    C1, C3, C4 = I["C1"], I["C3"], I["C4"]
    m = I["AT"].create_asset(name, I["DEST"], unreal.Material, unreal.MaterialFactoryNew())
    if cloth:
        m.set_editor_property("two_sided", True)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1600, 0)
    s = coords(m, 2, -1600, 200)
    k = I["param_tex"](m, "Mask", T["mask"], coords(m, 1, -1800, 400), -1600, 400, "LINEAR_COLOR")
    c = I["param_tex"](m, "Camo", T["camo"], coords(m, 1, -1800, 700), -1600, 700, "ALPHA")
    d = B.sample(m, T["detail"], coords(m, 0, -1800, 1000), -1600, 1000, linear=True)
    d2 = B.sample(m, T["detail"], coords(m, 0, -1800, 1300, .23), -1600, 1300, linear=True)
    n = B.sample(m, T["canvas_n"] if cloth else T["detail_n"], coords(m, 0, -1800, 1600, 1.0 if cloth else 1.0), -1600, 1600, normal=True)
    cc, dc = I["vector"](m, "CamoColor", (.30, .19, .075), -1600, 1900), I["vector"](m, "DustColor", (.300, .215, .135), -1600, 2050)
    ca, da = I["scalar"](m, "CamoOn", 0, -1600, 2200), I["scalar"](m, "Dust", 1, -1600, 2300)
    # x dust, y bare metal, z rust round it, w scratches
    st = code(m, C4, """float q = K.b + (D.g - .5) * .28 + (E.r - .5) * .26, clean = smoothstep(.07, .30, U.x);
float dust = (smoothstep(.34, .62, q) * .34 + smoothstep(.70, .84, q) * .50) * DA * clean;      // thin dust, then caked mud with a rim
dust *= lerp(.55, 1, smoothstep(.02, .09, dot(C, .3333)));                       // rubber and other dark things stay darker
float chip = K.g * .56 + D.g * .42 + (E.r - .5) * .34, on = smoothstep(.2, .4, A);
float bare = smoothstep(.83, .85, chip) * on, rim = smoothstep(.74, .77, chip) * on;
return float4(dust, bare, rim, saturate(D.b) * on);""", -1150, 500, K=(k, "RGB"), D=(d, "RGB"), E=(d2, "RGB"), A=(vc, "A"), DA=da, U=s, C=vc)
    base = code(m, C3, """float3 p = lerp(C, CC, smoothstep(.55, .565, M) * smoothstep(.6, .8, A) * CA);
p *= lerp(.91, 1.09, E.r) * lerp(.96, 1.04, D.r);                      // bleached and darker places
p = lerp(p, p * 1.35 + .02, S.w * .5);
p = lerp(p, float3(.085, .050, .034) * lerp(.7, 1.3, D.r), S.z * .85);
p = lerp(p, float3(.30, .285, .27), S.y * .8);
p = lerp(p, DC * lerp(1.0, .48, smoothstep(.30, .62, S.x)) * lerp(.80, 1.14, D.g), S.x);
return p * lerp(.58, 1, sqrt(saturate(K.r))) * lerp(.22, 1, smoothstep(.02, .16, K.r));     // the last factor: joints of the sheets""", -800, 0, C=vc, A=(vc, "A"), CC=cc, M=c, CA=ca, S=st, D=(d, "RGB"), E=(d2, "RGB"), DC=dc, K=(k, "RGB"))
    B.out(m, base, P.MP_BASE_COLOR)
    B.out(m, code(m, C1, "return saturate(max(lerp(U.x, .34, S.y * .8) + ((D.r - .5) * .16 - S.w * .06) * smoothstep(.07, .30, U.x), S.x * 1.1));", -800, 300, U=s, S=st, D=(d, "RGB")), P.MP_ROUGHNESS)
    if not cloth:
        B.out(m, code(m, C1, "return saturate(max(1 - U.y, S.y * .8)) * (1 - S.x);", -800, 450, U=s, S=st), P.MP_METALLIC)
    B.out(m, code(m, C1, "return .5 * (1 - S.x * .7) * lerp(.55, 1, K.r);", -800, 600, S=st, K=(k, "RGB")), P.MP_SPECULAR)
    B.out(m, code(m, C1, "return lerp(.45, 1, K.r);", -800, 700, K=(k, "RGB")), P.MP_AMBIENT_OCCLUSION)
    B.out(m, code(m, C3, f"return normalize(float3(N.xy * {'.34' if cloth else '.30'} * (1 - S.x * .4) * smoothstep(.07, .30, U.x), N.z));", -800, 900, N=(n, "RGB"), S=st, U=s), P.MP_NORMAL)
    B.finish(m)
    return m


def atlas(name, T):
    B, P, code, coords = I["B"], I["P"], I["code"], I["coords"]
    m = I["AT"].create_asset(name, I["DEST"], unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("opacity_mask_clip_value", .5)
    t = B.sample(m, T["atlas"], coords(m, 0, -1200, 0), -1000, 0)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1000, 300)
    s = coords(m, 2, -1000, 500)
    d = B.sample(m, T["detail"], B.expr(m, unreal.MaterialExpressionTextureCoordinate, -1200, 700), -1000, 700, linear=True)
    B.out(m, code(m, I["C3"], "return lerp(T * C, float3(.30, .215, .135), .14 + .16 * D.r) * .86;", -600, 0, T=(t, "RGB"), C=vc, D=(d, "RGB")), P.MP_BASE_COLOR)
    B.out(m, t, P.MP_OPACITY_MASK, "A")
    B.out(m, code(m, I["C1"], "return S.x;", -600, 300, S=s), P.MP_ROUGHNESS)
    lamps = B.night_param(m, -1000, 1000, "Lamps")
    # lamps (upper edge of the picture, right of the emblem) shine at night
    B.out(m, code(m, I["C3"], "bool lamp = U.x > .25 && U.x < .5 && U.y < .125; return lamp ? T * (.03 + saturate(L) * 9) : 0;", -600, 500, T=(t, "RGB"), L=lamps, U=coords(m, 0, -1000, 1200)), P.MP_EMISSIVE_COLOR)
    B.finish(m)
    return m


def glass(name, T):
    B, P, code, coords = I["B"], I["P"], I["code"], I["coords"]
    m = I["AT"].create_asset(name, I["DEST"], unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE)
    m.set_editor_property("two_sided", True)
    d = B.sample(m, T["detail"], coords(m, 0, -1100, 0, .7), -900, 0, linear=True)
    fr = B.expr(m, unreal.MaterialExpressionFresnel, -900, 300)
    fr.set_editor_property("exponent", 4.0)
    fr.set_editor_property("base_reflect_fraction", 0.05)
    B.out(m, code(m, I["C3"], "return lerp(float3(.006, .010, .009), float3(.33, .27, .19), D.r * .07);", -500, 0, D=(d, "RGB")), P.MP_BASE_COLOR)
    B.out(m, B.const(m, .06, -500, 200), P.MP_ROUGHNESS)
    B.out(m, code(m, I["C1"], "return saturate(.12 + F * .55);", -500, 300, F=fr), P.MP_OPACITY)
    # the sky in the pane, without the cost of lighting every pixel
    rv, night = B.expr(m, unreal.MaterialExpressionReflectionVectorWS, -900, 500), B.night_param(m, -900, 650, "Night")
    B.out(m, code(m, I["C3"], "float u = saturate(R.z * 1.6 + .15); return lerp(float3(.20, .19, .16), lerp(float3(.75, .88, 1.0), float3(.20, .42, .85), sqrt(u)), smoothstep(-.06, .06, R.z)) * (.10 + F * 1.3) * (1 - .97 * saturate(N));", -500, 500, R=rv, F=fr, N=night), P.MP_EMISSIVE_COLOR)
    B.finish(m)
    return m


def make(helpers, info):
    """materials (only when missing or changed) and the instances of all groups"""
    global I, INFO
    I, INFO = helpers, info
    pic, EAL, D = I["picture"], I["EAL"], I["DEST"]
    T = {"atlas": pic("T_Fort_Atlas"), "detail": pic("T_Fort_Detail", "data"), "detail_n": pic("T_Fort_Detail_N", "normal"), "canvas_n": pic("T_Fort_Canvas_N", "normal")}
    pic("T_Fort_Emblem")
    fresh = I["os"].environ.pop("MATS", "") == "1" or I["DONE"].get("materials") != RECIPE          # pop: the editor stays open between runs
    groups = {}
    for n, g in info.items():
        groups.setdefault(g["group"], dict(g, mats=set()))["mats"].update(g["mats"])
    for g, v in groups.items():
        if not fresh and I["ONLY"] and not any(I["re"].search(x, n) for x in I["ONLY"] for n in info if info[n]["group"] == g) and EAL.does_asset_exist(f"{D}/MI_Fort_{g}"):
            v["old"] = True
            continue
        v["mask"], v["camo_t"] = pic(f"T_Fort_{g}_Mask", "data"), pic(f"T_Fort_{g}_Camo", "grey")
    T["mask"], T["camo"] = pic("T_Fort_LorryTarp_Mask", "data"), pic("T_Fort_LorryTarp_Camo", "grey")          # only the defaults
    for n, fn, a in (("M_FortMetal", surface, (T, False)), ("M_FortCanvas", surface, (T, True)), ("M_FortAtlas", atlas, (T,)), ("M_FortGlass", glass, (T,))):
        p = f"{D}/{n}"
        if fresh and EAL.does_asset_exist(p):
            for q in [f"{D}/{x}" for x in (a_.split("/")[-1].split(".")[0] for a_ in EAL.list_assets(D, recursive=False)) if x.startswith("MI_Fort_")]:
                EAL.delete_asset(q)
            EAL.delete_asset(p)
        SHARED[n] = unreal.load_asset(p) if EAL.does_asset_exist(p) else fn(n, *a)
        EAL.save_loaded_asset(SHARED[n])
    I["DONE"]["materials"] = RECIPE
    MEL = I["MEL"]
    for g, v in groups.items():
        out = GROUPS[g] = {}
        for parent, tag in (("M_FortMetal", ""), ("M_FortCanvas", "_Cloth")):
            if parent not in v["mats"]:
                continue
            n = f"MI_Fort_{g}{tag}"
            mi = unreal.load_asset(f"{D}/{n}") if EAL.does_asset_exist(f"{D}/{n}") else I["AT"].create_asset(n, D, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            mask = v.get("mask") or pic(f"T_Fort_{g}_Mask", "data")
            camo = v.get("camo_t") or pic(f"T_Fort_{g}_Camo", "grey")
            MEL.set_material_instance_parent(mi, SHARED[parent])
            MEL.set_material_instance_texture_parameter_value(mi, "Mask", mask)
            if camo and v.get("camo"):
                MEL.set_material_instance_texture_parameter_value(mi, "Camo", camo)
                MEL.set_material_instance_vector_parameter_value(mi, "CamoColor", unreal.LinearColor(*v["camo"], 1))
                MEL.set_material_instance_scalar_parameter_value(mi, "CamoOn", 1.0)
            if v.get("dust"):
                MEL.set_material_instance_vector_parameter_value(mi, "DustColor", unreal.LinearColor(*v["dust"], 1))
            if "wear" in v:
                MEL.set_material_instance_scalar_parameter_value(mi, "Dust", float(v["wear"]))
            MEL.update_material_instance(mi)
            EAL.save_loaded_asset(mi)
            out[parent] = mi


def slots(mesh):
    return {"M_FortAtlas": SHARED["M_FortAtlas"], "M_FortGlass": SHARED["M_FortGlass"], **GROUPS.get(INFO[mesh]["group"], {})}
