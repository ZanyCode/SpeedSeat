"""Isla Tormenta: the rooms below the ground (command bunker, tunnel, silo, submarine pen), built with fortkit.FK, called by build_fort_buildings.py.

Frames: +x = north, +y = WEST (Unreal's y = -y here), metres.
  bunker, secret, tunnel, portal   origin local (474, 330, 60): threshold of the blast door
  silo, silo_top                   origin local (760, 60, 150): middle of the shaft, on the pad
  pen, pen_portal                  origin local (505, -330, 0): middle of the mouth, at sea level
  pen_stairs, pen_house            origin local (597.5, -297.5, Z_PLATEAU)
"""
import math

from kitmesh import TILE as TILE_M
from mathutils import Vector

from fort_outside import BAG, BLACK, CON2, CON3, DARKM, F3, METAL, OCH, OLIVE, OLIVE2, REDL, ROOFG, SAND, SHEETG, STEEL, bags, deckchair, win, wrap
from fort_desk import chessman, console, gnome, switchgear, tapes, throne, vase
from fortkit import EARTH, Glow, St

FLAT = ("bunker", "crewrooms", "secret", "tunnel", "silo", "pen", "pen_stairs")
Z_PLATEAU = 65.7


def S(sl, *c):
    return St(sl, c, dirt=False)


CEIL, WALL, BAND = S("f_wall", 0.56, 0.55, 0.49), S("f_old", 0.62, 0.59, 0.47), S("f_old", 0.13, 0.22, 0.15)
RAW, RAW2, FLOOR = S("concrete", 0.40, 0.39, 0.36), S("concrete", 0.27, 0.265, 0.25), S("concrete", 0.23, 0.225, 0.21)
LINO, TILE, WOODI = S("f_floor", 0.30, 0.17, 0.11), S("f_check", 0.80, 0.80, 0.78), S("wood", 1, 1, 1)
YEL, IRON, RUB, WHT = S("smooth", 0.60, 0.36, 0.03), S("smooth", 0.15, 0.16, 0.16), S("smooth", 0.03, 0.03, 0.03), S("smooth", 0.62, 0.61, 0.56)
GRN, RED_, BLU, CLOTH = S("smooth", 0.10, 0.135, 0.08), S("smooth", 0.42, 0.045, 0.03), S("smooth", 0.07, 0.16, 0.26), S("cloth", 0.24, 0.25, 0.17)
METAL = S("f_bare", 0.62, 0.63, 0.61)                     # sheet steel of kitchens and tins
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
NX, NY = (-1, 0, 0), (0, -1, 0)


SKIRT, RAIL = S("f_plank", 0.20, 0.15, 0.10), S("f_steel", 0.30, 0.29, 0.24)


def room(k, x0, x1, y0, y1, z0, z1, wall=WALL, floor=LINO, ceil=CEIL, doors=None, band=BAND, bh=1.25, t=0.35, reveal=True, hull=True, slab=None):
    """faces look inwards. doors: side -> [(from, to, height)] in room coordinates; reveal: this room also makes the inside of the door frame;
    slab: where the floor to stand on ends in +x (default: behind the wall, which is a step above stairs that go down there)"""
    doors, H_ = doors or {}, z1 - z0
    k.quiet += 1
    g, area = k.grid, (x1 - x0) * (y1 - y0)
    k.grid = min(g, 0.30 if k.mood and area < 130 else 0.42 if area < 130 else 0.62 if area < 400 else 1.0)                  # fine enough for the shadows under the furniture
    k.poly([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], floor)
    k.grid = g
    if ceil:
        k.poly([(x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1)], ceil)
    for side, fix, a, b in (("x-", x0, y0, y1), ("y+", y1, x0, x1), ("x+", x1, y1, y0), ("y-", y0, x1, x0)):
        xs = side[0] == "x"
        out = -1 if side[1] == "-" else 1
        P = lambda u, z, o=0.0: (fix + out * o, u, z) if xs else (u, fix + out * o, z)      # noqa: E731

        def B(u0, u1, a_, b_):
            k.quiet -= 1
            if hull and abs(u1 - u0) > 0.02:
                lo, hi = sorted((u0, u1))
                k.block(*(sorted((fix, fix + out * t)) + [lo, hi] if xs else [lo, hi] + sorted((fix, fix + out * t))), a_, b_)
            k.quiet += 1

        def W(u0, u1, a_, b_):
            for lo, hi, st in ((a_, min(b_, z0 + bh), band or wall), (max(a_, z0 + bh), b_, wall)):
                if hi - lo > 0.01 and abs(u1 - u0) > 0.01:
                    k.poly([P(u0, lo), P(u1, lo), P(u1, hi), P(u0, hi)], st)
            if band and a_ == z0 and abs(u1 - u0) > 0.3 and H_ < 5:                                  # skirting and the painted rail above the lower half
                lo, hi = sorted((u0, u1))
                for q0, q1, d_, s_ in ((z0, z0 + 0.11, 0.018, SKIRT), (z0 + bh - 0.012, z0 + bh + 0.022, 0.014, RAIL)):
                    dd = sorted((fix, fix - out * d_))
                    k.box(*(dd + [lo, hi] if xs else [lo, hi] + dd), q0, q1, s_, skip="x" if False else "")
            B(u0, u1, a_, b_)
        sg = 1 if b > a else -1
        D = sorted(doors.get(side, ()), key=lambda d: sg * d[0])
        at = a
        for lo, hi, h in D:
            s, e = (lo, hi) if sg > 0 else (hi, lo)
            W(at, s, z0, z1)
            W(s, e, z0 + h, z1)
            if reveal:
                T = z0 + h
                k.poly([P(s, z0), P(s, z0, t), P(s, T, t), P(s, T)], IRON)
                k.poly([P(e, z0, t), P(e, z0), P(e, T), P(e, T, t)], IRON)
                k.poly([P(s, T), P(s, T, t), P(e, T, t), P(e, T)], IRON)
                k.poly([P(e, z0), P(e, z0, t), P(s, z0, t), P(s, z0)], floor)
                for u, v, p, q in ((s - sg * 0.09, s, z0, T + 0.09), (e, e + sg * 0.09, z0, T + 0.09), (s, e, T, T + 0.09)):      # frame
                    lo_, hi_ = sorted((u, v))
                    d = sorted((fix, fix - out * 0.035))
                    k.box(*(d + [lo_, hi_] if xs else [lo_, hi_] + d), p, q, IRON, bottom=True)
            at = e
        W(at, b, z0, z1)
    k.quiet -= 1
    if hull:
        k.block(x0 - t, x1 + t if slab is None else slab, y0 - t, y1 + t, z0 - 0.4, z0)
        if ceil:
            k.block(x0 - t, x1 + t, y0 - t, y1 + t, z1, z1 + 0.4)


def quiet(fn):
    def g(k, *a, **q):
        k.quiet += 1
        fn(k, *a, **q)
        k.quiet -= 1
    return g


def chair(k, x, y, z, yaw, st=GRN, scale=1.0):
    k.push(x, y, z, yaw, scale=scale)
    k.quiet += 1
    for i in range(5):                                                      # star foot on castors
        a = 2 * math.pi * i / 5
        k.beam((0, 0, 0.12), (0.27 * math.cos(a), 0.27 * math.sin(a), 0.07), 0.05, 0.035, IRON)
        k.ball((0.27 * math.cos(a), 0.27 * math.sin(a), 0.03), 0.032, RUB, n=6)
    k.cyl((0, 0, 0.09), 0.032, 0.026, 0.33, METAL, 10)
    k.cyl((0, 0, 0.40), 0.11, 0.17, 0.045, IRON, 12, bottom=True)
    C = st.but(sl="cloth") if st.sl == "smooth" else st
    k.box(-0.24, 0.24, -0.24, 0.24, 0.44, 0.54, C, bottom=True)
    for s in (-0.15, 0.15):
        k.pipe([(-0.12, s, 0.435), (-0.27, s, 0.44), (-0.315, s, 0.56), (-0.36, s, 0.98)], 0.013, METAL, 6)
    A = [(-0.265, 0.66), (-0.315, 1.06)]
    r = lambda x, z, w, t: [(x + t, -w + 0.03, z), (x + t, w - 0.03, z), (x + t * 0.4, w, z), (x - t, w - 0.02, z), (x - t, -w + 0.02, z), (x + t * 0.4, -w, z)]      # noqa: E731
    k.loft([r(-0.265, 0.64, 0.17, 0.012), r(-0.268, 0.67, 0.21, 0.035), r(-0.285, 0.85, 0.225, 0.045), r(-0.315, 1.03, 0.20, 0.035), r(-0.32, 1.06, 0.16, 0.012)], C, ends=(True, True))
    k.quiet -= 1
    k.pop()


@quiet
def bed(k, x, y, z, yaw, col=(0.13, 0.17, 0.10), messy=False):
    """bunk bed, 2.0 x 0.9, head at -x"""
    k.push(x, y, z, yaw)
    k.quiet -= 1
    k.block(-1.0, 1.0, -0.45, 0.45, 0, 1.75)
    k.quiet += 1
    for a in (-1.0, 0.97):
        for b in (-0.45, 0.42):
            k.box(a, a + 0.04, b, b + 0.04, 0, 1.85, IRON)
        for h in (0.7, 1.8):
            k.box(a, a + 0.04, -0.45, 0.46, h, h + 0.04, IRON, bottom=True)
    for h in (0.40, 1.40):
        s_ = x * 3.1 + y * 1.7 + h
        for i in range(7):                                                     # springs across the frame
            k.box(-0.9 + i * 0.3, -0.87 + i * 0.3, -0.42, 0.42, h - 0.015, h, IRON, bottom=True)
        k.box(-0.97, 0.97, -0.42, 0.42, h, h + 0.11, S("f_cotton", 0.52, 0.50, 0.43), bottom=True)                      # mattress, sheet, blanket, pillow
        k.bedding(-0.96, 0.10, -0.425, 0.425, h + 0.112, S("f_cotton", 0.66, 0.65, 0.60), 0.008, 0.07, s_, 8, 5)
        k.bedding(-0.20 if messy else -0.42, 0.985, -0.44, 0.44, h + (0.140 if messy else 0.130), S("f_cotton", *(v * 1.7 for v in col)), 0.050 if messy else 0.026, 0.17 + 0.05 * math.sin(s_ * 3), s_ + 2, 20, 10, stripe=S("f_cotton", 0.42, 0.38, 0.28))
        k.bedding(-0.50, -0.30, -0.44, 0.44, h + 0.145, S("f_cotton", 0.66, 0.65, 0.60), 0.010, 0.13, s_ + 4, 3, 6) if not messy else None          # the sheet turned back over the blanket
        k.bedding(-0.93, -0.55, -0.30, 0.30, h + 0.13, S("f_cotton", 0.68, 0.67, 0.63), 0.010, 0.0, s_ + 5, 7, 8, puff=0.085)
    s_ = round(x * 7 + y * 3)
    if s_ % 3 != 1:                                                             # towel over the rail at the foot end
        c_ = ((0.19, 0.18, 0.15), (0.13, 0.20, 0.26), (0.17, 0.19, 0.14))[s_ % 3 - 1]
        for i in range(8):
            ya, yb = -0.30 + i * 0.055, -0.30 + (i + 1) * 0.055
            w = lambda y_, h_: 0.030 + 0.012 * math.sin(y_ * 40 + s_) * h_      # noqa: E731,B023
            for sd, L_ in ((1, 0.46), (-1, 0.34)):
                for a_, b_ in ((0.0, 0.5), (0.5, 1.0)):
                    q = [(0.99 + sd * w(y_, h_), y_, 1.855 - L_ * h_ - 0.006 * math.sin(y_ * 23)) for y_, h_ in ((ya, b_), (yb, b_), (yb, a_), (ya, a_))]
                    k.poly(q, S("f_cotton", *c_), smooth=True)
                    k.poly(q[::-1], S("f_cotton", *c_), smooth=True)
            k.poly([(0.96, ya, 1.857), (1.02, ya, 1.857), (1.02, yb, 1.857), (0.96, yb, 1.857)], S("f_cotton", *c_), smooth=True)
    for s in (-1, 1):                                                            # boots, side by side, one pair has fallen over
        k.push(0.62 + s * 0.065, 0.30 * (1 if s_ % 2 else -1), 0.0, 90 + s * 7)
        B_ = S("f_vinyl", 0.055, 0.040, 0.028) if s_ % 4 else S("f_vinyl", 0.20, 0.11, 0.05)
        el = lambda cx, rx, ry, z_: [(cx + rx * math.cos(2 * math.pi * i / 10), ry * math.sin(2 * math.pi * i / 10), z_) for i in range(10)]      # noqa: E731
        k.loft([el(0.03, 0.150, 0.050, 0.0), el(0.03, 0.150, 0.050, 0.025)], RUB)
        k.loft([el(0.03, 0.145, 0.047, 0.025), el(0.02, 0.130, 0.046, 0.065), el(-0.035, 0.070, 0.044, 0.110), el(-0.055, 0.052, 0.045, 0.17), el(-0.055, 0.056, 0.050, 0.25)], B_, ends=(False, False))
        k.loft([el(-0.055, 0.050, 0.044, 0.25), el(-0.055, 0.046, 0.040, 0.17)], IRON, ends=(False, True))
        k.pop()
    k.pop()


@quiet
def shelf(k, x, y, z, yaw, L, h=2.2, what="tins"):
    k.push(x, y, z, yaw)
    k.quiet -= 1
    k.block(-0.25, 0.25, -L / 2, L / 2, 0, h)
    k.quiet += 1
    for a in (-0.24, 0.20):
        for i in range(int(L / 1.2) + 2):
            c = -L / 2 + i * L / (int(L / 1.2) + 1)
            k.box(a, a + 0.04, c - 0.02, c + 0.02, 0, h, IRON)
    r = k.rnd
    m = int(h / 0.52)
    for i in range(m):
        q = 0.12 + i * 0.52
        k.box(-0.25, 0.25, -L / 2, L / 2, q, q + 0.025, IRON, bottom=True)
        c = -L / 2 + 0.12
        while c < L / 2 - 0.1:
            if what == "tins":
                R_, H_ = r.choice(((0.052, 0.115), (0.052, 0.115), (0.075, 0.13), (0.085, 0.20)))        # tins in three sizes: rims, lids, a paper label; some stacked, some gaps
                if r.random() < 0.12:
                    c += R_ * 2
                    continue
                kind = r.choice((("beans", RED_), ("beans", RED_), ("up", S("f_cotton", 0.50, 0.42, 0.22)), (None, S("f_wall", 0.10, 0.22, 0.13)), (None, S("f_wall", 0.55, 0.36, 0.06))))
                for z_ in range(r.randint(1, 2) if H_ < 0.18 else 1):
                    b_, c_ = q + 0.025 + z_ * (H_ + 0.002), (0.10 + r.uniform(-0.02, 0.05), c + R_)
                    k.lathe((c_[0], c_[1], b_), [(R_ + 0.002, 0), (R_ + 0.002, 0.012)], METAL, 10)
                    k.lathe((c_[0], c_[1], b_ + 0.012), [(R_, 0), (R_, H_ - 0.024)], kind[1], 10)
                    k.lathe((c_[0], c_[1], b_ + H_ - 0.012), [(R_ + 0.002, 0), (R_ + 0.002, 0.012), (R_ - 0.007, 0.007), (0, 0.007)], METAL, 10)
                    if kind[0] == "beans":
                        wrap(k, "beans", R_ * 1.003, r.uniform(-0.2, 0.2), b_ + H_ / 2, min(R_ * 1.5, (H_ - 0.03) * 2), 4, c_)
                c += 2 * R_ + r.uniform(0.004, 0.03)
            else:
                break                                                          # boxes are scans: shelf_goods() in fort_buildings_places.py
    k.pop()


def corridor_pipes(k, x0, x1, y, z):
    k.quiet += 1
    for i, (r, c) in enumerate(((0.09, RED_), (0.07, S("smooth", 0.35, 0.36, 0.34)), (0.05, YEL))):
        q = z - 0.18 - i * 0.24
        k.pipe([(x0, y, q), (x1, y, q)], r, c, 8)
        for j in range(int((x1 - x0) / 4)):
            k.box(x0 + 2 + j * 4 - 0.03, x0 + 2 + j * 4 + 0.03, y - r - 0.03, y + r + 0.05, q - r - 0.03, q + r + 0.02, IRON, bottom=True)
    k.quiet -= 1


