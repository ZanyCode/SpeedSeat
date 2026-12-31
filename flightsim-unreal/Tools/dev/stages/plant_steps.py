"""Every coarse step of every plant of both islands against the sky, all made equally large: sprigs that hang beside their bush, bare stems, holes.
Rows from left to right as printed in the log ("steps s03: ...")."""
import unreal

import stage

V = "/Game/Flight/Vegetation/Plants"
stage.new("plant_steps", ground="forest", size=6000)
todo = []
for path in unreal.EditorAssetLibrary.list_assets(V, recursive=False):
    m = unreal.load_asset(path.split(".")[0])
    if isinstance(m, unreal.StaticMesh) and "GC_" not in m.get_name():
        todo += [(m, k) for k in range(1, m.get_num_lods())]
WIDE = 8
for r in range(0, len(todo), WIDE):
    y0 = r // WIDE * 400 - 2000
    for i, (m, k) in enumerate(todo[r:r + WIDE]):
        b = m.get_bounds()
        s = 500.0 / b.sphere_radius
        a = stage.put(V + "/" + m.get_name(), (0, y0 + i * 12, 0.3), scale=s)
        a.static_mesh_component.set_editor_property("forced_lod_model", k + 1)
    stage.cam(f"s{r // WIDE:02d}", (-46, y0 + 42, 1.2), look=(0, y0 + 42, 6), fov=92)
    unreal.log(f"steps s{r // WIDE:02d}: " + " | ".join(f"{m.get_name()[3:]} {k}" for m, k in todo[r:r + WIDE]))
