"""Builds the radio-controlled buggy (1:10, 42 cm) and exports one FBX per part that moves on its own.

Run:  blender -b -P Tools/build_rccar.py -- [out_dir] [--preview]        (or python with the bpy module)

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on import). Origin = centre of gravity, 7.5 cm above the ground
(FRcCarModel::CarRest). Colour, roughness and metal travel in the vertex colours and the second UV like those of the model plane,
so the car needs no texture and no material of its own (M_MpParts, build_level.py import_rccar).

Parts: Body; Wheel (turns around Y, outer side to the left); Arm (left, from its hinge at the origin out to the wheel);
Shock (1 m along +Z, the game shortens it); Antenna (stands on the origin).
"""
import math
import os
import sys

import bpy
import bmesh      # after bpy, or the module is not there yet
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
dirs = [a for a in argv if not a.startswith("--")]
OUT = dirs[0] if dirs else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "rccar")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

# FRcCarModel
AXLE_X, TRACK_Y, WHEEL_R, HUB_Z, GROUND = 0.150, 0.105, 0.045, -0.030, -0.075
# RcCarRig.cpp: hinge of the arms, upper end of the shocks
HINGE_Y, HINGE_Z = 0.026, -0.034

LOOKS = {
    "Paint": ((0.80, 0.100, 0.008), 0.24, 0), "Flash": ((0.70, 0.68, 0.62), 0.26, 0), "Night": ((0.012, 0.016, 0.026), 0.22, 0), "Glass": ((0.010, 0.014, 0.018), 0.07, 0),
    "Carbon": ((0.020, 0.020, 0.022), 0.42, 0), "Plastic": ((0.030, 0.030, 0.032), 0.60, 0), "Tyre": ((0.026, 0.025, 0.024), 0.90, 0), "Rim": ((0.66, 0.60, 0.10), 0.36, 0),
    "Steel": ((0.58, 0.57, 0.55), 0.28, 1), "Blue": ((0.02, 0.13, 0.55), 0.30, 1), "Spring": ((0.62, 0.60, 0.56), 0.35, 0), "Can": ((0.42, 0.43, 0.46), 0.30, 1),
    "Pack": ((0.02, 0.10, 0.34), 0.40, 0), "WireR": ((0.50, 0.02, 0.012), 0.45, 0), "Lamp": ((0.75, 0.76, 0.72), 0.12, 0), "Tail": ((0.55, 0.008, 0.005), 0.18, 0),
    "Flag": ((0.80, 0.100, 0.008), 0.70, 0), "Whip": ((0.05, 0.05, 0.05), 0.5, 0),
}
MAT = bpy.data.materials.new("M_MpParts")
MAT.use_nodes = True
nt = MAT.node_tree
bsdf = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED")
vc = nt.nodes.new("ShaderNodeVertexColor")
vc.layer_name = "Col"
nt.links.new(vc.outputs[0], bsdf.inputs["Base Color"])
um, sep = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeSeparateXYZ")
um.uv_map = "Surface"
nt.links.new(um.outputs[0], sep.inputs[0])
nt.links.new(sep.outputs[0], bsdf.inputs["Roughness"])
nt.links.new(sep.outputs[1], bsdf.inputs["Metallic"])


def obj(name, bm, look, sharp=38):
    """look: a name from LOOKS or a function (centre of a face, its normal) -> name"""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    me.set_sharp_from_angle(angle=math.radians(sharp))
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    uv, sf = me.uv_layers.new(name="UVMap"), me.uv_layers.new(name="Surface")
    me.materials.append(MAT)
    for p in me.polygons:
        c, rough, metal = LOOKS[look(p.center, p.normal) if callable(look) else look]
        for li in p.loop_indices:
            q = me.vertices[me.loops[li].vertex_index].co
            col.data[li].color = (*c, 1)
            sf.data[li].uv = (rough, metal)
            uv.data[li].uv = (q.x * 20 + .5, q.y * 20 + .5)
    return o


def loft(rings, cap=True, close=True):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    for a, b in zip(vs, vs[1:]):
        for i in range(len(a) if close else len(a) - 1):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap:
        bm.faces.new(vs[0])
        bm.faces.new(vs[-1])
    return bm


