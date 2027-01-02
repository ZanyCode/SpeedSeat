"""Brings the foam of the surf and the gloss of the leaves, as they look right in front of the eye, up to date in the materials that the maps use, in place:
the maps and plants themselves stay as they are. The text of every changed Custom node is taken from build_level.py.

    python Tools/dev/ssf.py py Tools/dev/near_again.py
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Python"))
SRC = open(os.path.join(sys.path[0], "build_level.py"), encoding="utf-8").read().replace("\r\n", "\n")


def piece(first, last):
    """from `first` up to and with `last` in build_level.py"""
    a = SRC.index(first)
    return SRC[a:SRC.index(last, a) + len(last)]


MEL = unreal.MaterialEditingLibrary
# (start and end of the piece that is replaced in the node, what comes there)
SEA = [("float edge = smoothstep(9.0, 2.0, S.x)", "// breakers: the foam begins", piece("float edge = smoothstep(9.0, 2.0, S.x)", "// breakers: the foam begins")),
       ("float width = lerp(15.0, 80.0", "float contact = ", piece("float width = lerp(15.0, 80.0", "float contact = ")),
       ("float c = max(max(lip, boil), back);", None, piece("float c = max(max(lip, boil), back);", " * torn;"))]
LEAF = [("return lerp(0.05 * L, 0.", "N);", piece("return lerp(0.05 * L, 0.", "N);")), ("return lerp(0.66, ", "N);", piece("return lerp(0.66, ", "N);"))]

reg = unreal.AssetRegistryHelpers.get_asset_registry()
opt = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
seen = {str(a.package_name) for a in reg.get_assets_by_path("/Game/Maps", recursive=True)}
todo = list(seen)
for _ in range(6):
    todo = [d for p in todo for d in {str(x) for x in reg.get_dependencies(p, opt) or []} if d.startswith("/Game/") and d not in seen]
    seen.update(todo)
for a in reg.get_assets_by_path("/Game/Flight/Vegetation", recursive=True):
    seen.update(str(x) for x in reg.get_dependencies(a.package_name, opt) or [])
for path in sorted(seen):
    name = path.rsplit("/", 1)[1]
    parts = SEA if name.startswith(("M_Ocean", "M_Breaker")) else LEAF if name.startswith(("M_Card", "M_Dry", "M_Litter")) else None
    mat = unreal.load_asset(path) if parts else None
    if not isinstance(mat, unreal.Material):
        continue
    swapped = 0
    for i in range(400):
        e = unreal.find_object(None, f"{path}.{name}:MaterialExpressionCustom_{i}")
        if not e:
            continue
        code = new = str(e.get_editor_property("code")).replace("\r\n", "\n")
        for first, last, text in parts:
            a = new.find(first)
            if a >= 0:
                b = len(new) if last is None else new.index(last, a) + len(last)
                new = new[:a] + text + new[b:]
        if new != code:
            e.set_editor_property("code", new)
            swapped += 1
    if swapped:
        MEL.recompile_material(mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mat)
    unreal.log(f"near again: {name}: {swapped} nodes changed")
