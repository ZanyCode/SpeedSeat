"""Pictures and lines of the minimap and the large map (FlightMap.cpp), north up.

    python Tools/make_map.py
    python Tools/dev/ssf.py py Content/Python/import_map.py

Reads the heights and colours of both islands, the village plan and fort_layout.json; writes
  Tools/out/textures/T_Map_Island.png   2048, the 10080 m square of the volcano island, north up
  Tools/out/textures/T_Map_Fort.png     1024, the 5040 m square of Isla Tormenta (from the layout as long as make_fort.py has not run)
  Content/Data/map.json                 coast, roads, houses and names in metres: they stay sharp however near the map is
Alpha: 1 on the island and in the shallow water, 0 in the open sea, which the game draws as a plain colour (SEA).
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TX = os.path.join(OUT, "textures")
SEA = (11, 32, 52)              # sRGB, the same as MapSea in FlightMap.cpp


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ramp(stops, x):
    xs = [s[0] for s in stops]
    return np.stack([np.interp(x, xs, [s[1][k] for s in stops]) for k in range(3)], -1)


def paint(h, metres, size, meadow, name, relief):
    """h: heights in m, rows from north to south, columns from west to east"""
    px = metres / h.shape[0]
    soft = ndimage.gaussian_filter(h, 7.0 / px)
    gy, gx = np.gradient(soft * relief, px)
    n = np.stack([-gx, gy, np.ones_like(h)], -1)          # east, north, up
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    light = np.array([-0.52, 0.52, 0.68])
    shade = np.clip((n * light).sum(-1) / 0.68, 0.35, 1.5)
    land = ramp([(0, (92, 112, 80)), (25, (84, 108, 74)), (90, (72, 98, 70)), (200, (96, 104, 78)), (330, (122, 112, 92)), (520, (142, 128, 112))], soft)
    if meadow is not None:                                # meadows and fields lighter than forest
        land = land + (meadow[..., None] - 0.45) * np.array([46, 40, 20])
    land *= shade[..., None]
    step = 50.0                                           # contour lines
    slope = np.hypot(gx, gy) / relief + 1e-3
    d = np.abs((soft / step + 0.5) % 1 - 0.5) * step / slope / px
    land *= 1 - 0.16 * (1 - smooth(0.5, 1.6, d))[..., None] * (soft > 20)[..., None]
    water = ramp([(-26, SEA), (-12, (17, 58, 80)), (-4.5, (30, 92, 108)), (-1.0, (52, 124, 132)), (0, (70, 140, 142))], h)
    is_land = ndimage.gaussian_filter((h > 0.3).astype(np.float32), 0.7)
    rim = np.exp(-((ndimage.distance_transform_edt(h > 0.3) - 1.2) / 1.3) ** 2) * (h > 0.3)      # beach
    land = land * (1 - 0.75 * rim[..., None]) + np.array([222, 208, 168]) * 0.75 * rim[..., None]
    col = water * (1 - is_land[..., None]) + land * is_land[..., None]
    a = np.maximum(is_land, smooth(-27, -10, h))
    # nothing at the border of the picture
    e = np.minimum.reduce(np.meshgrid(*[np.minimum(np.arange(s), np.arange(s)[::-1]) for s in h.shape], indexing="ij"))
    a = a * smooth(2, 60, e)
    im = Image.fromarray(np.dstack([np.clip(col, 0, 255), a * 255]).astype(np.uint8), "RGBA").resize((size, size), Image.LANCZOS)
    im.save(os.path.join(TX, name))


def thin(p, tol):
    """Douglas-Peucker"""
    p = np.asarray(p, float)
    keep = np.zeros(len(p), bool)
    keep[[0, -1]] = True
    if np.allclose(p[0], p[-1]) and len(p) > 3:
        keep[len(p) // 2] = True
    ends = np.flatnonzero(keep)
    todo = list(zip(ends[:-1], ends[1:]))
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        d = p[b] - p[a]
        q = p[a + 1:b] - p[a]
        L = np.hypot(*d)
        dist = np.abs(d[0] * q[:, 1] - d[1] * q[:, 0]) / L if L > 1e-6 else np.hypot(q[:, 0], q[:, 1])
        i = int(dist.argmax())
        if dist[i] > tol:
            m = a + 1 + i
            keep[m] = True
            todo += [(a, m), (m, b)]
    return p[keep]


def coast(h, metres, north, west, least, tol):
    """closed lines along the water's edge, simplified to tol metres"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    k = metres / h.shape[0]
    lines = []
    for seg in plt.contour(ndimage.gaussian_filter(h, 1.0), levels=[0.2]).allsegs[0]:
        p = np.column_stack([north - (seg[:, 1] + 0.5) * k, west + (seg[:, 0] + 0.5) * k])
        if len(p) > 3 and np.linalg.norm(np.diff(p, axis=0), axis=1).sum() >= least:
            lines.append(thin(p, tol))
    plt.close()
    return lines


