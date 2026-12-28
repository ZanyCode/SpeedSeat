"""Cabin of the Cessna: closed lining, panel, glareshield, seats, yokes, moving gauge parts. The pilot is made by build_crew.py.

Run:  python Tools/make_panel.py && python Tools/make_cabin_textures.py, then  blender -b -P Tools/build_cockpit.py -- [out_dir]

The lining is the fuselage of cessna_shape.py, 35 mm further in, with the same window openings; the window frames of
build_cessna.py end in it. Axes like build_cessna.py. Writes Source/SpeedSeatFlight/CockpitLayout.h (Unreal centimetres).
Materials: M_PanelFace (print, dials, displays), M_Plastic / M_Leather / M_Carpet / M_Fabric (their colour is the vertex colour,
which also holds the ambient occlusion), M_Metal, M_Glass.
"""
import json
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cessna_shape as S  # noqa: E402
from cessna_mesh import Mesh, boolean, clean, loops_of, orient, prism, raw, thin  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = args[0] if args and not args[0].startswith("-") else os.path.join(HERE, "out", "cessna")
L = json.load(open(os.path.join(HERE, "out", "cessna", "cockpit_layout.json")))
PX, W, Z0, Z1 = L["panel_x"], L["width"], L["z0"], L["z1"]
YOKE_Y, YOKE_Z = 0.281, 0.072
COMPASS = (0.955, 0.0, 0.655)
bpy.ops.wm.read_factory_settings(use_empty=True)
random.seed(4)

SLOTS = ["M_PanelFace", "M_Plastic", "M_Leather", "M_Carpet", "M_Fabric", "M_Metal", "M_GaugeGlass", "M_Needle", "M_GaugeDisc", "M_Pilot", "M_Display"]
FACE, PLA, LEA, CAR, FAB, MET, GLA, NEE, GDI, PIL, DSP = range(len(SLOTS))
BLACK, DARK, ANTH, GREY, LIGHT, RED, WHITE = (0.010, 0.010, 0.011), (0.022, 0.022, 0.024), (0.045, 0.045, 0.048), (0.27, 0.265, 0.25), (0.46, 0.445, 0.41), (0.40, 0.015, 0.012), (0.62, 0.61, 0.58)
SEAT, SEAT2, DOORC, CARPET, ROOF, GLARE = (0.24, 0.195, 0.150), (0.060, 0.054, 0.048), (0.33, 0.300, 0.255), (0.215, 0.195, 0.168), (0.66, 0.645, 0.60), (0.020, 0.020, 0.021)
INSET = 0.035
CEIL, SILL, FLOOR = 0.985, 0.440, -0.440


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def img(file, data=False):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(OUT, file))
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        return t

    def mul(a, c):
        x = nt.nodes.new("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", "MULTIPLY"
        x.inputs[0].default_value = 1.0
        nt.links.new(a, x.inputs[6])
        nt.links.new(c, x.inputs[7])
        return x.outputs[2]
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    b.inputs["Roughness"].default_value = 0.55
    tile = {"M_Plastic": "Plastic", "M_Leather": "Leather", "M_Carpet": "Carpet", "M_Fabric": "Fabric"}.get(name)
    if tile:
        nt.links.new(mul(img(f"T_Cabin_{tile}_D.png").outputs[0], vc.outputs[0]), b.inputs["Base Color"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.6
        nt.links.new(img(f"T_Cabin_{tile}_N.png", True).outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
        b.inputs["Roughness"].default_value = {"M_Carpet": 0.95, "M_Fabric": 0.95, "M_Leather": 0.5}.get(name, 0.55)
    elif name in ("M_PanelFace", "M_GaugeDisc"):
        t = img("T_Panel.png" if name == "M_PanelFace" else "T_Gauges.png")
        nt.links.new(mul(t.outputs[0], vc.outputs[0]), b.inputs["Base Color"])
        if name == "M_PanelFace":
            nt.links.new(t.outputs[0], b.inputs["Emission Color"])
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(img("T_Panel_ORM.png", True).outputs[0], sep.inputs[0])
            nt.links.new(sep.outputs[0], b.inputs["Emission Strength"])
            nt.links.new(sep.outputs[1], b.inputs["Roughness"])
    elif name == "M_GaugeGlass":
        b.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1)
        b.inputs["Alpha"].default_value = 0.06
        b.inputs["Roughness"].default_value = 0.03
    elif name == "M_Metal":
        b.inputs["Base Color"].default_value = (0.6, 0.6, 0.62, 1)
        b.inputs["Metallic"].default_value = 1.0
        b.inputs["Roughness"].default_value = 0.3
    else:
        nt.links.new(vc.outputs[0], b.inputs["Base Color"])
    return m


MATS = [material(n) for n in SLOTS]


DENSITY = {PLA: 5.5, LEA: 3.0, CAR: 2.2, FAB: 9.5}      # texture tiles per metre


def box_uv(n, mat=PLA):
    """surface pattern, projected along the main direction of the face"""
    k = max(range(3), key=lambda i: abs(n[i]))
    a, b = [(1, 2), (0, 2), (0, 1)][k]
    f = DENSITY.get(mat, 2.0)
    return lambda p: (p[a] * f, p[b] * f)


def panel_uv(p):
    return ((W / 2 - p[1]) / W, (p[2] - Z0) / (Z1 - Z0))


class Cabin(Mesh):
    def face(self, vs, mat, colour=(1, 1, 1), uvfn=None, smooth=True):
        if uvfn is None:
            a, b, c = vs[0].co, vs[1].co, vs[2].co
            n = (b - a).cross(c - a)
            if n.length < 1e-12 and len(vs) > 3:
                n = (c - a).cross(vs[3].co - a)
            uvfn = panel_uv if mat == FACE else box_uv(n, mat)
        return super().face(vs, mat, colour, uvfn, smooth)

    def rbox(self, c, size, r, mat, colour, xf=None, seg=2, puff=0.0):
        """rounded box; puff: how far the faces bulge (cushions)"""
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        for v in t.verts:
            v.co = Vector(v.co[k] * size[k] for k in range(3))
        if puff:
            bmesh.ops.subdivide_edges(t, edges=t.edges[:], cuts=7, use_grid_fill=True)
            h = Vector(size) / 2
            for v in t.verts:
                p = v.co
                q = Vector(max(0.0, abs(p[k]) - (h[k] - r)) for k in range(3))
                if q.length > r * 0.999:
                    base = Vector(math.copysign(min(abs(p[k]), h[k] - r), p[k]) for k in range(3))
                    v.co = base + (p - base).normalized() * r
                for k in range(3):
                    if abs(abs(p[k]) - h[k]) < 1e-6:
                        a, b = [i for i in range(3) if i != k]
                        v.co[k] += math.copysign(puff * max(0, 1 - (p[a] / h[a]) ** 2) ** 0.7 * max(0, 1 - (p[b] / h[b]) ** 2) ** 0.7, p[k])
        elif r > 0:
            bmesh.ops.bevel(t, geom=t.edges[:] + t.verts[:], offset=min(r, min(size) * 0.48), segments=seg, affect="EDGES", profile=0.5)
        self.merge(t, mat, colour, None, Matrix.Translation(c) @ (xf or Matrix()), True)

    def knob(self, o, r, h, mat, colour, axis=(-1, 0, 0), n=20, knurl=0.0, dome=0.15):
        """turning knob; knurl: depth of the grooves"""
        prof = [(0, r), (h * 0.12, r * 1.0), (h * 0.80, r * 0.97), (h * 0.95, r * 0.88), (h * (1 + dome), 0.0)]
        fs = len(self.bm.verts)
        self.lathe(prof, o, axis, mat, colour, n=n)
        if knurl:
            self.bm.verts.ensure_lookup_table()
            ax = Vector(axis).normalized()
            for i, v in enumerate(self.bm.verts[fs:]):
                if i // n in (1, 2) and i % 2:
                    d = v.co - Vector(o)
                    rad = d - ax * d.dot(ax)
                    v.co -= rad.normalized() * knurl


def wall(x, z, s, off=0.0):
    """point on the cabin lining (the mesh itself, which is flatter than the curve it comes from)"""
    if LINING:
        hit = LINING[0].ray_cast(Vector((x, 0, z)), Vector((0, s, 0)))[0]
        if hit:
            return Vector((x, s * (abs(hit.y) - off), z))
    return Vector((x, s * (S.half_width(x, z, INSET) - off), z))


LINING = []
c = Cabin()


def letters(mesh, text, o, size, right=(0, -1, 0), up=(0, 0, 1), mat=PLA, colour=(0.62, 0.61, 0.58)):
    """raised print on a placard, centred on o"""
    cu = bpy.data.curves.new("t", "FONT")
    try:                                               # the face of the printed panel (make_panel.py)
        cu.font = bpy.data.fonts.load("C:/Windows/Fonts/bahnschrift.ttf", check_existing=True)
    except RuntimeError:
        pass
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = text, size, "CENTER", "CENTER", 1
    ob = bpy.data.objects.new("t", cu)
    bpy.context.collection.objects.link(ob)
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    r, u = Vector(right).normalized(), Vector(up).normalized()
    vs = [mesh.bm.verts.new(Vector(o) + r * v.co.x + u * v.co.y) for v in me.vertices]
    for f in me.polygons:
        mesh.face([vs[i] for i in f.vertices], mat, colour, smooth=False)
    bpy.data.objects.remove(ob, do_unlink=True)


def cross_screw(mesh, o, n, r=0.0032):
    """countersunk screw with a cross slot; n: where its head looks"""
    o, n = Vector(o), Vector(n).normalized()
    mesh.lathe([(0.0, r * 1.25), (0.0006, r * 1.2), (0.0012, r * 0.8), (0.0013, 0.0)], o, n, MET, n=10)
    a = n.orthogonal().normalized()
    for b in (a, n.cross(a)):
        d = n.cross(b)
        q = [o + n * 0.0016 + b * r * 0.72 * i + d * r * 0.13 * k for i, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        mesh.face([mesh.bm.verts.new(p) for p in q], PLA, BLACK, smooth=False)


def cushion(mesh, o, right, fwd, w, ln, seed, channels=4, high=0.030, col=None):
    """stitched upholstery: channels with sewn valleys, creases where one sits, sunk in the middle"""
    rg = random.Random(seed)
    right, fwd = Vector(right).normalized(), Vector(fwd).normalized()
    up = right.cross(fwd).normalized()
    creases = [(rg.uniform(0.12, 0.88), rg.uniform(0.15, 0.85), rg.uniform(-0.5, 0.5), rg.uniform(0.05, 0.16), rg.uniform(0.0012, 0.0030)) for _ in range(13)]
    def height(u, v):
        t = (u * channels) % 1.0 if u < 1 else 1.0
        h_ = high * (0.45 + 0.55 * max(0.0, 1 - abs(2 * t - 1) ** 2.6) ** 0.55)
        h_ *= min(1.0, (min(v, 1 - v) / 0.05 + 0.02)) ** 0.5 * min(1.0, (min(u, 1 - u) / 0.03 + 0.02)) ** 0.5
        h_ -= 0.006 * math.exp(-((u - 0.5) / 0.28) ** 2 - ((v - 0.42) / 0.30) ** 2)
        for cu_, cv_, sl, wd, am in creases:
            d = (v - cv_) - sl * (u - cu_) * w / ln
            h_ -= am * math.exp(-(d * ln / 0.0055) ** 2 - ((u - cu_) / wd) ** 2)
        return h_
    us = [(k + f) / channels for k in range(channels) for f in (0.0, 0.05, 0.18, 0.5, 0.82, 0.95)] + [1.0]
    nv = 16
    place = lambda u, v, dz=0.0: Vector(o) + right * (u - 0.5) * w + fwd * (v - 0.5) * ln + up * (height(u, v) + dz)      # noqa: E731
    mesh.rings([[place(u, k / nv) for u in us] for k in range(nv + 1)], LEA, col or SEAT, close=False)
    for k in range(1, channels):                       # double row of stitches beside every valley
        for s_ in (1, -1):
            for j in range(20):
                u, v = k / channels + s_ * 0.0065 / w, 0.05 + 0.90 * (j + 0.2) / 20
                a, b = place(u, v, 0.0007), place(u, v + 0.026, 0.0007)
                q = [a - right * 0.0007, a + right * 0.0007, b + right * 0.0007, b - right * 0.0007]
                mesh.face([mesh.bm.verts.new(p) for p in q], FAB, (0.42, 0.37, 0.30), smooth=False)
# ------------------------------------------------------------------ lining ---
FRONT, BACK = 1.17, -2.12


def skin_mesh(inset, front=FRONT):
    bm = bmesh.new()
    use, x = [], front
    while x > BACK + 0.03:
        use.append(x)
        x -= 0.075
    use.append(BACK)
    rr = [[bm.verts.new((v, y, z)) for y, z in S.ring(v, 56, inset)] for v in use]
    for a, b in zip(rr, rr[1:]):
        for i in range(56):
            bm.faces.new((a[i], a[(i + 1) % 56], b[(i + 1) % 56], b[i])).smooth = True
    bm.faces.new(rr[0][::-1])
    bm.faces.new(rr[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


bm = skin_mesh(INSET)
LINING.append(BVHTree.FromBMesh(bm))
shell = raw("lining", bm)
cut = []
for k, poly in (("ws", S.WINDSHIELD), ("back", S.BACK_WINDOW), ("doorL", S.DOOR_WINDOW), ("rearL", S.REAR_WINDOW), ("doorR", S.DOOR_WINDOW), ("rearR", S.REAR_WINDOW)):
    y = (-0.9, 0.9) if k in ("ws", "back") else (0.25, 0.9) if k.endswith("L") else (-0.9, -0.25)
    cut.append(raw("cut_" + k, prism(S.rounded(poly, *S.CORNER), *y)))
bm = boolean(shell, cut, "DIFFERENCE")
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 1], context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
rims = loops_of(bm)
for z in (CEIL, 0.955, SILL, FLOOR):
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1))
for x in (0.5, -1.10, -1.20, PX + 0.02):
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x, 0, 0), plane_no=(1, 0, 0))
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
m = {v: c.bm.verts.new(v.co) for v in bm.verts}
bm.normal_update()
LIN_FACES = []
for f in bm.faces:
    q = f.calc_center_median()
    if abs(f.normal.x) > 0.95 and q.x < -1.9:
        mt, col = CAR, (0.050, 0.047, 0.044)      # rear bulkhead: light, it filled the rear windows from outside like a beige plate
    elif abs(f.normal.x) > 0.95 or q.z < FLOOR:
        mt, col = CAR, CARPET
    elif q.z > CEIL and q.x > -1.10:
        continue                              # the flat headliner comes below
    elif q.z > SILL:
        mt, col = (FAB, (0.115, 0.100, 0.082)) if q.x < -1.42 and q.z < 0.70 else (FAB, ROOF) if q.z > 0.955 or q.x < -1.2 and f.normal.z > 0.5 else (PLA, LIGHT)
    else:
        mt, col = LEA, DOORC
    LIN_FACES.append(c.face([m[v] for v in reversed(f.verts)], mt, col, box_uv(f.normal, mt)))
bm.free()
# headliner between the wings, slightly sagging cloth with three sewn seams
rows = []
for i in range(25):
    x = 0.52 - 1.64 * i / 24
    r = []
    for k in range(17):
        t = k / 16 * 2 - 1
        y = S.half_width(x, CEIL, INSET) * 1.01
        sag = 0.006 * (1 - t * t) + 0.004 * abs(math.sin(math.pi * (i / 24) * 4)) ** 0.4
        r.append((x, t * y, CEIL + 0.004 - 0.008 * abs(t) ** 6 + 0.006 - sag))
    rows.append(r)
c.rings(rows, FAB, ROOF, close=False, flip=True)
for i in (3, 8, 13, 18):
    c.tube([Vector(p) - Vector((0, 0, 0.0008)) for p in rows[i][1:-1]], 0.0032, FAB, tuple(v * 0.72 for v in ROOF), n=5, caps=False)
c.rings([[(p[0], p[1], 1.02) for p in rows[0]], rows[0]], PLA, LIGHT, close=False, flip=True)
c.rings([rows[-1], [(p[0], p[1], 1.02) for p in rows[-1]]], PLA, LIGHT, close=False, flip=True)

# trim around the windows: thin moulded strips on one smooth curve, a black rubber seal at the pane


def even(row, step):
    """points at equal distances along a closed line"""
    ds = [(row[(i + 1) % len(row)] - p).length for i, p in enumerate(row)]
    total = sum(ds)
    n = max(24, round(total / step))
    out, i, acc = [], 0, 0.0
    for k in range(n):
        want = total * k / n
        while acc + ds[i] < want:
            acc += ds[i]
            i += 1
        out.append(row[i].lerp(row[(i + 1) % len(row)], (want - acc) / max(ds[i], 1e-9)))
    return out


def soft(row, step, reach):
    """the line with its corners rounded over about `reach` metres"""
    row = even(row, step)
    n = len(row)
    for _ in range(max(1, round((reach / step) ** 2))):
        row = [row[i] * 0.5 + (row[i - 1] + row[(i + 1) % n]) * 0.25 for i in range(n)]
    return row


def skin_dir(p, inset):
    """direction into the cabin, square to the fuselage section"""
    def f(x, y, z):
        w, top, bot, zc, eu, el = S.section(x)
        w, top, bot = w - inset, top - inset, bot + inset
        return abs(y / w) ** eu + abs((z - zc) / (top - zc)) ** eu if z >= zc else abs(y / w) ** el + abs((zc - z) / (zc - bot)) ** el
    h = 0.004
    g = Vector((f(p.x + h, p.y, p.z) - f(p.x - h, p.y, p.z), f(p.x, p.y + h, p.z) - f(p.x, p.y - h, p.z), f(p.x, p.y, p.z + h) - f(p.x, p.y, p.z - h)))
    return -g.normalized()


def frame_of(row, inset):
    """per point: along the line, towards the middle of the opening, into the cabin"""
    n = len(row)
    cen = sum(row, Vector()) / n
    no = [skin_dir(p, inset) for p in row]
    for _ in range(12):
        no = [(no[i] * 2 + no[i - 1] + no[(i + 1) % n]).normalized() for i in range(n)]
    out = []
    side = 0
    for i, p in enumerate(row):
        e = (row[(i + 1) % n] - row[i - 1]).normalized()
        q = no[i].cross(e).normalized()
        side += 1 if q.dot(cen - p) > 0 else -1
        out.append((e, q))
    return [(e, q if side > 0 else -q, w) for (e, q), w in zip(out, no)]


outer = raw("outer", skin_mesh(0.0, 1.32))
bm = boolean(outer, cut, "DIFFERENCE")
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 1], context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
outside = [soft(r, 0.012, 0.030) for r in loops_of(bm)]
bm.free()
TRIM, SEAL, VISOR = (0.36, 0.352, 0.33), (0.016, 0.016, 0.017), (0.44, 0.42, 0.375)
for row in rims:
    fine = soft(row, 0.012, 0.030)
    n = len(fine)
    cen = sum(fine, Vector()) / n
    out_row = min(outside, key=lambda r: (sum(r, Vector()) / len(r) - cen).length)
    out_fr = frame_of(out_row, 0.0)
    fr = frame_of(fine, INSET)
    # fewer points where the line is straight
    keep, turn, last = [0], 0.0, fine[0]
    for i in range(1, n):
        turn += fr[i][0].angle(fr[i - 1][0], 0.0) + fr[i][2].angle(fr[i - 1][2], 0.0)
        if turn > math.radians(7.5) or (fine[i] - last).length > 0.14:
            keep.append(i)
            turn, last = 0.0, fine[i]


    def onto(p):
        """nearest point of the outer line with its directions, between its points too: jumps from point to point made the seal wavy"""
        best = None
        for k, a in enumerate(out_row):
            k2 = (k + 1) % len(out_row)
            d_ = out_row[k2] - a
            t = min(max((p - a).dot(d_) / max(d_.length_squared, 1e-12), 0.0), 1.0)
            q = a + d_ * t
            if best is None or (q - p).length_squared < best[0]:
                best = ((q - p).length_squared, q, out_fr[k][1].lerp(out_fr[k2][1], t).normalized(), out_fr[k][2].lerp(out_fr[k2][2], t).normalized())
        return best[1:]
    near = [onto(fine[i]) for i in keep]
    prof = [(-0.034, -0.006), (-0.034, 0.0058), (-0.030, 0.0080), (-0.004, 0.0087), (0.0010, 0.0058), (0.002, 0.0)]
    rings = [[fine[i] + fr[i][1] * t + fr[i][2] * d for i in keep] for t, d in prof]
    seal = [[p + q * t + w * d for p, q, w in near] for t, d in ((0.001, 0.0225), (0.005, 0.0258), (0.013, 0.0265), (0.0225, 0.0225), (0.0245, 0.0045))]
    flip = (rings[0][1] - rings[0][0]).cross(rings[1][0] - rings[0][0]).dot(fr[0][1]) > 0          # the outer edge looks away from the opening
    c.rings(rings, PLA, TRIM, flip=flip)
    c.rings([rings[-1], seal[0]], PLA, SEAL, flip=flip)
    c.rings(seal, PLA, SEAL, flip=flip)
    # screws
    run, ln = [0.0], 0.0
    for i in range(1, n):
        ln += (fine[i] - fine[i - 1]).length
        run.append(ln)
    ns = max(6, round(ln / 0.26))
    for k in range(ns):
        i = min(range(n), key=lambda j: abs(run[j] - ln * (k + 0.5) / ns))
        o = fine[i] + fr[i][1] * -0.0175 + fr[i][2] * 0.0083
        c.lathe([(0.0, 0.0046), (0.0012, 0.0040), (0.0015, 0.0022), (0.0003, 0.0)], o, fr[i][2], MET, n=8)

