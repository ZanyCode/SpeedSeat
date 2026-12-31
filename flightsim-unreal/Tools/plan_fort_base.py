"""Plan of the base of Isla Tormenta from above: what stands there, what must stay free, what P.DENSE adds (python Tools/plan_fort_base.py [out dir])

    free ground = level, at least 1.2 m from every lane, walk, place of the people, house, parked vehicle and lamp
"""
import json
import math
import os
import re
import ast
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_fort_buildings as C      # noqa: E402
import fort_buildings_places as P      # noqa: E402
import fort_life_places as F      # noqa: E402
import fort_vehicle_places as V      # noqa: E402

AREAS = {"lager": (-600, -72, -330, 312), "hof": (-572, 436, -372, 690), "hafen": (-300, -470, -176, -56)}      # x0, y0, x1, y1
INFO = json.load(open(os.path.join(HERE, "out", "fort", "mesh", "fort.json"), encoding="utf-8"))
VEH = {"lorry": (4.2, 1.6), "car": (2.3, 1.1), "generator": (2.4, 1.2), "cargo": (2.6, 1.2), "covered": (2.8, 1.3), "forklift": (2.0, 1.0)}
SIZE = {"kit:bench": (0.5, 1.1), "kit:laundry_line": (0.4, 3.0), "kit:lamp_post": (0.4, 0.4), "kit:crate_stack": (1.3, 1.3), "kit:trestles": (0.8, 1.4), "bin_": (0.4, 0.4), "pallets": (1.3, 1.7), "cone": (0.2, 0.2), "turning": (13.0, 22.0), "aisle": (4.5, 20.0)}


def rect(x, y, yaw, a0, a1, b0, b1):
    """corners of a box given in the frame of a thing (y to the right as in Unreal)"""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))]


def foot(name, x, y, yaw):
    if name in SIZE:
        a, b = SIZE[name]
        return rect(x, y, yaw, -a, a, -b, b)
    b = INFO[name]["box"] if name in INFO else [-1, -1, 0, 1, 1, 1]
    return rect(x, y, yaw, b[0], b[3], -b[4], -b[1])


def taken():
    """(kind, name, outline or line, width)"""
    r = []
    for name, x, y, yaw, *_ in P.HOUSES:
        r.append(("house", name, foot(name, x, y, yaw), 0))
    for name, x, y, yaw in P.PROPS:
        r.append(("prop", name, foot(name, x, y, yaw), 0))
    for name, x, y, *_ in P.TREES:
        r.append(("tree", name, [(x, y)], 0.8))
    for x, y in P.FLOODS:
        r.append(("lamp", "flood", [(x, y)], 0.8))
    s = open(os.path.join(HERE, "..", "Content", "Python", "fort_effects.py"), encoding="utf-8").read()
    for t in ast.literal_eval(re.search(r"^POSTS = (\[.*?^\])", s, re.S | re.M).group(1)):
        r.append(("lamp", "post", [t[:2]], 0.8))
    for name, _, x, y, yaw, *_ in V.PLACES:
        a, b = VEH.get(name.split("_")[0], (0, 0))
        if a:
            r.append(("car", name, rect(x, y, yaw, -a, a, -b, b), 0))
    for name, kinds, x, y, gap, yaw in V.ROWS:
        for i in range(len(kinds)):
            a, b = VEH["car" if kinds[i] == "c" else "lorry"]
            r.append(("car", name, rect(x, y + i * gap, yaw, -a, a, -b, b), 0))
    for line in open(os.path.join(HERE, "..", "Content", "Data", "fort_life.txt"), encoding="utf-8"):
        t = line.split()
        if t and t[0] == "seg":
            v = [float(q) for q in t[5:]]
            r.append(("lane", t[3], [(v[i], v[i + 1]) for i in range(0, len(v) - 3, 4)], 1.9))
        elif t and t[0] == "rank":
            v = [float(q) for q in t[7:]]
            pts = [(v[i], v[i + 1]) for i in range(0, len(v), 2)]
            r.append(("walk", t[1], pts + pts[:1], 1.3))
        elif t and t[0] == "spot":
            r.append(("spot", t[1], [(float(t[2]), float(t[3]))], 0.8))
    a = P.CAMP
    r.append(("fence", "camp", [(a[0], a[2]), (a[1], a[2]), (a[1], a[3]), (a[0], a[3]), (a[0], a[2])], 1.0))
    x, y, yaw, a, b = F.PITCH
    r.append(("pitch", "pitch", rect(x, y, yaw, -a, a, -b, b), 0))
    return r


def dense():
    return [(n, x, y, yaw, z) for n, x, y, yaw, *zz in getattr(P, "DENSE", []) for z in (zz[0] if zz else 0.0,)]


