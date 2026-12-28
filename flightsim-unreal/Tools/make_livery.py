"""Paint of the Cessna: one texture set for everything that is painted (layout: cessna_shape.REGION).

    python Tools/make_livery.py   ->  Tools/out/cessna/T_Cessna_Livery.png (colour), _N (normal, DirectX), _ORM (occlusion, roughness, metal)

White with a navy band and a red pinstripe, registration N172SS; seams, rivets, beaded control surfaces, screws, doors and
hatches as relief; oil and exhaust streaks, dust, insects on the leading edges and chipped paint in moderation.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

import cessna_shape as S

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "cessna")
os.makedirs(OUT, exist_ok=True)
N = S.TEX
rng = np.random.default_rng(172)
WHITE = np.array([0.63, 0.63, 0.617])     # aircraft white; brighter paint is clipped in the sun, and no highlight shows on it
NAVY = np.array([0.020, 0.038, 0.125])
RED = np.array([0.52, 0.030, 0.028])
SS = 2      # drawing in double size, for smooth edges

col = np.ones((N, N, 3), np.float32) * WHITE.astype(np.float32)
hgt = np.zeros((N, N), np.float32)       # relief in mm
rough = np.full((N, N), 0.25, np.float32)
metal = np.zeros((N, N), np.float32)
occ = np.ones((N, N), np.float32)


def noise(h, w, scale, seed, stretch=(1, 1)):
    r = np.random.default_rng(seed)
    a = gaussian_filter(r.standard_normal((h, w)).astype(np.float32), (scale * stretch[0], scale * stretch[1]), mode="wrap")
    return a / (a.std() + 1e-9)


def soft(t):
    """0..1 without a kink: the beads of the control surfaces run out, an abrupt end shows as spikes in the reflection"""
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


class R:
    """one region, drawn in metres"""

    def __init__(self, name):
        self.c, self.r, self.w, self.h = S.REGION[name]
        self.l, self.rr, self.t, self.b = S.FRAME[name]
        self.name = name
        self.px = self.w / abs(self.rr - self.l)      # pixels per metre
        a = self.l + (np.arange(self.w) + 0.5) / self.w * (self.rr - self.l)
        b = self.t + (np.arange(self.h) + 0.5) / self.h * (self.b - self.t)
        self.A, self.B = np.meshgrid(a.astype(np.float32), b.astype(np.float32))
        s = (slice(self.r, self.r + self.h), slice(self.c, self.c + self.w))
        self.col, self.hgt, self.rough, self.metal, self.occ = col[s], hgt[s], rough[s], metal[s], occ[s]
        self.dirt = np.zeros((self.h, self.w), np.float32)
        self.chip = np.zeros((self.h, self.w), np.float32)

    def p(self, a, b):
        return ((a - self.l) / (self.rr - self.l) * self.w * SS, (b - self.t) / (self.b - self.t) * self.h * SS)

    def mask(self, fn):
        im = Image.new("L", (self.w * SS, self.h * SS), 0)
        fn(ImageDraw.Draw(im))
        return np.asarray(im.resize((self.w, self.h), Image.BOX), np.float32) / 255

    def paint(self, m, colour):
        self.col[:] = self.col * (1 - m[..., None]) + np.asarray(colour, np.float32) * m[..., None]

    def seam(self, pts, width=0.004, depth=0.9, closed=False):
        """gap between two skins"""
        q = [self.p(*p) for p in pts] + ([self.p(*pts[0])] if closed else [])
        m = self.mask(lambda d: d.line(q, fill=255, width=max(2, round(width * self.px * SS)), joint="curve"))
        self.hgt -= m * depth
        self.occ *= 1 - 0.55 * m
        self.paint(m * 0.62, (0.16, 0.16, 0.165))
        self.dirt += gaussian_filter(m, 3) * 0.8

    def lap(self, pts, width=0.016, depth=0.60):
        """overlapping skins: a small step, no dark gap"""
        q = [self.p(*p) for p in pts]
        m = self.mask(lambda d: d.line(q, fill=255, width=max(2, round(width * self.px * SS))))
        self.hgt += gaussian_filter(m, 0.8) * depth
        self.occ *= 1 - 0.10 * gaussian_filter(m, 1.5)
        edge = self.mask(lambda d: d.line(q, fill=255, width=max(2, round(0.0045 * self.px * SS))))
        self.paint(edge * 0.42, (0.20, 0.20, 0.20))
        self.dirt += gaussian_filter(m, 2.5) * 0.35

    def rivets(self, pts, pitch=0.030, r=0.0042, high=0.85, screw=False):
        at = []
        for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
            ln = math.hypot(a1 - a0, b1 - b0)
            n = max(1, int(ln / pitch))
            at += [(a0 + (a1 - a0) * k / n, b0 + (b1 - b0) * k / n) for k in range(n)]
        rr = max(r * self.px, 1.0) * SS

        def fn(d):
            for a, b in at:
                x, y = self.p(a, b)
                d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=255)
        m = self.mask(fn)
        if screw:
            self.hgt -= m * 0.35
            self.metal[:] = np.maximum(self.metal, m * 0.7)
            self.paint(m * 0.7, (0.42, 0.42, 0.43))
        else:
            self.hgt += gaussian_filter(m, 0.6) * high
            self.paint(m * 0.30, (0.36, 0.36, 0.36))
            # grime along the row: keeps it readable from the chase camera, where single rivets are smaller than a pixel
            q = [self.p(*x) for x in pts]
            row = self.mask(lambda d: d.line(q, fill=255, width=max(2, round(0.011 * self.px * SS))))
            self.paint(gaussian_filter(row, 1.6) * 0.13, (0.24, 0.235, 0.22))
        self.occ *= 1 - 0.40 * np.clip(gaussian_filter(m, 1.6) * 1.6 - m, 0, 1)
        self.dirt += gaussian_filter(m, 2.0) * 0.30

    def quilt(self, a, la, b, lb, amp, seed):
        """sheet metal between ribs and spars: every field bulges or sinks a little, is drawn in along the rivets and has its own gloss.
        a, b: coordinate of every pixel, la, lb: where the ribs and spars are"""
        amp = amp * 1.45
        rg = np.random.default_rng(seed)
        la, lb = np.sort(np.asarray(la, np.float32)), np.sort(np.asarray(lb, np.float32))
        i, k = np.clip(np.searchsorted(la, a) - 1, 0, len(la) - 2), np.clip(np.searchsorted(lb, b) - 1, 0, len(lb) - 2)
        u = np.clip((a - la[i]) / (la[i + 1] - la[i]), 0, 1)
        v = np.clip((b - lb[k]) / (lb[k + 1] - lb[k]), 0, 1)
        n = (len(la), len(lb))
        size = rg.normal(0, 0.55, n) + np.where(rg.random(n) < 0.5, -0.75, 0.75)
        skew = rg.uniform(-0.35, 0.35, n)[i, k]
        self.hgt += amp * size[i, k] * np.sin(np.pi * u) * np.sin(np.pi * np.clip(v + skew * v * (1 - v), 0, 1))
        self.hgt += amp * 0.45 * (np.minimum(np.minimum(u, 1 - u) * 5, 1) ** 0.7) * (np.minimum(np.minimum(v, 1 - v) * 5, 1) ** 0.7)
        self.hgt += amp * 0.22 * noise(self.h, self.w, 26, seed + 7)
        self.rough += rg.normal(0, 0.035, n)[i, k]
        self.col *= (1 + rg.normal(-0.012, 0.020, n)[i, k])[..., None]

    def poly(self, pts):
        return self.mask(lambda d: d.polygon([self.p(*p) for p in pts], fill=255))

    def text(self, s, a, b, high, colour, font="arialbd.ttf"):
        """text whose lower left corner as seen is at (a, b), letters `high` metres high"""
        f = ImageFont.truetype(font, int(high * self.h / abs(self.b - self.t) * SS / 0.72))
        x, y = self.p(a, b)
        self.paint(self.mask(lambda d: d.text((x, y), s, fill=255, font=f, anchor="ls")), colour)

    def weather(self, seed, amount=1.0, along=0, calm=1.0):
        """dust in the corners, faint streaks along the air flow, uneven gloss"""
        h, w = self.h, self.w
        st = (0.12, 5.0) if along == 0 else (5.0, 0.12)
        big = noise(h, w, 60, seed)
        fine = noise(h, w, 6, seed + 1, st)
        streaks = gaussian_filter(self.dirt, (0.8, 26) if along == 0 else (26, 0.8)) * 2.2
        d = np.clip(self.dirt * 0.55 + streaks * np.clip(0.5 + 0.5 * fine, 0, 1.5) + 0.022 * np.clip(big + fine * 0.35, 0, 3), 0, 1) * amount
        d, big, fine = d * calm, big * calm, fine * calm
        self.col *= (1 - d[..., None] * np.array([0.42, 0.47, 0.56], np.float32))
        self.rough += 0.030 * big + 0.007 * fine + d * 0.35
        c = np.clip(self.chip, 0, 1)
        self.paint(c, (0.56, 0.57, 0.58))
        self.metal[:] = np.maximum(self.metal, c * 0.85)
        self.hgt -= c * 0.25


def chips(r, where, seed, dens=0.5):
    """chipped paint where `where` is high"""
    n = noise(r.h, r.w, 1.3, seed) + 0.8 * noise(r.h, r.w, 5, seed + 1)
    r.chip += ((n > 4.6 - 1.9 * dens * where) & (where > 0.05)).astype(np.float32)


def band_z(x):
    """middle of the navy band and its half height along the fuselage"""
    t = np.clip((2.3 - x) / 8.0, 0, 1)
    z = -0.09 + 0.43 * t ** 1.55
    return z, 0.105 * (1 - 0.62 * t)


def side(name):
    r = R(name)
    x, z = r.A, r.B
    zc, hw = band_z(x)
    aa = 1.2 / r.px
    step = lambda v: np.clip(v / aa + 0.5, 0, 1)       # noqa: E731
    sweep = 1.93 - (z - zc) * 1.6                        # slanted front end
    r.paint(step(hw - np.abs(z - zc)) * step(sweep - x), NAVY)
    r.paint(step(0.0165 - np.abs(z - zc - hw - 0.040)) * step(sweep + 0.03 - x), RED)
    r.paint(step(0.0165 - np.abs(z - zc + hw + 0.040)) * step(sweep - 0.05 - x) * step(x + 1.2), RED * 0.0 + NAVY)
    # cowling: split line, firewall seam, quarter turn fasteners
    # (the joints themselves are part of the mesh)
    r.rivets([(2.10, -0.105), (1.36, -0.105)], 0.125, 0.0060, screw=True)
    r.rivets([(1.335, 0.55), (1.335, -0.52)], 0.115, 0.0075, screw=True)
    bot, top_ = (np.interp(x[0], [q[0] for q in S.FUS][::-1], [q[c] for q in S.FUS][::-1]) for c in (3, 2))
    r.quilt(x, (-5.6, -5.3, -4.8, -4.45, -4.15, -3.8, -3.45, -3.1, -2.75, -2.4, -2.08, -1.62, -1.02, -0.43, 0.86, 1.30, 2.4), (z - bot) / (top_ - bot), (-0.2, 0.0, 0.30, 0.72, 1.0, 1.2), 2.2, 300 + len(name))
    # skins: frames with a double row of rivets, stringers with a single one
    for fx in (0.86, -1.02, -1.62, -2.08, -2.75, -3.45, -4.15, -4.80, -5.30):
        w, top, bot, *_ = S.section(fx)
        r.lap([(fx, top), (fx, bot)])
        for dx in (-0.012, 0.012):
            r.rivets([(fx + dx, top), (fx + dx, bot)])
    for f in (0.30, 0.72):
        pts = [(xx, S.section(xx)[2] + (S.section(xx)[1] - S.section(xx)[2]) * f) for xx in np.linspace(-2.08, -5.4, 24)]
        r.rivets(pts, 0.032)
    # stringers and frames between them: smaller rivets, closer together
    for f in (0.15, 0.44, 0.58, 0.86):
        r.rivets([(xx, S.section(xx)[2] + (S.section(xx)[1] - S.section(xx)[2]) * f) for xx in np.linspace(-1.62, -5.3, 24)], 0.024, 0.0032, 0.55)
    for fx in (-2.40, -3.10, -3.80, -4.45):
        r.rivets([(fx, S.section(fx)[1]), (fx, S.section(fx)[2])], 0.024, 0.0032, 0.55)
    r.lap([(0.84, -0.475), (-1.02, -0.465), (-2.08, -0.33)])
    r.rivets([(1.26, -0.475), (0.84, -0.475), (-1.02, -0.462), (-2.08, -0.325)], 0.028)
    r.rivets([(1.26, 0.44), (0.86, 0.44)], 0.028)
    r.rivets([(-0.47, 0.445), (-1.38, 0.445), (-2.05, 0.43)], 0.028)
    r.rivets([(0.45, 0.965), (-1.10, 0.955)], 0.028)
    r.seam(S.rounded(S.DOOR, 0.06), 0.006, 1.6, closed=True)
    # door handle recess, lock, hinges
    hx = -0.27
    m = r.poly(S.rounded([(hx - 0.075, 0.205), (hx + 0.075, 0.205), (hx + 0.075, 0.150), (hx - 0.075, 0.150)], 0.02))
    r.hgt -= gaussian_filter(m, 1.0) * 1.8
    r.paint(m * 0.30, (0.15, 0.15, 0.15))
    for hz in (0.33, -0.20):
        m = r.poly([(0.815, hz + 0.035), (0.785, hz + 0.035), (0.785, hz - 0.035), (0.815, hz - 0.035)])
        r.hgt += gaussian_filter(m, 0.8) * 1.4
    if name == "left":
        r.seam(S.rounded([(-1.10, 0.33), (-1.55, 0.33), (-1.55, -0.18), (-1.10, -0.18)], 0.05), 0.005, 1.4, closed=True)     # baggage door
        r.rivets([(1.00, -0.18), (1.01, -0.18)], 0.01, 0.010, screw=True)                                                      # static port
    # cooling air outlet edge and the soot of the exhaust below it
    soot = np.exp(-((z + 0.53) / 0.07) ** 2) * np.clip((1.25 - x) / 0.25, 0, 1) * np.clip((x + 1.9) / 2.6, 0, 1)
    r.dirt += soot * (0.95 if name == "right" else 0.45)
    oil = np.exp(-((z + 0.30) / 0.10) ** 2) * np.clip((1.31 - x) / 0.05, 0, 1) * np.clip((x + 0.2) / 1.5, 0, 1)
    r.dirt += oil * 0.22 * np.clip(noise(r.h, r.w, 4, 31, (0.35, 8)), 0, 2)
    # spray from the wheels low on the rear fuselage
    r.dirt += np.clip((-0.18 - z) / 0.45, 0, 1) * np.clip((-0.4 - x) / 0.5, 0, 1) * 0.15 * np.clip(0.7 + 0.5 * noise(r.h, r.w, 3, 33), 0, 2)
    left_edge = -2.06 if name == "left" else -3.28
    _z, _h = band_z(np.float32(-3.2))
    r.text("N172SS", left_edge, float(_z + _h) + 0.072, 0.195, NAVY)
    r.text("Skyhawk", 0.36 if name == "left" else -0.30, 0.300, 0.084, NAVY, "georgiaz.ttf")
    r.text("100LL / 100 MIN. GRADE AVIATION GASOLINE", 0.33 if name == "left" else -0.32, 0.985, 0.010, (0.1, 0.1, 0.1), "arial.ttf")
    chips(r, np.clip((x - 1.9) / 0.4, 0, 1) * 0.8 + np.exp(-((x - 1.30) / 0.03) ** 2) * 0.7 + np.exp(-((x - 0.78) / 0.04) ** 2) * np.exp(-((z + 0.3) / 0.15) ** 2), 40 + len(name))
    calm = np.clip((2.08 - x) / 0.25, 0, 1)             # round the edge of the nose it would show drawn out
    r.dirt *= calm
    r.weather(50 + len(name), 0.6, calm=calm)


def top():
    r = R("top")
    x, y = r.A, r.B
    r.quilt(x, (-5.6, -4.8, -4.15, -3.45, -2.75, -2.08, -1.6, -1.05, -0.8, -0.35, 0.1, 0.45, 1.13, 1.30, 2.4), y, (-0.7, -0.37, 0.0, 0.37, 0.7), 1.8, 320)
    r.rivets([(1.335, 0.5), (1.335, -0.5)], 0.115, 0.0075, screw=True)
    r.seam(S.rounded([(1.86, -0.12), (1.66, -0.12), (1.66, -0.32), (1.86, -0.32)], 0.025), 0.005, 1.2, closed=True)      # oil filler door
    r.rivets([(1.70, -0.15), (1.83, -0.15)], 0.13, 0.008, screw=True)
    for yy in (0.17, -0.37):
        r.rivets([(2.08, yy), (1.36, yy)], 0.030)
    for fx in (1.13, -2.08, -2.75, -3.45, -4.15, -4.80):
        r.lap([(fx, 0.6), (fx, -0.6)])
        for dx in (-0.012, 0.012):
            r.rivets([(fx + dx, 0.6), (fx + dx, -0.6)])
    r.rivets([(0.45, 0.0), (-1.05, 0.0)], 0.03)
    for fx in (0.1, -0.35, -0.8):
        r.rivets([(fx, 0.55), (fx, -0.55)], 0.03)
    chips(r, np.clip((x - 1.95) / 0.35, 0, 1) * 0.8, 60)
    r.dirt += np.clip((x - 1.1) / 1.2, 0, 1) * 0.05
    r.weather(61, 1.1)


def bottom():
    r = R("bottom")
    x, y = r.A, r.B
    r.quilt(x, (-5.6, -4.8, -4.15, -3.45, -2.75, -2.08, -1.62, -1.02, -0.45, 0.1, 0.86, 1.30, 2.4), y, (-0.7, -0.3, 0.0, 0.3, 0.7), 2.2, 330)
    for fx in (1.30, 0.86, 0.1, -0.45, -1.02, -1.62, -2.08, -2.75, -3.45, -4.15, -4.80):
        r.lap([(fx, 0.6), (fx, -0.6)])
        r.rivets([(fx, 0.6), (fx, -0.6)], 0.03)
    for yy in (0.3, 0.0, -0.3):
        r.rivets([(1.25, yy), (-2.0, yy)], 0.03)
    soot = np.exp(-((y + 0.20) / (0.06 + 0.03 * np.clip(1.4 - x, 0, 4))) ** 2) * np.clip((1.35 - x) / 0.1, 0, 1) * np.clip((x + 2.6) / 3.2, 0, 1)
    r.dirt += soot * 1.9
    r.dirt += 0.12 * np.clip(noise(r.h, r.w, 5, 70, (0.4, 7)), 0, 2) * np.clip((1.3 - x), 0, 1)
    r.col *= np.array([0.93, 0.94, 0.97], np.float32)
    r.weather(71, 1.1)


def wing(name):
    """a = span, b = x (forward up). Both wings use the same picture."""
    r = R(name)
    y, x = r.A, r.B
    t = np.clip((y - 2.55) / 2.95, 0, 1)
    le, ch = 0.62 - 0.05 * t, 1.63 - 0.51 * t
    fx = (le - x) / ch
    L = lambda yy, f: (yy, S.wing_station(yy)[0] - f * S.wing_station(yy)[1])      # noqa: E731
    upper = name == "wingtop"
    r.quilt(y, [0.2] + list(np.arange(0.55, 5.4, 0.305)) + [5.7], fx, (-0.05, 0.045, 0.27, 0.45, 0.62, 0.74, 1.05), 2.6 if upper else 2.2, 340 + upper)
    # ribs, spars, skin joints
    for yy in np.arange(0.55, 5.4, 0.305):
        r.rivets([L(yy, 0.05), L(yy, 0.73)], 0.032, 0.0030, 0.5)
    for f in (0.045, 0.27, 0.62, 0.72):
        r.rivets([L(0.42, f), L(2.55, f), L(5.45, f)], 0.030, 0.0030, 0.5)
    for f in (0.285,):
        r.lap([L(0.42, f), L(2.55, f), L(5.45, f)])
    for yy in (0.62, 2.55, 3.15, 4.4):
        r.lap([L(yy, 0.0), L(yy, 0.735)])
    r.seam([L(0.60, 0.74), L(2.55, 0.74), L(5.2, 0.74)], 0.005, 1.2)
    r.seam([L(5.2, 0.0), L(5.2, 1.0)], 0.005, 0.9)
    r.rivets([L(5.225, 0.02), L(5.225, 0.98)], 0.05, 0.004, screw=True)
    # beaded skins of flaps and ailerons
    bead = np.exp(-(((y / 0.038) % 1.0 - 0.5) / 0.17) ** 2)
    zone = soft((fx - 0.775) / 0.055) * soft((0.992 - fx) / 0.040) * ((y > 0.66) & (y < 5.16))
    zone = zone * np.clip(np.abs(y - 3.15) / 0.02 - 1.5, 0, 1)
    r.hgt += bead * zone * 0.75
    r.occ *= 1 - 0.10 * (1 - bead) * zone
    # the gap in front of flap and aileron: the nose of the surface lies in the dark under the lip of the wing
    gap = np.clip((0.7525 - fx) / 0.002 + 0.5, 0, 1) * (fx > 0.7395) * (y > 0.60) * (y < 5.20)
    r.paint(gap * 0.92, (0.035, 0.035, 0.037))
    r.occ *= 1 - 0.6 * gap
    # tip colours
    aa = 1.3 / r.px
    step = lambda v: np.clip(v / aa + 0.5, 0, 1)       # noqa: E731
    r.paint(step(y - 5.20), NAVY)
    r.paint(step(0.018 - np.abs(y - 5.155)), RED)
    if upper:
        # fuel filler: cap in a recessed ring, placard
        c = L(1.75, 0.22)
        d = np.hypot(y - c[0], x - c[1])
        ring_ = np.clip(1.5 - np.abs(d - 0.052) * r.px, 0, 1)
        r.hgt -= ring_ * 1.2
        r.paint(np.clip((0.046 - d) * r.px, 0, 1) * 0.9, (0.50, 0.51, 0.52))
        r.metal[:] = np.maximum(r.metal, np.clip((0.046 - d) * r.px, 0, 1) * 0.8)
        r.paint(np.clip(1 - np.abs(d - 0.075) * r.px / 2.0, 0, 1), RED)
        r.dirt += np.clip(1 - d / 0.2, 0, 1) * 0.25
        # spilt fuel that dried on its way back, dirty hands and hoses round the cap
        run = np.clip((c[1] - x) / 0.06, 0, 1) * np.clip(1 - (c[1] - x) / 1.05, 0, 1)
        for off, wide, k_ in ((0.0, 0.040, 0.70), (0.055, 0.018, 0.60), (-0.040, 0.014, 0.55), (0.095, 0.010, 0.35)):
            bend = off * (1 + 0.5 * (c[1] - x)) + 0.010 * np.sin((x + off) * 9)
            r.paint(np.exp(-((y - c[0] - bend) / wide) ** 2) * run * k_, (0.40, 0.375, 0.29))
        r.rough += np.exp(-((y - c[0]) / 0.07) ** 2) * run * 0.16
        # anti-slip strip beside the cap, for the one who refuels: black grit, worn grey in the middle
        x0_ = S.wing_station(1.3)[0] - 0.10
        m = r.poly(S.rounded([(1.16, x0_), (1.46, x0_), (1.46, x0_ - 0.52), (1.16, x0_ - 0.52)], 0.03))
        grit = noise(r.h, r.w, 0.8, 87)
        worn = np.clip(0.35 + 0.35 * noise(r.h, r.w, 22, 88), 0, 0.75) * np.exp(-((y - 1.31) / 0.10) ** 2)
        r.paint(m * 0.94, (0.045, 0.045, 0.047))
        r.paint(m * worn * 0.35, (0.30, 0.30, 0.295))
        r.hgt += m * (0.5 + 0.22 * grit)
        r.rough += m * 0.5
        # exhaust and engine oil that the propeller blast carries over the inner wing
        r.dirt += np.exp(-((y - 0.72) / 0.22) ** 2) * np.clip((fx - 0.05) / 0.5, 0, 1) * 0.10 * np.clip(0.8 + 0.6 * noise(r.h, r.w, 4, 89, (7, 0.4)), 0, 2)
        # (no print here: both wings share the picture, on the left one it would be mirrored)
    else:
        for yy in (0.95, 1.75, 2.35, 3.45, 4.25, 4.95):          # inspection covers
            c = L(yy, 0.47)
            d = np.hypot(y - c[0], x - c[1])
            r.hgt += np.clip((0.062 - d) * r.px, 0, 1) * 0.6
            r.occ *= 1 - 0.3 * np.clip(1.5 - np.abs(d - 0.062) * r.px, 0, 1)
            r.dirt += np.clip(1 - np.abs(d - 0.062) / 0.015, 0, 1) * 0.3
    # insects and wear on the leading edge
    edge = np.clip(1 - fx / 0.045, 0, 1) * (fx > -0.02)
    bugs = (noise(r.h, r.w, 0.9, 80) > 3.05) & (edge > 0.05)
    r.paint(gaussian_filter(bugs.astype(np.float32), 0.6) * 0.75, (0.17, 0.15, 0.09))
    chips(r, edge * 0.75, 82)
    r.dirt += np.clip((fx - 0.55) / 0.5, 0, 1) * 0.06
    r.weather(84 + upper, 1.15 if upper else 0.65, along=1)


def fin():
    r = R("fin")
    x, z = r.A, r.B
    xh = lambda zz: -5.161 - (zz - 0.36) / 1.25 * 0.323                  # noqa: E731  hinge line
    le = lambda zz: -4.20 - (zz - 0.36) / 1.25 * 0.85                    # noqa: E731
    r.quilt(z, (0.2, 0.40, 0.55, 0.85, 1.15, 1.45, 1.62), (le(z) - x) / (le(z) - xh(z)), (-0.1, 0.06, 0.45, 0.98, 1.9), 2.0, 350)
    # slanted bands that continue the fuselage band
    s = z - 0.98 + (x + 4.9) * 0.55
    aa = 1.3 / r.px
    step = lambda v: np.clip(v / aa + 0.5, 0, 1)       # noqa: E731
    r.paint(step(0.115 - np.abs(s)), NAVY)
    r.paint(step(0.017 - np.abs(s - 0.158)), RED)
    r.paint(step(0.017 - np.abs(s + 0.158)), NAVY)
    r.seam([(xh(0.36), 0.36), (xh(1.61), 1.61)], 0.008, 1.4)
    for f in (0.06, 0.45, 0.93):
        r.rivets([(le(zz) + (xh(zz) - le(zz)) * f, zz) for zz in (0.40, 1.55)], 0.03)
    for zz in (0.55, 0.85, 1.15, 1.45):
        r.rivets([(le(zz) - 0.03, zz), (xh(zz) + 0.04, zz)], 0.03)
    bead = np.exp(-(((z / 0.034) % 1.0 - 0.5) / 0.17) ** 2)
    d = xh(z) - x
    zone = soft((d - 0.05) * 14) * soft((x + 5.71 - 0.12 * np.clip((1.61 - z) / 1.25, 0, 1)) * 18) * ((z > 0.42) & (z < 1.52))
    r.hgt += bead * zone * 0.5
    r.occ *= 1 - 0.10 * (1 - bead) * zone
    r.seam([(-4.9, 1.555), (-5.8, 1.555)], 0.004, 0.7)
    chips(r, np.clip(1 - (le(z) - x) / 0.03, 0, 1) * (le(z) > x) * 0.7, 90)
    r.weather(91, 0.8)


def stab(name):
    r = R(name)
    y, x = r.A, r.B
    le = lambda yy: -4.55 - (yy - 0.08) / 1.64 * 0.40                    # noqa: E731
    ch = lambda yy: 1.30 - (yy - 0.08) / 1.64 * 0.50                     # noqa: E731
    pt = lambda yy, f: (yy, le(yy) - f * ch(yy))                          # noqa: E731
    f = (le(y) - x) / ch(y)
    r.quilt(y, [0.0] + list(np.arange(0.2, 1.7, 0.29)) + [1.8], f, (-0.1, 0.05, 0.35, 0.58, 1.1), 2.0, 360 + len(name))
    for yy in np.arange(0.2, 1.7, 0.29):
        r.rivets([pt(yy, 0.04), pt(yy, 0.57)], 0.03)
    for ff in (0.05, 0.35, 0.56):
        r.rivets([pt(0.1, ff), pt(1.68, ff)], 0.03)
    r.seam([pt(0.08, 0.60), pt(1.72, 0.60)], 0.008, 1.4)
    bead = np.exp(-(((y / 0.034) % 1.0 - 0.5) / 0.17) ** 2)
    zone = soft((f - 0.67) * 11) * soft((0.985 - f) * 18) * ((y > 0.2) & (y < 1.62))
    r.hgt += bead * zone * 0.5
    r.occ *= 1 - 0.10 * (1 - bead) * zone
    r.seam([pt(0.30, 0.86), pt(0.95, 0.86)], 0.005, 1.2)                  # trim tab
    r.paint(np.clip((y - 1.60) * r.px, 0, 1), NAVY)
    if name == "stabbot":
        r.col *= np.array([0.93, 0.945, 0.975], np.float32)
    chips(r, np.clip(1 - f / 0.04, 0, 1) * (f > -0.02) * 0.7, 95)
    r.weather(96 + len(name), 1.15, along=1)


def small():
    r = R("front")
    r.dirt += 0.02
    chips(r, np.full((r.h, r.w), 0.45, np.float32), 100)
    r.weather(101, 0.15, calm=0.0)
    r = R("pant")
    x, z = r.A, r.B
    aa = 1.3 / r.px
    r.paint(np.clip((0.028 - np.abs(z - 0.02 - x * 0.06)) / aa + 0.5, 0, 1), NAVY)
    r.paint(np.clip((0.008 - np.abs(z - 0.068 - x * 0.06)) / aa + 0.5, 0, 1), RED)
    r.seam([(-0.02, 0.3), (-0.02, -0.26)], 0.005, 0.9)
    r.rivets([(0.02, 0.25), (0.02, -0.2)], 0.08, 0.006, screw=True)
    r.dirt += np.clip((-0.02 - z) / 0.2, 0, 1) * 0.55 * np.clip(0.8 + 0.5 * noise(r.h, r.w, 3, 110), 0, 2)
    chips(r, np.clip((x - 0.25) / 0.15, 0, 1), 111)
    r.weather(112)
    r = R("strut")
    r.dirt += 0.08
    r.rivets([(0.08, 0.05), (0.08, -0.06)], 0.05, 0.006, screw=True)
    r.weather(113, 0.8)
    R("white").weather(114, 0.7)
    r = R("spinner")
    r.rivets([(0.02, 0.10), (0.98, 0.10)], 0.0625, 0.008, screw=True)
    r.paint((np.abs(r.B - 0.42) < 0.05).astype(np.float32), NAVY)
    r.weather(115, 0.6)
    r = R("navy")
    r.paint(np.ones((r.h, r.w), np.float32), NAVY)


side("left")
side("right")
top()
bottom()
wing("wingtop")
wing("wingbot")
fin()
stab("stabtop")
stab("stabbot")
small()

# colours are linear here
srgb = np.where(col <= 0.0031308, col * 12.92, 1.055 * np.clip(col, 1e-6, 1) ** (1 / 2.4) - 0.055)
Image.fromarray((np.clip(srgb, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, "T_Cessna_Livery.png"))
# slope: mm per pixel (2 mm), strengthened so that rivets still show from a few metres
k = 0.42
dx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * k
dy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * k
n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
n /= np.linalg.norm(n, axis=-1, keepdims=True)
# half a step of random error: the waviness of the sheets is only a few of the 256 steps and would show as terraces
Image.fromarray(np.clip(n * 127.5 + 127.5 + rng.random(n.shape), 0, 255).astype(np.uint8)).save(os.path.join(OUT, "T_Cessna_Livery_N.png"))
orm = np.stack([occ, np.clip(rough, 0.12, 0.9), np.clip(metal, 0, 1)], -1)
Image.fromarray((np.clip(orm, 0, 1) * 255).astype(np.uint8)).resize((2048, 2048), Image.BOX).save(os.path.join(OUT, "T_Cessna_Livery_ORM.png"))
print("LIVERY_DONE")
