"""Rock meshes that lie over the landscape where its 2.5 m grid is too smooth for rock (Blender, numpy): the wall and rim of the
crater. (The basin of the waterfall and the lava at the look-out consist of scanned blocks: Content/Python/rocks.py.) They get the landscape's own material
(Content/Python/rocks.py), so colour and transitions fit; where the rock ends the mesh dives below the ground.

Run:  blender.exe -b -P Tools/build_crags.py [-- crater preview]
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
from build_rocks import blocks, export, preview, surface, vnoise  # noqa: E402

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
    names = [a for a in args if a != "preview"] or ["crater"]
    os.makedirs(OUT, exist_ok=True)
    views = {"crater": [((480, 780, 560), (700, 1000, 530), (600, 900, 330)), ((380, 900, 640), (560, 965, 555), None)]}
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
