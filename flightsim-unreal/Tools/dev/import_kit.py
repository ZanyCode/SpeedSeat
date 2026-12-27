"""Imports the changed kit meshes and checks their collision shapes, without touching a map.

    python Tools/dev/ssf.py py Tools/dev/import_kit.py
"""
import importlib
import json
import os

import unreal

import build_level as B
import kit

importlib.reload(kit)
info = json.load(open(os.path.join(kit.KIT, "mesh", "kit.json")))
sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
bad = 0
for name, m in kit.meshes().items():
    if name not in info:                                        # the figures have their own importer
        continue
    n, want = sme.get_convex_collision_count(m) + sme.get_simple_collision_count(m), info[name].get("hulls", 0)
    flag = str(m.get_editor_property("body_setup").get_editor_property("collision_trace_flag"))
    if n != want or (want > 0) != ("SIMPLE_AS_COMPLEX" in flag):
        bad += 1
        B.log(f"kit check: {name}: {n} shapes, {want} expected, {flag}")
B.log(f"kit check: {len(info)} meshes, {bad} with wrong collision")