# ------------------------------------------------------------------ command bunker ---
def portal(k):
    """concrete gateway in the slope with the blast door standing open"""
    W, H, D = 10.5, 13.2, 17.0
    w, h = 2.6, 4.6
    C = CON2
    e = 0.08                                                        # behind the walls of the tunnel, else the two show through each other
    k.box(0.0, D, -W, -w - e, -1.5, H, C)
    k.box(0.0, D, w + e, W, -1.5, H, C)
    k.box(0.0, D, -w - e, w + e, h + e, H, C, bottom=True)
    for s in (-1, 1):
        k.box(-0.12, 0.0, *sorted((s * w, s * (w + 0.32))), -0.4, h + 0.25, CON3)
    k.box(-0.12, 0.0, -w, w, h, h + 0.25, CON3, bottom=True)
    k.box(-0.9, 0.6, -W - 0.5, W + 0.5, H - 0.1, H + 0.6, C, bottom=True)
    for s in (-1, 1):
        for y in (4.4, 8.2):                                            # ribs
            k.box(-0.7, 0.0, *sorted((s * (y + 3.6 if s > 0 and y < 5 else y), s * (y + (4.6 if s > 0 and y < 5 else 1.0)))), -1.0, H - 0.1, C) if not (s > 0 and y < 5) else None
        k.solid([(-8, s * (W + 6), -1), (-8, s * (W + 5.2), -1), (6, s * W, -1), (6, s * (W - 0.8), -1), (-8, s * (W + 6), 1.6), (-8, s * (W + 5.2), 1.6), (6, s * W, H - 1), (6, s * (W - 0.8), H - 1)])
        k.quiet += 1                                                    # wing walls
        a, b = Vector((-8, s * (W + 5.6), 0)), Vector((4, s * (W - 0.2), 0))
        n = Vector((-(b - a).y, (b - a).x, 0)).normalized() * 0.4
        k.loft([[(p.x + e * n.x, p.y + e * n.y, z) for e, z in ((-1, -1.5), (1, -1.5), (1, t), (-1, t))] for p, t in ((a, 1.6), (a.lerp(b, 0.5), 5.5), (b, H - 0.6))][::1 if s < 0 else 1], C, smooth=False, ends=(True, True))
        k.quiet -= 1
    k.box(-0.35, 0.0, -w - 0.9, w + 5.9, h + 0.25, h + 0.75, STEEL, bottom=True)          # rail
    k.box(-0.9, 0.02, -w - 0.9, w + 5.9, -0.5, 0.02, CON3)
    # the leaf, 0.7 m thick, pushed to the side
    DR = S("smooth", 0.13, 0.155, 0.10).but(dirt=True)
    y0, y1 = w + 0.35, w + 5.75
    k.box(-0.78, -0.08, y0, y1, 0.06, h + 0.3, DR)
    if k.lod < 2:
        k.quiet += 1
        for y in (y0 + 0.25, (y0 + y1) / 2, y1 - 0.25):
            k.box(-0.92, -0.78, y - 0.12, y + 0.12, 0.1, h + 0.2, STEEL)
        for z in (0.35, 2.4, 4.4):
            k.box(-0.90, -0.78, y0, y1, z - 0.11, z + 0.11, STEEL)
        k.cyl((-1.0, (y0 + y1) / 2, 2.4), 0.55, 0.55, 0.1, OCH, 16, axis="x", bottom=True)
        for i in range(4):
            a = math.pi / 4 * i
            k.beam((-1.02, (y0 + y1) / 2 - 0.5 * math.cos(a), 2.4 - 0.5 * math.sin(a)), (-1.02, (y0 + y1) / 2 + 0.5 * math.cos(a), 2.4 + 0.5 * math.sin(a)), 0.06, 0.06, DARKM)
        for y in (y0, y1):
            k.box(-0.795, -0.06, y - 0.004, y + 0.004, 0.06, h + 0.3, OCH)
        k.quiet -= 1
    P = dict(right=NY, up=Z)
    k.print_("emblem", (-0.012, 0, 9.0), NY, Z, w=4.4)
    if k.lod < 2:
        k.quiet += 1
        for y in (-w - 0.25, w + 0.02):
            k.print_("hazard", (-0.013, y + (0.0 if y < 0 else 0.12), 2.3), Z, Y, w=4.4, h=0.28)
        k.quiet -= 1
        k.plate("halt", (-0.06, -5.4, 2.3), NY, Z, w=2.4)
        k.plate("swim", (-0.06, -5.4, 1.1), NY, Z, w=1.3)
        for y in (-3.6, 6.2):
            k.box(-0.25, 0.0, y - 0.25, y + 0.25, 5.8, 6.1, DARKM)
            k.box(-0.23, -0.02, y - 0.2, y + 0.2, 5.74, 5.8, Glow((1.0, 0.82, 0.55), 2.0), bottom=True)
        for s, y in ((1, -13.0), (1, 13.2)):                            # flower boxes made of sandbags
            bags(k, -9.5, y, 4.2, 0.75, 0)
        for y in (-8.6, 9.4):
            k.cyl((3.5, y, H), 0.4, 0.4, 1.0, STEEL, 10)
            k.cyl((3.5, y, H + 1.0), 0.7, 0.15, 0.4, STEEL, 10)


def bunker(k):
    k.inside = True
    k.closed = lambda p: p.x > 30.0              # daylight only in the entrance; the crew's rooms are a mesh of their own
    k.grid = 1.15
    TX = 28.0
    k.mood = lambda v: 0.85 * max(0.0, min(1.0, (29.0 - v.x) / 3.0))
    # entrance tunnel, vaulted
    w, h = 2.6, 4.6
    k.quiet += 1
    k.poly([(0.0, -w, 0.02), (TX, -w, 0.02), (TX, w, 0.02), (0.0, w, 0.02)], FLOOR)
    for s in (-1, 1):
        a = [(0.0, s * w, 0.0), (TX, s * w, 0.0), (TX, s * w, 2.9), (0.0, s * w, 2.9)]
        k.poly(a if s > 0 else a[::-1], RAW) if False else k.poly(a[::-1] if s < 0 else a, RAW)
    V = [(w * math.cos(math.pi * i / 16), 2.9 + 1.68 * math.sin(math.pi * i / 16)) for i in range(17)]
    for (y0, z0), (y1, z1) in zip(V[:-1], V[1:]):
        k.poly([(0.0, y0, z0), (TX, y0, z0), (TX, y1, z1), (0.0, y1, z1)], S("f_old", 0.40, 0.39, 0.36), smooth=True)
    E = [(y, z) for y, z in V] + [(-w, 0.0), (-2.0, 0.0), (-2.0, 3.0), (2.0, 3.0), (2.0, 0.0), (w, 0.0)]
    for q in ([(-w, 0), (-2, 0), (-2, 3.0), (-w, 3.0)], [(2, 0), (w, 0), (w, 3.0), (2, 3.0)]):
        k.poly([(TX, y, z) for y, z in q][::-1], RAW)
    k.poly([(TX, y, max(z, 3.0)) for y, z in V] + [(TX, -w, 3.0), (TX, w, 3.0)][:0], RAW) if False else None
    for (y0, z0), (y1, z1) in zip(V[:-1], V[1:]):
        k.poly([(TX, y0, 2.99), (TX, y0, z0), (TX, y1, z1), (TX, y1, 2.99)][::-1], RAW)
    for x in (6, 12, 18, 24):                                          # ribs
        for (y0, z0), (y1, z1) in zip([(w, 0.0)] + V[:-1] + [V[-1]], V + [(-w, 0.0)]):
            k.beam((x, y0 * 0.97, z0 * 0.985), (x, y1 * 0.97, z1 * 0.985), 0.4, 0.22, RAW2, up=X)
    for s in (-1, 1):
        k.box(0.2, TX - 0.2, *sorted((s * w, s * (w - 0.3))), 0.02, 0.2, YEL)
    k.quiet -= 1
    k.block(-0.5, TX, -w - 0.4, w + 0.4, -0.5, 0.02)
    k.block(0, TX, w, w + 0.4, 0, 4.6)
    k.block(0, TX, -w - 0.4, -w, 0, 4.6)
    k.block(0, TX, -w, w, 4.6, 5.0)
    for s in (-1, 1):
        k.block(TX, TX + 0.35, *sorted((s * 2.0, s * w)), 0, 4.6)
    k.quiet += 1                                                              # cables and a pipe along the walls
    for s, z, r_, c_ in ((1, 2.55, 0.05, S("smooth", 0.30, 0.31, 0.29)), (1, 2.40, 0.025, RUB), (1, 2.34, 0.025, RED_), (-1, 2.5, 0.07, S("smooth", 0.36, 0.05, 0.03))):
        k.pipe([(0.4, s * (w - r_ - 0.03), z), (TX - 0.1, s * (w - r_ - 0.03), z)], r_, c_, 8)
    k.quiet -= 1
    for x in (3, 9, 15, 21, 26.5):
        for s in (-1, 1):
            k.cage((x, s * (w - 0.02), 3.0), (0, -s, 0), 3.0)
    k.plate("control", (TX - 0.05, 0, 3.55), NY, Z, w=2.6)
    # corridor
    CX0, CX1, c, ch = TX, 84.0, 2.0, 3.0
    left = [(48.5, 51.5, 2.6), (62.6, 64.2, 2.3)]                         # control room, "boiler room"
    right = [(37.0, 38.6, 2.3), (50.0, 51.8, 2.3), (61.0, 62.4, 2.3), (70.0, 71.6, 2.3)]
    room(k, CX0, CX1, -c, c, 0, ch, floor=LINO, doors={"y+": left, "y-": right, "x-": [(-2.0, 2.0, 3.0)], "x+": [(-1.9, 1.9, 2.95)]}, t=0.4)
    corridor_pipes(k, CX0 + 0.3, CX1 - 0.3, 1.82, ch)
    for x in range(31, 84, 5):
        k.tube(x, -0.3, ch, "x", 1.5, 3.0)
    k.quiet += 1                                                          # line on the floor towards the silo
    k.poly([(CX0, -0.12 - 1.2, 0.006), (CX1, -0.12 - 1.2, 0.006), (CX1, -1.2, 0.006), (CX0, -1.2, 0.006)], YEL)
    k.quiet -= 1
    k.plate("control", (50.0, c - 0.03, 2.80), X[:1] + (0, 0), Z, w=1.6)
    for n, x in (("dorm", 37.8), ("mess", 50.9), ("office", 61.7), ("store", 70.8)):
        k.plate(n, (x, -c + 0.03, 2.62), NX, Z, w=1.4)
    k.plate("cellar", (63.4, c - 0.03, 2.62), X, Z, w=1.5)
    k.plate("silo", (CX1 - 0.03, 0, 2.6 + 0.2), NY, Z, h=0.24)
    k.plate("exit", (CX0 + 0.03, 0, 2.7) if False else (30.0, -c + 0.03, 2.2), NX, Z, w=1.2)
    k.plate("poster", (45.6, -c + 0.02, 1.65), NX, Z, h=1.05)
    k.plate("poster2", (56.0, -c + 0.02, 1.65), NX, Z, h=1.05)
    k.print_("emblem", (43.0, c - 0.012, 1.7), X, Z, w=1.6)
    k.quiet += 1
    k.cyl((58.0, 1.78, 0.75), 0.09, 0.09, 0.5, RED_, 10)                    # fire extinguisher, umbrella stand
    k.cyl((58.0, 1.78, 1.25), 0.03, 0.03, 0.1, RUB, 6)
    k.cyl((33.0, -1.75, 0.0), 0.16, 0.18, 0.55, IRON, 10)
    for i in range(3):
        k.beam((33.0 + 0.04 * i, -1.75, 0.1), (33.0 + 0.1 * i - 0.1, -1.72, 0.95), 0.05, 0.05, (RED_, RUB, BLU)[i])
    k.quiet -= 1
    lagezentrum(k, 40.0, 60.0, c + 0.4, 18.4)
    # head of the secret stairs
    x0, x1, y0, y1 = 61.8, 64.8, c + 0.4, 5.0
    room(k, x0, x1, y0, y1, 0, 2.7, wall=RAW, band=None, floor=FLOOR, ceil=RAW, doors={"y-": [(62.6, 64.2, 2.3)], "x+": [(2.6, 4.8, 2.55)]}, reveal=False, slab=x1)
    k.cage((63.2, 5.0, 2.2), NY, 1.6, (1.0, 0.68, 0.42))
    k.plate("cellar", (x0 + 0.03, 3.7, 1.7), Y, Z, w=1.6)
    k.inside = False


def crewrooms(k):
    """south of the corridor; separate from it, so that it is only drawn when near"""
    k.inside = k.closed = True
    k.grid = 1.15
    for x in (37.8, 50.9, 61.7, 70.8):                                                                    # light that falls in from the corridor
        k.lamp((x, -1.2, 2.3), 0.9, (1.0, 0.95, 0.84), 0.4)
    crew(k, -2.4)
    k.inside = False


