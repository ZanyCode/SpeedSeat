"""Mesh helpers for build_cessna.py and build_cockpit.py (run inside Blender)."""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import cessna_shape as S


class Mesh:
    """collects pieces: positions, faces, material, colour, paint texture"""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.col = self.bm.loops.layers.float_color.new("Col")

    def face(self, vs, mat, colour=(1, 1, 1), uvfn=None, smooth=True):
        try:
            f = self.bm.faces.new(vs)
        except ValueError:
            return None
        f.material_index, f.smooth = mat, smooth
        for lp in f.loops:
            lp[self.col] = (*colour, 1)
            lp[self.uv].uv = uvfn(lp.vert.co) if uvfn else S.uv("white", 0.5, 0.5)
        return f

    def rings(self, rings, mat, colour=(1, 1, 1), uvfn=None, close=True, caps=(False, False), smooth=True, flip=False):
        """skin through rows of points; uvfn(co) or None"""
        vr = [[self.bm.verts.new(p) for p in r] for r in rings]
        n = len(vr[0])
        fs = []
        for a, b in zip(vr, vr[1:]):
            for i in range(n if close else n - 1):
                j = (i + 1) % n
                q = (a[i], a[j], b[j], b[i])
                fs.append(self.face(q[::-1] if flip else q, mat, colour, uvfn, smooth))
        for on, r, rev in ((caps[0], vr[0], not flip), (caps[1], vr[-1], flip)):
            if on:
                # own vertices: a flat end with a hard edge
                fs.append(self.face([self.bm.verts.new(v.co) for v in (reversed(r) if rev else r)], mat, colour, uvfn, False))
        return [f for f in fs if f]

    def tube(self, pts, r, mat, colour=(1, 1, 1), n=10, uvfn=None, squash=1.0, caps=True, axis=(1, 0, 0)):
        """tube along points; r: number or one per point; squash: width across `axis` relative to along it (streamline section)"""
        pts = [Vector(p) for p in pts]
        rs = r if isinstance(r, (list, tuple)) else [r] * len(pts)
        rings = []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            u = Vector(axis) - t * t.dot(Vector(axis))
            u = u.normalized() if u.length > 0.1 else t.orthogonal().normalized()
            v = t.cross(u).normalized()
            rings.append([p + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n) * squash) * rs[i] for k in range(n)])
        return self.rings(rings, mat, colour, uvfn, True, (caps, caps), flip=False)

    def lathe(self, prof, origin, axis, mat, colour=(1, 1, 1), n=24, uvfn=None, caps=(False, False)):
        """(distance along the axis, radius) profile turned around an axis"""
        ax = Vector(axis).normalized()
        u = ax.orthogonal().normalized()
        if abs(ax.x) > 0.9:
            u = Vector((0, 0, 1))
        v = ax.cross(u)
        o = Vector(origin)
        return self.rings([[o + ax * a + (u * math.cos(2 * math.pi * k / n) + v * math.sin(2 * math.pi * k / n)) * max(r, 1e-4) for k in range(n)] for a, r in prof], mat, colour, uvfn, True, caps)

    def box(self, lo, hi, mat, colour=(1, 1, 1), bevel=0.0, xf=None, uvfn=None):
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        for v in t.verts:
            v.co = Vector((lo[k] + hi[k]) / 2 + v.co[k] * (hi[k] - lo[k]) for k in range(3))
        if bevel:
            bmesh.ops.bevel(t, geom=t.edges[:] + t.verts[:], offset=bevel, segments=2, affect="EDGES", profile=0.5)
        self.merge(t, mat, colour, uvfn, xf, smooth=bool(bevel))

    def merge(self, t, mat, colour=(1, 1, 1), uvfn=None, xf=None, smooth=True):
        if xf:
            t.transform(xf)
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        m = {v: self.bm.verts.new(v.co) for v in t.verts}
        for f in t.faces:
            self.face([m[v] for v in f.verts], mat, colour, uvfn, smooth)
        t.free()


def prism(poly, y0, y1, mat=1):
    """side view polygon (x, z) as a body between y0 and y1; its faces carry material 1"""
    bm = bmesh.new()
    a = [bm.verts.new((x_, y0, z_)) for x_, z_ in poly]
    b = [bm.verts.new((x_, y1, z_)) for x_, z_ in poly]
    n = len(poly)
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(n):
        bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = mat
    return bm


