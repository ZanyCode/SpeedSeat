"""One picture for all equipment of the garrison (fort_people_gear.SW says what lies where): python Tools/make_fort_people_textures.py
Writes Tools/out/fort_people/T_fort_gear_C.png (colour, camo and all cloth that an instance tints around its mean) and T_fort_gear_N.png
(normal in red and green, shade in blue, gloss factor in alpha)."""
import os
import sys

import numpy as np
try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:                                            # inside Blender, which only wants camo() and noise3()
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "fort_people")
N = 2048
U = N // 8
OCHRE, SAND, OLIVE, UMBER = (.300, .195, .075), (.390, .295, .155), (.105, .105, .045), (.070, .045, .022)
MEAN = (.197, .146, .064)               # what the pattern has on average: the colour "top" of a figure in camouflage
GAIN = 2.5


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def lin(c):
    c = np.asarray(c, float)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


G = np.random.default_rng(12)
LAT = G.random((64, 64, 64)).astype(np.float32)


def noise3(p):
    """value noise at points (..., 3), 0..1"""
    i = np.floor(p).astype(int)
    f = p - i
    f = f * f * (3 - 2 * f)
    r = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
                r = r + w * LAT[(i[..., 0] + a) % 64, (i[..., 1] + b) % 64, (i[..., 2] + c) % 64]
    return r


def camo(p):
    """the garrison's own pattern: torn storm clouds, long to the side, in four colours; p: metres"""
    q = p * np.array([5.2, 5.2, 9.5])
    w = np.stack([noise3(q * 1.7 + o) - .5 for o in (3.1, 17.7, 41.3)], -1)
    q = q + 1.3 * w + .30 * np.stack([noise3(p * 60 + o) - .5 for o in (5.0, 11.0, 23.0)], -1)
    a, b, c = noise3(q + 7), noise3(q * 1.15 + 29), noise3(q * 1.5 + 51)
    s = lambda x, t: np.clip((x - t) / .012 + .5, 0, 1)[..., None]      # noqa: E731
    r = np.broadcast_to(np.array(OCHRE), p.shape).copy()
    r = r + (np.array(SAND) - r) * s(c, .60)
    r = r + (np.array(OLIVE) - r) * s(a, .53)
    r = r + (np.array(UMBER) - r) * s(b, .66)
    return r


def height_normal(h, k):
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    z = 1 / np.sqrt(dx * dx + dy * dy + 1)
    return np.stack([.5 - .5 * dx * z, .5 + .5 * dy * z], -1)


def field(n, k, seed=0):
    """soft noise, k spots along the edge"""
    y, x = np.mgrid[0:n, 0:n] / n * k
    r = 0
    for i, w in ((0, .6), (1, .4)):                            # two layers, turned: no grid is seen
        c, s = np.cos(.6 + i * 1.1), np.sin(.6 + i * 1.1)
        r = r + w * noise3(np.stack([(x * c - y * s) * (1 + .6 * i) + 40, (x * s + y * c) * (1 + .6 * i) + 40, np.full_like(x, seed * 3.7 + .5 + i * 9)], -1))
    return np.clip(.5 + (r - .5) * 1.25, 0, 1)


def weave(n, px, ribs=False):
    y, x = np.mgrid[0:n, 0:n]
    a, b = np.sin(2 * np.pi * x / px), np.sin(2 * np.pi * y / px)
    if ribs:
        return .5 + .5 * np.sin(2 * np.pi * (x + y) / px)
    return .5 + .25 * (a * np.sign(b) + b * np.sign(a))


