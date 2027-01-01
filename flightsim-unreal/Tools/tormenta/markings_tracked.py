"""Own markings of the tracked vehicles (textures.py puts them into T_Decals)."""
ROWS = [
    (128, [("grin", 512, "@grin", None, None), ("plaque", 256, "@plaque", None, None), ("splat2", 128, "@splat2", None, None), ("v_foam", 128, "@foam", None, None), ("erna", 256, "ERNA", "w", None), ("t_platt", 256, "@platt", None, None), ("sunflower", 128, "@flower", None, None),
           ("splat", 128, "@splat", None, None), ("run_rust", 128, "@run_rust", None, None), ("run_oil", 128, "@run_oil", None, None)]),
    (64, [("t_loch", 512, "WO DU STEHST", "y", None), ("t_grabe", 256, "GRABE,", "y", None), ("t_banane", 512, "BANANEN: EILIG!", "k", None), ("t_vorfahrt", 512, "VORFAHRT? ICH!", "k", None), ("v_chips", 256, "@chips", None, None)]),
    (64, [("t_wende", 512, "WENDET, WENN ER WILL", "y", "k"), ("t_rasen", 512, "RASEN NICHT ÜBERROLLEN", "k", "y"), ("t_leer", 512, "LEER (GLAUBEN WIR)", "k", None), ("v_dust", 512, "@dust", None, None)]),
]


