"""Cessna 172 instrument panel texture + gauge layout.

Writes Tools/out/cessna/T_Panel.png (panel face with 13 instrument dials, switches, radios),
T_AttitudeBall.png, T_HeadingCard.png and cockpit_layout.json (gauge centres on the panel in
panel UV and in metres, used by build_cockpit.py and the game).

Panel plane (Blender / body axes, metres): x = PANEL_X (facing aft), y from +W/2 (left, pilot)
to -W/2 (right), z from Z0 to Z1.
"""
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "cessna")
os.makedirs(OUT, exist_ok=True)

PANEL_X = 0.90
W = 1.06
Z0, Z1 = 0.0, 0.44
PX = 2400                       # texture width
PY = int(PX * (Z1 - Z0) / W)    # keep pixels square
S = PX / W                      # pixels per metre

try:
    FONT = ImageFont.truetype("arialbd.ttf", 22)
    FONT_S = ImageFont.truetype("arial.ttf", 16)
    FONT_L = ImageFont.truetype("arialbd.ttf", 30)
except OSError:
    FONT = FONT_S = FONT_L = ImageFont.load_default()


def to_px(y, z):
    """Panel point (y left-positive, z up) -> texture pixel."""
    return ((W / 2 - y) * S, (Z1 - z) * S)


# name, y, z, radius (m), kind
GAUGES = [
    ("asi", 0.38, 0.30, 0.042, "dial"),
    ("ai", 0.28, 0.30, 0.042, "ai"),
    ("alt", 0.18, 0.30, 0.042, "dial"),
    ("tc", 0.38, 0.19, 0.042, "dial"),
    ("hdg", 0.28, 0.19, 0.042, "card"),
    ("vsi", 0.18, 0.19, 0.042, "dial"),
    ("rpm", 0.09, 0.19, 0.036, "dial"),
    ("fuel_l", 0.465, 0.10, 0.022, "dial"),
    ("fuel_r", 0.405, 0.10, 0.022, "dial"),
    ("oil_t", 0.345, 0.10, 0.022, "dial"),
    ("oil_p", 0.285, 0.10, 0.022, "dial"),
    ("flaps", 0.09, 0.30, 0.028, "dial"),
    ("clock", 0.47, 0.30, 0.024, "dial"),
]

