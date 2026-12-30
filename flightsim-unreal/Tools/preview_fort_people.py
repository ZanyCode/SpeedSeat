"""Pictures of the finished garrison figures as the game shows them (same bones texture, four bones per point), without Unreal.

    blender -b -P Tools/preview_fort_people.py -- out.png figure[@lod]:clip[:row[:gear[:yaw]]] ... [--cam=x,y,z,tx,ty,tz,fov] [--step=1.0] [--size=1600x700]
row: number inside the clip, or * for all of them.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

OUT = os.environ.get("FORT_PEOPLE_OUT") or os.path.join(HERE, "out", "fort_people")
args = sys.argv[sys.argv.index("--") + 1:]
opt = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "1") for a in args if a.startswith("--"))
args = [a for a in args if not a.startswith("--")]
_j = os.path.join(OUT, "clips.json")                          # a trial build beside the real one brings its own table
INFO = json.load(open(_j if os.path.exists(_j) else os.path.join(HERE, "fort_people.json"), encoding="utf-8"))
C0 = np.array((0.0, 0.0, 1.0))
bpy.ops.wm.read_factory_settings(use_empty=True)
CACHE = {}


def material(name, cut, info, tex="", gear=False):
    k = f"{name}{cut}{gear}"
    m = bpy.data.materials.get(k)
    if m:
        return m
    m = bpy.data.materials.new(k)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    t = N.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(OUT, f"T_{name}_C.png"), check_existing=True)
    t.image.alpha_mode = "CHANNEL_PACKED"
    vc = N.new("ShaderNodeVertexColor")
    vc.layer_name = "Tint"

    def mul(x, y):
        k = N.new("ShaderNodeMix")
        k.data_type, k.blend_type = "RGBA", "MULTIPLY"
        k.inputs[0].default_value = 1
        L.new(x, k.inputs[6]), L.new(y, k.inputs[7])
        return k.outputs[2]
    n = N.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(os.path.join(OUT, f"T_{name}_N.png"), check_existing=True)
    n.image.colorspace_settings.name = "Non-Color"
    sp = N.new("ShaderNodeSeparateColor")
    L.new(n.outputs[0], sp.inputs[0])
    co = N.new("ShaderNodeCombineColor")
    co.inputs[2].default_value = 1
    L.new(sp.outputs[0], co.inputs[0]), L.new(sp.outputs[1], co.inputs[1])
    nm = N.new("ShaderNodeNormalMap")
    nm.uv_map = "Atlas"
    L.new(co.outputs[0], nm.inputs["Color"])
    L.new(nm.outputs[0], b.inputs["Normal"])
    c = mul(t.outputs[0], vc.outputs[0])
    L.new(c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = .75
    if cut:
        L.new(t.outputs[1], b.inputs["Alpha"])
    return m


def load(name, lod):
    if (name, lod) in CACHE:
        return CACHE[name, lod]
    have = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name + (f"_lod{lod}" if lod else "") + ".fbx"))
    ob = next(o for o in bpy.data.objects if o not in have and o.type == "MESH")
    me = ob.data
    X = np.array([tuple(ob.matrix_world @ v.co) for v in me.vertices])
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    uv = {}
    for k in ("Bone0", "Bone1", "Gear"):
        q = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[k].data.foreach_get("uv", q)
        q = q.reshape(-1, 2)
        a = np.zeros((len(X), 2))
        a[vi] = q
        a[:, 1] = 1 - a[:, 1]
        uv[k] = a
    E = np.concatenate([uv["Bone0"], uv["Bone1"]], 1)
    ix = np.floor(E + 1e-4).astype(int)
    w = np.maximum(E - ix, 0)
    w /= w.sum(1, keepdims=True)
    info = json.load(open(os.path.join(OUT, name + ".json")))
    c = np.empty(len(me.loops) * 4, np.float32)
    at = me.color_attributes[0]
    at.data.foreach_get("color", c)
    c = c.reshape(-1, 4)
    slots = [m.name.split(".")[0] for m in me.materials]
    CACHE[name, lod] = (ob, X, ix, w, uv["Gear"], info, c, slots, np.load(os.path.join(OUT, f"T_{name}_B.npy")))
    ob.hide_render = True
    return CACHE[name, lod]


def face(P, code, look, F):
    """the same as MOVE in import_fort_people.py, without visitor and blinking (--blink shuts the lids, --mouth opens the mouth)"""
    P = P.copy()
    kind, w = np.floor(code + 1e-4).astype(int), code - np.floor(code + 1e-4)
    yaw, pitch, mouth, vis = (float(v) for v in look)
    shut = max(float(opt.get("blink", 0)), -vis if vis < 0 else 0)
    mouth = float(opt["mouth"]) if "mouth" in opt else mouth - 1 if mouth > 1 else abs(mouth) * .5

    def turn(i, c, down, left):
        q = P[i] - (np.array(c) - C0)
        x, z = q[:, 0] * np.cos(down) + q[:, 2] * np.sin(down), q[:, 2] * np.cos(down) - q[:, 0] * np.sin(down)
        P[i] = np.array(c) - C0 + np.stack([x * math.cos(left) - q[:, 1] * math.sin(left), x * math.sin(left) + q[:, 1] * math.cos(left), z], 1)
    for s in (0, 1):
        turn(kind == 1 + s, F["eyes"][s], pitch, yaw)
        i = kind == 3 + s
        turn(i, F["eyes"][s], w[i] / .99 * (max(pitch, -.2) * .6 * (1 - shut) + math.radians(F["shut"][s]) * shut), 0)
    i = kind == 5
    turn(i, F["jaw"], w[i] / .99 * math.radians(7) * mouth, 0)
    return P


def put(name, lod, row, gear, x, yaw, tints=None):
    ob, X, ix, w, G, info, c, slots, A = load(name, lod)
    look, M = A[row, -1], A[row, :-1].reshape(-1, 3, 4)
    G, P = G[:, 0].round().astype(int), face(X - C0, G[:, 1], look, info["face"])
    Y = np.einsum("vk,vkij,vj->vi", w, M[ix][:, :, :, :3], P) + np.einsum("vk,vki->vi", w, M[ix][:, :, :, 3]) + C0
    hats = INFO.get("hats", 0)
    off = np.where(G > 0, (gear >> np.maximum(G - 1, 0)) & 1 == 0, np.where(G < 0, bool(gear & hats), False))
    Y[off] = (0, 0, 1)
    me = ob.data.copy()
    a = math.radians(yaw)
    R = np.array(((math.cos(a), -math.sin(a), 0), (math.sin(a), math.cos(a), 0), (0, 0, 1)))
    Y = Y @ R.T + np.array(x)
    me.vertices.foreach_set("co", Y.astype(np.float32).ravel())
    top, low = tints or (info.get("top", (.2, .2, .2)), info.get("low", (.2, .2, .2)))
    k = info.get("gain", 2.0)
    col = np.ones_like(c)
    col[:, :3] = (1 + (k * np.array(top) - 1) * c[:, :1]) * (1 + (k * np.array(low) - 1) * c[:, 1:2])
    t = me.color_attributes.new("Tint", "FLOAT_COLOR", "CORNER")
    t.data.foreach_set("color", col.astype(np.float32).ravel())
    for i, s in enumerate(slots):
        if s == "Shade":
            continue
        me.materials[i] = (material("fort_gear" if s == "Gear" else name, s == "Cut", info, gear=s == "Gear"))
    try:
        me.free_normals_split()
    except (AttributeError, RuntimeError):
        pass
    if "custom_normal" in me.attributes:
        me.attributes.remove(me.attributes["custom_normal"])
    o = bpy.data.objects.new("p", me)
    bpy.context.collection.objects.link(o)


step, i = float(opt.get("step", 1.0)), 0
for a in args[1:]:
    q = a.split(":")
    n, lod = (q[0].split("@") + ["0"])[:2]
    cl = INFO["clips"][q[1] if len(q) > 1 else "idle"]
    r = q[2] if len(q) > 2 and q[2] else "0"
    gear = int(q[3], 0) if len(q) > 3 and q[3] else INFO.get("figures", {}).get(n, {}).get("looks", [0])[0]
    yaw = float(q[4]) if len(q) > 4 else float(opt.get("yaw", 0))
    for k in range(cl["frames"]) if r == "*" else [int(r)]:
        put(n, int(lod), cl["row"] + k, gear, (0, i * step, 0), yaw)
        i += 1


def slab(pts, x0=None, col=(.35, .37, .35)):
    """a piece of furniture for the hands: outline in (x, z), stretched along y"""
    ya, yb = x0 or (-.7, .7)
    n = len(pts)
    me = bpy.data.meshes.new("f")
    me.from_pydata([(x, ya, z) for x, z in pts] + [(x, yb, z) for x, z in pts], [], [list(range(n))[::-1], list(range(n, 2 * n))] + [[j, (j + 1) % n, (j + 1) % n + n, j + n] for j in range(n)])
    m = bpy.data.materials.new("f")
    m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*col, 1)
    me.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new("f", me))


box = lambda a, b, z0, z1, y, c=(.35, .37, .35): slab([(a, z0), (b, z0), (b, z1), (a, z1)], y, c)      # noqa: E731
fur = opt.get("set", "")                                       # the furniture of the clip, for the first figure
if fur == "console":
    slab([(.41, .70), (.44, .80), (.81, .90), (.98, 1.38), (1.31, 1.38), (1.31, 0), (.74, 0), (.74, .68)], (-.95, .95))
    slab([(.48, .814), (.76, .890), (.76, .894), (.48, .818)], (-.35, .05), (.03, .03, .03))
    slab([(.86, 1.06), (.93, 1.25), (.925, 1.25), (.855, 1.06)], (-.40, .10), (0, .4, .1))
    box(-.21, .27, .44, .54, (-.24, .24), (.05, .12, .04)), box(-.275, -.225, .66, 1.06, (-.22, .22), (.05, .12, .04))
elif fur == "table":
    box(.27, 1.17, .72, .76, (-.5, 1.3), (.5, .4, .28)), box(-.15, .15, .42, .46, (-.5, 1.3), (.5, .4, .28))
    if "plate" in opt:
        box(.37, .63, .76, .772, (-.13, .13), (.8, .8, .78)), box(.41, .59, .772, .792, (-.09, .09), (.3, .1, .03))
elif fur == "dj":
    box(.32, 1.12, 0, .95, (-1.4, 1.4), (.4, .3, .2))
    for y in (-.55, .55):
        box(.47, .97, .95, 1.06, (y - .28, y + .28), (.05, .05, .05)), box(.52, .92, 1.06, 1.072, (y - .2, y + .2), (.01, .01, .01))
elif fur == "stove":
    box(.17, .9, 0, .96, (-.9, .9)), box(.40, .70, .96, 1.05, (-.15, .15), (.05, .05, .2))
L = (i - 1) * step
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = int(opt.get("samples", 24))
sc.cycles.use_denoising = True
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "OPTIX"
pr.get_devices()
for d in pr.devices:
    d.use = d.type == "OPTIX"
sc.cycles.device = "CPU" if "cpu" in opt else "GPU"
sc.view_settings.view_transform = "AgX"
w = bpy.data.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.55, .65, .8, 1)
sc.world = w
s = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
s.data.energy, s.data.angle = 4, .03
s.rotation_euler = (math.radians(48), 0, math.radians(125))
sc.collection.objects.link(s)
bpy.ops.mesh.primitive_plane_add(size=60)
g = bpy.data.materials.new("ground")
g.use_nodes = True
next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (.35, .27, .18, 1)
bpy.context.object.data.materials.append(g)
W, H = (int(v) for v in opt.get("size", "1600x700").split("x"))
c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
sc.collection.objects.link(c)
sc.camera = c
if "cam" in opt:
    q = [float(v) for v in opt["cam"].split(",")]
else:
    fov = 24
    d = max(L + 1.4, 2.2 * W / H) / 2 / math.tan(math.radians(fov / 2))
    q = [d, L / 2, 1.3, 0, L / 2, .93, fov]
c.location = q[:3]
c.rotation_euler = (Vector(q[3:6]) - Vector(q[:3])).to_track_quat("-Z", "Y").to_euler()
c.data.angle = math.radians(q[6])
c.data.clip_end = 500
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.filepath = os.path.abspath(args[0])
bpy.ops.render.render(write_still=True)
