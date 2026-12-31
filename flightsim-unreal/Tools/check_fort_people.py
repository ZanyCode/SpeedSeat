"""Do the people of Isla Tormenta touch what they sit on, lean on and work with? Measures instead of judging by eye.

    blender -b -P Tools/check_fort_people.py -- [part of a clip, figure or place ...] [--pic=<folder>]

For every place of Content/Python/fort_people.py the figure is posed in the real model of the room (Tools/out/fort/mesh) through all frames of its clip.
Per part of the body: `in` = how deep it is inside something (cm, worst frame), `gap` = distance to the next surface (cm, nearest and farthest frame).
Good: in < 1.5 (cloth and flesh give way: seat < 4), seat gap < 1, feet gap < 1, hands that work gap < 1.5.
"""
import json
import math
import os
import re
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.environ.get("FORT_PEOPLE_OUT") or os.path.join(HERE, "out", "fort_people")
MESH = os.path.join(HERE, "out", "fort", "mesh")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PROFILE = "--profile" in ARGS                                  # heights of the surfaces before every place instead of the check
HAND = "--hand" in ARGS
FRAME = next((float(a[8:]) for a in ARGS if a.startswith("--frame=")), 0.0)      # which moment of the clip is in the picture, 0 .. 1
PIC = next((a[6:] for a in ARGS if a.startswith("--pic=")), None)
ARGS = [a for a in ARGS if not a.startswith("--")]
ROOMS = {"bunker": ("bunker", "crewrooms"), "pen": ("pen",), "mess": ("mess",), "workshop": ("workshop",), "radome": ("radome",), "store": ("store",), "hq": ("hq",), "tower": ()}
C0 = np.array((0, 0, 1.0))


def people():
    s = open(os.path.join(HERE, "..", "Content", "Python", "fort_people.py"), encoding="utf-8").read()
    i = s.index("CONTROL, MESS")
    ns = {}
    exec(s[i:s.index("\nSKINS")], ns)
    return ns["PEOPLE"]


def furniture():
    """pans and pots: scans that fort_props.py puts there, here as pots of the same size"""
    import fort_buildings_places as P
    r = {"bunker": [], "workshop": []}
    for room, frame in (("crewrooms", "bunker"), ("workshop", "workshop")):
        for n, x, y, z, yaw, s, dx, dy, dz in (t for t in P.ROOM_THINGS.get(room, ()) if len(t) == 9):
            if n in ("pan", "pot"):
                r[frame].append((x, y, z, .5 * min(dx, dy), dz * (.55 if n == "pan" else .8)))
    return r


def tree(room, extra):
    V, F = [], []
    for n in ROOMS[room]:
        f = os.path.join(MESH, n + ".fbx")
        if not os.path.exists(f):
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=f)
        for o in bpy.data.objects:
            if o.type == "MESH" and not o.name.startswith("UCX") and "_lod" not in o.name.lower():
                k = len(V)
                V += [o.matrix_world @ v.co for v in o.data.vertices]
                F += [[k + i for i in p.vertices] for p in o.data.polygons]
    for x, y, z, r, h in extra.get(room, ()):
        k, n = len(V), 16
        for zz in (z, z + h):
            V += [Vector((x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n), zz)) for i in range(n)]
        F += [[k + i, k + (i + 1) % n, k + n + (i + 1) % n, k + n + i] for i in range(n)]
    MODEL[room] = V, F
    return BVHTree.FromPolygons(V, F) if F else None


MODEL = {}


