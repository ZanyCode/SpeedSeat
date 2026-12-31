"""Where the landscape's own grass must not grow on Isla Tormenta: in rooms, tunnel, pen and silo, over holes of the ground, and through floors, slabs, stairs and
gangways that lie on the ground.

    python Tools/dev/ssf.py py Content/Python/dump_fort_pieces.py        first: what is stored in the map
    python Tools/fort_grass.py                                           checks the stored grass, exit code 1 and a list if some of it grows there
    python Tools/fort_grass.py mask                                      writes the places into the alpha of T_FortCover.png (0 = no grass); then: ssf.py fort landmaterial

The grass is thrown between the samples of the landscape (2.5 m apart), so all four samples around such a place have to be empty. The ground material multiplies
every kind of grass with this alpha: whoever saves the map gets the same.
"""
import hashlib
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from fort_rooms import C, CX, CY, X0, Y0, dots, spaces
from fort_floating import PLANT, SHAPES, SWIMS, turn

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
F = .5          # m, columns
EARTH = ("camp_ground",)          # bare earth drawn 2 cm above the ground: weeds belong there
HIGH = .6          # m, a tuft reaches through a floor this far above the ground
COVER = os.path.join(OUT, "textures", "T_FortCover.png")

M = json.load(open(os.path.join(OUT, "fort_meta.json"), encoding="utf-8"))
N, SP = M["size"], M["spacing_m"]
LX, LY = M["landscape_location_cm"][0] / 100, M["landscape_location_cm"][1] / 100
H = (np.fromfile(os.path.join(OUT, "fort_height.r16"), "<u2").reshape(N, N).astype(float) - 32768) * M["z_scale"] / 12800


def ground(x, y):
    return nd.map_coordinates(H, [(np.asarray(y) - LY) / SP, (np.asarray(x) - LX) / SP], order=1, mode="nearest")


def places():
    """(picture of columns of F metres [y, x]: 0 or number of the name, names)"""
    k = int(round(N * SP / F))
    who, names = np.zeros((k, k), np.int32), [""]

    def put(name, x, y):
        i, j = ((y - LY) / F).astype(int), ((x - LX) / F).astype(int)
        g = (i >= 0) & (j >= 0) & (i < k) & (j < k)
        names.append(name)
        who[i[g], j[g]] = len(names) - 1

    shape = {}
    for label, folder, path, at in json.load(open(os.path.join(SHAPES, "pieces.json"))):
        short = path.rsplit("/", 1)[-1]
        if folder.startswith(SWIMS) or folder == "Fort/nature" or short in EARTH or any(p in short for p in PLANT):
            continue
        if path not in shape:
            t = np.fromfile(os.path.join(SHAPES, "all", hashlib.md5(path.encode()).hexdigest()[:12] + ".f32"), "<f4").reshape(-1, 3, 3).astype(float)
            shape[path] = t
        for a in at:
            t = (shape[path] * np.array(a[7:])) @ turn(a[3:7]).T + np.array(a[:3]) / 100
            q = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
            size = np.linalg.norm(q, axis=1)
            t = t[(size > 1e-6) & (np.abs(q[:, 2]) > .985 * size)]          # level faces, whichever way round their corners go
            if not len(t):
                continue
            g = ground(t[:, :, 0], t[:, :, 1])
            t = t[(t[:, :, 2].max(1) > g.min(1) - .1) & (t[:, :, 2].min(1) < g.max(1) + HIGH)]
            if not len(t):
                continue
            p = dots(t, F * .6)
            z = p[:, 2] - ground(p[:, 0], p[:, 1])
            p = p[(z > -.1) & (z < HIGH)]
            if len(p):          # no props, planks and wheels: only what is at least 1.5 m wide
                i, j = ((p[:, 1] - LY) / F).astype(int), ((p[:, 0] - LX) / F).astype(int)
                i0, j0 = i.min(), j.min()
                m = np.zeros((i.max() - i0 + 1, j.max() - j0 + 1), bool)
                m[i - i0, j - j0] = True
                u, v = np.nonzero(nd.binary_opening(np.pad(m, 1), np.ones((3, 3))))
                if len(u):
                    put(f"{label} [{short}]", LX + (v - 1 + j0 + .5) * F, LY + (u - 1 + i0 + .5) * F)
    for name, i0, j0, lo, hi, *more in spaces():
        if name in ("walks", "roads"):
            continue
        i, j = np.nonzero(hi > lo)
        x, y = X0 + CX + (i + i0 + .5) * C, Y0 + CY + (j + j0 + .5) * C
        g = ground(x, y)
        s = (g > lo[i, j] - HIGH) & (g < hi[i, j])
        if more:
            tag = more[1][i, j]
            for n in np.unique(tag[s]):
                put(more[0][n - 1], x[s & (tag == n)], y[s & (tag == n)])
        elif s.any():
            put(name, x[s], y[s])
    holes = np.fromfile(os.path.join(OUT, "fort_holes.r8"), "u1").reshape(N, N) > 0
    if holes.mean() < .5:
        i, j = np.nonzero(np.repeat(np.repeat(holes, int(SP / F), 0), int(SP / F), 1)[:k, :k])
        put("hole of the ground", LX + (j + .5) * F, LY + (i + .5) * F)
    return who, names


