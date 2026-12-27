"""Pictures of whole trees for the farthest model (from about 700 m): two sides and the top of every tree, 6 triangles per tree.

The trees of build_vegetation.py are rendered with the colours of their materials in build_level.py (card_material, bark_material) but
without light, so the last model is lit by the game exactly like the one before it. Writes to Tools/out/veg:
  T_TreeCards.png     colour (before the shade per tree), alpha = covered
  T_TreeCards_N.png   normal in the space of the tree (n * 0.5 + 0.5), alpha = sky light
  treecards.json      place of each picture and of the crown, read by build_vegetation.py (LOD 4)

Usage: blender -b -P make_tree_cards.py     (after make_veg_cards.py and fetch_polyhaven.py, before build_vegetation.py)
"""
import ast
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
VEG = os.path.join(HERE, "out", "veg")
PX, OVER, COLS = 256, 3, 8
TREES = ["SM_Palm_A", "SM_Palm_B", "SM_Palm_C", "SM_Palm_D", "SM_RainTree_A", "SM_RainTree_B", "SM_RainTree_C", "SM_Kapok", "SM_FlameTree",
         "SM_Mangrove_A", "SM_Mangrove_B", "SM_Mangrove_C"]

src = open(os.path.join(HERE, "build_vegetation.py"), encoding="utf-8").read()
V = {"__name__": "build_vegetation", "__file__": os.path.join(HERE, "build_vegetation.py")}
_argv, sys.argv = sys.argv, ["x"]
exec(compile(src[:src.rindex("\nmain()")], "build_vegetation.py", "exec"), V)
sys.argv = _argv
V["reset"]()

# tints of the materials, from build_level.py so that they cannot drift apart
tree = ast.parse(open(os.path.join(HERE, "..", "Content", "Python", "build_level.py"), encoding="utf-8").read())
TINT = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "CARD_TINT")


def lin(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - 0.055)


def mean_colour(pic):
    im = bpy.data.images.load(os.path.join(HERE, "..", "Downloads", "polyhaven", pic, pic + "_diff_2k.jpg"), check_existing=True)
    im.scale(64, 64)
    a = np.empty(64 * 64 * 4, np.float32)
    im.pixels.foreach_get(a)
    return lin(a.reshape(-1, 4)[:, :3]).mean(0)


BARK = {"M_Bark": mean_colour("bark_brown_02") * (1.25, 1.18, 1.12) * 0.85, "M_PalmTrunk": mean_colour("palm_bark") * (1.15, 1.08, 0.98) * 0.95,
        "M_Coconut": np.array((0.17, 0.15, 0.045))}


