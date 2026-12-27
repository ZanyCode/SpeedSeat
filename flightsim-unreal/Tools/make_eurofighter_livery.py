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
GREY, GREY_D, RADOME, LINE, LINE_L = (139, 146, 151), (127, 134, 139), (104, 110, 115), (66, 71, 75), (101, 107, 111)
IM = {"c": Image.new("RGB", (N, N), GREY), "h": Image.new("L", (N, N), 128), "r": Image.new("L", (N, N), 98), "m": Image.new("L", (N, N), 0), "g": Image.new("L", (N, N), 0)}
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
    if w:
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
    DR["c"].ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(v * 0.70) for v in c))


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


def skin(view, at, a, b, size, big=1.0, seed=0, loose=0.75):
    """Irregular panels: the field a x b (own coordinates, at() turns them into metres) is divided again and again at uneven
    places. Every panel gets its own grey, its own sheen, its own line weight and sometimes a row of fasteners."""
    q = np.random.default_rng(100 + seed)

    def panel_(a0, a1, b0, b1, deep):
        p = [at(a0, b0), at(a1, b0), at(a1, b1), at(a0, b1)]
        w, hh = math.dist(p[0], p[1]), math.dist(p[1], p[2])
        if max(w, hh) > size * big * (0.6 + 1.0 * q.random()) and min(w, hh) > 0.12 and (deep < 1 or max(w, hh) > 1.6 * size or q.random() < loose):
            t = 0.5 + (q.random() - 0.5) * 0.56
            if w > hh * (0.75 + 0.5 * q.random()):
                m = a0 + (a1 - a0) * t
                return panel_(a0, m, b0, b1, deep + 1), panel_(m, a1, b0, b1, deep + 1)
            m = b0 + (b1 - b0) * t
            return panel_(a0, a1, b0, m, deep + 1), panel_(a0, a1, m, b1, deep + 1)
        g = float(np.clip(q.normal(0, 5.4), -11, 11)) - (9 if q.random() < 0.08 else 0)
        warm = q.normal(0, 1.4)
        px = [P(view, *c) for c in p]
        DR["c"].polygon(px, fill=tuple(int(c + g + d) for c, d in zip(GREY, (warm, 0, -warm))))
        DR["r"].polygon(px, fill=int(np.clip(98 + q.normal(0, 17), 62, 150)))
        kind = q.random()
        w_, deep_, col = (3, 24, LINE) if kind < 0.22 else (2, 16, LINE) if kind < 0.60 else (1, 10, LINE_L)
        riv = 0.0 if q.random() < 0.35 else float(q.choice([0.034, 0.045, 0.060]))
        line(view, p + [p[0]], col, w_, deep_, 95 if w_ > 1 else 40, riv)
        if riv and q.random() < 0.25:                      # second row, where a frame lies below
            i = int(q.integers(0, 4))
            c = np.mean(p, axis=0)
            e = [tuple(np.asarray(v) + (c - np.asarray(v)) * 0.10) for v in (p[i], p[(i + 1) % 4])]
            line(view, e, tuple(int(x) for x in GREY), 0, 0, 0, riv)
    panel_(a[0], a[1], b[0], b[1], 0)


STREAKS = []                                               # view, x, across, length, width, strength, colour (0 soot, 1 brown oil)


def streak(view, x, v, ln, wd, amount, tone=0):
    STREAKS.append((view, x, v, ln, wd, amount * 1.2, tone))


def touch_up(view, x, v, w, hh, k):
    """paint put on by hand over a repair: another grey, more matt"""
    q = [(x + w * math.cos(t) * (0.42 + 0.13 * rng.random()), v + hh * math.sin(t) * (0.42 + 0.13 * rng.random())) for t in np.linspace(0, 2 * math.pi, 14)[:-1]]
    px = [P(view, *c) for c in q]
    DR["c"].polygon(px, fill=tuple(int(c + k) for c in GREY))
    DR["r"].polygon(px, fill=138)


def shade():
    k = int(rng.integers(-5, 5))
    return tuple(c + k for c in GREY)


