"""T_GroundMacro.png: what open grassland looks like from 5 to 500 m, seamless, 2048 px = 64 m (3 cm per pixel).

  R, G  normal of the grass clumps and hollows (x = north, y = east, 0.5 = flat)
  B     height of the clumps: 0 = trodden ground between them, 1 = top of a tall tuft
  A     bare ground: 0 = closed grass, 1 = open soil with stones (patches of 2 to 12 m)

The landscape material (build_level.py) reads it at two or three sizes, so it also carries the pattern of the plain from the air.
Usage: python make_ground_detail.py
"""
import os

import numpy as np
from PIL import Image
from scipy import ndimage

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "textures")
R, SIZE = 2048, 64.0
PX = SIZE / R
rng = np.random.default_rng(12)
f = np.hypot(np.fft.fftfreq(R)[:, None], np.fft.fftfreq(R)[None, :]) * R        # waves per tile


def band(metres, width=0.45, seed=0):
    """seamless noise with features of about `metres`, mean 0, deviation 1"""
    k = SIZE / (2 * metres)
    w = np.exp(-((np.log(np.maximum(f, 1e-6) / k)) / width) ** 2)
    n = np.real(np.fft.ifft2(np.fft.fft2(np.random.default_rng(seed).normal(size=(R, R))) * w))
    return (n / n.std()).astype(np.float32)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


warp_i, warp_j = band(0.6, seed=1) * 0.05 / PX, band(0.6, seed=2) * 0.05 / PX
patch = 0.8 * band(6.0, 0.5, 3) + 0.45 * band(2.2, 0.4, 4) + 0.2 * band(0.7, 0.5, 5)
bare = ss(0.75, 1.25, patch)

h = np.zeros((R, R), np.float32)
clump = band(4.0, 0.5, 9)
n = 34000
pi, pj = rng.integers(0, R, n), rng.integers(0, R, n)
rad = np.exp(rng.normal(np.log(0.24), 0.42, n)).clip(0.09, 0.85)
keep = rng.random(n) < (1 - 0.96 * bare[pi, pj]) * (0.35 + 0.65 * ss(-1.0, 0.8, clump[pi, pj]))
for a, b, r in sorted(zip(pi[keep], pj[keep], rad[keep]), key=lambda t: t[2]):
    m = int(r * 1.5 / PX) + 2
    ii, jj = np.mgrid[-m:m + 1, -m:m + 1]
    th = np.arctan2(jj, ii)
    k1, k2, p1, p2 = rng.integers(3, 6), rng.integers(7, 13), rng.uniform(0, 6.3), rng.uniform(0, 6.3)
    d = np.hypot(ii, jj) * PX / (r * (1 + 0.22 * np.sin(k1 * th + p1) + 0.16 * np.sin(k2 * th + p2)))
    top = (0.35 + 0.65 * min(r / 0.6, 1)) * rng.uniform(0.75, 1.0)
    t = top * np.clip(1 - d ** 2, 0, 1) ** 0.7
    idx = np.ix_((a + ii[:, 0]) % R, (b + jj[0]) % R)
    h[idx] = np.maximum(h[idx], t)
h = ndimage.map_coordinates(h, [np.arange(R)[:, None] + warp_i, np.arange(R)[None, :] + warp_j], order=1, mode="wrap")
h = h * (0.88 + 0.12 * band(0.09, 0.6, 10).clip(-1.5, 1.5)) + 0.08 * band(0.22, 0.5, 11) * (1 - bare)
h = np.clip(h, 0, 1)
z = h * 0.34 + 0.10 * band(5.0, 0.5, 12) - 0.08 * bare + 0.012 * band(0.2, 0.5, 13) * bare                # metres
zi = (np.roll(z, -1, 0) - np.roll(z, 1, 0)) / (2 * PX)
zj = (np.roll(z, -1, 1) - np.roll(z, 1, 1)) / (2 * PX)
nz = 1 / np.sqrt(1 + zi ** 2 + zj ** 2)
im = np.stack([0.5 - 0.5 * zj * nz, 0.5 - 0.5 * zi * nz, h, bare], -1)        # rows = V = east, columns = U = north
im = (np.clip(im, 0, 1) * 255 + 0.5).astype(np.uint8)
os.makedirs(OUT, exist_ok=True)
Image.fromarray(im, "RGBA").save(os.path.join(OUT, "T_GroundMacro.png"))
print("clumps", int(keep.sum()), "mean height", round(float(h.mean()), 3), "bare", round(float(bare.mean()), 3), "normal deviation", im[..., :2].std(axis=(0, 1)).round(1))
