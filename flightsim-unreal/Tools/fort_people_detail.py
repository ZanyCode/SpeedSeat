"""Small geometry on the garrison's figures (step of build_fort_people.py): cards of hair on the painted hair, soles, laces, sewn patches on the sleeves.

The cards use a tile of strands that every figure carries in its own picture in the colour of its hair (fort_people_pack.repack leaves the room).
They exist in the first two LODs only and disappear under hats like the other loose hair.
"""
import math

import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

import fort_people_gear as FG
import people_props as PP

TILE = (128, 64)                                               # four tufts side by side, roots at the bottom
STYLE = {                                                      # way the hair lies, length, how far the tips stand off, metres between two cards
    "soldier_h": ("crop", .014, .0035, .0100), "soldier_i": ("crop", .017, .0040, .0100), "officer": ("crop", .020, .0040, .0095), "sailor": ("crop", .011, .0028, .0110),
    "radar": ("back", .034, .0030, .0110), "mechanic_f": ("fringe", .034, .0045, .0092),      # the heads of the soldier avatars bring their own cropped hair
}


def tile(tone, seed=3):
    """(colour with alpha, normal map with relief, both rows counted from the roots), colour linear"""
    w, h = TILE
    S = 4                                                      # drawn larger
    W, H = w * S, h * S
    rnd = np.random.default_rng(seed)
    a, b, nx = np.zeros((H, W)), np.ones((H, W)), np.zeros((H, W))
    yy = (np.arange(H) + .5) / H
    xx = np.arange(W) + .5
    q = W // 4
    for k in range(4):
        for _ in range(17):
            x0, lean, bow = rnd.uniform(.16, .84), rnd.normal(0, .10), rnd.normal(0, .07)
            lo, hi = rnd.uniform(0, .24) ** 1.3, rnd.uniform(.62, .99)
            c = (np.clip(x0 + lean * yy + bow * yy * yy, .06, .94) + k) * q
            r = rnd.uniform(.9, 1.7) * S / 2 * np.clip(np.minimum((yy - lo) / .06, (hi - yy) / .30), 0, 1) ** .6
            d = (xx[None] - c[:, None]) / np.maximum(r[:, None], .01)
            m = (np.abs(d) < 1) & (r[:, None] > .25)
            a[m] = 1
            b[m] = (rnd.uniform(.74, 1.22) * (1 - .30 * np.abs(d) ** 2))[m]
            nx[m] = (d * .55)[m]
    small = lambda v: v.reshape(h, S, w, S).mean((1, 3))      # noqa: E731
    al = small(a)
    shine = 1 + .22 * np.exp(-((np.arange(h) / h - .45) / .16) ** 2)[:, None]
    br = np.where(al > .02, small(b * a) / np.maximum(al, .02), .9) * shine
    C = np.concatenate([np.clip(np.array(tone)[None, None] * br[..., None], 0, 1), np.clip(al * 1.35, 0, 1)[..., None]], 2)
    N = np.concatenate([small(nx)[..., None] * .5 + .5, np.full((h, w, 1), .5), np.ones((h, w, 1)), np.full((h, w, 1), .92)], 2)
    return C, N


def _tree(X):
    t = KDTree(len(X))
    for i, x in enumerate(X):
        t.insert(x, i)
    t.balance()
    return t


def _object(P, name, V, F, UV, colour, mat, gear):
    import bpy
    me = bpy.data.meshes.new(f"{P.name}_{name}")
    me.from_pydata([tuple(map(float, v)) for v in V], [], F)
    me.uv_layers.new(name="Atlas").data.foreach_set("uv", np.array(UV, np.float32).ravel())
    me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.tile(np.array(colour, np.float32), len(me.loops)))
    me.materials.append(bpy.data.materials.get(mat) or bpy.data.materials.new(mat))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new(me.name, me)
    bpy.context.collection.objects.link(o)
    o["gear"], o["want"] = gear, 0
    return o


