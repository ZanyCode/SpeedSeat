"""Used ground of the military island: gravel of yard, quay and bunker, trodden earth of the camp, tyre tracks, oil stains,
and where grass may stand there. After Tools/make_fort.py and Tools/make_fort_life.py, before `ssf.py fort landscape`.

Tools/out/textures/T_FortBase.png, 1600 m square (0.8 m a pixel), rows = y (east), columns = x (north):
R gravel, G trodden earth, B dark (0.45 tyre track, 1 oil), A grass (0 none, 0.5 low tufts, 1 as nature wants)
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
sys.path.insert(0, HERE)
import fort_buildings_places as bp  # noqa: E402
import fort_life_places as lp  # noqa: E402

X0, Y0, EXT, N = -1000.0, -600.0, 1600.0, 2048        # build_fort.py knows the same square
SP = EXT / N
r = np.random.default_rng(71)
x = X0 + (np.arange(N) + .5) * SP
Y, X = np.meshgrid(Y0 + (np.arange(N) + .5) * SP, x, indexing="ij")
P = np.stack([X.ravel(), Y.ravel()], 1)


def ss(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(size, seed):
    g = np.random.default_rng(seed).normal(size=(N, N)).astype(np.float32)
    f = sum(w * (lambda b: b / b.std())(ndimage.gaussian_filter(g, size / SP * k, mode="wrap")) for k, w in ((1, .6), (.4, .3), (.15, .15)))
    return f / f.std() * .5


def rect(c, s):
    dx, dy = np.abs(X - c[0]) - s[0] / 2, np.abs(Y - c[1]) - s[1] / 2
    return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0)


def away(points):
    return cKDTree(points).query(P, workers=-1)[0].reshape(N, N)


def fine(line, step=.8):
    q = np.asarray(line, float)[:, :2]
    t = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    u = np.arange(0, t[-1] + step, step)
    return np.c_[np.interp(u, t, q[:, 0]), np.interp(u, t, q[:, 1])]


F = np.load(os.path.join(OUT, "fort_fields.npz"))
road = ndimage.map_coordinates(F["road_d"], [(X + 2520) / 2.5, (Y + 2520) / 2.5], order=1)
pads = {k: rect(p["pos"], p["size"]) for k, p in json.load(open(os.path.join(HERE, "fort_layout.json"), encoding="utf-8"))["pads"].items() if not k.startswith("launcher")}
life = json.load(open(os.path.join(OUT, "fort_life.json"), encoding="utf-8"))["lines"]
lines = [fine(v) for v in life.values() if len(v) > 1]
camp = [fine(v) for v in ([(-370, 200), (-440, 200), (-466, 190), (-478, 160), (-480, 60), (-490, 20), (-500, -30)], [(-440, 200), (-425, 150), (-418, 100), (-420, 40), (-430, -10)],
                         [(-545, -36), (-545, 100), (-548, 140), (-556, 160)])]          # the ways fort_outside.py camp_ground() draws
lines += camp
lane = away(np.concatenate(lines))
n1, n2, n3 = noise(5, 1), noise(16, 2), noise(2, 3)

wall = np.full((N, N), 99.0)
for _, hx, hy, yaw, a, b, _n in bp.HOUSES:
    a, b = (b, a) if yaw % 180 == 90 else (a, b)
    wall = np.minimum(wall, rect((hx, hy), (2 * a, 2 * b)))
slab = np.minimum(rect(lp.PARADE[:2], (2 * lp.PARADE[2], 2 * lp.PARADE[3])), wall)
slab = np.minimum(slab, rect((bp.RUNWAY["x"], bp.RUNWAY["y"]), (bp.RUNWAY["width"] + 4, bp.RUNWAY["length"] + 20)))
im = Image.new("L", (N, N))
for poly in bp.PAVING:
    ImageDraw.Draw(im).polygon([((px - X0) / SP, (py - Y0) / SP) for px, py in poly], fill=1)
slab = np.minimum(slab, ndimage.distance_transform_edt(np.asarray(im) == 0) * SP)

rough = 5.0 * n1 + 9.0 * n2
gravel = np.maximum.reduce([ss(8, -8, pads[k] + 2 + rough + 2.5 * n3) for k in ("motorpool", "harbour", "command")])
inside = ss(1, -2, pads["camp"] + .4 * rough)
gravel = np.maximum(gravel, inside * np.maximum(ss(4.2, 2.6, wall + 1.2 * n1), ss(5.2, 3.6, lane + 1.4 * n1)))         # round the houses and where cars drive
gravel = np.maximum(gravel, ss(5.5, 3.8, lane + 1.4 * n1) * ss(5, 10, road))
earth = inside * (1 - gravel)
laid = np.full((N, N), 99.0)
for kind, poly in bp.GROUND:          # where the denser base stands: laid gravel or ground worn bare
    im = Image.new("L", (N, N))
    ImageDraw.Draw(im).polygon([((px - X0) / SP, (py - Y0) / SP) for px, py in poly], fill=1)
    im = np.asarray(im) > 0
    dist = (ndimage.distance_transform_edt(~im) - ndimage.distance_transform_edt(im)) * SP
    laid = np.minimum(laid, dist)
    w = ss(1.6, -.8, dist + .9 * n1 + .8 * n3)
    if kind == "gravel":
        gravel, earth = np.maximum(gravel, w), earth * (1 - w)
    else:
        gravel, earth = gravel * (1 - w), np.maximum(earth, w)

# tyre tracks: two bands on each lane, turning circles where lorries are parked
S = 4
im = Image.new("L", (N * S, N * S))
d = ImageDraw.Draw(im)


def tracks(q, strength, fade=False):
    t = np.gradient(q, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    for off in (-.95, .95):
        w = np.c_[q[:, 0] - t[:, 1] * off, q[:, 1] + t[:, 0] * off]
        w = [((a - X0) / SP * S, (b - Y0) / SP * S) for a, b in w]
        if not fade:
            d.line(w, fill=strength, width=4)
            continue
        for k in range(len(w) - 1):          # presses in and lifts out: no track begins or ends at full strength
            d.line(w[k:k + 2], fill=int(strength * min(1, 3.2 * min(k + .5, len(w) - 1.5 - k) / len(w))), width=4)


for k in ("motorpool", "harbour", "command"):
    p = json.load(open(os.path.join(HERE, "fort_layout.json"), encoding="utf-8"))["pads"][k]
    for _ in range(26):
        c, a0, da = np.array(p["pos"]) + (r.random(2) - .5) * np.array(p["size"]) * .8, r.uniform(0, 6.28), r.uniform(.6, 2.4) * r.choice((-1, 1))
        a, rad = np.linspace(a0, a0 + da, 40), r.uniform(9, 30)
        tracks(c + rad * np.c_[np.cos(a), np.sin(a)] - rad * np.array([np.cos(a0), np.sin(a0)]), int(r.integers(90, 170)), fade=True)
for q in lines:
    tracks(q + r.normal(0, .15, 2), 225)
    for _ in range(5):          # single wheels that ran beside the ruts for a while
        n = min(len(q), int(r.integers(18, 60)))
        k = int(r.integers(0, len(q) - n + 1))
        if n > 4:
            tracks(q[k:k + n] + np.outer(np.sin(np.linspace(0, np.pi, n)), r.normal(0, 1.0, 2)), int(r.integers(70, 130)), fade=True)
track = ndimage.gaussian_filter(np.asarray(im.resize((N, N), Image.BOX), np.float32) / 255, .42) * 1.6
track = np.clip(track, 0, 1) * (.45 + .55 * ss(-.9, .3, n2 + n1)) * np.maximum(gravel, earth)
# shallow drains: rain finds its way over the level ground to the edge
im = Image.new("L", (N * 2, N * 2))
dr = ImageDraw.Draw(im)
for k, count in (("motorpool", 7), ("harbour", 5), ("command", 4), ("camp", 9), ("apron", 3), ("shelters", 3)):
    p = json.load(open(os.path.join(HERE, "fort_layout.json"), encoding="utf-8"))["pads"][k]
    for _ in range(count):
        q, a = np.array(p["pos"], float) + (r.random(2) - .5) * np.array(p["size"]) * .6, r.uniform(0, 6.28)
        way = [q.copy()]
        for _ in range(60):
            a += r.normal(0, .22)
            q = q + 2.5 * np.array([np.cos(a), np.sin(a)])
            way.append(q.copy())
            if np.any(np.abs(q - p["pos"]) > np.array(p["size"]) / 2 + 4):
                break
        for i in range(len(way) - 1):
            v = [((x_ - X0) / SP * 2, (y_ - Y0) / SP * 2) for x_, y_ in way[i:i + 2]]
            dr.line(v, fill=int(255 * min(1, (i + 1) / 14)), width=3 + int(3 * i / 60))
drain = np.clip(ndimage.gaussian_filter(np.asarray(im.resize((N, N), Image.BOX), np.float32) / 255, .8) * 1.3, 0, 1) * ss(1.5, 4, np.minimum(slab, lane)) * np.maximum(gravel, earth)
# part of the gravel is worn through to the earth; loose stones lie in drifts beside the ways
worn = ss(-.05, .45, n2 + .5 * n1) * ss(3, 9, lane) * .75 * (1 - inside)
earth, gravel = np.maximum(earth, gravel * worn), gravel * (1 - worn)
bank = lambda a, s: np.clip(ndimage.gaussian_filter(a, s) - a, 0, 1)          # noqa: E731

oil = np.zeros((N, N), np.float32)
spots = [np.array(p["pos"]) + (r.random(2) - .5) * np.array(p["size"]) * .85 for k, p in json.load(open(os.path.join(HERE, "fort_layout.json"), encoding="utf-8"))["pads"].items() for _ in range({"motorpool": 34, "harbour": 26, "command": 10}.get(k, 0))]
import fort_vehicle_places as vp  # noqa: E402
for v in vp.PLACES:          # under the engine of everything that is parked
    if not isinstance(v[2], (int, float)):
        continue
    a = np.radians(v[4])
    for _ in range(3):
        spots.append(np.array([v[2] + 1.6 * np.cos(a), v[3] + 1.6 * np.sin(a)]) + r.normal(0, .5, 2))
for c in spots:
    for _ in range(r.integers(1, 5)):
        e, s = c + r.normal(0, 1.2, 2), r.uniform(.4, 1.1)
        i, j = int((e[1] - Y0) / SP), int((e[0] - X0) / SP)
        if 6 < i < N - 6 and 6 < j < N - 6:
            w = np.s_[i - 5:i + 6, j - 5:j + 6]
            oil[w] = np.maximum(oil[w], ss(s * 1.25, s * .45, np.hypot(X[w] - e[0], Y[w] - e[1]) + .3 * n3[w]) * r.uniform(.6, 1))
n4 = noise(38, 4)
wash = ss(.1, .7, n4 + .5 * n2) * .06 * np.maximum(gravel, earth)          # damp and dirtier fields, tens of metres wide
# 0.14 = level ground, below that a bank of loose stones, above it pressed in (build_fort.py takes the slopes from it)
used_ = np.maximum(gravel, earth)
dark = (.14 + wash - .9 * bank(track, 1.5) - .6 * bank(drain, 2.0) - .10 * ss(.3, .7, n1 + .4 * n3) * ss(6, 3.5, lane) * ss(1.8, 3, lane)) * used_
dark = np.maximum(np.maximum(np.clip(dark, 0, 1), np.maximum(track * .5, drain * .29)), oil * gravel)

# grass: none where people work, low along fences and in corners nobody uses, low beside roads and slabs, then nature
fx0, fx1, fy0, fy1 = bp.CAMP
fence = np.abs(rect(((fx0 + fx1) / 2, (fy0 + fy1) / 2), (fx1 - fx0, fy1 - fy0)))
yard = np.minimum.reduce([pads[k] for k in ("motorpool", "harbour", "command", "camp", "apron", "shelters")])
things = away(np.array([p[1:3] for p in list(bp.PROPS) + list(bp.DENSE)], float))
free = np.minimum.reduce([slab - 4.5, lane - 5, road - 5, things - 3, laid - 1])          # the grass map has a point every 2.5 m, so keep that much more
grass = np.where(yard < 0, 0, .5 + .5 * ss(5, 12, np.minimum.reduce([yard + 2 * n2, slab - 4, road - 3, lane - 3])))
low = np.maximum(ss(3.4, 2.2, fence), np.maximum(ss(.35, .55, n2 + .3 * n1) * ss(-26, -14, yard), ss(-.10, .25, n2 + .4 * n1) * inside) * ss(7, 11, np.minimum.reduce([lane, things + 5, wall + 3, slab + 3])))
edge_ = np.maximum(ss(-9, -3, yard + 2.5 * n2) * (yard < 3), ss(6.0, 3.5, wall) * ss(1.2, 2.2, wall))          # weeds gather where nobody walks or drives: along the rim of the yards, along walls
clump = ss(-.15, .30, noise(3.4, 7) + .5 * n1)          # and stand in clumps
low = np.maximum(low, np.maximum(edge_, ss(12, 20, np.minimum(lane, things)) * ss(-.05, .3, n2 + .5 * n1) * (yard < 0)) * ss(6, 9, lane)) * clump
grass = np.where(yard < 1 + np.minimum(.8 * rough + 2.5 * n3, 0), .5 * low, grass) * ss(0, 1.5, free)          # frayed: the straight side of the pad showed as a line from the air
grass = np.maximum(grass, .10 * np.maximum(gravel, earth) * (np.minimum(slab, things) > 3))          # a trace: loose stones may lie here (build_fort.py)
hole = np.fromfile(os.path.join(OUT, "fort_holes.r8"), np.uint8).reshape(2017, 2017) > 0
grass *= ss(6, 10, ndimage.map_coordinates(ndimage.distance_transform_edt(~hole) * 2.5, [(Y + 2520) / 2.5, (X + 2520) / 2.5], order=1))          # none over the openings: it hung into the vault
edge = ss(0, 30, np.minimum.reduce([X - X0, X0 + EXT - X, Y - Y0, Y0 + EXT - Y]))
gravel, earth, dark, grass = gravel * edge, earth * edge, dark * edge, 1 - (1 - grass) * edge
for a in (gravel, earth, dark):
    a[[0, -1]] = 0
    a[:, [0, -1]] = 0
grass[[0, -1]] = 1
grass[:, [0, -1]] = 1
Image.merge("RGBA", [Image.fromarray((np.clip(c, 0, 1) * 255 + .5).astype(np.uint8), "L") for c in (gravel, earth, dark, grass)]).save(os.path.join(OUT, "textures", "T_FortBase.png"))
print(f"used ground: gravel {gravel.sum() * SP * SP / 1e4:.1f} ha, earth {earth.sum() * SP * SP / 1e4:.1f} ha, {len(spots)} oil spots; low grass {((grass > .3) & (grass < .7)).sum() * SP * SP / 1e4:.1f} ha")
Image.fromarray((np.clip(np.stack([.35 + .3 * gravel - .3 * dark, .35 + .25 * gravel + .1 * earth - .3 * dark + .25 * grass, .3 + .3 * gravel - .3 * dark], -1), 0, 1) * 255).astype(np.uint8)[::-1]).save(os.path.join(OUT, "fort_ground_preview.png"))
