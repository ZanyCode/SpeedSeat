"""People of the game: MakeHuman bodies, clothes and hair (CC0, Tools/fetch_people.py), posed once, one texture atlas each, three LODs.

Run:  blender -b -P Tools/build_people.py -- [name,name...] [--look]        --look: only a preview picture of the posed figure
Who they are and how they stand: people_figures.py. Writes Tools/out/people/<name>.fbx (+ _lod1, _lod2), T_<name>_C.png, T_<name>_N.png and
<name>.json; Content/Python/import_people.py brings them to /Game/Flight/Kit/Meshes/person_*.
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

import people_mh as MH  # noqa: E402
from people_mh import data  # noqa: E402

OUT = os.path.join(HERE, "out", "people")


TEX = os.path.join(OUT, "tex")
SIZE = 2048
FACE = 2.1              # texture density of the head against the clothes
MOUTH = ((0, .155, .36, .46), (.25, .435, .64, .83), (.75, .93, .855, .995))      # texture areas of the body that are never seen


def material(key, tex, alpha=False, rough=.7, preview=False):
    """texture x vertex colour "Mul" (and x "Pre", the colours of an instance, for the preview)"""
    m = bpy.data.materials.get(key)
    if m:
        return m
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    m["alpha"] = alpha
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    b.name = "BSDF"
    b.inputs["Roughness"].default_value = rough

    def times(x, y):
        k = N.new("ShaderNodeMix")
        k.data_type, k.blend_type = "RGBA", "MULTIPLY"
        k.inputs[0].default_value = 1
        L.new(x, k.inputs[6])
        L.new(y, k.inputs[7])
        return k.outputs[2]

    def attr(n):
        k = N.new("ShaderNodeVertexColor")
        k.layer_name = n
        return k.outputs["Color"]
    uv = N.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    c = attr("Mul")
    if "diffuse" in tex:
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(tex["diffuse"], check_existing=True)
        L.new(uv.outputs[0], t.inputs[0])
        c = times(t.outputs["Color"], c)
        if alpha:
            L.new(t.outputs["Alpha"], b.inputs["Alpha"])
    base = c
    if preview:
        c = times(c, attr("Pre"))
    L.new(c, b.inputs["Base Color"])
    if "normalmap" in tex:
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(tex["normalmap"], check_existing=True)
        t.image.colorspace_settings.name = "Non-Color"
        L.new(uv.outputs[0], t.inputs[0])
        n = N.new("ShaderNodeNormalMap")
        n.uv_map = "UVMap"
        L.new(t.outputs["Color"], n.inputs["Color"])
        L.new(n.outputs["Normal"], b.inputs["Normal"])
    e = N.new("ShaderNodeEmission")
    e.name = "EMIT"
    L.new(base, e.inputs[0])
    e = N.new("ShaderNodeEmission")
    e.name = "ALPHA"
    if alpha:
        L.new(next(n for n in N if n.type == "TEX_IMAGE" and n.outputs["Alpha"].is_linked).outputs["Alpha"], e.inputs[0])
    else:
        e.inputs[0].default_value = (1, 1, 1, 1)
    e = N.new("ShaderNodeEmission")
    e.name = "ROUGH"
    e.inputs[0].default_value = (rough,) * 3 + (1,)
    return m


def islands(F, n):
    """number of the texture island of every face; F: texture points per face"""
    up = list(range(n))

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for f in F:
        for i in f[1:]:
            up[root(i)] = root(f[0])
    return [root(f[0]) for f in F]


def mesh_object(name, V, T, F, mat, mul=(1, 1, 1), region=None, normals=None, cols=None):
    """F: [(points, texture points)]; region per face: 0 fixed colour, 1 top, 2 lower part (coloured by the instance), 3 skin"""
    used = sorted({i for f, _ in F for i in f})
    mp = {i: j for j, i in enumerate(used)}
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(V[i]) for i in used], [], [[mp[i] for i in f] for f, _ in F])
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array([tuple(T[j]) for _, t in F for j in t], np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    region = region or [0] * len(F)
    n = [len(f) for f, _ in F]
    for nm, col in (("Mul", [(*mul, 1)] * 4), ("Col", [(0, 0, 0, 1), (1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1)]),
                    ("Pre", [(1, 1, 1, 1), *[(*[2 * x for x in c], 1) for c in cols or ((.5,) * 3,) * 2], (1, 1, 1, 1)])):
        at = me.color_attributes.new(nm, "FLOAT_COLOR", "CORNER")
        at.data.foreach_set("color", np.array([col[r] for r, k in zip(region, n) for _ in range(k)], np.float32).ravel())
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def kind_of(nm, opt, head):
    if nm == "low-poly":
        return "eye"
    if head and opt.get("alpha"):
        return "hair"
    return "shoe" if "shoe" in nm or "flats" in nm or "boots" in nm else "cloth"


class Person:
    def __init__(self, name, spec, preview=False):
        self.name, self.spec = name, spec
        d = data()
        self.raw = MH.raw_shape(spec["body"])
        self.V = MH.world(self.raw)
        self.rig = MH.Rig(self.V)
        self.pose = spec["Pose"](self.rig)
        spec["pose"](self.pose)
        self.M = self.rig.matrices()
        knee = self.rig.joint("lowerleg01.L").z + .015
        gone = set()
        for g in spec["wear"]:
            q = MH.asset(g[0])["del"]
            gone |= {i for i in q if self.V[i][2] > knee + .06} if len(g) > 1 and g[1].get("short") else q
        cols = spec["cols"]
        self.obs = []                                       # (object, kind, wanted triangles)
        self.bind = {}                                      # object -> (rest points, weights), for a walk cycle
        P = self.rig.skin(self.V, d["W"], self.M)
        F, inner = [], []
        for g, f, t in d["FT"]:
            if g != "body" or all(i in gone for i in f):
                continue
            u, v = d["T"][t].mean(0)
            if self.V[f][:, 2].mean() > self.rig.joint("neck01").z and any(a < u < b and c < 1 - v < e for a, b, c, e in MOUTH):
                inner.append(f)
                continue
            F.append((f, t))
        parts = spec.get("part") or {"": None}                 # what the game moves by itself is a mesh of its own (build_crew.py)
        of = lambda F, X, sel, k: F if sel is None else [q for q in F if sel(X[q[0]].mean(0), k)]      # noqa: E731
        tex = MH.textures(MH.glob.glob(os.path.join(MH.SRC, "x_*", "skins", spec["skin"] + "*", "*.mhmat"))[0])
        if "african" in spec["skin"] and "male_african" not in spec["skin"].replace("female", "") and "normalmap" not in tex:
            tex["normalmap"] = MH.glob.glob(os.path.join(MH.SRC, "x_skins02", "skins", "mindfront_skin_male_african*", "*_NRM.png"))[0]
        F = self.uncovered(F, spec, knee)
        skinT = self.close_mouth(F, inner, d["T"])
        for pn, sel in parts.items():
            G = of(F, self.V, sel, "body")
            if G:
                self.obs.append((mesh_object(name + "_body" + pn, P, skinT, G, material("skin_" + spec["skin"], tex, rough=.58, preview=preview), region=[3] * len(G), cols=cols, mul=spec.get("skin_mul", (1, 1, 1))), "body", spec.get("body_tris", 4300)))
                self.obs[-1][0]["part"] = pn
                self.bind[self.obs[-1][0].name] = self.V, d["W"]
                me = self.obs[-1][0].data
                for p in me.polygons:                          # the closed mouth is dark
                    if len(p.vertices) > 6:
                        for i in p.loop_indices:
                            me.color_attributes["Mul"].data[i].color = (.12, .08, .08, 1)
        for g in spec["wear"] + spec["head"]:
            nm, opt = g[0], g[1] if len(g) > 1 else {}
            a = MH.asset(nm)
            Q, W = MH.fit(nm, self.raw)
            R = Q
            if opt.get("out"):                                 # hangs over what is worn below it
                me = bpy.data.meshes.new("t")
                me.from_pydata([tuple(v) for v in Q], [], [f for _, f, _ in a["F"]])
                wst = self.rig.joint("upperleg01.L").z + .22
                Q = Q + np.array([tuple(v.normal) for v in me.vertices]) * (opt["out"] * np.clip((wst - Q[:, 2]) / .08, .25, 1))[:, None]
            rest = Q
            Q = self.rig.skin(Q, W, self.M)
            t = dict(a["tex"])
            if "tex" in opt:
                t["diffuse"] = os.path.join(TEX, opt["tex"] + "_d.png")
            if "paint" in opt:
                t.pop("diffuse", None)
            F = [(f, q) for _, f, q in a["F"]]
            tint = opt.get("tint")
            reg = [0] * len(F)
            if callable(tint):
                isl = islands([q for _, q in F], len(a["T"]))
                mid = {}
                for i, (_, q) in zip(isl, F):
                    mid.setdefault(i, []).append(a["T"][q].mean(0))
                kind = {i: {"top": 1, "low": 2, "fix": 0}[tint(*np.mean(c, 0))] for i, c in mid.items()}
                reg = [kind[i] for i in isl]
            elif isinstance(tint, str):
                reg = [{"top": 1, "low": 2}[tint]] * len(F)
            if opt.get("short"):
                keep = [k for k, (f, _) in enumerate(F) if R[f][:, 2].mean() > knee]
                F, reg = [F[k] for k in keep], [reg[k] for k in keep]
            if opt.get("drop"):
                isl = islands([q for _, q in F], len(a["T"]))
                bad = {i for i in set(isl) if opt["drop"](*np.mean([a["T"][q].mean(0) for j, (_, q) in zip(isl, F) if j == i], 0))}
                keep = [k for k, i in enumerate(isl) if i not in bad]
                F, reg = [F[k] for k in keep], [reg[k] for k in keep]
            if kind_of(nm, opt, g in spec["head"]) == "hair" and spec.get("props") and nm != "low-poly" and "brow" not in nm and "lash" not in nm and "beard" not in nm:
                top = self.V[:13380, 2].max()                  # hair under a hat
                keep = [k for k, (f, _) in enumerate(F) if R[f][:, 2].max() < top - .062]
                F, reg = [F[k] for k in keep], [reg[k] for k in keep]
            T = a["T"]
            if opt.get("print"):
                T, F = self.printed(R, F, T, opt.get("below"))
                t["diffuse"] = os.path.join(TEX, opt["print"] + "_d.png")
                t.pop("normalmap", None)
            mul = opt.get("paint") or (tint if isinstance(tint, tuple) else (1, 1, 1))
            kind = kind_of(nm, opt, g in spec["head"])
            want = {"eye": 90, "shoe": 700, "cloth": 0, "hair": 60 if "brow" in nm else 120 if "lash" in nm else 1100}[kind]
            rough = {"eye": .12, "shoe": .5, "cloth": .85, "hair": .6}[kind]
            for pn, sel in parts.items():
                ix = [k for k, (f, _) in enumerate(F) if sel is None or sel(R[f].mean(0), kind)]
                if ix:
                    self.obs.append((mesh_object(name + "_" + nm.strip("*") + pn, Q, T, [F[k] for k in ix], material(nm + opt.get("tex", "") + opt.get("print", ""), t, opt.get("alpha", False), rough, preview), mul, [reg[k] for k in ix], cols=cols), kind, want))
                    self.obs[-1][0]["part"] = pn
                    self.bind[self.obs[-1][0].name] = rest, W
            if opt.get("vest"):
                self.vest(name, R, Q, F, cols, preview)
        lo = 0 if spec.get("free") else min(min(v.co.z for v in o.data.vertices) for o, _, _ in self.obs)
        for o, _, _ in self.obs:
            o.data.transform(MH.Matrix.Translation((0, 0, -lo)))
        self.rig.move.z -= lo
        self.rig.mats = {}
        self.M = self.rig.matrices()
        if spec.get("props"):
            for k, (V, T, F, tx, opt) in enumerate(spec["props"](self)):
                t = {"diffuse": os.path.join(TEX, tx + "_d.png")}
                if os.path.exists(os.path.join(TEX, tx + "_n.png")):
                    t["normalmap"] = os.path.join(TEX, tx + "_n.png")
                col = opt.get("paint")
                self.obs.append((mesh_object(f"{name}_prop{k}", V, T, F, material(f"prop_{tx}_{opt.get('rough', .8)}", t, False, opt.get("rough", .8), preview), tuple(2 * c for c in col) if col else (1, 1, 1), cols=cols), "prop", 700))
                self.obs[-1][0]["part"] = opt.get("part", list(parts)[0])

    def close_mouth(self, F, inner, T):
        """one dark face between the lips instead of the whole inside of the mouth; without it the sky shows through the head"""
        edges = lambda f: {frozenset(e) for e in zip(f, (*f[1:], f[0]))}      # noqa: E731
        out = {e for f, _ in F for e in edges([int(i) for i in f])}
        rim = {e for f in inner for e in edges([int(i) for i in f])} & out
        nb = {}
        for a, b in map(tuple, rim):
            nb.setdefault(a, []).append(b)
            nb.setdefault(b, []).append(a)
        left = {i for i, q in nb.items() if len(q) == 2}
        while left:
            loop = [left.pop()]
            while n := [j for j in nb[loop[-1]] if j in left]:
                loop.append(n[0])
                left.discard(n[0])
            X = self.V[loop]
            if len(loop) < 8 or abs(X[:, 1].mean()) > .01 or np.ptp(X[:, 1]) < .02:
                continue
            c = X - X.mean(0)
            if sum(np.cross(a, b)[0] for a, b in zip(c, np.roll(c, -1, 0))) < 0:
                loop, c = loop[::-1], c[::-1]
            T = np.vstack([T, np.stack([.34 + c[:, 1] * .4, .27 + c[:, 2] * .4], 1)])
            F.append((loop, list(range(len(T) - len(loop), len(T)))))
            print("STEP mouth", self.name, len(loop), flush=True)
        return T

    def uncovered(self, F, spec, knee):
        """the skin without what lies under the clothes (rest pose), except for one row of faces at the edge"""
        from mathutils.bvhtree import BVHTree
        V, hid = self.V, np.zeros(len(self.V), bool)
        me = bpy.data.meshes.new("t")
        me.from_pydata([tuple(v) for v in V], [], [f for f, _ in F])
        no = [v.normal.copy() for v in me.vertices]
        used = sorted({i for f, _ in F for i in f})
        hip = self.rig.joint("upperleg01.L").z
        for g in spec["wear"]:
            opt = g[1] if len(g) > 1 else {}
            R, _ = MH.fit(g[0], self.raw)
            G = [f for _, f, _ in MH.asset(g[0])["F"]]
            if opt.get("short"):
                G = [f for f in G if R[f][:, 2].mean() > knee]
            tree = BVHTree.FromPolygons([tuple(v) for v in R], G)
            for i in used:
                p = Vector(V[i])
                lap = abs(p.y) < .13 and -.14 < p.z - hip < .05    # between the legs one of the three is enough
                hid[i] = hid[i] or (any if lap else all)((h := tree.ray_cast(p - no[i] * .012, (no[i] + Vector((0, 0, u))).normalized(), .06))[0] is not None and h[1].dot(no[i]) > .2 for u in (0, .9, -.9))
        near = {}
        for f, _ in F:
            for i in f:
                near.setdefault(i, set()).update(f)
        for S in "LR":                                         # never the hands: they come close to trousers and pockets
            w = np.array(self.rig.joint("wrist." + S))
            hid &= np.linalg.norm(np.asarray(V) - w, axis=1) > .20
        deep = {i for i in used if hid[i] and all(hid[j] for j in near[i])}
        return [(f, t) for f, t in F if not all(i in deep for i in f)]

    def printed(self, R, F, T, cone):
        """texture points in true size (0.4 m per tile) for printed cloth: the skirt unrolled as a cone, the top seen from the front and the back"""
        waist = self.rig.joint("upperleg01.L").z + .10
        S = []
        if cone:                                               # how long the cloth is once around, at every height (with the pleats)
            isl = islands([t for _, t in F], len(T))
            low = [i for i, (f, _) in zip(isl, F) if R[f][:, 2].mean() < waist - .1]
            main = max(set(low), key=low.count)
            S = [(f, t) for i, (f, t) in zip(isl, F) if i == main]
            zz = np.array([R[i][2] for f, _ in S for i in f])
            cu, cv = (abs(np.corrcoef(zz, [T[j][q] for _, t in S for j in t])[0, 1]) for q in (0, 1))
            if cu > cv:                                        # drawn lying on its side
                T = np.asarray(T)[:, ::-1]
            U = np.array([T[j][0] for _, t in S for j in t])
            u0, u1 = U.min(), U.max()
            zs, ls = [], []
            for f, t in S:
                for i, j, p, q in zip(f, f[1:] + f[:1], t, t[1:] + t[:1]):
                    du = abs(T[p][0] - T[q][0])
                    if du > 3 * abs(T[p][1] - T[q][1]):
                        zs.append((R[i][2] + R[j][2]) / 2)
                        ls.append(np.linalg.norm(R[i] - R[j]) / du * (u1 - u0) / (2 * math.pi))
            k, r0 = np.polyfit(waist - np.array(zs), ls, 1)
            sl = math.hypot(1, k)
        inside = {tuple(f) for f, _ in S}
        cx = R[:, 0].mean()
        T2, F2 = [], []
        for f, t in F:
            c = R[f].mean(0)
            q = []
            if tuple(f) in inside:
                for i, j in zip(f, t):
                    rho = (r0 / k + waist - R[i][2]) * sl
                    w = 2 * math.pi * (T[j][0] - u0) / (u1 - u0) * k / sl
                    q.append((rho * math.sin(w) / .4, rho * math.cos(w) / .4))
            else:
                s = 1 if c[0] > cx else -1
                for i in f:
                    q.append(((s * R[i][1] + (0 if s > 0 else .17)) / .4, R[i][2] / .4))
            F2.append((f, list(range(len(T2), len(T2) + len(q)))))
            T2 += q
        return np.array(T2), F2

    def vest(self, name, R, Q, F, cols, preview):
        """over the shirt: its trunk without the sleeves"""
        r = self.rig
        sh = np.array(r.joint("upperarm01.L"))
        nk = r.joint("neck01").z
        P = np.concatenate([R, Q], 1).tolist()                 # rest and pose side by side, both are cut along the same line
        keep = [f for f, _ in F if R[f][:, 2].mean() < nk - .035 or abs(R[f][:, 1].mean()) > .075]
        for sg in (1, -1):
            out, cut = [], {}
            for f in keep:
                d = [sg * P[i][1] - sh[1] - .004 - .38 * max(0, sh[2] - P[i][2]) for i in f]
                d = [0 if abs(x) < .004 else x for x in d]     # no slivers
                if max(d) <= 0:
                    out.append(f)
                    continue
                g = []
                for i, j, a, b in zip(f, f[1:] + f[:1], d, d[1:] + d[:1]):
                    if a <= 0:
                        g.append(i)
                    if (a <= 0) != (b <= 0):               # both neighbours get the same point, otherwise the edge frays
                        k = (min(i, j), max(i, j))
                        if k not in cut:
                            x = a / (a - b)
                            P.append([p + (q - p) * x for p, q in zip(P[i], P[j])])
                            cut[k] = len(P) - 1
                        g.append(cut[k])
                if len(g) > 2:
                    out.append(g)
            keep = out
        P = np.array(P)
        R, Q = P[:, :3], P[:, 3:]
        z0 = R[:, 2].min()
        me = bpy.data.meshes.new("t")
        me.from_pydata([tuple(v) for v in Q], [], keep)
        V = Q + np.array([tuple(v.normal) for v in me.vertices]) * .015
        T = np.stack([.5 + R[:, 1] / .7, (R[:, 2] - z0) / .7], 1)
        t = {"diffuse": os.path.join(TEX, "vest_d.png")}
        ob = mesh_object(name + "_vest", V, T, [(f, f) for f in keep], material("vest", t, False, .75, preview), cols=cols)
        q = bmesh.new()                                        # the points of the cut are there twice
        q.from_mesh(ob.data)
        bmesh.ops.remove_doubles(q, verts=q.verts[:], dist=1e-5)
        q.to_mesh(ob.data)
        q.free()
        self.obs.append((ob, "cloth", 0))


def look(obs, out, cams, res=(700, 1000)):
    """preview picture"""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        pr.compute_device_type = "OPTIX"
        pr.get_devices()
        for q in pr.devices:
            q.use = q.type == "OPTIX"
        sc.cycles.device = "GPU"
    except Exception as e:
        print(e)
    sc.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.55, .65, .8, 1)
    sc.world = w
    s = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    s.data.energy, s.data.angle = 4, .03
    s.rotation_euler = (math.radians(48), 0, math.radians(35 + 90))
    bpy.context.collection.objects.link(s)
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, min(0, *(v.co.z for o, _, _ in obs for v in o.data.vertices))))
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    bpy.context.collection.objects.link(c)
    sc.camera = c
    sc.render.resolution_x, sc.render.resolution_y = res
    fs = []
    for i, (p, t, fov) in enumerate(cams):
        c.location = p
        c.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
        c.data.angle = math.radians(fov)
        sc.render.filepath = f"{out}_{i}.png"
        bpy.ops.render.render(write_still=True)
        fs.append(sc.render.filepath)
    return fs


# ---------------------------------------------------------------- one texture and four models per person

LODS = (2400, 850, 170)


def link(ob):
    bpy.context.collection.objects.link(ob)
    return ob


def apply(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    ob.data = me


def count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def wrinkles(P, ob, seed, much=1):
    """folds of the cloth where it bends and hangs, as real shape; they end up in the normal map"""
    from mathutils import noise
    r, k = P.rig, P.pose.k
    F = []
    for s, sg in (("L", 1), ("R", -1)):
        sh, el, wr = r.at("upperarm01." + s), r.at("lowerarm01." + s), r.at("wrist." + s)
        hip, kn, an = r.at("upperleg01." + s), r.at("lowerleg01." + s), r.at("foot." + s)
        chest = r.m("spine02").to_3x3()
        F += [(sh + chest @ Vector((0, -.03 * sg, -.05)), .17, chest @ Vector((0, .75 * sg, .65)), .030, .0060),        # out of the armpit
              (el, .10, (wr - el).normalized() + (sh - el).normalized() * -.3, .026, .0050),
              (sh.lerp(el, .55), .12, el - sh, .040, .0035),
              (hip + Vector((.07, 0, -.04)), .15, Vector((.25, -.35 * sg, .9)), .032, .0050),
              (kn, .15, an - hip, .036, .0055), (an + Vector((0, 0, .07)), .13, an - kn, .030, .0065)]
    b = r.at("spine04")
    F += [(b + Vector((.10, 0, .0)), .22, Vector((.1, .25, 1)), .050, .0045), (b + Vector((-.10, 0, .03)), .22, Vector((0, -.2, 1)), .045, .0060)]
    F = [(c, R * k, Vector(d).normalized(), w * k, h) for c, R, d, w, h in F]
    o0 = Vector((seed * 3.1, seed * 1.7, 0))
    me = ob.data
    n = len(me.vertices)
    co, no = np.empty(n * 3, np.float32), np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", no)
    co, no = co.reshape(-1, 3).astype(float), no.reshape(-1, 3)
    N = noise.noise
    V = [Vector(c) + o0 for c in co]
    o = np.array([.0030 * N(Vector((q.x * 13, q.y * 13, q.z * 5))) + .0013 * N(q * 34) for q in V])
    R1, R2, R3 = np.zeros(n), np.zeros(n), np.zeros(n)
    done = np.zeros(n, bool)
    for p, R, d, w, h in F:
        e = co - np.array(p)
        f = 1 - np.linalg.norm(e, axis=1) / R
        ix = np.nonzero(f > 0)[0]
        for i in ix[~done[ix]]:
            q = V[i]
            R1[i], R2[i], R3[i] = N(q * 9), N(q * 27), abs(N(q * 7 + Vector((9, 2, 4))))
        done[ix] = True
        f = f[ix]
        f = f * f * (3 - 2 * f)
        t = e[ix] @ np.array(d) / w + 1.3 * R1[ix] + .35 * R2[ix]
        o[ix] += h * f * (1 - 2 * np.abs(np.sin(t * math.pi)) ** .65) * (.35 + 1.3 * R3[ix])
    me.vertices.foreach_set("co", (co + no * o[:, None] * much).astype(np.float32).ravel())
    me.update()


def lower(ob, want, keep=None):
    n = count(ob)
    if want and n > want:
        m = ob.modifiers.new("d", "DECIMATE")
        m.ratio = want / n
        if keep:
            g = ob.vertex_groups.new(name="keep")
            for v in ob.data.vertices:
                g.add([v.index], keep(v.co), "REPLACE")
            m.vertex_group, m.vertex_group_factor = "keep", 1.0
        apply(ob)
        ob.vertex_groups.clear()


def atlas(P, lows):
    """texture points "Atlas" for all pieces together, every island as large as it deserves"""
    V, F, T, own = [], [], [], []
    neck = P.rig.at("neck02")
    hands = [P.rig.at("wrist." + s) for s in "LR"]
    for ob, kind in lows:
        me = ob.data
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers["UVMap"].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2).astype(np.float64)
        co = np.array([tuple(v.co) for v in me.vertices])
        ids, key = [], {}
        at = {}
        for lp, t in zip(me.loops, uv):                        # with a tolerance: rounded values of a subdivided mesh fall apart
            k = next((k for a, b, k in at.setdefault(lp.vertex_index, []) if abs(a - t[0]) + abs(b - t[1]) < .0008), None)
            if k is None:
                k = key[len(key)] = len(key)
                at[lp.vertex_index].append((t[0], t[1], k))
            ids.append(k)
        faces = [[ids[i] for i in p.loop_indices] for p in me.polygons]
        groups = {}
        for i, p in zip(islands(faces, len(key)), me.polygons):
            groups.setdefault(i, []).append(p)
        for ps in groups.values():
            li = [i for p in ps for i in p.loop_indices]
            a3 = sum(p.area for p in ps)
            a2 = 0.0
            for p in ps:
                q = uv[list(p.loop_indices)]
                a2 += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])) / 2
            c = Vector(np.mean([tuple(p.center) for p in ps], 0))
            f = {"cloth": 1.0, "shoe": .9, "eye": 1.8, "hair": 1.0, "prop": .8, "body": 1.1}[kind]
            if kind == "body" and (c - neck).length < .22 and c.z > neck.z - .05:
                f = FACE
            elif kind == "body" and min((c - h).length for h in hands) < .16:
                f = 1.5
            if P.spec.get("density"):
                f = P.spec["density"](ob, kind)
            s = f * math.sqrt(a3 / max(a2, 1e-9))
            uv[li] = (uv[li] - uv[li].mean(0)) * s
        o = len(V)
        V += co.tolist()
        for p in me.polygons:
            F.append([o + i for i in p.vertices])
        T.append(uv)
        own.append(len(uv))
    me = bpy.data.meshes.new("pack")
    me.from_pydata(V, [], F)
    me.uv_layers.new(name="Atlas").data.foreach_set("uv", np.concatenate(T).astype(np.float32).ravel())
    ob = link(bpy.data.objects.new("pack", me))
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=.0032, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    q = np.empty(sum(own) * 2, np.float32)
    ob.data.uv_layers["Atlas"].data.foreach_get("uv", q)
    bpy.data.objects.remove(ob, do_unlink=True)
    q = q.reshape(-1, 2)
    k = 0
    for (ob, _), n in zip(lows, own):
        a = ob.data.uv_layers.new(name="Atlas")
        a.data.foreach_set("uv", q[k:k + n].ravel())
        k += n
        ob.data.uv_layers.active = a
        a.active_render = True


def image(name, data=False, fill=(0, 0, 0, 1)):
    im = bpy.data.images.new(name, SIZE, SIZE, alpha=False, float_buffer=data)
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    im.pixels.foreach_set(np.tile(np.array(fill, np.float32), SIZE * SIZE))
    return im


def bake(low, hi, im, kind, node, samples=1):
    """kind: EMIT / NORMAL / AO of `hi` (or of `low` itself) into the texture of `low`"""
    sc = bpy.context.scene
    sc.cycles.samples = samples
    undo = []
    for ob in {low, hi or low}:
        for m in ob.data.materials:
            nt = m.node_tree
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            nt.links.new(nt.nodes[node].outputs[0], out.inputs[0])
            t = nt.nodes.get("TARGET") or nt.nodes.new("ShaderNodeTexImage")
            t.name, t.image = "TARGET", im
            nt.nodes.active = t
    bpy.ops.object.select_all(action="DESELECT")
    hide = [o for o in bpy.data.objects if o not in (low, hi)] if kind != "AO" else []
    for o in hide:
        o.hide_render = True
    if hi:
        hi.hide_render = False
        hi.select_set(True)
    low.hide_render = False
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    k = dict(cage_extrusion=.013, max_ray_distance=.030) if hi else {}
    if kind == "NORMAL":
        k["normal_space"] = "TANGENT"
    t0 = time.time()
    bpy.ops.object.bake(type=kind, use_selected_to_active=bool(hi), use_clear=False, margin=5, margin_type="EXTEND", **k)
    print("STEP   ", low.name, kind, node, round(time.time() - t0, 1), flush=True)
    for o in hide:
        o.hide_render = False


def gpu():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.use_denoising = False
    if os.environ.get("BAKE_CPU"):                             # faster while several editors share the graphics card
        sc.cycles.device = "CPU"
        return
    pr = bpy.context.preferences.addons["cycles"].preferences
    pr.compute_device_type = "OPTIX"
    pr.get_devices()
    for q in pr.devices:
        q.use = q.type == "OPTIX"
    sc.cycles.device = "GPU"


def export(P, pairs, body, info, tail=""):
    """the models of a figure as they stand now, every piece with its reduced versions"""
    name, lods, prefix = P.name, P.spec.get("lods", LODS), P.spec.get("prefix", "")
    for part in P.spec.get("part") or {"": None}:
        place = P.pose.place[part] if part else None
        tris = []
        for lod, want in enumerate((0,) + tuple(lods)):
            obs = []
            for low, _, kind in pairs:
                if low.get("part", "") != part or lod >= 2 and low["small"] or lod == 3 and kind == "eye":
                    continue
                o = link(low.copy())
                o.data = low.data.copy()
                if lod == 3:
                    o.data.materials.clear()
                    o.data.materials.append(body)
                obs.append(o)
            bpy.ops.object.select_all(action="DESELECT")
            for o in obs:
                o.select_set(True)
            obs.sort(key=lambda o: o.data.materials[0].name != "Body")
            bpy.context.view_layer.objects.active = obs[0]
            if len(obs) > 1:
                bpy.ops.object.join()
            o = bpy.context.view_layer.objects.active
            o.name = prefix + (part or name) + tail
            lower(o, want)
            if place:
                o.data.transform(place)
            o.data.name = prefix + (part or name) + tail
            o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
            o.data.color_attributes.active_color = o.data.color_attributes["Col"]
            tris.append(count(o))
            f = os.path.join(OUT, prefix + (part or name) + tail + (f"_lod{lod}" if lod else "") + ".fbx")
            bpy.ops.object.select_all(action="DESELECT")
            o.select_set(True)
            bpy.ops.export_scene.fbx(filepath=f, use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True, mesh_smooth_type="FACE",
                                     add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR", use_triangles=True)
            if lod == 0:
                box_ = [round(x, 3) for x in (*np.min([tuple(v.co) for v in o.data.vertices], 0), *np.max([tuple(v.co) for v in o.data.vertices], 0))]
            bpy.data.objects.remove(o, do_unlink=True)
        info[prefix + (part or name) + tail] = tris
    return box_


def moves(P, pairs, poses):
    """the finished figure in other poses (same texture): yields after each one"""
    from mathutils.kdtree import KDTree
    keep = []
    for low, _, _ in pairs:
        n = len(low.data.vertices)
        co = np.empty(n * 3, np.float32)
        low.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        W = np.zeros((n, len(P.rig.names)))
        if low.name in P.bind:
            X, w = P.bind[low.name]
            X = P.rig.skin(X, w, P.M)
            kd = KDTree(len(X))
            for i, x in enumerate(X):
                kd.insert(x, i)
            kd.balance()
            for i, c in enumerate(co):
                for _, j, d in kd.find_n(c, 3):
                    W[i] += w[j] / (d + 1e-4)
            W /= W.sum(1, keepdims=True)
        else:                                                  # hats
            W[:, P.rig.names.index("head")] = 1
        T = np.einsum("vb,bij->vij", W, P.M)
        keep.append((low, W, np.einsum("vij,vj->vi", np.linalg.inv(T), np.c_[co, np.ones(n)])))
    for f in poses:
        P.rig.turn, P.rig.mats = {}, {}
        f(P.pose)
        M = P.rig.matrices()
        lo = 9
        out = []
        for low, W, X in keep:
            q = np.einsum("vij,vj->vi", np.einsum("vb,bij->vij", W, M), X)[:, :3]
            out.append((low, q))
        lo = min(q[:, 2].min() for _, q in out)
        for low, q in out:
            q[:, 2] -= lo
            low.data.vertices.foreach_set("co", q.astype(np.float32).ravel())
            low.data.update()
        yield


def make(P, seed):
    gpu()
    name = P.name
    head = P.rig.at("head")
    wr = [P.rig.at("finger3-1." + s) for s in "LR"]
    cloth = [o for o, k, _ in P.obs if k == "cloth"]
    ws = {o: math.sqrt(sum(p.area for p in o.data.polygons)) for o in cloth}
    pairs, lows = [], []
    t0 = time.time()
    say = lambda *a: print("STEP", name, round(time.time() - t0), *a, flush=True)      # noqa: E731
    for ob, kind, want in P.obs:
        hi = None
        if kind == "cloth":
            want = round(3300 * ws[ob] / sum(ws.values()))
        if kind == "cloth" and count(ob) < 9000:              # round knees and elbows for both, otherwise the rays of the baking miss
            ob.modifiers.new("u", "SUBSURF").levels = 1
            ob.modifiers["u"].uv_smooth = "PRESERVE_BOUNDARIES"
            apply(ob)
        if kind == "body" and P.spec.get("round", lambda o: False)(ob):      # seen from close by: no corners in the outline
            ob.modifiers.new("u", "SUBSURF").levels = 1
            ob.modifiers["u"].uv_smooth = "PRESERVE_BOUNDARIES"
            apply(ob)
        if kind in ("cloth", "body", "shoe"):
            hi = link(ob.copy())
            hi.data = ob.data.copy()
            hi.name = ob.name + "_hi"
        if kind == "cloth":
            n = count(hi)
            hi.modifiers.new("u", "SUBSURF").levels = 0 if n > 40000 else 1 if n > 9000 else 2
            hi.modifiers["u"].uv_smooth = "PRESERVE_BOUNDARIES"
            apply(hi)
            wrinkles(P, hi, seed, .3 if ob.name.endswith("_vest") else 1)
            hi.data.polygons.foreach_set("use_smooth", [True] * len(hi.data.polygons))
        near = None
        if kind == "body":
            def near(c):
                f = (c - head).length
                if f < .20 and c.x > head.x - .01:
                    return .25
                return .45 if min((c - w).length for w in wr) < .12 else 1.0
        lower(ob, want, near)
        lows.append((ob, kind))
        pairs.append((ob, hi, kind))
    say('models')
    atlas(P, lows)
    say('atlas')
    col, nrm, alp, ao = image(name + "_c"), image(name + "_nn", True, (.5, .5, 1, 1)), image(name + "_a", True, (0, 0, 0, 1)), image(name + "_ao", True, (1, 1, 1, 1))
    for low, hi, kind in pairs:
        bake(low, hi, col, "EMIT", "EMIT")
        bake(low, hi, nrm, "NORMAL", "BSDF", 4)
        if any(m["alpha"] for m in low.data.materials):
            bake(low, None, alp, "EMIT", "ALPHA")
    for low, hi, kind in pairs:
        if hi:
            bpy.data.objects.remove(hi, do_unlink=True)
    for low, _, kind in pairs:
        bake(low, None, ao, "AO", "BSDF", 40)
    say('baked')
    px = {}
    for k, im in (("c", col), ("n", nrm), ("a", alp), ("o", ao)):
        q = np.empty(SIZE * SIZE * 4, np.float32)
        im.pixels.foreach_get(q)
        px[k] = q.reshape(SIZE, SIZE, 4)
    cut = np.any([m["alpha"] for low, _, _ in pairs for m in low.data.materials])
    px["c"][..., 3] = px["a"][..., 0]
    px["n"][..., 2] = np.clip(px["o"][..., 0], 0, 1)
    px["n"][..., 3] = 1                                        # gloss, only changed by a detail
    if P.spec.get("detail"):
        P.spec["detail"](sys.modules[__name__], P, pairs, px)
    for k, nm in (("c", "C"), ("n", "N")):
        im = bpy.data.images.new("save_" + nm, SIZE, SIZE, alpha=True, float_buffer=False)
        im.colorspace_settings.name = "Non-Color"
        im.alpha_mode = "CHANNEL_PACKED"
        im.pixels.foreach_set(px[k].ravel())
        im.filepath_raw = os.path.join(OUT, f"T_{name}_{nm}.png")
        im.file_format = "PNG"
        im.save()

    # ---- the models
    body, hair = bpy.data.materials.get("Body") or bpy.data.materials.new("Body"), bpy.data.materials.get("Cut") or bpy.data.materials.new("Cut")
    rough = {"body": .58, "cloth": .86, "shoe": .5, "eye": .12, "hair": .62, "prop": .8}
    for low, _, kind in pairs:
        me = low.data
        c = np.empty(len(me.loops) * 4, np.float32)
        me.color_attributes["Col"].data.foreach_get("color", c)
        c = c.reshape(-1, 4)
        c[:, 3] = rough[kind]
        me.color_attributes["Col"].data.foreach_set("color", c.ravel())
        alpha = any(m["alpha"] for m in me.materials)
        me.materials.clear()
        me.materials.append(hair if alpha else body)
        me.uv_layers.remove(me.uv_layers["UVMap"])
        for a in ("Mul", "Pre"):
            me.color_attributes.remove(me.color_attributes[a])
        low["small"] = kind == "hair" and ("brow" in low.name or "lash" in low.name)
    info = {}
    box_ = export(P, pairs, body, info)
    for k, _ in enumerate(moves(P, pairs, P.spec.get("cycle", ()))):
        export(P, pairs, body, info, f"_w{k}")
    json.dump({"tris": info, "box": box_, "top": P.spec["cols"][0], "low": P.spec["cols"][1]}, open(os.path.join(OUT, name + ".json"), "w"), indent=1)
    print("PERSON", name, info, box_, flush=True)


def main():
    import people_figures as PF
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = [n for a in args if not a.startswith("--") for n in a.split(",")] or list(PF.PEOPLE)
    prev = os.path.join(os.path.dirname(HERE), "Saved", "Overhaul", "people", "prev")
    for n in names:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for b in (bpy.data.images, bpy.data.meshes, bpy.data.materials):
            for x in list(b):
                b.remove(x)
        spec = dict(PF.PEOPLE[n], Pose=PF.Pose)
        p = Person(n, spec, "--look" in args)
        if "--look" in args:
            h = max(max(v.co.z for v in o.data.vertices) for o, _, _ in p.obs)
            look(p.obs, os.path.join(prev, n), [((4.2, 1.2, 1.4), (0, 0, h * .5), 36), ((-3.0, -3.0, 1.5), (0, 0, h * .5), 36), ((1.0, .35, h - .1), (0.02, 0, h - .15), 32)])
        else:
            make(p, list(PF.PEOPLE).index(n))


if __name__ == "__main__":
    main()
