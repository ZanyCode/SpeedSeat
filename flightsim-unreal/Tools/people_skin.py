"""Skin seen from close by, worked out on the finished texture of a figure: pores and folds, creases over the joints, tendons, veins, nails,
hairs on the forearm, gloss. Called by build_people.make for figures with "detail" (the arms of the jeep's driver, right in front of the eye).

The texture points know where they lie on the posed body (baked), so everything is a height in metres there and no seam shows.
"""
import bpy
import numpy as np


def _hash(i, k):
    q = (i[..., 0] * 73856093) ^ (i[..., 1] * 19349663) ^ (i[..., 2] * 83492791) ^ (k * 2654435761 % 2147483647)
    q = (q ^ (q >> 13)) * 1274126177 & 0x7fffffff
    return ((q ^ (q >> 16)) & 0xffff).astype(np.float32) / 65535


def noise(p, k=0):
    """-1..1, one lump per unit"""
    i = np.floor(p).astype(np.int64)
    f = (p - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    r = 0
    for c in range(8):
        o = np.array([c & 1, c >> 1 & 1, c >> 2])
        r = r + _hash(i + o, k) * np.prod(np.where(o, f, 1 - f), -1)
    return r * 2 - 1


def grooves(p, k, width):
    """1 in the furrows between irregular cells of size 1"""
    i = np.floor(p).astype(np.int64)
    a = np.full(len(p), 9, np.float32)
    b = a.copy()
    for c in range(27):
        q = i + np.array([c % 3 - 1, c // 3 % 3 - 1, c // 9 - 1])
        d = np.sqrt(sum((q[:, x] + .1 + .8 * _hash(q, k + x) - p[:, x]) ** 2 for x in range(3))).astype(np.float32)
        b = np.minimum(b, np.maximum(a, d))
        a = np.minimum(a, d)
    return np.exp(-((b - a) / width) ** 2)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def where(H, pairs):
    """position, normal and kind of every texture point"""
    size, res = H.SIZE, []
    for what in ("POS", "NRM", "KIND"):
        im = H.image("w_" + what, True, (0, 0, 0, 1))
        for low, _, kind in pairs:
            for m in low.data.materials:
                N, L = m.node_tree.nodes, m.node_tree.links
                e = N.get(what) or N.new("ShaderNodeEmission")
                e.name = what
                if what == "KIND":
                    e.inputs[0].default_value = (1, float(kind == "body"), 0, 1)
                else:
                    g, v = N.new("ShaderNodeNewGeometry"), N.new("ShaderNodeVectorMath")
                    v.operation = "ADD"
                    v.inputs[1].default_value = (2, 2, 2)
                    L.new(g.outputs["Position" if what == "POS" else "Normal"], v.inputs[0])
                    L.new(v.outputs[0], e.inputs[0])
            H.bake(low, None, im, "EMIT", what)
        q = np.empty(size * size * 4, np.float32)
        im.pixels.foreach_get(q)
        res.append(q.reshape(size, size, 4)[..., :3] - (0 if what == "KIND" else 2))
    return res


def arms(H, P, pairs, px):
    """right hand and left forearm of the driver"""
    r = P.rig
    pos, nor, kind = where(H, pairs)
    du, dv = (np.roll(pos, -1, 1) - np.roll(pos, 1, 1)) / 2, (np.roll(pos, -1, 0) - np.roll(pos, 1, 0)) / 2
    lu, lv = np.linalg.norm(du, axis=-1), np.linalg.norm(dv, axis=-1)
    skin = (kind[..., 1] > .5) & (kind[..., 0] > .5)
    ok = skin & (lu > 2e-5) & (lv > 2e-5) & (lu < .003) & (lv < .003)
    ys, xs = np.nonzero(skin)
    p, n = pos[ys, xs].astype(np.float64), nor[ys, xs]
    A = lambda v: np.array(tuple(v))                                                          # noqa: E731
    up = {s: A(r.hand_frame(s).col[2]) for s in "LR"}
    turned = lambda b, v: A(r.m(b).to_3x3() @ H.Vector(v))                                    # noqa: E731
    middle = (r.at("upperarm01.L").y + r.at("upperarm01.R").y) / 2
    left = p[:, 1] > middle
    h, tone, gloss, dirt = np.zeros(len(p), np.float32), np.ones(len(p), np.float32), np.ones(len(p), np.float32), np.zeros(len(p), np.float32)
    tint = np.ones((len(p), 3), np.float32)

    # everywhere: furrows of the skin, larger folds, small lumps
    fine, wide, lump = grooves(p / .0016, 1, .20), grooves(p / .0052, 5, .11), noise(p / .009, 9)
    spots = .6 * noise(p / .021, 12) + .4 * noise(p / .006, 13)
    h += -.000085 * fine - .000050 * wide + .00018 * lump
    dirt += .15 * fine + .08 * wide
    tone *= 1 + .12 * spots
    gloss *= 1 + .20 * fine + .16 * spots

    # ---- hand
    R = ~left
    best, dist = np.full(len(p), -1), np.full(len(p), 9.0)
    segs = []
    for i in range(1, 6):
        for j in range(0, 4):
            if j == 0 and i == 1:
                continue
            b = f"finger{i}-{max(j, 1)}.R"
            a = A(r.at("wrist.R")) if j == 0 else A(r.at(b))
            e = A(r.at(b)) if j == 0 else A(r.m(b) @ r.joint(b, "tail"))
            d = (e - a) / np.linalg.norm(e - a)
            z = turned("wrist.R" if j == 0 else b, up["R"])
            z = z - d * z.dot(d)
            z /= np.linalg.norm(z)
            segs.append((i, j, a, e, d, z, np.cross(d, z)))
    for k, (i, j, a, e, d, z, y) in enumerate(segs):
        t = np.clip((p - a) @ d, 0, np.linalg.norm(e - a))
        q = np.linalg.norm(p - a - t[:, None] * d, axis=1)
        m = R & (q < dist)
        best[m], dist[m] = k, q[m]
    for k, (i, j, a, e, d, z, y) in enumerate(segs if not P.spec.get("photo") else ()):      # a photographed skin has its own knuckles and nails
        m = np.nonzero(best == k)[0]
        near = np.nonzero(R & (np.linalg.norm(p - a, axis=1) < .022))[0]
        back = step(-.1, .45, n[near] @ z)
        s, l = (p[near] - a) @ d, (p[near] - a) @ y
        big = 1.35 if i == 1 else 1.0
        if j >= 2:                                             # creases over the joints
            g = back * np.exp(-(s / (.0062 * big)) ** 2)
            w = np.sin(s / (.0025 * big) * 2 * np.pi + 1.3 * noise(p[near] / .006, 20 + k) + (l / .007) ** 2 * .9)
            line = np.clip(w, 0, 1) ** 3
            h[near] -= .00042 * g * line * big
            h[near] += .00055 * g * big
            dirt[near] += g * (.46 * line + .16)
            gloss[near] *= 1 + .15 * g
        if j == 1:                                             # knuckles
            g = back * np.exp(-((s / .011) ** 2 + (l / .009) ** 2))
            w = np.sin(s / .0034 * 2 * np.pi + 1.5 * noise(p[near] / .007, 40 + k) + (l / .009) ** 2 * .8)      # the skin over the knuckle lies in folds
            line = np.clip(w, 0, 1) ** 3 * (i > 1)            # not at the root of the thumb, that lies in the flat of the hand
            h[near] += .0017 * g - .00030 * g * line
            dirt[near] += .20 * g + .30 * g * line
        if j == 0:                                             # tendons from the wrist to the knuckles
            s, l = (p[m] - a) @ d, (p[m] - a) @ y
            g = step(.1, .6, n[m] @ z) * step(.010, .035, s) * (1 - step(np.linalg.norm(e - a) - .012, np.linalg.norm(e - a), s))
            h[m] += .0011 * g * np.exp(-(l / .0040) ** 2)
            dirt[m] += .06 * g * np.exp(-((np.abs(l) - .0065) / .003) ** 2)
        if j == 3:                                             # nail: smooth plate in a groove
            w = np.radians(-46 if i == 1 else 0)               # the nail of the thumb looks to the side
            z, y = z * np.cos(w) + y * np.sin(w), y * np.cos(w) - z * np.sin(w)
            s, l = (e - p[m]) @ d, (p[m] - a) @ y
            hw, long_ = (.0074, .0068) if i == 1 else (.0054, .0055)
            x = np.maximum(np.abs(l) / hw, np.abs(s - long_ - .0016) / long_) ** 1.0
            x = ((np.abs(l) / hw) ** 3.2 + (np.abs(s - long_ - .0016) / long_) ** 3.2) ** (1 / 3.2)
            f = step(.25, .5, n[m] @ z)
            plate, edge = f * (1 - step(.90, 1.0, x)), f * np.exp(-((x - 1.02) / .09) ** 2)
            keep = 1 - plate
            h[m] = h[m] * keep + .00015 * plate - .00030 * edge
            dirt[m] = dirt[m] * keep + .34 * edge
            gloss[m] = gloss[m] * keep + .86 * plate
            tint[m] = tint[m] * keep[:, None] + plate[:, None] * np.array([.92, .80, .74])
            tone[m] = tone[m] * keep + plate
    # veins: lines where a slow noise passes zero, drawn out along the arm
    hf, wr, el = r.m("wrist.R").to_3x3() @ r.hand_frame("R"), A(r.at("wrist.L")), A(r.at("lowerarm01.L"))
    axis = (wr - el) / np.linalg.norm(wr - el)
    for m, d, z, o, wide_, amp in ((R, A(hf.col[0]), A(hf.col[2]), A(r.at("wrist.R")), .020, .00075), (left, axis, turned("lowerarm02.L", up["L"]), el, .034, .0008)):
        m = np.nonzero(m)[0]
        q = (p[m] - o) / wide_
        q = q - np.outer(q @ d, d) * .68
        v = noise(q, 31) + .35 * noise(q * 2.3, 32)
        k = np.exp(-(v / .10) ** 2) * step(-.25, .35, noise(q * .8, 33) + .25)
        s = (p[m] - o) @ d
        g = step(-.25, .4, n[m] @ z) * (1 - step(.075, .095, s) if amp < .00078 else 1)
        h[m] += amp * k * g
        tint[m] *= 1 - (k * g)[:, None] * np.array([.13, .07, .02])
    # the soles of the hand carry no hair and shine less; the forearm is a little rougher in the crook
    H_ = np.zeros(px["c"].shape[:2], np.float32)
    H_[ys, xs] = h
    su, sv = [np.where(ok, (np.roll(H_, -1, ax) - np.roll(H_, 1, ax)) / 2 / np.maximum(l, 2e-5), 0) for ax, l in ((1, lu), (0, lv))]
    edge = ~(np.roll(ok, 1, 0) & np.roll(ok, -1, 0) & np.roll(ok, 1, 1) & np.roll(ok, -1, 1))
    su[edge] = sv[edge] = 0
    xy = px["n"][..., :2] * 2 - 1 + np.stack([-np.clip(su, -.9, .9), -np.clip(sv, -.9, .9)], -1)
    xy /= np.maximum(1, np.linalg.norm(xy, axis=-1) / .95)[..., None]
    px["n"][..., :2] = np.where(skin[..., None], xy * .5 + .5, px["n"][..., :2])
    c = px["c"][ys, xs, :3]
    c = c + (c @ np.array([.3, .6, .1], np.float32)[:, None] - c) * .20       # the skin of the pack is too orange in the sun
    px["c"][ys, xs, :3] = np.clip(c * (np.maximum(tint * tone[:, None] * (1 - np.clip(dirt, 0, .6))[:, None], .05)) ** (1 / 2.2), 0, 1)
    px["n"][ys, xs, 2] *= 1 - .5 * np.clip(dirt, 0, .7)
    al = np.ones(H_.shape, np.float32)
    al[ys, xs] = np.clip(gloss * .92, .4, 1)
    px["n"][..., 3] = al

    # ---- short hairs on the forearm, drawn from point to point of the texture along the arm
    rg = np.random.default_rng(4)
    fore = np.nonzero(left & ok[ys, xs])[0]
    t = ((p[fore] - el) @ axis) / np.linalg.norm(wr - el)
    fore = fore[(t > .15) & (t < .97) & (n[fore] @ turned("lowerarm02.L", up["L"]) > -.35)]
    if len(fore):
        ink = np.zeros(H_.shape, np.float32)
        for i in rg.choice(fore, 1900):
            y, x = float(ys[i]), float(xs[i])
            side = np.cross(n[i], axis)
            d = axis + side * rg.normal(.25, .28)
            z = n[i] @ turned("lowerarm02.L", up["L"])
            dark = rg.uniform(.10, .30) * step(-.35, .35, z) * step(.12, .4, (p[i] - el) @ axis / np.linalg.norm(wr - el))
            long_ = int(rg.uniform(10, 30))
            for k in range(long_):
                a, b = int(y) % (H.SIZE - 1), int(x) % (H.SIZE - 1)
                if not ok[a, b]:
                    break
                for da, db in ((0, 0), (0, 1), (1, 0), (1, 1)):                               # soft line, not a staircase
                    f = (1 - abs(y - a - da)) * (1 - abs(x - b - db))
                    ink[a + da, b + db] = max(ink[a + da, b + db], dark * f * (1 - k / long_) * 1.3)
                g = np.array([du[a, b] @ d / lu[a, b] ** 2, dv[a, b] @ d / lv[a, b] ** 2])
                g /= max(np.linalg.norm(g), 1e-9)
                x, y = x + g[0], y + g[1]
                d = d + side * .012
        px["c"][..., :3] *= (1 - ink)[..., None]
    print("SKIN", len(p), "points, height mm", [round(float(v) * 1000, 2) for v in np.percentile(h, (1, 50, 99))], flush=True)
