"""Horizon in the mirrors of the Eurofighter: six pictures of the game (yaw 0, 60 ... 300 degrees, pitch -5, 70 degrees wide) become one
strip of 360 x 40 degrees, T_Ef_Pano.png. The pictures come from the game itself:

    python Tools/dev/ssf.py shots Tools/shots/eurofighter_pano.txt --out <dir>
    python Tools/make_eurofighter_pano.py <dir>
"""
import math
import os
import sys

import numpy as np
from PIL import Image

SRC = sys.argv[1]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "eurofighter", "T_Ef_Pano.png")
W, H, FOV, PITCH, TALL = 2048, 256, 70.0, -5.0, 40.0
az = (np.arange(W) + 0.5) / W * 2 * math.pi
el = np.radians(TALL * (0.5 - (np.arange(H) + 0.5) / H))
A, E = np.meshgrid(az, el)
d = np.stack([np.cos(E) * np.cos(A), np.cos(E) * np.sin(A), np.sin(E)], -1)
acc, wsum = np.zeros((H, W, 3)), np.zeros((H, W, 1))
for yaw in range(0, 360, 60):
    im = np.asarray(Image.open(os.path.join(SRC, f"p{yaw:03d}.png")).convert("RGB")).astype(float) / 255
    ih, iw = im.shape[:2]
    y, p = math.radians(yaw), math.radians(PITCH)
    f = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)])
    r = np.array([-math.sin(y), math.cos(y), 0.0])
    u = np.cross(f, r) * 1.0
    c = d @ f
    k = iw / 2 / math.tan(math.radians(FOV / 2))
    x_, y_ = iw / 2 + k * (d @ r) / np.maximum(c, 1e-3), ih / 2 - k * (d @ u) / np.maximum(c, 1e-3)
    off = np.abs((A - y + math.pi) % (2 * math.pi) - math.pi)
    w = np.clip((math.radians(FOV / 2) - off) / math.radians(FOV - 60), 0, 1)[..., None] * (c[..., None] > 0.1)
    acc += im[np.clip(np.abs(y_), 0, ih - 1).astype(int), np.clip(x_, 0, iw - 1).astype(int)] * w
    wsum += w
Image.fromarray((np.clip(acc / np.maximum(wsum, 1e-6), 0, 1) * 255 + 0.5).astype(np.uint8)).save(OUT)
print("PANO_DONE", OUT)
