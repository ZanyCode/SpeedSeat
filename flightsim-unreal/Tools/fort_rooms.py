"""What must stay free of rocks and plants on the military island, in three dimensions: rooms, tunnel, silo and pen with their real shapes, the openings in
front of them, houses, walking routes, roads.

    python Tools/fort_rooms.py            lists everything in Tools/out/fort_nature.json that reaches into it
    python Tools/fort_rooms.py map        the same for what stands in the saved map (first: python Tools/dev/ssf.py py Content/Python/dump_fort_shapes.py)
Tools/make_fort_nature.py leaves out what is listed here. A new mesh has to go through dump_fort_shapes.py first.
"""
import ast
import json
import math
import os
import sys

import numpy as np
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
C = .25          # m, columns
CX, CY = 1500.0, 11000.0
X0, Y0, NX, NY = -1000.0, -700.0, 9200, 6400          # local corner and size of the picture of columns
_shapes = {}


def shape(name):
    if name not in _shapes:
        _shapes[name] = np.fromfile(os.path.join(OUT, "fort_shapes", name + ".f32"), "<f4").reshape(-1, 3, 3).astype(float)
    return _shapes[name]


def dots(t, step):
    """points on the triangles t (n, 3, 3), not farther apart than about `step`"""
    e = np.max([np.linalg.norm(t[:, i] - t[:, (i + 1) % 3], axis=1) for i in range(3)], axis=0)
    out = [t.reshape(-1, 3)]
    k = np.ceil(e / step).astype(int)
    for n in np.unique(k[k > 1]):
        n2 = min(int(n), 400)
        w = np.array([(i, j, n2 - i - j) for i in range(n2 + 1) for j in range(n2 + 1 - i)]) / n2
        q = t[k == n]
        for s in range(0, len(q), 2000):
            out.append(np.einsum("wk,tkc->twc", w, q[s:s + 2000]).reshape(-1, 3))
    return np.concatenate(out)


