"""Shapes, wear pictures and export for Tools/build_fort_vehicles.py (Blender 5.2, headless).

Metres, +x forwards, +y LEFT, +z up (Unreal flips y on import). Every shape carries its look:
  vertex colour  tint, alpha = how easily the paint chips (0: rubber, cloth, bare metal)
  UV "UVMap"     metres (box projection), or a region of T_Fort_Atlas
  UV "Mask"      one own place for every face: T_Fort_<x>_Mask (R shade in corners, G worn edges, B dust and streaks of rain), T_Fort_<x>_Camo
  UV "Surface"   roughness, metal
"""
import math
import os
import time

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("FORT_VEHICLES_OUT") or os.path.join(HERE, "out", "fort_vehicles")
os.makedirs(OUT, exist_ok=True)
rad = math.radians
T = Matrix.Translation


def RX(a): return Matrix.Rotation(rad(a), 4, "X")
def RY(a): return Matrix.Rotation(rad(a), 4, "Y")
def RZ(a): return Matrix.Rotation(rad(a), 4, "Z")


ALONG_X = RZ(-90)          # turns the axis of a lathe (y) forwards
ALONG_Z = RX(90)           # ... upwards


class Look:
    def __init__(self, colour, rough=.7, metal=0.0, chip=1.0, mat="M_FortMetal"):
        self.colour, self.rough, self.metal, self.chip, self.mat = colour, rough, metal, chip, mat
        self.thin = mat in ("M_FortGlass", "M_FortPane")
        self.tidy = False                                       # wiped now and then: hardly any mud (seats, instruments)

    def but(self, **k):
        q = Look(self.colour, self.rough, self.metal, self.chip, self.mat)
        q.tidy = self.tidy
        for a, v in k.items():
            setattr(q, a, v)
        return q


SEAM = Look((.006, .006, .006), .95, 0, 0)
SEAM.thin = True                        # not in the bake: stays dark
ATLASL = Look((1, 1, 1), .6, 0, 0, "M_FortAtlas")
MATS = {}


def material(name):
    if name not in MATS:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        MATS[name] = m
    return MATS[name]


def sstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def rrect(cx, cy, w, h, r, n=3):
    """outline of a rounded rectangle"""
    out = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(n + 1):
            a = rad(a0 + 90 * i / n)
            out.append((cx + sx * (w / 2 - r) + r * math.cos(a), cy + sy * (h / 2 - r) + r * math.sin(a)))
    return out


def bend(pts, r=.08, n=4):
    """rounds the corners of a line like a tube bender"""
    P = [Vector(p) for p in pts]
    out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = a - b, c - b
        ang = u.angle(v)
        if math.pi - ang < rad(4):
            out.append(b)
            continue
        d = min(r / math.tan(ang / 2), .45 * u.length, .45 * v.length)
        s, e = b + u.normalized() * d, b + v.normalized() * d
        out += [(s * (1 - t) + b * t) * (1 - t) + (b * (1 - t) + e * t) * t for t in (i / n for i in range(n + 1))]
    out.append(P[-1])
    return out


