"""Generates the Caribbean island heightmap for the Unreal prototype.

Output (next to this script, in ../Content/Generated/ is not used; raw data lives in Tools/out/):
  island_height.r16   2017 x 2017 uint16, Unreal landscape format
  island_preview.png  colour preview
  island_meta.json    landscape placement + runway

World: Unreal X = north, Y = east, metres here. Landscape spacing 3 m -> 6 km square,
centred on the origin. Sea level = 0 m.
"""
import json
import math
import os

import numpy as np
from PIL import Image

N = 2017
SPACING = 3.0
EXTENT = (N - 1) * SPACING
Z_SCALE = 140.0          # landscape Z scale (cm): +-358 m range
SEED = 172

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

RUNWAY = {"center": (-420.0, -980.0), "heading_deg": 62.0, "length": 1100.0, "width": 30.0, "elevation": 5.0}


def value_noise(shape, cells, rng):
    """Smooth value noise in [-1, 1] with `cells` lattice cells across the map."""
    g = rng.uniform(-1, 1, (cells + 3, cells + 3))
    h, w = shape
    y = np.linspace(0, cells, h)
    x = np.linspace(0, cells, w)
    xi = np.floor(x).astype(int)
    yi = np.floor(y).astype(int)
    xf = x - xi
    yf = y - yi
    sx = xf * xf * (3 - 2 * xf)
    sy = yf * yf * (3 - 2 * yf)
    a = g[np.ix_(yi, xi)]
    b = g[np.ix_(yi, xi + 1)]
    c = g[np.ix_(yi + 1, xi)]
    d = g[np.ix_(yi + 1, xi + 1)]
    top = a + (b - a) * sx[None, :]
    bot = c + (d - c) * sx[None, :]
    return top + (bot - top) * sy[:, None]


