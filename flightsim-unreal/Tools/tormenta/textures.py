"""Surfaces and markings of the Isla Tormenta models, computed, without any downloaded source.

    python Tools/tormenta/textures.py [name,name]      # all, or only some slices / "decals" / "camo"

Writes Tools/out/tormenta/tex/S<slice>_<name>_C.png (RGB colour, A = how much the paint colour applies), _N.png (RG normal as Unreal
reads it, B roughness, A cavity), T_Camo.png (R second, G third camouflage colour, B large dirt, A fine grain) and T_Decals.png
(markings, A = coverage). SLICES is the order in the texture array and is read by kit.py and by the importer.
"""
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "out", "tormenta", "tex")
S = 1024
# name, metres covered by one tile
SLICES = [("paint", 1.6), ("steel", 1.2), ("rust", 1.5), ("rubber", 0.6), ("canvas", 0.9), ("corr", 1.824), ("concrete", 3.0), ("plaster", 3.0), ("wood", 1.6),
          ("painted_wood", 1.6), ("burlap", 0.4), ("plywood", 2.4), ("earth", 2.0), ("tread", 0.6), ("block", 1.6), ("plastic", 1.0), ("brick", 1.5),
          ("cast", 1.5), ("log", 0.8), ("endgrain", 1.0)]
INDEX = {s[0]: i for i, s in enumerate(SLICES)}
TILE = {s[0]: s[1] for s in SLICES}
CAMO_M = 6.5                                           # metres of one tile of the camouflage
DW, DH = 4096, 2048                                    # left half: _TEXT; right half: a strip of 2048 x 256 for each area in AREAS
AREAS = ("wheeled", "tracked", "lorry", "camp", "yard", "field", "odds", "campaign")

# ------------------------------------------------------------------ markings: name -> (x, y, w, h) in pixels of T_Decals
DECALS = {}
_TEXT = [  # height, [(name, width, text, colour, board colour or None, kind)]; kind: stencil = interrupted letters
    (256, [("emblem", 256, "@emblem", None, None), ("emblem_dark", 256, "@emblem_dark", None, None), ("aidcross", 256, "@aidcross", None, None), ("radiation_banana", 256, "@banana", None, None),
           ("warn_tri", 256, "@warn", None, None), ("dial", 256, "@dial", None, None), ("gauges", 512, "@gauges", None, None)]),
    (160, [("t101", 320, "T-101", "w", None), ("t214", 320, "T-214", "w", None), ("t377", 320, "T-377", "w", None), ("t042", 320, "T-042", "w", None), ("t588", 320, "T-588", "w", None), ("t613", 320, "T-613", "w", None)]),
    (160, [("t729", 320, "T-729", "w", None), ("t850", 320, "T-850", "w", None), ("n1", 128, "1", "w", None), ("n2", 128, "2", "w", None), ("n3", 128, "3", "w", None), ("n4", 128, "4", "w", None), ("n5", 128, "5", "w", None),
            ("n6", 128, "6", "w", None), ("n7", 128, "7", "w", None), ("n8", 128, "8", "w", None), ("arrow", 256, "@arrow", None, None)]),
    (128, [("munition", 512, "MUNITION", "y", None), ("vorsicht", 512, "VORSICHT", "y", None), ("diesel", 512, "DIESEL", "w", None), ("wasser", 512, "TRINKWASSER", "w", None)]),
    (128, [("oben", 512, "OBEN ↑", "k", None), ("zerbrechlich", 512, "ZERBRECHLICH", "k", None), ("tormenta", 512, "ISLA TORMENTA", "k", None), ("kokos", 512, "KOKOSNÜSSE", "k", None)]),
    (128, [("b_wache", 512, "WACHE", "w", "o"), ("b_werkstatt", 512, "WERKSTATT", "w", "o"), ("b_funk", 512, "FUNKSTELLE", "w", "o"), ("b_lazarett", 512, "LAZARETT", "r", "w")]),
    (128, [("b_dusche", 512, "DUSCHEN · NUR KALT", "w", "b"), ("b_ruhe", 512, "RUHE! WIR PLANEN", "k", "y"), ("b_rauchen", 512, "RAUCHEN VERBOTEN", "r", "w"), ("b_hochspannung", 512, "HOCHSPANNUNG", "k", "y")]),
    (128, [("b_lager", 512, "LAGER 7 · SOCKEN", "w", "o"), ("b_kommando", 512, "GEFECHTSSTAND", "w", "o"), ("b_sperr", 512, "SPERRGEBIET", "r", "w"), ("b_hunde", 512, "VORSICHT, BISSIGER HAHN", "r", "w")]),
    (128, [("b_treibstoff", 512, "TREIBSTOFF", "w", "r"), ("b_strom", 512, "KRAFTWERK", "w", "o"), ("b_besuch", 512, "BESUCHER BITTE WINKEN", "k", "y"), ("b_radar", 512, "RADAR · NICHT FÖHNEN", "k", "y")]),
    (64, [("s_luft", 256, "4,5 bar", "w", None), ("s_last", 256, "MAX 5 t", "w", None), ("s_nicht", 512, "NICHT BETRETEN", "y", None), ("s_hier", 256, "HIER HEBEN", "w", None), ("s_oel", 256, "ÖL", "y", None), ("s_24v", 256, "24 V", "y", None), ("s_serial", 256, "Nr. 0815", "k", None)]),
    (96, [("stripes", 1024, "@stripes", None, None), ("stripes_rw", 1024, "@stripes_rw", None, None)]),
    (256, [("target", 256, "@target", None, None), ("screen_radar", 256, "@radar", None, None), ("panel", 512, "@panel", None, None), ("map", 512, "@map", None, None), ("grime", 512, "@grime", None, None)]),
    (96, [("kartoffeln", 512, "KARTOFFELN", "k", None), ("enten", 512, "GUMMIENTEN", "k", None), ("socken", 512, "SOCKEN, LINKS", "k", None), ("feldpost", 512, "FELDPOST", "k", None)]),
    (96, [("general", 512, "NUR FÜR DEN GENERAL", "y", None), ("druecken", 512, "NICHT DRÜCKEN", "r", None), ("leer", 512, "LEER (GLAUBEN WIR)", "w", None), ("folgen", 512, "FOLGE MIR", "k", "y")]),
    (80, [("b_halt", 512, "HALT! BITTE ERST WINKEN", "r", "w"), ("b_muell", 512, "MÜLL (GEHEIM)", "w", "o"), ("b_tanz", 512, "TANZ: DI + DO", "k", "y"), ("b_post", 512, "POST", "k", "y")]),
]
INK = {"w": (226, 224, 212), "y": (232, 176, 44), "k": (26, 25, 22), "r": (168, 30, 24), "o": (70, 78, 46), "b": (34, 74, 112)}
_y = 0
for _h, _row in _TEXT:
    _x = 0
    for _e in _row:
        DECALS[_e[0]] = (_x, _y, _e[1], _h)
        _x += _e[1]
    assert _x <= 2048, (_row[0][0], _x)
    _y += _h