# floor with the tunnel, rubber heel mats
rows = []
for i in range(23):
    x = FRONT - 3.25 * i / 22
    hw = S.half_width(x, FLOOR + 0.01, INSET) + 0.01
    rows.append([(x, hw * (1 - 2 * k / 16), FLOOR + 0.002) for k in range(17)])
c.rings(rows, CAR, CARPET, close=False, flip=False)
for s in (1, -1):
    c.rbox((0.62, s * 0.29, FLOOR + 0.006), (0.36, 0.30, 0.010), 0.004, PLA, (0.048, 0.047, 0.047))
    c.tube([(0.62 + a_ * 0.176, s * 0.29 + b_ * 0.146, FLOOR + 0.012) for a_, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1))], 0.0045, FAB, (0.10, 0.085, 0.065), n=6, caps=False)
    for k in range(9):
        c.rbox((0.47 + k * 0.037, s * 0.29, FLOOR + 0.012), (0.012, 0.27, 0.006), 0.002, PLA, (0.036, 0.035, 0.035), seg=1)

# ------------------------------------------------------------------ doors ---


def pad(s, x0, x1, z0, z1, off, mat, col, nx=10, nz=6, r=0.012, puff=0.004, grooves=0):
    """raised piece of upholstery on the side wall; grooves: sewn into that many fields, with stitches along the seams"""
    def height(u, v, edge=False):
        """thickness of the upholstery at a place of the piece"""
        q = off + puff * (1 - (2 * u - 1) ** 4) * (1 - (2 * v - 1) ** 4)
        if grooves:
            g_ = abs((u * grooves + 0.5) % 1 - 0.5)
            q += (-0.0075 * max(0.0, 1 - g_ / 0.03) + 0.0060 * (1 - (2 * g_ - 1) ** 4 if g_ > 0.03 else 0.0)) * (0.02 < u < 0.98) * min(1, 8 * v, 8 * (1 - v))
        ins = min(u * abs(x1 - x0), (1 - u) * abs(x1 - x0), v * (z1 - z0), (1 - v) * (z1 - z0))
        return q - min(off * 0.35, 0.007) * (1 - ins / r) ** 2 if ins < r else q
    rows = []
    us = [i / nx for i in range(1, nx)]
    if grooves:
        us = [(k + f) / grooves for k in range(grooves) for f in (0.0, 0.03, 0.09, 0.30, 0.5, 0.70, 0.91, 0.97)][1:]
    us = [0, 0.0001] + us + [0.9999, 1]
    vs = [0, 0.0001] + [i / nz for i in range(1, nz)] + [0.9999, 1]
    for i, u in enumerate(us):
        rr_ = []
        for k, v in enumerate(vs):
            x, z = x0 + (x1 - x0) * u, z0 + (z1 - z0) * v
            edge = i in (0, len(us) - 1) or k in (0, len(vs) - 1)
            rr_.append(wall(x, z, s, -0.004 if edge else height(u, v)))
        rows.append(rr_)
    dn = DENSITY[mat]
    c.rings(rows, mat, col, lambda p: (p.x * dn, (p.z - 0.3 * abs(p.y)) * dn), close=False, flip=s * (x1 - x0) < 0)      # one projection for the whole piece: no stretched grain at its rim
    if off == 0.014:                              # welt along the edge of the door panel, or its edge would wander in and out of the wall
        nx_, nz_ = 14, 8
        run = [(i / nx_, 0) for i in range(nx_)] + [(1, k / nz_) for k in range(nz_)] + [(1 - i / nx_, 1) for i in range(nx_)] + [(0, 1 - k / nz_) for k in range(nz_ + 1)]
        c.tube([wall(x0 + (x1 - x0) * u, z0 + (z1 - z0) * v, s, 0.002) for u, v in run], 0.0075, mat, tuple(0.55 * v for v in DOORC), n=6, axis=(0, 1, 0), caps=False)
    if grooves:
        for k in range(1, grooves):
            for j in range(int((z1 - z0 - 0.036) / 0.0125)):              # one row beside the seam, flat on the leather
                x, z = x0 + (x1 - x0) * k / grooves + 0.0085, z0 + 0.020 + j * 0.0125
                p = [wall(x + dx, z + dz, s, height((x + dx - x0) / (x1 - x0), (z + dz - z0) / (z1 - z0)) + 0.0012) for dx, dz in ((-0.0007, 0), (0.0007, 0), (0.0007, 0.0070), (-0.0007, 0.0070))]
                c.face([c.bm.verts.new(v) for v in (p if s > 0 else p[::-1])], FAB, (0.42, 0.37, 0.30), smooth=False)
    if grooves:                                   # piping around the cushion hides where it meets the panel below
        nx_, nz_ = 24, 5
        run = [(i / nx_, 0) for i in range(nx_)] + [(1, k / nz_) for k in range(nz_)] + [(1 - i / nx_, 1) for i in range(nx_)] + [(0, 1 - k / nz_) for k in range(nz_ + 1)]
        c.tube([wall(x0 + (x1 - x0) * u, z0 + (z1 - z0) * v, s, off - 0.012) for u, v in run], 0.0085, mat, SEAT2, n=6, axis=(0, 1, 0), caps=False)


