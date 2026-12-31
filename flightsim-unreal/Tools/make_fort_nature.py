"""Plants and rocks of the military island -> Tools/out/fort_nature.json, placed by Content/Python/fort_nature.py (ssf.py fort nature).

Reads what Tools/make_fort.py wrote (heights, fields, ground maps) and Tools/out/fort_life.json (lanes and loops of the vehicles). Everything keeps
clear of pads, launchers, roads, lanes, runway with its safety strip and approach, taxiway and the openings.
One layer = one mesh: {"mesh": name in Vegetation/Plants or scan "name:look", "cull": m, "shadow", "collide", "far": 1 = also on Niedrig,
"at": [[x, y, z, axis Y, axis Z, scale x, y, z], ...]} in world metres.
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
M = json.load(open(os.path.join(OUT, "fort_meta.json"), encoding="utf-8"))
F = {k: v.T for k, v in np.load(os.path.join(OUT, "fort_fields.npz")).items()}          # there [x, y], here rows = y
N, SP = M["size"], M["spacing_m"]
CX, CY = M["centre"]
X0, Y0 = (v / 100 for v in M["landscape_location_cm"][:2])
h = F["h"]                                            # rows = y
R = np.random.default_rng(44)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def at(a, x, y):
    return nd.map_coordinates(a, [(np.asarray(y) - Y0) / SP, (np.asarray(x) - X0) / SP], order=1, mode="nearest")


def picture(name):
    return [np.asarray(c.resize((N, N), Image.BILINEAR), np.float32) / 255 for c in Image.open(os.path.join(OUT, "textures", name + ".png")).split()]


def noise(cell_m, seed):
    rng = np.random.default_rng(seed)
    g = nd.gaussian_filter(rng.standard_normal((N // 4 + 2,) * 2), cell_m / SP / 4)
    g = nd.zoom(g / g.std(), 4, order=1)[:N, :N]
    return g


OPEN, WOOD, SAND = picture("T_FortCover")[:3]          # alpha: Tools/fort_grass.py
LAVA = picture("T_FortMasks")[3]
gy, gx = np.gradient(nd.gaussian_filter(h, 0.8), SP)
SLOPE = np.degrees(np.arctan(np.hypot(gx, gy)))
gyw, gxw = np.gradient(nd.gaussian_filter(h, 2.2), SP)
SLOPEW = np.degrees(np.arctan(np.hypot(gxw, gyw)))
yy, xx = np.mgrid[0:N, 0:N] * SP
xx, yy = xx + X0, yy + Y0

# ---- free ground: distance (m) to the nearest thing that must stay free
mask = np.zeros((N, N), bool)
for p in M["pads"].values():
    mask |= (np.abs(xx - p["pos"][0]) < p["size"][0] / 2) & (np.abs(yy - p["pos"][1]) < p["size"][1] / 2)
for q in M["launchers"]:
    mask |= np.hypot(xx - q["pos"][0], yy - q["pos"][1]) < q["radius"]
for o in M["openings"].values():
    mask |= np.hypot(xx - o["pos"][0], yy - o["pos"][1]) < 26
lines = [np.asarray(r)[:, :2] for r in M["roads"].values()]
f = os.path.join(OUT, "fort_life.json")
if os.path.exists(f):
    lines += [np.asarray(v, float)[:, :2] + (CX, CY) for v in json.load(open(f, encoding="utf-8"))["lines"].values() if len(v) > 1]
sys.path.insert(0, HERE)
import fort_buildings_places as places  # noqa: E402
import fort_rooms  # noqa: E402
for _, px, py, yaw, a, b, _n in places.HOUSES:
    a, b = (b, a) if yaw % 180 == 90 else (a, b)
    mask |= (np.abs(xx - CX - px) < a + 1.5) & (np.abs(yy - CY - py) < b + 1.5)
for q in [v[1:3] for v in places.PROPS] + [v[1:3] for v in places.TREES] + [v[:2] for v in places.STONES]:
    mask |= np.hypot(xx - CX - q[0], yy - CY - q[1]) < 2.6
f = os.path.join(OUT, "fort_side_roads.json")
if os.path.exists(f):
    lines += [np.asarray(v, float)[:, :2] + (CX, CY) for v in json.load(open(f, encoding="utf-8"))["lines"].values() if len(v) > 1]
mask |= (np.abs(xx - CX + 807.5) < 32) & (np.abs(yy - CY - 737.5) < 112)               # taxiway to the shelters
lines.append(np.array([(-900, 740), (-790, 740)], float) + (CX, CY))
lines.append(np.array([(-900, 250), (-845, 250), (-790, 330)], float) + (CX, CY))
road = np.zeros((N, N), bool)
for q in lines:
    for a, b in zip(q[:-1], q[1:]):
        k = np.linspace(0, 1, int(np.hypot(*(b - a)) / 1.2) + 2)[:, None]
        p = a + (b - a) * k
        road[np.clip(((p[:, 1] - Y0) / SP + .5).astype(int), 0, N - 1), np.clip(((p[:, 0] - X0) / SP + .5).astype(int), 0, N - 1)] = True
FREE = nd.distance_transform_edt(~mask) * SP
ROAD = nd.distance_transform_edt(~road) * SP
TAXI = np.hypot(np.clip(np.abs(xx - (CX - 820)) - 50, 0, None), np.clip(np.abs(yy - (CY + 290)) - 60, 0, None))
rw = M["runway"]
ALONG, SIDE = np.abs(yy - rw["centre"][1]) - rw["length"] / 2, np.abs(xx - rw["centre"][0])          # runs along y
STRIP = np.maximum(ALONG - 120, SIDE - 65)                                                            # > 0 outside the strip
FUNNEL = np.where((ALONG > 0) & (SIDE < 80 + ALONG * 0.15), rw["elevation"] + np.maximum(ALONG - 60, 0) / 25, 1e6)      # nothing taller than this


def points(step, seed):
    r = np.random.default_rng(seed)
    n = int((N - 1) * SP / step)
    i, j = np.meshgrid(np.arange(n), np.arange(n))
    x = X0 + (i.ravel() + r.random(n * n)) * step
    y = Y0 + (j.ravel() + r.random(n * n)) * step
    return x, y, r


layers = {}
NEARSTEEP = nd.maximum_filter(SLOPEW, 5)          # no tree on a ledge in the middle of a wall


def axes(nrm, r, yaw=None, tilt=0.0):
    """axis Y and Z: Z = nrm plus a random tilt (degrees), turned by yaw"""
    k = len(nrm)
    a = r.random(k) * 2 * np.pi
    t = np.tan(np.radians(tilt)) * r.random(k)
    z = nrm + np.c_[np.cos(a) * t, np.sin(a) * t, np.zeros(k)]
    z /= np.linalg.norm(z, axis=1)[:, None]
    w = r.random(k) * 2 * np.pi if yaw is None else yaw
    y = np.c_[np.cos(w), np.sin(w), np.zeros(k)]
    y -= z * (y * z).sum(1)[:, None]
    return y / np.linalg.norm(y, axis=1)[:, None], z


def normals(x, y, a=None, b=None):
    g = np.c_[-at(gx if a is None else a, x, y), -at(gy if b is None else b, x, y), np.ones(len(x))]
    return g / np.linalg.norm(g, axis=1)[:, None]


def plant(name, prob, meshes, step, seed, size, tall=0.0, free=6.0, road_m=6.0, slope=40.0, align=0.0, tilt=3.0, sink=0.2, cull=0, shadow=True, far=1, low=0.6, weights=None, shape=None, collide=False):
    x, y, r = points(step, seed)
    p = at(prob, x, y)
    ok = r.random(len(x)) < p
    hh = at(h, x, y)
    ok &= (hh > low) & (at(SLOPE, x, y) < slope) & (at(NEARSTEEP, x, y) < (44 if tall else 90)) & (at(FREE, x, y) > free) & (at(ROAD, x, y) > road_m) & (at(STRIP, x, y) > 0) & (at(TAXI, x, y) > free)
    x, y, hh, p = x[ok], y[ok], hh[ok], p[ok]
    s = size[0] + (size[1] - size[0]) * r.random(len(x)) ** 1.3
    if shape is not None:
        s *= at(shape, x, y)
    if tall:
        ok = hh + tall * s < at(FUNNEL, x, y)
        x, y, hh, s = x[ok], y[ok], hh[ok], s[ok]
    n = normals(x, y) * align + np.array([0, 0, 1.0]) * (1 - align)
    ya, za = axes(n / np.linalg.norm(n, axis=1)[:, None], r, tilt=tilt)
    low_z = np.minimum.reduce([at(h, x + a, y + b) for a, b in ((.5, 0), (-.5, 0), (0, .5), (0, -.5))])
    z = np.minimum(hh, low_z) - sink * np.clip(s, .3, 1)
    which = r.choice(len(meshes), len(x), p=None if weights is None else np.array(weights) / np.sum(weights))
    for k, m in enumerate(meshes):
        q = which == k
        put(m, name, np.c_[x, y, z, ya, za, s, s, s][q], cull, shadow, collide, far)
    print(f"{name:14s} {len(x):6d}")


def put(mesh, group, rows, cull, shadow, collide, far):
    if len(rows):
        L = layers.setdefault((mesh, group), {"mesh": mesh, "group": group, "cull": cull, "shadow": shadow, "collide": collide, "far": far, "at": []})
        L["at"] += np.round(rows, 3).tolist()


dl = F["dl"]          # m from the shore, + on land
wind = 1 - 0.5 * ss(70, 200, h)          # low trees on the ridge
c1, c2, c3 = noise(38, 1), noise(16, 2), noise(120, 3)
wood = ss(0.25, 0.75, WOOD)
RT = ("SM_RainTree_A", "SM_RainTree_B", "SM_RainTree_C")
plant("forest", wood * (0.75 + 0.25 * ss(-.5, .5, c1)), RT, 9.0, 11, (0.45, 0.95), tall=21, free=12, road_m=9, slope=39, weights=(3, 4, 2), sink=0.5, shape=wind)
plant("forest palms", wood * 0.55 * ss(0.5, 1.4, c3) * ss(120, 60, h), ("SM_Palm_B", "SM_Palm_D", "SM_Palm_A"), 9.0, 12, (0.8, 1.15), tall=24, free=12, road_m=9, slope=32, tilt=6, sink=0.4)
coast = ss(6, 16, dl) * ss(120, 55, dl) * ss(1.3, 2.0, h) * ss(13, 7, h) * ss(24, 12, SLOPEW)
plant("beach palms", coast * ss(-0.25, 0.55, c1), ("SM_Palm_A", "SM_Palm_B", "SM_Palm_C", "SM_Palm_D"), 7.5, 13, (0.65, 1.1), tall=24, free=12, road_m=8, slope=24, tilt=11, sink=0.4)
plant("young palms", np.maximum(coast * ss(-0.1, 0.6, c1), wood * .10), ("SM_PalmYoung_A", "SM_PalmYoung_B"), 7.0, 14, (0.45, 1.0), free=8, road_m=6, slope=26, tilt=8, cull=1500, shadow=False)
lone = OPEN * (1 - LAVA) * ss(150, 90, h)
plant("lone trees", lone * 0.55 * ss(0.0, 0.8, c1), ("SM_FlameTree", "SM_RainTree_B"), 42, 15, (0.55, 0.95), tall=17, free=14, road_m=10, slope=22, sink=0.4, weights=(2, 3), shape=wind)
edge = ss(0.05, 0.30, WOOD) * ss(1.0, 0.6, WOOD) + 0.35 * wood
bush = np.clip(edge * 0.8 + lone * 0.42 * ss(0.0, 0.8, c2) * ss(-.3, .6, c1), 0, 1)
# the banks that carry the level places are bare, straight flanks otherwise
bank = ss(12, 18, SLOPEW) * ss(34, 22, FREE) * ss(3, 6, h) * ss(-.6, .5, c2)
bush = np.maximum(bush, bank * .5)
plant("bushes", bush, ("SM_Bush_A", "SM_Bush_B", "SM_Bush_C", "SM_Thicket_A", "SM_Thicket_B"), 6.5, 16, (0.45, 1.25), free=6, road_m=5.5, slope=42, align=.3, tilt=6, sink=.2, cull=1400, shadow=True, weights=(3, 3, 3, 2, 2))
plant("scrub", np.clip(lone * .5 * ss(-.2, .8, c2) + .5 * edge * (WOOD < .75) + LAVA * .30 * ss(290, 160, h), 0, 1) * ss(3, 6, h), ("SM_Scrub_A", "SM_Scrub_B", "SM_Agave"), 7.5, 17, (0.6, 1.4), free=5, road_m=5, slope=46, align=.4, tilt=6, sink=.12, cull=700, shadow=False, weights=(3, 3, 1))
plant("tree ferns", wood * ss(3.0, 5.5, F["flow"]) * .5, ("SM_TreeFern_A", "SM_TreeFern_B"), 6, 18, (.7, 1.2), free=8, road_m=7, slope=40, tilt=6, cull=900, shadow=False)


# ---- rocks
_c4 = noise(26, 9)


def pale(x, y):
    return .12 + .55 * ss(.2, 1.1, at(_c4, x, y)) * (at(h, x, y) > 6)


def rocks(group, prob, kinds, step, seed, size, sink, free=8.0, road_m=6.5, align=.7, tilt=20, cull=0, collide=True, low=-9, shadow=True, far=1, slope=(0, 90), floor=None):
    """kinds: {scan: longest side at scale 1}; size = longest side in m"""
    x, y, r = points(step, seed)
    sl = at(SLOPE, x, y)
    ok = (r.random(len(x)) < at(prob, x, y)) & (at(h, x, y) > low) & (at(FREE, x, y) > free) & (at(ROAD, x, y) > road_m) & (at(STRIP, x, y) > 0) & (at(TAXI, x, y) > free) & (sl >= slope[0]) & (sl < slope[1])
    x, y = x[ok], y[ok]
    s = size[0] + (size[1] - size[0]) * r.random(len(x)) ** 2.4
    n = normals(x, y, gxw, gyw) * align + np.array([0, 0, 1.0]) * (1 - align)
    ya, za = axes(n / np.linalg.norm(n, axis=1)[:, None], r, tilt=tilt)
    names = list(kinds)
    r2 = r.random(len(x))
    which = r.choice(len(names), len(x))
    for k, m0 in enumerate(names):
      for look in ((0, 1) if m0.endswith(":basalt") and "scree" not in m0 else (0,)):          # some flows are paler and overgrown
        m = m0.replace(":basalt", ":talus") if look else m0
        q = (which == k) & ((pale(x, y) > r2) == bool(look)) if ":basalt" in m0 and "scree" not in m0 else which == k
        f = (s / kinds[m0][0])[q]
        base = np.minimum.reduce([at(h, x + a * s * .3, y + b * s * .3) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))])[q]
        if floor is not None:          # stands in deep water at the foot of a cliff: it shows above the sea
            base = np.maximum(base, floor + .24 * s[q])
        z = base - sink * kinds[m0][1] * f
        kx, ky, kz = (f * r.uniform(.85, 1.2, len(f)) for _ in range(3))
        row = np.c_[x[q], y[q], z, ya[q], za[q], kx, ky, kz]
        if floor is not None:          # its underside must not show between two waves: deeper, and left out if too little of it is then to be seen
            v = fort_rooms.shape(m0.split(":")[0]).reshape(-1, 3)
            v = v[::max(1, len(v) // 1500)]
            keep = np.ones(len(row), bool)
            for i, a in enumerate(row):
                w = (v * a[9:]) @ np.array([np.cross(a[3:6], a[6:9]), a[3:6], a[6:9]]) + a[:3]
                if (w[:, 2] - at(h, w[:, 0], w[:, 1])).min() > .2 and w[:, 2].min() > -.8:
                    a[2] -= w[:, 2].min() + .8
                    keep[i] = w[:, 2].max() - w[:, 2].min() - .8 > .5
            row = row[keep]
        put(m, group, row, cull, shadow, collide, far)
    print(f"{group:14s} {len(x):6d}")


BLOCK = {"tundra:basalt": (2.87, 1.76), "sharp:basalt": (1.38, .80), "boulder_a:basalt": (2.0, 1.2), "boulder_b:basalt": (2.0, 1.2)}
BIG = {"cluster:basalt": (6.0, 2.5), "clinker_a:clinker": (6.02, 1.97), "clinker_b:clinker": (4.80, 1.11), "tundra:basalt": (2.87, 1.76)}
rough = ss(8, 26, SLOPEW)
quay = ss(30, 60, np.hypot(np.clip(np.abs(xx - 1270) - 50, 0, None), np.clip(np.abs(yy - 10740) - 200, 0, None)))
quay = quay * ((xx < CX + 440) | (xx > CX + 630) | (yy < CY - 375) | (yy > CY - 285))          # nothing in the submarine pen
shore = ss(-2.5, -.8, h) * ss(2.6, 1.0, h) * quay
rocks("shore", shore * (0.10 + .75 * rough) * ss(-.6, .6, c2), BLOCK, 4.0, 31, (1.0, 5.0), .42, cull=1500)
rocks("shore big", ss(-5, -2, h) * ss(3, 1, h) * quay * (0.02 + .95 * rough) * ss(-.5, .6, c1), BIG, 11, 32, (5, 15), .30)
foot = nd.gaussian_filter((nd.maximum_filter(SLOPEW * (h > 1), 9) > 42).astype(np.float32), 2) * ss(10, 5, np.abs(dl)) * quay
rocks("foot", foot * .9 * ss(-.9, .1, c2), dict(BLOCK, **BIG), 5.5, 37, (3.5, 19.0), .30, low=-14, floor=-.4)
rocks("slopes", ss(22, 36, SLOPEW) * ss(50, 43, SLOPEW) * ss(3, 8, h) * .6 * ss(-.2, .7, c2) * (1 - .7 * wood), BLOCK, 8.5, 33, (1.2, 4.5), .35, cull=1200)
rocks("crags", ss(28, 40, SLOPEW) * ss(50, 43, SLOPEW) * ss(4, 10, h) * .75 * ss(-.1, .8, c1), BIG, 21, 34, (7, 16), .36)
rocks("field", np.clip(OPEN * .10 + LAVA * .35, 0, 1) * ss(2, 5, h) * ss(.1, .9, c2), BLOCK, 9.5, 35, (.7, 2.6), .35, cull=600, slope=(0, 30))

# loose stones beside the tracks in the mountain, scree on the slopes and at the foot of the walls, rubble beside the portal of the bunker
hilly = np.clip(LAVA + ss(24, 34, SLOPEW), 0, 1) * ss(8, 20, h)
nearroad = ss(3.6, 4.6, ROAD) * ss(11, 6, ROAD)
rocks("verge", nearroad * ss(35, 70, h) * .75, {"sharp:basalt": (1.38, .80), "boulder_a:basalt": (2.0, 1.2), "tundra:basalt": (2.87, 1.76)}, 2.2, 41, (.4, 2.4), .30, road_m=3.6, free=1.5, cull=350, collide=False)
SCREE = {"scree:basalt": (.33, .05)}
rocks("scree", np.clip(nearroad * ss(35, 70, h) * .5 + hilly * .35 * ss(0, .8, c2) * ss(46, 38, SLOPEW), 0, 1), SCREE, 6.0, 42, (2.5, 6.0), .45, align=1, tilt=3, road_m=4.2, free=1.5, cull=450, collide=False, shadow=False)
# below every step in the inland slopes lies what fell off it: fans of rubble with half buried blocks, growth in the cracks and on the ledges
inland = ss(80, 130, dl) * ss(8, 14, h)
fan = ss(38, 46, nd.maximum_filter(SLOPEW, 9)) * ss(12, 20, SLOPEW) * ss(41, 35, SLOPEW) * inland * (1 - .6 * wood)
rocks("fan", fan * ss(-.9, .3, c2) * .8, SCREE, 4.6, 46, (2.5, 6.5), .45, align=1, tilt=4, road_m=5, free=4, cull=420, collide=False, shadow=False)
rocks("fan blocks", np.maximum(fan * ss(-.6, .6, c2) * .55, bank * .12), BLOCK, 4.4, 48, (.5, 5.5), .46, road_m=6, cull=650)
crack = ss(28, 34, SLOPEW) * inland * ss(.0, .8, noise(9, 52) + .4 * c1) * (1 - wood)
plant("crack scrub", crack * .75, ("SM_Scrub_A", "SM_Scrub_B", "SM_Agave", "SM_Bush_B"), 4.6, 53, (.45, 1.35), free=6, road_m=6, slope=58, align=.35, tilt=8, sink=.2, cull=900, shadow=True, weights=(4, 4, 1, 2))
px, py = xx - CX, yy - CY
portal = ((px > 468) & (px < 512) & (np.abs(py - 330) > 13) & (np.abs(py - 330) < 48)).astype(np.float32)
rocks("portal", portal * .6, dict(BLOCK, **BIG), 4.2, 43, (.8, 6.5), .32, free=-1, road_m=5)
# beside the front of the submarine pen: fallen blocks at the water line, wedged against the concrete
pen = ss(33, 36, np.abs(py + 330)) * ss(86, 50, np.abs(py + 330)) * (np.abs(px - 506) < 16)
rocks("pen foot", pen * .85, dict(BLOCK, **BIG), 5.0, 45, (3.0, 11.0), .33, free=-99, road_m=5, low=-6, floor=-.6)
rocks("portal scree", portal * .8, SCREE, 4.0, 44, (3.0, 6.0), .45, align=1, tilt=3, free=-1, road_m=5, collide=False, shadow=False)

# grass on the ridge between the ruts of the tracks and along their shoulders
from scipy.interpolate import CubicSpline  # noqa: E402
BASEMAP = np.asarray(Image.open(os.path.join(OUT, "textures", "T_FortBase.png")).convert("RGB"), np.float32).max(2) / 255
r, tufts = np.random.default_rng(47), []
for q in M["roads"].values():
    q = np.asarray(q, float)[:, :2]
    c = np.cumsum(np.r_[0, np.hypot(*np.diff(q, axis=0).T)])
    f = CubicSpline(c, q)
    for every, off, wide in ((.30, 0, .22), (1.6, 2.9, .75), (1.6, -2.9, .75)):
        t = np.arange(0, c[-1], every)
        t = t + r.random(len(t)) * every
        t = t[t < c[-1]]
        a, b = f(t), f(t, 1)
        b /= np.linalg.norm(b, axis=1)[:, None]
        tufts.append(np.c_[a + np.c_[-b[:, 1], b[:, 0]] * (off + r.normal(0, wide, len(t)))[:, None], np.full(len(t), off)])
tufts = np.concatenate(tufts)
x, y = tufts[:, 0], tufts[:, 1]
u, v = ((x - CX + 1000) / 1600 * BASEMAP.shape[1]).astype(int), ((y - CY + 600) / 1600 * BASEMAP.shape[0]).astype(int)
inside = (u >= 0) & (v >= 0) & (u < BASEMAP.shape[1]) & (v < BASEMAP.shape[0])
used = np.where(inside, BASEMAP[np.clip(v, 0, BASEMAP.shape[0] - 1), np.clip(u, 0, BASEMAP.shape[1] - 1)], 0)
ok = (used < .2) & (r.random(len(x)) < ss(-1.1, .5, at(c2, x, y)) * .9) & (at(STRIP, x, y) > 0) & (at(FREE, x, y) > 1.5) & (at(h, x, y) > 1)
x, y = x[ok], y[ok]
ya, za = axes(normals(x, y), r, tilt=8)
s, which = r.uniform(.45, 1.0, len(x)), r.random(len(x))
for k, (m, lo, hi) in enumerate((("SM_GC_TuftTall", 0, .3), ("SM_GC_TuftDry", .3, 1))):
    q = (which >= lo) & (which < hi)
    put(m, "track grass", np.c_[x, y, at(h, x, y) - .02, ya, za, s, s, s * r.uniform(.6, 1.0, len(x))][q], 90, False, False, 1)
print("track grass", len(x))

# cliffs: large scanned walls laid over everything steep like scales (Tools/fort_walls.py), so that no smooth ground is left between them
import fort_walls  # noqa: E402
WALL = {"lava_cliff": (-24, -12, 0), "dolerite_b": (-14, -4), "nordic": (-23, -10, 0), "quarry": (-28, -16, -4), "dolerite_a": (-3, 6)}          # leans tried, degrees
PENGAP = np.hypot(np.clip(np.abs(px - 520) - 26, 0, None), np.clip(np.abs(py + 330) - 31, 0, None))          # to the concrete front of the pen: closer than the round opening allows
GATE = (np.abs(py - 330) < 13) & (px > 440) & (px < 530)          # the way into the bunker
clear = (np.where(np.hypot(px - 520, py + 330) < 75, PENGAP - 2, np.where(np.hypot(px - 474, py - 330) < 60, 99, FREE - 3)) < 0) | (ROAD < 6.5) | (STRIP < 0) | GATE
HILL = (np.hypot(px - 540, py - 330) < 270) & (px > 440)          # the slope above the portal is seen by everybody: rock all over, not in patches
want = (nd.gaussian_filter(SLOPEW, 1) > np.where(HILL & (np.hypot(px - 540, py - 330) < 190), 36, np.where(dl < 160, 42, 49))) & (h > .3) & ~nd.binary_dilation(clear, iterations=1)
want = nd.binary_opening(want, iterations=1)
# buttresses: zones about 100 m wide with walls of one kind and lean each, so that they read as few large forms
seeds = np.random.default_rng(49).uniform(0, N, (int((N * SP / 105) ** 2), 2))
from scipy.spatial import cKDTree  # noqa: E402
jj, ii = np.mgrid[0:N, 0:N]
zone = cKDTree(seeds).query(np.c_[(jj + noise(30, 50) * 5).ravel(), (ii + noise(30, 51) * 5).ravel()])[1].reshape(N, N)
walls, hidden, top = fort_walls.cover({"h": h.astype(float), "sp": SP, "x0": X0, "y0": Y0}, want, clear, WALL, {"lava_cliff": .20, "dolerite_b": .16, "nordic": .36, "quarry": .20, "dolerite_a": .08}, (46, 78), 36, rounds=3, zone=zone, tight=HILL, big=np.where(HILL, .6, np.clip(1.05 + .3 * noise(60, 48), .7, 1.5)))
rows, r = {}, np.random.default_rng(36)
for n, o, Y, Z, sc in walls:
    rows.setdefault(n + (":talus" if r.random() < pale(o[[0]], o[[1]])[0] * .6 else ":basalt"), []).append(np.r_[o, Y, Z, sc])
for k, v in rows.items():
    put(k, "cliffs", np.array(v), 0, True, True, 1)
print("cliffs", {k: len(v) for k, v in rows.items()})
np.save(os.path.join(OUT, "fort_walls", "bare.npy"), want & ~hidden)
fort_rooms.clean(list(layers.values()))          # nothing reaches into a room, tunnel, opening, house, walking route or road, in all three dimensions
layers = {k: v for k, v in layers.items() if v["at"]}
json.dump({"layers": list(layers.values())}, open(os.path.join(OUT, "fort_nature.json"), "w"))
print(len(layers), "layers,", sum(len(v["at"]) for v in layers.values()), "pieces,", round(os.path.getsize(os.path.join(OUT, "fort_nature.json")) / 1e6, 1), "MB")
im = np.zeros((N, N, 3), np.uint8) + (np.clip(h, 0, 255) * .5).astype(np.uint8)[..., None]
for L in layers.values():
    q = np.array(L["at"])
    c = (240, 60, 60) if L["group"] == "cliffs" else (150, 150, 255) if ":" in L["mesh"] else (255, 230, 60) if "palm" in L["group"] else (60, 200, 60) if "forest" in L["group"] else (150, 240, 120)
    im[np.clip(((q[:, 1] - Y0) / SP).astype(int), 0, N - 1), np.clip(((q[:, 0] - X0) / SP).astype(int), 0, N - 1)] = c
Image.fromarray(im.transpose(1, 0, 2)[::-1][380:1640, 380:1700]).save(os.path.join(OUT, "fort_nature.png"))
