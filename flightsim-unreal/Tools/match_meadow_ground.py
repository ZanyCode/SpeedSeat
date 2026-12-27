"""Gives the meadows of the colour map the mean colour of the computed grass (FieldGrass) and the swamp wet mud, so the edge of its reach cannot
be seen from the air: the plain ground was more than twice as bright and more yellow than the grass on it.

Usage: python match_meadow_ground.py   (after make_colormap.py and make_groundcover.py; then import_island_color.py or build_level.py)
Keeps the untouched map as T_IslandColor_base.png and always starts from it.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

TX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "textures")
TINT = np.array([0.28, 0.335, 0.17], dtype=np.float32)      # linear, times the colour of the map
if len(sys.argv) > 3:
    TINT = np.array([float(v) for v in sys.argv[1:4]], dtype=np.float32)
src, base = os.path.join(TX, "T_IslandColor.png"), os.path.join(TX, "T_IslandColor_base.png")
if not os.path.exists(base) or "--new" in sys.argv:
    Image.open(src).save(base)
im = np.asarray(Image.open(base).convert("RGBA"))
w = np.asarray(Image.open(os.path.join(TX, "T_GroundCover.png")).getchannel(0), dtype=np.float32) / 255.0
t = np.clip((w - 0.25) / 0.45, 0, 1)
w = t * t * (3 - 2 * t)
# the mown grass around the runway has no blades, but it borders on the meadow (same shape as in make_colormap.py)
rw = json.load(open(os.path.join(os.path.dirname(TX), "island_meta.json")))["runway"]
hd = np.radians(rw["heading_deg"])
n = w.shape[0]
c = (np.arange(im.shape[0], dtype=np.float32) + 0.5) / im.shape[0] * 10080 - 5040
Y, X = np.meshgrid(c, c, indexing="ij")
lx = (X - rw["center"][0]) * np.cos(hd) + (Y - rw["center"][1]) * np.sin(hd)
ly = -(X - rw["center"][0]) * np.sin(hd) + (Y - rw["center"][1]) * np.cos(hd)
air = np.clip((120 - np.maximum(np.abs(lx) - 600, 0) - np.maximum(np.abs(ly) - 60, 0)) / 80, 0, 1)
# ... and so do the clearings without any growth (parking, model airfield): bright boxes in the meadow otherwise
cover = np.asarray(Image.open(os.path.join(TX, "T_GroundCover.png"))).max(axis=2)
bare = (cover < 10) & (im[..., 1] > im[..., 0] * 1.05) & (np.maximum(np.abs(lx) - 650, 0) + np.maximum(np.abs(ly) - 15, 0) < 450) & (im[..., 3] > 250)
w = np.maximum(w, 0.9 * bare)
w = np.maximum(w, 0.85 * air * air * (3 - 2 * air) * (im[..., 3] > 250))[..., None]
c = im[..., :3].astype(np.float32) / 255.0
lin = np.where(c < 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
lin = lin * (1 - w + w * TINT)
# the mud of the swamp: wet and dark in patches of 6 to 60 m, it was as pale as the beach
mud = np.asarray(Image.open(os.path.join(TX, "T_GroundCover.png")).getchannel(3), dtype=np.float32) / 255.0
rng = np.random.default_rng(5)
wet = np.zeros_like(mud)
for metres, share in ((60, 0.4), (22, 0.35), (7, 0.25)):
    k = int(10080 / metres)
    f = np.asarray(Image.fromarray(rng.random((k, k), dtype=np.float32), "F").resize(mud.shape[::-1], Image.BICUBIC))
    wet += share * f
wet = np.clip((wet - 0.36) / 0.28, 0, 1)[..., None]
mud = np.clip(mud * 1.4, 0, 1)[..., None]
lin = lin * (1 - mud + mud * (np.array([0.74, 0.68, 0.58], np.float32) * (1 - wet) + np.array([0.36, 0.35, 0.29], np.float32) * wet))
c = np.where(lin < 0.0031308, lin * 12.92, 1.055 * np.maximum(lin, 1e-6) ** (1 / 2.4) - 0.055)
out = np.dstack([np.clip(c * 255 + 0.5, 0, 255).astype(np.uint8), im[..., 3]])
Image.fromarray(out, "RGBA").save(src)
print("meadow", TINT, "mean", lin[w[..., 0] > 0.9].mean(0))