for s in (1, -1):
    pad(s, 0.72, -0.36, -0.36, 0.415, 0.014, LEA, DOORC, 16, 10)
    pad(s, 0.62, -0.30, 0.175, 0.385, 0.030, LEA, SEAT, 40, 6, grooves=4, puff=0.004)
    pad(s, 0.655, -0.325, 0.020, 0.160, 0.022, FAB, (0.300, 0.262, 0.212), 14, 5, puff=0.004)          # cloth insert behind the armrest
    c.tube([wall(0.655 - 0.98 * k / 14, 0.1675, s, 0.017) for k in range(15)], 0.0048, PLA, TRIM, n=8, axis=(0, 1, 0))      # moulding between them
    pad(s, 0.695, -0.335, -0.352, -0.245, 0.021, CAR, CARPET, 12, 4, puff=0.002)                        # scuff carpet at the bottom, worn moulding on it
    c.tube([wall(0.695 - 1.03 * k / 14, -0.241, s, 0.018) for k in range(15)], 0.0062, PLA, (0.150, 0.143, 0.132), n=8, axis=(0, 1, 0))
    # map pocket with an elastic edge, a folded chart, a handbook and a pen in it
    for (x_, w_, h_, t_, d_, an, c_) in ((0.150, 0.165, 0.205, 0.0050, 0.026, 3, (0.60, 0.61, 0.58)), (0.135, 0.155, 0.190, 0.0040, 0.032, -2, (0.16, 0.27, 0.42)), (-0.080, 0.120, 0.180, 0.0120, 0.030, 4, (0.045, 0.055, 0.095))):
        p = wall(x_, -0.115, s, d_)
        c.rbox(p, (w_, t_, h_), 0.0012, PLA, c_, Matrix.Rotation(math.radians(an), 4, "Y"), seg=1)
    p = wall(-0.080, -0.115, s, 0.030) + Vector((0, -s * 0.0062, 0.060))
    c.box(p - Vector((0.040, 0.0004, 0.006)), p + Vector((0.040, 0.0004, 0.006)), PLA, (0.45, 0.42, 0.33))
    c.tube([wall(0.045, -0.16, s, 0.036), wall(0.048, -0.022, s, 0.036)], 0.0040, PLA, (0.06, 0.06, 0.065), n=8)
    c.tube([wall(0.0485, -0.040, s, 0.040), wall(0.0488, -0.018, s, 0.040)], 0.0014, MET, n=6)
    pad(s, 0.325, -0.250, -0.226, -0.062, 0.044, LEA, SEAT2, 12, 6, puff=0.010)
    c.tube([wall(0.320 - 0.565 * k / 12, -0.060, s, 0.043 + 0.008 * math.sin(math.pi * k / 12)) for k in range(13)], 0.0062, LEA, tuple(0.8 * v for v in SEAT2), n=8, axis=(0, 1, 0))
    # loudspeaker behind a perforated cover
    a = wall(0.580, -0.150, s, 0.024)
    c.lathe([(-0.020, 0.083), (0.0, 0.082), (0.0050, 0.080), (0.0085, 0.076), (0.0088, 0.070), (0.0052, 0.067)], a, (0, -s, 0), PLA, ANTH, n=32)
    c.lathe([(0.0052, 0.067), (0.0075, 0.045), (0.0085, 0.020), (0.0088, 0.0)], a, (0, -s, 0), FAB, (0.085, 0.083, 0.080), n=32)
    for k in range(4):
        q_ = math.pi / 4 + k * math.pi / 2
        cross_screw(c, a + Vector((math.cos(q_) * 0.0735, -s * 0.0087, math.sin(q_) * 0.0735)), (0, -s, 0), 0.0026)
    pad(s, -0.52, -1.50, -0.36, 0.40, 0.014, LEA, DOORC, 14, 8)
    pad(s, -0.60, -1.42, 0.160, 0.370, 0.030, LEA, SEAT, 34, 6, grooves=4, puff=0.004)
    pad(s, -0.58, -1.44, 0.000, 0.145, 0.022, FAB, (0.300, 0.262, 0.212), 14, 5, puff=0.004)
    pad(s, 1.12, 0.82, -0.40, 0.30, 0.008, CAR, CARPET, 5, 8)                                     # kick panel
    # armrest with a pull handle
    p0 = [wall(x_, 0.085 + dz, s, d) for x_, dz, d in ((0.30, -0.02, 0.0), (0.27, 0.0, 0.055), (0.10, 0.006, 0.066), (-0.12, 0.006, 0.066), (-0.27, 0.0, 0.060), (-0.30, -0.02, 0.0))]
    c.tube(p0, [0.028, 0.032, 0.034, 0.034, 0.032, 0.028], LEA, SEAT2, n=14, axis=(0, 0, 1))
    # inside door handle in a dark bowl, window latch, vent
    a = wall(0.370, 0.105, s, 0.031)      # well behind the loudspeaker, also as the pilot sees it
    c.lathe([(-0.016, 0.051), (0.0, 0.050), (0.006, 0.048), (0.007, 0.042), (0.001, 0.036), (0.000, 0.0)], a, (0, -s, 0), PLA, ANTH, n=24)
    c.tube([wall(0.370, 0.105, s, 0.030), wall(0.370, 0.105, s, 0.052)], 0.010, MET, n=10)
    c.tube([wall(0.360, 0.104, s, 0.052), wall(0.405, 0.108, s, 0.055), wall(0.462, 0.115, s, 0.053)], [0.010, 0.009, 0.007], MET, n=10)
    a = wall(-0.02, 0.455, s, 0.026)
    c.rbox(a, (0.045, 0.014, 0.020), 0.004, PLA, ANTH)
    c.tube([a + Vector((0.0, -s * 0.008, 0.0)), a + Vector((0.03, -s * 0.020, 0.022)), a + Vector((0.055, -s * 0.022, 0.028))], [0.006, 0.005, 0.005], MET, n=8)
    # belts: from the door post over the shoulder to the seat, buckle hanging
    top = wall(-0.43, 0.93, s, 0.020)
    path = [top, wall(-0.44, 0.72, s, 0.018), wall(-0.45, 0.45, s, 0.035), wall(-0.42, 0.10, s, 0.050), wall(-0.36, -0.10, s, 0.08)]
    rows = [[p + Vector((0.022, 0, 0)), p - Vector((0.022, 0, 0))] for p in path]
    c.rings(rows, FAB, DARK, close=False, flip=s < 0)
    c.rbox(top, (0.055, 0.018, 0.050), 0.008, PLA, ANTH)
    # cabin air vent: the pull tube in the corner above the windshield post
    a = Vector((0.545, s * 0.435, 0.945))
    c.lathe([(-0.05, 0.026), (0.016, 0.026), (0.018, 0.031), (0.024, 0.032), (0.027, 0.029), (0.027, 0.024), (0.010, 0.022), (0.010, 0.0)], a, (-1, 0, -0.15), PLA, TRIM, n=24)
    c.lathe([(0.011, 0.016), (0.030, 0.016), (0.034, 0.013), (0.034, 0.0)], a, (-1, 0, -0.15), PLA, ANTH, n=16)
    c.lathe([(0.034, 0.008), (0.036, 0.0)], a, (-1, 0, -0.15), MET, n=10)
    # sun visor, folded up under the roof
    tilt = Matrix.Rotation(math.radians(-3), 4, "Y")
    o = Vector((0.425, s * 0.235, 0.966))
    c.rbox(o, (0.150, 0.33, 0.0065), 0.0030, PLA, VISOR, tilt)
    edge_ = [Vector((a, b, -0.0034)) for a, b in S.rounded([(-0.068, -0.158), (0.068, -0.158), (0.068, 0.158), (-0.068, 0.158)], 0.012, 3)]
    c.tube([o + tilt @ p for p in edge_ + edge_[:1]], 0.0009, PLA, tuple(0.62 * v for v in VISOR), n=4, caps=False)      # stitched hem
    c.tube([(0.503, s * 0.425, 0.972), (0.503, s * 0.065, 0.972)], 0.005, MET, n=8)
    for y_ in (0.40, 0.09):
        c.rbox((0.503, s * y_, 0.976), (0.022, 0.026, 0.014), 0.003, PLA, ANTH)
# overhead: dome and map lights
c.rbox((-0.12, 0, 0.975), (0.26, 0.13, 0.030), 0.010, PLA, LIGHT)
c.rbox((-0.10, 0, 0.958), (0.10, 0.07, 0.006), 0.003, PLA, WHITE)
for s in (1, -1):
    c.lathe([(0, 0.014), (0.006, 0.013), (0.007, 0.0)], (-0.20, s * 0.035, 0.960), (0, 0, -1), PLA, ANTH, n=14)

# ------------------------------------------------------------------ panel ---
def dial_x(r):
    """plane of the dial; small instruments are shallow, or their rim hides the figures from the seat"""
    return PX + (0.015 if r > 0.03 else 0.007)



