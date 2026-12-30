"""Light function of the sun with a lighter, smaller pattern of cloud shadows over Isla Tormenta.

    SSF_AGENT=fort_effects python Tools/dev/ssf.py py Content/Python/import_fort_shadow.py

Same formula as cloud_shadow_material in build_level.py; further than 3.4 km from the middle of Tormenta (the main island is 11 km away) the result is
the same number. The big pattern has holes and heaps of several kilometres: the base lay in the shade for two thirds of the time, often all of it, and
only 8 % of the sun was left there. Over Tormenta the same map is read four times smaller and the shade keeps 45 % of the sun. The two patterns change
over the sea, where the shade goes to nothing, so there is still one texture read. AFlightDayNight uses it when it exists (-oldcloudshadow: the other one)."""
import unreal

import build_level as B

PATH = "/Game/Flight/Fort/Effects/M_FortCloudShadow"
MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
TOP = B.CLOUDS["base"] + 250.0
CX, CY = 1500.0, 11000.0          # middle of Tormenta, world metres (Tools/out/fort_meta.json)
FINE = 6500.0                     # metres of one repeat of the map over Tormenta

m = unreal.load_asset(PATH) if EAL.does_asset_exist(PATH) else unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_FortCloudShadow", PATH.rsplit("/", 1)[0], unreal.Material, unreal.MaterialFactoryNew())
MEL.delete_all_material_expressions(m)
m.set_editor_property("material_domain", unreal.MaterialDomain.MD_LIGHT_FUNCTION)
cmap = unreal.load_asset("/Game/Flight/Textures/T_CloudMap")
assert cmap, "T_CloudMap not found"
s = B.hlsl(m, f"""float3 p = LWCToFloat(P) * 0.01;
float3 d = normalize(S);
float k = smoothstep(3400.0, 2600.0, length(p.xy - float2({CX}, {CY})));      // 1 over Tormenta
float2 q = p.xy + d.xy / max(d.z, 0.12) * max({TOP} - p.z, 0.0);
float2 uv = k > 0.5 ? q / {FINE} + float2({B.CLOUDS['wind'][0]}, {B.CLOUDS['wind'][1]}) * -T / {FINE} : q {B.CLOUD_UV};
float c = Texture2DSampleLevel(M, MSampler, uv, 1.0).r;
float shade = smoothstep(0.02, 0.10, c) * saturate(({TOP} - p.z) / 300.0);
return 1.0 - shade * (k > 0.5 ? 0.55 : 0.92) * abs(2.0 * k - 1.0) * smoothstep(0.10, 0.30, d.z);""",
           {"P": B.expr(m, unreal.MaterialExpressionWorldPosition, -900, 0), "T": B.expr(m, unreal.MaterialExpressionTime, -900, 100),
            "S": B.mask(m, B.night_param(m, -900, 200, "SunDir"), "rgb", -700, 200), "M": B.tex_object(m, cmap, -900, 300)}, "FLOAT1")
B.out(m, s, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
MEL.recompile_material(m)
EAL.save_loaded_asset(m)
unreal.log(f"[fort_fx] M_FortCloudShadow: {MEL.get_statistics(m).num_pixel_shader_instructions} pixel instructions")
