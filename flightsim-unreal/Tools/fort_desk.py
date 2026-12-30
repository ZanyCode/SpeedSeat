"""What stands at eye level in the rooms of Isla Tormenta: consoles, tape machine, the commander and his chair, flowers, chess men, switchgear. Built with fortkit.FK."""
import math

from mathutils import Vector

from fortkit import Glow, St
from fort_seat import bolt, surface


def S(sl, *c):
    return St(sl, c, dirt=False)


STEEL, IRON, RUB, WHT = S("f_bare", 0.62, 0.63, 0.61), S("smooth", 0.15, 0.16, 0.16), S("smooth", 0.03, 0.03, 0.03), S("smooth", 0.62, 0.61, 0.56)
PANEL, CASE, TRIM = S("f_steel", 0.115, 0.125, 0.115), S("f_bare", 0.20, 0.25, 0.20), S("f_steel", 0.075, 0.095, 0.080)
KEY, KEY2, RED, YEL, GRN = S("smooth", 0.50, 0.49, 0.43), S("smooth", 0.17, 0.18, 0.17), S("smooth", 0.45, 0.045, 0.03), S("smooth", 0.60, 0.36, 0.03), S("smooth", 0.08, 0.26, 0.10)
LIT = (Glow((1.0, 0.20, 0.10), 1.6), Glow((0.25, 1.0, 0.35), 1.3), Glow((1.0, 0.66, 0.15), 1.5))


class Face:
    """flat place in the room: c, unit vectors to the right and up as the viewer sees it; at(u, v, h) = h metres out of it"""
    def __init__(self, c, r, u):
        self.c, self.r, self.u = Vector(c), Vector(r).normalized(), Vector(u).normalized()
        self.n = self.r.cross(self.u)

    def at(self, u, v, h=0.0):
        return self.c + self.r * u + self.u * v + self.n * h

    def ring(self, P, h):
        return [self.at(u, v, h) for u, v in P]


def rrect(w, h, r, n=2, c=(0, 0)):
    """rectangle with round corners, anticlockwise"""
    return [(c[0] + sx * (w / 2 - r) + r * math.cos(a), c[1] + sy * (h / 2 - r) + r * math.sin(a))
            for sx, sy, a0 in ((1, -1, -math.pi / 2), (1, 1, 0), (-1, 1, math.pi / 2), (-1, -1, math.pi)) for a in [a0 + math.pi / 2 * i / n for i in range(n + 1)]]


def circle(r, n, c=(0, 0), a0=0.0):
    return [(c[0] + r * math.cos(a0 + 2 * math.pi * i / n), c[1] + r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)]


def bezel(k, F, c, w, h, b, d, st, r=0.02):
    """raised frame round a screen or a panel, w x h is what stays free"""
    e = min(b, d) * 0.35
    k.loft([F.ring(rrect(w + 2 * b, h + 2 * b, r + b, 2, c), 0.0), F.ring(rrect(w + 2 * b, h + 2 * b, r + b, 2, c), d - e), F.ring(rrect(w + 2 * b - 2 * e, h + 2 * b - 2 * e, r + b - e, 2, c), d),
            F.ring(rrect(w + 2 * e, h + 2 * e, r + e, 2, c), d), F.ring(rrect(w, h, r, 2, c), d - e), F.ring(rrect(w, h, r, 2, c), -0.004)], st, smooth=False, ends=(False, False))


def plate(k, F, c, w, h, d, st, r=0.012):
    e = min(0.006, d * 0.5)
    k.loft([F.ring(rrect(w, h, r, 2, c), 0.0), F.ring(rrect(w, h, r, 2, c), d - e), F.ring(rrect(w - 2 * e, h - 2 * e, r, 2, c), d)], st, smooth=False, ends=(False, True))


def cap(k, F, c, w, h, d, st, t=0.72, base=0.0):
    """key: a block that gets narrower towards the top"""
    a, b = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], [(-w / 2 * t, -h / 2 * t + h * 0.04), (w / 2 * t, -h / 2 * t + h * 0.04), (w / 2 * t, h / 2 * t + h * 0.04), (-w / 2 * t, h / 2 * t + h * 0.04)]
    A, B = [F.at(c[0] + x, c[1] + y, base) for x, y in a], [F.at(c[0] + x, c[1] + y, base + d) for x, y in b]
    for i in range(4):
        j = (i + 1) % 4
        k.poly([A[i], A[j], B[j], B[i]], st)
    k.poly(B, st)


def knob(k, F, c, r, h, st, n=12, base=0.0, mark=True):
    k.loft([F.ring(circle(r * 1.12, n, c), base), F.ring(circle(r, n, c), base + h * 0.25), F.ring(circle(r * 0.90, n, c), base + h * 0.92), F.ring(circle(r * 0.78, n, c), base + h)], st, smooth=False, ends=(False, True))
    if mark:
        a = c[0] * 47 + c[1] * 31
        k.beam(F.at(c[0], c[1], base + h + 0.001), F.at(c[0] + r * 0.75 * math.cos(a), c[1] + r * 0.75 * math.sin(a), base + h + 0.001), r * 0.16, 0.003, WHT, up=F.n)


def keyboard(k, F, c):
    plate(k, F, c, 0.50, 0.205, 0.018, TRIM)
    for r in range(5):
        n = (15, 14, 13, 12, 0)[r]
        y = c[1] + 0.076 - r * 0.036
        for i in range(n):
            x = c[0] + (i - (n - 1) / 2) * 0.0315
            st = RED if (r, i) == (0, 0) else YEL if r == 0 and i > 11 else KEY2 if i in (0, n - 1) or r == 0 else KEY
            cap(k, F, (x, y), 0.028, 0.031, 0.013, st, base=0.018)
    for x, w, st in ((-0.17, 0.045, KEY2), (0.0, 0.24, KEY), (0.17, 0.045, KEY2)):
        cap(k, F, (c[0] + x, c[1] - 0.068), w, 0.029, 0.012, st, 0.86, 0.018)


