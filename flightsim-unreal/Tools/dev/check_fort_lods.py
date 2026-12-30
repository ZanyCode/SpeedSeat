"""Every distance step of the parked vehicles against the full model: lowest point, wheels, outline from three sides (raster of 1 cm).
Reads what Content/Python/dump_fort_vehicles.py wrote. A step may differ by 3 cm, or by less than one pixel (1080 lines) where it begins to show.
Aerials, wires and other parts thinner than 5 cm (or that pixel) are left out of the outline and named on their own; a lattice counts as a closed surface."""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

IN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Saved", "Overhaul", "fort_vehicles", "lods")
info = json.load(open(os.path.join(IN, "info.json")))
bad = 0


def load(n, k):
    return np.fromfile(os.path.join(IN, f"{n}_{k}.bin"), np.float32).reshape(-1, 3, 3)


def outline(t, ax, lo, size, c):
    im = Image.new("1", size)
    d = ImageDraw.Draw(im)
    for q in ((t[:, :, ax] - lo) / c + 4).round().astype(int):
        d.polygon([tuple(v) for v in q], fill=1, outline=1)
    return np.asarray(im)


for n, v in sorted(info.items()):
    if len(sys.argv) > 1 and not any(a in n for a in sys.argv[1:]):
        continue
    full = load(n, 0)
    P = full.reshape(-1, 3)
    lo, hi = P.min(0), P.max(0)
    c = max(1.0, (hi - lo).max() / 3000)
    print(n)
    for k in range(1, len(v["tris"])):
        t = load(n, k)
        z = t[:, :, 2].min() - lo[2]
        px = 2 * v["radius"] / (v["screen"][k] * 1080)                     # cm of one pixel where the step begins
        worst, lost = 0, 0
        for ax in ([0, 2], [1, 2], [0, 1]):
            size = tuple(int(s) + 9 for s in (hi - lo)[ax] / c)
            A, B = outline(full, ax, lo[ax], size, c), outline(t, ax, lo[ax], size, c)
            dA, dB = ndimage.distance_transform_edt(~A), ndimage.distance_transform_edt(~B)
            if "Antenna" in n:
                A, B = ndimage.binary_closing(A, iterations=int(35 / c)), ndimage.binary_closing(B, iterations=int(35 / c))
                dA, dB = ndimage.distance_transform_edt(~A), ndimage.distance_transform_edt(~B)
            r = max(5, min(px, 30)) / 2 / c                                # opening: only what is at least that thick
            thick = A & (ndimage.distance_transform_edt(~(ndimage.distance_transform_edt(A) > r)) <= r)
            worst = max(worst, float(dA[B].max()) * c, float(dB[thick].max()) * c if thick.any() else 0)
            lost = max(lost, float(dB[A].max()) * c)
        ok = abs(z) <= max(3, .5 * px) and worst <= max(3, px)
        bad += not ok
        print(f"   step {k}: {v['tris'][k]:6d} triangles from {v['screen'][k]:.3f}, 1 px = {px:5.1f} cm; lowest point {z:+6.1f} cm, outline {worst:5.1f} cm, thin parts lost up to {lost:6.1f} cm {'' if ok else '  <<<'}")
print(bad, "steps outside the limits")
raise SystemExit(bad > 0)
