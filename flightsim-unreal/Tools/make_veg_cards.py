"""Builds twigs, fronds and grass out of the scanned leaves (Tools/make_leaf_sprites.py) in Blender and renders them into card textures.

Run:  python Tools/make_leaf_sprites.py
      blender -b -P Tools/make_veg_cards.py [-- fig small ...]        (only these atlases)

Tools/out/veg/T_Card_<name>.png     colour (with a little self-shadowing between the leaves) + alpha
Tools/out/veg/T_Card_<name>_N.png   normals in the plane of the card (OpenGL green)
Tools/out/veg/cards.json            per cell: uv rectangle, size in metres, outline with at most 8 corners (little overdraw)
Cells of a tree atlas (2 x 2): three different twigs, base at the bottom middle, and one ball of foliage for the far models.
"""
import glob
import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
VEG = os.path.join(HERE, "out", "veg")
TMP = os.path.join(VEG, "tmp")
os.makedirs(TMP, exist_ok=True)
ONLY = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


# ---------------------------------------------------------------- materials (emission only: colour pass, normal pass)

class Pass:
    colour = "colour"


MATS = {}


def leaf_mat(image, gain=(1, 1, 1), sat=1.0, normal=False):
    key = (image, gain, sat, normal)
    if key in MATS:
        return MATS[key]
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    out = N("ShaderNodeOutputMaterial")
    emi = N("ShaderNodeEmission")
    if normal:
        geo = N("ShaderNodeNewGeometry")
        # towards the camera (+Z) on both sides, packed to 0..1
        sep = N("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Normal"], sep.inputs[0])
        com = N("ShaderNodeCombineXYZ")
        for i, ax in enumerate("XYZ"):
            mu = N("ShaderNodeMath")
            mu.operation = "MULTIPLY_ADD"
            nt.links.new(sep.outputs[i], mu.inputs[0])
            mu.inputs[1].default_value = 0.5
            mu.inputs[2].default_value = 0.5
            nt.links.new(mu.outputs[0], com.inputs[i])
        nt.links.new(com.outputs[0], emi.inputs["Color"])
    col = None
    if image:
        tex = N("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(image, check_existing=True)
        tex.extension = "CLIP"
        col = tex.outputs["Color"]
    if not normal:
        if col is None:
            rgb = N("ShaderNodeRGB")
            rgb.outputs[0].default_value = (*gain, 1)
            col = rgb.outputs[0]
        else:
            hs = N("ShaderNodeHueSaturation")
            hs.inputs["Saturation"].default_value = sat
            nt.links.new(col, hs.inputs["Color"])
            mx = N("ShaderNodeVectorMath")
            mx.operation = "MULTIPLY"
            nt.links.new(hs.outputs[0], mx.inputs[0])
            mx.inputs[1].default_value = gain
            col = mx.outputs[0]
        # brightness per leaf (object colour is per vertex group: attribute "v") and shadow between the leaves
        att = N("ShaderNodeAttribute")
        att.attribute_name = "v"
        ao = N("ShaderNodeAmbientOcclusion")
        ao.samples = 8
        ao.inputs["Distance"].default_value = AO_DIST[0]
        mr = N("ShaderNodeMapRange")
        nt.links.new(ao.outputs["AO"], mr.inputs["Value"])
        mr.inputs["From Min"].default_value = 0.15
        mr.inputs["From Max"].default_value = 0.85
        mr.inputs["To Min"].default_value = AO_DARK[0]
        mr.inputs["To Max"].default_value = 1.0
        a = N("ShaderNodeVectorMath")
        a.operation = "MULTIPLY"
        nt.links.new(col, a.inputs[0])
        nt.links.new(att.outputs["Color"], a.inputs[1])
        b = N("ShaderNodeVectorMath")
        b.operation = "SCALE"
        nt.links.new(a.outputs[0], b.inputs[0])
        nt.links.new(mr.outputs[0], b.inputs["Scale"])
        nt.links.new(b.outputs[0], emi.inputs["Color"])
    if image:
        tr = N("ShaderNodeBsdfTransparent")
        mix = N("ShaderNodeMixShader")
        gt = N("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = 0.5
        nt.links.new(tex.outputs["Alpha"], gt.inputs[0])
        nt.links.new(gt.outputs[0], mix.inputs[0])
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(emi.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
    else:
        nt.links.new(emi.outputs[0], out.inputs[0])
    MATS[key] = m
    return m


AO_DIST, AO_DARK = [0.12], [0.35]
SPRITES = {}
for f in sorted(glob.glob(os.path.join(VEG, "leaves", "*.png"))):
    SPRITES.setdefault(os.path.basename(f).rsplit("_", 1)[0], []).append(f)
ASPECT = {}


def aspect(path):
    if path not in ASPECT:
        im = bpy.data.images.load(path, check_existing=True)
        ASPECT[path] = im.size[0] / im.size[1]
    return ASPECT[path]


class Scene:
    """triangles with uv, material and brightness, written to one mesh"""

    def __init__(self):
        self.v, self.f, self.uv, self.mi, self.c, self.mats = [], [], [], [], [], []

    def slot(self, key):
        if key not in self.mats:
            self.mats.append(key)
        return self.mats.index(key)

    def leaf(self, path, M, length, bright=(1, 1, 1), gain=(1, 1, 1), sat=1.0, bend=0.5, fold=0.25, nl=5, width=1.0, twist=0.0):
        """M: base of the leaf at the origin, along +Y, face to +Z; it bends down along its length and is folded along the midrib"""
        w = aspect(path) * length * width
        s = self.slot((path, gain, sat))
        base = len(self.v)
        y, z, a = 0.0, 0.0, 0.0
        for i in range(nl + 1):
            t = i / nl
            tw = Matrix.Rotation(twist * t, 3, "Y")
            for j, u in enumerate((-0.5, 0, 0.5)):
                p = tw @ Vector((u * w, 0, abs(u) * w * fold))
                self.v.append(M @ Vector((p.x, y, z + p.z)))
            a -= bend / nl
            y += math.cos(a) * length / nl
            z += math.sin(a) * length / nl
        for i in range(nl):
            for j in range(2):
                k = base + i * 3 + j
                self.f.append((k, k + 1, k + 4, k + 3))
                self.uv += [(j / 2, i / nl), ((j + 1) / 2, i / nl), ((j + 1) / 2, (i + 1) / nl), (j / 2, (i + 1) / nl)]
                self.mi.append(s)
                self.c.append(bright)

    def tube(self, pts, radii, color, segs=6):
        s = self.slot((None, color, 1.0))
        base = len(self.v)
        n = len(pts)
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            u = t.cross(Vector((0.1, 0.2, 1))).normalized()
            w = t.cross(u)
            for k in range(segs):
                a = 2 * math.pi * k / segs
                self.v.append(p + (u * math.cos(a) + w * math.sin(a)) * radii[i])
        for i in range(n - 1):
            for k in range(segs):
                a, b = base + i * segs + k, base + i * segs + (k + 1) % segs
                self.f.append((a, b, b + segs, a + segs))
                self.uv += [(0, 0)] * 4
                self.mi.append(s)
                self.c.append((1, 1, 1))

    def add(self, other, M):
        """another scene, moved"""
        base = len(self.v)
        self.v += [M @ p for p in other.v]
        self.f += [tuple(i + base for i in f) for f in other.f]
        self.uv += other.uv
        remap = [self.slot(k) for k in other.mats]
        self.mi += [remap[i] for i in other.mi]
        self.c += other.c

    def render(self, name, x0, y0, size_x, size_y, res_x, res_y, samples=24):
        """colour and normal pictures of the rectangle, seen from +Z: arrays res_y x res_x x 4, first row at the bottom"""
        sc = bpy.context.scene
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        me = bpy.data.meshes.new("m")
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", np.asarray(self.uv, np.float32).ravel())
        me.polygons.foreach_set("material_index", self.mi)
        me.polygons.foreach_set("use_smooth", [True] * len(self.f))
        ca = me.color_attributes.new("v", "FLOAT_COLOR", "CORNER")
        cols = np.repeat(np.asarray([(*c, 1.0) for c in self.c], np.float32), 4, 0)
        ca.data.foreach_set("color", cols.ravel())
        me.update()
        ob = bpy.data.objects.new("m", me)
        sc.collection.objects.link(ob)
        cam = bpy.data.cameras.new("c")
        cam.type = "ORTHO"
        cam.ortho_scale = max(size_x, size_y)
        cam.clip_end = 100
        co = bpy.data.objects.new("c", cam)
        co.location = (x0 + size_x / 2, y0 + size_y / 2, 50)
        sc.collection.objects.link(co)
        sc.camera = co
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = False
        sc.cycles.transparent_max_bounces = 64
        sc.cycles.max_bounces = 2
        sc.cycles.pixel_filter_type = "BLACKMAN_HARRIS"
        sc.cycles.filter_width = 1.2
        sc.render.film_transparent = True
        sc.render.resolution_x, sc.render.resolution_y = res_x, res_y
        sc.render.resolution_percentage = 100
        sc.view_settings.view_transform = "Raw"
        sc.render.image_settings.file_format = "OPEN_EXR"
        sc.render.image_settings.color_mode = "RGBA"
        sc.render.image_settings.color_depth = "16"
        res = []
        for normal in (False, True):
            me.materials.clear()
            for img, gain, sat in self.mats:
                me.materials.append(leaf_mat(img, gain, sat, normal))
            me.polygons.foreach_set("material_index", self.mi)
            path = os.path.join(TMP, f"{name}_{int(normal)}.exr")
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(path)
            im.colorspace_settings.name = "Non-Color"
            a = np.empty(res_x * res_y * 4, np.float32)
            im.pixels.foreach_get(a)
            bpy.data.images.remove(im)
            res.append(a.reshape(res_y, res_x, 4))
        return res


# ---------------------------------------------------------------- twigs

def rot(x=0.0, y=0.0, z=0.0):
    return (Matrix.Rotation(z, 4, "Z") @ Matrix.Rotation(x, 4, "X") @ Matrix.Rotation(y, 4, "Y"))


def bright(rnd, lo=0.75, hi=1.15, warm=0.08):
    b = rnd.uniform(lo, hi)
    w = rnd.uniform(-warm, warm)
    return (b * (1 + w), b, b * (1 - w))


def stem_path(rnd, L, bend, n=10, z0=0.0, wob=0.02):
    pts, a, p = [], rnd.uniform(-0.08, 0.08), Vector((0, 0, z0))
    k = bend / n
    for i in range(n + 1):
        pts.append(p.copy())
        a += k + rnd.uniform(-1, 1) * wob
        p = p + Vector((math.sin(a), math.cos(a), rnd.uniform(-0.05, 0.05))) * L / n
    return pts


def along(pts, t):
    x = t * (len(pts) - 1)
    i = min(int(x), len(pts) - 2)
    d = (pts[i + 1] - pts[i])
    return pts[i] + d * (x - i), math.atan2(-d.x, d.y)


def leafy_stem(S, rnd, M, L, kind, leaf, gap, bend=0.2, start=0.1, r=0.004, wood=(0.09, 0.075, 0.04), angle=0.95, tip_whorl=3, gain=(1, 1, 1), sat=1.0,
               lo=0.7, hi=1.15, width=1.0):
    """a shoot with alternate leaves, all facing up a little differently"""
    pts = stem_path(rnd, L, bend * rnd.choice((-1, 1)))
    S.tube([M @ p for p in pts], [r * (1 - 0.6 * i / 10) for i in range(11)], wood, 5)
    n = max(2, int(L * (1 - start) / gap))
    side = rnd.choice((-1, 1))
    for i in range(n):
        t = start + (1 - start) * i / n
        p, a = along(pts, t)
        side = -side
        size = leaf * rnd.uniform(0.7, 1.1) * (1 - 0.25 * t)
        S.leaf(rnd.choice(SPRITES[kind]), M @ Matrix.Translation(p) @ rot(z=a - side * (angle * rnd.uniform(0.75, 1.25)), x=rnd.uniform(-0.25, 0.5), y=rnd.uniform(-0.6, 0.6)), size,
               bright(rnd, lo, hi), gain, sat, bend=rnd.uniform(0.2, 0.9), fold=0.3, width=width)
    p, a = along(pts, 0.999)
    for k in range(tip_whorl):
        S.leaf(rnd.choice(SPRITES[kind]), M @ Matrix.Translation(p) @ rot(z=a + (k - (tip_whorl - 1) / 2) * 0.7 + rnd.uniform(-0.2, 0.2), x=rnd.uniform(0, 0.4)), leaf * rnd.uniform(0.6, 0.95),
               bright(rnd, lo + 0.1, hi + 0.08), gain, sat, bend=rnd.uniform(0.2, 0.7), fold=0.3, width=width)
    return pts


def twig(rnd, L, kind, leaf, gap, n_side, side_len, flowers=0.0, gain=(1, 1, 1), sat=1.0, spread=0.85, wood=(0.10, 0.08, 0.05), whorl=3, layers=1, width=1.0):
    """main stem with side shoots; L metres long, base at the origin, along +Y"""
    S = Scene()
    main = stem_path(rnd, L * 0.72, 0.25 * rnd.choice((-1, 1)))
    S.tube(main, [0.0055 * L * (1 - 0.75 * i / 10) + 0.002 for i in range(11)], wood)
    side = 1
    for lay in range(layers):
        for i in range(n_side):
            t = 0.16 + 0.84 * (i + rnd.uniform(-0.2, 0.2)) / n_side
            t = min(max(t, 0.1), 0.99)
            p, a = along(main, t)
            side = -side
            sl = side_len * L * (0.75 + 0.5 * math.sin(math.pi * min(1, 0.25 + t * 0.7))) * rnd.uniform(0.75, 1.1) * (1 - 0.35 * t)
            M = Matrix.Translation(p + Vector((0, 0, -0.05 * lay * L))) @ rot(z=a - side * spread * rnd.uniform(0.7, 1.2), x=rnd.uniform(-0.25, 0.25))
            leafy_stem(S, rnd, M, sl, kind, leaf, gap, wood=wood, gain=gain, sat=sat, tip_whorl=whorl, lo=0.7 - 0.12 * lay, hi=1.12 - 0.12 * lay, width=width)
    p, a = along(main, 0.999)
    leafy_stem(S, rnd, Matrix.Translation(p) @ rot(z=a), L * 0.24, kind, leaf, gap, wood=wood, gain=gain, sat=sat, tip_whorl=whorl, width=width)
    if flowers:
        flower_heads(S, rnd, main, L, flowers)
    return S


def petal_leaf(S, rnd, M, size, col):
    S.leaf(SPRITES["mangrove"][rnd.randrange(4)], M, size, bright(rnd, 0.75, 1.2, 0.04), col, 0.0, bend=0.5, fold=0.2, nl=3, width=1.5)


def flower_heads(S, rnd, main, L, amount):
    """flame tree: clusters of red five-petalled flowers on top of the foliage"""
    for k in range(int(14 * amount)):
        t = rnd.uniform(0.3, 1.0)
        p, a = along(main, t)
        c = p + Vector((rnd.uniform(-0.24, 0.24) * L * (1.1 - 0.5 * t), rnd.uniform(0.0, 0.16) * L, 0.12))
        for q in range(rnd.randint(9, 16)):
            o = c + Vector((rnd.gauss(0, 0.075), rnd.gauss(0, 0.075), rnd.uniform(0, 0.09)))
            col = rnd.choice(((2.6, 0.32, 0.10), (2.9, 0.5, 0.12), (2.2, 0.2, 0.09)))
            tilt = rot(x=rnd.uniform(-0.6, 0.6), y=rnd.uniform(-0.6, 0.6), z=rnd.uniform(0, 6.28))
            for j in range(5):
                petal_leaf(S, rnd, Matrix.Translation(o) @ tilt @ rot(z=j * 1.2566), rnd.uniform(0.045, 0.065), col)


def feather_twig(rnd, L, frond, n, flowers=0.0, gain=(1, 1, 1), sat=1.0):
    """rain tree and flame tree: doubly pinnate leaves (jacaranda scan) all around a shoot"""
    S = Scene()
    main = stem_path(rnd, L * 0.62, 0.35 * rnd.choice((-1, 1)))
    S.tube(main, [0.0055 * L * (1 - 0.7 * i / 10) + 0.002 for i in range(11)], (0.11, 0.09, 0.06))
    side = 1
    for i in range(n):
        t = 0.10 + 0.9 * i / n
        p, a = along(main, t)
        side = -side
        S.leaf(rnd.choice(SPRITES["feather"]), Matrix.Translation(p + Vector((0, 0, rnd.uniform(-0.1, 0.06)))) @ rot(z=a - side * rnd.uniform(0.65, 1.35), x=rnd.uniform(-0.2, 0.3), y=rnd.uniform(-0.45, 0.45)),
               frond * rnd.uniform(0.8, 1.15) * (1 - 0.2 * t), bright(rnd, 0.72, 1.15), gain, sat, bend=rnd.uniform(0.3, 0.9), fold=0.12, nl=6, width=1.15)
    p, a = along(main, 0.999)
    for k in range(4):
        S.leaf(rnd.choice(SPRITES["feather"]), Matrix.Translation(p) @ rot(z=a + (k - 1.5) * 0.5, x=rnd.uniform(-0.1, 0.3)), frond * rnd.uniform(0.7, 0.95), bright(rnd, 0.85, 1.2), gain, sat,
               bend=rnd.uniform(0.3, 0.8), fold=0.12, nl=6, width=1.1)
    if flowers:
        flower_heads(S, rnd, main, L, flowers)
    return S


def ball(rnd, twigs, R, n, top=None):
    """a lump of foliage for the far models, seen from the side: twigs growing out of its centre in all directions"""
    S = Scene()
    for i in range(n):
        th = 2 * math.pi * rnd.random()
        zz = rnd.uniform(-0.5, 1.0)
        rr = math.sqrt(1 - zz * zz)
        o = Vector((math.cos(th) * rr, math.sin(th) * rr, zz))          # where it sits; it grows outwards, but never straight at the camera
        d = Vector((o.x + rnd.gauss(0, 0.25), o.y + 0.25 + rnd.gauss(0, 0.25), o.z * 0.35)).normalized()
        T = rnd.choice(top if top and (o.y > -0.1 or o.z > 0.5) else twigs)
        up = Vector((rnd.uniform(-0.5, 0.5), 0.4 + rnd.uniform(-0.3, 0.3), 1.0))
        x = d.cross(up).normalized()
        z = x.cross(d).normalized()
        s = R * rnd.uniform(0.50, 0.68) / T.length
        c = o * R * 0.62 - d * R * 0.22
        if i % 3 == 0:                       # the middle: twigs lying across it, pointing anywhere
            q, a = R * 0.5 * math.sqrt(rnd.random()), rnd.uniform(0, 6.283)
            d = Vector((math.cos(a), math.sin(a), rnd.uniform(-0.2, 0.3))).normalized()
            x = d.cross(up).normalized()
            z = x.cross(d).normalized()
            c = Vector((math.cos(th) * q, math.sin(th) * q, R * rnd.uniform(-0.1, 0.45))) - d * T.length * s * 0.5
        M = Matrix(((x.x * s, d.x * s, z.x * s, c.x), (x.y * s, d.y * s, z.y * s, c.y), (x.z * s, d.z * s, z.z * s, c.z), (0, 0, 0, 1)))
        S.add(T, M)
    return S


# ---------------------------------------------------------------- pictures -> atlas

def bleed(col, a):
    """spread the colour into the transparent part, so that the mips have no dark or light fringe"""
    solid = a > 0.6
    acc, wei = np.where(solid[..., None], col, 0), solid.astype(np.float32)
    out = np.where(solid[..., None], col, 0)
    done = solid.copy()
    lv = [(acc, wei)]
    while min(lv[-1][1].shape) > 1:
        c, w = lv[-1]
        h, k = c.shape[0] // 2 * 2, c.shape[1] // 2 * 2
        lv.append((c[0:h:2, 0:k:2] + c[1:h:2, 0:k:2] + c[0:h:2, 1:k:2] + c[1:h:2, 1:k:2], w[0:h:2, 0:k:2] + w[1:h:2, 0:k:2] + w[0:h:2, 1:k:2] + w[1:h:2, 1:k:2]))
    H, W = a.shape
    for i, (c, w) in enumerate(lv[1:], 1):
        yy, xx = np.minimum(np.arange(H) >> i, c.shape[0] - 1), np.minimum(np.arange(W) >> i, c.shape[1] - 1)
        ww = w[yy][:, xx]
        new = ~done & (ww > 0)
        if new.any():
            out[new] = (c[yy][:, xx] / np.maximum(ww, 1e-6)[..., None])[new]
            done |= new
        if done.all():
            break
    return out


def outline(a, corners=8):
    """convex outline of the opaque part with few corners, in cell coordinates 0..1"""
    ys, xs = np.nonzero(a > 0.4)
    H, W = a.shape
    pts = sorted(set(zip((xs / W).round(4).tolist(), (ys / H).round(4).tolist())))

    def half(ps):
        h = []
        for p in ps:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    hull = half(pts) + half(pts[::-1])
    # remove the edge whose removal (extending its neighbours until they meet) adds the least area
    while len(hull) > corners:
        best = None
        n = len(hull)
        for i in range(n):
            p0, p1, p2, p3 = (np.array(hull[(i + k) % n]) for k in range(4))
            d1, d2 = p1 - p0, p2 - p3
            det = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(det) < 1e-9:
                continue
            r = p2 - p1
            t = (r[0] * d2[1] - r[1] * d2[0]) / det
            if t < 0:
                continue
            q = p1 + d1 * t
            area = abs((p2[0] - p1[0]) * (q[1] - p1[1]) - (p2[1] - p1[1]) * (q[0] - p1[0])) / 2
            if (q < -0.0).any() or (q > 1.0).any():
                area += 1
            if best is None or area < best[0]:
                best = (area, i, tuple(np.clip(q, 0, 1)))
        if best is None:
            break
        _, i, q = best
        i1, i2 = (i + 1) % n, (i + 2) % n
        hull = [q if k == i1 else p for k, p in enumerate(hull) if k != i2]
    return [[round(float(x), 4), round(float(y), 4)] for x, y in hull]


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-6), 1 / 2.4) - 0.055)