def hair(P, rect):
    """[object for LOD 0, object for LOD 1]; P.mane = (points, normals) of the painted hair, P.brow = points of the skin next to it"""
    how = STYLE.get(P.name)
    if not how or getattr(P, "mane", None) is None or len(P.mane[0]) < 2000:
        return []
    way, long, lift, gap = how
    X, N = P.mane
    H = np.array(P.rig.joint("head") + P.rig.move)
    rnd = np.random.default_rng(sum(map(ord, P.name)))
    top = X[np.argmax(X[:, 2])]
    crown = np.array((H[0] - .035, H[1], top[2]))              # the whorl
    knot = np.array((H[0] - .115, H[1], H[2] + .055))          # where a plait begins
    allX = np.concatenate([X[::4], P.brow[0][::4]])
    allN = np.concatenate([N[::4], P.brow[1][::4]])
    skull = _tree(allX)
    skin = _tree(P.brow[0][::4])
    edge = np.array([skin.find(x)[2] for x in X[::7]])
    x7, n7 = X[::7], N[::7]
    near_ear = (np.abs(x7[:, 1] - H[1]) > .064) & (x7[:, 2] < H[2] + .090) & (x7[:, 0] > H[0] - .025)      # nothing grows on the ears
    order = rnd.permutation(len(x7))
    order = order[np.argsort(edge[order] > .006, kind="stable")]      # the hairline first and denser
    left = ~near_ear
    pick = []
    for i in order:
        if left[i]:
            pick.append(i)
            left &= np.linalg.norm(x7 - x7[i], axis=1) > (gap * .55 if edge[i] < .006 else gap)
    res = []
    brim = P.ez + .030                                         # what grows lower than this stays in sight under a cap
    low = [i for i in pick if x7[i][2] < brim]
    high = [i for i in pick if x7[i][2] >= brim]
    for lod, some, gear in ((0, high, -1), (1, high[::3], -1), (0, low, 0), (1, low[::3], 0)):
        if not some:
            continue
        V, F, UV = [], [], []
        for i in some:
            x, n = x7[i], n7[i] / max(np.linalg.norm(n7[i]), 1e-6)
            if way == "crop" or way == "fringe" and x[0] > H[0] + .035:
                d = x - crown
                d = d + np.array((.02 if x[0] > crown[0] else 0, 0, -.015))
            else:
                d = knot - x
                if np.linalg.norm(d) < .035:
                    continue
            d = d - n * (d @ n)
            if np.linalg.norm(d) < 1e-3:
                continue
            d = d / np.linalg.norm(d)
            s = np.cross(n, d)
            turn = rnd.normal(0, .22 if way == "crop" else .10)
            d, s = d * math.cos(turn) + s * math.sin(turn), s * math.cos(turn) - d * math.sin(turn)
            L = long * rnd.uniform(.75, 1.25) * (.62 if edge[i] < .006 and way == "crop" else 1)
            if way == "fringe" and x[0] > H[0] + .035:         # the tips end above the lids, each at its own height
                L = min(L, max(.010, (x[2] - P.ez - rnd.uniform(.008, .017)) / .85))
            w = (.0060 if way == "crop" else .0070) * rnd.uniform(.85, 1.2) * (1.7 if lod else 1)
            root = x - d * (.24 * L if edge[i] < .006 and way == "back" else .15 * L)      # combed back: the roots reach out over the painted edge
            c = len(V)
            for t, up in ((0, -.0004), (.5, .55 * lift), (1, lift * rnd.uniform(.5, 1.2))):
                q = root + d * L * t
                _, j, _ = skull.find(q)
                m = allN[j] / max(np.linalg.norm(allN[j]), 1e-6)
                q = q + m * ((allX[j] - q) @ m + up + .0007)
                V += [q - s * w, q + s * w]
            k = int(rnd.integers(4))
            u0, u1 = rect[0] + (k + .04) / 4 * rect[2], rect[0] + (k + .96) / 4 * rect[2]
            if rnd.random() < .5:
                u0, u1 = u1, u0
            vv = [rect[1] + rect[3] * (.02 + .96 * t) for t in (0, .5, 1)]
            for a in (0, 1):
                F.append((c + 2 * a, c + 2 * a + 1, c + 2 * a + 3, c + 2 * a + 2))
                UV += [(u0, vv[a]), (u1, vv[a]), (u1, vv[a + 1]), (u0, vv[a + 1])]
        o = _object(P, f"cards{lod}{gear}", V, F, UV, (0, 0, 0, .74), "Cut", gear)
        o["lod"], o["bone"] = lod, "head"
        res.append(o)
    print("STEP hair", P.name, way, len(pick), "cards", flush=True)
    return res


