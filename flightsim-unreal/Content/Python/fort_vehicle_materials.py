"""Materials of the vehicles of the military island; used by import_fort_vehicles.py (its helpers come in as I).

M_FortMetal   paint, metal, rubber, wood: vertex colour = tint, alpha = how it chips (above .7: gets patches of the second colour);
              UV0 metres, UV1 the vehicle's own picture of wear (Mask: R shade, G worn edges, B dust), UV2 roughness and 1 - metal
M_FortCanvas  the same for cloth: weave and folds, no chips, drawn from both sides
M_FortAtlas   signs, lamps, panels (masked);  M_FortGlass  panes one can look through;
M_FortPane    dark panes with the sky in them (UV0 0..1 over the pane)
One instance of the first two per group of groups.json.
"""
import unreal

RECIPE = 11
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
    vary, bare = I["scalar"](m, "Vary", 1, -1600, 2400), I["scalar"](m, "Bare", 1, -1600, 2500)          # cloudy gloss; bare metal in the chips
    # x dust, y bare metal, z rust round it, w scratches
    st = code(m, C4, """float q = K.b + (D.g - .5) * .16 + (E.r - .5) * .18, clean = smoothstep(.07, .30, U.x);
float dust = (smoothstep(.10, .78, q) * .44 + smoothstep(.68, 1.0, q) * .42) * lerp(.82, 1.08, D.g) * DA * clean;      // soft dust that follows shape and height, caked mud only low down
dust *= lerp(.55, 1, smoothstep(.02, .09, dot(C, .3333)));                       // rubber and other dark things stay darker
float chip = K.g * .56 + D.g * .42 + (E.r - .5) * .34, on = smoothstep(.2, .4, A);
float bare = smoothstep(.81, .84, chip) * on * BA, rim = smoothstep(.71, .75, chip) * on;
return float4(dust, bare, rim, saturate(D.b) * on);""", -1150, 500, K=(k, "RGB"), D=(d, "RGB"), E=(d2, "RGB"), A=(vc, "A"), DA=da, U=s, C=vc, BA=bare)
    base = code(m, C3, """float3 p = lerp(C, CC, smoothstep(.533, .582, M + (D.g - .5) * .022) * smoothstep(.6, .8, A) * CA);
p *= lerp(1, lerp(.84, 1.16, E.r) * lerp(.95, 1.05, D.r), .3 + .7 * V);          // bleached and darker places
p = lerp(p, p * 1.45 + .022, saturate(K.g * 1.3 - .15) * smoothstep(.2, .4, A) * .6);     // rubbed thin along the edges
p = lerp(p, p * 1.35 + .02, S.w * .5);
p = lerp(p, float3(.085, .050, .034) * lerp(.7, 1.3, D.r), S.z * .85);
p = lerp(p, float3(.30, .285, .27), S.y * .8);
p = lerp(p, DC * lerp(1.0, .48, smoothstep(.30, .62, S.x)) * lerp(.80, 1.14, D.g), S.x);
""" + ("p *= 1 + (N.x + N.y) * .22;            // threads\n" if cloth else "") + """return p * lerp(.58, 1, sqrt(saturate(K.r))) * lerp(.22, 1, smoothstep(.02, .16, K.r));     // the last factor: joints of the sheets""", -800, 0, **({"N": (n, "RGB")} if cloth else {}), C=vc, A=(vc, "A"), CC=cc, M=c, CA=ca, S=st, D=(d, "RGB"), E=(d2, "RGB"), DC=dc, K=(k, "RGB"), V=vary)
    B.out(m, base, P.MP_BASE_COLOR)
    B.out(m, code(m, C1, "return saturate(max(lerp(U.x, .34, S.y * .8) + (((D.r - .5) * .14 + (E.r - .5) * .34 + (K.b - .2) * .25) * V - K.g * .10 - S.w * .06) * smoothstep(.07, .30, U.x), S.x * 1.1));", -800, 300, U=s, S=st, D=(d, "RGB"), E=(d2, "RGB"), K=(k, "RGB"), V=vary), P.MP_ROUGHNESS)
    if not cloth:
        B.out(m, code(m, C1, "return saturate(max(1 - U.y, S.y * .8)) * (1 - S.x);", -800, 450, U=s, S=st), P.MP_METALLIC)
    B.out(m, code(m, C1, "return .5 * (1 - S.x * .7) * lerp(.55, 1, K.r);", -800, 600, S=st, K=(k, "RGB")), P.MP_SPECULAR)
    B.out(m, code(m, C1, "return lerp(.45, 1, K.r);", -800, 700, K=(k, "RGB")), P.MP_AMBIENT_OCCLUSION)
    # relief of joints, seams and rivets: slope of the shade picture, brought into the metres of UV0
    uv0 = coords(m, 0, -1100, 1100)
    B.out(m, code(m, C3, f"""float2 n = N.xy * {'.42' if cloth else '.30'} * (1 - S.x * .4) * smoothstep(.07, .30, U.x);
float2 a = ddx(W), b = ddy(W), h = float2(ddx(K.r), ddy(K.r));
float d = a.x * b.y - a.y * b.x;
float2 g = float2(h.x * b.y - h.y * a.y, h.y * a.x - h.x * b.x) / (abs(d) < 1e-9 ? 1e-9 : d) * {'.0015' if cloth else '.006'};
n -= g / max(1, length(g) * 1.6);
return normalize(float3(n, N.z));""", -800, 900, N=(n, "RGB"), S=st, U=s, W=uv0, K=(k, "RGB")), P.MP_NORMAL)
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


