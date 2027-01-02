"""The painted clouds of Niedrig as an own material: recipe low_cloud_material of build_level.py, without touching the other sky materials or a map.

    SSF_AGENT=fort_terrain python Tools/dev/ssf.py py Content/Python/import_fort_clouds.py

AFlightDayNight takes M_FortLowClouds before MI_LowClouds (over both islands: it is one sky). M_FortCloudsAbove is the same for a camera in or above
the clouds. SSF_BAKE=1: also the material that paints them (MI_CloudBake)."""
import os

import unreal

import build_level as B

MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
CMAP = unreal.load_asset("/Game/Flight/Textures/T_CloudMap")
if os.environ.get("SSF_BAKE") == "1":
    bake = B.cloud_bake_material("/Game/Flight/Materials/M_CloudBake", CMAP, unreal.load_asset("/Game/Flight/Textures/VT_CloudNoise"))
    B.sky_instance("MI_CloudBake", bake)
    unreal.log(f"[fort_fx] MI_CloudBake: {bake.get_path_name()}")
fresh = B.new_material
for name, above in (("M_FortLowClouds", False), ("M_FortCloudsAbove", True)):
    path = "/Game/Flight/Fort/Effects/" + name
    if name in os.environ.get("SSF_SKIP", ""):
        continue
    if EAL.does_asset_exist(path):
        m = unreal.load_asset(path)
        MEL.delete_all_material_expressions(m)
    else:
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, path.rsplit("/", 1)[0], unreal.Material, unreal.MaterialFactoryNew())
    B.new_material = lambda p, m=m: m
    os.environ["SSF_NO_MAT_CACHE"] = "1"
    m = B.low_cloud_material(path, CMAP, unreal.load_asset("/Game/Flight/Textures/T_Cirrus"), above)
    del os.environ["SSF_NO_MAT_CACHE"]
    assert m.get_path_name().startswith(path), m.get_path_name()
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    unreal.log(f"[fort_fx] {name}: {MEL.get_statistics(m).num_pixel_shader_instructions} pixel instructions")
B.new_material = fresh
