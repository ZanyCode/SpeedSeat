"""Textures of the sea (build_level.py: water_material).

T_SeaRipA, B, C.png (tile): one wind sea (JONSWAP spectrum, 6 m/s) cut into three bands of wavelengths, so their sum is one consistent surface.
R, G = slope along U (the wind) and V, 0.5 = flat, +-full. B = 2 slope^2 / full^2: its mips hold the mean square slope, and what lies above the square
of the mean slope are waves the texture filter has averaged away: roughness. A of the first: whitecaps, 1 on the sharpest crests, with trails that thin
out behind them (a threshold decides how many break); A of the others = height.
T_ReefBed.png (1024, tile 90 m): the sea floor seen from above. R = coral heads (threshold = how many), G = light and shade, B = seagrass, A = kind.
breakers.json: where swell breaks (lines along beaches and reef), for Tools/build_breakers.py
T_SeaFoam.png (512, tiles): lace of foam.
T_SeaBed.png (2048, uncompressed, because BC7 cannot hold four unrelated channels: squares of 10 m; the island square like T_WaterDepth): R = distance to the shore (0 .. 1 = -16 m on land .. 112 m at sea),
G = coral and seagrass on the sea floor, B = distance to the edge of the reef (0 .. 1 = -80 m outside .. 80 m inside),
A = 0.5 .. 1 swamp water of the mangroves, 0.5 .. 0 strength of the surf on reef and beaches (only where the swell arrives and faces the edge).
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
TX = os.path.join(HERE, "out", "textures")
#        name       size  tile m  longest, shortest wave m   rms slope   full   crowding of the crests
BANDS = (("T_SeaRipA", 1024, 140.0, 46.0, 1.1, 0.095, 0.45, 0.9),
         ("T_SeaRipB", 1024, 23.0, 4.6, 0.13, 0.115, 0.60, 0.7),
         ("T_SeaRipC", 1024, 4.0, 0.8, 0.02, 0.110, 0.60, 0.5))



def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def band(name, n, tile, long_, short, rms, full, crowd, seed):
    rng = np.random.default_rng(seed)
    k1 = np.fft.fftfreq(n, 1.0 / n) * 2 * np.pi / tile
    kx, ky = np.meshgrid(k1, k1)
    k = np.hypot(kx, ky); k[0, 0] = 1
    kp = 2 * np.pi / 34.0                                                   # peak of a sea of 6 m/s
    ca = np.clip(kx / k, -1, 1)
    # JONSWAP in wavenumber: k^-4 power per area, peak enhancement 2.2
    w, wp = np.sqrt(9.81 * k), np.sqrt(9.81 * kp)
    sig = np.where(w < wp, 0.07, 0.09)
    S = k ** -4.0 * np.exp(-1.25 * (kp / k) ** 2) * 2.2 ** np.exp(-((w - wp) ** 2) / (2 * sig ** 2 * wp ** 2))
    p = np.clip(9.0 * (k / kp) ** -0.55, 1.2, 9.0)                           # long waves run one way, short ones spread
    D = np.abs((1 + ca) / 2) ** p
    lam = 2 * np.pi / k
    win = ss(long_ * 1.15, long_ * 0.85, lam) * ss(short * 0.8, short * 1.2, lam)
    amp = np.sqrt(S * D) * win; amp[0, 0] = 0
    f = np.fft.fft2(rng.standard_normal((n, n))) * amp
    re = lambda g: np.real(np.fft.ifft2(g))                                 # noqa: E731
    s = np.sqrt((re(1j * kx * f) ** 2 + re(1j * ky * f) ** 2).mean())
    f = f / s * rms
    h, dx, dy = re(f), re(1j * kx / k * f), re(1j * ky / k * f)
    px = tile / n
    j, i = np.meshgrid(np.arange(n), np.arange(n))
    u = v = np.zeros((n, n))
    for _ in range(14):
        at = [i - v / px, j - u / px]
        u, v = -crowd * nd.map_coordinates(dx, at, order=1, mode="grid-wrap"), -crowd * nd.map_coordinates(dy, at, order=1, mode="grid-wrap")
    hh = nd.map_coordinates(h, [i - v / px, j - u / px], order=3, mode="grid-wrap")
    sx, sy = (np.roll(hh, -1, 1) - np.roll(hh, 1, 1)) / (2 * px), (np.roll(hh, -1, 0) - np.roll(hh, 1, 0)) / (2 * px)
    a = whitecaps(hh, px, rng) if name.endswith("A") else 0.5 + hh / (2 * np.abs(hh).max())
    sx -= sx.mean(); sy -= sy.mean()
    m2 = (sx ** 2 + sy ** 2) / (2 * full ** 2)
    print(f"{name}: rms slope {np.sqrt((sx ** 2 + sy ** 2).mean()):.3f}, max {max(np.abs(sx).max(), np.abs(sy).max()):.2f} of {full}, height +-{np.abs(hh).max():.2f} m, mean B {m2.mean():.4f}")
    o = np.dstack([0.5 + sx / full / 2, 0.5 + sy / full / 2, np.clip(m2 * 4, 0, 1), a])          # B holds 4x: the values are small
    # noise of half a step hides the 256 levels in the long smooth waves
    o[..., :3] += (rng.random((n, n, 3)) - 0.5) / 255
    Image.fromarray((np.clip(o, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(TX, name + ".png"))
    return hh


def whitecaps(h, px, rng):
    """how early a crest breaks (0 .. 1, evenly spread over the upper half) and the foam it leaves behind on its way along +U"""
    g = lambda q, *r: nd.gaussian_filter(q, [v / px for v in r], mode="wrap")          # noqa: E731
    big = g(h, 0.8, 0.8)
    sharp = -(np.roll(big, 1, 1) + np.roll(big, -1, 1) - 2 * big)
    v = big / big.std() * 0.65 + sharp / sharp.std() * 0.55
    patch = g(rng.standard_normal(h.shape), 6.0, 10.0); v = v + 0.55 * patch / patch.std()
    c = ss(1.6, 3.6, v)
    n = h.shape[0]
    tear = g(rng.standard_normal(h.shape), 0.9, 0.22); tear = 0.5 + 0.5 * np.clip(tear / tear.std() / 1.6, -1, 1)
    o = c.copy()
    for _ in range(2):                                          # twice round, so that the tile closes
        for i in range(n - 2, -n - 1, -1):
            o[:, i % n] = np.maximum(c[:, i % n], o[:, (i + 1) % n] * (1 - px / (2.0 + 5.0 * tear[:, i % n])))
    # no straight edges: torn by noise, thinner towards the end of the trail
    j, i = np.meshgrid(np.arange(n), np.arange(n))
    a, b, f = (g(rng.standard_normal(h.shape), r, r) for r in (1.6, 1.6, 0.45))
    a, b, f = (q / q.std() for q in (a, b, f))
    f2 = g(rng.standard_normal(h.shape), 0.2, 0.2); f = f + 0.6 * f2 / f2.std()
    o = nd.map_coordinates(o, [i + (0.75 * a + 0.12 * f) / px, j + (0.9 * b + 0.25 * f) / px], order=1, mode="grid-wrap")
    return np.clip(g(o * np.clip(0.80 + 0.26 * f - 0.30 * (1 - o), 0, 1.3), 0.08, 0.08), 0, 1)


def reef_bed(n=1024, tile=90.0, seed=23):
    rng = np.random.default_rng(seed)
    px = tile / n
    g = lambda r: (lambda q: q / q.std())(nd.gaussian_filter(rng.standard_normal((n, n)), r / px, mode="wrap"))      # noqa: E731
    j, i = np.meshgrid(np.arange(n) * px, np.arange(n) * px)
    wx, wy = g(1.2) * 0.35 + g(0.35) * 0.12, g(1.2) * 0.35 + g(0.35) * 0.12
    top, kind, order = np.zeros((n, n)), np.full((n, n), 0.5), np.zeros((n, n))
    group = g(7.0)
    # heads of 0.5 to 5 m, small ones much more often; each has its place in the order of appearance: the groups come first
    for r in np.sort(0.45 * (1 - rng.random(1500) * 0.985) ** -0.55)[::-1]:
        x, y = rng.uniform(0, tile, 2)
        rank = np.clip(0.5 + 0.27 * group[int(y / px) % n, int(x / px) % n] + rng.uniform(-0.22, 0.22), 0.04, 1.0)
        m = int(min(r * 1.9, tile / 2 - 1) / px) + 2
        ii, jj = (int(y / px) + np.arange(-m, m + 1)) % n, (int(x / px) + np.arange(-m, m + 1)) % n
        s_ = np.ix_(ii, jj)
        dx = (j[s_] + wx[s_] * min(r, 1.6) - x + tile / 2) % tile - tile / 2
        dy = (i[s_] + wy[s_] * min(r, 1.6) - y + tile / 2) % tile - tile / 2
        t, q = rng.uniform(0, 3.14), rng.uniform(0.6, 1.0)
        d = np.hypot(dx * np.cos(t) + dy * np.sin(t), (dy * np.cos(t) - dx * np.sin(t)) / q) / r
        dome = np.clip(1 - d * d, 0, 1) ** 0.5
        win = dome * rank > order[s_]
        order[s_] = np.where(win, dome * rank, order[s_]); top[s_] = np.where(win, dome * min(r, 2.5) ** 0.5, top[s_]); kind[s_] = np.where(win & (dome > 0), rng.random(), kind[s_])
    hgt = top + 0.10 * g(0.18) * (top > 0) + 0.06 * g(0.45)
    light = nd.gaussian_filter(hgt, 1.0, mode="wrap")
    sh = (np.roll(light, -2, 1) - np.roll(light, 2, 1) + np.roll(light, -2, 0) - np.roll(light, 2, 0)) / (4 * px)
    G = np.clip(0.5 + 0.20 * sh + 0.07 * g(0.12) * (top > 0.05) + 0.05 * g(2.5), 0, 1)
    blow = g(4.0) * 0.6 + g(1.3) * 0.45 + g(0.3) * 0.25          # seagrass: meadow with bare hollows
    B = np.argsort(np.argsort(blow.ravel())).reshape(n, n) / n ** 2
    out_ = np.dstack([np.clip(nd.gaussian_filter(order, 0.6, mode="wrap"), 0, 1), G, B, nd.gaussian_filter(kind, 1.0, mode="wrap")])
    Image.fromarray((out_ * 255 + 0.5).astype(np.uint8)).save(os.path.join(TX, "T_ReefBed.png"))


def foam(n=512, seed=9):
    """T_SeaFoam.png: lace of foam (tiles). R = height of the lace, so a threshold makes it dense or torn; G = soft bubbles"""
    rng = np.random.default_rng(seed)
    o, w = np.zeros((n, n)), 0
    j, i = np.meshgrid(np.arange(n), np.arange(n))
    warp = [nd.gaussian_filter(rng.standard_normal((n, n)), 14, mode="wrap") for _ in range(2)]
    wx, wy = (9 * q / q.std() for q in warp)
    for pts, a in ((26, 1.0), (110, 0.7), (420, 0.45)):
        c = rng.uniform(0, n, (pts, 2))
        best = np.full((2, n, n), 1e9)
        for x, y in c:
            dx, dy = (j + wx - x + n / 2) % n - n / 2, (i + wy - y + n / 2) % n - n / 2
            d = np.hypot(dx, dy)
            best[1] = np.minimum(best[1], np.maximum(best[0], d))
            best[0] = np.minimum(best[0], d)
        e = (best[1] - best[0]) / (n / np.sqrt(pts))           # 0 on the walls between two cells
        o += a * np.exp(-(e / 0.10) ** 1.2)
        w += a
    soft = nd.gaussian_filter(rng.standard_normal((n, n)), 20, mode="wrap")
    fine = nd.gaussian_filter(rng.standard_normal((n, n)), 1.2, mode="wrap")
    o = o / w * (1 + 0.35 * soft / soft.std()) + 0.05 * fine / fine.std()
    r = np.argsort(np.argsort(o.ravel())).reshape(n, n) / n ** 2          # evenly spread values: threshold = share covered
    g = nd.gaussian_filter(r, 5, mode="wrap")
    Image.fromarray((np.dstack([r, (g - g.min()) / (g.max() - g.min()), r]) * 255).astype(np.uint8)).save(os.path.join(TX, "T_SeaFoam.png"))


def noise(n, cell_px, seed, octaves=3):
    rng = np.random.default_rng(seed)
    o, a = np.zeros((n, n)), 1.0
    for k in range(octaves):
        g = nd.gaussian_filter(rng.standard_normal((n // 4 + 1, n // 4 + 1)), max(cell_px / 4 / 2 ** k * 0.5, 0.5))
        g = nd.zoom((g - g.mean()) / g.std(), n / g.shape[0], order=3)[:n, :n]
        o[:g.shape[0], :g.shape[1]] += a * g
        a *= 0.55
    return o / o.std()


SWELL = 68.0          # the main swell runs this way (degrees, as WAVES and SWELLS in build_level.py)


def swell_energy(h, sp):
    """1 = open sea, 0 = no swell arrives: marches along the swell, land stops it, shallow water wears it down, from the sides it closes in again"""
    r = nd.rotate(h, SWELL - 90, reshape=True, order=1, cval=-50)[::2, ::2]                  # now the swell runs along +rows
    e, o = np.ones(r.shape[1], np.float32), np.empty_like(r)
    for i in range(r.shape[0]):
        e = nd.gaussian_filter1d(e, 0.9, mode="nearest") * np.where(r[i] > -0.4, 0.0, np.exp(-2 * sp / np.interp(-r[i], [0.4, 1.5, 4, 7, 9], [12, 45, 160, 900, 1e6])))
        o[i] = e
    o = nd.rotate(np.repeat(np.repeat(o, 2, 0), 2, 1), 90 - SWELL, reshape=False, order=1, cval=1)
    a = [(o.shape[k] - h.shape[k]) // 2 for k in (0, 1)]
    return nd.gaussian_filter(o[a[0]:a[0] + h.shape[0], a[1]:a[1] + h.shape[1]], 2)


def lines(d, dr, surf, sp, n, centre=(0, 0), file="breakers.json"):
    """breakers.json: chunks of lines (metres, direction in which the swell runs) at 14 m from the beach and on the edge of the reef, where there is surf"""
    import contourpy
    res = []
    for kind, f, level, step, size, least in ((0, nd.gaussian_filter(d, 5), 14.0, 1.6, 90, 0.10), (1, nd.gaussian_filter(dr, 12), 0.0, 4.5, 46, 0.06)):
        gy, gx = np.gradient(nd.gaussian_filter(f, 6 if kind == 0 else 14))
        if kind == 0:
            gx, gy = -gx, -gy                                # towards the beach / over the reef into the lagoon
        near = nd.maximum_filter(surf, 9 if kind == 0 else 25)
        for ln in contourpy.contour_generator(z=f, name="serial").lines(level):
            if len(ln) < 20:
                continue
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(ln, axis=0).T))] * sp
            if s[-1] < 60:
                continue
            q = np.arange(0, s[-1], step)
            x, y = np.interp(q, s, ln[:, 0]), np.interp(q, s, ln[:, 1])
            at = [y, x]
            vx, vy, e = (nd.map_coordinates(a, at, order=1) for a in (gx, gy, near))
            k = nd.gaussian_filter1d(np.c_[vx, vy] / np.maximum(np.hypot(vx, vy), 1e-6)[:, None], 6 if kind == 0 else 8, axis=0, mode="nearest")
            k /= np.maximum(np.hypot(*k.T), 1e-6)[:, None]
            on = nd.binary_dilation(e > least, iterations=6)
            for i in range(0, len(q) - 1, size):
                j = np.arange(i, min(i + size + 1, len(q)))
                if len(j) > 3 and on[j].any() and e[j].mean() > least:
                    lo, hi = np.flatnonzero(on[j])[[0, -1]]
                    j = j[lo:hi + 1]
                    if len(j) > 3:
                        o = -(n - 1) * sp / 2
                        res.append({"kind": kind, "p": np.round(np.c_[x[j] * sp + o + centre[0], y[j] * sp + o + centre[1], k[j]], 3).tolist()})
    os.makedirs(os.path.join(HERE, "out", "sea"), exist_ok=True)
    json.dump(res, open(os.path.join(HERE, "out", "sea", file), "w"))
    for k in (0, 1):
        c = [r for r in res if r["kind"] == k]
        print(f"breakers {('beach', 'reef')[k]}: {len(c)} chunks, {sum(len(r['p']) for r in c) * (1.6, 4.5)[k] / 1000:.1f} km")


def sea(fort=False):
    """fort: the maps of the military island (T_FortSea, T_FortDepth, 1024 over its own square, the same 5 m per point; breakers_fort.json)"""
    meta = json.load(open(os.path.join(HERE, "out", "fort_meta.json" if fort else "island_meta.json"), encoding="utf-8"))
    n, sp = meta["size"], meta["spacing_m"]
    h = (np.fromfile(os.path.join(HERE, "out", "fort_height.r16" if fort else "island_height.r16"), "<u2").reshape(n, n).astype(np.float32) - 32768) * meta["z_scale"] / 128 / 100
    land = h > 0
    # exact shoreline between the grid points: distance to the grid contour, corrected by the height over the slope near it
    d = np.where(land, -nd.distance_transform_edt(land), nd.distance_transform_edt(~land)) * sp
    gy, gx = np.gradient(nd.gaussian_filter(h, 0.7), sp)
    near = -h / np.maximum(np.hypot(gx, gy), 0.015)
    w = ss(12.0, 3.0, np.abs(d)) * ss(14.0, 6.0, np.abs(near))
    d = nd.gaussian_filter(d * (1 - w) + near * w, 0.8)
    # narrow channels and ponds (no water further than 20 m from land within 28 m) get no surf: they count as far from the shore
    r = int(28 / sp)
    closed = 1 - ss(13, 21, nd.maximum_filter(d, 2 * r + 1))
    d0, d = d, d + 60 * nd.gaussian_filter(closed, 2)
    depth = -h
    lab, cnt = nd.label(land)
    size = nd.sum(land, lab, range(1, cnt + 1))
    main = lab == int(np.argmax(size)) + 1
    dmain = nd.distance_transform_edt(~main) * sp
    # the reef: where the flat lagoon or cay floor breaks off into the deep. Distance to the 6 m line, on both sides
    flat = depth < 6.0
    dr = np.where(flat, nd.distance_transform_edt(flat), -nd.distance_transform_edt(~flat)) * sp      # + = inside
    dshore = nd.distance_transform_edt(~land) * sp
    far = ss(90, 220, dshore)                     # only real reefs, not the steep coasts
    cay = ss(500, 700, dmain) * ss(25, 70, dshore)
    where = np.maximum(far, cay)
    crest = ss(-75, -10, dr) * ss(120, 45, dr) * where
    # spurs and grooves: coral ridges run outwards across the crest, with sand channels between them
    a = np.arctan2(*np.gradient(nd.gaussian_filter(dr, 10)))
    ii, jj = np.mgrid[0:n, 0:n]
    along = nd.gaussian_filter(noise(n, 14, 1, 2), (0, 0))
    n1, n2, n3 = noise(n, 26, 2), noise(n, 10, 3, 3), noise(n, 90, 4)
    heads = ss(-0.45, 0.65, n1 * 0.45 + n2 * 0.75 + 0.3 * along)
    coral = crest * (0.18 + 0.82 * heads)
    # patch reefs in the lagoon: scattered round heads, in groups
    patch = ss(1.25, 1.75, n1 * 0.7 + n2 * 0.55 + n3 * 0.45) * ss(1.2, 2.2, depth) * ss(9, 6, depth) * ss(45, 120, dshore)
    # seagrass: larger soft meadows, paler
    n4 = noise(n, 200, 11, 3)
    grass = ss(0.35, 1.7, n3 * 0.75 + 0.30 * n2 + 0.45 * n4) * ss(1.0, 1.8, depth) * ss(12, 7, depth) * ss(35, 110, dshore) * 0.45
    loose = 0.60 * ss(0.7, 2.2, n1 * 0.55 + n4 * 0.7) * ss(1.2, 2.2, depth) * ss(9, 6, depth) * ss(45, 120, dshore)      # single heads round the patch reefs
    patch = np.maximum(patch, np.where(loose > 0.5, loose, 0))
    floor = nd.gaussian_filter(np.clip(np.maximum.reduce([coral, patch, grass]), 0, 1), 1.3)       # no edge steeper than two pixels: steps would show
    dr = nd.gaussian_filter(dr, 12)
    lean = np.hypot(*np.gradient(dr, sp))                      # 1 along a clear edge, 0 on small humps, where the lines would close to rings
    e = swell_energy(h, sp)
    tx, ty = np.cos(np.radians(SWELL)), np.sin(np.radians(SWELL))
    gy, gx = np.gradient(dr, sp)
    face = ss(0.05, 0.60, (gx * tx + gy * ty) / np.maximum(np.hypot(gx, gy), 1e-3)) * ss(0.35, 0.75, np.hypot(gx, gy))   # the edge must face the swell; no rings around the middle of a coral head
    big = nd.gaussian_filter(np.where(dr > 0, 1.0, 0.0), 30)                               # humps of less than about 60 m break no waves
    surf = where * ss(-2.2, -0.6, noise(n, 70, 7, 2)) * nd.gaussian_filter(ss(0.45, 0.85, nd.minimum_filter(lean, 9)), 3) * face * ss(0.15, 0.6, e) * ss(0.22, 0.38, big)
    gy, gx = np.gradient(nd.gaussian_filter(d0, 6), sp)
    onto = ss(-0.35, 0.55, -(gx * tx + gy * ty) / np.maximum(np.hypot(gx, gy), 1e-3))      # beaches: waves bend, so also at an angle
    beach = nd.gaussian_filter(onto * (0.35 + 0.65 * ss(0.05, 0.5, nd.maximum_filter(e, 25))), 4) * ss(60, 40, d)
    surf = np.maximum(surf, beach)
    sw = np.zeros((n, n), np.float32) if fort else np.asarray(Image.open(os.path.join(TX, "T_SwampWater.png")).convert("L").resize((n, n), Image.BICUBIC), np.float32) / 255
    sw = np.clip((sw - 0.55) / 0.35, 0, 1); sw = sw * sw * (3 - 2 * sw)       # half values lie along sandy beaches: a mud band at the village
    sw = sw * ss(60, 25, dmain) * ss(55, 12, np.where(main, 0, dshore))
    print(f"coral {float((floor > .5).sum()) * sp * sp / 1e6:.2f} km2, reef edge {float(((surf > .3) & (np.abs(dr) < 20)).sum()) * sp * sp / 1e6:.2f} km2")
    lines(d, dr, surf * (sw < 0.01), sp, n, *((meta["centre"][:2], "breakers_fort.json") if fort else ()))
    m = np.dstack([np.clip((d + 16) / 128, 0, 1), floor, np.clip(dr / 160 + 0.5, 0, 1), 0.5 + 0.5 * sw - 0.5 * np.clip(surf, 0, 1) * (sw < 0.01)])
    m[:8], m[-8:], m[:, :8], m[:, -8:] = [(1, 0, 0, 0.5)] * 4
    im = [Image.fromarray((m[..., k] * 255 + 0.5).astype(np.uint8)).resize((1024 if fort else 2048,) * 2, Image.BICUBIC) for k in range(4)]
    Image.merge("RGBA", im).save(os.path.join(TX, "T_FortSea.png" if fort else "T_SeaBed.png"))
    if fort:          # as T_WaterDepth: square root of depth / 30 m
        # the submarine pen lies still: the swell dies where the map says less than 1 m (the colour comes from the real depth)
        ax = np.arange(n) * sp
        ax, ay = ax[None, :] + meta["landscape_location_cm"][0] / 100 - meta["centre"][0], ax[:, None] + meta["landscape_location_cm"][1] / 100 - meta["centre"][1]          # rows = y
        away = np.hypot(np.clip(np.maximum(500 - ax, ax - 604), 0, None), np.clip(np.maximum(-347 - ay, ay + 313), 0, None))
        k = np.clip(away / 25, 0, 1)
        depth = np.where(away < 25, np.minimum(depth, 0.8 + (np.maximum(depth, 0.8) - 0.8) * k * k * (3 - 2 * k)), depth)
        q = np.sqrt(np.clip(depth, 0, 30) / 30)
        q[:8], q[-8:], q[:, :8], q[:, -8:] = [1] * 4
        Image.fromarray((q * 255 + 0.5).astype(np.uint8)).resize((1024, 1024), Image.BILINEAR).save(os.path.join(TX, "T_FortDepth.png"))


if __name__ == "__main__":
    if "fort" in sys.argv:
        sea(True)
        raise SystemExit
    if "sea" not in sys.argv:
        for q, b in enumerate(BANDS):
            band(*b, seed=61 + q)
        foam()
        reef_bed()
    if "waves" not in sys.argv:
        sea()
