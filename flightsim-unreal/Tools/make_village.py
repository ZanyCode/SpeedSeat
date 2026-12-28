"""Plan of the village, its farmland and the airfield surroundings: what stands where and what the ground looks like.

    python Tools/make_village.py [--picture file.jpg]       (after make_island.py and build_buildings.py)

Reads village_layout.json (streets, lots, palm belt of the island), the heights and kit.json (footprints of the models); writes
  Tools/out/village_plan.json                     streets, houses, fences, fields, lamps, props, people (Content/Python/village.py places them)
  Tools/out/textures/T_GroundVillage.png          the ground, 2048 x 2048, drawn by one decal (kit.py, ground_material):
  Tools/out/textures/T_GroundAirfield.png           R distance to the middle of a sand street / edge of gravel, 0 .. 8 m (street half width 2.5 m)
  Tools/out/textures/T_GroundRunway.png             G the same for asphalt, B trodden earth, A tilled soil
File orientation like the island's maps: columns = north (or along the runway), rows = east (or across it).
Deterministic: the same island always gets the same village.
"""
import json
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TX = os.path.join(OUT, "textures")
meta = json.load(open(os.path.join(OUT, "island_meta.json")))
lay = json.load(open(os.path.join(OUT, "village_layout.json")))
kit = json.load(open(os.path.join(OUT, "kit", "mesh", "kit.json")))
N, SP = meta["size"], meta["spacing_m"]
HALF = (N - 1) * SP / 2
_raw = np.fromfile(os.path.join(OUT, "island_height.r16"), dtype="<u2").reshape(N, N)
HM = ((_raw.astype(np.float32) - 32768.0) / 128.0 * meta["z_scale"] / 100.0).T        # [north, east]
del _raw
rnd = random.Random(1492)
cos, sin, rad, deg = math.cos, math.sin, math.radians, math.degrees


def H(x, y):
    return float(ndimage.map_coordinates(HM, [[(x + HALF) / SP], [(y + HALF) / SP]], order=1)[0])


PX, PY = lay["plaza"]
PLAZA_R = 30.0
TB = rad(lay["to_bay_deg"])
U, V = (cos(TB + math.pi / 2), sin(TB + math.pi / 2)), (-cos(TB), -sin(TB))         # along the shore, inland


def uv(u, v):
    return PX + U[0] * u + V[0] * v, PY + U[1] * u + V[1] * v


# ------------------------------------------------------------------ streets ---
def smooth(pts, sigma=1.6):
    a = np.array(pts)
    b = np.stack([ndimage.gaussian_filter1d(a[:, i], sigma, mode="nearest") for i in (0, 1)], 1)
    b[0], b[-1] = a[0], a[-1]
    return [tuple(p) for p in b]


streets = [{"pts": smooth(st), "kind": "asphalt" if i == 0 else "sand", "half": 2.7 if i == 0 else 2.4 if i < 3 else 2.1} for i, st in enumerate(lay["streets"])]
# the road from the farmland into the village: through (-2330, -1060), then down to the second street and the plaza
main = [(-2415, -865), (-2400, -905), (-2375, -950), (-2352, -1005), (-2330, -1060)]
d_ = (cos(rad(-68)), sin(rad(-68)))
for t in range(20, 181, 20):                              # not dead straight: it swings a few metres to and fro
    o = 6.5 * sin((t - 45) / 135 * 2 * math.pi) if t > 45 else 0.0
    main.append((-2330 + d_[0] * t - d_[1] * o, -1060 + d_[1] * t + d_[0] * o))
stop = min(range(5, len(main)), key=lambda i: min(math.dist(main[i], p) for p in streets[2]["pts"]))
main = main[:stop + 1]
main[-1] = min(streets[2]["pts"], key=lambda p: math.dist(p, main[-1]))


def resample(pts, step=8.0):
    out, rest = [pts[0]], 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        L = math.dist(a, b)
        t = step - rest
        while t <= L:
            out.append((a[0] + (b[0] - a[0]) * t / L, a[1] + (b[1] - a[1]) * t / L))
            t += step
        rest = (rest + L) % step
    if math.dist(out[-1], pts[-1]) > 1:
        out.append(pts[-1])
    return out


MAIN = len(streets)
streets.append({"pts": smooth(resample(main), 1.0), "kind": "asphalt", "half": 2.7})
# where the asphalt ends the road goes on as a track into the hills and loses itself in the grass
streets.append({"pts": smooth(resample([(-2414, -868), (-2425, -838), (-2446, -806), (-2476, -782), (-2512, -766), (-2548, -744), (-2580, -712)]), 1.5), "kind": "sand", "half": 1.7, "fade": True})
SEG = []                                                  # (a, b, half width, street)
for i, s in enumerate(streets):
    SEG += [(a, b, s["half"], i) for a, b in zip(s["pts"][:-1], s["pts"][1:])]
SA = np.array([(*a, *b) for a, b, _, _ in SEG])
SI = np.array([i for *_, i in SEG])


def street_dist(x, y, skip=None):
    """distance to the nearest centre line, and the street"""
    ax, ay, bx, by = SA.T
    dx, dy = bx - ax, by - ay
    t = np.clip(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
    d = np.hypot(ax + dx * t - x, ay + dy * t - y)
    if skip is not None:
        d = np.where(SI == skip, 1e9, d)
    k = int(np.argmin(d))
    return float(d[k]), int(SI[k])


# ------------------------------------------------------------------ rectangles ---
def rect(x, y, yaw, box):
    """corners of the footprint box = (x0, y0, x1, y1) in the frame of the model; model +Y is the left side, Unreal's y runs to the right"""
    c, s = cos(rad(yaw)), sin(rad(yaw))
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((box[0], -box[3]), (box[2], -box[3]), (box[2], -box[1]), (box[0], -box[1]))]


def overlap(P, Q):
    for A in (P, Q):
        for i in range(4):
            ex, ey = A[(i + 1) % 4][0] - A[i][0], A[(i + 1) % 4][1] - A[i][1]
            p = [q[0] * -ey + q[1] * ex for q in P]
            r = [q[0] * -ey + q[1] * ex for q in Q]
            if max(p) < min(r) or max(r) < min(p):
                return False
    return True


def grow(box, m):
    return (box[0] - m, box[1] - m, box[2] + m, box[3] + m)


def footprint(name):
    b = kit[name]["box"]
    return (b[0], b[1], b[3], b[4])


def samples(P):
    return [(P[0][0] * (1 - a) * (1 - b) + P[1][0] * a * (1 - b) + P[2][0] * a * b + P[3][0] * (1 - a) * b,
             P[0][1] * (1 - a) * (1 - b) + P[1][1] * a * (1 - b) + P[2][1] * a * b + P[3][1] * (1 - a) * b) for a in (0, 0.5, 1) for b in (0, 0.5, 1)]


houses, solids = [], []                                   # solids: corner lists of everything that stands
W1, W2, R_, S_ = [(0.62, 0.40, 0.16), (0.16, 0.40, 0.40), (0.60, 0.24, 0.19), (0.24, 0.38, 0.50), (0.66, 0.64, 0.56), (0.34, 0.46, 0.24), (0.66, 0.52, 0.30), (0.58, 0.36, 0.34), (0.42, 0.52, 0.46)], None, \
    [(0.30, 0.075, 0.045), (0.36, 0.37, 0.37), (0.07, 0.17, 0.12), (0.30, 0.13, 0.07), (0.40, 0.41, 0.40), (0.10, 0.17, 0.24)], \
    [(0.03, 0.16, 0.13), (0.55, 0.54, 0.50), (0.07, 0.13, 0.26), (0.26, 0.05, 0.035), (0.03, 0.20, 0.21), (0.12, 0.075, 0.045), (0.40, 0.27, 0.05)]
last_wall = [None]


def colours():
    w = rnd.choice([c for c in W1 if c != last_wall[0]])
    last_wall[0] = w
    f = rnd.uniform(0.86, 1.08)
    return [round(min(1, v * f), 3) for v in w] + [round(v, 3) for v in rnd.choice(R_)] + [round(v, 3) for v in rnd.choice(S_)]


def try_house(name, x, y, yaw, margin=1.3, slack=2.6, clear=0.9, min_h=1.5, force=False):
    P = rect(x, y, yaw, footprint(name))
    PG = rect(x, y, yaw, grow(footprint(name), margin))
    if not force and any(overlap(PG, Q) for Q in solids):
        return None
    S = samples(P)
    for px, py in S:
        d, i = street_dist(px, py)
        if not force and d < streets[i]["half"] + clear:
            return None
        if not force and math.hypot(px - PX, py - PY) < PLAZA_R:
            return None
    hs = [H(*p) for p in S]
    if min(hs) < min_h or max(hs) - min(hs) > slack:
        return None
    z = min(max(hs) - 0.08, min(hs) + 0.42)
    h = {"m": name, "x": round(x, 2), "y": round(y, 2), "z": round(z, 2), "yaw": round(yaw, 1), "c": None if name in ("church", "gas_station", "distillery") else colours()}
    houses.append(h)
    solids.append(P)
    return h


# around the plaza: church inland, market beside it, then shops, the hotel and the big houses with their front to the plaza
def on_plaza(name, a, extra=1.0, **k):
    b = footprint(name)
    r = PLAZA_R + extra + b[2]
    return try_house(name, PX + cos(a) * r, PY + sin(a) * r, deg(a) + 180, **k)


# free views of the review pictures: (x, y, direction, length, half width); nothing is built there
N_EV = []
VIEWS = [rect(-2166, -1264, -143, (6, -9, 46, 9)), rect(-2166, -1264, -143, (-9, -7, 8, 7))]
solids += VIEWS
ring = [("church", TB + math.pi), ("market", TB + math.pi / 2)]
for nm, a0 in ring:
    for q in range(60):
        a = a0 + (q + 1) // 2 * rad(4) * (1 if q % 2 else -1)
        if on_plaza(nm, a, slack=3.2):
            print("plaza", nm, round(deg(a - TB)))
            break
want = ["hotel", "shop", "house_colonial", "house_block", "shop", "house_two", "house_colonial", "shop", "house_block", "house_two"]
for nm in want:
    for q in range(90):
        a = TB + rad(q * 4 * (1 if q % 2 else -1) + 60)
        if on_plaza(nm, a, extra=rnd.uniform(0.6, 1.6), slack=3.0, margin=1.6):
            break

