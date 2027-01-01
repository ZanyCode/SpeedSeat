"""Boats, pier, vehicles, fences, lamps and yard things (used by build_buildings.py), built like the houses with kitmesh.K."""
import math

from kitmesh import (ACC, BLACK, BLOCK, BOARDW, CLOTH, CONC, CORR, DARKM, GLASS, METAL, PLAST, RUST, St, TRIM, WALL, WHITE, WOOD)

HULL = St("boards", (0.10, 0.28, 0.42), WALL, scale=1.6, swap=True)
BAND = St("smooth", (0.75, 0.62, 0.15), ACC)
INNER = St("boards", (0.55, 0.60, 0.58), scale=1.6, swap=True)


def hull(k, L, beam, draft, free, bow_up, stern=0.75, n=12, m=6, flare=0.55, st=HULL, inner=INNER, band=BAND, wall=0.05, deck=None, t_max=0.42):
    """round hull, bow at +x, waterline at z = 0; returns (halfwidth(t), sheer(t)) with t = 0 stern .. 1 bow"""
    n = (n, 7, 4)[k.lod]
    m = (m, 4, 2)[k.lod]

    def hb(t):
        a = stern + (1 - stern) * math.sin(math.pi / 2 * min(1, t / t_max)) if t < t_max else math.cos(math.pi / 2 * ((t - t_max) / (1 - t_max)) ** 1.7)
        return beam / 2 * max(0.015, a)

    def sheer(t):
        return free * (1 + 0.10 * (1 - t) ** 2) + bow_up * max(0, t - 0.35) ** 2 / 0.42

    def keel(t):
        return -draft * (1 - 0.35 * (1 - t) ** 2) if t < 0.72 else -draft + (draft + free * 0.55) * ((t - 0.72) / 0.28) ** 2.2

    def ring(t, off=0.0, top=0.0, lo=0.0):
        x = -L / 2 + L * t + (0.10 * L * 0.0)
        b, zs, zk = max(0.01, hb(t) - off), sheer(t) + top, keel(t) + off + lo
        pts = []
        for i in range(m + 1):
            u = i / m                                   # keel .. gunwale
            y = b * (math.sin(math.pi / 2 * min(1, u * 1.25)) ** 0.75 * (1 - 0.12 * flare) + 0.12 * flare * u)
            pts.append((y, zk + (zs - zk) * u ** 1.35))
        rake = 0.16 * L * max(0, t - 0.8) / 0.2
        P = [(x + rake * (z - zk) / max(0.1, zs - zk) * 0.35, y, z) for y, z in reversed(pts)]
        return P + [(p[0], -p[1], p[2]) for p in reversed(P[:-1])]
    ts = [i / n for i in range(n + 1)]
    R = [ring(t) for t in ts]
    # from port gunwale over the keel to starboard; outside must look outward
    k.loft([list(reversed(r)) for r in R], st, close=False)
    k.poly(R[0], st)                                    # transom
    if k.lod < 2:
        I = [ring(t, wall, -0.02, 0.10) for t in ts[:-1]] + [ring(0.985, wall, -0.02, 0.1)]
        k.loft(I, inner, close=False)
        k.poly(list(reversed(I[0])), inner)
    for s in (0, -1):                                   # rubbing strake and gunwale
        for a, b in zip(R[:-1], R[1:]):
            p, q = a[s], b[s]
            y = 1 if s == 0 else -1
            for z0, z1, o, sx in ((-0.03, 0.03, 0.035, band), (-0.22 * free, -0.06, 0.012, band)):
                A, B = (p[0], p[1] + y * o, p[2] + z0), (q[0], q[1] + y * o * 0.8, q[2] + z0)
                C, D = (q[0], q[1] + y * o * 0.8, q[2] + z1), (p[0], p[1] + y * o, p[2] + z1)
                k.poly([A, B, C, D] if y < 0 else [B, A, D, C], sx, smooth=True)
            if k.lod < 2:
                yi = -y * wall
                A, B, C, D = (p[0], p[1] + y * 0.035, p[2] + 0.03), (q[0], q[1] + y * 0.028, q[2] + 0.03), (q[0], q[1] + yi * 0.9, q[2] + 0.03), (p[0], p[1] + yi, p[2] + 0.03)
                k.poly([A, B, C, D] if y < 0 else [B, A, D, C], band)
    if deck is not None:
        z = deck

        def inside(t):                                  # half width of the hull at the height of the deck, also between the few points of the far models
            r = ring(t, wall)[:m + 1]                   # gunwale .. keel
            for p, q in zip(r[:-1], r[1:]):
                if q[2] <= z(t) < p[2]:
                    return q[1] + (p[1] - q[1]) * (z(t) - q[2]) / (p[2] - q[2]) + 0.02
            return r[0][1] + 0.02 if z(t) >= r[0][2] else 0.0
        for a, b in zip(ts[:-1], ts[1:]):
            wa, wb = inside(a), inside(b)
            if max(wa, wb) < 0.05:
                continue
            xa, xb = -L / 2 + L * a, -L / 2 + L * b
            k.poly([(xa, -wa, z(a)), (xb, -wb, z(b)), (xb, wb, z(b)), (xa, wa, z(a))], WOOD, grain=(1, 0, 0))
    return hb, sheer


def outboard(k, x, z):
    if k.lod == 2:
        return
    k.box(x - 0.22, x + 0.12, -0.12, 0.12, z + 0.12, z + 0.48, St("smooth", (0.05, 0.055, 0.06), dirt=False))
    k.box(x - 0.23, x + 0.13, -0.125, 0.125, z + 0.38, z + 0.42, St("smooth", (0.45, 0.45, 0.43), dirt=False))
    k.box(x - 0.12, x - 0.02, -0.05, 0.05, -0.55, z + 0.15, DARKM.but(dirt=False))
    k.beam((x + 0.1, 0, z + 0.35), (x + 0.65, 0.05, z + 0.42), 0.04, 0.04, DARKM.but(dirt=False))


def boat_fishing(k):
    """open pirogue with a small shelter, nets and boxes"""
    hb, sh = hull(k, 7.4, 2.1, 0.32, 0.72, 0.55, deck=lambda t: 0.10)
    for t in (0.2, 0.42, 0.64, 0.82):
        x = -3.7 + 7.4 * t
        k.box(x - 0.13, x + 0.13, -hb(t) + 0.04, hb(t) - 0.04, 0.48, 0.53, WOOD, bottom=True)
    outboard(k, -3.72, 0.55)
    if k.lod < 2:                                       # sun roof
        for x in (-2.2, -0.2):
            for y in (-0.82, 0.82):
                k.pipe([(x, y, 0.65), (x, y * 0.92, 2.1)], 0.022, METAL)
    q = [(-2.45, -0.95, 2.1), (0.05, -0.95, 2.1), (0.05, 0.95, 2.1), (-2.45, 0.95, 2.1)]
    k.sheet(q, 0.04, St("cloth", (0.7, 0.68, 0.6), dirt=False))
    net = St("cloth", (0.06, 0.20, 0.19), dirt=False)
    for i, (x, y, r) in enumerate(((1.0, 0.1, 0.48), (1.4, -0.25, 0.36), (0.7, -0.35, 0.33))):
        k.lathe((x, y, 0.1), [(r, 0), (r * 0.95, 0.16), (r * 0.6, 0.30), (0.02, 0.36)], net, 10)
    if k.lod == 0:
        for i in range(7):
            k.ball((0.9 + 0.17 * math.cos(i * 2.1) * 2, 0.1 + 0.2 * math.sin(i * 2.1), 0.36), 0.07, St("smooth", (0.7, 0.18, 0.03), dirt=False))
    k.crate(-0.9, 0.45, 0.10, fill=(0.42, 0.45, 0.47))
    k.crate(-0.85, -0.4, 0.10, yaw=15)
    k.cyl((-2.8, 0.45, 0.1), 0.14, 0.14, 0.36, St("smooth", (0.5, 0.06, 0.03), dirt=False), 8)
    k.beam((-2.6, -0.75, 0.80), (2.0, -0.55, 0.95), 0.05, 0.05, WOOD)                     # oar


def trestles(k):
    """two trestles under a boat on land (keel at 0.29 m)"""
    for x in (-1.45, 1.35):
        k.box(x - 0.08, x + 0.08, -0.85, 0.85, 0.14, 0.29, WOOD, bottom=True)
        for s in (-1, 1):
            k.box(x - 0.07, x + 0.07, s * 0.72 - 0.07, s * 0.72 + 0.07, -0.05, 0.62, WOOD)
            k.beam((x - 0.4, s * 0.72, 0.0), (x, s * 0.72, 0.45), 0.05, 0.07, WOOD)
            k.beam((x + 0.4, s * 0.72, 0.0), (x, s * 0.72, 0.45), 0.05, 0.07, WOOD)


