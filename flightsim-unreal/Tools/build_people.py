"""People of the village (used by build_buildings.py): the MakeHuman base mesh (CC0), posed once, dressed, reduced to three LODs.

Data (base.obj, default.mhskel, default_weights.mhw, *.target; all CC0) in Downloads/makehuman, see CREDITS.md. Tints: 1 skin, 2 shirt or
dress, 3 trousers or skirt. Origin at the feet, +X front. person_stand and person_walk are also loaded by the game itself.
"""
import json
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from kitmesh import ACC, ROOF, St, WALL

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Downloads", "makehuman")
SKIN = St("smooth", (0.17, 0.085, 0.05), WALL, dirt=False)
SHIRT = St("cloth", (0.60, 0.58, 0.50), ROOF, dirt=False, scale=0.6)
PANTS = St("cloth", (0.10, 0.13, 0.20), ACC, dirt=False, scale=0.6)
HAIR = St("cloth", (0.012, 0.010, 0.009), dirt=False, scale=0.2)
SHOE = St("smooth", (0.06, 0.04, 0.03), dirt=False)
EYE = St("smooth", (0.035, 0.022, 0.018), dirt=False)
STRAW = St("cloth", (0.52, 0.40, 0.20), dirt=False, scale=0.7)
_D = {}


def data():
    if _D:
        return _D
    V, F, g = [], [], ""
    for l in open(os.path.join(SRC, "base.obj"), encoding="utf-8"):
        if l.startswith("v "):
            V.append([float(x) for x in l.split()[1:4]])
        elif l.startswith("g "):
            g = l[2:].strip()
        elif l.startswith("f ") and not g.startswith("joint"):
            F.append((g, [int(p.split("/")[0]) - 1 for p in l.split()[1:]]))
    sk = json.load(open(os.path.join(SRC, "default.mhskel"), encoding="utf-8"))
    W = json.load(open(os.path.join(SRC, "default_weights.mhw"), encoding="utf-8"))["weights"]
    names = list(sk["bones"])
    M = np.zeros((len(V), len(names)), np.float32)
    for b, ws in W.items():
        for i, x in ws:
            M[i, names.index(b)] = x
    M /= np.maximum(M.sum(1, keepdims=True), 1e-6)
    _D.update(V=np.array(V), F=F, names=names, bones=sk["bones"], joints=sk["joints"], W=M)
    return _D


def shape(targets):
    V = data()["V"].copy()
    for t, k in targets:
        for l in open(os.path.join(SRC, t + ".target"), encoding="utf-8"):
            if l[0] != "#" and l.strip():
                i, x, y, z = l.split()
                V[int(i)] += k * np.array([float(x), float(y), float(z)])
    return np.stack([V[:, 2], V[:, 0], V[:, 1]], 1) * 0.1         # +X front, +Y left, +Z up, metres


def pose_mats(V, pose):
    """bone matrices; pose: {bone: (about X, about Y, about Z)} in degrees, axes of the world, on top of the parent"""
    d = data()
    done = {}

    def m(b):
        if b in done:
            return done[b]
        p = d["bones"][b]["parent"]
        P = m(p) if p else Matrix.Identity(4)
        h = Vector(V[d["joints"][d["bones"][b]["head"]]].mean(0))
        r = pose.get(b)
        if r:
            R = Matrix.Rotation(math.radians(r[2]), 4, "Z") @ Matrix.Rotation(math.radians(r[1]), 4, "Y") @ Matrix.Rotation(math.radians(r[0]), 4, "X")
            P = P @ Matrix.Translation(h) @ R @ Matrix.Translation(-h)
        done[b] = P
        return P
    return np.array([np.array(m(b)) for b in d["names"]])


