"""Rock meshes that lie over the landscape where its 2.5 m grid is too smooth for rock (Blender, numpy): the banks of the waterfall
pool and the brook, the wall and rim of the crater, the lava in front of the look-out. They get the landscape's own material
(Content/Python/rocks.py), so colour and transitions fit; where the rock ends the mesh dives below the ground.

Run:  blender.exe -b -P Tools/build_crags.py [-- basin crater lava preview]
Reads Tools/out/island_meta.json and island_height.r16; run it after every change of the heights.
Writes Tools/out/crags/crag_<name>_<k>.fbx (metres relative to `pieces` in <name>.json) and <name>.f32: heights of the
rock's surface on a grid, so that stones and plants can stand on it.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_rocks import blocks, export, preview, strata, surface, vnoise  # noqa: E402

OUT = os.path.join(HERE, "out", "crags")
meta = json.load(open(os.path.join(HERE, "out", "island_meta.json")))
N, SP = meta["size"], meta["spacing_m"]
HALF = (N - 1) * SP / 2
LAND = ((np.fromfile(os.path.join(HERE, "out", "island_height.r16"), "<u2").reshape(N, N).astype(np.float32) - 32768) * meta["z_scale"] / 12800)
INFO = {}


def ground(x, y):
    fi, fj = (x + HALF) / SP, (y + HALF) / SP
    i, j = np.floor(fi).astype(int), np.floor(fj).astype(int)
    a, b = fi - i, fj - j
    return ((LAND[j, i] * (1 - a) + LAND[j, i + 1] * a) * (1 - b) + (LAND[j + 1, i] * (1 - a) + LAND[j + 1, i + 1] * a) * b).astype(np.float32)


def ss(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def n2(x, y, cell, seed):
    return vnoise(x, y, np.zeros_like(x), cell, seed)


def block_height(x, y, cell, seed, tilt=0.35):
    """2D cells of broken rock: height offset -1..1 of the block with its own tilt, and the distance to the joint (m)"""
    J = [np.random.default_rng(seed + q).random((64, 64), dtype=np.float32) for q in range(5)]
    gx, gy = x / cell + 500, y / cell + 500
    bx, by = np.floor(gx).astype(int), np.floor(gy).astype(int)
    d1 = np.full(x.shape, 9e9, np.float32)
    d2, val = d1.copy(), np.zeros(x.shape, np.float32)
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            i = ((bx + ox) % 64, (by + oy) % 64)
            px, py = (bx + ox + 0.12 + 0.76 * J[0][i] - gx) * cell, (by + oy + 0.12 + 0.76 * J[1][i] - gy) * cell
            d = px * px + py * py
            near = d < d1
            v = J[2][i] * 2 - 1 - ((J[3][i] - 0.5) * px + (J[4][i] - 0.5) * py) * 2 * tilt / cell * 2
            d2, val, d1 = np.where(near, d1, np.minimum(d2, d)), np.where(near, v, val), np.where(near, d, d1)
    return val, (np.sqrt(d2) - np.sqrt(d1)) / 2


def tidy(d):
    """no spikes thinner than two cells"""
    for f in (np.maximum, np.minimum):
        for ax in range(3):
            d = f(f(np.roll(d, 1, ax), np.roll(d, -1, ax)), d)
    return d


def grounded(d, zz, g, depth=0.8):
    """no gaps under the rock and nothing that balances: every column is solid from its top down into the ground"""
    d = np.minimum.accumulate(d[:, :, ::-1], 2)[:, :, ::-1]
    return np.minimum(d, zz - (g - depth)[..., None])


def save_heights(name, x0, y0, step, z):
    """z[ix, iy], NaN where there is no rock above the ground"""
    z.astype("<f4").tofile(os.path.join(OUT, name + ".f32"))
    INFO.setdefault("heights", {})[name] = [x0, y0, step, z.shape[0], z.shape[1]]


def top_of(d, zaxis):
    """highest solid cell of every column (d[ix, iy, iz])"""
    ins = d < 0
    k = ins.shape[2] - 1 - np.argmax(ins[:, :, ::-1], 2)
    return np.where(ins.any(2), zaxis[k], -9999.0).astype(np.float32)


def basin():
    """both banks of the pool and of the brook: ledges that step down to the water, blocks and rubble on them"""
    wf = meta["pois"]["waterfall"]
    (e0x, e0y), (e1x, e1y) = wf["edge"]
    nx, ny = e1x - e0x, e1y - e0y
    pool = wf["pool_z"]
    br = np.array(wf["brook"], np.float32)[:34]
    lv = np.minimum(br[:, 2] + 0.7, pool - 0.03)                       # water level (Tools/build_waterfall.py)
    cell = 0.34
    lo = np.array([min(br[:, 0].min(), e0x) - 26, min(br[:, 1].min(), e0y) - 24], np.float32)
    hi = np.array([max(br[:, 0].max(), e0x) + 30, max(br[:, 1].max(), e0y) + 24], np.float32)
    ax, ay = np.arange(lo[0], hi[0], cell, dtype=np.float32), np.arange(lo[1], hi[1], cell, dtype=np.float32)
    x, y = np.meshgrid(ax, ay, indexing="ij")
    g = ground(x, y)
    n, a = (x - e0x) * nx + (y - e0y) * ny, -(x - e0x) * ny + (y - e0y) * nx
    # distance to the brook and the water level beside it
    bd, bl = np.full(x.shape, 9e9, np.float32), np.zeros(x.shape, np.float32)
    for (p, q, u, v) in zip(br[:-1], br[1:], lv[:-1], lv[1:]):
        t = np.clip(((x - p[0]) * (q[0] - p[0]) + (y - p[1]) * (q[1] - p[1])) / max((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2, 1e-6), 0, 1)
        d = np.hypot(x - p[0] - t * (q[0] - p[0]), y - p[1] - t * (q[1] - p[1]))
        bl, bd = np.where(d < bd, u + t * (v - u), bl), np.minimum(d, bd)
    pq = np.hypot((n - 17.0) / 17.5, a / 15.0)                         # 1 = shore of the pool
    wob = n2(x, y, 9, 51) * 0.65 + n2(x, y, 3.6, 52) * 0.35
    # where rock shows: along the water and at the foot of the wall closed, further up the bank in separate outcrops
    near = np.maximum(ss(21.0, 10.0, bd + 8.0 * wob), ss(2.5, 1.7, pq + 0.45 * wob) * ss(-1, 3, n))
    foot = ss(15.0, 6.0, n + 4 * wob) * ss(2.0, 5.0, n) * ss(62, 48, np.abs(a))
    out = ss(0.10, 0.36, n2(x, y, 11, 53) + 0.35 * n2(x, y, 4, 54)) * ss(38, 26, np.minimum(bd, (pq - 1) * 16 + 4)) * ss(0, 4, n)
    cover = np.sqrt(np.clip(np.maximum(np.maximum(near, foot), out), 0, 1))
    # the ground broken into ledges of 1.2 to 2.4 m with upright, jagged fronts, blocks of three sizes with flat tilted tops on them
    b1, c1 = block_height(x + 0.5 * n2(x, y, 6, 57), y + 0.5 * n2(x, y, 6, 58), 3.1, 60, 0.45)
    b2, c2 = block_height(x, y, 1.45, 70, 0.7)
    b3, c3 = block_height(x, y, 0.8, 80, 0.8)
    st = 1.75 + 0.55 * n2(x, y, 16, 55)
    t = (g + 0.7 * n2(x, y, 9, 56) + 0.75 * b1 + 0.30 * b2 + 0.10 * x) / st                 # the fronts follow the joints of the blocks
    f = np.floor(t)
    led = (f + 0.5 - t) * st * 0.95
    broken = ss(-0.1, 0.35, n2(x, y, 8, 64))                              # rubble fields between the ledges
    rel = led + 0.45 * b1 + 0.42 * b2 * (0.6 + broken) + 0.26 * b3 * (0.4 + broken) - 0.8 * ss(0.26, 0.0, c1) - 0.35 * ss(0.17, 0.0, c2)
    # pockets of soil: there the ground shows, for ferns and bushes
    soil = ss(0.22, 0.38, n2(x, y, 8.5, 65) + 0.3 * n2(x, y, 3, 66)) * ss(3.4, 5.5, bd)
    z = g + rel + 1.15 - 2.6 * soil
    z = np.where(cover < 1, g + (z - g + 1.3) * cover - 1.3, z)
    # the water stays free: bed under the level, ragged edge from 1.9 to 3.5 m
    half = 1.9 + 0.9 * ss(-0.4, 0.8, n2(x, y, 4.5, 61))
    free = bl - 0.32 - 0.25 * ss(1.5, 0.0, bd) + 0.18 * b2
    w = ss(half, half + 1.5, bd)
    inb = (bd < 6) & (pq > 1.02)
    z = np.where(inb, np.where(w < 1, np.minimum(z, free) * (1 - w) + z * w, z), z)
    z = np.where(pq < 1.12, np.minimum(z, pool - 0.35 + 8.0 * (pq - 1.0) + 0.5 * b2), z)
    z = np.where((np.abs(a) < 5.5) & (n < 9), g - 1.5, z)               # nothing under the falling water
    z = np.where(n < 1.5, g - 1.5, z)
    gs = np.gradient(ndsmooth(g), cell)
    z = z - 3.0 * ss(1.3, 1.9, np.hypot(gs[0], gs[1])) * (n < 14)            # not up the sheer wall: there stand the scans
    dx = np.minimum(np.minimum(x - lo[0], hi[0] - x), np.minimum(y - lo[1], hi[1] - y))
    z = z - 2.0 * ss(3.0, 0.8, dx)
    # solid with overhanging ledges: a sheared field above the ground, layers undercut a little
    w0, w1 = -2.2, 4.6
    aw = np.arange(w0, w1, cell * 0.8, dtype=np.float32)
    W = aw[None, None, :]
    zz = g[..., None] + W
    slope = np.gradient(ndsmooth(g), cell)
    q = 1 / np.sqrt(1 + slope[0] ** 2 + slope[1] ** 2)
    X, Y = np.broadcast_to(x[..., None], zz.shape), np.broadcast_to(y[..., None], zz.shape)
    d = (zz - z[..., None]) * q[..., None] + (0.30 * strata(zz + 0.12 * X, 62, 0.55) + 0.07 * vnoise(X, Y, zz, 0.7, 63)) * cover[..., None]
    d = grounded(tidy(d), zz, g, np.maximum(0.8, g - z + 0.2))        # where no rock belongs it stays hidden
    v, f = surface(d, (0, 0, 0), 1.0)
    save_heights("basin", float(lo[0]), float(lo[1]), cell, np.where(top_of(d, aw) > -99, g + top_of(d, aw), np.nan))
    v = np.stack([lo[0] + v[:, 0] * cell, lo[1] + v[:, 1] * cell, v[:, 2] * cell * 0.8 + w0], 1)
    v[:, 2] += ground(v[:, 0], v[:, 1])
    return pieces("basin", v, f, 1, 76000, 0)


def ndsmooth(g):
    for _ in range(4):
        g = (g + np.roll(g, 1, 0) + np.roll(g, -1, 0) + np.roll(g, 1, 1) + np.roll(g, -1, 1)) / 5
    return g


def lava():
    """the lava in front of the look-out: plates of crust, broken, tilted against each other, with rubble in the gaps"""
    cx, cy, cell = 975.0, 912.0, 0.42
    ax, ay = np.arange(cx - 58, cx + 74, cell, dtype=np.float32), np.arange(cy - 62, cy + 62, cell, dtype=np.float32)
    x, y = np.meshgrid(ax, ay, indexing="ij")
    g = ground(x, y)
    rim = np.minimum(np.minimum(x - ax[0], ax[-1] - x), np.minimum(y - ay[0], ay[-1] - y))
    wx, wy = x + 2.6 * n2(x, y, 13, 21), y + 2.6 * n2(x, y, 13, 22)
    b1, c1 = block_height(wx, wy, 7.5, 30, 0.75)
    b2, c2 = block_height(wx + 0.6 * n2(x, y, 3, 23), wy, 3.0, 40, 0.6)
    b3, c3 = block_height(x, y, 1.15, 50, 0.7)
    ridge = ss(0.16, 0.0, np.abs(n2(x, y, 30, 24)))                      # pressure ridges: the plates stand steeper
    clink = ss(0.05, 0.45, n2(x, y, 16, 25) + 0.4 * n2(x, y, 6, 26))      # fields of clinker between them
    b4, _ = block_height(x, y, 0.95, 55, 0.9)
    z = 0.62 * b1 * (1 + 1.3 * ridge) + 0.34 * b2 * (0.7 + clink + ridge) + 0.30 * b3 * (0.45 + clink) + 0.27 * b4 * (0.7 + clink) + 0.5 * ridge
    z = z - 0.75 * ss(0.38, 0.0, c1) - 0.25 * ss(0.18, 0.0, c2) * (0.3 + clink)
    # soil and ash fill the low places: there the ground itself shows, with its grass
    soil = ss(0.22, 0.50, n2(x, y, 24, 27) + 0.3 * n2(x, y, 7, 28))
    z = z + 0.85 - 3.2 * soil - 2.6 * ss(12.0, 1.5, rim + 6 * n2(x, y, 9, 29))
    look = np.hypot(x - 940, y - 885)
    z = np.where(look < 7, z - 1.8 * ss(7, 3.5, look), z)                 # the look-out stands free
    w0, w1 = -1.8, 3.6
    aw = np.arange(w0, w1, cell * 0.75, dtype=np.float32)
    X, Y = np.broadcast_to(x[..., None], (*x.shape, len(aw))), np.broadcast_to(y[..., None], (*x.shape, len(aw)))
    zz = g[..., None] + aw
    d = aw[None, None, :] - z[..., None]
    d = d + 0.30 * np.clip(1 - np.abs((d + 0.55) / 0.3), 0, 1) * (vnoise(X, Y, zz, 3.0, 31)[...] > -0.2) + 0.10 * vnoise(X, Y, zz, 0.8, 32)      # hollow under the edges of the plates
    d = np.minimum(tidy(d), zz - g[..., None] + 0.8)
    top = top_of(d, aw)
    save_heights("lava", float(ax[0]), float(ay[0]), cell, np.where(top > -99, g + top, np.nan))
    v, f = surface(d, (0, 0, 0), 1.0)
    v = np.stack([ax[0] + v[:, 0] * cell, ay[0] + v[:, 1] * cell, v[:, 2] * cell * 0.75 + w0], 1)
    v[:, 2] += ground(v[:, 0], v[:, 1])
    return pieces("lava", v, f, 1, 56000, 0)


def crater():
    """the wall inside the crater and its rim: layers that stand out as ledges, tall joint blocks, gullies, a jagged edge"""
    cx, cy = meta["pois"]["volcano_crater"]["pos"][:2]
    cell, r0, r1 = 1.05, 209.0, 272.0
    nt = int(2 * math.pi * 236 / cell)
    seg = 8
    nt -= nt % seg
    th = np.arange(-2, nt + 3, dtype=np.float32) * 2 * math.pi / nt       # closed: a little more than once round
    rr = np.arange(r0, r1, cell, dtype=np.float32)
    T, R = np.meshgrid(th, rr, indexing="ij")
    x, y = cx + R * np.cos(T), cy + R * np.sin(T)
    g = ground(x, y)
    ex = 2.5
    rx, ry = np.cos(T), np.sin(T)
    sl = (ground(x + rx * ex, y + ry * ex) - ground(x - rx * ex, y - ry * ex)) / (2 * ex)         # > 0 = the wall seen from the lake
    crest = np.max(g, 1, keepdims=True)
    steep = ss(0.45, 0.95, sl)
    kx, ky = cx + 236 * np.cos(T), cy + 236 * np.sin(T)                   # noise along the wall: the same from foot to rim
    gully = ss(0.30, 0.0, np.abs(n2(kx, ky, 27, 91))) * ss(0.2, 0.6, n2(kx, ky, 60, 92) + 0.45)
    # the crest: everything within 9 m below the highest point of the profile becomes crags of different height
    edge = ss(12.0, 3.0, crest - g) * ss(541, 548, g) * ss(268, 254, R)
    notch, _ = block_height(kx, ky, 17.0, 95, 0.2)
    top2, ct = block_height(x, y, 5.5, 97, 0.7)
    up = edge * (1.2 * notch + 0.4 * top2 + 1.2)                          # low and broad: single teeth against the sky look like debris
    bump = 6.0 * steep + up - 4.5 * gully * np.maximum(steep, edge) - 0.8 * ss(0.8, 0.0, ct) * edge
    # seen from afar the landscape has a coarser grid and its rim lies metres lower: there the rock needs a foot that goes deep
    foot = lambda h, rad: 9.0 * ss(536, 541, h) * ss(222, 230, rad)
    deep = foot(g, R)
    hide = (3.2 + deep) * (1 - np.maximum(steep, edge)) + 4 * ss(4, 0.5, R - r0) + 6 * ss(5, 0.5, r1 - cell - R)
    z0, z1 = 529.0, float(g.max()) + 9
    az = np.arange(z0, z1, cell, dtype=np.float32)
    shape = (*x.shape, len(az))
    X, Y = np.broadcast_to(x[..., None], shape), np.broadcast_to(y[..., None], shape)
    Z = np.broadcast_to(az, shape)
    q = (1 / np.sqrt(1 + np.minimum(sl, 3.0) ** 2))[..., None]
    d = (Z - (g + bump * 1.2)[..., None]) * q
    m = np.maximum(steep, 0.4 * edge)[..., None]
    # flows of 4 to 17 m that stand upright, split into columns; between them soft red ash lies back as a sloping band full of rubble
    bend = 11.0 * vnoise(X, Y, Z, (80, 80, 200), 101) + 4.0 * vnoise(X, Y, Z, (26, 26, 60), 108) + 0.11 * X - 0.05 * Y
    rg = np.random.default_rng(102)
    edges = np.cumsum(rg.choice([4.0, 6.0, 9.0, 13.0, 17.0], 60)) + 380.0
    k = np.clip(np.searchsorted(edges, Z + bend) - 1, 0, 58)
    fr = (Z + bend - edges[k]) / (edges[k + 1] - edges[k])
    share, step = 0.45 + 0.45 * rg.random(60).astype(np.float32), rg.random(60).astype(np.float32)
    soft = np.clip((1 - share[k] - fr) / np.maximum(1 - share[k], 0.05), 0, 1)
    band = np.where(soft > 0, 1.0 + 3.0 * soft, 0) - 2.4 * (step[k] - 0.4)
    w = 2.5 * vnoise(X, Y, Z, (14, 14, 22), 103)
    lx, ly, lz = X + w + 0.22 * Z, Y - w + 0.15 * Z, Z + 0.35 * X - 0.25 * Y     # tilted joints, otherwise it looks like masonry
    col, crack = blocks(lx, ly, Z + 40 * k, (4.2, 4.2, 70.0), 105)
    fall, _ = blocks(lx, ly, lz, (17.0, 17.0, 24.0), 125)                # whole corners have broken out
    small, _ = blocks(lx, ly, lz, (3.4, 3.4, 3.0), 115)
    ribs = 3.2 * vnoise(X, Y, Z, (24, 24, 160), 109)                     # buttresses
    d = d + m * (band + 1.0 * col + 3.2 * np.clip(fall, -0.3, 1) + 0.75 * small + ribs + 0.6 * np.clip(1 - crack / 0.7, 0, 1) + 0.35 * vnoise(X, Y, Z, 2.2, 107) - 1.0) + hide[..., None]
    d = np.maximum(d, Z - (crest + 2.4 + 1.3 * notch)[..., None])         # nothing stands more than about 3 m above the rim
    d = grounded(d, Z, g, 0.8 + deep)
    d = tidy(d)
    top = top_of(d, az)
    v, f = surface(d, (0, 0, 0), 1.0)
    tv, rv = (v[:, 0] - 2) * 2 * math.pi / nt, r0 + v[:, 1] * cell
    side = np.floor(v[f].mean(1)[:, 0] - 2).astype(int) * seg // nt        # which of the pieces a face belongs to
    v = np.stack([cx + rv * np.cos(tv), cy + rv * np.sin(tv), z0 + v[:, 2] * cell], 1)
    # heights on a square grid for the stones
    s = 2.0
    qx, qy = np.meshgrid(np.arange(cx - r1, cx + r1, s), np.arange(cy - r1, cy + r1, s), indexing="ij")
    ti = np.round((np.arctan2(qy - cy, qx - cx) % (2 * math.pi)) * nt / (2 * math.pi)).astype(int) + 2
    ri = np.round((np.hypot(qx - cx, qy - cy) - r0) / cell).astype(int)
    ok = (ri >= 0) & (ri < len(rr))
    z = np.where(ok, top[ti, np.clip(ri, 0, len(rr) - 1)], np.nan)
    save_heights("crater", cx - r1, cy - r1, s, np.where(z > 0, z, np.nan))
    f = f[:, ::-1]                                                        # (angle, radius, height) is a left-handed grid: turn the faces outwards
    c = v[f].mean(1)
    return pieces("crater", v, f, seg, 15000, side, 0.9 + foot(ground(c[:, 0], c[:, 1]), np.hypot(c[:, 0] - cx, c[:, 1] - cy)))


def one_piece(v, f):
    """which faces belong to a large connected surface: crumbs that hang in the air are left out"""
    lab = np.arange(len(v))
    for _ in range(4000):
        low = lab[f].min(1)
        new = lab.copy()
        for k in range(4):
            np.minimum.at(new, f[:, k], low)
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    of = lab[f[:, 0]]
    return np.bincount(of, minlength=len(v))[of] > 0.03 * len(f)


def pieces(name, v, f, count, tris, side, low=0.9):
    """drops the faces that lie well below the ground, writes `count` meshes with `tris` triangles each"""
    c = v[f].mean(1)
    whole = one_piece(v, f)
    nz = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])[:, 2]
    top = c[:, 2] > ground(c[:, 0], c[:, 1]) + 0.3
    print("ROCK faces up:", round(float((nz[top] > 0).mean()), 2))                 # well above 0.5, otherwise the mesh is inside out
    print("ROCK crumbs:", int((~whole).sum()), "of", len(f), "faces")
    vis = whole & (v[f][..., 2].max(1) > ground(c[:, 0], c[:, 1]) - low)
    obs = []
    for k in range(count):
        keep = f[vis & ((side == k) if count > 1 else True)]
        ids, inv = np.unique(keep, return_inverse=True)
        w = v[ids]
        o = np.round(w.mean(0), 1)
        nm = f"crag_{name}_{k}"
        ob = export(nm, OUT, (w - o) * (1, -1, 1), inv.reshape(-1, 4)[:, ::-1], tris, "M_Crag", 32)       # Blender's +Y is Unreal's -Y
        INFO.setdefault("pieces", {})[nm] = [float(i) for i in o]
        ob.location, ob.scale = o, (1, -1, 1)
        obs.append(ob)
    return obs


def land_patch(cx, cy, w):
    """the landscape in the preview"""
    i0, j0, k = int((cx - w + HALF) / SP), int((cy - w + HALF) / SP), int(2 * w / SP)
    vs = [((i0 + i) * SP - HALF, (j0 + j) * SP - HALF, float(LAND[j0 + j, i0 + i])) for i in range(k) for j in range(k)]
    fs = [(i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1) for i in range(k - 1) for j in range(k - 1)]
    me = bpy.data.meshes.new("land")
    me.from_pydata(vs, [], fs)
    me.materials.append(bpy.data.materials.new("land"))
    me.materials[0].diffuse_color = (0.25, 0.35, 0.15, 1)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("land", me))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = [a for a in args if a != "preview"] or ["basin", "crater", "lava"]
    os.makedirs(OUT, exist_ok=True)
    views = {"basin": [((-344, -327, 56), (-335, -298, 64.6), (-330, -300, 90)), ((-311, -313, 80), (-313, -270, 72), None)],
             "crater": [((480, 780, 560), (700, 1000, 530), (600, 900, 330)), ((380, 900, 640), (560, 965, 555), None)],
             "lava": [((940, 885, 513.9), (985, 915, 498), (975, 912, 90)), ((925, 850, 535), (985, 915, 485), None)]}
    for nm in names:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        globals()[nm]()
        json.dump(INFO, open(os.path.join(OUT, nm + ".json"), "w"))
        INFO.clear()
        if "preview" in args:
            land_patch(*views[nm][0][2])
            for k, (cam, look, _) in enumerate(views[nm]):
                preview(f"crag_{nm}{k}.png", cam, look)
