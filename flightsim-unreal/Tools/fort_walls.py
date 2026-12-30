"""Cliffs of the military island: scanned walls laid over the steep faces like scales until no smooth ground is left between them.

shapes()  relief of each scan (Tools/out/fort_walls/<scan>.npz: vertices in m and triangles, made by Content/Python/export_fort_walls.py and Tools/fort_walls_convert.py; y is mirrored back here)
cover()   puts the wall that hides most of the still bare face there, sunk so far that its rim lies in the ground or behind its neighbours
"""
import os

import numba
import numpy as np
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
CELL = .25          # m of the relief at scale 1


def relief(v, t, pitch):
    """depth along axis Y of the scan turned back by `pitch` degrees: (picture [z, x], x0, z0), nan where there is nothing"""
    a = np.radians(pitch)
    y, z = v[:, 1] * np.cos(a) - v[:, 2] * np.sin(a), v[:, 1] * np.sin(a) + v[:, 2] * np.cos(a)
    q = np.c_[v[:, 0], y, z]
    x0, z0 = q[:, 0].min(), q[:, 2].min()
    nx, nz = int((q[:, 0].max() - x0) / CELL) + 1, int((q[:, 2].max() - z0) / CELL) + 1
    d = np.full((nz, nx), -1e9)
    k = 10
    for i in range(k + 1):
        for j in range(k + 1 - i):
            w = np.array([i, j, k - i - j]) / k
            p = np.tensordot(w, q[t], ((0,), (1,)))
            np.maximum.at(d, (((p[:, 2] - z0) / CELL).astype(int), ((p[:, 0] - x0) / CELL).astype(int)), p[:, 1])
    d[d < -1e8] = np.nan
    return d, x0, z0


def shapes(names):
    out = {}
    for n, pitches in names.items():
        f = np.load(os.path.join(HERE, "out", "fort_walls", n + ".npz"))
        v = f["v"] * (1, -1, 1)
        for pitch in pitches:
            d, x0, z0 = relief(v, f["t"], pitch)
            ok = np.isfinite(d)
            rim = ok & ~nd.binary_erosion(ok, iterations=2)
            j, i = np.nonzero(rim)
            pick = np.linspace(0, len(i) - 1, 90).astype(int)
            order = np.argsort(np.arctan2(j - d.shape[0] / 2, i - d.shape[1] / 2))[pick]
            j, i = j[order], i[order]
            out.setdefault(n, []).append({"pitch": pitch, "d": np.where(ok, d, -99.0), "x0": x0, "z0": z0, "w": d.shape[1] * CELL, "h": d.shape[0] * CELL,
                                          "rim": np.c_[x0 + (i + .5) * CELL, d[j, i], z0 + (j + .5) * CELL], "front": float(np.nanpercentile(d, 97))})
    return out


