"""Two steps of build_fort_people.py: the painted picture in a smaller atlas (faces as sharp as before, clothes coarser), and what moves in a face.

repack: the pieces of the 1024 x 1024 picture are laid out again on half of it, only moved and scaled, never turned: the normal map stays right.
faces: vertex groups face:1/2 eyeballs, 3/4 upper lids, 5 lower jaw (left, right); the vertex shader (import_fort_people.py) moves them.
"""
import math

import numpy as np

SIZES = (512, 1024), (1024, 512)                               # upright or lying, whatever leaves more for the clothes
CELL = 2                                                       # pixels of one cell when the pieces look for a place


def _fill(tri, w, h, grow=.5):
    """cells (y, x) of a triangle and their barycentric coordinates; everything within `grow` cells counts"""
    a, b, d = tri
    x0, y0 = np.maximum(np.floor(tri.min(0) - grow).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(tri.max(0) + grow).astype(int), (w - 1, h - 1))
    det = (b[0] - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (b[1] - a[1])
    if x1 < x0 or y1 < y0 or abs(det) < 1e-9:
        return None
    yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
    u = ((xx - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (yy - a[1])) / det
    v = ((b[0] - a[0]) * (yy - a[1]) - (xx - a[0]) * (b[1] - a[1])) / det
    e = grow / max(math.sqrt(abs(det)), .7)
    m = (u >= -e) & (v >= -e) & (u + v <= 1 + e)
    return yy[m], xx[m], u[m], v[m]


def _pieces(pairs, n):
    """[dict(tris in pixels of the old picture, loops per object, kind)]"""
    from build_people import islands
    res = []
    for oi, (o, kind) in enumerate(pairs):
        me = o.data
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers["Atlas"].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2).astype(float) * n - .5
        me.calc_loop_triangles()
        at, ix = {}, []
        for q in np.round(uv, 2):
            ix.append(at.setdefault(tuple(q), len(at)))
        faces = [list(p.loop_indices) for p in me.polygons]
        name = islands([[ix[j] for j in f] for f in faces], len(at))
        got = {}
        for f, k in enumerate(name):
            got.setdefault(k, dict(o=oi, kind=kind, faces=[], tris=[]))["faces"].append(f)
        for t in me.loop_triangles:
            got[name[t.polygon_index]]["tris"].append(uv[list(t.loops)])
        eye = me.attributes.get("eye")
        for p in got.values():
            p["tris"] = np.array(p["tris"])
            p["loops"] = np.array([j for f in p["faces"] for j in faces[f]])
            p["eye"] = bool(eye and eye.data[p["faces"][0]].value)
            p["down"] = float(np.mean([me.polygons[f].normal.z for f in p["faces"]])) < -.75
            p["uv"] = uv
            q = p["tris"]
            p["area"] = float(np.abs(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])).sum() / 2)
            res.append(p)
    return res


def _place(P, scale, W, H):
    """corner of every piece in cells, or None when they do not fit"""
    w, h = W // CELL, H // CELL
    occ = np.zeros((h, w))
    occ[-1], occ[:, -1] = 1, 1
    big = sorted(range(len(P)), key=lambda i: -P[i]["area"] * scale[i] ** 2)
    pos = [None] * len(P)
    for i in big:
        q = P[i]["tris"] * scale[i] / CELL
        lo = np.floor(q.min((0, 1))) - 1
        q = q - lo
        bw, bh = (np.ceil(q.max((0, 1))) + 2).astype(int)
        if bw >= w or bh >= h:
            return None
        m = np.zeros((bh, bw))
        for t in q:
            r = _fill(t, bw, bh, 1.05)
            if r:
                m[r[0], r[1]] = 1
        c = np.fft.irfft2(np.fft.rfft2(occ) * np.conj(np.fft.rfft2(m, (h, w))), (h, w))[:h - bh + 1, :w - bw + 1]
        y, x = np.nonzero(c < .5)
        if not len(y):
            return None
        k = np.argmin(np.maximum((x + bw) / w, (y + bh) / h) + .15 * (x / w + y / h))
        occ[y[k]:y[k] + bh, x[k]:x[k] + bw] += m
        occ = np.minimum(occ, 1)
        pos[i] = (np.array((x[k], y[k])) - lo) * CELL
    return pos


