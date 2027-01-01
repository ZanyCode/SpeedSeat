"""The models of Tools/tormenta in rows by group, each with a camera of its own; `lod_<name>`: its three distance steps side by side.

    python Tools/dev/ssf.py stage Tools/dev/stages/tormenta.py --out Saved/Overhaul/tormenta/r1 [--only lorry,bus] [--gfx 0]
"""
import json
import math
import os

import build_level as B
import import_tormenta as I
import stage
import unreal

stage.new("tormenta", ground="sand", size=1200.0)
info = json.load(open(os.path.join(B.TOOLS_OUT, "tormenta", "mesh", "tormenta.json")))
rows = {}
for n, i in info.items():
    rows.setdefault(i["kind"], []).append(n)
y = 0.0
for kind in sorted(rows):
    x, deep = 0.0, max(math.hypot(info[n]["box"][3] - info[n]["box"][0], info[n]["box"][4] - info[n]["box"][1]) for n in rows[kind])
    for n in rows[kind]:
        x0, y0, z0, x1, y1, z1 = info[n]["box"]
        r = .5 * math.sqrt((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2)
        path = f"{I.CAMP}/{I.CAMPAIGN[n]}" if n in I.CAMPAIGN else f"{I.DEST}/{n}"
        if not unreal.EditorAssetLibrary.does_asset_exist(path):
            unreal.log_warning(f"[stage] {n} is not imported")
            continue
        x += r + 1.5
        up = -z0 if z0 < -.3 else 0.0                                 # boats, and things with their origin in the middle
        mid = (x + (x0 + x1) / 2, y - (y0 + y1) / 2, up + z0 + (z1 - z0) * .45)
        stage.put(path, (x, y, up))
        d = r * 2.1 + .6
        stage.cam(n, (mid[0] + d * .78, mid[1] - d * .55, max(1.0, mid[2] + d * .28)), look=mid, fov=60)
        stage.cam(n + "_back", (mid[0] - d * .78, mid[1] + d * .55, max(1.0, mid[2] + d * .28)), look=mid, fov=60)
        stage.cam(n + "_dusk", (mid[0] + d * .78, mid[1] - d * .55, max(1.0, mid[2] + d * .28)), look=mid, fov=60, hour=19.3)
        for k in range(3):
            a = stage.put(path, (x + k * (2 * r + 1), y - 900, up))
            a.static_mesh_component.set_forced_lod_model(k + 1)
        stage.cam("lod_" + n, (x + 2 * r + 1 + d, y - 900 - d * 1.8, mid[2] + d * .5), look=(x + 2 * r + 1, y - 900, mid[2]), fov=60)
        x += 7 * r + 4
    y += deep + 12