def lagezentrum(k, x0, x1, y0, y1):
    """control room: wall map of both islands, three rows of consoles, dais with the commander's chair, table with a model"""
    H = 6.4
    room(k, x0, x1, y0, y1, 0, H, wall=S("plaster", 0.30, 0.33, 0.29), band=S("plaster", 0.09, 0.12, 0.10), floor=S("f_floor", 0.150, 0.175, 0.155), ceil=RAW2, doors={"y-": [(48.5, 51.5, 2.6)]}, reveal=False)
    k.quiet += 1
    k.box(x0 + 1.0, x1 - 1.0, y1 - 0.14, y1, 0.75, H - 0.05, IRON)
    k.print_("map", ((x0 + x1) / 2, y1 - 0.15, 3.55), X, Z, w=9.2, light=0.42)
    k.lamp((50, y1 - 2.0, 3.5), 2.0, (0.45, 0.8, 0.75), 1.2)
    for s, n in ((-1, "s_radar2"), (1, "s_text")):
        for j, q in enumerate((2.15, 4.55)):
            k.print_(n if j else ("s_scope", "s_radar1")[s > 0], (50 + s * 6.7, y1 - 0.15, q), X, Z, w=2.9, light=0.5)
    for x in (43, 47, 53, 57):                                             # beams, lamps
        k.box(x - 0.15, x + 0.15, y0, y1, H - 0.5, H, RAW2, bottom=True)
    k.quiet -= 1
    for x in (45, 50, 55):
        for y in (5.5, 10.0):
            k.quiet += 1
            k.pipe([(x, y, H), (x, y, 4.15)], 0.022, IRON, 6)
            k.cyl((x, y, H - 0.06), 0.09, 0.09, 0.06, IRON, 10, bottom=True)
            k.lathe((x, y, 3.9), [(0.42, 0.0), (0.36, 0.10), (0.10, 0.25), (0, 0.27)], GRN, 14)
            k.cyl((x, y, 3.90), 0.30, 0.30, 0.03, Glow((1.0, 0.86, 0.6), 2.4), 14, bottom=True)
            k.quiet -= 1
            k.lamp((x, y, 3.8), 7.5, (1.0, 0.84, 0.6), 0.25, 0.8)
    sc = [("s_radar1", "s_text", "s_scope"), ("s_cards", "s_radar2", "s_text"), ("s_scope", "s_radar1", "s_cards")]
    for r, y in enumerate((14.2, 11.2)):
        for i, x in enumerate((43.8, 56.2) if r == 0 else (44.6, 55.4)):
            console(k, x, y, 0, -90, 3.4, sc[(r + i) % 3], r * 2 + i)
            chair(k, x - 0.7, y - 1.0, 0, 90 + 12 * r)
            chair(k, x + 0.8, y - 1.15, 0, 70)
            k.quiet += 1
            k.cyl((x + 1.3, y - 0.30, 0.86), 0.045, 0.04, 0.10, WHT, 8)      # mug
            k.quiet -= 1
    # dais with the commander: a garden gnome
    k.box(48.0, 52.0, 4.6, 7.4, 0.0, 0.22, S("wood", 0.7, 0.6, 0.5))
    k.box(47.6, 48.0, 4.6, 7.4, 0.0, 0.11, S("wood", 0.7, 0.6, 0.5))
    k.box(52.0, 52.4, 4.6, 7.4, 0.0, 0.11, S("wood", 0.7, 0.6, 0.5))
    k.push(50, 5.9, 0.22, 90)
    k.quiet += 1
    L = S("cloth", 0.20, 0.045, 0.03)
    throne(k, S("f_cotton", 0.30, 0.040, 0.028))
    k.quiet -= 1
    gnome(k, 0.02, 0, 0.60, 0, 1.05)
    k.pop()
    k.lamp((50, 7.6, 2.6), 0.8, (1.0, 0.9, 0.75), 0.2)
    # table with the plan of a football match
    k.box(41.2, 43.4, 5.0, 8.0, 0.0, 0.86, GRN)
    k.quiet += 1
    k.box(41.1, 43.5, 4.9, 8.1, 0.86, 0.92, WOODI)
    k.box(41.25, 43.35, 5.05, 7.95, 0.92, 0.93, S("cloth", 0.06, 0.20, 0.07))
    for i in range(11):
        a, b = 41.5 + 0.55 * (i % 3), 5.3 + 0.62 * (i // 3)
        k.cyl((a, b, 0.93), 0.05, 0.035, 0.09, YEL if i % 2 else RED_, 8)
    k.quiet -= 1
    k.plate("days", (x1 - 0.03, 6.0, 2.4), Y[:0] + (0, -1, 0), Z, w=2.2)
    k.plate("hq", (x0 + 0.03, 10.0, 3.2), Y, Z, w=2.4) if False else None
    k.print_("emblem", (x0 + 0.012, 10.5, 3.6), Y, Z, w=2.8)
    tapes(k, 58.6, 59.7, 8.6, 12.0)


@quiet
def services(k, x0, x1, y0, y1, H, sw, lamps, pipe=True):
    """what runs along the walls of a lived-in room: conduit from the switch at x = sw to the lamps with boxes and clips, sockets, two heating pipes with clamps and a radiator"""
    C_, B_ = S("f_wall", 0.40, 0.39, 0.34), S("f_vinyl", 0.09, 0.085, 0.075)
    yw, zc = y1 - 0.02, H - 0.02
    k.pipe([(sw, yw, 1.32), (sw, yw, H - 0.16)], 0.011, C_, 6)
    k.box(sw - 0.06, sw + 0.06, y1 - 0.05, y1, H - 0.28, H - 0.16, C_, bottom=True)
    ym = -6.4 if len(lamps) == 1 else (y0 + y1) / 2
    for x in lamps:
        a, b = sorted((sw, x))
        k.pipe([(sw, yw - 0.02, H - 0.2), (x, yw - 0.02, H - 0.2)], 0.010, C_, 6)
        k.pipe([(x, yw - 0.02, H - 0.2), (x, yw - 0.02, zc), (x, ym, zc)], 0.010, C_, 6)
        for i in range(int((b - a) / 0.9)):
            k.box(a + 0.5 + i * 0.9, a + 0.53 + i * 0.9, y1 - 0.055, y1, H - 0.215, H - 0.185, METAL, bottom=True)
        for i in range(3):
            k.box(x - 0.03, x + 0.03, y1 - 0.8 * (i + 1), y1 - 0.8 * (i + 1) + 0.025, H - 0.035, H, METAL, bottom=True)
    for x in (x0 + 1.9, x1 - 2.6):                                                # sockets with their conduit
        k.box(x - 0.045, x + 0.045, y0, y0 + 0.045, 0.34, 0.43, B_, bottom=True)
        k.pipe([(x, y0 + 0.018, 0.43), (x, y0 + 0.018, H - 0.40 if pipe else H)], 0.009, C_, 5)
    if pipe:
        for z_, r_, c_ in ((H - 0.16, 0.034, S("f_steel", 0.42, 0.40, 0.33)), (H - 0.28, 0.026, S("f_steel", 0.36, 0.09, 0.05))):
            k.pipe([(x0 + 0.02, y0 + 0.09, z_), (x1 - 0.02, y0 + 0.09, z_)], r_, c_, 8)
            for i in range(int(x1 - x0) // 2 + 1):
                k.box(x0 + 0.7 + 2 * i, x0 + 0.74 + 2 * i, y0, y0 + 0.135, z_ - r_ - 0.012, z_ + r_ + 0.012, IRON, bottom=True)
        xr = x0 + 0.09                                                            # radiator under the poster
        for i in range(11):
            k.box(x0 + 0.05, x0 + 0.17, y0 + 1.9 + i * 0.085, y0 + 1.96 + i * 0.085, 0.16, 0.78, S("f_steel", 0.50, 0.48, 0.40), bottom=True)
        k.pipe([(xr + 0.02, y0 + 1.95, 0.2), (xr + 0.02, y0 + 1.6, 0.2), (xr + 0.02, y0 + 1.6, H - 0.3)], 0.018, S("f_steel", 0.42, 0.40, 0.33), 6)


def crew(k, y1):
    """dormitory, mess, commander's office, store: on the west... right-hand side of the corridor"""
    y0 = y1 - 8.0
    H = 2.9
    k.grid = 0.5
    D = dict(reveal=False)
    k.mood = lambda v: 1.0 if v.y < y1 + 0.02 else 0.0
    # dormitory
    room(k, 31.0, 44.0, y0, y1, 0, H, floor=S("f_plank", 0.62, 0.50, 0.36), wall=S("f_old", 0.66, 0.67, 0.58), band=S("f_old", 0.10, 0.20, 0.24), doors={"y+": [(37.0, 38.6, 2.3)]}, **D)
    for i, x in enumerate((32.4, 34.8, 37.2, 39.6, 42.0)):
        bed(k, x, y0 + 1.05, 0, 90, ((0.13, 0.17, 0.10), (0.10, 0.16, 0.24), (0.34, 0.10, 0.06))[i % 3], i == 2)
    for i, x in enumerate((32.4, 34.6, 41.0, 43.0)):
        bed(k, x, y1 - 1.05, 0, -90, ((0.34, 0.10, 0.06), (0.13, 0.17, 0.10))[i % 2], i == 1)
    for x in (34.5, 40.5):
        k.tube(x, (y0 + y1) / 2, H, "x", 1.5, 3.4, (1.0, 0.88, 0.68))
    k.plate("poster2", (31.03, -7.5, 2.12), Y, Z, h=1.0)
    k.quiet += 1
    for a_, b_, sk in ((37.0, 38.6, WOODI), (50.0, 51.8, WOODI), (61.0, 62.4, WOODI), (70.0, 71.6, IRON)):               # door frames on the side of the rooms, switch and socket beside them
        for u in (a_ - 0.055, b_ + 0.055):
            k.box(u - 0.055, u + 0.055, y1 - 0.045, y1, 0.0, 2.36, sk)
        k.box(a_ - 0.13, b_ + 0.13, y1 - 0.055, y1, 2.30, 2.44, sk, bottom=True)
        k.box(b_ + 0.24, b_ + 0.32, y1 - 0.022, y1, 0.28, 0.36, WHT, bottom=True)
        k.lathe((b_ + 0.28, y1 - 0.024, 0.302), [(0.0, 0.0), (0.024, 0.0), (0.024, 0.004), (0.0, 0.004)], IRON, 10)
    for i, x in enumerate((33.6, 36.0, 38.4, 40.8)):                             # little shelves between the beds: alarm clock, book, mug, photograph
        q = 1.28
        k.box(x - 0.17, x + 0.17, y0, y0 + 0.17, q, q + 0.022, WOODI, bottom=True)
        for s in (-0.12, 0.12):
            k.box(x + s - 0.01, x + s + 0.01, y0, y0 + 0.13, q - 0.10, q, IRON, bottom=True)
        if i % 2 == 0:                                                          # alarm clock with two bells
            cl = (RED_, YEL)[i // 2]
            k.cyl((x - 0.09, y0 + 0.06, q + 0.075), 0.048, 0.048, 0.045, cl, 16, axis="y", bottom=True)
            k.cyl((x - 0.09, y0 + 0.105, q + 0.075), 0.041, 0.041, 0.003, WHT, 16, axis="y")
            k.box(x - 0.092, x - 0.088, y0 + 0.108, y0 + 0.111, q + 0.075, q + 0.105, RUB)
            k.box(x - 0.09, x - 0.068, y0 + 0.108, y0 + 0.111, q + 0.073, q + 0.077, RUB)
            for s in (-1, 1):
                k.ball((x - 0.09 + s * 0.026, y0 + 0.082, q + 0.128), 0.018, METAL, n=8)
                k.beam((x - 0.09 + s * 0.026, y0 + 0.08, q + 0.03), (x - 0.09 + s * 0.038, y0 + 0.08, q + 0.022), 0.010, 0.010, METAL)
        else:
            k.lathe((x - 0.09, y0 + 0.08, q + 0.022), [(0.032, 0), (0.036, 0.075), (0.031, 0.075), (0.028, 0.01), (0, 0.01)], (BLU, GRN)[i // 2], 12)
        for j, (t_, h_, c_) in enumerate(((0.024, 0.15, (0.30, 0.05, 0.04)), (0.030, 0.17, (0.08, 0.14, 0.24)), (0.020, 0.14, (0.34, 0.28, 0.14)))[: 2 + i % 2]):
            k.box(x + 0.02 + j * 0.034, x + 0.02 + j * 0.034 + t_, y0 + 0.02, y0 + 0.13, q + 0.022, q + 0.022 + h_, S("f_cotton", *c_))
        for j in range(2 + i % 2):                                               # photographs pinned to the wall, a little askew
            c, t = Vector((x - 0.13 + 0.15 * j, y0 + 0.004, q + 0.36 + 0.07 * ((i + j) % 2))), 0.09 * math.sin(i * 5 + j * 3)
            r_, u_ = Vector((math.cos(t), 0, math.sin(t))), Vector((-math.sin(t), 0, math.cos(t)))
            for w_, h_, d_, c_ in ((0.055, 0.042, 0.0, (0.66, 0.64, 0.56)), (0.047, 0.034, 0.002, ((0.20, 0.34, 0.44), (0.42, 0.30, 0.18), (0.14, 0.24, 0.10))[(i + j) % 3])):
                k.poly([c + Vector((0, d_, 0)) + r_ * a_ * w_ + u_ * b_ * h_ for a_, b_ in ((1, -1), (-1, -1), (-1, 1), (1, 1))], S("smooth", *c_))
            k.poly([c + Vector((0, 0.003, 0)) + r_ * a_ * 0.047 + u_ * b_ for a_, b_ in ((1, -0.034), (-1, -0.034), (-1, -0.008), (1, -0.002))], S("smooth", 0.34, 0.27, 0.15))
    # guitar against the wall, one string is missing
    k.push(43.72, -8.9, 0.0, 180)
    body = lambda x_, f: [(x_ + 0.10 * (z_ - 0.02), y_ * f, z_) for y_, z_ in [(0.185 * math.sin(t) * (1.0 - 0.22 * math.exp(-((math.cos(t) - 0.25) / 0.28) ** 2)) * (0.86 if math.cos(t) > 0.2 else 1.0), 0.27 - 0.235 * -math.cos(t)) for t in (2 * math.pi * i / 22 for i in range(22))]]      # noqa: E731
    W1, W2 = S("wood", 0.95, 0.52, 0.20), S("wood", 0.36, 0.18, 0.09)
    k.loft([body(-0.10, 1.0), body(-0.01, 1.0)], W2, ends=(True, False))
    k.loft([body(-0.01, 1.0), body(-0.004, 0.97)], W1, ends=(False, True))
    k.beam((0.040, 0, 0.44), (0.095, 0, 0.98), 0.052, 0.030, W2, up=X)
    k.beam((0.095, 0, 0.98), (0.088, 0, 1.12), 0.072, 0.022, W2, up=X)
    k.cyl((0.0275, 0, 0.32), 0.045, 0.045, 0.003, RUB, 14, axis="x")
    k.beam((0.018, 0, 0.17), (0.020, 0, 0.19), 0.12, 0.018, W2, up=X)
    for i in range(5):
        k.beam((0.034, -0.018 + 0.009 * i, 0.18), (0.118, -0.018 + 0.009 * i, 0.98), 0.0025, 0.0025, METAL, up=X)
    k.pop()
    k.quiet -= 1
    k.quiet += 1                                                            # washing across the room
    k.pipe([(31.0, -5.6, 2.45), (37.5, -5.9, 2.25), (44.0, -5.6, 2.45)], 0.008, WHT, 4)
    for x in (31.02, 43.98):                                                     # hooks in the walls
        k.ball((x, -5.6, 2.45), 0.03, IRON, n=6)
    for i in range(9):
        x, q = 32.2 + i * 1.25, 2.27 + 0.03 * abs(i - 4)
        t = (x - 31.2) / 6.3 if x < 37.5 else (43.8 - x) / 6.3                       # the line where the piece hangs
        yy, q = -5.6 - 0.3 * t, 2.45 - 0.2 * t
        el = lambda cx, cz, w, d, a=0.0: [(cx + w * math.cos(2 * math.pi * j / 10), yy + d * math.sin(2 * math.pi * j / 10) * (1 + 0.5 * math.sin(3 * j + a)), cz + 0.012 * math.sin(2 * j + a)) for j in range(10)][::-1]      # noqa: E731
        if i in (3, 4):                                                       # long johns, striped, hung up by the waistband
            c = (S("cloth", 0.60, 0.13, 0.10), S("cloth", 0.10, 0.17, 0.30))[i - 3]
            el = lambda cx, cz, w, d, a=0.0: [(cx + w * math.cos(2 * math.pi * j / 18), yy + d * math.sin(2 * math.pi * j / 18) * (1 + 0.30 * math.sin(4 * 2 * math.pi * j / 18 + 1.0)), cz + 0.002 * math.sin(3 * j + a)) for j in range(18)][::-1]      # noqa: E731
            wh = S("cloth", 0.62, 0.59, 0.50)
            sw = lambda h: (0.19 + 0.05 * min(1.0, h / 0.28), 0.014 + 0.05 * min(1.0, h / 0.20))      # noqa: E731
            H_ = [0.0, 0.05] + [0.05 + 0.05 * n for n in range(1, 6)]
            for n, (h0, h1) in enumerate(zip(H_[:-1], H_[1:])):
                k.loft([el(x, q + 0.005 - h, *sw(h), 0.6 * h * 10 + i) for h in (h0, h1)], IRON if n == 0 else c if n % 2 else wh, ends=(n == 0, n == 5))
            for s in (-1, 1):
                leg = lambda h: (x + s * (0.125 + 0.06 * (h - 0.28)), q + 0.005 - h, 0.122 - 0.066 * (h - 0.28) / 0.70, 0.064 - 0.034 * (h - 0.28) / 0.70, 9 * h + s)      # noqa: E731
                for n in range(14):
                    h0 = 0.30 + 0.05 * n
                    k.loft([el(*leg(h)) for h in (h0, h0 + 0.05)], IRON if n == 13 else c if n % 2 else wh, ends=(n == 0, n == 13))
        else:                                                                 # sock
            c = S("cloth", *((0.5, 0.5, 0.46), (0.2, 0.25, 0.14), (0.5, 0.12, 0.08))[i % 3])
            k.loft([el(x + ox, q + 0.005 - h, w, d, n + i) for n, (ox, h, w, d) in enumerate(((0, 0.0, 0.050, 0.010), (0, 0.05, 0.055, 0.020), (0.004, 0.16, 0.046, 0.022), (0.008, 0.25, 0.048, 0.024), (0.035, 0.31, 0.078, 0.026), (0.062, 0.36, 0.082, 0.022), (0.066, 0.385, 0.055, 0.010)))], c, ends=(True, True))
        for s in ((-0.13, 0.13) if i in (3, 4) else (0.0,)):                         # pegs
            k.box(x + s - 0.008, x + s + 0.008, yy - 0.012, yy + 0.012, q - 0.05, q + 0.03, S("wood", 0.9, 0.7, 0.45), bottom=True)
    k.quiet -= 1
    services(k, 31.0, 44.0, y0, y1, H, 36.75, (34.5, 40.5))
    services(k, 45.0, 57.0, y0, y1, H, 49.75, (48.0, 53.6), pipe=False)
    services(k, 58.0, 66.0, y0, y1, H, 60.75, (62.0,), pipe=False)
    k.plate("exit", (37.8, y1 - 0.03, 2.56), X, Z, w=0.85)
    k.plate("exit", (50.9, y1 - 0.03, 2.56), X, Z, w=0.85)
    k.plate("wash", (45.03, -3.3, 1.75), Y, Z, w=0.75)
    k.plate("smoke", (40.6, y1 - 0.03, 1.75), X, Z, w=1.0)
    k.plate("menu", (35.6, y1 - 0.03, 1.60), X, Z, h=0.62)
    # mess with kitchen, and a game of chess
    room(k, 45.0, 57.0, y0, y1, 0, H, floor=TILE, wall=S("f_wall", 0.74, 0.67, 0.50), band=S("f_tile", 0.80, 0.80, 0.76), bh=1.5, doors={"y+": [(50.0, 51.8, 2.3)]}, **D)
    for x in (48.0, 53.6):
        k.tube(x, -5.0, H, "y", 1.5, 3.6, (1.0, 0.90, 0.70))
    k.box(45.05, 45.75, y0 + 0.1, y1 - 3.2, 0, 0.92, S("smooth", 0.34, 0.35, 0.33))          # range
    k.quiet += 1
    k.box(45.05, 45.8, y0 + 0.1, y1 - 3.2, 0.92, 0.96, METAL)
    k.lathe((45.42, -6.4, 0.96), [(0.29, 0), (0.30, 0.02), (0.30, 0.34), (0.315, 0.35), (0.315, 0.37), (0.285, 0.36), (0.28, 0.27)], METAL, 24)         # the big pot of beans
    k.lathe((45.42, -6.4, 1.23), [(0.285, 0), (0.16, 0.02), (0, 0.03)], S("f_wall", 0.30, 0.10, 0.03), 24)
    for i, y in enumerate((-9.6, -8.6, -7.6, -6.4)):                                 # doors of the range, handles, knobs
        k.box(45.75, 45.765, y - 0.42, y + 0.42, 0.14, 0.72, METAL, bottom=True)
        k.pipe([(45.765, y - 0.25, 0.64), (45.80, y - 0.25, 0.64), (45.80, y + 0.25, 0.64), (45.765, y + 0.25, 0.64)], 0.010, IRON, 6)
        for q in (-0.2, 0.0, 0.2):
            k.cyl((45.75, y + q, 0.82), 0.026, 0.022, 0.035, RUB, 10, axis="x", bottom=True)
    k.box(45.05, 45.9, y0 + 0.1, y1 - 3.2, 2.1, 2.5, METAL, bottom=True)
    k.quiet -= 1
    k.plate("menu", (46.6, y1 - 0.03, 1.55), X, Z, h=1.05)
    k.quiet += 1
    k.box(45.05, 45.55, -8.6, -7.4, 2.5, H, METAL)                                   # duct of the hood, ladles and lids on a rail, clock
    k.pipe([(45.90, y0 + 0.3, 2.02), (45.90, y1 - 3.4, 2.02)], 0.011, METAL, 6)
    for i in range(3):
        k.beam((45.90, y0 + 0.4 + i * 1.95, 2.02), (45.88, y0 + 0.4 + i * 1.95, 2.12), 0.02, 0.02, METAL, up=X)
    for i, y in enumerate((-9.9, -9.6, -9.2, -8.75, -8.3, -7.9, -7.45, -7.1)):
        if i % 4 == 2:                                                             # lid
            k.cyl((45.895, y, 1.83), 0.15, 0.15, 0.012, METAL, 18, axis="x", bottom=True)
            k.ball((45.925, y, 1.83), 0.022, RUB, n=8)
        else:                                                                      # ladle, skimmer, fork
            L = 0.30 + 0.05 * (i % 3)
            k.pipe([(45.90, y, 2.035), (45.915, y, 2.02), (45.905, y, 2.02 - L)], 0.007, METAL, 5)
            k.lathe((45.93, y, 1.985 - L), [(0.0, 0.0), (0.035, 0.012), (0.048, 0.042), (0.044, 0.042), (0.0, 0.010)], METAL, 12)
    k.cyl((56.955, -7.6, 2.30), 0.19, 0.19, 0.045, WOODI, 24, axis="x", bottom=True)
    k.cyl((56.950, -7.6, 2.30), 0.165, 0.165, 0.005, WHT, 24, axis="x", bottom=True)
    for t, l_, w_ in ((0.9, 0.09, 0.012), (3.3, 0.135, 0.008)):
        k.beam((56.946, -7.6, 2.30), (56.946, -7.6 + l_ * math.sin(t), 2.30 + l_ * math.cos(t)), w_, 0.003, RUB, up=X)
    for i in range(12):
        t = math.pi / 6 * i
        k.beam((56.947, -7.6 + 0.13 * math.sin(t), 2.30 + 0.13 * math.cos(t)), (56.947, -7.6 + 0.153 * math.sin(t), 2.30 + 0.153 * math.cos(t)), 0.009, 0.002, RUB, up=X)
    k.pipe([(56.9, y0 + 1.5, 0.0), (56.9, y0 + 1.5, H)], 0.045, S("f_wall", 0.58, 0.56, 0.48), 10)      # waste pipe in the corner of the room
    for z_ in (0.5, 1.7):
        k.cyl((56.9, y0 + 1.5, z_), 0.062, 0.062, 0.07, S("f_wall", 0.58, 0.56, 0.48), 12, bottom=True)
    k.quiet -= 1
    k.plate("mess", (45.03, -4.2, 2.25), Y, Z, w=1.0)
    switchgear(k, 57.0, -6.0, 0.95, 180, H - 0.95)
    for x, y in ((48.8, -7.6), (52.2, -7.6), (55.4, -7.6), (54.6, -4.4)):
        chess = (x, y) == (54.6, -4.4)
        k.box(x - 0.45, x + 0.45, y - 0.9 + 0.35 * chess, y + 0.9 - 0.35 * chess, 0.72, 0.76, WOODI, bottom=True)
        k.quiet += 1
        hy = 0.46 if chess else 0.78
        for a in (-0.38, 0.38):                                                # legs of steel tube, stretcher, frame below the top
            for b in (-hy, hy):
                k.beam((x + a, y + b, 0), (x + a * 0.92, y + b, 0.70), 0.045, 0.045, IRON, up=X)
            k.box(x + a * 0.92 - 0.02, x + a * 0.92 + 0.02, y - hy, y + hy, 0.66, 0.72, IRON, bottom=True)
        k.beam((x, y - hy, 0.2), (x, y + hy, 0.2), 0.035, 0.035, IRON)
        for b in (-hy, hy):
            k.beam((x - 0.37, y + b, 0.2), (x + 0.37, y + b, 0.2), 0.035, 0.035, IRON)
        if not chess:
            C1, C2 = S("f_cotton", 0.60, 0.56, 0.46), (S("f_cotton", 0.46, 0.09, 0.06), S("f_cotton", 0.10, 0.20, 0.34), S("f_cotton", 0.12, 0.26, 0.14))[int(x) % 3]
            g_, k.grid = k.grid, 0
            n_, m_ = 8, 14
            P_ = lambda i, j: (x - 0.462 + 0.924 * i / n_, y - 0.80 + 1.60 * j / m_, 0.7635 + 0.0025 * math.sin(i * 1.9 + j * 0.8 + x))      # noqa: E731,B023
            for i in range(n_):
                for j in range(m_):
                    k.poly([P_(i, j), P_(i + 1, j), P_(i + 1, j + 1), P_(i, j + 1)], C2 if (i + j) % 2 else C1, smooth=True)
            for s, i in ((-1, 0), (1, n_)):                                               # hangs down in waves over the long sides
                w = lambda j, h_: (x + s * (0.462 + 0.022 * h_ * (1 + math.sin(j * 1.9 + x))), y - 0.80 + 1.60 * j / m_, 0.7635 - h_ * (0.20 + 0.018 * math.sin(j * 1.3)))      # noqa: E731,B023
                for j in range(m_):
                    for a_, b_ in ((0.0, 0.5), (0.5, 1.0)):
                        q = [w(j, b_), w(j + 1, b_), w(j + 1, a_), w(j, a_)]
                        k.poly(q if s > 0 else q[::-1], C2 if (i + j + (a_ > 0)) % 2 else C1, smooth=True)
            k.grid = g_
            for q, c_ in ((-0.05, WHT), (0.02, IRON)):
                k.lathe((x + 0.02, y + q, 0.766), [(0.020, 0), (0.017, 0.055), (0.012, 0.066), (0.0, 0.070)], c_, 10)
            vase(k, x - 0.03, y + 0.62, 0.766, x)
        k.quiet -= 1
        k.block(x - 0.45, x + 0.45, y - 0.8, y + 0.8, 0, 0.76)
        if not chess:
            for s in (-1, 1):
                k.box(x + s * 0.72 - 0.15, x + s * 0.72 + 0.15, y - 0.9, y + 0.9, 0.42, 0.46, WOODI, bottom=True)
                k.quiet += 1
                for b in (-0.72, 0.72):
                    for a in (-0.11, 0.11):
                        k.beam((x + s * 0.72 + a * 1.2, y + b, 0), (x + s * 0.72 + a * 0.6, y + b, 0.42), 0.035, 0.035, IRON, up=X)
                    k.beam((x + s * 0.72 - 0.11, y + b, 0.12), (x + s * 0.72 + 0.11, y + b, 0.12), 0.03, 0.03, IRON)
                k.cyl((x + s * 0.30, y - s * 0.12, 0.76), 0.035, 0.04, 0.09, (BLU, RED_, GRN)[int(x) % 3], 10)
                k.beam((x + s * 0.05, y + s * 0.4 - 0.1, 0.766), (x + s * 0.05, y + s * 0.4 + 0.08, 0.766), 0.022, 0.008, METAL)
                k.cyl((x + s * 0.22, y + s * 0.4, 0.76), 0.13, 0.13, 0.012, WHT, 12)
                k.cyl((x + s * 0.22, y + s * 0.4, 0.772), 0.09, 0.05, 0.02, S("smooth", 0.30, 0.10, 0.03), 10)
                k.quiet -= 1
            continue
        k.quiet += 1
        k.box(x - 0.24, x + 0.24, y - 0.24, y + 0.24, 0.76, 0.785, S("smooth", 0.10, 0.05, 0.025))
        k.print_("chess", (x, y, 0.787), Y, NX, w=0.44)
        sq = 0.055
        W_, B_ = S("smooth", 0.62, 0.52, 0.34), S("smooth", 0.05, 0.03, 0.02)
        for st, L in ((W_, ((0, 1, "R"), (1, 1, "P"), (4, 3, "P"), (5, 2, "P"), (6, 1, "P"), (3, 4, "N"), (6, 0, "K"), (2, 2, "B"), (5, 0, "Q"))), (B_, ((1, 6, "P"), (3, 5, "N"), (5, 6, "P"), (6, 6, "P"), (4, 7, "R"), (6, 7, "K"), (0, 4, "B"), (2, 7, "Q")))):
            for i, j, kind in L:
                chessman(k, (x + (i - 3.5) * sq, y + (j - 3.5) * sq, 0.788), kind, st, math.radians(90 if st is W_ else -90) + 0.35 * math.sin(i * 3 + j))
        k.quiet -= 1
        chair(k, x, y - 0.85, 0, 90)
        chair(k, x + 0.1, y + 0.9, 0, -70)
        k.lamp((x, y, 2.3), 0.7)
    # office: notice board with the excuses, hammock above the desk
    room(k, 58.0, 66.0, y0, y1, 0, H, floor=S("f_plank", 0.52, 0.38, 0.25), wall=S("f_old", 0.36, 0.43, 0.34), band=S("f_plank", 0.42, 0.29, 0.19), doors={"y+": [(61.0, 62.4, 2.3)]}, **D)
    k.tube(62.0, -6.4, H, "x", 1.5, 4.0, (1.0, 0.86, 0.62))
    chair(k, 61.8, -9.6, 0, 90, S("cloth", 0.20, 0.045, 0.03))
    k.quiet += 1
    k.box(60.9, 61.3, -8.7, -8.3, 0.76, 0.78, WHT)
    k.push(62.12, -8.50, 0.76, 0)                                              # telephone with dial, handset on its cradle and a curled cord
    k.loft([[(-0.11, -0.10, 0.0), (0.11, -0.10, 0.0), (0.11, 0.10, 0.0), (-0.11, 0.10, 0.0)], [(-0.11, -0.10, 0.025), (0.11, -0.10, 0.025), (0.11, 0.10, 0.035), (-0.11, 0.10, 0.035)],
            [(-0.075, -0.02, 0.095), (0.075, -0.02, 0.095), (0.075, 0.075, 0.105), (-0.075, 0.075, 0.105)]], RED_, smooth=False, ends=(False, True))
    k.lathe((0, -0.055, 0.052), [(0.050, 0.0), (0.050, 0.012), (0.030, 0.016), (0.0, 0.016)], WHT, 16)
    for s in (-1, 1):
        k.box(s * 0.06 - 0.012, s * 0.06 + 0.012, 0.005, 0.055, 0.095, 0.120, IRON)
        k.lathe((s * 0.105, 0.03, 0.098), [(0.0, 0.0), (0.030, 0.0), (0.034, 0.012), (0.026, 0.040), (0.0, 0.046)], RED_, 12)
    k.pipe([(-0.105, 0.03, 0.132), (-0.05, 0.03, 0.146), (0.05, 0.03, 0.146), (0.105, 0.03, 0.132)], 0.015, RED_, 8)
    k.pipe([(-0.12 - 0.010 * math.cos(i * 1.57) - 0.0012 * i, 0.03 + 0.002 * i, 0.10 + 0.010 * math.sin(i * 1.57) - 0.0024 * min(i, 38)) for i in range(48)], 0.0035, RED_, 4)
    k.pop()
    k.lathe((61.7, -8.4, 0.76), [(0.07, 0), (0.07, 0.02), (0.012, 0.03), (0.012, 0.1), (0.05, 0.13), (0.055, 0.2), (0.050, 0.2), (0.044, 0.14), (0.0, 0.12)], YEL, 14)      # cup, last place
    k.quiet -= 1
    k.plate("notice", (58.03, -6.4, 1.65), Y, Z, w=1.9, back=WOODI)
    k.lamp((59.4, -6.4, 2.4), 0.9)
    k.plate("poster", (62.0, y0 + 0.03, 1.9), NX if False else X[:0] + (-1, 0, 0), Z, h=1.1)
    shelf(k, 65.7, -7.5, 0, 180, 4.0, 2.2, "box")
    # store: a pyramid of tins
    room(k, 67.0, 77.0, y0, y1, 0, H, floor=FLOOR, wall=RAW, band=None, ceil=RAW, doors={"y+": [(70.0, 71.6, 2.3)]}, **D)
    k.tube(72.0, -6.4, H, "x", 1.5, 4.0)
    for y, yaw in ((-8.0, 0), (-5.0, 0)):
        shelf(k, 67.35, y, 0, yaw, 2.8)
    shelf(k, 76.65, -6.4, 0, 180, 6.0)
    k.quiet += 1
    n = 8
    for l in range(n):
        for i in range(n - l):
            for j in range(max(1, 4 - l // 2)):
                front, c = j == max(1, 4 - l // 2) - 1, (70.2 + i * 0.36 + l * 0.18, y0 + 0.75 + j * 0.36 + (l // 2) * 0.18, l * 0.25)
                k.cyl(c, 0.17, 0.17, 0.245, METAL if front else RED_, 18 if front else 12)
                if not front:
                    k.lathe((c[0], c[1], c[2] + 0.222), [(0.175, 0), (0.175, 0.024), (0.158, 0.025), (0.156, 0.018), (0, 0.018)], METAL, 12)
                if front:
                    for z in (0.004, 0.226):
                        k.lathe((c[0], c[1], c[2] + z), [(0.170, 0), (0.177, 0.005), (0.177, 0.011), (0.170, 0.016)], METAL, 18)
                    k.lathe((c[0], c[1], c[2] + 0.028), [(0.172, 0), (0.172, 0.19)], RED_ if (i + l) % 5 else YEL, 18)
                    wrap(k, "beans", 0.1735, math.pi / 2 + 0.25 * math.sin(i * 5 + l * 3), c[2] + 0.123, 0.30, 6, c[:2])
    k.quiet -= 1
    k.block(70.0, 73.5, y0 + 0.5, y0 + 2.1, 0, 1.1)
    k.plate("beans", (71.8, y0 + 0.03, 2.50), (-1, 0, 0), Z, w=1.3)
    k.quiet += 1                                                                  # cables and pipes under the ceilings, down to switches and boxes
    for x0_, x1_, xs in ((31.0, 44.0, (36.75, 43.8)), (45.0, 57.0, (49.75, 56.8)), (58.0, 66.0, (60.75,)), (67.0, 77.0, (69.7,))):
        for j, (dy, r) in enumerate(((0.10, 0.030), (0.17, 0.012), (0.21, 0.012))):
            k.pipe([(x0_, y1 - dy, H - 0.10), (x1_, y1 - dy, H - 0.10)], r, (S("f_steel", 0.40, 0.10, 0.06), IRON, IRON)[j], 8)
        k.pipe([(xs[0], y1 - 0.17, H - 0.10), (xs[0], y1 - 0.02, H - 0.16), (xs[0], y1 - 0.02, 1.34)], 0.010, IRON, 6)
        for i in range(int((x1_ - x0_) / 1.6)):
            k.box(x0_ + 0.7 + i * 1.6, x0_ + 0.74 + i * 1.6, y1 - 0.24, y1, H - 0.135, H - 0.06, IRON, bottom=True)
    # along the walls: skirting heaters, sockets, hooks with coats, plates, a rug
    for x_, w_ in ((59.6, 1.2), (47.2, 1.6), (40.0, 1.4)):                                          # ribbed radiators at the corridor wall
        for i in range(int(w_ / 0.07)):
            k.box(x_ + i * 0.07 - w_ / 2, x_ + i * 0.07 + 0.045 - w_ / 2, y1 - 0.16, y1 - 0.05, 0.14, 0.72, S("f_bare", 0.58, 0.56, 0.48), bottom=True)
        k.pipe([(x_ - w_ / 2 - 0.12, y1 - 0.10, 0.0), (x_ - w_ / 2 - 0.12, y1 - 0.10, 0.20), (x_ + w_ / 2, y1 - 0.10, 0.20)], 0.017, S("f_bare", 0.58, 0.56, 0.48), 8)
    for x_, y_ in ((31.0, -3.4), (45.0, -6.0), (58.0, -9.0), (67.0, -3.2)):                          # sockets with their pipe on the wall at the smaller x
        k.box(x_ + 0.002, x_ + 0.045, y_ - 0.05, y_ + 0.05, 0.38, 0.48, IRON, bottom=True)
        k.pipe([(x_ + 0.02, y_, 0.48), (x_ + 0.02, y_, H)], 0.010, IRON, 6)
    for i in range(5):                                                                             # coats in the dormitory
        y_ = -4.6 + i * 0.36
        k.box(31.0, 31.03, -4.8, -3.0, 1.72, 1.80, WOODI, bottom=True) if i == 0 else None
        k.pipe([(31.03, y_, 1.76), (31.10, y_, 1.76), (31.12, y_, 1.80)], 0.008, METAL, 5)
        if i in (0, 2, 3):
            c_ = (S("f_cotton", 0.13, 0.15, 0.08), S("f_cotton", 0.40, 0.30, 0.16), S("f_cotton", 0.10, 0.15, 0.24))[i % 3]
            ov = lambda w, d, z_, o=0.0: [(31.09 + d * math.cos(2 * math.pi * j / 16) * (1 + 0.22 * math.sin(3 * 2 * math.pi * j / 16 + i)), y_ + o + w * math.sin(2 * math.pi * j / 16), z_ + 0.01 * math.sin(j * 2.1)) for j in range(16)]      # noqa: E731
            k.loft([ov(0.17, 0.060, 0.80), ov(0.165, 0.062, 1.05), ov(0.14, 0.058, 1.35), ov(0.16, 0.055, 1.58), ov(0.10, 0.045, 1.70), ov(0.03, 0.02, 1.76)], c_, ends=(True, True))
    RG = [S("f_cotton", 0.30, 0.055, 0.045), S("f_cotton", 0.44, 0.33, 0.16), S("f_cotton", 0.07, 0.09, 0.15), S("f_cotton", 0.40, 0.08, 0.055)]
    n_, m_ = 38, 24                                                                                # carpet of the commander: knotted, border, rows of diamonds, fringe, not quite flat
    def cp(i, j):
        x, y = 59.9 + 3.8 * i / n_, -7.7 + 2.4 * j / m_
        return (x + 0.012 * math.sin(y * 3.0), y + 0.015 * math.sin(x * 2.3), 0.010 + 0.006 * max(0.0, math.sin(x * 2.9 + y * 1.3)) + 0.010 * max(0.0, math.sin(x * 1.1 - y * 2.2)) ** 4)
    g_, k.grid = k.grid, 0
    for i in range(n_):
        for j in range(m_):
            e = min(i, n_ - 1 - i, j, m_ - 1 - j)
            u, v = abs((i % 9) - 4), abs(((j + 3) % 9) - 4)
            c_ = RG[0] if e == 0 else RG[1] if e in (1, 4) else RG[2 if (i + j) % 3 else 1] if e in (2, 3) else RG[1] if u + v == 3 else RG[2] if u + v < 3 else RG[3 if (i * 7 + j * 5) % 11 < 3 else 0]
            k.poly([cp(i, j), cp(i + 1, j), cp(i + 1, j + 1), cp(i, j + 1)], c_, smooth=True)
    for i, o in ((0, -1), (n_, 1)):
        for j in range(m_ * 2):
            a, b = Vector(cp(i, j / 2)), Vector(cp(i, j / 2 + 0.3))
            q = [a, b, b + Vector((o * 0.07, 0.01 * math.sin(j * 1.7), -0.008)), a + Vector((o * 0.07, 0.01 * math.sin(j * 1.7), -0.008))]
            k.poly(q[::-1] if o > 0 else q, S("f_cotton", 0.62, 0.55, 0.40))
    k.grid = g_
    for q in (1.45, 1.85):                                                                         # shelf with plates and mugs in the mess
        k.box(56.72, 57.0, -5.4, -2.9, q, q + 0.03, WOODI, bottom=True)
        for i in range(7):
            y_ = -5.2 + i * 0.35
            if (i + int(q * 10)) % 3:
                for j in range(3 + (i * 5) % 4):
                    k.lathe((56.86, y_, q + 0.03 + j * 0.018), [(0.05, 0), (0.115, 0.012), (0.12, 0.017), (0.05, 0.008)], WHT, 14)
            else:
                k.lathe((56.86, y_, q + 0.03), [(0.036, 0), (0.042, 0.09), (0.037, 0.09), (0.032, 0.01), (0, 0.01)], (RED_, BLU, YEL)[i % 3], 12)
    k.quiet -= 1


# ------------------------------------------------------------------ the secret ---
def secret(k):
    """stairs down behind the sign 'boiler room, very boring', then a hall with the wonder weapon"""
    k.inside = k.closed = True
    k.grid = 0.95
    x0, x1, y0, y1, F, C = 84.6, 112.0, -5.0, 20.0, -13.6, -1.1
    # stairs from (64.8, 0) to (84.6, F)
    a, b, n = 64.8, 84.6, 74
    ya, yb = 2.6, 4.8
    k.quiet += 1
    for i in range(n):
        u, v = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        z = F * (i + 1) / n if i else 0.0
        z = F * i / n
        k.poly([(u, ya, z), (v, ya, z), (v, yb, z), (u, yb, z)], FLOOR)
        k.poly([(v, ya, z), (v, ya, z + F / n), (v, yb, z + F / n), (v, yb, z)][::1], RAW2)
    m = 44                                                                       # short pieces: the light of the lamps changes along the wall
    for i in range(m):
        u, v = a + (b - a) * i / m, a + (b - a) * (i + 1) / m
        zu, zv = F * i / m, F * (i + 1) / m
        for q in ([(v, ya, zv - 0.4), (u, ya, zu - 0.4), (u, ya, zu + 2.7), (v, ya, zv + 2.7)], [(u, yb, zu - 0.4), (v, yb, zv - 0.4), (v, yb, zv + 2.7), (u, yb, zu + 2.7)]):
            k.poly(q, RAW, [((p[0] - a) / TILE_M["concrete"], p[2] / TILE_M["concrete"]) for p in q])          # joints of the formwork upright and level, not along the stairs
        k.poly([(u, yb, zu + 2.7), (v, yb, zv + 2.7), (v, ya, zv + 2.7), (u, ya, zu + 2.7)], RAW)
    for y in (ya + 0.09, yb - 0.09):
        w = ya if y < (ya + yb) / 2 else yb
        k.pipe([(a + 0.25, w, 0.80), (a + 0.25, y, 0.80), (b - 0.25, y, F + 1.12), (b - 0.25, w, F + 1.12)], 0.03, YEL, 8)          # both ends turn into the wall
        for i in range(12):
            t = (i + 0.7) / 12.4
            k.beam((a + (b - a) * t, w, F * t + 0.86), (a + (b - a) * t, y, F * t + 0.93), 0.03, 0.03, IRON, up=X)
    k.quiet -= 1
    q = lambda y, dz: [(a, y, dz), (b + 0.1, y, F + dz)]      # noqa: E731
    k.solid([p for y in (ya - 0.3, yb + 0.3) for dz in (0.0, -0.5) for p in q(y, dz)])
    k.solid([p for y in (ya - 0.35, ya) for dz in (-0.4, 3.0) for p in q(y, dz)])
    k.solid([p for y in (yb, yb + 0.35) for dz in (-0.4, 3.0) for p in q(y, dz)])
    k.solid([p for y in (ya, yb) for dz in (2.7, 3.1) for p in q(y, dz)])
    for t in (0.12, 0.37, 0.62, 0.87):
        k.cage((a + (b - a) * t, yb, F * t + 2.0), NY, 1.5, (1.0, 0.60, 0.32))
    k.lamp((a + 0.8, (ya + yb) / 2, 2.0), 0.9, (1.0, 0.72, 0.45), 1.0)                 # runs on from the light of the corridor
    k.plate("secret", (b - 1.2, (ya + yb) / 2, F * 0.94 + 2.45), NY, Z, w=1.7)
    # hall
    room(k, x0, x1, y0, y1, F, C, wall=RAW, band=S("plaster", 0.10, 0.12, 0.14), bh=2.4, floor=S("concrete", 0.16, 0.16, 0.155), ceil=RAW2, doors={"x-": [(ya, yb, 2.7)]}, reveal=False)
    k.quiet += 1
    for x in (90, 98.3, 106.6):
        k.box(x - 0.3, x + 0.3, y0, y1, C - 0.9, C, RAW2, bottom=True)
        for y in (y0 + 0.2, y1 - 0.2):
            k.box(x - 0.35, x + 0.35, y - 0.3, y + 0.3, F, C - 0.9, RAW2)
    k.quiet -= 1
    cx, cy = 99.0, 7.5
    k.push(cx, cy, F)
    from fort_seat import giant
    giant(k)
    k.pop()
    # four spotlights on it, from the corners
    for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        p = Vector((cx + sx * 9.0, cy + sy * 9.5, C - 1.3))
        d = (Vector((cx, cy, F + 6)) - p).normalized()
        k.quiet += 1
        e1 = d.orthogonal().normalized()
        e2 = d.cross(e1)
        rg = lambda r_, h_: [p + d * h_ + (e1 * math.cos(2 * math.pi * i / 20) + e2 * math.sin(2 * math.pi * i / 20)) * r_ for i in range(20)]      # noqa: E731,B023
        k.loft([rg(0.10, -0.30), rg(0.22, -0.26), rg(0.27, -0.05), rg(0.33, 0.15), rg(0.36, 0.62), rg(0.36, 0.86), rg(0.33, 0.86)], IRON, ends=(True, False))      # can of the spotlight with its hood
        k.loft([rg(0.33, 0.86), rg(0.31, 0.60)], METAL)
        k.loft([rg(0.31, 0.58), rg(0.31, 0.60), rg(0.20, 0.64)], Glow((1.0, 0.92, 0.78), 3.0), ends=(False, True))
        side = Vector((0, 0, 1)).cross(d).normalized() * 0.42                                   # yoke up to the ceiling
        k.pipe([p + d * 0.2 + side * 0.86, p + d * 0.2 + side, p + d * 0.2 + side + Vector((0, 0, 0.62)), p + d * 0.2 - side + Vector((0, 0, 0.62)), p + d * 0.2 - side, p + d * 0.2 - side * 0.86], 0.03, IRON, 6)
        k.pipe([p + d * 0.2 + Vector((0, 0, 0.62)), Vector((*(p + d * 0.2).to_2d(), C))], 0.045, IRON, 8)
        k.quiet -= 1
        k.lamp(p + d * 1.1, 120.0 if sx < 0 else 75.0, (1.0, 0.90, 0.74), 0.3, aim=d)
    k.quiet += 1                                                              # painted ring
    for i in range(48):
        t, v = 2 * math.pi * i / 48, 2 * math.pi * (i + 0.8) / 48
        k.poly([(cx + r * math.cos(w), cy + r * math.sin(w), F + 0.012) for r, w in ((6.0, t), (6.35, t), (6.35, v), (6.0, v))], YEL if i % 2 else RUB)
    k.quiet -= 1
    console(k, 90.0, -2.0, F, 180 + 25, 2.6, ("s_seat", "s_scope"))
    chair(k, 89.0, -2.6, F, 25)
    k.plate("blueprint", (x0 + 0.03, 9.2, F + 2.0), Y, Z, w=4.4)
    k.lamp((86.6, 9.2, F + 4.0), 7.0, r=0.3, shade=0.9)
    for y in (-1.5, 17.0):                                                     # small lamps by the walls, the corners between stay dark
        k.cage((x1, y, F + 3.6), (-1, 0, 0), 3.0, (1.0, 0.72, 0.42))
    k.quiet += 1                                                               # supply of the wonder weapon: far more cables than it needs
    for i in range(5):
        r_ = 0.05 + 0.02 * (i % 3)
        k.pipe([(x0 + 0.12, 6.2 - i * 0.22, F + 7.6 - i * 0.05), (x0 + 0.12, y0 + 0.9 + i * 0.05, F + 7.6 - i * 0.05), (x0 + 0.9 + i * 0.05, y0 + 0.12, F + 7.6 - i * 0.05), (x1 - 0.9, y0 + 0.12, F + 7.6 - i * 0.24)], r_, (IRON, RUB, RUB, YEL, IRON)[i], 6)
    k.box(x0, x0 + 0.35, 5.0, 6.5, F + 7.0, F + 8.2, GRN)                       # they start in this box
    for y in (12.8, 13.4, 14.0):
        k.pipe([(x0 + 0.14, y, F + 0.1), (x0 + 0.14, y, C - 0.2)], 0.09, IRON, 8)
        for z in (F + 2.8, F + 6.0, F + 9.2):
            k.cyl((x0 + 0.14, y, z), 0.13, 0.13, 0.10, IRON, 10, bottom=True)
    k.quiet -= 1
    k.print_("emblem", (x1 - 0.02, 7.5, F + 8.0), NY, Z, w=5.0)
    k.plate("secret", (x1 - 0.04, 7.5, F + 4.4), NY, Z, w=5.0)
    for x, y in ((108.6, -3.2), (109.9, -3.1), (109.2, -1.8)):                    # spare spindles
        k.box(x - 0.5, x + 0.5, y - 0.5, y + 0.5, F, F + 0.9, WOODI)
        k.print_("spare", (x - 0.506, y, F + 0.45), NY, Z, w=0.8)
    k.box(109.8, 111.0, 16.0, 19.2, F, F + 0.9, GRN)
    k.inside = False


# ------------------------------------------------------------------ tunnel ---
PATH = [(84.4, 0.0, 0.0), (286.0, 120.0, 22.0), (286.0, 260.3, 40.0)]


def tunnel(k):
    k.inside = k.closed = True
    k.grid = 1.8
    k.mood = lambda v: 0.7
    w, prof = 2.0, [(-2.0, 0.0), (-2.0, 2.1)] + [(2.0 * math.cos(math.pi - math.pi * i / 14), 2.1 + 1.25 * math.sin(math.pi * i / 14)) for i in range(1, 14)] + [(2.0, 2.1), (2.0, 0.0)]
    P = [Vector(p) for p in PATH]
    D = [Vector((b - a).to_2d()).normalized() for a, b in zip(P[:-1], P[1:])]
    N = []                                                                          # mitred cross direction (to the left)
    left = lambda d: Vector((-d.y, d.x))      # noqa: E731
    first, last = Vector((0, 1)), Vector((-1, 0))
    m = (left(D[0]) + left(D[1])).normalized()
    N = [first / max(0.5, first.dot(left(D[0]))), m / m.dot(left(D[0])), last]
    R = lambda i, t, s, z: (P[i].lerp(P[i + 1], t) + Vector((*(N[i].lerp(N[i + 1], t) * s if 0 else (N[i] * (1 - t) + N[i + 1] * t) * s), z)))      # noqa: E731
    dist = 0.0
    for i in range(2):
        L = (P[i + 1] - P[i]).length
        n = round(L / 7)
        # straight across except at the two ends of a leg
        lx = left(D[i])
        ts = [0.0] + [0.02 + 0.96 * j / n for j in range(n + 1)] + [1.0]
        rings = []
        for t in ts:
            cr = N[i] if t == 0.0 else N[i + 1] if t == 1.0 else lx
            rings.append((P[i].lerp(P[i + 1], t), cr))
        k.quiet += 1
        q = lambda r, s, z: tuple(r[0] + Vector((r[1].x * s, r[1].y * s, z)))      # noqa: E731
        for A, B in zip(rings[:-1], rings[1:]):
            for (s0, z0), (s1, z1) in zip(prof[:-1], prof[1:]):
                k.poly([q(A, s0, z0), q(A, s1, z1), q(B, s1, z1), q(B, s0, z0)][::1], RAW if z0 < 2.1 and z1 <= 2.1 else S("f_old", 0.40, 0.39, 0.36), smooth=True)          # joints of the forms only on the straight walls
            k.poly([q(A, 2.0, 0), q(A, -2.0, 0), q(B, -2.0, 0), q(B, 2.0, 0)], FLOOR)
            for s, st in ((1.0, IRON), (0.3, IRON)):                                  # rails of a small railway
                k.poly([q(A, s + 0.03, 0.03), q(A, s - 0.03, 0.03), q(B, s - 0.03, 0.03), q(B, s + 0.03, 0.03)], METAL)
        if i == 0:                                                                   # end wall between the vault and the smaller door of the corridor
            x_, hw, hh = P[0].x, 1.9, 2.95
            arch = [q(rings[0], s, z) for s, z in prof]
            door = [(x_, max(-hw, min(hw, p[1])), min(hh, p[2])) for p in arch]
            fill = [[o0, o1, d1, d0] for o0, o1, d0, d1 in zip(arch[:-1], arch[1:], door[:-1], door[1:])]
            for d0, d1 in zip(door[:-1], door[1:]):                                  # the corners of the door stick out above the vault
                if abs(d1[1] - d0[1]) > 1e-4 and abs(d1[2] - d0[2]) > 1e-4:
                    fill.append([d0, d1, (x_, hw if d0[1] + d1[1] > 0 else -hw, hh)])
            for f in fill:
                area = sum((u[1] - f[0][1]) * (v[2] - f[0][2]) - (u[2] - f[0][2]) * (v[1] - f[0][1]) for u, v in zip(f[1:-1], f[2:]))
                f = f if area > 0 else f[::-1]
                k.poly(f, RAW)                                                       # seen from the tunnel
                k.poly([(p[0] - 0.01, p[1], p[2]) for p in reversed(f)], RAW)        # and from the corridor
        k.quiet -= 1
        if i == 0:
            for s in (-1, 1):
                k.block(P[0].x - 0.4, P[0].x + 0.02, *sorted((s * 1.9, s * 2.8)), -0.2, 3.7)
            k.block(P[0].x - 0.4, P[0].x + 0.02, -1.9, 1.9, 2.95, 3.7)
        for A, B in zip(rings[:-1:4], rings[4::4] + [rings[-1]]):
            for s0, s1, z0, z1 in ((-2.4, 2.4, -0.4, 0.0), (-2.4, -2.0, -0.2, 3.4), (2.0, 2.4, -0.2, 3.4), (-2.4, 2.4, 3.35, 3.7)):
                k.solid([q(r, s, z) for r in (A, B) for s in (s0, s1) for z in (z0, z1)])
        for j, r in enumerate(rings[1:-1]):
            p = r[0] + Vector((*(lx * -1.93), 2.25))
            if j % 2 == 0:                                                              # every 14 m, dim between them
                k.cage(p, (lx.x, lx.y, 0), 0.9, (1.0, 0.76, 0.45))
                k.lamp(p + Vector((lx.x, lx.y, 0)) * 1.7, 2.9, (1.0, 0.76, 0.45), 0.8)      # most of it from the middle: the mesh is coarse next to the lamp
        k.quiet += 1
        for s, z, r_, c in ((1.88, 1.9, 0.06, RED_), (1.88, 1.7, 0.045, S("smooth", 0.3, 0.31, 0.3))):
            k.pipe([q(r, s, z) for r in rings], r_, c, 6)
        k.quiet -= 1
    # words of comfort on the wall
    for name, i, t in (("far1", 0, 0.10), ("far2", 0, 0.55), ("far3", 0, 0.68), ("far4", 1, 0.86)):
        d, l = D[i], left(D[i])
        k.print_(name, P[i].lerp(P[i + 1], t) + Vector((l.x * -1.985, l.y * -1.985, 1.5)), (-d.x, -d.y, 0), Z, w=2.4)
    # the tunnel railway: one car, with a deckchair in it, in the bend
    d = math.degrees(math.atan2(D[1].y, D[1].x))
    c = P[1].lerp(P[2], 0.10)
    k.push(c.x - 0.65, c.y, c.z, d, -7.3)
    k.box(-1.3, 1.3, -0.55, 0.55, 0.25, 0.42, S("wood", 0.7, 0.55, 0.4), bottom=True)
    k.quiet += 1
    for a in (-0.85, 0.85):
        for b in (-0.38, 0.30):
            k.cyl((a, b, 0.18), 0.17, 0.17, 0.08, IRON, 10, axis="y", bottom=True)
    k.quiet -= 1
    k.push(0, 0, 0.42)
    deckchair(k, 0, 0, 0, (0.55, 0.16, 0.05))
    k.pop()
    k.pop()
    k.inside = False


# ------------------------------------------------------------------ shafts ---
def helix(k, R, r, z0, z1, a0, turns, n, st=IRON, rail=True, seg=24, posts=1):
    """ramp with treads round the inside of a shaft, from z0 (at angle a0) up to z1; walks counter-clockwise"""
    N, W = round(turns * seg), R + 0.07                                                 # edge of the plates in the wall
    P = lambda i, q, dz=0.0: (q * math.cos(a0 + 2 * math.pi * i / seg), q * math.sin(a0 + 2 * math.pi * i / seg), z0 + (z1 - z0) * i / N + dz)      # noqa: E731
    k.quiet += 1
    for i in range(N):
        k.poly([P(i, r), P(i, W), P(i + 1, W), P(i + 1, r)], st)
        k.poly([P(i + 1, r, -0.10), P(i + 1, W, -0.10), P(i, W, -0.10), P(i, r, -0.10)], S("f_steel", 0.36, 0.37, 0.34), smooth=True)
        k.beam(P(i, r + 0.02, -0.13), P(i, W, -0.13), 0.05, 0.07, S("f_steel", 0.24, 0.25, 0.23))                    # bearers, seen from below
        k.poly([P(i, r, -0.13), P(i, r, 0.09), P(i + 1, r, 0.09), P(i + 1, r, -0.13)], YEL)          # toe board, seen from the shaft
        k.poly([P(i, r + 0.01, 0.0), P(i, r + 0.01, 0.09), P(i + 1, r + 0.01, 0.09), P(i + 1, r + 0.01, 0.0)][::-1], YEL)
        for j in range(4):                                                             # treads
            t = i + (j + 0.5) / 4
            k.beam(P(t, r + 0.05, 0.015), P(t, R - 0.05, 0.015), 0.06, 0.03, METAL)
        if rail:
            if i % posts == 0:
                k.beam(P(i, r + 0.03, 0), P(i, r + 0.03, 1.0), 0.05, 0.05, YEL, up=X)
        if i % max(1, seg // 24) == 0:
            k.quiet -= 1
            k.solid([P(j, q, dz) for j in (i, min(N, i + max(1, seg // 24))) for q in (r, R + 0.1) for dz in (-0.25, 0.0)])
            k.quiet += 1
    if rail:                                                                           # hand rails in one piece
        for h, w in ((1.0, 0.027), (0.5, 0.016)):
            k.pipe([P(i, r + 0.03, h) for i in range(N + 1)], w, YEL, 6)
    k.quiet -= 1
    return P


def shaft_wall(k, R, z0, z1, seg, st, gaps=(), dz=3.0, rings=True):
    """round wall looking inwards; gaps: (angle, half width in m, z from, z to)"""
    k.quiet += 1
    m = max(1, round((z1 - z0) / dz))
    for i in range(seg):
        a, b = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
        mid = (a + b) / 2
        spans = [(z0, z1)]
        for g, hw, lo, hi in gaps:
            if abs(math.atan2(math.sin(mid - g), math.cos(mid - g))) * R < hw:
                spans = [s for u, v in spans for s in ((u, min(v, lo)), (max(u, hi), v)) if s[1] - s[0] > 0.02]
        for u, v in spans:
            q = max(1, round((v - u) / dz))
            for j in range(q):
                lo, hi = u + (v - u) * j / q, u + (v - u) * (j + 1) / q
                k.poly([(R * math.cos(b), R * math.sin(b), lo), (R * math.cos(a), R * math.sin(a), lo), (R * math.cos(a), R * math.sin(a), hi), (R * math.cos(b), R * math.sin(b), hi)], st, smooth=True)
            if seg <= 24 or i % 2 == 0:
                k.quiet -= 1
                k.solid([(f * math.cos(t), f * math.sin(t), z) for f in (R, R + 0.5) for t in (a, b if seg <= 24 else 2 * b - a) for z in (u, v)])
                k.quiet += 1
    k.quiet -= 1


def silo(k):
    """50 m deep, stairs round the wall, the rocket in the middle, on its tip a nest"""
    k.inside = True
    k.grid = 2.2
    R, F = 8.5, -50.0
    door = math.pi / 2 * -1                                                              # the tunnel comes from world +y = -y here
    shaft_wall(k, R, F, -1.2, 48, RAW, [(door, 2.3, F, F + 3.4)])
    k.quiet += 1
    k.poly([(R * math.cos(2 * math.pi * i / 24), R * math.sin(2 * math.pi * i / 24), F) for i in range(24)], FLOOR)
    for s in (-1, 1):                                                                       # frame of the tunnel mouth, its floor
        k.box(*sorted((s * 1.95, s * 2.6)), -R - 0.5, -R + 0.55, F, F + 3.6, RAW2)
    k.box(-2.6, 2.6, -R - 0.5, -R + 0.55, F + 3.3, F + 3.9, RAW2, bottom=True)
    k.quiet -= 1
    k.block(-9, 9, -10.5, 9, F - 0.5, F)
    k.poly([(-2, -10.6, F + 0.004), (2, -10.6, F + 0.004), (2, -R + 0.6, F + 0.004), (-2, -R + 0.6, F + 0.004)], FLOOR)
    # 4 turns: starts right of the tunnel, ends at the top on the south side
    a0 = door + 0.55
    turns = 4 + (math.pi - a0) / (2 * math.pi) - 0.0
    helix(k, R, R - 1.7, F, 0.0, a0, 4 + 5 / 24, 24, seg=48, posts=2)
    e = a0 + 2 * math.pi * 5 / 24                                                             # landing at the top, railing at its end and towards the shaft
    q = lambda f, t, z: (f * math.cos(t), f * math.sin(t), z)      # noqa: E731
    k.solid([q(f, t, z) for f in (R - 1.7, R + 0.15) for t in (e - 0.02, e + 0.32) for z in (-0.25, 0.0)])
    k.solid([q(f, e + 0.32, z) for f in (R - 1.7, R + 0.2) for z in (0.0, 1.05)] + [q(f, e + 0.335, z) for f in (R - 1.7, R + 0.2) for z in (0.0, 1.05)])
    k.quiet += 1
    for i in range(4):
        a, b = e + 0.08 * i, e + 0.08 * (i + 1)
        k.poly([q(R - 1.7, a, 0.0), q(R + 0.12, a, 0.0), q(R + 0.12, b, 0.0), q(R - 1.7, b, 0.0)], IRON)
        k.poly([q(R - 1.7, b, -0.10), q(R + 0.12, b, -0.10), q(R + 0.12, a, -0.10), q(R - 1.7, a, -0.10)], S("f_bare", 0.20, 0.20, 0.19))
        k.poly([q(R - 1.7, a, -0.13), q(R - 1.7, a, 0.09), q(R - 1.7, b, 0.09), q(R - 1.7, b, -0.13)], YEL)
    for f, t in ((R - 1.67, e + 0.16), (R - 1.67, e + 0.32), (R - 0.8, e + 0.32), (R + 0.05, e + 0.32)):
        k.beam(q(f, t, 0), q(f, t, 1.0), 0.05, 0.05, YEL, up=X)
    for h, w in ((1.0, 0.027), (0.5, 0.016)):
        k.pipe([q(R - 1.67, e + 0.08 * i, h) for i in range(5)] + [q(R + 0.05, e + 0.32, h)], w, YEL, 6)
    k.quiet -= 1
    for z in (-42, -33, -24, -15, -6):                                                       # rings of light
        for i in range(6):
            a = math.pi / 3 * i + z
            k.cage((R * 0.995 * math.cos(a), R * 0.995 * math.sin(a), z), (-math.cos(a), -math.sin(a), 0), 4.4, (1.0, 0.80, 0.52))
    for z in (-40, -28, -16):
        k.quiet += 1
        for i in range(48):
            a, b = 2 * math.pi * i / 48, 2 * math.pi * (i + 1) / 48
            k.beam((R * 0.99 * math.cos(a), R * 0.99 * math.sin(a), z), (R * 0.99 * math.cos(b), R * 0.99 * math.sin(b), z), 0.35, 0.18, YEL if z == -28 else RAW2)
        k.quiet -= 1
    # rocket on its stool: ochre and cream like a toy
    k.quiet += 1
    CRM, OCHI = S("smooth", 0.60, 0.57, 0.47), S("smooth", 0.60, 0.33, 0.045)
    zb = F + 3.2
    for i in range(4):
        a = math.pi / 4 + math.pi / 2 * i
        k.beam((2.4 * math.cos(a), 2.4 * math.sin(a), F), (1.2 * math.cos(a), 1.2 * math.sin(a), zb), 0.32, 0.32, YEL, up=X)
    k.lathe((0, 0, zb), [(1.25, 0), (1.45, 0.05), (1.45, 0.4), (1.2, 0.4)], IRON, 20)
    k.lathe((0, 0, zb - 1.5), [(0.95, 0.0), (0.80, 0.6), (0.50, 1.2), (0.5, 1.6)], S("smooth", 0.10, 0.09, 0.09), 16)
    Z0 = zb + 0.4
    for a_, b_, st in ((0, 5.0, CRM), (5.0, 5.9, OCHI), (5.9, 13.0, CRM), (13.0, 13.9, RUB), (13.9, 21.0, CRM), (21.0, 21.6, OCHI)):
        k.cyl((0, 0, Z0 + a_), 1.35, 1.35, b_ - a_, st, 24, cap=False)
    k.lathe((0, 0, Z0 + 21.6), [(1.35, 0.0), (1.28, 1.2), (1.05, 2.8), (0.72, 4.3), (0.38, 5.4), (0.16, 5.9), (0.0, 6.0)], OCHI, 24)
    for i in range(4):
        a = math.pi / 2 * i + math.pi / 4
        c, s = math.cos(a), math.sin(a)
        n = Vector((-s, c, 0)) * 0.06
        q = [Vector((1.3 * c, 1.3 * s, Z0 + 0.2)), Vector((2.7 * c, 2.7 * s, Z0 - 0.5)), Vector((2.7 * c, 2.7 * s, Z0 + 1.4)), Vector((1.3 * c, 1.3 * s, Z0 + 4.4))]
        k.poly([p + n for p in q][::-1], OCHI)
        k.poly([p - n for p in q], OCHI)
        for u, v in zip(q, q[1:] + q[:1]):
            k.poly([u - n, u + n, v + n, v - n], OCHI)
    for a in (0.6, 3.74):
        wrap(k, "emblem", 1.362, a, Z0 + 17.3, 2.2, 8)
    k.quiet -= 1
    k.block(-1.3, 1.3, -1.3, 1.3, F, Z0 + 24)
    # nest with three eggs on the tip, and its inhabitant
    tip = Z0 + 27.45
    k.quiet += 1
    r = k.rnd
    for i in range(70):
        a, q = r.uniform(0, 6.28), r.uniform(0.38, 0.62)
        p = Vector((q * math.cos(a), q * math.sin(a), tip + r.uniform(-0.05, 0.22)))
        d = Vector((-math.sin(a), math.cos(a), r.uniform(-0.25, 0.25))) * r.uniform(0.2, 0.42) + Vector((math.cos(a), math.sin(a), 0)) * r.uniform(-0.08, 0.08)
        k.beam(p - d, p + d, 0.03, 0.03, S("wood", *[v * r.uniform(0.5, 0.9) for v in (0.7, 0.5, 0.3)]))
    k.cyl((0, 0, tip - 0.03), 0.45, 0.5, 0.06, S("wood", 0.35, 0.25, 0.15), 12)
    for x, y in ((0.18, 0.05), (0.05, -0.17), (0.22, -0.18)):
        k.lathe((x, y, tip + 0.03), [(0, 0), (0.06, 0.03), (0.075, 0.09), (0.05, 0.16), (0, 0.19)], S("smooth", 0.55, 0.56, 0.46), 8)
    gull(k, -0.12, 0.10, tip + 0.02, 40)
    k.quiet -= 1
    k.push(0, 0, 0)
    k.plate("rockets", (-(R - 0.12) * math.cos(0.0) if False else 0, R - 0.10, F + 2.6), X, Z, w=3.4)
    k.pop()
    for y, x in ((3.2, -4.4), (4.4, -3.1)):                                                     # yoga mats
        k.quiet += 1
        k.box(x - 0.9, x + 0.9, y - 0.3, y + 0.3, F + 0.004, F + 0.02, S("cloth", 0.40, 0.12, 0.24) if y < 4 else S("cloth", 0.10, 0.28, 0.32))
        k.quiet -= 1
    k.inside = False


@quiet
def gull(k, x, y, z, yaw, s=1.0):
    k.push(x, y, z, yaw, scale=s)
    G = S("smooth", 0.30, 0.32, 0.34)
    k.loft([[(u, w * math.cos(2 * math.pi * i / 10), 0.20 + dz + w * 0.9 * math.sin(2 * math.pi * i / 10)) for i in range(10)] for u, w, dz in ((-0.34, 0.015, 0.05), (-0.22, 0.09, 0.02), (-0.05, 0.14, 0.0), (0.10, 0.13, 0.03), (0.19, 0.08, 0.10), (0.22, 0.055, 0.17))], WHT, ends=(True, True))
    k.ball((0.235, 0, 0.36), 0.068, WHT, n=8)
    k.cyl((0.29, 0, 0.35), 0.022, 0.006, 0.10, YEL, 6, axis="x")
    for e in (-1, 1):
        k.ball((0.27, e * 0.052, 0.385), 0.010, RUB, n=6)
        k.loft([[(u, e * (0.12 + d), q) for u, q in ((0.08, 0.27), (-0.12, 0.29), (-0.40, 0.24), (-0.14, 0.17))][::e] for d in (0.0, 0.035)], G, ends=(True, True), smooth=False)
    k.pop()


def ring(k, R0, R1, z0, z1, n, st, gap=None):
    """flat ring with its outer rim"""
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        q = lambda r, t, z: (r * math.cos(t), r * math.sin(t), z)      # noqa: E731
        k.quiet += 1
        k.poly([q(R0, a, z1), q(R1, a, z1), q(R1, b, z1), q(R0, b, z1)], st)
        k.poly([q(R1, a, z0), q(R1, b, z0), q(R1, b, z1), q(R1, a, z1)], st)
        k.poly([q(R0, b, z0), q(R0, a, z0), q(R0, a, z1), q(R0, b, z1)], st)
        k.quiet -= 1
        k.solid([q(r, t, z) for r in (R0, R1) for t in (a, b) for z in (z0, z1)])


def silo_top(k):
    """collar of the shaft, two sliding halves of the lid pushed apart on rails, railing with an opening where the stairs arrive"""
    n = 48 if k.lod == 0 else 24 if k.lod == 1 else 12
    ring(k, 8.5, 14.5, -1.2, 0.02, n, CON2.but(dirt=False))
    from fort_outside import bank, dust
    C_ = [(14.5 * math.cos(2 * math.pi * i / 32), 14.5 * math.sin(2 * math.pi * i / 32)) for i in range(32)]
    dust(k, C_, 0.045, 0.7, 1.0)
    bank(k, C_, 2.6, 0.10, 0.0, step=3.0, seed=2)
    for s in (-1, 1):                                                                              # sand under the lids and along the rails
        y0, y1 = sorted((s * 14.6, s * 25.4))
        for x in (-9.6, 9.6):
            bank(k, [(x + 0.35, y0 + (0.1 if s > 0 else -1.6)), (x + 0.35, y1 + (1.6 if s > 0 else 0)), (x - 0.35, y1 + (1.6 if s > 0 else 0)), (x - 0.35, y0 + (0.1 if s > 0 else -1.6))], 1.1, 0.07, 0.0, step=2.5, seed=x)
    a1 = -math.pi / 2 + 0.55 + 2 * math.pi * (5 / 24)                                              # end of the stairs
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        m = (a + b) / 2
        if abs(math.atan2(math.sin(m - a1 - 0.02), math.cos(m - a1 - 0.02))) < (0.25 if n == 48 else 0.24):
            continue
        p, q = [(8.75 * math.cos(t), 8.75 * math.sin(t)) for t in (a, b)]
        k.rail(p, q, 0.02, OCH, gap=0.9)
        k.solid([(f * math.cos(t), f * math.sin(t), z) for f in (8.65, 8.85) for t in (a, b) for z in (0, 1.05)])
    for x in (-9.6, 9.6):                                                                          # rails
        k.box(x - 0.35, x + 0.35, -27, 27, -0.5, 0.10, CON3)
        k.box(x - 0.06, x + 0.06, -27, 27, 0.10, 0.2, METAL)
    L = St("smooth", (0.16, 0.18, 0.12))
    for s in (-1, 1):
        y0, y1 = sorted((s * 14.6, s * 25.4))
        k.box(-10.2, 10.2, y0, y1, 0.45, 1.75, CON2, bottom=True)
        k.box(-10.0, 10.0, y0 + 0.2, y1 - 0.2, 1.75, 1.9, L)
        k.print_("emblem", (0, (y0 + y1) / 2, 1.912), (0, -1, 0), (1, 0, 0), w=7.0)
        if k.lod < 2:
            for x in (-9.6, 9.6):
                for t in (0.15, 0.5, 0.85):
                    k.cyl((x - 0.12, y0 + (y1 - y0) * t, 0.33), 0.22, 0.22, 0.24, DARKM, 12, axis="x", bottom=True)
            for x in (-5.0, 0.0, 5.0):
                k.print_("hazard", (x, s * 14.58, 1.1), (s, 0, 0), Z, w=5.0)
    if k.lod < 2:
        t = a1 + 0.36
        k.push(10.4 * math.cos(t), 10.4 * math.sin(t), 0, math.degrees(a1))
        for y in (-0.8, 0.8):
            k.box(-0.03, 0.03, y - 0.03, y + 0.03, 0, 2.1, METAL)
        k.plate("nest", (0.06, 0, 1.6), Y, Z, w=2.0)
        k.pop()
        k.box(-13.6, -11.6, 11.0, 12.6, 0.0, 1.4, OLIVE)                                            # pump house


# ------------------------------------------------------------------ submarine pen ---
def pen_portal(k):
    """concrete front in the cliff: 44 m opening, 60 m wide; its roof runs back into the slope"""
    W, w, H, h, D = 31.0, 22.0, 23.0, 16.5, 42.0
    for s in (-1, 1):
        k.box(-3.0, D, *sorted((s * (w + 0.08), s * W)), -13.0, H, CON2)          # 8 cm behind the walls of the hall
        k.box(-4.5, -3.0, *sorted((s * (w - 0.2), s * (w + 3.5))), -13.0, h + 1.0, CON2)
    k.box(-3.0, D, -w - 0.08, w + 0.08, h + 0.08, H, CON2, bottom=True)
    k.box(-3.4, -3.0, -w, w, h, h + 1.0, CON2, bottom=True)
    k.box(-4.6, -3.0, -W - 0.5, W + 0.5, H - 1.4, H + 0.6, CON2, bottom=True)
    WET = CON2.but(col=(CON2.col[0] * 0.42, CON2.col[1] * 0.50, CON2.col[2] * 0.40))
    k.quiet += 1
    for s in (-1, 1):                                                                              # retaining walls that run down into the rock on both sides
        steps = [(W, H - 1.0), (W + 5, H - 5.0), (W + 10, H - 10.5), (W + 16, H - 17.0)]
        for (u0, h0), (u1, h1) in zip(steps[:-1], steps[1:]):
            x = -2.4 + (u0 - W) * 0.16
            k.box(x, x + 9.0, *sorted((s * u0, s * u1)), -13.0, h1, CON2)
            q_ = [(x, s * u0, h1), (x, s * u0, h0), (x + 9.0, s * u0, h0), (x + 9.0, s * u0, h1), (x, s * u1, h1), (x + 9.0, s * u1, h1)]
            for f in ((0, 4, 1), (1, 4, 5, 2), (3, 2, 5)):                                          # sloping top
                t_ = [q_[i] for i in f]
                k.poly(t_ if s < 0 else t_[::-1], CON2)
        for u in (w + 4.9, W - 0.6):                                                               # leaning buttresses
            y0_, y1_ = sorted((s * u - 0.7, s * u + 0.7))
            a_ = [(-6.6, -13.0), (-3.0, -13.0), (-3.0, H - 2.5), (-3.6, H - 2.5)]
            k.poly([(x, y0_, z) for x, z in a_], CON2)
            k.poly([(x, y1_, z) for x, z in a_][::-1], CON2)
            k.poly([(-6.6, y1_, -13.0), (-6.6, y0_, -13.0), (-3.6, y0_, H - 2.5), (-3.6, y1_, H - 2.5)], CON2)
            k.poly([(-3.6, y0_, H - 2.5), (-3.0, y0_, H - 2.5), (-3.0, y1_, H - 2.5), (-3.6, y1_, H - 2.5)], CON2)
        k.box(-4.56, -3.0, *sorted((s * (w - 0.24), s * (w + 3.56))), -4.0, 0.9, WET)              # weed as far as the tide reaches
        k.box(-3.05, -2.9, *sorted((s * (w + 3.5), s * W)), -4.0, 0.7, WET)
    k.quiet -= 1
    if k.lod < 2:
        k.quiet += 1
        for i in range(9):                                                                         # teeth over the opening
            y = -20 + i * 5
            k.box(-4.0, -3.0, y - 0.6, y + 0.6, h, H - 1.4, CON2, bottom=True)
        k.quiet -= 1
        for s in (-1, 1):
            for i in range(3):
                k.cable((-4.4, s * (w + 1), 3.0 - i), (-4.4, s * (w + 3.4), 3.0 - i), 0.3, 0.05, DARKM)
            k.box(-4.9, -4.5, *sorted((s * (w + 0.5), s * (w + 1.3))), 6.0, 6.8, Glow((1.0, 0.25, 0.08) if s > 0 else (0.15, 1.0, 0.35), 1.2))
            k.print_("depth", (-4.512, s * (w + 1.8), 1.5), NY, Z, h=5.0)
    k.print_("emblem", (-3.02, 0, 19.0), NY, Z, w=5.2) if k.lod == 2 else k.print_("emblem", (-4.03, 0, 19.0), NY, Z, w=1.0) if False else None
    k.plate("pen", (-4.7, 0, H - 0.4), NY, Z, w=9.0)


PL, PB, PQ, PH = 104.0, 12.0, 22.0, 16.5          # length, half basin, half hall, height


def pen(k):
    k.inside = True
    k.grid = 2.6
    q, deep = 2.0, -11.5                                          # height of the walkways, bottom of the basin
    k.quiet += 1
    # floor of the basin, quay walls, walkways, side walls, end wall, ceiling
    k.poly([(-3, -PB, deep), (PL - 10, -PB, deep), (PL - 10, PB, deep), (-3, PB, deep)], RAW2)
    for s in (-1, 1):
        f = 1 if s > 0 else -1
        a = [(-3, s * PB, deep), (PL - 10, s * PB, deep), (PL - 10, s * PB, q), (-3, s * PB, q)]
        k.poly(a if s > 0 else a[::-1], RAW2)
        k.poly([(-3, s * PB, q), (PL - 10, s * PB, q), (PL - 10, s * PQ, q), (-3, s * PQ, q)][::f], FLOOR)
        k.poly([(-3, s * PQ, deep), (-3, s * PB, deep), (-3, s * PB, q), (-3, s * PQ, q)][::f], RAW2)
        gaps = [(90.8, 94.2)] if s < 0 else []
        xs = [-3] + [v for g in gaps for v in g] + [PL]
        for x0, x1 in zip(xs[::2], xs[1::2]):
            for z0, z1, st in ((q, q + 1.6, S("plaster", 0.14, 0.17, 0.12)), (q + 1.6, PH, RAW)):
                a = [(x0, s * PQ, z0), (x1, s * PQ, z0), (x1, s * PQ, z1), (x0, s * PQ, z1)]
                k.poly(a if s > 0 else a[::-1], st)
        for x0, x1 in gaps:
            k.poly([(x0, s * PQ, q + 2.9), (x1, s * PQ, q + 2.9), (x1, s * PQ, PH), (x0, s * PQ, PH)][::f], RAW)
    k.poly([(PL - 10, -PB, deep), (PL - 10, -PB, q), (PL - 10, PB, q), (PL - 10, PB, deep)][::1], RAW2)
    k.poly([(PL - 10, -PQ, q), (PL, -PQ, q), (PL, PQ, q), (PL - 10, PQ, q)], FLOOR)
    k.poly([(PL, PQ, q), (PL, -PQ, q), (PL, -PQ, PH), (PL, PQ, PH)], RAW)
    k.poly([(-3, PQ, PH), (PL, PQ, PH), (PL, -PQ, PH), (-3, -PQ, PH)], RAW2)
    for x in range(8, int(PL), 12):                                                                   # ribs
        for s in (-1, 1):
            k.box(x - 0.8, x + 0.8, *sorted((s * PQ, s * (PQ - 1.3))), q + 4.3 if x == 92 and s < 0 else q, PH, RAW, bottom=x == 92 and s < 0)      # the one over the passage to the stairs ends above its sign
        k.box(x - 0.8, x + 0.8, -PQ, PQ, PH - 1.6, PH, RAW, bottom=True)
    for s in (-1, 1):                                                                                  # yellow edge, bollards, fenders, rails for the crane
        k.box(-2.8, PL - 10, *sorted((s * PB, s * (PB + 0.4))), q, q + 0.14, YEL)
        for x in range(4, int(PL) - 12, 15):
            k.cyl((x, s * (PB + 1.3), q), 0.34, 0.34, 0.05, IRON, 18)
            k.cyl((x, s * (PB + 1.3), q + 0.05), 0.20, 0.17, 0.37, IRON, 18)
            k.lathe((x, s * (PB + 1.3), q + 0.40), [(0.17, 0), (0.30, 0.03), (0.33, 0.08), (0.29, 0.14), (0.12, 0.17), (0.0, 0.175)], IRON, 18)
            k.cyl((x + 5, s * (PB - 0.35), -0.4), 0.33, 0.33, 2.0, RUB, 10)
        k.box(0, PL - 1, *sorted((s * 20.4, s * 20.0)), PH - 3.0, PH - 2.5, YEL, bottom=True)
    k.box(PL - 10.4, PL - 10, -PB, PB, q, q + 0.14, YEL)
    for i in range(12):                                                                                # calm water; the sea lies just below it
        import kitmesh
        g = kitmesh.K.poly(k, [(a_, b_, 0.30) for a_, b_ in ((i * 7.8 - 0.0, -PB), (i * 7.8 + 7.8, -PB), (i * 7.8 + 7.8, PB), (i * 7.8, PB))], St("smooth", dirt=False), ao=1.0)
        g.material_index = 9
    for s in (-1, 1):                                                                                  # weed and wet concrete at the water line
        a = [(-3, s * (PB - 0.012), -0.2), (PL - 10, s * (PB - 0.012), -0.2), (PL - 10, s * (PB - 0.012), 0.75), (-3, s * (PB - 0.012), 0.75)]
        k.poly(a if s > 0 else a[::-1], S("concrete", 0.055, 0.065, 0.040))
    k.box(60, 61.6, -20.4, 20.4, PH - 2.5, PH - 1.65, YEL, bottom=True)                                  # travelling crane
    k.box(59.6, 62.0, 13.0, 15.6, PH - 3.2, PH - 2.5, IRON, bottom=True)
    k.pipe([(60.8, 14.3, PH - 3.2), (60.8, 14.3, 6.0)], 0.05, RUB, 4)
    k.box(60.5, 61.1, 14.0, 14.6, 5.3, 6.0, YEL, bottom=True)
    # stairs into the water on the left, for swimmers
    for i in range(16):
        x = 30 + i * 0.32
        k.box(x, x + 0.32, PB - 2.2, PB, -2.4, q - (i + 1) * 0.25, RAW2, skip="b")
    k.quiet -= 1
    k.solid([(30.0, y, z) for y in (PB - 2.2, PB) for z in (q, -2.5)] + [(35.2, y, z) for y in (PB - 2.2, PB) for z in (-2.05, -2.5)])
    for s in (-1, 1):
        k.block(-3, PL - 10, *sorted((s * PB, s * (PQ + 1))), -12, q)
    k.block(-3, 90.8, -PQ - 0.8, -PQ, q, PH)
    k.block(94.2, PL, -PQ - 0.8, -PQ, q, PH)
    k.block(90.8, 94.2, -PQ - 0.8, -PQ, q + 2.9, PH)
    k.block(-3, PL, PQ, PQ + 0.8, q, PH)
    k.block(PL - 10, PL + 1, -PQ - 1, PQ + 1, -12, q)
    k.block(PL, PL + 0.8, -PQ, PQ, q, PH)
    k.block(-3, PL, -PQ, PQ, PH, PH + 0.6)
    for x in range(8, int(PL), 12):
        for s in (-1, 1):
            k.block(x - 0.8, x + 0.8, *sorted((s * PQ, s * (PQ - 1.3))), q + 4.3 if x == 92 and s < 0 else q, PH)
    # lamps: two rows under the ceiling, one row along the walls
    for x in range(2, int(PL), 12):
        for y in (-15.5, 15.5):
            k.quiet += 1
            k.lathe((x, y, PH - 3.6), [(0.75, 0.0), (0.62, 0.25), (0.15, 0.55), (0.0, 0.6)], GRN, 14)
            out = (x // 12 + (y > 0)) % 3 == 1                                       # burnt out years ago, nobody has the long ladder
            k.cyl((x, y, PH - 3.62), 0.58, 0.58, 0.04, WHT if out else Glow((1.0, 0.84, 0.58), 2.6), 14, bottom=True)
            k.pipe([(x, y, PH), (x, y, PH - 3.0)], 0.045, IRON, 6)
            k.cyl((x, y, PH - 0.10), 0.16, 0.16, 0.10, IRON, 10, bottom=True)
            k.quiet -= 1
            if not out:
                k.lamp((x, y, PH - 3.8), 58.0, (1.0, 0.82, 0.56), 0.4, 0.92)
    k.quiet += 1                                                              # water, air and power run round the pillars, above the heads
    for s in (-1, 1):
        for h, r_, st in ((5.6, 0.11, IRON), (5.95, 0.07, S("smooth", 0.36, 0.10, 0.07)), (6.2, 0.045, RUB)):
            pts = []
            for x in range(8, int(PL), 12):
                pts += [(x - 1.15, s * (PQ - 0.16), q + h), (x - 0.95, s * (PQ - 1.46), q + h), (x + 0.95, s * (PQ - 1.46), q + h), (x + 1.15, s * (PQ - 0.16), q + h)]
            k.pipe([(-2.5, s * (PQ - 0.16), q + h)] + pts + [(PL - 0.4, s * (PQ - 0.16), q + h)], r_, st, 6)
    k.quiet -= 1
    # workshop corner at the end: benches, crates, torpedo tube... now a rowing club
    k.plate("pen", (PL - 0.04, 0, 8.0), NY, Z, w=9.0)
    k.print_("emblem", (PL - 0.02, 0, 12.2), NY, Z, w=4.6)
    k.plate("stairs", (92.5, -PQ + 0.03, q + 3.3), NX, Z, w=3.2)
    k.plate("swim", (22.0, PQ - 0.03, q + 2.2), X, Z, w=2.4)
    k.plate("smoke", (46.0, PQ - 0.03, q + 2.4), X, Z, w=2.4)
    for x in (15, 27, 51, 63):
        shelf(k, x + 1.0, PQ - 0.3, q, -90, 4.0, 2.4, "box")
    for x in (24, 26.0):
        k.push(x, -18.5, q)
        deckchair(k, 0, 0, 95, (0.10, 0.26, 0.36))
        k.pop()
    boat(k, 97.0, -8.0, q + 0.55, 80)
    # passage to the stairs
    room(k, 90.8, 94.2, -28.2, -PQ - 0.0, q, q + 2.9, wall=RAW, band=None, floor=FLOOR, ceil=RAW, doors={"y+": [(90.8, 94.2, 2.9)], "y-": [(91.0, 94.0, 2.75)]}, reveal=False)
    k.cage((90.8, -25.0, q + 2.2), X, 2.0)
    switchgear(k, 11.5, 21.95, 2.9, -90, 3.0)
    k.inside = False


@quiet
def boat(k, x, y, z, yaw):
    """rowing boat on trestles, half painted"""
    k.push(x, y, z, yaw)
    A, B = S("boards", 0.55, 0.40, 0.24), S("smooth", 0.10, 0.25, 0.32)
    sec = lambda u, w, h, d: [(u, -w, h), (u, -w * 0.8, d + 0.15), (u, 0, d), (u, w * 0.8, d + 0.15), (u, w, h)]      # noqa: E731
    R = [sec(-2.0, 0.45, 0.55, 0.08), sec(-1.0, 0.70, 0.50, 0.0), sec(0.2, 0.78, 0.50, 0.0), sec(1.3, 0.58, 0.56, 0.04), sec(2.2, 0.06, 0.72, 0.2)]
    for i, (a, b) in enumerate(zip(R[:-1], R[1:])):
        st = B if i < 2 else A
        for j in range(4):
            q = [a[j], b[j], b[j + 1], a[j + 1]]
            k.poly(q[::-1], st, smooth=True)
            k.poly(q, A, smooth=True)
    k.poly(R[0], A)
    k.poly(R[0][::-1], A)
    for u, w in ((-1.1, 0.62), (0.3, 0.7)):
        k.box(u - 0.13, u + 0.13, -w, w, 0.33, 0.37, A, bottom=True)
    for u in (-1.2, 1.1):
        k.box(u - 0.05, u + 0.05, -0.8, 0.8, -0.08, 0.02, WOODI, bottom=True)
        for s in (-1, 1):
            k.beam((u - 0.25, s * 0.7, -0.55), (u, s * 0.6, 0), 0.06, 0.06, WOODI)
            k.beam((u + 0.25, s * 0.7, -0.55), (u, s * 0.6, 0), 0.06, 0.06, WOODI)
    k.quiet -= 1
    k.block(-2, 2, -0.8, 0.8, -0.55, 0.6)
    k.quiet += 1
    k.pop()


def pen_stairs(k):
    """round shaft from the plateau (z = 0) down to the walkway of the pen"""
    k.inside = k.closed = True
    k.grid = 2.0
    R, F = 4.6, 2.0 - Z_PLATEAU
    door = math.pi / 2                                              # the passage of the pen lies at world -y = +y here
    shaft_wall(k, R, F, 3.0, 20, RAW, [(door, 1.6, F, F + 2.75), (0.0, 1.0, 0.0, 2.4)], 3.2)
    k.quiet += 1
    k.poly([(R * math.cos(2 * math.pi * i / 20), R * math.sin(2 * math.pi * i / 20), F) for i in range(20)], FLOOR)
    k.poly([(R * math.cos(2 * math.pi * i / 20), R * math.sin(2 * math.pi * i / 20), 3.0) for i in range(20)][::-1], RAW2)
    k.poly([(-1.5, R - 0.25, F + 0.004), (1.5, R - 0.25, F + 0.004), (1.5, R + 0.9, F + 0.004), (-1.5, R + 0.9, F + 0.004)], FLOOR)
    k.quiet -= 1
    k.block(-5, 5, -5, 5.5, F - 0.4, F)
    k.block(-5, 5, -5, 5, 3.0, 3.4)
    seg, a0 = 20, door + 0.55
    n = 8
    # ends at angle 0 (the door of the house)
    extra = ((0.0 - a0) % (2 * math.pi)) / (2 * math.pi)
    N = round((n + extra) * seg)
    helix(k, R, R - 1.5, F, 0.0, a0, N / seg, 20, seg=seg, posts=2)
    k.solid([(q * math.cos(t), q * math.sin(t), z) for q in (R - 1.5, R + 0.6) for t in (-0.09, 0.45) for z in (-0.25, 0.0)])      # landing
    k.poly([(q * math.cos(t), q * math.sin(t), 0.004) for q, t in ((R - 1.5, -0.09), (R, -0.09), (R, 0.45), (R - 1.5, 0.45))], IRON)
    for i in range(18):
        a, z = i * 2.4, F + 2.6 + i * 3.6
        k.cage((R * 0.985 * math.cos(a), R * 0.985 * math.sin(a), min(z, 2.4)), (-math.cos(a), -math.sin(a), 0), 3.4, (1.0, 0.80, 0.52))
    k.quiet += 1                                                                                        # lift: a rope with a sign and a bucket
    k.pipe([(0, 0, 3.0), (0, 0, F + 14.0)], 0.02, WOODI, 4)
    k.lathe((0, 0, F + 13.4), [(0.0, 0), (0.22, 0.0), (0.28, 0.42), (0.26, 0.42), (0.2, 0.05)], METAL, 12)
    k.quiet -= 1
    k.inside = False


def pen_house(k):
    """small concrete house over the shaft, door to +x"""
    n = 20 if k.lod < 2 else 10
    k.quiet += 1
    CP = CON2.but(dirt=False)                                                                            # slab on the slope, steps to the door
    k.box(-6.5, 6.5, -6.5, 6.5, -5.0, 0.0, CP, top=False)
    from fortkit import EARTH
    SQ = [(6.5, -6.5), (6.5, 6.5), (-6.5, 6.5), (-6.5, -6.5)]                                              # earth heaped against it
    m_ = 14 if k.lod < 2 else 2
    ring_ = []
    from check_fort_buildings import H as H_
    from fort_buildings_places import PEN_STAIRS as P_
    for (ax, ay), (bx, by) in zip(SQ, SQ[1:] + SQ[:1]):
        for i in range(m_):
            x, y = ax + (bx - ax) * i / m_, ay + (by - ay) * i / m_
            u = 0.22 * math.sin(3.1 * x + 1.7 * y) + 0.12 * math.sin(5.3 * y - 2.0 * x)
            c_ = 0.95 if ax == bx == 6.5 and abs(y) < 2.1 else 0.0                                       # cut for the steps
            far = 1.5 * math.sin(0.9 * x + 0.7 * y) + 0.8 * math.sin(2.3 * x - 1.9 * y)
            ox, oy = (math.copysign(1, x) if abs(x) > 6.4 else 0.0), (math.copysign(1, y) if abs(y) > 6.4 else 0.0)
            l_ = math.hypot(ox, oy)
            row = []
            for d, z in ((-0.05, -0.10 + 0.16 * u - 0.5 * c_), (0.8 + 0.6 * u, -0.26 + 0.3 * u - c_), (2.6 + u, -0.95 + 0.6 * u - c_), (5.0 + 0.3 * far, -2.1 + 0.15 * far), (8.0 + 0.6 * far, -3.6), (11.5 + far, -5.2), (15.5 + 1.3 * far, -7.4)):
                px, py = x + ox / l_ * d, y + oy / l_ * d
                g_ = H_(P_[0] + px, P_[1] - py) - P_[2]                              # runs out into the slope in a curve, not in an edge
                w_ = 1.3
                t_ = max(0.0, min(1.0, 0.5 + 0.5 * (z - g_ + 0.06) / w_))
                h_ = g_ - 0.06 + (z - g_ + 0.06) * t_ + w_ * t_ * (1 - t_) * 0.5
                row.append(((px, py, h_), 0.0 if d > 11 else max(0.0, min(1.0, (h_ - g_ - 0.15) / 1.1))))
            ring_.append(row)
    for A_, B_ in zip(ring_, ring_[1:] + ring_[:1]):
        for j in range(6):
            q_ = [A_[j], A_[j + 1], B_[j + 1], B_[j]]
            k.poly([t[0] for t in q_], EARTH, smooth=True, ao=1.0, fall=[t[1] for t in q_])
    for sx in (-1, 1):
        for sy in (-1, 1):                                                                               # corners the ring below leaves open
            t = [(6.5 * sx, 6.5 * sy, 0.0)] + [(x, y, 0.0) for x, y in ((6.5 * sx, 6.5 * sy * 0.7), (6.5 * sx * 0.7, 6.5 * sy))]
            k.poly(t if sx * sy < 0 else [t[0], t[2], t[1]], CP.but(col=tuple(v * 0.98 for v in CP.col)))
    k.quiet -= 1
    for i in range(11):
        k.box(6.5 + 0.32 * i, 6.5 + 0.32 * (i + 1), -1.5, 1.5, -0.18 * (i + 1) - 1.2, -0.18 * (i + 1), CP)
        k.block(6.5 + 0.32 * i, 6.5 + 0.32 * (i + 1), -1.5, 1.5, -0.18 * (i + 1) - 1.2, -0.18 * (i + 1))
    k.quiet += 1
    if k.lod < 2:
        k.quiet -= 1
        for a, b in (((6.4, 1.6), (6.4, 6.4)), ((6.4, 6.4), (-6.4, 6.4)), ((-6.4, 6.4), (-6.4, -6.4)), ((-6.4, -6.4), (6.4, -6.4)), ((6.4, -6.4), (6.4, -1.6))):
            k.rail(a, b, 0.0, OCH, gap=0.9)
            for e in (a, b):
                k.beam((*e, 0.0), (*e, 1.06), 0.05, 0.05, OCH, up=X)                 # a post at each end
            k.block(*sorted((a[0] - 0.04, b[0] + 0.04)), *sorted((a[1], b[1] + 0.05)), 0, 1.0) if a[0] == b[0] else k.block(*sorted((a[0], b[0])), a[1] - 0.05, a[1] + 0.05, 0, 1.0)
        k.quiet += 1
    for i in range(n):                                                                                   # slab with the round hole
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        f = lambda t: 6.5 / max(abs(math.cos(t)), abs(math.sin(t)))      # noqa: E731
        k.poly([(4.6 * math.cos(a), 4.6 * math.sin(a), 0.0), (f(a) * math.cos(a), f(a) * math.sin(a), 0.0), (f(b) * math.cos(b), f(b) * math.sin(b), 0.0), (4.6 * math.cos(b), 4.6 * math.sin(b), 0.0)], CP)
        k.quiet -= 1
        k.solid([(r * math.cos(t), r * math.sin(t), z) for t in (a, b) for r in (4.6, 6.5) for z in (-0.5, 0.0)])
        k.quiet += 1
    R = 5.1
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        m = math.atan2(math.sin((a + b) / 2), math.cos((a + b) / 2))
        lo = 2.4 if abs(m) * R < 1.0 or (k.lod == 2 and abs(m) < 0.3) else 0.0
        k.poly([(R * math.cos(a), R * math.sin(a), lo), (R * math.cos(b), R * math.sin(b), lo), (R * math.cos(b), R * math.sin(b), 3.4), (R * math.cos(a), R * math.sin(a), 3.4)], SAND, [(R * a, lo), (R * b, lo), (R * b, 3.4), (R * a, 3.4)])
    c = 2 * math.pi / n                                                                                   # frame of the door through the wall
    for t in (-c, c):
        p = [(4.55 * math.cos(t), 4.55 * math.sin(t), 0), (5.12 * math.cos(t), 5.12 * math.sin(t), 0)]
        q = [p[0], p[1], (*p[1][:2], 2.4), (*p[0][:2], 2.4)]
        k.poly(q, OLIVE2)
        k.poly(q[::-1], OLIVE2)
    k.box(4.4, 5.25, -1.55, 1.55, 2.4, 2.65, CON2, bottom=True)
    k.lathe((0, 0, 3.4), [(5.0, -0.02), (5.52, -0.10), (5.55, -0.20), (5.74, -0.20), (5.78, -0.14), (5.78, 0.22), (5.70, 0.28), (3.2, 0.62), (0.75, 0.85), (0.75, 0.92), (0.6, 0.95), (0.6, 1.5), (0.92, 1.5), (0.94, 1.62), (0.0, 1.95)], CON2, n * 2 if k.lod == 0 else n)
    k.quiet -= 1
    k.block(-5, 5, -5, 5, 3.4, 4.0)
    k.plate("pen", (5.42, 0, 2.90), *F3, w=2.7)
    k.plate("stairs", (5.32, 2.7, 1.5), *F3, w=1.5)
    if k.lod < 2:
        for y in (2.0, 3.4):
            k.box(5.24, 5.30, y - 0.03, y + 0.03, 0, 1.7, METAL)
        k.box(5.5, 5.9, -3.8, -1.9, 0.38, 0.44, BAG)


NAMES = "portal bunker crewrooms secret tunnel silo silo_top pen_portal pen pen_stairs pen_house".split()
