"""Everything printed, painted or shown on a screen on Isla Tormenta: emblem, signs, posters, the wall map, screens (used by build_fort_buildings.py).

    python Tools/make_fort_prints.py

Writes Tools/out/fort/T_FortPrints.png (2048 x 2048, A = where there is paint: stencilled letters have holes) and prints.json: name -> (u0, v0, u1, v1), v up;
T_FortEmblem.png (512, for the ground of the parade square), T_FortNumbers.png (runway 09 / 27) and are drawn here too.
The garrison is made up: black storm bird on ochre, no real country or maker.
"""
import json
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "fort")
S = 2048
OCHRE, BLACK, CREAM, RED, OLIVE = (206, 148, 44), (22, 21, 20), (236, 228, 205), (168, 34, 24), (58, 66, 40)
F = {"b": "ariblk.ttf", "a": "arialbd.ttf", "i": "impact.ttf", "h": "segoeprb.ttf", "c": "consolab.ttf", "g": "georgiab.ttf", "k": "Inkfree.ttf", "m": "bahnschrift.ttf"}


def font(s, f="b"):
    return ImageFont.truetype(F[f], int(s))


def fit(d, text, w, h, f="b"):
    s = h
    while s > 6:
        b = d.multiline_textbbox((0, 0), text, font=font(s, f), align="center", spacing=s * 0.18)
        if b[2] - b[0] <= w and b[3] - b[1] <= h:
            return font(s, f), b, s * 0.18
        s *= 0.95
    return font(6, f), (0, 0, 1, 1), 1


def middle(d, text, box, col, f="b"):
    x0, y0, x1, y1 = box
    fo, b, sp = fit(d, text, x1 - x0, y1 - y0, f)
    d.multiline_text(((x0 + x1) / 2 - (b[0] + b[2]) / 2, (y0 + y1) / 2 - (b[1] + b[3]) / 2), text, font=fo, fill=col, align="center", spacing=sp)


def board(w, h, col, a=255):
    return Image.new("RGBA", (w, h), (*col, a))


def bird(n, ring=True, ground=True):
    """the emblem: a storm bird with spread wings, a flash of lightning in its claws"""
    k = 4
    N = n * k
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if ground:
        d.ellipse((N * .02, N * .02, N * .98, N * .98), fill=(*OCHRE, 255))
    if ring:
        d.ellipse((N * .02, N * .02, N * .98, N * .98), outline=(*BLACK, 255), width=int(N * .035))
        d.ellipse((N * .075, N * .075, N * .925, N * .925), outline=(*BLACK, 255), width=int(N * .008))
    P = lambda pts, c=BLACK: d.polygon([(N * (0.5 + x), N * (0.5 + y)) for x, y in pts], fill=(*c, 255))      # noqa: E731
    for s in (1, -1):
        wing = [(0.02, -0.10), (0.12, -0.20), (0.24, -0.265), (0.375, -0.255), (0.33, -0.205), (0.392, -0.165), (0.325, -0.125), (0.372, -0.075), (0.292, -0.050), (0.325, 0.005), (0.240, 0.010), (0.250, 0.065), (0.170, 0.050), (0.10, 0.075), (0.02, 0.085)]
        P([(s * x, y) for x, y in wing])
        P([(s * x, y) for x, y in [(0.0, 0.05), (0.052, 0.07), (0.125, 0.225), (0.070, 0.205), (0.062, 0.27), (0.024, 0.225), (0.0, 0.285)]])      # tail
        for a, b in (((0.075, -0.115), (0.30, -0.205)), ((0.075, -0.075), (0.305, -0.125)), ((0.075, -0.035), (0.275, -0.050)), ((0.07, 0.005), (0.21, 0.018))):      # quills
            d.line([(N * (0.5 + s * a[0]), N * (0.5 + a[1])), (N * (0.5 + s * b[0]), N * (0.5 + b[1]))], fill=(*OCHRE, 255), width=int(N * .007))
    P([(-0.055, -0.10), (-0.03, -0.17), (-0.045, -0.235), (0.0, -0.285), (0.05, -0.268), (0.115, -0.222), (0.052, -0.218), (0.036, -0.17), (0.055, -0.10), (0.05, 0.07), (0, 0.12), (-0.05, 0.07)])      # body and head, beak to the right
    d.ellipse((N * .507, N * .245, N * .529, N * .267), fill=(*OCHRE, 255))
    P([(-0.235, 0.285), (-0.02, 0.185), (-0.045, 0.242), (0.235, 0.195), (0.02, 0.318), (0.045, 0.262)], (232, 218, 172))
    return im.resize((n, n), Image.LANCZOS)


