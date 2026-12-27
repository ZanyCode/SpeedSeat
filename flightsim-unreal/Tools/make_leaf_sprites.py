"""Cuts single leaves, sprigs and blades out of the Poly Haven plant scans (CC0, Tools/fetch_polyhaven.py) and writes them upright
(base at the bottom middle, tip at the top middle) to Tools/out/veg/leaves/<kind>_<n>.png (RGBA). Tools/make_veg_cards.py builds twigs from them.

Run:  python Tools/make_leaf_sprites.py
"""
import glob
import math
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_opening, gaussian_filter, label

HERE = os.path.dirname(os.path.abspath(__file__))
PH = os.path.join(HERE, "..", "Downloads", "polyhaven")
OUT = os.path.join(HERE, "out", "veg", "leaves")

# (scan, kind, base x y, tip x y, half width) in pixels of the 2k scan; an ellipse cuts off the neighbours. Or a polygon instead of the half width.
ISL, SMALL, JAC, S1, S3, S4 = ("island_tree_01/textures/island_tree_01_leaves", "tree_small_02/textures/tree_small_02_leaves",
                               "jacaranda_tree/textures/jacaranda_tree_leaves", "shrub_01/textures/shrub_01", "shrub_03/textures/shrub_03",
                               "shrub_04/textures/shrub_04")
FERN, BLADE, BERM = "fern_02/textures/fern_02", "grass_medium_02/textures/grass_medium_02", "grass_bermuda_01/textures/grass_bermuda_01"


def d(x, y, ox, oy):
    """coordinates read off the overview picture (3.18 scan pixels per picture pixel)"""
    return ((x - ox) * 3.18, (y - oy) * 3.18)


LEAVES = [
    (ISL, "fig", (200, 830), (181, 40), 165), (ISL, "fig", (560, 805), (560, 40), 200), (ISL, "fig", (1542, 850), (1470, 40), 185),
    (ISL, "fig", (846, 742), (827, 60), 165), (ISL, "fig", (1221, 746), (1200, 99), 145), (ISL, "fig", (646, 2020), (572, 1178), 160),
    (ISL, "fig", (1011, 2020), (1027, 1232), 165), (ISL, "fig", (184, 2010), (170, 1287), 200),
] + [(SMALL, "small", d(*b, 644, 0), d(*t, 644, 0), hw * 3.18) for b, t, hw in (
    ((768, 131), (662, 173), 28), ((780, 206), (670, 239), 29), ((773, 389), (672, 439), 28), ((791, 486), (690, 518), 27),
    ((906, 297), (799, 290), 29), ((914, 378), (811, 376), 29))] + [
    (JAC, "feather", d(1393, 145, 1288, 0), d(1926, 140, 1288, 0), [d(x, y, 1288, 0) for x, y in (
        (1393, 136), (1480, 158), (1520, 85), (1610, 40), (1680, 12), (1740, 28), (1890, 28), (1927, 130), (1917, 230), (1870, 304), (1740, 304),
        (1640, 282), (1570, 232), (1500, 197), (1480, 178), (1393, 157))]),
    (JAC, "feather", d(1932, 520, 1288, 0), d(1446, 566, 1288, 0), [d(x, y, 1288, 0) for x, y in (
        (1932, 510), (1845, 490), (1818, 403), (1700, 378), (1600, 390), (1566, 402), (1560, 425), (1490, 445), (1460, 433), (1444, 570), (1500, 602),
        (1590, 612), (1680, 642), (1720, 612), (1780, 607), (1792, 540), (1932, 527))]),
    (JAC, "feather", d(1289, 320, 1288, 0), d(1562, 340, 1288, 0), [d(x, y, 1288, 0) for x, y in (
        (1289, 310), (1310, 260), (1350, 240), (1400, 225), (1445, 209), (1480, 228), (1508, 232), (1546, 264), (1562, 340), (1560, 382), (1530, 385),
        (1480, 382), (1476, 416), (1430, 446), (1380, 448), (1325, 402), (1289, 328))]),
] + [(S1, "heart", d(*b, 0, 644), d(*t, 0, 644), hw * 3.18) for b, t, hw in (
    ((380, 878), (368, 650), 88), ((530, 856), (508, 726), 50), ((232, 1138), (217, 905), 95), ((524, 1097), (555, 897), 78), ((408, 1210), (405, 1100), 32))] + [
    (S3, "bract", d(*b, 644, 644), d(*t, 644, 644), hw * 3.18) for b, t, hw in (
        ((916, 868), (886, 722), 66), ((763, 1038), (752, 843), 96), ((986, 1004), (979, 888), 45), ((1044, 1225), (1023, 1033), 95))] + [
    (S4, "mangrove", d(*b, 1288, 644), d(*t, 1288, 644), hw * 3.18) for b, t, hw in (
        ((1657, 854), (1636, 694), 32), ((1481, 1234), (1471, 1057), 34), ((1580, 1240), (1560, 1094), 38), ((1683, 1210), (1660, 1084), 32),
        ((1379, 850), (1430, 708), 26))] + [
    (FERN, "fern", d(*b, 0, 1288), d(*t, 0, 1288), hw * 3.18) for b, t, hw in (
        ((107, 1898), (114, 1358), 60), ((262, 1780), (239, 1302), 60), ((512, 1864), (502, 1357), 50), ((390, 1610), (389, 1304), 50), ((372, 1908), (370, 1615), 44))] + [
    (BLADE, "blade", d(*b, 644, 1288), d(*t, 644, 1288), hw * 3.18) for b, t, hw in (
        ((882, 1757), (903, 1445), 22), ((1142, 1903), (828, 1884), 20), ((1257, 1930), (1240, 1390), 22), ((1088, 1862), (1078, 1440), 16), ((672, 1908), (700, 1390), 24))] + [
    (BLADE, "dry", d(*b, 644, 1288), d(*t, 644, 1288), hw * 3.18) for b, t, hw in (((1163, 1687), (1187, 1455), 18), ((1035, 1805), (1040, 1700), 18), ((945, 1778), (955, 1520), 18))]

