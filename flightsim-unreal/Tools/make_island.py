"""Isla Velocidad - island generator (heightmap, colour map, water depth, vegetation zones, POIs).

World: Unreal X = north, Y = east, metres, sea level 0. Landscape 4033 x 4033 vertices at 2.5 m
(10 km square, centred on the origin). Outputs in Tools/out/:
  island_height.r16     Unreal landscape heightmap (rows = Y, columns = X)
  island_meta.json      landscape placement, z scale, runway, POIs (village, crater, waterfall, cays, ...)
  island_preview.png    map with POIs (north up)
  textures/T_IslandColor.png  satellite-style albedo (RGB) + land mask (A)
  textures/T_WaterDepth.png   sqrt(depth / 30 m)
  zones/zones_a.png  RGBA = beach palms, lowland rainforest, dry forest, cloud forest
  zones/zones_b.png  RGBA = mangrove, grassland, plantation (cane/banana), lava + bare rock
Texture images: rows = Y, columns = X (same mapping as the landscape).
"""
import json
import sys
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

N = 4033
SPACING = 2.5
EXTENT = (N - 1) * SPACING          # 10080 m
HALF = EXTENT / 2
Z_SCALE = 280.0                     # +-716 m
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

coords = np.linspace(-HALF, HALF, N, dtype=np.float32)
X, Y = np.meshgrid(coords, coords, indexing="ij")   # [i = X(north), j = Y(east)]


