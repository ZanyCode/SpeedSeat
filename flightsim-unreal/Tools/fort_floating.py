"""Does everything on Isla Tormenta stand on something? Whoever placed it, every mesh and every instance of the saved map, and the grass of the landscape.

    python Tools/dev/ssf.py py Content/Python/dump_fort_pieces.py        first: what really stands in the map
    python Tools/fort_floating.py                                        exit code 1 and a list if something hangs in the air

A piece is fine if its foot is at most GAP above the ground, if it touches another piece that is fine (floor, table, wall, stack, hook; plants carry nothing),
or if it swims (SWIMS, FLOATS) or stands in deep water as a rock of the coast, at least 0.5 m below the surface. The parts inside one mesh are not looked at.
The landscape's grass must not grow in rooms and through floors either (Tools/fort_grass.py).
"""
import hashlib
import json
import os
import sys

import numpy as np
from scipy import ndimage as nd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from fort_rooms import dots

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
SHAPES = os.path.join(OUT, "fort_shapes")
GAP, STEP = .5, .35          # m; points on the surfaces are STEP apart
PLANT = ("SM_GC_", "SM_Bush", "SM_Palm", "SM_Scrub", "SM_Agave", "SM_Thicket", "Tree", "SM_Fern", "SM_Vine", "Tuft")
SWIMS = ("Fort/sea",)          # folders
FLOATS = ("boat", "ship", "submarine", "buoy", "dinghy", "raft", "swim", "ball")          # words in the name of the mesh or the actor