class Part:
    """one exported mesh"""

    def __init__(self, name):
        self.name = name
        self.strips = set()                                     # faces of seams()
        self.V, self.F, self.A, self.UV = [], [], [], []       # points, faces, look of each face, atlas coordinates of each face or None
        self.warp = None                                        # co -> co, for everything added while it is set (wreck)
        self.m = Matrix()                                       # the same for a movement
        self.tint = None                                        # (co, look) -> colour, chip for everything added while it is set (soot)
        self.tints = {}
        self.fine = 0.0                                         # longest edge of what is added while it is set (bent things need points)
        self.lid = set()                                        # faces that the version with the open bonnet leaves out
        self.lines = []                                         # drawn into the picture of wear: kind, width, points

    # ---------------------------------------------------------------- basics
    def add(self, bm, look, bevel=0.0, seg=1, mirror=False, uv=None, m=None, recalc=True, cuts=0.0):
        if recalc:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            if all(len(e.link_faces) == 2 for e in bm.edges) and bm.calc_volume(signed=True) < 0:       # flat closed panels sometimes come out inside out
                bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        if bevel:
            es = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > rad(28)]
            if es:
                bmesh.ops.bevel(bm, geom=es, offset=bevel, offset_type="OFFSET", segments=seg, profile=.5, affect="EDGES", clamp_overlap=True)
        cuts = cuts or self.fine
        if cuts:
            for ax in range(3):
                lo, hi = min(v.co[ax] for v in bm.verts), max(v.co[ax] for v in bm.verts)
                n = int((hi - lo) / cuts)
                for i in range(1, n + 1):
                    co, no = Vector(), Vector()
                    co[ax], no[ax] = lo + (hi - lo) * i / (n + 1), 1
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, dist=1e-5)
        if uv is None and not callable(look) and look.mat in ("M_FortPane", "M_FortGlass"):                 # 0..1 over the pane: dirt lies at its rim
            lo, hi = [min(v.co[k] for v in bm.verts) for k in range(3)], [max(v.co[k] for v in bm.verts) for k in range(3)]
            ax = [k for k in range(3) if k != min(range(3), key=lambda k: hi[k] - lo[k])]
            uv = lambda co: tuple((co[k] - lo[k]) / max(hi[k] - lo[k], 1e-6) for k in ax)      # noqa: E731
        bm.verts.index_update()
        looks = [look(f.calc_center_median(), f.normal) for f in bm.faces] if callable(look) else [look] * len(bm.faces)
        M = self.m @ m if m is not None else self.m
        for s in ((1, -1) if mirror else (1,)):
            n0 = len(self.V)
            for v in bm.verts:
                p = M @ Vector((v.co.x, v.co.y, v.co.z))
                p.y *= s
                self.V.append(self.warp(p) if self.warp else p)
            for f, lk in zip(bm.faces, looks):
                ix = [n0 + v.index for v in f.verts]
                uvs = [uv(v.co) for v in f.verts] if uv else None
                if s < 0:
                    ix.reverse()
                    uvs = uvs[::-1] if uvs else None
                if self.tint and not lk.thin:
                    self.tints[len(self.F)] = self.tint
                self.F.append(ix)
                self.A.append(lk)
                self.UV.append(uvs)
        bm.free()

    def box(self, x0, x1, y0, y1, z0, z1, look, bevel=.008, **k):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        for v in bm.verts:
            v.co = Vector((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
        self.add(bm, look, min(bevel, .3 * min(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))), **k)

    def cbox(self, c, s, look, bevel=.008, rot=None, **k):
        """box by its middle and edge lengths, turned about the middle"""
        m = T(c) @ (rot or Matrix())
        self.box(-s[0] / 2, s[0] / 2, -s[1] / 2, s[1] / 2, -s[2] / 2, s[2] / 2, look, bevel, m=m, **k)

    def hull(self, pts, look, bevel=.008, **k):
        """prism: the lower half of the points and the upper half, both in the same order"""
        bm = bmesh.new()
        v = [bm.verts.new(p) for p in pts]
        n = len(pts) // 2
        bm.faces.new(v[:n])
        bm.faces.new(v[n:])
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((v[i], v[j], v[n + j], v[n + i]))
        self.add(bm, look, bevel, **k)

    def plate(self, poly, plane, a, b, look, bevel=.004, holes=(), **k):
        """outline in a plane (xz, yz, xy) with thickness from a to b along the third axis"""
        def pt(p, d):
            return Vector((p[0], d, p[1])) if plane == "xz" else Vector((d, p[0], p[1])) if plane == "yz" else Vector((p[0], p[1], d))
        bm = bmesh.new()
        rings = [[bm.verts.new(pt(p, a)) for p in q] for q in (poly, *holes)]
        es = [bm.edges.new((r[i], r[(i + 1) % len(r)])) for r in rings for i in range(len(r))]
        if holes:
            bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=True, edges=es)
        else:
            bm.faces.new(rings[0])
        q = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
        bmesh.ops.translate(bm, verts=[g for g in q["geom"] if isinstance(g, bmesh.types.BMVert)], vec=pt((0, 0), b) - pt((0, 0), a))
        self.add(bm, look, bevel, **k)

    def tube(self, pts, r, look, sides=8, closed=False, cap=True, flat=1.0, **k):
        bm = bmesh.new()
        Q = [Vector(p) for p in pts]
        rs = r if isinstance(r, (list, tuple)) else [r] * len(Q)
        rings, up, n = [], None, len(Q)
        for i, p in enumerate(Q):
            nx, pv = (Q[(i + 1) % n], Q[i - 1]) if closed else (Q[min(i + 1, n - 1)], Q[max(i - 1, 0)])
            t = ((nx - p).normalized() + (p - pv).normalized()).normalized()
            a = (up - t * up.dot(t)).normalized() if up else t.orthogonal().normalized()
            up = a
            b = t.cross(a)
            rings.append([bm.verts.new(p + (a * math.cos(2 * math.pi * j / sides) + b * math.sin(2 * math.pi * j / sides) * flat) * rs[i]) for j in range(sides)])
        if closed:
            off = min(range(sides), key=lambda o: sum((rings[-1][j].co - rings[0][(j + o) % sides].co).length for j in range(sides)))
            rings.append([rings[0][(j + off) % sides] for j in range(sides)])
        for A, B in zip(rings, rings[1:]):
            for j in range(sides):
                bm.faces.new((A[j], A[(j + 1) % sides], B[(j + 1) % sides], B[j]))
        if cap and not closed:
            bm.faces.new(rings[0])
            bm.faces.new(rings[-1])
        self.add(bm, look, **k)

    def lathe(self, prof, look, at=(0, 0, 0), rot=None, sides=20, caps=True, **k):
        """profile (radius, along) turned about y, then turned by rot and moved"""
        bm = bmesh.new()
        rings = []
        for r, y in prof:
            rings.append([bm.verts.new((0, y, 0))] if r < 1e-4 else
                         [bm.verts.new((r * math.cos(2 * math.pi * j / sides), y, r * math.sin(2 * math.pi * j / sides))) for j in range(sides)])
        for A, B in zip(rings, rings[1:]):
            for j in range(sides):
                i = (j + 1) % sides
                f = list(dict.fromkeys([A[j % len(A)], A[i % len(A)], B[i % len(B)], B[j % len(B)]]))
                if len(f) > 2:
                    bm.faces.new(f)
        for r in (rings[0], rings[-1]) if caps else ():
            if len(r) > 2:
                bm.faces.new(r)
        self.add(bm, look, m=T(at) @ (rot or Matrix()), **k)

    def ball(self, c, r, look, scale=(1, 1, 1), seg=14, half=False, **k):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(4, seg * 2 // 3), radius=1)
        if half:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(0, 0, 1), clear_inner=True)
        for v in bm.verts:
            v.co = Vector((c[0] + v.co.x * r * scale[0], c[1] + v.co.y * r * scale[1], c[2] + v.co.z * r * scale[2]))
        self.add(bm, look, **k)

    def loft(self, rings, look, caps=(True, True), closed=True, **k):
        """skin over rings with the same number of points"""
        bm = bmesh.new()
        v = [[bm.verts.new(p) for p in r] for r in rings]
        n = len(rings[0])
        for A, B in zip(v, v[1:]):
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                q = [A[i], A[j], B[j], B[i]]
                if (A[i].co - A[j].co).length < 1e-6:
                    q = [A[i], B[j], B[i]]
                elif (B[i].co - B[j].co).length < 1e-6:
                    q = [A[i], A[j], B[i]]
                try:
                    bm.faces.new(q)
                except ValueError:
                    pass
        if closed:
            for c, r in zip(caps, (v[0], v[-1])):
                if c:
                    bm.faces.new(r)
        bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:])
        self.add(bm, look, **k)

    def sheet(self, rows, look, thick=.004, **k):
        """cloth or sheet metal through rows of points, both sides drawn"""
        bm = bmesh.new()
        v = [[bm.verts.new(p) for p in r] for r in rows]
        for A, B in zip(v, v[1:]):
            for i in range(len(A) - 1):
                bm.faces.new((A[i], A[i + 1], B[i + 1], B[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=thick)
        self.add(bm, look, **k)

    def panel(self, c, look, thick=.02, holes=(), bevel=.003, outline=None, **k):
        """sheet between four corners (lower left, lower right, upper right, upper left seen from outside), thickness inwards;
        holes and outline: polygons in shares of the two edges"""
        c = [Vector(q) for q in c]
        n = ((c[1] - c[0]).cross(c[3] - c[0])).normalized()
        at = lambda u, v, d: (c[0] * (1 - u) + c[1] * u) * (1 - v) + (c[3] * (1 - u) + c[2] * u) * v - n * d      # noqa: E731
        bm = bmesh.new()
        rings = [[bm.verts.new((*p, 0)) for p in q] for q in (outline or [(0, 0), (1, 0), (1, 1), (0, 1)], *holes)]
        es = [bm.edges.new((r[i], r[(i + 1) % len(r)])) for r in rings for i in range(len(r))]
        if holes:
            bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=True, edges=es)
        else:
            bm.faces.new(rings[0])
        if thick:
            q = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
            bmesh.ops.translate(bm, verts=[g for g in q["geom"] if isinstance(g, bmesh.types.BMVert)], vec=(0, 0, 1))
        for v in bm.verts:
            v.co = at(v.co.x, v.co.y, v.co.z * thick)
        self.add(bm, look, bevel, recalc=bool(thick), **k)

    # ---------------------------------------------------------------- drawn details (no triangles)
    def line(self, pts, w=.009, kind="gap", closed=False):
        """joint of two sheets (gap), weld seam (weld); w = width"""
        q = [self.m @ Vector(p) for p in pts]
        self.lines.append((kind, w, q + q[:1] if closed else q))

    def paint(self, pts, w, look):
        """painted stroke that lies on the skin (draught marks)"""
        self.lines.append(("paint", w, [self.m @ Vector(p) for p in pts], look))

    def seams(self):
        """joints, weld beads, studs and painted strokes as thin real strips on the finished skin: sharp at every distance, a drawn line is only as fine as the picture of wear"""
        from mathutils.bvhtree import BVHTree
        own = [i for i, a in enumerate(self.A) if not a.thin]
        if not own or not self.lines:
            return
        for i in list(own):                                       # a twisted panel gets its diagonal here: every program picks its own, and strips would sink under it
            f = self.F[i]
            if len(f) != 4:
                continue
            a, b, c, d = (Vector(self.V[k]) for k in f)
            n = (b - a).cross(c - a)
            if n.length < 1e-9 or abs((d - a).dot(n.normalized())) < .0008:
                continue
            o = 0 if (c - a).length <= (d - b).length else 1
            turn = lambda q: [q[(o + k) % 4] for k in range(4)]      # noqa: E731
            f, uv = turn(f), self.UV[i] and turn(self.UV[i])
            self.F[i], self.UV[i] = tuple(f[:3]), uv and uv[:3]
            own.append(len(self.F))
            if i in self.lid:
                self.lid.add(len(self.F))
            self.F.append((f[0], f[2], f[3]))
            self.A.append(self.A[i])
            if i in self.tints:
                self.tints[len(self.F) - 1] = self.tints[i]
            self.UV.append(uv and [uv[0], uv[2], uv[3]])
        tree = BVHTree.FromPolygons(self.V, [self.F[i] for i in own])
        was, self.m = self.m, Matrix()
        for kind, w, pts, *lk in self.lines:
            if kind not in ("gap", "weld", "stud", "paint"):
                continue
            q = [pts[0]]
            for a, b in zip(pts, pts[1:]):
                n = max(1, math.ceil((b - a).length / .045)) if kind != "stud" else 1
                q += [a.lerp(b, (i + 1) / n) for i in range(n)]
            hit = [tree.find_nearest(p, .10) for p in q]
            keep, k = [0], 0                                      # many samples, few points: a straight piece may leave the skin by 1 mm only, else it dives under the next facet
            while k < len(hit) - 1:
                e = k + 1
                while e + 1 < len(hit) and hit[k][0] is not None and hit[e + 1][0] is not None and hit[e][0] is not None:
                    a, b = hit[k][0], hit[e + 1][0]
                    d = b - a
                    if d.length < 1e-6 or hit[k][1].dot(hit[e + 1][1]) < .985 or any(h[0] is None or (h[0] - a - d * max(0, min(1, (h[0] - a).dot(d) / d.length_squared))).length > .0011 for h in hit[k + 1:e + 1]):
                        break
                    e += 1
                k = e
                keep.append(k)
            hit = [hit[i] for i in keep]
            if kind == "stud":
                co, no, ix, _ = hit[0]
                if co is None:
                    continue
                u = no.orthogonal().normalized()
                v = no.cross(u)
                bm = bmesh.new()
                ring = [bm.verts.new(co + (u * math.cos(t) + v * math.sin(t)) * w - no * .001) for t in (2 * math.pi * i / 6 for i in range(6))]
                top = bm.verts.new(co + no * w * .55)
                for i in range(6):
                    bm.faces.new((ring[i], ring[(i + 1) % 6], top))
                self._on(bm, self.A[own[ix]], own[ix])
                continue
            for (a, na, ia, _), (b, nb, ib, _) in zip(hit, hit[1:]):
                if a is None or b is None or (b - a).length < 1e-4 or na.dot(nb) < .3:
                    continue
                t = (b - a).normalized()
                sa, sb = t.cross(na).normalized() * w / 2, t.cross(nb).normalized() * w / 2
                e = t * w * .25
                bm = bmesh.new()
                if kind == "weld":
                    h = w * .30
                    A = [bm.verts.new(c) for c in (a - sa, a + na * h, a + sa)]
                    B = [bm.verts.new(c) for c in (b - sb, b + nb * h, b + sb)]
                    fs = [bm.faces.new((A[i + 1], A[i], B[i], B[i + 1])) for i in range(2)]
                    look = self.A[own[ia]]
                else:
                    h = .0035
                    fs = [bm.faces.new([bm.verts.new(c) for c in (a + sa + na * h - e, a - sa + na * h - e, b - sb + nb * h + e, b + sb + nb * h + e)])]
                    look = SEAM if kind == "gap" else lk[0]
                bm.normal_update()
                if fs[0].normal.dot(na) < 0:
                    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
                self._on(bm, look, own[ia])
        self.m = was

    def _on(self, bm, look, face):
        n = len(self.F)
        self.add(bm, look, recalc=False)
        self.strips.update(range(n, len(self.F)))
        if face in self.lid:                                       # what sits on the bonnet goes with it
            self.lid.update(range(n, len(self.F)))

    def rivets(self, pts, step=.09, r=.008, real=False):
        q = [self.m @ Vector(p) for p in pts]
        if real:
            for a, b in zip(q, q[1:]):
                n = max(1, round((b - a).length / step))
                self.lines += [("stud", r, [a.lerp(b, (i + .5) / n)] * 2) for i in range(n)]
            return
        for a, b in zip(q, q[1:]):
            n = max(1, round((b - a).length / step))
            for i in range(n):
                q0 = a.lerp(b, (i + .5) / n)
                self.lines.append(("rivet", r, [q0] * 2))
                if (i * 7 + round(q0.x * 31)) % 5 == 0:                                                 # some of them weep
                    self.lines.append(("rust", r * 1.6, [q0, q0 - Vector((0, 0, .06 + .02 * (i % 5)))]))

    def run(self, a, b, w):
        """streak of rust from a down to b, w wide at a"""
        self.lines.append(("rust", w, [self.m @ Vector(a), self.m @ Vector(b)]))

    # ---------------------------------------------------------------- details
    def bolts(self, pts, axis, look, r=.014, h=.010, sides=6, **k):
        q = Vector(axis).to_track_quat("Y", "Z").to_matrix().to_4x4()
        for p in pts:
            self.lathe([(r * 1.35, 0), (r * 1.35, h * .3), (r, h * .35), (r * .9, h), (0, h)], look, p, q, sides, **k)

    def weld(self, a, b, look, r=.008):
        self.tube([a, b], r, look, 5, cap=False)

    def handle(self, a, b, out, look, r=.010, **k):
        """grab handle from a to b standing off by the vector out"""
        a, b, o = Vector(a), Vector(b), Vector(out)
        self.tube(bend([a, a + o, b + o, b], o.length * .5, 3), r, look, 6, **k)

    def ladder(self, foot, top, width, n, look, r=.014, across=(0, 1, 0), **k):
        f, t, w = Vector(foot), Vector(top), Vector(across).normalized() * width / 2
        for s in (1, -1):
            self.tube([f + w * s, t + w * s], r * 1.2, look, 6, **k)
        for i in range(n):
            p = f.lerp(t, (i + .5) / n)
            self.tube([p - w, p + w], r, look, 6, cap=False, **k)

    def rail(self, pts, h, look, posts=1.0, r=.016, rows=2, closed=False):
        """hand rail over a line of points: posts about every `posts` metres"""
        P = [Vector(p) for p in pts]
        up = Vector((0, 0, 1))
        for q in range(rows):
            z = up * h * (1 - q / rows)
            self.tube([p + z for p in P], r if q == 0 else r * .7, look, 6, closed=closed)
        for a, b in zip(P, P[1:]):
            n = max(1, round((b - a).length / posts))
            for i in range(n):
                p = a.lerp(b, i / n)
                self.tube([p, p + up * h], r, look, 6, cap=False)
        if not closed:
            self.tube([P[-1], P[-1] + up * h], r, look, 6, cap=False)

    def decal(self, c, right, up, w, h, key, look=ATLASL, off=.003, nu=1, both=False):
        """picture of the atlas; c = middle, seen from the side to which right x up points"""
        u0, v0, u1, v1 = region(key)
        r, u = Vector(right).normalized(), Vector(up).normalized()
        n = r.cross(u)
        c = Vector(c) + n * off
        bm = bmesh.new()
        q = {}
        for i in range(nu + 1):
            for j in (0, 1):
                p = c + r * w * (i / nu - .5) + u * h * (j - .5)
                v = bm.verts.new(p)
                q[i, j] = v
        for i in range(nu):
            bm.faces.new((q[i, 0], q[i + 1, 0], q[i + 1, 1], q[i, 1]))
        if off:                                       # a thin picture: it must not shade what lies behind it (bake_masks)
            look = look.but(thin=True)
        self.add(bm, look, recalc=False, uv=lambda co: (u0 + (u1 - u0) * ((co - c).dot(r) / w + .5), v0 + (v1 - v0) * ((co - c).dot(u) / h + .5)))

    def wrap(self, fn, key, nu=6, nv=3, look=ATLASL):
        """picture of the atlas laid on a curved skin: fn(u, v) with u to the right and v up, 0..1, gives its points"""
        u0, v0, u1, v1 = region(key)
        bm = bmesh.new()
        lay = {}
        v = [[bm.verts.new(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
        for j in range(nv + 1):
            for i in range(nu + 1):
                lay[tuple(round(q, 5) for q in v[j][i].co)] = (u0 + (u1 - u0) * i / nu, v0 + (v1 - v0) * j / nv)
        for j in range(nv):
            for i in range(nu):
                bm.faces.new((v[j][i], v[j][i + 1], v[j + 1][i + 1], v[j + 1][i]))
        self.add(bm, look.but(thin=True), recalc=False, uv=lambda co: lay[tuple(round(q, 5) for q in co)])

    def lamp(self, c, axis, r, key, look, rim=.012, depth=.05, sides=16, mirror=False):
        """round lamp: housing with a rim, glass from the atlas"""
        ax = Vector(axis).normalized()
        q = ax.to_track_quat("Y", "Z").to_matrix().to_4x4()
        self.lathe([(r * .75, -depth), (r + rim, -depth * .4), (r + rim, rim * .8), (r, rim)], look, c, q, sides, mirror=mirror)
        u0, v0, u1, v1 = region(key)
        right = Vector((0, 0, 1)).cross(ax)
        right = right.normalized() if right.length > .1 else Vector((0, 1, 0))
        up = ax.cross(right)
        cc = Vector(c) + ax * (rim * .6)
        bm = bmesh.new()
        mid = bm.verts.new(cc + ax * r * .22)
        ring = [bm.verts.new(cc + (right * math.cos(2 * math.pi * j / sides) + up * math.sin(2 * math.pi * j / sides)) * r) for j in range(sides)]
        for j in range(sides):
            bm.faces.new((mid, ring[j], ring[(j + 1) % sides]))
        self.add(bm, ATLASL.but(rough=.15), recalc=False, mirror=mirror,
                 uv=lambda co: ((u0 + u1) / 2 + (u1 - u0) * .49 * (co - cc).dot(right) / r, (v0 + v1) / 2 + (v1 - v0) * .49 * (co - cc).dot(up) / r))
        if key == "head":                                               # domed glass before the reflector
            self.lathe([(r * .99, rim * .8), (r * .80, rim * .8 + r * .16), (r * .45, rim * .8 + r * .27), (0, rim * .8 + r * .31)], Look((.02, .028, .024), .05, chip=0, mat="M_FortGlass"), c, q, sides, mirror=mirror)

    # ---------------------------------------------------------------- finish
    def mesh(self):
        self.seams()
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.V, [], self.F)
        names = sorted({a.mat for a in self.A})
        for n in names:
            me.materials.append(material(n))
        me.polygons.foreach_set("material_index", [names.index(a.mat) for a in self.A])
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        for n in ("UVMap", "Mask", "Surface"):
            me.uv_layers.new(name=n)
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        u0, u2 = me.uv_layers["UVMap"].data, me.uv_layers["Surface"].data
        co = me.vertices
        for i_, (p, a, uv) in enumerate(zip(me.polygons, self.A, self.UV)):
            n = p.normal
            ax = max(range(3), key=lambda k: abs(n[k]))
            for q, li in enumerate(p.loop_indices):
                c = co[me.loops[li].vertex_index].co
                u0[li].uv = uv[q] if uv else (c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y)
                u2[li].uv = (a.rough, a.metal)
                col.data[li].color = (*a.colour, a.chip) if i_ not in self.tints else self.tints[i_](c, a)
        me.attributes.new("thin", "BOOLEAN", "FACE").data.foreach_set("value", [a.thin for a in self.A])
        me.attributes.new("strip", "BOOLEAN", "FACE").data.foreach_set("value", [i in self.strips and not a.thin for i, a in enumerate(self.A)])
        me.attributes.new("tidy", "FLOAT", "FACE").data.foreach_set("value", [float(a.tidy) for a in self.A])
        me.attributes.new("lid", "BOOLEAN", "FACE").data.foreach_set("value", [i in self.lid for i in range(len(self.F))])
        me.set_sharp_from_angle(angle=rad(38))
        if "M_FortCanvas" in names:                              # folds of cloth stay soft
            bm, k = bmesh.new(), names.index("M_FortCanvas")
            bm.from_mesh(me)
            for e in bm.edges:
                if len(e.link_faces) == 2 and all(f.material_index == k for f in e.link_faces) and e.calc_face_angle(0) < rad(84):
                    e.smooth = True
            bm.to_mesh(me)
            bm.free()
        me.validate(clean_customdata=False)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        ob["tris"] = sum(len(f) - 2 for f in self.F)
        return ob


REGIONS = {}


def region(key):
    x0, y0, x1, y1 = REGIONS[key]
    k = 5 if y1 - y0 < 200 else 2                              # the small versions of the picture mix neighbours at the border
    x0, y0, x1, y1 = (x0 + k) / 2048, (y0 + k) / 2048, (x1 - k) / 2048, (y1 - k) / 2048
    return x0, 1 - y1, x1, 1 - y0


# -------------------------------------------------------------------- pictures of wear
def only(ob):
    for x in bpy.context.selected_objects:
        x.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def weighted(ob):
    only(ob)
    w = ob.modifiers.new("w", "WEIGHTED_NORMAL")
    w.keep_sharp, w.weight = True, 60
    bpy.ops.object.modifier_apply(modifier=w.name)


def unwrap(obs, margin=.0022):
    """all parts of one vehicle share one picture"""
    for x in bpy.context.selected_objects:
        x.select_set(False)
    for ob in obs:
        ob.select_set(True)
        ob.data.uv_layers.active = ob.data.uv_layers["Mask"]
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    t0 = time.time()
    bpy.ops.uv.smart_project(angle_limit=rad(60), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    print("PART unwrap", obs[0].name, round(time.time() - t0, 1), "s", flush=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    for ob in obs:
        strips_on_skin(ob.data)


def strips_on_skin(me):
    """strokes, beads and studs take the wear of the skin below them: a place of their own in the picture is smaller than a pixel and comes out black"""
    from mathutils.bvhtree import BVHTree
    get = lambda n: [d.value for d in me.attributes[n].data] if n in me.attributes else [False] * len(me.polygons)      # noqa: E731
    strip, thin = get("strip"), get("thin")
    skin = [p for p in me.polygons if not strip[p.index] and not thin[p.index]]
    if not any(strip) or not skin:
        return
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in skin])
    uv = me.uv_layers["Mask"].data
    for p in me.polygons:
        if not strip[p.index]:
            continue
        ix = tree.find_nearest(p.center)[2]
        q = skin[ix]
        P = [me.vertices[i].co for i in q.vertices]
        U = [uv[i].uv.copy() for i in q.loop_indices]
        k = max(range(1, len(P) - 1), key=lambda i: (P[i] - P[0]).cross(P[i + 1] - P[0]).length)
        a, b = P[k] - P[0], P[k + 1] - P[0]
        aa, bb, ab = a.dot(a), b.dot(b), a.dot(b)
        det = aa * bb - ab * ab
        for li in p.loop_indices:
            d = me.vertices[me.loops[li].vertex_index].co - P[0]
            s, t = ((d.dot(a) * bb - d.dot(b) * ab) / det, (d.dot(b) * aa - d.dot(a) * ab) / det) if det > 1e-14 else (0, 0)
            w = U[0] + (U[k] - U[0]) * s + (U[k + 1] - U[0]) * t
            uv[li].uv = [min(max(w[i], min(u[i] for u in U)), max(u[i] for u in U)) for i in (0, 1)]


def use_gpu():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    if os.environ.get("BAKE") == "cpu":              # while games of others keep the graphics card busy, it is faster this way
        sc.cycles.device = "CPU"
        sc.render.threads_mode, sc.render.threads = "FIXED", 10
        return
    try:
        pf = bpy.context.preferences.addons["cycles"].preferences
        pf.compute_device_type = "OPTIX"
        pf.get_devices()
        for x in pf.devices:
            x.use = x.type != "CPU"
        sc.cycles.device = "GPU"
    except Exception as e:  # noqa: BLE001
        print("no GPU:", e)


def draw_lines(a, P, lines, salt=0.0, splash=()):
    """a: picture of wear, P: place of every texel; joints, seams, rivets and runs of rust"""
    size = a.shape[0]
    ok = np.isfinite(P).all(2) & (np.abs(P).max(2) < 90)
    ix = np.flatnonzero(ok.ravel())
    q = P.reshape(-1, 3)[ix]
    o = np.argsort(q[:, 0], kind="stable")
    ix, q = ix[o], q[o]
    f = a.reshape(-1, 3)
    st = np.linalg.norm(P[1:, :-1] - P[:-1, :-1], axis=2)
    px = float(np.median(st[(st > 1e-5) & (st < .2)]))              # metres per texel
    print("PART lines", len(lines), "texel", round(px * 1000, 1), "mm", flush=True)
    seg = [(k, w, u, v) for k, w, pts, *_ in lines if k not in ("stud", "paint") for u, v in zip(pts, pts[1:])]
    dark, lip, dust = np.ones(len(q), np.float32), np.zeros(len(q), np.float32), np.zeros(len(q), np.float32)
    for k, w, u, v in seg:
        u, v = np.array(u, np.float32), np.array(v, np.float32)
        h = max(w / 2, px * .6)
        thin = min(1, 1.3 * w / (2 * h))                            # finer than the picture can show: paler instead of wider
        R = h * 4 + px
        i0, i1 = np.searchsorted(q[:, 0], (min(u[0], v[0]) - R, max(u[0], v[0]) + R))
        c = q[i0:i1]
        m = np.flatnonzero((np.abs(c[:, 1:] - (u[1:] + v[1:]) / 2) < np.abs(u[1:] - v[1:]) / 2 + R).all(1))
        if not len(m):
            continue
        c = c[m]
        d = v - u
        t = np.clip(((c - u) @ d) / max(float(d @ d), 1e-9), 0, 1)
        r = np.linalg.norm(c - u - t[:, None] * d, axis=1)
        m += i0
        if k == "rust":
            half = np.maximum(w / 2 * (1 - .75 * t), px * .8)
            s = np.clip(1.5 - r / half, 0, 1) * (1 - t) ** .45
            lip[m] = np.maximum(lip[m], s)
            dark[m] = np.minimum(dark[m], 1 - .25 * s)
            dust[m] = np.maximum(dust[m], .62 * np.clip(1.5 - r / (half * 2.2), 0, 1) * (1 - t) ** .6)      # lime beside the rust
            continue
        core = np.clip(1.5 - r / h, 0, 1) * thin
        ring = np.clip(1 - np.abs(r / h - 2.1) / 1.1, 0, 1) * thin
        if k == "gap":
            dark[m] = np.minimum(dark[m], 1 - .40 * core)                       # the joint itself is a real strip (seams)
            lip[m] = np.maximum(lip[m], ring * .60)
            dust[m] = np.maximum(dust[m], ring * .42)
        elif k == "weld":
            dark[m] = np.minimum(dark[m], 1 - .45 * ring)
            lip[m] = np.maximum(lip[m], core * .60)
            dust[m] = np.maximum(dust[m], core * .30)
        else:
            dark[m] = np.minimum(dark[m], 1 - .60 * ring)
            lip[m] = np.maximum(lip[m], core * .45)
    f[ix, 0] *= dark
    f[ix, 1] = np.maximum(f[ix, 1] * np.minimum(1, dark * 1.4), lip)
    f[ix, 2] = np.maximum(f[ix, 2], dust)
    for x, ln, h in splash:                                         # what a wheel throws up behind itself: thick at the bottom, in rays
        b, z = x - q[:, 0], q[:, 2]
        ray = .72 + .28 * np.sin(np.arctan2(z, np.maximum(b, .02)) * 23 + 2 * np.sin(q[:, 0] * 9))
        f[ix, 2] = np.maximum(f[ix, 2], .95 * ray * np.clip(1.15 - b / ln, 0, 1) * np.clip(1.25 - z / h, 0, 1) * np.clip(b / .12 + .6, 0, 1))
    if salt:                                                        # dried spray above the water line
        z = q[:, 2] + .16 * np.sin(q[:, 0] * 1.7) + .09 * np.sin(q[:, 0] * 5.3 + 1)
        f[ix, 2] = np.maximum(f[ix, 2], salt * np.clip((.95 - z) / .8, 0, 1) * (q[:, 2] > .08))
    return a


def bake_masks(obs, name, size=2048, camo=1024, shade=.6, mud=1.0, ground=0.0, camo_scale=.42, seed=0.0, samples=32, edge=.022, lines=(), salt=0.0, bend=0.0, top=1.55, splash=(), drip=1.0):
    """T_Fort_<name>_Mask.png and _Camo.png (distance to the rim of a patch: sharp at every size)"""
    use_gpu()
    sc = bpy.context.scene
    unwrap(obs)
    copies = []
    for ob in obs:                                     # signs and panes stay out of it
        c = ob.copy()
        c.data = ob.data.copy()
        bpy.context.collection.objects.link(c)
        bm = bmesh.new()
        bm.from_mesh(c.data)
        lay, st = bm.faces.layers.bool.get("thin"), bm.faces.layers.bool.get("strip")
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[lay] or st and f[st]], context="FACES")
        bm.to_mesh(c.data)
        bm.free()
        copies.append(c)
        ob.hide_render = True
    full, obs = obs, copies
    floor = None
    if ground is not None:
        bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, ground - .002))
        floor = bpy.context.object
    m = bpy.data.materials.new("bake")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    out, em = N.new("ShaderNodeOutputMaterial"), N.new("ShaderNodeEmission")
    L.new(em.outputs[0], out.inputs[0])

    def math_(op, a, b=0.0, c=None):
        q = N.new("ShaderNodeMath")
        q.operation = op
        for i, v in enumerate((a, b) if c is None else (a, b, c)):
            if hasattr(v, "node"):
                L.new(v, q.inputs[i])
            else:
                q.inputs[i].default_value = v
        return q.outputs[0]

    def ramp(v, lo, hi):
        q = N.new("ShaderNodeMapRange")
        q.interpolation_type = "SMOOTHSTEP"
        L.new(v, q.inputs[0])
        q.inputs[1].default_value, q.inputs[2].default_value = lo, hi
        return q.outputs[0]

    geo, tc = N.new("ShaderNodeNewGeometry"), N.new("ShaderNodeTexCoord")
    ao = N.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = shade
    ao.samples = 6
    bev = N.new("ShaderNodeBevel")
    bev.samples = 4
    bev.inputs[0].default_value = edge
    dot = N.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    L.new(bev.outputs[0], dot.inputs[0])
    L.new(geo.outputs["True Normal"], dot.inputs[1])
    ao2 = N.new("ShaderNodeAmbientOcclusion")            # small corners: they do not chip, dust lies in them
    ao2.inputs["Distance"].default_value = .07
    ao2.samples = 4
    near = ao2.outputs["AO"]
    worn = math_("MULTIPLY", ramp(dot.outputs["Value"], .995, .84), ramp(near, .62, .86))

    def noise_(scale, stretch=(1, 1, 1), detail=4, bent=0.0):
        mp = N.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        mp.inputs["Location"].default_value = (seed, seed * .7, seed * 1.3)
        L.new(tc.outputs["Object"], mp.inputs[0])
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        n.inputs["Distortion"].default_value = bent
        L.new(mp.outputs[0], n.inputs["Vector"])
        return n.outputs[0]
    pos, nrm = N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], pos.inputs[0])
    L.new(geo.outputs["Normal"], nrm.inputs[0])
    up = ramp(nrm.outputs[2], .55, .95)
    side = math_("SUBTRACT", 1, math_("MINIMUM", math_("ABSOLUTE", nrm.outputs[2]), 1))
    # thrown up mud below, streaks of rain on the sides, dust that lies on top and in corners
    low = math_("MULTIPLY", ramp(math_("ADD", pos.outputs[2], math_("MULTIPLY", noise_(1.7), -.58 * top)), top + ground if ground is not None else -99, -.05 + (ground or 0)), mud)
    streak = math_("MULTIPLY", ramp(noise_(9.0, (1, 1, .06), 3), .50, .72), math_("MULTIPLY", side, .52))
    lie = math_("MULTIPLY", up, math_("ADD", .16, math_("MULTIPLY", ramp(noise_(1.6, detail=2), .30, .72), .36)))
    nook = math_("MULTIPLY", ramp(near, .80, .35), .75)
    dirt = math_("MAXIMUM", math_("MAXIMUM", low, streak), math_("MAXIMUM", lie, nook))
    tidy = N.new("ShaderNodeAttribute")
    tidy.attribute_name = "tidy"
    dirt = math_("MULTIPLY", dirt, math_("SUBTRACT", 1, math_("MULTIPLY", tidy.outputs["Fac"], .72)))
    comb = N.new("ShaderNodeCombineColor")
    L.new(ao.outputs["AO"], comb.inputs[0])
    L.new(worn, comb.inputs[1])
    L.new(dirt, comb.inputs[2])
    L.new(comb.outputs[0], em.inputs[0])
    tex = N.new("ShaderNodeTexImage")
    N.active = tex
    was = {}
    for ob in obs:
        was[ob] = list(ob.data.materials)
        for i in range(len(ob.data.materials)):
            ob.data.materials[i] = m
        ob.data.uv_layers.active = ob.data.uv_layers["Mask"]
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 8
    sc.render.bake.use_clear = True
    others = [o for o in bpy.data.objects if o not in obs and o is not floor]
    hid = {o: o.hide_render for o in others}
    for o in others:
        o.hide_render = True

    def run(tag, size, samples):
        im = bpy.data.images.new(name + tag, size, size, float_buffer=True, is_data=True)
        tex.image = im
        sc.cycles.samples = samples
        for x in bpy.context.selected_objects:
            x.select_set(False)
        for ob in obs:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        t0 = time.time()
        bpy.ops.object.bake(type="EMIT")
        print("PART bake", name + tag, round(time.time() - t0, 1), "s", flush=True)
        a = np.empty(size * size * 4, np.float32)
        im.pixels.foreach_get(a)
        bpy.data.images.remove(im)
        return a.reshape(size, size, 4)[::-1, :, :3].copy()
    a = run("_Mask", size, samples)
    c = a[..., 0]
    a[..., 0] = .4 * c + .15 * (np.roll(c, 1, 0) + np.roll(c, -1, 0) + np.roll(c, 1, 1) + np.roll(c, -1, 1))
    if lines or salt or splash:
        far = N.new("ShaderNodeVectorMath")                         # colours below 0 would be lost
        far.operation = "ADD"
        L.new(geo.outputs["Position"], far.inputs[0])
        far.inputs[1].default_value = (100, 100, 100)
        L.new(far.outputs[0], em.inputs[0])
        P = run("_Place", size, 1)
        P[P.max(2) < 1] = np.nan
        a = draw_lines(a, P - 100, [(k, w * drip if k == "rust" else w, *r) for k, w, *r in lines], salt, splash)
    save_png(a, f"T_Fort_{name}_Mask")
    if camo:
        big = noise_(camo_scale, (1, 1.25, 1.5), 1.6, bend)                 # bend: rounder patches, else they show the lattice of the noise
        L.new(big, em.inputs[0])
        c = run("_Camo", camo, 4)[..., 0]
        c = np.clip((c - .5) * 3 + .5, 0, 1)
        save_png(np.dstack([c, c, c]), f"T_Fort_{name}_Camo")
    for o, h in hid.items():
        o.hide_render = h
    for ob in copies:
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    for ob in full:
        ob.hide_render = False
    if floor:
        bpy.data.objects.remove(floor, do_unlink=True)