def person(k, targets, pose, top="shirt", bottom="shorts", sleeve=0.5, hat=None, hair="short", tris=(2600, 700, 180), shoes=True):
    d = data()
    V = shape(targets)
    J = lambda n: V[d["joints"][n]].mean(0)                         # noqa: E731
    W = d["W"]
    names = d["names"]
    zs = V[:13380]
    z0 = zs[:, 2].min()
    H = zs[:, 2].max() - z0
    sh, el, hand = J("upperarm01.L____head"), J("lowerarm01.L____head"), J("wrist.L____head")
    knee, ankle, hip = J("lowerleg01.L____head")[2], J("foot.L____head")[2], J("upperleg01.L____head")[2]
    neck = J("neck01____head")
    waist = hip + 0.075 * H / 1.75
    MB = pose_mats(V, pose)

    def arm(p):                                                     # 0 shoulder .. 1 elbow .. 2 wrist, along the arm; < 0 on the trunk
        q = np.array([p[0], abs(p[1]), p[2]])
        a = el - sh
        t = float((q - sh) @ a / (a @ a))
        if t > 1:
            b = hand - el
            t = 1 + max(0.0, float((q - el) @ b / (b @ b)))
        return t

    def on_arm(p):                                                  # near the line shoulder - elbow - wrist
        q = np.array([p[0], abs(p[1]), p[2]])
        best = 9.0
        for a, b in ((sh, el), (el, hand)):
            u = max(0.0, min(1.3, float((q - a) @ (b - a) / ((b - a) @ (b - a)))))
            best = min(best, float(np.linalg.norm(q - a - (b - a) * u)))
        return arm(p) > 0.02 and best < 0.075 * H / 1.75 + (0.09 if arm(p) > 2 else 0) and abs(p[1]) > abs(sh[1]) - 0.01
    hem = {"shorts": knee + 0.03, "long": ankle + 0.035, "skirt": knee - 0.10, "dress": knee - 0.02}[bottom]
    hip_hem = waist - (0.10 if top == "shirt" else 0.0)
    bmx = bmesh.new()                                               # everything in the rest pose, clothes cut and pushed out there
    dl = bmx.verts.layers.deform.verify()
    mats = [SKIN, SHIRT, PANTS, HAIR, SHOE, EYE]

    def part(sel, mat, off, cuts=(), flare=None):
        """copy the faces that sel(group, centre) accepts; cuts: (point, normal) planes, the side of the normal is removed"""
        b = bmesh.new()
        l = b.verts.layers.deform.verify()
        vm = {}
        for g, f in d["F"]:
            if not sel(g, V[f].mean(0)):
                continue
            for i in f:
                if i not in vm:
                    vm[i] = b.verts.new(V[i])
                    dv = vm[i][l]
                    for j in np.nonzero(W[i] > 0.01)[0]:
                        dv[int(j)] = float(W[i][j])
            try:
                b.faces.new([vm[i] for i in f])
            except ValueError:
                pass
        for co, no in cuts:
            fs = list(b.faces)
            if abs(no.y) > 0.3:                                     # end of a sleeve: only the faces of that arm
                fs = [f for f in fs if f.calc_center_median().y * no.y > 0 and on_arm(np.array(f.calc_center_median())) and arm(np.array(f.calc_center_median())) > 0.2]
            bmesh.ops.bisect_plane(b, geom=list({v for f in fs for v in f.verts}) + list({e for f in fs for e in f.edges}) + fs, plane_co=co, plane_no=no, clear_outer=True)
        b.normal_update()
        for v in b.verts:
            o = off(v.co) if callable(off) else off
            v.co += v.normal * o
        tris_ = len(b.faces)
        out = []
        ix = {}
        base = len(verts)
        for v in b.verts:
            ix[v] = base + len(out)
            out.append(v)
            verts.append(np.array(v.co))
            w = np.zeros(len(names))
            for j, x in v[l].items():
                w[j] = x
            wts.append(w / max(1e-6, w.sum()))
        for f in b.faces:
            faces.append(([ix[v] for v in f.verts], mat))
        b.free()
        return tris_
    verts, wts, faces = [], [], []
    s_dir = (el - sh) / np.linalg.norm(el - sh)
    cutL = sh + (el - sh) * sleeve
    n_L, n_R = Vector(s_dir), Vector((s_dir[0], -s_dir[1], s_dir[2]))
    cut_R = Vector((cutL[0], -cutL[1], cutL[2]))
    covered_low = hem + 0.05
    has_low = bottom != "dress"

    def skin(g, c):
        if g != "body":
            return False
        if c[2] < ankle - 0.01 and shoes:
            return False
        if on_arm(c):
            return arm(c) > sleeve - 0.12
        if c[2] > neck[2] - 0.035 and abs(c[1]) < 0.085 * H / 1.75 + 0.01:
            return True
        return c[2] < covered_low
    part(skin, 0, 0.0)
    T = "helper-tights"
    neck_cut = (Vector((neck[0] + 0.03, 0, neck[2] + 0.01)), Vector((-0.45, 0, 1)))
    arm_cuts = [(Vector(cutL), n_L), (cut_R, n_R)]

    def bag(c):                                                     # a shirt hangs from chest and shoulders: more room at the waist and hem
        a = arm(c)
        if a > 0.1 and on_arm(c):
            return 0.010 + 0.016 * min(1, a / max(0.2, sleeve))
        f = max(0.0, min(1.0, (neck[2] - 0.22 - c[2]) / 0.30))
        return 0.008 + 0.020 * f
    if bottom == "dress":
        part(lambda g, c: g == T and c[2] > waist - 0.06 and (arm(c) < sleeve + 0.25 or not on_arm(c)), 1, 0.008, [neck_cut, (Vector((0, 0, waist - 0.02)), Vector((0, 0, -1)))] + arm_cuts)
        part(lambda g, c: g == "helper-skirt", 1, lambda c: 0.012 + 0.05 * max(0, (hip - c[2]) / 0.6), [(Vector((0, 0, hem)), Vector((0, 0, -1))), (Vector((0, 0, waist)), Vector((0, 0, 1)))])
    else:
        part(lambda g, c: g == T and c[2] > hip_hem - 0.10 and (arm(c) < sleeve + 0.25 or not on_arm(c)), 1, bag, [neck_cut, (Vector((0, 0, hip_hem)), Vector((0, 0, -1)))] + arm_cuts)
        if bottom == "skirt":
            part(lambda g, c: g == "helper-skirt", 2, lambda c: 0.012 + 0.07 * max(0, (hip - c[2]) / 0.6), [(Vector((0, 0, hem)), Vector((0, 0, -1))), (Vector((0, 0, waist + 0.02)), Vector((0, 0, 1)))])
        else:
            part(lambda g, c: g == T and c[2] < waist + 0.10 and not on_arm(c), 2,
                 lambda c: 0.012 + 0.020 * max(0.0, min(1.0, (hip - c[2]) / max(0.1, hip - hem))), [(Vector((0, 0, hem)), Vector((0, 0, -1))), (Vector((0, 0, waist + 0.03)), Vector((0, 0, 1)))])
    if shoes:
        part(lambda g, c: g == "body" and c[2] < ankle + 0.02, 4, 0.006, [(Vector((0, 0, ankle + 0.0)), Vector((0.0, 0, 1)))])
    if hair:                                                        # cap of hair from the skin of the skull
        top_z = z0 + H
        head = J("head____head")
        def scalp(g, c):
            if g != "body" or c[2] < head[2] + 0.02:
                return False
            line = top_z - 0.055 - (0.075 if c[0] < head[0] + 0.02 else 0.0) - (0.05 if c[0] < head[0] - 0.02 else 0.0)
            return c[2] > line
        part(scalp, 2 if hair == "scarf" else 3, 0.010 if hair == "short" else 0.030 if hair == "scarf" else 0.024)
        if hair in ("bun", "scarf"):
            b = bmesh.new()
            bmesh.ops.create_uvsphere(b, u_segments=10, v_segments=7, radius=0.05)
            c0 = Vector((head[0] - 0.115, 0, top_z - 0.10))
            base = len(verts)
            w = np.zeros(len(names)); w[names.index("head")] = 1
            for v in b.verts:
                verts.append(np.array(v.co + c0)); wts.append(w)
            for f in b.faces:
                faces.append(([base + v.index for v in f.verts], 2 if hair == "scarf" else 3))
            b.free()
    if k.lod == 0:
        part(lambda g, c: g in ("helper-l-eye", "helper-r-eye"), 5, 0.0005)
    # ---- pose
    P = np.concatenate([np.array(verts), np.ones((len(verts), 1))], 1)
    Mv = np.einsum("vb,bij->vij", np.array(wts), MB)
    Q = np.einsum("vij,vj->vi", Mv, P)[:, :3]
    hw = np.zeros((1, len(names))); hw[0, names.index("head")] = 1
    Hm = Matrix(np.einsum("vb,bij->vij", hw, MB)[0].tolist())
    ground = Q[:, 2].min()
    Q[:, 2] -= ground
    # ---- reduce, part by part so that clothes keep their edge
    want = tris[k.lod]
    total = sum(len(f) - 2 for f, _ in faces)
    share = {0: 1.35, 1: 0.9, 2: 0.9, 3: 0.55, 4: 0.55, 5: 0.10}
    cnt = {}
    for f, m_ in faces:
        cnt[m_] = cnt.get(m_, 0) + len(f) - 2
    ws = sum(share[m_] * math.sqrt(cnt[m_]) for m_ in cnt)
    for m_ in cnt:
        fs = [f for f, q in faces if q == m_]
        ids = sorted({i for f in fs for i in f})
        mp = {i: j for j, i in enumerate(ids)}
        me = bpy.data.meshes.new("t")
        me.from_pydata([tuple(Q[i]) for i in ids], [], [[mp[i] for i in f] for f in fs])
        ob = bpy.data.objects.new("t", me)
        bpy.context.collection.objects.link(ob)
        goal = want * share[m_] * math.sqrt(cnt[m_]) / ws
        md = ob.modifiers.new("d", "DECIMATE")
        md.ratio = min(1.0, goal / cnt[m_])
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        rm = ev.to_mesh()
        co = [tuple(v.co) for v in rm.vertices]
        st = mats[m_]
        for p in rm.polygons:
            vs = [co[i] for i in p.vertices]
            z = sum(v[2] for v in vs) / len(vs)
            k.poly(vs, st, smooth=True, ao=0.8 + 0.2 * min(1, z / 1.0))
        ev.to_mesh_clear()
        bpy.data.objects.remove(ob, do_unlink=True)
    if hat:
        top_z = z0 + H
        head = J("head____head")
        c = Hm @ Vector((head[0] + 0.015, 0, top_z - 0.075)) - Vector((0, 0, ground))
        e = Hm.to_3x3().to_euler()
        k.push(c.x, c.y, c.z, math.degrees(e.z), math.degrees(e.y) + 6, math.degrees(e.x))
        n = (16, 10, 6)[k.lod]
        if hat == "straw":
            k.lathe((0, 0, 0), [(0.225, -0.03), (0.17, -0.005), (0.108, 0.01), (0.10, 0.065), (0.075, 0.10), (0.001, 0.112)], STRAW, n)
            if k.lod < 2:
                k.lathe((0, 0, 0), [(0.10, 0.0), (0.225, -0.031)], STRAW, n)
                k.lathe((0, 0, 0), [(0.1105, 0.012), (0.106, 0.034)], St("cloth", (0.05, 0.03, 0.02), dirt=False), n)
        else:                                                       # cap
            k.lathe((0, 0, -0.02), [(0.103, 0.0), (0.102, 0.05), (0.075, 0.095), (0.001, 0.112)], St("cloth", (0.5, 0.06, 0.04), ACC, dirt=False), n)
            k.sheet([(0.08, -0.07, -0.02), (0.18, -0.045, -0.035), (0.18, 0.045, -0.035), (0.08, 0.07, -0.02)], 0.008, St("cloth", (0.5, 0.06, 0.04), ACC, dirt=False))
        k.pop()


