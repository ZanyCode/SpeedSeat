"""Shape of the Cessna 172 that build_cessna.py, build_cockpit.py, build_cessna_damage.py and make_livery.py share:
fuselage sections, wing stations, window outlines and the places in the paint texture (T_Cessna_Livery*.png).

Metres, +X forward, +Y left, +Z up, origin = centre of gravity. Real aircraft: span 11.0 m, length 8.28 m.
No imports from Blender here, make_livery.py runs in plain Python.
"""
import math

PROP_X = 2.36
WING_Z = 1.08
DIHEDRAL = math.tan(math.radians(1.7))
HINGE_FRAC = 0.74
SPAN = 5.5
ROOT_Y = 0.40                 # the wing starts inside the cabin roof
# x, half width, top z, bottom z, z of the widest point, exponent above it, exponent below it
FUS = [
    # cowling: flat sloping top, square cheeks round the inlets, below them a round chin that rises to the spinner
    (2.288, 0.352, 0.124, -0.172, 0.02, 3.2, 2.3),
    (2.283, 0.392, 0.152, -0.205, 0.02, 3.7, 2.4),
    (2.262, 0.418, 0.182, -0.246, 0.03, 4.2, 2.4),
    (2.200, 0.443, 0.224, -0.306, 0.04, 4.6, 2.4),
    (2.080, 0.468, 0.288, -0.378, 0.05, 4.8, 2.5),
    (1.850, 0.494, 0.388, -0.463, 0.06, 4.6, 2.7),
    (1.550, 0.522, 0.501, -0.526, 0.08, 4.2, 3.0),
    (1.300, 0.545, 0.592, -0.555, 0.08, 3.8, 3.4),
    (1.120, 0.556, 0.645, -0.562, 0.08, 3.6, 3.5),
    (0.950, 0.563, 0.790, -0.566, 0.10, 3.9, 3.6),
    (0.750, 0.568, 0.950, -0.570, 0.12, 4.3, 3.6),
    (0.560, 0.571, 1.075, -0.570, 0.14, 4.8, 3.6),
    (0.300, 0.572, 1.160, -0.570, 0.15, 5.5, 3.6),
    (0.000, 0.572, 1.180, -0.570, 0.15, 6.0, 3.6),
    (-0.400, 0.570, 1.162, -0.566, 0.15, 6.0, 3.6),
    (-0.800, 0.560, 1.100, -0.552, 0.15, 5.2, 3.5),
    (-1.050, 0.548, 1.055, -0.535, 0.16, 4.6, 3.4),
    (-1.500, 0.510, 0.940, -0.485, 0.18, 3.8, 3.2),
    (-1.950, 0.455, 0.795, -0.415, 0.20, 3.3, 3.0),
    (-2.600, 0.355, 0.655, -0.285, 0.21, 3.0, 2.8),
    (-3.400, 0.250, 0.540, -0.120, 0.23, 2.8, 2.6),
    (-4.300, 0.155, 0.440, 0.030, 0.25, 2.5, 2.4),
    (-5.200, 0.080, 0.378, 0.155, 0.27, 2.2, 2.2),
    (-5.560, 0.045, 0.350, 0.205, 0.28, 2.0, 2.0),
]


def _slopes(col):
    xs = [r[0] for r in FUS]
    ys = [r[col] for r in FUS]
    d = [(ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]) for i in range(len(xs) - 1)]
    m = [d[0]]
    for i in range(1, len(d)):
        if d[i - 1] * d[i] <= 0:
            m.append(0.0)
        else:
            a, b = abs(xs[i] - xs[i - 1]), abs(xs[i + 1] - xs[i])
            m.append(3 * (a + b) / ((2 * b + a) / d[i - 1] + (b + 2 * a) / d[i]))
    return m + [d[-1]]


_M = {c: _slopes(c) for c in range(1, 7)}


def section(x):
    """(half width, top, bottom, z of the widest point, upper and lower exponent) at x: monotone cubic, no bumps"""
    x = min(max(x, FUS[-1][0]), FUS[0][0])
    for i in range(len(FUS) - 1):
        a, b = FUS[i], FUS[i + 1]
        if b[0] <= x <= a[0]:
            h = b[0] - a[0]
            t = (x - a[0]) / h
            h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
            h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
            return tuple(h00 * a[c] + h10 * h * _M[c][i] + h01 * b[c] + h11 * h * _M[c][i + 1] for c in range(1, 7))
    raise ValueError(x)


def ring(x, n, inset=0.0, zmax=None):
    """n points (y, z) around the section, starting at the left side, over the top"""
    w, top, bot, zc, eu, el = section(x)
    w, top, bot = w - inset, top - inset, bot + inset
    if zmax is not None:
        top = min(top, zmax)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        e, h = (eu, top - zc) if s >= 0 else (el, zc - bot)
        # equal steps along the outline instead of equal angles: a square section would get no points in the middle
        r = (abs(c) ** e + abs(s) ** e) ** (-1 / e)
        pts.append((w * c * r, zc + h * s * r))
    return pts


def half_width(x, z, inset=0.0):
    w, top, bot, zc, eu, el = section(x)
    w, top, bot = w - inset, top - inset, bot + inset
    e, q = (eu, (z - zc) / (top - zc)) if z >= zc else (el, (zc - z) / (zc - bot))
    return w * max(0.0, 1 - min(q, 1.0) ** e) ** (1 / e)


def wing_station(y):
    """(leading edge x, chord, z of the chord line) at span y >= 0"""
    t = max(0.0, (y - 2.55) / 2.95)
    return 0.62 - 0.05 * t, 1.63 - 0.51 * t, WING_Z + (y - 0.5) * DIHEDRAL


