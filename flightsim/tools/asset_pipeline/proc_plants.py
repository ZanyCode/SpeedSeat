# Procedural plants built inside Blender (z up, metres): coconut palms, banana, tree fern,
# mangrove stilt roots. build(kind, params, tex) -> bpy object with materials whose base
# colour textures are the painted PNGs (alpha wired for the renders).
import bpy, bmesh, math, random
from mathutils import Vector, Matrix


def make_mat(name, path, alpha=True):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = bpy.data.images.load(path)
    nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha:
        nt.links.new(tn.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.8
    return m


class Builder:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.mats = []

    def mat(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def quad_strip(self, rows, uvs, mi):
        """rows: list of lists of points (each row same length); uvs same shape."""
        vs = [[self.bm.verts.new(p) for p in row] for row in rows]
        for i in range(len(rows) - 1):
            for j in range(len(rows[i]) - 1):
                f = self.bm.faces.new((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]))
                f.material_index = mi
                f.smooth = True
                for loop, (a, b) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                    loop[self.uv].uv = uvs[a][b]
        return vs

    def tube(self, path, radii, sides, mi, v_scale=1.0, u_rep=1.0, cap=False):
        rows, uvs = [], []
        length = 0.0
        for k, p in enumerate(path):
            if k > 0:
                length += (p - path[k - 1]).length
            t = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
            a = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0))
            x = t.cross(a).normalized()
            y = t.cross(x)
            row, urow = [], []
            for s in range(sides + 1):
                ang = 2 * math.pi * s / sides
                row.append(p + (x * math.cos(ang) + y * math.sin(ang)) * radii[k])
                urow.append((u_rep * s / sides, length * v_scale))
            rows.append(row)
            uvs.append(urow)
        self.quad_strip(rows, uvs, mi)

    def leaf(self, base, direction, length, width, droop, mi, segs=6, fold=0.25, twist=0.0, width_prof=None,
             side_curl=0.0):
        """Blade along a drooping arc. 3 vertices across (V fold): u 0 / 0.5 / 1, v 1 (base) .. 0 (tip)."""
        d = Vector(direction).normalized()
        horiz = Vector((d.x, d.y, 0))
        if horiz.length < 1e-4:
            horiz = Vector((1, 0, 0))
        horiz.normalize()
        across = Vector((-horiz.y, horiz.x, 0))
        rows, uvs = [], []
        p = Vector(base)
        vel = d * (length / segs)
        g = Vector((0, 0, -droop * length * 2.0 / (segs * segs)))
        for s in range(segs + 1):
            t = s / segs
            w = width * (width_prof(t) if width_prof else math.sin(math.pi * min(1.0, 0.1 + t)) ** 0.5)
            ca = math.cos(twist * t)
            sa = math.sin(twist * t)
            ac = across * ca + Vector((0, 0, 1)) * sa
            down = Vector((0, 0, -1)) * (fold * w + side_curl * w * t)
            rows.append([p - ac * w * 0.5 + down, p.copy(), p + ac * w * 0.5 + down])
            uvs.append([(0.0, 0.02 + 0.96 * t), (0.5, 0.02 + 0.96 * t), (1.0, 0.02 + 0.96 * t)])
            p = p + vel
            vel = vel + g
        self.quad_strip(rows, uvs, mi)

    def sphere(self, c, r, mi, uvc=(0.5, 0.5)):
        res = bmesh.ops.create_icosphere(self.bm, subdivisions=1, radius=r, matrix=Matrix.Translation(c))
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.material_index = mi
            f.smooth = True
            for l in f.loops:
                l[self.uv].uv = uvc

    def to_object(self, name):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        for m in self.mats:
            me.materials.append(m)
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        return o


def palm(p, tex):
    rng = random.Random(p.get("seed", 1))
    b = Builder()
    bark = b.mat(make_mat("palm_bark", tex["palm_bark"], alpha=False))
    frond = b.mat(make_mat("palm_frond", tex["palm_frond"]))
    dry = b.mat(make_mat("palm_frond_dry", tex["palm_frond_dry"]))
    nut = b.mat(make_mat("coconut", tex["coconut"], alpha=False))
    H = p.get("height", 10.0)
    bend = p.get("bend", 0.25)   # horizontal offset of the crown / height
    curve = p.get("curve", 1.6)
    n = 16
    path, radii = [], []
    for i in range(n + 1):
        t = i / n
        x = bend * H * t ** curve
        z = H * t
        # slight S wiggle
        y = 0.25 * math.sin(t * 3.0 + p.get("seed", 1)) * t
        path.append(Vector((x, y, z)))
        r = 0.17 + 0.07 * (1 - t) + 0.16 * max(0.0, 1 - t * 9) ** 2
        radii.append(r)
    b.tube(path, radii, 9, bark, v_scale=0.5, u_rep=1.0)
    top = path[-1]
    tdir = (path[-1] - path[-2]).normalized()
    # crown base (boot)
    b.tube([top - tdir * 0.5, top, top + tdir * 0.35], [0.24, 0.27, 0.12], 8, bark, v_scale=0.5)
    nf = p.get("fronds", 20)
    golden = math.pi * (3 - math.sqrt(5))
    for i in range(nf):
        az = i * golden + rng.uniform(-0.15, 0.15)
        age = i / nf  # 0 young (upright) .. 1 old (hanging)
        el = math.radians(50 - 75 * age + rng.uniform(-8, 8))
        L = p.get("frond_len", 4.6) * rng.uniform(0.85, 1.1) * (0.75 + 0.35 * min(1.0, age * 2.5))
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        droop = (0.35 + 0.55 * age) * rng.uniform(0.85, 1.15)
        b.leaf(top + d * 0.15, d, L, p.get("frond_w", 1.7) * rng.uniform(0.85, 1.1), droop, frond,
               segs=7, fold=0.28, twist=rng.uniform(-0.5, 0.5),
               width_prof=lambda t: math.sin(math.pi * min(1.0, 0.12 + t * 0.95)) ** 0.6)
    for i in range(p.get("dry", 3)):
        az = rng.uniform(0, 2 * math.pi)
        d = Vector((math.cos(az) * 0.35, math.sin(az) * 0.35, -1.0))
        b.leaf(top - Vector((0, 0, 0.3)) + Vector((math.cos(az), math.sin(az), 0)) * 0.2, d,
               3.2 * rng.uniform(0.8, 1.1), 0.7, 0.05, dry, segs=4, fold=0.4)
    for i in range(p.get("nuts", 6)):
        az = rng.uniform(0, 2 * math.pi)
        b.sphere(top + Vector((math.cos(az) * 0.32, math.sin(az) * 0.32, -0.35 - rng.uniform(0, 0.25))), 0.15, nut)
    return b.to_object("palm")


