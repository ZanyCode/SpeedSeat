"""Imports single rooms of Isla Tormenta again after build_fort_buildings.py; materials, settings and the map stay as they are.

    python Tools/dev/ssf.py py Tools/dev/fort_rooms_again.py SSF_ROOMS=bunker,tunnel
"""
import json
import os
import sys

import unreal

PROJ = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
sys.path.insert(0, os.path.join(PROJ, "Content", "Python"))
import kit  # noqa: E402

DEST, SRC = "/Game/Flight/Fort/Buildings", os.path.join(PROJ, "Tools", "out", "fort", "mesh")
info = json.load(open(os.path.join(SRC, "fort.json")))
sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
for name in os.environ["SSF_ROOMS"].split(","):
    old = unreal.load_asset(f"{DEST}/{name}")
    assert old and old.get_num_lods() == 1, f"{name}: only models with one LOD"
    was = {str(m.material_slot_name): m.material_interface for m in old.static_materials}
    bs = sme.get_lod_build_settings(old, 0)
    flag = old.get_editor_property("body_setup").get_editor_property("collision_trace_flag")
    mesh = kit._import(os.path.join(SRC, name + ".fbx"), DEST, info[name]["hulls"] > 0)
    sme.set_lod_build_settings(mesh, 0, bs)
    ns = mesh.get_editor_property("nanite_settings")
    if ns.enabled:
        ns.enabled = False
        mesh.set_editor_property("nanite_settings", ns)
    for i, m in enumerate(mesh.static_materials):
        mesh.set_material(i, was[str(m.material_slot_name)])
    mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", flag)
    have = sme.get_convex_collision_count(mesh) + sme.get_simple_collision_count(mesh)
    assert have == info[name]["hulls"], f"{name}: {have} collision shapes instead of {info[name]['hulls']}"
    assert unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    unreal.log(f"room {name}: {mesh.get_num_triangles(0)} triangles, {have} shapes, {was}")
