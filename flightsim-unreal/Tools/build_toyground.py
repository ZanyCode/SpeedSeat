"""Builds what grows and lies on the ground where the 30 cm model plane is parked, at true size: tiles of short blades, clover, crumbs
of earth, twigs and small leaves -> Tools/out/modelplane/SM_Model_*.fbx (own shapes). UToyRig::LayGround places them.

    blender -b -P Tools/build_toyground.py

Units: metres. Origin = on the ground, middle of the tile. Vertex colour = colour, second UV = roughness (as M_MpParts).
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "modelplane")
CM = .01
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
MATS = {n: bpy.data.materials.new(n) for n in ("M_MpTurf", "M_MpBits")}


class Mesh:
    def __init__(self, name, mat):
        self.name, self.mat, self.v, self.f, self.c, self.n = name, mat, [], [], [], []

    def add(self, verts, faces, cols, normals=None):
        k = len(self.v)
        self.v += [tuple(p) for p in verts]
        self.f += [tuple(k + i for i in f) for f in faces]
        self.c += cols
        self.n += normals or [None] * len(verts)

    def export(self, rough=.7):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        u0, u1 = me.uv_layers.new(name="UVMap"), me.uv_layers.new(name="Surface")
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        for lp in me.loops:
            p = self.v[lp.vertex_index]
            u0.data[lp.index].uv = (p[0] * 6 + p[2] * 3, p[1] * 6)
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


def blade(m, r, x, y, h, w, lean, head, tone, steps):
    """a folded strip that bends over, dark at the foot; normals mostly up, so that a lawn is lit as one surface"""
    d, s = Vector((math.cos(head), math.sin(head), 0)), Vector((-math.sin(head), math.cos(head), 0))
    v, c, n = [], [], []
    turn = r.uniform(-.5, .5)
    for k in range(steps):
        t = k / steps
        p = Vector((x, y, -.0015)) + d * lean * h * t ** 1.8 + Vector((0, 0, h * (t - .30 * lean * t * t)))
        ss = (s * math.cos(turn * t) + d * math.sin(turn * t)) * w * .5 * (1 - .45 * t)
        for sg in (-1, 1):
            v.append(p + ss * sg)
            c.append(mix(mix(tone, (.052, .052, .022), .55), mix(tone, (.17, .17, .06), .18), min(1, t * 1.5)))
            n.append((ss.normalized() * sg * .35 + d * -.25 + Vector((0, 0, 1))).normalized())
    v.append(Vector((x, y, 0)) + d * lean * h + Vector((0, 0, h * (1 - .30 * lean))))
    c.append(mix(tone, (.24, .19, .08), r.uniform(.1, .5)))
    n.append((d * .2 + Vector((0, 0, 1))).normalized())
    f = [q for k in range(steps - 1) for q in ((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2),)] + [(2 * steps - 2, 2 * steps - 1, 2 * steps)]
    m.add(v, f, c, n)


def turf(name, tufts, each, lone, wide, steps, seed, lying):
    m, r = Mesh(name, "M_MpTurf"), random.Random(seed)
    half = 11.5 * CM                                                            # tiles of 20 cm overlap a little
    for _ in range(tufts):
        x, y, tone, big = r.uniform(-half, half), r.uniform(-half, half), r.choice(GREEN), r.uniform(.7, 1.25)
        for _ in range(each):
            a, q = r.uniform(0, 6.3), abs(r.gauss(0, .9)) * CM
            c = r.choice(STRAW) if r.random() < .14 else mix(tone, r.choice(GREEN), r.uniform(0, .6))
            blade(m, r, x + q * math.cos(a), y + q * math.sin(a), r.uniform(1.3, 3.4) * big * CM, r.uniform(.12, .24) * wide * CM, r.uniform(.15, 1.0), a + r.gauss(0, .7), c, steps)
    for _ in range(lone):
        blade(m, r, r.uniform(-half, half), r.uniform(-half, half), r.uniform(.7, 2.4) * CM, r.uniform(.10, .20) * wide * CM, r.uniform(.2, 1.1), r.uniform(0, 6.3), r.choice(GREEN + STRAW[:1]), steps)
    for _ in range(lying):                                                      # dry stalks lying across
        a, L, w = r.uniform(0, 6.3), r.uniform(2.5, 7) * CM, r.uniform(.07, .14) * CM
        p, d = Vector((r.uniform(-half, half), r.uniform(-half, half), r.uniform(.15, .7) * CM)), Vector((math.cos(a), math.sin(a), r.uniform(-.06, .06)))
        s, c = Vector((-d.y, d.x, 0)) * w / 2, r.choice(STRAW)
        q = p + d * L * .5 + Vector((0, 0, .1 * CM)) + s * r.uniform(-2, 2)
        e = p + d * L
        m.add([p - s, p + s, q + s, q - s, e + s, e - s], [(0, 1, 2, 3), (3, 2, 4, 5)], [c] * 6, [(0, 0, 1)] * 6)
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
        for j in range(26):
            z = 1 - 2 * (j + .5) / 26
            a, q = j * 2.4, math.sqrt(1 - z * z)
            d = Vector((q * math.cos(a), q * math.sin(a), z))
            c, t = Vector((x, y, .024)) + d * .0032, d.cross(Vector((0, .1, 1))).normalized() * .0011
            col = mix((.50, .30, .27), (.62, .60, .52), .5 + .5 * z)
            m.add([c - t, c + t, c + d * .0030], [(0, 1, 2)], [mix(col, (.2, .25, .1), .4)] * 2 + [col], [tuple(d)] * 3)
        m.add([(x - .0004, y, 0), (x + .0004, y, 0), (x + .0004, y, .024), (x - .0004, y, .024)], [(0, 1, 2, 3)], [(.07, .10, .03)] * 4, [(0, 0, 1)] * 4)
    return m.export()


def lump(m, r, at, size, col):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2 if size > .0034 else 1, radius=1)
    o = Vector((r.random() * 90, r.random() * 90, 0))
    sq = Vector((r.uniform(.8, 1.2), r.uniform(.8, 1.2), r.uniform(.55, .85)))
    v = []
    for q in bm.verts:
        k = 1 + .55 * noise.noise(q.co * 1.3 + o) + .28 * noise.noise(q.co * 3.1 + o)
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


obs = [turf("Turf", 27, 14, 130, 1.4, 2, 1, 7), turf("TurfB", 20, 15, 150, 1.4, 2, 2, 12), turf("TurfLow", 22, 8, 40, 1.9, 1, 3, 3), clover(), crumbs(), bits()]
print("TOYGROUND_DONE")
