"""Instrument panel of the Cessna: pictures and layout.

    python Tools/make_panel.py  ->  Tools/out/cessna/T_Panel.png (print, dials, displays), T_Panel_ORM.png (R = how much it
    glows, G = roughness, B = metal), T_Gauges.png (parts that move: heading card, horizon ball, compass card),
    cockpit_layout.json (places for build_cockpit.py and, through it, CockpitLayout.h)

Panel plane (metres, body axes): x = PANEL_X, seen from the seat, y from +W/2 (left) to -W/2, z from Z0 to Z1.
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "cessna")
os.makedirs(OUT, exist_ok=True)
PANEL_X, W, Z0, Z1 = 0.80, 1.06, -0.03, 0.50
TW, TH = 4096, 2048
SS = 2
S = TW * SS / W                     # pixels per metre while drawing
F, FL = "bahnschrift.ttf", "arialbd.ttf"

# name, y, z, dial radius, kind. The six in the usual order, engine speed below, small engine gauges on the left
GAUGES = [
    ("asi", 0.385, 0.395, 0.041, "dial"), ("ai", 0.281, 0.395, 0.041, "ai"), ("alt", 0.177, 0.395, 0.041, "dial"),
    ("tc", 0.385, 0.291, 0.041, "plane"), ("hdg", 0.281, 0.291, 0.041, "card"), ("vsi", 0.177, 0.291, 0.041, "dial"),
    ("rpm", 0.281, 0.187, 0.041, "dial"), ("fuel_l", 0.5005, 0.350, 0.0175, "dial"), ("fuel_r", 0.4545, 0.350, 0.0175, "dial"),
    ("oil_t", 0.5005, 0.300, 0.0175, "dial"), ("oil_p", 0.4545, 0.300, 0.0175, "dial"), ("flaps", 0.075, 0.200, 0.027, "dial"),
    ("clock", 0.4765, 0.412, 0.027, "dial"),
]
STATIC = [("vor1", 0.075, 0.395, 0.041), ("vor2", 0.075, 0.291, 0.041), ("vac", 0.4765, 0.238, 0.027), ("egt", -0.2695, 0.352, 0.0210), ("amp", -0.2695, 0.290, 0.0210)]
SCALES = {
    "asi": (40, 200, 28, 332), "alt": (0, 1000, 0, 360), "vsi": (-2000, 2000, -260, 80), "rpm": (0, 3500, -125, 125), "tc": (-2, 2, -40, 40),
    "fuel_l": (0, 1, -50, 50), "fuel_r": (0, 1, -50, 50), "oil_t": (0, 1, -50, 50), "oil_p": (0, 1, -50, 50), "flaps": (0, 30, -110, 20), "clock": (0, 12, 0, 360),
}
RADIO_Y = (0.005, -0.157)
RADIOS = [("audio", 0.033), ("gps", 0.053), ("com1", 0.051), ("com2", 0.051), ("xpdr", 0.043), ("ap", 0.041)]
SWITCHES = [("MASTER", 0.497, 2), ("PUMP", 0.454, 1), ("BCN", 0.431, 1), ("LAND", 0.407, 1), ("TAXI", 0.383, 1), ("NAV", 0.359, 1), ("STRB", 0.336, 1), ("PITOT", 0.314, 1),
            ("AVIONICS", 0.200, 2)]
SWITCH_Z, CB_Z = 0.115, 0.012
CBS = [("INST", 5), ("ALT FLD", 5), ("FLAP", 10), ("AVN 1", 5), ("AVN 2", 5), ("TURN", 5), ("LTS", 10), ("PITOT", 10), ("WARN", 5), ("FUEL", 5), ("NAV", 5), ("BCN", 5)]
CB_Y = [0.500 - i * 0.034 - (0.060 if i > 5 else 0) for i in range(len(CBS))]      # gap: the left yoke's shaft stands in front of it
KNOBS = [("THROTTLE", 0.004, 0.100), ("MIXTURE", -0.066, 0.100), ("CABIN HT", -0.1880, 0.100), ("CABIN AIR", -0.2310, 0.100)]
FLAPS = (-0.1125, -0.1565, 0.066, 0.150)      # plate of the flap switch: left and right edge, bottom, top
GLOVE = (-0.305, -0.505, 0.105, 0.280)
CARD = (-0.330, -0.480, 0.118, 0.244)      # checklist on the door of the glove box: printed here, the mesh stands in front of the door

WHITE, BLACK, FACE = (232, 230, 222), (9, 9, 10), (13, 13, 14)
im = Image.new("RGB", (TW * SS, TH * SS), (106, 104, 99))
d = ImageDraw.Draw(im)
glow = Image.new("L", im.size, 0)
g = ImageDraw.Draw(glow)
gloss = Image.new("L", im.size, 150)
gl = ImageDraw.Draw(gloss)
met = Image.new("L", im.size, 0)


def px(y, z):
    return (W / 2 - y) * S, (Z1 - z) * S


def font(h, name=F):
    """capital letters h metres high"""
    return ImageFont.truetype(name, max(6, int(h * S / 0.71)))


def text(y, z, s, h, fill=WHITE, anchor="mm", name=F, lit=0):
    p = px(y, z)
    if h < 0.0046:                       # readable from the seat
        h = max(h * 1.28, 0.0027)
    if not lit and min(fill) > 140:      # the print is lit a little, as with a post light
        lit = 40
    d.text(p, s, font=font(h, name), fill=fill, anchor=anchor)
    if lit:
        g.text(p, s, font=font(h, name), fill=lit, anchor=anchor)


def rect(y0, z0, y1, z1, fill, r=0.0, outline=None, w=0.0):
    a, b = px(max(y0, y1), max(z0, z1)), px(min(y0, y1), min(z0, z1))
    d.rounded_rectangle([a, b], r * S, fill=fill, outline=outline, width=max(1, int(w * S)))


class Dial:
    def __init__(self, y, z, r):
        self.y, self.z, self.r = y, z, r
        c = px(y, z)
        R = (r + 0.004) * S
        d.ellipse([c[0] - R, c[1] - R, c[0] + R, c[1] + R], fill=FACE)
        gl.ellipse([c[0] - R, c[1] - R, c[0] + R, c[1] + R], fill=190)

    def at(self, deg, f):
        a = math.radians(deg)
        return self.y - math.sin(a) * f * self.r, self.z + math.cos(a) * f * self.r

    def tick(self, deg, f0, f1, w, fill=WHITE):
        a, b = px(*self.at(deg, f0)), px(*self.at(deg, f1))
        d.line([a, b], fill=fill, width=max(2, int(w * self.r * S)))
        g.line([a, b], fill=95, width=max(2, int(w * self.r * S)))

    def arc(self, a0, a1, f0, f1, fill):
        n = max(4, int(abs(a1 - a0) / 2))
        p = [px(*self.at(a0 + (a1 - a0) * k / n, f1)) for k in range(n + 1)] + [px(*self.at(a1 + (a0 - a1) * k / n, f0)) for k in range(n + 1)]
        d.polygon(p, fill=fill)
        g.polygon(p, fill=80)

    def num(self, deg, f, s, h, fill=WHITE, name=F):
        y, z = self.at(deg, f)
        text(y, z, s, h * self.r, fill, name=name, lit=100)

    def label(self, dy, dz, s, h, fill=WHITE):
        text(self.y + dy * self.r, self.z + dz * self.r, s, h * self.r, fill, lit=85)


def ang(n, v):
    lo, hi, a0, a1 = SCALES[n]
    return a0 + (v - lo) / (hi - lo) * (a1 - a0)


GREEN, YELLOW, RED = (30, 150, 60), (225, 180, 20), (205, 25, 20)


def dials():
    G = {n: Dial(y, z, r) for n, y, z, r, _ in GAUGES}
    G.update({n: Dial(y, z, r) for n, y, z, r in STATIC})
    q = G["asi"]
    q.arc(ang("asi", 40), ang("asi", 85), 0.80, 0.86, WHITE)
    q.arc(ang("asi", 48), ang("asi", 129), 0.88, 0.97, GREEN)
    q.arc(ang("asi", 129), ang("asi", 163), 0.88, 0.97, YELLOW)
    for v in range(40, 201, 5):
        q.tick(ang("asi", v), 0.80 if v % 10 else 0.74, 0.97, 0.016 if v % 10 else 0.026)
    q.tick(ang("asi", 163), 0.70, 0.98, 0.05, RED)
    for v in range(40, 201, 20):
        q.num(ang("asi", v), 0.58, str(v), 0.135)
    q.label(0, 0.26, "AIRSPEED", 0.085)
    q.label(0, -0.24, "KNOTS", 0.075)
    q = G["alt"]
    for v in range(50):
        q.tick(v * 7.2, 0.88 if v % 5 else 0.80, 0.97, 0.014 if v % 5 else 0.028)
    for v in range(10):
        q.num(v * 36, 0.655, str(v), 0.175)
    q.label(0.30, 0.0, "ALT", 0.085)
    q.label(-0.30, 0.0, "FEET", 0.070)
    rect(q.y + 0.17 * q.r, q.z - 0.25 * q.r, q.y - 0.17 * q.r, q.z - 0.43 * q.r, (30, 30, 30), 0.0008, WHITE, 0.0004)
    q.label(0, -0.34, "29.92", 0.085)
    q = G["vsi"]
    for v in range(-2000, 2001, 100):
        big = v % 500 == 0
        q.tick(ang("vsi", v), 0.78 if big else 0.88, 0.97, 0.028 if big else 0.014)
    for v in (-1500, -1000, -500, 0, 500, 1000, 1500):
        q.num(ang("vsi", v), 0.60, str(abs(v) // 100), 0.15)
    q.num(ang("vsi", 2000) + 5, 0.60, "20", 0.15)
    q.label(-0.06, 0.33, "VERTICAL", 0.068)
    q.label(-0.06, 0.20, "SPEED", 0.068)
    q.label(-0.06, -0.22, "100 FEET", 0.064)
    q.label(-0.06, -0.34, "PER MIN", 0.064)
    q.label(0.38, 0.13, "UP", 0.06)
    q.label(0.38, -0.13, "DN", 0.06)
    q = G["rpm"]
    q.arc(ang("rpm", 2100), ang("rpm", 2700), 0.88, 0.97, GREEN)
    for v in range(0, 3501, 100):
        q.tick(ang("rpm", v), 0.88 if v % 500 else 0.78, 0.97, 0.014 if v % 500 else 0.030)
    q.tick(ang("rpm", 2700), 0.72, 0.98, 0.05, RED)
    for v in range(0, 3501, 500):
        q.num(ang("rpm", v), 0.61, str(v // 100), 0.15)
    q.label(0, 0.30, "RPM", 0.10)
    q.label(0, 0.17, "X 100", 0.07)
    rect(q.y + 0.27 * q.r, q.z - 0.34 * q.r, q.y - 0.27 * q.r, q.z - 0.52 * q.r, (25, 25, 25), 0.0006, (90, 90, 88), 0.0003)
    q.label(0, -0.43, "1 7 2 4", 0.10)
    q.label(0, -0.64, "HOURS", 0.06)
    q = G["tc"]
    for a in (-90, 90, -110, 110):
        q.tick(a, 0.80, 0.97, 0.05)
    q.num(-122, 0.80, "L", 0.13)
    q.num(122, 0.80, "R", 0.13)
    q.label(0, 0.50, "TURN", 0.070)
    q.label(0, 0.37, "COORDINATOR", 0.070)
    q.label(0, -0.72, "2 MIN", 0.085)
    q.label(0, -0.86, "NO PITCH INFO", 0.050)
    p = [px(*q.at(180 + a, 0.50)) for a in range(-34, 35, 4)] + [px(*q.at(180 + a, 0.32)) for a in range(38, -39, -4)]
    d.polygon(p, fill=(150, 155, 120))
    for a in (-9, 9):
        q.tick(180 + a, 0.30, 0.51, 0.02, BLACK)
    c = px(*q.at(180, 0.41))
    r = 0.075 * q.r * S
    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(10, 10, 10))
    q = G["ai"]
    q.arc(-180, 180, 0.80, 1.08, (24, 24, 25))
    for a in (0, 10, 20, 30, 60, 90):
        for s in (-1, 1):
            q.tick(s * a, 0.86 if a % 30 else 0.83, 0.97, 0.022 if a % 30 else 0.04)
    q = G["hdg"]
    for a in range(0, 360, 45):
        q.tick(a, 0.93, 1.03, 0.035)
    for i, (n, top, a, b) in enumerate((("fuel_l", "L", "E", "F"), ("fuel_r", "R", "E", "F"), ("oil_t", "OIL °F", "100", "245"), ("oil_p", "OIL PSI", "0", "115"))):
        q = G[n]
        for v in range(0, 11, 1):
            q.tick(ang(n, v / 10), 0.76 if v % 5 else 0.68, 0.94, 0.025 if v % 5 else 0.05)
        if n.startswith("oil"):
            q.arc(ang(n, 0.25), ang(n, 0.85), 0.86, 0.95, GREEN)
            q.tick(ang(n, 1.0), 0.62, 0.95, 0.07, RED)
        else:
            q.tick(ang(n, 0.0), 0.62, 0.95, 0.07, RED)
        q.num(-64, 0.72, a, 0.20 if len(a) < 3 else 0.17)
        q.num(64, 0.72, b, 0.20 if len(b) < 3 else 0.17)
        q.label(0, -0.38, top, 0.20)
        q.label(0, -0.68, "FUEL GAL" if n.startswith("fuel") else "", 0.12)
    q = G["flaps"]
    for v in (0, 10, 20, 30):
        q.tick(ang("flaps", v), 0.74, 0.95, 0.05)
        q.num(ang("flaps", v), 0.54, str(v), 0.19)
    q.arc(ang("flaps", 0), ang("flaps", 10), 0.90, 0.96, (120, 190, 215))
    q.arc(ang("flaps", 10), ang("flaps", 30), 0.90, 0.96, WHITE)
    q.label(0, -0.50, "FLAPS", 0.17)
    q.label(0, -0.75, "DEG", 0.11)
    q = G["clock"]
    for v in range(60):
        q.tick(v * 6, 0.88 if v % 5 else 0.80, 0.96, 0.016 if v % 5 else 0.045)
    for v in (12, 3, 6, 9):
        q.num(v * 30, 0.62, str(v), 0.24)
    q.label(0, 0.27, "QUARTZ", 0.09)
    q = G["vac"]
    for v in range(11):
        q.tick(-60 + v * 12, 0.76, 0.94, 0.03)
    q.arc(-12, 24, 0.86, 0.95, GREEN)
    q.num(-72, 0.70, "3", 0.18)
    q.num(72, 0.70, "7", 0.18)
    q.label(0, -0.38, "VACUUM", 0.14)
    q.label(0, -0.62, "IN. HG", 0.11)
    for n, a, b, s, t, green in (("egt", "", "", "EGT", "25°F / DIV", (0, 34)), ("amp", "60", "60", "AMP", "-        +", None)):
        q = G[n]
        for v in range(13 if green else 9):
            q.tick(-60 + v * (10 if green else 15), 0.76 if v % 4 == 0 else 0.84, 0.95, 0.045 if v % 4 == 0 else 0.026)
        if green:
            q.arc(*green, 0.86, 0.95, GREEN)
            q.tick(48, 0.66, 0.95, 0.07, RED)
        q.num(-76, 0.70, a, 0.18)
        q.num(76, 0.70, b, 0.18)
        q.label(0, -0.34, s, 0.20)
        q.label(0, -0.64, t, 0.13)
    for n, hd in (("vor1", 64), ("vor2", 245)):
        q = G[n]
        for a in range(0, 360, 5):
            q.tick(a - hd, 0.84 if a % 10 else 0.79, 0.95, 0.013 if a % 10 else 0.022)
        for a in range(0, 360, 30):
            q.num(a - hd, 0.66, {0: "N", 90: "E", 180: "S", 270: "W"}.get(a, str(a // 10)), 0.12)
        for k in range(-5, 6):
            if k:
                c = px(q.y - k * 0.075 * q.r, q.z)
                d.ellipse([c[0] - 5, c[1] - 5, c[0] + 5, c[1] + 5], fill=WHITE)
        q.label(-0.33, 0.24, "TO", 0.08)
        q.label(0.33, 0.24, "NAV", 0.08, (220, 60, 40))
        d.polygon([px(q.y, q.z + 1.0 * q.r), px(q.y + 0.07 * q.r, q.z + 0.88 * q.r), px(q.y - 0.07 * q.r, q.z + 0.88 * q.r)], fill=(240, 150, 30))


SEG = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g", " ": ""}


def segments(y, z, s, h, colour=(255, 96, 22)):
    """seven segment figures, right edge at y, bottom at z"""
    w, gap, t = h * 0.52, h * 0.24, h * 0.13
    x = y + sum(gap * 0.7 if c == "." else w + gap for c in s)
    for c in s:
        if c == ".":
            a = px(x, z + t)
            b = px(x - t, z)
            for dr, f in ((d, colour), (g, 255)):
                dr.ellipse([a, b], fill=f)
            x -= gap * 0.7
            continue
        slant = lambda zz: (zz - z) * 0.10      # noqa: E731
        P = {"a": (0, h, w, h), "g": (0, h / 2, w, h / 2), "d": (0, 0, w, 0), "f": (0, h / 2, 0, h), "b": (w, h / 2, w, h), "e": (0, 0, 0, h / 2), "c": (w, 0, w, h / 2)}
        for k, (x0, z0, x1, z1) in P.items():
            e = 0.10 * h
            if x0 == x1:
                z0, z1 = z0 + e, z1 - e
            else:
                x0, x1 = x0 + e, x1 - e
            a, b = px(x - x0 - slant(z + z0), z + z0), px(x - x1 - slant(z + z1), z + z1)
            on = k in SEG[c]
            d.line([a, b], fill=colour if on else (30, 12, 6), width=int(t * S))
            if on:
                g.line([a, b], fill=255, width=int(t * S))
        x -= w + gap


layout_radio = []


def radios():
    yl, yr = RADIO_Y
    z = 0.478
    for n, h in RADIOS:
        zt, zb = z, z - h
        z = zb - 0.0022
        rect(yl, zt, yr, zb, (22, 22, 23), 0.001)
        it = {"name": n, "z0": zb, "z1": zt, "windows": [], "knobs": [], "buttons": []}
        mid = (zt + zb) / 2

        def window(y0, y1, z0, z1, c=(7, 6, 6)):
            rect(y0, z0, y1, z1, c, 0.0012)
            a, b = px(y0, z1), px(y1, z0)
            gl.rectangle([a, b], fill=40)
            it["windows"].append((y0, y1, z0, z1))
        if n in ("com1", "com2"):
            a = ("118.30", "121.90", "110.50", "113.60") if n == "com1" else ("121.90", "124.85", "113.60", "108.10")
            for k, s in enumerate(a):
                y0 = yl - 0.010 - k * 0.0355
                if k % 2 == 0:
                    window(y0 + 0.001, y0 - 0.0705, mid - 0.002, zt - 0.007)
            for k, s in enumerate(a):
                segments(yl - 0.010 - k * 0.0355 - 0.031, mid + 0.0050, s, 0.0079)
            text(yl - 0.013, zt - 0.0036, "COMM   USE", 0.0022, anchor="lm")
            text(yl - 0.050, zt - 0.0036, "STBY", 0.0022, anchor="lm")
            text(yl - 0.084, zt - 0.0036, "NAV    USE", 0.0022, anchor="lm")
            text(yl - 0.121, zt - 0.0036, "STBY", 0.0022, anchor="lm")
            text(yl - 0.081, zb + 0.0035, "KX 155A", 0.0018, (150, 150, 150))
            it["knobs"] += [(yl - 0.013, zb + 0.013, 0.0060, 0.0035), (yl - 0.055, zb + 0.013, 0.0085, 0.0050), (yl - 0.107, zb + 0.013, 0.0060, 0.0035), (yl - 0.147, zb + 0.013, 0.0085, 0.0050)]
            it["buttons"] += [(yl - 0.033, zb + 0.012, 0.009, 0.0055), (yl - 0.126, zb + 0.012, 0.009, 0.0055)]
            for yy in (0.033, 0.126):
                text(yl - yy, zb + 0.0062, "<->", 0.0022)
        elif n == "gps":
            window(yl - 0.036, yl - 0.126, zb + 0.008, zt - 0.006, (14, 26, 14))
            c = (150, 255, 120)
            for i, (a, b) in enumerate((("TNCM", "DTK"), ("DIS", "TK"), ("GS", "ETE"))):      # the figures are written by the game
                zz = zt - 0.0125 - i * 0.0108
                text(yl - 0.040, zz, a, 0.0052, c, "lm", "consolab.ttf", 230)
                text(yl - 0.090, zz, b, 0.0052, c, "lm", "consolab.ttf", 230)
            text(yl - 0.081, zb + 0.0038, "GPS  KLN 94", 0.0020, (150, 150, 150))
            it["knobs"] += [(yl - 0.016, zb + 0.016, 0.0088, 0.0052), (yl - 0.146, zb + 0.016, 0.0088, 0.0052)]
            it["buttons"] += [(yl - 0.016, zt - 0.010, 0.014, 0.006), (yl - 0.146, zt - 0.010, 0.014, 0.006)]
        elif n == "xpdr":
            window(yl - 0.030, yl - 0.105, mid + 0.000, zt - 0.006)
            segments(yl - 0.101, mid + 0.0030, "1200", 0.0105)
            for k in range(8):
                it["buttons"].append((yl - 0.034 - k * 0.0095, zb + 0.009, 0.0075, 0.0065))
            text(yl - 0.125, zb + 0.0036, "TRANSPONDER", 0.0018, (150, 150, 150))
            it["knobs"].append((yl - 0.143, mid + 0.003, 0.0085, 0.0))
            it["buttons"].append((yl - 0.013, mid + 0.004, 0.010, 0.007))
            for a, s in ((-120, "OFF"), (-60, "SBY"), (0, "TST"), (60, "ON"), (120, "ALT")):
                text(yl - 0.143 - math.sin(math.radians(a)) * 0.0128, mid + 0.003 + math.cos(math.radians(a)) * 0.0128, s, 0.0019)
        elif n == "ap":
            window(yl - 0.025, yl - 0.112, mid - 0.0005, zt - 0.006)
            text(yl - 0.030, mid + 0.0075, "ROL", 0.0055, (255, 90, 25), "lm", "consolab.ttf", 230)
            text(yl - 0.106, mid + 0.0075, "1200 FT", 0.0055, (255, 90, 25), "rm", "consolab.ttf", 230)
            for k, s in enumerate(("AP", "HDG", "NAV", "APR", "REV", "ALT")):
                it["buttons"].append((yl - 0.030 - k * 0.0155, zb + 0.0095, 0.0125, 0.0070))
                text(yl - 0.030 - k * 0.0155, zb + 0.0036, s, 0.0021)
            it["knobs"].append((yl - 0.143, mid + 0.001, 0.0088, 0.0052))
            it["buttons"].append((yl - 0.012, mid + 0.004, 0.009, 0.007))
        else:
            for k, s in enumerate(("COM1", "COM2", "NAV1", "NAV2", "MKR", "ADF", "DME", "SPR")):
                it["buttons"].append((yl - 0.040 - k * 0.0120, mid + 0.002, 0.0098, 0.0080))
                text(yl - 0.040 - k * 0.0120, zb + 0.0060, s, 0.0021)
            it["knobs"] += [(yl - 0.013, mid, 0.0070, 0.0040), (yl - 0.149, mid, 0.0070, 0.0)]
            for k, c in enumerate(((60, 110, 255), (255, 170, 30), (235, 235, 225))):
                c0 = px(yl - 0.0275, mid + 0.008 - k * 0.0075)
                d.ellipse([c0[0] - 14, c0[1] - 14, c0[0] + 14, c0[1] + 14], fill=tuple(v // 3 for v in c))
        for yy in (yl - 0.004, yr + 0.004):
            text(yy, zb + 0.004, "", 0.001)
        layout_radio.append(it)


def seam(pts, w=0.0016):
    """joint between two plates of the panel: dark gap, lit lower edge"""
    q = [px(*p) for p in pts]
    d.line([(x + 5, y + 7) for x, y in q], fill=(132, 129, 122), width=int(w * 0.5 * S))
    d.line(q, fill=(14, 14, 14), width=int(w * S), joint="curve")


def prints():
    seam([(0.0155, 0.60), (0.0155, 0.166), (0.115, 0.166), (0.115, 0.148)][:2])
    seam([(-0.1685, 0.60), (-0.1685, 0.170)])
    seam([(0.60, 0.1475), (0.240, 0.1475), (0.225, 0.140), (0.045, 0.140), (0.035, 0.166), (-0.60, 0.170)][3:6][::-1][:2])
    seam([(0.60, 0.047), (-0.1950, 0.047)])
    seam([(-0.240, 0.60), (-0.240, 0.170)])
    # annunciator strip above the six
    rect(0.281 + 0.085, 0.481, 0.281 - 0.085, 0.462, (12, 12, 12), 0.0015)
    for k, (s, c) in enumerate((("LOW FUEL", (255, 170, 20)), ("OIL PRESS", (255, 40, 25)), ("L VAC R", (255, 170, 20)), ("VOLTS", (255, 40, 25)))):
        y_ = 0.281 + 0.0615 - k * 0.041
        rect(y_ + 0.0190, 0.4785, y_ - 0.0190, 0.4645, tuple(int(12 + v * 0.10) for v in c), 0.0008, (58, 58, 56), 0.0003)      # unlit lamps behind coloured glass
        text(y_, 0.4715, s, 0.0034, tuple(int(60 + v * 0.62) for v in c), lit=26)
    # rocker switches
    for s, y, n in SWITCHES:
        w = 0.019 * n
        text(y - (n - 1) * 0.0095, SWITCH_Z + 0.0205, s, 0.0036)
        if n == 1:
            text(y, SWITCH_Z - 0.0260, "OFF", 0.0028, (190, 190, 185))
        elif s == "MASTER":
            text(y, SWITCH_Z - 0.0260, "ALT", 0.0030)
            text(y - 0.019, SWITCH_Z - 0.0260, "BAT", 0.0030)
        else:
            text(y, SWITCH_Z - 0.0260, "BUS 1", 0.0028)
            text(y - 0.019, SWITCH_Z - 0.0260, "BUS 2", 0.0028)
    for (s, a), y in zip(CBS, CB_Y):
        text(y, CB_Z + 0.0155, s, 0.0038)
    # ignition lock
    for a, s in ((-70, "OFF"), (-35, "R"), (0, "L"), (35, "BOTH"), (70, "START")):
        r = 0.0195
        text(0.4400 - math.sin(math.radians(a)) * r * 1.08, 0.190 + math.cos(math.radians(a)) * r, s, 0.0032)
    text(0.4110, 0.1840, "MAGNETOS", 0.0034, anchor="lm")      # beside the lock: the key hangs down in front of what is below it
    # push-pull controls
    for (s, y, z), t, c in zip(KNOBS, ("PUSH OPEN", "PULL LEAN", "PULL ON", "PULL ON"), (WHITE, (245, 145, 132), WHITE, WHITE)):
        text(y, z + 0.0430, s, 0.0046 if y > -0.1 else 0.0036, c)
        text(y, z + 0.0345, t, 0.0032 if y > -0.1 else 0.0029)
    # flap switch: slot, detents and figures left of the lever, which stands out towards the right as the pilot sees it
    fl, fr, f0, f1 = FLAPS
    fm = fr + 0.0140
    text((fl + fr) / 2, f1 - 0.0075, "WING FLAPS", 0.0032)
    rect(fm + 0.0035, f1 - 0.0150, fm - 0.0035, f0 + 0.0060, (6, 6, 6), 0.002, (120, 120, 116), 0.0003)
    for k, s in enumerate(("UP", "10", "20", "FULL")):
        zz = f1 - 0.0205 - k * 0.0163
        text(fm + 0.0105, zz, s, 0.0032, anchor="rm")
        d.line([px(fm + 0.0085, zz), px(fm + 0.0045, zz)], fill=WHITE, width=6)
    # right side: placards, glove box, hour meter
    text(-0.3850, 0.452, "Skyhawk", 0.0125, (196, 194, 186), name="georgiai.ttf")
    text(-0.3850, 0.434, "N172SS", 0.0052, (190, 188, 180))
    t = ["THIS AIRPLANE MUST BE OPERATED AS A NORMAL OR UTILITY", "CATEGORY AIRPLANE IN COMPLIANCE WITH THE OPERATING", "LIMITATIONS STATED IN PLACARDS, MARKINGS AND MANUALS.",
         "NO ACROBATIC MANEUVERS, INCLUDING SPINS, APPROVED.", "MANEUVERING SPEED 105 KIAS   FLIGHT INTO KNOWN ICING PROHIBITED"]
    rect(-0.300, 0.395, -0.470, 0.350, (20, 20, 21), 0.001, (120, 120, 116), 0.0003)
    for i, s in enumerate(t):
        text(-0.385, 0.3885 - i * 0.0075, s, 0.0027, (205, 205, 198))
    rect(-0.300, 0.335, -0.345, 0.312, (12, 12, 12), 0.001, (110, 110, 108), 0.0004)
    text(-0.3225, 0.3235, "0 4 1 7 2", 0.0050, WHITE)
    text(-0.3225, 0.3065, "HOBBS  HOURS", 0.0032)
    rect(-0.395, 0.335, -0.470, 0.312, (16, 16, 17), 0.001, (110, 110, 108), 0.0004)
    for i, (a, b) in enumerate((("FOR", "N   030   060   E   120   150"), ("STEER", "001  031  062  091  121  149"))):
        text(-0.3985, 0.3290 - i * 0.0085, a, 0.0021, anchor="lm")
        text(-0.4665, 0.3290 - i * 0.0085, b, 0.0021, anchor="rm")
    # checklist card
    y0, y1, z0, z1 = CARD
    rect(y0, z1, y1, z0, (214, 211, 198), 0.003, (60, 60, 60), 0.0004)
    rect(y0 - 0.002, z1 - 0.010, y1 + 0.002, z1 - 0.022, (24, 40, 92), 0.001)
    text((y0 + y1) / 2, z1 - 0.016, "NORMAL PROCEDURES", 0.0052, (240, 240, 235), name=FL)
    INK = (22, 22, 24)
    rows = (("BEFORE TAKEOFF", ""), ("FLIGHT CONTROLS", "FREE"), ("FUEL SELECTOR", "BOTH"), ("MIXTURE", "RICH"), ("MAGNETOS", "1800 RPM"), ("FLAPS", "0 - 10°"),
            ("BEFORE LANDING", ""), ("AIRSPEED", "65 - 75 KIAS"), ("CARB / FUEL PUMP", "ON"), ("FLAPS", "AS REQUIRED"), ("LANDING LIGHT", "ON"))
    for i, (a, b) in enumerate(rows):
        zz = z1 - 0.0295 - i * 0.0086
        if b:
            text(y0 - 0.006, zz, a, 0.0047, INK, "lm")
            text(y1 + 0.006, zz, b, 0.0047, INK, "rm")
        else:
            text(y0 - 0.006, zz, a, 0.0050, (150, 24, 20), "lm", FL)
    text(-0.2020, 0.300, "ELT", 0.0042)
    text(-0.2020, 0.262, "ON  ARM  RESET", 0.0028)
    text(-0.2020, 0.452, "PHONE", 0.0034)
    text(-0.2020, 0.408, "MIC", 0.0034)
    text(-0.4050, 0.094, "MAX 5 LBS", 0.0038)


dials()
radios()
prints()
a = np.asarray(im.resize((TW, TH), Image.LANCZOS), np.float32) / 255
gw = np.asarray(glow.resize((TW, TH), Image.BOX), np.float32) / 255
ro = np.asarray(gloss.resize((TW, TH), Image.BOX), np.float32) / 255
rng = np.random.default_rng(5)
fine = gaussian_filter(rng.standard_normal((TH, TW)).astype(np.float32), 0.8)
big = gaussian_filter(rng.standard_normal((TH, TW)).astype(np.float32), 40)
fine, big = fine / fine.std(), big / big.std()
plate = np.clip(1 - np.abs(ro - 150 / 255) * 30, 0, 1)
# grained paint, hand marks, fine scratches, bright rubbed places around the switches
scr = Image.new("L", (TW, TH), 0)
sd = ImageDraw.Draw(scr)
for _ in range(420):
    x, y, l, t = rng.uniform(0, TW), rng.uniform(0, TH), rng.exponential(45), rng.normal(0.15, 0.7)
    sd.line([x, y, x + l * math.cos(t), y + l * math.sin(t)], fill=int(rng.uniform(25, 110)), width=1)
for _ in range(500):
    x, y = (W / 2 - rng.uniform(0.10, 0.51)) * TW / W, (Z1 - rng.normal(SWITCH_Z, 0.018)) * TW / W
    t, l = rng.normal(1.3, 0.5), rng.exponential(16)
    sd.line([x, y, x + l * math.cos(t), y + l * math.sin(t)], fill=int(rng.uniform(30, 130)), width=1)
scr = np.asarray(scr, np.float32) / 255
a = a * (1 + plate[..., None] * (0.05 * fine + 0.018 * big)[..., None]) + plate[..., None] * scr[..., None] * np.array([0.26, 0.25, 0.23])
Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Panel.png"))
r2 = np.clip(ro + plate * (0.02 * big - 0.12 * scr), 0.1, 1)
# light of the post lamps at night: one at the upper edge of every instrument, a weak strip above the switches, a map lamp on the right
yy, zz = np.meshgrid(W / 2 - (np.arange(TW) + 0.5) * W / TW, Z1 - (np.arange(TH) + 0.5) * W / TW)
pool = np.zeros((TH, TW), np.float32)
for y, z, r in [(q[1], q[2], q[3]) for q in GAUGES + STATIC]:
    d2 = ((yy - y) ** 2 + (zz - z - 0.95 * r) ** 2) / r ** 2
    pool = np.maximum(pool, (1.0 / (1.0 + 1.1 * d2) ** 2 * 1.15).astype(np.float32))
for y, z, sy, sz, k in ((0.40, 0.125, 0.13, 0.030, 0.30), (0.28, 0.020, 0.22, 0.020, 0.18), (-0.08, 0.130, 0.10, 0.035, 0.28), (-0.38, 0.385, 0.09, 0.060, 0.30), (-0.405, 0.190, 0.07, 0.060, 0.34), (-0.23, 0.120, 0.05, 0.035, 0.24)):
    pool = np.maximum(pool, (k * np.exp(-((yy - y) / sy) ** 2 - ((zz - z) / sz) ** 2)).astype(np.float32))
for q in [(-0.075, it_['z0'], it_['z1']) for it_ in layout_radio]:      # what spills over from the lamps and displays onto the radio housings
    box = np.clip((0.080 - np.abs(yy - q[0])) / 0.006, 0, 1) * np.clip((zz - q[1]) / 0.004, 0, 1) * np.clip((q[2] - zz) / 0.004, 0, 1)
    pool = np.maximum(pool, (box * (0.50 + 0.35 * np.exp(-((zz - q[2]) / 0.012) ** 2))).astype(np.float32))
orm = np.stack([gw, r2, np.clip(pool, 0, 1)], -1)
Image.fromarray((orm * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Panel_ORM.png"))

# ---------------------------------------------------------------- moving parts ---
N = 2048
m = Image.new("RGB", (N * 2, N * 2), (236, 234, 226))
d = ImageDraw.Draw(m)


def fnt(h, name=F):
    return ImageFont.truetype(name, h)


# heading card: upper left quarter, seen from the seat, north up
c, R = N / 2, N / 2 - 4
d.rectangle([0, 0, N, N], fill=FACE)
for a_ in range(0, 360, 5):
    t = math.radians(a_)
    l = 0.80 if a_ % 10 == 0 else 0.87
    d.line([c + math.sin(t) * R * l, c - math.cos(t) * R * l, c + math.sin(t) * R * 0.96, c - math.cos(t) * R * 0.96], fill=WHITE, width=22 if a_ % 10 == 0 else 13)
for a_ in range(0, 360, 30):
    s = {0: "N", 90: "E", 180: "S", 270: "W"}.get(a_, str(a_ // 10))
    t = Image.new("L", (520, 520), 0)
    ImageDraw.Draw(t).text((260, 260), s, font=fnt(250 if a_ % 90 == 0 else 200), fill=255, anchor="mm")
    t = t.rotate(-a_, Image.BICUBIC)
    r = math.radians(a_)
    m.paste(WHITE, (int(c + math.sin(r) * R * 0.63 - 260), int(c - math.cos(r) * R * 0.63 - 260)), t)
# horizon ball: upper right quarter; 180 degrees wide and high, middle = level flight, sky above
SKY, EARTH = (48, 128, 200), (112, 68, 32)
d.rectangle([N, 0, 2 * N, N / 2], fill=SKY)
d.rectangle([N, N / 2, 2 * N, N], fill=EARTH)
d.rectangle([N, N / 2 - 9, 2 * N, N / 2 + 9], fill=(245, 245, 240))
for p in (-20, -10, 10, 20):
    y, w = N / 2 - p / 180 * N, (0.10 if p % 20 else 0.15) * N
    d.line([N * 1.5 - w, y, N * 1.5 + w, y], fill=(245, 245, 240), width=14)
    if p % 10 == 0:
        for s in (-1, 1):
            d.text((N * 1.5 + s * (w + 70), y), str(abs(p)), font=fnt(80), fill=(245, 245, 240), anchor="mm")
for k in range(-4, 5):
    if k:
        d.line([N * 1.5 + k * 40, N / 2, N * 1.5 + k * 230, N], fill=(150, 105, 62), width=6)
# whiskey compass card: a strip, once around; the numbers are read from behind, so heading 30 stands to the left of 0
y0 = N + 40
d.rectangle([0, N, 2 * N, N + 640], fill=(14, 14, 14))
for a_ in range(0, 360, 5):
    x = (1 - a_ / 360) * 2 * N % (2 * N)
    for xx in (x, x - 2 * N):
        d.line([xx, N + 640, xx, N + (430 if a_ % 10 == 0 else 510)], fill=WHITE, width=12)
    if a_ % 30 == 0:
        s = {0: "N", 90: "E", 180: "S", 270: "W"}.get(a_, str(a_ // 10))
        for xx in (x, x - 2 * N, x + 2 * N):
            d.text((xx, N + 230), s, font=fnt(290), fill=WHITE, anchor="mm")
m.resize((1024, 1024), Image.LANCZOS).save(os.path.join(OUT, "T_Gauges.png"))

json.dump({"panel_x": PANEL_X, "width": W, "z0": Z0, "z1": Z1, "gauges": [{"name": n, "y": y, "z": z, "r": r, "kind": k} for n, y, z, r, k in GAUGES],
           "static": [{"name": n, "y": y, "z": z, "r": r} for n, y, z, r in STATIC], "scales": {k: dict(zip(("min", "max", "a0", "a1"), v)) for k, v in SCALES.items()},
           "radio_y": RADIO_Y, "radios": layout_radio, "switches": SWITCHES, "switch_z": SWITCH_Z, "cbs": CBS, "cb_y": CB_Y, "cb_z": CB_Z, "knobs": KNOBS, "flaps": FLAPS, "glove": GLOVE, "card": CARD},
          open(os.path.join(OUT, "cockpit_layout.json"), "w"), indent=1)
print("PANEL_DONE")
