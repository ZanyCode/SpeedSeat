"""Shared surface textures of the village and airfield kit: two texture arrays, so that a whole building is one material.

    python Tools/make_kit_textures.py [--fetch]      # --fetch downloads the CC0 sources from Poly Haven once

Writes Tools/out/kit/K<slice>_<name>_C.png (RGB colour, A = how much the paint colour applies) and _N.png (RG normal, B roughness,
A cavity), 1024 x 1024. Content/Python/kit.py puts them into /Game/Flight/Kit/TA_Kit_C and TA_Kit_N.
Paintable surfaces are made neutral and bright, so that the colour of a part or of an instance multiplies onto them; rust, bare
wood and moss keep their own colour (A = 0). SLICES is the order in the array and is read by Tools/kitmesh.py as well.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PH = os.path.join(HERE, "..", "Downloads", "polyhaven")
OUT = os.path.join(HERE, "out", "kit")
S = 1024
# name: (Poly Haven id or None, metres covered by one tile, paintable, roughness gain)
SLICES = [("smooth", "painted_plaster_wall", 2.0, True), ("clap", "weathered_plank_siding", 2.0, True), ("plaster", "painted_plaster_wall", 3.0, True),
          ("corr", "worn_corrugated_iron", 2.0, True), ("box", "box_profile_metal_sheet", 2.0, True), ("wood", "weathered_brown_planks", 2.0, False),
          ("boards", "distressed_painted_planks", 2.0, True), ("concrete", "concrete_wall_008", 3.0, True), ("thatch", "reed_roof_04", 2.0, False),
          ("stone", "rustic_stone_wall", 2.0, False), ("block", "concrete_block_wall", 2.0, True), ("rust", "rusty_metal_02", 1.5, True),
          ("cloth", "denim_fabric_03", 0.5, True), ("signs", None, 1.0, False)]
INDEX = {s[0]: i for i, s in enumerate(SLICES)}
TILE = {s[0]: s[2] for s in SLICES}
# signs: name -> (u0, v0, u1, v1) in the "signs" slice, v up. Filled by layout() below, the same for every importer.
SIGNS = {}
_SIGN_ROWS = [  # height in px, [(name, width, text, text colour, board colour)]
    (128, [("markt", 512, "MARKT", (250, 240, 215), (30, 95, 85)), ("rum", 512, "RUM · BAR", (255, 225, 90), (150, 35, 30))]),
    (128, [("laden", 512, "KAUFLADEN", (30, 40, 70), (238, 200, 80)), ("fisch", 512, "FRISCHER FISCH", (250, 250, 245), (35, 90, 150))]),
    (128, [("platz", 1024, "FLUGPLATZ ISLA VELOCIDAD", (245, 245, 240), (28, 58, 100))]),
    (128, [("halle1", 256, "1", (40, 45, 50), None), ("halle2", 256, "2", (40, 45, 50), None), ("avgas", 512, "AVGAS 100LL", (250, 250, 250), (165, 30, 25))]),
    (128, [("schule", 512, "SCHULE", (250, 245, 230), (60, 105, 60)), ("rauch", 512, "RAUCHEN VERBOTEN", (170, 25, 20), (240, 238, 230))]),
    (128, [("rumfab", 512, "RUM DESTILLERIE", (235, 215, 170), (70, 45, 30)), ("hotel", 512, "HOTEL MIRAMAR", (250, 245, 235), (35, 120, 130))]),
    (128, [("tanke", 512, "TANKSTELLE", (250, 250, 250), (20, 110, 80)), ("post", 256, "POST", (30, 30, 30), (240, 195, 40)), ("frisor", 256, "FRISEUR", (245, 245, 245), (150, 60, 110))]),
    (128, [("reg", 256, "IV-172", (30, 40, 60), None), ("reg2", 256, "IV-SPD", (110, 20, 20), None), ("office", 512, "BÜRO · FLUGLEITUNG", (245, 245, 240), (40, 60, 85))]),
]


def layout():
    y = 0
    for h, row in _SIGN_ROWS:
        x = 0
        for name, w, *_ in row:
            SIGNS[name] = ((x + 3) / S, 1 - (y + h - 3) / S, (x + w - 3) / S, 1 - (y + 3) / S)
            x += w
        y += h


layout()


def fetch():
    import urllib.request
    ua = {"User-Agent": "speedseat-flight-asset-fetch"}
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=ua), timeout=120).read()      # noqa: E731
    for tid in sorted({s[1] for s in SLICES if s[1]} | {"concrete_floor_worn_001", "sandy_gravel", "dirt", "dry_mud_field_001", "worn_asphalt", "gravelly_sand", "raked_dirt"}):
        files = json.loads(get(f"https://api.polyhaven.com/files/{tid}"))
        for key, name in (("Diffuse", "diff"), ("nor_gl", "nor_gl"), ("arm", "arm")):
            if key not in files:
                print("no", key, "for", tid)
                continue
            path = os.path.join(PH, tid, f"{tid}_{name}_2k.jpg")
            if not os.path.exists(path):
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, "wb").write(get(files[key]["2k"]["jpg"]["url"]))
        print("texture", tid, flush=True)


def main():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont
    from scipy import ndimage
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(5)

    def load(tid, k, mode="RGB"):
        p = os.path.join(PH, tid, f"{tid}_{k}_2k.jpg")
        return np.asarray(Image.open(p).convert(mode).resize((S, S), Image.LANCZOS), np.float32) / 255.0

    def noise(cells, seed):
        g = np.random.default_rng(seed).random((cells, cells))
        return ndimage.zoom(np.pad(g, 4, mode="wrap"), S / cells, order=3)[int(4 * S / cells):int(4 * S / cells) + S, int(4 * S / cells):int(4 * S / cells) + S]

    blur = lambda a, s: ndimage.gaussian_filter(a, (s, s, 0) if a.ndim == 3 else s, mode="wrap")      # noqa: E731
    lin = lambda a: a ** 2.2      # noqa: E731
    for i, (name, tid, _, paint) in enumerate(SLICES):
        mask = np.ones((S, S), np.float32) if paint else np.zeros((S, S), np.float32)
        if tid:
            c, n, arm = load(tid, "diff"), load(tid, "nor_gl"), load(tid, "arm")
            rough, cav = arm[..., 1], arm[..., 0]
            if paint:
                lum = lin(c).mean(2)
                sat = c.max(2) - c.min(2)
                rel = lum / np.maximum(blur(lum, 90), 1e-3)            # local contrast without the large blotches
                rel = np.clip(rel, 0.25, 1.9)
                own = np.zeros((S, S), np.float32)
                if name in ("corr", "rust", "boards"):                 # rust and bare wood keep their colour
                    warm = c[..., 0] - c[..., 2]
                    lo, hi = {"corr": (0.07, 0.17), "rust": (0.16, 0.36), "boards": (0.10, 0.22)}[name]
                    own = np.clip((warm - lo) / (hi - lo), 0, 1)
                    own = blur(own, 0.8)
                base = np.clip(0.80 * rel ** (0.9 if name in ("clap", "boards", "block") else 0.6), 0.04, 1.0)
                g = base[..., None] * np.array([1.0, 0.995, 0.98])
                keep = np.clip(lin(c) * (1.25 if name != "boards" else 1.0), 0, 1)
                col = g * (1 - own[..., None]) + keep * own[..., None]
                mask = 1 - own
                if name == "smooth":
                    col = 0.86 + (col - 0.80) * 0.35
                    n = np.dstack([0.5 + (n[..., 0] - 0.5) * 0.35, 0.5 + (n[..., 1] - 0.5) * 0.35, n[..., 2]])
                    rough = 0.45 + (rough - rough.mean()) * 0.5
                if name == "rust":                                     # brown, not orange
                    col = np.where(own[..., None] > 0, col * (1 - own[..., None]) + own[..., None] * col * np.array([0.42, 0.36, 0.45]), col)
                if name in ("corr", "box"):
                    rough = np.clip(rough * 0.6 + 0.28, 0.3, 0.9)
                if name == "plaster":
                    rough = np.clip(rough * 0.3 + 0.62, 0, 1)
                del sat
            else:
                col = lin(c)
                gain = {"wood": 1.5, "thatch": 1.35, "stone": 1.5}[name]
                col = np.clip(col * gain, 0, 1)
                if name == "thatch":                                   # without the ridge at the top of the picture; seam faded
                    k0, f_ = int(S * 0.07), 90
                    w_ = np.clip(np.arange(S - k0) / f_, 0, 1)[:, None, None]
                    def cut(a):
                        a = a[k0:] if a.ndim == 3 else a[k0:, :, None]
                        a = a * w_ + np.roll(a, f_, 0)[::1] * (1 - w_)
                        return ndimage.zoom(a, (S / a.shape[0], 1, 1), order=1)
                    col, n, rough, cav = cut(col), cut(n), cut(rough)[..., 0], cut(cav)[..., 0]
                if name == "wood":                                     # sun-bleached: less red
                    g = col.mean(2, keepdims=True)
                    col = col * 0.45 + g * np.array([1.06, 1.0, 0.92]) * 0.55
        else:
            im = Image.new("RGBA", (S, S), (200, 200, 200, 255))
            d = ImageDraw.Draw(im)
            y = 0
            for h, row in _SIGN_ROWS:
                x = 0
                for nm, w, text, fg, bg in row:
                    d.rectangle((x, y, x + w - 1, y + h - 1), fill=bg or (228, 229, 226))
                    if bg:
                        d.rectangle((x + 8, y + 8, x + w - 9, y + h - 9), outline=fg, width=3)
                    size = h - 30
                    while True:
                        f = ImageFont.truetype("arialbd.ttf", size)
                        bb = d.textbbox((0, 0), text, font=f)
                        if bb[2] - bb[0] < w - 44 or size < 16:
                            break
                        size -= 2
                    d.text((x + (w - bb[2] - bb[0]) / 2, y + (h - bb[3] - bb[1]) / 2), text, font=f, fill=fg)
                    x += w
                y += h
            a = np.asarray(im.convert("RGB"), np.float32) / 255.0
            wear = np.clip((noise(64, 3) * 0.55 + noise(9, 4) * 0.6) - 0.78, 0, 1) * 3.0      # chipped paint
            col = lin(a) * (1 - 0.8 * np.clip(wear, 0, 1)[..., None]) + np.array([0.30, 0.25, 0.19]) * 0.8 * np.clip(wear, 0, 1)[..., None]
            col *= (0.82 + 0.25 * noise(7, 8))[..., None]
            n = np.dstack([np.full((S, S), 0.5)] * 2 + [np.ones((S, S))])
            rough, cav = np.full((S, S), 0.6), np.ones((S, S))
        srgb = np.clip(col, 0, 1) ** (1 / 2.2)
        c8 = np.dstack([srgb, np.clip(mask, 0, 1)])
        n8 = np.dstack([n[..., 0], 1 - n[..., 1], np.clip(rough, 0.05, 1), np.clip(cav, 0, 1)])      # green flipped: Unreal reads DirectX normals
        Image.fromarray((c8 * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"K{i:02d}_{name}_C.png"))
        Image.fromarray((n8 * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"K{i:02d}_{name}_N.png"))
        print(i, name, "mean colour", np.round(col.reshape(-1, 3).mean(0), 2), "paint", round(float(mask.mean()), 2), "rough", round(float(rough.mean()), 2))
    del rng
    grounds()


# surfaces of the ground decals, the apron and the runway (TA_Ground_C / _N): name, source, metres per tile, mean colour (linear)
GROUNDS = [("sand", "sandy_gravel", 2.2, (0.36, 0.29, 0.205)), ("asphalt", "worn_asphalt", 3.0, (0.085, 0.083, 0.080)), ("earth", "dirt", 2.2, (0.235, 0.165, 0.108)),
           ("field", "raked_dirt", 2.6, (0.130, 0.078, 0.048)), ("gravel", "gravelly_sand", 1.8, (0.285, 0.250, 0.200)), ("slab", "concrete_floor_worn_001", 3.0, (0.300, 0.290, 0.265))]


def grounds():
    """G<slice>_<name>_C.png: colour, A = height for blending; _N.png: normal, roughness, cavity"""
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    load = lambda tid, k: np.asarray(Image.open(os.path.join(PH, tid, f"{tid}_{k}_2k.jpg")).convert("RGB").resize((S, S), Image.LANCZOS), np.float32) / 255.0      # noqa: E731
    for i, (name, tid, _tile, mean) in enumerate(GROUNDS):
        c, n, arm = load(tid, "diff") ** 2.2, load(tid, "nor_gl"), load(tid, "arm")
        low = np.dstack([ndimage.gaussian_filter(c[..., k], 110, mode="wrap") for k in range(3)])
        c = c / np.maximum(low, 1e-3)                               # no large blotches: they show the tiling from the air
        g = c.mean(2, keepdims=True)
        c = (c * 0.7 + g * 0.3) * np.array(mean, np.float32)
        lum = g[..., 0]
        h = np.clip((ndimage.gaussian_filter(lum, 1.5, mode="wrap") - 1.0) * 0.9 + 0.5, 0, 1)
        c8 = np.dstack([np.clip(c, 0, 1) ** (1 / 2.2), h])
        n8 = np.dstack([n[..., 0], 1 - n[..., 1], np.clip(arm[..., 1], 0.3, 1), arm[..., 0]])
        Image.fromarray((c8 * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"G{i:02d}_{name}_C.png"))
        Image.fromarray((n8 * 255 + 0.5).astype(np.uint8), "RGBA").save(os.path.join(OUT, f"G{i:02d}_{name}_N.png"))
        print("ground", i, name, np.round(c.reshape(-1, 3).mean(0), 3))

    # numbers of the runway, up = away from the landing end
    from PIL import ImageDraw, ImageFont
    im = Image.new("L", (512, 256), 0)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype("arialbd.ttf", 250)
    for i, s in enumerate(("03", "21")):
        bb = d.textbbox((0, 0), s, font=f)
        g = Image.new("L", (bb[2] - bb[0], bb[3] - bb[1]), 0)
        ImageDraw.Draw(g).text((-bb[0], -bb[1]), s, font=f, fill=255)
        im.paste(g.resize((190, 240), Image.LANCZOS), (i * 256 + 33, 8))
    im.save(os.path.join(OUT, "..", "textures", "T_RunwayNumbers.png"))


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        fetch()
    main() if "--grounds" not in sys.argv else grounds()