M_, F_ = "african-male-young", "african-female-young"


def arms(l_down=34, r_down=34, l_fwd=0, r_fwd=0, l_el=8, r_el=8):
    """upper arms from the 48 degree rest position towards the body, swing forward, bend of the elbow"""
    p = {"upperarm01.L": (-l_down, -l_fwd, 0), "upperarm01.R": (r_down, -r_fwd, 0), "lowerarm01.L": (0, -l_el, -0.40 * l_el), "lowerarm01.R": (0, -r_el, 0.40 * r_el)}
    for f in range(2, 6):                                            # hands half closed, not spread
        for j, w in ((1, 22 + 4 * f), (2, 34), (3, 20)):
            p[f"finger{f}-{j}.L"], p[f"finger{f}-{j}.R"] = (-w, 0, 0), (w, 0, 0)
    return p


def person_stand(k):
    """man in shirt and shorts, weight on one leg, talking"""
    p = arms(33, 30, -4, 12, 4, 60)
    p.update({"pelvis.L": (0, 0, 0), "upperleg01.L": (4, -4, 6), "lowerleg01.L": (0, 6, 0), "upperleg01.R": (-2, 2, -8), "spine03": (0, 0, 4), "head": (0, 4, 14), "foot.L": (0, -2, 0)})
    person(k, [(M_, 1)], p, sleeve=0.62, hat=None)


