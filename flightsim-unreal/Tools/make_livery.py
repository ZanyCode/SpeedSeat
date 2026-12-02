"""Livery texture for the Cessna fuselage (side-projected UVs, see build_cessna.py)."""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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
    img[:, col:col + 1] *= 0.93
# light weathering: exhaust soot streak along the lower right cowling and a little grime low on the belly
soot = np.exp(-((zs + 0.42) / 0.07) ** 2) * np.clip((1.45 - xs) / 1.6, 0, 1) * np.clip((xs + 0.6) / 0.6, 0, 1)
grime = np.clip((-0.25 - zs) / 0.35, 0, 1) * 0.08
# the belly picks up green-yellow bounce light from the ground: tint it slightly blue so it reads white-grey
belly = np.clip((-0.15 - zs) / 0.35, 0, 1)
img = img * (1 - belly[..., None] * np.array([0.10, 0.07, -0.12]))
base = Image.fromarray((np.clip(img * (1 - 0.36 * soot[..., None] - 2.0 * grime[..., None]), 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))


def px(x, z):
    return int((x - X0) / (X1 - X0) * W), int((Z1 - z) / (Z1 - Z0) * H)


def side_image(mirror_text):
    """One fuselage side: door outline, handle, step, registration (graphics Cessna close-up: plain plastic)."""
    im = base.copy()
    d = ImageDraw.Draw(im)
    seam = (118, 120, 122)
    d.rounded_rectangle([px(-0.55, 0.98), px(0.55, -0.42)], radius=22, outline=seam, width=3)      # door
    d.rounded_rectangle([px(-1.75, 0.98), px(-0.65, -0.30)], radius=22, outline=seam, width=3)     # rear door / baggage
    d.rectangle([px(0.22, 0.22), px(0.38, 0.17)], fill=(150, 152, 156))                            # handle recess
    for x in np.arange(-5.0, 1.9, 0.115):                                                          # rivet rows
        for zz in (-0.40, 0.98):
            cx, cy = px(x, zz)
            d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=(176, 178, 181))
    txt = Image.new("RGBA", (900, 160), (0, 0, 0, 0))
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 130)
    ImageDraw.Draw(txt).text((10, 5), "N172SS", font=font, fill=(20, 32, 70, 255))
    if mirror_text:
        txt = txt.transpose(Image.FLIP_LEFT_RIGHT)
    x0, y0 = px(-3.9, 0.06)
    im.paste(txt, (x0, y0), txt)
    return im


left, right = side_image(True), side_image(False)
im = Image.new("RGB", (W * 2, H))
im.paste(left, (0, 0))
im.paste(right.transpose(Image.FLIP_LEFT_RIGHT), (W, 0))
os.makedirs(os.path.dirname(out), exist_ok=True)
im.save(out)
print(out)
