"""Splits the finished Cessna into the parts that can break off and makes the damaged variants.

Run after build_cessna.py:  blender -b -P Tools/build_cessna_damage.py -- <out_dir>

Reads <out_dir>/cessna.blend (written by build_cessna.py), writes SM_CessnaD_*.fbx next to it. The undamaged aircraft
keeps its own meshes (also used by the parked Cessnas on the apron); the game swaps to these parts at the first damage.
Every part keeps the origin of the mesh it was cut from, so the game attaches it at the same place. Axes as in
build_cessna.py: +X forward, +Y left, +Z up.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cessna_shape as S_  # noqa: E402

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "cessna")
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "cessna.blend"))
random.seed(172)

CUT_TIP = 4.4      # the wing tip breaks off here (same values as in FlightModel.cpp)
CUT_OUTER = 3.15   # the outer wing breaks off here, just outside the strut
wing_station = S_.wing_station


def tint(bm, faces, colour, uv=None):
    """vertex colour (and place in the paint texture) of new faces"""
    col, uvl = bm.loops.layers.float_color["Col"], bm.loops.layers.uv.active
    for f in faces:
        for lp in f.loops:
            lp[col] = (*colour, 1)
            if uv:
                lp[uvl].uv = uv


def look(bm, faces, mat):
    for f in faces:
        f.material_index = mat
    tint(bm, faces, (0.012, 0.012, 0.013) if mat == DARK else (0.8, 0.8, 0.8), S_.uv("white", 0.5, 0.5))


def islands(bm):
    seen, res = set(), []
    for f0 in bm.faces:
        if f0 in seen:
            continue
        stack, isl = [f0], []
        seen.add(f0)
        while stack:
            f = stack.pop()
            isl.append(f)
            for v in f.verts:
                for g in v.link_faces:
                    if g not in seen:
                        seen.add(g)
                        stack.append(g)
        res.append(isl)
    return res


def split(ob, classify):
    """{part name: bmesh} by loose piece. classify(lo, hi) gets the bounds of a piece."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.transform(ob.matrix_world if ob.name in ("Airframe", "Lights") else Matrix())
    for i, isl in enumerate(islands(bm)):
        pts = [v.co for f in isl for v in f.verts]
        lo = Vector(min(p[k] for p in pts) for k in range(3))
        hi = Vector(max(p[k] for p in pts) for k in range(3))
        name = classify(lo, hi)
        for f in isl:
            f.tag = False
        PART_OF.update({f.index: name for f in isl})
    res = {}
    for name in set(PART_OF.values()):
        b = bm.copy()
        b.faces.ensure_lookup_table()
        bmesh.ops.delete(b, geom=[f for f in b.faces if PART_OF[f.index] != name], context="FACES")
        res[name] = b
    PART_OF.clear()
    bm.free()
    return res


PART_OF = {}


def side(y):
    return "L" if y > 0 else "R"


def airframe_part(lo, hi):
    c = (lo + hi) / 2
    if min(abs(lo.y), abs(hi.y)) > 3.1 and lo.y * hi.y > 0:
        return "Outer" + side(c.y)
    if c.z < -0.6 and hi.z < -0.4 and (c.x > 1.4 or abs(c.y) > 0.3):      # not the exhaust, not the antenna under the belly
        return "GearNose" if c.x > 0.8 else "Gear" + side(c.y)
    if c.x < -4.2 and hi.z < 0.45 and abs(c.y) > 0.5:
        return "Stab" + side(c.y)
    if c.x < -4.2 and lo.x > -5.7 and (hi.z > 1.4 or lo.z > 0.9):
        return "Fin"
    return "Body"


def slot(ob_mats, bm_mats, name):
    if name not in bm_mats:
        bm_mats.append(name)
    return bm_mats.index(name)


def strip(bm, pts_a, pts_b, mat):
    """Thin sheet between two point rows, visible from both sides."""
    for flip in (False, True):
        a = [bm.verts.new(p) for p in pts_a]
        b = [bm.verts.new(p) for p in pts_b]
        for i in range(len(a) - 1):
            q = (a[i], a[i + 1], b[i + 1], b[i])
            look(bm, [bm.faces.new(tuple(reversed(q)) if flip else q)], mat)


