"""Stage "nature" of the military island: plants and rocks from Tools/out/fort_nature.json (Tools/make_fort_nature.py)."""
import hashlib
import json
import os

import unreal

# the rocks of this island: the beds of the ground behind them run through them (build_fort.py, "beds of the cliffs"), warm like the slope above the portal
# of the bunker, black and wet where the sea reaches, with white water running off them
OWN = """
#if !SSF_CLIFF
{ float2 q9 = mul(float2x2(0.799, -0.602, 0.602, 0.799), wp.xy) + 17.0;
float bed = Crown.SampleLevel(S, float2(wp.z / 95.0 + Crown.SampleLevel(S, q9 / 760.0, 1).r * 0.35, 0.37), 4).r;
c *= lerp(1.0.xxx, lerp(lerp(float3(0.74, 0.72, 0.72), float3(1.75, 1.20, 0.78), smoothstep(0.30, 0.42, bed)), float3(1.90, 1.62, 1.18), smoothstep(0.50, 0.62, bed)), 0.80);
float hill = smoothstep(230.0, 130.0, length(wp.xy - float2(2060.0, 11330.0))), inl = smoothstep(560.0, 430.0, length(wp.xy - float2(2180.0, 11300.0)));
c = lerp(c, lerp(c, dot(c, float3(0.3, 0.59, 0.11)).xxx * float3(1.10, 1.00, 0.88), 0.55), inl);          // away from the coast the rock has the colour of the slope it stands in: orange lumps looked like crumbs
c = lerp(c, c * float3(1.22, 1.16, 1.06), hill);
float sea = wp.z + (big - 0.4) * 3.0, dry = smoothstep(2.6, 7.5, sea);
c *= lerp(0.70, 1.0, dry); wetr = max(wetr, 0.8 * (1 - dry));
c = lerp(c, float3(0.022, 0.030, 0.012) * clamp(rel, 0.4, 1.6), 0.6 * smoothstep(2.6, 1.2, sea));
float run = 0.7 + 2.1 * (0.5 + 0.5 * sin(View.GameTime * 0.65 + big * 14.0)), lace = Crown.SampleLevel(S, float2(dot(wp.xy, float2(0.7, 0.7)) / 9.0, wp.z / 26.0 + View.GameTime * 0.012), 1).r;
c = lerp(c, float3(0.60, 0.65, 0.68), 0.85 * smoothstep(run, run * 0.3, wp.z) * smoothstep(0.40, 0.56, lace) * smoothstep(1500.0, 1700.0, wp.x)); }          // the cliffs lie in the north, the beach in the south
#endif
"""


def own_scan(B, name, look):
    """the scanned rock with the material of this island (its own copy: the main island keeps its rocks as they are)"""
    mesh, _ = B.scan_rock(name, look)
    if not mesh:
        return None, None
    folder, sid = B.SCANS[name]
    code = B.SCAN_HLSL
    end = "OutR = lerp(lerp(0.85"
    assert code.count(end) == 1
    code = code.replace(end, OWN + end)
    path = f"/Game/Flight/Fort/Terrain/Mat/M_FortScan_{sid}_{look}_{hashlib.md5(code.encode()).hexdigest()[:6]}"
    if not unreal.EditorAssetLibrary.does_asset_exist(path):
        root = f"/Game/Fab/Megascans/3D/{folder}/Medium"
        paths = [str(p).split(".")[0] for p in unreal.EditorAssetLibrary.list_assets(root, True)]
        tb, tn = (next(unreal.load_asset(p) for p in paths if p.lower().endswith(f"t_{sid}_2k_{k}".lower())) for k in "BN")
        tint, moss = {"basalt": ((0.064, 0.058, 0.050), 0.0), "talus": ((0.112, 0.098, 0.082), 0.35), "clinker": ((0.046, 0.043, 0.041), 0.0)}[look]
        old = B.SCAN_HLSL
        B._MAT_TARGET[0], B.SCAN_HLSL = path, code
        os.environ["SSF_NO_MAT_CACHE"] = "1"
        try:
            B.scan_rock_material(path, tb, tn, tint, moss)
        finally:
            B._MAT_TARGET[0], B.SCAN_HLSL = None, old
            os.environ.pop("SSF_NO_MAT_CACHE", None)
    return mesh, unreal.load_asset(path)


CELL = 0          # one component per mesh and group: the engine sorts the instances into a tree of its own


def build(c):
    B = c.BL
    layers = json.load(open(os.path.join(B.TOOLS_OUT, "fort_nature.json")))["layers"]
    plants, scans, count = B.loaded_plants(), {}, {}
    rot, V, T = unreal.MathLibrary.make_rot_from_zy, unreal.Vector, unreal.Transform
    for L in layers:
        name, mats = L["mesh"], None
        if ":" in name:
            if name not in scans:
                scans[name] = own_scan(B, *name.split(":"))
            mesh, mat = scans[name]
            mats = [mat] * len(mesh.static_materials) if mesh else None
        else:
            mesh = plants.get(name)
            if name.startswith("SM_GC_"):          # grass in the colours of this island, as the landscape lays it
                gt = unreal.load_asset("/Game/Flight/Fort/Terrain/GT_FortSavanna")
                mats = next((list(v.get_editor_property("override_materials")) for v in gt.get_editor_property("grass_varieties") if v.get_editor_property("grass_mesh") == mesh), None) or None
        if not mesh:
            c.log(f"nature: {name} is missing")
            continue
        xf = [T(V(p[0] * 100, p[1] * 100, p[2] * 100), rot(V(*p[6:9]), V(*p[3:6])), V(*p[9:12])) for p in L["at"]]
        a = c.instances(mesh, xf, f"{L['group']}_{name.split(':')[0]}", collide=L["collide"], cull=L["cull"], shadow=L["shadow"], materials=mats)
        comp = a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent)[0]
        for k, v in (("receives_decals", False), ("world_position_offset_disable_distance", 25000), ("affect_distance_field_lighting", False),
                     ("shadow_cache_invalidation_behavior", unreal.ShadowCacheInvalidationBehavior.RIGID)):
            try:
                comp.set_editor_property(k, v)
            except Exception as e:  # noqa: BLE001
                c.log(f"nature: {k}: {e}")
        count[L["group"]] = count.get(L["group"], 0) + len(xf)
    c.log("nature: " + ", ".join(f"{k} {v}" for k, v in count.items()))
