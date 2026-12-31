"""People made from the Microsoft Rocketbox avatars (MIT licence, github.com/microsoft/Microsoft-Rocketbox, Tools/fetch_people.py).

A figure = body of one avatar, head of the same or another one, put into the poses of people_figures.py. The avatars' own texture points, colours and
normal maps are baked into one atlas per figure by build_people.py. Skin tone and the colours of the clothes can be changed.
"""
import glob
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector

import people_mh as MH

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get("SSF_ROCKETBOX") or os.path.join(os.path.dirname(HERE), "Downloads", "rocketbox")
WORK = os.path.join(HERE, "out", "people", "rb")

# bone of the poses -> (bone of the avatars, parent); the second kind (None) is made here
BONES = {"root": ("Pelvis", None), "spine05": (None, "root"), "spine04": ("Spine", "spine05"), "spine03": ("Spine1", "spine04"), "spine02": ("Spine2", "spine03"), "spine01": (None, "spine02"),
         "neck01": ("Neck", "spine01"), "neck02": (None, "neck01"), "neck03": (None, "neck02"), "head": ("Head", "neck03")}
for S in "LR":
    BONES.update({f"clavicle.{S}": (f"{S} Clavicle", "spine01"), f"upperarm01.{S}": (f"{S} UpperArm", f"clavicle.{S}"), f"lowerarm01.{S}": (f"{S} Forearm", f"upperarm01.{S}"),
                  f"lowerarm02.{S}": (None, f"lowerarm01.{S}"), f"wrist.{S}": (f"{S} Hand", f"lowerarm02.{S}"),
                  f"upperleg01.{S}": (f"{S} Thigh", "root"), f"lowerleg01.{S}": (f"{S} Calf", f"upperleg01.{S}"), f"foot.{S}": (f"{S} Foot", f"lowerleg01.{S}"), f"toe3-1.{S}": (f"{S} Toe0", f"foot.{S}")})
    for i in range(5):
        for j in range(3):
            BONES[f"finger{i + 1}-{j + 1}.{S}"] = (f"{S} Finger{i}{j or ''}", f"finger{i + 1}-{j}.{S}" if j else f"wrist.{S}")
NAMES = list(BONES)
LID = .0032                                                    # how far the upper lids are lower than in the avatars (metres)
SPLIT = {"spine02": (("spine02", "spine01"), "neck01"), "neck01": (("neck01", "neck02", "neck03"), "head"), "lowerarm01.L": (("lowerarm01.L", "lowerarm02.L"), "wrist.L"), "lowerarm01.R": (("lowerarm01.R", "lowerarm02.R"), "wrist.R")}


