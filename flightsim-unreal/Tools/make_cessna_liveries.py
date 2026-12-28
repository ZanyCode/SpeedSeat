"""Two more paint schemes for the parked Cessnas, made from the livery of the player's aircraft: python Tools/make_cessna_liveries.py
Out: Tools/out/cessna/T_Cessna_Livery_{B,C}.png (2048). B: yellow with black stripes, C: white above, crimson below the stripe."""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

Image.MAX_IMAGE_PIXELS = None
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "cessna")
src = Image.open(os.path.join(OUT, "T_Cessna_Livery.png")).convert("RGB").resize((2048, 2048), Image.LANCZOS)
K = 2048 / 1400.0
BLUE, RED, BASE = (np.array(v, np.float32) for v in ((36, 53, 98), (190, 46, 44), (207, 207, 204)))


def scheme(name, reg, body, stripe, thin, lower=None, letters=(20, 20, 22)):
    im = src.copy()
    d = ImageDraw.Draw(im)
    boxes = [(758, 128, 938, 170), (428, 456, 606, 498)]
    for x0, y0, x1, y1 in boxes + [(342, 142, 450, 171), (932, 470, 1042, 499)]:      # old letters: painted over with the row of pixels above them
        q = tuple(int(v * K) for v in (x0, y0, x1, y1))
        row = im.crop((q[0], q[1] - 3, q[2], q[1] - 2)).resize((q[2] - q[0], q[3] - q[1]))
        a, b = np.asarray(im.crop(q)).astype(np.float32), np.asarray(row).astype(np.float32)
        dark = (a[..., 2:3] - a[..., 0:1] > 14) & (a[..., 0:1] < 185)
        dark = ndimage.binary_dilation(dark[..., 0], iterations=2)[..., None]
        red = ndimage.binary_dilation(a[..., 0] - a[..., 1] > 40, iterations=2)[..., None]
        im.paste(Image.fromarray(np.where(dark & ~red, b, a).astype(np.uint8)), q[:2])
    p = np.asarray(im).astype(np.float32)
    # shares of the two stripe colours in every pixel (edges are mixed), the rest is the ground with its dirt
    A = np.stack([BLUE - BASE, RED - BASE], 1)
    w = (p - BASE) @ np.linalg.pinv(A).T
    b, r = np.clip(w[..., 0], 0, 1), np.clip(w[..., 1], 0, 1)
    b[b < 0.3], r[r < 0.3] = 0, 0
    yy, xx = np.mgrid[0:2048, 0:2048] / K
    grey = (np.abs(p[..., 0] - p[..., 2]) < 26) & (p[..., 0] < 150)             # walkway, gaps, rivets stay
    b[grey], r[grey] = 0, 0
    ground = p / BASE * np.array(body, np.float32)
    if lower is not None:                                                     # below the broad stripe of the fuselage
        for y0, y1 in ((0, 326), (328, 654)):
            part = b[int(y0 * K):int(y1 * K)] > 0.5
            xs = np.nonzero(part.any(0))[0]
            edge = ndimage.median_filter(np.interp(np.arange(2048), xs, part.argmax(0)[xs]), 31)      # upper edge of the stripe, carried on to the nose
            for x in range(2048):
                e = int(y0 * K) + int(edge[x])
                ground[e:int(y1 * K), x] = p[e:int(y1 * K), x] / BASE * np.array(lower, np.float32)
                w_ = b[e:int(y1 * K), x]
                ground[e:int(y1 * K), x] = np.where(w_[:, None] > 0.02, np.array(lower, np.float32) * 0.98, ground[e:int(y1 * K), x])
                b[e:int(y1 * K), x] = 0
    o = ground * (1 - np.clip(b + r, 0, 1))[..., None] + b[..., None] * np.array(stripe, np.float32) + r[..., None] * np.array(thin, np.float32)
    im = Image.fromarray(np.clip(o, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype("arialbd.ttf", int(46 * K))
    for x0, y0, x1, y1 in boxes:
        d.text(((x0 + 3) * K, (y0 - 5) * K), reg, font=f, fill=letters)
    im.save(os.path.join(OUT, f"T_Cessna_Livery_{name}.png"))


scheme("B", "IV-ZAN", (222, 172, 46), (28, 28, 30), (235, 232, 222))
scheme("C", "IV-CAY", (212, 210, 203), (128, 26, 30), (150, 152, 156), lower=(128, 26, 30))