def picture(name, room, Y, faces, at, yaw, hand=None):
    """the pose in its room from the front left and from the right"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    V, F = MODEL[room]
    near = [f for f in F if min((V[i].xy - Vector(at[:2])).length for i in f) < 1.7 and min(V[i].z for i in f) < at[2] + 1.6]
    for n, v, f, col in (("room", V, near, (.55, .60, .50, 1)), ("man", [tuple(q) for q in Y], faces, (.80, .45, .25, 1))):
        me = bpy.data.meshes.new(n)
        me.from_pydata([tuple(q) for q in v], [], f)
        o = bpy.data.objects.new(n, me)
        o.color = col
        sc.collection.objects.link(o)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.lens, cam.data.clip_start = 40, .02
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_cavity, sh.show_backface_culling = "STUDIO", "OBJECT", True, True
    sc.render.resolution_x, sc.render.resolution_y = 640, 560
    for i, d in enumerate((62, -70)):
        a = math.radians(yaw + d)
        fw = math.radians(yaw)
        far = 1.0
        if hand is not None:                                   # --hand: close to the right hand
            far, to = .42, Vector(hand)
        else:
            to = Vector(at) + Vector((.32 * math.cos(fw), .32 * math.sin(fw), .85))
        cam.location = to + Vector((1.55 * math.cos(a), 1.55 * math.sin(a), .55)) * far
        cam.rotation_euler = (to - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(PIC, f"{name}_{i}.png")
        bpy.ops.render.render(write_still=True)


CACHE, FACES = {}, {}


def body(name):
    if name not in CACHE:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name + "_lod1.fbx"))
        ob = [o for o in bpy.data.objects if o.type == "MESH"][0]
        me = ob.data
        X = np.array([tuple(ob.matrix_world @ v.co) for v in me.vertices])
        vi = np.array([l.vertex_index for l in me.loops])
        uv = {}
        for k in ("Bone0", "Bone1", "Gear"):
            q = np.empty(len(me.loops) * 2, np.float32)
            me.uv_layers[k].data.foreach_get("uv", q)
            a = np.zeros((len(X), 2))
            a[vi] = q.reshape(-1, 2)
            a[:, 1] = 1 - a[:, 1]
            uv[k] = a
        E = np.concatenate([uv["Bone0"], uv["Bone1"]], 1)
        ix = np.floor(E + 1e-4).astype(int)
        w = np.maximum(E - ix, 0)
        w /= np.maximum(w.sum(1, keepdims=True), 1e-6)
        me.calc_loop_triangles()
        FACES[name] = [tuple(t.vertices) for t in me.loop_triangles]
        CACHE[name] = X, ix, w, np.round(uv["Gear"][:, 0]).astype(int), np.load(os.path.join(OUT, f"T_{name}_B.npy"))
    return CACHE[name]


def part(b):
    s = "." + b[-1] if b[-2:-1] == "." else ""
    for k, n in (("wrist", "hand"), ("finger", "hand"), ("metacarpal", "hand"), ("lowerarm", "forearm"), ("upperarm", "upperarm"), ("foot", "foot"), ("toe", "foot"), ("lowerleg", "shin")):
        if b.startswith(k):
            return n + s
    if b.startswith("upperleg") or b.startswith(("pelvis", "root", "spine05", "hip")):
        return "seat"
    return "held" if b == "held" else "back" if b.startswith(("spine", "clavicle")) else "head"


def main():
    import people_rb as RB
    J = json.load(open(next(p for p in (os.path.join(OUT, "clips.json"), os.path.join(HERE, "fort_people.json")) if os.path.exists(p)), encoding="utf-8"))
    parts = np.array([part(b) for b in list(RB.NAMES) + ["held"]])
    P = [p for p in people() if not ARGS or any(a in p[:3] for a in ARGS)]
    extra, T = furniture(), {}
    for n in {p[0] for p in P}:
        T[n] = tree(n, extra)
    bad = 0
    os.makedirs(PIC, exist_ok=True) if PIC else None
    for fr, fig, clip, x, y, z, yaw, look, phase, o in P:
        if T[fr] is None:
            continue
        if PROFILE:
            a = math.radians(yaw)
            print(f"CHECK {fr} {fig} {clip} ({x},{y}) z={z}")
            for v in (.30, .15, 0, -.15, -.30):
                r = []
                for u in range(-2, 10):
                    h = T[fr].ray_cast(Vector((x + u * .1 * math.cos(a) - v * math.sin(a), y + u * .1 * math.sin(a) + v * math.cos(a), z + 1.45)), Vector((0, 0, -1)))
                    r.append("  -- " if h[0] is None else f"{h[0].z - z:5.2f}")
                print(f"CHECK   left {v:5.2f} | " + " ".join(r))
            continue
        X, ix, w, G, A = body(fig)
        c = J["clips"][clip]
        bits = sum(J["gear"][q] for q in look.split("+") if q) | c["item"]
        show = (G <= 0) | ((bits >> np.maximum(G - 1, 0)) & 1 == 1)
        show &= ~((X[:, 2] < .030) & (np.hypot(X[:, 0], X[:, 1]) > .32))      # the shade under the feet: in the game it stays flat
        main_ = parts[ix[np.arange(len(X)), w.argmax(1)]]
        a = math.radians(yaw)
        R = np.array(((math.cos(a), -math.sin(a), 0), (math.sin(a), math.cos(a), 0), (0, 0, 1)))
        res = {}
        for i in range(0, c["frames"], max(1, c["frames"] // 8)):
            M = A[c["row"] + i, :-1].reshape(-1, 3, 4)
            Q = X - C0
            Y = np.einsum("vk,vkij,vj->vi", w, M[ix][:, :, :, :3], Q) + np.einsum("vk,vki->vi", w, M[ix][:, :, :, 3]) + C0
            Y = Y @ R.T + np.array((x, y, z))
            if i <= FRAME * c["frames"]:
                first = Y
            deep = {} if i == 0 else deep
            for k in set(main_):
                if k == "head":
                    continue
                j = np.where((main_ == k) & show)[0]
                if k in ("back", "seat") and len(j) > 500:
                    j = j[::2]
                inside, near = 0.0, 9.0
                for v in Y[j]:
                    h = T[fr].find_nearest(Vector(v), .30)
                    if h[0] is None:
                        continue
                    s = (Vector(v) - h[0]).dot(h[1])
                    if s < 0 and h[3] < .20:
                        if h[3] > inside and T[fr].ray_cast(Vector(v), h[1], .25)[0] is not None:
                            inside = h[3]
                            if inside > deep.get(k, (0,))[0]:
                                e = R.T @ (v - np.array((x, y, z)))
                                deep[k] = inside, f"@{e[0]:.2f},{e[1]:.2f},{e[2]:.2f}"
                        near = 0.0
                    else:
                        near = min(near, h[3])
                r = res.setdefault(k, [0.0, 9.0, 0.0])
                r[0], r[1], r[2] = max(r[0], inside), min(r[1], near), max(r[2], near)
        t = []
        for k in sorted(res):
            i, lo, hi = (100 * v for v in res[k])
            if i > .7 or lo < 12:
                t.append(f"{k} {i:.1f}/{lo:.1f}..{'far' if hi > 100 else round(hi, 1)}" + (deep[k][1] if k in deep and i > 1.5 else ""))
                bad += i > (4 if k == "seat" else 1.5)
        print(f"CHECK {fr:8} {fig:10} {clip:10} ({x:.2f},{y:.2f}) " + "  ".join(t), flush=True)
        if PIC:
            picture(f"{clip}_{fr}_{fig}_{x:.1f}_{y:.1f}", fr, first, [f for f in FACES[fig] if show[f[0]]], (x, y, z), yaw, first[main_ == "hand.R"].mean(0) if HAND else None)
    print("CHECK parts too deep inside:", bad)


if __name__ == "__main__":
    main()
