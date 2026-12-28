"""MakeHuman data for the people of the game (used by build_people.py, build_crew.py): base mesh, shapes, skeleton, clothes and hair.

Everything is CC0 (Tools/fetch_people.py, CREDITS.md) and only read as data, no MakeHuman program is involved. World axes: +X front, +Y left,
+Z up, metres. A figure is shaped with targets, dressed in the rest pose (a garment hangs on the body with three points per vertex, .mhclo) and
posed with one set of weights for skin and clothes.
"""
import glob
import json
import math
import os

import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "Downloads", "makehuman")
_D, _T, _A = {}, {}, {}


def read_obj(path):
    """points, texture points, faces [(group, points, texture points)]"""
    V, T, F, g = [], [], [], ""
    for l in open(path, encoding="utf-8", errors="replace"):
        if l.startswith("v "):
            V.append([float(x) for x in l.split()[1:4]])
        elif l.startswith("vt "):
            T.append([float(x) for x in l.split()[1:3]])
        elif l.startswith("g "):
            g = l[2:].strip()
        elif l.startswith("f "):
            q = [p.split("/") for p in l.split()[1:]]
            F.append((g, [int(p[0]) - 1 for p in q], [int(p[1]) - 1 if len(p) > 1 and p[1] else 0 for p in q]))
    return np.array(V), np.array(T or [[0, 0]]), F


def data():
    if _D:
        return _D
    V, T, F = read_obj(os.path.join(SRC, "base.obj"))
    F = [f for f in F if not f[0].startswith("joint")]
    sk = json.load(open(os.path.join(SRC, "default.mhskel"), encoding="utf-8"))
    W = json.load(open(os.path.join(SRC, "default_weights.mhw"), encoding="utf-8"))["weights"]
    names = list(sk["bones"])
    M = np.zeros((len(V), len(names)), np.float32)
    for b, ws in W.items():
        for i, x in ws:
            M[i, names.index(b)] = x
    M /= np.maximum(M.sum(1, keepdims=True), 1e-6)
    _D.update(V=V, T=T, FT=F, F=[f[:2] for f in F], names=names, bones=sk["bones"], joints=sk["joints"], W=M)
    return _D


def raw_shape(targets):
    """the body in MakeHuman's own axes and size"""
    if not _T:
        for f in glob.glob(os.path.join(SRC, "**", "*.target"), recursive=True):
            _T[os.path.basename(f)[:-7]] = f
    V = data()["V"].copy()
    for t, k in targets:
        for l in open(_T[t], encoding="utf-8"):
            if l[0] != "#" and l.strip():
                i, x, y, z = l.split()
                V[int(i)] += k * np.array([float(x), float(y), float(z)])
    return V


def world(V):
    return np.stack([V[:, 2], V[:, 0], V[:, 1]], 1) * 0.1


def shape(targets):
    return world(raw_shape(targets))


def asset(name):
    """a garment, hair, eyebrows ...: files and how it hangs on the body"""
    if name in _A:
        return _A[name]
    fs = glob.glob(os.path.join(SRC, "*", "*", name + ".mhclo")) + glob.glob(os.path.join(SRC, "*", "*", name, "*.mhclo")) + glob.glob(os.path.join(SRC, "*", "*", name + "*", "*.mhclo"))
    if not fs:
        raise FileNotFoundError(name)
    f = fs[0]
    a = {"dir": os.path.dirname(f), "scale": {}, "ref": [], "del": set()}
    mode = ""
    for l in open(f, encoding="utf-8", errors="replace"):
        q = l.split()
        if not q or q[0].startswith("#"):
            continue
        k = q[0]
        if k in ("x_scale", "y_scale", "z_scale"):
            a["scale"][k[0]] = (int(q[1]), int(q[2]), float(q[3]))
        elif k == "obj_file":
            a["obj"] = l.split(None, 1)[1].strip()
        elif k == "material":
            a["mat"] = l.split(None, 1)[1].strip()
        elif k == "verts":
            mode = "v"
        elif k == "delete_verts":
            mode = "d"
        elif mode == "v" and (k.lstrip("-").isdigit()):
            a["ref"].append(((int(q[0]),) * 3, (1.0, 0.0, 0.0), (0.0, 0.0, 0.0)) if len(q) < 6 else
                            (tuple(int(x) for x in q[:3]), tuple(float(x) for x in q[3:6]), tuple(float(x) for x in q[6:9]) if len(q) > 8 else (0.0, 0.0, 0.0)))
        elif mode == "d" and k[0].isdigit():
            q = l.replace("-", " - ").split()
            i = 0
            while i < len(q):
                if i + 2 < len(q) and q[i + 1] == "-":
                    a["del"] |= set(range(int(q[i]), int(q[i + 2]) + 1))
                    i += 3
                else:
                    a["del"].add(int(q[i]))
                    i += 1
    a["V"], a["T"], a["F"] = read_obj(os.path.join(a["dir"], a["obj"]))
    a["tex"] = textures(os.path.join(a["dir"], a["mat"])) if "mat" in a else {}
    _A[name] = a
    return a