def main():
    C, H, A, R = np.zeros((N, N, 3), np.float32), np.zeros((N, N), np.float32), np.ones((N, N), np.float32), np.ones((N, N), np.float32)

    def put(x, y, s, col, h, gloss=1.0):
        q = slice(y * U, (y + s) * U), slice(x * U, (x + s) * U)
        C[q], H[q], R[q] = col, h, gloss

    def cloth(n, col, seed, px=4, fade=.18):
        f = field(n, 5, seed) * .6 + field(n, 19, seed + 1) * .4
        w = weave(n, px)
        dirt = np.clip((field(n, 7, seed + 2) * .6 + field(n, 40, seed + 3) * .4 - .56) / .2, 0, 1)
        c = np.broadcast_to(np.asarray(col, float), (n, n, 3)) if np.ndim(col) < 3 else col
        c = c * (1 + (f - .5) * 2 * fade)[..., None] * (.86 + .28 * w)[..., None]
        c = c * (1 - .28 * dirt[..., None] * np.array([.7, .85, 1.0]))
        return c, .10 * w + .5 * field(n, 26, seed + 4) + .8 * field(n, 9, seed + 5)

    n = 4 * U
    y, x = np.mgrid[0:n, 0:n] / n * .62
    pat = camo(np.stack([np.zeros_like(x), x, -y], -1)) / np.array(MEAN) / GAIN
    put(0, 0, 4, *cloth(n, pat, 1, fade=.10))
    for (px, py), col, sd in (((4, 0), (.27, .165, .055), 11), ((6, 0), (.085, .090, .040), 21), ((6, 2), (.62, .60, .54), 31)):
        c, h = cloth(2 * U, col, sd)
        put(px, py, 2, c, h)
    # webbing: broad ribs along the strap, stitches near both edges come from the shape
    m = 2 * U
    yy, xx = np.mgrid[0:m, 0:m]
    rib = .5 + .5 * np.sin(2 * np.pi * xx / 9)
    knot = weave(m, 6)
    c = np.array((.185, .135, .062)) * (.72 + .30 * rib + .18 * knot)[..., None] * (1 + (field(m, 9, 41) - .5) * .5)[..., None]
    put(4, 2, 2, c, .5 * rib + .2 * knot)
    # wood: boards with grain
    gr = noise3(np.stack([xx / m * 60 + 3 * field(m, 4, 51), yy / m * 4, np.full(xx.shape, 7.5)], -1))
    gr2 = noise3(np.stack([xx / m * 190, yy / m * 9, np.full(xx.shape, 3.5)], -1))
    c = np.array((.33, .215, .105)) * (.60 + .45 * gr + .30 * gr2)[..., None] * (1 + (field(m, 5, 52) - .5) * .5)[..., None]
    put(0, 4, 2, c, .7 * gr + .4 * gr2)
    le = field(m, 70, 61) * .5 + field(m, 130, 62) * .5
    put(2, 4, 2, np.array((.115, .060, .028)) * (.65 + .5 * le + .4 * (field(m, 8, 63) - .5))[..., None], 1.2 * le, .8)
    wear = np.clip((field(U, 9, 71) * .5 + field(U, 34, 72) * .5 - .60) / .08, 0, 1)[..., None]
    put(4, 4, 1, np.array((.022, .022, .024)) * (1 + wear * 1.6), .25 * field(U, 60, 73))
    s = field(U, 6, 81) * .5 + noise3(np.stack([np.mgrid[0:U, 0:U][1] / U * 5, np.mgrid[0:U, 0:U][0] / U * 160, np.zeros((U, U))], -1)) * .5
    put(5, 4, 1, np.array((.40, .39, .37)) * (.55 + .7 * s)[..., None], .2 * s)
    g = np.linspace(0, 1, U)[:, None, None] * np.ones((1, U, 1))
    put(6, 4, 1, np.array((.012, .014, .018)) * (1 - g) + np.array((.055, .045, .034)) * g, 0)
    put(3, 6, 1, np.array((.62, .40, .10)) * (.6 + .6 * weave(U, 10, True))[..., None], .5 * weave(U, 10, True), .6)
    k = noise3(np.stack([np.mgrid[0:U, 0:U][1] / U * 70, np.mgrid[0:U, 0:U][0] / U * 6, np.zeros((U, U))], -1))
    put(1, 6, 1, np.array((.105, .085, .066)) * (.35 + 1.2 * k)[..., None], 1.2 * k)
    # enamel mug: olive with chipped rim
    e = np.array((.12, .15, .085)) * (.92 + .16 * field(U, 6, 91))[..., None]
    chip = np.clip((field(U, 24, 92) - .86) / .02, 0, 1)[..., None]
    put(4, 5, 1, e * (1 - chip) + .02 * chip, 0)
    z = ((np.mgrid[0:U, 0:U].sum(0) // (U // 8)) % 2)[..., None]
    put(5, 5, 1, z * np.array((.60, .36, .03)) + (1 - z) * .02, 0)

    def drawn(w, h, f):
        im = Image.new("RGB", (w * 2, h * 2), (0, 0, 0))
        f(ImageDraw.Draw(im), w * 2, h * 2, im)
        return lin(np.asarray(im.resize((w, h), Image.LANCZOS), float) / 255)

    def font(s):
        return ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", s)

    def deck(d, w, h, im):
        d.rectangle((0, 0, w, h), fill=(238, 233, 218))
        d.rectangle((26, 40, w // 2 - 26, h - 40), fill=(34, 58, 96))      # a white edge: five cards stay five cards from 3 m
        for i in range(-3, 8):
            for a, b in (((i * 84, 40), (i * 84 + h - 80, h - 40)), ((i * 84, h - 40), (i * 84 + h - 80, 40))):
                d.line((*a, *b), fill=(92, 124, 168), width=7)
        d.rectangle((0, 0, 25, h), fill=(238, 233, 218)), d.rectangle((w // 2 - 25, 0, w // 2, h), fill=(238, 233, 218))
        d.rectangle((w // 2, 0, w, h), fill=(240, 236, 222))
        d.rectangle((w // 2 + 40, 60, w - 40, h - 60), outline=(40, 40, 44), width=5)
        d.text((w // 2 + 18, 14), "6", font=font(56), fill=(165, 24, 20))
        for a, b in ((.68, .25), (.82, .25), (.68, .5), (.82, .5), (.68, .75), (.82, .75)):
            cx, cy = a * w, b * h
            d.polygon([(cx, cy - 26), (cx + 20, cy), (cx, cy + 26), (cx - 20, cy)], fill=(170, 24, 20))

    def list_(d, w, h, im):
        d.rectangle((0, 0, w, h), fill=(232, 226, 208))
        d.text((40, 24), "TAGESPLAN", font=font(44), fill=(40, 38, 34))
        g = np.random.default_rng(4)
        for i in range(9):
            y0 = 96 + i * 44
            d.rectangle((40, y0, 62, y0 + 22), outline=(60, 58, 54), width=3)
            if i < 5:
                d.line((42, y0 + 10, 50, y0 + 20, 66, y0 - 6), fill=(30, 50, 120), width=5)
            x0 = 84
            for _ in range(4):
                L = int(g.integers(30, 110))
                d.rectangle((x0, y0 + 5, min(x0 + L, w - 40), y0 + 15), fill=(96, 92, 84))
                x0 += L + 14
                if x0 > w - 80:
                    break

    def sign(d, w, h, im):
        d.rectangle((0, 0, w, h), fill=(150, 116, 64))
        em = Image.open(os.path.join(HERE, "out", "fort_vehicles", "T_Fort_Emblem.png")).convert("RGBA").resize((w // 2, w // 2), Image.LANCZOS)
        im.paste(em, (w // 4, 40), em)
        d.text((w // 2, h * .70), "TORMENTA", font=font(int(w * .145)), fill=(28, 26, 22), anchor="mm")
        d.text((w // 2, h * .86), "07 - B", font=font(int(w * .10)), fill=(28, 26, 22), anchor="mm")
    def pass_(d, w, h, im):
        d.rectangle((0, 0, w, h), fill=(226, 222, 208))
        d.rectangle((0, 0, w, h * .20), fill=(150, 116, 64))
        d.text((w / 2, h * .10), "TORMENTA", font=font(int(w * .13)), fill=(28, 26, 22), anchor="mm")
        d.rectangle((w * .08, h * .27, w * .46, h * .72), fill=(120, 140, 150))      # the photo
        d.ellipse((w * .13, h * .52, w * .41, h * .92), fill=(92, 88, 46))
        d.rectangle((w * .05, h * .72, w * .48, h * .95), fill=(226, 222, 208))
        d.ellipse((w * .17, h * .30, w * .37, h * .40 + w * .12), fill=(58, 40, 30))
        d.ellipse((w * .195, h * .345, w * .345, h * .58), fill=(206, 158, 128))
        for k, L in enumerate((.36, .28, .33, .20)):
            d.rectangle((w * .54, h * (.30 + .11 * k), w * (.54 + L), h * (.345 + .11 * k)), fill=(60, 58, 54))
        d.rectangle((w * .08, h * .78, w * .92, h * .90), fill=(44, 60, 40))
        d.text((w / 2, h * .84), "RADAR", font=font(int(w * .10)), fill=(226, 222, 208), anchor="mm")
    put(4, 6, 1, drawn(U, U, pass_), 0)
    put(7, 4, 1, drawn(U, U, deck), 0)
    put(2, 6, 1, drawn(U, U, list_), 0)
    put(6, 5, 2, drawn(2 * U, 2 * U, sign) * (.8 + .4 * field(2 * U, 12, 95))[..., None], .1 * weave(2 * U, 5))
    em = Image.open(os.path.join(HERE, "out", "fort_vehicles", "T_Fort_Emblem.png")).convert("RGBA").resize((U, U), Image.LANCZOS)
    e = np.asarray(em, float) / 255
    put(0, 6, 1, lin(e[..., :3]) * e[..., 3:] + np.array((.012, .012, .012)) * (1 - e[..., 3:]), .8 * e[..., :3].mean(-1))
    np.save(os.path.join(OUT, "emblem.npy"), np.asarray(em, np.uint8))
    nrm = height_normal(H, 1.6)
    px = np.concatenate([srgb(C), np.ones((N, N, 1))], -1)
    Image.fromarray((px * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(OUT, "T_fort_gear_C.png"))
    q = np.dstack([nrm, A, np.clip(R, 0, 1)])
    Image.fromarray((q * 255 + .5).astype(np.uint8), "RGBA").resize((N // 2, N // 2), Image.BOX).save(os.path.join(OUT, "T_fort_gear_N.png"))
    m = camo(G.random((40000, 3)) * 2)
    print("mean of the pattern", m.mean(0).round(3))


def pores(n=256, seed=5):
    """tiling skin of about 3 cm: pores, the fine net of lines between them, a little unevenness"""
    g = np.random.default_rng(seed)
    H = np.zeros((n, n))
    yy, xx = np.mgrid[:n, :n]
    P = []
    for _ in range(9000):                                      # nobody closer than 6 pixels, across the edges as well
        q = g.random(2) * n
        if all(np.hypot(*((np.abs(q - o) + n / 2) % n - n / 2)) > 6 for o in P):
            P.append(q)
    P = np.array(P)
    d = np.full((2, n, n), 1e9)
    for q in P:
        e = np.hypot((xx - q[0] + n / 2) % n - n / 2, (yy - q[1] + n / 2) % n - n / 2)
        new = e < d[0]
        d[1] = np.where(new, d[0], np.minimum(d[1], e))
        d[0] = np.where(new, e, d[0])
        H -= g.uniform(.4, 1.0) * np.exp(-(e / g.uniform(1.3, 2.2)) ** 2)
    H -= .45 * np.exp(-((d[1] - d[0]) / 1.2) ** 2)             # lines half way between two pores
    f = np.fft.fftfreq(n) * n
    k = np.hypot(*np.meshgrid(f, f))
    low = np.real(np.fft.ifft2(np.fft.fft2(g.random((n, n)) - .5) * np.exp(-(k / 9) ** 2)))
    H += .35 * low / low.std()
    dx, dy = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * .55, (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * .55
    l_ = np.sqrt(1 + dx * dx + dy * dy)
    B_ = np.clip(.5 + (H - H.mean()) / H.std() * .16, 0, 1)
    Image.fromarray((np.dstack([-dx / l_ * .5 + .5, dy / l_ * .5 + .5, B_]) * 255 + .5).astype(np.uint8), "RGB").save(os.path.join(OUT, "T_fort_pores.png"))


if __name__ == "__main__":
    pores() if "--pores" in sys.argv else main()
