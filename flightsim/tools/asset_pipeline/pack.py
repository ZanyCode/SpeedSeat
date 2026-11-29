# Packs the baked plants into game assets:
#   <dst>/textures/veg_albedo.png      8x8 tiles of 512 px (leaf cards, bark, fronds)
#   <dst>/textures/veg_imp_albedo.png  impostor sheets (1024x512 each), 4 per row
#   <dst>/textures/veg_imp_normal.png
#   <dst>/meshes/<name>.bin            pos(3f) nrm(3f) uv(2f) uv2(2f: tile, sway) col(4f) idx(i32) — converted to .res by Godot
#   <dst>/plant_db.gd                  metadata consts
import sys, os, json
import numpy as np
from PIL import Image

dst = sys.argv[1]
srcs = sys.argv[2:]
os.makedirs(os.path.join(dst, "textures"), exist_ok=True)
os.makedirs(os.path.join(dst, "meshes"), exist_ok=True)
plants = []
for s in srcs:
    for n in sorted(os.listdir(s)):
        if os.path.exists(os.path.join(s, n, "mesh.json")):
            plants.append((n, os.path.join(s, n)))
TILE = 512
GRID = 8
# Leaf colour grading per plant (RGB gain on green foliage pixels only, bark untouched):
# the Poly Haven broadleaf trees come out olive / yellowish; tropical canopy reads deeper
# and bluer green. Applied identically to atlas tiles and impostor sheets.
TREE_GAIN = (0.78, 1.0, 0.82)
GAIN = {
    "island_tree_01": TREE_GAIN, "island_tree_02": TREE_GAIN, "jacaranda_tree": TREE_GAIN,
    "tree_small_02": (0.86, 1.0, 0.82), "mangrove": (0.80, 0.94, 0.80),
    "island_tree_03": (0.86, 1.0, 0.86), "pachira": (0.92, 1.02, 0.9), "searsia": (0.92, 0.98, 0.84),
    "palm_a": (0.9, 0.95, 0.9), "palm_b": (0.9, 0.95, 0.9), "palm_c": (0.9, 0.95, 0.9),
}


