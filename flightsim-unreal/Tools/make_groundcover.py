"""Ground cover map for the close-up detail (model plane, low passes): which ground lies where, at 2.5 m.

Reads the outputs of make_island.py (no new island run needed) and writes Tools/out/textures/T_GroundCover.png,
4096 x 4096 RGBA, same placement as T_IslandColor (rows = east, columns = north):
  R  meadow     grass land outside the forest: fine grass, herbs, a few pebbles
  G  forest     floor under the forest layers: leaf litter, twigs, seedlings
  B  beach      dry sand above the wash: shells, pebbles, sea grass
  A  swamp mud  the mangrove flats: no ground cover, wet mud texture
What is left over on land is bare red earth (roads, lanes, fields, lots, the airfield edge).
The landscape material uses it for the close-up textures, the landscape grass (ground cover around the camera) for its
weights. The runway, apron, airport buildings, roads, house lots, the plaza, the fields and the jeep course get no
ground cover, so no grass grows through asphalt, floors, crop rows or the track.

Usage: python make_groundcover.py   (about 1.5 GB memory, 1-2 minutes)
"""
import json
import math
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
TX = os.path.join(OUT, "textures")
R = 4096


def ss(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def img(path, mode=None):
    im = Image.open(path)
    if mode:
        im = im.convert(mode)
    return im


def chan(im, c):
    """one channel as float [i = north, j = east] at R x R (the files store the transpose)"""
    band = im.getchannel(c) if isinstance(c, str) else im.split()[c]
    if band.size != (R, R):
        band = band.resize((R, R), Image.BILINEAR)
    return (np.asarray(band, dtype=np.float32) / 255.0).T


meta = json.load(open(os.path.join(OUT, "island_meta.json")))
N, SP, ZS = meta["size"], meta["spacing_m"], meta["z_scale"]
EXT = (N - 1) * SP
HALF = EXT / 2
# height: island_height.r16 stores rows = east, columns = north
raw = np.fromfile(os.path.join(OUT, "island_height.r16"), dtype="<u2").reshape(N, N)
h_file = ((raw.astype(np.float32) - 32768.0) / 128.0 * ZS / 100.0)
del raw
h = np.asarray(Image.fromarray(h_file, "F").resize((R, R), Image.BILINEAR), dtype=np.float32).T
del h_file
px = EXT / (R - 1)                       # ~2.46 m per pixel
coords = np.linspace(-HALF, HALF, R, dtype=np.float32)
X, Y = np.meshgrid(coords, coords, indexing="ij")
gy, gx = np.gradient(h, px)
slope = np.degrees(np.arctan(np.hypot(gx, gy)))
del gx, gy

za = img(os.path.join(OUT, "zones", "zones_a.png"), "RGBA")
zb = img(os.path.join(OUT, "zones", "zones_b.png"), "RGBA")
rain, dry, cloud = chan(za, 1), chan(za, 2), chan(za, 3)
mangrove, grass, plantation, lava = chan(zb, 0), chan(zb, 1), chan(zb, 2), chan(zb, 3)
masks = img(os.path.join(TX, "T_IslandMasks.png"), "RGBA")
floor_painted, gravel, lava_m = chan(masks, 0), chan(masks, 2), chan(masks, 3)
col = img(os.path.join(TX, "T_IslandColor.png"), "RGBA")
land_alpha = chan(col, 3)                # 1 = grass / forest soil, 0 = sand
swamp_w = chan(img(os.path.join(TX, "T_SwampWater.png"), "L"), 0) if os.path.exists(os.path.join(TX, "T_SwampWater.png")) else np.zeros_like(h)

# ---- where nothing may grow ----
block = Image.new("L", (R, R), 0)        # drawn in file orientation: x = column = north index, y = row = east index
dr = ImageDraw.Draw(block)


def to_px(x, y):
    return ((x + HALF) / px, (y + HALF) / px)


def rect(cx, cy, along, lat, yaw_deg, a0, a1, l0, l1):
    """rotated rectangle [a0, a1] x [l0, l1] in the frame of (cx, cy, yaw)"""
    hd = math.radians(yaw_deg)
    f, r = (math.cos(hd), math.sin(hd)), (-math.sin(hd), math.cos(hd))
    pts = [to_px(cx + f[0] * a + r[0] * l, cy + f[1] * a + r[1] * l) for a, l in ((a0, l0), (a1, l0), (a1, l1), (a0, l1))]
    dr.polygon(pts, fill=255)


rw = meta["runway"]
rcx, rcy = rw["center"]
L2 = rw["length"] / 2
rect(rcx, rcy, 0, 0, rw["heading_deg"], -L2 - 14, L2 + 14, -rw["width"] / 2 - 2.5, rw["width"] / 2 + 2.5)   # runway + gravel shoulders
vl = json.load(open(os.path.join(OUT, "village_layout.json")))
for st in vl["streets"]:
    dr.line([to_px(*p) for p in st], fill=255, width=max(2, int(round(8.0 / px))))   # ~8 m: lane plus verge
_plan = os.path.join(OUT, "village_plan.json")                        # Tools/make_village.py: houses, new streets, plots and tracks
if os.path.exists(_plan):
    vp = json.load(open(_plan))
    for h_ in vp["houses"]:
        cx_, cy_ = to_px(h_["x"], h_["y"])
        r_ = 6.0 / px
        dr.ellipse([cx_ - r_, cy_ - r_, cx_ + r_, cy_ + r_], fill=255)
    for st in vp["streets"]:
        dr.line([to_px(*p) for p in st["pts"]], fill=255, width=max(2, int(round((2 * st["half"] + 1.6) / px))))
    for st in vp["tracks"] + [vp["access_road"]]:
        dr.line([to_px(*p) for p in st], fill=255, width=max(1, int(round(3.4 / px))))
    for ps_ in vp.get("yards", ()):                                   # trodden yards; where people and things stand no grass grows either
        dr.polygon([to_px(*p) for p in ps_], fill=255)
    for l_, r_ in ((vp["people"], 3.0), (vp["props"], 2.0)):
        for q_ in l_:
            cx_, cy_ = to_px(q_["x"], q_["y"])
            dr.ellipse([cx_ - r_ / px, cy_ - r_ / px, cx_ + r_ / px, cy_ + r_ / px], fill=255)
    vl["fields"] = [f_ for f_ in vp["fields"] if f_["crop"] not in ("grass", "coco")]
else:
    for lt in vl["lots"]:
        cx_, cy_ = to_px(lt["x"], lt["y"])
        r_ = 11.0 / px
        dr.ellipse([cx_ - r_, cy_ - r_, cx_ + r_, cy_ + r_], fill=255)
for f_ in vl["fields"]:
    rect(f_["x"], f_["y"], 0, 0, f_["yaw"], -f_["sx"] / 2, f_["sx"] / 2, -f_["sy"] / 2, f_["sy"] / 2)
pz = to_px(*vl["plaza"])
dr.ellipse([pz[0] - 32 / px, pz[1] - 32 / px, pz[0] + 32 / px, pz[1] + 32 / px], fill=255)
blocked = (np.asarray(block, dtype=np.float32) / 255.0).T


def jeep_course():
    """Where the jeep course (Source/SpeedSeatFlight/JeepCourseShape.h, a mesh laid over the landscape at game start)
    covers the ground: the track with a few metres of verge, the banked outer edges of the curves, the hill, the crater
    and the boulder field inside the loop. Everything else inside its 318 x 186 m stays meadow (a whole free rectangle
    would have been a bare patch with straight edges). The edge wanders by +-1.5 m. Keep in step with that file."""
    cn, ce, straight, radius, hw = 600.0, -1640.0, 80.0, 50.0, 6.0
    U, V = Y - ce, cn - X                     # course frame: U east, V south
    d = np.where(U > straight, np.hypot(U - straight, V) - radius,
                 np.where(U < -straight, np.hypot(U + straight, V) - radius, np.abs(V) - radius))
    curve = np.abs(U) > straight
    wob = 1.5 * noise_field(9.0, 31)
    ang = np.where(U > 0, np.arctan2(U - straight, -V), np.arctan2(-straight - U, V))   # 0 .. pi through each curve
    ends = np.clip(ang / 0.56, 0, 1) * np.clip((math.pi - ang) / 0.56, 0, 1) * curve     # banks fade in over 28 m
    m = (d > -(hw + 3.0 + wob)) & (d < hw + 3.0 + 8.0 * ends + wob)   # track; banked earth outside the curves
    xh = U + 38.0
    rh = np.hypot(xh, V)
    ragged = 2.2 * wob + 1.6 * noise_field(4.0, 32)                       # the meadow comes right up to the heaps, in bays and tongues
    m |= rh < 3.0 + 23.0 - np.where(rh > 0.1, xh / np.maximum(rh, 0.1), 0) * 7.5 + ragged    # hill
    m |= np.abs(np.hypot(U - 14.0, V) - 13.0) < 5.2 + 0.7 * ragged                            # crater rim
    m |= ((U - 63.0) / (17.0 + ragged)) ** 2 + (V / (22.0 + ragged)) ** 2 < 1.0                      # boulder field
    return m & (np.abs(U) < 160.0) & (np.abs(V) < 95.0)


def noise_field(cell_m, seed):
    """smooth value noise in -1 .. 1 with cells of about cell_m"""
    rng = np.random.default_rng(seed)
    n = int(EXT / cell_m) + 2
    g = rng.uniform(-1, 1, (n, n)).astype(np.float32)
    return ndimage.zoom(g, (R + 2) / n, order=3)[:R, :R]


blocked = np.maximum(blocked, jeep_course().astype(np.float32))
blocked = np.clip(ndimage.gaussian_filter(blocked, 0.8) * 1.6, 0, 1)


def airfield():
    """apron, gravel and road of the airfield from the map of their decal (make_village.py): the grass thins out over the gravel, no straight steps.
    Second result: the mown ground around them, the same shape as MOWN in Content/Python/kit.py"""
    hd = math.radians(rw["heading_deg"])
    a = (X - rcx) * math.cos(hd) + (Y - rcy) * math.sin(hd)
    l_ = -(X - rcx) * math.sin(hd) + (Y - rcy) * math.cos(hd)
    mown = np.maximum(ss(56, 51, np.abs(l_)) * ss(706, 696, np.abs(a)), ss(168, 160, np.abs(a + 352.5)) * ss(70, 63, np.abs(l_ + 100)))
    f_ = os.path.join(TX, "T_GroundAirfield.png")
    if not os.path.exists(f_):
        return np.zeros_like(a), mown
    v = vp["maps"]["airfield"]
    m = np.asarray(Image.open(f_).convert("RGBA"), dtype=np.float32) / 255.0 * 8.0
    k = m.shape[0] / v["size"]
    at = [(l_ - v["lat"]) * k - 0.5, (a - v["along"]) * k - 0.5]
    wob = noise_field(6.0, 77) * 0.6
    d = lambda i: ndimage.map_coordinates(m[..., i], at, order=1, cval=8.0)      # noqa: E731
    return np.maximum(ss(4.6, 2.2, d(0) + wob), ss(4.4, 2.8, d(1) + wob)), mown


air_, mown_ = airfield()
blocked = np.maximum(blocked, air_)
del air_
del block, dr

nature = (1 - blocked) * ss(38.0, 30.0, slope) * (1 - np.clip(np.maximum(lava, lava_m) * 1.5, 0, 1)) * (1 - gravel)
dry_land = ss(0.30, 0.70, h)

forest = np.clip(np.maximum.reduce([floor_painted, rain, cloud * 0.9, dry * 0.5]), 0, 1)
meadow = np.clip(np.maximum.reduce([grass, dry * 0.8, plantation * 0.6, land_alpha * 0.85]), 0, 1) * land_alpha * (1 - forest * 0.85)
beach = (1 - land_alpha) * ss(0.25, 0.9, h) * ss(12.0, 6.0, h)
mud = np.clip(swamp_w * 1.4, 0, 1) * ss(2.0, 1.0, h) * ss(-0.8, -0.2, h)

meadow = np.maximum(meadow, 0.95 * mown_)                              # one closed sward on the airfield
meadow = meadow * nature * dry_land * (1 - mud)
forest = forest * nature * dry_land * (1 - mud) * (1 - mown_)
beach = beach * nature * (1 - mud)
mud = mud * (1 - blocked)

out = []
for c_ in (meadow, forest, beach, mud):
    out.append(Image.fromarray(np.ascontiguousarray((np.clip(c_, 0, 1) * 255).astype(np.uint8).T), "L"))
os.makedirs(TX, exist_ok=True)
Image.merge("RGBA", out).save(os.path.join(TX, "T_GroundCover.png"))
# small copy for the game itself (FieldFlora.cpp: which flowers and insects belong where)
small = np.dstack([np.asarray(c_.resize((2048, 2048), Image.BOX)).astype(int) for c_ in out])   # not as RGBA: Pillow would multiply by alpha
Image.fromarray((np.round(small / 17) * 17).clip(0, 255).astype(np.uint8), "RGBA").save(os.path.join(OUT, "..", "..", "Content", "Data", "groundcover.png"), optimize=True)
land = h > 0.3
for n_, c_ in zip(("meadow", "forest", "beach", "swamp mud", "blocked"), (meadow, forest, beach, mud, blocked)):
    print(f"ground cover {n_}: {float((c_ * land).sum() * px * px / 1e6):.2f} km2")
