"""Pictures that all vehicles of the military island share: Tools/out/fort_vehicles/T_Fort_*.png (own drawings, numpy and Pillow).

    T_Fort_Atlas     signs, numbers, emblem, lamps, panels, crate wood, wire mesh, stripes; alpha = where paint is (regions: ATLAS)
    T_Fort_Detail    one metre of old matt paint, tiling: R large blotches, G what decides where paint chips, B scratches and grit
    T_Fort_Detail_N  the same as normals;  T_Fort_Canvas_N  weave and small folds of a tarpaulin
    T_Fort_Emblem    the storm bird alone, 1024, for every other area
T_Fort_<x>_Mask and _Camo come from build_fort_vehicles.py.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "fort_vehicles")
os.makedirs(OUT, exist_ok=True)
# pixels, top left origin; fort_vehicle_kit.REGIONS
ATLAS = {
    "emblem": (0, 0, 512, 512), "head": (512, 0, 768, 256), "tail": (768, 0, 896, 128), "amber": (896, 0, 1024, 128), "white": (768, 128, 896, 256), "slit": (896, 128, 1024, 256),
    "panel": (512, 256, 1024, 512), "dash": (0, 512, 512, 704), "louvre": (512, 512, 768, 704), "grille": (768, 512, 1024, 704),
    "crate": (1024, 0, 1536, 512), "wood": (1536, 0, 2048, 512), "wire": (1024, 512, 1280, 768), "stripe": (1280, 512, 2048, 640), "redwhite": (1280, 640, 2048, 704),
    "n417": (0, 704, 512, 832), "n208": (512, 704, 1024, 832), "n533": (0, 832, 512, 960), "n102": (512, 832, 1024, 960), "n660": (0, 960, 512, 1088), "n071": (512, 960, 1024, 1088),
    "p07": (1024, 768, 1536, 1024), "u2": (1536, 768, 2048, 1024),
    "rocket": (0, 1088, 512, 1152), "smoke": (0, 1152, 512, 1216), "diesel": (512, 1088, 1024, 1216), "step": (0, 1216, 256, 1280), "lift": (256, 1216, 512, 1280), "dist": (512, 1216, 1024, 1280),
    "gull": (0, 1280, 768, 1408), "cucumber": (0, 1408, 1024, 1536), "kolibri": (768, 1280, 1536, 1408), "plate": (1536, 1280, 1792, 1344), "plate2": (1792, 1280, 2048, 1344), "arrow": (1536, 1344, 1664, 1408),
    "danger": (1024, 1024, 1280, 1280), "fire": (1280, 1024, 1536, 1280), "check": (1536, 1024, 2048, 1280), "data": (1664, 1344, 2048, 1408), "scope": (1024, 1408, 1280, 1664), "deck": (1280, 1408, 1792, 1920),
    "tread": (0, 1536, 1024, 1792), "sticker": (1792, 1408, 2048, 1664), "flower": (1024, 1664, 1280, 1920), "map": (0, 1792, 512, 2048), "seat": (512, 1792, 768, 2048), "secret": (1024, 1920, 1536, 2048), "gauge": (768, 1792, 1024, 2048), "tyre": (1536, 1920, 2048, 2048),
}
S = 2048
rng = np.random.default_rng(7)
BLACK, CREAM, OCHRE = (22, 22, 21), (228, 221, 198), (201, 146, 52)


def font(px, stencil=False):
    for f in (("STENCIL.TTF",) if stencil else ()) + ("bahnschrift.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(f, int(px))
        except OSError:
            pass
    return ImageFont.load_default()


def noise(n, s, seed):
    a = gaussian_filter(np.random.default_rng(seed).standard_normal((n, n)).astype(np.float32), s, mode="wrap")
    return a / a.std()


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def save(a, name):
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, name + ".png"))


def normal(h, name):
    """height in pixels -> normals as DirectX wants them (green down)"""
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    save(n * .5 + .5, name)


# ------------------------------------------------------------------ the storm bird
def spline(pts, n=14):
    out = []
    P = [pts[0], *pts, pts[-1]]
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        for i in range(n):
            t = i / n
            out.append(tuple(.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out + [pts[-1]]


def bird(size, k=4, field=OCHRE, ink=BLACK):
    """black petrel with raised wings before an ochre disc, a flash in its claws"""
    n = size * k
    im = Image.new("RGBA", (n, n), (*field, 0))
    d = ImageDraw.Draw(im)
    c, r = n / 2, n * .485
    d.ellipse((c - r, c - r, c + r, c + r), fill=(*ink, 255))
    r *= .93
    d.ellipse((c - r, c - r, c + r, c + r), fill=(*field, 255))
    pt = lambda x, y: (c + x * r, c - y * r)      # noqa: E731
    for s in (1, -1):
        lead = spline([(.02, .10), (.16, .30), (.36, .46), (.62, .60), (.90, .64)])
        w = lead[:]
        for tip, notch in (((.80, .44), (.70, .42)), ((.72, .27), (.58, .27)), ((.60, .11), (.44, .13)), ((.46, -.03), (.30, .01)), ((.30, -.14), (.12, -.10))):      # feathers from the outside in
            w += [tip, notch]
        w += [(.02, -.12)]
        d.polygon([pt(s * x, y) for x, y in w], fill=(*ink, 255))
    body = spline([(0, .34), (.075, .26), (.105, .08), (.09, -.12), (.05, -.28)]) + spline([(-.05, -.28), (-.09, -.12), (-.105, .08), (-.075, .26), (0, .34)])
    d.polygon([pt(*p) for p in body], fill=(*ink, 255))
    head = spline([(-.075, .24), (-.085, .36), (-.02, .455), (.07, .44), (.14, .395), (.235, .345), (.225, .315), (.12, .335), (.085, .28), (.08, .20)])      # looks to its left, hooked bill
    d.polygon([pt(*p) for p in head], fill=(*ink, 255))
    d.ellipse((*pt(.035, .405), *pt(.065, .375)), fill=(*field, 255))
    d.polygon([pt(*p) for p in ((-.05, -.22), (.05, -.22), (.19, -.60), (.03, -.44), (0, -.50), (-.03, -.44), (-.19, -.60))], fill=(*ink, 255))      # forked tail
    d.polygon([pt(*p) for p in ((-.34, -.42), (-.16, -.34), (-.20, -.50), (.06, -.62), (-.02, -.66), (.20, -.86), (-.16, -.68), (-.08, -.63), (-.36, -.54), (-.27, -.48))], fill=(*ink, 255))
    return im.resize((size, size), Image.LANCZOS)


# ------------------------------------------------------------------ atlas
K = 2
A = Image.new("RGBA", (S * K, S * K), (120, 112, 90, 0))
D = ImageDraw.Draw(A)


def at(key):
    return tuple(v * K for v in ATLAS[key])


def words(key, s, colour=CREAM, px=None, stencil=True, back=None, fit=.94):
    x0, y0, x1, y1 = at(key)
    if back:
        D.rounded_rectangle((x0 + 6, y0 + 6, x1 - 6, y1 - 6), 14, fill=(*back, 255))
    else:
        D.rectangle((x0, y0, x1, y1), fill=(*colour, 0))
    px = px * K if px else (y1 - y0) * .86
    while True:
        f = font(px, stencil)
        b = D.textbbox((0, 0), s, font=f)
        if b[2] - b[0] <= (x1 - x0) * fit and b[3] - b[1] <= (y1 - y0) * .92 or px < 10:
            break
        px *= .96
    D.text(((x0 + x1) / 2 - (b[0] + b[2]) / 2, (y0 + y1) / 2 - (b[1] + b[3]) / 2), s, font=f, fill=(*colour, 255))


def spray(img, key, amount=.55, seed=1):
    """stencilled paint: thin at the rim, worn"""
    x0, y0, x1, y1 = ATLAS[key]
    w, h = x1 - x0, y1 - y0
    a = np.asarray(img.crop((x0, y0, x1, y1))).astype(np.float32) / 255
    n1, n2 = noise(1024, 2.2, seed)[:h, :w], noise(1024, 14, seed + 1)[:h, :w]
    a[..., 3] *= 1 - amount * smooth(1.05, 2.0, n1 * .7 + n2 * .8)
    a[..., :3] *= (1 + .05 * n2)[..., None]
    img.paste(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)), (x0, y0))


for key, s in (("n417", "T-417"), ("n208", "T-208"), ("n533", "T-533"), ("n102", "T-102"), ("n660", "T-660"), ("n071", "T-071")):
    x0, y0, x1, y1 = at(key)                                    # every digit has its own slot: the material mixes them for parked rows (fort_vehicle_materials.atlas)
    D.rectangle((x0, y0, x1, y1), fill=(*CREAM, 0))
    f = font((y1 - y0) * .86, True)
    for ch, u in zip(s, (.20, .325, .45, .60, .75)):
        b = D.textbbox((0, 0), ch, font=f)
        h = D.textbbox((0, 0), "0", font=f)
        D.text((x0 + (x1 - x0) * u - (b[0] + b[2]) / 2, (y0 + y1) / 2 - (h[1] + h[3]) / 2), ch, font=f, fill=(*CREAM, 255))
words("p07", "P 07")
words("u2", "U 2")
words("rocket", "VORSICHT RAKETE", (196, 60, 34))
words("smoke", "RAUCHEN VERBOTEN", (196, 60, 34))
words("diesel", "DIESEL 6000 L", CREAM)
words("step", "KEIN TRITT")
words("lift", "HIER ANHEBEN")
words("dist", "50 m ABSTAND")
words("gull", "MÖWE")
words("cucumber", "SEEGURKE")
words("kolibri", "KOLIBRI")
words("tyre", "STURMVOGEL 12-20", stencil=False)
words("secret", "HIER IST NICHTS", (150, 40, 28), back=(206, 198, 172), fit=.84)
words("plate", "TORMENTA", BLACK, back=OCHRE, stencil=False, fit=.8)
words("plate2", "T·208", BLACK, back=OCHRE, stencil=False, fit=.8)
x0, y0, x1, y1 = at("data")
for i, s in enumerate(("LEERGEWICHT 19 400 kg   REIFENDRUCK 5,5 bar", "NUTZLAST 11 200 kg   BAUJAHR 71   WARTUNG: GESTERN")):
    D.text((x0 + 10, y0 + 12 + i * 56), s, font=font(24 * K * .62), fill=(*CREAM, 255))
x0, y0, x1, y1 = at("arrow")
D.polygon([(x0 + 10, y0 + 50), (x1 - 90, y0 + 50), (x1 - 90, y0 + 16), (x1 - 10, (y0 + y1) / 2), (x1 - 90, y1 - 16), (x1 - 90, y1 - 50), (x0 + 10, y1 - 50)], fill=(196, 60, 34, 255))


def lamp(key, body, core, ribs=0):
    x0, y0, x1, y1 = at(key)
    n = x1 - x0
    yy, xx = np.mgrid[0:n, 0:n] / n * 2 - 1
    r = np.hypot(xx, yy)
    a = np.ones((n, n, 4), np.float32)
    f = np.clip(1 - r, 0, 1)[..., None]
    a[..., :3] = np.array(body) * (.55 + .7 * f) + np.array(core) * np.exp(-(r / .33) ** 2)[..., None]
    if ribs:
        a[..., :3] *= (1 + .22 * np.sign(np.sin(xx * ribs)) * np.abs(np.sin(xx * ribs)) ** .5)[..., None]
        a[..., :3] *= (1 + .10 * np.sin(yy * ribs * .5))[..., None]
    a[..., :3] *= (1 - .75 * smooth(.88, .97, r))[..., None]
    A.paste(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)), (x0, y0))


lamp("head", (.52, .54, .53), (.38, .38, .34), 34)


def reflector(key):
    """headlamp: silvered bowl with the sky above and the ground below in it, bulb behind its cap, fine flutes of the lens"""
    x0, y0, x1, y1 = at(key)
    n = x1 - x0
    yy, xx = np.mgrid[0:n, 0:n] / n * 2 - 1
    r, a = np.hypot(xx, yy), np.arctan2(yy, xx)
    up = smooth(-.35, .35, -yy * np.where(r > .52, 1, -1))
    v = .34 + .30 * up + .16 * np.cos(a * 2)                  # a bowl shows the picture upside down inside, upright towards the rim
    v = v * (1 - .30 * smooth(.44, .52, r) * (1 - smooth(.52, .60, r)))
    v = np.where(r < .15, .16 + .75 * np.exp(-((xx + .05) ** 2 + (yy + .06) ** 2) / .004), v)
    v = v * (1 + .10 * np.sin(xx * 62)) * (1 - .10 * (np.abs(yy) < .012))
    v = v + .8 * np.exp(-((xx + .42) ** 2 + (yy + .48) ** 2) / .012)
    v = v * (1 - .82 * smooth(.90, .97, r))
    p = np.ones((n, n, 4), np.float32)
    p[..., :3] = np.clip(v, 0, 1)[..., None] * np.array((.93, .97, 1.0))
    A.paste(Image.fromarray((p * 255).astype(np.uint8)), (x0, y0))


reflector("head")
lamp("tail", (.30, .018, .012), (.25, .03, .02), 22)
lamp("amber", (.55, .20, .02), (.30, .16, .03), 22)
lamp("white", (.60, .60, .56), (.3, .3, .3), 22)
lamp("slit", (.03, .03, .03), (.0, .0, .0))
x0, y0, x1, y1 = at("slit")
D.rounded_rectangle((x0 + 60, y0 + 108, x1 - 60, y0 + 136), 12, fill=(170, 172, 160, 255))


def dial(cx, cy, r, value, red=True, ticks=9):
    D.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(60, 60, 57, 255))
    r *= .88
    D.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(12, 12, 12, 255))
    for i in range(ticks):
        a = rad(-215 + 250 * i / (ticks - 1))
        q = .72 if i % 2 == 0 else .82
        D.line((cx + r * q * math.cos(a), cy + r * q * math.sin(a), cx + r * .93 * math.cos(a), cy + r * .93 * math.sin(a)), fill=(215, 213, 196, 255) if i < ticks - 2 or not red else (205, 50, 30, 255), width=max(2, int(r * .06)))
    a = rad(-215 + 250 * value)
    D.line((cx, cy, cx + r * .75 * math.cos(a), cy + r * .75 * math.sin(a)), fill=(226, 120, 40, 255), width=max(3, int(r * .08)))
    D.ellipse((cx - r * .14, cy - r * .14, cx + r * .14, cy + r * .14), fill=(40, 40, 40, 255))


rad = math.radians
# control panel of the launcher
x0, y0, x1, y1 = at("panel")
D.rectangle((x0, y0, x1, y1), fill=(74, 78, 66, 255))
for i in range(3):
    dial(x0 + 120 + i * 190, y0 + 110, 78, (.3, .62, .45)[i])
D.ellipse((x0 + 700, y0 + 40, x0 + 940, y0 + 280), fill=(28, 30, 27, 255))
D.ellipse((x0 + 720, y0 + 60, x0 + 920, y0 + 260), fill=(16, 46, 26, 255))
for q in (30, 62, 95):
    D.ellipse((x0 + 820 - q, y0 + 160 - q, x0 + 820 + q, y0 + 160 + q), outline=(52, 120, 66, 255), width=3)
D.pieslice((x0 + 725, y0 + 65, x0 + 915, y0 + 255), 290, 325, fill=(64, 170, 84, 255))
for j in range(2):
    for i in range(9):
        cx, cy = x0 + 60 + i * 68, y0 + 260 + j * 80
        D.ellipse((cx - 16, cy - 16, cx + 16, cy + 16), fill=(30, 30, 29, 255))
        D.line((cx, cy, cx + (8 if (i + j) % 3 else -8), cy - 24), fill=(190, 188, 178, 255), width=9)
        D.rectangle((cx - 24, cy + 24, cx + 24, cy + 34), fill=(200, 192, 164, 255))
for i, c in enumerate(((190, 40, 26), (208, 140, 30), (60, 130, 60), (190, 40, 26))):
    D.ellipse((x0 + 60 + i * 100, y0 + 420, x0 + 112 + i * 100, y0 + 472), fill=(*c, 255), outline=(28, 28, 27, 255), width=8)
D.rectangle((x0 + 500, y0 + 400, x0 + 960, y0 + 490), fill=(24, 24, 24, 255))
D.text((x0 + 730, y0 + 445), "NICHT DRÜCKEN", font=font(50), fill=(214, 66, 34, 255), anchor="mm")
# dash board of the vehicles
x0, y0, x1, y1 = at("dash")
D.rectangle((x0, y0, x1, y1), fill=(46, 48, 42, 255))
dial(x0 + 170, y0 + 185, 130, .05, ticks=13)
dial(x0 + 400, y0 + 120, 66, .55)
dial(x0 + 400, y0 + 275, 66, .4)
dial(x0 + 560, y0 + 120, 66, .7)
dial(x0 + 560, y0 + 275, 66, .3)
for i in range(4):
    D.ellipse((x0 + 690 + i * 75, y0 + 90, x0 + 735 + i * 75, y0 + 135), fill=(*((150, 30, 20), (180, 120, 24), (50, 110, 50), (40, 70, 140))[i], 255), outline=(20, 20, 20, 255), width=6)
    D.rectangle((x0 + 695 + i * 75, y0 + 210, x0 + 730 + i * 75, y0 + 280), fill=(18, 18, 18, 255), outline=(120, 118, 108, 255), width=4)
# louvres and grille: painted sheet with dark slots (alpha 1: it lies on the paint, tinted by the vertex colour)
x0, y0, x1, y1 = at("louvre")
n = np.linspace(0, 1, y1 - y0)[:, None]
v = (n * 7) % 1
lv = np.repeat(np.where(v < .30, .05, .62 + .36 * smooth(.3, 1, v)), x1 - x0, 1)
A.paste(Image.fromarray(np.dstack([lv * 255] * 3 + [np.full_like(lv, 255)]).astype(np.uint8)), (x0, y0))
x0, y0, x1, y1 = at("grille")
h = np.linspace(0, 1, x1 - x0)[None, :]
v = (h * 9) % 1
gv = np.repeat(np.where(np.abs(v - .5) < .24, .035, .70 + .28 * np.cos((v - .0) * 6.28)), y1 - y0, 0)
A.paste(Image.fromarray(np.dstack([gv * 255] * 3 + [np.full_like(gv, 255)]).astype(np.uint8)), (x0, y0))


def wood(key, boards, tone, seed, across=False):
    x0, y0, x1, y1 = at(key)
    w, h = x1 - x0, y1 - y0
    g = np.random.default_rng(seed)
    n = gaussian_filter(g.standard_normal((h, w)), (1.6, 42), mode="wrap")
    n = n / n.std()
    big = gaussian_filter(g.standard_normal((h, w)), (9, 130), mode="wrap")
    big /= big.std()
    yy = np.arange(h) / h * boards
    b = yy.astype(int)
    tint = (.80 + .34 * g.random(boards))[b][:, None]
    shift = (g.integers(0, w, boards))[b]
    n = np.take_along_axis(n, (np.arange(w)[None, :] + shift[:, None]) % w, 1)
    f = np.abs(yy - b - .5)[:, None] * 2
    gap = 1 - .88 * smooth(.955, .985, f)
    a = np.array(tone)[None, None] * (tint * (1 + .13 * n + .08 * big) * gap)[..., None]
    a = np.dstack([a, np.ones((h, w))])
    A.paste(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)), (x0, y0))


wood("wood", 6, (.44, .345, .235), 3)
wood("crate", 4, (.36, .345, .215), 4)
x0, y0, x1, y1 = at("crate")
D.rectangle((x0, y0, x0 + 90, y1), fill=(92, 88, 56, 255))
D.rectangle((x1 - 90, y0, x1, y1), fill=(92, 88, 56, 255))
for x in (x0 + 45, x1 - 45):
    for j in range(8):
        D.ellipse((x - 7, y0 + 60 + j * 126, x + 7, y0 + 74 + j * 126), fill=(40, 36, 28, 255))
D.text(((x0 + x1) / 2, y0 + 380), "ERSATZTEILE", font=font(120, True), fill=(24, 23, 20, 235), anchor="mm")
D.text(((x0 + x1) / 2, y0 + 640), "FÜR DEN SITZ", font=font(100, True), fill=(24, 23, 20, 235), anchor="mm")
x0, y0, x1, y1 = at("wire")
for i in range(0, 513, 32):
    D.line((x0 + i, y0, x0 + i, y1), fill=(150, 150, 140, 255), width=7)
    D.line((x0, y0 + i, x1, y0 + i), fill=(150, 150, 140, 255), width=7)
for key, c1, c2, w in (("stripe", (196, 142, 40), (24, 24, 23), 128), ("redwhite", (176, 34, 24), (208, 204, 192), 128)):
    x0, y0, x1, y1 = at(key)
    im = Image.new("RGBA", (x1 - x0, y1 - y0), (*c1, 255))
    q = ImageDraw.Draw(im)
    for i in range(-2, (x1 - x0) // w + 3):
        if i % 2:
            q.polygon([(i * w, y1 - y0), (i * w + w, y1 - y0), (i * w + w + (y1 - y0), 0), (i * w + (y1 - y0), 0)], fill=(*c2, 255))
    A.paste(im, (x0, y0))
for key, col in (("danger", (208, 150, 30)), ("fire", (190, 52, 30))):
    x0, y0, x1, y1 = at(key)
    D.polygon([((x0 + x1) / 2, y0 + 20), (x1 - 14, y1 - 50), (x0 + 14, y1 - 50)], fill=(24, 24, 23, 255))
    D.polygon([((x0 + x1) / 2, y0 + 66), (x1 - 54, y1 - 74), (x0 + 54, y1 - 74)], fill=(*col, 255))
x0, y0, x1, y1 = at("danger")
D.polygon([(x0 + 275, y0 + 165), (x0 + 205, y0 + 320), (x0 + 256, y0 + 305), (x0 + 225, y0 + 425), (x0 + 315, y0 + 265), (x0 + 262, y0 + 280)], fill=(24, 24, 23, 255))
x0, y0, x1, y1 = at("fire")
D.polygon([(x0 + a, y0 + b) for a, b in spline([(256, 160), (300, 240), (330, 330), (290, 415), (225, 415), (185, 340), (215, 280), (240, 310), (256, 160)])], fill=(24, 24, 23, 255))
x0, y0, x1, y1 = at("check")
for i in range(8):
    for j in range(4):
        D.rectangle((x0 + i * 128, y0 + j * 128, x0 + i * 128 + 128, y0 + j * 128 + 128), fill=(*(CREAM if (i + j) % 2 else (150, 40, 28)), 255))
# operator's radar scope
x0, y0, x1, y1 = at("scope")
D.ellipse((x0 + 8, y0 + 8, x1 - 8, y1 - 8), fill=(12, 34, 20, 255))
for q in (80, 150, 220):
    D.ellipse((x0 + 256 - q, y0 + 256 - q, x0 + 256 + q, y0 + 256 + q), outline=(50, 130, 70, 255), width=4)
D.pieslice((x0 + 26, y0 + 26, x1 - 26, y1 - 26), 285, 330, fill=(58, 160, 84, 255))
# wooden deck with caulking: narrow planks
x0, y0, x1, y1 = at("deck")
wood("deck", 8, (.36, .33, .27), 9)
# tread of a tyre, side view of a track for skid marks: rubber blocks
x0, y0, x1, y1 = at("tread")
D.rectangle((x0, y0, x1, y1), fill=(20, 20, 19, 255))
for i in range(32):
    for j in range(3):
        D.polygon([(x0 + i * 64 + 6 + j * 14, y0 + 20 + j * 164), (x0 + i * 64 + 46 + j * 14, y0 + 20 + j * 164), (x0 + i * 64 + 58 + j * 14, y0 + 160 + j * 164), (x0 + i * 64 + 18 + j * 14, y0 + 160 + j * 164)], fill=(44, 43, 41, 255))
# stickers and private things of the crews
x0, y0, x1, y1 = at("sticker")
D.rounded_rectangle((x0 + 20, y0 + 120, x1 - 20, y1 - 120), 40, fill=(216, 205, 170, 255))
D.text(((x0 + x1) / 2, y0 + 205), "ICH BREMSE", font=font(74), fill=(30, 60, 90, 255), anchor="mm")
D.text(((x0 + x1) / 2, y0 + 300), "FÜR MÖWEN", font=font(74), fill=(30, 60, 90, 255), anchor="mm")
x0, y0, x1, y1 = at("flower")
for i in range(7):
    a = i / 7 * 6.283
    cx, cy = x0 + 256 + 120 * math.cos(a), y0 + 256 + 120 * math.sin(a)
    D.ellipse((cx - 78, cy - 78, cx + 78, cy + 78), fill=(222, 212, 186, 255))
D.ellipse((x0 + 170, y0 + 170, x0 + 342, y0 + 342), fill=(214, 150, 40, 255))
x0, y0, x1, y1 = at("map")
D.rectangle((x0, y0, x1, y1), fill=(206, 196, 160, 255))
isl = [(x0 + 512 + (300 + 70 * math.sin(3 * a) + 40 * math.sin(7 * a + 1)) * math.cos(a), y0 + 500 + (240 + 60 * math.sin(2 * a + 1)) * math.sin(a)) for a in np.linspace(0, 6.283, 90)]
D.polygon(isl, fill=(150, 162, 110, 255), outline=(60, 70, 60, 255))
D.line((x0 + 300, y0 + 700, x0 + 720, y0 + 300), fill=(180, 40, 30, 255), width=10)
x0, y0, x1, y1 = at("gauge")
D.rectangle((x0, y0, x1, y1), fill=(120, 116, 100, 255))
dial(x0 + 256, y0 + 256, 200, .35, ticks=13)
x0, y0, x1, y1 = at("seat")
D.rectangle((x0, y0, x1, y1), fill=(58, 50, 38, 255))
for i in range(6):
    D.line((x0 + i * 100, y0, x0 + i * 100, y1), fill=(30, 26, 20, 255), width=10)
small = A.resize((S, S), Image.LANCZOS)
small.paste(bird(512), (0, 0))
for i, key in enumerate(("emblem", "n417", "n208", "n533", "n102", "n660", "n071", "p07", "u2", "rocket", "smoke", "diesel", "step", "lift", "dist", "gull", "cucumber", "kolibri", "stripe", "redwhite", "check", "flower", "sticker", "danger", "fire", "data", "arrow")):
    spray(small, key, .2 if key[0] in "npu" else .15 if key in ("step", "lift", "rocket", "smoke") else .45, 20 + i)
# colour runs on under the transparent places, so that no dark rim shows in the small mips
a = np.asarray(small).astype(np.float32) / 255
w = a[..., 3:4]
col, q = a[..., :3] * w, w.copy()
for s in (2, 6, 20):
    c2, w2 = gaussian_filter(a[..., :3] * w, (s, s, 0)), gaussian_filter(w, (s, s, 0))
    k = np.clip(1 - q * 20, 0, 1)
    col, q = col + c2 * k, q + w2 * k
rgb = np.where(w > .02, a[..., :3], col / np.maximum(q, 1e-4))
save(np.dstack([rgb, a[..., 3]]), "T_Fort_Atlas")
bird(1024, 3).save(os.path.join(OUT, "T_Fort_Emblem.png"))

# ------------------------------------------------------------------ one metre of paint
n = 1024
blot = smooth(-1.6, 1.6, .62 * noise(n, 70, 1) + .42 * noise(n, 30, 2) + .20 * noise(n, 11, 3) + .10 * noise(n, 1.6, 4))
chip = .50 * noise(n, 9, 5) + .42 * noise(n, 3.6, 6) + .30 * noise(n, 1.5, 7)
chip = np.argsort(np.argsort(chip.ravel())).reshape(n, n) / (n * n)       # evenly spread: a threshold of .9 is a tenth of the surface
scr = Image.new("L", (n, n), 0)
d = ImageDraw.Draw(scr)
for i in range(420):
    x, y, a, ln = rng.random() * n, rng.random() * n, rng.normal(0, .5) + (rng.random() < .3) * 1.4, rng.exponential(60)
    for ox in (-n, 0, n):
        for oy in (-n, 0, n):
            d.line((x + ox, y + oy, x + ox + ln * math.cos(a), y + oy + ln * math.sin(a)), fill=int(60 + 195 * rng.random() ** 2), width=1)
scr = np.asarray(scr.filter(ImageFilter.GaussianBlur(.6))).astype(np.float32) / 255
grit = smooth(1.9, 2.8, noise(n, 1.1, 8))
save(np.dstack([blot, chip, np.clip(scr + grit * .6, 0, 1)]), "T_Fort_Detail")
normal(.22 * noise(n, 2.0, 9) * .5 + 1.6 * noise(n, 26, 10) * .8 - scr * .7 + .5 * noise(n, 7, 11) * .5, "T_Fort_Detail_N")
# canvas: twill of 5 mm threads, folds
n = 1024
yy, xx = np.mgrid[0:n, 0:n]
weave = np.sin(2 * math.pi * (xx + yy) / 16) * .7 + np.sin(2 * math.pi * xx / 16) * np.sin(2 * math.pi * yy / 16)
fold = gaussian_filter(np.random.default_rng(13).standard_normal((n, n)).astype(np.float32), (190, 20), mode="wrap")        # long, soft, running down
normal(.62 * weave + 1.5 * fold / fold.std(), "T_Fort_Canvas_N")
print("done")