def box(bm, lo, hi, mat):
    vs = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    for v in vs:
        v.co = Vector(((lo[k] + hi[k]) / 2 + v.co[k] * (hi[k] - lo[k])) for k in range(3))
    look(bm, {f for v in vs for f in v.link_faces}, mat)


def torn_wing_end(bm, s, y, direction, metal, paint):
    """Spars and torn skin that stick out of a wing cut at span y; hidden inside the neighbour while the wing is whole."""
    le, ch, z = wing_station(y)
    half = lambda fx: 5 * 0.12 * (0.2969 * math.sqrt(fx) - 0.126 * fx - 0.3516 * fx ** 2 + 0.2843 * fx ** 3 - 0.1036 * fx ** 4) * ch
    for fx, length in ((0.27, 0.24), (0.62, 0.15)):
        x, h = le - fx * ch, half(fx) * 0.75
        ya, yb = sorted((s * (y - direction * 0.02), s * (y + direction * length)))
        box(bm, (x - 0.012, ya, z - h), (x + 0.012, yb, z - h * 0.55), metal)
        box(bm, (x - 0.012, ya, z + h * 0.55), (x + 0.012, yb, z + h), metal)
        box(bm, (x - 0.004, ya, z - h), (x + 0.004, s * (y + direction * length * 0.6) if s * direction > 0 else yb, z + h), metal)
    for sgn in (1, -1):
        root, tip = [], []
        n = 22
        for i in range(n + 1):
            fx = 0.02 + 0.68 * i / n
            h = half(fx) * 0.93 * sgn
            reach = random.uniform(0.01, 0.13) if i % 2 else random.uniform(0.0, 0.03)
            root.append(Vector((le - fx * ch, s * (y - direction * 0.01), z + h)))
            tip.append(Vector((le - fx * ch, s * (y + direction * reach), z + h * random.uniform(0.6, 0.98))))
        strip(bm, root, tip, metal if sgn < 0 else paint)


def dark_caps(bm, s, y, dark):
    for f in bm.faces:
        if abs(f.normal.y) > 0.95 and all(abs(v.co.y - s * y) < 0.01 for v in f.verts):
            look(bm, [f], dark)


def cut(bm, s, y, keep_outer):
    """Cuts at span y and closes the end."""
    no = Vector((0, s, 0))
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, s * y, 0), plane_no=no,
                               clear_outer=not keep_outer, clear_inner=keep_outer)
    edges = [e for e in r["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if edges:
        bmesh.ops.contextual_create(bm, geom=edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def dent_wing(src, s, y0, y1, metal):
    """The same wing piece after something hit its leading edge."""
    bm = src.copy()
    y = y0 + 0.06
    while y < y1 - 0.03:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, s * y, 0), plane_no=(0, 1, 0))
        y += 0.06
    yc = y0 + (y1 - y0) * 0.5
    for v in bm.verts:
        ya = abs(v.co.y)
        if ya < y0 + 0.02 or ya > 5.52:
            continue
        le, ch, z = wing_station(ya)
        fx = (le - v.co.x) / ch
        if fx > 0.42:
            continue
        w = max(0.0, 1 - max(fx, 0) / 0.42) ** 1.3
        deep = 0.30 * math.exp(-((ya - yc) / 0.17) ** 2) + 0.12 * math.exp(-((ya - yc - 0.36) / 0.10) ** 2)
        n = noise.noise(Vector((ya * 9.0, fx * 7.0, s * 3.1)))
        v.co.x -= w * (deep + 0.035 * abs(n))
        v.co.z += w * (0.05 * n * (0.35 + deep * 5) - 0.10 * deep)
    for f in bm.faces:
        c = f.calc_center_median()
        le, ch, _ = wing_station(abs(c.y))
        if (le - c.x) / ch < 0.34 and abs(abs(c.y) - yc) < 0.20 + 0.08 * noise.noise(c * 11):
            f.material_index = metal
    return bm


def dent_nose(src, metal):
    bm = src.copy()
    for v in bm.verts:
        s = (v.co.x - 1.25) / 1.4
        if s <= 0:
            continue
        s = min(s, 1.0)
        n = noise.noise_vector(v.co * 3.4)
        m = noise.noise_vector(v.co * 9.0)
        v.co.x -= 0.34 * s * s + 0.05 * s * m.x
        v.co.y += s * (0.10 * n.y + 0.035 * m.y) + 0.05 * s * s
        v.co.z += s * (0.09 * n.z + 0.035 * m.z) + 0.10 * s * s
    for f in bm.faces:
        c = f.calc_center_median()
        if c.x > 1.7 and noise.noise(c * 4.2) > 0.30:
            f.material_index = metal
    return bm


def bent_propeller(src):
    """Blades curled back by a ground strike, one torn short. The origin stays at the hub."""
    bm = src.copy()
    for r in [0.30 + 0.05 * i for i in range(14)]:
        for sgn in (1, -1):
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, sgn * r), plane_no=(0, 0, 1))
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, -0.74), plane_no=(0, 0.25, -1), clear_outer=True)
    for v in bm.verts:
        r, sgn = abs(v.co.z), 1 if v.co.z > 0 else -1
        if r < 0.32:
            continue
        k = 2.3 if sgn > 0 else 1.5
        s = r - 0.32
        a = k * s
        v.co.z = sgn * (0.32 + math.sin(a) / k)
        v.co.x -= (1 - math.cos(a)) / k
        v.co.y += sgn * 0.25 * s * s
    return bm


