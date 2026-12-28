"""Maps of the jeep course, each used exactly once along the whole course, so nothing repeats -> Tools/out/course

    python Tools/make_course_textures.py [land] [mound] [track] [grit] [wood] [signs]       (two minutes; needs the C++ build tools, like the desk tests)

The shape comes from the game's own headers (JeepCourseShape.h, JeepCourseLook.h): a small C++ program built here samples them.
  T_Course_Land_N/_M   312 x 180 m, u = east, v = south. N: slopes of the erosion gullies, clods and old wheel marks on the heaps.
                       M: R hollows and ridges (0.5 = level), G how much of the ground is the course's earth (where grass has come back it is
                       the landscape's), B tone: 0 pale loose dust, 0.5 plain, 1 damp; A gravel; between
                       the boulders (inside the box ROCKS) A is the rock instead
  T_Course_Track_N/_M  the track unrolled in four rows of a quarter of the lap, 16 m wide. N: slope along and across (outwards).
                       M: R height of the ruts, G how packed, B tone as above (0.75 = polished by the wheels), A loose gravel
  T_Course_Mound_N/_M  the hill alone, MOUND metres, 3 cm to the pixel. N: the whole slope of what lies on its plain shape. M: R how much sky,
                       G wet ground of the gullies, B 0 dry crest, 0.5 plain, 1 freshly torn, A rubble. mound.f32: the same relief for the
                       mesh, a point every 0.15 m (AJeepCourse::MoundAt), needed by bake_course.py
  T_Course_Grit_N/_M   6 x 6 m of loose stones, repeats. M: R height, G how dense the gravel must be for this stone to lie there,
                       B its tone, A shade round its foot
  T_Course_Wood/_N, T_Course_Signs   timber and everything painted of gate, fences, boards, flags and marshal posts
"""
import math
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "physics_desk"))
OUT = os.path.join(HERE, "out", "course")
SRC = os.path.join(os.path.dirname(HERE), "Source", "SpeedSeatFlight")
HU, HV, STRAIGHT, RADIUS, HALF = 156.0, 90.0, 80.0, 50.0, 6.0
LENGTH = 4 * STRAIGHT + 2 * math.pi * RADIUS
W, H = 2048, 1024                       # land maps
N, ROWS, PAD, WIDE = 2048, 4, 32, 16.0  # track maps: PAD pixels of overlap at both ends of a row, WIDE metres across
MOUND = (-75.4, -32.4, 64.8)            # u, v of its corner, edge: like MoundU, MoundV, MoundCells * MoundCell in JeepCourse.h
ROCKS = (42.0, 84.0, 27.0)              # u from, u to, |v| below


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


DUMP = r"""
#include "CoreMinimal.h"
#include "JeepCourseLook.h"
#include <cstdio>
#include <vector>
int main(int, char** a) {
    const int W = 2048, H = 1024; typedef FJeepCourseShape F;
    std::vector<float> o; o.reserve(size_t(W) * H * 11);
    for (int j = 0; j < H; ++j) for (int i = 0; i < W; ++i) {
        const float u = ((i + .5f) / W * 2 - 1) * F::HalfU, v = ((j + .5f) / H * 2 - 1) * F::HalfV;
        const F::FSample s = F::At(u, v); float al, d; F::Along(u, v, al, d);
        float fresh; FJeepCourseLook::Dumped(u, v, s, fresh);
        const float r[11] = { s.Height, s.Track, s.Rock, s.Heap, al, d, FJeepCourseLook::Apron(u, v, s), FJeepCourseLook::Surface(u, v, 0, 0), FJeepCourseLook::Grass(u, v, s), FJeepCourseLook::Trail(u, v), fresh };
        o.insert(o.end(), r, r + 11);
    }
    // the ruts: rows across (outwards), columns along
    const int M = 8192, K = 512; std::vector<float> h(size_t(M) * K), p(size_t(M) * K), l(size_t(M) * K), g(size_t(M) * K), w(size_t(M) * K), b(size_t(M) * K);
    for (int j = 0; j < K; ++j) for (int i = 0; i < M; ++i) {
        const float s = F::Length * i / M, d = ((j + .5f) / K - .5f) * 16.f;
        h[size_t(j) * M + i] = FJeepCourseLook::Ruts().At(s, d, p[size_t(j) * M + i]); l[size_t(j) * M + i] = FJeepCourseLook::Lip(s, d);
        g[size_t(j) * M + i] = FJeepCourseLook::Gully(s, d); w[size_t(j) * M + i] = FJeepCourseLook::Windrow(s, d);
        float u, v, x, y, q, z; F::Centre(s, u, v, x, y); const float jn = FJeepCourseLook::Joins(u + y * d, v - x * d, q); float& P = p[size_t(j) * M + i];
        h[size_t(j) * M + i] += jn * (1 - .7f * P); P = P > .8f * q ? P : .8f * q;
        FJeepCourseLook::Crust(s, d, b[size_t(j) * M + i], z);
    }
    FILE* f = fopen(a[1], "wb"); fwrite(o.data(), 4, o.size(), f); fclose(f);
    f = fopen(a[2], "wb"); for (auto* v : { &h, &p, &l, &g, &w, &b }) fwrite(v->data(), 4, v->size(), f); fclose(f); return 0; }
"""


def shape():
    import run
    d = tempfile.mkdtemp(prefix="ssf_course_")
    open(os.path.join(d, "dump.cpp"), "w").write(DUMP)
    with open(os.path.join(d, "b.bat"), "w") as f:
        f.write(f'@call "{run.vcvars()}" >nul\n@cd /d "{d}"\n@cl /nologo /std:c++20 /O2 /EHsc /D_CRT_SECURE_NO_WARNINGS /I "{HERE}\\jet_desk" /I "{SRC}" dump.cpp /Fedump.exe || exit /b 1\n@"{d}\\dump.exe" shape.bin ruts.bin\n')
    r = subprocess.run(["cmd", "/c", os.path.join(d, "b.bat")], capture_output=True, text=True, errors="replace")
    if r.returncode:
        sys.exit(r.stdout[-4000:] + r.stderr[-1000:])
    return np.fromfile(os.path.join(d, "shape.bin"), np.float32).reshape(H, W, 11).transpose(2, 0, 1), np.fromfile(os.path.join(d, "ruts.bin"), np.float32).reshape(6, 512, 8192)


