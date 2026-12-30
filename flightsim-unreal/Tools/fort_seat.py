"""SpeedSeat XXL, the showpiece of the secret room: 9.4 m high, on three threaded spindles, looks to -x. Origin on the floor below its middle."""
import math

from mathutils import Vector

from fortkit import St


def S(sl, *c):
    return St(sl, c, dirt=False)


ALU, SHELL, IRON, STEEL = S("f_bare", 0.46, 0.47, 0.47), S("smooth", 0.055, 0.058, 0.064), S("smooth", 0.13, 0.14, 0.145), S("f_bare", 0.62, 0.63, 0.62)
LEATHER, WEAVE, OCH = S("f_cotton", 0.036, 0.037, 0.042), S("f_cotton", 0.115, 0.118, 0.130), S("f_cotton", 0.62, 0.27, 0.025)
YEL, RUB, THREAD, BELT, RED = S("smooth", 0.62, 0.37, 0.03), S("smooth", 0.022, 0.022, 0.024), S("smooth", 0.66, 0.56, 0.36), S("f_cotton", 0.50, 0.21, 0.02), S("smooth", 0.46, 0.04, 0.028)
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
smooth = lambda t: max(0.0, min(1.0, t)) ** 2 * (3 - 2 * max(0.0, min(1.0, t)))      # noqa: E731


def table(T, t):
    """smooth curve through the rows (t, a, b, ...)"""
    for i in range(len(T) - 1):
        if t <= T[i + 1][0] or i == len(T) - 2:
            p = [T[max(i - 1, 0)], T[i], T[i + 1], T[min(i + 2, len(T) - 1)]]
            d = p[2][0] - p[1][0]
            u = min(1.0, max(0.0, (t - p[1][0]) / d))
            r = []
            for k in range(1, len(T[0])):
                m1 = (p[2][k] - p[0][k]) / max(1e-6, p[2][0] - p[0][0]) * d
                m2 = (p[3][k] - p[1][k]) / max(1e-6, p[3][0] - p[1][0]) * d
                r.append((2 * u**3 - 3 * u**2 + 1) * p[1][k] + (u**3 - 2 * u**2 + u) * m1 + (3 * u**2 - 2 * u**3) * p[2][k] + (u**3 - u**2) * m2)
            return r


def bar(k, a, b, w, h, st, up=Z, e=0.045, worn=None):
    """square tube with broken edges and closed ends"""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    s = Vector(up).cross(d).normalized()
    t = d.cross(s)
    ring = lambda p, m: [p + s * u + t * v for u, v in      # noqa: E731
                         ((-w / 2 + m, -h / 2 + e + m), (-w / 2 + e + m, -h / 2 + m), (w / 2 - e - m, -h / 2 + m), (w / 2 - m, -h / 2 + e + m), (w / 2 - m, h / 2 - e - m), (w / 2 - e - m, h / 2 - m), (-w / 2 + e + m, h / 2 - m), (-w / 2 + m, h / 2 - e - m))]
    R = [ring(a, e), ring(a + d * e, 0), ring(b - d * e, 0), ring(b, e)]
    edge = worn or st.but(col=tuple(min(1.0, v * 1.45 + 0.02) for v in st.col))
    for n, (A, B) in enumerate(zip(R[:-1], R[1:])):
        for i in range(8):
            j = (i + 1) % 8
            k.poly([A[i], A[j], B[j], B[i]], edge if i % 2 == 0 or n != 1 else st)
    k.poly(R[0][::-1], st)
    k.poly(R[-1], st)


def bolt(k, p, n, r=0.075, st=STEEL):
    """washer and hexagon head"""
    p, n = Vector(p), Vector(n).normalized()
    q = n.orthogonal().normalized()
    b = n.cross(q)
    ring = lambda m, f, h: [p + n * h + (q * math.cos(2 * math.pi * i / m) + b * math.sin(2 * math.pi * i / m)) * f for i in range(m)]      # noqa: E731
    k.loft([ring(10, r * 1.55, 0.0), ring(10, r * 1.5, r * 0.22)], st, smooth=False, ends=(False, True))
    k.loft([ring(6, r, r * 0.2), ring(6, r, r * 0.80), ring(6, r * 0.78, r)], IRON, smooth=False, ends=(False, True))


def surface(k, P, us, vs, col):
    """grid of faces over P(u, v), front to the viewer for u to the right and v up"""
    V = [[P(u, v) for u in us] for v in vs]
    for j in range(len(vs) - 1):
        for i in range(len(us) - 1):
            k.poly([V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i]], col((us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2), smooth=True)