def person_walk(k):
    """man walking, long trousers"""
    p = arms(35, 35, -22, 26, 10, 26)
    p.update({"upperleg01.L": (0, -26, 0), "lowerleg01.L": (0, 8, 0), "foot.L": (0, -4, 0), "upperleg01.R": (0, 15, 0), "lowerleg01.R": (0, 24, 0), "foot.R": (0, 14, 0),
              "spine03": (0, 2, -5), "spine01": (0, 0, -4), "head": (0, 0, 7)})
    person(k, [(M_, 1), ("universal-male-young-maxmuscle-averageweight", 0.25)], p, bottom="long", sleeve=0.6, hat="cap")


def person_woman(k):
    """woman in a dress, hand on the hip"""
    p = arms(36, 34, 4, -4, 10, 16)
    p.update({"upperleg01.R": (0, -4, -6), "spine03": (2, 0, 0), "head": (0, 2, -16)})
    person(k, [(F_, 1), ("universal-female-young-averagemuscle-maxweight", 0.45)], p, bottom="dress", sleeve=0.28, hair="bun")


def person_carry(k):
    """woman walking in blouse and skirt with a basket on her arm"""
    p = arms(33, 36, 12, -16, 78, 10)
    p.update({"upperleg01.L": (0, 11, 0), "lowerleg01.L": (0, 18, 0), "foot.L": (0, 10, 0), "upperleg01.R": (0, -17, 0), "lowerleg01.R": (0, 5, 0), "spine03": (0, 1, 4), "head": (0, 0, -5)})
    person(k, [(F_, 1), ("universal-female-young-averagemuscle-maxweight", 0.2)], p, bottom="skirt", sleeve=0.4, hair="short", hat="straw")
    k.push(0.26, 0.30, 0.83)
    B = St("cloth", (0.36, 0.23, 0.10), dirt=False)
    k.lathe((0, 0, 0), [(0.11, 0), (0.16, 0.15), (0.165, 0.16)], B, 12)
    k.lathe((0, 0, 0), [(0.155, 0.15), (0.0, 0.13)], St("smooth", (0.45, 0.22, 0.03), dirt=False), 12)
    if k.lod < 2:
        k.pipe([(0, 0.15 * math.cos(a), 0.15 + 0.21 * math.sin(a)) for a in (0, 0.5, 1.05, 1.57, 2.1, 2.65, 3.14)], 0.008, B, 4)
    k.pop()