def compiled(code, name="b"):
    """builds and runs a small C++ program with the game's headers, returns what it wrote to o.bin"""
    import run
    d = tempfile.mkdtemp(prefix="ssf_course_")
    open(os.path.join(d, "dump.cpp"), "w").write(code)
    with open(os.path.join(d, "b.bat"), "w") as f:
        f.write(f'@call "{run.vcvars()}" >nul\n@cd /d "{d}"\n@cl /nologo /std:c++20 /O2 /EHsc /D_CRT_SECURE_NO_WARNINGS /I "{HERE}\\jet_desk" /I "{SRC}" dump.cpp /Fedump.exe || exit /b 1\n@"{d}\\dump.exe"\n')
    r = subprocess.run(["cmd", "/c", os.path.join(d, "b.bat")], capture_output=True, text=True, errors="replace")
    if r.returncode:
        sys.exit(r.stdout[-4000:] + r.stderr[-1000:])
    return np.fromfile(os.path.join(d, "o.bin"), np.float32)


def lumps_on(h, at, sizes, seed, squash=.62):
    """angular clods and stones set into the ground h (m), a third of each below it; at: (row, column) of each; returns the new ground and where they are"""
    r = np.random.default_rng(seed)
    px = 1 / (MOUND[2] / h.shape[0])
    top, where = h.copy(), np.zeros_like(h)
    for (y0, x0), d in zip(at, sizes):
        q = d / 2 * px
        k = int(q * 1.5) + 2
        iy, ix = int(y0), int(x0)
        if iy < k or ix < k or iy >= h.shape[0] - k - 1 or ix >= h.shape[1] - k - 1:
            continue
        yy, xx = np.mgrid[-k:k + 1, -k:k + 1].astype(np.float32)
        t, e = r.uniform(0, 6.3), r.uniform(.55, 1.0)
        a, b = (xx * math.cos(t) + yy * math.sin(t)) / q, (yy * math.cos(t) - xx * math.sin(t)) / (q * e)
        z = np.full_like(a, r.uniform(.7, 1.0)) - .30 * (a * r.normal(0, .7) + b * r.normal(0, .7))
        for m in range(6):
            f = m / 6 * 6.283 + r.uniform(-.45, .45)
            z = np.minimum(z, (r.uniform(.72, 1.1) - a * math.cos(f) - b * math.sin(f)) * r.uniform(1.0, 2.8))
        s = np.s_[iy - k:iy + k + 1, ix - k:ix + k + 1]
        lies = h[iy, ix] + (z - .33) * squash * d / 2 * 1.5
        new = np.maximum(top[s], np.where(z > 0, lies, -99))
        where[s] = np.where(new > top[s] + .002, 1, where[s])
        top[s] = new
    return top, where