def raw(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for k in ("Skin", "Cut"):
        me.materials.append(bpy.data.materials.get(k) or bpy.data.materials.new(k))
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def boolean(ob, cutters, op):
    """bmesh of `ob` after cutting; faces that come from a cutter have material 1"""
    for c in cutters:
        m = ob.modifiers.new("b", "BOOLEAN")
        m.object, m.operation, m.solver = c, op, "EXACT"
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    bm.from_mesh(ob.evaluated_get(dg).to_mesh())
    ob.modifiers.clear()
    return bm


def ellipse(cy, cz, ry, rz, n=28, e=2.6):
    return [(cy + ry * math.copysign(abs(math.cos(a)) ** (2 / e), math.cos(a)), cz + rz * math.copysign(abs(math.sin(a)) ** (2 / e), math.sin(a)))
            for a in (2 * math.pi * k / n for k in range(n))]


def prism_x(poly, x0, x1):
    """front view polygon (y, z) as a body between x0 and x1"""
    bm = prism(poly, x0, x1)
    for v in bm.verts:
        v.co = Vector((v.co.y, v.co.x, v.co.z))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def loops_of(bm):
    """closed rows of points along the open edges"""
    left = {e for e in bm.edges if e.is_boundary}
    out = []
    while left:
        e = left.pop()
        v0, v = e.verts
        row = [v0, v]
        while v is not v0:
            e = next((q for q in v.link_edges if q in left), None)
            if e is None:
                break
            left.discard(e)
            v = e.other_vert(v)
            row.append(v)
        out.append([q.co.copy() for q in row[:-1]])
    return out


def thin(row, d):
    """drop points closer than d"""
    out = [row[0]]
    for p in row[1:]:
        if (p - out[-1]).length > d:
            out.append(p)
    if (out[0] - out[-1]).length < d:
        out.pop()
    return out


def orient(meshes, eyes, rays, aim=None, clear=()):
    """Turns loose pieces round that are seen from behind (the game does not draw such faces): every piece is judged by the
    rays that reach it from the eye points. meshes: [(bmesh, offset)]; aim: half size of the box the rays go to (default: all
    around); clear: material numbers rays pass through."""
    pieces, home, owner, verts, polys = [], [], [], [], []
    for bm, off in meshes:
        bm.faces.ensure_lookup_table()
        bm.verts.index_update()
        n0 = len(verts)
        verts += [v.co + Vector(off) for v in bm.verts]
        piece = {}
        for f0 in bm.faces:
            if f0 not in piece:
                k, st = len(pieces), [f0]
                pieces.append([f0])
                home.append(bm)
                piece[f0] = k
                while st:
                    for v in st.pop().verts:
                        for g in v.link_faces:
                            if g not in piece:
                                piece[g] = k
                                pieces[k].append(g)
                                st.append(g)
        for f in bm.faces:
            if f.material_index not in clear:
                polys.append([n0 + v.index for v in f.verts])
                owner.append(piece[f])
    tree = BVHTree.FromPolygons(verts, polys)
    score = [0] * len(pieces)
    for e in (Vector(e) for e in eyes):
        for k in range(rays):
            z = 1 - 2 * (k + 0.5) / rays
            r, a = math.sqrt(1 - z * z), k * 2.39996323
            d = Vector((math.cos(a) * r, math.sin(a) * r, z))
            if aim:
                d = (Vector(d[i] * aim[i] for i in range(3)) - e).normalized()
            _, nor, i, _ = tree.ray_cast(e, d)
            if i is not None:
                score[owner[i]] += 1 if nor.dot(d) < 0 else -1
    turned = [k for k, s in enumerate(score) if s < 0]
    for bm, _ in meshes:
        bmesh.ops.reverse_faces(bm, faces=[f for k in turned if home[k] is bm for f in pieces[k]])
    print("ORIENT", len(turned), "of", len(pieces), "pieces turned round")


def clean(bm):
    """triangles only, none without area: Unreal's importer refuses a whole mesh because of one flat polygon"""
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_area() < 1e-9], context="FACES")
    bmesh.ops.delete(bm, geom=[e for e in bm.edges if not e.link_faces], context="EDGES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