def fbm(shape, base_cells, octaves, rng, gain=0.5):
    total = np.zeros(shape)
    amp = 1.0
    norm = 0.0
    cells = base_cells
    for _ in range(octaves):
        total += amp * value_noise(shape, cells, rng)
        norm += amp
        amp *= gain
        cells *= 2
    return total / norm


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def main():
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(SEED)
    coords = np.linspace(-EXTENT / 2, EXTENT / 2, N)
    # rows = X (north), cols = Y (east)
    X, Y = np.meshgrid(coords, coords, indexing="ij")

    warp_x = fbm((N, N), 3, 5, rng) * 480
    warp_y = fbm((N, N), 3, 5, rng) * 480
    cx, cy = 150.0, 200.0
    px = (X + warp_x - cx) / 1500.0
    py = (Y + warp_y - cy) / 1800.0
    r = np.sqrt(px * px + py * py)
    # Signed "distance" to the coast in metres (negative inside).
    d = (r - 1.0) * 1650.0

    theta = np.arctan2(py, px)
    # Lagoon + barrier reef on the south-east side (theta around -2.2 rad = south / south-east).
    lagoon_mask = np.clip(np.cos(theta + 2.3) * 1.6, 0, 1) ** 0.7
    lagoon_w = 520 + 200 * fbm((N, N), 6, 2, rng)

    hills = fbm((N, N), 5, 7, rng)
    ridges = 1 - np.abs(fbm((N, N), 3, 6, rng))
    # Mountain massif in the north-east.
    mx, my = 650.0, 800.0
    md = np.sqrt((X - mx) ** 2 / 900.0 ** 2 + (Y - my) ** 2 / 1150.0 ** 2)
    mountain = np.clip(1 - md, 0, 1) ** 1.6 * 330 * (0.75 + 0.35 * ridges)
    second = np.clip(1 - np.sqrt((X + 450) ** 2 + (Y - 1350) ** 2) / 650.0, 0, 1) ** 1.8 * 150

    inland = -d
    h_land = np.where(inland < 70, inland * 0.028, 1.96 + (inland - 70) * 0.018)
    h_land = np.minimum(h_land, 14 + (inland - 600) * 0.01)
    rolling = hills * 18 * smoothstep(80, 500, inland)
    h_land = h_land + rolling + (mountain + second) * smoothstep(120, 700, inland)

    # Sea: open coast drops steeply, lagoon side stays shallow up to the reef.
    open_sea = -np.minimum(d * 0.05, 45) - smoothstep(0, 40, d) * 0.8
    lag_t = d / lagoon_w
    lagoon_floor = -1.0 - 2.8 * smoothstep(0, 0.35, lag_t) + 0.6 * fbm((N, N), 24, 3, rng)
    reef = np.exp(-((lag_t - 1.0) / 0.06) ** 2)
    motu_noise = fbm((N, N), 30, 2, rng)
    reef_h = -0.7 + reef * (0.4 + np.where(motu_noise > 0.35, 2.4, 0.0))
    beyond = -np.minimum((d - lagoon_w) * 0.06, 45) - 1.0
    h_lagoon = np.where(lag_t < 0.85, lagoon_floor,
                        np.where(lag_t < 1.15, np.maximum(lagoon_floor, reef_h) * (reef > 0.05) + lagoon_floor * (reef <= 0.05), beyond))
    h_lagoon = np.where((lag_t > 0.88) & (lag_t < 1.12), np.maximum(h_lagoon, reef_h), h_lagoon)
    h_sea = open_sea * (1 - lagoon_mask) + h_lagoon * lagoon_mask

    h = np.where(d < 0, h_land, h_sea)

    # Runway: flat strip with a smooth shoulder.
    rcx, rcy = RUNWAY["center"]
    hd = math.radians(RUNWAY["heading_deg"])
    fx, fy = math.cos(hd), math.sin(hd)
    lx = (X - rcx) * fx + (Y - rcy) * fy
    ly = -(X - rcx) * fy + (Y - rcy) * fx
    half_l = RUNWAY["length"] / 2 + 120
    half_w = RUNWAY["width"] / 2 + 70
    rd = np.maximum(np.abs(lx) - half_l, 0) ** 2 + np.maximum(np.abs(ly) - half_w, 0) ** 2
    rd = np.sqrt(rd)
    blend = 1 - smoothstep(0, 180, rd)
    h = h * (1 - blend) + RUNWAY["elevation"] * blend

    h = np.clip(h, -60, 355)
    raw = np.clip(np.round(h * 100.0 / Z_SCALE * 128.0 + 32768), 0, 65535).astype("<u2")
    # Unreal heightmaps are row-major with X (north) varying fastest: rows = Y, columns = X.
    raw.T.copy().tofile(os.path.join(OUT, "island_height.r16"))

    # Preview: row 0 = south at the bottom? Unreal landscape row = Y axis, column = X axis.
    rgb = np.zeros((N, N, 3), np.uint8)
    deep = h < -8
    shallow = (h >= -8) & (h < 0)
    rgb[deep] = (20, 70, 120)
    t = np.clip((h[shallow] + 8) / 8, 0, 1)[:, None]
    rgb[shallow] = (np.array([20, 110, 160]) * (1 - t) + np.array([90, 220, 210]) * t).astype(np.uint8)
    sand = (h >= 0) & (h < 2.2)
    rgb[sand] = (235, 220, 170)
    land = h >= 2.2
    g = np.clip(h[land] / 330, 0, 1)[:, None]
    rgb[land] = (np.array([40, 120, 40]) * (1 - g) + np.array([120, 110, 95]) * g).astype(np.uint8)
    rgb[blend > 0.98] = (90, 90, 90)
    img = Image.fromarray(np.flipud(rgb))  # north up
    img.resize((1024, 1024)).save(os.path.join(OUT, "island_preview.png"))

    meta = {
        "size": N, "spacing_m": SPACING, "z_scale": Z_SCALE,
        "landscape_location_cm": [-EXTENT / 2 * 100, -EXTENT / 2 * 100, 0.0],
        "runway": RUNWAY,
        "height_min": float(h.min()), "height_max": float(h.max()),
        "land_fraction": float((h > 0).mean()),
    }
    with open(os.path.join(OUT, "island_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