assert _y <= DH, _y


def _own():
    """markings of the areas: markings_<area>.py with ROWS like _TEXT (at most 256 px high in all, 2048 wide) and, if it wants to draw pictures,
    draw(d, name, x, y, w, h, font) for texts that begin with @"""
    import importlib
    out = []
    for i, a in enumerate(AREAS):
        if not os.path.exists(os.path.join(HERE, f"markings_{a}.py")):
            continue
        try:
            m = importlib.import_module(f"markings_{a}")
            y, add = i * 256, {}
            for h, row in m.ROWS:
                x = 2048
                for e in row:
                    add[e[0]] = (x, y, e[1], h)
                    x += e[1]
                assert x <= DW, f"row {row[0][0]} is wider than 2048"
                y += h
            assert y <= (i + 1) * 256, "higher than 256"
            assert not set(add) & set(DECALS), f"name taken: {set(add) & set(DECALS)}"
        except Exception as e:  # noqa: BLE001
            print("!! markings of", a, "left out:", repr(e), flush=True)
            continue
        DECALS.update(add)
        out += [(h, row, getattr(m, "draw", None)) for h, row in m.ROWS]
    return out


sys.path.insert(0, HERE)
_OWN = _own()


def decal_uv(name):
    """u0, v0, u1, v1 with v up, and width / height"""
    x, y, w, h = DECALS[name]
    return (x + 2) / DW, 1 - (y + h - 2) / DH, (x + w - 2) / DW, 1 - (y + 2) / DH, w / h