def upholstery(k, P, N, v0, v1, us, nv, col, ustitch, holes=()):
    """cushion P(u, v) with piping and a double seam along the lines u = +-ustitch"""
    surface(k, P, us, [v0 + (v1 - v0) * j / nv for j in range(nv + 1)], col)
    for s in (-1, 1):
        line = [P(s * ustitch, v0 + (v1 - v0) * j / 26) + N(s * ustitch, v0 + (v1 - v0) * j / 26) * 0.030 for j in range(27)]
        k.pipe(line, 0.036, OCH, 6)
        for o in (-0.055, 0.055):
            m = 34
            for j in range(m):
                a, b = (v0 + (v1 - v0) * (j + q) / m for q in (0.18, 0.72))
                u = s * ustitch + o
                n = N(u, (a + b) / 2)
                p, q = P(u, a) + n * 0.013, P(u, b) + n * 0.013
                w = n.cross((q - p).normalized()) * 0.013
                k.poly([p - w, q - w, q + w, p + w], THREAD)


def spindle(k, x, y, z0, z1, r=0.23, pitch=0.21):
    """trapezoidal thread, really wound"""
    n, seg = round((z1 - z0) / pitch), 12
    c = Vector((x, y, 0))
    at = lambda i, q, dz: c + Vector((q * math.cos(2 * math.pi * i / seg), q * math.sin(2 * math.pi * i / seg), min(z1, max(z0, z0 + pitch * (i / seg + dz)))))      # noqa: E731
    for i in range(n * seg):
        prof = [(r * 0.76, 0.0), (r, 0.20), (r, 0.52), (r * 0.76, 0.72), (r * 0.76, 1.0)]
        for (q0, a0), (q1, a1) in zip(prof[:-1], prof[1:]):
            k.poly([at(i, q0, a0), at(i + 1, q0, a0), at(i + 1, q1, a1), at(i, q1, a1)], STEEL if q0 == q1 == r else ALU, smooth=True)


def foot(k, x, y, sx, sy):
    """bearing block, motor with cooling ribs, coupling and thread, nut below the frame"""
    k.lathe((x, y, 0.42), [(0.78, 0.0), (0.78, 0.10), (0.74, 0.14), (0.60, 0.16), (0.56, 0.24), (0.52, 0.62), (0.47, 0.70), (0.34, 0.72), (0.34, 0.80), (0.26, 0.82), (0.0, 0.82)], YEL, 28)
    for i in range(8):
        a = math.pi / 4 * i + 0.39
        bolt(k, (x + 0.67 * math.cos(a), y + 0.67 * math.sin(a), 0.565), Z, 0.050)
    spindle(k, x, y, 1.18, 3.04)
    k.lathe((x, y, 2.50), [(0.24, 0.0), (0.36, 0.0), (0.38, 0.03), (0.38, 0.30), (0.52, 0.32), (0.54, 0.35), (0.54, 0.47), (0.52, 0.50), (0.0, 0.50)], YEL, 28)
    for i in range(6):
        a = math.pi / 3 * i
        bolt(k, (x + 0.46 * math.cos(a), y + 0.46 * math.sin(a), 2.82), (0, 0, -1), 0.04)
    k.lathe((x, y, 2.40), [(0.245, 0.0), (0.30, 0.02), (0.30, 0.10), (0.245, 0.10)], RED, 20)                       # wiper ring
    mx, my = x + sx * 1.02, y + sy * 1.02                                                                     # motor beside it, belt cover between them
    prof = [(0.30, 0.0), (0.32, 0.03), (0.32, 0.12)]
    for i in range(6):
        z = 0.15 + i * 0.125
        prof += [(0.335, z), (0.335, z + 0.055), (0.285, z + 0.060), (0.285, z + 0.120)]
    k.lathe((mx, my, 0.42), prof + [(0.32, 0.93), (0.32, 1.02), (0.27, 1.08), (0.0, 1.10)], IRON, 16)
    k.box(mx - 0.13, mx + 0.13, *sorted((my + (0.30 if sy >= 0 else -0.30), my + (0.45 if sy >= 0 else -0.45))), 0.80, 1.12, YEL, bottom=True)
    bar(k, (x + sx * 0.35, y + sy * 0.35, 0.80), (mx - sx * 0.24, my - sy * 0.24, 0.80), 0.34, 0.20, RUB)
    k.block(x - 0.75, x + 0.75, y - 0.75, y + 0.75, 0.35, 1.2)
    k.block(x - 0.3, x + 0.3, y - 0.3, y + 0.3, 1.2, 3.1)
    k.block(mx - 0.35, mx + 0.35, my - 0.35, my + 0.35, 0.35, 1.5)
    e = Vector((mx, my + (0.45 if sy >= 0 else -0.45), 0.95))
    o = Vector((0, 1 if sy >= 0 else -1, 0))
    k.pipe([e, e + o * 0.14, e + o * 0.30 + Vector((0, 0, -0.12)), e + o * 0.36 + Vector((0, 0, -0.36)), Vector((e.x + 0.2, e.y + o.y * 0.40, 0.40)), Vector((0.6 + e.x * 0.3, o.y * 2.42, 0.39)), Vector((3.2, o.y * 2.42, 0.39))], 0.045, RUB, 7)


