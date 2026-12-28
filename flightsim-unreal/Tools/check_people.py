"""Finds broken figures by itself, on the baked models in Tools/out/people:
stretched triangles, skin colour on clothes, hard colour borders inside one garment. With pictures of all from four sides.

    blender -b -P Tools/check_people.py -- [--sheet folder] [--lod 0] [names]
"""
import collections
import glob
import json
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "out", "people")
STRETCH = {0: .21, 1: .32, 2: .52, 3: .95}                     # metres; the longest edge of a sound figure lies well below

SEEN = {                                                       # looked at from four sides and found right; the worst value so far, anything beyond it is reported again
    ("person_shopper", "border (colour class)"): 260,          # open shirt over another one
    ("person_stand_b", "border (colour class)"): 20, ("person_stand_b", "skin on cloth"): 20,      # dark collar in the shade of the chin
    ("person_porter", "stretched"): 2,                         # second detail level, two long thin triangles inside the trouser leg
    ("person_marshal", "stretched"): 2,                        # armpit under the vest, hands on the back
    ("person_woman_b", "skin on cloth"): 44,                   # upper arms pressed against the vest, hands folded before the belly
    ("person_sit", "stretched"): 12,                           # trousers over the bent knee, 23 cm
}
HINT = "border (brightness)"                                   # pockets, seams and folds do this too: worth a look, no fault by itself


def load(name, lod):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name + (f"_lod{lod}" if lod else "") + ".fbx"), axis_forward="X", axis_up="Z")
    o = bpy.context.selected_objects[0]
    me = o.data
    me.calc_loop_triangles()
    V = np.array([o.matrix_world @ v.co for v in me.vertices])
    n = len(me.loop_triangles)
    L, F = np.empty(n * 3, int), np.empty(n * 3, int)
    me.loop_triangles.foreach_get("loops", L)
    me.loop_triangles.foreach_get("vertices", F)
    U = np.empty(len(me.loops) * 2)
    me.uv_layers[0].data.foreach_get("uv", U)
    C = np.empty(len(me.loops) * 4)
    me.color_attributes[0].data.foreach_get("color", C)
    P = np.empty(n, int)
    me.loop_triangles.foreach_get("polygon_index", P)
    M = np.array([me.polygons[p].material_index for p in P])
    cut = np.array(["Cut" in s.material.name for s in o.material_slots])[M]
    return o, V, F.reshape(-1, 3), U.reshape(-1, 2)[L].reshape(-1, 3, 2), C.reshape(-1, 4)[L].reshape(-1, 3, 4), cut


def picture(name):
    base = max((n for n in map(lambda p: os.path.basename(p)[:-5], glob.glob(os.path.join(OUT, "*.json"))) if name == n or name.startswith(n + "_")), key=len)
    im = bpy.data.images.load(os.path.join(OUT, f"T_{base}_C.png"), check_existing=True)
    im.colorspace_settings.name = "Non-Color"
    q = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(q)
    return base, q.reshape(im.size[1], im.size[0], 4)