def switches(k, F, c, seed=0):
    plate(k, F, c, 0.56, 0.22, 0.008, PANEL)
    for i in range(9):
        x = c[0] - 0.24 + i * 0.060
        for r, y in enumerate((0.012, -0.072)):
            q = (i * 5 + r * 3 + seed) % 7
            k.loft([F.ring(circle(0.012, 8, (x, c[1] + y)), 0.008), F.ring(circle(0.009, 8, (x, c[1] + y)), 0.017)], STEEL, smooth=False, ends=(False, True))
            k.beam(F.at(x, c[1] + y, 0.014), F.at(x, c[1] + y + (0.013 if q % 2 else -0.013), 0.046), 0.008, 0.007, STEEL, up=F.r)
        on = (i * 3 + seed) % 5
        k.loft([F.ring(circle(0.013, 8, (x, c[1] + 0.074)), 0.008), F.ring(circle(0.011, 8, (x, c[1] + 0.074)), 0.018), F.ring(circle(0.005, 8, (x, c[1] + 0.074)), 0.022)], LIT[(i + seed) % 3] if on < 3 else S("smooth", 0.16, 0.05, 0.035), ends=(False, True))


def knobs(k, F, c, seed=0):
    plate(k, F, c, 0.56, 0.22, 0.008, PANEL)
    for i, r in enumerate((0.034, 0.024, 0.024)):
        q = (c[0] - 0.215 + i * 0.082, c[1] + 0.03)
        for j in range(9):                                                                 # scale round the knob
            a = math.radians(-40 + 32.5 * j)
            k.beam(F.at(q[0] + r * 1.3 * math.cos(a), q[1] + r * 1.3 * math.sin(a), 0.0085), F.at(q[0] + r * 1.52 * math.cos(a), q[1] + r * 1.52 * math.sin(a), 0.0085), 0.0025, 0.002, WHT, up=F.n)
        knob(k, F, q, r, 0.026, RUB, 14, 0.008)
    for i in range(5):                                                                    # faders
        x = c[0] + 0.045 + i * 0.047
        k.poly(F.ring([(x - 0.003, c[1] - 0.085), (x + 0.003, c[1] - 0.085), (x + 0.003, c[1] + 0.085), (x - 0.003, c[1] + 0.085)], 0.0085), RUB)
        cap(k, F, (x, c[1] - 0.05 + 0.10 * ((i * 0.618 + seed * 0.37) % 1)), 0.026, 0.040, 0.020, (KEY, RED, KEY, YEL, KEY)[i], 0.8, 0.008)
    for i in range(6):
        cap(k, F, (c[0] - 0.225 + i * 0.038, c[1] - 0.07), 0.030, 0.026, 0.012, (GRN, KEY2, KEY2, YEL, KEY2, RED)[(i + seed) % 6], 0.8, 0.008)


