"""Does an arm pass through the body? Every clip of every figure of Isla Tormenta, all frames, from the finished meshes and bone textures.

    blender -b -P Tools/check_fort_arms.py -- [figure,...] [--clip=mug,table] [--deep=4]

Points along the middle of the forearm and the hand are looked for inside the trunk, neck and head. Prints per clip the worst depth in cm and in how
many frames it is deeper than --deep. An arm that lies on the belly goes in by 1 to 3 cm (cloth and flesh give way).
"""
import json
import os
import sys

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OPT = dict(a[2:].split("=", 1) for a in ARGS if a.startswith("--"))
sys.argv = sys.argv[:1] + ["--"]
sys.path.insert(0, HERE)
import check_fort_people as CP  # noqa: E402
import people_rb as RB  # noqa: E402

J = json.load(open(os.path.join(HERE, "fort_people.json"), encoding="utf-8"))
_t = os.path.join(CP.OUT, "clips.json")
CLIPS = json.load(open(_t))["clips"] if os.path.exists(_t) else J["clips"]
NAMES = [n for a in ARGS if not a.startswith("--") for n in a.split(",")] or list(J["figures"])
DEEP = float(OPT.get("deep", 4))


def main():
    bad = {}
    for name in NAMES:
        X, ix, w, gear, A = CP.body(name)
        order = list(RB.NAMES) + ["held"]
        main_bone = ix[np.arange(len(X)), w.argmax(1)]
        trunk = {i for i, b in enumerate(order) if b.startswith(("spine", "neck", "head", "pelvis", "root"))}
        keep = np.array([b in trunk for b in main_bone]) & (gear == 0)
        ring = {b + s: (main_bone == order.index(b + s)) & (gear == 0) for b in ("lowerarm01.", "lowerarm02.", "wrist.") for s in "LR"}
        F = [f for f in CP.FACES[name] if all(keep[i] for i in f)]
        for clip, c in CLIPS.items():
            if "clip" in OPT and clip not in OPT["clip"].split(","):
                continue
            for k in range(c["frames"]):
                M = A[c["row"] + k, :-1].reshape(-1, 3, 4)
                P = X - CP.C0
                Y = np.einsum("vk,vkij,vj->vi", w, M[ix][:, :, :, :3], P) + np.einsum("vk,vki->vi", w, M[ix][:, :, :, 3]) + CP.C0
                T = BVHTree.FromPolygons([Vector(q) for q in Y], F)
                for s in "LR":
                    c0 = [Vector(Y[ring[b + s]].mean(0)) for b in ("lowerarm01.", "lowerarm02.", "wrist.") if ring[b + s].any()]
                    for q in c0 + [a.lerp(b, .5) for a, b in zip(c0, c0[1:])]:
                        n = sum(inside(T, q, d) for d in (Vector((1, .03, .05)), Vector((-1, .05, .02)), Vector((.04, 1, .06))))
                        if n >= 2:
                            depth = T.find_nearest(q)[3] * 100
                            b = bad.setdefault((clip, name, s), [0, 0, 0])
                            if depth > b[0]:
                                b[0], b[1] = depth, k
                            b[2] += depth > DEEP
    n = 0
    for (clip, name, s), (d, k, many) in sorted(bad.items(), key=lambda t: -t[1][0]):
        if d > DEEP:
            n += 1
            print(f"ARM {clip:12s} {name:11s} {s} {d:5.1f} cm at frame {k} ({many} points)", flush=True)
    print("ARMS", n, "arms go through a body")


def inside(T, q, d):
    n, o = 0, q.copy()
    for _ in range(24):
        hit = T.ray_cast(o, d)
        if hit[0] is None:
            break
        n += 1
        o = hit[0] + d * 1e-4
    return n % 2


main()
