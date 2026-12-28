"""Water on the bare cone: branching gullies with sharp ribs, hard lava layers that stand out as steps, scree below them
(Tools/make_island.py). Stream power erosion after Braun and Willett (2013), solved from the bottom up."""
import numpy as np
from numba import njit


@njit(cache=True)
def _step(h, k, free, cell, jit, m, order):
    n0, n1 = h.shape
    size = n0 * n1
    rec = np.empty(size, np.int64)
    dist = np.ones(size, np.float32)
    for i in range(n0):
        for j in range(n1):
            c = i * n1 + j
            rec[c] = c
            best = 0.0
            for a in range(-1, 2):
                for b in range(-1, 2):
                    p, q = i + a, j + b
                    if (a or b) and 0 <= p < n0 and 0 <= q < n1:
                        d = cell * (1.41421356 if a and b else 1.0)
                        s = (h[i, j] - h[p, q]) / d * (1.0 + jit[p, q])
                        if s > best:
                            best = s
                            rec[c] = p * n1 + q
                            dist[c] = d
    area = np.full(size, cell * cell, np.float32)
    for x in range(size - 1, -1, -1):                     # from the highest cell down
        c = order[x]
        if rec[c] != c:
            area[rec[c]] += area[c]
    hf = h.ravel()
    kf, ff = k.ravel(), free.ravel()
    for x in range(size):                                 # from the lowest cell up
        c = order[x]
        r = rec[c]
        if r != c:
            f = kf[c] * ff[c] * max(area[c] - 260.0, 0.0) ** m / dist[c]
            hf[c] = (hf[c] + f * hf[r]) / (1 + f)
    return area.reshape(n0, n1)


@njit(cache=True)
def _slip(h, free, cell, tan):
    """rock steeper than `tan` breaks off and lies one cell below"""
    n0, n1 = h.shape
    out = h.copy()
    for i in range(1, n0 - 1):
        for j in range(1, n1 - 1):
            for a, b, d in ((1, 0, 1.0), (0, 1, 1.0), (1, 1, 1.4142), (1, -1, 1.4142)):
                p, q = i + a, j + b
                e = h[i, j] - h[p, q]
                lim = tan[i, j] * cell * d
                if abs(e) > lim:
                    t = 0.12 * (abs(e) - lim) * (1 if e > 0 else -1)
                    w = min(free[i, j], free[p, q])
                    out[i, j] -= t * w
                    out[p, q] += t * w
    return out


def erode(h, free, cell, noise, steps=70, strength=0.0165, m=0.64, seed=3):
    """h, free (0..1 = how much may change), noise(wavelength in m, seed) -> -1..1 on the grid of h.
    Returns heights, log of the catchment area and the loose rock that came to rest (m)."""
    rng = np.random.default_rng(seed)
    h0 = h.astype(np.float32)
    h = h0 + free * (9.0 * noise(190, 4) + 4.0 * noise(70, 1) + 1.6 * noise(24, 2) + 0.7 * rng.standard_normal(h.shape).astype(np.float32))
    bend = 40.0 * noise(420, 5) + 9.0 * noise(80, 6)
    patch = np.clip(noise(210, 8) * 2.2 + 0.35, 0, 1)
    scree = np.zeros_like(h)
    for s in range(steps):
        lay = (h + bend) / 58.0                          # few thick flows, here and there, with soft ash between them
        fr = lay - np.floor(lay)
        hard = np.clip((fr - 0.66) / 0.05, 0, 1) * np.clip((1.0 - fr) / 0.03, 0, 1) * patch
        k = strength * (1.0 - 0.72 * hard) * (1 + 0.5 * noise(120, 7))
        jit = (0.35 * rng.random(h.shape)).astype(np.float32)
        order = np.argsort(h.ravel(), kind="stable")
        area = _step(h, k.astype(np.float32), free, cell, jit, m, order)
        tan = (0.80 + 0.95 * hard).astype(np.float32)
        for _ in range(2):
            n = _slip(h, free, cell, tan)
            scree += np.maximum(n - h, 0)
            h = n
    p = np.pad(h, 1, mode="edge")                         # single cells that jump by themselves are only saw teeth on this grid
    mean = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4
    h = h + 0.35 * free * (mean - h)
    return h, np.log(area), scree
