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
        t_ = (i + 0.5) / k
        ww = max(1, int(round(w * min(1.0, 0.35 + 2.2 * math.sin(math.pi * t_)) * rnd.uniform(0.5, 1.4))))
        ink = int(255 * min(1.0, 0.12 + 2.6 * math.sin(math.pi * t_)) * rnd.uniform(0.75, 1.0))      # both ends fade away
        for ox in (-S, 0, S):
            for oy in (-S, 0, S):
                if -60 < min(a[0], b[0]) + ox < S + 60 and -60 < min(a[1], b[1]) + oy < S + 60 or -60 < max(a[0], b[0]) + ox < S + 60 and -60 < max(a[1], b[1]) + oy < S + 60:
                    d.line([a[0] + ox, a[1] + oy, b[0] + ox, b[1] + oy], fill=ink, width=ww)


def crack(d, x, y, g, length, w, depth=0, out=None):
    """walks in short jerks round its main direction, throws off thinner branches at steep angles"""
    pts, h, t = [(x, y)], g, 0.0
    while t < length:
        st = rnd.uniform(8, 34)
        h = g + (h - g) * 0.72 + rnd.gauss(0, 0.42)
        x, y, t = x + math.cos(h) * st, y + math.sin(h) * st, t + st
        pts.append((x, y))
        if depth < 2 and rnd.random() < 0.035 * (1.6 if depth else 2.6):
            crack(d, x, y, g + rnd.choice((-1, 1)) * rnd.uniform(0.5, 1.25), length * rnd.uniform(0.15, 0.45), w * 0.62, depth + 1, out)
    line(d, pts, w)
    if out is not None and depth == 0:
        out.append(pts)
    return pts


hair, tar = Image.new("L", (S, S)), Image.new("L", (S, S))
dh, dt = ImageDraw.Draw(hair), ImageDraw.Draw(tar)
# one network: every crack starts from an older one and runs until it meets another, as in real asphalt
Q_ = 8
G_ = S // Q_
taken = np.zeros((G_, G_), bool)


def grow(x, y, g, w, longest, free=60):
    pts, h, t = [(x, y)], g, 0.0
    while t < longest:
        st = rnd.uniform(9, 30)
        h = g + (h - g) * 0.80 + rnd.gauss(0, 0.36)
        g += rnd.gauss(0, 0.05)
        x, y, t = x + math.cos(h) * st, y + math.sin(h) * st, t + st
        pts.append((x, y))
        if t > free and taken[int(y / Q_) % G_, int(x / Q_) % G_]:
            break
    for a, b in zip(pts[:-1], pts[1:]):
        ww = max(1, int(round(w * rnd.uniform(0.55, 1.5))))
        ink = int(255 * rnd.uniform(0.72, 1.0))
        for ox in range(-2, 3):
            for oy in range(-2, 3):
                p, q = (a[0] + ox * S, a[1] + oy * S), (b[0] + ox * S, b[1] + oy * S)
                if -60 < p[0] < S + 60 and -60 < p[1] < S + 60:
                    dh.line([*p, *q], fill=ink, width=ww)
    for p in pts:
        taken[int(p[1] / Q_) % G_, int(p[0] / Q_) % G_] = True
    return [(p[0] % S, p[1] % S, math.atan2(q[1] - p[1], q[0] - p[0])) for p, q in zip(pts[:-1], pts[1:])]


net = grow(S * 0.3, S * 0.2, 0.25, 3.2, S * 1.6, 9e9)
for i_ in range(30):
    x_, y_, h_ = rnd.choice(net)
    net += grow(x_, y_, h_ + rnd.choice((-1, 1)) * rnd.uniform(0.9, 1.7), 3.0 if i_ < 8 else 2.0, S * 0.9)
for _ in range(3):                                          # a net of fine cracks where the ground gives way
    cx, cy, _h = rnd.choice(net)
    for _ in range(26):
        crack(dh, cx + rnd.gauss(0, 170), cy + rnd.gauss(0, 170), rnd.uniform(0, 6.283), rnd.uniform(90, 330), 1.6, 1)
for _ in range(3):
    p_ = crack(dh, rnd.uniform(0, S), rnd.uniform(0, S), rnd.uniform(0, 6.283), rnd.uniform(1200, 2600), 2.4, 0)
    line(dt, p_, 13)                                        # a hand's breadth of tar at most, thinner towards the ends
small = lambda im: np.asarray(im.resize((N, N), Image.BOX), np.float32) / 255      # noqa: E731
wob = fractal(N, 5, 0.6, 40)
T = ndimage.gaussian_filter(small(tar), 1.1, mode="wrap")
T = np.clip((T - 0.30 + 0.10 * wob) / 0.35, 0, 1)
pit = fractal(N, 77, 0.35, 90) + 0.7 * fractal(N, 78, 0.9, 6)
P = np.clip((pit - 2.35) / 0.5, 0, 1)
Image.fromarray((np.stack([np.clip(small(hair) * 1.35, 0, 1), T, P], -1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_PavingCracks.png"))