def boots(P, B):
    """soles with a heel, laces over the instep and up the shaft"""
    r = []
    X = B.X
    shaft = P.spec.get("blouse")
    for s, sg in (("L", 1), ("R", -1)):
        a, toe = (np.array(B.j(b + "." + s)) for b in ("foot", "toe3-1"))
        f = (toe - a) * (1, 1, 0)
        f /= np.linalg.norm(f)
        side = np.array((-f[1], f[0], 0))
        near = X[(X[:, 2] < .035) & (X[:, 1] * sg > 0) & (np.linalg.norm((X - a)[:, :2], axis=1) < .26)]
        if len(near) < 12:
            continue
        z0 = float(X[:, 2].min())
        u, v = (near - a) @ f, (near - a) @ side
        lo, hi = u.min(), u.max()
        Q = np.stack([u, v], 1)                                # outline: the farthest point of the shoe in every direction, rounded off
        c0 = np.array(((lo + hi) / 2, (v.min() + v.max()) / 2))
        A = 2 * math.pi * np.arange(72) / 72
        D = np.stack([np.cos(A), np.sin(A)], 1)
        far = (Q @ D.T).max(0) + .0012
        far = (far + np.roll(far, 1) + np.roll(far, -1)) / 3
        ring = []
        for i in range(0, 72, 3):                              # corner of two neighbouring tangents of the hull
            d1, d2, f1, f2 = D[i], D[(i + 3) % 72], far[i], far[(i + 3) % 72]
            ring.append(tuple(np.linalg.solve(np.array((d1, d2)), np.array((f1, f2)))))
        n = len(ring)
        V, T, F, run = [], [], [], 0
        for z, k in ((z0, .985), (z0 + .0150, 1.0), (z0 + .0180, .90)):
            for c, m in ring:
                p = a + f * ((c - (lo + hi) / 2) * k + (lo + hi) / 2) + side * m * k
                arch = .008 * max(0, 1 - abs((c - lo) / (hi - lo) - .40) / .09) if z == z0 else 0      # the gap before the heel
                V.append(Vector((p[0], p[1], z + arch)))
        for j in range(3):
            run = 0
            for i in range(n + 1):
                T.append((run, V[j * n + i % n].z))
                run += (V[i % n] - V[(i + 1) % n]).length
        for j in range(2):
            for i in range(n):
                q = [j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i]
                t = [j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i]
                e = (V[q[1]] - V[q[0]]).cross(V[q[3]] - V[q[0]])
                if e.dot(V[q[0]] - Vector(a + f * (lo + hi) / 2)) < 0:
                    q, t = q[::-1], t[::-1]
                F.append((q, t))
        r.append(FG.piece((V, T, F), "black", 0, 0, .9))
        # laces: rays from the front above, lower rows look down on the instep, upper ones straight at the shaft
        if not shaft:                                          # the trousers hang over the instep
            continue
        rows = []
        last = shaft - .012
        for i in range(8):
            t = i / 7
            tilt = math.radians(66 - 62 * min(1, t * 1.5))
            d = -(f * math.cos(tilt) + np.array((0, 0, math.sin(tilt))))
            z = a[2] - .022 + (last - a[2] + .022) * max(0, (t - .25) / .75)
            o = a + f * (.082 * max(0, 1 - t / .55)) + np.array((0, 0, z - a[2]))
            row = []
            for y in (-.017, 0, .017):
                h = B.hit(o + side * y - d * .12, d, .0016)
                if h is None or np.linalg.norm(np.array(h[0]) - o) > .09:
                    break
                row.append(h[0])
            if len(row) == 3 and (not rows or (rows[-1][1] - row[1]).length > .007):
                rows.append(row)
        for p, q in zip(rows, rows[1:]):
            for x, y in (((p[0], (p[1] + q[1]) / 2 + (p[1] - Vector(a)).normalized() * .001, q[2])), None), ((p[2], (p[1] + q[1]) / 2 + (p[1] - Vector(a)).normalized() * .002, q[0]), None):
                r.append(FG.piece(FG.metres(PP.tube([tuple(c) for c in x], [.0017] * 3, 4, 1, 1)), "web", 0, 0, .9))
        for row in rows:                                       # eyelets
            for e in (row[0], row[2]):
                r.append(FG.piece(FG.solid((.005, .005, .003), .001, 1, Matrix.Translation(e)), "metal", 0, 0, .45))
    return r


def patches(P, B):
    """the emblem on both sleeves as a sewn piece of cloth: sharp, while the clothes' picture is coarse"""
    r = []
    for s, sg in (("L", 1), ("R", -1)):
        if s not in getattr(P, "sewn", ()):                    # only where the picture has one: on cloth
            continue
        a, e = (np.array(B.j(b + "." + s)) for b in ("upperarm01", "lowerarm01"))
        ax = (e - a) / np.linalg.norm(e - a)
        out = np.cross(ax, (1, 0, 0)) * sg
        out = -out if out[1] * sg < 0 else out
        out /= np.linalg.norm(out)
        at = P.spec.get("emblem", (.105, 0))                    # metres down the arm and to the front
        c = a + ax * at[0] + np.array((at[1], 0, 0))
        V, T, F, n = [], [], [], 14
        for rr in (0, .55, 1.0):
            for k in range(n if rr else 1):
                w = 2 * math.pi * k / n
                u, v = rr * math.cos(w), rr * math.sin(w)      # u to the front of the figure's left, v up to the shoulder
                o = c + np.array((-sg, 0, 0)) * u * .034 - ax * v * .034
                h = B.hit(o + out * .12, -out, .0018 if at[1] == 0 else .0036)
                if h is None or np.linalg.norm(np.array(h[0]) - o) > .10:
                    return r
                V.append(h[0])
                T.append((.5 + .485 * u, .5 + .485 * v))
        for k in range(n):
            for q in ([0, 1 + k, 1 + (k + 1) % n], [1 + k, 1 + n + k, 1 + n + (k + 1) % n, 1 + (k + 1) % n]):
                w = (V[q[1]] - V[q[0]]).cross(V[q[2]] - V[q[0]])
                q = q[::-1] if w.dot(Vector(out)) < 0 else q
                F.append((q, q))
        r.append(FG.piece((V, T, F), "emblem", 0, 0, .85, None, None, True))
    return r