def export(name, bm, mats, loc=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    used = sorted({f.material_index for f in bm.faces})
    for f in bm.faces:
        f.material_index = used.index(f.material_index)
        f.smooth = True
    bm.to_mesh(me)
    if "custom_normal" in me.attributes:
        me.attributes.remove(me.attributes["custom_normal"])
    me.set_sharp_from_angle(angle=math.radians(38))
    # where nothing was moved, the normals of the whole aircraft
    cn = [c.vector.copy() for c in me.corner_normals]
    for p in me.polygons:
        for li in p.loop_indices:
            near = NORMALS.get(tuple(round(k, 4) for k in me.vertices[me.loops[li].vertex_index].co), ())
            n = max(near, key=lambda q: q.dot(p.normal), default=None)
            if n is not None and n.dot(p.normal) > 0.75:
                cn[li] = n
    me.normals_split_custom_set([tuple(v) for v in cn])
    me.color_attributes.active_color = me.color_attributes["Col"]
    ob = bpy.data.objects.new("D_" + name, me)
    bpy.context.collection.objects.link(ob)
    for i in used:
        me.materials.append(bpy.data.materials[mats[i]])
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"SM_CessnaD_{name}.fbx"), use_selection=True,
                             axis_forward="X", axis_up="Z", apply_unit_scale=True, global_scale=1.0,
                             mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR")
    ob.location = loc
    pts = [v.co for v in me.vertices]
    print("CESSNAD", name, len(me.polygons), "tris", [round(min(p[k] for p in pts), 2) for k in range(3)], [round(max(p[k] for p in pts), 2) for k in range(3)])
    return ob


air = bpy.data.objects["Airframe"]
mats = [m.name for m in air.data.materials]
NORMALS = {}
for n_ in ("Airframe", "Elevator", "Lights"):
    d_ = bpy.data.objects[n_].data
    for lp, c_ in zip(d_.loops, d_.corner_normals):
        NORMALS.setdefault(tuple(round(k, 4) for k in d_.vertices[lp.vertex_index].co), []).append(c_.vector.copy())
for extra in ("M_Metal", "M_Parts", "M_Livery"):
    if extra not in mats:
        mats.append(extra)
