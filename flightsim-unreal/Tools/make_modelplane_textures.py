"""Skin of the 30 cm model plane: painted foam with its beads, stickers, tape and scuffs -> Tools/out/modelplane/T_Mp_*.png (own drawings).

    T_Mp_Skin      colour, alpha = roughness;  T_Mp_Skin_N   beads, seams and dents (DirectX);  T_Mp_PropBlur   the turning propeller
    T_Mp_Blade     moulded plastic of the propeller, alpha = how much light comes through;  T_Mp_Blade_N
build_modelplane.py takes the layout (SKIN, skin_uv) from here, so this part needs nothing but Python.
"""
import math
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "modelplane")
SIZE, PX = 2048, 62.0                      # pixels, pixels per cm
# name: left, top (pixels), then cm at the left edge and its sign, cm at the top edge and its sign. "up" axis of the picture = forward or up
SKIN = {
    "wing_top": (8, 4, 16.2, -1, 3.2, -1), "wing_low": (8, 388, 16.2, -1, 3.2, -1),
    "fus_l": (4, 772, 7.7, -1, 2.9, -1), "fus_r": (4, 1094, -14.2, 1, 2.9, -1),
    "fus_top": (4, 1412, 7.7, -1, 1.55, -1), "fus_low": (4, 1612, 7.7, -1, 1.55, -1),
    "stab_top": (1376, 772, 5.4, -1, -10.3, -1), "stab_low": (1376, 1070, 5.4, -1, -10.3, -1),
    "fin_l": (1376, 1370, -10.2, -1, 6.1, -1), "fin_r": (1712, 1370, -15.2, 1, 6.1, -1)}


# free corner of the picture for things that are not foam: left, top, width, height (pixels)
PATCH = {"strap": (8, 1826, 200, 200), "cap": (224, 1826, 400, 200), "band": (640, 1826, 700, 90)}


def patch_uv(name, u, v):
    """u, v 0..1 from the upper left corner of the patch, kept off its rim"""
    x, y, w, h = PATCH[name]
    return (x + 2 + u * (w - 4)) / SIZE, 1 - (y + 2 + v * (h - 4)) / SIZE


def spot(name, a, b):
    """cm across and up the picture -> pixels"""
    x, y, a0, sa, b0, sb = SKIN[name]
    return x + (a - a0) * sa * PX, y + (b - b0) * sb * PX


def skin_uv(kind, p, n):
    """p in cm, n = normal (plain axes: x forward, y left, z up)"""
    x, y, z = p
    if kind in ("wing", "stab"):
        q = spot(kind + ("_top" if n[2] >= 0 else "_low"), y, x)
    elif kind == "fin" or abs(n[1]) > .62:
        q = spot(("fin" if kind == "fin" else "fus") + ("_l" if n[1] >= 0 else "_r"), x, z)
    else:
        q = spot("fus_top" if n[2] >= 0 else "fus_low", x, y)
    return q[0] / SIZE, 1 - q[1] / SIZE