def drift(k):
    """sand and earth washed against a wall: 2 m along y, wall at x = 0. The decal of the ground colours it"""
    n = 9 if k.lod == 0 else 5
    st = St("plaster", (0.185, 0.132, 0.082), dirt=False)
    rows = []
    for i in range(n):
        t = i / (n - 1)
        e = math.sin(math.pi * t) ** 0.6 if 0 < i < n - 1 else 0.0
        w = e * (0.34 + 0.09 * math.sin(7.0 * t + 1.3) + 0.05 * math.sin(17.0 * t))
        h = e * (0.10 + 0.03 * math.sin(5.0 * t + 2.0))
        y = -1.0 + 2.0 * t
        rows.append([(-0.12, y, h - 0.004), (0.02 + w * 0.30, y, h * 0.72), (0.03 + w * 0.65, y, h * 0.28), (0.04 + w, y, -0.03)])
    for a, b in zip(rows[:-1], rows[1:]):
        for j in range(3):
            k.poly([a[j], a[j + 1], b[j + 1], b[j]], st, smooth=True)


def boat_dinghy(k):
    hb, sh = hull(k, 3.7, 1.45, 0.18, 0.42, 0.24, n=9, deck=lambda t: 0.04, wall=0.035)
    for t in (0.12, 0.42, 0.72):
        x = -1.85 + 3.7 * t
        k.box(x - 0.12, x + 0.12, -hb(t) + 0.03, hb(t) - 0.03, 0.27, 0.31, WOOD, bottom=True)
    for s in (-1, 1):
        k.beam((-0.9, s * 0.35, 0.36), (1.0, s * 0.42, 0.40), 0.04, 0.04, WOOD)


def boat_yacht(k):
    """cruising yacht with a stowed main sail"""
    W = St("smooth", (0.82, 0.82, 0.79), dirt=False)
    hb, sh = hull(k, 11.0, 3.4, 0.55, 1.02, 0.35, stern=0.72, st=W, inner=W, band=St("smooth", (0.05, 0.12, 0.28), ACC), deck=lambda t: 0.94 + 0.30 * max(0, t - 0.35) ** 2 / 0.42, wall=0.06, t_max=0.48)
    k.box(-1.6, 2.6, -1.0, 1.0, 0.9, 1.45, W)
    k.box(2.6, 3.3, -0.8, 0.8, 0.9, 1.28, W)
    for s in (-1, 1):
        q = [(-1.3, s * 1.005, 1.12), (2.3, s * 1.005, 1.12), (2.3, s * 1.005, 1.36), (-1.3, s * 1.005, 1.36)]
        k.poly(q if s < 0 else q[::-1], GLASS, [(0, 0), (1, 0), (1, 1), (0, 1)])
    k.box(-4.4, -1.6, -1.05, 1.05, 0.92, 0.97, St("wood", (1, 1, 1), dirt=False))         # cockpit
    for s in (-1, 1):
        a, b = sorted((s * 0.65, s * 1.1))
        k.box(-4.3, -1.7, a, b, 0.95, 1.25, W)
    if k.lod < 2:
        k.cyl((-3.6, 0, 0.95), 0.06, 0.05, 0.8, METAL, 8)
        k.push(-3.55, 0, 1.75, 0, 90)
        k.cyl((0, 0, 0), 0.40, 0.40, 0.025, METAL, 16, bottom=True)
        k.pop()
    k.cyl((0.9, 0, 1.4), 0.075, 0.05, 12.2, METAL, 8)
    k.beam((0.85, 0, 2.35), (-3.9, 0, 2.45), 0.10, 0.10, METAL)
    k.cyl((-3.8, 0, 2.62), 0.13, 0.20, 4.6, St("cloth", (0.05, 0.12, 0.28), ACC, dirt=False), 8, axis="x", bottom=True)
    if k.lod < 2:
        r = 0.012 if k.lod == 0 else 0.02
        for a, b in (((0.9, 0, 13.5), (5.4, 0, 1.4)), ((0.9, 0, 13.5), (-5.4, 0, 1.1)), ((0.9, 0, 13.2), (0.6, 1.6, 1.05)), ((0.9, 0, 13.2), (0.6, -1.6, 1.05))):
            k.pipe([a, b], r, METAL, 3)
        k.beam((0.9, -0.9, 7.2), (0.9, 0.9, 7.2), 0.05, 0.03, METAL)
        k.pipe([(5.3, 0, 1.5), (1.05, 0, 12.6)], 0.06, WHITE.but(dirt=False), 5)
        for s in (-1, 1):                               # guard rail
            pts = [(-5.2 + i * 1.7, s * hb((0.3 + i * 1.7) / 11) * 0.95, 1.05 + 0.02 * i) for i in range(6)]
            for p in pts:
                k.pipe([p, (p[0], p[1], p[2] + 0.6)], 0.012, METAL, 3)
            for z in (0.32, 0.6):
                k.pipe([(p[0], p[1], p[2] + z) for p in pts], 0.007, METAL, 3)
        k.box(-1.9, -0.4, -1.05, 1.05, 2.0, 2.04, St("cloth", (0.05, 0.12, 0.28), ACC, dirt=False), bottom=True)
        for s in (-1, 1):
            k.pipe([(-1.85, s, 1.2), (-1.85, s, 2.0)], 0.018, METAL, 4)
            k.pipe([(-0.45, s, 1.4), (-0.45, s, 2.0)], 0.018, METAL, 4)


def pier(k):
    """10 m of the pier, along x, deck at 1.4 m"""
    z = 1.4
    n = 40 if k.lod == 0 else 1
    r = k.rnd
    k.block(-5, 5, -1.55, 1.55, z - 0.28, z)
    k.quiet = 1                                         # the planks are no collision shapes of their own
    if k.lod == 0:
        for i in range(n):                              # single planks with small differences
            x = -5 + 10 * i / n
            g = r.uniform(0.55, 1.2) if r.random() < 0.85 else 1.5      # a few new ones
            j, j2 = r.uniform(-0.12, 0.10), r.uniform(-0.10, 0.12)
            if i == 11:                                 # one is gone
                continue
            if i == 29:                                 # one has broken off
                j2 = -0.45
            k.box(x + r.uniform(0.006, 0.020), x + 10 / n - r.uniform(0.006, 0.020), -1.55 + j, 1.55 + j2, z - 0.05 + r.uniform(-0.006, 0.006), z + r.uniform(-0.008, 0.016), WOOD.but(col=(g, g, g)), bottom=True)
    else:
        k.poly([(-5, -1.55, z), (5, -1.55, z), (5, 1.55, z), (-5, 1.55, z)], WOOD, grain=(0, 1, 0))
        k.poly([(-5, 1.55, z - 0.05), (5, 1.55, z - 0.05), (5, -1.55, z - 0.05), (-5, -1.55, z - 0.05)], WOOD, grain=(0, 1, 0), ao=0.5)
    for y in (-1.2, 0, 1.2):
        k.box(-5, 5, y - 0.07, y + 0.07, z - 0.28, z - 0.05, WOOD, bottom=True, top=False)
    for i, x in enumerate((-3.3, 0.0, 3.3)):
        k.box(x - 0.08, x + 0.08, -1.6, 1.6, z - 0.46, z - 0.28, WOOD, bottom=True)
        for y in (-1.35, 1.35):
            top = z + (0.55 if i == 1 or y > 0 else 0.0) - 0.05
            k.quiet = 0
            k.cyl((x, y, -6.0), 0.15, 0.125, 6.0 + top, WOOD, 10)
            k.quiet = 1
            if k.lod < 2:                               # weed and shells in the tide zone
                k.cyl((x, y, -1.2), 0.165, 0.165, 1.45, St("stone", (0.25, 0.33, 0.2), dirt=False), 10, cap=False)
        if k.lod < 2:
            k.beam((x, -1.35, -0.4), (x, 1.35, z - 0.45), 0.05, 0.14, WOOD)
    if k.lod == 0:                                      # tyres as fenders, a rope round a pile
        for x, y in ((-3.3, -1.62), (0, 1.62), (3.3, -1.62)):
            k.push(x, y, 0.75)
            for q in range(10):
                a, b = 2 * math.pi * q / 10, 2 * math.pi * (q + 1) / 10
                k.beam((0.26 * math.cos(a), 0, 0.26 * math.sin(a)), (0.26 * math.cos(b), 0, 0.26 * math.sin(b)), 0.14, 0.14, BLACK.but(dirt=False), up=(0, 1, 0))
            k.pop()
        k.cyl((0, 1.35, z + 0.15), 0.155, 0.155, 0.14, St("cloth", (0.45, 0.38, 0.25), dirt=False), 10)


