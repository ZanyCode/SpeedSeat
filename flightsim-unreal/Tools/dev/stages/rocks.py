"""Scanned rocks in a row, seen from two sides, and the sea arch."""
import os

import build_level as B
import stage

stage.new("rocks", ground="grey", size=600)
y = 0.0
for k, name in enumerate(B.SCANS):
    mesh, mat = B.scan_rock(name, "cliff" if k > 3 else "basalt")
    sx, sy, sz = stage.size(mesh)
    w = max(sx, sy)
    B.log(f"SCAN {name}: size {(sx, sy, sz)}, box {mesh.get_bounding_box().min} {mesh.get_bounding_box().max}, slots {len(mesh.static_materials)}, triangles {[mesh.get_num_triangles(q) for q in range(mesh.get_num_lods())]}")
    y += w / 2 + 1
    stage.put(mesh, (0, y, 0), material=mat)
    stage.put(mesh, (0, y, 0 - 0), yaw=90, material=mat).set_actor_location(B.unreal.Vector(3000, y * 100, 0), False, False)
    y += w / 2 + 1
stage.person((-4, 4))
m_arch = B.boulder_material(f"{stage.MATS}/M_BoulderW", None)
arch = B.import_fbx_folder(os.path.join(B.TOOLS_OUT, "eggs"), "/Game/Flight/Eggs")["egg_sea_arch"]
stage.put(arch, (0, -400, 0), yaw=100, material=m_arch)
stage.cam("klein", (-7, 6, 3), look=(0, 6, 0), fov=70)
stage.cam("vorn_a", (-22, 30, 5), look=(0, 30, 2), fov=70)
stage.cam("vorn_b", (-26, 62, 6), look=(0, 62, 2), fov=70)
stage.cam("seite_a", (6, 30, 5), look=(30, 30, 2), fov=80)
stage.cam("seite_b", (2, 66, 5), look=(30, 66, 2), fov=80)
stage.cam("hinten", (60, 45, 8), look=(30, 45, 2), fov=90)
stage.cam("bogen", (31, -284, 25), look=(0, -400, 12), fov=60)
stage.cam("bogen_nah", (12, -350, 8), look=(5, -400, 14), fov=70)