# the old middle: more houses close to each other in a second row, turned as it came, reached by lanes of trodden earth
yards = []
for q in range(2600):
    a, r = rnd.uniform(0, 6.283), rnd.uniform(PLAZA_R + 12, 128)
    x, y = PX + cos(a) * r, PY + sin(a) * r
    d, si = street_dist(x, y)
    if not 9.0 < d < 34 or H(x, y) < 1.8 or len(yards) > 44:
        continue
    e = min(((math.dist((x, y), p), p) for p in streets[si]["pts"]))[1]
    n = rnd.choice(["house_small", "house_cottage", "house_two", "house_block", "house_small", "house_cottage", "hut_fisher"])
    if d < 9.0 + footprint(n)[2] + 1.5:                    # first row: left for the lots
        continue
    h = try_house(n, x, y, deg(math.atan2(e[1] - y, e[0] - x)) + rnd.choice((0, 0, 90, -90)) + rnd.uniform(-9, 9), margin=1.0, clear=1.6)
    if h:
        yards.append({"h": h, "lot": None, "street": si, "set": 2.2, "lane": e})
print("second row", len(yards))
# houses on the lots, front to the street
lots = [dict(l, main=False) for l in lay["lots"]]
pts = streets[MAIN]["pts"]
for i in range(1, len(pts) - 1, 2):
    for side in (1, -1):
        ux, uy = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        L = math.hypot(ux, uy)
        x, y = pts[i][0] - uy / L * side * 10, pts[i][1] + ux / L * side * 10
        lots.append({"x": x, "y": y, "yaw": deg(math.atan2(-ux * side, uy * side)), "d": math.dist((x, y), (PX, PY)), "h": H(x, y), "main": True})
lots.sort(key=lambda l: (not l["main"], l["d"]))
special = [("school", 150), ("gas_station", 130), ("distillery", 230), ("warehouse", 200)]
prev = None
for l in lots:
    if l["h"] < 1.7 or l["d"] > 470:
        continue
    pool = (["shop", "house_colonial", "house_two", "house_block", "house_cottage"] if l["d"] < 95 else
            ["house_stilt", "hut_fisher", "house_cottage", "house_small", "hut_fisher"] if l["h"] < 2.5 else
            ["house_small"] * 4 + ["house_cottage"] * 4 + ["house_two"] * 2 + ["house_block"] * 2 + ["house_stilt", "house_colonial"])
    if l["d"] > 260 and rnd.random() < 0.22:              # the edge of the village is looser
        continue
    c, s = cos(rad(l["yaw"])), sin(rad(l["yaw"]))
    j_ = rnd.uniform(-2.4, 2.4)                           # not one like the other
    l["x"], l["y"] = l["x"] - s * j_, l["y"] + c * j_
    d0, si = street_dist(l["x"], l["y"])
    names = [n for n, dm in special if l["d"] > dm][:1] + [rnd.choice([p for p in pool if p != prev] or pool) for _ in range(4)] + ["house_small"]
    for n in names:
        set_ = rnd.choice((rnd.uniform(0.9, 1.6), rnd.uniform(1.6, 3.6), rnd.uniform(3.0, 5.5))) if n not in ("shop", "house_block", "gas_station") else rnd.uniform(0.9, 1.5)
        k = d0 - streets[si]["half"] - set_ - footprint(n)[2]          # move along the front axis
        x, y = l["x"] + c * k, l["y"] + s * k
        h = try_house(n, x, y, l["yaw"] + rnd.uniform(-5, 5))
        if h:
            special = [q for q in special if q[0] != n]
            prev = n
            yards.append({"h": h, "lot": l, "street": si, "set": set_})
            break
print("houses", len(houses), {n: sum(1 for h in houses if h["m"] == n) for n in sorted({h["m"] for h in houses})}, "left over", special)

# ------------------------------------------------------------------ yards: fences, paths, things ---
props, fences, people = [], [], []
YARD = Image.new("L", (2048, 2048), 0)
SZ = 1060.0
X0, Y0 = PX + V[0] * 90 - SZ / 2, PY + V[1] * 90 - SZ / 2
dr = ImageDraw.Draw(YARD)
to = lambda x, y: ((x - X0) / SZ * 2048, (y - Y0) / SZ * 2048)       # noqa: E731


def hit(P, skip=None):
    return any(Q is not skip and overlap(P, Q) for Q in solids)


def put(name, x, y, yaw, z=None, cols=None, solid=True, margin=0.2, scale=1.0, sink=0.03):
    if name in ("car", "pickup") and any(math.dist((x, y), q_) < 13 for q_ in CAMS):      # not in front of the lens of a review picture
        return False
    P = rect(x, y, yaw, grow(footprint(name), margin))
    if solid and (hit(P) or street_dist(x, y)[0] < 1.2):
        return False
    props.append({"m": name, "x": round(x, 2), "y": round(y, 2), "z": round((H(x, y) if z is None else z) - sink, 2), "yaw": round(yaw, 1), "c": cols, "s": round(scale, 2)})
    if solid:
        solids.append(rect(x, y, yaw, footprint(name)))
    return True


def fence_line(kind, a, b, col):
    """pieces of at most 5 m that follow the ground; the front of the model (+X) looks to the left of a -> b"""
    L = math.dist(a, b)
    n = max(1, round(L / 5.0))
    for i in range(n):
        p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
        q = (a[0] + (b[0] - a[0]) * (i + 1) / n, a[1] + (b[1] - a[1]) * (i + 1) / n)
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        yaw = deg(math.atan2(q[1] - p[1], q[0] - p[0]))
        thin = rect(m[0], m[1], yaw, (-L / n / 2 + 0.1, -0.1, L / n / 2 - 0.1, 0.1))
        if any(math.dist(m, ((f_["a"][0] + f_["b"][0]) / 2, (f_["a"][1] + f_["b"][1]) / 2)) < 2.4 and abs(sin(rad(yaw) - math.atan2(f_["b"][1] - f_["a"][1], f_["b"][0] - f_["a"][0]))) < 0.5 for f_ in fences):
            continue                                      # the neighbour's fence already stands there
        if hit(thin) or any(street_dist(*e)[0] < streets[street_dist(*e)[1]]["half"] + 0.45 for e in (p, q, m)):
            continue
        fences.append({"m": kind, "a": [round(p[0], 2), round(p[1], 2), round(H(*p), 2)], "b": [round(q[0], 2), round(q[1], 2), round(H(*q), 2)], "c": col})


SKIN = [(0.17, 0.085, 0.05), (0.11, 0.055, 0.035), (0.24, 0.13, 0.08), (0.14, 0.07, 0.04), (0.33, 0.20, 0.13)]
SHIRT = [(0.62, 0.61, 0.56), (0.42, 0.07, 0.05), (0.06, 0.17, 0.33), (0.60, 0.42, 0.08), (0.09, 0.27, 0.16), (0.50, 0.22, 0.26), (0.20, 0.36, 0.44), (0.50, 0.25, 0.06), (0.10, 0.10, 0.11)]
PANTS = [(0.05, 0.07, 0.12), (0.36, 0.30, 0.20), (0.05, 0.05, 0.055), (0.15, 0.12, 0.08), (0.40, 0.39, 0.35), (0.10, 0.15, 0.20)]


CAMS = [(-2252, -1187), (-2330, -1060), (-2166, -1264)]


def at_fence(x, y, r=0.45):
    """closer than r to a piece of fence"""
    for f_ in fences:
        (ax, ay, _), (bx, by, _) = f_["a"], f_["b"]
        if abs(ax - x) < 6 and abs(ay - y) < 6:
            t = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / max(1e-6, (bx - ax) ** 2 + (by - ay) ** 2)))
            if math.hypot(ax + (bx - ax) * t - x, ay + (by - ay) * t - y) < r:
                return True
    return False


def person(name, x, y, yaw, z=None):
    if at_fence(x, y):
        return
    if any(math.dist((x, y), q) < 5.5 for q in CAMS):         # nobody in front of the lens of a review picture
        return
    people.append({"m": name, "x": round(x, 2), "y": round(y, 2), "z": round((H(x, y) if z is None else z) - 0.015, 2), "yaw": round(yaw, 1),
                   "c": [*rnd.choice(SKIN), *rnd.choice(SHIRT), *rnd.choice(PANTS)], "s": round(rnd.uniform(0.95, 1.05), 3)})


