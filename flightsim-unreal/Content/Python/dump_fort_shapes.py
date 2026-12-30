"""For Tools/fort_rooms.py: triangles (m) of everything the stage "nature" places and of the rooms below the ground -> Tools/out/fort_shapes/*.f32,
and what really stands in the saved map -> Tools/out/fort_shapes/map.json. Changes nothing.   python Tools/dev/ssf.py py Content/Python/dump_fort_shapes.py"""
import array
import json
import os
import sys

import unreal

sys.path.insert(0, os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Content", "Python"))
import build_level as BL  # noqa: E402

OUT = os.path.join(BL.TOOLS_OUT, "fort_shapes")
os.makedirs(OUT, exist_ok=True)


def dump(mesh, name):
    a = array.array("f")
    for s in range(mesh.get_num_sections(0)):
        v, t, *_ = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, s)
        v = [c.to_tuple() for c in v]
        for i in t:
            a.extend([k / 100 for k in v[i]])
    if not a:
        raise RuntimeError(f"no triangles for {name}")
    with open(os.path.join(OUT, name + ".f32"), "wb") as f:
        a.tofile(f)


for n in ("bunker", "crewrooms", "secret", "tunnel", "silo", "pen", "pen_stairs", "pen_house"):
    dump(unreal.load_asset("/Game/Flight/Fort/Buildings/" + n), "room_" + n)
plants = BL.loaded_plants()
names = sorted({L["mesh"].split(":")[0] for L in json.load(open(os.path.join(BL.TOOLS_OUT, "fort_nature.json")))["layers"]})
path = {}
for n in names:
    mesh = plants.get(n)
    if n in BL.SCANS:
        mesh = next(a for a in (unreal.load_asset(str(p).split(".")[0]) for p in unreal.EditorAssetLibrary.list_assets(f"/Game/Fab/Megascans/3D/{BL.SCANS[n][0]}/Medium", True) if "/StaticMeshes/" in str(p)) if isinstance(a, unreal.StaticMesh))
    path[mesh.get_path_name()] = n
    dump(mesh, n)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(os.environ.get("SSF_FORT_MAP") or "/Game/Maps/Tormenta")
found = []
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if not str(a.get_folder_path()).lower().endswith("nature"):
        continue
    for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
        n = path.get(c.static_mesh.get_path_name())
        if not n:
            raise RuntimeError(f"{a.get_actor_label()}: unknown mesh {c.static_mesh.get_path_name()}")
        rows = []
        for i in range(c.get_instance_count()):
            t = c.get_instance_transform(i, True)
            t = t if isinstance(t, unreal.Transform) else t[-1]
            y, z = unreal.MathLibrary.quat_rotate_vector(t.rotation, unreal.Vector(0, 1, 0)), unreal.MathLibrary.quat_rotate_vector(t.rotation, unreal.Vector(0, 0, 1))
            rows.append([t.translation.x / 100, t.translation.y / 100, t.translation.z / 100, *y.to_tuple(), *z.to_tuple(), *t.scale3d.to_tuple()])
        found.append({"mesh": n, "group": a.get_actor_label(), "at": rows})
json.dump({"layers": found}, open(os.path.join(OUT, "map.json"), "w"))
unreal.log(f"shapes: {len(names)} meshes, {sum(len(f['at']) for f in found)} pieces in the map")