def mound():
    """the hill: earth tipped by lorries, slid down in slices, cut by rain, with what has broken off lying at its foot"""
    from erosion import erode
    n = 1024
    u0, v0, size = MOUND
    d = size / n
    a = compiled("""#include "CoreMinimal.h"
#include "JeepCourseLook.h"
#include <cstdio>
int main() { typedef FJeepCourseShape F; FILE* f = fopen("o.bin", "wb");
 for (int j = 0; j < %d; ++j) for (int i = 0; i < %d; ++i) { const float u = %ff + (i + .5f) * %ff, v = %ff + (j + .5f) * %ff; const F::FSample s = F::At(u, v); float fresh; FJeepCourseLook::Dumped(u, v, s, fresh);
  const float r[5] = { FJeepCourseLook::Surface(u, v, 0, 0), s.Heap, FJeepCourseLook::Trail(u, v), FJeepCourseLook::Beside(u, v), fresh }; fwrite(r, 4, 5, f); } fclose(f); }""" % (n, n, u0, d, v0, d)).reshape(n, n, 5).transpose(2, 0, 1)
    base, heap, trail, beside, fresh = a
    S = (n, n)
    way = np.abs(trail)
    on = ss(.10, .75, heap) * ss(HALF + .8, HALF + 2.6, beside)
    free = on * ss(1.45, 2.5, way + .25 * noise(S, 9, 60))
    # ---- loads and slices: ground that has broken along edges, not in waves. Each slice drops a step and shoves a tongue ahead of it
    U, V = np.meshgrid(u0 + (np.arange(n) + .5) * d, v0 + (np.arange(n) + .5) * d)
    x, y = U + 38 - 3, V
    R, A = np.hypot(x, y), np.arctan2(y, x)
    r = np.random.default_rng(61)
    h = base + free * (.05 * noise(S, 24, 62) + .03 * noise(S, 9, 63) + .028 * noise(S, 3.2, 64))
    # broken lumps, not waves: sharp clefts between them
    h += free * (.085 * np.minimum(np.abs(noise(S, 15, 82)), 1) + .055 * np.minimum(np.abs(noise(S, 6.5, 83)), 1) - .05)
    fall = np.hypot(*np.gradient(gaussian_filter(base, 12), d))
    sloping = ss(.12, .34, fall)                             # nothing slides where it is level: it would become a pan
    torn, wob = np.zeros(S, np.float32), .55 * noise(S, 16, 65) + .22 * noise(S, 5, 66) + .07 * noise(S, 1.8, 67)
    for k in range(17):
        at, top, half, long_, drop = 2 * math.pi * (k + r.uniform(0, .8)) / 17, r.uniform(7, 19), r.uniform(1.6, 4.2), r.uniform(3, 7), r.uniform(.28, .75)
        p = ((A - at + math.pi) % (2 * math.pi) - math.pi) * np.maximum(R, 3)
        q = R - top - p * p / (2.3 * half) + wob
        side = ss(half * 1.08, half * .86, np.abs(p + .4 * wob))
        down = ss(-.04, .16, q) * ss(long_ * .85, long_ * .25, q)
        tongue = np.exp(-((q - long_ * .95) / (long_ * .24)) ** 2)
        h += free * sloping * side * drop * (.70 * tongue - down)
        torn = np.maximum(torn, free * sloping * side * np.exp(-((q - .10) / .22) ** 2) * ss(.2, .5, drop))
    # what was tipped in layers breaks in ledges: a step of a hand's height, crumbled in between
    lay = (h + .16 * noise(S, 40, 84) + .05 * noise(S, 7, 85)) / .62
    lay -= np.floor(lay)
    ledge = ss(.35, .9, noise(S, 30, 86)) * sloping * free
    h += .15 * ledge * (ss(0, .10, lay) - lay)
    torn = np.maximum(torn, .8 * ledge * ss(.17, .02, np.minimum(lay, 1 - lay)))
    # ---- rain: first a few deep gullies, then rills between them
    low = h[::2, ::2].astype(np.float32) + 3
    g, f1 = erode(low.copy(), d * 2, droplets=70000, seed=6, protect=(1 - free[::2, ::2]).astype(np.float32), talus_deg=50.0, cap=9.0, ero=.55, life=110)
    from scipy.ndimage import zoom
    deep = zoom(np.clip(g - low, -.75, .30), 2, order=1)
    h = h + deep * free
    f1 = zoom(f1, 2, order=1)
    g, f2 = erode((h + 3).astype(np.float32), d, droplets=260000, seed=7, protect=(1 - free).astype(np.float32), talus_deg=55.0, cap=7.0, ero=.5, life=160)
    h = h + np.clip(g - 3 - h, -.35, .18) * free
    wet = lambda f: np.clip(np.log1p(f) / np.percentile(np.log1p(f)[free > .5], 99.3), 0, 1)      # noqa: E731
    flow = np.maximum(ss(.60, .95, wet(gaussian_filter(f1, .7))), .75 * ss(.62, .95, wet(gaussian_filter(f2, .6)))) * free
    # hollows without an outlet silt up: water level by water level from the rim inwards
    from scipy.ndimage import grey_erosion
    full = np.where(free > .02, h.max(), h)
    for _ in range(900):
        less = np.maximum(h, grey_erosion(full, size=3))
        if np.abs(less - full).max() < 1e-4:
            break
        full = less
    silt = gaussian_filter(np.clip(full - h, 0, None), 1.2)
    h += silt * free + ss(.02, .10, silt) * free * (.030 * noise(S, 14, 80) + .018 * noise(S, 5, 81))
    flow *= 1 - .85 * ss(.03, .12, gaussian_filter(silt, 2))
    # ---- crust: dried plates with broken edges on the crests between the gullies
    plate = noise(S, 7, 70) + .45 * noise(S, 2.4, 71)
    h -= .065 * ss(.10, .20, plate) * free * (1 - flow)
    # ---- to 3 cm
    h, base, heap, way, free, on, flow, torn, trail = (zoom(b, 2, order=1) for b in (h, base, heap, way, free, on, flow, torn, way))
    n, d, S = 2048, d / 2, (2048, 2048)
    steep = np.hypot(*np.gradient(gaussian_filter(h, 2), d))
    rel = h - gaussian_filter(h, 16)
    foot = ss(2.4, .5, heap) * ss(.04, .25, heap)
    want = np.clip(.22 + .55 * foot + .8 * ss(.02, .16, -rel) + .35 * gaussian_filter(torn, 14) / .12, 0, 1) * (.25 + .75 * ss(-.4, .9, noise(S, 40, 72)))
    want *= np.maximum(free, .25 * on * ss(1.0, 1.35, way)) * ss(.9, 1.3, way)
    idx = r.choice(n * n, 60000, p=(want / want.sum()).ravel())
    sizes = np.sort(np.clip(.065 * (1 - r.random(60000)) ** (-1 / 2.2), .065, .50))
    h, clod = lumps_on(h.astype(np.float32), zip(idx // n, idx % n), sizes, 73)
    h += free * (.011 * noise(S, 1.8, 74) + .006 * noise(S, .8, 75)) * (1 + .8 * foot)
    # ---- the way over it: two beds with a lip of thrown out crumbs and the bars of the tyres
    t1, t2 = noise(S, 60, 41), noise(S, 74, 42)
    bed, lip = np.zeros(S, np.float32), np.zeros(S, np.float32)
    for o, k in ((.05 * t1, 1.0), (.16 * t2 + .06, .7)):
        q = np.abs(way + o - .78)
        bed = np.maximum(bed, ss(.19, .13, q + .012 * noise(S, 1.6, 76)) * k)
        lip = np.maximum(lip, np.exp(-((q - .25) / .06) ** 2) * k)
    lip *= (1 - bed) * ss(-.9, .7, noise(S, 5, 77))
    # where the two ways part, the distance jumps from one to the other
    jump = np.hypot(*np.gradient(way, d)) > 1.6
    calm = 1 - np.clip(gaussian_filter(jump.astype(np.float32), 9) * 25, 0, 1)
    bed, lip = bed * calm, lip * calm
    # they go on over the meadow, to the edge of this map and into the next one
    road = np.maximum(on, .8 * ss(HALF + .8, HALF + 2.6, zoom(beside, 2, order=1)))
    whole = h + road * (-.075 * bed + .055 * lip * (.6 + .5 * noise(S, 1.5, 78)))
    clod = np.maximum(clod * (1 - bed), .8 * lip * road)
    # softly held at 45 cm: one can drive here too, and the wheels feel the plain shape
    # and broad hollows at 20 cm, they would look like dried ponds
    rise = whole - base
    broad = gaussian_filter(rise, .55 / d)
    rise += .16 * np.tanh(broad / .16) - broad
    rise = .45 * np.tanh(rise / .45)
    whole = base + rise
    # ---- maps
    save(slopes(rise, d, d, 1.0) * .5 + .5, "T_Course_Mound_N")
    sky = np.ones(S, np.float32)
    for s, k in ((1.6, 5.0), (5, 3.2), (16, 1.6), (44, .75)):
        sky -= np.clip((gaussian_filter(whole, s) - whole) * k, -.05, .42)
    sky = np.clip(sky, .12, 1)
    flow = np.maximum(flow, .85 * ss(.12, .45, gaussian_filter(torn, 6)))      # the cuts are still damp
    crest = ss(.02, .12, rel) * (1 - flow) * (1 - torn)
    face = np.clip(np.maximum(torn, ss(.85, 1.25, steep) * free * (1 - clod)), 0, 1)
    save(np.dstack([sky, np.maximum(flow * ss(.02, -.05, rel), .55 * bed * road), .5 + .5 * face - .5 * crest * (1 - face), np.maximum(clod, .5 * foot * ss(0, 1, noise(S, 3, 79)))]), "T_Course_Mound_M")
    # what the mesh takes: nothing where wheels roll, the prints would hang in the air
    for_mesh = gaussian_filter(rise, .055 / d) * ss(1.15, 1.6, way)
    m = 432
    at = (np.arange(m + 1) * size / m) / d - .5
    q = map_coordinates(for_mesh, np.meshgrid(at, at, indexing="ij"), order=1, mode="nearest").astype(np.float32)
    q[[0, -1], :] = q[:, [0, -1]] = 0
    q.tofile(os.path.join(OUT, "mound.f32"))
    c = np.array([.225, .135, .085]) * (.35 + .75 * sky[..., None])
    c = c * (1 - .5 * flow[..., None]) * (1 + .45 * crest[..., None] - .25 * face[..., None])
    save(shaded(slopes(whole, d, d, 1.0), c * 2.3), "preview_mound")
    print(f"mound: relief {rise.min() * 100:.0f} .. {rise.max() * 100:.0f} cm, mesh {q.min() * 100:.0f} .. {q.max() * 100:.0f} cm, on the way {np.abs(for_mesh[way < 1.1]).max() * 100:.1f} cm")


def noise(shape_, cell, seed, wrap=False):
    """smooth noise, sigma 1; cell = size of its lumps in pixels (rows, columns)"""
    c = cell if isinstance(cell, tuple) else (cell, cell)
    a = np.random.default_rng(seed).standard_normal(shape_).astype(np.float32)
    a = gaussian_filter(a, c, mode="wrap" if wrap else "reflect")
    return a / a.std()


def save(a, name):
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, name + ".png"))