@numba.njit(cache=True)
def _try(h, nz, flat, top, hid, want, clear, area, x0, y0, sp, d, mx, mz, rim, ox, oy, oz, X, F, U, sx, s, tight, up, D):
    """lays one wall: (gain, rim in the air, stands too far out, moved in by); fills up and D (cells of the box a0.. b0..)"""
    H, W = h.shape
    n = rim.shape[0]
    gap, edge, over = np.empty(n), np.zeros(n, np.bool_), np.empty(n)
    for k in range(n):
        a, b, c = rim[k, 0] * sx, rim[k, 1] * s, rim[k, 2] * s
        x, y, z = ox + X[0] * a + F[0] * b + U[0] * c, oy + X[1] * a + F[1] * b + U[1] * c, oz + X[2] * a + F[2] * b + U[2] * c
        i, j = min(max(int(round((x - x0) / sp)), 0), W - 1), min(max(int(round((y - y0) / sp)), 0), H - 1)
        edge[k] = nz[j, i] > .78          # up there the ground is flat: seen against the sky
        over[k] = z - h[j, i] - .5 * min(top[j, i], 1.5) if flat[j, i] and z > -1.5 else -9          # height of a free edge over a yard, a road or a terrace
        gap[k] = -9 if z < -1.5 else (z - h[j, i]) * nz[j, i] - (0 if tight else .8) * min(top[j, i], 3.5)
    sink = np.sort(gap)[int(n * (.93 if tight else .78))] + .2
    ox, oy, oz = ox - F[0] * sink, oy - F[1] * sink, oz - F[2] * sink
    gh, gw = d.shape
    c0, c1 = x0, y0
    ci, cj = int((ox + U[0] * mz_mid(mz, gh) * s - c0) / sp), int((oy + U[1] * mz_mid(mz, gh) * s - c1) / sp)
    R = up.shape[0] // 2
    up[:] = False
    gain = proud = 0.0
    for a in range(up.shape[0]):
        j = cj - R + a
        if j < 0 or j >= H:
            continue
        for b in range(up.shape[1]):
            i = ci - R + b
            if i < 0 or i >= W:
                continue
            px, py, pz = x0 + i * sp - ox, y0 + j * sp - oy, h[j, i] - oz
            dd = px * F[0] + py * F[1] + pz * F[2]
            if abs(dd) > 14 * s:
                continue
            iu = int(np.floor(((px * X[0] + py * X[1] + pz * X[2]) / sx - mx) / CELL))
            iv = int(np.floor(((px * U[0] + py * U[1] + pz * U[2]) / s - mz) / CELL))
            if iu < 0 or iv < 0 or iu >= gw or iv >= gh:
                continue
            t = d[iv, iu] * s - dd
            if t > .1:
                if clear[j, i]:
                    return -1.0, 0.0, 0.0, sink, ci, cj
                up[a, b], D[a, b] = True, t
                if want[j, i] and not hid[j, i]:
                    gain += area[j, i]
                if t > 9:
                    proud += (t - 9) * 4
    bad, foot = 0.0, 0
    for k in range(n):
        g = gap[k] - sink
        if g > 1.3 and edge[k] and rim[k, 2] > mz + gh * CELL * .55:          # the upper edge of an open scan: a folded sheet against the sky
            return -1.0, 0.0, 0.0, sink, ci, cj
        if tight and g > 1.3:          # seen from the yard below: no sheet may hang in the air
            return -1.0, 0.0, 0.0, sink, ci, cj
        if g > 1.4 and rim[k, 2] < mz + gh * CELL * .35:          # the foot of a scan ends in a thin sheet: hanging free it is a shelf with a hole below
            foot += 1
            if g > 2.6:
                return -1.0, 0.0, 0.0, sink, ci, cj
        if over[k] - F[2] * sink > 1.0 and rim[k, 2] < mz + gh * CELL * .5:
            return -1.0, 0.0, 0.0, sink, ci, cj
        bad += min(max(g, 0), 6)
    if foot > .035 * n:
        return -1.0, 0.0, 0.0, sink, ci, cj
    return gain, bad / n, proud, sink, ci, cj


@numba.njit(cache=True)
def mz_mid(mz, gh):
    return mz + gh * CELL / 2


