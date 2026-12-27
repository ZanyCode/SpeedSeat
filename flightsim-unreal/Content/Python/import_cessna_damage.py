"""Imports the Cessna's break-off parts (Tools/build_cessna_damage.py -> Tools/out/cessna/SM_CessnaD_*.fbx).

    UnrealEditor-Cmd.exe SpeedSeatFlight.uproject -ExecutePythonScript=Content/Python/import_cessna_damage.py

Does not touch the level or any existing asset: the materials are taken from the slots of the Cessna meshes that are
already there. A full build_level.py run imports the same files with the rest of the Cessna. SSF_QUIT=1 closes the editor.
"""
import glob
import os

import unreal

DEST = "/Game/Flight/Cessna"
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "out", "cessna")


def slot_name(sm):
    return str(sm.material_slot_name).split(".")[0]


def main():
    by_slot = {}
    for n in ("Airframe", "Interior", "Propeller", "Lights", "Elevator"):
        mesh = unreal.load_asset(f"{DEST}/SM_Cessna_{n}")
        for sm in mesh.static_materials if mesh else ():
            by_slot.setdefault(slot_name(sm), sm.material_interface)
    files = sorted(glob.glob(os.path.join(SRC, "SM_CessnaD_*.fbx")))
    done = 0
    for f in files:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path = f, DEST
        t.automated = t.replace_existing = t.save = True
        o = unreal.FbxImportUI()
        o.import_materials = o.import_textures = o.import_as_skeletal = False
        d = o.static_mesh_import_data
        d.combine_meshes = True
        d.generate_lightmap_u_vs = d.auto_generate_collision = False
        d.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        d.vertex_color_import_option = unreal.VertexColorImportOption.REPLACE
        t.options = o
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        name = os.path.splitext(os.path.basename(f))[0]
        mesh = unreal.load_asset(f"{DEST}/{name}")
        if not mesh:
            unreal.log_error(f"[cessna_damage] {name} was not imported")
            continue
        for i, sm in enumerate(mesh.static_materials):
            m = by_slot.get(slot_name(sm))
            if m:
                mesh.set_material(i, m)
            else:
                unreal.log_error(f"[cessna_damage] {name}: no material for slot {slot_name(sm)}")
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)
        b = mesh.get_bounding_box()
        unreal.log(f"[cessna_damage] {name} min {b.min.to_tuple()} max {b.max.to_tuple()} slots {[slot_name(s) for s in mesh.static_materials]}")
        done += 1
    unreal.log(f"[cessna_damage] DONE {done} of {len(files)} parts")


main()
if os.environ.get("SSF_QUIT") == "1":
    unreal.SystemLibrary.quit_editor()