def pier_head(k):
    """platform at the end of the pier with a lamp, a ladder and fishing gear; its middle is the end of the last piece"""
    z = 1.4
    r = k.rnd
    n = 28 if k.lod == 0 else 1
    k.block(-0.2, 6.2, -3.4, 3.4, z - 0.28, z)
    k.quiet = 1
    for i in range(n):
        x = -0.2 + 6.4 * i / n
        g = r.uniform(0.7, 1.15) if n > 1 else 0.95
        k.box(x + 0.008, x + 6.4 / n - 0.008, -3.4, 3.4, z - 0.05, z + r.uniform(-0.004, 0.006), WOOD.but(col=(g, g, g)), bottom=True) if k.lod == 0 else \
            k.box(x, x + 6.4, -3.4, 3.4, z - 0.05, z, WOOD, bottom=True)
    for y in (-2.9, -1, 1, 2.9):
        k.box(-0.2, 6.2, y - 0.07, y + 0.07, z - 0.28, z - 0.05, WOOD, bottom=True, top=False)
    for x in (0.2, 3.0, 5.9):
        k.box(x - 0.08, x + 0.08, -3.4, 3.4, z - 0.46, z - 0.28, WOOD, bottom=True)
        for y in (-3.2, 3.2):
            k.quiet = 0
            k.cyl((x, y, -6), 0.16, 0.13, 6 + z + (0.6 if x > 1 else 0), WOOD, 10)
            k.quiet = 1
            if k.lod < 2:
                k.cyl((x, y, -1.2), 0.175, 0.175, 1.45, St("stone", (0.25, 0.33, 0.2), dirt=False), 10, cap=False)
    k.quiet = 0
    k.cyl((5.7, 0, z), 0.06, 0.05, 3.2, METAL, 8)
    k.quiet = 1
    k.cyl((5.7, 0, z + 3.2), 0.16, 0.16, 0.28, St("smooth", (0.5, 0.05, 0.04), dirt=False), 10)
    k.crate(1.2, 2.4, z, 0.8, 0.6, 0.35, yaw=10, fill=(0.42, 0.45, 0.47))
    k.crate(1.4, 1.5, z, 0.8, 0.6, 0.35, yaw=-12)
    net = St("cloth", (0.06, 0.20, 0.19), dirt=False)
    k.lathe((3.8, -2.2, z), [(0.75, 0), (0.7, 0.2), (0.4, 0.42), (0.02, 0.5)], net, 12)
    k.lathe((4.6, -1.7, z), [(0.5, 0), (0.45, 0.16), (0.02, 0.3)], St("cloth", (0.35, 0.22, 0.06), dirt=False), 12)
    for i in range(3):                                  # lobster pots
        k.push(4.7, 1.2 + i * 0.62, z, 8 * i)
        for u in range(5):
            y = -0.22 + 0.11 * u
            k.beam((-0.35, y, 0.03), (0.35, y, 0.03), 0.03, 0.03, WOOD)
            k.beam((-0.35, y, 0.4), (0.35, y, 0.4), 0.03, 0.03, WOOD)
        for u in range(4):
            x = -0.33 + 0.22 * u
            for s in (-0.24, 0.24):
                k.beam((x, s, 0.0), (x, s, 0.42), 0.03, 0.03, WOOD)
        k.pop()
    if k.lod < 2:
        for y in (-0.22, 0.22):
            k.pipe([(6.25, y - 2.0, -1.5), (6.25, y - 2.0, z + 0.7)], 0.03, METAL, 5)
        for i in range(8):
            k.pipe([(6.25, -2.22, -1.0 + i * 0.32), (6.25, -1.78, -1.0 + i * 0.32)], 0.02, METAL, 4)


# ------------------------------------------------------------------ vehicles ---

