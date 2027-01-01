"""Own markings of the story campaign "Omas Stuhl" (textures.py puts them into T_Decals). The label of the bean tin is cut into an upper and a lower half."""
import math

import numpy as np
from PIL import Image, ImageDraw

ROWS = [
    (176, [("bean_up", 560, "@bean_up", None, None), ("bean_lo", 560, "@bean_lo", None, None), ("lace", 192, "@lace", None, None), ("c_ziehen", 384, "@ziehen", None, None), ("c_druecken", 352, "@druecken", None, None)]),
    (80, [("c_wunder", 448, "WUNDERWAFFE Nr. 1", "k", "y"), ("c_brause", 448, "TREIBSTOFF: BRAUSE", "r", "w"), ("c_scale", 512, "@scale", None, None), ("c_xxl", 192, "XXL", "y", None), ("c_speedseat", 448, "SPEEDSEAT", "y", None)]),
]
RED, CREAM, BLACK, YEL = (158, 26, 20, 255), (236, 222, 184, 255), (26, 24, 20, 255), (240, 178, 36, 255)


def text(d, cx, cy, w, h, s, font, fill, edge=None, e=0):
    """one line, as large as fits into w x h, centred"""
    size = int(h * 1.35)
    while True:
        f = font(size)
        b = d.textbbox((0, 0), s, font=f, stroke_width=e)
        if b[2] - b[0] <= w and b[3] - b[1] <= h or size < 8:
            break
        size -= 2
    d.text((cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2), s, font=f, fill=fill, stroke_width=e, stroke_fill=edge)


def bean(d, cx, cy, s, a=0.0, col=(126, 52, 22, 255), line=7):
    """kidney shape of height 2 s, turned by a"""
    P = []
    for i in range(60):
        q = 2 * math.pi * i / 60
        x, y = .62 * math.cos(q), math.sin(q)
        x -= .30 * (1 - y * y) * (.5 - x)                 # the hollow side
        P.append((cx + s * (x * math.cos(a) - y * math.sin(a)), cy + s * (x * math.sin(a) + y * math.cos(a))))
    d.polygon(P, fill=col)
    d.line(P + P[:2], fill=BLACK, width=line, joint="curve")


def label(w, h, font):
    im = Image.new("RGBA", (w, h), RED)
    d = ImageDraw.Draw(im)
    cx, cy = w * .36, h * .635
    for i in range(20):                                    # rays behind the hero
        a, b = 2 * math.pi * i / 20, 2 * math.pi * (i + .5) / 20
        d.polygon([(cx, cy), (cx + 2 * w * math.cos(a), cy + 2 * w * math.sin(a)), (cx + 2 * w * math.cos(b), cy + 2 * w * math.sin(b))], fill=(190, 52, 24, 255))
    for y0, y1, c in ((0, .045, YEL), (.045, .06, BLACK), (.94, .955, BLACK), (.955, 1, YEL)):
        d.rectangle((0, h * y0, w, h * y1), fill=c)
    text(d, w * .5, h * .205, w * .60, h * .22, "BOHNEN", font, YEL, BLACK, 14)
    # bowl of beans, steaming
    bx, by = w * .68, h * .68
    for k in (-1, 0, 1):
        q = [(bx + k * w * .075 + w * .013 * math.sin(i * .55 + k), by - h * .12 - i * h * .0085) for i in range(20)]
        d.line(q, fill=CREAM, width=11, joint="curve")
    for i in range(9):
        bean(d, bx + (i - 4) * w * .034, by - h * (.055 + .035 * (i % 2)), h * .052, 1.0 + i * .9, (150, 66, 26, 255) if i % 2 else (112, 44, 18, 255), 5)
    d.chord((bx - w * .18, by - h * .24, bx + w * .18, by + h * .17), 0, 180, fill=(74, 80, 46, 255), outline=BLACK, width=8)
    d.rounded_rectangle((bx - w * .195, by - h * .055, bx + w * .195, by - h * .010), 14, fill=(98, 104, 62, 255), outline=BLACK, width=7)
    text(d, bx, by + h * .065, w * .20, h * .06, "FÜR HELDEN", font, CREAM)
    text(d, bx + w * .02, h * .895, w * .34, h * .055, "1 PORTION = 1 KOMPANIE", font, CREAM)
    # the proud bean: cape, body, arms on the hips, face, helmet
    s = h * .222
    d.polygon([(cx - s * .2, cy - s * .45), (cx + s * .45, cy - s * .35), (cx + s * 1.25, cy + s * 1.0), (cx + s * .72, cy + s * .86), (cx + s * .35, cy + s * 1.08)], fill=YEL, outline=BLACK, width=8)
    for m in (-1, 1):
        d.line([(cx + m * s * .22, cy + s * .8), (cx + m * s * .30, cy + s * 1.16)], fill=BLACK, width=20)
        d.ellipse((cx + m * s * .38 - s * .24, cy + s * 1.06, cx + m * s * .38 + s * .24, cy + s * 1.25), fill=BLACK)
        d.line([(cx + m * s * .55, cy - s * .02), (cx + m * s * 1.0, cy + s * .24), (cx + m * s * .48, cy + s * .46)], fill=BLACK, width=20, joint="curve")
    bean(d, cx, cy, s, .10, line=11)
    d.ellipse((cx - s * .42, cy - s * .62, cx - s * .26, cy - s * .18), fill=(170, 86, 44, 255))
    for m in (-1, 1):
        ex, ey = cx + s * (.06 + m * .17), cy - s * .22
        d.ellipse((ex - s * .13, ey - s * .17, ex + s * .13, ey + s * .17), fill=(246, 240, 222, 255), outline=BLACK, width=6)
        d.ellipse((ex + s * .00, ey - s * .05, ex + s * .09, ey + s * .09), fill=BLACK)
        d.line([(ex - m * s * .12, ey - s * .17), (ex + m * s * .15, ey - s * .25)], fill=BLACK, width=13)
    d.chord((cx - s * .22, cy - s * .10, cx + s * .36, cy + s * .30), 10, 170, fill=CREAM, outline=BLACK, width=7)
    hy = cy - s * .44
    d.pieslice((cx - s * .68, hy - s * .74, cx + s * .74, hy + s * .74), 180, 360, fill=(92, 98, 50, 255), outline=BLACK, width=10)
    d.rounded_rectangle((cx - s * .82, hy - s * .09, cx + s * .88, hy + s * .07), 18, fill=(70, 76, 38, 255), outline=BLACK, width=8)
    text(d, cx + s * .03, hy - s * .38, s * .5, s * .36, "1", font, YEL, BLACK, 5)
    return im