def banana(p, tex):
    rng = random.Random(p.get("seed", 2))
    b = Builder()
    leaf = b.mat(make_mat("banana_leaf", tex["banana_leaf"]))
    stem = b.mat(make_mat("banana_stem", tex["palm_bark"], alpha=False))
    for s in range(p.get("stems", 3)):
        off = Vector((rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 0)) if s else Vector()
        H = rng.uniform(2.0, 3.4) * (1.0 if s == 0 else 0.75)
        b.tube([off, off + Vector((0, 0, H * 0.5)), off + Vector((0.05, 0, H))], [0.16, 0.13, 0.1], 7, stem, v_scale=0.4)
        top = off + Vector((0.05, 0, H))
        for i in range(rng.randint(6, 9)):
            az = i * 2.4 + rng.uniform(-0.3, 0.3)
            el = math.radians(rng.uniform(25, 75))
            d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
            L = rng.uniform(1.6, 2.4)
            # petiole then blade
            b.leaf(top, d, L, rng.uniform(0.5, 0.65), rng.uniform(0.5, 0.9), leaf, segs=6, fold=0.12,
                   width_prof=lambda t: (min(1.0, t * 6) ** 0.5) * (1 - max(0.0, t - 0.85) / 0.15 * 0.7),
                   twist=rng.uniform(-0.4, 0.4))
    return b.to_object("banana")


def tree_fern(p, tex):
    rng = random.Random(p.get("seed", 3))
    b = Builder()
    fern = b.mat(make_mat("fern_frond", tex["fern_frond"]))
    bark = b.mat(make_mat("fern_bark", tex["palm_bark"], alpha=False))
    H = p.get("height", 4.0)
    path = [Vector((0.15 * math.sin(t * 2) * t, 0, H * t)) for t in [i / 6 for i in range(7)]]
    b.tube(path, [0.2, 0.15, 0.13, 0.12, 0.12, 0.13, 0.16], 7, bark, v_scale=0.6)
    top = path[-1]
    for i in range(p.get("fronds", 14)):
        az = i * 2.39996 + rng.uniform(-0.2, 0.2)
        el = math.radians(rng.uniform(15, 55))
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        b.leaf(top, d, rng.uniform(2.2, 3.0), rng.uniform(1.0, 1.3), rng.uniform(0.5, 0.8), fern, segs=6, fold=0.15)
    return b.to_object("tree_fern")


def add_stilt_roots(obj, n, height, spread, radius, seed, mat_index):
    """Arching mangrove prop roots from the trunk (raised by `height`) down to the ground."""
    rng = random.Random(seed)
    b = Builder()
    for i in range(n):
        az = 2 * math.pi * i / n + rng.uniform(-0.3, 0.3)
        r_out = spread * rng.uniform(0.6, 1.1)
        h0 = height * rng.uniform(0.6, 1.0)
        pts = []
        for k in range(7):
            t = k / 6
            rr = 0.1 + r_out * t
            z = h0 * (1 - t) + 0.25 * h0 * math.sin(math.pi * t) - 0.3 * t
            pts.append(Vector((math.cos(az) * rr, math.sin(az) * rr, z)))
        b.tube(pts, [radius * (1 - 0.4 * k / 6) for k in range(7)], 5, 0, v_scale=1.0)
    rmesh = bpy.data.meshes.new("roots")
    b.bm.to_mesh(rmesh)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.from_mesh(rmesh) if False else None
    # merge: transform roots into the plant mesh with the trunk material
    off = len(bm.verts)
    bm2 = bmesh.new()
    bm2.from_mesh(rmesh)
    uv_src = bm2.loops.layers.uv.active
    uv_dst = bm.loops.layers.uv.active
    vmap = {}
    for v in bm2.verts:
        vmap[v] = bm.verts.new(v.co)
    for f in bm2.faces:
        nf = bm.faces.new([vmap[v] for v in f.verts])
        nf.material_index = mat_index
        nf.smooth = True
        for l_new, l_old in zip(nf.loops, f.loops):
            l_new[uv_dst].uv = l_old[uv_src].uv
    bm.to_mesh(obj.data)
    bm.free()
    bm2.free()


def build(kind, p, tex):
    return {"palm": palm, "banana": banana, "tree_fern": tree_fern}[kind](p, tex)