SIDES, FLATS = ("left", "right"), ("top", "bot")
# ---- skins of the body: main frames at uneven distances, the same in all views, irregular panels between them
FR = (1003, 1034, 1088, 1112, 1165, 1212, 1239, 1312, 1346, 1410, 1438, 1521, 1549, 1636, 1652, 1744)
for i, (p0, p1) in enumerate(zip(FR, FR[1:])):
    m = lambda a, b: (a, b)      # noqa: E731
    for v, (b0, b1), sz_ in (("left", (sz(332), sz(196)), 0.85), ("right", (sz(332), sz(196)), 0.85), ("top", (-0.78, 0.78), 0.8), ("bot", (-1.28, 1.28), 0.9)):
        skin(v, m, (sx(p1), sx(p0)), (b0, b1), sz_, 1.0 if i % 3 else 1.5, 40 * i + {"left": 1, "right": 2, "top": 3, "bot": 4}[v])
        if v in ("left", "right"):
            line(v, [(sx(p1), b0), (sx(p1), b1)], w=3, deep=24, dirt=110, rivets=0.04)
        else:
            line(v, [(sx(p1), b0), (sx(p1), b1)], w=3, deep=24, dirt=110, rivets=0.04)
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

# ---- access doors: few, each with its own shape, size and fastening
for v in SIDES:
    line(v, [(sx(1155), sz(212)), (sx(1300), sz(214)), (sx(1600), sz(226)), (sx(1740), sz(240))], w=3, deep=22, rivets=0.045, side=-1)
    d = 0 if v == "left" else 1                            # the two sides are not mirror images
    for px, py, w, hh, r, riv in ((1041, 229, 21, 8, 0.02, 0.04), (1070, 256, 9, 9, 0.066, 0.05), (1096 + 6 * d, 231, 12, 17, 0.02, 0.035), (1143, 262, 31, 7, 0.05, 0.045), (1219, 219, 10, 10, 0.07, 0.05),
                                  (1357, 226, 47, 20, 0.05, 0.034), (1420, 252 - 8 * d, 14, 9, 0.02, 0.06), (1462, 239, 17, 26, 0.03, 0.036), (1530, 246 + 9 * d, 9, 6, 0.045, 0), (1566, 238, 52, 13, 0.02, 0.034),
                                  (1640, 262, 11, 11, 0.08, 0.045), (1700, 251, 25, 19, 0.06, 0.036), (1504, 290, 40, 8, 0.02, 0.04), (1380, 298, 13, 8, 0.05, 0.05), (1600, 296, 18, 6, 0.02, 0.05), (1238, 306, 26, 11, 0.02, 0.05)):
        panel(v, sx(px + w), sz(py + hh), sx(px), sz(py), r, riv, fill=shade())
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
    for px, y, w, hh, r in ((1068, -0.13, 34, 0.26, 0.02), (1122, -0.10, 14, 0.20, 0.09), (1335, 0.10, 44, 0.36, 0.04), (1340, -0.46, 22, 0.20, 0.02), (1508, 0.06, 62, 0.46, 0.05), (1512, -0.40, 30, 0.30, 0.02), (1590, -0.52, 88, 0.44, 0.05),
                            (1602, 0.18, 24, 0.20, 0.08), (1690, 0.10, 44, 0.42, 0.04), (1696, -0.44, 20, 0.30, 0.02), (1360, 0.70, 56, 0.16, 0.02), (1380, -0.84, 22, 0.18, 0.07), (1184, 0.36, 40, 0.20, 0.02), (1176, -0.60, 18, 0.26, 0.04)):
        panel(v, sx(px + w), y, sx(px), y + hh, r, 0.038, fill=shade())
    for s in (-1, 1):                           # drains
        for px in (1450, 1530, 1600):
            x_, y_ = P(v, sx(px), s * 0.05)
            DR["c"].ellipse([x_ - 4, y_ - 4, x_ + 4, y_ + 4], fill=(48, 50, 52))
            DR["g"].ellipse([x_ - 4, y_ - 4, x_ + 4, y_ + 4], fill=255)
for y in (-0.40, 0.40):                          # top: spine edges, panels
    line("top", [(sx(1262), y), (sx(1600), y * 0.92), (sx(1740), y * 0.7)], rivets=0.045)
