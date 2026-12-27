"""Which placed meshes the vehicles can hit (editor script, reads the map only).

    python Tools/dev/ssf.py py Tools/dev/collision_report.py [OUT=<file.txt>]

One line per mesh and collision setting: components, instances, half size in m, simple shapes, trace mode, triangles used, folder.
Things over half a metre without collision come first. Plants are not in it: FlightObstacles.cpp knows them by name.
"""
import collections
import os

import unreal

OUT = os.environ.get("OUT") or os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "Overhaul", "physics", "collision.txt")
SME = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
LIB = unreal.EditorAssetLibrary

if not unreal.EditorLevelLibrary.get_editor_world().get_path_name().startswith("/Game/Maps/Island"):
    unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Island")
rows = collections.defaultdict(lambda: [0, 0, 0.0, "", set()])
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if isinstance(a, unreal.IslandScatter):
        for L in a.get_editor_property("scatter_layers"):
            for m in L.get_editor_property("meshes"):
                if m:
                    r = rows[(m.get_path_name(), "scatter, " + ("collides" if L.get_editor_property("collision") else "no collision"))]
                    r[0] += 1
                    r[3] = str(L.get_editor_property("layer_name")) if hasattr(L, "layer_name") else "scatter"
        continue
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        m = c.static_mesh
        if not m:
            continue
        s = c.get_world_scale()
        big = m.get_bounds().box_extent * max(abs(s.x), abs(s.y), abs(s.z)) * 0.01
        n = c.get_instance_count() if isinstance(c, unreal.InstancedStaticMeshComponent) else 1
        r = rows[(m.get_path_name(), str(c.get_collision_enabled()).split(".")[-1].split(":")[0] + " " + str(c.get_collision_object_type()).split(".")[-1].split(":")[0])]
        r[0] += 1
        r[1] += n
        r[2] = max(r[2], big.length())
        r[3] = str(a.get_folder_path())
        r[4].update(str(t) for t in a.tags)
lines = []
for (path, how), (comps, n, size, folder, tags) in rows.items():
    m = LIB.load_asset(path)
    body = m.get_editor_property("body_setup")
    mode = str(body.get_editor_property("collision_trace_flag")).split(".")[-1].split(":")[0] if body else "NO BODY"
    lod = m.get_editor_property("lod_for_collision")
    tris = m.get_num_triangles(min(lod, m.get_num_lods() - 1))
    off = "NO_COLLISION" in how or "no collision" in how
    bad = 0 if off and size > 0.5 else 1
    lines.append((bad, -size, f"{'--' if off else 'ok'} {path.split('.')[0]:90s} {how:40s} comps {comps:4d} inst {n:6d} half {size:7.1f} m simple {SME.get_simple_collision_count(m)} convex {SME.get_convex_collision_count(m)} {mode} lod {lod} tris {tris} {folder} {','.join(sorted(tags))}"))
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(x[2] for x in sorted(lines)))
unreal.log(f"collision report: {len(lines)} lines in {OUT}")
