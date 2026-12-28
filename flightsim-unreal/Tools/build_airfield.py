"""Buildings and equipment of the airfield (used by build_buildings.py), built with kitmesh.K. Front = +x, towards the apron."""
import math

from build_houses import D, W, chair, meter, petrol_pump, pot
from kitmesh import (ACC, BLACK, BLOCK, BOARDW, CLOTH, CONC, CORR, DARKM, GLASS, INSIDE, METAL, PLAST, ROOF, RUST, STONE, St, TRIM, WALL, WHITE, WOOD)

SHEET = St("box", (0.37, 0.41, 0.405))
STEEL = St("smooth", (0.20, 0.23, 0.24))
BLUE = St("smooth", (0.06, 0.13, 0.22))
YEL = St("smooth", (0.62, 0.42, 0.03))
DRUMS = ((0.05, 0.16, 0.30), (0.35, 0.05, 0.03), (0.06, 0.22, 0.12), (0.45, 0.33, 0.04))


def drums(k, x, y, z, cols, step=0.62, along="y"):
    for i, c in enumerate(cols):
        p = (x, y + i * step, z) if along == "y" else (x + i * step, y, z)
        k.cyl(p, 0.29, 0.29, 0.88, RUST.but(col=DRUMS[c]), 14)
        if k.lod == 0:
            for h in (0.29, 0.58):
                k.cyl((p[0], p[1], h + z), 0.302, 0.302, 0.03, RUST.but(col=DRUMS[c]), 14, cap=False)


def hall(k, x0, x1, y0, y1, ze, zr, doors, wall, number, trim=BLUE, leaves=(0.5, 0.5), sign=None):
    """portal frame hangar, gable towards the apron, sliding doors on rails. doors: (width, height); leaves: how far each side is open (0..1)"""
    dw, dh = doors
    p = 0.75                                            # masonry base
    k.box(x0, x1 + 0.4, y0, y1, -1.9, -0.02, CONC)            # its top lies well below the floor, otherwise the two flicker
    for a, c, d, e in ((x0, x1, y0 - 0.02, y0 + 0.2), (x0, x1, y1 - 0.2, y1 + 0.02), (x0 - 0.02, x0 + 0.2, y0, y1), (x1 - 0.2, x1 + 0.02, y0, -dw / 2), (x1 - 0.2, x1 + 0.02, dw / 2, y1)):
        k.box(a, c, d, e, -1.9, p, BLOCK, bottom=False)
        k.box(a - 0.03, c + 0.03, d - 0.03, e + 0.03, p, p + 0.06, CONC, bottom=True)
    for a, c, d, e in ((x0 - 0.8, x0, y0 - 0.8, y1 + 0.8), (x0, x1, y0 - 0.8, y0), (x0, x1, y1, y1 + 0.8)):      # strip of concrete round the foot
        k.box(a, c, d, e, -1.2, 0.04, CONC)
    k.eave = ze
    L, D_ = y1 - y0, x1 - x0
    win = [dict(u=2.2 + i * 4.4, z=3.0, w=2.6, h=0.9, kind="shop", pane=2.3, t=0.07) for i in range(int(D_ / 4.4))]
    gate = [dict(u=L / 2, z=p + 0.06, w=dw, h=dh - p - 0.06, kind="hole")]
    z = p + 0.06
    k.wall((x1, y1), (x0, y1), z, ze, wall, win, 0.08, trim)
    k.wall((x0, y0), (x1, y0), z, ze, wall, win, 0.08, trim)
    k.wall((x0, y1), (x0, y0), z, ze, wall, [dict(u=L * 0.3, z=3.0, w=2.6, h=0.9, kind="shop", pane=2.3, t=0.07), dict(u=L * 0.7, z=3.0, w=2.6, h=0.9, kind="shop", pane=2.3, t=0.07)], 0.08, trim)
    k.wall((x1, y0), (x1, y1), z, ze, wall, [dict(gate[0], kind="none", casing=False)], 0.08, trim)
    zm = (y0 + y1) / 2
    for X, s in ((x1, 1), (x0, -1)):                    # closed gables
        t = [(X, y0, ze), (X, y1, ze), (X, zm, zr)]
        k.solid([(X - s * o, y, z_) for _, y, z_ in t for o in (0, 0.2)])
        k.poly(t if s > 0 else [t[1], t[0], t[2]], wall)
        if k.lod < 2:                                   # glazed light under the ridge
            glazing(k, X, zm - 1.35, zm + 1.35, zr - 1.75, zr - 0.95, 5, 2, trim, s)
    roof_ = lambda u: min(zr, ze + (zr - ze) * (1 - abs(u - L / 2) / (L / 2))) - 0.06      # noqa: E731
    wgap = [(q["u"] - q["w"] / 2 - 0.08, q["u"] + q["w"] / 2 + 0.08, q["z"] - 0.1, q["z"] + q["h"] + 0.1) for q in win]
    top_ = (L / 2 - 1.45, L / 2 + 1.45, zr - 1.95, zr - 0.8)
    ribs(k, (x1, y0), (x1, y1), z, roof_, wall, [(L / 2 - dw / 2 - 0.1, L / 2 + dw / 2 + 0.1, 0, dh + 0.3), top_] + ([(L / 2 - 3.8, L / 2 + 3.8, dh + 0.3, dh + 1.45)] if sign else [(L / 2 - 1.25, L / 2 + 1.25, (dh + zr) / 2 - 0.35, (dh + zr) / 2 + 1.0)]))
    ribs(k, (x0, y1), (x0, y0), z, roof_, wall, [(L * f - 1.4, L * f + 1.4, 2.9, 4.0) for f in (0.3, 0.7)] + [top_])
    ribs(k, (x1, y1), (x0, y1), z, lambda u: ze - 0.05, wall, wgap)
    ribs(k, (x0, y0), (x1, y0), z, lambda u: ze - 0.05, wall, wgap)
    if k.lod < 2:                                       # inside faces
        In = wall.but(col=(0.36, 0.37, 0.35), tint=0)        # painted white inside: the light from the door reaches the back
        e = 0.05
        k.poly([(x1, y0 + e, z), (x0, y0 + e, z), (x0, y0 + e, ze), (x1, y0 + e, ze)], In, ao=0.85)
        k.poly([(x0, y1 - e, z), (x1, y1 - e, z), (x1, y1 - e, ze), (x0, y1 - e, ze)], In, ao=0.85)
        k.poly([(x0 + e, y0, z), (x0 + e, y1, z), (x0 + e, y1, ze), (x0 + e, zm, zr), (x0 + e, y0, ze)], In, ao=0.8)
        k.poly([(x0, y0, 0.12), (x1 + 0.4, y0, 0.12), (x1 + 0.4, y1, 0.12), (x0, y1, 0.12)], CONC.but(col=(0.25, 0.245, 0.23), dirt=False), ao=0.95)
        k.poly([(x1 + 0.4, y0, 0.12), (x1 + 1.1, y0, 0.0), (x1 + 1.1, y1, 0.0), (x1 + 0.4, y1, 0.12)], CONC, ao=0.95)            # ramp at the door
        for i in range(26 if k.lod == 0 else 0):            # oil, paint and tyre marks on the floor
            sx, sy, sr = k.rnd.uniform(x0 + 1.5, x1 - 0.5), k.rnd.uniform(y0 + 1.5, y1 - 1.5), k.rnd.choice((0.18, 0.3, 0.45, 0.9))
            ph = k.rnd.uniform(0, 6)
            g_ = k.rnd.uniform(0.035, 0.13)
            k.poly([(sx + sr * (1 + 0.28 * math.sin(3 * q + ph)) * math.cos(q), sy + sr * (0.8 + 0.25 * math.sin(2 * q + ph)) * math.sin(q), 0.128 + 0.0015 * i) for q in [j * math.pi / 7 for j in range(14)]],
                   CONC.but(col=(g_, g_ * 0.95, g_ * 0.85), dirt=False), ao=0.95)
        for s in (-1, 1):
            k.poly([(x0 + 4, s * 1.25 - 0.11, 0.126), (x1 + 0.3, s * 1.25 - 0.11, 0.126), (x1 + 0.3, s * 1.25 + 0.11, 0.126), (x0 + 4, s * 1.25 + 0.11, 0.126)], CONC.but(col=(0.17, 0.165, 0.155), dirt=False), ao=0.95)
        k.quiet += 1
        n = max(3, int(D_ / 4.4))
        for i in range(n + 1):                          # frames with lattice
            x = x0 + 0.25 + (D_ - 0.5) * i / n
            for s in (-1, 1):
                ye = zm + s * (L / 2 - 0.22)
                k.box(x - 0.09, x + 0.09, min(ye, ye - s * 0.3), max(ye, ye - s * 0.3), 0.06, ze - 0.1, STEEL, top=False, ao=0.8)
                k.beam((x, ye, ze - 0.12), (x, zm, zr - 0.15), 0.12, 0.2, STEEL)
                k.beam((x, ye, ze - 0.55), (x, zm, ze - 0.15 + (zr - ze) * 0.35), 0.10, 0.12, STEEL)
                if k.lod == 0:
                    for q in range(5):
                        a, b = q / 5, (q + 0.5) / 5
                        up = lambda f: (x, ye + (zm - ye) * f, ze - 0.12 + (zr - ze) * f)      # noqa: E731
                        lo = lambda f: (x, ye + (zm - ye) * f, ze - 0.55 + (0.40 + (zr - ze) * 0.35) * f)      # noqa: E731
                        k.beam(up(a), lo(b), 0.05, 0.05, STEEL)
                        k.beam(lo(b), up((q + 1) / 5), 0.05, 0.05, STEEL)
        if k.lod == 0:
            for f in (0.2, 0.45, 0.7, 0.95):            # purlins
                for s in (-1, 1):
                    y = zm + s * L / 2 * (1 - f)
                    k.beam((x0, y, ze + (zr - ze) * f - 0.06), (x1, y, ze + (zr - ze) * f - 0.06), 0.06, 0.1, STEEL)
        k.quiet -= 1
    k.eave = None
    k.gable(x0, x1, y0, y1, ze, zr, CORR.but(tint=0, col=(0.45, 0.45, 0.43)), wall, over=0.35, end=0.3, fascia=trim, rafters=False, wall_ends=False)
    # corner and door posts, rail, doors
    for y in (y0, y1):
        for X in (x0, x1):
            k.box(X - 0.06, X + 0.06, y - 0.06, y + 0.06, 0, ze, trim, top=False)
    k.box(x1 + 0.02, x1 + 0.34, y0 + 0.2, y1 - 0.2, dh, dh + 0.28, trim, bottom=True)
    leaf = SHEET.but(col=(0.44, 0.50, 0.50))
    for s, o in ((-1, leaves[0]), (1, leaves[1])):
        w = dw / 4
        for i in range(2):                              # two leaves on two tracks per side
            sh = o * (w * (2 - i) - 0.0)
            c = s * (w * (i + 0.5)) + s * min(sh, y1 - w * (i + 0.5) - 0.3)
            xo = x1 + 0.10 + 0.11 * i
            a, b = c - w / 2 - 0.05, c + w / 2 + 0.05
            k.box(xo, xo + 0.07, a, b, 0.08, dh, leaf, bottom=False)
            ribs(k, (xo + 0.07, a + 0.10), (xo + 0.07, b - 0.10), 0.27, lambda u: dh - 0.05, leaf, [(0, b - a, dh / 2 - 0.1, dh / 2 + 0.1)], 0.3, laps=False)      # noqa: B023
            if k.lod < 2:
                for q in ((a, a + 0.12, 0.08, dh), (b - 0.12, b, 0.08, dh), (a, b, 0.08, 0.26), (a, b, dh / 2 - 0.08, dh / 2 + 0.08)):
                    k.box(xo + 0.07, xo + 0.095, *q, trim, bottom=True)
                k.box(xo + 0.095, xo + 0.14, c - s * w * 0.38 - 0.03, c - s * w * 0.38 + 0.03, 1.0, 1.4, YEL)
    if k.lod == 0:
        k.box(x1 + 0.4, x1 + 0.46, y0 + 0.2, y1 - 0.2, 0.10, 0.135, STEEL)
        for y in (-dw / 2, dw / 2):                     # guard posts and lamps
            k.cyl((x1 + 0.8, y, 0), 0.09, 0.09, 1.0, YEL, 10)
            k.pipe([(x1 + 0.05, y, dh + 0.75), (x1 + 0.75, y, dh + 0.95)], 0.03, METAL, 5)
            k.cyl((x1 + 0.75, y, dh + 0.72), 0.24, 0.07, 0.22, STEEL, 12, bottom=True)
    if number:
        k.sign(number, 2.2, 1.1, x1 + 0.06, 0, (dh + zr) / 2 - 0.25)
    if sign:
        k.sign(sign, 7.2, 0.9, x1 + 0.08, 0, dh + 0.42)


