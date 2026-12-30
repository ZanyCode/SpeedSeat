"""Do the buildings of Isla Tormenta stand on level ground, clear of roads, of each other and of the places of the people? (python Tools/check_fort_buildings.py)"""
import json
import math
import os

import numpy as np

import fort_buildings_places as P

HERE = os.path.dirname(os.path.abspath(__file__))
M = json.load(open(os.path.join(HERE, "out", "fort_meta.json"), encoding="utf-8"))
n = M["size"]
Z = (np.fromfile(os.path.join(HERE, "out", "fort_height.r16"), "<u2").reshape(n, n).astype(float) - 32768) * M["z_scale"] / 12800
CX, CY = M["centre"]
x0, y0 = (v / 100 for v in M["landscape_location_cm"][:2])


def H(x, y):
    u, v = (x + CX - x0) / M["spacing_m"], (y + CY - y0) / M["spacing_m"]
    i, j = int(u), int(v)
    a, b = u - i, v - j
    return (Z[j, i] * (1 - a) + Z[j, i + 1] * a) * (1 - b) + (Z[j + 1, i] * (1 - a) + Z[j + 1, i + 1] * a) * b


def main():
    life = json.load(open(os.path.join(HERE, "out", "fort_life.json"), encoding="utf-8"))
    import fort_life_places as F
    bad = 0
    B = [(m, x, y, yaw, a, b) for m, x, y, yaw, a, b, _ in P.HOUSES] + [(m, -735 + 23, y, 0, 24, 20.5) for m, y in P.SHELTERS]

    def inside(q, b, grow):
        c, s = math.cos(math.radians(b[3])), math.sin(math.radians(b[3]))
        dx, dy = q[0] - b[1], q[1] - b[2]
        return abs(dx * c + dy * s) < b[4] + grow and abs(-dx * s + dy * c) < b[5] + grow
    for b in B:
        c, s = math.cos(math.radians(b[3])), math.sin(math.radians(b[3]))
        h = [H(b[1] + c * u * b[4] - s * v * b[5], b[2] + s * u * b[4] + c * v * b[5]) for u in (-1, 0, 1) for v in (-1, 0, 1)]
        t = []
        if max(h) - min(h) > 0.5:
            t.append(f"ground {min(h):.1f}..{max(h):.1f}")
        r = {k for k, L in life["lines"].items() if any(inside(q, b, 3.0) for q in L)}
        r |= {f"spot {g}" for g, S in F.SPOTS.items() for q in S if inside(q, b, 0.2)}
        r |= {o[0] for o in B if o is not b and any(inside((o[1] + u * o[4], o[2] + v * o[5]), b, 0) for u in (-1, 0, 1) for v in (-1, 0, 1))}
        for g, R in F.RANKS.items():
            pts = R[5]
            for p, q in zip(pts, pts[1:] + pts[:1]):
                if any(inside((p[0] + (q[0] - p[0]) * i / 60, p[1] + (q[1] - p[1]) * i / 60), b, 0.6) for i in range(61)):
                    r.add("walk " + g)
        t += sorted(r)
        bad += bool(t)
        print(f"{b[0]:14s} {b[1]:7.1f} {b[2]:7.1f}  z {np.mean(h):6.2f}  {'; '.join(t) or 'ok'}")
    print(bad, "with something to look at")
    for name, pts in (("strip between runway and apron", [(x, y) for x in (-870, -850, -835) for y in (120, 250, 400, 540, 600, 700)]), ("way to the shelters", [(x, y) for x in (-800, -770, -740) for y in (560, 600, 640, 700, 780, 850)]),
                      ("quay", [(x, y) for x in (-215, -200, -190, -182) for y in range(-450, -60, 60)]), ("mole", [(x, -760) for x in range(-160, -90, 10)]), ("stairs", [(x, y) for x in (589, 597, 606) for y in (-306, -297, -289)])):
        print(name, [round(H(*p), 1) for p in pts])


if __name__ == "__main__":
    main()


def props():
    """do trees, benches and the like stand clear of houses, lanes, people's places and walks?"""
    import fort_life_places as F
    life = json.load(open(os.path.join(HERE, "out", "fort_life.json"), encoding="utf-8"))
    seg = lambda p, a, b: (lambda d, t: math.hypot(p[0] - a[0] - d[0] * t, p[1] - a[1] - d[1] * t))((b[0] - a[0], b[1] - a[1]), max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / max(1e-9, (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2))))      # noqa: E731
    big = {"kit:container": 3.2, "shade": 3.3, "kit:laundry_line": 2.0, "tent": 3.4, "veg": 3.6}
    for name, x, y, yaw, *_ in P.PROPS + P.TREES:
        r, t = big.get(name, 0.8), []
        g = [H(x + a * r, y + b * r) for a in (-1, 0, 1) for b in (-1, 0, 1)]
        if name[:3] != "SM_" and max(g) - min(g) > 0.35:
            t.append(f"slope {max(g) - min(g):.1f} m")
        lane = min((seg((x, y), a, b), n) for n, L in life["lines"].items() for a, b in zip(L[:-1], L[1:]))
        if lane[0] < r + 2.2:
            t.append(f"lane {lane[1]} {lane[0]:.1f} m")
        for n, L in F.SPOTS.items():
            for q in L:
                if math.hypot(q[0] - x, q[1] - y) < r + (0.0 if name == "shade" else 0.35):
                    t.append(f"place {n}")
        for n, q in F.RANKS.items():
            if min(seg((x, y), a, b) for a, b in zip(q[5], q[5][1:] + q[5][:1])) < r + 0.7:
                t.append(f"walk {n}")
        for m, hx, hy, hyaw, a, b, _ in P.HOUSES:
            c, s = math.cos(math.radians(hyaw)), math.sin(math.radians(hyaw))
            u, v = (x - hx) * c + (y - hy) * s, -(x - hx) * s + (y - hy) * c
            if abs(u) < a + r * 0.5 and abs(v) < b + r * 0.5:
                t.append(f"house {m}")
        if t:
            print("PROP", name, x, y, sorted(set(t)))


if __name__ == "__main__":
    props()
