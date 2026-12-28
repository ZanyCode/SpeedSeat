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
    fl = lambda c, sl="smooth", **q: St(sl, c, dirt=False, **q)      # noqa: E731  (no splashed mud: it turned rubber and steel into wood)
    red, dark, rub = fl((0.36, 0.030, 0.018)), fl((0.050, 0.052, 0.055)), fl((0.022, 0.022, 0.023))
    chrome, pale, steel = fl((0.42, 0.42, 0.41)), fl((0.56, 0.54, 0.46)), fl((0.17, 0.172, 0.17))
    yel, yel2, primer, bare = fl((0.50, 0.285, 0.022)), fl((0.44, 0.245, 0.020)), fl((0.10, 0.052, 0.032)), fl((0.24, 0.235, 0.22))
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
                for _ in range(16):                                                                                  # flakes, most of them low and at the edges of the doors
                    at_edge = r.random() < 0.45
                    x = r.choice((x0 + 0.06, -0.075, -0.04, x1 - 0.06)) + r.uniform(-0.008, 0.012) if at_edge else r.uniform(x0 + 0.07, x1 - 0.07)
                    z = r.uniform(z0 + 0.05, z1 - 0.10) if at_edge else z0 + 0.048 + abs(r.gauss(0, 0.018))
                    chip((x, y + s * 0.0112, z), u, v, r.uniform(0.004, 0.015), r.choice((primer, primer, bare)))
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
    k.beam((-1.55, 0, 0.17), (-1.78, 0, 0.12), 0.030, 0.045, steel)
    k.pipe([(-1.83 + 0.045 * math.cos(q), 0.045 * math.sin(q), 0.112) for q in [j_ * math.pi / 5 for j_ in range(11)]], 0.011, steel, 6)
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
        k.beam((-1.74, 2.35 + s * 0.22, 0.36), (-2.22, 2.35 + s * 0.01, 0.17), 0.012, 0.035, steel)
    k.pipe([(-2.20, 2.35, 0.17), (-2.36, 2.35, 0.13), (-2.36, 2.24, 0.13)], 0.011, steel, 8)
    k.pipe([(-2.36, 2.35, 0.13), (-2.36, 2.46, 0.13)], 0.011, steel, 8)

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