# ---- backrest: height -> middle of the face x, half width, depth of the wings
BACK = [(3.95, 1.02, 1.40, 0.28), (4.5, 1.20, 1.62, 0.62), (5.2, 1.42, 1.74, 0.92), (6.0, 1.68, 1.76, 0.96), (6.7, 1.90, 1.80, 0.72), (7.25, 2.06, 1.66, 0.44), (7.62, 2.17, 1.34, 0.34), (7.95, 2.26, 1.10, 0.44), (8.5, 2.40, 1.06, 0.56), (9.0, 2.53, 0.94, 0.42), (9.32, 2.62, 0.66, 0.16)]
PAN = [(-2.42, 3.62, 1.36, 0.02), (-2.36, 3.92, 1.58, 0.10), (-2.0, 4.10, 1.70, 0.30), (-1.4, 4.14, 1.75, 0.46), (-0.4, 4.05, 1.78, 0.62), (0.6, 3.96, 1.78, 0.74), (1.35, 3.98, 1.66, 0.70)]
SPL = 0.55


def wing(u, b):
    """how far a cushion stands out at u (-1..1): flat middle, full wing, falling off at the edge"""
    a = abs(u)
    return b * smooth((a - SPL) / 0.27) - (b + 0.42) * smooth((a - 0.80) / 0.20) ** 1.6 - 0.045 * math.exp(-((a - SPL) / 0.035) ** 2)


def back(u, z):
    x, w, b = table(BACK, z)
    q = 0.055 * abs(math.sin(math.pi * (z - 4.0) / 0.42)) ** 0.55 if abs(u) < SPL and 4.2 < z < 7.4 else 0.03
    return Vector((x - wing(u, b) - q * smooth((SPL - abs(u)) / 0.10), u * w, z + 0.06 * wing(u, b)))


def pan(u, x):
    z, w, b = table(PAN, x)
    q = 0.050 * abs(math.sin(math.pi * (x + 1.9) / 0.44)) ** 0.55 if abs(u) < SPL and -1.9 < x < 1.2 else 0.02
    return Vector((x, u * w, max(3.60, z + wing(u, b) + q * smooth((SPL - abs(u)) / 0.10))))


def normal(P, u, v, sign):
    a, b = P(min(1.0, u + 0.02), v) - P(max(-1.0, u - 0.02), v), P(u, v + 0.03) - P(u, v - 0.03)
    n = a.cross(b).normalized()
    return n if (n.x if sign == "x" else -n.z) < 0 else -n


