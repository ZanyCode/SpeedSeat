"""Paint of the Eurofighter: colour, normal map and roughness/metal of the outside, one 4096 atlas (layout: PAINT and SURF in
eurofighter_layout.py). Everything is drawn in metres of the aircraft (x forward, y left, z up) as colour and as height, so panel
lines, rivets and doors stand in the normal map. Own drawing; proportions follow the public-domain line drawing by Inductiveload.

Run: python Tools/make_eurofighter_livery.py [out_dir]
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.signal import lfilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eurofighter_layout as L  # noqa: E402
import eurofighter_shape as Q  # noqa: E402
from eurofighter_shape import h, sx, sz, tx  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "eurofighter")
os.makedirs(OUT, exist_ok=True)
N = L.ATLAS
GREY, GREY_D, RADOME, LINE, LINE_L = (139, 146, 151), (127, 134, 139), (108, 114, 119), (92, 98, 102), (116, 123, 127)
IM = {"c": Image.new("RGB", (N, N), GREY), "h": Image.new("L", (N, N), 128), "r": Image.new("L", (N, N), 118), "m": Image.new("L", (N, N), 0), "g": Image.new("L", (N, N), 0)}
DR = {k: ImageDraw.Draw(v) for k, v in IM.items()}      # g = where dirt starts and runs aft
rng = np.random.default_rng(8)


def P(view, a, b):
    (x, y, w, hh), (a0, a1), (b0, b1) = L.PAINT[view]
    return x + (a - a0) / (a1 - a0) * w, y + (1 - (b - b0) / (b1 - b0)) * hh


def scale(view):
    (_, _, w, _), (a0, a1), _ = L.PAINT[view]
    return w / (a1 - a0)


def line(view, pts, col=LINE, w=2, deep=18, dirt=70, rivets=0.0, side=1):
    q = [P(view, *p) for p in pts]
    DR["c"].line(q, fill=col, width=w, joint="curve")
    DR["h"].line(q, fill=128 - deep, width=w, joint="curve")
    if dirt:
        DR["g"].line(q, fill=dirt, width=w)
    if rivets:
        k = scale(view)
        for (xa, ya), (xb, yb) in zip(q, q[1:]):
            ln = math.hypot(xb - xa, yb - ya)
            if ln < 1:
                continue
            nx, ny = -(yb - ya) / ln * 0.022 * k * side, (xb - xa) / ln * 0.022 * k * side
            for i in range(int(ln / (rivets * k))):
                t = (i + 0.5) * rivets * k / ln
                rivet(xa + (xb - xa) * t + nx, ya + (yb - ya) * t + ny)


def rivet(x, y, r=1.0):
    DR["h"].ellipse([x - r, y - r, x + r, y + r], fill=118)
    c = IM["c"].getpixel((min(max(int(x), 0), N - 1), min(max(int(y), 0), N - 1)))
    DR["c"].ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(v * 0.90) for v in c))


def poly(view, pts, fill=None, col=LINE, w=2, deep=18, dirt=70, rivets=0.0, raised=0):
    q = [P(view, *p) for p in pts]
    if fill:
        DR["c"].polygon(q, fill=fill)
    if raised:
        DR["h"].polygon(q, fill=128 + raised)
    if w:
        line(view, list(pts) + [pts[0]], col, w, deep, dirt, rivets, 1)


def panel(view, x0, y0, x1, y1, r=0.03, rivets=0.055, fill=None, raised=0, text=None):
    """access panel with rounded corners and fasteners inside its edge"""
    a, b = P(view, x0, y1), P(view, x1, y0)
    box = [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])]
    k = scale(view)
    if fill:
        DR["c"].rounded_rectangle(box, r * k, fill=fill)
    if raised:
        DR["h"].rounded_rectangle(box, r * k, fill=128 + raised)
    DR["c"].rounded_rectangle(box, r * k, outline=LINE, width=2)
    DR["h"].rounded_rectangle(box, r * k, outline=110, width=2)
    DR["g"].rounded_rectangle(box, r * k, outline=60, width=2)
    if rivets:
        m, s_ = 0.022 * k, rivets * k
        for i in range(int((box[2] - box[0] - 2 * m) / s_) + 1):
            for y in (box[1] + m, box[3] - m):
                rivet(box[0] + m + i * s_, y)
        for i in range(1, int((box[3] - box[1] - 2 * m) / s_) + 1):
            for x in (box[0] + m, box[2] - m):
                rivet(x, box[1] + m + i * s_)


def shade():
    k = int(rng.integers(-5, 5))
    return tuple(c + k for c in GREY)


SIDES, FLATS = ("left", "right"), ("top", "bot")
# ---- radome with its lightning strips, IRST side
for v in SIDES:
    poly(v, [(sx(1003), -1.3), (9.6, -1.3), (9.6, 1.3), (sx(1003), 1.3)], RADOME, w=0)
    line(v, [(sx(1003), -1.3), (sx(1003), 1.3)], w=3, deep=26)
    line(v, [(sx(1008), -1.3), (sx(1008), 1.3)], LINE_L, 1, 0, 0, rivets=0.03)
    line(v, [(sx(880), sz(262)), (sx(1000), sz(257))], (92, 97, 101), 2, -8, 0)
for v in FLATS:
    poly(v, [(sx(1003), -0.75), (9.6, -0.75), (9.6, 0.75), (sx(1003), 0.75)], RADOME, w=0)
    line(v, [(sx(1003), -0.75), (sx(1003), 0.75)], w=3, deep=26)
    line(v, [(sx(880), 0), (sx(1000), 0)], (92, 97, 101), 2, -8, 0)

# ---- fuselage frames, long seams, access panels
FR = (1034, 1060, 1100, 1130, 1165, 1187, 1212, 1239, 1282, 1320, 1346, 1392, 1438, 1490, 1549, 1600, 1652, 1700, 1736)
for i, px in enumerate(FR):
    big = i % 3 == 0
    for v in SIDES:
        line(v, [(sx(px), sz(332)), (sx(px), sz(196))], LINE if big else LINE_L, 2, 18 if big else 11, 80 if big else 40, 0.045, 1 if i % 2 else -1)
    line("top", [(sx(px), -0.78), (sx(px), 0.78)], LINE if big else LINE_L, 2, 18 if big else 11, 80 if big else 40, 0.045)
    line("bot", [(sx(px), -1.28), (sx(px), 1.28)], LINE if big else LINE_L, 2, 18 if big else 11, 80 if big else 40, 0.045)
for v in SIDES:
    line(v, [(sx(1010), sz(247)), (sx(1140), sz(246)), (sx(1240), sz(251)), (sx(1500), sz(258)), (sx(1740), sz(266))], rivets=0.045)
    line(v, [(sx(1155), sz(212)), (sx(1300), sz(214)), (sx(1600), sz(226)), (sx(1740), sz(240))], rivets=0.045, side=-1)
    line(v, [(sx(1165), sz(303)), (sx(1500), sz(303)), (sx(1740), sz(288))], LINE_L, 2, 12, 40, 0.05)
    for px, py, w, hh in ((1040, 226, 16, 11), (1072, 254, 20, 12), (1108, 232, 15, 9), (1142, 259, 16, 10), (1170, 222, 13, 12), (1218, 222, 16, 11), (1246, 232, 24, 9), (1356, 231, 22, 15), (1398, 233, 26, 13), (1446, 235, 28, 15), (1504, 240, 26, 14),
                          (1356, 262, 24, 9), (1410, 266, 30, 8), (1562, 243, 24, 12), (1612, 250, 28, 13), (1662, 254, 24, 12), (1706, 262, 20, 12), (1500, 292, 26, 9), (1590, 291, 32, 9), (1390, 293, 26, 9), (1240, 306, 26, 11), (1196, 308, 18, 9), (1650, 284, 26, 8)):
        panel(v, sx(px + w), sz(py + hh), sx(px), sz(py), 0.03, 0.05 if w > 17 else 0.06, fill=shade())
    # heat exchanger grille above the intake, bleed slots behind it
    k = scale(v)
    for i in range(12):
        line(v, [(sx(1252 + i * 3.0), sz(264)), (sx(1254 + i * 3.0), sz(280))], (40, 43, 46), 4, 45, 110)
    panel(v, sx(1291), sz(282), sx(1248), sz(262), 0.02, 0.05)
    for i in range(5):
        line(v, [(sx(1668 + i * 4), sz(230)), (sx(1670 + i * 4), sz(240))], (46, 49, 52), 4, 40, 110)
    # rescue arrow, steps, warning triangle
    a, b = sx(1130), sz(224)
    poly(v, [(a - 0.09, b + 0.05), (a + 0.09, b + 0.05), (a, b - 0.08)], (206, 164, 38), (40, 40, 40), 1, 0, 0)
    for px in (1180, 1184, 1188, 1192):
        line(v, [(sx(px), sz(216)), (sx(px), sz(219))], (60, 64, 67), 2, 0, 0)
for v in ("bot",):
    for y in (-0.62, 0.62):
        line(v, [(sx(1165), y), (sx(1740), y * 0.8)], rivets=0.045)
    line(v, [(sx(1330), 0), (sx(1740), 0)], LINE_L, 2, 11, 40, 0.05)
    for px, y, w, hh in ((1070, -0.13, 30, 0.26), (1120, -0.15, 24, 0.30), (1010, -0.10, 22, 0.20), (1335, 0.16, 26, 0.24), (1335, -0.40, 26, 0.24), (1512, 0.12, 40, 0.30), (1512, -0.42, 40, 0.30), (1570, 0.12, 44, 0.34), (1570, -0.46, 44, 0.34),
                         (1632, 0.10, 46, 0.40), (1632, -0.50, 46, 0.40), (1690, 0.10, 40, 0.38), (1690, -0.48, 40, 0.38), (1360, 0.66, 40, 0.20), (1360, -0.86, 40, 0.20), (1180, 0.36, 30, 0.24), (1180, -0.60, 30, 0.24)):
        panel(v, sx(px + w), y, sx(px), y + hh, 0.03, 0.05, fill=shade())
    for s in (-1, 1):                           # drains
        for px in (1450, 1530, 1600):
            x_, y_ = P(v, sx(px), s * 0.05)
            DR["c"].ellipse([x_ - 4, y_ - 4, x_ + 4, y_ + 4], fill=(48, 50, 52))
            DR["g"].ellipse([x_ - 4, y_ - 4, x_ + 4, y_ + 4], fill=255)
for y in (-0.40, 0.40):                          # top: spine edges, panels
    line("top", [(sx(1262), y), (sx(1600), y * 0.92), (sx(1740), y * 0.7)], rivets=0.045)
for px, y, w, hh in ((1398, -0.16, 26, 0.32), (1430, -0.16, 34, 0.32), (1472, -0.14, 30, 0.28), (1512, -0.14, 40, 0.28), (1330, 0.45, 30, 0.22), (1330, -0.67, 30, 0.22), (1440, 0.45, 34, 0.24), (1440, -0.69, 34, 0.24), (1520, 0.44, 40, 0.24), (1520, -0.68, 40, 0.24), (1610, 0.4, 36, 0.24), (1610, -0.64, 36, 0.24)):
    panel("top", sx(px + w), y, sx(px), y + hh, 0.03, 0.05, fill=shade())
poly("top", [(sx(1284), h(20)), (sx(1391), h(20)), (sx(1391), -h(20)), (sx(1284), -h(20))], w=3, deep=24)

# ---- wings: skins, slats, spars and ribs with fasteners, tanks' panels, walkway
for v in ("wtop", "wbot"):
    le = lambda q: Q.wing_frac(h(74) + (h(339) - h(74)) * q)[0]      # noqa: E731
    te = lambda q: Q.wing_frac(h(74) + (h(339) - h(74)) * q)[1]      # noqa: E731
    hi = lambda q: Q.wing_frac(h(74) + (h(339) - h(74)) * q)[2]      # noqa: E731
    yy = lambda q: h(74) + (h(339) - h(74)) * q      # noqa: E731
    fr = lambda q, f: le(q) + (te(q) - le(q)) * f      # noqa: E731
    line(v, [(fr(0, 0.115), yy(0)), (fr(1, 0.115), yy(1))], w=3, deep=24, dirt=90)
    line(v, [(fr(0, 0.125), yy(0)), (fr(1, 0.125), yy(1))], LINE_L, 1, 0, 0, rivets=0.04)
    line(v, [(hi(-0.1), yy(-0.1)), (hi(1), yy(1))], w=3, deep=22, dirt=90)
    for f in (0.24, 0.37, 0.50, 0.63, 0.75):
        b = min(1.0, 1.25 - f * 0.3)
        line(v, [(fr(-0.05, f), yy(-0.05)), (fr(b, f), yy(b))], LINE_L, 2, 10, 35, 0.045, 1 if f < 0.5 else -1)
    for i, q in enumerate((0.03, 0.14, 0.25, 0.36, 0.47, 0.58, 0.69, 0.80, 0.90)):
        a, b = fr(q, 0.125), hi(q) + 0.05
        line(v, [(a, yy(q)), (b, yy(q))], LINE if i % 3 == 0 else LINE_L, 2, 16 if i % 3 == 0 else 10, 30, 0.05)
    for q in (0.505,):
        line(v, [(hi(q), yy(q)), (te(q), yy(q))], w=3, deep=22)
    for q, f, w, d in ((0.08, 0.30, 0.55, 0.30), (0.19, 0.44, 0.45, 0.30), (0.30, 0.30, 0.42, 0.28), (0.41, 0.55, 0.36, 0.28), (0.52, 0.33, 0.30, 0.26), (0.63, 0.50, 0.28, 0.24), (0.08, 0.62, 0.50, 0.30), (0.30, 0.66, 0.36, 0.28), (0.74, 0.40, 0.22, 0.22)):
        x_ = fr(q + 0.05, f)
        panel(v, x_ - w / 2, yy(q) + 0.05, x_ + w / 2, yy(q) + 0.05 + d, 0.05, 0.045, fill=shade())
    for q in (0.15, 0.32, 0.62, 0.80):           # hinges of the flaperon
        panel(v, hi(q) - 0.16, yy(q) - 0.05, hi(q) + 0.12, yy(q) + 0.05, 0.02, 0.05, raised=6)
    line(v, [(te(0) + 0.10, yy(0)), (te(1) + 0.08, yy(1))], LINE_L, 1, 6, 0, 0.05)
line("wtop", [(sx(1480), h(92)), (tx(1660), h(92))], (70, 74, 78), 3, 0, 0)
line("wtop", [(sx(1480), h(118)), (tx(1660), h(118))], (70, 74, 78), 3, 0, 0)
# main gear and nose gear doors
for s in (1, -1):
    x0, x1 = -0.70, 0.12
    poly("bot", [(x0, s * 0.055), (x1, s * 0.055), (x1, s * 1.28), (x0, s * 1.28)], w=3, deep=26, dirt=110)
    line("bot", [(x0, s * 0.70), (x1, s * 0.70)], w=3, deep=26)
    poly("bot", [(sx(1226) - 1.62, 0), (sx(1226) + 0.14, 0), (sx(1226) + 0.14, s * 0.21), (sx(1226) - 1.62, s * 0.21)], w=3, deep=26, dirt=110)
poly("wbot", [(-0.70, 0.86), (0.12, 0.86), (0.12, 1.59), (-0.70, 1.59)], w=3, deep=26, dirt=110)

# ---- canards
cl, ct = lambda y: tx(1033 + (y / Q.S - 34) / 89 * 89), lambda y: tx(1130 + (y / Q.S - 34) / 89 * 24)      # noqa: E731
y0, y1 = 0.56, h(123)
poly("canard", [(cl(y0) + 0.1, y0), (cl(y1) + 0.1, y1), (cl(y1) - 0.13, y1), (cl(y0) - 0.13, y0)], GREY_D, LINE_L, 2, 12, 40)
for f in (0.35, 0.62, 0.85):
    line("canard", [(cl(y0) + (ct(y0) - cl(y0)) * f, y0), (cl(y1) + (ct(y1) - cl(y1)) * f, y1)], LINE_L, 2, 10, 30, 0.05)
for y in (0.80, 1.10, 1.40, 1.70):
    line("canard", [(cl(y) - 0.13, y), (ct(y), y)], LINE_L, 2, 10, 20, 0.05)

# ---- fin
for v in ("finl", "finr"):
    fl = lambda py: 1613 + (191 - py) * (1800 - 1613) / (191 - 55.5)      # noqa: E731
    ft = lambda py: 1797 + (222 - py) * (1882 - 1797) / (222 - 42)      # noqa: E731
    fh = lambda py: 1745 + (217 - py) * (1838 - 1745) / (217 - 62)      # noqa: E731
    poly(v, [(sx(1780), sz(62)), (sx(1900), sz(62)), (sx(1900), sz(20)), (sx(1780), sz(20))], RADOME, w=0)
    line(v, [(sx(1780), sz(62)), (sx(1900), sz(62))], w=3, deep=22)
    line(v, [(sx(fh(232)), sz(232)), (sx(fh(62)), sz(62))], w=3, deep=24, dirt=90)
    line(v, [(sx(fl(228) + 12), sz(228)), (sx(fl(62) + 9), sz(62))], LINE, 2, 14, 60, 0.045)
    for f in (0.38, 0.62, 0.84):
        line(v, [(sx(fl(228) + (fh(228) - fl(228)) * f), sz(228)), (sx(fl(66) + (fh(66) - fl(66)) * f), sz(66))], LINE_L, 2, 10, 30, 0.045)
    for py in (90, 118, 146, 174, 202):
        line(v, [(sx(fl(py) + 10), sz(py)), (sx(ft(py)), sz(py))], LINE_L, 2, 10, 0, 0.05)
    panel(v, sx(1748), sz(206), sx(1712), sz(184), 0.03, 0.05)
    panel(v, sx(1770), sz(140), sx(1752), sz(124), 0.03, 0.05)


# ---- markings
def cross(size=600):
    t = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    q = ImageDraw.Draw(t)
    c = size / 2
    for col, r0, wd in (((214, 216, 214, 255), 0.5, 0.0), ((34, 36, 38, 255), 0.455, -0.045)):
        for k in range(4):
            ang = k * math.pi / 2
            ring = [(0, 0.100 + wd), (0.2, 0.108 + wd), (0.34, 0.150 + wd), (r0, 0.215 + wd), (r0, -0.215 - wd), (0.34, -0.150 - wd), (0.2, -0.108 - wd), (0, -0.100 - wd)]
            q.polygon([(c + size * (r * math.cos(ang) - w * math.sin(ang)), c + size * (r * math.sin(ang) + w * math.cos(ang))) for r, w in ring], fill=col)
    return t


def text(s, size=300, col=(52, 55, 58, 255), wdt=88):
    f = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", size)
    f.set_variation_by_axes([600, wdt])
    b = f.getbbox(s)
    t = Image.new("RGBA", (b[2] - b[0] + 8, b[3] - b[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((4 - b[0], 4 - b[1]), s, font=f, fill=col)
    return t


def place(view, tile, x, v, width, height, flip):
    """flip: the picture shows this side with the nose to the right in the atlas although one reads it nose left"""
    a, b = P(view, x - width / 2, v + height / 2), P(view, x + width / 2, v - height / 2)
    t = (tile.transpose(Image.FLIP_LEFT_RIGHT) if flip else tile).resize((max(1, round(b[0] - a[0])), max(1, round(b[1] - a[1]))), Image.LANCZOS)
    IM["c"].paste(t, (round(a[0]), round(a[1])), t)


def stencil(view, s, x, v, hgt, flip, col=(58, 61, 64, 255)):
    t = text(s, 120, col)
    place(view, t, x, v, hgt * t.width / t.height, hgt, flip)


X = cross()
for v, flip in (("right", False), ("left", True)):
    place(v, X, sx(1300), sz(238), 0.52, 0.52, flip)
    d = 1 if v == "right" else -1
    place(v, text("72"), sx(1300) - d * 0.60, sz(238), 0.46, 0.35, flip)
    place(v, text("20"), sx(1300) + d * 0.60, sz(238), 0.46, 0.35, flip)
    for s, px, py, hg in (("RETTUNG", 1130, 235, 0.035), ("NICHT AUFTRETEN", 1206, 214, 0.03), ("ERDUNG", 1420, 262, 0.028), ("HYDRAULIK", 1362, 258, 0.028), ("BODENSTROM 115 V", 1085, 270, 0.028), ("HIER ANHEBEN", 1180, 267, 0.028),
                          ("LUFTEINLASS", 1200, 299, 0.05), ("TRIEBWERK", 1622, 246, 0.028), ("ÖL", 1575, 239, 0.028), ("FEUERLÖSCHER", 1668, 250, 0.028), ("SAUERSTOFF", 1112, 228, 0.026)):
        stencil(v, s, sx(px), sz(py), hg, flip)
    poly(v, [(sx(1177), sz(294)), (sx(1181), sz(294)), (sx(1184), sz(314)), (sx(1180), sz(314))], (168, 44, 38), w=0)      # danger mark behind the lip
    f = "finr" if v == "right" else "finl"
    x = sx(1776)
    for i, col in enumerate(((30, 30, 32), (158, 32, 34), (208, 162, 44))):
        poly(f, [(x - 0.36, sz(84) - 0.10 * i), (x + 0.36, sz(84) - 0.10 * i), (x + 0.36, sz(84) - 0.10 * (i + 1)), (x - 0.36, sz(84) - 0.10 * (i + 1))], fill=col, w=0)
    place(f, text("SPEEDSEAT"), sx(1716), sz(165), 1.0, 0.17, flip)
    stencil(f, "NICHT DRÜCKEN", sx(1812), sz(150), 0.035, flip)
for v in ("wtop", "wbot"):
    place(v, X, tx(1580), h(232), 0.85, 0.85, False)
stencil("wtop", "NICHT BETRETEN", tx(1690), h(150), 0.045, False)
stencil("wtop", "NICHT BETRETEN", tx(1690), h(270), 0.045, False)
stencil("canard", "NICHT BETRETEN", 5.30, 1.15, 0.04, False)
stencil("top", "LUFTBREMSE", sx(1338), 0.0, 0.05, False)

# ------------------------------------------------------------------ dirt and wear, then normal map ---
C = np.asarray(IM["c"]).astype(np.float32) / 255
H = np.asarray(IM["h"]).astype(np.float32)
R = np.asarray(IM["r"]).astype(np.float32) / 255
M = np.asarray(IM["m"]).astype(np.float32) / 255
G = np.asarray(IM["g"]).astype(np.float32) / 255


def noise(hh, w, lo, hi, seed):
    f = np.fft.rfft2(np.random.default_rng(seed).standard_normal((hh, w)))
    r = np.hypot(np.fft.fftfreq(hh)[:, None], np.fft.rfftfreq(w)[None, :])
    n = np.fft.irfft2(f * np.exp(-(r * lo) ** 2 * 2) * (1 - np.exp(-(r * hi) ** 2 * 2)), s=(hh, w))
    return n / (n.std() + 1e-9)


for i, v in enumerate(L.PAINT):
    (x, y, w, hh), (a0, a1), _ = L.PAINT[v]
    s = np.s_[y:y + hh, x:x + w]
    g = G[s] * np.clip(0.55 + 0.5 * noise(hh, w, 3, 40, 40 + i), 0, 1.6)
    # aft is to the left in every view: smear there, like the airflow does
    run = lfilter([0.035], [1, -0.965], g[:, ::-1], axis=1)[:, ::-1]
    run = gaussian_filter1d(run, 1.0, axis=0)
    fine = lfilter([0.010], [1, -0.990], (noise(hh, w, 1.5, 12, 60 + i) > 1.7).astype(np.float32)[:, ::-1], axis=1)[:, ::-1]
    cloud, mid = noise(hh, w, 60, 600, 80 + i), noise(hh, w, 8, 70, 90 + i)
    soft = gaussian_filter(g, 3.0)
    dirt = np.clip(1.5 * run + 0.9 * fine + 0.45 * soft, 0, 0.42)
    xs = np.linspace(a0, a1, w)[None, :]
    soot = np.clip((-3.7 - xs) / 1.6, 0, 1) ** 1.5 if v in ("left", "right", "top", "bot") else 0
    lum = 1 + 0.015 * cloud + 0.010 * mid
    c = C[s] * lum[..., None]
    c = c * (1 - 0.55 * dirt[..., None]) + np.array([0.20, 0.18, 0.15]) * 0.12 * dirt[..., None]
    if not np.isscalar(soot):
        soot = soot * np.clip(0.62 + 0.10 * cloud + 0.05 * mid, 0, 1)
        c = c * (1 - 0.40 * soot[..., None])
    # touched-up patches in a slightly different grey
    patch = (noise(hh, w, 30, 160, 100 + i) > 2.35) * 0.05
    C[s] = c * (1 + patch[..., None])
    R[s] = np.clip(R[s] + 0.05 * cloud * 0.5 + 0.25 * dirt + 0.02 * mid, 0.25, 0.9)
    # skins are never quite flat between the ribs
    H[s] += 1.6 * noise(hh, w, 26, 90, 120 + i)


def grid(name):
    (x, y, w, hh), _ = L.SURF[name]
    return np.mgrid[0:hh, 0:w].astype(np.float32), w, hh


def put(name, col, hgt=0.0, r=0.5, m=0.0):
    (x, y, w, hh), _ = L.SURF[name]
    s = np.s_[y:y + hh, x:x + w]
    col = np.asarray(col, np.float32)
    C[s] = np.clip(col if col.ndim == 3 else np.repeat((np.zeros((hh, w), np.float32) + col)[..., None], 3, -1), 0, 1)
    H[s], R[s], M[s] = 128 + hgt, r, m


(yy, xx), w, hh = grid("white")
n1, n2 = noise(hh, w, 3, 30, 1), noise(hh, w, 20, 140, 2)
grime = np.clip(0.16 + 0.10 * n2 + 0.04 * n1, 0, 1)
put("white", np.stack([0.80 - 0.30 * grime, 0.81 - 0.32 * grime, 0.79 - 0.35 * grime], -1), 0.8 * n1, 0.38 + 0.2 * grime)
(yy, xx), w, hh = grid("bay")
n1, n2 = noise(hh, w, 3, 30, 3), noise(hh, w, 20, 140, 4)
rib = (np.abs((xx % 90) - 45) < 4).astype(np.float32) + (np.abs((yy % 70) - 35) < 3)
grime = np.clip(0.28 + 0.14 * n2 + 0.05 * n1, 0, 1)
put("bay", np.stack([0.60 - 0.30 * grime, 0.61 - 0.31 * grime, 0.57 - 0.32 * grime], -1) * (1 - 0.12 * rib[..., None]), 26 * gaussian_filter(np.clip(rib, 0, 1), 1.0), 0.55)
(yy, xx), w, hh = grid("metal")
br = np.asarray(Image.fromarray((np.random.default_rng(5).random((hh, 24)) * 255).astype(np.uint8)).resize((w, hh), Image.BICUBIC)).astype(np.float32) / 255 - 0.5
put("metal", 0.66 + 0.10 * br, 3 * br, 0.32 + 0.1 * br, 1.0)
(yy, xx), w, hh = grid("dark")
put("dark", 0.055 + 0.01 * noise(hh, w, 3, 40, 6), noise(hh, w, 2, 8, 7), 0.7)
# nozzle leaves: five side by side, scorched towards the end (v = 0)
(yy, xx), w, hh = grid("nozzle")
u, v_ = (xx / w * 5) % 1, 1 - yy / hh
cell = np.floor(xx / w * 5)
n1, n2 = noise(hh, w, 2, 20, 9), noise(hh, w, 20, 120, 10)
st = gaussian_filter1d(noise(hh, w, 1.5, 6, 11), 14, axis=0)
base = 0.23 + 0.035 * np.sin(cell * 2.4) + 0.03 * st + 0.008 * n2
heat = np.clip(1 - v_ * 1.6, 0, 1)
blue = np.exp(-((v_ - 0.62 - 0.015 * n2) / 0.12) ** 2)
straw = np.exp(-((v_ - 0.82) / 0.12) ** 2)
col = np.stack([base * (1 - 0.35 * heat) + 0.03 * straw - 0.02 * blue, base * (0.95 - 0.35 * heat) + 0.012 * straw, base * (0.92 - 0.33 * heat) + 0.045 * blue - 0.02 * straw], -1)
edge = np.minimum(u, 1 - u)
seam = (np.abs(v_ - 0.34) < 0.008) | (np.abs(v_ - 0.93) < 0.008)
riv = (np.hypot(((u * 192) % 24) - 12, ((yy) % 300) - 26) < 2.6) | (np.hypot(((u * 192) % 24) - 12, yy - 190) < 2.6)
col *= (1 - 0.5 * np.exp(-(edge / 0.025) ** 2) - 0.35 * seam - 0.3 * riv)[..., None]
put("nozzle", col, -14 * seam + 12 * riv + 1.2 * n1 + 5 * np.clip(st, -1, 1), np.clip(0.42 + 0.06 * n2 + 0.15 * heat, 0, 1), 0.85)
(yy, xx), w, hh = grid("hot")
v_ = 1 - yy / hh
n2 = noise(hh, w, 10, 90, 13)
st = gaussian_filter1d(noise(hh, w, 1.5, 6, 14), 20, axis=0)
t = np.clip(v_ + 0.06 * n2, 0, 1)[..., None]
col = np.array([0.50, 0.46, 0.42]) * t + np.array([0.34, 0.27, 0.24]) * (1 - t) + np.array([-0.03, 0.0, 0.06]) * np.exp(-((t - 0.45) / 0.16) ** 2)
put("hot", col * (1 + 0.10 * st[..., None]), 2 * st, 0.36, 0.9)
# tyre: v across (0 = one rim, 1 = the other), u around
(yy, xx), w, hh = grid("tyre")
v_ = 1 - yy / hh
gro = sum((np.abs(v_ - q) < 0.012).astype(np.float32) for q in (0.40, 0.467, 0.533, 0.60))
n1, n2 = noise(hh, w, 2, 10, 15), noise(hh, w, 15, 100, 16)
tread = np.clip(1 - np.abs(v_ - 0.5) / 0.15, 0, 1) > 0
c0 = 0.075 + 0.012 * n2 + 0.03 * tread * np.clip(0.6 + 0.4 * n2, 0, 1) - 0.04 * gro
bead = np.exp(-((np.minimum(v_, 1 - v_) - 0.20) / 0.012) ** 2)
put("tyre", np.stack([c0 * 1.04, c0, c0 * 0.96], -1), -40 * gro + 14 * bead + 1.5 * n1, np.clip(0.85 - 0.08 * tread, 0, 1))
(x, y, w, hh), _ = L.SURF["tyre"]
t = Image.new("L", (w, hh), 0)
d_ = ImageDraw.Draw(t)
f_ = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 22)
for q in (30, 270):
    d_.text((q, hh * 0.80), "SPEEDSEAT", font=f_, fill=255)
t = np.asarray(t).astype(np.float32) / 255
C[y:y + hh, x:x + w] += 0.07 * t[..., None]
H[y:y + hh, x:x + w] += 14 * t
(yy, xx), w, hh = grid("cloth")
wv = np.sin(xx * math.pi / 2.5) * np.sin(yy * math.pi / 2.5)
fold = noise(hh, w, 14, 70, 18)
put("cloth", 0.72 + 0.05 * wv + 0.05 * fold, 4 * wv + 14 * fold, 0.92)
(yy, xx), w, hh = grid("duct")
v_ = 1 - yy / hh
rings = (np.abs((v_ * 9) % 1 - 0.5) < 0.03).astype(np.float32)
c0 = np.clip((v_ - 0.02) / 0.98, 0, 1) ** 1.9 * 0.60 + 0.012
put("duct", np.stack([c0, c0 * 1.01, c0], -1) * (1 - 0.35 * rings[..., None]), -14 * rings, 0.42)
(yy, xx), w, hh = grid("plain")
n1, n2, st = noise(hh, w, 3, 30, 20), noise(hh, w, 30, 200, 21), gaussian_filter1d(noise(hh, w, 1.5, 6, 22), 24, axis=1)
ln = ((xx % 160 < 2) | (np.abs(yy - hh / 2) < 1)).astype(np.float32)
rv = (np.hypot((xx % 160) - 8, (yy % 12) - 6) < 1.6).astype(np.float32)
g_ = np.array(GREY, np.float32) / 255
put("plain", g_ * (1 + 0.02 * n2 - 0.035 * np.clip(st, 0, 2) - 0.25 * ln - 0.12 * rv)[..., None], -16 * ln - 8 * rv, 0.47)
put("gloss", 0.90, 0, 0.12)

MM = 0.050
dy, dx = np.gradient(gaussian_filter(H, 0.55) * MM)
n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
n /= np.linalg.norm(n, axis=-1, keepdims=True)
u8 = lambda a: (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)      # noqa: E731
cav = np.clip((gaussian_filter(H, 4) - H) / 40, 0, 1)
Image.fromarray(u8(C)).save(os.path.join(OUT, "T_Eurofighter_Livery.png"))
Image.fromarray(u8(n * 0.5 + 0.5)).save(os.path.join(OUT, "T_Eurofighter_Livery_N.png"))
Image.fromarray(np.dstack([u8(1 - 0.6 * cav), u8(R), u8(M)])).resize((2048, 2048), Image.BOX).save(os.path.join(OUT, "T_Eurofighter_Livery_ORM.png"))
print("LIVERY_DONE", OUT)
