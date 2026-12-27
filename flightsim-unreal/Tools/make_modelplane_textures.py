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
    rect("fus_top", 7.9, 4.7, 1.7, -1.7, RED)
    rect("fus_low", 7.9, 4.2, 1.7, -1.7, RED)
    rect("fus_top", 4.5, 4.2, 1.7, -1.7, BLACK)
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
        q.polygon(P("wing_low", [(-5.4, 1.3), (5.4, 1.3), (5.4, .75), (-5.4, .75)]), fill=255)       # reinforced spar
    tape = mask(tapes)

    N = lambda s, seed: (lambda q: q / q.std())(gaussian_filter(np.random.default_rng(seed).standard_normal((SIZE, SIZE)).astype(np.float32), s, mode="wrap"))      # noqa: E731
    S = lambda lo, hi, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - lo) / (hi - lo), 0, 1))      # noqa: E731
    # ---- beads of the foam: cells of uneven size
    g = 15.5                                                                                  # pixels = 2.5 mm
    gy, gx = np.mgrid[0:int(SIZE / g) + 1, 0:int(SIZE / g) + 1]
    pts = np.stack([(gx + .5 * (gy % 2)).ravel(), gy.ravel()], 1) * g + rng.normal(0, .20 * g, (gx.size, 2))
    y, x = np.mgrid[0:SIZE, 0:SIZE]
    dist, idx = cKDTree(pts).query(np.stack([x.ravel(), y.ravel()], 1), k=2, workers=-1)
    edge = (1 - S(0, 4.0, (dist[:, 1] - dist[:, 0]).reshape(SIZE, SIZE))).astype(np.float32)
    tone = rng.random(len(pts))[idx[:, 0]].reshape(SIZE, SIZE).astype(np.float32)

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
    chip = S(1.52, 1.86, wear * (1.0 + .38 * N(75, 31)) + .50 * N(6, 21) + .30 * N(1.6, 22))         # here a cluster, there none
    dirt = S(.6, 2.4, wear * 1.3 + .8 * N(26, 23) + .5 * N(5, 24))
    low = np.zeros((SIZE, SIZE), np.float32)
    for name in ("fus_low", "wing_low", "stab_low"):
        x0, y0 = SKIN[name][:2]
        low[y0:y0 + (384 if name == "wing_low" else 290 if name == "stab_low" else 190), x0:x0 + (2030 if name == "wing_low" else 668 if name == "stab_low" else 1366)] = 1

    a *= (1 - .055 * edge + .045 * (tone - .5) * 2)[..., None]
    a *= (1 + .025 * N(60, 25))[..., None]
    foam = np.array([.72, .715, .68]) * (1 - .16 * edge + .05 * tone)[..., None]
    rim = gaussian_filter(chip, 2.2)                                                           # the paint ends in a step: its shadow lies on the bare foam
    a = a * (1 - chip[..., None]) + foam * chip[..., None]
    a *= (1 - .55 * chip * (1 - rim) * 2)[..., None].clip(.4, 1)
    a *= (1 - .55 * seam)[..., None]
    a = a * (1 - .16 * tape[..., None]) + .11 * tape[..., None]
    stain = np.array([.13, .15, .055])
    k = (dirt * (.10 + .26 * low))[..., None]
    a = a * (1 - k) + stain * k
    rough = .84 + .06 * edge + .10 * chip + .08 * dirt - .45 * tape + .03 * N(9, 26)
    srgb = np.where(a <= .0031308, a * 12.92, 1.055 * np.clip(a, 1e-6, 1) ** (1 / 2.4) - .055)
    Image.fromarray((np.clip(np.dstack([srgb, rough]), 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_Skin.png"))
    h = -.62 * gaussian_filter(edge, .8) - 2.2 * gaussian_filter(seam, .8) - 3.0 * gaussian_filter(chip, .8) + .8 * gaussian_filter(tape, .7) - 3.0 * S(1.9, 3.2, N(13, 27)) + .03 * N(1.2, 28) - .25 * N(45, 29)
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .11, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .11
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    Image.fromarray((n * 127.5 + 127.5).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_Skin_N.png"))

    # ---- propeller while it turns: two smeared blades, orange with bright tips, dark hub
    m = 512
    y, x = (np.mgrid[0:m, 0:m] + .5) / m * 2 - 1
    r, t = np.hypot(x, y), np.arctan2(y, x)
    blade = np.exp(-(((t % math.pi) - math.pi / 2) / .10) ** 2) + .5 * np.exp(-(((t % math.pi) - math.pi / 2 - .34) / .16) ** 2)
    w = np.clip(np.sin(np.clip(r * .85 + .12, 0, 1) * math.pi), 0, 1)
    al = (.012 + .075 * blade * w + .060 * np.exp(-((r - .945) / .016) ** 2) + .10 * S(.34, .12, r)) * S(1.0, .97, r) * S(.05, .12, r)      # hardly there: thin streaks, denser at the hub, a fine ring
    c = np.array([.40, .385, .36]) * np.ones((m, m, 1))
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
    marks = gaussian_filter(np.asarray(mark, np.float32) / 255, 1.0)
    pins = np.zeros((bh, bw), np.float32)
    for x0, y0, r0 in ((150, 64, 21), (720, 64, 15), (170, 192, 21), (560, 192, 17), (800, 192, 12)):
        q_ = np.hypot(u * bw - x0, v * bh - y0)
        pins += np.exp(-((q_ - r0) / 2.0) ** 2) - .5 * (q_ < r0 - 2)
    flow = gaussian_filter(np.random.default_rng(3).standard_normal((bh, bw)).astype(np.float32), (2.2, 70), mode="wrap")
    flow /= flow.std()
    ridge = np.exp(-((chord - .93) / .035) ** 2)
    hb = 1.5 * marks + 1.1 * pins + 1.3 * ridge + .10 * flow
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
            if z < low + .003 and 0 <= a < n and 0 <= b < n:
                touch[int(b), int(a)] = 1
    dark, near = np.asarray(pic, float) / 255, gaussian_filter(touch, 7)
    out = np.dstack([gaussian_filter(dark, 3.5), near / near.max(), gaussian_filter(dark, 26)])
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, "T_Mp_Shadow.png"))
    print("shadow of", len(tris), "triangles")


if __name__ == "__main__":
    import sys
    shadow() if "--shadow" in sys.argv else main()
