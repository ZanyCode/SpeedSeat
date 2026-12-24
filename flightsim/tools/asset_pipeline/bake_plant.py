# Blender (4.5) background script: turns a Poly Haven plant (glTF) into game assets.
#   blender -b --factory-startup --python bake_plant.py -- <config.json> <name>
# Outputs into cfg["out"]/<name>/ :
#   mesh.json + mesh.bin   game mesh (Godot coords): pos, nrm, uv, col(r=shade, g=leaf, b=tile slot, a=sway), idx
#   tiles/*.png            512 px atlas tiles (leaf cluster cards, bark) referenced by slot names
#   imp_albedo.png / imp_normal.png   impostor sheet 8 x 4 frames (rows: elev 5/35/65 deg, row 3 col 0 = top)
import bpy, bmesh, sys, os, json, math, random
import numpy as np
import OpenImageIO as oiio
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
CFG = json.loads(os.path.expandvars(open(argv[0]).read()))  # paths may use $ASSET_WORK
NAME = argv[1]
SP = CFG["plants"][NAME]
OUT = os.path.join(CFG["out"], NAME)
os.makedirs(os.path.join(OUT, "tiles"), exist_ok=True)
TMP = os.path.join(CFG["tmp"], NAME)
os.makedirs(TMP, exist_ok=True)
rng = random.Random(SP.get("seed", 1))
np_rng = np.random.default_rng(SP.get("seed", 1))
IMP_RES = CFG.get("imp_res", 128)
TILE = 512


def log(*a):
    print("[bake]", NAME, *a, flush=True)


# ------------------------------------------------------------------ load ---
bpy.ops.wm.read_factory_settings(use_empty=True)
if SP["src"].startswith("proc:"):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import proc_plants
    proc_plants.build(SP["src"][5:], SP.get("params", {}), CFG["tex"])
else:
    bpy.ops.import_scene.gltf(filepath=SP["src"])
objs = [o for o in bpy.data.objects if o.type == "MESH"]
if "objects" in SP:
    keep = [o for o in objs if o.name in SP["objects"]]
    for o in objs:
        if o not in keep:
            bpy.data.objects.remove(o)
    objs = keep
for o in objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
if len(objs) > 1:
    bpy.ops.object.join()
obj = bpy.context.view_layer.objects.active
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for o in list(bpy.data.objects):
    if o != obj:
        bpy.data.objects.remove(o)
me = obj.data
# base at origin
co = np.zeros(len(me.vertices) * 3)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)
zmin = co[:, 2].min()
low = co[co[:, 2] < zmin + max(0.05, 0.03 * (co[:, 2].max() - zmin))]
off = Vector((low[:, 0].mean(), low[:, 1].mean(), zmin))
me.transform(Matrix.Translation(-off))
if SP.get("scale"):
    me.transform(Matrix.Scale(SP["scale"], 4))
if SP.get("roots"):
    r = SP["roots"]
    me.transform(Matrix.Translation(Vector((0, 0, r["height"]))))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import proc_plants
    wood_mi = [i for i, m in enumerate(me.materials) if not any(k in m.name for k in SP.get("leaf_mats", ["leaves"]))]
    trunk_mi = next((i for i in wood_mi if "trunk" in me.materials[i].name), wood_mi[0])
    proc_plants.add_stilt_roots(obj, r["n"], r["height"] + 0.4, r["spread"], r["radius"], 7, trunk_mi)
me.update()
co = np.zeros(len(me.vertices) * 3)
me.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)
HEIGHT = float(co[:, 2].max())
log("verts", len(co), "height", HEIGHT)

mat_names = [m.name for m in me.materials]
leaf_idx = [i for i, n in enumerate(mat_names) if any(k in n for k in SP.get("leaf_mats", ["leaves"]))]
if SP.get("all_leaf"):
    leaf_idx = list(range(len(mat_names)))
wood_idx = [i for i in range(len(mat_names)) if i not in leaf_idx]
log("mats", mat_names, "leaf", leaf_idx)

# Attach alpha maps (Poly Haven ships them separately) so renders cut leaves out.
texdir = os.path.join(os.path.dirname(SP["src"]), "textures") if not SP["src"].startswith("proc:") else ""