def save_png(a, name):
    """rows from the top, 0..1, as they are"""
    h, w = a.shape[:2]
    im = bpy.data.images.new(name, w, h, is_data=True)
    q = np.ones((h, w, 4), np.float32)
    q[..., :3] = np.clip(a, 0, 1)[::-1]
    im.pixels.foreach_set(q.ravel())
    im.filepath_raw, im.file_format = os.path.join(OUT, name + ".png"), "PNG"
    im.save()
    bpy.data.images.remove(im)


def export(ob, boxes=()):
    """boxes: simple collision, (x0, x1, y0, y1, z0, z1) each, or a list of points"""
    extra = []
    for i, b in enumerate(boxes):
        pts = b if isinstance(b, list) else [(x, y, z) for x in b[:2] for y in b[2:4] for z in b[4:]]
        bm = bmesh.new()
        for q in pts:
            bm.verts.new(q)
        bmesh.ops.convex_hull(bm, input=bm.verts)
        me = bpy.data.meshes.new(f"UCX_{ob.name}_{i:02d}")
        bm.to_mesh(me)
        bm.free()
        extra.append(bpy.data.objects.new(me.name, me))
        bpy.context.collection.objects.link(extra[-1])
    only(ob)
    for u in extra:
        u.select_set(True)
    for n in ("UVMap",):
        ob.data.uv_layers.active = ob.data.uv_layers[n]
    ob.data.color_attributes.active_color = ob.data.color_attributes["Col"]
    ob.data.color_attributes.render_color_index = 0
    at = ob.location.copy()
    ob.location = (0, 0, 0)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + ".fbx"), use_selection=True, axis_forward="X", axis_up="Z", bake_space_transform=True,
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, apply_unit_scale=True, colors_type="LINEAR")
    ob.location = at
    for u in extra:
        bpy.data.objects.remove(u, do_unlink=True)
    b = [Vector(v.co) for v in ob.data.vertices]
    lo, hi = [min(v[i] for v in b) for i in range(3)], [max(v[i] for v in b) for i in range(3)]
    size = {"min": [round(lo[0], 2), round(-hi[1], 2), round(lo[2], 2)], "max": [round(hi[0], 2), round(-lo[1], 2), round(hi[2], 2)], "triangles": sum(len(p.vertices) - 2 for p in ob.data.polygons)}
    print("PART", ob.name, size, [m.name for m in ob.data.materials])
    return size