def textures(mhmat):
    r = {}
    if os.path.exists(mhmat):
        for l in open(mhmat, encoding="utf-8", errors="replace"):
            q = l.split(None, 1)
            if len(q) == 2 and q[0].endswith("Texture"):
                p = os.path.normpath(os.path.join(os.path.dirname(mhmat), q[1].strip()))
                if os.path.exists(p):
                    r[q[0][:-7]] = p
    return r


def fit(name, raw):
    """the garment on the body `raw` (raw_shape): points in the world, weights"""
    a = asset(name)
    i = np.array([r[0] for r in a["ref"]])
    w = np.array([r[1] for r in a["ref"]])
    d = np.array([r[2] for r in a["ref"]])
    s = np.ones(3)
    for k, c in enumerate("xyz"):
        if c in a["scale"]:
            p, q, n = a["scale"][c]
            s[k] = abs(raw[p, k] - raw[q, k]) / n
    P = np.einsum("nk,nkj->nj", w, raw[i]) + d * s
    W = np.einsum("nk,nkb->nb", w, data()["W"][i])
    W = np.maximum(W, 0)
    return world(P), W / np.maximum(W.sum(1, keepdims=True), 1e-6)


def frame(x, z):
    """matrix with the columns X, Y, Z: X exact, Z as near as possible"""
    x = Vector(x).normalized()
    z = (Vector(z) - x * x.dot(Vector(z))).normalized()
    return Matrix((x, z.cross(x), z)).transposed()


def rot(x=0.0, y=0.0, z=0.0):
    return Matrix.Rotation(math.radians(z), 3, "Z") @ Matrix.Rotation(math.radians(y), 3, "Y") @ Matrix.Rotation(math.radians(x), 3, "X")


