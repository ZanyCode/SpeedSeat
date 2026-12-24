# Procedural tall-grass clump (crossed upright cards + painted blade texture), written in
# the bake_plant.py output format so pack.py picks it up.
#   python3 -I make_grass.py <out dir (e.g. baked4)>
import sys, os, json, math, random
import numpy as np
from PIL import Image, ImageDraw

OUT = os.path.join(sys.argv[1], "grass_tall")
os.makedirs(os.path.join(OUT, "tiles"), exist_ok=True)
rng = random.Random(7)
T = 512
img = Image.new("RGBA", (T, T), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
for i in range(150):
    x0 = rng.uniform(60, T - 60)
    h = rng.uniform(0.45, 0.98) * T
    lean = rng.uniform(-0.55, 0.55)
    w0 = rng.uniform(3.0, 7.5)
    g = rng.uniform(0.0, 1.0)
    base = np.array([0.15 + 0.07 * g, 0.20 + 0.08 * g, 0.06 + 0.02 * g])
    dry = rng.random() < 0.3
    tip = np.array([0.50, 0.46, 0.24]) if dry else np.array([0.30, 0.38, 0.12])
    pts_l, pts_r = [], []
    segs = 10
    for k in range(segs + 1):
        t = k / segs
        x = x0 + lean * h * t * t * 0.9
        y = T - 1 - h * t
        w = w0 * (1.0 - t) + 0.4
        pts_l.append((x - w, y))
        pts_r.append((x + w, y))
    # shade along the blade: draw in segments
    for k in range(segs):
        t = (k + 0.5) / segs
        c = base * (1 - t) + tip * t
        c = c * rng.uniform(0.85, 1.15) * (0.75 + 0.35 * t)
        col = tuple(int(255 * min(1.0, v)) for v in c) + (255,)
        d.polygon([pts_l[k], pts_l[k + 1], pts_r[k + 1], pts_r[k]], fill=col)
img.save(os.path.join(OUT, "tiles", "leaf0.png"))
for f in os.listdir(os.path.join(OUT, "tiles")):
    if f != "leaf0.png":
        os.remove(os.path.join(OUT, "tiles", f))

# Mesh: 4 upright cards rotated around Y, 1 x 1 model units (scaled per instance).
verts, idx = [], []
for c in range(4):
    a = c * math.pi / 4 + rng.uniform(-0.15, 0.15)
    dx, dz = math.cos(a) * 0.5, math.sin(a) * 0.5
    ox, oz = rng.uniform(-0.08, 0.08), rng.uniform(-0.08, 0.08)
    n = (math.sin(a) * 0.6, 0.8, -math.cos(a) * 0.6)
    base = len(verts)
    for (u, v) in ((0, 1), (1, 1), (1, 0), (0, 0)):
        x = ox + (u * 2 - 1) * dx
        z = oz + (u * 2 - 1) * dz
        y = (1 - v) * 1.0
        # top edge splays outward a little
        x += (u * 2 - 1) * dx * 0.25 * (1 - v)
        z += (u * 2 - 1) * dz * 0.25 * (1 - v)
        shade = 0.4 + 0.5 * (1 - v)
        verts.append(((x, y, z), n, (u, v), (shade, 1.0, 0.0, (1 - v))))
    idx += [base, base + 2, base + 1, base, base + 3, base + 2]
pos = np.array([v[0] for v in verts], np.float32)
nrm = np.array([v[1] for v in verts], np.float32)
uv = np.array([v[2] for v in verts], np.float32)
col = np.array([v[3] for v in verts], np.float32)
with open(os.path.join(OUT, "mesh.bin"), "wb") as f:
    for a in (pos, nrm, uv, col):
        f.write(a.tobytes())
    f.write(np.array(idx, np.int32).tobytes())
json.dump({"name": "grass_tall", "vertices": len(verts), "indices": len(idx), "tris": len(idx) // 3,
           "slots": ["leaf0"], "height": 1.0, "imp_center": [0.0, 0.5, 0.0], "imp_half": 0.7,
           "crown": [0.0, 0.5, 0.0]}, open(os.path.join(OUT, "mesh.json"), "w"), indent=1)
# No impostor (far range 0), but pack.py expects the sheets: write empty ones.
for nm, col in (("imp_albedo.png", (0, 0, 0, 0)), ("imp_normal.png", (128, 128, 255, 0))):
    if not os.path.exists(os.path.join(OUT, nm)):
        Image.new("RGBA", (1024, 512), col).save(os.path.join(OUT, nm))
print("grass clump", len(verts), "verts", len(idx) // 3, "tris")