def seat(k):
    us = [-1.0, -0.97, -0.92, -0.86, -0.80, -0.73, -0.66, -0.60, -SPL, -0.50, -0.42, -0.30, -0.15]
    us = us + [0.0] + [-u for u in us[::-1]]

    def col(u, v):
        a = abs(u)
        return LEATHER if a > SPL else OCH if 0.30 < a < 0.42 else WEAVE
    # the face of the back looks to -x: seen from there +y lies on the left
    upholstery(k, lambda u, v: back(-u, v), lambda u, v: normal(back, -u, v, "x"), 3.98, 9.30, us, 54, lambda u, v: LEATHER if v > 7.42 else col(u, v), SPL)
    upholstery(k, lambda u, v: pan(-u, v), lambda u, v: normal(pan, -u, v, "z"), -2.42, 1.33, us, 38, col, SPL)
    # hard shell behind and below, screwed to the frame
    m, n = 12, 26

    def shell(i, j):
        z = 3.70 + (9.30 - 3.70) * j / n
        x, w, b = table(BACK, max(3.98, z))
        u = -1 + 2 * i / m
        return Vector((x + 0.30 + 0.42 * math.sqrt(max(0.0, 1 - u * u * 0.94)) * (1 - 0.55 * smooth((z - 7.0) / 2.3)), u * w * 1.0, z))
    G = [[shell(i, j) for i in range(m + 1)] for j in range(n + 1)]
    for j in range(n):
        for i in range(m):
            k.poly([G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]], SHELL, smooth=True)
    for s in (0, m):                                                            # lip between cushion and shell
        for j in range(n):
            za, zb = max(3.98, G[j][s].z), max(3.98, G[j + 1][s].z)
            a, b = back(1.0 if s else -1.0, za), back(1.0 if s else -1.0, zb)
            q = [G[j][s], G[j + 1][s], b, a]
            k.poly(q if s else q[::-1], SHELL)
    T = [back(-1 + 2 * i / m, 9.30) for i in range(m + 1)]
    for i in range(m):
        k.poly([T[i], T[i + 1], G[n][i + 1], G[n][i]][::-1], SHELL, smooth=True)
    k.pipe([G[j][0] + Vector((0, -0.015, 0)) for j in range(n + 1)] + [v + Vector((0, 0, 0.015)) for v in G[n][1:-1]] + [G[j][m] + Vector((0, 0.015, 0)) for j in range(n, -1, -1)], 0.045, OCH, 6)
    for z in (4.7, 6.0, 7.1):
        for y in (-0.55, 0.55):
            x, w, b = table(BACK, z)
            bolt(k, (x + 0.30 + 0.42 * math.sqrt(1 - (y / w) ** 2 * 0.94) - 0.01, y, z), (1, y * 0.25, -0.2), 0.085)
    PB = [[Vector((x, y * f, 3.60 + 0.30 * abs(f) ** 3)) for f in (-1, -0.8, -0.4, 0, 0.4, 0.8, 1)] for x, y in ((-2.42, 1.36), (-1.4, 1.72), (0.0, 1.74), (1.3, 1.64))]
    for A, B in zip(PB[:-1], PB[1:]):
        for i in range(6):
            k.poly([A[i], B[i], B[i + 1], A[i + 1]][::-1], SHELL, smooth=True)
    for a, b in zip(us[:-1], us[1:]):                                              # front of the pan
        p, q = pan(a, -2.42), pan(b, -2.42)
        k.poly([p, q, Vector((-2.42, q.y, 3.52)), Vector((-2.42, p.y, 3.52))], SHELL)
    for s in (-1, 1):                                                           # sides of the pan
        L = [-2.42 + 3.72 * j / 14 for j in range(15)]
        for a, b in zip(L[:-1], L[1:]):
            p, q = pan(s, a), pan(s, b)
            t = [Vector((a, p.y, min(p.z, 3.60))), Vector((b, q.y, min(q.z, 3.60))), q, p]
            k.poly(t if s < 0 else t[::-1], SHELL)
        # slots for the belts, belts with buckle
        y = s * 0.60
        x, w, b = table(BACK, 7.40)
        H = [(x - 0.13, 7.62), (x - 0.12, 7.35)] + [(table(BACK, z)[0] - 0.13, z) for z in (7.0, 6.6, 6.2, 5.8, 5.4, 5.0)] + [(1.02, 4.62), (0.72, 4.38), (0.42, 4.28), (0.20, 4.26)]
        yy = lambda i: y * (1 - 0.72 * smooth((i - 3) / 8))      # noqa: E731
        for i, ((xa, za), (xb, zb)) in enumerate(zip(H[:-1], H[1:])):
            q = [(xa, yy(i) - 0.19, za), (xa, yy(i) + 0.19, za), (xb, yy(i + 1) + 0.19, zb), (xb, yy(i + 1) - 0.19, zb)]
            k.poly(q, BELT, smooth=True)
            for o in (-0.155, 0.155):
                k.poly([(xa - 0.006, yy(i) + o - 0.012, za + 0.003), (xa - 0.006, yy(i) + o + 0.012, za + 0.003), (xb - 0.006, yy(i + 1) + o + 0.012, zb + 0.003), (xb - 0.006, yy(i + 1) + o - 0.012, zb + 0.003)], THREAD)
        ax = table(BACK, 6.35)[0] - 0.16
        k.box(ax - 0.07, ax + 0.05, y - 0.27, y + 0.27, 6.28, 6.50, STEEL, bottom=True)
        k.lathe((x - 0.10, y, 7.62), [(0.01, 0.0), (0.27, 0.01), (0.27, 0.05), (0.22, 0.07), (0.0, 0.07)], RUB, 18)
        LB = [(0.95, 0.93), (0.80, 0.84), (0.66, 0.74), (0.52, 0.62), (0.38, 0.48), (0.26, 0.32), (0.16, 0.12)]        # lap belt: (x, u)
        for (xa, ua), (xb, ub) in zip(LB[:-1], LB[1:]):
            q = [pan(s * u_, x_ + o) + normal(pan, s * u_, x_ + o, "z") * 0.045 for x_, u_, o in ((xa, ua, -0.17), (xa, ua, 0.17), (xb, ub, 0.17), (xb, ub, -0.17))]
            k.poly(q[::-1] if s > 0 else q, BELT, smooth=True)
    zb = table(PAN, 0.1)[0] + 0.14                                                                            # the lock of the belts
    k.lathe((0.12, 0, zb), [(0.0, 0.0), (0.26, 0.0), (0.28, 0.03), (0.28, 0.13), (0.24, 0.17), (0.12, 0.17), (0.12, 0.21), (0.0, 0.21)][1:], STEEL, 20)
    k.lathe((0.12, 0, zb + 0.18), [(0.13, 0.0), (0.13, 0.05), (0.10, 0.08), (0.0, 0.08)], RED, 16)
    k.block(-2.4, 1.6, -1.75, 1.75, 3.1, 4.3)
    k.solid([(1.2, y, 4.0) for y in (-1.75, 1.75)] + [(2.0, y, 4.0) for y in (-1.75, 1.75)] + [(2.3, y, 9.3) for y in (-1, 1)] + [(3.0, y, 9.3) for y in (-1, 1)])


