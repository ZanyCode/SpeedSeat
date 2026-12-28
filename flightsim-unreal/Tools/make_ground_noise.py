"""Noise and crack map of the grounds of village and airfield: python Tools/make_ground_noise.py
Out: Tools/out/kit/T_GroundNoise.png (1024): R, G, B = three independent fractal noises, spread evenly like T_CrownNoise so that thresholds keep their meaning.
Tools/out/kit/T_PavingCracks.png (2048, tile of 14 m): R = hair cracks with branches, G = cracks sealed with tar, B = spalls and pits. All of them tile."""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "kit")


def fractal(n, seed, beta=1.05, low=4.0):
    """tileable noise whose amplitude falls with frequency; nothing below `low` waves per tile, or the repetition shows"""
    r = np.random.default_rng(seed)
    f = np.hypot(np.fft.fftfreq(n)[:, None], np.fft.rfftfreq(n)[None, :]) * n
    amp = np.where(f > 0, np.maximum(f, 1e-6) ** -(beta + 0.45), 0) * (1 - np.exp(-(f / low) ** 4))
    a = np.fft.irfft2(amp * np.exp(2j * np.pi * r.random(f.shape)), s=(n, n))
    return (a - a.mean()) / a.std()


ref = np.sort(np.asarray(Image.open(os.path.join(HERE, "out", "textures", "T_CrownNoise.png")).convert("RGB"))[..., 0].ravel())
rgb = []
for s_ in (3, 11, 29):
    a_ = fractal(1024, s_)
    rank = np.empty(a_.size, np.int64)
    rank[np.argsort(a_.ravel())] = np.arange(a_.size)
    rgb.append(ref[(rank * (len(ref) - 1) // (a_.size - 1))].reshape(a_.shape))
Image.fromarray(np.stack(rgb, -1).astype(np.uint8)).save(os.path.join(OUT, "T_GroundNoise.png"))

N, SS = 2048, 2
S = N * SS
rnd = random.Random(8)


def line(d, pts, w):
    """polyline on the torus with a width that ends in nothing"""
    k = len(pts) - 1
    for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
        ww = max(1, int(round(w * (1.0 - 0.75 * i / k) * rnd.uniform(0.6, 1.35))))
        for ox in (-S, 0, S):
            for oy in (-S, 0, S):
                if -60 < min(a[0], b[0]) + ox < S + 60 and -60 < min(a[1], b[1]) + oy < S + 60 or -60 < max(a[0], b[0]) + ox < S + 60 and -60 < max(a[1], b[1]) + oy < S + 60:
                    d.line([a[0] + ox, a[1] + oy, b[0] + ox, b[1] + oy], fill=255, width=ww)


def crack(d, x, y, g, length, w, depth=0, out=None):
    """walks in short jerks round its main direction, throws off thinner branches at steep angles"""
    pts, h, t = [(x, y)], g, 0.0
    while t < length:
        st = rnd.uniform(8, 34)
        h = g + (h - g) * 0.72 + rnd.gauss(0, 0.42)
        x, y, t = x + math.cos(h) * st, y + math.sin(h) * st, t + st
        pts.append((x, y))
        if depth < 2 and rnd.random() < 0.035 * (1 if depth else 1.4):
            crack(d, x, y, g + rnd.choice((-1, 1)) * rnd.uniform(0.5, 1.25), length * rnd.uniform(0.15, 0.45), w * 0.62, depth + 1, out)
    line(d, pts, w)
    if out is not None and depth == 0:
        out.append(pts)
    return pts


hair, tar = Image.new("L", (S, S)), Image.new("L", (S, S))
dh, dt = ImageDraw.Draw(hair), ImageDraw.Draw(tar)
for _ in range(13):
    crack(dh, rnd.uniform(0, S), rnd.uniform(0, S), rnd.uniform(0, 6.283), rnd.uniform(700, 2600), rnd.uniform(3.0, 5.5))
for _ in range(4):                                          # a net of fine cracks where the ground gives way
    cx, cy = rnd.uniform(0, S), rnd.uniform(0, S)
    for _ in range(26):
        crack(dh, cx + rnd.gauss(0, 170), cy + rnd.gauss(0, 170), rnd.uniform(0, 6.283), rnd.uniform(90, 330), 2.4, 1)
for _ in range(3):
    p_ = crack(dh, rnd.uniform(0, S), rnd.uniform(0, S), rnd.uniform(0, 6.283), rnd.uniform(1200, 2600), 3.0, 1)
    line(dt, p_ + p_[::-1][1:2], 22)
    for a_, b_ in zip(p_[:-1], p_[1:]):                     # poured by hand: wide and narrow
        line(dt, [a_, b_], rnd.uniform(16, 34))
small = lambda im: np.asarray(im.resize((N, N), Image.BOX), np.float32) / 255      # noqa: E731
wob = fractal(N, 5, 0.6, 40)
T = ndimage.gaussian_filter(small(tar), 2.0, mode="wrap")
T = np.clip((T - 0.42 + 0.07 * wob) / 0.22, 0, 1)
pit = fractal(N, 77, 0.35, 90) + 0.7 * fractal(N, 78, 0.9, 6)
P = np.clip((pit - 2.35) / 0.5, 0, 1)
Image.fromarray((np.stack([np.clip(small(hair) * 1.35, 0, 1), T, P], -1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_PavingCracks.png"))
