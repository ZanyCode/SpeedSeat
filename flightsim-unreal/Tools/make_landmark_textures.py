"""Painted textures of the landmarks: Tools/out/textures/landmarks/T_Lm*.png (colour _D, normal _N in OpenGL direction, _R = occlusion,
roughness, metal like Poly Haven's arm). Own work, no sources.    python Tools/make_landmark_textures.py [name ...]"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as nd

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "textures", "landmarks")
os.makedirs(OUT, exist_ok=True)


def fbm(n, beta, seed, lo=0.0, hi=1e9):
    """tileable noise with a power spectrum, 0..1"""
    r = np.random.default_rng(seed)
    f = np.fft.fftfreq(n) * n
    k = np.hypot(*np.meshgrid(f, f))
    k[0, 0] = 1
    a = k ** (-beta / 2) * (k >= lo) * (k <= hi)
    a[0, 0] = 0
    v = np.fft.ifft2(np.fft.fft2(r.normal(size=(n, n))) * a).real
    v = (v - v.mean()) / v.std()
    return np.clip(v * 0.18 + 0.5, 0, 1)


def cells(n, count, seed):
    """tileable distance to the nearest point and to the border between two cells (pixels)"""
    from scipy.spatial import cKDTree
    r = np.random.default_rng(seed)
    p = r.uniform(0, n, (count, 2))
    q = np.concatenate([p + (i * n, j * n) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    d, idx = cKDTree(q).query(np.stack(np.meshgrid(np.arange(n), np.arange(n), indexing="ij"), -1).reshape(-1, 2), k=2)
    return d[:, 0].reshape(n, n), (d[:, 1] - d[:, 0]).reshape(n, n), (idx[:, 0] % count).reshape(n, n)


def normal(h, strength):
    """height (pixels) -> normal map, OpenGL (green up)"""
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 * strength
    v = np.stack([-gx, gy, np.ones_like(h)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    return (v * 127.5 + 127.5).round().astype(np.uint8)


def save(name, d, h, rough, strength=1.0, ao=None, metal=None):
    Image.fromarray((np.clip(d, 0, 1) * 255).round().astype(np.uint8)).save(os.path.join(OUT, f"T_Lm{name}_D.png"))
    Image.fromarray(normal(h, strength)).save(os.path.join(OUT, f"T_Lm{name}_N.png"))
    z = np.zeros_like(rough)
    r = np.stack([z + 1 if ao is None else ao, rough, z if metal is None else metal], -1)
    Image.fromarray((np.clip(r, 0, 1) * 255).round().astype(np.uint8)).save(os.path.join(OUT, f"T_Lm{name}_R.png"))
    print(name)


def mix(a, b, t):
    return np.asarray(a) * (1 - t[..., None]) + np.asarray(b) * t[..., None]


def ss(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def kraken(n=2048):
    """octopus skin, 5 m: chromatophore patches, warts of three sizes, pale spots, wet"""
    big, mid, fine = fbm(n, 3.2, 1), fbm(n, 2.6, 2, 6), fbm(n, 1.6, 3, 30)
    d1, e1, i1 = cells(n, 900, 4)
    d2, e2, i2 = cells(n, 9000, 5)
    rnd = np.random.default_rng(6).uniform(0, 1, 9000)
    c = mix((0.17, 0.040, 0.030), (0.30, 0.095, 0.050), ss(big, 0.35, 0.7))
    c = mix(c, (0.075, 0.020, 0.030), ss(mid, 0.56, 0.75) * 0.85)
    c = mix(c, (0.46, 0.25, 0.15), ss(d1, 15, 6) * ss(big + 0.4 * (mid - 0.5), 0.42, 0.62) * 0.75)       # pale spots
    c = mix(c, (0.36, 0.13, 0.08), (rnd[i2] > 0.72) * ss(d2, 9, 4) * 0.55)
    c = c * (0.80 + 0.35 * fine[..., None]) * (0.72 + 0.28 * ss(e2, 0, 5))[..., None]
    h = 3.0 * ss(e2, 0, 8) + 7.0 * ss(d1, 24, 0) + 9 * (mid - 0.5) + 2.0 * fine
    # colours above are linear
    c = np.where(c < 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055)
    save("Kraken", c, h, np.clip(0.30 + 0.25 * fine + 0.12 * (1 - ss(e2, 0, 5)), 0, 1), 0.55, ao=0.7 + 0.3 * ss(e2, 0, 6))


def cloth(n, seed, dark):
    r = np.random.default_rng(seed)
    f = np.clip(0.86 + 0.35 * (fbm(n, 2.4, seed) - 0.5) + 0.10 * (r.uniform(size=(n, n)) - 0.5), 0, 1)
    seams = np.abs(((np.arange(n) / n * 7) % 1) - 0.5) > 0.485
    return f * np.where(seams, 0.8, 1.0)[None, :] * dark


def jolly(n=1024):
    """skull over crossed bones, worn paint on black cloth"""
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    s = n / 1024
    e = lambda x, y, a, b, c: d.ellipse([(x - a) * s, (y - b) * s, (x + a) * s, (y + b) * s], fill=c)      # noqa: E731
    for sg in (1, -1):
        d.line([((512 - 250) * s, (720 - sg * 130) * s), ((512 + 250) * s, (720 + sg * 130) * s)], fill=255, width=int(46 * s))
        for ex in (1, -1):
            for o in (1, -1):
                e(512 + ex * 262 + ex * o * 10, 720 + ex * sg * 136 + o * 26, 32, 34, 255)
    e(512, 380, 170, 180, 255)
    d.rounded_rectangle([412 * s, 480 * s, 612 * s, 620 * s], 30 * s, fill=255)
    e(440, 400, 52, 58, 0), e(584, 400, 52, 58, 0)
    d.polygon([(512 * s, 455 * s), (486 * s, 512 * s), (538 * s, 512 * s)], fill=0)
    for k in range(5):
        d.line([((437 + k * 37) * s, 545 * s), ((437 + k * 37) * s, 622 * s)], fill=0, width=int(7 * s))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.5)), float) / 255 * ss(fbm(n, 1.9, 21), 0.28, 0.40)
    c = mix(np.stack([cloth(n, 20, 0.13)] * 3, -1), np.stack([cloth(n, 22, 0.80), cloth(n, 22, 0.77), cloth(n, 22, 0.68)], -1), a)
    Image.fromarray((c * 255).astype(np.uint8)).save(os.path.join(OUT, "T_LmJolly_D.png"))


def cross(n=1024):
    """bleached sail with the red cross of the caravels"""
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    for q in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        x, y = q
        p = [(0.05, 0.05), (0.09, 0.32), (-0.09, 0.32), (-0.05, 0.05)]
        d.polygon([((0.5 + a * y + b * x) * n, (0.5 + a * x + b * y) * n) for a, b in p], fill=255)
    d.rectangle([0.45 * n, 0.45 * n, 0.55 * n, 0.55 * n], fill=255)
    a = np.asarray(im, float) / 255 * ss(fbm(n, 1.9, 31), 0.25, 0.42)
    base = np.stack([cloth(n, 30, k) for k in (0.72, 0.67, 0.55)], -1) * (0.75 + 0.5 * fbm(n, 2.8, 33))[..., None]
    Image.fromarray((np.clip(mix(base, (0.42, 0.07, 0.05), a * 0.9), 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_LmCross_D.png"))


def srgb(c):
    return np.where(c < 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055)


def noise_rect(h, w, beta, seed, lo=0.0):
    n = max(h, w)
    return fbm(n, beta, seed, lo)[:h, :w]


def metal_skin(h, w, lines_x, lines_y, seed, px, paint=None, dark=None, chip=(0.30, 0.44), fat=1.0):
    """old bare aluminium: panels of slightly different brightness, lap joints, rivets, white corrosion, dark streaks.
    lines in pixels; px = pixels per metre; paint: (mask, colour, rough); dark = mask of glass and holes"""
    y, x = np.mgrid[0:h, 0:w]
    big, mid, fine = noise_rect(h, w, 3.0, seed), noise_rect(h, w, 2.0, seed + 1, 8), noise_rect(h, w, 1.2, seed + 2, 40)
    r = np.random.default_rng(seed)
    ix, iy = np.searchsorted(np.sort(lines_x), x[0]), np.searchsorted(np.sort(lines_y), y[:, 0])
    tone = r.uniform(0.82, 1.12, (len(lines_y) + 2, len(lines_x) + 2))[iy[:, None], ix[None, :]]
    c = np.stack([0.40 * tone, 0.40 * tone, 0.395 * tone], -1) * (0.82 + 0.36 * mid)[..., None]
    rough = 0.42 + 0.22 * mid + 0.1 * (1 - tone)
    metal = np.full((h, w), 0.85)
    ht = 1.2 * (big - 0.5) * 6
    dx = np.min([np.abs(x[0] - l) for l in lines_x], 0) if len(lines_x) else np.full(w, 99)
    dy = np.min([np.abs(y[:, 0] - l) for l in lines_y], 0) if len(lines_y) else np.full(h, 99)
    dx, dy = dx / fat, dy / fat          # wider joints for what is only seen from afar
    line = np.maximum(ss(dx, 1.9, 0.5)[None, :] * np.ones((h, 1)), ss(dy, 1.9, 0.5)[:, None] * np.ones((1, w)))
    ht -= 2.2 * line
    c *= (1 - 0.6 * line)[..., None]
    # rivets along the joints
    step = max(6, px * 0.05)
    riv = np.zeros((h, w))
    for l in lines_x:
        for o in (-5, 5):
            d = np.hypot(x - (l + o), (y % step) - step / 2)
            riv = np.maximum(riv, ss(d, 1.9, 0.8))
    for l in lines_y:
        for o in (-5, 5):
            d = np.hypot((x % step) - step / 2, y - (l + o))
            riv = np.maximum(riv, ss(d, 1.9, 0.8))
    ht += 1.4 * riv
    c *= (1 - 0.18 * riv)[..., None]
    # corrosion: pale bloom from the joints, dark dirt, rust from the steel bits
    near = np.maximum(ss(dx, 26, 0)[None, :], ss(dy, 26, 0)[:, None])
    cor = ss(big * 0.65 + mid * 0.5 + near * 0.12, 0.60, 0.74)
    c = mix(c, np.stack([0.24 + 0.16 * fine, 0.245 + 0.16 * fine, 0.225 + 0.14 * fine], -1), cor * 0.75)
    dirt = ss(noise_rect(h, w, 2.6, seed + 5) * 0.8 + mid * 0.3, 0.55, 0.78)
    c = mix(c, (0.085, 0.075, 0.05), dirt * 0.75)
    rust = ss(noise_rect(h, w, 2.2, seed + 7, 3) + 0.25 * near, 0.72, 0.86)
    c = mix(c, (0.20, 0.075, 0.025), rust * 0.8)
    rough = np.clip(rough + 0.35 * cor + 0.3 * dirt + 0.35 * rust, 0, 0.98)
    metal = metal * (1 - np.clip(cor + dirt + rust, 0, 1))
    ht += cor * 1.4 * fine
    if paint is not None:
        for k, col, ro in paint:
            k = k * ss(noise_rect(h, w, 1.8, seed + 9), *chip)
            c, rough, metal = mix(c, np.array(col) * (0.8 + 0.4 * mid)[..., None], k), rough * (1 - k) + ro * k, metal * (1 - k)
    if dark is not None:
        c, rough, metal = mix(c, (0.012, 0.016, 0.018), dark), rough * (1 - dark) + 0.12 * dark, metal * (1 - dark)
        ht = ht * (1 - dark) - 3 * dark
        rim = np.clip(ndimage_dilate(dark, 5) - dark, 0, 1)
        c, ht = c * (1 - 0.45 * rim)[..., None], ht + 1.5 * rim
    return srgb(np.clip(c, 0, 1)), ht, rough, metal


def ndimage_dilate(m, k):
    return nd.maximum_filter(m, size=2 * k + 1)


def text_mask(h, w, body, cx, cy, size, rot=0, flip=False):
    im = Image.new("L", (w, h), 0)
    f = ImageFont.truetype("arialbd.ttf", int(size))
    b = ImageDraw.Draw(im).textbbox((0, 0), body, font=f)
    t = Image.new("L", (b[2] - b[0] + 8, b[3] - b[1] + 8), 0)
    ImageDraw.Draw(t).text((4 - b[0], 4 - b[1]), body, font=f, fill=255)
    if flip:
        t = t.transpose(Image.FLIP_LEFT_RIGHT)
    t = t.rotate(rot, expand=True)
    im.paste(t, (int(cx - t.width / 2), int(cy - t.height / 2)))
    return np.asarray(im, float) / 255


def electra():
    """body: u = 12 m from tail to nose, v = once around (0 = left side, 0.25 = top, 0.5 = right side, 0.75 = belly), picture row 0 = v 1"""
    h, w = 1024, 2048
    px = w / 12.0
    U = lambda x: (x + 6.05) * px      # noqa: E731
    Y = lambda deg: h * (1 - deg / 360.0)      # noqa: E731
    im = Image.new("L", (w * 2, h * 2), 0)
    d = ImageDraw.Draw(im)
    rect = lambda x0, x1, a0, a1, r=10: d.rounded_rectangle([U(x0) * 2, min(Y(a0), Y(a1)) * 2, U(x1) * 2, max(Y(a0), Y(a1)) * 2], r * 2, fill=255)      # noqa: E731
    for k in range(5):
        x = -2.35 + 0.95 * k
        rect(x, x + 0.48, 10, 33)
        rect(x, x + 0.48, 147, 170)
    rect(3.05, 3.60, 14, 42, 6), rect(3.05, 3.60, 138, 166, 6)
    rect(3.70, 4.15, 24, 48, 5), rect(3.70, 4.15, 132, 156, 5)
    rect(3.95, 4.42, 53, 87, 5), rect(3.95, 4.42, 93, 127, 5)
    dark = np.asarray(im.resize((w, h), Image.LANCZOS), float) / 255
    lx = [U(x) for x in (-5.5, -4.7, -3.9, -3.1, -2.5, -1.55, -0.6, 0.35, 1.3, 2.25, 2.95, 3.65, 4.5, 5.0, 5.4)]
    ly = [Y(a) for a in (5, 40, 65, 90, 115, 140, 175, 215, 250, 290, 325)]
    nr = text_mask(h, w, "NR16020", U(-3.2), Y(22), 58, 0, True) + text_mask(h, w, "NR16020", U(-3.2), Y(158), 58, 180, True)
    stripe = np.zeros((h, w))
    for a in (2, 178):
        stripe[int(Y(a)) - 7:int(Y(a)) + 7, int(U(-5.4)):int(U(4.9))] = 1
    c, ht, ro, me = metal_skin(h, w, lx, ly, 50, px, [(np.clip(nr, 0, 1), (0.02, 0.02, 0.022), 0.6), (stripe, (0.30, 0.05, 0.03), 0.55)], dark)
    save("ElectraBody", c, ht, ro, 0.7, metal=me)
    # wings: u = 3.4 m of chord (front = right), v 0..0.5 left wing from root to tip, 0.5..1 right wing
    w, h = 820, 4096                                              # drawn with equal scale both ways, then squeezed
    lx = [w * k for k in (0.10, 0.30, 0.52, 0.74, 0.90)]
    ly = [h * (1 - q) for o in (0, 0.5) for q in (o + np.array([0.004, 0.06, 0.12, 0.155, 0.21, 0.27, 0.33, 0.39, 0.45]))]
    nr = text_mask(h, w, "NR16020", w * 0.52, h * (1 - 0.5 - 0.335), 285, 270, True)
    c, ht, ro, me = metal_skin(h, w, lx, ly, 70, w / 3.4, [(nr, (0.02, 0.02, 0.022), 0.6)])
    fit = lambda a: np.asarray(Image.fromarray(a.astype(np.float32)).resize((1024, 2048), Image.LANCZOS))      # noqa: E731
    save("ElectraWing", np.stack([fit(c[..., k]) for k in range(3)], -1), fit(ht), fit(ro), 0.7, metal=fit(me))
    n = 1024                                                      # tile of 2.4 m for nacelles, tail, other wrecks
    c, ht, ro, me = metal_skin(n, n, [n * 0.17, n * 0.5, n * 0.83], [n * 0.25, n * 0.75], 90, n / 2.4)
    save("AluTile", c, ht, ro, 0.7, metal=me)


def _star(d, cx, cy, r, turn=0.0, k=1):
    """American star of 1942 to 1943 (white star in a blue disc) into two masks"""
    d[0].ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=255)
    pts = [(cx + r * (1.0 if i % 2 == 0 else 0.382) * np.cos(np.radians(turn + 36 * i)), cy + r * (1.0 if i % 2 == 0 else 0.382) * np.sin(np.radians(turn + 36 * i))) for i in range(10)]
    d[1].polygon([(x * k, y * k) for x, y in pts], fill=255)


def catalina():
    """PbyBody: u = 19.6 m from tail to nose, v = once round the hull (0 = left side, 0.25 = top, 0.5 = right, 0.75 = keel), picture row 0 = v 1.
    PbyWing: u = 4.6 m of chord (front = right); v in metres / 40.6: left wing 0 .. 16, right wing 16 .. 32, fin 32 .. 36, tailplane 36 .. 40.6"""
    sea, belly, white = (0.075, 0.135, 0.205), (0.40, 0.42, 0.41), (0.62, 0.62, 0.58)
    h, w = 1024, 2048
    px = w / 19.6
    U = lambda x: (x + 9.85) * px      # noqa: E731
    Y = lambda deg: h * (1 - (deg % 360) / 360.0)      # noqa: E731
    im = [Image.new("L", (w * 2, h * 2), 0) for _ in range(3)]
    d = [ImageDraw.Draw(i) for i in im]
    for a in (28, 152):
        _star(d, U(-6.1), Y(a), 46, -90 if a < 90 else 90, 2)
    rect = lambda x0, x1, a0, a1, r=6: d[2].rounded_rectangle([U(x0) * 2, min(Y(a0), Y(a1)) * 2, U(x1) * 2, max(Y(a0), Y(a1)) * 2], r * 2, fill=255)      # noqa: E731
    for m in (1, -1):
        f = (lambda a: a) if m > 0 else (lambda a: 180 - a)
        for x0, x1, a0, a1 in ((5.55, 6.15, 56, 72), (5.55, 6.15, 75, 88), (4.75, 5.45, 40, 62), (4.0, 4.62, 40, 60), (8.75, 9.25, 30, 62), (8.75, 9.25, 66, 88)):
            rect(x0, x1, f(a0), f(a1))
        for x0 in (1.9, 0.6):
            rect(x0, x0 + 0.34, f(24), f(36), 9)
    disc, star, dark = (np.asarray(i.resize((w, h), Image.LANCZOS), float) / 255 for i in im)
    y, x = np.mgrid[0:h, 0:w]
    deg = (1 - y / h) * 360
    low = ss(np.where(deg > 180, 1.0, 0.0) + 0.0, 0.2, 0.8)
    num = text_mask(h, w, "P-7", U(-3.9), Y(24), 74, 0, True) + text_mask(h, w, "P-7", U(-3.9), Y(156), 74, 180, True)
    lx = [U(q) for q in (-9.2, -8.3, -7.3, -6.3, -5.3, -4.4, -3.0, -1.9, -0.65, 0.4, 1.4, 2.4, 3.4, 4.7, 5.5, 6.2, 7.2, 8.0, 8.7, 9.3)]
    ly = [Y(a) for a in (5, 38, 64, 90, 116, 142, 175, 205, 235, 270, 305, 335)]
    paint = [(1 - low, sea, 0.62), (low, belly, 0.6), (disc, (0.012, 0.022, 0.085), 0.6), (star, white, 0.6), (np.clip(num, 0, 1), white, 0.6)]
    c, ht, ro, me = metal_skin(h, w, lx, ly, 31, px, paint, dark, chip=(0.12, 0.24), fat=1.5)
    save("PbyBody", c, ht, ro, 0.8, metal=me * 0.6)
    w, h = 690, 6090                                              # 150 pixels to the metre, squeezed at the end
    k, V = 150.0, (lambda v: h - v * 150.0)      # noqa: E731
    im = [Image.new("L", (w, h), 0) for _ in range(2)]
    d = [ImageDraw.Draw(i) for i in im]
    for v in (11.0, 27.0):
        _star(d, w * 0.52, V(v), 172, 0)
    disc, star = (np.asarray(i, float) / 255 for i in im)
    y, x = np.mgrid[0:h, 0:w]
    v, u = (h - y) / k, x / k                                     # u: 0 = trailing edge of the picture, front on the right
    lx = [w * q for q in (0.27, 0.42, 0.60, 0.78, 0.92)]
    ly = [V(o + q) for o in (0, 16) for q in (0.05, 1.6, 3.0, 4.6, 6.2, 7.8, 9.0, 10.4, 12.0, 13.6, 15.0, 15.95)] + [V(q) for q in (33.2, 34.4, 35.6, 37.4, 38.8, 40.0)]
    rud = np.clip((v > 32) * (v < 36) * 1.0, 0, 1)
    c, ht, ro, me = metal_skin(h, w, lx, ly, 57, k, [(np.ones((h, w)), sea, 0.62), (disc, (0.012, 0.022, 0.085), 0.6), (star, white, 0.6)], chip=(0.12, 0.24), fat=2.4)
    rear = np.where(v < 32, np.where((v % 16) > 8.6, 1.15, 0.0), np.where(v < 36, 1.25, 1.02)) + 0.02          # cloth over ribs behind the hinge line: ailerons, rudder, elevator
    cloth = ss(rear - u, 0.0, 0.03)
    rib = np.abs((v % 0.36) - 0.18)
    ht = ht * (1 - cloth) + cloth * (2.4 * ss(rib, 0.06, 0.0) - 1.6 * np.sin(np.pi * np.clip(rib / 0.18, 0, 1)) * 0.6)
    hinge = ss(np.abs(u - rear), 0.030, 0.012) * (rear > 0.1)
    fade = noise_rect(h, w, 2.4, 77, 3)
    c = c * (1 - cloth)[..., None] + (cloth * (0.86 + 0.30 * fade + 0.16 * ss(rib, 0.05, 0.0)))[..., None] * srgb(np.array([0.13, 0.19, 0.25]))
    c = c * (1 - 0.75 * hinge)[..., None]
    ro, me = ro * (1 - cloth) + 0.8 * cloth, me * (1 - cloth) * 0.6
    for v0 in (3.75, 19.75):                                      # soot behind the engines
        soot = np.exp(-((v - v0) / 0.42) ** 2) * ss(u, 4.2, 1.0) * (0.5 + 0.7 * fade)
        c = mix(c, (0.045, 0.045, 0.045), np.clip(soot, 0, 1) * 0.8)
    salt = ss(noise_rect(h, w, 2.0, 88, 4), 0.58, 0.78) * ss(fbm(1024, 1.4, 89, 12)[0][np.arange(h) * 1024 // h][:, None], 0.45, 0.62)
    c = mix(c, (0.62, 0.66, 0.68), salt * 0.45)          # salt and chalked paint, drawn out along the chord
    ht = ht - 4 * hinge
    fit = lambda a: np.asarray(Image.fromarray(np.asarray(a, np.float32)).resize((1024, 2048), Image.LANCZOS))      # noqa: E731
    save("PbyWing", np.stack([fit(c[..., i]) for i in range(3)], -1), fit(ht), fit(ro), 0.8, metal=fit(me))
    n = 1024                                                      # painted sheet, tile of 2.4 m
    c, ht, ro, me = metal_skin(n, n, [n * 0.17, n * 0.5, n * 0.83], [n * 0.25, n * 0.75], 91, n / 2.4, [(np.ones((n, n)), sea, 0.62)], chip=(0.12, 0.24), fat=1.5)
    save("PbyTile", c, ht, ro, 0.7, metal=me * 0.6)


def vinyl(n=1024):
    """skin of the big duck, tile of 3 m: fine creases, scuffs, dull patches, runs of dirt"""
    big, mid, fine = fbm(n, 3.0, 61), fbm(n, 2.2, 62, 6), fbm(n, 1.2, 63, 40)
    y, x = np.mgrid[0:n, 0:n] / n
    cr = np.zeros((n, n))
    for a, f, s in ((0.4, 9, 64), (1.9, 7, 65), (2.7, 11, 66)):    # soft folds in three directions, only here and there
        ph = f * (np.round(np.cos(a) * 2) * x + np.round(np.sin(a) * 2) * y) * 2 * np.pi + 8.0 * (fbm(n, 3.8, 70 + int(s)) - 0.5) + 7.0 * (fbm(n, 3.8, 80 + int(s), 2) - 0.5)
        cr += np.exp(-(np.sin(ph / 2) / 0.42) ** 2) * ss(fbm(n, 3.6, s, 2), 0.50, 0.85)
    soft = lambda a: np.real(np.fft.ifft2(np.fft.fft2(a) * np.exp(-(np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n)) / 45.0) ** 2)))      # noqa: E731
    scuff = ss(fbm(n, 1.5, 67, 14) * 0.7 + 0.3 * mid, 0.60, 0.72)
    dirt = ss(big * 0.6 + mid * 0.4, 0.50, 0.75)
    c = np.stack([1.0 - 0.10 * scuff - 0.22 * dirt, 1.0 - 0.10 * scuff - 0.25 * dirt, 1.0 - 0.28 * dirt + 0.0 * mid], -1) * (0.92 + 0.12 * mid)[..., None]
    save("Vinyl", srgb(np.clip(c * 0.86, 0, 1)), 6.0 * soft(cr) + 0.4 * fine, np.clip(0.30 + 0.30 * scuff + 0.28 * dirt + 0.08 * cr, 0, 1), 0.8, ao=1 - 0.0 * mid)


def letters(w=2048, h=256):
    """fronts of the nine letters on the volcano as one picture: painted steel sheets with seams, faded unevenly, rust that runs down from the seams"""
    r = np.random.default_rng(4)
    y, x = np.mgrid[0:h, 0:w]
    big, mid, fine = noise_rect(h, w, 3.0, 11, 3), noise_rect(h, w, 2.0, 12, 20), noise_rect(h, w, 1.0, 13, 100)
    ph, pw = h / 5.0, w / 45.0
    row = (y / ph).astype(int)
    col = (x / pw).astype(int)
    tone = r.choice((0.86, 0.94, 1.0, 1.04, 1.08, 1.12), (8, 64))[row, col] * r.uniform(0.95, 1.05, (8, 64))[row, col]
    warm = r.uniform(0, 1, (8, 64))[row, col]
    c = np.stack([0.66 * tone, (0.645 - 0.015 * warm) * tone, (0.61 - 0.05 * warm) * tone], -1) * (0.92 + 0.16 * mid)[..., None]
    fy, fx = y % ph, x % pw
    seam = np.maximum(ss(np.minimum(fy, ph - fy), 1.6, 0.4), ss(np.minimum(fx, pw - fx), 1.6, 0.4))
    run = np.zeros((h, w))
    for _ in range(420):          # streaks: from the seams and from the top edge
        k = r.integers(0, 5)
        x0, y0 = r.uniform(0, w), k * ph + r.uniform(-1, 2)
        ln, wd, a = r.uniform(14, 120) * r.uniform(0.4, 1), r.uniform(0.9, 4.2), r.uniform(0.35, 1.0)
        i0, i1, j0, j1 = int(max(y0, 0)), int(min(y0 + ln, h)), int(max(x0 - 9, 0)), int(min(x0 + 9, w))
        t = (y[i0:i1, j0:j1] - y0) / ln
        run[i0:i1, j0:j1] = np.maximum(run[i0:i1, j0:j1], a * np.clip(1 - t, 0, 1) ** 0.8 * np.exp(-((x[i0:i1, j0:j1] - x0 - 1.2 * np.sin(t * 5 + x0)) / (wd * (1 + 0.6 * t))) ** 2))
    dirt = ss(big + 0.35 * (y / h) - 0.12, 0.52, 0.80)
    c = mix(c, (0.20, 0.19, 0.15), dirt * 0.22)
    c = mix(c, (0.27, 0.095, 0.030), np.clip(run * (0.55 + 0.7 * mid), 0, 0.75))
    spot = ss(mid * 0.75 + fine * 0.10 + seam * 0.06 + 0.12 * (y / h), 0.68, 0.76)
    c = mix(c, (0.17, 0.062, 0.022), spot * 0.9)
    c = mix(c, (0.06, 0.05, 0.045), seam * 0.55)
    save("Letters", srgb(np.clip(c, 0, 1)), -2.0 * seam + 0.8 * fine - 1.2 * spot, np.clip(0.55 + 0.25 * mid + 0.3 * spot, 0, 1), 0.8, ao=1 - 0.5 * seam)


def cane():
    """the word planted in the field: T_LmCane_R.png (mask, 250 x 62.5 m, along and across the word) and Tools/landmark_cane_rows.json (the plants, in rows)"""
    here = os.path.dirname(os.path.abspath(__file__))
    s, k = 0.25, 4
    im = Image.new("L", (1000 * k, 250 * k), 0)                          # drawn upright, 219 x 26 m, then turned: the word is read from the other side
    d, f = ImageDraw.Draw(im), ImageFont.truetype("arialbd.ttf", 146 * k)
    box = [d.textbbox((0, 0), ch, font=f) for ch in "SPEEDSEAT"]
    gap = (876 * k - sum(b[2] - b[0] for b in box)) / 8
    x = 62 * k
    for ch, b in zip("SPEEDSEAT", box):
        d.text((x - b[0], 125 * k - (b[1] + b[3]) / 2), ch, font=f, fill=255)
        x += b[2] - b[0] + gap
    m = np.asarray(im.rotate(180).resize((1000, 250), Image.LANCZOS), float) / 255 > 0.5
    im = np.zeros((256, 1024, 3))
    im[..., 0] = np.asarray(Image.fromarray(nd.gaussian_filter(m.astype(np.float32), 0.8)).resize((1024, 256), Image.BILINEAR))
    Image.fromarray((im * 255).round().astype(np.uint8)).save(os.path.join(OUT, "T_LmCane_R.png"))
    rows = []
    for v in np.arange(-30.0, 30.1, 1.5):
        for u in np.arange(-124.0, 124.1, 0.95):
            if m[min(int((v + 31.25) / s), m.shape[0] - 1), int((u + 125) / s)]:
                rows.append((round(float(u), 2), round(float(v), 2)))
    json.dump(rows, open(os.path.join(here, "landmark_cane_rows.json"), "w"))
    print("cane", len(rows), "plants")


def small():
    """1k copies of what is not seen from near (all occlusion/roughness maps, rigging, inside of the ships ...): half of the megabytes"""
    os.makedirs(os.path.join(OUT, "small"), exist_ok=True)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for f in _small_list():
        im = Image.open(os.path.join(root, "Downloads", "polyhaven", f)).convert("RGB")
        im.resize((1024, 1024), Image.LANCZOS).save(os.path.join(OUT, "small", os.path.basename(f).replace("_2k", "_1k")), quality=92)


def _small_list():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    J = json.load(open(os.path.join(root, "Tools", "landmark_materials.json"), encoding="utf-8"))
    return sorted({s[c + "_from"] for s in J["sets"].values() for c in "DNR" if c + "_from" in s})


def atlas():
    """several surfaces of one mesh in one texture (fewer draw calls); tint, saturation and roughness of the slot are baked in"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    J = json.load(open(os.path.join(root, "Tools", "landmark_materials.json"), encoding="utf-8"))
    for name, a in J["atlases"].items():
        n = a.get("size", 2048)
        im = {"D": np.zeros((n, n, 3)), "N": np.zeros((n, n, 3)) + (128, 128, 255), "R": np.zeros((n, n, 3)) + (255, 200, 0)}
        for slot, (x, y, w, h) in a["tiles"].items():
            s = J["slots"][slot]
            t = J["sets"].get(s.get("set"), {})
            rd = lambda c: np.asarray(Image.open(os.path.join(root, t[c])).convert("RGB").resize((w, h), Image.LANCZOS), float)      # noqa: E731,B023
            c = np.ones((h, w, 3))
            if "D" in t:
                c = rd("D") / 255
                c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
            c = c + (c @ [0.3, 0.59, 0.11])[..., None] * s.get("desat", 0) - c * s.get("desat", 0)
            c = np.clip(c * s.get("tint", [1, 1, 1]), 0, 1)
            sl = (slice(y, y + h), slice(x, x + w))
            im["D"][sl] = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055) * 255
            if "N" in t:
                im["N"][sl] = rd("N")
            r = rd("R") if "R" in t else np.zeros((h, w, 3)) + (255, 255, 255 * s.get("metal", 0))
            r[..., 1] *= s.get("rough", 1.0 if t else 0.6)
            im["R"][sl] = r
        for c, v in im.items():
            Image.fromarray(np.clip(v, 0, 255).astype(np.uint8)).save(os.path.join(OUT, f"T_LmAtlas_{a['set']}_{c}.png"))
        print("atlas", name, flush=True)


