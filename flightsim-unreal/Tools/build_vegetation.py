"""Builds the tropical plant set in Blender and exports one FBX per plant and level of detail.

Run:  blender -b -P Tools/build_vegetation.py -- <out_dir> [names ...]      (after make_leaf_sprites.py and make_veg_cards.py)

Origin at the foot of each plant, Z up, metres. A tree grows by space colonisation: lobes of the crown pull the branches out of the
trunk, so forks, thickness and gaps follow the crown. Twig cards (T_Card_*, about 100 scanned leaves each) sit at the branch ends.
Normals point out of the lobe and the crown, so the crown is lit like a volume; vertex colour: R = light that reaches the spot (dark
inside and below), G = random shade per twig, B = flutter in the wind.
lod1/, lod2/, lod3/ hold the reduced models (same seed, same crown), lods.json the distances at which they take over;
build_level.py (import_vegetation) attaches them. Material slot names tell it which material to use.
SM_GC_* are the small close-up ground cover pieces (landscape grass, around the camera only).
"""
import json
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
_args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = _args[0] if _args else os.path.join(HERE, "out", "vegmesh")
ONLY = _args[1:]
os.makedirs(OUT, exist_ok=True)
CARDS = json.load(open(os.path.join(HERE, "out", "veg", "cards.json")))


def reset():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def clip_poly(poly, y, keep_low):
    """convex polygon cut at height y"""
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ia, ib = (a[1] <= y) == keep_low, (b[1] <= y) == keep_low
        if ia:
            out.append(a)
        if ia != ib:
            t = (y - a[1]) / (b[1] - a[1])
            out.append((a[0] + (b[0] - a[0]) * t, y))
    return out


def fewer(hull, n):
    """outline with n corners that still contains everything (same rule as make_veg_cards.outline)"""
    hull = [tuple(p) for p in hull]
    while len(hull) > n:
        best, m = None, len(hull)
        for i in range(m):
            p0, p1, p2, p3 = (np.array(hull[(i + k) % m]) for k in range(4))
            d1, d2, r = p1 - p0, p2 - p3, p2 - p1
            det = d1[0] * d2[1] - d1[1] * d2[0]
            if abs(det) < 1e-9:
                continue
            t = (r[0] * d2[1] - r[1] * d2[0]) / det
            q = p1 + d1 * t
            area = abs((p2[0] - p1[0]) * (q[1] - p1[1]) - (p2[1] - p1[1]) * (q[0] - p1[0])) / 2
            if t < 0 or (q < 0).any() or (q > 1).any():      # outside its cell the neighbour's leaves would show
                continue
            if best is None or area < best[0]:
                best = (area, i, tuple(q))
        if best is None:
            break
        _, i, q = best
        i1, i2 = (i + 1) % m, (i + 2) % m
        hull = [q if k == i1 else p for k, p in enumerate(hull) if k != i2]
    return hull


class Builder:
    """Collects faces with UVs, normals and vertex colours per material."""

    def __init__(self):
        self.v, self.f, self.uv, self.n, self.c, self.m, self.slots = [], [], [], [], [], [], []

    def slot(self, mat):
        if mat not in self.slots:
            self.slots.append(mat)
        return self.slots.index(mat)

    def face(self, verts, uvs, mat, normals=None, cols=None):
        base = len(self.v)
        self.v += [tuple(p) for p in verts]
        self.f.append(tuple(range(base, base + len(verts))))
        self.uv += [tuple(u) for u in uvs]
        if normals is None:
            a, b, c = Vector(verts[0]), Vector(verts[1]), Vector(verts[2])
            nn = (b - a).cross(c - a)
            normals = [nn.normalized() if nn.length > 1e-9 else Vector((0, 0, 1))] * len(verts)
        self.n += [tuple(x) for x in normals]
        self.c += cols if cols else [(1.0, 0.5, 0.0)] * len(verts)
        self.m.append(self.slot(mat))

    def smooth(self, path, radii, mat, segs=8, v_scale=1.0, shape=None, cols=None, soil=None):
        """tube along a curve through the points, one more ring between each two: no kinks from near"""
        P = [Vector(p) for p in path]
        if len(P) < 3:
            return self.tube(path, radii, mat, segs, v_scale, shape, cols, soil)
        p2, r2, c2, s2 = [], [], [], []
        for i in range(len(P) - 1):
            a, b_, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
            p2 += [b_, (b_ + c) * 0.5625 - (a + d) * 0.0625]
            r2 += [radii[i], (radii[i] + radii[i + 1]) / 2]
            if cols:
                c2 += [cols[i], (cols[i] + cols[i + 1]) / 2]
            if soil:
                s2 += [soil[i], (soil[i] + soil[i + 1]) / 2]
        self.tube(p2 + [P[-1]], r2 + [radii[-1]], mat, segs, v_scale, shape, c2 + [cols[-1]] if cols else None, s2 + [soil[-1]] if soil else None)

    def tube(self, path, radii, mat, segs=8, v_scale=1.0, shape=None, cols=None, soil=None):
        """Generalised cylinder along a list of points. UV in metres: a whole number of texture repeats around, so there is no seam.
        shape(angle, distance along) -> factor on the radius; cols: one value of light per point; soil: per point 0..1 how much sand or
        earth lies on it (vertex colour G from 0.5 up, bark_material paints it in the colour of the ground)"""
        path = [Vector(p) for p in path]
        n = len(path)
        around = max(1, round(2 * math.pi * max(radii) / 0.9)) if v_scale == 1.0 else 1
        rings, acc = [], 0.0
        u = None
        for i, p in enumerate(path):
            t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
            if u is None:
                a = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
                u = t.cross(a).normalized()
            u = (u - t * u.dot(t)).normalized()          # carried along the path: the bark does not twist
            w = t.cross(u).normalized()
            if i:
                acc += (p - path[i - 1]).length
            ring = []
            for k in range(segs + 1):
                ang = 2 * math.pi * (k % segs) / segs
                d = u * math.cos(ang) + w * math.sin(ang)
                r = radii[i] * (shape(ang, acc) if shape else 1.0)
                nd = d
                if soil:                             # a mound faces up, not sideways
                    lo, hi = max(i - 1, 0), min(i + 1, n - 1)
                    nd = (d * (path[hi] - path[lo]).length + t * (radii[lo] - radii[hi])).normalized()
                ring.append((p + d * r, (k / segs * around, acc * v_scale), nd))
            rings.append((ring, cols[i] if cols else 1.0, 0.5 + 0.5 * soil[i] if soil else 0.5))
        for (a, ca, ga), (b, cb, gb) in zip(rings, rings[1:]):
            for k in range(segs):
                q = (a[k], a[k + 1], b[k + 1], b[k])
                self.face([x[0] for x in q], [x[1] for x in q], mat, [x[2] for x in q],
                          [(ca, ga, 0.0), (ca, ga, 0.0), (cb, gb, 0.0), (cb, gb, 0.0)])

    def sphere(self, center, r, mat, seg=4, around=6, age=0.5):
        rings = []
        for i in range(seg + 1):
            th = math.pi * i / seg
            rings.append([Vector((math.sin(th) * math.cos(2 * math.pi * k / around), math.sin(th) * math.sin(2 * math.pi * k / around), -math.cos(th))) for k in range(around + 1)])
        c = Vector(center)
        for i in range(seg):
            for k in range(around):
                q = [rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]]
                uv = [(k / around, i / seg), ((k + 1) / around, i / seg), ((k + 1) / around, (i + 1) / seg), (k / around, (i + 1) / seg)]
                if i == 0:
                    q, uv = q[1:], uv[1:]
                elif i == seg - 1:
                    q, uv = q[:3], uv[:3]
                self.face([c + d * r for d in q], uv, mat, q, [(0.75, age, 0.0)] * len(q))

    def card(self, atlas, cell, M, size, shade, corners=8, droop=0.0, rnd=0.5, flutter=1.0, squash=1.0, fold=0.0):
        """one twig: M = base at the origin, along +Y, face to +Z; `fold`: bent along its stem like an open book, so it is never a line from the side. shade(point, card normal) -> (normal, light)"""
        info = CARDS[atlas][cell]
        u0, v0, u1, v1 = info["uv"]
        hull = fewer(info["hull"], corners)
        parts = [hull] if not droop else [clip_poly(hull, 0.45, True), clip_poly(hull, 0.45, False)]
        if fold:
            flip = [(y, x) for x, y in hull]
            parts = [[(x, y) for y, x in clip_poly(flip, 0.5, low)] for low in (True, False)]
        cn = (M.to_3x3() @ Vector((0, 0, 1))).normalized()
        y0 = 0.5 if cell == "ball" else 0.0
        for poly in parts:
            if len(poly) < 3:
                continue
            P, N, C, UV = [], [], [], []
            for x, y in poly:
                p = M @ Vector(((x - 0.5) * size, (y - y0) * size * squash, -droop * max(0.0, y - 0.45) ** 1.5 * size - fold * abs(x - 0.5) * size))
                n, light = shade(p, cn)
                P.append(p)
                N.append(n)
                C.append((light, rnd, flutter * (0.3 + 0.7 * y)))
                UV.append((u0 + (u1 - u0) * x, v0 + (v1 - v0) * y))
            self.face(P, UV, "M_Card" + atlas, N, C)

    def gather(self, near=0.55, reach=None):
        """for the models without branches: a sprig on its own hung in the sky beside its bush. From the middle outwards every one that lies further from
        the others than `near` of its size is moved in until it touches them; what sits on it comes along. `reach`: (radius, height) of the full model,
        the larger sprigs of the far ones stuck out two metres further"""
        cards = [f for i, f in enumerate(self.f) if self.slots[self.m[i]].startswith("M_Card")]
        if len(cards) < 2:
            return
        V = np.asarray(self.v, np.float64)
        if reach:
            for f in cards:
                q = V[list(f)]
                far = np.hypot(q[:, 0], q[:, 1])
                k = int(far.argmax())
                q[:, :2] -= q[k, :2] * max(0.0, 1 - reach[0] / max(far[k], 1e-6))
                q[:, 2] -= max(0.0, q[:, 2].max() - reach[1])
                V[list(f)] = q
        C = np.array([V[list(f)].mean(0) for f in cards])
        S = np.array([np.linalg.norm(V[list(f)][:, None] - V[list(f)][None], axis=2).max() for f in cards])
        first = int(np.linalg.norm(C - np.median(C, 0), axis=1).argmin())
        shift, done = np.zeros_like(C), np.zeros(len(C), bool)
        done[first] = True
        best, to = np.linalg.norm(C - C[first], axis=1), np.full(len(C), first)
        for _ in range(len(C) - 1):
            i = int(np.where(done, np.inf, best).argmin())
            j = to[i]
            shift[i] = shift[j]
            d, far = C[i] - C[j], near * 0.5 * (S[i] + S[j])
            if best[i] > far:
                shift[i] = shift[j] - d * (1 - far / best[i])
            done[i] = True
            e = np.linalg.norm(C - C[i], axis=1)
            to[e < best], best = i, np.minimum(e, best)
        for f, d in zip(cards, shift):
            for k in f:
                self.v[k] = tuple(V[k] + d)
        n = np.linalg.norm(shift, axis=1)
        print(f"gathered {int((n > 1e-6).sum())} of {len(cards)} sprigs, up to {n.max():.2f} m")

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def export(self, name, sub=""):
        me = bpy.data.meshes.new(name)
        # triangles only, and none without area: one twig outline with two corners in the same spot, and the engine refused the whole model
        # ("polygon edges with no associated triangles") and kept an empty LOD 0 (kapok, rain tree C, bush B, thicket B)
        V, tri, own = np.asarray(self.v, np.float64), [], []
        for i, f in enumerate(self.f):
            for k in range(1, len(f) - 1):
                t = (f[0], f[k], f[k + 1])
                e = [np.linalg.norm(V[t[q]] - V[t[(q + 1) % 3]]) for q in range(3)]
                if min(e) > 1e-4 and np.linalg.norm(np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])) > 1e-7:
                    tri.append(t)
                    own.append(i)
        loops = np.asarray(tri).ravel()
        me.from_pydata(self.v, [], tri)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(self.uv, np.float32)[loops].ravel())
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        ca.data.foreach_set("color", np.asarray([(*c, 1.0) for c in self.c], np.float32)[loops].ravel())
        for s in self.slots:
            me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
        me.polygons.foreach_set("material_index", [self.m[i] for i in own])
        me.polygons.foreach_set("use_smooth", [True] * len(tri))
        me.update()
        me.normals_split_custom_set([self.n[i] for i in loops])
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, sub, f"{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                                 apply_unit_scale=True, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR")
        bpy.data.objects.remove(ob, do_unlink=True)


