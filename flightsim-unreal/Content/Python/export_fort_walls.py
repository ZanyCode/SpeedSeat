"""Writes the scanned walls of the cliffs as FBX to Tools/out/fort_walls (only local, never in Git); then, for the reliefs that Tools/fort_walls.py reads:
    python Tools/dev/ssf.py py Content/Python/export_fort_walls.py
    blender -b --factory-startup -P Tools/fort_walls_convert.py
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Python"))
import build_level as BL  # noqa: E402

out = os.path.join(BL.TOOLS_OUT, "fort_walls")
os.makedirs(out, exist_ok=True)
for n in ("lava_cliff", "dolerite_a", "dolerite_b", "nordic", "quarry"):
    folder = BL.SCANS[n][0]
    meshes = (unreal.load_asset(str(p).split(".")[0]) for p in unreal.EditorAssetLibrary.list_assets(f"/Game/Fab/Megascans/3D/{folder}/Medium", True) if "/StaticMeshes/" in str(p))
    mesh = next(a for a in meshes if isinstance(a, unreal.StaticMesh))
    t, o = unreal.AssetExportTask(), unreal.FbxExportOption()
    o.set_editor_property("collision", False)
    o.set_editor_property("level_of_detail", False)
    for k, v in (("object", mesh), ("filename", os.path.join(out, n + ".fbx")), ("automated", True), ("prompt", False), ("replace_identical", True), ("options", o)):
        t.set_editor_property(k, v)
    unreal.log(f"{n}: {unreal.Exporter.run_asset_export_task(t)}")