def vehicle(k, stations, cab, wheels, r=0.34, paint=St("smooth", (0.5, 0.1, 0.06), WALL), tail=None):
    """stations: (x, half width, z bottom, z top) of the lower body from back to front; cab: (x0, x1, x2, x3, half width below, above, z0, z1)"""
    def ring(x, w, a, b):
        c = 0.10
        return [(x, -w + c, a), (x, -w, a + c), (x, -w * 1.0, a + (b - a) * 0.55), (x, -w + 0.05, b - 0.05), (x, -w + 0.13, b),
                (x, w - 0.13, b), (x, w - 0.05, b - 0.05), (x, w * 1.0, a + (b - a) * 0.55), (x, w, a + c), (x, w - c, a)]
    R = [ring(*s) for s in stations]
    k.loft([list(r_)[::-1] for r_ in R], paint, ends=(True, True))
    x0, x1, x2, x3, wb, wt, z0, z1 = cab
    B = [(x0, -wb, z0), (x3, -wb, z0), (x3, wb, z0), (x0, wb, z0)]
    T = [(x1, -wt, z1), (x2, -wt, z1), (x2, wt, z1), (x1, wt, z1)]
    k.poly(T, paint)
    for i in range(4):
        j = (i + 1) % 4
        q = [B[i], B[j], T[j], T[i]]
        k.poly(q, paint)
        c = [sum(p[u] for p in q) / 4 for u in range(3)]
        e1 = [(q[1][u] - q[0][u]) for u in range(3)]
        e2 = [(q[3][u] - q[0][u]) for u in range(3)]
        nn = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]]
        ln = math.sqrt(sum(v * v for v in nn))
        g = [tuple(c[u] + (p[u] - c[u]) * (0.90 if u != 2 else 0.80) + nn[u] / ln * 0.012 for u in range(3)) for p in q]
        k.rnd_pane = 3.0
        if k.lod < 2:                                   # rubber round the panes
            k.poly([tuple(c[u] + (p[u] - c[u]) * (0.945 if u != 2 else 0.90) + nn[u] / ln * 0.006 for u in range(3)) for p in q], BLACK)
        if i in (0, 2) and k.lod < 2:                   # side: two panes
            f = 0.52
            mid = [tuple(g[0][u] + (g[1][u] - g[0][u]) * f for u in range(3)), tuple(g[3][u] + (g[2][u] - g[3][u]) * f for u in range(3))]
            d = 0.03
            a = [g[0], (mid[0][0] - d, mid[0][1], mid[0][2]), (mid[1][0] - d, mid[1][1], mid[1][2]), g[3]] if g[0][0] < g[1][0] else [g[0], (mid[0][0] + d, mid[0][1], mid[0][2]), (mid[1][0] + d, mid[1][1], mid[1][2]), g[3]]
            b = [(mid[0][0] + d, mid[0][1], mid[0][2]), g[1], g[2], (mid[1][0] + d, mid[1][1], mid[1][2])] if g[0][0] < g[1][0] else [(mid[0][0] - d, mid[0][1], mid[0][2]), g[1], g[2], (mid[1][0] - d, mid[1][1], mid[1][2])]
            for s in (a, b):
                k.poly(s, GLASS, [(0, 0), (1, 0), (1, 1), (0, 1)])
        else:
            k.poly(g, GLASS, [(0, 0), (1, 0), (1, 1), (0, 1)])
    w = max(s[1] for s in stations)
    for x in wheels:
        for s in (-1, 1):
            a, b = sorted((s * (w + 0.004), s * (w - 0.25)))
            if k.lod < 2:
                for i in range(9):                      # dark wheel arch: a ring, the rim lies deeper than the side of the car
                    e = [math.radians(-20 + 220 * t / 9) for t in (i, i + 1)]
                    q = [(x + q_ * math.cos(a_), s * (w + 0.006), r + q_ * math.sin(a_)) for q_, a_ in ((r * 0.93, e[0]), (r + 0.07, e[0]), (r + 0.07, e[1]), (r * 0.93, e[1]))]
                    k.poly(q if s < 0 else q[::-1], BLACK.but(dirt=False))
            k.tyre(x, s * (w - 0.04), r, r, 0.2)
    xf, xb = stations[-1][0], stations[0][0]
    zf, zb = (stations[-1][2] + stations[-1][3]) / 2, (stations[0][2] + stations[0][3]) / 2
    wf = stations[-1][1]
    if k.lod > 1:
        return
    CHROME, LAMP, RED = St("smooth", (0.50, 0.50, 0.49), dirt=False), St("smooth", (0.72, 0.73, 0.70), dirt=False), St("smooth", (0.36, 0.015, 0.012), dirt=False)
    AMBER = St("smooth", (0.62, 0.20, 0.01), dirt=False)

    def at(x):                                          # half width, bottom and top of the body at x
        for (a_, wa, za, ta), (b_, wb_, zb_, tb) in zip(stations[:-1], stations[1:]):
            if a_ <= x <= b_:
                f = (x - a_) / (b_ - a_)
                return wa + (wb_ - wa) * f, za + (zb_ - za) * f, ta + (tb - ta) * f
        return stations[0][1:] if x < stations[0][0] else stations[-1][1:]
    k.quiet += 1
    wbk = stations[0][1]
    for s in (-1, 1):
        y = s * wf * 0.74
        k.cyl((xf - 0.03, y, zf + 0.09), 0.115, 0.105, 0.055, CHROME, 14, axis="x")                 # round lamps
        k.cyl((xf + 0.02, y, zf + 0.09), 0.088, 0.070, 0.022, LAMP, 14, axis="x")
        k.box(xf - 0.03, xf + 0.012, y - 0.10, y + 0.10, zf - 0.075, zf - 0.03, AMBER, bottom=True)
        yb = s * wbk * 0.82
        k.box(xb - 0.052, xb + 0.02, yb - 0.09, yb + 0.09, zb - 0.02, zb + 0.13, RED, bottom=True)
        k.box(xb - 0.054, xb + 0.02, yb - 0.09, yb + 0.09, zb + 0.135, zb + 0.18, AMBER, bottom=True)
        ym = w + 0.13                                   # mirror on its arm
        k.beam((cab[3] - 0.22, s * (w - 0.04), z0 + 0.05), (cab[3] - 0.20, s * ym, z0 + 0.12), 0.02, 0.02, BLACK)
        k.chamfer(cab[3] - 0.25, cab[3] - 0.17, s * ym - 0.085, s * ym + 0.085, z0 + 0.07, z0 + 0.20, DARKM, 0.02)
        xs = [cab[0] + 0.12, (cab[0] + cab[3]) / 2 - 0.02, cab[3] - 0.06] if cab[3] - cab[0] > 2 else [cab[0] + 0.06, cab[3] - 0.08]
        for x in xs + [wheels[1] + r + 0.45]:            # gaps of doors and bonnet
            wx, zl, zt = at(x)
            zm_ = zl + (zt - zl) * 0.55
            k.beam((x, s * (wx + 0.001), zl + 0.14), (x, s * (wx + 0.001), zm_), 0.010, 0.006, BLACK, up=(1, 0, 0))
            k.beam((x, s * (wx + 0.001), zm_), (x, s * (wx - 0.048), zt - 0.05), 0.010, 0.006, BLACK, up=(1, 0, 0))
        for x in xs[:-1]:                               # handles
            wx, zl, zt = at(x + 0.16)
            k.box(x + 0.10, x + 0.24, s * (wx + 0.012) - 0.014, s * (wx + 0.012) + 0.014, zt - 0.17, zt - 0.14, CHROME, bottom=True)
        x_, y_ = wheels[0] + r + 0.12, wheels[1] - r - 0.12
        wx, zl, zt = at((x_ + y_) / 2)
        k.box(x_, y_, s * (wx + 0.004) - 0.012, s * (wx + 0.004) + 0.012, zl + (zt - zl) * 0.42, zl + (zt - zl) * 0.42 + 0.035, DARKM, bottom=True)      # rubbing strip
        k.box(x_, y_, s * (wx - 0.055) - 0.05, s * (wx - 0.055) + 0.05, zl - 0.02, zl + 0.09, RUST, bottom=True)                                        # rusty sill
    k.box(xf - 0.035, xf + 0.006, -wf * 0.56, wf * 0.56, zf - 0.02, zf + 0.18, BLACK, bottom=True)                                  # grille
    for i in range(5):
        k.box(xf, xf + 0.016, -wf * 0.55, wf * 0.55, zf + 0.0 + i * 0.038, zf + 0.012 + i * 0.038, CHROME, bottom=True)
    for x_, d, z_, W_ in ((xf, 1, stations[-1][2], wf), (xb, -1, stations[0][2], wbk)):                                              # bumpers, number plates
        a_, b_ = sorted((x_ - d * 0.04, x_ + d * 0.10))
        k.chamfer(a_, b_, -W_ - 0.02, W_ + 0.02, z_ + 0.02, z_ + 0.15, CHROME, 0.025)
        for s in (-1, 1):
            a_, b_ = sorted((x_ + d * 0.09, x_ + d * 0.12))
            k.box(a_, b_, s * W_ * 0.5 - 0.03, s * W_ * 0.5 + 0.03, z_, z_ + 0.17, BLACK, bottom=True)
        a_, b_ = sorted((x_ + d * 0.10, x_ + d * 0.112))
        k.box(a_, b_, -0.20, 0.20, z_ + 0.035, z_ + 0.135, St("smooth", (0.62, 0.55, 0.12), dirt=False), bottom=True)
    P0, P1 = (B[1][0], z0), (T[1][0], z1)                                                                                           # wipers on the windscreen
    f = lambda q, y: (P0[0] + (P1[0] - P0[0]) * q + 0.022, y, P0[1] + (P1[1] - P0[1]) * q + 0.012)      # noqa: E731
    for y in (-0.10, 0.42):
        k.beam(f(0.10, y), f(0.40, y - 0.42), 0.014, 0.012, BLACK)
    e = 0.10                                                                                                                        # roof with a crown
    top = [(T[0][0] + e, T[0][1] + e, z1 + 0.035), (T[1][0] - e, T[1][1] + e, z1 + 0.035), (T[2][0] - e, T[2][1] - e, z1 + 0.035), (T[3][0] + e, T[3][1] - e, z1 + 0.035)]
    k.poly(top, paint, smooth=True)
    for i in range(4):
        k.poly([T[i], T[(i + 1) % 4], top[(i + 1) % 4], top[i]], paint, smooth=True)
    k.cyl((xb - 0.10, wbk * 0.5, stations[0][2] - 0.02), 0.025, 0.025, 0.16, RUST, 8, axis="x", bottom=True)
    k.quiet -= 1


def car(k):
    """small worn estate car"""
    vehicle(k, [(-2.0, 0.76, 0.36, 0.82), (-1.9, 0.82, 0.30, 0.94), (-0.9, 0.84, 0.24, 0.96), (0.7, 0.84, 0.24, 0.94), (1.4, 0.82, 0.26, 0.86), (1.95, 0.76, 0.32, 0.72)],
            (-1.92, -1.65, 0.05, 0.75, 0.76, 0.60, 0.93, 1.44), (-1.22, 1.22), 0.30)