LANES, hedges, yard_trees, yard_shapes = [], [], [], []
rv = random.Random(4)
for yd in yards:
    h = yd["h"]
    f = footprint(h["m"])
    c, s = cos(rad(h["yaw"])), sin(rad(h["yaw"]))
    at = lambda a, b: (h["x"] + a * c - b * s, h["y"] + a * s + b * c)       # noqa: E731  (a to the front, b to the right)
    front = f[2] + yd["set"] - 0.75
    back = f[0] - rnd.uniform(4.5, 7.5)
    wid = max(7.3, (f[3] - f[1]) / 2 + 1.7)
    yd["frame"] = (at, front, back, wid)
    # the whole yard is trodden, more in the middle, with an uneven rim
    if h["m"] not in ("shop", "gas_station"):
        rim = []
        for a0, b0, a1, b1 in ((back, -wid, front, -wid), (front, -wid, front, wid), (front, wid, back, wid), (back, wid, back, -wid)):
            for t_ in range(5):
                q_ = rnd.uniform(0.80, 0.98)
                a_, b_ = a0 + (a1 - a0) * t_ / 5, b0 + (b1 - b0) * t_ / 5
                rim.append(to(*at((front + back) / 2 + (a_ - (front + back) / 2) * q_, b_ * q_)))
        dr.polygon(rim, fill=rnd.choice((120, 140, 160)))
        yard_shapes.append([[round(v, 1) for v in at(a_, b_)] for a_, b_ in ((back, -wid), (front + 0.6, -wid), (front + 0.6, wid), (back, wid))])
    if h["m"] in ("house_small", "house_cottage", "house_two", "house_block", "house_colonial") and rv.random() < 0.55:      # a kitchen or room built on later
        fx_ = kit[h["m"]].get("foot") or f
        q_ = at(fx_[0] - 1.22, rv.uniform(-1, 1) * max(0.0, (fx_[3] - fx_[1]) / 2 - 2.0))
        if not hit(rect(*q_, h["yaw"], (-1.7, -2.1, 0.3, 2.1))) and street_dist(*q_)[0] > 5:
            put("annex", *q_, h["yaw"], cols=h["c"], solid=False, sink=0.05)
            solids.append(rect(*q_, h["yaw"], (-1.6, -2.1, 1.2, 2.1)))
    # trodden earth: round the house and from the door to the street
    dr.polygon([to(*at(a, b)) for a, b in ((f[0] - 1.6, -(f[3] + 1.2)), (f[2] + 1.0, -(f[3] + 1.0)), (f[2] + 1.2, -f[1] + 1.0), (f[0] - 1.8, -f[1] + 1.3))], fill=210)
    dr.line([to(*at(f[2], 0)), to(*at(front + 1.6, 0))], fill=255, width=4)
    dr.ellipse([v + o for v, o in zip(to(*at(f[0] - 3.2, 0)) * 2, (-6, -6, 6, 6))], fill=230)
    if yd.get("lane"):                                    # a lane to the street instead of a garden gate
        e = yd["lane"]
        p0 = at(f[2] + 0.5, 0)
        m_ = ((p0[0] + e[0]) / 2 + rnd.uniform(-3, 3), (p0[1] + e[1]) / 2 + rnd.uniform(-3, 3))
        LANES.append(resample(smooth([p0, m_, e], 0.6), 2.0))
        dr.line([to(*p) for p in LANES[-1]], fill=255, width=5, joint="curve")
    kind = rnd.random() if not yd.get("lane") else rnd.choice((0.6, 0.8, 0.7))
    col = rnd.choice([(0.62, 0.61, 0.56), (0.62, 0.61, 0.56), (0.03, 0.20, 0.21), (0.40, 0.27, 0.05), (0.26, 0.05, 0.035), (0.10, 0.18, 0.28)])
    cc = [0.6, 0.58, 0.5] * 2 + list(col)
    if h["m"] not in ("shop", "gas_station", "warehouse", "hut_fisher", "distillery"):
        model = "wall_garden" if kind < 0.25 and h["m"] != "house_stilt" else "fence_garden"
        if model == "wall_garden":
            cc = h["c"] or cc
        if kind < 0.85 or model == "fence_garden":
            fence_line(model, at(front, -wid), at(front, -0.8), cc)
            fence_line(model, at(front, 0.8), at(front, wid), cc)
        if kind < 0.55:
            fence_line(model, at(back, -wid), at(front, -wid), cc)
            fence_line(model, at(front, wid), at(back, wid), cc)
        elif kind < 0.85:
            fence_line("fence", at(back, -wid), at(front, -wid), None)
            fence_line("fence", at(front, wid), at(back, wid), None)
        fence_line("fence", at(back, wid), at(back, -wid), None)
    if h["m"] in ("hut_fisher", "house_stilt") and rnd.random() < 0.7:
        put("boat_dinghy", *at(rnd.uniform(-1, 2), wid - 0.4), h["yaw"] + rnd.uniform(-15, 15), cols=[*rnd.choice([(0.08, 0.20, 0.32), (0.45, 0.11, 0.07), (0.5, 0.36, 0.08), (0.06, 0.24, 0.20)]), 0.5, 0.5, 0.5, *rnd.choice(SHIRT[:5])], sink=-0.16)
    if h["m"] not in ("shop", "gas_station", "warehouse", "distillery", "school"):
        if rnd.random() < 0.75:                           # shed in a corner of the yard
            sd_ = rnd.choice((-1, 1))
            put("shed", *at(back + 1.9, sd_ * (wid - 2.4)), h["yaw"] + rnd.choice((0, 0, 90 * sd_)) + rnd.uniform(-6, 6), cols=[*rnd.choice([(0.30, 0.22, 0.14), (0.10, 0.24, 0.24), (0.42, 0.40, 0.34), (0.34, 0.10, 0.07)]), *rnd.choice([(0.30, 0.10, 0.06), (0.42, 0.43, 0.42), (0.20, 0.26, 0.24)]), 0.5, 0.5, 0.5], sink=0.02)
        if kind >= 0.36:                                  # a hedge instead of a fence
            for sd_ in (-1, 1):
                if rnd.random() < 0.9:
                    p_, q_ = at(back, sd_ * (wid + 0.1)), at(front - 0.6, sd_ * (wid + 0.1))
                    run = []
                    for e_ in [(p_[0] + (q_[0] - p_[0]) * t_ / 8, p_[1] + (q_[1] - p_[1]) * t_ / 8) for t_ in range(9)] + [None]:
                        if e_ and not hit(rect(*e_, 0, (-0.5, -0.5, 0.5, 0.5))) and street_dist(*e_)[0] > streets[street_dist(*e_)[1]]["half"] + 1.0:
                            run.append(e_)
                        else:
                            if len(run) > 2:
                                hedges.append([round(v_, 2) for v_ in (*run[0], *run[-1])])
                            run = []
        if rnd.random() < 0.26:
            put(rnd.choice(("car", "pickup")), *at(f[0] + 1.5, rnd.choice((-1, 1)) * (wid - 1.6)), h["yaw"] + rnd.choice((0, 180)) + rnd.uniform(-6, 6), cols=[*rnd.choice([(0.50, 0.49, 0.45), (0.33, 0.04, 0.03), (0.05, 0.13, 0.27), (0.42, 0.30, 0.10)])] + [0.5] * 6, sink=0.02)
        for _ in range(2):                                # beaten tracks between door, shed and street
            dr.line([to(*at(f[0] - 0.5, 0)), to(*at(rnd.uniform(back + 1, f[0] - 2), rnd.uniform(-wid + 2, wid - 2))), to(*at(rnd.uniform(back + 1, f[0]), rnd.choice((-1, 1)) * (wid - 1.2)))], fill=235, width=2)
    if h["m"] not in ("shop", "gas_station", "warehouse", "distillery") and rnd.random() < 0.62:      # a tree that gives shade behind or beside the house
        for _ in range(6):
            x, y = at(rnd.uniform(back + 1.0, f[0] - 1.8), rnd.uniform(-wid + 1.5, wid - 1.5))
            if H(x, y) > 1.2 and not hit(rect(x, y, 0, (-0.7, -0.7, 0.7, 0.7))) and not any(math.dist((x, y), q) < 9 for q in CAMS):
                n_ = rnd.choice(("SM_RainTree_A", "SM_RainTree_B", "SM_RainTree_C", "SM_FlameTree", "SM_Banana_A", "SM_Banana_B", "SM_Palm_A"))
                yard_trees.append([n_, round(x, 2), round(y, 2), round(H(x, y), 2), round(rnd.uniform(0.40, 0.58) if "Tree" in n_ else rnd.uniform(0.8, 1.1), 2)])
                solids.append(rect(x, y, 0, (-0.4, -0.4, 0.4, 0.4)))
                break
    if rnd.random() < 0.36:
        put("water_tank", *at(f[0] - 1.6, rnd.choice((-1, 1)) * (f[3] - 0.9)), h["yaw"])
    if rnd.random() < 0.62:
        put("laundry_line", *at(f[0] - rnd.uniform(3.2, 4.4), rnd.uniform(-2, 2)), h["yaw"] + rnd.uniform(-12, 12), cols=[*rnd.choice([(0.70, 0.69, 0.65), (0.38, 0.50, 0.58), (0.62, 0.40, 0.42)]), *rnd.choice(SHIRT), *rnd.choice(PANTS)])
    if rnd.random() < 0.45:
        put("bin_barrel", *at(rnd.uniform(f[0], 0), rnd.choice((-1, 1)) * (f[3] + 0.6)), rnd.uniform(0, 360))
    if rnd.random() < 0.38:
        put("crate_stack", *at(f[0] - 0.9, rnd.uniform(-2, 2)), h["yaw"] + 180)
    if rnd.random() < 0.34:
        flock = []
        for _ in range(rnd.randint(3, 7)):
            x, y = at(f[0] - 3 + rnd.uniform(-2, 2), rnd.uniform(-4, 4))
            if any(math.dist((x, y), q) < 0.55 for q in flock):
                continue
            flock.append((x, y))
            if not hit(rect(x, y, 0, (-0.3, -0.3, 0.3, 0.3))):
                put("chicken", x, y, rnd.uniform(0, 360), solid=False, sink=0.0, scale=rnd.uniform(0.85, 1.15), cols=[*rnd.choice([(0.55, 0.53, 0.48), (0.26, 0.10, 0.03), (0.06, 0.04, 0.03), (0.36, 0.17, 0.05)]), 0.5, 0.5, 0.5, 0.5, 0.5, 0.5])
    if rnd.random() < 0.30:
        x, y = at(f[2] + rnd.uniform(0.7, 1.4), rnd.uniform(1.4, 3.0) * rnd.choice((-1, 1)))
        person(rnd.choice(["person_stand", "person_woman", "person_shopper", "person_talk"]), x, y, h["yaw"] + rnd.uniform(-40, 40))
    if rnd.random() < 0.12:
        person("person_child", *at(f[0] - 3, rnd.uniform(-3, 3)), rnd.uniform(0, 360))

TALKERS = ["person_talk", "person_stand", "person_woman", "person_shopper", "person_talk"]


def group(gx, gy, n):
    """people in a ring who talk with each other: the first one tells something"""
    a = rnd.uniform(0, 6.28)
    for k in range(n):
        b = a + k * 2 * math.pi / n + rnd.uniform(-0.3, 0.3)
        r = 0.68 + 0.10 * n
        person("person_talk" if k == 0 else rnd.choice(TALKERS[1:]), gx + cos(b) * r, gy + sin(b) * r, deg(b) + 180 + rnd.uniform(-14, 14))


def domino(x, y):
    w = rnd.uniform(0, 360)
    if not put("domino_table", x, y, w, sink=0.0, margin=0.3):
        return False
    for k in range(4):
        a = w + 90 * k
        if k < 3 or rnd.random() < 0.5:
            person(rnd.choice(["person_sit", "person_sit_b", "person_sit"]), x + cos(rad(a)) * 0.74, y + sin(rad(a)) * 0.74, a + 180, z=H(x, y) + 0.01)
    if rnd.random() < 0.7:                                # somebody looks on
        person(rnd.choice(TALKERS), x + cos(rad(w + 45)) * 1.25, y + sin(rad(w + 45)) * 1.25, w + 225)
    return True


def stall(x, y, yaw):
    if not put("vendor", x, y, yaw, cols=[0.5, 0.5, 0.5, *rnd.choice(SHIRT[1:6]), *rnd.choice([(0.03, 0.20, 0.21), (0.40, 0.27, 0.05), (0.26, 0.05, 0.035)])], sink=0.0, margin=0.3):
        return False
    a = rad(yaw)
    person("person_stand_p", x - cos(a) * 0.75 - sin(a) * 0.3, y - sin(a) * 0.75 + cos(a) * 0.3, yaw)                      # seller and customer reach to the goods over the edge of the tray
    person("person_shopper_b_p", x + cos(a) * 0.75 + sin(a) * 0.25, y + sin(a) * 0.75 - cos(a) * 0.25, yaw + 180)
    for b in (1.30,):                                     # waits beside the cart, clear of the customer
        if rnd.random() < 0.6:
            person(rnd.choice(["person_shopper", "person_carry", "person_stand"]), x + cos(a) * 1.0 - sin(a) * b, y + sin(a) * 1.0 + cos(a) * b, yaw + 180 + rnd.uniform(-20, 20))
    return True