def cover(g, want, clear, names, weights, size, seed, tries=30, rounds=2, least=.16, big=None, zone=None, tight=None, log=print):
    """g: {h, sp, x0, y0}; want: cells to hide (bool); clear: cells no rock may reach. -> [(name, position, axis Y, axis Z, scale)], hidden cells, how far rock stands out
    zone: picture of numbers; inside one zone the same scan leans the same way, so that its walls grow together to one form; tight: cells where every edge has to lie on the ground"""
    h, sp = g["h"], g["sp"]
    gy, gx = np.gradient(nd.gaussian_filter(h, 2.4), sp)
    nz = 1 / np.sqrt(1 + gx * gx + gy * gy)
    area = sp * sp / nz
    a, b = np.gradient(h, sp)
    flat = np.hypot(a, b) < .6
    top = np.zeros_like(h)          # how far rock stands out of the ground here, along its normal
    hid = np.zeros(h.shape, bool)
    r = np.random.default_rng(seed)
    S = shapes(names)
    key = list(names)
    p = np.array([weights[k] for k in key], float)
    p = np.cumsum(p / p.sum())
    J, I = np.nonzero(want)
    out, cells = [], []
    R = int(size[1] * .8 * (1 if big is None else big.max()) / sp) + 2
    up, D = np.zeros((2 * R + 1, 2 * R + 1), bool), np.zeros((2 * R + 1, 2 * R + 1))
    for rnd in range(rounds):
        for q in r.permutation(len(I)):
            j, i = J[q], I[q]
            if hid[j, i]:
                continue
            c = (g["x0"] + i * sp, g["y0"] + j * sp, h[j, i])
            n = np.array([-gx[j, i], -gy[j, i], 1]) * nz[j, i]
            best, bs, near = None, 0, tight is not None and bool(tight[j, i])
            Q = r.random((tries, 9))
            if zone is not None:
                own = np.random.default_rng(int(zone[j, i])).random(9)
                Q[:int(tries * .8), :2] = own[:2]
                Q[:, 4], Q[:, 6] = own[4] + (Q[:, 4] - .5) * .25, own[6] + (Q[:, 6] - .5) * .25
            for f in Q:
                nm = key[min(int(np.searchsorted(p, f[0])), len(key) - 1)]
                m = S[nm][int(f[1] * len(S[nm]))]
                w = (size[0] + (size[1] - size[0]) * f[2]) * (.75 ** rnd) * (1 if big is None else big[j, i])
                s = w / max(m["w"], m["h"] * 1.25)
                sx = s * (.85 + .35 * f[3])          # only the width: the other two turn with the lean of the scan
                b, e = np.arctan2(n[1], n[0]) + (f[4] - .5) * .5, np.arcsin(min(max(n[2] - (.05 if near else .16) * (1 - f[5]), 0), .93))
                F = np.array([np.cos(b) * np.cos(e), np.sin(b) * np.cos(e), np.sin(e)])
                U = np.array([-np.cos(b) * np.sin(e), -np.sin(b) * np.sin(e), np.cos(e)])
                X = np.cross(F, U)
                a = (f[6] - .5) * .42
                U, X = U * np.cos(a) + X * np.sin(a), X * np.cos(a) - U * np.sin(a)
                u0, v0 = (m["x0"] + m["w"] * (.25 + .5 * f[7])) * sx, (m["z0"] + m["h"] * (.25 + .5 * f[8])) * s          # the bare point somewhere in the middle of the wall
                o = np.array(c) - X * u0 - U * v0
                gain, bad, proud, sink, ci, cj = _try(h, nz, flat, top, hid, want, clear, area, g["x0"], g["y0"], sp, m["d"], m["x0"], m["z0"], m["rim"], o[0], o[1], o[2], X, F, U, sx, s, near, up, D)
                full = m["w"] * m["h"] * sx * s
                score = gain - bad * full * .25 - proud
                if gain > least * full * (.55 if rnd else 1) and score > bs:
                    best, bs = (nm, m, o - F * sink, F, U, (sx, s, s), ci, cj, up.copy(), D.copy()), score
            if best is None:
                continue
            nm, m, o, F, U, sc, ci, cj, u, d = best
            if near:          # measured again where it really lies now: sunk until no edge stands off the ground, or left out
                X = np.cross(F, U)
                for deeper in range(12):
                    e = o - F * deeper * .6 + (m["rim"][:, [0]] * sc[0]) * X + (m["rim"][:, [1]] * sc[1]) * F + (m["rim"][:, [2]] * sc[2]) * U
                    x, y = (e[:, 0] - g["x0"]) / sp, (e[:, 1] - g["y0"]) / sp
                    off = (e[:, 2] - nd.map_coordinates(h, [y, x], order=1, mode="nearest")) * nd.map_coordinates(nz, [y, x], order=1, mode="nearest")
                    if off.max() < .5:
                        break
                else:
                    continue
                o = o - F * deeper * .6
            a, b = np.nonzero(u)
            y, x = cj - R + a, ci - R + b
            hid[y, x] = True
            top[y, x] = np.maximum(top[y, x], d[a, b])
            cells.append((y, x, d[a, b], m["w"] * m["h"] * sc[0] * sc[1]))
            a = np.radians(m["pitch"])          # back to the axes of the scan
            out.append((nm, o, F * np.cos(a) + U * np.sin(a), U * np.cos(a) - F * np.sin(a), sc))
        log(f"walls round {rnd}: {len(out)} pieces, {(area * (hid & want)).sum() / (area * want).sum():.0%} of {(area * want).sum() / 1e4:.1f} ha hidden", flush=True)
    # what shows hardly anything of itself and hides nothing alone costs triangles and shadow for nothing
    count = np.zeros(h.shape, np.int32)
    for y, x, _, _ in cells:
        count[y, x] += 1
    keep = []
    for k in np.argsort([c[3] for c in cells]):
        y, x, d, full = cells[k]
        seen, alone = (area[y, x] * (d > top[y, x] - .15)).sum(), (area[y, x] * (count[y, x] < 2) * want[y, x]).sum()
        if seen < .20 * full and alone < .05 * full:
            count[y, x] -= 1
        else:
            keep.append(k)
    log(f"walls: {len(out) - len(keep)} hidden ones left out", flush=True)
    return [out[k] for k in sorted(keep)], hid, top
