"""Drainage relief: valleys, ravines and sharp ridges cut by running water (stream power law, implicit solver after
Braun and Willett 2013, numba).

    dh/dt = -K * A^m * S      (A = catchment area upstream, S = slope)

carve(h, cell_m, rate, base, steps) -> (new heights, catchment area in m2)
  rate   0..1 per cell, how easily the ground is cut (0 = protected)
  base   True where the water ends (sea, lakes): these cells never change
"""
import heapq

import numpy as np
from numba import njit


@njit(cache=True)
def _receivers(h, base, seed):
    """fill hollows (priority flood) and give every cell the neighbour its water flows to, plus an order from low to high"""
    n0, n1 = h.shape
    n = n0 * n1
    rec = np.full(n, -1, np.int32)
    order = np.empty(n, np.int32)
    done = np.zeros(n, np.bool_)
    fill = h.copy().ravel()
    heap = [(np.float32(0.0), np.int32(0))]
    heap.pop()
    for i in range(n0):
        for j in range(n1):
            if base[i, j] or i == 0 or j == 0 or i == n0 - 1 or j == n1 - 1:
                c = i * n1 + j
                done[c] = True
                rec[c] = c
                heapq.heappush(heap, (fill[c], np.int32(c)))
    k = 0
    while heap:
        z, c = heapq.heappop(heap)
        order[k] = c
        k += 1
        i, j = c // n1, c % n1
        for di in range(-1, 2):
            for dj in range(-1, 2):
                if di == 0 and dj == 0:
                    continue
                a, b = i + di, j + dj
                if a < 0 or b < 0 or a >= n0 or b >= n1:
                    continue
                q = a * n1 + b
                if done[q]:
                    continue
                done[q] = True
                rec[q] = c
                if fill[q] <= z:
                    fill[q] = z + 1e-3
                heapq.heappush(heap, (fill[q], np.int32(q)))
    # steepest neighbour instead of the first one that reached the cell; the weight of the diagonals is random (Rho8),
    # otherwise the valleys run in straight lines along the grid
    np.random.seed(seed)
    for i in range(1, n0 - 1):
        for j in range(1, n1 - 1):
            c = i * n1 + j
            if rec[c] == c:
                continue
            best, r = 0.0, rec[c]
            for di in range(-1, 2):
                for dj in range(-1, 2):
                    if di == 0 and dj == 0:
                        continue
                    q = c + di * n1 + dj
                    s = (fill[c] - fill[q]) / (2.0 - np.random.random() if di != 0 and dj != 0 else 1.0)
                    if s > best:
                        best, r = s, q
            rec[c] = r
    return rec, order, fill


