"""Writes the lower part of every distance step of the buildings and scanned things to Saved/Overhaul/fort_buildings/lods, for Tools/dev/check_fort_feet.py. Changes nothing.

    python Tools/dev/ssf.py py Content/Python/dump_fort_buildings.py && python Tools/dev/check_fort_feet.py
"""
import array
import json
import os

import unreal

D = "/Game/Flight/Fort/Buildings"
OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Saved", "Overhaul", "fort_buildings", "lods")
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    if f.endswith(".bin"):
        os.remove(os.path.join(OUT, f))
SM = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
info = {}
for p in unreal.EditorAssetLibrary.list_assets(D, recursive=True):
    q = unreal.load_asset(p)
    if not isinstance(q, unreal.StaticMesh) or q.get_num_lods() < 2:
        continue
    n = p[len(D) + 1:].split(".")[0].replace("/", "-")
    info[n] = {"screen": list(SM.get_lod_screen_sizes(q)), "radius": q.get_bounds().sphere_radius, "tris": [q.get_num_triangles(k) for k in range(q.get_num_lods())]}
    low = None
    for k in range(q.get_num_lods()):
        T = []
        for s in range(q.get_num_sections(k)):
            v, t, *_ = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(q, k, s)
            v = [c.to_tuple() for c in v]
            T += [(v[t[i]], v[t[i + 1]], v[t[i + 2]]) for i in range(0, len(t), 3)]
        lowest = min(c[2] for t in T for c in t)
        low = lowest if low is None else low
        info[n].setdefault("low", []).append(lowest)
        a = array.array("f")
        for t in T:
            if min(c[2] for c in t) < max(low, 0) + 60:
                for c in t:
                    a.extend(c)
        with open(os.path.join(OUT, f"{n}_{k}.bin"), "wb") as f:
            a.tofile(f)
json.dump(info, open(os.path.join(OUT, "info.json"), "w"), indent=1)
unreal.log_warning(f"[build_level] dump_fort_buildings: {len(info)} meshes")
