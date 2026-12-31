"""The painted clouds of Niedrig as an own material: recipe low_cloud_material of build_level.py, without touching the other sky materials or a map.

    SSF_AGENT=fort_terrain python Tools/dev/ssf.py py Content/Python/import_fort_clouds.py

AFlightDayNight takes M_FortLowClouds before MI_LowClouds (over both islands: it is one sky)."""
import os

import unreal

import build_level as B

MEL, EAL = unreal.MaterialEditingLibrary, unreal.EditorAssetLibrary
LOW = "/Game/Flight/Fort/Effects/M_FortLowClouds"
if EAL.does_asset_exist(LOW):
    m = unreal.load_asset(LOW)
    MEL.delete_all_material_expressions(m)
    B.new_material = lambda path: m
else:
    B.new_material = lambda path: unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_FortLowClouds", LOW.rsplit("/", 1)[0], unreal.Material, unreal.MaterialFactoryNew())
os.environ["SSF_NO_MAT_CACHE"] = "1"
m = B.low_cloud_material(LOW, unreal.load_asset("/Game/Flight/Textures/T_CloudMap"), unreal.load_asset("/Game/Flight/Textures/T_Cirrus"))
del os.environ["SSF_NO_MAT_CACHE"]
assert m.get_path_name().startswith(LOW), m.get_path_name()
MEL.recompile_material(m)
EAL.save_loaded_asset(m)
unreal.log(f"[fort_fx] M_FortLowClouds: {MEL.get_statistics(m).num_pixel_shader_instructions} pixel instructions")
