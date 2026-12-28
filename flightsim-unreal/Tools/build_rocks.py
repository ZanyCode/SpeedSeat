"""Large rocks of the island (Blender, numpy): the sea arch Ojo del Diablo with its headland and stacks,.

Every rock is a distance field: simple bodies, then layers of hard and soft rock, joints that break it into blocks, a notch
that the surf has cut at the waterline; a closed surface is taken from it and reduced. The material projects its textures
from the world (rock_material in build_level.py), so no UVs are needed.

Run:  blender.exe -b -P Tools/build_rocks.py [-- preview]
Writes Tools/out/eggs/egg_sea_arch.fbx (opening axis X, 46 m wide, 38 m high, centre of the gap at the origin).
"""
import json
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def lattice(shape, seed):
    return np.random.default_rng(seed).random(shape, dtype=np.float32)


def vnoise(x, y, z, cell, seed):
    """value noise -1..1 at any points, `cell` metres (a number or one per axis)"""
    c = np.broadcast_to(np.asarray(cell, np.float32), 3)
    L = lattice((64, 64, 64), seed)
    out = 0
    fr, ix = [], []
    for a, cc in zip((x, y, z), c):
        g = a / cc + 1000.0
        i = np.floor(g)
        f = (g - i).astype(np.float32)
        fr.append(f * f * (3 - 2 * f))
        ix.append(i.astype(np.int32) % 64)
    for k in range(8):
        d = (k & 1, k >> 1 & 1, k >> 2 & 1)
        w = 1
        for f, b in zip(fr, d):
            w = w * (f if b else 1 - f)
        out = out + w * L[(ix[0] + d[0]) % 64, (ix[1] + d[1]) % 64, (ix[2] + d[2]) % 64]
    return out * 2 - 1


def blocks(x, y, z, cell, seed):
    """cells of irregular blocks: (a random value -1..1 of the nearest cell, distance to the joint in metres)"""
    c = np.asarray(cell, np.float32)
    J = [lattice((32, 32, 32), seed + q) for q in range(4)]
    g = [x / c[0] + 500, y / c[1] + 500, z / c[2] + 500]
    b = [np.floor(a).astype(np.int32) for a in g]
    d1 = np.full(x.shape, 9e9, np.float32)
    d2 = d1.copy()
    val = np.zeros(x.shape, np.float32)
    for o in np.ndindex(3, 3, 3):
        q = [bb + oo - 1 for bb, oo in zip(b, o)]
        i = tuple(qq % 32 for qq in q)
        d = sum((((qq + 0.15 + 0.7 * J[k][i] - gg) * c[k]).astype(np.float32)) ** 2 for k, (qq, gg) in enumerate(zip(q, g)))
        near = d < d1
        d2 = np.where(near, d1, np.minimum(d2, d))
        val = np.where(near, J[3][i], val)
        d1 = np.where(near, d, d1)
    return val * 2 - 1, (np.sqrt(d2) - np.sqrt(d1)) / 2


def strata(z, seed, thick=2.6):
    """1D profile of hard and soft layers, 0 (hard, sticks out) .. 1 (soft, set back), with sharp upper edges"""
    n = 400
    r = np.random.default_rng(seed)
    edges = np.cumsum(r.uniform(0.35, 1.65, n) * thick) - n * thick / 2
    val = r.random(n).astype(np.float32)
    k = np.clip(np.searchsorted(edges, z) - 1, 0, n - 2)
    f = (z - edges[k]) / (edges[k + 1] - edges[k])
    s = np.clip(f / 0.18, 0, 1)
    return (val[k - 1] * (1 - s) + val[k] * s).astype(np.float32)