def ribs(k, p0, p1, zlo, zhi, st, gaps=(), pitch=0.4, o0=0.0, laps=True):
    """raised profile of steel sheets on a wall from p0 to p1 (outside on the right hand), as real relief. zhi: height as a function of the way
    from p0; gaps: (u0, u1, z0, z1) of windows and doors. Only LOD 0 has it, the texture carries on behind"""
    if k.lod:
        return
    k.quiet += 1
    L = math.dist(p0, p1)
    d = ((p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L)
    n = (d[1], -d[0])
    P = lambda u, o, z: (p0[0] + d[0] * u + n[0] * (o + o0), p0[1] + d[1] * u + n[1] * (o + o0), z)      # noqa: E731
    rust = St("rust", (0.30, 0.16, 0.09))
    m = int((L - 0.2) / pitch)
    for i in range(m + 1):
        u = 0.1 + i * pitch
        spans = [(zlo, zhi(u))]
        for u0, u1, z0, z1 in gaps:
            if u0 - 0.12 < u < u1 + 0.12:
                spans = [q for a, b in spans for q in ((a, min(b, z0)), (max(a, z1), b)) if q[1] - q[0] > 0.12]
        for a, b in spans:
            cut = a + (k.rnd.uniform(0.15, 0.9) if a == zlo and k.rnd.random() < 0.3 else 0.0)
            for z0, z1, s in ((a, cut, rust), (cut, b, st)):
                if z1 - z0 < 0.02:
                    continue
                for (u0, h0), (u1, h1) in (((-0.075, 0.0), (-0.040, 0.050)), ((-0.040, 0.050), (0.040, 0.050)), ((0.040, 0.050), (0.075, 0.0))):
                    k.poly([P(u + u0, h0, z0), P(u + u1, h1, z0), P(u + u1, h1, z1), P(u + u0, h0, z1)], s, ao=0.62 if h0 != h1 else 1.0)
            if b - a > 1.0 and k.rnd.random() < 0.42:                          # rust runs down from a screw or a lap
                zt_, ln_, w_ = k.rnd.choice((b - 0.08, a + (b - a) * k.rnd.uniform(0.4, 0.95), a + 2.1 if b > a + 2.3 else b - 0.1)), k.rnd.uniform(0.25, 1.1), k.rnd.uniform(0.010, 0.026)
                k.poly([P(u - w_ * 0.3, 0.0525, max(a, zt_ - ln_)), P(u + w_ * 0.2, 0.0525, max(a, zt_ - ln_ * 0.8)), P(u + w_, 0.0525, zt_ - 0.03), P(u + w_ * 0.5, 0.0525, zt_), P(u - w_, 0.0525, zt_ - 0.01)], rust)
    if laps:                                            # the upper sheets lie over the lower ones; the edge throws a line of shade
        z = zlo + 2.1
        while z < max(zhi(u) for u in (0, L / 2, L)) - 0.4:
            u = 0.05
            while u < L - 0.1:
                w = min(1.98, L - 0.05 - u)
                if zhi(u) > z + 0.1 and zhi(u + w) > z + 0.1 and not any(u0 - 0.1 < u + w and u1 + 0.1 > u and z0 - 0.05 < z < z1 + 0.05 for u0, u1, z0, z1 in gaps):
                    dz, o = k.rnd.uniform(-0.03, 0.03), k.rnd.uniform(0.054, 0.066)
                    k.poly([P(u, 0.0, z + dz - 0.012), P(u + w, 0.0, z + dz - 0.012), P(u + w, o, z + dz), P(u, o, z + dz)][::-1], st, ao=0.25)
                    k.poly([P(u, o, z + dz), P(u + w, o, z + dz), P(u + w, 0.0, z + dz + 0.10), P(u, 0.0, z + dz + 0.10)], rust if k.rnd.random() < 0.22 else st, ao=0.95)
                u += 2.0
            z += 2.1
    k.quiet -= 1


def glazing(k, x, y0, y1, z0, z1, nx, nz, frame, s=1):
    """framed window on a wall facing +x (s = -1: -x): frame with depth, bars, panes set back, a sill"""
    t = 0.07
    X = lambda a, b: (min(x + s * a, x + s * b), max(x + s * a, x + s * b))      # noqa: E731
    k.rnd_pane = 2.3
    q = [(x + s * 0.02, y0, z0), (x + s * 0.02, y1, z0), (x + s * 0.02, y1, z1), (x + s * 0.02, y0, z1)]
    uv = [(0, 0), (nx, 0), (nx, nz), (0, nz)]
    k.poly(q if s > 0 else q[::-1], GLASS, uv if s > 0 else uv[::-1])
    for a in ((y0 - t, y1 + t, z0 - t, z0), (y0 - t, y1 + t, z1, z1 + t), (y0 - t, y0, z0, z1), (y1, y1 + t, z0, z1)):
        k.box(*X(0, 0.09), *a, frame, bottom=True)
    if k.lod == 0:
        for i in range(1, nx):
            y = y0 + (y1 - y0) * i / nx
            k.box(*X(0.01, 0.06), y - 0.022, y + 0.022, z0, z1, frame)
        for i in range(1, nz):
            z = z0 + (z1 - z0) * i / nz
            k.box(*X(0.01, 0.055), y0, y1, z - 0.02, z + 0.02, frame, bottom=True)
        k.box(*X(0, 0.17), y0 - 0.12, y1 + 0.12, z0 - t - 0.05, z0 - t, frame, bottom=True)


def bench_tools(k, x, y, yaw):
    """work bench with a tool wall"""
    v_ = int(abs(x * 1.7 + y * 2.3))                       # no two benches alike
    k.push(x, y, 0.06, yaw)
    k.box(-0.38, 0.40, -1.65, 1.65, 0.82, 0.91, WOOD, bottom=True)
    k.box(-0.34, 0.30, -1.5, 1.5, 0.22, 0.26, WOOD, bottom=True)
    k.box(-0.34, 0.34, 0.35, 1.45, 0.30, 0.81, St("smooth", (0.075, 0.085, 0.09), dirt=False), bottom=True)      # drawers
    for a in (-1.5, 0, 1.5):
        k.box(-0.3, 0.3, a - 0.05, a + 0.05, 0, 0.82, STEEL)
    k.box(-0.42, -0.38, -1.7, 1.7, 1.05, 2.0, WOOD.but(col=(0.62, 0.58, 0.52)))
    if k.lod == 0:
        for i in range(4):                              # fronts and handles of the drawers
            k.box(0.34, 0.36, 0.38, 1.42, 0.32 + i * 0.12, 0.42 + i * 0.12, St("smooth", ((0.16, 0.05, 0.035), (0.05, 0.075, 0.11), (0.09, 0.095, 0.09))[v_ % 3], dirt=False), bottom=True)
            k.box(0.36, 0.385, 0.75, 1.05, 0.375 + i * 0.12, 0.39 + i * 0.12, METAL, bottom=True)
        for i, y_ in enumerate((-1.2, -0.75, -0.3, 0.05)):      # cans, a box, a grinder below
            k.cyl((0.0, y_, 0.26), 0.10 + 0.02 * (i % 2), 0.10 + 0.02 * (i % 2), 0.26 + 0.05 * (i % 3), St("smooth", ((0.07, 0.10, 0.14), (0.19, 0.17, 0.12), (0.05, 0.09, 0.06), (0.10, 0.09, 0.085))[i], dirt=False), 10)
        for i in range(17):                             # tools: spanners in a row by size, hammers, saws, pliers
            q, kind = -1.55 + i * 0.185, (i * (1 + v_ % 2) + v_) % 5
            if (i + v_) % (7 + v_ % 3) == 3:             # taken down and not put back
                continue
            zt = 1.88 - 0.02 * (i % 3)
            hd, gr = St("smooth", (0.24, 0.25, 0.26), dirt=False), St("smooth", ((0.10, 0.06, 0.035), (0.16, 0.05, 0.03), (0.04, 0.05, 0.06))[i % 3], dirt=False)
            ln = 0.20 + 0.03 * ((i + 2 * v_) % 6)
            if kind in (0, 1, 3):                       # spanner: shaft and two jaws
                k.box(-0.375, -0.355, q - 0.012, q + 0.012, zt - ln, zt, hd)
                for z_ in (zt - ln, zt):
                    k.box(-0.375, -0.350, q - 0.032, q + 0.032, z_ - 0.03, z_ + 0.03, hd, bottom=True)
            elif kind == 2:                             # hammer
                k.box(-0.375, -0.350, q - 0.013, q + 0.013, zt - 0.34, zt - 0.03, gr)
                k.box(-0.38, -0.33, q - 0.075, q + 0.065, zt - 0.05, zt + 0.01, hd, bottom=True)
            else:                                       # saw
                k.poly([(-0.355, q - 0.05, zt - 0.42), (-0.355, q + 0.05, zt - 0.42), (-0.355, q + 0.09, zt - 0.05), (-0.355, q - 0.09, zt - 0.05)], hd)
                k.box(-0.375, -0.345, q - 0.06, q + 0.06, zt - 0.07, zt + 0.05, gr, bottom=True)
        k.box(-0.40, -0.12, -1.7, 1.7, 2.06, 2.10, WOOD, bottom=True)      # shelf over it with tins
        for i in range(9):
            if (i * 3 + v_) % 5 == 0:
                continue
            k.cyl((-0.26, -1.5 + i * 0.36 + 0.05 * (i % 3), 2.10), 0.07 + 0.015 * (i % 3), 0.07 + 0.015 * (i % 3), 0.15 + 0.05 * (i % 4), St("smooth", ((0.20, 0.19, 0.17), (0.06, 0.09, 0.13), (0.17, 0.10, 0.03), (0.13, 0.04, 0.03))[(i + v_) % 4], dirt=False), 9)
        k.box(0.20, 0.42, -0.25, -0.07, 0.91, 1.08, St("smooth", (0.05, 0.08, 0.13), dirt=False))      # vice
        k.box(0.42, 0.50, -0.25, -0.07, 0.93, 1.08, STEEL, bottom=True)
        k.pipe([(0.46, -0.16, 0.99), (0.62, -0.16, 0.99)], 0.018, METAL, 6)
        k.pipe([(0.60, -0.16, 0.86), (0.60, -0.16, 1.12)], 0.010, METAL, 5)
        o_ = 0.0 if v_ % 2 else 1.6
        k.chamfer(-0.2, 0.15, -1.35 + o_, -0.85 + o_, 0.91, 1.10, St("smooth", (0.22, 0.04, 0.03), dirt=False), 0.03)
        k.box(-0.1, 0.12, 0.6, 0.8, 0.9, 1.1, STEEL)
    k.pop()


def hangar(k):
    """the big hangar, doors half open, somebody works inside"""
    x0, x1, y0, y1 = -12.0, 10.0, -11.0, 11.0
    hall(k, x0, x1, y0, y1, 5.6, 8.3, (15.0, 4.7), SHEET, None, leaves=(0.95, 0.55), sign="platz")
    bench_tools(k, x0 + 0.8, 3.0, 0)
    bench_tools(k, 2.0, y1 - 0.9, -90)
    drums(k, 6.5, y0 + 0.7, 0.06, (0, 1, 0), along="x")
    k.box(-3, -1.8, y1 - 1.0, y1 - 0.5, 0.06, 1.1, St("smooth", (0.45, 0.05, 0.03)))            # tool cabinet
    for i in range(6):
        k.crate(x0 + 1.0 + 0.9 * (i % 3), y0 + 1.1, 0.06 + 0.5 * (i // 3), 0.8, 0.6, 0.45, yaw=7 * i)
    if k.lod < 2:                                       # step ladder
        for s in (-1, 1):
            k.beam((3.0, -9.0 + s * 0.3, 0.06), (3.6, -9.0 + s * 0.2, 2.2), 0.05, 0.03, YEL)
            k.beam((4.2, -9.0 + s * 0.3, 0.06), (3.62, -9.0 + s * 0.2, 2.2), 0.05, 0.03, YEL)
        for i in range(6):
            k.box(3.02 + i * 0.1, 3.14 + i * 0.1, -9.28, -8.72, 0.35 + i * 0.33, 0.38 + i * 0.33, YEL, bottom=True)
    # shelf with boxes, tyres, a trolley with tools, an engine on its stand
    for z in (0.5, 1.15, 1.8):
        k.box(x0 + 0.5, x0 + 1.05, 5.6, 9.8, z, z + 0.05, STEEL, bottom=True)
    for y in (5.6, 7.7, 9.8):
        for x in (x0 + 0.52, x0 + 1.03):
            k.box(x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0.06, 2.2, STEEL)
    if k.lod < 2:
        for i in range(13):
            z = (0.55, 1.2, 1.85)[i % 3]
            y = 5.9 + 0.28 * i
            k.box(x0 + 0.6, x0 + 0.95, y, y + 0.24, z, z + 0.2 + 0.05 * (i % 4), St("smooth", ((0.24, 0.16, 0.085), (0.07, 0.10, 0.14), (0.20, 0.13, 0.07), (0.22, 0.20, 0.165))[i % 4], dirt=False))
        for i in range(3):
            k.cyl((7.2, y1 - 1.0, 0.06 + 0.2 * i), 0.33, 0.33, 0.19, St("smooth", (0.03, 0.03, 0.03), dirt=False), 14)
        k.box(4.6, 5.2, y1 - 1.7, y1 - 0.9, 0.2, 0.95, St("smooth", (0.45, 0.05, 0.03), dirt=False), bottom=True)
        for i in range(4):
            k.box(4.57, 4.6, y1 - 1.66, y1 - 0.94, 0.26 + 0.17 * i, 0.40 + 0.17 * i, METAL)
        k.box(-8.2, -7.0, -8.4, -7.7, 0.06, 0.16, YEL)
        k.box(-7.7, -7.5, -8.15, -7.95, 0.16, 0.9, YEL)
        k.cyl((-7.9, -8.05, 1.1), 0.22, 0.22, 0.6, METAL, 10, axis="x")
        for s in (-1, 1):
            k.box(-7.75, -7.45, -8.05 + min(0, s * 0.42), -8.05 + max(0, s * 0.42), 0.98, 1.22, STEEL, bottom=True)
        for x in (-8, -3, 2, 7):                            # lamps under the roof
            for y in (-4.5, 4.5):
                k.box(x - 0.7, x + 0.7, y - 0.12, y + 0.12, 5.35, 5.45, St("smooth", (0.10, 0.10, 0.10), dirt=False), bottom=True)
    # the back wall is what one sees through the door: benches with tool boards, high shelves, a board with notes, cables, hose, lamps
    bench_tools(k, x0 + 0.85, -4.6, 0)
    bench_tools(k, x0 + 0.85, -0.9, 0)
    if k.lod < 2:
        for y0_ in (-9.9, -7.9):
            for z in (0.35, 1.0, 1.65, 2.3):
                k.box(x0 + 0.35, x0 + 0.95, y0_, y0_ + 1.8, z, z + 0.05, STEEL, bottom=True)
            for y in (y0_, y0_ + 1.8):
                for x in (x0 + 0.38, x0 + 0.92):
                    k.box(x - 0.03, x + 0.03, y - 0.03, y + 0.03, 0.06, 2.75, STEEL)
            for i in range(14 if k.lod == 0 else 6):
                y, z, w_ = y0_ + 0.1 + (i % 5) * 0.33, (0.40, 1.05, 1.70, 2.35)[i // 4 % 4], k.rnd.uniform(0.16, 0.30)
                hh, x_ = k.rnd.uniform(0.18, 0.44), x0 + k.rnd.uniform(0.42, 0.56)
                s_ = St("smooth", k.rnd.choice(((0.17, 0.115, 0.065), (0.06, 0.08, 0.10), (0.14, 0.095, 0.055), (0.17, 0.155, 0.13), (0.065, 0.085, 0.065), (0.11, 0.05, 0.035))), dirt=False)
                if i % 4 == 1:
                    for j_ in range(2):
                        k.cyl((x_ + 0.18, y + 0.09 + j_ * 0.16, z), 0.075, 0.075, hh * 0.7, s_, 9)
                elif i % 4 == 3:                        # wheels standing on the shelf
                    k.cyl((x_ + 0.22, y, z + 0.20), 0.20, 0.20, 0.12, BLACK.but(dirt=False), 14, axis="y", bottom=True)
                    k.cyl((x_ + 0.22, y - 0.004, z + 0.20), 0.10, 0.10, 0.128, STEEL.but(dirt=False), 10, axis="y", bottom=True)
                else:
                    k.box(x_, x_ + 0.36, y, y + w_, z, z + hh, s_)
                    if k.lod == 0:                      # lid and label
                        k.box(x_ - 0.01, x_ + 0.375, y - 0.01, y + w_ + 0.01, z + hh, z + hh + 0.03, s_)
                        k.box(x_ + 0.36, x_ + 0.364, y + w_ * 0.25, y + w_ * 0.75, z + hh * 0.35, z + hh * 0.65, WHITE.but(col=(0.42, 0.40, 0.34), dirt=False))
        k.box(x0 + 0.10, x0 + 0.14, 1.4, 2.5, 2.1, 2.9, WOOD)      # notes, a calendar
        for i, (y, z, w_, h_) in enumerate(((1.5, 2.5, 0.21, 0.30), (1.8, 2.25, 0.21, 0.30), (2.08, 2.45, 0.30, 0.38), (1.55, 2.16, 0.16, 0.22))):
            k.box(x0 + 0.14, x0 + 0.15, y, y + w_, z, z + h_, St("smooth", (0.62, 0.60, 0.52) if i != 2 else (0.20, 0.34, 0.42), dirt=False))
        for i in range(3):                                          # hose reel and a cable run along the wall
            k.cyl((x0 + 0.12 + 0.05 * i, 5.1, 1.6), 0.26, 0.26, 0.04, St("smooth", (0.45, 0.10, 0.04), dirt=False), 12, axis="x")
        k.pipe([(x0 + 0.12, -10.0, 3.0), (x0 + 0.12, 10.0, 3.0)], 0.02, BLACK, 4)
        for y in (-9.0, -4.6, -0.9, 7.7):
            k.pipe([(x0 + 0.12, y, 3.0), (x0 + 0.12, y, 2.05)], 0.015, BLACK, 4)
        for x, y in ((x0 + 1.6, -4.6), (x0 + 1.6, -0.9), (x0 + 1.7, 7.7), (-1.0, 0.0)):      # tin shades with a cable over the benches
            k.pipe([(x, y, 5.6), (x, y, 3.55)], 0.012, BLACK, 3)
            k.cyl((x, y, 3.32), 0.30, 0.06, 0.22, St("smooth", (0.08, 0.16, 0.12), dirt=False), 12, bottom=False)
        for i in range(5):                                          # wheel chocks, a jack, a drip tray, an engine cowling on the floor
            k.box(-3.0 + 0.5 * i, -2.7 + 0.5 * i, -6.9, -6.6, 0.12, 0.26, YEL, bottom=False)
        k.box(-6.2, -5.3, -5.6, -4.9, 0.12, 0.17, STEEL)
        k.chamfer(-9.3, -8.3, 3.6, 4.7, 0.12, 0.62, WHITE, 0.12)
    for x in (-9.0, -4.0, 1.0, 6.0):                                 # turning ventilators on the ridge
        k.cyl((x, 0.0, 8.15), 0.20, 0.20, 0.50, METAL, 10)
        k.cyl((x, 0.0, 8.65), 0.36, 0.20, 0.34, METAL, 12, bottom=True)
    # along the outside of the front
    drums(k, x1 + 0.65, 8.7, 0, (2, 0, 3))
    k.push(x1, 0, 0)
    k.sign("rauch", 1.5, 0.38, 0.05, -9.4, 1.9)
    k.box(0.03, 0.22, -10.2, -9.95, 1.0, 1.55, St("smooth", (0.5, 0.03, 0.02)))
    k.cyl((0.35, -8.5, 0.05), 0.09, 0.09, 0.5, St("smooth", (0.5, 0.03, 0.02)), 10)
    k.pop()
    k.box(x1 + 0.5, x1 + 1.5, -10.6, -9.4, 0.0, 0.14, WOOD)
    k.crate(x1 + 1.0, -10.0, 0.14, 0.9, 0.9, 0.7, yaw=6)
    # lean-to workshop on the side
    k.eave = 2.9
    k.wall((x1 - 6, y0 - 4.2), (x1 - 0.5, y0 - 4.2), -0.4, 2.7, BLOCK.but(col=(0.62, 0.60, 0.52)), [W(1.4, 1.1, 1.2, 1.1, 0), W(4.0, 1.1, 1.2, 1.1, 0)])
    k.wall((x1 - 0.5, y0 - 4.2), (x1 - 0.5, y0), -0.4, 2.7, BLOCK.but(col=(0.62, 0.60, 0.52)), [W(1.2, 1.1, 1.2, 1.1, 0), D(3.1, 0.05, 1.0)], shut=St("smooth", (0.06, 0.13, 0.22)))
    k.wall((x1 - 6, y0), (x1 - 6, y0 - 4.2), -0.4, 2.7, BLOCK.but(col=(0.62, 0.60, 0.52)))
    k.eave = None
    k.push(0, y0, 0, -90)
    k.lean(0, 4.7, x1 - 6.3, x1 - 0.2, 3.55, 2.75, CORR.but(tint=0, col=(0.45, 0.45, 0.43)))
    k.pop()
    for xx in (x1 - 0.5, x1 - 6):                       # triangle between wall and lean-to roof
        t = [(xx, y0 - 4.2, 2.7), (xx, y0, 2.7), (xx, y0, 3.5), (xx, y0 - 4.2, 2.78)]
        k.poly(t if xx > x1 - 1 else t[::-1], BLOCK.but(col=(0.62, 0.60, 0.52)))


def hangar_small(k):
    """second, older hall for two aircraft, doors nearly closed"""
    w = SHEET.but(col=(0.30, 0.40, 0.34), sl="corr")
    hall(k, -7.0, 6.0, -7.5, 7.5, 4.3, 6.2, (10.5, 3.7), w, "halle2", trim=St("smooth", (0.62, 0.60, 0.52)), leaves=(0.35, 0.0))
    drums(k, 6.6, 6.0, 0, (1, 3))
    k.crate(6.8, -6.6, 0, 0.8, 0.6, 0.5, yaw=12)
    if k.lod < 2:                                       # old propeller on the wall
        for s in (-1, 1):
            k.beam((6.12, -6.2, 2.4), (6.12, -6.2 + s * 0.25, 2.4 + s * 0.85), 0.14, 0.03, WOOD, up=(1, 0, 0))


def terminal(k):
    """airport office and waiting room with a veranda"""
    x0, x1, y0, y1 = -4.5, 3.0, -9.5, 9.5
    b, ze = 0.25, 3.5
    P = PLAST.but(tint=0, col=(0.60, 0.53, 0.39))
    k.box(x0 - 0.05, x1 + 2.6, y0 - 0.05, y1 + 0.05, -0.6, b, CONC)
    k.eave = ze
    S = St("boards", (0.08, 0.22, 0.32))
    k.body(x0, x1, y0, y1, b, ze, P, {"x+": [W(1.6, 1.1, 1.6, 1.4, 0), D(3.8, b, 1.0, leaf=S), W(6.0, 1.1, 1.6, 1.4, 0), dict(u=9.5, z=b, w=2.6, h=2.5, kind="open"), W(13.0, 1.1, 1.8, 1.4, 0), W(15.4, 1.1, 1.8, 1.4, 0), D(17.6, b, 1.0, leaf=S)],
                                   "x-": [W(2 + i * 3.0, 1.2, 1.2, 1.2, 0) for i in range(6)], "y+": [W(2, 1.2), W(5.2, 1.2)], "y-": [W(2, 1.2), W(5.2, 1.2)]}, shut=S, reveal=0.2)
    k.eave = None
    R = CORR.but(tint=0, col=(0.10, 0.22, 0.30))
    k.hip(x0, x1 + 2.0, y0, y1, ze + 0.1, ze + 2.5, R, over=0.6)
    for i in range(7):
        y = y0 + 0.2 + (y1 - y0 - 0.4) * i / 6
        k.box(x1 + 1.85, x1 + 2.05, y - 0.1, y + 0.1, b, ze - 0.05, WHITE, top=False)
        k.bracket(x1 + 1.95, y, ze - 0.1, [(0, s) for s in (-1, 1) if y0 + 0.5 < y + s * 0.6 < y1 - 0.5], WHITE)
    k.box(x1 + 1.85, x1 + 2.05, y0, y1, ze - 0.12, ze + 0.1, WHITE, bottom=True)
    k.sign("office", 5.0, 0.62, x1 + 2.14, -5.0, ze - 0.72)
    k.sign("platz", 4.3, 0.54, x1 + 3.14, 0.0, 6.30)
    for y in (4.2, 6.0, -1.8):
        k.box(x1 + 0.3, x1 + 0.75, y - 0.75, y + 0.75, b + 0.42, b + 0.46, WOOD, bottom=True)
        for s in (-0.6, 0.6):
            k.box(x1 + 0.35, x1 + 0.7, y + s - 0.04, y + s + 0.04, b, b + 0.42, STEEL)
    pot(k, x1 + 1.6, 2.2, b, 0.25)
    pot(k, x1 + 1.6, -2.6, b, 0.25)
    # portal: the front of a small tower with a stepped gable over the entrance, an arch, a clock, a balcony for the spectators
    t0, t1, xf, zt = -2.3, 2.3, x1 + 3.1, 7.4
    for s in (t0, t1 - 0.55):
        k.box(x1 + 2.2, xf, s, s + 0.55, 0.0, 3.35, P)
        k.box(x1 + 2.14, xf + 0.06, s - 0.06, s + 0.61, 0.0, 0.55, STONE)
        k.box(x1 + 2.14, xf + 0.06, s - 0.06, s + 0.61, 2.75, 2.92, WHITE, bottom=True)
    m_ = (12, 8, 4)[k.lod]
    arch = [(1.75 * math.cos(math.pi * i / m_), 2.2 + 1.05 * math.sin(math.pi * i / m_)) for i in range(m_ + 1)]
    for (a0, c0), (a1, c1) in zip(arch[:-1], arch[1:]):
        k.poly([(xf, a1, c1), (xf, a0, c0), (xf, a0, 3.6), (xf, a1, 3.6)], P)
        k.poly([(x1 + 2.2, a0, c0), (xf, a0, c0), (xf, a1, c1), (x1 + 2.2, a1, c1)], P, ao=0.7)
        if k.lod == 0:
            k.poly([(xf + 0.03, a1, c1), (xf + 0.03, a0, c0), (xf + 0.03, a0 * 1.12, c0 + (c0 - 2.2) * 0.16 + 0.02), (xf + 0.03, a1 * 1.12, c1 + (c1 - 2.2) * 0.16 + 0.02)], WHITE)
    k.eave = zt
    k.wall((xf, t0), (xf, t1), 3.6, zt, P, [W(1.05, 4.35, 0.8, 1.35, 0), D(2.3, 3.75, 0.95, leaf=S), W(3.55, 4.35, 0.8, 1.35, 0)], 0.18)
    k.wall((xf, t1), (x1 - 1.6, t1), 3.6, zt, P, [W(2.3, 4.5, 0.9, 1.2, 0)], 0.18)
    k.wall((x1 - 1.6, t0), (xf, t0), 3.6, zt, P, [W(2.3, 4.5, 0.9, 1.2, 0)], 0.18)
    k.wall((x1 - 1.6, t1), (x1 - 1.6, t0), 4.6, zt, P)
    k.eave = None
    k.box(x1 - 1.7, xf + 0.10, t0 - 0.10, t1 + 0.10, 3.52, 3.68, WHITE, bottom=True)
    k.box(x1 - 1.75, xf + 0.16, t0 - 0.16, t1 + 0.16, zt, zt + 0.20, WHITE, bottom=True)
    k.hip(x1 - 1.6, xf, t0, t1, zt + 0.2, zt + 1.5, R, over=0.25)
    for w_, a, c_ in ((1.45, zt + 0.2, zt + 0.75), (0.95, zt + 0.75, zt + 1.25), (0.45, zt + 1.25, zt + 1.6)):      # stepped gable with the clock
        k.box(xf - 0.10, xf + 0.10, -w_, w_, a, c_, P)
        k.box(xf - 0.14, xf + 0.14, -w_ - 0.05, w_ + 0.05, c_, c_ + 0.07, WHITE, bottom=True)
    k.cyl((xf + 0.10, 0, zt + 0.80), 0.42, 0.42, 0.05, BLUE, 20, axis="x")
    k.cyl((xf + 0.15, 0, zt + 0.80), 0.36, 0.36, 0.015, WHITE.but(dirt=False), 20, axis="x")
    if k.lod < 2:
        for a_, l_, w_ in ((0.9, 0.22, 0.035), (2.2, 0.31, 0.025)):
            k.beam((xf + 0.172, 0, zt + 0.80), (xf + 0.172, l_ * math.cos(a_), zt + 0.80 + l_ * math.sin(a_)), w_, 0.01, BLACK, up=(1, 0, 0))
        k.box(xf, xf + 0.95, -1.9, 1.9, 3.62, 3.74, CONC, bottom=True)      # balcony
        for a, c_ in (((xf + 0.9, -1.85), (xf + 0.9, 1.85)), ((xf + 0.05, -1.85), (xf + 0.9, -1.85)), ((xf + 0.9, 1.85), (xf + 0.05, 1.85))):
            k.rail(a, c_, 3.74, WHITE, cross=True)
        for y in (-1.5, 1.5):
            k.beam((xf + 0.02, y, 3.05), (xf + 0.8, y, 3.60), 0.10, 0.12, WHITE)
        for i, y in enumerate((-7.6, -6.1)):            # flags in front
            k.pipe([(x1 + 4.6, y, 0), (x1 + 4.6, y, 7.2)], 0.045, WHITE, 8)
            k.cyl((x1 + 4.6, y, 7.2), 0.07, 0.02, 0.12, YEL, 8)
            for c0, c1, co in (((0.02, 0.62, (0.04, 0.16, 0.36)), (0.62, 1.22, (0.70, 0.68, 0.62)), (1.22, 1.82, (0.45, 0.05, 0.04))) if i == 0 else ((0.02, 0.9, (0.55, 0.36, 0.03)), (0.9, 1.82, (0.03, 0.20, 0.12)))):
                f_ = lambda u, z_: (x1 + 4.6 - 0.12 * math.sin(u * 4.0 + z_), y + u, z_ - 0.10 * u + 0.05 * math.sin(u * 5.0))      # noqa: E731, B023
                st_ = CLOTH.but(col=co)
                for u0, u1 in ((c0, (c0 + c1) / 2), ((c0 + c1) / 2, c1)):
                    q = [f_(u0, 5.95), f_(u1, 5.95), f_(u1, 7.05), f_(u0, 7.05)]
                    k.poly(q, st_, smooth=True)
                    k.poly(q[::-1], st_, smooth=True)
    k.push(0, y1, 0, 90)
    k.ac(0, -0.1, 2.2)
    meter(k, 0, 3.6, 1.4, 3.3)
    k.pop()
    k.push(x0, 0, 0, 180)
    k.ac(0, -6.0, 2.3)
    k.ac(0, 6.0, 2.3)
    k.pop()
    k.dish(-1.5, 5.5, ze + 1.6, 50)
    if k.lod < 2:                                       # aerial mast
        k.pipe([(-3.2, -7.0, 3.6), (-3.2, -7.0, 10.0)], 0.03, METAL, 5)
        for z in (8.2, 9.0, 9.7):
            k.pipe([(-3.7, -7.0, z), (-2.7, -7.0, z)], 0.012, METAL, 3)


def tower(k):
    """small control tower: stair house, cab with sloped panes, gallery"""
    P, WHITE = PLAST.but(tint=0, col=(0.52, 0.49, 0.42)), St("smooth", (0.52, 0.50, 0.45))      # weathered: pure white burns out in the sun from afar
    k.box(-2.7, 2.7, -2.7, 2.7, -0.6, 0.25, CONC)
    k.eave = 9.0
    k.body(-2.3, 2.3, -2.3, 2.3, 0.25, 9.0, P, {"x+": [D(1.2, 0.25, 1.0, leaf=St("smooth", (0.06, 0.13, 0.22)))] + [W(3.1, 2.8 + 2.9 * i, 1.0, 1.0, 0) for i in range(2)], "y+": [W(2.3, 1.4 + 2.9 * i, 1.0, 1.0, 0) for i in range(3)],
                                                "y-": [W(2.3, 1.4 + 2.9 * i, 1.0, 1.0, 0) for i in range(3)], "x-": [W(2.3, 2.8 + 2.9 * i, 1.0, 1.0, 0) for i in range(2)]}, reveal=0.2)
    k.eave = None
    for z in (3.1, 6.0):
        k.box(-2.36, 2.36, -2.36, 2.36, z, z + 0.16, BLUE, bottom=True)
    red = St("smooth", (0.42, 0.045, 0.03))
    for i in range(6):                                  # chequered collar under the gallery: seen from the air and from the runway
        for j in range(2):
            c_ = red if (i + j) % 2 else WHITE
            a, z = -2.36 + i * 4.72 / 6, 7.95 + j * 0.48
            for q in ([(2.36, a, z), (2.36, a + 4.72 / 6, z), (2.36, a + 4.72 / 6, z + 0.48), (2.36, a, z + 0.48)], [(-2.36, a + 4.72 / 6, z), (-2.36, a, z), (-2.36, a, z + 0.48), (-2.36, a + 4.72 / 6, z + 0.48)],
                      [(a + 4.72 / 6, 2.36, z), (a, 2.36, z), (a, 2.36, z + 0.48), (a + 4.72 / 6, 2.36, z + 0.48)], [(a, -2.36, z), (a + 4.72 / 6, -2.36, z), (a + 4.72 / 6, -2.36, z + 0.48), (a, -2.36, z + 0.48)]):
                k.poly(q, c_)
    for sx in (-1, 1):                                  # corner pillars, so that the shaft is not a plain block
        for sy in (-1, 1):
            k.box(min(sx * 2.05, sx * 2.52), max(sx * 2.05, sx * 2.52), min(sy * 2.05, sy * 2.52), max(sy * 2.05, sy * 2.52), 0.0, 8.95, WHITE)
    if k.lod < 2:                                       # steel stairs on the back, four flights with landings
        k.quiet += 1
        for i in range(4):
            a, b_ = (-2.0, 1.6) if i % 2 == 0 else (1.6, -2.0)
            z0_, z1_ = 0.2 + i * 2.2, 0.2 + (i + 1) * 2.2
            xs_ = -2.75 - (0.0 if i % 2 == 0 else 0.85)
            for o in (0.0, 0.75):
                k.beam((xs_ - o, a, z0_), (xs_ - o, b_, z1_), 0.05, 0.22, STEEL)
                if k.lod == 0:
                    k.beam((xs_ - o, a, z0_ + 1.0), (xs_ - o, b_, z1_ + 1.0), 0.035, 0.035, WHITE)
            for j in range(10 if k.lod == 0 else 4):
                f = (j + 0.5) / (10 if k.lod == 0 else 4)
                y, z = a + (b_ - a) * f, z0_ + (z1_ - z0_) * f
                k.box(xs_ - 0.75, xs_, y - 0.13, y + 0.13, z - 0.02, z + 0.02, STEEL, bottom=True)
                if k.lod == 0 and j % 3 == 0:
                    k.pipe([(xs_ - 0.75, y, z), (xs_ - 0.75, y, z + 1.0)], 0.018, WHITE, 4)
            k.box(-4.40, -2.35, min(b_, b_ + math.copysign(0.75, b_)), max(b_, b_ + math.copysign(0.75, b_)), z1_ - 0.05, z1_, STEEL, bottom=True)
        for y in (-2.7, 2.3):
            k.box(-4.40, -4.30, y - 0.05, y + 0.05, 0, 9.0, STEEL, top=False)
        k.quiet -= 1
    k.box(-3.6, 3.6, -3.6, 3.6, 9.0, 9.22, CONC, bottom=True)
    for a, b in (((-3.5, -3.5), (3.5, -3.5)), ((3.5, -3.5), (3.5, 3.5)), ((3.5, 3.5), (-3.5, 3.5)), ((-3.5, 3.5), (-3.5, -3.5))):
        k.rail(a, b, 9.22, WHITE, gap=0.35)
    # cab: eight sides, panes leaning outward
    n = 8
    r0, r1, r2, z0, z1, z2 = 2.35, 2.35, 2.75, 9.22, 10.15, 11.9
    P0 = lambda r, i, z: (r * math.cos(math.pi / 8 + 2 * math.pi * i / n), r * math.sin(math.pi / 8 + 2 * math.pi * i / n), z)      # noqa: E731
    for i in range(n):
        k.poly([P0(r0, i, z0), P0(r0, i + 1, z0), P0(r1, i + 1, z1), P0(r1, i, z1)], P)
        k.rnd_pane = 2.3
        k.poly([P0(r1, i, z1), P0(r1, i + 1, z1), P0(r2, i + 1, z2), P0(r2, i, z2)], GLASS, [(0, 0), (1, 0), (1, 1), (0, 1)])
        k.beam(P0(r1 + 0.02, i, z1), P0(r2 + 0.02, i, z2), 0.12, 0.12, WHITE)
    k.poly([P0(3.25, i, z2) for i in range(n)][::-1], WHITE, ao=0.5)
    for i in range(n):
        k.poly([P0(3.25, i, z2), P0(3.25, i + 1, z2), P0(3.25, i + 1, z2 + 0.28), P0(3.25, i, z2 + 0.28)], BLUE)
        k.poly([P0(3.25, i, z2 + 0.28), P0(3.25, i + 1, z2 + 0.28), (0, 0, z2 + 0.75)], CORR.but(tint=0, col=(0.10, 0.22, 0.30)))
    k.pipe([(0, 0, z2 + 0.6), (0, 0, z2 + 4.2)], 0.035, METAL, 6)
    for z in (2.0, 2.8, 3.6):
        k.pipe([(-0.5, 0, z2 + z), (0.5, 0, z2 + z)], 0.014, METAL, 3)
    k.cyl((1.5, 0.8, z2 + 0.4), 0.12, 0.12, 0.3, St("smooth", (0.5, 0.04, 0.03), dirt=False), 10)
    if k.lod < 2:                                       # radar on its pedestal, a dish
        k.cyl((-1.3, -0.6, z2 + 0.3), 0.16, 0.12, 0.95, WHITE, 10)
        k.push(-1.3, -0.6, z2 + 1.35, 35)
        k.box(-0.10, 0.10, -1.15, 1.15, -0.11, 0.11, WHITE, bottom=True)
        k.box(0.10, 0.12, -1.10, 1.10, -0.07, 0.07, St("smooth", (0.42, 0.045, 0.03), dirt=False))
        k.pop()
    k.push(0, 2.3, 0, 90)
    k.ac(0, 1.5, 7.6)
    k.pop()


def fuel_station(k):
    """avgas: tank on saddles in a concrete trough, pump, sign, fire extinguisher"""
    k.box(-3.2, 2.0, -3.6, 3.6, -0.5, 0.12, CONC)
    for a in ((-3.2, -0.9, -3.6, -3.4), (-3.2, -0.9, 3.4, 3.6), (-3.2, -3.0, -3.6, 3.6), (-1.1, -0.9, -3.6, 3.6)):
        k.box(*a, 0.12, 0.75, BLOCK)
    for y in (-1.9, 1.9):
        k.box(-2.7, -1.4, y - 0.15, y + 0.15, 0.12, 1.1, CONC)
    T = St("smooth", (0.56, 0.55, 0.50))
    k.cyl((-2.05, -2.6, 1.85), 0.95, 0.95, 5.2, T, 20, axis="y", cap=False)
    k.cyl((-2.05, 2.6, 1.85), 0.95, 0.35, 0.28, T, 20, axis="y")
    k.cyl((-2.05, -2.88, 1.85), 0.35, 0.95, 0.28, T, 20, axis="y", cap=False, bottom=True)
    if k.lod < 2:
        for y in (-1.9, 0, 1.9):
            k.cyl((-2.05, y - 0.05, 1.85), 0.962, 0.962, 0.10, BLUE, 20, axis="y", cap=False)
        k.cyl((-2.05, 0.6, 2.75), 0.25, 0.25, 0.18, STEEL, 12)
        k.pipe([(-2.05, 1.1, 2.75), (-2.05, 1.1, 4.0), (-2.05, 1.3, 4.05)], 0.035, METAL, 6)
        k.pipe([(-1.6, -2.7, 1.2), (-1.0, -2.7, 0.9), (0.2, -2.7, 0.9), (0.2, -1.0, 0.9), (0.9, -1.0, 0.7)], 0.04, STEEL, 6)
    petrol_pump(k, 0.9, -0.95, 0.12)
    if k.lod < 2:
        k.sign("avgas", 0.62, 0.155, 1.197, -0.95, 0.80)
        k.box(1.170, 1.177, -1.28, -0.62, 1.186, 1.270, St("smooth", (0.38, 0.03, 0.025), dirt=False))
        k.cyl((0.9, -0.36, 0.75), 0.36, 0.36, 0.16, BLACK, 14, axis="y", bottom=True)            # hose reel
        k.cable((1.0, -0.4, 1.0), (1.7, 0.6, 0.2), 0.3, 0.025)
        k.cyl((1.5, -1.9, 0.12), 0.09, 0.09, 0.55, St("smooth", (0.5, 0.03, 0.02)), 10)
        for y in (-3.2, 3.2):
            k.cyl((1.75, y, 0.1), 0.08, 0.08, 0.95, YEL, 10)
    k.pipe([(-1.0, 2.2, 0), (-1.0, 2.2, 3.2)], 0.04, METAL, 6)
    k.pipe([(-1.0, -0.4, 0), (-1.0, -0.4, 3.2)], 0.04, METAL, 6)
    k.sign("avgas", 3.2, 0.8, -0.94, 0.9, 2.4, both=True)
    k.sign("rauch", 1.6, 0.4, -0.93, 0.9, 1.9)


def fuel_truck(k):
    from build_props import vehicle
    C = St("smooth", (0.68, 0.66, 0.58))
    vehicle(k, [(-3.4, 0.55, 0.62, 0.80), (1.0, 0.55, 0.55, 0.85), (1.05, 1.05, 0.50, 1.35), (2.3, 1.05, 0.50, 1.32), (3.1, 0.98, 0.55, 1.18)], (1.05, 1.12, 2.0, 2.5, 1.0, 0.9, 1.32, 2.2), (-2.3, 2.3), 0.45, C)
    T = St("smooth", (0.74, 0.74, 0.70))
    k.cyl((-3.3, 0, 1.75), 0.95, 0.95, 4.1, T, 20, axis="x", bottom=True)
    if k.lod < 2:
        for x in (-3.0, -1.3, 0.4):
            k.cyl((x, 0, 1.75), 0.965, 0.965, 0.09, BLUE, 20, axis="x", cap=False)
        k.box(-3.75, -3.3, -0.8, 0.8, 0.75, 1.5, STEEL, bottom=True)
        k.push(-1.3, 0, 0)
        for s in (-1, 1):
            k.push(0, s * 0.965, 1.4, 90 * s)
            k.sign("avgas", 1.9, 0.48, 0.02, 0, 0.1)
            k.pop()
        k.pop()
        for s in (-1, 1):
            k.tyre(-2.3, s * 0.86, 0.45, 0.45, 0.45)


def windsock(k):
    """mast 7 m, sock streaming towards +x with a slight droop"""
    k.cyl((0, 0, -0.5), 0.55, 0.55, 0.62, CONC, 12)
    k.cyl((0, 0, 0.1), 0.075, 0.045, 7.0, WHITE, 10)
    if k.lod < 2:
        for i in range(3):
            k.cyl((0, 0, 1.0 + i * 2.0), 0.078 - 0.008 * i, 0.072 - 0.008 * i, 1.0, St("smooth", (0.5, 0.05, 0.03)), 10, cap=False)
    n, m = (12, 5) if k.lod == 0 else (7, 5)
    R = []
    for i in range(m + 1):
        t = i / m
        r = 0.42 - 0.20 * t
        x, z = 0.12 + 3.1 * t, 6.85 - 0.9 * t * t
        R.append([(x + 0.25 * t * r * math.sin(2 * math.pi * q / n), r * math.cos(2 * math.pi * q / n), z + r * math.sin(2 * math.pi * q / n) + 0.02 * math.sin(q * 2 + i * 3)) for q in range(n)])
    for i in range(m):
        st = St("cloth", (0.75, 0.16, 0.02) if i % 2 == 0 else (0.80, 0.78, 0.72), dirt=False)
        k.loft([R[i], R[i + 1]], st)
        k.loft([R[i][::-1], R[i + 1][::-1]], st)
    k.cyl((0.1, 0, 6.85), 0.43, 0.43, 0.04, METAL, 14, axis="x", cap=False)


def papi(k):
    """four boxes across the runway edge (9 m apart), lenses towards -x (the approach)"""
    for i in range(4):
        y = i * 9.0
        k.box(-0.75, 0.75, y - 0.65, y + 0.65, -0.3, 0.05, CONC)
        for x in (-0.4, 0.4):
            for s in (-0.35, 0.35):
                k.cyl((x, y + s, 0.05), 0.03, 0.03, 0.28, METAL, 6)
        k.box(-0.55, 0.55, y - 0.45, y + 0.45, 0.3, 0.62, YEL.but(col=(0.62, 0.22, 0.02)), bottom=True)
        for s in (-0.22, 0.22):
            k.cyl((-0.57, y + s, 0.46), 0.10, 0.10, 0.02, DARKM, 10, axis="x", bottom=True)


def runway_light(k):
    """elevated edge light on a small concrete foot"""
    k.box(-0.21, 0.21, -0.21, 0.21, -0.25, 0.045, St("concrete", (0.30, 0.285, 0.25), dirt=False))      # square plinth, grey and dusty like the shoulder, a steel plate with four bolts on it
    k.cyl((0, 0, 0.045), 0.13, 0.13, 0.012, St("smooth", (0.30, 0.30, 0.29), dirt=False), 12)
    for x, y in ((0.09, 0), (-0.09, 0), (0, 0.09), (0, -0.09)):
        k.cyl((x, y, 0.057), 0.012, 0.012, 0.012, St("smooth", (0.16, 0.15, 0.14), dirt=False), 6)
    k.cyl((0, 0, 0.055), 0.035, 0.03, 0.195, YEL, 8)
    k.cyl((0, 0, 0.25), 0.075, 0.085, 0.06, YEL, 10)
    k.lathe((0, 0, 0.31), [(0.07, 0), (0.075, 0.05), (0.055, 0.12), (0.0001, 0.145)], St("smooth", (0.75, 0.78, 0.78), dirt=False), 10)


def approach_light(k):
    """bar of the approach lights across the way: five lamps on a rail with frangible legs, x = towards the runway"""
    leg, rail = St("smooth", (0.62, 0.20, 0.02), dirt=False), St("smooth", (0.60, 0.60, 0.57), dirt=False)
    for y in (-1.6, 0, 1.6):
        k.box(-0.28, 0.28, y - 0.28, y + 0.28, -0.6, 0.05, CONC)
        k.cyl((0, y, 0.05), 0.04, 0.035, 0.72, leg, 8)
    k.box(-0.04, 0.04, -2.1, 2.1, 0.77, 0.84, rail, bottom=True)
    for y in (-2.0, -1.0, 0, 1.0, 2.0):
        k.cyl((-0.16, y, 0.95), 0.12, 0.09, 0.26, St("smooth", (0.62, 0.30, 0.03), dirt=False), 12, axis="x", bottom=True)
        k.cyl((-0.172, y, 0.95), 0.10, 0.10, 0.012, St("smooth", (0.82, 0.84, 0.82), dirt=False), 12, axis="x", bottom=True)


def flood_mast(k):
    """apron mast, 12 m, three lamps towards +x"""
    k.box(-0.5, 0.5, -0.5, 0.5, -0.5, 0.35, CONC)
    k.cyl((0, 0, 0.35), 0.14, 0.07, 11.6, METAL, 10)
    k.box(-0.05, 0.05, -1.2, 1.2, 11.8, 11.9, METAL, bottom=True)
    for y in (-0.95, 0, 0.95):
        k.push(0.1, y, 11.95, 0, 35)
        k.box(-0.14, 0.16, -0.25, 0.25, -0.16, 0.16, STEEL, bottom=True)
        k.box(0.16, 0.18, -0.21, 0.21, -0.12, 0.12, St("smooth", (0.8, 0.8, 0.72), dirt=False))
        k.pop()
    k.box(0.12, 0.3, -0.18, 0.18, 1.0, 1.6, METAL)


def container(k):
    """20 foot container, long side along x"""
    C = St("box", (0.32, 0.09, 0.05), WALL)
    F = St("rust", (0.32, 0.09, 0.05), WALL)
    k.box(-3.0, 3.0, -1.2, 1.2, 0.15, 2.55, C, bottom=True)
    for x in (-3.03, 2.95):
        for y in (-1.22, 1.14):
            k.box(x, x + 0.08, y, y + 0.08, 0.0, 2.6, F, bottom=True)
    for z in (0.08, 2.52):
        for y in (-1.22, 1.14):
            k.box(-3.0, 3.0, y, y + 0.08, z, z + 0.1, F, bottom=True)
        for x in (-3.03, 2.95):
            k.box(x, x + 0.08, -1.2, 1.2, z, z + 0.1, F, bottom=True)
    if k.lod == 0:
        for y in (-0.85, -0.3, 0.3, 0.85):
            k.pipe([(3.06, y, 0.2), (3.06, y, 2.5)], 0.02, METAL, 5)
            k.box(3.05, 3.10, y - 0.12, y + 0.12, 1.1, 1.14, METAL)


def cones(k):
    """tie-down spot: three cones and a pair of chocks"""
    for x, y in ((0, 0), (1.1, 0.4), (0.2, 1.5)):
        k.box(x - 0.17, x + 0.17, y - 0.17, y + 0.17, 0, 0.03, St("smooth", (0.6, 0.12, 0.01)))
        k.cyl((x, y, 0.03), 0.13, 0.09, 0.2, St("smooth", (0.7, 0.14, 0.01)), 10, cap=False)
        k.cyl((x, y, 0.23), 0.09, 0.065, 0.12, WHITE, 10, cap=False)
        k.cyl((x, y, 0.35), 0.065, 0.03, 0.17, St("smooth", (0.7, 0.14, 0.01)), 10)


def ground_gear(k):
    """what stands around on an apron: ground power unit, fire extinguisher, tow bar, a cart with luggage"""
    fl = lambda c, sl="smooth", **q: St(sl, c, dirt=False, **q)      # noqa: E731  (no splashed mud: it turned rubber and steel into wood)
    red, dark, rub = fl((0.36, 0.030, 0.018)), fl((0.050, 0.052, 0.055)), fl((0.022, 0.022, 0.023))
    chrome, pale, steel = fl((0.42, 0.42, 0.41)), fl((0.56, 0.54, 0.46)), fl((0.17, 0.172, 0.17))
    yel, yel2, primer, bare = St("smooth", (0.47, 0.275, 0.040)), St("smooth", (0.41, 0.235, 0.035)), fl((0.10, 0.052, 0.032)), fl((0.24, 0.235, 0.22))
    gap = fl((0.012, 0.011, 0.010))
    r = k.rnd

    def chip(o, u, v, size, st=primer):
        """a flake of paint gone: an uneven patch on the plane through o with the directions u, v"""
        pts = []
        for i in range(7):
            q, w = 2 * math.pi * i / 7, size * r.uniform(0.45, 1.0)
            pts.append(tuple(o[t] + u[t] * math.cos(q) * w * 1.5 + v[t] * math.sin(q) * w for t in range(3)))
        k.poly(pts, st)

    # ---- power unit: tow bar at -x, sheet steel on a frame of channels
    k.quiet += 1
    x0, x1, w, z0, z1 = -0.92, 0.82, 0.43, 0.40, 1.08
    for s in (-1, 1):
        a, b = sorted((s * 0.40, s * 0.33))
        k.box(x0 - 0.04, x1 + 0.04, a, b, 0.29, 0.31, steel, bottom=True)
        k.box(x0 - 0.04, x1 + 0.04, a, b, 0.385, 0.40, steel, bottom=True)
        a, b = sorted((s * 0.395, s * 0.385))
        k.box(x0 - 0.04, x1 + 0.04, a, b, 0.31, 0.385, dark)
    for x in (x0 - 0.04, -0.05, x1):
        k.box(x, x + 0.04, -0.40, 0.40, 0.30, 0.395, dark, bottom=True)
    k.quiet -= 1
    k.block(x0, x1, -w, w, 0.0, z1)
    k.quiet += 1
    k.chamfer(x0, x1, -w, w, z0, z1, yel2, 0.010)
    k.chamfer(x0 - 0.02, x1 + 0.02, -w - 0.02, w + 0.02, z1 + 0.002, z1 + 0.030, yel, 0.008)                       # lid with a rain lip
    if k.lod < 2:
        for s in (-1, 1):
            y = s * w
            face = lambda xa, xb, za, zb, o0, o1, st: k.box(xa, xb, *sorted((y + s * o0, y + s * o1)), za, zb, st, bottom=True)      # noqa: E731, B023
            face(x0 + 0.035, x1 - 0.035, z0 + 0.03, z1 - 0.03, 0, 0.0015, gap)                                      # the dark gap round the doors
            for d, (a, b) in enumerate(((x0 + 0.045, -0.065), (-0.050, x1 - 0.045))):
                face(a, b, z0 + 0.04, z1 - 0.04, 0, 0.010, yel)
                for x in (a + 0.10, b - 0.10):                                                                       # hinges below the lid
                    face(x - 0.035, x + 0.035, z1 - 0.085, z1 - 0.045, 0.008, 0.016, steel)
                    k.cyl((x - 0.038, y + s * 0.018, z1 - 0.043), 0.007, 0.007, 0.076, steel, 6, axis="x", bottom=True)
                m = (a + b) / 2
                face(m - 0.055, m + 0.055, z0 + 0.075, z0 + 0.125, 0.008, 0.013, chrome)                              # lock with a folding handle
                face(m - 0.040, m + 0.040, z0 + 0.092, z0 + 0.106, 0.013, 0.026, rub)
                if d == 0:                                                                                           # pressed louvres of the engine room
                    for c in (0, 1):
                        u0 = a + 0.08 + c * (b - a - 0.12) / 2
                        u1 = u0 + (b - a - 0.20) / 2
                        for i in range(8 if k.lod == 0 else 4):
                            z = z0 + 0.19 + i * (0.045 if k.lod == 0 else 0.09)
                            q = [(u0, y + s * 0.0105, z), (u1, y + s * 0.0105, z), (u1, y + s * 0.030, z + 0.004), (u0, y + s * 0.030, z + 0.004)]
                            t = [(u0, y + s * 0.030, z + 0.004), (u1, y + s * 0.030, z + 0.004), (u1, y + s * 0.0105, z + 0.030), (u0, y + s * 0.0105, z + 0.030)]
                            k.poly(q if s < 0 else q[::-1], gap)
                            k.poly(t if s < 0 else t[::-1], yel)
                else:
                    face(m - 0.17, m + 0.17, z0 + 0.38, z0 + 0.50, 0.010, 0.0125, pale)                               # plate with lettering
                    if k.lod == 0:
                        for i, (l_, h_) in enumerate(((0.26, 0.026), (0.20, 0.010), (0.23, 0.010), (0.15, 0.010))):
                            z = z0 + 0.465 - i * 0.022 - (0.008 if i else 0)
                            face(m - 0.13, m - 0.13 + l_, z, z + h_, 0.0125, 0.0135, red if i == 0 else rub)
                        for o_, c_, q in ((0.012, rub, ((0.06, 0.20), (0.20, 0.20), (0.13, 0.32))), (0.013, fl((0.62, 0.40, 0.03)), ((0.082, 0.213), (0.178, 0.213), (0.13, 0.296)))):      # warning triangle
                            t = [(m + u_, y + s * o_, z0 + v_) for u_, v_ in q]
                            k.poly(t if s < 0 else t[::-1], c_)
            if k.lod == 0:
                u, v = ((1, 0, 0) if s < 0 else (-1, 0, 0)), (0, 0, 1)
                for _ in range(20):                                                                                  # flakes, most of them low and at the edges of the doors
                    at_edge = r.random() < 0.45
                    x = r.choice((x0 + 0.06, -0.075, -0.04, x1 - 0.06)) + r.uniform(-0.008, 0.012) if at_edge else r.uniform(x0 + 0.07, x1 - 0.07)
                    z = r.uniform(z0 + 0.05, z1 - 0.10) if at_edge else z0 + 0.048 + abs(r.gauss(0, 0.018))
                    chip((x, y + s * 0.0112, z), u, v, r.uniform(0.005, 0.015) if r.random() < 0.75 else r.uniform(0.018, 0.034), r.choice((primer, primer, bare)))
                dust = fl((0.27, 0.185, 0.075))
                for i in range(12):                                                                                  # dust and splashes along the lower edge, faded streaks below the hinges
                    xa, xb = x0 + 0.05 + (x1 - x0 - 0.1) * i / 12, x0 + 0.05 + (x1 - x0 - 0.1) * (i + 1) / 12
                    h0_, h1_ = 0.030 + 0.030 * abs(math.sin(i * 1.7)), 0.030 + 0.030 * abs(math.sin((i + 1) * 1.7))
                    q = [(xa, y + s * 0.0108, z0 + 0.042), (xb, y + s * 0.0108, z0 + 0.042), (xb, y + s * 0.0108, z0 + 0.042 + h1_), (xa, y + s * 0.0108, z0 + 0.042 + h0_)]
                    k.poly(q if s < 0 else q[::-1], dust)
                for x in (x0 + 0.145, -0.165, 0.05, x1 - 0.145):
                    q = [(x - 0.012, y + s * 0.0109, z1 - 0.20 - r.uniform(0, 0.15)), (x + 0.008, y + s * 0.0109, z1 - 0.22), (x + 0.020, y + s * 0.0109, z1 - 0.087), (x - 0.020, y + s * 0.0109, z1 - 0.087)]
                    k.poly(q if s < 0 else q[::-1], fl((0.33, 0.155, 0.025)))
                for _ in range(11):                                                                                  # long scratches down to primer and steel
                    x, z, l_, q = r.uniform(x0 + 0.1, x1 - 0.35), r.uniform(z0 + 0.12, z1 - 0.12), r.uniform(0.08, 0.34), r.uniform(-0.25, 0.25)
                    p_ = [(x, y + s * 0.0113, z), (x + l_, y + s * 0.0113, z + l_ * q), (x + l_ * 0.98, y + s * 0.0113, z + l_ * q + 0.003), (x, y + s * 0.0113, z + 0.0015)]
                    k.poly(p_ if s < 0 else p_[::-1], r.choice((primer, bare, bare)))
                for _ in range(9):
                    chip((r.uniform(x0, x1), y + s * 0.0206, z1 + 0.016), u, v, r.uniform(0.003, 0.008), r.choice((primer, bare)))
        # radiator grille on the end with the tow bar
        k.box(x0 - 0.012, x0, -0.31, 0.31, z0 + 0.09, z1 - 0.07, dark, bottom=True)
        k.box(x0 - 0.014, x0 - 0.012, -0.285, 0.285, z0 + 0.115, z1 - 0.095, gap, bottom=True)
        n_ = 15 if k.lod == 0 else 6
        for i in range(n_):
            z = z0 + 0.13 + (z1 - z0 - 0.24) * i / (n_ - 1)
            k.box(x0 - 0.026, x0 - 0.014, -0.285, 0.285, z - 0.004, z + 0.006, steel, bottom=True)
        for y in (-0.10, 0.10):
            k.box(x0 - 0.030, x0 - 0.020, y - 0.006, y + 0.006, z0 + 0.115, z1 - 0.095, steel)
        for y in (-0.37, 0.37):                                                                                      # reflectors
            k.cyl((x0 - 0.012, y, z0 + 0.14), 0.030, 0.030, 0.012, fl((0.42, 0.02, 0.012)), 12, axis="x", bottom=True)
        # panel with instruments on the other end, behind a frame
        k.box(x1, x1 + 0.012, -0.36, 0.36, z0 + 0.24, z1 - 0.05, steel, bottom=True)
        k.box(x1 + 0.012, x1 + 0.015, -0.335, 0.335, z0 + 0.265, z1 - 0.075, dark, bottom=True)
        for y in (-0.23, -0.08, 0.07):
            k.cyl((x1 + 0.015, y, z1 - 0.18), 0.058, 0.058, 0.014, chrome, 16, axis="x")
            k.cyl((x1 + 0.029, y, z1 - 0.18), 0.048, 0.048, 0.002, pale, 16, axis="x")
            k.beam((x1 + 0.032, y, z1 - 0.18), (x1 + 0.032, y + 0.020, z1 - 0.145), 0.005, 0.002, rub)
        for i in range(6):
            k.box(x1 + 0.015, x1 + 0.034, -0.27 + i * 0.07, -0.252 + i * 0.07, z0 + 0.31, z0 + 0.345, red if i == 5 else pale, bottom=True)
        for y, c in ((0.20, fl((0.05, 0.30, 0.05))), (0.26, red)):
            k.cyl((x1 + 0.015, y, z1 - 0.15), 0.014, 0.012, 0.014, c, 8, axis="x")
        k.cyl((x1 + 0.012, 0.27, z0 + 0.14), 0.052, 0.045, 0.06, rub, 12, axis="x")
        # exhaust with a flap, filler cap, two lifting eyes on the lid
        k.cyl((-0.62, 0.24, z1 + 0.028), 0.036, 0.036, 0.006, steel, 12)
        k.pipe([(-0.62, 0.24, z1 + 0.03), (-0.62, 0.24, z1 + 0.17)], 0.024, fl((0.060, 0.050, 0.045)), 10)
        k.push(-0.62, 0.24, z1 + 0.174, 20, -24)
        k.cyl((0, 0, 0), 0.029, 0.029, 0.004, steel, 10, bottom=True)
        k.pop()
        k.cyl((-0.30, -0.26, z1 + 0.028), 0.042, 0.040, 0.022, chrome, 14)
        for x in (-0.72, 0.62):
            k.pipe([(x, -0.035, z1 + 0.028), (x, -0.030, z1 + 0.068), (x, 0.030, z1 + 0.068), (x, 0.035, z1 + 0.028)], 0.008, steel, 6)
        # cable: long loops over a bracket beside the panel, one end on the ground
        k.box(x1 + 0.012, x1 + 0.17, -0.42, -0.39, z0 + 0.52, z0 + 0.55, steel, bottom=True)
        for i in range(4 if k.lod == 0 else 2):
            x, d = x1 + 0.045 + 0.033 * i, 0.010 * (i % 2)
            k.pipe([(x, -0.405 + 0.075 * math.cos(q), z0 + (0.49 if math.sin(q) > 0 else 0.05 - d * 3) + 0.075 * math.sin(q)) for q in [j_ * math.pi / 8 + 0.01 for j_ in range(17)]], 0.0135, rub, 6)
        k.pipe([(x1 + 0.07, 0.27, z0 + 0.14), (x1 + 0.20, 0.30, 0.34), (x1 + 0.28, 0.48, 0.05), (x1 + 0.55, 0.82, 0.015), (x1 + 0.95, 0.88, 0.015), (x1 + 1.22, 0.60, 0.015), (x1 + 1.25, 0.32, 0.018)], 0.0135, rub, 6)
        k.chamfer(x1 + 1.20, x1 + 1.30, 0.17, 0.33, 0.0, 0.055, rub, 0.012)
    k.quiet -= 1
    for x in (-0.58, 0.50):
        k.beam((x, -0.40, 0.205), (x, 0.40, 0.205), 0.035, 0.035, dark)
        for y in (-0.47, 0.47):
            k.tyre(x, y, 0.205, 0.205, 0.105, yel2)
            if k.lod == 0:                                                                                           # leaf spring
                k.beam((x - 0.17, y * 0.76, 0.275), (x + 0.17, y * 0.76, 0.275), 0.04, 0.012, dark)
                k.beam((x - 0.11, y * 0.76, 0.262), (x + 0.11, y * 0.76, 0.262), 0.04, 0.012, dark)
    for s in (-1, 1):                                                                                                # tow bar of flat steel with an eye
        k.beam((x0, s * 0.24, 0.33), (-1.58, s * 0.02, 0.165), 0.018, 0.045, yel2)
    k.beam((-1.55, 0, 0.17), (-1.90, 0, 0.022), 0.030, 0.045, steel)
    k.pipe([(-1.95 + 0.045 * math.cos(q), 0.045 * math.sin(q), 0.013) for q in [j_ * math.pi / 5 for j_ in range(11)]], 0.011, steel, 6)
    # ---- fire extinguisher on its trolley
    k.lathe((2.4, -0.75, 0.16), [(0.001, 0), (0.11, 0.008), (0.142, 0.045), (0.150, 0.09), (0.150, 0.78), (0.135, 0.86), (0.095, 0.92), (0.042, 0.95), (0.042, 1.00), (0.001, 1.00)], red, 20 if k.lod == 0 else 12)
    if k.lod < 2:
        for z in (0.36, 0.86):
            k.lathe((2.4, -0.75, z), [(0.151, 0), (0.154, 0.002), (0.154, 0.028), (0.151, 0.03)], steel, 16)
        k.box(2.244, 2.249, -0.81, -0.69, 0.52, 0.76, pale)
        k.box(2.242, 2.2445, -0.80, -0.70, 0.70, 0.74, red)
        k.box(2.36, 2.44, -0.77, -0.73, 1.16, 1.21, chrome, bottom=True)
        k.pipe([(2.52, -0.93, 0.17), (2.58, -0.93, 0.6), (2.63, -0.93, 1.20), (2.63, -0.57, 1.20), (2.58, -0.57, 0.6), (2.52, -0.57, 0.17)], 0.013, red, 8)
        k.pipe([(2.4, -0.75, 1.19), (2.28, -0.75, 1.21), (2.21, -0.73, 1.0), (2.215, -0.70, 0.45), (2.29, -0.60, 0.26)], 0.011, rub, 7)
    for y in (-0.96, -0.54):
        k.tyre(2.52, y, 0.16, 0.16, 0.05, steel)
    # ---- tow bar
    k.pipe([(-1.2, -1.9, 0.10), (2.2, -2.1, 0.10)], 0.028, red, 10)
    k.pipe([(0.2, -1.982, 0.10), (0.7, -2.012, 0.10)], 0.0285, pale, 10)
    k.beam((2.2, -2.42, 0.10), (2.2, -1.78, 0.10), 0.045, 0.045, steel)
    for y in (-2.40, -1.80):
        k.beam((2.2, y, 0.10), (2.42, y, 0.14), 0.035, 0.018, chrome)
    k.tyre(0.6, -1.92, 0.10, 0.10, 0.04, steel)
    # ---- luggage cart: angle iron, worn boards, a rail of pipe
    for y in (1.90, 2.80):
        a, b = sorted((y, y + (0.006 if y < 2 else -0.006)))
        k.box(-1.74, 0.08, a, b, 0.335, 0.452, steel, bottom=True)
        a, b = sorted((y, y + (0.05 if y < 2 else -0.05)))
        k.box(-1.74, 0.08, a, b, 0.335, 0.341, steel, bottom=True)
    for x in (-1.74, 0.074):
        k.box(x, x + 0.006, 1.90, 2.80, 0.335, 0.452, steel, bottom=True)
    for x in (-1.33, -0.33):
        k.box(x - 0.02, x + 0.02, 1.92, 2.78, 0.341, 0.41, dark, bottom=True)
        k.beam((x, 1.95, 0.19), (x, 2.75, 0.19), 0.03, 0.03, dark)
        for y in (1.99, 2.71):
            k.box(x - 0.05, x + 0.05, y - 0.01, y + 0.01, 0.17, 0.345, dark, bottom=True)
    m = 8 if k.lod < 2 else 1
    for i in range(m):
        wb = 1.80 / m
        k.box(-1.731 + i * wb, -1.731 + (i + 1) * wb - (0.008 if m > 1 else 0), 1.907, 2.793, 0.412, 0.440 + r.uniform(-0.003, 0.003), WOOD.but(dirt=False, col=(0.80, 0.78, 0.74)), bottom=True)
    for x in (-1.33, -0.33):
        for y in (1.90, 2.80):
            k.tyre(x, y, 0.19, 0.19, 0.075, fl((0.26, 0.035, 0.022)))
    k.pipe([(0.045, 1.93, 0.40), (0.06, 1.93, 1.10), (0.075, 1.98, 1.17), (0.075, 2.72, 1.17), (0.06, 2.77, 1.10), (0.045, 2.77, 0.40)], 0.016, steel, 10)
    for z in (0.66, 0.90):
        k.pipe([(0.052, 1.935, z), (0.052, 2.765, z)], 0.010, steel, 8)
    for s in (-1, 1):
        k.beam((-1.74, 2.35 + s * 0.22, 0.36), (-2.34, 2.35 + s * 0.01, 0.030), 0.012, 0.035, steel)
    k.pipe([(-2.32, 2.35, 0.032), (-2.48, 2.35, 0.014), (-2.48, 2.24, 0.014)], 0.011, steel, 8)
    k.pipe([(-2.48, 2.35, 0.014), (-2.48, 2.46, 0.014)], 0.011, steel, 8)

    leather, brass = fl((0.095, 0.040, 0.018)), fl((0.34, 0.24, 0.09))

    def case(x, y, z, L, W_, H_, col, yaw, cloth=False, straps=False):
        """a suitcase lying or standing: lid with its seam, corners, handle, locks"""
        c_ = fl(col, "cloth" if cloth else "smooth")
        edge = leather if not cloth else rub
        k.push(x, y, z, yaw)
        k.chamfer(-L / 2, L / 2, -W_ / 2, W_ / 2, 0.0, H_, c_, 0.016)
        if k.lod < 2:
            t, y_ = H_ * 0.56, -W_ / 2
            k.box(-L / 2 - 0.0015, L / 2 + 0.0015, -W_ / 2 - 0.0015, W_ / 2 + 0.0015, t - 0.003, t + 0.003, gap, top=False)              # seam of the lid with its two rims
            for d in (-0.010, 0.006):
                k.box(-L / 2 - 0.003, L / 2 + 0.003, -W_ / 2 - 0.003, W_ / 2 + 0.003, t + d, t + d + 0.005, edge if cloth else brass, bottom=True)
            for a in (-0.075, 0.055):
                k.box(a, a + 0.02, y_ - 0.010, y_, H_ * 0.40, H_ * 0.47, brass, bottom=True)
            k.pipe([(-0.065, y_ - 0.005, H_ * 0.44), (-0.055, y_ - 0.034, H_ * 0.43), (0.055, y_ - 0.034, H_ * 0.43), (0.065, y_ - 0.005, H_ * 0.44)], 0.0085, leather, 7)
            for x_ in (-0.32, 0.32):
                k.box(x_ * L - 0.016, x_ * L + 0.016, y_ - 0.006, y_, t - 0.030, t + 0.030, brass, bottom=True)                             # locks
            if k.lod == 0:
                for sx in (-1, 1):                                                                                                         # corner caps
                    for sy in (-1, 1):
                        for lo, hi in ((-0.002, 0.042), (H_ - 0.042, H_ + 0.002)):
                            k.box(*sorted((sx * (L / 2 + 0.002), sx * (L / 2 - 0.045))), *sorted((sy * (W_ / 2 + 0.002), sy * (W_ / 2 - 0.045))), lo, hi, edge, bottom=True)
                if straps:
                    for q in (-0.22, 0.22):
                        k.box(q * L - 0.013, q * L + 0.013, -W_ / 2 - 0.0045, W_ / 2 + 0.0045, -0.001, H_ + 0.0035, leather, bottom=True)
                        k.box(q * L - 0.018, q * L + 0.018, -W_ / 2 - 0.009, -W_ / 2 - 0.004, H_ * 0.62, H_ * 0.62 + 0.03, brass, bottom=True)
        k.pop()
    k.quiet += 1
    case(-1.30, 2.32, 0.445, 0.70, 0.46, 0.19, (0.022, 0.035, 0.060), 87, cloth=True)
    case(-1.27, 2.30, 0.637, 0.60, 0.40, 0.165, (0.155, 0.070, 0.030), 95, straps=True)
    case(-0.76, 2.14, 0.445, 0.60, 0.20, 0.42, (0.050, 0.055, 0.045), 3, cloth=True)
    case(-0.76, 2.38, 0.445, 0.54, 0.17, 0.37, (0.21, 0.165, 0.105), -2)
    case(-0.28, 2.50, 0.445, 0.44, 0.31, 0.15, (0.060, 0.016, 0.014), 80)
    if k.lod < 2:                                                                                                            # a soft bag that has sunk a little, tied at the top
        n_, rings = 14, []
        for z, q in ((0.0, 0.10), (0.012, 0.155), (0.07, 0.185), (0.16, 0.18), (0.25, 0.165), (0.31, 0.12), (0.345, 0.05), (0.365, 0.034), (0.40, 0.055), (0.425, 0.062)):
            rings.append([(-0.80 + 0.03 * z + q * (1 + 0.07 * math.sin(3 * u + z * 14) + 0.05 * math.sin(7 * u + z * 5)) * math.cos(u) * 1.15, 2.64 + q * 0.78 * (1 + 0.08 * math.sin(4 * u + 1 + z * 11)) * math.sin(u), 0.445 + z) for u in [2 * math.pi * i / n_ for i in range(n_)]])
        k.loft(rings, fl((0.055, 0.062, 0.036), "cloth"), ends=(False, True))
        k.pipe([(-0.80 + 0.04 * math.cos(u), 2.64 + 0.032 * math.sin(u), 0.445 + 0.362) for u in [2 * math.pi * i / 8 for i in range(9)]], 0.006, leather, 5)
    k.quiet -= 1


def paving(k):
    """apron and taxiway as one flat slab; x = along the runway, y = left of it (metres from its centre); lateral = -y. Texture position = metres"""
    R = 11.0
    A0, A1, L0, L1 = -455.0, -205.0, 42.0, 106.0       # apron; the taxiway leaves it at y = 42 towards the runway (y = 14)
    T0, T1, E = -307.0, -293.0, 14.0
    arc = lambda cx, cy, a0, a1, n=8: [(cx + R * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + R * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]      # noqa: E731
    out = [(A0, L0)] + arc(T0 - R, L0 - R, 90, 0) + arc(T0 - R, E + R, 0, -72) + arc(T1 + R, E + R, 252, 180) + arc(T1 + R, L0 - R, 180, 90) + [(A1, L0), (A1, L1)]
    ways = [(-228.0, -216.0, 124.0), (-272.0, -252.0, 130.0)]                         # lead-ins to the hangars
    for w0, w1, l in ways:
        out += [(w1, L1), (w1, l), (w0, l), (w0, L1)]
    out += [(A0, L1)]
    parts = [[(A0, L0), (A1, L0), (A1, L1), (A0, L1)]] + [[(w0, L1), (w1, L1), (w1, l), (w0, l)] for w0, w1, l in ways]
    neck = arc(T0 - R, L0 - R, 90, 0) + arc(T0 - R, E + R, 0, -72) + arc(T1 + R, E + R, 252, 180) + arc(T1 + R, L0 - R, 180, 90)
    m = len(neck) // 2
    left, right = neck[:m], neck[m:][::-1]
    for (a, b), (c, d) in zip(zip(left[:-1], left[1:]), zip(right[:-1], right[1:])):
        parts.append([b, d, c, a])
    s = St("concrete", (0.4, 0.4, 0.38), dirt=False)
    for p in parts:
        k.poly([(x, y, 0) for x, y in p], s, [(x, y) for x, y in p], ao=1.0)
    for a, b in zip(out, out[1:] + out[:1]):
        L = math.dist(a, b)
        n = ((b[1] - a[1]) / L, (a[0] - b[0]) / L)                                      # nearly level into the gravel, which the material draws where the face is not level; a steep edge was a dark line round the slab
        for o0, z0, o1, z1, s0, s1 in ((0.0, 0.0, 0.45, -0.02, 1.0, 0.75), (0.45, -0.02, 1.50, -0.12, 0.75, 0.3), (1.50, -0.12, 1.80, -0.40, 0.3, 0.3)):
            k.poly([(b[0] + n[0] * o0, b[1] + n[1] * o0, z0), (a[0] + n[0] * o0, a[1] + n[1] * o0, z0), (a[0] + n[0] * o1, a[1] + n[1] * o1, z1), (b[0] + n[0] * o1, b[1] + n[1] * o1, z1)], s, [b, a, a, b], ao=1.0, fall=(s0, s0, s1, s1))


def SM_Cessna_Hulls(k):
    """what one can bump into at a parked Cessna: never drawn, stands in for the 36000 triangles of the aircraft (origin = centre of gravity)"""
    st = DARKM
    for x0, x1, w, z0, z1 in ((0.95, 2.35, 0.48, -0.55, 0.42), (-1.5, 0.95, 0.55, -0.62, 1.2), (-5.6, -1.5, 0.22, -0.25, 0.5)):
        k.box(x0, x1, -w, w, z0, z1, st)
    k.box(-0.75, 0.8, -5.5, 5.5, 1.08, 1.28, st)                                   # wing
    k.box(-5.75, -4.6, -1.7, 1.7, 0.24, 0.36, st)                                  # tailplane
    k.box(-5.9, -4.7, -0.06, 0.06, 0.4, 1.6, st)                                   # fin
    for x, y in ((1.35, 0), (-0.45, 1.25), (-0.45, -1.25)):                        # wheels
        k.block(x - 0.2, x + 0.2, y - 0.12, y + 0.12, -1.1, -0.5)


# ---- other aircraft on the apron: wing below the cabin, one engine or two ------------------------------------------------------------------
def _plane(k, tab, wing, tail, engines, stripe, glass, reg):
    """tab: fuselage as (x, bottom, top, half width); wing: (x of the leading edge, chord, half span, z, tip chord, tip z); the origin is on the ground"""
    n = (20, 12, 8)[k.lod]
    paint = St("smooth", (0.74, 0.73, 0.69), dirt=False)
    accent = St("smooth", (0.40, 0.05, 0.04), ACC, dirt=False)
    dark = St("smooth", (0.03, 0.03, 0.035), dirt=False)

    def at(x):
        for a, b in zip(tab[:-1], tab[1:]):
            if x <= b[0]:
                t = (x - a[0]) / (b[0] - a[0])
                t2 = t * t * (3 - 2 * t) if len(tab) > 99 else t
                return [a[i] + (b[i] - a[i]) * t2 for i in range(1, 4)]
        return list(tab[-1][1:])

    def skin(x, a, o=0.0):
        """point on the fuselage; a = 0 at the left side, a quarter turn = top"""
        zb, zt, w = at(x)
        zm = zb + (zt - zb) * 0.42
        c, s = math.cos(a), math.sin(a)
        e = 0.78
        y = math.copysign(abs(c) ** e, c) * (w + o)
        z = zm + math.copysign(abs(s) ** e, s) * ((zt - zm if s > 0 else zm - zb) + o)
        if s > 0:
            y *= 1.0 - 0.22 * s * min(1.0, max(0.0, (zt - zb - 0.8) * 2.0))         # the cabin narrows towards the roof
        return (x, y, z)
    xs = [t[0] for t in tab]
    if k.lod < 2:
        xs = sorted({round(a + (b - a) * i / 2, 3) for a, b in zip(xs[:-1], xs[1:]) for i in range(3)})
    R = [[skin(x, 2 * math.pi * i / n) for i in range(n)] for x in xs]
    for q in range(3):
        a, b = q * (len(R) - 1) // 3, (q + 1) * (len(R) - 1) // 3
        k.solid([p for r in R[a:b + 1] for p in r[::max(1, n // 8)]])
    k.quiet += 1
    for A, B_ in zip(R[:-1], R[1:]):
        for i in range(n):
            j = (i + 1) % n
            zc = (A[i][2] + A[j][2] + B_[i][2] + B_[j][2]) / 4
            xm = (A[i][0] + B_[i][0]) / 2
            k.poly([A[i], A[j], B_[j], B_[i]], accent if stripe(xm, zc, math.sin(2 * math.pi * (i + 0.5) / n)) else paint, smooth=True)
    k.poly(R[0][::-1], paint)
    k.poly(R[-1], dark)

    def foil(x, y, z, c, th=0.13, up=False):
        m = (9, 6, 4)[k.lod]
        T = [0.5 - 0.5 * math.cos(math.pi * i / m) for i in range(m + 1)]
        y_ = lambda t: 5 * th * (0.2969 * math.sqrt(t) - 0.126 * t - 0.3516 * t * t + 0.2843 * t ** 3 - 0.1036 * t ** 4) * c      # noqa: E731
        pts = [(x - t * c, y_(t) + 0.02 * c * math.sin(math.pi * t)) for t in T] + [(x - t * c, -y_(t) * 0.8 + 0.02 * c * math.sin(math.pi * t)) for t in T[::-1][1:-1]]
        return [(px, y + pz, z) for px, pz in pts] if up else [(px, y, z + pz) for px, pz in pts]

    def surface(stations, up=False, tip=accent):
        rr = [foil(*s, up=up) for s in stations]
        k.quiet -= 1
        k.solid([p for r in (rr[0], rr[-1]) for p in r[::3]])
        k.quiet += 1
        ccw = (stations[-1][2] > stations[0][2]) if up else (stations[-1][1] < stations[0][1])
        for q, (A, B_) in enumerate(zip(rr[:-1], rr[1:])):
            m = len(A)
            for i in range(m):
                j = (i + 1) % m
                f = [A[i], A[j], B_[j], B_[i]]
                k.poly(f if ccw else f[::-1], tip if q == len(rr) - 2 else paint, smooth=True)
        k.poly(rr[-1] if ccw else rr[-1][::-1], tip)
        return rr
    xl, c0, half, z0, c1, z1 = wing
    for s in (-1, 1):
        at_ = lambda f: (xl - 0.18 * f * (c0 - c1), s * half * f, z0 + (z1 - z0) * f, c0 + (c1 - c0) * f)      # noqa: E731, B023
        surface([at_(f) for f in (0.0, 0.5, 0.9, 1.0)])
        if k.lod == 0:                                    # gaps of flap and aileron, a landing light, a walkway of black grip
            for f0, f1 in ((0.13, 0.52), (0.54, 0.92)):
                a, b = at_(f0), at_(f1)
                za, zb = a[2] + 0.030 * a[3], b[2] + 0.030 * b[3]
                q = [(a[0] - a[3] * 0.745, a[1], za), (a[0] - a[3] * 0.757, a[1], za), (b[0] - b[3] * 0.757, b[1], zb), (b[0] - b[3] * 0.745, b[1], zb)]
                q = [(u, v, w_ + 0.035) for u, v, w_ in q]
                k.poly(q if s > 0 else q[::-1], dark)
            a = at_(0.13)
            q = [(a[0] - a[3] * 0.30, a[1] + s * d_, a[2] + a[3] * 0.085) for d_ in (-0.2, 0.12)] + [(a[0] - a[3] * 0.72, a[1] + s * d_, a[2] + a[3] * 0.058) for d_ in (0.12, -0.2)]
            k.poly(q if s < 0 else q[::-1], dark)
    xt, ct, ht, zt_ = tail[:4]
    for s in (-1, 1):
        surface([(xt - 0.10 * f, s * ht * f, zt_, ct * (1 - 0.3 * f), 0.09) for f in (0.0, 0.85, 1.0)])
    xf, cf, zf0, zf1 = tail[4:]
    surface([(xf - 0.62 * f * cf, 0.0, zf0 + (zf1 - zf0) * f, cf * (1 - 0.48 * f), 0.09) for f in (0.0, 0.35, 1.0)], up=True)
    # windows: panes lying on the skin, with a dark seal round them
    if k.lod < 2:
        for x0, x1, a0, a1 in glass:
            for s in ((-1, 1) if a1 < 1.5 else (0,)):
                m = (10 if a1 > 1.5 else 3) if k.lod == 0 else 4 if a1 > 1.5 else 1
                for u in range(m):
                    for o, g, st in ((0.014, 0.0, dark), (0.024, 0.05, GLASS)):
                        a_ = [a0 + (a1 - a0) * (u + d_) / m for d_ in (0, 1)]
                        if u == 0:
                            a_[0] += g
                        if u == m - 1:
                            a_[1] -= g
                        q = [skin(x0 + g * 0.6, a_[0], o), skin(x0 + g * 0.6, a_[1], o), skin(x1 - g * 0.6, a_[1], o), skin(x1 - g * 0.6, a_[0], o)]
                        uv = [(0, u / m), (0, (u + 1) / m), (1, (u + 1) / m), (1, u / m)]
                        if s == 1:
                            q = [(p[0], -p[1], p[2]) for p in q][::-1]
                            uv = uv[::-1]
                        k.rnd_pane = 2.3
                        k.poly(q, st, uv if st == GLASS else None, smooth=True)
    # engines, propellers, wheels
    for x, y, z, r, cowl in engines:
        if cowl:
            prof = [(0.0, 0.62), (0.18, 0.90), (0.7, 1.0), (1.5, 0.92), (2.3, 0.45), (2.7, 0.08)]
            N_ = [[(x - d, y + r * f * math.cos(2 * math.pi * i / n), z - d * 0.05 + r * f * 0.92 * math.sin(2 * math.pi * i / n)) for i in range(n)] for d, f in prof]
            k.quiet -= 1
            k.solid([p for r_ in N_ for p in r_[::max(1, n // 6)]])
            k.quiet += 1
            for q, (A, B_) in enumerate(zip(N_[:-1], N_[1:])):
                for i in range(n):
                    j = (i + 1) % n
                    k.poly([A[i], B_[i], B_[j], A[j]], accent if q < 2 else paint, smooth=True)
            k.poly(N_[0], dark)
        k.cyl((x - 0.02, y, z), 0.15, 0.11, 0.14, METAL.but(dirt=False), 12, axis="x", cap=False)
        k.cyl((x + 0.12, y, z), 0.11, 0.0, 0.17, METAL.but(dirt=False), 12, axis="x")
        for s in (-1, 1):
            ca, sa = math.cos(0.5 + y), math.sin(0.5 + y)
            if k.lod == 0:
                for f0, f1, w0, w1, c_ in ((0.10, 0.45, 0.10, 0.15, dark), (0.45, 0.88, 0.15, 0.11, dark), (0.88, 0.96, 0.11, 0.07, YEL.but(dirt=False))):
                    for face in (1, -1):
                        q = [(x + 0.06 + face * 0.012 + w_ * 0.25 * e_, y + s * f * ca - e_ * w_ / 2 * sa, z + s * f * sa + e_ * w_ / 2 * ca) for f, w_, e_ in ((f0, w0, -1), (f1, w1, -1), (f1, w1, 1), (f0, w0, 1))]
                        k.poly(q if face * s > 0 else q[::-1], c_)
            else:
                k.beam((x + 0.06, y, z), (x + 0.06, y + s * 0.95 * ca, z + s * 0.95 * sa), 0.03, 0.12, dark)
        if k.lod == 0:                                    # intakes and exhaust
            for s in (-1, 1):
                k.cyl((x - 0.10, y + s * 0.24, z - 0.02), 0.085, 0.085, 0.09, dark, 10, axis="x")
            k.pipe([(x - 0.75, y + 0.18, z - 0.38), (x - 0.98, y + 0.2, z - 0.56)], 0.035, METAL, 7)
    return at


def plane_low(k):
    """touring aircraft with the wing below the cabin, 7.3 m long, 10 m span"""
    tab = [(-4.9, 0.98, 1.13, 0.04), (-3.6, 0.86, 1.28, 0.20), (-2.2, 0.72, 1.50, 0.38), (-1.35, 0.64, 1.86, 0.50), (-0.55, 0.60, 2.03, 0.56), (0.25, 0.60, 1.98, 0.55), (0.85, 0.62, 1.52, 0.52), (1.5, 0.66, 1.46, 0.46), (2.1, 0.74, 1.40, 0.38), (2.28, 0.82, 1.32, 0.27)]
    _plane(k, tab, (0.62, 1.60, 5.0, 0.72, 1.15, 1.22), (-3.95, 0.95, 1.85, 1.08, -3.55, 1.35, 1.15, 2.35), [(2.28, 0.0, 1.10, 0.0, False)],
           lambda x, z, s: -0.35 < s < 0.10, [(-1.45, -0.62, 0.42, 1.12), (-0.52, 0.22, 0.40, 1.14), (0.30, 0.84, 0.50, math.pi - 0.50)], "reg")
    rub = WHITE.but(dirt=False)
    for x, y, h in ((-0.25, 1.35, 0.76), (-0.25, -1.35, 0.76), (1.75, 0.0, 0.72)):
        k.pipe([(x, y, 0.22), (x + 0.02, y, h)], 0.045, METAL, 8)
        k.tyre(x, y, 0.20, 0.20, 0.15, rub)
        k.quiet -= 1
        k.block(x - 0.2, x + 0.2, y - 0.1, y + 0.1, 0, 0.6)
        k.quiet += 1
        if k.lod < 2:                                     # spat
            for s in (-1, 1):
                q = [(x + 0.30, y + s * 0.03, 0.24), (x + 0.12, y + s * 0.12, 0.42), (x - 0.20, y + s * 0.11, 0.40), (x - 0.48, y + s * 0.01, 0.27), (x - 0.15, y + s * 0.12, 0.20), (x + 0.12, y + s * 0.12, 0.20)]
                k.poly(q if s < 0 else q[::-1], WHITE.but(dirt=False), smooth=True)
            q = [(x + 0.30, y - 0.03, 0.24), (x + 0.30, y + 0.03, 0.24), (x + 0.12, y + 0.12, 0.42), (x + 0.12, y - 0.12, 0.42)]
            k.poly(q, WHITE.but(dirt=False), smooth=True)
            k.poly([(x + 0.12, y - 0.12, 0.42), (x + 0.12, y + 0.12, 0.42), (x - 0.20, y + 0.11, 0.40), (x - 0.20, y - 0.11, 0.40)], WHITE.but(dirt=False), smooth=True)
            k.poly([(x - 0.20, y - 0.11, 0.40), (x - 0.20, y + 0.11, 0.40), (x - 0.48, y + 0.01, 0.27), (x - 0.48, y - 0.01, 0.27)], WHITE.but(dirt=False), smooth=True)
    _reg(k, "reg", -2.6, 0.40, 1.18)
    k.quiet = 0


def plane_twin(k):
    """commuter with two engines, 10.4 m long, 13 m span"""
    tab = [(-6.6, 1.55, 1.80, 0.05), (-5.0, 1.20, 1.98, 0.30), (-3.2, 0.92, 2.20, 0.58), (-1.9, 0.80, 2.36, 0.70), (0.4, 0.76, 2.38, 0.72), (1.35, 0.78, 2.26, 0.68), (1.95, 0.82, 1.86, 0.60), (2.9, 0.92, 1.66, 0.44), (3.6, 1.06, 1.46, 0.22), (3.8, 1.18, 1.34, 0.08)]
    _plane(k, tab, (0.75, 2.05, 6.6, 0.98, 1.10, 1.62), (-5.3, 1.25, 2.6, 1.85, -4.55, 1.9, 1.85, 3.75), [(1.75, 2.15, 1.42, 0.42, True), (1.75, -2.15, 1.42, 0.42, True)],
           lambda x, z, s: -0.62 < s < 0.02 and x < 3.3, [(-2.75, -2.20, 0.40, 0.92), (-1.95, -1.40, 0.38, 0.95), (-1.15, -0.60, 0.38, 0.95), (-0.35, 0.20, 0.38, 0.95), (0.50, 1.28, 0.38, 1.05), (1.38, 1.93, 0.45, math.pi - 0.45)], "reg2")
    for x, y, h in ((-0.35, 2.15, 1.05), (-0.35, -2.15, 1.05), (2.75, 0.0, 0.95)):
        k.pipe([(x, y - 0.14, 0.28), (x, y - 0.14, h)], 0.05, METAL, 8)
        k.beam((x - 0.02, y - 0.14, 0.62), (x - 0.42, y - 0.14, h), 0.04, 0.04, METAL)
        k.tyre(x, y, 0.29, 0.29, 0.19, WHITE)
        k.quiet -= 1
        k.block(x - 0.25, x + 0.25, y - 0.15, y + 0.15, 0, 0.9)
        k.quiet += 1
    if k.lod == 0:                                        # door with a line round it
        for a, b, c, d in ((-2.72, -2.70, 1.15, 2.05), (-3.30, -3.28, 1.15, 2.05)):
            k.box(a, b, 0.60, 0.72, c, d, DARKM.but(dirt=False))
    _reg(k, "reg2", -3.9, 0.52, 1.62)
    k.quiet = 0


def _reg(k, name, x, y, z):
    """registration on both sides of the tail boom, letters only"""
    if k.lod:
        return
    from make_kit_textures import SIGNS
    u0, v0, u1, v1 = SIGNS[name]
    st = St("signs", dirt=False)
    for s in (-1, 1):
        k.poly([(x - s * 0.45, s * (y + 0.02 - 0.0), z - 0.11), (x + s * 0.45, s * (y + 0.02), z - 0.11), (x + s * 0.45, s * (y + 0.02), z + 0.11), (x - s * 0.45, s * (y + 0.02), z + 0.11)][::-1], st, [(u1, v0), (u0, v0), (u0, v1), (u1, v1)][::-1])


def stand_kit(k):
    """round a parked high-wing aircraft (nose +x, origin under its centre of gravity): chocks with their rope, lines to the rings in the slab, pitot cover, a drip tray"""
    rope = St("cloth", (0.50, 0.42, 0.26), dirt=False)
    for x, y in ((1.35, 0.0), (-0.45, 1.25), (-0.45, -1.25)):
        for s in (-1, 1):
            a = x + s * 0.20
            q = [(a, 0.0), (a + s * 0.20, 0.0), (a + s * 0.05, 0.13), (a, 0.13)]
            for e, f in ((y - 0.13, 1), (y + 0.13, -1)):
                p = [(u, e, v) for u, v in q]
                k.poly(p if s * f > 0 else p[::-1], YEL)
            for (u0, v0), (u1, v1) in zip(q[1:], q[2:] + q[:1]):
                p = [(u0, y - 0.13, v0), (u0, y + 0.13, v0), (u1, y + 0.13, v1), (u1, y - 0.13, v1)]
                k.poly(p if s > 0 else p[::-1], YEL)
        if k.lod == 0:
            k.pipe([(x - 0.3, y + 0.15, 0.05), (x - 0.1, y + 0.24, 0.015), (x + 0.15, y + 0.22, 0.015), (x + 0.3, y + 0.15, 0.05)], 0.010, rope, 4)
    for a, b in (((-0.2, 4.3, 2.16), (-2.0, 4.6, 0.03)), ((-0.2, -4.3, 2.16), (-2.0, -4.6, 0.03)), ((-5.6, 0.0, 0.80), (-7.5, 0.0, 0.03))):
        k.pipe([a, b], 0.013 if k.lod == 0 else 0.018, rope, 4)
        if k.lod == 0:
            k.pipe([b, (b[0] - 0.25, b[1] + 0.2, 0.015), (b[0] - 0.55, b[1] + 0.05, 0.015), (b[0] - 0.35, b[1] - 0.18, 0.015), (b[0] - 0.05, b[1] - 0.12, 0.015)], 0.013, rope, 4)      # the end lies in a loop
    k.box(1.25, 1.85, -0.75, -0.25, 0.0, 0.05, METAL)


def hose(k):
    """fuel hose laid out from the lorry (origin) to an aircraft 9 m in front of it (+x), with nozzle, earthing cable and a mat"""
    n = (40, 16, 8)[k.lod]
    pts = [(9.0 * t, 0.9 * math.sin(t * 7.0) * math.sin(math.pi * t) + 0.35 * math.sin(t * 15.0) * t * (1 - t), 0.032) for t in [i / n for i in range(n + 1)]]
    k.pipe([(0.0, 0.0, 0.75), (0.02, 0, 0.3)] + pts[1:], 0.026, St("smooth", (0.035, 0.034, 0.034), dirt=False), 7 if k.lod == 0 else 4)
    k.pipe([pts[-1], (9.15, 0, 0.06), (9.28, 0.0, 0.10)], 0.022, METAL, 6)
    if k.lod < 2:
        k.box(8.9, 9.7, -0.35, 0.35, 0.0, 0.012, St("smooth", (0.045, 0.045, 0.045), dirt=False))
        k.pipe([(9.25, 0.0, 0.10), (9.40, 0.0, 0.10), (9.40, 0.0, 0.03)], 0.012, St("smooth", (0.45, 0.06, 0.03), dirt=False), 4)
        k.pipe([(0.2, 0.5, 0.5), (1.0, 0.9, 0.02), (4.0, 1.7, 0.015), (7.0, 0.9, 0.015), (8.8, 0.7, 0.02)], 0.007, St("smooth", (0.10, 0.30, 0.10), dirt=False), 4)
