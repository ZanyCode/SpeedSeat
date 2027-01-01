"""Own markings of the wheeled vehicles (textures.py puts them into T_Decals)."""
import math
import random

ROWS = [
    (80, [("m_linie", 512, "8  KANTINE - STRAND", "y", "k"), ("m_fahrschule", 384, "FAHRSCHULE", "r", "w"), ("m_ente", 384, "ENTE AN BORD", "k", "y"), ("m_sanka", 512, "PFLASTER & TEE", "r", "w"), ("m_gepaeck", 256, "GEPÄCK", "k", "y")]),
    (112, [("m_rest", 1024, "@rest", None, None), ("m_brush", 512, "@brush", None, None), ("m_brush2", 512, "@brush2", None, None)]),
    (64, [("m_kz1", 256, "IT - 8 08", "k", "w"), ("m_kz2", 256, "IT - 47 11", "k", "w"), ("m_kz3", 256, "IT - 0 81", "k", "w"), ("m_wer", 512, "BITTE NICHT SCHIEBEN", "w", None), ("m_langsam", 512, "10 km/h  (BERGAB 12)", "k", None), ("m_nass", 256, "@streaks", None, None)]),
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
    else:
        for i in range(26):
            xx, b = x + w * i / 26, r.random() ** 2
            d.rectangle((xx, y, xx + w * .02, y + h * (.1 + .85 * b)), fill=(44, 36, 26, 150))
