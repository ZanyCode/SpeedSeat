"""Textures of the sea (build_level.py: water_material).

T_WindSea.png (1024, tiles, WAVE_TILE_M metres when read at its own size): a wind sea from a wave spectrum, with the sharp crests
and wide troughs of real waves. R, G = slope along U and V (0.5 = flat, SLOPE = full range), B = height, A = foam on crests.
T_Swell.png (256, tiles, 5 waves per tile): only the long waves of such a sea, without anything small: swell. Channels as above, SWELL = full range.
T_SeaFoam.png (512, tiles): lace of foam.
T_SeaFloor.png (4096, the island square like T_WaterDepth): R = distance to the shore (0 .. 1 = -16 m on land .. 112 m at sea),
G = coral and seagrass on the sea floor, B = distance to the edge of the reef (0 .. 1 = -80 m outside .. 80 m inside),
A = 0.5 .. 1 swamp water of the mangroves, 0.5 .. 0 strength of the surf on the reef.
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
TX = os.path.join(HERE, "out", "textures")
SLOPE = 0.7
SWELL = 0.4


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def waves(n=1024, tile=64.0, seed=3, name="T_WindSea", full=SLOPE, rms=0.17, long_only=False):
    rng = np.random.default_rng(seed)
    k1 = np.fft.fftfreq(n, 1.0 / n) * 2 * np.pi / tile
    kx, ky = np.meshgrid(k1, k1)
    k = np.hypot(kx, ky)
    k[0, 0] = 1
    kp = 2 * np.pi / (tile / 5.0)                    # longest waves: a fifth of the tile, so the repeat does not show
    ca = kx / k                                       # wind along +U
    spread = np.where(ca > 0, 0.25 + 0.75 * ca ** 2, 0.10)
    amp = np.exp(-0.7 * (kp / k) ** 2) * k ** -2.0 * np.sqrt(spread) * np.exp(-(k * 0.05) ** 2)
    if long_only:                                     # swell: a narrow band around the longest waves, running nearly one way
        amp *= np.exp(-(k / (kp * 2.1)) ** 4) * np.maximum(ca, 0) ** 2.5
    amp[0, 0] = 0
    f = np.fft.fft2(rng.standard_normal((n, n))) * amp
    re = lambda g: np.real(np.fft.ifft2(g))          # noqa: E731
    h, dx, dy = re(f), re(1j * kx / k * f), re(1j * ky / k * f)
    s = np.hypot(re(1j * kx * f), re(1j * ky * f)).std() * 1.4
    f, h, dx, dy = (q / s * rms for q in (f, h, dx, dy))
    # waves crowd together at the crests: move the surface sideways and read it back on the grid
    px = tile / n
    j, i = np.meshgrid(np.arange(n), np.arange(n))
    lam = 1.0
    u, v = np.zeros((n, n)), np.zeros((n, n))
    for _ in range(12):                               # inverse of x -> x + lam * D(x)
        at = [i - v / px, j - u / px]
        u, v = -lam * nd.map_coordinates(dx, at, order=1, mode="grid-wrap"), -lam * nd.map_coordinates(dy, at, order=1, mode="grid-wrap")
    hh = nd.map_coordinates(h, [i - v / px, j - u / px], order=3, mode="grid-wrap")
    sx, sy = (np.roll(hh, -1, 1) - np.roll(hh, 1, 1)) / (2 * px), (np.roll(hh, -1, 0) - np.roll(hh, 1, 0)) / (2 * px)
    # crests: high and strongly curved; torn
    curv = -nd.gaussian_filter(nd.laplace(nd.gaussian_filter(hh, 2, mode="wrap"), mode="wrap"), 1.5, mode="wrap")
    c = curv / curv.std() + hh / hh.std()
    # foam starts on the crest and stays behind it (the waves run along +U), thinning out
    foam = ss(np.quantile(c, 0.975), np.quantile(c, 0.998), c)
    trail, step = foam.copy(), foam
    for _ in range(int(n * 0.055)):
        step = nd.gaussian_filter1d(np.roll(step, -1, 1), 0.9, axis=0, mode="wrap") * 0.955
        trail = np.maximum(trail, step * 0.8)
    foam = nd.gaussian_filter(trail, 1.0, mode="wrap")
    print(f"waves: slope rms {np.sqrt((sx ** 2 + sy ** 2).mean()):.3f}, max {np.abs(sx).max():.2f}, height +-{np.abs(hh).max():.2f} m")
    o = np.dstack([0.5 + sx / full / 2, 0.5 + sy / full / 2, 0.5 + hh / (2 * np.abs(hh).max()), foam])
    Image.fromarray((np.clip(o, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(TX, name + ".png"))


def foam(n=512, seed=9):
    """T_SeaFoam.png: lace of foam (tiles). R = height of the lace, so a threshold makes it dense or torn; G = soft bubbles"""
    rng = np.random.default_rng(seed)
    o, w = np.zeros((n, n)), 0
    j, i = np.meshgrid(np.arange(n), np.arange(n))
    warp = [nd.gaussian_filter(rng.standard_normal((n, n)), 14, mode="wrap") for _ in range(2)]
    wx, wy = (9 * q / q.std() for q in warp)
    for pts, a in ((26, 1.0), (110, 0.7), (420, 0.45)):
        c = rng.uniform(0, n, (pts, 2))
        best = np.full((2, n, n), 1e9)
        for x, y in c:
            dx, dy = (j + wx - x + n / 2) % n - n / 2, (i + wy - y + n / 2) % n - n / 2
            d = np.hypot(dx, dy)
            best[1] = np.minimum(best[1], np.maximum(best[0], d))
            best[0] = np.minimum(best[0], d)
        e = (best[1] - best[0]) / (n / np.sqrt(pts))           # 0 on the walls between two cells
        o += a * np.exp(-(e / 0.10) ** 1.2)
        w += a
    soft = nd.gaussian_filter(rng.standard_normal((n, n)), 20, mode="wrap")
    fine = nd.gaussian_filter(rng.standard_normal((n, n)), 1.2, mode="wrap")
    o = o / w * (1 + 0.35 * soft / soft.std()) + 0.05 * fine / fine.std()
    r = np.argsort(np.argsort(o.ravel())).reshape(n, n) / n ** 2          # evenly spread values: threshold = share covered
    g = nd.gaussian_filter(r, 5, mode="wrap")
    Image.fromarray((np.dstack([r, (g - g.min()) / (g.max() - g.min()), r]) * 255).astype(np.uint8)).save(os.path.join(TX, "T_SeaFoam.png"))


def noise(n, cell_px, seed, octaves=3):
    rng = np.random.default_rng(seed)
    o, a = np.zeros((n, n)), 1.0
    for k in range(octaves):
        g = nd.gaussian_filter(rng.standard_normal((n // 4 + 1, n // 4 + 1)), max(cell_px / 4 / 2 ** k * 0.5, 0.5))
        g = nd.zoom((g - g.mean()) / g.std(), n / g.shape[0], order=3)[:n, :n]
        o[:g.shape[0], :g.shape[1]] += a * g
        a *= 0.55
    return o / o.std()


def sea():
    meta = json.load(open(os.path.join(HERE, "out", "island_meta.json")))
    n, sp = meta["size"], meta["spacing_m"]
    h = (np.fromfile(os.path.join(HERE, "out", "island_height.r16"), "<u2").reshape(n, n).astype(np.float32) - 32768) * meta["z_scale"] / 128 / 100
    land = h > 0
    # exact shoreline between the grid points: distance to the grid contour, corrected by the height over the slope near it
    d = np.where(land, -nd.distance_transform_edt(land), nd.distance_transform_edt(~land)) * sp
    gy, gx = np.gradient(nd.gaussian_filter(h, 0.7), sp)
    near = -h / np.maximum(np.hypot(gx, gy), 0.015)
    w = ss(12.0, 3.0, np.abs(d)) * ss(14.0, 6.0, np.abs(near))
    d = nd.gaussian_filter(d * (1 - w) + near * w, 0.8)
    depth = -h
    lab, cnt = nd.label(land)
    size = nd.sum(land, lab, range(1, cnt + 1))
    main = lab == int(np.argmax(size)) + 1
    dmain = nd.distance_transform_edt(~main) * sp
    # the reef: where the flat lagoon or cay floor breaks off into the deep. Distance to the 6 m line, on both sides
    flat = depth < 6.0
    dr = np.where(flat, nd.distance_transform_edt(flat), -nd.distance_transform_edt(~flat)) * sp      # + = inside
    dshore = nd.distance_transform_edt(~land) * sp
    far = ss(90, 220, dshore)                     # only real reefs, not the steep coasts
    cay = ss(500, 700, dmain) * ss(25, 70, dshore)
    where = np.maximum(far, cay)
    crest = ss(-75, -10, dr) * ss(120, 45, dr) * where
    # spurs and grooves: coral ridges run outwards across the crest, with sand channels between them
    a = np.arctan2(*np.gradient(nd.gaussian_filter(dr, 10)))
    ii, jj = np.mgrid[0:n, 0:n]
    along = nd.gaussian_filter(noise(n, 14, 1, 2), (0, 0))
    n1, n2, n3 = noise(n, 26, 2), noise(n, 10, 3, 3), noise(n, 90, 4)
    heads = ss(-0.45, 0.65, n1 * 0.45 + n2 * 0.75 + 0.3 * along)
    coral = crest * (0.18 + 0.82 * heads)
    # patch reefs in the lagoon: scattered round heads, in groups
    patch = ss(1.25, 1.75, n1 * 0.7 + n2 * 0.55 + n3 * 0.45) * ss(1.2, 2.2, depth) * ss(9, 6, depth) * ss(45, 120, dshore)
    # seagrass: larger soft meadows, paler
    grass = ss(0.9, 1.8, n3 + 0.35 * n2) * ss(1.0, 1.8, depth) * ss(12, 7, depth) * ss(35, 90, dshore) * 0.45
    floor = np.clip(np.maximum.reduce([coral, patch, grass]), 0, 1)
    dr = nd.gaussian_filter(dr, 7)
    lean = np.hypot(*np.gradient(dr, sp))                      # 1 along a clear edge, 0 on small humps, where the lines would close to rings
    surf = where * ss(-1.1, 0.4, noise(n, 70, 7, 2)) * nd.gaussian_filter(ss(0.45, 0.85, nd.minimum_filter(lean, 9)), 3)
    sw = np.asarray(Image.open(os.path.join(TX, "T_SwampWater.png")).convert("L").resize((n, n), Image.BICUBIC), np.float32) / 255
    sw = np.clip((sw - 0.55) / 0.35, 0, 1); sw = sw * sw * (3 - 2 * sw)       # half values lie along sandy beaches: a mud band at the village
    sw = sw * ss(60, 25, dmain) * ss(55, 12, np.where(main, 0, dshore))
    print(f"coral {float((floor > .5).sum()) * sp * sp / 1e6:.2f} km2, reef edge {float(((surf > .3) & (np.abs(dr) < 20)).sum()) * sp * sp / 1e6:.2f} km2")
    m = np.dstack([np.clip((d + 16) / 128, 0, 1), floor, np.clip(dr / 160 + 0.5, 0, 1), 0.5 + 0.5 * sw - 0.5 * surf * (sw < 0.01)])
    m[:8], m[-8:], m[:, :8], m[:, -8:] = [(1, 0, 0, 0.5)] * 4
    im = [Image.fromarray((m[..., k] * 255 + 0.5).astype(np.uint8)).resize((4096, 4096), Image.BICUBIC) for k in range(4)]
    Image.merge("RGBA", im).save(os.path.join(TX, "T_SeaFloor.png"))


if __name__ == "__main__":
    if "sea" not in sys.argv:
        waves()
        waves(256, 64.0, 8, "T_Swell", SWELL, 0.10, True)
        foam()
    if "waves" not in sys.argv:
        sea()
