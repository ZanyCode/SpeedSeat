"""Weapons and hands of the fight on foot (Tools/dev/FOOT.md): made-up toys of wood, brass and tin, no real makers.

    blender -b -P Tools/build_foot_models.py -- [--render]

Metres, origin at the grip, barrel to +x, up +z, the sights 9.2 cm (blunderbuss 10.4 cm) above the origin: UFootFight::ShowHands puts them before
the eye. No textures: colour in the vertices (alpha = open sky, baked), UV0 = (metal, roughness). Writes Tools/out/foot/<name>.fbx;
Content/Python/import_foot_models.py brings them to /Game/Flight/Fort/Foot.
"""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "foot")
V = Vector
WOOD, DARKWOOD, STEEL, BRASS, TIN = ((.23, .085, .028), 0, .42), ((.10, .036, .014), 0, .5), ((.085, .09, .10), .9, .38), ((.72, .43, .13), 1, .26), ((.30, .31, .32), 1, .36)
GLOVE, SEAM, CUFF, SLEEVE = ((.20, .085, .032), 0, .62), ((.09, .036, .015), 0, .7), ((.42, .33, .19), 0, .85), ((.17, .15, .085), 0, .9)
RED, OLIVE, HUSK, ROPE = ((.52, .035, .02), .1, .38), ((.13, .14, .06), .1, .6), ((.095, .043, .018), 0, .85), ((.50, .38, .20), 0, .9)
PARTS = []


def add(bm, mat, smooth=True):
    me = bpy.data.meshes.new("part")
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("part", me)
    bpy.context.collection.objects.link(o)
    for p in me.polygons:
        p.use_smooth = smooth
    o["mat"] = [*mat[0], mat[1], mat[2]]
    PARTS.append(o)
    return o


def apply(o):
    bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    return o