def draw(d, name, x, y, w, h, font):
    cx, cy = x + w / 2, y + h / 2
    if name.startswith("bean"):
        e = 4                                              # the rim that decal_uv leaves out (2 px at double size)
        full = label(w, 2 * (h - 2 * e), font)
        up = name.endswith("up")
        im = Image.new("RGBA", (w, h))
        im.paste(full, (0, e if up else e - (h - 2 * e)))
        if up:
            im.paste(full.crop((0, 0, w, e)), (0, 0))
        else:
            im.paste(full.crop((0, full.height - e, w, full.height)), (0, h - e))
        # textures.py clouds all markings a little; taken out here, otherwise the joint of the halves shows on the tin
        import textures
        n = np.repeat(np.repeat(textures.noise(16, 93, textures.DH)[y // 2:(y + h) // 2, x // 2 % textures.DH:][:, :w // 2], 2, 0), 2, 1)
        a = np.asarray(im, np.float32).copy()
        a[..., :3] *= (.92 / (.80 + .28 * n))[..., None]
        d._image.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA"), (x, y))
    elif name in ("druecken", "ziehen"):
        bg, ink = ((232, 226, 206, 255), RED) if name == "druecken" else (YEL, BLACK)
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=bg)
        d.rounded_rectangle((x + 14, y + 14, x + w - 15, y + h - 15), 20, outline=ink, width=9)
        rows = (("NICHT", .31, .30), ("DRÜCKEN!", .67, .32)) if name == "druecken" else (("AUF KEINEN FALL", .28, .20), ("ZIEHEN!", .65, .40))
        for s, q, k in rows:
            text(d, cx, y + h * q, w * .84, h * k, s, font, ink)
    elif name == "lace":                                   # crocheted doily: rings, spokes and scallops, everything between is open
        r, c = h * .485, (236, 232, 218, 255)
        for i in range(24):
            a = 2 * math.pi * i / 24
            d.line((cx, cy, cx + r * .86 * math.cos(a), cy + r * .86 * math.sin(a)), fill=c, width=6)
            for q, k in ((.88, .115), (.58, .075)):
                px, py = cx + r * q * math.cos(a), cy + r * q * math.sin(a)
                d.ellipse((px - r * k, py - r * k, px + r * k, py + r * k), outline=c, width=7)
        for q, v in ((.80, 11), (.66, 8), (.48, 12), (.30, 8)):
            d.ellipse((cx - r * q, cy - r * q, cx + r * q, cy + r * q), outline=c, width=v)
        for i in range(8):
            a = 2 * math.pi * i / 8
            px, py = cx + r * .17 * math.cos(a), cy + r * .17 * math.sin(a)
            d.ellipse((px - r * .08, py - r * .08, px + r * .08, py + r * .08), fill=c)
    elif name == "scale":                                  # scale of the lever
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(232, 226, 206, 255))
        for i, (s, c, t) in enumerate((("AUS", (60, 96, 52, 255), CREAM), ("AN", YEL, BLACK), ("OH NEIN", RED, CREAM))):
            q = x + w * (.012 + .329 * i)
            d.rectangle((q, y + 10, q + w * .318, y + h - 11), fill=c)
            text(d, q + w * .159, cy, w * .27, h * .46, s, font, t)
