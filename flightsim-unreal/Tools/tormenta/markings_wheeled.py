"""Own markings of the wheeled vehicles (textures.py puts them into T_Decals)."""
import math
import random

ROWS = [
    (80, [("m_linie", 512, "8  KANTINE - STRAND", "y", "k"), ("m_fahrschule", 384, "FAHRSCHULE", "r", "w"), ("m_ente", 384, "ENTE AN BORD", "k", "y"), ("m_sanka", 512, "PFLASTER & TEE", "r", "w"), ("m_gepaeck", 256, "GEPÄCK", "k", "y")]),
    (112, [("m_rest", 1024, "@rest", None, None), ("m_brush", 512, "@brush", None, None), ("m_brush2", 512, "@brush2", None, None)]),
    (64, [("m_kz1", 256, "IT - 8 08", "k", "w"), ("m_kz2", 256, "IT - 47 11", "k", "w"), ("m_kz3", 256, "IT - 0 81", "k", "w"), ("m_wer", 512, "BITTE NICHT SCHIEBEN", "w", None), ("m_dreck", 512, "@dreck", None, None), ("m_nass", 256, "@streaks", None, None)]),
]


def draw(d, name, x, y, w, h, font):
    """places where the old colours of the excursion bus look through the brushed olive"""
    r = random.Random(name)
    sea, cream, red = (62, 138, 134, 255), (216, 204, 166, 255), (168, 62, 40, 255)
    if name == "rest":
        for i in range(34):                             # brush strokes end raggedly: horizontal streaks of the old paint
            yy = y + h * (.04 + .92 * i / 34)
            a = x + w * (.02 + .07 * r.random())
            b = x + w * (.98 - .07 * r.random())
            d.rectangle((a, yy, b, yy + h * .032), fill=sea if i > 4 else cream)
        f = font(int(h * .60))
        d.text((x + w * .10, y + h * .14), "Insel-Rundfahrten", font=f, fill=cream)
        for i in range(16):
            yy, a = y + h * r.random() * .96, x + w * r.random()
            d.rectangle((a, yy, min(x + w, a + w * .14 * r.random()), yy + h * .026), fill=(0, 0, 0, 0))
    elif name.startswith("brush"):
        for i in range(30):
            yy = y + h * i / 30
            m = math.sin(math.pi * (i + .5) / 30) ** .5
            a = x + w * (.5 - .46 * m * (.55 + .45 * r.random()))
            b = x + w * (.5 + .46 * m * (.55 + .45 * r.random()))
            d.rectangle((a, yy, b, yy + h * (.018 + .018 * r.random())), fill=sea if name == "brush" else cream if i % 7 else red)
    elif name == "dreck":                               # road dust thrown up along the sill: dense below, single splashes above
        for k in range(int(h * .45)):
            d.rectangle((x, y + h - 1 - k, x + w - 1, y + h - k), fill=(148, 124, 90, int(255 * (1 - k / (h * .45)) ** .8)))
        for i in range(900):
            v = r.random() ** 2.6
            xx, yy, q = x + w * r.random(), y + h * (1 - v), 1 + r.random() * 3.2 * (1 - v)
            d.ellipse((max(x, xx - q * 1.5), max(y, yy - q), min(x + w - 1, xx + q * 1.5), min(y + h - 1, yy + q)), fill=(148, 124, 90, int(150 + 105 * r.random() * (1 - v))))
    else:                                               # rusty water: thin streaks that fade out
        for i in range(60):
            xx, b, dark = x + w * r.random(), r.random() ** 2, r.randint(90, 200)
            n, q = int(h * (.15 + .8 * b)), .6 + 1.3 * r.random()
            for k in range(n):
                d.rectangle((max(x, xx - q), y + k, min(x + w - 1, xx + q), y + k + 1), fill=(86, 68, 44, int(dark * (1 - k / n))))
