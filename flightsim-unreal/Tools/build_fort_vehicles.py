"""Vehicles of the military island: Tools/out/fort_vehicles/SM_*.fbx and the pictures of their wear.

    python Tools/make_fort_vehicle_textures.py
    blender -b -P Tools/build_fort_vehicles.py [-- --only launcher,lorry] [--nobake] [--render]
    python Tools/dev/ssf.py py Content/Python/import_fort_vehicles.py

Names, pivots and wheel positions: Tools/fort_vehicles.json (the contract with the other areas, y to the right there; here y is left).
Own designs, no real makers, names or national badges.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "fort_vehicle_desk"))
import bpy

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
import fort_vehicle_kit as K

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else None
SPEC = os.path.join(K.HERE, "fort_vehicles.json")


import vehicles
sizes = vehicles.build(ONLY, ARGS)
spec = json.load(open(SPEC, encoding="utf-8"))
text = open(SPEC, encoding="utf-8").read()
spec["size"].update(sizes)
head = text[:text.index('"size": {')]
rows = ",\n".join(f'  "{k}": {json.dumps(v)}' for k, v in sorted(spec["size"].items()))
open(SPEC, "w", encoding="utf-8", newline="\n").write(head + '"size": {\n' + rows + "\n }\n}\n")
print("DONE", len(sizes), "parts")