def flat(pts):
    return [round(float(v), 1) for p in pts for v in p[:2]]


lines, houses, areas = [], [], []        # lines: [kind, x, y, x, y ...]; kind 0 coast, 1 road, 2 track

# ---------------------------------------------------------------- the volcano island
meta = json.load(open(os.path.join(OUT, "island_meta.json"), encoding="utf-8"))
N = meta["size"]
raw = np.fromfile(os.path.join(OUT, "island_height.r16"), "<u2").reshape(N, N).astype(np.float32)
h = ((raw - 32768) / 128 * meta["z_scale"] / 100).T[::-1]      # file: rows = east, columns = north
colour = np.asarray(Image.open(os.path.join(TX, "T_IslandColor.png")).convert("RGB").resize((N, N), Image.BILINEAR), np.float32) / 255
meadow = smooth(0.22, 0.52, ndimage.gaussian_filter((colour @ np.array([0.45, 0.45, 0.1], np.float32)).T[::-1], 3))
paint(h, 10080.0, 2048, meadow, "T_Map_Island.png", 1.9)
lines += [[0, flat(c)] for c in coast(h, 10080.0, 5040.0, -5040.0, 120, 3.0)]
plan = json.load(open(os.path.join(OUT, "village_plan.json"), encoding="utf-8"))
lines += [[1, flat(thin(s["pts"], 0.8))] for s in plan["streets"]] + [[1, flat(thin(plan["access_road"], 0.8))]]
lines += [[2, flat(thin(t, 0.8))] for t in plan["tracks"]]
kit = json.load(open(os.path.join(OUT, "buildings", "kit.json"), encoding="utf-8"))
kit.update(json.load(open(os.path.join(OUT, "kit", "mesh", "kit.json"), encoding="utf-8")))
for o in plan["houses"]:
    b = kit.get(o["m"], {}).get("box") or (-4, -4, 0, 4, 4, 0)
    houses.append([round(float(v), 1) for v in (o["x"], o["y"], o["yaw"], b[0], b[1], b[3], b[4])])
P = meta["pois"]
# name, north, east, rank: 0 small, 1 large, 2 water, 3 on Isla Tormenta
places = [["Vulkan", *P["volcano_crater"]["pos"][:2], 1], ["Dorf", *P["village"]["pos"][:2], 1], ["Leuchtturm", *P["lighthouse"]["pos"][:2], 0],
          ["Piton", *P["piton"]["pos"][:2], 0], ["Jeep-Parcours", 616, -1680, 0], ["Lagune", -1950, -2350, 2], ["Nordbucht", 2950, -1150, 2],
          ["Südbucht", -3050, 1000, 2], ["Ostbucht", 250, 3950, 2], ["Castaway Cay", *P["cays"]["castaway_cay"][:2], 0],
          ["Skull Cay", *P["cays"]["skull_cay"][:2], 0], ["Throne Cay", *P["cays"]["throne_cay"][:2], 0]]

# ---------------------------------------------------------------- Isla Tormenta
lay = json.load(open(os.path.join(HERE, "fort_layout.json"), encoding="utf-8"))
cx, cy = lay["centre"]
M = lay["landscape"]["vertices"]
side = M * lay["landscape"]["spacing_m"]
fm, fr = os.path.join(OUT, "fort_meta.json"), os.path.join(OUT, "fort_height.r16")
fmeta = json.load(open(fm, encoding="utf-8")) if os.path.exists(fm) else {}
if fmeta and os.path.exists(fr) and "z_scale" in fmeta:
    f = np.fromfile(fr, "<u2").reshape(M, M).astype(np.float32)
    f = ((f - 32768) / 128 * fmeta["z_scale"] / 100).T[::-1]