def slopes(h, dx, dy, k):
    gy, gx = np.gradient(h, dy, dx)
    n = np.dstack([-gx * k, -gy * k, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n


def shaded(n, base, light=(-.55, -.45, .70)):
    s = np.clip((n * np.array(light) / np.linalg.norm(light)).sum(2), 0, 1)
    return np.clip(base * (.25 + 1.05 * s[..., None]), 0, 1) ** (1 / 2.2)


def land(shape_):
    from erosion import erode
    Hh, Tr, Rock, Heap, Al, D, Apron, Sf, Grass, Trail, Fresh = shape_
    du, dv = 2 * HU / W, 2 * HV / H
    side = np.abs(D)
    u = ((np.arange(W) + .5) / W * 2 - 1) * HU
    v = ((np.arange(H) + .5) / H * 2 - 1) * HV
    U, V = np.meshgrid(u, v)
    r = np.random.default_rng(8)

    # ---- rain has worked on the heaps since the bulldozer left
    mound = ss(.12, .7, Heap) * ss(HALF - .4, HALF + 1.2, side)
    rough = .17 * noise((H, W), 21, 1) + .12 * noise((H, W), 9, 4) + .055 * noise((H, W), 4, 2) + .02 * noise((H, W), 1.6, 3)
    h0 = (Heap + rough * mound + 2).astype(np.float32)
    h1, flow = erode(h0.copy(), (du + dv) / 2, droplets=230000, seed=5, protect=(1 - mound).astype(np.float32), talus_deg=42.0, cap=7.0, ero=.45, life=130)
    cut = np.clip(h1 - h0, -.50, .30) * mound * (.25 + .75 * ss(-.2, .9, noise((H, W), 34, 51)))
    flow = np.log1p(flow)
    flow = np.clip(flow / np.percentile(flow[mound > .5], 99), 0, 1) * mound
    # clods where the earth was tipped, thicker towards the foot of the slopes
    clod = np.clip(noise((H, W), 1.15, 6) - .8, 0, 2) * .035 + np.clip(noise((H, W), 2.3, 7) - 1.1, 0, 2) * .06
    foot = ss(2.6, .3, Heap) * mound
    clod *= mound * (.35 + .65 * np.clip(foot + .5 * noise((H, W), 22, 9), 0, 1)) * (1 - .6 * flow)
    # wheel marks: over the hill, round and through the crater, off the track and back on it
    marks = np.zeros((H, W), np.float32)

    def drive(pts, depth, wide=.8):
        p = np.array(pts, float)
        t = np.linspace(0, len(p) - 1, 1400)
        k = np.arange(len(p))
        x = gaussian_filter1d(np.interp(t, k, p[:, 0]), 1400 / len(p) * .35, mode="nearest")
        y = gaussian_filter1d(np.interp(t, k, p[:, 1]), 1400 / len(p) * .35, mode="nearest")
        tx, ty = np.gradient(x), np.gradient(y)
        q = np.hypot(tx, ty) + 1e-6
        for s in (-.78, .78):
            ax, ay = x - ty / q * s, y + tx / q * s
            m = np.zeros((H, W), np.float32)
            i, j = (ax + HU) / du, (ay + HV) / dv
            # 0.16 m per pixel, so splat the marks finely and blur a little
            for f in np.linspace(0, 1, 6)[:-1]:
                a = np.clip(i[:-1] + np.diff(i) * f, 0, W - 1).astype(int)
                b = np.clip(j[:-1] + np.diff(j) * f, 0, H - 1).astype(int)
                m[b, a] = 1
            m = gaussian_filter(m, wide)
            np.maximum(marks, np.clip(m * 2.2, 0, 1) * depth, out=marks)
    # the way over the hill, through the crater and to the boulders (FTrail): a few passes in nearly the same line
    t1, t2, t3 = noise((H, W), 26, 41), noise((H, W), 34, 42), noise((H, W), 30, 43)
    trail = np.zeros((H, W), np.float32)
    for o, deep in ((.10 * t1, 1.0), (.30 * t2 + .12, .75), (.42 * t3 - .16, .55)):
        q = (np.abs(np.abs(Trail + o) - .78) / .15)
        trail = np.maximum(trail, np.exp(-q ** 4) * deep * ss(5.5, 4.0, np.abs(Trail)))
    marks = np.maximum(marks, trail)
    swept = ss(1.9, 1.0, np.abs(Trail) + .25 * noise((H, W), 5, 44))
    # some have gone once round the rim of the crater
    for k in range(2):
        a0, rr = 2.6 + 1.2 * k, 13.5 + .5 * k
        drive([(14 + (rr + 1.2 * math.sin(2 * b + 1)) * math.cos(b), (rr + 1.2 * math.sin(2 * b + 1)) * math.sin(b)) for b in np.linspace(a0, a0 + 5.0, 20)], .55)
    marks *= np.maximum(ss(.05, .5, Heap), ss(.05, .3, trail))
    clod *= 1 - marks

    # ---- where the course's earth ends: torn, over several metres
    n1, n2, n3 = noise((H, W), (5.0 / dv / 2, 5.0 / du / 2), 11), noise((H, W), (1.6 / dv / 2, 1.6 / du / 2), 12), noise((H, W), 1.6, 13)
    beside = 1 - ss(HALF + 1.0, HALF + 4.4, side + .85 * n1 + .80 * n2 + .45 * n3)
    on = ss(.16, .85, Heap + .42 * n1 + .17 * n2 + .08 * n3 + .30 * flow)
    earth = np.maximum(beside, on)
    # old grass on the quiet parts: up from the foot in tongues between the gullies, a few islands higher up
    grass = ss(.40, .62, Grass * ss(1.5, .5, Heap + .75 * n1 + .45 * n2) + .16 * n2 + .14 * n3 - .7 * flow - .6 * marks) * ss(.02, .15, Heap)
    # between track and verge a few tufts survive as well
    grass *= 1 - .9 * ss(.1, .5, Fresh)
    grass = np.maximum(grass, ss(.9, 2.0, n1 * .5 + n2 * .8 + n3 * .3) * ss(HALF + 1.2, HALF + 3.0, side) * (1 - ss(.1, .5, Heap)))
    grass *= 1 - ss(.15, .6, np.maximum(trail, .7 * swept))
    grass *= ss(HALF - .3, HALF + 1.4, side)                # never on the track
    earth *= 1 - .97 * grass                                # there the ground looks like the meadow: no colour of its own, so no seam round a heap
    earth = np.maximum(earth, np.clip(np.maximum(1.15 * ss(.05, .55, gaussian_filter(trail, 2.0)), swept * (.55 + .22 * n2)), 0, 1))
    earth *= ss(.05, .45, Apron)
    rocks = ss(.35, .8, Rock)
    box = (U > ROCKS[0]) & (U < ROCKS[1]) & (np.abs(V) < ROCKS[2])
    earth = np.maximum(earth, ss(.02, .30, Rock + .16 * n3 + .10 * n2) * (Rock > .01) * box)
    # driven bare round the boulders, in tongues from one to the next; no patch with a border
    close = gaussian_filter((Rock > .01).astype(np.float32), 9) * 2.2
    worn = ss(.50, 1.05, close + .28 * n1 + .34 * n2 + .20 * n3) * ss(.05, .35, close) * box
    earth = np.maximum(earth, .85 * worn)
    berm = np.exp(-((side + .35 * n2 - HALF - 1.7) / 1.15) ** 2)
    gravel = np.clip(.8 * ss(.25, .8, Fresh + .2 * n3) + berm * (.25 + .25 * n2) + ss(.55, .95, flow) * .75 + .65 * foot * ss(-.2, 1.0, n1 + n3 * .5) + .35 * np.clip(n2 - 1, 0, 1), 0, 1)
    near = np.maximum(ss(ROCKS[0] - 3, ROCKS[0], U) * ss(ROCKS[1] + 3, ROCKS[1], U) * ss(ROCKS[2] + 3, ROCKS[2], np.abs(V)), 0)
    a = np.where(box, rocks * .25, gravel * (1 - near))      # the boulders themselves are scanned stones (AJeepCourse::Dress)

    relief = cut * .8 + clod - .085 * marks + rough * mound * .8
    relief += (1 - mound) * .012 * n3 * earth * ss(HALF - 1, HALF + 1, side) + berm * .02 * noise((H, W), 1.3, 17)
    n = slopes(relief, du, dv, 1.8)
    save(n * .5 + .5, "T_Course_Land_N")
    hollow = np.clip(.5 + 3.2 * (relief - gaussian_filter(relief, 7)) + 4.0 * (relief - gaussian_filter(relief, 1.6)) - .05 * ss(.6, 1, flow) * mound - .16 * marks, 0, 1)
    # washed channels and the foot stay dark, what the wind reaches is pale, the trail is polished
    loads = noise((H, W), 13, 52) + .5 * noise((H, W), 5, 53)
    tone = .5 + .12 * ss(.45, .95, flow) * mound + .16 * ss(.3, 1.6, loads) * mound - .16 * ss(.1, .7, n1 + .6 * n2 - .5 * loads) * mound + .14 * foot * ss(0, 1, n2)
    # bare earth in the torn steps is darker and damp, their crumbs lie pale below them
    tone += .34 * ss(.15, .6, Fresh + .12 * n3) * mound - .16 * ss(.2, .9, noise((H, W), 2.2, 54)) * mound * (1 - Fresh)
    tone = np.where(mound > .02, tone, .5 - .30 * ss(.0, 1.6, n2 + .5 * n1) + .18 * ss(.6, 1.8, -n2))
    tone = tone * (1 - .85 * trail) + .74 * .85 * trail
    save(np.dstack([hollow, earth, np.clip(tone, 0, 1), a]), "T_Course_Land_M")
    # preview: how it will be lit, over the real slopes
    whole = slopes(Hh + relief, du, dv, 1.0)
    c = np.array([.24, .125, .070]) * (.55 + .9 * hollow[..., None])
    c = c * (1.55 - 1.1 * np.clip(tone, 0, 1)[..., None])
    c = c * earth[..., None] + np.array([.24, .20, .11]) * (1 - earth[..., None])
    save(shaded(whole, c * 2.0), "preview_land")
    print(f"land: gullies {cut.min() * 100:.0f} cm, fans {cut.max() * 100:.0f} cm, visible relief {relief.std() * 100:.1f} cm rms")


def track(ruts):
    """every wheel that has gone round lately (FRuts in JeepCourseLook.h, the same as in the mesh); metres everywhere"""
    along = LENGTH * np.arange(N * ROWS // 4 * 4) / (N * ROWS)
    m = len(along)                                                    # 8192 samples of 7.7 cm
    ph = along / LENGTH * 2 * math.pi
    across = ((np.arange(N // ROWS) + .5) / (N // ROWS) - .5) * WIDE     # 512 samples of 3.1 cm
    y = across[:, None].astype(np.float32)
    h, packed, lip, gully, windrow, berm = (np.array(a) for a in ruts)
    loose = noise(h.shape, (3.0, 1.3), 31, True)
    lumps = noise(h.shape, (11.0, 5.0), 32, True)
    patch = noise(h.shape, (40.0, 60.0), 33, True)
    side = np.abs(y) * np.ones_like(h)
    out = ss(3.8, 6.2, side + .35 * lumps * .5)
    gravel = np.clip((.18 + .9 * out + .16 * patch) * (1 - .85 * packed) + .10 * np.clip(lumps, 0, 2), 0, 1)
    h += (.0085 * loose + .013 * lumps) * (1 - .6 * packed)
    # earth swept into low ridges along the way, broken off again and again
    swept = noise(h.shape, (3.2, 46.0), 35, True) + .5 * noise(h.shape, (1.6, 14.0), 36, True)
    bank = np.zeros_like(h)
    for s0 in (2 * STRAIGHT, 4 * STRAIGHT + math.pi * RADIUS):
        bank += (ss(s0, s0 + 14, along) * ss(s0 + math.pi * RADIUS, s0 + math.pi * RADIUS - 14, along))[None, :]
    h += .011 * np.clip(swept, -.4, 2.2) * (1 - packed) * ss(5.9, 5.0, side) * (1 - .85 * bank)
    # washboard where one brakes and where one accelerates out of a curve
    wave = 2 * math.pi * along[None, :] / .62 + 1.1 * noise(h.shape, (45.0, 26.0), 37, True)
    where = np.zeros_like(h)
    for s0, s1 in ((2, 24), (78, 90), (140, 172), (300, 325), (362, 378), (455, 490), (606, 630)):
        where += ss(s0, s0 + 5, along)[None, :] * ss(s1, s1 - 5, along)[None, :]
    h += .010 * np.sin(wave) * where * ss(4.9, 3.4, side + .6 * patch) * ss(-1.0, .6, noise(h.shape, (28.0, 40.0), 38, True))
    # the banked curves: rills down the slope and slipped crust, above the usual line
    curve = np.zeros_like(h)
    for s0 in (2 * STRAIGHT, 4 * STRAIGHT + math.pi * RADIUS):
        curve += (ss(s0 + 6, s0 + 26, along) * ss(s0 + math.pi * RADIUS - 6, s0 + math.pi * RADIUS - 26, along))[None, :]
    crust = noise(h.shape, (9.0, 7.0), 39, True)
    h += curve * ss(.5, 4.0, y) * .014 * ss(-.2, .5, crust) * (1 - .7 * packed)
    # swept earth lies higher towards the edges
    h += .012 * ss(2.5, 5.5, side) * (1 + .4 * patch)
    gravel *= 1 - .9 * lip
    windrow = np.clip(windrow / .07, 0, 1)
    gravel = np.clip(gravel + .55 * windrow + .20 * gully * ss(-.5, .8, lumps), 0, 1) * (1 - .8 * berm)
    # clods of a hand's width and fist-sized crumbs where nobody has driven since
    crumb = np.clip(noise(h.shape, (2.2, .95), 45, True) - .7, 0, 1.6) + .8 * np.clip(noise(h.shape, (4.2, 1.7), 46, True) - .9, 0, 1.6)
    h += .016 * crumb * (1 - packed) * np.clip(.25 + .9 * windrow + .7 * out + .5 * curve * ss(1.5, 4.5, y), 0, 1)
    # damp: hollows of the washboard, the foot of the jumps, long shady patches
    damp = .30 * ss(.6, 2.2, noise(h.shape, (50.0, 40.0), 34, True) + .45 * lumps + .3 * patch)
    for s0, wd, a in ((88, 5, .9), (129, 6, .6), (331, 5, .8), (346, 4, .7), (369, 5, .7), (433, 7, .8), (41, 1.6, .7), (48, 1.6, .8), (55, 1.6, .8), (62, 1.6, .8), (69, 1.6, .7), (76, 1.6, .6)):
        damp += a * np.exp(-((along - s0) / wd) ** 2)[None, :] * np.exp(-(y / 4.2) ** 2) * np.clip(.8 + .35 * lumps, 0, 1.3)
    damp = np.clip(damp * (.75 + .5 * packed), 0, 1)
    # the line everybody takes is polished and dark, beside it lies pale dust
    way = gaussian_filter(packed, (13, 90), mode=("nearest", "wrap"))
    polish = ss(.10, .34, way + .03 * lumps) * (.65 + .35 * packed)
    strong = .55 + .45 * curve
    dust = np.clip(ss(.20, .05, way) * (.55 + .35 * patch) + .8 * windrow + .25 * ss(4.0, 6.0, side) + .25 * curve * ss(2.0, 5.0, y) * ss(-.3, .9, lumps + patch), 0, 1) * (1 - .9 * packed)
    tone = .5 + strong * (.30 * np.maximum(polish, .9 * packed) - .55 * dust * (1 - polish)) + .10 * np.maximum(gully, 0)
    tone = np.clip(np.maximum(tone, .5 + .5 * damp - .2 * (damp < .05)), 0, 1)
    fade = 1 - ss(6.2, 7.8, side)
    tone = .5 + (tone - .5) * fade
    h *= fade
    ds, dd = LENGTH / m, WIDE / len(across)
    gd, gs = np.gradient(np.hstack([h[:, -4:], h, h[:, :4]]), dd, ds)
    gd, gs = gd[:, 4:-4], gs[:, 4:-4]
    n = np.dstack([-gs * .95, -gd * .95, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    mask = np.dstack([np.clip(.5 + h * 6.5, 0, 1), packed, tone, gravel])

    def rows(a):
        """a quarter of the lap per row, with a little of the neighbours at both ends"""
        q = m / ROWS / (N - 2 * PAD)
        res = np.zeros((N, N, a.shape[2]), np.float32)
        for i in range(ROWS):
            x = (i * m / ROWS + (np.arange(N) + .5 - PAD) * q - .5) % m
            x0 = np.floor(x).astype(int)
            f = (x - x0)[None, :, None]
            res[i * N // ROWS:(i + 1) * N // ROWS] = a[:, x0 % m] * (1 - f) + a[:, (x0 + 1) % m] * f
        return res
    save(rows(n) * .5 + .5, "T_Course_Track_N")
    save(rows(mask), "T_Course_Track_M")
    c = np.array([.25, .135, .078]) * (.62 + .75 * mask[..., :1]) * (1.5 - tone[..., None])
    save(shaded(n, c * 2.1)[:, 1750:3798], "preview_track")
    print(f"track: ruts {h.min() * 100:.1f} .. {h.max() * 100:.1f} cm")


def grit():
    """loose stones from half a centimetre to a hand's width, each with faces of its own"""
    n, metres = 2048, 6.0
    px = n / metres
    r = np.random.default_rng(12)
    H_, G, B_ = np.zeros((n, n), np.float32), np.ones((n, n), np.float32), np.full((n, n), .5, np.float32)
    size = np.sort(np.clip(.009 * (1 - r.random(30000)) ** (-1 / 2.1), .008, .032))
    for d in size:
        q = d / 2 * px
        k = int(q * 1.5) + 2
        x0, y0 = r.uniform(0, n, 2)
        ix, iy = int(x0), int(y0)
        yy, xx = np.mgrid[-k:k + 1, -k:k + 1].astype(np.float32)
        xx, yy = xx - (x0 - ix), yy - (y0 - iy)
        t, e = r.uniform(0, 6.3), r.uniform(.6, 1.0)
        a, b = (xx * math.cos(t) + yy * math.sin(t)) / q, (yy * math.cos(t) - xx * math.sin(t)) / (q * e)
        top = r.uniform(.75, 1.1)
        z = np.full_like(a, top)
        for m in range(7):                                                   # sides, steep and gentle
            f = m / 7 * 6.283 + r.uniform(-.35, .35)
            z = np.minimum(z, (r.uniform(.78, 1.08) - a * math.cos(f) - b * math.sin(f)) * r.uniform(.9, 2.4))
        z = np.minimum(z, top - .35 * (a * r.normal(0, .5) + b * r.normal(0, .5)) - .1) - .45 * (a * a + b * b)      # never a flat top
        lies = z > 0
        if not lies.any():
            continue
        j, i = np.ix_((np.arange(-k, k + 1) + iy) % n, (np.arange(-k, k + 1) + ix) % n)
        h = np.clip(z, 0, 1) * q / px                                         # metres
        over = lies & (h > H_[j, i])
        big = ss(.02, .08, d)
        thr, tone = r.uniform(.04 + .42 * big, 1.0), np.clip(r.normal(.5, .20), .05, .95)
        H_[j, i] = np.where(over, h, H_[j, i])
        G[j, i] = np.where(over, thr, G[j, i])
        B_[j, i] = np.where(over, tone, B_[j, i])
    covered = (H_ > 0).mean()
    foot = np.clip(1 - 2.6 * (gaussian_filter((H_ > .002).astype(np.float32), 2.2, mode="wrap")) * (H_ <= .002), .78, 1)
    fine = noise((n, n), .8, 13, True) * .0005 * (H_ > 0)
    d = metres / n
    z = gaussian_filter(H_ + fine, .55, mode="wrap")
    gy, gx = (np.roll(z, -1, 0) - np.roll(z, 1, 0)) / (2 * d), (np.roll(z, -1, 1) - np.roll(z, 1, 1)) / (2 * d)
    k = np.dstack([-gx * .8, -gy * .8, np.ones((n, n))])
    save(k / np.linalg.norm(k, axis=2, keepdims=True) * .5 + .5, "T_Course_Grit_N")
    # round a stone its own number counts as well, so that its shade comes and goes with it
    from scipy.ndimage import distance_transform_edt
    ring = distance_transform_edt(H_ <= 0, return_distances=False, return_indices=True)
    G = G[ring[0], ring[1]]
    save(np.dstack([np.clip(H_ / .03, 0, 1) ** .5, G, B_, foot]), "T_Course_Grit_M")
    c = np.array([.25, .165, .11]) * foot[..., None] * (.6 + .8 * B_[..., None])
    save(shaded(k / np.linalg.norm(k, axis=2, keepdims=True), c * 2)[:1024, :1024], "preview_grit")
    print(f"grit: {covered * 100:.0f} % covered when all of them lie there")


def wood():
    """grey, sun-bleached round timber with its bark off, 1024 x 1024, repeats: u = 0.6 m round the pole, v = 1.4 m along the grain"""
    n, S = 1024, (1024, 1024)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    # the grain bends round a few knots
    bend = 9 * noise(S, (150, 60), 1, True) + 3 * noise(S, (60, 25), 2, True)
    knots = np.zeros(S, np.float32)
    r = np.random.default_rng(6)
    for _ in range(13):
        a, b, q = r.uniform(0, n), r.uniform(0, n), r.uniform(9, 20)
        dx, dy = (x - a + n / 2) % n - n / 2, (y - b + n / 2) % n - n / 2
        e = np.exp(-(dx / q) ** 2 / 2 - (dy / (q * 2.6)) ** 2 / 2)
        bend += np.sign(dx) * 1.5 * q * np.exp(-(np.abs(dx) / (q * 2.2)) - (dy / (q * 4)) ** 2)
        knots = np.maximum(knots, np.exp(-((np.hypot(dx / q, dy / q / 1.25)) / .8) ** 2))
    def along(a):
        return map_coordinates(a, [y, x + bend], order=1, mode="wrap")
    fibre = along(noise(S, (7, .8), 3, True)) * .6 + along(noise(S, (17, 1.9), 4, True)) * .4 + .22 * noise(S, 1.0, 17, True)
    rings = along(noise(S, (38, 5.5), 5, True))
    # cracks from drying: long, thin, dark, deeper in the middle
    c = along(noise(S, (34, .95), 7, True))
    open_ = ss(.3, 1.2, noise(S, (110, 40), 8, True))
    crack = ss(1.75, 2.5, c) * (.35 + .65 * open_)
    wide = along(noise(S, (60, 1.8), 9, True))
    crack = np.maximum(crack, ss(2.2, 2.7, wide) * open_)
    # short cracks across, and plates of bark that are still there
    split = ss(2.0, 2.8, noise(S, (1.2, 14), 11, True)) * ss(.2, 1.0, noise(S, (30, 30), 12, True))
    crack = np.maximum(crack, .6 * split)
    bark = ss(.95, 1.02, noise(S, (44, 30), 13, True) + .34 * noise(S, (8, 6), 14, True) + .12 * noise(S, 1.6, 18, True))
    plates = noise(S, (13, 6), 15, True) + .6 * noise(S, (4, 2.2), 16, True)
    gaps = ss(-.35, -1.1, plates)
    stain = noise(S, (120, 60), 10, True)
    h = .35 * fibre + .5 * rings * .5 - 3.4 * crack + .8 * knots * (1 + .4 * np.sin(np.hypot(x - 512, y - 512)))
    v = .47 + .050 * fibre + .055 * rings + .045 * stain
    col = v[..., None] * np.array([1.08, .96, .82]) / .95
    warm = ss(.2, 1.8, stain + .6 * rings)[..., None]
    col = col * (1 - .35 * warm) + np.array([.50, .37, .26]) * (v / .47)[..., None] * .35 * warm
    col *= (1 - .78 * crack - .45 * knots)[..., None]
    rind = np.array([.35, .29, .235]) * (1 + .22 * plates[..., None] + .10 * fibre[..., None]) * (1 - .38 * gaps[..., None])
    col = col * (1 - bark[..., None]) + np.clip(rind, .03, 1) * bark[..., None]
    h = h * (1 - .75 * bark) + bark * (3.2 + 1.7 * np.clip(plates, -1.4, 1.6))
    save(col, "T_Course_Wood")
    gy, gx = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2, (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2
    k = np.dstack([-gx * .55, -gy * .55, np.ones(S)])
    save(k / np.linalg.norm(k, axis=2, keepdims=True) * .5 + .5, "T_Course_Wood_N")


def signs():
    """2048 x 1024: everything painted or printed at the course; the places are in SIGNS of build_course_props.py. All names are invented."""
    from PIL import ImageDraw, ImageFont
    K = 2
    im = Image.new("RGB", (2048 * K, 1024 * K), (120, 116, 104))
    d = ImageDraw.Draw(im)

    def font(px, name="arialbd"):
        return ImageFont.truetype(f"C:/Windows/Fonts/{name}.ttf", int(px * K))

    def box(x, y, w, h, c):
        d.rectangle((x * K, y * K, (x + w) * K - 1, (y + h) * K - 1), fill=c)

    def text(x, y, s, px, c, w=None, name="arialbd"):
        f = font(px, name)
        while w and d.textlength(s, font=f) > w * K:
            px -= 1
            f = font(px, name)
        d.text((x * K, y * K), s, font=f, fill=c, anchor="mm")
    CREAM, BLACK, RED, BLUE, GREEN, YELLOW = (228, 220, 198), (26, 25, 24), (168, 42, 26), (28, 72, 112), (38, 88, 58), (214, 164, 28)
    # the gate's banner, both sides: 0..1024 and 1024..2048 x 0..256
    for x0, s in ((0, "SPEEDSEAT PARCOURS"), (1024, "WILLKOMMEN IN DER SAVANNE")):
        for i in range(32):
            for y in (0, 224):
                box(x0 + i * 32, y, 32, 32, BLACK if (i + y // 224) % 2 else CREAM)
        box(x0, 32, 1024, 192, RED)
        text(x0 + 512, 130, s, 98, CREAM, 960)
    # fence banners 512 x 128
    B = [(BLUE, CREAM, "INSEL-RALLYE"), (CREAM, RED, "LATERIT-POKAL"), (GREEN, CREAM, "GELÄNDECLUB SAVANNE"), (YELLOW, BLACK, "ACHTUNG, SPRUNGHÜGEL!")]
    for i, (bg, fg, s) in enumerate(B):
        x = i * 512
        box(x, 256, 512, 128, bg)
        box(x, 262, 512, 7, fg)
        box(x, 371, 512, 7, fg)
        text(x + 256, 321, s, 74, fg, 440)
    # more of them, hand painted: 512 x 128 at 0 and 512, from 768 down
    M = [((196, 84, 30), CREAM, "WERKSTATT AM VULKAN"), ((232, 226, 210), BLUE, "KOKOS & KAFFEE"), ((26, 104, 108), CREAM, "FUNKCLUB PASSAT"), ((94, 40, 34), YELLOW, "ZUSCHAUER")]
    for i, (bg, fg, s) in enumerate(M):
        x, y = i % 2 * 512, 768 + i // 2 * 128
        box(x, y, 512, 128, bg)
        if i == 0:
            for k in range(0, 512, 64):
                d.polygon([((x + k) * K, (y + 128) * K), ((x + k + 32) * K, (y + 128) * K), ((x + k + 64) * K, (y + 108) * K), ((x + k + 32) * K, (y + 108) * K)], fill=BLACK)
        if i == 1:
            d.ellipse(((x + 14) * K, (y + 24) * K, (x + 94) * K, (y + 104) * K), fill=GREEN)
        if i == 2:
            for k in range(3):
                d.arc(((x + 44 - 14 * k) * K, (y + 64 - 14 * k) * K, (x + 44 + 14 * k + 1) * K, (y + 64 + 14 * k + 1) * K), 300, 60, fill=CREAM, width=5 * K)
        text(x + 256 + (46 if i in (1, 2) else 0), y + 58, s, 62, fg, 372 if i in (1, 2) else 450, "ariblk" if i % 2 else "arialbd")
    # flags, lying: the pole at the left, 512 x 128
    for i, (a, b) in enumerate(((RED, CREAM), (YELLOW, BLACK), (BLUE, CREAM), (CREAM, RED))):
        box(i * 512, 384, 512, 128, a)
        for k in range(3):
            x = i * 512 + 90 + 135 * k
            d.polygon([(x * K, 384 * K), ((x + 50) * K, 384 * K), ((x + 95) * K, 448 * K), ((x + 50) * K, 512 * K), (x * K, 512 * K), ((x + 45) * K, 448 * K)], fill=b)
    # arrow board 512 x 256, at 0, 512
    box(0, 512, 512, 256, YELLOW)
    for i in range(3):
        x = 60 + 145 * i
        d.polygon([(p * K, q * K) for p, q in ((x, 546), (x + 55, 546), (x + 125, 640), (x + 55, 734), (x, 734), (x + 70, 640))], fill=BLACK)
    # marshal post board 512 x 128, at 512, 512; below it plain canvas for roofs and backs
    box(512, 512, 512, 128, (206, 92, 26))
    text(768, 578, "STRECKENPOSTEN", 60, CREAM, 460)
    box(512, 640, 512, 128, (150, 142, 120))
    box(1024, 512, 1024, 512, (196, 188, 164))
    for i in range(0, 8, 2):
        box(1024 + i * 128, 512, 128, 512, (196, 96, 38))
    a = np.asarray(im.resize((2048, 1024), Image.LANCZOS)).astype(np.float32) / 255
    # sun, dust and rain streaks; seams of the cloth
    S = (1024, 2048)
    bleach = (.5 + .5 * np.clip(noise(S, 60, 41), -1, 1))[..., None]
    a = a * (1 - .10 * bleach) + .10 * bleach * np.array([.80, .76, .66])
    dirt = ss(.5, 2.6, noise(S, 26, 42) + .7 * noise(S, 5, 43) + .8 * noise(S, (34, 3), 44))[..., None]
    a = a * (1 - .30 * dirt) + np.array([.50, .33, .22]) * .30 * dirt
    a *= (1 + .035 * noise(S, .7, 45) + .025 * noise(S, 9, 46))[..., None]
    save(a, "T_Course_Signs")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    want = sys.argv[1:] or ["land", "mound", "track", "grit", "wood", "signs"]
    if "land" in want or "track" in want:
        of, ruts = shape()
        if "land" in want:
            land(of)
        if "track" in want:
            track(ruts)
    if "mound" in want:
        mound()
    if "grit" in want:
        grit()
    if "wood" in want:
        wood()
    if "signs" in want:
        signs()
