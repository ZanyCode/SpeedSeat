"""Paint for the Eurofighter: one 4096 atlas with four planar views (see UV layout in build_eurofighter.py).

Rows (fraction of the height, from the top): 0-0.36 top view, 0.36-0.62 underside, 0.62-0.81 left side, 0.81-1 right side.
Everything is drawn in metres of the aircraft (x forward, y left, z up). Own drawing; the proportions follow the
public-domain line drawing by Inductiveload (Wikimedia Commons).

Run: python Tools/make_eurofighter_livery.py [out.png]
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

N = 4096
X0, X1 = -7.2, 9.3
VIEWS = {"top": (0.00, 0.36, -5.7, 5.7), "bot": (0.36, 0.62, -5.7, 5.7),
         "left": (0.62, 0.81, -1.6, 3.6), "right": (0.81, 1.00, -1.6, 3.6)}
S = 0.0157          # metres per pixel of the drawing
CX, CZ = 1452, 250  # drawing pixel of the centre of gravity (side view)

GREY = (120, 127, 132)
GREY_D = (101, 107, 112)
RADOME = (86, 91, 96)
LINE = (78, 84, 88)
LINE_L = (102, 109, 114)

img = Image.new("RGB", (N, N), GREY)
d = ImageDraw.Draw(img)


def P(view, x, v):
    r0, r1, lo, hi = VIEWS[view]
    u = (x - X0) / (X1 - X0)
    t = (hi - v) / (hi - lo)
    return u * N, (r0 + t * (r1 - r0)) * N


def sx(px):          # side-view pixel -> x
    return (CX - px) * S


def tx(px):          # plan-view pixel -> x (the plan is drawn 10 px further right)
    return (CX + 10 - px) * S


def sz(py):
    return (CZ - py) * S


def poly(view, pts, fill=None, line=None, w=3):
    q = [P(view, *p) for p in pts]
    if fill:
        d.polygon(q, fill=fill)
    if line:
        d.line(q + [q[0]], fill=line, width=w, joint="curve")


def seg(view, pts, col=LINE, w=3):
    d.line([P(view, *p) for p in pts], fill=col, width=w, joint="curve")


def both(view, pts, **k):
    poly(view, pts, **k)
    poly(view, [(x, -y) for x, y in pts], **k)


def bseg(view, pts, **k):
    seg(view, pts, **k)
    seg(view, [(x, -y) for x, y in pts], **k)


h = lambda px: px * S
# ---- radome: darker, with a clean ring
for v in VIEWS:
    lo, hi = VIEWS[v][2:]
    if v in ("top", "bot"):
        lo, hi = -0.7, 0.7
    else:
        lo, hi = -1.2, 1.2
    poly(v, [(sx(1003), lo), (9.3, lo), (9.3, hi), (sx(1003), hi)], fill=RADOME)
    seg(v, [(sx(1003), lo), (sx(1003), hi)], w=4)

# ---- wings: slats, flaperons, ribs, walkway
for v in ("top", "bot"):
    both(v, [(tx(1272), h(74)), (tx(1612), h(339)), (tx(1626), h(339)), (tx(1322), h(74))], fill=GREY_D, line=LINE)
    both(v, [(tx(1641), h(80)), (tx(1663), h(339)), (tx(1696), h(339)), (tx(1709), h(80))], line=LINE, w=4)
    bseg(v, [(tx(1652), h(210)), (tx(1703), h(212))], w=4)
    for f in (0.2, 0.45, 0.7):
        y = h(74 + (339 - 74) * f)
        xl = tx(1322 + (1626 - 1322) * f)
        bseg(v, [(xl, y), (tx(1641 + 22 * f), y)], col=LINE_L)
    bseg(v, [(tx(1480), h(74)), (tx(1648), h(300))], col=LINE_L)
    bseg(v, [(tx(1560), h(74)), (tx(1655), h(300))], col=LINE_L)
    # canards: bare leading edge
    both(v, [(tx(1033), h(34)), (tx(1122), h(123)), (tx(1131), h(123)), (tx(1045), h(34))], fill=GREY_D, line=LINE_L)

# ---- fuselage frames and access panels
for px in (1060, 1130, 1187, 1239, 1346, 1438, 1549, 1600, 1718):
    seg("top", [(sx(px), -h(72)), (sx(px), h(72))], col=LINE_L)
    seg("bot", [(sx(px), -h(80)), (sx(px), h(80))], col=LINE_L)
    for v in ("left", "right"):
        seg(v, [(sx(px), sz(330)), (sx(px), sz(206))], col=LINE_L)
for v in ("left", "right"):
    seg(v, [(sx(1140), sz(262)), (sx(1650), sz(263))])
    seg(v, [(sx(1155), sz(210)), (sx(1600), sz(221))])
    for px in (1358, 1399, 1458, 1511):
        x0, y0 = P(v, sx(px), sz(226))
        x1, y1 = P(v, sx(px + 25), sz(249))
        d.rounded_rectangle([min(x0, x1), y0, max(x0, x1), y1], radius=12, outline=LINE, width=3)
    # heat exchanger grille above the intake, boundary-layer slots
    for i in range(9):
        seg(v, [(sx(1242 + i * 3.6), sz(263)), (sx(1242 + i * 3.6), sz(281))], col=(52, 56, 60), w=5)
    # fin: leading-edge cap, rudder line, dielectric tip
    poly(v, [(sx(1795), sz(60)), (sx(1890), sz(60)), (sx(1890), sz(25)), (sx(1795), sz(25))], fill=RADOME)
    seg(v, [(sx(1795), sz(60)), (sx(1890), sz(60))], w=4)
    seg(v, [(sx(1838), sz(62)), (sx(1745), sz(217))], w=5)
    seg(v, [(sx(1648), sz(180)), (sx(1810), sz(62))], col=LINE_L)
    seg(v, [(sx(1650), sz(168)), (sx(1668), sz(197)), (sx(1757), sz(197))], col=LINE_L)
    # walk/rescue marks: small yellow triangle and no-step dashes
    poly(v, [(sx(1112), sz(222)), (sx(1124), sz(222)), (sx(1118), sz(232))], fill=(196, 160, 40))
# dorsal airbrake behind the canopy
poly("top", [(sx(1282), h(20)), (sx(1390), h(20)), (sx(1390), -h(20)), (sx(1282), -h(20))], line=LINE, w=4)
# main gear and nose gear doors
both("bot", [(sx(1410), h(20)), (sx(1500), h(20)), (sx(1500), h(76)), (sx(1410), h(76))], line=LINE, w=4)
poly("bot", [(sx(1190), h(14)), (sx(1290), h(14)), (sx(1290), -h(14)), (sx(1190), -h(14))], line=LINE, w=4)


# ---- markings: crosses in metres, drawn on a square tile and squeezed into the view's pixel aspect
def cross(size=512):
    t = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    q = ImageDraw.Draw(t)
    c = size / 2
    for k in range(4):
        for col, a, b, r in (((235, 235, 232, 255), 0.085, 0.215, 0.50), ((20, 21, 23, 255), 0.055, 0.170, 0.455)):
            pts = []
            for rr, w in ((0.0, a), (0.16, a * 1.05), (0.32, (a + b) / 2 * 0.92), (r, b)):
                pts.append((rr, w))
            ring = [(rr, w) for rr, w in pts] + [(rr, -w) for rr, w in reversed(pts)]
            ang = k * np.pi / 2
            q.polygon([(c + size * (rr * np.cos(ang) - w * np.sin(ang)), c + size * (rr * np.sin(ang) + w * np.cos(ang)))
                       for rr, w in ring], fill=col)
    # black core over the four white roots
    for k in range(4):
        ang = k * np.pi / 2
        ring = [(0, 0.055), (0.2, 0.06), (0.32, 0.105), (0.455, 0.17), (0.455, -0.17), (0.32, -0.105), (0.2, -0.06), (0, -0.055)]
        q.polygon([(c + size * (r * np.cos(ang) - w * np.sin(ang)), c + size * (r * np.sin(ang) + w * np.cos(ang))) for r, w in ring],
                  fill=(20, 21, 23, 255))
    return t


def text(s, size=300, col=(28, 30, 33, 255)):
    f = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", size)
    b = f.getbbox(s)
    t = Image.new("RGBA", (b[2] - b[0] + 8, b[3] - b[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((4 - b[0], 4 - b[1]), s, font=f, fill=col)
    return t


def place(view, tile, x, v, width_m, height_m, flip):
    """flip: the view shows the aircraft with the nose to the right in the atlas; mirror for the side read nose-left."""
    a = P(view, x - width_m / 2, v + height_m / 2)
    b = P(view, x + width_m / 2, v - height_m / 2)
    t = tile.transpose(Image.FLIP_LEFT_RIGHT) if flip else tile
    t = t.resize((max(1, int(b[0] - a[0])), max(1, int(b[1] - a[1]))), Image.LANCZOS)
    img.paste(t, (int(a[0]), int(a[1])), t)


X = cross()
for v, flip in (("right", False), ("left", True)):
    place(v, X, sx(1288), sz(238), 0.52, 0.52, flip)
    a, b = ("72", "20")
    first, second = (sx(1288) - 0.62, sx(1288) + 0.62) if v == "right" else (sx(1288) + 0.62, sx(1288) - 0.62)
    place(v, text(a), first, sz(238), 0.46, 0.36, flip)
    place(v, text(b), second, sz(238), 0.46, 0.36, flip)
    # fin: black-red-gold flash and the seat's name
    x = sx(1772)
    for i, col in enumerate(((22, 22, 24), (170, 24, 28), (222, 172, 40))):
        poly(v, [(x - 0.35, sz(84) - 0.10 * i), (x + 0.35, sz(84) - 0.10 * i), (x + 0.35, sz(84) - 0.10 * (i + 1)), (x - 0.35, sz(84) - 0.10 * (i + 1))], fill=col)
    place(v, text("SPEEDSEAT"), sx(1714), sz(163), 1.0, 0.17, flip)
for v in ("top", "bot"):
    for sgn in (1, -1):
        place(v, X, tx(1585), sgn * h(235), 0.85, 0.85, False)

# ---- weathering: soot at the nozzles, faint streaks, panel tone variation
a = np.asarray(img).astype(np.float32) / 255
rng = np.random.default_rng(17)
low = np.asarray(Image.fromarray((rng.random((48, 96)) * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC)).astype(np.float32) / 255
streak = np.asarray(Image.fromarray((rng.random((1024, 24)) * 255).astype(np.uint8)).resize((N, N), Image.BICUBIC)).astype(np.float32) / 255
xs = np.linspace(X0, X1, N)[None, :]
soot = np.clip((-3.6 - xs) / 2.4, 0, 1)
a *= (1 + 0.05 * (low - 0.5) + 0.05 * (streak - 0.5) - 0.12 * soot)[..., None]
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "eurofighter", "T_Eurofighter_Livery.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(out)
print("LIVERY_DONE", out)
