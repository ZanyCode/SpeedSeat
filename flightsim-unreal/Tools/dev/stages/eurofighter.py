"""The Eurofighter as the game puts it together (parts.json, cockpit_parts.json), on its wheels: outside, details and the pilot's view."""
import json
import os

import unreal

import build_level as B
import stage

stage.new("eurofighter", ground="grey")
D = "/Game/Flight/" + os.environ.get("SSF_EF_DIR", "Eurofighter") + "/SM_Eurofighter_"
src = os.path.join(B.TOOLS_OUT, "eurofighter")
Z = 2.30
parts = json.load(open(os.path.join(src, "parts.json")))
for n, p in parts.items():
    if n != "Flame":
        x, y, z = (v / 100 for v in p["ue_location_cm"])
        a = stage.put(D + n, (x, y, z + Z))
        if p.get("open_deg"):
            a.set_actor_rotation(unreal.Rotator(roll=p["open_deg"], pitch=0, yaw=0), False)
C = json.load(open(os.path.join(src, "cockpit_parts.json")))
stage.put(D + "Interior", (0, 0, Z))
stage.put(D + "HudGlass", (0, 0, Z))
for n in ("Stick", "Throttle"):
    x, y, z = (v / 100 for v in C[n.lower()])
    stage.put(D + n, (x, y, z + Z))
stage.cam("hero", (13.5, 9.0, 2.2), look=(0.9, 0, 2.3), fov=48)
stage.cam("side", (0.9, 17.5, 2.6), look=(0.9, 0, 2.6), fov=52)
stage.cam("rear", (-13.0, 7.5, 5.0), look=(-1.0, 0, 2.4), fov=48)
stage.cam("canopy", (8.8, 4.4, 5.2), look=(4.4, 0, 3.0), fov=36)
stage.cam("intake", (7.6, 2.8, 1.3), look=(3.2, 0, 1.8), fov=48)
stage.cam("gear", (2.8, 4.8, 1.3), look=(-0.4, 1.5, 1.0), fov=45)
stage.cam("nozzle", (-9.6, 2.4, 3.2), look=(-5.4, 0, 2.4), fov=42)
stage.cam("wing", (-5.5, 7.5, 5.5), look=(-1.0, 2.6, 2.0), fov=55)
stage.cam("evening", (13.5, -9.0, 2.2), look=(0.9, 0, 2.3), fov=48, hour=17.4)
