"""Photo list with one proof picture per easter egg (content critic: 'one picture per egg from where it is found').

Reads Tools/out/eggs_placed.json (written by Content/Python/places.py during the level build) and the terrain, puts the
camera at a distance that fits the egg's size on a free bearing (not inside a hill), looks at the egg and writes
Tools/shots/<name>.txt. Night-only eggs are shot at 22:00.

    python Tools/egg_shots.py [list name, default eggs]
"""
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
m = json.load(open(os.path.join(OUT, "island_meta.json")))
N, sp = m["size"], m["spacing_m"]
half = (N - 1) * sp / 2
h = (np.fromfile(os.path.join(OUT, "island_height.r16"), "<u2").reshape(N, N).T.astype(float) - 32768) / 128 * m["z_scale"] / 100


def H(x, y):
    i, j = int(round((x + half) / sp)), int(round((y + half) / sp))
    return float(h[min(max(i, 0), N - 1), min(max(j, 0), N - 1)])


# distance (m) and height above the egg per egg; the default comes from the egg's find radius
CLOSE = {"f1": (14, 2.5), "hammock": (12, 3), "bottle": (10, 3), "lighthouse": (90, 45), "shark": (14, 4), "big_shelly": (16, 7),
         "duck": (40, 12), "catalina": (35, 18), "santa_maria": (40, 20), "electra": (40, 14), "ruin": (45, 20),
         "cane_logo": (5, 430), "letters": (260, 70), "ufo": (450, 110), "observatory": (60, 20), "sea_arch": (120, 25),
         "canyon_race": (90, 40), "kraken": (70, 25), "pirates": (120, 35), "throne": (25, 8), "waterfall": (110, 45)}


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "eggs"
    eggs = json.load(open(os.path.join(OUT, "eggs_placed.json")))
    L = [f"# one proof picture per easter egg ({len(eggs)}), made by Tools/egg_shots.py from Tools/out/eggs_placed.json"]
    for e in eggs:
        x, y, z = e["x"], e["y"], e["z"]
        if (e.get("anim") or "").startswith("circle:"):
            # photo runs freeze the egg animations at time 0 (AFlightEggs): a circling egg sits at base + (radius, 0)
            x += float(e["anim"].split(":")[1])
        d, up = CLOSE.get(e["id"], (max(20.0, min(e["r"] * 0.35, 120.0)), max(8.0, min(e["r"] * 0.12, 40.0))))
        if e["id"] == "cane_logo":                      # from above, the text runs along 22 deg
            L.append(f"egg_{e['id']}, {x:.0f}, {y:.0f}, {H(x, y) + up:.0f}, 22, -89.9, 70")
            continue
        best = None
        for k in range(16):
            a = math.radians(e["yaw"] + 200 + k * 22.5)  # start roughly in front of models that face +X
            cx, cy = x + math.cos(a) * d, y + math.sin(a) * d
            cz = max(z + up, H(cx, cy) + 3.0, 2.0)
            # free line of sight: the terrain between camera and egg stays below the line
            blocked = max(H(x + (cx - x) * t, y + (cy - y) * t) - (z + (cz - z) * t) for t in np.linspace(0.1, 0.9, 12))
            score = blocked + abs(cz - (z + up)) * 0.3
            if best is None or score < best[0]:
                best = (score, cx, cy, cz)
        _, cx, cy, cz = best
        yaw = math.degrees(math.atan2(y - cy, x - cx))
        pitch = -math.degrees(math.atan2(cz - (z + 1.0), math.hypot(x - cx, y - cy)))
        tag = "@22.0" if e.get("night") else ""
        L.append(f"egg_{e['id']}{tag}, {cx:.0f}, {cy:.0f}, {cz:.1f}, {yaw:.0f}, {pitch:.1f}, 60")
    L.append(L[-1].replace(L[-1].split(",")[0], "z_letztes"))
    path = os.path.join(HERE, "shots", f"{name}.txt")
    open(path, "w", newline="\n").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