def turn(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def grass(M, H):
    """[(corner, highest above, deepest below, samples)] of the components whose own grass does not stand on the ground"""
    b, p, bad, n = open(os.path.join(SHAPES, "grass.bin"), "rb").read(), 0, [], 0
    while p < len(b):
        x, y, c = np.frombuffer(b, "<i4", 3, p)
        p += 12
        n += 1
        if c:
            s = int(round(c ** .5))
            d = (np.frombuffer(b, "<u2", c, p).reshape(s, s).astype(float) - 32768) * M["z_scale"] / 12800 - H[y:y + s, x:x + s]
            p += 2 * c
            if abs(d).max() > GAP / 2:
                bad.append(((int(x), int(y)), d.max(), d.min(), int((abs(d) > GAP / 2).sum())))
    return bad, n


def main():
    M = json.load(open(os.path.join(OUT, "fort_meta.json"), encoding="utf-8"))
    n = M["size"]
    H = (np.fromfile(os.path.join(OUT, "fort_height.r16"), "<u2").reshape(n, n).astype(float) - 32768) * M["z_scale"] / 12800
    lx, ly, sp = M["landscape_location_cm"][0] / 100, M["landscape_location_cm"][1] / 100, M["spacing_m"]
    ground = lambda x, y: nd.map_coordinates(H, [(y - ly) / sp, (x - lx) / sp], order=1, mode="nearest")          # noqa: E731
    bad, total = grass(M, H)
    print(f"grass of the landscape: {len(bad)} of {total} components do not stand on the ground")
    for at, up, down, k in bad[:8]:
        print(f"   component {at}: {up:+.1f} / {down:+.1f} m, {k} samples")

    name, mesh, plant, ok, pts = [], [], [], [], []
    shape = {}
    for label, folder, path, at in json.load(open(os.path.join(SHAPES, "pieces.json"))):
        if folder.startswith(SWIMS):
            continue
        if path not in shape:
            t = np.fromfile(os.path.join(SHAPES, "all", hashlib.md5(path.encode()).hexdigest()[:12] + ".f32"), "<f4").reshape(-1, 3, 3).astype(float)
            v = np.unique(np.round(t.reshape(-1, 3), 2 if len(at) > 50 else 3), axis=0)
            if len(at) > 50 and len(v) > 500:          # many of a kind: the lowest and every few of the others
                v = v[np.argsort(v[:, 2])]
                v = np.concatenate([v[:250], v[250::max(1, len(v) // 250)]])
            shape[path] = (t, v)
        t, v = shape[path]
        short = path.rsplit("/", 1)[-1]
        for a in at:
            R, p, s = turn(a[3:7]), np.array(a[:3]) / 100, np.array(a[7:])
            w = (v * s) @ R.T + p
            low = w[w[:, 2] < w[:, 2].min() + .1]          # it stands if one of its lowest points does
            swim = any(k in (label + short).lower() for k in FLOATS) and low[:, 2].min() < .5
            swim = swim or folder == "Fort/nature" and "foot_" in label and low[:, 2].min() < -.5          # rock at the foot of a cliff, in deep water: its underside is never seen
            name.append((label, folder, short, p))
            plant.append(any(k in short for k in PLANT))
            g = ground(w[:, 0], w[:, 1])
            at_pivot = w[:, 2].min() - ground(p[:1], p[1:2])[0]          # on a steep slope the lowest point can stick out while the middle is in the ground
            stands = min((low[:, 2] - ground(low[:, 0], low[:, 1])).min(), at_pivot) <= GAP or not plant[-1] and (w[:, 2] - g).min() <= .1
            ok.append(bool(stands or swim))
            pts.append((path, R, p, s, w.min(0), w.max(0)))
    ok, plant = np.array(ok), np.array(plant)
    lo, hi = np.array([q[4] for q in pts]), np.array([q[5] for q in pts])
    print(f"{len(ok)} pieces, {int((~ok).sum())} do not reach the ground themselves", flush=True)

    # only what lies within reach of a piece above the ground is needed; its own points are STEP apart, those of the others too
    need = ~ok
    mark = np.zeros((1400, 1400), bool)          # squares of 4 m
    cell = lambda v, o: ((v - o) / 4).astype(int).clip(0, 1399)          # noqa: E731
    ox, oy = lx, ly
    for i in np.nonzero(need)[0]:
        mark[cell(lo[i, 0] - GAP, ox):cell(hi[i, 0] + GAP, ox) + 1, cell(lo[i, 1] - GAP, oy):cell(hi[i, 1] + GAP, oy) + 1] = True
    area = np.pad(mark.astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    P, I = [], []
    for i, (path, R, p, s, *_) in enumerate(pts):
        if not need[i] and (plant[i] or not mark[cell(lo[i, 0], ox):cell(hi[i, 0], ox) + 1, cell(lo[i, 1], oy):cell(hi[i, 1], oy) + 1].any()):
            continue
        t = (shape[path][0] * s) @ R.T + p
        if np.prod((hi[i] - lo[i])[:2]) > 100:          # of the big ones only the triangles near something above the ground
            a, b = t.min(1), t.max(1)
            x0, x1, y0, y1 = cell(a[:, 0], ox), cell(b[:, 0], ox) + 1, cell(a[:, 1], oy), cell(b[:, 1], oy) + 1
            t = t[area[x1, y1] - area[x0, y1] - area[x1, y0] + area[x0, y0] > 0]
        if not len(t):
            continue
        d = dots(t, STEP)
        d = d[np.unique(np.round(d / .12).astype(np.int32), axis=0, return_index=True)[1]]
        P.append(d)
        I.append(np.full(len(d), i))
    P, I = np.concatenate(P), np.concatenate(I)
    solid = ~plant[I]
    print(f"{len(P)} points on what is near them", flush=True)
    tree = cKDTree(P[solid])
    J = I[solid]
    edges = []
    own = np.nonzero(need[I])[0]
    for s in range(0, len(own), 20000):
        o = own[s:s + 20000]
        near = tree.query_ball_point(P[o], GAP * .8, workers=4)
        k = np.array([len(q) for q in near])
        a, b = np.repeat(I[o], k), J[np.concatenate([np.asarray(q, int) for q in near])] if k.sum() else np.zeros(0, int)
        e = np.unique(np.stack([a, b], 1)[a != b], axis=0) if len(b) else np.zeros((0, 2), int)
        edges.append(e)
    e = np.unique(np.concatenate(edges), axis=0)
    carried = e[~plant[e[:, 0]]]          # solid pieces hold each other up in groups
    _, group = connected_components(coo_matrix((np.ones(len(carried)), (carried[:, 0], carried[:, 1])), (len(ok), len(ok))), directed=False)
    fine = np.zeros(group.max() + 1, bool)
    fine[group[ok & ~plant]] = True
    good = ok | ~plant & fine[group]
    q = e[plant[e[:, 0]]]
    good[q[good[q[:, 1]] & ~plant[q[:, 1]], 0]] = True
    out = {}
    for i in np.nonzero(~good)[0]:
        label, folder, short, p = name[i]
        out.setdefault((folder, label, short), []).append((float(lo[i, 2] - max(0, ground(np.array([p[0]]), np.array([p[1]]))[0])), p))
    print(f"{int((~good).sum())} pieces hang in the air")
    for (folder, label, short), L in sorted(out.items(), key=lambda v: -len(v[1])):
        L.sort(key=lambda v: -v[0])
        print(f"   {len(L):5} {folder} {label} [{short}]: " + ", ".join(f"({p[0]:.0f}, {p[1]:.0f}, {p[2]:.1f}) {h:+.1f} m" for h, p in L[:4]))
    import fort_grass          # the landscape's grass in rooms and through floors
    inside = fort_grass.check(*fort_grass.places())
    return 1 if bad or inside or (~good).any() else 0


if __name__ == "__main__":
    sys.exit(main())
