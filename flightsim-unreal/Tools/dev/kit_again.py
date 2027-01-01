"""Imports single models of the kit again after build_buildings.py; the two materials and the map stay as they are.

    python Tools/dev/ssf.py py Tools/dev/kit_again.py SSF_MESHES=fence_garden,fence_picket
"""
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Python"))
import kit  # noqa: E402

names = set(os.environ["SSF_MESHES"].split(","))
was = {str(m.material_slot_name): m.material_interface for n in sorted(names) for m in unreal.load_asset(f"{kit.DEST}/{n}").static_materials}
kit.kit_material = lambda: next(m for s, m in was.items() if "Glass" not in s)
kit.glass_material = lambda: next((m for s, m in was.items() if "Glass" in s), None)
for name, mesh in kit.meshes(names).items():
    unreal.log(f"kit again: {name} {[mesh.get_num_triangles(k) for k in range(mesh.get_num_lods())]} {was}")
