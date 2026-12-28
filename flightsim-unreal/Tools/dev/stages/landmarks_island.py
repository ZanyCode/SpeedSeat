"""The landmarks on the island as it is: loads the map, builds them again with the working copy of places.py and landmarks.py, saves nothing.
Views: Tools/shots/review/11_landmarks.txt and 11b_landmarks_more.txt; VIEWS=mark_bottle+egg_shark takes only these.
    ssf.py stage Tools/dev/stages/landmarks_island.py VIEWS=mark_bottle --out ..."""
import importlib
import os
import random

import unreal

import build_level as B
import stage

ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
ONLY = [n for n in os.environ.get("VIEWS", "").split("+") if n]
stage.VIEWS.clear()
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Island")
for a in stage.EAS.get_all_level_actors():
    for tag in a.tags:
        if str(tag) in ("Sun", "Moon"):
            stage._LIGHT[str(tag)] = a
    if a.get_actor_label() in ("LowCloudDome", "Stars"):
        a.set_is_temporarily_hidden_in_editor(True)
G = B.load_shared()
import landmarks  # noqa: E402
import places  # noqa: E402
importlib.reload(places)
importlib.reload(landmarks)
for a in stage.EAS.get_all_level_actors():
    if str(a.get_folder_path()) == "Places/EasterEggs" and not a.get_components_by_class(unreal.InstancedStaticMeshComponent):          # (plants and stones around them stay as they are)
        stage.EAS.destroy_actor(a)
meta = G["meta"]
H = places.Height(os.path.join(B.TOOLS_OUT, "island_height.r16"), meta["size"], meta["spacing_m"], meta["z_scale"])
rw = meta["runway"]


def rp(u, v):
    """as in places.build: metres along and across the runway"""
    import math
    c, s = math.cos(math.radians(rw["heading_deg"])), math.sin(math.radians(rw["heading_deg"]))
    return rw["center"][0] + u * c - v * s, rw["center"][1] + u * s + v * c


keep = os.path.join(B.TOOLS_OUT, "eggs_placed.json")
old = open(keep, encoding="utf-8").read() if os.path.exists(keep) else None
places.build_eggs({"spawn": B.spawn, "simple_material": B.simple_material, "emissive_material": B.emissive_material, "glow_material": B.glow_material, "log": B.log, "mats": G["mats"], "meta": meta,
                   "tools_out": B.TOOLS_OUT, "import_folder": B.import_fbx_folder, "tinted_material": B.tinted_material,
                   "boulder_material": lambda: B.boulder_material(f"{G['mats']}/M_BoulderW", unreal.load_asset("/Game/Flight/Textures/rock_face_03_diff_2k"), world=True)}, H, None, rp, B.log)
if old is not None:
    open(keep, "w", encoding="utf-8").write(old)
cane = [c for a in stage.EAS.get_all_level_actors() if str(a.get_folder_path()) == "Places/EasterEggs" for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent)
        if c.static_mesh and c.static_mesh.get_name() == "SM_Cane"]          # the word of cane is planted by dress_eggs, which does not run here
if cane:
    import json
    x0, y0 = meta["pois"]["village"]["pos"][0] - 0.38 * 520, meta["pois"]["village"]["pos"][1] + 0.93 * 520
    for c in cane:
        c.clear_instances()
    rnd, xf = random.Random(1), []
    for u, v in json.load(open(os.path.join(ROOT, "Tools", "landmark_cane_rows.json"))):
        x, y, k = x0 + 0.92718 * u - 0.37461 * v, y0 + 0.37461 * u + 0.92718 * v, rnd.uniform(0.85, 1.1)
        xf.append(unreal.Transform(unreal.Vector(x * 100, y * 100, H(x, y) * 100), unreal.Rotator(0, 0, rnd.uniform(0, 360)), unreal.Vector(k, k, k)))
    cane[0].add_instances(xf, False, True)
for a in stage.EAS.get_all_level_actors():          # what circles in the game stands in the middle of its circle here
    for n, d in (("turtle", 13), ("shark", 11)):
        if a.get_actor_label().startswith(f"Egg_egg_{n}_") and n + "_mid" in ONLY:
            if n == "shark":          # out to its circle: the middle is the island
                a.set_actor_location(a.get_actor_location() + unreal.Vector(-21000, 0, 0), False, False)
            p = a.get_actor_location() / 100
            stage.cam(n + "_mid", (p.x + d, p.y - d * 0.7, 5.0), look=(p.x, p.y, 0.3), fov=55)
            stage.cam(n + "_air", (p.x - 22, p.y - 14, 34.0), look=(p.x, p.y, 0.0), fov=50)
if "letters_morning" in ONLY:
    stage.cam("letters_morning", (-253, 112, 383.8), yaw=37, pitch=-10.3, fov=60, hour=6.3)
for name in ("11_landmarks", "11b_landmarks_more"):
    for ln in open(os.path.join(ROOT, "Tools", "shots", "review", name + ".txt"), encoding="utf-8"):
        w = [x.strip() for x in ln.split(",")]
        if not ln.startswith("#") and len(w) >= 7:
            n = w[0].split("@")
            v = [float(x) for x in w[1:7]]
            if not ONLY or n[0] in ONLY:
                stage.cam(n[0], v[:3], yaw=v[3], pitch=v[4], fov=v[5], hour=float(n[1]) if len(n) > 1 else 11.0)
