"""Textures of the sky (build_level.py: cloud_material, low_cloud_material, cloud_shadow_material). All tile.
T_CloudNoise.png: 128 x 128 x 128 noise as a sheet of 16 x 8 slices: R large billows, G small ones, B and A smooth (bend
the clouds, so that their sides are no straight columns).
T_Cirrus.png: thin ice clouds high above.
T_CloudMap.png: PERIOD_M on the ground, used by the volumetric clouds, the clouds of Niedrig and the cloud shadows on the
ground, so all three agree.
R = height of the cloud top above the flat base (0 .. 1 = the whole layer), G = the same, soft (shadows, haze around a
cloud), B = how steep the heap is there (1 = flat, 0.3 = steep): height below the top times B = depth below the surface."""
import os

import numpy as np
from numba import njit, prange
from PIL import Image
from scipy.ndimage import gaussian_filter, grey_opening, map_coordinates, label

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
where = tile_noise(75)            # fields of clouds with clear sky between them
n = 0
while n < 400:
    x, y = rng.uniform(0, PERIOD_M, 2)
    w = where[int(y / PX) % N, int(x / PX) % N]
    if rng.random() > 1 / (1 + np.exp(-2.2 * (w - 0.35))):
        continue
    n += 1
    R = float(np.clip(rng.lognormal(np.log(300), 0.62), 120, 1250)) * (1.0 + 0.25 * np.clip(w, -1, 2))
    ang, stretch = rng.normal(0.35, 0.5), rng.uniform(1.0, 2.1)          # drawn out a little along the trade wind
    tall = rng.uniform(0.75, 1.35)
    for _ in range(int(rng.uniform(9, 16) + R / 45)):
        a, d = rng.uniform(0, 2 * np.pi), R * np.sqrt(rng.random()) * 0.85
        u, v = d * np.cos(a) * stretch, d * np.sin(a) / stretch ** 0.4
        core = 1 - d / R
        r = R * rng.uniform(0.18, 0.36) * (0.7 + 0.9 * core)
        dome(top, x + u * np.cos(ang) - v * np.sin(ang), y + u * np.sin(ang) + v * np.cos(ang), r, tall * (r * 0.75 + R * 0.75 * core ** 1.2))
lumps, _ = label(top > 0.10 * LAYER_M)
top[(np.bincount(lumps.ravel()) < 400)[lumps]] = 0                # no crumbs beside the clouds (400 pixels = 0.26 km2)
size = np.clip(1.0 + 0.42 * tile_noise(48), 0.45, 1.6)            # flat fields and high towers instead of a row of equal cones
top = gaussian_filter(top * size, 1.6, mode="wrap") / LAYER_M            # sides that lean, so that the billows also shape them
top = np.clip((top - 0.07) / 0.93, 0, 1) * np.clip((top - 0.07) / 0.05, 0, 1)      # no thin sheets: far away they became flat slices
top = np.where(top > 0.6, 0.6 + 0.4 * np.tanh((top - 0.6) / 0.55), top)       # rounded under the ceiling, not cut off flat
yy, xx = np.mgrid[-6:7, -6:7]
top = gaussian_filter(grey_opening(top, footprint=xx * xx + yy * yy <= 36, mode="wrap"), 1.2, mode="wrap")      # no peaks narrower than the billows: they broke into crumbs
lumps, k = label(top > 0.03)
top[(np.bincount(lumps.ravel(), top.ravel() > 0.20, k + 1) < 60)[lumps]] = 0            # nor what the billows would eat up to a wisp
soft = np.clip(gaussian_filter(np.clip(top / 0.10, 0, 1), 3.0, mode="wrap"), 0, 1)
h = gaussian_filter(top, 1.2, mode="wrap") * LAYER_M
steep = np.hypot(np.roll(h, -1, 1) - np.roll(h, 1, 1), np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * PX)
steep = gaussian_filter(1 / np.sqrt(1 + steep ** 2), 1.2, mode="wrap")
print(f"covered: {(top > 0.03).mean():.2f}, highest {top.max() * LAYER_M:.0f} m")
Image.fromarray((np.dstack([top, soft, steep]) * 255 + 0.5).astype(np.uint8)).save(OUT)


# ------------------------------------------------------------------ noise for the surface of the clouds
@njit(parallel=True, fastmath=True)
def worley(n, cells, pts):
    o = np.zeros((n, n, n), np.float32)
    s = cells / n
    for z in prange(n):
        for y in range(n):
            for x in range(n):
                px, py, pz = x * s, y * s, z * s
                cx, cy, cz = int(px), int(py), int(pz)
                b = 9.0
                for i in range(-1, 2):
                    for j in range(-1, 2):
                        for k in range(-1, 2):
                            p = pts[(cz + i) % cells, (cy + j) % cells, (cx + k) % cells]
                            b = min(b, (cx + k + p[0] - px) ** 2 + (cy + j + p[1] - py) ** 2 + (cz + i + p[2] - pz) ** 2)
                o[z, y, x] = 1 - min(b, 1.0)            # round like a puff, with a crease where two meet
    return o