def save_png(arr, path):
    """rows from the bottom, values as they go into the file"""
    H, W = arr.shape[:2]
    im = bpy.data.images.new("o", W, H, alpha=True)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


CARDS_JSON = os.path.join(VEG, "cards.json")
CARDS = json.load(open(CARDS_JSON)) if os.path.exists(CARDS_JSON) else {}


def atlas(name, W, H, cells):
    """cells: (cell name, scene, x0, y0, size x, size y in metres, pixel rectangle x y w h from the bottom left)"""
    if ONLY and name not in ONLY:
        return
    col, nor = np.zeros((H, W, 4), np.float32), np.zeros((H, W, 4), np.float32)
    nor[..., :] = (0.5, 0.5, 1, 1)
    CARDS[name] = {}
    for cn, S, x0, y0, sx, sy, (px, py, pw, ph) in cells:
        c, n = S.render(f"{name}_{cn}", x0, y0, sx, sy, pw, ph)
        a = c[..., 3]
        rgb = c[..., :3] / np.maximum(a, 1e-3)[..., None]
        m = 4       # nothing at the edge of a cell: the neighbour would bleed in
        edge = np.zeros_like(a)
        edge[m:-m, m:-m] = 1
        a = a * edge
        rgb = bleed(rgb, a)
        nn = n[..., :3] / np.maximum(n[..., 3], 1e-3)[..., None]
        nn = bleed(nn, a) * 2 - 1
        nn[..., 2] = np.abs(nn[..., 2]) + 0.25          # softer: the crown is lit by the normals of the mesh, the card adds the leaves
        nn /= np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-6)
        col[py:py + ph, px:px + pw, :3] = srgb(rgb)
        col[py:py + ph, px:px + pw, 3] = a
        nor[py:py + ph, px:px + pw, :3] = nn * 0.5 + 0.5
        CARDS[name][cn] = {"uv": [px / W, py / H, (px + pw) / W, (py + ph) / H], "size": [sx, sy], "origin": [x0, y0], "hull": outline(a), "fill": round(float((a > 0.4).mean()), 3)}
        lin = rgb[a > 0.5].mean(0)
        print("CARD", name, cn, "fill", CARDS[name][cn]["fill"], "albedo", [round(float(v), 3) for v in lin], flush=True)
    save_png(col, os.path.join(VEG, f"T_Card_{name}.png"))
    save_png(nor, os.path.join(VEG, f"T_Card_{name}_N.png"))
    json.dump(CARDS, open(CARDS_JSON, "w"), indent=1)


