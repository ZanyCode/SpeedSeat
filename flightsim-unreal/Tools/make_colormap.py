"""Island colour map (satellite-style albedo) from the heightmap: T_IslandColor.png.

Pixel layout matches Unreal UVs used by M_Island: U = (worldX - x0) / extent (north),
V = (worldY - y0) / extent (east); image rows = V, columns = U.
Alpha = land mask (1 = above the beach, uses the jungle-floor detail texture).
"""
import json
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
meta = json.load(open(os.path.join(OUT, "island_meta.json")))
N = meta["size"]
Z = meta["z_scale"]
raw = np.fromfile(os.path.join(OUT, "island_height.r16"), dtype="<u2").reshape(N, N).astype(np.float32)
# file rows = Y, cols = X (see make_island.py)
h = (raw - 32768) / 128 * Z / 100.0
rng = np.random.default_rng(3)


def noise(cells, octaves=4):
    acc = np.zeros((N, N), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        c = cells * 2 ** o
        g = rng.uniform(0, 1, (c + 1, c + 1)).astype(np.float32)
        img = Image.fromarray(g).resize((N, N), Image.BICUBIC)
        acc += amp * np.asarray(img)
        tot += amp
        amp *= 0.5
    return acc / tot


gy, gx = np.gradient(h, 3.0)
slope = np.degrees(np.arctan(np.hypot(gx, gy)))
n1 = noise(12)
n2 = noise(40, 3)

col = np.zeros((N, N, 3), np.float32)
sand = np.array([0.80, 0.72, 0.55])
wet = np.array([0.62, 0.56, 0.42])
under = np.array([0.78, 0.74, 0.60])
deep = np.array([0.30, 0.34, 0.30])
grass = np.array([0.30, 0.40, 0.12])
jungle = np.array([0.08, 0.17, 0.05])
jungle2 = np.array([0.13, 0.22, 0.06])
rock = np.array([0.36, 0.33, 0.28])
dirt = np.array([0.45, 0.40, 0.28])


def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return a * (1 - t) + b * t


def ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# underwater: bright sand in the lagoon, darker seagrass patches, dark deep water floor
uw = mix(under, deep, ss(-2, -25, h) * 0.9 + (n2 > 0.62) * 0.35 * ss(-0.5, -3, h))
# beach
beach = mix(wet, sand, ss(-0.2, 0.8, h))
# vegetation: jungle with clearings
veg = mix(jungle, jungle2, n2)
veg = mix(veg, grass, ss(0.62, 0.75, n1) * (h < 80))
veg = mix(veg, rock, ss(28, 42, slope))
veg = mix(veg, dirt, ss(0.35, 0.0, n1) * ss(30, 22, slope) * 0.0)
# runway apron grass / dirt around the airfield
rx, ry = meta["runway"]["center"]
hd = np.radians(meta["runway"]["heading_deg"])
coords = np.linspace(-(N - 1) * 1.5, (N - 1) * 1.5, N)
Y, X = np.meshgrid(coords, coords, indexing="ij")  # rows = Y, cols = X
lx = (X - rx) * np.cos(hd) + (Y - ry) * np.sin(hd)
ly = -(X - rx) * np.sin(hd) + (Y - ry) * np.cos(hd)
air = ss(120, 40, np.maximum(np.abs(lx) - 600, 0) + np.maximum(np.abs(ly) - 60, 0))
veg = mix(veg, grass * 1.15, air)

col = np.where((h < 0)[..., None], uw, np.where((h < 2.2)[..., None], beach, mix(beach, veg, ss(2.2, 4.0, h))))
col *= (0.85 + 0.3 * n2)[..., None]
land = ss(2.2, 4.0, h)
rgb = Image.fromarray((np.clip(col, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8), "RGB").resize((2048, 2048), Image.LANCZOS)
a = Image.fromarray((land * 255).astype(np.uint8), "L").resize((2048, 2048), Image.LANCZOS)
rgb.putalpha(a)  # resize RGB and alpha separately (RGBA resize premultiplies)
rgb.save(os.path.join(OUT, "textures", "T_IslandColor.png"))
print("ok")

# Water depth for the water material: R = depth / 30 m (0 = shoreline, 1 = 30 m or deeper).
depth = np.clip(-h / 30.0, 0, 1)
Image.fromarray((np.sqrt(depth) * 255).astype(np.uint8), "L").resize((2048, 2048), Image.LANCZOS).save(os.path.join(OUT, "textures", "T_WaterDepth.png"))
print("depth ok")