class Rig:
    """Poses a shaped body. Hands and feet are put where they belong, knees and elbows follow."""

    def __init__(self, V):
        self.d, self.V = data(), V
        self.names = self.d["names"]
        self.turn, self.mats = {}, {}
        self.move = Vector((0, 0, 0))

    def joint(self, bone, end="head"):
        return Vector(self.V[self.d["joints"][self.d["bones"][bone][end]]].mean(0))

    def m(self, b):
        if b not in self.mats:
            p = self.d["bones"][b]["parent"]
            P = self.m(p) if p else Matrix.Translation(self.move)
            r = self.turn.get(b)
            if r is not None:
                h = self.joint(b)
                P = P @ Matrix.Translation(h) @ r.to_4x4() @ Matrix.Translation(-h)
            self.mats[b] = P
        return self.mats[b]

    def at(self, bone, end="head"):
        return self.m(bone if end == "tail" else self.d["bones"][bone]["parent"] or bone) @ self.joint(bone, end)

    def set(self, bone, r):
        self.turn[bone] = r
        self.mats = {}

    def world(self, bone, r):
        """turn the bone so that its whole rotation from the rest pose is r"""
        self.set(bone, Matrix.Identity(3))
        self.set(bone, self.m(bone).to_3x3().inverted() @ r)

    def limb(self, a, b, c, target, pole, slack=0.999):
        """two-bone chain a - b - c (joint c to `target`), the middle joint towards `pole` (direction)"""
        A, B, C = self.joint(a), self.joint(b), self.joint(c)
        u, l = (B - A).length, (C - B).length
        self.set(a, Matrix.Identity(3))
        self.set(b, Matrix.Identity(3))
        o = self.at(a)
        t = Vector(target) - o
        d = min(t.length, (u + l) * slack)
        n = t.normalized()
        x = (u * u - l * l + d * d) / (2 * d)
        h = math.sqrt(max(0.0, u * u - x * x))
        p = Vector(pole)
        p = (p - n * n.dot(p)).normalized()
        mid = o + n * x + p * h
        end = o + n * d
        rest = (B - A).cross(C - B)                            # the hinge at rest
        if rest.length < 1e-3 * u * l:
            rest = Vector((0, 1, 0))
        want = n.cross(-p) if False else (mid - o).cross(end - mid)
        if want.length < 1e-4:
            want = p.cross(n) * -1
        for bone, fr, to in ((a, B - A, mid - o), (b, C - B, end - mid)):
            self.world(bone, frame(to, want) @ frame(fr, rest).transposed())
        return end

    # ---- hands
    def hand_frame(self, s):
        """rest frame of a hand: X along the fingers, Z out of the back of the hand"""
        w, f3 = self.joint("wrist." + s), self.joint("finger3-1." + s)
        across = self.joint("finger2-1." + s) - self.joint("finger5-1." + s)        # towards the thumb
        x = f3 - w
        z = across.cross(x) if s == "L" else x.cross(across)
        return frame(x, z)

    def hand(self, s, fingers, back):
        """fingers point along `fingers`, the back of the hand looks towards `back`; half of the twist happens in the forearm"""
        want = frame(fingers, back) @ self.hand_frame(s).transposed()
        self.set("wrist." + s, Matrix.Identity(3))
        self.set("lowerarm02." + s, Matrix.Identity(3))
        P = self.m("wrist." + s).to_3x3()
        rel = P.inverted() @ want
        ax = (self.joint("wrist." + s) - self.joint("lowerarm01." + s)).normalized()
        q = rel.to_quaternion()
        tw = 2 * math.atan2(Vector((q.x, q.y, q.z)).dot(ax), q.w)
        tw = (tw + math.pi) % (2 * math.pi) - math.pi
        self.set("lowerarm02." + s, Matrix.Rotation(tw * 0.6, 3, ax))
        self.world("wrist." + s, want)

    def fingers(self, s, curl, spread=0.0, thumb=(10, 10, 10), thumb_in=0.0, along=0.0):
        """curl: degrees per joint, one triple for all fingers or four of them (index .. little finger)"""
        F = self.hand_frame(s)
        back = F.col[2]
        for k in range(2, 6):
            c = curl[k - 2] if hasattr(curl[0], "__len__") else curl
            for j in range(1, 4):
                b = f"finger{k}-{j}.{s}"
                d = self.joint(b, "tail") - self.joint(b)
                ax = d.cross(back).normalized()                 # turning about it bends towards the palm
                r = Matrix.Rotation(-math.radians(c[j - 1]), 3, ax)
                if j == 1 and spread:
                    r = Matrix.Rotation(math.radians(spread * (k - 3.5) * (1 if s == "R" else -1)), 3, back) @ r
                self.set(b, r)
        across = F.col[1] * (1 if s == "L" else -1)             # towards the thumb
        for j in range(1, 4):
            b = f"finger1-{j}.{s}"
            d = (self.joint(b, "tail") - self.joint(b)).normalized()
            ax = d.cross(across).normalized()                   # the thumb bends across the palm
            r = Matrix.Rotation(-math.radians(thumb[j - 1]), 3, ax)
            if j == 1 and along:                                # the thumb lies down beside the index finger
                r = Matrix.Rotation(math.radians(along), 3, d.cross(F.col[0]).normalized()) @ r
            if j == 1 and thumb_in:
                r = Matrix.Rotation(-math.radians(thumb_in), 3, d.cross(back).normalized()) @ r
            self.set(b, r)

    # ---- result
    def matrices(self):
        return np.array([np.array(self.m(b)) for b in self.names])

    def skin(self, V, W, M=None, dual=.35):
        """partly dual quaternions (wrists and hips keep their volume), partly linear (shoulders don't bulge)"""
        M = self.matrices() if M is None else M
        flat = np.einsum("vb,bij,vj->vi", W, M[:, :3, :3], V) + W @ M[:, :3, 3]
        q0 = np.array([np.array(Matrix(m[:3, :3].tolist()).to_quaternion()) for m in M])
        t = M[:, :3, 3]
        w0, x0, y0, z0 = q0.T
        qe = 0.5 * np.stack([-t[:, 0] * x0 - t[:, 1] * y0 - t[:, 2] * z0, t[:, 0] * w0 + t[:, 1] * z0 - t[:, 2] * y0,
                             t[:, 1] * w0 + t[:, 2] * x0 - t[:, 0] * z0, t[:, 2] * w0 + t[:, 0] * y0 - t[:, 1] * x0], 1)
        main = q0[W.argmax(1)]
        sg = np.where(main @ q0.T < 0, -1.0, 1.0) * W
        r, e = sg @ q0, sg @ qe
        n = np.linalg.norm(r, axis=1, keepdims=True)
        r, e = r / n, e / n
        v, w = r[:, 1:], r[:, :1]
        P = V + 2 * np.cross(v, np.cross(v, V) + w * V)
        T = 2 * (w * e[:, 1:] - e[:, :1] * v + np.cross(v, e[:, 1:]))
        return (P + T) * dual + flat * (1 - dual)