# kind: size of what is cut off, as a share of the width
CLEAN = {"small": 0.16, "heart": 0.10, "bract": 0.08, "fig": 0.05, "mangrove": 0.05}


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, "*.png")):
        os.remove(f)
    count, scans = {}, {}
    for scan, kind, base, tip, shape in LEAVES:
        if scan not in scans:
            p = os.path.join(PH, scan)
            a = Image.open(p + "_alpha_2k.png").convert("L")
            scans[scan] = (Image.open(p + "_diff_2k.jpg").convert("RGB"), a)
        rgb, alpha = scans[scan]
        length = math.dist(base, tip)
        ux, uy = (tip[0] - base[0]) / length, (tip[1] - base[1]) / length       # along the leaf
        px, py = -uy, ux                                                      # to its right when the tip is up
        if isinstance(shape, list):
            poly = shape
            hw = max(abs((x - base[0]) * px + (y - base[1]) * py) for x, y in poly) + 4
        else:
            hw = shape
            mid = ((base[0] + tip[0]) / 2, (base[1] + tip[1]) / 2)
            poly = []
            for k in range(48):
                t = 2 * math.pi * k / 48
                c, s = math.cos(t), math.sin(t)
                c, s = math.copysign(abs(c) ** 0.7, c), math.copysign(abs(s) ** 0.7, s)   # a little squarer than an ellipse
                poly.append((mid[0] + ux * s * length * 0.53 + px * c * hw, mid[1] + uy * s * length * 0.53 + py * c * hw))
        mask = Image.new("L", rgb.size, 0)
        ImageDraw.Draw(mask).polygon(poly, fill=255)
        cut = Image.fromarray(np.minimum(np.asarray(alpha), np.asarray(mask)))
        w, h = int(2 * hw), int(length * 1.06)
        # output pixel (X, Y) -> scan: along = (h - Y) - margin, across = X - hw
        m = 0.03 * length
        ax, bx = px, -ux
        ay, by = py, -uy
        cx = base[0] + ux * (h - m) - px * hw
        cy = base[1] + uy * (h - m) - py * hw
        T = (ax, bx, cx, ay, by, cy)
        c = np.asarray(rgb.transform((w, h), Image.AFFINE, T, Image.BICUBIC)).astype(np.float32)
        a = np.asarray(cut.transform((w, h), Image.AFFINE, T, Image.BICUBIC)).astype(np.float32) / 255
        if kind in CLEAN:      # scan leftovers (black or stretched wedges) around the blade
            r = max(3, int(w * CLEAN[kind]))
            yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
            keep = binary_opening((a > 0.4) & (c.sum(-1) > 90), xx * xx + yy * yy <= r * r)
            lab, k = label(keep)
            if k > 1:
                keep = lab == 1 + np.argmax([(lab == q).sum() for q in range(1, k + 1)])
            a = np.minimum(a, gaussian_filter(keep.astype(np.float32), 1.0) * 1.3).clip(0, 1)
        # colour of the leaf spread under the transparent surroundings: no dark fringe
        solid = (a > 0.9).astype(np.float32)[..., None]
        acc, wei = c * solid, solid
        for r in (2, 6, 18, 60):
            acc2 = gaussian_filter(acc, (r, r, 0))
            wei2 = gaussian_filter(wei, (r, r, 0))
            fill = acc2 / np.maximum(wei2, 1e-5)
            c = np.where((solid > 0) | (wei2 < 0.02), c, fill)
            solid = np.maximum(solid, (wei2 > 0.02).astype(np.float32))
        n = count.get(kind, 0)
        count[kind] = n + 1
        Image.fromarray(np.dstack([c, a * 255]).clip(0, 255).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"{kind}_{n}.png"))
    print("LEAVES", count)


if __name__ == "__main__":
    main()