D = 128
rng = np.random.default_rng(3)


def cells(c):
    return worley(D, c, rng.random((c, c, c, 3)))


def smooth(c):
    k = np.fft.fftfreq(D) * D
    r = np.sqrt(k[:, None, None] ** 2 + k[None, :, None] ** 2 + k[None, None, :] ** 2)
    f = np.fft.ifftn(np.fft.fftn(rng.standard_normal((D, D, D))) * np.exp(-(r / c) ** 2)).real
    return (f - f.mean()) / f.std()


def stretch(v):
    lo, hi = np.percentile(v, (0.5, 99.5))
    return np.clip((v - lo) / (hi - lo), 0, 1)


def curl(c):
    """a flow without sources: bends the cells without squeezing them"""
    a, b, d = smooth(c), smooth(c), smooth(c)
    w = np.stack([np.gradient(d, axis=1) - np.gradient(b, axis=0), np.gradient(a, axis=0) - np.gradient(d, axis=2), np.gradient(b, axis=2) - np.gradient(a, axis=1)])
    return w / w.std()


def warp(f, w, by):
    return map_coordinates(f, np.stack(np.meshgrid(*[np.arange(D, dtype=float)] * 3, indexing="ij")) + by * w[::-1], order=1, mode="grid-wrap")


noise = np.stack([stretch(warp(0.55 * cells(5) + 0.30 * cells(10) + 0.15 * cells(20), curl(4), 3.0)),
                  stretch(warp(0.62 * cells(8) + 0.27 * cells(16) + 0.11 * cells(32), curl(7), 2.2)),
                  stretch(smooth(3) + 0.5 * smooth(7)), stretch(smooth(3) + 0.5 * smooth(7))], -1)
sheet = np.vstack([np.hstack([noise[r * 16 + c] for c in range(16)]) for r in range(8)])
Image.fromarray((sheet * 255 + 0.5).astype(np.uint8)).save(OUT.replace("T_CloudMap", "T_CloudNoise"))

# ------------------------------------------------------------------ cirrus
rng = np.random.default_rng(5)
yy, xx = np.mgrid[0:N, 0:N].astype(float)


def streaks(sx, sy):
    f = gaussian_filter(rng.standard_normal((N, N)), (sy, sx), mode="wrap")
    return (f - f.mean()) / f.std()


def flow(f, L):
    """noise drawn out along a wind that turns from place to place, so that no two strands stay parallel"""
    o, w = np.zeros_like(f), 0.0
    for sgn in (1, -1):
        X, Y = xx.copy(), yy.copy()
        for k in range(L):
            a = map_coordinates(wind, [Y, X], order=1, mode="grid-wrap")
            X, Y = X + np.cos(a) * sgn, Y + np.sin(a) * sgn
            u = 0.5 + 0.5 * np.cos(np.pi * k / L)
            o, w = o + u * map_coordinates(f, [Y, X], order=1, mode="grid-wrap"), w + u
    o /= w
    return (o - o.mean()) / o.std()


wind = 0.30 * streaks(90, 90) + 0.16 * streaks(35, 35)
fibres = 0.8 * flow(streaks(5, 5), 70) + 0.55 * flow(streaks(2.2, 2.2), 45) + 0.25 * flow(streaks(1, 1), 22)
fibres /= fibres.std()
torn = sum(a * streaks(k, k) for a, k in ((1, 46), (0.7, 22), (0.5, 11), (0.36, 5.5), (0.26, 2.8)))
veil = 0.55 * flow(torn, 26) + 0.45 * flow(torn, 75)
ice = np.clip((veil / veil.std() * 0.75 + streaks(85, 85) * 0.9 - 0.55) / 2.6, 0, 1) ** 1.25
ice = gaussian_filter(ice * np.clip(1 + 0.16 * fibres, 0.2, 2), 0.6, mode="wrap")
# green: strands alone, laid over the red a second time and finer
Image.fromarray((np.dstack([np.clip(ice / np.percentile(ice, 99.85), 0, 1), np.clip(0.5 + 0.2 * fibres, 0, 1), ice * 0]) * 255 + 0.5).astype(np.uint8)).save(OUT.replace("T_CloudMap", "T_Cirrus"))
