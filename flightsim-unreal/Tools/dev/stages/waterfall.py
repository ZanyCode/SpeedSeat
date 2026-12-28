"""Waterfall, pool and brook on the finished island: the meshes of Tools/out/waterfall under names of their own, so nothing shared is overwritten.
NEW=<file>: waterfall_material / fresh_material from that file instead of build_level.py. ONLY=a+b: only these views."""
import math
import os

import unreal

import build_level as B
import stage

unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Island")
stage.VIEWS.clear()
for a in stage.EAS.get_all_level_actors():
    for tag in a.tags:
        if str(tag) in ("Sun", "Moon"):
            stage._LIGHT[str(tag)] = a
    if a.get_actor_label() in ("LowCloudDome", "Stars"):
        a.set_is_temporarily_hidden_in_editor(True)
    if a.get_actor_label().startswith("WF_"):
        stage.EAS.destroy_actor(a)
if os.environ.get("NEW"):
    exec(compile(open(os.environ["NEW"], encoding="utf-8").read(), os.environ["NEW"], "exec"), B.__dict__)
wf = B.json.load(open(os.path.join(B.TOOLS_OUT, "island_meta.json")))["pois"]["waterfall"]
folder, dest = os.path.join(B.TOOLS_OUT, "waterfall"), "/Game/Flight/WaterfallTest"
noise = unreal.load_asset("/Game/Flight/Textures/T_CrownNoise")
fall = B.waterfall_material("/Game/Flight/Materials/M_Waterfall", None, noise)
pool, flow = (B.fresh_material(f"/Game/Flight/Materials/{n}", f) for n, f in (("M_PoolWater", False), ("M_BrookWater", True)))
for n, mesh in sorted(B.import_fbx_folder(folder, dest).items()):
    if "Rock" not in n:
        a = B.spawn(unreal.StaticMeshActor, (wf["pos"][0] * 100, wf["pos"][1] * 100, 0), (0, 0, 0), n)
        c = a.static_mesh_component
        c.set_static_mesh(mesh)
        c.set_material(0, fall if "Fall" in n else pool if "Pool" in n else flow)
        c.set_collision_profile_name("NoCollision")
        c.set_editor_property("cast_shadow", False)
        c.set_editor_property("translucency_sort_priority", 2 if "Fall" in n else 0 if "Pool" in n else 1)
only = [x for x in os.environ.get("ONLY", "").split("+") if x]


def cam(name, *a, **k):
    if not only or name in only:
        stage.cam(name, *a, **k)


cam("wasserfall", (-350, -323, 98), yaw=58, pitch=-6, fov=70)
cam("becken", (-311, -313, 80), yaw=93, pitch=-8, fov=70)
cam("bach", (-344, -327, 56), yaw=72, pitch=16, fov=70)
cam("stufen", (-347, -321, 51), look=(-337.2, -308.7, 54), fov=60)          # the steps of the brook from the side
cam("einschlag", (-326, -277, 68), look=(-316, -270, 66), fov=65)           # where the fall hits the pool
cam("lippe", (-330, -285, 100), look=(-313, -265, 98), fov=55)
cam("auslauf", (-324, -293, 69), yaw=135, pitch=-25, fov=80)          # where the brook leaves the pool