def disc(o, r, mat, colour=(1, 1, 1), n=40, uvfn=None):
    o = Vector(o)
    v = [c.bm.verts.new(o + Vector((0, math.cos(2 * math.pi * k / n) * r, math.sin(2 * math.pi * k / n) * r))) for k in range(n)]
    c.face(v[::-1], mat, colour, uvfn, False)


dials = [(g["name"], g["y"], g["z"], g["r"], g["kind"]) for g in L["gauges"]] + [(g["name"], g["y"], g["z"], g["r"], "static") for g in L["static"]]
yl, yr = L["radio_y"]
rz1, rz0 = L["radios"][0]["z1"], L["radios"][-1]["z0"]
# the plate, with real holes
cu = bpy.data.curves.new("plate", "CURVE")
cu.dimensions, cu.fill_mode = "2D", "BOTH"
cu.extrude, cu.bevel_depth, cu.bevel_resolution = 0.0010, 0.0009, 0
hwt = S.half_width(PX, 0.47, INSET)
outline = S.rounded([(-hwt - 0.01, Z1), (hwt + 0.01, Z1), (hwt + 0.01, 0.10), (0.515, Z0), (-0.515, Z0), (-hwt - 0.01, 0.10)], 0.012, 4)
holes = [[(y + (r + 0.003) * math.cos(2 * math.pi * k / 32), z + (r + 0.003) * math.sin(2 * math.pi * k / 32)) for k in range(32)] for _, y, z, r, _ in dials]
holes.append(S.rounded([(yl + 0.0015, rz1 + 0.0015), (yr - 0.0015, rz1 + 0.0015), (yr - 0.0015, rz0 - 0.0015), (yl + 0.0015, rz0 - 0.0015)], 0.002, 2))
for pts in [outline] + holes:
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, (a, b) in zip(sp.points, pts):
        p.co = (a, b, 0, 1)
    sp.use_cyclic_u = True
po = bpy.data.objects.new("plate", cu)
bpy.context.collection.objects.link(po)
me = bpy.data.meshes.new_from_object(po.evaluated_get(bpy.context.evaluated_depsgraph_get()))
bm = bmesh.new()
bm.from_mesh(me)
bpy.data.objects.remove(po, do_unlink=True)
for v in bm.verts:
    v.co = Vector((PX + 0.001 - v.co.z, v.co.x, v.co.y))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
if max(bm.faces, key=lambda f: f.calc_area() if f.calc_center_median().x < PX + 0.001 else 0).normal.x > 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
m = {v: c.bm.verts.new(v.co) for v in bm.verts}
for f in bm.faces:
    if f.normal.x < 0.5:
        c.face([m[v] for v in f.verts], FACE, (1, 1, 1), panel_uv, False)
bm.free()


def screw(y, z, x=PX - 0.0012, r=0.0032):
    c.lathe([(0, r), (0.0012, r * 0.92), (0.0018, 0.0)], (x, y, z), (-1, 0, 0), MET, n=10)
    a = random.uniform(0, math.pi)
    d = Vector((0, math.cos(a), math.sin(a))) * r * 0.75
    e = Vector((0, -math.sin(a), math.cos(a))) * r * 0.16
    o = Vector((x - 0.0019, y, z))
    c.face([c.bm.verts.new(p) for p in (o - d - e, o - d + e, o + d + e, o + d - e)], PLA, BLACK, None, False)


for name, y, z, r, kind in dials:
    big = r > 0.03
    GX = dial_x(r)
    # case front: rounded bezel ring, dark well, dial, glass
    bw = 0.0094 if big else 0.0052 if r < 0.02 else 0.0078
    c.lathe([(-0.016, r - 0.0002), (0.0030, r + 0.0004)], (PX, y, z), (-1, 0, 0), PLA, BLACK, n=40 if big else 28)
    prof = [(0.0030, r + 0.0004), (0.0068, r + bw * 0.22), (0.0083, r + bw * 0.50), (0.0058, r + bw * 0.88), (-0.001, r + bw)]
    c.lathe(prof, (PX, y, z), (-1, 0, 0), PLA, (0.040, 0.040, 0.042), n=40 if big else 28)
    if kind == "ai":
        n = 48
        a = [[Vector((GX - (0.0 if k else 0.0), y + rr_ * math.cos(2 * math.pi * i / n), z + rr_ * math.sin(2 * math.pi * i / n))) for i in range(n)] for k, rr_ in enumerate((r + 0.001, r * 0.80))]
        c.rings(a, FACE, (1, 1, 1), panel_uv, smooth=False, flip=False)
        c.rings([a[1], [p + Vector((0.02, 0, 0)) for p in a[1]]], PLA, BLACK, flip=False)
        # the little aeroplane in front of the horizon
        o = Vector((GX - 0.0022, y, z))
        for pts in ([(-0.62, 0.05), (-0.22, 0.05), (-0.22, -0.05), (-0.62, -0.05)], [(0.22, 0.05), (0.62, 0.05), (0.62, -0.05), (0.22, -0.05)], [(-0.05, 0.05), (0.05, 0.05), (0.05, -0.05), (-0.05, -0.05)],
                    [(-0.05, -0.62), (0.05, -0.62), (0.16, -0.80), (-0.16, -0.80)], [(-0.045, 0.62), (0.045, 0.62), (0.0, 0.80), (0.0, 0.80)]):
            v = [c.bm.verts.new(o + Vector((0, -a_ * r, b_ * r))) for a_, b_ in (pts if pts[2] != pts[3] else pts[:3])]
            f = c.face(v, PLA, (0.80, 0.26, 0.015), None, False)
            f.normal_update()
            if f.normal.x > 0:
                f.normal_flip()
    else:
        disc((GX + (0.0015 if kind == "card" else 0), y, z), r + 0.001, FACE, uvfn=panel_uv)
    if kind == "card":                         # fixed marks around the turning card: aeroplane and lubber line
        o = Vector((GX - 0.0032, y, z))
        for pts in ([(-0.02, 0.34), (0.02, 0.34), (0.035, 0.10), (0.30, -0.04), (0.30, -0.10), (0.03, -0.05), (0.02, -0.26), (0.11, -0.33), (0.11, -0.38), (-0.11, -0.38), (-0.11, -0.33), (-0.02, -0.26), (-0.03, -0.05), (-0.30, -0.10), (-0.30, -0.04), (-0.035, 0.10)],
                    [(-0.02, 0.98), (0.02, 0.98), (0.02, 0.80), (-0.02, 0.80)]):
            f = c.face([c.bm.verts.new(o + Vector((0, -a_ * r, b_ * r))) for a_, b_ in pts], PLA, (0.80, 0.26, 0.015), None, False)
            f.normal_update()
            if f.normal.x > 0:
                f.normal_flip()
    if kind == "static":                       # needles that do not move
        o = Vector((GX - 0.002, y, z))
        if name in ("vac", "egt", "amp"):
            bars = [(math.radians({"vac": 3, "egt": 22, "amp": 9}[name]), 0.72, 0.030)]
        else:
            bars = []
            for (w0, l0), ofs in (((0.022, 0.62), 0.10 if name == "vor1" else -0.26), ):
                a_ = [(ofs - w0, -l0), (ofs + w0, -l0), (ofs + w0, l0), (ofs - w0, l0)]
                f = c.face([c.bm.verts.new(o + Vector((0, -u * r, v * r))) for u, v in a_], PLA, WHITE, None, False)
                f.normal_update()
                if f.normal.x > 0:
                    f.normal_flip()
        for a_, l_, w_ in bars:
            u = Vector((0, -math.sin(a_), math.cos(a_)))
            v = Vector((0, math.cos(a_), math.sin(a_)))
            f = c.face([c.bm.verts.new(p) for p in (o - v * w_ * r, o + v * w_ * r, o + u * l_ * r)], PLA, WHITE, None, False)
            f.normal_update()
            if f.normal.x > 0:
                f.normal_flip()
    # slightly domed glass; its vertex colour is the soft picture of the side window in it
    dome = []
    for k in range(7):
        rr_ = (r + 0.0006) * (1 - k / 6 * 0.98)
        dome.append([Vector((PX - 0.0030 - 0.0030 * (1 - (rr_ / r) ** 2), y + rr_ * math.cos(2 * math.pi * i / 28), z + rr_ * math.sin(2 * math.pi * i / 28))) for i in range(28)])
    for f in c.rings(dome, GLA, flip=False):
        for lp in f.loops:
            u, v = (lp.vert.co.y - y) / r, (lp.vert.co.z - z) / r
            k = max(0.0, 1 - abs(v + 0.45 * u - 0.62) / 0.26) * max(0.0, 1 - (u - 0.15) ** 2 / 0.62) + 0.25 * max(0.0, 1 - abs(math.hypot(u, v) - 0.93) / 0.07) * (v < 0)
            lp[c.col] = (k, k, k, 1)
    if big:
        k = (r + 0.0094) * 0.83
        for a in (1, -1):
            for b in (1, -1):
                screw(y + a * k, z + b * k)
    if name in ("alt", "hdg", "ai", "vor1", "vor2"):      # setting knobs
        sides = {"alt": (1,), "hdg": (1, -1), "ai": (-1,), "vor1": (1,), "vor2": (1,)}[name]
        for sd in sides:
            c.knob((PX - 0.003, y + sd * r * 0.80, z - r * 0.80), 0.0058, 0.011, PLA, ANTH, n=16, knurl=0.0007)
# radio stack
for it in L["radios"]:
    z0, z1 = it["z0"] + 0.0004, it["z1"] - 0.0004
    dep = {"gps": 0.008, "audio": 0.005}.get(it["name"], 0.0065)
    x1 = PX - dep
    b = 0.0014
    front = [(yl - b, z1 - b), (yr + b, z1 - b), (yr + b, z0 + b), (yl - b, z0 + b)]
    outer = [(yl, z1), (yr, z1), (yr, z0), (yl, z0)]
    c.rings([[Vector((PX + 0.006, a_, b_)) for a_, b_ in outer], [Vector((x1 + b, a_, b_)) for a_, b_ in outer], [Vector((x1, a_, b_)) for a_, b_ in front]], PLA, DARK, smooth=False, flip=True)
    # face with sunken displays: strips around the windows
    ys = sorted({yl - b, yr + b} | {v for w in it["windows"] for v in w[:2]}, reverse=True)
    zs = sorted({z0 + b, z1 - b} | {v for w in it["windows"] for v in w[2:]})
    for ya, yb in zip(ys, ys[1:]):
        for za, zb in zip(zs, zs[1:]):
            ym, zm = (ya + yb) / 2, (za + zb) / 2
            win = next((w for w in it["windows"] if w[1] < ym < w[0] and w[2] < zm < w[3]), None)
            xx = x1 + (0.0025 if win else 0)
            q = [(xx, ya, za), (xx, yb, za), (xx, yb, zb), (xx, ya, zb)]
            c.face([c.bm.verts.new(p) for p in q[::-1]], FACE, (1, 1, 1), panel_uv, False)
    for w in it["windows"]:
        q = [(w[0], w[3]), (w[1], w[3]), (w[1], w[2]), (w[0], w[2])]
        c.rings([[Vector((x1, a_, b_)) for a_, b_ in q], [Vector((x1 + 0.0025, a_, b_)) for a_, b_ in q]], PLA, BLACK, smooth=False, flip=True)
    for y, z, r, r2 in it["knobs"]:
        c.knob((x1, y, z), r, 0.010, PLA, ANTH, n=18, knurl=0.0007, dome=0.0)
        if r2:
            c.knob((x1 - 0.0095, y, z), r2, 0.009, PLA, DARK, n=18, knurl=0.0006)
        c.rbox((x1 - (0.0205 if r2 else 0.0102), y, z + (r2 or r) * 0.55), (0.0008, 0.0009, (r2 or r) * 0.7), 0.0002, PLA, WHITE, seg=1)
    for y, z, w, h in it["buttons"]:
        c.rbox((x1 - 0.0015, y, z), (0.0050, w, h), 0.0010, PLA, (0.06, 0.06, 0.063), seg=1)
    for y in (yl - 0.0045, yr + 0.0045):
        screw(y, z1 - 0.0045, x1, 0.0018)