for px, y, w, hh, r in ((1398, -0.16, 22, 0.32, 0.02), (1436, -0.10, 44, 0.20, 0.05), (1500, -0.17, 17, 0.34, 0.03), (1540, -0.12, 52, 0.24, 0.02), (1326, 0.46, 44, 0.20, 0.03), (1340, -0.68, 20, 0.22, 0.08), (1450, 0.42, 22, 0.30, 0.02), (1420, -0.66, 58, 0.20, 0.03), (1534, 0.46, 60, 0.20, 0.05), (1560, -0.62, 24, 0.20, 0.02), (1650, 0.3, 26, 0.26, 0.09)):
    panel("top", sx(px + w), y, sx(px), y + hh, r, 0.038, fill=shade())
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
    n_ = 0 if v == "wtop" else 7                          # spars run along the span, the skins between them are divided unevenly
    sp = (0.0, 0.17, 0.42, 0.58, 0.83, 1.0) if v == "wtop" else (0.0, 0.26, 0.37, 0.70, 1.0)
    wing = lambda q, g: (fr(q, 0.125) + (hi(q) - fr(q, 0.125)) * g, yy(q))      # noqa: E731
    for i, (g0, g1) in enumerate(zip(sp, sp[1:])):
        skin(v, wing, (-0.05, 1.0), (g0, g1), 0.95, 1.0 if i % 2 else 1.5, 700 + 10 * n_ + i)
        line(v, [wing(-0.05, g1), wing(1.0, g1)], w=2 + i % 2, deep=20, dirt=90, rivets=0.04)
    slat = lambda q, g: (le(q) + 0.15 + (fr(q, 0.115) - le(q) - 0.15) * g, yy(q))      # noqa: E731
    for q0, q1 in ((-0.05, 0.31), (0.31, 0.505), (0.505, 1.0)):
        k_ = shade()
        poly(v, [slat(q0, 0), slat(q1, 0), slat(q1, 1), slat(q0, 1)], k_, LINE, 2, 16, 60)
    flap = lambda q, g: (hi(q) + (te(q) - hi(q)) * g, yy(q))      # noqa: E731
    for q0, q1 in ((-0.05, 0.22), (0.22, 0.505), (0.505, 0.70), (0.70, 1.0)):
        poly(v, [flap(q0, 0), flap(q1, 0), flap(q1, 1.1), flap(q0, 1.1)], shade(), LINE if q0 != 0.22 else LINE_L, 2, 14, 60, rivets=0.05)
    line(v, [(hi(-0.1), yy(-0.1)), (hi(1), yy(1))], w=4, deep=24, dirt=120)
    line(v, [(hi(0.505), yy(0.505)), (te(0.505), yy(0.505))], w=3, deep=22)
    for q, f, w, d, r in ((0.08, 0.30, 0.62, 0.20, 0.03), (0.19, 0.46, 0.24, 0.24, 0.12), (0.33, 0.28, 0.50, 0.16, 0.02), (0.41, 0.57, 0.20, 0.34, 0.04), (0.60, 0.40, 0.34, 0.14, 0.02), (0.10, 0.66, 0.30, 0.42, 0.05), (0.74, 0.42, 0.15, 0.15, 0.075)):
        x_ = fr(q + 0.05, f if v == "wtop" else 0.95 - f)
        panel(v, x_ - w / 2, yy(q) + 0.05, x_ + w / 2, yy(q) + 0.05 + d, r, 0.038, fill=shade())
    for q in (0.15, 0.32, 0.62, 0.80):
        streak(v, hi(q) - 0.10, yy(q), 0.75, 0.07, 0.42, 1)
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
    fin = lambda a, py: (sx(fl(py) + 10 + (fh(py) - fl(py) - 10) * a), sz(py))      # noqa: E731
    for i, (a0, a1) in enumerate(((0.0, 0.30), (0.30, 0.72), (0.72, 1.0))):
        skin(v, fin, (a1, a0), (226, 64), 1.5, 1.0, 900 + i + (5 if v == "finl" else 0))
    for p0, p1 in ((230, 176), (176, 131), (131, 64)):
        poly(v, [(sx(fh(p0)), sz(p0)), (sx(fh(p1)), sz(p1)), (sx(ft(p1) + 4), sz(p1)), (sx(ft(p0) + 4), sz(p0))], shade(), LINE_L, 2, 12, 40, rivets=0.045)
    line(v, [(sx(fh(232)), sz(232)), (sx(fh(62)), sz(62))], w=4, deep=24, dirt=110)
    panel(v, sx(1748), sz(206), sx(1712), sz(184), 0.03, 0.05)
    panel(v, sx(1770), sz(140), sx(1752), sz(124), 0.03, 0.05)


# ---- repairs and where the dirt comes from: gun, vents, bleed slots, APU, drains, engine bays
for v in SIDES + FLATS:
    for _ in range(9):
        a_, b_ = sorted((L.PAINT[v][2][0] * 0.7, L.PAINT[v][2][1] * 0.7))
        touch_up(v, rng.uniform(-6.0, 5.6), rng.uniform(a_, b_), rng.uniform(0.10, 0.42), rng.uniform(0.07, 0.22), int(rng.choice([-11, -8, 7, 9])))
