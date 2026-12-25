"""Building surface textures (procedural, tileable, 1 texture = 2 m like the building UVs):
T_Plaster (albedo detail, grey ~0.8-1.0), T_PlasterN (normal), T_Corrugated (roof sheet normal, 25 ribs per 2 m),
T_CorrugatedAlb (rust streaks), T_Planks (wood boards albedo detail + normal).
Run: python Tools/make_building_textures.py   -> Tools/out/textures/
"""
import os

import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "textures")
os.makedirs(OUT, exist_ok=True)
S = 512
rng = np.random.default_rng(9)


def tile_noise(cells, oct_=4, seed=0):
    r = np.random.default_rng(seed)
    acc = np.zeros((S, S))
    amp = 1.0
    for o in range(oct_):
        c = cells * 2 ** o
        g = r.random((c, c))
        g = np.tile(g, (2, 2))
        img = np.array(Image.fromarray((g * 255).astype(np.uint8)).resize((S * 2, S * 2), Image.BICUBIC), float)[:S, :S] / 255.0
        acc += img * amp
        amp *= 0.5
    acc -= acc.min()
    return acc / acc.max()


def normal_from_height(hm, strength):
    gy, gx = np.gradient(hm)
    nx, ny, nz = -gx * strength, -gy * strength, np.ones_like(hm)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    return (np.dstack([nx / l, ny / l, nz / l]) * 0.5 + 0.5)


def save(arr, name):
    Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, name))


# plaster: soft blotches + fine grain + a few hairline stains
pl = 0.75 * tile_noise(4, 4, 1) + 0.25 * tile_noise(32, 2, 2)
alb = 0.82 + 0.18 * pl
streak = np.clip(tile_noise(3, 2, 3)[:, :1] * np.ones((1, S)), 0, 1)
alb *= 1.0 - 0.08 * (np.linspace(0, 1, S)[:, None] ** 3) * streak   # darker towards the bottom (splash)
save(np.dstack([alb] * 3), "T_Plaster.png")
save(normal_from_height(tile_noise(24, 3, 4), 2.5), "T_PlasterN.png")

# corrugated sheet: 25 ribs per tile along U, with rust streaks running down (V)
u = np.linspace(0, 1, S, endpoint=False)
ribs = 0.5 + 0.5 * np.sin(u * 25 * 2 * np.pi)
hm = np.tile(ribs[None, :], (S, 1))
save(normal_from_height(hm, 12.0), "T_Corrugated.png")
rust = tile_noise(6, 3, 5)
streaks = np.tile(tile_noise(40, 1, 6)[:1, :], (S, 1)) * np.linspace(0.3, 1.0, S)[:, None]
r_mask = np.clip((rust * 0.6 + streaks * 0.7) - 0.55, 0, 1) * 2.0
calb = np.dstack([0.95 - 0.25 * r_mask + 0.05 * r_mask, 0.95 - 0.45 * r_mask, 0.95 - 0.6 * r_mask])
save(calb, "T_CorrugatedAlb.png")

# planks: 8 boards per tile across V, grain along U
v = np.linspace(0, 1, S, endpoint=False)
board = (v * 8) % 1.0
gap = (board < 0.04).astype(float)
grain = tile_noise(64, 2, 7)
grain = np.array(Image.fromarray((grain * 255).astype(np.uint8)).resize((S, S // 8)).resize((S, S)), float) / 255.0
tone = np.repeat(rng.uniform(0.75, 1.0, 8), S // 8)[:, None]
palb = (0.75 + 0.25 * grain) * tone * (1 - 0.6 * gap[:, None])
save(np.dstack([palb] * 3), "T_Planks.png")
save(normal_from_height(1 - gap[:, None] * np.ones((1, S)) + 0.05 * grain, 6.0), "T_PlanksN.png")
print("BUILDING_TEXTURES_DONE")
