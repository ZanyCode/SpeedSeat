"""Imports the two map pictures of Tools/make_map.py into /Game/Flight/Map (minimap, large map, map in the Eurofighter's cockpit)."""
import os

import unreal

PROJ = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
try:
    for name in ("T_Map_Island", "T_Map_Fort"):
        t = unreal.AssetImportTask()
        t.filename = os.path.join(PROJ, "Tools", "out", "textures", name + ".png")
        t.destination_path, t.destination_name = "/Game/Flight/Map", name
        t.replace_existing = t.automated = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        tx = unreal.load_asset("/Game/Flight/Map/" + name)
        for k, v in {"srgb": True, "never_stream": True, "address_x": unreal.TextureAddress.TA_CLAMP, "address_y": unreal.TextureAddress.TA_CLAMP,
                     "compression_settings": unreal.TextureCompressionSettings.TC_BC7, "lod_group": unreal.TextureGroup.TEXTUREGROUP_WORLD,
                     "mip_gen_settings": unreal.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE, "filter": unreal.TextureFilter.TF_TRILINEAR,
                     "virtual_texture_streaming": False}.items():
            tx.set_editor_property(k, v)
        unreal.EditorAssetLibrary.save_loaded_asset(tx)
        unreal.log_warning(f"[map] imported {name} {tx.blueprint_get_size_x()}")
finally:
    if os.environ.get("SSF_QUIT") == "1":
        unreal.SystemLibrary.quit_editor()