def wheel(k):
    """race wheel of the right size for the seat, on a motor with cooling ribs"""
    c, ax = Vector((-2.02, 0, 6.05)), Vector((0.955, 0, 0.297)).normalized()                                       # towards the driver
    u, v = Vector((0, 1, 0)), ax.cross(Vector((0, 1, 0))).normalized()
    v = v if v.z > 0 else -v
    P = lambda a, b, d=0.0: c + u * a + v * b + ax * d      # noqa: E731
    outline = []
    for i in range(44):
        t = 2 * math.pi * i / 44
        a, b = 1.12 * math.cos(t), 0.92 * math.sin(t)
        outline.append((a, max(-0.66, min(0.80, b))))
    pts = [P(a, b) for a, b in outline]
    n = len(pts)
    R = []
    for i in range(n):                                                               # rim: leather grips at the sides, bare weave above and below
        t = (pts[(i + 1) % n] - pts[i - 1]).normalized()
        out = t.cross(ax).normalized()
        r = 0.135 if abs(outline[i][0]) > 0.72 else 0.105
        R.append([pts[i] + (out * math.cos(q) + ax * math.sin(q)) * r * (1 + 0.10 * math.cos(3 * q)) for q in (2 * math.pi * j / 10 for j in range(10))])
    for i in range(n):
        A, B = R[i], R[(i + 1) % n]
        side = abs(outline[i][0]) > 0.72
        for j in range(10):
            k.poly([A[j], A[(j + 1) % 10], B[(j + 1) % 10], B[j]][::-1], LEATHER if side else WEAVE, smooth=True)
        if side:                                                       # seam on the inner side of the grip
            m = (A[5] + B[5]) / 2
            d = (B[5] - A[5]).normalized()
            o = (m - (pts[i] + pts[(i + 1) % n]) / 2).normalized()
            w = d.cross(o) * 0.035
            f = d * 0.012
            k.poly([m + o * 0.008 - w - f, m + o * 0.008 - w + f, m + o * 0.008 + w + f, m + o * 0.008 + w - f][::-1], THREAD)
    i0 = max(range(n), key=lambda i: outline[i][1] - abs(outline[i][0]) * 0.01)
    k.loft([[p + (p - pts[i0]) * 0.06 for p in R[i0]][::-1], [p + (p - pts[(i0 + 1) % n]) * 0.06 for p in R[(i0 + 1) % n]][::-1]], YEL)             # mark at the top
    plate = [(-0.98, 0.10), (-0.66, 0.34), (-0.36, 0.44), (0.36, 0.44), (0.66, 0.34), (0.98, 0.10), (0.96, -0.12), (0.62, -0.20), (0.40, -0.52), (-0.40, -0.52), (-0.62, -0.20), (-0.96, -0.12)]
    f_, b_, m_ = [P(a, b, 0.06) for a, b in plate], [P(a, b, -0.06) for a, b in plate], [P(a * 1.02, b * 1.04, 0.0) for a, b in plate]
    k.poly(f_[::-1], SHELL)
    k.poly(b_, SHELL)
    for i in range(12):
        j = (i + 1) % 12
        k.poly([f_[i], f_[j], m_[j], m_[i]], ALU)
        k.poly([m_[i], m_[j], b_[j], b_[i]], ALU)

    def slab(a0, a1, b0, b1, d0, d1, st):
        q = [[P(a, b, d) for a, b in ((a0 + e, b0 + e), (a1 - e, b0 + e), (a1 - e, b1 - e), (a0 + e, b1 - e))] for d, e in ((d0, 0.0), (d1 - 0.012, 0.0), (d1, 0.012))]
        for A, B in zip(q[:-1], q[1:]):
            for i in range(4):
                k.poly([A[i], A[(i + 1) % 4], B[(i + 1) % 4], B[i]], st)
        k.poly(q[-1], st)
    from fortkit import Glow
    slab(-0.30, 0.30, 0.10, 0.36, 0.06, 0.11, RUB)                                         # display with lamps above it
    slab(-0.27, 0.27, 0.13, 0.33, 0.11, 0.114, Glow((0.10, 0.75, 0.35), 0.9))
    for i in range(9):
        a = -0.26 + 0.065 * i
        slab(a - 0.022, a + 0.022, 0.385, 0.42, 0.06, 0.085, Glow(((0.1, 0.9, 0.2), (0.95, 0.15, 0.05), (0.15, 0.35, 1.0))[i // 3], 1.6))

    def knob(a, b, r, h, st, m=14):
        ring = lambda q, d: [P(a + q * math.cos(2 * math.pi * i / m), b + q * math.sin(2 * math.pi * i / m), d) for i in range(m)]      # noqa: E731
        k.loft([ring(r * 1.35, 0.06), ring(r * 1.35, 0.08), ring(r, 0.082), ring(r * 0.94, 0.06 + h)], st, smooth=False, ends=(False, True))
    for a, b, st in ((-0.52, 0.20, RED), (0.52, 0.20, S("smooth", 0.05, 0.30, 0.09)), (-0.70, 0.08, YEL), (0.70, 0.08, S("smooth", 0.04, 0.13, 0.42)), (-0.50, 0.02, S("smooth", 0.55, 0.55, 0.52)), (0.50, 0.02, YEL)):
        knob(a, b, 0.052, 0.07, st)
    for a in (-0.24, 0.0, 0.24):
        knob(a, -0.32, 0.075, 0.09, IRON, 18)
        slab(a - 0.008, a + 0.008, -0.32, -0.25, 0.149, 0.158, YEL)
    for a in range(6):                                                                 # hub
        t = math.pi / 3 * a
        bolt(k, P(0.12 * math.cos(t), -0.06 + 0.12 * math.sin(t), 0.06), ax, 0.022)
    for s in (-1, 1):                                                                  # paddles behind the rim
        q = [P(s * a, b, -0.16) for a, b in ((0.52, 0.16), (0.98, 0.24), (1.02, 0.02), (0.56, -0.08))]
        e = ax * 0.03
        k.poly([p + e for p in (q if s < 0 else q[::-1])][::1], ALU)
        k.poly([p - e for p in (q[::-1] if s < 0 else q)], ALU)
        for a, b in zip(q, q[1:] + q[:1]):
            k.poly([a - e, b - e, b + e, a + e][::s], STEEL)
    # shaft, motor, post
    ring = lambda r, d, m=18: [P(r * math.cos(2 * math.pi * i / m), r * math.sin(2 * math.pi * i / m), d) for i in range(m)]      # noqa: E731
    k.loft([ring(0.16, -0.62), ring(0.16, -0.12), ring(0.24, -0.10), ring(0.24, -0.06)], STEEL)
    prof = [(0.44, -0.62), (0.48, -0.66), (0.48, -0.76)]
    for i in range(7):
        prof += [(0.50, -0.78 - i * 0.09), (0.50, -0.82 - i * 0.09), (0.43, -0.825 - i * 0.09), (0.43, -0.865 - i * 0.09)]
    prof += [(0.48, -1.42), (0.48, -1.52), (0.40, -1.58)]
    k.loft([ring(r, d) for r, d in prof[::-1]], IRON, smooth=False, ends=(True, True))
    for i in range(6):
        t = math.pi / 3 * i + 0.5
        bolt(k, P(0.33 * math.cos(t), 0.33 * math.sin(t), -0.62), ax, 0.035)
    m = P(0, 0, -1.05)
    for s in (-1, 1):
        bar(k, (m.x + 0.10, s * 0.52, m.z - 0.02), (-3.15, s * 0.80, 3.35), 0.20, 0.34, ALU, up=Y)
        bar(k, (m.x + 0.10, s * 0.40, m.z), (m.x + 0.10, s * 0.62, m.z), 0.44, 0.44, ALU)
        bolt(k, (m.x + 0.10, s * 0.62, m.z), (0, s, 0), 0.10)
        q = Vector((-3.15, s * 0.90, 3.52))
        bolt(k, q + Vector((-0.07, 0, 0)), (0, s, 0), 0.07)
        bolt(k, q + Vector((0.05, -s * 0.02, 0.28)), (0, s, 0), 0.07)
    bar(k, (-3.12, -0.76, 4.45), (-3.12, 0.76, 4.45), 0.14, 0.14, ALU)
    a = P(0, -0.40, -1.35)
    k.pipe([a, a + Vector((-0.10, 0.05, -0.30)), (-3.30, 0.15, 5.2), (-3.35, 0.45, 4.5), (-3.30, 0.50, 3.8), (-3.0, 0.6, 3.05)], 0.05, RUB, 8)
    k.pipe([a + Vector((0, 0.18, 0.05)), a + Vector((-0.14, 0.22, -0.30)), (-3.42, 0.30, 5.1), (-3.47, 0.62, 4.4), (-3.42, 0.62, 3.8), (-3.0, 0.75, 3.05)], 0.032, RED, 7)
    k.solid([(x, y, z) for x, z in ((-3.3, 3.3), (-2.9, 3.3), (-3.2, 5.6), (-2.6, 6.3)) for y in (-0.7, 0.7)])


def pedals(k):
    """three pedals with drilled plates, springs and dampers on a slotted base"""
    bar(k, (-3.0, 0, 3.22), (-5.05, 0, 3.22), 2.30, 0.14, ALU, up=Z)
    for y in (-0.95, 0.95):
        for x in (-3.3, -4.0, -4.8):
            bolt(k, (x, y, 3.29), Z, 0.055)
    for i in range(7):                                                                    # ribs of the heel rest
        k.box(-3.62 + i * 0.09, -3.58 + i * 0.09, -0.86, 0.86, 3.29, 3.32, RUB)
    for y, w, lean, st in ((-0.72, 0.42, 0.30, STEEL), (0.0, 0.56, 0.36, STEEL), (0.72, 0.42, 0.42, STEEL)):
        foot_, top = Vector((-4.62, y, 3.36)), Vector((-4.62 - 0.55 * lean, y, 4.95))
        d = (top - foot_).normalized()
        face = Vector((d.z, 0, -d.x))                                                      # towards the driver
        for s in (-1, 1):
            bar(k, foot_ + Vector((0, s * 0.10, 0)), top + Vector((0, s * 0.10, 0)) - d * 0.25, 0.06, 0.15, ALU, up=X, e=0.015)
        k.cyl((foot_.x, y - 0.24, foot_.z + 0.06), 0.09, 0.09, 0.48, STEEL, 14, axis="y", bottom=True)
        for s in (-1, 1):
            k.box(foot_.x - 0.16, foot_.x + 0.16, *sorted((y + s * 0.18, y + s * 0.24)), 3.29, 3.58, IRON)
        o = top - d * 0.50 + face * 0.11                                                    # plate, curved a little, holes as dark studs
        n = 6
        G = [[o + d * (0.85 * (j / n - 0.5)) + Vector((0, w * (i / 2 - 0.5), 0)) + face * (0.05 * math.sin(math.pi * j / n)) for i in range(3)] for j in range(n + 1)]
        for j in range(n):
            for i in range(2):
                q = [G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]]
                k.poly(q, st, smooth=True)
                k.poly([p - face * 0.05 for p in q[::-1]], st, smooth=True)
        rim = [G[0][0], G[0][1], G[0][2]] + [G[j][2] for j in range(1, n)] + [G[n][2], G[n][1], G[n][0]] + [G[j][0] for j in range(n - 1, 0, -1)]
        for a, b in zip(rim, rim[1:] + rim[:1]):
            k.poly([a, b, b - face * 0.05, a - face * 0.05][::-1], ALU)
        for j in range(5):
            for i in range(3 if j % 2 else 2):
                p = o + d * (0.85 * ((j + 0.5) / 5 - 0.5)) + Vector((0, w * ((i + (0.5 if j % 2 else 1.0)) / 3 - 0.5), 0)) + face * (0.052 + 0.05 * math.sin(math.pi * (j + 0.5) / 5))
                e1, e2 = d * 0.038, Vector((0, 0.038, 0))
                k.poly([p + e1 * math.cos(t) + e2 * math.sin(t) for t in (2 * math.pi * q / 8 for q in range(8))], RUB)
        a, b = foot_ + d * 0.72 - face * 0.10, Vector((-5.02, y, 3.34))                          # damper with its spring behind the pedal
        k.pipe([a, b], 0.035, STEEL, 8)
        k.pipe([a.lerp(b, 0.45), b], 0.065, IRON, 10)
        q = (b - a).normalized()
        s1 = q.orthogonal().normalized()
        s2 = q.cross(s1)
        k.pipe([a.lerp(b, 0.08 + 0.80 * i / 48) + (s1 * math.cos(i * 0.785) + s2 * math.sin(i * 0.785)) * 0.105 for i in range(49)], 0.018, (RED, YEL, S("smooth", 0.05, 0.14, 0.40))[round(y / 0.72) + 1], 5)
    k.block(-5.05, -3.0, -1.15, 1.15, 3.1, 4.6)


def giant(k):
    g, k.grid = k.grid, 0.5
    k.quiet += 1
    # base plate with a hazard edge, trunk of the cables
    C = [(-3.3, -2.7), (3.3, -2.7), (3.3, 2.7), (-3.3, 2.7)]
    k.box(-3.24, 3.24, -2.64, 2.64, 0.30, 0.42, S("f_steel", 0.16, 0.17, 0.175))
    k.box(-3.3, 3.3, -2.7, 2.7, 0.0, 0.30, SHELL)
    k.grid = 0
    for (ax, ay), (bx, by) in zip(C, C[1:] + C[:1]):
        L = math.hypot(bx - ax, by - ay)
        dx, dy, n = (bx - ax) / L, (by - ay) / L, round(L / 0.42)
        for i in range(n):
            a, b = L * i / n, L * (i + 0.5) / n
            q = [(ax + dx * t + dy * 0.004, ay + dy * t - dx * 0.004, z) for t, z in ((a, 0.05), (b, 0.05), (min(L, b + 0.14), 0.25), (min(L, a + 0.14), 0.25))]
            k.poly(q, YEL)
    for x in (-3.0, 0.0, 3.0):
        for y in (-2.42, 2.42):
            bolt(k, (x, y, 0.42), Z, 0.07)
    for x, y, sx, sy in ((-2.3, 1.85, 1, 0), (-2.3, -1.85, 1, 0), (2.25, 0.0, 0, 1)):
        foot(k, x, y, sx, sy)
    # frame: two long tubes, three across, gussets and bolts at the joints
    for s in (-1, 1):
        bar(k, (-3.25, s * 2.0, 3.24), (3.05, s * 1.45, 3.24), 0.30, 0.34, ALU, e=0.05)
        bar(k, (1.75, s * 1.50, 3.40), (2.38, s * 1.16, 6.1), 0.16, 0.30, ALU, up=X, e=0.04)                      # struts up to the shell
        for x in (1.9, 2.05):
            bolt(k, (x, s * 1.62, 3.72 + (x - 1.9) * 2), (0, s, 0), 0.06)
        for x, w in ((-2.3, 1.92), (0.0, 1.72), (2.25, 1.52)):
            for o in (-0.24, 0.24):
                bolt(k, (x + o, s * (w + 0.155 - o * 0.09), 3.26), (0, s, 0), 0.06)
    for x, w in ((-2.3, 2.1), (0.0, 1.9), (2.25, 1.65)):
        bar(k, (x, -w, 3.22), (x, w, 3.22), 0.42, 0.24, ALU, up=Z, e=0.05)
    for x in (-1.5, 0.9):                                                                   # rails of the seat
        bar(k, (x, -1.35, 3.50), (x, 1.35, 3.50), 0.22, 0.24, IRON)
    seat(k)
    wheel(k)
    pedals(k)
    # step ladder: nobody has dared yet
    k.grid = 0.5
    W = S("wood", 1, 1, 1)
    for y in (2.95, 3.55):
        k.beam((-0.6, y, 0.0), (0.4, y, 3.9), 0.07, 0.12, W)
        k.beam((1.6, y, 0.0), (0.5, y, 3.9), 0.06, 0.08, W)
    for i in range(10):
        t = (i + 1) / 11
        k.beam((-0.6 + t, 2.95, 3.9 * t), (-0.6 + t, 3.55, 3.9 * t), 0.16, 0.035, W, up=X)
    k.quiet -= 1
    x, y = table(BACK, 8.5)[0] - 0.10, 0
    k.print_("emblem", (x, y, 8.5), (0, -1, 0), (0.24, 0, 1), w=0.9)
    k.grid = g
