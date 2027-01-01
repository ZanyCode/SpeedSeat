"""Own markings of the lorries and trailers (textures.py puts them into T_Decals)."""
ROWS = [
    (64, [("w_gulasch", 512, "GULASCHKANONE", "w", None), ("w_werkstatt", 512, "ROLLENDE WERKSTATT", "w", None), ("w_6000", 512, "DIESEL 6000 L", "w", None), ("w_kran", 512, "NICHT UNTER DEM KRAN", "y", None)]),
    (64, [("w_rum", 512, "KEIN RUM. NUR DIESEL.", "k", None), ("w_durst", 512, "NUR BEI DURST ÖFFNEN", "w", None), ("w_licht", 512, "NICHT REINSCHAUEN!", "y", None), ("w_plopp", 512, "PLOPP II", "w", None)]),
    (128, [("w_menu", 256, "@menu", None, None), ("w_l13", 384, "L 13", "w", None), ("w_draught", 64, "@draught", None, None), ("w_ramp", 640, "ERST AN LAND ÖFFNEN", "y", None),
           ("w_name", 512, "SEEKUH", "w", None)]),
]


def draw(d, name, x, y, w, h, font):
    """chalk board of the kitchen; draught marks on the bow"""
    if name == "menu":
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(38, 44, 40, 255))
        for i, s in enumerate(("HEUTE: GULASCH", "MORGEN: GULASCH", "SONNTAG: BEIDES")):
            d.text((x + w * .06, y + h * (.10 + .28 * i)), s, font=font(int(h * .20)), fill=(222, 222, 208, 255))
    else:
        f = font(int(h * .20))
        for i, s in enumerate(("12", "10", "8", "6")):
            d.text((x + w * .30, y + h * (.02 + .25 * i)), s, font=f, fill=(226, 224, 212, 255))
            d.rectangle((x + w * .05, y + h * (.21 + .25 * i), x + w * .95, y + h * (.23 + .25 * i)), fill=(226, 224, 212, 255))
