"""Everything that stands on Isla Tormenta, for the check of Tools/fort_floating.py (only reads the map):
Tools/out/fort_shapes/pieces.json   every static mesh component and instance: [label, folder, mesh, [[place cm, rotation xyzw, scale], ...]]
Tools/out/fort_shapes/all/*.f32     the triangles of their meshes (m)
Tools/out/fort_shapes/grass.bin     the heights on which the landscape's own grass stands
Tools/out/fort_shapes/weights.bin   where which kind of it grows

    python Tools/dev/ssf.py py Content/Python/dump_fort_pieces.py
"""
import array
import hashlib
import json
import os

import unreal

OUT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "out", "fort_shapes")
MAP = os.environ.get("SSF_FORT_MAP", "/Game/Maps/Tormenta")

os.makedirs(OUT, exist_ok=True)
unreal.EditorLoadingAndSavingUtils.load_map(MAP)
rows, land = [], None
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if isinstance(a, unreal.Landscape):
        land = a
        continue
    for m in a.get_components_by_class(unreal.StaticMeshComponent):
        mesh = m.get_editor_property("static_mesh")
        if not mesh:
            continue
        ism = isinstance(m, unreal.InstancedStaticMeshComponent)
        xf = [m.get_instance_transform(i, True) for i in range(m.get_instance_count())] if ism else [m.get_world_transform()]
        out = []
        for t in xf:
            q, s, p = t.rotation, t.scale3d, t.translation
            out.append([round(v, 4) for v in (p.x, p.y, p.z, q.x, q.y, q.z, q.w, s.x, s.y, s.z)])
        rows.append([a.get_actor_label(), str(a.get_folder_path()), mesh.get_path_name().split(".")[0], out])
os.makedirs(os.path.join(OUT, "all"), exist_ok=True)
for path in sorted({r[2] for r in rows}):
    mesh, tri = unreal.load_asset(path), array.array("f")
    for s in range(mesh.get_num_sections(0)):
        v, t, *_ = unreal.ProceduralMeshLibrary.get_section_from_static_mesh(mesh, 0, s)
        v = [(c.x / 100, c.y / 100, c.z / 100) for c in v]
        for i in t:
            tri.extend(v[i])
    with open(os.path.join(OUT, "all", hashlib.md5(path.encode()).hexdigest()[:12] + ".f32"), "wb") as f:
        tri.tofile(f)
with open(os.path.join(OUT, "pieces.json"), "w") as f:
    json.dump(rows, f)
n = unreal.IslandBuilderLibrary.dump_grass_heights(land, os.path.join(OUT, "grass.bin"))
unreal.IslandBuilderLibrary.dump_grass_weights(land, os.path.join(OUT, "weights.bin"))
unreal.log(f"pieces of {MAP}: {sum(len(r[3]) for r in rows)} in {len(rows)} groups, grass heights of {n} components")
unreal.EditorLoadingAndSavingUtils.load_map("/Engine/Maps/Entry")
