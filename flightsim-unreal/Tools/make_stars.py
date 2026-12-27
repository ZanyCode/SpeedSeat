"""Night sky texture (equirectangular, 4096 x 2048) for the star sphere -> Tools/out/textures/T_Stars.png and T_MilkyWay.png

Stars are spread evenly over the sphere. Magnitudes follow the real distribution (about three times as many stars per
magnitude step), so there are many faint stars and few bright ones. Colours go from orange (3500 K) to blue-white
(10000 K), stronger for bright stars. Only the brightest are larger than one texel (graphics R11.2).
The Milky Way is a faint band with clouds and dark dust lanes; extra faint stars follow it.

Run: python Tools/make_stars.py
"""
import os

import numpy as np
from PIL import Image

W, H = 4096, 2048
N = 9000
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "textures")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(1172)


def blackbody(t):
    """Approximate linear RGB of a black body, brightest channel = 1."""
    x = t / 100.0
    r = 255.0 if x <= 66 else 329.7 * (x - 60) ** -0.1332
    g = 99.47 * np.log(x) - 161.12 if x <= 66 else 288.12 * (x - 60) ** -0.0755
    b = 255.0 if x >= 66 else (0.0 if x <= 19 else 138.52 * np.log(x - 10) - 305.04)
    c = (np.clip([r, g, b], 0, 255) / 255.0) ** 2.2
    return c / c.max()


mag = np.clip(6.5 + np.log10(rng.uniform(1e-6, 1.0, N)) / 0.5, -1.0, 6.5)
z = rng.uniform(-1.0, 1.0, N)                       # even on the sphere
lon = rng.uniform(0, 2 * np.pi, N)
# a third of the faint stars gathers around the galactic plane
POLE = np.array([np.sin(np.radians(62)), 0.0, np.cos(np.radians(62))])      # normal of the galactic plane
E1 = np.array([0.0, 1.0, 0.0])
E2 = np.cross(POLE, E1)
in_band = (mag > 4.0) & (rng.uniform(size=N) < 0.35)
a_, b_ = rng.uniform(0, 2 * np.pi, N), rng.normal(0, np.radians(9), N)
v = (np.cos(b_) * np.cos(a_))[:, None] * E1 + (np.cos(b_) * np.sin(a_))[:, None] * E2 + np.sin(b_)[:, None] * POLE
z = np.where(in_band, v[:, 2], z)
lon = np.where(in_band, np.arctan2(v[:, 1], v[:, 0]) % (2 * np.pi), lon)
lat = np.arcsin(np.clip(z, -1, 1))
px = (lon / (2 * np.pi) * W).astype(int) % W
py = np.clip(((0.5 - lat / np.pi) * H).astype(int), 0, H - 1)
temp = np.exp(rng.uniform(np.log(3500), np.log(10000), N))

# ---- Milky Way: band in galactic coordinates (no seam, no squeezing at the poles), computed small and enlarged
MW, MH = W // 2, H // 2
lo, la_ = np.meshgrid((np.arange(MW) + 0.5) / MW * 2 * np.pi, (0.5 - (np.arange(MH) + 0.5) / MH) * np.pi)
d = np.stack([np.cos(la_) * np.cos(lo), np.cos(la_) * np.sin(lo), np.sin(la_)], -1).astype(np.float32)
gb = np.arcsin(np.clip(d @ POLE, -1, 1))             # distance from the galactic plane
gl = np.arctan2(d @ E2, d @ E1)                      # along the band


def clouds(scale, octaves, seed):
    """Noise on the sphere: sum of plane waves in random directions with rising frequency."""
    r = np.random.default_rng(seed)
    out, amp = np.zeros((MH, MW), np.float32), 1.0
    for o in range(octaves):
        for _ in range(10):
            k = r.normal(size=3)
            k *= scale * 2 ** o / np.linalg.norm(k)
            out += amp * np.sin(d @ k.astype(np.float32) + r.uniform(0, 2 * np.pi))
        amp *= 0.62
    return out / out.std()


width = np.radians(8.5) * (1 + 0.25 * clouds(3, 2, 5))
band = np.exp(-(gb / np.maximum(width, 0.05)) ** 2) * (0.65 + 0.35 * np.cos(gl))      # brighter towards the centre
band *= np.clip(0.75 + 0.3 * clouds(9, 4, 6), 0.1, 1.6)
dust = np.exp(-((gb - np.radians(1.5) * clouds(4, 2, 7)) / np.radians(2.6)) ** 2) * np.clip(0.4 + 0.6 * clouds(12, 3, 8), 0, 1)
band = np.clip(band * (1 - 0.8 * dust), 0, None).astype(np.float32)
# own texture with the full 8 bit range (the material dims it): inside the star texture this faint gradient showed steps
band = band / band.max() + rng.uniform(-0.5, 0.5, band.shape) / 255.0
Image.fromarray((np.clip(band, 0, 1) * 255 + 0.5).astype(np.uint8), "L").save(os.path.join(OUT, "T_MilkyWay.png"))

img = np.zeros((H, W, 3), np.float32)
big = np.quantile(mag, 0.02)                        # the brightest 2 % get soft neighbours
for m, x, y, la, t in zip(mag, px, py, lat, temp):
    # the real factor 0.4 spans more than an 8 bit texture can show: 0.28 keeps the order and the faint stars
    bright = min(10 ** (-0.28 * (m - 1.0)), 1.0)
    tint = np.clip((4.5 - m) / 4.5, 0.15, 0.8)      # the eye sees colour only in bright stars
    bright *= 0.62                                   # a texel covers four times the sky of the former 8192 texture
    col = bright * ((1 - tint) + tint * blackbody(t))
    # rows near the poles are squeezed together on the sphere: make the star wider there so that it stays round
    half = int(round(min(1.0 / max(np.cos(la), 0.02), 50.0) / 2 - 0.5))
    xs = np.arange(x - half, x + half + 1) % W
    img[y, xs] = np.maximum(img[y, xs], col)
    if m <= big:
        for yy in (y - 1, y + 1):
            if 0 <= yy < H:
                img[yy, xs] = np.maximum(img[yy, xs], col * 0.22)
        for xx in ((x - half - 1) % W, (x + half + 1) % W):
            img[y, xx] = np.maximum(img[y, xx], col * 0.22)

srgb = np.clip(img, 0, 1) ** (1 / 2.2)
Image.fromarray((srgb * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(OUT, "T_Stars.png"))
print("stars", N, "brighter than magnitude 1:", int((mag < 1).sum()), "2:", int((mag < 2).sum()), "4:", int((mag < 4).sum()))
