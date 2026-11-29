"""Procedural textures: tileable water normal map and runway markings."""
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "textures")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)


def water_normal(size=1024, waves=48, name="T_WaterNormal.png"):
    """Sum of tileable directional waves (integer wave numbers keep it seamless)."""
    y, x = np.mgrid[0:size, 0:size] / size
    h = np.zeros((size, size))
    dhx = np.zeros_like(h)
    dhy = np.zeros_like(h)
    for _ in range(waves):
        kx, ky = rng.integers(-14, 15, 2)
        if kx == 0 and ky == 0:
            continue
        k = np.hypot(kx, ky)
        amp = 1.0 / k ** 1.3
        ph = rng.uniform(0, 2 * np.pi)
        arg = 2 * np.pi * (kx * x + ky * y) + ph
        h += amp * np.sin(arg)
        dhx += amp * 2 * np.pi * kx * np.cos(arg)
        dhy += amp * 2 * np.pi * ky * np.cos(arg)
    s = 0.16
    n = np.stack([-dhx * s, -dhy * s, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    img = ((n * 0.5 + 0.5) * 255).astype(np.uint8)
    Image.fromarray(img).save(os.path.join(OUT, name))


def runway(length_m=1100, width_m=30, px_per_m=4, name="T_RunwayMarkings.png", numbers=("06", "24")):
    """Markings on transparent black: R = paint mask. Runway along +U (texture x)."""
    W, H = length_m * px_per_m, width_m * px_per_m
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)
    m = px_per_m
    # edge lines
    d.rectangle([0, int(0.6 * m), W, int(1.5 * m)], fill=255)
    d.rectangle([0, H - int(1.5 * m), W, H - int(0.6 * m)], fill=255)
    # threshold bars at both ends
    for end in (0, 1):
        x0 = 6 * m if end == 0 else W - 6 * m - 30 * m
        for i in range(8):
            yy = int((2.5 + i * 3.2) * m)
            if 12 * m < yy < H - 12 * m:
                pass
            d.rectangle([x0, yy, x0 + 30 * m, yy + int(1.8 * m)], fill=255)
    # centre line dashes
    x = 70 * m
    while x < W - 70 * m:
        d.rectangle([x, H // 2 - int(0.45 * m), x + 30 * m, H // 2 + int(0.45 * m)], fill=255)
        x += 50 * m
    # aiming point blocks
    for end in (0, 1):
        xa = 150 * m if end == 0 else W - 150 * m - 45 * m
        for side in (-1, 1):
            yc = H // 2 + side * int(6.5 * m)
            d.rectangle([xa, yc - int(2 * m), xa + 45 * m, yc + int(2 * m)], fill=255)
    # numbers (rotated to read from the approach)
    try:
        font = ImageFont.truetype("arialbd.ttf", int(16 * m))
    except OSError:
        font = ImageFont.load_default()
    for i, num in enumerate(numbers):
        txt = Image.new("L", (int(26 * m), int(20 * m)), 0)
        ImageDraw.Draw(txt).text((int(1 * m), 0), num, fill=255, font=font)
        if i == 0:
            txt = txt.rotate(-90, expand=True)
            img.paste(txt, (int(42 * m), H // 2 - txt.size[1] // 2))
        else:
            txt = txt.rotate(90, expand=True)
            img.paste(txt, (W - int(42 * m) - txt.size[0], H // 2 - txt.size[1] // 2))
    img.save(os.path.join(OUT, name))


def noise_tex(size=512, name="T_MacroNoise.png"):
    acc = np.zeros((size, size))
    for octave, cells in enumerate((4, 8, 16, 32, 64)):
        g = rng.uniform(0, 1, (cells, cells))
        g = np.kron(g, np.ones((size // cells, size // cells)))
        # wrap-around blur for smoothness
        for _ in range(3):
            g = (g + np.roll(g, 1, 0) + np.roll(g, -1, 0) + np.roll(g, 1, 1) + np.roll(g, -1, 1)) / 5
        acc += g / (2 ** octave)
    acc = (acc - acc.min()) / (acc.max() - acc.min())
    Image.fromarray((acc * 255).astype(np.uint8)).save(os.path.join(OUT, name))


if __name__ == "__main__":
    water_normal()
    water_normal(512, 30, "T_WaterNormal2.png")
    runway()
    noise_tex()
    print(OUT)
