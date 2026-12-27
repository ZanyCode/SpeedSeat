"""Repairs a map built before village.ground() removed its old decals: keeps one ground decal per kind, the one with the newest
material, deletes the layers of earlier builds below it and saves. Imports nothing.
    python Tools/dev/ssf.py py Tools/dev/clean_ground_decals.py"""
import collections
import os

import unreal

eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Island")
content = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
found = collections.defaultdict(list)
for a in eas.get_all_level_actors():
    if isinstance(a, unreal.DecalActor):
        kind = next((k for k in ("GroundVillage", "GroundAirfield", "GroundRunway", "GroundMown") if a.get_actor_label().startswith(k)), None)
        mat = a.decal.get_decal_material()
        if kind:
            f = os.path.join(content, mat.get_path_name().split(".")[0][len("/Game/"):] + ".uasset") if mat else ""
            found[kind].append((os.path.getmtime(f) if os.path.exists(f) else 0.0, mat.get_name() if mat else "none", a))
removed = 0
for kind, items in found.items():
    items.sort(key=lambda q: q[0])
    for _, name, a in items[:-1]:
        eas.destroy_actor(a)
        removed += 1
    unreal.log(f"[decals] {kind}: {len(items)} found, kept {items[-1][1]}")
if removed:
    unreal.log(f"[decals] {removed} removed, saved: {unreal.EditorLevelLibrary.save_current_level()}")