# rocker switches
for s_, y, n in L["switches"]:
    for k in range(n):
        yy, z = y - k * 0.019, L["switch_z"]
        c.rbox((PX - 0.0010, yy, z), (0.0050, 0.0180, 0.0330), 0.0012, PLA, DARK, seg=1)
        col = RED if s_ == "MASTER" else (0.42, 0.41, 0.385) if s_ != "AVIONICS" else (0.62, 0.61, 0.58)
        on = s_ not in ("PUMP", "PITOT", "TAXI")
        rot = Matrix.Rotation(math.radians(9 if on else -9), 4, "Y")
        c.rbox((PX - 0.0050, yy, z), (0.0085, 0.0135, 0.0265), 0.0018, PLA, col, rot, seg=2)
# circuit breakers
for (s_, a), y in zip(L["cbs"], L["cb_y"]):
    c.lathe([(0, 0.0075), (0.0025, 0.0072), (0.0028, 0.0055)], (PX, y, L["cb_z"]), (-1, 0, 0), MET, n=16)
    c.lathe([(0.002, 0.0050), (0.0085, 0.0050), (0.0092, 0.0043), (0.0092, 0.0)], (PX, y, L["cb_z"]), (-1, 0, 0), PLA, DARK, n=16)
# ignition lock with key and tag
o = Vector((PX, 0.440, 0.190))
c.lathe([(0, 0.0135), (0.003, 0.0130), (0.006, 0.0105), (0.0065, 0.0)], o, (-1, 0, 0), MET, n=24)
rot = Matrix.Rotation(math.radians(-35), 4, "X")
c.rbox(o + Vector((-0.016, 0, 0)), (0.022, 0.0022, 0.0085), 0.0008, MET, WHITE, rot, seg=1)
c.rbox(o + Vector((-0.034, 0, 0)), (0.018, 0.0030, 0.0210), 0.0014, PLA, ANTH, rot)
# throttle, mixture, cabin heat and air: straight plungers in a hexagon nut, the shaft square to the panel
BTN = (0.045, 0.045, 0.047)
for k, (s_, y, z) in enumerate(L["knobs"]):
    big = k < 2
    ax, o = (-1, 0, 0), (PX, y, z)
    rn = 0.0135 if big else 0.0098
    c.lathe([(0, rn * 1.22), (0.0012, rn * 1.20), (0.0014, rn)], o, ax, MET, n=28)                                   # washer
    c.lathe([(0.0010, rn), (0.0058, rn), (0.0066, rn * 0.90), (0.0066, 0.0)], o, ax, MET, (0.75, 0.75, 0.76), n=6)      # nut
    if k == 0:
        c.knob((PX - 0.0066, y, z), 0.0128, 0.0125, PLA, BTN, n=30, knurl=0.0011, dome=0.02)                         # friction collar
    else:
        c.lathe([(0.0066, rn * 0.66), (0.0105, rn * 0.62), (0.0105, 0.0)], o, ax, MET, n=20)
    x0, ln, rk, col = ((0.0400, 0.0290, 0.0190, BTN), (0.0330, 0.0220, 0.0175, RED), (0.0200, 0.0120, 0.0108, BTN), (0.0200, 0.0120, 0.0108, BTN))[k]
    c.lathe([(0.005, 0.0058 if big else 0.0036), (x0 + 0.002, 0.0058 if big else 0.0036)], o, ax, MET, n=16)          # shaft
    if k == 1:                                         # vernier: grooved rim, release button in the middle
        c.lathe([(x0, 0.0080), (x0 + 0.0010, rk * 0.92), (x0 + 0.0030, rk)], o, ax, PLA, col, n=40)
        c.knob((PX - x0 - 0.0030, y, z), rk, ln - 0.003, PLA, col, n=30, knurl=0.0016, dome=0.01)
        c.lathe([(x0 + ln, 0.0072), (x0 + ln + 0.0050, 0.0070), (x0 + ln + 0.0058, 0.0060), (x0 + ln + 0.0058, 0.0)], o, ax, PLA, (0.50, 0.02, 0.02), n=20)
    else:                                              # plain cylinder with rounded edges, slightly dished face
        e = 0.0022 if k == 0 else 0.0014
        c.lathe([(x0, 0.0060 if big else 0.0040), (x0 + 0.0004, rk - e), (x0 + e, rk), (x0 + ln * 0.42, rk), (x0 + ln * 0.42 + 0.0008, rk - 0.0008), (x0 + ln * 0.42 + 0.0016, rk), (x0 + ln - e, rk), (x0 + ln - e * 0.3, rk - e * 0.4),
                 (x0 + ln, rk - e * 1.3), (x0 + ln - 0.0010, rk * 0.55), (x0 + ln - 0.0012, 0.0)], o, ax, PLA, col, n=36)
        if k > 1:
            letters(c, "HA"[k - 2], (PX - x0 - ln - 0.0004, y, z), 0.0110, (0, -1, 0))
# flap switch: its own screwed plate with the slot, a flat paddle at UP
fl, fr, f0, f1 = L["flaps"]
c.rbox((PX - 0.0012, (fl + fr) / 2, (f0 + f1) / 2), (0.0036, fl - fr, f1 - f0), 0.0014, PLA, (0.050, 0.050, 0.051))
q = [c.bm.verts.new((PX - 0.0032, y, z)) for y, z in ((fl - 0.0015, f0 + 0.0015), (fr + 0.0015, f0 + 0.0015), (fr + 0.0015, f1 - 0.0015), (fl - 0.0015, f1 - 0.0015))]
f = c.face(q, FACE, smooth=False)
f.normal_update()
if f.normal.x > 0:
    f.normal_flip()
for y in (fl - 0.0045, fr + 0.0045):
    cross_screw(c, (PX - 0.0033, y, f0 + 0.0045), (-1, 0, 0), 0.0021)
yf, zf = fr + 0.0140, f1 - 0.0205
c.rbox((PX - 0.013, yf, zf), (0.026, 0.0026, 0.0060), 0.0008, MET, WHITE)
c.rbox((PX - 0.0310, yf, zf), (0.0150, 0.0110, 0.0125), 0.0034, PLA, (0.62, 0.61, 0.58), seg=3)
# glove box door with latch, hour meter frame, microphone sockets, air vents
gy0, gy1, gz0, gz1 = L["glove"]
c.rbox((PX - 0.0005, (gy0 + gy1) / 2, (gz0 + gz1) / 2), (0.009, gy0 - gy1, gz1 - gz0), 0.006, PLA, (0.040, 0.040, 0.041))
c.lathe([(0, 0.0125), (0.004, 0.0120), (0.005, 0.0)], (PX - 0.005, (gy0 + gy1) / 2, gz1 - 0.022), (-1, 0, 0), MET, n=20)
c.rbox((PX - 0.011, (gy0 + gy1) / 2, gz1 - 0.022), (0.004, 0.003, 0.018), 0.001, MET, WHITE)
# laminated checklist, clipped to the door of the glove box
cy0, cy1, cz0, cz1 = L["card"]
quad = [c.bm.verts.new((PX - 0.0062 - 0.0010 * (1 - k), y, z)) for k, (y, z) in enumerate(((cy0, cz0), (cy1, cz0), (cy1, cz1), (cy0, cz1))) for k in (int(z == cz1),)]
f = c.face(quad, FACE, smooth=False)
f.normal_update()
if f.normal.x > 0:
    f.normal_flip()
c.rbox((PX - 0.0075, (cy0 + cy1) / 2, cz1 - 0.001), (0.005, 0.030, 0.008), 0.0015, MET, WHITE)
for y, z in ((-0.202, 0.440), (-0.202, 0.421)):
    c.lathe([(0, 0.0065), (0.003, 0.0062), (0.003, 0.0035), (-0.004, 0.0033)], (PX, y, z), (-1, 0, 0), MET, n=16)
c.rbox((PX - 0.003, -0.202, 0.281), (0.010, 0.011, 0.022), 0.002, PLA, (0.45, 0.10, 0.02))
for s in (1, -1):
    y = s * 0.490 if s < 0 else 0.4765
    z = 0.420 if s < 0 else 0.468
    r = 0.026 if s < 0 else 0.0
    if r:
        c.lathe([(0, r + 0.006), (0.005, r + 0.005), (0.006, r), (-0.006, r - 0.002), (-0.006, 0.0)], (PX, y, z), (-1, 0, 0), PLA, DARK, n=28)
        for k in range(5):
            c.rbox((PX - 0.002, y, z - 0.018 + k * 0.009), (0.012, math.sqrt(max(r * r - (0.018 - k * 0.009) ** 2, 1e-5)) * 1.9, 0.0016), 0.0005, PLA, ANTH, Matrix.Rotation(math.radians(25), 4, "Y"), seg=1)
for y, z in ((0.518, 0.478), (0.518, 0.24), (0.02, 0.485), (-0.170, 0.485), (-0.170, 0.300), (-0.515, 0.478), (-0.518, 0.29), (-0.29, 0.478), (0.13, 0.15), (0.505, 0.055), (-0.13, 0.050), (-0.46, 0.055), (0.020, 0.160)):
    screw(y, z)
# padded lower edge, dark ceiling of the foot well, wall seals beside the panel
row = [(PX - 0.004, 0.515 - 1.03 * k / 16, Z0 - 0.006) for k in range(17)]
c.tube(row, 0.014, LEA, GLARE, n=12, axis=(1, 0, 0))
rows = [[Vector((x, S.half_width(x, z, INSET) * (1 - 2 * k / 12) * 1.01, z)) for k in range(13)] for x, z in ((PX, Z0), (PX + 0.10, Z0 - 0.02), (FRONT, Z0 - 0.06))]
c.rings(rows, PLA, BLACK, close=False, flip=False)
for s in (1, -1):
    row = [wall(PX - 0.006, z, s, 0.000) for z in [Z0 + (Z1 - Z0) * k / 10 for k in range(11)]]
    c.tube(row, 0.013, LEA, GLARE, n=10, axis=(1, 0, 0))

# ------------------------------------------------------------------ glareshield ---
prof = [(PX + 0.02, Z1 - 0.004), (PX - 0.035, Z1 - 0.004), (PX - 0.050, Z1 + 0.002), (PX - 0.057, Z1 + 0.014), (PX - 0.055, Z1 + 0.028), (PX - 0.044, Z1 + 0.042), (PX - 0.020, Z1 + 0.053),
        (PX + 0.03, Z1 + 0.063), (PX + 0.10, Z1 + 0.074), (PX + 0.18, Z1 + 0.086), (PX + 0.26, Z1 + 0.099), (PX + 0.33, Z1 + 0.113), (PX + 0.37, Z1 + 0.125)]
rows = []
for i, (x, z) in enumerate(prof):
    r = []
    hw = S.half_width(max(x, PX - 0.02), min(z, 0.60), INSET) + 0.006
    for k in range(25):
        t = 1 - 2 * k / 24
        fall = 0.030 * abs(t) ** 5 * (0.4 + 0.6 * min(1, max(0, (PX + 0.2 - x) / 0.2)))
        back = 0.018 * t * t if x < PX else 0            # the edge curves away from the pilots at the sides
        r.append((x + back, t * hw, z - fall))
    rows.append(r)
arc = [0.0]
for (xa, za), (xb, zb) in zip(prof, prof[1:]):
    arc.append(arc[-1] + math.hypot(xb - xa, zb - za))
for i in range(len(rows) - 1):                            # the grain runs round the roll without a jump
    for k in range(24):
        q_ = [(i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)][::-1]
        f = c.face([c.bm.verts.new(rows[a][b]) for a, b in q_], LEA, GLARE, lambda p: (0.0, 0.0))
        for lp, (a, b) in zip(f.loops, q_):
            lp[c.bm.loops.layers.uv.active].uv = (rows[a][b][1] * DENSITY[LEA], arc[a] * DENSITY[LEA])