def lump(co, k, f, seed=0.0):
    """noise vector for bent sheet metal"""
    p = co * f + Vector((seed, seed * 2, 0))
    return Vector((noise.noise(p), noise.noise(p + Vector((31, 0, 0))), noise.noise(p + Vector((0, 47, 0))))) * k


# ------------------------------------------------------------------ quick look in Blender
def preview_materials(name, spec):
    """roughly what Content/Python/fort_vehicle_materials.py makes in Unreal"""
    done = {}
    for key, m in list(MATS.items()):
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        N, L = nt.nodes, nt.links
        o, b = N.new("ShaderNodeOutputMaterial"), N.new("ShaderNodeBsdfPrincipled")
        L.new(b.outputs[0], o.inputs[0])

        def uv(n):
            q = N.new("ShaderNodeUVMap")
            q.uv_map = n
            return q.outputs[0]

        def img(f, u, data=True):
            q = N.new("ShaderNodeTexImage")
            q.image = bpy.data.images.load(os.path.join(OUT, f + ".png"), check_existing=True)
            if data:
                q.image.colorspace_settings.name = "Non-Color"
            L.new(u, q.inputs[0])
            return q

        def ma(op, a, b_=0.0):
            q = N.new("ShaderNodeMath")
            q.operation = op
            for i, v in enumerate((a, b_)):
                if hasattr(v, "node"):
                    L.new(v, q.inputs[i])
                else:
                    q.inputs[i].default_value = v
            return q.outputs[0]

        def mix(f, a, b_, kind="MIX"):
            q = N.new("ShaderNodeMix")
            q.data_type, q.blend_type = "RGBA", kind
            for i, v in ((0, f), (6, a), (7, b_)):
                if hasattr(v, "node"):
                    L.new(v, q.inputs[i])
                else:
                    q.inputs[i].default_value = (*v, 1) if isinstance(v, tuple) else v
            return q.outputs[2]
        step = lambda lo, hi, v: ma("MINIMUM", ma("MAXIMUM", ma("DIVIDE", ma("SUBTRACT", v, lo), hi - lo), 0), 1)      # noqa: E731
        vc = N.new("ShaderNodeVertexColor")
        vc.layer_name = "Col"
        sf = N.new("ShaderNodeSeparateXYZ")
        L.new(uv("Surface"), sf.inputs[0])
        if key == "M_FortAtlas":
            t = img("T_Fort_Atlas", uv("UVMap"), False)
            L.new(mix(1.0, t.outputs[0], vc.outputs[0], "MULTIPLY"), b.inputs["Base Color"])
            L.new(ma("GREATER_THAN", t.outputs[1], .5), b.inputs["Alpha"])
            L.new(sf.outputs[0], b.inputs["Roughness"])
            continue
        if key == "M_FortPane":
            b.inputs["Roughness"].default_value, b.inputs["Base Color"].default_value = .05, (.004, .007, .008, 1)
            continue
        if key == "M_FortGlass":
            b.inputs["Alpha"].default_value, b.inputs["Roughness"].default_value = .25, .05
            b.inputs["Base Color"].default_value = (.03, .04, .035, 1)
            continue
        k = N.new("ShaderNodeSeparateColor")
        L.new(img(f"T_Fort_{name}_Mask", uv("Mask")).outputs[0], k.inputs[0])
        d = N.new("ShaderNodeSeparateColor")
        L.new(img("T_Fort_Detail", uv("UVMap")).outputs[0], d.inputs[0])
        base = vc.outputs[0]
        paint = step(.7, .9, vc.outputs[1])
        if spec.get("camo"):
            c = img(f"T_Fort_{name}_Camo", uv("Mask")).outputs[0]
            base = mix(ma("MULTIPLY", step(.55, .57, c), paint), base, tuple(spec["camo"]))
        base = mix(ma("MULTIPLY", ma("SUBTRACT", d.outputs[0], .5), .16), base, (.6, .55, .4))
        ch = step(1.02, 1.06, ma("ADD", ma("MULTIPLY", k.outputs[1], .55), ma("MULTIPLY", d.outputs[1], .62)))
        ch = ma("MULTIPLY", ch, step(.2, .4, vc.outputs[1]))
        base = mix(ch, base, (.10, .075, .055))
        clean = step(.07, .30, sf.outputs[0])
        dirt = ma("MULTIPLY", step(.25, 1.0, ma("ADD", k.outputs[2], ma("MULTIPLY", ma("SUBTRACT", d.outputs[0], .5), .30))), ma("MULTIPLY", clean, .75 * spec.get("wear", 1)))
        base = mix(dirt, base, tuple(spec.get("dust", (.30, .215, .135))))
        sh = N.new("ShaderNodeCombineColor")
        a = ma("ADD", .35, ma("MULTIPLY", k.outputs[0], .65))
        for i in range(3):
            L.new(a, sh.inputs[i])
        L.new(mix(1.0, base, sh.outputs[0], "MULTIPLY"), b.inputs["Base Color"])
        L.new(ma("MAXIMUM", sf.outputs[0], dirt), b.inputs["Roughness"])
        L.new(ma("MULTIPLY", sf.outputs[1], ma("SUBTRACT", 1, dirt)), b.inputs["Metallic"])
    return done


def picture(path, cams, ground=0.0, res=(1280, 720), samples=32):
    use_gpu()
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, ground))
    fl = bpy.context.object
    gm = bpy.data.materials.new("G")
    gm.use_nodes = True
    next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (.27, .24, .20, 1)
    fl.data.materials.append(gm)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.rotation_euler, sun.data.angle = 4, (.75, .25, .8), .01
    bpy.context.collection.objects.link(sun)
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.45, .6, .85, 1), .8
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "AgX"
    for n, (loc, at, fov) in cams.items():
        cam.location = loc
        cam.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam.data.angle, cam.data.clip_start, cam.data.clip_end = rad(fov), .02, 900
        sc.render.filepath = f"{path}_{n}.png"
        bpy.ops.render.render(write_still=True)
    for o in (fl, sun, cam):
        bpy.data.objects.remove(o, do_unlink=True)
