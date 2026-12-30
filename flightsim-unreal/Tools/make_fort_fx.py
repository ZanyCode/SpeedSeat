"""Atlas of the smoke, dust, spray and lamps of Isla Tormenta: Tools/out/fort_fx/T_FortFxA.png and T_FortFxB.png, 2048 x 1024, 8 x 4 cells.

    python Tools/make_fort_fx.py            (after Tools/sim_fort_fx.py for puff1, puff2)

Every cell is a volume seen from the front, with the light that falls through it from six sides (right, above, front | left, below, back), so
the game lights it with one cheap formula for any sun and any angle, on every graphics setting:
    A: R = lit from the right, G = from above, B = from the viewer's side, A = opacity
    B: R = lit from the left,  G = from below, B = from behind,            A = heat (fire, lamps)
Cells: 0-7 and 8-15 two smoke puffs that dissolve, 16-23 fire (loop), 24/25 spray rising / falling, 26 foam from above, 27 sparks,
28 soft ball and glow, 29 light cone (lamp at the lower edge), 30 pool of light on the ground, 31 lamp with glare
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.join(HERE, "..", "Saved", "Overhaul", "fort_effects", "sim")
OUT = os.path.join(HERE, "out", "fort_fx")
os.makedirs(OUT, exist_ok=True)
N = 256
A = np.zeros((1024, 2048, 4), np.float32)
B = np.zeros((1024, 2048, 4), np.float32)


def load(kind, frame):
    z = np.load(os.path.join(SIM, kind, f"{frame:03d}.npz"))
    return z["density"].astype(np.float32), z["flame"].astype(np.float32)


def window(v, cx, half, z0):
    """cube of the field as [z up][y away][x right]: centre cx (x, y), half width, lower edge z0, in voxels"""
    n = int(round(half * 2))
    r = np.zeros((n, n, n), np.float32)
    lo = [int(round(z0)), int(round(cx[1] - half)), int(round(cx[0] - half))]
    s = [slice(max(a, 0), min(a + n, v.shape[i])) for i, a in enumerate(lo)]
    t = [slice(q.start - a, q.stop - a) for q, a in zip(s, lo)]
    r[tuple(t)] = v[tuple(s)]
    return r


def volume(d, f, thick, glow=0.0):
    """d, f: cubes; thick: optical depth of density 1 over the whole width. Returns two N x N x 4 pictures (premultiplied light)"""
    n = d.shape[0]
    s = d * (thick / n)
    soft = nd.gaussian_filter(s, n * 0.012)

    def light(axis, flip):
        out = 0
        for field, k, w in ((s, 1.0, 0.50), (soft, 0.42, 0.33), (soft, 0.13, 0.17)):          # light that was scattered once, often, very often
            q = np.flip(field, axis) if flip else field
            t = np.cumsum(q, axis) - q * 0.5
            out = out + w * np.exp(-k * (np.flip(t, axis) if flip else t))
        return out
    # y grows away from the viewer
    seen = np.exp(-(np.cumsum(s, 1) - s))
    w = seen * (1 - np.exp(-s))
    alpha = w.sum(1)
    pic = [np.sum(w * light(ax, fl), 1) for ax, fl in ((2, True), (0, True), (1, False), (2, False), (0, False), (1, True))]
    heat = np.sum(seen * f, 1) * glow / n if glow else np.zeros_like(alpha)
    heat = 1 - np.exp(-heat)

    def fit(p):
        p = p[::-1]           # up
        return np.asarray(Image.fromarray(p.astype(np.float32)).resize((N, N), Image.LANCZOS if n > N else Image.BICUBIC)).clip(0, 1)
    a = fit(alpha)
    return np.dstack([fit(pic[0]), fit(pic[1]), fit(pic[2]), a]), np.dstack([fit(pic[3]), fit(pic[4]), fit(pic[5]), fit(heat)])


def edge(p, bottom=False):
    """nothing touches the edge of its cell"""
    x = np.abs(np.linspace(-1, 1, N))
    fx = np.clip((1 - x) / 0.07, 0, 1)
    fy = fx.copy()
    if bottom:
        fy[N // 2:] = np.clip((1 - x[N // 2:]) / 0.02, 0, 1)
    return p * (fx[None, :] * fy[:, None])[..., None]


def put(cell, pa, pb, bottom=False):
    pa, pb = edge(pa, bottom), edge(pb, bottom)
    y, x = cell // 8 * N, cell % 8 * N
    A[y:y + N, x:x + N], B[y:y + N, x:x + N] = pa, pb


def bounds(kind, frame, level=0.04):
    d, _ = load(kind, frame)
    q = np.argwhere(d > level)
    return q.min(0), q.max(0), d.shape


def puffs():
    for row, kind in ((0, "puff1"), (8, "puff2")):
        for c in range(8):
            fr = int(round(9 + 17 * (c / 7)))
            d, f = load(kind, fr)
            q = np.argwhere(d > 0.05)
            m, r = (q.min(0) + q.max(0)) / 2, (q.max(0) - q.min(0)).max() / 2 * 1.12
            d = window(d, (m[2], m[1]), r, m[0] - r)
            g = np.linspace(-1, 1, len(d), dtype=np.float32) ** 2
            q = np.sqrt(g[:, None, None] + g[None, :, None] + g[None, None, :])
            d *= np.clip((1.02 - q) / 0.34, 0, 1) ** 1.5          # never the corners of the box it was simulated in
            pa, pb = volume(d, f, 13 - 8 * c / 7)
            x = np.linspace(-1, 1, N)
            rim = np.clip((0.98 - np.hypot(x[:, None], x[None])) / 0.55, 0, 1)
            rim = (rim * rim * (3 - 2 * rim))[..., None]            # thin at the rim: many of them one over the other must not show their outlines
            put(row + c, pa * rim, pb * rim)
            print(kind, c, fr, r, flush=True)


def fire():
    """one tongue of flame that licks upwards, 8 pictures in a loop: a tapering body, pushed and torn by noise that climbs through it"""
    r = np.random.default_rng(77)
    y, x = np.mgrid[0:1:N * 1j, -1:1:N * 1j]      # y = 0 at the foot

    def noise(nx, ny):
        """tiles in y with period 1, smooth"""
        g = r.uniform(-1, 1, (ny, nx + 3))
        def at(px, py):
            u, v = (px + 1) / 2 * nx, (py % 1.0) * ny
            i, j = np.floor(u).astype(int).clip(0, nx + 1), np.floor(v).astype(int) % ny
            fu, fv = u - np.floor(u), v - np.floor(v)
            fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
            q = lambda a, b: g[b % ny, a.clip(0, nx + 2)]      # noqa: E731
            return (q(i, j) * (1 - fu) + q(i + 1, j) * fu) * (1 - fv) + (q(i, j + 1) * (1 - fu) + q(i + 1, j + 1) * fu) * fv
        return at
    n1, n2, n3, n4 = noise(2, 3), noise(4, 5), noise(7, 9), noise(14, 17)
    for c in range(8):
        t = c / 8
        bend = n1(x * 0.5, y * 0.8 - t) * 0.34 * y ** 0.9 + n2(x, y - t) * 0.15 * y ** 0.7
        q = x + bend
        tear = 0.5 + 0.5 * (0.5 * n2(q, y * 1.1 - t + 0.3) + 0.35 * n3(q, y - 2 * t) + 0.2 * n4(q, y - 2 * t))
        wide = 0.60 * np.clip(y / 0.16, 0, 1) ** 0.5 * np.clip(1 - y, 0, 1) ** 0.85 * (0.75 + 0.5 * tear)
        body = np.clip(1 - np.abs(q) / np.maximum(wide, 1e-3), 0, 1)
        hot = body ** 0.8 * (1.15 - 0.5 * y) - np.clip(y - 0.18, 0, 1) * (1 - tear) * 1.9      # torn into tips the higher
        hot = np.clip(hot, 0, 1)
        hot = hot * hot * (3 - 2 * hot) * np.clip((1 - y) * 6, 0, 1) * np.clip((y - 0.05 * q * q * 4) / 0.13, 0, 1)
        hot = nd.gaussian_filter(hot, 0.8)[::-1]
        soot = np.clip(hot * 0.35, 0, 1)
        put(16 + c, np.dstack([soot * 0.5, soot * 0.5, soot * 0.5, soot]), np.dstack([soot * 0.5, soot * 0.5, soot * 0.5, np.clip(hot, 0, 1)]), bottom=True)
    print("fire", flush=True)


def spray(cell, seed, t, up, side, drops, mist, thick, g=9.81, heat=0.0, soft=0.7, clods=0, drag=0.35, jets=420):
    """matter thrown up from the lower edge: hundreds of thin jets that tear into drops, seen t seconds later"""
    r = np.random.default_rng(seed)
    n = 256
    a, tilt = r.uniform(0, 2 * np.pi, jets), np.abs(r.normal(0, side, jets))
    sp = up * (0.30 + 0.70 * r.uniform(0, 1, jets) ** 0.8) * (1 - 0.55 * np.minimum(tilt / (side * 2.4), 1))      # the middle flies highest
    big = r.lognormal(0, 0.9, jets)
    j = r.choice(jets, drops, p=big / big.sum())
    late = r.uniform(0.02, 1, drops) ** 0.55          # along the jet: the first drops are the fastest
    s = sp[j] * late * r.normal(1, 0.03, drops)
    aa, tt = a[j] + r.normal(0, 0.05, drops), tilt[j] + r.normal(0, 0.012, drops) * (1 + 2 * late)
    k = (1 - np.exp(-drag * t)) / drag
    x, y = np.cos(aa) * np.sin(tt) * s * k + r.normal(0, 0.05, drops), np.sin(aa) * np.sin(tt) * s * k + r.normal(0, 0.05, drops)
    z = np.cos(tt) * s * k - g / drag * (t - k)
    ok = z > 0
    p = np.stack([z[ok], y[ok], x[ok]], 1)
    p = p / 13.0 * n * 0.95 + [2, n / 2, n / 2]       # the cell is 13 m wide
    p = p[(p > 1).all(1) & (p < n - 2).all(1)]
    v = np.zeros((n, n, n), np.float32)
    np.add.at(v, tuple(p.astype(int).T), r.lognormal(0, 0.8, len(p)).astype(np.float32))
    noise = nd.zoom(nd.gaussian_filter(r.normal(0, 1, (64, 64, 64)), 1.6), 4, order=1)
    noise = np.clip(0.6 + noise / noise.std() * 0.55, 0, 2.2)
    v = nd.gaussian_filter(v, soft) * 2.2 + nd.gaussian_filter(v, 2.2) * mist * 0.5 + nd.gaussian_filter(v, 6) * mist * noise
    for _ in range(clods):
        q = p[r.integers(0, len(p))].astype(int)
        w = r.integers(1, 3)
        v[max(q[0] - w, 0):q[0] + w, max(q[1] - w, 0):q[1] + w, max(q[2] - w, 0):q[2] + r.integers(1, 4)] += 3
    put(cell, *volume(np.minimum(v, 4), v * 0, thick, 0), bottom=True)


def single():
    spray(24, 4, 0.55, 15.0, 0.42, 300000, 1.2, 30)
    spray(25, 9, 1.25, 14.0, 0.52, 300000, 3.0, 15)
    y, x = np.mgrid[1:-1:N * 1j, -1:1:N * 1j]
    rr = np.hypot(x, y)
    zero = np.zeros((N, N))
    r = np.random.default_rng(21)

    def cells(k):
        """distance to the second nearest minus nearest of k random points: the lace of foam"""
        p = r.uniform(-1.1, 1.1, (k, 2))
        d = np.sort(np.hypot(x[..., None] - p[:, 0], y[..., None] - p[:, 1]), -1)[..., :2]
        return (d[..., 1] - d[..., 0]) * np.sqrt(k)
    warp = nd.gaussian_filter(r.normal(0, 1, (N, N)), 14)
    warp /= warp.std()
    lace = np.clip(1 - cells(90) * 2.2, 0, 1) * 0.75 + np.clip(1 - cells(420) * 1.9, 0, 1) * 0.5
    foam = np.clip(lace + np.clip(warp * 0.35 + 0.12, 0, 1), 0, 1) * np.clip((0.84 + warp * 0.12 - rr) * 1.8, 0, 1)
    foam = nd.gaussian_filter(foam, 0.6)
    put(26, np.dstack([foam * 0.5, foam * 0.5, foam * 0.95, foam]), np.dstack([foam * 0.5, foam * 0.5, foam * 0.3, zero]))
    # sparks: short bright strokes that fly outwards and drop
    r = np.random.default_rng(7)
    big = np.zeros((N * 4, N * 4), np.float32)
    for _ in range(90):
        a, q, ln, b, wd = r.uniform(0, 2 * np.pi), r.uniform(0.05, 0.9), r.uniform(0.04, 0.16), r.uniform(0.35, 1), r.uniform(0.7, 2.0)
        for t in np.linspace(0, 1, 60):
            d = q - ln * t
            px, py = (np.cos(a) * d + 1) * N * 2, (np.sin(a) * d + 0.45 * d * d + 0.8) * N * 2
            h = max(wd * (1 - 0.8 * t), 0.5)
            w = (slice(int(max(py - h, 0)), int(py + h) + 1), slice(int(max(px - h, 0)), int(px + h) + 1))
            if big[w].size:
                big[w] = np.maximum(big[w], b * (1 - 0.75 * t))
    sp = np.asarray(Image.fromarray(big).resize((N, N), Image.BOX))
    put(27, np.dstack([zero] * 4), np.dstack([zero, zero, zero, np.clip(sp * 1.6 + nd.gaussian_filter(sp, 2) * 0.8, 0, 1)]))
    ball = np.clip(1 - rr, 0, 1) ** 2 * (3 - 2 * np.clip(1 - rr, 0, 1))
    glow = np.clip((1 / (1 + 40 * rr * rr) - 1 / 41) * 41 / 40, 0, 1) * np.clip((1 - rr) * 3, 0, 1)
    nx, nz = x * 0.45, y * 0.45
    put(28, np.dstack([ball * (0.6 + nx), ball * (0.6 + nz), ball * 0.8, ball]), np.dstack([ball * (0.6 - nx), ball * (0.6 - nz), ball * 0.45, glow]))
    # light cone: thin near its flanks, fades along the way
    v = (y + 1) / 2
    q = np.abs(x) / (0.06 + 0.92 * v)
    beam = np.clip(1 - q * q, 0, 1) ** 4.0 * (0.30 / (0.30 + v)) * np.clip((1 - v) * 2.2, 0, 1) * np.clip(v / 0.02, 0, 1)
    put(29, np.dstack([zero] * 4), np.dstack([zero, zero, zero, beam]), bottom=True)
    pool = np.clip(1 - rr * rr, 0, 1) ** 2.2 / (1 + 2.0 * rr * rr)
    put(30, np.dstack([zero] * 4), np.dstack([zero, zero, zero, pool]))
    # lamp: bulb, halo and short uneven rays
    an = np.arctan2(y, x)
    rays = sum(np.exp(-(np.abs(np.angle(np.exp(1j * (an - k)))) / 0.05) ** 1.2) * w for k, w in ((0.3, 1), (1.36, 0.7), (2.4, 0.9), (3.44, 1), (4.5, 0.7), (5.54, 0.9)))
    lamp = np.clip(np.exp(-(rr / 0.07) ** 2) + 0.035 / (0.05 + rr * rr * 2.4) * np.clip(1 - rr, 0, 1) ** 1.5 * 0.35 + rays * np.exp(-rr * 6) * 0.22, 0, 1)
    put(31, np.dstack([zero] * 4), np.dstack([zero, zero, zero, lamp * np.clip((1 - rr) * 4, 0, 1)]))


def noise(n=512):
    """T_FortNoise: billows that repeat at the edges. R = height, G/B = its slope to the right / downwards (0.5 = level), A = finer, torn wisps"""
    r = np.random.default_rng(5)
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n

    def cells(k):
        p = (np.stack(np.meshgrid(np.arange(k), np.arange(k)), -1).reshape(-1, 2) + r.uniform(0.08, 0.92, (k * k, 2))) / k
        d = np.full((n, n), 9.0)
        for a, b in p:
            u, v = np.abs(x - a), np.abs(y - b)
            d = np.minimum(d, np.hypot(np.minimum(u, 1 - u), np.minimum(v, 1 - v)))
        return np.sqrt(np.clip(1 - (d * k * 0.95) ** 2, 0, 1))          # round tops, sharp creases between them
    h = cells(4) * 0.50 + cells(8) * 0.27 + cells(16) * 0.15 + cells(32) * 0.08
    h = nd.gaussian_filter(h, 1.0, mode="wrap")
    h = (h - np.percentile(h, 1)) / (np.percentile(h, 99) - np.percentile(h, 1))
    gx, gy = (np.roll(h, -2, 1) - np.roll(h, 2, 1)) * n / 4, (np.roll(h, -2, 0) - np.roll(h, 2, 0)) * n / 4
    w = sum(nd.gaussian_filter(r.normal(0, 1, (n, n)), s, mode="wrap") * s ** 1.15 for s in (2.0, 4.0, 8.0, 16.0))
    w = 0.5 + 0.22 * w / w.std()
    q = np.dstack([h, 0.5 + gx / 24, 0.5 + gy / 24, w]).clip(0, 1)
    Image.fromarray((q * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, "T_FortNoise.png"))


def save():
    for name, p in (("A", A), ("B", B)):
        rgb, al = p[..., :3].copy(), A[..., 3:4]
        light = rgb / np.maximum(al, 1e-3)
        # light runs on beyond the smoke, so that filtering finds no dark rim
        known = al[..., 0] > 0.02
        for y in range(4):
            for x in range(8):
                s = (slice(y * N, y * N + N), slice(x * N, x * N + N))
                if known[s].any() and not known[s].all():
                    i = nd.distance_transform_edt(~known[s], return_distances=False, return_indices=True)
                    light[s] = light[s][tuple(i)]
        q = np.dstack([light.clip(0, 1), p[..., 3]])
        Image.fromarray((q * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"T_FortFx{name}.png"))
    # what it looks like with the sun from the upper left, for the eye
    L = (0.55 * B[..., 0] + 0.45 * A[..., 1] + 0.1 * A[..., 2]) * 0.85 + 0.12 * A[..., 3]
    h = B[..., 3]
    bg = np.array([0.25, 0.38, 0.55])
    im = bg * (1 - A[..., 3:4]) + L[..., None] * np.array([1, 0.97, 0.92]) * 0.8 + np.dstack([h * 1.6, h ** 2 * 1.1, h ** 4 * 0.8])
    Image.fromarray((im.clip(0, 1) ** (1 / 1.6) * 255).astype(np.uint8)).save(os.path.join(OUT, "preview.jpg"), quality=92)
    print("saved")


if sys.argv[1:] == ["noise"]:
    noise()
    sys.exit()
todo = sys.argv[1:] or ["puffs", "fire", "single"]
for name, p in (("A", A), ("B", B)):       # parts can be made again alone
    old = os.path.join(OUT, f"part{name}.npy")
    if len(todo) < 3 and os.path.exists(old):
        p[:] = np.load(old)
for t in todo:
    globals()[t]()
np.save(os.path.join(OUT, "partA.npy"), A)
np.save(os.path.join(OUT, "partB.npy"), B)
save()
