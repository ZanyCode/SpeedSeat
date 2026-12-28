"""The sky over the sea and a beach: clouds, cloud shadows, haze, sunset, dusk."""
import stage

stage.new("sky", ground="sand", size=6000)
for i in range(6):
    stage.put("/Game/Flight/Vegetation/Plants/SM_Palm_A", (30 + i * 9, -20 + i * 7, 0), yaw=i * 50)
stage.put("/Game/Flight/Buildings/house_colonial", (45, -8, 0), yaw=200)
stage.cam("noon", (0, 0, 60), yaw=60, pitch=5, fov=75)
stage.cam("up", (0, 0, 60), yaw=150, pitch=30, fov=75)
stage.cam("high", (0, 0, 900), yaw=60, pitch=-12, fov=75)
stage.cam("above", (0, 0, 3200), yaw=60, pitch=-15, fov=75)
stage.cam("near", (-2600, -3900, 600), yaw=85, pitch=20, fov=45)
stage.cam("island", (-2600, -3900, 600), yaw=60, pitch=3, fov=75)
stage.cam("sunset", (-2600, -4300, 120), yaw=265, pitch=3, fov=70, hour=17.95)
stage.cam("evening", (0, 0, 60), yaw=265, pitch=3, fov=75, hour=17.6)
import os

import unreal

for _a in stage.EAS.get_all_level_actors():        # NOCLOUD=1, NOSHADOW=1: to find out which part causes something
    if isinstance(_a, unreal.VolumetricCloud):     # as AFlightDayNight sets it
        _a.volumetric_cloud_component.set_editor_property("view_sample_count_scale", 6.3)
    if os.environ.get("NOCLOUD") and isinstance(_a, unreal.VolumetricCloud):
        stage.EAS.destroy_actor(_a)
    elif os.environ.get("NOSHADOW") and _a.get_actor_label() == "Sun":
        _a.light_component.set_editor_property("light_function_material", None)
for _c in os.environ.get("CVARS", "").split(";"):          # e.g. CVARS=r.VolumetricRenderTarget.Mode=1
    if _c:
        stage.console(_c.replace("=", " "))
