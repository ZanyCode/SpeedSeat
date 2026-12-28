"""Shape of the Eurofighter: tables read off the public-domain three-view by Inductiveload (Wikimedia Commons), in its pixels
(side view px, py; half widths), and the functions that build_eurofighter.py and build_eurofighter_cockpit.py share. No Blender needed.
Metres: +x forward, +y left, +z up, origin = centre of gravity."""
import math

S = 0.0157
CX, CZ = 1452, 250


def sx(px): return (CX - px) * S
def tx(px): return (CX + 10 - px) * S      # the plan view is drawn 10 px further right
def sz(py): return (CZ - py) * S
def h(px): return px * S
def px_of(x): return CX - x / S


# px, half width, top py, widest py, bottom py
FUS = [
    (866, 0.4, 261.4, 262, 262.6), (878, 4.6, 257, 262, 265), (900, 11.5, 248.5, 260, 269), (940, 20, 234, 256, 274.5),
    (975, 25.5, 224.5, 253, 278), (1006, 29, 218, 250, 279.5), (1060, 35.5, 213.5, 247, 280), (1130, 43, 208, 246, 279),
    (1200, 49, 203, 247, 282), (1265, 54, 200, 249, 288), (1320, 57, 206, 252, 292), (1400, 61, 215, 256, 296),
    (1500, 65, 221, 259, 299), (1565, 67.5, 224, 261, 301), (1650, 67, 227, 263, 302), (1718, 64, 230, 265, 300), (1762, 58, 238, 266, 294),
]
CAN = [  # canopy: px, half width, base py, top py
    (1006, 3, 218.5, 217), (1020, 15, 217.5, 210), (1045, 24, 216, 198.5), (1085, 31, 213, 180), (1096, 31.8, 212, 175.8), (1120, 33, 210.5, 168), (1150, 33.2, 208, 165),
    (1185, 32, 205, 168), (1220, 28, 202, 174.8), (1250, 20, 199, 182.5), (1267, 11, 197, 187),
]
BOW = 1108           # px of the frame between windscreen and canopy


