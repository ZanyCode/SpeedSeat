"""The jeep as UJeepRig puts it together, on sand; the props of its course; dust and tyre print as cards."""
import math

import unreal

import stage

stage.new("jeep", ground="sand")
D = "/Game/Flight/Jeep/Car/SM_Jeep_"
Z = 0.68
for n in ("Body", "Glass", "Lamps", "Driver"):
    stage.put(D + n, (0, 0, Z))
for x in (1.22, -1.22):
    for y in (-0.78, 0.78):
        stage.put(D + "Wheel", (x, y, Z - 0.30), yaw=180 if y > 0 else 0)
    stage.put(D + "Axle", (x, 0, Z - 0.30))
    for y in (-0.5, 0.5):
        stage.put(D + "Spring", (x, y, Z - 0.30)).set_actor_scale3d(unreal.Vector(1, 1, 0.42))
stage.put(D + "Wheel", (-1.90, 0, Z + 0.22), yaw=-90)
a = stage.put(D + "Steering", (0.17, -0.32, Z + 0.50))
a.set_actor_rotation(unreal.Rotator(pitch=-24, yaw=0, roll=0), False)
for y in (-0.40, -0.24):
    stage.put(D + "Needle", (0.332, y, Z + 0.485))
stage.put("/Game/Flight/Jeep/Course/SM_Course_Gate", (-16, 0, 0))
stage.put("/Game/Flight/Jeep/Course/SM_Course_Arrow", (-9, 4, 0), yaw=180)
stage.put("/Game/Flight/Jeep/Course/SM_Course_Tyres_B", (-8, -4, 0))
stage.cam("front", (3.9, -2.7, 1.25), look=(0.1, 0.1, 0.75), fov=50)
stage.cam("side", (0.3, -5.6, 1.4), look=(0, 0, 0.85), fov=45)
stage.cam("back", (-4.1, 2.5, 1.9), look=(-0.2, 0, 0.8), fov=50)
stage.cam("detail", (1.7, -2.6, 1.45), look=(0.55, -0.4, 0.85), fov=45)
stage.cam("dash", (-0.20, -0.32, 1.52), look=(0.35, -0.24, 1.20), fov=75)
stage.cam("props", (4, 3, 2.0), look=(-14, 0, 2.5), fov=70)
stage.cam("evening", (3.9, 2.7, 1.25), look=(0.1, -0.1, 0.75), fov=50, hour=18.3)
