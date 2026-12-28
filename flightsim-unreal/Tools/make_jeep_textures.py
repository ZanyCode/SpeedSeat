"""Draws everything the jeep and its course need as pictures: Tools/out/jeep/T_Jeep_*.png (own drawings, numpy and Pillow).

    T_Jeep_Atlas      dials, plate, lamps, tyre side, worn tops of the tread, radio, switches, stickers, map; alpha = where the picture is (regions: ATLAS)
    T_Jeep_Grunge     tiling masks: R fine dust, G large smudges, B scratches and chips
    T_Jeep_Fabric_N   canvas weave, T_Jeep_Plastic_N   leather grain of plastic
    T_Jeep_Track_D/_N wheel ruts of the course, 16 m along x 14 m across; alpha of _D = height
    T_Jeep_Dust       four pictures: three puffs and flying grit;  T_Jeep_TyreTrack   print of one tyre (multiplies the ground)
    T_Jeep_Signs      start banner and arrow board
    T_Jeep_Mirror     what the mirrors show below the sky: horizon with trees, dry grass; around the jeep, alpha = not sky
    T_Jeep_Wood       weathered boards, grain along v;  T_Jeep_Mud  what the wheels have thrown at the body (R mud, G dust film)
    T_Jeep_Glass      dust on the windscreen that the wipers have left
    T_Jeep_Paint      half a metre of old clear coat: R scratches, G where it breaks off, B dust with dried drops of rain;  T_Jeep_Paint_N
    T_Jeep_Wear       only with --wear, from the two pictures build_jeep.py takes of the body: R creases, G edges, B how far a spot of a
                      panel is from its rim (there the sun bleaches it); layout as T_Jeep_Mud
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.special import erf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "jeep")
K = 2   # drawn larger, then scaled down

# regions of the atlas in pixels, top left origin (build_jeep.py reads this table)
ATLAS_SIZE = 2048
ATLAS = {
    "dials": (0, 0, 1024, 512), "plate": (1024, 0, 1536, 128), "small": (1024, 128, 1536, 384), "head": (1536, 0, 2048, 512),
    "tyre": (0, 512, 1024, 1536), "radio": (1024, 512, 1536, 704), "switches": (1024, 704, 1536, 832), "tail": (1536, 512, 1792, 1024),
    "amber": (1792, 512, 2048, 768), "white": (1792, 768, 2048, 1024), "stripe": (1024, 1024, 2048, 1280), "logo": (1024, 1280, 1536, 1792),
    "label": (1536, 1280, 2048, 1536), "mesh": (0, 1536, 512, 2048), "map": (512, 1536, 1024, 2048), "grass": (1024, 832, 1536, 1024),
    "tread": (1024, 1792, 2048, 2048),
}


def font(px):
    for f in ("arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, int(px))
        except OSError:
            pass
    return ImageFont.load_default()


def text(d, xy, s, px, fill, **k):
    d.text(xy, s, font=font(px), fill=fill, anchor="mm", **k)


def noise(n, s, seed, st=(1, 1)):
    a = gaussian_filter(np.random.default_rng(seed).standard_normal((n, n) if isinstance(n, int) else n).astype(np.float32), (s * st[0], s * st[1]), mode="wrap")
    return a / a.std()


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def normal(h, k, name):
    """height -> normal map as DirectX wants it (green down)"""
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray((n * 127.5 + 127.5).astype(np.uint8)).save(os.path.join(OUT, name + ".png"))


def save(a, name):
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, name + ".png"))


# ---------------------------------------------------------------- atlas
def dial(d, cx, cy, r, top, step, minor, unit, red=None, scale=1):
    """0 at -120 deg (lower left), top at +120 deg, clockwise; the needle in UJeepRig uses the same angles."""
    for i in range(12):
        c = 9 + i
        d.ellipse((cx - r + i * K, cy - r + i * K, cx + r - i * K, cy + r - i * K), fill=(c, c, c + 1))
    ang = lambda v: math.radians(-120 + 240 * v / top)      # noqa: E731
    if red:
        d.arc((cx - r * .9, cy - r * .9, cx + r * .9, cy + r * .9), math.degrees(ang(red)) - 90, 30, fill=(190, 30, 20), width=9 * K)
    n = int(round(top / minor))
    for i in range(n * 2 + 1):
        v = i * minor / 2
        half = i % 2 == 1
        big = not half and abs(v / step - round(v / step)) < 1e-6
        a, r0 = ang(v), r * (.76 if big else .87 if half else .83)
        d.line((cx + math.sin(a) * r0, cy - math.cos(a) * r0, cx + math.sin(a) * r * .91, cy - math.cos(a) * r * .91), fill=(244, 240, 226), width=(7 if big else 2 if half else 4) * K)
        if big:
            text(d, (cx + math.sin(a) * r * .59, cy - math.cos(a) * r * .59), str(int(v / scale)), r * .19, (244, 240, 226))
    text(d, (cx, cy + r * .45), unit, r * .13, (225, 222, 208))


def lamp(size, base, flutes=18, bulb=(1.0, 0.97, 0.9)):
    """round lamp seen from the front: reflector, bulb, fluted glass; bright and dark as a real one lies in daylight"""
    y, x = np.mgrid[0:size, 0:size] / (size - 1) * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    v = 0.50 + 0.28 * np.cos(2 * a + 0.6) * smooth(0.1, 0.8, r) - 0.22 * y + 0.13 * np.sin(x * flutes * math.pi) * (np.abs(y) < 0.93)
    v += 0.07 * np.sin(y * 9 * math.pi) * smooth(.62, .45, np.abs(x)) * (r < .85)
    v = v * (0.55 + 0.45 * smooth(0.22, 0.34, r)) + 0.55 * np.exp(-(r / 0.14) ** 2)
    v *= 1 - 0.75 * smooth(0.90, 0.97, r)
    rgb = v[..., None] * np.array(base)
    rgb += np.exp(-(r / 0.10) ** 2)[..., None] * np.array(bulb) * 0.4
    return np.dstack([np.clip(rgb, 0, 1), (r < 0.995).astype(float)])


def lens(w, h, base, seed):
    """moulded plastic lens: rows of small prisms, a bright spot where the bulb is"""
    y, x = np.mgrid[0:h, 0:w].astype(float)
    p = 16
    v = 0.62 + 0.20 * np.sin(x / p * 2 * math.pi) * np.sin(y / p * 2 * math.pi) + 0.35 * np.exp(-(((x - w / 2) / (w * .28)) ** 2 + ((y - h * .42) / (h * .2)) ** 2)) - 0.10 * (y / h)
    edge = np.minimum.reduce([x, y, w - 1 - x, h - 1 - y])
    v *= 0.35 + 0.65 * smooth(4, 14, edge)
    return np.dstack([np.clip(v[..., None] * np.array(base), 0, 1), np.ones((h, w))])


def paste(im, key, a):
    x0, y0, x1, y1 = ATLAS[key]
    p = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), "RGBA").resize((x1 - x0, y1 - y0), Image.LANCZOS)
    im.paste(p, (x0, y0))


def region(key, bg, draw):
    x0, y0, x1, y1 = ATLAS[key]
    p = Image.new("RGBA", ((x1 - x0) * K, (y1 - y0) * K), bg)
    draw(ImageDraw.Draw(p), p.width, p.height)
    return p.resize((x1 - x0, y1 - y0), Image.LANCZOS)


def atlas():
    im = Image.new("RGBA", (ATLAS_SIZE, ATLAS_SIZE), (0, 0, 0, 0))

    def put(key, bg, draw):
        im.paste(region(key, bg, draw), ATLAS[key][:2])

    def dials(d, w, h):
        dial(d, 256 * K, 256 * K, 236 * K, 160, 20, 10, "km/h")
        dial(d, 768 * K, 256 * K, 236 * K, 6000, 1000, 500, "x1000 U/min", red=5000, scale=1000)
        d.rectangle((222 * K, 392 * K, 290 * K, 414 * K), fill=(4, 4, 4), outline=(70, 70, 68), width=K)
        text(d, (256 * K, 403 * K), "048 172", 15 * K, (225, 222, 210))
        for i, c in enumerate(((30, 70, 30), (110, 60, 10), (100, 15, 10))):
            d.ellipse(((742 + i * 20) * K, 396 * K, (754 + i * 20) * K, 408 * K), fill=c)
    put("dials", (17, 17, 18, 255), dials)

    def plate(d, w, h):
        d.rounded_rectangle((0, 0, w - 1, h - 1), 22 * K, fill=(222, 214, 188, 255))
        d.rounded_rectangle((7 * K, 7 * K, w - 7 * K, h - 7 * K), 16 * K, outline=(20, 52, 88, 255), width=4 * K)
        text(d, (w / 2, h * .57), "SX  4 172", 76 * K, (20, 52, 88, 255))
        text(d, (w / 2, h * .17), "ISLA SERENA", 17 * K, (20, 52, 88, 255))
        for x in (0.09, 0.91):
            d.ellipse((w * x - 7 * K, h * .5 - 7 * K, w * x + 7 * K, h * .5 + 7 * K), fill=(120, 118, 110, 255))
            d.line((w * x - 5 * K, h * .5, w * x + 5 * K, h * .5), fill=(50, 50, 48, 255), width=2 * K)
    put("plate", (0, 0, 0, 0), plate)

    def small(d, w, h):
        for i, (a, b, u, v) in enumerate((("L", "V", "TANK", 0.62), ("K", "H", "WASSER", 0.48))):
            cx, cy, r = (128 + 256 * i) * K, 128 * K, 118 * K
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(12, 12, 13, 255))
            for k in range(9):
                t = math.radians(-60 + 15 * k)
                q = .70 if k % 4 == 0 else .78
                d.line((cx + math.sin(t) * r * q, cy - math.cos(t) * r * q, cx + math.sin(t) * r * .88, cy - math.cos(t) * r * .88), fill=(190, 40, 25, 255) if (k == 0 and i == 0) or (k == 8 and i) else (228, 222, 202, 255), width=(5 if k % 4 == 0 else 3) * K)
            text(d, (cx - r * .60, cy - r * .02), a, 30 * K, (228, 222, 202, 255))
            text(d, (cx + r * .60, cy - r * .02), b, 30 * K, (228, 222, 202, 255))
            text(d, (cx, cy + r * .55), u, 22 * K, (185, 180, 165, 255))
            t = math.radians(-60 + 120 * v)
            d.line((cx, cy, cx + math.sin(t) * r * .74, cy - math.cos(t) * r * .74), fill=(235, 95, 30, 255), width=6 * K)
            d.ellipse((cx - 13 * K, cy - 13 * K, cx + 13 * K, cy + 13 * K), fill=(28, 28, 28, 255))
    put("small", (0, 0, 0, 0), small)

    paste(im, "head", lamp(512, (0.92, 0.94, 0.95)))
    paste(im, "tail", lens(256, 512, (0.70, 0.035, 0.025), 1))
    paste(im, "amber", lens(256, 256, (0.95, 0.38, 0.03), 2))
    paste(im, "white", lens(256, 256, (0.85, 0.86, 0.84), 3))

    # side of the tyre: centre = hub, outer edge = 0.38 m
    n = 1024
    big = Image.new("RGB", (n * K, n * K), (17, 17, 17))
    d = ImageDraw.Draw(big)
    c, R = n * K / 2, n * K / 2
    for rr, col, w in ((.93, 27, 3), (.885, 11, 3), (.68, 26, 4), (.655, 10, 3), (.63, 24, 2)):
        d.ellipse((c - R * rr, c - R * rr, c + R * rr, c + R * rr), outline=(col,) * 3, width=w * K)
    for k in range(120):                                                                        # serrations below the tread
        a = 2 * math.pi * k / 120
        d.line((c + math.cos(a) * R * .895, c + math.sin(a) * R * .895, c + math.cos(a) * R * .925, c + math.sin(a) * R * .925), fill=(28, 28, 28), width=3 * K)

    def ring(s, start, px, col, r=.785, gap=1.0):
        a = math.radians(start)
        f = font(px * K)
        for ch in s:
            w = f.getlength(ch) * gap
            a += w / 2 / (R * r)
            g = Image.new("RGBA", (int(px * K * 1.6),) * 2, (0, 0, 0, 0))
            q = ImageDraw.Draw(g)
            m = g.width / 2
            for off, cc in ((-1.6 * K, (4, 4, 4, 255)), (1.6 * K, (44, 44, 43, 255)), (0, col)):
                q.text((m + off, m + off), ch, font=f, fill=cc, anchor="mm")
            g = g.rotate(-math.degrees(a) - 90 + 0, resample=Image.BICUBIC)
            big.paste(g, (int(c + math.cos(a) * R * r - m), int(c + math.sin(a) * R * r - m)), g)
            a += w / 2 / (R * r)
    ring("31x10.50 R15 LT  6PR", 150, 26, (30, 30, 30, 255), .70)
    ring("MAX LOAD 1030 KG  AT 350 KPA", 325, 22, (30, 30, 30, 255), .70)
    a = np.asarray(big.resize((n, n), Image.LANCZOS)).astype(np.float32) / 255
    relief = np.zeros((1024, 1024), np.float32)                                              # half the size of the atlas: height of what is moulded
    lum = a.mean(-1) + .006 * noise(n, 2, 8)
    relief[256:768, 0:512] = np.asarray(Image.fromarray(np.clip(lum, 0, .22)).resize((512, 512), Image.BOX)) * 9
    a = a * (1 + 0.10 * noise(n, 5, 3)[..., None]) + 0.004 * noise(n, 1, 4)[..., None]
    # earth: thick between the lugs, thinner towards the rim, in splashes; it lies in the moulded letters too
    y, x = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
    q, t = np.hypot(x, y), np.arctan2(y, x)
    big, mid, fine = noise(n, 26, 5), noise(n, 7, 6), noise(n, 1.6, 7)
    lug = .5 + .5 * np.cos(t * 48)
    mud_ = smooth(.42, .62, .95 * smooth(.70, .985, q + .025 * lug * (q > .85)) + .10 * big + .09 * mid + .05 * fine + .16 * smooth(.66, .60, q))
    film = np.clip(.20 + .55 * smooth(.62, 1.0, q) + .07 * big + .06 * mid + .05 * fine, 0, .8)
    cover = 1 - (1 - film * .75) * (1 - mud_ * .93)
    earth = np.array([.42, .325, .25]) * (1 + .10 * fine + .08 * mid)[..., None] * (1 - .20 * mud_ * (mid > .4))[..., None]
    a = a * (1 - cover[..., None]) + earth * cover[..., None]
    paste(im, "tyre", np.dstack([a, np.ones((n, n))]))

    # worn tops of the tread blocks, 4 x 2 different ones: sipes full of earth, chunks torn out, dust in the pores
    cells = []
    for j in range(8):
        w, h = 256, 128
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        r = np.random.default_rng(60 + j)
        cut = np.zeros((h, w), np.float32)
        for k in range(3 if j % 3 else 2):
            c_ = w * (k + 1) / (4 if j % 3 else 3) + r.uniform(-9, 9)
            zig = c_ + 9 * (np.abs(((y + r.uniform(0, 40)) / 21) % 2 - 1) - .5) * 2 + (y - 64) * r.uniform(-.12, .12)
            ends_ = smooth(6, 14, y) if (k + j) % 2 else 1 - smooth(h - 14, h - 6, y)
            cut = np.maximum(cut, (1 - smooth(2.2, 4.2, np.abs(x - zig))) * ends_)
        torn = smooth(1.75, 2.3, noise((h, w), 7, 70 + j) + .5 * noise((h, w), 2, 80 + j))
        pores, broad = noise((h, w), 1.1, 90 + j), noise((h, w), 22, 100 + j)
        rim_ = 1 - smooth(0, 11, np.minimum.reduce([x - 6, y - 5, w - 7 - x, h - 6 - y]) + 2.5 * noise((h, w), 5, 110 + j))
        film = np.clip(.13 + .07 * pores + .10 * broad + .34 * (1 - smooth(0, 30, np.minimum.reduce([x - 6, y - 5, w - 7 - x, h - 6 - y]) + 7 * noise((h, w), 6, 110 + j))), 0, .85)      # mud creeps over the edges
        cover = np.maximum(np.maximum(film, cut * .85), torn * .75)[..., None]
        rubber = np.array([.125, .122, .118]) * (1 + .10 * pores)[..., None] * (1 - .75 * cut)[..., None]
        cells.append((rubber * (1 - cover) + np.array([.40, .30, .23]) * (1 - .55 * cut)[..., None] * cover, 1 - cut * 1.0 - torn * .45 - .25 * rim_ + .03 * pores))
    grid_ = lambda k: np.concatenate([np.concatenate([c_[k] for c_ in cells[4 * q:4 * q + 4]], 1) for q in (0, 1)], 0)      # noqa: E731
    paste(im, "tread", np.dstack([grid_(0), np.ones((256, 1024))]))
    relief[896:1024, 512:1024] = np.asarray(Image.fromarray(grid_(1).astype(np.float32)).resize((512, 128), Image.BOX)) * 1.1
    normal(relief, 1.0, "T_Jeep_Atlas_N")

    def radio(d, w, h):
        d.rounded_rectangle((3 * K, 3 * K, w - 4 * K, h - 4 * K), 10 * K, fill=(74, 74, 75, 255), outline=(150, 150, 148, 255), width=3 * K)
        d.rounded_rectangle((112 * K, 28 * K, 398 * K, 96 * K), 5 * K, fill=(24, 66, 54, 255), outline=(8, 8, 8, 255), width=3 * K)
        text(d, (232 * K, 62 * K), "FM 98.4", 52 * K, (165, 255, 215, 255))
        text(d, (362 * K, 48 * K), "ST", 18 * K, (90, 170, 140, 255))
        for i in range(6):
            x = (116 + 47 * i) * K
            d.rounded_rectangle((x, 114 * K, x + 40 * K, 144 * K), 5 * K, fill=(196, 194, 186, 255), outline=(12, 12, 12, 255), width=2 * K)
            text(d, (x + 20 * K, 129 * K), str(i + 1), 24 * K, (20, 20, 20, 255))
        for x in (58, 454):
            d.ellipse(((x - 40) * K, 50 * K, (x + 40) * K, 130 * K), fill=(10, 10, 10, 255))
            d.ellipse(((x - 32) * K, 58 * K, (x + 32) * K, 122 * K), fill=(52, 52, 53, 255), outline=(95, 95, 95, 255), width=2 * K)
            d.line((x * K, 62 * K, x * K, 78 * K), fill=(235, 235, 230, 255), width=4 * K)
        d.rectangle((112 * K, 160 * K, 398 * K, 170 * K), fill=(3, 3, 3, 255))
    put("radio", (0, 0, 0, 0), radio)

    def switches(d, w, h):
        d.rectangle((0, 0, w, h), fill=(26, 26, 27, 255))
        for i, s in enumerate(("LICHT", "NEBEL", "DACH", "WINDE", "SPERRE", "HUPE")):
            x = (43 + 85.3 * i) * K
            text(d, (x, 104 * K), s, 15 * K, (215, 212, 200, 255))
            d.ellipse((x - 4 * K, 12 * K, x + 4 * K, 20 * K), fill=(190, 60, 20, 255) if i in (0, 4) else (60, 26, 16, 255))
    put("switches", (0, 0, 0, 0), switches)

    def stripe(d, w, h):
        cream, dark = (232, 220, 186, 255), (30, 52, 60, 255)
        d.polygon([(0, 150 * K), (w, 150 * K), (w - 40 * K, 172 * K), (0, 172 * K)], fill=cream)
        d.polygon([(0, 184 * K), (w - 62 * K, 184 * K), (w - 90 * K, 198 * K), (0, 198 * K)], fill=dark)
        d.rounded_rectangle((26 * K, 14 * K, w - 26 * K, 140 * K), 26 * K, fill=cream)
        text(d, (w * .5, 78 * K), "ISLA SERENA", 104 * K, dark)
    put("stripe", (232, 220, 186, 0), stripe)

    def logo(d, w, h):
        cream, dark = (232, 220, 186, 255), (30, 52, 60, 255)
        c = w / 2
        d.ellipse((8 * K, 8 * K, w - 8 * K, h - 8 * K), fill=cream)
        d.ellipse((22 * K, 22 * K, w - 22 * K, h - 22 * K), fill=dark)
        d.ellipse((36 * K, 36 * K, w - 36 * K, h - 36 * K), outline=cream, width=5 * K)
        for k in range(8):
            a, L = math.pi * k / 4, (190 if k % 2 == 0 else 120) * K
            for s, col in ((1, cream), (-1, (196, 120, 50, 255))):
                b = a + s * math.pi / 4
                d.polygon([(c, c), (c + math.sin(a) * L, c - math.cos(a) * L), (c + math.sin(b) * 44 * K, c - math.cos(b) * 44 * K)], fill=col)
        d.ellipse((c - 20 * K, c - 20 * K, c + 20 * K, c + 20 * K), fill=dark)
    put("logo", (232, 220, 186, 0), logo)

    def label(d, w, h):
        d.rounded_rectangle((8 * K, 8 * K, w - 8 * K, h - 8 * K), 12 * K, fill=(226, 190, 40, 255))
        d.rounded_rectangle((18 * K, 18 * K, w - 18 * K, h - 18 * K), 8 * K, outline=(18, 18, 18, 255), width=4 * K)
        d.polygon([(90 * K, 60 * K), (150 * K, 170 * K), (30 * K, 170 * K)], fill=(18, 18, 18, 255))
        text(d, (90 * K, 136 * K), "!", 70 * K, (226, 190, 40, 255))
        for i, (s, q) in enumerate((("MAX. 30°", 66), ("ANSCHNALLEN", 45))):                       # two words that can be read from the seat
            text(d, (330 * K, (88 + 82 * i) * K), s, q * K, (18, 18, 18, 255))
    put("label", (0, 0, 0, 0), label)

    def mesh(d, w, h):
        d.rectangle((0, 0, w, h), fill=(5, 5, 5, 255))
        s = 32 * K
        for j in range(-1, h // s + 2):
            for i in range(-1, w // s + 2):
                x, y = i * s + (s // 2 if j % 2 else 0), j * s
                d.line((x - s / 2, y, x, y - s / 2 + 2, x + s / 2, y), fill=(30, 30, 30, 255), width=5 * K, joint="curve")
                d.line((x - s / 2, y - 3, x, y - s / 2 - 1, x + s / 2, y - 3), fill=(52, 52, 51, 255), width=2 * K)
    put("mesh", (0, 0, 0, 255), mesh)
    # folded map: the island's own height map would be nicer than it is worth here: contour lines from noise
    q = noise(512, 40, 21) + 0.4 * noise(512, 14, 22)
    y, x = np.mgrid[0:512, 0:512] / 511
    isl = q * 0.3 + 1.1 - 3.2 * np.hypot(x - .5, y - .5)
    land = smooth(-.02, .02, isl)[..., None]
    m = land * np.array([.80, .80, .60]) + (1 - land) * np.array([.55, .72, .78])
    lines = np.abs((isl * 9) % 1 - .5) < .06
    m[lines] *= .72
    m *= (0.93 + 0.07 * np.sign(np.sin(x * 4 * math.pi)))[..., None]
    m[(np.abs((x * 8) % 1) < .015) | (np.abs((y * 8) % 1) < .015)] *= .85
    paste(im, "map", np.dstack([m, np.ones((512, 512))]))
    im.save(os.path.join(OUT, "T_Jeep_Atlas.png"))


# ---------------------------------------------------------------- tiling masks
def grunge():
    n = 1024
    fine = 0.5 + 0.17 * noise(n, 0.8, 1) + 0.15 * noise(n, 3, 2) + 0.12 * noise(n, 12, 3)
    big = 0.5 + 0.22 * noise(n, 26, 4) + 0.12 * noise(n, 8, 5) + 0.05 * noise(n, 2, 6, (4, 1))
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(7)
    for _ in range(230):
        x, y, a, L = r.random() * n, r.random() * n, r.normal(0, .5) + (math.pi if r.random() < .5 else 0), r.exponential(38) + 6
        g = int(60 + 150 * r.random())
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                d.line((x + ox, y + oy, x + ox + math.cos(a) * L, y + oy + math.sin(a) * L), fill=g, width=1)
    chips = smooth(2.6, 3.3, noise(n, 1.6, 9) + 0.8 * noise(n, 20, 10))
    scr = np.maximum(gaussian_filter(np.asarray(im).astype(np.float32) / 255, .5, mode="wrap"), chips)
    save(np.dstack([fine, big, scr]), "T_Jeep_Grunge")


def paint():
    n = 2048                                                                    # 4 pixels a millimetre
    r = np.random.default_rng(31)
    im = [Image.new("L", (n, n), 0) for _ in range(2)]

    def line(d, x, y, a, L, bow, g, w):
        pts = [(x + math.cos(a) * L * t - math.sin(a) * bow * t * t, y + math.sin(a) * L * t + math.cos(a) * bow * t * t) for t in np.linspace(0, 1, 9)]
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                q = [(u + ox, v + oy) for u, v in pts]
                if max(u for u, _ in q) > 0 and min(u for u, _ in q) < n and max(v for _, v in q) > 0 and min(v for _, v in q) < n:
                    d.line(q, fill=int(g), width=w)
    d = ImageDraw.Draw(im[0])
    for _ in range(3400):                                                       # hairlines of many washes, mostly along the car
        line(d, r.random() * n, r.random() * n, r.normal(0, .55) + (math.pi / 2 if r.random() < .25 else 0), r.exponential(170) + 30, r.normal(0, 30), 28 + 95 * r.random() ** 2, 1)
    d = ImageDraw.Draw(im[1])
    for _ in range(46):                                                         # twigs and buckles
        a, x, y, L = r.normal(.1, .5), r.random() * n, r.random() * n, r.exponential(260) + 60
        for _ in range(r.integers(1, 4)):
            line(d, x + r.normal(0, 10), y + r.normal(0, 10), a + r.normal(0, .04), L * r.uniform(.5, 1), r.normal(0, 20), 120 + 130 * r.random(), int(r.integers(1, 4)))
    hair, deep = (gaussian_filter(np.asarray(q).astype(np.float32) / 255, .55, mode="wrap") for q in im)
    deep *= smooth(-1.0, .3, noise(n, 14, 32))                                  # the pressure comes and goes
    f = noise(n, 13, 33) + .75 * noise(n, 5, 34) + .45 * noise(n, 1.8, 35)
    chips = .5 + .5 * erf(f / f.std() / math.sqrt(2))
    grain = .50 + .10 * noise(n, 1.0, 36) + .07 * noise(n, 3.5, 37)
    im = Image.new("L", (n, n), 128)
    d = ImageDraw.Draw(im)
    for _ in range(900):                                                        # drops of rain have dried in the dust: washed out, with a rim
        x, y, q = r.random() * n, r.random() * n, float(np.clip(r.lognormal(1.9, .5), 3, 22))
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                if -40 < x + ox < n + 40 and -40 < y + oy < n + 40:
                    d.ellipse((x + ox - q, y + oy - q * .9, x + ox + q, y + oy + q * .9), fill=int(52 + 40 * r.random()), outline=215, width=2)
    drops = gaussian_filter(np.asarray(im).astype(np.float32) / 255, 1.0, mode="wrap") - .5
    save(np.dstack([np.maximum(hair, deep), chips, grain + drops * .8]), "T_Jeep_Paint")
    normal(-hair * .35 - deep * 1.6 + .10 * noise(n, 5, 38) + .55 * noise(n, 60, 39), .55, "T_Jeep_Paint_N")


def dents():
    """slightly uneven sheets, laid out like T_Jeep_Mud (4 x 4 m): waves of the press, a few dents; R = height, 3 mm from 0 to 1"""
    m = 1024
    r = np.random.default_rng(61)
    y, x = np.mgrid[0:m, 0:m].astype(np.float32) / m * 4
    h = .5 + .055 * noise(m, 22, 181) + .012 * noise(m, 8, 182)
    for _ in range(70):
        cx, cy, s = r.uniform(.2, 3.8), r.uniform(.4, 3.8), r.uniform(.012, .040)
        a, k = r.uniform(0, math.pi), r.uniform(1, 2.4)
        u, v = (x - cx) * math.cos(a) + (y - cy) * math.sin(a), (y - cy) * math.cos(a) - (x - cx) * math.sin(a)
        h -= r.uniform(.12, .40) * np.exp(-((u / s / k) ** 2 + (v / s) ** 2))
    save(np.dstack([h] * 3), "T_Jeep_Dents")


def wear():
    side, top = (np.asarray(Image.open(os.path.join(OUT, f"wear_{k}.png"))).astype(np.float32)[..., :3] / 255 for k in ("side", "top"))
    a = np.concatenate([side[:, ::-1], top], 0)                                 # the side is seen from the left: front at the left edge
    crease, edge, is_paint = a[..., 0], a[..., 1], a[..., 2]
    m = a.shape[0]
    px = m / 4
    # wide creases hold dust right at the line, thin ones fill whole
    crease = np.clip(crease * 1.25 - .10, 0, 1)
    line = (is_paint < .5) | (edge > .30) | (crease > .55)
    far = distance_transform_edt(~line) / px                                    # metres to the next rim, joint or fitting
    inner = smooth(.012, .13, gaussian_filter(far, 3)) * is_paint
    inner[: m // 2] *= .35                                                      # the sun stands high
    save(np.dstack([gaussian_filter(crease, .7), np.clip(edge * 1.6, 0, 1), inner]), "T_Jeep_Wear")


def mud():
    """What the wheels throw at the body, 4 x 4 m. Upper half: from the side (x -2..2, z -.75..1.25), lower half: from above (y 1..-1).
    R = mud: drops drawn out along their flight, the crust along the sill, runs; G = film of dust. The layout is that of mud_uv in build_jeep.py."""
    n = 4096
    px = n / 4
    r = np.random.default_rng(17)
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)

    def drop(x, y, a, s, stretch, g):
        L = s * stretch
        c, q = math.cos(a), math.sin(a)
        k = 7                                                                   # a tail that gets thinner
        for i in range(k):
            t = i / (k - 1)
            w = s * (1 - .75 * t)
            cx, cy = (x - c * L * t) * px, (y - q * L * t) * px
            d.ellipse((cx - w * px / 2, cy - w * px / 2, cx + w * px / 2, cy + w * px / 2), fill=g)

    for wx in (1.22, -1.22):
        for _ in range(12500):
            back = r.random() < .86
            a = math.radians(min(84, abs(r.normal(14, 24)))) * (1 if back else .7)
            dist = .10 + r.exponential(.30 if back else .16)
            dx, dz = (-math.cos(a) if back else math.cos(a)), math.sin(a)
            x, z = wx + (-.30 if back else .28) + dx * dist, -.40 + dz * dist - .10 * dist * dist
            if not (-1.98 < x < 1.98 and -.74 < z < .9):
                continue
            s = float(np.clip(r.lognormal(math.log(.0044), .66), .0014, .021)) * (1.15 - min(dist, 1) * .55)
            fall = math.atan2(-(dz - .2 * dist), dx)                            # rows run down
            drop(x + 2, 1.25 - z, fall, s, 1 + r.random() * 3.2, int(150 + 105 * r.random()))
            if s > .0085 and r.random() < .30:                                  # wet mud runs down
                L = r.uniform(.012, .05)
                d.line(((x + 2) * px, (1.25 - z) * px, (x + 2 + r.normal(0, .001)) * px, (1.25 - z + L) * px), fill=170, width=int(2 + r.random() * 3))
        nests = [(wx + r.normal(-.10, .26), .93 - r.exponential(.05)) for _ in range(16)]
        for _ in range(520):                                                    # on the fenders, seen from above: in splashes, not strewn evenly
            cx, cy = nests[int(r.integers(len(nests)) * r.random())]
            x, y = cx + r.normal(0, .045), cy + r.normal(0, .030)
            if abs(x) < 1.98 and y > .1:
                drop(x + 2, 2 + (1 - y * r.choice((-1, 1))), r.normal(math.pi, .5), float(np.clip(r.lognormal(math.log(.0040), .75), .0014, .017)), 1 + 2 * r.random(), int(130 + 110 * r.random()))
    for _ in range(150):
        drop(r.uniform(.4, 3.7), 2 + r.uniform(.35, 1.65), r.normal(math.pi, .4), float(np.clip(r.lognormal(math.log(.0026), .4), .0014, .006)), 1 + 2 * r.random(), 150)
    drops = np.asarray(im.resize((2048, 2048), Image.BOX)).astype(np.float32) / 255
    m = 2048
    z = 1.25 - np.arange(m)[:, None] / m * 4
    side = (np.arange(m)[:, None] < m // 2).astype(np.float32)
    big, mid, fine = noise(m, 46, 171), noise(m, 9, 172), noise(m, 2.2, 173)
    streak = noise(m, 5, 174, (1, 9))
    crust = smooth(-.035, -.15, z + .040 * big + .022 * mid + .010 * fine) * side * (.80 + .10 * fine)
    x = np.arange(m)[None, :] / m * 4 - 2
    fan = sum(np.exp(-((x - (wx - .62)) / .30) ** 2) for wx in (1.22, -1.22)) * smooth(.40, -.12, z + .05 * big) * side
    crust = np.maximum(crust, smooth(.52, .95, fan + .10 * mid + .08 * fine) * .85)
    film = .42 + .02 * big + .03 * mid + .07 * streak + .30 * fan + .34 * smooth(.28, -.12, z) * side
    save(np.dstack([np.maximum(gaussian_filter(drops, .5), crust), np.clip(film, 0, 1), fine * .15 + .5]), "T_Jeep_Mud")


def cloth():
    n = 512
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    p = 2 * math.pi / 8
    weave = np.abs(np.sin(x * p / 2)) * (np.sin(x * p / 4 * 2) * np.sin(y * p / 2) > 0) + np.abs(np.sin(y * p / 2)) * (np.sin(x * p / 4 * 2) * np.sin(y * p / 2) <= 0)
    normal(gaussian_filter(weave, .7, mode="wrap") * .55 + 0.10 * noise(n, 1.2, 32) + .10 * noise(n, 22, 33), 1.2, "T_Jeep_Fabric_N")
    cell = gaussian_filter(np.random.default_rng(5).standard_normal((n, n)).astype(np.float32), 2.2, mode="wrap")
    normal(np.clip(np.abs(cell) / cell.std(), 0, .9) * .55 + .08 * noise(n, 1, 41), 0.8, "T_Jeep_Plastic_N")
    # skin: fine crossing lines and pores
    pore = smooth(1.3, 2.6, noise(n, 1.1, 42))
    normal(.35 * np.abs(noise(n, 2.0, 43, (1, 2.4))) + .30 * np.abs(noise(n, 2.0, 44, (2.4, 1))) - .5 * pore + .25 * noise(n, 14, 45), 0.35, "T_Jeep_Skin_N")


# ---------------------------------------------------------------- the course
def track():
    """ruts of many passes: rows = across (14 m), columns = along (16 m); wraps along"""
    n = 2048
    across = (np.arange(n) + .5) / n * 14 - 7
    along = np.arange(n) / n * 2 * math.pi
    h = np.zeros((n, n), np.float32)
    packed = np.zeros((n, n), np.float32)
    r = np.random.default_rng(3)
    px = n / 14
    yy = across[:, None]
    lug = np.arange(n)[None, :]
    for k in range(15):
        # two wheels 1.56 m apart, wandering
        mid = r.normal(0, 1.15) if k < 11 else r.uniform(-4.4, 4.4)
        c = mid + sum(r.normal(0, .30 / (j + 1)) * np.sin(along * (j + 1) + r.uniform(0, 6.3)) for j in range(3))
        fresh = 0.35 + 0.65 * k / 14
        for s in (-.78, .78):
            q = (yy - c[None, :] - s) / .15
            bed = np.exp(-np.abs(q) ** 4)
            lip = np.exp(-((np.abs(q) - 1.35) / .33) ** 2)
            h = h * (1 - .55 * bed) - bed * .55 * fresh + lip * .30 * fresh
            per = 22
            stagger = np.where(q > 0, per / 2, 0)
            tread = ((lug + stagger + np.abs(q) * 5) % per < per * .5) * (np.abs(q) < .9)
            h += .16 * tread * bed * fresh * (k > 6)
            packed = np.maximum(packed * .97, bed * fresh)
    # loose earth gathers beside and between the ruts, stones on top
    loose = .22 * noise(n, 2.2, 11) + .30 * noise(n, 7, 12) + .5 * noise(n, 40, 13)
    h += loose * (.45 - .33 * packed) * .5
    stones = np.zeros((n, n), np.float32)
    R = np.random.default_rng(14)
    for _ in range(2600):
        x, y, s = R.random() * n, R.random() * n, R.exponential(2.2) + 1.6
        if packed[int(y), int(x)] > .45 and R.random() < .85 or s > 11:
            continue
        i = np.arange(int(y - s - 1), int(y + s + 2))
        j = np.arange(int(x - s - 1), int(x + s + 2))
        a, b = R.random() * 3.1, .65 + .35 * R.random()
        u, v = j[None, :] - x, i[:, None] - y
        q = ((u * math.cos(a) + v * math.sin(a)) ** 2 + ((v * math.cos(a) - u * math.sin(a)) / b) ** 2) / (s * s)
        ii, jj = np.clip(i, 0, n - 1), j % n
        stones[np.ix_(ii, jj)] = np.maximum(stones[np.ix_(ii, jj)], np.clip(1 - q, 0, 1) ** .5 * (.4 + s * .09))
    h += stones * .55
    normal(h, 1.5, "T_Jeep_Track_N")
    g = gaussian_filter(h, 6, mode="wrap")
    cav = np.clip((h - g) * .35, -.2, .2)
    v = .60 + .10 * packed + cav + .035 * noise(n, 60, 15) - .10 * np.clip(-g, 0, 1) + .06 * (stones > .1) * R.random((n, n)) ** .2
    base = np.array([.66, .44, .27])
    st = smooth(.05, .3, stones)[..., None]
    rgb = v[..., None] / .60 * (base * (1 - st) + np.array([.60, .52, .43]) * st)
    save(np.dstack([rgb, np.clip(h * .35 + .55, 0, 1)]), "T_Jeep_Track_D")


def dust():
    n = 256
    im = np.zeros((2 * n, 2 * n, 4), np.float32)
    y, x = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
    for k, (i, j) in enumerate(((0, 0), (0, 1), (1, 0))):
        r = np.random.default_rng(50 + k)
        a = np.zeros((n, n), np.float32)
        for _ in range(26):                      # a heap of soft balls
            t, q, s = r.uniform(0, 6.3), r.random() ** .6 * .48, r.uniform(.16, .36)
            a += np.exp(-(((x - q * math.cos(t)) ** 2 + (y - q * math.sin(t)) ** 2) / s ** 2) * 1.4) * r.uniform(.4, 1)
        a = a / a.max() * (1 + .22 * noise(n, 9, 60 + k) + .12 * noise(n, 3, 70 + k))
        a = np.clip(a, 0, 1) * smooth(1.0, .55, np.hypot(x, y))
        lit = .72 + .28 * np.clip((np.roll(a, -8, 0) - np.roll(a, 8, 0)) * -1.6 + .5, 0, 1)
        im[i * n:(i + 1) * n, j * n:(j + 1) * n] = np.dstack([lit, lit, lit, a])
    g = Image.new("L", (n * 4, n * 4), 0)
    d = ImageDraw.Draw(g)
    r = np.random.default_rng(80)
    for _ in range(34):
        c, s = np.clip(r.normal(.5, .15, 2), .1, .9) * n * 4, r.uniform(6, 26)
        d.polygon([(c[0] + s * r.uniform(.6, 1) * math.cos(a), c[1] + s * r.uniform(.6, 1) * math.sin(a)) for a in np.linspace(0, 5.4, 7)], fill=255)
    a = np.asarray(g.resize((n, n), Image.LANCZOS)).astype(np.float32) / 255
    im[n:, n:] = np.dstack([np.full((n, n, 3), .42), a])
    save(im, "T_Jeep_Dust")
    # tyre print: across = u (0.25 m), along = v (0.5 m); 0.5 = leaves the ground as it is
    h, w = 512, 256
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u = np.abs(x / (w - 1) * 2 - 1)
    side = (x > w / 2) * 32
    lug = smooth(8, 14, np.abs(((y + side + u * 26) % 64) - 32)) * smooth(.10, .16, np.abs(u - .36) + .06)
    band = smooth(.98, .80, u + .05 * noise((h, w), 6, 90))
    v = .5 - band * (.10 + .10 * lug) + smooth(.72, .92, u) * smooth(1.0, .93, u) * .10
    v += .02 * noise((h, w), 2, 91) * band
    save(np.dstack([v, v, v, band]), "T_Jeep_TyreTrack")


def signs():
    """1024 x 1024: start banner on top (4:1), arrow board below left (2:1); used and weathered"""
    im = Image.new("RGB", (1024 * K, 1024 * K), (150, 146, 134))
    d = ImageDraw.Draw(im)
    sq = 32 * K
    for x in range(0, 1024 * K, sq):
        for y in (0, 256 * K - sq):
            d.rectangle((x, y, x + sq - 1, y + sq - 1), fill=(22, 22, 22) if (x // sq) % 2 else (214, 210, 196))
    d.rectangle((0, sq, 1024 * K, 256 * K - sq), fill=(176, 58, 26))
    text(d, (512 * K, 128 * K), "SPEEDSEAT PARCOURS", 80 * K, (232, 224, 204))
    d.rectangle((0, 256 * K, 512 * K, 512 * K), fill=(206, 168, 30))
    for i in range(3):
        x = (60 + 145 * i) * K
        d.polygon([(x, 290 * K), (x + 55 * K, 290 * K), (x + 125 * K, 384 * K), (x + 55 * K, 478 * K), (x, 478 * K), (x + 70 * K, 384 * K)], fill=(22, 22, 22))
    a = np.asarray(im.resize((1024, 1024), Image.LANCZOS)).astype(np.float32) / 255
    dirt = smooth(.2, 2.2, noise(1024, 30, 95) + .6 * noise(1024, 6, 96) + .5 * noise(1024, 9, 97, (4, .4)))[..., None]
    a = a * (1 - .45 * dirt) + np.array([.46, .34, .23]) * .45 * dirt
    save(a, "T_Jeep_Signs")


def extras():
    # the land around, 1024 x 256: elevation +20 (top) .. -40 degrees
    h, w = 256, 1024
    el = 20 - np.arange(h)[:, None] / h * 60
    az = np.arange(w)[None, :]
    line = lambda s, amp, seed: amp * noise((8, w), s, seed, (.1, 1))[4][None, :]      # noqa: E731
    im = np.zeros((h, w, 3), np.float32) + np.array([.30, .37, .42])
    hills = smooth(-.25, .25, 2.6 + line(60, 1.6, 101) + line(12, .25, 102) - el)
    im = im * 1 + 0
    trees = smooth(-.2, .2, 1.1 + np.abs(line(9, .9, 103)) + line(2.5, .35, 104) - el)
    ground = smooth(-.2, .2, -.1 - el)
    im = im * (1 - trees[..., None]) + np.array([.085, .125, .045]) * trees[..., None] * (1 + .25 * noise((h, w), 1.6, 105))[..., None]
    near = smooth(0, -30, el)
    g = (.38 + .05 * noise((h, w), 2.0, 106, (.5, 2.5)) + .06 * noise((h, w), 14, 107, (.4, 2)))[..., None] * np.array([1.0, .90, .52])
    g = g * (1 - .25 * near[..., None])
    im = im * (1 - ground[..., None]) + g * ground[..., None]
    save(np.dstack([im, np.maximum(hills, ground)]), "T_Jeep_Mirror")
    n = 512
    grain = noise(n, 1.2, 111, (22, 1)) * .5 + noise(n, 4, 112, (30, 1)) * .6 + noise(n, 40, 113)
    v = .60 + .055 * grain - .22 * smooth(1.5, 2.3, noise(n, 1.0, 114, (34, 1)))
    save(v[..., None] * np.array([.86, .74, .60]), "T_Jeep_Wood")
    # windscreen, u = across, top row = top; pivots as in build_jeep.py
    h, w = 256, 512
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x / w * 1.112, (1 - y / h) * .528
    d = np.ones((h, w), np.float32)
    for px in (.336, .896):
        q = np.hypot(x - px, y + .03)
        d = np.minimum(d, 1 - smooth(.09, .13, q) * smooth(.478, .452 , q + .003 * np.sin(np.arctan2(y + .03, x - px) * 60)))
        d += .30 * np.exp(-((q - .474) / .005) ** 2)
    speck = smooth(1.6, 2.6, noise((h, w), 1.1, 121))
    for k in range(26):                                                       # streaks of the worn rubber along the arcs
        rr, wd = .13 + .33 * ((k * .618) % 1), .0012 + .0022 * ((k * .377) % 1)
        for px in (.336, .896):
            q = np.hypot(x - px, y + .03)
            d += .13 * np.exp(-((q - rr) / wd) ** 2) * (d < .3)
    d = d * (.46 + .05 * noise((h, w), 12, 122) + .10 * noise((h, w), 1.0, 123)) + .30 * speck + .05
    d *= .45 + .55 * smooth(.50, .10, y)                                      # thrown up from below: thin towards the top
    d *= 1 - .85 * smooth(.20, .34, y)                                        # above the wipers nearly clean: there it stood as a grey smear before the trees
    save(np.dstack([d] * 3), "T_Jeep_Glass")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if "--wear" in sys.argv:
        wear()
        sys.exit()
    atlas()
    grunge()
    paint()
    dents()
    mud()
    cloth()
    track()
    dust()
    signs()
    extras()
    print("textures written to", OUT)