def noise(cells, octaves=5, gain=0.5, seed=0):
    r = np.random.default_rng(seed)
    acc = np.zeros((N, N), np.float32)
    amp, tot = 1.0, 0.0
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


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = np.clip(((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy), 0, 1)
    return np.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


# ---------------------------------------------------------------- outline ---
VOLC = (600.0, 900.0)
Xw = X + noise(3, 5, seed=1) * 520
Yw = Y + noise(3, 5, seed=2) * 520
land = 1.0 - np.sqrt((Xw / 2650.0) ** 2 + (Yw / 3650.0) ** 2)


# Soft minimum / maximum (rounding ~100-200 m): with hard ones the shapes met in sharp corners, and the lagoon coast
# around the airport and the swamp ran in straight arcs with kinks (Henry: the swamp is "sehr eckig").
def _smin(a, b, k=0.04):
    return np.minimum(a, b) - k * np.log1p(np.exp(-np.abs(a - b) / k))


def _smax(a, b, k=0.03):
    return -_smin(-a, -b, k)



# the west spit used to reach past the edge of the 10 km map and was cut off in a straight line there (Henry: "Linie von
# gestern"); it now ends in a rounded, warped tip well inside the map
for (cx, cy, rx, ry, w) in ((-500, -3550, 660, 650, 0.9), (2300, 2900, 700, 650, 0.8), (-2900, -400, 500, 700, 0.6)):
    land = _smax(land, w * (1 - np.sqrt(((Xw - cx) / rx) ** 2 + ((Yw - cy) / ry) ** 2)))
BAYS = {"lagoon_bay": (-1900, -2100, 950), "north_bay": (2650, -700, 620), "east_cove": (250, 3650, 520), "south_bay": (-2650, 900, 640)}
for _k, (cx, cy, r) in enumerate(BAYS.values()):
    _bw = 110 * noise(16, 3, seed=167 + _k)     # the bay shores wind instead of following a circle
    land = _smin(land, ((np.hypot(Xw - cx, Yw - cy) + _bw) / r - 1.0) * 0.6, 0.05)

# runway plain: make sure there is land under it
RWY = {"center": [-650.0, -2700.0], "heading_deg": 30.0, "length": 1300.0, "width": 30.0, "elevation": 6.0}
rx, ry = RWY["center"]
hd = math.radians(RWY["heading_deg"])
lx = (X - rx) * math.cos(hd) + (Y - ry) * math.sin(hd)
ly = -(X - rx) * math.sin(hd) + (Y - ry) * math.cos(hd)
rd = np.hypot(np.maximum(np.abs(lx) - RWY["length"] / 2 - 150, 0), np.maximum(np.abs(ly) - 130, 0))
blend = 1 - ss(0, 260, rd)
# The plain around the runway is a rounded rectangle: where it reached the sea the coast and the swamp ran in straight
# lines with corners (Henry: the swamp is "sehr eckig"). Outside the flat core its edge now meanders (+-230 m).
_rdn = rd + ss(0, 140, rd) * (160 * noise(9, 3, seed=162) + 70 * noise(28, 2, seed=163))
blend_c = 1 - ss(0, 260, _rdn)
land = _smax(land, (blend_c - 0.02) * 0.3, 0.02)
# nothing ends at the map edge: land stays at least ~600 m inside it
_edge0 = HALF - np.maximum(np.abs(X), np.abs(Y))
land = np.minimum(land, (_edge0 - 900 + 300 * noise(7, 3, seed=161)) / 1500)

is_land = land > 0
coast_d_in = ndimage.distance_transform_edt(is_land) * SPACING
coast_d_out = ndimage.distance_transform_edt(~is_land) * SPACING
theta = np.arctan2(Y, X)                       # 0 = north, +90 deg = east

# ---------------------------------------------------------------- terrain ---
hills = noise(6, 6, seed=3)
ridged = 1 - np.abs(noise(4, 6, seed=4))
h = np.where(is_land, np.minimum(coast_d_in * 0.025, 2.0) + ss(60, 900, coast_d_in) * (25 + 35 * hills), 0).astype(np.float32)
vd = np.hypot(X - VOLC[0], Y - VOLC[1])
cone = 640 * np.clip(1 - vd / 2300, 0, 1) ** 1.9 * (0.88 + 0.18 * ridged)
crater_r = 210.0
h += np.where(is_land, cone, 0)
h -= 115 * ss(crater_r + 60, crater_r - 40, vd)
h += 18 * np.exp(-((vd - crater_r) / 50) ** 2)
PITON = (-2050.0, 1650.0)
h += 300 * np.clip(1 - np.hypot(X - PITON[0], Y - PITON[1]) / 260, 0, 1) ** 1.25 * (0.9 + 0.2 * ridged)
OBS = (2100.0, -1900.0)
h += 190 * np.clip(1 - np.hypot(X - OBS[0], Y - OBS[1]) / 1100, 0, 1) ** 2.0
luv = ss(0.2, 0.75, np.cos(theta - math.radians(95)))
# windward cliffs: height changes along the coast (10-80 m), steeper in places
_cf = 0.2 + 1.05 * ss(-0.35, 0.45, noise(9, 3, seed=401))
h += np.where(is_land, luv * (55 + 40 * hills) * _cf * ss(0, 30 + 25 * (1 - _cf), coast_d_in), 0)

BARR = []
angles = [200, 238, 168, 126, 83, 37, 334, 287]
canyon_mask = np.zeros((N, N), np.float32)
for k, ang in enumerate(angles):
    a = math.radians(ang)
    p0 = (VOLC[0] + 300 * math.cos(a), VOLC[1] + 300 * math.sin(a))
    p1 = (VOLC[0] + 4200 * math.cos(a), VOLC[1] + 4200 * math.sin(a))
    # meandering, not a straight spoke
    mx = noise(6, 3, seed=40 + k) * (340 if k else 160)
    # second, shorter meander (~400 m) so the gullies wind like real barrancas instead of spokes
    mx2 = noise(24, 2, seed=60 + k) * (45 if k == 0 else 85)
    my2 = noise(24, 2, seed=80 + k) * (45 if k == 0 else 85)
    d, t = seg_dist(X + mx + mx2, Y - mx + my2, p0[0], p0[1], p1[0], p1[1])
    wvar = 1.0 + 0.35 * noise(18, 2, seed=100 + k)
    width = (95 if k == 0 else 70 + 40 * (k % 3)) * wvar
    depth = (95 if k == 0 else (60 + 15 * (k % 3)) * 0.55) * ss(0.0, 0.12, t) * ss(1.0, 0.75, t) * (0.8 + 0.2 * wvar)
    prof = np.exp(-(d / (width * 0.55)) ** 2.4)
    # never cut below 2.5 m above sea level: gullies end in valleys / river mouths, not fjords
    cut = np.minimum(depth * prof, np.maximum(h - 2.5, 0) * 0.85)
    h -= np.where(is_land, cut, 0) * ss(0, 120, coast_d_in)
    canyon_mask = np.maximum(canyon_mask, prof * (depth > 5))
    if k == 1:
        WF_D, WF_ALONG = d, t * 3900.0
    if k == 0:
        CAN_D, CAN_T = d, t
    BARR.append({"from": list(p0), "to": list(p1), "width": float(95 if k == 0 else 70 + 40 * (k % 3)), "name": "canyon_run" if k == 0 else f"barranca_{k}"})

# waterfall: a 38 m step in barranca 1, on its meandering bed (1500 m from the crater centre)
along = WF_ALONG
d = WF_D
wstep = np.where((along > 1200) & (d < 160), 38 * ss(1200, 1230, along), 0) * ss(160, 60, d)
_wi = np.unravel_index(np.argmin(d + np.abs(along - 1205) * 2.0), d.shape)
WF = (float(X[_wi]), float(Y[_wi]))
h -= np.minimum(wstep, np.maximum(h - 3.0, 0))

h = np.where(blend > 0.01, h * (1 - blend) + RWY["elevation"] * blend, h)
VILLAGE = (-2350.0, -1000.0)   # flat coastal land at the lagoon bay (the old spot was in the bay)
vdist = np.hypot(X - VILLAGE[0], Y - VILLAGE[1])
vb = 1 - ss(250, 520, vdist)
# village ground: gentle, and above the beach band (otherwise the houses stand on sand)
h = np.where(is_land, h * (1 - vb * 0.75) + vb * 0.75 * np.clip(h, 2.5 + 2.8 * ss(60, 200, coast_d_in), 14), h)

# ---------------------------------------------------------------- sea floor ---
# the edge of the lagoon sector is warped: as a ray from the island centre it drew a straight line through the water
lagoon_side = ss(-0.2, 0.55, np.cos(theta - math.radians(-120) + 0.35 * noise(4, 3, seed=166)))
reef_w = 650 + 220 * noise(5, 3, seed=7)
# ---------------------------------------------------------------- erosion ---
# Hydraulic + thermal erosion (Tools/erosion.py) on a 10 m grid: winding, branching valleys,
# debris fans, natural ridges; the flow map marks stream beds for colours and vegetation.
import time as _time
sys.path.insert(0, HERE)
from erosion import erode as _erode
_t0 = _time.time()
_S = 4
# extra mid-scale relief so the water finds many paths (branching valleys instead of spokes)
_rel = (noise(22, 5, seed=301) * 28 + noise(60, 3, seed=302) * 8) * ss(15, 250, h) * (1 - vb) * (1 - np.clip(blend * 1.5, 0, 1))
h = np.where(is_land, h + _rel, h).astype(np.float32)
_lo = h[::_S, ::_S].astype(np.float32).copy()
_prot = np.clip(np.maximum(blend * 1.5, vb * 0.85), 0, 1)[::_S, ::_S]
_prot = np.maximum(_prot, ss(crater_r * 1.8, crater_r * 1.3, np.hypot(X - VOLC[0], Y - VOLC[1]))[::_S, ::_S])
_er, _flow = _erode(_lo, SPACING * _S, droplets=int(os.environ.get("ISLAND_DROPLETS", "2500000")), seed=5, protect=_prot)
_delta = ndimage.zoom(_er - _lo, _S, order=1)[:N, :N]
_delta = ndimage.gaussian_filter(_delta, 1.0)
h = np.where(is_land, np.maximum(h + _delta, np.minimum(h, 0.4)), h).astype(np.float32)
FLOW = ndimage.zoom(np.log1p(_flow), _S, order=1)[:N, :N]
FLOW = ndimage.gaussian_filter(FLOW, 1.5)
print("erosion", round(_time.time() - _t0, 1), "s, max change", round(float(np.abs(_delta).max()), 1), "m")

# ---------------------------------------------------------------- hero stamps (after the erosion) ---
# 1. waterfall: a sheer 30 m wall across barranca 1 with an amphitheatre and a plunge pool at its foot
# 9 m wide step: 6 m was about two grid cells, the slanted edge became scallops with a zigzag in the rock
_wall = ss(1196.5, 1205.5, WF_ALONG) * ss(130, 70, WF_D)
_pool = np.exp(-(((WF_ALONG - 1222) / 16.0) ** 2 + (WF_D / 26.0) ** 2))
h = np.where(is_land, h - np.minimum(_wall * 30 + _pool * 7, np.maximum(h - 2.0, 0)), h).astype(np.float32)
# 1b. real basin, outlet, brook and a channel above the lip (graphics R13: the pool was a disc on the meadow, because the
#     ground fell 17 m within 25 m from the foot of the wall). WN = distance from the cliff edge down the valley,
#     WA = along the edge; the edge runs s = -4.7 - 0.4 l (s along the valley heading, l across it).
_hd = math.radians(angles[1])
_ws = (X - WF[0]) * math.cos(_hd) + (Y - WF[1]) * math.sin(_hd)
_wl = -(X - WF[0]) * math.sin(_hd) + (Y - WF[1]) * math.cos(_hd)
_kn = math.hypot(1.0, 0.4)
WN = ((_ws + 4.7) + 0.4 * _wl) / _kn
WA = (_wl - 0.4 * (_ws + 4.7)) / _kn


def _wxy(n_, a_):
    """World x, y of edge coordinates (n, a)."""
    s_, l_ = (n_ - 0.4 * a_) / _kn - 4.7, (a_ + 0.4 * n_) / _kn
    return (WF[0] + s_ * math.cos(_hd) - l_ * math.sin(_hd), WF[1] + s_ * math.sin(_hd) + l_ * math.cos(_hd))


def _hat(x_, y_):
    return float(ndimage.map_coordinates(h, [[(x_ + HALF) / SPACING], [(y_ + HALF) / SPACING]], order=1)[0])


_near = np.hypot(X - WF[0], Y - WF[1]) < 260
_rim = min(_hat(WF[0] + 30 * math.cos(_hd) - l_ * math.sin(_hd), WF[1] + 30 * math.sin(_hd) + l_ * math.cos(_hd)) for l_ in (-6, -3, 0, 3, 6))
POOL_Z = _rim - 0.7
_bq = np.hypot((WN - 17.0) / 17.5, WA / 15.0) * (1 + 0.16 * noise(420, 2, seed=611))
_bt = np.where(_bq < 1, POOL_Z - 3.0 * (1 - _bq ** 2), POOL_Z + (_bq - 1) * 14.0)      # banks of about 40 degrees
_bw = ss(0.5, 3.5, WN) * _near
h = np.where(_bt < h, h * (1 - _bw) + _bt * _bw, h).astype(np.float32)
# channel above the lip, winding a little
LIP_Z = _hat(*_wxy(-4.0, 0.0)) - 2.5
_ca = np.abs(WA - 2.0 * np.sin(np.clip(-WN, 0, 200) / 11.0))
_ct = LIP_Z - 0.9 + 0.07 * np.maximum(-WN, 0) + 0.10 * _ca ** 2      # water at LIP_Z: 0.9 m deep, 6 m wide
_cw = ss(-75, -45, WN) * ss(3.0, 0.5, WN) * ss(22, 14, _ca) * _near
h = np.where(_ct < h, h * (1 - _cw) + _ct * _cw, h).astype(np.float32)
WF_TOP = []
for _n in range(0, 61, 3):
    _a = 2.0 * math.sin(_n / 11.0)
    _x, _y = _wxy(-float(_n), _a)
    WF_TOP.append([_x, _y, LIP_Z + 0.07 * _n])
# brook: from the outlet, always towards the lowest ground ahead, within 70 degrees of the valley direction
_hs = ndimage.gaussian_filter(np.where(_near, h, 0), 1.0) / np.maximum(ndimage.gaussian_filter(_near.astype(np.float32), 1.0), 1e-3)
_h0, h = h, _hs
_x, _y = WF[0] + 27 * math.cos(_hd), WF[1] + 27 * math.sin(_hd)
_z, _dir, WF_BROOK = POOL_Z - 0.7, _hd, []
for _k in range(60):
    WF_BROOK.append([_x, _y, _z])
    _opt = []
    for _da in np.radians(np.arange(-40, 41, 10)):
        _d2 = _dir + float(_da)
        if abs((_d2 - _hd + math.pi) % (2 * math.pi) - math.pi) > math.radians(70):
            continue
        _opt.append((_hat(_x + 7 * math.cos(_d2), _y + 7 * math.sin(_d2)) + 0.25 * abs(float(_da)), _d2))
    _dir = min(_opt)[1]
    _x, _y = _x + 2.5 * math.cos(_dir), _y + 2.5 * math.sin(_dir)
    _z = min(_z - 0.02, _hat(_x, _y) - 1.2)                                             # the bed never rises
h = _h0
# the bed falls in steps: short pools, then a drop within one grid cell
_k, _srng = 3, np.random.default_rng(12)
while _k < len(WF_BROOK) - 4:
    _m = 2 if WF_BROOK[_k][2] - WF_BROOK[_k + 2][2] > 1.6 else int(_srng.integers(2, 5))
    _zl = min(WF_BROOK[_k + _m - 1][2], WF_BROOK[_k - 1][2] - 0.05)
    for _j in range(_m):
        WF_BROOK[_k + _j][2] = _zl - 0.02 * _j
    _k += _m
_dist = np.full(h.shape, 1e3, np.float32)
_bed = np.zeros(h.shape, np.float32)
for (_x0, _y0, _z0), (_x1, _y1, _z1) in zip(WF_BROOK[:-1], WF_BROOK[1:]):
    _t = np.clip(((X - _x0) * (_x1 - _x0) + (Y - _y0) * (_y1 - _y0)) / 6.25, 0, 1)
    _d = np.hypot(X - _x0 - _t * (_x1 - _x0), Y - _y0 - _t * (_y1 - _y0))
    _m = _d < _dist
    _dist = np.where(_m, _d, _dist)
    _bed = np.where(_m, _z0 + _t * (_z1 - _z0), _bed)
_wf_q, _wf_d = _bq, _dist
_t = _bed + 0.12 * _dist ** 2                                                         # water 0.7 m above the bed: 4.8 m wide
_w = ss(12, 7, _dist)
h = np.where(_t < h, h * (1 - _w) + _t * _w, h).astype(np.float32)
# wet gravel: beds and a strip of bank with a ragged outline (channel B of T_IslandMasks)
_wn = 1 + 0.35 * noise(700, 2, seed=612)
WETBED = np.maximum.reduce([ss(1.30, 1.06, _bq * (0.9 + 0.1 * _wn)) * ss(0.0, 2.0, WN), ss(5.2, 3.0, _dist * _wn),
                            ss(6.0, 3.6, _ca * _wn) * ss(-62, -50, WN) * ss(2.0, 0.0, WN)]) * _near
print(f"waterfall: lip {LIP_Z:.1f} m, pool {POOL_Z:.1f} m, brook to {WF_BROOK[-1][2]:.1f} m")
# 2. canyon run: deeper and narrower in its middle part, for flying below the rim
_can = np.exp(-(CAN_D / 42.0) ** 2.4) * ss(0.12, 0.25, CAN_T) * ss(0.8, 0.62, CAN_T)
h = np.where(is_land, h - np.minimum(_can * 45, np.maximum(h - 4.0, 0)), h).astype(np.float32)
STAMP_ROCK = np.maximum(_wall * ss(120, 60, WF_D), _can * 0.8)
# 3. volcano cone: the erosion is blocked near the crater (fully to 1.3 r, fading out at 1.8 r), which left a smooth
#    cone. Winding V-shaped gullies with sharp ribs between them, plus an uneven rim (critic R9.4, motif 05).
_va = np.arctan2(Y - VOLC[1], X - VOLC[0])
_vw = 0.07 * noise(30, 2, seed=501) + 0.015 * noise(160, 2, seed=502)     # gentle bends (0.3 rad curled like wax)
VGULLY = np.zeros((N, N), np.float32)
for _k, _amp, _ph in ((11, 0.50, 0.4), (19, 0.32, 1.7), (31, 0.18, 2.9)):  # whole numbers: no seam around the cone
    VGULLY += _amp * (1 - np.arcsin(np.abs(np.sin(_k * (_va + _vw) + _ph))) / (math.pi / 2))   # sharp valleys and ribs
VCONE = ss(crater_r + 10, crater_r + 90, vd) * ss(820, 480, vd) * is_land
_rim = np.exp(-((vd - crater_r - 5) / 40.0) ** 2) * is_land
# the gullies are deep on some sides and almost missing on others (the even set looked turned on a lathe, R17)
_gs = np.clip(0.75 + 1.1 * noise(18, 2, seed=507), 0.12, 1.6)
h = (h - VCONE * (VGULLY * 8 * _gs * (0.75 + 0.5 * noise(60, 2, seed=504)) + 3.5 * noise(500, 2, seed=505))
     + _rim * 14 * noise(120, 3, seed=503)).astype(np.float32)
# breaches in the rim (at most 18 m: the lowest rim was 561 m, the lake is at 532 m)
for _ang, _wid, _dep in ((0.55, 0.17, 18.0), (1.75, 0.07, 9.0), (2.65, 0.11, 13.0), (4.05, 0.24, 16.0), (5.25, 0.08, 11.0)):
    _da = np.abs((_va + 0.10 * noise(90, 2, seed=508) - _ang + math.pi) % (2 * math.pi) - math.pi)
    h = (h - _dep * np.exp(-(_da / _wid) ** 4) * np.exp(-((vd - crater_r - 45) / 48.0) ** 2) * is_land).astype(np.float32)
# a few broken rock ledges on the inner wall: only in patches, 11 m apart with a strongly bent base height
# (even 9 m steps all around looked like an open-pit mine)
_lm = ss(192, 204, vd) * ss(262, 246, vd) * ss(0.02, 0.30, noise(70, 2, seed=512))
_lh = h + 16 * noise(60, 2, seed=509) + 4 * noise(260, 2, seed=514)
h = (h - (_lh % 11.0) * 0.42 * ss(0.15, 0.7, (_lh % 11.0) / 11.0) * _lm).astype(np.float32)
# crater bowl: the cut above only shifted the cone down, its tip still stood in the middle (596 m) and the lake disc
# floated ~37 m above the moat around it. Flat floor, lake filled up to the crater walls.
CRATER_LAKE = 532.0
_bowl = ss(205, 130, vd)
h = (h * (1 - _bowl) + (514 + 5 * noise(90, 2, seed=506)) * _bowl).astype(np.float32)
# lake bed: 0.2 m at the shore, about 3 m on a 30 m wide shelf, then down to 27 m (it was 18 m deep almost everywhere,
# so the water had one colour, critic R16)
# shore no longer a circle (content R11-R13, graphics K2): the shore radius varies with the angle (smooth periodic
# lobes), a rocky spur reaches 45 m into the lake on the north-west side, and the shelf is wider on the east
_th = np.arctan2(Y - VOLC[1], X - VOLC[0])
_lob = (0.55 * np.sin(2 * _th + 0.7) + 0.35 * np.sin(3 * _th + 2.1) + 0.25 * np.sin(5 * _th + 4.0) + 0.15 * np.sin(7 * _th + 1.3))
_spur = np.exp(-((np.angle(np.exp(1j * (_th - math.radians(135)))) / math.radians(9)) ** 2) * (205.0 / np.maximum(vd, 60.0)) ** 2)
_shore = 205.0 - 16.0 * np.maximum(_lob, 0) - 45.0 * _spur
_ls = vd + 10 * noise(60, 2, seed=615) + (205.0 - _shore) + 14.0 * np.cos(_th - math.radians(-20))
_lbed = CRATER_LAKE - 0.2 - 3.0 * ss(204, 172, _ls) - 24.0 * ss(176, 80, _ls)
_lw = ss(_shore + 3, _shore - 7, vd)
h = (h * (1 - _lw) + _lbed * _lw).astype(np.float32)
# the land between the new shore and the old circle: a low beach / rock shelf rising from the water to the wall,
# blended softly (a hard mask cut the spur out as a square notch, lake153)
_lt = CRATER_LAKE + 0.4 + np.maximum(vd - _shore, 0) * 0.3 + 4.0 * _spur * ss(_shore, _shore + 30, vd)
_lw2 = ss(_shore - 4, _shore + 4, vd) * ss(214, 204, vd) * ss(204.5, 200, _shore)
h = np.maximum(h, h * (1 - _lw2) + _lt * _lw2).astype(np.float32)
# pale sediment on the shelf fading out over the last 2.4 m of depth: at the waterline it shone through almost no water as a bright
# green seam (graphics R21 K3); there the darker wet bed meets the shore
LAKE_RIM = ss(CRATER_LAKE - 6.0, CRATER_LAKE - 2.5, h) * ss(CRATER_LAKE - 0.3, CRATER_LAKE - 2.4, h) * (vd < 230)

lt = coast_d_out / reef_w
lagoon_floor = -1.2 - 2.6 * ss(0, 0.35, lt) + 0.7 * noise(30, 3, seed=8)
# continuous profile (no steps): lagoon floor -> reef crest (-0.4 m) -> fore-reef slope into the deep
reef = np.exp(-((lt - 1.0) / 0.06) ** 2)
beyond = -1.5 - np.minimum(np.maximum(coast_d_out - reef_w, 0) * 0.07, 48)
base = lagoon_floor * (1 - ss(1.0, 1.2, lt)) + beyond * ss(1.0, 1.2, lt)
# The crest is broken into heads and channels: a uniform ridge at -0.4 m showed as one even, glowing cyan band from
# the air, whatever the foam did (graphics G1 / R8.1). `reef` itself stays the smooth line (surf sound points).
_rw = 0.06 * (1.0 + 0.55 * np.clip(noise(70, 2, seed=141) * 1.6, -1, 1))          # width varies over ~140 m
_rgap = ss(-0.22, 0.18, noise(45, 2, seed=142))                                    # channels, ~220 m apart
_rtop = -1.1 - 1.3 * (0.5 + 0.5 * np.clip(noise(160, 2, seed=143) * 1.5, -1, 1))    # crest 1.1 .. 2.4 m deep
lag = base + np.exp(-((lt - 1.0) / _rw) ** 2) * _rgap * np.maximum(_rtop - base, 0)
# surf: only on the seaward side of the crest, torn (at least 40 % gaps), 0 .. 1.5 x wide
_sw = 0.016 * np.clip(0.75 + 1.1 * noise(130, 2, seed=144), 0.05, 1.5)
SURF = np.exp(-((lt - 1.03) / _sw) ** 2) * ss(0.02, 0.30, noise(190, 2, seed=145)) * _rgap * lagoon_side * (~is_land)
open_sea = -np.minimum(coast_d_out * 0.06, 50) - 0.8 - luv * ss(0, 30, coast_d_out) * 12
sea = lag * lagoon_side + open_sea * (1 - lagoon_side)
# The heightmap ends 5040 m from the centre and the lagoon shelf in the south-west ran right up to that edge: the
# turquoise water stopped in a straight line, and the surf mask, clamped at the texture border, drew a white streak
# out to the horizon (Henry, view from the airport spit). The shelf now drops into deep water over the last 900 m.
_edge = HALF - np.maximum(np.abs(X), np.abs(Y))
_ew = ss(900, 300, _edge)
sea = sea * (1 - _ew) + np.minimum(sea, -38 - 6 * noise(120, 2, seed=151)) * _ew
SURF = SURF * ss(350, 800, _edge)
h = np.where(is_land, h, sea)
shore = np.where(is_land, coast_d_in, -coast_d_out)
beachy = 1 - luv
w_ = beachy * ss(60, 0, np.abs(shore))
h = np.where(np.abs(shore) < 60, h * (1 - w_) + w_ * shore * 0.03, h)

CAYS = {"castaway_cay": (-3700, -3300, 120), "skull_cay": (-4300, -1700, 160), "throne_cay": (3900, -2600, 110),
        "turtle_cay": (-4000, 1800, 140), "hammock_cay": (-2600, -4200, 90)}
cn = noise(40, 2, seed=9)
cn2 = noise(90, 2, seed=19)   # ~110 m lobes on the cay outline
for (cx, cy, r) in CAYS.values():
    _cr = np.hypot(X - cx, Y - cy)
    _cf = 1 + 0.3 * cn + 0.6 * cn2                               # irregular outline, not an ellipse (graphics R5.3)
    # further out the noise may only push the shelf down: low values made lone shallow spots 350-540 m away in deep
    # water, bright cyan patches like decals (graphics R18)
    _cf = _cf + (np.maximum(_cf, 1.0) - _cf) * ss(2.3 * r, 3.1 * r, _cr)   # the Electra wreck lies at 2.2 r
    cd = _cr * _cf
    # shelf that keeps falling into the deep sea: the old one ended in a ~40 m wall at 2.5 r, whose grid-stepped face
    # showed through the water as a ring of dark stripes (graphics G4)
    h = np.maximum(h, -1.5 - (cd / r - 1) * 2 - np.maximum(cd / r - 1.5, 0) ** 2 * 8)
    h = np.maximum(h, 2.6 - (cd / r) ** 2 * 3.4 + 0.6 * cn * (cd < r))

# 3. sea stacks off the windward cliffs
_rng_s = np.random.default_rng(23)
_cand = np.argwhere((luv[::8, ::8] > 0.55) & (coast_d_out[::8, ::8] > 35) & (coast_d_out[::8, ::8] < 110))
_stacks = []
for _k in _rng_s.permutation(len(_cand))[:400]:
    _i, _j = _cand[_k] * 8
    _x, _y = float(X[_i, _j]), float(Y[_i, _j])
    if all((_x - a) ** 2 + (_y - b) ** 2 > 350 ** 2 for a, b in _stacks):
        _stacks.append((_x, _y))
    if len(_stacks) >= 9:
        break
_stack_n = noise(450, 2, seed=77)     # ~22 m lobes: jagged outlines instead of smooth cones (graphics G7)
for _x, _y in _stacks:
    _r = _rng_s.uniform(12, 28)
    _hgt = _rng_s.uniform(18, 55)
    _d = np.hypot(X - _x, Y - _y) * (1 + 0.25 * noise(40, 2, seed=int(_x) % 97) + 0.45 * _stack_n)
    _p = np.clip(1 - (_d / (_r * 2.2)) ** 6, 0, 1)            # steep walls, flat-ish top
    _t = _hgt * _p
    _t = _t - (_t % 4.0) * 0.6 * ss(0.3, 0.7, _p)             # 4 m ledges (layered basalt)
    h = np.maximum(h, np.where(_d < _r * 2.2, _t - 2, -1e3)).astype(np.float32)
print("sea stacks", len(_stacks))
# 4. valleys, ravines and ridges cut by running water (Tools/terrain_relief.py): from the crater rim down to the plain, where
# they end as shallow dry washes. The coast, the runway, the village, the jeep course, the waterfall, the lake, the swamp
# and the ground under single buildings and under the review cameras stay as they are.
import cone_erosion
from terrain_relief import island_relief
_vpt = lambda x_, y_, r_in, r_out: ss(r_out, r_in, np.hypot(X - x_, Y - y_))      # noqa: E731
RELIEF_KEEP = np.maximum.reduce([
    np.clip(blend_c * 1.5, 0, 1), 1 - ss(560, 760, vdist), ss(236, 218, vd), _vpt(WF[0], WF[1], 300, 380), _vpt(WF[0] - 160, WF[1] - 260, 150, 260),
    ss(230, 190, np.abs(Y + 1640)) * ss(170, 130, np.abs(X - 600)),
    _vpt(OBS[0], OBS[1], 70, 140), _vpt(1250, 2050, 45, 90), _vpt(2600, 3350, 90, 160), _vpt(700, 3980, 120, 200)]
    + [_vpt(x_, y_, 18, 45) for x_, y_ in ((1090, -2000), (600, -1500), (-200, 300), (-200, 500), (940, 885), (1293, 2064), (2144, -1859))]
    + [_vpt(c_[0], c_[1], c_[2] * 3, c_[2] * 4) for c_ in CAYS.values()]).astype(np.float32)
_h0 = h
h, FLOW = island_relief(h, SPACING, RELIEF_KEEP, (h <= 2.0) | (vd < 205))
h = np.where(is_land & (_h0 > 5), h, _h0).astype(np.float32)
print("relief: cut", np.round(np.percentile((_h0 - h)[_h0 > 5], [1, 10, 50, 90, 99]), 1), "m, changed cells below 5 m:", int(((h != _h0) & (_h0 <= 5)).sum()))
del _h0
# (from here on nothing changes the drainage of the plain)
# the slopes of the basin and of the gorge are benches of rock like the cliff: faces of 3 to 6 m, between them narrow steps with soil
# (Content/Python/rocks.py sets the scanned rock into the faces)
_gy, _gx = np.gradient(ndimage.gaussian_filter(np.where(_near, h, 0), 1.5), SPACING)
_bm = _near * ss(0.36, 0.60, np.hypot(_gx, _gy)) * ss(1.25, 1.0, np.hypot(_gx, _gy)) * ss(0.5, 3.0, WN) * ss(112, 88, WN) * ss(82, 64, np.abs(WA)) * ss(1.10, 1.40, _wf_q) * ss(3.6, 6.0, _wf_d)
_bend = 3.4 * noise(190, 2, seed=613) + 0.05 * WA
_t = (h + _bend) / 6.0
_f = _t - np.floor(_t)
h = (h + _bm * np.clip(0.80 + 0.8 * noise(240, 2, seed=615), 0.25, 1.0) * 6.0 * (ss(0.52, 0.94, _f) - _f)).astype(np.float32)
del _gx, _gy, _bm, _bend, _f
# the even set of furrows around the cone almost goes again: they only led the water, the ravines come from cone_erosion below
h = (h + VCONE * VGULLY * 5.5 * _gs * (0.75 + 0.5 * noise(60, 2, seed=504)) * (1 - RELIEF_KEEP)).astype(np.float32)
# the crater rim: broken crags and notches instead of a smooth bead (ridged noise, sharp upwards)
_rg = 1 - np.abs(noise(110, 2, seed=660)) * 2.6 - np.abs(noise(260, 2, seed=661)) * 1.2
_crag = np.exp(-((vd - 238 - 14 * noise(60, 2, seed=662)) / 30.0) ** 2) * ss(214, 226, vd) * is_land
h = (h + _crag * (10.0 * _rg - 5.0)).astype(np.float32)
# buttresses and gullies between them on the upper cone, where the streams are still small
_bt = np.clip(1 - np.abs(noise(75, 3, seed=663)) * 3.2, -0.6, 1.0)
h = (h + ss(240, 290, vd) * ss(760, 420, vd) * is_land * 9.0 * _bt * (1 - RELIEF_KEEP)).astype(np.float32)
# the rim stands well above the lake, at an uneven height, with one breach to the west-south-west; the inside is a steep wall
_ang = np.arctan2(Y - VOLC[1], X - VOLC[0])
_da = np.abs((_ang + 1.35 + math.pi + 0.16 * noise(60, 2, seed=667)) % (2 * math.pi) - math.pi)
_rim = np.clip(0.62 + 1.35 * noise(44, 2, seed=665) + 0.25 * noise(130, 2, seed=668), 0.08, 1.35) * ss(0.10, 0.42, _da) + 0.06
h = (h + 58.0 * _rim * ss(212, 236, vd + 9 * noise(130, 2, seed=666)) * ss(470, 262, vd) * is_land).astype(np.float32)
_b = ss(0.36, 0.14, _da) * ss(206, 217, vd) * ss(340, 268, vd) * is_land
h = (h * (1 - _b) + np.minimum(h, 536.0) * _b).astype(np.float32)
# noise finer than two grid cells became a saw blade of single triangles along the rim
_sm = ss(208, 222, vd) * ss(420, 330, vd)
h = (h * (1 - _sm) + ndimage.gaussian_filter(h, 1.6) * _sm).astype(np.float32)
# the wall inside breaks into ledges, and scree fans lean against its foot
_in = ss(208, 214, vd) * ss(262, 246, vd) * is_land * ss(534, 540, h)
_t = h / 13.0 + 0.9 * noise(90, 2, seed=675)
_s = np.floor(_t)
h = (h + _in * 13.0 * (_s + ss(0.50, 0.95, _t - _s) - _t) * np.clip(0.75 + 0.9 * noise(70, 2, seed=676), 0.25, 1.0)).astype(np.float32)
_fan = 30.0 * ss(0.0, 0.34, noise(46, 2, seed=677)) * (1 - _b)
_fr = 208.0 - 17.0 * ss(0.10, 0.50, noise(46, 2, seed=677)) * (1 - _b) - 3.0 * np.clip(noise(260, 2, seed=678), 0, 1)     # the larger falls reach into the lake
_fz = 532.0 + np.minimum(0.72 * np.maximum(vd - _fr, 0), _fan) + 0.7 * noise(620, 2, seed=679) * ss(0, 8, vd - _fr)
_fw = ss(-1, 2, vd - _fr) * ss(262, 250, vd) * (_fan > 1.0)
h = np.where((_fw > 0) & (_fz > h), h * (1 - _fw) + _fz * _fw, h).astype(np.float32)
del _in, _fan, _fz, _fw, _fr
# lava flows on the upper cone: lobes that end in steps of 2 to 3 m, and cracks between their slabs
_lv = ss(250, 285, vd) * ss(900, 640, vd) * is_land * (1 - RELIEF_KEEP)
_t = noise(120, 2, seed=670) * 3.0 + vd / 90.0 + 0.30 * noise(620, 2, seed=674)       # ragged fronts
_lw = 0.08 + 0.92 * ss(0.02, 0.38, noise(34, 2, seed=673))                              # they come and go: a step all around would look like a map
_s = np.floor(_t)
_s = _s + ss(0.80, 0.98, _t - _s) - _t
h = (h + _lv * (4.0 * _s * _lw - 1.6 * ss(0.05, 0.0, np.abs(noise(190, 2, seed=671))))).astype(np.float32)
# water on the open cone (Tools/cone_erosion.py): gullies that branch, sharp ribs, hard flows as steps, scree under them
_gk = is_land * (1 - RELIEF_KEEP) * ss(200, 260, h) * ss(236, 262, vd) * ss(1180, 860, vd)
_ci, _cj = int(round((VOLC[0] + HALF) / SPACING)), int(round((VOLC[1] + HALF) / SPACING))     # first axis = X
_cr = int(1230 / SPACING)
_cut = (slice(_ci - _cr, _ci + _cr), slice(_cj - _cr, _cj + _cr))
_hn, _ar, _sc = cone_erosion.erode(h[_cut], _gk[_cut].astype(np.float32), SPACING, lambda w, s: noise(EXTENT / w, 2, seed=700 + s)[_cut] * 1.6)
GULLY, SCREE, CATCH = (np.zeros((N, N), np.float32) for _ in range(3))
GULLY[_cut] = np.clip((ndimage.gaussian_filter(_hn, 9) - _hn) / 6.0, 0, 1) * _gk[_cut]
SCREE[_cut] = np.clip(_sc / 40.0, 0, 1) * _gk[_cut]
CATCH[_cut] = np.clip((_ar - 6.5) / 2.5, 0, 1) * _gk[_cut]
print("cone: cut", np.round(np.percentile((h[_cut] - _hn)[_gk[_cut] > 0.5], [1, 10, 50, 90, 99]), 1), "m")
h[_cut] = _hn
del _hn, _ar, _sc, _gk
# ridges and valleys stand out more on the open cone and in the forest below it: what is there is deepened, the shape of the mountain stays.
# (not at the look-out on the lava, whose field of blocks was laid out for its ground, and not below 45 m, where roads and buildings are)
_am = is_land * (1 - RELIEF_KEEP) * ss(275, 330, vd) * ss(2300, 1700, vd) * ss(45, 120, h) * (1 - _vpt(985, 910, 95, 165))
_hp = np.where(is_land, h, 0) - ndimage.gaussian_filter(np.where(is_land, h, 0), 16)
_hq = ndimage.gaussian_filter(np.where(is_land, h, 0), 16) - ndimage.gaussian_filter(np.where(is_land, h, 0), 44)
_dz = np.clip(0.55 * _hp, -9, 9) + np.clip(0.60 * _hq, -13, 13)
h = (h + _am * np.where(_dz > 0, _dz, 1.15 * _dz)).astype(np.float32)
print("ridges and valleys: +-", np.round(np.percentile((_am * _dz)[_am > 0.5], [1, 10, 50, 90, 99]), 1), "m")
del _am, _hp, _hq, _dz
# drainage lines of the dry plain: narrow beds with a broken edge in the shallow washes
_gu = ss(0.10, 0.45, ndimage.gaussian_filter(ss(10.2, 11.4, FLOW), 1.4)) * ss(9, 15, h) * ss(150, 90, h) * ss(700, 900, vd) * (1 - RELIEF_KEEP) * is_land
h = (h - 1.5 * _gu).astype(np.float32)
del _ang, _da, _rim, _b, _lv, _lw, _t, _s, _gu
# steep coast: not steeper than the 2.5 m grid can draw. The former step from the sea to 15 m in one cell became a row of teeth
# (a "fence") seen from the volcano; now a broken slope of 35 to 50 degrees
# (the distance is smoothed: measured from single cells it made a row of ribs, seen from the sea below the lighthouse)
_cds = ndimage.gaussian_filter(coast_d_in, 2.2)
_cap = _cds * (0.72 + 0.5 * np.clip(noise(90, 3, seed=664), -0.5, 0.9)) + 0.3
_cc = np.maximum(1 - RELIEF_KEEP, _vpt(2600, 3350, 260, 330) * ss(62, 50, _cds)) * ss(75, 45, coast_d_in) * is_land
h = np.where(h > _cap, h * (1 - _cc) + _cap * _cc, h).astype(np.float32)
# the palm beach in the north: the sand ran level to the water and broke off there as a step; now it falls gently to the waterline
_sh = 0.05 + 0.17 * _cds + 0.022 * np.maximum(_cds - 7, 0) ** 2
_cb = _vpt(-1640, 3240, 70, 170) * is_land
h = np.where(h > _sh, h * (1 - _cb) + _sh * _cb, h).astype(np.float32)
# the headland of the lighthouse ends in a cliff of about 20 m
_ce = ndimage.gaussian_filter(_cds, 2.0) + 7.0 * noise(120, 2, seed=678) + 3.0 * noise(330, 2, seed=679)
_ct = (21.5 + 3.0 * noise(60, 2, seed=680)) * ss(3.5, 17.0, _ce)       # over five cells: over two it was a row of teeth
_cl = _vpt(2600, 3350, 125, 210) * is_land
h = np.where(_ct > h, h * (1 - _cl) + _ct * _cl, h).astype(np.float32)
del _ce, _ct, _cl
# the review camera on the lava stands on fixed ground
_i, _j = int(round((940.0 + HALF) / SPACING)), int(round((885.0 + HALF) / SPACING))
h = (h + (511.7 - float(h[_i - 2:_i + 3, _j - 2:_j + 3].max())) * _vpt(940, 885, 12, 110)).astype(np.float32)
# level ground under the SPEEDSEAT logo in the cane field (places.py: 0.38/0.93 x 520 m from the village, yaw -68, the
# text runs along 22 deg): the 0.1 m thin letters lay flat at the mean height while the meadow rose 3 m along them, so
# only "DSEAT" showed (graphics R14, backlog 58)
_lgx, _lgy, _lga = VILLAGE[0] - 0.38 * 520, VILLAGE[1] + 0.93 * 520, math.radians(22.0)
_lgu = (X - _lgx) * math.cos(_lga) + (Y - _lgy) * math.sin(_lga)
_lgv = -(X - _lgx) * math.sin(_lga) + (Y - _lgy) * math.cos(_lga)
_lgd = np.hypot(np.maximum(np.abs(_lgu) - 118, 0), np.maximum(np.abs(_lgv) - 20, 0))
_lgw = 1 - ss(0, 35, _lgd)
_lgt = float(np.median(h[_lgd == 0]))
h = np.where(is_land, h * (1 - _lgw) + _lgt * _lgw, h).astype(np.float32)
print(f"cane logo ground levelled at {_lgt:.1f} m")
# terrace for the SPEEDSEAT letters on the volcano flank (places.py reads pois.letters): the 200 m long text stood at
# the lowest point of a slope that rose 50 m along it, so SPEE was buried and only DSEAT showed (content R10.5).
# Turned closer to the contour (11 m instead of 52 m along it) and set on a levelled shelf.
LETTERS = (VOLC[0] - 0.62 * 950, VOLC[1] - 0.62 * 950, 37.0)
_la = math.radians(LETTERS[2] + 90)
_lu = (X - LETTERS[0]) * math.cos(_la) + (Y - LETTERS[1]) * math.sin(_la)
_lv = -(X - LETTERS[0]) * math.sin(_la) + (Y - LETTERS[1]) * math.cos(_la)
_ld = np.hypot(np.maximum(np.abs(_lu) - 108, 0), np.maximum(np.abs(_lv) - 10, 0))
_lw2 = 1 - ss(0, 58 + 22 * noise(60, 2, seed=690), _ld)
_lt = float(np.median(h[_ld == 0])) + 9.0          # a shelf that stands out of the forest: from the headland the trees below hid the T
h = np.where(is_land, h * (1 - _lw2) + _lt * _lw2, h).astype(np.float32)
print(f"letters terrace at {_lt:.1f} m")
# ---------------------------------------------------------------- mangrove swamp ---
# Henry: the mangroves should be "properly swampy". On the lagoon coast the low land behind the shore sinks to a tidal mud
# flat around sea level with low hummocks, cut by winding, branching tidal creeks that the sea fills. Only lowered, never
# raised; the village, the airport and the cays stay as they are.
_cdi = ndimage.distance_transform_edt(h > 0) * SPACING
_cdo = ndimage.distance_transform_edt(h <= 0) * SPACING
_zn = noise(10, 4, seed=21) * 0.5 + 0.5   # the same field the mangrove zone uses below
# the inland edge varies (0 .. 700 m from the shore) so the swamp frays into meadow and palms instead of a band
_sww = 450 * noise(14, 3, seed=164)
SWAMP = (lagoon_side * ss(0.3, 0.5, _zn) * ss(480 + _sww, 220 + _sww, _cdi) * ss(160, 40, _cdo) * (1 - blend_c * 0.97) * (1 - vb)
         * ss(700, 950, np.hypot(X - VILLAGE[0], Y - VILLAGE[1])) * ss(15.0, 7.0, h)).astype(np.float32)
for _c in CAYS.values():
    SWAMP *= ss(_c[2] + 60, _c[2] + 160, np.hypot(X - _c[0], Y - _c[1]))
_n1 = np.abs(noise(55, 3, seed=801))
_n2 = np.abs(noise(130, 2, seed=802))
CREEK = np.maximum(ss(0.07, 0.025, _n1), 0.8 * ss(0.045, 0.015, _n2) * ss(0.35, 0.15, _n1)).astype(np.float32)
_flat = 0.4 + 0.25 * noise(220, 2, seed=803)    # the flats stay above the water also where the landscape gets coarse
_st = _flat * (1 - CREEK) - 1.9 * CREEK          # creeks 1.9 m deep: the mangroves keep them open (hmin of the layers)
h = (h * (1 - SWAMP) + np.minimum(h, _st) * SWAMP).astype(np.float32)
print(f"swamp: {float((SWAMP > 0.5).sum()) * SPACING ** 2 / 1e6:.2f} km2, creeks {float(((SWAMP > 0.5) & (CREEK > 0.5)).sum()) * SPACING ** 2 / 1e6:.3f} km2")
del _cdi, _cdo, _zn, _n1, _n2, _flat, _st, _sww
# murky water drifts out of the swamp in soft, uneven plumes, not as an even band along the shore
PLUME = ss(-0.1, 0.5, noise(16, 3, seed=165)).astype(np.float32)
h = np.clip(h, -60, 715).astype(np.float32)
raw = np.clip(np.round(h * 100.0 / Z_SCALE * 128.0 + 32768), 0, 65535).astype("<u2")
os.makedirs(OUT, exist_ok=True)
raw.T.copy().tofile(os.path.join(OUT, "island_height.r16"))

# ---------------------------------------------------------------- zones ---
gx, gy = np.gradient(h, SPACING)
slope = np.degrees(np.arctan(np.hypot(gx, gy)))
coast_d_in = ndimage.distance_transform_edt(h > 0) * SPACING
coast_d_out = ndimage.distance_transform_edt(h <= 0) * SPACING
lee = ss(0.1, 0.8, np.cos(theta - math.radians(-100)) + 0.42 * noise(11, 4, seed=670))      # a wandering edge between savanna and forest
zn = noise(10, 4, seed=21) * 0.5 + 0.5
zn2 = noise(25, 3, seed=22) * 0.5 + 0.5
landm = (h > 1.6).astype(np.float32)
noair = 1 - blend_c * 0.97
beach_palm = landm * ss(1.6, 3.0, h) * ss(260, 60, coast_d_in) * ss(30, 18, slope) * noair
mangrove = ((h > -0.9) & (h < 1.5)) * lagoon_side * ss(0.35, 0.6, zn) * ss(400, 0, coast_d_out + coast_d_in * 3) * noair
# the swamp flats are mangrove forest wall to wall (the creeks stay open through the height limits of the layers)
mangrove = np.maximum(mangrove, SWAMP * ((h > -1.6) & (h < 1.5)))
# no mangroves on the cays (their trunks showed as a ring of dark stripes through the water, graphics G4)
for _c in CAYS.values():
    mangrove = mangrove * ss(_c[2] + 60, _c[2] + 160, np.hypot(X - _c[0], Y - _c[1]))
grass = landm * np.clip(blend * 0.9 + ss(0.72, 0.85, zn2) * 0.6 * ss(120, 40, h), 0, 1)
plantation = landm * ss(700, 350, vdist) * (1 - vb) * ss(18, 8, slope) * noair
cloud = landm * ss(330, 400, h) * (1 - ss(430, 500, h)) * ss(40, 30, slope)
# (its lower edge is ragged: plants climb in the sheltered gullies, ash and flows reach down the ribs)
lava = landm * np.clip(ss(462, 482, h + 95 * noise(34, 3, seed=721) + 26 * noise(210, 2, seed=722) - 34 * CATCH) + ss(0.6, 0.9, np.cos(np.arctan2(Y - VOLC[1], X - VOLC[0]) - math.radians(60))) * ss(250, 500, h) + ss(40, 55, slope), 0, 1)
lava = np.maximum(lava, landm * ss(95, 70, np.hypot(X - 978, Y - 908)) * ss(300, 340, h))        # all around the look-out
dry = landm * lee * ss(4, 12, h) * ss(260, 150, h) * (1 - cloud) * noair
rain = landm * ss(3, 25, h) * (1 - dry) * (1 - cloud) * (1 - lava) * (1 - grass) * (1 - plantation) * ss(-0.1, 0.4, zn + 0.25) * (1 - beach_palm * 0.7) * noair * (1 - ss(380, 450, h))
rain = np.maximum(rain, canyon_mask * landm * 0.9 * (1 - lava) * noair)
# Hidden Falls lies in dense rainforest, although this side of the island is dry (backlog 47)
_wfz = ss(420, 230, np.hypot(X - WF[0], Y - WF[1]) + 260 * (zn2 - 0.5)) * landm * noair
rain = np.maximum(rain, _wfz)
dry = dry * (1 - _wfz)
grass = grass * (1 - _wfz)
plantation = plantation * (1 - _wfz)
_fq = np.percentile(FLOW[landm > 0], [85, 95, 97.5, 99.5])
print("flow percentiles", np.round(_fq, 2))
# the jeep course is built up and drained: no stream, no forest floor and no damp strip runs through its infield (heights are done by now)
FLOW = FLOW * np.maximum(ss(158, 172, np.abs(Y + 1640)), ss(90, 104, np.abs(X - 600)))
STREAM = ss(_fq[2], _fq[3], FLOW) * landm
# on level ground the routes of the water spread into broad feathers: that is a damp hollow full of grass, not a bed of gravel
FLAT_WET = ndimage.gaussian_filter(ss(_fq[1], _fq[2], FLOW) * landm, 7)
BED = ss(0.52, 0.30, FLAT_WET)
FLAT_WET = ss(0.42, 0.75, FLAT_WET)
rain = np.maximum(rain, ss(_fq[0], _fq[1], FLOW) * landm * (1 - lava) * noair * (1 - grass))
os.makedirs(os.path.join(OUT, "zones"), exist_ok=True)


def save_zone(name, chans):
    # resize each channel on its own: resizing RGBA premultiplies by alpha and wipes the zones
    bands = [Image.fromarray(np.ascontiguousarray((np.clip(c, 0, 1) * 255).astype(np.uint8).T), "L").resize((2048, 2048), Image.BILINEAR) for c in chans]
    Image.merge("RGBA", bands).save(os.path.join(OUT, "zones", name))


# land without any zone (4 %, all of the southern point and strips behind the beaches) becomes grassland
_free = landm * np.clip(1 - (beach_palm + rain + dry + cloud + mangrove + grass + plantation + lava), 0, 1) * ss(1.8, 3.2, h)
grass = np.clip(grass + 0.8 * _free, 0, 1)
print("zone means", [round(float(np.mean(z)), 4) for z in (beach_palm, rain, dry, cloud, mangrove, grass, plantation, lava)], "landm", float(landm.mean()), "slope med", float(np.median(slope[h > 2])))
_nst = np.ones(h.shape, np.float32)
for _x, _y in _stacks:
    _nst *= ss(62, 75, np.hypot(X - _x, Y - _y))
beach_palm, rain, dry, cloud = (z_ * _nst for z_ in (beach_palm, rain, dry, cloud))
save_zone("zones_a.png", [beach_palm, rain, dry, cloud])
save_zone("zones_b.png", [mangrove, grass, plantation, lava])

# ---------------------------------------------------------------- colour map ---
def mix(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return a * (1 - t) + b * t


def C(*c):
    return np.array(c, np.float32)


n1 = noise(14, 4, seed=31) * 0.5 + 0.5
# sea floor sand a bit darker: no neon-cyan rim in the shallows (graphics G1)
under = mix(C(0.64, 0.60, 0.50), C(0.32, 0.36, 0.30), ss(-2, -25, h) * 0.9 + ss(0.52, 0.80, zn2) * 0.35 * ss(-0.5, -3, h))
# reef crest: dark, patchy coral instead of bright sand (it shone as a neon-cyan line through the water, graphics G1)
under = mix(under, C(0.13, 0.12, 0.09), np.clip(np.exp(-((lt - 1.0) / 0.13) ** 2) * lagoon_side * 1.5, 0, 1) * (0.6 + 0.4 * zn) * (h < 0))
beach = mix(C(0.62, 0.56, 0.43), C(0.86, 0.79, 0.62), ss(-0.2, 0.9, h))
# mangrove swamp: dark silt instead of white sand, on the bank and under the water around the trees, so the shallow
# water there looks murky brown-green (Henry: the mangroves were not mangrove-like at all)
# Only the swamp itself turns the beach to silt; a mangrove fringe elsewhere on the lagoon coast just darkens the sand
# a little (the whole lagoon shore around the airport spit had turned dark brown).
_mud = np.clip(ndimage.gaussian_filter(SWAMP, 8) * 2.5, 0, 1)
_mfr = np.clip(ndimage.gaussian_filter(mangrove.astype(np.float32), 8) * 2.0, 0, 1) * (1 - _mud)
_mudw = np.clip(_mud * (0.3 + 0.7 * PLUME) + ndimage.gaussian_filter(SWAMP, 30) * 3.0 * PLUME, 0, 1)
_silt = mix(C(0.16, 0.13, 0.075), C(0.22, 0.19, 0.11), zn)
under = mix(under, _silt, np.maximum(_mudw, 0.3 * _mfr) * ss(-5.0, -0.8, h) * 0.9)
beach = mix(beach, _silt * 0.85, _mud)
beach = mix(beach, beach * C(0.78, 0.76, 0.72), _mfr * 0.6)
col = np.broadcast_to(C(0.16, 0.195, 0.07), (N, N, 3)).copy()
for zone, c in ((rain, C(0.075, 0.078, 0.036)), (dry, C(0.215, 0.195, 0.095)), (cloud, C(0.080, 0.105, 0.042)), (grass, C(0.165, 0.205, 0.070)),
                (plantation, C(0.165, 0.22, 0.075)), (lava, C(0.085, 0.078, 0.074)), (mangrove * landm, C(0.08, 0.11, 0.05))):
    col = mix(col, c, zone)
# open land (dry zone, grassland): straw, dark olive scrub and red soil in patches of about 220, 40 and 11 m. The dry
# zone (23 % of the land) had one even colour and looked like an empty lawn (critic R14)
_open = landm * np.clip(1 - 1.5 * (rain + cloud + lava + mangrove), 0, 1) * (1 - 0.5 * blend) * (1 - 0.9 * ss(1050, 800, vd))      # no straw of the savanna on the cone
_o1, _o2, _o3 = noise(45, 3, seed=620), noise(260, 2, seed=621), noise(900, 2, seed=622)
# the reason for the colours is the lie of the land: hollows keep the rain and stay green, rises are bleached and bare
_tp = np.zeros_like(h)
for _sg_, _w in ((8, 0.6), (24, 0.8), (70, 0.6)):
    _dh = h - ndimage.gaussian_filter(h, _sg_)
    _tp += _w * np.clip(_dh / (np.sqrt(ndimage.gaussian_filter(_dh * _dh, 90)) + 0.10), -2, 2) / 1.6
_tp = np.clip(ndimage.gaussian_filter(_tp, 1.2), -1, 1).astype(np.float32)
_o1, _o2 = 0.30 * _o1 + 0.62 * _tp, 0.45 * _o2 + 0.30 * _tp * (0.6 + _o3)
del _tp, _dh
col = mix(col, C(0.285, 0.225, 0.110), ss(0.0, 0.40, _o1 + 0.5 * _o2) * 0.75 * _open)
col = mix(col, C(0.128, 0.120, 0.052), ss(0.05, 0.45, -0.8 * _o1 + 0.7 * _o2) * 0.80 * _open)
col = mix(col, C(0.210, 0.115, 0.068), ss(0.30, 0.55, 0.9 * _o2 + 0.5 * _o3 - 0.2 * _o1) * 0.65 * _open)
col *= (1 + 0.30 * np.clip(_o3, -1, 1) * _open)[..., None]
# canopy tint: wherever the scatter plants trees, the ground carries a dark crown green too, so the forest still
# reads from 1-3 km when the tree instances are culled (preset Niedrig on the GTX 965M; graphics R7 / Aufsicht R5)
# (applied in the landscape material, channel R of T_IslandMasks: only where the dense forest layers really grow)
canopy = np.clip(1.4 * (rain + cloud), 0, 1)
# drainage lines of the open land: greener, denser growth along the washes, a thin line of dark damp earth in the middle
_dl = _open * ss(8, 14, h) * ss(260, 160, h) * (1 - 0.6 * canopy)
_fw = ss(-0.25, 0.25, noise(150, 4, seed=729) + 0.5 * noise(700, 2, seed=730))          # deep green tufts between straw, not one flat colour
col = mix(col, mix(C(0.165, 0.150, 0.066), C(0.072, 0.096, 0.030), _fw), FLAT_WET * (0.35 + 0.45 * _fw) * _dl)
col = mix(col, C(0.075, 0.092, 0.036), ss(_fq[0], _fq[1], FLOW + 0.5 * noise(300, 2, seed=727)) * 0.75 * _dl * BED)
col = mix(col, C(0.070, 0.056, 0.036), ss(_fq[1], _fq[3], FLOW + 0.4 * noise(420, 2, seed=728)) * 0.80 * _dl * BED)
# volcano: dark basalt (albedo ~0.05) with rusty scoria patches and almost black gully floors; only on the cone,
# so that cliffs and lava elsewhere keep their colour
_basalt = mix(C(0.055, 0.050, 0.047), C(0.120, 0.060, 0.038), ss(0.50, 0.78, zn2) * 0.8)
_basalt = mix(_basalt, C(0.022, 0.021, 0.022), VCONE * ss(0.25, 0.6, VGULLY) * 0.5)
# on the cone: rust and ochre scoria, black flows, dark gully floors
_dn = np.clip(noise(26, 3, seed=723) * 1.3 + 0.35 * noise(170, 2, seed=724), -1, 1)
_basalt = mix(_basalt, C(0.115, 0.062, 0.040), VCONE * ss(0.12, 0.55, _dn) * 0.70)
_basalt = mix(_basalt, C(0.118, 0.092, 0.068), VCONE * ss(0.05, 0.50, noise(48, 4, seed=725)) * 0.55)
_basalt = mix(_basalt, C(0.030, 0.028, 0.029), VCONE * ss(0.10, 0.30, noise(38, 3, seed=726)) * 0.8)
# three kinds of ground in zones: red scoria below the rim, pale ash, and black flows that ran down in tongues of uneven length
_ua = np.arctan2(Y - VOLC[1], X - VOLC[0])
_ring = [(np.clip(VOLC[k] + 620 * f(_ua) + HALF, 0, 2 * HALF) / SPACING) for k, f in ((0, np.cos), (1, np.sin))]
_tg = ndimage.map_coordinates(noise(24, 3, seed=731), _ring, order=1) + 0.30 * noise(60, 3, seed=732)      # the same along each line of fall
_vz = VCONE + ss(236, 262, vd) * ss(1180, 860, vd) * (1 - VCONE)
_basalt = mix(_basalt, C(0.098, 0.046, 0.030), _vz * ss(430, 300, vd + 130 * noise(40, 3, seed=733)) * 0.75)
_basalt = mix(_basalt, C(0.150, 0.128, 0.104), _vz * ss(0.02, -0.22, _tg) * ss(300, 380, vd) * 0.75)
_basalt = mix(_basalt, C(0.026, 0.025, 0.027), _vz * ss(0.06, 0.14, _tg) * ss(980, 700, vd + 700 * noise(24, 2, seed=734)) * 0.90)
del _ua, _ring
_basalt = mix(_basalt, C(0.128, 0.104, 0.082), SCREE * (1 - 0.7 * CATCH) * 0.75)             # loose ash and rubble that came to rest
_basalt = mix(_basalt, C(0.024, 0.022, 0.023), np.maximum(ss(0.30, 0.80, GULLY) * 0.60, CATCH * 0.45))      # damp, shaded floors of the gullies
_basalt = mix(_basalt, C(0.150, 0.126, 0.100), ss(0.35, 0.8, CATCH) * ss(520, 680, vd) * 0.8)      # further down the streams leave gravel and blocks
col = mix(col, _basalt, np.clip(lava * 1.3, 0, 1) * ss(1100, 800, vd + 300 * noise(40, 3, seed=671)))
# lighter and darker ash layers on the upper cone and inside the crater
_ash = np.sin(h / 2.6 + 3.0 * noise(45, 2, seed=510)) * (0.6 + 0.8 * np.clip(noise(30, 2, seed=511), -0.5, 0.7))
_ashm = ss(185, 205, vd) * 0.75 * ss(270, 235, vd)      # clear bands only inside the crater
col = mix(col, C(0.17, 0.145, 0.12), np.clip(_ash - 0.35, 0, 1) * 0.9 * _ashm)
col *= (1 - 0.35 * np.clip(-_ash, 0, 1) * _ashm)[..., None]
col = mix(col, C(0.50, 0.47, 0.36), LAKE_RIM * 0.9)       # pale sediment on the shelf: a light rim through the water
col *= (0.82 + 0.36 * n1)[..., None]
# sand to grass over 20-40 m with sandy and grassy patches (it was a hard line at one height); not at the runway
# by height AND by distance from the shore: low land far inland (the village hinterland at 3-6 m) was sand otherwise
_sgn = 1.5 * noise(150, 2, seed=623) + 0.8 * noise(600, 2, seed=624)
_sg = np.maximum.reduce([ss(2.4, 6.6, h + _sgn), ss(25.0, 70.0, coast_d_in + 12.0 * _sgn), blend])
# the flat floor of the valleys far inland lies below 2.8 m too: river meadow, not a beach
_inland = ss(90.0, 170.0, coast_d_in + 30.0 * _sgn)
_sg = np.maximum(_sg * ss(2.2, 2.8, h), _inland)
out_col = np.where((h < 0)[..., None], under, mix(beach, col, _sg))
# the swamp flats count as land in the material (forest-floor detail, matt), not as wet beach sand: with the beach
# roughness the dark mud reflected the sky and read pale beige from the air
land_alpha = np.maximum(_sg, SWAMP * ss(-0.3, 0.2, h))
os.makedirs(os.path.join(OUT, "textures"), exist_ok=True)
# dry beds: pale gravel and red earth in the bottom of the washes, broken up along the way
out_col = mix(out_col, mix(C(0.24, 0.205, 0.15), C(0.20, 0.12, 0.075), n1), STREAM * BED * 0.8 * (h > 3) * ss(500, 800, vd) * ss(-0.25, 0.2, noise(260, 2, seed=650)))
out_col = mix(out_col, C(0.23, 0.20, 0.145), _inland * ss(4.0, 2.7, h) * ss(0.16, 0.05, np.abs(noise(60, 2, seed=651))) * 0.8)   # no pale stream beds on the volcano
# the swamp floor between the mangroves is wet, black-brown mud with patches of leaf litter, not pale sand (Henry: swampy)
# (the sun and exposure lift a 0.2 albedo to a pale beige from the air: wet mud has to be really dark)
_swmud = mix(C(0.040, 0.036, 0.026), C(0.070, 0.060, 0.040), zn2)
_swmud = mix(_swmud, C(0.050, 0.056, 0.026), ss(0.55, 0.75, zn) * 0.6)
out_col = mix(out_col, _swmud, SWAMP * ss(2.2, 0.9, h) * 0.95)
# along the open water the mud gives way to a ragged strip of damp sand
out_col = mix(out_col, C(0.235, 0.20, 0.145), SWAMP * ss(34.0, 10.0, coast_d_in + 14.0 * noise(330, 2, seed=681)) * ss(-0.8, 0.0, h) * 0.85)
del _swmud

# ---------------------------------------------------------------- village streets + lots ---
# Streets parallel to the bay shore plus cross lanes (slightly wobbly), painted into the colour map;
# house lots along them go to village_layout.json for Content/Python/places.py.
_bay = BAYS["lagoon_bay"]
_tb = math.atan2(_bay[1] - VILLAGE[1], _bay[0] - VILLAGE[0])      # towards the bay
VU = (math.cos(_tb + math.pi / 2), math.sin(_tb + math.pi / 2))    # along the shore
VV = (-math.cos(_tb), -math.sin(_tb))                              # inland
_rng = np.random.default_rng(77)


def vpt(u, v):
    return VILLAGE[0] + VU[0] * u + VV[0] * v, VILLAGE[1] + VU[1] * u + VV[1] * v


def hgt(x, y):
    i = int(round((x + HALF) / SPACING))
    j = int(round((y + HALF) / SPACING))
    return float(h[np.clip(i, 0, N - 1), np.clip(j, 0, N - 1)])


def shore_v(u):
    """Distance (along -VV, towards the bay) from the village line to the waterline at position u."""
    for v in range(0, 700, 4):
        x_, y_ = vpt(u, -v)
        if hgt(x_, y_) < 1.0:
            return v
    return None


# Caribbean village: a coast road ~30 m behind the beach, a second row behind it, lanes climbing inland
streets = []
coast = []
for u in np.arange(-420, 421, 8):
    sv = shore_v(u)
    if sv is None:
        continue
    coast.append((u, -sv + 32 + 4 * math.sin(u / 47)))
if coast:
    streets.append([vpt(u, v) for u, v in coast])
    streets.append([vpt(u, v + 62 + 6 * math.sin(u / 71 + 1.3)) for u, v in coast if abs(u) < 360])
    streets.append([vpt(u, v + 130 + 9 * math.sin(u / 90 + 0.4)) for u, v in coast if abs(u) < 260])
    cv = dict(coast)
    for u0 in (-330, -230, -140, -60, 30, 110, 200, 290):
        uu = min(cv.keys(), key=lambda k: abs(k - u0))
        v_start = cv[uu]
        length = _rng.uniform(150, 280)
        ph = _rng.uniform(0, 6.3)
        streets.append([vpt(uu + 10 * math.sin(t / 45 + ph) * min(t / 60, 1), v_start + t) for t in np.arange(0, length, 8)])
    PLAZA = vpt(0, cv[min(cv.keys(), key=abs)] + 22)     # plaza on the coast road, church looks at the sea
else:
    PLAZA = VILLAGE


def inside(x, y):
    du = (x - VILLAGE[0]) * VU[0] + (y - VILLAGE[1]) * VU[1]
    dv = (x - VILLAGE[0]) * VV[0] + (y - VILLAGE[1]) * VV[1]
    return abs(du) < 440 and dv < 420 and hgt(x, y) > 1.6


streets = [[p_ for p_ in st if inside(*p_)] for st in streets]
streets = [st for st in streets if len(st) > 3]
road_mask = np.zeros((N, N), bool)
for st in streets:
    for (x0, y0), (x1, y1) in zip(st[:-1], st[1:]):
        for t_ in np.linspace(0, 1, 8):
            x_, y_ = x0 + (x1 - x0) * t_, y0 + (y1 - y0) * t_
            road_mask[int(round((x_ + HALF) / SPACING)), int(round((y_ + HALF) / SPACING))] = True
road_d = ndimage.distance_transform_edt(~road_mask) * SPACING
plaza_d = np.hypot(X - PLAZA[0], Y - PLAZA[1])
road_w = ss(4.0, 2.5, road_d)
plaza_w = ss(34, 30, plaza_d)
out_col = mix(out_col, C(0.47, 0.42, 0.34), road_w * (h > 0.5))
out_col = mix(out_col, C(0.62, 0.59, 0.53), plaza_w)
# gardens: a little darker, mottled green inside the village
garden = (vb > 0.5) * (h > 2.5) * (1 - road_w) * (1 - plaza_w) * ss(0.4, 0.7, zn)
out_col = mix(out_col, C(0.13, 0.19, 0.065), garden * 0.6)

lots = []
taken = []
for st in streets:
    for (x0, y0), (x1, y1) in zip(st[:-1], st[1:]):
        if _rng.random() < 0.25:
            continue
        L_ = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L_, (y1 - y0) / L_
        for side in (1, -1):
            off = _rng.uniform(9.5, 11.5)
            cx_, cy_ = (x0 + x1) / 2 - uy * side * off, (y0 + y1) / 2 + ux * side * off
            if not inside(cx_, cy_) or math.hypot(cx_ - PLAZA[0], cy_ - PLAZA[1]) < 40:
                continue
            i_ = int(round((cx_ + HALF) / SPACING)); j_ = int(round((cy_ + HALF) / SPACING))
            if road_d[i_, j_] < 7.5:
                continue
            if any((cx_ - a) ** 2 + (cy_ - b) ** 2 < 13.5 ** 2 for a, b in taken):
                continue
            taken.append((cx_, cy_))
            yaw = math.degrees(math.atan2(-ux * side, uy * side))   # front (+X) faces the street
            lots.append({"x": round(cx_, 1), "y": round(cy_, 1), "yaw": round(yaw, 1), "d": round(math.hypot(cx_ - PLAZA[0], cy_ - PLAZA[1]), 1),
                         "h": round(hgt(cx_, cy_), 2)})
# fields, gardens and coconut groves around the village with tracks to the roads: a village never stands in an empty
# meadow (critic R14, R17). Rectangles on flat land 140-520 m from the plaza, clear of roads, houses, the runway and
# each other; the soil and its furrows are painted here, places.py plants the rows and the fences.
_frng = np.random.default_rng(78)
_farm = noise(55, 2, seed=630)                 # where the farmland clusters (about 180 m patches)
_fdir = np.clip(noise(30, 2, seed=631) * 1.6, -1, 1)
fields = []
_fyaw = math.degrees(math.atan2(VU[1], VU[0]))
for _u in np.arange(-500, 501, 26):
    for _v in np.arange(-60, 561, 26):
        _x, _y = vpt(_u + _frng.uniform(-9, 9), _v + _frng.uniform(-9, 9))
        _d = math.hypot(_x - PLAZA[0], _y - PLAZA[1])
        # clustered, not a chessboard (first try from above): a low-frequency noise decides where farmland is, every
        # cluster has its own direction, sizes vary from small plots to long strips
        _i0, _j0 = int(round((_x + HALF) / SPACING)), int(round((_y + HALF) / SPACING))
        if not 140 < _d < 540 or _frng.random() > 0.25 + 0.75 * float(ss(-0.25, 0.25, _farm[_i0, _j0])):
            continue
        _long = _frng.random() < 0.35
        _sx, _sy = (_frng.uniform(45, 75), _frng.uniform(12, 20)) if _long else (_frng.uniform(16, 44), _frng.uniform(14, 36))
        _yw = _fyaw + float(_fdir[_i0, _j0]) * 35 + _frng.uniform(-6, 6)
        _c, _s = math.cos(math.radians(_yw)), math.sin(math.radians(_yw))
        _corners = [(_x + a * _c - b * _s, _y + a * _s + b * _c) for a in (-_sx / 2, 0, _sx / 2) for b in (-_sy / 2, 0, _sy / 2)]
        _hs = [hgt(*p_) for p_ in _corners]
        _i, _j = int(round((_x + HALF) / SPACING)), int(round((_y + HALF) / SPACING))
        if min(_hs) < 2.8 or max(_hs) - min(_hs) > 3.0 or blend[_i, _j] > 0.05 or road_d[_i, _j] < 10 or lava[_i, _j] > 0.2:
            continue
        _r = math.hypot(_sx, _sy) / 2
        if any(math.hypot(_x - l_["x"], _y - l_["y"]) < _r + 9 for l_ in lots):
            continue
        if any(math.hypot(_x - f_["x"], _y - f_["y"]) < _r + f_["r"] + 4 for f_ in fields):
            continue
        _crop = _frng.choice(["banana", "cane", "garden", "coco"], p=[0.32, 0.30, 0.24, 0.14])
        fields.append({"x": round(_x, 1), "y": round(_y, 1), "sx": round(_sx, 1), "sy": round(_sy, 1), "yaw": round(_yw, 1),
                       "r": round(_r, 1), "crop": str(_crop)})
_fa = np.zeros((N, N), np.float32)
_fu = np.zeros((N, N), np.float32)
_fsoil = np.zeros((N, N), np.float32)
for f_ in fields:
    _c, _s = math.cos(math.radians(f_["yaw"])), math.sin(math.radians(f_["yaw"]))
    _box = (np.abs(X - f_["x"]) < f_["r"] + 3) & (np.abs(Y - f_["y"]) < f_["r"] + 3)
    _lu = (X - f_["x"]) * _c + (Y - f_["y"]) * _s
    _lv = -(X - f_["x"]) * _s + (Y - f_["y"]) * _c
    _in = ss(f_["sx"] / 2 + 1.0, f_["sx"] / 2 - 1.0, np.abs(_lu)) * ss(f_["sy"] / 2 + 1.0, f_["sy"] / 2 - 1.0, np.abs(_lv)) * _box
    _fa = np.maximum(_fa, _in)
    if f_["crop"] != "coco":
        _fsoil = np.maximum(_fsoil, _in)
        _fu = np.where(_in > 0, _lv, _fu)
# soil with furrows along the rows (every 1.6 m, the colour map has 2.5 m pixels: the furrows read as a fine stripe)
_furrow = 0.5 + 0.5 * np.cos(_fu * 2 * math.pi / 3.2)
# not painted here any more: Tools/make_village.py plans the plots and a decal (Content/Python/kit.py) draws soil and tracks
# tracks from the fields to the nearest road
_track = np.zeros((N, N), bool)
_road_pts = [p_ for st in streets for p_ in st]
for f_ in fields:
    if not _road_pts:
        break
    _q = min(_road_pts, key=lambda p_: (p_[0] - f_["x"]) ** 2 + (p_[1] - f_["y"]) ** 2)
    if math.hypot(_q[0] - f_["x"], _q[1] - f_["y"]) > 190:
        continue
    for _t in np.linspace(0, 1, int(math.hypot(_q[0] - f_["x"], _q[1] - f_["y"]) / 1.5) + 2):
        _x, _y = f_["x"] + (_q[0] - f_["x"]) * _t, f_["y"] + (_q[1] - f_["y"]) * _t
        _track[int(round((_x + HALF) / SPACING)), int(round((_y + HALF) / SPACING))] = True
_track_w = ss(2.4, 1.2, ndimage.distance_transform_edt(~_track) * SPACING) * (1 - _fa)
print("village fields", len(fields), {c_: sum(1 for f_ in fields if f_["crop"] == c_) for c_ in ("banana", "cane", "garden", "coco")})
# palm belt: tall coconut palms in a band at the back of the beaches, leaning towards the sea - the Caribbean landmark
# that was missing (content R5.5, R10.3). Stretches with gaps; none on the runway plain, roads, lots, lava or cliffs.
_pb = ss(5, 11, coast_d_in) * ss(44, 26, coast_d_in) * ss(0.8, 1.6, h) * ss(11, 7, h) * ss(24, 15, slope) * (1 - ss(0.0, 0.05, blend))
_pb = _pb * ss(-0.30, 0.10, noise(70, 2, seed=640)) * (road_d > 7) * (lava < 0.2)
_pbr = np.random.default_rng(641)
_pbc = np.argwhere(_pbr.random((N, N)) < _pb * (SPACING * SPACING / 70.0))
_cds = ndimage.gaussian_filter(coast_d_in, 4)
_pgx, _pgy = np.gradient(_cds)
_lot_pts = [(l_["x"], l_["y"]) for l_ in lots]
palm_belt, _pgrid = [], {}
for _i, _j in _pbc[_pbr.permutation(len(_pbc))]:
    _x, _y = -HALF + _i * SPACING + _pbr.uniform(-1, 1), -HALF + _j * SPACING + _pbr.uniform(-1, 1)
    _k = (int(_x // 6), int(_y // 6))
    if any(math.hypot(_x - q[0], _y - q[1]) < 5.5 for a in (-1, 0, 1) for b in (-1, 0, 1) for q in _pgrid.get((_k[0] + a, _k[1] + b), ())):
        continue
    if any(math.hypot(_x - q[0], _y - q[1]) < 14 for q in _lot_pts):
        continue
    _pgrid.setdefault(_k, []).append((_x, _y))
    palm_belt.append([round(_x, 1), round(_y, 1), round(math.degrees(math.atan2(-_pgy[_i, _j], -_pgx[_i, _j])), 0)])
print("palm belt", len(palm_belt))
json.dump({"centre": list(VILLAGE), "plaza": [PLAZA[0], PLAZA[1]], "to_bay_deg": math.degrees(_tb), "fields": fields, "palm_belt": palm_belt, "streets": [[[round(a, 1), round(b, 1)] for a, b in st] for st in streets],
           "lots": lots}, open(os.path.join(OUT, "village_layout.json"), "w"))
print("village lots", len(lots), "streets", len(streets))

rgb = Image.fromarray(np.ascontiguousarray((np.clip(out_col, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8).transpose(1, 0, 2)), "RGB").resize((4096, 4096), Image.LANCZOS)
rgb.putalpha(Image.fromarray(np.ascontiguousarray((land_alpha * 255).astype(np.uint8).T), "L").resize((4096, 4096), Image.LANCZOS))
rgb.save(os.path.join(OUT, "textures", "T_IslandColor.png"))
# R = forest canopy density, G = surf on the seaward reef side, B = wet gravel at the waterfall, pool and brook,
# A = bare lava ground (gets a basalt surface in the landscape material)
# no painted forest floor where places.py keeps the trees out (330 m box around the plaza, soft edge)
_vbox = np.maximum(np.abs(X - PLAZA[0]), np.abs(Y - PLAZA[1]))
canopy = canopy * ss(315, 345, _vbox)
# wet shore around the crater lake
_shore = h + 1.2 * noise(500, 2, seed=613)
WETBED = np.maximum(WETBED, ss(CRATER_LAKE + 4.0, CRATER_LAKE + 1.2, _shore) * ss(CRATER_LAKE - 0.6, CRATER_LAKE - 0.1, h) * (vd < 260))
_msk = [canopy * (h > 1.6), SURF * (h < 0), WETBED, np.clip(lava * 1.3, 0, 1) * ss(1100, 800, vd) * (1 - LAKE_RIM)]
# every channel on its own: Pillow multiplies RGB with alpha before it resizes an RGBA image, which erased the forest
# floor, the surf and the gravel wherever alpha (lava) is 0
_chan = [Image.fromarray(np.ascontiguousarray((np.clip(c_, 0, 1) * 255).astype(np.uint8).T), "L").resize((4096, 4096), Image.LANCZOS) for c_ in _msk]
_mfile = os.path.join(OUT, "textures", "T_IslandMasks.png")
Image.merge("RGBA", _chan).save(_mfile)
_back = np.asarray(Image.open(_mfile))
for _c, (_n, _src) in enumerate(zip(("forest floor", "surf", "gravel", "lava"), _msk)):
    _want, _got = float(np.clip(_src, 0, 1).mean()), float(_back[..., _c].mean()) / 255
    print(f"mask {_n}: mean {_want:.5f}, in the file {_got:.5f}")
    if _want <= 0 or _got < 0.8 * _want:
        raise SystemExit(f"T_IslandMasks: channel '{_n}' is lost or empty")
# seamless, smooth noise for the forest floor (band-passed white noise; T_MacroNoise has flat steps and a seam,
# which showed as square tiles)
_f = np.hypot(np.fft.fftfreq(512)[:, None], np.fft.fftfreq(512)[None, :]) * 512
_cn = np.real(np.fft.ifft2(np.fft.fft2(np.random.default_rng(61).normal(size=(512, 512))) * np.exp(-((_f - 14) / 9.0) ** 2)))
Image.fromarray((np.clip(0.5 + _cn / _cn.std() * 0.2, 0, 1) * 255).astype(np.uint8), "L").save(os.path.join(OUT, "textures", "T_CrownNoise.png"))
print("surf coverage along the reef", round(float((SURF > 0.25)[(np.abs(lt - 1.03) < 0.004) & (lagoon_side > 0.5)].mean()), 2))
depth = np.clip(-h / 30.0, 0, 1)
depth[:6, :] = depth[-6:, :] = 1.0   # the material clamps the texture: a shallow edge pixel would streak to the horizon
depth[:, :6] = depth[:, -6:] = 1.0
Image.fromarray(np.ascontiguousarray((np.sqrt(depth) * 255).astype(np.uint8).T), "L").resize((4096, 4096), Image.LANCZOS).save(os.path.join(OUT, "textures", "T_WaterDepth.png"))
# swamp water: where the water material turns murky brown-green, calm and covered with algae and leaves (mangroves + swamp)
_swm = np.clip(ndimage.gaussian_filter(np.maximum(mangrove * 0.3, SWAMP).astype(np.float32), 5) * 2.0 * (0.25 + 0.75 * PLUME)
               + ndimage.gaussian_filter(SWAMP, 25) * 2.5 * PLUME, 0, 1)   # ~25 m off the roots, plumes further out
Image.fromarray(np.ascontiguousarray((_swm * 255).astype(np.uint8).T), "L").resize((2048, 2048), Image.BILINEAR).save(os.path.join(OUT, "textures", "T_SwampWater.png"))
print(f"swamp water: {float((_swm > 0.5).sum()) * SPACING ** 2 / 1e6:.2f} km2")
del _swm


# ---------------------------------------------------------------- POIs + meta ---
def ground(x, y):
    i = int(round((x + HALF) / SPACING))
    j = int(round((y + HALF) / SPACING))
    return float(h[np.clip(i, 0, N - 1), np.clip(j, 0, N - 1)])


pois = {
    "volcano_crater": {"pos": [VOLC[0], VOLC[1], CRATER_LAKE], "radius": crater_r},
    "letters": {"pos": [LETTERS[0], LETTERS[1], _lt], "face_deg": LETTERS[2]},
    "piton": {"pos": [PITON[0], PITON[1], ground(*PITON)]},
    "observatory_hill": {"pos": [OBS[0], OBS[1], ground(*OBS)]},
    "waterfall": {"pos": [WF[0], WF[1], ground(*WF)], "heading_deg": angles[1], "pool_z": POOL_Z, "lip_z": LIP_Z,
                  "edge": [list(_wxy(0.0, 0.0)), list(_wxy(1.0, 0.0))], "top_stream": WF_TOP, "brook": WF_BROOK},
    "village": {"pos": [VILLAGE[0], VILLAGE[1], ground(*VILLAGE)], "radius": 420},
    "bays": {k: list(v) for k, v in BAYS.items()},
    "cays": {k: [v[0], v[1], v[2], ground(v[0], v[1])] for k, v in CAYS.items()},
    "barrancas": BARR,
    "sea_arch": {"pos": [700.0, 3980.0, 0.0], "heading_deg": 100.0},
    "lighthouse": {"pos": [2600.0, 3350.0, ground(2600.0, 3350.0)]},
}
meta = {
    "size": N, "spacing_m": SPACING, "z_scale": Z_SCALE,
    "landscape_location_cm": [-HALF * 100, -HALF * 100, 0.0],
    "runway": RWY, "pois": pois,
    "height_min": float(h.min()), "height_max": float(h.max()), "land_fraction": float((h > 0).mean()),
}
with open(os.path.join(OUT, "island_meta.json"), "w") as f:
    json.dump(meta, f, indent=2)

# preview (north up, east right) with water colouring and labels
S = 1008
small = out_col[::4, ::4]
dsm = depth[::4, ::4]
wcol = mix(C(0.1, 0.75, 0.72), C(0.02, 0.12, 0.35), ss(0, 0.5, dsm))
small = np.where((h[::4, ::4] < 0)[..., None], wcol, small)
prev = Image.fromarray((np.clip(small, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)[::-1].copy())  # rows: north at top
draw = ImageDraw.Draw(prev)


def px(x, y):
    return ((y + HALF) / EXTENT * S, (HALF - x) / EXTENT * S)


try:
    font = ImageFont.truetype("arialbd.ttf", 16)
except OSError:
    font = ImageFont.load_default()
labels = {"Vulkan": VOLC, "Piton": PITON, "Sternwarte": OBS, "Wasserfall": WF, "Dorf": VILLAGE, "Felsbogen": (700, 3980), "Leuchtturm": (2600, 3350)}
labels.update({k: (v[0], v[1]) for k, v in CAYS.items()})
for k, (x, y) in labels.items():
    p = px(x, y)
    draw.ellipse([p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4], fill=(255, 40, 40))
    draw.text((p[0] + 7, p[1] - 9), k, fill=(255, 255, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0))
a0 = px(rx - math.cos(hd) * 650, ry - math.sin(hd) * 650)
a1 = px(rx + math.cos(hd) * 650, ry + math.sin(hd) * 650)
draw.line([a0, a1], fill=(40, 40, 40), width=4)
draw.text((a1[0] + 6, a1[1]), "Piste 03/21", fill=(255, 255, 255), font=font, stroke_width=2, stroke_fill=(0, 0, 0))
prev.save(os.path.join(OUT, "island_preview.png"))
print(json.dumps({k: meta[k] for k in ("height_min", "height_max", "land_fraction")}), "crater lake", round(CRATER_LAKE, 1))


# ---------------------------------------------------------------- sound emitter points ---
# Content/Data/sound_points.csv: kind, north m, east m, height m. The game keeps a small pool of
# synthesised voices and moves them to the nearest points of each kind (FlightAudio.cpp).
def thin(mask, spacing, stride=16):
    pts = []
    ii, jj = np.nonzero(mask[::stride, ::stride])
    order = np.random.default_rng(5).permutation(len(ii))
    taken = []
    for k in order:
        x, y = coords[ii[k] * stride], coords[jj[k] * stride]
        if all((x - a) ** 2 + (y - b) ** 2 >= spacing ** 2 for a, b in taken):
            taken.append((x, y))
            pts.append((float(x), float(y), max(ground(x, y), 0.0)))
    return pts


sea = h <= 0
snd = []
reef_line = sea & (reef > 0.75) & (lagoon_side > 0.45)
snd += [("surf_reef",) + p for p in thin(reef_line, 220)]
shore_line = sea & (coast_d_out < 25) & (coast_d_out > 2)
snd += [("surf_beach",) + p for p in thin(shore_line & (luv < 0.5), 200)]
snd += [("surf_cliff",) + p for p in thin(shore_line & (luv >= 0.5), 220)]
snd += [("surf_lagoon",) + p for p in thin(sea & (lagoon_side > 0.5) & (lt < 0.6) & (coast_d_out < 120) & (coast_d_out > 20), 300)]
snd += [("jungle",) + p for p in thin(rain > 0.6, 320)]
snd += [("dryforest",) + p for p in thin(dry > 0.6, 380)]
snd += [("palms",) + p for p in thin(beach_palm > 0.5, 300)]
snd += [("village", VILLAGE[0] + dx, VILLAGE[1] + dy, ground(VILLAGE[0] + dx, VILLAGE[1] + dy)) for dx, dy in ((0, 0), (180, 120), (-160, 90), (60, -200))]
snd += [("waterfall", WF[0], WF[1], ground(*WF))]
snd += [("gulls", v[0], v[1], max(ground(v[0], v[1]), 0.0)) for v in CAYS.values()]
snd += [("gulls", 2600.0, 3350.0, ground(2600.0, 3350.0)), ("gulls", 700.0, 3980.0, 5.0)]
txt = "kind,north,east,alt\n" + "".join(f"{k},{x:.0f},{y:.0f},{z:.1f}\n" for k, x, y, z in snd)
for d in (OUT, os.path.join(HERE, "..", "Content", "Data")):
    open(os.path.join(d, "sound_points.csv"), "w").write(txt)
print("sound points", {k: sum(1 for s_ in snd if s_[0] == k) for k in sorted(set(s_[0] for s_ in snd))})
