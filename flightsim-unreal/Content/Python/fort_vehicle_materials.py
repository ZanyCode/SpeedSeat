"""Materials of the vehicles of the military island; used by import_fort_vehicles.py (its helpers come in as I).

M_FortMetal   paint, metal, rubber, wood: vertex colour = tint, alpha = how it chips (above .7: gets patches of the second colour);
              UV0 metres, UV1 the vehicle's own picture of wear (Mask: R shade, G worn edges, B dust), UV2 roughness and 1 - metal
M_FortCanvas  the same for cloth: weave and folds, no chips, drawn from both sides
M_FortAtlas   signs, lamps, panels (masked);  M_FortGlass  panes one can look through;
M_FortPane    dark panes with the sky in them (UV0 0..1 over the pane)
One instance of the first two per group of groups.json. Parked rows are instances: each one gets its own dirt, tone and number by PerInstanceRandom (0 = as built).
"""
import unreal

RECIPE = 22
I = None
INFO = {}
SHARED = {}
GROUPS = {}


def one_of_many(m, x, y):
    """0 for a single vehicle, else its own number between 0 and 1"""
    return I["B"].expr(m, unreal.MaterialExpressionPerInstanceRandom, x, y)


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
    soft = I["scalar"](m, "Soft", 1, -1600, 2700)                 # width of the sprayed edge between the two colours
    rnd = one_of_many(m, -1600, 2600)
    # x dust, y bare metal, z rust round it, w scratches
    st = code(m, C4, """float q = K.b + (D.g - .5) * .12 + (E.r - .5) * .10, clean = smoothstep(.07, .30, U.x);
float dust = (smoothstep(.16, .74, q) * .46 + smoothstep(.60, .94, q) * .42) * lerp(.82, 1.08, D.g) * DA * clean * (R > 0 ? lerp(.25, 1.55, frac(R * 7.31)) : 1);      // soft dust that follows shape and height, caked mud only low down
dust *= lerp(.55, 1, smoothstep(.02, .09, dot(C, .3333)));                       // rubber and other dark things stay darker
float chip = K.g * .56 + D.g * .42 + (E.r - .5) * .34, on = smoothstep(.2, .4, A);
float bare = smoothstep(.755, .775, chip) * on * BA, rim = smoothstep(.695, .715, chip) * on;
return float4(dust, bare, rim, saturate(D.b) * on);""", -1150, 500, K=(k, "RGB"), D=(d, "RGB"), E=(d2, "RGB"), A=(vc, "A"), DA=da, U=s, C=vc, BA=bare, R=rnd)
    base = code(m, C3, """float3 p = lerp(C, CC, smoothstep(.5575 - .0245 * SO, .5575 + .0245 * SO, M + (D.g - .5) * .022) * smoothstep(.6, .8, A) * CA);
p *= lerp(1, lerp(.84, 1.16, E.r) * lerp(.95, 1.05, D.r), .3 + .7 * V) * (R > 0 ? lerp(.80, 1.22, frac(R * 13.7)) : 1);          // bleached and darker places
p = lerp(p, p * 1.45 + .022, saturate(K.g * 1.3 - .15) * smoothstep(.2, .4, A) * .6);     // rubbed thin along the edges
p = lerp(p, p * 1.35 + .02, S.w * .5);
p = lerp(p, float3(.085, .050, .034) * lerp(.7, 1.3, D.r), S.z * .85);
p = lerp(p, float3(.30, .285, .27), S.y * .8);
p = lerp(p, DC * lerp(1.0, .48, smoothstep(.30, .62, S.x)) * lerp(.80, 1.14, D.g), S.x);
p = lerp(p, float3(.105, .052, .028) * lerp(.7, 1.3, D.g), smoothstep(.50, .95, K.g) * smoothstep(.38, .60, K.b) * smoothstep(.2, .4, A) * .58);      // streaks of rust, soft
""" + ("p *= 1 + (N.x + N.y) * .22 * smoothstep(.0045, .0015, max(length(ddx(W)), length(ddy(W))));            // threads, only where a pixel is finer than they are\n" if cloth else "") + """return p * lerp(.68, 1, sqrt(saturate(K.r))) * lerp(.22, 1, smoothstep(.02, .16, K.r));     // the last factor: joints of the sheets""", -800, 0, **({"N": (n, "RGB"), "W": coords(m, 0, -1100, 1300)} if cloth else {}), SO=soft, C=vc, A=(vc, "A"), CC=cc, M=c, CA=ca, S=st, D=(d, "RGB"), E=(d2, "RGB"), DC=dc, K=(k, "RGB"), V=vary, R=rnd)
    B.out(m, base, P.MP_BASE_COLOR)
    B.out(m, code(m, C1, "return saturate(max(lerp(U.x, .34, S.y * .8) + (((D.r - .5) * .14 + (E.r - .5) * .20 + (K.b - .2) * .25) * V - K.g * .10 - S.w * .06) * smoothstep(.07, .30, U.x), S.x * 1.1));", -800, 300, U=s, S=st, D=(d, "RGB"), E=(d2, "RGB"), K=(k, "RGB"), V=vary), P.MP_ROUGHNESS)
    # a little of the light that runs about in cabins and under the bodies: neither setting works that out for such small places
    B.out(m, code(m, C3, "return B * .17 * (1 - .97 * saturate(N));", -400, 1300, B=base, N=B.night_param(m, -700, 1300, "Night")), P.MP_EMISSIVE_COLOR)
    if not cloth:
        B.out(m, code(m, C1, "return saturate(max(1 - U.y, S.y * .8)) * (1 - S.x);", -800, 450, U=s, S=st), P.MP_METALLIC)
    B.out(m, code(m, C1, "return .5 * (1 - S.x * .7) * lerp(.55, 1, K.r);", -800, 600, S=st, K=(k, "RGB")), P.MP_SPECULAR)
    B.out(m, code(m, C1, "return lerp(.62, 1, K.r);", -800, 700, K=(k, "RGB")), P.MP_AMBIENT_OCCLUSION)
    # relief of joints, seams and rivets: slope of the shade picture, brought into the metres of UV0
    uv0 = coords(m, 0, -1100, 1100)
    B.out(m, code(m, C3, f"""float2 n = N.xy * {'.42' if cloth else '.17'} * (1 - S.x * .4) * smoothstep(.07, .30, U.x);
float2 a = ddx(W), b = ddy(W), h = float2(ddx(K.r), ddy(K.r));
h *= smoothstep(.02, .07, length(h));                 // the grain of the baked shade is no relief
{'n *= smoothstep(.0045, .0015, max(length(a), length(b)));' if cloth else ''}
float d = a.x * b.y - a.y * b.x;
float2 g = float2(h.x * b.y - h.y * a.y, h.y * a.x - h.x * b.x) / (abs(d) < 1e-9 ? 1e-9 : d) * {'.0015' if cloth else '.003'};
n -= g / max(1, length(g) * 1.6);
return normalize(float3(n, N.z));""", -800, 900, N=(n, "RGB"), S=st, U=s, W=uv0, K=(k, "RGB")), P.MP_NORMAL)
    B.finish(m)
    return m