def fix_edges(img, core=0.9, iters=10):
    """The bake divided Cycles' (already straight) colour by alpha again, so soft edges came
    out near white. Rebuild every texel below `core` alpha from its opaque neighbours."""
    x = np.asarray(img).astype(np.float32) / 255.0
    rgb = x[..., :3].copy()
    a = x[..., 3]
    valid = a >= core
    if not valid.any():
        return img
    for _ in range(iters):
        acc = np.zeros_like(rgb)
        cnt = np.zeros(a.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            v = np.roll(np.roll(valid, dy, 0), dx, 1)
            c = np.roll(np.roll(rgb, dy, 0), dx, 1)
            acc += c * v[..., None]
            cnt += v
        grow = (~valid) & (cnt > 0)
        rgb[grow] = acc[grow] / cnt[grow][:, None]
        valid = valid | grow
    rest = ~valid
    rgb[rest] = rgb[a >= core].mean(0)
    x[..., :3] = rgb
    return Image.fromarray((np.clip(x, 0, 1) * 255.0 + 0.5).astype(np.uint8), "RGBA")


# Rocks: Poly Haven's desert boulders are sandy orange; volcanic island rock is grey-brown.
DROP_BASE = {"island_tree_01", "island_tree_02", "island_tree_03"}
DESAT = {"boulder": 0.3, "rock_shelf": 0.5, "boulder_dark": 0.12}
# Value scale after grading: the dark boulder is the volcano's basalt (upper slopes, crater).
DARKEN = {"boulder_dark": 0.72}


def grade(img, gain, desat=None):
    if desat is not None:
        x = np.asarray(img).astype(np.float32) / 255.0
        l = (x[..., :3] * np.array([0.299, 0.587, 0.114], np.float32)).sum(-1, keepdims=True)
        x[..., :3] = l + (x[..., :3] - l) * desat
        img = Image.fromarray((np.clip(x, 0, 1) * 255.0 + 0.5).astype(np.uint8), "RGBA")
    if gain is None:
        return img
    if isinstance(gain, (int, float)):
        x = np.asarray(img).astype(np.float32) / 255.0
        x[..., :3] *= gain
        return Image.fromarray((np.clip(x, 0, 1) * 255.0 + 0.5).astype(np.uint8), "RGBA")
    x = np.asarray(img).astype(np.float32) / 255.0
    rgb = x[..., :3]
    w = np.clip((rgb[..., 1] - rgb[..., 0] + 0.02) / 0.06, 0.0, 1.0)[..., None]
    rgb = rgb * (1.0 + w * (np.array(gain, np.float32) - 1.0))
    x[..., :3] = np.clip(rgb, 0.0, 1.0)
    return Image.fromarray((x * 255.0 + 0.5).astype(np.uint8), "RGBA")

atlas = Image.new("RGBA", (TILE * GRID, TILE * GRID), (60, 80, 40, 0))
tiles = {}
IMP_W, IMP_H = 1024, 512
per_row = 4
rows = (len(plants) + per_row - 1) // per_row
imp_a = Image.new("RGBA", (IMP_W * per_row, IMP_H * rows), (0, 0, 0, 0))
imp_n = Image.new("RGBA", (IMP_W * per_row, IMP_H * rows), (128, 128, 255, 0))
db = {}
for pi, (name, d) in enumerate(plants):
    meta = json.load(open(os.path.join(d, "mesh.json")))
    slot_map = []
    for sname in meta["slots"]:
        key = name + "/" + sname
        p = os.path.join(d, "tiles", sname + ".png")
        if not os.path.exists(p):
            print("WARN missing tile", key)
            slot_map.append(0)
            continue
        img = Image.open(p).convert("RGBA").resize((TILE, TILE), Image.LANCZOS)
        if sname.startswith("leaf"):
            img = fix_edges(img)
        img = grade(img, GAIN.get(name, DARKEN.get(name)), DESAT.get(name))
        # dedupe identical source textures (e.g. palm bark shared by palms)
        h = hash(img.tobytes())
        if h in tiles:
            slot_map.append(tiles[h])
            continue
        idx = len(tiles)
        assert idx < GRID * GRID, "atlas full"
        tiles[h] = idx
        atlas.paste(img, ((idx % GRID) * TILE, (idx // GRID) * TILE))
        slot_map.append(idx)
    raw = open(os.path.join(d, "mesh.bin"), "rb").read()
    V = meta["vertices"]
    o = 0
    pos = np.frombuffer(raw, np.float32, V * 3, o); o += V * 12
    nrm = np.frombuffer(raw, np.float32, V * 3, o); o += V * 12
    uv = np.frombuffer(raw, np.float32, V * 2, o); o += V * 8
    col = np.frombuffer(raw, np.float32, V * 4, o).reshape(V, 4).copy(); o += V * 16
    idx = np.frombuffer(raw, np.int32, meta["indices"], o)
    if name in DROP_BASE:
        # The Poly Haven island trees stand on a flat root plate: in the game it showed as a
        # pale disc at the foot of every tree. Drop flat wood faces in the lowest 12 %.
        tri = idx.reshape(-1, 3)
        p0, p1, p2 = pos.reshape(-1, 3)[tri[:, 0]], pos.reshape(-1, 3)[tri[:, 1]], pos.reshape(-1, 3)[tri[:, 2]]
        fn = np.cross(p1 - p0, p2 - p0)
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        y = pos.reshape(-1, 3)[:, 1]
        ymin, hgt = y.min(), y.max() - y.min()
        yc = (p0[:, 1] + p1[:, 1] + p2[:, 1]) / 3.0
        leaf = col[tri[:, 0], 1] > 0.5
        drop = (yc < ymin + 0.12 * hgt) & (np.abs(fn[:, 1]) > 0.5) & ~leaf
        print("drop base", name, int(drop.sum()), "of", len(tri), "faces")
        idx = tri[~drop].reshape(-1).astype(np.int32)
    tile = np.array([slot_map[int(round(t))] for t in col[:, 2]], np.float32)
    uv2 = np.stack([tile, col[:, 3]], -1).astype(np.float32)
    colo = np.stack([col[:, 0], col[:, 1], np.zeros(V), np.ones(V)], -1).astype(np.float32)
    with open(os.path.join(dst, "meshes", name + ".bin"), "wb") as f:
        np.array([V, len(idx)], np.int32).tofile(f)
        for a in (pos, nrm, uv, uv2.reshape(-1), colo.reshape(-1)):
            f.write(np.ascontiguousarray(a, np.float32).tobytes())
        f.write(np.ascontiguousarray(idx, np.int32).tobytes())
    ia = os.path.join(d, "imp_albedo.png")
    rect = None
    if os.path.exists(ia):
        x0, y0 = (pi % per_row) * IMP_W, (pi // per_row) * IMP_H
        imp_a.paste(grade(fix_edges(Image.open(ia).convert("RGBA")), GAIN.get(name, DARKEN.get(name)), DESAT.get(name)), (x0, y0))
        imp_n.paste(Image.open(os.path.join(d, "imp_normal.png")).convert("RGBA"), (x0, y0))
        rect = [x0 / imp_a.width, y0 / imp_a.height, IMP_W / imp_a.width, IMP_H / imp_a.height]
    db[name] = {"index": pi, "tris": len(idx) // 3, "height": round(meta["height"], 3),
                "imp_center": [round(v, 4) for v in meta["imp_center"]], "imp_half": round(meta["imp_half"], 4),
                "imp_rect": rect}
    print(name, meta["tris"], "tris", "slots", slot_map)
# impostor normal: dilate colour into alpha=0 texels is already done per frame
atlas.save(os.path.join(dst, "textures", "veg_albedo.png"))
imp_a.save(os.path.join(dst, "textures", "veg_imp_albedo.png"))
imp_n.save(os.path.join(dst, "textures", "veg_imp_normal.png"))


def gd(v):
    if isinstance(v, dict):
        return "{" + ", ".join(f'"{k}": {gd(x)}' for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(gd(x) for x in v) + "]"
    if v is None:
        return "null"
    return repr(v)


with open(os.path.join(dst, "plant_db.gd"), "w") as f:
    f.write("class_name PlantDB\n## Generated by the asset pipeline (see assets/CREDITS.md): per-plant metadata for\n"
            "## the baked vegetation meshes and impostor sheets. Do not edit by hand.\n\n")
    f.write(f"const ATLAS_GRID := {GRID}\n")
    f.write(f"const IMP_SHEET := Vector2({imp_a.width}, {imp_a.height})\n")
    f.write("const PLANTS := " + gd(db) + "\n")
print("tiles", len(tiles), "plants", len(plants))