bmesh.ops.remove_doubles(c.bm, verts=[v for v in c.bm.verts if v.co.x > PX - 0.09 and v.co.z > Z1 - 0.06 and any(f.material_index == LEA for f in v.link_faces)], dist=0.00005)
for i in (1,):                                            # stitched seam
    x, z = prof[6]
    for k in range(86):
        y = 0.50 - k * 0.01176
        t = y / 0.53
        q_ = Vector((x + 0.016 + 0.018 * t * t * 0.3, y, z + 0.0038 - 0.026 * abs(t) ** 5))
        c.box(q_ - Vector((0.0008, 0.0031, 0.0007)), q_ + Vector((0.0008, 0.0031, 0.0007)), FAB, (0.10, 0.095, 0.085))
for s in (1, -1):                                         # defroster slots
    c.rbox((PX + 0.285, s * 0.24, Z1 + 0.1045), (0.026, 0.24, 0.006), 0.002, PLA, DARK, Matrix.Rotation(math.radians(-10), 4, "Y"))
    for k in range(11):
        c.rbox((PX + 0.285, s * (0.14 + k * 0.020), Z1 + 0.1075), (0.020, 0.0035, 0.003), 0.0, PLA, BLACK, Matrix.Rotation(math.radians(-10), 4, "Y"), seg=1)
# magnetic compass on its bracket
cx, cy, cz = COMPASS
c.rbox((cx + 0.008, 0, cz - 0.052), (0.045, 0.030, 0.045), 0.006, PLA, DARK)
hw_, hh, dp = 0.040, 0.034, 0.036
outer = S.rounded([(hw_, hh), (-hw_, hh), (-hw_, -hh), (hw_, -hh)], 0.016, 5)
inner = S.rounded([(0.029, 0.014), (-0.029, 0.014), (-0.029, -0.012), (0.029, -0.012)], 0.006, 5)
rings = [[Vector((cx + dp, a * 0.80, cz + b * 0.8)) for a, b in outer], [Vector((cx + dp * 0.7, a, cz + b)) for a, b in outer], [Vector((cx - dp + 0.006, a, cz + b)) for a, b in outer],
         [Vector((cx - dp, a * 0.93, cz + b * 0.93)) for a, b in outer], [Vector((cx - dp, a, cz + b)) for a, b in inner], [Vector((cx - dp + 0.008, a, cz + b)) for a, b in inner]]
c.rings(rings, PLA, DARK, caps=(True, False), flip=True)
c.rings([rings[-1], [Vector((cx - 0.004, p.y * 1.02, p.z)) for p in rings[-1]]], PLA, BLACK, flip=True)
c.face([c.bm.verts.new(p + Vector((-0.005, 0, 0))) for p in rings[-1]][::-1], GLA, (0.10, 0.10, 0.10), smooth=False)
c.rbox((cx - dp + 0.0065, 0, cz + 0.001), (0.001, 0.0012, 0.026), 0.0003, PLA, (0.8, 0.25, 0.02), seg=1)
c.rbox((cx - dp - 0.0005, 0, cz - 0.0225), (0.002, 0.050, 0.012), 0.001, PLA, WHITE, seg=1)       # deviation card
for s in (1, -1):
    screw(s * 0.033, cz + 0.026, cx - dp, 0.0022)

# ------------------------------------------------------------------ pedestal, pedals ---
c.rbox((PX - 0.055, -0.052, -0.205), (0.20, 0.155, 0.46), 0.014, PLA, (0.070, 0.069, 0.070))
PB = PX - 0.155                                          # its face towards the seats
WORN = (0.135, 0.132, 0.128)
for s in (1, -1):
    # moulded corner strips, rubbed bright by knees, and the joint of the two half shells on the sides
    c.tube([(PB + 0.0035, -0.052 + s * 0.0740, z) for z in (-0.415, -0.30, -0.18, -0.06, 0.008)], [0.0042, 0.0044, 0.0050, 0.0054, 0.0046], PLA, WORN, n=8)
    c.rbox((PX - 0.055, -0.052 + s * 0.0772, -0.205), (0.0022, 0.0020, 0.43), 0.0006, PLA, BLACK, seg=1)
    for z in (-0.38, -0.21, -0.03):
        cross_screw(c, (PX - 0.075, -0.052 + s * 0.0776, z), (0, s, 0), 0.0036)
c.tube([(PB + 0.004, -0.052 + 0.0725 * k, 0.0215) for k in (-1, -0.5, 0, 0.5, 1)], 0.0046, PLA, WORN, n=8)
# screwed cover plate with the slot of the trim wheel, scale, print
for y0_, y1_, z0_, z1_ in ((-0.121, -0.0715, -0.285, -0.030), (-0.0325, 0.017, -0.285, -0.030), (-0.121, 0.017, -0.030, 0.006), (-0.121, 0.017, -0.340, -0.285)):
    c.box((PB - 0.0028, y0_, z0_), (PB + 0.002, y1_, z1_), PLA, (0.032, 0.032, 0.034), bevel=0.0007)
c.box((PB - 0.0004, -0.0715, -0.285), (PB + 0.001, -0.0325, -0.030), PLA, BLACK)
for y_s in (-0.114, 0.010):
    for z in (-0.332, -0.205, -0.002):
        cross_screw(c, (PB - 0.0030, y_s, z), (-1, 0, 0), 0.0030)
letters(c, "ELEVATOR TRIM", (PB - 0.0033, -0.052, -0.012), 0.0100, (0, -1, 0))
for t_, z in (("NOSE", -0.052), ("DN", -0.062), ("NOSE", -0.246), ("UP", -0.256)):
    letters(c, t_, (PB - 0.0033, -0.094, z), 0.0085, (0, -1, 0))
letters(c, "TAKE-", (PB - 0.0033, -0.095, -0.150), 0.0072, (0, -1, 0))
letters(c, "OFF", (PB - 0.0033, -0.095, -0.159), 0.0072, (0, -1, 0))
for k in range(9):
    c.box((PB - 0.0034, 0.004, -0.064 - k * 0.0225), (PB - 0.0026, 0.004 + (0.010 if k % 4 == 0 else 0.006), -0.0628 - k * 0.0225), PLA, WHITE)
letters(c, "FUEL SELECTOR", (PB - 0.0033, -0.052, -0.305), 0.0092, (0, -1, 0))
letters(c, "BOTH ON FOR TAKEOFF AND LANDING", (PB - 0.0033, -0.052, -0.322), 0.0058, (0, -1, 0))
o = Vector((PX - 0.160, -0.052, -0.155))                 # elevator trim wheel in its slot
c.lathe([(-0.011, 0.088), (-0.013, 0.094), (-0.008, 0.099), (0.008, 0.099), (0.013, 0.094), (0.011, 0.088)], o, (0, 1, 0), PLA, DARK, n=48)
c.lathe([(-0.004, 0.090), (-0.004, 0.0)], o, (0, 1, 0), PLA, DARK, n=32)
c.lathe([(0.004, 0.090), (0.004, 0.0)], o, (0, 1, 0), PLA, DARK, n=32)
for k in range(26):
    a = 2 * math.pi * k / 26
    c.rbox(o + Vector((math.cos(a) * 0.0985, 0, math.sin(a) * 0.0985)), (0.006, 0.022, 0.006), 0.002, PLA, DARK, Matrix.Rotation(-a, 4, "Y"), seg=1)
c.rbox((PX - 0.1565, -0.008, -0.10), (0.004, 0.020, 0.075), 0.001, PLA, WHITE, seg=1)
c.rbox((PX - 0.1590, -0.008, -0.108), (0.003, 0.016, 0.004), 0.0008, PLA, RED, seg=1)
c.rbox((PX - 0.135, -0.052, FLOOR + 0.035), (0.20, 0.135, 0.060), 0.010, PLA, (0.070, 0.069, 0.070))     # fuel selector
c.lathe([(0, 0.046), (0.004, 0.044), (0.004, 0.0)], (PX - 0.150, -0.052, FLOOR + 0.066), (0, 0, 1), PLA, WHITE, n=32)
c.rbox((PX - 0.162, -0.052, FLOOR + 0.080), (0.070, 0.016, 0.020), 0.006, PLA, RED)
for t_, a_, b_ in (("BOTH", 0.034, 0.0), ("LEFT", 0.0, 0.032), ("RIGHT", 0.0, -0.032), ("OFF", -0.036, 0.0)):
    letters(c, t_, (PX - 0.150 + a_, -0.052 + b_, FLOOR + 0.0708), 0.0095, (0, -1, 0), (1, 0, 0), colour=(0.02, 0.02, 0.02))
for y in (0.375, 0.205, -0.205, -0.375):
    c.tube([(PX + 0.16, y, Z0 - 0.05), (PX + 0.145, y, -0.20), (PX + 0.125, y, -0.30)], 0.011, MET, n=10)
    rot = Matrix.Rotation(math.radians(-24), 4, "Y")
    c.rbox((PX + 0.105, y, -0.300), (0.014, 0.094, 0.152), 0.006, MET, WHITE, rot)
    c.rbox(Vector((PX + 0.105, y, -0.300)) + rot @ Vector((-0.0075, 0, 0)), (0.006, 0.086, 0.142), 0.003, PLA, (0.060, 0.059, 0.058), rot)
    for k in range(6):
        p = rot @ Vector((-0.010, 0, -0.055 + k * 0.022))
        c.rbox(Vector((PX + 0.105, y, -0.300)) + p, (0.007, 0.080, 0.009), 0.002, PLA, (0.095, 0.092, 0.088), rot, seg=1)
    c.tube([(PX + 0.13, y - 0.04, -0.355), (PX + 0.13, y + 0.04, -0.355)], 0.008, MET, n=8)
c.tube([(PX + 0.13, 0.42, -0.36), (PX + 0.13, -0.42, -0.36)], 0.010, MET, n=10)
# fire extinguisher between the seats
c.lathe([(0, 0.030), (0.005, 0.037), (0.21, 0.037), (0.235, 0.022), (0.250, 0.012), (0.262, 0.012), (0.262, 0)], (0.05, 0.0, FLOOR + 0.045), (1, 0, 0), PLA, RED, n=22)

# ------------------------------------------------------------------ seats ---


def seat(x, y, w=0.44, back=0.62):
    c.rbox((x, y, -0.075), (0.50, w, 0.13), 0.045, LEA, SEAT, puff=0.012)
    cushion(c, (x + 0.015, y, -0.010), (0, -1, 0), (1, 0, 0), 0.325, 0.40, int(1000 + y * 100))
    c.tube([(x + 0.215, y + 0.172 * k, -0.010) for k in (-1, -0.5, 0, 0.5, 1)], 0.0045, LEA, SEAT2, n=6)          # piping in front
    for s in (1, -1):
        c.rbox((x - 0.01, y + s * (w / 2 - 0.035), 0.004), (0.46, 0.065, 0.070), 0.028, LEA, SEAT2)
    rot = Matrix.Rotation(math.radians(-13), 4, "Y")
    o = Vector((x - 0.27, y, -0.02))
    c.rbox(o + rot @ Vector((0, 0, back / 2)), (0.105, w, back), 0.040, LEA, SEAT, rot, puff=0.010)
    cushion(c, o + rot @ Vector((0.052, 0, back * 0.52)), (0, -1, 0), rot @ Vector((0, 0, 1)), 0.325, back * 0.80, int(2000 + y * 100), high=0.024)
    for s in (1, -1):
        c.rbox(o + rot @ Vector((0.045, s * (w / 2 - 0.035), back * 0.50)), (0.075, 0.065, back * 0.88), 0.030, LEA, SEAT2, rot)
        c.tube([o + rot @ Vector((0, s * 0.055, back - 0.02)), o + rot @ Vector((0, s * 0.055, back + 0.07))], 0.006, MET, n=8)
        c.tube([(x + 0.20, y + s * 0.17, -0.14), (x + 0.22, y + s * 0.17, FLOOR)], 0.013, MET, n=10)
        c.tube([(x - 0.20, y + s * 0.17, -0.14), (x - 0.21, y + s * 0.17, FLOOR)], 0.013, MET, n=10)
        c.rbox((x, y + s * 0.17, FLOOR + 0.008), (0.62, 0.022, 0.016), 0.004, MET, WHITE, seg=1)
    c.rbox(o + rot @ Vector((0.0, 0, back + 0.125)), (0.085, 0.26, 0.155), 0.038, LEA, SEAT, rot, puff=0.008)
    for s in (1, -1):                                          # lap belt
        rows = [[Vector((x - 0.16 + dx, y + s * yy, z_)) for dx in (0.022, -0.022)] for yy, z_ in ((w / 2 + 0.004, -0.10), (w / 2 - 0.02, 0.050), (0.10, 0.030), (0.03, 0.028))]
        c.rings(rows, FAB, DARK, close=False, flip=s < 0)
    c.rbox((x - 0.16, y + 0.01, 0.036), (0.050, 0.070, 0.014), 0.004, MET, WHITE)