def phone(k, F, c):
    """telephone with a handset and a coiled cord, and the red button that nobody may touch"""
    plate(k, F, c, 0.56, 0.22, 0.008, PANEL)
    q = (c[0] - 0.13, c[1])
    k.loft([F.ring(rrect(0.24, 0.19, 0.02, 2, q), 0.008), F.ring(rrect(0.23, 0.18, 0.02, 2, q), 0.045), F.ring(rrect(0.20, 0.15, 0.015, 2, q), 0.052)], RUB, smooth=False, ends=(False, True))
    for i in range(12):
        cap(k, F, (q[0] + 0.02 + (i % 3) * 0.030, q[1] + 0.045 - (i // 3) * 0.030), 0.022, 0.022, 0.008, KEY, 0.85, 0.052)
    x = q[0] - 0.065                                                                      # handset across the cradle
    el = lambda y, h, a, b: [F.at(x + a * math.cos(t), y, h + b * math.sin(t)) for t in [2 * math.pi * i / 10 for i in range(10)]][::-1]      # noqa: E731
    H = [(-0.100, 0.072, 0.020, 0.014), (-0.098, 0.074, 0.027, 0.020), (-0.066, 0.076, 0.027, 0.020), (-0.050, 0.092, 0.016, 0.012), (0.0, 0.098, 0.014, 0.011), (0.050, 0.092, 0.016, 0.012), (0.066, 0.076, 0.027, 0.020), (0.098, 0.074, 0.027, 0.020), (0.100, 0.072, 0.020, 0.014)]
    k.loft([el(q[1] + y, h, a, b) for y, h, a, b in H], S("smooth", 0.055, 0.055, 0.055), ends=(True, True))
    k.pipe([F.at(x, q[1] - 0.095, 0.070), F.at(x - 0.045, q[1] - 0.115, 0.03)] + [F.at(x - 0.045 + 0.007 * math.cos(i * 1.57), q[1] - 0.115 + i * 0.0055, 0.022 + 0.007 * math.sin(i * 1.57)) for i in range(26)], 0.0028, RUB, 4)
    q = (c[0] + 0.15, c[1])
    k.loft([F.ring(rrect(0.15, 0.15, 0.012, 2, q), 0.008), F.ring(rrect(0.15, 0.15, 0.012, 2, q), 0.022), F.ring(rrect(0.14, 0.14, 0.010, 2, q), 0.026)], YEL, smooth=False, ends=(False, True))
    k.loft([F.ring(circle(0.048, 16, q), 0.026), F.ring(circle(0.046, 16, q), 0.040)], STEEL, ends=(False, True))
    k.loft([F.ring(circle(0.038, 16, q), 0.040), F.ring(circle(0.038, 16, q), 0.058), F.ring(circle(0.028, 16, q), 0.068), F.ring(circle(0.012, 16, q), 0.071)], S("smooth", 0.60, 0.035, 0.025), ends=(False, True))
    for s in (-1, 1):
        for t in (-1, 1):
            bolt(k, F.at(q[0] + s * 0.060, q[1] + t * 0.060, 0.026), F.n, 0.005)


def console(k, x, y, z, yaw, L=2.4, screens=("s_radar1", "s_text", "s_scope"), seed=0):
    """desk with a slanted panel, looks towards +x (the operator sits at x > 0)"""
    k.push(x, y, z, yaw)
    k.block(-0.45, 0.45, -L / 2, L / 2, 0, 1.2)
    k.quiet += 1
    body = [(0.12, 0.0), (0.12, 0.66), (0.42, 0.695), (0.445, 0.710), (0.450, 0.735), (0.440, 0.775), (0.42, 0.80), (0.05, 0.90), (-0.12, 1.38), (-0.145, 1.405), (-0.18, 1.41), (-0.41, 1.41), (-0.44, 1.40), (-0.45, 1.37), (-0.45, 0.0)]
    k.loft([[(a, s * (L / 2 - 0.03), b) for a, b in body][::-1] for s in (-1, 1)], CASE, smooth=False, close=True)
    c0 = (sum(p[0] for p in body) / len(body), sum(p[1] for p in body) / len(body))
    big = [(c0[0] + (a - c0[0]) * 1.03, max(0.0, c0[1] + (b - c0[1]) * 1.025)) for a, b in body]                  # cheeks: darker plates that stand out a little
    small = [(c0[0] + (a - c0[0]) * 1.005, max(0.0, c0[1] + (b - c0[1]) * 1.005)) for a, b in body]
    for s in (-1, 1):
        R = [[(a, s * q, b) for a, b in P][::-1] for P, q in ((big, L / 2 - 0.045), (big, L / 2 - 0.006), (small, L / 2))]
        k.loft(R if s > 0 else R[::-1], TRIM, smooth=False, ends=(True, True))
    n = max(1, round(L / 0.8))
    w = L / n
    for i in range(n):
        c = -L / 2 + (i + 0.5) * w
        k.print_(screens[i % len(screens)], (-0.027, c, 1.145), (0, 1, 0), (-0.17, 0, 0.48), h=0.40, light=0.55)
        F = Face((-0.035, c, 1.140), (0, 1, 0), (-0.17, 0, 0.48))
        bezel(k, F, (0, 0), 0.655, 0.395, 0.030, 0.030, S("f_steel", 0.24, 0.25, 0.235), 0.028)
        for s in (-1, 1):
            for t in (-1, 1):
                bolt(k, F.at(s * 0.343, t * 0.213, 0.028), F.n, 0.0055)
        k.beam(F.at(-0.36, 0.236, 0.0), F.at(0.36, 0.236, 0.0), 0.02, 0.085, TRIM, up=F.n)                          # hood over the screen
        D = Face((0.235, c, 0.850), (0, 1, 0), (-0.37, 0, 0.10))
        what = (i * 2 + seed) % 4 if n > 2 else (i + seed) % 4
        keyboard(k, D, (0.0, -0.02)) if what == 0 else switches(k, D, (0.0, 0.02), seed + i) if what == 1 else knobs(k, D, (0.0, 0.02), seed + i) if what == 2 else phone(k, D, (0.0, 0.02))
        if i:
            k.box(0.115, 0.128, c - w / 2 - 0.012, c - w / 2 + 0.012, 0.02, 0.66, TRIM, bottom=True)                # posts between the doors
        B = Face((0.12, c, 0.34), (0, 1, 0), (0, 0, 1))
        plate(k, B, (0, 0), w - 0.09, 0.56, 0.014, S("f_bare", 0.15, 0.19, 0.155))
        for j in range(6):                                                                                          # slots with a lip
            v = -0.20 + j * 0.034
            k.poly(B.ring([(-0.17, v), (0.17, v), (0.17, v + 0.016), (-0.17, v + 0.016)], 0.0148), RUB)
            k.poly([B.at(-0.17, v + 0.016, 0.0145), B.at(-0.17, v + 0.004, 0.028), B.at(0.17, v + 0.004, 0.028), B.at(0.17, v + 0.016, 0.0145)], CASE)
        k.pipe([B.at(0.20, 0.10, 0.012), B.at(0.20, 0.10, 0.042), B.at(0.20, 0.20, 0.042), B.at(0.20, 0.20, 0.012)], 0.006, STEEL, 6)
        k.pipe([(-0.43, c + 0.10, 0.70), (-0.50, c + 0.11, 0.60), (-0.51, c + 0.13, 0.05), (-0.48, c + 0.30, 0.018), (-0.47, c + w / 2, 0.018)], 0.014, RUB, 6)      # cables at the back, down to the floor
        k.pipe([(-0.43, c + 0.02, 0.62), (-0.48, c + 0.03, 0.52), (-0.485, c + 0.05, 0.05), (-0.50, c + 0.22, 0.012), (-0.51, c + w / 2, 0.012)], 0.010, S("smooth", 0.20, 0.035, 0.025), 5)
    k.box(0.13, 0.17, -L / 2 + 0.04, L / 2 - 0.04, 0.0, 0.05, RUB, bottom=False)                                       # foot rail
    k.quiet -= 1
    k.pop()


def reel(k, F, c, r=0.205, a0=0.3, fill=0.8):
    """tape reel: hub, tape, a flange with three windows"""
    n = 30
    k.loft([F.ring(circle(r * 0.985, n, c), 0.004), F.ring(circle(r * 0.985, n, c), 0.008)], S("smooth", 0.30, 0.31, 0.30), ends=(False, True))          # rear flange
    t = r * (0.36 + 0.56 * fill)
    k.loft([F.ring(circle(t, n, c), 0.008), F.ring(circle(t, n, c), 0.026)], S("smooth", 0.075, 0.040, 0.025), ends=(False, True))                       # the tape
    A = S("f_bare", 0.70, 0.70, 0.67)
    arc = lambda q, a: F.at(c[0] + q * math.cos(a), c[1] + q * math.sin(a), 0.030)      # noqa: E731
    for i in range(n):
        a, b = a0 + 2 * math.pi * i / n, a0 + 2 * math.pi * (i + 1) / n
        k.poly([arc(r * 0.90, a), arc(r, a), arc(r, b), arc(r * 0.90, b)], A)
        if i % 10 < 4:
            k.poly([arc(r * 0.30, a), arc(r * 0.90, a), arc(r * 0.90, b), arc(r * 0.30, b)], A)
    k.loft([F.ring(circle(r, n, c), 0.026), F.ring(circle(r, n, c), 0.030)], A)
    k.loft([F.ring(circle(r * 0.31, 18, c), 0.026), F.ring(circle(r * 0.31, 18, c), 0.036), F.ring(circle(r * 0.26, 18, c), 0.040)], A, smooth=False, ends=(False, True))
    k.loft([F.ring(circle(r * 0.16, 12, c), 0.040), F.ring(circle(r * 0.14, 12, c), 0.058)], RUB, smooth=False, ends=(False, True))
    for i in range(3):
        a = a0 + 2 * math.pi * i / 3
        bolt(k, F.at(c[0] + r * 0.215 * math.cos(a), c[1] + r * 0.215 * math.sin(a), 0.040), F.n, 0.006)


def tapes(k, x0, x1, y0, y1, h=1.95):
    """row of tape machines, front to -x"""
    k.block(x0, x1, y0, y1, 0, h)
    k.quiet += 1
    n = max(1, round((y1 - y0) / 1.13))
    w = (y1 - y0) / n
    for i in range(n):
        F = Face((x0, y1 - (i + 0.5) * w, 0.0), (0, -1, 0), (0, 0, 1))
        k.box(x0, x1, y1 - (i + 1) * w + 0.006, y1 - i * w - 0.006, 0.08, h, CASE)
        k.box(x0 + 0.05, x1, y1 - (i + 1) * w + 0.03, y1 - i * w - 0.03, 0.0, 0.08, RUB)
        plate(k, F, (0, 1.20), w - 0.12, 1.06, 0.006, S("f_steel", 0.060, 0.068, 0.070))                              # deck behind glass
        bezel(k, F, (0, 1.20), w - 0.13, 1.05, 0.040, 0.050, S("f_steel", 0.42, 0.43, 0.40), 0.03)
        turn = 0.4 + i * 0.9
        f = (0.85, 0.45, 0.62)[i % 3]
        reel(k, F, (-0.245, 1.43), 0.205, turn, f)
        reel(k, F, (0.245, 1.43), 0.205, turn + 0.7, 1.15 - f)
        rol = ((-0.33, 1.10), (-0.13, 0.98), (0.13, 0.98), (0.33, 1.10))                                                # rollers, heads, the tape between them
        for q in rol:
            k.loft([F.ring(circle(0.026, 12, q), 0.006), F.ring(circle(0.026, 12, q), 0.030), F.ring(circle(0.012, 12, q), 0.034)], STEEL, ends=(False, True))
        way = [(-0.245 - 0.17, 1.40), (-0.357, 1.10), (-0.13, 0.953), (0.13, 0.953), (0.357, 1.10), (0.245 + 0.17, 1.40)]
        for a, b in zip(way[:-1], way[1:]):
            k.beam(F.at(*a, 0.017), F.at(*b, 0.017), 0.012, 0.0022, S("smooth", 0.10, 0.055, 0.035), up=F.n)
        for q in (-0.052, 0.0, 0.052):
            plate(k, F, (q, 0.985), 0.040, 0.050, 0.032, S("f_bare", 0.55, 0.52, 0.42) if q else IRON, 0.006)
        for j in range(8):                                                                                              # lamps and keys under the deck
            q = (-0.33 + j * 0.052, 0.80)
            k.loft([F.ring(circle(0.012, 8, q), 0.006), F.ring(circle(0.009, 8, q), 0.016)], LIT[(j + i) % 3] if (j * 3 + i) % 4 else IRON, ends=(False, True))
            cap(k, F, (q[0], 0.745), 0.036, 0.028, 0.012, (KEY, KEY2, KEY, RED)[(j + i) % 4], 0.85, 0.006)
        knob(k, F, (0.20, 0.775), 0.030, 0.026, RUB, 14, 0.006)
        knob(k, F, (0.32, 0.775), 0.030, 0.026, RUB, 14, 0.006)
        plate(k, F, (0, 0.36), w - 0.10, 0.46, 0.010, S("f_bare", 0.15, 0.19, 0.155))
        for j in range(9):
            k.poly(F.ring([(-0.34, 0.20 + j * 0.036), (0.34, 0.20 + j * 0.036), (0.34, 0.216 + j * 0.036), (-0.34, 0.216 + j * 0.036)], 0.0108), RUB)
        plate(k, F, (0, h - 0.13), w - 0.14, 0.09, 0.008, S("f_bare", 0.46, 0.45, 0.38))                                # name board, lamps
        for j in range(5):
            q = (-0.10 + j * 0.05, h - 0.13)
            k.loft([F.ring(circle(0.010, 8, q), 0.008), F.ring(circle(0.008, 8, q), 0.016)], LIT[j % 3], ends=(False, True))
    k.pipe([(x1 - 0.2, y0 + 0.5, h - 0.02), (x1 - 0.2, y0 + 0.5, h + 0.5), (x1 - 0.06, y0 + 0.5, h + 0.62), (x1 - 0.06, y0 + 0.5, h + 2.2)], 0.035, RUB, 8)
    k.quiet -= 1


# ------------------------------------------------------------------ the commander ---
def squircle(rx, ry, n, p=0.55):
    f = lambda v: math.copysign(abs(v) ** p, v)      # noqa: E731
    return [(rx * f(math.cos(2 * math.pi * i / n)), ry * f(math.sin(2 * math.pi * i / n))) for i in range(n)]


def cushion(k, c, rx, ry, h, st, n=24, puff=0.035, pipe=None):
    """padded cushion with a welt round its middle"""
    x, y, z = c
    R = []
    for t, m in ((0.0, 0.93), (0.10, 0.985), (0.45, 1.0), (0.80, 0.99), (0.95, 0.94), (1.06, 0.80), (1.14, 0.50), (1.17, 0.18)):
        R.append([(x + a, y + b, z + min(1.0, t) * h + max(0.0, t - 1.0) * puff / 0.17) for a, b in squircle(rx * m, ry * m, n)])
    k.loft(R, st, ends=(True, True))
    for t in (0.12, 0.86):
        P = [(x + a, y + b, z + t * h) for a, b in squircle(rx * 1.004, ry * 1.004, n)]
        k.pipe(P + P[:1], 0.0075, pipe or st, 5)


def throne(k, L):
    """the commander's chair: buttoned leather, wings, brass nails, five-star foot on castors; looks to +x"""
    PIPE, BRASS, IN = St(L.sl, tuple(v * 0.55 for v in L.col), dirt=False), S("f_bare", 0.72, 0.50, 0.16), St(L.sl, tuple(min(1.0, v * 1.12) for v in L.col), dirt=False)
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3
        c, s = math.cos(a), math.sin(a)
        k.loft([[(q * c - w * s * m, q * s + w * c * m, z + d * e) for m, d in ((-1, 0), (-0.8, 1), (0.8, 1), (1, 0))] for q, w, z, e in ((0.04, 0.045, 0.085, 0.060), (0.20, 0.034, 0.070, 0.045), (0.345, 0.022, 0.058, 0.028))][::-1], STEEL, smooth=False, ends=(True, False))
        for m in (-1, 1):
            o = (0.33 * c - m * 0.017 * s, 0.33 * s + m * 0.017 * c)
            k.loft([[(o[0] + 0.028 * math.cos(t) * c - m2 * 0.010 * s, o[1] + 0.028 * math.cos(t) * s + m2 * 0.010 * c, 0.029 + 0.028 * math.sin(t)) for t in [2 * math.pi * j / 10 for j in range(10)]] for m2 in (1, -1)], RUB, smooth=False, ends=(True, True))
    k.lathe((0, 0, 0.10), [(0.050, 0), (0.050, 0.10), (0.034, 0.11), (0.034, 0.24), (0.060, 0.25), (0.060, 0.29)], STEEL, 14)
    k.box(-0.20, 0.20, -0.17, 0.17, 0.375, 0.42, IRON, bottom=True)
    cushion(k, (0.0, 0, 0.42), 0.365, 0.385, 0.15, L, 28, 0.03, PIPE)
    # back: a curved shell, buttoned inside, wings that come forward
    def P(u, v, side):
        w = 0.36 + 0.035 * math.sin(math.pi * min(1.0, v * 1.15)) - 0.10 * max(0.0, (v - 0.72) / 0.28) ** 2
        x = -0.335 - 0.125 * v + 0.15 * abs(u) ** 3.2 * (0.35 + 0.65 * math.sin(math.pi * min(1.0, 0.15 + v * 0.85)))
        z = 0.50 + 0.98 * v - 0.085 * u * u * max(0.0, (v - 0.55) / 0.45)
        e = (1 - u ** 8) * (1 - (2 * v - 1) ** 10)
        if side > 0:
            b = (0.5 - 0.5 * math.cos(2 * math.pi * (u * 2.0 + 0.5 * (int(v * 6.0) % 2)))) * (0.5 - 0.5 * math.cos(2 * math.pi * v * 6.0))
            return Vector((x + 0.020 + e * (0.062 + 0.030 * (1 - b) * (abs(u) < 0.86)), u * w, z))
        return Vector((x - 0.020 - e * 0.028, u * w, z))
    U, V = [i / 11 for i in range(-11, 12)], [i / 18 for i in range(19)]
    surface(k, lambda u, v: P(u, v, 1), U, V, lambda u, v: IN)
    surface(k, lambda u, v: P(-u, v, -1), U[::2] if len(U) % 2 else U, V[::2], lambda u, v: L)
    rim = [(-1, j / 18) for j in range(19)] + [(i / 11, 1.0) for i in range(-10, 12)] + [(1, 1 - j / 18) for j in range(1, 19)]
    M = [((P(u, v, 1) + P(u, v, -1)) / 2) for u, v in rim]
    k.pipe([tuple(p) for p in M], 0.024, L, 7)                                                                             # rounded edge with a welt
    k.pipe([tuple(p + Vector((-0.024, 0, 0))) for p in M], 0.006, PIPE, 5)
    for i in range(2, len(rim) - 2, 2):                                                                                    # brass nails along the back
        u, v = rim[i][0] * 0.93, 0.02 + rim[i][1] * 0.945
        k.ball(P(u, v, -1) + Vector((-0.001, 0, 0)), 0.0085, BRASS, n=6)
    k.pipe([tuple(P(0.0, v / 10, -1) + Vector((-0.002, 0, 0))) for v in range(1, 10)], 0.004, PIPE, 4)
    for v in range(1, 6):                                                                                                  # buttons in the folds
        for u in (-0.5, 0.0, 0.5) if v % 2 else (-0.25, 0.25):
            k.ball(P(u, v / 6.0, 1) + Vector((-0.004, 0, 0)), 0.013, PIPE, n=6)
    for s in (-1, 1):
        k.pipe([(-0.20, s * 0.30, 0.40), (-0.20, s * 0.435, 0.40), (-0.22, s * 0.445, 0.68)], 0.014, STEEL, 8)
        k.pipe([(0.17, s * 0.30, 0.40), (0.17, s * 0.435, 0.40), (0.20, s * 0.445, 0.68)], 0.014, STEEL, 8)
        k.push(-0.02, s * 0.445, 0.675)
        cushion(k, (0, 0, 0), 0.30, 0.062, 0.050, L, 18, 0.018, PIPE)
        k.pop()


def tube(k, P, st, n=12, ends=(True, True)):
    """round limb through (x, y, z, radius)"""
    R, q = [], None
    for i, p in enumerate(P):
        a, b = Vector(P[max(0, i - 1)][:3]), Vector(P[min(len(P) - 1, i + 1)][:3])
        d = (b - a).normalized()
        q = (Vector((0.13, 0.21, 0.97)) if q is None else q)
        u = d.cross(q).normalized()
        v = d.cross(u)
        R.append([Vector(p[:3]) + (u * math.cos(2 * math.pi * j / n) + v * math.sin(2 * math.pi * j / n)) * p[3] for j in range(n)])
    k.loft(R, st, ends=ends)


def gnome(k, x, y, z, yaw, s=1.0):
    """he commands, sitting"""
    k.quiet += 1
    k.push(x, y, z, yaw, scale=s)
    COAT, SKIN, HAT, BOOT, WHITE = S("f_cotton", 0.075, 0.17, 0.29), S("smooth", 0.60, 0.34, 0.22), S("f_cotton", 0.46, 0.05, 0.03), S("f_vinyl", 0.055, 0.035, 0.022), S("f_cotton", 0.72, 0.70, 0.64)
    k.lathe((0, 0, 0), [(0.0, 0), (0.165, 0.0), (0.188, 0.025), (0.192, 0.09), (0.178, 0.17), (0.150, 0.25), (0.115, 0.31), (0.085, 0.345), (0.0, 0.36)], COAT, 24)
    k.lathe((0, 0, 0.105), [(0.186, -0.004), (0.196, 0.0), (0.196, 0.036), (0.182, 0.040)], S("f_vinyl", 0.09, 0.05, 0.02), 24)
    B = Face((0.198, 0, 0.123), (0, 1, 0), (0, 0, 1))
    bezel(k, B, (0, 0), 0.034, 0.026, 0.009, 0.010, S("f_bare", 0.75, 0.53, 0.17), 0.003)
    for q in (0.18, 0.225):
        k.ball((0.176 - (q - 0.18) * 0.45, 0, q), 0.010, S("f_bare", 0.75, 0.53, 0.17), n=8)
    k.ball((0.012, 0, 0.405), 0.092, SKIN, n=16)
    k.ball((0.112, 0, 0.402), 0.026, S("smooth", 0.62, 0.25, 0.17), n=10)
    for e in (-1, 1):
        k.ball((0.070, e * 0.052, 0.385), 0.024, S("smooth", 0.62, 0.29, 0.20), n=8)
        k.ball((0.010, e * 0.094, 0.402), 0.022, SKIN, n=8)
        k.ball((0.088, e * 0.034, 0.424), 0.0125, S("smooth", 0.72, 0.71, 0.68), n=8)
        k.ball((0.0975, e * 0.034, 0.424), 0.0065, RUB, n=6)
        tube(k, [(0.080, e * 0.052, 0.442, 0.006), (0.096, e * 0.034, 0.450, 0.010), (0.098, e * 0.014, 0.443, 0.006)], WHITE, 6)
        tube(k, [(0.108, e * 0.004, 0.378, 0.010), (0.116, e * 0.030, 0.372, 0.016), (0.098, e * 0.062, 0.362, 0.012), (0.080, e * 0.080, 0.372, 0.004)], WHITE, 8)                       # moustache
        tube(k, [(-0.005, e * 0.095, 0.300, 0.045), (0.035, e * 0.165, 0.235, 0.046), (0.100, e * 0.165, 0.180, 0.042), (0.155, e * 0.120, 0.170, 0.040)], COAT, 12)
        tube(k, [(0.150, e * 0.123, 0.170, 0.046), (0.166, e * 0.113, 0.169, 0.046)], WHITE, 12)
        k.ball((0.186, e * 0.100, 0.172), 0.032, S("f_vinyl", 0.16, 0.09, 0.035), n=10)
        tube(k, [(0.06, e * 0.085, 0.045, 0.062), (0.19, e * 0.100, 0.046, 0.054), (0.245, e * 0.104, 0.040, 0.046)], S("f_cotton", 0.17, 0.13, 0.08), 12)
        tube(k, [(0.235, e * 0.104, 0.045, 0.055), (0.262, e * 0.106, 0.045, 0.056)], WHITE, 12)
        tube(k, [(0.255, e * 0.106, 0.035, 0.045), (0.300, e * 0.108, 0.030, 0.048), (0.318, e * 0.109, 0.050, 0.044), (0.330, e * 0.111, 0.105, 0.036), (0.328, e * 0.112, 0.128, 0.018)], BOOT, 12)
        k.beam((0.352, e * 0.107, -0.018), (0.366, e * 0.111, 0.130), 0.016, 0.075, RUB, up=(0, 1, 0))
    for i in range(9):                                                                                                         # beard in locks
        a = (i - 4) / 4.0
        tube(k, [(0.060 + 0.030 * (1 - a * a), a * 0.078, 0.372, 0.022), (0.118 - 0.030 * a * a, a * 0.082, 0.315, 0.027), (0.165 - 0.045 * a * a, a * 0.060, 0.245, 0.021), (0.180 - 0.045 * a * a, a * 0.034 + 0.008 * math.sin(i * 2.1), 0.175 + 0.045 * a * a, 0.004)], WHITE, 7)
    H = [(0.004, 0.445, 0.112), (0.004, 0.470, 0.108), (-0.004, 0.53, 0.082), (-0.022, 0.595, 0.056), (-0.050, 0.655, 0.034), (-0.090, 0.690, 0.018), (-0.118, 0.688, 0.010)]            # the hat has a crease and leans back
    tube(k, [(a, 0.006 * math.sin(i * 1.7), b, r) for i, (a, b, r) in enumerate(H)], HAT, 18, (False, True))
    k.lathe((0.004, 0, 0.440), [(0.100, 0.0), (0.122, 0.003), (0.124, 0.020), (0.108, 0.026)], S("f_cotton", 0.36, 0.035, 0.02), 20)
    k.ball((-0.128, 0, 0.684), 0.022, WHITE, n=10)
    k.pop()
    k.quiet -= 1


# ------------------------------------------------------------------ plants ---
def leaf(k, a, b, c, w, st, both=True):
    """blade that bends over: foot a, middle b, tip c"""
    a, b, c = Vector(a), Vector(b), Vector(c)
    s = (c - a).cross(Vector((0, 0, 1)))
    s = (s if s.length > 1e-5 else Vector((1, 0, 0))).normalized() * w / 2
    f = Vector((0, 0, w * 0.18))
    Q = [[a - s * 0.4, a - f * 0.2, b - f, b - s], [a - f * 0.2, a + s * 0.4, b + s, b - f], [b - s, b - f, c], [b - f, b + s, c]]
    for q in Q:
        k.poly(q, st, smooth=True)
        if both:
            k.poly(q[::-1], st, smooth=True)


def bloom(k, p, d, r, col, kind="daisy", lod=0):
    """flower head at p, opens towards d"""
    p, d = Vector(p), Vector(d).normalized()
    u = d.orthogonal().normalized()
    v = d.cross(u)
    C, D = St("cloth", col, dirt=False), St("cloth", tuple(c * 0.62 for c in col), dirt=False)
    at = lambda a, q, h: p + (u * math.cos(a) + v * math.sin(a)) * q + d * h      # noqa: E731
    if lod:
        R = [at(math.pi / 3 * i, r, 0.25 * r) for i in range(6)]
        for i in range(6):
            j = (i + 1) % 6
            k.poly([p, R[i], R[j]], C, smooth=True)
            k.poly([p - d * 0.2 * r, R[j], R[i]], D, smooth=True)
        return
    if kind == "tulip":
        for ring in (0, 1):
            for i in range(3):
                a = 2 * math.pi * i / 3 + ring * math.pi / 3
                g = (0.78, 0.92)[ring]
                w = 0.62
                P = [[at(a - w * m, r * q * g, h * r) for m in (-1, 0, 1)] for q, h, m_ in ((0.25, 0.0, 1), (0.95, 0.75, 1), (0.86, 1.55, 1))]
                P[2][1] = at(a, r * 0.72 * g, 2.05 * r)
                for A, B in zip(P[:-1], P[1:]):
                    for j in range(2):
                        q = [A[j + 1], A[j], B[j], B[j + 1]]
                        k.poly(q, C if j else D, smooth=True)
                        k.poly(q[::-1], D, smooth=True)
        return
    n = 9
    for i in range(n):
        a = 2 * math.pi * i / n
        h = 0.10 * r * (1 if i % 2 else -1)
        q = [at(a, r * 0.18, 0.05 * r), at(a - 0.34, r * 0.72, 0.22 * r + h), at(a, r, 0.10 * r + h), at(a + 0.34, r * 0.72, 0.22 * r + h)]
        k.poly(q, C, smooth=True)
        k.poly(q[::-1], D, smooth=True)
    M = St("cloth", (0.50, 0.30, 0.03), dirt=False)
    R0, R1 = [at(2 * math.pi * i / 7, r * 0.30, 0.10 * r) for i in range(7)], [at(2 * math.pi * i / 7, r * 0.20, 0.26 * r) for i in range(7)]
    k.loft([R0, R1], M, ends=(False, True))


def vase(k, x, y, z, seed=0):
    """tulips in a glazed jug"""
    k.lathe((x, y, z), [(0.0, 0.0), (0.030, 0), (0.036, 0.012), (0.041, 0.045), (0.034, 0.080), (0.026, 0.096), (0.031, 0.108), (0.026, 0.108), (0.022, 0.095)], S("f_vinyl", 0.10, 0.22, 0.20), 16)
    k.pipe([(x + 0.024, y, z + 0.095), (x + 0.056, y, z + 0.085), (x + 0.056, y, z + 0.045), (x + 0.038, y, z + 0.028)], 0.005, S("f_vinyl", 0.10, 0.22, 0.20), 6)
    G = S("cloth", 0.055, 0.135, 0.035)
    for i in range(6):
        a = i * 1.047 + seed
        l_ = 0.055 + 0.030 * math.sin(i * 2.3 + seed)
        e = Vector((x + l_ * math.cos(a), y + l_ * math.sin(a), z + 0.205 + 0.035 * math.sin(i * 1.9 + seed)))
        m = Vector((x + l_ * 0.35 * math.cos(a), y + l_ * 0.35 * math.sin(a), z + 0.15))
        k.pipe([(x + 0.010 * math.cos(a), y + 0.010 * math.sin(a), z + 0.08), tuple(m), tuple(e)], 0.0028, G, 5)
        bloom(k, e, (e - m) + Vector((0, 0, 0.06)), 0.0185, ((0.72, 0.42, 0.03), (0.62, 0.07, 0.05), (0.70, 0.62, 0.50))[(i + int(seed)) % 3], "tulip")
        q = a + 0.5
        leaf(k, (x + 0.012 * math.cos(q), y + 0.012 * math.sin(q), z + 0.09), (x + 0.045 * math.cos(q), y + 0.045 * math.sin(q), z + 0.175), (x + 0.095 * math.cos(q), y + 0.095 * math.sin(q), z + 0.165 + 0.03 * math.sin(i)), 0.022, G)


# ------------------------------------------------------------------ chess ---
def chessman(k, p, kind, st, turn=0.0):
    x, y, z = p
    foot = [(0.0, 0), (0.0195, 0), (0.0195, 0.004), (0.0165, 0.008), (0.0175, 0.011), (0.0120, 0.016)]
    n = 14
    if kind == "P":
        k.lathe(p, foot + [(0.0075, 0.024), (0.0065, 0.031), (0.0115, 0.034), (0.0065, 0.036)], st, n)
        k.ball((x, y, z + 0.0435), 0.0095, st, n=10)
    elif kind == "R":
        k.lathe(p, foot + [(0.0105, 0.025), (0.0100, 0.039), (0.0150, 0.044), (0.0155, 0.052), (0.0100, 0.052), (0.0100, 0.048), (0.0, 0.048)], st, n)
        for i in range(5):
            a = 2 * math.pi * i / 5 + turn
            k.beam((x + 0.0128 * math.cos(a), y + 0.0128 * math.sin(a), z + 0.051), (x + 0.0128 * math.cos(a), y + 0.0128 * math.sin(a), z + 0.058), 0.0095, 0.0055, st, up=(-math.sin(a), math.cos(a), 0))
    elif kind == "B":
        k.lathe(p, foot + [(0.0080, 0.027), (0.0065, 0.044), (0.0125, 0.047), (0.0075, 0.050), (0.0110, 0.057), (0.0095, 0.066), (0.0040, 0.073), (0.0, 0.074)], st, n)
        k.ball((x, y, z + 0.0765), 0.0035, st, n=6)
        k.beam((x + 0.002, y - 0.012, z + 0.064), (x + 0.010, y - 0.001, z + 0.070), 0.0022, 0.020, S("smooth", 0.02, 0.015, 0.01), up=(0, 0, 1))
    elif kind in "QK":
        h = 0.0 if kind == "Q" else 0.006
        k.lathe(p, foot + [(0.0095, 0.030), (0.0070, 0.052 + h), (0.0135, 0.056 + h), (0.0080, 0.060 + h), (0.0120, 0.070 + h), (0.0155, 0.079 + h), (0.0110, 0.079 + h), (0.0060, 0.083 + h), (0.0, 0.084 + h)], st, n)
        if kind == "Q":
            for i in range(8):
                a = 2 * math.pi * i / 8
                k.ball((x + 0.0135 * math.cos(a), y + 0.0135 * math.sin(a), z + 0.0805), 0.0030, st, n=5)
            k.ball((x, y, z + 0.0865), 0.0045, st, n=8)
        else:
            k.beam((x, y, z + 0.088), (x, y, z + 0.106), 0.0045, 0.0045, st, up=(1, 0, 0))
            k.beam((x - 0.0070, y, z + 0.0985), (x + 0.0070, y, z + 0.0985), 0.0045, 0.0045, st)
    else:                                                                                          # knight: the outline of a horse's head, thick in the middle
        k.lathe(p, foot + [(0.0125, 0.020), (0.0, 0.021)], st, n)
        O = [(-0.0110, 0.020), (0.0115, 0.020), (0.0090, 0.029), (0.0035, 0.037), (0.0045, 0.040), (0.0120, 0.0385), (0.0165, 0.041), (0.0170, 0.046), (0.0110, 0.052), (0.0060, 0.058), (0.0020, 0.064), (-0.0010, 0.0590), (-0.0065, 0.056), (-0.0110, 0.046), (-0.0125, 0.034)]
        c, s = math.cos(turn), math.sin(turn)
        T = lambda a, b, w: (x + a * c - w * s, y + a * s + w * c, z + b)      # noqa: E731
        m = (sum(a for a, _ in O) / len(O), sum(b for _, b in O) / len(O))
        for i in range(len(O)):
            A, B = O[i], O[(i + 1) % len(O)]
            k.poly([T(*A, 0.0035), T(*B, 0.0035), T(*B, -0.0035), T(*A, -0.0035)], st)
            for w in (-1, 1):
                i0, i1 = [(m[0] + (q[0] - m[0]) * 0.55, m[1] + (q[1] - m[1]) * 0.55) for q in (A, B)]
                q = [T(*A, w * 0.0035), T(*B, w * 0.0035), T(*i1, w * 0.0085), T(*i0, w * 0.0085)]
                k.poly(q if w < 0 else q[::-1], st, smooth=True)
                q = [T(*i0, w * 0.0085), T(*i1, w * 0.0085), T(*m, w * 0.0090)]
                k.poly(q if w < 0 else q[::-1], st, smooth=True)


# ------------------------------------------------------------------ switchgear ---
def switchgear(k, x, y, z, yaw, top=1.4, w=0.62, h=0.95):
    """fuse cabinet, two small boxes and their conduits up to the ceiling; front to +x, z = lower edge, top = metres from there to the ceiling"""
    k.push(x, y, z, yaw)
    k.quiet += 1
    G, P_ = S("f_steel", 0.27, 0.29, 0.26), S("smooth", 0.36, 0.36, 0.33)
    for c, a, b, d in ((0.0, w, h, 0.20), (w / 2 + 0.22, 0.28, 0.36, 0.13), (w / 2 + 0.22, 0.28, 0.28, 0.13)):
        q = h - b / 2 if a == w else (h - 0.18 if b > 0.3 else 0.20)
        k.box(0.0, d, c - a / 2, c + a / 2, q - b / 2, q + b / 2, G, bottom=True)
        F = Face((d, c, q), (0, 1, 0), (0, 0, 1))
        plate(k, F, (0, 0), a - 0.05, b - 0.05, 0.012, G)
        for t in (-0.32, 0.32):
            k.pipe([F.at(-a / 2 + 0.018, b * t - 0.03, 0.010), F.at(-a / 2 + 0.018, b * t + 0.03, 0.010)], 0.009, STEEL, 8)
        if a == w:
            k.beam(F.at(a / 2 - 0.07, -0.02, 0.03), F.at(a / 2 - 0.07, 0.09, 0.03), 0.022, 0.018, RUB, up=F.n)
            k.loft([F.ring(circle(0.022, 12, (a / 2 - 0.07, 0.035)), 0.012), F.ring(circle(0.020, 12, (a / 2 - 0.07, 0.035)), 0.026)], STEEL, ends=(False, True))
            k.print_("hazard", F.at(-0.03, 0.18, 0.0135), (0, 1, 0), (0, 0, 1), w=0.30)
            for j in range(4):
                k.loft([F.ring(circle(0.012, 8, (-0.13 + j * 0.06, -0.05)), 0.012), F.ring(circle(0.009, 8, (-0.13 + j * 0.06, -0.05)), 0.022)], LIT[j % 3], ends=(False, True))
            for j in range(5):
                k.poly(F.ring([(-0.16, -0.36 + j * 0.03), (0.10, -0.36 + j * 0.03), (0.10, -0.346 + j * 0.03), (-0.16, -0.346 + j * 0.03)], 0.0126), RUB)
        else:
            knob(k, F, (0.0, 0.0), 0.040, 0.034, RED if b > 0.3 else RUB, 14, 0.012)
    k.pipe([(0.065, w / 2 + 0.22, h - 0.36), (0.065, w / 2 + 0.22, 0.34)], 0.016, P_, 8)
    for c, r in ((-0.20, 0.020), (-0.13, 0.020), (-0.05, 0.026), (w / 2 + 0.22, 0.016)):
        k.pipe([(0.065, c, h), (0.065, c, top)], r, P_, 8)
        for j in range(1, int((top - h) / 0.45) + 1):
            k.box(0.0, 0.065 + r + 0.006, c - r - 0.02, c + r + 0.02, h + j * 0.45 - 0.015, h + j * 0.45 + 0.015, IRON, bottom=True)
    k.quiet -= 1
    k.pop()
