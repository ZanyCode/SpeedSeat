"""Builds the ground material of the island again IN PLACE from the recipe in build_level.py (no level build; the map keeps
pointing at the same asset, and the grass maps in it stay as they are in the package). Usage: SSF_ISLAND_MAT=M_Island_<hash>."""
import os

import unreal

PROJ = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
try:
    os.environ["SSF_NO_MAT_CACHE"] = "1"
    f = os.path.join(PROJ, "Content", "Python", "build_level.py")
    src = open(f, encoding="utf-8").read()
    ns = {"__name__": "recipes", "__file__": f}
    exec(compile(src[:src.rindex("\ntry:\n")], f, "exec"), ns)
    m = unreal.load_asset("/Game/Flight/Materials/Cache/" + os.environ["SSF_ISLAND_MAT"])
    ns["MEL"].delete_all_material_expressions(m)
    ns["new_material"] = lambda path: m
    T = lambda n: unreal.load_asset("/Game/Flight/Textures/" + n)  # noqa: E731
    d, n = (lambda i: T(i + "_diff_2k")), (lambda i: T(i + "_nor_gl_2k"))
    lay = unreal.load_asset("/Game/Flight/Textures/T_IslandColor")
    import json
    meta = json.load(open(os.path.join(PROJ, "Tools", "out", "island_meta.json")))
    t = {"sand_d": d("coast_sand_01"), "sand_n": n("coast_sand_01"), "rock_d": d("rock_face_03"), "rock_n": n("rock_face_03"),
         "forest_d": d("forest_ground_04"), "forest_n": n("forest_ground_04"), "colormap": lay, "masks": T("T_IslandMasks"),
         "crown": T("T_CrownNoise"), "groundcover": T("T_GroundCover"), "x0": meta["landscape_location_cm"][0],
         "extent": (meta["size"] - 1) * meta["spacing_m"] * 100.0}
    for nm, tid, *_ in ns["NEAR_GROUND"]:
        t[f"near_{nm}_d"], t[f"near_{nm}_n"] = d(tid), n(tid)
    missing = [k for k, v in t.items() if v is None]
    if missing:
        raise RuntimeError(f"textures missing: {missing}")
    ns["landscape_material"]("/Game/Flight/Materials/M_Island", t)
    go = ns["expr"](m, unreal.MaterialExpressionLandscapeGrassOutput, -3000, 2400)
    ins = []
    for nm in ns["GROUND_COVER"]:
        gi = unreal.GrassInput()
        gi.set_editor_property("name", nm)
        gi.set_editor_property("grass_type", unreal.load_asset(f"/Game/Flight/Vegetation/Ground/GT_{nm.capitalize()}"))
        ins.append(gi)
    go.set_editor_property("grass_types", ins)
    for nm in ns["GROUND_COVER"]:
        ns["MEL"].connect_material_expressions(ns["GC_W"][nm], "", go, nm)
    ns["MEL"].recompile_material(m)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    unreal.log_warning(f"[field_grass] saved {m.get_path_name()}")
finally:
    if os.environ.get("SSF_QUIT") == "1":
        unreal.SystemLibrary.quit_editor()
