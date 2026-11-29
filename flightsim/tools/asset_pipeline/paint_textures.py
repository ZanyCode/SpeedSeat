# Paints the procedural foliage textures (RGBA PNG, colour dilated into transparent texels):
# palm frond (green + dry), banana leaf, tree-fern frond, coconut.
import sys, os, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
SS = 2  # supersampling


def dilate(rgb, alpha, iters=40):
    mask = alpha > 8
    rgb = rgb.astype(np.float32)
    for _ in range(iters):
        if mask.all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros(mask.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            m2 = np.roll(np.roll(mask, dy, 0), dx, 1)
            acc += np.roll(np.roll(rgb, dy, 0), dx, 1) * m2[..., None]
            cnt += m2
        grow = (~mask) & (cnt > 0)
        rgb[grow] = acc[grow] / cnt[grow][:, None]
        mask |= grow
    if not mask.all():
        rgb[~mask] = rgb[mask].mean(0)
    return rgb


def finish(img, path, size):
    img = img.resize(size, Image.LANCZOS)
    a = np.asarray(img).astype(np.float32)
    rgb = dilate(a[..., :3], a[..., 3])
    out = np.concatenate([rgb, a[..., 3:4]], -1).clip(0, 255).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(path)


def jitter(c, rng, amt):
    return tuple(int(max(0, min(255, v * (1 + rng.uniform(-amt, amt))))) for v in c)


def pinnate(path, size, seed, base, tip, n_leaflets, leaf_len, leaf_w, sweep, dry=0.0, rachis=(150, 140, 90),
            ragged=0.15, droop=0.0):
    """Frond seen from above: rachis along the texture's vertical centre (base at the bottom),
    leaflets on both sides sweeping towards the tip."""
    rng = random.Random(seed)
    W, H = size[0] * SS, size[1] * SS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = W / 2
    for i in range(n_leaflets):
        t = (i + 0.5) / n_leaflets  # 0 base .. 1 tip
        y = H * (1 - 0.04 - 0.93 * t)
        prof = math.sin(math.pi * min(1.0, 0.15 + t * 0.95)) ** 0.7
        for side in (-1, 1):
            if rng.random() < ragged * 0.3:
                continue
            L = leaf_len * W * 0.5 * prof * rng.uniform(0.8, 1.1)
            if L < 3:
                continue
            ang = math.radians(sweep + rng.uniform(-6, 6))  # angle from the rachis towards the tip
            dx = math.sin(ang) * side
            dy = -math.cos(ang)
            # leaflet as a tapered, slightly curved polygon
            pts_l, pts_r = [], []
            segs = 8
            w0 = leaf_w * SS * rng.uniform(0.85, 1.15) * (0.6 + 0.4 * prof)
            for s in range(segs + 1):
                u = s / segs
                px = cx + dx * L * u
                py = y + dy * L * u + droop * L * u * u * 0.12
                w = w0 * math.sin(math.pi * min(1.0, 0.08 + u)) ** 0.6 * (1 - u * 0.75)
                nx, ny = -dy, dx
                pts_l.append((px + nx * w * 0.5, py + ny * w * 0.5 * side))
                pts_r.append((px - nx * w * 0.5, py - ny * w * 0.5 * side))
            # colour: base->tip gradient, per-leaflet jitter, some dry tips
            k = rng.random()
            col = tuple(int(base[j] + (tip[j] - base[j]) * (0.3 * t + 0.4 * k)) for j in range(3))
            if rng.random() < dry:
                col = jitter((150, 120, 60), rng, 0.15)
            col = jitter(col, rng, 0.08)
            d.polygon(pts_l + pts_r[::-1], fill=col + (255,))
            # dry/brown tip: overdraw the outer part of the leaflet
            if rng.random() < ragged:
                s0 = int(segs * rng.uniform(0.7, 0.9))
                d.polygon(pts_l[s0:] + pts_r[s0:][::-1], fill=jitter((170, 145, 85), rng, 0.1) + (255,))
            # midvein highlight
            mid = [((pts_l[s][0] + pts_r[s][0]) / 2, (pts_l[s][1] + pts_r[s][1]) / 2) for s in range(segs)]
            d.line(mid, fill=tuple(min(255, int(c * 1.2)) for c in col) + (255,), width=max(1, SS // 2))
    # rachis
    for s in range(60):
        t0, t1 = s / 60, (s + 1) / 60
        w = (1 - t0 * 0.85) * 0.018 * W + SS
        d.line([(cx, H * (1 - 0.02 - 0.95 * t0)), (cx, H * (1 - 0.02 - 0.95 * t1))], fill=rachis + (255,), width=int(w))
    finish(img, path, size)


def banana(path, size, seed):
    rng = random.Random(seed)
    W, H = size[0] * SS, size[1] * SS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    a = np.zeros((H, W), np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = 1 - yy / H  # 0 base .. 1 tip
    halfw = 0.47 * W * np.clip(np.sin(np.pi * np.clip(t * 1.05, 0, 1)), 0, 1) ** 0.25
    halfw *= np.where(t > 0.92, np.clip((1 - t) / 0.08, 0, 1) ** 0.5, 1.0)
    u = (xx - W / 2) / np.maximum(halfw, 1)
    inside = (np.abs(u) < 1) & (t > 0.03)
    # tears along the lateral veins (veins go out and slightly towards the tip)
    vein_phase = (t * 38 + np.abs(u) * 1.2)
    tear = np.zeros_like(u, bool)
    for k in range(int(38 + 2)):
        if rng.random() < 0.55:
            depth = rng.uniform(0.35, 1.0)
            ph = k + 0.5
            band = np.abs(vein_phase - ph) < 0.07 * (1 + np.abs(u))
            side = (xx > W / 2) if rng.random() < 0.5 else (xx <= W / 2)
            tear |= band & (np.abs(u) > 1 - depth) & side
    inside &= ~tear
    base = np.array([70, 125, 35], np.float32)
    light = np.array([125, 165, 55], np.float32)
    k = 0.5 + 0.5 * np.sin(vein_phase * 2 * np.pi) * 0.25 + 0.35 * np.abs(u)
    col = base[None, None] * (1 - k[..., None]) + light[None, None] * k[..., None]
    # midrib
    mid = np.abs(xx - W / 2) < (0.012 * W + 2) * (1.2 - t)
    col[mid] = [190, 200, 120]
    # brown, dry edges
    edge = (np.abs(u) > 0.9) & inside
    col[edge] = col[edge] * 0.5 + np.array([140, 120, 60]) * 0.5
    noise = np.asarray(Image.effect_noise((W, H), 40).filter(ImageFilter.GaussianBlur(3))).astype(np.float32) / 128.0
    col *= (0.88 + 0.12 * noise)[..., None]
    a = (inside | mid & (t > 0.0)).astype(np.float32) * 255
    rgba = np.concatenate([col.clip(0, 255), a[..., None]], -1).astype(np.uint8)
    finish(Image.fromarray(rgba, "RGBA"), path, size)


def coconut(path, size):
    W, H = size
    rng = np.random.default_rng(3)
    n = rng.normal(0, 1, (H, W))
    img = np.zeros((H, W, 4), np.uint8)
    base = np.array([95, 100, 35])
    img[..., :3] = np.clip(base + n[..., None] * 8, 0, 255)
    img[..., 3] = 255
    Image.fromarray(img, "RGBA").save(path)


pinnate(os.path.join(OUT, "palm_frond.png"), (256, 512), 1, base=(55, 105, 25), tip=(130, 160, 55),
        n_leaflets=95, leaf_len=0.98, leaf_w=7.5, sweep=58, dry=0.04, ragged=0.25, droop=1.0)
pinnate(os.path.join(OUT, "palm_frond_dry.png"), (256, 512), 2, base=(150, 120, 60), tip=(185, 150, 85),
        n_leaflets=60, leaf_len=0.85, leaf_w=4.5, sweep=40, dry=0.3, rachis=(160, 130, 80), ragged=0.6, droop=1.8)
pinnate(os.path.join(OUT, "fern_frond.png"), (256, 512), 3, base=(40, 85, 25), tip=(95, 140, 45),
        n_leaflets=46, leaf_len=0.95, leaf_w=7.0, sweep=75, dry=0.02, rachis=(90, 70, 40), ragged=0.1, droop=0.4)
banana(os.path.join(OUT, "banana_leaf.png"), (256, 512), 4)
coconut(os.path.join(OUT, "coconut.png"), (64, 64))
print("painted")