def patches(a, rough, h):
    """woven strap, stitched leather cap, rubber band: colour (linear), roughness and height drawn into the free corner of the picture"""
    import numpy as np
    from scipy.ndimage import gaussian_filter

    def field(name):
        x, y, w, ht = PATCH[name]
        v, u = np.mgrid[0:ht, 0:w].astype(np.float32)
        return (slice(y, y + ht), slice(x, x + w)), u, v, w, ht
    noise = lambda shape, s, seed: (lambda q: q / q.std())(gaussian_filter(np.random.default_rng(seed).standard_normal(shape).astype(np.float32), s, mode="wrap"))      # noqa: E731
    step = lambda lo, hi, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - lo) / (hi - lo), 0, 1))      # noqa: E731
    # strap: herringbone weave, across = v; thick selvedge with a light thread beside it
    at, u, v, w, ht = field("strap")
    p = 20.0                                                                                  # pixels between two ribs
    fold = np.abs(((v / 50) % 2) - 1) * 50
    rib = np.abs(np.sin((u + fold) / p * math.pi)) ** .7
    yarn = .5 + .5 * np.sin((u - fold) / 5.0 * math.pi)
    edge = np.minimum(v, ht - 1 - v)
    hem = 1 - step(9, 13, edge)
    height = np.where(edge < 11, np.abs(np.sin(u / 10 * math.pi)), rib * (.75 + .25 * yarn))
    a[at] = (np.array([.030, .031, .036]) * (.35 + 1.15 * height + .10 * noise(u.shape, 2, 1))[..., None])
    thread = np.exp(-((edge - 20) / 2.4) ** 2) * ((u % 20) < 14)
    a[at] = a[at] * (1 - thread[..., None]) + np.array([.42, .40, .34]) * thread[..., None]
    rough[at], h[at] = .80 - .12 * height, 3.2 * height + 2.0 * thread + 1.5 * hem
    # cap: u once around (back in the middle), v from the crown down. Four sheets, sewn with double rows of stitches
    at, u, v, w, ht = field("cap")
    s1, s2 = noise(u.shape, 7, 2), noise(u.shape, 2.2, 3)
    crease = np.exp(-(noise(u.shape, (5, 9), 4) / .10) ** 2)
    base = np.array([.200, .088, .036]) * (1 + .06 * s1 + .07 * s2 - .28 * crease)[..., None]
    seam, stitch, puff = np.zeros_like(u), np.zeros_like(u), np.zeros_like(u)
    for c in (.5, .24, .76, 0, 1):
        d = np.abs(u / w - c) * w
        seam += np.exp(-(d / 2.2) ** 2)
        puff += np.exp(-((d - 8) / 7) ** 2)
        stitch += np.exp(-((d - 9) / 1.8) ** 2) * ((v % 15) < 9)
    rub = step(.6, 2.2, s1 + .5 * s2 + 1.2 * np.exp(-((v / ht - .30) / .14) ** 2))              # worn paler where it bulges
    base = base * (1 + .12 * rub[..., None]) * (1 - .75 * np.clip(seam, 0, 1))[..., None]
    stitch = np.clip(stitch, 0, 1)[..., None]
    a[at] = base * (1 - stitch) + np.array([.55, .46, .30]) * stitch
    rough[at], h[at] = .74 + .08 * crease - .06 * rub, 1.6 * puff - 3.5 * seam - 1.2 * crease + 1.6 * stitch[..., 0] + .25 * s2
    # band: tan latex, cut from a tube: fine lines along it, talcum on it, pale cut edges
    at, u, v, w, ht = field("band")
    lines = noise(u.shape, (1.0, 60), 5)
    talc = step(.2, 1.8, noise(u.shape, (5, 16), 6))
    cut = 1 - step(4, 12, np.minimum(v, ht - 1 - v))
    a[at] = np.array([.56, .33, .125]) * (1 + .10 * lines + .28 * cut)[..., None] * (1 - .30 * talc[..., None]) + np.array([.50, .45, .36]) * .30 * talc[..., None]
    rough[at], h[at] = .46 + .22 * talc + .04 * lines, .5 * lines


