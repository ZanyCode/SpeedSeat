"""The model plane as UToyRig puts it together, ten times its size (the scene is too coarse for 30 cm)."""
import json
import os

import build_level as B
import stage

stage.new("modelplane", ground="grey")
K = 10
parts = json.load(open(os.path.join(B.TOOLS_OUT, "modelplane", "parts.json")))
for n, p in parts.items():
    if n != "Propeller":
        x, y, z = (v / 100 * K for v in p["ue_location_cm"])
        stage.put("/Game/Flight/ModelPlane/Kit/SM_Model_" + n, (x, y, z + 0.052 * K), scale=K)
stage.cam("near", (1.6, -1.5, 1.42), look=(0.3, 0, 0.62), fov=45)
stage.cam("front", (3.4, -2.7, 1.5), look=(0, 0, 0.5), fov=45)
stage.cam("low", (2.8, 3.0, 0.32), look=(0, 0, 0.6), fov=45)
stage.cam("tail", (-2.4, 1.3, 1.2), look=(-1.1, 0, 0.6), fov=50)