@njit(cache=True)
def _step(h, rec, order, fill, rate, base, cell, k_dt, m, talus):
    n1 = h.shape[1]
    f = h.ravel()
    rt = rate.ravel()
    n = f.size
    area = np.full(n, cell * cell, np.float32)
    by_height = np.argsort(fill)
    for t in range(n - 1, -1, -1):
        c = by_height[t]
        r = rec[c]
        if r != c:
            area[r] += area[c]
    for t in range(n):
        c = by_height[t]
        r = rec[c]
        if r == c or rt[c] <= 0.0:
            continue
        d = cell * (1.41421356 if abs(c // n1 - r // n1) + abs(c % n1 - r % n1) == 2 else 1.0)
        if f[c] <= f[r]:
            continue
        w = k_dt * rt[c] * area[c] ** m / d
        z = (f[c] + w * f[r]) / (1.0 + w)
        lim = f[r] + talus * d            # steeper than this breaks off
        if z > lim:
            z = z + (lim - z) * 0.35 * rt[c]
        f[c] = z
    return area.reshape(h.shape)


def _resize(a, shape):
    from PIL import Image
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((shape[1], shape[0]), Image.BICUBIC), np.float32)


def _noise(shape, cells, rng):
    return _resize(rng.normal(size=(cells + 1, cells + 1)), shape)


def carve(h, cell_m, rate, base, amount=1.0, m=0.45, talus=1.2, levels=(8, 4, 2, 1), steps=(14, 10, 8, 6), wobble=6.0, creep=0.12, seed=1):
    """from a coarse grid to the full one: the main valleys first, then their branches. `wobble` = metres of noise that lets
    the streams wind, `creep` = rounding of the slopes."""
    from scipy import ndimage
    rng = np.random.default_rng(seed)
    full = h.astype(np.float32)
    delta = np.zeros_like(full)
    area = None
    for lv, n in zip(levels, steps):
        shape = tuple((s - 1) // lv + 1 for s in full.shape)
        cell = cell_m * lv
        start = _resize(ndimage.gaussian_filter(full, lv * 0.5) if lv > 1 else full, shape)
        r = np.clip(_resize(rate, shape), 0, 1)
        b = _resize(base.astype(np.float32), shape) > 0.5
        ext = cell * shape[0]
        bump = sum(_noise(shape, int(ext / (cell * k)), rng) * a for k, a in ((4, 0.35), (9, 0.6), (20, 1.0)))
        z = start + _resize(delta, shape)
        z = np.where(b, z, z + bump * wobble * lv / max(levels) * r).astype(np.float32)
        for i in range(n):
            rec, order, fill = _receivers(z, b, seed * 1000 + i)
            area = _step(z, rec, order, fill, r, b, float(cell), 0.05 * amount, m, talus)
            z = np.where(b, z, z + creep * r * (ndimage.uniform_filter(z, 3) - z)).astype(np.float32)
        delta = _resize(z - start, full.shape)
    return full + delta, area


def island_relief(h, spacing, protect, sea, seed=5):
    """The valleys of the island on every second height sample. protect 0..1: 1 = the ground stays as it is; sea = cells where
    the water ends. Returns (new heights, log of the catchment area). The grid of the solver is bent by a smooth noise, so
    that no valley follows its eight directions."""
    from scipy import ndimage
    lo = h[::2, ::2].astype(np.float32)
    cell = spacing * 2
    rng = np.random.default_rng(seed)
    shape = lo.shape
    ext = cell * (shape[0] - 1)
    bend = [sum(_noise(shape, int(ext / c), rng) * a for c, a in ((520, 70), (230, 34), (100, 13))) / cell for _ in (0, 1)]
    ii, jj = np.meshgrid(np.arange(shape[0], dtype=np.float32), np.arange(shape[1], dtype=np.float32), indexing="ij")

    def warp(a, di, dj):
        return ndimage.map_coordinates(a, [ii + di, jj + dj], order=1, mode="nearest").astype(np.float32)
    free = 1 - np.clip(protect[::2, ::2], 0, 1)
    # the dimples of the droplet erosion are smoothed away on the slopes: ridges and valley sides are clean there
    sm = np.clip((lo - 60) / 60, 0, 1) * free
    new = lo * (1 - sm) + ndimage.gaussian_filter(lo, 5) * sm
    src = ndimage.gaussian_filter(new, 2.0)
    rate = np.clip((lo - 5) / 15, 0, 1) * (0.15 + 0.85 * free)
    w_src = warp(src, *bend)
    out, area = carve(w_src, cell, warp(rate, *bend), warp(sea[::2, ::2].astype(np.float32), *bend) > 0.5, amount=1.0, wobble=6.0, seed=seed)
    d = out - w_src
    vi, vj = -bend[0], -bend[1]
    for _ in range(6):
        vi, vj = -warp(bend[0], vi, vj), -warp(bend[1], vi, vj)
    d, area = warp(d, vi, vj), warp(np.log(area), vi, vj)
    cap = 3.0 + 85.0 * np.clip((lo - 14) / 260, 0, 1) ** 0.8           # shallow washes on the plain, ravines on the volcano
    cut = np.maximum(-d, 0)
    new = new + (np.clip(d, 0, 3) * 0.5 - cap * (1 - np.exp(-cut / cap))) * np.clip((lo - 5) / 6, 0, 1) * free
    # gentle swells on the plain
    swell = (_noise(shape, int(ext / 110), rng) * 0.9 + _noise(shape, int(ext / 38), rng) * 0.35) * np.clip((lo - 8) / 10, 0, 1) * free
    delta = _resize(new + swell - lo, h.shape)
    return (h + delta).astype(np.float32), _resize(area, h.shape)
