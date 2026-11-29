import sys, os, numpy as np
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
LAYERS = ["coast_sand_01", "damp_beach_sand", "rocky_terrain_02", "sparse_grass", "brown_mud_leaves_01",
          "aerial_rocks_02", "rock_ground", "red_laterite_soil_stones", "coast_sand_04", "leafy_grass"]
S = int(sys.argv[3]) if len(sys.argv) > 3 else 1024
os.makedirs(dst, exist_ok=True)
alb, nor, means = [], [], []
for n in LAYERS:
    a = np.asarray(Image.open(f"{src}/{n}/diff.jpg").convert("RGB").resize((S, S), Image.LANCZOS)).astype(np.float32) / 255
    # normalise: mean -> 0.5 grey (keeps the photo's local hue/value detail; the shader tints)
    lin = a ** 2.2
    m = lin.reshape(-1, 3).mean(0)
    means.append(m)
    lin = lin / m * 0.18          # mean linear 0.18 = sRGB ~0.46
    lum = (lin * [0.3, 0.59, 0.11]).sum(-1, keepdims=True)
    lin = lum + (lin - lum) * 0.6   # damp the photo's own colour casts a bit
    a = np.clip(lin, 0, 1) ** (1 / 2.2)
    alb.append((a * 255 + 0.5).astype(np.uint8))
    nn = np.asarray(Image.open(f"{src}/{n}/nor_gl.jpg").convert("RGB").resize((S, S), Image.LANCZOS))
    nor.append(nn)
Image.fromarray(np.concatenate(alb, 0)).save(f"{dst}/terrain_albedo.png")
Image.fromarray(np.concatenate(nor, 0)).save(f"{dst}/terrain_normal.png")
for n, m in zip(LAYERS, means):
    print(n, "mean srgb", np.round(m ** (1 / 2.2), 3))