def check(name, lod=0):
    o, V, F, U, C, cut = load(name, lod)
    base, px = picture(name)
    info = json.load(open(os.path.join(OUT, base + ".json")))
    bad = []
    E = V[F] - V[np.roll(F, -1, 1)]
    e = np.linalg.norm(E, axis=2)
    prop = (np.abs(C[..., 3] - .8) < .01).all(1)               # hats, tools and hair, see `rough` in build_people.py: a broom stick is long
    long_ = (e.max(1) > STRETCH[lod]) & ~prop
    if long_.any():
        i = np.flatnonzero(long_)
        bad.append(("stretched", len(i), f"longest {e.max():.2f} m at {np.round(V[F[i[e[i].max(1).argmax()]]].mean(0), 2)}"))
    if lod:
        return o, bad
    # ---- colours: three points inside each triangle
    n = px.shape[0]
    w = np.array([[.6, .2, .2], [.2, .6, .2], [.2, .2, .6], [1 / 3] * 3])
    p = np.einsum("ij,njk->nik", w, U) % 1 * n
    c = px[np.clip(p[..., 1].astype(int), 0, n - 1), np.clip(p[..., 0].astype(int), 0, n - 1), :3]
    col, area = c.mean(1), np.linalg.norm(np.cross(E[:, 0], E[:, 1]), axis=1) / 2
    skin = C[..., 2].mean(1) > .5
    top, low = C[..., 0].mean(1) > .5, C[..., 1].mean(1) > .5
    cloth = (top | low) & ~cut & ~prop
    s = np.maximum(c.sum(-1), 1e-3)
    if skin.any():
        own = np.median(col[skin & ~cut], 0)
        hue = own / own.sum()
        like = (np.linalg.norm(c / s[..., None] - hue, axis=-1) < .05) & (s > .35 * own.sum())
        q = cloth & (like.mean(1) > .5)
        if area[q].sum() > .0008:
            bad.append(("skin on cloth", int(q.sum()), f"{area[q].sum() * 1e4:.0f} cm2 at {np.round(np.average(V[F[q]].mean(1), axis=0, weights=area[q]), 2)}"))
        grey = c.max(-1) - c.min(-1) < .05
        q = skin & ~cut & (grey & (s > 1.2)).all(1) & (V[F].mean(1)[:, 2] < V[:, 2].max() - .28)
        if area[q].sum() > .0015:
            bad.append(("cloth on skin", int(q.sum()), f"{area[q].sum() * 1e4:.0f} cm2 at {np.round(np.average(V[F[q]].mean(1), axis=0, weights=area[q]), 2)}"))
    # ---- borders: neighbours (same place) with other colour class or very different brightness inside one garment
    key = {}
    vid = np.array([key.setdefault(tuple(k), len(key)) for k in np.round(V / .0004).astype(int)])
    y = np.where(top[:, None], np.array([info["top"]]), np.where(low[:, None], np.array([info["low"]]), .5)) * 2
    lin = np.where(col <= .04045, col / 12.92, ((col + .055) / 1.055) ** 2.4) * np.where(cloth[:, None], y, 1)
    lum = np.log(np.maximum(lin @ np.array([.3, .6, .1]), .004))
    edge = collections.defaultdict(list)
    for i, f in enumerate(vid[F]):
        if not cut[i] and not skin[i] and not prop[i]:
            for a, b in ((0, 1), (1, 2), (2, 0)):
                edge[tuple(sorted((f[a], f[b])))].append(i)
    import build_people as BP
    up = {}
    isl = np.array(BP.islands([[up.setdefault(tuple(q), len(up)) for q in f] for f in np.round(U, 4).tolist()], len(up)))
    mean = {k: np.average(lum[isl == k], weights=area[isl == k] + 1e-9) for k in set(isl)}
    cls = top * 1 + low * 2
    run = collections.defaultdict(float)
    for (a, b), t in edge.items():
        if len(t) == 2:
            i, j = t
            d = V[F[i]].reshape(-1, 3)
            k = [q for q, v in enumerate(vid[F[i]]) if v in (a, b)]
            if len(k) != 2:
                continue
            v = d[k[0]] - d[k[1]]
            ln = np.linalg.norm(v)
            if ln and abs(v[2]) / ln > .7:                     # a border that runs down the body: seams do that, colours do not
                if cls[i] != cls[j]:
                    run["colour class"] += ln
                elif isl[i] != isl[j] and abs(mean[isl[i]] - mean[isl[j]]) > .8 and abs(lum[i] - lum[j]) > .5:
                    run["brightness"] += ln
    for k, v in run.items():
        if v > (.10 if k == "colour class" else .12):
            bad.append((f"border ({k})", round(v * 100), "cm upright"))
    return o, bad


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    sheet = a[a.index("--sheet") + 1] if "--sheet" in a else None
    names = [q for q in a if q.startswith("person_")] or sorted(os.path.basename(p)[:-4] for p in glob.glob(os.path.join(OUT, "person_*.fbx")) if "_lod" not in p)
    wrong = 0
    for n in names:
        for lod in (0, 1, 2, 3):
            o, bad = check(n, lod)
            base = picture(n)[0]
            for b in bad:
                word = "HINT" if b[0] == HINT or lod >= 2 else "SEEN" if b[1] <= SEEN.get((base, b[0]), -1) else "BAD"
                wrong += word == "BAD"
                print(word, n, f"lod{lod}", *b, flush=True)
            if lod == 0 and sheet:
                four(o, n, sheet)
    print("CHECKED", len(names), "figures,", wrong, "faults", flush=True)


