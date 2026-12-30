"""Do the distance steps of the buildings and scanned things stand on the ground like the full model? Reads what Content/Python/dump_fort_buildings.py wrote.
Everywhere the full model touches the ground (z = 0, or its lowest point if that is higher; 3 cm) the step has to come down to it as well, within 3 cm or half
a pixel (1080 lines) where the step begins, and at most 30 cm (or two pixels) beside it. Lines without <<< are parts the step leaves out or a leg that is too short: look at them."""
import json
import os
import sys

import numpy as np
from scipy.spatial import cKDTree

IN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Overhaul", "fort_buildings", "lods")
info = json.load(open(os.path.join(IN, "info.json")))


def feet(n, k, top):
    """points about 8 cm apart on everything below top"""
    t = np.fromfile(os.path.join(IN, f"{n}_{k}.bin"), np.float32).reshape(-1, 3, 3).astype(float)
    t = t[t[:, :, 2].min(1) <= top]
    out = [t.reshape(-1, 3)]
    for a, b, c in t:
        m = int(min(60, max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b)) / 8)) + 1
        i, j = np.meshgrid(np.arange(m + 1), np.arange(m + 1))
        q = i + j <= m
        u, v = i[q][:, None] / m, j[q][:, None] / m
        out.append(a + u * (b - a) + v * (c - a))
    p = np.concatenate(out)
    return p[p[:, 2] <= top][:, :2]


bad = 0
for n, v in sorted(info.items()):
    if len(sys.argv) > 1 and not any(a in n for a in sys.argv[1:]):
        continue
    level = max(v["low"][0], 0.0)
    full = np.unique((feet(n, 0, level + 3) / 5).round(), axis=0) * 5
    for k in range(1, len(v["tris"])):
        px = 2 * v["radius"] / (v["screen"][k] * 1080)
        t = feet(n, k, level + max(3, px / 2))
        d = cKDTree(t).query(full)[0] if len(t) else np.full(len(full), 9999.0)
        far = d > max(30, 2 * px)
        hovers = v["low"][k] > level + max(3, px / 2)
        if far.any() or hovers:
            bad += hovers
            w = full[d.argmax()]
            print(f"{n:22s} step {k}: lowest {v['low'][k] - v['low'][0]:+7.1f} cm, 1 px = {px:4.1f} cm, {far.mean():4.0%} of the contact missing, up to {d.max():6.0f} cm away at ({w[0]:.0f}, {w[1]:.0f}){'  <<< hovers' if hovers else ''}")
print(len(info), "meshes,", bad, "steps hover as a whole")
raise SystemExit(bad > 0)
