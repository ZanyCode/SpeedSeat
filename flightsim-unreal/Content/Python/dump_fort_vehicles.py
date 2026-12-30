"""Writes every distance step of the vehicles as plain triangles to Saved/Overhaul/fort_vehicles/lods, for Tools/dev/check_fort_lods.py. Changes nothing.

    python Tools/dev/ssf.py py Content/Python/dump_fort_vehicles.py && python Tools/dev/check_fort_lods.py
"""
import array
import json
import os

import unreal

D = "/Game/Flight/Fort/Vehicles"
OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Saved", "Overhaul", "fort_vehicles", "lods")
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    if f.endswith(".bin"):
        os.remove(os.path.join(OUT, f))
SM = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
info = {}
for p in unreal.EditorAssetLibrary.list_assets(D, recursive=False):
    n = p.split("/")[-1].split(".")[0]
    if not n.startswith("SM_"):
        continue
    q = unreal.load_asset(p)
    b = q.get_bounds()
    info[n] = {"screen": list(SM.get_lod_screen_sizes(q)), "radius": b.sphere_radius, "tris": [q.get_num_triangles(k) for k in range(q.get_num_lods())]}
    for k in range(q.get_num_lods()):
        a = array.array("f")
        for s in range(q.get_num_sections(k)):
            v, t, *_ = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(q, k, s)
            v = [c.to_tuple() for c in v]
            for i in t:
                a.extend(v[i])
        with open(os.path.join(OUT, f"{n}_{k}.bin"), "wb") as f:
            a.tofile(f)
json.dump(info, open(os.path.join(OUT, "info.json"), "w"), indent=1)
unreal.log_warning(f"[build_level] dump_fort_vehicles: {len(info)} meshes")
