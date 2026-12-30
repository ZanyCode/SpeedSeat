"""Writes the pictures of the Megascans surfaces that the military island uses to Tools/out/fort/fab, for Tools/make_fort_surfaces.py.

    python Tools/dev/ssf.py py Content/Python/export_fort_surfaces.py
"""
import os
import sys

import unreal

TOOLS = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools")
sys.path.insert(0, TOOLS)
from fort_surfaces import FAB  # noqa: E402

OUT = os.path.join(TOOLS, "out", "fort", "fab")
os.makedirs(OUT, exist_ok=True)
EAL, AR = unreal.EditorAssetLibrary, unreal.AssetRegistryHelpers.get_asset_registry()
AR.scan_paths_synchronous(["/Game/Fab/Megascans/Surfaces"], True)
for name, key in FAB.items():
    paths = [p.split(".")[0] for p in EAL.list_assets("/Game/Fab/Megascans/Surfaces", True) if key in p and p.split("/")[-1].startswith("T_")]
    for suffix in ("_B", "_N", "_ORM"):
        hit = [p for p in paths if p.endswith(suffix)]
        if not hit:
            unreal.log_error(f"fort surfaces: {name} ({key}) has no {suffix}: {paths}")
            continue
        t = unreal.AssetExportTask()
        t.object, t.filename = unreal.load_asset(hit[0]), os.path.join(OUT, name + suffix + ".png")
        t.exporter, t.automated, t.replace_identical, t.prompt = unreal.TextureExporterPNG(), True, True, False
        unreal.log(f"[build_level] fort surface {name}{suffix}: {unreal.Exporter.run_asset_export_task(t)}")
