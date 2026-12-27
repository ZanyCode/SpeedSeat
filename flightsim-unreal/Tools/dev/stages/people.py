"""The people: all of them in a row, close by, at 5 and at 30 metres, noon and evening."""
import importlib

import unreal

import kit
import stage

importlib.reload(kit)
import import_people  # noqa: E402

importlib.reload(import_people)
stage.new("people", ground="dirt")
K = import_people.meshes()
ORDER = ["person_stand", "person_walk", "person_woman", "person_carry", "person_lean", "person_talk", "person_shopper", "person_porter", "person_sit", "person_sit_b", "person_child", "person_mech", "person_marshal", "person_sweep"]
names = [n for n in ORDER if n in K]
for i, n in enumerate(names):
    stage.put(K[n], (0, i * 1.3, 0), 180)
for i, n in enumerate(names):                                   # a group further away
    stage.put(K[n], (30 + (i % 3) * 1.2, i * 1.3, 0), 160 + i * 40)
L = len(names) * 1.3
for i in range(0, len(names), 3):
    y = min(i + 1, len(names) - 1) * 1.3
    stage.cam(f"near{i // 3}", (-2.5, y - .5, 1.5), look=(0, y, 1.0), fov=70)
for i, n in enumerate(names):
    top = K[n].get_bounding_box().max.z / 100
    if n == "person_child":
        top = 1.32
    stage.cam("face_" + n[7:], (-1.15, i * 1.3 - .35, top - .12), look=(0, i * 1.3, top - .22), fov=42)
stage.cam("row", (-5.5, L / 2 - 1, 1.7), look=(0, L / 2 - .6, 0.9), fov=95)
stage.cam("far", (0.8, L / 2, 1.7), look=(30, L / 2, 1.0), fov=40)
stage.cam("evening", (-5, -1.5, 1.7), look=(0, L / 3, 0.95), fov=65, hour=17.8)
stage.cam("evening_near", (-2.4, 2.0, 1.5), look=(0, 3.2, 1.05), fov=60, hour=17.6)