SKY = """float u = saturate(R.z * 1.5 + .12);
float3 s = lerp(float3(.80, .90, 1.0), float3(.16, .36, .78), sqrt(u));
s = lerp(s, float3(.95, .97, 1.0), smoothstep(.55, .85, D.r) * .35 * saturate(R.z * 4));           // clouds
s = lerp(lerp(float3(.11, .16, .21), float3(.03, .05, .065), saturate(-R.z * 2.2)), s, smoothstep(-.03, .06, R.z));       // below the horizon: sea, darker towards the ground
"""


def sky(m, T, y):
    """reflection vector and the clouds in it"""
    rv = I["B"].expr(m, unreal.MaterialExpressionReflectionVectorWS, -1300, y)
    uv = I["code"](m, unreal.CustomMaterialOutputType.CMOT_FLOAT2, "return R.xy / (abs(R.z) + .5) * .35;", -1100, y, R=rv)
    return rv, I["B"].sample(m, T["detail"], uv, -900, y, linear=True)


def pane(name, T):
    B, P, code, coords = I["B"], I["P"], I["code"], I["coords"]
    m = I["AT"].create_asset(name, I["DEST"], unreal.Material, unreal.MaterialFactoryNew())
    d = B.sample(m, T["detail"], coords(m, 0, -1300, 0, .35), -900, 0, linear=True)
    e = code(m, I["C1"], "float2 q = min(U, 1 - U); return saturate(smoothstep(.10, 0, min(q.x, q.y) - (D.g - .5) * .06) * .55 + smoothstep(.22, 0, q.y) * .15);", -700, 150, U=coords(m, 0, -1300, 200), D=(d, "RGB"))
    rv = B.expr(m, unreal.MaterialExpressionReflectionVectorWS, -1300, 500)
    view = B.expr(m, unreal.MaterialExpressionTransform, -1100, 1050)                                  # where one looks from, in the plane of the pane
    view.set_editor_property("transform_source_type", unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    view.set_editor_property("transform_type", unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    unreal.MaterialEditingLibrary.connect_material_expressions(B.expr(m, unreal.MaterialExpressionCameraVectorWS, -1300, 1050), "", view, "")
    fr = B.expr(m, unreal.MaterialExpressionFresnel, -900, 750)
    fr.set_editor_property("exponent", 4.0)
    fr.set_editor_property("base_reflect_fraction", 0.05)
    night = B.night_param(m, -900, 900, "Night")
    B.out(m, code(m, I["C3"], "return lerp(float3(.004, .007, .008), float3(.20, .165, .115), E);", -400, 0, E=e), P.MP_BASE_COLOR)
    B.out(m, code(m, I["C1"], "return lerp(.05, .8, E);", -400, 200, E=e), P.MP_ROUGHNESS)
    B.out(m, B.const(m, .04, -400, 350), P.MP_SPECULAR)                                                # the sky below is the only mirror
    # behind the pane a room: windows of the far side, console, steering wheel; before it the horizon mirrored over the height of the pane
    B.out(m, code(m, I["C3"], """R.z = R.z * .35 + (.62 - U.y) * .75;
""" + SKY + """float2 v = W.xy / max(abs(W.z), .35), fw = U - v * .30, nw = U - v * .08;
float win = smoothstep(.16, .20, fw.y) * smoothstep(.60, .56, fw.y) * smoothstep(.06, .10, frac(fw.x * 1.7 + .2)) * smoothstep(.94, .90, frac(fw.x * 1.7 + .2));
float ring = abs(length(nw - float2(.42, .72)) - .17);
float solid = smoothstep(.76, .80, nw.y + .06 * step(.55, frac(nw.x * 1.3))) + smoothstep(.030, .018, ring);
float3 room = lerp(float3(.006, .008, .009), float3(.085, .105, .125), win) * (1 - saturate(solid) * .85);
return (room * (1 - F) + s * (.05 + F * .7)) * (1 - E) * (1 - .97 * saturate(N));""", -400, 500, R=rv, D=(d, "RGB"), F=fr, N=night, E=e, U=coords(m, 0, -700, 700), W=view), P.MP_EMISSIVE_COLOR)
    B.finish(m)
    return m


def glass(name, T):
    B, P, code, coords = I["B"], I["P"], I["code"], I["coords"]
    m = I["AT"].create_asset(name, I["DEST"], unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    fr = B.expr(m, unreal.MaterialExpressionFresnel, -900, 300)
    fr.set_editor_property("exponent", 4.0)
    fr.set_editor_property("base_reflect_fraction", 0.05)
    B.out(m, code(m, I["C1"], "return saturate(.24 + F * .62);", -500, 300, F=fr), P.MP_OPACITY)
    # only the sky in the pane, not lit: a lit pane costs five times as much
    (rv, c), night = sky(m, T, 500), B.night_param(m, -900, 750, "Night")
    B.out(m, code(m, I["C3"], SKY + "return s * (.13 + F * 1.3) * (1 - .97 * saturate(N));", -500, 500, R=rv, D=(c, "RGB"), F=fr, N=night), P.MP_EMISSIVE_COLOR)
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
    for n, fn, a in (("M_FortMetal", surface, (T, False)), ("M_FortCanvas", surface, (T, True)), ("M_FortAtlas", atlas, (T,)), ("M_FortGlass", glass, (T,)), ("M_FortPane", pane, (T,))):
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
            for key in ("vary", "bare"):
                if key in v:
                    MEL.set_material_instance_scalar_parameter_value(mi, key.capitalize(), float(v[key]))
            MEL.update_material_instance(mi)
            EAL.save_loaded_asset(mi)
            out[parent] = mi


def slots(mesh):
    return {"M_FortAtlas": SHARED["M_FortAtlas"], "M_FortGlass": SHARED["M_FortGlass"], "M_FortPane": SHARED["M_FortPane"], **GROUPS.get(INFO[mesh]["group"], {})}
