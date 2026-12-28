"""Tiling surfaces of the Cessna's cabin, generated: leather, carpet, plastic grain, perforated vinyl of the headliner. And the turning propeller.

    python Tools/make_cabin_textures.py  ->  Tools/out/cessna/T_Cabin_<name>_D.png (brightness, around 0.8) and _N.png (normal, DirectX)
                                              T_Cessna_PropBlur.png (two blades blurred by the exposure; alpha = how much they cover)
"""
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "cessna")
N = 1024
Y, X = np.mgrid[0:N, 0:N].astype(np.float32)


def noise(s, seed, st=(1, 1)):
    a = gaussian_filter(np.random.default_rng(seed).standard_normal((N, N)).astype(np.float32), (s * st[0], s * st[1]), mode="wrap")
    return a / a.std()


def cells(n, seed, jitter=1.0):
    """distance to the border between the two nearest of n x n jittered points, tiling, 0 at the border"""
    r = np.random.default_rng(seed)
    g = (np.stack(np.meshgrid(np.arange(n), np.arange(n)), -1).reshape(-1, 2) + 0.5 + (r.random((n * n, 2)) - 0.5) * jitter) * N / n
    pts = np.concatenate([g + (i * N, j * N) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    wx, wy = X + noise(6, seed + 1) * N / n * 0.10, Y + noise(6, seed + 2) * N / n * 0.10
    d, i = cKDTree(pts).query(np.stack([wx.ravel(), wy.ravel()], -1), k=2, workers=-1)
    return ((d[:, 1] - d[:, 0]) / (N / n)).reshape(N, N).astype(np.float32), (i[:, 0] % (n * n)).reshape(N, N)


def save(name, h, d, k):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray((n * 127.5 + 127.5).astype(np.uint8)).save(os.path.join(OUT, f"T_Cabin_{name}_N.png"))
    Image.fromarray((np.clip(d, 0, 1) * 255).astype(np.uint8)).convert("RGB").save(os.path.join(OUT, f"T_Cabin_{name}_D.png"))


# leather: small irregular grain, soft creases, worn lighter spots
e, i = cells(110, 1)
grain = np.clip(e / 0.32, 0, 1) ** 0.6
cre = np.clip(1 - np.abs(noise(16, 5)) / 0.05, 0, 1) * np.clip(noise(40, 6), 0, 1.5) * 0.5
h = gaussian_filter(grain, 0.8, mode="wrap") - 0.8 * gaussian_filter(cre, 1.2, mode="wrap") + 0.25 * noise(30, 7)
save("Leather", h, 0.80 + 0.10 * (grain - 0.7) + 0.008 * noise(50, 8) - 0.10 * cre, 1.1)
# carpet: short loops
e, i = cells(150, 11)
tuft = np.sqrt(np.clip(e, 0, 1))
r = np.random.default_rng(12).random(150 * 150)[i]
save("Carpet", tuft * (0.7 + 0.6 * r) + 0.15 * noise(2, 13), 0.52 + 0.28 * tuft + 0.22 * (r - 0.5) + 0.02 * noise(40, 14), 2.0)
# plastic: fine leatherette moulding grain
e, i = cells(170, 21)
save("Plastic", np.clip(e / 0.4, 0, 1) * 0.6 + 0.1 * noise(1.2, 22), 0.82 + 0.004 * noise(60, 23) + 0.008 * noise(5, 24), 0.55)
# headliner: perforated vinyl, a hole every 5 mm in shifted rows, fine leather grain between them, even in colour
p = N / 32
row = np.floor(Y / p)
hole = np.hypot((X + (row % 2) * p / 2) % p - p / 2, Y % p - p / 2)
dent, rim = np.clip((4.2 - hole) / 1.5, 0, 1), np.exp(-((hole - 5.4) / 1.5) ** 2)
e, i = cells(140, 31)
grain = np.clip(e / 0.4, 0, 1)
save("Fabric", 0.35 * grain - 2.2 * gaussian_filter(dent, 0.8, mode="wrap") + 0.25 * rim, 0.84 * (1 - 0.55 * dent) + 0.02 * (grain - 0.7) + 0.012 * rim, 0.9)
# propeller at speed: two dark blades drawn out over 28 degrees of the exposure, white and red tips, a trace of the earlier turns over the disc
r = np.hypot(X - N / 2 + 0.5, Y - N / 2 + 0.5) / (N / 2)
t = np.arctan2(X - N / 2 + 0.5, N / 2 - 0.5 - Y)
chord = np.interp(r, [0.0, 0.14, 0.34, 0.48, 0.76, 0.91, 0.96, 0.98], [0.10, 0.13, 0.17, 0.175, 0.16, 0.13, 0.09, 0.0])
d = np.abs((t + np.pi / 2) % np.pi - np.pi / 2)                      # angle to the nearer blade
smear, w = 0.50, chord / np.maximum(r, 0.10)
seen = lambda q: np.clip((np.minimum(q + w / 2, smear / 2) - np.maximum(q - w / 2, -smear / 2)) / smear, 0, 1)      # noqa: E731
fan = sum(k * seen(d + o) for o, k in ((-0.10, 0.25), (0.0, 0.5), (0.10, 0.25)))
rim = np.clip((0.975 - r) / 0.03, 0, 1)
al = np.clip(0.86 * fan * (1 - 0.35 * np.clip((r - 0.78) / 0.05, 0, 1)) + 0.040 - 0.026 * np.clip((r - 0.78) / 0.05, 0, 1), 0, 0.72) * np.clip((r - 0.10) / 0.05, 0, 1) * rim * rim * (3 - 2 * rim)
col = np.zeros((N, N, 3), np.float32) + np.array([50, 51, 54])
for lo, hi, c in ((0.800, 0.870, (148, 146, 140)), (0.870, 1.1, (138, 26, 22))):
    w = (np.clip((r - lo) / 0.012, 0, 1) * np.clip((hi - r) / 0.012, 0, 1))[..., None]
    col = col * (1 - w) + np.array(c) * w
Image.fromarray(np.concatenate([col, al[..., None] * 255], -1).astype(np.uint8), "RGBA").save(os.path.join(OUT, "T_Cessna_PropBlur.png"))
# windows: fine polishing scratches, a few longer ones, dust specks
from PIL import ImageDraw  # noqa: E402
im = Image.new("L", (2 * N, 2 * N), 0)
dr = ImageDraw.Draw(im)
rg = np.random.default_rng(77)
for k in range(2600):
    x, y = rg.uniform(0, 2 * N, 2)
    ln, an, v = rg.exponential(55) + 12, rg.uniform(0, 2 * np.pi), int(rg.uniform(30, 120 if k % 40 else 255))
    bend = rg.normal(0, 0.25)
    pts = [(x, y)]
    for _ in range(5):
        x, y, an = x + np.cos(an) * ln / 5, y + np.sin(an) * ln / 5, an + bend / 5
        pts.append((x, y))
    dr.line(pts, fill=v, width=2 if k % 40 else 3)
for k in range(700):
    x, y, s = rg.uniform(0, 2 * N), rg.uniform(0, 2 * N), rg.uniform(1, 2.6)
    dr.ellipse([x - s, y - s, x + s, y + s], fill=int(rg.uniform(40, 170)))
w = np.asarray(im.resize((N, N), Image.BOX), np.float32) / 255 + np.clip(0.045 + 0.03 * noise(70, 78), 0, 0.2)
Image.fromarray((np.clip(w, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Cessna_GlassWear.png"))
print("CABIN_DONE")