def samples(who):
    """the samples of the landscape around these places"""
    i, j = np.nonzero(who)
    a, b = ((i + .5) * F / SP).astype(int), ((j + .5) * F / SP).astype(int)
    out = np.zeros((N, N), bool)
    for u in (0, 1):
        for v in (0, 1):
            out[(a + u).clip(0, N - 1), (b + v).clip(0, N - 1)] = True
    return out


def stored():
    """{kind: weight per sample} of the map"""
    b, p, out = open(os.path.join(SHAPES, "weights.bin"), "rb").read(), 0, {}
    while p < len(b):
        x, y, n, kinds = np.frombuffer(b, "<i4", 4, p)
        p += 16
        for _ in range(kinds):
            name, s = b[p:p + 16].split(b"\0")[0].decode(), int(round(n ** .5))
            w = out.setdefault(name, np.zeros((N, N), np.uint8))[y:y + s, x:x + s]
            np.maximum(w, np.frombuffer(b, "u1", n, p + 16).reshape(s, s), out=w)
            p += 16 + n
    return out


def check(who, names):
    total = 0
    i, j = np.nonzero(who)
    at = [(i + .5) * F / SP, (j + .5) * F / SP]
    for kind, w in stored().items():
        v = nd.map_coordinates(w.astype(float), at, order=1)
        hit = v > 1
        total += hit.sum()
        n, c = np.unique(who[i[hit], j[hit]], return_counts=True)
        print(f"{kind}: {int((w > 0).sum())} samples, grows on {hit.sum() * F * F:.0f} m2 of rooms and floors")
        for q in np.argsort(-c)[:12]:
            s = np.nonzero(hit & (who[i, j] == n[q]))[0][0]
            print(f"   {c[q] * F * F:7.1f} m2 {names[n[q]]} near ({LX + (j[s] + .5) * F:.0f}, {LY + (i[s] + .5) * F:.0f})")
    print(f"landscape grass on {total * F * F:.0f} m2 of {len(i) * F * F:.0f} m2 of rooms, floors and slabs")
    return total


if __name__ == "__main__":
    W, NAMES = places()
    if "mask" in sys.argv[1:]:
        S = samples(W)
        im = Image.open(COVER)
        k = im.size[0]          # the picture lies over the whole landscape; every texel read at such a sample
        a = np.full((k, k), 255, np.uint8)
        i, j = np.nonzero(S)
        for off_i in (0, 1):
            for off_j in (0, 1):
                a[(np.floor((i + .5) / N * k - .5).astype(int) + off_i).clip(0, k - 1), (np.floor((j + .5) / N * k - .5).astype(int) + off_j).clip(0, k - 1)] = 0
        im = im.convert("RGB")
        im.putalpha(Image.fromarray(a))
        im.save(COVER)
        print(f"{S.sum()} samples without grass, {(a == 0).mean() * 100:.2f} % of T_FortCover")
    sys.exit(1 if check(W, NAMES) and "mask" not in sys.argv[1:] else 0)