def main():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    from scipy.ndimage import gaussian_filter
    from scipy.spatial import cKDTree
    os.makedirs(OUT, exist_ok=True)
    K = 2
    rng = np.random.default_rng(5)
    WHITE, YELLOW, RED, BLACK, BLUE = (226, 224, 214), (232, 168, 14), (182, 28, 16), (24, 24, 26), (22, 52, 96)
    im = Image.new("RGB", (SIZE * K, SIZE * K), WHITE)
    d = ImageDraw.Draw(im)
    P = lambda name, pts: [tuple(K * v for v in spot(name, a, b)) for a, b in pts]      # noqa: E731

    def poly(name, pts, c):
        d.polygon(P(name, pts), fill=c)

    def rect(name, a0, a1, b0, b1, c):
        poly(name, [(a0, b0), (a1, b0), (a1, b1), (a0, b1)], c)

    def text(name, a, b, s, cm, c, angle=0, outline=None, italic=0.0):
        f = ImageFont.truetype("arialbd.ttf", int(cm * PX * K * 1.35))
        l, t, r, u = d.textbbox((0, 0), s, font=f)
        w, h = r - l + 24, u - t + 24
        m = Image.new("L", (w + int(h * italic), h), 0)
        ImageDraw.Draw(m).text((12 - l, 12 - t), s, font=f, fill=255)
        if italic:
            m = m.transform(m.size, Image.AFFINE, (1, italic, -h * italic, 0, 1, 0), Image.BICUBIC)
        m = m.rotate(angle, expand=True, resample=Image.BICUBIC)
        x, y = (K * v for v in spot(name, a, b))
        at = (int(x - m.width / 2), int(y - m.height / 2))
        if outline:
            im.paste(outline, at, m.filter(ImageFilter.MaxFilter(13)))
        im.paste(c, at, m)
    # ---- wing, top: yellow, red tips behind a chequered band, stripe along the front edge
    for side in ("wing_top", "wing_low"):
        rect(side, 16.2, -16.2, 3.3, -3.0, YELLOW if side == "wing_top" else WHITE)
    for s in (1, -1):
        rect("wing_top", s * 12.35, s * 16.2, 3.3, -3.0, RED)
        rect("wing_top", s * 12.15, s * 12.35, 3.3, -3.0, WHITE)
        for i in range(2):
            for k in range(12):
                rect("wing_top", s * (11.15 + .5 * i), s * (11.65 + .5 * i), 3.2 - .5 * k, 2.7 - .5 * k, BLACK if (i + k) % 2 else WHITE)
        rect("wing_top", s * 5.3, s * 11.15, 3.3, 2.25, RED)
        poly("wing_top", [(s * 5.3, 3.3), (s * 5.3, 2.25), (s * 2.6, 3.3)], RED)
        rect("wing_top", s * 4.9, s * 11.15, 2.25, 2.10, WHITE)
        # below: broad stripes, to tell the sides apart in the air
        for k in range(3):
            rect("wing_low", s * (4.6 + 3.4 * k), s * (6.3 + 3.4 * k), 3.3, -3.0, RED)
    text("wing_top", -7.45, .30, "SPEEDSEAT", .68, BLACK, 0, None, .22)
    text("wing_top", 8.35, .25, "17", 1.75, BLACK, 0, WHITE)
    text("wing_low", 10.55, .75, "17", 1.5, BLACK, 0, WHITE)
    text("wing_low", -10.55, .75, "SX-30", .95, BLACK, 0, WHITE)
    # ---- fuselage: red nose, a wave of red and yellow towards the tail
    for side in ("fus_l", "fus_r"):
        rect(side, 7.9, 4.9, 3.1, -2.4, RED)
        poly(side, [(4.9, 3.1), (4.55, 3.1), (3.75, -2.4), (4.9, -2.4)], RED)
        poly(side, [(4.40, 3.1), (4.12, 3.1), (3.32, -2.4), (3.60, -2.4)], BLACK)
        poly(side, [(3.95, .55), (-4, 1.05), (-10, 1.0), (-14.5, .75), (-14.5, .45), (-9, .30), (-3, -.55), (3.62, -1.6)], YELLOW)
        poly(side, [(3.55, -1.6), (-3, -.62), (-9, .24), (-14.5, .40), (-14.5, .15), (-9, .02), (-3, -.95), (3.48, -2.1)], RED)
        text(side, .6, -.12, "SPEEDSEAT", .62, BLACK, 0, None, .22)
        # sticker of the battery bay and a warning at the nose
        rect(side, 7.05, 5.85, -.10, -.62, WHITE)
        text(side, 6.45, -.36, "LiPo 2S", .22, BLACK)
        rect(side, -4.9, -6.3, 1.0, .55, WHITE)
        text(side, -5.6, .78, "SX-30", .26, BLUE)
    # where the pictures of the sides end (1.65 cm above and below the middle) the slanting stripes go on without a step
    for side, z in (("fus_top", 1.65), ("fus_low", -1.65)):
        at = lambda x: x - .8 * (3.1 - z) / 5.5      # noqa: E731, B023
        rect(side, 7.9, at(4.55), 1.7, -1.7, RED)
        rect(side, at(4.40), at(4.12), 1.7, -1.7, BLACK)
    # ---- tail
    for side in ("stab_top", "stab_low"):
        rect(side, 5.6, -5.6, -10.0, -15.0, YELLOW if side == "stab_top" else WHITE)
        for s in (1, -1):
            rect(side, s * 4.0, s * 5.6, -10.0, -15.0, RED)
            rect(side, s * 3.85, s * 4.0, -10.0, -15.0, WHITE if side == "stab_top" else BLACK)
    for side in ("fin_l", "fin_r"):
        rect(side, -10.0, -15.3, 6.2, .7, YELLOW)
        rect(side, -10.0, -15.3, 6.2, 4.35, RED)
        for i in range(2):
            for k in range(12):
                rect(side, -10.2 - .42 * k, -10.62 - .42 * k, 4.35 - .42 * i, 3.93 - .42 * i, BLACK if (i + k) % 2 else WHITE)
        text(side, -13.35, 2.45, "17", 1.35, BLACK, 0, WHITE)
    a = np.asarray(im.resize((SIZE, SIZE), Image.LANCZOS)).astype(np.float32) / 255
    a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)

    # ---- masks drawn separately: seams, tape, chips
    def mask(fn, blur=0):
        m = Image.new("L", (SIZE * K, SIZE * K), 0)
        fn(ImageDraw.Draw(m))
        m = np.asarray(m.resize((SIZE, SIZE), Image.LANCZOS)).astype(np.float32) / 255
        return gaussian_filter(m, blur) if blur else m

    def line(q, name, pts, cm):
        q.line(P(name, pts), fill=255, width=max(1, int(cm * PX * K)))

    def seams(q):
        for side in ("wing_top", "wing_low"):
            for s in (1, -1):
                line(q, side, [(s * 5.45, 3.2), (s * 5.45, -2.9)], .035)                    # joint of the outer panels
            line(q, side, [(0, 3.2), (0, -2.9)], .035)
        for s in (1, -1):                                                                      # edge of the cover over the spar, lines of the mould
            line(q, "wing_top", [(s * .55, 1.45), (s * 5.35, 1.45)], .022)
            line(q, "wing_top", [(s * .55, .75), (s * 5.35, .75)], .022)
            line(q, "wing_top", [(s * 2.75, 3.1), (s * 2.75, -2.8)], .014)
        for side in ("fus_l", "fus_r"):
            line(q, side, [(4.9, -.9), (2.2, -1.05), (2.2, -2.2)], .03)                      # battery hatch
            line(q, side, [(-3.5, 2.4), (-3.7, .9), (-13, .75)], .02)
        for side in ("fus_top", "fus_low"):
            line(q, side, [(7.7, 0), (-14, 0)], .03)                                          # the two halves of the mould
        for k in range(26):                                                                    # marks of the ejector pins
            side = ("wing_top", "wing_low", "fus_l", "fus_r")[k % 4]
            c = (rng.uniform(-14, 14), rng.uniform(-1.8, 2.0)) if k % 4 < 2 else (rng.uniform(-9, 2.5), rng.uniform(-.6, 1.4))
            x, y = (K * v for v in spot(side, *c))
            q.ellipse((x - 11 * K, y - 11 * K, x + 11 * K, y + 11 * K), outline=200, width=2 * K)
    seam = mask(seams)

    def tapes(q):
        for side in ("wing_top",):
            for s in (1, -1):
                for y in (6.2, 9.2, 12.3):
                    q.polygon(P(side, [(s * y - .32, -.85), (s * y + .32, -.85), (s * y + .32, -1.75), (s * y - .32, -1.75)]), fill=255)
        for side in ("stab_top",):
            for y in (-3.6, -1.2, 1.2, 3.6):
                q.polygon(P(side, [(y - .28, -12.7), (y + .28, -12.7), (y + .28, -13.5), (y - .28, -13.5)]), fill=255)
        q.polygon(P("wing_top", [(-.46, 3.2), (.44, 3.2), (.47, -2.9), (-.43, -2.9)]), fill=255)       # joint of the halves, a mended crack
        q.polygon(P("wing_top", [(2.05, 2.95), (3.45, 2.55), (3.30, 2.10), (1.92, 2.48)]), fill=255)
        q.polygon(P("wing_low", [(-5.4, 1.3), (5.4, 1.3), (5.4, .75), (-5.4, .75)]), fill=255)       # reinforced spar
    tape = mask(tapes)

    N = lambda s, seed: (lambda q: q / q.std())(gaussian_filter(np.random.default_rng(seed).standard_normal((SIZE, SIZE)).astype(np.float32), s, mode="wrap"))      # noqa: E731
    S = lambda lo, hi, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - lo) / (hi - lo), 0, 1))      # noqa: E731
    # ---- beads of the foam: low domes of uneven size, seen in glancing light, hardly in the colour
    g = 7.0                                                                                   # pixels = 1.1 mm
    gy, gx = np.mgrid[0:int(SIZE / g) + 1, 0:int(SIZE / g) + 1]
    pts = np.stack([(gx + .5 * (gy % 2)).ravel(), gy.ravel()], 1) * g + rng.normal(0, .20 * g, (gx.size, 2))
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    dist, idx = cKDTree(pts).query(np.stack([x.ravel(), y.ravel()], 1), k=2, workers=-1)
    edge = (1 - S(0, 2.0, (dist[:, 1] - dist[:, 0]).reshape(SIZE, SIZE))).astype(np.float32)
    dome = np.clip(1 - (dist[:, 0].reshape(SIZE, SIZE) / (.68 * g)) ** 2, 0, 1).astype(np.float32)
    tone = rng.random(len(pts))[idx[:, 0]].reshape(SIZE, SIZE).astype(np.float32)

    # The beads are not in this picture: 62 pixels per cm are too few from 5 cm away. They have a tile of their own, the same everywhere
    b_n, b_cm, across = 1024, 4.8, 23                                                          # 23 x 26 beads of 2 mm
    down, brng = 26, np.random.default_rng(12)
    ci, cj = np.meshgrid(np.arange(across), np.arange(down))
    bp = (np.stack([(ci + .5 * (cj % 2)).ravel() / across, cj.ravel() / down], 1) * b_n + brng.normal(0, .21 * b_n / across, (across * down, 2))) % b_n
    by, bx = np.mgrid[0:b_n, 0:b_n]
    bd, bi = cKDTree(bp, boxsize=b_n).query(np.stack([bx.ravel(), by.ravel()], 1), k=3, workers=-1)
    gap, knot = (bd[:, 1] - bd[:, 0]).reshape(b_n, b_n), (bd[:, 2] - bd[:, 0]).reshape(b_n, b_n)
    cell = lambda lo, hi: brng.uniform(lo, hi, len(bp))[bi[:, 0]].reshape(b_n, b_n)      # noqa: E731
    groove, pit = np.exp(-(gap / 7.0) ** 2), np.exp(-(knot / 8.0) ** 2)                      # beads pressed flat against each other, a hole where three meet
    skinny = gaussian_filter(brng.standard_normal((b_n, b_n)), 1.3, mode="wrap") * 2.6
    bh_ = gaussian_filter(-1.1 * groove - 1.8 * pit, 2.2, mode="wrap") + 1.1 * S(0, 34, gap) + .12 * skinny
    shade_ = np.clip(.86 * (1 - .035 * groove - .10 * pit) * cell(.985, 1.015) * (1 + .012 * skinny), 0, 1)
    Image.fromarray((np.repeat(shade_[..., None], 3, 2) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_Bead.png"))
    dx, dy = (np.roll(bh_, -1, 1) - np.roll(bh_, 1, 1)) * .55, (np.roll(bh_, -1, 0) - np.roll(bh_, 1, 0)) * .55
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray((n * 127.5 + 127.5).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_Bead_N.png"))

    # ---- chips where it touches the ground and branches: foam shows
    wear = np.zeros((SIZE, SIZE), np.float32)
    ys, xs = y.astype(np.float32), x.astype(np.float32)
    for name, (rows) in (("wing_top", 3.0), ("wing_low", 3.0)):
        front = spot(name, 0, rows)[1]
        band = (ys > front - 14) & (ys < front + 340)
        wear += np.exp(-np.abs(ys - front) / 16) * band
    for s_ in (15, -15):
        for name in ("wing_top", "wing_low"):
            q = spot(name, s_, 0)
            wear += .9 * np.exp(-np.hypot((xs - q[0]) / 34, (ys - q[1]) / 130) ** 2)
    for name in ("fus_l", "fus_r"):
        q = spot(name, 0, -1.7)[1]
        wear += .75 * np.exp(-np.abs(ys - q) / 14) * (np.abs(xs - 640) < 700)
    q = spot("fus_low", 0, 0)
    wear += .45 * np.exp(-((ys - q[1]) / 60) ** 2) * (xs < 1370)
    chip = S(1.60, 1.90, wear * (.95 + .52 * N(48, 31)) + (.50 * N(6, 21) + .30 * N(1.6, 22)) * np.clip(.30 + wear, 0, 1))         # here a cluster, there none
    # scrapes in the direction of flight, dents where it hits something first
    aniso = lambda s, seed: (lambda q: q / q.std())(gaussian_filter(np.random.default_rng(seed).standard_normal((SIZE, SIZE)).astype(np.float32), s, mode="wrap"))      # noqa: E731
    along = np.where((ys > 770) & (xs < 1374), aniso((.8, 26), 41), aniso((26, .8), 42))
    q = spot("wing_top", 0, 1.2)
    here = np.exp(-(((xs - q[0]) / 270) ** 2 + ((ys - q[1]) / 170) ** 2)) * (ys < 386)              # hands take hold of it here
    scrape = S(1.55, 2.3, along + .55 * N(40, 43) + .55 * here) * np.clip(.25 + 1.1 * wear + .7 * here, 0, 1)
    dent = np.zeros((SIZE, SIZE), np.float32)
    drng = np.random.default_rng(77)

    def hit(name, a, b, r, deep):
        q, t = spot(name, a, b), drng.uniform(0, math.pi)
        u, v = (xs - q[0]) * math.cos(t) + (ys - q[1]) * math.sin(t), (ys - q[1]) * math.cos(t) - (xs - q[0]) * math.sin(t)
        k = np.hypot(u / (r * PX), v / (r * PX * drng.uniform(.45, .8)))
        np.maximum(dent, deep * (1 - S(.35, 1.0, k + .10 * N(9, 44))), out=dent)
    for name in ("wing_top", "wing_low"):
        for _ in range(17):
            hit(name, drng.uniform(-14.5, 14.5), 3.0 - drng.uniform(0, .5), drng.uniform(.12, .34), drng.uniform(.4, 1))
        for _ in range(7):
            hit(name, drng.uniform(-13, 13), drng.uniform(-1.6, 2), drng.uniform(.08, .20), drng.uniform(.3, .7))
    for name in ("fus_l", "fus_r"):
        for _ in range(8):
            hit(name, drng.uniform(5.2, 7.4), drng.uniform(-1.3, 1.0), drng.uniform(.10, .26), drng.uniform(.4, 1))
        for _ in range(8):
            hit(name, drng.uniform(-9, 5), drng.uniform(-1.5, 1.6), drng.uniform(.08, .20), drng.uniform(.3, .7))
    for _ in range(14):
        hit("fus_low", drng.uniform(-6, 7), drng.uniform(-.8, .8), drng.uniform(.10, .32), drng.uniform(.4, 1))

    # clear film the letters are printed on: its cut edge stands up a little and it shines more than the foam
    def films(q):
        for name, a, b, w, h_ in (("wing_top", -7.45, .30, 5.9, 1.15), ("wing_top", 8.35, .25, 3.3, 2.35), ("wing_low", 10.55, .75, 2.9, 2.1), ("wing_low", -10.55, .75, 4.0, 1.4),
                                  ("fus_l", .6, -.12, 5.3, .95), ("fus_r", .6, -.12, 5.3, .95), ("fus_l", 6.45, -.36, 1.2, .52), ("fus_r", 6.45, -.36, 1.2, .52),
                                  ("fus_l", -5.6, .78, 1.4, .45), ("fus_r", -5.6, .78, 1.4, .45), ("fin_l", -13.35, 2.45, 2.5, 1.7), ("fin_r", -13.35, 2.45, 2.5, 1.7)):
            x, y = (K * v for v in spot(name, a, b))
            q.rounded_rectangle((x - w / 2 * PX * K, y - h_ / 2 * PX * K, x + w / 2 * PX * K, y + h_ / 2 * PX * K), radius=int(.12 * PX * K), fill=255)
    film = mask(films)
    rimf = np.clip(film - gaussian_filter(film, 1.6), 0, 1) * 2

    # the stretched rubber bands press a groove into the foam (paths as in build_modelplane.py)
    def presses(q):
        for y0, y1 in ((1.58, -1.58), (-1.58, 1.58), (1.72, 1.50), (-1.72, -1.50), (1.50, -1.72)):
            line(q, "wing_top", [(y0 + (y1 - y0) * (3.55 - x_) / 6.7, x_) for x_ in (3.1, -2.7)], .20)
    press = gaussian_filter(mask(presses), 3.0)
    dirt = S(.6, 2.4, wear * 1.3 + .8 * N(26, 23) + .5 * N(5, 24))
    low = np.zeros((SIZE, SIZE), np.float32)
    for name in ("fus_low", "wing_low", "stab_low"):
        x0, y0 = SKIN[name][:2]
        low[y0:y0 + (384 if name == "wing_low" else 290 if name == "stab_low" else 190), x0:x0 + (2030 if name == "wing_low" else 668 if name == "stab_low" else 1366)] = 1

    a *= (1 - .16 * here * S(.2, 2.2, N(14, 51) + .5 * N(4, 52)))[..., None]
    a *= (1 + .025 * N(60, 25))[..., None]
    foam = np.array([.70, .695, .65]) * np.ones_like(edge)[..., None]
    a = a * (1 - .27 * scrape[..., None]) + np.array([.52, .50, .45]) * .27 * scrape[..., None]
    a *= (1 - .30 * gaussian_filter(dent, 2) - .30 * press)[..., None]
    a = a * (1 - .10 * rimf[..., None]) + .10 * rimf[..., None]
    rim = gaussian_filter(chip, 2.2)                                                           # the paint ends in a step: its shadow lies on the bare foam
    a = a * (1 - chip[..., None]) + foam * chip[..., None]
    a *= (1 - .55 * chip * (1 - rim) * 2)[..., None].clip(.4, 1)
    a *= (1 - .55 * seam)[..., None]
    a = a * (1 - .20 * tape[..., None]) + np.array([.15, .14, .115]) * tape[..., None]
    a *= (1 - .30 * np.clip(gaussian_filter(tape, 2.5) - tape, 0, 1) * 2 - .22 * np.clip(tape - gaussian_filter(tape, 3), 0, 1))[..., None]      # dirt sticks to its edge
    stain = np.array([.13, .15, .055])
    k = (dirt * (.10 + .26 * low))[..., None]
    a = a * (1 - k) + stain * k
    rough = .80 + .14 * chip + .16 * dirt + .18 * scrape + .10 * dent - .20 * film - .20 * tape + .035 * N(9, 26) + .03 * N(60, 45)
    h = -2.2 * gaussian_filter(seam, .8) - 3.4 * gaussian_filter(chip, .8) + .8 * gaussian_filter(tape, .7) + .9 * film - 1.0 * gaussian_filter(scrape, .6) - 6.0 * gaussian_filter(dent, 1.8) - 4.0 * press + .03 * N(1.2, 28) - .06 * N(45, 29)
    patches(a, rough, h)
    srgb = np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 1e-6, 1) ** (1 / 2.4) - .055)
    Image.fromarray((np.clip(np.dstack([srgb, rough]), 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_Skin.png"))
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .11, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .11
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray((n * 127.5 + 127.5).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_Skin_N.png"))

    # ---- propeller while it turns: two smeared blades, orange with bright tips, dark hub
    m = 512
    y, x = (np.mgrid[0:m, 0:m] + .5) / m * 2 - 1
    r, t = np.hypot(x, y), np.arctan2(y, x)
    blade = np.exp(-(((t % math.pi) - math.pi / 2) / .20) ** 2) + .6 * np.exp(-(((t % math.pi) - math.pi / 2 - .52) / .34) ** 2)
    w = np.clip(np.sin(np.clip(r * .85 + .12, 0, 1) * math.pi), 0, 1)
    ring_ = np.exp(-((r - .945) / .026) ** 2)
    glint = np.exp(-(((t - .85 + math.pi) % (2 * math.pi) - math.pi) / .16) ** 2) * np.exp(-((r - .66) / .20) ** 2)      # the sun on the smeared blades
    al = (.085 + .230 * blade * w * (.55 + .45 * S(.95, .30, r)) + .16 * S(.34, .12, r) + .30 * ring_ + .16 * glint) * S(1.0, .965, r) * S(.05, .12, r)      # two streaks in a thin veil, denser at the hub, a ring where the tips run
    c = np.array([.62, .22, .055]) * np.ones((m, m, 1))
    for k_, light in ((S(.86, .93, r), (.66, .60, .50)), (np.clip(glint, 0, 1), (.90, .74, .52))):      # white tips, glint
        c = c * (1 - k_[..., None]) + np.array(light) * k_[..., None]
    c = c * (.88 + .12 * blade[..., None])
    srgb = np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-6, 1) ** (1 / 2.4) - .055)
    Image.fromarray((np.clip(np.dstack([srgb, al]), 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_PropBlur.png"))
    # ---- the propeller itself: along = root to tip, upper half = front. Raised print, ejector marks, flow lines, a ridge where the mould was closed
    bw, bh = 1024, 256
    v, u = (np.mgrid[0:bh, 0:bw] + .5) / np.array([bh, bw])[:, None, None]
    half = (v * 2) % 1.0                                                                       # across one side
    chord = np.abs(half - .5) / .46                                                            # 0 middle, 1 edge
    mark = Image.new("L", (bw, bh), 0)
    g = ImageDraw.Draw(mark)
    f = ImageFont.truetype("arialbd.ttf", 58)
    g.text((250, 32), "80 x 45", font=f, fill=255)
    g.text((590, 38), "R", font=f, fill=255)
    g.text((300, 164), "PA 6", font=ImageFont.truetype("arialbd.ttf", 46), fill=255)
    marks = gaussian_filter(np.asarray(mark, np.float32) / 255, .5)
    pins = np.zeros((bh, bw), np.float32)
    for x0, y0, r0 in ((150, 64, 21), (720, 64, 15), (170, 192, 21), (560, 192, 17), (800, 192, 12)):
        q_ = np.hypot(u * bw - x0, v * bh - y0)
        pins += np.exp(-((q_ - r0) / 2.0) ** 2) - .5 * (q_ < r0 - 2)
    flow = gaussian_filter(np.random.default_rng(3).standard_normal((bh, bw)).astype(np.float32), (2.2, 70), mode="wrap")
    flow /= flow.std()
    ridge = np.exp(-((chord - .93) / .035) ** 2)
    hb = 2.6 * marks + 1.1 * pins + 1.3 * ridge + .10 * flow
    base = np.array([.70, .165, .016]) * (1 + .05 * flow + .38 * marks - .22 * np.clip(-pins, 0, 1) + .30 * np.clip(pins, 0, 1) + .16 * ridge)[..., None]
    wear = S(.80, 1.0, chord + .20 * (flow * .5)) * S(.25, .9, u)                             # edges rubbed pale and matt, tips painted white
    base = base * (1 - .55 * wear[..., None]) + np.array([.80, .50, .30]) * .55 * wear[..., None]
    tip = S(.835, .845, u + .006 * flow) * (1 - .75 * S(.86, 1.0, chord + .08 * flow))
    base = base * (1 - tip[..., None]) + np.array([.70, .69, .65]) * tip[..., None]
    base = base * (1 - .22 * S(.30, .0, u)[..., None])                                         # grease and dust near the hub
    thin = np.clip(.30 + .45 * chord ** 2 + .35 * S(.45, 1.0, u) - .12 * marks + .05 * flow, 0, 1)
    srgb = np.where(base <= .0031308, base * 12.92, 1.055 * np.clip(base, 1e-6, 1) ** (1 / 2.4) - .055)
    Image.fromarray((np.clip(np.dstack([srgb, thin]), 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_Blade.png"))
    dx, dy = (np.roll(hb, -1, 1) - np.roll(hb, 1, 1)) * .55, (np.roll(hb, -1, 0) - np.roll(hb, 1, 0)) * .55
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray((n * 127.5 + 127.5).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_Blade_N.png"))
    print("textures written to", OUT)


def shadow():
    """what the parked plane keeps from the ground: red = outline, green = where it touches, blue = wide shade; 48 cm, forward = right, left = up"""
    import numpy as np
    from PIL import Image, ImageDraw
    from scipy.ndimage import gaussian_filter
    tris = np.load(os.path.join(OUT, "outline.npy"))
    n = 512
    pic, touch = Image.new("L", (n, n), 0), np.zeros((n, n))
    pen, low = ImageDraw.Draw(pic), tris[..., 2].min()
    for t in tris:
        q = [(n / 2 + x / .48 * n, n / 2 - y / .48 * n) for x, y, _ in t]
        pen.polygon(q, fill=255)
        for (a, b), z in zip(q, t[:, 2]):
            if (z < low + .003 or -.140 < t[0][0] < -.132 and z < -.012) and 0 <= a < n and 0 <= b < n:
                touch[int(b), int(a)] = 1
    dark, near = np.asarray(pic, float) / 255, gaussian_filter(touch, 4.5)
    out = np.dstack([gaussian_filter(dark, 1.5), near / near.max(), gaussian_filter(dark, 26)])
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_Shadow.png"))
    print("shadow of", len(tris), "triangles")


if __name__ == "__main__":
    import sys
    shadow() if "--shadow" in sys.argv else main()
