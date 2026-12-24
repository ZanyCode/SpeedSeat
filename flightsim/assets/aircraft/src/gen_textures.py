#!/usr/bin/env python3
"""Generates the aircraft textures of SpeedSeat Flight (run once, the PNGs are committed).

    python3 -I assets/aircraft/src/gen_textures.py   (from the flightsim/ folder)

Outputs (assets/aircraft/):
  cockpit_atlas.png  2048x2048 RGBA  instrument panel face (planar projection of the panel,
                                     1800 px/m) + placards / checklist / yoke emblem below.
                                     A = backlight mask (labels and displays glow at night).
  gauges.png         2048x2048 RGBA  4x4 cells of 512 px: static instrument dial faces
                                     (needles are drawn live by aircraft_gauges.gdshader).
  cabin_detail.png   1024x1024 RGBA  tileable detail: R leather grain, G fabric weave,
                                     B plastic stipple, A large-scale grime.
  paint_detail.png   1024x1024 RGBA  tileable detail: R paint mottling, G streaks (vertical),
                                     B fine grime speckle, A scratches.

Fonts: Liberation Sans (SIL OFL 1.1) and DejaVu Sans Mono (Bitstream Vera licence) from the
system font folders; only their rendered glyphs end up in the textures.
The panel layout constants below MUST match scripts/aircraft/model_cockpit.gd.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FONT_DIRS = ["/usr/share/fonts/truetype/liberation", "/usr/share/fonts/truetype/dejavu"]
RNG = np.random.default_rng(1720)


def font(name, size):
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return ImageFont.truetype(p, int(size))
    sys.exit("font missing: " + name)


def fb(size):
    return font("LiberationSans-Bold.ttf", size)


def fr(size):
    return font("LiberationSans-Regular.ttf", size)


def fm(size):
    return font("DejaVuSansMono-Bold.ttf", size)


# ---------------------------------------------------------------------------------------------
# Panel layout (body metres, panel face plane). Keep in sync with model_cockpit.gd.
# ---------------------------------------------------------------------------------------------
PX_PER_M = 1800.0
PANEL_X0 = -0.56      # atlas x = (x - PANEL_X0) * PX_PER_M
PANEL_Y0 = 0.30       # atlas y = (PANEL_Y0 - y) * PX_PER_M
PANEL_ROWS = 1080     # rows 0..1079 hold the panel

# id, x, y, dial size (m)  -- gauge cell index in gauges.png = id - 1
GAUGES = [
    ("ASI", -0.41, 0.17, 0.084), ("AI", -0.31, 0.17, 0.084), ("ALT", -0.21, 0.17, 0.084),
    ("TC", -0.41, 0.07, 0.084), ("HI", -0.31, 0.07, 0.084), ("VSI", -0.21, 0.07, 0.084),
    ("VOR", -0.11, 0.17, 0.072), ("VOR", -0.11, 0.07, 0.072),
    ("TACH", -0.415, -0.055, 0.072), ("FUEL", -0.205, -0.055, 0.054), ("OIL", -0.135, -0.055, 0.054),
    ("CLOCK", -0.49, 0.115, 0.05), ("VAC", -0.49, 0.045, 0.046),
    ("EGT", 0.245, 0.175, 0.058), ("ADF", 0.335, 0.175, 0.064),
]
STACK_X = 0.055
STACK_W = 0.178
# name, centre y, height
RADIOS = [("AUDIO", 0.236, 0.026), ("NAVCOM1", 0.192, 0.052), ("NAVCOM2", 0.136, 0.052),
          ("XPDR", 0.088, 0.038), ("AP", 0.046, 0.038)]
SWITCH_Y = -0.145
SWITCHES = [("BAT", -0.485), ("ALT", -0.465), ("AVN", -0.435), ("FUEL\nPUMP", -0.395), ("BCN", -0.365),
            ("LAND", -0.335), ("TAXI", -0.305), ("NAV", -0.275), ("STROBE", -0.245), ("PITOT\nHEAT", -0.215)]
CB_Y = -0.205
CB_X = [-0.42 + 0.026 * k for k in range(9)]
CB_LABELS = ["FLAP", "INST", "AVN\nFAN", "NAV\nCOM1", "NAV\nCOM2", "XPDR", "AP", "PITOT", "LTS"]
IGNITION = (-0.495, -0.215)
THROTTLE = (0.015, -0.105)
MIXTURE = (0.095, -0.105)
FLAP_SW = (0.175, -0.115)
FUEL_SHUTOFF = (0.055, -0.215)
PARK_BRAKE = (-0.115, -0.225)
GLOVEBOX = (0.235, -0.235, 0.505, -0.075)   # x0, y0, x1, y1
HOBBS = (0.40, 0.104)
ELT = (0.43, 0.178)
PRIMER = (-0.06, -0.215)


def to_px(x, y):
    return ((x - PANEL_X0) * PX_PER_M, (PANEL_Y0 - y) * PX_PER_M)


def m2px(v):
    return v * PX_PER_M


# ---------------------------------------------------------------------------------------------
# Tileable noise helpers
# ---------------------------------------------------------------------------------------------

def spectral_noise(n, beta, lo=0.0, hi=1e9, aniso=(1.0, 1.0), seed=None):
    """Periodic noise with power ~ 1/f^beta (FFT based, so it tiles)."""
    rng = np.random.default_rng(seed) if seed is not None else RNG
    fx = np.fft.fftfreq(n)[None, :] * n * aniso[0]
    fy = np.fft.fftfreq(n)[:, None] * n * aniso[1]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    amp = f ** (-beta / 2.0)
    amp[(f < lo) | (f > hi)] = 0.0
    amp[0, 0] = 0.0
    ph = rng.uniform(0, 2 * np.pi, (n, n))
    spec = amp * np.exp(1j * ph)
    img = np.real(np.fft.ifft2(spec))
    img -= img.min()
    img /= max(img.max(), 1e-9)
    return img


def worley(n, cells, seed=0):
    """Periodic F1/F2 cellular noise (returns F2 - F1, normalised)."""
    rng = np.random.default_rng(seed)
    pts = rng.uniform(0, 1, (cells, cells, 2))
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32) / n * cells
    cx = np.floor(xs).astype(int)
    cy = np.floor(ys).astype(int)
    f1 = np.full((n, n), 9.0, np.float32)
    f2 = np.full((n, n), 9.0, np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            gx = cx + dx
            gy = cy + dy
            p = pts[gy % cells, gx % cells]
            px = gx + p[..., 0]
            py = gy + p[..., 1]
            d = np.sqrt((xs - px) ** 2 + (ys - py) ** 2)
            f2 = np.where(d < f1, f1, np.minimum(f2, d))
            f1 = np.minimum(f1, d)
    e = f2 - f1
    e = np.clip(e / np.percentile(e, 98), 0, 1)
    return e


def to_u8(a):
    return np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------------------------
# cabin_detail.png / paint_detail.png
# ---------------------------------------------------------------------------------------------

def gen_cabin_detail():
    n = 1024
    # Leather: pebbled cells with soft crease lines.
    cells = worley(n, 64, seed=3)
    leather = 0.55 + 0.45 * np.clip(cells * 1.6, 0, 1) ** 0.6
    leather *= 0.85 + 0.15 * spectral_noise(n, 2.0, lo=8, seed=4)
    leather = (leather - leather.min()) / (leather.max() - leather.min())
    # Fabric: basket weave with thread noise.
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32)
    per = n / 128.0
    u = xs / per
    v = ys / per
    cu = np.floor(u)
    cv = np.floor(v)
    over = ((cu + cv) % 2.0)
    tu = 0.5 - 0.5 * np.cos((u - cu) * 2 * np.pi)
    tv = 0.5 - 0.5 * np.cos((v - cv) * 2 * np.pi)
    weave = np.where(over > 0.5, tv * (0.6 + 0.4 * tu), tu * (0.6 + 0.4 * tv))
    thread = spectral_noise(n, 1.0, lo=40, aniso=(1.0, 0.15), seed=5)
    fabric = 0.25 + 0.6 * weave + 0.25 * thread
    fabric = (fabric - fabric.min()) / (fabric.max() - fabric.min())
    # Plastic stipple: fine high-frequency bumps.
    stip = spectral_noise(n, 0.6, lo=120, hi=380, seed=6)
    stip = stip ** 1.5
    stip = (stip - stip.min()) / (stip.max() - stip.min())
    # Grime: large blotches.
    grime = spectral_noise(n, 3.0, lo=1, hi=60, seed=7)
    grime = np.clip((grime - 0.35) * 1.8, 0, 1)
    img = np.dstack([to_u8(leather), to_u8(fabric), to_u8(stip), to_u8(grime)])
    Image.fromarray(img, "RGBA").save(os.path.join(OUT, "cabin_detail.png"), optimize=True)


def gen_paint_detail():
    n = 1024
    mott = spectral_noise(n, 2.6, lo=1, hi=90, seed=11)
    streak = spectral_noise(n, 1.6, lo=1, hi=300, aniso=(1.0, 0.06), seed=12)
    streak = np.clip((streak - 0.3) * 1.6, 0, 1)
    speck = spectral_noise(n, 0.5, lo=150, seed=13)
    speck = np.clip((speck - 0.55) * 3.0, 0, 1)
    # Scratches: short thin random line segments.
    sc = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(sc)
    rng = np.random.default_rng(14)
    for _ in range(420):
        x, y = rng.uniform(0, n, 2)
        a = rng.uniform(0, np.pi)
        ln = rng.uniform(6, 40)
        dx, dy = math.cos(a) * ln, math.sin(a) * ln
        val = int(rng.uniform(60, 200))
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                d.line([(x + ox, y + oy), (x + dx + ox, y + dy + oy)], fill=val, width=1)
    scr = np.asarray(sc).astype(np.float32) / 255.0
    img = np.dstack([to_u8(mott), to_u8(streak), to_u8(speck), to_u8(scr)])
    Image.fromarray(img, "RGBA").save(os.path.join(OUT, "paint_detail.png"), optimize=True)


# ---------------------------------------------------------------------------------------------
# gauges.png
# ---------------------------------------------------------------------------------------------
CELL = 512
SS = 2                       # supersampling
C = CELL * SS
R = 0.9 * C / 2.0            # dial radius (g = 1) in supersampled pixels
WHITE = (236, 236, 230, 255)
FACE = (14, 14, 15, 255)
GREEN = (30, 190, 60, 255)
YELLOW = (240, 200, 30, 255)
RED = (225, 30, 25, 255)
ORANGE = (250, 140, 20, 255)


def pol(a_deg, r, cx=C / 2, cy=C / 2):
    a = math.radians(a_deg)
    return (cx + math.sin(a) * r * R, cy - math.cos(a) * r * R)


class Dial:
    def __init__(self):
        self.img = Image.new("RGBA", (C, C), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        # Matte black face with a faint radial sheen.
        ys, xs = np.mgrid[0:C, 0:C].astype(np.float32)
        r = np.sqrt((xs - C / 2) ** 2 + (ys - C / 2) ** 2) / R
        base = 15 + 9 * (1 - np.clip(r, 0, 1)) ** 2
        a = np.where(r <= 1.0, 255, 0).astype(np.uint8)
        arr = np.dstack([to_u8(base / 255), to_u8(base / 255), to_u8((base + 1) / 255), a])
        self.img = Image.fromarray(arr, "RGBA")
        self.d = ImageDraw.Draw(self.img)

    def tick(self, a, r0, r1, w, col=WHITE):
        self.d.line([pol(a, r0), pol(a, r1)], fill=col, width=int(w * R))

    def arc(self, a0, a1, r0, r1, col):
        bb = [C / 2 - r1 * R, C / 2 - r1 * R, C / 2 + r1 * R, C / 2 + r1 * R]
        self.d.arc(bb, a0 - 90, a1 - 90, fill=col, width=int((r1 - r0) * R))

    def text(self, s, x, y, size, col=WHITE, fnt=None, rot=0.0, anchor="mm"):
        f = (fnt or fb)(size * R)
        if rot == 0.0:
            self.d.text((x, y), s, font=f, fill=col, anchor=anchor, align="center")
            return
        w = int(size * R * (len(s) + 2))
        tmp = Image.new("RGBA", (w, w), (0, 0, 0, 0))
        ImageDraw.Draw(tmp).text((w / 2, w / 2), s, font=f, fill=col, anchor="mm")
        tmp = tmp.rotate(-rot, resample=Image.BICUBIC)
        self.img.alpha_composite(tmp, (int(x - w / 2), int(y - w / 2)))

    def ptext(self, s, a, r, size, col=WHITE, fnt=None):
        x, y = pol(a, r)
        self.text(s, x, y, size, col, fnt)

    def screws(self):
        pass

    def result(self):
        return self.img.resize((CELL, CELL), Image.LANCZOS)


def asi_angle(kt):
    return kt * 0.5 if kt < 40 else 20.0 + (kt - 40.0) * 1.95


def g_asi():
    g = Dial()
    g.arc(asi_angle(40), asi_angle(85), 0.70, 0.76, WHITE)          # flap range (approx.)
    g.arc(asi_angle(48), asi_angle(129), 0.76, 0.86, GREEN)
    g.arc(asi_angle(129), asi_angle(163), 0.76, 0.86, YELLOW)
    g.tick(asi_angle(163), 0.70, 0.98, 0.035, RED)
    for kt in range(40, 201, 5):
        big = kt % 10 == 0
        g.tick(asi_angle(kt), 0.86 if not big else 0.80, 0.97, 0.014 if not big else 0.022)
    for kt in range(40, 201, 20):
        g.ptext(str(kt), asi_angle(kt), 0.60, 0.15)
    g.text("AIRSPEED", C / 2, C / 2 - 0.30 * R, 0.085)
    g.text("KNOTS", C / 2, C / 2 + 0.30 * R, 0.085)
    return g.result()


def g_ai_ring():
    """Attitude indicator case overlay: transparent centre, bank scale ring."""
    img = Image.new("RGBA", (C, C), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    g = Dial.__new__(Dial)
    g.img = img
    g.d = d
    # Dark ring with a soft inner edge.
    bb = [C / 2 - R, C / 2 - R, C / 2 + R, C / 2 + R]
    d.ellipse(bb, outline=(20, 20, 22, 255), width=int(0.13 * R))
    for a in (-60, -30, 30, 60):
        g.tick(a, 0.84, 0.99, 0.035)
    for a in (-20, -10, 10, 20):
        g.tick(a, 0.87, 0.97, 0.02)
    for a in (-45, 45):
        x, y = pol(a, 0.93)
        d.regular_polygon((x, y, 0.035 * R), 3, rotation=-a + 180, fill=WHITE)
    x, y = pol(0, 0.91)
    d.polygon([(x, y + 0.06 * R), (x - 0.05 * R, y - 0.05 * R), (x + 0.05 * R, y - 0.05 * R)], fill=WHITE)
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    return img.resize((CELL, CELL), Image.LANCZOS)


def g_alt():
    g = Dial()
    for k in range(50):
        g.tick(k * 7.2, 0.86 if k % 5 else 0.76, 0.97, 0.014 if k % 5 else 0.026)
    for k in range(10):
        g.ptext(str(k), k * 36.0, 0.61, 0.2)
    # Kollsman window and 10k crosshatch window.
    x, y = C / 2 + 0.52 * R, C / 2
    g.d.rounded_rectangle([x - 0.16 * R, y - 0.075 * R, x + 0.16 * R, y + 0.075 * R], 0.02 * R, fill=(205, 205, 198, 255))
    g.text("29.92", x, y, 0.09, (20, 20, 20, 255), fm)
    g.text("ALT", C / 2, C / 2 - 0.30 * R, 0.09)
    g.text("100 FEET", C / 2, C / 2 + 0.36 * R, 0.065)
    g.text("CALIBRATED TO\n20,000 FEET", C / 2 - 0.30 * R, C / 2 + 0.05 * R, 0.04, (190, 190, 185, 255), fr)
    return g.result()


def g_tc():
    g = Dial()
    for a in (-90, -106, 90, 106):
        g.tick(a, 0.72, 0.92, 0.03)
    g.ptext("L", -112, 0.66, 0.13)
    g.ptext("R", 112, 0.66, 0.13)
    g.text("TURN COORDINATOR", C / 2, C / 2 - 0.42 * R, 0.07)
    g.text("2 MIN", C / 2, C / 2 + 0.17 * R, 0.07)
    g.text("NO PITCH\nINFORMATION", C / 2, C / 2 + 0.80 * R, 0.045, (200, 200, 195, 255))
    g.text("D.C.\nELEC.", C / 2 - 0.62 * R, C / 2 + 0.40 * R, 0.045, (200, 200, 195, 255))
    # Inclinometer tube (ball drawn by the shader).
    y = C / 2 + 0.46 * R
    g.d.rounded_rectangle([C / 2 - 0.42 * R, y - 0.085 * R, C / 2 + 0.42 * R, y + 0.085 * R], 0.085 * R,
                          fill=(210, 206, 190, 255))
    for xo in (-0.09, 0.09):
        g.d.line([(C / 2 + (xo) * R, y - 0.085 * R), (C / 2 + xo * R, y + 0.085 * R)], fill=(20, 20, 20, 255),
                 width=int(0.018 * R))
    return g.result()


def g_hi_card():
    g = Dial()
    for k in range(72):
        g.tick(k * 5.0, 0.84 if k % 2 else 0.76, 0.97, 0.014 if k % 2 else 0.022)
    names = {0: "N", 3: "3", 6: "6", 9: "E", 12: "12", 15: "15", 18: "S", 21: "21", 24: "24", 27: "W",
             30: "30", 33: "33"}
    for h, s in names.items():
        x, y = pol(h * 10.0, 0.58)
        g.text(s, x, y, 0.17 if len(s) == 1 else 0.15, ORANGE if s == "N" else WHITE, rot=h * 10.0)
    return g.result()


def g_vsi():
    g = Dial()
    def ang(fpm):
        return -90.0 + max(-2000, min(2000, fpm)) / 2000.0 * 170.0
    for f in range(-2000, 2001, 100):
        big = f % 500 == 0
        g.tick(ang(f), 0.86 if not big else 0.76, 0.97, 0.014 if not big else 0.026)
    for f in (5, 10, 15, 20):
        g.ptext(str(f), ang(f * 100), 0.6, 0.15)
        g.ptext(str(f), ang(-f * 100), 0.6, 0.15)
    g.ptext("0", -90, 0.6, 0.17)
    g.text("UP", C / 2 - 0.42 * R, C / 2 - 0.22 * R, 0.08)
    g.text("DOWN", C / 2 - 0.36 * R, C / 2 + 0.22 * R, 0.08)
    g.text("VERTICAL SPEED", C / 2 + 0.16 * R, C / 2 - 0.12 * R, 0.06)
    g.text("100 FEET PER MINUTE", C / 2 + 0.12 * R, C / 2 + 0.14 * R, 0.045, (200, 200, 195, 255))
    return g.result()


def tach_angle(rpm):
    return -135.0 + rpm / 3500.0 * 270.0


def g_tach():
    g = Dial()
    g.arc(tach_angle(2100), tach_angle(2700), 0.76, 0.86, GREEN)
    g.tick(tach_angle(2700), 0.70, 0.98, 0.035, RED)
    for r in range(0, 3501, 100):
        big = r % 500 == 0
        g.tick(tach_angle(r), 0.86 if not big else 0.76, 0.97, 0.014 if not big else 0.026)
    for r in range(0, 36, 5):
        g.ptext(str(r), tach_angle(r * 100), 0.58, 0.16)
    g.text("RPM", C / 2, C / 2 - 0.28 * R, 0.09)
    g.text("x100", C / 2, C / 2 - 0.16 * R, 0.06)
    # Hour meter window.
    x, y = C / 2, C / 2 + 0.42 * R
    g.d.rectangle([x - 0.24 * R, y - 0.07 * R, x + 0.24 * R, y + 0.07 * R], fill=(5, 5, 5, 255),
                  outline=(90, 90, 90, 255), width=int(0.012 * R))
    g.text("1823.4", x, y, 0.1, (225, 225, 220, 255), fm)
    g.text("HOURS", x, y + 0.14 * R, 0.05)
    return g.result()


def dual(left_label, right_label, title, l_ticks, r_ticks, l_arcs, r_arcs, l_lab, r_lab):
    """Cessna-style dual gauge: needles pivot at (-0.62, 0) and (0.62, 0), sweeping -50..+50 deg
    around the horizontal towards the centre (value 0 at the bottom)."""
    g = Dial()
    for side, ticks, arcs, labs in ((-1, l_ticks, l_arcs, l_lab), (1, r_ticks, r_arcs, r_lab)):
        px = C / 2 + side * 0.80 * R
        py = C / 2
        def pt(f, rr):
            a = math.radians(-50 + 100 * f)       # 0 bottom, 1 top
            return (px - side * math.cos(a) * rr * R, py - math.sin(a) * rr * R)
        for f0, f1, col in arcs:
            pts = [pt(f0 + (f1 - f0) * k / 16.0, 0.60) for k in range(17)]
            g.d.line(pts, fill=col, width=int(0.07 * R))
        for f in ticks:
            g.d.line([pt(f, 0.52), pt(f, 0.68)], fill=WHITE, width=int(0.028 * R))
        for f, s in labs:
            x, y = pt(f, 0.42)
            g.text(s, x, y, 0.07)
    g.text(left_label, C / 2 - 0.36 * R, C / 2 + 0.74 * R, 0.075)
    g.text(right_label, C / 2 + 0.36 * R, C / 2 + 0.74 * R, 0.075)
    g.text(title, C / 2, C / 2 - 0.74 * R, 0.075)
    return g.result()


def g_fuel():
    return dual("L", "R", "FUEL QTY", [0, 0.25, 0.5, 0.75, 1.0], [0, 0.25, 0.5, 0.75, 1.0],
                [(0.0, 0.08, RED)], [(0.0, 0.08, RED)], [(0.0, "0"), (1.0, "F")], [(0.0, "0"), (1.0, "F")])


def g_oil():
    return dual("TEMP", "PRESS", "OIL", [0, 0.5, 1.0], [0, 0.5, 1.0],
                [(0.25, 0.8, GREEN), (0.97, 1.0, RED)], [(0.0, 0.05, RED), (0.3, 0.8, GREEN), (0.95, 1.0, RED)],
                [], [])


def g_egt():
    return dual("EGT", "FF", "EGT / FUEL FLOW", [0, 0.25, 0.5, 0.75, 1.0], [0, 0.25, 0.5, 0.75, 1.0],
                [], [(0.1, 0.75, GREEN)], [], [(0.0, "0"), (1.0, "20")])


def g_vac():
    return dual("VAC", "AMP", "SUCTION / AMPS", [0, 0.5, 1.0], [0, 0.5, 1.0],
                [(0.45, 0.75, GREEN)], [], [], [(0.0, "-"), (1.0, "+")])


def g_clock():
    g = Dial()
    for k in range(60):
        g.tick(k * 6.0, 0.88 if k % 5 else 0.78, 0.97, 0.014 if k % 5 else 0.03)
    for h in range(1, 13):
        g.ptext(str(h), h * 30.0, 0.62, 0.17)
    g.text("ELAPSED", C / 2, C / 2 + 0.36 * R, 0.06, (200, 200, 195, 255))
    return g.result()


def g_vor():
    """OBS card set to 270 (static), CDI dots, TO/FROM window. Needle and NAV flag: shader."""
    g = Dial()
    obs = 270.0
    for k in range(72):
        a = k * 5.0 - obs
        g.tick(a, 0.86 if k % 2 else 0.78, 0.97, 0.014 if k % 2 else 0.022)
    for h in range(0, 36, 3):
        x, y = pol(h * 10.0 - obs, 0.66)
        s = {0: "N", 9: "E", 18: "S", 27: "W"}.get(h, str(h))
        g.text(s, x, y, 0.13, WHITE, rot=h * 10.0 - obs)
    # OBS index (top) and reciprocal.
    x, y = pol(0, 0.86)
    g.d.polygon([(x, y + 0.08 * R), (x - 0.06 * R, y - 0.04 * R), (x + 0.06 * R, y - 0.04 * R)], fill=WHITE)
    for k in range(-5, 6):
        if k == 0:
            continue
        g.d.ellipse([C / 2 + k * 0.1 * R - 0.025 * R, C / 2 - 0.025 * R, C / 2 + k * 0.1 * R + 0.025 * R,
                     C / 2 + 0.025 * R], outline=WHITE, width=int(0.012 * R))
    g.d.ellipse([C / 2 - 0.06 * R, C / 2 - 0.06 * R, C / 2 + 0.06 * R, C / 2 + 0.06 * R], outline=WHITE,
                width=int(0.016 * R))
    g.text("TO", C / 2 + 0.32 * R, C / 2 - 0.26 * R, 0.06)
    g.text("FR", C / 2 + 0.32 * R, C / 2 + 0.26 * R, 0.06)
    g.text("OBS", C / 2 - 0.62 * R, C / 2 + 0.70 * R, 0.07)
    return g.result()


def g_adf():
    g = Dial()
    for k in range(72):
        g.tick(k * 5.0, 0.86 if k % 2 else 0.78, 0.97, 0.014 if k % 2 else 0.022)
    for h in range(0, 36, 3):
        x, y = pol(h * 10.0, 0.66)
        s = {0: "N", 9: "E", 18: "S", 27: "W"}.get(h, str(h))
        g.text(s, x, y, 0.13, WHITE, rot=h * 10.0)
    g.text("ADF", C / 2, C / 2 + 0.36 * R, 0.08)
    return g.result()


def g_compass_strip():
    """1024 x 128 strip (top of cells 15 + 16) covering 360 deg of heading horizontally."""
    w, h = 1024 * SS, 128 * SS
    img = Image.new("RGBA", (w, h), (20, 20, 18, 255))
    d = ImageDraw.Draw(img)
    for k in range(73):
        x = k / 72.0 * w
        big = k % 2 == 0
        d.line([(x, h * 0.70), (x, h * (0.98 if big else 0.86))], fill=WHITE, width=int(2 * SS))
    labels = {0: "N", 3: "3", 6: "6", 9: "E", 12: "12", 15: "15", 18: "S", 21: "21", 24: "24", 27: "W",
              30: "30", 33: "33", 36: "N"}
    f = fb(h * 0.42)
    for k, s in labels.items():
        x = k * 10.0 / 360.0 * w
        d.text((x, h * 0.36), s, font=f, fill=WHITE, anchor="mm")
        if k == 0:
            d.text((x + w, h * 0.36), s, font=f, fill=WHITE, anchor="mm")
    return img.resize((1024, 128), Image.LANCZOS)


def gen_gauges():
    atlas = Image.new("RGBA", (2048, 2048), (0, 0, 0, 0))
    cells = [g_asi(), g_ai_ring(), g_alt(), g_tc(), g_hi_card(), g_vsi(), g_tach(), g_fuel(), g_oil(),
             g_egt(), g_vac(), g_clock(), g_vor(), g_adf()]
    for i, c in enumerate(cells):
        atlas.alpha_composite(c, ((i % 4) * CELL, (i // 4) * CELL))
    atlas.alpha_composite(g_compass_strip(), (2 * CELL, 3 * CELL))
    atlas.save(os.path.join(OUT, "gauges.png"), optimize=True)


# ---------------------------------------------------------------------------------------------
# cockpit_atlas.png
# ---------------------------------------------------------------------------------------------
PANEL_COL = (58, 60, 64)
LABEL = (226, 226, 220, 255)
LCD = (255, 120, 40)        # amber-red 7-segment LEDs (KX-155 style)
LCD_G = (90, 255, 140)


class Atlas:
    def __init__(self):
        self.S = 2
        self.W = 2048 * self.S
        self.img = Image.new("RGBA", (self.W, self.W), PANEL_COL + (0,))
        self.d = ImageDraw.Draw(self.img)
        self.glow = Image.new("L", (self.W, self.W), 0)
        self.g = ImageDraw.Draw(self.glow)

    def p(self, x, y):
        a, b = to_px(x, y)
        return (a * self.S, b * self.S)

    def m(self, v):
        return m2px(v) * self.S

    def text(self, s, x, y, h, col=LABEL, fnt=fb, glow=0, anchor="mm", px=False):
        if not px:
            x, y = self.p(x, y)
        f = fnt(self.m(h) if not px else h)
        self.d.text((x, y), s, font=f, fill=col, anchor=anchor, align="center", spacing=2)
        if glow:
            self.g.text((x, y), s, font=f, fill=glow, anchor=anchor, align="center", spacing=2)

    def rect(self, x0, y0, x1, y1, fill=None, outline=None, w=0.0, r=0.0, glow=0):
        a = self.p(x0, y1)
        b = self.p(x1, y0)
        if r > 0:
            self.d.rounded_rectangle([a, b], self.m(r), fill=fill, outline=outline, width=int(self.m(w)))
        else:
            self.d.rectangle([a, b], fill=fill, outline=outline, width=int(self.m(w)))
        if glow:
            self.g.rectangle([a, b], fill=glow)

    def circle(self, x, y, r, fill=None, outline=None, w=0.0):
        cx, cy = self.p(x, y)
        rr = self.m(r)
        self.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=fill, outline=outline, width=int(self.m(w)))

    def screw(self, x, y, r=0.0028):
        cx, cy = self.p(x, y)
        rr = self.m(r)
        self.d.ellipse([cx - rr * 1.25, cy - rr * 1.25, cx + rr * 1.25, cy + rr * 1.25], fill=(30, 30, 32, 255))
        self.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(150, 150, 150, 255))
        self.d.ellipse([cx - rr * 0.8, cy - rr * 0.6, cx + rr * 0.6, cy + rr * 0.8], fill=(185, 185, 182, 255))
        a = 0.6
        self.d.line([(cx - rr * a, cy - rr * a * 0.3), (cx + rr * a, cy + rr * a * 0.3)], fill=(60, 60, 60, 255),
                    width=max(1, int(rr * 0.3)))
        self.d.line([(cx + rr * a * 0.3, cy - rr * a), (cx - rr * a * 0.3, cy + rr * a)], fill=(60, 60, 60, 255),
                    width=max(1, int(rr * 0.3)))

    def seven(self, s, x, y, h, col, glow=230):
        """Seven-segment LED text centred at (x, y), height h (m). '.' supported."""
        segs = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
                "7": "abc", "8": "abcdefg", "9": "abcfgd", "-": "g", " ": ""}
        hh = self.m(h)
        cw = hh * 0.5
        adv = hh * 0.74
        n = len(s.replace(".", ""))
        cx, cy = self.p(x, y)
        x0 = cx - adv * (n - 1) / 2.0
        th = hh * 0.12
        i = 0
        for ch in s:
            if ch == ".":
                px = x0 + adv * (i - 1) + cw * 0.62
                self.d.ellipse([px - th * 0.6, cy + hh / 2 - th * 1.1, px + th * 0.6, cy + hh / 2 + 0.1 * th],
                               fill=col)
                self.g.ellipse([px - th * 0.6, cy + hh / 2 - th * 1.1, px + th * 0.6, cy + hh / 2 + 0.1 * th],
                               fill=glow)
                continue
            px = x0 + adv * i
            sk = hh * 0.07
            pts = {"a": ((-0.5, 0.5), (0.5, 0.5)), "b": ((0.5, 0.5), (0.5, 0.0)), "c": ((0.5, 0.0), (0.5, -0.5)),
                   "d": ((-0.5, -0.5), (0.5, -0.5)), "e": ((-0.5, -0.5), (-0.5, 0.0)),
                   "f": ((-0.5, 0.0), (-0.5, 0.5)), "g": ((-0.5, 0.0), (0.5, 0.0))}
            # Unlit segments faintly visible.
            for sg, (p0, p1) in pts.items():
                on = sg in segs.get(ch, "")
                a = (px + p0[0] * cw + p0[1] * sk, cy - p0[1] * hh)
                b = (px + p1[0] * cw + p1[1] * sk, cy - p1[1] * hh)
                c = tuple(int(v * (1.0 if on else 0.10)) for v in col[:3]) + (255,)
                self.d.line([a, b], fill=c, width=int(th))
                if on:
                    self.g.line([a, b], fill=glow, width=int(th))
            i += 1

    def save(self, path):
        img = self.img.resize((2048, 2048), Image.LANCZOS)
        glow = self.glow.filter(ImageFilter.GaussianBlur(1.0)).resize((2048, 2048), Image.LANCZOS)
        arr = np.asarray(img).copy()
        arr[..., 3] = np.asarray(glow)
        Image.fromarray(arr, "RGBA").save(path, optimize=True)


def panel_face(a):
    # Base plastic with subtle large-scale tone variation.
    W = a.W
    ph = PANEL_ROWS * a.S
    tone = spectral_noise(512, 2.5, lo=1, hi=30, seed=21)
    tone = Image.fromarray(to_u8(tone)).resize((W, ph), Image.BICUBIC)
    t = np.asarray(tone).astype(np.float32) / 255.0
    base = np.zeros((ph, W, 4), np.uint8)
    for k, c in enumerate(PANEL_COL):
        base[..., k] = np.clip(c * (0.92 + 0.16 * t), 0, 255)
    base[..., 3] = 255
    a.img.paste(Image.fromarray(base, "RGBA"), (0, 0))
    a.d = ImageDraw.Draw(a.img)
    dark = (26, 27, 29, 255)
    seam = (34, 35, 38, 255)
    hl = (84, 86, 90, 255)
    # Sub-panel seams: pilot instrument panel | radio stack | right panel, lower switch panel.
    for x in (-0.055, 0.155):
        a.d.line([a.p(x, 0.27), a.p(x, -0.09)], fill=seam, width=int(a.m(0.002)))
        a.d.line([a.p(x + 0.0015, 0.27), a.p(x + 0.0015, -0.09)], fill=hl, width=int(a.m(0.0008)))
    a.d.line([a.p(-0.56, -0.09), a.p(0.56, -0.09)], fill=seam, width=int(a.m(0.002)))
    a.d.line([a.p(-0.56, -0.0915), a.p(0.56, -0.0915)], fill=hl, width=int(a.m(0.0008)))
    for x, y in ((-0.06, 0.26), (-0.06, -0.08), (0.15, 0.26), (0.15, -0.08), (-0.52, -0.1), (0.52, -0.1),
                 (-0.52, 0.0), (0.53, 0.0), (-0.06, -0.26), (0.15, -0.26)):
        a.screw(x + 0.007, y)
    # Instrument cut-outs: dark recess ring + four mounting screws.
    for name, x, y, s in GAUGES:
        r = s * 0.5 + 0.0065
        a.circle(x, y, r + 0.002, fill=(36, 37, 40, 255))
        a.circle(x, y, r, fill=dark)
        for k in range(4):
            ang = math.radians(45 + 90 * k)
            q = s * 0.5 + 0.009
            a.screw(x + math.cos(ang) * q, y + math.sin(ang) * q, 0.0022 if s > 0.06 else 0.0018)
    # Control column holes (yoke shafts) with a dark boot ring.
    for x in (-0.30, 0.28):
        a.circle(x, 0.0, 0.026, fill=(30, 31, 34, 255))
        a.circle(x, 0.0, 0.021, fill=(12, 12, 13, 255))
    # Labels near a few instruments.
    a.text("NAV 1", -0.11, 0.222, 0.0065)
    a.text("NAV 2", -0.11, 0.122, 0.0065)
    # Radio stack: frame and units.
    x0 = STACK_X - STACK_W / 2
    x1 = STACK_X + STACK_W / 2
    a.rect(x0 - 0.006, 0.0215, x1 + 0.006, 0.2535, fill=(20, 20, 22, 255))
    for name, y, h in RADIOS:
        radio_face(a, name, x0, x1, y, h)
    # Engine / misc labels.
    a.text("CLOCK", -0.49, 0.149, 0.005)
    # Switch row: labels above each rocker, red master.
    a.rect(-0.497, SWITCH_Y - 0.017, -0.453, SWITCH_Y + 0.03, outline=(200, 40, 35, 255), w=0.0012, r=0.003)
    a.text("MASTER", -0.475, SWITCH_Y + 0.023, 0.0055, (230, 80, 70, 255))
    for lab, x in SWITCHES:
        a.text(lab, x, SWITCH_Y + 0.0165 if "\n" not in lab else SWITCH_Y + 0.019, 0.0048, glow=170)
        a.rect(x - 0.0075, SWITCH_Y - 0.0125, x + 0.0075, SWITCH_Y + 0.0125, fill=(18, 18, 19, 255), r=0.0015)
    a.text("AVIONICS", -0.435, SWITCH_Y - 0.021, 0.0042)
    a.text("—— LIGHTS ——", -0.305, SWITCH_Y - 0.021, 0.0042)
    # Circuit breakers.
    a.text("CIRCUIT BREAKERS", -0.315, CB_Y + 0.026, 0.0048)
    for x, lab in zip(CB_X, CB_LABELS):
        a.circle(x, CB_Y, 0.0068, fill=(22, 22, 24, 255))
        a.text(lab, x, CB_Y - 0.0135 if "\n" not in lab else CB_Y - 0.0155, 0.0038)
        a.text("5" if lab not in ("FLAP", "AVN\nFAN") else "10", x, CB_Y + 0.012, 0.0036, (200, 200, 190, 255))
    # Ignition switch.
    x, y = IGNITION
    a.circle(x, y, 0.017, fill=(28, 28, 30, 255))
    for k, lab in enumerate(["OFF", "R", "L", "BOTH", "START"]):
        ang = math.radians(150 - 32 * k)
        a.text(lab, x + math.cos(ang) * 0.025, y + math.sin(ang) * 0.025, 0.0042)
    a.text("MAGNETOS", x, y - 0.03, 0.0045)
    # Throttle / mixture / flaps / fuel shut-off / parking brake / primer labels.
    a.text("THROTTLE", THROTTLE[0], THROTTLE[1] - 0.027, 0.005)
    a.text("PUSH OPEN", THROTTLE[0], THROTTLE[1] + 0.026, 0.0038)
    a.text("MIXTURE", MIXTURE[0], MIXTURE[1] - 0.027, 0.005, (235, 90, 80, 255))
    a.text("RICH", MIXTURE[0], MIXTURE[1] + 0.026, 0.0038)
    for p in (THROTTLE, MIXTURE):
        a.circle(p[0], p[1], 0.012, fill=(30, 30, 33, 255))
        a.circle(p[0], p[1], 0.0085, fill=(12, 12, 13, 255))
    x, y = FLAP_SW
    a.rect(x - 0.022, y - 0.045, x + 0.022, y + 0.068, outline=(110, 110, 112, 255), w=0.0008, r=0.003)
    a.text("WING\nFLAPS", x, y + 0.054, 0.0048)
    for k, lab in enumerate(["UP 0°", "10°", "20°", "FULL"]):
        yy = y + 0.032 - k * 0.019
        a.text(lab, x - 0.012, yy, 0.0038, anchor="rm")
        a.d.line([a.p(x - 0.010, yy), a.p(x - 0.004, yy)], fill=LABEL, width=int(a.m(0.0009)))
    a.rect(x - 0.003, y - 0.035, x + 0.003, y + 0.035, fill=(14, 14, 15, 255), r=0.002)
    x, y = FUEL_SHUTOFF
    a.circle(x, y, 0.013, fill=(28, 28, 30, 255))
    a.text("FUEL SHUTOFF\nPULL OFF", x, y + 0.026, 0.004, (235, 90, 80, 255))
    x, y = PARK_BRAKE
    a.text("PARK\nBRAKE", x, y + 0.022, 0.0042)
    x, y = PRIMER
    a.circle(x, y, 0.009, fill=(28, 28, 30, 255))
    a.text("PRIMER", x, y + 0.018, 0.0042)
    # Glove box with lock.
    x0g, y0g, x1g, y1g = GLOVEBOX
    a.rect(x0g, y0g, x1g, y1g, outline=(30, 30, 33, 255), w=0.0025, r=0.01)
    a.rect(x0g + 0.002, y0g + 0.002, x1g - 0.002, y1g - 0.002, outline=(80, 82, 86, 255), w=0.0008, r=0.009)
    a.rect((x0g + x1g) / 2 - 0.018, y1g - 0.03, (x0g + x1g) / 2 + 0.018, y1g - 0.016, fill=(150, 150, 150, 255),
           r=0.003)
    a.circle((x0g + x1g) / 2, y1g - 0.023, 0.003, fill=(40, 40, 40, 255))
    # Placards on the right panel.
    a.rect(0.19, 0.012, 0.50, 0.075, fill=(16, 16, 17, 255), r=0.002)
    lines = ["THIS AIRPLANE MUST BE OPERATED AS A NORMAL OR UTILITY",
             "CATEGORY AIRPLANE IN COMPLIANCE WITH THE OPERATING",
             "LIMITATIONS STATED IN THE FORM OF PLACARDS, MARKINGS",
             "AND MANUALS.  NO ACROBATIC MANEUVERS, INCLUDING SPINS,",
             "APPROVED IN THE NORMAL CATEGORY.",
             "MANEUVERING SPEED  105 KIAS        FLIGHT INTO KNOWN ICING PROHIBITED"]
    for k, ln in enumerate(lines):
        a.text(ln, 0.345, 0.067 - k * 0.0095, 0.0047, (215, 215, 205, 255), fr)
    a.rect(0.20, -0.055, 0.32, -0.035, fill=(200, 30, 25, 255), r=0.002)
    a.text("NO SMOKING", 0.26, -0.045, 0.0085, (250, 250, 245, 255))
    a.rect(0.215, 0.096, 0.335, 0.112, fill=(225, 225, 218, 255), r=0.002)
    a.text("SS-EAT", 0.275, 0.104, 0.0105, (20, 30, 70, 255))
    x, y = HOBBS
    a.rect(x - 0.028, y - 0.011, x + 0.028, y + 0.011, fill=(10, 10, 10, 255), outline=(120, 120, 120, 255),
           w=0.001, r=0.002)
    a.text("0 4 2 7 1", x - 0.004, y, 0.011, (230, 230, 225, 255), fm)
    a.rect(x + 0.014, y - 0.009, x + 0.025, y + 0.009, fill=(230, 230, 225, 255))
    a.text("6", x + 0.0195, y, 0.011, (10, 10, 10, 255), fm)
    a.text("HOURS", x, y - 0.018, 0.0045)
    x, y = ELT
    a.rect(x - 0.016, y - 0.02, x + 0.016, y + 0.02, fill=(22, 22, 24, 255), r=0.003)
    a.text("ELT", x, y + 0.012, 0.005)
    a.text("ON\nARM", x, y - 0.006, 0.004)
    a.circle(x, y - 0.006, 0.0025, fill=(200, 30, 25, 255))
    # Fuel / engine label row under the left gauges.
    a.text("FUEL", -0.205, -0.088, 0.0045)
    a.text("OIL", -0.135, -0.088, 0.0045)
    a.text("STBY\nVAC", -0.49, 0.008, 0.004)
    a.text("PANEL", -0.535, -0.04, 0.004)
    a.circle(-0.535, -0.06, 0.006, fill=(30, 30, 32, 255))
    a.text("RADIO", 0.535, -0.04, 0.004)
    a.circle(0.535, -0.06, 0.006, fill=(30, 30, 32, 255))


def radio_face(a, name, x0, x1, y, h):
    y0 = y - h / 2 + 0.0012
    y1 = y + h / 2 - 0.0012
    a.rect(x0, y0, x1, y1, fill=(24, 24, 26, 255), outline=(58, 58, 62, 255), w=0.0008, r=0.0015)
    for sx in (x0 + 0.004, x1 - 0.004):
        a.screw(sx, y, 0.0016)
    cx = (x0 + x1) / 2
    if name == "AUDIO":
        labels = ["COM1", "COM2", "COM3", "TEL", "NAV1", "NAV2", "DME", "ADF", "MKR"]
        for k, lab in enumerate(labels):
            bx = x0 + 0.016 + k * 0.0165
            a.rect(bx - 0.0068, y - 0.004, bx + 0.0068, y + 0.0055, fill=(40, 40, 42, 255), r=0.001)
            a.text(lab, bx, y + 0.0007, 0.0034, (255, 255, 240, 255), glow=255 if k in (0, 4) else 120)
            if k in (0, 4):
                a.rect(bx - 0.004, y - 0.0035, bx + 0.004, y - 0.0022, fill=(120, 255, 120, 255), glow=255)
        a.text("KMA 28", x1 - 0.012, y - 0.0085, 0.0028, (150, 150, 150, 255))
    elif name.startswith("NAVCOM"):
        one = name.endswith("1")
        a.text("KX 155A", x0 + 0.022, y + h / 2 - 0.0062, 0.0034, (170, 170, 170, 255))
        a.text("COMM", x0 + 0.04, y + 0.0105, 0.0028, (200, 200, 200, 255))
        a.text("NAV", x0 + 0.122, y + 0.0105, 0.0028, (200, 200, 200, 255))
        # Display windows (dark red glass) and LED digits.
        for wx0, wx1 in ((x0 + 0.010, x0 + 0.083), (x0 + 0.093, x0 + 0.160)):
            a.rect(wx0, y - 0.0065, wx1, y + 0.0075, fill=(14, 4, 3, 255), r=0.001)
        com = ("122.80", "118.30") if one else ("118.10", "121.50")
        nav = ("110.50", "113.70") if one else ("111.50", "109.70")
        a.seven(com[0], x0 + 0.0295, y + 0.0005, 0.0068, LCD)
        a.seven(com[1], x0 + 0.0640, y + 0.0005, 0.0068, LCD)
        a.seven(nav[0], x0 + 0.1095, y + 0.0005, 0.0068, LCD)
        a.seven(nav[1], x0 + 0.1435, y + 0.0005, 0.0068, LCD)
        a.text("USE     STBY", x0 + 0.046, y - 0.0115, 0.0026, (190, 190, 190, 255))
        a.text("USE     STBY", x0 + 0.127, y - 0.0115, 0.0026, (190, 190, 190, 255))
        # Transfer buttons.
        for bx in (x0 + 0.046, x0 + 0.127):
            a.rect(bx - 0.005, y - 0.021, bx + 0.005, y - 0.0145, fill=(45, 45, 48, 255), r=0.001)
            a.text("⇄", bx, y - 0.0178, 0.004, LABEL, fm, glow=140)
        a.text("PULL\nIDENT", x1 - 0.012, y + 0.016, 0.0024, (170, 170, 170, 255))
    elif name == "XPDR":
        a.text("KT 76C", x0 + 0.016, y + h / 2 - 0.006, 0.0032, (170, 170, 170, 255))
        a.rect(x0 + 0.03, y - 0.0065, x0 + 0.085, y + 0.0075, fill=(14, 4, 3, 255), r=0.001)
        a.seven("1200", x0 + 0.064, y + 0.0005, 0.0085, LCD)
        a.text("ALT", x0 + 0.038, y + 0.0035, 0.0028, LCD + (255,), glow=200)
        a.text("R", x0 + 0.038, y - 0.003, 0.0028, LCD + (255,), glow=200)
        for k, lab in enumerate(["OFF", "SBY", "ON", "ALT", "TST"]):
            a.text(lab, x0 + 0.098 + k * 0.0115, y + 0.0128, 0.0025, (200, 200, 200, 255))
        a.rect(x0 + 0.010, y - 0.012, x0 + 0.022, y - 0.004, fill=(45, 45, 48, 255), r=0.001)
        a.text("IDT", x0 + 0.016, y - 0.008, 0.0028, LABEL, glow=160)
        for k in range(4):
            a.text(str(k), x0 + 0.098 + k * 0.016, y - 0.0125, 0.0026, (200, 200, 200, 255))
    elif name == "AP":
        a.text("KAP 140", x0 + 0.016, y + h / 2 - 0.006, 0.0032, (170, 170, 170, 255))
        a.rect(x0 + 0.03, y - 0.004, x1 - 0.03, y + 0.0105, fill=(4, 10, 6, 255), r=0.001)
        a.text("ROL", x0 + 0.045, y + 0.0035, 0.0055, LCD_G + (255,), fm, glow=230)
        a.text("ALT", x1 - 0.048, y + 0.0035, 0.0055, LCD_G + (255,), fm, glow=230)
        a.text("PT", x0 + 0.075, y + 0.0035, 0.0045, (30, 60, 40, 255), fm)
        for k, lab in enumerate(["AP", "HDG", "NAV", "APR", "REV", "ALT", "UP", "DN"]):
            bx = x0 + 0.02 + k * 0.0185
            a.rect(bx - 0.0072, y - 0.0145, bx + 0.0072, y - 0.007, fill=(42, 42, 45, 255), r=0.001)
            a.text(lab, bx, y - 0.0107, 0.0029, LABEL, glow=150)


def misc_items(a):
    """Lower part of the atlas (rows 1088..2047): explicit-UV decals. Pixel rects are listed in
    model_cockpit.gd (ATLAS_*)."""
    S = a.S
    # Checklist card at (16, 1104) size 420 x 600.
    x0, y0, w, h = 16 * S, 1104 * S, 420 * S, 600 * S
    a.d.rectangle([x0, y0, x0 + w, y0 + h], fill=(236, 232, 214, 255))
    a.d.rectangle([x0, y0, x0 + w, y0 + 54 * S], fill=(30, 50, 110, 255))
    a.text("SS-EAT  CHECKLIST", x0 + w / 2, y0 + 27 * S, 28 * S, (240, 240, 235, 255), fb, px=True)
    items = [("BEFORE TAKEOFF", None), ("Parking brake", "SET"), ("Seats & belts", "SECURE"),
             ("Flight controls", "FREE"), ("Fuel selector", "BOTH"), ("Mixture", "RICH"),
             ("Throttle", "1800 RPM"), ("Magnetos", "CHECK"), ("Flaps", "0-10°"), ("Trim", "TAKEOFF"),
             ("Transponder", "ALT"), ("Lights", "ON"), ("", None), ("CRUISE", None), ("Power", "2200-2400"),
             ("Mixture", "LEAN"), ("", None), ("LANDING", None), ("Mixture", "RICH"), ("Flaps", "AS REQ"),
             ("Approach", "65-75 KIAS")]
    yy = y0 + 70 * S
    for k, v in items:
        if v is None:
            if k:
                a.text(k, x0 + 18 * S, yy, 22 * S, (150, 20, 20, 255), fb, anchor="lm", px=True)
        else:
            a.text(k, x0 + 18 * S, yy, 19 * S, (20, 20, 20, 255), fr, anchor="lm", px=True)
            a.text(v, x0 + w - 18 * S, yy, 19 * S, (20, 20, 20, 255), fb, anchor="rm", px=True)
            a.d.line([(x0 + 200 * S, yy + 6 * S), (x0 + w - 130 * S, yy + 6 * S)], fill=(150, 150, 140, 255),
                     width=S)
        yy += 25 * S
    # Yoke emblem at (460, 1104) size 256 x 128.
    x0, y0, w, h = 460 * S, 1104 * S, 256 * S, 128 * S
    a.d.rounded_rectangle([x0, y0, x0 + w, y0 + h], 14 * S, fill=(26, 26, 28, 255))
    a.d.rounded_rectangle([x0 + 8 * S, y0 + 8 * S, x0 + w - 8 * S, y0 + h - 8 * S], 10 * S,
                          fill=(170, 160, 135, 255))
    a.d.polygon([(x0 + 40 * S, y0 + 64 * S), (x0 + 128 * S, y0 + 44 * S), (x0 + 216 * S, y0 + 64 * S),
                 (x0 + 128 * S, y0 + 56 * S)], fill=(40, 40, 60, 255))
    a.text("SPEEDSEAT", x0 + w / 2, y0 + 88 * S, 26 * S, (30, 30, 50, 255), fb, px=True)
    # Fuel selector placard at (740, 1104) 256 x 256, white on black.
    x0, y0, w = 740 * S, 1104 * S, 256 * S
    a.d.ellipse([x0, y0, x0 + w, y0 + w], fill=(18, 18, 20, 255))
    cx, cy = x0 + w / 2, y0 + w / 2
    a.text("BOTH", cx, y0 + 40 * S, 30 * S, LABEL, fb, px=True)
    a.text("LEFT", x0 + 46 * S, cy + 30 * S, 24 * S, LABEL, fb, px=True)
    a.text("RIGHT", x0 + w - 50 * S, cy + 30 * S, 24 * S, LABEL, fb, px=True)
    a.text("OFF", cx, y0 + w - 40 * S, 24 * S, (230, 60, 50, 255), fb, px=True)
    a.text("FUEL\n53 GAL", cx, cy + 4 * S, 16 * S, (190, 190, 185, 255), fr, px=True)
    # Trim indicator strip at (1020, 1104) 64 x 256.
    x0, y0 = 1020 * S, 1104 * S
    a.d.rectangle([x0, y0, x0 + 64 * S, y0 + 256 * S], fill=(22, 22, 24, 255))
    a.text("NOSE\nDN", x0 + 32 * S, y0 + 26 * S, 13 * S, LABEL, fb, px=True)
    a.text("T/O", x0 + 32 * S, y0 + 128 * S, 13 * S, LABEL, fb, px=True)
    a.d.rectangle([x0 + 6 * S, y0 + 136 * S, x0 + 58 * S, y0 + 140 * S], fill=(240, 240, 230, 255))
    a.text("NOSE\nUP", x0 + 32 * S, y0 + 230 * S, 13 * S, LABEL, fb, px=True)
    # Compass correction card at (1100, 1104) 256 x 128.
    x0, y0, w, h = 1100 * S, 1104 * S, 256 * S, 128 * S
    a.d.rectangle([x0, y0, x0 + w, y0 + h], fill=(232, 230, 220, 255))
    a.text("FOR   N    30   60   E   120  150", x0 + w / 2, y0 + 30 * S, 13 * S, (20, 20, 20, 255), fr, px=True)
    a.text("STEER 359  29   61   92  121  151", x0 + w / 2, y0 + 52 * S, 13 * S, (20, 20, 20, 255), fr, px=True)
    a.text("FOR   S   210  240   W   300  330", x0 + w / 2, y0 + 80 * S, 13 * S, (20, 20, 20, 255), fr, px=True)
    a.text("STEER 182 211  239  268  301  331", x0 + w / 2, y0 + 102 * S, 13 * S, (20, 20, 20, 255), fr, px=True)
    # Door placard / handle plate at (1380, 1104) 256 x 96.
    x0, y0, w, h = 1380 * S, 1104 * S, 256 * S, 96 * S
    a.d.rectangle([x0, y0, x0 + w, y0 + h], fill=(28, 28, 30, 255))
    a.text("OPEN  ←    → LOCK", x0 + w / 2, y0 + h / 2, 22 * S, LABEL, fb, px=True)
    # Headset ear cup logo at (1660, 1104) 128 x 128.
    x0, y0 = 1660 * S, 1104 * S
    a.d.ellipse([x0, y0, x0 + 128 * S, y0 + 128 * S], fill=(30, 30, 32, 255))
    a.d.ellipse([x0 + 22 * S, y0 + 22 * S, x0 + 106 * S, y0 + 106 * S], fill=(205, 175, 40, 255))
    a.text("HS", x0 + 64 * S, y0 + 64 * S, 30 * S, (30, 30, 32, 255), fb, px=True)


def gen_atlas():
    a = Atlas()
    panel_face(a)
    misc_items(a)
    a.save(os.path.join(OUT, "cockpit_atlas.png"))


if __name__ == "__main__":
    what = sys.argv[1:] or ["cabin", "paint", "gauges", "atlas"]
    if "cabin" in what:
        gen_cabin_detail()
    if "paint" in what:
        gen_paint_detail()
    if "gauges" in what:
        gen_gauges()
    if "atlas" in what:
        gen_atlas()
    print("done:", what)
