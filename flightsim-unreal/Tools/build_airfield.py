"""Buildings and equipment of the airfield (used by build_buildings.py), built with kitmesh.K. Front = +x, towards the apron."""
import math

from build_houses import D, W, chair, meter, pot
from kitmesh import (ACC, BLACK, BLOCK, BOARDW, CLOTH, CONC, CORR, DARKM, GLASS, INSIDE, METAL, PLAST, ROOF, RUST, St, TRIM, WALL, WHITE, WOOD)

SHEET = St("box", (0.50, 0.54, 0.53))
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
    k.eave = ze
    L, D_ = y1 - y0, x1 - x0
    win = [dict(u=2.2 + i * 4.4, z=3.0, w=2.6, h=0.9, kind="shop", t=0.07) for i in range(int(D_ / 4.4))]
    gate = [dict(u=L / 2, z=p + 0.06, w=dw, h=dh - p - 0.06, kind="hole")]
    z = p + 0.06
    k.wall((x1, y1), (x0, y1), z, ze, wall, win, 0.08, trim)
    k.wall((x0, y0), (x1, y0), z, ze, wall, win, 0.08, trim)
    k.wall((x0, y1), (x0, y0), z, ze, wall, [dict(u=L * 0.3, z=3.0, w=2.6, h=0.9, kind="shop", t=0.07), dict(u=L * 0.7, z=3.0, w=2.6, h=0.9, kind="shop", t=0.07)], 0.08, trim)
    k.wall((x1, y0), (x1, y1), z, ze, wall, [dict(gate[0], kind="none", casing=False)], 0.08, trim)
    zm = (y0 + y1) / 2
    for X, s in ((x1, 1), (x0, -1)):                    # closed gables
        t = [(X, y0, ze), (X, y1, ze), (X, zm, zr)]
        k.solid([(X - s * o, y, z_) for _, y, z_ in t for o in (0, 0.2)])
        k.poly(t if s > 0 else [t[1], t[0], t[2]], wall)
        if k.lod < 2:                                   # louvred vent under the ridge
            k.box(X - 0.03 if s < 0 else X, X if s < 0 else X + 0.03, zm - 0.8, zm + 0.8, zr - 1.65, zr - 0.95, trim, bottom=True)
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


