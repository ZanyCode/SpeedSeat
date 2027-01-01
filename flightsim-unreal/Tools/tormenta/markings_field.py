"""Own markings of the training ground and the defences (textures.py puts them into T_Decals)."""
ROWS = [
    (160, [("f_general", 160, "@general", None, None), ("f_kokos", 160, "@kokos", None, None), ("f_roman", 128, "@roman", None, None), ("f_zahn", 160, "@zahn", None, None), ("f_tempo5", 128, "@tempo5", None, None),
           ("f_bahn", 320, "@HINDERNISBAHN|GEJAMMERT WIRD|ERST AB NR. 4", None, None), ("f_schiess", 320, "@SCHIESSBAHN|DER FLAMINGO HAT|ANGEFANGEN", None, None),
           ("f_sperr", 320, "@SPERRGEBIET|AUSSER FREITAGS|(KARAOKE)", None, None), ("f_schlamm", 320, "@SCHLAMMBAD|KURTAXE ENTFÄLLT", None, None)]),
    (96, [("f_abwehr", 512, "KOKOSABWEHR", "k", "y"), ("f_sirene", 512, "SIRENE: NUR BEI KUCHEN", "w", "r"), ("f_schritt", 512, "SCHRITTTEMPO · SCHILDKRÖTEN", "k", "y"), ("f_seife", 512, "SEIFENLAUGE", "k", "w")]),
]
K, W, R = (26, 25, 22, 255), (226, 224, 212, 255), (168, 30, 24, 255)


def draw(d, name, x, y, w, h, font):
    P = lambda *p: [(x + a * w, y + b * h) for a, b in p]      # noqa: E731
    oval = lambda a, b, r, q, **k: d.ellipse((x + (a - r) * w, y + (b - q) * h, x + (a + r) * w, y + (b + q) * h), **k)      # noqa: E731
    if "|" in name:                                            # board with a headline and smaller lines
        rows = name.split("|")
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=W)
        d.rectangle((x, y, x + w - 1, y + h * .36), fill=R)
        d.rectangle((x + 4, y + 4, x + w - 5, y + h - 5), outline=K, width=5)
        for i, s in enumerate(rows):
            size = int(h * (.26 if i == 0 else .22))
            while d.textlength(s, font=font(size)) > w * .88:
                size -= 1
            d.text((x + w / 2, y + h * (.19 if i == 0 else .54 + .24 * (i - 1) if len(rows) > 2 else .67)), s, font=font(size), fill=W if i == 0 else K, anchor="mm")
    elif name == "general":                                    # grim look, moustache, monocle
        for s in (-1, 1):
            d.polygon(P((.5 + s * .08, .30), (.5 + s * .36, .20), (.5 + s * .38, .28), (.5 + s * .10, .38)), fill=K)
            oval(.5 + s * .20, .42, .075, .055, fill=W, outline=K, width=4)
            oval(.5 + s * .19, .42, .03, .035, fill=K)
            d.polygon(P((.5, .66), (.5 + s * .18, .62), (.5 + s * .46, .74), (.5 + s * .30, .80), (.5, .76)), fill=K)
        oval(.70, .42, .14, .14, outline=(206, 138, 30, 255), width=8)
        d.line(P((.83, .46), (.90, .80)), fill=(206, 138, 30, 255), width=5)
        d.polygon(P((.45, .44), (.55, .44), (.60, .62), (.40, .62)), fill=(178, 96, 60, 255))
        d.line(P((.38, .88), (.62, .86)), fill=K, width=8)
    elif name == "kokos":                                      # the three eyes of a coconut as a worried face
        for s in (-1, 1):
            oval(.5 + s * .18, .40, .12, .14, fill=W, outline=K, width=5)
            oval(.5 + s * .15, .44, .05, .06, fill=K)
            d.line(P((.5 + s * .08, .18), (.5 + s * .32, .26)), fill=K, width=9)
        d.chord((x + .30 * w, y + .62 * h, x + .70 * w, y + .98 * h), 180, 360, fill=K)
        d.rectangle((x + .40 * w, y + .68 * h, x + .60 * w, y + .75 * h), fill=W)
    elif name == "roman":                                      # cover of a novel: heart, palm, sunset
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(190, 52, 74, 255))
        oval(.5, .60, .34, .27, fill=(238, 170, 60, 255))
        d.rectangle((x, y + .68 * h, x + w - 1, y + .84 * h), fill=(44, 84, 120, 255))
        d.line(P((.60, .74), (.56, .55), (.62, .42)), fill=K, width=8)
        for a, b in ((.42, .44), (.48, .34), (.74, .34), (.82, .46)):
            d.line(P((.62, .42), (a, b)), fill=K, width=7)
        d.text((x + w / 2, y + .11 * h), "LIEBE", font=font(int(h * .15)), fill=W, anchor="mm")
        d.text((x + w / 2, y + .26 * h), "IM MANÖVER", font=font(int(h * .105)), fill=W, anchor="mm")
        d.text((x + w / 2, y + .92 * h), "BAND 14", font=font(int(h * .10)), fill=W, anchor="mm")
    elif name == "zahn":                                       # smile
        d.arc((x + .08 * w, y - .30 * h, x + .92 * w, y + .72 * h), 15, 165, fill=K, width=24)
        for s in (-1, 1):
            oval(.5 + s * .18, .22, .085, .13, fill=K)
    elif name == "tempo5":                                      # speed limit: 5, with a tortoise below
        d.text((x + .5 * w, y + .36 * h), "5", font=font(int(h * .62)), fill=K, anchor="mm")
        d.chord((x + .24 * w, y + .66 * h, x + .70 * w, y + 1.06 * h), 180, 360, fill=K)
        oval(.77, .80, .07, .055, fill=K)
        for a in (.34, .58):
            d.rectangle((x + a * w, y + .84 * h, x + (a + .07) * w, y + .92 * h), fill=K)