class Avatar:
    """points, weights, faces and textures of one avatar; X forward, Y left, Z up, metres"""
    cache = {}

    def __new__(cls, name):
        if name not in cls.cache:
            cls.cache[name] = super().__new__(cls)
            cls.cache[name].load(name)
        return cls.cache[name]

    def load(self, name):
        self.own = name
        have = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, name, "Export", name + ".fbx"))
        new = [o for o in bpy.data.objects if o not in have]
        arm = next(o for o in new if o.type == "ARMATURE")
        ob = max((o for o in new if o.type == "MESH"), key=lambda o: len(o.data.vertices))
        me, pre = ob.data, arm.name.split(".")[0]
        turn = Matrix(((0, -1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
        self.V = np.array([tuple(turn @ ob.matrix_world @ v.co) for v in me.vertices])
        J = {b.name[len(pre):].strip(): turn @ arm.matrix_world @ b.head_local for b in arm.data.bones}
        up = {b.name[len(pre):].strip(): b.parent.name[len(pre):].strip() if b.parent else None for b in arm.data.bones}
        back = {r: n for n, (r, _) in BONES.items() if r}
        W = np.zeros((len(me.vertices), len(NAMES)))
        to = {}
        for g in ob.vertex_groups:
            b = g.name[len(pre):].strip()
            while b not in back and b:
                b = up.get(b)
            to[g.index] = NAMES.index(back.get(b, "head"))
        eyes = {g.index for g in ob.vertex_groups if g.name.endswith(("REye", "LEye"))}
        self.eyes = np.zeros(len(me.vertices), bool)
        lids = {g.index: k for g in ob.vertex_groups for k, e in enumerate(("REyeBlinkTop", "LEyeBlinkTop")) if g.name.endswith(e)}
        lid = np.zeros((len(me.vertices), 2))
        for v in me.vertices:
            for g in v.groups:
                W[v.index, to[g.group]] += g.weight
                if g.group in lids:
                    lid[v.index, lids[g.group]] = g.weight
                if g.group in eyes and g.weight > .6:
                    self.eyes[v.index] = True
        W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
        for k, sg in enumerate((-1, 1)):                       # wide open eyes stare: the upper lids come down over the ball
            i, e = lid[:, k] > 0, self.eyes & (self.V[:, 1] * sg > 0)
            if i.any() and e.any():
                c = (self.V[e].min(0) + self.V[e].max(0)) / 2
                a, w = self.V[i] - c, lid[i, k] / lid[:, k].max()
                q = a.copy()
                q[:, 2] -= LID * (.4 if name.startswith(("Military", "Chef")) else 1) * w
                n = np.linalg.norm(a[:, ::2], axis=1) / np.maximum(np.linalg.norm(q[:, ::2], axis=1), 1e-5)
                q[:, ::2] *= np.maximum(n, 1)[:, None]
                self.V[i] = c + q
        self.lid = lid                                         # weights of the upper lids (right, left): the garrison blinks
        self.face = {}                                         # weights of lips, cheeks and brows, for `express`
        for g in ob.vertex_groups:
            b = g.name[len(pre):].strip()
            if any(q in b for q in ("Jaw", "Lip", "Mouth", "Tongue", "Cheek", "Eyebrow", "BlinkBottom")):
                self.face[b] = np.zeros(len(me.vertices))
                for v in me.vertices:
                    for q in v.groups:
                        if q.group == g.index:
                            self.face[b][v.index] = q.weight
        self.jaw = np.array(J["MJaw"]) if "MJaw" in J else None
        self.J = {n: Vector(J[r]) for n, (r, _) in BONES.items() if r}
        self.J["spine05"] = self.J["root"].copy()
        for n, (parts, end) in SPLIT.items():                 # a twist or a bend spread over more joints than the avatar has
            a, b = self.J[n], self.J[end]
            d = np.array(b - a)
            t = np.clip((self.V - np.array(a)) @ d / (d @ d), 0, 1)
            w = W[:, NAMES.index(n)].copy()
            W[:, NAMES.index(n)] = 0
            q = t * (len(parts) - 1)
            for k, p in enumerate(parts):
                self.J[p] = a.lerp(b, k / len(parts))
                W[:, NAMES.index(p)] += w * np.clip(1 - np.abs(q - k), 0, 1)
        self.W = self.soft(W, [list(p.vertices) for p in me.polygons])
        uv = me.uv_layers[0].data
        self.F, self.T = [], np.array([tuple(q.uv) for q in uv])
        self.mats = []
        tx = os.path.join(SRC, name, "Textures")
        for m in me.materials:
            n = m.name.split(".")[0]
            if n.endswith("_A_head"):                          # the first of several heads of the same avatar
                one = n[:-len("_A_head")] + "_head"
                self.mats.append(("head", {k: os.path.join(tx, f"{one}_{f}_a.tga") for k, f in (("diffuse", "color"), ("normalmap", "normal"))}))
                continue
            acu = os.path.join(tx, n + "_color_acu.tga")
            if os.path.exists(acu):                            # the garrison's own cloth instead of a real army's: neither its pattern nor flag, name and rank stay
                nm = os.path.join(tx, n + "_normal.tga")
                self.mats.append((n.split("_", 1)[-1], {"diffuse": uniform(name, n, acu, nm), "normalmap": nm}))
                continue
            q = {k: os.path.join(tx, f"{n}_{f}.tga") for k, f in (("diffuse", "color"), ("normalmap", "normal")) if os.path.exists(os.path.join(tx, f"{n}_{f}.tga"))}
            if not q:                                          # helmets and tools lie in one of the other pictures
                q = {k: next(iter(sorted(glob.glob(os.path.join(tx, f"*{n.split('_')[-1]}*{f}.tga")))), None) for k, f in (("diffuse", "color"), ("normalmap", "normal"))}
                q = {k: v for k, v in q.items() if v}
            self.mats.append((n.split("_", 1)[-1], q))
        for p in me.polygons:
            self.F.append((list(p.vertices), list(p.loop_indices), p.material_index))
        for o in new:
            bpy.data.objects.remove(o, do_unlink=True)


    def bareheaded(self, name):
        """cap, goggles, glasses and hair ribbon are pieces of their own on the head and go; head and eyes stay. The cap is kept in `cap`"""
        if self.__dict__.get("bare"):
            return
        self.bare = True
        i = [m for m, _ in self.mats].index("head")
        at, p = {}, []
        ix = [at.setdefault(tuple(v), len(at)) for v in np.round(self.V, 4)]
        p = list(range(len(at)))

        def root(a):
            while p[a] != a:
                p[a] = p[p[a]]
                a = p[a]
            return a
        for f, _, _ in self.F:
            for a in f[1:]:
                p[root(ix[a])] = root(ix[f[0]])
        n, eye = {}, set()
        for f, _, _ in self.F:
            r = root(ix[f[0]])
            n[r] = n.get(r, 0) + 1
            if self.eyes[f].all():
                eye.add(r)
        off = lambda q: q[2] == i and n[root(ix[q[0][0]])] < 1000 and root(ix[q[0][0]]) not in eye      # noqa: E731
        self.cap = [q for q in self.F if off(q) and n[root(ix[q[0][0]])] == 366]
        k = len(self.F)
        self.F = [q for q in self.F if not off(q)]
        print("STEP bareheaded", name, k - len(self.F), "cap", len(self.cap), flush=True)

    def plain(self, name):
        """without the small loose parts on the body (radio, cable, ribbon of the vest)"""
        if self.__dict__.get("tidy"):
            return
        self.tidy = True
        i = [m for m, _ in self.mats].index("body")
        p = list(range(len(self.V)))

        def root(a):
            while p[a] != a:
                p[a] = p[p[a]]
                a = p[a]
            return a
        for f, _, _ in self.F:
            for a in f[1:]:
                p[root(a)] = root(f[0])
        n = {}
        for f, _, _ in self.F:
            n[root(f[0])] = n.get(root(f[0]), 0) + 1
        k = len(self.F)
        self.F = [q for q in self.F if q[2] != i or n[root(q[0][0])] > 250]
        print("STEP loose parts", name, k - len(self.F), flush=True)

    def express(self, smile=0.0, open_=0.0, brow=0.0):
        """a face that does something; 1 = clearly visible from two metres"""
        w = lambda *n: sum((self.face[k] for k in self.face if any(q in k for q in n)), np.zeros(len(self.V)))      # noqa: E731
        if self.jaw is None:
            return
        low = np.clip(w("Jaw", "BottomLip", "MouthBottom", "Tongue") + .5 * w("MouthCorner"), 0, 1) * math.radians(2.7 * open_)
        d = self.V - self.jaw
        x = d[:, 0] * np.cos(low) + d[:, 2] * np.sin(low)
        z = d[:, 2] * np.cos(low) - d[:, 0] * np.sin(low)
        self.V[:, 0], self.V[:, 2] = self.jaw[0] + x, self.jaw[2] + z
        side = np.sign(self.V[:, 1])
        for k, m in (("MouthCorner", (-.0035, .0050, .0050)), ("Cheek", (.0010, .0010, .0035)), ("BlinkBottom", (0, 0, .0010)), ("UpperLip", (-.0010, 0, .0012))):
            q = w(k) * smile
            self.V += np.stack([q * m[0], q * side * m[1], q * m[2]], 1)
        self.V[:, 2] += brow * (.0025 * w("InnerEyebrow") + .0020 * w("MiddleEyebrow") + .0012 * w("OuterEyebrow"))

    def flat(self, lift):
        """shoes without heels: the back of the foot comes down, the ball stays, the whole body with it"""
        ground = float(self.V[:, 2].min())
        for s, sg in (("L", 1), ("R", -1)):
            a, b = np.array(self.J["foot." + s]), np.array(self.J["toe3-1." + s])
            i = (self.W[:, [k for k, n in enumerate(NAMES) if n.startswith(("foot", "toe", "lowerleg")) and n.endswith("." + s)]].sum(1) > .3) & (self.V[:, 2] < a[2])
            v = self.V[i]
            t = np.clip((b[0] - v[:, 0]) / max(b[0] - a[0], .02), 0, 1)
            t = t * t * (3 - 2 * t)
            t = np.maximum(t, np.clip((v[:, 2] - b[2] - .04) / .04, 0, 1) * (v[:, 0] < a[0] + .04))
            self.V[i, 2] = np.maximum(v[:, 2] - lift * t, ground)
            print("STEP flat", s, round(lift, 3), int(i.sum()), flush=True)
            keep = i if s == "L" else keep | i
        self.V[~keep, 2] -= lift
        for n in self.J:
            if not n.startswith("toe"):
                self.J[n] = self.J[n] - Vector((0, 0, lift))

    def soft(self, W, F):
        """the weights change over a longer way at shoulders, elbows and knees: round joints instead of corners"""
        at, ix = {}, np.zeros(len(self.V), int)
        for i, v in enumerate(np.round(self.V, 5)):            # points on top of each other stay together
            ix[i] = at.setdefault(tuple(v), len(at))
        n = len(at)
        near = np.zeros(len(self.V))
        for b, r in (("upperarm01", .13), ("lowerarm01", .10), ("lowerleg01", .12)):
            for s in "LR":
                near = np.maximum(near, np.clip(2 - 2 * np.linalg.norm(self.V - np.array(self.J[f"{b}.{s}"]), axis=1) / r, 0, 1))
        E = np.array([(ix[a], ix[b]) for f in F for a, b in zip(f, f[1:] + f[:1])])
        w, k = np.zeros((n, W.shape[1])), np.zeros(n)
        w[ix], k[ix] = W, near
        for _ in range(4):
            q, c = np.zeros_like(w), np.zeros(n)
            np.add.at(q, E[:, 0], w[E[:, 1]])
            np.add.at(q, E[:, 1], w[E[:, 0]])
            np.add.at(c, E.ravel(), 1)
            w += (q / np.maximum(c, 1)[:, None] - w) * (.6 * k * (c > 0))[:, None]
        return w[ix]


class Rig(MH.Rig):
    def __init__(self, V, J):
        self.V, self.J, self.names = V, J, NAMES
        self.d = {"bones": {n: {"parent": p} for n, (_, p) in BONES.items()}}
        self.turn, self.mats = {}, {}
        self.move = Vector((0, 0, 0))

    def joint(self, bone, end="head"):
        if end == "head":
            return self.J[bone].copy()
        n = next((c for c, (_, p) in BONES.items() if p == bone), None)
        if n:
            return self.J[n].copy()
        p = BONES[bone][1]                                     # last joint of a finger
        return self.J[bone] + (self.J[bone] - self.J[p]) * .9

    def set(self, bone, r):
        if bone in BONES:
            super().set(bone, r)


def pixels(path):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = "Non-Color"
    q = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(q)
    w, h = im.size
    bpy.data.images.remove(im)
    return q.reshape(h, w, 4)


def save(px, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = bpy.data.images.new("t", px.shape[1], px.shape[0], alpha=True)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(px.astype(np.float32).ravel())
    im.filepath_raw, im.file_format = path, "PNG"
    im.save()
    bpy.data.images.remove(im)
    return path


def raster(tris, size, grow=2):
    """picture of these triangles (texture points 0..1), a little larger"""
    m = np.zeros((size, size), bool)
    for t in tris:
        t = (np.asarray(t) % 1.0 if np.min(t) < 0 or np.max(t) > 1 else np.asarray(t)) * size
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int), size - 1)
        if x1 < x0 or y1 < y0:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        s = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            s.append((t[b, 0] - t[a, 0]) * (Y - t[a, 1]) - (t[b, 1] - t[a, 1]) * (X - t[a, 0]))
        s = np.array(s)
        m[y0:y1 + 1, x0:x1 + 1] |= np.all(s >= -.5, 0) | np.all(s <= .5, 0)
    for _ in range(grow):
        q = m.copy()
        q[1:] |= m[:-1]; q[:-1] |= m[1:]; q[:, 1:] |= m[:, :-1]; q[:, :-1] |= m[:, 1:]      # noqa: E702
        m = q
    return m


def lin(c):
    c = np.asarray(c, float)
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(np.asarray(c, float), 0, None)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def blur(a, r):
    """mean over a square of 2 r + 1 pixels"""
    for ax in (0, 1):
        q = np.cumsum(np.concatenate([np.take(a, range(-r - 1, 0), ax), a, np.take(a, range(r), ax)], ax, dtype=np.float32), ax, dtype=np.float64)
        n = a.shape[ax]
        a = ((np.take(q, range(2 * r + 1, n + 2 * r + 1), ax) - np.take(q, range(0, n), ax)) / (2 * r + 1)).astype(np.float32)
    return a


def uniform(avatar, name, col, nrm):
    """grey cloth without the printed pattern: folds and pockets from the normal map, seams and the wide shade from the photo; skin and boots stay"""
    out = os.path.join(WORK, avatar, name + "_plain.png")
    if os.path.exists(out) and os.path.getmtime(out) > os.path.getmtime(os.path.abspath(__file__)):
        return out
    px, nm = pixels(col), pixels(nrm)[..., :2] * 2 - 1
    y = px[..., :3] @ np.array([.3, .6, .1], np.float32)
    on = y > .012
    m = (on & (px[..., 0] < 1.18 * px[..., 2] + .02)).astype(np.float32)
    m = np.clip((blur(blur(m, 14), 14) - .45) / .15, 0, 1)     # name, rank and flag lie in the middle of cloth
    tape = np.zeros_like(m)                                    # flag, unit, name and rank: blank cloth (parts of a thousand of the picture, from the top left)
    if "body" in name:
        n = m.shape[0]
        for x0, y0, x1, y1 in ((128, 500, 222, 622), (788, 500, 876, 642), (392, 536, 464, 574), (482, 580, 524, 624), (532, 536, 614, 574)):
            tape[n - y1 * n // 1000:n - y0 * n // 1000, x0 * n // 1000:x1 * n // 1000] = 1
    m = np.maximum(m, tape)
    f = m * on
    low = blur(blur(y * f, 26), 26) / np.maximum(blur(blur(f, 26), 26), .02)
    hi = (y - low) * f
    cav = 0
    for r, a in ((1, 1.0), (4, .9), (12, .45)):
        for ax, k in ((1, 0), (0, 1)):
            q = blur(nm[..., k], r)
            d = np.roll(q, -r, ax) - np.roll(q, r, ax)
            sg = np.sign((d * hi)[m > .9].mean())              # which way up the map is: folds are dark in the photo
            cav = cav + sg * a * d
    t = (low / np.median(low[m > .9])) ** .55 * np.clip(1 + .55 * cav, .45, 1.3) * np.maximum(np.clip(y / np.maximum(.38 * low, .01), .35, 1) ** .8, tape)
    g = np.clip(.45 * t, .03, .95)[..., None]
    if "body" in name:                                         # the shirt below the open collar gets a tint by which `paint` knows it
        n = m.shape[0]
        q = np.zeros_like(m)
        a, b, c, d = n - 522 * n // 1000, n - 444 * n // 1000, 452 * n // 1000, 548 * n // 1000
        q[a:b, c:d] = ((px[..., 0] > 1.18 * px[..., 2]) & (y < .30) & on)[a:b, c:d]
        q = np.clip((blur(blur(q, 6), 6) - .4) / .2, 0, 1)[..., None]
        g = g * (1 - q) + q * np.array((.40, .56, .40))
    px[..., :3] = px[..., :3] * (1 - m[..., None]) + g * m[..., None]
    print("STEP uniform", name, round(float(m.mean()), 2), flush=True)
    return save(px, out)


def strands(px, head, skin):
    """hair as strands with light on them instead of a dark cap, and a hairline that frays"""
    n = px.shape[0]
    y = px[..., :3] @ np.array([.3, .6, .1], np.float32)
    red = px[..., 0] / np.maximum(px[..., 2], .02)
    black = px[..., :3].sum(-1) < .02
    hair = np.clip((.55 * float(skin @ np.array([.3, .6, .1])) + .06 - y) / .06, 0, 1) * np.clip((2.6 - red) / .5, 0, 1) * ~black
    dense = blur(hair, n // 34)
    top = np.clip((dense - .45) / .2, 0, 1) if head else np.ones_like(y)
    w = np.maximum(hair * top, np.clip((dense - .62) / .13, 0, 1) * ~black if head else 0)      # scalp that shines through in the middle of the hair is hair as well
    mean = np.maximum(blur(y * hair, n // 70) / np.maximum(blur(hair, n // 70), .05), .02)
    r = np.clip(y / mean, .3, 1.8)
    lit = np.clip(mean, .055, .10) * (.72 * r ** 1.9 + .30)
    g = np.random.default_rng(3).random(px.shape[:2]).astype(np.float32)
    k = max(n // 256, 2)
    fine = sum(np.roll(g, i, 0) for i in range(-k, k + 1)) / (2 * k + 1)              # short strokes along the picture's upright
    fine = np.clip((fine - .5) * 5 * (k / 4) ** .5 + .5, 0, 1)
    lit = np.minimum(lit, .29 * float(skin @ np.array([.3, .6, .1]))) * (.80 + .40 * fine)      # always clearly darker than the skin
    c = .45 * px[..., :3] * (lit / np.maximum(y, .015))[..., None] + .55 * lit[..., None] * np.array([1.12, .97, .86], np.float32)
    px[..., :3] = np.clip(px[..., :3] * (1 - w[..., None]) + c * w[..., None], 0, 1)
    if head:                                                   # single hairs reach out over the skin, skin shows between them further in
        e = blur(w, n // 150)
        edge = np.clip(1 - np.abs(e - .36) / .30, 0, 1) * ~black
        q = np.clip((fine - .62) / .15, 0, 1) * edge * (1 - w) * .75
        px[..., :3] = px[..., :3] * (1 - q[..., None]) + (skin * .22) * q[..., None]
    elif px.shape[2] > 3:
        a = px[..., 3]
        e = blur((a > .5).astype(np.float32), n // 200)
        px[..., 3] = np.where((e < .80) & (e > .02), a * np.clip((fine - .22 - .45 * (1 - e)) / .12, 0, 1), a)
    return w * ~black


def curls(px, w, k, cover):
    """picture of one layer of loose hair over the scalp: tufts with gaps, fewer towards the hairline"""
    n = px.shape[0]
    g = np.random.default_rng(11 + k)
    a = sum(f * np.asarray(big(g.random((n // s, n // s)).astype(np.float32), n), np.float32) for s, f in ((8, .5), (4, .5)))
    a = blur(a, 2)
    a = (a - a.mean()) / a.std()
    e = np.clip((blur(w, n // 130) - .25) / .6, 0, 1)
    out = np.ones((n, n, 4), np.float32)
    out[..., :3] = np.clip(px[..., :3] * (1.05 + .22 * k), 0, 1)
    out[..., 3] = np.clip((a - np.interp(cover * e, [0, .16, .5, .84, 1], [3, 1, 0, -1, -2.5])) * 2 + .5, 0, 1) * (e > .04)
    return out


def big(m, size):
    return np.repeat(np.repeat(m, size // m.shape[0], 0), size // m.shape[1], 1)


LIMBS = {"hand": ("wrist", "finger"), "forearm": ("lowerarm",), "arm": ("upperarm",), "neck": ("neck", "head"), "chest": ("spine", "clavicle"), "leg": ("lowerleg",), "knee": ("upperleg",), "foot": ("foot", "toe")}


class Person:
    """the same interface as build_people.Person"""

    def __init__(self, name, spec, preview=False):
        import build_people as BP
        self.name, self.spec = name, spec
        part = list(spec.get("part") or {"": None})[0]
        A = Avatar(spec["body"])
        H = Avatar(spec.get("head") or spec["body"])
        k = spec.get("size", 1.0)
        if spec.get("flat"):
            A.flat(spec["flat"])
        if spec.get("plain"):
            A.plain(name)
        if "hammer" in spec.get("without", ()):                 # hangs from the tool belt down to the thigh and looks like a sheath
            i = [m for m, _ in A.mats].index("tools")
            side = [q for q in A.F if q[2] == i and A.V[q[0]][:, 1].max() < -.199]
            low, n = {v for q in side if A.V[q[0]][:, 2].min() < .84 for v in q[0]}, 0
            while n != len(low):                                # everything that hangs together with it
                n = len(low)
                low |= {v for q in side if low & set(q[0]) for v in q[0]}
            before = len(A.F)
            A.F = [q for q in A.F if not (q[2] == i and low & set(q[0]))]
            print("STEP hammer", name, before - len(A.F), flush=True)
        for av in (A, H):
            if getattr(av, "own", "").startswith("Military"):
                av.bareheaded(name)
        if spec.get("face"):
            H.express(*spec["face"])
        off = np.array(A.J["neck01"] - H.J["neck01"])
        # ---- body and head: points, weights, faces per material
        sets = []                                              # (avatar, kind, faces, texture)
        top = ("head", "opacity", "helmet")
        for av, of_head in ((A, False), (H, True)):            # one avatar can be both: every material only once
            for i, (m, tex) in enumerate(av.mats):
                if av.own.startswith("Military") and m not in ("body", "head"):      # no helmet, no equipment, no weapon of a real army
                    continue
                if (m in top) != of_head or m in spec.get("without", ()):
                    continue
                F = [(f, t) for f, t, j in av.F if j == i]
                if m == "opacity" and spec.get("cut"):         # hair under a hat
                    F = [q for q in F if not spec["cut"](av.V[q[0]].mean(0) - np.array(av.J["head"]))]
                if spec.get("keep"):                          # what another mesh shows (the driver's arms)
                    F = [q for q in F if spec["keep"](av, av.V[q[0]].mean(0), m)]
                if F:
                    sets.append((av, m, F, tex))
        if A is not H and "opacity" in [m for m, _ in A.mats] and spec.get("body_opacity"):
            i = [m for m, _ in A.mats].index("opacity")
            F = [(f, t) for f, t, j in A.F if j == i and A.V[f].mean(0)[2] < A.J["neck01"].z]
            if F:
                sets.append((A, "opacity", F, A.mats[i][1]))
        X = {id(A): A.V * k, id(H): (H.V + off) * k if H is not A else A.V * k}
        J = {n: v * k for n, v in A.J.items()}
        self.V = np.concatenate([X[id(A)][sorted({i for av, m, F, _ in sets if av is A for f, _ in F for i in f})], X[id(H)][sorted({i for av, m, F, _ in sets if av is H for f, _ in F for i in f})]])
        self.rig = Rig(self.V, J)
        self.pose = spec["Pose"](self.rig)
        spec["pose"](self.pose)
        self.M = self.rig.matrices()
        self.obs, self.bind = [], {}
        cols = spec.get("cols") or ((.5,) * 3,) * 2
        self.cols = [list(c) for c in cols]
        ref = self.face_colour(H)
        tone = spec.get("tone")
        for av, m, F, tex in sets:
            R, W = X[id(av)], av.W
            T = av.T
            lead = W.argmax(1)
            bone = [NAMES[np.bincount(lead[f]).argmax()] for f, _ in F]
            tex = dict(tex)
            px = pixels(tex["diffuse"])
            size = px.shape[0]
            own = self.face_colour(av)
            at = lambda t: px[np.clip((T[t].mean(0)[1] % 1 * size).astype(int), 0, size - 1), np.clip((T[t].mean(0)[0] % 1 * size).astype(int), 0, size - 1), :3]      # noqa: E731,B023
            region = [0] * len(F)
            if m == "body" and not (A is H and "chest" in spec.get("bare", ())):      # arms and hands are often lighter in the picture than the face
                c = np.array([at(t) for (f, t), b in zip(F, bone) if b.startswith(("wrist", "lowerarm") if "forearm" in spec.get("bare", ()) else ("wrist",))])
                c = c[self.like(c, own) > .5] if len(c) else c
                if len(c) > 30:
                    own = np.median(c, 0).astype(float)
                    print("STEP arms", name, np.round(own * 255), flush=True)
            if m == "body" and A is H and "chest" in spec.get("bare", ()):      # body and head meet on naked skin: same colour at the seam
                own = own * self.seam(av)
            if m in ("body", "head"):
                bare = spec.get("bare", ("hand", "neck")) if m == "body" else ("neck", "chest")
                ok = tuple(q for b in bare for q in LIMBS[b])
                for i, ((f, t), b) in enumerate(zip(F, bone)):
                    c = np.array([at(t)] + [px[int(np.clip(y % 1 * size, 0, size - 1)), int(np.clip(x % 1 * size, 0, size - 1)), :3] for x, y in (T[t] * .7 + T[t].mean(0) * .3)])
                    if m == "body" and av.own.startswith("Military") and (c[:, 0] < 1.2 * c[:, 2]).mean() > .4:      # the cloth is grey there, and grey looks like dark skin
                        continue
                    if b.startswith(ok) and not av.eyes[f].all() and self.like(c, own).mean() > .5:
                        region[i] = 3
                clean = set()
                if m == "body":                                # the edge turned in at the end of a sleeve would come through the arm in dark teeth
                    q = []
                    for i, ((f, t), b) in enumerate(zip(F, bone)):
                        if region[i] != 3 and not spec.get("whole") and b.startswith("upperarm"):
                            a, e = np.array(J["upperarm01." + b[-1]]), np.array(J["lowerarm01." + b[-1]])
                            c, d = R[f].mean(0), (e - a) / np.linalg.norm(e - a)
                            out = c - a - d * ((c - a) @ d)
                            nn = np.cross(R[f][1] - R[f][0], R[f][2] - R[f][0])
                            if (c - a) @ d > .05 and nn @ out < -.25 * np.linalg.norm(nn) * np.linalg.norm(out):
                                continue
                        q.append(i)
                    print("STEP sleeves", name, len(F) - len(q), flush=True)
                    F, bone, region = [F[i] for i in q], [bone[i] for i in q], [region[i] for i in q]
                    sure = list(region)
                    clean |= self.hems(F, T, bone, region, at, own) if not spec.get("whole") and spec.get("hems", True) else set()
                    limb = self.limbs(F, T, bone, region)      # face numbers are final from here on, except for `armless`
                    if av.own.startswith("Military"):          # hands and sleeves touch in their picture: the colour alone decides
                        region[:], clean = sure, set()
                        limb = [3 if r == 3 else 1 for r in region]
                    tint = lambda c: c / max(c.sum(), 1e-3)      # noqa: E731
                    clean = {i for i in clean if region[i] == 3}
                    clean |= {i for i, (r, b) in enumerate(zip(region, bone)) if r == 3 and not av.own.startswith("Military") and b.startswith("upperarm") and not spec.get("whole") and np.linalg.norm(tint(at(F[i][1])) - tint(own)) < .10}      # the shadow of the hem in the photo ends in teeth on the arm
                if m == "body" and spec.get("clean"):          # a tattoo does not follow the new colour of the skin
                    for i, ((f, t), b) in enumerate(zip(F, bone)):
                        if b.startswith(spec["clean"]) and abs(R[f].mean(0)[1]) > abs(J["upperarm01.L"].y) + .015:
                            region[i] = 3
                            clean.add(i)
                hem = clean if not spec.get("clean") else set()
                if m == "body" and spec.get("armless"):        # the arms are other meshes
                    q = [i for i, (r, b) in enumerate(zip(region, bone)) if r != 3 or not b.startswith(("upperarm", "lowerarm", "wrist", "finger"))]
                    new = {i: k for k, i in enumerate(q)}
                    clean = {new[i] for i in clean if i in new}
                    F, bone, region, limb = [F[i] for i in q], [bone[i] for i in q], [region[i] for i in q], [limb[i] for i in q]
                if m == "body":
                    self.garments(F, T, bone, region, spec, at, [R[f][:, 2].min() - J['upperleg01.L'].z for f, _ in F])
            if m in ("body", "head"):
                S = [T[t][[0, j, j + 1]] for (f, t), r in zip(F, region) if r == 3 for j in range(1, len(t) - 1)]
                w = self.like(px[..., :3], own)
                if m == "body" and av.own.startswith("Military"):
                    w = w * (px[..., 0] > 1.15 * px[..., 2])
                if m == "body":                                # in a piece that is only skin also the redder knees and elbows, not watches and straps
                    q = [T[t][[0, j, j + 1]] for i, (f, t) in enumerate(F) if limb[i] == 3 and region[i] == 3 for j in range(1, len(t) - 1)]
                    s = px[..., :3].sum(-1)
                    d = np.linalg.norm(px[..., :3] / np.maximum(s, 1e-3)[..., None] - own / own.sum(), axis=-1)
                    w = np.maximum(w, big(raster(q, 512, 1), size) * np.clip((.22 - d) / .06, 0, 1) * np.clip((s / own.sum() - .3) / .2, 0, 1) * (px[..., 0] > px[..., 2] * 1.25))
                w = w * big(raster(S, 512, 10), size)              # wide, else a light rim stays along the edges of arms and legs
                if m == "body":                                # a trouser leg beside a knee in the picture stays cloth
                    w = w * ~big(raster([T[t][[0, j, j + 1]] for i, (f, t) in enumerate(F) if limb[i] == 1 for j in range(1, len(t) - 1)], 512, 1) & ~raster(S, 512, 0), size)
                if clean:
                    c = big(raster([T[t][[0, j, j + 1]] for i in clean for t in (F[i][1],) for j in range(1, len(t) - 1)], 512, 1), size)
                    bad = c & ((px[..., :3].sum(-1) / own.sum() < .78) if hem else (np.abs(px[..., :3].sum(-1) / own.sum() - .95) > .10))
                    for _ in range(5):
                        q = bad.copy()
                        q[1:] |= bad[:-1]; q[:-1] |= bad[1:]; q[:, 1:] |= bad[:, :-1]; q[:, :-1] |= bad[:, 1:]      # noqa: E702
                        bad = q & c
                    px[bad, :3] = np.median(px[c & ~bad][:, :3], 0) if (c & ~bad).any() else own
                    w = np.where(c, 1.0, w)
                if m == "head" and tone is not None:           # under the chin the photo is redder than skin elsewhere
                    q = [i for i, (f, t) in enumerate(F) if av.V[f].mean(0)[2] < av.J["head"].z + .035 and not av.eyes[f].any()]
                    c = big(raster([T[t][[0, j, j + 1]] for i in q for t in (F[i][1],) for j in range(1, len(t) - 1)], 512, 1), size)
                    r = px[..., 0] / np.maximum(px[..., 2], .02)
                    w = np.maximum(w, c * np.clip((px[..., 0] - .42) / .12, 0, 1) * np.clip((r - 1.15) / .15, 0, 1) * np.clip((3.2 - r) / .5, 0, 1))
                for _ in range(2):                             # soft hairline, no edge between old and new skin
                    w = (w + np.roll(w, 1, 0) + np.roll(w, -1, 0) + np.roll(w, 1, 1) + np.roll(w, -1, 1)) / 5
                if m == "body" or tone is not None:
                    goal = np.array(ref if tone is None else tone) * (np.array(spec.get("arms", (1, 1, 1))) if m == "body" else 1)
                    x = px[..., :3] / own
                    if m == "body":                            # red knees and orange forearms of the photo: light and shade stay, the hue is the same everywhere
                        y = x @ np.array([.3, .6, .1])
                        x = y[..., None] + (x - y[..., None]) * .3
                    x = x * goal
                    if m == "body" and A is H and "chest" in spec.get("bare", ()):      # shadows of the photo end at the seam to the neck: flatter
                        x = goal * np.clip(px[..., :3] / own, .02, 2) ** .3
                    lift = (px[..., :3].max(-1, keepdims=True) - own.max()) * .10       # highlights stay a little lighter on dark skin
                    px[..., :3] = px[..., :3] * (1 - w[..., None]) + np.clip(x + lift, 0, 1) * w[..., None]
                for r in (1, 2):                               # clothes: grey, mean 0.5, the colour comes from the instance
                    S = [T[t][[0, j, j + 1]] for (f, t), q in zip(F, region) if q == r for j in range(1, len(t) - 1)]
                    if not S:
                        continue
                    mk = big(raster(S, 512, 1), size) & (w < .5)
                    c = lin(px[mk][:, :3])
                    mean = c.mean(0)
                    if not spec.get("cols"):
                        self.cols[r - 1] = [float(v) for v in mean]
                    y = c / mean * .5 if spec.get("keep_hue") else (c @ np.array([.3, .6, .1]) / (mean @ np.array([.3, .6, .1])) * .5)[:, None].repeat(3, 1)
                    px[mk, :3] = srgb(np.clip(y, 0, 1))
            if m == "head" and tone is not None:               # brown eyes
                S = [T[t][[0, j, j + 1]] for f, t in F if av.eyes[f].all() for j in range(1, len(t) - 1)]
                y = px[..., :3] @ np.array([.3, .6, .1])
                c = px[..., :3]
                w = big(raster(S, 512, 1), size) * np.clip((.64 - y) / .12, 0, 1)
                px[..., :3] = c * (1 - w[..., None]) + (y * .95)[..., None] * np.array([1.05, .68, .42]) * w[..., None]
            if m == "body" and spec.get("work"):
                self.worn(px, F, T, bone, R, J)
            if m == "body" and spec.get("no_red"):             # a red label at the pocket looks like a wrong pixel from a distance
                b = (px[..., 0] > .35) & (px[..., 0] > 2.2 * px[..., 1]) & (px[..., 0] > 1.7 * px[..., 2])
                print("STEP red", name, int(b.sum()), flush=True)
                b = np.any([np.roll(np.roll(b, i, 0), j, 1) for i in range(-3, 4) for j in range(-3, 4)], 0)
                px[b, :3] = np.array(spec["no_red"])
            if m == "head":                                    # the white of the eyes lies in the shade of the lids
                S = [T[t][[0, j, j + 1]] for f, t in F if av.eyes[f].all() for j in range(1, len(t) - 1)]
                w = big(raster(S, 512, 1), size)[..., None]
                px[..., :3] *= 1 - w + w * np.array([.90, .87, .84])
            if m == "opacity" and spec.get("hair"):
                px[..., :3] = np.clip(px[..., :3] * np.array(spec["hair"]), 0, 1)
            if m == "head" and H.own.startswith(("Military", "Chef")):      # their hair is good as it is: cropped, with a soft hairline; the lilac on the cook's lids is not
                hair = np.zeros(px.shape[:2], np.float32)
                q = px[..., 2] - .93 * px[..., 1]
                w = np.clip(q / .03, 0, 1) * (px[..., 0] > px[..., 1] * 1.04)
                px[..., 2] -= w * np.maximum(q, 0)
            elif m in ("head", "opacity"):
                hair = strands(px, m == "head", np.array(tone if tone is not None else ref))
            if m == "body" and spec.get("shoes"):              # dusty instead of new
                S = [T[t][[0, j, j + 1]] for (f, t), b, r in zip(F, bone, region) if r != 3 and b.startswith(("foot", "toe")) for j in range(1, len(t) - 1)]
                k = big(raster(S, 512, 1), size)[..., None]
                px[..., :3] *= 1 - k + k * np.array(spec["shoes"])
            tex["diffuse"] = save(px, os.path.join(WORK, f"{name}_{m}{'' if av is H else 'B'}.png"))
            if m == "head" and H is not A:                     # the neck goes on under the collar
                from mathutils.bvhtree import BVHTree
                i = [n for n, _ in A.mats].index("body")
                cloth = BVHTree.FromPolygons([Vector(v) for v in X[id(A)]], [f for f, _, j in A.F if j == i])
                F, T, R, W, region = self.skirt(F, T, R, W, region, cloth, [(np.array(f), X[id(A)][f], A.W) for f, _, j in A.F if j == i])
            P = self.rig.skin(R, W, self.M)
            if m == "body" and spec.get("vest"):
                P = self.loose(P, F, [bool(c[1] > .42 and c[0] > .42 and c[2] < .62 * c[1]) and b.startswith(("spine", "clavicle", "root", "neck")) for c, b in ((at(t), b) for (f, t), b in zip(F, bone))], spec["vest"])
            cut = m == "opacity"
            ob = BP.mesh_object(f"{name}_{m}{'' if av is H else 'B'}", P, T, F, BP.material(f"rb_{name}_{m}{av is H}", tex, cut, .6 if cut or m in ("head", "body") else .85, preview), region=region, cols=self.cols)
            ob["part"] = part
            ob["head"] = m in ("head", "opacity", "helmet")
            if m == "head" and spec.get("curl"):               # loose hair in two layers over the painted one: no hard edge at the forehead, no smooth outline
                n = hair.shape[0]
                q = [i for i, (f, t) in enumerate(F) if max(hair[int(np.clip(y % 1 * n, 0, n - 1)), int(np.clip(x % 1 * n, 0, n - 1))] for x, y in [*T[t], T[t].mean(0)]) > .3 and R[f].mean(0)[2] > J["head"].z + .045 and not av.eyes[f].any()]
                N = np.zeros_like(P)
                for f, _ in F:
                    N[f] += np.cross(P[f[1]] - P[f[0]], P[f[2]] - P[f[0]])
                N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
                for k, cover in enumerate((.72, .45)):
                    t2 = {"diffuse": save(curls(px, hair, k, cover), os.path.join(WORK, f"{name}_curl{k}.png"))}
                    o2 = BP.mesh_object(f"{name}_brow_curl{k}", P + N * spec["curl"] * (k + 1), T, [F[i] for i in q], BP.material(f"rb_{name}_curl{k}", t2, True, .95, preview))
                    o2["part"], o2["head"] = part, True
                    self.obs.append((o2, "hair", None))
                    rest = sorted({i for j in q for i in F[j][0]})
                    a = o2.data.attributes.new("rest", "FLOAT_VECTOR", "POINT")
                    a.data.foreach_set("vector", np.asarray(R, np.float32)[rest].ravel())
                    self.bind[o2.name] = R[rest], W[rest]
            kind = "hair" if cut else "scan"
            e = [max(f) < len(av.eyes) and bool(av.eyes[list(f)].all()) for f, _ in F]      # the neck below the collar has points of its own
            a = ob.data.attributes.new("eye", "BOOLEAN", "FACE")
            a.data.foreach_set("value", e)
            self.obs.append((ob, kind, None))
            used = sorted({i for f, _ in F for i in f})
            a = ob.data.attributes.new("rest", "FLOAT_VECTOR", "POINT")
            if len(ob.data.vertices) == len(used):
                a.data.foreach_set("vector", np.asarray(R, np.float32)[used].ravel())
            else:
                assert len(ob.data.vertices) == len(R), (name, m, len(ob.data.vertices), len(used), len(R))
                a.data.foreach_set("vector", np.asarray(R, np.float32).ravel())
            self.bind[ob.name] = R[used], W[used]
            if m == "body":
                self.round(ob)
        lo = 0 if spec.get("free") else min(min(v.co.z for v in o.data.vertices) for o, _, _ in self.obs)
        for o, _, _ in self.obs:
            o.data.transform(Matrix.Translation((0, 0, -lo)))
        self.rig.move.z -= lo
        self.rig.mats = {}
        self.M = self.rig.matrices()
        spec["cols"] = self.cols
        if spec.get("props"):
            for i, (V, T, F, tx, opt) in enumerate(spec["props"](self)):
                t = {"diffuse": os.path.join(BP.TEX, tx + "_d.png")}
                if os.path.exists(os.path.join(BP.TEX, tx + "_n.png")):
                    t["normalmap"] = os.path.join(BP.TEX, tx + "_n.png")
                c = opt.get("paint")
                ob = BP.mesh_object(f"{name}_prop{i}", V, T, F, BP.material(f"prop_{tx}_{opt.get('rough', .8)}", t, False, opt.get("rough", .8), preview), tuple(2 * v for v in c) if c else (1, 1, 1), cols=self.cols)
                ob["part"] = part
                self.obs.append((ob, "prop", opt.get("tris", 900)))

    def limbs(self, F, T, bone, region):
        """a sleeve, a trouser leg or an arm is one piece of the texture: all of it cloth or all of it skin. Per face: 3 skin piece, 1 cloth piece, 0 undecided"""
        import build_people as BP
        tp = {}
        isl = BP.islands([[tp.setdefault((round(float(T[j][0]), 4), round(float(T[j][1]), 4)), len(tp)) for j in t] for _, t in F], len(tp))
        got, res, n = {}, [0] * len(F), 0
        for i, k in enumerate(isl):
            got.setdefault(k, []).append(i)
        for q in got.values():
            if np.mean([bone[i].startswith(("upperarm", "lowerarm", "wrist", "finger", "upperleg", "lowerleg")) for i in q]) < .7:
                continue
            bare = np.mean([region[i] == 3 for i in q])
            if .35 < bare < .65:
                print("STEP undecided", self.name, len(q), round(float(bare), 2), flush=True)
                continue
            for i in q:
                res[i] = 3 if bare > .5 else 1
                n += (region[i] == 3) != (bare > .5)
                region[i] = 3 if bare > .5 else 0 if region[i] == 3 else region[i]
        print("STEP limbs", self.name, n, flush=True)
        return res

    def hems(self, F, T, bone, region, at, own):
        """skin in the shade of a sleeve or a strap is no cloth: faces next to skin with the hue of skin, however dark, and the rest of a texture island that is an arm"""
        import build_people as BP
        s = lambda c: c / np.maximum(c.sum(-1, keepdims=True), 1e-3)      # noqa: E731
        off = lambda c: np.linalg.norm(s(np.asarray(c, float)) - s(own), axis=-1)      # noqa: E731
        new = set()
        cloth = [at(t) for (f, t), b, r in zip(F, bone, region) if r != 3 and b.startswith("spine")]
        if cloth and off(np.median(cloth, 0)) > .10:
            for _ in range(2):
                near = {i for (f, _), r in zip(F, region) if r == 3 for i in f}
                for i, ((f, t), b) in enumerate(zip(F, bone)):
                    if region[i] != 3 and b.startswith(("spine", "clavicle", "upperarm", "neck")) and near & set(f):
                        c = at(t)
                        if off(c) < .10 and c.sum() > .06 * own.sum():
                            region[i] = 3
                            new.add(i)
        tp = {}
        isl = BP.islands([[tp.setdefault((round(float(T[j][0]), 4), round(float(T[j][1]), 4)), len(tp)) for j in t] for _, t in F], len(tp))
        got = {}
        for i, (k, b, r) in enumerate(zip(isl, bone, region)):
            if b.startswith(("upperarm", "lowerarm", "wrist", "finger")):
                got.setdefault(k, []).append((i, r))
        for q in got.values():
            if len(q) > 40 and np.mean([r == 3 for _, r in q]) > .7:
                for i, r in q:
                    if r != 3 and bone[i].startswith("upperarm"):
                        region[i] = 3
                        new.add(i)
        print("STEP hems", self.name, len(new), flush=True)
        return new

    @staticmethod
    def worn(px, F, T, bone, R, J):
        """work clothes: faded and stained instead of new, leather gloves and boots"""
        n = px.shape[0]
        g = np.random.default_rng(5)

        def noise(k):
            q = g.random((k, k))
            x = np.arange(n) / n * k
            i = x.astype(int)
            f = x - i
            f = f * f * (3 - 2 * f)
            j = (i + 1) % k
            a = q[i][:, i] * (1 - f) + q[i][:, j] * f
            b = q[j][:, i] * (1 - f) + q[j][:, j] * f
            return a * (1 - f[:, None]) + b * f[:, None]
        c = px[..., :3].copy()
        y = c @ np.array([.3, .6, .1])
        blue = np.clip((c[..., 2] - c[..., 0] * 1.35 - .04) / .06, 0, 1)
        yel = np.clip((c[..., 1] - c[..., 2] * 1.45) / .10, 0, 1) * np.clip((c[..., 0] - .35) / .1, 0, 1)
        big_, mid, fine = noise(9) * .6 + noise(23) * .4, noise(40) * .6 + noise(90) * .4, noise(300)
        # where clothes get dirty: knees, hems, cuffs, pockets, seat
        z0, knee, hip = min(R[f][:, 2].min() for f, _ in F), J["lowerleg01.L"].z, J["upperleg01.L"].z
        bump = lambda v, m, s: float(np.exp(-((v - m) / s) ** 2))      # noqa: E731
        spot = np.zeros((512, 512))
        for (f, t), b in zip(F, bone):
            p = R[f].mean(0)
            nx = np.cross(R[f][1] - R[f][0], R[f][2] - R[f][0])
            front = nx[0] / max(np.linalg.norm(nx), 1e-9)
            v = .10
            if b.startswith(("upperleg", "lowerleg", "root", "foot")):
                v = max(v, bump(p[2], knee, .075) * np.clip(front + .3, 0, 1), bump(p[2], z0 + .06, .10), .8 * bump(p[2], hip - .08, .08) * (abs(p[1]) > .07), .5 * bump(p[2], hip, .10) * (front < -.3))
            elif b.startswith("lowerarm"):
                v = max(v, .8 * bump(np.linalg.norm(p - np.array(J["wrist." + b[-1]])), .03, .08))
            elif b.startswith(("spine", "clavicle")):
                v = max(v, .5 * bump(p[2], hip + .12, .10) * np.clip(front + .2, 0, 1))
            for j in range(1, len(t) - 1):
                q = T[t][[0, j, j + 1]] % 1 * 512
                x0, y0 = np.maximum(q.min(0).astype(int), 0)
                x1, y1 = np.minimum(q.max(0).astype(int) + 1, 512)
                spot[y0:y1, x0:x1] = np.maximum(spot[y0:y1, x0:x1], v)
        for _ in range(14):
            spot = (spot + np.roll(spot, 1, 0) + np.roll(spot, -1, 0) + np.roll(spot, 1, 1) + np.roll(spot, -1, 1)) / 5
        spot = big(spot, n)
        dirt = np.clip((mid * .4 + noise(150) * .35 + fine * .25 - .62 + .30 * spot) / .22, 0, 1) * spot * .75
        oil = np.clip((noise(70) * .4 + noise(170) * .35 + fine * .25 - .72 + .12 * spot) / .08, 0, 1) * np.clip(spot * 2, 0, 1) * .6
        tris = lambda q: [T[t][[0, j, j + 1]] for (f, t), b in zip(F, bone) if b.startswith(q) for j in range(1, len(t) - 1)]      # noqa: E731
        hand, foot = big(raster(tris(("wrist", "finger")), 512, 1), n), big(raster(tris(("foot", "toe")), 512, 1), n)
        for w, new, old in ((blue, (.15, .20, .27), (.31, .36, .41)), (yel, (.66, .62, .16), (.70, .67, .33))):
            m = w > .6
            if not m.any():
                continue
            r = np.clip(y / np.median(y[m]), .2, 2.2) ** (1.10 if w is blue else 1.10)
            fade = np.clip(.34 + (big_ - .5) * .12 + (r - 1) * .45, 0, 1)[..., None]
            q = (np.array(new) * (1 - fade) + np.array(old) * fade) * r[..., None] * (.93 + .14 * fine[..., None])
            c = c * (1 - w[..., None]) + q * w[..., None]
        cuff = big(raster(tris(("lowerarm",)), 512, 1), n) & (yel > .3)
        hand, foot = hand | cuff, foot & (blue < .25)
        leather = np.clip(y / max(float(np.median(y[hand])) if hand.any() else .5, .05), .3, 1.6)
        c = np.where((hand & (np.maximum(blue, yel) > .2))[..., None], leather[..., None] * np.array([.30, .21, .14]) * (.85 + .3 * mid[..., None]), c)
        c = np.where(foot[..., None], np.clip(y / max(float(np.median(y[foot])) if foot.any() else .5, .05), .3, 1.6)[..., None] * np.array([.17, .12, .085]) * (.8 + .4 * mid[..., None]), c)
        cloth = np.maximum(blue, yel) * ~hand + 0.0
        grey = (np.abs(c - y[..., None]).max(-1) < .06) & (y > .45)                # the reflecting strips get dull
        cloth = np.maximum(cloth, grey * .7)[..., None]
        c = c * (1 - dirt[..., None] * cloth * np.array([.24, .28, .34]))
        c = c * (1 - oil[..., None] * cloth * np.array([.22, .23, .24]))
        px[..., :3] = np.clip(c, 0, 1)

    @staticmethod
    def loose(P, F, on, by):
        """these faces stand off the body"""
        N, cnt = np.zeros_like(P), np.zeros(len(P))
        other = np.zeros(len(P), bool)
        for (f, _), o in zip(F, on):
            if o:
                q = P[f]
                N[f] += np.cross(q[1] - q[0], q[2] - q[0])
            else:
                other[f] = True
        L = np.linalg.norm(N, axis=1)
        i = L > 1e-9
        low = np.zeros(len(P))
        z = P[i][:, 2]
        low[i] = 1 + .8 * np.clip((np.percentile(z, 60) - z) / max(np.ptp(z), .1) * 2, 0, 1)          # wider at the hem
        P = P.copy()
        P[i] += N[i] / L[i][:, None] * (by * low[i] * np.where(other[i], .7, 1))[:, None]
        return P

    def round(self, ob):
        """more triangles where the limbs bend"""
        import bmesh
        q = bmesh.new()
        q.from_mesh(ob.data)
        C = [(self.rig.at(f"{b}.{s}"), r) for b, r in (("upperarm01", .13), ("lowerarm01", .11), ("lowerleg01", .12)) for s in "LR"]
        E = [e for e in q.edges if e.calc_length() > .014 and not e.is_boundary and any(((e.verts[0].co + e.verts[1].co) / 2 - c).length < r for c, r in C)]
        bmesh.ops.subdivide_edges(q, edges=E, cuts=1, smooth=1.0, use_grid_fill=True)
        bmesh.ops.triangulate(q, faces=[f for f in q.faces if len(f.verts) > 4])
        q.to_mesh(ob.data)
        q.free()

    def face_colour(self, av):
        """what the cheeks look like (0..1 as in the picture)"""
        if hasattr(av, "skin"):
            return av.skin
        i = [m for m, _ in av.mats].index("head")
        px = pixels(av.mats[i][1]["diffuse"])
        n = px.shape[0]
        c, h = [], av.J["head"]
        for f, t, j in av.F:
            q = av.V[f].mean(0)
            if j == i and .044 < q[2] - h.z < .074 and q[0] - h.x > .05 and .024 < abs(q[1]) < .056 and not av.eyes[f].any():
                x, y = av.T[t].mean(0) * n
                p = av.V[f]                                    # large faces count more than the folds around the eye
                c += [px[int(y) % n, int(x) % n, :3]] * max(1, round(np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])) * 1e6))
        av.skin = np.median(np.array(c), 0).astype(float)
        print("STEP skin", self.name, np.round(av.skin * 255), len(c), flush=True)
        return av.skin

    def seam(self, av):
        """how much lighter the picture of the body is than that of the head where the two meet"""
        from mathutils.kdtree import KDTree
        got = {}
        for i, (m, tex) in enumerate(av.mats):
            if m in ("body", "head"):
                px, d = pixels(tex["diffuse"]), {}
                n = px.shape[0]
                for f, t, j in av.F:
                    if j == i:
                        c = av.T[t].mean(0)
                        for a, u in zip(f, t):
                            x, y = (av.T[u] * .8 + c * .2) % 1 * n
                            d[a] = px[min(int(y), n - 1), min(int(x), n - 1), :3]
                got[m] = d
        h = list(got["head"])
        kd = KDTree(len(h))
        for i, a in enumerate(h):
            kd.insert(av.V[a], i)
        kd.balance()
        q = []
        for a, c in got["body"].items():
            _, i, r = kd.find(av.V[a])
            if r < .006 and self.like(np.stack([c, got["head"][h[i]]]), av.skin).min() > .5:
                q.append(c / np.maximum(got["head"][h[i]], .02))
        k = np.median(q, 0) if len(q) > 5 else np.ones(3)
        print("STEP seam", self.name, len(q), np.round(k, 2), flush=True)
        return k

    @staticmethod
    def like(c, ref):
        """0..1: this colour is skin of that person"""
        s = np.maximum(c.sum(-1), 1e-3)
        r = ref / ref.sum()
        d = np.linalg.norm(c / s[..., None] - r, axis=-1)
        y = s / ref.sum()
        f = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))      # noqa: E731
        return (1 - f(.06, .105, d)) * f(.22, .5, y)

    def garments(self, F, T, bone, region, spec, at, high):
        """1 top, 2 lower part, by island of the texture; only what may be coloured"""
        import build_people as BP
        tp = {}
        ids = [[tp.setdefault((round(float(T[j][0]), 4), round(float(T[j][1]), 4)), len(tp)) for j in t] for _, t in F]
        isl = BP.islands(ids, len(tp))
        if spec.get("whole"):                                  # cloth in a colour like skin: each island is either skin or cloth
            bare = {i: np.mean([r == 3 for q, r in zip(isl, region) if q == i]) for i in set(isl)}
            region[:] = [3 if bare[i] > .6 else 0 if r == 3 else r for i, r in zip(isl, region)]
        votes = {}
        for i, b, r in zip(isl, bone, region):
            if r != 3:
                votes.setdefault(i, []).append("foot" if b.startswith(("foot", "toe")) else "low" if b.startswith(("upperleg", "lowerleg", "root")) else "hand" if b.startswith(("wrist", "finger")) else "top")
        most = {i: max(set(v), key=v.count) for i, v in votes.items()}
        if "top" in spec.get("dye", ()):                       # hems, belts and frills of the same cloth
            col, low = {}, {}
            for i, (_, t), r, z in zip(isl, F, region, high):
                low[i] = min(low.get(i, 9), z)
                if r != 3:
                    col.setdefault(i, []).append(at(t))
            size = {i: len(v) for i, v in col.items()}
            main = [i for i in most if most[i] == "top"]
            if main:
                m = np.median(col[max(main, key=size.get)], 0)
                for i, v in most.items():
                    if v in ("low", "hand") and low[i] > -spec.get("long", spec.get("hem", .24)) and np.abs(np.median(col[i], 0) - m).max() < (.16 if spec.get("hem", 0) > .24 or spec.get("long") else .09):
                        votes[i] = ["top"]
        for k, i in enumerate(isl):
            if region[k] != 3:
                v = max(set(votes[i]), key=votes[i].count)
                region[k] = {"top": 1, "low": 2}.get(v, 0) if v in spec.get("dye", ()) else 0

    @staticmethod
    def skirt(F, T, R, W, region, cloth, body):
        """the neck goes on below the collar, wider and wider like shoulders, but always under the clothes: no hole beside it"""
        edge = {}
        for f, t in F:
            for a, b, p, q in zip(f, f[1:] + f[:1], t, t[1:] + t[:1]):
                edge[(a, b)] = (p, q)
        rim = [(a, b, *q) for (a, b), q in edge.items() if (b, a) not in edge]
        z = np.percentile([R[a][2] for a, *_ in rim], 50) if rim else 0
        rim = [e for e in rim if R[e[0]][2] < z + .06 and R[e[0]][2] < R[:, 2].max() - .2]
        c = np.mean([R[e[0]] for e in rim], 0)
        R, W, T, F, region = R.tolist(), W.tolist(), T.tolist(), list(F), list(region)
        new = {}
        steps = ((.012, .008), (.034, .030), (.075, .050))     # down, out
        for a, b, p, q in rim:
            for i in (a, b):
                if i not in new:
                    v = np.array(R[i])
                    d = np.array([v[0] - c[0], v[1] - c[1], 0])
                    r = np.linalg.norm(d)
                    d /= max(r, 1e-6)
                    new[i] = []
                    for dn, out in steps:
                        o = np.array([c[0], c[1], v[2] - dn])
                        h = cloth.ray_cast(Vector(o), Vector(d))
                        k = min(r + out, max(h[3] - .007, r * .6)) if h[0] is not None else r + out
                        new[i].append(len(R))
                        R.append((o + d * k).tolist())
                        if h[0] is None:
                            h = cloth.find_nearest(Vector(o + d * k))
                        f, x, w = body[h[2]]                   # moves with the clothes in front of it, the more the deeper: else it comes through them when he bends
                        g = 1 / (np.linalg.norm(x - np.array(h[0]), axis=1) + 1e-4)
                        m = (.45, .9, 1.0)[len(new[i]) - 1]
                        W.append((np.array(W[i]) * (1 - m) + m * (w[f] * (g / g.sum())[:, None]).sum(0)).tolist())
            for u, w in zip((a, *new[a]), new[a]):
                k = ([a] + new[a]).index(u)
                F.append(([([b] + new[b])[k], u, w, new[b][k]], [q, p, p, q]))
                region.append(3)
        return F, np.array(T), np.array(R), np.array(W), region


def scarf(P, tex="madras", opt=None):
    """cloth tied around the head over the hair, knot at the back"""
    import people_props as PP
    from mathutils import noise
    M, top, x0, x1, hy = PP.head_frame(P)
    cen = Vector(((x0 + x1) / 2, 0, top - .105))
    a, b = Vector((x1, 0, top - .060)), Vector((x0, 0, top - .155))        # forehead, nape
    nn = (a - b).cross(Vector((0, 1, 0))).normalized()
    nn = nn if nn.z > 0 else -nn
    t1 = (a - b).normalized()
    t2 = nn.cross(t1)
    n, m = 48, 14
    c0 = (a + b) / 2
    o0 = Vector((cen.x, 0, c0.z + (cen.x - c0.x) * (a.z - b.z) / (a.x - b.x)))        # below the middle of the skull, on the plane
    R = np.zeros((m + 1, n))
    D = [[None] * n for _ in range(m + 1)]
    for i in range(m + 1):
        for k in range(n):
            w, h = 2 * math.pi * k / n, math.pi / 2 * i / m
            d = (t1 * math.cos(w) + t2 * math.sin(w)) * math.cos(h) + nn * math.sin(h)
            D[i][k] = d
            # distance of the hair from o0 in this direction
            e = P.V[P.V[:, 2] > top - .22] - np.array(o0)
            r = np.linalg.norm(e, axis=1)
            q = np.where(e @ np.array(d) > .975 * r, r, 0)
            R[i, k] = q.max() if len(q) else 0
    for _ in range(3):
        R = (R + np.roll(R, 1, 1) + np.roll(R, -1, 1) + np.vstack([R[:1], R[:-1]]) + np.vstack([R[1:], R[-1:]])) / 5
    knot = b + Vector((-.014, 0, .012))
    V, T, F = [], [], []
    for i in range(m + 1):
        for k in range(n + 1):
            d = D[i][k % n]
            v = o0 + d * (R[i, k % n] + .004)
            to = v - knot
            v += d * (.0045 * math.sin(math.atan2(to.y, to.z + .001) * 13 + 3 * noise.noise(v * 20)) * min(1, to.length / .06) * math.exp(-to.length / .14) + .003 * noise.noise(v * 28))
            V.append(v)
            T.append((.5 + d.y * .42, .5 + d.x * .42))
    for i in range(m):
        for k in range(n):
            q = [i * (n + 1) + k, i * (n + 1) + k + 1, (i + 1) * (n + 1) + k + 1, (i + 1) * (n + 1) + k]
            F.append((q, q))
    parts = [(V, T, F), PP.tube([V[k] - nn * .001 for k in range(n + 1)], .004, 6, .1, 1.6)]
    ball = PP.lathe([(.001, .001, -.020), (.017, .022, -.012), (.022, .028, 0), (.017, .022, .012), (.001, .001, .020)], 10, .3, 3)
    parts.append(PP.moved(ball, Matrix.Translation(knot + Vector((-.012, 0, 0)))))
    for s in (-1, 1):
        parts.append(PP.tube([knot, knot + Vector((-.026, .018 * s, -.03)), knot + Vector((-.030, .030 * s, -.075)), knot + Vector((-.024, .036 * s, -.115))], [.010, .015, .020, .012], 8, .2, 2.0, .25))
    return [(*PP.moved(PP.join(*parts), M), tex, dict(opt or {}))]
