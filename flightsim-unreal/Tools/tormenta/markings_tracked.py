"""Own markings of the tracked vehicles (textures.py puts them into T_Decals)."""
ROWS = [
    (128, [("grin", 512, "@grin", None, None), ("plaque", 256, "@plaque", None, None), ("splat2", 128, "@splat2", None, None), ("splat3", 128, "@splat3", None, None), ("erna", 256, "ERNA", "w", None), ("t_platt", 256, "@platt", None, None), ("sunflower", 128, "@flower", None, None),
           ("splat", 128, "@splat", None, None), ("run_rust", 128, "@run_rust", None, None), ("run_oil", 128, "@run_oil", None, None)]),
    (64, [("t_loch", 512, "WO DU STEHST", "y", None), ("t_grabe", 256, "GRABE,", "y", None), ("t_banane", 512, "BANANEN: EILIG!", "k", None), ("t_vorfahrt", 512, "VORFAHRT? ICH!", "k", None)]),
    (64, [("t_wende", 512, "WENDET, WENN ER WILL", "y", "k"), ("t_rasen", 512, "RASEN NICHT ÜBERROLLEN", "k", "y"), ("t_leer", 512, "LEER (GLAUBEN WIR)", "k", None)]),
]


def draw(d, name, x, y, w, h, font):
    """pictures: the grin of the bulldozer, a flower, the brass plate of the monument"""
    import math
    import random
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
    elif name == "flower":                                 # sunflower in brush strokes: two rings of pointed petals, seeds
        cx, cy, r = x + w / 2, y + h / 2, w * .49
        for n, q0, q1, t, col in ((15, .46, 1.0, .10, (196, 128, 22, 255)), (15, .40, .86, .0, (240, 190, 48, 255))):
            for i in range(n):
                a = 2 * math.pi * (i + t * 5) / n
                p = [(cx + r * q * math.cos(a + e), cy + r * q * math.sin(a + e)) for q, e in ((q0, -.17), ((q0 + q1) / 2, -.17), (q1, .03), ((q0 + q1) / 2, .17), (q0, .17))]
                d.polygon(p, fill=col)
                d.line([(cx + r * q0 * math.cos(a), cy + r * q0 * math.sin(a)), (cx + r * q1 * .85 * math.cos(a), cy + r * q1 * .85 * math.sin(a))], fill=(168, 100, 16, 255), width=max(1, int(w * .010)))
        d.ellipse((cx - r * .46, cy - r * .46, cx + r * .46, cy + r * .46), fill=(58, 32, 16, 255))
        for i in range(70):
            a, q = i * 2.3999, r * .42 * (i / 70) ** .5
            d.ellipse((cx + q * math.cos(a) - w * .011, cy + q * math.sin(a) - w * .011, cx + q * math.cos(a) + w * .011, cy + q * math.sin(a) + w * .011), fill=(146, 92, 40, 255) if i % 3 else (24, 14, 8, 255))
    elif name == "platt":
        for t, cy in (("ALLES", .27), ("PLATT?", .74)):
            f = font(int(h * .52))
            b = d.textbbox((0, 0), t, font=f)
            d.text((x + (w - b[2] - b[0]) / 2, y + h * cy - (b[3] + b[1]) / 2), t, font=f, fill=white)
    elif name.startswith("splat"):                         # what gulls leave behind: a blot, drops, runs downwards; three shapes
        rnd, lime = random.Random(name), (232, 230, 218, 255)
        wide, high, drops, runs = {"splat": (.20, .16, 30, ((.47, .36, .80, .022), (.58, .40, .62, .016))), "splat2": (.11, .10, 12, ((.46, .22, .95, .030), (.56, .25, .74, .018), (.37, .24, .56, .012))),
                                   "splat3": (.33, .13, 54, ((.34, .40, .66, .016), (.66, .36, .58, .020)))}[name]
        cy = .26 if name == "splat2" else .36
        q = [(wide * (1 + .30 * math.sin(3 * a + len(name)) + .22 * math.sin(7 * a)), a) for a in [i * .157 for i in range(40)]]
        d.polygon([(x + w * (.5 + k * math.cos(a)), y + h * (cy + k * high / wide * math.sin(a))) for k, a in q], fill=lime)
        for i in range(drops):
            a, k = rnd.uniform(0, 6.28), rnd.uniform(.8, 2.1)
            px, py, r = .5 + wide * k * math.cos(a), cy + high * k * 1.2 * math.sin(a), rnd.uniform(.006, .022) / k ** .5
            if .04 < px < .96 and .04 < py < .96:
                d.ellipse((x + w * (px - r), y + h * (py - r), x + w * (px + r), y + h * (py + r)), fill=lime)
        for px, a, b, r in runs:
            d.polygon([(x + w * (px - r), y + h * a), (x + w * (px + r), y + h * a), (x + w * (px + r * .6), y + h * b), (x + w * (px - r * .6), y + h * b)], fill=lime)
            d.ellipse((x + w * (px - r), y + h * (b - r), x + w * (px + r), y + h * (b + r * 1.3)), fill=lime)
        d.ellipse((x + w * .45, y + h * (cy - .05), x + w * .54, y + h * (cy + .02)), fill=(104, 100, 78, 255))
    elif name in ("run_rust", "run_oil"):                  # streaks that fade downwards
        rnd, col = random.Random(name), (112, 54, 22) if name == "run_rust" else (20, 17, 13)
        for i in range(34):
            px, L, r = rnd.gauss(.5, .15), rnd.uniform(.25, .95), rnd.uniform(.006, .022)
            if .06 < px < .94:
                for k in range(24):
                    a = int((225 if name == "run_rust" else 205) * (1 - k / 24) ** 1.1)
                    d.rectangle((x + w * (px - r), y + h * (.02 + L * k / 24), x + w * (px + r), y + h * (.02 + L * (k + 1) / 24) - 1), fill=(*col, a))
    elif name == "plaque":
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(44, 32, 20, 255))
        d.rectangle((x + w * .012, y + h * .05, x + w * .988, y + h * .95), outline=(226, 178, 84, 255), width=max(2, int(h * .03)))
        for t, cy, size in (("PANZER »ERNA«", .20, .30), ("UNBESIEGT, WEIL", .50, .33), ("NIE BENUTZT", .80, .33)):
            f = font(int(h * size * .62))
            b = d.textbbox((0, 0), t, font=f)
            d.text((x + (w - b[2] - b[0]) / 2, y + h * cy - (b[3] + b[1]) / 2), t, font=f, fill=(250, 222, 150, 255))
        for cx in (.035, .965):
            for cy in (.14, .86):
                d.ellipse((x + w * cx - h * .035, y + h * cy - h * .035, x + w * cx + h * .035, y + h * cy + h * .035), fill=(226, 178, 84, 255))
