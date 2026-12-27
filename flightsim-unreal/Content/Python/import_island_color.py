"""Imports the colour map of the island again after Tools/match_meadow_ground.py (no level build, materials stay)."""
import os

import unreal

PROJ = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
PATH = "/Game/Flight/Textures/T_IslandColor"
KEEP = ("srgb", "compression_settings", "address_x", "address_y", "filter", "never_stream", "lod_group", "mip_gen_settings", "max_texture_size", "virtual_texture_streaming")
try:
    old = {k: unreal.load_asset(PATH).get_editor_property(k) for k in KEEP}
    t = unreal.AssetImportTask()
    t.filename = os.path.join(PROJ, "Tools", "out", "textures", "T_IslandColor.png")
    t.destination_path, t.destination_name = PATH.rsplit("/", 1)
    t.replace_existing = t.automated = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tx = unreal.load_asset(PATH)
    for k, v in old.items():
        if tx.get_editor_property(k) != v:
            tx.set_editor_property(k, v)
    unreal.EditorAssetLibrary.save_loaded_asset(tx)
    unreal.log_warning(f"[field_grass] imported {PATH} {tx.blueprint_get_size_x()} {old}")
finally:
    if os.environ.get("SSF_QUIT") == "1":
        unreal.SystemLibrary.quit_editor()
