"""Procedural vegetation textures (RGBA, alpha = leaf mask) for the Blender-built plants.

Output: Tools/out/veg/T_*.png
  T_PalmFrond      512 x 2048  one pinnate coconut frond along V (base at v=1, tip at v=0)
  T_LeafCluster    1024 x 1024 cluster of broad tropical leaves (canopy cards)
  T_LeafCluster2   1024 x 1024 smaller, denser leaves (variant)
  T_FernFrond      512 x 1024  fern frond
  T_BananaLeaf     512 x 2048  banana leaf with tears
  T_GrassBlades    1024 x 512  grass / cane blades
  T_Bark           1024 x 1024 tileable bark (opaque)
  T_PalmTrunk      512 x 1024  ringed palm trunk (opaque, tiles in V)
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "veg")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(11)


def jitter(c, amt=18):
    return tuple(int(np.clip(v + rng.integers(-amt, amt + 1), 0, 255)) for v in c)


def leaf_poly(cx, cy, length, width, angle, n=14, tip=1.0):
    """Points of a pointed ellipse leaf starting at (cx, cy) along angle."""
    pts_l, pts_r = [], []
    ca, sa = math.cos(angle), math.sin(angle)
    for i in range(n + 1):
        t = i / n
        w = width * math.sin(math.pi * t) ** 0.8 * (1 - 0.25 * t) * (1 if t < 0.98 else tip)
        x, y = t * length, w
        pts_l.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
        pts_r.append((cx + x * ca + y * sa, cy + x * sa - y * ca))
    return pts_l + pts_r[::-1]


def finish(img, name, blur=0.6):
    rgba = img.filter(ImageFilter.GaussianBlur(blur)) if blur else img
    # dilate colour under transparent pixels to avoid dark fringes in mips
    arr = np.asarray(rgba).astype(np.float32)
    a = arr[..., 3:4] / 255.0
    col = arr[..., :3]
    acc = col * a
    w = a.copy()
    for _ in range(6):
        acc = acc + np.roll(acc, 1, 0) + np.roll(acc, -1, 0) + np.roll(acc, 1, 1) + np.roll(acc, -1, 1)
        w = w + np.roll(w, 1, 0) + np.roll(w, -1, 0) + np.roll(w, 1, 1) + np.roll(w, -1, 1)
    fill = acc / np.maximum(w, 1e-4)
    col = np.where(a > 0.01, col, fill)
    out = np.concatenate([col, arr[..., 3:4]], -1).clip(0, 255).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(os.path.join(OUT, name))


def palm_frond():
    W, H = 512, 2048
    img = Image.new("RGBA", (W, H), (60, 90, 30, 0))
    d = ImageDraw.Draw(img)
    cx = W / 2
    # leaflets on both sides, angled towards the tip (tip at top)
    for i in range(70):
        t = i / 70
        y = H * (0.97 - 0.93 * t)
        L = W * 0.46 * (math.sin(math.pi * (0.15 + 0.85 * t)) ** 0.6) * (1.0 - 0.35 * t)
        for side in (-1, 1):
            ang = math.radians(-90 + side * (62 - 25 * t)) if side > 0 else math.radians(-90 - (62 - 25 * t))
            base = (cx + side * 4, y)
            c = jitter((95 + int(50 * t), 160 + int(30 * t), 50), 14)
            if rng.random() < 0.08:
                c = jitter((150, 130, 60), 15)  # dried leaflet
            d.polygon(leaf_poly(base[0], base[1], L, 7 + 5 * (1 - t), ang, 10), fill=c + (255,))
            d.line([base, (base[0] + L * math.cos(ang) * 0.95, base[1] + L * math.sin(ang) * 0.95)], fill=jitter((150, 160, 80), 10) + (255,), width=1)
    d.line([(cx, H), (cx, H * 0.03)], fill=(170, 160, 90, 255), width=9)
    finish(img, "T_PalmFrond.png")


def leaf_cluster(name, n_leaves, size_range, palette):
    W = H = 1024
    img = Image.new("RGBA", (W, H), (50, 80, 30, 0))
    d = ImageDraw.Draw(img)
    for _ in range(n_leaves):
        r = rng.uniform(0.05, 0.42) * W
        a = rng.uniform(0, 2 * math.pi)
        cx, cy = W / 2 + r * math.cos(a) * 0.9, H / 2 + r * math.sin(a) * 0.9
        ang = a + rng.uniform(-0.6, 0.6)
        L = rng.uniform(*size_range)
        base_col = palette[rng.integers(len(palette))]
        shade = rng.uniform(0.65, 1.15)
        c = tuple(int(np.clip(v * shade, 0, 255)) for v in jitter(base_col, 12))
        d.polygon(leaf_poly(cx, cy, L, L * rng.uniform(0.22, 0.34), ang, 16), fill=c + (255,))
        # midrib
        d.line([(cx, cy), (cx + L * 0.9 * math.cos(ang), cy + L * 0.9 * math.sin(ang))], fill=tuple(min(255, v + 35) for v in c) + (255,), width=2)
    finish(img, name)


def fern():
    W, H = 512, 1024
    img = Image.new("RGBA", (W, H), (50, 90, 30, 0))
    d = ImageDraw.Draw(img)
    cx = W / 2
    for i in range(46):
        t = i / 46
        y = H * (0.97 - 0.92 * t)
        L = W * 0.45 * math.sin(math.pi * (0.1 + 0.9 * t)) ** 0.7 * (1 - 0.5 * t)
        for side in (-1, 1):
            ang = math.radians(-90 + side * 70)
            for k in range(8):
                u = k / 8
                px = cx + side * L * u
                py = y - L * u * 0.25
                d.polygon(leaf_poly(px, py, L * 0.16, 6, math.radians(-90 + side * 40), 6), fill=jitter((60, 115, 40), 12) + (255,))
    d.line([(cx, H), (cx, H * 0.05)], fill=(80, 100, 40, 255), width=5)
    finish(img, "T_FernFrond.png")


def banana():
    W, H = 512, 2048
    img = Image.new("RGBA", (W, H), (70, 110, 40, 0))
    d = ImageDraw.Draw(img)
    pts = leaf_poly(W / 2, H * 0.99, H * 0.97, W * 0.42, -math.pi / 2, 40)
    d.polygon(pts, fill=(80, 140, 50, 255))
    # tears (transparent slits perpendicular to the midrib)
    for _ in range(26):
        y = rng.uniform(0.1, 0.9) * H
        side = rng.choice([-1, 1])
        x0 = W / 2 + side * 10
        x1 = W / 2 + side * W * 0.5
        d.line([(x0, y), (x1, y - side * 0 - 18)], fill=(0, 0, 0, 0), width=3)
    for i in range(60):
        y = H * i / 60
        d.line([(W / 2, y), (W * 0.05, y - 30)], fill=(95, 150, 60, 255) if i % 2 else (75, 130, 45, 255), width=1)
        d.line([(W / 2, y), (W * 0.95, y - 30)], fill=(95, 150, 60, 255) if i % 2 else (75, 130, 45, 255), width=1)
    d.line([(W / 2, H), (W / 2, H * 0.03)], fill=(180, 190, 120, 255), width=8)
    arr = np.asarray(img).copy()
    mask = np.asarray(Image.new("L", (W, H), 0))
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    arr[..., 3] = np.minimum(arr[..., 3], np.asarray(m))
    finish(Image.fromarray(arr, "RGBA"), "T_BananaLeaf.png")


def grass():
    W, H = 1024, 512
    img = Image.new("RGBA", (W, H), (90, 120, 50, 0))
    d = ImageDraw.Draw(img)
    for _ in range(220):
        x = rng.uniform(0, W)
        h = rng.uniform(0.4, 0.98) * H
        lean = rng.uniform(-0.35, 0.35) * h
        c = jitter((95, 135, 55), 25)
        if rng.random() < 0.2:
            c = jitter((160, 150, 85), 15)
        w = rng.uniform(3, 7)
        d.polygon([(x - w, H), (x + w, H), (x + lean, H - h)], fill=c + (255,))
    finish(img, "T_GrassBlades.png", 0.4)


def bark():
    W = H = 1024
    y, x = np.mgrid[0:H, 0:W] / W
    n = np.zeros((H, W))
    for k, amp in ((8, 1.0), (16, 0.5), (32, 0.25), (64, 0.12)):
        g = rng.uniform(0, 1, (k, k * 2))
        n += amp * np.asarray(Image.fromarray(g.astype(np.float32)).resize((W, H), Image.BICUBIC))
    fib = np.sin(x * 2 * np.pi * 40 + n * 6) * 0.5 + 0.5
    v = 0.25 + 0.35 * fib * (0.6 + 0.4 * n / n.max())
    col = np.stack([v * 0.95, v * 0.85, v * 0.7], -1)
    Image.fromarray((col.clip(0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Bark.png"))


def palm_trunk():
    W, H = 512, 1024
    y, x = np.mgrid[0:H, 0:W] / np.array([H, W])[:, None, None]
    rings = (np.sin(y * 2 * np.pi * 24) * 0.5 + 0.5) ** 3
    noise = rng.uniform(0, 1, (64, 32)).astype(np.float32)
    n = np.asarray(Image.fromarray(noise).resize((W, H), Image.BICUBIC))
    v = 0.42 + 0.15 * n - 0.18 * rings
    col = np.stack([v * 1.0, v * 0.92, v * 0.8], -1)
    Image.fromarray((col.clip(0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_PalmTrunk.png"))


if __name__ == "__main__":
    palm_frond()
    leaf_cluster("T_LeafCluster.png", 170, (70, 150), [(70, 150, 45), (95, 170, 55), (60, 135, 40), (120, 175, 60)])
    leaf_cluster("T_LeafCluster2.png", 440, (35, 80), [(65, 140, 45), (85, 160, 50), (55, 120, 38), (120, 170, 60), (150, 160, 70)])
    # flame tree: green crown with clusters of red blossoms (critic: it was all orange)
    leaf_cluster("T_LeafFlame.png", 380, (35, 75), [(60, 110, 35), (75, 125, 40), (55, 100, 32), (85, 135, 45), (70, 118, 38), (65, 120, 40),
                                                    (215, 50, 20), (235, 80, 25), (195, 35, 20)])
    leaf_cluster("T_LeafPink.png", 400, (30, 65), [(210, 50, 140), (190, 30, 120), (55, 100, 35), (230, 90, 170)])
    fern()
    banana()
    grass()
    bark()
    palm_trunk()
    print(OUT)