def bench_tools(k, x, y, yaw):
    """work bench with a tool wall"""
    k.push(x, y, 0.06, yaw)
    k.box(-0.35, 0.35, -1.6, 1.6, 0.82, 0.9, WOOD, bottom=True)
    for a in (-1.5, 0, 1.5):
        k.box(-0.3, 0.3, a - 0.05, a + 0.05, 0, 0.82, STEEL)
    k.box(-0.42, -0.38, -1.7, 1.7, 1.05, 2.0, WOOD)
    if k.lod == 0:
        for i in range(12):
            q = -1.5 + i * 0.26
            k.box(-0.38, -0.35, q, q + 0.05, 1.5 - 0.1 * (i % 3), 1.85, METAL if i % 2 else St("smooth", (0.4, 0.05, 0.03), dirt=False))
        k.box(-0.2, 0.15, -1.3, -0.9, 0.9, 1.12, St("smooth", (0.45, 0.05, 0.03), dirt=False))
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
                k.box(x0 + 0.42, x0 + 0.85, y, y + w_, z, z + k.rnd.uniform(0.15, 0.42), St("smooth", k.rnd.choice(((0.24, 0.16, 0.085), (0.07, 0.10, 0.14), (0.20, 0.13, 0.07), (0.22, 0.20, 0.165), (0.08, 0.11, 0.085), (0.17, 0.06, 0.04))), dirt=False))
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
    P = PLAST.but(tint=0, col=(0.78, 0.72, 0.58))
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
    k.sign("platz", 7.6, 0.95, x1 + 2.72, 1.8, ze + 0.12)
    for y in (4.2, 6.0, -1.8):
        k.box(x1 + 0.3, x1 + 0.75, y - 0.75, y + 0.75, b + 0.42, b + 0.46, WOOD, bottom=True)
        for s in (-0.6, 0.6):
            k.box(x1 + 0.35, x1 + 0.7, y + s - 0.04, y + s + 0.04, b, b + 0.42, STEEL)
    pot(k, x1 + 1.6, 2.2, b, 0.25)
    pot(k, x1 + 1.6, -2.6, b, 0.25)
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
    P = PLAST.but(tint=0, col=(0.78, 0.76, 0.70))
    k.box(-2.7, 2.7, -2.7, 2.7, -0.6, 0.25, CONC)
    k.eave = 9.0
    k.body(-2.3, 2.3, -2.3, 2.3, 0.25, 9.0, P, {"x+": [D(1.2, 0.25, 1.0, leaf=St("smooth", (0.06, 0.13, 0.22)))] + [W(3.1, 2.8 + 2.9 * i, 1.0, 1.0, 0) for i in range(2)], "y+": [W(2.3, 1.4 + 2.9 * i, 1.0, 1.0, 0) for i in range(3)],
                                                "y-": [W(2.3, 1.4 + 2.9 * i, 1.0, 1.0, 0) for i in range(3)], "x-": [W(2.3, 2.8 + 2.9 * i, 1.0, 1.0, 0) for i in range(2)]}, reveal=0.2)
    k.eave = None
    for z in (3.1, 6.0):
        k.box(-2.36, 2.36, -2.36, 2.36, z, z + 0.16, BLUE, bottom=True)
    k.box(-3.6, 3.6, -3.6, 3.6, 9.0, 9.22, CONC, bottom=True)
    for a, b in (((-3.5, -3.5), (3.5, -3.5)), ((3.5, -3.5), (3.5, 3.5)), ((3.5, 3.5), (-3.5, 3.5)), ((-3.5, 3.5), (-3.5, -3.5))):
        k.rail(a, b, 9.22, WHITE, gap=0.35)
    # cab: eight sides, panes leaning outward
    n = 8
    r0, r1, r2, z0, z1, z2 = 2.35, 2.35, 2.75, 9.22, 10.15, 11.9
    P0 = lambda r, i, z: (r * math.cos(math.pi / 8 + 2 * math.pi * i / n), r * math.sin(math.pi / 8 + 2 * math.pi * i / n), z)      # noqa: E731
    for i in range(n):
        k.poly([P0(r0, i, z0), P0(r0, i + 1, z0), P0(r1, i + 1, z1), P0(r1, i, z1)], P)
        k.rnd_pane = 2.0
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
    T = RUST.but(col=(0.72, 0.72, 0.68))
    T = St("smooth", (0.74, 0.74, 0.70))
    k.cyl((-2.05, -2.6, 1.85), 0.95, 0.95, 5.2, T, 20, axis="y", cap=False)
    k.cyl((-2.05, 2.6, 1.85), 0.95, 0.35, 0.28, T, 20, axis="y")
    k.cyl((-2.05, -2.88, 1.85), 0.35, 0.95, 0.28, T, 20, axis="y", cap=False, bottom=True)
    if k.lod < 2:
        for y in (-1.9, 0, 1.9):
            k.cyl((-2.05, y - 0.05, 1.85), 0.962, 0.962, 0.10, BLUE, 20, axis="y", cap=False)
        k.cyl((-2.05, 0.6, 2.75), 0.25, 0.25, 0.18, STEEL, 12)
        k.pipe([(-2.05, 1.1, 2.75), (-2.05, 1.1, 4.0), (-2.05, 1.3, 4.05)], 0.035, METAL, 6)
        k.pipe([(-1.6, -2.7, 1.2), (-1.0, -2.7, 0.9), (0.2, -2.7, 0.9), (0.2, -1.0, 0.9), (0.9, -1.0, 0.7)], 0.04, STEEL, 6)
    k.box(0.6, 1.2, -1.35, -0.55, 0.12, 1.5, St("smooth", (0.70, 0.70, 0.66)))
    k.box(0.58, 1.22, -1.37, -0.53, 1.5, 1.72, St("smooth", (0.45, 0.04, 0.03)))
    if k.lod < 2:
        k.box(1.2, 1.215, -1.2, -0.7, 1.05, 1.38, St("smooth", (0.03, 0.035, 0.04), dirt=False))
        k.cyl((0.9, -0.5, 0.75), 0.36, 0.36, 0.16, BLACK, 14, axis="y", bottom=True)            # hose reel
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
    k.cyl((0, 0, -0.25), 0.28, 0.26, 0.28, CONC, 12)
    k.cyl((0, 0, 0.03), 0.035, 0.03, 0.22, YEL, 8)
    k.cyl((0, 0, 0.25), 0.075, 0.085, 0.06, YEL, 10)
    k.lathe((0, 0, 0.31), [(0.07, 0), (0.075, 0.05), (0.055, 0.12), (0.0001, 0.145)], St("smooth", (0.75, 0.78, 0.78), dirt=False), 10)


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
    red, dark, rub = St("smooth", (0.46, 0.035, 0.02)), St("smooth", (0.045, 0.045, 0.048)), St("smooth", (0.018, 0.018, 0.02), dirt=False)
    chrome, pale = St("smooth", (0.45, 0.45, 0.44), dirt=False), St("smooth", (0.62, 0.60, 0.52))
    # power unit: frame, housing in two parts, louvres, control panel, cable on its hooks
    for y in (-0.36, 0.36):
        k.box(-0.86, 0.80, y - 0.04, y + 0.04, 0.27, 0.35, dark, bottom=True)
    k.chamfer(-0.80, 0.34, -0.44, 0.44, 0.36, 1.02, YEL, 0.045)
    k.chamfer(0.36, 0.76, -0.44, 0.44, 0.36, 0.92, YEL, 0.045)
    k.chamfer(-0.74, 0.28, -0.38, 0.38, 1.02, 1.07, dark, 0.02)
    if k.lod < 2:
        for s in (-1, 1):
            k.box(-0.66, 0.02, s * 0.441 - 0.004, s * 0.441 + 0.004, 0.52, 0.90, dark, bottom=True)
            for i in range(9):
                k.beam((-0.65, s * 0.452, 0.545 + i * 0.04), (0.01, s * 0.452, 0.545 + i * 0.04), 0.022, 0.008, YEL)
            k.box(0.12, 0.26, s * 0.452 - 0.012, s * 0.452 + 0.012, 0.72, 0.75, chrome, bottom=True)              # latch
            k.box(-0.30, -0.02, s * 0.446 - 0.003, s * 0.446 + 0.003, 0.925, 0.985, pale, bottom=True)          # plates with writing
            k.box(0.44, 0.68, s * 0.446 - 0.003, s * 0.446 + 0.003, 0.70, 0.82, red, bottom=True)
            for x, z in ((-0.6, 0.40), (0.5, 0.38), (-0.2, 0.41)):                                                   # chipped paint above the frame
                k.box(x, x + 0.13, s * 0.443 - 0.003, s * 0.443 + 0.003, z, z + 0.035, St("rust", (0.45, 0.46, 0.46)), bottom=True)
            k.beam((0.35, s * 0.446, 0.40), (0.35, s * 0.446, 0.98), 0.012, 0.006, rub, up=(1, 0, 0))             # gap between the parts
            for x in (-0.72, 0.22):
                k.box(x - 0.03, x + 0.03, s * 0.30 - 0.03, s * 0.30 + 0.03, 1.07, 1.13, chrome)                   # lifting eyes
        k.box(0.76, 0.775, -0.33, 0.33, 0.50, 0.84, dark, bottom=True)                                            # panel with gauges, switches, sockets
        for y, z, r_ in ((-0.22, 0.74, 0.055), (-0.06, 0.74, 0.055), (0.10, 0.74, 0.055)):
            k.cyl((0.775, y, z), r_, r_, 0.012, chrome, 12, axis="x")
            k.cyl((0.787, y, z), r_ * 0.82, r_ * 0.82, 0.003, pale, 12, axis="x")
        for i in range(5):
            k.box(0.775, 0.80, -0.26 + i * 0.09, -0.235 + i * 0.09, 0.60, 0.64, red if i == 4 else pale, bottom=True)
        k.cyl((0.775, 0.25, 0.60), 0.05, 0.045, 0.05, rub, 10, axis="x")
        k.pipe([(-0.55, 0.20, 1.05), (-0.55, 0.20, 1.26), (-0.66, 0.20, 1.31)], 0.035, St("rust", (0.45, 0.46, 0.46)), 8)                   # exhaust
        for i in range(5):                              # cable rolled up at the back
            ring = [(-0.825 - 0.026 * i, (0.19 + 0.012 * (i % 3)) * math.cos(q), 0.70 - 0.02 * (i % 2) + (0.21 + 0.018 * (i * 2 % 3)) * math.sin(q)) for q in [j * math.pi / 10 for j in range(21)]]
            k.pipe(ring, 0.015, rub, 5)
        k.pipe([(0.80, 0.25, 0.60), (0.98, 0.30, 0.36), (1.15, 0.55, 0.03), (1.6, 0.95, 0.025), (2.0, 0.70, 0.025), (2.15, 0.30, 0.025)], 0.022, rub, 6)
        k.chamfer(2.10, 2.30, 0.18, 0.32, 0.0, 0.10, rub, 0.02)
    for x in (-0.55, 0.50):
        for y in (-0.47, 0.47):
            k.tyre(x, y, 0.2, 0.2, 0.13, YEL)
    k.beam((-0.86, -0.25, 0.31), (-1.55, 0, 0.16), 0.045, 0.045, dark)
    k.beam((-0.86, 0.25, 0.31), (-1.55, 0, 0.16), 0.045, 0.045, dark)
    k.beam((-1.52, 0, 0.17), (-1.80, 0, 0.13), 0.05, 0.05, dark)
    k.cyl((-1.86, 0, 0.10), 0.06, 0.06, 0.05, chrome, 10)
    # fire extinguisher on its trolley
    k.lathe((2.4, -0.75, 0.16), [(0.001, 0), (0.12, 0.02), (0.155, 0.08), (0.155, 0.80), (0.12, 0.92), (0.045, 0.97), (0.045, 1.02), (0.001, 1.02)], red, 14)
    k.box(2.248, 2.252, -0.83, -0.67, 0.55, 0.80, pale)
    for y in (-0.95, -0.55):
        k.tyre(2.52, y, 0.17, 0.17, 0.06, red)
    if k.lod < 2:
        k.pipe([(2.52, -0.95, 0.17), (2.60, -0.93, 0.6), (2.66, -0.93, 1.22), (2.66, -0.57, 1.22), (2.60, -0.57, 0.6), (2.52, -0.55, 0.17)], 0.016, dark, 6)
        k.pipe([(2.4, -0.75, 1.17), (2.25, -0.75, 1.20), (2.16, -0.72, 0.95), (2.18, -0.70, 0.45), (2.30, -0.60, 0.30)], 0.014, rub, 6)
    # tow bar
    k.pipe([(-1.2, -1.9, 0.10), (2.2, -2.1, 0.10)], 0.035, red, 8)
    k.beam((2.2, -2.42, 0.10), (2.2, -1.78, 0.10), 0.05, 0.05, dark)
    for y in (-2.40, -1.80):
        k.beam((2.2, y, 0.10), (2.42, y, 0.14), 0.04, 0.04, chrome)
    k.tyre(0.6, -1.90, 0.10, 0.10, 0.05)
    # luggage cart: steel frame, boards, rail, five pieces of luggage
    for y in (1.92, 2.78):
        k.box(-1.72, 0.06, y - 0.03, y + 0.03, 0.34, 0.41, dark, bottom=True)
    for i in range(7 if k.lod < 2 else 1):
        a_, w_ = (-1.70 + i * 0.25, 0.235) if k.lod < 2 else (-1.70, 1.74)
        k.box(a_, a_ + w_, 1.90, 2.80, 0.41, 0.445, WOOD, bottom=True)
    for x in (-1.40, -0.26):
        for y in (1.93, 2.77):
            k.tyre(x, y, 0.2, 0.2, 0.10, pale)
    k.pipe([(0.04, 1.94, 0.42), (0.10, 1.94, 1.22), (0.12, 2.00, 1.28), (0.12, 2.70, 1.28), (0.10, 2.76, 1.22), (0.04, 2.76, 0.42)], 0.02, chrome, 8)
    k.pipe([(0.07, 1.95, 0.85), (0.07, 2.75, 0.85)], 0.014, chrome, 6)
    k.beam((-1.72, 2.35, 0.36), (-2.35, 2.35, 0.14), 0.04, 0.04, dark)

    def case(x, y, z, L, W_, H_, col, yaw, strap=None):
        c_ = St("smooth", col, dirt=False)
        k.push(x, y, z, yaw)
        k.chamfer(-L / 2, L / 2, -W_ / 2, W_ / 2, 0.0, H_, c_, min(0.045, W_ * 0.18))
        if k.lod < 2:
            for q in (-0.28, 0.28):                     # straps or corner bands
                k.box(q * L - 0.018, q * L + 0.018, -W_ / 2 - 0.006, W_ / 2 + 0.006, 0.02, H_ + 0.006, strap or rub)
            k.box(-L / 2 - 0.004, L / 2 + 0.004, -W_ / 2 - 0.004, W_ / 2 + 0.004, H_ * 0.5 - 0.008, H_ * 0.5 + 0.008, chrome, top=False)
            k.pipe([(-0.09, -W_ / 2, H_ * 0.62), (-0.08, -W_ / 2 - 0.05, H_ * 0.64), (0.08, -W_ / 2 - 0.05, H_ * 0.64), (0.09, -W_ / 2, H_ * 0.62)], 0.012, rub, 6)
        k.pop()
    case(-1.28, 2.30, 0.445, 0.68, 0.44, 0.24, (0.035, 0.060, 0.115), 86)
    case(-1.26, 2.32, 0.690, 0.58, 0.40, 0.20, (0.23, 0.105, 0.045), 93, St("smooth", (0.10, 0.045, 0.02), dirt=False))
    case(-0.72, 2.16, 0.445, 0.62, 0.26, 0.44, (0.075, 0.085, 0.075), 4)
    case(-0.26, 2.52, 0.445, 0.46, 0.34, 0.30, (0.32, 0.27, 0.19), 78, St("smooth", (0.10, 0.045, 0.02), dirt=False))
    bag = St("cloth", (0.09, 0.11, 0.06), dirt=False)
    k.lathe((-0.72, 2.56, 0.445), [(0.001, 0.0), (0.17, 0.01), (0.20, 0.10), (0.19, 0.32), (0.10, 0.44), (0.05, 0.47), (0.08, 0.52), (0.001, 0.52)], bag, 12)      # kit bag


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
        k.poly([(x, y, 0) for x, y in p], s, [(x, y) for x, y in p])
    for a, b in zip(out, out[1:] + out[:1]):
        L = math.dist(a, b)
        n = ((b[1] - a[1]) / L, (a[0] - b[0]) / L)                                      # nearly level into the gravel (a steep edge was a dark line round the slab), then down
        for o0, z0, o1, z1 in ((0.0, 0.0, 0.55, -0.045), (0.55, -0.045, 0.75, -0.30)):
            k.poly([(b[0] + n[0] * o0, b[1] + n[1] * o0, z0), (a[0] + n[0] * o0, a[1] + n[1] * o0, z0), (a[0] + n[0] * o1, a[1] + n[1] * o1, z1), (b[0] + n[0] * o1, b[1] + n[1] * o1, z1)], s, [b, a, a, b])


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