def scooter(k):
    """old scooter on its side stand, front +x"""
    P, S_, B = St("smooth", (0.5, 0.1, 0.06), WALL, dirt=False), St("smooth", (0.42, 0.42, 0.42), dirt=False), St("smooth", (0.022, 0.022, 0.024), dirt=False)
    k.push(0, 0, 0, 0, 0, -7)
    for x in (-0.58, 0.60):
        k.tyre(x, 0, 0.215, 0.215, 0.095, S_)
    m = (14, 9, 6)[k.lod]

    def ring(x, w, z0, z1):
        return [(x, w * math.copysign(abs(math.cos(a)) ** 0.7, math.cos(a)), (z0 + z1) / 2 + (z1 - z0) / 2 * math.copysign(abs(math.sin(a)) ** 0.7, math.sin(a))) for a in (2 * math.pi * i / m for i in range(m))]
    k.loft([ring(*r) for r in ((-0.90, 0.05, 0.56, 0.66), (-0.84, 0.13, 0.46, 0.72), (-0.62, 0.185, 0.40, 0.745), (-0.36, 0.180, 0.34, 0.745), (-0.16, 0.150, 0.29, 0.72), (-0.11, 0.12, 0.29, 0.62))], P, ends=(True, True))
    k.box(-0.14, 0.36, -0.19, 0.19, 0.265, 0.315, P, bottom=True)
    k.box(-0.10, 0.34, -0.16, 0.16, 0.315, 0.322, B)
    q = [(0.32, 0.30, 0.17), (0.38, 0.40, 0.20), (0.435, 0.62, 0.215), (0.475, 0.80, 0.20), (0.50, 0.92, 0.13)]      # leg shield, bent back at the sides
    for (x0, z0, w0), (x1, z1, w1) in zip(q[:-1], q[1:]):
        for s0, s1 in ((-1.0, -0.6), (-0.6, 0.0), (0.0, 0.6), (0.6, 1.0)):
            f = lambda x, z, w, s: (x + 0.055 * (1 - s * s), w * s, z)      # noqa: E731
            v = [f(x0, z0, w0, s0), f(x0, z0, w0, s1), f(x1, z1, w1, s1), f(x1, z1, w1, s0)]
            k.poly(v, P, smooth=True)
            k.poly([(p[0] - 0.012, p[1], p[2]) for p in v][::-1], P, ao=0.8, smooth=True)
    k.pipe([(0.60, 0.075, 0.215), (0.56, 0.075, 0.44), (0.545, 0.0, 0.50), (0.47, 0, 0.96)], 0.021, S_, 7)
    k.pipe([(0.60, -0.075, 0.215), (0.56, -0.075, 0.44), (0.545, 0.0, 0.50)], 0.018, S_, 7)
    n = 8 if k.lod == 0 else 4
    for i in range(n):                                      # mudguard
        a, b = (math.radians(20 + 140 * (i + j) / n) for j in (0, 1))
        v = [(0.60 + 0.25 * math.cos(t), y, 0.215 + 0.25 * math.sin(t)) for t, y in ((a, -0.07), (a, 0.07), (b, 0.07), (b, -0.07))]
        k.poly(v, P, smooth=True)
        k.poly(v[::-1], P, ao=0.5, smooth=True)
    k.chamfer(-0.74, -0.14, -0.145, 0.145, 0.735, 0.815, B, 0.03)
    k.chamfer(0.40, 0.56, -0.10, 0.10, 0.93, 1.05, P, 0.03)
    k.pipe([(0.40, -0.34, 1.045), (0.45, -0.20, 1.02), (0.45, 0.20, 1.02), (0.40, 0.34, 1.045)], 0.013, S_, 7)
    if k.lod == 2:
        k.pop()
        return
    for s in (-1, 1):
        k.pipe([(0.425, s * 0.23, 1.028), (0.40, s * 0.35, 1.047)], 0.020, B, 8)
        k.pipe([(0.45, s * 0.19, 1.03), (0.46, s * 0.24, 1.18)], 0.006, S_, 5)
        k.cyl((0.452, s * 0.255, 1.22), 0.055, 0.055, 0.016, B, 12, axis="x", bottom=True)
        k.cyl((0.450, s * 0.255, 1.22), 0.047, 0.047, 0.003, St("smooth", (0.45, 0.50, 0.54), dirt=False), 12, axis="x", bottom=True)
        k.box(0.42, 0.50, s * 0.165 - 0.025, s * 0.165 + 0.025, 0.93, 0.965, St("smooth", (0.62, 0.26, 0.03), dirt=False), bottom=True)
        if k.lod == 0:
            k.pipe([(0.47, s * 0.20, 1.02), (0.50, s * 0.24, 1.03), (0.475, s * 0.33, 1.035)], 0.005, S_, 4)       # brake levers
    k.cyl((0.555, 0, 0.99), 0.062, 0.058, 0.025, S_, 14, axis="x")
    k.cyl((0.578, 0, 0.99), 0.052, 0.045, 0.012, St("smooth", (0.66, 0.68, 0.66), dirt=False), 14, axis="x")
    k.box(-0.915, -0.885, -0.055, 0.055, 0.60, 0.65, St("smooth", (0.45, 0.02, 0.015), dirt=False), bottom=True)
    k.box(-0.93, -0.92, -0.085, 0.085, 0.42, 0.54, St("smooth", (0.62, 0.60, 0.48), dirt=False), bottom=True)
    k.beam((-0.80, 0, 0.60), (-0.93, 0, 0.42), 0.06, 0.02, B)
    k.cyl((-0.92, -0.17, 0.25), 0.045, 0.052, 0.36, S_, 10, axis="x", bottom=True)
    k.pipe([(-0.56, -0.17, 0.25), (-0.36, -0.15, 0.22), (-0.24, -0.08, 0.27)], 0.016, St("rust", (0.4, 0.3, 0.25), dirt=False), 6)
    k.box(-0.60, -0.28, 0.06, 0.15, 0.17, 0.33, St("smooth", (0.20, 0.20, 0.20), dirt=False), bottom=True)
    k.pipe([(-0.10, 0.12, 0.27), (-0.16, 0.24, 0.03)], 0.010, S_, 5)
    k.pipe([(-0.80, 0.12, 0.76), (-0.90, 0.11, 0.80), (-0.90, -0.11, 0.80), (-0.80, -0.12, 0.76)], 0.009, S_, 5)     # rack
    k.pop()


def pickup(k):
    """pickup truck with an open bed"""
    P = St("smooth", (0.6, 0.58, 0.5), WALL)
    vehicle(k, [(-2.45, 0.84, 0.50, 0.62), (-0.35, 0.86, 0.36, 0.70), (-0.30, 0.86, 0.34, 1.08), (1.1, 0.86, 0.34, 1.06), (1.7, 0.85, 0.36, 1.02), (2.35, 0.80, 0.42, 0.86)],
            (-0.30, -0.18, 0.55, 1.12, 0.80, 0.66, 1.06, 1.68), (-1.55, 1.5), 0.37, P)
    for y0, y1 in ((-0.88, -0.83), (0.83, 0.88)):
        k.box(-2.45, -0.34, y0, y1, 0.55, 1.05, P, bottom=True)
    k.box(-2.48, -2.43, -0.86, 0.86, 0.6, 1.04, P)
    k.box(-0.42, -0.34, -0.86, 0.86, 0.6, 1.08, P)
    k.crate(-1.2, 0.35, 0.64, 0.7, 0.5, 0.35, yaw=8, fill=(0.12, 0.17, 0.04))
    k.crate(-1.3, -0.4, 0.64, 0.7, 0.5, 0.35, yaw=-5)


# ------------------------------------------------------------------ yard and street ---

def water_tank(k):
    for x in (-0.55, 0.55):
        for y in (-0.55, 0.55):
            k.box(x - 0.06, x + 0.06, y - 0.06, y + 0.06, -0.4, 1.7, WOOD, top=False)
    if k.lod < 2:
        for y in (-0.55, 0.55):
            k.beam((-0.55, y, 0.2), (0.55, y, 1.6), 0.05, 0.08, WOOD)
        k.beam((-0.55, -0.55, 0.2), (-0.55, 0.55, 1.6), 0.05, 0.08, WOOD)
    k.box(-0.75, 0.75, -0.75, 0.75, 1.7, 1.8, WOOD, bottom=True)
    k.tank(0, 0, 1.8, 0.68, 1.35)
    k.pipe([(0.6, 0.2, 1.9), (0.82, 0.2, 1.9), (0.82, 0.2, 0.05)], 0.025, WHITE)


def fence_garden(k, H=5.0):
    """10 m of picket fence along y, front +x"""
    n = round((63 if k.lod == 0 else 16) * H / 5) if H == 5.0 else (32 if k.lod == 0 else 10)
    r = k.rnd
    P = BOARDW.but(col=(0.72, 0.70, 0.62), tint=ACC)
    for z in (0.28, 0.78):
        k.box(-0.03, 0.0, -H, H, z, z + 0.07, P, bottom=k.lod == 0)
    if k.lod == 2:
        k.box(-0.01, 0.01, -H, H, 0.1, 1.0, P)
        return
    for i in range(n):
        y = -H + 2 * H * (i + 0.5) / n
        w = 0.046 if k.lod == 0 else 0.17
        h = 0.98 + r.uniform(-0.03, 0.03)
        if k.lod == 0 and r.random() < 0.03:
            continue
        t = r.uniform(-0.02, 0.02)
        a = [(0.0, y - w, 0.06), (0.0, y + w, 0.06), (0.0, y + w + t, h - 0.06), (0.0, y + t, h), (0.0, y - w + t, h - 0.06)]
        k.poly([(0.022, p[1], p[2]) for p in a], P)
        k.poly([(-0.0, p[1], p[2]) for p in reversed(a)], P)
        if k.lod == 0:
            for u, v in ((1, 2), (4, 0)):
                p, q = a[u], a[v]
                k.shade_as(k.poly([(0.022, p[1], p[2]), (0, p[1], p[2]), (0, q[1], q[2]), (0.022, q[1], q[2])], P), (1, 0, 0))      # as bright as the front: flickered along the fence
    for y in [-H + 0.04 + (2 * H - 0.08) * i / round(H * 0.8) for i in range(round(H * 0.8) + 1)]:
        k.box(-0.11, -0.03, y - 0.04, y + 0.04, -0.4, 1.04, WOOD)


def fence_picket(k):
    """the same, 5 m"""
    fence_garden(k, 2.5)


def wall_5(k):
    """5 m of wall_garden"""
    wall_garden(k, 2.5)