def tube(pts, r, look, n=10):
    pts = [Vector(p) for p in pts]
    rings = []
    for i, p in enumerate(pts):
        q = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized().to_track_quat("Z", "Y").to_matrix()
        rr = r[i] if isinstance(r, (list, tuple)) else r
        rings.append([p + q @ Vector((rr * math.cos(2 * math.pi * k / n), rr * math.sin(2 * math.pi * k / n), 0)) for k in range(n)])
    return obj("t", loft(rings), look)


def box(c, size, look, bevel=0.2, turn=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.transform(Matrix.Translation(c) @ (turn.to_4x4() if turn else Matrix()) @ Matrix.Diagonal((*size, 1)))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(size) * bevel, segments=2, affect="EDGES", profile=0.6)
    return obj("b", bm, look)


def plate(outline, th, look, place):
    """flat plate: outline (u, v) in the plane, thickness along w; place(u, v, w) -> point"""
    n = len(outline)
    bm = bmesh.new()
    a, b = [bm.verts.new(place(u, v, -th / 2)) for u, v in outline], [bm.verts.new(place(u, v, th / 2)) for u, v in outline]
    bm.faces.new(a)
    bm.faces.new(b)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=th * 0.18, segments=1, affect="EDGES")
    return obj("p", bm, look, 30)


def lathe(profile, look, n=40, y0=0.0, cap=True):
    """profile: (y, r) around the Y axis"""
    return obj("l", loft([[Vector((r * math.cos(2 * math.pi * k / n), y0 + y, r * math.sin(2 * math.pi * k / n))) for k in range(n)] for y, r in profile], cap=cap), look)


def text(s, size, look, place, th=0.0004):
    c = bpy.data.curves.new("txt", "FONT")
    c.body, c.size, c.align_x, c.align_y, c.extrude, c.resolution_u, c.offset = s, size, "CENTER", "CENTER", th, 3, size * 0.012
    o = bpy.data.objects.new("txt", c)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.update()
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    bpy.data.objects.remove(o, do_unlink=True)
    bm.transform(place)
    return obj("txt", bm, look)


def mirrored(o):
    """a copy on the other side"""
    q = o.copy()
    q.data = o.data.copy()
    bpy.context.collection.objects.link(q)
    q.data.transform(Matrix.Diagonal((1, -1, 1, 1)))
    q.data.flip_normals()
    return q


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    objs[0].name = objs[0].data.name = name
    return objs[0]


def smooth(keys, x):
    """value of the curve through (x, value...) at x"""
    ks = sorted(keys)
    if x <= ks[0][0]:
        return ks[0][1:]
    for a, b in zip(ks, ks[1:]):
        if x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            t = t * t * (3 - 2 * t)
            return tuple(p + (q - p) * t for p, q in zip(a[1:], b[1:]))
    return ks[-1][1:]


# ------------------------------------------------------------------ body shell
# x: half width at the sill, half width at the shoulder, height of the sill, of the shoulder, of the roof, half width of the roof
SHELL = [(-0.125, 0.030, 0.026, -0.020, 0.004, 0.012, 0.012), (-0.085, 0.052, 0.040, -0.030, 0.012, 0.034, 0.018), (-0.045, 0.062, 0.046, -0.034, 0.012, 0.052, 0.024),
         (-0.005, 0.064, 0.047, -0.034, 0.008, 0.055, 0.026), (0.030, 0.058, 0.043, -0.034, 0.002, 0.044, 0.023), (0.070, 0.042, 0.034, -0.032, -0.006, 0.010, 0.020),
         (0.120, 0.030, 0.025, -0.030, -0.012, -0.001, 0.015), (0.170, 0.022, 0.018, -0.030, -0.020, -0.013, 0.011), (0.196, 0.014, 0.011, -0.029, -0.024, -0.020, 0.007)]


def shell_ring(x, out=0.0):
    ws, wm, zs, zm, zt, wt = smooth(SHELL, x)
    half = [(ws, zs), (ws * 1.02, zs + 0.35 * (zm - zs)), (ws * 0.97, zs + 0.7 * (zm - zs)), (wm * 1.04, zm - 0.001), (wm, zm + 0.02 * (zt - zm)),
            (wm * 0.62 + wt * 0.38, zm + 0.34 * (zt - zm)), (wm * 0.30 + wt * 0.70, zm + 0.68 * (zt - zm)), (wt * 1.05, zm + 0.92 * (zt - zm)), (wt * 0.72, zt - 0.0002), (wt * 0.35, zt + 0.0008)]
    pts = [(y + out, z + out) for y, z in half]
    return [Vector((x, y, z)) for y, z in pts] + [Vector((x, 0, zt + 0.0011 + out))] + [Vector((x, -y, z)) for y, z in reversed(pts)]