# ------------------------------------------------------------------------------ trees ---

class Lobe:
    def __init__(self, c, r, rz=None):
        self.c, self.r, self.rz = Vector(c), r, rz or r

    def rel(self, p):
        return Vector(((p.x - self.c.x) / self.r, (p.y - self.c.y) / self.r, (p.z - self.c.z) / self.rz))


class Tree:
    """trunk to the fork, then branches that grow towards the lobes of the crown"""

    def __init__(self, rnd, fork, lobes, r0, lean=(0, 0), step=0.6, start=(0, 0, 0), per_lobe=34, wobble=0.045, tip=0.012):
        self.rnd, self.lobes, self.r0 = rnd, lobes, r0
        nr = np.random.default_rng(rnd.randrange(1 << 30))
        pos, par = [Vector(start)], [-1]
        n = max(2, int(fork / step))
        w = Vector((0, 0, 0))
        for i in range(1, n + 1):
            w += Vector((rnd.gauss(0, wobble), rnd.gauss(0, wobble), 0)) * step
            t = i / n
            pos.append(Vector(start) + Vector((lean[0] * t * t, lean[1] * t * t, fork * t)) + w)
            par.append(i - 1)
        self.trunk = n + 1
        A = []
        for L in lobes:
            q = nr.normal(size=(per_lobe, 3))
            q /= np.linalg.norm(q, axis=1, keepdims=True)
            q *= nr.uniform(0.15, 1.0, (per_lobe, 1)) ** 0.5
            A.append(q * (L.r, L.r, L.rz) + np.array(L.c))
        A = np.concatenate(A)
        P = np.array([tuple(p) for p in pos])
        PAR = list(par)
        first = n          # branches leave from the upper trunk only
        near, idx = np.full(len(A), 1e9), np.zeros(len(A), int)
        fresh = np.arange(max(0, first - 3), len(P))
        kill = 1.15 * step
        for _ in range(160):
            if len(A) == 0:
                break
            D = np.linalg.norm(A[:, None] - P[None, fresh], axis=2)
            k = D.argmin(1)
            dm = D[np.arange(len(A)), k]
            better = dm < near
            near[better], idx[better] = dm[better], fresh[k[better]]
            keep = near > kill
            A, near, idx = A[keep], near[keep], idx[keep]
            if len(A) == 0:
                break
            new = []
            for j in np.unique(idx):
                d = A[idx == j] - P[j]
                d = (d / np.linalg.norm(d, axis=1, keepdims=True)).sum(0)
                back = P[j] - P[PAR[j]] if PAR[j] >= 0 else np.array((0, 0, 1.0))
                d = d / max(np.linalg.norm(d), 1e-6) + 0.45 * back / max(np.linalg.norm(back), 1e-6) + nr.normal(0, 0.16, 3)
                new.append((P[j] + d / np.linalg.norm(d) * step, j))
            fresh = np.arange(len(P), len(P) + len(new))
            P = np.concatenate([P, np.array([x[0] for x in new])])
            PAR += [int(x[1]) for x in new]
            if len(P) > 6000:
                break
        self.P, self.par = [Vector(p) for p in P], PAR
        for _ in range(2):       # growth turns in steps of up to 90 degrees; near the camera that was a mitred corner in the branch
            big = [0.0] * len(self.P)
            for i in range(len(self.P) - 1, 0, -1):
                big[i] += 1.0
                big[PAR[i]] += big[i]
            heir = [-1] * len(self.P)
            for i, q in enumerate(PAR):
                if q >= 0 and (heir[q] < 0 or big[i] > big[heir[q]]):
                    heir[q] = i
            old = list(self.P)
            for i in range(self.trunk, len(old)):
                if heir[i] >= 0:
                    self.P[i] = old[i] * 0.5 + (old[PAR[i]] + old[heir[i]]) * 0.25
        N = len(self.P)
        self.kids = [[] for _ in range(N)]
        for i, q in enumerate(PAR):
            if q >= 0:
                self.kids[q].append(i)
        a = np.zeros(N)
        for i in range(N - 1, -1, -1):
            a[i] = 1.0 if not self.kids[i] else sum(a[j] for j in self.kids[i])
        self.r = [tip + (r0 - tip) * (x / a[0]) ** 0.46 for x in a]
        self.r = [v * (1 - 0.30 * min(1.0, v / r0 / 0.8) ** 2) for v in self.r]         # what leaves the fork is thinner than the trunk below it
        for i in range(self.trunk):          # the trunk tapers all the way up; from the load alone it was a pipe as thick at the fork as at the foot
            self.r[i] = r0 * (1.06 - 0.44 * (i / self.trunk) ** 0.7)
        self.load = a
        c = sum((L.c for L in lobes), Vector()) / len(lobes)
        self.centre = c - Vector((0, 0, 0.25 * max(L.r for L in lobes)))
        self.reach = max((L.c - self.centre).length + L.r for L in lobes)
        self.zlo, self.zhi = min(L.c.z - L.rz for L in lobes), max(L.c.z + L.rz for L in lobes)

    def light(self, p):
        """how much sky a spot in the crown sees: dark inside the lobes, between them and at the bottom"""
        deep = sum(max(0.0, 1.05 - L.rel(p).length) for L in self.lobes)
        h = (p.z - self.zlo) / max(self.zhi - self.zlo, 0.1)
        out = min(1.0, (p - self.centre).length / self.reach)
        return max(0.36, min(1.0, (1.0 - 0.62 * min(1.0, deep)) * (0.55 + 0.45 * max(0.0, min(1.0, h))) * (0.55 + 0.55 * out)))

    def shade(self, p, cn):
        L = min(self.lobes, key=lambda q: q.rel(p).length)
        a, b = L.rel(p), p - self.centre
        n = a.normalized() * 0.95 + b.normalized() * 0.4 + Vector((0, 0, 0.3)) if a.length > 1e-3 and b.length > 1e-3 else Vector((0, 0, 1))
        cn = cn if cn.dot(n) > 0 else -cn
        return (n.normalized() + cn * 0.2).normalized(), self.light(p)

    def shade_leafy(self, p, cn):
        """near by every sprig catches the light its own way"""
        n, light = self.shade(p, cn)
        return (n + (cn if cn.dot(n) > 0 else -cn) * 0.45).normalized(), light

    def wood(self, b, mat, rmin, segs, every=1, shape=None, smooth=0.0, deep=0.0):
        """tubes along the branches, thickest child first; deep: m the trunk goes on below the ground (on a slope its lower side hung in the air
        with a straight edge)"""
        todo = [(0, None)]
        while todo:
            i, frm = todo.pop()
            chain = ([frm] if frm is not None else []) + [i]
            while True:
                # the trunk goes on in the branch that carries the most; a bare end of the trunk above it stood out as a step
                ks = sorted((k for k in self.kids[chain[-1]] if k >= self.trunk or self.load[k] > 1), key=lambda k: -self.load[k])
                for k in ks[1:]:
                    if self.r[k] >= rmin:
                        todo.append((k, chain[-1]))
                if not ks or self.r[ks[0]] < rmin * 0.7:
                    break
                chain.append(ks[0])
            if len(chain) < 2:
                continue
            is_trunk = frm is None
            if every > 1 and len(chain) > 2:
                chain = [chain[0]] + [c for q, c in enumerate(chain[1:-1], 1) if q % every == 0] + [chain[-1]]
            rad = [self.r[c] for c in chain]
            if frm is not None:
                rad[0] = min(rad[0], rad[1] * 1.25)
            s = segs if is_trunk else max(5 if segs > 8 and rad[1] > 0.045 else 3, min(segs - 1, int(round(3 + rad[1] / self.r0 * segs * 1.2))))
            cols = [1.0 if self.P[c].z < self.zlo else 0.35 + 0.65 * self.light(self.P[c]) for c in chain]
            if not is_trunk or len(chain) > 4:
                rad[-1] *= 0.3                           # a branch ends in a point, not sawn off
            pts, sh, soil = [self.P[c] for c in chain], shape if is_trunk else None, None
            if frm is not None and self.par[frm] >= 0 and segs > 8:      # near model: the branch leaves along the one that carries it and bends away, no square joint
                pts, rad, cols = [pts[0].lerp(self.P[self.par[frm]], 0.55), pts[0].lerp(pts[1], 0.12), *pts[1:]], [0.55 * min(rad[0], self.r[frm]), 0.92 * min(rad[0], self.r[frm]), *rad[1:]], [cols[0], *cols]
            if is_trunk and deep:
                pts, rad, cols = [pts[0] - Vector((0, 0, deep)), *pts], [rad[0] * 1.2, *rad], [cols[0], *cols]
                soil = [1.0, 0.5] + [0.0] * (len(pts) - 2)
                sh = (lambda a, z: shape(a, max(z - deep, 0.0))) if shape else None
            (b.smooth if smooth and rad[1] > smooth else b.tube)(pts, rad, mat, s, 1.0, sh, cols, soil)

    def stick(self, b, mat):
        """trunk of the farthest model"""
        n = self.trunk - 1
        b.tube([self.P[0] - Vector((0, 0, 0.8)), self.P[n // 2], self.P[n], self.centre], [self.r[0] * 1.3, self.r[n // 2] * 1.4, self.r[n] * 1.4, self.r[n]], mat, 3, 1.0)

    def twigs(self, b, atlas, n, size, corners, droop, flowers=False, up=0.75, seed=1, ref=None, lying=0.55):
        """twig cards at the ends of the branches. `lying`: share that lies on the surface of its lump and faces outwards (seen from
        anywhere outside it shows its leaves); the others point outwards and make the ragged outline. All of them level looked like slabs."""
        rnd = random.Random(seed)
        near = "s0" in CARDS[atlas]
        thin = [i for i in range(self.trunk, len(self.P)) if self.r[i] < self.r0 * 0.16 or not self.kids[i]]
        ends = [i for i in thin if not self.kids[i]]
        rnd.shuffle(ends)
        rest = [i for i in thin if self.kids[i]]
        rnd.shuffle(rest)
        pick = (ends + rest)[:n]
        while len(pick) < n:
            pick += (ends + rest)[:n - len(pick)]
        for i in pick:
            p, q = self.P[i], self.P[self.par[i]]
            d = (p - q).normalized()
            # out of its own lump first, then out of the crown: every lump is a round cluster, not a part of one combed surface
            L = min(self.lobes, key=lambda v: v.rel(p).length)
            o = (p - self.centre).normalized() * 0.45 + (p - L.c).normalized() * 0.75
            o = o.normalized() if o.length > 0.05 else Vector((0, 0, 1))
            d = (d * 0.6 + o * 0.7 + Vector((rnd.gauss(0, 0.42), rnd.gauss(0, 0.42), rnd.gauss(0.05, 0.35)))).normalized()
            nrm = o * 0.45 + Vector((0, 0, up)) + Vector((rnd.gauss(0, 0.45), rnd.gauss(0, 0.45), rnd.gauss(0, 0.2)))
            x = d.cross(nrm)
            if x.length < 0.05:
                x = d.cross(Vector((1, 0.3, 0)))
            x.normalize()
            z = x.cross(d).normalized()
            s = size * rnd.uniform(0.78, 1.18)
            if rnd.random() < (lying if near else 0.6):
                z = (o * 0.9 + Vector((rnd.gauss(0, 0.38), rnd.gauss(0, 0.38), 0.30 + rnd.gauss(0, 0.30)))).normalized()
                g = d * 0.4 + Vector((rnd.gauss(0, 0.8), rnd.gauss(0, 0.8), rnd.gauss(0.1, 0.6)))
                g -= z * (g.dot(z) - 0.30 * g.length)
                d = g.normalized() if g.length > 0.05 else d
                x = d.cross(z).normalized()
                z = x.cross(d).normalized()
            base = q.lerp(p, rnd.uniform(0.0, 0.9)) - d * (0.05 * s + 0.6 * (size - (ref or size)))      # bigger cards of the far models reach further in, not out
            M = Matrix(((x.x, d.x, z.x, base.x), (x.y, d.y, z.y, base.y), (x.z, d.z, z.z, base.z), (0, 0, 0, 1)))
            if near:
                M.translation += Vector((rnd.gauss(0, 0.08), rnd.gauss(0, 0.08), rnd.gauss(0, 0.07))) * s      # further off, a sprig hung in the sky beside its branch
            cell = f"s{rnd.randrange(4)}" if near else f"t{rnd.randrange(3)}"
            if flowers and near:
                cell = f"s{min(3, max(0, int((p.z - self.zlo) / (self.zhi - self.zlo) * 3.4 + rnd.gauss(0, 0.8))))}"
            elif flowers:
                h = (p.z - self.zlo) / (self.zhi - self.zlo)
                cell = "t2" if rnd.random() < (h - 0.35) * 1.8 else "t1" if rnd.random() < 0.35 else "t0"
            if near:
                b.card(atlas, cell, M, s, self.shade_leafy, corners, droop, rnd.random(), fold=rnd.uniform(0.08, 0.24) if droop else 0.0)       # folded more, one half was often seen from its edge: squeezed leaves or, faded out, a straight cut
            else:
                b.card(atlas, cell, M, s, self.shade, corners, droop * rnd.uniform(0.5, 1.4), rnd.random(), fold=0.0)

    def balls(self, b, atlas, per_lobe, scale, seed=2, corners=6, drop=0.0):
        """far models: every lobe is one or two pictures of a lump of foliage"""
        rnd = random.Random(seed)
        for L in self.lobes:
            o = L.c - self.centre
            for k in range(per_lobe):
                if k == 0:
                    f = Vector((o.x, o.y, 0)).normalized() * 0.75 + Vector((rnd.gauss(0, 0.3), rnd.gauss(0, 0.3), 0.75))
                else:
                    a = rnd.uniform(0, 6.283)
                    f = Vector((math.cos(a), math.sin(a), rnd.uniform(-0.1, 0.35)))
                f.normalize()
                y = Vector((0, 0, 1)) - f * f.z
                y = y.normalized() if y.length > 0.05 else Vector((0, 1, 0))
                x = y.cross(f).normalized()
                spin = rnd.uniform(-0.6, 0.6)
                x, y = x * math.cos(spin) + y * math.sin(spin), y * math.cos(spin) - x * math.sin(spin)
                h = 1.0 - (1.0 - L.rz / L.r) * abs(y.z)
                c = L.c + f * L.r * (0.12 if per_lobe == 1 else 0.38) - Vector((0, 0, drop))
                M = Matrix(((x.x, y.x, f.x, c.x), (x.y, y.y, f.y, c.y), (x.z, y.z, f.z, c.z), (0, 0, 0, 1)))
                b.card(atlas, "ball", M, 2 * L.r * scale * rnd.uniform(0.92, 1.08), self.shade, corners, 0.0, rnd.random(), 0.5, h)


def flare(rnd, amount, n=5, height=0.9, rough=0.05):
    """trunk that is not a pipe: root flare in ridges, slightly lobed further up"""
    ph, q, p2 = rnd.uniform(0, 6.28), n, rnd.uniform(0, 6.28)
    return lambda a, z: 1 + amount * math.exp(-z / height) * (0.55 + 0.45 * math.cos(q * a + ph)) + rough * math.cos(3 * a + p2 + z * 0.4) + rough * 0.6 * math.cos(2 * a - p2 - z * 0.25)


def buttresses(b, rnd, t, n, h, reach, shape, near=True):
    """plank roots: one skin around the foot of the trunk, pulled out into ridges. They leave the trunk without a joint, run out in a curve,
    are thin at the edge and stand wide in the ground (single walls beside the trunk were flat triangles stuck to it)"""
    ks = [(2 * math.pi * k / n + rnd.uniform(-0.28, 0.28), h * rnd.uniform(0.65, 1.2), reach * rnd.uniform(0.65, 1.2), rnd.uniform(-0.30, 0.30)) for k in range(n)]
    off = (-1.0, -0.55, -0.26, -0.11, 0.0, 0.11, 0.26, 0.55) if near else (-1.0, -0.25, 0.0, 0.25)
    angles = []
    for k, (a, *_) in enumerate(ks):
        half = [((ks[(k + 1) % n][0] - a) % (2 * math.pi)) / 2, ((a - ks[k - 1][0]) % (2 * math.pi)) / 2]
        angles += [a + q * half[0 if q > 0 else 1] for q in off]
    top = max(k[1] for k in ks)
    levels = [-2.2, -0.5] + [top * f for f in ((0.0, 0.07, 0.15, 0.25, 0.37, 0.52, 0.70, 0.92) if near else (0.0, 0.15, 0.40, 0.92))]
    fork = t.P[t.trunk - 1].z

    def at(a, z):
        s = max(0.0, min(0.999, z / fork)) * (t.trunk - 1)
        i = int(s)
        c, r = t.P[i].lerp(t.P[i + 1], s - i), t.r[i] + (t.r[i + 1] - t.r[i]) * (s - i)
        R = r * shape(a, max(z, 0.0)) * (0.95 if z < 0.6 * top else 0.78)        # its upper edge ends inside the trunk
        for a0, hh, rr, bend in ks:
            f = max(0.0, 1 - max(z, 0.0) / hh) ** 2.1 * (1 + 0.22 * max(0.0, -z))
            e = (a - a0 - bend * f * 0.6 + math.pi) % (2 * math.pi) - math.pi
            w = (0.10 + 0.10 * (1 - f)) / (r + rr * f * 0.55)
            R += rr * f / (1 + (e / w) ** 2) ** 0.85
        return Vector((c.x + math.cos(a) * R, c.y + math.sin(a) * R, z))
    grid = [[at(a, z) for a in angles + angles[:1]] for z in levels]
    m = len(angles)
    girth = [0.0]
    for k in range(m):       # the bark lies along the skin in metres, a whole number of pictures around
        girth.append(girth[-1] + (grid[3][k + 1] - grid[3][k]).length)
    rep = max(1, round(girth[-1] / 0.9)) / girth[-1]

    def nrm(j, k):
        u = grid[j][(k + 1) % m] - grid[j][(k - 1) % m]
        v = grid[min(j + 1, len(levels) - 1)][k] - grid[max(j - 1, 0)][k]
        q = u.cross(v)
        return q.normalized() if q.length > 1e-6 else Vector((0, 0, 1))
    N = [[nrm(j, k % m) for k in range(m + 1)] for j in range(len(levels))]
    for j in range(len(levels) - 1):
        for k in range(m):
            q = ((j, k), (j, k + 1), (j + 1, k + 1), (j + 1, k))
            b.face([grid[y][x] for y, x in q], [(girth[x] * rep, levels[y]) for y, x in q], "M_Bark", [N[y][x] for y, x in q],
                   [(0.62 + 0.38 * min(1.0, max(0.0, levels[y]) / 1.5), 0.5 + 0.5 * max(0.0, 1 - max(0.0, levels[y]) / 0.35) * 0.8, 0.0) for y, x in q])


def surface_roots(b, rnd, n, r0, reach):
    """roots that run out from the trunk and dive steeply: on a slope a flat one hung in the air like a pipe"""
    a0 = rnd.uniform(0, 6.283)
    for k in range(n):
        a, L, bend = a0 + 6.283 * k / n + rnd.uniform(-0.35, 0.35), reach * rnd.uniform(0.6, 1.25), rnd.uniform(-0.9, 0.9)
        pts, rad = [], []
        for i in range(7):
            t = i / 6
            w = a + bend * t * t + 0.16 * math.sin(i * 2.1 + k)
            q = r0 * 0.75 + L * t
            pts.append((math.cos(w) * q, math.sin(w) * q, 0.34 * (1 - t) ** 2 + 0.03 * math.sin(i * 1.9 + k * 1.3) - 1.25 * t * t))
            rad.append((0.30 * r0 + 0.03) * (1 - 0.78 * t))
        b.tube(pts, rad, "M_Bark", 5, 1.0, None, [0.8] * 7)


def lianas(b, rnd, tree, n, segs=4):
    """woody vines hanging from the crown to the ground"""
    c = [i for i in range(tree.trunk, len(tree.P)) if tree.r0 * 0.12 < tree.r[i] < tree.r0 * 0.6]
    for k in range(n if c else 0):
        s = tree.P[rnd.choice(c)]
        a = rnd.uniform(0, 6.283)
        foot = Vector((s.x * 0.7 + math.cos(a) * rnd.uniform(0.3, 1.6), s.y * 0.7 + math.sin(a) * rnd.uniform(0.3, 1.6), -0.3))
        side = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0))
        m = 9
        # slack and crooked: a straight one looks like a rope let down from the crown
        wide, turn = rnd.uniform(0.10, 0.30), rnd.uniform(0.8, 1.6)
        # a loop to another branch; lines to the ground looked like ropes in the open savanna
        foot = tree.P[rnd.choice(c)] + Vector((0, 0, 0.05))
        low = Vector((0, 0, -rnd.uniform(2.5, 5.5)))
        pts = [s.lerp(foot, i / m) + low * 4 * (i / m) * (1 - i / m) + side * (math.sin(math.pi * (i / m) ** 0.7) * 2.2 + math.sin(2 * math.pi * (i / m)) * 0.7)
               + Vector((math.sin(i * turn + a), math.cos(i * turn * 0.8 + a), 0)) * wide * math.sin(math.pi * min(1, i / m * 1.15)) for i in range(m + 1)]
        r = rnd.uniform(0.014, 0.030) * (1 if segs > 3 else 1.3)
        b.tube(pts, [r * (1.35 - 0.5 * i / m) for i in range(m + 1)], "M_Bark", segs, 1.0, None, [0.95] * (m + 1))


def dome(rnd, c, R, H, n, r, zmin=-0.25, squash=0.8, jitter=0.14):
    """lobes spread over an ellipsoid (and one or two inside)"""
    out = []
    g = math.pi * (3 - math.sqrt(5))
    off = rnd.uniform(0, 6.28)
    for i in range(n):
        z = zmin + (1 - zmin) * (i + 0.5) / n
        rr = math.sqrt(max(0, 1 - z * z))
        q = Vector((math.cos(g * i + off) * rr, math.sin(g * i + off) * rr, z)) + Vector((rnd.gauss(0, jitter), rnd.gauss(0, jitter), rnd.gauss(0, jitter)))
        s = r * rnd.uniform(0.78, 1.22)
        out.append(Lobe((c[0] + q.x * (R - s), c[1] + q.y * (R - s), c[2] + q.z * (H - s * squash)), s, s * squash))
    return out


def plate(rnd, c, R, sag, n, r, squash=0.55, jitter=0.12):
    """lobes in a flat, wide umbrella"""
    out = []
    g = math.pi * (3 - math.sqrt(5))
    off = rnd.uniform(0, 6.28)
    for i in range(n):
        rho = math.sqrt((i + 0.4) / n)
        s = r * rnd.uniform(0.8, 1.2)
        x, y = math.cos(g * i + off) * rho + rnd.gauss(0, jitter), math.sin(g * i + off) * rho + rnd.gauss(0, jitter)
        out.append(Lobe((c[0] + x * (R - s * 0.8), c[1] + y * (R - s * 0.8), c[2] - sag * rho * rho + rnd.gauss(0, 0.06) * R), s, s * squash))
    return out


def broadleaf(kind, lod=0):
    """A round fig, B rain tree (umbrella), C tall and narrow with plank roots, K kapok, F flame tree"""
    seed, atlas, size, n0 = {"A": (10, "Fig", 2.6, 640), "B": (11, "Feather", 2.6, 520), "C": (12, "Small", 2.35, 700), "K": (13, "Small", 3.3, 760), "F": (14, "Flame", 2.0, 400)}[kind]
    rnd = random.Random(seed)
    b = Builder()
    if kind == "A":      # 22 m, crown 9 m
        t = Tree(rnd, 7.0, dome(rnd, (0.3, -0.4, 13.8), 9.4, 8.0, 19, 2.75), 0.50, (0.7, -0.5), 0.75)
    elif kind == "B":    # 17 m, crown 9 m
        t = Tree(rnd, 4.6, plate(rnd, (0, 0, 13.4), 9.6, 3.6, 21, 2.3, 0.66), 0.42, (-0.8, 0.5), 0.7)
    elif kind == "C":    # 27 m, crown 6.5 m
        t = Tree(rnd, 10.5, dome(rnd, (0.2, 0.2, 18.6), 7.4, 8.6, 22, 2.45, -0.7, 0.9), 0.48, (0.6, 0.8), 0.75)
    elif kind == "K":    # 38 m, crown 13 m
        t = Tree(rnd, 24.0, plate(rnd, (0, 0, 33.6), 13.5, 3.8, 24, 3.7, 0.6) + plate(rnd, (0.5, -0.5, 26.8), 9.0, 1.0, 6, 2.6, 0.6), 0.80, (0.6, -0.4), 1.0)
    else:                # 10 m, crown 6.5 m
        t = Tree(rnd, 2.6, plate(rnd, (0, 0, 8.6), 7.0, 2.5, 19, 2.0, 0.55), 0.27, (0.3, -0.3), 0.5)
    roots = kind in "CK"
    sh = flare(rnd, 1.25 if not roots else 0.35, rnd.randint(4, 6), 0.6 if kind != "K" else 1.6, 0.16)
    if lod < 2:
        if roots:
            buttresses(b, rnd, t, 6 if kind == "K" else 5, 6.5 if kind == "K" else 3.6, 3.2 if kind == "K" else 1.9, sh, lod == 0)
        if kind == "C" and lod == 0:        # further away they break up into dashes
            lianas(b, rnd, t, 4)
    f = kind == "F"
    if lod == 0:
        t.wood(b, "M_Bark", t.r0 * 0.055, 11, 1, sh, smooth=0.075, deep=2.4)
        if not roots:
            surface_roots(b, random.Random(seed * 13), 6, t.r0, 1.7 if kind != "F" else 1.1)
        t.twigs(b, atlas + "S", int(n0 * 2.3), size * 0.56, 5, 0.25, f)
    elif lod == 1:
        t.wood(b, "M_Bark", t.r0 * 0.15, 6, 2, sh, smooth=0.2, deep=2.4)
        # B: whole twigs in their real size; the single sprigs blown up to twice their size were blurred maple leaves from 40 to 110 m
        t.twigs(b, atlas + ("" if kind == "B" else "S"), int(n0 * 0.56), size * 1.08, 5, 0.0, f, ref=size * 0.7)
    elif lod == 2:
        t.wood(b, "M_Bark", t.r0 * 0.36, 4, 4, deep=1.0)
        t.twigs(b, atlas, int(n0 * 0.16), size * 2.2, 5, 0.0, f, ref=size)
    else:
        t.stick(b, "M_Bark")
        t.twigs(b, atlas, int(n0 * 0.08), size * 3.0, 4, 0.0, f, ref=size)
    return b


def arching(b, rnd, atlas, R, H, n, size, lod):
    """long shoots that rise out of a bush and hang over, leaves and flowers along them, air between them"""
    for k in range(n):
        a, L, up = 2.4 * k + rnd.uniform(-0.4, 0.4), R * rnd.uniform(0.75, 1.25), H * rnd.uniform(0.85, 1.25)
        o = Vector((math.cos(a), math.sin(a), 0))
        pts = [o * (R * 0.12 + L * t) + Vector((0, 0, H * 0.25 + (up - H * 0.25) * math.sin(min(1.0, t * 1.45) * math.pi / 2) - up * 0.62 * max(0.0, t - 0.45) ** 1.5 / 0.41)) for t in (0, 0.2, 0.4, 0.6, 0.8, 1.0)]
        if lod == 0:
            b.tube(pts, [0.013, 0.011, 0.009, 0.007, 0.005, 0.003], "M_Bark", 4, 1.0)
        m = (9, 4)[lod]
        for i in range(m):
            t = 0.25 + 0.75 * (i + rnd.uniform(0.2, 0.8)) / m
            j = min(4, int(t * 5))
            p, d = pts[j].lerp(pts[j + 1], t * 5 - j), (pts[j + 1] - pts[j]).normalized()
            d = (d + Vector((rnd.gauss(0, 0.45), rnd.gauss(0, 0.45), rnd.gauss(0.1, 0.35)))).normalized()
            x = d.cross(o * 0.5 + Vector((rnd.gauss(0, 0.4), rnd.gauss(0, 0.4), 0.8))).normalized()
            z, s = x.cross(d).normalized(), size * rnd.uniform(0.75, 1.15) * (1, 1.5)[lod]
            M = Matrix(((x.x, d.x, z.x, p.x), (x.y, d.y, z.y, p.y), (x.z, d.z, z.z, p.z), (0, 0, 0, 1)))
            b.card(atlas, f"s{min(3, int(t * 3.2 + rnd.random()))}", M, s, lambda q, cn: ((o * 0.4 + Vector((0, 0, 0.6)) + (cn if cn.z > 0 else -cn) * 0.6).normalized(), 0.95), 5, 0.3 if lod == 0 else 0.0, rnd.random(), fold=0.4 if lod == 0 else 0.0)


def shrub(atlas, seed, R, H, n_stems, size, n0, lod=0, foot=0.12, wood=True):
    """several stems out of one root, foliage down to knee height"""
    rnd = random.Random(seed)
    b = Builder()
    # an uneven outline: lumps of very different size, some shoots above the rest, some lying on the ground
    lobes = []
    for i, L in enumerate(dome(rnd, (0, 0, H * 0.40), R, H * 0.50, 15, R * 0.42, -0.6, 0.8, 0.30)):
        q = rnd.choice((0.55, 0.75, 1.0, 1.3))
        up = H * rnd.uniform(0.10, 0.34) if q < 0.7 and L.c.z > H * 0.4 else 0.0
        lobes.append(Lobe((L.c.x * 1.08, L.c.y * 0.92, max(L.c.z + up, L.rz * q * 0.7)), L.r * q, L.rz * q))
    order = sorted(range(len(lobes)), key=lambda i: math.hypot(lobes[i].c.x, lobes[i].c.y))
    for n_, i in enumerate(order[1:], 1):       # every lump touches one further in: a small one far out was a single spray in the air on a bare branch
        L = lobes[i]
        far, o = min(((lobes[j].rel(L.c).length, lobes[j]) for j in order[:n_]), key=lambda x: x[0])
        if far > 0.95:
            lobes[i] = Lobe(tuple(L.c.lerp(o.c, 1 - 0.95 / far)), L.r, L.rz)
    trees = []
    for k in range(n_stems):
        a = 2 * math.pi * (k + rnd.uniform(-0.3, 0.3)) / n_stems
        mine = [L for i, L in enumerate(lobes) if i % n_stems == k]
        t = Tree(rnd, H * foot, mine, 0.028 * H ** 0.5, (math.cos(a) * R * 0.2, math.sin(a) * R * 0.2), 0.16 * H ** 0.5, (math.cos(a) * 0.07, math.sin(a) * 0.07, -0.1), 14, 0.2, 0.005)
        t.lobes = lobes
        t.centre = Vector((0, 0, H * 0.25))
        t.reach = max((L.c - t.centre).length + L.r for L in lobes)
        t.zlo, t.zhi = 0.0, H
        trees.append(t)
    for k, t in enumerate(trees):
        if lod == 0:
            t.wood(b, "M_Bark", 0.006, 5)
            if atlas + "S" in CARDS:
                t.twigs(b, atlas + "S", int(n0 * 2.2) // n_stems, size * 0.60, 5, 0.3, atlas == "Bract", seed=k)
            else:
                t.twigs(b, atlas, n0 // n_stems, size, 8, 0.4, atlas in ("Bract", "Flame"), seed=k)
        elif lod == 1:
            if wood:
                t.wood(b, "M_Bark", 0.016, 3, 2)
            if atlas + "S" in CARDS:
                t.twigs(b, atlas + "S", max(3, int(n0 * 0.8) // n_stems), size * 0.95, 5, 0.0, atlas == "Bract", seed=k)
            else:
                t.twigs(b, atlas, max(3, int(n0 * 0.34) // n_stems), size * 1.5, 5, 0.0, atlas in ("Bract", "Flame"), seed=k)
        else:       # few large twigs instead of one ball per lump: from far away the outline stays ragged
            t.twigs(b, "BractS" if atlas == "Bract" else atlas, max(4, int(n0 * (0.26 if atlas == "Bract" else 0.17)) // n_stems), size * 2.1, 4, 0.0, atlas in ("Bract", "Flame"), seed=k, ref=size * 1.4)
    if lod and (lod > 1 or not wood):
        b.gather(0.55 if lod == 1 else 0.5, None if wood else (R * 1.2, H * 1.3))
    if atlas == "Bract" and lod < 2:
        arching(b, random.Random(seed + 7), "BractS", R, H, 11, size * 0.55, lod)
    return b


def thicket(atlas, seed, R, H, lod=0):
    """undergrowth that closes the forest between the trees. Far away it is a closed shell of leaves: it hides the ground with few
    triangles and hardly any overdraw"""
    if lod == 0:
        return shrub(atlas, seed, R, H, 6, 2.2, 120, 0, 0.10)
    # from the middle model on: the shell inside, twigs sticking out of it, so the outline stays leafy
    b = shrub(atlas, seed, R, H, 6, (2.2, 1.5)[lod - 1], (230, 330)[lod - 1], lod, 0.10, False) if lod < 3 else Builder()
    rnd = random.Random(seed)
    R, H = R * (0.38, 0.56, 0.98)[lod - 1], H * (0.34, 0.52, 1.0)[lod - 1]
    nu, nv = ((9, 3), (8, 2), (6, 2))[lod - 1]
    ph = [rnd.uniform(0, 6.283) for _ in range(4)]

    def at(k, j):
        a, h = 2 * math.pi * (k % nu) / nu, j / nv * math.pi / 2 * 0.86
        bump = 1 + 0.17 * math.sin(2 * a + ph[0]) + 0.12 * math.sin(3 * a + ph[1] + 2 * h) + 0.10 * math.sin(5 * a + ph[2])
        d = Vector((math.cos(a) * math.cos(h), math.sin(a) * math.cos(h), math.sin(h)))
        p = Vector((d.x * R * 1.12 * bump, d.y * R * 1.05 * bump, d.z * H * (0.86 + 0.22 * bump * math.sin(a * 2 + ph[3])) - (0.7 if j == 0 else 0)))
        if lod < 3:         # only the dark inside behind the twigs: as light and smooth as the leaves it was a green ball in the bush
            q = random.Random(k % nu * 31 + j)
            return p, (d * 0.5 + Vector((q.gauss(0, 0.6), q.gauss(0, 0.6), q.gauss(-0.25, 0.4)))).normalized(), (0.22 + 0.26 * math.sin(h), 0.2, 0.3)
        return p, (d + Vector((0, 0, 0.35))).normalized(), (0.22 + 0.42 * math.sin(h), 0.5, 0.3)
    uvs = CARDS[atlas]["ball"]["uv"]
    for k in range(nu):
        for j in range(nv + 1):
            q = [at(k, j), at(k + 1, j), at(k + 1, j + 1), at(k, j + 1)] if j < nv else [at(k, j), at(k + 1, j), (Vector((0, 0, H * 0.95)), Vector((0, 0, 1)), (0.7, 0.5, 0.3))]
            u, v, s = rnd.uniform(0.2, 0.34), rnd.uniform(0.2, 0.34), 0.46
            uv = [(u, v), (u + s, v), (u + s, v + s), (u, v + s)][:len(q)]
            g = rnd.random()
            b.face([x[0] for x in q], [(uvs[0] + (uvs[2] - uvs[0]) * x, uvs[1] + (uvs[3] - uvs[1]) * y) for x, y in uv], "M_Card" + atlas, [x[1] for x in q], [(x[2][0], g, 0.3) for x in q])
    return b


def palm_litter(seed):
    """under the palms: a fallen frond or two, nuts and husks"""
    rnd = random.Random(seed)
    b = Builder()
    for k in range(rnd.choice((2, 3))):
        a = rnd.uniform(0, 6.283)
        frond(b, "Palm", "f3", (rnd.uniform(-1, 1), rnd.uniform(-1, 1), 0.10 + 0.03 * k), a, 0.02, rnd.uniform(2.6, 3.8), 0.50, 4, 2, 0.05, rnd.uniform(-0.25, 0.25), 0.85, rnd, 0.0, (0.1, 0.2))
    for k in range(rnd.randint(3, 5)):
        b.sphere((rnd.uniform(-1.6, 1.6), rnd.uniform(-1.6, 1.6), 0.07), rnd.uniform(0.10, 0.14), "M_Coconut" if k % 3 == 0 else "M_PalmTrunk", 4, 6)
    return b


def sapling(atlas, seed, H, size, n, lod=0):
    """young tree of the undergrowth: a round stem that thins out to its tip, branches in a spiral around it, and on every branch sprigs that
    leave it to the left and right (size: length of a sprig, n: branches)"""
    rnd = random.Random(seed)
    b = Builder()
    ph, amp = rnd.uniform(0, 6.283), 0.035 * H
    lean = Vector((rnd.uniform(-0.10, 0.10), rnd.uniform(-0.10, 0.10), 0)) * H

    def stem(t):
        return Vector((amp * math.sin(ph + 4.2 * t) - amp * math.sin(ph), amp * math.cos(ph + 3.1 * t) - amp * math.cos(ph), H * t)) + lean * t * t

    r0 = 0.0062 * H + 0.006
    k = (8, 4, 2)[lod]
    ts = [i / k for i in range(k + 1)]
    b.tube([stem(0) - Vector((0, 0, 0.25))] + [stem(t) for t in ts], [r0 * 1.5] + [(r0 * 1.35 if t == 0 else r0 * (1 - 0.86 * t)) * (1, 1.2, 1.8)[lod] for t in ts], "M_Twig", (8, 4, 3)[lod], 1.0, None, [0.55] + [0.55 + 0.45 * t for t in ts])

    def spray(p, d, s, light, cells="s", corners=5):
        nrm = Vector((d.x * 0.25 + rnd.gauss(0, 0.28), d.y * 0.25 + rnd.gauss(0, 0.28), 1.0))
        x = d.cross(nrm).normalized()
        z = x.cross(d).normalized()
        M = Matrix(((x.x, d.x, z.x, p.x), (x.y, d.y, z.y, p.y), (x.z, d.z, z.z, p.z), (0, 0, 0, 1)))
        o = Vector((p.x, p.y, 0.0)) * (1.1 / H)
        b.card(atlas + ("S" if cells == "s" else ""), f"{cells}{rnd.randrange(4 if cells == 's' else 3)}", M, s,
               lambda q, cn: ((Vector((0, 0, 0.75)) + o + (cn if cn.z > 0 else -cn) * 0.55).normalized(), light), corners, 0.30 if lod == 0 else 0.0, rnd.random(), fold=0.14 if lod == 0 else 0.0)

    m = n if lod < 2 else n // 2
    for i in range(m):
        q = (i + rnd.uniform(0.1, 0.9)) / m
        t = 0.24 + 0.74 * q
        az, el = 2.4 * i + rnd.uniform(-0.35, 0.35), rnd.uniform(0.25, 0.55) + 0.55 * q
        out, len_ = Vector((math.cos(az), math.sin(az), 0)), H * (0.21 - 0.11 * q) * rnd.uniform(0.75, 1.2)
        p0 = stem(t)
        way = [p0 + (out * math.cos(el) + Vector((0, 0, math.sin(el)))) * len_ * u + Vector((0, 0, -0.22 * len_ * u * u)) for u in (0.0, 0.35, 0.7, 1.0)]
        light = 0.52 + 0.45 * q
        r = max(0.0035, r0 * (1 - 0.86 * t) * 0.62)
        if lod == 0:
            b.tube(way, [r, r * 0.8, r * 0.58, r * 0.3], "M_Twig", 4, 1.0, None, [light] * 4)
        elif lod == 1:
            b.tube([way[0], way[3]], [r * 1.3, r * 0.5], "M_Twig", 3, 1.0, None, [light] * 2)
        d = (way[3] - way[2]).normalized()
        if lod == 0:
            for j, (at, turn) in enumerate(((way[1], 0.95), (way[1].lerp(way[2], 0.5), -0.9), (way[2], 0.85), (way[2].lerp(way[3], 0.5), -0.75), (way[3], 0.0))):
                e = Matrix.Rotation(turn * (1 if i % 2 else -1), 3, "Z") @ d
                e.z += rnd.uniform(-0.05, 0.22)
                spray(at, e.normalized(), size * (0.72 if j == 0 else 0.9 if j < 3 else 1.0) * rnd.uniform(0.85, 1.15), light)
        elif lod == 1:
            spray(way[1], d, size * 1.7, light)
        else:
            spray(p0, (way[3] - p0).normalized(), size * 2.5, light, "t", 4)
    for i in range(3 if lod < 2 else 1):
        a = ph + 2.1 * i
        spray(stem(0.97), Vector((math.cos(a) * 0.5, math.sin(a) * 0.5, 0.8)).normalized(), size * (1.0, 1.5, 2.2)[lod], 1.0, "s" if lod < 2 else "t", 5 if lod < 2 else 4)
    return b


# ------------------------------------------------------------------------------ palms ---

def frond(b, atlas, cell, root, az, elev, L, half, segs, panels, sag, twist, light, rnd, flutter=1.0, hang=(0.35, 0.95)):
    """one pinnate leaf: the rachis bends down, the leaflets hang to both sides like a roof"""
    u0, v0, u1, v1 = CARDS[atlas][cell]["uv"]
    uc, uh = (u0 + u1) / 2, (u1 - u0) / 2
    d = Vector((math.cos(az) * math.cos(elev), math.sin(az) * math.cos(elev), math.sin(elev)))
    p = Vector(root)
    rows = []
    g = rnd.random()
    for i in range(segs + 1):
        t = i / segs
        side = d.cross(Vector((0, 0, 1)))
        side = side.normalized() if side.length > 0.08 else Vector((-math.sin(az), math.cos(az), 0)) * -1
        side = Matrix.Rotation(twist * t, 3, d) @ side
        up = side.cross(d).normalized()
        row = []
        for s in (-1, 1):
            q, a = p.copy(), 0.0
            pts = [(q.copy(), uc, up)]
            for k in range(panels):
                a = hang[0] + (hang[1] - hang[0]) * (k + 0.5) / panels if panels > 1 else (hang[0] + hang[1]) / 2
                q = q + (side * s * math.cos(a) - up * math.sin(a)) * half / panels
                nn = (up * math.cos(a) + side * s * math.sin(a) + Vector((0, 0, 0.6))).normalized()
                pts.append((q.copy(), uc + s * uh * (k + 1) / panels, nn))
            row.append(pts)
        rows.append((row, v0 + (v1 - v0) * t, t))
        d = (d + Vector((0, 0, -sag / segs * (0.5 + 1.2 * t)))).normalized()
        p = p + d * (L / segs)
    for (ra, va, ta), (rb, vb, tb) in zip(rows, rows[1:]):
        for s in (0, 1):
            for k in range(panels):
                a0, a1, b0, b1 = ra[s][k], ra[s][k + 1], rb[s][k], rb[s][k + 1]
                q = [(a0, va, ta), (a1, va, ta), (b1, vb, tb), (b0, vb, tb)]
                if s == 0:
                    q = q[::-1]
                b.face([x[0][0] for x in q], [(x[0][1], x[1]) for x in q], "M_Card" + atlas, [x[0][2] for x in q],
                       [(light * (0.55 + 0.45 * min(1, x[2] * 2.2)), g, flutter * x[2]) for x in q])


def palm(name, height, lean, seed, lod=0):
    """coconut palm: 26 or so long feathered fronds from upright (young) to hanging (old), dry ones along the trunk, nuts"""
    random.seed(seed)
    lean_dir = random.uniform(0, 2 * math.pi)      # first number of the seed: FlightObstacles.cpp knows where the crowns are
    rnd = random.Random(seed * 77)
    b = Builder()
    n = (16, 9, 4, 3)[lod]
    pts, radii = [], []
    bow = rnd.uniform(-0.25, 0.25)
    for i in range(n + 1):
        t = i / n
        off = lean * height * (t ** 1.7)
        w = bow * math.sin(t * math.pi * 2) * (0 if lod > 2 else 1)
        pts.append((math.cos(lean_dir) * off - math.sin(lean_dir) * w, math.sin(lean_dir) * off + math.cos(lean_dir) * w, height * t - (0.9 if i == 0 else 0)))
        radii.append((0.080 + (0.0036 * height if height > 6 else 0.05) + 0.035 * (1 - t) + 0.14 * math.exp(-height * t / 0.55)) * (1, 1, 1.25, 1.6)[lod] * (1 + (0.05 * math.sin(i * 2.3) if lod == 0 else 0)))
    ph = rnd.uniform(0, 6)
    soil = None
    if lod < 2:                                  # swollen root base that runs out into a low mound of sand or earth: no clean cut at the ground
        # deep enough that the lower side of a leaning trunk stays in the ground on a slope
        foot = [(-0.95, 1.25, 1.0), (-0.10, 0.88, 1.0), (0.06, 0.52, 0.62), (0.27, 0.40, 0.12), (0.62, 0.275, 0.0)] if lod == 0 else [(-0.95, 1.2, 1.0), (0.0, 0.66, 0.8), (0.42, 0.33, 0.0)]
        x1, y1, z1 = pts[1]
        pts = [(x1 * (max(z, 0) / z1) ** 1.7, y1 * (max(z, 0) / z1) ** 1.7, z) for z, _, _ in foot] + pts[1:]
        radii = [r_ for _, r_, _ in foot] + radii[1:]
        soil = [q for _, _, q in foot] + [0.0] * (len(pts) - len(foot))
    b.tube(pts, radii, "M_PalmTrunk", (11, 6, 4, 3)[lod], 0.5, (lambda a, z: 1 + 0.05 * math.cos(2 * a + ph) + 0.10 * math.exp(-max(z - 1.25, 0) / 0.30) * (math.cos(5 * a + ph) if z > 1.0 else math.cos(3 * a - ph)))
           if lod == 0 else None, None, soil)
    if lod == 0:                                 # mat of roots at the foot, thin and thick, some bare, most of them under the sand after a hand's width
        for k in range(9):
            a, q = ph + k * 0.698 + rnd.uniform(-0.3, 0.3), rnd.uniform(0.55, 0.85)
            d_ = Vector((math.cos(a), math.sin(a), 0))
            b.tube([d_ * 0.30 + Vector((0, 0, rnd.uniform(0.22, 0.42))), d_ * 0.47 + Vector((0, 0, 0.12)), d_ * q + Vector((0, 0, -0.12))], [0.05, 0.045, 0.028], "M_PalmTrunk", 3, 0.5, None, [0.72] * 3, [0.0, 0.25, 0.9])
    top = Vector(pts[-1])
    nf = 27
    ga = math.pi * (3 - math.sqrt(5))
    keep = (1, 1, 2, 2)[lod]
    segs, panels = ((9, 2), (5, 1), (3, 1), (2, 1))[lod]
    wide = (1, 1, 1.3, 1.45)[lod]
    for k in range(nf):
        t = k / (nf - 1)                          # 0 = youngest, upright; 1 = oldest, hanging
        az = k * ga + rnd.uniform(-0.12, 0.12)
        elev = math.radians(80 - 132 * t ** 0.9 + rnd.uniform(-7, 7))
        L = (3.6 + 2.6 * min(1, t * 4)) * rnd.uniform(0.92, 1.06) * (1.0 if height > 13 else 0.93)
        sag = 0.75 + 0.55 * math.sin(math.pi * min(1, t * 1.1)) + rnd.uniform(-0.1, 0.15)
        tw = rnd.uniform(-0.7, 0.7)
        cell = "f2" if t > 0.93 else "f1" if rnd.random() < 0.4 else "f0"
        root = top + Vector((math.cos(az) * 0.10, math.sin(az) * 0.10, 0.25 - 0.55 * t))
        light = 1.0 - 0.45 * t
        if k % keep:
            continue
        frond(b, "Palm", cell, root, az, elev, L, 0.80 * wide, segs, panels, sag, tw, light, rnd, 1.0, (0.25 + 0.3 * t, 0.75 + 0.55 * t))
    for k in range({"A": 8, "B": 6, "C": 9, "D": 11}[name]):            # brown skirt: dry fronds hanging down along the trunk
        az = rnd.uniform(0, 6.283)
        if lod > 1:
            continue
        frond(b, "Palm", "f3", top + Vector((math.cos(az) * 0.12, math.sin(az) * 0.12, -0.45)), az, math.radians(rnd.uniform(-84, -50)), rnd.uniform(2.2, 4.6), 0.62, 5 - 2 * lod, 1, 1.0, rnd.uniform(-1, 1), 0.75, rnd,
              0.7, (0.8, 1.1))
    if lod < 2:                                  # three bunches of nuts of different age: small and green on top, full and yellow, old and brown
        a0 = rnd.uniform(0, 6.283)
        for age, m, size, down in ((0.12, 7, 0.085, 0.16), (0.5, 7, 0.125, 0.42), (0.92, 5, 0.120, 0.62)):
            a0 += 2.1 + rnd.uniform(-0.4, 0.4)
            for k in range(m):
                a = a0 + rnd.uniform(-0.42, 0.42)
                q = 0.34 + rnd.uniform(-0.05, 0.10)
                pos = (top.x + q * math.cos(a), top.y + q * math.sin(a), top.z - down - rnd.uniform(0, 0.42))
                if lod == 0 or k % 2 == 0:
                    b.sphere(pos, rnd.uniform(0.9, 1.12) * size * (1 + 0.2 * lod), "M_Coconut", 4 - lod, 5 - lod, min(1.0, max(0.0, age + rnd.uniform(-0.12, 0.12))))
    if lod < 3:                                  # heart of the crown: without it the sky showed through between the stalks
        b.tube([top + Vector((0, 0, -0.55)), top + Vector((0, 0, -0.05)), top + Vector((0, 0, 0.45))], [0.15, 0.21, 0.09], "M_PalmTrunk", 5, 0.5, None, [0.6, 0.45, 0.6])
    if lod == 0:                                 # fibre and old leaf bases under the crown
        for k in range(9):
            a = k * ga
            o = Vector((math.cos(a), math.sin(a), 0))
            b.tube([top + o * 0.10 + Vector((0, 0, -0.75)), top + o * 0.24 + Vector((0, 0, -0.2)), top + o * 0.36 + Vector((0, 0, 0.12))], [0.05, 0.075, 0.03], "M_PalmTrunk", 4, 0.5, None, [0.6, 0.5, 0.5])
    return b


def palm_young(seed, trunk, nf, L0, lod=0):
    """coconut palm in its first years: no trunk to see, the long leaves rise from the ground on bare stalks and bend over; older ones (trunk > 0)
    stand on a short thick foot of old leaf bases"""
    rnd = random.Random(seed * 77)
    b = Builder()
    ga = math.pi * (3 - math.sqrt(5))
    top = Vector((0, 0, max(trunk, 0.12)))
    if lod < 3:
        r0 = 0.11 if not trunk else 0.24
        b.tube([(0, 0, -0.7), (0, 0, -0.02), (0, 0, top.z * 0.55), top + Vector((0, 0, 0.14))], [r0 * 3.2, r0 * 2.0, r0 * 1.15, r0 * 0.6], "M_PalmTrunk", (8, 5, 3)[lod], 0.5, None, [0.7, 0.7, 0.62, 0.55], [1.0, 0.75, 0.0, 0.0])
        if trunk and lod == 0:                   # stubs of the cut and broken leaves
            for k in range(13):
                a, z = k * ga, 0.10 + trunk * 0.95 * k / 12
                o = Vector((math.cos(a), math.sin(a), 0))
                b.tube([o * r0 * 0.7 + Vector((0, 0, z)), o * (r0 * 1.35) + Vector((0, 0, z + 0.14)), o * (r0 * 1.75) + Vector((0, 0, z + 0.32))], [0.085, 0.065, 0.022], "M_PalmTrunk", 4, 0.5, None, [0.62, 0.7, 0.8])
    segs, panels = ((9, 2), (5, 1), (3, 1), (2, 1))[lod]
    for k in range(nf):
        t = k / (nf - 1)                          # 0 = the spear in the middle
        az = k * ga + rnd.uniform(-0.25, 0.25)
        elev = math.radians(86 - (46 if not trunk else 78) * t ** 0.8 + rnd.uniform(-6, 6))
        L = L0 * (0.62 + 0.45 * min(1, t * 2.5)) * rnd.uniform(0.85, 1.1)
        stalk = L * rnd.uniform(0.16, 0.26)
        d = Vector((math.cos(az) * math.cos(elev), math.sin(az) * math.cos(elev), math.sin(elev)))
        foot = top + Vector((math.cos(az), math.sin(az), 0)) * (0.05 if not trunk else 0.12) - Vector((0, 0, 0.06 + 0.5 * trunk * t))
        root = foot + d * stalk
        dry = t > 0.95
        half = L * rnd.uniform(0.15, 0.185) * (0.45 if k == 0 else 1.0) * (1, 1, 1.2, 1.3)[lod]
        tw, sag, green = rnd.uniform(-0.6, 0.6), 0.55 + 0.75 * t + rnd.uniform(-0.1, 0.2), rnd.random() < 0.35
        if lod < 2:
            b.tube([foot, root + d * 0.05], [0.035, 0.020], "M_PalmStalk", 3, 0.5, None, [0.75, 0.95])
        frond(b, "Palm", "f3" if dry else "f1" if green else "f0", root, az, elev, L, half, segs, panels, sag, tw, 1.0 - 0.3 * t, rnd, 1.0, (0.22, 0.62 + 0.3 * t))
    return b


def tree_fern(seed, lod=0):
    rnd = random.Random(seed)
    b = Builder()
    h = 3.6 + 2.0 * rnd.random()
    top = Vector((0.1, 0.25, h))
    # dark fibrous stem, thick at the foot and shaggy under the crown (in the bark of the palms it was a pale, flat board)
    ph = rnd.uniform(0, 6)
    rough = lambda a, z: 1 + 0.10 * math.sin(3 * a + z * 5 + ph) + 0.08 * math.sin(5 * a - z * 9)
    b.smooth([(0, 0, -0.6), (0.02, 0.01, 0.15), (0.1, 0.05, h * 0.3), (0.16, 0.12, h * 0.65), top], [0.27, 0.22, 0.14, 0.12, 0.17], "M_Bark", (9, 7, 5)[lod], 1.0, rough if lod < 2 else None, [0.45, 0.5, 0.45, 0.35, 0.25])
    n = 17
    for k in range(n):
        if lod == 2 and k % 2:
            continue
        old = k / n
        frond(b, "Fern", f"f{k % 2}", top, k * 2.39996, math.radians(62 - 60 * old + rnd.uniform(-8, 8)), rnd.uniform(2.3, 3.0), 0.62 * (1 + 0.2 * lod), (7, 4, 2)[lod], 1, 1.5, rnd.uniform(-0.4, 0.4), 1 - 0.4 * old, rnd, 0.8, (0.15, 0.35))
    for k in range((11, 7, 4)[lod]):         # old fronds, folded down around the stem
        a = rnd.uniform(0, 6.283)
        frond(b, "Palm", "f3", top + Vector((0, 0, -0.1)), a, math.radians(-55), rnd.uniform(1.2, 1.9), 0.22, 3, 1, 1.2, 0, 0.6, rnd, 0.5, (0.8, 1.0))
    return b


def fern(seed, lod=0):
    rnd = random.Random(seed)
    b = Builder()
    n = (13, 8)[lod]
    for k in range(n):
        frond(b, "Fern", f"f{k % 2}", (0, 0, -0.02), k * 2.39996, math.radians(rnd.uniform(35, 75)), rnd.uniform(0.7, 1.15), 0.24, (5, 3)[lod], 1, 1.7, rnd.uniform(-0.4, 0.4), 0.9, rnd, 0.6, (0.1, 0.3))
    return b


def banana(seed, lod=0):
    rnd = random.Random(seed)
    b = Builder()
    for stem in range(rnd.choice((2, 3)) if seed % 2 == 0 else 1):
        o = Vector((rnd.uniform(-0.8, 0.8), rnd.uniform(-0.8, 0.8), 0)) if stem else Vector((0, 0, 0))
        h = rnd.uniform(2.3, 3.3) * (1.0 if stem == 0 else 0.7)
        lean = Vector((rnd.uniform(-0.2, 0.2), rnd.uniform(-0.2, 0.2), 0))
        b.tube([o + Vector((0, 0, -0.15)), o + lean * 0.4 + Vector((0, 0, h * 0.5)), o + lean + Vector((0, 0, h))], [0.17, 0.13, 0.08], "M_BananaStem", (9, 5, 3)[lod], 1.0)
        n = 10
        for k in range(n):
            old = k / n
            az = k * 2.39996 + rnd.uniform(-0.2, 0.2)
            elev = math.radians(80 - 75 * old + rnd.uniform(-8, 8))
            dry = old > 0.85
            banana_leaf(b, rnd, o + lean + Vector((0, 0, h - 0.1 * old)), az, elev if not dry else -0.9, rnd.uniform(2.3, 3.2) * (0.8 + 0.2 * (stem == 0)), 0.33, (7, 4, 2)[lod], 1.35 + 0.5 * old, 1 - 0.4 * old, dry)
    return b


def banana_leaf(b, rnd, root, az, elev, L, half, segs, sag, light, dry):
    """a whole leaf blade folded along its midrib; Fab's banana leaf scan lies along U with the stalk at U = 1"""
    CARDS.setdefault("Banana", {"leaf": {"uv": [0, 0, 1, 1]}})
    n0 = len(b.uv)
    frond(b, "Banana", "leaf", root, az, elev, L, half * 1.1, segs, 1, sag, rnd.uniform(-0.5, 0.5), light * (0.55 if dry else 1), rnd, 0.8, (0.25, 0.7))
    b.uv[n0:] = [(0.755 - 0.512 * v, 0.5 + (u - 0.5) * 0.70) for u, v in b.uv[n0:]]


def agave(seed, lod=0):
    """rosette of thick, channelled leaves with a spine at the tip"""
    rnd = random.Random(seed)
    b = Builder()
    n = 34 if lod == 0 else 18
    segs = 5 if lod == 0 else 2
    for k in range(n):
        old = k / n
        az = k * 2.39996
        el = math.radians(82 - 74 * old + rnd.uniform(-5, 5))
        L = (0.75 + 0.45 * math.sin(math.pi * min(1, old + 0.25))) * rnd.uniform(0.9, 1.1)
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        side = Vector((-math.sin(az), math.cos(az), 0))
        p = Vector((math.cos(az) * 0.05, math.sin(az) * 0.05, 0.02))
        rows = []
        for i in range(segs + 1):
            t = i / segs
            up = side.cross(d) * -1
            w = 0.085 * (0.75 + 0.9 * t - 1.62 * t ** 2.4) + 0.002
            ch = 0.035 * (1 - t)
            rows.append(([p + side * w + up * ch, p - up * 0.01, p - side * w + up * ch, p - up * (0.035 * (1 - t) + 0.004)], [(up - side * 0.5).normalized(), up, (up + side * 0.5).normalized(), -up], t))
            d = (d + Vector((0, 0, 0.10 - 0.16 * old)) / segs * 2).normalized()
            p = p + d * L / segs
        for (ra, na, ta), (rb, nb, tb) in zip(rows, rows[1:]):
            for q in range(4):
                r = (q + 1) % 4
                lit = lambda t: ((0.35 + 0.65 * min(1, t * 1.7)) * (1 - 0.25 * old), rnd_g, 0.0)      # noqa: E731
                rnd_g = 0.5 + 0.5 * math.sin(k * 5.1)
                b.face([ra[q], ra[r], rb[r], rb[q]][::-1], [(q / 2, ta), (q / 2 + 0.5, ta), (q / 2 + 0.5, tb), (q / 2, tb)][::-1], "M_Agave", [na[q], na[r], nb[r], nb[q]][::-1], [lit(ta), lit(ta), lit(tb), lit(tb)][::-1])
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


# -------------------------------------------------------------------------- mangroves ---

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
    """Red mangrove (Rhizophora mangle): several short stems on a tangle of arching stilt roots that stand in the water, aerial roots
    dropping from the branches, a dense, low, dark dome of leaves."""
    rnd = random.Random(seed)
    random.seed(seed)
    b = Builder()
    foot_z = -0.9                      # roots end below the water line (the scatter sinks the plant 20 cm more)
    n, segs = ((14, 6), (5, 4), (3, 3))[min(lod, 2)]
    lobes = plate(rnd, (0, 0, height * 0.80), crown_r, height * 0.16, 14, crown_r * 0.36, 0.62, 0.10)
    stems = []
    k_st = 2 + seed % 2
    for k in range(k_st):
        a = 2 * math.pi * k / k_st + rnd.uniform(-0.4, 0.4)
        t = Tree(rnd, height * 0.38, [L for i, L in enumerate(lobes) if i % k_st == k], 0.13, (math.cos(a) * 0.9, math.sin(a) * 0.9), 0.42, (math.cos(a) * 0.25, math.sin(a) * 0.25, 0.8), 22, 0.12, 0.008)
        t.lobes, t.centre = lobes, Vector((0, 0, height * 0.5))
        t.reach, t.zlo, t.zhi = crown_r * 1.05, height * 0.55, height
        stems.append(t)
    keep = (1, 2, 4, 99)[lod]
    for k in range(n_props):
        t = stems[k % k_st]
        start = t.P[0].lerp(t.P[t.trunk - 1], rnd.uniform(0.0, 0.45))
        az = 2 * math.pi * k / n_props + rnd.uniform(-0.25, 0.25)
        reach = rnd.uniform(1.4, 2.4) if k % 2 else rnd.uniform(2.4, 3.9)
        r = rnd.uniform(0.04, 0.065)
        fork, faz, frch = rnd.random() < 0.55, az + rnd.uniform(-0.6, 0.6), rnd.uniform(1.0, 2.0)
        if k % keep:
            continue
        path = _prop_root(b, start, az, reach, foot_z, r * (1 + 0.4 * lod), segs, n)
        if lod == 0 and fork:
            _prop_root(b, path[n // 2], faz, frch, foot_z, 0.03, 4, 7)
    if lod == 0:
        c = [(t, i) for t in stems for i in range(t.trunk, len(t.P)) if 0.02 < t.r[i] < 0.08 and any(t.r[j] > 0.018 for j in t.kids[i])]      # on a branch that is drawn
        for k in range(9):
            t, i = rnd.choice(c)
            s0 = t.P[i]
            drift = Vector((rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), 0))
            h, bow = s0.z - foot_z, Vector((rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25), 0))
            path = [s0 + drift * q * q + bow * math.sin(math.pi * q) + Vector((0, 0, -h * q)) for q in (0, 0.15, 0.35, 0.6, 0.8, 1)]
            b.tube(path, [0.007, 0.010, 0.011, 0.013, 0.016, 0.022], "M_Bark", 4, 1.0)
    for k, t in enumerate(stems):
        if lod == 0:
            t.wood(b, "M_Bark", 0.014, 8, smooth=0.03)
            t.twigs(b, "MangroveS", 1150 // k_st, 0.95 * crown_r / 4.5, 5, 0.3, seed=k)
        elif lod == 1:
            t.wood(b, "M_Bark", 0.035, 4, 2)
            t.twigs(b, "MangroveS", 380 // k_st, 1.65 * crown_r / 4.5, 5, 0.0, seed=k)
        elif lod == 2:
            t.wood(b, "M_Bark", 0.07, 3, 4)
    if lod >= 2:
        stems[0].balls(b, "Mangrove", 4 - lod, 1.25 + 0.15 * (lod - 2), corners=5 - (lod - 2))
    return b


def mangrove_fringe(seed, lod=0):
    """Young mangroves at the seaward edge: a knee-high tangle of stilt roots in the water with a small crown."""
    rnd = random.Random(seed)
    random.seed(seed)
    b = Builder()
    lobes = dome(rnd, (0, 0, 2.3), 1.5, 0.8, 7, 0.65, -0.2, 0.7)
    t = Tree(rnd, 1.1, lobes, 0.05, (0.2, 0.1), 0.25, (0, 0, 0.5), 16, 0.15, 0.006)
    for k in range(14):
        if lod and k % 3:
            continue
        _prop_root(b, t.P[0].lerp(t.P[t.trunk - 1], rnd.uniform(0.0, 0.4)), 2 * math.pi * k / 14 + rnd.uniform(-0.3, 0.3), rnd.uniform(0.8, 2.0), -0.9, 0.028, 4 - lod, 5 - 2 * lod)
    if lod == 0:
        t.wood(b, "M_Bark", 0.01, 5)
        t.twigs(b, "MangroveS", 150, 0.62, 5, 0.3)
    else:
        t.wood(b, "M_Bark", 0.03, 3, 3)
        t.balls(b, "Mangrove", 1, 1.4, corners=4)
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
# Vertex colour of the grass: R = height above the ground (0 foot, 1 tip), G = random, B = flutter.

def grass_card(b, rnd, c, a, w, h, cell, mat, lean=0.35, segs=2, sink=0.03, fan=0.8):
    """an upright picture of blades, bent over towards the top; normals up, so that grass and ground are lit alike"""
    info = CARDS["Grass"][cell]
    u0, v0, u1, v1 = info["uv"]
    cw = info["size"][0] * h / info["size"][1]         # width of the whole cell at this height
    f = min(1.0, w / cw)
    s0 = rnd.uniform(0, 1 - f)
    ua, ub = u0 + (u1 - u0) * s0, u0 + (u1 - u0) * (s0 + f)
    if rnd.random() < 0.5:
        ua, ub = ub, ua
    d = Vector((math.cos(a), math.sin(a), 0)) * w / 2
    la = a + math.pi / 2 * rnd.choice((-1, 1)) + rnd.uniform(-0.5, 0.5)
    o = Vector((math.cos(la), math.sin(la), 0)) * h * lean * rnd.uniform(0.4, 1.3)
    g = rnd.random()
    prev = None
    for i in range(segs + 1):
        t = i / segs
        m = Vector(c) + o * t ** 1.8 + Vector((0, 0, -sink + (h + sink) * (t - 0.12 * lean * t * t)))
        k = fan + (1.12 - fan) * t                      # narrower at the foot: the blades fan out, no upright edge
        row = (m - d * k, m + d * k, v0 + (v1 - v0) * t, t)
        if prev:
            b.face([prev[0], prev[1], row[1], row[0]], [(ua, prev[2]), (ub, prev[2]), (ub, row[2]), (ua, row[2])], mat, [(0, 0, 1)] * 4,
                   [(prev[3], g, prev[3]), (prev[3], g, prev[3]), (t, g, t), (t, g, t)])
        prev = row


def gc_sward(seed, size=2.0, n=60, h=(0.12, 0.22), cell="lawn", mat="M_GroundGrass", wid=(0.45, 0.75), segs=1):
    """closed short grass: one patch of about size x size m with many blade cards in all directions"""
    rnd = random.Random(seed)
    b = Builder()
    for _ in range(n):
        # denser in the middle, thin at the rim: neighbouring patches run into each other
        r = size * 0.62 * rnd.random() ** 0.62
        a = rnd.uniform(0, 6.283)
        grass_card(b, rnd, (math.cos(a) * r, math.sin(a) * r, 0), rnd.uniform(0, math.pi), rnd.uniform(*wid), rnd.uniform(*h) * (1.1 - 0.35 * r / (size * 0.62)), cell, mat, 0.45, segs)
    return b


def gc_tuft(seed, h=0.32, cell="long", mat="M_GroundGrass", n=6, w=0.34):
    """grass tuft: bent cards fanning out from one root"""
    rnd = random.Random(seed)
    b = Builder()
    for k in range(n):
        grass_card(b, rnd, (rnd.uniform(-0.2, 0.2) * w, rnd.uniform(-0.2, 0.2) * w, 0), math.pi * k / n + rnd.uniform(-0.3, 0.3), w * rnd.uniform(0.8, 1.2), h * rnd.uniform(0.7, 1.15), cell, mat, 0.7, 2, fan=0.3)
    return b


def gc_drift(seed, spread=1.0, n=5):
    """savanna beyond the computed blades: a drift of tall dry grass, few cards, seen from 40 m on"""
    rnd = random.Random(seed)
    b = Builder()
    for k in range(n):
        x, y, s = rnd.gauss(0, 0.5) * spread, rnd.gauss(0, 0.5) * spread, rnd.uniform(0.7, 1.25)
        for q in range(2):
            grass_card(b, rnd, (x, y, 0), math.pi * q / 2 + rnd.uniform(-0.5, 0.5), 0.85 * s, 0.34 * s, "dry", "M_GroundGrassFar", 0.4, 1, fan=0.25)
    return b


def cane(seed, h=3.2, n=9, w=1.5):
    """sugar cane: tall arching blades"""
    rnd = random.Random(seed)
    b = Builder()
    for k in range(n):
        grass_card(b, rnd, (rnd.uniform(-0.45, 0.45) * w, rnd.uniform(-0.45, 0.45) * w, 0), math.pi * k / n + rnd.uniform(-0.3, 0.3), w * rnd.uniform(0.7, 1.1), h * rnd.uniform(0.7, 1.1), "long" if k % 4 else "dry", "M_CardGrass", 0.4, 3, fan=0.35)
    return b


def gc_rosette(seed, r=0.13, n=7):
    """low herb: a few leafy sprigs lying almost flat around the centre"""
    rnd = random.Random(seed)
    b = Builder()
    for k in range(n):
        az = 2 * math.pi * k / n + rnd.uniform(-0.3, 0.3)
        M = Matrix.Rotation(az, 4, "Z") @ Matrix.Rotation(rnd.uniform(0.15, 0.6), 4, "X")
        b.card("Heart", f"t{k % 3}", M, r * rnd.uniform(1.2, 1.8), lambda p, cn: (Vector((p.x * 2, p.y * 2, 1)).normalized(), 0.55 + 0.45 * min(1, p.length / r)), 5, 0.0, rnd.random(), 0.2)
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


def gc_litter(seed, n=30, spread=0.66):
    """fallen leaves and twigs: single leaves cut out of the twig cards, lying loosely on the ground"""
    rnd = random.Random(seed)
    b = Builder()
    for k in range(n):
        # dense in the middle, single leaves far out: a round mat of even density showed its border; every size from a hand to a forearm, some curled up
        a, r = rnd.uniform(0, 6.283), abs(rnd.gauss(0, spread))
        size = 0.26 + 0.62 * rnd.random() ** 2.2
        tilt = 0.05 if size > 0.40 or rnd.random() < 0.6 else 0.30       # large ones lie flat, upright they were small plants
        M = Matrix.Translation((math.cos(a) * r * 1.25, math.sin(a) * r * 0.85, 0.012 + 0.002 * k + tilt * size * 0.12)) @ Matrix.Rotation(rnd.uniform(0, 6.283), 4, "Z") @ Matrix.Rotation(rnd.gauss(0, tilt), 4, "X") @ Matrix.Rotation(rnd.gauss(0, tilt), 4, "Y")
        # single leaves (sprigs): the twig pictures hold a hundred small ones each, and the patch looked like gravel
        b.card(rnd.choice(("FigS", "FigS", "HeartS")), f"s{rnd.randrange(4)}", M, size, lambda p, cn: (Vector((0, 0, 1)), rnd.uniform(0.25, 0.85)), 5, 0.0, rnd.random(), 0.0)
    for i, s in enumerate(b.slots):
        b.slots[i] = s.replace("M_Card", "M_Litter")
    return b


def gc_creeper(seed):
    """low mat of leaves on runners between the groups of undergrowth, open at the edge"""
    rnd = random.Random(seed)
    b = Builder()
    for r in range(6):
        a, p = r * 1.047 + rnd.uniform(-0.4, 0.4), Vector((rnd.gauss(0, 0.12), rnd.gauss(0, 0.12), 0.03))
        for k in range(rnd.randint(4, 6)):
            size = rnd.uniform(0.17, 0.29) * (1.1 - 0.09 * k)
            M = Matrix.Translation(p + Vector((0, 0, 0.012 * r))) @ Matrix.Rotation(a - math.pi / 2 + rnd.uniform(-0.4, 0.4), 4, "Z") @ Matrix.Rotation(rnd.uniform(0.0, 0.16), 4, "X") @ Matrix.Rotation(rnd.gauss(0, 0.16), 4, "Y")
            b.card("HeartS", f"s{rnd.randrange(4)}", M, size, lambda q, cn: ((Vector((0, 0, 1)) + cn * (0.5 if cn.z > 0 else -0.5)).normalized(), 0.62 + 0.8 * max(0.0, q.z)), 4, 0.0, 0.35 * rnd.random(), 0.12, fold=0.0)
            a += rnd.uniform(-0.6, 0.6)
            p += Vector((math.cos(a), math.sin(a), 0)) * size * 0.8
    return b


def gc_brush(seed):
    """what lies under old trees: a broken branch with forks and brown leaves, a dead frond, roots that come up and go down again"""
    rnd = random.Random(seed)
    b = Builder()
    az = rnd.uniform(0, 6.283)
    d, side = Vector((math.cos(az), math.sin(az), 0)), Vector((-math.sin(az), math.cos(az), 0))
    pts = [d * (2.4 * (i / 5 - 0.5)) + side * 0.16 * math.sin(i * 1.7) + Vector((0, 0, 0.04 + 0.13 * math.sin(i * 0.75) ** 2)) for i in range(6)]
    b.smooth(pts, [0.050, 0.046, 0.040, 0.032, 0.024, 0.010], "M_Bark", 5, 1.0, None, [0.75] * 6)
    for k in range(4):
        p, a, L = pts[1 + k], az + (1 if k % 2 else -1) * rnd.uniform(0.5, 1.0), rnd.uniform(0.45, 0.95)
        e = p + Vector((math.cos(a) * L, math.sin(a) * L, rnd.uniform(-0.02, 0.28)))
        m = p.lerp(e, 0.5) + side * rnd.uniform(-0.08, 0.08) + Vector((0, 0, 0.05))
        b.tube([p, m, e], [0.022, 0.015, 0.005], "M_Bark", 3, 1.0, None, [0.8] * 3)
        for q in range(2):
            M = Matrix.Translation(m.lerp(e, 0.4 + 0.6 * q)) @ Matrix.Rotation(a + rnd.uniform(-2, 0), 4, "Z") @ Matrix.Rotation(rnd.uniform(-0.4, 0.3), 4, "X")
            b.card("FigS", f"s{rnd.randrange(4)}", M, rnd.uniform(0.40, 0.70), lambda x, cn: (Vector((0, 0, 1)), 0.75), 5, 0.0, rnd.random(), 0.1)
    for i, s in enumerate(b.slots):
        b.slots[i] = s.replace("M_Card", "M_Litter")
    frond(b, "Palm", "f3", (side.x * 0.5, side.y * 0.5, 0.10), az + 2.2, 0.03, 1.9, 0.30, 4, 2, 0.06, 0.2, 0.75, rnd, 0.0, (0.1, 0.2))
    for k in range(3):
        a, c = rnd.uniform(0, 6.283), Vector((rnd.gauss(0, 0.6), rnd.gauss(0, 0.6), 0))
        w, s2 = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        b.tube([c + w * (1.3 * (i / 5 - 0.5)) + s2 * 0.12 * math.sin(i * 1.4 + k) + Vector((0, 0, 0.11 * math.sin(math.pi * i / 5) - 0.06)) for i in range(6)], [0.030, 0.036, 0.034, 0.030, 0.026, 0.018], "M_Bark", 4, 1.0, None, [0.7] * 6)
    return b


def scrub(atlas, seed, R, H, n_stems, size, n0, lod):
    """thorn bush of the dry land: more wood than leaves, in dusty olive (M_Dry*)"""
    b = shrub(atlas, seed, R, H, n_stems, size, n0, lod, 0.26)
    for i, s in enumerate(b.slots):
        b.slots[i] = s.replace("M_Card", "M_Dry")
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


# far models take over at these distances in metres (scale 1, 1080p, 70 degrees); build_level.py turns them into screen sizes
def tree_card(name):
    """farthest model: pictures of the whole tree (make_tree_cards.py) on two crossed cards and one lying in the crown, 6 triangles.
    Each card stands in the middle of the crown and at the foot of the trunk. The normal of the mesh is that of the card: the
    material turns the painted normals over with it when the card is seen from behind."""
    c = json.load(open(os.path.join(HERE, "out", "veg", "treecards.json")))[name]
    (x0, y0, z0), (x1, y1, z1) = c["lo"], c["hi"]
    (mx, my, mz), h, (cx, cy) = c["mid"], c["size"] / 2, c["crown"]
    b = Builder()

    def quad(kind, pts, uv, n):
        u0, v0, u1, v1 = c["views"][kind]
        uv = [(u0 + (u1 - u0) * (p + h) / (2 * h), v0 + (v1 - v0) * (q + h) / (2 * h)) for p, q in uv]
        for t in ((0, 1, 2), (0, 2, 3)):
            b.face([pts[i] for i in t], [uv[i] for i in t], "M_TreeCard", [n] * 3, [(1.0, 0.5, 0.0)] * 3)
    k = 1.06                               # two crossed cards look a little narrower than the crown
    quad("front", [((x0 - cx) * k + cx, 0, z0), ((x1 - cx) * k + cx, 0, z0), ((x1 - cx) * k + cx, cy, z1), ((x0 - cx) * k + cx, cy, z1)],
         [(x0 - mx, z0 - mz), (x1 - mx, z0 - mz), (x1 - mx, z1 - mz), (x0 - mx, z1 - mz)], (0, -1, 0))
    quad("side", [(0, (y0 - cy) * k + cy, z0), (0, (y1 - cy) * k + cy, z0), (cx, (y1 - cy) * k + cy, z1), (cx, (y0 - cy) * k + cy, z1)],
         [(y0 - my, z0 - mz), (y1 - my, z0 - mz), (y1 - my, z1 - mz), (y0 - my, z1 - mz)], (1, 0, 0))
    z = c["top"]
    quad("top", [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(x0 - mx, y0 - my), (x1 - mx, y0 - my), (x1 - mx, y1 - my), (x0 - mx, y1 - my)], (0, 0, 1))
    return b


# distances in m at which the next model takes over; trees and palms end in tree_card
TREE, BIG, BUSH, SMALL, PALM = (38, 110, 330, 800), (55, 160, 450, 1000), (16, 60), (14,), (30, 90, 260, 700)
PLANTS = {
    "SM_Palm_A": (lambda l: palm("A", 16.0, 0.10, 1, l), PALM), "SM_Palm_B": (lambda l: palm("B", 19.0, 0.22, 2, l), PALM),
    "SM_Palm_C": (lambda l: palm("C", 12.5, 0.30, 3, l), PALM), "SM_Palm_D": (lambda l: palm("D", 22.0, 0.16, 4, l), PALM),
    "SM_PalmYoung_A": (lambda l: palm_young(6, 0.0, 9, 3.3, l), PALM[:3]), "SM_PalmYoung_B": (lambda l: palm_young(7, 0.95, 15, 4.3, l), PALM[:3]),
    "SM_RainTree_A": (lambda l: broadleaf("A", l), TREE), "SM_RainTree_B": (lambda l: broadleaf("B", l), TREE),
    "SM_RainTree_C": (lambda l: broadleaf("C", l), TREE), "SM_Kapok": (lambda l: broadleaf("K", l), BIG), "SM_FlameTree": (lambda l: broadleaf("F", l), TREE),
    "SM_Banana_A": (lambda l: banana(20, l), (15, 60)), "SM_Banana_B": (lambda l: banana(21, l), (15, 60)),
    "SM_TreeFern_A": (lambda l: tree_fern(30, l), (18, 70)), "SM_TreeFern_B": (lambda l: tree_fern(31, l), (18, 70)),
    "SM_Fern": (lambda l: fern(40, l), (9,)),
    "SM_Bush_A": (lambda l: shrub("Heart", 50, 1.35, 1.7, 3, 0.95, 170, l), BUSH), "SM_Bush_B": (lambda l: shrub("Small", 51, 1.75, 2.1, 3, 1.1, 190, l), BUSH),
    "SM_Bush_C": (lambda l: shrub("Feather", 53, 1.9, 3.0, 5, 1.25, 170, l, 0.2), BUSH),
    "SM_Bougainvillea": (lambda l: shrub("Bract", 52, 1.6, 2.0, 3, 0.95, 150, l), BUSH),
    "SM_Thicket_A": (lambda l: thicket("Heart", 63, 4.6, 3.1, l), (18, 60, 420)), "SM_Thicket_B": (lambda l: thicket("Small", 64, 5.0, 3.8, l), (18, 60, 420)),
    "SM_Scrub_A": (lambda l: scrub("Small", 54, 1.7, 1.7, 5, 1.0, 120, l), BUSH), "SM_Scrub_B": (lambda l: scrub("Feather", 55, 2.3, 2.7, 5, 1.2, 130, l), BUSH),
    "SM_GC_Creeper": (lambda l: gc_creeper(115), ()), "SM_GC_Brush": (lambda l: gc_brush(116), ()),
    "SM_PalmLitter": (lambda l: palm_litter(65), ()),
    "SM_Sapling_A": (lambda l: sapling("Fig", 60, 4.2, 0.62, 24, l), BUSH), "SM_Sapling_B": (lambda l: sapling("Heart", 61, 2.8, 0.50, 18, l), BUSH),
    "SM_Cane": (lambda l: cane(61, n=9 if l == 0 else 4, w=1.5 + 0.6 * l), (25,)),
    "SM_Agave": (lambda l: agave(70, l), (14,)), "SM_Cactus_A": (lambda l: cactus(80), ()), "SM_Cactus_B": (lambda l: cactus(81), ()),
    "SM_Mangrove_A": (lambda l: mangrove(90, lod=l), TREE), "SM_Mangrove_B": (lambda l: mangrove(91, 8.0, 5.2, 26, l), TREE), "SM_Mangrove_C": (lambda l: mangrove(92, 5.0, 3.6, 18, l), TREE),
    "SM_MangroveFringe": (lambda l: mangrove_fringe(93, l), (22,)), "SM_Pneumatophores": (lambda l: pneumatophores(94), ()),
    "SM_DeadLog": (lambda l: dead_log(95), ()), "SM_DeadSnag": (lambda l: dead_snag(96), ()),
    "SM_GC_Tuft": (lambda l: gc_tuft(100), ()), "SM_GC_TuftDry": (lambda l: gc_tuft(101, 0.36, "dry", "M_GroundGrassDry", 6, 0.36), ()),
    "SM_GC_DriftDry": (lambda l: gc_drift(114), ()),
    "SM_GC_TuftTall": (lambda l: gc_tuft(102, 0.62, "long", "M_GroundGrass", 8, 0.55), ()),
    "SM_GC_Sward": (lambda l: gc_sward(110, n=60 if l == 0 else 22, wid=(0.45, 0.75) if l == 0 else (0.8, 1.1)), (14,)),
    "SM_GC_SwardDry": (lambda l: gc_sward(111, n=60 if l == 0 else 22, cell="lawndry", mat="M_GroundGrassDry", wid=(0.45, 0.75) if l == 0 else (0.8, 1.1)), (14,)),
    "SM_GC_SwardLong": (lambda l: gc_sward(112, 2.0, 46 if l == 0 else 18, (0.26, 0.48), "long", wid=(0.45, 0.8) if l == 0 else (0.8, 1.1), segs=2 - l), (14,)),
    "SM_GC_SwardDense": (lambda l: gc_sward(113, 2.0, 120, (0.10, 0.20)), ()), "SM_GC_Rosette": (lambda l: gc_rosette(103), ()),
    "SM_GC_Pebbles": (lambda l: gc_pebbles(104), ()), "SM_GC_Stones": (lambda l: gc_pebbles(105, 3, 0.4, 0.06, 0.16), ()),
    "SM_GC_Leaves": (lambda l: gc_litter(106), ()), "SM_GC_Twigs": (lambda l: gc_twigs(107), ()), "SM_GC_Shells": (lambda l: gc_shells(108), ()),
}


def main():
    reset()
    path = os.path.join(OUT, "lods.json")
    lods = json.load(open(path)) if ONLY and os.path.exists(path) else {}
    for name, (fn, dist) in PLANTS.items():
        if ONLY and not any(name.startswith(o) for o in ONLY):
            continue
        tris = []
        for lod in range(len(dist) + 1):
            sub = f"lod{lod}" if lod else ""
            os.makedirs(os.path.join(OUT, sub), exist_ok=True)
            b = tree_card(name) if lod == 4 else fn(lod)
            tris.append(b.tris())
            b.export(name, sub)
        lods[name] = {"dist": list(dist), "tris": tris}
        print("PLANT", name, tris, flush=True)
    json.dump(lods, open(path, "w"), indent=1)
    print("VEG_DONE", len(lods))


main()
