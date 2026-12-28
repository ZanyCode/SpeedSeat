"""Shared surface textures of the village and airfield kit: two texture arrays, so that a whole building is one material.

    python Tools/make_kit_textures.py [--fetch]      # --fetch downloads the CC0 sources from Poly Haven once

Writes Tools/out/kit/K<slice>_<name>_C.png (RGB colour, A = how much the paint colour applies) and _N.png (RG normal, B roughness,
A cavity), 1024 x 1024. Content/Python/kit.py puts them into /Game/Flight/Kit/TA_Kit_C and TA_Kit_N.
Paintable surfaces are made neutral and bright, so that the colour of a part or of an instance multiplies onto them; rust, bare
wood and moss keep their own colour (A = 0). SLICES is the order in the array and is read by Tools/kitmesh.py as well.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PH = os.path.join(HERE, "..", "Downloads", "polyhaven")
OUT = os.path.join(HERE, "out", "kit")
S = 1024
# name: (Poly Haven id or None, metres covered by one tile, paintable, roughness gain)
SLICES = [("smooth", "painted_plaster_wall", 2.0, True), ("clap", "weathered_plank_siding", 2.0, True), ("plaster", "painted_plaster_wall", 3.0, True),
          ("corr", "worn_corrugated_iron", 2.0, True), ("box", "box_profile_metal_sheet", 2.0, True), ("wood", "weathered_brown_planks", 2.0, False),
          ("boards", "distressed_painted_planks", 2.0, True), ("concrete", "concrete_wall_008", 3.0, True), ("thatch", "reed_roof_04", 2.0, False),
          ("stone", "rustic_stone_wall", 2.0, False), ("block", "concrete_block_wall", 2.0, True), ("rust", "rusty_metal_02", 1.5, True),
          ("cloth", "denim_fabric_03", 0.5, True), ("signs", None, 1.0, False)]
INDEX = {s[0]: i for i, s in enumerate(SLICES)}
TILE = {s[0]: s[2] for s in SLICES}
# signs: name -> (u0, v0, u1, v1) in the "signs" slice, v up. Filled by layout() below, the same for every importer.
SIGNS = {}
_SIGN_ROWS = [  # height in px, [(name, width, text, text colour, board colour)]
    (128, [("markt", 512, "MARKT", (250, 240, 215), (30, 95, 85)), ("rum", 512, "RUM · BAR", (255, 225, 90), (150, 35, 30))]),
    (128, [("laden", 512, "KAUFLADEN", (30, 40, 70), (238, 200, 80)), ("cola", 512, "@cola", (250, 250, 245), (170, 24, 22))]),
    (128, [("platz", 1024, "FLUGPLATZ ISLA VELOCIDAD", (245, 245, 240), (28, 58, 100))]),
    (128, [("halle1", 256, "1", (40, 45, 50), None), ("halle2", 256, "2", (40, 45, 50), None), ("avgas", 512, "AVGAS 100LL", (250, 250, 250), (165, 30, 25))]),
    (128, [("schule", 512, "SCHULE", (250, 245, 230), (60, 105, 60)), ("rauch", 512, "RAUCHEN VERBOTEN", (170, 25, 20), (240, 238, 230))]),
    (128, [("rumfab", 512, "RUM DESTILLERIE", (235, 215, 170), (70, 45, 30)), ("hotel", 512, "HOTEL MIRAMAR", (250, 245, 235), (35, 120, 130))]),
    (128, [("tanke", 512, "TANKSTELLE", (250, 250, 250), (20, 110, 80)), ("zapf", 256, "@zapf", (30, 30, 30), (225, 226, 220)), ("eis", 256, "@eis", (245, 245, 245), (60, 150, 190))]),
    (128, [("reg", 256, "IV-172", (30, 40, 60), None), ("reg2", 256, "IV-SPD", (110, 20, 20), None), ("office", 512, "BÜRO · FLUGLEITUNG", (245, 245, 240), (40, 60, 85))]),
]


def layout():
    y = 0
    for h, row in _SIGN_ROWS:
        x = 0
        for name, w, *_ in row:
            SIGNS[name] = ((x + 3) / S, 1 - (y + h - 3) / S, (x + w - 3) / S, 1 - (y + 3) / S)
            x += w
        y += h


layout()


def picture(Image, ImageDraw, ImageFont, what, w, h):
    """printed pictures: front of the drinks machine (lies on its side), display of the petrol pump, ice cream poster"""
    k = 4
    W, H = w * k, h * k
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    font = lambda s, f="ariblk.ttf": ImageFont.truetype(f, s * k)      # noqa: E731
    if what == "cola":
        for x in range(W):
            t = x / W
            d.line((x, 0, x, H), fill=(int(196 - 70 * t), int(26 - 12 * t), int(24 - 6 * t)))
        for o, c in ((0, (250, 236, 205)), (15, (244, 178, 40))):      # a wave from end to end
            q = [(x, H * 0.80 + o * k + math.sin(x / W * 7.0 + 0.6) * 11 * k) for x in range(0, W + 1, 8)]
            d.line(q, fill=c, width=(9 if o == 0 else 4) * k)
        f = font(66)
        d.text((22 * k + 3 * k, 8 * k + 3 * k), "ISLA COLA", font=f, fill=(90, 8, 8))
        d.text((22 * k, 8 * k), "ISLA COLA", font=f, fill=(252, 246, 232))
        r = np_random(5)
        for _ in range(70):                                            # drops on the cold surface
            x, y, s = r.uniform(0, W), r.uniform(0, H), r.uniform(1.0, 3.2) * k
            d.ellipse((x, y, x + s * 1.5, y + s), fill=(222, 92, 80))
            d.ellipse((x + s * 0.3, y + s * 0.2, x + s * 0.8, y + s * 0.5), fill=(255, 225, 215))
    elif what == "zapf":
        d.rectangle((0, 0, W, H), fill=(222, 222, 214))
        for i, (a, b) in enumerate((("LITER", "0 3 7 , 4"), ("BETRAG", "0 5 2 , 1"))):
            y = (8 + i * 42) * k
            d.rectangle((84 * k, y, 246 * k, y + 36 * k), fill=(16, 18, 18))
            for j in range(5):
                d.rectangle(((90 + j * 31) * k, y + 4 * k, (115 + j * 31) * k, y + 32 * k), fill=(38, 40, 40) if j < 4 else (150, 28, 22))
                d.text(((95 + j * 31) * k, y + 2 * k), b.replace(" ", "").replace(",", "")[j % 4], font=font(24, "arialbd.ttf"), fill=(240, 240, 232))
            d.text((8 * k, y + 9 * k), a, font=font(16, "arialbd.ttf"), fill=(30, 34, 36))
        d.rectangle((0, 94 * k, W, H), fill=(165, 30, 25))
        d.text((44 * k, 95 * k), "BENZIN 95", font=font(26, "arialbd.ttf"), fill=(250, 248, 238))
    else:
        for y in range(H):
            t = y / H
            d.line((0, y, W, y), fill=(int(70 + 120 * t), int(165 + 40 * t), int(200 + 15 * t)))
        d.text((12 * k, 6 * k), "EIS", font=font(58), fill=(255, 252, 240))
        d.text((14 * k, 84 * k), "kalt & frisch", font=font(20, "arialbd.ttf"), fill=(20, 60, 90))
        for i, c in enumerate(((235, 120, 60), (245, 235, 205), (190, 60, 90))):
            x = (160 + i * 32) * k
            d.rounded_rectangle((x, 14 * k, x + 24 * k, 82 * k), 11 * k, fill=c)
            d.rectangle((x + 4 * k, 22 * k, x + 7 * k, 72 * k), fill=tuple(min(255, v + 30) for v in c))
            d.rectangle((x + 9 * k, 82 * k, x + 15 * k, 108 * k), fill=(214, 178, 120))
    return im.resize((w, h), Image.LANCZOS)


def np_random(seed):
    import random
    return random.Random(seed)


def fetch():
    import urllib.request
    ua = {"User-Agent": "speedseat-flight-asset-fetch"}
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=ua), timeout=120).read()      # noqa: E731
    for tid in sorted({s[1] for s in SLICES if s[1]} | {"concrete_floor_worn_001", "sandy_gravel", "dirt", "dry_mud_field_001", "worn_asphalt", "gravelly_sand", "raked_dirt"}):
        files = json.loads(get(f"https://api.polyhaven.com/files/{tid}"))
        for key, name in (("Diffuse", "diff"), ("nor_gl", "nor_gl"), ("arm", "arm")):
            if key not in files:
                print("no", key, "for", tid)
                continue
            path = os.path.join(PH, tid, f"{tid}_{name}_2k.jpg")
            if not os.path.exists(path):
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, "wb").write(get(files[key]["2k"]["jpg"]["url"]))
        print("texture", tid, flush=True)


def _normal(np, h, m_per_px):
    """normal (OpenGL, green up) of a height map in metres"""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * m_per_px)
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * m_per_px)
    v = np.dstack([-dx, dy, np.ones_like(h)])
    return v / np.linalg.norm(v, axis=2, keepdims=True) * 0.5 + 0.5


def clapboard(np, S, noise, blur, wood, _src):
    """14 flat overlapping boards of 14 cm: each one leans over the next lower one; joints, nails, worn paint. Rows run down the wall."""
    g = np.random.default_rng(21)
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    n_b = 14
    wav = (noise(6, 41) - 0.5) * 3.0
    v = ((y + wav) / S * n_b) % n_b
    b, f = v.astype(int) % n_b, v % 1.0                              # f: 0 upper edge (under the board above) .. 1 lower edge
    h = 0.004 + 0.011 * f                                            # the lower edge stands 1.5 cm proud
    tone = 1.0 + (g.random(n_b)[b] - 0.5) * 0.10
    shade = 1.0 - 0.50 * np.exp(-f / 0.055) - 0.16 * np.exp(-f / 0.22)                # shadow below the edge of the board above
    edge = np.clip((f - 0.965) / 0.02, 0, 1)
    grain = blur(noise(256, 42) * 0.5 + noise(128, 43) * 0.5, 0.6)
    grain = np.asarray([np.roll(grain[(i * 3) % S], 37 * (i // 73)) for i in range(S)], np.float32)           # fine lines along the board
    gl = blur(np.repeat(grain[:, ::4], 4, 1)[:, :S], 0.7) - 0.5
    lum = np.clip(tone * shade * (1 + gl * 0.10) * (0.92 + 0.16 * noise(5, 44)), 0, 1.15) * 0.82
    nail = np.zeros((S, S), np.float32)
    for k in range(n_b):
        off = int(g.random() * S)
        row = int((k + 0.99) * S / n_b)
        for q in range(2):                                           # butt joints, two in 2 m on every second board
            if k % 2 == q % 2 or q == 0:
                jx = (off + q * S // 2) % S
                m = (np.abs((x - jx + S / 2) % S - S / 2) < 1.2) & (b == k)
                lum[m] *= 0.45
                h[m] -= 0.004
        for q in range(4):
            nx = (off + 10 + q * S // 4) % S
            d2 = ((x - nx + S / 2) % S - S / 2) ** 2 + ((y - (row - 16)) % S) ** 2
            nail = np.maximum(nail, np.exp(-d2 / 5.0))
            nail = np.maximum(nail, 0.55 * np.exp(-(((x - nx + S / 2) % S - S / 2) ** 2) / 5.0) * np.clip(1 - ((y - (row - 16)) % S) / 26, 0, 1) * ((y - (row - 16)) % S < 26))
    worn = noise(200, 45) * 0.30 + noise(60, 48) * 0.32 + noise(22, 46) * 0.20 + noise(7, 47) * 0.35 + 0.20 * np.exp(-(1 - f) / 0.10)
    worn = np.clip((worn - 0.90) / 0.05, 0, 1)
    worn = blur(worn, 0.7)
    grey = wood.mean(2, keepdims=True) * np.array([3.6, 3.35, 3.0]) * shade[..., None]
    col = lum[..., None] * np.array([1.0, 0.995, 0.98])
    col = col * (1 - worn[..., None]) + np.clip(grey, 0, 0.6) * worn[..., None]
    col = col * (1 - 0.65 * nail[..., None]) + np.array([0.16, 0.085, 0.05]) * 0.65 * nail[..., None]
    mask = np.clip(1 - worn - 0.8 * nail, 0, 1)
    nrm = _normal(np, h + gl * 0.0009 - worn * 0.0007, 2.0 / S)
    return col, mask, nrm, 0.58 + 0.24 * worn + gl * 0.2, np.clip(1 - 0.55 * np.exp(-f / 0.10) - edge * 0.05, 0, 1)


def corrugated(np, S, noise, blur, _wood, _src):
    """zinc sheets, 25 ribs in 2 m, sheets of 1 m laid over each other at the side and every 2 m at the end; screws with rust runs"""
    g = np.random.default_rng(22)
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    ribs = 25
    u = x / S * ribs
    wave = 0.5 + 0.5 * np.cos(2 * np.pi * u)
    h = wave * 0.017
    half = S // 2
    sheet = (x // half).astype(int) % 2
    lapx = (x % half)
    side = np.exp(-lapx / 3.0)                                       # edge of the upper sheet with its shadow
    h += 0.0016 * (lapx < 40)
    lap = (y - S * (0.08 + 0.05 * sheet)) % S                         # distance below the end of the sheet above
    h += 0.0016 * (lap > S - 160)
    under = np.exp(-lap / 6.0)
    lum = (0.62 + 0.24 * wave ** 0.8) * (1 - 0.42 * side) * (1 - 0.62 * under)
    lum *= (1.0 + (np.array([0.5, 0.62])[sheet] - 0.56) * 0.9) * (0.90 + 0.20 * noise(6, 51))
    rust = np.zeros((S, S), np.float32)
    head = np.zeros((S, S), np.float32)
    for r in range(4):
        sy = (int(S * (0.04 + r * 0.25))) % S
        for k in range(0, ribs, 3):
            sx = (k / ribs * S) % S
            dx, dy = (x - sx + S / 2) % S - S / 2, (y - sy) % S
            d2 = dx ** 2 + ((y - sy + S / 2) % S - S / 2) ** 2
            head = np.maximum(head, np.exp(-d2 / 14.0))
            L, a = 30 + 190 * g.random() ** 2, 0.25 + 0.75 * g.random()
            rust = np.maximum(rust, a * np.exp(-dx ** 2 / (10 + 0.05 * dy)) * np.clip(1 - dy / L, 0, 1))
            rust = np.maximum(rust, 0.8 * a * np.exp(-d2 / 60.0))
    streak = blur(noise(180, 52), 0.5) * 0.4 + noise(40, 53) * 0.3 + noise(9, 54) * 0.5
    rust = np.maximum(rust, np.clip((streak - 0.70) / 0.10, 0, 1) * np.clip(1 - lap / (S * 0.42), 0, 1) ** 1.4 * 0.95)        # rust starts below the overlap
    rust = np.maximum(rust, np.clip((streak - 0.80) / 0.08, 0, 1) * 0.6)
    rust = np.clip(blur(rust, 0.6), 0, 1)
    tone = (0.75 + 0.5 * noise(90, 55))[..., None]
    col = (lum * (1 - 0.9 * np.clip(rust * 2.2, 0, 1) * (rust < 0.99)))[..., None] * np.array([1.0, 1.0, 0.99]) * (1 - rust[..., None]) + np.array([0.250, 0.092, 0.034]) * tone * (0.55 + 0.6 * wave[..., None]) * rust[..., None]
    col = col * (1 - 0.5 * head[..., None])
    nrm = _normal(np, blur(h, 0.8) + head * 0.004, 2.0 / S)
    return col, 1 - np.clip((rust - 0.35) / 0.4, 0, 1), nrm, 0.42 + 0.42 * rust + 0.10 * noise(12, 56), np.clip(1 - 0.5 * under - 0.25 * side - 0.25 * (1 - wave), 0, 1)


def stained(np, S, noise, blur, _wood, src):
    """the scanned concrete with water runs, dark damp blots and chipped spots"""
    col, mask, n, rough, cav = src
    run = blur(np.repeat(noise(24, 61)[:1], S, 0), 5.0) * 0.45 + noise(8, 62) * 0.75
    dark = np.clip((run - 0.62) / 0.45, 0, 1) * 0.20 + np.clip((noise(11, 63) * 0.7 + noise(48, 64) * 0.3 - 0.55) / 0.25, 0, 1) * 0.22
    col = col * (1 - dark[..., None] * np.array([0.85, 0.95, 1.05])) * (0.90 + 0.2 * noise(4, 65))[..., None]
    return col, mask, n, np.clip(rough + dark * 0.15, 0, 1), cav


def main():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from scipy import ndimage
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(5)

    def load(tid, k, mode="RGB"):
        p = os.path.join(PH, tid, f"{tid}_{k}_2k.jpg")
        return np.asarray(Image.open(p).convert(mode).resize((S, S), Image.LANCZOS), np.float32) / 255.0

    def noise(cells, seed):
        g = np.random.default_rng(seed).random((cells, cells))
        return ndimage.zoom(np.pad(g, 4, mode="wrap"), S / cells, order=3)[int(4 * S / cells):int(4 * S / cells) + S, int(4 * S / cells):int(4 * S / cells) + S]

    blur = lambda a, s: ndimage.gaussian_filter(a, (s, s, 0) if a.ndim == 3 else s, mode="wrap")      # noqa: E731
    lin = lambda a: a ** 2.2      # noqa: E731
    for i, (name, tid, _, paint) in enumerate(SLICES):
        mask = np.ones((S, S), np.float32) if paint else np.zeros((S, S), np.float32)
        if tid:
            c, n, arm = load(tid, "diff"), load(tid, "nor_gl"), load(tid, "arm")
            rough, cav = arm[..., 1], arm[..., 0]
            if paint:
                lum = lin(c).mean(2)
                sat = c.max(2) - c.min(2)
                rel = lum / np.maximum(blur(lum, 90), 1e-3)            # local contrast without the large blotches
                rel = np.clip(rel, 0.25, 1.9)
                own = np.zeros((S, S), np.float32)
                if name in ("corr", "rust", "boards"):                 # rust and bare wood keep their colour
                    warm = c[..., 0] - c[..., 2]
                    lo, hi = {"corr": (0.07, 0.17), "rust": (0.16, 0.36), "boards": (0.10, 0.22)}[name]
                    own = np.clip((warm - lo) / (hi - lo), 0, 1)
                    own = blur(own, 0.8)
                base = np.clip(0.80 * rel ** (0.9 if name in ("clap", "boards", "block") else 0.6), 0.04, 1.0)
                g = base[..., None] * np.array([1.0, 0.995, 0.98])
                keep = np.clip(lin(c) * (1.25 if name != "boards" else 1.0), 0, 1)
                col = g * (1 - own[..., None]) + keep * own[..., None]
                mask = 1 - own
                if name == "smooth":
                    col = 0.86 + (col - 0.80) * 0.35
                    n = np.dstack([0.5 + (n[..., 0] - 0.5) * 0.35, 0.5 + (n[..., 1] - 0.5) * 0.35, n[..., 2]])
                    rough = 0.45 + (rough - rough.mean()) * 0.5
                if name == "rust":                                     # brown, not orange
                    col = np.where(own[..., None] > 0, col * (1 - own[..., None]) + own[..., None] * col * np.array([0.42, 0.36, 0.45]), col)
                if name in ("corr", "box"):
                    rough = np.clip(rough * 0.6 + 0.28, 0.3, 0.9)
                if name == "plaster":
                    rough = np.clip(rough * 0.3 + 0.62, 0, 1)
                del sat
            else:
                col = lin(c)
                gain = {"wood": 1.5, "thatch": 1.35, "stone": 1.5}[name]
                col = np.clip(col * gain, 0, 1)
                if name == "thatch":                                   # without the ridge at the top of the picture; seam faded
                    k0, f_ = int(S * 0.07), 90
                    w_ = np.clip(np.arange(S - k0) / f_, 0, 1)[:, None, None]
                    def cut(a):
                        a = a[k0:] if a.ndim == 3 else a[k0:, :, None]
                        a = a * w_ + np.roll(a, f_, 0)[::1] * (1 - w_)
                        return ndimage.zoom(a, (S / a.shape[0], 1, 1), order=1)
                    col, n, rough, cav = cut(col), cut(n), cut(rough)[..., 0], cut(cav)[..., 0]
                if name == "wood":                                     # sun-bleached: less red
                    g = col.mean(2, keepdims=True)
                    col = col * 0.45 + g * np.array([1.06, 1.0, 0.92]) * 0.55
        else:
            im = Image.new("RGBA", (S, S), (200, 200, 200, 255))
            d = ImageDraw.Draw(im)
            y = 0
            for h, row in _SIGN_ROWS:
                x = 0
                for nm, w, text, fg, bg in row:
                    if text[0] == "@":
                        im.paste(picture(Image, ImageDraw, ImageFont, text[1:], w, h), (x, y))
                        x += w
                        continue
                    d.rectangle((x, y, x + w - 1, y + h - 1), fill=bg or (228, 229, 226))
                    if bg:
                        d.rectangle((x + 8, y + 8, x + w - 9, y + h - 9), outline=fg, width=3)
                    size = h - 30
                    while True:
                        f = ImageFont.truetype("arialbd.ttf", size)
                        bb = d.textbbox((0, 0), text, font=f)
                        if bb[2] - bb[0] < w - 44 or size < 16:
                            break
                        size -= 2
                    d.text((x + (w - bb[2] - bb[0]) / 2, y + (h - bb[3] - bb[1]) / 2), text, font=f, fill=fg)
                    x += w
                y += h
            a = np.asarray(im.convert("RGB"), np.float32) / 255.0
            wear = np.clip((noise(64, 3) * 0.55 + noise(9, 4) * 0.6) - 0.78, 0, 1) * 3.0      # chipped paint
            col = lin(a) * (1 - 0.8 * np.clip(wear, 0, 1)[..., None]) + np.array([0.30, 0.25, 0.19]) * 0.8 * np.clip(wear, 0, 1)[..., None]
            col *= (0.82 + 0.25 * noise(7, 8))[..., None]
            n = np.dstack([np.full((S, S), 0.5)] * 2 + [np.ones((S, S))])
            rough, cav = np.full((S, S), 0.6), np.ones((S, S))
        made = {"clap": clapboard, "corr": corrugated, "concrete": stained}.get(name)
        if made:
            col, mask, n, rough, cav = made(np, S, noise, blur, lin(load("weathered_brown_planks", "diff")), (col, mask, n, rough, cav))
        srgb = np.clip(col, 0, 1) ** (1 / 2.2)
        c8 = np.dstack([srgb, np.clip(mask, 0, 1)])
        n8 = np.dstack([n[..., 0], 1 - n[..., 1], np.clip(rough, 0.05, 1), np.clip(cav, 0, 1)])      # green flipped: Unreal reads DirectX normals
        Image.fromarray((c8 * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"K{i:02d}_{name}_C.png"))
        Image.fromarray((n8 * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"K{i:02d}_{name}_N.png"))
        print(i, name, "mean colour", np.round(col.reshape(-1, 3).mean(0), 2), "paint", round(float(mask.mean()), 2), "rough", round(float(rough.mean()), 2))
    del rng
    grounds()


# surfaces of the ground decals, the apron and the runway (TA_Ground_C / _N): name, source, metres per tile, mean colour (linear)
GROUNDS = [("sand", "sandy_gravel", 2.2, (0.36, 0.29, 0.205)), ("asphalt", "worn_asphalt", 3.0, (0.085, 0.083, 0.080)), ("earth", "dirt", 2.2, (0.235, 0.165, 0.108)),
           ("field", "raked_dirt", 2.6, (0.130, 0.078, 0.048)), ("gravel", "gravelly_sand", 1.8, (0.285, 0.250, 0.200)), ("slab", "concrete_floor_worn_001", 3.0, (0.300, 0.290, 0.265))]


def grounds():
    """G<slice>_<name>_C.png: colour, A = height for blending; _N.png: normal, roughness, cavity"""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    load = lambda tid, k: np.asarray(Image.open(os.path.join(PH, tid, f"{tid}_{k}_2k.jpg")).convert("RGB").resize((S, S), Image.LANCZOS), np.float32) / 255.0      # noqa: E731
    for i, (name, tid, _tile, mean) in enumerate(GROUNDS):
        c, n, arm = load(tid, "diff") ** 2.2, load(tid, "nor_gl"), load(tid, "arm")
        low = np.dstack([ndimage.gaussian_filter(c[..., k], 110, mode="wrap") for k in range(3)])
        c = c / np.maximum(low, 1e-3)                               # no large blotches: they show the tiling from the air
        g = c.mean(2, keepdims=True)
        c = (c * 0.7 + g * 0.3) * np.array(mean, np.float32)
        lum = g[..., 0]
        h = np.clip((ndimage.gaussian_filter(lum, 1.5, mode="wrap") - 1.0) * 0.9 + 0.5, 0, 1)
        c8 = np.dstack([np.clip(c, 0, 1) ** (1 / 2.2), h])
        n8 = np.dstack([n[..., 0], 1 - n[..., 1], np.clip(arm[..., 1], 0.3, 1), arm[..., 0]])
        Image.fromarray((c8 * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"G{i:02d}_{name}_C.png"))
        Image.fromarray((n8 * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"G{i:02d}_{name}_N.png"))
        print("ground", i, name, np.round(c.reshape(-1, 3).mean(0), 3))

    # numbers of the runway, up = away from the landing end
    from PIL import ImageDraw, ImageFont
    im = Image.new("L", (512, 256), 0)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype("arialbd.ttf", 250)
    for i, s in enumerate(("03", "21")):
        bb = d.textbbox((0, 0), s, font=f)
        g = Image.new("L", (bb[2] - bb[0], bb[3] - bb[1]), 0)
        ImageDraw.Draw(g).text((-bb[0], -bb[1]), s, font=f, fill=255)
        im.paste(g.resize((190, 240), Image.LANCZOS), (i * 256 + 33, 8))
    im.save(os.path.join(OUT, "..", "textures", "T_RunwayNumbers.png"))


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        fetch()
    main() if "--grounds" not in sys.argv else grounds()
