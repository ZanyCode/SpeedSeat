"""Cloud map T_CloudMap.png (tiles, PERIOD_M on the ground), used by the volumetric clouds, the painted clouds of
Niedrig and the cloud shadows on the ground, so all three agree (build_level.py: cloud_material, low_cloud_material,
cloud_shadow_material).
R = height of the cloud top above the flat base (0 .. 1 = the whole layer), G = the same, soft (shadows, haze around a
cloud), B = fine billows (edges of the painted clouds)."""
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

N, PERIOD_M, LAYER_M = 1024, 26000.0, 1700.0
PX = PERIOD_M / N
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "textures", "T_CloudMap.png")
rng = np.random.default_rng(11)


def tile_noise(sigma):
    n = gaussian_filter(rng.standard_normal((N, N)), sigma, mode="wrap")
    return (n - n.mean()) / n.std()


def dome(field, x, y, r, h):
    """a round puff: half an ellipsoid of radius r and height h (metres), the higher surface wins"""
    k = int(np.ceil(r / PX)) + 1
    cx, cy = int(x / PX), int(y / PX)
    ix, iy = np.arange(cx - k, cx + k + 1), np.arange(cy - k, cy + k + 1)
    dx, dy = np.meshgrid(ix * PX - x, iy * PX - y)
    v = h * np.sqrt(np.clip(1 - (dx * dx + dy * dy) / (r * r), 0, 1))
    sel = np.ix_(iy % N, ix % N)
    field[sel] = np.maximum(field[sel], v)


top = np.zeros((N, N))
where = tile_noise(110)            # fields of clouds with clear sky between them
n = 0
while n < 330:
    x, y = rng.uniform(0, PERIOD_M, 2)
    w = where[int(y / PX) % N, int(x / PX) % N]
    if rng.random() > 1 / (1 + np.exp(-2.6 * (w - 0.1))):
        continue
    n += 1
    R = float(np.clip(rng.lognormal(np.log(330), 0.55), 130, 1150)) * (1.0 + 0.25 * np.clip(w, -1, 2))
    ang, stretch = rng.normal(0.35, 0.5), rng.uniform(1.0, 2.1)          # drawn out a little along the trade wind
    tall = rng.uniform(0.75, 1.35)
    for _ in range(int(rng.uniform(9, 16) + R / 45)):
        a, d = rng.uniform(0, 2 * np.pi), R * np.sqrt(rng.random()) * 0.85
        u, v = d * np.cos(a) * stretch, d * np.sin(a) / stretch ** 0.4
        core = 1 - d / R
        r = R * rng.uniform(0.18, 0.36) * (0.7 + 0.9 * core)
        dome(top, x + u * np.cos(ang) - v * np.sin(ang), y + u * np.sin(ang) + v * np.cos(ang), r, tall * (r * 0.75 + R * 0.75 * core ** 1.2))
top = np.clip(top / LAYER_M, 0, 1)
soft = np.clip(gaussian_filter(np.clip(top / 0.10, 0, 1), 3.0, mode="wrap"), 0, 1)
# billows: rounded cells in three sizes
bill = np.zeros((N, N))
for cells, amp in ((1500, 0.5), (6000, 0.3), (24000, 0.2)):
    f = np.zeros((N, N))
    s = PERIOD_M / np.sqrt(cells)
    for _ in range(cells):
        dome(f, *rng.uniform(0, PERIOD_M, 2), s * rng.uniform(0.6, 1.1), 1.0)
    bill += amp * f
bill = (bill - bill.min()) / (bill.max() - bill.min())
print(f"covered: {(top > 0.03).mean():.2f}, highest {top.max() * LAYER_M:.0f} m")
Image.fromarray((np.dstack([top, soft, bill]) * 255 + 0.5).astype(np.uint8)).save(OUT)