def spaces():
    """[(name, i0, j0, low, high)]: per column of ground the heights that must stay free (low > high: nothing)"""
    sys.path.insert(0, HERE)
    import fort_buildings_places as P
    M = json.load(open(os.path.join(OUT, "fort_meta.json"), encoding="utf-8"))
    n = M["size"]
    H = (np.fromfile(os.path.join(OUT, "fort_height.r16"), "<u2").reshape(n, n).astype(float) - 32768) * M["z_scale"] / 12800
    ground = lambda x, y: nd.map_coordinates(H, [(np.asarray(y) + CY - M["landscape_location_cm"][1] / 100) / M["spacing_m"], (np.asarray(x) + CX - M["landscape_location_cm"][0] / 100) / M["spacing_m"]], order=1, mode="nearest")      # noqa: E731
    out = []

    def add(name, i, j, a, b):
        i0, j0 = i.min(), j.min()
        lo, hi = np.full((i.max() - i0 + 1, j.max() - j0 + 1), 1e9), np.full((i.max() - i0 + 1, j.max() - j0 + 1), -1e9)
        np.minimum.at(lo, (i - i0, j - j0), a)
        np.maximum.at(hi, (i - i0, j - j0), b)
        out.append((name, i0, j0, lo, hi))

    col = lambda x, y: (np.floor((x - X0) / C).astype(int), np.floor((y - Y0) / C).astype(int))      # noqa: E731
    for name, at in (("bunker", P.BUNKER), ("crewrooms", P.BUNKER), ("secret", P.BUNKER), ("tunnel", P.BUNKER), ("silo", P.SILO), ("pen", P.PEN), ("pen_stairs", P.PEN_STAIRS), ("pen_house", P.PEN_STAIRS)):
        p = dots(shape("room_" + name), C * .7) + at
        i, j = col(p[:, 0], p[:, 1])
        add(name, i, j, p[:, 2], p[:, 2])
        nm, i0, j0, lo, hi = out[-1]          # between walls that are drawn only where they have a face
        lo, hi = nd.grey_closing(np.where(lo > 1e8, 1e4, lo), 3), hi
        lo = np.where(hi < -1e8, 1e9, out[-1][3])
        out[-1] = (nm, i0, j0, lo, np.where(hi > -1e8, hi + (4 if name == "silo" else 0), hi))

    def box(name, x0, x1, y0, y1, z0, z1):
        x, y = np.meshgrid(np.arange(x0 + C / 2, x1, C), np.arange(y0 + C / 2, y1, C))
        i, j = col(x.ravel(), y.ravel())
        z = ground(x.ravel(), y.ravel()) if z0 is None else None
        add(name, i, j, z + .4 if z0 is None else np.full(i.shape, z0), z + z1 if z0 is None else np.full(i.shape, z1))

    B, S, E = P.BUNKER, P.SILO, P.PEN
    box("opening of the bunker", B[0] - 38, B[0] + 6, B[1] - 7.6, B[1] + 7.6, B[2] + .3, B[2] + 11)
    box("mouth of the pen", E[0] - 90, E[0] + 6, E[1] - 25, E[1] + 25, -4, 19)
    box("top of the silo", S[0] - 14, S[0] + 14, S[1] - 14, S[1] + 14, S[2] + .1, S[2] + 6)
    names, mark = [], np.zeros((NX, NY), np.int32)          # houses and ways: one picture each, the number says whose column it is
    for h in P.HOUSES:
        _, x, y, yaw, a, b = h[:6]
        a, b = (b, a) if yaw % 180 == 90 else (a, b)
        names.append(f"house {h[0]} {x:.0f},{y:.0f}")
        (i, i1), (j, j1) = col(np.array([x - a, x + a]), np.array([y - b, y + b]))
        mark[max(i, 0):max(i1, 0), max(j, 0):max(j1, 0)] = len(names)

    def whole(name, mark, z0, z1):
        i, j = np.nonzero(mark)
        z = ground(X0 + (i + .5) * C, Y0 + (j + .5) * C)
        lo, hi = np.full(mark.shape, 1e9, "f4"), np.full(mark.shape, -1e9, "f4")
        lo[i, j], hi[i, j] = z + z0, z + z1
        out.append((name, 0, 0, lo, hi, names, mark))

    whole("houses", mark, .4, 5.0)

    def ways(name, L, half, z0, z1):
        m = np.zeros((NX, NY), np.int32)
        for n, p in L:
            p = np.asarray(p, float)[:, :2]
            q = np.concatenate([a + (b - a) * np.linspace(0, 1, int(math.hypot(*(b - a)) / .2) + 2)[:, None] for a, b in zip(p[:-1], p[1:])])
            i, j = col(q[:, 0], q[:, 1])
            g = (i >= 0) & (j >= 0) & (i < NX) & (j < NY)
            names.append(n)
            m[i[g], j[g]] = len(names)
        d, (u, v) = nd.distance_transform_edt(m == 0, return_indices=True)
        whole(name, np.where(d * C <= half, m[u, v], 0), z0, z1)

    src = open(os.path.join(HERE, "..", "Content", "Python", "check_fort_walk.py"), encoding="utf-8").read()          # the routes of the walking check that run outside
    env = {"math": math}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and any(isinstance(k, ast.Name) and k.id in ("ROUTES", "spiral", "END", "TURN2") or isinstance(k, ast.Tuple) and k.elts[0].id == "A0" for k in node.targets):
            exec(compile(ast.Module([node], []), "routes", "exec"), env)
    walk = [("route " + k, p) for k, (z, p) in env["ROUTES"].items() if all(abs(ground([v[0]], [v[1]])[0] - z) < 6 for v in p)] + [("route to the bunker", [(440, 330), (474, 330)])]
    f = os.path.join(OUT, "fort_life.json")
    if os.path.exists(f):
        walk += [(f"line {k}", v) for k, v in json.load(open(f, encoding="utf-8"))["lines"].items() if len(v) > 1]
    ways("walks", walk, .8, .5, 2.3)
    ways("roads", [("road " + k, np.asarray(r, float)[:, :2] - (CX, CY)) for k, r in M["roads"].items()], 2.4, .5, 3.5)
    return out


