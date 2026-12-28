"""Everything that stands and lies at the jeep course: gravel, stones, clods, tyre stacks and walls, gate, arrow board, fence, banners,
flags, marshal post -> Tools/out/course/SM_Course_*.fbx

    blender -b -P Tools/build_course_props.py [-- --render]

Origin on the ground, 1 unit = 1 m. Vertex colour = colour with baked shade; its alpha = how much of the course's earth sticks to it.
UV = box projection, one repeat per metre; timber and signs have the UVs of T_Course_Wood and T_Course_Signs (make_course_textures.py). Import: Content/Python/import_course.py.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "course")
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
rad = math.radians


def sstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


class Part:
    def __init__(self, name):
        self.name, self.bm, self.slots = name, bmesh.new(), []
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def add(self, verts, faces, color, smooth, slot="M_CourseLoose", uvs=None):
        """color(co, normal) -> r, g, b, earth; smooth: for all faces or for each; uvs: for each corner of each face"""
        if slot not in self.slots:
            self.slots.append(slot)
        v = [self.bm.verts.new(p) for p in verts]
        for k, f in enumerate(faces):
            try:
                face = self.bm.faces.new([v[i] for i in f])
            except ValueError:
                continue
            face.smooth = smooth if isinstance(smooth, bool) else smooth[k]
            face.material_index = self.slots.index(slot)
            if uvs:
                for lp, q in zip(face.loops, uvs[k]):
                    lp[self.uv].uv = q
            face.normal_update()
        self.bm.verts.index_update()
        for x in v:
            x.normal_update()
        for x in v:
            for lp in x.link_loops:
                n = x.normal if lp.face.smooth else lp.face.normal
                lp[self.col] = color(x.co, n)
                if uvs:
                    continue
                a = [abs(k) for k in lp.face.normal]
                k = a.index(max(a))
                lp[self.uv].uv = (x.co.y, x.co.z) if k == 0 else (x.co.x, x.co.z) if k == 1 else (x.co.x, x.co.y)

    def rock(self, at, size, tint, sub=1, flat=.7, crag=.35, smooth=False, sink=.3, earth=.5, seed=0):
        """a lump: an icosphere, cut by a few planes so that it gets faces, and roughened"""
        t = bmesh.new()
        bmesh.ops.create_icosphere(t, subdivisions=sub, radius=.5)
        rnd = random.Random(seed)
        cuts = []
        for _ in range(7):
            n = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
            cuts.append((n, rnd.uniform(.30, .46)))
        off = Vector((rnd.uniform(0, 99), rnd.uniform(0, 99), rnd.uniform(0, 99)))
        m = Matrix.Rotation(rnd.uniform(0, 6.3), 3, "Z") @ Matrix.Rotation(rnd.uniform(-.3, .3), 3, "X")
        sx, sy = rnd.uniform(.75, 1.2), rnd.uniform(.75, 1.2)
        vs = []
        for v in t.verts:
            p = v.co.copy()
            for n, d in cuts:
                o = p.dot(n) - d
                if o > 0:
                    p -= n * o * .92
            p *= 1 + crag * noise.noise(p * 3.1 + off) + (crag * .5 * noise.noise(p * 8 + off) if sub > 1 else 0)
            p = m @ Vector((p.x * sx, p.y * sy, p.z * flat))
            vs.append(p * size + Vector((at[0], at[1], at[2] + size * flat * (.5 - sink))))
        fs = [[v.index for v in f.verts] for f in t.faces if min(vs[v.index].z for v in f.verts) > -size * .4]
        t.free()
        top = at[2] + size * flat * (1 - sink)

        def color(co, n):
            up = sstep(at[2] - .01, top, co.z)
            ao = .66 + .34 * sstep(-.1, .8, up * .7 + n.z * .4)
            g = 1 + .25 * noise.noise(co * (3 / max(size, .02)) + off)
            return (tint[0] * ao * g, tint[1] * ao * g, tint[2] * ao * g, max(0, min(1, earth * (1.3 - up) + .35 * max(n.z, 0) * earth)))
        self.add(vs, fs, color, smooth)

    def finish(self, at=(0, 0, 0)):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        for s in self.slots:
            me.materials.append(mat(s))
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.color_attributes.render_color_index = 0
        for x in bpy.context.selected_objects:
            x.select_set(False)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, self.name + ".fbx"), use_selection=True, axis_forward="X", axis_up="Z", bake_space_transform=True,
                                 mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, apply_unit_scale=True, colors_type="LINEAR")
        print("PART", self.name, "tris", sum(len(p.vertices) - 2 for p in me.polygons))
        ob.location = at


def mat(name="M_CourseLoose"):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    vc = m.node_tree.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = .95
    m.node_tree.links.new(vc.outputs["Color"], b.inputs["Base Color"])
    if name != "M_CourseLoose":
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(OUT, "T_Course_Wood.png" if name == "M_CourseWood" else "T_Course_Signs.png"))
        x = m.node_tree.nodes.new("ShaderNodeVectorMath")
        x.operation = "MULTIPLY"
        m.node_tree.links.new(vc.outputs["Color"], x.inputs[0])
        m.node_tree.links.new(t.outputs["Color"], x.inputs[1])
        m.node_tree.links.new(x.outputs[0], b.inputs["Base Color"])
    return m


# linear colours: ironstone, weathered crust, quartz, dark basalt; earth is lighter than in the shade of the ruts
STONE = [(.26, .155, .105), (.33, .215, .145), (.21, .135, .098), (.38, .28, .20), (.42, .35, .28), (.19, .150, .125)]
EARTH = (.27, .170, .112)

rnd = random.Random(4)
for name, n in (("A", 64), ("B", 48)):
    g = Part("SM_Course_Gravel_" + name)
    for i in range(n):
        a, q = rnd.uniform(0, 6.3), rnd.random() ** .7
        s = min(.012 + rnd.expovariate(1 / .012), .062)
        x, y = .62 * q * math.cos(a), .46 * q * math.sin(a)
        g.rock((x, y, 0), s, rnd.choice(STONE), 1 if s > .022 else 0 or 1, rnd.uniform(.55, .9), .25, False, .30, .45, i * 7 + len(name))
    g.finish((0 if name == "A" else 2, 0, 0))

p = Part("SM_Course_Stones")
for i, (x, y, s) in enumerate(((0, 0, .17), (.21, .09, .085), (-.17, .13, .065), (.05, -.20, .11), (-.25, -.10, .045), (.30, -.12, .04))):
    p.rock((x, y, 0), s, STONE[(i * 2 + 1) % 6], 3 if s > .1 else 2, .72, .30, s > .1, .34, .6, 60 + i)
p.finish((4, 0, 0))

p = Part("SM_Course_Clods")
for i in range(24):
    a, q = rnd.uniform(0, 6.3), rnd.random() ** .6
    s = .025 + .10 * rnd.random() ** 2.6
    t = rnd.uniform(.8, 1.15)
    p.rock((.38 * q * math.cos(a), .32 * q * math.sin(a), 0), s, tuple(c * t for c in EARTH), 2 if s > .05 else 1, rnd.uniform(.55, .75), .40, True, .36, 1.0, 200 + i)
p.finish((6, 0, 0))


p = Part("SM_Course_Crumbs")           # what breaks off the edge of a rut, a hand wide
for i in range(7):
    a, q = rnd.uniform(0, 6.3), rnd.random() ** .6
    t = rnd.uniform(.80, 1.12)
    p.rock((.075 * q * math.cos(a), .075 * q * math.sin(a), 0), .010 + .028 * rnd.random() ** 2, tuple(c * t for c in EARTH), 1, rnd.uniform(.6, .85), .45, False, .28, 1.0, 400 + i)
p.finish((6, 3, 0))

p = Part("SM_Course_Rubble")           # broken earth of the hill: a few lumps with hard faces and their crumbs
for i, (x, y, s) in enumerate(((0, 0, .24), (.19, .06, .13), (-.13, .15, .10), (.05, -.19, .15), (-.20, -.06, .07), (.24, -.12, .06), (-.08, -.24, .05), (.12, .22, .055))):
    t = rnd.uniform(.80, 1.10)
    p.rock((x, y, 0), s, tuple(c * t for c in EARTH), 2, rnd.uniform(.62, .85), .45, False, .33, 1.0, 430 + i)
p.finish((6, 6, 0))


# ---- tyre stacks: whole tyres with treads of their own, one of them painted; the paint is worn off where it stands out, never cut off in teeth
def tyre(p, m, paint, seed, wear):
    """a tyre round Y, outer radius .36, .23 wide; closed surface: the tread blocks are part of it"""
    PITCH, STEP = 22, ((0, 0), (.05, 1), (.21, 1), (.26, 0))      # where in a pitch the groove lies: share, depth
    N, off = PITCH * len(STEP), Vector((seed * 3.7, seed, 0))
    #  radius, y, kind (0 rubber side, 1 shoulder, 2 tread)
    ring = [(.205, -.080, 0), (.212, -.098, 0), (.235, -.108, 0), (.268, -.113, 0), (.300, -.114, 0), (.328, -.110, 1), (.345, -.100, 1), (.355, -.078, 2), (.358, -.052, 2), (.359, -.012, 2), (.359, -.008, 3), (.359, .010, 3),
            (.359, .014, 2), (.358, .052, 2), (.355, .078, 2), (.345, .100, 1), (.328, .110, 1), (.300, .114, 0), (.268, .113, 0), (.235, .108, 0), (.212, .098, 0), (.205, .080, 0), (.245, .040, 0), (.250, 0, 0), (.245, -.040, 0)]
    vs, info = [], []
    for i in range(N):
        for r, y, k in ring:
            share, deep = STEP[i % len(STEP)]
            # the blocks of both halves are staggered and lean a little; a groove runs round the middle
            a = 2 * math.pi * (i // len(STEP) + share + (.5 if y > .009 and k else 0) + (1.1 * abs(y) if k else 0)) / PITCH
            groove = 0.0
            if k:
                groove = 1.0 if k == 3 else float(deep)
                r -= .013 * groove * (1 if k >= 2 else .8)
            q = Vector((r * math.cos(a), y, r * math.sin(a)))
            vs.append(m @ q)
            info.append((q, groove, k))
    R = len(ring)
    fs = [(i * R + j, i * R + (j + 1) % R, ((i + 1) % N) * R + (j + 1) % R, ((i + 1) % N) * R + j) for i in range(N) for j in range(R)]
    look = {tuple(round(c, 6) for c in v): k for v, k in zip(vs, info)}

    def color(co, n):
        q, groove, k = look[tuple(round(c, 6) for c in co)]
        rubber = Vector((.040, .038, .036)) * (1 + .5 * noise.noise(q * 14 + off))
        c = rubber
        dirt = .12 + .30 * noise.noise(q * 5 + off) + .5 * groove + .30 * max(n.z, 0) + .40 * sstep(.20, .0, co.z)
        if paint:
            # brushed on: thick on the outside, little inside, thin and gone in patches
            left = sstep(-.25, .10, wear + .55 * noise.noise(q * 4.5 + off) + .25 * noise.noise(q * 17 + off)) * sstep(.21, .245, math.hypot(q.x, q.z))
            c = rubber.lerp(Vector(paint) * (.82 + .2 * noise.noise(q * 9 + off)), left)
        ao = (.35 if math.hypot(q.x, q.z) < .25 else 1.0) * (1 - .45 * groove)
        return (c.x * ao, c.y * ao, c.z * ao, max(0.0, min(1.0, dirt)))
    # rubber is round at the sides, its blocks have edges
    p.add(vs, fs, color, [not (info[f[0]][2] and info[f[1]][2]) for f in fs])


UPM = Matrix.Rotation(rad(90), 4, "X")
WHITE, RED = (.62, .59, .53), (.38, .050, .032)
for name, stack, x in (("A", (None, WHITE, None), 8), ("B", (RED, WHITE, RED), 9.4), ("C", (WHITE, None), 10.8)):
    p = Part("SM_Course_Tyres_" + name)
    r2 = random.Random(name)
    z = -.022
    for i, paint in enumerate(stack):
        m = Matrix.Translation((r2.uniform(-.03, .03), r2.uniform(-.03, .03), z + .114)) @ Matrix.Rotation(rad(r2.uniform(-1.4, 1.4)), 4, "X") @ Matrix.Rotation(r2.uniform(0, 6.3), 4, "Z") @ UPM
        tyre(p, m, paint, i + ord(name), .16)
        z += .222
    # one fallen off
    if name == "C":
        m = Matrix.Translation((.565, .10, .305)) @ Matrix.Rotation(rad(58), 4, "Y") @ UPM
        tyre(p, m, RED, 9, .10)
        for i in range(7):      # its foot has dug itself in
            p.rock((.80 + r2.uniform(-.06, .10), .10 + .07 * (i - 3), -.02), r2.uniform(.08, .15), EARTH, 2, .5, .4, True, .36, 1.0, 440 + i)
    # earth has gathered round the foot
    for i in range(16):
        a = i / 16 * 6.283 + r2.uniform(-.15, .15)
        p.rock((.40 * math.cos(a), .40 * math.sin(a), -.02), r2.uniform(.06, .15), EARTH, 2, .5, .6, True, .38, 1.0, 400 + i)
    p.finish((x, 0, 0))

# ---- the venue. Fronts look to -Y, along the way is +X; the driver comes from -X
def dirty(z, n):
    """earth thrown up from below and dust lying on top"""
    return max(0.0, min(1.0, .75 * (1 - sstep(.0, .9, z)) + .25 * max(n.z, 0) + .08))


def pole(p, pts, r0, r1, seed, tint=1.0, seg=10, caps=True, rough=0.0):
    """round timber through pts: the grain runs along it, each pole shows another piece of the wood"""
    pts = [Vector(q) for q in pts]
    n, rs = len(pts), random.Random(seed)
    u0, v0, off = rs.random(), rs.random(), Vector((seed * 1.7, seed * .3, 0))
    vs, dist = [], [0.0]
    for a, b in zip(pts, pts[1:]):
        dist.append(dist[-1] + (b - a).length)
    side = None
    for i, q in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        side = (side - t * side.dot(t)).normalized() if side else t.orthogonal().normalized()
        up = t.cross(side)
        r = r0 + (r1 - r0) * dist[i] / dist[-1]
        for k in range(seg):
            a = 2 * math.pi * k / seg
            rr = r * (1 + .07 * noise.noise(Vector((math.cos(a), math.sin(a), dist[i] * 1.3)) + off))
            if rough:      # a trunk seen from close by: flat sides, dents, swollen where a branch was
                rr *= 1 + rough * (noise.noise(Vector((math.cos(a) * 1.8, math.sin(a) * 1.8, dist[i] * 3.7)) + off) + max(0, noise.noise(Vector((math.cos(a) * 1.3, math.sin(a) * 1.3, dist[i] * 2.1)) - off) - .25) * 2.2)
            vs.append(q + (side * math.cos(a) + up * math.sin(a)) * rr)
    round_ = max(1, round(2 * math.pi * r0 / .6 * 2)) / 2      # whole half turns of the texture, so that its seam falls on itself for thick poles
    fs, uv = [], []
    for i in range(n - 1):
        for k in range(seg):
            fs.append((i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k))
            a, b, c, d = u0 + k / seg * round_, u0 + (k + 1) / seg * round_, v0 + dist[i] / 1.4, v0 + dist[i + 1] / 1.4
            uv.append(((a, c), (b, c), (b, d), (a, d)))
    if caps:
        for i, order in ((0, -1), (n - 1, 1)):
            fs.append(tuple(i * seg + k for k in range(seg))[::order])
            uv.append(tuple((u0 + .08 * math.cos(6.283 * k / seg), v0 + .03 * math.sin(6.283 * k / seg)) for k in range(seg))[::order])

    def color(co, nn):
        g = tint * (1 + .12 * noise.noise(co * 1.1 + off))
        return (g, g * .985, g * .96, dirty(co.z, nn))
    p.add(vs, fs, color, [len(f) == 4 and seg > 4 for f in fs], "M_CourseWood", uv)


def board(p, lo, hi, seed, tint=1.0, m=None):
    """sawn timber between two corners, the grain along its longest side"""
    rs = random.Random(seed)
    u0, v0 = rs.random(), rs.random()
    d = [hi[i] - lo[i] for i in range(3)]
    ax = d.index(max(d))
    vs = [Vector((hi[0] if i & 1 else lo[0], hi[1] if i & 2 else lo[1], hi[2] if i & 4 else lo[2])) for i in range(8)]
    fs = [(0, 4, 6, 2), (1, 3, 7, 5), (0, 1, 5, 4), (2, 6, 7, 3), (0, 2, 3, 1), (4, 5, 7, 6)]
    uv = []
    for k, f in enumerate(fs):
        ot = [i for i in range(3) if i != ax and i != k // 2] or [0]
        if k // 2 == ax:
            ot = [i for i in range(3) if i != ax]
            uv.append(tuple((u0 + vs[i][ot[0]] / .6, v0 + vs[i][ot[1]] / 1.4) for i in f))
        else:
            uv.append(tuple((u0 + k * .13 + vs[i][ot[0]] / .6, v0 + vs[i][ax] / 1.4) for i in f))
    if m:
        vs = [m @ v for v in vs]
    p.add(vs, fs, lambda co, n: (tint * (.85 if n.z < -.5 else 1),) * 3 + (dirty(co.z, n),), False, "M_CourseWood", uv)


def cloth(p, a, b, c, rect, nu=8, nv=4, bulge=.03, seed=0, back=(512, 640, 512, 128), eyes=0.0, thick=.004, shade=1.0):
    """a printed sheet: a = lower left as read, b = lower right, c = upper left; rect in pixels of T_Course_Signs; the back is plain canvas"""
    a, b, c = Vector(a), Vector(b), Vector(c)
    n = (b - a).cross(c - a).normalized()       # towards the reader
    off = Vector((seed * 2.3, seed, 0))
    for face, r in ((1, rect), (-1, back)):
        vs = []
        for j in range(nv + 1):
            for i in range(nu + 1):
                s, t = i / nu, j / nv
                q = a + (b - a) * s + (c - a) * t
                w = math.sin(math.pi * s) ** .5 * (.4 + .6 * math.sin(math.pi * t)) if bulge else 0
                q += n * (bulge * w * (noise.noise(q * 1.6 + off) * 1.6 + .5 * math.sin(s * 9 + t * 3 + seed)) + thick * face)
                if eyes:      # hangs through between its eyelets
                    q.z -= eyes * abs(math.sin(math.pi * s * 5)) * t * t
                vs.append(q)
        fs, uv = [], []
        for j in range(nv):
            for i in range(nu):
                f = (j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i)
                fs.append(f[::face])
                pad = 3
                q = [((r[0] + pad + (r[2] - 2 * pad) * x / nu) / 2048, 1 - (r[1] + r[3] - pad - (r[3] - 2 * pad) * y / nv) / 1024) for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                uv.append(tuple(q[::face]))
        p.add(vs, fs, lambda co, nn: (shade, shade, shade, .55 * dirty(co.z, nn)), True, "M_CourseSign", uv)


ROPE, STEEL = (.33, .25, .15), (.16, .15, .14)


def lashing(p, at, axis, r, turns=5, wide=.026, tint=ROPE, seg=12):
    at, axis = Vector(at), Vector(axis).normalized()
    s = axis.orthogonal().normalized()
    t = axis.cross(s)
    for k in range(turns):
        mid = at + axis * wide * (k - (turns - 1) / 2)
        vs, fs = [], []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            d = s * math.cos(a) + t * math.sin(a)
            for j, (x, y) in enumerate(((-.5, 0), (0, .55), (.5, 0))):
                vs.append(mid + axis * wide * x * .98 + d * (r + wide * y))
        for i in range(seg):
            for j in range(2):
                fs.append((i * 3 + j, ((i + 1) % seg) * 3 + j, ((i + 1) % seg) * 3 + j + 1, i * 3 + j + 1))
        p.add(vs, fs, lambda co, n: tuple(c * (1 + .2 * noise.noise(co * 30)) for c in tint) + (.15,), True)


def bags(p, at, n, seed, row=.42):
    """sandbags in two layers round a foot"""
    rs = random.Random(seed)
    for k in range(n):
        a = 2 * math.pi * k / n + rs.uniform(-.15, .15)
        x, y = at[0] + row * math.cos(a), at[1] + row * math.sin(a)
        vs, fs, S, R = [], [], 8, 6
        m = Matrix.Translation((x, y, .08 + rs.uniform(-.015, .01))) @ Matrix.Rotation(a + math.pi / 2 + rs.uniform(-.25, .25), 4, "Z")
        for i in range(S + 1):
            s = i / S * 2 - 1
            w = (1 - abs(s) ** 3.5) ** .5 * .92 + .08
            for j in range(R):
                b = 2 * math.pi * j / R
                q = Vector((s * .27, .145 * w * math.cos(b), .085 * w * math.sin(b)))
                vs.append(m @ (q * (1 + .08 * noise.noise(q * 9 + Vector((k, seed, 0))))))
        for i in range(S):
            for j in range(R):
                fs.append((i * R + j, (i + 1) * R + j, (i + 1) * R + (j + 1) % R, i * R + (j + 1) % R))
        t = rs.uniform(.85, 1.1)
        p.add(vs, fs, lambda co, nn: (.40 * t * (.65 + .35 * max(nn.z, 0)), .33 * t * (.65 + .35 * max(nn.z, 0)), .22 * t * (.65 + .35 * max(nn.z, 0)), .35), True)


def heap(p, at, wide, tall, seed, n=22):
    """earth stamped down round a foot: runs out below the ground, lumps and clods on it"""
    rs, off = random.Random(seed), Vector((seed * 2.9, seed, 3))
    rings = [(0, 1.0), (.25, .95), (.45, .72), (.65, .42), (.85, .10), (1.05, -.22), (1.3, -.75)]
    S, vs = 20, []
    for q, z in rings:
        for k in range(S):
            a = 2 * math.pi * k / S
            d = Vector((math.cos(a), math.sin(a), 0))
            w = wide * q * (1 + .28 * noise.noise(d * 1.4 + off))
            vs.append(Vector((at[0], at[1], tall * (z + (.35 * noise.noise(d * w * 7 + off) if q else 0)))) + d * w)
    fs = [(i * S + k, (i + 1) * S + k, (i + 1) * S + (k + 1) % S, i * S + (k + 1) % S) for i in range(len(rings) - 1) for k in range(S)]
    p.add(vs, fs, lambda co, nn: tuple(c * (.86 + .3 * noise.noise(co * 6 + off)) for c in EARTH) + (1.0,), True)
    for i in range(n):
        a, q = rs.uniform(0, 6.283), wide * rs.uniform(.45, 1.25)
        p.rock((at[0] + q * math.cos(a), at[1] + q * math.sin(a), tall * max(0, .9 - q / wide) - .01), .03 + .11 * rs.random() ** 2, EARTH, 2, .65, .7, True, .40, 1.0, seed * 50 + i)


def line(a, b, n, wob=0.0, seed=0):
    a, b = Vector(a), Vector(b)
    off = Vector((seed * 3.1, seed, 1))
    return [a.lerp(b, k / n) + Vector((noise.noise(Vector((k * .7, 0, 0)) + off), noise.noise(Vector((0, k * .7, 5)) + off), 0)) * wob for k in range(n + 1)]


# the gate stands across the way (its opening along Y), as the driver comes from -X
p = Part("SM_Course_Gate")
for s in (1, -1):
    y = 7.2 * s
    pole(p, line((0, y, -1.0), (.02, y - .02 * s, 5.75), 34, .03, 3 + s), .165, .135, 11 + s, 1.0, 32, True, .075)
    # braces end beside the post under a lashing, not inside it
    for x in (1, -1):
        foot, top = Vector((1.55 * x, y + .25 * s, -.5)), Vector((.13 * x, y + .14 * s, 3.25))
        pole(p, line(foot, top + (top - foot).normalized() * .22, 14, .02, 20 + x + 5 * s), .085, .070, 30 + x + 5 * s, .93, 18, True, .06)
        heap(p, (1.30 * x, y + .23 * s), .27, .07, 40 + x + 5 * s, 7)
    lashing(p, (.0, y + .06 * s, 3.22), (0, 0, 1), .235, 7)
    lashing(p, (.0, y, 5.36), (0, 0, 1), .172, 6)
    lashing(p, (.0, y, 3.70), (0, 0, 1), .170, 4)
    heap(p, (0, y), .62, .15, 5 + s)
p.finish((20, 0, 0))

# beams, banner and pennants throw no shadow of their own: five metres up it would lie on the track like a cable
p = Part("SM_Course_GateTop")
for s in (1, -1):
    for z in (3.86, 5.18):
        pole(p, [(0, 3.02 * s, z), (0, 7.1 * s, z + .04)], .010, .010, 50, .35, 5, False)
pole(p, line((.21, -7.7, 5.36), (.21, 7.7, 5.40), 14, .035, 9), .115, .100, 41, .97, 12)
pole(p, line((.19, -7.4, 3.70), (.19, 7.4, 3.68), 12, .03, 10), .070, .062, 42, .9, 10)
cloth(p, (0, 3.0, 3.82), (0, -3.0, 3.82), (0, 3.0, 5.27), (0, 0, 1024, 256), 24, 6, .045, 1, (1024, 0, 1024, 256), .05)
# pennants from the gate's beam, left and right of the banner
for s in (1, -1):
    for k in range(7):
        y, r_ = s * (3.45 + .5 * k), (0, 384, 80, 128) if k % 3 == 0 else (512, 384, 80, 128) if k % 3 == 1 else (1536, 384, 80, 128)
        cloth(p, (.02, y + .17, 4.62 - .05 * (k % 2)), (.02, y - .17, 4.62 - .05 * (k % 2)), (.02, y + .17, 5.15), r_, 2, 3, .05, 60 + k + s, r_)
p.finish((20, 0, 0))

p = Part("SM_Course_Arrow")            # read from -X, points to the right (-Y)
for s in (1, -1):
    pole(p, line((.075, s * .78, -.6), (.075 + .02 * s, s * .78, 1.86), 6, .012, 3 + s), .055, .048, 70 + s, 1, 10)
for k in range(3):
    z = .755 + .318 * k
    y0, y1 = -1.0 + .02 * (k % 2), 1.0 - .015 * k
    board(p, (-.004, y0, z), (.024, y1, z + .306), 80 + k, .95)
    q0, q1 = 512 + 256 * (2 - k) / 3, 256 / 3
    cloth(p, (-.0045, y1, z + .003), (-.0045, y0, z + .003), (-.0045, y1, z + .303), (0, q0, 512, q1), 1, 1, 0, 0, (0, q0, 512, q1), 0, .0015)
    cloth(p, (.0245, y0, z + .003), (.0245, y1, z + .003), (.0245, y0, z + .303), (512, q0, -512, q1), 1, 1, 0, 0, (512, q0, -512, q1), 0, .0015)      # the same arrow from behind
for s in (1, -1):
    for k in range(3):
        for z in (.83, .98):
            p.rock((-.012, s * .78, z + .318 * k - .008), .022, STEEL, 1, .8, 0, True, 0, .1, 3)
p.finish((20, 12, 0))

p = Part("SM_Course_Fence")            # 4 m along +X: a post and two rails that lie on the next post
pole(p, line((0, .0, -.7), (.015, .01, 1.22), 4, .015, 1), .070, .060, 90, .95, 10)
pole(p, line((2.0, .02, -.7), (1.985, .0, 1.12), 4, .015, 2), .058, .050, 91, .9, 9)
for k, z in enumerate((.48, 1.02)):
    pole(p, line((-.14, -.10 - .012 * k, z + .02 * k), (4.16, -.10 + .012 * k, z - .015), 8, .035, 5 + k), .048, .040, 92 + k, 1.02 - .05 * k, 8)
    lashing(p, (0, -.035, z + .01 * k), (0, 0, 1), .098, 3, .022, seg=9)
p.finish((20, 20, 0))

for i in range(4):
    p = Part(f"SM_Course_Banner_{i + 1}")
    cloth(p, (.42, -.165, .26), (3.58, -.165, .26), (.42, -.165, 1.05), (i * 512, 256, 512, 128), 14, 4, .035, i + 3, eyes=.03)
    for x in (.42, 1.21, 2.0, 2.79, 3.58):
        pole(p, [(x, -.160, 1.045), (x, -.10, 1.075)], .006, .006, 5, 1.2, 4, False)
    p.finish((20, 23 + i * 2, 0))

for i, at in enumerate(((0, 384, 512, 128), (512, 384, 512, 128))):
    p = Part(f"SM_Course_Flag_{i + 1}")
    pole(p, line((0, 0, -.6), (0, 0, 3.0), 5, .012, i) + [Vector((.05, 0, 3.30)), Vector((.17, 0, 3.52)), Vector((.36, 0, 3.62))], .026, .010, 110 + i, .55, 7)
    # the flag is printed lying: its left end is at the top
    nu, nv, r_ = 14, 4, at
    vs = []
    for a in range(nu + 1):
        t = a / nu
        z = 3.50 - 2.7 * t
        x0 = .03 + .10 * sstep(3.0, 3.5, z)
        wide = .74 * (1 - .10 * t) * sstep(-.35, .10, t) - .18 * sstep(.85, 1, t)
        for b in range(nv + 1):
            q = b / nv
            vs.append(Vector((x0 + wide * q, .10 * q * math.sin(3.2 * q + 4.4 * t + i * 2) + .012, z + .10 * q - .16 * q * sstep(.8, 1, t) * -1)))
    fs, uv = [], []
    for a in range(nu):
        for b in range(nv):
            f = (a * (nv + 1) + b, (a + 1) * (nv + 1) + b, (a + 1) * (nv + 1) + b + 1, a * (nv + 1) + b + 1)
            q = [((r_[0] + 3 + (r_[2] - 6) * x / nu) / 2048, 1 - (r_[1] + 3 + (r_[3] - 6) * y / nv) / 1024) for x, y in ((a, b), (a + 1, b), (a + 1, b + 1), (a, b + 1))]
            fs.append(f)
            uv.append(tuple(q))
    plain = lambda co, n: (1, 1, 1, .12)      # noqa: E731
    p.add(vs, fs, plain, True, "M_CourseSign", uv)
    p.add([v + Vector((0, .004, 0)) for v in vs], [f[::-1] for f in fs], plain, True, "M_CourseSign", [u[::-1] for u in uv])
    p.finish((20 + 2 * i, 32, 0))


def light_tyre(p, m, paint, seed):
    """for the walls: the tread is only hinted at; 640 triangles"""
    N, ring = 20, [(.22, -.085), (.262, -.112), (.325, -.108), (.356, -.070), (.356, .070), (.325, .108), (.262, .112), (.22, .085)]
    off = Vector((seed * 3.7, seed, 0))
    vs, info = [], {}
    for i in range(N * 2):
        a = math.pi * i / N
        for j, (r, y) in enumerate(ring):
            rr = r - (.012 if i % 2 and j in (3, 4) else 0)
            q = Vector((rr * math.cos(a), y, rr * math.sin(a)))
            v = m @ q
            vs.append(v)
            info[tuple(round(c, 5) for c in v)] = (q, r)
    R = len(ring)
    fs = [(i * R + j, i * R + (j + 1) % R, ((i + 1) % (2 * N)) * R + (j + 1) % R, ((i + 1) % (2 * N)) * R + j) for i in range(2 * N) for j in range(R)]

    def color(co, n):
        q, r = info[tuple(round(c, 5) for c in co)]
        rubber = Vector((.042, .040, .038)) * (1 + .5 * noise.noise(q * 14 + off))
        c = rubber
        if paint:
            left = sstep(-.30, .05, .18 + .55 * noise.noise(q * 4.5 + off) + .3 * noise.noise(q * 15 + off)) * sstep(.21, .25, r)
            c = rubber.lerp(Vector(paint) * (.85 + .2 * noise.noise(q * 9 + off)), left)
        ao = .4 if r < .25 else 1.0
        return (c.x * ao, c.y * ao, c.z * ao, max(0.0, min(1.0, .10 + .30 * noise.noise(q * 5 + off) + .30 * max(n.z, 0) + .45 * sstep(.30, .0, co.z))))
    p.add(vs, fs, color, True)


p = Part("SM_Course_TyreWall")         # 2.3 m along +X, two and three high, tied together
r3 = random.Random(12)
for c in range(3):
    for l in range(3 if c != 1 else 2):
        paint = (RED, WHITE)[(c + l) % 2] if (c + l) % 5 != 3 else None
        m = Matrix.Translation((-.78 + .77 * c + r3.uniform(-.02, .02), r3.uniform(-.05, .05), .10 + .222 * l)) @ Matrix.Rotation(rad(r3.uniform(-2, 2)), 4, "X") @ Matrix.Rotation(r3.uniform(0, 6.3), 4, "Z") @ UPM
        light_tyre(p, m, paint, c * 3 + l)
# one lies across the lower column
light_tyre(p, Matrix.Translation((.02, -.03, .53)) @ Matrix.Rotation(rad(9), 4, "Y") @ UPM, None, 14)
for i in range(14):
    a = i / 14 * 6.283
    p.rock((1.12 * math.cos(a), .40 * math.sin(a), -.02), r3.uniform(.08, .18), EARTH, 2, .5, .6, True, .38, 1.0, 700 + i)
p.finish((20, 36, 0))

# four more banners: older cloth, each tied differently and hanging through
for i, (at, sag, tilt) in enumerate((((0, 768, 512, 128), .10, .03), ((512, 768, 512, 128), .05, -.05), ((0, 896, 512, 128), .13, .02), ((512, 896, 512, 128), .07, -.02))):
    p = Part(f"SM_Course_Banner_{i + 5}")
    x0, x1 = .30 + .12 * (i % 2), 3.72 - .15 * (i // 2)
    cloth(p, (x0, -.175, .30 - tilt), (x1, -.175, .30 + tilt), (x0 - .02, -.165, 1.04), at, 18, 5, .075, i + 13, eyes=sag)
    for x in (x0, x0 + (x1 - x0) * .4, x0 + (x1 - x0) * .8, x1):
        pole(p, [(x, -.165, 1.02), (x, -.10, 1.075)], .006, .006, 5, 1.2, 4, False)
    p.finish((20, 31 + i * 2, 0))

# cloth on a pole with hardly any wind: it falls from its upper corner in folds
for i, r_ in enumerate(((0, 32, 420, 180), (1536, 384, 512, 128), (0, 640, 512, 110))):
    p = Part(f"SM_Course_Cloth_{i + 1}")
    tall = (5.2, 4.4, 4.8)[i]
    pole(p, line((0, 0, -.7), (.03, .02, tall), 8, .02, 30 + i), .036, .020, 200 + i, .8, 8)
    nu, nv, wide, high = 26, 14, (1.75, 1.35, 1.55)[i], (1.15, .85, 1.0)[i]
    for face in (1, -1):
        vs = []
        for b in range(nv + 1):
            for a in range(nu + 1):
                q, t = a / nu, b / nv      # q from the pole outwards, t from the upper edge down
                out = wide * (.34 * q + .10 * q * t)      # the cloth is gathered: it reaches out only a third of its width ...
                fold = math.sin(q * 17 + i * 2 + 1.3 * t) * (.035 + .075 * q) * (.45 + .55 * t)
                drop = high * t + 1.05 * wide * q * q * .62 + .06 * math.sin(q * 11 + i)      # ... and falls by the rest
                vs.append(Vector((.03 + out, fold + .004 * face, tall - .10 - drop)))
        fs, uv = [], []
        for b in range(nv):
            for a in range(nu):
                f = (b * (nu + 1) + a, b * (nu + 1) + a + 1, (b + 1) * (nu + 1) + a + 1, (b + 1) * (nu + 1) + a)
                q = [((r_[0] + 3 + (r_[2] - 6) * x / nu) / 2048, 1 - (r_[1] + 3 + (r_[3] - 6) * y / nv) / 1024) for x, y in ((a, b), (a + 1, b), (a + 1, b + 1), (a, b + 1))]
                fs.append(f[::face])
                uv.append(tuple(q[::face]))
        p.add(vs, fs, lambda co, nn: (1, 1, 1, .10), True, "M_CourseSign", uv)
    p.finish((26, i * 3, 0))

# awning of the paddock, 3 x 3 m, open on all sides
p = Part("SM_Course_Awning")
Q = 1.5
for x in (-Q, Q):
    for y in (-Q, Q):
        pole(p, line((x, y, -.4), (x, y, 2.18), 3, .008, x + 2 * y), .032, .030, 210 + int(x + 2 * y), .7, 7)
        pole(p, [(x * 1.45, y * 1.45, .02), (x, y, 2.12)], .006, .006, 6, 1.2, 4, False)
    pole(p, line((x, -Q, 2.12), (x, Q, 2.12), 3, .008, 5), .026, .026, 215, .7, 6)
for k, (a, b) in enumerate((((-Q, -Q), (Q, -Q)), ((Q, -Q), (Q, Q)), ((Q, Q), (-Q, Q)), ((-Q, Q), (-Q, -Q)))):
    for face in (1, -1):      # one side of the roof and the strip that hangs from it
        n, vs, fs, uv = 10, [], [], []
        for j in range(7):
            t = max(j - 1, 0) / 5
            for i in range(n + 1):
                q = i / n
                e = Vector((a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q, 0)) * 1.07
                w = e.lerp(Vector((0, 0, 0)), t)
                z = 2.17 + .82 * t - .09 * math.sin(math.pi * t) - .05 * math.sin(math.pi * q) * (1 - t) if j else 1.93 + .025 * math.sin(q * 25 + k)
                vs.append(Vector((w.x, w.y, z + .004 * face)))
        for j in range(6):
            for i in range(n):
                f = (j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i)
                q = [((1030 + 1012 * (x / n * (1 - max(y - 1, 0) / 5) + .5 * max(y - 1, 0) / 5)) / 2048, 1 - (1010 - 480 * y / 6) / 1024) for x, y in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                fs.append(f[::face])
                uv.append(tuple(q[::face]))
        p.add(vs, fs, lambda co, nn: (.95, .95, .95, .25), True, "M_CourseSign", uv)
p.finish((30, 0, 0))

# barrier tape between two stakes, 4 m along +X, hanging through and turned once
p = Part("SM_Course_Tape")
pole(p, line((0, 0, -.5), (.02, .01, 1.05), 3, .012, 50), .024, .020, 220, .9, 7)
pole(p, line((3.985, 0, -.5), (3.995, .005, 1.03), 3, .008, 51), .021, .018, 221, .9, 7)      # the last one needs an end too; in a row it hides in the next stake
for k, z0 in enumerate((.92, .55)):
    vs, fs, uv, n = [], [], [], 24
    for i in range(n + 1):
        q = i / n
        c = Vector((4 * q, .03 * math.sin(q * 7 + k), z0 - (.13 + .05 * k) * math.sin(math.pi * q) + .02 * q))
        w = .9 * math.sin(math.pi * q) * math.sin(q * 5 + 2 * k)
        o = Vector((0, math.sin(w), math.cos(w))) * .038
        vs += [c - o, c + o]
    for i in range(n):
        f = (2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1)
        q = [((8 + 400 * x / n) / 2048, 1 - (y0 + 6) / 1024) for x, y0 in ((i, 226), (i + 1, 226), (i + 1, 250), (i, 250))]
        fs += [f, f[::-1]]
        uv += [tuple(q), tuple(q[::-1])]
    p.add(vs, fs, lambda co, nn: (1, 1, 1, .08), True, "M_CourseSign", uv)
p.finish((30, 5, 0))

p = Part("SM_Course_Post")             # marshal post: a stand of timber with a striped canvas roof, front to -Y
Q = 1.05
for x in (-Q, Q):
    for y in (-Q, Q):
        pole(p, line((x, y, -.8), (x * .99, y * .99, 3.02 if y < 0 else 2.72), 6, .015, x * 3 + y), .070, .056, 130 + int(x * 2 + y * 5), .95, 10)
    pole(p, line((x, -Q - .15, .82), (x, Q + .15, .82), 3, .01, 7), .055, .050, 140 + int(x), .9, 8)
    pole(p, line((x * 1.03, -Q - .1, 1.92), (x * 1.03, Q + .1, 1.92), 3, .02, 8), .040, .036, 142 + int(x), 1, 8)
    pole(p, line((x * .96, -Q, .10), (x * .96, Q, .78), 3, .01, 9), .038, .034, 144 + int(x), .85, 8)
for k in range(9):
    y = -Q - .06 + .237 * k
    board(p, (-Q - .14 + .02 * (k % 3), y, .875), (Q + .13 - .015 * (k % 2), y + .218, .905), 150 + k, .92 + .05 * (k % 3))
pole(p, line((-Q - .15, -Q - .05, 1.95), (Q + .15, -Q - .05, 1.93), 5, .02, 3), .042, .036, 160, 1, 8)
pole(p, line((-Q - .2, -Q, 2.98), (Q + .2, -Q, 2.98), 4, .01, 4), .040, .036, 161, .95, 8)
pole(p, line((-Q - .2, Q, 2.68), (Q + .2, Q, 2.68), 4, .01, 5), .040, .036, 162, .95, 8)
cloth(p, (-Q - .32, -Q - .30, 3.075), (Q + .32, -Q - .30, 3.075), (-Q - .32, Q + .30, 2.70), (1024, 512, 1024, 512), 12, 10, .045, 5, (1024, 512, 1024, 512), 0, .006)
cloth(p, (-Q - .32, -Q - .31, 2.84), (Q + .32, -Q - .31, 2.84), (-Q - .32, -Q - .31, 3.075), (1024, 512, 1024, 96), 12, 1, .02, 6, (1024, 512, 1024, 96))
cloth(p, (-Q + .02, -Q - .12, 1.12), (Q - .02, -Q - .12, 1.12), (-Q + .02, -Q - .12, 1.64), (512, 512, 512, 128), 8, 3, .012, 7)
# ladder at the back
for x in (.35, .85):
    pole(p, line((x, Q + .75, -.1), (x, Q + .02, 1.25), 3, .008, 11), .032, .030, 170, 1, 7)
for k in range(4):
    z = .18 + .24 * k
    pole(p, [(.28, Q + .60 - .125 * k, z), (.92, Q + .60 - .125 * k, z)], .022, .022, 172 + k, 1.05, 6)
bags(p, (-Q, -Q), 6, 21, .33)
bags(p, (Q, -Q), 6, 22, .33)
# a red bucket and a crate on the planks
board(p, (.35, .35, .905), (.90, .80, 1.24), 180, .8)
p.finish((20, 42, 0))

if "--render" in sys.argv:
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=160)
    g = bpy.data.materials.new("G")
    g.use_nodes = True
    next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (.2, .11, .065, 1)
    bpy.context.object.data.materials.append(g)
    s = bpy.data.objects.new("S", bpy.data.lights.new("S", "SUN"))
    s.data.energy, s.data.angle, s.rotation_euler = 4, .01, (rad(48), 0, rad(35))
    sc.collection.objects.link(s)
    w = sc.world = bpy.data.worlds.new("W")
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.35, .5, .8, 1)
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    for e in ("CYCLES",):
        sc.render.engine = e
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 1200, 700
    sc.view_settings.view_transform = "Standard"
    for nm, loc, look, lens in (("loose", (4.2, -.6, 1.3), (4.2, 2.4, 0), 30), ("tyres", (9.6, -3.4, 1.5), (9.6, 0, .3), 32),
                               ("gate", (11, -5, 1.9), (20, 0, 2.6), 24), ("post", (16.5, 36.5, 1.9), (20, 42, 1.6), 30), ("fence", (17.5, 13.5, 1.7), (21.5, 21.5, .6), 24),
                               ("wall", (18.4, 33.2, 1.2), (20, 36, .4), 32), ("wood", (18.9, 5.6, 1.6), (20, 7.2, 1.6), 24), ("arrow", (17.4, 12.4, 1.4), (20, 12, 1.1), 32), ("banner", (21.6, 16.8, 1.3), (21.8, 26, .5), 26), ("flag", (21, 26.5, 1.7), (21, 32, 1.9), 26)):
        cam.location, cam.data.lens = loc, lens
        cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT, f"preview_{nm}.png")
        bpy.ops.render.render(write_still=True)
