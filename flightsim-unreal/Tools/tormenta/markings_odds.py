"""Own markings of the everyday things (textures.py puts them into T_Decals): papers of the notice board and small signs."""
import math

INK, CREAM = (30, 28, 25, 255), (226, 220, 198, 255)
PAPERS = ("gesucht", "dienst", "tanz", "speise", "entlaufen", "befehl", "urlaub", "socke")
ROWS = [
    (128, [(f"p_{n}", 96, f"@{n}", None, None) for n in PAPERS] + [("o_punkte", 192, "@punkte", None, None), ("o_schwimm", 384, "SCHWIMMEN NUR AUF BEFEHL", "w", "b"), ("o_draht", 128, "@draht", None, None), ("o_brett", 384, "SCHWARZES BRETT", "w", "o"), ("dn800", 192, "DN 800", "k", None)]),
    (64, [("o_beton", 512, "FRISCHER BETON · NICHT HÜPFEN", "k", "y"), ("o_sand", 512, "LÖSCHSAND · KEIN KATZENKLO", "w", "r"), ("o_grill", 512, "GRILLMEISTER VOM DIENST", "k", "y"), ("o_zwerge", 512, "1. ZWERGENKOMPANIE", "w", "o")]),
    (64, [("o_belegt", 256, "BELEGT", "r", "w"), ("o_frei", 256, "FREI", "w", "o"), ("o_general", 256, "GENERAL", "k", "y"), ("o_zement", 256, "ZEMENT 25 kg", "b", None), ("o_beet", 384, "BLUMEN SIND ZU GRÜSSEN", "w", "o"), ("o_trink", 384, "TRINKWASSER (MEISTENS)", "w", "b"), ("o_nicht", 256, "NICHT BETRETEN", "k", "y")]),
]