def tree_atlas(name, res, make, L, seed, R=1.5, n_ball=90, top=None):
    """three twigs of L metres and the ball"""
    if ONLY and name not in ONLY:
        return
    rnd = random.Random(seed)
    T = []
    for i in range(3):
        S = make(rnd, i)
        S.length = L
        T.append(S)
    r = res // 2
    B = ball(rnd, T[:2] if top else T, R, n_ball, T[2:] if top else None)
    cells = [(f"t{i}", T[i], -L / 2, -0.02 * L, L, L, (r * (i % 2), r * (i // 2), r, r)) for i in range(3)]
    cells.append(("ball", B, -R * 1.02, -R * 1.02, R * 2.04, R * 2.04, (r, r, r, r)))
    atlas(name, res, res, cells)


def sprig(rnd, L, kind, leaf, n_side=5, per=3, gain=(1, 1, 1), sat=1.0, width=1.0, whorl=4, wood=(0.10, 0.08, 0.05)):
    """end of a branch with few single leaves, each turned its own way, and air between them: for the crowns seen from near"""
    S = Scene()
    main = stem_path(rnd, L * 0.74, 0.3 * rnd.choice((-1, 1)))
    S.tube(main, [0.0060 * L * (1 - 0.75 * i / 10) + 0.0015 for i in range(11)], wood)

    def one(p, a, size, z=0.0):
        S.leaf(rnd.choice(SPRITES[kind]), Matrix.Translation(p + Vector((0, 0, z))) @ rot(z=a, x=rnd.uniform(-0.55, 0.65), y=rnd.uniform(-0.95, 0.95)), size, bright(rnd, 0.68, 1.22, 0.10), gain, sat,
               bend=rnd.uniform(0.2, 1.0), fold=0.35, width=width)
    side = rnd.choice((-1, 1))
    for i in range(n_side):
        t = 0.06 + 0.88 * (i + rnd.uniform(-0.15, 0.15)) / n_side
        p, a = along(main, t)
        side = -side
        b = a - side * rnd.uniform(0.6, 1.05)
        z = rnd.uniform(-0.10, 0.12) * L
        pts = [p + (Vector((-math.sin(b), math.cos(b), 0)) * L * rnd.uniform(0.27, 0.40) * (1.15 - 0.55 * t) + Vector((0, 0, z))) * k / 5 for k in range(6)]
        S.tube(pts, [0.0028 * L * (1 - 0.1 * k) for k in range(6)], wood, 5)
        for k in range(per):
            q, _ = along(pts, 0.25 + 0.73 * k / max(per - 1, 1))
            one(q, b + (0.85 if k % 2 else -0.85) * (0.35 if k == per - 1 else 1.0) * rnd.uniform(0.7, 1.2), leaf * rnd.uniform(0.72, 1.08))
        if rnd.random() < 0.6:
            one(p, a + side * rnd.uniform(0.7, 1.1), leaf * rnd.uniform(0.6, 0.9))
    p, a = along(main, 0.999)
    for k in range(whorl):
        one(p, a + (k - (whorl - 1) / 2) * 0.75 + rnd.uniform(-0.2, 0.2), leaf * rnd.uniform(0.65, 1.0))
    return S


def sprig_atlas(name, make, L, seed, res=2048):
    """four sprigs of L metres"""
    if ONLY and name not in ONLY:
        return
    rnd = random.Random(seed)
    r = res // 2
    atlas(name, res, res, [(f"s{i}", make(rnd, i), -L / 2, -0.02 * L, L, L, (r * (i % 2), r * (i // 2), r, r)) for i in range(4)])


def frond(rnd, L, kind, n, leaflet, half, gain, sat, gaps=0.0, droop=0.5, rachis=(0.30, 0.30, 0.10), lo=0.75, hi=1.15, fwd0=1.15, fwd1=0.45, width=1.0):
    """a pinnate frond along +Y, L metres long: leaflets left and right, longest in the middle"""
    S = Scene()
    pts = [Vector((0, L * i / 20, 0.02)) for i in range(21)]
    S.tube(pts, [0.022 * (1 - 0.8 * i / 20) for i in range(21)], rachis, 5)
    for i in range(n):
        t = 0.05 + 0.95 * i / n
        for side in (-1, 1):
            if rnd.random() < gaps:
                continue
            ll = leaflet * (math.sin(math.pi * min(1, 0.16 + 0.74 * t)) ** 0.6) * (1 - 0.25 * t) * rnd.uniform(0.88, 1.06)
            ang = fwd0 + (fwd1 - fwd0) * t + rnd.uniform(-0.09, 0.09)
            S.leaf(rnd.choice(SPRITES[kind]), Matrix.Translation((side * 0.012, L * t, rnd.uniform(-0.01, 0.02))) @ rot(z=-side * ang, y=side * rnd.uniform(0.1, 0.7)), ll,
                   bright(rnd, lo, hi, 0.05), gain, sat, bend=rnd.uniform(0.2, 0.8) * droop, fold=0.4, nl=6, width=width)
    return S


def grass_strip(rnd, w, h, n, kinds, gain=(1, 1, 1), sat=1.0, dry=0.12, lean=0.5):
    """blades standing in a row, seen from the side (Y up); dense at the foot, thinning out upwards"""
    S = Scene()
    for i in range(n):
        x = (i + rnd.random()) / n * w * 1.1 - w * 0.55
        hh = h * (0.35 + 0.65 * rnd.random() ** 1.3)
        k = "dry" if rnd.random() < dry else rnd.choice(kinds)
        z = rnd.uniform(-0.1, 0.1)
        b = 0.75 + 1.8 * (z + 0.1)
        S.leaf(rnd.choice(SPRITES[k]), Matrix.Translation((x, -0.01, z)) @ rot(z=rnd.gauss(0, 0.28) * lean * 1.6, y=rnd.uniform(-1.0, 1.0)), hh, tuple(v * b for v in bright(rnd, 0.7, 1.1, 0.12)),
               gain if k != "dry" else (0.8, 0.75, 0.6), sat, bend=rnd.uniform(-0.6, 0.9), fold=0.3, nl=6, width=rnd.uniform(1.0, 1.6) * 0.09 / max(hh, 0.1) * (h / 0.35), twist=rnd.uniform(-0.8, 0.8))
    return S


def main():
    # broad evergreen leaves of 9 to 13 cm (fig, mango, breadnut): the main canopy tree
    AO_DIST[0], AO_DARK[0] = 0.18, 0.30
    tree_atlas("Fig", 2048, lambda r, i: twig(r, 1.7, "fig", 0.175, 0.034, 11 + i % 2, 0.40, layers=2, gain=(0.80, 1.05, 0.75)), 1.7, 3)
    # small round leaves of 5 to 7 cm
    tree_atlas("Small", 2048, lambda r, i: twig(r, 1.3, "small", 0.095, 0.021, 13 + i % 2, 0.38, layers=2, gain=(1.0, 1.0, 0.62)), 1.3, 5)
    # doubly pinnate: rain tree, flame tree
    tree_atlas("Feather", 2048, lambda r, i: feather_twig(r, 1.4, 0.50, 17 + 2 * i, gain=(0.75, 0.95, 0.65)), 1.4, 7, n_ball=110)
    tree_atlas("Flame", 2048, lambda r, i: feather_twig(r, 1.4, 0.44, 15, flowers=(0.35, 1.0, 1.9)[i], gain=(0.75, 0.95, 0.65)), 1.4, 9, n_ball=110, top=True)
    # soft toothed leaves: shrubs, saplings
    tree_atlas("Heart", 2048, lambda r, i: twig(r, 1.1, "heart", 0.115, 0.036, 9 + i % 2, 0.38, layers=2, gain=(0.62, 0.74, 0.6)), 1.1, 11)
    # bougainvillea: green twigs that end in clouds of magenta bracts
    tree_atlas("Bract", 1024, lambda r, i: bract_twig(r, i), 1.0, 13, top=True)
    # small leathery leaves in whorls at the ends of the shoots
    tree_atlas("Mangrove", 2048, lambda r, i: twig(r, 1.2, "mangrove", 0.095, 0.030, 11, 0.34, whorl=6, layers=2, gain=(0.42, 0.62, 0.30), sat=1.25), 1.2, 15)
    # the same species near by: single leaves instead of whole branches
    AO_DIST[0], AO_DARK[0] = 0.07, 0.50
    sprig_atlas("FigS", lambda r, i: sprig(r, 0.95, "fig", 0.215, 9, 5, (0.80, 1.05, 0.75)), 0.95, 103)
    sprig_atlas("SmallS", lambda r, i: sprig(r, 0.80, "small", 0.155, 10, 5, (1.0, 1.0, 0.62), width=0.74), 0.80, 105)
    sprig_atlas("HeartS", lambda r, i: sprig(r, 0.75, "heart", 0.150, 8, 4, (0.62, 0.74, 0.6), width=0.85), 0.75, 111)
    sprig_atlas("MangroveS", lambda r, i: sprig(r, 0.70, "mangrove", 0.130, 10, 5, (0.42, 0.62, 0.30), 1.25, whorl=6), 0.70, 115)
    sprig_atlas("FeatherS", lambda r, i: feather_twig(r, 1.0, 0.44, 6 + i % 2, gain=(0.75, 0.95, 0.65)), 1.0, 107)
    sprig_atlas("FlameS", lambda r, i: feather_twig(r, 1.0, 0.42, 6, flowers=(0.0, 0.2, 0.55, 1.0)[i], gain=(0.75, 0.95, 0.65)), 1.0, 109)
    sprig_atlas("BractS", bract_sprig, 0.80, 113)
    # palm: four fronds side by side (green, green with gaps, yellowing, dead)
    AO_DIST[0], AO_DARK[0] = 0.08, 0.45
    rnd = random.Random(21)
    L, half = 5.4, 0.72
    if not ONLY or "Palm" in ONLY:
        fr = [frond(rnd, L * 0.94, "blade", 92, 0.98, half, (0.62, 0.80, 0.42), 1.25, width=1.25),
              frond(rnd, L * 0.94, "blade", 88, 0.95, half, (0.74, 0.88, 0.42), 1.2, gaps=0.10, width=1.2),
              frond(rnd, L * 0.94, "blade", 80, 0.92, half, (1.35, 1.08, 0.42), 1.1, gaps=0.2, width=1.15),
              frond(rnd, L * 0.94, "dry", 70, 0.80, half, (0.42, 0.33, 0.23), 1.0, gaps=0.25, droop=1.5, rachis=(0.16, 0.11, 0.06), fwd0=0.9, fwd1=0.35)]
        atlas("Palm", 2048, 2048, [(f"f{i}", S, -half, 0.0, 2 * half, L, (512 * i, 0, 512, 2048)) for i, S in enumerate(fr)])
    # tree fern: every pinna is a whole scanned fern frond; next to it two single fronds for ground ferns
    if not ONLY or "Fern" in ONLY:
        fr = [frond(rnd, 2.0, "fern", 26, 0.52, 0.5, (0.85, 1.0, 0.75), 1.05, width=1.5, fwd0=1.35, fwd1=0.7, rachis=(0.12, 0.09, 0.04)),
              frond(rnd, 2.0, "fern", 24, 0.48, 0.5, (0.95, 1.05, 0.7), 1.05, width=1.5, gaps=0.08, fwd0=1.3, fwd1=0.7, rachis=(0.12, 0.09, 0.04))]
        atlas("Fern", 1024, 1024, [(f"f{i}", S, -0.5, 0.0, 1.0, 2.0, (512 * i, 0, 512, 1024)) for i, S in enumerate(fr)])
    # grass: short lawn, long grass, dry grass, cane
    if not ONLY or "Grass" in ONLY:
        AO_DIST[0], AO_DARK[0] = 0.05, 0.35
        cells = [("lawn", grass_strip(rnd, 0.8, 0.24, 430, ["blade"], (0.62, 0.86, 0.42), 1.25, dry=0.03), -0.4, 0.0, 0.8, 0.25, (0, 0, 1024, 304)),
                 ("long", grass_strip(rnd, 0.9, 0.62, 300, ["blade"], (0.66, 0.86, 0.42), 1.2, dry=0.07, lean=0.8), -0.45, 0.0, 0.9, 0.62, (0, 320, 1024, 704)),
                 ("dry", grass_strip(rnd, 0.9, 0.62, 260, ["blade", "dry"], (1.25, 1.02, 0.55), 0.9, dry=0.55, lean=0.8), -0.45, 0.0, 0.9, 0.62, (1024, 320, 1024, 704)),
                 ("lawndry", grass_strip(rnd, 0.8, 0.24, 380, ["blade", "dry"], (1.15, 1.0, 0.55), 0.95, dry=0.4), -0.4, 0.0, 0.8, 0.25, (1024, 0, 1024, 304))]
        atlas("Grass", 2048, 1024, cells)
    print("CARDS_DONE", flush=True)


def bract_sprig(rnd, i):
    """end of a bougainvillea shoot: small green leaves along it, bracts in threes in loose clusters at the ends of its side twigs"""
    L, S = 0.80, Scene()
    main = stem_path(rnd, L * 0.84, 0.45 * rnd.choice((-1, 1)))
    S.tube(main, [0.0040 * (1 - 0.07 * k) for k in range(11)], (0.13, 0.12, 0.06))

    def cluster(c, n):
        col = rnd.choice(((1.9, 0.22, 1.5), (2.2, 0.3, 1.6), (1.6, 0.15, 1.35)))
        for _ in range(n):
            o, q = c + Vector((rnd.gauss(0, 0.030), rnd.gauss(0, 0.030), rnd.uniform(-0.01, 0.05))), rnd.uniform(0, 6.283)
            for j in range(3):
                S.leaf(rnd.choice(SPRITES["bract"]), Matrix.Translation(o) @ rot(z=j * 2.09 + q, x=rnd.uniform(-0.2, 0.8)), rnd.uniform(0.036, 0.050), bright(rnd, 0.55, 1.3, 0.04), col, 0.0, bend=0.4, nl=3)
    side = 1
    for k in range(12):
        t = 0.05 + 0.92 * k / 12
        p, a = along(main, t)
        side = -side
        b = a - side * rnd.uniform(0.55, 1.1)
        dr = Vector((-math.sin(b), math.cos(b), rnd.uniform(-0.2, 0.25)))
        pts = [p + dr * L * rnd.uniform(0.18, 0.32) * (1.1 - 0.5 * t) * j / 5 for j in range(6)]
        S.tube(pts, [0.0018] * 6, (0.13, 0.12, 0.06), 4)
        for j in range(4):
            q, _ = along(pts, 0.15 + 0.80 * j / 3)
            S.leaf(rnd.choice(SPRITES["heart"]), Matrix.Translation(q) @ rot(z=b + (0.9 if j % 2 else -0.9) * rnd.uniform(0.6, 1.2), x=rnd.uniform(-0.5, 0.6), y=rnd.uniform(-0.8, 0.8)),
                   rnd.uniform(0.060, 0.095), bright(rnd, 0.62, 1.25, 0.10), (0.58, 0.76, 0.5), 1.0, bend=rnd.uniform(0.2, 0.9), fold=0.35, width=0.8)
        if rnd.random() < (0.0, 0.25, 0.55, 0.85)[i] * (0.45 + 0.75 * t):
            cluster(pts[-1], rnd.randint(3, 6))
    if i:
        cluster(along(main, 0.999)[0], 4 + 2 * i)
    return S


def bract_twig(rnd, i):
    S = twig(rnd, 1.0, "heart", 0.075, 0.045, 8, 0.36, layers=1, gain=(0.55, 0.7, 0.5))
    n = (12, 55, 120)[i]
    for k in range(n):
        c = Vector((rnd.uniform(-0.38, 0.38), rnd.uniform(0.18, 0.92), rnd.uniform(0.0, 0.08)))
        if (c.x / 0.42) ** 2 + ((c.y - 0.52) / 0.45) ** 2 > 1:
            continue
        col = rnd.choice(((1.9, 0.22, 1.5), (2.2, 0.3, 1.6), (1.6, 0.15, 1.35)))
        for q in range(rnd.randint(3, 5)):
            o = c + Vector((rnd.gauss(0, 0.02), rnd.gauss(0, 0.02), rnd.uniform(0, 0.02)))
            for j in range(3):
                S.leaf(rnd.choice(SPRITES["bract"]), Matrix.Translation(o) @ rot(z=j * 2.09 + q, x=rnd.uniform(-0.1, 0.7)), rnd.uniform(0.032, 0.045), bright(rnd, 0.7, 1.25, 0.03), col, 0.0, bend=0.4, nl=3)
    return S


main()
