"""Builds what grows and lies on the ground where the 30 cm model plane is parked, at true size: tiles of short blades, clover, crumbs
of earth, twigs and small leaves -> Tools/out/modelplane/SM_Model_*.fbx (own shapes). UToyRig::LayGround places them.
Also the picture of the soil between them, 24 cm that repeat, 8000 modelled crumbs seen from above -> T_Mp_Soil.png, T_Mp_Soil_N.png.

    blender -b -P Tools/build_toyground.py [-- --soil | --meshes]

Units: metres. Origin = on the ground, middle of the tile. Vertex colour = colour, second UV = roughness (as M_MpParts).
First UV of a blade: across (0..1, the rib in the middle), along; of everything else: x from 2 on.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "modelplane")
CM = .01
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
MATS = {n: bpy.data.materials.new(n) for n in ("M_MpTurf", "M_MpBits")}


class Mesh:
    def __init__(self, name, mat):
        self.name, self.mat, self.v, self.f, self.c, self.n, self.t = name, mat, [], [], [], [], []

    def add(self, verts, faces, cols, normals=None, uv=None):
        k = len(self.v)
        self.v += [tuple(p) for p in verts]
        self.f += [tuple(k + i for i in f) for f in faces]
        self.c += cols
        self.n += normals or [None] * len(verts)
        self.t += uv or [(4 + p[0] * 6 + p[2] * 3, p[1] * 6) for p in verts]

    def export(self, rough=.7):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        u0, u1 = me.uv_layers.new(name="UVMap"), me.uv_layers.new(name="Surface")
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        for lp in me.loops:
            u0.data[lp.index].uv = self.t[lp.vertex_index]
            u1.data[lp.index].uv = (rough, 0)
            col.data[lp.index].color = (*self.c[lp.vertex_index], 1)
        if self.n[0] is not None:
            me.normals_split_custom_set_from_vertices(self.n)
        me.materials.append(MATS[self.mat])
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_Model_{self.name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                                 apply_unit_scale=True, global_scale=1.0, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR")
        print("PART", self.name, "tris", sum(len(f) - 2 for f in self.f))
        ob.hide_render = True
        return ob


GREEN = ((.088, .128, .030), (.066, .112, .026), (.115, .140, .038), (.080, .105, .034))
STRAW = ((.300, .235, .110), (.240, .175, .080), (.340, .285, .160))


def mix(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def blade(m, r, x, y, h, w, lean, head, tone, steps, dry=False):
    """a thin strip that bends over and twists, pale sheath at the foot; normals mostly up, so that a lawn is lit as one surface.
    lean up to 1: stands or bows, above 1: the tip hangs down again"""
    d, s = Vector((math.cos(head), math.sin(head), 0)), Vector((-math.sin(head), math.cos(head), 0))
    v, c, n, uv = [], [], [], []
    turn, side = r.uniform(-1.1, 1.1), r.uniform(-.22, .22)
    at = lambda t: Vector((x, y, -.0015)) + d * lean * h * (.25 * t + .75 * t ** 2.2) * .9 + s * side * h * t * t + Vector((0, 0, h * (t - (.42 * lean) * t ** 2.4)))      # noqa: E731
    foot, body, end = (.150, .135, .062) if not dry else (.200, .150, .075), mix(tone, (.17, .19, .06), .10), mix(tone, (.30, .215, .095), r.choice((.05, .15, .3, .85)))
    for k in range(steps):
        t = k / steps
        ss = (s * math.cos(turn * t) + d * math.sin(turn * t)) * w * .5 * min(1, .62 + 1.6 * t) * (1 - .55 * t * t)
        for sg in (-1, 1):
            v.append(at(t) + ss * sg)
            c.append(mix(mix(foot, body, min(1, t * 3.2)), end, max(0, t - .55) * 1.3))
            n.append((ss.normalized() * sg * .30 + d * -.30 + Vector((0, 0, 1))).normalized())
            uv.append((.5 + .5 * sg, t))
    v.append(at(1))
    c.append(end)
    n.append((d * .2 + Vector((0, 0, 1))).normalized())
    uv.append((.5, 1))
    f = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(steps - 1)] + [(2 * steps - 2, 2 * steps - 1, 2 * steps)]
    m.add(v, f, c, n, uv)


def turf(name, tufts, each, lone, wide, steps, seed, lying, tall=1.0, thatch=0):
    m, r = Mesh(name, "M_MpTurf"), random.Random(seed)
    half = 11.5 * CM                                                            # tiles of 20 cm overlap a little
    for _ in range(tufts):
        x, y, tone, big = r.uniform(-half, half), r.uniform(-half, half), r.choice(GREEN), r.uniform(.65, 1.3)
        for _ in range(each):
            a, q = r.uniform(0, 6.3), abs(r.gauss(0, .55)) * CM * tall ** .5
            dry = r.random() < .16
            c = r.choice(STRAW) if dry else mix(tone, r.choice(GREEN), r.uniform(0, .6))
            blade(m, r, x + q * math.cos(a), y + q * math.sin(a), r.uniform(1.3, 3.6) * big * tall * CM, r.uniform(.065, .135) * wide * CM, r.uniform(.15, 1.35), a + r.gauss(0, .7), c, steps, dry)
    for _ in range(lone):
        blade(m, r, r.uniform(-half, half), r.uniform(-half, half), r.uniform(.7, 2.6) * tall * CM, r.uniform(.055, .115) * wide * CM, r.uniform(.2, 1.4), r.uniform(0, 6.3), r.choice(GREEN + STRAW[:1]), steps)
    for k in range(lying + thatch):                                             # dry stalks lying across, and the felt of old blades between the tufts
        a, L, w = r.uniform(0, 6.3), (r.uniform(2.5, 7) if k < lying else r.uniform(.8, 3.0)) * CM, (r.uniform(.05, .11) if k < lying else r.uniform(.035, .09)) * CM
        p, bend = Vector((r.uniform(-half, half), r.uniform(-half, half), r.uniform(.08, .5) * CM)), r.uniform(-1.1, 1.1)
        c = mix(r.choice(STRAW), (.125, .088, .046), r.uniform(0, .75 if k >= lying else .3))
        v, uv, parts = [], [], 3
        for j in range(parts + 1):
            t = j / parts
            e = a + bend * (t - .5)
            s = Vector((-math.sin(e), math.cos(e), 0)) * w / 2 * (1 - .5 * t)
            q = p + Vector((math.cos(a), math.sin(a), 0)) * L * t + Vector((-math.sin(a), math.cos(a), 0)) * bend * L * .5 * t * (t - 1) + Vector((0, 0, .10 * L * math.sin(math.pi * t) * abs(bend)))
            v += [q - s, q + s]
            uv += [(0, t), (1, t)]
        m.add(v, [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(parts)], [c] * len(v), [(0, 0, 1)] * len(v), uv)
    return m.export()


def clover():
    m, r = Mesh("Clover", "M_MpTurf"), random.Random(4)
    for k in range(22):
        a, q = r.uniform(0, 6.3), abs(r.gauss(0, 3.0)) * CM
        x, y, h, size = q * math.cos(a), q * math.sin(a), r.uniform(.8, 2.3) * CM, r.uniform(.45, .85) * CM
        top = Vector((x + r.gauss(0, .4) * CM, y + r.gauss(0, .4) * CM, h))
        s = Vector((-math.sin(a), math.cos(a), 0)) * .045 * CM
        dark, pale = mix((.040, .092, .020), (.062, .120, .028), r.random()), (.130, .190, .085)
        m.add([Vector((x, y, -.001)) - s, Vector((x, y, -.001)) + s, top + s, top - s], [(0, 1, 2, 3)], [(.06, .08, .03)] * 4, [(0, 0, 1)] * 4)
        tip = Matrix.Rotation(r.uniform(-.35, .35), 4, "X") @ Matrix.Rotation(r.uniform(-.35, .35), 4, "Y")
        for i in range(3):
            M = Matrix.Translation(top) @ tip @ Matrix.Rotation(2 * math.pi * i / 3 + a, 4, "Z")
            up = .16 * size
            pts = [(0, 0, 0), (.48, .40, up), (.86, .40, up * .9), (1.02, .16, up * .4), (.94, 0, 0), (1.02, -.16, up * .4), (.86, -.40, up * .9), (.48, -.40, up), (.52, 0, -.02 * size)]
            v = [M @ Vector((p[0] * size, p[1] * size, p[2])) for p in pts]
            m.add(v, [(8, j, j + 1) for j in range(7)] + [(8, 7, 0)], [dark, dark, dark, dark, dark, dark, dark, dark, pale], [((tip.to_3x3() @ Vector((p[0] * .1, p[1] * -.5, 1))).normalized()) for p in pts])
    for x, y in ((.028, .012), (-.022, .030)):                                  # two flower heads
        for j in range(60):
            z = 1 - 2 * (j + .5) / 60
            a, q = j * 2.4, math.sqrt(1 - z * z)
            d = Vector((q * math.cos(a), q * math.sin(a), z))
            c, t = Vector((x, y, .017)) + d * .0022, d.cross(Vector((0, .1, 1))).normalized() * .0006
            col = mix((.50, .30, .27), (.62, .60, .52), .5 + .5 * z)
            m.add([c - t, c + t, c + d * .0024], [(0, 1, 2)], [mix(col, (.2, .25, .1), .4)] * 2 + [col], [tuple(d)] * 3)
        m.add([(x - .0004, y, 0), (x + .0004, y, 0), (x + .0004, y, .017), (x - .0004, y, .017)], [(0, 1, 2, 3)], [(.07, .10, .03)] * 4, [(0, 0, 1)] * 4)
    return m.export()


def lump(m, r, at, size, col):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2 if size > .0034 else 1, radius=1)
    o = Vector((r.random() * 90, r.random() * 90, 0))
    sq = Vector((r.uniform(.8, 1.2), r.uniform(.8, 1.2), r.uniform(.40, .75)))
    v = []
    for q in bm.verts:
        k = (1 + .75 * noise.noise(q.co * 1.3 + o) + .40 * noise.noise(q.co * 3.1 + o)) * r.uniform(.80, 1.12)      # broken clods, no balls
        v.append(Vector((q.co.x * sq.x, q.co.y * sq.y, q.co.z * sq.z)) * k * size + at)
    c = [mix(col, (.030, .022, .014), max(0, min(1, .5 - (p.z - at.z) / size * .6))) for p in v]
    m.add(v, [tuple(q.index for q in f.verts) for f in bm.faces], c)
    bm.free()


def crumbs():
    """earth thrown up by worms and tyres: a few clods, many crumbs"""
    m, r = Mesh("Crumbs", "M_MpBits"), random.Random(9)
    for k in range(26):
        s = (r.uniform(.36, .62) if k < 3 else r.uniform(.12, .30)) * CM
        a, q = r.uniform(0, 6.3), r.random() ** .7 * 9 * CM
        lump(m, r, Vector((q * math.cos(a), q * math.sin(a), s * .25)), s, mix((.115, .076, .044), (.165, .118, .074), r.random()))
    return m.export(.95)


def bits():
    """two twigs, small dry leaves, a flake of bark"""
    m, r = Mesh("Bits", "M_MpBits"), random.Random(12)

    def stick(p, d, L, w, col):
        side, line = 5, []
        for k in range(5):
            line.append(p + d * L * k / 4 + Vector((r.gauss(0, .05), r.gauss(0, .05), abs(r.gauss(0, .03)))) * L * .5)
        rings = []
        for k, c in enumerate(line):
            u = d.cross(Vector((0, 0, 1))).normalized()
            w_ = d.cross(u)
            rings.append([c + (u * math.cos(2 * math.pi * j / side) + w_ * math.sin(2 * math.pi * j / side)) * w * (1 - .13 * k) for j in range(side)])
        m.add([q for a in rings for q in a], [(k * side + j, k * side + (j + 1) % side, (k + 1) * side + (j + 1) % side, (k + 1) * side + j) for k in range(4) for j in range(side)],
              [mix(col, (.05, .035, .022), r.random() * .5) for a in rings for q in a])
        return line
    for x, y, a, L in ((-.03, -.02, .5, .062), (.035, .03, 2.4, .040)):
        q = stick(Vector((x, y, .0016)), Vector((math.cos(a), math.sin(a), 0)), L, .0013, (.150, .105, .068))
        stick(q[2], Vector((math.cos(a + .8), math.sin(a + .8), .15)).normalized(), L * .4, .0008, (.150, .105, .068))
    for _ in range(6):
        c = r.choice(((.215, .120, .045), (.270, .175, .070), (.140, .075, .036), (.230, .195, .085)))
        L, a = r.uniform(1.1, 2.1) * CM, r.uniform(0, 6.3)
        w, curl = L * r.uniform(.17, .26), r.uniform(.25, .7) * L
        M = Matrix.Translation((r.uniform(-.075, .075), r.uniform(-.075, .075), .0008)) @ Matrix.Rotation(a, 4, "Z")
        v, col = [], []
        for k in range(6):
            t = k / 5
            ww = w * math.sin(math.pi * min(1, t * .92 + .06)) ** .8
            for sg in (-1, 0, 1):
                v.append(M @ Vector(((t - .5) * L, sg * ww, curl * (t - .45) ** 2 + abs(sg) * ww * .45 + .0004)))
                col.append(mix(c, (.06, .035, .018), .55 if sg == 0 else .15 * r.random()))
        m.add(v, [(3 * k + j, 3 * k + j + 1, 3 * k + j + 4, 3 * k + j + 3) for k in range(5) for j in range(2)], col)
    return m.export(.85)


def grit():
    """what the picture of the soil cannot show at a low angle: grains of 1 to 3 mm, earth, a few pale and dark stones"""
    m, r = Mesh("Grit", "M_MpBits"), random.Random(31)
    for _ in range(170):
        size = r.uniform(.35, .7) * r.random() ** 1.2 * CM * .32 + .0004
        at = Vector((r.uniform(-.115, .115), r.uniform(-.115, .115), size * .3))
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
        sq = Vector((r.uniform(.7, 1.3), r.uniform(.7, 1.3), r.uniform(.5, .9)))
        col = r.choice(((.21, .19, .165), (.30, .26, .20), (.10, .095, .09))) if r.random() < .10 else mix((.120, .080, .047), (.185, .130, .080), r.random())
        v = [Vector((q.co.x * sq.x, q.co.y * sq.y, q.co.z * sq.z)) * size * r.uniform(.72, 1.2) + at for q in bm.verts]
        m.add(v, [tuple(q.index for q in f.verts) for f in bm.faces], [mix(col, (.040, .028, .018), max(0, min(1, .5 - (p.z - at.z) / size * .6))) for p in v])
        bm.free()
    return m.export(.95)


def soil():
    """24 cm of crumbly earth as thousands of modelled grains, taken from straight above; what crosses an edge comes in again on the other side"""
    n, size, rng = 2048, .24, np.random.default_rng(3)
    shapes = []
    for k in range(24):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
        o, sq = Vector(rng.random(3) * 90), rng.uniform((.75, .75, .5), (1.25, 1.25, .9))
        v = np.array([tuple(q.co * (1 + .50 * noise.noise(q.co * 1.2 + o) + .30 * noise.noise(q.co * 2.9 + o) + .14 * noise.noise(q.co * 7 + o))) for q in bm.verts]) * sq
        shapes.append((v, np.array([[q.index for q in f.verts] for f in bm.faces])))
        bm.free()
    V, F, C, k0 = [], [], [], 0

    def put(v, f, c):
        nonlocal k0
        lo, hi = v[:, :2].min(0), v[:, :2].max(0)
        for dx in (-size, 0, size):
            for dy in (-size, 0, size):
                if lo[0] + dx < size / 2 and hi[0] + dx > -size / 2 and lo[1] + dy < size / 2 and hi[1] + dy > -size / 2:
                    V.append(v + (dx, dy, 0))
                    F.append(f + k0)
                    C.append(c)
                    k0 += len(v)
    field = lambda x, y: math.sin(2 * math.pi * (x / size * 2 + .3 * math.sin(2 * math.pi * y / size))) * math.sin(2 * math.pi * (y / size * 3 + .2 * math.sin(4 * math.pi * x / size)))      # noqa: E731
    for k in range(15000):
        x, y = rng.uniform(-size / 2, size / 2, 2)
        q = rng.random()
        rad = .00028 + .0052 * q ** 11 + .0011 * rng.random() ** 3
        if rad > .0014 and field(x, y) < -.1:
            rad *= .45                                                          # clods lie in patches
        v, f = shapes[rng.integers(24)]
        a = rng.uniform(0, 6.3)
        R_ = np.array([[math.cos(a), math.sin(a), 0], [-math.sin(a), math.cos(a), 0], [0, 0, 1]])
        stone = rng.random() < .035 and rad < .003
        base = np.array(((.24, .215, .18), (.33, .28, .21), (.115, .105, .10), (.26, .155, .085))[rng.integers(4)]) if stone else np.array((.106, .070, .041)) + rng.random() * np.array((.062, .046, .031))
        put(v @ R_ * rad + (x, y, rad * rng.uniform(-.1, .5) + .0010 * field(x, y)), f, np.tile(base * rng.uniform(.8, 1.15), (len(v), 1)))
    for k in range(330):                                                        # roots, rotten bits of straw
        L, w, a, bend = rng.uniform(.004, .022), rng.uniform(.00014, .00042), rng.uniform(0, 6.3), rng.uniform(-1.6, 1.6)
        x, y, z = *rng.uniform(-size / 2, size / 2, 2), rng.uniform(.0004, .0030)
        v, side = [], 6
        for j in range(9):
            t = j / 8
            c = np.array((x + L * t * math.cos(a) - bend * L * t * (t - 1) * math.sin(a), y + L * t * math.sin(a) + bend * L * t * (t - 1) * math.cos(a), z + .0006 * math.sin(3 * t + k)))
            v += [c + w * (1 - .4 * t) * np.array((-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b))) for b in (2 * math.pi * i / side for i in range(side))]
        f = np.array([q for j in range(8) for i in range(side) for q in ((j * side + i, j * side + (i + 1) % side, (j + 1) * side + i), ((j + 1) * side + i, j * side + (i + 1) % side, (j + 1) * side + (i + 1) % side))])
        put(np.array(v), f, np.tile(np.array(((.30, .225, .12), (.21, .15, .085), (.085, .058, .036))[rng.integers(3)]), (len(v), 1)))
    me = bpy.data.meshes.new("soil")
    V, F, C = np.concatenate(V), np.concatenate(F), np.concatenate(C)
    me.vertices.add(len(V))
    me.vertices.foreach_set("co", V.ravel())
    me.loops.add(F.size)
    me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3))
    me.update()
    me.polygons.foreach_set("use_smooth", [True] * len(F))
    me.color_attributes.new("Col", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.concatenate([C, np.ones((len(C), 1))], 1).ravel())
    ob = bpy.data.objects.new("soil", me)
    bpy.context.collection.objects.link(ob)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, -.0006))
    floor = bpy.context.object
    floor.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT").data.foreach_set("color", [.085, .058, .035, 1] * 4)
    print("SOIL", len(F), "triangles")
    m = bpy.data.materials.new("soil")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    out, em, ao, col, geo, mul, add = N("ShaderNodeOutputMaterial"), N("ShaderNodeEmission"), N("ShaderNodeAmbientOcclusion"), N("ShaderNodeVertexColor"), N("ShaderNodeNewGeometry"), N("ShaderNodeVectorMath"), N("ShaderNodeVectorMath")
    col.layer_name = "Col"
    ao.samples, ao.inputs["Distance"].default_value = 12, .005
    nt.links.new(em.outputs[0], out.inputs[0])
    for o in (ob, floor):
        o.data.materials.append(m)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale, cam.location = "ORTHO", size, (0, 0, .5)
    sc = bpy.context.scene
    sc.camera, sc.render.engine = cam, "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = 24, False
    sc.render.resolution_x = sc.render.resolution_y = n
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGB"
    for what in ("colour", "normal"):
        sc.view_settings.view_transform = "Standard" if what == "colour" else "Raw"
        for q in list(em.inputs[0].links):
            nt.links.remove(q)
        if what == "colour":                                                    # colour x how open the place is
            mul.operation = "MULTIPLY"
            nt.links.new(col.outputs[0], mul.inputs[0])
            nt.links.new(ao.outputs["AO"], mul.inputs[1])
            pos, tn, ramp, again = N("ShaderNodeNewGeometry"), N("ShaderNodeTexNoise"), N("ShaderNodeMapRange"), N("ShaderNodeVectorMath")      # the grain of the earth itself
            tn.inputs["Scale"].default_value, tn.inputs["Detail"].default_value = 1500, 5
            ramp.inputs[1].default_value, ramp.inputs[2].default_value, ramp.inputs[3].default_value, ramp.inputs[4].default_value = .30, .70, .55, 1.50
            again.operation = "MULTIPLY"
            nt.links.new(pos.outputs["Position"], tn.inputs["Vector"])
            nt.links.new(tn.outputs[0], ramp.inputs[0])
            nt.links.new(mul.outputs[0], again.inputs[0])
            nt.links.new(ramp.outputs[0], again.inputs[1])
            nt.links.new(again.outputs[0], em.inputs[0])
        else:
            add.operation = "MULTIPLY_ADD"
            nt.links.new(geo.outputs["Normal"], add.inputs[0])
            add.inputs[1].default_value, add.inputs[2].default_value = (.5, -.5, .5), (.5, .5, .5)      # DirectX: green down
            nt.links.new(add.outputs[0], em.inputs[0])
        sc.render.filepath = os.path.join(OUT, "T_Mp_Soil.png" if what == "colour" else "T_Mp_Soil_N.png")
        bpy.ops.render.render(write_still=True)
    print("SOIL_DONE")


if "--meshes" not in sys.argv:
    soil()
if "--soil" not in sys.argv:
    obs = [turf("Turf", 34, 13, 130, 1, 4, 1, 7, thatch=90), turf("TurfB", 26, 14, 150, 1, 4, 2, 11, thatch=110), turf("TurfLow", 22, 8, 40, 2.3, 1, 3, 3), turf("TurfTall", 13, 13, 45, 2.0, 5, 5, 2, 3.6), clover(), crumbs(), grit(), bits()]
print("TOYGROUND_DONE")
