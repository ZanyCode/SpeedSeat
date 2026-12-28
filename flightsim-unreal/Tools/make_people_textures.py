"""Cloth of the people (before build_people.py): the CC0 clothes textures of the MakeHuman packs without prints, brightness brought to one mean,
so that the game can colour them, and own patterns, straw and wicker.   python Tools/make_people_textures.py

In a coloured region the mean (linear) is 0.5; the material multiplies by 2 x the colour of the instance.
Writes Tools/out/people/tex/<name>_d.png (+ _n.png for the woven things).
"""
import glob
import os

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

HERE = os.path.dirname(os.path.abspath(__file__))
MH = os.path.join(os.path.dirname(HERE), "Downloads", "makehuman")
OUT = os.path.join(HERE, "out", "people", "tex")
rng = np.random.default_rng(5)


def lin(a):
    a = a.astype(np.float32) / 255
    return np.where(a < .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def save(name, a):
    a = np.clip(a, 0, 1)
    a = np.where(a < .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
    Image.fromarray((a * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, name + "_d.png"))


def src(pat):
    f = sorted(glob.glob(os.path.join(MH, "x_*", "clothes", pat)))
    if not f:
        raise FileNotFoundError(pat)
    return f[0]


def load(pat, n=2048):
    return lin(np.array(Image.open(src(pat)).convert("RGB").resize((n, n), Image.LANCZOS)))


def grid(n=2048):
    v, u = np.mgrid[0:n, 0:n] / n
    return u, v


def noise(n, s, seed=1):
    r = np.random.default_rng(seed).normal(size=(n, n)).astype(np.float32)
    r = gaussian_filter(r, s, mode="wrap")
    return r / r.std()


def even(a, mask, keep=1.0, tidy=False):
    """mean 0.5 over the mask; keep < 1: less of the contrast"""
    m = a[mask].mean(0)
    q = a / np.maximum(m, 1e-3) * .5
    odd = q.min(2) > tidy if tidy is not True else (np.abs(q - q.mean(2, keepdims=True)).max(2) > .16) | (q.max(2) > 1.15)          # holes; labels
    q = np.where((gaussian_filter((odd & mask).astype(np.float32), 3) > .1)[..., None], .5, q) if tidy else q
    return .5 + (q - .5) * keep


def cloth(n=2048, seed=1):
    """plain woven cotton, slightly uneven, washed out"""
    u, v = grid(n)
    w = .5 + .5 * np.sin(u * n * np.pi / 2.2) * np.sin(v * n * np.pi / 2.2)
    f = 1 + .035 * noise(n, 40, seed) + .03 * noise(n, 6, seed + 1) + .03 * noise(n, 1, seed + 2) + .05 * (w - .5)
    return np.repeat((.5 * f)[..., None], 3, 2)


def main():
    os.makedirs(OUT, exist_ok=True)
    u, v = grid()
    C = cloth()

    a = load("male_casualsuit01/*_diffuse.png")
    tr = (u > .355) & (u < .72)
    q = np.where(tr[..., None], even(a, tr & (a.sum(2) > .08), tidy=.98), a)
    sh = ~tr & (v > .2)
    q = np.where(sh[..., None], even(a, sh, .8, True), q)
    save("suit01", q)

    for nm, cut in (("male_casualsuit04", .405), ("male_casualsuit06", .43)):
        a = load(nm + "/*_diffuse.png")
        low = v > cut
        jeans = low & (a[..., 2] > a[..., 0] * 1.15) & (a.sum(2) > .1)
        q = np.where(low[..., None], even(a, jeans, .9), C)
        save(nm[5:].replace("casual", ""), q)
        s = np.sin(v * 2 * np.pi * 46)
        band = np.clip(s * 6, -1, 1)[..., None]
        save(nm[5:].replace("casual", "") + "_striped", np.where(low[..., None], q, np.where(band > 0, C, C * [1.9, 1.85, 1.7])))
        fl = load("toigo_dress_with_tiered*/DressTierSkirt.png")[900:1900, 100:1100]
        fl = np.tile(fl, (3, 3, 1))[:2048, :2048]
        lum = fl.mean(2, keepdims=True)
        save(nm[5:].replace("casual", "") + "_print", np.where(low[..., None], q, C * np.clip(.35 + 1.6 * (lum - lum.mean() + .32), .3, 1.9)))

    a = load("male_worksuit01/*_diffuse.png")
    shirt = (a.min(2) > .75) & (u > .25) & (v < .36)
    shirt = gaussian_filter(shirt.astype(np.float32), 5) > .2
    ov = (a[..., 2] > a[..., 0] * 1.2) & (a.sum(2) > .3)
    q = even(a, ov, .9)
    stain = np.clip(noise(2048, 26, 7) * .5 + noise(2048, 8, 8) * .3 - .55, 0, 1)[..., None] * .55
    q = q * (1 - stain) + stain * .06
    dark = (a.sum(2) < .3)
    q = np.where(dark[..., None], a, q)
    save("worksuit", np.where(shirt[..., None], C, q))

    for nm, pat, k in (("camisole", "toigo_camisole_dress*/*UV.png", 1), ("flapper", "aethelraed_flapper*/*green.png", 1), ("fullskirt", "toigo_long_full_skirt/*.png", .8), ("wool", "toigo_wool_pants/*.png", .8),
                       ("halter", "toigo_halter_dress_mi*/*.png", 1)):
        a = load(pat)
        m = np.ones(a.shape[:2], bool)
        if nm in ("camisole", "fullskirt"):
            m = (v > .4) & (v < .9) & (u < .7) & (u > .1)
        if nm == "flapper":
            m = u > .3
        save(nm, even(a, m, k))
    a = load("toigo_dress_with_tiered*/DressTierSkirt.png")
    save("tier", a * .92)
    save("harem", load("toigo_harem_pants/*.png"))
    a = load("cortu_cargo_pants/*diff.png")
    save("cargo", even(a, a.sum(2) > .012, .8) * cloth(seed=9) * 2)
    save("plain", C)
    s = np.sin(u * 2 * np.pi * 34)
    save("striped", np.where(np.clip(s * 6, -1, 1)[..., None] > 0, C, C * [1.9, 1.85, 1.7]))
    # madras check for scarves and shirts
    f = lambda x, p, w: (np.abs((x * p) % 1 - .5) < w / 2).astype(np.float32)[..., None]      # noqa: E731
    c = np.ones((2048, 2048, 3), np.float32) * [.50, .055, .035]
    for x in (u, v):
        c = c * (1 - .5 * f(x, 9, .34)) + .5 * f(x, 9, .34) * np.array([.62, .42, .05])
        c = c * (1 - .6 * f(x + .035, 9, .10)) + .6 * f(x + .035, 9, .10) * np.array([.03, .10, .25])
        c = c * (1 - .7 * f(x + .055, 9, .035)) + .7 * f(x + .055, 9, .035) * np.array([.7, .68, .6])
    save("madras", c * C * 2)
    # hibiscus print, wraps around (0.4 m)
    n = 1024
    g = np.random.default_rng(21)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    pr = np.ones((n, n, 3), np.float32) * [.36, .36, .36] * cloth(n, 5) * 2
    spots = []
    for r0, count in ((92, 9), (60, 12), (34, 22)):
        for _ in range(4000):
            if count == 0:
                break
            cx, cy = g.uniform(0, n, 2)
            if all(np.hypot((cx - a + n / 2) % n - n / 2, (cy - b + n / 2) % n - n / 2) > (r0 + r) * .98 for a, b, r in spots):
                spots.append((cx, cy, r0))
                count -= 1
    for cx, cy, r0 in spots:
        dx, dy = (x - cx + n / 2) % n - n / 2, (y - cy + n / 2) % n - n / 2
        t, r, turn = np.arctan2(dy, dx), np.hypot(dx, dy) / r0, g.uniform(0, 6.3)
        leaf = np.clip((1.12 * np.abs(np.cos((t + turn) * 1.5)) ** 3 - r) * 9, 0, 1)[..., None] * (r0 > 40)
        pr = pr * (1 - leaf) + leaf * np.array([.13, .20, .13]) * (1 + .5 * np.abs(np.sin(r * 14)))[..., None]
        pet = np.abs(np.cos((t + turn + .5) * 2.5)) ** .55 * .92
        k = np.clip((pet - r) * r0 * .5, 0, 1)[..., None]
        tone = np.array([1.35, 1.22, 1.0]) if g.random() < .7 else np.array([1.25, .75, .45])
        pr = pr * (1 - k) + k * tone * (.62 + .38 * np.clip(r / np.maximum(pet, .1), 0, 1))[..., None]
        k = np.clip((.16 - r) * r0 * .5, 0, 1)[..., None]
        pr = pr * (1 - k) + k * np.array([.25, .06, .04])
    save("print", pr)
    n = 2048
    # the brown iris of the source is nearly red
    q = lin(np.asarray(Image.open(glob.glob(os.path.join(MH, "x_*", "eyes", "materials", "brown_eye.png"))[0]).convert("RGB")))
    m = np.clip((q[..., 0] - 2.2 * q[..., 2]) / .015, 0, 1)[..., None] * (q[..., :1] < .35)
    save("eye", q * (1 - m) + m * (q.sum(2, keepdims=True) * [.62, .33, .15] * .8 + .002))
    save("white", np.ones((64, 64, 3)) * .62)

    # hi-vis vest, seen from the front: u across (0.7 m), v up from the hem (0.7 m)
    n = 1024
    u, v = grid(n)
    v = 1 - v
    fl = np.ones((n, n, 3), np.float32) * [.62, .80, .03] * (1 + .05 * noise(n, 20, 11) + .03 * noise(n, 1, 12))[..., None]
    net = (np.sin(u * n * .9) * np.sin(v * n * .9) > .55)[..., None]
    fl = np.where(net, fl * .72, fl)
    x = np.abs(u - .5)
    for w, c in ((.052, [.85, .30, .02]), (.036, [.50, .51, .52])):
        b = (np.abs(v - .22) < w) | (np.abs(v - .42) < w) | ((np.abs(x - .165) < w) & (v > .42))
        fl = np.where(b[..., None], np.array(c) * (1 + .05 * noise(n, 2, 13))[..., None], fl)
    fl = np.where((x < .006)[..., None], .05, fl)
    dirt = np.clip(noise(n, 30, 15) * .5 - .4, 0, .5)[..., None]
    save("vest", fl * (1 - dirt * .6))
    planks = lin(np.array(Image.open(glob.glob(os.path.join(os.path.dirname(HERE), "Downloads", "polyhaven", "weathered_brown_planks", "*diff*"))[0]).convert("RGB").resize((1024, 1024))))
    save("wood", planks * [1.5, 1.35, 1.1])

    # leather strap of the driver's watch: u around the wrist, v across; double seam, holes on the inner side, edges rubbed bright
    from PIL import ImageDraw, ImageFont
    w, h = 2048, 256
    v, u = np.mgrid[0:h, 0:w] / np.array([h, w])[:, None, None]
    nz = noise(2048, 3, 21)[:h], noise(2048, 24, 22)[:h]
    c = np.array([.105, .048, .020])[None, None] * (1 + .16 * nz[0] + .20 * nz[1])[..., None]
    e = np.abs(v - .5) * 2
    c = c * (1 + .9 * np.clip((e - .80) / .2, 0, 1))[..., None]
    seam = (np.abs(e - .72) < .035) & ((u * 64) % 1 < .68)
    bed = np.abs(e - .72) < .075
    c = np.where(seam[..., None], [.42, .33, .20], np.where(bed[..., None], c * .55, c))
    hole = (np.abs(((u * 40) % 1) - .5) * w / 40) ** 2 + ((v - .5) * h * .62) ** 2 < 8.5 ** 2
    c = np.where((hole & (np.abs(u - .5) < .1))[..., None], .006, c)
    save("strap", np.tile(c, (8, 1, 1)))                      # a strip is an eighth of the height
    hh = gaussian_filter(seam * 1.0 - bed * .8 + .5 * nz[0], 1.2)
    gy, gx = np.gradient(hh * 1.6)
    N = np.stack([-gx, gy, np.ones_like(gx)], 2)
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    Image.fromarray(np.tile(((N * .5 + .5) * 255).astype(np.uint8), (8, 1, 1))).save(os.path.join(OUT, "strap_n.png"))

    # its dial: black, plain light marks, no name on it; hands on ten past ten
    k = 1024
    im = Image.new("RGB", (k, k), (9, 10, 12))
    d = ImageDraw.Draw(im)
    at = lambda q, r_: (k / 2 + k * r_ * np.sin(q), k / 2 - k * r_ * np.cos(q))      # noqa: E731
    for i in range(60):
        q = i * np.pi / 30
        big = i % 5 == 0
        d.line([at(q, .47), at(q, .395 if big else .445)], fill=(214, 212, 196) if big else (150, 150, 146), width=20 if big else 5)
    f = ImageFont.truetype("arialbd.ttf", 96)
    for i in (12, 3, 6, 9):
        x, y = at(i * np.pi / 6, .31)
        d.text((x, y), str(i), fill=(214, 212, 196), font=f, anchor="mm")
    for q, r_, w_, col in ((np.radians(305), .25, 34, (222, 220, 206)), (np.radians(60), .37, 24, (222, 220, 206)), (np.radians(200), .42, 7, (205, 74, 24))):
        d.line([at(q + np.pi, .06), at(q, r_)], fill=col, width=w_)
    d.ellipse([k / 2 - 26, k / 2 - 26, k / 2 + 26, k / 2 + 26], fill=(190, 188, 180))
    im.save(os.path.join(OUT, "dial_d.png"))

    # straw braid: rows with slanting stitches
    n = 1024
    u, v = grid(n)
    for nm, rows, per, col, dark in (("straw", 16, 60, (.62, .46, .22), .45), ("wicker", 18, 28, (.36, .21, .09), .75), ("plait", 14, 30, (.085, .040, .018), .8)):
        r = v * rows
        fr = r % 1
        k = np.floor(r)
        if nm == "straw":
            st = (u * per + (fr - .5) * np.where(k % 2 > 0, 1, 1) * 1.4) % 1
            h = np.sin(np.pi * fr) ** .5 * (.55 + .45 * np.abs(np.sin(np.pi * st)) ** .6)
        else:
            st = (u * per + .5 * (k % 2)) % 1
            h = np.sin(np.pi * fr) ** .6 * (.35 + .65 * np.sin(np.pi * st) ** 1.2)
        tone = 1 + .16 * noise(n, 9, 3) + .14 * noise(n, 1.5, 4)
        c = np.array(col)[None, None] * (tone * (1 - dark + dark * h))[..., None]
        save(nm, c)
        gy, gx = np.gradient(gaussian_filter(h, .8, mode="wrap") * 7)
        N = np.stack([-gx, gy, np.ones_like(gx)], 2)
        N /= np.linalg.norm(N, axis=2, keepdims=True)
        Image.fromarray(((N * .5 + .5) * 255).astype(np.uint8)).save(os.path.join(OUT, nm + "_n.png"))


main()
