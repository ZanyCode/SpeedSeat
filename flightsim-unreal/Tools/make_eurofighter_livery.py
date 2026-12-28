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
GREY, RADOME, EDGE = (107, 115, 124), (86, 92, 98), (88, 94, 101)      # medium blue-grey, linear about 0.17; dielectric nose and tips, leading edges
LINE, LINE_L = tuple(int(c * 0.46) for c in GREY), tuple(int(c * 0.74) for c in GREY)      # joints that can be opened, rows between skins
ROUGH = 134
LIP = tuple(int(c * 1.13) for c in GREY)
IM = {"c": Image.new("RGB", (N, N), GREY), "h": Image.new("L", (N, N), 128), "r": Image.new("L", (N, N), ROUGH), "m": Image.new("L", (N, N), 0), "g": Image.new("L", (N, N), 0),
      "j": Image.new("L", (N, N), 0)}
DR = {k: ImageDraw.Draw(v) for k, v in IM.items()}      # g = where dirt starts and runs aft, j = dirt that sits beside the joints: they are read from 25 m by it
rng = np.random.default_rng(8)


def P(view, a, b):
    (x, y, w, hh), (a0, a1), (b0, b1) = L.PAINT[view]
    return x + (a - a0) / (a1 - a0) * w, y + (1 - (b - b0) / (b1 - b0)) * hh


def scale(view):
    (_, _, w, _), (a0, a1), _ = L.PAINT[view]
    return w / (a1 - a0)


def line(view, pts, col=LINE, w=1, deep=16, dirt=22, rivets=0.0, side=1):
    q = [P(view, *p) for p in pts]
    if w:
        main = sum(col) < sum(LINE_L)
        if deep:
            DR["j"].line(q, fill=34 if main else 16, width=9 if main else 6, joint="curve")
            lip = [(a + 2, b + 2) for a, b in q]               # the far edge of the gap catches the light: recessed, not drawn on
            DR["c"].line(lip, fill=LIP, width=1, joint="curve")
        DR["c"].line(q, fill=col, width=w + (1 if main and deep else 0), joint="curve")
        DR["h"].line(q, fill=128 - int(deep * 1.5), width=w + (1 if deep else 0), joint="curve")
    if dirt:
        DR["g"].line(q, fill=dirt, width=w)
    if rivets:
        k, rivets = scale(view), rivets * (1.9 if view.startswith(("w", "c")) else 1.5)
        big = sum(col) < sum(LINE_L)                       # joints that carry load have the larger heads
        for (xa, ya), (xb, yb) in zip(q, q[1:]):
            ln = math.hypot(xb - xa, yb - ya)
            if ln < 1:
                continue
            nx, ny = -(yb - ya) / ln * 0.034 * k * side, (xb - xa) / ln * 0.034 * k * side
            for i in range(int(ln / (rivets * k))):
                t = (i + 0.5) * rivets * k / ln
                rivet(xa + (xb - xa) * t + nx, ya + (yb - ya) * t + ny, 1.5 if big else 1.0, 0.70 if big else 0.82)


def rivet(x, y, r=1.1, dark=0.76):
    DR["h"].ellipse([x - r, y - r, x + r, y + r], fill=108)
    c = IM["c"].getpixel((min(max(int(x), 0), N - 1), min(max(int(y), 0), N - 1)))
    DR["c"].ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(v * dark) for v in c))


def poly(view, pts, fill=None, col=LINE, w=1, deep=16, dirt=22, rivets=0.0, raised=0):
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
    if view in SIDES:                                       # a cover hides the frames that run under it
        DR["h"].rounded_rectangle(box, r * k, fill=128)
        fill = fill or GREY
    if fill:
        DR["c"].rounded_rectangle(box, r * k, fill=fill)
    if raised:
        DR["h"].rounded_rectangle(box, r * k, fill=128 + raised)
    DR["j"].rounded_rectangle([box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3], r * k + 3, outline=22, width=7)
    DR["c"].rounded_rectangle([box[0] + 2, box[1] + 2, box[2] + 2, box[3] + 2], r * k, outline=LIP, width=1)
    DR["c"].rounded_rectangle(box, r * k, outline=LINE, width=1)
    DR["h"].rounded_rectangle([box[0] - 1, box[1] - 1, box[2] + 1, box[3] + 1], r * k, outline=104, width=2)
    DR["g"].rounded_rectangle(box, r * k, outline=16, width=1)
    if rivets:
        m, s_ = 0.030 * k, rivets * 1.6 * k
        for i in range(int((box[2] - box[0] - 2 * m) / s_) + 1):
            for y in (box[1] + m, box[3] - m):
                rivet(box[0] + m + i * s_, y)
        for i in range(1, int((box[3] - box[1] - 2 * m) / s_) + 1):
            for x in (box[0] + m, box[2] - m):
                rivet(x, box[1] + m + i * s_)


STREAKS = []                                               # view, x, across, length, width, strength, colour (0 soot, 1 brown oil)


def streak(view, x, v, ln, wd, amount, tone=0):
    STREAKS.append((view, x, v, ln, wd, amount * 2.5, tone))


SIDES, FLATS = ("left", "right"), ("top", "bot")