def heights():
    """land of both islands for the wall map: (north, east) -> height"""
    m = json.load(open(os.path.join(HERE, "out", "island_meta.json")))
    n = m["size"]
    a = np.fromfile(os.path.join(HERE, "out", "island_height.r16"), "<u2").reshape(n, n).astype(np.float32)
    main = (a - 32768) / 128.0 * m["z_scale"] / 100.0, m["landscape_location_cm"][0] / 100.0, m["spacing_m"]      # [east, north]
    lay = json.load(open(os.path.join(HERE, "fort_layout.json")))
    p, q = os.path.join(HERE, "out", "fort_meta.json"), os.path.join(HERE, "out", "fort_height.r16")
    fort = None
    if os.path.exists(p) and os.path.exists(q):
        f = json.load(open(p))
        try:
            k = lay["landscape"]["vertices"]
            b = np.fromfile(q, "<u2").reshape(k, k).astype(np.float32)
            fort = (b - 32768) / 128.0 * f["z_scale"] / 100.0, -(k - 1) / 2 * lay["landscape"]["spacing_m"], lay["landscape"]["spacing_m"]
        except (KeyError, ValueError):
            fort = None
    return main, fort, lay


def wallmap(w, h):
    main, fort, lay = heights()
    cn, ce = lay["centre"]
    n0, n1 = -5000.0, 5000.0
    e0 = -4900.0
    e1 = e0 + (n1 - n0) * w / h
    E, N = np.meshgrid(np.linspace(e0, e1, w), np.linspace(n1, n0, h))
    z = np.full((h, w), -30.0, np.float32)
    A, o, sp = main
    i, j = np.round((E - o) / sp).astype(int), np.round((N - o) / sp).astype(int)
    ok = (i >= 0) & (j >= 0) & (i < A.shape[0]) & (j < A.shape[1])
    z[ok] = A[i[ok], j[ok]]
    lx, ly = N - cn, E - ce
    if fort:
        A, o, sp = fort
        i, j = np.round((ly - o) / sp).astype(int), np.round((lx - o) / sp).astype(int)
        ok = (i >= 0) & (j >= 0) & (i < A.shape[0]) & (j < A.shape[1])
        z[ok] = np.maximum(z[ok], A[i[ok], j[ok]])
    else:
        r = np.hypot(lx, ly) * (1 + 0.06 * np.sin(3 * np.arctan2(ly, lx) + 1) + 0.04 * np.sin(7 * np.arctan2(ly, lx)))
        b = np.minimum(np.hypot(lx - 150, ly + 350) - 430, np.maximum(np.abs(lx - 100) - 140, ly + 500))
        z = np.maximum(z, np.where((r < 1330) & (b > 0), 20 + np.maximum(0, 265 - np.hypot(lx - 820, ly - 620) * 0.42), -30))
    c = np.zeros((h, w, 3), np.float32)
    c[:] = (16, 38, 46)
    sea = np.clip((z + 28) / 28, 0, 1)[..., None]
    c = c * (1 - sea) + np.array((30, 74, 78)) * sea
    land = z > 0.5
    t = np.clip(z / 420, 0, 1)[..., None]
    col = np.array((150, 142, 84)) * (1 - t) + np.array((206, 176, 120)) * t
    c[land] = col[land]
    for step, k in ((50, 0.80), (200, 0.62)):      # contour lines
        q = np.floor(z / step)
        edge = (q != np.roll(q, 1, 0)) | (q != np.roll(q, 1, 1))
        c[edge & land] *= k
    coast = land != np.roll(land, 1, 0)
    coast |= land != np.roll(land, 1, 1)
    c[coast] = (236, 220, 160)
    im = Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(im)
    X = lambda n, e: ((e - e0) / (e1 - e0) * w, (n1 - n) / (n1 - n0) * h)      # noqa: E731
    for g in range(-4000, 13000, 1000):
        x = X(0, g)[0]
        d.line((x, 0, x, h), fill=(70, 112, 112, 255), width=1)
        d.text((x + 3, 2), f"{(g + 5000) // 1000:02d}", font=font(13, "c"), fill=(140, 180, 170))
    for g in range(-4000, 5000, 1000):
        y = X(g, 0)[1]
        d.line((0, y, w, y), fill=(70, 112, 112, 255), width=1)
        d.text((3, y + 2), "ABCDEFGHIJ"[(4000 - g) // 1000], font=font(13, "c"), fill=(140, 180, 170))
    fx, fy = X(cn, ce)
    k = h / (n1 - n0)
    for r, cc in ((3000, (120, 190, 180)), (2200, (90, 150, 146))):      # how far one hears the lunch bell
        d.ellipse((fx - r * k, fy - r * k, fx + r * k, fy + r * k), outline=cc, width=2)
    for s in lay["launchers"]:
        x, y = X(cn + s["pos"][0], ce + s["pos"][1])
        d.polygon([(x, y - 6), (x + 5, y + 4), (x - 5, y + 4)], fill=(230, 180, 60))
    d.text((fx - 62, fy + 1400 * k + 6), "ISLA TORMENTA", font=font(16, "a"), fill=CREAM)
    x, y = X(-4650, -900)
    d.text((x - 90, y), "ISLA VELOCIDAD", font=font(20, "a"), fill=CREAM)
    hand = (248, 236, 90)
    pts = [X(*p) for p in ((-650, -2700), (400, 1500), (900, 5200), (1300, 8600), (1450, 9900))]      # somebody has drawn on it
    d.line(pts, fill=hand, width=3)
    d.line([(pts[-1][0] - 16, pts[-1][1] - 10), pts[-1], (pts[-1][0] - 17, pts[-1][1] + 7)], fill=hand, width=3)
    d.text((pts[2][0] - 60, pts[2][1] + 14), "von hier kommt\nBESUCH!", font=font(17, "h"), fill=hand)
    x, y = X(-2230, -1200)
    d.ellipse((x - 12, y - 12, x + 12, y + 12), outline=hand, width=2)
    d.text((x + 14, y - 8), "bestes Eis", font=font(15, "h"), fill=hand)
    x, y = X(3900, 5200)
    d.text((x, y), "hier: Wale (freundlich)", font=font(15, "h"), fill=(170, 220, 236))
    return im


def screen(kind, w, h):
    im = board(w, h, (4, 14, 9))
    d = ImageDraw.Draw(im)
    g, g2 = (74, 236, 120), (22, 88, 46)
    r = random.Random(kind)
    if kind.startswith("radar"):
        cx, cy, R = w / 2, h / 2, min(w, h) * 0.46
        sw = math.radians(r.uniform(0, 360))
        px = np.asarray(im).astype(np.float32).copy()
        Y, X = np.mgrid[0:h, 0:w]
        a = (sw - np.arctan2(Y - cy, X - cx)) % (2 * math.pi)
        m = (np.hypot(X - cx, Y - cy) < R) * np.exp(-a * 1.6)
        px[..., 1] += 150 * m
        px[..., 0] += 20 * m
        px[..., 2] += 60 * m
        im = Image.fromarray(np.clip(px, 0, 255).astype(np.uint8), "RGBA")
        d = ImageDraw.Draw(im)
        for q in (1, .66, .33):
            d.ellipse((cx - R * q, cy - R * q, cx + R * q, cy + R * q), outline=g2, width=2)
        d.line((cx - R, cy, cx + R, cy), fill=g2)
        d.line((cx, cy - R, cx, cy + R), fill=g2)
        for _ in range(7):
            q, b = r.uniform(.2, .9) * R, r.uniform(0, 6.28)
            x, y = cx + q * math.cos(b), cy + q * math.sin(b)
            d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=g)
        if kind == "radar2":
            d.text((cx + 12, cy - R * .62), "MÖWE", font=font(13, "c"), fill=g)
            d.text((cx - R * .7, cy + R * .3), "MÖWE", font=font(13, "c"), fill=g)
            d.text((cx + R * .1, cy + R * .55), "MÖWE?", font=font(13, "c"), fill=(250, 210, 70))
    elif kind == "cards":
        im = board(w, h, (10, 92, 44))
        d = ImageDraw.Draw(im)
        for c in range(7):
            for q in range(c % 4 + 2):
                x, y = 8 + c * (w - 14) / 7, 46 + q * 12
                d.rectangle((x, y, x + w / 9, y + 40), fill=(240, 240, 232), outline=(40, 40, 40))
                d.text((x + 3, y + 1), r.choice("A23456789BDK") + r.choice("♠♥♦♣"), font=font(11, "a"), fill=r.choice(((190, 20, 20), (20, 20, 20))))
        for c in range(4):
            d.rectangle((8 + (c + 3) * (w - 14) / 7, 4, 8 + (c + 3) * (w - 14) / 7 + w / 9, 40), outline=(160, 220, 170))
        d.text((6, 8), "PATIENCE  4:17:52", font=font(11, "c"), fill=CREAM)
    elif kind == "text":
        lines = ["> STATUS", "  WERFER 1 .... GEPUTZT", "  WERFER 2 .... WÄSCHELEINE", "  WERFER 3 .... NISTENDE MÖWE", "  WERFER 4 .... GEPUTZT", "  WERFER 5 .... SCHLÜSSEL WEG", "  WERFER 6 .... GEPUTZT", "  KAFFEE ...... KRITISCH", "> _"]
        for i, t in enumerate(lines):
            d.text((8, 8 + i * (h - 14) / 9), t, font=font(h / 12.5, "c"), fill=(250, 190, 60) if "KRIT" in t or "WEG" in t or "MÖWE" in t else g)
    elif kind == "scope":
        for x in range(0, w, w // 8):
            d.line((x, 0, x, h), fill=g2)
        for y in range(0, h, h // 6):
            d.line((0, y, w, y), fill=g2)
        d.line([(x, h / 2 + h * .3 * math.sin(x / w * 19) * math.exp(-((x / w - .5) * 2.6) ** 2)) for x in range(w)], fill=g, width=3)
    elif kind == "seat":
        d.text((8, 6), "PROJEKT S  //  SPINDELN", font=font(15, "c"), fill=g)
        for i, (t, q) in enumerate((("VORNE LINKS", .72), ("VORNE RECHTS", .55), ("HINTEN", .9), ("BANDSCHEIBEN", .12))):
            y = 34 + i * (h - 44) / 4
            d.text((8, y), t, font=font(13, "c"), fill=g)
            d.rectangle((8, y + 16, w - 10, y + 26), outline=g2)
            d.rectangle((8, y + 16, 8 + (w - 18) * q, y + 26), fill=(230, 60, 40) if q < .2 else g)
    px = np.asarray(im).copy()
    px[::3, :, :3] = (px[::3, :, :3] * 0.72).astype(np.uint8)
    return Image.fromarray(px, "RGBA")


def paper(w, h, title, lines, r, col=(238, 232, 214), ink=(30, 34, 60), f="h", strike=()):
    im = board(w, h, col)
    d = ImageDraw.Draw(im)
    middle(d, title, (w * .06, h * .03, w * .94, h * .15 + 12), (150, 26, 20) if f == "h" else ink, "a" if f != "h" else "h")
    y, dy = h * .17 + 12, (h * .80 - 12) / max(len(lines), 1)
    s = dy * 0.62
    while max(d.textlength(t, font=font(s, f)) for t in lines) > w * .88:
        s *= .96
    for i, t in enumerate(lines):
        x = w * .06 + r.uniform(0, 4)
        d.text((x, y + i * dy), t, font=font(s, f), fill=ink)
        if i in strike:
            L = d.textlength(t, font=font(s, f))
            d.line((x, y + i * dy + s * .75, x + L, y + i * dy + s * .68), fill=(170, 20, 20), width=2)
    return im


def notice(w, h):
    r = random.Random(3)
    im = board(w, h, (150, 108, 66))
    px = np.asarray(im).astype(np.float32).copy()
    px[..., :3] += np.random.default_rng(1).normal(0, 13, (h, w, 1))
    im = Image.fromarray(np.clip(px, 0, 255).astype(np.uint8), "RGBA")
    def pin(p, x, y, a):
        q = p.rotate(a, expand=True, resample=Image.BICUBIC)
        sh = Image.new("RGBA", q.size, (0, 0, 0, 0))
        sh.putalpha(q.getchannel("A").point(lambda v: v // 3))
        im.alpha_composite(sh, (int(x + 4), int(y + 5)))
        im.alpha_composite(q, (int(x), int(y)))
        d = ImageDraw.Draw(im)
        c = r.choice(((200, 40, 30), (40, 90, 190), (230, 190, 40)))
        d.ellipse((x + q.width / 2 - 5, y + 6, x + q.width / 2 + 5, y + 16), fill=c)
    pin(paper(300, 372, "AUSREDEN", ["warum sie noch nie gestartet ist", "1. Die Sonne hat geblendet.", "2. Eine Möwe saß drauf.", "3. Der Knopf hat geklemmt.", "4. Es war gerade Mittag.", "5. Wir hatten Besuch.", "6. Schlüssel weg (siehe rechts).", "7. Sie hatte Heimweh.", "8. Donnerstag ist Badetag.", "9. Wind.", "10. Welche Rakete?"], r, strike=(2, 5)), 14, 14, 2)
    pin(paper(170, 190, "SUCHE", ["Schlüssel für", "Werfer 5.", "Finder bekommt", "eine Dose Bohnen."], r, (250, 238, 150)), 326, 16, -4)
    pin(paper(166, 196, "FUNDBÜRO", ["1 Stiefel (links)", "1 Schlauchboot", "1 Gebiss", "2 Fallschirme,", "   ungeöffnet"], r, (214, 232, 238)), 330, 214, 3)
    pin(paper(210, 88, "YOGA", ["Di 6 Uhr, Raketenschacht"], r, (240, 206, 220)), 60, 404, -2)
    pin(paper(180, 82, "TAUSCHE", ["Nachtwache gegen Pudding"], r), 312, 416, 4)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    r = random.Random(7)
    P = {}
    P["map"] = wallmap(1240, 700)
    P["emblem"] = bird(384)
    P["notice"] = notice(512, 512)
    # signs: (width, height, text, ink, board or None = stencilled on the wall)
    signs = {
        "garrison": (640, 128, "GARNISON ISLA TORMENTA", BLACK, OCHRE), "canteen": (384, 80, "KANTINE", CREAM, OLIVE), "control": (512, 80, "LAGEZENTRUM", CREAM, (40, 44, 48)),
        "dorm": (384, 80, "SCHLAFSAAL", CREAM, (40, 44, 48)), "store": (384, 80, "VORRÄTE", CREAM, (40, 44, 48)), "office": (512, 80, "KOMMANDANT · BITTE KLOPFEN", CREAM, (40, 44, 48)),
        "cellar": (512, 128, "HEIZUNGSKELLER\nGANZ LANGWEILIG · KEIN ZUTRITT", RED, CREAM), "silo": (384, 80, "ZUM SILO  >", BLACK, OCHRE), "exit": (384, 80, "AUSGANG", (235, 250, 235), (20, 110, 56)),
        "halt": (512, 192, "HALT!\nBITTE ERST WINKEN", RED, CREAM), "danger": (512, 160, "VORSICHT, MÖWEN!\nPAUSENBROT FESTHALTEN", RED, CREAM), "fuel": (384, 96, "TREIBSTOFF", CREAM, RED),
        "smoke": (384, 80, "RAUCHEN VERBOTEN", RED, CREAM), "workshop": (512, 96, "WERKSTATT", BLACK, OCHRE), "guard": (256, 80, "WACHE", BLACK, OCHRE), "pen": (512, 96, "U-BOOT-BUNKER", CREAM, (40, 44, 48)),
        "swim": (384, 128, "BADEN VERBOTEN\n(außer donnerstags)", (30, 60, 120), CREAM), "rockets": (512, 96, "RAKETENSCHACHT", BLACK, OCHRE), "score": (512, 256, "GARNISON    0\nFISCHER    14", (250, 236, 170), (26, 40, 30)),
        "days": (384, 192, "TAGE OHNE\nBOHNEN:  0", (30, 90, 50), CREAM), "beans": (256, 128, "BOHNEN", (250, 236, 200), (166, 40, 26)), "up": (256, 128, "DIESE SEITE\nOBEN  ↑", BLACK, None),
        "spare": (256, 96, "ERSATZSPINDEL", BLACK, None), "one": (128, 160, "1", BLACK, None), "two": (128, 160, "2", BLACK, None), "three": (128, 160, "3", BLACK, None), "four": (128, 160, "4", BLACK, None),
        "secret": (512, 128, "PROJEKT  SPEEDSEAT\nSTRENG GEHEIM", BLACK, OCHRE), "dance": (512, 128, "RADARKUPPEL\nHEUTE: SCHWOF · EINTRITT FREI", (250, 220, 120), (70, 20, 70)), "pump": (256, 80, "NUR FÜR LUFTWAFFE", BLACK, None),
        "depth": (128, 256, "9\n8\n7\n6", CREAM, None), "mess": (256, 80, "KÜCHE", CREAM, OLIVE), "wash": (256, 80, "WASCHRAUM", CREAM, (40, 44, 48)), "hq": (512, 96, "STABSGEBÄUDE", BLACK, OCHRE), "tower": (384, 96, "TORMENTA", BLACK, None),
        "far1": (320, 80, "NOCH 380 M", BLACK, None), "far2": (320, 80, "FAST DA", BLACK, None), "far3": (320, 80, "GELOGEN", BLACK, None), "far4": (320, 80, "JETZT WIRKLICH", BLACK, None),
        "stairs": (512, 96, "TREPPE · LIFT KOMMT BALD", CREAM, (40, 44, 48)), "cont1": (320, 80, "TMTA 417 203 8", CREAM, None), "cont2": (320, 80, "TMTA 220 914 1", CREAM, None), "cont3": (320, 80, "NUR BOHNEN 77", BLACK, None), "cont4": (320, 80, "TMTA 550 001 6", CREAM, None), "nest": (384, 160, "START VERSCHOBEN\nES WIRD GEBRÜTET", RED, CREAM)}
    for n, (w, h, t, ink, bg) in signs.items():
        w, h = (w * 4 // 5, h * 4 // 5) if w > 130 else (w, h)
        im = board(w, h, bg or ink, 255 if bg else 0)
        d = ImageDraw.Draw(im)
        if bg:
            d.rectangle((3, 3, w - 4, h - 4), outline=ink, width=3)
            middle(d, t, (w * .05, h * .14, w * .95, h * .86), ink, "a" if n not in ("score",) else "c")
        else:
            m = Image.new("L", (w, h), 0)
            middle(ImageDraw.Draw(m), t, (w * .04, h * .06, w * .96, h * .94), 255, "i")
            im.putalpha(m)
        P[n] = im
    P["menu"] = paper(256, 320, "SPEISEPLAN", ["Mo   Bohnen", "Di    Bohnen (scharf)", "Mi   Bohnensuppe", "Do   Bohnen, kalt", "Fr    Fisch an Bohnen", "Sa   Überraschung", "      (Bohnen)", "So   geschlossen"], r, (30, 44, 38), (232, 232, 220), "k")
    poster = board(256, 352, (196, 172, 120))
    d = ImageDraw.Draw(poster)
    poster.alpha_composite(bird(210, False, False), (23, 64))
    middle(d, "SCHNABEL HALTEN!", (14, 14, 242, 62), RED, "b")
    middle(d, "DIE MÖWEN\nHÖREN MIT", (14, 276, 242, 340), BLACK, "b")
    P["poster"] = poster
    poster = board(256, 352, (40, 78, 92))
    d = ImageDraw.Draw(poster)
    middle(d, "URLAUB?", (14, 14, 242, 70), (250, 214, 110), "b")
    d.ellipse((60, 90, 196, 226), fill=(250, 190, 70))
    d.rectangle((0, 190, 256, 270), fill=(28, 120, 130))
    d.polygon([(150, 190), (160, 110), (166, 190)], fill=(60, 40, 24))
    for a in range(0, 360, 45):
        d.line((162, 112, 162 + 46 * math.cos(math.radians(a)), 112 + 24 * math.sin(math.radians(a)) + 8), fill=(24, 70, 34), width=9)
    middle(d, "DU BIST SCHON\nAUF EINER INSEL.", (14, 280, 242, 340), CREAM, "b")
    P["poster2"] = poster
    # drawing of the wonder weapon
    bp = board(512, 384, (22, 52, 110))
    d = ImageDraw.Draw(bp)
    L = (200, 220, 246)
    for i in range(0, 512, 24):
        d.line((i, 0, i, 384), fill=(34, 68, 130))
        d.line((0, i, 512, i), fill=(34, 68, 130))
    d.line([(150, 120), (170, 60), (196, 66), (206, 190), (300, 206), (300, 232), (180, 236), (150, 120)], fill=L, width=3)
    for x in (178, 238, 292):
        d.rectangle((x - 5, 236, x + 5, 330), outline=L, width=2)
        for y in range(240, 330, 8):
            d.line((x - 5, y + 5, x + 5, y), fill=L)
    d.rectangle((140, 330, 330, 346), outline=L, width=3)
    d.ellipse((318, 146, 356, 184), outline=L, width=3)
    d.line((356, 90, 356, 330), fill=L)
    d.text((364, 200), "9,40 m", font=font(18, "c"), fill=L)
    d.line((30, 330, 30, 296), fill=L)
    d.ellipse((24, 284, 36, 296), outline=L)
    d.text((12, 350), "Mensch", font=font(13, "c"), fill=L)
    d.text((14, 10), "WUNDERWAFFE  Blatt 1/1", font=font(20, "c"), fill=L)
    d.text((364, 262), "Lenkrad:\nSpielwaren-\nabteilung", font=font(14, "h"), fill=(250, 220, 120))
    d.text((364, 340), "gez. Oma", font=font(16, "h"), fill=(250, 220, 120))
    P["blueprint"] = bp
    for n in ("radar1", "radar2", "text", "cards", "scope", "seat"):
        P["s_" + n] = screen(n, 256, 192)
    st = board(256, 64, OCHRE)
    d = ImageDraw.Draw(st)
    for x in range(-64, 320, 64):
        d.polygon([(x, 64), (x + 32, 64), (x + 96, 0), (x + 64, 0)], fill=BLACK)
    P["hazard"] = st
    p = board(256, 160, (52, 54, 56))      # buttons and lamps of a console
    d = ImageDraw.Draw(p)
    q = random.Random(4)
    for y in range(10, 150, 18):
        for x in range(10, 246, 16):
            c = q.choice(((180, 40, 30), (220, 190, 60), (60, 170, 80), (200, 200, 190), (28, 28, 30), (28, 28, 30), (90, 92, 94)))
            if q.random() < .8:
                (d.rectangle if q.random() < .6 else d.ellipse)((x, y, x + 9, y + 9), fill=c)
    P["buttons"] = p
    vinyl = bird(128)
    P["patch"] = vinyl
    b = board(256, 256, (214, 206, 180))      # chess players' score sheet
    d = ImageDraw.Draw(b)
    for y in range(8):
        for x in range(8):
            d.rectangle((x * 32, y * 32, x * 32 + 31, y * 32 + 31), fill=(96, 62, 36) if (x + y) % 2 else (222, 198, 150))
    P["chess"] = b

    # each picture goes where the skyline is lowest
    at, sheet, sky = {}, Image.new("RGBA", (S, S), (128, 120, 100, 0)), np.zeros(S // 8 + 1, int)
    for n in sorted(P, key=lambda n: (-P[n].height, -P[n].width)):
        im = P[n]
        w, h = -(-(im.width + 8) // 8), im.height + 8
        y, x = min((sky[i:i + w].max(), i) for i in range(S // 8 - w + 1))
        if y + h > S:
            raise SystemExit(f"sheet is full at {n}")
        sky[x:x + w] = y + h
        x = x * 8
        sheet.paste(Image.fromarray(np.pad(np.asarray(im), ((4, 4), (4, 4), (0, 0)), "edge"), "RGBA"), (x, y))      # rim repeated, so that the small mips stay clean
        x, y = x + 4, y + 4
        at[n] = [(x + .5) / S, 1 - (y + im.height - .5) / S, (x + im.width - .5) / S, 1 - (y + .5) / S, im.width / im.height]
    a = np.asarray(sheet).copy()
    # used surfaces: scratches and dust on everything that is not a screen
    rng = np.random.default_rng(5)
    noise = np.zeros((S, S), np.float32)
    for c, w in ((32, .5), (128, .3), (512, .2)):
        noise += np.asarray(Image.fromarray((rng.random((c, c)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC), np.float32) / 255 * w
    keep = np.ones((S, S), bool)
    for n, (u0, v0, u1, v1, _) in at.items():
        if n.startswith("s_"):
            keep[int((1 - v1) * S):int((1 - v0) * S) + 1, int(u0 * S):int(u1 * S) + 1] = False
    k = np.where(keep, 0.78 + 0.30 * noise, 1.0)[..., None]
    a[..., :3] = np.clip(a[..., :3] * k, 0, 255).astype(np.uint8)
    Image.fromarray(a, "RGBA").save(os.path.join(OUT, "T_FortPrints.png"))
    json.dump(at, open(os.path.join(OUT, "prints.json"), "w"), indent=1)
    print("prints", len(at), "filled to", sky.max() / S)
    bird(512).save(os.path.join(OUT, "T_FortEmblem.png"))

    im = Image.new("L", (512, 256), 0)
    f = ImageFont.truetype("arialbd.ttf", 250)
    d = ImageDraw.Draw(im)
    for i, s in enumerate(("09", "27")):
        bb = d.textbbox((0, 0), s, font=f)
        g = Image.new("L", (bb[2] - bb[0], bb[3] - bb[1]), 0)
        ImageDraw.Draw(g).text((-bb[0], -bb[1]), s, font=f, fill=255)
        im.paste(g.resize((190, 240), Image.LANCZOS), (i * 256 + 33, 8))
    im.save(os.path.join(OUT, "T_FortNumbers.png"))


main()