def violations(layers, log=print):
    """[(layer, row, name of the space, depth points)] of all pieces that reach into a space"""
    S = spaces()
    low, high = {v[0]: v[3].min() for v in S}, {v[0]: v[4].max() for v in S}
    any_ = np.zeros((NX, NY), bool)
    for _, i0, j0, lo, hi, *_ in S:
        a, b, c, d = max(i0, 0), max(j0, 0), min(i0 + lo.shape[0], NX), min(j0 + lo.shape[1], NY)
        if c > a and d > b:
            any_[a:c, b:d] |= (hi > lo)[a - i0:c - i0, b - j0:d - j0]
    far = nd.distance_transform_edt(~any_) * C
    bad = []
    for k, L in enumerate(layers):
        name = L["mesh"].split(":")[0]
        t = shape(name)
        r0 = np.linalg.norm(t.reshape(-1, 3), axis=1).max()
        A = np.asarray(L["at"], float)
        i, j = np.floor((A[:, 0] - CX - X0) / C).astype(int), np.floor((A[:, 1] - CY - Y0) / C).astype(int)
        out = np.maximum(np.maximum(-i, i - NX + 1), np.maximum(-j, j - NY + 1)).clip(0) * C
        near = far[i.clip(0, NX - 1), j.clip(0, NY - 1)] + out < r0 * A[:, 9:].max(1)
        for q in np.nonzero(near)[0]:
            p, y, z, s = A[q, :3], A[q, 3:6], A[q, 6:9], A[q, 9:]
            x = np.cross(y, z)
            w = (t * s) @ np.array([x, y, z]) + p - (CX, CY, 0)
            lo, hi = w.reshape(-1, 3).min(0), w.reshape(-1, 3).max(0)
            hits = []
            pts = None
            for nm, i0, j0, a, b, *who in S:
                if hi[0] < X0 + i0 * C or lo[0] > X0 + (i0 + a.shape[0]) * C or hi[1] < Y0 + j0 * C or lo[1] > Y0 + (j0 + a.shape[1]) * C or hi[2] < low[nm] or lo[2] > high[nm]:
                    continue
                if pts is None:
                    m = w.mean(1)          # only the triangles that can touch a column with something in it
                    r = np.linalg.norm(w - m[:, None], axis=2).max(1)
                    mi, mj = np.floor((m[:, 0] - X0) / C).astype(int), np.floor((m[:, 1] - Y0) / C).astype(int)
                    keep = far[mi.clip(0, NX - 1), mj.clip(0, NY - 1)] < r + 2 * C
                    pts = dots(w[keep], C)
                u, v = np.floor((pts[:, 0] - X0) / C).astype(int) - i0, np.floor((pts[:, 1] - Y0) / C).astype(int) - j0
                if not len(pts):
                    break
                g = (u >= 0) & (v >= 0) & (u < a.shape[0]) & (v < a.shape[1])
                g[g] = (pts[g, 2] > a[u[g], v[g]]) & (pts[g, 2] < b[u[g], v[g]])
                n = g.sum()
                if n:
                    nm = who[0][who[1][u[g], v[g]].max() - 1] if who else nm
                    hits.append((nm, int(n)))
            if L["group"].startswith("track grass"):          # the blades between and beside the ruts belong there, on the paths of the walks they do not
                hits = [v for v in hits if not v[0].startswith("road")]
            if hits:
                bad.append((k, int(q), hits))
    return bad


def clean(layers, log=print):
    """takes out every piece that reaches into a space"""
    bad = violations(layers)
    report(layers, bad, log)
    for k in {b[0] for b in bad}:
        out = {q for b, q, _ in bad if b == k}
        layers[k]["at"] = [v for q, v in enumerate(layers[k]["at"]) if q not in out]
    log(f"rooms, openings, houses and ways: {len(bad)} pieces taken out")


def report(layers, bad, log=print):
    for k, q, hits in bad:
        p = layers[k]["at"][q]
        log(f"  {layers[k]['group']} {layers[k]['mesh']} at local {p[0] - CX:.1f},{p[1] - CY:.1f},{p[2]:.1f} size {max(p[9:]):.2f}: " + ", ".join(f"{a} ({n})" for a, n in hits))


if __name__ == "__main__":
    f = os.path.join(OUT, "fort_shapes", "map.json") if "map" in sys.argv[1:] else os.path.join(OUT, "fort_nature.json")
    D = json.load(open(f))["layers"]
    B_ = violations(D)
    report(D, B_)
    print(f"{os.path.basename(f)}: {sum(len(v['at']) for v in D)} pieces, {len(B_)} reach into a room, an opening, a house or a way")
    sys.exit(1 if B_ else 0)
