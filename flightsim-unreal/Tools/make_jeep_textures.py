"""Draws the jeep's dials and the signs of its course: Tools/out/jeep/T_Jeep_*.png (Pillow only, own drawings)."""
import math
import os

from PIL import Image, ImageDraw, ImageFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "jeep")
os.makedirs(OUT, exist_ok=True)
K = 2   # drawn larger, then scaled down


def font(px):
    for f in ("arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, px)
        except OSError:
            pass
    return ImageFont.load_default()


def text(d, xy, s, px, fill):
    d.text(xy, s, font=font(px), fill=fill, anchor="mm")


def dial(d, cx, cy, r, top, step, minor, unit, red=None, scale=1):
    """0 at -120 deg (lower left), top at +120 deg, clockwise; the needle in UJeepRig uses the same angles."""
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(12, 13, 14), outline=(150, 152, 150), width=8 * K // 2)
    ang = lambda v: math.radians(-120 + 240 * v / top)
    if red:
        d.arc((cx - r * .9, cy - r * .9, cx + r * .9, cy + r * .9), math.degrees(ang(red)) - 90, 30, fill=(190, 30, 20), width=9 * K)
    n = int(round(top / minor))
    for i in range(n + 1):
        v = i * minor
        big = abs(v / step - round(v / step)) < 1e-6
        a, r0 = ang(v), r * (.76 if big else .83)
        d.line((cx + math.sin(a) * r0, cy - math.cos(a) * r0, cx + math.sin(a) * r * .91, cy - math.cos(a) * r * .91), fill=(235, 235, 225), width=(5 if big else 2) * K)
        if big:
            text(d, (cx + math.sin(a) * r * .60, cy - math.cos(a) * r * .60), str(int(v / scale)), int(r * .17), (235, 235, 225))
    text(d, (cx, cy + r * .45), unit, int(r * .14), (200, 200, 190))


# instrument cluster, 2:1: left speed, right engine speed
im = Image.new("RGB", (1024 * K, 512 * K), (26, 26, 27))
d = ImageDraw.Draw(im)
dial(d, 256 * K, 256 * K, 236 * K, 160, 20, 10, "km/h")
dial(d, 768 * K, 256 * K, 236 * K, 6000, 1000, 500, "x1000 U/min", red=5000, scale=1000)
im.resize((1024, 512), Image.LANCZOS).save(os.path.join(OUT, "T_Jeep_Dials.png"))

# signs, 1024 x 1024: start banner on top (4:1), arrow board below left (2:1), number plate below right
im = Image.new("RGB", (1024 * K, 1024 * K), (235, 232, 220))
d = ImageDraw.Draw(im)
sq = 32 * K
for x in range(0, 1024 * K, sq):
    for y in (0, 256 * K - sq):
        if (x // sq) % 2:
            d.rectangle((x, y, x + sq - 1, y + sq - 1), fill=(15, 15, 15))
        else:
            d.rectangle((x, y, x + sq - 1, y + sq - 1), fill=(240, 240, 235))
d.rectangle((0, sq, 1024 * K, 256 * K - sq), fill=(205, 60, 22))
text(d, (512 * K, 128 * K), "SPEEDSEAT PARCOURS", 80 * K, (250, 245, 230))
d.rectangle((0, 256 * K, 512 * K, 512 * K), fill=(238, 196, 30))
for i in range(3):
    x = (60 + 145 * i) * K
    d.polygon([(x, 290 * K), (x + 55 * K, 290 * K), (x + 125 * K, 384 * K), (x + 55 * K, 478 * K), (x, 478 * K), (x + 70 * K, 384 * K)], fill=(18, 18, 18))
d.rectangle((512 * K, 256 * K, 1024 * K, 384 * K), fill=(236, 236, 230), outline=(20, 20, 20), width=6 * K)
text(d, (768 * K, 322 * K), "JEEP 1", 84 * K, (20, 20, 24))
im.resize((1024, 1024), Image.LANCZOS).save(os.path.join(OUT, "T_Jeep_Signs.png"))
print("textures written to", OUT)