def draw(d, name, x, y, w, h, font):
    """pictures: the grin of the bulldozer, a flower, the brass plate of the monument; for all vehicles: bath foam, chipped paint (denser at its lower edge), dust"""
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
    elif name == "flower":                                 # sunflower in brush strokes: uneven petals, the brush ran dry, paint has run down
        rnd = random.Random(7)
        cx, cy, r = x + w * .50, y + h * .44, w * .42
        for n, q0, q1, cols in ((14, .40, 1.0, ((172, 104, 18), (188, 120, 24))), (12, .36, .80, ((216, 160, 40), (226, 176, 62), (202, 142, 30)))):
            for i in range(n):
                a, k, e = 2 * math.pi * (i + rnd.uniform(-.22, .22)) / n, q1 * rnd.uniform(.74, 1.08), rnd.uniform(.15, .22)
                for j in range(9):                         # each petal from single strokes of the bristles
                    o = (j / 4 - 1) * e
                    L = k * (1 - .55 * abs(j / 4 - 1) ** 1.6) * rnd.uniform(.86, 1.0)
                    c = tuple(int(v * rnd.uniform(.92, 1.06)) for v in cols[i % len(cols)])
                    d.line([(cx + r * q0 * math.cos(a + o * .8), cy + r * q0 * math.sin(a + o * .8)), (cx + r * L * math.cos(a + o), cy + r * L * math.sin(a + o))], fill=(*[min(255, v) for v in c], 255), width=max(2, int(w * .034)))
        for i in range(150):                               # seeds dabbed on in two browns
            a, q = i * 2.3999, r * .38 * (i / 150) ** .5
            k = w * rnd.uniform(.014, .026)
            px, py = cx + q * math.cos(a), cy + q * math.sin(a)
            d.ellipse((px - k, py - k, px + k, py + k), fill=rnd.choice(((62, 36, 20, 255), (48, 27, 15, 255), (92, 56, 28, 255))))
        for px, L in ((.40, .30), (.62, .20), (.55, .12)):
            d.line([(x + w * px, y + h * .72), (x + w * px, y + h * (.72 + L * .8))], fill=(196, 136, 30, 255), width=max(2, int(w * .016)))
        for i in range(26):                                # rubbed through in scratches
            px, py, L = rnd.uniform(.1, .9), rnd.uniform(.08, .85), rnd.uniform(.03, .12)
            d.line([(x + w * px, y + h * py), (x + w * (px + L), y + h * (py - L * .4))], fill=(0, 0, 0, 0), width=rnd.choice((1, 2, 3)))
    elif name == "foam":                                   # bubbles of all sizes pressed together: thin bright walls, darker middle, a glint
        rnd = random.Random(5)
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=(232, 237, 241, 255))
        for n, a, b in ((1500, .008, .014), (420, .014, .028), (70, .030, .052), (14, .055, .075)):
            for _ in range(n):
                r, px, py = w * rnd.uniform(a, b), x + w * rnd.random(), y + h * rnd.random()
                px, py = max(x + r, min(x + w - 1 - r, px)), max(y + r, min(y + h - 1 - r, py))
                g = rnd.uniform(-10, 8)
                d.ellipse((px - r, py - r, px + r, py + r), fill=(int(198 + g), int(208 + g), int(217 + g), 255))
                k = r * .86
                d.ellipse((px - k, py - k, px + k, py + k), fill=(int(246 + g), int(249 + min(g, 5)), 252, 255))
                k = r * .56
                d.ellipse((px - k + r * .12, py - k + r * .14, px + k + r * .12, py + k + r * .14), fill=(int(236 + g), int(241 + g), int(245 + min(g, 6)), 255))
                if r > w * .012:
                    k = r * .20
                    d.ellipse((px - r * .38 - k, py - r * .40 - k, px - r * .38 + k, py - r * .40 + k), fill=(255, 255, 255, 255))
    elif name == "chips":                                  # paint knocked off: a rim of red primer, grey steel, some rust in the middle
        rnd = random.Random(12)
        knots = [(rnd.uniform(.08, .92), rnd.uniform(.03, .09)) for _ in range(7)]
        for i in range(190):                               # in groups, large ones only at the very edge
            v = rnd.random() ** 3.2
            r = h * (.014 + .085 * rnd.random() ** 3.5) * (1 - .75 * v)
            a, b = rnd.choice(knots) if i % 4 else (.5, .26)
            px, py = x + w * max(.04, min(.96, rnd.gauss(a, b))), y + h * (.985 - .90 * v) - r * .4
            o = [(k * .628, rnd.uniform(.55, 1.15)) for k in range(10)]
            for m, c in ((1.28, (78, 58, 42, 255)), (1.0, (74, 72, 66, 255) if rnd.random() < .5 else (46, 38, 32, 255))):
                d.polygon([(max(x + 1, min(x + w - 2, px + 1.9 * r * m * q * math.cos(a))), max(y + 1, min(y + h - 2, py + r * m * q * math.sin(a)))) for a, q in o], fill=c)
        for i in range(26):
            px, py, L = rnd.uniform(.08, .85), rnd.uniform(.3, .95), rnd.uniform(.02, .07)
            d.line([(x + w * px, y + h * py), (x + w * (px + L), y + h * (py - L * rnd.uniform(-1.5, 1.5)))], fill=(118, 108, 94, 255), width=1)
    elif name == "dust":                                   # film of sand that ends softly; drawn for areas three times as long as high
        q = 2
        rnd = random.Random(2)
        V = [[rnd.random() for _ in range(64)] for _ in range(64)]

        def W(a, b):                                       # clouds of four sizes
            s = 0
            for f, k in ((4, .5), (9, .3), (19, .2), (41, .16)):
                p, r = a * f, b * f
                i, j, u, v = int(p), int(r), p % 1, r % 1
                u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
                c = lambda i, j: V[(i + f) % 64][(j + 3 * f) % 64]      # noqa: E731
                s += k * ((c(i, j) * (1 - u) + c(i + 1, j) * u) * (1 - v) + (c(i, j + 1) * (1 - u) + c(i + 1, j + 1) * u) * v - .5)
            return s
        for i in range(0, int(w), q):
            for j in range(0, int(h), q):
                a, b = i / w, j / h
                e = min(1, 4.5 * min(a, 1 - a, b * .8, (1 - b) * .8))
                k = (.46 + 1.5 * W(a * 3, b)) * e * rnd.uniform(.72, 1.1)
                if k > .02:
                    d.rectangle((x + i, y + j, x + i + q - 1, y + j + q - 1), fill=(176, 148, 108, int(min(1, k) * 205)))
    elif name == "platt":
        for t, cy in (("ALLES", .27), ("PLATT?", .74)):
            f = font(int(h * .52))
            b = d.textbbox((0, 0), t, font=f)
            d.text((x + (w - b[2] - b[0]) / 2, y + h * cy - (b[3] + b[1]) / 2), t, font=f, fill=white)
    elif name.startswith("splat"):                         # what gulls leave behind: a blot, drops, runs downwards; two shapes
        rnd, lime = random.Random(name), (232, 230, 218, 255)
        wide, high, drops, runs = {"splat": (.20, .16, 30, ((.47, .36, .80, .022), (.58, .40, .62, .016))), "splat2": (.11, .10, 12, ((.46, .22, .95, .030), (.56, .25, .74, .018), (.37, .24, .56, .012)))}[name]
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