def bolts(view, x, v, n=4, d=0.05):
    """a few big fasteners in a square, with a ring"""
    for i in range(n):
        a, b = P(view, x + d * (1 if i % 2 else -1), v + d * (1 if i // 2 else -1))
        rivet(a, b, 1.6)


# ---- body: gaps only where the real aircraft is put together or opened
def sheen(view, pts, k):
    """a skin with another finish: seen in the highlights, not in the colour"""
    DR["r"].polygon([P(view, *q) for q in pts], fill=ROUGH + max(-40, min(40, k * 4)))


def tone(view, pts, k, rough=0):
    """a skin painted at another time: neighbours differ a little in light and clearly in finish"""
    q = [P(view, *p) for p in pts]
    k = max(-0.06, min(0.05, k * 1.3)) * (0.45 if view.startswith("w") else 0.12 if view == "top" else 1.0)      # the finish tells the skins apart, not the grey
    DR["c"].polygon(q, fill=tuple(int(round(c * (1 + k * w))) for c, w in zip(GREY, (1.08, 1.0, 0.90))))
    DR["r"].polygon(q, fill=ROUGH + int(max(-62, min(62, rough * (4 if view.startswith("w") else 1.5 if view == "top" else 8)))))


def bars(view, x, v, rows=3, wd=0.16):
    """block of small print; on the wings both sides share one picture, there no letter could be read the right way round"""
    k = scale(view)
    a, b = P(view, x + wd / 2, v)
    for r in range(rows):
        q = a
        end = a + wd * k * (1 if r < rows - 1 else 0.6)
        while q < end:
            n = rng.integers(4, 12)
            DR["c"].rectangle([q, b + r * 5, min(q + n, end), b + r * 5 + 2], fill=(46, 50, 54))
            q += n + 3


def skins(view, pt, table, ln=0.05):
    """skins between spars and ribs: (across 0, 1, along 0, 1, tone, finish); a joint shows as hairline with one row of rivets"""
    for a0_, a1_, g0, g1, k, ro in table:
        tone(view, [pt(a0_, g0), pt(a1_, g0), pt(a1_, g1), pt(a0_, g1)], k, ro)
    for a0_, a1_, g0, g1, k, ro in table:
        if g1 < 0.99:
            line(view, [pt(a0_, g1), pt(a1_, g1)], LINE_L, 1, 13, 12, ln)
        if a1_ < 0.99:
            line(view, [pt(a1_, g0), pt(a1_, g1)], LINE_L, 1, 13, 10, ln)


JOINTS = (1003, 1212, 1438, 1636, 1744)                    # radome, front, centre and rear body, nozzle bay
for v, (b0, b1) in (("left", (-1.37, 1.447)), ("right", (-1.37, 1.447)), ("top", (-0.8, 0.8)), ("bot", (-1.3, 1.3))):
    for k_, (p0, p1) in zip((-6, 9, -8, 7), zip(JOINTS, JOINTS[1:])):
        sheen(v, [(sx(p1), b0), (sx(p0), b0), (sx(p0), b1), (sx(p1), b1)], k_)
    poly(v, [(sx(1003), b0), (9.6, b0), (9.6, b1), (sx(1003), b1)], RADOME, w=0)
    sheen(v, [(sx(1003), b0), (9.6, b0), (9.6, b1), (sx(1003), b1)], 14)
    if v in SIDES:                                         # skins of the body: along the frames, none like its neighbour
        for p0, p1, z0, z1, k, ro in ((1003, 1098, 200, 262, 0.018, 6), (1098, 1212, 228, 262, -0.014, -8), (1003, 1120, 262, 284, -0.02, 4), (1212, 1330, 215, 250, 0.022, 8), (1330, 1438, 205, 246, -0.018, -6),
                                      (1438, 1556, 200, 240, 0.014, 10), (1556, 1636, 205, 262, -0.024, -9), (1636, 1744, 205, 250, 0.020, 6)):
            tone(v, [(sx(p1), sz(z1)), (sx(p0), sz(z1)), (sx(p0), sz(z0)), (sx(p1), sz(z0))], k, ro)
        for p0, p1, z in ((1003, 1212, 262), (1212, 1330, 250), (1330, 1438, 246), (1438, 1556, 240), (1636, 1744, 250)):
            line(v, [(sx(p1), sz(z)), (sx(p0), sz(z))], LINE_L, 1, 11, 8, 0.05)
        for px, z0, z1 in ((1330, 205, 250), (1556, 200, 262)):
            line(v, [(sx(px), sz(z0)), (sx(px), sz(z1))], LINE_L, 1, 11, 8, 0.05)
    elif v == "top":                                       # spine: covers of its duct, shoulders beside it
        for p0, p1, k, ro in ((1262, 1356, 0.020, 8), (1356, 1420, -0.018, -6), (1420, 1500, 0.012, 4), (1500, 1590, -0.026, 9), (1590, 1668, 0.016, -7), (1668, 1762, -0.012, 6)):
            tone(v, [(sx(p1), -0.33), (sx(p0), -0.35), (sx(p0), 0.35), (sx(p1), 0.33)], k, ro)
            line(v, [(sx(p1), -0.33), (sx(p1), 0.33)], LINE_L, 1, 13, 14, 0.05)
        for sg, tab in ((1, ((1262, 1372, -0.022, 5), (1372, 1500, 0.018, -7), (1500, 1610, -0.012, 8), (1610, 1744, 0.020, -4))), (-1, ((1262, 1340, 0.014, -6), (1340, 1470, -0.020, 6), (1470, 1610, 0.022, 9), (1610, 1744, -0.016, -5)))):
            for p0, p1, k, ro in tab:
                tone(v, [(sx(p1), sg * 0.36), (sx(p0), sg * 0.37), (sx(p0), sg * 0.8), (sx(p1), sg * 0.8)], k, ro)
                line(v, [(sx(p1), sg * 0.36), (sx(p1), sg * 0.8)], LINE_L, 1, 13, 10, 0.05)
        for sg in (1, -1):                                 # shoulders beside the cockpit: the pilot looks down on them
            for p0, p1, k, ro in ((1006, 1064, -0.018, 7), (1064, 1122, 0.022, -7), (1122, 1182, -0.030, 8), (1182, 1262, 0.012, -5)):
                tone(v, [(sx(p1), sg * 0.12), (sx(p0), sg * 0.12), (sx(p0), sg * 0.8), (sx(p1), sg * 0.8)], k, ro)
                line(v, [(sx(p1), sg * 0.12), (sx(p1), sg * 0.8)], LINE, 1, 16, 14, 0.05)
            line(v, [(sx(1064), sg * 0.60), (sx(1262), sg * 0.64)], LINE_L, 1, 13, 10, 0.05)
            for p_ in (1086, 1148, 1215):
                panel(v, sx(p_) - 0.13, sg * 0.545 - 0.045, sx(p_) + 0.13, sg * 0.545 + 0.045, 0.02, 0.04)
                bars(v, sx(p_ + 16), sg * 0.545 + 0.03, 3, 0.12)
                streak(v, sx(p_) - 0.13, sg * 0.545, 0.6, 0.06, 0.14, 1)
    else:
        for p0, p1, y0, y1, k, ro in ((1444, 1556, -0.86, 0.0, -0.018, 7), (1556, 1744, 0.0, 0.80, 0.014, -5)):
            tone(v, [(sx(p1), y0), (sx(p0), y0), (sx(p0), y1), (sx(p1), y1)], k, ro)
    for px in JOINTS:
        line(v, [(sx(px), b0), (sx(px), b1)], dirt=30, rivets=0.055 if px > 1003 else 0.0)
FINE = tuple(int(c * 0.84) for c in GREY)                 # second scale: frames and stringers under the skin, each a hairline or only its row of fasteners
for v, d in (("left", 0), ("right", 3)):
    for i, px in enumerate(range(1022 + d, 1740, 23)):
        z0, z1 = ((203, 226), (226, 262), (262, 290), (212, 246), (246, 288))[(i * 2 + d) % 5]
        if abs(px - 1300) < 62 and z0 < 256 and z1 > 220:      # not through the markings
            z0, z1 = 257, 290
        line(v, [(sx(px), sz(z0)), (sx(px), sz(z1))], FINE, 1 if i % 3 else 0, 9, 0, 0.042)
    for i, (p0, p1, z) in enumerate(((1010, 1100, 246), (1045, 1206, 256), (1100, 1236, 226), (1366, 1440, 214), (1366, 1500, 232), (1440, 1630, 254), (1500, 1640, 222), (1560, 1740, 230), (1640, 1742, 262), (1445, 1740, 276), (1180, 1420, 296), (1240, 1440, 309))):
        line(v, [(sx(p1), sz(z + d)), (sx(p0), sz(z + d))], FINE, 1 if i % 2 else 0, 9, 0, 0.042)
for i, px in enumerate(range(1276, 1740, 26)):
    for sg in (1, -1):
        line("top", [(sx(px + 5 * sg), sg * 0.37), (sx(px + 5 * sg), sg * 0.8)], FINE, i % 2, 9, 0, 0.042)
        line("bot", [(sx(px - 4 * sg), sg * 0.10), (sx(px - 4 * sg), sg * (0.70 if i % 3 else 1.1))], FINE, (i + 1) % 2, 9, 0, 0.042)
for v in SIDES:
    d = 0 if v == "left" else 1                            # the two sides are not mirror images
    panel(v, sx(1098), sz(262), sx(1040), sz(228), 0.05, 0.045)                       # avionics bay
    panel(v, sx(1160), sz(268), sx(1108), sz(240), 0.05, 0.045)
    panel(v, sx(1392 + 14 * d), sz(238), sx(1378 + 14 * d), sz(226), 0.095, 0)        # refuelling and ground supply
    panel(v, sx(1600), sz(262), sx(1548), sz(238), 0.04, 0.05)                        # auxiliary gear box
    panel(v, sx(1728), sz(262), sx(1652), sz(240), 0.04, 0.05)                        # engine bay
    line(v, [(sx(1244), sz(268)), (sx(1300), sz(262)), (sx(1430), sz(259)), (sx(1600), sz(262)), (sx(1744), sz(268))], LINE_L)      # fairing of the wing root
    panel(v, sx(1294), sz(278.5), sx(1252), sz(267), 0.03, 0.045)                     # outlet louvre of the heat exchanger, its slats lie along the flow
    for i in range(5):
        line(v, [(sx(1290), sz(269.2 + i * 1.8)), (sx(1256), sz(269.2 + i * 1.8))], LINE, 2, 30, 14)
    for i in range(5):
        line(v, [(sx(1668 + i * 4), sz(228)), (sx(1670 + i * 4), sz(236))], (74, 77, 79), 2, 36, 40)
    a, b = sx(1130), sz(224)                               # rescue mark, steps
    poly(v, [(a - 0.06, b + 0.03), (a + 0.06, b + 0.03), (a, b - 0.055)], (196, 158, 48), (90, 90, 88), 1, 0, 0)
    for px in (1180, 1186, 1192):
        line(v, [(sx(px), sz(216)), (sx(px), sz(218.5))], (104, 107, 108), 1, 0, 0)
r13 = np.random.default_rng(13)
for v, zr, n_ in (("left", (200, 300), 16), ("right", (200, 300), 16), ("top", (-48, 48), 9), ("bot", (-70, 70), 16), ("finl", (80, 200), 6), ("finr", (80, 200), 6)):      # touched up with a brush: small patches of fresher or older grey
    for _ in range(n_):
        px, q_ = r13.uniform(1700, 1800) if v[0] == "f" else r13.uniform(1020, 1730), r13.uniform(*zr)
        c_ = (sx(px), sz(q_) if v in SIDES or v[0] == "f" else h(q_))
        wd, ht, f_ = r13.uniform(0.05, 0.22), r13.uniform(0.03, 0.09), r13.choice((0.95, 0.97, 1.03, 1.05))
        pts = [P(v, c_[0] + wd * math.cos(a) * r13.uniform(0.75, 1.1), c_[1] + ht * math.sin(a) * r13.uniform(0.75, 1.1)) for a in (2 * math.pi * i / 14 for i in range(14))]
        DR["c"].polygon(pts, fill=tuple(int(c * f_) for c in GREY))
        DR["r"].polygon(pts, fill=ROUGH + int(r13.choice((-12, 10))))
for v in SIDES:                                            # hatches and small print between the big doors; every second one swaps sides
    d = 0 if v == "left" else 1
    for i, (px, py, lx, lz) in enumerate(((1024, 262, 0.26, 0.20), (1062, 272, 0.34, 0.13), (1218, 236, 0.30, 0.24), (1236, 254, 0.40, 0.14), (1342, 228, 0.24, 0.17), (1398, 222, 0.42, 0.20), (1410, 250, 0.30, 0.15),
                                          (1468, 232, 0.46, 0.24), (1500, 250, 0.26, 0.16), (1530, 228, 0.22, 0.22), (1578, 224, 0.36, 0.18), (1622, 236, 0.24, 0.26), (1700, 230, 0.34, 0.20), (1712, 278, 0.40, 0.16), (1652, 284, 0.46, 0.18),
                                          (1190, 304, 0.44, 0.20), (1222, 314, 0.30, 0.14), (1258, 302, 0.36, 0.22), (1300, 306, 0.42, 0.18), (1345, 304, 0.30, 0.20), (1392, 306, 0.44, 0.17), (1530, 302, 0.40, 0.18), (1580, 298, 0.34, 0.18))):
        if i not in ((0, 3, 7, 11, 13, 15, 20) if d == 0 else (1, 5, 6, 10, 14, 17, 21)):
            continue
        hw, hh = lx / 2 / 0.0157 + 3, lz / 2 / 0.0157 + 2
        for mv in (0, 14, -14, 26, -26, 38, -38):          # never over the lettering
            c_ = px + 9 * d + mv
            if not any(abs(c_ - a) < hw + b and abs(py - e) < hh + g for a, e, b, g in ((1300, 238, 62, 17), (1227, 295, 15, 4), (1085, 270, 20, 3), (1180, 267, 14, 3), (1420, 262, 8, 3), (1362, 258, 11, 3), (1206, 214, 17, 3), (1130, 235, 9, 3), (1112, 228, 11, 3), (1622, 246, 10, 3), (1575, 239, 4, 3), (1668, 250, 14, 3))):
                break
        else:
            continue
        x_, z_ = sx(c_), sz(py)
        q = [(x_ - lx / 2, z_ - lz / 2), (x_ + lx / 2, z_ - lz / 2), (x_ + lx / 2, z_ + lz / 2), (x_ - lx / 2, z_ + lz / 2)]
        if i % 3:
            tone(v, q, (0.02, -0.03, 0.012, -0.018)[i % 4], (8, -9, 5, -6)[(i + d) % 4])
        panel(v, q[0][0], q[0][1], q[2][0], q[2][1], (0.02, 0.05, 0.03)[i % 3], 0.045)
        if i % 2:
            bars(v, x_ + 0.06, z_ - lz / 2 - 0.045, 2, 0.12)
        if i % 2 == 0:
            streak(v, x_ - lx / 2, z_ - lz * 0.2, 0.9, 0.06, 0.16, 1)
    line(v, [(sx(1165), sz(301)), (sx(1440), sz(301))], LINE_L, 1, 13, 14, 0.055)      # flank of the intake and the belly behind it
    for px in (1244, 1322, 1440, 1545):
        line(v, [(sx(px), sz(288)), (sx(px), sz(325))], LINE, 1, 16, 26, 0.055)
for s in (-1, 1):
    for i, (px, y_, lx, ly) in enumerate(((1100, 0.36, 0.40, 0.22), (1140, 0.42, 0.24, 0.20), (1190, 0.55, 0.44, 0.26), (1250, 0.48, 0.34, 0.30), (1300, 0.72, 0.50, 0.24), (1360, 0.30, 0.46, 0.32), (1372, 0.78, 0.36, 0.26), (1415, 0.55, 0.30, 0.22),
                                          (1520, 0.78, 0.50, 0.26), (1590, 0.84, 0.40, 0.22), (1660, 0.80, 0.52, 0.20), (1716, 0.76, 0.30, 0.18))):
        if i not in ((0, 3, 8, 10) if s > 0 else (1, 4, 6, 11)):
            continue
        x_ = sx(px)
        tone("bot", [(x_ - lx / 2, s * (y_ - ly / 2)), (x_ + lx / 2, s * (y_ - ly / 2)), (x_ + lx / 2, s * (y_ + ly / 2)), (x_ - lx / 2, s * (y_ + ly / 2))], (0.02, -0.03, 0.012, -0.018)[i % 4], (8, -9, 5, -6)[i % 4])
        panel("bot", x_ - lx / 2, min(s * (y_ - ly / 2), s * (y_ + ly / 2)), x_ + lx / 2, max(s * (y_ - ly / 2), s * (y_ + ly / 2)), 0.03, 0.045)
        bars("bot", x_ + 0.05, s * (y_ + ly / 2 + 0.05), 2, 0.14)
        if i % 3 == 0:
            streak("bot", x_ - lx / 2, s * y_, 1.1, 0.10, 0.22, 1)
    line("bot", [(sx(1165), s * 0.22), (sx(1440), s * 0.24)], LINE_L, 1, 13, 14, 0.055)
for px in (1244, 1322, 1395, 1440, 1545):
    line("bot", [(sx(px), -1.25), (sx(px), 1.25)], LINE, 1, 16, 26, 0.055)
for s in (-1, 1):                                          # belly: doors of the two engines, drains
    for p0, p1, y0, y1 in ((1556, 1634, 0.06, 0.62), (1642, 1738, 0.06, 0.60), (1444, 1548, 0.10, 0.50)):
        panel("bot", sx(p1), min(s * y0, s * y1), sx(p0), max(s * y0, s * y1), 0.05, 0.05)
        sheen("bot", [(sx(p1), s * y0), (sx(p0), s * y0), (sx(p0), s * y1), (sx(p1), s * y1)], 6 * s)
    line("bot", [(sx(1165), s * 0.70), (sx(1300), s * 0.98), (sx(1500), s * 1.02), (sx(1740), s * 0.9)], LINE_L)
    for px in (1450, 1600):
        x_, y_ = P("bot", sx(px), s * 0.05)
        DR["c"].ellipse([x_ - 3, y_ - 3, x_ + 3, y_ + 3], fill=(60, 62, 63))
        DR["g"].ellipse([x_ - 3, y_ - 3, x_ + 3, y_ + 3], fill=200)
panel("bot", sx(1160), -0.14, sx(1072), 0.14, 0.05, 0.045)
for y in (-0.36, 0.36):                                    # edges of the spine
    line("top", [(sx(1262), y), (sx(1600), y * 0.92), (sx(1744), y * 0.7)], LINE_L)
panel("top", sx(1500), -0.16, sx(1420), 0.16, 0.04, 0.05)
poly("top", [(sx(1284), h(20)), (sx(1391), h(20)), (sx(1391), -h(20)), (sx(1284), -h(20))], deep=24, dirt=40)

# ---- wings: slats, flaperons, one joint, tanks' covers below
for v in ("wtop", "wbot"):
    le = lambda q: Q.wing_frac(h(74) + (h(339) - h(74)) * q)[0]      # noqa: E731
    te = lambda q: Q.wing_frac(h(74) + (h(339) - h(74)) * q)[1]      # noqa: E731
    hi = lambda q: Q.wing_frac(h(74) + (h(339) - h(74)) * q)[2]      # noqa: E731
    yy = lambda q: h(74) + (h(339) - h(74)) * q      # noqa: E731
    fr = lambda q, f: le(q) + (te(q) - le(q)) * f      # noqa: E731
    sheen(v, [(fr(-0.1, 0.125), yy(-0.1)), (fr(1, 0.125), yy(1)), (hi(1), yy(1)), (hi(-0.1), yy(-0.1))], 5)
    sheen(v, [(hi(-0.1), yy(-0.1)), (hi(1), yy(1)), (te(1) - 0.1, yy(1)), (te(-0.1) - 0.1, yy(-0.1))], -8)
    pt = lambda q, g: (fr(q, 0.135) + (hi(q) - fr(q, 0.135)) * g, yy(q))      # noqa: E731  (0 = front spar, 1 = rear spar)
    if v == "wtop":
        skins(v, pt, ((-0.1, 0.24, 0, 0.36, 0.016, 7), (0.24, 0.52, 0, 0.30, -0.020, -8), (0.52, 0.80, 0, 0.42, 0.024, 5), (0.80, 1, 0, 0.42, -0.010, -6),
                      (-0.1, 0.13, 0.36, 1, -0.040, 34), (0.13, 0.52, 0.30, 0.66, 0.008, 9), (0.52, 0.71, 0.42, 1, -0.024, -9), (0.71, 1, 0.42, 1, 0.012, 7),
                      (0.13, 0.31, 0.66, 1, 0.026, -5), (0.31, 0.52, 0.66, 1, -0.016, 8)))
    else:
        skins(v, pt, ((-0.1, 0.33, 0, 0.30, -0.014, 6), (0.33, 0.52, 0, 0.36, 0.018, -7), (0.52, 1, 0, 0.50, -0.020, 8), (-0.1, 0.33, 0.30, 1, 0.012, -6), (0.33, 0.52, 0.36, 1, -0.018, 7), (0.52, 0.76, 0.50, 1, 0.022, 5), (0.76, 1, 0.50, 1, -0.008, -8)))
    for i, q in enumerate((0.05, 0.18, 0.28, 0.37, 0.45, 0.58, 0.66, 0.735, 0.85, 0.925)):      # ribs
        line(v, [pt(q, (0, 0.30, 0)[i % 3]), pt(q, (1, 1, 0.66)[i % 3])], tuple(int(c * 0.84) for c in GREY), i % 2, 9, 0, 0.042)
    for g0, qa, qb in ((0.18, 0.0, 0.52), (0.50, 0.14, 0.52), (0.22, 0.52, 1.0), (0.72, 0.52, 1.0), (0.83, 0.14, 0.52)):      # rows over the stringers
        line(v, [pt(qa, g0), pt(qb, g0)], LINE_L, 0, 0, 0, 0.06)
    tone(v, [(le(-0.1), yy(-0.1)), (le(0.52), yy(0.52)), (fr(0.52, 0.115), yy(0.52)), (fr(-0.1, 0.115), yy(-0.1))], 0.030, -10)      # slats, flaps
    tone(v, [(le(0.52), yy(0.52)), (le(1), yy(1)), (fr(1, 0.115), yy(1)), (fr(0.52, 0.115), yy(0.52))], 0.018, -6)
    poly(v, [(le(-0.1) + 0.1, yy(-0.1)), (le(1) + 0.1, yy(1)), (fr(1, 0.022), yy(1)), (fr(-0.1, 0.022), yy(-0.1))], EDGE, w=0)      # leading edge
    tone(v, [(hi(-0.1), yy(-0.1)), (hi(0.505), yy(0.505)), (te(0.505) - 0.1, yy(0.505)), (te(-0.1) - 0.1, yy(-0.1))], -0.026, 6)
    tone(v, [(hi(0.505), yy(0.505)), (hi(1), yy(1)), (te(1) - 0.1, yy(1)), (te(0.505) - 0.1, yy(0.505))], 0.010, -5)
    for q, g, ln_, wd_ in ((0.20, 0.22, 0.26, 0.17), (0.42, 0.80, 0.22, 0.15), (0.63, 0.24, 0.20, 0.13), (0.86, 0.66, 0.18, 0.12)):      # hatches with their run-off
        x_, y_ = pt(q, g)
        panel(v, x_ - ln_ / 2, y_ - wd_ / 2, x_ + ln_ / 2, y_ + wd_ / 2, 0.03, 0.04)
        streak(v, x_ - ln_ / 2, y_, 0.40, 0.03, 0.10, 1)
        bars(v, x_ + 0.02, y_ + wd_ / 2 + 0.07, 3)
    for q in (0.24, 0.52, 0.77):                           # the slats in four pieces, seen from the cockpit too
        line(v, [(le(q), yy(q)), (fr(q, 0.115), yy(q))], LINE, 1, 20, 24)
    for f_ in (0.030, 0.095):
        line(v, [(fr(0, f_), yy(0)), (fr(1, f_), yy(1))], LINE_L, 0, 0, 0, 0.05)
    for q in (0.06, 0.29, 0.47, 0.60, 0.79, 0.95):         # tracks of the slats
        streak(v, fr(q, 0.12), yy(q), 0.25, 0.022, 0.12)
    line(v, [(fr(0, 0.115), yy(0)), (fr(1, 0.115), yy(1))], deep=24, dirt=40)
    line(v, [(hi(-0.1), yy(-0.1)), (hi(1), yy(1))], deep=24, dirt=50)
    line(v, [(hi(0.505), yy(0.505)), (te(0.505), yy(0.505))], deep=20)
    line(v, [(fr(0, 0.135), yy(0)), (fr(1, 0.135), yy(1))], LINE_L, 0, 0, 0, rivets=0.055)
    line(v, [(hi(0) + 0.05, yy(0)), (hi(1) + 0.05, yy(1))], LINE_L, 0, 0, 0, rivets=0.055)
    line(v, [(le(0.52), yy(0.52)), (hi(0.52), yy(0.52))], LINE_L, 1, 10, 0, 0.055)
    if v == "wbot":
        for q0, f, w, d in ((0.10, 0.45, 0.70, 0.36), (0.33, 0.45, 0.60, 0.30)):
            x_ = fr(q0 + 0.05, f)
            panel(v, x_ - w / 2, yy(q0) + 0.05, x_ + w / 2, yy(q0) + 0.05 + d, 0.05, 0.045)
    for q, k in ((0.10, 0.24), (0.27, 0.13), (0.43, 0.20), (0.62, 0.24), (0.78, 0.12), (0.91, 0.18)):      # grease of the hinges
        streak(v, hi(q) - 0.02, yy(q), 0.42, 0.026, k * 0.8, 1)
    if v == "wtop":                                        # edge of the walkway
        w0 = [pt(-0.02, 0.38), pt(0.125, 0.38), pt(0.125, 0.98), pt(-0.02, 0.98)]
        line(v, w0, (44, 47, 50), 9, 0, 0)
        w1 = [pt(0.150, 0.36), pt(0.150, 0.99)]
        line(v, w1, (44, 47, 50), 3, 0, 0)
        for g in (0.48, 0.66, 0.84):
            bars(v, pt(0.19, g)[0], yy(0.165), 4, 0.20)
# main gear and nose gear doors
for s in (1, -1):
    x0, x1 = -0.70, 0.12
    poly("bot", [(x0, s * 0.055), (x1, s * 0.055), (x1, s * 0.902), (x0, s * 0.902)], deep=24, dirt=40)
    poly("bot", [(sx(1226) - 1.62, 0), (sx(1226) + 0.14, 0), (sx(1226) + 0.14, s * 0.21), (sx(1226) - 1.62, s * 0.21)], deep=24, dirt=40)
for v in ("bot", "wbot"):                                  # the leg's door is a trapezium, its corners stay with the inner door
    for s in ((1, -1) if v == "bot" else (1,)):
        for x_, k in ((-0.70, 1), (0.12, -1)):
            line(v, [(x_, s * 1.59), (x_, s * 1.27), (x_ + k * 0.26, s * 0.902)], deep=24, dirt=30)
        line(v, [(-0.70, s * 0.902), (0.12, s * 0.902)], deep=24, dirt=30)
line("wbot", [(-0.70, 1.59), (0.12, 1.59)], deep=24, dirt=40)

# ---- canard: one skin on a spindle, dark leading edge
cle = lambda q: tx(1033) + (tx(1122) - tx(1033)) * q      # noqa: E731
cte = lambda q: tx(1130) + (tx(1154) - tx(1130)) * q      # noqa: E731
cp = lambda q, g: (cle(q) + (cte(q) - cle(q)) * g, h(34) + h(89) * q)      # noqa: E731
for q0, q1, g0, g1, k, ro in ((0, 0.34, 0.12, 0.62, 0.020, 8), (0.34, 1.05, 0.12, 0.62, -0.022, -8), (0, 0.55, 0.62, 1.1, -0.030, 6), (0.55, 1.05, 0.62, 1.1, 0.016, -6)):
    tone("canard", [cp(q0, g0), cp(q1, g0), cp(q1, g1), cp(q0, g1)], k, ro)
poly("canard", [cp(-0.1, -0.2), cp(1.05, -0.2), cp(1.05, 0.06), cp(-0.1, 0.06)], EDGE, w=0)
line("canard", [cp(0, 0.12), cp(1, 0.12)], LINE, 1, 16, 14, 0.05)
line("canard", [cp(0, 0.62), cp(1, 0.62)], LINE_L, 1, 13, 14, 0.05)
line("canard", [cp(0.34, 0.12), cp(0.34, 0.62)], LINE_L, 1, 13, 10, 0.05)
line("canard", [cp(0.55, 0.62), cp(0.55, 1)], LINE_L, 1, 13, 10, 0.05)
for q, g, k in ((0.10, 0.70, 0.22), (0.45, 0.64, 0.14), (0.78, 0.64, 0.12)):
    streak("canard", *cp(q, g), 0.5, 0.05, k, 1)

# ---- fin: rudder, tip, leading edge
for v in ("finl", "finr"):
    fl = lambda py: 1613 + (191 - py) * (1800 - 1613) / (191 - 55.5)      # noqa: E731
    fh = lambda py: 1745 + (217 - py) * (1838 - 1745) / (217 - 62)      # noqa: E731
    poly(v, [(sx(1780), sz(62)), (sx(1900), sz(62)), (sx(1900), sz(20)), (sx(1780), sz(20))], RADOME, w=0)
    fp = lambda py, g: (sx(fl(py) + 12 + (fh(py) - fl(py) - 12) * g), sz(py))      # noqa: E731
    for p0, p1, g0, g1, k, ro in ((62, 104, 0, 1, 0.018, 6), (104, 150, 0, 0.55, -0.020, -7), (104, 138, 0.55, 1, 0.010, 8), (150, 232, 0, 0.55, 0.022, 5), (138, 232, 0.55, 1, -0.012, -8)):
        tone(v, [fp(p0, g0), fp(p0, g1), fp(p1, g1), fp(p1, g0)], k, ro)
        line(v, [fp(p1, g0), fp(p1, g1)], LINE_L, 1, 13, 10, 0.05)
    line(v, [fp(104, 0.55), fp(214, 0.55)], LINE_L, 1, 13, 10, 0.05)
    tone(v, [(sx(fh(232)), sz(232)), (sx(fh(62)), sz(62)), (sx(1900), sz(62)), (sx(1900), sz(232))], -0.024, 7)
    poly(v, [(sx(fl(232) - 60), sz(232)), (sx(fl(62) - 60), sz(62)), (sx(fl(62) + 9), sz(62)), (sx(fl(228) + 12), sz(228))], EDGE, w=0)      # leading edge
    for g in (0.27, 0.78):
        line(v, [fp(108, g), fp(210, g)], LINE_L, 0, 0, 0, 0.06)
    for py, k in ((84, 0.16), (122, 0.22), (158, 0.13), (196, 0.24)):
        streak(v, sx(fh(py)) - 0.02, sz(py), 0.55, 0.05, k, 1)
    line(v, [(sx(1780), sz(62)), (sx(1900), sz(62))])
    line(v, [(sx(fh(232)), sz(232)), (sx(fh(62)), sz(62))], deep=24, dirt=40)
    line(v, [(sx(fl(228) + 12), sz(228)), (sx(fl(62) + 9), sz(62))], LINE_L, 1, 12, 0, 0.055)
    line(v, [(sx(1600), sz(212)), (sx(1750), sz(214))], dirt=20, rivets=0.055)

# ---- where the dirt comes from: gun, grille, bleed slots, auxiliary power unit, drains, engine bays
for v in SIDES:
    streak(v, sx(1291), sz(272), 2.0, 0.19, 0.34)
    streak(v, sx(1690), sz(232), 1.1, 0.14, 0.42)
    streak(v, sx(1480), sz(262), 1.2, 0.04, 0.14, 1)
    for px, py, ln_, k in ((1098, 262, 0.8, 0.13), (1160, 268, 0.9, 0.16), (1392, 238, 0.7, 0.20), (1600, 262, 0.9, 0.18), (1330, 250, 0.6, 0.10)):
        streak(v, sx(px), sz(py) + 0.03, ln_, 0.035, k, 1)
streak("right", sx(1195), sz(258), 1.3, 0.12, 0.34)        # gun port
streak("left", sx(1575), sz(246), 1.3, 0.13, 0.38)         # exhaust of the auxiliary power unit
for s_ in (-1, 1):
    for px in (1450, 1600):
        streak("bot", sx(px), s_ * 0.05, 1.3, 0.035, 0.35, 1)
    streak("bot", sx(1690), s_ * 0.3, 0.9, 0.30, 0.22)
    streak("bot", -0.72, s_ * 0.75, 1.1, 0.35, 0.16, 1)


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


def stencil(view, s, x, v, hgt, flip, col=(44, 47, 50, 255)):
    hgt *= 2.3
    t = text(s, 120, col)
    place(view, t, x, v, hgt * t.width / t.height, hgt, flip)


X = cross()
for v, flip in (("right", False), ("left", True)):
    DR["r"].polygon([P(v, sx(1300) + a, sz(238) + b) for a, b in ((-0.95, -0.3), (0.95, -0.3), (0.95, 0.3), (-0.95, 0.3))], fill=205)      # matt lettering: no gloss washes it out
    place(v, X, sx(1300), sz(238), 0.52, 0.52, flip)
    d = 1 if v == "right" else -1
    place(v, text("72"), sx(1300) - d * 0.60, sz(238), 0.46, 0.35, flip)
    place(v, text("20"), sx(1300) + d * 0.60, sz(238), 0.46, 0.35, flip)
    for s, px, py, hg in (("RETTUNG", 1130, 235, 0.035), ("NICHT AUFTRETEN", 1206, 214, 0.03), ("ERDUNG", 1420, 262, 0.028), ("HYDRAULIK", 1362, 258, 0.028), ("BODENSTROM 115 V", 1085, 270, 0.028), ("HIER ANHEBEN", 1180, 267, 0.028),
                          ("LUFTEINLASS", 1222, 295, 0.036), ("TRIEBWERK", 1622, 266, 0.028), ("ÖL", 1575, 239, 0.028), ("FEUERLÖSCHER", 1690, 268, 0.028), ("SAUERSTOFF", 1112, 228, 0.026)):
        stencil(v, s, sx(px), sz(py), hg, flip)
    poly(v, [(sx(1186), sz(294)), (sx(1190), sz(294)), (sx(1199), sz(314)), (sx(1195), sz(314))], (168, 44, 38), w=0)      # danger mark behind the lip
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
J = gaussian_filter(np.asarray(IM["j"]).astype(np.float32) / 255, 2.2)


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
    run = lfilter([0.022], [1, -0.978], g[:, ::-1], axis=1)[:, ::-1]
    run = gaussian_filter1d(run, 3.0, axis=0)
    fine = lfilter([0.010], [1, -0.990], (noise(hh, w, 4, 30, 60 + i) > 1.7).astype(np.float32)[:, ::-1], axis=1)[:, ::-1]
    cloud = gaussian_filter1d(noise(hh, w, 90, 900, 80 + i), 260, axis=1)      # wide and drawn out along the airflow, never blotches
    cloud /= cloud.std() + 1e-6
    mid = gaussian_filter1d(noise(hh, w, 5, 34, 90 + i), 90, axis=1)
    mid /= mid.std() + 1e-6
    wing = v in ("wtop", "wbot", "canard")
    if wing:                                               # seen from the cockpit against the sun: long soft smears there look like a stretched picture
        mid, cloud = 0.25 * mid, 0.5 * cloud
    soft = gaussian_filter(g, 3.0)
    lanes2 = gaussian_filter1d(noise(hh, w, 4.5, 30, 160 + i), 150, axis=1)      # rain and air draw lines over every joint; none narrower than 8 cm, finer ones shimmer from some distance
    lanes2 = np.clip(lanes2 / (lanes2.std() + 1e-6), -2.5, 2.5)
    dirt = np.clip((1.0 if wing else 2.3) * run * np.clip(1 + 0.3 * lanes2, 0.1, 2.4) + (0.25 if wing else 0.80) * fine + 0.35 * soft, 0, 0.62)
    kx, ky = w / (a1 - a0), hh / (L.PAINT[v][2][1] - L.PAINT[v][2][0])
    soil = np.zeros((2, hh, w), np.float32)
    lanes = gaussian_filter1d(noise(hh, w, 3, 24, 140 + i), 60, axis=1)
    lanes = np.clip(0.62 + 0.55 * lanes / (lanes.std() + 1e-6), 0.05, 1.5)
    for sv, x_, v_s, ln, wd, amount, tone in STREAKS:
        if sv != v:
            continue
        back = (x_ - np.linspace(a0, a1, w)[None, :]) / ln                       # 0 at the source, 1 at the end
        off = (np.linspace(L.PAINT[v][2][1], L.PAINT[v][2][0], hh)[:, None] - v_s) / (wd * 0.5 * (1 + 0.7 * np.clip(back, 0, 1)))
        soil[tone] += amount * np.where(back > 0, np.clip(1 - back, 0, 1) ** 1.3 * np.clip(back * 14, 0, 1), 0) * np.exp(-off ** 2) * lanes
    soil = np.clip(soil, 0, 0.8)
    xs = np.linspace(a0, a1, w)[None, :]
    soot = np.clip((-2.7 - xs) / 2.0, 0, 1) ** 1.5 if v in ("left", "right", "top", "bot") else 0
    lum = 1 + 0.034 * cloud + 0.022 * mid + (0.004 if wing else 0.011) * lanes2 - 0.62 * J[s] * np.clip(0.9 + 0.12 * cloud, 0.5, 1.3)
    c = C[s] * lum[..., None]
    c = c * (1 - 0.55 * dirt[..., None]) + np.array([0.20, 0.18, 0.15]) * 0.12 * dirt[..., None]
    c = c * (1 - soil[0][..., None]) + np.array([0.075, 0.070, 0.066]) * soil[0][..., None]
    c = c * (1 - soil[1][..., None]) + np.array([0.19, 0.155, 0.115]) * soil[1][..., None]
    if not np.isscalar(soot):
        soot = soot * np.clip(0.66 + 0.16 * cloud + 0.045 * mid + 0.03 * lanes2, 0, 1)
        c = c * (1 - 0.86 * soot[..., None])
    C[s] = c
    R[s] = np.clip(R[s] + 0.030 * cloud + 0.35 * dirt + 0.040 * mid + 0.030 * lanes2 + 0.25 * J[s] + 0.30 * soil[0] - 0.05 * soil[1] + 0.13, 0.42, 0.95)
    # skins are never quite flat between the ribs
    H[s] += 0.8 * noise(hh, w, 26, 90, 120 + i)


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
grime = np.clip(0.17 + 0.035 * n2 + 0.025 * n1, 0, 1)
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
scuff = np.clip(gaussian_filter1d(noise(hh, w, 1.2, 8, 17), 9, axis=1) * 1.6, 0, 2)
c0 = 0.085 + 0.016 * n2 + 0.085 * tread * np.clip(0.6 + 0.5 * n2, 0, 1) + 0.035 * scuff * tread - 0.06 * gro + 0.03 * np.clip(n1, 0, 2) * ~tread * 0.4      # worn grey where it runs
bead = np.exp(-((np.minimum(v_, 1 - v_) - 0.20) / 0.012) ** 2)
side = np.abs(v_ - 0.5)
ribs = ((xx % 16) < 6) * (np.abs(side - 0.185) < 0.022)                                  # blocks on the shoulder
ringq = sum(np.exp(-((side - q) / 0.006) ** 2) for q in (0.235, 0.33, 0.36))
c0 = c0 + 0.035 * ringq + 0.03 * ribs
put("tyre", np.stack([c0 * 1.04, c0, c0 * 0.96], -1), -60 * gro + 14 * bead + 26 * ringq + 24 * ribs + 1.5 * n1, np.clip(0.85 - 0.08 * tread, 0, 1))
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
ln = ((xx % 240 < 1) | (np.abs(yy - hh / 2) < 1)).astype(np.float32)
rv = (np.hypot((xx % 240) - 8, (yy % 12) - 6) < 1.6).astype(np.float32)
g_ = np.array(GREY, np.float32) / 255
put("plain", g_ * (1 + 0.006 * n2 - 0.018 * np.clip(st, 0, 2) - 0.16 * ln - 0.04 * rv)[..., None], -14 * ln - 4 * rv, 0.47)
put("gloss", 0.90, 0, 0.12)

MM = 0.055
dy, dx = np.gradient(gaussian_filter(H, 0.7) * MM)
n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
n /= np.linalg.norm(n, axis=-1, keepdims=True)
u8 = lambda a: (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)      # noqa: E731
cav = np.clip((gaussian_filter(H, 4) - H) / 40, 0, 1)
Image.fromarray(u8(C)).save(os.path.join(OUT, "T_Eurofighter_Livery.png"))
Image.fromarray(u8(n * 0.5 + 0.5)).save(os.path.join(OUT, "T_Eurofighter_Livery_N.png"))
Image.fromarray(np.dstack([u8(1 - 0.6 * cav), u8(R), u8(M)])).resize((2048, 2048), Image.BOX).save(os.path.join(OUT, "T_Eurofighter_Livery_ORM.png"))

# close up: 2 m that repeat, 1024 px. Rows of countersunk fasteners at uneven distances, brushed paint, fine scratches. RG = normal, B = finish
T = 1024
r9 = np.random.default_rng(21)
yy, xx = np.mgrid[0:T, 0:T].astype(np.float32)


def tnoise(lo, hi, seed, ax=1.0):
    f_ = np.fft.rfft2(np.random.default_rng(seed).standard_normal((T, T)))
    r_ = np.hypot(np.fft.fftfreq(T)[:, None], np.fft.rfftfreq(T)[None, :] * ax)
    n_ = np.fft.irfft2(f_ * np.exp(-(r_ * lo) ** 2 * 2) * (1 - np.exp(-(r_ * hi) ** 2 * 2)), s=(T, T))
    return (n_ / n_.std()).astype(np.float32)


hh_ = 0.05 * tnoise(1.2, 5, 1) + 0.25 * tnoise(14, 60, 2)
bb = 0.10 * tnoise(1.2, 14, 3, 8.0) + 0.09 * tnoise(14, 120, 4, 3.0)
for v0, off, gap in ((96, 0, 64), (437, 5, 128), (726, 25, 64)):      # along the airflow, two of them double rows
    d_ = np.hypot((xx - off + gap / 2) % gap - gap / 2, yy - v0)
    hh_ += -0.35 * np.exp(-((d_ - 3.0) / 0.9) ** 2)
    bb += np.where(d_ < 3.0, 0.05, 0)
    if v0 in (437, 726):
        hh_ -= 2.4 * np.exp(-((yy - v0 - 14) / 1.1) ** 2)
        bb += 0.15 * np.exp(-((yy - v0 - 14) / 4) ** 2)
for u0, a_, b_ in ((210, 120, 437), (905, 726, 1024 + 96)):                                 # across it, never over the whole height
    in_ = ((yy - a_) % T) < b_ - a_
    d_ = np.where(in_, np.hypot(xx - u0, (yy - a_ + 32) % 64 - 32), 99)
    hh_ += -0.35 * np.exp(-((d_ - 3.0) / 0.9) ** 2)
    bb += np.where(d_ < 3.0, 0.05, 0)
sc = Image.new("L", (T, T), 0)
ds = ImageDraw.Draw(sc)
for _ in range(170):
    x_, y_, l_, a_ = r9.uniform(0, T), r9.uniform(0, T), r9.uniform(8, 60), r9.normal(0, 0.25)
    for ox in (-T, 0, T):
        for oy in (-T, 0, T):
            ds.line([x_ + ox, y_ + oy, x_ + ox + l_ * math.cos(a_), y_ + oy + l_ * math.sin(a_)], fill=int(r9.uniform(60, 190)), width=1)
bb -= 0.30 * np.asarray(sc).astype(np.float32) / 255
hh_ = gaussian_filter(hh_, 0.6, mode="wrap")
dx, dy = (np.roll(hh_, -1, 1) - np.roll(hh_, 1, 1)) * 0.10, (np.roll(hh_, -1, 0) - np.roll(hh_, 1, 0)) * 0.10
Image.fromarray(np.dstack([u8(0.5 - 0.5 * dx), u8(0.5 - 0.5 * dy), u8(0.5 + bb)])).save(os.path.join(OUT, "T_Ef_Detail.png"))
print("LIVERY_DONE", OUT)