def shell_look(c, n):
    x, y, z = c
    ws, wm, zs, zm, zt, wt = smooth(SHELL, x)
    cabin = -0.072 < x < 0.060 and zt - zm > 0.018
    if cabin:
        k = (z - zm) / max(zt - zm, 1e-4)
        if x > 0.029 and abs(y) < wt * 1.1 and k > 0.12:
            return "Glass"                                              # windscreen
        if 0.06 < k < 0.80 and abs(y) > wt * 0.8 and not -0.018 < x < -0.010 and -0.062 < x < 0.026:
            return "Glass"                                              # side windows with a post between them
    if abs(y) < 0.0068 and (x > 0.062 or x < 0.029):
        return "Night" if abs(y) < 0.0034 else "Flash"                  # stripe over nose, roof and tail
    # dark sill, a light band above it: between the points of the ring at 0.35 and 0.70
    k = (z - zs) / max(zm - zs, 1e-4)
    if k < 0.35:
        return "Night"
    if k < 0.70 and abs(y) > wm * 0.9:
        return "Flash"
    return "Paint"


xs = []
x = -0.125
while x < 0.1961:
    xs.append(x)
    x += 0.0040
for edge in (-0.018, -0.010, 0.026, 0.029, 0.060, -0.062, -0.072):      # the edges of the windows are edges of the mesh
    i = min(range(1, len(xs) - 1), key=lambda k: abs(xs[k] - edge))
    xs[i] = edge


def dense(ring):
    r = []
    for a, b in zip(ring, ring[1:]):
        r += [a, a.lerp(b, 0.5)]
    r.append(ring[-1])
    return r


def cut(ring):
    """points at the borders of the stripe"""
    y = [0.0068, 0.0034, -0.0034, -0.0068]
    r = []
    for a, b in zip(ring, ring[1:]):
        r.append(a)
        r += [a.lerp(b, (a.y - q) / (a.y - b.y)) for q in y if a.y - 1e-6 > q > b.y + 1e-6]
    r.append(ring[-1])
    return r


def sized(ring, n):
    """the same number of points everywhere: those next to the stripe are taken first"""
    while len(ring) > n:
        i = min(range(1, len(ring) - 1), key=lambda k: (ring[k] - ring[k - 1]).length + (0 if min(abs(abs(ring[k].y) - q) for q in (0.0034, 0.0068)) > 1e-5 else 1))
        ring = ring[:i] + ring[i + 1:]
    return ring


rings = [cut(dense(shell_ring(x))) for x in xs]
N = min(len(r) for r in rings)
rings = [sized(r, N) for r in rings]
body = [obj("shell", loft(rings, close=False), shell_look, 32)]
sld = body[0].modifiers.new("s", "SOLIDIFY")
sld.thickness, sld.offset = 0.0012, 1.0
bpy.context.view_layer.objects.active = body[0]
bpy.ops.object.modifier_apply(modifier="s")

# ------------------------------------------------------------------ chassis
xz = lambda y: (lambda u, v, w: Vector((u, y + w, v)))      # noqa: E731
flat = lambda z: (lambda u, v, w: Vector((u, v, z + w)))      # noqa: E731
across = lambda x, lean=0.0: (lambda u, v, w: Vector((x + w + lean * (v - 0.0), u, v)))      # noqa: E731
half = [(0.135, 0.018), (0.110, 0.036), (0.060, 0.058), (-0.090, 0.058), (-0.120, 0.034), (-0.165, 0.026)]
body.append(plate(half + [(u, -v) for u, v in reversed(half)], 0.0035, "Carbon", flat(-0.0390)))
body.append(plate([(0.132, 0.020), (0.215, 0.020), (0.215, -0.020), (0.132, -0.020)], 0.0035, "Carbon", lambda u, v, w: Vector((u, v, -0.0390 + (u - 0.132) * 0.16 + w))))
# bumper of foam-soft plastic
body.append(plate([(0.205, 0.052), (0.232, 0.040), (0.238, 0.016), (0.238, -0.016), (0.232, -0.040), (0.205, -0.052), (0.198, -0.020), (0.198, 0.020)], 0.011, "Plastic", flat(-0.0230)))
for s in (1, -1):
    body.append(tube([(0.235, s * 0.030, -0.020), (0.236, s * 0.022, -0.004), (0.236, 0, 0.000)], 0.0022, "Plastic", 8))
    body.append(tube([(-0.165, s * 0.020, -0.036), (-0.205, s * 0.030, -0.030), (-0.214, s * 0.030, -0.012), (-0.212, 0, -0.008)], 0.0026, "Plastic", 8))