def draw(d, name, x, y, w, h, font):
    P = lambda *q: [(x + a * w, y + b * h) for a, b in q]      # noqa: E731

    def text(s, v, size, ink=INK, at=.5):
        """one line centred at the height v, made smaller until it fits"""
        size = int(size * h)
        while size > 6 and d.textlength(s, font=font(size)) > w * .88:
            size -= 1
        d.text((x + w * at, y + h * v), s, font=font(size), fill=ink, anchor="mm")

    def lines(v0, v1, n, ink=(90, 86, 78, 255)):
        for i in range(n):
            v = v0 + (v1 - v0) * i / max(1, n - 1)
            d.line(P((.1, v), (.9 - .13 * (i * 7 % 3), v)), fill=ink, width=3)
    if name == "draht":                                          # chicken wire, 4 x 4 meshes, fits to itself on all sides
        n, a, wire = 4, .30, (118, 117, 110, 255)
        for j in range(n):
            for i in range(-1, n + 1):
                u = i + (.25 if j % 2 else .75)
                for (p, q), (r, s) in (((u, j + a), (u, j + 1)), ((u, j + a), (u - .5, j)), ((u, j + a), (u + .5, j))):
                    if max(p, r) < 0 or min(p, r) > n:
                        continue
                    e = [(min(max(c, 0), n), q + (s - q) * ((min(max(c, 0), n) - p) / (r - p) if r != p else e_)) for c, e_ in ((p, 0), (r, 1))]
                    d.line(P(*[(c / n, v / n) for c, v in e]), fill=wire, width=2 if p == r else 1)
        return
    paper = {"tanz": (222, 140, 40, 255), "socke": (232, 204, 92, 255), "urlaub": (120, 176, 190, 255), "punkte": (34, 44, 38, 255)}.get(name, CREAM)
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=paper)
    if name == "gesucht":
        text("GESUCHT", .12, .15, (160, 30, 24, 255))
        d.ellipse(P((.24, .38), (.72, .62)), fill=(250, 250, 246, 255), outline=INK, width=3)       # the gull
        d.ellipse(P((.60, .24), (.84, .42)), fill=(250, 250, 246, 255), outline=INK, width=3)
        d.polygon(P((.83, .30), (.97, .35), (.83, .37)), fill=(222, 130, 30, 255))
        d.polygon(P((.20, .44), (.60, .42), (.34, .58)), fill=(110, 112, 112, 255))
        d.rectangle(P((.68, .29), (.82, .335)), fill=INK)
        d.line(P((.44, .62), (.44, .70), (.52, .70)), fill=(222, 130, 30, 255), width=4)
        text("wegen Brötchen", .78, .09)
        text("Belohnung: 1 Keks", .90, .08)
    elif name == "dienst":
        text("DIENSTPLAN", .09, .11)
        for i in range(8):
            d.line(P((.08, .18 + .1 * i), (.92, .18 + .1 * i)), fill=INK, width=2)
        for i in range(5):
            d.line(P((.08 + .21 * i, .18), (.08 + .21 * i, .88)), fill=INK, width=2)
        for i, j in ((0, 1), (1, 3), (2, 2), (3, 5), (1, 6), (2, 4), (0, 4)):
            d.line(P((.11 + .21 * i, .21 + .1 * j), (.26 + .21 * i, .25 + .1 * j)), fill=(170, 34, 26, 255), width=6)
    elif name == "tanz":
        text("TANZ", .14, .22)
        for a in (.34, .62):
            d.ellipse(P((a - .12, .58), (a + .05, .68)), fill=INK)
            d.line(P((a + .03, .62), (a + .03, .32)), fill=INK, width=7)
        d.line(P((.37, .33), (.65, .33)), fill=INK, width=12)
        text("Di + Do, Halle 2", .78, .10)
        text("Helm ablegen!", .90, .09)
    elif name == "speise":
        text("SPEISEPLAN", .09, .11)
        for i, s in enumerate(("Mo  Bohnen", "Di  Bohnen", "Mi  Bohnen", "Do  Überraschung", "Fr  (Bohnen)")):
            text(s, .26 + .145 * i, .095)
    elif name == "entlaufen":
        text("VERMISST", .11, .14, (160, 30, 24, 255))
        d.ellipse(P((.12, .36), (.88, .56)), fill=(70, 82, 88, 255))                                # a submarine
        d.rectangle(P((.42, .28), (.60, .40)), fill=(70, 82, 88, 255))
        d.line(P((.52, .28), (.52, .21), (.60, .21)), fill=(70, 82, 88, 255), width=6)
        text("1 U-Boot, grau", .68, .10)
        text("hört auf HILDE", .82, .09)
    elif name == "befehl":
        text("BEFEHL Nr. 1", .10, .11)
        lines(.22, .70, 7)
        d.ellipse(P((.52, .72), (.88, .96)), outline=(150, 36, 30, 255), width=6)
        d.line(P((.14, .86), (.24, .78), (.30, .90), (.40, .80), (.48, .86)), fill=(30, 50, 120, 255), width=4)
    elif name == "urlaub":
        d.rectangle(P((0, .66), (.999, .995)), fill=(224, 196, 128, 255))
        d.ellipse(P((.62, .10), (.86, .28)), fill=(240, 200, 70, 255))
        d.line(P((.36, .78), (.42, .36)), fill=(96, 66, 40, 255), width=9)
        for a in range(7):
            q = math.radians(200 + a * 23)
            d.line(P((.42, .36), (.42 + .30 * math.cos(q), .38 + .17 * math.sin(q) + .03 * abs(a - 3))), fill=(44, 92, 44, 255), width=9)
        text("URLAUB", .88, .15)
        d.line(P((.05, .62), (.95, .34)), fill=(176, 30, 24, 255), width=14)
    elif name == "socke":
        text("SUCHE", .13, .14)
        d.polygon(P((.40, .26), (.62, .26), (.62, .52), (.80, .62), (.74, .72), (.40, .62)), fill=(70, 78, 46, 255))
        text("linke Socke", .80, .10)
        text("Stube 4", .91, .09)
    elif name == "punkte":                                       # score, in chalk
        chalk = (222, 222, 210, 255)
        text("WIR", .18, .20, chalk, .27)
        text("DIE", .18, .20, chalk, .73)
        d.line(P((.5, .08), (.5, .92)), fill=chalk, width=4)
        text("3", .58, .46, chalk, .27)
        text("41", .58, .46, chalk, .73)