def ground(n=1024):
    """what lies on the ground around the landmarks: T_LmCampGround (30 m: ash, trodden sand, footprints; alpha = cover) and
    T_LmGroundMask (red = a trodden path, green = soil and leaves around a wall; the wall itself ends at 0.62 of the radius)"""
    r = np.random.default_rng(3)
    y, x = np.mgrid[0:n, 0:n] / n * 30.0 - 15.0                       # metres, centre = the fire
    a1, a2 = fbm(n, 2.2, 4), fbm(n, 1.2, 5)
    d = np.hypot(x, y) + (a1 - 0.5) * 2.2
    col = np.zeros((n, n, 3)) + (0.43, 0.34, 0.23)
    al = np.clip(ss(d, 9.0, 2.0) * 0.55 * (0.4 + a2), 0, 1)           # trodden, darker sand
    fire = ss(d, 2.7, 0.9)
    col = mix(col, (0.045, 0.040, 0.036), fire)
    al = np.maximum(al, fire * 0.92)
    ash = ss(a2 + (1.2 - np.hypot(x, y)) * 0.25, 0.56, 0.72) * ss(np.hypot(x, y), 2.4, 0.4)
    col = mix(col, (0.42, 0.40, 0.38), ash * 0.8)
    im = Image.new("L", (n * 4, n * 4), 0)
    dr = ImageDraw.Draw(im)
    s = n * 4 / 30.0
    spots = {"fire": (0, 0), "tent1": (-7.4, 5.6), "tent2": (-8.8, -5.6), "chest": (6.0, 1.5), "cross": (14.0, 0.5), "guns": (11.0, 5.0), "barrels": (2.9, -5.4), "sea": (1.0, 14.5), "sea2": (-3.0, -14.5)}
    ways = [("fire", "tent1"), ("tent1", "fire"), ("fire", "tent2"), ("fire", "chest"), ("chest", "cross"), ("cross", "chest"), ("fire", "barrels"), ("barrels", "tent2"), ("chest", "guns"), ("fire", "sea"), ("tent2", "sea2"), ("sea", "tent1")]
    for w, (p, q) in enumerate(ways):
        p, q = np.array(spots[p], float) + r.normal(0, 0.5, 2), np.array(spots[q], float) + r.normal(0, 0.5, 2)
        L = np.hypot(*(q - p))
        u = (q - p) / L
        v = np.array([-u[1], u[0]])
        for k in range(int(L / 0.68)):
            t = (k + 0.5) * 0.68 / L
            c = p + (q - p) * t + v * (np.sin(t * 3.1) * 0.9 + (0.15 if k % 2 else -0.15)) + r.normal(0, 0.04, 2)
            if np.hypot(*c) < 1.6:
                continue
            for off, l, b in ((0.07, 0.10, 0.065), (-0.09, 0.065, 0.055)):          # ball and heel
                m = c + u * off
                pts = [((m + u * l * np.cos(e) + v * b * np.sin(e)) + 15.0) * s for e in np.linspace(0, 6.28, 12, endpoint=False)]
                dr.polygon([tuple(z) for z in pts], fill=255)
    prints = np.asarray(im.resize((n, n), Image.LANCZOS), float) / 255
    al = al * (1 - prints) + np.maximum(al, 0.75) * prints
    col = mix(col, (0.27, 0.205, 0.135), prints * (1 - fire))
    edge = ss(np.maximum(abs(x), abs(y)), 14.9, 13.0)
    Image.fromarray((np.clip(np.dstack([col, al * edge]), 0, 1) * 255).round().astype(np.uint8)).save(os.path.join(OUT, "T_LmCampGround_D.png"))
    n = 512
    y, x = np.mgrid[0:n, 0:n] / n * 2 - 1.0
    b1, b2 = fbm(n, 2.0, 8), fbm(n, 1.0, 9)
    path = ss(abs(y + (b1 - 0.5) * 0.5) + (b2 - 0.5) * 0.9, 0.62, 0.22) * ss(abs(x) + (b2 - 0.5) * 0.3, 0.98, 0.70)
    q = np.hypot(x, y)
    ring = ss(q + (b1 - 0.5) * 0.42 + (b2 - 0.5) * 0.35, 0.93, 0.64) * ss(q, 0.99, 0.92)
    Image.fromarray((np.clip(np.dstack([path, ring, b2]), 0, 1) * 255).round().astype(np.uint8)).save(os.path.join(OUT, "T_LmGroundMask_R.png"))
    print("ground")


if __name__ == "__main__":
    for nm in sys.argv[1:] or ["kraken", "jolly", "cross", "electra", "letters", "cane", "ground", "small", "atlas"]:
        globals()[nm]()
