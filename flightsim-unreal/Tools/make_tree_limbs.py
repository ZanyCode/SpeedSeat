"""Writes Source/SpeedSeatFlight/TreeLimbs.inl: every trunk, branch, plank root and stilt root of the plants as tapered capsules (not the low
roots on the ground, one steps over them), so that
the model plane bumps into what is really there and flies through the gaps (stilt roots, forks).

Run:  blender -b -P Tools/make_tree_limbs.py          (again after every change of build_vegetation.py)

Runs build_vegetation.py itself with the same random seeds, but records the tubes instead of exporting meshes.
Metres at scale 1, Unreal axes (y mirrored like the FBX import).
"""
import math
import os
import random

from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "build_vegetation.py"), encoding="utf-8").read()
cut = src.rindex("\nmain()")
ns = {"__name__": "vegetation", "__file__": os.path.join(HERE, "build_vegetation.py")}
exec(compile(src[:cut], "build_vegetation.py", "exec"), ns)

WOOD = {"M_Bark", "M_PalmTrunk", "M_Cactus", "M_BananaStem"}
MIN_R = 0.06                       # thinner: gives way (breathing roots, lianas, twig ends)
tube0 = ns["Builder"].tube
limbs = {}
on_ground = []
roots0 = ns["surface_roots"]
buttresses0 = ns["buttresses"]


def tube(self, path, radii, mat, *a, **k):
    if mat in WOOD and not on_ground:
        for i in range(len(path) - 1):
            if max(radii[i], radii[i + 1]) > MIN_R:
                self.__dict__.setdefault("limbs", []).append((tuple(path[i]), tuple(path[i + 1]), radii[i], radii[i + 1]))
    tube0(self, path, radii, mat, *a, **k)


def surface_roots(*a, **k):
    on_ground.append(1)
    roots0(*a, **k)
    on_ground.pop()


def buttresses(b, rnd, t, n, h, reach, *a, **k):
    """plank roots are a skin, not tubes: each ridge becomes a pile of level bars from the trunk to its edge.
    The directions are the same draws as in build_vegetation.py, the length is measured on the skin itself"""
    r = random.Random()
    r.setstate(rnd.getstate())
    ridges = [(2 * math.pi * i / n + r.uniform(-0.28, 0.28), h * r.uniform(0.65, 1.2), r.uniform(0, 1), r.uniform(0, 1))[:2] for i in range(n)]
    first = len(b.f)
    buttresses0(b, rnd, t, n, h, reach, *a, **k)
    skin = BVHTree.FromPolygons([Vector(v) for v in b.v], [tuple(f) for f in b.f[first:]])
    fork = t.P[t.trunk - 1].z
    for a0, hh in ridges:
        z = -0.4
        while z < hh:
            s = max(0.0, min(0.999, z / fork)) * (t.trunk - 1)
            i = int(s)
            c, r0 = t.P[i].lerp(t.P[i + 1], s - i), t.r[i] + (t.r[i + 1] - t.r[i]) * (s - i)
            c = Vector((c.x, c.y, z))
            edge = c
            for j in range(-12, 13):
                d = Vector((math.cos(a0 + j * 0.025), math.sin(a0 + j * 0.025), 0))
                hit = skin.ray_cast(c + d * 12, -d)[0]
                if hit and (hit - c).length > (edge - c).length:
                    edge = hit
            R = (edge - c).length
            if R < r0 + 0.15:        # the rest is within the bark of the trunk
                break
            d = (edge - c) / R
            b.__dict__.setdefault("limbs", []).append((tuple(c + d * r0 * 0.5), tuple(edge - d * 0.13), 0.20, 0.13))
            z += 0.4


def export(self, name, sub=""):
    if not sub and getattr(self, "limbs", None):
        limbs[name] = self.limbs


ns["Builder"].tube = tube
ns["surface_roots"] = surface_roots
ns["buttresses"] = buttresses
ns["Builder"].export = export
ns["main"]()

out = os.path.join(HERE, "..", "Source", "SpeedSeatFlight", "TreeLimbs.inl")
with open(out, "w", encoding="utf-8", newline="\n") as f:
    f.write("// Made by Tools/make_tree_limbs.py from Tools/build_vegetation.py, do not edit.\n")
    f.write("// { ax, ay, az, bx, by, bz, radius a, radius b }, metres at scale 1, Unreal axes\n")
    for name, ls in limbs.items():
        f.write(f"static const FLimb Limbs_{name}[] = {{\n")
        for a, b, ra, rb in ls:
            f.write("\t{ " + ", ".join("%.3ff" % v for v in (a[0], -a[1], a[2], b[0], -b[1], b[2], ra, rb)) + " },\n")
        f.write("};\n")
    f.write("static const FLimbSet LimbSets[] = {\n")
    for name, ls in limbs.items():
        f.write(f'\t{{ TEXT("{name}"), Limbs_{name}, {len(ls)} }},\n')
    f.write("};\n")
print("LIMBS_DONE", {k: len(v) for k, v in limbs.items()})