def weather(d, x, y, z, seed):
    """what weather and surf do to a smooth body with the distance field d (metres, negative inside)"""
    bend = 3.0 * vnoise(x, y, z, (45, 45, 80), seed + 1) + 0.10 * x + 0.06 * y          # the layers dip and swing a little
    # beds of very uneven thickness (0.8 to 11 m) and hardness; each fades and comes back along the wall
    rg = np.random.default_rng(seed + 2)
    edges = np.cumsum(np.clip(rg.lognormal(1.45, 0.70, 120), 1.2, 13.0)) - 260.0
    val = rg.random(120).astype(np.float32) ** 1.5
    k = np.clip(np.searchsorted(edges, z + bend) - 1, 1, 118)
    f = np.clip((z + bend - edges[k]) / 0.55, 0, 1)
    hard = (val[k - 1] * (1 - f) + val[k] * f) * np.clip(0.85 + 0.9 * vnoise(x, y, z, (45, 45, 45), seed + 9), 0.35, 1.3)
    wx, wy = x + 3 * vnoise(x, y, z, 22, seed + 3), y + 3 * vnoise(x, y, z, 22, seed + 4)
    big, crack = blocks(wx, wy, z, (9, 9, 34), seed + 5)              # tall joint blocks: vertical faces with corners
    small, crack2 = blocks(wx, wy, z + bend, (4.2, 4.2, 5.5), seed + 15)
    gone, _ = blocks(wx + 0.3 * z, wy, z + bend, (24, 24, 40), seed + 45)             # whole corners have broken out and left fresh faces
    # the joints shape the walls, not the beds: tall columns set back against each other, single blocks broken out, open cracks
    # (only the core: scanned rock stands in front of it, Content/Python/rocks.py, so it stays about 1.5 m behind the wall and calm)
    d = d + 1.7 + 0.9 * hard + 0.6 * big + 0.2 * small + 4.5 * np.clip((gone - 0.45) / 0.06, 0, 1) * np.clip((z - 2.0) / 4.0, 0, 1)
    d = d + 1.6 * np.clip(1 - crack / 0.95, 0, 1) * np.clip(1.1 + 1.4 * vnoise(x, y, z, (16, 16, 30), seed + 12), 0, 1)
    d = d + 1.6 * vnoise(x, y, z, 26, seed + 6) + 0.25 * vnoise(x, y, z, 9, seed + 7) + 0.20 * vnoise(x, y, z, 2.6, seed + 8)
    d = d + 1.9 * np.exp(-((z - 2.4) / 1.5) ** 2)                      # the notch of the surf
    # broad broken feet: fallen blocks lean against the rock from 4 m above the water down to the sea floor
    b1, _ = blocks(x, y, z, (6.5, 6.5, 4.0), seed + 25)
    b2, _ = blocks(x, y, z, (2.8, 2.8, 2.0), seed + 35)
    foot = np.clip((3.6 - z) / 5.0, 0, 1)
    return d - foot * (2.2 + 0.8 * b1 + 0.4 * b2) - 0.62 * np.clip(-z, 0, 40)


def rooted(d, z, sea=-5.0):
    """rock that is not joined to the sea floor would hang in the air: it is taken away. Returns the field and how many cells went"""
    ins = d < 0
    on = ins & (z < sea)
    n = -1
    while n != (n := int(on.sum())):
        for ax in range(3):
            for way in (1, -1):                 # along whole rows at once: a cell is reached if a joined one lies before it without a gap
                f = [slice(None)] * 3
                f[ax] = slice(None, None, way)
                a, m = np.moveaxis(on[tuple(f)], ax, 0), np.moveaxis(ins[tuple(f)], ax, 0)
                run = np.zeros(a.shape[1:], bool)
                for i in range(a.shape[0]):
                    run = (run | a[i]) & m[i]
                    a[i] |= run
    lost = ins & ~on
    return np.where(lost, 1.0, d), int(lost.sum())