def alpha_files(mname):
    """<mat>_alpha*, else the alpha map of the longest material-name prefix
    (wild_rooibos_bush_leaves -> wild_rooibos_bush_alpha_2k.png)."""
    if not os.path.isdir(texdir):
        return []
    fs = [f for f in os.listdir(texdir) if "_alpha" in f]
    exact = [f for f in fs if f.startswith(mname + "_alpha")]
    if exact or not SP.get("alpha_prefix"):
        return exact
    pre = sorted([f for f in fs if mname.startswith(f.split("_alpha")[0])], key=lambda f: -len(f.split("_alpha")[0]))
    return pre[:1]


for m in me.materials:
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        continue
    cand = alpha_files(m.name)
    if cand:
        img = bpy.data.images.load(os.path.join(texdir, cand[0]))
        img.colorspace_settings.name = "Non-Color"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img
        # reuse the UV of the base colour texture
        base = bsdf.inputs["Base Color"].links
        if base and base[0].from_node.type == "TEX_IMAGE" and base[0].from_node.inputs["Vector"].links:
            nt.links.new(base[0].from_node.inputs["Vector"].links[0].from_socket, tn.inputs["Vector"])
        nt.links.new(tn.outputs["Color"], bsdf.inputs["Alpha"])
        m.blend_method = "CLIP" if hasattr(m, "blend_method") else None
    # no translucency glow / sss in the albedo-ish render
    # Pure diffuse under the white sky: no Fresnel rims / sheen / translucency glow.
    for inp in ("Transmission Weight", "Subsurface Weight", "Specular IOR Level", "Coat Weight", "Sheen Weight", "Metallic"):
        if inp in bsdf.inputs:
            for l in list(bsdf.inputs[inp].links):
                nt.links.remove(l)
            bsdf.inputs[inp].default_value = 0.0
    if "Roughness" in bsdf.inputs:
        for l in list(bsdf.inputs["Roughness"].links):
            nt.links.remove(l)
        bsdf.inputs["Roughness"].default_value = 1.0


def base_color_texture_path(m):
    bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf and bsdf.inputs["Base Color"].links:
        n = bsdf.inputs["Base Color"].links[0].from_node
        while n.type != "TEX_IMAGE" and n.inputs and any(i.links for i in n.inputs):
            n = next(i.links[0].from_node for i in n.inputs if i.links)
        if n.type == "TEX_IMAGE":
            return bpy.path.abspath(n.image.filepath)
    return None


# ---------------------------------------------------------------- render ---
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = CFG.get("samples", 24)
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 3
scene.cycles.diffuse_bounces = 2
scene.cycles.transparent_max_bounces = 16
scene.render.film_transparent = True
scene.render.image_settings.file_format = "OPEN_EXR"
scene.render.image_settings.color_depth = "32"
scene.view_settings.view_transform = "Standard"
scene.render.threads_mode = "AUTO"
world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (1, 1, 1, 1)
bg.inputs[1].default_value = 1.0

cam_data = bpy.data.cameras.new("cam")
cam_data.type = "ORTHO"
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam

normal_mat = bpy.data.materials.new("normal_override")
normal_mat.use_nodes = True
nt = normal_mat.node_tree
nt.nodes.clear()
geo = nt.nodes.new("ShaderNodeNewGeometry")
mapn = nt.nodes.new("ShaderNodeVectorMath")
mapn.operation = "MULTIPLY_ADD"
mapn.inputs[1].default_value = (0.5, 0.5, 0.5)
mapn.inputs[2].default_value = (0.5, 0.5, 0.5)
emi = nt.nodes.new("ShaderNodeEmission")
outn = nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(geo.outputs["Normal"], mapn.inputs[0])
nt.links.new(mapn.outputs[0], emi.inputs["Color"])
nt.links.new(emi.outputs[0], outn.inputs["Surface"])


def look(cam_obj, target, direction, up):
    d = Vector(direction).normalized()
    cam_obj.location = Vector(target) + d * 200.0
    z = d  # camera looks along -Z
    x = Vector(up).cross(z).normalized()
    y = z.cross(x)
    cam_obj.matrix_world = Matrix((
        (x.x, y.x, z.x, cam_obj.location.x),
        (x.y, y.y, z.y, cam_obj.location.y),
        (x.z, y.z, z.z, cam_obj.location.z),
        (0, 0, 0, 1)))
    cam_obj.data.clip_start = 1.0
    cam_obj.data.clip_end = 400.0


