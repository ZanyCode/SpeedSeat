"""The sea of the island: loads the map, replaces only the water material and nothing is saved. Trees grow at runtime, so there
are none. The views are those of Tools/shots/review/04_water.txt plus close-ups.
    ssf.py stage Tools/dev/stages/water.py --out ..."""
import os

import unreal

import build_level as B
import stage

stage.VIEWS.clear()
unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Island")
for a in stage.EAS.get_all_level_actors():
    for tag in a.tags:
        if str(tag) in ("Sun", "Moon"):
            stage._LIGHT[str(tag)] = a
    if a.get_actor_label() in (("Clouds", "Stars") if os.environ.get("LOWCLOUDS") else ("LowCloudDome", "Stars")):
        a.set_is_temporarily_hidden_in_editor(True)
NEW = os.environ.get("SEA")          # SEA=<file>: water_material and make_water_material from that file instead of build_level.py, to try things without touching the island
if NEW:
    exec(compile(open(NEW, encoding="utf-8").read(), NEW, "exec"), B.__dict__)
m = B.load_shared()["m_water"]()
if not os.environ.get("OLD"):
    for a in stage.EAS.get_all_level_actors():
        if a.get_actor_label().startswith("Ocean_"):
            a.static_mesh_component.set_material(0, m)
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
for ln in open(os.path.join(ROOT, "Tools", "shots", "review", "04_water.txt"), encoding="utf-8"):
    w = [x.strip() for x in ln.split(",")]
    if not ln.startswith("#") and len(w) >= 7:
        n = w[0].split("@")
        v = [float(x) for x in w[1:7]]
        stage.cam(n[0], v[:3], yaw=v[3], pitch=v[4], fov=v[5], hour=float(n[1]) if len(n) > 1 else 11.0)
for c in os.environ.get("CVARS", "").split(";"):          # e.g. CVARS=r.Water.SingleLayer.Reflection=2
    if c:
        unreal.SystemLibrary.execute_console_command(None, c.replace("=", " "))
stage.cam("horizont_hoch", (-4800, -4600, 1600), yaw=230, pitch=-3, fov=70)
stage.cam("nah", (-4400, -4300, 3), yaw=225, pitch=-8, fov=70)
stage.cam("riff_nah", (-3400, -2250, 90), yaw=60, pitch=-35, fov=60)
stage.cam("abend", (-2600, -4300, 120), yaw=265, pitch=-3, fov=70, hour=17.9)
