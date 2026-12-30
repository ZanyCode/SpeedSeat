"""Stage "nature" of the military island: plants and rocks from Tools/out/fort_nature.json (Tools/make_fort_nature.py)."""
import json
import os

import unreal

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
                scans[name] = B.scan_rock(*name.split(":"))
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