def wall_garden(k, H=5.0):
    """10 m low wall of painted blocks with pillars, along y"""
    k.box(-0.09, 0.09, -H, H, -0.5, 0.72, PLAST.but(tint=WALL, col=(0.6, 0.58, 0.5)))          # rendered: whole blocks stretched with the length of the piece
    k.box(-0.13, 0.13, -H, H, 0.72, 0.79, CONC, bottom=True)
    for y in ((-2.36, 2.36) if H < 5 else (-5, -2.5, 0, 2.5, 5)):
        k.box(-0.16, 0.16, y - 0.16, y + 0.16, -0.5, 1.02, PLAST.but(tint=WALL, col=(0.6, 0.58, 0.5)))
        k.box(-0.2, 0.2, y - 0.2, y + 0.2, 1.02, 1.1, CONC, bottom=True)


def fence(k):
    """20 m field fence along x: crooked posts and wire"""
    r = k.rnd
    pts = []
    for i in range(9):
        x = -10 + 2.5 * i
        h = 1.15 + r.uniform(-0.08, 0.1)
        dx, dy = r.uniform(-0.05, 0.05), r.uniform(-0.05, 0.05)
        if k.lod < 2 or i % 2 == 0:
            k.beam((x, 0, -0.4), (x + dx, dy, h), 0.085, 0.085, WOOD)
        pts.append((x + dx * 0.8, dy * 0.8 - 0.05))
    if k.lod < 2:
        for z in (0.35, 0.68, 1.0):
            k.pipe([(p[0], p[1], z + r.uniform(-0.03, 0.03)) for p in pts], 0.006 if k.lod == 0 else 0.012, METAL, 3)


def fence_yard(k):
    """5 m field fence along x: crooked posts and wire"""
    r = k.rnd
    pts = []
    for i in range(3):
        x, h = -2.45 + 2.45 * i, 1.15 + r.uniform(-0.10, 0.12)
        dx, dy = r.uniform(-0.06, 0.06), r.uniform(-0.06, 0.06)
        k.beam((x, 0, -0.4), (x + dx, dy, h), 0.085, 0.085, WOOD)
        pts.append((x + dx * 0.8, dy * 0.8 - 0.05))
    if k.lod < 2:
        for z in (0.35, 0.68, 1.0):
            k.pipe([(p[0], p[1], z + r.uniform(-0.03, 0.03)) for p in pts], 0.006 if k.lod == 0 else 0.012, METAL, 3)


def lamp_post(k):
    """street lamp and power pole in one: lamp arm towards +x, wires along y"""
    k.cyl((0, 0, -0.6), 0.13, 0.085, 7.8, WOOD.but(swap=True), 8)
    k.box(-0.05, 0.05, -0.75, 0.75, 6.75, 6.86, WOOD, bottom=True)
    if k.lod < 2:
        for y in (-0.65, 0, 0.65):
            k.cyl((0, y, 6.86), 0.035, 0.05, 0.14, St("smooth", (0.45, 0.40, 0.35), dirt=False), 8)
        k.box(0.08, 0.18, -0.1, 0.1, 4.0, 4.4, METAL)
    k.pipe([(0.05, 0, 5.0), (0.7, 0, 5.35), (1.45, 0, 5.4)], 0.028, METAL, 6)
    k.box(1.2, 1.75, -0.12, 0.12, 5.33, 5.44, METAL, bottom=True)


def wire(k):
    """10 m of the three wires between two poles, along y; scaled to the distance"""
    for x in (-0.65, 0.0, 0.65):
        n = 8 if k.lod == 0 else 4
        pts = [(x, -5 + 10 * i / n, -0.55 * 4 * (i / n) * (1 - i / n)) for i in range(n + 1)]
        k.pipe(pts, 0.012 if k.lod == 0 else 0.022, BLACK.but(dirt=False), 3)


def bench(k):
    for y in (-0.65, 0.65):
        k.box(-0.22, 0.22, y - 0.06, y + 0.06, -0.2, 0.42, CONC)
    for x in (-0.2, -0.05, 0.10):
        k.box(x, x + 0.12, -0.95, 0.95, 0.42, 0.46, WOOD, bottom=True)
    for z in (0.62, 0.8):
        k.box(-0.27, -0.23, -0.95, 0.95, z, z + 0.12, WOOD, bottom=True)
    for y in (-0.65, 0.65):
        k.beam((-0.2, y, 0.42), (-0.27, y, 0.94), 0.05, 0.05, WOOD)


def bin_barrel(k):
    k.cyl((0, 0, 0), 0.29, 0.29, 0.86, RUST.but(col=(0.06, 0.25, 0.14)), 16, cap=False)
    k.cyl((0, 0, 0.75), 0.28, 0.28, 0.01, St("smooth", (0.03, 0.03, 0.03), dirt=False), 12)
    if k.lod == 0:
        for z in (0.28, 0.56, 0.84):
            k.cyl((0, 0, z), 0.30, 0.30, 0.025, RUST.but(col=(0.06, 0.25, 0.14)), 16, cap=False)


def crate_stack(k):
    M = ((0.62, 0.22, 0.03), (0.16, 0.30, 0.03), (0.62, 0.45, 0.04))
    for i, (x, y, z, w) in enumerate(((0, 0, 0, 5), (0.05, 0.45, 0, -8), (0.02, 0.2, 0.29, 14), (-0.6, 0.2, 0, 70), (-0.55, 0.25, 0.29, 82))):
        k.crate(x, y, z, yaw=w, fill=M[i % 3] if i > 1 else None)
    k.lathe((0.6, -0.5, 0), [(0.17, 0), (0.2, 0.28), (0.2, 0.3)], St("smooth", (0.05, 0.2, 0.45), dirt=False), 12)
    k.cyl((-0.1, 0.95, 0.0), 0.24, 0.30, 0.42, St("cloth", (0.45, 0.36, 0.22), dirt=False), 10)


