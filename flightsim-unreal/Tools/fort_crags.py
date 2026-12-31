"""Broken rock for the inland slopes of the military island (called by make_fort.py on the finished heights).

The slopes away from the coast were smooth bulges. Rain cuts gullies into them, beds of lava stand out as ledges with broken edges, and what
falls lies as a fan below. Only ground steeper than about 25 degrees that is far from the coast, roads, pads and openings moves, by a few metres.
"""
import numpy as np
from scipy import ndimage as nd

from erosion import erode


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(shape, cell, seed):
    """soft noise with a mean of 0 and a spread of 1; cell = size of its forms in samples"""
    r = np.random.default_rng(seed)
    g = nd.gaussian_filter(r.standard_normal(shape), cell * 0.5, mode="wrap")
    return g / g.std()


def crags(h, sp, dl, free, droplets=420000):
    """h, dl (m from the shore), free (m to the next thing that must keep its height) [x, y] -> new heights, amount of rock 0..1"""
    def steep(a, s):
        return np.degrees(np.arctan(np.hypot(*np.gradient(nd.gaussian_filter(a, s), sp))))
    m = ss(23, 33, nd.gaussian_filter(nd.maximum_filter(steep(h, 2.0), 5), 2)) * ss(95, 160, dl) * ss(9, 26, free) * (h > 8)
    i, j = np.where(m > 0.02)
    a, b, c, d = max(i.min() - 20, 0), i.max() + 20, max(j.min() - 20, 0), j.max() + 20
    H, M = h[a:b, c:d].astype(np.float64), m[a:b, c:d]
    n = max(H.shape)
    pad = lambda v, mode="edge": np.pad(v, ((0, n - H.shape[0]), (0, n - H.shape[1])), mode=mode)
    H, M = pad(H), pad(M, "constant")
    rough = (noise(H.shape, 5, 81) * 0.55 + noise(H.shape, 14, 82) * 1.1) * M
    e, _ = erode((H + rough).astype(np.float32), sp, droplets=droplets, seed=9, protect=1 - M, talus_deg=56.0)
    cut = np.clip(e - H, -7.0, 3.0)
    g = H + cut * M
    s = np.tan(np.radians(steep(g, 1.6)))
    bend = noise(H.shape, 60, 83) * 7 + noise(H.shape, 17, 84) * 2.6 + noise(H.shape, 7, 87) * 0.7
    for size, part, seed in ((21.0, 0.62, 85), (8.5, 0.50, 86)):          # tall steps first, small ones on them
        f = (g + bend) / size
        k = np.floor(f)
        f = f - k
        where = ss(-0.5, 0.15, noise(H.shape, 11 + size * 0.5, seed)) * ss(0.45, 0.75, s) * M
        lip = 0.5 + 0.16 * noise(H.shape, 5, seed + 10)          # the edge runs in and out
        lip = np.clip(lip, 0.25, 0.75)
        g = g + (ss(lip - 0.15, lip + 0.15, f) - f) * size * part * where
    g = g + noise(H.shape, 2.6, 88) * 0.30 * M * ss(0.4, 0.8, s)
    move = 6.0 * np.tanh((g - H) / 6.0)
    out = h.copy()
    out[a:b, c:d] = (h[a:b, c:d] + (move * ss(0, 0.6, M))[:b - a, :d - c]).astype(h.dtype)
    return out, m.astype(np.float32)