BASKET = St("cloth", (0.40, 0.27, 0.12), dirt=False, scale=0.7)


def person_lean(k):
    """young man leaning with his back against something behind him (x = 0), one foot up"""
    p = arms(33, 35, -14, -12, 34, 30)
    p.update({"root": (0, -9, 0), "upperleg01.L": (2, -34, 4), "lowerleg01.L": (0, 74, 0), "foot.L": (0, 6, 0), "upperleg01.R": (0, 3, -4), "spine03": (0, 5, 0), "head": (0, 8, 18)})
    k.push(0.24, 0, 0)
    person(k, [(M_, 1)], p, bottom="long", sleeve=0.45, hat="cap")
    k.pop()


def person_talk(k):
    """older man telling something, one hand up"""
    p = arms(35, 22, 2, 30, 12, 84)
    p.update({"upperleg01.L": (0, -8, 6), "lowerleg01.L": (0, 6, 0), "upperleg01.R": (0, 3, -6), "spine03": (0, 3, -8), "spine01": (0, 3, 0), "head": (0, 2, -8)})
    person(k, [("african-male-old", 0.8), ("universal-male-young-maxmuscle-averageweight", 0.0)], p, bottom="long", sleeve=0.62, hat="straw")


def person_shopper(k):
    """woman with a head scarf, blouse and long skirt, a bag in the hand, weight on one leg"""
    p = arms(39, 36, 2, 8, 4, 62)
    p.update({"upperleg01.L": (0, -3, 4), "upperleg01.R": (0, 2, -3), "spine03": (0, 2, 6), "head": (0, 2, 10)})
    person(k, [(F_, 1), ("universal-female-young-averagemuscle-maxweight", 0.6)], p, bottom="skirt", sleeve=0.55, hair="scarf")
    k.push(0.03, 0.335, 0.32, 8)
    k.box(-0.17, 0.17, -0.055, 0.055, 0.0, 0.34, BASKET, bottom=True)
    if k.lod < 2:
        for y in (-0.04, 0.04):
            k.pipe([(-0.09, y, 0.34), (-0.05, y * 0.5, 0.48), (0.05, y * 0.5, 0.48), (0.09, y, 0.34)], 0.007, BASKET, 4)
    k.pop()