# something goes on where the review pictures look, and at a dozen other corners
for (vx, vy, vd), things in (((-2252, -1187, -94), "gdsg"), ((-2330, -1060, -68), "sgdg"), ((-2166, -1264, -143), "gdbbn")):
    for k, th in enumerate(things):
        for q in range(120):
            a, r = rad(vd + rnd.uniform(-24, 24)), rnd.uniform(9 + 3 * k, 17 + 5 * k)
            x, y = vx + cos(a) * r, vy + sin(a) * r
            d, si = street_dist(x, y)
            free_ = [z_ for z_ in solids if not any(z_ is v_ for v_ in VIEWS)]
            if d < streets[si]["half"] - 0.4 or d > 14 or any(overlap(z_, rect(x, y, 0, (-1.4, -1.4, 1.4, 1.4))) for z_ in free_):
                continue
            solids[:] = free_
            ok = True
            if th == "g":
                group(x, y, rnd.randint(3, 4))
                solids.append(rect(x, y, 0, (-1, -1, 1, 1)))
            elif th == "d":
                ok = domino(x, y)
            elif th == "s":
                ok = stall(x, y, vd + 180 + rnd.uniform(-50, 50))
            elif th == "n":
                ok = put("net_heap", x, y, rnd.uniform(0, 360), sink=0.0)
            else:                                         # a boat under repair at the street corner
                ok = put("boat_fishing", x, y, vd + rnd.choice((60, 120)) + rnd.uniform(-20, 20), cols=[*rnd.choice([(0.05, 0.17, 0.30), (0.42, 0.09, 0.06), (0.50, 0.36, 0.08)]), 0.5, 0.5, 0.5, 0.58, 0.56, 0.50], sink=-0.55, margin=0.6, scale=0.82)
                if ok:
                    put("trestles", x, y, props[-1]["yaw"], solid=False, sink=0.0)
                    person("person_stand", x + 1.9, y + 0.6, 200)
            solids.extend(VIEWS)
            if ok:
                N_EV.append(th)
                break
print("at the views", N_EV)
N_EV = []
for k in range(500):
    st = rnd.choice([s_ for s_ in streets if "fade" not in s_])
    i = rnd.randrange(1, len(st["pts"]) - 1)
    ux, uy = st["pts"][i + 1][0] - st["pts"][i][0], st["pts"][i + 1][1] - st["pts"][i][1]
    L, sd = math.hypot(ux, uy), rnd.choice((-1, 1))
    x, y = st["pts"][i][0] - uy / L * sd * (st["half"] + 1.3), st["pts"][i][1] + ux / L * sd * (st["half"] + 1.3)
    if math.dist((x, y), (PX, PY)) > 260 or H(x, y) < 1.6 or street_dist(x, y)[0] < st["half"] + 1.0 or any(math.dist((x, y), e) < 30 for e in N_EV):
        continue
    if domino(x, y) if k % 3 else stall(x, y, deg(math.atan2(-ux * sd, uy * sd))):
        N_EV.append((x, y))
    if len(N_EV) > 16:
        break
print("corners with a game or a stall", len(N_EV))

# ------------------------------------------------------------------ along the streets ---
CAR = [(0.50, 0.49, 0.45), (0.33, 0.04, 0.03), (0.05, 0.13, 0.27), (0.42, 0.30, 0.10), (0.10, 0.24, 0.22), (0.18, 0.18, 0.19), (0.30, 0.36, 0.38)]
poles, wires, kerbs = [], [], []


def normal(pts, i):
    a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
    L = math.dist(a, b)
    return (-(b[1] - a[1]) / L, (b[0] - a[0]) / L), deg(math.atan2(b[1] - a[1], b[0] - a[0]))


def crowd(x, y, r):
    return any(math.dist((x, y), (q["x"], q["y"])) < r for q in poles)


for si, st in enumerate(streets):
    if "fade" in st:
        continue
    P, half = st["pts"], st["half"]
    side = 1 if si % 2 else -1
    line = []
    for i in range(1, len(P) - 1):
        (nx, ny), dirn = normal(P, i)
        x, y = P[i][0] + nx * side * (half + 0.65), P[i][1] + ny * side * (half + 0.65)
        other = street_dist(P[i][0], P[i][1], skip=si)[0]
        if math.dist((x, y), (PX, PY)) < PLAZA_R - 2 or H(x, y) < 1.0:
            line = []
            continue
        if i % 4 == 1 and other > 7 and not crowd(x, y, 16) and not any(math.dist((x, y), q) < 7 for q in CAMS) and not hit(rect(x, y, 0, (-0.3, -0.3, 0.3, 0.3))):
            p = {"x": round(x, 2), "y": round(y, 2), "z": round(H(x, y), 2), "yaw": round(dirn + (-90 if side > 0 else 90), 1)}
            poles.append(p)
            solids.append(rect(x, y, 0, (-0.2, -0.2, 0.2, 0.2)))
            if rnd.random() < 0.30:                       # somebody leans at the post
                a = dirn + rnd.choice((0, 180)) + rnd.uniform(-25, 25)
                person("person_lean", x + cos(rad(a)) * 0.12, y + sin(rad(a)) * 0.12, a)      # his back is at the origin, the post 12 cm thick there
                if rnd.random() < 0.7:
                    person(rnd.choice(TALKERS), x + cos(rad(a)) * 1.25, y + sin(rad(a)) * 1.25, a + 180 + rnd.uniform(-20, 20))
            if line and math.dist((line[-1]["x"], line[-1]["y"]), (x, y)) < 50:
                wires.append([line[-1]["x"], line[-1]["y"], line[-1]["z"] + 6.95, p["x"], p["y"], p["z"] + 6.95])
            line.append(p)
        if other > 6 and math.dist(P[i], (PX, PY)) > PLAZA_R + 4:
            if rnd.random() < 0.11:                      # parked at the side of the street, half on the verge
                o = -side * (half + 0.25)
                put("car" if rnd.random() < 0.6 else "pickup", P[i][0] + nx * o, P[i][1] + ny * o, dirn + (180 if o > 0 else 0) + rnd.uniform(-3, 3), cols=[*rnd.choice(CAR)] + [0.5] * 6, margin=0.5, sink=0.02)
            if rnd.random() < 0.20:
                o = rnd.uniform(-1.6, 1.6)
                person(rnd.choice(["person_walk", "person_carry", "person_porter", "person_shopper", "person_walk"]), P[i][0] + nx * o, P[i][1] + ny * o, dirn + rnd.choice((0, 180)) + rnd.uniform(-10, 10))
            if rnd.random() < 0.05:
                o = side * (half - 0.3)
                group(P[i][0] + nx * o, P[i][1] + ny * o, rnd.randint(2, 4))
        # kerbs along the asphalt in the middle of the village
        if st["kind"] == "asphalt" and (math.dist(P[i], (PX, PY)) < 175) and other > 6.5 and math.dist(P[i], (PX, PY)) > PLAZA_R + 5:
            for sd in (1, -1):
                q = []
                for t in (-1, 1):
                    j = i + t
                    m = ((P[i][0] + P[j][0]) / 2, (P[i][1] + P[j][1]) / 2)
                    q.append((m[0] + nx * sd * (half + 0.1), m[1] + ny * sd * (half + 0.1)))
                a, b = (q[0], q[1]) if sd > 0 else (q[1], q[0])     # street on the +x side of the model
                kerbs.append([round(v, 2) for v in (*a, H(*a), *b, H(*b))])

# plaza: trees with round benches, the pump, benches, groups of people
trees = list(yard_trees)
for a in (0.9, 2.5, 4.05, 5.4):
    x, y = PX + cos(TB + a) * 19, PY + sin(TB + a) * 19
    if put("tree_ring", x, y, 0, solid=True):
        trees.append(["SM_FlameTree" if len(trees) % 2 == 0 else "SM_RainTree_B", round(x, 2), round(y, 2), round(H(x, y), 2), 0.62 if len(trees) % 2 == 0 else 0.42])
        for k in range(2):
            b = rnd.uniform(0, 6.28)
            person("person_sit", x + cos(b) * 2.1, y + sin(b) * 2.1, deg(b), z=H(x, y) + 0.02)
put("well", PX + cos(TB + 3.3) * 9, PY + sin(TB + 3.3) * 9, deg(TB))
for k in range(10):
    a = TB + 0.35 + k * 2 * math.pi / 10
    x, y = PX + cos(a) * (PLAZA_R - 3.0), PY + sin(a) * (PLAZA_R - 3.0)
    if street_dist(x, y)[0] > 4.5 and put("bench", x, y, deg(a) + 180, margin=0.4) and rnd.random() < 0.6:
        person("person_sit", x + cos(a) * 0.02, y + sin(a) * 0.02, deg(a) + 180)
took = []
for g in range(26):
    a, r = rnd.uniform(0, 6.28), rnd.uniform(6, 25)
    gx, gy = PX + cos(a) * r, PY + sin(a) * r
    if len(took) > 9 or any(math.dist((gx, gy), q_) < 9.5 for q_ in took) or hit(rect(gx, gy, 0, (-1.2, -1.2, 1.2, 1.2))):
        continue
    took.append((gx, gy))
    if g % 4 == 1:
        domino(gx, gy)
    elif g % 4 == 3:
        stall(gx, gy, rnd.uniform(0, 360))
    else:
        group(gx, gy, rnd.randint(2, 5))
for k in range(9):
    a, r = rnd.uniform(0, 6.28), rnd.uniform(3, 27)
    x, y = PX + cos(a) * r, PY + sin(a) * r
    if not hit(rect(x, y, 0, (-0.5, -0.5, 0.5, 0.5))):
        person(rnd.choice(["person_walk", "person_carry", "person_child", "person_porter", "person_shopper"]), x, y, rnd.uniform(0, 360))
mk = next((h for h in houses if h["m"] == "market"), None)
if mk:                                                    # customers and more goods in front of the market
    c, s = cos(rad(mk["yaw"])), sin(rad(mk["yaw"]))
    f = footprint("market")
    for k in range(6):
        a, b = f[2] + rnd.uniform(0.6, 1.8), rnd.uniform(-6, 6)
        person(rnd.choice(["person_woman", "person_stand", "person_carry", "person_shopper", "person_talk"]), mk["x"] + a * c - b * s, mk["y"] + a * s + b * c, mk["yaw"] + 180 + rnd.uniform(-35, 35))
    for b in (-6.5, 6.3, 3.4):
        put("crate_stack", mk["x"] + (f[2] + 0.8) * c - b * s, mk["y"] + (f[2] + 0.8) * s + b * c, mk["yaw"] + rnd.uniform(-20, 20))

# what stands about in the streets: scooters, parked cars, bins, benches, crates. Own dice, after everything else, so that nothing moves for it
srnd = random.Random(501)
street_from = len(props)
PAINT2 = [(0.42, 0.06, 0.04), (0.06, 0.17, 0.30), (0.55, 0.53, 0.46), (0.08, 0.27, 0.22), (0.58, 0.40, 0.07), (0.05, 0.05, 0.055)]
n_sc = 0


