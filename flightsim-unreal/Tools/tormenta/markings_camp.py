"""Own markings of the camp buildings (textures.py puts them into T_Decals)."""
import math

ROWS = [
    (128, [("c_post", 512, "FELDPOSTAMT", "k", "y"), ("c_bar", 512, "ZUR LETZTEN KOKOSNUSS", "y", "o"), ("c_menu", 256, "@menu", None, None), ("c_horn", 256, "@horn", None, None),
           ("c_stamp", 128, "@stamp", None, None), ("c_eyes", 128, "@eyes", None, None), ("c_poster", 128, "@poster", None, None), ("c_sked", 128, "@sked", None, None)]),
    (64, [("c_taube", 512, "LUFTPOST · NICHT FÜTTERN", "k", "y"), ("c_seife", 512, "SEIFE IST AUS", "b", "w"), ("c_kopf", 512, "KOPF EINZIEHEN", "k", "y"), ("c_einwurf", 256, "EINWURF", "k", None), ("c_kalt", 128, "KALT", "b", "w"), ("c_kaelter", 128, "KÄLTER", "b", "w")]),
    (64, [("c_stube", 256, "STUBE 4", "w", "o"), ("c_schlaf", 512, "MITTAGSRUHE BIS 17 UHR", "k", "y"), ("c_welle", 512, "RADIO TORMENTA · WELLE 3", "w", "o"), ("c_trink", 512, "TRINKWASSER", "w", "b"), ("c_pegel", 256, "FAST VOLL", "w", None)]),
]
INK, PAPER, CHALK = (30, 28, 24, 255), (222, 214, 188, 255), (222, 222, 210, 255)


def lines(d, font, x, y, w, h, rows, fill):
    """rows of text spread over a box, as large as fits"""
    n = len(rows)
    for i, r in enumerate(rows):
        size = int(h / n * .82)
        while size > 6 and d.textbbox((0, 0), r, font=font(size))[2] > w:
            size -= 2
        d.text((x + w / 2, y + h * (i + .5) / n), r, font=font(size), fill=fill, anchor="mm")


