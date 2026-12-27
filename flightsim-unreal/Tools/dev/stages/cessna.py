"""The Cessna as the game puts it together (parts.json), standing on concrete grey: outside, cabin and details."""
import json
import os

import unreal

import build_level as B
import stage

stage.new("cessna", ground="grey")
D = "/Game/Flight/Cessna/"
cdir = os.path.join(B.TOOLS_OUT, "cessna")
Z = 1.20
parts = json.load(open(os.path.join(cdir, "parts.json")))
for n, p in parts.items():
    if n != "PropDisc":
        x, y, z = (v / 100 for v in p["ue_location_cm"])
        stage.put(D + "SM_Cessna_" + n, (x, y, z + Z))
for n in ("Interior", "InstrumentGlass", "Pilot"):
    a = stage.put(D + "SM_Cessna_" + n, (0, 0, Z))
    if n == "Pilot":
        a.set_actor_hidden_in_game(False)
L = json.load(open(os.path.join(cdir, "cockpit_layout.json")))
for s in (1, -1):
    stage.put(D + "SM_Cessna_Yoke", (L["panel_x"], s * 0.281, 0.072 + Z))
stage.cam("front", (7.6, -4.2, 2.3), look=(0.3, 0, 1.2), fov=45)
stage.cam("side", (-1.0, -10.5, 1.9), look=(-1.4, 0, 1.4), fov=48)
stage.cam("nose", (4.3, -1.9, 1.95), look=(1.5, 0, 1.3), fov=40)
stage.cam("tail", (-8.4, -3.6, 2.8), look=(-3.8, 0, 1.8), fov=42)
stage.cam("door", (1.2, -3.2, 1.95), look=(0.0, -0.4, 1.7), fov=42)
stage.cam("root", (2.4, -2.9, 2.75), look=(0.0, -0.5, 2.1), fov=45)
stage.cam("low", (3.0, -3.2, 0.45), look=(0.2, -0.3, 1.5), fov=50)
stage.cam("evening", (7.6, 4.2, 1.7), look=(0.3, 0, 1.3), fov=45, hour=17.4)
