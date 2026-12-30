"""Shapes, wear pictures and export for Tools/build_fort_vehicles.py (Blender 5.2, headless).

Metres, +x forwards, +y LEFT, +z up (Unreal flips y on import). Every shape carries its look:
  vertex colour  tint, alpha = how easily the paint chips (0: rubber, cloth, bare metal)
  UV "UVMap"     metres (box projection), or a region of T_Fort_Atlas
  UV "Mask"      one own place for every face: T_Fort_<x>_Mask (R shade in corners, G worn edges, B dust and streaks of rain), T_Fort_<x>_Camo
  UV "Surface"   roughness, metal
"""
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "fort_vehicles")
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

    def but(self, **k):
        q = Look(self.colour, self.rough, self.metal, self.chip, self.mat)
        for a, v in k.items():
            setattr(q, a, v)
        return q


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
        self.V, self.F, self.A, self.UV = [], [], [], []       # points, faces, look of each face, atlas coordinates of each face or None
        self.warp = None                                        # co -> co, for everything added while it is set (wreck)
        self.m = Matrix()                                       # the same for a movement

    # ---------------------------------------------------------------- basics
    def add(self, bm, look, bevel=0.0, seg=1, mirror=False, uv=None, m=None, recalc=True, cuts=0.0):
        if recalc:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bevel:
            es = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > rad(28)]
            if es:
                bmesh.ops.bevel(bm, geom=es, offset=bevel, offset_type="OFFSET", segments=seg, profile=.5, affect="EDGES", clamp_overlap=True)
        if cuts:
            for ax in range(3):
                lo, hi = min(v.co[ax] for v in bm.verts), max(v.co[ax] for v in bm.verts)
                n = int((hi - lo) / cuts)
                for i in range(1, n + 1):
                    co, no = Vector(), Vector()
                    co[ax], no[ax] = lo + (hi - lo) * i / (n + 1), 1
                    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, dist=1e-5)
        bm.verts.index_update()
        M = self.m @ m if m is not None else self.m
        for s in ((1, -1) if mirror else (1,)):
            n0 = len(self.V)
            for v in bm.verts:
                p = M @ Vector((v.co.x, v.co.y, v.co.z))
                p.y *= s
                self.V.append(self.warp(p) if self.warp else p)
            for f in bm.faces:
                ix = [n0 + v.index for v in f.verts]
                uvs = [uv(v.co) for v in f.verts] if uv else None
                if s < 0:
                    ix.reverse()
                    uvs = uvs[::-1] if uvs else None
                self.F.append(ix)
                self.A.append(look)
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

    def lathe(self, prof, look, at=(0, 0, 0), rot=None, sides=20, **k):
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
        for r in (rings[0], rings[-1]):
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
        self.add(bm, look, recalc=False, uv=lambda co: (u0 + (u1 - u0) * ((co - c).dot(r) / w + .5), v0 + (v1 - v0) * ((co - c).dot(u) / h + .5)))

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

    # ---------------------------------------------------------------- finish
    def mesh(self):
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
        for p, a, uv in zip(me.polygons, self.A, self.UV):
            n = p.normal
            ax = max(range(3), key=lambda k: abs(n[k]))
            for q, li in enumerate(p.loop_indices):
                c = co[me.loops[li].vertex_index].co
                u0[li].uv = uv[q] if uv else (c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y)
                u2[li].uv = (a.rough, a.metal)
                col.data[li].color = (*a.colour, a.chip)
        me.set_sharp_from_angle(angle=rad(38))
        me.validate(clean_customdata=False)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        ob["tris"] = sum(len(f) - 2 for f in self.F)
        return ob


REGIONS = {}


def region(key):
    x0, y0, x1, y1 = (v / 2048 for v in REGIONS[key])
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


def unwrap(obs, margin=.0012):
    """all parts of one vehicle share one picture"""
    for x in bpy.context.selected_objects:
        x.select_set(False)
    for ob in obs:
        ob.select_set(True)
        ob.data.uv_layers.active = ob.data.uv_layers["Mask"]
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=rad(60), island_margin=margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def use_gpu():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        pf = bpy.context.preferences.addons["cycles"].preferences
        pf.compute_device_type = "OPTIX"
        pf.get_devices()
        for x in pf.devices:
            x.use = x.type != "CPU"
        sc.cycles.device = "GPU"
    except Exception as e:  # noqa: BLE001
        print("no GPU:", e)