# gear boxes, shock towers of carbon
body += [box((0.150, 0, -0.024), (0.044, 0.034, 0.030), "Plastic"), box((-0.150, 0, -0.022), (0.050, 0.038, 0.034), "Plastic")]
tower = [(0.012, -0.018), (0.020, 0.006), (0.047, 0.030), (0.050, 0.037), (0.044, 0.039), (0.022, 0.022), (0.0, 0.017)]
full = tower + [(-u, v) for u, v in reversed(tower[:-1])]
body += [plate(full, 0.0035, "Carbon", across(0.166)), plate([(u * 1.04, v + 0.004) for u, v in full], 0.0035, "Carbon", across(-0.166))]
for sx in (1, -1):
    for s in (1, -1):
        body.append(tube([(sx * 0.158, s * 0.046, 0.034), (sx * 0.172, s * 0.046, 0.034)], 0.0024, "Steel", 8))
        # inner hinge pin of the arms
        body.append(tube([(sx * 0.150 - 0.026, s * HINGE_Y, HINGE_Z), (sx * 0.150 + 0.026, s * HINGE_Y, HINGE_Z)], 0.0022, "Steel", 8))
        body.append(box((sx * 0.150, s * 0.021, HINGE_Z), (0.058, 0.010, 0.009), "Plastic"))
# what one sees from behind, low: motor with its cooling ring, spur gear, battery, speed controller, cables
can = lathe([(-0.026, 0.0165), (-0.025, 0.0180), (0.022, 0.0180), (0.024, 0.0165)], "Can", 28)
ring = [lathe([(y, 0.0188), (y + 0.0022, 0.0188)], "Blue", 28) for y in (-0.016, -0.010, -0.004, 0.002, 0.008)]
bell = lathe([(-0.0305, 0.012), (-0.030, 0.0172), (-0.0255, 0.0175)], "Blue", 28)
motor = join([can, bell] + ring, "motor")
motor.data.transform(Matrix.Translation((-0.136, -0.004, 0.010)))
body.append(motor)
gear = lathe([(0.0, 0.021), (0.004, 0.021)], "Flash", 36)
gear.data.transform(Matrix.Translation((-0.150, 0.026, 0.004)))
body.append(gear)
body += [box((-0.020, 0.030, -0.022), (0.130, 0.040, 0.026), "Pack"), box((-0.030, -0.030, -0.024), (0.040, 0.034, 0.022), "Plastic"), box((0.030, -0.028, -0.024), (0.036, 0.024, 0.024), "Plastic")]
body.append(tube([(-0.050, -0.028, -0.014), (-0.080, -0.032, 0.002), (-0.108, -0.026, 0.010), (-0.122, -0.020, 0.012)], 0.0019, "WireR", 8))
body.append(tube([(-0.050, -0.022, -0.014), (-0.082, -0.022, 0.006), (-0.110, -0.016, 0.016), (-0.122, -0.012, 0.014)], 0.0019, "Plastic", 8))
# wing: a cambered blade with two steps, end plates, the name on it
WX, WZ, WS = -0.178, 0.062, 0.092
prof = [(0.040, 0.000), (0.034, 0.0032), (0.012, 0.0030), (-0.010, 0.0060), (-0.030, 0.0145), (-0.0305, 0.0128), (-0.010, 0.0040), (0.012, 0.0008), (0.034, 0.0002)]
wing = obj("wing", loft([[Vector((WX + a, y, WZ + b)) for a, b in prof] for y in [WS * k / 8 for k in range(-8, 9)]]),
           lambda c, n: "Night" if abs(c.y) > WS * 0.75 else "Paint" if abs(c.y) > WS * 0.62 else "Flash", 30)