def scooter(x, y, yaw):
    global n_sc
    if put("scooter", x, y, yaw, cols=[*srnd.choice(PAINT2)] + [0.5] * 6, margin=0.12, sink=0.0):
        n_sc += 1
        return True
    return False


for h in houses:
    f, c_, s_ = footprint(h["m"]), cos(rad(h["yaw"])), sin(rad(h["yaw"]))
    at_ = lambda a, b: (h["x"] + a * c_ - b * s_, h["y"] + a * s_ + b * c_)      # noqa: E731
    lively = h["m"] in ("shop", "hotel", "gas_station", "beach_bar", "distillery", "market", "church", "school")
    if srnd.random() < (0.95 if lively else 0.22):
        b0 = srnd.choice((-1, 1)) * srnd.uniform(0.35, 0.8) * f[3]
        for q in range(srnd.randint(2, 3) if lively else 1):              # side by side, not quite parallel
            scooter(*at_(f[2] + 1.25 + srnd.uniform(-0.1, 0.1), b0 + q * 0.95), h["yaw"] + 180 + srnd.uniform(-14, 14))
    if lively:
        for s0 in (-1, 1):
            if srnd.random() < 0.8:
                put("bin_barrel", *at_(f[2] + 0.55, s0 * (f[3] - 0.3)), srnd.uniform(0, 360))
            if srnd.random() < 0.6:
                put("bench", *at_(f[2] + 0.75, s0 * srnd.uniform(0.45, 0.8) * f[3]), h["yaw"], margin=0.05)
            if srnd.random() < 0.45:
                put("crate_stack", *at_(f[2] + 0.9, s0 * srnd.uniform(0.2, 0.95) * f[3]), h["yaw"] + 180 + srnd.uniform(-12, 12), margin=0.05)
for st_ in streets:
    P_ = st_["pts"]
    run_ = 0.0
    for i in range(1, len(P_) - 1):
        dx, dy = P_[i + 1][0] - P_[i - 1][0], P_[i + 1][1] - P_[i - 1][1]
        L_ = math.hypot(dx, dy) or 1.0
        run_ += L_ / 2
        if math.dist(P_[i], (PX, PY)) < PLAZA_R + 4 or math.dist(P_[i], (PX, PY)) > 330:
            continue
        nx, ny, dirn = -dy / L_, dx / L_, deg(math.atan2(dy, dx))
        if srnd.random() < min(0.5, L_ / 60.0):
            sd = srnd.choice((-1, 1)) * (st_["half"] + 0.55)
            x, y = P_[i][0] + nx * sd, P_[i][1] + ny * sd
            if srnd.random() < 0.40:
                put("car" if srnd.random() < 0.6 else "pickup", x, y, dirn + srnd.choice((0, 180)) + srnd.uniform(-4, 4), cols=[*srnd.choice(CAR)] + [0.5] * 6, margin=0.4, sink=0.02)
            else:
                scooter(x + nx * math.copysign(0.4, sd), y + ny * math.copysign(0.4, sd), dirn + (90 if sd < 0 else -90) + srnd.uniform(-25, 25))
for k in range(8):                                        # round the plaza
    a = TB + 0.2 + k * 2 * math.pi / 8 + srnd.uniform(-0.1, 0.1)
    x, y = PX + cos(a) * (PLAZA_R - 1.6), PY + sin(a) * (PLAZA_R - 1.6)
    if street_dist(x, y)[0] > 4.0:
        (put("bin_barrel", x, y, srnd.uniform(0, 360)) if k % 2 else [scooter(x + cos(a + 1.57) * q * 0.95, y + sin(a + 1.57) * q * 0.95, deg(a) + 180 + srnd.uniform(-10, 10)) for q in range(3)])
for k in range(40):                                       # a few more stalls, so that the square is a market
    if sum(1 for p_ in props if p_["m"] == "vendor" and math.dist((p_["x"], p_["y"]), (PX, PY)) < PLAZA_R) >= 6:
        break
    a, r = srnd.uniform(0, 6.28), srnd.uniform(9, PLAZA_R - 5)
    x, y = PX + cos(a) * r, PY + sin(a) * r
    if not hit(rect(x, y, 0, (-2.0, -2.0, 2.0, 2.0))):
        stall(x, y, deg(a) + srnd.choice((0, 180)) + srnd.uniform(-20, 20))
print("scooters", n_sc)

# ------------------------------------------------------------------ farmland: plots side by side, with tracks between the blocks ---
fields, tracks = [], []
FYAW = deg(math.atan2(U[1], U[0]))
BU, BV = 88.0, 66.0
KINDS = ["cane", "banana", "garden", "soil", "coco", "grass", "banana", "soil", "garden", "cane", "grass"]
frnd = random.Random(77)


def usable(x, y, m=6.0):
    d, i = street_dist(x, y)
    return d > streets[i]["half"] + m and H(x, y) > 2.6


rw = meta["runway"]
for iu in range(-4, 4):
    for iv in range(3, 7):
        if frnd.random() < 0.16:                          # pasture
            continue
        u0, v0 = iu * BU + 18, iv * BV - 8
        cx, cy = uv(u0 + BU / 2, v0 + BV / 2)
        n = frnd.choice([2, 2, 3, 3, 4])
        cuts = sorted(frnd.uniform(0.75, 1.25) for _ in range(n))
        frnd.shuffle(cuts)
        tot, v = sum(cuts), v0 + 2.2
        got = 0
        for q in cuts:
            dv = q / tot * (BV - 4.4)
            a0, a1 = u0 + 2.2, u0 + BU - 2.2
            parts = [(a0, a1)] if frnd.random() < 0.55 else [(a0, (a0 + a1) / 2 - 0.6 + frnd.uniform(-12, 12))]
            if len(parts) == 1 and parts[0][1] < a1 - 5:
                parts.append((parts[0][1] + 1.2, a1))
            for b0, b1 in parts:
                w, d = b1 - b0, dv - 1.4
                mid = uv((b0 + b1) / 2, v + dv / 2)
                P = [uv(b0 + w * i, v + 0.7 + d * j) for i in (0, 0.25, 0.5, 0.75, 1) for j in (0, 0.5, 1)]
                hs = [H(*p) for p in P]
                kind = frnd.choice(KINDS)
                if not all(usable(*p) for p in P) or max(hs) - min(hs) > 7.5 or math.dist(mid, (PX, PY)) > 560:
                    continue
                R = rect(mid[0], mid[1], FYAW, (-w / 2 - 1, -d / 2 - 1, w / 2 + 1, d / 2 + 1))
                if any(overlap(R, Q) for Q in solids) or any(overlap(R, rect(*l_, 0, (-6, -6, 6, 6))) for l_ in [(-2330 + d_[0] * t, -1060 + d_[1] * t) for t in (0, 20, 40)]):
                    continue
                got += 1
                fields.append({"x": round(mid[0], 1), "y": round(mid[1], 1), "sx": round(w, 1), "sy": round(d, 1), "yaw": round(FYAW, 1), "crop": kind})
            v += dv
        if got:
            tracks.append([uv(u0, v0 + t) for t in np.arange(0, BV + 0.1, BV / 6)])
            tracks.append([uv(u0 + t, v0) for t in np.arange(0, BU + 0.1, BU / 8)])
tracks = [[p for p in t if H(*p) > 2.0] for t in tracks]
tracks = [t for t in tracks if len(t) > 1]
for st in streets:                                        # the lanes go on to the next farm track
    e = st["pts"][-1]
    ends = [p for t in tracks for p in t]
    if ends and "fade" not in st and st is not streets[0] and st is not streets[1] and st is not streets[2]:
        q = min(ends, key=lambda p: math.dist(p, e))
        if 3 < math.dist(q, e) < 90:
            tracks.append([e, q])
ends = [p for t in tracks for p in t]
q = min(ends, key=lambda p: math.dist(p, streets[MAIN]["pts"][0]))
tracks.append([streets[MAIN]["pts"][0], q])
area = {}
for f in fields:
    area[f["crop"]] = area.get(f["crop"], 0) + f["sx"] * f["sy"]
print("fields", len(fields), {k: int(v) for k, v in area.items()}, "m2; tracks", len(tracks))
belt = [b for b in lay["palm_belt"] if street_dist(b[0], b[1])[0] > 6 and not hit(rect(b[0], b[1], 0, (-3.5, -3.5, 3.5, 3.5))) and math.dist(b[:2], (PX, PY)) > PLAZA_R + 6]


# ------------------------------------------------------------------ ground maps ---
def sdf(lines, size, frame, scale):
    """distance in metres to polylines [(points, half width)], minus what the half width differs from 2.5 m"""
    best = np.full((size[1], size[0]), 99.0, np.float32)
    for half in sorted({h for _, h in lines}):
        im = Image.new("L", size, 255)
        d = ImageDraw.Draw(im)
        for pts_, h_ in lines:
            if h_ == half:
                d.line([frame(*p) for p in pts_], fill=0, width=1)
        best = np.minimum(best, ndimage.distance_transform_edt(np.asarray(im) > 0).astype(np.float32) * scale + (2.5 - half))
    return best


def save(name, r, g, b, a):
    ch = [np.clip(r / 8.0, 0, 1), np.clip(g / 8.0, 0, 1), np.clip(b, 0, 1), np.clip(a, 0, 1)]
    ims = [Image.fromarray((c_ * 255 + 0.5).astype(np.uint8), "L") for c_ in ch]
    Image.merge("RGBA", ims).save(os.path.join(TX, name))


SCALE = SZ / 2048
big = (4096, 4096)
to2 = lambda x, y: ((x - X0) / SZ * 4096, (y - Y0) / SZ * 4096)      # noqa: E731
half_ = lambda a: a.reshape(2048, 2, 2048, 2).mean((1, 3))           # noqa: E731
sand = [(s["pts"], s["half"]) for s in streets if s["kind"] == "sand" and "fade" not in s]
for s in streets:
    if "fade" in s:                                       # narrower and narrower
        P_ = s["pts"]
        sand += [(P_[i:i + 2], 1.7 - 1.7 * max(0, i - 6) / (len(P_) - 7)) for i in range(len(P_) - 1)]
sand += [(t, 1.25) for t in tracks]
R = half_(sdf(sand, big, to2, SCALE / 2))
yy, xx = np.mgrid[0:2048, 0:2048]
gx_, gy_ = X0 + (xx + 0.5) * SCALE, Y0 + (yy + 0.5) * SCALE
R = np.minimum(R, np.maximum(0, np.hypot(gx_ - PX, gy_ - PY) - PLAZA_R + 1.5))
asph = []
for i_, s in enumerate(streets):
    if s["kind"] == "asphalt":
        P_, n_ = s["pts"], 9
        if i_ == MAIN:                                    # out of the village the tar gets narrower and breaks up, the track goes on
            asph += [(P_[i:i + 2], s["half"] * (0.12 + 0.88 * (i + 1) / n_)) for i in range(n_)] + [(P_[n_:], s["half"])]
        else:
            asph.append((P_, s["half"]))