def _font(size):
    from PIL import ImageFont
    for f in ("arialbd.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def emblem(d, x, y, s, disc, bird):
    """the garrison's bird with the lightning in its claws, on a disc"""
    c, r = s / 2, s * 0.47
    P = lambda pts: [(x + c + px * r, y + c + py * r) for px, py in pts]      # noqa: E731
    d.ellipse((x + c - r, y + c - r, x + c + r, y + c + r), fill=bird)
    d.ellipse((x + c - r * .94, y + c - r * .94, x + c + r * .94, y + c + r * .94), fill=disc)
    for m in (-1, 1):
        d.polygon(P([(0, -.28), (.18 * m, -.36), (.40 * m, -.62), (.80 * m, -.46), (.70 * m, -.30), (.84 * m, -.22), (.66 * m, -.10), (.74 * m, .02), (.54 * m, .08), (.58 * m, .22), (.38 * m, .22), (.16 * m, .34), (0, .38)]), fill=bird)
    d.polygon(P([(-.10, -.30), (-.10, -.52), (-.02, -.66), (.12, -.66), (.30, -.56), (.13, -.52), (.10, -.30)]), fill=bird)
    d.polygon(P([(-.10, .30), (.10, .30), (.22, .60), (0, .52), (-.22, .60)]), fill=bird)
    d.polygon(P([(-.50, .54), (-.06, .40), (-.02, .56), (.46, .36), (.10, .74), (.04, .58), (-.50, .80), (-.22, .60)]), fill=(244, 236, 206, 255))
    d.ellipse((x + c + r * .03, y + c - r * .62, x + c + r * .09, y + c - r * .56), fill=disc)


def decals():
    import numpy as np
    from PIL import Image, ImageDraw
    K = 2
    im = Image.new("RGBA", (DW * K, DH * K), (128, 126, 110, 0))
    d = ImageDraw.Draw(im)
    rnd = random.Random(4)
    for h, row, draw in [(h, row, None) for h, row in _TEXT] + _OWN:
        for name, w, text, ink, board in row:
            x, y, _, _ = DECALS[name]
            X, Y, W, H = x * K, y * K, w * K, h * K
            if text[0] != "@":
                if board:
                    d.rectangle((X, Y, X + W - 1, Y + H - 1), fill=(*INK[board], 255))
                    m = 7 * K
                    d.rounded_rectangle((X + m, Y + m, X + W - m, Y + H - m), 8 * K, outline=(*INK[ink], 255), width=3 * K)
                size = int(H * (0.62 if board else 0.92))
                while True:
                    f = _font(size)
                    b = d.textbbox((0, 0), text, font=f)
                    if b[2] - b[0] < W * (0.88 if board else 0.96):
                        break
                    size -= 2
                d.text((X + (W - b[2] - b[0]) / 2, Y + (H - b[3] - b[1]) / 2), text, font=f, fill=(*INK[ink], 255))
                continue
            t = text[1:]
            if draw:
                draw(d, t, X, Y, W, H, _font)
                continue
            cx, cy = X + W / 2, Y + H / 2
            if t.startswith("emblem"):
                emblem(d, X, Y, W, (206, 138, 30, 255) if t == "emblem" else (120, 118, 82, 255), (28, 26, 22, 255))
            elif t == "aidcross":                      # green: a red cross on white is a protected emblem, also in games
                r = W * .47
                d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(228, 226, 216, 255))
                for a, b in ((.11, .33), (.33, .11)):
                    d.rectangle((cx - W * a, cy - W * b, cx + W * a, cy + W * b), fill=(22, 112, 62, 255))
            elif t == "banana":                        # banana in the warning triangle of the fruit store
                d.polygon([(cx, Y + H * .05), (X + W * .97, Y + H * .92), (X + W * .03, Y + H * .92)], fill=(26, 25, 22, 255))
                d.polygon([(cx, Y + H * .14), (X + W * .89, Y + H * .87), (X + W * .11, Y + H * .87)], fill=(236, 184, 40, 255))
                d.arc((X + W * .30, Y + H * .22, X + W * .74, Y + H * .76), 20, 165, fill=(26, 25, 22, 255), width=int(W * .09))
            elif t == "warn":
                d.polygon([(cx, Y + H * .05), (X + W * .97, Y + H * .92), (X + W * .03, Y + H * .92)], fill=(168, 30, 24, 255))
                d.polygon([(cx, Y + H * .18), (X + W * .86, Y + H * .85), (X + W * .14, Y + H * .85)], fill=(232, 228, 214, 255))
                d.polygon([(cx - W * .05, Y + H * .36), (cx + W * .05, Y + H * .36), (cx + W * .025, Y + H * .64), (cx - W * .025, Y + H * .64)], fill=(26, 25, 22, 255))
                d.ellipse((cx - W * .04, Y + H * .69, cx + W * .04, Y + H * .77), fill=(26, 25, 22, 255))
            elif t in ("dial", "gauges"):
                n = 1 if t == "dial" else 3
                for i in range(n):
                    r = H * (.47 if n == 1 else .30)
                    gx, gy = (cx, cy) if n == 1 else (X + W * (.17 + .33 * i), cy)
                    d.ellipse((gx - r, gy - r, gx + r, gy + r), fill=(150, 148, 138, 255))
                    d.ellipse((gx - r * .88, gy - r * .88, gx + r * .88, gy + r * .88), fill=(18, 19, 18, 255))
                    for q in range(11):
                        a = math.radians(140 + q * 26)
                        d.line((gx + r * .66 * math.cos(a), gy + r * .66 * math.sin(a), gx + r * .82 * math.cos(a), gy + r * .82 * math.sin(a)), fill=(226, 224, 212, 255), width=K * 3)
                    a = math.radians(rnd.uniform(160, 320))
                    d.line((gx, gy, gx + r * .7 * math.cos(a), gy + r * .7 * math.sin(a)), fill=(214, 92, 30, 255), width=K * 4)
            elif t == "arrow":
                d.polygon([(X + W * .05, Y + H * .36), (X + W * .58, Y + H * .36), (X + W * .58, Y + H * .1), (X + W * .96, cy), (X + W * .58, Y + H * .9), (X + W * .58, Y + H * .64), (X + W * .05, Y + H * .64)], fill=(*INK["y"], 255))
            elif t.startswith("stripes"):
                a, b = ((26, 25, 22, 255), (222, 166, 40, 255)) if t == "stripes" else ((222, 218, 206, 255), (164, 32, 26, 255))
                d.rectangle((X, Y, X + W - 1, Y + H - 1), fill=b)
                for q in range(-2, 12):                # eleven pairs, the texture repeats at its ends
                    x0 = X + q * W / 8
                    d.polygon([(max(X, min(X + W, v)), yy) for v, yy in ((x0, Y + H), (x0 + W / 16, Y + H), (x0 + W / 16 + H, Y), (x0 + H, Y))], fill=a)
            elif t == "target":
                for i in range(5):
                    r = W * .48 * (1 - i / 5)
                    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=((226, 224, 212, 255) if i % 2 == 0 else (168, 30, 24, 255)))
            elif t == "radar":
                d.rectangle((X, Y, X + W, Y + H - 1), fill=(5, 20, 9, 255))
                for i in range(1, 5):
                    r = W * .115 * i
                    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(40, 170, 70, 255), width=K * 2)
                d.pieslice((cx - W * .46, cy - W * .46, cx + W * .46, cy + W * .46), 200, 235, fill=(30, 130, 52, 255))
                for _ in range(5):
                    a, r = rnd.uniform(0, 6.28), rnd.uniform(.1, .42) * W
                    d.ellipse((cx + r * math.cos(a) - 6, cy + r * math.sin(a) - 6, cx + r * math.cos(a) + 6, cy + r * math.sin(a) + 6), fill=(150, 255, 160, 255))
            elif t == "panel":
                d.rectangle((X, Y, X + W - 1, Y + H - 1), fill=(74, 80, 70, 255))
                for i in range(4):
                    for j in range(2):
                        gx, gy = X + W * (.08 + .125 * i), Y + H * (.24 + .42 * j)
                        d.ellipse((gx - 26 * K / 2, gy - 26 * K / 2, gx + 26 * K / 2, gy + 26 * K / 2), fill=(18, 18, 17, 255), outline=(170, 168, 156, 255), width=3)
                        d.line((gx, gy, gx + 9 * K * math.cos(i * 1.7 + j), gy + 9 * K * math.sin(i * 1.7 + j)), fill=(230, 228, 214, 255), width=3)
                for i in range(7):
                    for j in range(5):
                        q = (X + W * (.58 + .058 * i), Y + H * (.14 + .16 * j))
                        d.rounded_rectangle((q[0] - 8 * K, q[1] - 7 * K, q[0] + 8 * K, q[1] + 7 * K), 5, fill=rnd.choice([(150, 40, 30, 255), (204, 150, 40, 255), (60, 120, 66, 255), (196, 192, 178, 255), (32, 32, 30, 255)]))
            elif t == "map":
                d.rectangle((X, Y, X + W - 1, Y + H - 1), fill=(206, 196, 162, 255))
                for i in range(1, 10):
                    d.line((X + W * i / 10, Y, X + W * i / 10, Y + H), fill=(150, 148, 130, 255), width=2)
                    d.line((X, Y + H * i / 10, X + W, Y + H * i / 10), fill=(150, 148, 130, 255), width=2)
                pts = [(cx + W * (.30 + .05 * math.sin(a * 3) + .04 * math.sin(a * 5 + 1)) * math.cos(a), cy + H * (.34 + .06 * math.sin(a * 2 + 2)) * math.sin(a)) for a in [i * .1 for i in range(63)]]
                d.polygon(pts, fill=(168, 172, 112, 255), outline=(70, 66, 50, 255))
                d.line([(cx - W * .2, cy + H * .1), (cx, cy - H * .1), (cx + W * .2, cy + H * .05)], fill=(170, 40, 30, 255), width=6 * K // 2)
                d.ellipse((cx - 20, cy - H * .1 - 20, cx + 20, cy - H * .1 + 20), outline=(170, 40, 30, 255), width=8)
    im = im.resize((DW, DH), Image.LANCZOS)
    a = np.asarray(im, np.float32).copy()
    wide = lambda c, seed: np.tile(noise(c, seed, DH), (1, DW // DH))      # noqa: E731
    n1, n2 = wide(9, 91), wide(170, 92) * .6 + wide(420, 95) * .4
    less = np.full((DH, DW), .845, np.float32)          # small writing is chipped less, it has to stay readable
    for x, y, w, h in DECALS.values():
        less[y:y + h, x:x + w] = .93 if h <= 80 else .91 if h <= 140 else .87
    wear = np.clip((n1 * .42 + n2 * .75 - less) / .07, 0, 1)                            # chipped and rubbed off
    for q in ("dial", "gauges", "screen_radar", "panel", "map"):
        x, y, w, h = DECALS[q]
        wear[y:y + h, x:x + w] = 0
    a[..., 3] *= 1 - wear * .9
    a[..., :3] *= (.80 + .28 * wide(16, 93))[..., None]
    x, y, w, h = DECALS["grime"]                       # oil and soot, soft edge
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xx / w - .5) * 2, (yy / h - .5) * 2)
    g = np.clip((1 - r + (wide(9, 94)[y:y + h, x:x + w] - .5) * 1.1) / .75, 0, 1)
    a[y:y + h, x:x + w, :3], a[y:y + h, x:x + w, 3] = (30, 25, 20), g ** 1.4 * 215
    tmp = os.path.join(OUT, f"decals_{os.getpid()}.png")
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").save(tmp)
    os.replace(tmp, os.path.join(OUT, "T_Decals.png"))


# ------------------------------------------------------------------ noise
_N = {}


def noise(cells, seed, size=S, aspect=1):
    """smooth periodic noise, 0..1, mean 0.5"""
    import numpy as np
    from scipy import ndimage
    k = (cells, seed, size, aspect)
    if k not in _N:
        cy = max(2, int(cells * aspect))
        g = np.random.default_rng(seed).random((cy, cells))
        p = 3
        z = ndimage.zoom(np.pad(g, p, mode="wrap"), (size / cy, size / cells), order=3, mode="grid-wrap", grid_mode=True)
        oy, ox = int(round(p * size / cy)), int(round(p * size / cells))
        _N[k] = np.clip(z[oy:oy + size, ox:ox + size], 0, 1).astype(np.float32)
    return _N[k]


def fbm(cells, seed, oct_=4, gain=.5, aspect=1):
    a, t, s = 1.0, 0, 0
    for i in range(oct_):
        c = cells * 2 ** i
        if c > S // 2:
            break
        s = s + noise(c, seed + i * 17, S, aspect) * a
        t += a
        a *= gain
    return s / t


def step(lo, hi, v):
    import numpy as np
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def main(only=None):
    import numpy as np
    from PIL import Image, ImageDraw
    from scipy import ndimage
    os.makedirs(OUT, exist_ok=True)
    Y, X = np.mgrid[0:S, 0:S].astype(np.float32) / S
    blur = lambda a, s: ndimage.gaussian_filter(a, s, mode="wrap")      # noqa: E731

    def normal(h, metres):
        px = metres / S
        dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * px), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * px)
        v = np.dstack([-dx, -dy, np.ones_like(h)])      # green down: DirectX
        return v / np.linalg.norm(v, axis=2, keepdims=True) * .5 + .5

    def col(*c):
        return np.array(c, np.float32)

    def mixc(a, b, m):
        return a * (1 - m[..., None]) + b * m[..., None]

    def scratches(seed, n, length, width=1):
        im = Image.new("L", (S * 2, S * 2), 0)
        d, r = ImageDraw.Draw(im), random.Random(seed)
        for _ in range(n):
            x, y, a, l = r.uniform(0, S), r.uniform(0, S), r.gauss(0, .5) + (1.57 if r.random() < .3 else 0), length * r.random() ** 2 * S
            for ox in (0, S):
                for oy in (0, S):
                    d.line((x + ox - S / 2, y + oy - S / 2, x + ox - S / 2 + l * math.cos(a), y + oy - S / 2 + l * math.sin(a)), fill=int(r.uniform(90, 255)), width=width)
        a = np.asarray(im, np.float32) / 255
        return np.maximum.reduce([a[:S, :S], a[S:, :S], a[:S, S:], a[S:, S:]])

    def paint(m):
        big, mid, fine = fbm(4, 1), fbm(18, 2), fbm(160, 3, 2)
        chip = step(.750, .768, mid * .60 + fine * .22 + big * .26)          # few, small, with a rim of primer
        rim = step(.728, .744, mid * .60 + fine * .22 + big * .26) - chip
        sc = blur(scratches(5, 120, .10), .5) * step(.45, .62, big)
        run = blur(np.repeat(noise(70, 6)[:1], S, 0), 2) * .6 + noise(10, 7, S, .3) * .4
        lum = .90 + (big - .5) * .12 + (mid - .5) * .06 - .04 * step(.52, .8, run)
        c = lum[..., None] * col(1, 1, .985)
        c = mixc(c, col(.085, .050, .034), np.clip(rim, 0, 1) * .8)
        c = mixc(c, col(.050, .040, .034) * (.6 + .8 * fine)[..., None], chip)
        c = mixc(c, c * 1.35 + .03, sc * .5)
        h = -chip * .00035 - sc * .00012 + (fine - .5) * .00008 + (big - .5) * .0009 + (mid - .5) * .00012
        return c, 1 - np.maximum(chip, rim * .8), h, .55 + (mid - .5) * .22 + .05 * step(.5, .8, run) - .12 * chip - .1 * sc, 1 - .3 * chip

    def steel(m):
        a, f = fbm(5, 11), fbm(40, 12)
        cells = np.round(fbm(26, 13, 1) * 7) / 7
        sc = scratches(14, 300, .22) * .6
        c = (.52 + (cells - .5) * .14 + (f - .5) * .16 + (a - .5) * .15 + sc * .12)[..., None] * col(1, .99, .96)
        st = step(.58, .8, a * .6 + f * .45)
        c = mixc(c, col(.20, .125, .08), st * .55)
        return c, 1 - st * .55, (f - .5) * .0006 - sc * .00008, .40 + (f - .5) * .3 + st * .3, 1 - .2 * st

    def rust(m):
        a, b, f = fbm(4, 21), fbm(22, 22), fbm(120, 23, 3)
        t = np.clip(a * .5 + b * .5 + (f - .5) * .35, 0, 1)
        c = mixc(np.ones((S, S, 1)) * col(.085, .042, .026), col(.30, .125, .052), step(.35, .68, t))
        left = step(.66, .69, a * .55 + b * .45)        # paint that is still there
        c = mixc(c * (.75 + .5 * f)[..., None], np.ones((S, S, 1)) * col(.85, .84, .80) * (.85 + .3 * b)[..., None], left)
        return c, left, (b - .5) * .002 + (f - .5) * .0012 + left * .0005, .86 - .25 * left, .75 + .25 * b

    def rubber(m):
        f, b = fbm(130, 31, 2), fbm(6, 32)
        dust = step(.45, .8, b * .6 + f * .4)
        c = (.034 + .016 * f)[..., None] * col(1, .97, .93)
        c = mixc(c, col(.12, .098, .072), dust * .28)
        return c * 1, np.zeros((S, S)), (f - .5) * .0006, .82 + .1 * dust, np.ones((S, S))

    def canvas(m):
        n = 200
        u, v = X * n, Y * n
        w1, w2 = np.abs(np.sin(math.pi * u)), np.abs(np.sin(math.pi * v))
        over = ((u.astype(int) + v.astype(int)) % 2).astype(np.float32)
        weave = np.where(over > 0, w1, w2)
        a, f = fbm(3, 41), fbm(14, 42)
        wr = 1 - np.abs(fbm(5, 43, 3) * 2 - 1) ** .7    # folds
        lum = .80 * (.80 + .20 * weave) * (1 + (a - .5) * .22 + (f - .5) * .08) * (.96 + .07 * wr)
        stain = step(.62, .74, a * .5 + f * .5)
        c = lum[..., None] * col(1, .985, .94)
        c = mixc(c, c * col(.62, .56, .48), stain * .28)
        return c, np.ones((S, S)), weave * .00020 + blur(wr, 3) * .0012 + (f - .5) * .0008, .88 + (f - .5) * .1, .8 + .2 * weave

    def corr(m):
        ribs = 24                                       # 76 mm
        wave = .5 + .5 * np.cos(2 * math.pi * X * ribs)
        sheet = (X * 2).astype(int) % 2
        lapx, lapy = (X * 2) % 1, (Y + .13 * sheet) % 1
        side, under = np.exp(-lapx / .006), np.exp(-lapy / .012)
        a, f = fbm(5, 51), fbm(70, 52, 3)
        run = blur(np.repeat(noise(ribs * 5, 53)[:1], S, 0), 1) * .5 + noise(12, 54, S, .25) * .5
        r = step(.64, .92, run * .50 + f * .30 + .30 * np.exp(-np.minimum(lapy, (1 - lapy) * 2.5) / .22) * (.55 + .9 * a))
        tone = np.array([.86, .81])[sheet]
        head = np.zeros((S, S), np.float32)
        for q in range(4):
            for k in range(0, ribs, 3):
                dx, dy = (X - k / ribs + .5) % 1 - .5, (Y - (q + .1) / 4 + .5) % 1 - .5
                head = np.maximum(head, np.exp(-(dx ** 2 + dy ** 2) * S * S / 18))
                r = np.maximum(r, .85 * np.exp(-(dx * S) ** 2 / 12) * np.clip(1 - ((Y - (q + .1) / 4) % 1) / (.02 + .10 * ((k * 7 + q * 5) % 9) / 9), 0, 1))
        lum = tone * (.66 + .34 * wave ** .7) * (1 - .45 * side) * (1 - .55 * under) * (.9 + .25 * (a - .5) * 2 * .5 + .1 * f)
        c = lum[..., None] * col(1, 1, .985)
        c = mixc(c, col(.21, .085, .037) * (.6 + .8 * f)[..., None] * (.6 + .5 * wave)[..., None], r)
        c *= (1 - .5 * head)[..., None]
        return c, 1 - r, wave * .009 + .0015 * (lapx < .05) + head * .002, .45 + .4 * r + .1 * (f - .5), .6 + .4 * wave

    def concrete(m):
        n = 20                                          # shuttered with boards of 15 cm
        b = (Y * n).astype(int)
        fy = (Y * n) % 1
        g = np.random.default_rng(61)
        tone, lift = g.random(n)[b], g.random(n)[b]
        grain = noise(8, 62, S, 32)
        seam = np.exp(-np.minimum(fy, 1 - fy) / .035)
        a, f, sp = fbm(3, 63), fbm(60, 64, 3), fbm(200, 65, 1)
        hole = step(.84, .88, sp * .75 + f * .1 + a * .16)
        run = blur(np.repeat(noise(34, 66)[:1], S, 0), 4) * .55 + noise(7, 67, S, .5) * .45
        dark = step(.50, .78, run)
        lum = .52 * (1 + (tone - .5) * .16 + (grain - .5) * .14 + (a - .5) * .30 + (f - .5) * .18) * (1 - .18 * seam) * (1 - .20 * dark) * (1 - .45 * hole)
        c = lum[..., None] * col(1, .97, .91)
        c = mixc(c, col(.20, .20, .13), step(.58, .75, a * .7 + f * .3) * dark * .45)
        return c * 1.45, np.ones((S, S)) * .85, (lift - .5) * .004 - seam * .0025 + (grain - .5) * .0015 - hole * .004 + (f - .5) * .0015, .84 + (f - .5) * .15, 1 - .4 * hole - .25 * seam

    def plaster(m):
        a, b, f = fbm(3, 71), fbm(16, 72), fbm(150, 73, 2)
        crack = np.exp(-np.abs(fbm(5, 74, 4) - .5) / .0035) * step(.5, .6, fbm(4, 75))
        gone = step(.655, .67, a * .55 + b * .40 + f * .08)
        lum = .86 * (1 + (a - .5) * .28 + (b - .5) * .12 + (f - .5) * .12) * (1 - .45 * crack)
        c = lum[..., None] * col(1, .99, .96)
        c = mixc(c, col(.36, .32, .26) * (.75 + .5 * f)[..., None], gone)
        return c, 1 - gone, (f - .5) * .0022 + (b - .5) * .003 - crack * .003 - gone * .007, .88 + (f - .5) * .1, 1 - .3 * crack - .2 * gone

    def planks(n, seed, gap):
        g = np.random.default_rng(seed)
        b, fy = (Y * n).astype(int), (Y * n) % 1
        off = g.random(n)[b]
        u = (X + off) % 1
        joint = np.exp(-np.minimum(u, 1 - u) * S / 1.6)
        seam = np.exp(-np.minimum(fy, 1 - fy) * (S / n) / gap)
        warp = (noise(5, seed + 1, S, 2) - .5) * .05
        rings = .5 + .5 * np.sin((fy + warp * 6 + noise(3, seed + 2, S, 6) * 1.2) * 34 + off * 40)
        fib = noise(10, seed + 3, S, 48) * .6 + noise(40, seed + 4, S, 12) * .4
        knot = np.zeros((S, S), np.float32)
        for k in range(n):
            x0, y0 = g.random(), (k + g.uniform(.3, .7)) / n
            knot = np.maximum(knot, np.exp(-(((X - x0 + .5) % 1 - .5) ** 2 / 1.4e-4 + (Y - y0) ** 2 / 5e-5)))
        nail = np.zeros((S, S), np.float32)
        for k in range(n):
            for q in (.006, .5):
                for e in (.25, .75):
                    dx, dy = (X + off - q + .5) % 1 - .5, Y - (k + e) / n
                    nail = np.maximum(nail, np.exp(-(dx ** 2 + dy ** 2) * S * S / 7))
        return g.random(n)[b], np.maximum(seam, joint), rings, fib, knot, nail

    def wood(m):
        t, seam, rings, fib, knot, nail = planks(10, 81, 2.0)
        a = fbm(4, 89)
        base = mixc(np.ones((S, S, 1)) * col(.30, .195, .115), col(.34, .30, .245), np.clip(step(.3, .7, a * .6 + t * .4), 0, 1))
        c = base * ((.74 + .5 * t) * (.80 + .22 * rings) * (.72 + .55 * fib) * (1 - .75 * seam) * (1 - .55 * knot) * (1 - .6 * nail))[..., None]
        return c, np.zeros((S, S)), (fib - .5) * .0022 + rings * .0006 - seam * .006 + (t - .5) * .002, .80 - .1 * rings, 1 - .6 * seam

    def painted_wood(m):
        t, seam, rings, fib, knot, nail = planks(10, 101, 1.6)
        b = fbm(20, 109)
        bare = step(.66, .70, b * .50 + fib * .42 + np.clip(seam, 0, 1) * .16 + fbm(4, 108) * .12)
        c = (.86 * (.90 + .16 * t) * (.92 + .14 * fib))[..., None] * col(1, 1, .98)
        c = mixc(c, col(.27, .215, .16) * (.5 + .9 * fib)[..., None], bare)
        c *= ((1 - .70 * seam) * (1 - .45 * nail))[..., None]
        return c, 1 - bare, (fib - .5) * .0014 - seam * .005 - bare * .0005, .66 + .2 * bare, 1 - .6 * seam

    def burlap(m):
        n = 64
        u, v = X * n + (noise(20, 111) - .5) * 1.1, Y * n + (noise(20, 112) - .5) * 1.1
        over = ((np.floor(u) + np.floor(v)) % 2)
        w = np.where(over > 0, np.abs(np.sin(math.pi * u)), np.abs(np.sin(math.pi * v)))
        a, f = fbm(3, 113), fbm(24, 114)
        c = (.80 * (.52 + .48 * w) * (1 + (a - .5) * .45 + (f - .5) * .3))[..., None] * col(1, .96, .88)
        return c, np.ones((S, S)), w * .0010 + (a - .5) * .006, np.full((S, S), .93), .55 + .45 * w

    def plywood(m):
        rings = .5 + .5 * np.sin((Y * 5 + fbm(3, 121, 3, .5, .6) * 5) * 2 * math.pi * 1.0)
        fib = noise(12, 122, S, 40)
        e = np.minimum(np.minimum(X, 1 - X), np.minimum(Y, 1 - Y) * 1)
        edge = np.exp(-e * S / 2.2)
        a = fbm(4, 123)
        c = (np.ones((S, S, 1)) * col(.47, .32, .18)) * ((.78 + .25 * rings) * (.8 + .4 * fib) * (.8 + .4 * a) * (1 - .6 * edge))[..., None]
        return c, np.zeros((S, S)), (fib - .5) * .0008 - edge * .004, .74 + .1 * (a - .5), 1 - .5 * edge

    def earth(m):
        a, b, f = fbm(4, 131), fbm(20, 132), fbm(110, 133, 3)
        pts = np.zeros((S, S), np.float32)
        g = np.random.default_rng(134)
        im = Image.new("F", (S, S), 0)
        d = ImageDraw.Draw(im)
        for _ in range(900):
            x, y, r = g.random() * S, g.random() * S, 2 + 11 * g.random() ** 6
            q = [(x + r * g.uniform(.7, 1.1) * math.cos(k * 1.05), y + r * g.uniform(.6, 1) * math.sin(k * 1.05)) for k in range(6)]
            v = float(g.uniform(.4, 1))
            for ox in (-S, 0, S):
                for oy in (-S, 0, S):
                    if -40 < x + ox < S + 40 and -40 < y + oy < S + 40:
                        d.polygon([(p[0] + ox, p[1] + oy) for p in q], fill=v)
        pts = np.asarray(im)
        st = blur((pts > 0).astype(np.float32), .8)
        c = mixc(np.ones((S, S, 1)) * col(.30, .215, .135), col(.39, .30, .20), step(.3, .7, a * .35 + b * .65))
        c = c * (.62 + .55 * f + .25 * (b - .5))[..., None]
        c = mixc(c, (.20 + .24 * pts)[..., None] * col(1, .93, .82), st)
        return c, np.zeros((S, S)), blur(np.minimum(pts * .012, .010), 1.5) + (b - .5) * .03 + (f - .5) * .008, np.full((S, S), .94), .75 + .25 * f

    def tread(m):
        n = 12
        h = np.zeros((S, S), np.float32)
        for k in (0, 1):
            u, v = (X * n + .5 * k) % 1 - .5, (Y * n + .5 * k) % 1 - .5
            s = 1 if k else -1
            p, q = (u + s * v) * .707, (u - s * v) * .707
            h = np.maximum(h, np.clip(1 - (p / .30) ** 2 - (q / .085) ** 2, 0, 1) ** .5)
        a, f = fbm(4, 141), fbm(50, 142)
        w = step(.25, .75, h) * step(.35, .6, a)
        c = (.72 * (.8 + .2 * f) * (.9 + .3 * (a - .5)))[..., None] * col(1, 1, .98)
        c = mixc(c, col(.42, .41, .39), w * .8)
        return c, 1 - w * .8, h * .0022, .60 - .25 * w, .75 + .25 * h

    def block(m):
        rows, cols = 8, 4                               # 40 x 20 cm
        r = (Y * rows).astype(int)
        u = (X * cols + .5 * (r % 2)) % cols
        fx, fy = u % 1, (Y * rows) % 1
        e = np.minimum(np.minimum(fx, 1 - fx) * 2, np.minimum(fy, 1 - fy))
        joint = 1 - step(.035, .055, e)
        g = np.random.default_rng(151).random((rows, cols))[r, u.astype(int)]
        a, f = fbm(3, 152), fbm(130, 153, 3)
        c = (.66 * (.85 + .28 * g) * (.78 + .44 * f) * (1 + (a - .5) * .4))[..., None] * col(1, .98, .94)
        c = mixc(c, col(.40, .375, .33) * (.8 + .4 * f)[..., None], joint)
        return c * 1.2, 1 - joint * .6, -joint * .008 + (f - .5) * .005, .90 + (f - .5) * .1, 1 - .35 * joint

    def cast(m):                                        # smooth precast concrete: no boards, pores, a few broken spots with gravel
        a, b, f = fbm(3, 191), fbm(14, 192), fbm(150, 193, 3)
        pore, g = np.zeros((S, S), np.float32), np.random.default_rng(194)
        for k in range(260):                            # small round air holes, some larger
            x, y, r = g.random(), g.random(), .7 + 2.3 * g.random() ** 4
            n = int(r * 3) + 2
            ix, iy = np.arange(int(x * S) - n, int(x * S) + n + 1) % S, np.arange(int(y * S) - n, int(y * S) + n + 1) % S
            d = np.hypot(np.arange(-n, n + 1)[None, :], np.arange(-n, n + 1)[:, None] * 1.15)
            pore[np.ix_(iy, ix)] = np.maximum(pore[np.ix_(iy, ix)], np.clip(r + .6 - d, 0, 1))
        run = step(.52, .80, noise(26, 195, S, .22) * .6 + noise(5, 196, S, .5) * .4)             # water from above
        cloud = step(.50, .74, a * .7 + b * .3)
        lum = .60 * (1 + (a - .5) * .34 + (b - .5) * .16 + (f - .5) * .13) * (1 - .50 * pore) * (1 - .17 * run) * (1 - .13 * cloud)
        c = mixc(lum[..., None] * col(1, .975, .92), lum[..., None] * col(.94, .90, .76), cloud * .7)
        return c * 1.45, np.ones((S, S)) * .85, (f - .5) * .0009 + (b - .5) * .0012 - pore * .0022, .84 + (f - .5) * .12, 1 - .45 * pore

    def log(m):                                         # peeled round wood, x along, y round; same colours as wood
        a, f = fbm(3, 201), fbm(120, 202, 2)
        fib = noise(6, 203, S, 40) * .55 + noise(24, 204, S, 10) * .45
        warp = (noise(4, 205) - .5) * .12
        knot, dy_ = np.zeros((S, S), np.float32), np.zeros((S, S), np.float32)
        g = np.random.default_rng(206)
        for k in range(9):
            dx, dy = (X - g.random() + .5) % 1 - .5, (Y - g.random() + .5) % 1 - .5
            r2 = dx ** 2 / (g.uniform(.020, .034) ** 2) + dy ** 2 / (g.uniform(.014, .024) ** 2)
            knot = np.maximum(knot, np.exp(-r2))
            dy_ += np.exp(-r2 / 9) * np.sign(dy) * .020
        rings = .5 + .5 * np.sin(2 * math.pi * (11 * Y) + (warp - dy_ * 1.0) * 60 + noise(3, 207, S, 5) * 9)
        crack = np.zeros((S, S), np.float32)
        for k in range(16):
            x0, y0, L = g.random(), g.random(), g.uniform(.12, .42)
            dx = ((X - x0) % 1) / L
            dy = (Y - y0 + (noise(5, 220 + k, S, .2) - .5) * .05 + .5) % 1 - .5
            crack = np.maximum(crack, np.where(dx < 1, np.exp(-(np.abs(dy) * S / (.6 + 2.6 * np.sin(math.pi * np.clip(dx, 0, 1)))) ** 2), 0))
        bark = step(.660, .680, fbm(5, 208) * .72 + fib * .28) * .8
        base = mixc(np.ones((S, S, 1)) * col(.33, .225, .135), col(.37, .325, .26), step(.35, .65, a))
        c = base * ((.84 + .18 * rings) * (.74 + .52 * fib) * (1 - .72 * crack) * (1 - .55 * knot))[..., None]
        c = mixc(c, col(.155, .105, .070) * (.55 + .9 * f)[..., None], bark * .9)
        return c, np.zeros((S, S)), (fib - .5) * .0022 + rings * .0007 - crack * .005 + knot * .002 + bark * (.003 + (f - .5) * .003), .82 + .08 * bark, 1 - .55 * crack

    def endgrain(m):                                    # sawn end of a log, its edge at .48 from the middle
        dx, dy = X - .47, Y - .52
        r, w = np.hypot(dx, dy), np.arctan2(dy, dx)
        rr = r * (1 + .05 * np.sin(2 * w + 1) + .03 * np.sin(5 * w)) + (fbm(5, 211) - .5) * .02
        rings = .5 + .5 * np.sin(rr * 2 * math.pi * 24)
        f = fbm(150, 212, 2)
        crack = np.zeros((S, S), np.float32)
        for q, L, b in ((.4, .47, 5), (1.9, .30, 3), (2.9, .40, 4), (4.3, .33, 3), (5.3, .45, 3)):
            d = np.abs((w - q - .04 * np.sin(r * 22) + math.pi) % (2 * math.pi) - math.pi) * r * S
            crack = np.maximum(crack, np.exp(-(d / (.8 + b * r / .47)) ** 2) * (r < L) * (r > .01))
        rim = step(.435, .465, np.hypot(X - .5, Y - .5))
        c = mixc(np.ones((S, S, 1)) * col(.40, .30, .19), col(.22, .145, .08), rings * .75 + .25 * step(.25, .05, r))
        c = c * ((.75 + .5 * f) * (1 - .75 * crack) * (1 - .55 * rim))[..., None]
        return c, np.zeros((S, S)), (f - .5) * .0015 + rings * .0006 - crack * .006, .86 + 0 * f, 1 - .5 * crack

    def brick(m):
        rows, cols = 20, 6                              # 25 x 7.5 cm, bond of stretchers
        r = (Y * rows).astype(int)
        u = (X * cols + .5 * (r % 2)) % cols
        w = (fbm(60, 181, 2) - .5) * .05
        fx, fy = u % 1, (Y * rows) % 1
        e = np.minimum(np.minimum(fx, 1 - fx) * 3.3, np.minimum(fy, 1 - fy)) + w
        joint = 1 - step(.055, .10, e)
        g = np.random.default_rng(182)
        t, q = g.random((rows, cols))[r, u.astype(int)], g.random((rows, cols))[r, u.astype(int)]
        a, f = fbm(3, 183), fbm(140, 184, 3)
        c = mixc(np.ones((S, S, 1)) * col(.33, .115, .060), col(.42, .175, .085), t)
        c = mixc(c, col(.135, .070, .055), step(.86, .90, q) * .8)          # burnt ones
        c = c * (.72 + .56 * f)[..., None] * (1 + (a - .5) * .35)[..., None]
        c = mixc(c, col(.40, .37, .31) * (.75 + .5 * f)[..., None], joint)
        c = mixc(c, col(.55, .52, .46), step(.60, .78, a * .7 + f * .3) * .30)      # salt
        return c, np.zeros((S, S)), -joint * .007 + (f - .5) * .003 + (t - .5) * .002, .88 + (f - .5) * .1, 1 - .4 * joint

    def plastic(m):
        a, f = fbm(5, 161), fbm(200, 162, 1)
        sc = scratches(163, 120, .12) * .5
        c = (.93 + (a - .5) * .14 + sc * .1)[..., None] * col(1, 1, 1)
        return c, np.ones((S, S)), (f - .5) * .00015, .46 + (a - .5) * .25 + sc * .15, np.ones((S, S))

    F = {k: v for k, v in locals().items() if callable(v)}
    for i, (name, metres) in enumerate(SLICES):
        if only and name not in only:
            continue
        c, mask, h, rough, cav = F[name](metres)
        c8 = np.dstack([np.clip(c, 0, 1) ** (1 / 2.2), np.clip(mask, 0, 1)])
        nn = normal(np.asarray(h, np.float32), metres)
        n8 = np.dstack([nn[..., 0], nn[..., 1], np.clip(rough, .04, 1), np.clip(cav, 0, 1)])
        for a, k in ((c8, "C"), (n8, "N")):
            Image.fromarray((a * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"S{i:02d}_{name}_{k}.png"))
        print(i, name, np.round(c.reshape(-1, 3).mean(0), 2), "paint %.2f rough %.2f" % (np.mean(mask), np.mean(rough)), flush=True)
    if not only or "camo" in only:
        w1, w2 = (noise(9, 171) - .5) * .09, (noise(9, 172) - .5) * .09
        iy, ix = ((Y + w1) * S).astype(int) % S, ((X + w2) * S).astype(int) % S
        p, q = (noise(6, 173, S, .7) * .75 + noise(14, 174) * .25)[iy, ix], (noise(5, 175, S, .7) * .7 + noise(13, 176) * .3)[iy, ix]
        k = np.dstack([step(.535, .55, p), step(.60, .615, q), fbm(6, 177, 5), fbm(64, 178, 3)])
        Image.fromarray((k * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(OUT, "T_Camo.png"))
    if not only or "decals" in only:
        decals()


if __name__ == "__main__":
    main(set(sys.argv[1].split(",")) if len(sys.argv) > 1 else None)
