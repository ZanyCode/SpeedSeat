"""Livery texture for the Cessna fuselage (side-projected UVs, see build_cessna.py)."""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

W, H = 4096, 1024
X0, X1, Z0, Z1 = -5.8, 2.35, -0.65, 1.15

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "cessna", "T_Cessna_Livery.png")
xs = np.linspace(X0, X1, W)[None, :]
zs = np.linspace(Z1, Z0, H)[:, None]


def centre(x):
    # stripe centre line: level along the cabin, sweeping up towards the tail
    t = np.clip((-0.8 - x) / 4.6, 0, 1)
    return -0.02 + 0.36 * t ** 1.4


c = centre(xs)
img = np.ones((H, W, 3)) * np.array([0.93, 0.93, 0.92])
blue = np.array([0.04, 0.11, 0.33])
red = np.array([0.62, 0.07, 0.06])
band = np.abs(zs - c) < (0.075 - 0.02 * np.clip((-1 - xs) / 4.5, 0, 1))
pin = np.abs(zs - (c + 0.115)) < 0.016
nose_fade = xs < 2.05
img[band & nose_fade] = blue
img[pin & nose_fade & (xs < 1.7)] = red
# subtle panel lines every ~0.9 m
for px in np.arange(-5.2, 2.0, 0.92):
    col = int((px - X0) / (X1 - X0) * W)
    img[:, col:col + 2] *= 0.86
im = Image.fromarray((np.clip(img, 0, 1) ** (1 / 1.0) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
os.makedirs(os.path.dirname(out), exist_ok=True)
im.save(out)
print(out)
