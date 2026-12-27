"""Loose things of the jeep course: gravel, stones, clods of earth and the painted tyre stacks -> Tools/out/course/SM_Course_*.fbx

    blender -b -P Tools/build_course_props.py [-- --render]

Origin on the ground, 1 unit = 1 m. Vertex colour = colour with baked shade; its alpha = how much of the course's earth sticks to it.
UV = box projection, one repeat per metre. Import: Content/Python/import_course.py.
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
        self.name, self.bm = name, bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def add(self, verts, faces, color, smooth):
        """color(co, normal) -> r, g, b, earth; smooth: for all faces or for each"""
        v = [self.bm.verts.new(p) for p in verts]
        for k, f in enumerate(faces):
            try:
                face = self.bm.faces.new([v[i] for i in f])
            except ValueError:
                continue
            face.smooth = smooth if isinstance(smooth, bool) else smooth[k]
            face.normal_update()
        self.bm.verts.index_update()
        for x in v:
            x.normal_update()
        for x in v:
            for lp in x.link_loops:
                n = x.normal if lp.face.smooth else lp.face.normal
                lp[self.col] = color(x.co, n)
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
        me.materials.append(mat())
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


def mat():
    m = bpy.data.materials.get("M_CourseLoose")
    if m:
        return m
    m = bpy.data.materials.new("M_CourseLoose")
    m.use_nodes = True
    vc = m.node_tree.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = .95
    m.node_tree.links.new(vc.outputs["Color"], b.inputs["Base Color"])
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
for i in range(15):
    a, q = rnd.uniform(0, 6.3), rnd.random() ** .6
    s = .035 + .16 * rnd.random() ** 3.2
    t = rnd.uniform(.8, 1.15)
    p.rock((.5 * q * math.cos(a), .4 * q * math.sin(a), 0), s, tuple(c * t for c in EARTH), 3 if s > .10 else 2 if s > .05 else 1, rnd.uniform(.6, .85), .75, True, .36, 1.0, 200 + i)
p.finish((6, 0, 0))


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
        m = Matrix.Translation((.66, .20, .33)) @ Matrix.Rotation(rad(58), 4, "Y") @ UPM
        tyre(p, m, RED, 9, .10)
    # earth has gathered round the foot
    for i in range(16):
        a = i / 16 * 6.283 + r2.uniform(-.15, .15)
        p.rock((.40 * math.cos(a), .40 * math.sin(a), -.02), r2.uniform(.06, .15), EARTH, 2, .5, .6, True, .38, 1.0, 400 + i)
    p.finish((x, 0, 0))

if "--render" in sys.argv:
    sc = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=60)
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
    sc.render.resolution_x, sc.render.resolution_y = 1600, 800
    sc.view_settings.view_transform = "Standard"
    for nm, loc, look, lens in (("loose", (3, -4.2, 2.2), (3, 0, 0), 30), ("tyres", (9.6, -3.4, 1.5), (9.6, 0, .3), 32)):
        cam.location, cam.data.lens = loc, lens
        cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT, f"preview_{nm}.png")
        bpy.ops.render.render(write_still=True)
