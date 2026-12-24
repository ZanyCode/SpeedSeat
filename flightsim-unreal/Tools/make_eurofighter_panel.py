"""Cockpit textures for the Eurofighter: three displays (still pictures; the game draws live values over them) and one
sheet with button legends for the panels. Run: python Tools/make_eurofighter_panel.py [out_dir]"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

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

# legends: 4 x 4 cells, each a small group of labelled buttons on panel grey
LAB = ["COM 1", "COM 2", "IFF", "NAV", "LICHT", "ANTI ICE", "APU", "BATT", "TANK", "TRIM", "GEAR", "HOOK", "O2", "ECS", "SEAT", "TEST"]
im = Image.new("RGB", (2048, 2048), (30, 32, 34))
d = ImageDraw.Draw(im)
for i, s in enumerate(LAB):
    x0, y0 = (i % 4) * 512, (i // 4) * 512
    d.rounded_rectangle([x0 + 14, y0 + 14, x0 + 498, y0 + 498], 20, fill=(38, 40, 42), outline=(18, 19, 20), width=6)
    for cx_, cy_ in ((40, 40), (472, 40), (40, 472), (472, 472)):
        d.ellipse([x0 + cx_ - 11, y0 + cy_ - 11, x0 + cx_ + 11, y0 + cy_ + 11], fill=(20, 21, 22))
    d.text((x0 + 256, y0 + 62), s, font=F(52), fill=W, anchor="mm")
    if i % 3 == 2:                       # rotary knob
        d.ellipse([x0 + 136, y0 + 150, x0 + 376, y0 + 390], fill=(14, 15, 16), outline=(70, 74, 78), width=6)
        d.line([x0 + 256, y0 + 270, x0 + 330, y0 + 190], fill=W, width=12)
        for k in range(7):
            a = math.radians(-120 + 40 * k)
            d.line([x0 + 256 + 134 * math.sin(a), y0 + 270 - 134 * math.cos(a), x0 + 256 + 156 * math.sin(a), y0 + 270 - 156 * math.cos(a)], fill=W, width=6)
    else:
        for r_ in range(3):
            for c_ in range(3):
                x, y = x0 + 74 + c_ * 126, y0 + 124 + r_ * 116
                on = (i * 7 + r_ * 3 + c_) % 11 == 0
                d.rounded_rectangle([x, y, x + 110, y + 92], 12, fill=(16, 17, 18), outline=(74, 78, 82), width=4)
                d.text((x + 55, y + 46), ("ON", "SBY", "TX", "1", "2", "3", "A", "B", "RST")[r_ * 3 + c_], font=F(36), fill=G if on else (170, 174, 176), anchor="mm")
im.save(os.path.join(OUT, "T_Ef_Panel.png"))
print("PANEL_DONE", OUT)