def repack(P, pairs, px, tile=None):
    """new texture points in every object; {"c": picture, "n": normal map at half its size}. tile: (colour, normal) of a small picture that is laid in as it is, P.tile = its place"""
    n = px["c"].shape[0]
    Q = _pieces(pairs, n)
    head = [i for i, p in enumerate(Q) if pairs[p["o"]][0].get("head") and p["kind"] != "hair" and not p["eye"]]
    face = max(head, key=lambda i: Q[i]["area"])
    if tile:
        th, tw = tile[0].shape[:2]
        Q.append(dict(tris=np.array([[(0, 0), (tw, 0), (tw, th)], [(0, 0), (tw, th), (0, th)]], float), area=float(tw * th), tile=True))

    def scales(s):
        r = []
        for i, p in enumerate(Q):
            if p.get("tile"):
                r.append(1.0)
                continue
            o = pairs[p["o"]][0]
            r.append(1.0 if i == face or p["eye"] else max(s, .8) if p["kind"] == "hair" else .5 if o.get("head") else .6 * s if p["down"] else s)
        return r
    best = None
    for w, h in SIZES:
        lo, hi = best[0] if best else .25, 1.0
        while hi - lo > .012:
            s = (lo + hi) / 2
            q = _place(Q, scales(s), w, h)
            if q:
                best, lo = (s, q, w, h), s
            else:
                hi = s
    s, pos, W, H = best
    sc = scales(s)
    print("STEP atlas", P.name, len(Q), "pieces, clothes at", round(s, 2), (W, H), flush=True)
    SS = 2
    acc = {k: np.zeros((H * SS, W * SS, 4), np.float32) for k in "cn"}
    on = np.zeros((H * SS, W * SS), bool)
    for p, k, at in zip(Q, sc, pos):
        if p.get("tile"):
            P.tile = np.round(at).astype(int)
            continue
        for t in p["tris"]:
            a = (t * k + at + .5) * SS - .5
            r = _fill(a, W * SS, H * SS, 1.2)
            if not r:
                continue
            yy, xx, u, v = r
            old = t[0] + u[:, None] * (t[1] - t[0]) + v[:, None] * (t[2] - t[0])
            i = np.clip(np.floor(old).astype(int), 0, n - 2)
            f = np.clip(old - i, 0, 1)
            w = np.stack([(1 - f[:, 0]) * (1 - f[:, 1]), f[:, 0] * (1 - f[:, 1]), (1 - f[:, 0]) * f[:, 1], f[:, 0] * f[:, 1]], 1)
            for c in "cn":
                g = np.stack([px[c][i[:, 1], i[:, 0]], px[c][i[:, 1], i[:, 0] + 1], px[c][i[:, 1] + 1, i[:, 0]], px[c][i[:, 1] + 1, i[:, 0] + 1]], 1)
                acc[c][yy, xx] = (g * w[..., None]).sum(1)
            on[yy, xx] = True
        o = pairs[p["o"]][0]
        d = o.data.uv_layers["Atlas"].data
        for j in p["loops"]:
            x, y = p["uv"][j] * k + at + .5
            d[int(j)].uv = (x / W, y / H)
    alpha = np.where(on, acc["c"][..., 3], 0)
    for _ in range(14):                                        # the colour goes on beyond the edge: smaller versions of the picture mix nothing dark in
        e = np.pad(on, 1)
        cnt = sum(e[1 + a:e.shape[0] - 1 + a, 1 + b:e.shape[1] - 1 + b].astype(np.float32) for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0)))
        new = ~on & (cnt > 0)
        for c in "cn":
            q = np.pad(acc[c] * on[..., None], ((1, 1), (1, 1), (0, 0)))
            t = sum(q[1 + a:q.shape[0] - 1 + a, 1 + b:q.shape[1] - 1 + b] for a, b in ((0, 1), (0, -1), (1, 0), (-1, 0)))
            acc[c][new] = t[new] / cnt[new][:, None]
        on = on | new
    acc["n"][~on] = (.5, .5, 1, 1)
    acc["c"][..., 3] = alpha
    out = {k: v.reshape(H, SS, W, SS, 4).mean((1, 3)) for k, v in acc.items()}
    if tile:
        x, y = P.tile
        P.tile = (x / W, y / H, tw / W, th / H)
        out["c"][y:y + th, x:x + tw], out["n"][y:y + th, x:x + tw] = tile
    out["n"] = out["n"].reshape(H // 2, 2, W // 2, 2, 4).mean((1, 3))
    return out


# ---------------------------------------------------------------- faces

def faces(P, pairs, avatars):
    """marks eyeballs, lids and jaw of the head; {eyes: middles of the balls (left, right), shut: degrees the lids go down, jaw: its joint}, metres in the frame of the mesh"""
    from mathutils.kdtree import KDTree
    A, HD = avatars
    k = P.spec.get("size", 1.0)
    off = np.array(A.J["neck01"] - HD.J["neck01"]) if A is not HD else np.zeros(3)
    X = (HD.V + off) * k + np.array(P.rig.move)
    w = lambda *n: sum((HD.face[q] for q in HD.face if any(a in q for a in n)), np.zeros(len(HD.V)))      # noqa: E731
    jaw = np.clip(w("Jaw", "BottomLip", "MouthBottom", "Tongue") + .5 * w("MouthCorner"), 0, 1)
    lid = HD.lid / np.maximum(HD.lid.max(0), 1e-6)             # right, left
    kd = KDTree(len(X))
    for i, x in enumerate(X):
        kd.insert(x, i)
    kd.balance()
    balls, n = {1: [], -1: []}, [0, 0, 0]
    for o, kind in pairs:
        if not o.get("head"):
            continue
        ball = set()
        at = o.data.attributes.get("eye")
        if at and kind == "scan":
            for f, e in zip(o.data.polygons, at.data):
                if e.value:
                    ball.update(f.vertices)
        g = {i: o.vertex_groups.new(name=f"face:{i}") for i in range(1, 6)}
        for v in o.data.vertices:
            side = 1 if v.co.y > 0 else -1
            if v.index in ball:
                g[1 if side > 0 else 2].add([v.index], 1.0, "REPLACE")
                balls[side].append(tuple(v.co))
                n[0] += 1
                continue
            _, i, d = kd.find(v.co)
            if d > .012:
                continue
            a = lid[i, 1 if side > 0 else 0]
            if a > .02:
                g[3 if side > 0 else 4].add([v.index], float(a), "REPLACE")
                n[1] += 1
            elif jaw[i] > .02:
                g[5].add([v.index], float(jaw[i]), "REPLACE")
                n[2] += 1
    eyes = []
    for side in (1, -1):
        Y = np.array(balls[side])
        c = np.linalg.lstsq(np.concatenate([2 * Y, np.ones((len(Y), 1))], 1), (Y ** 2).sum(1), rcond=None)[0][:3]
        eyes.append(c if np.linalg.norm(c - Y.mean(0)) < .02 else Y.mean(0))
    # how far the edge of the upper lid is from the lower one, seen from the middle of the ball
    shut = []
    low = w("BlinkBottom")
    low = low / max(low.max(), 1e-6)
    for s, (side, c) in enumerate(zip((1, -1), eyes)):
        q = X - c
        near = (np.linalg.norm(q, axis=1) < .022) & (q[:, 0] > .004) & (np.abs(q[:, 1]) < .006) & ~HD.eyes
        ang = np.degrees(np.arctan2(q[:, 2], q[:, 0]))
        up, dn = near & (lid[:, 1 - s] > .8), near & (low > .6)
        shut.append(float(np.clip(ang[up].min() - ang[dn].max(), 12, 60)) if up.any() and dn.any() else 34.0)
    j = (np.array(HD.jaw) + off) * k + np.array(P.rig.move) if HD.jaw is not None else eyes[0] * (0, 0, 1) + (0, 0, -.03)
    print("STEP face", P.name, "eye, lid, jaw points", n, "eyes", np.round(eyes, 3).tolist(), "shut", np.round(shut, 1).tolist(), "jaw", np.round(j, 3).tolist(), flush=True)
    return {"eyes": [[float(x) for x in e] for e in eyes], "shut": shut, "jaw": [float(x) for x in j]}