else:
    print("no heights of Isla Tormenta yet: drawn after the layout")
    a = np.linspace(side / 2, -side / 2, M)[:, None] * np.ones((1, M))        # north
    b = np.linspace(-side / 2, side / 2, M)[None, :] * np.ones((M, 1))        # east
    ang = np.arctan2(b, a)
    R = 1270 + 130 * np.sin(2 * ang + 0.6) + 70 * np.sin(5 * ang + 1.0) + 45 * np.sin(9 * ang) + 22 * np.sin(17 * ang + 2)
    bx, by = lay["bay"]["centre"]
    mh = math.radians(lay["bay"]["mouth_heading"])
    along = (a - bx) * math.cos(mh) + (b - by) * math.sin(mh)
    across = np.abs(-(a - bx) * math.sin(mh) + (b - by) * math.cos(mh))
    d = np.minimum(R - np.hypot(a, b), np.minimum(np.hypot(a - bx, b - by) - lay["bay"]["radius"], np.where(along > 0, across - lay["bay"]["mouth_width"] / 2, 999)))
    f = np.where(d > 0, 2 + 20 * smooth(0, 260, d), np.maximum(d * 0.09, -30))
    f = f + (d > 0) * 245 * np.exp(-(((a - 820) / 420) ** 2 + ((b - 620) / 520) ** 2)) * smooth(0, 300, d)
paint(f, side, 1024, None, "T_Map_Fort.png", 1.9)
lines += [[0, flat(c)] for c in coast(f, side, cx + side / 2, cy - side / 2, 120, 3.0)]
if fmeta.get("roads"):                                   # as make_fort.py carved them, world metres
    lines += [[1, flat(thin([v[:2] for v in p], 1.0))] for p in fmeta["roads"].values()]
else:
    for p in lay["roads"].values():                      # the layout's corner points: a curve through them
        q = np.array(p, float)
        t = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
        s = np.linspace(0, t[-1], int(t[-1] / 12) + 2)
        q = np.column_stack([ndimage.gaussian_filter1d(np.interp(s, t, q[:, k]), 2.5, mode="nearest") for k in (0, 1)])
        lines.append([1, flat(thin(q + [cx, cy], 1.0))])
names = {"camp": "Lager", "motorpool": "Fuhrpark", "harbour": "Hafen", "command": "Kommandobunker", "subpen": "U-Boot-Bunker", "silo": "Raketensilo",
         "radar": "Radar", "shelters": "Flugzeughallen"}
for k, p in lay["pads"].items():
    x, y = p["pos"][0] + cx, p["pos"][1] + cy
    if k in ("motorpool", "harbour", "command", "silo"):
        areas.append([round(v, 1) for v in (x - p["size"][0] / 2, y - p["size"][1] / 2, x + p["size"][0] / 2, y + p["size"][1] / 2)])
    if k in names:
        places.append([names[k], x, y, 3])
sys.path.insert(0, HERE)
import fort_buildings_places as built                    # noqa: E402  what stands there
for _, x, y, yaw, hx, hy, _ in built.HOUSES + [("shelter", -725, y, 180, 9, 12, None) for _, y in built.SHELTERS]:
    houses.append([round(float(v), 1) for v in (x + cx, y + cy, yaw, -hx, -hy, hx, hy)])
for strip in built.PAVING:
    q = np.array(strip, float) + [cx, cy]
    areas.append([round(float(v), 1) for v in (*q.min(0), *q.max(0))])


def runway(r, x, y):
    return {"x": x, "y": y, "heading": r["heading_deg"], "length": r["length"], "width": r["width"]}


data = {"_": "written by Tools/make_map.py; metres, world: x = north, y = east", "fort": [cx, cy, side],
        "runways": [runway(meta["runway"], *meta["runway"]["center"]), runway(lay["runway"], lay["runway"]["centre"][0] + cx, lay["runway"]["centre"][1] + cy)],
        "lines": lines, "houses": houses, "areas": areas, "places": places}
p = os.path.join(HERE, "..", "Content", "Data", "map.json")
with open(p, "w", encoding="utf-8", newline="\n") as out:
    json.dump(data, out, ensure_ascii=False, separators=(",", ":"))
print("map.json", os.path.getsize(p) // 1024, "kB;", len(lines), "lines with", sum(len(v[1]) // 2 for v in lines), "points,", len(houses), "houses")