def catmull(rows, step):
    out, n = [], len(rows)
    for i in range(n - 1):
        p = [rows[max(i - 1, 0)], rows[i], rows[i + 1], rows[min(i + 2, n - 1)]]
        cnt = max(1, round(abs(p[2][0] - p[1][0]) / step))
        dx = p[2][0] - p[1][0]
        for k in range(cnt):
            t = k / cnt
            row = [p[1][0] + dx * t]
            for j in range(1, len(rows[0])):
                m1 = (p[2][j] - p[0][j]) / (p[2][0] - p[0][0]) * dx       # the tables are unevenly spaced
                m2 = (p[3][j] - p[1][j]) / (p[3][0] - p[1][0]) * dx
                a, b = p[1][j], p[2][j]
                row.append((2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * m1 + (-2 * t**3 + 3 * t**2) * b + (t**3 - t**2) * m2)
            out.append(row)
    out.append(list(rows[-1]))
    return out


_TAB = {}


def at(rows, px):
    """row of a table at px, smooth"""
    key = id(rows)
    if key not in _TAB:
        _TAB[key] = catmull(rows, 2)
    r = _TAB[key]
    if px <= r[0][0]:
        return r[0][1:]
    for a, b in zip(r, r[1:]):
        if px <= b[0]:
            t = (px - a[0]) / (b[0] - a[0])
            return [u + (v - u) * t for u, v in zip(a[1:], b[1:])]
    return r[-1][1:]


def ring2(n, w, top, mid, bot, eu, el, y0=0.0):
    """closed section: half width w, upper half (mid..top) exponent eu, lower half (mid..bot) exponent el; metres"""
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        e = eu if s >= 0 else el
        pts.append((w * math.copysign(abs(c) ** (2 / e), c) + y0, mid + (top - mid if s >= 0 else mid - bot) * math.copysign(abs(s) ** (2 / e), s)))
    return pts


def eu_at(px):
    """upper shoulder: round nose, squarer beside the cockpit, round again over the engines"""
    k = min(max((px - 960) / 90, 0), 1) * min(max((1340 - px) / 90, 0), 1)
    s = min(max((px - 1300) / 100, 0), 1)                    # behind the cockpit the shoulders slope from the spine to the wing
    return 2.1 + 0.75 * k * k * (3 - 2 * k) - 0.22 * s * s * (3 - 2 * s)


def skin_z(px, y):
    """height of the fuselage's upper skin at the distance y from the middle, metres"""
    w, t, m, _ = at(FUS, px)
    e = eu_at(px)
    return sz(m) + (m - t) * S * max(0.0, 1 - min(abs(y) / h(w), 1) ** e) ** (1 / e)


def canopy_half(px):
    return h(at(CAN, px)[0])


SKIRT = 0.055        # height of the canopy's frame above the skin


def canopy_section(px, n, inset=0.0):
    """points (y, z) of the glass from the left rail over the top to the right one"""
    w, b, t = at(CAN, px)
    base = skin_z(px, h(w)) + 0.005
    top = max(sz(t), base + 0.02)
    out = []
    for i in range(n):
        a = math.pi * i / (n - 1)
        c, s = math.cos(a), math.sin(a)
        out.append(((h(w) - inset) * math.copysign(abs(c) ** (2 / 2.25), c), base + (top - inset - base) * abs(s) ** (2 / 2.25)))
    return out


# ------------------------------------------------------------------ fuselage as one skin ---
SPINE = [(1225, 20, 187, 0), (1249, 23, 185.5, 0), (1265, 24.5, 186.5, 0), (1320, 23.5, 192, 0), (1400, 21.5, 198.5, 0), (1500, 19.5, 205, 0), (1600, 17.5, 210.5, 0), (1700, 15, 214, 0), (1762, 13.5, 217, 0)]
BELLY = [(1160, 57, 286, 325), (1200, 60, 285, 325.5), (1250, 62, 280, 316), (1310, 70, 276, 317), (1345, 74.5, 275, 318.5), (1400, 78, 274, 319.5), (1500, 79, 274, 317), (1600, 77, 274, 312.5), (1690, 71, 273, 307), (1762, 58, 268, 296)]
ROOT = [(1212, 40, 2), (1236, 58, 4.5), (1250, 65, 6), (1275, 74, 8), (1330, 80, 10), (1420, 83, 11), (1560, 82, 10), (1640, 78, 8), (1690, 66, 5), (1725, 50, 3), (1762, 40, 2)]      # wing root: half width, half height
WING_PY = 284
WZ = sz(WING_PY)
ENG_Y, ENG_PY = 30, 265.5


def _smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _exit(dy, dz, cy, cz, w, up, dn, eu, el):
    """how far a ray from the origin along (dy, dz) runs until it leaves a superellipse; 0 when it misses it"""
    def f(t):
        y, z = (t * dy - cy) / w, t * dz - cz
        z, e = (z / up, eu) if z >= 0 else (-z / dn, el)
        return abs(y) ** e + z ** e
    far = abs(cy) + abs(cz) + w + max(up, dn) + 1
    n = 40
    last = 0.0
    lo = None
    for i in range(n, -1, -1):
        t = far * i / n
        if f(t) <= 1:
            lo = t
            break
        last = t
    if lo is None:
        return 0.0
    for _ in range(18):
        m = (lo + last) / 2
        if f(m) <= 1:
            lo = m
        else:
            last = m
    return lo


def _smax(a, b, k):
    d = max(k - abs(a - b), 0.0) / k
    return max(a, b) + d * d * k * 0.25


def body_centre(px):
    return 262 - 5 * _smooth((px - 900) / 200)


def body_angles(n):
    """angles of the half section, 0 = right below, pi = on top; closer together where the wing grows out"""
    dens = lambda a: 1.0 + 1.6 * math.exp(-((a - 1.30) / 0.28) ** 2) + 0.5 * math.exp(-((a - 2.75) / 0.25) ** 2)      # noqa: E731
    m = 2000
    acc = [0.0]
    for i in range(m):
        acc.append(acc[-1] + dens(math.pi * (i + 0.5) / m))
    out, j = [], 0
    for i in range(n + 1):
        t = acc[-1] * i / n
        while j < m and acc[j + 1] < t:
            j += 1
        out.append(math.pi * min(j + (t - acc[j]) / max(acc[min(j + 1, m)] - acc[j], 1e-9), m) / m)
    out[0], out[-1] = 0.0, math.pi
    return out


def body_radius(px, a):
    """distance of the skin from the section's centre; a: 0 = down, pi/2 = left (+y), pi = up; pixels"""
    dy, dz = math.sin(a), math.cos(a)          # z counted downwards like the drawing
    c = body_centre(px)
    w, t, m, b = at(FUS, px)
    r = _exit(dy, -dz, 0, c - m, w, max(m - t, 0.1), max(b - m, 0.1), eu_at(px), 2.4 + 0.6 * _smooth((px - 1020) / 120))
    if px > 1225:
        sw, st, _ = at(SPINE, px)
        k = _smooth((px - 1225) / 18)
        q = _exit(dy, -dz, 0, c - (st + 14), sw, 14, 40, 2.6, 2.6)
        r = _smax(r, r + (q - r) * k if q > r else q, 7)
    k = _smooth((px - 1312) / 116)      # inside the intake cowl until that has sunk into it
    if k > 0:
        bw, bt, bb = at(BELLY, px)
        e = 3.3 - 0.5 * _smooth((px - 1620) / 140)      # flat belly that turns into the sides in a wide round, rounder still at the engines
        q = _exit(dy, -dz, 0, c - (bt + bb) / 2, bw, (bb - bt) / 2, (bb - bt) / 2, e, e)
        r = _smax(r, r + (q - r) * k if q > r else q, 14)
    if px > 1212:
        rw, rh = at(ROOT, px)
        q = _exit(dy, -dz, 0, c - WING_PY, rw, rh, rh, 1.6, 1.6)
        r = _smax(r, q, 16 + 10 * _smooth((px - 1240) / 80))      # the wing grows out of the body in a wide fillet
    if px > 1590:
        k = _smooth((px - 1590) / 110)
        q = max(_exit(dy, -dz, s * ENG_Y, c - ENG_PY, 32.5, 32.5, 32.5, 2, 2) for s in (1, -1))
        r = _smax(r, r + (q - r) * k if q > r else q, 7)
    return r


def body_ring(px, angles):
    """(y, z) of the left half in metres"""
    c = body_centre(px)
    return [(h(math.sin(a) * r), sz(c + math.cos(a) * r)) for a in angles for r in (body_radius(px, a),)]


def wing_frac(y):
    q = (y - h(74)) / (h(339) - h(74))
    le = tx(1272 + (1612 - 1272) * q)
    te = tx(1710 + (1696 - 1710) * q)
    hi = tx(1640 + (1663 - 1640) * q)
    return le, te, hi


def wing_z(y):
    return WZ + h(4) * (y - h(74)) / h(265)


def wing_half(x, th):
    """half thickness of the profile at chord fraction x"""
    x = min(max(x, 0.0), 1.0)
    return max(5 * th * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x * x + 0.2843 * x**3 - 0.1036 * x**4), 0.0012)


def wing_thick(y):
    return 0.043 - 0.008 * (y / 5.4)