METAL, DARK, PAINT = mats.index("M_Metal"), mats.index("M_Parts"), mats.index("M_Livery")
parts = split(air, airframe_part)
print("CESSNAD parts", sorted(parts))
objs = {}
for S, s in (("L", 1), ("R", -1)):
    outer = parts.pop("Outer" + S)
    mid, tip = outer.copy(), outer
    cut(mid, s, CUT_TIP, False)
    cut(tip, s, CUT_TIP, True)
    mid_dent, tip_dent = dent_wing(mid, s, CUT_OUTER, CUT_TIP, METAL), dent_wing(tip, s, CUT_TIP, 5.5, METAL)
    for b in (mid, mid_dent):
        dark_caps(b, s, CUT_OUTER, DARK)
        dark_caps(b, s, CUT_TIP, DARK)
        torn_wing_end(b, s, CUT_TIP, 1, METAL, PAINT)
    for b in (tip, tip_dent):
        dark_caps(b, s, CUT_TIP, DARK)
    dark_caps(parts["Body"], s, CUT_OUTER, DARK)
    torn_wing_end(parts["Body"], s, CUT_OUTER, 1, METAL, PAINT)
    for n_, b in (("WingMid", mid), ("WingTip", tip), ("WingMidDent", mid_dent), ("WingTipDent", tip_dent)):
        objs[n_ + S] = export(n_ + S, b, mats)
    # what is left of the undercarriage leg and of the tailplane
    box(parts["Body"], (-0.40, min(s * 0.44, s * 0.60), -0.60), (-0.30, max(s * 0.44, s * 0.60), -0.50), METAL)
    box(parts["Body"], (-4.95, min(s * 0.04, s * 0.17), 0.285), (-4.90, max(s * 0.04, s * 0.17), 0.315), METAL)
box(parts["Body"], (1.60, -0.03, -0.66), (1.66, 0.03, -0.45), METAL)
box(parts["Body"], (-4.98, -0.012, 0.30), (-4.93, 0.012, 0.52), METAL)
parts["BodyDent"] = dent_nose(parts["Body"], METAL)
for n_, b in parts.items():
    objs[n_] = export(n_, b, mats)

for src, fn in (("Elevator", lambda lo, hi: "Elevator" + side((lo.y + hi.y) / 2)),
                ("Lights", lambda lo, hi: "LightsTip" + side(lo.y) if min(abs(lo.y), abs(hi.y)) > 5 else "LightsFin" if lo.z > 1.4 else "LightsBody")):
    o = bpy.data.objects[src]
    for n_, b in split(o, fn).items():
        objs[n_] = export(n_, b, [m.name for m in o.data.materials], o.location if src == "Elevator" else (0, 0, 0))
prop = bpy.data.objects["Propeller"]
b = bmesh.new()
b.from_mesh(prop.data)
objs["PropellerBent"] = export("PropellerBent", bent_propeller(b), [m.name for m in prop.data.materials], prop.location)

# preview: a wreck with every kind of damage
show = {"BodyDent", "WingMidL", "LightsBody", "WingMidDentR", "WingTipDentR", "GearR", "StabL", "ElevatorL", "Fin", "PropellerBent"}
for o in bpy.data.objects:
    if o.type == "MESH":
        keep = o.name[2:] in show if o.name.startswith("D_") else o.name in ("FlapL", "FlapR", "AileronR", "Rudder")
        o.hide_render = not keep
scene = bpy.context.scene
cam = bpy.data.objects.new("DamageCam", bpy.data.cameras.new("DamageCam"))
scene.collection.objects.link(cam)
scene.camera = cam
sun = bpy.data.objects.new("DamageSun", bpy.data.lights.new("DamageSun", "SUN"))
sun.rotation_euler = (math.radians(35), math.radians(25), 0)
sun.data.energy = 4
scene.collection.objects.link(sun)
scene.world = bpy.data.worlds.new("DamageWorld")
scene.world.color = (0.5, 0.65, 0.85)
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
bpy.context.scene.render.image_settings.file_format = "PNG"
for i, (loc, target) in enumerate((((8.0, 7.0, 3.2), (0.0, 0.6, 0.2)), ((6.5, -8.5, 3.4), (-0.3, -1.6, 0.4)))):
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.render.filepath = os.path.join(OUT, f"preview_damage_{i}.png")
    bpy.ops.render.render(write_still=True)
print("CESSNAD_DONE", OUT)