# needle ranges: value -> angle (deg, clockwise from 12 o'clock)
SCALES = {
    "asi": {"min": 40, "max": 200, "a0": 20, "a1": 340, "labels": [40, 60, 80, 100, 120, 140, 160, 180, 200]},
    "alt": {"min": 0, "max": 1000, "a0": 0, "a1": 360, "labels": [0, 100, 200, 300, 400, 500, 600, 700, 800, 900], "lab": lambda v: str(v // 100)},
    "vsi": {"min": -2000, "max": 2000, "a0": -180 + 10, "a1": 180 - 10, "labels": [-2000, -1500, -1000, -500, 0, 500, 1000, 1500, 2000], "lab": lambda v: str(abs(v) // 100)},
    "rpm": {"min": 0, "max": 3500, "a0": -135, "a1": 135, "labels": [0, 500, 1000, 1500, 2000, 2500, 3000, 3500], "lab": lambda v: str(v // 100)},
    "tc": {"min": -1, "max": 1, "a0": -60, "a1": 60, "labels": []},
    "fuel_l": {"min": 0, "max": 1, "a0": -60, "a1": 60, "labels": [], "text": "FUEL L"},
    "fuel_r": {"min": 0, "max": 1, "a0": -60, "a1": 60, "labels": [], "text": "FUEL R"},
    "oil_t": {"min": 0, "max": 1, "a0": -60, "a1": 60, "labels": [], "text": "OIL T"},
    "oil_p": {"min": 0, "max": 1, "a0": -60, "a1": 60, "labels": [], "text": "OIL P"},
    "flaps": {"min": 0, "max": 30, "a0": -90, "a1": 30, "labels": [0, 10, 20, 30], "text": "FLAPS"},
    "clock": {"min": 0, "max": 12, "a0": 0, "a1": 360, "labels": [12, 3, 6, 9]},
}


def ang(name, v):
    sc = SCALES[name]
    t = (v - sc["min"]) / (sc["max"] - sc["min"])
    return sc["a0"] + t * (sc["a1"] - sc["a0"])


def main():
    img = Image.new("RGB", (PX, PY), (38, 39, 42))
    d = ImageDraw.Draw(img)
    # subtle panel texture: horizontal brushed lines
    for yy in range(0, PY, 3):
        c = 36 + (yy * 7 % 5)
        d.line([(0, yy), (PX, yy)], fill=(c, c + 1, c + 4))
    # radio stack (right of centre)
    rx0, ry0 = to_px(-0.02, 0.40)
    rx1, ry1 = to_px(-0.24, 0.06)
    d.rectangle([rx0, ry0, rx1, ry1], fill=(20, 20, 22), outline=(70, 70, 75), width=3)
    for i, label in enumerate(["COM1 118.30   NAV1 110.50", "COM2 121.90   NAV2 113.60", "XPDR 1200  ALT", "GPS  TNCM  DTK 064"]):
        y = ry0 + 20 + i * (ry1 - ry0 - 30) / 4
        d.rectangle([rx0 + 12, y, rx1 - 12, y + (ry1 - ry0) / 4 - 22], fill=(8, 10, 8), outline=(55, 55, 60))
        d.text((rx0 + 26, y + 14), label, fill=(80, 255, 120), font=FONT)
    # switch row
    for i, label in enumerate(["MASTER", "BCN", "LAND", "TAXI", "NAV", "STROBE", "PITOT", "AVIONICS"]):
        x, y = to_px(0.50 - i * 0.048, 0.035)
        d.rectangle([x - 12, y - 30, x + 12, y + 2], fill=(200, 30, 25) if i == 0 else (225, 225, 220), outline=(10, 10, 10))
        d.text((x - 26, y + 6), label, fill=(230, 230, 230), font=FONT_S)
    # placard
    x, y = to_px(-0.30, 0.38)
    d.text((x, y), "CESSNA 172S  SKYHAWK", fill=(200, 200, 200), font=FONT)
    d.text((x, y + 34), "N172SS   SPEEDSEAT FLIGHT", fill=(160, 160, 160), font=FONT_S)
    # throttle quadrant label, fuel selector hint
    x, y = to_px(-0.02, 0.05)
    d.text((x, y), "THROTTLE  MIXTURE", fill=(220, 220, 220), font=FONT_S)

    for name, gy, gz, r, kind in GAUGES:
        cx, cy = to_px(gy, gz)
        R = r * S
        d.ellipse([cx - R - 10, cy - R - 10, cx + R + 10, cy + R + 10], fill=(18, 18, 18), outline=(90, 90, 95), width=4)
        d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=(10, 10, 12))
        if kind == "dial" and name in SCALES:
            sc = SCALES[name]
            n_ticks = 40 if name in ("asi", "alt", "vsi", "rpm", "clock") else 8
            for k in range(n_ticks + 1):
                a = math.radians(sc["a0"] + (sc["a1"] - sc["a0"]) * k / n_ticks)
                l = 0.14 if k % 5 == 0 else 0.07
                d.line([(cx + R * 0.95 * math.sin(a), cy - R * 0.95 * math.cos(a)),
                        (cx + R * (0.95 - l) * math.sin(a), cy - R * (0.95 - l) * math.cos(a))], fill=(235, 235, 235), width=3 if k % 5 == 0 else 2)
            for v in sc["labels"]:
                a = math.radians(ang(name, v))
                txt = sc.get("lab", str)(v)
                tx, ty = cx + R * 0.66 * math.sin(a), cy - R * 0.66 * math.cos(a)
                f = FONT if R > 60 else FONT_S
                d.text((tx, ty), txt, fill=(240, 240, 240), font=f, anchor="mm")
            if name == "asi":
                # coloured arcs: white 33-85, green 48-129, yellow 129-163, red line 163
                for (v0, v1, col) in ((48, 129, (40, 200, 60)), (129, 163, (240, 210, 30))):
                    d.arc([cx - R * 0.97, cy - R * 0.97, cx + R * 0.97, cy + R * 0.97], ang("asi", v0) - 90, ang("asi", v1) - 90, fill=col, width=8)
                a = math.radians(ang("asi", 163))
                d.line([(cx + R * 0.97 * math.sin(a), cy - R * 0.97 * math.cos(a)), (cx + R * 0.8 * math.sin(a), cy - R * 0.8 * math.cos(a))], fill=(230, 30, 30), width=6)
                d.text((cx, cy + R * 0.35), "KNOTS", fill=(200, 200, 200), font=FONT_S, anchor="mm")
            if name == "rpm":
                d.arc([cx - R * 0.97, cy - R * 0.97, cx + R * 0.97, cy + R * 0.97], ang("rpm", 2100) - 90, ang("rpm", 2700) - 90, fill=(40, 200, 60), width=8)
                d.text((cx, cy + R * 0.4), "RPM x100", fill=(200, 200, 200), font=FONT_S, anchor="mm")
            if name == "alt":
                d.text((cx, cy + R * 0.35), "ALT FT", fill=(200, 200, 200), font=FONT_S, anchor="mm")
            if name == "vsi":
                d.text((cx, cy + R * 0.35), "VERT SPEED", fill=(200, 200, 200), font=FONT_S, anchor="mm")
            if name == "tc":
                d.text((cx, cy + R * 0.35), "TURN COORD", fill=(200, 200, 200), font=FONT_S, anchor="mm")
                d.line([(cx - R * 0.6, cy), (cx - R * 0.35, cy)], fill=(240, 240, 240), width=4)
                d.line([(cx + R * 0.35, cy), (cx + R * 0.6, cy)], fill=(240, 240, 240), width=4)
            if "text" in sc:
                d.text((cx, cy + R * 0.45), sc["text"], fill=(220, 220, 220), font=FONT_S, anchor="mm")
        if kind == "ai":
            d.text((cx, cy - R * 0.85), "^", fill=(240, 120, 20), font=FONT_L, anchor="mm")
        if kind == "card":
            d.line([(cx, cy - R * 0.95), (cx, cy - R * 0.7)], fill=(240, 120, 20), width=5)
    img.save(os.path.join(OUT, "T_Panel.png"))

    # attitude ball: sky / ground with pitch ladder, square texture covering +-60 deg pitch
    N = 1024
    ab = Image.new("RGB", (N, N), (60, 130, 210))
    d = ImageDraw.Draw(ab)
    d.rectangle([0, N // 2, N, N], fill=(140, 90, 40))
    d.line([(0, N // 2), (N, N // 2)], fill=(255, 255, 255), width=6)
    px_per_deg = N / 120
    for p in (5, 10, 15, 20, 30, 45):
        for sgn in (1, -1):
            y = N // 2 - sgn * p * px_per_deg
            w = 120 if p % 10 == 0 else 60
            d.line([(N // 2 - w, y), (N // 2 + w, y)], fill=(255, 255, 255), width=4)
            if p % 10 == 0:
                d.text((N // 2 + w + 10, y), str(p), fill=(255, 255, 255), font=FONT, anchor="lm")
    ab.save(os.path.join(OUT, "T_AttitudeBall.png"))

    # heading card
    N = 512
    hc = Image.new("RGB", (N, N), (10, 10, 12))
    d = ImageDraw.Draw(hc)
    c = N / 2
    for k in range(72):
        a = math.radians(k * 5)
        l = 40 if k % 6 == 0 else 20
        d.line([(c + (c - 8) * math.sin(a), c - (c - 8) * math.cos(a)), (c + (c - 8 - l) * math.sin(a), c - (c - 8 - l) * math.cos(a))], fill=(240, 240, 240), width=4)
        if k % 6 == 0:
            txt = {0: "N", 18: "E", 36: "S", 54: "W"}.get(k, str(k // 2))
            d.text((c + (c - 80) * math.sin(a), c - (c - 80) * math.cos(a)), txt, fill=(240, 240, 240), font=FONT_L, anchor="mm")
    hc.save(os.path.join(OUT, "T_HeadingCard.png"))

    layout = {"panel_x": PANEL_X, "width": W, "z0": Z0, "z1": Z1,
              "gauges": [{"name": n, "y": gy, "z": gz, "r": r, "kind": k} for (n, gy, gz, r, k) in GAUGES],
              "scales": {k: {kk: vv for kk, vv in v.items() if kk in ("min", "max", "a0", "a1")} for k, v in SCALES.items()}}
    json.dump(layout, open(os.path.join(OUT, "cockpit_layout.json"), "w"), indent=1)
    print("panel ok")


if __name__ == "__main__":
    main()
