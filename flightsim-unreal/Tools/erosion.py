"""Particle-based hydraulic erosion (after H. T. Beyer 2015 / S. Lague) + thermal relaxation, numba.

erode(h, cell_m, droplets, seed, protect) -> (h_new, flow)
  h        heights in metres (2D float32), land > 0
  cell_m   grid spacing in metres
  protect  0..1 per cell, 1 = untouched (runway, village)
  flow     number of droplet steps per cell (flow accumulation: valley floors, stream beds)
"""
import math

import numpy as np
from numba import njit


@njit(cache=True)
def _height_grad(h, x, y):
    n0 = h.shape[0]
    i = int(x)
    j = int(y)
    if i < 0 or j < 0 or i >= n0 - 1 or j >= h.shape[1] - 1:
        return 0.0, 0.0, 0.0
    u = x - i
    v = y - j
    a = h[i, j]
    b = h[i + 1, j]
    c = h[i, j + 1]
    d = h[i + 1, j + 1]
    gx = (b - a) * (1 - v) + (d - c) * v
    gy = (c - a) * (1 - u) + (d - b) * u
    hh = a * (1 - u) * (1 - v) + b * u * (1 - v) + c * (1 - u) * v + d * u * v
    return hh, gx, gy


@njit(cache=True)
def _run(h, protect, flow, starts, radius, inertia, cap_k, min_cap, dep_k, ero_k, evap, grav, life):
    n0, n1 = h.shape
    # erosion brush
    offs = []
    ws = []
    for di in range(-radius, radius + 1):
        for dj in range(-radius, radius + 1):
            dd = math.sqrt(di * di + dj * dj)
            if dd <= radius:
                offs.append((di, dj))
                ws.append(1.0 - dd / radius + 1e-3)
    wsum = 0.0
    for w in ws:
        wsum += w
    for k in range(starts.shape[0]):
        x = starts[k, 0]
        y = starts[k, 1]
        dx = 0.0
        dy = 0.0
        speed = 1.0
        water = 1.0
        sed = 0.0
        for step in range(life):
            i = int(x)
            j = int(y)
            if i < 1 or j < 1 or i >= n0 - 2 or j >= n1 - 2:
                break
            u = x - i
            v = y - j
            hh, gx, gy = _height_grad(h, x, y)
            if hh < 0.05:   # reached the sea: drop the load as a small fan
                h[i, j] += sed * 0.5
                break
            flow[i, j] += water
            dx = dx * inertia - gx * (1 - inertia)
            dy = dy * inertia - gy * (1 - inertia)
            ln = math.sqrt(dx * dx + dy * dy)
            if ln < 1e-9:
                break
            dx /= ln
            dy /= ln
            x += dx
            y += dy
            nh, _, _ = _height_grad(h, x, y)
            if nh == 0.0 and (int(x) < 0 or int(y) < 0 or int(x) >= n0 - 1 or int(y) >= n1 - 1):
                break
            dh = nh - hh
            cap = max(-dh * speed * water * cap_k, min_cap)
            p = 1.0 - protect[i, j]
            if sed > cap or dh > 0:
                dep = min(dh, sed) if dh > 0 else (sed - cap) * dep_k
                sed -= dep
                dep *= p
                h[i, j] += dep * (1 - u) * (1 - v)
                h[i + 1, j] += dep * u * (1 - v)
                h[i, j + 1] += dep * (1 - u) * v
                h[i + 1, j + 1] += dep * u * v
            else:
                ero = min((cap - sed) * ero_k, -dh) * p
                for q in range(len(offs)):
                    ii = i + offs[q][0]
                    jj = j + offs[q][1]
                    if ii < 0 or jj < 0 or ii >= n0 or jj >= n1:
                        continue
                    w = ws[q] / wsum * ero
                    take = min(w, max(h[ii, jj] - 0.3, 0.0))   # never dig land below sea level
                    h[ii, jj] -= take
                    sed += take
            speed = math.sqrt(max(speed * speed + dh * grav, 0.0))
            water *= 1 - evap


@njit(cache=True)
def _thermal(h, protect, talus, iters, rate):
    n0, n1 = h.shape
    for it in range(iters):
        for i in range(1, n0 - 1):
            for j in range(1, n1 - 1):
                if h[i, j] <= 0.5:
                    continue
                for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    d = h[i, j] - h[i + di, j + dj]
                    if d > talus:
                        m = (d - talus) * rate * (1 - protect[i, j])
                        h[i, j] -= m
                        h[i + di, j + dj] += m


def erode(h, cell_m, droplets=400000, seed=1, protect=None, talus_deg=38.0, cap=8.0, ero=0.5, life=90):
    hu = (h / cell_m).astype(np.float64)              # heights in cell units
    pr = np.zeros_like(hu) if protect is None else protect.astype(np.float64)
    flow = np.zeros_like(hu)
    rng = np.random.default_rng(seed)
    land = np.argwhere(h > 2.0)
    pick = land[rng.integers(0, len(land), droplets)].astype(np.float64) + rng.random((droplets, 2))
    _run(hu, pr, flow, pick, 3, 0.05, cap, 0.01, 0.3, ero, 0.012, 4.0, life)
    _thermal(hu, pr, math.tan(math.radians(talus_deg)), 20, 0.25)
    return (hu * cell_m).astype(np.float32), flow.astype(np.float32)