seat(-0.02, YOKE_Y)
seat(-0.02, -YOKE_Y)
# baggage net in front of the rear bulkhead
for k in range(-7, 8):
    for sg in (1, -1):
        pts = [(y, 0.02 + sg * (y - k * 0.10) + (0.36 if sg < 0 else 0.0)) for y in [-0.36 + 0.06 * j for j in range(13)]]
        pts = [(-2.085, y, z) for y, z in pts if -0.12 < z < 0.61 and abs(y) < S.half_width(-2.085, z, INSET + 0.02)]
        if len(pts) > 1:
            c.tube(pts, 0.0045, FAB, (0.30, 0.27, 0.22), n=4, caps=False)
c.tube([(-2.085, -0.27, 0.612), (-2.085, 0.0, 0.606), (-2.085, 0.27, 0.612)], 0.012, FAB, (0.10, 0.095, 0.085), n=6)
# rear bench with head restraints and a dark bolster along its top
for y in (0.23, -0.23):
    c.rbox((-1.325, y, 0.575), (0.080, 0.25, 0.135), 0.036, LEA, SEAT2, Matrix.Rotation(math.radians(-14), 4, "Y"), puff=0.008)
    for s in (1, -1):
        c.tube([(-1.300, y + s * 0.05, 0.46), (-1.318, y + s * 0.05, 0.54)], 0.006, MET, n=8)
c.tube([(-1.300, 0.40 - 0.80 * k / 8, 0.468) for k in range(9)], 0.036, LEA, SEAT2, n=12, squash=0.8)
c.rbox((-0.98, 0, -0.115), (0.46, 0.92, 0.14), 0.045, LEA, SEAT, puff=0.012)
rot = Matrix.Rotation(math.radians(-14), 4, "Y")
c.rbox(Vector((-1.24, 0, 0.20)), (0.11, 0.92, 0.58), 0.040, LEA, SEAT, rot, puff=0.010)
for y in (0.23, -0.23):
    for k in range(4):
        c.rbox((-0.97, y - 0.12 + k * 0.08, -0.042), (0.34, 0.074, 0.030), 0.013, LEA, SEAT, seg=1)
        c.rbox(Vector((-1.24, 0, 0.20)) + rot @ Vector((0.052, y - 0.12 + k * 0.08, 0.0)), (0.034, 0.074, 0.46), 0.014, LEA, SEAT, rot, seg=1)
c.rbox((-1.78, 0.02, -0.10), (0.34, 0.42, 0.24), 0.05, FAB, (0.030, 0.045, 0.070), puff=0.02)      # travel bag
c.tube([(-1.78, -0.08, 0.02), (-1.78, -0.05, 0.07), (-1.78, 0.07, 0.07), (-1.78, 0.10, 0.02)], 0.010, FAB, DARK, n=8)

# ------------------------------------------------------------------ yoke (pivot at the panel, column runs aft) ---
y_ = Cabin()
y_.lathe([(0.012, 0.0165), (-0.006, 0.0165), (-0.010, 0.012)][::-1], (0, 0, 0), (1, 0, 0), PLA, DARK, n=20)
y_.tube([(0.10, 0, 0), (-0.215, 0, 0)], 0.0125, MET, n=18)
YK, YK2 = (0.036, 0.036, 0.038), (0.075, 0.073, 0.071)
y_.rbox((-0.232, 0, -0.002), (0.052, 0.088, 0.060), 0.012, PLA, YK)
y_.rbox((-0.232, 0, -0.002), (0.0024, 0.0892, 0.0612), 0.0010, PLA, BLACK, seg=1)                     # joint of the two shells
y_.rbox((-0.2585, 0, 0.000), (0.005, 0.066, 0.040), 0.0035, PLA, YK2)
y_.rbox((-0.2612, 0, 0.0045), (0.0016, 0.046, 0.016), 0.0006, MET, WHITE, seg=1)                       # maker's plate
letters(y_, "SKYHAWK", (-0.2623, 0, 0.0045), 0.0088, (0, -1, 0), colour=(0.03, 0.04, 0.10))
for ys_ in (1, -1):
    cross_screw(y_, (-0.2612, ys_ * 0.028, 0.0045), (-1, 0, 0), 0.0024)
    cross_screw(y_, (-0.2612, ys_ * 0.028, -0.0135), (-1, 0, 0), 0.0024)
for s in (1, -1):
    # one casting: arm out of the hub, down a little, then the horn up and slightly inwards
    path = [(-0.234, s * 0.030, -0.006), (-0.235, s * 0.062, -0.014), (-0.237, s * 0.098, -0.018), (-0.240, s * 0.130, -0.010), (-0.243, s * 0.150, 0.012),
            (-0.247, s * 0.157, 0.042), (-0.252, s * 0.156, 0.074), (-0.258, s * 0.150, 0.102), (-0.264, s * 0.141, 0.122)]
    sm = []
    for i in range(len(path) - 1):
        p0, p1, p2, p3 = (Vector(path[min(max(i + k, 0), len(path) - 1)]) for k in (-1, 0, 1, 2))
        for k in range(3):
            t = k / 3
            sm.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    sm.append(Vector(path[-1]))
    n = len(sm)
    rad = [0.0150 + 0.0028 * (1 if i > n * 0.48 else 0) + 0.0007 * math.sin(i * math.pi) for i in range(n)]
    y_.tube(sm[:int(n * 0.50)], rad[:int(n * 0.50)], PLA, YK, n=16, squash=0.86)
    # flash line of the casting, screws, collar where the grip starts, seam and finger grooves of the grip
    y_.tube([p + Vector((-rad[i] * 0.985, 0, 0)) for i, p in enumerate(sm[1:int(n * 0.48)])], 0.0008, PLA, YK2, n=4)
    for i in (4, 9):
        cross_screw(y_, sm[i] + Vector((-rad[i] - 0.0002, 0, 0)), (-1, 0, 0), 0.0030)
    j = int(n * 0.50)
    y_.lathe([(-0.0030, 0.0170), (-0.0026, 0.0192), (0.0026, 0.0192), (0.0030, 0.0170)], sm[j], sm[j + 1] - sm[j - 1], PLA, YK2, n=20)
    grip = [(sm[i], (sm[min(i + 1, n - 1)] - sm[i - 1]).normalized()) for i in range(j + 1, n)]
    for i, (p, t_) in enumerate(grip):
        side_ = t_.cross(Vector((1, 0, 0))).normalized() * (1 if s > 0 else -1)
        side_ = side_ if side_.y * s > 0 else -side_
        if i + 1 < len(grip):
            for f_ in (0.0, 0.5):                       # stitches of the leather sleeve, on the outside
                a_ = p.lerp(grip[i + 1][0], f_) + (side_ * 0.80 + Vector((-0.60, 0, 0))) * 0.0182
                y_.tube([a_, a_ + t_ * 0.0036 + Vector((0, 0, 0.0002))], 0.0007, FAB, (0.30, 0.28, 0.24), n=4)
    y_.tube(sm[int(n * 0.50) - 1:], rad[int(n * 0.50) - 1:], LEA, (0.016, 0.016, 0.017), n=16)
    e = sm[-1]
    y_.lathe([(-0.002, 0.0186), (0.001, 0.0192), (0.0045, 0.0186), (0.0062, 0.0160), (0.0068, 0.0)], e - Vector((0, 0, 0.002)), (sm[-1] - sm[-2]), PLA, YK2, n=20)
    cross_screw(y_, e + (sm[-1] - sm[-2]).normalized() * 0.0052, sm[-1] - sm[-2], 0.0032)
    if s > 0:                                              # push-to-talk, electric trim, autopilot release
        y_.lathe([(0, 0.0058), (0.005, 0.0055), (0.006, 0)], sm[-3] + Vector((-0.016, 0, 0.0)), (-1, 0, 0), PLA, RED, n=14)
        y_.rbox(sm[-5] + Vector((-0.018, 0, 0)), (0.008, 0.012, 0.018), 0.003, PLA, WHITE)
    else:
        y_.lathe([(0, 0.0050), (0.004, 0.0048), (0.005, 0)], sm[-3] + Vector((-0.016, 0, 0.0)), (-1, 0, 0), PLA, ANTH, n=14)
y_.tube([(-0.225, 0.0, -0.028), (-0.18, 0.004, -0.060), (-0.10, 0.006, -0.070), (-0.02, 0.004, -0.045), (0.012, 0.0, -0.030)], 0.0035, PLA, BLACK, n=8)   # cable to the switches

# ------------------------------------------------------------------ gauge parts, one unit = dial radius ---
ne = Cabin()
for col, k in ((WHITE, 0.0),):
    q = [(0.0, -0.020, -0.05), (0.0, 0.020, -0.05), (0.0, 0.026, 0.45), (0.0, 0.010, 0.78), (0.0, 0.0, 0.84), (0.0, -0.010, 0.78), (0.0, -0.026, 0.45)]
    ne.face([ne.bm.verts.new((x, -a, b)) for x, a, b in q][::1], NEE, (1, 1, 1), lambda p: (0.5, 0.5), False)
    ne.face([ne.bm.verts.new((x, -a, b)) for x, a, b in ((0, -0.030, -0.24), (0, 0.030, -0.24), (0, 0.020, -0.05), (0, -0.020, -0.05))], PLA, BLACK, None, False)
ne.lathe([(0.0, 0.085), (0.025, 0.080), (0.035, 0.0)], (0.004, 0, 0), (-1, 0, 0), PLA, BLACK, n=20)
di = Cabin()
n = 56
v = [di.bm.verts.new((0, -math.sin(2 * math.pi * k / n), math.cos(2 * math.pi * k / n))) for k in range(n)]
di.face(v[::-1], GDI, (1, 1, 1), lambda p: (0.25 - p.y * 0.249, 0.75 + p.z * 0.249), False)
ba = Cabin()      # horizon: the half of a ball that shows; pole of the picture = the middle of the instrument
rings = []
RB = 1.06
for i in range(13):
    el = math.pi * (i / 12 - 0.5)
    rings.append([Vector((-math.cos(el) * math.cos(az), -math.cos(el) * math.sin(az), math.sin(el))) * RB for az in (math.pi * (k / 20 - 0.5) for k in range(21))])