def box(c, s, mat, bevel=.004, rot=(0, 0, 0), taper=1.0, seg=2):
    """taper: size of the +x end"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        k = taper if v.co.x > 0 else 1.0
        v.co = V((v.co.x * s[0], v.co.y * s[1] * k, v.co.z * s[2] * k))
    M = Matrix.Translation(c) @ Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(-rot[1]), 4, "Y") @ Matrix.Rotation(math.radians(rot[0]), 4, "X")
    bm.transform(M)
    o = add(bm, mat)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.harden_normals = bevel, seg, False
    return apply(o)


def lathe(profile, mat, a=(0, 0, 0), way=(1, 0, 0), n=20, closed=True):
    """profile = (along, radius) turned about the line from a along way"""
    d = V(way).normalized()
    R = d.to_track_quat("X", "Z").to_matrix()
    bm = bmesh.new()
    rings = [[bm.verts.new(V(a) + R @ V((x, r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)))) for i in range(n)] for x, r in profile]
    for p, q in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((p[i], p[(i + 1) % n], q[(i + 1) % n], q[i]))
    if closed:
        for r in (rings[0][::-1], rings[-1]):
            bm.faces.new(r)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = add(bm, mat)
    e = o.modifiers.new("e", "EDGE_SPLIT")
    e.split_angle = math.radians(38)
    return apply(o)


def rod(a, b, r, mat, r2=None, n=16):
    a, b = V(a), V(b)
    L = (b - a).length
    c = min(r, r2 or r) * .15
    return lathe([(0, r - c), (c, r), (L - c, r2 or r), (L, (r2 or r) - c)], mat, a, b - a, n)


def blob(caps, mat, voxel=.0032, tris=2200):
    """capsules (points, radii) melted into one skin"""
    bm = bmesh.new()
    for pts, rs in caps:
        for (a, r), (b, q) in zip(zip(pts, rs), list(zip(pts, rs))[1:]):
            a, b = V(a), V(b)
            n = max(2, int((b - a).length / (min(r, q) * .4)) + 1)
            for i in range(n + 1):
                t = i / n
                bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r + (q - r) * t, matrix=Matrix.Translation(a.lerp(b, t)))
    o = add(bm, mat)
    m = o.modifiers.new("r", "REMESH")
    m.mode, m.voxel_size = "VOXEL", voxel
    s = o.modifiers.new("s", "SMOOTH")
    s.factor, s.iterations = .5, 5
    apply(o)
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    d = o.modifiers.new("d", "DECIMATE")
    d.ratio = min(1, tris / n)
    apply(o)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def forearm(wrist, elbow, r=.036):
    """cuff of the glove, then the sleeve with its folds"""
    w, e = V(wrist), V(elbow)
    d = (e - w).normalized()
    lathe([(-.008, r * .80), (.0, r * 1.0), (.018, r * 1.08), (.036, r * 1.12), (.040, r * 1.04)], CUFF, w, d, 20)
    L = (e - w).length
    p = [(.030, r * .98)]
    for i in range(1, 12):
        t = i / 11
        p.append((.030 + (L - .03) * t, r * (1.06 + .55 * t + .05 * math.sin(i * 2.4))))
    lathe(p, SLEEVE, w, d, 20)


def right_hand(grip=0.0):
    """round a pistol grip at the origin that is `grip` radians steep, the first finger at the trigger"""
    s = lambda z: -.34 * (-z)      # noqa: E731  the grip leans back towards its end
    caps = [([(-.030 + s(-.012), -.012, -.004), (-.034 + s(-.045), -.020, -.045), (-.030 + s(-.08), -.018, -.082)], (.020, .022, .019))]
    for k in range(3):
        z = -.030 - .0205 * k
        x = s(z)
        caps.append(([(x - .026, -.026, z), (x + .008, -.034, z), (x + .034, -.018, z), (x + .032, .008, z), (x + .012, .024, z)], (.013, .0115, .0110, .0105, .0095)))
    caps.append(([(-.026, -.026, -.010), (.016, -.031, -.004), (.050, -.027, .002), (.062, -.012, .002)], (.0125, .011, .0100, .009)))
    caps.append(([(-.036, -.004, -.006), (-.012, .024, .010), (.022, .027, .010)], (.015, .0125, .0105)))
    caps.append(([(-.036 + s(-.05), -.022, -.055), (-.075, -.038, -.092)], (.022, .027)))
    blob(caps, GLOVE)
    box((-.040, -.040, -.040), (.030, .004, .034), SEAM, .0015, (0, 18, -8))
    forearm((-.070, -.036, -.088), (-.34, -.13, -.27))


def left_hand(x0, z0, r):
    """from below round a barrel of radius r at height z0"""
    caps = [([(x0 - .030, .016, z0 - r - .014), (x0 + .034, .016, z0 - r - .014)], (.018, .018))]
    q = r + .009
    for k in range(4):
        x = x0 - .030 + .0215 * k
        caps.append(([(x, .010, z0 - q - .004), (x + .002, -.6 * q - .004, z0 - .86 * q), (x + .004, -q - .003, z0 - .05 * q), (x + .004, -.78 * q, z0 + .66 * q)], (.013, .0115, .0108, .0095)))
    caps.append(([(x0 - .030, .022, z0 - r - .010), (x0 - .012, q + .006, z0 - .3 * q), (x0 + .014, q + .001, z0 + .5 * q)], (.016, .0125, .0105)))
    caps.append(([(x0 - .02, .020, z0 - r - .018), (x0 - .078, .046, z0 - r - .046)], (.021, .026)))
    blob(caps, GLOVE)
    forearm((x0 - .072, .044, z0 - r - .043), (x0 - .36, .20, z0 - r - .20))


def pistol_grip(mat=DARKWOOD):
    box((-.016, 0, -.045), (.032, .030, .100), mat, .010, (0, -19, 0), seg=3)
    # the bow round the trigger
    for a, b in (((.012, 0, -.024), (.052, 0, -.028)), ((.052, 0, -.028), (.066, 0, .000))):
        rod(a, b, .0032, STEEL, n=8)
    box((.038, 0, -.008), (.005, .006, .024), BRASS, .001, (0, 14, 0))


def rifle(hands=True, red=False):
    """Knatterbüchse: a drum below, a jacket with holes round the barrel, a wooden stock"""
    body = RED if red else OLIVE
    box((.075, 0, .034), (.235, .046, .058), body, .007, seg=3)
    box((.075, 0, .064), (.200, .030, .012), STEEL, .004)
    box((.105, -.0235, .040), (.078, .004, .020), STEEL, .001)               # window for the shells
    rod((.055, -.022, .048), (.055, -.048, .048), .0055, BRASS, n=12)         # cocking knob
    rod((.055, -.044, .048), (.055, -.058, .048), .0085, BRASS, n=14)
    lathe([(-.026, .046), (-.022, .052), (.022, .052), (.026, .046)], STEEL, (.118, 0, -.036), (0, 1, 0), 28)      # drum
    lathe([(-.030, .018), (-.026, .020), (.026, .020), (.030, .018)], BRASS, (.118, 0, -.036), (0, 1, 0), 18)
    for i in range(8):
        a = i * math.pi / 4
        rod((.118 + .036 * math.cos(a), -.028, -.036 + .036 * math.sin(a)), (.118 + .036 * math.cos(a), .028, -.036 + .036 * math.sin(a)), .0042, BRASS, n=8)
    box((.262, 0, .020), (.150, .042, .034), WOOD, .013, (0, 0, 0), .86, 3)      # fore-end
    rod((.185, 0, .046), (.445, 0, .046), .0165, STEEL, n=20)                 # jacket
    for x in range(6):
        for s in (-1, 1):
            rod((.225 + .034 * x, s * .0145, .052), (.225 + .034 * x, s * .0172, .053), .0062, ((.012, .012, .014), .3, .7), n=10)
    rod((.44, 0, .046), (.505, 0, .046), .0095, STEEL, n=16)
    lathe([(0, .012), (.004, .0165), (.034, .0185), (.040, .015), (.040, .008), (.012, .007)], BRASS, (.495, 0, .046), (1, 0, 0), 20, False)      # mouth
    # sights: ring at the back, post in a ring in front
    box((-.012, 0, .074), (.016, .018, .014), STEEL, .003)
    for x, r in ((-.012, .0085), (.425, .0100)):
        n = 14
        for i in range(n):
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            rod((x, r * math.cos(a), .092 + r * math.sin(a)), (x, r * math.cos(b), .092 + r * math.sin(b)), .0019, STEEL, n=6)
    box((.425, 0, .071), (.012, .008, .024), STEEL, .002)
    rod((.425, 0, .080), (.425, 0, .0915), .0013, STEEL, n=6)
    lathe([(-.0016, .0008), (0, .0022), (.0016, .0008)], ((1, .5, .1), 0, .4), (.4235, 0, .092), (1, 0, 0), 8)
    # stock
    box((-.085, 0, .030), (.110, .032, .038), WOOD, .010, (0, 6, 0), 1.0, 3)
    box((-.205, 0, .012), (.170, .040, .082), WOOD, .013, (0, 7, 0), .60, 3)
    box((-.292, 0, .002), (.012, .043, .098), BRASS, .004, (0, 7, 0))
    pistol_grip()
    if hands:
        right_hand()
        left_hand(.262, .020, .020)


def blunderbuss():
    """Donnerbüchse: a brass trumpet on much wood"""
    lathe([(0, .021), (.02, .0235), (.10, .020), (.115, .023), (.125, .020), (.27, .0195), (.34, .0245), (.40, .036), (.435, .050), (.445, .052), (.445, .046), (.40, .029), (.33, .018), (.20, .014)], BRASS, (.045, 0, .052), (1, 0, 0), 32, False)
    for x in (.060, .160, .300):
        lathe([(-.008, .0262), (-.005, .0285), (.005, .0285), (.008, .0262)], STEEL, (x, 0, .050), (1, 0, 0), 24)
    box((.205, 0, .026), (.250, .046, .040), WOOD, .014, (0, 0, 0), .84, 3)
    box((.030, 0, .040), (.110, .046, .056), WOOD, .012, seg=3)
    box((.028, -.024, .044), (.078, .005, .034), BRASS, .003)                 # lock
    box((.020, -.032, .070), (.012, .010, .046), STEEL, .004, (0, 24, 0))       # hammer
    lathe([(-.008, .006), (-.004, .009), (.004, .009), (.008, .006)], STEEL, (.028, -.032, .092), (.4, 0, 1), 12)
    box((-.085, 0, .026), (.140, .036, .046), WOOD, .013, (0, 9, 0), 1.0, 3)
    box((-.215, 0, -.002), (.170, .044, .100), WOOD, .016, (0, 10, 0), .52, 3)
    box((-.300, 0, -.016), (.010, .047, .114), BRASS, .004, (0, 10, 0))
    box((.012, 0, .084), (.012, .026, .022), STEEL, .003)                      # notch
    box((.012, 0, .098), (.014, .008, .016), ((.02, .02, .022), .3, .7), .001)
    rod((.482, 0, .098), (.482, 0, .1035), .0028, BRASS, n=8)
    lathe([(-.004, .002), (0, .0042), (.004, .002)], BRASS, (.482, 0, .104), (1, 0, 0), 10)
    pistol_grip(WOOD)
    right_hand()
    left_hand(.232, .026, .024)


def coconut(at=(0, 0, 0)):
    a = V(at)
    rnd = random.Random(4)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=.066)
    for v in bm.verts:
        n = v.co.normalized()
        v.co = V((v.co.x, v.co.y, v.co.z * 1.13)) * (1 + .018 * math.sin(n.x * 23 + n.z * 5) * math.sin(n.y * 19) + .010 * rnd.uniform(-1, 1)) + a
    add(bm, HUSK)
    for x, y in ((.030, .012), (.030, -.012), (.040, 0)):                       # the three eyes: a surprised face
        d = V((x, y, .012 if y else -.008)) * 1.0
        d = V((.062, y * 1.7, .018 if y else -.014)).normalized()
        lathe([(-.003, .0085), (.002, .007), (.0021, .001)], ((.012, .006, .004), 0, .5), a + d * .0665, d, 12)
    for z in (.034, .040):
        lathe([(-.003, .0585 - (z - .034) * .8), (0, .0625 - (z - .034) * .8), (.003, .0585 - (z - .034) * .8)], ROPE, a + V((0, 0, z)), (0, 0, 1), 28)
    p = [a + V(q) for q in ((0, 0, .070), (.002, .003, .088), (.010, .006, .102), (.021, .004, .110))]
    for u, w in zip(p, p[1:]):
        rod(u, w, .0036, ROPE, n=8)
    lathe([(-.003, .002), (.001, .0055), (.006, .002)], ((1, .30, .04), 0, .4), p[-1], (1, 0, .4), 8)


def coconut_hand():
    coconut()
    caps = [([(-.040, -.030, -.058), (-.005, -.012, -.078)], (.023, .022)), ([(-.045, -.03, -.06), (-.085, -.045, -.105)], (.023, .027))]
    for k, y in enumerate((-.050, -.024, .002, .026)):
        caps.append(([(-.012, y * .55 - .01, -.074), (.030, y * .9, -.074), (.066, y, -.045), (.079, y, -.010)], (.0135, .012, .011, .0098)))
    caps.append(([(-.045, -.028, -.055), (-.072, .012, -.030), (-.070, .030, .004)], (.016, .013, .0108)))
    blob(caps, GLOVE)
    forearm((-.080, -.043, -.100), (-.28, -.12, -.30))


def helmet():
    prof = [(0, .001), (.004, .036), (.020, .075), (.045, .104), (.078, .122), (.108, .128), (.128, .134), (.131, .138), (.133, .133), (.108, .122), (.045, .098), (.012, .050), (.010, .001)]
    o = lathe(prof, OLIVE, (0, 0, .085), (0, 0, -1), 30, False)
    for v in o.data.vertices:
        v.co.x *= 1.10
        v.co.y *= .94
    lathe([(-.006, .1295), (0, .1335), (.006, .1315)], ((.24, .19, .10), 0, .85), (0, 0, -.018), (0, 0, -1), 30, False)
    for v in PARTS[-1].data.vertices:
        v.co.x *= 1.10
        v.co.y *= .94


def finish(name, dirt=.05):
    """one mesh with colours, baked open sky and UV0 = (metal, roughness)"""
    for o in PARTS:
        me = o.data
        c = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        uv = me.uv_layers.new(name="UV")
        r, g, b, metal, rough = o["mat"]
        c.data.foreach_set("color", [r, g, b, 1.0] * len(me.loops))
        uv.data.foreach_set("uv", [metal, rough] * len(me.loops))
    bpy.ops.object.select_all(action="DESELECT")
    for o in PARTS:
        o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    PARTS.clear()
    o.name = o.data.name = name
    t = o.modifiers.new("t", "TRIANGULATE")
    t.keep_custom_normals = True
    apply(o)
    me = o.data
    me.materials.clear()
    me.materials.append(bpy.data.materials.get("Foot") or bpy.data.materials.new("Foot"))
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    rnd = random.Random(1)
    rays = [V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() for _ in range(40)]
    sky = []
    for v in me.vertices:
        n, open_ = v.normal, 0.0
        for d in rays:
            d = d if d.dot(n) > 0 else -d
            h = tree.ray_cast(v.co + n * .0015, d, dirt * 1.6)
            open_ += 1.0 if h[0] is None else min(1.0, h[3] / (dirt * 1.6))
        sky.append(open_ / len(rays))
    col = me.color_attributes["Col"].data
    for i, l in enumerate(me.loops):
        a = .25 + .75 * sky[l.vertex_index] ** 1.3
        q = col[i].color
        col[i].color = (q[0], q[1], q[2], a)
    print("STEP", name, len(me.polygons), "triangles", [round(x, 3) for x in o.dimensions], flush=True)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True, colors_type="LINEAR", mesh_smooth_type="OFF", use_triangles=True, add_leaf_bones=False, bake_anim=False)
    return o


def thin(tris):
    """for those far away"""
    for o in PARTS:
        d = o.modifiers.new("d", "DECIMATE")
        d.ratio = tris
        apply(o)


def render(objs):
    sc = bpy.context.scene
    m = bpy.data.materials["Foot"]
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    c, u, s = N.new("ShaderNodeVertexColor"), N.new("ShaderNodeUVMap"), N.new("ShaderNodeSeparateXYZ")
    k = N.new("ShaderNodeVectorMath")
    k.operation = "SCALE"
    c.layer_name = "Col"
    L.new(c.outputs[0], k.inputs[0]), L.new(c.outputs["Alpha"], k.inputs["Scale"]), L.new(k.outputs[0], b.inputs["Base Color"])
    L.new(u.outputs[0], s.inputs[0]), L.new(s.outputs[0], b.inputs["Metallic"]), L.new(s.outputs[1], b.inputs["Roughness"])
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (.45, .6, .8, 1)
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    sun.data.energy, sun.rotation_euler = 4, (.6, -.5, .4)
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.sensor_fit, cam.data.angle, cam.data.clip_start = "HORIZONTAL", math.radians(80), .02
    sc.render.resolution_x, sc.render.resolution_y = 960, 540
    sc.view_settings.view_transform = "Standard"
    # as in the game (from the eye), through the sights, and from the side
    views = {"hip": (V((-.34, .13, .15)), V((1, 0, 0))), "aim": (V((-.30, 0, .092)), V((1, 0, 0))), "side": (V((.12, -.75, .25)), V((0, .75, -.25))), "left": (V((.0, .70, .22)), V((.12, -.70, -.22)))}
    for o in objs:
        for q in objs:
            q.hide_render = q is not o
        for n, (at, way) in views.items():
            if "Blunder" in o.name and n == "aim":
                at = V((-.30, 0, .104))
            if "Hand" not in o.name and n in ("hip", "aim"):
                continue
            cam.location, cam.rotation_euler = at, way.to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(OUT, f"{o.name}_{n}.png")
            bpy.ops.render.render(write_still=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    done = []
    rifle()
    done.append(finish("SM_FootRifleHands"))
    blunderbuss()
    done.append(finish("SM_FootBlunderHands"))
    coconut_hand()
    done.append(finish("SM_FootCoconutHand"))
    rifle(False, True)
    thin(.30)
    done.append(finish("SM_FootGun"))
    coconut()
    thin(.35)
    done.append(finish("SM_FootCoconut"))
    helmet()
    done.append(finish("SM_FootHelmet"))
    if "--render" in sys.argv:
        render(done)


main()