def airfoil(fx, thick=0.12, camber=0.02):
    """(upper, lower) z of a NACA 4-digit section at chord fraction fx, trailing edge 4 mm thick"""
    fx = min(max(fx, 0.0), 1.0)
    yt = 5 * thick * (0.2969 * math.sqrt(fx) - 0.126 * fx - 0.3516 * fx ** 2 + 0.2843 * fx ** 3 - 0.1036 * fx ** 4) + 0.0012 * fx
    p = 0.4
    yc = camber / p ** 2 * (2 * p * fx - fx * fx) if fx < p else camber / (1 - p) ** 2 * ((1 - 2 * p) + 2 * p * fx - fx * fx)
    return yc + yt, yc - yt


# --------------------------------------------------------------- windows (side view x, z) ---
WINDSHIELD = [(0.800, 0.585), (1.180, 0.640), (1.300, 0.700), (1.000, 1.300), (0.440, 1.300), (0.500, 1.200)]
DOOR_WINDOW = [(0.735, 0.470), (0.530, 0.925), (-0.365, 0.935), (-0.365, 0.470)]
REAR_WINDOW = [(-0.500, 0.470), (-0.500, 0.935), (-1.150, 0.915), (-1.430, 0.520), (-1.390, 0.470)]
BACK_WINDOW = [(-1.170, 0.965), (-1.150, 1.300), (-2.050, 1.300), (-1.900, 0.715), (-1.840, 0.700)]
DOOR = [(0.585, 0.965), (0.800, 0.500), (0.800, -0.300), (0.720, -0.440), (-0.330, -0.440), (-0.430, -0.340), (-0.430, 0.970)]


CORNER = 0.075, 10            # radius and steps of the window corners


def rounded(poly, r, seg=5):
    """polygon with rounded corners"""
    out, n = [], len(poly)
    for i in range(n):
        p0, p, p1 = poly[i - 1], poly[i], poly[(i + 1) % n]
        a = (p0[0] - p[0], p0[1] - p[1])
        b = (p1[0] - p[0], p1[1] - p[1])
        la, lb = math.hypot(*a), math.hypot(*b)
        a, b = (a[0] / la, a[1] / la), (b[0] / lb, b[1] / lb)
        half = math.acos(max(-1, min(1, a[0] * b[0] + a[1] * b[1]))) / 2
        d = min(r / math.tan(half), la * 0.45, lb * 0.45)
        s, e = (p[0] + a[0] * d, p[1] + a[1] * d), (p[0] + b[0] * d, p[1] + b[1] * d)
        for k in range(seg + 1):
            t = k / seg
            out.append(((1 - t) ** 2 * s[0] + 2 * t * (1 - t) * p[0] + t * t * e[0], (1 - t) ** 2 * s[1] + 2 * t * (1 - t) * p[1] + t * t * e[1]))
    return out


# --------------------------------------------------------------- paint texture, 4096 x 4096, every region drawn as it is seen ---
TEX = 4096
X0, X1 = -5.80, 2.40          # fuselage regions, 8.2 m over the full width
# name: (column, row, width, height in pixels)
REGION = {
    "left": (0, 0, 4096, 950), "right": (0, 960, 4096, 950), "top": (0, 1920, 4096, 620), "bottom": (0, 2550, 4096, 310),
    "wingtop": (0, 2870, 2046, 632), "wingbot": (2050, 2870, 2046, 632),
    "fin": (0, 3512, 700, 580), "stabtop": (710, 3512, 700, 580), "stabbot": (1420, 3512, 700, 580),
    "front": (2130, 3512, 440, 580), "pant": (2580, 3512, 700, 280), "strut": (2580, 3800, 1000, 140), "white": (2580, 3950, 1000, 140),
    "spinner": (3290, 3512, 380, 280), "navy": (3680, 3512, 200, 200),
}
# the piece of the aircraft each region shows: (left, right, top, bottom) in metres of the two axes seen
FRAME = {
    "left": (X1, X0, 1.25, -0.65), "right": (X0, X1, 1.25, -0.65), "top": (X0, X1, 0.62, -0.62), "bottom": (X0, X1, -0.62, 0.62),
    "wingtop": (0.0, 5.6, 0.68, -1.06), "wingbot": (0.0, 5.6, 0.68, -1.06),
    "fin": (-5.85, -4.10, 1.70, 0.25), "stabtop": (0.0, 1.78, -4.45, -5.92), "stabbot": (0.0, 1.78, -4.45, -5.92),
    "front": (0.50, -0.50, 0.66, -0.66), "pant": (-0.80, 0.42, 0.30, -0.26), "strut": (0.0, 2.6, 0.18, -0.18), "white": (0.0, 1.0, 1.0, 0.0),
    "spinner": (0.0, 1.0, 1.0, 0.0), "navy": (0.0, 1.0, 1.0, 0.0),
}


def uv(region, a, b):
    """texture coordinate (Blender: v up) of the point (a, b) of a region"""
    c, r, w, h = REGION[region]
    l, rr, t, bt = FRAME[region]
    fa, fb = min(max((a - l) / (rr - l), 0.002), 0.998), min(max((b - t) / (bt - t), 0.002), 0.998)
    return ((c + fa * w) / TEX, 1.0 - (r + fb * h) / TEX)


def fuselage_uv(co, n):
    """region by the direction the face looks in"""
    if n[0] > 0.55 and co[0] > 2.0:
        return lambda p: uv("front", p[1], p[2])
    if n[2] > 0.80:
        return lambda p: uv("top", p[0], p[1])
    if n[2] < -0.80:
        return lambda p: uv("bottom", p[0], p[1])
    return (lambda p: uv("left", p[0], p[2])) if co[1] > 0 else (lambda p: uv("right", p[0], p[2]))