def laundry_line(k):
    """two posts, a sagging line, washing with folds"""
    for y in (-2.6, 2.6):
        k.beam((0, y, -0.4), (0.03 * (1 if y > 0 else -1), y * 1.02, 2.05), 0.07, 0.07, WOOD)
        k.box(-0.35, 0.35, y - 0.03, y + 0.03, 1.9, 1.97, WOOD, bottom=True)
    line = lambda y: 1.93 - 0.17 * (1 - (y / 2.6) ** 2)      # noqa: E731
    for x in (-0.28, 0.28):
        k.pipe([(x, -2.6 + 5.2 * i / 8, line(-2.6 + 5.2 * i / 8)) for i in range(9)], 0.005, WHITE.but(dirt=False), 3)
    A, B, C = St("cloth", (0.75, 0.74, 0.7), 1, dirt=False), St("cloth", (0.5, 0.12, 0.1), 2, dirt=False), St("cloth", (0.1, 0.2, 0.4), 3, dirt=False)

    def cloth(x, y0, w, h, st, shape=None):
        n = 8 if k.lod == 0 else 3
        m = 4 if k.lod == 0 else 1
        P = [[None] * (m + 1) for _ in range(n + 1)]
        for i in range(n + 1):
            for j in range(m + 1):
                u, v = i / n, j / m
                y = y0 + w * u
                fold = 0.045 * math.sin(u * 9 + y0 * 5) * v + 0.05 * math.sin(v * 2.2 + y0) * v
                yy = y
                if shape == "shirt":
                    yy = y0 + w / 2 + (u - 0.5) * w * (1.0 if v < 0.34 else 0.62)
                P[i][j] = (x + fold, yy, line(y) - h * v * (1 + 0.03 * math.sin(u * 7)))
        for i in range(n):
            if shape == "pants" and k.lod == 0 and i in (n // 2,):
                js = range(0, 1)
            else:
                js = range(m)
            for j in js:
                q = [P[i][j + 1], P[i + 1][j + 1], P[i + 1][j], P[i][j]]
                uv = [(i / n * w * 2, -(j + 1) / m * h * 2), ((i + 1) / n * w * 2, -(j + 1) / m * h * 2), ((i + 1) / n * w * 2, -j / m * h * 2), (i / n * w * 2, -j / m * h * 2)]
                k.poly(q, st, uv, True)
                k.poly([(p[0] - 0.006, p[1], p[2]) for p in q[::-1]], st, uv[::-1], True)      # apart: equal faces would be merged
    cloth(0.28, -2.3, 1.5, 1.25, A)
    cloth(0.28, -0.6, 0.72, 0.78, B, "shirt")
    cloth(0.28, 0.3, 0.45, 0.95, C, "pants")
    cloth(0.28, 1.0, 0.72, 0.75, A.but(tint=0, col=(0.7, 0.6, 0.3)), "shirt")
    cloth(-0.28, -1.9, 0.5, 0.6, C.but(tint=0, col=(0.65, 0.65, 0.62)))
    cloth(-0.28, -1.2, 0.5, 0.6, B.but(tint=0, col=(0.12, 0.35, 0.38)))
    cloth(-0.28, -0.3, 1.7, 1.15, B.but(tint=0, col=(0.62, 0.50, 0.42)))


def chicken(k):
    """hen: body, neck, tail and legs in one smooth skin; about 38 cm high"""
    F = St("cloth", (0.4, 0.17, 0.06), 1, dirt=False)
    n = (14, 8, 4)[k.lod]

    def ring(x, z, ry, rz):
        return [(x, ry * math.cos(2 * math.pi * i / n + 0.3), z + rz * math.sin(2 * math.pi * i / n + 0.3)) for i in range(n)]
    st = [(-0.225, 0.345, 0.010, 0.030), (-0.195, 0.318, 0.028, 0.050), (-0.155, 0.283, 0.050, 0.064), (-0.105, 0.242, 0.074, 0.076), (-0.05, 0.218, 0.089, 0.086), (0.01, 0.212, 0.092, 0.089), (0.06, 0.224, 0.083, 0.086),
          (0.10, 0.252, 0.064, 0.073), (0.128, 0.290, 0.045, 0.054), (0.145, 0.325, 0.034, 0.040), (0.156, 0.355, 0.028, 0.031), (0.170, 0.378, 0.026, 0.026), (0.188, 0.380, 0.019, 0.020), (0.200, 0.376, 0.009, 0.011)]
    R = [ring(*s) for s in (st if k.lod == 0 else st[::2])]
    k.loft(R, F, ends=(True, True))
    if k.lod == 2:
        return
    for s in (-1, 1):                                   # wings: a folded shield standing off the body, three rows of feathers
        for r_, (x0, x1, z0, z1, o) in enumerate(((0.075, -0.06, 0.165, 0.272, 0.098), (0.015, -0.135, 0.180, 0.268, 0.106), (-0.05, -0.180, 0.215, 0.272, 0.104))):
            g = 1.0 - 0.22 * r_
            w_ = lambda x: 0.008 + 0.004 * r_ + max(0.02, 0.094 - 2.2 * max(0.0, -x - 0.05) ** 1.55 - 1.5 * max(0.0, x - 0.02) ** 1.5)      # noqa: E731, B023  (lies on the body, which narrows to the tail)
            q = [(x0, s * w_(x0), (z0 + z1) / 2 + 0.01), (x0 - 0.03, s * w_(x0 - 0.03) * 0.86, z1), (x1 + 0.02, s * w_(x1 + 0.02) * 0.86, z1 + 0.012), (x1, s * w_(x1), (z0 + z1) / 2 + 0.030), (x1 + 0.05, s * w_(x1 + 0.05), z0 + 0.028), (x0 - 0.03, s * w_(x0 - 0.03) * 0.95, z0)]
            k.poly(q[::-1] if s < 0 else q, F.but(col=(0.36 * g, 0.155 * g, 0.055 * g)), smooth=True, ao=1.0 - 0.13 * r_)
        k.beam((0.0, s * 0.045, 0.19), (0.0, s * 0.045, 0.125), 0.036, 0.040, F)            # thigh
        k.ball((0.186, s * 0.0175, 0.386), 0.0045, St("smooth", (0.01, 0.01, 0.01), dirt=False), n=5)
        L = St("smooth", (0.55, 0.35, 0.05), dirt=False)
        k.beam((0.0, s * 0.04, 0.15), (0.01, s * 0.045, 0.01), 0.014, 0.014, L)
        for a in (-0.5, 0, 0.5):
            k.beam((0.01, s * 0.045, 0.008), (0.05, s * 0.045 + a * 0.05, 0.006), 0.009, 0.008, L)
    for i in range(8):                                  # tail feathers, a fan of two rows
        a = 0.42 + 0.20 * (i % 4) + 0.10 * (i // 4)
        for rev in (0, 1):
            o_ = (i // 4 * 2 - 1) * (0.012 + 0.006 * (3 - i % 4))
            q = [(-0.15, o_ * 0.5, 0.285), (-0.16, o_ * 0.5, 0.325), (-0.17 - 0.10 * math.cos(a), o_, 0.335 + 0.12 * math.sin(a)), (-0.165 - 0.155 * math.cos(a), o_ * 1.3, 0.305 + 0.15 * math.sin(a)), (-0.165 - 0.12 * math.cos(a), o_, 0.265 + 0.11 * math.sin(a))]
            k.poly(q if rev else q[::-1], F.but(tint=0, col=(0.03, 0.045, 0.04)))
    RD = St("smooth", (0.55, 0.03, 0.02), dirt=False)
    for rev in (0, 1):
        q = [(0.145, 0, 0.395), (0.185, 0, 0.392), (0.18, 0, 0.415), (0.165, 0, 0.405), (0.155, 0, 0.422)]
        k.poly(q if rev else q[::-1], RD)
        q = [(0.18, 0.006, 0.36), (0.192, 0.006, 0.36), (0.186, 0.004, 0.335)]
        k.poly(q if rev else q[::-1], RD)
    k.beam((0.19, 0, 0.375), (0.218, 0, 0.368), 0.011, 0.012, St("smooth", (0.6, 0.4, 0.08), dirt=False))


def kerb(k):
    """10 m of kerb stones along y, top 13 cm above the street, street on the +x side"""
    r = k.rnd
    n = 10 if k.lod == 0 else 2 if k.lod == 1 else 1
    for i in range(n):
        g = 0.008 if k.lod == 0 else 0
        y0, y1 = -5 + 10 * i / n + g, -5 + 10 * (i + 1) / n - g
        dz, f = r.uniform(-0.012, 0.012), r.uniform(0.85, 1.1)
        c = CONC.but(col=(0.50 * f, 0.485 * f, 0.44 * f))
        k.poly([(0.08, y0, -0.3), (0.08, y1, -0.3), (0.06, y1, 0.13 + dz), (0.06, y0, 0.13 + dz)], c)
        k.poly([(0.06, y0, 0.13 + dz), (0.06, y1, 0.13 + dz), (-0.09, y1, 0.14 + dz), (-0.09, y0, 0.14 + dz)], c)
        k.poly([(-0.09, y1, -0.3), (-0.09, y0, -0.3), (-0.09, y0, 0.14 + dz), (-0.09, y1, 0.14 + dz)], c)


def tree_ring(k):
    """round bench of masonry with planks on it around a big tree"""
    n = (24, 14, 8)[k.lod]
    P = BLOCK.but(tint=0, col=(0.70, 0.66, 0.56))
    k.cyl((0, 0, -0.4), 2.2, 2.2, 0.8, P, n, cap=False, smooth=True)
    k.lathe((0, 0, 0), [(2.32, 0.40), (2.32, 0.47), (1.80, 0.48), (1.80, 0.36)], WOOD if k.lod == 0 else CONC, n)
    k.cyl((0, 0, 0.28), 1.80, 1.80, 0.06, St("stone", (0.45, 0.36, 0.26), dirt=False), n)


def well(k):
    """old village pump on a round step"""
    k.cyl((0, 0, -0.4), 1.6, 1.6, 0.55, CONC, 20 if k.lod < 2 else 10)
    k.cyl((0, 0, 0.15), 0.85, 0.85, 0.62, St("stone", (1, 1, 1)), 16 if k.lod < 2 else 8, cap=False)
    k.lathe((0, 0, 0.77), [(0.95, 0), (0.95, 0.1), (0.68, 0.1), (0.68, -0.5)], CONC, 16 if k.lod < 2 else 8)
    k.cyl((0, 0, 0.25), 0.7, 0.7, 0.02, St("smooth", (0.02, 0.035, 0.035), dirt=False), 12)
    for y in (-0.8, 0.8):
        k.box(-0.08, 0.08, y - 0.08, y + 0.08, 0.8, 2.6, WOOD)
    k.gable(-0.9, 0.9, -0.95, 0.95, 2.5, 3.2, CORR, BOARDW, over=0.25, end=0.2, rafters=False, gutter=False, vent=False)
    if k.lod < 2:
        k.cyl((0, -0.7, 2.1), 0.07, 0.07, 1.4, WOOD, 8, axis="y")
        k.pipe([(0, 0, 2.1), (0, 0, 1.15)], 0.012, BLACK, 4)
        k.cyl((0, 0, 0.92), 0.12, 0.15, 0.25, METAL, 10)


def ridge(k):
    """10 m of a ploughed garden bed along x"""
    k.loft([[(x, -0.45, -0.1), (x, -0.2, 0.10), (x, 0.2, 0.11), (x, 0.45, -0.1)][::-1] for x in (-5, -1.7, 1.6, 5)], St("stone", (0.3, 0.2, 0.13), dirt=False), close=False)


def domino_table(k):
    """table with a game of dominoes and four stools"""
    k.box(-0.42, 0.42, -0.42, 0.42, 0.70, 0.735, St("boards", (0.10, 0.32, 0.30)), bottom=True)
    for x in (-0.36, 0.36):
        for y in (-0.36, 0.36):
            k.box(x - 0.025, x + 0.025, y - 0.025, y + 0.025, 0, 0.70, WOOD)
    for i in range(4):
        k.push(yaw=90 * i)
        k.box(0.58, 0.90, -0.17, 0.17, 0.41, 0.45, WOOD, bottom=True)
        if k.lod < 2:
            for x in (0.61, 0.87):
                for y in (-0.14, 0.14):
                    k.box(x - 0.018, x + 0.018, y - 0.018, y + 0.018, 0, 0.41, WOOD)
        k.pop()
    if k.lod == 0:
        for i in range(11):
            a = 0.3 + i * 0.5
            k.push(0.05 * (i - 5), 0.07 * math.sin(a), 0.735, 90 * (i % 2) + 6 * math.sin(i * 7))
            k.box(-0.024, 0.024, -0.012, 0.012, 0, 0.009, WHITE.but(dirt=False))
            k.pop()
        for a, c in ((0.6, (0.05, 0.12, 0.03)), (2.6, (0.16, 0.07, 0.01)), (4.4, (0.05, 0.12, 0.03))):
            k.lathe((0.33 * math.cos(a), 0.33 * math.sin(a), 0.735), [(0.028, 0), (0.028, 0.12), (0.011, 0.17), (0.011, 0.21)], St("smooth", c, dirt=False), 8)


def vendor(k):
    """fruit cart with a parasol; the seller stands behind it (x < 0)"""
    for y in (-0.62, 0.62):
        k.tyre(-0.05, y, 0.33, 0.33, 0.07)
    k.box(-0.45, 0.45, -0.95, 0.95, 0.62, 0.70, St("boards", (0.5, 0.36, 0.08), 3), bottom=True)
    for s in (-1, 1):
        a, b = sorted((s * 0.45, s * 0.42))
        k.box(a, b, -0.95, 0.95, 0.70, 0.86, St("boards", (0.5, 0.36, 0.08), 3))
        a, b = sorted((s * 0.95, s * 0.92))
        k.box(-0.42, 0.42, a, b, 0.70, 0.86, St("boards", (0.5, 0.36, 0.08), 3))
    for y in (-0.8, 0.8):
        k.box(0.32, 0.38, y - 0.03, y + 0.03, 0, 0.62, WOOD)
    if k.lod == 0:
        S_ = St("smooth", (0.33, 0.33, 0.32))
        k.pipe([(-0.05, -0.68, 0.33), (-0.05, 0.68, 0.33)], 0.016, S_, 8)                    # axle, springs, shafts to push it by
        for y in (-0.5, 0.5):
            k.beam((-0.30, y, 0.60), (0.20, y, 0.60), 0.05, 0.05, WOOD)
            k.beam((-0.05, y, 0.33), (-0.05, y, 0.60), 0.05, 0.025, S_)
        for x in (-0.36, 0.36):
            k.beam((x, -0.70, 0.59), (x, -1.45, 0.76), 0.045, 0.045, WOOD)
        k.pipe([(-0.40, -1.42, 0.755), (0.40, -1.42, 0.755)], 0.017, WOOD, 7)
        for y in (-0.46, 0.0, 0.46):                                                      # slats between the kinds of fruit
            k.box(-0.42, 0.42, y - 0.008, y + 0.008, 0.70, 0.84, WOOD)
        for i, y in enumerate((-0.69, -0.23, 0.23, 0.69)):                                # price boards
            k.beam((-0.40, y, 0.84), (-0.40, y, 1.06), 0.010, 0.010, WOOD)
            k.box(-0.398, -0.388, y - 0.11, y + 0.11, 0.98, 1.12, St("smooth", (0.03, 0.045, 0.04), dirt=False), bottom=True)
            for j in range(2):
                k.box(-0.388, -0.387, y - 0.08, y - 0.01 + 0.05 * ((i + j) % 3), 1.01 + j * 0.05, 1.025 + j * 0.05, St("smooth", (0.68, 0.68, 0.62), dirt=False), bottom=True)
        k.pipe([(-0.38, -0.05, 1.92), (-0.38, 0.2, 1.98)], 0.010, S_, 6)                   # scales on a hook
        k.pipe([(-0.38, -0.05, 1.92), (-0.38, -0.05, 1.78)], 0.004, S_, 4)
        k.cyl((-0.395, -0.05, 1.70), 0.085, 0.085, 0.03, St("smooth", (0.62, 0.62, 0.58), dirt=False), 14, axis="x", bottom=True)
        for a in (0.4, 2.5, 4.6):
            k.pipe([(-0.38, -0.05, 1.62), (-0.38 + 0.13 * math.cos(a), -0.05 + 0.13 * math.sin(a), 1.42)], 0.003, S_, 4)
        k.lathe((-0.38, -0.05, 1.37), [(0.05, 0), (0.13, 0.05), (0.14, 0.055), (0.05, 0.01)], S_, 14)
        for i in range(8):                                                                # ribs of the parasol
            a = 2 * math.pi * i / 8
            k.pipe([(-0.38, 0.2, 2.33), (-0.38 + 0.65 * math.cos(a), 0.2 + 0.65 * math.sin(a), 2.225), (-0.38 + 1.24 * math.cos(a), 0.2 + 1.24 * math.sin(a), 1.965)], 0.006, S_, 4)
            k.pipe([(-0.38, 0.2, 1.90), (-0.38 + 0.65 * math.cos(a), 0.2 + 0.65 * math.sin(a), 2.22)], 0.005, S_, 4)
    F = ((0.62, 0.36, 0.03), (0.18, 0.34, 0.04), (0.62, 0.50, 0.05), (0.50, 0.08, 0.03))
    for i, f in enumerate(F):
        k.heap(0, -0.69 + i * 0.46, 0.715, 0.40, 0.215, f, size=(0.095, 0.17, 0.090, 0.090)[i], high=0.20)
    k.pipe([(-0.38, 0.2, 0.7), (-0.38, 0.2, 2.35)], 0.022, WHITE, 6)
    n = 8
    for i in range(n):                                              # panels in two colours
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        P = [(-0.38 + 1.25 * math.cos(q), 0.2 + 1.25 * math.sin(q), 1.98) for q in (a, b)]
        M = [(-0.38 + 0.65 * math.cos(q), 0.2 + 0.65 * math.sin(q), 2.24) for q in (a, b)]
        st = St("cloth", (0.55, 0.10, 0.06), 2, dirt=False) if i % 2 else St("cloth", (0.70, 0.68, 0.60), dirt=False)
        k.sheet([P[0], P[1], M[1], M[0]], 0.008, st)
        k.sheet([M[0], M[1], (-0.38, 0.2, 2.36)], 0.008, st)
        if k.lod < 2:                                               # the rim popped up 12 m away on Niedrig
            k.sheet([(P[0][0], P[0][1], 1.84), (P[1][0], P[1][1], 1.84), P[1], P[0]], 0.006, st)


def net_heap(k):
    """fishing nets in a heap with floats, two baskets and an oar"""
    st = St("cloth", (0.050, 0.062, 0.040), dirt=False)
    k.lathe((0, 0, -0.04), [(0.95, 0), (0.80, 0.14), (0.55, 0.27), (0.30, 0.34), (0.001, 0.36)], st, 11)
    k.lathe((0.55, 0.60, -0.04), [(0.60, 0), (0.46, 0.12), (0.20, 0.20), (0.001, 0.21)], st, 9)
    if k.lod < 2:
        for i in range(12):
            a = i * 2.4
            r = 0.45 + 0.4 * ((i * 7) % 5) / 5
            k.lathe((r * math.cos(a), r * math.sin(a), 0.20 - 0.18 * (r - 0.45)), [(0.001, 0), (0.05, 0.03), (0.05, 0.07), (0.001, 0.10)], St("smooth", (0.62, 0.20, 0.03) if i % 3 else (0.6, 0.58, 0.5), dirt=False), 7)
        for x, y in ((-0.95, 0.75), (-0.6, 1.1)):
            k.lathe((x, y, 0), [(0.20, 0), (0.27, 0.30), (0.25, 0.30), (0.19, 0.04), (0.001, 0.04)], St("cloth", (0.40, 0.27, 0.12), dirt=False), 12)
        k.beam((-1.3, -0.9, 0.03), (1.2, -0.75, 0.10), 0.05, 0.04, WOOD)