R = np.minimum(R, half_(sdf([(streets[MAIN]["pts"][:14], 2.0)], big, to2, SCALE / 2)))
G = half_(sdf(asph, big, to2, SCALE / 2))

# ---- what fills the plots, with random numbers of its own so that houses, streets and people stay where they are
xr = random.Random(29)
LAND = [q_ for q_ in houses if q_["m"].startswith(("house_", "hut_"))]
n_path = 0
FULL = Image.new("L", (4096, 4096), 0)                    # where something stands or drives, 26 cm per point
fu = ImageDraw.Draw(FULL)
to4 = lambda x, y: ((x - X0) / SZ * 4096, (y - Y0) / SZ * 4096)      # noqa: E731
for P_ in solids:
    fu.polygon([to4(*p) for p in P_], fill=255)
for f_ in fences:
    fu.line([to4(*f_["a"][:2]), to4(*f_["b"][:2])], fill=255, width=3)
for f in fields:
    fu.polygon([to4(*p) for p in rect(f["x"], f["y"], f["yaw"], (-f["sx"] / 2, -f["sy"] / 2, f["sx"] / 2, f["sy"] / 2))], fill=255)
for s__ in streets:
    fu.line([to4(*p) for p in s__["pts"]], fill=255, width=int((2 * s__["half"] + 1.2) / SZ * 4096), joint="curve")
for q_ in CAMS:
    fu.ellipse([v_ + o_ for v_, o_ in zip(to4(*q_) * 2, (-42, -42, 42, 42))], fill=255)


def full(x, y):
    u_, v_ = to4(x, y)
    return not (0 <= u_ < 4096 and 0 <= v_ < 4096) or FULL.getpixel((int(u_), int(v_))) > 0


def occupy(P_):
    solids.append(P_)
    fu.polygon([to4(*p) for p in P_], fill=255)


for i_, h in enumerate(LAND):                             # footpaths from back yard to back yard, where no fence is in the way
    c_, s_ = cos(rad(h["yaw"])), sin(rad(h["yaw"]))
    b_ = footprint(h["m"])[0] - 1.8
    p_ = (h["x"] + b_ * c_, h["y"] + b_ * s_)
    for o_ in sorted(LAND[:i_], key=lambda q_: math.dist((q_["x"], q_["y"]), (h["x"], h["y"])))[:3]:
        c2, s2 = cos(rad(o_["yaw"])), sin(rad(o_["yaw"]))
        b2 = footprint(o_["m"])[0] - 1.8
        q_ = (o_["x"] + b2 * c2, o_["y"] + b2 * s2)
        L_ = math.dist(p_, q_)
        if not 6 < L_ < 38:
            continue
        bend = xr.uniform(-0.16, 0.16) * L_
        way_ = [(p_[0] + (q_[0] - p_[0]) * t_ - (q_[1] - p_[1]) / L_ * bend * 4 * t_ * (1 - t_), p_[1] + (q_[1] - p_[1]) * t_ + (q_[0] - p_[0]) / L_ * bend * 4 * t_ * (1 - t_)) for t_ in np.linspace(0, 1, int(L_ / 0.6) + 2)]
        if any(full(*w_) for w_ in way_[4:-4]):
            continue
        dr.line([to(*w_) for w_ in way_], fill=228, width=2, joint="curve")
        n_path += 1
n_bed = n_shed = n_line = n_tree = 0
for yd in yards:
    at, front, back, wid = yd["frame"]
    h = yd["h"]
    c, s = cos(rad(h["yaw"])), sin(rad(h["yaw"]))         # at() reads h, c and s
    if h not in LAND:
        continue
    f0 = footprint(h["m"])[0]
    free_at = lambda a_, b_, u_, v_: not any(full(*at(a_ + i_ * u_, b_ + j_ * v_)) for i_ in (-1, -0.6, -0.2, 0.2, 0.6, 1) for j_ in (-1, -0.6, -0.2, 0.2, 0.6, 1))      # noqa: E731, B023
    if xr.random() < 0.6:                                 # vegetable beds
        for _ in range(10):
            a_, b_, u_, v_ = xr.uniform(back - 5.0, f0 - 2.0), xr.uniform(-wid, wid), xr.uniform(1.7, 2.8), xr.uniform(1.5, 2.4)
            if free_at(a_, b_, u_, v_) and H(*at(a_, b_)) > 1.6:
                fields.append({"x": round(at(a_, b_)[0], 1), "y": round(at(a_, b_)[1], 1), "sx": round(2 * u_, 1), "sy": round(2 * v_, 1), "yaw": round(h["yaw"] + xr.choice((0, 90)), 1), "crop": "garden"})
                occupy(rect(*at(a_, b_), h["yaw"], (-u_, -v_, u_, v_)))
                n_bed += 1
                break
    if xr.random() < 0.30:
        for _ in range(8):
            a_, b_ = xr.uniform(back - 4.0, f0 - 2.2), xr.uniform(-wid - 1, wid + 1)
            if free_at(a_, b_, 1.6, 2.2) and H(*at(a_, b_)) > 1.3 and put("shed", *at(a_, b_), h["yaw"] + xr.choice((0, 90, 180)) + xr.uniform(-12, 12), cols=[*xr.choice([(0.30, 0.22, 0.14), (0.10, 0.24, 0.24), (0.42, 0.40, 0.34), (0.34, 0.10, 0.07), (0.44, 0.34, 0.14)]), *xr.choice([(0.30, 0.10, 0.06), (0.42, 0.43, 0.42), (0.20, 0.26, 0.24)]), 0.5, 0.5, 0.5], sink=0.02, scale=xr.uniform(0.85, 1.2)):
                occupy(solids.pop())
                n_shed += 1
                break
    if xr.random() < 0.30:
        for _ in range(8):
            a_, b_ = xr.uniform(back, f0 - 1.5), xr.uniform(-wid + 1, wid - 1)
            if free_at(a_, b_, 0.6, 2.6) and put("laundry_line", *at(a_, b_), h["yaw"] + xr.uniform(-20, 20), cols=[*xr.choice([(0.70, 0.69, 0.65), (0.38, 0.50, 0.58), (0.62, 0.40, 0.42)]), *xr.choice(SHIRT), *xr.choice(PANTS)]):
                occupy(solids.pop())
                n_line += 1
                break
    if xr.random() < 0.24:
        for _ in range(8):
            a_, b_ = xr.uniform(back - 6, back + 1), xr.uniform(-wid - 2, wid + 2)
            if free_at(a_, b_, 1.0, 1.0) and H(*at(a_, b_)) > 1.3:
                n_ = xr.choice(("SM_RainTree_A", "SM_RainTree_C", "SM_FlameTree", "SM_Banana_A", "SM_Banana_B", "SM_Palm_A", "SM_Palm_C"))
                x_, y_ = at(a_, b_)
                trees.append([n_, round(x_, 2), round(y_, 2), round(H(x_, y_), 2), round(xr.uniform(0.38, 0.58) if "Tree" in n_ else xr.uniform(0.75, 1.1), 2)])
                occupy(rect(x_, y_, 0, (-0.8, -0.8, 0.8, 0.8)))
                n_tree += 1
                break
n_gap = 0
for _ in range(3000):                                     # gardens in the wide gaps between the rows of houses
    a_, r_ = xr.uniform(0, 6.283), xr.uniform(35, 260)
    x_, y_, u_, v_ = PX + cos(a_) * r_, PY + sin(a_) * r_, xr.uniform(4.5, 8.0), xr.uniform(3.2, 5.5)
    si_ = street_dist(x_, y_)
    if n_gap > 27 or not 9 < si_[0] < 45 or H(x_, y_) < 2.0:
        continue
    w_ = deg(math.atan2(*reversed([q_ - p_ for p_, q_ in zip((x_, y_), min(streets[si_[1]]["pts"], key=lambda p: math.dist(p, (x_, y_))))]))) + xr.uniform(-12, 12)
    P_ = rect(x_, y_, w_, (-u_ - 0.8, -v_ - 0.8, u_ + 0.8, v_ + 0.8))
    if any(full(*q_) for q_ in samples(P_) + samples(rect(x_, y_, w_, (-u_ * 0.6, -v_ * 0.6, u_ * 0.6, v_ * 0.6)))):
        continue
    fields.append({"x": round(x_, 1), "y": round(y_, 1), "sx": round(2 * u_, 1), "sy": round(2 * v_, 1), "yaw": round(w_, 1), "crop": xr.choice(("garden", "garden", "banana", "soil"))})
    occupy(P_)
    n_gap += 1
print("gardens in the gaps", n_gap)
print("in the plots: paths", n_path, "beds", n_bed, "sheds", n_shed, "washing lines", n_line, "trees", n_tree)
Bm = ndimage.gaussian_filter(np.asarray(YARD, np.float32) / 255, 1.6)
near_h = Image.new("L", YARD.size, 0)                     # nobody lives on bare sand: trodden earth all round the houses, more in the middle of the village; the beach stays free
nd_ = ImageDraw.Draw(near_h)
for h in houses:
    if H(h["x"], h["y"]) > 1.9:
        r_ = 17.0 if math.dist((h["x"], h["y"]), (PX, PY)) < 160 else 12.5
        nd_.ellipse([*to(h["x"] - r_, h["y"] - r_), *to(h["x"] + r_, h["y"] + r_)] if to(h["x"] - r_, h["y"] - r_) < to(h["x"] + r_, h["y"] + r_) else [min(to(h["x"] - r_, h["y"] - r_)[0], to(h["x"] + r_, h["y"] + r_)[0]), min(to(h["x"] - r_, h["y"] - r_)[1], to(h["x"] + r_, h["y"] + r_)[1]),
                    max(to(h["x"] - r_, h["y"] - r_)[0], to(h["x"] + r_, h["y"] + r_)[0]), max(to(h["x"] - r_, h["y"] - r_)[1], to(h["x"] + r_, h["y"] + r_)[1])], fill=150)