def person_porter(k):
    """man carrying a crate of fruit in front of him"""
    p = arms(33, 33, 4, 4, 38, 38)
    p["lowerarm01.L"], p["lowerarm01.R"] = (0, -38, -20), (0, -38, 20)
    p.update({"upperleg01.L": (0, -18, 0), "lowerleg01.L": (0, 8, 0), "upperleg01.R": (0, 12, 0), "lowerleg01.R": (0, 20, 0), "foot.R": (0, 10, 0), "spine03": (0, -5, 0), "head": (0, 4, -6)})
    person(k, [(M_, 1), ("universal-male-young-maxmuscle-averageweight", 0.6)], p, sleeve=0.4)
    k.crate(0.40, 0, 0.93, w=0.34, d=0.50, h=0.24, fill=(0.62, 0.36, 0.03))


def person_sit_b(k):
    """woman in long trousers and blouse sitting, leaning forward to listen"""
    p = arms(28, 30, 26, 14, 34, 52)
    p.update({"upperleg01.L": (4, -84, 0), "lowerleg01.L": (0, 92, 0), "upperleg01.R": (-10, -86, 0), "lowerleg01.R": (0, 70, 0), "spine04": (0, 10, 0), "spine02": (0, 6, 4), "head": (0, -10, 14)})
    person(k, [(F_, 1), ("universal-female-young-averagemuscle-maxweight", 0.3)], p, bottom="long", sleeve=0.35, hair="scarf")


def person_sit(k):
    """old man with a straw hat sitting (seat at 0.45 m)"""
    p = arms(26, 26, 18, 18, 40, 40)
    p["lowerarm01.L"], p["lowerarm01.R"] = (0, -8, -20), (0, -8, 20)
    p.update({"root": (0, 0, 0), "upperleg01.L": (6, -86, 0), "lowerleg01.L": (0, 84, 0), "upperleg01.R": (-6, -84, 0), "lowerleg01.R": (0, 78, 0), "spine04": (0, 6, 0), "spine02": (0, 8, 0), "head": (0, -8, 10)})
    person(k, [("african-male-old", 1)], p, bottom="long", sleeve=0.6, hat="straw")


def person_child(k):
    """child running"""
    p = arms(26, 26, -26, 34, 60, 66)
    p.update({"upperleg01.L": (0, -42, 0), "lowerleg01.L": (0, 40, 0), "upperleg01.R": (0, 22, 0), "lowerleg01.R": (0, 52, 0), "foot.R": (0, 20, 0), "spine04": (0, 8, 0), "head": (0, -4, 0)})
    person(k, [("african-male-child", 1)], p, sleeve=0.6)