def draw(d, name, x, y, w, h, font):
    cx, cy = x + w / 2, y + h / 2
    if name == "menu":
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(32, 40, 36, 255))
        lines(d, font, x + w * .06, y + h * .05, w * .88, h * .9, ["HEUTE", "KOKOSMILCH  2,-", "KOKOSMILCH WARM  3,-", "WASSER: REGEN ABWARTEN"], CHALK)
        d.line((x + w * .3, y + h * .26, x + w * .7, y + h * .25), fill=CHALK, width=4)
    elif name == "horn":                                        # post horn: mouthpiece, one round turn, flared bell, cord with two tassels
        k, P = h / 100, []
        for i in range(301):
            f = i / 300
            if f < .22:
                p = (-88 + 88 * f / .22, -30 - 10 * (1 - f / .22) ** 2)
            elif f < .78:
                q = math.radians(-90 + 360 * (f - .22) / .56)
                p = ((31 - 3 * (f - .22)) * math.cos(q), 1 + (31 - 12 * (f - .22)) * math.sin(q))
            else:
                g = (f - .78) / .22
                p = (84 * g, -23.4 - 1.5 * g + 9 * g * g)
            r = 2.3 + 2.6 * f + max(0, (f - .86) / .14) ** 2.2 * 15
            P.append((p[0] - 2, p[1] + 6, r if f > .012 else 5))
        for X, Y, r in P:
            d.ellipse((cx + (X - min(r, 5)) * k, cy + (Y - r) * k, cx + (X + min(r, 5)) * k, cy + (Y + r) * k), fill=INK)
        for s in (-1, 1):
            d.line([(cx, cy + 36 * k), (cx + s * 12 * k, cy + 30 * k), (cx + s * 20 * k, cy + 38 * k)], fill=INK, width=int(2.4 * k))
            d.polygon([(cx + (s * 20 - 3) * k, cy + 36 * k), (cx + (s * 20 + 3) * k, cy + 36 * k), (cx + (s * 20 + 6) * k, cy + 49 * k), (cx + (s * 20 - 6) * k, cy + 49 * k)], fill=INK)
    elif name == "stamp":
        n, m = 9, w * .04
        d.rectangle((x + m, y + m, x + w - m, y + h - m), fill=PAPER)
        for i in range(n):
            p = m + (w - 2 * m) * (i + .5) / n
            for q in ((x + p, y + m), (x + p, y + h - m), (x + m, y + p), (x + w - m, y + p)):
                d.ellipse((q[0] - m * .8, q[1] - m * .8, q[0] + m * .8, q[1] + m * .8), fill=(0, 0, 0, 0))
        d.rectangle((x + w * .13, y + h * .13, x + w * .87, y + h * .87), fill=(46, 104, 128, 255))
        d.polygon([(x + w * .13, y + h * .80), (x + w * .35, y + h * .62), (x + w * .87, y + h * .74), (x + w * .87, y + h * .87), (x + w * .13, y + h * .87)], fill=(204, 176, 104, 255))
        d.line([(x + w * .44, y + h * .70), (x + w * .47, y + h * .50), (x + w * .54, y + h * .34)], fill=(92, 64, 38, 255), width=int(w * .035))
        for a in range(7):
            b = math.radians(a * 51 + 10)
            d.line([(x + w * .54, y + h * .34), (x + w * (.54 + .11 * math.cos(b)), y + h * (.31 + .08 * math.sin(b))), (x + w * (.54 + .20 * math.cos(b)), y + h * (.37 + .13 * math.sin(b)))], fill=(44, 92, 46, 255), width=int(w * .032))
        lines(d, font, x + w * .62, y + h * .74, w * .22, h * .13, ["55"], PAPER)
    elif name == "eyes":                                        # eye test, the answer is always the same
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(226, 224, 212, 255))
        for i, (r, s) in enumerate((("K", .30), ("O K", .20), ("O S N", .13), ("U S S E I S", .08), ("GUT FÜR DIE AUGEN", .05))):
            d.text((cx, y + h * (.18, .44, .63, .78, .90)[i]), r, font=font(int(h * s)), fill=INK, anchor="mm")
    elif name == "poster":
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(196, 120, 44, 255))
        d.ellipse((x + w * .55, y + h * .10, x + w * .85, y + h * .40), fill=(236, 206, 120, 255))
        for i in range(3):
            d.arc((x + w * (.04 + .31 * i), y + h * .50, x + w * (.34 + .31 * i), y + h * .76), 190, 350, fill=(36, 78, 104, 255), width=int(h * .05))
        d.rectangle((x, y + h * .66, x + w - 1, y + h - 1), fill=(36, 78, 104, 255))
        lines(d, font, x + w * .06, y + h * .68, w * .88, h * .30, ["ICH WILL", "URLAUB"], PAPER)
    elif name == "sked":                                        # duty roster, nearly empty
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=PAPER)
        lines(d, font, x + w * .05, y + h * .02, w * .9, h * .16, ["DIENSTPLAN"], INK)
        for i in range(6):
            d.line((x + w * .06, y + h * (.22 + .14 * i), x + w * .94, y + h * (.22 + .14 * i)), fill=(120, 112, 92, 255), width=2)
        for i in range(5):
            d.line((x + w * (.06 + .22 * i), y + h * .22, x + w * (.06 + .22 * i), y + h * .92), fill=(120, 112, 92, 255), width=2)
        for i, j in ((0, 1), (1, 0), (1, 3), (2, 2), (3, 1), (4, 0), (4, 3)):
            X, Y = x + w * (.10 + .22 * j), y + h * (.25 + .14 * i)
            d.line((X, Y, X + w * .12, Y + h * .08), fill=(168, 30, 24, 255), width=5)
            d.line((X + w * .12, Y, X, Y + h * .08), fill=(168, 30, 24, 255), width=5)
