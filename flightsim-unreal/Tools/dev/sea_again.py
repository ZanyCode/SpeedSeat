"""Brings the rim of foam in the water materials of the maps up to date, in place: the maps themselves stay as they are.
What it does is what water_material() in build_level.py builds: the ground does not count as something that stands in the water.

    python Tools/dev/ssf.py py Tools/dev/sea_again.py
"""
import unreal

OLD = "return smoothstep(190.0, 20.0, DF);"
NEW = "return max(smoothstep(190.0, 20.0, DF) - smoothstep(190.0, 20.0, D * 100.0), 0.0);"
# sea_height_code(): the fine ripples end before the grid of the sea becomes too coarse for them
PARTS = [("float2 N = float2(Texture2DSampleLevel(F, FSampler, p / 95.0, 1).g,", "float2 N = float2(Texture2DSampleLevel(F, FSampler, p / 95.0, 1.0 + 4.0 * smoothstep(40.0, 88.0, dist)).g,"),
         ("* saturate(1.5 - abs(S.x) * 0.17);", "* saturate(1.5 - abs(S.x) * 0.17) * smoothstep(88.0, 50.0, dist);")]
MEL = unreal.MaterialEditingLibrary

reg = unreal.AssetRegistryHelpers.get_asset_registry()
opt = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
seen = {str(a.package_name) for a in reg.get_assets_by_path("/Game/Maps", recursive=True)}
todo = list(seen)
for _ in range(5):
    todo = [d for p in todo for d in {str(x) for x in reg.get_dependencies(p, opt) or []} if d.startswith("/Game/") and d not in seen]
    seen.update(todo)
for path in sorted(d for d in seen if d.rsplit("/", 1)[1].startswith(("M_Ocean", "M_Breaker"))):
    mat, name = unreal.load_asset(path), path.rsplit("/", 1)[1]
    if not isinstance(mat, unreal.Material):
        continue
    nodes = [e for e in (unreal.find_object(None, f"{path}.{name}:MaterialExpressionCustom_{i}") for i in range(400)) if e]
    swapped = 0
    for e in nodes:
        code = new = str(e.get_editor_property("code"))
        for a, b in PARTS:
            new = new.replace(a, b)
        if new != code:
            e.set_editor_property("code", new)
            swapped += 1
    if swapped:
        MEL.recompile_material(mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log(f"sea again: {name}: ripples changed in {swapped} nodes")
    rim = [e for e in nodes if str(e.get_editor_property("code")).strip() == OLD]
    depth = [e for e in nodes if "return lerp(30.0, d * d * 30.0" in str(e.get_editor_property("code"))]
    if len(rim) == 1 and len(depth) == 1:
        new = unreal.CustomInput()
        new.set_editor_property("input_name", "D")
        rim[0].set_editor_property("inputs", list(rim[0].get_editor_property("inputs")) + [new])
        rim[0].set_editor_property("code", NEW)
        ok = MEL.connect_material_expressions(depth[0], "", rim[0], "D")
        MEL.recompile_material(mat)
        if ok:
            unreal.EditorAssetLibrary.save_loaded_asset(mat)
        unreal.log(f"sea again: {name}: changed, connected {ok}")
    else:
        unreal.log(f"sea again: {name}: {len(nodes)} nodes, rim {len(rim)}, depth {len(depth)}: left alone")
