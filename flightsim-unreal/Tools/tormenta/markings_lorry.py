"""Own markings of the lorries and trailers (textures.py puts them into T_Decals)."""
ROWS = [
    (64, [("w_gulasch", 512, "GULASCHKANONE", "w", None), ("w_werkstatt", 512, "ROLLENDE WERKSTATT", "w", None), ("w_6000", 512, "DIESEL 6000 L", "w", None), ("w_kran", 512, "NICHT UNTER DEM KRAN", "y", None)]),
    (64, [("w_reifen", 512, "@reifen", None, None), ("w_durst", 512, "NUR BEI DURST ÖFFNEN", "w", None), ("w_licht", 512, "NICHT REINSCHAUEN!", "k", "y"), ("w_plopp", 512, "»PLOPP II«", "w", None)]),
    (128, [("w_menu", 256, "@menu", None, None), ("w_l13", 384, "L 13", "w", None), ("w_draught", 64, "@draught", None, None), ("w_ramp", 640, "KLAPPE HALTEN!", "k", None),
           ("w_name", 448, "SEEKUH", "w", None), ("w_rum", 256, "@rum", None, None)]),
]


def draw(d, name, x, y, w, h, font):
    """chalk board of the kitchen; raised letters of the tyre; lettering of the barrel; draught marks on the bow"""
    if name == "menu":
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(38, 44, 40, 255))
        f = font(int(h * .178))
        for i, s in enumerate(("HEUTE: GULASCH", "MORGEN: GULASCH", "SONNTAG: BEIDES")):
            d.text((x + w / 2, y + h * (.24 + .265 * i)), s, font=f, anchor="mm", fill=(232, 232, 220, 255))
    elif name == "reifen":
        f = font(int(h * .74))
        for k, c in ((3, (12, 12, 11, 255)), (0, (92, 90, 82, 255))):
            d.text((x + w / 2 + k, y + h / 2 + k), "PLOPP 14.00-20", font=f, fill=c, anchor="mm")
    elif name == "rum":
        for i, t in enumerate(("KEIN RUM.", "NUR DIESEL.")):
            d.text((x + w / 2, y + h * (.26 + .48 * i)), t, font=font(int(h * (.365, .305)[i])), fill=(240, 232, 204, 255), stroke_width=3, stroke_fill=(240, 232, 204, 255), anchor="mm")
    else:
        f = font(int(h * .20))
        for i, s in enumerate(("12", "10", "8", "6")):
            d.text((x + w * .30, y + h * (.02 + .25 * i)), s, font=f, fill=(226, 224, 212, 255))
            d.rectangle((x + w * .05, y + h * (.21 + .25 * i), x + w * .95, y + h * (.23 + .25 * i)), fill=(226, 224, 212, 255))
