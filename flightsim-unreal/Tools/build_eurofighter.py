"""Builds the Eurofighter in Blender and exports one FBX per moving part (like build_cessna.py).

Run:  python Tools/make_eurofighter_livery.py
      blender -b -P Tools/build_eurofighter.py -- [out_dir] [--render-only]

Units: metres. Axes: +X forward, +Y left, +Z up (Unreal flips Y on import). Origin = centre of gravity.
All proportions are read off the public-domain three-view by Inductiveload (Wikimedia Commons): the tables below are in
its pixels (side view: px, py; plan: half widths), S converts to metres (length 15.9 m, span 10.95 m).
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
dirs = [a for a in argv if not a.startswith("--")]
OUT = dirs[0] if dirs else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "eurofighter")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

S = 0.0157
CX, CZ = 1452, 250
GROUND_MAIN = 390      # side-view py of the ground under the main wheels


def sx(px): return (CX - px) * S
def tx(px): return (CX + 10 - px) * S      # the plan view is drawn 10 px further right
def sz(py): return (CZ - py) * S
def h(px): return px * S


# ------------------------------------------------------------------ materials ---
MATS = {}


def mat(name, color, rough=0.4, metal=0.0, alpha=1.0, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = alpha
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        m.surface_render_method = "BLENDED"
    MATS[name] = m
    return m


M_LIVERY = mat("M_EfLivery", (0.24, 0.27, 0.29), 0.5)
_liv = os.path.join(OUT, "T_Eurofighter_Livery.png")
if os.path.exists(_liv):
    nt = M_LIVERY.node_tree
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(_liv)
    nt.links.new(t.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
M_DARK = mat("M_EfDark", (0.012, 0.012, 0.014), 0.8)
M_STEEL = mat("M_EfSteel", (0.42, 0.40, 0.38), 0.38, 1.0)
M_NOZZLE = mat("M_EfNozzle", (0.085, 0.08, 0.078), 0.45, 0.8)
M_GLASS = mat("M_EfGlass", (0.05, 0.05, 0.045), 0.04, 0.0, 0.32)
M_FRAME = mat("M_EfFrame", (0.10, 0.11, 0.12), 0.5)
M_TIRE = mat("M_EfTire", (0.025, 0.025, 0.025), 0.85)
M_GEAR = mat("M_EfGear", (0.72, 0.73, 0.72), 0.4)
M_SEAT = mat("M_EfSeat", (0.05, 0.055, 0.05), 0.8)
M_SUIT = mat("M_EfSuit", (0.10, 0.12, 0.07), 0.9)
M_HELMET = mat("M_EfHelmet", (0.45, 0.46, 0.46), 0.3)
M_GLOW = mat("M_EfGlow", (1.0, 0.38, 0.08), 0.5, emit=2.0)
M_RED = mat("M_EfNavRed", (0.9, 0.04, 0.03), 0.2)
M_GREEN = mat("M_EfNavGreen", (0.04, 0.85, 0.2), 0.2)
M_WHITE = mat("M_EfNavWhite", (0.9, 0.9, 0.86), 0.2)
M_CPIT = mat("M_EfCockpit", (0.045, 0.048, 0.05), 0.75)
M_HUD = mat("M_EfHudGlass", (0.25, 0.4, 0.3), 0.03, 0.0, 0.10)
M_GRIP = mat("M_EfGrip", (0.02, 0.02, 0.022), 0.6)
M_YEL = mat("M_EfYellow", (0.75, 0.55, 0.05), 0.5)


def tex_mat(name, file, emit):
    m = mat(name, (0.1, 0.1, 0.1), 0.35)
    f = os.path.join(OUT, file)
    if os.path.exists(f):
        nt = m.node_tree
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(f)
        b = nt.nodes["Principled BSDF"]
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        if emit:
            nt.links.new(t.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = emit
    return m


M_MFD = {k: tex_mat("M_EfMfd" + k, f"T_Ef_Mfd{k}.png", 1.2) for k in "LCR"}
M_PANEL = tex_mat("M_EfPanel", "T_Ef_Panel.png", 0.0)

# ------------------------------------------------------------------ helpers ---
X0, X1 = -7.2, 9.3
VIEWS = {"top": (0.00, 0.36, -5.7, 5.7), "bot": (0.36, 0.62, -5.7, 5.7),
         "left": (0.62, 0.81, -1.6, 3.6), "right": (0.81, 1.00, -1.6, 3.6)}


def project_uv(bm):
    """Planar atlas UVs: each face goes to the view it looks at (make_eurofighter_livery.py draws the same layout)."""
    bm.normal_update()
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        if abs(n.y) > 0.62:
            v = "left" if n.y > 0 else "right"
        else:
            v = "top" if n.z >= 0 else "bot"
        r0, r1, lo, hi = VIEWS[v]
        for l in f.loops:
            c = l.vert.co
            q = c.z if v in ("left", "right") else c.y
            l[uv].uv = ((c.x - X0) / (X1 - X0), 1 - (r0 + (hi - q) / (hi - lo) * (r1 - r0)))


def new_obj(name, bm, mats, sharp=40, recalc=True):
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    project_uv(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(sharp))
    return ob


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    objs[0].name = name
    objs[0].data.name = name
    return objs[0]


def catmull(rows, step):
    out = []
    n = len(rows)
    for i in range(n - 1):
        p = [rows[max(i - 1, 0)], rows[i], rows[i + 1], rows[min(i + 2, n - 1)]]
        cnt = max(1, round(abs(p[2][0] - p[1][0]) / step))
        dx = p[2][0] - p[1][0]
        for k in range(cnt):
            t = k / cnt
            row = [p[1][0] + dx * t]
            for j in range(1, len(rows[0])):
                # non-uniform tangents: the tables are unevenly spaced
                m1 = (p[2][j] - p[0][j]) / (p[2][0] - p[0][0]) * dx
                m2 = (p[3][j] - p[1][j]) / (p[3][0] - p[1][0]) * dx
                a, b = p[1][j], p[2][j]
                row.append((2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * m1 + (-2 * t**3 + 3 * t**2) * b + (t**3 - t**2) * m2)
            out.append(row)
    out.append(list(rows[-1]))
    return out


def ring2(n, w, top, mid, bot, eu, el, y0=0.0):
    """Closed section: half width w, upper half (mid..top) exponent eu, lower half (mid..bot) exponent el. Metres."""
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        e = eu if s >= 0 else el
        y = w * math.copysign(abs(c) ** (2 / e), c)
        z = mid + (top - mid if s >= 0 else mid - bot) * math.copysign(abs(s) ** (2 / e), s)
        pts.append((y + y0, z))
    return pts


def loft(rings, cap0=True, cap1=True, mat_fn=None):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    for k, (a, b) in enumerate(zip(vs, vs[1:])):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            if mat_fn:
                f.material_index = mat_fn(k, i, f.calc_center_median())
    if cap0:
        bm.faces.new(vs[0])
    if cap1:
        bm.faces.new(vs[-1])
    return bm


def box(name, c, size, m, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    M = Matrix.Translation(c) @ (rot.to_4x4() if rot else Matrix.Identity(4)) @ Matrix.Diagonal((*size, 1))
    bm.transform(M)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(size) * 0.18, segments=2, affect="EDGES", profile=0.6)
    return new_obj(name, bm, [m])


def tube(name, a, b, r0, m, r1=None, n=16):
    a, b = Vector(a), Vector(b)
    q = (b - a).to_track_quat("Z", "Y").to_matrix()
    r1 = r0 if r1 is None else r1
    rings = []
    for p, r in ((a, r0), (b, r1)):
        rings.append([p + q @ Vector((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), 0)) for i in range(n)])
    return new_obj(name, loft(rings), [m])


def revolve(name, prof, m, n=32, y0=0.0, z0=0.0, closed=True, mat_fn=None):
    """prof: (x, r) along the x axis."""
    rings = [[(x, y0 + r * math.cos(2 * math.pi * i / n), z0 + r * math.sin(2 * math.pi * i / n)) for i in range(n)] for x, r in prof]
    return new_obj(name, loft(rings, closed, closed, mat_fn), m if isinstance(m, list) else [m], sharp=35)


def wheel(name, c, r, w):
    prof = [(-0.5, 0.55), (-0.5, 0.82), (-0.42, 0.95), (-0.2, 1.0), (0.2, 1.0), (0.42, 0.95), (0.5, 0.82), (0.5, 0.55)]
    n = 28
    rings = [[(c[0] + r * f * math.cos(2 * math.pi * i / n), c[1] + a * w, c[2] + r * f * math.sin(2 * math.pi * i / n)) for i in range(n)] for a, f in prof]
    tyre = new_obj(name, loft(rings), [M_TIRE])
    return join([tyre, tube(name + "Hub", (c[0], c[1] - w * 0.52, c[2]), (c[0], c[1] + w * 0.52, c[2]), r * 0.5, M_GEAR, n=20)], name)


def section(t, n=14):
    """Thin symmetric profile, x 0..1 from the leading edge; (x, half thickness)."""
    out = []
    for i in range(n + 1):
        x = 0.5 * (1 - math.cos(math.pi * i / n))
        y = 5 * t * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x * x + 0.2843 * x**3 - 0.1036 * x**4)
        out.append((x, y))
    return out


def panel(name, stations, f0, f1, up, m, t=0.045, n=12, span=1):
    """Lifting surface between two chord fractions (each may differ per station).
    stations: (le Vector, te Vector, frac_from, frac_to, thickness); up: thickness direction."""
    up = Vector(up).normalized()
    rings = []
    for (le0, te0, a0, b0, t0), (le1, te1, a1, b1, t1) in zip(stations, stations[1:]):
        for k in range(span + 1):
            q = k / span
            if rings and k == 0:
                continue
            le, te = le0.lerp(le1, q), te0.lerp(te1, q)
            a, b, th = a0 + (a1 - a0) * q, b0 + (b1 - b0) * q, t0 + (t1 - t0) * q
            ch = (te - le).length
            pts = []
            fr = [a + (b - a) * 0.5 * (1 - math.cos(math.pi * i / n)) for i in range(n + 1)]

            def half(x):
                return max(5 * th * (0.2969 * math.sqrt(x) - 0.1260 * x - 0.3516 * x * x + 0.2843 * x**3 - 0.1036 * x**4), 0.0012)
            for x in fr:
                pts.append(le.lerp(te, x) + up * half(x) * ch)
            for x in reversed(fr):
                pts.append(le.lerp(te, x) - up * half(x) * ch)
            rings.append(pts)
    return new_obj(name, loft(rings), [m], sharp=30)


parts = {}
air = []

# ------------------------------------------------------------------ fuselage ---
# px, half width, top py, widest py, bottom py
FUS = [
    (870, 0.4, 261.4, 262, 262.6), (878, 4.6, 257, 262, 265), (900, 11.5, 248.5, 260, 269), (940, 20, 234, 256, 274.5),
    (975, 25.5, 224.5, 253, 278), (1006, 29, 218, 250, 279.5), (1060, 35.5, 213.5, 247, 280), (1130, 43, 208, 246, 279),
    (1200, 49, 203, 247, 282), (1265, 54, 200, 249, 288), (1320, 57, 203, 251, 292), (1400, 61, 207, 254, 296),
    (1500, 65, 212, 257, 299), (1565, 67.5, 216, 260, 301), (1650, 67, 220, 263, 302), (1718, 64, 226, 265, 300), (1762, 58, 236, 266, 294),
]
CAN = [  # canopy: px, half width, base py, top py
    (1006, 3, 218.5, 217), (1020, 15, 217.5, 210), (1045, 24, 216, 198.5), (1085, 31, 213, 180), (1096, 31.8, 212, 175.8), (1120, 33, 210.5, 168), (1150, 33.2, 208, 165),
    (1185, 32, 205, 168), (1220, 28, 202, 174.8), (1250, 20, 199, 182.5), (1267, 11, 197, 187),
]
N_F = 56
rows = catmull(FUS, 11)


def eu_at(px):
    """Upper shoulder: round nose, squarer beside the cockpit, round again over the engines."""
    k = min(max((px - 960) / 90, 0), 1) * min(max((1340 - px) / 90, 0), 1)
    return 2.1 + 0.75 * k * k * (3 - 2 * k)


def skin_z(px, y_px):
    """py of the fuselage skin above the widest line at half width y_px."""
    for a, b in zip(rows_f, rows_f[1:]):
        if a[0] <= px <= b[0]:
            _, w, t, m, _b = [u + (v - u) * (px - a[0]) / (b[0] - a[0]) for u, v in zip(a, b)]
            e = eu_at(px)
            return m - (m - t) * max(0.0, 1 - min(y_px / w, 1) ** e) ** (1 / e)


rows_f = rows
rings = [[(sx(p), y, z) for y, z in ring2(N_F, h(w), sz(t), sz(m), sz(b), eu_at(p), 2.4)] for p, w, t, m, b in rows]
bm = loft(rings, True, True)


def canopy_half(px):
    r = catmull(CAN, 4)
    if px <= r[0][0] or px >= r[-1][0]:
        return -1
    for a, b in zip(r, r[1:]):
        if a[0] <= px <= b[0]:
            return a[1] + (b[1] - a[1]) * (px - a[0]) / (b[0] - a[0])
    return -1


# open the skin under the canopy so the cockpit can be seen through the glass
kill = []
for f in bm.faces:
    c = f.calc_center_median()
    f.normal_update()
    px = CX - c.x / S
    if c.z > sz(235) and 1045 < px < 1236 and abs(c.y) < h(canopy_half(px)) * 0.8:
        kill.append(f)
bmesh.ops.delete(bm, geom=kill, context="FACES")
air.append(new_obj("Fuselage", bm, [M_LIVERY]))

# dorsal spine from the canopy to the fin
SPINE = [(1249, 23, 185.5), (1265, 25, 187), (1320, 25.5, 194), (1400, 25, 201), (1500, 23.5, 209), (1600, 21, 215), (1700, 15, 220), (1780, 9, 226), (1815, 5, 233)]
rings = [[(sx(p), y, z) for y, z in ring2(28, h(w), sz(t), sz(t + 13), sz(t + 34), 2.6, 2.6)] for p, w, t in catmull(SPINE, 22)]
air.append(new_obj("Spine", loft(rings), [M_LIVERY]))

# belly with the chin intake: raked lip, corners swept up ("smile"), splitter in the middle
BELLY = [  # px, half width, top py, bottom py, exponent
    (1160, 57, 286, 325, 5.0), (1200, 60, 285, 325.5, 5.0), (1250, 66, 280, 322.5, 4.4), (1310, 74, 276, 321, 3.8), (1400, 78, 274, 319.5, 3.6),
    (1500, 79, 274, 317, 3.5), (1600, 77, 274, 312.5, 3.3), (1690, 71, 273, 307, 3.0), (1762, 58, 268, 296, 2.6),
]


def belly_ring(px, w, t, b, e, inset=0.0, n=60):
    out = []
    rake = max(0.0, 1 - (px - 1160) / 90)
    for y, z in ring2(n, h(w - inset), sz(t + inset), sz((t + b) / 2), sz(b - inset), e, e):
        d = (sz(t) - z) / (sz(t) - sz(b))
        smile = rake * h(9) * (abs(y) / h(w)) ** 2 * d
        out.append((sx(px + rake * 23 * d), y, z + smile))
    return out


rows = catmull(BELLY, 20)
air.append(new_obj("Belly", loft([belly_ring(*r) for r in rows], False, True), [M_LIVERY]))
lip = [belly_ring(*rows[0]), belly_ring(rows[0][0] + 0.0, *rows[0][1:], inset=2.2)]
lip[1] = [(x + 0.012, y, z) for x, y, z in lip[1]]
duct = [lip[1]] + [[(x - d, y * (1 - 0.10 * d), z * (1 - 0.04 * d) + sz(305) * 0.04 * d) for x, y, z in lip[1]] for d in (0.35, 0.8, 1.4)]
bm = loft(lip, False, False)
air.append(new_obj("IntakeLip", bm, [M_LIVERY]))
bm = loft(duct, False, True, lambda k, i, c: 1 if k else 0)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bmesh.ops.reverse_faces(bm, faces=bm.faces)
air.append(new_obj("Duct", bm, [M_FRAME, M_DARK], recalc=False))
bm = bmesh.new()
sp = [(1160, 287), (1183, 323), (1260, 323), (1260, 287)]
for y in (h(2.4), -h(2.4)):
    pass
rings = [[(sx(p + (0 if y0 else -4)), y0, sz(q)) for p, q in sp] for y0 in (h(2.4), 0, -h(2.4))]
air.append(new_obj("Splitter", loft(rings), [M_LIVERY]))
# diverter wedge between intake and fuselage
air.append(box("Diverter", (sx(1217), 0, sz(279.5)), (h(86), h(62), h(12)), M_DARK))

# ------------------------------------------------------------------ engines ---
glow = []
for sgn, tag in ((1, "L"), (-1, "R")):
    y0, z0 = sgn * h(30), sz(265.5)
    nac = []
    for p, r in catmull([(1600, 31), (1680, 33), (1735, 32), (1762, 29)], 20):
        nac.append([(sx(p), y0 + a, z0 + b - sz(265.5) + sz(265.5)) for a, b in ring2(40, h(r), h(r), 0, -h(r), 2, 2)])
    air.append(new_obj("Nacelle" + tag, loft(nac), [M_LIVERY]))
    air.append(revolve("Steel" + tag, [(sx(1748), h(29.6)), (sx(1766), h(28.6)), (sx(1775), h(27.6)), (sx(1775), h(24))], M_STEEL, 40, y0, z0, closed=False))
    # petals: 16 outer flaps with grooves between them
    n = 64
    rr = []
    for p, r in ((1772, 27.4), (1790, 26.2), (1812, 23.4)):
        rr.append([(sx(p), y0 + h(r - (1.3 if i % 4 == 0 else 0)) * math.cos(2 * math.pi * i / n), z0 + h(r - (1.3 if i % 4 == 0 else 0)) * math.sin(2 * math.pi * i / n)) for i in range(n)])
    air.append(new_obj("Petals" + tag, loft(rr, False, False), [M_NOZZLE], sharp=20))
    inner = [(sx(1812), h(23.4)), (sx(1811), h(21.8)), (sx(1790), h(18.5)), (sx(1764), h(20))]
    bm = loft([[(x, y0 + r * math.cos(2 * math.pi * i / 40), z0 + r * math.sin(2 * math.pi * i / 40)) for i in range(40)] for x, r in inner], False, False)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cen = Vector((sx(1780), y0, z0))
    f = bm.faces[45] if bm.faces.ensure_lookup_table() is None else None
    if (f.calc_center_median() - cen).dot(f.normal) > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    air.append(new_obj("Inner" + tag, bm, [M_NOZZLE], recalc=False))
    bm = bmesh.new()                                      # turbine face: glows with thrust
    bmesh.ops.create_circle(bm, cap_ends=True, segments=40, radius=h(20))
    bm.transform(Matrix.Translation((sx(1766.5), y0, z0)) @ Matrix.Rotation(-math.pi / 2, 4, "Y"))
    glow.append(new_obj("Glow" + tag, bm, [M_GLOW], recalc=False))
parts["Glow"] = {"hinge": [0, 0, 0], "axis": [1, 0, 0]}
glow = join(glow, "Glow")
# afterburner flames: an outer cone and a short inner core per nozzle; v runs along the flame (0 = nozzle), u = 0 outer, 1 core.
# The game's additive material fades them with the thrust, the previews leave them out.
bm = bmesh.new()
uvf = bm.loops.layers.uv.verify()
for sgn in (1, -1):
    for core, prof in ((0, ((0.0, 21.5), (0.1, 23), (0.3, 21), (0.55, 16), (0.8, 9), (1.0, 2))), (1, ((0.0, 14), (0.12, 15), (0.3, 11), (0.5, 4)))):
        rows = [([bm.verts.new((sx(1808) - v * 4.6, sgn * h(30) + h(r) * math.cos(2 * math.pi * i / 24), sz(265.5) + h(r) * math.sin(2 * math.pi * i / 24))) for i in range(24)], v) for v, r in prof]
        for (ra, va), (rb, vb) in zip(rows, rows[1:]):
            for i in range(24):
                f = bm.faces.new((ra[i], ra[(i + 1) % 24], rb[(i + 1) % 24], rb[i]))
                f.smooth = True
                for l, v in zip(f.loops, (va, va, vb, vb)):
                    l[uvf].uv = (0.25 + 0.5 * core, v)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new("Flame")
bm.to_mesh(me)
bm.free()
me.materials.append(mat("M_EfFlame", (1.0, 0.5, 0.2), 0.5, alpha=0.2))
flame = bpy.data.objects.new("Flame", me)
bpy.context.collection.objects.link(flame)
flame.hide_render = True
parts["Flame"] = {"hinge": [sx(1808), 0, sz(265.5)], "axis": [1, 0, 0]}

# ------------------------------------------------------------------ wings ---
WZ = sz(284)
HINGE = {}


def wing_frac(y):
    q = (y - h(74)) / (h(339) - h(74))
    le = tx(1272 + (1612 - 1272) * q)
    te = tx(1710 + (1696 - 1710) * q)
    hi = tx(1640 + (1663 - 1640) * q)
    return le, te, hi


for sgn, tag in ((1, "L"), (-1, "R")):
    def st(y, a, b):
        le, te, hi = wing_frac(y)
        f = (le - hi) / (le - te)
        z = WZ + h(4) * (y - h(74)) / h(265)
        g = 0.006 / (le - te)
        t = 0.043 - 0.008 * (y / 5.4)
        return (Vector((le, sgn * y, z)), Vector((te, sgn * y, z)), 0 if a == 0 else f + g, f - g if b != 1 else 1, t)
    y_in, y_out = h(80), h(339)
    air.append(panel("WingMain" + tag, [st(h(50) + (y_out - h(50)) * k / 8, 0, 0.5) for k in range(9)], 0, 0, (0, 0, 1), M_LIVERY, n=14))
    air.append(panel("WingRootTE" + tag, [st(h(50), 0.5, 1), st(y_in - 0.012, 0.5, 1)], 0, 0, (0, 0, 1), M_LIVERY))
    fl = panel("Flaperon" + tag, [st(y_in + (y_out - 0.01 - y_in) * k / 6, 0.5, 1) for k in range(7)], 0, 0, (0, 0, 1), M_LIVERY)
    a, b = Vector((wing_frac(y_in)[2], sgn * y_in, WZ)), Vector((wing_frac(y_out)[2], sgn * y_out, WZ + h(4)))
    ax = (b - a).normalized() * sgn
    parts["Flaperon" + tag] = {"hinge": list(a), "axis": list(ax)}
    # wing-tip pod (ESM / decoys)
    pod = [(1577, 1), (1586, 4.5), (1605, 7.6), (1650, 8.6), (1700, 8.2), (1727, 7.4)]
    air.append(revolve("Pod" + tag, [(tx(p), h(r)) for p, r in catmull(pod, 12)], M_LIVERY, 20, sgn * h(345), WZ + h(4)))
    air.append(tube("PodCap" + tag, (tx(1727), sgn * h(345), WZ + h(4)), (tx(1729), sgn * h(345), WZ + h(4)), h(6.2), M_DARK))
    # root strake in front of the wing
    rk = [(1236, 58, 3), (1250, 66, 5), (1275, 74, 7), (1330, 77, 9), (1420, 76, 9), (1560, 72, 8), (1660, 66, 6)]
    rings = [[(tx(p), sgn * (h(w) - h(16)) + y, WZ + z) for y, z in ring2(20, h(16), h(t), 0, -h(t), 2.2, 2.2)] for p, w, t in catmull(rk, 30)]
    air.append(new_obj("Strake" + tag, loft(rings), [M_LIVERY]))
    # flap actuator fairings under the wing
    for yy in (150, 262):
        le, te, hi = wing_frac(h(yy))
        fp = [(hi + 0.9, 0.012), (hi + 0.6, 0.05), (hi + 0.1, 0.075), (hi - 0.35, 0.045), (hi - 0.6, 0.012)]
        air.append(revolve(f"Fair{tag}{yy}", fp, M_LIVERY, 14, sgn * h(yy), WZ - 0.09))
    # canards: one piece, turning around their spindle, 14 degrees anhedral
    r0, r1 = h(34), h(123)
    cz0, cz1 = sz(249), sz(272)
    le0, le1 = Vector((tx(1033), sgn * r0, cz0)), Vector((tx(1122), sgn * r1, cz1))
    te0, te1 = Vector((tx(1130), sgn * r0, cz0)), Vector((tx(1154), sgn * r1, cz1))
    # start outside the skin so the root never cuts through it when the canard turns
    q = (h(43) - r0) / (r1 - r0)
    le0, te0 = le0.lerp(le1, (h(38) - r0) / (r1 - r0)), te0.lerp(te1, (h(45) - r0) / (r1 - r0))
    nrm = Vector((0, 0, 1)) + Vector((0, sgn, 0)) * ((cz0 - cz1) / (r1 - r0))
    panel("Canard" + tag, [(le0, te0, 0, 1, 0.045), (le1, te1, 0, 1, 0.035)], 0, 1, nrm, M_LIVERY, span=3)
    piv = Vector((tx(1106), sgn * h(43), sz(249) + (cz1 - cz0) * q))
    air.append(tube("CanardHub" + tag, (tx(1106), sgn * h(36), piv.z + 0.02), (tx(1106), sgn * h(45.5), piv.z), h(7), M_LIVERY, h(5)))
    parts["Canard" + tag] = {"hinge": list(piv), "axis": [0, 1, 0]}
    # small strake below the canopy
    air.append(panel("Lerx" + tag, [(Vector((sx(1150), sgn * h(43), sz(240))), Vector((sx(1222), sgn * h(48), sz(242))), 0, 1, 0.05),
                                    (Vector((sx(1168), sgn * h(54), sz(243))), Vector((sx(1218), sgn * h(56), sz(243))), 0, 1, 0.03)], 0, 1, (0, 0, 1), M_LIVERY))

# ------------------------------------------------------------------ fin ---
FIN_LE = [(1575, 218), (1613, 191), (1700, 128), (1800, 55.5), (1822, 41)]


def fin_st(py, a, b):
    le = 1613 + (191 - py) * (1800 - 1613) / (191 - 55.5)
    if py < 50:
        le += (50 - py) ** 2 * 0.22
    te = 1797 + (222 - py) * (1882 - 1797) / (222 - 42)
    hi = 1745 + (217 - py) * (1838 - 1745) / (217 - 62)
    f = (hi - le) / (te - le)
    g = 0.006 / ((te - le) * S)
    return (Vector((sx(le), 0, sz(py))), Vector((sx(te), 0, sz(py))), 0 if a == 0 else f + g, f - g if b != 1 else 1, 0.05)


air.append(panel("FinMain", [fin_st(232 - 170 * k / 7, 0, .5) for k in range(8)], 0, 0, (0, 1, 0), M_LIVERY))
air.append(panel("FinTip", [fin_st(61.4, 0, 1), fin_st(50, 0, 1), fin_st(46, 0, 1), fin_st(42, 0, 1), fin_st(39.5, 0, 1), fin_st(37.8, 0, 1)], 0, 0, (0, 1, 0), M_LIVERY))
panel("Rudder", [fin_st(214 - 151 * k / 6, .5, 1) for k in range(7)], 0, 0, (0, 1, 0), M_LIVERY)
hb, ht = Vector((sx(1745), 0, sz(217))), Vector((sx(1838), 0, sz(62)))
parts["Rudder"] = {"hinge": list(hb), "axis": list((ht - hb).normalized())}
# heat-exchanger scoop at the fin root
rings = [[(sx(p), y, z) for y, z in ring2(24, h(w), sz(t), sz((t + b) / 2), sz(b), 4, 4)] for p, w, t, b in ((1578, 11, 191, 212), (1600, 11.5, 190.5, 216), (1650, 9, 192, 222), (1720, 4, 200, 226))]
air.append(new_obj("Scoop", loft(rings, False, True), [M_LIVERY]))
rings = [[(sx(p), y, z) for y, z in ring2(24, h(w), sz(t), sz((t + b) / 2), sz(b), 4, 4)] for p, w, t, b in ((1578, 11, 191, 212), (1578.3, 9.6, 192.6, 210.6), (1598, 9.2, 193.5, 211))]
bm = loft(rings, False, True, lambda k, i, c: 1 if k else 0)
air.append(new_obj("ScoopIn", bm, [M_LIVERY, M_DARK]))

# airbrake: dorsal door behind the canopy, slightly proud of the spine
rings = []
for p in (1284, 1310, 1340, 1370, 1390):
    sp_rows = catmull(SPINE, 6)
    t = min(sp_rows, key=lambda q: abs(q[0] - p))[2]
    rr = []
    for y in (-20, -13, -5, 5, 13, 20):
        rr.append((sx(p), h(y), sz(t - 0.5 + 13 * (1 - (1 - (abs(y) / 25.4) ** 2.6) ** (1 / 2.6)))))
    rr += [(x, y, z - 0.035) for x, y, z in reversed(rr)]
    rings.append(rr)
new_obj("Airbrake", loft(rings), [M_LIVERY])
parts["Airbrake"] = {"hinge": [sx(1284), 0, sz(191)], "axis": [0, 1, 0]}

# ------------------------------------------------------------------ canopy, cockpit, pilot ---
rows = catmull(CAN, 9)
rings = []
for p, w, b, t in rows:
    b = max(skin_z(p, w) + 1.0, t + 1)
    r = ring2(48, h(w), sz(t), sz(b), sz(b + 4), 2.25, 2.0)
    rings.append([(sx(p), y, z) for y, z in r])


def can_mat(k, i, c):
    px = CX - c.x / S
    base = i >= 24
    ang = i in (0, 1, 22, 23)
    return 1 if base or ang or 1089 < px < 1099 or px > 1252 or px < 1012 else 0


bm = loft(rings, True, True, can_mat)
kill = []
for f in bm.faces:
    c = f.calc_center_median()
    f.normal_update()
    if len(f.verts) == 4 and abs(c.y) < h(canopy_half(CX - c.x / S)) * 0.9 and c.z < sz(skin_z(CX - c.x / S, canopy_half(CX - c.x / S))) + 0.0:
        kill.append(f)
bmesh.ops.delete(bm, geom=kill, context="FACES")
canopy = new_obj("Canopy", bm, [M_GLASS, M_FRAME])
air.append(canopy)
bm = bmesh.new()                                            # dark tub
rings = []
for p in (1050, 1090, 1150, 1200, 1236):
    w = h(canopy_half(p) * 0.93)
    rings.append([(sx(p), y, z) for y, z in ((w, sz(skin_z(p, w / S) + 1.5)), (w * .9, sz(258)), (-w * .9, sz(258)), (-w, sz(skin_z(p, w / S) + 1.5)))])
bm = bmesh.new()
vs = [[bm.verts.new(p) for p in r] for r in rings]
for a, b in zip(vs, vs[1:]):
    for i in range(3):
        bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
bm.faces.new(vs[0])
bm.faces.new(vs[-1])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
c = sum((f.calc_center_median() for f in bm.faces), Vector()) / len(bm.faces)
for f in bm.faces:
    if (c - f.calc_center_median()).dot(f.normal) < 0:
        f.normal_flip()
pil = [new_obj("Tub", bm, [M_DARK], recalc=False)]     # outside view only: tub, seat, pilot
pil.append(box("Coaming", (sx(1084), 0, sz(209)), (h(34), h(44), h(9)), M_DARK, Matrix.Rotation(math.radians(-8), 3, "Y")))
pil.append(box("HudGlass", (sx(1090), 0, sz(197)), (0.02, 0.26, 0.22), M_GLASS, Matrix.Rotation(math.radians(-35), 3, "Y")))
rec = Matrix.Rotation(math.radians(-18), 3, "Y")
pil.append(box("SeatBack", (sx(1172), 0, sz(210)), (0.16, 0.44, 1.05), M_SEAT, rec))
pil.append(box("SeatHead", (sx(1177), 0, sz(181)), (0.17, 0.34, 0.24), M_SEAT, rec))
pil.append(box("SeatPan", (sx(1150), 0, sz(236)), (0.5, 0.46, 0.14), M_SEAT))
pil.append(box("Torso", (sx(1158), 0, sz(206)), (0.27, 0.42, 0.6), M_SUIT, rec))
for y in (0.24, -0.24):
    pil.append(tube("Arm", (sx(1158), y, sz(196)), (sx(1140), y * 1.15, sz(213)), 0.062, M_SUIT, 0.05))
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=0.145)
bm.transform(Matrix.Translation((sx(1161), 0, sz(182))) @ Matrix.Diagonal((1.12, 0.95, 1.05, 1)))
pil.append(new_obj("Helmet", bm, [M_HELMET]))
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=0.13)
bm.transform(Matrix.Translation((sx(1158) + 0.02, 0, sz(182.5))) @ Matrix.Diagonal((1.12, 0.93, 0.72, 1)))
pil.append(new_obj("Visor", bm, [M_DARK]))
pil.append(box("Mask", (sx(1152), 0, sz(188.5)), (0.10, 0.11, 0.12), M_DARK))

join(pil, "Pilot")
parts["Pilot"] = {"hinge": [0, 0, 0], "axis": [0, 0, 1]}

# ------------------------------------------------------------------ cockpit seen from the pilot's eye ---
EYE = Vector((sx(1152), 0, sz(182)))
parts["_eye"] = list(EYE)


def quad(name, c, right, up, w, hh, m, cell=None):
    """Flat picture, facing the pilot; cell = (column, row) of the 4 x 4 legend sheet."""
    c, right, up = Vector(c), Vector(right).normalized(), Vector(up).normalized()
    bm = bmesh.new()
    vs = [bm.verts.new(c + right * a * w / 2 + up * b * hh / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = bm.faces.new(vs)
    uv = bm.loops.layers.uv.verify()
    u0, v0, k = (0, 0, 1) if cell is None else (cell[0] / 4, 1 - (cell[1] + 1) / 4, 0.25)
    for l, (a, b) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l[uv].uv = (u0 + a * k, v0 + b * k)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(m)
    return ob


ck = []
R = Vector((0, -1, 0))                       # the pilot's right
tilt = math.radians(14)
PU = Vector((math.sin(tilt), 0, math.cos(tilt)))   # panel "up", leaning away from the pilot at the top
PN = Vector((-math.cos(tilt), 0, math.sin(tilt)))  # towards the pilot
PC = EYE + Vector((0.70, 0, -0.425))          # middle of the main panel
Mp = Matrix((-R, PU, PN)).transposed()       # box axes: x = left, y = up, z = towards the pilot


def pbox(name, x, y, w, hh, t, m, z=0.0):
    return box(name, PC + R * x + PU * y + PN * z, (w, hh, t), m, Mp)


ck.append(pbox("Panel", 0, -0.055, 0.80, 0.33, 0.03, M_CPIT, -0.018))
ck.append(pbox("PanelLow", 0, -0.30, 0.30, 0.26, 0.05, M_CPIT, -0.02))
for k, x, y in (("L", -0.215, 0.035), ("C", 0.0, -0.045), ("R", 0.215, 0.035)):
    ck.append(pbox("Bezel" + k, x, y, 0.205, 0.215, 0.022, M_GRIP, 0.004))
    ck.append(quad("Mfd" + k, PC + R * x + PU * y + PN * 0.0165, R, PU, 0.163, 0.163, M_MFD[k]))
    for i in range(6):                       # soft keys around the glass
        for sx_ in (-1, 1):
            ck.append(pbox("Key", x + sx_ * 0.092, y - 0.0675 + i * 0.027, 0.012, 0.016, 0.008, M_CPIT, 0.017))
        ck.append(pbox("Key", x - 0.0675 + i * 0.027, y - 0.097, 0.016, 0.012, 0.008, M_CPIT, 0.017))
for x, y, w, cell in ((-0.36, 0.05, 0.075, (0, 0)), (-0.36, -0.035, 0.075, (1, 0)), (0.36, 0.05, 0.075, (0, 1)), (0.36, -0.035, 0.075, (1, 1)),
                      (-0.055, 0.135, 0.09, (3, 0)), (0.055, 0.135, 0.09, (2, 0)), (-0.07, -0.265, 0.12, (2, 2)), (0.07, -0.265, 0.12, (0, 2)),
                      (-0.20, -0.135, 0.09, (0, 3)), (0.20, -0.135, 0.09, (1, 3))):
    ck.append(quad("Leg", PC + R * x + PU * y + PN * (0.0075 if abs(y) < 0.2 else 0.0125), R, PU, w, w * (0.75 if y == 0.135 else 1), M_PANEL, cell))
# gear lever with a round knob, left of the left display
g0 = PC + R * -0.36 + PU * -0.125
ck.append(tube("GearLever", g0, g0 + PN * 0.07 + PU * -0.03, 0.006, M_STEEL))
ck.append(tube("GearKnob", g0 + PN * 0.062 + PU * -0.03 + R * -0.012, g0 + PN * 0.062 + PU * -0.03 + R * 0.012, 0.02, M_RED, n=20))
# glare shield: arched hood over the panel, with the HUD unit on top
rings = []
for x, dz, hw in ((0.625, -0.222, 0.42), (0.66, -0.210, 0.425), (0.76, -0.208, 0.41), (0.92, -0.23, 0.37), (1.12, -0.28, 0.31)):
    rr = []
    for i in range(17):
        q = -1 + 2 * i / 16
        rr.append((EYE.x + x, q * hw, EYE.z + dz - 0.055 * abs(q) ** 3.2))
    rr += [(a, b, c - 0.018) for a, b, c in reversed(rr)]
    rings.append(rr)
ck.append(new_obj("GlareShield", loft(rings), [M_CPIT]))
ck.append(box("HudUnit", EYE + Vector((0.76, 0, -0.195)), (0.20, 0.17, 0.035), M_GRIP))
ht = math.radians(32)
HU, HN = Vector((math.sin(ht) * -1, 0, math.cos(ht))), Vector((-math.cos(ht), 0, -math.sin(ht)))
hc = EYE + Vector((0.62, 0, -0.055))
ck.append(quad("HudGlass", hc, R, HU, 0.30, 0.25, M_HUD))
for y in (0.153, -0.153):
    ck.append(tube("HudArm", EYE + Vector((0.69, y * 0.75, -0.205)), hc + Vector((0, y, 0)) + HU * 0.05, 0.005, M_GRIP))
parts["_hud"] = {"centre": list(hc), "up": list(HU), "size": [0.30, 0.25]}
# side consoles with legends, following the tub
for sgn in (1, -1):
    y = sgn * 0.375
    ck.append(box("Console", (EYE.x + 0.12, y + sgn * 0.02, EYE.z - 0.60), (0.98, 0.21, 0.26), M_CPIT))
    for i in range(5):
        c = Vector((EYE.x + 0.50 - i * 0.175, y, EYE.z - 0.469))
        ck.append(quad("CLeg", c, R, (1, 0, 0), 0.15, 0.16, M_PANEL, ((i + (0 if sgn > 0 else 2)) % 4, 2 + (i + (0 if sgn > 0 else 1)) % 2)))
    # canopy rail with a handle
    rings = [[(sx(p), sgn * h(canopy_half(p) * 0.94) + a, sz(skin_z(p, canopy_half(p) * 0.94)) + b) for a, b in ring2(10, 0.028, 0.03, 0, -0.05, 2.5, 2.5)] for p in (1062, 1080, 1100, 1125, 1150, 1180, 1210, 1230)]
    ck.append(new_obj("Rail", loft(rings), [M_CPIT]))
    # inner wall
    bm = bmesh.new()
    vs = [[bm.verts.new((sx(p), sgn * h(canopy_half(p) * f), z)) for f, z in ((0.93, sz(skin_z(p, canopy_half(p) * 0.93)) + 0.01), (0.93, EYE.z - 0.75))] for p in (1052, 1075, 1100, 1125, 1150, 1180, 1210, 1236)]
    for a, b in zip(vs, vs[1:]):
        f = bm.faces.new((a[0], a[1], b[1], b[0]))
        f.normal_update()
        if f.normal.y * sgn > 0:
            f.normal_flip()
    ck.append(new_obj("Wall", bm, [M_CPIT], recalc=False))
ck.append(box("Floor", (EYE.x + 0.1, 0, EYE.z - 0.88), (1.9, 0.9, 0.04), M_CPIT))
ck.append(box("FrontBulk", (EYE.x + 1.18, 0, EYE.z - 0.68), (0.04, 0.8, 0.6), M_CPIT))
ck.append(box("SeatPan", (EYE.x + 0.12, 0, EYE.z - 0.66), (0.44, 0.44, 0.16), M_SEAT))
ck.append(box("SeatBack", (EYE.x - 0.24, 0, EYE.z - 0.30), (0.14, 0.46, 0.95), M_SEAT, rec))
ck.append(box("HeadBox", (EYE.x - 0.33, 0, EYE.z + 0.06), (0.20, 0.36, 0.30), M_SEAT, rec))
ck.append(box("Bulk", (EYE.x - 0.62, 0, EYE.z - 0.45), (0.05, 0.85, 0.7), M_CPIT))
bm = bmesh.new()                              # yellow-black ejection handle
n1, n2 = 24, 8
rings = []
for i in range(n1):
    a = 2 * math.pi * i / n1
    c = Vector((EYE.x + 0.335, 0.055 * math.cos(a), EYE.z - 0.555 + 0.045 * math.sin(a)))
    o = Vector((0, math.cos(a), math.sin(a)))
    rings.append([bm.verts.new(c + o * 0.009 * math.cos(2 * math.pi * k / n2) + Vector((0.009 * math.sin(2 * math.pi * k / n2), 0, 0))) for k in range(n2)])
for i in range(n1):
    for k in range(n2):
        a, b = rings[i], rings[(i + 1) % n1]
        bm.faces.new((a[k], a[(k + 1) % n2], b[(k + 1) % n2], b[k])).material_index = (i // 3) % 2
ck.append(new_obj("EjectRing", bm, [M_YEL, M_GRIP]))
for y in (0.13, -0.13):                       # rudder pedals
    ck.append(box("Pedal", (EYE.x + 1.02, y, EYE.z - 0.70), (0.03, 0.11, 0.16), M_STEEL, Matrix.Rotation(math.radians(-20), 3, "Y")))
join(ck, "Interior")
parts["Interior"] = {"hinge": [0, 0, 0], "axis": [0, 0, 1]}
# stick (between the knees) and throttle (left console): own parts, they move with the controls
sb = EYE + Vector((0.44, 0, -0.78))
st_ = [tube("Shaft", sb, sb + Vector((-0.01, 0, 0.22)), 0.013, M_STEEL), tube("Boot", sb, sb + Vector((0, 0, 0.07)), 0.05, M_GRIP, 0.018),
       box("Grip", sb + Vector((-0.012, 0, 0.275)), (0.042, 0.036, 0.13), M_GRIP, Matrix.Rotation(math.radians(8), 3, "Y")),
       box("Head", sb + Vector((-0.004, 0, 0.345)), (0.055, 0.062, 0.045), M_GRIP),
       box("Hat", sb + Vector((-0.012, 0.012, 0.372)), (0.014, 0.014, 0.014), M_RED)]
join(st_, "Stick")
parts["Stick"] = {"hinge": list(sb), "axis": [0, 1, 0]}
tb = EYE + Vector((0.26, 0.375, -0.50))
join([tube("TShaft", tb, tb + Vector((0, 0, 0.12)), 0.014, M_STEEL), box("TGrip", tb + Vector((0.01, -0.01, 0.145)), (0.09, 0.11, 0.055), M_GRIP),
      box("TBtn", tb + Vector((-0.03, -0.045, 0.176)), (0.016, 0.016, 0.012), M_RED)], "Throttle")
parts["Throttle"] = {"hinge": list(tb), "axis": [0, 1, 0]}

# probes, IRST ball left of the windscreen, refuelling probe door is only paint
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=0.13)
bm.transform(Matrix.Translation((sx(1020), h(17), sz(222))))
air.append(new_obj("Irst", bm, [M_DARK]))
air.append(tube("Pitot", (sx(1012), 0, sz(280)), (sx(1008), 0, sz(286)), 0.02, M_STEEL))

# ------------------------------------------------------------------ landing gear (each leg turns up around its hinge) ---
GZ_M, GZ_N = sz(GROUND_MAIN), sz(405)
for sgn, tag in ((1, "L"), (-1, "R")):
    y = sgn * h(123)
    r = h(22)
    top = Vector((sx(1470), sgn * h(84), sz(288)))
    c = Vector((sx(1478), y, GZ_M + r))
    objs = [wheel("W", c, r, 0.27)]
    knee = Vector((c.x, y - sgn * 0.21, c.z + 0.02))
    objs.append(tube("Leg", top, knee.lerp(top, 0.35), 0.075, M_GEAR))
    objs.append(tube("Piston", knee.lerp(top, 0.4), knee, 0.05, M_STEEL))
    objs.append(tube("Axle", knee, (c.x, y, c.z), 0.05, M_STEEL))
    objs.append(tube("Brace", top + Vector((0.45, -sgn * 0.1, 0)), knee.lerp(top, 0.45), 0.03, M_GEAR))
    d = (knee - top)
    door = box("Door", top + d * 0.42 + Vector((0, sgn * 0.13, 0)), (0.75, 0.03, d.length * 0.8), M_LIVERY,
               Matrix.Rotation(math.atan2(-d.y, -d.z) * -1, 3, "X"))
    objs.append(door)
    join(objs, "Gear" + tag)
    parts["Gear" + tag] = {"hinge": list(top), "axis": [1, 0, 0], "retract_deg": -88 * sgn}
rn = h(14)
top = Vector((sx(1226), 0, sz(318)))
c = Vector((sx(1212), 0, GZ_N + rn))
objs = [wheel("W", c, rn, 0.17), tube("Leg", top, c.lerp(top, 0.4), 0.06, M_GEAR), tube("Piston", c.lerp(top, 0.45), c + Vector((0, 0, 0.24)), 0.042, M_STEEL)]
for y in (0.12, -0.12):
    objs.append(tube("Fork", (c.x, y, c.z), (c.x, y * 0.6, c.z + 0.27), 0.025, M_GEAR))
objs.append(box("Yoke", (c.x, 0, c.z + 0.27), (0.08, 0.24, 0.06), M_GEAR))
objs.append(box("Lamp", (c.x + 0.09, 0, c.z + 0.52), (0.08, 0.16, 0.12), M_WHITE))
objs.append(tube("Brace", top + Vector((-0.55, 0, 0.05)), c.lerp(top, 0.5), 0.028, M_GEAR))
objs.append(box("Door", top + Vector((-0.42, 0, -0.32)), (0.03, 0.4, 0.62), M_LIVERY))
join(objs, "GearN")
parts["GearN"] = {"hinge": list(top), "axis": [0, 1, 0], "retract_deg": 95}

# ------------------------------------------------------------------ lights ---
li = []
for sgn, m in ((1, M_RED), (-1, M_GREEN)):
    li.append(box("Nav", (tx(1600), sgn * h(352.4), WZ + h(4)), (0.16, 0.03, 0.05), m))
li.append(box("TailLight", (sx(1875.5), 0, sz(54)), (0.05, 0.03, 0.08), M_WHITE))
join(li, "Lights")
parts["Lights"] = {"hinge": [0, 0, 0], "axis": [0, 0, 1]}

join(air, "Airframe")
parts["Airframe"] = {"hinge": [0, 0, 0], "axis": [0, 0, 1]}
tris = {}
extra = {k: parts.pop(k) for k in list(parts) if k.startswith("_")}      # eye point and HUD glass for the game
for name, info in parts.items():
    ob = bpy.data.objects[name]
    p = Vector(info["hinge"])
    ob.data.transform(Matrix.Translation(-p))
    ob.location = p
    ob.data.calc_loop_triangles()
    tris[name] = len(ob.data.loop_triangles)
print("TRIS", sum(tris.values()), tris)
xs = [(o.matrix_world @ v.co) for o in bpy.data.objects if o.type == "MESH" for v in o.data.vertices] if not bpy.context.view_layer.update() else []
print("SIZE length %.2f span %.2f height %.2f" % tuple(max(v[i] for v in xs) - min(v[i] for v in xs) for i in range(3)))

if "--render-only" not in argv:
    for name, info in parts.items():
        ob = bpy.data.objects[name]
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        loc = ob.location.copy()
        ob.location = (0, 0, 0)
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_Eurofighter_{name}.fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                                 apply_unit_scale=True, global_scale=1.0, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
        ob.location = loc
        p, a = info["hinge"], info["axis"]
        info["ue_location_cm"] = [p[0] * 100, -p[1] * 100, p[2] * 100]
        info["ue_axis"] = [a[0], -a[1], a[2]]
    with open(os.path.join(OUT, "parts.json"), "w") as f:
        json.dump({**parts, **extra}, f, indent=2)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "eurofighter.blend"))
print("EUROFIGHTER_DONE", OUT)