def bake_masks(obs, name, size=2048, camo=512, shade=.6, mud=1.0, ground=0.0, camo_scale=.42, seed=0.0, samples=48, edge=.022):
    """T_Fort_<name>_Mask.png and _Camo.png (distance to the rim of a patch: sharp at every size)"""
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    use_gpu()
    sc = bpy.context.scene
    unwrap(obs)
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
    ao.samples = 16
    bev = N.new("ShaderNodeBevel")
    bev.samples = 8
    bev.inputs[0].default_value = edge
    dot = N.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    L.new(bev.outputs[0], dot.inputs[0])
    L.new(geo.outputs["True Normal"], dot.inputs[1])
    ao2 = N.new("ShaderNodeAmbientOcclusion")            # small corners: they do not chip, dust lies in them
    ao2.inputs["Distance"].default_value = .07
    ao2.samples = 8
    near = ao2.outputs["AO"]
    worn = math_("MULTIPLY", ramp(dot.outputs["Value"], .995, .84), ramp(near, .62, .86))

    def noise_(scale, stretch=(1, 1, 1), detail=4):
        mp = N.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = stretch
        mp.inputs["Location"].default_value = (seed, seed * .7, seed * 1.3)
        L.new(tc.outputs["Object"], mp.inputs[0])
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        L.new(mp.outputs[0], n.inputs["Vector"])
        return n.outputs[0]
    pos, nrm = N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], pos.inputs[0])
    L.new(geo.outputs["Normal"], nrm.inputs[0])
    up = ramp(nrm.outputs[2], .55, .95)
    side = math_("SUBTRACT", 1, math_("MINIMUM", math_("ABSOLUTE", nrm.outputs[2]), 1))
    # thrown up mud below, streaks of rain on the sides, dust that lies on top and in corners
    low = math_("MULTIPLY", ramp(math_("ADD", pos.outputs[2], math_("MULTIPLY", noise_(1.7), -.9)), 1.05 + ground if ground is not None else -99, -.05 + (ground or 0)), mud)
    streak = math_("MULTIPLY", ramp(noise_(9.0, (1, 1, .06), 3), .50, .72), math_("MULTIPLY", side, .42))
    lie = math_("MULTIPLY", up, math_("MULTIPLY", ramp(noise_(2.3), .30, .72), .62))
    nook = math_("MULTIPLY", ramp(near, .80, .35), .75)
    dirt = math_("MAXIMUM", math_("MAXIMUM", low, streak), math_("MAXIMUM", lie, nook))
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
    sc.render.bake.margin = 6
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
        bpy.ops.object.bake(type="EMIT")
        a = np.empty(size * size * 4, np.float32)
        im.pixels.foreach_get(a)
        bpy.data.images.remove(im)
        return a.reshape(size, size, 4)[::-1, :, :3].copy()
    a = run("_Mask", size, samples)
    a[..., 0] = gaussian_filter(a[..., 0], .7)
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, f"T_Fort_{name}_Mask.png"))
    if camo:
        big = noise_(camo_scale, (1, 1.25, 1.5), 1.6)
        L.new(big, em.inputs[0])
        c = run("_Camo", camo, 4)[..., 0]
        c = np.clip((c - .5) * 3 + .5, 0, 1)
        Image.fromarray((c * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, f"T_Fort_{name}_Camo.png"))
    for ob, ms in was.items():
        for i, q in enumerate(ms):
            ob.data.materials[i] = q
    for o, h in hid.items():
        o.hide_render = h
    if floor:
        bpy.data.objects.remove(floor, do_unlink=True)


def export(ob):
    only(ob)
    for n in ("UVMap",):
        ob.data.uv_layers.active = ob.data.uv_layers[n]
    ob.data.color_attributes.active_color = ob.data.color_attributes["Col"]
    ob.data.color_attributes.render_color_index = 0
    at = ob.location.copy()
    ob.location = (0, 0, 0)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + ".fbx"), use_selection=True, axis_forward="X", axis_up="Z", bake_space_transform=True,
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, apply_unit_scale=True, colors_type="LINEAR")
    ob.location = at
    b = [Vector(v.co) for v in ob.data.vertices]
    lo, hi = [min(v[i] for v in b) for i in range(3)], [max(v[i] for v in b) for i in range(3)]
    size = {"min": [round(lo[0], 2), round(-hi[1], 2), round(lo[2], 2)], "max": [round(hi[0], 2), round(-lo[1], 2), round(hi[2], 2)], "triangles": sum(len(p.vertices) - 2 for p in ob.data.polygons)}
    print("PART", ob.name, size, [m.name for m in ob.data.materials])
    return size


def lump(co, k, f, seed=0.0):
    """noise vector for bent sheet metal"""
    p = co * f + Vector((seed, seed * 2, 0))
    return Vector((noise.noise(p), noise.noise(p + Vector((31, 0, 0))), noise.noise(p + Vector((0, 47, 0))))) * k