for v in ("wtop", "wbot"):
    for _ in range(8):
        y_ = rng.uniform(1.1, 4.6)
        a_, b_, _c = Q.wing_frac(y_)
        touch_up(v, rng.uniform(b_ + 0.6, a_ - 0.4), y_, rng.uniform(0.15, 0.5), rng.uniform(0.10, 0.26), int(rng.choice([-11, -8, 7, 9])))
for v in SIDES:
    streak(v, sx(1290), sz(272), 2.2, 0.22, 0.55)
    streak(v, sx(1690), sz(235), 1.2, 0.13, 0.75)
    streak(v, sx(1406), sz(236), 1.3, 0.10, 0.40, 1)
    streak(v, sx(1480), sz(262), 1.6, 0.07, 0.45, 1)
    streak(v, sx(1090), sz(240), 0.9, 0.05, 0.30, 1)
streak("right", sx(1195), sz(258), 1.9, 0.17, 0.80)            # gun port
streak("left", sx(1575), sz(246), 1.7, 0.17, 0.85)             # exhaust of the auxiliary power unit
for s_ in (-1, 1):
    for px in (1450, 1530, 1600):
        streak("bot", sx(px), s_ * 0.05, 1.7, 0.05, 0.65, 1)
    streak("bot", sx(1690), s_ * 0.3, 1.0, 0.34, 0.45)
    streak("bot", -0.72, s_ * 0.75, 1.5, 0.45, 0.32, 1)
    streak("top", sx(1330), s_ * 0.52, 1.8, 0.12, 0.35)
streak("right", sx(1195), sz(258), 0.35, 0.10, 0.6)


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
    dirt = np.clip(2.6 * run + 1.5 * fine + 0.60 * soft, 0, 0.55)
    kx, ky = w / (a1 - a0), hh / (L.PAINT[v][2][1] - L.PAINT[v][2][0])
    soil = np.zeros((2, hh, w), np.float32)
    lanes = gaussian_filter1d(noise(hh, w, 1.5, 14, 140 + i), 60, axis=1)
    lanes = np.clip(0.62 + 0.55 * lanes / (lanes.std() + 1e-6), 0.05, 1.5)
    for sv, x_, v_s, ln, wd, amount, tone in STREAKS:
        if sv != v:
            continue
        back = (x_ - np.linspace(a0, a1, w)[None, :]) / ln                       # 0 at the source, 1 at the end
        off = (np.linspace(L.PAINT[v][2][1], L.PAINT[v][2][0], hh)[:, None] - v_s) / (wd * 0.5 * (1 + 0.7 * np.clip(back, 0, 1)))
        soil[tone] += amount * np.where(back > 0, np.clip(1 - back, 0, 1) ** 1.3 * np.clip(back * 14, 0, 1), 0) * np.exp(-off ** 2) * lanes
    soil = np.clip(soil, 0, 0.8)
    xs = np.linspace(a0, a1, w)[None, :]
    soot = np.clip((-3.7 - xs) / 1.6, 0, 1) ** 1.5 if v in ("left", "right", "top", "bot") else 0
    lum = 1 + 0.028 * cloud + 0.016 * mid
    c = C[s] * lum[..., None]
    c = c * (1 - 0.55 * dirt[..., None]) + np.array([0.20, 0.18, 0.15]) * 0.12 * dirt[..., None]
    c = c * (1 - soil[0][..., None]) + np.array([0.075, 0.070, 0.066]) * soil[0][..., None]
    c = c * (1 - soil[1][..., None]) + np.array([0.19, 0.155, 0.115]) * soil[1][..., None]
    if not np.isscalar(soot):
        soot = soot * np.clip(0.62 + 0.10 * cloud + 0.05 * mid, 0, 1)
        c = c * (1 - 0.40 * soot[..., None])
    # touched-up patches in a slightly different grey
    patch = (noise(hh, w, 30, 160, 100 + i) > 2.35) * 0.05
    C[s] = c * (1 + patch[..., None])
    R[s] = np.clip(R[s] + 0.035 * cloud + 0.30 * dirt + 0.03 * mid + 0.30 * soil[0] - 0.10 * soil[1], 0.22, 0.9)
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
