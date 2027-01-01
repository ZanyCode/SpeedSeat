"""Own markings of the tracked vehicles (textures.py puts them into T_Decals)."""
ROWS = [
    (128, [("grin", 512, "@grin", None, None), ("plaque", 512, "@plaque", None, None), ("erna", 256, "ERNA", "w", None), ("sunflower", 128, "@flower", None, None),
           ("t_platt", 512, "ALLES PLATT?", "k", None)]),
    (64, [("t_schatz", 512, "KEINE SCHATZSUCHE", "k", None), ("t_loch", 512, "GRABE, WO DU STEHST", "y", None), ("t_banane", 512, "BANANEN: EILIG!", "k", None), ("t_vorfahrt", 512, "VORFAHRT? ICH!", "k", None)]),
    (64, [("t_wende", 512, "WENDET, WENN ER WILL", "w", None), ("t_abstand", 512, "ABSTAND HALTEN · BREIT", "w", "r"), ("t_rasen", 512, "RASEN NICHT ÜBERROLLEN", "k", "y")]),
]


def draw(d, name, x, y, w, h, font):
    """pictures: the grin of the bulldozer, a flower, the brass plate of the monument"""
    import math
    black, white = (26, 25, 22, 255), (228, 224, 208, 255)
    if name == "grin":                                     # wide mouth, corners up
        def lip(t, k):
            s = 2 * t - 1
            return x + w * (.03 + .94 * t), y + h * (.14 + k * (1 - s * s) ** .8 - .02 * abs(s))
        n = 40
        up, lo = [lip(i / n, .22) for i in range(n + 1)], [lip(i / n, .80) for i in range(n + 1)]
        d.polygon(up + lo[::-1], fill=(150, 28, 22, 255))
        m = 13
        for side, a, b in ((1, up, .52), (-1, lo, .48)):
            for i in range(m):
                p, q = a[int(1 + i * (n - 2) / m)], a[int(1 + (i + 1) * (n - 2) / m)]
                j = int(1 + (i + .5) * (n - 2) / m)
                d.polygon([p, q, ((p[0] + q[0]) / 2, a[j][1] + ((lo if side > 0 else up)[j][1] - a[j][1]) * b)], fill=white)
        d.line(up + lo[::-1] + up[:1], fill=black, width=int(h * .045), joint="curve")
    elif name == "flower":
        cx, cy, r = x + w / 2, y + h / 2, w * .30
        for i in range(10):
            a = i * math.pi / 5
            px, py = cx + r * math.cos(a), cy + r * math.sin(a)
            d.ellipse((px - r * .5, py - r * .5, px + r * .5, py + r * .5), fill=(230, 176, 40, 255))
        d.ellipse((cx - r * .7, cy - r * .7, cx + r * .7, cy + r * .7), fill=(70, 40, 20, 255))
    elif name == "plaque":
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(166, 122, 48, 255))
        d.rectangle((x + w * .012, y + h * .05, x + w * .988, y + h * .95), outline=(70, 48, 18, 255), width=max(2, int(h * .025)))
        for t, cy, size in (("PANZER »ERNA«", .22, .32), ("UNBESIEGT, WEIL", .52, .30), ("NIE BENUTZT", .80, .30)):
            f = font(int(h * size))
            b = d.textbbox((0, 0), t, font=f)
            d.text((x + (w - b[2] - b[0]) / 2, y + h * cy - (b[3] + b[1]) / 2), t, font=f, fill=(44, 28, 12, 255))
        for cx in (.035, .965):
            for cy in (.14, .86):
                d.ellipse((x + w * cx - h * .035, y + h * cy - h * .035, x + w * cx + h * .035, y + h * cy + h * .035), fill=(92, 66, 26, 255))
