"""Cockpit textures for the Eurofighter: three displays (still pictures; the game draws live values over them), the moving map
and the cockpit atlas (colour, normal, occlusion/roughness/metal/glow) with every panel's print and the surface patterns.
Panels, switches and places come from eurofighter_layout.py. Run: python Tools/make_eurofighter_panel.py [out_dir]"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eurofighter_layout as L  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "eurofighter")
os.makedirs(OUT, exist_ok=True)
N = 1024
F = lambda s: ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", s)
G, C, W, Y, D = (70, 235, 110), (70, 200, 235), (225, 230, 232), (240, 205, 70), (60, 72, 78)


def page(title):
    im = Image.new("RGB", (N, N), (5, 9, 12))
    d = ImageDraw.Draw(im)
    d.text((N / 2, 40), title, font=F(40), fill=C, anchor="mm")
    return im, d


def frame(d, keys):
    for i, k in enumerate(keys):
        x = 130 + i * (N - 260) / (len(keys) - 1)
        d.rounded_rectangle([x - 74, N - 68, x + 74, N - 18], 8, outline=D, width=3)
        d.text((x, N - 43), k, font=F(30), fill=W, anchor="mm")


# left: attitude
im, d = page("FLUGLAGE")
cx, cy, r = N // 2, N // 2, 370
ball = Image.new("RGB", (2 * r, 2 * r), (28, 92, 150))
b = ImageDraw.Draw(ball)
b.rectangle([0, r, 2 * r, 2 * r], fill=(96, 66, 36))
b.line([0, r, 2 * r, r], fill=W, width=6)
for k in range(-6, 7):
    if k:
        y = r - k * 52
        w = 120 if k % 2 == 0 else 60
        b.line([r - w, y, r + w, y], fill=W, width=4)
        if k % 2 == 0:
            b.text((r + w + 34, y), str(abs(k) * 5), font=F(30), fill=W, anchor="mm")
m = Image.new("L", ball.size, 0)
ImageDraw.Draw(m).ellipse([0, 0, 2 * r - 1, 2 * r - 1], fill=255)
im.paste(ball, (cx - r, cy - r), m)
d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=W, width=5)
for a in (-60, -45, -30, -20, -10, 0, 10, 20, 30, 45, 60):
    s, c = math.sin(math.radians(a)), -math.cos(math.radians(a))
    q = 34 if a % 30 == 0 else 20
    d.line([cx + s * r, cy + c * r, cx + s * (r + q), cy + c * (r + q)], fill=W, width=5)
d.line([cx - 170, cy, cx - 60, cy, cx - 30, cy + 34, cx, cy, cx + 30, cy + 34, cx + 60, cy, cx + 170, cy], fill=Y, width=10)
frame(d, ["ATT", "NAV", "WPT", "ILS", "STEU"])
im.save(os.path.join(OUT, "T_Ef_MfdL.png"))

# centre: map
im, d = page("KARTE")
isl = [(300, 360), (380, 270), (520, 240), (650, 290), (740, 400), (770, 540), (700, 680), (590, 760), (430, 770), (320, 690), (260, 560), (255, 450)]
d.polygon(isl, fill=(34, 62, 40), outline=(120, 150, 110))
d.polygon([(450, 420), (530, 380), (610, 430), (600, 530), (510, 560), (440, 510)], fill=(58, 84, 52))
for rr in (150, 300, 440):
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=D, width=3)
for a in range(0, 360, 30):
    s, c = math.sin(math.radians(a)), -math.cos(math.radians(a))
    d.line([cx + s * 420, cy + c * 420, cx + s * 440, cy + c * 440], fill=W, width=4)
    d.text((cx + s * 392, cy + c * 392), {0: "N", 90: "O", 180: "S", 270: "W"}.get(a, str(a // 10)), font=F(32), fill=W, anchor="mm")
d.line([330, 640, 440, 700], fill=W, width=12)
d.polygon([(cx, cy - 34), (cx + 24, cy + 28), (cx, cy + 12), (cx - 24, cy + 28)], fill=Y)
frame(d, ["2 KM", "5 KM", "10 KM", "NORD", "KURS"])
im.save(os.path.join(OUT, "T_Ef_MfdC.png"))

# right: engines and systems
im, d = page("TRIEBWERK")
for i, x in enumerate((290, 734)):
    d.text((x, 118), ("LINKS", "RECHTS")[i], font=F(36), fill=W, anchor="mm")
    d.arc([x - 150, 150, x + 150, 450], 135, 45, fill=D, width=20)
    d.arc([x - 150, 150, x + 150, 450], 135, 300, fill=G, width=20)
    d.text((x, 300), "72", font=F(92), fill=G, anchor="mm")
    d.text((x, 370), "% N", font=F(32), fill=W, anchor="mm")
    d.text((x, 510), "TGT 610", font=F(44), fill=G, anchor="mm")
d.line([80, 570, N - 80, 570], fill=D, width=3)
d.text((110, 625), "KRAFTSTOFF", font=F(38), fill=W, anchor="lm")
d.text((N - 110, 625), "4300 KG", font=F(44), fill=G, anchor="rm")
d.rectangle([110, 665, N - 110, 700], outline=D, width=3)
d.rectangle([113, 668, 113 + (N - 226) * 0.86, 697], fill=G)
for i, (k, v) in enumerate((("FAHRWERK", "AUS"), ("BREMSKLAPPE", "EIN"), ("NACHBRENNER", "AUS"))):
    d.text((110, 755 + i * 56), k, font=F(38), fill=W, anchor="lm")
    d.text((N - 110, 755 + i * 56), v, font=F(40), fill=G, anchor="rm")
frame(d, ["ENG", "FUEL", "HYD", "ELEK", "CHK"])
im.save(os.path.join(OUT, "T_Ef_MfdR.png"))

# ------------------------------------------------------------------ cockpit atlas ---
A = L.ATLAS
rng = np.random.default_rng(11)


def noise(h, w, lo, hi, seed=0):
    """repeating noise with waves between lo and hi pixels, mean 0, spread 1"""
    f = np.fft.rfft2(np.random.default_rng(seed).standard_normal((h, w)))
    r = np.hypot(np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None, :])
    f *= np.exp(-(r * lo) ** 2 * 2) * (1 - np.exp(-(r * hi) ** 2 * 2))
    n = np.fft.irfft2(f, s=(h, w))
    return n / (n.std() + 1e-9)


IM = {"c": Image.new("RGB", (A, A), (60, 62, 64)), "h": Image.new("L", (A, A), 128), "r": Image.new("L", (A, A), 150),
      "m": Image.new("L", (A, A), 0), "e": Image.new("L", (A, A), 0)}
DR = {n: ImageDraw.Draw(v) for n, v in IM.items()}
PRINT, DIM, GLASS = (232, 234, 228), (196, 200, 196), (8, 11, 12)
FNT = {}


def fnt(px):
    px = max(6, int(round(px)))
    if px not in FNT:
        FNT[px] = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", px)
        FNT[px].set_variation_by_axes([600, 88])
    return FNT[px]


class Pan:
    """drawing in the metres of one panel"""

    def __init__(s, name):
        s.n = name
        s.x, s.y, s.w, s.h = L.REG[name]
        s.k = s.w / L.SIZE[name][0]
        s.ox, s.oy = L.ORIGIN[name]

    def p(s, x, y):
        return s.x + (x - s.ox) * s.k, s.y + s.h - (y - s.oy) * s.k

    def box(s, x0, y0, x1, y1):
        a, b = s.p(x0, y1), s.p(x1, y0)
        return [a[0], a[1], b[0], b[1]]

    def rect(s, ch, b, fill, r=0.0, outline=None, w=0):
        DR[ch].rounded_rectangle(s.box(*b), r * s.k, fill=fill, outline=outline, width=w)

    def text(s, x, y, t, h, fill=PRINT, anchor="mm", lit=170, raised=True):
        f = fnt(h * s.k * 1.36)
        q = s.p(x, y)
        DR["c"].text(q, t, font=f, fill=fill, anchor=anchor)
        if lit:
            DR["e"].text(q, t, font=f, fill=lit, anchor=anchor)
        if raised:
            DR["h"].text(q, t, font=f, fill=133, anchor=anchor)

    def fit(s, t, h, width):
        """height of the letters, smaller if the word would get wider than width"""
        return min(h, h * width * s.k / max(1, DR["c"].textlength(t, font=fnt(h * s.k * 1.36))))

    def disc(s, ch, x, y, r, fill, outline=None, w=1):
        q = s.p(x, y)
        DR[ch].ellipse([q[0] - r * s.k, q[1] - r * s.k, q[0] + r * s.k, q[1] + r * s.k], fill=fill, outline=outline, width=w)

    def line(s, ch, pts, fill, w):
        DR[ch].line([s.p(*q) for q in pts], fill=fill, width=max(1, round(w * s.k)), joint="curve")


def screw(P, x, y, r=0.0026):
    P.disc("h", x, y, r * 1.35, 112)
    P.disc("h", x, y, r, 136)
    P.disc("c", x, y, r * 1.35, (24, 25, 26))
    P.disc("c", x, y, r, (112, 114, 114))
    P.disc("m", x, y, r, 215)
    P.disc("r", x, y, r, 95)
    a = rng.uniform(0, math.pi)
    d = (math.cos(a) * r * 0.8, math.sin(a) * r * 0.8)
    for ch, col in (("c", (20, 20, 20)), ("h", 100)):
        P.line(ch, [(x - d[0], y - d[1]), (x + d[0], y + d[1])], col, 0.0007)


ROW = {"off": ((26, 27, 25), (164, 158, 124), 0), "green": ((22, 74, 34), (170, 255, 176), 235), "amber": ((120, 78, 12), (255, 214, 120), 235)}


def draw_item(P, kind, x, y, tx):
    small = 0.82 if P.n in ("cl", "cr") else 1.0      # the consoles lie next to the pilot, their print is finer
    if kind == "T":
        P.disc("c", x, y, 0.0062, (34, 35, 36))
        P.disc("h", x, y, 0.0062, 120)
        # on the upright panels the pilot looks down over the switch: the name stands above it, on the consoles below
        s = 1 if P.n in ("mp", "ped") else -1
        P.text(x, y + s * (0.0162 if small == 1 else 0.0138), tx[0], P.fit(tx[0], 0.0064 * small, 0.0355 if small == 1 else 0.0235))
        P.text(x, y - (s * 0.0142 if small == 1 else 0.0205), tx[1], P.fit(tx[1], 0.0046 if small == 1 else 0.0040, 0.032 if small == 1 else 0.022), DIM, lit=110)      # on the consoles both words lie in front of the lever
    elif kind == "G":
        P.rect("c", (x - 0.0095, y - 0.012, x + 0.0095, y + 0.012), (150, 120, 22), 0.001)
        px_, py_, qx, qy = [int(v) for v in P.box(x - 0.0095, y - 0.012, x + 0.0095, y + 0.012)]
        t = Image.new("RGB", (qx - px_, qy - py_), (176, 140, 26))
        d_ = ImageDraw.Draw(t)
        for i in range(-60, 120, 11):
            d_.polygon([(i, 0), (i + 5.5, 0), (i + 5.5 - t.height, t.height), (i - t.height, t.height)], fill=(18, 18, 18))
        IM["c"].paste(t, (px_, py_))
        s = 1 if P.n in ("mp", "ped") else -1
        P.text(x, y + s * (0.0205 if small == 1 else 0.0185), tx[0], P.fit(tx[0], 0.0064 * small, 0.042 * small))
        P.text(x, y - s * 0.0180, tx[1], P.fit(tx[1], 0.0042, 0.034), DIM, lit=110)
    elif kind == "K":
        r = 0.0125
        P.disc("c", x, y, r * 0.86, (30, 31, 32))
        n = tx[1]
        for i in range(n):
            a = math.radians(-135 + 270 * i / (n - 1))
            c, s_ = math.sin(a), math.cos(a)
            for ch, col in (("c", PRINT), ("e", 170)):
                P.line(ch, [(x + c * r * 1.02, y + s_ * r * 1.02), (x + c * r * 1.28, y + s_ * r * 1.28)], col, 0.0008)
        P.text(x, y + (0.0205 if P.n in ("mp", "ped") else -0.0205), tx[0], P.fit(tx[0], (0.0064 if P.n != "hud" else 0.0046) * small, 0.042 * small))
    elif kind == "P":
        a = 0.0095
        P.rect("c", (x - a - 0.0012, y - a - 0.0012, x + a + 0.0012, y + a + 0.0012), (12, 13, 13), 0.0015)
        P.rect("h", (x - a - 0.0012, y - a - 0.0012, x + a + 0.0012, y + a + 0.0012), 108, 0.0015)
        P.rect("c", (x - a, y - a, x + a, y + a), (50, 52, 53), 0.0012)
        P.rect("h", (x - a, y - a, x + a, y + a), 130, 0.0012)
        P.rect("r", (x - a, y - a, x + a, y + a), 120, 0.0012)
        rows_ = tx[0].split(" ")
        h_ = 0.0046 if len(tx[0]) <= 2 else 0.0044 if max(map(len, rows_)) <= 4 else 0.0036
        for i, t in enumerate(rows_):
            P.text(x, y + ((len(rows_) - 1) / 2 - i) * h_ * 1.35 + (0.0012 if tx[1] else 0), t, P.fit(t, 0.0052, 0.0175))
        if tx[1]:
            P.rect("c", (x - a * 0.5, y - a * 0.72, x + a * 0.5, y - a * 0.56), (110, 235, 120))
            P.rect("e", (x - a * 0.5, y - a * 0.72, x + a * 0.5, y - a * 0.56), 255)
    elif kind == "C":
        w_ = 0.0225 if P.n == "mp" and len(tx[0]) > 1 else 0.0185 if P.n not in ("mp", "lamp") else 0.0085
        bg, fg, e = ROW[tx[1]]
        P.rect("c", (x - w_, y - 0.0088, x + w_, y + 0.0088), (10, 10, 10), 0.0012)
        P.rect("h", (x - w_, y - 0.0088, x + w_, y + 0.0088), 116, 0.0012)
        P.rect("c", (x - w_ + 0.001, y - 0.0078, x + w_ - 0.001, y + 0.0078), bg, 0.0008)
        P.rect("r", (x - w_ + 0.001, y - 0.0078, x + w_ - 0.001, y + 0.0078), 60, 0.0008)
        P.text(x, y, tx[0], P.fit(tx[0], 0.0066 if len(tx[0]) > 1 else 0.0056, w_ * 1.72), fg, lit=e, raised=False)
        if e:
            P.rect("e", (x - w_ + 0.001, y - 0.0078, x + w_ - 0.001, y + 0.0078), 60, 0.0008)
            P.text(x, y, tx[0], P.fit(tx[0], 0.0066 if len(tx[0]) > 1 else 0.0056, w_ * 1.72), fg, lit=e, raised=False)
    elif kind == "D":
        w_ = tx[1] / 2
        P.rect("c", (x - w_ - 0.003, y - 0.0125, x + w_ + 0.003, y + 0.0125), (16, 17, 18), 0.002)
        P.rect("h", (x - w_ - 0.003, y - 0.0125, x + w_ + 0.003, y + 0.0125), 142, 0.002)
        P.rect("c", (x - w_, y - 0.0095, x + w_, y + 0.0095), GLASS, 0.001)
        P.rect("h", (x - w_, y - 0.0095, x + w_, y + 0.0095), 118, 0.001)
        P.rect("r", (x - w_, y - 0.0095, x + w_, y + 0.0095), 40, 0.001)
        P.text(x, y, tx[0], 0.0098 if tx[1] < 0.1 else 0.0092, (112, 232, 128), lit=255, raised=False)
    elif kind == "S":
        P.disc("h", x, y, 0.0078, 122)
        P.disc("c", x, y, 0.0078, (30, 31, 31))
        P.text(x, y - 0.0125, tx[0], 0.0044)
    elif kind == "W":                              # thumb wheel in its window
        P.rect("c", (x - 0.0075, y - 0.0125, x + 0.0075, y + 0.0125), (12, 13, 13), 0.002)
        P.rect("h", (x - 0.0075, y - 0.0125, x + 0.0075, y + 0.0125), 108, 0.002)
        P.text(x, y - 0.0168, tx[0], P.fit(tx[0], 0.0047, 0.0175))
    elif kind == "V":                              # slide in a slot with its scale
        P.rect("c", (x - 0.0028, y - 0.026, x + 0.0028, y + 0.026), (9, 9, 9), 0.002)
        P.rect("h", (x - 0.0028, y - 0.026, x + 0.0028, y + 0.026), 88, 0.002)
        for i in range(7):
            P.line("c", [(x + 0.0055, y - 0.021 + i * 0.007), (x + (0.0100 if i % 3 == 0 else 0.0080), y - 0.021 + i * 0.007)], PRINT, 0.0006)
        P.text(x, y - 0.0305, tx[0], P.fit(tx[0], 0.0048, 0.0235))
    elif kind == "B":                              # warning plate
        P.rect("c", (x - 0.024, y - 0.0062, x + 0.024, y + 0.0062), (150, 118, 26), 0.0008)
        P.rect("h", (x - 0.024, y - 0.0062, x + 0.024, y + 0.0062), 134, 0.0008)
        P.text(x, y, tx[0], P.fit(tx[0], 0.0062, 0.044), (22, 22, 20), lit=0)
    elif kind == "R":
        gauge(P, x, y, tx[0])
    elif kind == "X":
        P.text(x, y, tx[0], tx[1])


def gauge(P, x, y, what):
    r = 0.036
    P.disc("c", x, y, r + 0.004, (15, 15, 16))
    P.disc("c", x, y, r, GLASS)
    P.disc("r", x, y, r, 60)
    n, lab, val, red = {"cab": (11, lambda i: str(i * 5), 0.15, None), "clock": (12, lambda i: str(i or 12), 0, None), "o2": (9, lambda i: str(i * 2) if i % 2 == 0 else "", 0.82, None)}[what]
    full = what == "clock"
    for i in range(n * 5 if full else (n - 1) * 5 + 1):
        a = math.radians(360 * i / (n * 5) if full else -140 + 280 * i / ((n - 1) * 5))
        c, s_ = math.sin(a), math.cos(a)
        big = i % 5 == 0
        for ch, col in (("c", PRINT), ("e", 150)):
            P.line(ch, [(x + c * r * 0.94, y + s_ * r * 0.94), (x + c * r * (0.80 if big else 0.88), y + s_ * r * (0.80 if big else 0.88))], col, 0.0012 if big else 0.0006)
        if big and (not full or (i // 5) % 3 == 0):
            P.text(x + c * r * 0.64, y + s_ * r * 0.64, lab(i // 5), 0.0062, raised=False)
    if not full:
        P.text(x, y - r * 0.36, {"cab": "FUSS x1000", "o2": "LITER"}[what], 0.0034, DIM, raised=False)
    for a, ln, w_ in (((305, 0.52, 0.0022), (62, 0.8, 0.0015)) if full else ((-140 + 280 * val, 0.82, 0.0018),)):
        a = math.radians(a)
        P.line("c", [(x - math.sin(a) * r * 0.16, y - math.cos(a) * r * 0.16), (x + math.sin(a) * r * ln, y + math.cos(a) * r * ln)], (238, 238, 230), w_)
        P.line("e", [(x, y), (x + math.sin(a) * r * ln, y + math.cos(a) * r * ln)], 170, w_)
    P.disc("c", x, y, 0.0035, (30, 30, 31))


for name in ("mp", "ped", "hud", "cl", "cr", "wl", "wr", "lamp"):
    x, y, w, h = L.REG[name]
    base = (47, 50, 53) if name not in ("hud",) else (30, 31, 32)
    DR["c"].rectangle([x, y, x + w, y + h], fill=base)
    P = Pan(name)
    if name in ("wl", "wr"):                       # stiffeners and rivets of the side wall
        for q in (0.006, 0.164):
            P.line("h", [(0, q), (1.0, q)], 142, 0.008)
            for i in range(40):
                P.disc("h", 0.0125 + i * 0.025, q, 0.0018, 156)
    for pn, x0, y0, x1, y1, title, tone in L.PLATES:
        if pn != name:
            continue
        j = rng.integers(-3, 4)
        col = tuple(int(v * tone) + j for v in (61, 64, 67))
        P.rect("h", (x0 - 0.0018, y0 - 0.0018, x1 + 0.0018, y1 + 0.0018), 104, 0.003)
        P.rect("c", (x0 - 0.0018, y0 - 0.0018, x1 + 0.0018, y1 + 0.0018), (16, 17, 18), 0.003)
        P.rect("h", (x0, y0, x1, y1), 128, 0.0025)
        P.rect("c", (x0, y0, x1, y1), tuple(v + 14 for v in col), 0.0025)
        P.rect("c", (x0 + 0.0007, y0 + 0.0007, x1 - 0.0007, y1 - 0.0007), col, 0.002)
        ex = 0.0068
        for a, b in ((x0 + ex, y0 + ex), (x1 - ex, y0 + ex), (x0 + ex, y1 - ex), (x1 - ex, y1 - ex)):
            screw(P, a, b)
        if title:
            th_ = 0.0056 if name not in ("cl", "cr") else 0.0047
            f = fnt(th_ * P.k * 1.36)
            half = DR["c"].textlength(title, font=f) / P.k / 2 + 0.004
            ty, cx_ = y1 - 0.0085, (x0 + x1) / 2
            P.text(cx_, ty, title, th_)
            for sgn in (-1, 1):                    # bracket line left and right of the title
                P.line("c", [(cx_ + sgn * half, ty), (cx_ + sgn * ((x1 - x0) / 2 - 0.016), ty)], DIM, 0.0006)
    for pn, kind, a, b, tx in L.ITEMS:
        if pn == name:
            draw_item(P, kind, a, b, tx)
    if name == "mp":                               # frames of the three displays with their keys
        for k_, (cx_, cy_) in L.SCREENS.items():
            bw, bh = L.BEZEL[0] / 2, L.BEZEL[1] / 2
            P.rect("c", (cx_ - bw, cy_ - bh, cx_ + bw, cy_ + bh), (33, 34, 36))
            P.rect("h", (cx_ - bw, cy_ - bh, cx_ + bw, cy_ + bh), 128)
            for a, b, t in [(cx_ + sg * L.KEY_X, cy_ + (i - 2.5) * L.KEY_STEP, "") for sg in (-1, 1) for i in range(6)] + \
                    [(cx_ + (i - 2.5) * L.KEY_STEP, cy_ + L.KEY_Y, L.KEYS[k_][i]) for i in range(6)]:
                ka, kb = (0.0062, 0.0098) if not t else (0.0130, 0.0066)
                P.rect("c", (a - ka - 0.001, b - kb - 0.001, a + ka + 0.001, b + kb + 0.001), (10, 10, 11), 0.001)
                P.rect("c", (a - ka, b - kb, a + ka, b + kb), (52, 54, 56), 0.001)
                P.rect("h", (a - ka, b - kb, a + ka, b + kb), 134, 0.001)
                P.text(a, b, t or "\u2013", 0.0054 if len(t) < 5 else 0.0046)
            for sg in (-1, 1):
                screw(P, cx_ + sg * (bw - 0.006), cy_ + bh - 0.006, 0.0022)
                screw(P, cx_ + sg * (bw - 0.006), cy_ - bh + 0.006, 0.0022)

P = Pan("cl")                                      # throttle quadrant: slot and marks
P.rect("c", (0.078, 0.455, 0.112, 0.735), (9, 9, 9), 0.01)
P.rect("h", (0.078, 0.455, 0.112, 0.735), 70, 0.01)
for t, yy in (("NB", 0.715), ("MAX", 0.655), ("REISE", 0.590), ("LEER", 0.520), ("AUS", 0.470)):
    P.text(0.040, yy, t, 0.0046)
    P.line("c", [(0.060, yy), (0.074, yy)], PRINT, 0.0012)
P.text(0.046, 0.762, "SCHUBHEBEL", 0.0046)

# the panels' wear: worn edges, dust, fingerprints in the roughness
C = np.asarray(IM["c"]).astype(np.float32) / 255
H = np.asarray(IM["h"]).astype(np.float32)
Rg = np.asarray(IM["r"]).astype(np.float32) / 255
Mt = np.asarray(IM["m"]).astype(np.float32) / 255
Em = np.asarray(IM["e"]).astype(np.float32) / 255
Ao = np.ones((A, A), np.float32)


def blur(a, r):
    return gaussian_filter(a, r)


for name in ("mp", "ped", "hud", "cl", "cr", "wl", "wr"):
    x, y, w, h = L.REG[name]
    s_ = np.s_[y:y + h, x:x + w]
    hh = H[s_]
    sd = sum(map(ord, name))
    n1, n2, n3 = noise(h, w, 3, 30, sd), noise(h, w, 30, 400, sd + 1), noise(h, w, 1.2, 4, sd + 2)
    edge = np.clip((hh - blur(hh, 3)) / 9, 0, 1) * (hh >= 126)
    more = 0.55 * np.clip(noise(h, w, 90, 700, sd + 9) - 0.55, -0.6, 1.6) if name in ("cl", "cr") else -0.10      # only where sleeves and hands rub
    worn = (np.clip(edge * 1.6 + 0.35 * n1 + 0.5 * n2 - 1.55 + more, 0, 1) * np.clip(edge * 6, 0, 1) + np.clip(0.8 * n1 + 0.4 * n2 - 2.9, 0, 0.5))[..., None]
    lum = C[s_].max(-1, keepdims=True)
    plain = np.clip((0.36 - lum) / 0.06, 0, 1)
    C[s_] = C[s_] * (1 + 0.02 * n2[..., None] + 0.02 * n3[..., None])
    C[s_] = C[s_] * (1 - 0.75 * worn * plain) + np.array([0.60, 0.60, 0.58]) * 0.75 * worn * plain
    cav = np.clip((blur(hh, 5) - hh) / 12, 0, 1)
    C[s_] = C[s_] * (1 - 0.35 * cav[..., None])
    Ao[s_] = 1 - 0.5 * cav
    grease = np.clip(0.5 * noise(h, w, 25, 160, sd + 5) - 0.2, 0, 1)
    Rg[s_] = np.where(np.abs(Rg[s_] - 150 / 255) < 0.02, 0.60 - 0.08 * grease + 0.03 * n3, Rg[s_])
    H[s_] = hh + 0.35 * n3 * (hh > 120)


# ---- surface patterns
def put(name, col, h_, r, m=0.0, ao=None):
    x, y, w, h = L.REG[name]
    s_ = np.s_[y:y + h, x:x + w]
    C[s_], H[s_], Rg[s_], Mt[s_], Em[s_] = np.clip(col, 0, 1), 128 + h_, r, m, 0
    if ao is not None:
        Ao[s_] = ao


def g(v):
    return np.repeat(np.asarray(v, np.float32)[..., None], 3, -1)


def grid(name):
    _, _, w, h = L.REG[name]
    return np.mgrid[0:h, 0:w].astype(np.float32)


def scratches(w, h, n, seed, ln=(30, 200)):
    r_ = np.random.default_rng(seed)
    im_ = Image.new("L", (w, h), 0)
    d_ = ImageDraw.Draw(im_)
    for _ in range(n):
        x, y, a, l_ = r_.uniform(0, w), r_.uniform(0, h), r_.uniform(0, 6.3), r_.uniform(*ln)
        for ox in (-w, 0, w):
            for oy in (-h, 0, h):
                d_.line([x + ox, y + oy, x + ox + math.cos(a) * l_, y + oy + math.sin(a) * l_], fill=int(r_.uniform(40, 200)))
    return np.asarray(im_).astype(np.float32) / 255


w = h = 1024
n1, n2, n3 = noise(h, w, 2, 7, 1), noise(h, w, 40, 400, 2), noise(h, w, 6, 40, 3)
sc_ = scratches(w, h, 60, 4)
chip = np.clip(0.55 * n3 + 0.7 * n2 - 2.05, 0, 0.35) / 0.35
put("paint", g(0.70 + 0.015 * n2 + 0.008 * n1 + 0.05 * sc_ + 0.22 * chip), 1.0 * n1 - 3 * chip - 1.5 * sc_, np.clip(0.52 + 0.015 * n2 - 0.15 * chip, 0, 1), 0.6 * chip)
n1, n2, n3 = noise(h, w, 1.5, 5, 5), noise(h, w, 60, 500, 6), noise(h, w, 5, 16, 7)
put("glare", g(0.70 + 0.035 * n1 + 0.02 * n2 + 0.02 * n3), 3.2 * n3 + 2.5 * n1, 0.92 + 0.02 * n1)
yy, xx = grid("fabric")
wv = np.sin(xx * math.pi / 4) * np.where((yy // 4) % 2 == 0, 1, -1) * np.abs(np.sin(yy * math.pi / 4))
n2 = noise(h, w, 40, 400, 8)
seam = np.exp(-((yy % 512 - 256) / 5) ** 2)
stitch = np.exp(-(((yy % 512 - 268) / 2) ** 2)) * ((xx % 18) < 12)
put("fabric", g(0.62 + 0.05 * wv + 0.03 * n2 - 0.25 * seam + 0.12 * stitch), 5 * wv - 26 * seam + 9 * stitch + 5 * noise(h, w, 30, 120, 9), 0.93)
yy, xx = grid("rubber")
put("rubber", g(0.62 + 0.03 * noise(512, 512, 2, 8, 10)), 14 * np.clip(np.sin(xx * 2 * math.pi / 32) * 2, -1, 1) + noise(512, 512, 1.5, 5, 11), 0.80)
yy, xx = grid("stripes")
st = ((xx + yy) % 128 < 64)
wear = np.clip(noise(512, 512, 4, 60, 12) - 1.5, 0, 1)
put("stripes", np.where(st[..., None], np.array([0.80, 0.60, 0.07]), np.array([0.055, 0.055, 0.055])) * (1 - 0.3 * wear[..., None]) + 0.12 * wear[..., None], 1.2 * noise(512, 512, 2, 8, 13), 0.55)
yy, xx = grid("web")
rib = np.sin(xx * 2 * math.pi / 8)
tw = np.sin((yy + np.abs(xx % 64 - 32) * 1.0) * 2 * math.pi / 8)
ed = np.clip((np.abs(xx - 127.5) - 108) / 10, 0, 1)
put("web", g(0.60 + 0.05 * tw + 0.02 * rib - 0.10 * ed), 5 * tw + 2 * rib + 6 * ed, 0.88)
yy, xx = grid("hose")
q = np.sin((xx * 0.7 + yy) * 2 * math.pi / 16) * np.sin((yy - xx * 0.7) * 2 * math.pi / 16)
put("hose", g(0.55 + 0.12 * q), 12 * q, 0.6)
yy, xx = grid("metal")
br = noise(512, 512, 1.2, 4, 14)
br = np.asarray(Image.fromarray((np.clip(br * 30 + 128, 0, 255)).astype(np.uint8)).resize((40, 512)).resize((512, 512), Image.BICUBIC)).astype(np.float32) / 128 - 1
put("metal", g(0.68 + 0.10 * br + 0.06 * scratches(512, 512, 40, 15)), 3 * br, 0.34 + 0.08 * noise(512, 512, 20, 200, 16), 1.0)
n1 = noise(512, 512, 1.6, 4, 17)
put("plastic", g(0.62 + 0.02 * n1), 2.6 * n1, 0.58 + 0.04 * noise(512, 512, 30, 200, 18))
n1 = noise(512, 512, 4, 14, 19)
put("leather", g(0.60 + 0.05 * np.clip(n1, -1, 1)), 7 * -np.clip(-n1, 0, 2), 0.62 - 0.05 * np.clip(n1, -1, 1))
yy, xx = grid("knurl")
q = np.maximum(np.abs(((xx + yy) % 16) - 8), np.abs(((xx - yy) % 16) - 8)) / 8
put("knurl", g(0.60 - 0.2 * q), 30 * (1 - q), 0.55)
yy, xx = grid("lens")
rr = np.hypot(xx - 120, yy - 120) / 120
lens = np.stack([0.05 + 0.10 * rr, 0.03 + 0.05 * rr, 0.10 + 0.20 * rr], -1)
put("lens", lens, 0 * rr, 0.06)


# ---- placards of the ejection seat and small signs
def sign(region, x0, y0, x1, y1, bg, rows, fg=(20, 20, 20), border=None):
    rx, ry, _, _ = L.REG[region]
    t = Image.new("RGB", (x1 - x0, y1 - y0), bg)
    d_ = ImageDraw.Draw(t)
    if border:
        d_.rectangle([3, 3, t.width - 4, t.height - 4], outline=border, width=4)
    hh_ = t.height / (len(rows) + 0.6)
    for i, s_ in enumerate(rows):
        px_ = hh_ * 0.80
        while d_.textlength(s_, font=fnt(px_)) > t.width * 0.88:
            px_ *= 0.95
        d_.text((t.width / 2, hh_ * (i + 0.8)), s_, font=fnt(px_), fill=fg, anchor="mm")
    C[ry + y0:ry + y1, rx + x0:rx + x1] = np.asarray(t).astype(np.float32) / 255 * (0.94 + 0.04 * noise(y1 - y0, x1 - x0, 10, 90, x0 + 7 * y0)[..., None])
    Rg[ry + y0:ry + y1, rx + x0:rx + x1] = 0.45
    H[ry + y0:ry + y1, rx + x0:rx + x1] = 131


x, y, w, h = L.REG["seat"]
n1, n2 = noise(h, w, 2, 6, 21), noise(h, w, 40, 300, 22)
put("seat", g(0.26 + 0.012 * n2), 1.5 * n1, 0.6)
sign("seat", 20, 20, 440, 330, (196, 158, 30), ["ACHTUNG", "SCHLEUDERSITZ", "SICHERUNGSSTIFTE", "VOR DEM AUSSTEIGEN", "STECKEN"], border=(20, 20, 20))
sign("seat", 470, 20, 900, 130, (168, 28, 24), ["NICHT AUFTRETEN"], fg=(240, 240, 236))
sign("seat", 470, 150, 900, 330, (222, 222, 214), ["RETTUNG", "GRIFF ZIEHEN", "ABSTAND 10 m"], border=(168, 28, 24))
sign("seat", 20, 360, 440, 480, (30, 31, 32), ["SITZ HÖHE  AUF / AB"], fg=(222, 224, 218))
sign("seat", 470, 360, 900, 480, (30, 31, 32), ["MAX 750 kt  /  M 2,0"], fg=(222, 224, 218))
sign("seat", 20, 510, 440, 670, (196, 158, 30), ["SCHLEUDERSITZ", "GESICHERT / SCHARF"], border=(20, 20, 20))
sign("seat", 470, 510, 900, 670, (52, 54, 56), ["SPEEDSEAT  72+20"], fg=(222, 224, 218))
put("mirror", np.ones((120, 120, 3)) * [0.80, 0.83, 0.85], np.zeros((120, 120)), 0.03, 1.0)
put("tag", np.ones((512, 512, 3)) * [0.60, 0.03, 0.025], noise(512, 512, 2, 8, 30), 0.8)

# ---- the pilot's glove, trousers, sleeve (build_eurofighter_pilot.py) and the check list on his knee
PL = np.load(os.path.join(OUT, "pilot.npz"))
for name in ("glove", "leg", "sleeve"):
    put(name, PL[name + "_c"], np.zeros(PL[name + "_r"].shape), PL[name + "_r"])
x, y, w, h = L.REG["card"]
put("card", np.ones((h, w, 3)) * [0.86, 0.85, 0.79], np.zeros((h, w)), 0.55)
t = Image.new("RGB", (w, h), (222, 219, 204))
d_ = ImageDraw.Draw(t)
d_.rectangle([0, 0, w, 58], fill=(36, 52, 44))
d_.text((w / 2, 30), "LANDUNG", font=fnt(34), fill=(236, 236, 226), anchor="mm")
for i, (a_, b_) in enumerate((("KRAFTSTOFF", "PRÜFEN"), ("HÖHENMESSER", "1013"), ("FAHRWERK", "AUS"), ("BREMSKLAPPE", "NACH BED."), ("ANFLUG", "150 kt"), ("AUFSETZEN", "130 kt"), ("BREMSSCHIRM", "AUS"), ("FUNK 1", "118.30"), ("PLATZ", "RWY 09"))):
    y_ = 84 + i * 42
    d_.text((14, y_), a_, font=fnt(23), fill=(28, 28, 28), anchor="lm")
    d_.text((w - 14, y_), b_, font=fnt(23), fill=(150, 26, 22) if i in (2, 6) else (28, 28, 28), anchor="rm")
    d_.line([14, y_ + 20, w - 14, y_ + 20], fill=(170, 168, 156), width=2)
C[y:y + h, x:x + w] = np.asarray(t).astype(np.float32) / 255

# ---- normal map (y up as in Unreal's DirectX convention: green points down the picture)
MM = 0.055                                     # one level of the height picture in pixels
dy, dx = np.gradient(blur(H, 0.6) * MM)
n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
n /= np.linalg.norm(n, axis=-1, keepdims=True)
for name in ("glove", "leg", "sleeve"):
    x, y, w, h = L.REG[name]
    n[y:y + h, x:x + w] = PL[name + "_n"]
u8 = lambda a: (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)      # noqa: E731
Image.fromarray(u8(C)).save(os.path.join(OUT, "T_Ef_Cockpit.png"))
Image.fromarray(u8(n * 0.5 + 0.5)).save(os.path.join(OUT, "T_Ef_Cockpit_N.png"))
orm = Image.fromarray(np.dstack([u8(Em), u8(Rg), u8(Mt)]))
orm.resize((2048, 2048), Image.BOX).save(os.path.join(OUT, "T_Ef_Cockpit_ORM.png"))
print("PANEL_DONE", OUT)

# moving map for the centre display: height colours with hill shading and depth-tinted sea, laid out like the landscape
# (u = north, v = east, +-5040 m); needs Tools/out/island_height.r16 from make_island.py
HERE = os.path.dirname(os.path.abspath(__file__))
hf = os.environ.get("SSF_HEIGHT", os.path.join(HERE, "out", "island_height.r16"))
if os.path.exists(hf):
    n = int(math.sqrt(os.path.getsize(hf) / 2))
    a = np.fromfile(hf, "<u2").reshape(n, n)[::4, ::4].astype(np.float32)
    zs = float(os.environ.get("SSF_ZSCALE", "280"))
    z = (a - 32768.0) / 128.0 * zs / 100.0            # metres (Unreal landscape units)
    dy, dx = np.gradient(z, 10.0)
    shade = np.clip(1.0 + 0.9 * (dx - dy) / np.sqrt(1 + dx * dx + dy * dy), 0.55, 1.5)[..., None]
    ramp = lambda xs, cs: np.stack([np.interp(z, xs, [c[i] for c in cs]) for i in range(3)], -1)
    land = ramp([0, 4, 40, 200, 420, 560], [(196, 182, 132), (118, 142, 82), (78, 116, 60), (58, 92, 50), (104, 90, 66), (140, 128, 112)]) * shade
    sea = ramp([-60, -20, -6, -1, 0], [(8, 28, 52), (10, 44, 74), (16, 78, 102), (42, 124, 134), (64, 146, 148)])
    pic = Image.fromarray(np.clip(np.where(z[..., None] > 0, land, sea), 0, 255).astype(np.uint8)).resize((1024, 1024), Image.LANCZOS)
    ImageDraw.Draw(pic).rectangle([0, 0, 1023, 1023], outline=(8, 28, 52), width=4)      # outside the island square the game repeats the edge
    pic.save(os.path.join(OUT, "T_Ef_Map.png"))
    print("MAP", round(float(z.min())), round(float(z.max())))
