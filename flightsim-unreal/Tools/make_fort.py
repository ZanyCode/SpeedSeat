"""Isla Tormenta - terrain of the military island (plan: Tools/dev/FORT.md, positions: Tools/fort_layout.json).

    python Tools/make_fort.py            # everything: heights, holes, maps, preview (about a minute)
    python Tools/make_fort.py --fast     # without erosion, to try a shape

Outputs in Tools/out/:
  fort_height.r16    landscape heightmap 2017 x 2017, 2.5 m (rows = Y, columns = X)
  fort_holes.r8      255 = no ground here (blast door, submarine pen, silo shaft)
  fort_meta.json     heights and world positions of runway, pads, launchers, roads, openings, coast. ALL POSITIONS IN WORLD METRES
  fort_preview.png   map, north up
  textures/T_FortColor, T_FortMasks, T_FortCover   for the ground material (channels as in make_island.py)
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from scipy.interpolate import CubicSpline
from scipy.linalg import solveh_banded
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
sys.path.insert(0, HERE)
FAST = "--fast" in sys.argv
L = json.load(open(os.path.join(HERE, "fort_layout.json"), encoding="utf-8"))
CX, CY = L["centre"]
N, SP = L["landscape"]["vertices"], L["landscape"]["spacing_m"]
EXT = (N - 1) * SP
HALF = EXT / 2
Z_SCALE = 280.0
_c = np.linspace(-HALF, HALF, N, dtype=np.float32)
X, Y = np.meshgrid(_c, _c, indexing="ij")       # local metres: [i = north, j = east]


# ---------------------------------------------------------------- helpers (as in make_island.py)
def noise(cells, octaves=4, gain=0.5, seed=0):
    r = np.random.default_rng(seed)
    acc, amp, tot = np.zeros((N, N), np.float32), 1.0, 0.0
    for o in range(octaves):
        c = int(cells * 2 ** o)
        g = r.uniform(-1, 1, (c + 1, c + 1)).astype(np.float32)
        acc += amp * np.asarray(Image.fromarray(g).resize((N, N), Image.BICUBIC))
        tot += amp
        amp *= gain
    return acc / tot


def ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def smooth_line(pts, closed=False, step=2.0):
    """Catmull-Rom (centripetal) through the points, resampled evenly"""
    P = [np.array(p, float) for p in pts]
    if closed and np.hypot(*(P[0] - P[-1])[:2]) < 1:
        P = P[:-1]
    n = len(P)
    res = []
    for k in range(n if closed else n - 1):
        p1, p2 = P[k], P[(k + 1) % n]
        p0 = P[(k - 1) % n] if closed or k > 0 else 2 * p1 - p2
        p3 = P[(k + 2) % n] if closed or k < n - 2 else 2 * p2 - p1
        t0 = 0.0
        t1 = t0 + max(np.linalg.norm(p1 - p0), 1e-6) ** 0.5
        t2 = t1 + max(np.linalg.norm(p2 - p1), 1e-6) ** 0.5
        t3 = t2 + max(np.linalg.norm(p3 - p2), 1e-6) ** 0.5
        for t in np.linspace(t1, t2, max(3, int(np.linalg.norm(p2 - p1))), endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            res.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    res.append(P[0] if closed else P[-1])
    res = np.array(res)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(res[:, :2], axis=0).T))])
    m = max(2, int(round(s[-1] / step)) + 1)
    return np.stack([np.interp(np.linspace(0, s[-1], m), s, res[:, k]) for k in range(res.shape[1])], 1)


def polygon_mask(pts):
    im = Image.new("L", (N, N), 0)
    ImageDraw.Draw(im).polygon([((y + HALF) / SP, (x + HALF) / SP) for x, y in pts], fill=1)
    return np.asarray(im, bool)


def signed(mask):
    """metres to the edge, positive inside"""
    return ((ndimage.distance_transform_edt(mask) - ndimage.distance_transform_edt(~mask)) * SP).astype(np.float32)


def rect_dist(pos, size, yaw=0.0):
    a = math.radians(yaw)
    u = (X - pos[0]) * math.cos(a) + (Y - pos[1]) * math.sin(a)
    v = -(X - pos[0]) * math.sin(a) + (Y - pos[1]) * math.cos(a)
    return np.hypot(np.maximum(np.abs(u) - size[0] / 2, 0), np.maximum(np.abs(v) - size[1] / 2, 0)).astype(np.float32)


def smin(a, b, k):
    return -k * np.logaddexp(-a / k, -b / k)


def at(a, x, y):
    return ndimage.map_coordinates(a, [(np.atleast_1d(x) + HALF) / SP, (np.atleast_1d(y) + HALF) / SP], order=1, mode="nearest")


def warp(a, amount, seed):
    """bends the lines of a map with noise, so that nothing drawn by hand looks drawn"""
    dx = sum(noise(c, 2, seed=seed + k) * w for k, (c, w) in enumerate(((9, 1.0), (28, 0.45), (80, 0.18))))
    dy = sum(noise(c, 2, seed=seed + 50 + k) * w for k, (c, w) in enumerate(((9, 1.0), (28, 0.45), (80, 0.18))))
    ii, jj = np.meshgrid(np.arange(N, dtype=np.float32), np.arange(N, dtype=np.float32), indexing="ij")
    return ndimage.map_coordinates(a, [ii + dx * amount / SP, jj + dy * amount / SP], order=1, mode="nearest").astype(np.float32)


# ---------------------------------------------------------------- outline
COAST = [(240, -860), (420, -1000), (700, -1090), (1000, -1010), (1190, -740), (1330, -350), (1390, 50), (1370, 430), (1230, 800), (960, 1120), (600, 1330),
         (200, 1390), (-150, 1290), (-480, 1340), (-820, 1430), (-1180, 1360), (-1370, 1080), (-1330, 650), (-1230, 250), (-1280, -200), (-1210, -600), (-1150, -1000),
         (-960, -1290), (-690, -1230), (-540, -990), (-400, -880), (-250, -850), (-110, -850), (-60, -780), (60, -600), (200, -700)]
B = L["bay"]
hd = math.radians(B["mouth_heading"])
MOUTH = (B["centre"][0] + 430 * math.cos(hd), B["centre"][1] + 430 * math.sin(hd))
coast = warp(signed(polygon_mask(smooth_line(COAST, True))), 170, 10)
bay = B["radius"] - np.hypot(X - B["centre"][0], Y - B["centre"][1])
bay = warp(bay, 95, 200)
_u = (X - B["centre"][0]) * math.cos(hd) + (Y - B["centre"][1]) * math.sin(hd)
_v = -(X - B["centre"][0]) * math.sin(hd) + (Y - B["centre"][1]) * math.cos(hd)
_mw = B["mouth_width"] / 2 + 60 * ss(560, 900, _u) + 14 * noise(40, 2, seed=205)
mouth = np.where(_u > 0, _mw - np.abs(_v), -1e3)
bay = np.maximum(bay, mouth)                                   # > 0: water of the bay and its mouth
bay = np.minimum(bay, X + 212 + 9 * noise(60, 2, seed=206))     # straight shore under the quay and along the mole
# the headland with the submarine pen stands out into the bay, straight above the opening
_hl = 26 - rect_dist((640, -330), (215, 150)) + 40 * noise(34, 3, seed=207)
bay = np.minimum(bay, -_hl)
land = smin(coast, -bay, 9.0).astype(np.float32)               # > 0 land
is_land = land > 0
dl = signed(is_land)                                           # true distance to the shore
bay_side = ss(120, -60, bay * -1 - np.maximum(-coast, 0)) * (bay > -400)

# ---------------------------------------------------------------- land: plain, cliffs, crescent ridge
theta = np.degrees(np.arctan2(Y - 100, X))                     # 0 = north, 90 = east
hills = noise(7, 5, seed=3)
# sea cliffs in the north and east, low rock and beaches in the south and west
north = ss(60, 330, X + 0.55 * Y - 60 + 130 * noise(6, 2, seed=5))
cliff_h = (26 + 26 * ss(-0.3, 0.5, noise(8, 3, seed=6))) * north + (4.5 + 5 * ss(-0.1, 0.5, noise(9, 3, seed=8))) * (1 - north)
outer = np.maximum(coast, 0)                                   # distance to the open sea (not to the bay)
h = cliff_h * ss(-2, 34, outer + 9 * noise(70, 3, seed=9)) + np.minimum(outer * 0.02, 14) * (0.8 + 0.5 * hills)
h = np.where(north < 0.5, np.minimum(h, 1.2 + outer * (0.09 + 0.25 * ss(0.05, 0.4, noise(8, 2, seed=11)))) * (1 - ss(0.2, 0.5, north)) + h * ss(0.2, 0.5, north), h)
# the crest: crater rim, highest in the north-east
CREST = smooth_line([(560, -1010, 48), (820, -900, 86), (960, -660, 112), (985, -330, 150), (1005, -20, 186), (1030, 290, 224), (930, 510, 246), (820, 632, 268), (650, 800, 226), (430, 950, 164),
                     (190, 1050, 92), (-90, 1090, 46), (-330, 1100, 20)], step=4.0)
_t = cKDTree(CREST[:, :2])
_wx, _wy = X + 46 * noise(16, 3, seed=21), Y + 46 * noise(16, 3, seed=22)
_d, _i = _t.query(np.stack([_wx.ravel(), _wy.ravel()], 1).astype(np.float32), workers=-1)
rd, rz = _d.reshape(N, N).astype(np.float32), CREST[_i.reshape(N, N), 2].astype(np.float32)
rz = ndimage.gaussian_filter(rz, 12) * (1 + 0.15 * noise(26, 4, seed=23) * ss(0, 60, rd))
_in = np.hypot(X - B["centre"][0], Y - B["centre"][1]) < np.hypot(CREST[_i.reshape(N, N), 0] - B["centre"][0], CREST[_i.reshape(N, N), 1] - B["centre"][1])
_reach = np.where(_in, 640.0, 520.0)
prof = np.where(_in, 0.40 * np.exp(-(rd / 85) ** 1.5) + 0.60 * np.clip(1 - rd / 640, 0, 1) ** 1.2, np.clip(1 - rd / 520, 0, 1) ** 1.35)
prof = ndimage.gaussian_filter(prof.astype(np.float32), 3)
h = np.where(is_land, h + np.maximum(rz - h, 0) * prof, h).astype(np.float32)
# the wall round the northern half of the bay: a drowned crater
_ba = np.degrees(np.arctan2(Y - B["centre"][1], X - B["centre"][0]))
_wn = ss(118, 78, np.abs(_ba - 28)) * ss(-460, -400, bay)
_wall = (34 + 14 * noise(14, 3, seed=31)) * ss(2, 26, -bay + 8 * noise(60, 3, seed=32)) + 0.10 * np.clip(-bay, 0, 260)
h = np.where(is_land, h * (1 - _wn) + np.maximum(h, _wall) * _wn, h).astype(np.float32)
# harbour side and mole: low
_low = (1 - _wn) * ss(-170, -60, bay)
h = np.where(is_land, h * (1 - _low) + np.minimum(h, 2.6 + 0.10 * np.maximum(-bay, 0)) * _low, h).astype(np.float32)
# bluffs: over the pen, behind the blast door
for (bx, by), (sx, sy), top in (((640, -330), (150, 190), 58), ((600, 345), (185, 230), 118)):
    _bd = np.maximum(warp(rect_dist((bx, by), (sx - 30, sy - 30)), 60, 330) - 20, 0) + 6 * noise(90, 3, seed=33)
    _bt = top * (1 + 0.35 * noise(26, 4, seed=34))
    h = np.where(is_land, np.maximum(h, _bt - 1.7 * np.maximum(_bd, 0)), h)
# the rock breaks in steps: cliff bands with ledges between them, only on the slopes of the ridge
_hb = h + 10 * noise(22, 3, seed=35)
for z0, z1, w in ((64, 100, 0.55), (132, 164, 0.45), (196, 222, 0.35)):
    _s = ss(z0 + (z1 - z0) * 0.36, z0 + (z1 - z0) * 0.64, _hb) * (z1 - z0) + z0
    _m = ss(z0 - 2, z0 + 3, _hb) * ss(z1 + 2, z1 - 3, _hb) * ss(-0.35, 0.25, noise(12, 3, seed=int(z0)))
    h = np.where(is_land, h + (_s - _hb) * w * _m, h)
h = h.astype(np.float32)

# ---------------------------------------------------------------- pads: which ground stays level
RW = L["runway"]
PADS = {k: dict(v) for k, v in L["pads"].items()}
yaw_r = RW["heading_deg"]
runway_d = rect_dist(RW["centre"], (RW["length"] + 150, RW["width"] + 90), yaw_r)
pad_d = {k: rect_dist(p["pos"], (p["size"][0] + 6, p["size"][1] + 6)) for k, p in PADS.items()}
flat = ss(60, 5, runway_d)
for k, d in pad_d.items():
    flat = np.maximum(flat, ss(40, 4, d))

# ---------------------------------------------------------------- water on the rock
if not FAST:
    from erosion import erode
    from terrain_relief import island_relief
    _rel = (noise(24, 5, seed=41) * 14 + noise(64, 3, seed=42) * 5) * ss(24, 110, h) * (1 - flat)
    h = np.where(is_land, h + _rel, h).astype(np.float32)
    _lo = h[::2, ::2].copy()
    _er, _fl = erode(_lo, SP * 2, droplets=700000, seed=5, protect=np.clip(flat[::2, ::2], 0, 1), talus_deg=52.0)
    _dz = ndimage.gaussian_filter(ndimage.zoom(_er - _lo, 2, order=1)[:N, :N], 0.8)
    _dz = np.pad(_dz, ((0, N - _dz.shape[0]), (0, N - _dz.shape[1])), mode="edge")
    h = np.where(is_land, np.maximum(h + _dz, np.minimum(h, 0.5)), h).astype(np.float32)
    h2, _ = island_relief(h, SP, np.clip(flat + ss(30, 8, h), 0, 1), ~is_land, seed=7)
    h = np.where(is_land, np.maximum(h * 0.35 + h2 * 0.65, np.minimum(h, 0.5)), h).astype(np.float32)
    FLOW = np.pad(ndimage.zoom(np.log1p(_fl), 2, order=1)[:N, :N], ((0, max(0, N - 2 * _fl.shape[0])), (0, max(0, N - 2 * _fl.shape[1]))), mode="edge")[:N, :N]
else:
    FLOW = np.zeros((N, N), np.float32)

# ---------------------------------------------------------------- sea floor
sea_d = np.maximum(-dl, 0)
shelf = 1 - north                                              # south and west: sand shelf with a reef, north and east: straight down
_rw = 270 + 150 * noise(6, 3, seed=51)
_rx = sea_d / _rw
_lag = -0.6 - 4.6 * ss(0.03, 0.45, _rx) * (1 - 0.35 * noise(20, 3, seed=52)) + 3.4 * np.exp(-((_rx - 1) / 0.13) ** 2) * (0.75 + 0.5 * noise(36, 3, seed=53)) - 34 * ss(1.02, 2.3, _rx)
_deep = -1.5 - 17 * ss(0, 70, sea_d) - 20 * ss(50, 420, sea_d) + 2.5 * noise(60, 3, seed=54) * ss(10, 60, sea_d)
floor = _deep * (1 - shelf) + _lag * shelf
_bd = np.maximum(bay, 0)
_bay_floor = -B["depth"] * ss(0, 60, _bd) * (0.92 + 0.12 * noise(20, 3, seed=55)) - 0.4 - 6 * ss(350, 750, _u) * ss(0, 60, _bd)
floor = np.where(bay > -20, np.minimum(floor, _bay_floor), floor)
floor = floor - (floor + 60) * ss(700, 1100, sea_d)
_edge = HALF - np.maximum(np.abs(X), np.abs(Y))
floor = np.minimum(floor, -60 + 58 * ss(20, 520, _edge))
h = np.where(is_land, np.maximum(h, 0.15 * np.minimum(dl, 6)), np.minimum(floor, -0.12 * np.minimum(sea_d, 8))).astype(np.float32)

# ---------------------------------------------------------------- shores: no slope steeper than a rock face can be on a grid of 2.5 m
# (vertical ones turned into rows of teeth with a stretched picture). Beaches rise slowly, cliffs lean back 50 to 68 degrees in buttresses and gullies
_n1, _n2 = noise(56, 3, seed=61), noise(9, 3, seed=62)
_cliff = (1.75 + 1.5 * _n1 + 0.5 * noise(150, 2, seed=63)) * (1 - 0.28 * ss(45, 100, h))
_beach = np.where(dl < 34 + 22 * _n2, 0.085 + 0.05 * _n1, 0.42)
_bm = (1 - north) * ss(-0.32, 0.02, _n2) * (1 - _wn)              # where there are beaches, between them low rock
_g = np.clip(np.where(_bm > 0.5, _beach, np.clip(_cliff, 1.05, 2.5)), 0.05, 3)
_g = ndimage.gaussian_filter(_g.astype(np.float32), 1.5)
_keep = np.minimum.reduce([rect_dist((560, -330), (190, 110)), rect_dist((505, 330), (90, 100)), rect_dist(L["pads"]["harbour"]["pos"], (120, 400))])
_g = np.where(_keep < 25, 60.0, _g).astype(np.float32)
def limit(h, g):
    """no slope above g (metres per metre): what stands higher is cut"""
    for k in range(260):
        old = h
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            h = np.minimum(h, np.roll(h, (dx, dy), (0, 1)) + g * (SP * math.hypot(dx, dy)))
        if k % 10 == 9 and float(np.abs(old - h).max()) < 0.01:
            break
    return h


def beds(h, w, seed=64):
    """beds of lava in the faces: steps and ledges of two sizes"""
    sl = np.hypot(*np.gradient(ndimage.gaussian_filter(h, 1.5), SP))
    for size, k, part in ((10.5, 18, 0.30), (27.0, 11, 0.34)):
        b = (h + 0.7 * size * noise(k, 3, seed=seed + int(size))) / size
        f = b - np.floor(b)
        m = ss(0.62, 1.05, sl) * ss(2, 6, h) * w * ss(-0.5, 0.1, noise(20, 2, seed=seed + 1 + int(size)))
        h = h + (ss(0.22, 0.78, f) - f) * size * part * m
    return h.astype(np.float32)


_before = h
h = limit(h, _g)
h = np.where(is_land, np.maximum(h, 0.05 * np.minimum(dl, 6)), _before).astype(np.float32)
# the ground goes on under water as it came down on land: no step at the water line
_sh = np.where(_bm > 0.5, 0.05 + 0.09 * np.maximum(sea_d - 3, 0) + 0.004 * np.maximum(sea_d - 25, 0) ** 2, 0.3 + 0.85 * sea_d)
h = np.where(~is_land & (_keep > 30), np.maximum(h, -_sh), h).astype(np.float32)
_ws = ss(16, 5, np.abs(np.where(is_land, dl, -sea_d))) * ss(30, 45, _keep)
h = (h + (ndimage.gaussian_filter(h, 2.0) - h) * _ws).astype(np.float32)
h = np.where(is_land, beds(h, ss(25, 40, _keep)), h).astype(np.float32)


# ---------------------------------------------------------------- earthworks
def level(h, d, z, cut, fill, rough=0.0, seed=70):
    """level at z where d = 0, around it banks that rise at most `cut` and fall at most `fill` (metres per metre)"""
    n = (1 + rough * noise(110, 3, seed=seed)) if rough else 1.0
    return np.clip(h, z - fill * d * n, z + cut * d * n).astype(np.float32)


CUT = {"runway": (0.35, 0.40), "apron": (0.5, 0.5), "shelters": (0.6, 0.5), "camp": (0.6, 0.45), "motorpool": (0.6, 0.45), "harbour": (0.5, 1.7), "command": (1.7, 0.75), "silo": (1.2, 0.8), "radar": (1.2, 0.95)}


def pads_in(h):
    # free approach at both ends of the runway: 1:40
    a = math.radians(yaw_r)
    al = np.abs((X - RW["centre"][0]) * math.cos(a) + (Y - RW["centre"][1]) * math.sin(a)) - RW["length"] / 2 - 60
    ac = np.abs(-(X - RW["centre"][0]) * math.sin(a) + (Y - RW["centre"][1]) * math.cos(a))
    lim = RW["elevation"] + np.maximum(al, 0) / 40 + 0.5 * np.maximum(ac - 60 - 0.10 * np.maximum(al, 0), 0)
    h = np.where(al > 0, np.minimum(h, lim), h)
    for k, p in PADS.items():
        if k in CUT:
            h = level(h, pad_d[k], p["z"], *CUT[k], rough=0.35, seed=70 + len(k))
    h = level(h, runway_d, RW["elevation"], *CUT["runway"])
    return h.astype(np.float32)


h = pads_in(h)
LAUNCH = []
for s in L["launchers"]:
    x, y = s["pos"]
    r = 24.0
    d = np.maximum(np.hypot(X - x, Y - y) - r, 0)
    z = float(np.clip(np.percentile(h[d == 0], 60), 3.0, 206))
    h = level(h, d, z, 1.1, 0.7, 0.3, 90 + s["id"])
    LAUNCH.append({"id": s["id"], "name": s["name"], "local": [x, y], "z": round(z, 2), "radius": r})
    pad_d[f"launcher{s['id']}"] = d
    PADS[f"launcher{s['id']}"] = {"pos": [x, y], "size": [2 * r, 2 * r], "z": z}

# roads: smoothed lines, ends snapped to the road they leave, height with a limited gradient
ROADS, GRADE = {}, {"summit": 0.15, "silo": 0.17, "mole": 0.12, "north": 0.12}
ROAD_HALF = 4.5


def grade_line(ground, fixed, g, closed):
    """height along a road: follows the ground smoothly, meets the fixed heights, rises at most g per sample"""
    n = len(ground)
    rep = 3 if closed else 1
    want = np.tile(ground, rep).astype(float)
    w = np.ones(n * rep)
    for i, v in fixed.items():
        for r in range(rep):
            want[i + r * n], w[i + r * n] = v, 1e5
    pin = w > 1
    lam = 12.0 ** 4                                             # bends no sharper than about 25 m
    m = n * rep
    ab = np.zeros((3, m))
    ab[2] += lam * np.concatenate([[1, 5], np.full(m - 4, 6), [5, 1]])
    ab[1, 1:] += lam * -np.concatenate([[2], np.full(m - 3, 4), [2]])
    ab[0, 2:] += lam
    ab[2] += w
    z = want.copy()
    for _ in range(12):
        z = solveh_banded(ab, w * z)
        z[pin] = want[pin]
        for i in range(1, m):
            z[i] = z[i] if pin[i] else min(max(z[i], z[i - 1] - g), z[i - 1] + g)
        for i in range(m - 2, -1, -1):
            z[i] = z[i] if pin[i] else min(max(z[i], z[i + 1] - g), z[i + 1] + g)
    return z[n:2 * n] if closed else z


_all = []
for name, pts in L["roads"].items():
    closed = np.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) < 1
    line = smooth_line(pts, closed)
    fixed = {}
    for e in ((0,) if closed else (0, -1)):
        if _all and not closed:
            q = np.concatenate(_all)
            dd = np.hypot(q[:, 0] - line[e, 0], q[:, 1] - line[e, 1])
            k = int(np.argmin(dd))
            if dd[k] < 60:
                w = np.linspace(1, 0, min(len(line), 30))[:, None]
                part = line[:len(w)] if e == 0 else line[::-1][:len(w)]
                part += w * (q[k, :2] - part[0])
                fixed[e % len(line)] = q[k, 2]
    ground = at(ndimage.gaussian_filter(h, 3), line[:, 0], line[:, 1])
    for k, p in PADS.items():
        on = at(pad_d[k], line[:, 0], line[:, 1]) < 1.0
        for i in np.where(on)[0]:
            fixed.setdefault(int(i), p["z"])
    for s in LAUNCH:
        for i in np.where(at(pad_d[f"launcher{s['id']}"], line[:, 0], line[:, 1]) < 10.0)[0]:
            fixed[int(i)] = s["z"]
    z = grade_line(np.maximum(ground, 2.6), fixed, GRADE.get(name, 0.10) * 2.0, closed)
    line = np.column_stack([line, z])
    _all.append(line)
    ROADS[name] = line
    print(f"road {name}: {2 * (len(line) - 1)} m, {z.min():.0f}..{z.max():.0f} m, steepest {np.abs(np.gradient(z)).max() / 2 * 100:.0f} %")
_q = np.concatenate(_all)
_d, _i = cKDTree(_q[:, :2]).query(np.stack([X.ravel(), Y.ravel()], 1), distance_upper_bound=340, workers=-1)
road_d = np.minimum(_d, 340).reshape(N, N).astype(np.float32)
_rz = np.append(_q[:, 2], 0)[_i.reshape(N, N)].astype(np.float32)
def side_of(q, i, breaks):
    """+1 / -1: on which side of the line q each point of the map lies"""
    tx = np.gradient(q, axis=0)
    for b in breaks:          # not from the end of one line to the start of the next
        if 1 < b < len(q) - 2:
            tx[b - 1], tx[b] = tx[b - 2], tx[b + 1]
    q1, t1 = np.vstack([q, [[1e6, 1e6]]]), np.vstack([tx, [[1, 0]]])
    c = t1[i, 0] * (Y.ravel() - q1[i, 1]) - t1[i, 1] * (X.ravel() - q1[i, 0])
    return np.where(c < 0, -1.0, 1.0).reshape(N, N).astype(np.float32)


road_s = side_of(_q[:, :2], _i, np.cumsum([len(a) for a in _all])[:-1])
_e = np.maximum(road_d - ROAD_HALF - 1.5, 0)
_rn = np.clip(1 + 0.9 * noise(60, 4, seed=81), 0.6, 1.6)
_fill = 0.55 * np.minimum(_e, 12) + 0.95 * np.maximum(_e - 12, 0)          # a bank beside the road, then the flank of the mountain (it ended in a wall 85 m from the road)
_rh = np.clip(h, _rz - _fill * _rn, _rz + 1.15 * _e * _rn)
h = np.where((is_land & (road_d < 335)) | (road_d < 45), _rh, h).astype(np.float32)
# crags: ribs and gullies on the ridge and on the steep flanks (no smooth dome)
_pd = np.minimum.reduce([pad_d[k] for k in pad_d])
_st = np.hypot(*np.gradient(ndimage.gaussian_filter(h, 8), SP))
_cw = ss(55, 120, h) * ss(5, 40, road_d) * ss(3, 45, _pd) * np.clip(0.10 + 1.0 * ss(0.28, 0.7, _st), 0, 1)
_abs = lambda v: np.sqrt(v * v + 0.02) - 0.07          # rounded: a sharp fold came out as a cone or a wedge on this grid
_rib = 0.6 * (1 - _abs(2.6 * (noise(44, 2, seed=92) + 0.07 * noise(40, 2, seed=91)))) + 0.4 * (1 - _abs(2.6 * noise(105, 3, seed=93)))
h = h + _cw * (34 * np.clip(_rib, -0.6, 1) - 14)
# outcrops: blocks and steps of 10 to 30 m, also close to the road
_oc = noise(150, 3, seed=94)
h = h + ss(60, 110, h) * (0.12 + 0.88 * np.maximum(ss(0.28, 0.6, _st), ss(150, 185, h))) * ss(6, 16, road_d) * ss(2, 14, _pd) * ndimage.gaussian_filter(6.5 * ss(0.02, 0.20, _oc) + 3.0 * ss(0.2, 0.34, _oc) - 3 * ss(-0.1, -0.35, _oc), 1.3)
_g2 = np.where((road_d < 9) | (_pd < 6), 60.0, _g).astype(np.float32)
h = np.where(is_land, np.maximum(limit(h.astype(np.float32), _g2), 0.05 * np.minimum(dl, 6)), h).astype(np.float32)
# beside road and pads the cut above ended in an upright wall (from the sea a comb of teeth below the rim): the flank goes down from their edge as a buttress
_top = np.where(is_land & ((road_d < 9) | (_pd < 6)) & (h > 20), h, -500).astype(np.float32)
_flank = -limit(-_top, np.clip(1.45 + 0.9 * _n1, 1.05, 1.9).astype(np.float32))
h = np.where(is_land, np.maximum(h, np.minimum(_flank, 1.6 * np.maximum(dl, 0))), h).astype(np.float32)
h = np.where(is_land, beds(h, ss(25, 40, _keep) * ss(5, 20, road_d) * ss(3, 14, _pd) * ss(50, 70, h), 164), h).astype(np.float32)
# single points that stand out look like broken ground from near by: rounded beside the roads, a little everywhere up there
_soft = ss(45, 60, h) * np.where(road_d < 70, 0.9, 0.45) * ss(4.0, 9.0, road_d) * ss(1, 8, _pd)
h = np.where(is_land, h + (ndimage.gaussian_filter(h, np.array([1.15, 1.15])) - h) * _soft, h).astype(np.float32)
_on = road_d < 3
print(f"roads: ground {np.abs(h - _rz)[_on].max():.2f} m from the road line at most, steepest {np.degrees(np.arctan(np.hypot(*np.gradient(h, SP))[is_land & (_keep > 30)].max())):.0f} degrees")
# behind the mole: a flat of sand instead of a ditch full of water
_ml = ROADS["mole"]
_md, _mi = cKDTree(_ml[:, :2]).query(np.stack([X.ravel(), Y.ravel()], 1), distance_upper_bound=130, workers=-1)
_md = np.minimum(_md, 130).reshape(N, N)
_mx = np.append(_ml[:, 0], 0)[_mi.reshape(N, N)]
h = np.where((X < _mx) & (_md < 129) & (Y > -735) & (Y < -300), np.maximum(h, 1.3 + 0.9 * noise(60, 3, seed=83) - 6 * ss(-700, -740, Y)), h).astype(np.float32)
h = pads_in(h)
for s in LAUNCH:
    h = level(h, pad_d[f"launcher{s['id']}"], s["z"], 1.1, 0.7, 0.3, 90 + s["id"])
_ro = np.where(np.minimum.reduce([pad_d[k] for k in pad_d]) > 0, np.maximum(road_d - 5.5, 0), 99)          # the bank of a pad does not lie on a road
# steeper farther out, so that it meets the mountain: a limit that ended at 30 m left a wall of 30 m there, from the sea a comb of teeth below the rim
_lo, _hi = _rz - 0.6 * _ro - 1.1 * np.maximum(_ro - 12, 0), _rz + 0.9 * _ro + 1.3 * np.maximum(_ro - 12, 0)
h = np.where((_ro < 25) | (is_land & (_ro < 98) & (road_d < 335)), np.clip(h, np.where(_ro < 25, _lo, np.minimum(_lo, 1.5 * np.maximum(dl, 0))), _hi), h).astype(np.float32)
_tx = rect_dist((-807.5, 737.5), (55, 205))              # taxiway to the shelters
h = np.where(_tx < 45, np.where(_tx <= 0, 16.0, np.clip(h, 16.0 - 0.4 * _tx, 16.0 + 0.5 * _tx)), h).astype(np.float32)
h = np.where(pad_d["shelters"] == 0, PADS["shelters"]["z"], h).astype(np.float32)
# side roads of the vehicles (Tools/make_fort_life.py): bays, crossings and loops, level across, even from end to end
_f = os.path.join(OUT, "fort_side_roads.json")
side_d, side_s = np.full((N, N), 90.0, np.float32), np.ones((N, N), np.float32)
if os.path.exists(_f):
    _side = json.load(open(_f, encoding="utf-8"))
    _pts = []
    _h0 = h.copy()
    _pm = np.minimum.reduce([pad_d[k] for k in pad_d])
    _pn = ndimage.distance_transform_edt(_pm > 0, return_distances=False, return_indices=True)          # the nearest place on a pad
    for _v in _side["lines"].values():
        q = np.asarray(_v, float)[:, :2]
        if len(q) < 2:
            continue
        t = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
        g = at(_h0, q[:, 0], q[:, 1])
        _i0 = (np.clip(np.round((q[:, 0] + HALF) / SP), 0, N - 1).astype(int), np.clip(np.round((q[:, 1] + HALF) / SP), 0, N - 1).astype(int))
        _onroad, _bypad = at(road_d, q[:, 0], q[:, 1]) < 3.0, at(_pm, q[:, 0], q[:, 1]) < 3.0
        g = np.where(_bypad, _h0[_pn[0][_i0], _pn[1][_i0]], np.where(_onroad, _rz[_i0], g))
        fix = _bypad | _onroad          # what pads and main roads have stays
        fix[[0, -1]] = True
        zz = np.interp(t, t[fix], g[fix])
        m = max(2, int(t[-1] / 1.0) + 1)
        u = np.linspace(0, t[-1], m)
        _pts.append(np.column_stack([np.interp(u, t, q[:, 0]), np.interp(u, t, q[:, 1]), np.interp(u, t, zz)]))
    _brk = np.cumsum([len(a) for a in _pts])[:-1]
    _pts = np.concatenate(_pts)
    _sd, _si = cKDTree(_pts[:, :2]).query(np.stack([X.ravel(), Y.ravel()], 1), distance_upper_bound=30, workers=-1, k=4)
    _w = 1 / np.maximum(_sd, 0.3) ** 2 * np.isfinite(_sd)          # where two lines meet, the height between them
    _sz = (np.append(_pts[:, 2], 0)[_si] * _w).sum(1) / np.maximum(_w.sum(1), 1e-9)
    side_s = side_of(_pts[:, :2], _si[:, 0], _brk)
    side_d = np.minimum(_sd[:, 0], 90).reshape(N, N).astype(np.float32)
    _sw = ss(10.5, 4.2, side_d) * ss(2.6, 4.2, road_d) * (_pm > 0)
    h = (h + (_sz.reshape(N, N) - h) * _sw).astype(np.float32)
    print(f"side roads: {len(_side['lines'])}, ground moved by {np.abs(h - _h0).max():.1f} m at most")
# the basin in front of the quay and in the pen is deep enough for ships up to the wall
_hb = L["pads"]["harbour"]
_front = rect_dist((_hb["pos"][0] + _hb["size"][0] / 2 + 34, _hb["pos"][1]), (56, _hb["size"][1] - 10))
h = np.where(_front < 30, np.minimum(h, -8.0 + 1.6 * _front), h).astype(np.float32)
_basin = rect_dist((470, -330), (90, 70))
h = np.where(_basin < 40, np.minimum(h, -11.0 + 1.6 * _basin), h).astype(np.float32)
# the cliff round the pen leans back like the others: vertical it hung there as a cloth with teeth. The portal covers the first 42 m
_pen = rect_dist((575, -330), (240, 200))
_g2 = np.clip(1.75 + 1.1 * _n1 + 0.5 * noise(150, 2, seed=66), 1.15, 2.4)
_hp = np.where(is_land, np.maximum(limit(h, np.where(_pen < 40, _g2, 60.0).astype(np.float32)), np.minimum(h, 1.0)), h)
_hp = np.where(is_land, beds(_hp.astype(np.float32), ss(8, 20, rect_dist((556, -330), (110, 66))), seed=67), _hp)
h = (h + (_hp - h) * ss(40, 22, _pen)).astype(np.float32)
h = np.where(pad_d["harbour"] == 0, PADS["harbour"]["z"], h)
# the quay wall stands at x = -195: the ground falls behind it, inside the block, not between it and the boats
h = np.where((X > -196) & (X < -100), np.minimum(h, -8.0 + 1.6 * rect_dist((-155, -280), (80, 320))), h)
h = np.clip(h, -60, 700).astype(np.float32)

# ---------------------------------------------------------------- gullies and ledges in the slopes away from the coast
sys.path.insert(0, HERE)
import fort_buildings_places as _bp
from fort_crags import crags
_f = np.minimum.reduce([*pad_d.values(), runway_d, road_d, side_d, rect_dist((760, 60), (22, 22)), rect_dist((540, -330), (170, 80)), rect_dist((488, 330), (44, 40)), rect_dist((597.5, -297.5), (20, 20))])
_q = [np.array([v[1:3] for v in _bp.HOUSES + _bp.PROPS + _bp.TREES] + [v[:2] for v in _bp.STONES], float)]
if os.path.exists(os.path.join(OUT, "fort_life.json")):
    _q += [np.asarray(v, float)[:, :2] for v in json.load(open(os.path.join(OUT, "fort_life.json"), encoding="utf-8"))["lines"].values() if len(v) > 1]
_f = np.minimum(_f, cKDTree(np.concatenate(_q)).query(np.stack([X.ravel(), Y.ravel()], 1), workers=-1)[0].reshape(N, N) - 4)
_h1 = h.copy()
h, ROCKY = crags(h, SP, signed(h > 0), _f.astype(np.float32))
print(f"slopes: ground moved by {(h - _h1).min():.1f} to {(h - _h1).max():.1f} m")

# ---------------------------------------------------------------- openings in the ground (quads without landscape)
# a quad belongs to its corner with the smallest index, as in Unreal
_qmin = np.minimum.reduce([h[:-1, :-1], h[1:, :-1], h[:-1, 1:], h[1:, 1:]])
_qx, _qy = X[:-1, :-1] + SP / 2, Y[:-1, :-1] + SP / 2
holes = np.zeros((N, N), bool)
OPEN = {
    "command": {"what": "blast door: the ground is open in the slope, the bunker goes north from here under the mountain", "local": [474.0, 330.0], "heading_deg": 0.0, "width": 15.0, "height": 11.0, "z": 60.0},
    "subpen": {"what": "mouth of the submarine pen, opens south; the basin goes north from here into the cliff", "local": [505.0, -330.0], "heading_deg": 0.0, "width": 50.0, "height": 19.0, "z": 0.0},
    "subpen_stairs": {"what": "stair shaft from the plateau down into the pen", "local": [597.5, -297.5], "width": 10.0},
    "silo": {"what": "shaft, round", "local": [760.0, 60.0], "radius": 11.0, "z": 150.0},
}
o = OPEN["command"]
holes[:-1, :-1] |= (np.abs(_qy - o["local"][1]) < o["width"] / 2) & (_qx > o["local"][0]) & (_qx < o["local"][0] + 45) & (_qmin < o["z"] + o["height"]) & (_qmin > o["z"] - 2)
o = OPEN["subpen"]
holes[:-1, :-1] |= (np.abs(_qy - o["local"][1]) < o["width"] / 2) & (_qx > o["local"][0] - 25) & (_qx < o["local"][0] + 60) & (_qmin < o["height"])
o = OPEN["subpen_stairs"]
holes[:-1, :-1] |= (np.abs(_qx - o["local"][0]) < o["width"] / 2) & (np.abs(_qy - o["local"][1]) < o["width"] / 2)
o = OPEN["silo"]
holes[:-1, :-1] |= np.hypot(_qx - o["local"][0], _qy - o["local"][1]) < o["radius"]


# ---------------------------------------------------------------- write
os.makedirs(OUT, exist_ok=True)
np.clip(np.round(h * 100.0 / Z_SCALE * 128.0 + 32768), 0, 65535).astype("<u2").T.copy().tofile(os.path.join(OUT, "fort_height.r16"))
(holes.astype(np.uint8) * 255).T.copy().tofile(os.path.join(OUT, "fort_holes.r8"))


def world(p):
    return [round(float(p[0]) + CX, 2), round(float(p[1]) + CY, 2)] + [round(float(v), 2) for v in p[2:]]


a = math.radians(RW["heading_deg"])
ends = [[RW["centre"][0] + s * RW["length"] / 2 * math.cos(a), RW["centre"][1] + s * RW["length"] / 2 * math.sin(a), RW["elevation"]] for s in (-1, 1)]
for o in OPEN.values():
    o["pos"] = world(o["local"])
# how much rock lies over what is built inside the mountain
cover = {"command_x480_620": [round(float(v), 1) for v in at(h, np.arange(480, 621, 20), np.full(8, 330))], "subpen_x500_640": [round(float(v), 1) for v in at(h, np.arange(500, 641, 20), np.full(8, -330))]}
import re as _re
_labels, _n = ndimage.label(h > 0)
_sizes = ndimage.sum(h > 0, _labels, range(1, _n + 1))
print(f"{_n} pieces of land, largest {_sizes.max() * SP * SP / 1e6:.2f} km2, others", sorted((_sizes * SP * SP).astype(int))[-6:-1])


def outline(level_, step=14.0):
    """coast as closed lines (for the map): the edge of h > level, walked cell by cell"""
    m = ndimage.gaussian_filter(np.where(h > level_, 1.0, 0.0), 1.2) > 0.5
    lab, n = ndimage.label(m)
    res = []
    for k in range(1, n + 1):
        c = lab == k
        if c.sum() < 60:
            continue
        i0, j0 = np.argwhere(c)[0]
        dirs = ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))
        p, d, line = (int(i0), int(j0)), 6, []
        for _ in range(60000):
            line.append(p)
            for t in range(8):
                e = (d + 6 + t) % 8
                q = (p[0] + dirs[e][0], p[1] + dirs[e][1])
                if 0 <= q[0] < N and 0 <= q[1] < N and c[q]:
                    p, d = q, e
                    break
            if p == line[0] and len(line) > 3:
                break
        res.append([world((-HALF + i * SP, -HALF + j * SP)) for i, j in line[::max(1, int(step / SP))]])
    return sorted(res, key=len, reverse=True)


meta = {
    "_": "Isla Tormenta, written by Tools/make_fort.py. ALL POSITIONS ARE WORLD METRES (x north, y east, z up; Unreal = x 100). world = centre + local.",
    "name": L["name"], "centre": [CX, CY], "size": N, "spacing_m": SP, "z_scale": Z_SCALE,
    "landscape_location_cm": [(CX - HALF) * 100, (CY - HALF) * 100, 0.0],
    "height_max": round(float(h.max()), 1), "summit": world([*(float(v[np.unravel_index(np.argmax(h), h.shape)]) for v in (X, Y)), h.max()]),
    "runway": {"centre": world([*RW["centre"], RW["elevation"]]), "heading_deg": RW["heading_deg"], "length": RW["length"], "width": RW["width"], "elevation": RW["elevation"], "ends": [world(e) for e in ends]},
    "pads": {k: {"pos": world(p["pos"]), "size": p["size"], "z": round(float(p["z"]), 2), **({"what": p["what"]} if "what" in p else {})} for k, p in PADS.items() if not k.startswith("launcher")},
    "launchers": [{"id": s["id"], "name": s["name"], "pos": world([*s["local"], s["z"]]), "radius": s["radius"]} for s in LAUNCH],
    "road_width": 7.0,
    "roads": {k: [world(p) for p in v[::3].tolist() + ([v[-1].tolist()] if (len(v) - 1) % 3 else [])] for k, v in ROADS.items()},
    "openings": OPEN, "rock_above": cover,
    "bay": {"centre": world(B["centre"]), "radius": B["radius"], "mouth": world(MOUTH), "depth": B["depth"]},
    "coast": outline(0.0),
}
json.dump(meta, open(os.path.join(OUT, "fort_meta.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
np.savez_compressed(os.path.join(OUT, "fort_fields.npz"), h=h, dl=dl, bay=bay, flow=FLOW, road_d=road_d, north=north, holes=holes, runway_d=runway_d, pads=np.minimum.reduce(list(pad_d.values())), shelf=shelf)

# ---------------------------------------------------------------- what grows and lies where, colours
def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return a * (1 - t) + b * t


def C(*c):
    return np.array(c, np.float32)


gx, gy = np.gradient(ndimage.gaussian_filter(h, 0.8), SP)
slope = np.degrees(np.arctan(np.hypot(gx, gy)))
dl = signed(h > 0)
work_d = np.minimum.reduce([*pad_d.values(), runway_d])         # distance to everything that people built
_pave = np.minimum.reduce([rect_dist((-807.5, 737.5), (50, 215)), rect_dist((-852, 250), (52, 30)), rect_dist((-834, 740), (88, 30))])
work_d = np.minimum(work_d, np.maximum(_pave, 0))
_z1, _z2, _z3 = noise(14, 4, seed=301), noise(44, 3, seed=302), noise(180, 3, seed=303)
# worn ground ends in tongues, not at a ruler; on the pads patches of weeds stay between the tracks
_w4, _w5 = noise(9, 4, seed=311), noise(30, 3, seed=312)
used = np.maximum(ss(13, 1, work_d + 13 * _w4 + 12 * _w5) * (1 - 0.75 * ss(0.10, 0.34, _w5 + 0.5 * _w4) * (runway_d > 25)), ss(9.5, 4.0, np.minimum(road_d, side_d + 1.0) + 3.5 * _w4)).astype(np.float32)
hollow = np.zeros((N, N), np.float32)                          # > 0 in hollows, < 0 on ribs
for _s, _w in ((3, 0.5), (9, 0.8), (26, 0.7)):
    _dh = ndimage.gaussian_filter(h, _s) - h
    hollow += _w * np.clip(_dh / (0.35 * _s), -1.5, 1.5)
hollow = np.clip(hollow, -1.5, 1.5)
SAND = ss(3.4, 1.6, h + 1.4 * _z3) * ss(70, 25, dl + 60 * _z2) * ss(26, 14, slope) * (h > -30) * (1 - used * (h > 1.5))
SAND = np.where(h < 0.3, ss(34, 20, slope), SAND).astype(np.float32)
# bare rock and ash: steep, high, on the ribs; green climbs in the hollows of the lee side
LAVA = np.clip(ss(33, 41, slope + 10 * _z3) + ss(150, 215, h + 70 * _z1 - 45 * hollow + 30 * _z2) + ss(0.30, 0.55, _z1 - 0.35 * hollow) * ss(30, 60, h), 0, 1) * (h > 0.5) * (1 - SAND) * (1 - 0.9 * used * ss(9.5, 7, np.minimum(road_d, work_d)))
LAVA = np.maximum(LAVA, ss(50, 20, rect_dist((556, -330), (150, 190))) * ss(0.75, 1.1, np.hypot(*np.gradient(ndimage.gaussian_filter(h, 1.5), SP))))          # the cliff round the pen: dark basalt, no green cloth
WOOD = ss(-0.02, 0.20, _z1 * 0.7 + _z2 * 0.55 + 0.24 * hollow + 0.10 * north - 0.02) * ss(3.5, 7, h) * ss(205, 140, h) * ss(39, 30, slope) * (1 - 0.9 * LAVA) * (1 - SAND)
WOOD = WOOD * ss(16, 34, work_d) * ss(9, 17, road_d)
OPENL = np.clip(1 - WOOD - LAVA - SAND, 0, 1) * (h > 0)
GREEN = ss(-0.12, 0.22, 0.45 * _z2 + 0.5 * hollow + 0.3 * _z3 + 0.25 * _z1)
STREAM = ss(*np.percentile(FLOW[h > 2], [96.5, 99.4]), FLOW) * (h > 1.5) * (1 - used) if FLOW.max() > 0 else FLOW
col = mix(C(0.215, 0.178, 0.088), C(0.098, 0.112, 0.042), GREEN * 0.9)
col = mix(col, C(0.150, 0.098, 0.066), ss(0.10, 0.40, _z3 - 0.5 * _z2 - 0.2 * hollow) * 0.6)
col = mix(col, C(0.066, 0.076, 0.030), WOOD)
_bas = mix(C(0.058, 0.053, 0.050), C(0.092, 0.080, 0.070), ss(-0.15, 0.3, _z2 + 0.5 * _z3))
_bas = mix(_bas, C(0.108, 0.054, 0.036), ss(0.06, 0.34, noise(20, 4, seed=304)) * 0.35)         # rusty scoria
_bas = mix(_bas, C(0.140, 0.114, 0.086), ss(0.12, 0.40, noise(26, 4, seed=305)) * ss(70, 130, h) * 0.55)          # pale ash
_bas = mix(_bas, C(0.030, 0.028, 0.029), ss(0.15, 0.7, hollow) * 0.55)
col = mix(col, _bas, LAVA)
col *= (0.86 + 0.42 * _z3)[..., None]
_blk = np.clip(ss(0.16, 0.36, _z2 + 0.3 * _z3) + ss(-40, -5, bay) * 0.5 + north, 0, 1)
_beach = mix(C(0.400, 0.330, 0.235), C(0.245, 0.205, 0.155), _blk) * (0.62 + 0.38 * ss(0.2, 1.4, h) + 0.25 * _z3)[..., None]         # coral sand at the lagoon, dark where it is wet; black sand as streaks and in the bay
col = mix(col, _beach, SAND)
col = mix(col, C(0.120, 0.104, 0.082), STREAM * 0.8)
col = mix(col, mix(C(0.205, 0.160, 0.108), C(0.140, 0.118, 0.090), ss(-0.2, 0.25, _w5)) * (1 + 0.55 * _w4 + 0.35 * _z3)[..., None], used)
under = mix(C(0.330, 0.310, 0.255), C(0.150, 0.160, 0.140), ss(-2, -20, h) * 0.8 + ss(0.1, 0.4, _z2) * 0.5 * ss(-1, -4, h))
under = mix(under, C(0.075, 0.078, 0.066), north * 0.7 + ss(-20, 20, bay) * 0.5)
_rim = np.exp(-((sea_d / _rw - 1.0) / 0.16) ** 2) * shelf * (h < 0) * (bay < 0)
under = mix(under, C(0.110, 0.104, 0.080), _rim * (0.65 + 0.5 * _z2))
under = mix(under, _beach, ss(-1.4, -0.2, h))
col = np.where((h < 0)[..., None], under, col)


def tex_out(name, chans, size=2048):
    """every channel on its own: Pillow multiplies RGB with alpha before it resizes an RGBA image"""
    os.makedirs(os.path.join(OUT, "textures"), exist_ok=True)
    b = [Image.fromarray(np.ascontiguousarray((np.clip(c, 0, 1) * 255 + 0.5).astype(np.uint8).T), "L").resize((size, size), Image.BICUBIC) for c in chans]
    Image.merge("RGBA" if len(b) == 4 else "RGB", b).save(os.path.join(OUT, "textures", name))


_g = np.clip(col, 0, 1) ** (1 / 2.2)
tex_out("T_FortColor.png", [_g[..., 0], _g[..., 1], _g[..., 2], 1 - SAND])
# R canopy, G shade of the trees (written by fort_nature later), B gravel (roads, beds of the streams), A bare rock
ROADW = ss(5.4, 3.6, np.minimum(road_d, side_d + 0.6) + 1.2 * _z3)
tex_out("T_FortMasks.png", [WOOD, WOOD * 0.35, np.maximum.reduce([ROADW * 0.9, STREAM * 0.8, 0.6 * used * ss(0.02, 0.30, _w4 + 0.6 * _w5) * ss(16, 4, work_d)]), LAVA])
# where people paved, built or park nothing grows; on the earth of camp and motor pool little. T_FortTrack = distance to the middle of a road, left - right + (0.5 = on it, 0 and 1 = 9 m)
_hard = np.minimum.reduce([pad_d[k] - 3 for k in pad_d if k not in ("camp", "motorpool")] + [np.maximum(np.abs(X - RW["centre"][0]) - 26, np.abs(Y - RW["centre"][1]) - RW["length"] / 2 - 10), _pave, road_d - 5, side_d - 4, rect_dist((540, -330), (170, 80)), rect_dist((505, 330), (75, 60)), rect_dist((597.5, -297.5), (20, 20))])
sys.path.insert(0, HERE)
import fort_buildings_places as _bp
import fort_life_places as _lp
for _m, _x, _y, _yaw, _a, _b, _n in _bp.HOUSES:
    if _yaw % 180 == 90:
        _a, _b = _b, _a
    _hard = np.minimum(_hard, rect_dist((_x, _y), (2 * _a + 2, 2 * _b + 2)))
_x, _y, _a, _b = _lp.PARADE
_hard = np.minimum(_hard, rect_dist((_x, _y), (2 * _a + 3, 2 * _b + 3)))
_props = np.array([v[1:3] for v in _bp.PROPS])
_hard = np.minimum(_hard, np.maximum(cKDTree(_props).query(np.stack([X.ravel(), Y.ravel()], 1), workers=-1)[0].reshape(N, N) - 2.0, 0))
_lf = os.path.join(OUT, "fort_life.json")
if os.path.exists(_lf):
    _ll = np.concatenate([np.asarray(v, float)[:, :2] for v in json.load(open(_lf, encoding="utf-8"))["lines"].values() if len(v) > 1])
    _hard = np.minimum(_hard, np.maximum(cKDTree(_ll).query(np.stack([X.ravel(), Y.ravel()], 1), workers=-1)[0].reshape(N, N) - 3.0, 0))
_thin = np.minimum(pad_d["camp"], pad_d["motorpool"])
_grow = ss(0.5, 4, _hard) * (0.12 + 0.88 * ss(0, 10, _thin))
# the grass of the landscape does not know the openings: it hung down into the vault behind the blast door
_in = 1 - ss(6, 10, ndimage.distance_transform_edt(~holes) * SP)
# the points of a road are 6 m apart: measured to the nearest one the ruts ran in zigzag
_dn, _tn = [], []
for _l in _all:
    _c = np.cumsum(np.r_[0, np.hypot(*np.diff(np.asarray(_l)[:, :2], axis=0).T)])
    _f = CubicSpline(_c, np.asarray(_l)[:, :2])
    _s = np.arange(0, _c[-1], 0.4)
    _dn.append(_f(_s)); _tn.append(_f(_s, 1))
_dn, _tn = np.concatenate(_dn), np.concatenate(_tn)
_rt = (road_d * road_s).astype(np.float32)
_nr = road_d < 14
_P = np.stack([X[_nr], Y[_nr]], 1)
_k = cKDTree(_dn).query(_P, workers=-1)[1]
_v, _tk = _P - _dn[_k], _tn[_k]
_cr = _tk[:, 0] * _v[:, 1] - _tk[:, 1] * _v[:, 0]
_sg = np.where(_cr > 0, 1.0, -1.0)
if (_sg * road_s[_nr]).mean() < 0:
    _sg = -_sg
_rt[_nr] = np.hypot(*_v.T) * _sg
tex_out("T_FortCover.png", [OPENL * (1 - 0.8 * used) * _grow * (1 - _in), WOOD * ss(0.5, 4, _hard) * (1 - _in), SAND * ss(0.5, 4, _hard) * (1 - _in)])
# on its own and hardly compressed: beside three other channels the distance was only right to 0.6 m, and the ruts ran in waves
Image.fromarray(np.ascontiguousarray((np.clip(0.5 + np.where((side_d < road_d) & (road_d > 4.5), side_d * side_s, _rt) / 18, 0, 1) * 255 + 0.5).astype(np.uint8).T), "L").resize((2048, 2048), Image.BICUBIC).save(os.path.join(OUT, "textures", "T_FortTrack.png"))

# ---------------------------------------------------------------- preview
gx, gy = np.gradient(h, SP)
nz = 1 / np.sqrt(1 + gx * gx + gy * gy)
shade = np.clip((gx * 0.55 - gy * -0.45 + 0.75) * nz, 0, 1.3)           # light from the south-west
land_c = np.clip(col, 0, 1) ** (1 / 2.2) * 1.25 * np.clip(shade, 0.25, 1.3)[..., None]
sea_c = np.stack([np.interp(-h, (0, 4, 14, 40, 60), v) for v in ((0.35, 0.22, 0.10, 0.05, 0.03), (0.72, 0.60, 0.42, 0.26, 0.20), (0.70, 0.62, 0.50, 0.38, 0.32))], -1)
pic = np.where((h > 0)[..., None], land_c, sea_c)
for z in range(20, 260, 20):
    e = (h > z) != ndimage.binary_erosion(h > z)
    pic[e] *= 0.75
pic[road_d < 4] = (0.62, 0.55, 0.42)
pic[runway_d < 1] = pic[runway_d < 1] * 0.6 + 0.16
pic[holes] = (0.9, 0.0, 0.7)
im = Image.fromarray((np.clip(pic, 0, 1) * 255).astype(np.uint8)[::-1].copy())
dr = ImageDraw.Draw(im)
font = ImageFont.truetype("arial.ttf", 22)
px = lambda x, y: ((y + HALF) / SP, (HALF - x) / SP)
for k, p in PADS.items():
    (x, y), (sx, sy) = p["pos"], p["size"]
    p0, p1 = px(x + sx / 2, y - sy / 2), px(x - sx / 2, y + sy / 2)
    if k.startswith("launcher"):
        dr.ellipse([p0, p1], outline=(255, 70, 40), width=3)
    else:
        dr.rectangle([p0, p1], outline=(255, 235, 120), width=2)
    dr.text((p0[0], p0[1] - 24), f"{k} {p['z']:.0f}", font=font, fill="white", stroke_width=2, stroke_fill="black")
im.crop((380, 380, 1660, 1660)).save(os.path.join(OUT, "fort_preview.png"))
print("summit", meta["summit"], "launchers", [(s["name"], s["z"]) for s in LAUNCH], "rock", cover)
print("holes", int(holes.sum()), "quads; highest", round(float(h.max()), 1), "m")