def check():
    """problems of P.DENSE: [text]"""
    T, bad, new = taken(), [], []
    def near(p, a, b):
        d = (b[0] - a[0], b[1] - a[1])
        t = max(0.0, min(1.0, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / ((d[0] ** 2 + d[1] ** 2) or 1)))
        return math.hypot(p[0] - a[0] - d[0] * t, p[1] - a[1] - d[1] * t)

    def inside(p, q):
        s = [(b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) for a, b in zip(q, q[1:] + q[:1])]
        return min(s) >= 0 or max(s) <= 0

    def gap(a, b):
        """distance of two outlines (one of them may be a line)"""
        if len(a) == 4 and any(inside(p, a) for p in b) or len(b) == 4 and any(inside(p, b) for p in a):
            return 0.0
        ea, eb = list(zip(a, a[1:] + a[:1])), list(zip(b, b[1:] + (b[:1] if len(b) == 4 else [])) if len(b) > 1 else [(b[0], b[0])])
        return min(min(near(p, *e) for p in a for e in eb), min(near(p, *e) for p in b for e in ea))
    for n, x, y, yaw, z in dense():
        q = foot(n, x, y, yaw)
        if z:
            continue
        flat = n in P.FLAT
        h = [C.H(*p) for p in q]
        if max(h) - min(h) > (1.2 if n.startswith("fence") or flat else 0.35):
            bad.append(f"{n} {x:.1f} {y:.1f}: slope {max(h) - min(h):.2f}")
        for kind, name, line, w in T:
            if flat and kind in ("lane", "walk", "spot", "car", "pitch") or abs(line[0][0] - x) + abs(line[0][1] - y) > 400:
                continue
            g = gap(q, list(line))
            if g < w + (0.5 if kind in ("lane", "walk") else 0.0) or g == 0.0:
                bad.append(f"{n} {x:.1f} {y:.1f}: {kind} {name} {g:.1f}")
        for m, qm, fm in new:
            if fm == flat and not (n == m and n in ("fence_sec", "kerb", "pipe_run", "sheet_fence")) and gap(q, qm) < 0.02:
                bad.append(f"{n} {x:.1f} {y:.1f}: stands in {m}")
        new.append((n, q, flat))
    return bad


COL = {"house": (150, 120, 80), "prop": (120, 110, 90), "tree": (60, 130, 60), "lamp": (200, 200, 60), "car": (70, 90, 60), "lane": (225, 205, 170), "walk": (120, 170, 230), "spot": (230, 80, 80), "fence": (90, 90, 90), "pitch": (190, 215, 150)}


def draw(area, out, k=7):
    x0, y0, x1, y1 = AREAS[area]                      # north up, east to the right
    W, H = round((y1 - y0) * k), round((x1 - x0) * k)
    im = Image.new("RGB", (W, H), (238, 226, 200))
    a = np.array([[C.H(x1 - (j + 0.5) * 4 / k, y0 + (i + 0.5) * 4 / k) for i in range(W // 4)] for j in range(H // 4)])
    g = np.hypot(*np.gradient(a, 4 / k))
    m = Image.fromarray((np.clip(g / 0.35, 0, 1) * 110).astype(np.uint8)).resize((W, H))
    im = Image.composite(Image.new("RGB", (W, H), (150, 90, 60)), im, m)
    d = ImageDraw.Draw(im)
    at = lambda p: ((p[1] - y0) * k, (x1 - p[0]) * k)      # noqa: E731
    order = ("pitch", "lane", "walk", "fence", "house", "prop", "car", "tree", "lamp", "spot")
    for kind, name, line, w in sorted(taken(), key=lambda t: order.index(t[0])):
        q = [at(p) for p in line]
        if len(line) == 1:
            r = max(2, w * k * (0.5 if kind == "spot" else 1))
            d.ellipse((q[0][0] - r, q[0][1] - r, q[0][0] + r, q[0][1] + r), fill=COL[kind])
        elif w:
            d.line(q, fill=COL[kind], width=max(1, round(2 * w * k)) if kind == "lane" else 3, joint="curve")
        else:
            d.polygon(q, fill=COL[kind], outline=(60, 50, 40))
    for flat in (True, False):
        for n, x, y, yaw, z in dense():
            if (n in P.FLAT) == flat:
                d.polygon([at(p) for p in foot(n, x, y, yaw)], fill=(205, 195, 175) if flat else (200, 70, 30) if not z else (240, 150, 60), outline=(90, 20, 0))
    for v in range(math.ceil(x0 / 20) * 20, int(x1), 20):
        d.line((*at((v, y0)), *at((v, y1))), fill=(200, 190, 175)), d.text((2, at((v, 0))[1]), str(v), fill=(0, 0, 0))
    for v in range(math.ceil(y0 / 20) * 20, int(y1), 20):
        d.line((*at((x0, v)), *at((x1, v))), fill=(200, 190, 175)), d.text((at((0, v))[0], 2), str(v), fill=(0, 0, 0))
    im.save(os.path.join(out, f"plan_{area}.png"))


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "Saved", "Overhaul", "fort_buildings", "plan")
    os.makedirs(out, exist_ok=True)
    for a_ in AREAS:
        draw(a_, out)
    b_ = check() if hasattr(P, "DENSE") else []
    print("\n".join(b_)), print(len(dense()), "new things,", len(b_), "with something to look at")
