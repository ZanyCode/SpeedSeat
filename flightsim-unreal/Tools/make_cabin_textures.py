"""Tiling surfaces of the Cessna's cabin, generated: leather, carpet, plastic grain, headliner fabric. And the turning propeller.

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
save("Leather", h, 0.80 + 0.10 * (grain - 0.7) + 0.015 * noise(50, 8) - 0.10 * cre, 1.1)
# carpet: short loops
e, i = cells(150, 11)
tuft = np.sqrt(np.clip(e, 0, 1))
r = np.random.default_rng(12).random(150 * 150)[i]
save("Carpet", tuft * (0.7 + 0.6 * r) + 0.15 * noise(2, 13), 0.52 + 0.28 * tuft + 0.22 * (r - 0.5) + 0.02 * noise(40, 14), 2.0)
# plastic: fine leatherette moulding grain
e, i = cells(170, 21)
save("Plastic", np.clip(e / 0.4, 0, 1) * 0.6 + 0.1 * noise(1.2, 22), 0.82 + 0.02 * noise(60, 23) + 0.02 * noise(5, 24), 0.7)
# headliner: woven cloth, seen from 20 cm at most
p = 2 * np.pi / 8
weave = np.sin(X * p) * np.sign(np.sin(Y * p / 2)) + np.sin(Y * p) * np.sign(np.sin(X * p / 2))
save("Fabric", gaussian_filter(weave, 0.8, mode="wrap") * 0.35 + 0.12 * noise(1.5, 32), 0.82 + 0.035 * weave + 0.025 * noise(30, 33) + 0.03 * noise(1.5, 34), 0.9)
# propeller at speed: what a camera sees, two fans with soft edges, thin over the whole disc, red and white near the tips
r = np.hypot(X - N / 2 + 0.5, Y - N / 2 + 0.5) / (N / 2)
t = np.arctan2(X - N / 2 + 0.5, N / 2 - 0.5 - Y)
chord = np.interp(r, [0.0, 0.14, 0.34, 0.48, 0.76, 0.91, 0.96, 0.98], [0.10, 0.13, 0.20, 0.205, 0.19, 0.15, 0.09, 0.0])
d = np.abs((t + np.pi / 2) % np.pi - np.pi / 2)                      # angle to the nearer blade
half = 0.62
fan = np.clip((half + 0.30 - d) / 0.60, 0, 1)
fan = fan * fan * (3 - 2 * fan)
cover = np.clip(chord / np.maximum(r, 0.10) / (2 * half) * 1.15, 0, 0.62)
al = cover * (0.16 + 0.84 * fan) * np.clip((r - 0.10) / 0.03, 0, 1) * np.clip((0.972 - r) / 0.012, 0, 1)
col = np.zeros((N, N, 3), np.float32) + np.array([62, 63, 66])
w = np.clip(1 - np.abs(r - 0.83) / 0.034, 0, 1)[..., None] ** 0.5
col = col * (1 - w) + np.array([205, 202, 195]) * w
w = np.clip((r - 0.862) / 0.012, 0, 1)[..., None]
col = col * (1 - w) + np.array([190, 42, 36]) * w
Image.fromarray(np.concatenate([col, al[..., None] * 255], -1).astype(np.uint8), "RGBA").save(os.path.join(OUT, "T_Cessna_PropBlur.png"))
print("CABIN_DONE")
