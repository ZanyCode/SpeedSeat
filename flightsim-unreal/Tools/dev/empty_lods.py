"""Finds meshes with an empty LOD: the FBX import refuses broken polygons and still saves the asset (python Tools/dev/ssf.py py Tools/dev/empty_lods.py)."""
import unreal

found = []
reg = unreal.AssetRegistryHelpers.get_asset_registry()
assets = [a for a in reg.get_assets_by_path("/Game", True) if str(a.asset_class_path.asset_name) == "StaticMesh"]
for i, a in enumerate(assets):
    m = a.get_asset()
    if m:
        t = [m.get_num_triangles(k) for k in range(m.get_num_lods())]
        if not t or min(t) == 0 or any(b > c * 1.05 for c, b in zip(t, t[1:])):
            found.append(f"{a.package_name} {t}")
    if i % 100 == 99:
        m = None
        unreal.SystemLibrary.collect_garbage()
out = unreal.Paths.project_saved_dir() + "Overhaul/empty_lods.txt"
open(out, "w").write(f"{len(assets)} meshes, {len(found)} with an empty LOD or one with more triangles than the LOD before\n" + "\n".join(found))
unreal.log(f"empty_lods: {len(found)} of {len(assets)}, see {out}")