def atlas(name, T):
    B, P, code, coords = I["B"], I["P"], I["code"], I["coords"]
    m = I["AT"].create_asset(name, I["DEST"], unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("opacity_mask_clip_value", .5)
    # numbers of the parked rows: six numbers stand in the picture, each digit is taken from any of them (slots as in make_fort_vehicle_textures.py)
    uv = code(m, unreal.CustomMaterialOutputType.CMOT_FLOAT2, """if (R <= 0 || U.x >= .5 || U.y < .34375 || U.y >= .53125) return U;
float2 c = float2(floor(U.x * 4), floor((U.y - .34375) * 16));
int s = floor((frac(U.x * 4) - .375) / .15);
if (s < 0 || s > 2) return U;
float i = fmod(c.x + c.y * 2 + floor(frac(R * (s == 0 ? 17.31 : s == 1 ? 41.73 : 93.17)) * 6), 6);
return U + (float2(fmod(i, 2), floor(i / 2)) - c) * float2(.25, .0625);""", -1100, -200, U=coords(m, 0, -1400, 0), R=one_of_many(m, -1400, 200))
    t = B.sample(m, T["atlas"], uv, -1000, 0)
    vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1000, 300)
    s = coords(m, 2, -1000, 500)
    d = B.sample(m, T["detail"], B.expr(m, unreal.MaterialExpressionTextureCoordinate, -1200, 700), -1000, 700, linear=True)
    B.out(m, code(m, I["C3"], "return lerp(T * C, float3(.30, .215, .135), .06 + .12 * D.r) * .94;", -600, 0, T=(t, "RGB"), C=vc, D=(d, "RGB")), P.MP_BASE_COLOR)
    B.out(m, code(m, I["C1"], """float2 a = ddx(U) * 2048, b = ddy(U) * 2048;
return A * (1.35 + .85 * saturate(log2(max(max(dot(a, a), dot(b, b)), 1)) * .5 / 3));""", -600, 150, A=(t, "A"), U=coords(m, 0, -800, 200)), P.MP_OPACITY_MASK)              # thin letters stay whole in the small mips: the further away, the less cover is enough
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
    e = code(m, I["C1"], "float2 q = min(U, 1 - U); return saturate(smoothstep(.05, 0, min(q.x, q.y)) * .16 + smoothstep(.20, 0, U.y) * .10 * lerp(.6, 1.4, D.g));", -700, 150, U=coords(m, 0, -1300, 200), D=(d, "RGB"))
    rv = B.expr(m, unreal.MaterialExpressionReflectionVectorWS, -1300, 500)
    fr = B.expr(m, unreal.MaterialExpressionFresnel, -900, 750)
    fr.set_editor_property("exponent", 4.0)
    fr.set_editor_property("base_reflect_fraction", 0.05)
    night = B.night_param(m, -900, 900, "Night")
    B.out(m, code(m, I["C3"], "return lerp(float3(.004, .007, .008), float3(.19, .18, .155), E);", -400, 0, E=e), P.MP_BASE_COLOR)
    B.out(m, code(m, I["C1"], "return lerp(.05, .8, E);", -400, 200, E=e), P.MP_ROUGHNESS)
    B.out(m, B.const(m, .04, -400, 350), P.MP_SPECULAR)                                                # the sky below is the only mirror
    # a plain dark pane: only the real mirror direction counts, so the horizon runs on from pane to pane; old glass is a little wavy
    B.out(m, code(m, I["C3"], "R.z += (D.g - .5) * .05;\n" + SKY + "return (float3(.004, .006, .007) * (1 - F) + s * (.03 + F * .62)) * (1 - E) * (1 - .97 * saturate(N));", -400, 500, R=rv, D=(d, "RGB"), F=fr, N=night, E=e), P.MP_EMISSIVE_COLOR)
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
    # UV0 0..1 over the pane: dust along the rim and at the lower edge. UV0 beyond 90: soft shade on the ground below a vehicle (contact() in fort_vehicle_desk)
    uv, vc = coords(m, 0, -1300, 0), B.expr(m, unreal.MaterialExpressionVertexColor, -900, 150)
    d = B.sample(m, T["detail"], coords(m, 0, -1300, -200, .8), -900, -200, linear=True)
    e = code(m, I["C1"], "float2 q = min(U, 1 - U); return U.x > 90 ? 0 : saturate(smoothstep(.07, 0, min(q.x, q.y)) * .20 + smoothstep(.66, 1, U.y) * .20 * lerp(.6, 1.4, D.g));", -700, 0, U=uv, D=(d, "RGB"))
    B.out(m, code(m, I["C1"], """if (U.x > 90) { float2 q = U - float2(102, 1); q *= q; return A * .85 * (1 - smoothstep(0, 1, sqrt(dot(q, q)))); }          // round and soft to the edge; the import turns V over, so its middle is at 1
return saturate(.09 + A + F * .80 + E);""", -500, 300, F=fr, U=uv, A=(vc, "A"), E=e), P.MP_OPACITY)
    # only the sky in the pane, not lit: a lit pane costs five times as much
    (rv, c), night = sky(m, T, 500), B.night_param(m, -900, 750, "Night")
    B.out(m, code(m, I["C3"], SKY + "return U.x > 90 ? 0 : (s * (.060 + F * 1.35) + float3(.34, .29, .21) * E) * (1 - .97 * saturate(N));", -500, 500, R=rv, D=(c, "RGB"), F=fr, N=night, U=uv, E=e), P.MP_EMISSIVE_COLOR)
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
            for key in ("vary", "bare", "soft"):
                if key in v:
                    MEL.set_material_instance_scalar_parameter_value(mi, key.capitalize(), float(v[key]))
            MEL.update_material_instance(mi)
            EAL.save_loaded_asset(mi)
            out[parent] = mi


def slots(mesh):
    return {"M_FortAtlas": SHARED["M_FortAtlas"], "M_FortGlass": SHARED["M_FortGlass"], "M_FortPane": SHARED["M_FortPane"], **GROUPS.get(INFO[mesh]["group"], {})}