def render(path, res, override=None):
    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.view_layers[0].material_override = override
    scene.cycles.samples = 2 if override is not None else CFG.get("samples", 24)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    buf = oiio.ImageBuf(path)
    a = buf.get_pixels(oiio.FLOAT)
    return np.asarray(a).reshape(res, res, -1)


def to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def dilate(rgb, alpha, iters=24):
    """Bleed colour into transparent texels (no dark fringes under mipmapping)."""
    rgb = rgb.copy()
    mask = alpha > 0.02
    for _ in range(iters):
        if mask.all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros(mask.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            m2 = np.roll(np.roll(mask, dy, 0), dx, 1)
            c2 = np.roll(np.roll(rgb, dy, 0), dx, 1)
            acc += c2 * m2[..., None]
            cnt += m2
        grow = (~mask) & (cnt > 0)
        rgb[grow] = acc[grow] / cnt[grow][:, None]
        mask = mask | grow
    rgb[~mask] = rgb[mask].mean(0) if mask.any() else 0.3
    return rgb


def down(img, f):
    h, w = img.shape[:2]
    return img.reshape(h // f, f, w // f, f, -1).mean((1, 3))


def save_png(path, arr):
    arr = (np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w, c = arr.shape
    spec = oiio.ImageSpec(w, h, c, oiio.UINT8)
    o = oiio.ImageOutput.create(path)
    o.open(path, spec)
    o.write_image(arr)
    o.close()


# Bounding sphere (for the impostor quad): centre = bbox centre.
bb_min = co.min(0)
bb_max = co.max(0)
centre = (bb_min + bb_max) * 0.5
radius = float(np.max(np.linalg.norm(co - centre, axis=1))) * 1.02
# Tight half extents are nicer than the sphere: use the max of xy radius and z half height.
half = float(max(np.max(np.linalg.norm(co[:, :2] - centre[:2], axis=1)), (bb_max[2] - bb_min[2]) * 0.5)) * 1.04

if not SP.get("no_impostor"):
    ss = 2
    res = IMP_RES * ss
    sheet_c = np.zeros((IMP_RES * 4, IMP_RES * 8, 4))
    sheet_n = np.zeros((IMP_RES * 4, IMP_RES * 8, 4))
    cam_data.ortho_scale = half * 2
    frames = []
    for row, el in enumerate((5.0, 35.0, 65.0)):
        for col in range(8):
            frames.append((row, col, el, col * 45.0))
    frames.append((3, 0, 90.0, 0.0))
    for row, col, el, az in frames:
        e = math.radians(el)
        a = math.radians(az)
        # Godot-space view dir (tree -> camera): (sin a cos e, sin e, cos a cos e); Blender = (x, -z, y)
        g = Vector((math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e)))
        d = Vector((g.x, -g.z, g.y))
        up = Vector((0, 0, 1)) if el < 89 else Vector((0, 1, 0))  # top view: image up = Godot -Z = Blender +Y
        look(cam, Vector(centre), d, up)
        c = render(os.path.join(TMP, "c.exr"), res)
        n = render(os.path.join(TMP, "n.exr"), res, normal_mat)
        alpha = c[..., 3]
        rgb = c[..., :3].copy()  # OIIO returns Cycles EXR colour already straight (unassociated)
        na_ = n[..., 3]
        nb = np.where(na_[..., None] > 1e-4, n[..., :3] / np.maximum(na_[..., None], 1e-4), 0.5)
        nb = nb * 2 - 1
        ng = np.stack([nb[..., 0], nb[..., 2], -nb[..., 1]], -1)  # Blender -> Godot axes
        ng /= np.maximum(np.linalg.norm(ng, axis=-1, keepdims=True), 1e-5)
        rgb = dilate(to_srgb(rgb), alpha)
        ngd = dilate(ng * 0.5 + 0.5, alpha)
        rgb = np.flipud(rgb)  # OIIO rows top-first already; EXR from Blender is top-first too
        rgb = np.flipud(rgb)
        ca = np.concatenate([rgb, alpha[..., None]], -1)
        na = np.concatenate([ngd, alpha[..., None]], -1)
        ca = down(ca, ss)
        na = down(na, ss)
        y0, x0 = row * IMP_RES, col * IMP_RES
        sheet_c[y0:y0 + IMP_RES, x0:x0 + IMP_RES] = ca
        sheet_n[y0:y0 + IMP_RES, x0:x0 + IMP_RES] = na
        log("frame", row, col)
    save_png(os.path.join(OUT, "imp_albedo.png"), sheet_c)
    save_png(os.path.join(OUT, "imp_normal.png"), sheet_n)

# ----------------------------------------------------------- game mesh ---
bm = bmesh.new()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()
uv_layer = bm.loops.layers.uv.active

# islands of leaf faces
leaf_faces = [f for f in bm.faces if f.material_index in leaf_idx]
seen = set()
islands = []
for f in leaf_faces:
    if f.index in seen:
        continue
    stack = [f]
    seen.add(f.index)
    isl = []
    while stack:
        g = stack.pop()
        isl.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen and h.material_index in leaf_idx:
                    seen.add(h.index)
                    stack.append(h)
    islands.append(isl)
log("leaf islands", len(islands))

slots = []  # tile names in this plant's order; the packer maps them to atlas slots


def slot(name):
    if name not in slots:
        slots.append(name)
    return slots.index(name)


verts_out = []   # (pos, nrm, uv, col)
idx_out = []


def gpos(v):
    return (v[0], v[2], -v[1])


def add_tri(a, b, c):
    base = len(verts_out)
    verts_out.extend([a, b, c])
    # Blender CCW front -> Godot CW front: swap winding
    idx_out.extend([base, base + 2, base + 1])


crown_c = None
mode = SP.get("leaf_mode", "cards")
if islands and mode == "cards":
    cent = np.array([sum((f.calc_center_median() for f in isl), Vector()) / len(isl) for isl in islands])
    nrm = np.array([sum((f.normal * f.calc_area() for f in isl), Vector()).normalized() for isl in islands])
    crown_c = cent.mean(0)
    crown_c[2] = (cent[:, 2].min() + cent[:, 2].max()) * 0.5
    K = min(SP.get("cards", 450), len(cent))
    pts = cent
    if len(pts) > 30000:
        pts = pts[np_rng.choice(len(pts), 30000, replace=False)]
    ctr = pts[np_rng.choice(len(pts), K, replace=False)].copy()
    for it in range(18):
        d2 = ((pts[:, None, :] - ctr[None, :, :]) ** 2).sum(-1)
        lab = d2.argmin(1)
        for k in range(K):
            m = lab == k
            if m.any():
                ctr[k] = pts[m].mean(0)
    d2 = ((cent[:, None, :] - ctr[None, :, :]) ** 2).sum(-1)
    lab = d2.argmin(1)
    rad = np.array([np.sqrt(d2[lab == k, k].mean()) if (lab == k).any() else 0 for k in range(K)])
    D = float(np.median(rad[rad > 0])) * SP.get("card_scale", 2.6)
    log("cards", K, "card size", D)
    # render cluster tiles
    variants = SP.get("card_tiles", 2)
    order = np.argsort(np.abs(rad - np.median(rad)))
    picks = []
    for k in order:
        if len(picks) >= variants:
            break
        if (lab == k).sum() >= 3 and all(np.linalg.norm(ctr[k] - ctr[p]) > D for p in picks):
            picks.append(int(k))
    cam_data.ortho_scale = D
    for vi, k in enumerate(picks):
        c0 = Vector(ctr[k])
        rdir = Vector(ctr[k] - crown_c)
        rdir.z = max(rdir.z, 0.0) + 0.3 * rdir.length
        rdir.normalize()
        # Copy of the plant with only faces near this cluster.
        tmp = obj.copy()
        tmp.data = obj.data.copy()
        scene.collection.objects.link(tmp)
        bm2 = bmesh.new()
        bm2.from_mesh(tmp.data)
        kill = [f for f in bm2.faces if (f.calc_center_median() - c0).length > D * 0.55]
        bmesh.ops.delete(bm2, geom=kill, context="FACES")
        bm2.to_mesh(tmp.data)
        bm2.free()
        obj.hide_render = True
        up = Vector((0, 0, 1)) if abs(rdir.z) < 0.95 else Vector((0, 1, 0))
        look(cam, c0, rdir, up)
        c = render(os.path.join(TMP, "t.exr"), TILE)
        alpha = c[..., 3]
        rgb = c[..., :3].copy()  # OIIO returns Cycles EXR colour already straight (unassociated)
        rgb = dilate(to_srgb(rgb), alpha, 64)
        # Soft circular falloff so card corners never show hard edges.
        yy, xx = np.mgrid[0:TILE, 0:TILE] / (TILE - 1) * 2 - 1
        rr = np.sqrt(xx ** 2 + yy ** 2)
        alpha = alpha * np.clip((1.05 - rr) / 0.15, 0, 1)
        save_png(os.path.join(OUT, "tiles", f"leaf{vi}.png"), np.concatenate([rgb, alpha[..., None]], -1))
        slot(f"leaf{vi}")
        bpy.data.objects.remove(tmp)
        obj.hide_render = False
    # card geometry
    for k in range(K):
        if rad[k] <= 0:
            continue
        c0 = Vector(ctr[k])
        m = lab == k
        avg_n = Vector(nrm[m].mean(0))
        rdir = Vector(ctr[k] - crown_c)
        if rdir.length < 1e-4:
            rdir = Vector((0, 0, 1))
        rdir.normalize()
        facing = (rdir * 0.6 + (avg_n.normalized() if avg_n.length > 1e-4 else rdir) * 0.4)
        facing.z += 0.35
        facing.normalize()
        up = Vector((0, 0, 1)) if abs(facing.z) < 0.95 else Vector((0, 1, 0))
        x = up.cross(facing).normalized()
        y = facing.cross(x)
        roll = rng.uniform(-0.6, 0.6)
        x, y = x * math.cos(roll) + y * math.sin(roll), -x * math.sin(roll) + y * math.cos(roll)
        s = D * 0.5 * rng.uniform(0.85, 1.2)
        tile = slot(f"leaf{rng.randrange(len(picks))}")
        corners = [c0 - x * s - y * s, c0 + x * s - y * s, c0 + x * s + y * s, c0 - x * s + y * s]
        uvs = [(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]
        if rng.random() < 0.5:
            uvs = [(1 - u, v) for u, v in uvs]
        vv = []
        for p, uv in zip(corners, uvs):
            radial = Vector(p - Vector(crown_c))
            radial = radial.normalized() if radial.length > 1e-4 else facing
            n = (radial * 0.75 + facing * 0.25).normalized()
            # baked shade: inner / lower cards darker
            dist = (Vector(p) - Vector(crown_c)).length
            shade = 0.55 + 0.45 * min(1.0, dist / max(1e-3, (HEIGHT - crown_c[2] + 0.5))) * (0.75 + 0.25 * max(-1.0, min(1.0, radial.z)))
            sway = min(1.0, p.z / max(HEIGHT, 1e-3))
            vv.append((gpos(p), gpos(n), uv, (min(1.0, shade), 1.0, tile, sway)))
        add_tri(vv[0], vv[1], vv[2])
        add_tri(vv[0], vv[2], vv[3])
elif islands and mode == "keep":
    # small plants: keep the leaf geometry, decimated, with its own texture as one tile
    pass

# Wood (and 'keep' leaves): decimated real geometry.
wood_target = SP.get("wood_tris", 900)
bm_w = bmesh.new()
bm_w.from_mesh(me)
keep_mats = set(wood_idx) | (set(leaf_idx) if mode == "keep" else set())
bmesh.ops.delete(bm_w, geom=[f for f in bm_w.faces if f.material_index not in keep_mats], context="FACES")
if SP.get("weld"):
    bmesh.ops.remove_doubles(bm_w, verts=bm_w.verts, dist=SP["weld"])
# drop tiny twig islands (hidden inside the cards)
min_size = SP.get("twig_min", 0.0) * HEIGHT
if min_size > 0:
    bm_w.faces.ensure_lookup_table()
    seen = set()
    kill = []
    for f in bm_w.faces:
        if f.index in seen:
            continue
        stack = [f]
        seen.add(f.index)
        isl = []
        while stack:
            g = stack.pop()
            isl.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        pts = [v.co for g in isl for v in g.verts]
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        if (mx - mn).length < min_size:
            kill.extend(isl)
    bmesh.ops.delete(bm_w, geom=kill, context="FACES")
wmesh = bpy.data.meshes.new("wood")
for m in me.materials:
    wmesh.materials.append(m)
bm_w.to_mesh(wmesh)
bm_w.free()
wobj = bpy.data.objects.new("wood", wmesh)
scene.collection.objects.link(wobj)
ntri = sum(len(p.vertices) - 2 for p in wmesh.polygons)
if ntri > wood_target and ntri > 0:
    mod = wobj.modifiers.new("dec", "DECIMATE")
    mod.ratio = wood_target / ntri
    mod.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = wobj
    dg = bpy.context.evaluated_depsgraph_get()
    wev = wobj.evaluated_get(dg)
    wmesh2 = bpy.data.meshes.new_from_object(wev)
else:
    wmesh2 = wmesh
wmesh2.calc_loop_triangles()
uvl = wmesh2.uv_layers.active.data if wmesh2.uv_layers.active else None
tile_of_mat = {}
for mi, m in enumerate(wmesh2.materials):
    if m is None:
        continue
    p = base_color_texture_path(m)
    tname = "mat_" + m.name
    tile_of_mat[mi] = (tname, p, m.name in [mat_names[i] for i in leaf_idx])
wtris = 0
for lt in wmesh2.loop_triangles:
    tname, tpath, is_leaf = tile_of_mat.get(lt.material_index, ("mat_none", None, False))
    t = slot(tname)
    vv = []
    for li, vi in zip(lt.loops, lt.vertices):
        p = wmesh2.vertices[vi].co
        n = wmesh2.loops[li].normal if not lt.use_smooth else wmesh2.vertices[vi].normal
        uv = uvl[li].uv if uvl else (0, 0)
        sway = 0.0 if SP.get("static") else min(1.0, p.z / max(HEIGHT, 1e-3))
        shade = 1.0 if SP.get("static") else 0.7 + 0.3 * min(1.0, p.z / max(HEIGHT, 1e-3))
        vv.append((gpos(p), gpos(n), (uv[0], 1.0 - uv[1]), (shade, 1.0 if is_leaf else 0.0, t, sway * (0.6 if not is_leaf else 1.0))))
    add_tri(*vv)
    wtris += 1
log("wood tris", wtris, "total tris", len(idx_out) // 3)

# Tiles for the wood / kept-leaf materials: the material's own base colour (+ alpha), 512 px.
for mi, (tname, tpath, is_leaf) in tile_of_mat.items():
    if tname not in slots or tpath is None:
        continue
    buf = oiio.ImageBuf(tpath)
    nch = buf.spec().nchannels
    buf = oiio.ImageBufAlgo.resize(oiio.ImageBuf(tpath), roi=oiio.ROI(0, TILE, 0, TILE, 0, 1, 0, nch))
    px = np.asarray(buf.get_pixels(oiio.FLOAT)).reshape(TILE, TILE, -1)
    rgb = px[..., :3]
    alpha = px[..., 3] if nch >= 4 else np.ones((TILE, TILE))
    mname = tname[4:]
    cand = alpha_files(mname)
    if cand:
        ab = oiio.ImageBufAlgo.resize(oiio.ImageBuf(os.path.join(texdir, cand[0])), roi=oiio.ROI(0, TILE, 0, TILE, 0, 1, 0, 1))
        alpha = np.asarray(ab.get_pixels(oiio.FLOAT)).reshape(TILE, TILE, -1)[..., 0]
        rgb = dilate(rgb, alpha, 64)
    save_png(os.path.join(OUT, "tiles", tname + ".png"), np.concatenate([rgb, alpha[..., None]], -1))

# -------------------------------------------------------------- write ---
V = len(verts_out)
pos = np.array([v[0] for v in verts_out], np.float32)
nrmv = np.array([v[1] for v in verts_out], np.float32)
uvv = np.array([v[2] for v in verts_out], np.float32)
col = np.array([v[3] for v in verts_out], np.float32)
idx = np.array(idx_out, np.int32)
with open(os.path.join(OUT, "mesh.bin"), "wb") as f:
    for a in (pos, nrmv, uvv, col):
        f.write(a.tobytes())
    f.write(idx.tobytes())
json.dump({
    "name": NAME, "vertices": V, "indices": int(len(idx)), "tris": int(len(idx) // 3),
    "slots": slots, "height": HEIGHT,
    "imp_center": [float(centre[0]), float(centre[2]), float(-centre[1])], "imp_half": half,
    "crown": [float(crown_c[0]), float(crown_c[2]), float(-crown_c[1])] if crown_c is not None else None,
}, open(os.path.join(OUT, "mesh.json"), "w"), indent=1)
log("done", V, "verts", len(idx) // 3, "tris")