def four(o, name, folder):
    """the figure from four sides, coloured as in the game"""
    from mathutils import Matrix, Vector
    base, _ = picture(name)
    info = json.load(open(os.path.join(OUT, base + ".json")))
    im = bpy.data.images.load(os.path.join(OUT, f"T_{base}_C.png"), check_existing=False)
    im.alpha_mode = "CHANNEL_PACKED"
    for s in o.material_slots:
        cut = "Cut" in s.material.name
        m = bpy.data.materials.new("c")
        m.use_nodes = True
        t = m.node_tree
        N, K = t.nodes, t.links
        b = next(q for q in N if q.type == "BSDF_PRINCIPLED")
        tx = N.new("ShaderNodeTexImage")
        tx.image = im
        v = N.new("ShaderNodeVertexColor")
        v.layer_name = o.data.color_attributes[0].name
        sp = N.new("ShaderNodeSeparateColor")
        K.new(v.outputs[0], sp.inputs[0])
        last = tx.outputs[0]
        for i, c in ((0, info["top"]), (1, info["low"])):
            x = N.new("ShaderNodeMix")
            x.data_type, x.blend_type = "RGBA", "MULTIPLY"
            K.new(sp.outputs[i], x.inputs[0])
            K.new(last, x.inputs[6])
            x.inputs[7].default_value = (*[2 * q for q in c], 1)
            last = x.outputs[2]
        K.new(last, b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = .8
        if cut:
            K.new(tx.outputs[1], b.inputs["Alpha"])
        s.material = m
    sc = bpy.context.scene
    V = np.array([o.matrix_world @ v.co for v in o.data.vertices])
    mid, h = Vector(((V.min(0) + V.max(0)) / 2).tolist()), float(max(np.ptp(V[:, 2]), .8 * np.ptp(V[:, 0]), .8 * np.ptp(V[:, 1])))
    all_ = [o]
    for k in range(1, 4):
        q = o.copy()
        sc.collection.objects.link(q)
        all_.append(q)
    M = o.matrix_world.copy()
    for k, q in enumerate(all_):
        q.matrix_world = Matrix.Translation((0, k * h * .62, 0)) @ Matrix.Rotation(k * np.pi / 2 + .25, 4, "Z") @ Matrix.Translation((-mid.x, -mid.y, -mid.z)) @ M
    if not sc.world or not sc.world.get("mine"):
        sc.world = bpy.data.worlds.new("w")
        sc.world["mine"] = 1
        sc.world.use_nodes = True
        sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.6, .68, .8, 1)
    s = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    s.data.energy = 3
    s.rotation_euler = (.7, .35, .3)
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    c.data.type, c.data.ortho_scale = "ORTHO", h * 2.5
    c.matrix_world = Matrix.Translation((6, h * .93, .3)) @ (Vector((-6, 0, -.3)).to_track_quat("-Z", "Y").to_matrix().to_4x4())
    for q in (s, c):
        sc.collection.objects.link(q)
    sc.camera = c
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = 12, True
    sc.render.resolution_x, sc.render.resolution_y = 1000, 440
    sc.render.filepath = os.path.join(folder, name + ".png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