ball_uv = lambda p: (0.75 + math.atan2(-p.y, -p.x) / math.pi * 0.498 / 1.0 * 0.5 * 2 * 0.5, 0.75 + math.asin(max(-1, min(1, p.z / RB))) / math.pi * 0.498)      # noqa: E731
ba.rings(rings, GDI, (1, 1, 1), ball_uv, close=False, flip=True)
pl = Cabin()      # aeroplane of the turn coordinator
for pts in ([(-0.66, -0.025), (-0.66, 0.025), (-0.10, 0.045), (0.10, 0.045), (0.66, 0.025), (0.66, -0.025), (0.10, -0.045), (-0.10, -0.045)],
            [(-0.022, 0.0), (0.022, 0.0), (0.014, 0.23), (-0.014, 0.23)], [(-0.17, 0.085), (0.17, 0.085), (0.17, 0.110), (-0.17, 0.110)],
            [(0.105 * math.cos(2 * math.pi * k / 20), 0.105 * math.sin(2 * math.pi * k / 20)) for k in range(20)]):
    pl.face([pl.bm.verts.new((0, -a, b)) for a, b in pts], NEE, (1, 1, 1), lambda p: (0.5, 0.5), False)
co = Cabin()      # compass card, metres
rings = [[(0.0245 * math.cos(2 * math.pi * k / 48), 0.0245 * math.sin(2 * math.pi * k / 48), z) for k in range(49)] for z in (-0.0125, 0.0135)]
vr = [[co.bm.verts.new(p) for p in r] for r in rings]
for k in range(48):
    f = co.face((vr[0][k], vr[0][k + 1], vr[1][k + 1], vr[1][k]), GDI, (1, 1, 1), lambda p: (0, 0), True)
    for lp, (a, b) in zip(f.loops, ((k, 0), (k + 1, 0), (k + 1, 1), (k, 1))):
        # the side towards the seat (angle 180 degrees) shows heading 0 when the card is not turned; 030 is left of it
        t = a / 48 - 0.5
        lp[co.uv].uv = (t + 1 if k < 24 else t, 0.4995 - (1 - b) * 0.155)
disc_v = [co.bm.verts.new((0.0245 * math.cos(2 * math.pi * k / 24), 0.0245 * math.sin(2 * math.pi * k / 24), 0.0135)) for k in range(24)]
co.face(disc_v, PLA, DARK, None, False)

# ------------------------------------------------------------------ occlusion, export ---


def seen_faces(me):
    """numbers of the faces that can be seen from somewhere in the cabin or through its windows, with the faces around them (they carry the normals)"""
    from mathutils.bvhtree import BVHTree
    co = [v.co.copy() for v in me.vertices]
    tree = BVHTree.FromPolygons(co, [tuple(p.vertices) for p in me.polygons])
    eyes = [(x, y, z) for x in (0.30, 0.10, -0.10, -0.35, -0.75, -1.15, -1.70) for y in (0.38, 0.20, 0.0, -0.20, -0.38) for z in (0.86, 0.66, 0.42)]
    eyes += [(x, y, z) for x in (0.45, 0.1) for y in (0.40, 0.0, -0.40) for z in (0.12, -0.12)]
    eyes += [(-0.2 + math.cos(k * math.pi / 8) * d, math.sin(k * math.pi / 8) * d, z) for k in range(16) for d, z in ((3.0, 0.7), (3.0, 1.9), (3.0, -0.5), (1.5, 1.6))]
    eyes = [Vector(e) for e in eyes]
    random.Random(5).shuffle(eyes)
    on = set()
    for p in me.polygons:
        vs = [co[i] for i in p.vertices]
        n, m_ = p.normal, p.center.copy()
        pts = [q + n * 0.0004 for q in [m_] + [m_.lerp(v, 0.9) for v in vs]]
        for e in eyes:
            if (e - m_).dot(n) <= 0:
                continue
            if any(tree.ray_cast(q, e - q, (e - q).length)[0] is None for q in pts):
                on.add(p.index)
                break
    keep = {v for i in on for v in me.polygons[i].vertices}
    return {p.index for p in me.polygons if p.index in on or any(v in keep for v in p.vertices)}


def finish(mesh, name, ao=False, floor=0.42, cull=False):
    me = bpy.data.meshes.new(name)
    mesh.bm.to_mesh(me)
    mesh.bm.free()
    for x in MATS:
        me.materials.append(x)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    if ao and "--noao" not in args:
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.samples = 256
        sc.render.bake.target = "VERTEX_COLORS"
        sc.world = sc.world or bpy.data.worlds.new("W")
        sc.world.light_settings.distance = 0.45
        for o in bpy.data.objects:
            o.hide_render = o is not ob
        a = me.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
        me.color_attributes.active_color = a
        me.color_attributes.render_color_index = me.color_attributes.find("AO")
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.bake(type="AO")
        col, ao_ = me.color_attributes["Col"], me.color_attributes["AO"]
        for p in me.polygons:
            for li in p.loop_indices:
                k = ao_.data[li].color[0]
                k = 1.0 if p.material_index == GLA else max(floor, min(1.0, floor + (1.12 - floor) * k)) if p.material_index != FACE else max(0.55, min(1.0, 0.5 + 0.6 * k))
                q = col.data[li].color
                col.data[li].color = (q[0] * k, q[1] * k, q[2] * k, 1)
        me.color_attributes.remove(me.color_attributes["AO"])
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.color_attributes.render_color_index = 0
        for o in bpy.data.objects:
            o.hide_render = False
    if cull:
        on, had = seen_faces(me), len(me.polygons)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in on], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(me)
        bm.free()
        print("COCKPIT hidden faces removed:", had - len(me.polygons), "of", had)
    used = sorted({p.material_index for p in me.polygons})
    idx = [used.index(p.material_index) for p in me.polygons]
    me.materials.clear()
    for i in used:
        me.materials.append(MATS[i])
    for p, i in zip(me.polygons, idx):
        p.material_index = i
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True, mesh_smooth_type="FACE",
                             add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR")
    me.calc_loop_triangles()
    print("COCKPIT", name, len(me.loop_triangles), "tris", [m_.name for m_ in me.materials])
    return ob


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
# instrument glass is baked apart so that it does not shade the dials
glass_faces = [f for f in c.bm.faces if f.material_index == GLA]
g_ = Cabin()
for f in glass_faces:
    q = g_.face([g_.bm.verts.new(v.co) for v in f.verts], GLA, smooth=False)
    for a, b in zip(q.loops, f.loops):
        a[g_.col] = b[c.col]
bmesh.ops.delete(c.bm, geom=glass_faces, context="FACES")
# a hidden triangle behind the panel carries the material of the texts that the game writes on the navigation display
g_.face([g_.bm.verts.new((PX + 0.05, y_t, z_t)) for y_t, z_t in ((-0.07, 0.40), (-0.08, 0.40), (-0.08, 0.41))], DSP, smooth=False)
for q in (c, y_, ne, di, ba, pl, co):
    clean(q.bm)
orient([(c.bm, (0, 0, 0))], [(-0.05, 0.28, 0.84), (0.0, -0.28, 0.75), (0.35, 0.0, 0.6), (0.3, 0.28, 0.35), (0.3, 0.0, 0.1), (-0.7, 0.0, 0.75), (0.45, 0.2, -0.1), (0.45, -0.2, -0.1),
                             (-0.7, 0.35, 0.4), (-0.7, -0.35, 0.4), (0.62, 0.3, 0.3), (0.62, -0.08, 0.33), (0.62, -0.35, 0.3), (0.62, 0.3, 0.08), (0.62, -0.08, 0.2), (0.55, 0.0, 0.5), (-1.75, 0.0, 0.4), (0.4, 0.05, -0.2)], 40000)
around = [(math.cos(k * math.pi / 4) * 1.6, math.sin(k * math.pi / 4) * 1.6 + 0.1, z) for k in range(8) for z in (-1.2, 0.2, 1.6)]
orient([(y_.bm, (0, 0, 0))], around, 6000, (0.3, 0.2, 0.15))
for q in (ne, di, ba, pl):                                # flat parts, seen from the seat only
    orient([(q.bm, (0, 0, 0))], [(-6, 0, 0), (-6, 1, 1)], 8000, (0.1, 1.1, 1.1))
orient([(co.bm, (0, 0, 0))], [(-0.5, 0, 0.1), (0.5, 0.0, 0.1)], 4000, (0.02, 0.025, 0.015))
interior = finish(c, "SM_Cessna_Interior", ao=True, cull=True)
glass = finish(g_, "SM_Cessna_InstrumentGlass")
yoke = finish(y_, "SM_Cessna_Yoke", ao=True, floor=0.45)
needle, card, ball, plane, comp = finish(ne, "SM_Gauge_Needle"), finish(di, "SM_Gauge_Disc"), finish(ba, "SM_Gauge_Ball"), finish(pl, "SM_Gauge_Plane"), finish(co, "SM_Gauge_Compass")
old = os.path.join(OUT, "SM_Gauge_Bezel.fbx")
if os.path.exists(old):
    os.remove(old)

# ------------------------------------------------------------------ layout header for the game ---
src = os.path.normpath(os.path.join(HERE, "..", "Source", "SpeedSeatFlight", "CockpitLayout.h"))
KIND = {"dial": 0, "ai": 1, "card": 2, "plane": 3}
lines = ["// Generated by Tools/build_cockpit.py from cockpit_layout.json - do not edit.", "#pragma once", "",
         "struct FCockpitGauge { const TCHAR* Name; float X, Y, Z, R; float Min, Max, A0, A1; int32 Kind; };",
         "// Kind: 0 = needle, 1 = horizon ball, 2 = heading card, 3 = aeroplane of the turn coordinator. X = plane of the dial",
         f"static constexpr float CockpitPanelX = {PX * 100:.2f}f;",
         f"static constexpr float CockpitYokeY = {-YOKE_Y * 100:.2f}f, CockpitYokeYRight = {YOKE_Y * 100:.2f}f, CockpitYokeZ = {YOKE_Z * 100:.2f}f;",
         f"static constexpr float CockpitCompassX = {COMPASS[0] * 100:.2f}f, CockpitCompassY = {-COMPASS[1] * 100:.2f}f, CockpitCompassZ = {COMPASS[2] * 100:.2f}f;",
         "// navigation display: plane, right edges of the two columns of figures, first row, distance of the rows",
         f"static constexpr float CockpitGpsX = {(PX - 0.0060) * 100:.2f}f, CockpitGpsY0 = {-(yl - 0.084) * 100:.2f}f, CockpitGpsY1 = {-(yl - 0.1225) * 100:.2f}f, "
         f"CockpitGpsZ = {(next(r for r in L['radios'] if r['name'] == 'gps')['z1'] - 0.0125) * 100:.2f}f, CockpitGpsRow = 1.08f;",
         "static const FCockpitGauge CockpitGauges[] = {"]
for g in L["gauges"]:
    sc = L["scales"].get(g["name"], {"min": 0, "max": 1, "a0": 0, "a1": 0})
    lines.append(f'\t{{ TEXT("{g["name"]}"), {dial_x(g["r"]) * 100:.2f}f, {-g["y"] * 100:.2f}f, {g["z"] * 100:.2f}f, {g["r"] * 100:.2f}f, '
                 f'{float(sc["min"]):.1f}f, {float(sc["max"]):.1f}f, {float(sc["a0"]):.1f}f, {float(sc["a1"]):.1f}f, {KIND[g["kind"]]} }},')
lines.append("};")
open(src, "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")

# assembled for previews
for g in L["gauges"]:
    o = {"dial": needle, "ai": ball, "card": card, "plane": plane}[g["kind"]].copy()
    bpy.context.collection.objects.link(o)
    o.scale = (g["r"],) * 3
    GX = dial_x(g["r"])
    o.location = (GX - 0.0015 if g["kind"] != "ai" else GX + 0.0005 + 1.06 * g["r"] - 0.0035, g["y"], g["z"])
    s_ = L["scales"].get(g["name"])
    if s_:
        o.rotation_euler = (math.radians(s_["a0"] + 0.45 * (s_["a1"] - s_["a0"])), 0, 0)
for s in (1, -1):
    o = yoke.copy()
    bpy.context.collection.objects.link(o)
    o.location = (PX, s * YOKE_Y, YOKE_Z)
comp.location = COMPASS
for o in (yoke, needle, card, ball, plane):
    o.hide_render = o.hide_viewport = True
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "cockpit.blend"))
print("COCKPIT_DONE")
