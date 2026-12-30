"""Packs the surfaces of the military island (fort_surfaces.py) into slices of 1024 px (normals 512): Tools/out/fort/surf/S??_<name>_C.png and _N.png.

    python Tools/dev/ssf.py py Content/Python/export_fort_surfaces.py      # pictures out of Content/Fab
    python Tools/make_fort_surfaces.py

  _C  colour without its own hue, brightest parts 1 (the paint of the face goes over it); A = how much of the paint is left there
  _N  RG normal, B roughness, A hollows (occlusion)
"""
import glob
import os

import numpy as np
from PIL import Image

from fort_surfaces import FAB, KIT, NAMES, OWN as DRAWN

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, KITP, OUT = os.path.join(HERE, "out", "fort", "fab"), os.path.join(HERE, "out", "kit"), os.path.join(HERE, "out", "fort", "surf")
N = 1024
lin = lambda a: np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)      # noqa: E731
srgb = lambda a: np.where(a <= 0.0031308, a * 12.92, 1.055 * np.clip(a, 0, 1) ** (1 / 2.4) - 0.055)      # noqa: E731
OWN = {"f_check": 0.5, "f_plank": 0.6, "f_tile": 0.25, "f_conc": 0.35, "f_floor": 0.35, "f_canvas": 0.35}      # how much of its own hue stays
CHIP = {"f_steel": (0.22, 0.50), "f_old": (0.05, 0.14)}                                        # where the hue differs from the paint, the ground shows


def read(p, mode="RGB"):
    return np.asarray(Image.open(p).convert(mode).resize((N, N), Image.LANCZOS), np.float32) / 255


def vinyl():
    """rubber skin under air: long soft creases, everywhere shiny, dull where it was rubbed"""
    g = np.random.default_rng(4)
    field = lambda lo, hi, sx=1.0, sy=1.0: (lambda q: (q - q.mean()) / q.std())(np.real(np.fft.ifft2(np.fft.fft2(g.standard_normal((N, N))) * np.exp(-((np.hypot(np.fft.fftfreq(N)[None, :] * N * sx, np.fft.fftfreq(N)[:, None] * N * sy) - (lo + hi) / 2) / (hi - lo)) ** 2))))      # noqa: E731
    h = -np.abs(field(2, 7, 0.45, 1.0)) * 0.0016 - np.abs(field(8, 22, 0.35, 1.0)) * 0.0005 + field(1, 3) * 0.002
    m = 1.6 / N
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * m), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * m)
    n = np.dstack([-dx, -dy, np.ones_like(h)])
    n = n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5
    dull = np.clip(field(2, 9) * 0.10 + 0.24, 0.10, 0.6)
    tone = np.clip(0.93 + field(3, 12) * 0.012, 0, 1)
    return np.dstack([tone, tone, tone, np.ones_like(h)]), np.dstack([n[..., 0], n[..., 1], dull, np.clip(1 + h * 22, 0.6, 1)])


def sheet_steel():
    """brushed steel: fine lines along u, scratches crosswise, wiped cloudy, some stains"""
    from PIL import ImageDraw, ImageFilter
    g = np.random.default_rng(9)
    line = np.repeat(g.standard_normal((N, 1)), N, 1) * 0.5 + np.asarray(Image.fromarray(g.standard_normal((N, 24)).astype(np.float32)).resize((N, N), Image.BICUBIC)) * 0.7
    im = Image.new("L", (N * 2, N * 2), 0)
    d = ImageDraw.Draw(im)
    for _ in range(260):
        x, y, a, le = *g.uniform(0, 2 * N, 2), g.normal(0.3, 0.9), g.exponential(150)
        d.line((x, y, x + le * np.cos(a), y + le * np.sin(a)), fill=int(g.uniform(60, 220)), width=int(g.integers(1, 3)))
    sc = np.asarray(im.resize((N, N), Image.LANCZOS), np.float32) / 255
    cl = np.asarray(Image.fromarray((g.random((9, 9)) * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC).filter(ImageFilter.GaussianBlur(30)), np.float32) / 255
    cl = (cl + cl[::-1] + cl[:, ::-1] + cl[::-1, ::-1]) / 4
    v = np.clip(0.80 + line * 0.035 + sc * 0.18 + (cl - 0.5) * 0.35, 0, 1)
    return np.dstack([v, v, v, np.ones_like(v)]), np.dstack([np.full_like(v, 0.5), np.clip(0.5 + line * 0.02 + sc * 0.08, 0, 1), np.clip(0.34 + (0.5 - cl) * 0.5 + sc * 0.2, 0.12, 0.8), np.ones_like(v)])


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, "*.png")):
        os.remove(f)
    for i, name in enumerate(NAMES):
        if name in FAB:
            c, n, orm = (read(os.path.join(SRC, name + s + ".png")) for s in ("_B", "_N", "_ORM"))
            c = lin(c)
            y = c @ np.array([0.2126, 0.7152, 0.0722], np.float32)
            top = np.percentile(y, 88)
            hue = c / np.maximum(y[..., None], 1e-4)
            mid = np.median(hue.reshape(-1, 3), 0)
            a = np.ones_like(y)
            if name in CHIP:
                d = np.abs(hue - mid).max(2)
                t = np.clip((d - CHIP[name][0]) / (CHIP[name][1] - CHIP[name][0]), 0, 1)
                a = 1 - t * t * (3 - 2 * t)
            keep = OWN.get(name, 0.12)
            rel = hue / mid if name not in OWN else hue
            g = np.clip(y / top, 0, 1)[..., None] * (1 + (rel - 1) * keep)
            g = g * a[..., None] + np.clip(c, 0, 1) * 0.5 * (1 - a[..., None])
            C = np.dstack([srgb(np.clip(g, 0, 1)), a])
            M = np.dstack([n[..., 0], n[..., 1], orm[..., 1], orm[..., 0]])
            print(f"{name}: top {top:.2f} hue {mid.round(2)} paint {a.mean():.2f} rough {orm[..., 1].mean():.2f}")
        elif name in DRAWN:
            C, M = vinyl() if name == "f_vinyl" else sheet_steel()
        else:
            k = KIT[KIT.index(name[2:])]
            C, M = (read(glob.glob(os.path.join(KITP, f"K??_{k}{s}.png"))[0], "RGBA") for s in ("_C", "_N"))
        for s, A in (("_C", C), ("_N", M)):
            im = Image.fromarray((np.clip(A, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")
            if s == "_N":                                               # half the size: 14 MB less in the package, hardly to be seen in lit rooms
                im = Image.merge("RGBA", [b.resize((N // 2, N // 2), Image.BOX) for b in im.split()])
            im.save(os.path.join(OUT, f"S{i:02d}_{name}{s}.png"))


if __name__ == "__main__":
    main()
