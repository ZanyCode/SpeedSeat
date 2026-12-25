"""Builds the tropical plant set in Blender and exports one FBX per plant.

Run:  blender -b -P Tools/build_vegetation.py -- <out_dir>
Origin at the foot of each plant, Z up, metres. Leaves are alpha-masked cards / strips using
the textures from make_veg_textures.py; material slot names tell build_level.py which
material to assign (M_Bark, M_PalmTrunk, M_LeafPalm, M_LeafCluster, M_LeafCluster2,
M_LeafFlame, M_LeafPink, M_LeafFern, M_LeafBanana, M_LeafGrass, M_Agave, M_Cactus, M_Coconut, M_Pebble, M_Shell,
M_LeafLitter). SM_GC_* are the small close-up ground cover pieces (landscape grass, around the camera only).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(os.path.dirname(__file__), "out", "vegmesh")
os.makedirs(OUT, exist_ok=True)

MAT_NAMES = ["M_Bark", "M_PalmTrunk", "M_LeafPalm", "M_LeafCluster", "M_LeafCluster2", "M_LeafFlame", "M_LeafPink",
             "M_LeafFern", "M_LeafBanana", "M_LeafGrass", "M_LeafGrassDry", "M_Agave", "M_Cactus", "M_Coconut", "M_LeafMangrove",
             "M_Pebble", "M_Shell", "M_LeafLitter", "M_BananaStem", "M_GroundGrass", "M_GroundGrassDry"]


def reset():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def mats():
    out = {}
    for n in MAT_NAMES:
        out[n] = bpy.data.materials.get(n) or bpy.data.materials.new(n)
    return out


class Builder:
    """Collects geometry per material into one bmesh with UVs."""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.slots = []
        self.face_normals = {}   # face index -> custom normal (cards: pointing out of the crown)
        self.crown = None
        self.up_normals = False  # ground grass: every normal straight up, so it is lit like the ground under it

    def slot(self, name):
        if name not in self.slots:
            self.slots.append(name)
        return self.slots.index(name)

    def face(self, verts, uvs, mat):
        vs = [self.bm.verts.new(v) for v in verts]
        f = self.bm.faces.new(vs)
        f.material_index = self.slot(mat)
        for l, uv in zip(f.loops, uvs):
            l[self.uv].uv = uv
        f.smooth = True
        return f

    def tube(self, path, radii, mat, segs=8, v_scale=1.0):
        """Generalised cylinder along a list of points."""
        rings = []
        acc = 0.0
        for i, p in enumerate(path):
            p = Vector(p)
            t = (Vector(path[min(i + 1, len(path) - 1)]) - Vector(path[max(i - 1, 0)])).normalized()
            a = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            u = t.cross(a).normalized()
            w = t.cross(u).normalized()
            if i:
                acc += (p - Vector(path[i - 1])).length
            ring = []
            for k in range(segs + 1):
                ang = 2 * math.pi * k / segs
                ring.append((p + (u * math.cos(ang) + w * math.sin(ang)) * radii[i], (k / segs, acc * v_scale)))
            rings.append(ring)
        for a, b in zip(rings, rings[1:]):
            for k in range(segs):
                self.face([a[k][0], a[k + 1][0], b[k + 1][0], b[k][0]],
                          [a[k][1], a[k + 1][1], b[k + 1][1], b[k][1]], mat)

    def strip(self, path, widths, normal_hint, mat, droop_twist=0.0):
        """Ribbon along path (frond / leaf); U across (0..1), V along (1 at base, 0 at tip)."""
        n = len(path)
        left, right = [], []
        for i, p in enumerate(path):
            p = Vector(p)
            t = (Vector(path[min(i + 1, n - 1)]) - Vector(path[max(i - 1, 0)])).normalized()
            side = t.cross(Vector(normal_hint)).normalized()
            if side.length < 1e-4:
                side = Vector((1, 0, 0))
            tw = droop_twist * i / max(n - 1, 1)
            side = Matrix.Rotation(tw, 3, t) @ side
            left.append(p - side * widths[i] / 2)
            right.append(p + side * widths[i] / 2)
        for i in range(n - 1):
            v0, v1 = 1 - i / (n - 1), 1 - (i + 1) / (n - 1)
            self.face([left[i], right[i], right[i + 1], left[i + 1]], [(0, v0), (1, v0), (1, v1), (0, v1)], mat)

    def card(self, center, size, rot, mat, uv=(0, 0, 1, 1)):
        c = Vector(center)
        hx = Vector((size / 2, 0, 0))
        hy = Vector((0, size / 2, 0))
        hx, hy = rot @ hx, rot @ hy
        u0, v0, u1, v1 = uv
        f = self.face([c - hx - hy, c + hx - hy, c + hx + hy, c - hx + hy], [(u0, v1), (u1, v1), (u1, v0), (u0, v0)], mat)
        # foliage lighting: normals point away from the crown centre (and a bit up), not along the card
        centre = self.crown if self.crown is not None else c - Vector((0, 0, size))
        n = (c - centre)
        n = (n.normalized() if n.length > 1e-4 else Vector((0, 0, 1))) + Vector((0, 0, 0.6))
        self.face_normals[len(self.bm.faces) - 1] = n.normalized()

    def sphere(self, center, r, mat, seg=6):
        path = [(center[0], center[1], center[2] - r + 2 * r * i / seg) for i in range(seg + 1)]
        radii = [max(0.001, r * math.sin(math.pi * i / seg)) for i in range(seg + 1)]
        self.tube(path, radii, mat, 6)

    def export(self, name, all_mats, sub=""):
        me = bpy.data.meshes.new(name)
        self.bm.normal_update()
        self.bm.faces.index_update()
        self.bm.to_mesh(me)
        self.bm.free()
        if self.up_normals:
            me.normals_split_custom_set([(0.0, 0.0, 1.0)] * len(me.loops))
        elif self.face_normals:
            loop_normals = []
            for poly in me.polygons:
                n = self.face_normals.get(poly.index)
                for li in poly.loop_indices:
                    loop_normals.append(tuple(n) if n is not None else tuple(me.vertices[me.loops[li].vertex_index].normal))
            me.normals_split_custom_set(loop_normals)
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        for s in self.slots:
            me.materials.append(all_mats[s])
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, sub, f"{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                                 apply_unit_scale=True, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
        bpy.data.objects.remove(ob, do_unlink=True)


def rnd_rot():
    return Matrix.Rotation(random.uniform(0, 2 * math.pi), 3, "Z") @ Matrix.Rotation(random.uniform(-1.2, 1.2), 3, "X") @ Matrix.Rotation(random.uniform(-1.2, 1.2), 3, "Y")


# ----------------------------------------------------------------------------- plants ---

def palm(name, height, lean, seed, lod=0):
    """lod=1: far model (same seed, so the same silhouette) with coarse trunk and fronds, no coconuts."""
    random.seed(seed)
    b = Builder()
    lean_dir = random.uniform(0, 2 * math.pi)
    pts, radii = [], []
    n = 14 if not lod else 5
    for i in range(n + 1):
        t = i / n
        off = lean * height * (t ** 1.7)
        pts.append((math.cos(lean_dir) * off, math.sin(lean_dir) * off, height * t))
        radii.append(0.3 * (1 - 0.35 * t) + (0.1 if i == 0 else 0))
    b.tube(pts, radii, "M_PalmTrunk", 10 if not lod else 5, 0.25)
    top = Vector(pts[-1])
    nf = random.randint(15, 19)
    for k in range(nf):
        az = 2 * math.pi * k / nf + random.uniform(-0.15, 0.15)
        up = random.uniform(-0.1, 0.8)  # initial elevation
        L = random.uniform(5.6, 7.0)   # mature coconut palm: fronds 5-6 m and more (Henry: palms looked puny next to the trees)
        segs = 9 if not lod else 3
        path, widths = [], []
        d = Vector((math.cos(az) * math.cos(up), math.sin(az) * math.cos(up), math.sin(up)))
        p = top.copy()
        for s in range(segs + 1):
            t = s / segs
            path.append(p.copy())
            widths.append(2.0 * math.sin(math.pi * (0.12 + 0.88 * t)) ** 0.5 + 0.05)
            d = (d + Vector((0, 0, -0.13 - 0.07 * random.random()))).normalized()   # arching out, not hanging
            p = p + d * (L / segs)
        side = Vector((-math.sin(az), math.cos(az), 0))
        b.strip(path, widths, Vector((0, 0, 1)).cross(side), "M_LeafPalm", random.uniform(-0.6, 0.6))
    if lod:
        return b
    for k in range(random.randint(3, 7)):
        a = random.uniform(0, 2 * math.pi)
        b.sphere((top.x + 0.36 * math.cos(a), top.y + 0.36 * math.sin(a), top.z - 0.4 - random.uniform(0, 0.25)), 0.16, "M_Coconut")
    return b


def broadleaf(name, height, crown_r, leafmat, seed, n_cards=48, buttress=False, flat=False, lod=0):
    """lod=1: far model (same seed): a fifth of the leaf cards at 1.7x size, coarse trunk and branches, no buttress."""
    random.seed(seed)
    b = Builder()
    trunk_h = height * (0.42 if not flat else 0.62)
    lean = (random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6))
    pts = [(lean[0] * (i / 8) ** 2, lean[1] * (i / 8) ** 2, trunk_h * i / 8) for i in range(9)]
    r0 = height * 0.025
    b.tube(pts, [r0 * (1.6 if i == 0 and buttress else 1.0) * (1 - 0.5 * i / 8) for i in range(9)], "M_Bark", 8 if not lod else 4, 0.5)
    if buttress and not lod:
        for k in range(5):
            a = 2 * math.pi * k / 5 + random.uniform(-0.2, 0.2)
            b.tube([(0, 0, 2.5), (math.cos(a) * 1.4, math.sin(a) * 1.4, 0.0)], [0.25, 0.1], "M_Bark", 5)
    top = Vector(pts[-1])
    # main branches
    heads = []
    for k in range(random.randint(4, 6)):
        a = random.uniform(0, 2 * math.pi)
        rise = random.uniform(0.3, 0.9) * (0.4 if flat else 1)
        L = crown_r * random.uniform(0.6, 1.0)
        end = top + Vector((math.cos(a) * L, math.sin(a) * L, L * rise))
        mid = (top + end) / 2 + Vector((0, 0, L * 0.15))
        b.tube([top, mid, end], [r0 * 0.6, r0 * 0.4, r0 * 0.15], "M_Bark", 6 if not lod else 3, 0.5)
        heads.append(end)
    crown_c = top + Vector((0, 0, crown_r * (0.25 if flat else 0.55)))
    b.crown = crown_c
    card_scale = 1.0
    if lod:
        n_cards, card_scale = max(8, n_cards // 5), 1.7
    for i in range(n_cards):
        h = random.choice(heads)
        if random.random() < 0.5:
            c = h + Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.3, 0.8))) * crown_r * 0.45
        else:
            th, ph = random.uniform(0, 2 * math.pi), random.uniform(0, math.pi * 0.55)
            c = crown_c + Vector((math.cos(th) * math.sin(ph), math.sin(th) * math.sin(ph), math.cos(ph) * (0.45 if flat else 0.75))) * crown_r * random.uniform(0.55, 1.0)
        b.card(c, crown_r * random.uniform(0.75, 1.15) * card_scale, rnd_rot(), leafmat)
    return b


def banana(seed):
    random.seed(seed)
    b = Builder()
    for stem in range(random.randint(1, 3)):
        o = Vector((random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6), 0)) if stem else Vector((0, 0, 0))
        h = random.uniform(2.2, 3.4)
        b.tube([o, o + Vector((0, 0, h * 0.5)), o + Vector((0, 0, h))], [0.14, 0.12, 0.1], "M_BananaStem", 9)
        for k in range(random.randint(6, 9)):
            az = random.uniform(0, 2 * math.pi)
            up = random.uniform(0.6, 1.25)
            L = random.uniform(1.8, 2.6)
            d = Vector((math.cos(az) * math.cos(up), math.sin(az) * math.cos(up), math.sin(up)))
            p = o + Vector((0, 0, h))
            path, widths = [], []
            for s in range(7):
                t = s / 6
                path.append(p.copy())
                widths.append(0.65 * math.sin(math.pi * (0.08 + 0.9 * t)) ** 0.6 + 0.02)
                d = (d + Vector((0, 0, -0.18))).normalized()
                p = p + d * (L / 6)
            side = Vector((-math.sin(az), math.cos(az), 0))
            b.strip(path, widths, Vector((0, 0, 1)).cross(side), "M_LeafBanana", random.uniform(-0.4, 0.4))
    return b


def tree_fern(seed):
    random.seed(seed)
    b = Builder()
    h = random.uniform(3.5, 6.0)
    b.tube([(0, 0, 0), (0.2, 0.1, h * 0.5), (0.1, 0.25, h)], [0.16, 0.13, 0.12], "M_PalmTrunk", 7, 0.6)
    top = Vector((0.1, 0.25, h))
    for k in range(14):
        az = 2 * math.pi * k / 14 + random.uniform(-0.1, 0.1)
        d = Vector((math.cos(az) * 0.6, math.sin(az) * 0.6, 0.8)).normalized()
        p, path, widths = top.copy(), [], []
        for s in range(7):
            t = s / 6
            path.append(p.copy())
            widths.append(1.0 * math.sin(math.pi * (0.1 + 0.9 * t)) ** 0.7 + 0.02)
            d = (d + Vector((0, 0, -0.3))).normalized()
            p = p + d * 0.45
        side = Vector((-math.sin(az), math.cos(az), 0))
        b.strip(path, widths, Vector((0, 0, 1)).cross(side), "M_LeafFern")
    return b


def fern(seed):
    random.seed(seed)
    b = Builder()
    for k in range(11):
        az = 2 * math.pi * k / 11 + random.uniform(-0.2, 0.2)
        d = Vector((math.cos(az) * 0.5, math.sin(az) * 0.5, 0.85)).normalized()
        p, path, widths = Vector((0, 0, 0)), [], []
        for s in range(6):
            t = s / 5
            path.append(p.copy())
            widths.append(0.5 * math.sin(math.pi * (0.1 + 0.9 * t)) ** 0.7 + 0.02)
            d = (d + Vector((0, 0, -0.32))).normalized()
            p = p + d * 0.22
        side = Vector((-math.sin(az), math.cos(az), 0))
        b.strip(path, widths, Vector((0, 0, 1)).cross(side), "M_LeafFern")
    return b


def bush(seed, mat="M_LeafCluster2", r=1.4):
    random.seed(seed)
    b = Builder()
    b.crown = Vector((0, 0, r * 0.2))
    for i in range(16):
        th, ph = random.uniform(0, 2 * math.pi), random.uniform(0, math.pi * 0.5)
        c = Vector((math.cos(th) * math.sin(ph), math.sin(th) * math.sin(ph), math.cos(ph) * 0.8 + 0.2)) * r * random.uniform(0.5, 1.0)
        b.card(c, r * random.uniform(0.9, 1.3), rnd_rot(), mat)
    return b


def grass_clump(seed, h=0.9, mat="M_LeafGrass", n=4, w=1.2):
    random.seed(seed)
    b = Builder()
    for k in range(n):
        a = math.pi * k / n + random.uniform(-0.2, 0.2)
        dx, dy = math.cos(a) * w / 2, math.sin(a) * w / 2
        ox, oy = random.uniform(-0.3, 0.3) * w, random.uniform(-0.3, 0.3) * w
        b.face([(ox - dx, oy - dy, 0), (ox + dx, oy + dy, 0), (ox + dx, oy + dy, h), (ox - dx, oy - dy, h)],
               [(0, 0), (1, 0), (1, 1), (0, 1)], mat)   # roots (image bottom) at the ground: it stood upside down (G6)
    return b


def agave(seed):
    random.seed(seed)
    b = Builder()
    for k in range(26):
        az = random.uniform(0, 2 * math.pi)
        up = random.uniform(0.25, 1.3)
        L = random.uniform(0.7, 1.3)
        d = Vector((math.cos(az) * math.cos(up), math.sin(az) * math.cos(up), math.sin(up)))
        b.tube([(0, 0, 0.1), d * L * 0.5 + Vector((0, 0, 0.1)), d * L + Vector((0, 0, 0.1 - 0.1 * L))], [0.09, 0.07, 0.005], "M_Agave", 4)
    return b


def cactus(seed):
    random.seed(seed)
    b = Builder()
    h = random.uniform(2.5, 5.0)
    b.tube([(0, 0, 0), (0, 0, h * 0.5), (0, 0, h), (0, 0, h + 0.15)], [0.22, 0.22, 0.2, 0.02], "M_Cactus", 12, 0.5)
    for k in range(random.randint(1, 4)):
        a = random.uniform(0, 2 * math.pi)
        z = random.uniform(0.8, h * 0.6)
        out = 0.7
        p0 = Vector((0, 0, z))
        p1 = Vector((math.cos(a) * out, math.sin(a) * out, z + 0.2))
        top = p1 + Vector((0, 0, random.uniform(0.8, 1.8)))
        b.tube([p0, p1, top, top + Vector((0, 0, 0.1))], [0.15, 0.15, 0.14, 0.02], "M_Cactus", 10, 0.5)
    return b


def _bez(p0, p1, p2, p3, n):
    p0, p1, p2, p3 = Vector(p0), Vector(p1), Vector(p2), Vector(p3)
    return [p0 * (1 - t) ** 3 + p1 * 3 * t * (1 - t) ** 2 + p2 * 3 * t * t * (1 - t) + p3 * t ** 3 for t in [i / n for i in range(n + 1)]]


def _prop_root(b, start, az, reach, foot_z, r0, segs, n):
    """Red-mangrove stilt root: leaves the stem outwards and a little upwards, arches over and drops into the mud."""
    out = Vector((math.cos(az), math.sin(az), 0))
    start = Vector(start)
    foot = start + out * reach
    foot.z = foot_z
    p1 = start + out * (reach * 0.35) + Vector((0, 0, 0.35 + 0.15 * reach))
    p2 = foot + Vector((0, 0, (start.z - foot_z) * 0.85)) - out * (reach * 0.12)
    path = _bez(start, p1, p2, foot, n)
    b.tube(path, [r0 * (1 - 0.35 * i / n) for i in range(n + 1)], "M_Bark", segs, 0.6)
    return path


def mangrove(seed, height=6.5, crown_r=4.5, n_props=22, lod=0):
    """Red mangrove (Rhizophora mangle): several short stems on a tangle of arching stilt roots that stand in the
    water, aerial roots dropping from the branches, a dense, low, dark dome of leaves. lod=1: far model."""
    random.seed(seed)
    b = Builder()
    foot_z = -0.9                      # roots end below the water line (the scatter sinks the plant 20 cm more)
    n = 6 if not lod else 3
    segs = 5 if not lod else 3
    stems = []
    for k in range(random.randint(2, 3)):
        a = random.uniform(0, 2 * math.pi)
        base = Vector((math.cos(a) * 0.25, math.sin(a) * 0.25, 0.9))
        top = Vector((math.cos(a) * random.uniform(0.6, 1.4), math.sin(a) * random.uniform(0.6, 1.4), height * random.uniform(0.5, 0.62)))
        mid = (base + top) / 2 + Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), 0))
        b.tube([base, mid, top], [0.14, 0.11, 0.08], "M_Bark", 7 if not lod else 4, 0.5)
        stems.append((base, top))
    # stilt roots from the lower stems, in two rings: short steep ones and long arches out into the water
    for k in range(n_props if not lod else n_props // 2):
        base, top = stems[k % len(stems)]
        t = random.uniform(0.0, 0.45)
        start = base + (top - base) * t
        az = 2 * math.pi * k / n_props + random.uniform(-0.25, 0.25)
        reach = random.uniform(1.4, 2.4) if k % 2 else random.uniform(2.4, 3.9)
        path = _prop_root(b, start, az, reach, foot_z, random.uniform(0.055, 0.08), segs, n)
        if not lod and random.random() < 0.55:
            # roots fork: a second arch from the top of the first one, further out
            _prop_root(b, path[n // 2], az + random.uniform(-0.6, 0.6), random.uniform(1.0, 2.0), foot_z, 0.04, 4, 5)
    # branches spreading out under the crown, aerial roots hanging from them straight into the water
    branch_ends = []
    for k in range(7 if not lod else 4):
        base, top = random.choice(stems)
        a = random.uniform(0, 2 * math.pi)
        end = Vector((math.cos(a) * crown_r * random.uniform(0.5, 0.85), math.sin(a) * crown_r * random.uniform(0.5, 0.85), height * random.uniform(0.62, 0.8)))
        b.tube([top, (top + end) / 2 + Vector((0, 0, 0.4)), end], [0.07, 0.05, 0.03], "M_Bark", 5 if not lod else 3, 0.5)
        branch_ends.append(((top + end) / 2, end))
    if not lod:
        for k in range(9):
            mid, end = random.choice(branch_ends)
            s0 = mid + (end - mid) * random.uniform(0.1, 0.9)
            drift = Vector((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), 0))
            path = [s0, s0 + drift * 0.3 + Vector((0, 0, -(s0.z - foot_z) * 0.5)), s0 + drift + Vector((0, 0, -(s0.z - foot_z)))]
            b.tube(path, [0.025, 0.028, 0.035], "M_Bark", 4, 0.6)
    # crown: dense, low, slightly flattened dome, deep in the middle so no sky shows through
    c0 = Vector((0, 0, height * 0.78))
    b.crown = c0 - Vector((0, 0, 1.0))
    n_cards = 80 if not lod else 18
    for i in range(n_cards):
        th = random.uniform(0, 2 * math.pi)
        rr = crown_r * math.sqrt(random.uniform(0.05, 1.0))
        dz = (1 - (rr / crown_r) ** 2) ** 0.5 * height * 0.22 * random.uniform(0.3, 1.0) - random.uniform(0, 0.5)
        c = c0 + Vector((math.cos(th) * rr, math.sin(th) * rr, dz))
        b.card(c, random.uniform(1.6, 2.4) * (1.0 if not lod else 1.8), rnd_rot(), "M_LeafMangrove")
    return b


def mangrove_fringe(seed):
    """Young mangroves at the seaward edge: a knee-high tangle of stilt roots in the water with a small crown."""
    random.seed(seed)
    b = Builder()
    base, top = Vector((0, 0, 0.5)), Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), 2.2))
    b.tube([base, top], [0.07, 0.04], "M_Bark", 5, 0.5)
    for k in range(14):
        start = base + (top - base) * random.uniform(0.0, 0.4)
        _prop_root(b, start, 2 * math.pi * k / 14 + random.uniform(-0.3, 0.3), random.uniform(0.8, 2.0), -0.9, 0.035, 4, 5)
    c0 = top + Vector((0, 0, 0.3))
    b.crown = c0 - Vector((0, 0, 0.6))
    for i in range(18):
        th, rr = random.uniform(0, 2 * math.pi), random.uniform(0, 1.5)
        b.card(c0 + Vector((math.cos(th) * rr, math.sin(th) * rr, random.uniform(-0.3, 0.4))), random.uniform(1.0, 1.5), rnd_rot(), "M_LeafMangrove")
    return b


def pneumatophores(seed):
    """Black-mangrove breathing roots: a field of pencil-thin spikes standing out of the mud."""
    random.seed(seed)
    b = Builder()
    for k in range(60):
        a, r = random.uniform(0, 2 * math.pi), 2.6 * math.sqrt(random.random())
        p = Vector((math.cos(a) * r, math.sin(a) * r, -0.3))
        h = random.uniform(0.25, 0.55)
        b.tube([p, p + Vector((random.uniform(-0.03, 0.03), random.uniform(-0.03, 0.03), h))], [0.018, 0.008], "M_Bark", 3, 1.0)
    return b


def dead_log(seed):
    """A fallen, bleached mangrove trunk half sunk in the mud, with broken branch stubs (swamp deadwood)."""
    random.seed(seed)
    b = Builder()
    L, az = random.uniform(5.0, 8.0), random.uniform(0, 2 * math.pi)
    d = Vector((math.cos(az), math.sin(az), 0))
    side = Vector((-d.y, d.x, 0))
    pts = [d * (L * (i / 6 - 0.5)) + side * (0.4 * math.sin(i * 1.3)) + Vector((0, 0, 0.05 + 0.08 * math.sin(i))) for i in range(7)]
    b.tube(pts, [0.26 - 0.02 * i for i in range(7)], "M_Bark", 7, 0.5)
    for k in range(random.randint(3, 5)):
        p = Vector(pts[random.randint(1, 5)])
        a = random.uniform(0, 2 * math.pi)
        tip = p + Vector((math.cos(a) * 0.5, math.sin(a) * 0.5, random.uniform(0.3, 1.2)))
        b.tube([p, tip], [0.09, 0.04], "M_Bark", 4, 0.5)
    # the root plate of the fallen tree: a fan of stubby roots standing up at one end
    e = Vector(pts[0])
    for k in range(9):
        a = az + math.pi + random.uniform(-1.3, 1.3)
        b.tube([e, e + Vector((math.cos(a) * 0.9, math.sin(a) * 0.9, random.uniform(0.4, 1.4)))], [0.07, 0.025], "M_Bark", 3, 0.5)
    return b


def dead_snag(seed):
    """A dead mangrove still standing: a grey trunk on stilt roots with a few broken limbs and no leaves."""
    random.seed(seed)
    b = Builder()
    top = Vector((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), random.uniform(3.5, 5.5)))
    base = Vector((0, 0, 0.6))
    b.tube([base, base + (top - base) * 0.5 + Vector((0.2, -0.1, 0)), top], [0.16, 0.11, 0.06], "M_Bark", 6, 0.5)
    for k in range(10):
        start = base + (top - base) * random.uniform(0.0, 0.25)
        _prop_root(b, start, 2 * math.pi * k / 10 + random.uniform(-0.3, 0.3), random.uniform(1.0, 2.2), -0.9, 0.05, 4, 5)
    for k in range(random.randint(2, 4)):
        p = base + (top - base) * random.uniform(0.45, 0.9)
        a = random.uniform(0, 2 * math.pi)
        b.tube([p, p + Vector((math.cos(a) * 1.4, math.sin(a) * 1.4, random.uniform(0.3, 1.0)))], [0.06, 0.025], "M_Bark", 4, 0.5)
    return b


# ------------------------------------------------- close-up ground cover (SM_GC_*) ---
# Small things on the ground, spawned only around the camera by the landscape grass (build_level.py, GT_*):
# seen from the 30 cm model plane and on low passes. Cheap: a few dozen triangles each, no collision.

def gc_sward(seed, size=2.0, n=60, h=(0.07, 0.16), mat="M_GroundGrass", sink=0.04, wid=(0.3, 0.5)):
    """Short closed grass: one patch of about size x size m (2 x 2 m) with many short blade cards in all directions (Henry: far
    too little grass, the single tufts read as dots). The cards start a few cm below the ground, so their straight
    lower edge is hidden, and the base takes the ground colour in the material (M_GroundGrass)."""
    rnd = random.Random(seed)
    b = Builder()
    b.up_normals = True
    for _ in range(n):
        cx, cy = rnd.uniform(-0.5, 0.5) * size, rnd.uniform(-0.5, 0.5) * size
        a = rnd.uniform(0, math.pi)
        w = rnd.uniform(*wid)
        hh = rnd.uniform(*h)
        dx, dy = math.cos(a) * w / 2, math.sin(a) * w / 2
        la = rnd.uniform(0, 2 * math.pi)
        lean = hh * rnd.uniform(0.15, 0.5)
        tx, ty = cx + math.cos(la) * lean, cy + math.sin(la) * lean
        # the blade texture shows ~0.6 x 0.3 m of grass: short cards take only its upper part (the tips), so the
        # blades are not squashed into a jagged saw edge
        vs = min(1.0, (hh + sink) / 0.3)
        u0 = rnd.uniform(0, 0.4)
        u1 = u0 + w / 0.6
        b.face([(cx - dx, cy - dy, -sink), (cx + dx, cy + dy, -sink), (tx + dx, ty + dy, hh), (tx - dx, ty - dy, hh)],
               [(u0, 1 - vs), (u1, 1 - vs), (u1, 1), (u0, 1)], mat)
    return b


def gc_tuft(seed, h=0.32, mat="M_GroundGrass", n=5, w=0.34):
    """grass tuft for accents: bent blade cards fanning out from one root (two segments, so the tips lean over);
    sunk 4 cm, normals up like the sward"""
    random.seed(seed)
    b = Builder()
    b.up_normals = True
    for k in range(n):
        a = math.pi * k / n + random.uniform(-0.3, 0.3)
        lean = random.uniform(0.05, 0.16)
        la = random.uniform(0, 2 * math.pi)
        dx, dy = math.cos(a) * w / 2, math.sin(a) * w / 2
        ox, oy = random.uniform(-0.25, 0.25) * w, random.uniform(-0.25, 0.25) * w
        hh = h * random.uniform(0.7, 1.15)
        mx, my = ox + math.cos(la) * lean * 0.35, oy + math.sin(la) * lean * 0.35
        tx, ty = ox + math.cos(la) * lean, oy + math.sin(la) * lean
        b.face([(ox - dx, oy - dy, -0.04), (ox + dx, oy + dy, -0.04), (mx + dx, my + dy, hh * 0.55), (mx - dx, my - dy, hh * 0.55)],
               [(0, 0), (1, 0), (1, 0.55), (0, 0.55)], mat)
        b.face([(mx - dx, my - dy, hh * 0.55), (mx + dx, my + dy, hh * 0.55), (tx + dx, ty + dy, hh), (tx - dx, ty - dy, hh)],
               [(0, 0.55), (1, 0.55), (1, 1), (0, 1)], mat)
    return b


def gc_rosette(seed, mat="M_LeafCluster2", r=0.16, n=6):
    """low herb / clover rosette: leaf cards lying almost flat around the centre"""
    random.seed(seed)
    b = Builder()
    b.crown = Vector((0, 0, -0.2))
    for k in range(n):
        az = 2 * math.pi * k / n + random.uniform(-0.3, 0.3)
        c = Vector((math.cos(az) * r * 0.55, math.sin(az) * r * 0.55, 0.03 + random.uniform(0, 0.04)))
        rot = Matrix.Rotation(az, 3, "Z") @ Matrix.Rotation(random.uniform(0.15, 0.5), 3, "Y")
        b.card(c, r * random.uniform(0.8, 1.2), rot, mat)
    return b


def _pebble(b, c, r, squash, mat, seed):
    """one pebble: a jittered octahedron subdivided once (32 faces), flattened, half sunk into the ground"""
    rnd = random.Random(seed)
    top, bot = Vector((0, 0, 1)), Vector((0, 0, -1))
    eq = [Vector((math.cos(a), math.sin(a), 0)) for a in (0, math.pi / 2, math.pi, 1.5 * math.pi)]
    tris = []
    for i in range(4):
        tris.append((top, eq[i], eq[(i + 1) % 4]))
        tris.append((bot, eq[(i + 1) % 4], eq[i]))
    cache = {}

    def P(v):
        k = tuple(round(x, 4) for x in v)
        if k not in cache:
            n = v.normalized()
            j = 1.0 + rnd.uniform(-0.18, 0.18)
            cache[k] = Vector((c[0] + n.x * r * j, c[1] + n.y * r * j * 0.85, c[2] + n.z * r * squash * j))
        return cache[k]

    for a, bb, cc in tris:
        ab, bc, ca = (a + bb) / 2, (bb + cc) / 2, (cc + a) / 2
        for t in ((a, ab, ca), (ab, bb, bc), (ca, bc, cc), (ab, bc, ca)):
            vs = [P(v) for v in t]
            b.face(vs, [((v.x + v.z) * 2.0, (v.y - v.z) * 2.0) for v in vs], mat)


def gc_pebbles(seed, n=5, spread=0.35, rmin=0.025, rmax=0.07):
    random.seed(seed)
    b = Builder()
    for k in range(n):
        r = random.uniform(rmin, rmax)
        c = (random.uniform(-spread, spread), random.uniform(-spread, spread), -r * 0.25)
        _pebble(b, c, r, random.uniform(0.45, 0.8), "M_Pebble", seed * 31 + k)
    return b


def gc_leaves(seed, n=9, spread=0.45):
    """fallen leaves: small bent cards lying on the ground"""
    random.seed(seed)
    b = Builder()
    for k in range(n):
        c = Vector((random.uniform(-spread, spread), random.uniform(-spread, spread), 0.012 + 0.004 * k))
        s = random.uniform(0.13, 0.22)
        rot = Matrix.Rotation(random.uniform(0, 2 * math.pi), 3, "Z")
        hx, hy = rot @ Vector((s / 2, 0, 0)), rot @ Vector((0, s / 2, 0))
        curl = Vector((0, 0, random.uniform(0.01, 0.035)))
        # two quads: the leaf is bent up along its middle
        b.face([c - hx - hy + curl, c - hy, c + hy, c - hx + hy + curl], [(0, 1), (0.5, 1), (0.5, 0), (0, 0)], "M_LeafLitter")
        b.face([c - hy, c + hx - hy + curl, c + hx + hy + curl, c + hy], [(0.5, 1), (1, 1), (1, 0), (0.5, 0)], "M_LeafLitter")
    return b


def gc_twigs(seed, n=3):
    """dead twigs lying on the forest floor, one fork each"""
    random.seed(seed)
    b = Builder()
    for k in range(n):
        L = random.uniform(0.3, 0.7)
        az = random.uniform(0, 2 * math.pi)
        d = Vector((math.cos(az), math.sin(az), 0))
        o = Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), 0.012))
        side = Vector((-d.y, d.x, 0)) * random.uniform(-0.05, 0.05)
        pts = [o, o + d * L * 0.5 + side, o + d * L + side * 0.5]
        r0 = random.uniform(0.008, 0.016)
        b.tube(pts, [r0, r0 * 0.8, r0 * 0.4], "M_Bark", 4, 2.0)
        fa = az + random.choice((-1, 1)) * random.uniform(0.4, 0.9)
        f0 = pts[1]
        b.tube([f0, f0 + Vector((math.cos(fa), math.sin(fa), 0.02)) * L * 0.35], [r0 * 0.6, r0 * 0.25], "M_Bark", 3, 2.0)
    return b


def _shell(b, c, size, az, mat):
    """a small cone / cockle shell: ribbed half dome lying on the sand"""
    segs, rings = 7, 3
    rot = Matrix.Rotation(az, 3, "Z")
    prev = None
    for i in range(rings + 1):
        t = i / rings
        rr = size * math.sin(math.pi * 0.5 * (0.15 + 0.85 * t)) * 0.5
        z = size * 0.35 * math.cos(math.pi * 0.5 * t)
        ring = []
        for k in range(segs + 1):
            a = math.pi * k / segs                       # half: the open side faces down
            rib = 1.0 + 0.08 * math.cos(k * 3.0)
            ring.append(Vector(c) + rot @ Vector((math.cos(a) * rr * rib, math.sin(a) * rr * 1.2 * rib - size * 0.15, z)))
        if prev:
            for k in range(segs):
                b.face([prev[k], ring[k], ring[k + 1], prev[k + 1]], [(k / segs, t), (k / segs, t), ((k + 1) / segs, t), ((k + 1) / segs, t)], mat)
        prev = ring


def gc_shells(seed, n=4, spread=0.35):
    random.seed(seed)
    b = Builder()
    for k in range(n):
        _shell(b, (random.uniform(-spread, spread), random.uniform(-spread, spread), -0.004), random.uniform(0.03, 0.07),
               random.uniform(0, 2 * math.pi), "M_Shell")
    return b


def main():
    reset()
    M = mats()
    plants = {
        "SM_Palm_A": palm("A", 16.0, 0.18, 1), "SM_Palm_B": palm("B", 19.0, 0.32, 2), "SM_Palm_C": palm("C", 12.5, 0.08, 3),
        "SM_Palm_D": palm("D", 22.0, 0.45, 4),
        "SM_RainTree_A": broadleaf("A", 22, 9.0, "M_LeafCluster", 10, 75), "SM_RainTree_B": broadleaf("B", 18, 7.5, "M_LeafCluster2", 11, 70),
        "SM_RainTree_C": broadleaf("C", 26, 10.0, "M_LeafCluster", 12, 90),
        "SM_Kapok": broadleaf("K", 38, 13.0, "M_LeafCluster2", 13, 90, buttress=True, flat=True),
        "SM_FlameTree": broadleaf("F", 11, 6.5, "M_LeafFlame", 14, 44, flat=True),
        "SM_Banana_A": banana(20), "SM_Banana_B": banana(21),
        "SM_TreeFern_A": tree_fern(30), "SM_TreeFern_B": tree_fern(31),
        "SM_Fern": fern(40), "SM_Bush_A": bush(50), "SM_Bush_B": bush(51, "M_LeafCluster", 1.8),
        "SM_Bougainvillea": bush(52, "M_LeafPink", 1.6),
        "SM_Grass": grass_clump(60), "SM_GrassDry": grass_clump(62, 0.5, "M_LeafGrassDry", 7, 2.4), "SM_Cane": grass_clump(61, 3.2, "M_LeafGrass", 7, 1.6),
        "SM_Agave": agave(70), "SM_Cactus_A": cactus(80), "SM_Cactus_B": cactus(81),
        "SM_Mangrove_A": mangrove(90), "SM_Mangrove_B": mangrove(91, 8.0, 5.2, 26), "SM_Mangrove_C": mangrove(92, 5.0, 3.6, 18),
        "SM_MangroveFringe": mangrove_fringe(93), "SM_Pneumatophores": pneumatophores(94),
        "SM_DeadLog": dead_log(95), "SM_DeadSnag": dead_snag(96),
        "SM_GC_Tuft": gc_tuft(100), "SM_GC_TuftDry": gc_tuft(101, 0.26, "M_GroundGrassDry", 6, 0.3),
        "SM_GC_TuftTall": gc_tuft(102, 0.55, "M_GroundGrass", 6, 0.42),
        "SM_GC_Sward": gc_sward(110), "SM_GC_SwardDry": gc_sward(111, mat="M_GroundGrassDry", h=(0.06, 0.13)),
        "SM_GC_SwardLong": gc_sward(112, 2.0, 45, (0.14, 0.28)), "SM_GC_SwardDense": gc_sward(113, 2.0, 150, (0.06, 0.14)), "SM_GC_Rosette": gc_rosette(103),
        "SM_GC_Pebbles": gc_pebbles(104), "SM_GC_Stones": gc_pebbles(105, 3, 0.4, 0.06, 0.16),
        "SM_GC_Leaves": gc_leaves(106), "SM_GC_Twigs": gc_twigs(107), "SM_GC_Shells": gc_shells(108),
    }
    # far models (static mesh LOD 1, attached in build_level.py): the trees stay visible across the whole island
    far = {
        "SM_Palm_A": lambda: palm("A", 16.0, 0.18, 1, lod=1), "SM_Palm_B": lambda: palm("B", 19.0, 0.32, 2, lod=1),
        "SM_Palm_C": lambda: palm("C", 12.5, 0.08, 3, lod=1), "SM_Palm_D": lambda: palm("D", 22.0, 0.45, 4, lod=1),
        "SM_RainTree_A": lambda: broadleaf("A", 22, 9.0, "M_LeafCluster", 10, 75, lod=1),
        "SM_RainTree_B": lambda: broadleaf("B", 18, 7.5, "M_LeafCluster2", 11, 70, lod=1),
        "SM_RainTree_C": lambda: broadleaf("C", 26, 10.0, "M_LeafCluster", 12, 90, lod=1),
        "SM_Kapok": lambda: broadleaf("K", 38, 13.0, "M_LeafCluster2", 13, 90, buttress=True, flat=True, lod=1),
        "SM_FlameTree": lambda: broadleaf("F", 11, 6.5, "M_LeafFlame", 14, 44, flat=True, lod=1),
        "SM_Mangrove_A": lambda: mangrove(90, lod=1), "SM_Mangrove_B": lambda: mangrove(91, 8.0, 5.2, 26, lod=1),
        "SM_Mangrove_C": lambda: mangrove(92, 5.0, 3.6, 18, lod=1),
    }
    for name, b in plants.items():
        b.export(name, M)
    os.makedirs(os.path.join(OUT, "lod1"), exist_ok=True)
    for name, fn in far.items():
        fn().export(name, M, "lod1")
    print("VEG_DONE", len(plants))


main()