Bm = np.maximum(Bm, ndimage.gaussian_filter(np.asarray(near_h, np.float32) / 255, 7.0))
F = Image.new("L", (2048, 2048), 0)
fd = ImageDraw.Draw(F)
for f in fields:                                          # no plot is a rectangle: corners drawn in (u, v of the four corners, in halves of the size)
    if f["crop"] != "grass":
        k_ = (0.03, 0.17) if min(f["sx"], f["sy"]) > 9 else (0.02, 0.10)
        f["q"] = [[round(u_ * (1 - xr.uniform(*k_)), 3), round(v_ * (1 - xr.uniform(*k_)), 3)] for u_, v_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def in_plot(f, u, v):
    """(-1..1, -1..1) of the rectangle -> the drawn-in plot"""
    a, b = (u + 1) / 2, (v + 1) / 2
    q = f["q"]
    return [(q[0][i] * (1 - a) + q[1][i] * a) * (1 - b) + (q[3][i] * (1 - a) + q[2][i] * a) * b for i in (0, 1)]


for f in fields:
    if f["crop"] not in ("grass", "coco"):
        bx_, by_ = f["sx"] / 2, f["sy"] / 2
        rim_ = [(q_[0] * bx_, q_[1] * by_) for q_ in (in_plot(f, u_, v_) for u_, v_ in [(-1 + t_ / 6, -1) for t_ in range(12)] + [(1, -1 + t_ / 6) for t_ in range(12)] + [(1 - t_ / 6, 1) for t_ in range(12)] + [(-1, 1 - t_ / 6) for t_ in range(12)])]
        j_ = min(0.9, by_ * 0.12)                         # nobody ploughs along a ruler, and not every plot was turned this year
        c_, s_ = cos(rad(f["yaw"])), sin(rad(f["yaw"]))
        rim_ = [(u_ * 0.985 + xr.uniform(-j_, j_), v_ * 0.97 + xr.uniform(-j_, j_)) for u_, v_ in rim_]
        fd.polygon([to(f["x"] + u_ * c_ - v_ * s_, f["y"] + u_ * s_ + v_ * c_) for u_, v_ in rim_], fill=xr.choice((255, 255, 235, 190, 165)))
A = ndimage.gaussian_filter(np.asarray(F, np.float32) / 255, 1.8)
A = np.where(A > 0.45, A, 0.0)                            # low values mean dirt at a wall: a slow slope drew a ring round every plot
foot = Image.new("L", big, 255)                            # what gathers at walls, fences, hedges and posts: in the low values of the field channel
ft = ImageDraw.Draw(foot)
for h in houses:
    q_ = kit[h["m"]].get("foot")
    ft.polygon([to2(*p) for p in rect(h["x"], h["y"], h["yaw"], tuple(q_) if q_ else footprint(h["m"]))], fill=0)
for f_ in fences:
    ft.line([to2(*f_["a"][:2]), to2(*f_["b"][:2])], fill=0, width=1)
for l_ in hedges:
    ft.line([to2(*l_[:2]), to2(*l_[2:])], fill=0, width=3)
for q_ in props:
    if q_["m"] in ("shed", "annex", "water_tank", "bin_barrel", "crate_stack", "trestles"):
        ft.polygon([to2(*p) for p in rect(q_["x"], q_["y"], q_["yaw"], footprint(q_["m"]))], fill=0)
for q_ in poles:
    ft.ellipse([v_ + o_ for v_, o_ in zip(to2(q_["x"], q_["y"]) * 2, (-1, -1, 1, 1))], fill=0)
Df = half_(ndimage.distance_transform_edt(np.asarray(foot) > 0).astype(np.float32) * SCALE / 2)
A = np.maximum(A, 0.32 * np.exp(-(Df / 1.15) ** 1.5) * (A < 0.05))
save("T_GroundVillage.png", R, G, Bm, A)

# airfield: gravel round the buildings, the access road with a car park, worn grass; and the shoulders of the runway
hd = rad(rw["heading_deg"])
FW, RT = (cos(hd), sin(hd)), (-sin(hd), cos(hd))
rp = lambda a, l: (rw["center"][0] + FW[0] * a + RT[0] * l, rw["center"][1] + FW[1] * a + RT[1] * l)      # noqa: E731
AS, AN = 560.0, 2048                                      # frame: along -590 .. -30, lateral -400 .. 160 would waste half: use its own origin
AO = (-610.0, -430.0)                                     # along, lateral of the first texel
al = AO[0] + (xx + 0.5) * AS / AN
la = AO[1] + (yy + 0.5) * AS / AN


def box(a0, a1, l0, l1, r=3.0):
    qx, qy = np.abs(al - (a0 + a1) / 2) - (a1 - a0) / 2 + r, np.abs(la - (l0 + l1) / 2) - (l1 - l0) / 2 + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r


grav = np.minimum.reduce([box(-457, -203, -108, -40.5), box(-312, -288, -44, -14), box(-488, -468, -128, -104),          # apron, taxiway, tower
                          box(-398, -362, -138, -104), box(-420, -340, -170, -142), box(-342, -314, -160, -100),         # terminal with car park, fuel station and way in
                          box(-277, -247, -157, -104), box(-233, -211, -147, -104), box(-206, -193, -149, -136), box(-344, -206, -153, -146)])     # hangars, containers, service lane
wob = sum(ndimage.zoom(np.random.default_rng(s_).uniform(-1, 1, (n_, n_)).astype(np.float32), AN / n_, order=3)[:AN, :AN] * w_ for s_, n_, w_ in ((3, 32, 4.5), (4, 128, 1.6)))
Ra = np.maximum(0, grav + 2.4 + 3.2 * np.clip((la + 104) / 6, 0, 1) + wob * np.clip((np.abs(la + 90) - 30) / 25, 0.16, 0.8))      # no ruler-straight edges in the grass
road = [(-326, -147), (-326, -178), (-331, -205), (-345, -236), (-368, -268), (-396, -300), (-420, -335), (-436, -372), (-446, -425)]
fr = lambda a, l: ((a - AO[0]) / AS * AN, (l - AO[1]) / AS * AN)      # noqa: E731
Ga = sdf([(smooth(resample(road, 6), 1.5), 2.6)], (AN, AN), fr, AS / AN)
W = Image.new("L", (AN, AN), 0)
wd = ImageDraw.Draw(W)
for pts_ in ([(-326, -150), (-380, -146), (-478, -134)], [(-478, -112), (-455, -100)]):
    wd.line([fr(*p) for p in pts_], fill=235, width=9, joint="curve")
Ba = ndimage.gaussian_filter(np.asarray(W, np.float32) / 255, 3.0)
W2 = Image.new("L", (AN, AN), 0)
wd = ImageDraw.Draw(W2)


def wheels(pts, gauge=0.85, width=3):
    """two worn lines of a vehicle that always drives there"""
    pts = smooth(resample(pts, 5), 1.2)
    for s_ in (-1, 1):
        o_ = []
        for i_ in range(len(pts)):
            (nx_, ny_), _ = normal(pts, i_)
            o_.append(fr(pts[i_][0] + nx_ * gauge * s_, pts[i_][1] + ny_ * gauge * s_))
        wd.line(o_, fill=255, width=width, joint="curve")


wheels([(-190, -157.5), (-260, -158), (-330, -157), (-420, -158), (-505, -157), (-513, -148), (-513, -90), (-512, -34), (-530, -27), (-600, -27)])      # round along the fence to the runway strip
wheels([(-186, -157), (-186, -110), (-187, -40), (-170, -28), (-60, -28)])
wheels([(-238.6, -122), (-238.8, -112), (-238.0, -104)], 1.25, 4)
Ba = np.maximum(Ba, ndimage.gaussian_filter(np.asarray(W2, np.float32) / 255, 1.3) * np.clip(0.50 + 0.10 * wob, 0.12, 0.72))      # it comes and goes in the grass
ditch = Image.new("L", (AN, AN), 255)
wd = ImageDraw.Draw(ditch)
for pts_ in ([(-600, -169), (-520, -168.5), (-430, -169.5), (-334, -168.5)], [(-318, -168.5), (-240, -169.5), (-175, -168.5), (-172, -120), (-173, -60), (-160, -44), (-60, -43)], [(-600, 41), (-480, 43), (-330, 41.5), (-200, 43), (-55, 42)]):
    wd.line([fr(*p) for p in smooth(resample(pts_, 6), 1.5)], fill=0, width=3)
Dd = ndimage.distance_transform_edt(np.asarray(ditch) > 0).astype(np.float32) * AS / AN
halls = Image.new("L", (AN, AN), 255)
wd = ImageDraw.Draw(halls)
for a0_, a1_, l0_, l1_ in ((-273, -251, -153, -131), (-229.5, -214.5, -143, -130), (-389.5, -370.5, -129, -119), (-203, -197, -147, -139)):
    wd.rectangle([*fr(a0_, l0_), *fr(a1_, l1_)], fill=0)
Dh = ndimage.distance_transform_edt(np.asarray(halls) > 0).astype(np.float32) * AS / AN
Aa = 0.32 * np.maximum(np.exp(-(Dd / 1.5) ** 2), np.exp(-(Dh / 1.2) ** 1.5))
save("T_GroundAirfield.png", Ra, Ga, Ba, Aa)
RS = (1420.0, 88.75)                                      # runway map 2048 x 128
xx, yy = np.meshgrid((np.arange(2048) + 0.5) / 2048 * RS[0] - RS[0] / 2, (np.arange(128) + 0.5) / 128 * RS[1] - RS[1] / 2)
dx, dy = np.abs(xx) - rw["length"] / 2, np.abs(yy) - rw["width"] / 2
d = np.hypot(np.maximum(dx * 0.10, 0), np.maximum(dy, 0))              # shoulders of ~2 m, 20 m of gravel at the ends
Rr = np.maximum(0, d + 1.5)
Br = np.clip(1.15 - np.maximum(dy, 0) / 6.0, 0, 1) * np.clip(1.1 - np.maximum(dx, 0) / 40, 0, 1) * 0.62
save("T_GroundRunway.png", Rr, np.full_like(Rr, 99), Br, np.zeros_like(Rr))

# sizes and roofs differ (never larger than planned), but not where a room was built on
with_annex = [(q_["x"], q_["y"]) for q_ in props if q_["m"] == "annex"]
for h in houses:
    if not h["m"].startswith(("house_", "hut_")) or any(math.dist((h["x"], h["y"]), q_) < 7.5 for q_ in with_annex):
        continue
    h["s"] = [round(xr.uniform(0.92, 1.0), 3), round(xr.uniform(0.86, 1.0), 3), round(xr.uniform(0.94, 1.08), 3)]
for h in houses:
    if h["m"] in ("house_small", "house_cottage", "house_two") and xr.random() < 0.45:
        h["m"] += "_b"

# no clones: the same figure as far from its twin as possible, tops unlike those of the neighbours, more white, blue, green and grey
def outfit(m_):
    """name of a figure without its pose: head turned, hands on a table, reaching"""
    return m_[:-2] if m_[-2:] in ("_l", "_r", "_p", "_t") else m_


APART = 40.0                                              # the same clothes are never seen twice within this distance
KINS = (("person_stand", "person_woman", "person_talk", "person_talk_b", "person_talk_c", "person_shopper", "person_stand_b", "person_woman_b", "person_shopper_b"), ("person_walk", "person_carry", "person_carry_b", "person_porter", "person_shopper"), ("person_sit", "person_sit_b", "person_sit_c"))
TOPS = [(0.62, 0.61, 0.56)] * 3 + [(0.06, 0.17, 0.33), (0.20, 0.36, 0.44), (0.30, 0.42, 0.52), (0.09, 0.27, 0.16), (0.24, 0.36, 0.22), (0.30, 0.30, 0.29), (0.10, 0.10, 0.11)] * 2 + [(0.42, 0.07, 0.05), (0.60, 0.42, 0.08), (0.50, 0.22, 0.26), (0.50, 0.25, 0.06)]
rp_ = random.Random(12)
done_ = []
people.sort(key=lambda q: not q["m"].endswith("_p"))      # who reaches to the carts first, the others choose around them
for q in people:
    kin = next((k_ for k_ in KINS if q["m"] in k_), None)
    near_ = [o for o in done_ if abs(o["x"] - q["x"]) < APART and abs(o["y"] - q["y"]) < APART]
    twin = lambda m_: min((math.dist((o["x"], o["y"]), (q["x"], q["y"])) for o in near_ if outfit(o["m"]) == m_), default=99.0)      # noqa: E731, B023
    if kin and twin(q["m"]) < APART:
        q["m"] = max(kin, key=lambda m_: min(twin(m_), APART) + rp_.random() * 0.5)
    by = [o["c"][3:6] for o in near_ if math.dist((o["x"], o["y"]), (q["x"], q["y"])) < 7]
    if any(o["m"] == "person_child" and math.dist((o["x"], o["y"]), (q["x"], q["y"])) < 6 for o in people):
        warm = TOPS[-4:]
    else:
        warm = []
    pick = [t_ for t_ in (rp_.choice(TOPS) for _ in range(12)) if t_ not in warm] or [TOPS[0]]
    q["c"][3:6] = max(pick, key=lambda t_: min((sum(abs(u_ - v_) for u_, v_ in zip(t_, b_)) for b_ in by), default=1.0))
    done_.append(q)
# who has a twin near by or stands in a fence goes home
gone = []
for q in people[::-1]:
    if q["m"] == "person_lean" or q["m"].startswith("person_sit") and any(math.dist((o["x"], o["y"]), (q["x"], q["y"])) < 1.0 for o in props if o["m"] == "domino_table"):
        continue
    if at_fence(q["x"], q["y"], 0.8) or any(o is not q and outfit(o["m"]) == outfit(q["m"]) and not any(o is g_ for g_ in gone) and math.dist((o["x"], o["y"]), (q["x"], q["y"])) < APART for o in people):
        gone.append(q)
people[:] = [q for q in people if not any(q is g_ for g_ in gone)]
# three men who tell something: the same one never twice within 60 m; where all three are near, somebody else stands there
talk_ = [q for q in people if q["m"].startswith("person_talk")]
set_ = []
for q in talk_:
    far = lambda m_, pool: min((math.dist((o["x"], o["y"]), (q["x"], q["y"])) for o in pool if outfit(o["m"]) == m_), default=999.0)      # noqa: E731, B023
    best = max(("person_talk", "person_talk_b", "person_talk_c"), key=lambda m_: (min(far(m_, set_), 150.0), -sum(o["m"] == m_ for o in set_)))
    if far(best, set_) < 60:
        others = [o for o in people if o is not q]
        best = max(("person_stand", "person_woman", "person_shopper", "person_stand_b", "person_woman_b", "person_shopper_b"), key=lambda m_: far(m_, others))
        if far(best, others) < APART:
            gone.append(q)
            continue
    q["m"] = best
    set_.append(q)
people[:] = [q for q in people if not any(q is g_ for g_ in gone)]
kept = []
for q in people:                                          # the last word: also those who got other clothes above
    if q["m"].startswith("person_sit") or not any(outfit(o["m"]) == outfit(q["m"]) and math.dist((o["x"], o["y"]), (q["x"], q["y"])) < APART for o in kept):
        kept.append(q)
people[:] = kept
# heads to the partner: whoever listens looks at the one who tells something, he at the nearest
for q in people:
    if q["m"].startswith("person_sit") and any(math.dist((o["x"], o["y"]), (q["x"], q["y"])) < 1.0 for o in props if o["m"] == "domino_table"):
        q["m"] += "_t"
        continue
    if q["m"] not in ("person_stand", "person_stand_b", "person_woman", "person_talk", "person_talk_b", "person_talk_c", "person_shopper", "person_woman_b", "person_shopper_b"):
        continue
    near_ = sorted((math.dist((o["x"], o["y"]), (q["x"], q["y"])), i_) for i_, o in enumerate(people) if o is not q and abs(o["x"] - q["x"]) < 2.7 and abs(o["y"] - q["y"]) < 2.7)
    near_ = [(d__, people[i_]) for d__, i_ in near_ if d__ < 2.7]
    if not near_:
        continue
    o = near_[0][1] if q["m"].startswith("person_talk") else next((o for _, o in near_ if o["m"].startswith("person_talk")), near_[0][1])
    turn = (deg(math.atan2(o["y"] - q["y"], o["x"] - q["x"])) - q["yaw"] + 180) % 360 - 180      # + = to his right
    side = "_r" if turn > 25 else "_l" if turn < -25 else ""
    q["yaw"] = round((q["yaw"] + turn - {"_r": 40, "_l": -40, "": 0}[side]) % 360, 1)      # the heads look exactly 40 degrees aside (people_figures.py) or straight on: eye to eye
    q["m"] += side
# nothing of the street life stands in a person
def in_person(p_):
    F_, c_, s_ = footprint(p_["m"]), cos(rad(p_["yaw"])), sin(rad(p_["yaw"]))
    for q in people:
        dx, dy = q["x"] - p_["x"], q["y"] - p_["y"]
        if abs(dx) < 6 and abs(dy) < 6:
            a_, b_ = dx * c_ + dy * s_, dy * c_ - dx * s_
            if F_[0] - 0.4 < a_ < F_[2] + 0.4 and F_[1] - 0.4 < b_ < F_[3] + 0.4:
                return True
    return False


n_ = len(props)
props[street_from:] = [p_ for p_ in props[street_from:] if p_["m"] not in ("scooter", "car", "pickup", "bin_barrel", "bench", "crate_stack") or not in_person(p_)]
print("street life in the way of people, taken away:", n_ - len(props))
from collections import Counter      # noqa: E402
print("went home", len(gone))
pairs = sum(1 for i_, q in enumerate(people) for o in people[:i_] if outfit(o["m"]) == outfit(q["m"]) and not q["m"].startswith("person_sit") and math.dist((o["x"], o["y"]), (q["x"], q["y"])) < APART)
print("people", dict(Counter(q["m"] for q in people)), "twins nearer than 40 m:", pairs)

plan = {"yards": yard_shapes, "plaza": [PX, PY, PLAZA_R], "to_bay_deg": lay["to_bay_deg"], "streets": [{"pts": [[round(a, 1), round(b, 1)] for a, b in s["pts"]], "kind": s["kind"], "half": s["half"]} for s in streets],
        "tracks": [[[round(float(a), 1), round(float(b), 1)] for a, b in t] for t in tracks], "houses": houses, "props": props, "fences": fences, "people": people, "poles": poles, "wires": wires, "kerbs": kerbs,
        "trees": trees, "hedges": hedges, "lanes": [[[round(float(a), 1), round(float(b), 1)] for a, b in l_] for l_ in LANES], "fields": fields, "palm_belt": belt, "access_road": [[round(v, 1) for v in rp(*p)] for p in road],
        "maps": {"village": {"x": X0, "y": Y0, "size": SZ}, "airfield": {"along": AO[0], "lat": AO[1], "size": AS}, "runway": {"size": RS}}}
json.dump(plan, open(os.path.join(OUT, "village_plan.json"), "w"))
print("fences", len(fences), "props", len(props), "people", len(people), "poles", len(poles), "wires", len(wires), "kerbs", len(kerbs), "palms", len(belt), "of", len(lay["palm_belt"]))

if "--picture" in sys.argv:
    K = 2048
    base = np.zeros((K, K, 3), np.float32) + np.array([88, 120, 60])
    hh = ndimage.map_coordinates(HM, [(gx_ + HALF) / SP, (gy_ + HALF) / SP], order=1)
    base[hh < 0.1] = (60, 130, 160)
    base[(hh >= 0.1) & (hh < 1.8)] = (215, 200, 160)
    base = np.where((A > 0.5)[..., None], (110, 80, 50), base)
    base = np.where((Bm > 0.4)[..., None], (150, 125, 90), base)
    base = np.where((R < 2.5)[..., None], (200, 180, 140), base)
    base = np.where((G < 2.5)[..., None], (95, 95, 95), base)
    im = Image.fromarray(base.astype(np.uint8))
    d = ImageDraw.Draw(im)
    for h in houses:
        d.polygon([to(*p) for p in rect(h["x"], h["y"], h["yaw"], footprint(h["m"]))], fill=tuple(int(255 * v ** 0.45) for v in (h["c"] or (0.5,) * 6)[3:6]), outline=(0, 0, 0))
    for f in fences:
        d.line([to(*f["a"][:2]), to(*f["b"][:2])], fill=(255, 255, 255) if f["m"] != "fence" else (90, 60, 30), width=1)
    for f in fields:
        d.text(to(f["x"], f["y"]), f["crop"], fill=(255, 255, 255))
    for p in props:
        q = to(p["x"], p["y"])
        d.ellipse([q[0] - 2, q[1] - 2, q[0] + 2, q[1] + 2], fill=(255, 220, 0))
    for p in people:
        q = to(p["x"], p["y"])
        d.ellipse([q[0] - 1, q[1] - 1, q[0] + 1, q[1] + 1], fill=(255, 0, 0))
    for p in poles:
        q = to(p["x"], p["y"])
        d.rectangle([q[0] - 2, q[1] - 2, q[0] + 2, q[1] + 2], fill=(0, 0, 255))
    for b in belt:
        q = to(*b[:2])
        d.ellipse([q[0] - 3, q[1] - 3, q[0] + 3, q[1] + 3], outline=(0, 90, 0))
    for l in open(os.path.join(HERE, "shots", "review", "06_village.txt")):
        if l[0] != "#" and l.strip():
            q = l.split(",")
            a = to(float(q[1]), float(q[2]))
            d.line([a, (a[0] + 60 * cos(rad(float(q[4]))), a[1] + 60 * sin(rad(float(q[4]))))], fill=(255, 0, 255), width=3)
    im.transpose(Image.ROTATE_90).save(sys.argv[sys.argv.index("--picture") + 1], quality=92)