body.append(wing)
for s in (1, -1):
    body.append(plate([(0.046, -0.012), (0.044, 0.008), (0.014, 0.012), (-0.030, 0.024), (-0.036, 0.022), (-0.036, -0.006), (0.0, -0.014)], 0.0022, "Paint", lambda u, v, w, s=s: Vector((WX + u, s * (WS + 0.001) + w, WZ + v))))
    body.append(plate([(-0.152, 0.010), (-0.170, 0.010), (-0.196, 0.066), (-0.172, 0.064)], 0.0032, "Carbon", xz(s * 0.017)))
    # wing buttons
    body.append(tube([(WX - 0.012, s * 0.017, WZ + 0.004), (WX - 0.012, s * 0.017, WZ + 0.0095)], [0.0055, 0.0045], "Blue", 14))
# on the flat front half: the camera behind the car looks down on it at 20 degrees, so the letters are twice as long
body.append(text("SPEEDSEAT", 0.0165, "Night", Matrix.Translation((WX + 0.0225, 0, WZ + 0.0034)) @ Matrix.Rotation(-math.pi / 2, 4, "Z") @ Matrix.Diagonal((1.15, 1.7, 1, 1))))
for s in (1, -1):
    # number on the doors, lamps, tail lights
    body.append(tube([(0.050, s * 0.0505, -0.014), (0.050, s * 0.0530, -0.014)], 0.0095, "Flash", 24))
    body.append(text("7", 0.017, "Night", Matrix.Translation((0.050, s * 0.0531, -0.0138)) @ Matrix.Rotation(math.pi if s > 0 else 0, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")))
    body.append(tube([(0.150, s * 0.0195, -0.016), (0.1815, s * 0.0165, -0.0195)], [0.0062, 0.0058], "Night", 16))
    body.append(tube([(0.1810, s * 0.0165, -0.0195), (0.1832, s * 0.0164, -0.0197)], [0.0050, 0.0040], "Lamp", 16))
    body.append(box((-0.1265, s * 0.0170, -0.002), (0.005, 0.011, 0.006), "Tail", 0.3))
body.append(tube([(-0.052, 0.034, 0.010), (-0.052, 0.034, 0.022)], [0.0040, 0.0028], "Plastic", 12))      # foot of the antenna
body = join(body, "Body")

# ------------------------------------------------------------------ wheel, outer side to the left (+Y)
W = 0.018
tyre = lathe([(-W * 0.86, 0.0275), (-W * 0.98, 0.0330), (-W * 0.96, 0.0385), (-W * 0.70, 0.0415), (0, 0.0425), (W * 0.70, 0.0415), (W * 0.96, 0.0385), (W * 0.98, 0.0330), (W * 0.86, 0.0275)], "Tyre", 48, cap=False)
wheel = [tyre]
studs = bmesh.new()
for row, (y, r, off) in enumerate(((-0.0140, 0.0405, 0.0), (-0.0070, 0.0422, 0.5), (0.0, 0.0425, 0.0), (0.0070, 0.0422, 0.5), (0.0140, 0.0405, 0.0))):
    for k in range(30):
        a = 2 * math.pi * (k + off) / 30
        m = Matrix.Rotation(-a, 4, "Y") @ Matrix.Translation((r + 0.0008, y, 0)) @ Matrix.Diagonal((0.0042, 0.0040, 0.0042, 1))
        n0 = len(studs.verts)
        bmesh.ops.create_cube(studs, size=1.0, matrix=m)
        studs.verts.ensure_lookup_table()
        mid = sum((v.co for v in studs.verts[n0:]), Vector()) / 8
        for v in studs.verts[n0:]:      # narrower at the tip
            if math.hypot(v.co.x, v.co.z) > math.hypot(mid.x, mid.z):
                v.co = v.co.lerp(mid, 0.28) + Vector((v.co.x, 0, v.co.z)).normalized() * 0.0006
wheel.append(obj("studs", studs, "Tyre", 20))
wheel.append(lathe([(-W * 0.90, 0.0272), (-W * 0.86, 0.0284), (W * 0.86, 0.0284), (W * 0.92, 0.0272), (W * 0.80, 0.0258), (W * 0.25, 0.0245), (W * 0.10, 0.0200), (W * 0.22, 0.0110), (W * 0.30, 0.0085), (-W * 0.20, 0.0085), (-W * 0.2, 0.0230)], "Rim", 48))
for k in range(6):      # ribs of the dish and the dark holes between them
    a = 2 * math.pi * k / 6
    q = Matrix.Rotation(-a, 4, "Y")
    rib = box((0.0165, W * 0.26, 0), (0.0150, 0.0050, 0.0042), "Rim", 0.25)
    rib.data.transform(q)
    hole = tube([(0.0165, W * 0.12, 0), (0.0165, W * 0.12 + 0.0022, 0)], 0.0032, "Carbon", 14)
    hole.data.transform(Matrix.Rotation(-a - math.pi / 6, 4, "Y"))
    wheel += [rib, hole]
wheel.append(tube([(0, W * 0.2, 0), (0, W * 0.58, 0)], [0.0058, 0.0050], "Blue", 6))
wheel.append(tube([(0, W * 0.5, 0), (0, W * 0.80, 0)], 0.0020, "Steel", 10))
wheel = join(wheel, "Wheel")
wheel.location = (0.35, 0, 0)

# ------------------------------------------------------------------ left arm from its hinge to the wheel, 1 cm of it inside the rim
L = TRACK_Y - HINGE_Y
arm = [plate([(0.024, 0.0), (0.026, 0.006), (0.012, L - 0.020), (0.010, L - 0.008), (-0.010, L - 0.008), (-0.012, L - 0.020), (-0.026, 0.006), (-0.024, 0.0), (-0.012, 0.004), (-0.004, L * 0.55), (0.004, L * 0.55), (0.012, 0.004)], 0.0062, "Plastic", flat(0.0))]
arm.append(box((0, L - 0.013, 0.003), (0.016, 0.012, 0.026), "Plastic"))
arm.append(tube([(0, 0.004, 0.006), (0, L - 0.004, 0.006)], 0.0026, "Steel", 10))                       # drive shaft
arm.append(tube([(0.013, 0.000, 0.017), (0.011, L - 0.014, 0.013)], 0.0016, "Blue", 8))                    # turnbuckle
arm.append(tube([(-0.002, L * 0.60, 0.003), (0.016, L * 0.60, 0.003)], 0.0022, "Steel", 8))
arm = join(arm, "Arm")
arm.location = (0.35, 0.15, 0)

# ------------------------------------------------------------------ shock, one metre long: the game scales it to 6 cm (x and y stay)
sh = [tube([(0, 0, 0.02), (0, 0, 0.52)], 0.0022, "Steel", 10), tube([(0, 0, 0.46), (0, 0, 0.94)], 0.0058, "Blue", 16), tube([(0, 0, 0.92), (0, 0, 1.0)], 0.0042, "Plastic", 12), tube([(0, 0, 0.0), (0, 0, 0.10)], 0.0040, "Plastic", 12),
      tube([(0, 0, 0.09), (0, 0, 0.115)], 0.0078, "Plastic", 16), tube([(0, 0, 0.80), (0, 0, 0.83)], 0.0080, "Blue", 16)]
turns, per = 7, 12
sh.append(tube([(0.0074 * math.cos(2 * math.pi * k / per), 0.0074 * math.sin(2 * math.pi * k / per), 0.115 + 0.685 * k / (turns * per)) for k in range(turns * per + 1)], 0.0011, "Spring", 6))
# along z the wire is squeezed to a sixteenth: thicker there, so that it is round in the end
shock = join(sh, "Shock")
shock.location = (0.35, -0.15, 0)

# ------------------------------------------------------------------ antenna with a small flag
H = 0.17
an = [tube([(0, 0, 0), (0, 0, H * 0.5), (0, 0, H)], [0.0013, 0.0011, 0.0009], "Whip", 8), tube([(0, 0, H - 0.001), (0, 0, H + 0.003)], 0.0022, "Flash", 10)]
an.append(plate([(-0.001, H - 0.004), (-0.036, H - 0.013), (-0.001, H - 0.024)], 0.0007, "Flag", xz(0)))
ant = join(an, "Antenna")
ant.location = (0.35, -0.30, 0)

PARTS = [body, wheel, arm, shock, ant]
bpy.context.view_layer.update()
for o in PARTS:
    lo, hi = [min(v.co[i] for v in o.data.vertices) for i in range(3)], [max(v.co[i] for v in o.data.vertices) for i in range(3)]
    print("PART %-8s %6d triangles, cm x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % (o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), *[100 * v for i in range(3) for v in (lo[i], hi[i])]))


def bake(ob):
    """occlusion into the vertex colours"""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 48
    sc.render.bake.target = "VERTEX_COLORS"
    sc.world = sc.world or bpy.data.worlds.new("W")
    sc.world.light_settings.distance = 0.03
    me = ob.data
    me.color_attributes.new("AO", "FLOAT_COLOR", "CORNER")
    me.color_attributes.active_color = me.color_attributes["AO"]
    me.color_attributes.render_color_index = me.color_attributes.find("AO")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type="AO")
    col, a = me.color_attributes["Col"], me.color_attributes["AO"]
    for i in range(len(me.loops)):
        k = min(1.0, .22 + .90 * a.data[i].color[0])
        q = col.data[i].color
        col.data[i].color = (q[0] * k, q[1] * k, q[2] * k, 1)
    me.color_attributes.remove(me.color_attributes["AO"])
    me.color_attributes.active_color = me.color_attributes["Col"]


if "--noao" not in argv:
    for o in (body, wheel, arm):
        bake(o)
for o in PARTS:
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    loc = o.location.copy()
    o.location = (0, 0, 0)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_RcCar_{o.name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                             apply_unit_scale=True, global_scale=1.0, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR")
    o.location = loc

if "--preview" in argv:
    # put together as RcCarRig.cpp does it
    def place(o, m):
        q = o.copy()
        bpy.context.collection.objects.link(q)
        q.matrix_world = m
    for sx in (1, -1):
        for s in (1, -1):
            side = Matrix.Rotation(0 if s > 0 else math.pi, 4, "Z")
            hub, hinge = Vector((sx * AXLE_X, s * TRACK_Y, HUB_Z)), Vector((sx * AXLE_X, s * HINGE_Y, HINGE_Z))
            place(wheel, Matrix.Translation(hub) @ (Matrix.Rotation(math.radians(-18), 4, "Z") if sx > 0 else Matrix()) @ side)
            place(arm, Matrix.Translation(hinge) @ side @ Matrix.Rotation(math.asin((HUB_Z - HINGE_Z) / L), 4, "X"))
            top, foot = Vector((sx * 0.170, s * 0.046, 0.034)), Vector((sx * 0.162, s * (HINGE_Y + L * 0.60), HINGE_Z + 0.004))
            d = top - foot
            place(shock, Matrix.Translation(foot) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Diagonal((1, 1, d.length, 1)))
    place(ant, Matrix.Translation((-0.052, 0.034, 0.020)) @ Matrix.Rotation(-0.22, 4, "Y"))
    for o in (wheel, arm, shock, ant):
        o.hide_render = True
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    w = bpy.data.worlds.new("Sky")
    w.use_nodes = True
    next(q for q in w.node_tree.nodes if q.type == "BACKGROUND").inputs[0].default_value = (0.42, 0.58, 0.82, 1)
    sc.world = w
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 4
    sun.rotation_euler = (0.7, 0.2, -0.4)
    sc.collection.objects.link(sun)
    me = bpy.data.meshes.new("G")
    me.from_pydata([(-3, -3, GROUND), (3, -3, GROUND), (3, 3, GROUND), (-3, 3, GROUND)], [], [(0, 1, 2, 3)])
    g = bpy.data.objects.new("G", me)
    gm = bpy.data.materials.new("Ground")
    gm.use_nodes = True
    next(q for q in gm.node_tree.nodes if q.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.22, 0.19, 0.15, 1)
    me.materials.append(gm)
    sc.collection.objects.link(g)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    cam.data.clip_start = 0.01
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = 900, 560
    only = os.environ.get("VIEWS", "front,chase,side,onboard").split(",")
    for v, pos, tgt, lens in (("front", (0.52, -0.42, 0.20), (0.0, 0, -0.01), 50), ("chase", (-0.62, 0.10, 0.30), (0.0, 0, 0.0), 50), ("side", (0.0, -0.75, 0.05), (0, 0, 0.01), 48), ("onboard", (-0.045, 0, 0.105), (0.95, 0, -0.10), 18)):
        if v not in only:
            continue
        cam.location = pos
        cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.filepath = os.path.join(OUT, f"preview_{v}.png")
        bpy.ops.render.render(write_still=True)
print("RCCAR_DONE", OUT)