def material(name):
    """emission = picked pass: x = colour, y = normal of the mesh, z = light; chosen by the value node 'PASS'"""
    m = bpy.data.materials.new("card_" + name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    vc = N("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    sep = N("ShaderNodeSeparateColor")
    L(vc.outputs[0], sep.inputs[0])

    def scale(vec, fac):
        s = N("ShaderNodeVectorMath")
        s.operation = "SCALE"
        L(vec, s.inputs[0])
        L(fac, s.inputs["Scale"])
        return s.outputs[0]

    def mul(vec, by):
        s = N("ShaderNodeVectorMath")
        s.operation = "MULTIPLY"
        L(vec, s.inputs[0])
        if isinstance(by, tuple):
            s.inputs[1].default_value = by
        else:
            L(by, s.inputs[1])
        return s.outputs[0]

    def mix(a, b, fac):
        s = N("ShaderNodeMix")
        s.data_type = "VECTOR"
        for k, v in ((4, a), (5, b)):
            if isinstance(v, tuple):
                s.inputs[k].default_value = v
            else:
                L(v, s.inputs[k])
        if isinstance(fac, float):
            s.inputs[0].default_value = fac
        else:
            L(fac, s.inputs[0])
        return s.outputs[1]
    alpha = None
    if name.startswith("M_Card"):
        k = name[6:]
        t = N("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(VEG, f"T_Card_{k}.png"), check_existing=True)
        alpha = t.outputs[1]
        c = mul(t.outputs[0], tuple(float(v) for v in TINT[k]))
        lum = N("ShaderNodeVectorMath")
        lum.operation = "DOT_PRODUCT"
        L(c, lum.inputs[0])
        lum.inputs[1].default_value = (0.3, 0.59, 0.11)
        comb = N("ShaderNodeCombineXYZ")
        for i in range(3):
            L(lum.outputs["Value"], comb.inputs[i])
        c = mix(c, comb.outputs[0], 0.12)
        c = mul(c, mix((0.82, 0.86, 0.9), (1.1, 1.07, 0.98), sep.outputs[1]))
        mr = N("ShaderNodeMapRange")
        mr.inputs[3].default_value = 0.62
        L(sep.outputs[0], mr.inputs[0])
        c = scale(c, mr.outputs[0])
    else:
        v = N("ShaderNodeCombineXYZ")
        for i in range(3):
            v.inputs[i].default_value = float(BARK.get(name, (0.12, 0.09, 0.06))[i])
        c = scale(v.outputs[0], sep.outputs[0])
    # normal of the mesh (out of the crown), not turned towards the camera on back faces
    at = N("ShaderNodeAttribute")
    at.attribute_name = "nrm"
    nn = N("ShaderNodeVectorMath")
    nn.operation = "MULTIPLY_ADD"
    L(at.outputs["Vector"], nn.inputs[0])
    nn.inputs[1].default_value = nn.inputs[2].default_value = (0.5, 0.5, 0.5)
    li = N("ShaderNodeCombineXYZ")
    L(sep.outputs[0], li.inputs[0])
    em = N("ShaderNodeEmission")
    for k, s in (("colour", c), ("normal", nn.outputs[0]), ("light", li.outputs[0])):
        r = N("NodeReroute")
        r.name = k
        L(s, r.inputs[0])
    o = N("ShaderNodeOutputMaterial")
    if alpha is None:
        L(em.outputs[0], o.inputs[0])
    else:
        gt = N("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = 0.33
        L(alpha, gt.inputs[0])
        tr, mx = N("ShaderNodeBsdfTransparent"), N("ShaderNodeMixShader")
        L(gt.outputs[0], mx.inputs[0])
        L(tr.outputs[0], mx.inputs[1])
        L(em.outputs[0], mx.inputs[2])
        L(mx.outputs[0], o.inputs[0])
    em.name = "EM"
    return m


sc = bpy.context.scene
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
cam.data.type = "ORTHO"
cam.data.clip_end = 500
bpy.context.collection.objects.link(cam)
sc.camera = cam
sc.render.engine = "CYCLES"
sc.cycles.samples = 1
sc.cycles.use_denoising = False
sc.cycles.pixel_filter_type = "BOX"
sc.cycles.filter_width = 0.01
sc.cycles.transparent_max_bounces = 128
sc.cycles.max_bounces = 0
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = PX * OVER
sc.view_settings.view_transform = "Raw"
sc.render.image_settings.file_format = "OPEN_EXR"
sc.render.image_settings.color_mode = "RGBA"
sc.render.image_settings.color_depth = "32"


def shot(kind):
    for m in bpy.data.materials:
        if m.name.startswith("card_"):
            nt = m.node_tree
            nt.links.new(nt.nodes[kind].outputs[0], nt.nodes["EM"].inputs[0])
    f = os.path.join(VEG, "_shot.exr")
    sc.render.filepath = f
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(f)
    n = PX * OVER
    a = np.empty(n * n * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    os.remove(f)
    a = a.reshape(n, OVER * PX, 4)
    a[..., :3] *= a[..., 3:] > 0.5
    a[..., 3] = a[..., 3] > 0.5
    a = a.reshape(PX, OVER, PX, OVER, 4).mean((1, 3))
    return a[..., :3] / np.maximum(a[..., 3:], 1e-6), a[..., 3]


def spread(c, a):
    """colour runs out into the empty pixels, no dark edge in the small mips"""
    c, w = c * (a[..., None] > 0), (a > 0).astype(np.float32)
    mean = c.reshape(-1, 3).sum(0) / max(w.sum(), 1)
    for _ in range(24):
        cs = sum(np.roll(c * w[..., None], s, ax) for s in (1, -1) for ax in (0, 1))
        ws = sum(np.roll(w, s, ax) for s in (1, -1) for ax in (0, 1))
        new = (w == 0) & (ws > 0)
        c[new] = cs[new] / ws[new][:, None]
        w[new] = 1
    c[w == 0] = mean
    return c


rows = -(-len(TREES) * 3 // COLS)
H = 1024 if rows * PX <= 1024 else 2048
W = COLS * PX
col, nrm = np.zeros((H, W, 4), np.float32), np.zeros((H, W, 4), np.float32)
nrm[..., :3] = 0.5
info, k = {}, 0
for name in TREES:
    b = V["PLANTS"][name][0](2)
    v = np.array(b.v)
    me = bpy.data.meshes.new(name)
    me.from_pydata(b.v, [], b.f)
    me.uv_layers.new(name="U").data.foreach_set("uv", np.asarray(b.uv, np.float32).ravel())
    me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.asarray([(*q, 1) for q in b.c], np.float32).ravel())
    me.attributes.new("nrm", "FLOAT_VECTOR", "CORNER").data.foreach_set("vector", np.asarray(b.n, np.float32).ravel())
    for s in b.slots:
        me.materials.append(bpy.data.materials.get("card_" + s) or material(s))
    me.polygons.foreach_set("material_index", b.m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    lo, hi = v.min(0), v.max(0)
    crown = v[v[:, 2] > lo[2] + (hi[2] - lo[2]) * 0.6]
    cx, cy = float(crown[:, 0].mean()), float(crown[:, 1].mean())
    mid, size = (lo + hi) / 2, float((hi - lo).max()) * 1.04
    cam.data.ortho_scale = size
    views = {}
    for kind, pos, rot in (("front", (mid[0], lo[1] - 50, mid[2]), Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))),          # looks along +Y
                           ("side", (hi[0] + 50, mid[1], mid[2]), Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))),             # looks along -X
                           ("top", (mid[0], mid[1], hi[2] + 50), Matrix.Identity(3))):
        cam.matrix_world = Matrix.Translation(Vector([float(q) for q in pos])) @ rot.to_4x4()
        x0, y0 = k % COLS * PX, k // COLS * PX
        c, a = shot("colour")
        n_, _ = shot("normal")
        l_, _ = shot("light")
        n_ = spread(n_, a) * 2 - 1
        n_ /= np.maximum(np.linalg.norm(n_, axis=2, keepdims=True), 1e-3)
        col[y0:y0 + PX, x0:x0 + PX, :3] = srgb(np.clip(spread(c, a), 0, 1))
        col[y0:y0 + PX, x0:x0 + PX, 3] = a
        nrm[y0:y0 + PX, x0:x0 + PX, :3] = n_ * 0.5 + 0.5
        nrm[y0:y0 + PX, x0:x0 + PX, 3] = spread(l_, a)[..., 0]
        views[kind] = [x0 / W, y0 / H, (x0 + PX) / W, (y0 + PX) / H]
        print("CARD", name, kind, "cover %.2f" % a.mean(), "mean", c[a > 0.5].mean(0).round(3), flush=True)
        k += 1
    info[name] = {"views": views, "lo": lo.tolist(), "hi": hi.tolist(), "mid": mid.tolist(), "size": size, "crown": [cx, cy],
                  "top": float(np.quantile(crown[:, 2], 0.55))}
    bpy.data.objects.remove(ob, do_unlink=True)

sc.view_settings.view_transform = "Raw"
for arr, f in ((col, "T_TreeCards.png"), (nrm, "T_TreeCards_N.png")):
    im = bpy.data.images.new(f, W, H, alpha=True, float_buffer=False)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(np.clip(arr, 0, 1).ravel())
    im.filepath_raw = os.path.join(VEG, f)
    im.file_format = "PNG"
    im.save()
json.dump(info, open(os.path.join(VEG, "treecards.json"), "w"), indent=1)
print("TREECARDS_DONE", len(info), W, H)