def loose(ob):
    """lowest point of every separate piece of the finished mesh"""
    me = ob.data
    lab = np.arange(len(me.vertices))
    e = np.zeros(len(me.edges) * 2, np.int64)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    while True:
        m = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
        new = lab.copy()
        np.minimum.at(new, e[:, 0], m)
        np.minimum.at(new, e[:, 1], m)
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    co = np.zeros(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    return [float(co[2::3][lab == k].min()) for k in np.unique(lab)]


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def body(x, y, z, c, r, top, p=2.6, taper=0.25, seed=0):
    """upright rock tower: rounded box plan, tapering upwards, uneven flat top"""
    t = np.clip(z / top, -0.3, 1)
    s = 1 - taper * t
    ang = np.arctan2(y - c[1], x - c[0])
    lob = 1 + 0.13 * np.sin(3 * ang + seed) + 0.08 * np.sin(5 * ang + 2.1 * seed)
    q = ((np.abs((x - c[0]) / (r[0] * s * lob)) ** p + np.abs((y - c[1]) / (r[1] * s * lob)) ** p) ** (1 / p) - 1) * min(r)
    cap = z - top - 5.0 * vnoise(x, y, z * 0, 17, seed + 60)
    return np.maximum(q, cap)


def surface(field, lo, cell):
    """naive surface nets of a 3D field (negative inside) -> vertices, quads"""
    F = field
    n = F.shape
    ins = F < 0
    cn = [s - 1 for s in n]
    cnt = np.zeros(cn, np.float32)
    pos = np.zeros((*cn, 3), np.float32)
    idx = np.stack(np.meshgrid(*[np.arange(c, dtype=np.float32) for c in cn], indexing="ij"), -1)
    for ax in range(3):
        o1, o2 = [a for a in range(3) if a != ax]
        for u in (0, 1):
            for v in (0, 1):
                s0 = [slice(0, cn[k]) for k in range(3)]
                s0[o1], s0[o2] = slice(u, cn[o1] + u), slice(v, cn[o2] + v)
                s1 = list(s0)
                s1[ax] = slice(1, cn[ax] + 1)
                a, b = F[tuple(s0)], F[tuple(s1)]
                x = (a < 0) != (b < 0)
                t = np.where(x, a / np.where(x, a - b, 1), 0)
                off = np.zeros(3, np.float32)
                off[o1], off[o2] = u, v
                for k in range(3):
                    pos[..., k] += np.where(x, idx[..., k] + (t if k == ax else off[k]), 0)
                cnt += x
    act = cnt > 0
    ids = np.full(cn, -1, np.int64)
    ids[act] = np.arange(int(act.sum()))
    verts = pos[act] / cnt[act][:, None] * cell + np.asarray(lo, np.float32)
    quads = []
    for ax in range(3):
        o1, o2 = (ax + 1) % 3, (ax + 2) % 3
        s0 = [slice(1, n[k] - 1) for k in range(3)]
        s0[ax] = slice(0, n[ax] - 1)
        s1 = list(s0)
        s1[ax] = slice(1, n[ax])
        a, b = ins[tuple(s0)], ins[tuple(s1)]
        at = np.argwhere(a != b)
        flip = a[a != b]
        at = at + np.array([0 if k == ax else 1 for k in range(3)])
        e1, e2 = np.eye(3, dtype=int)[o1], np.eye(3, dtype=int)[o2]
        q = [ids[tuple((at - d).T)] for d in (e1 + e2, e2, 0 * e1, e1)]
        q = np.stack(q, 1)
        q[~flip] = q[~flip][:, ::-1]
        quads.append(q)
    quads = np.concatenate(quads)
    return verts, quads[(quads >= 0).all(1)]


def grid(lo, hi, cell):
    ax = [np.arange(a, b, cell, dtype=np.float32) for a, b in zip(lo, hi)]
    return np.meshgrid(*ax, indexing="ij")


def export(name, path, verts, quads, tris, slot, angle=None, least=60):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], quads.tolist())
    me.validate()
    me.materials.append(bpy.data.materials.get(slot) or bpy.data.materials.new(slot))
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    # loose crumbs away: keep pieces of more than `least` vertices
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.separate(type="LOOSE")
    bpy.ops.object.mode_set(mode="OBJECT")
    parts = [o for o in bpy.context.selected_objects if len(o.data.vertices) > least]
    for o in [o for o in bpy.context.selected_objects if o not in parts]:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    n0 = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    mod = ob.modifiers.new("d", "DECIMATE")
    mod.ratio = min(1.0, tris / n0)
    bpy.ops.object.modifier_apply(modifier="d")
    if angle:                       # broken rock: edges sharper than this stay hard
        bpy.ops.object.shade_smooth_by_angle(angle=np.radians(angle))
    else:
        bpy.ops.object.shade_smooth()
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name="UVMap")
    os.makedirs(path, exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(path, name + ".fbx"), use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True,
                             mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
    print(f"ROCK {name}: {n0} -> {sum(len(p.vertices) - 2 for p in ob.data.polygons)} triangles, box", [round(v, 1) for v in ob.dimensions])
    ob.location = (0, 0, 0)
    return ob


def cladding(d, lo, cell, c, nn, r):
    """places for scanned rock on the core. faces: [kind, x, y, z of the lower edge, nx, ny, scale, depth scale], open behind, so all of
    their outline lies in the rock. fill: [x, y, z of the middle, nx, ny, size], closed blocks over what stays bare"""
    e = d
    for _ in range(4):
        for ax in range(3):
            e = (np.roll(e, 1, ax) + e + np.roll(e, -1, ax)) / 3
    g = np.stack(np.gradient(e), -1)
    lo = np.asarray(lo, np.float32)

    def at(f, p):
        i = np.clip(np.round((np.asarray(p) - lo) / cell).astype(int), 0, np.array(f.shape[:3]) - 1)
        return f[tuple(np.moveaxis(i, -1, 0))]
    faces, box = [], np.zeros((0, 7))                 # middle, normal, half width, half height
    ok = np.nonzero((np.abs(nn[:, 2]) < 0.6) & (c[:, 2] > -1.5))[0]
    for s, tries in ((2.3, 9000), (1.8, 14000), (1.4, 18000), (1.05, 22000), (0.78, 22000)):
        for i in r.choice(ok, tries):
            p, kind = c[i], "dolerite_b" if s > 1.0 and r.random() < 0.4 else "dolerite_a"
            w, hi = {"dolerite_a": (6.9, 4.2), "dolerite_b": (11.1, 3.7)}[kind]
            m = s * r.uniform(0.88, 1.12) * (0.8 if kind == "dolerite_b" else 1.0)
            w, hi = w * m, hi * m
            n = at(g, p)
            n = np.array([n[0], n[1], 0]) / max(float(np.hypot(n[0], n[1])), 1e-6)
            t = np.array([-n[1], n[0], 0])
            q = box[:, :3] - p
            if len(box) and ((np.abs(q @ t) < 0.76 * (box[:, 5] + w / 2)) & (np.abs(q[:, 2]) < 0.78 * (box[:, 6] + hi / 2)) & (np.abs(q @ n) < 5) & (box[:, 3:5] @ n[:2] > 0.2)).any():
                continue
            deep = 1.7 * m * (0.7 if kind == "dolerite_a" else 0.75)                  # how far its front stands before its open back
            for back in (0.2, 0.4, 0.6, 0.75):
                b = p - n * back * deep
                rim = [b + t * u * w / 2 + np.array([0, 0, v * hi / 2]) for u, v in ((-1, -0.9), (-1, 0), (-1, 0.95), (0, 0.95), (1, 0.95), (1, 0), (1, -0.9), (-0.5, 0.95), (0.5, 0.95))]
                if at(d, rim).max() < 0.35:
                    break
            else:
                continue
            faces.append([kind, *(float(k) for k in (b[0], b[1], b[2] - hi / 2, n[0], n[1], m)), 1.7])
            box = np.vstack([box, [*p, n[0], n[1], w / 2, hi / 2]])
    fill, pos = [], np.zeros((0, 4))
    ok = np.nonzero((nn[:, 2] < 0.88) & (c[:, 2] > -1.0))[0]
    for k in range(60000):
        p = c[r.choice(ok)]
        size = 2.0 + 4.6 * r.random() ** 1.7 * (1 - k / 70000)
        gate = abs(p[1]) < 26 and abs(p[0]) < 30
        size = min(size, 3.2) if gate else size
        n = at(g, p)
        n = n / max(float(np.linalg.norm(n)), 1e-6)
        t = np.array([-n[1], n[0], 0]) / max(float(np.hypot(n[0], n[1])), 1e-6)
        q = box[:, :3] - p
        if ((np.abs(q @ t) < 0.86 * box[:, 5]) & (np.abs(q[:, 2]) < 0.86 * box[:, 6]) & (np.abs(q @ n) < 3) & (box[:, 3:5] @ n[:2] > 0.2)).any():
            continue
        if len(pos) and (((pos[:, :3] - p) ** 2).sum(1) < (0.30 * (pos[:, 3] + size)) ** 2).any():
            continue
        pos = np.vstack([pos, [*p, size]])
        fill.append([float(v) for v in (*(p - n * (0.24 if gate else 0.12) * size), n[0], n[1], size)])
    print("arch: scanned faces", len(faces), "blocks between them", len(fill))
    return faces, fill


def arch():
    lo, hi, cell = (-62, -126, -24), (62, 96, 64), 0.66
    x, y, z = grid(lo, hi, cell)
    # one mass of rock, highest above the opening, falling in steps to the headland in the south and to the sea in the north; the
    # opening is cut out of it, so all layers run through (put together from single bodies the span looked like a loaf on two pillars)
    jag, _ = blocks(x, y, z * 0, (13, 11, 9), 71)
    top = np.interp(y, [-104, -96, -78, -64, -50, -44, -30, 6, 18, 27, 34, 41, 48, 54], [14, 27, 36, 41, 44, 50, 55, 56.5, 54, 48, 37, 24, 12, 4]).astype(np.float32) + 1.6 * jag
    half = np.interp(y, [-108, -96, -72, -52, -38, -20, 20, 34, 46, 56], [9, 24, 30, 25, 18, 15.0, 14.5, 15.5, 14, 6]).astype(np.float32) * (1.10 - 0.22 * np.clip(z / 50, 0, 1))
    mid = np.interp(y, [-100, -60, -30, 0, 55], [-3, 2, 2, 0, -2]).astype(np.float32) + 2.5 * vnoise(x * 0, y, z, 30, 72)
    d = np.maximum(np.maximum(np.abs(x - mid) - half, z - top), np.abs(y + 26) - 82)
    rag = 1 + 0.07 * vnoise(x, y, z, (14, 14, 9), 73) + 0.05 * blocks(x, y, z, (7, 7, 5), 74)[0]
    cut = ((np.abs(y + 1.5 * np.sin(z / 9)) / (23.5 * rag)) ** 2.7 + (np.maximum(z, 0) / (35.5 * rag)) ** 2.7) ** (1 / 2.7)
    d = np.maximum(d, (1 - cut) * 23)
    d = smin(d, body(x, y, z, (22, -52), (12, 14), 24, seed=4), 3.0)
    d = np.minimum(d, body(x, y, z, (-29, 62), (12.5, 11.5), 30, taper=0.30, seed=2))
    d = np.minimum(d, body(x, y, z, (16, 60), (8.5, 9.5), 12, taper=0.45, seed=7))
    d = np.minimum(d, body(x, y, z, (29, -98), (7.0, 6.0), 14, taper=0.35, seed=9))
    w = weather(d, x, y, z, 11)
    core = np.hypot(x + 29, y - 62) - 6.2                        # the stack keeps a sound core from the sea floor to its top
    w = np.where(z < 24, np.minimum(w, np.maximum(core, z - 24)), w)
    d = d + (w - d) * (1 - 0.45 * np.clip((27 - np.abs(y)) / 7, 0, 1) * np.clip((z - 22) / 8, 0, 1))      # the span is the soundest rock, or it would have fallen
    # the way through stays free: 41 m wide and 34 m high at least
    gate = np.maximum((np.abs(y) / 22.0) ** 2.4 + (np.maximum(z, 0) / 35.3) ** 2.4 - 1, -1) * 12
    d = np.where(gate < 0, np.maximum(d, -gate), d)
    for f in (np.maximum, np.minimum):      # nothing thinner than about 4 m: slabs and tips that seem to hover
        for _ in range(2):
            for ax in range(3):
                d = f(f(np.roll(d, 1, ax), np.roll(d, -1, ax)), d)
    for ax in range(3):
        d = (np.roll(d, 1, ax) + 10 * d + np.roll(d, -1, ax)) / 12
    d = np.maximum(d, -(z - lo[2] - 1.0))
    # a boulder on a neck of less than about 6 m looks as if it hovered: only what is near the sound core of the rock stays
    six = lambda f, a: f.reduce([a] + [np.roll(a, k, ax) for ax in range(3) for k in (1, -1)])      # noqa: E731
    core = d
    for _ in range(4):
        core = six(np.maximum, core)
    core, _ = rooted(core, z)
    keep = core < 0
    for k in range(6):
        keep = six(np.logical_or, keep)
    d = np.where((d < 0) & ~keep, 0.3, d)
    d, lost = rooted(d, z)
    print("arch: cells without a way down to the sea floor, removed:", lost)
    # places on the flat tops for shrubs (Content/Python/rocks.py)
    ins = d < 0
    top = np.where(ins.any(2), ins.shape[2] - 1 - np.argmax(ins[:, :, ::-1], 2), 0) * cell + lo[2]
    r, spots = np.random.default_rng(3), []
    for _ in range(9000):
        i, j = r.integers(3, top.shape[0] - 3), r.integers(3, top.shape[1] - 3)
        w = top[i - 2:i + 3, j - 2:j + 3]
        p = (float(lo[0] + i * cell), float(lo[1] + j * cell), float(w.min()))
        if w.min() > 8 and w.max() - w.min() < 1.9 and all((p[0] - s[0]) ** 2 + (p[1] - s[1]) ** 2 > 2.6 for s in spots):
            spots.append(p)
    v, q = surface(d, lo, cell)
    # places on the walls for scanned blocks with sharp edges, outside the way through
    e1, e2 = v[q[:, 1]] - v[q[:, 0]], v[q[:, 3]] - v[q[:, 0]]
    nn = np.cross(e1, e2)
    nn /= np.maximum(np.linalg.norm(nn, axis=1), 1e-6)[:, None]
    c = v[q].mean(1)
    walls = []
    for i in r.permutation(len(c)):
        x0, y0, z0 = c[i]
        if abs(nn[i, 2]) < 0.4 and 1 < z0 < 34 and abs(y0) > 25 and nn[i, 1] * -np.sign(y0) < 0.6 and all((x0 - w[0]) ** 2 + (y0 - w[1]) ** 2 + (z0 - w[2]) ** 2 > 50 for w in walls):
            walls.append([float(k) for k in (*c[i], *nn[i])])
    faces, fill = cladding(d, lo, cell, c, nn, r)
    json.dump({"spots": spots, "walls": walls, "faces": faces, "fill": fill, "box": [[float(k) for k in v.min(0)], [float(k) for k in v.max(0)]]}, open(os.path.join(HERE, "out", "eggs", "arch_tops.json"), "w"))
    ob = export("egg_sea_arch", os.path.join(HERE, "out", "eggs"), v, q, 64000, "M_ArchRock", 26, 400)
    low = loose(ob)
    print("arch: pieces", len(low), "lowest points", [round(k, 1) for k in low])
    if max(low) > -1.0:
        raise SystemExit("arch: a piece of rock hangs in the air")
    return ob


def preview(name, cam, look):
    """quick look: Saved/Overhaul/terrain/<name>.png"""
    from mathutils import Vector
    sc = bpy.context.scene
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    c.data.angle = 1.05
    sc.collection.objects.link(c)
    c.location = cam
    c.rotation_euler = (Vector(look) - Vector(cam)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = c
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.show_cavity = True
    sc.display.shading.show_shadows = True
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    sc.render.filepath = os.path.join(HERE, "..", "Saved", "Overhaul", "terrain", name)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    arch()
    if "preview" in sys.argv:
        preview("arch.png", (105, 45, 25), (0, -8, 18))
        preview("arch2.png", (-110, 20, 22), (0, -12, 20))
