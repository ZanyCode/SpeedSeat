"""Writes Source/SpeedSeatFlight/TreeLimbs.inl: every trunk, branch and root of the plants as tapered capsules, so that
the model plane bumps into what is really there and flies through the gaps (stilt roots, forks).

Run:  blender -b -P Tools/make_tree_limbs.py          (again after every change of build_vegetation.py)

Runs build_vegetation.py itself with the same random seeds, but records the tubes instead of exporting meshes.
Metres at scale 1, Unreal axes (y mirrored like the FBX import).
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "build_vegetation.py"), encoding="utf-8").read()
cut = src.rindex("\nmain()")
ns = {"__name__": "vegetation", "__file__": os.path.join(HERE, "build_vegetation.py")}
exec(compile(src[:cut], "build_vegetation.py", "exec"), ns)

WOOD = {"M_Bark", "M_PalmTrunk", "M_Cactus"}
MIN_R = 0.02                       # thinner: gives way (breathing roots, twig ends)
tube0 = ns["Builder"].tube
limbs = {}


def tube(self, path, radii, mat, segs=8, v_scale=1.0):
    if mat in WOOD or (mat == "M_Agave" and len(path) == 2 and radii[0] == 0.14):      # banana stems
        for i in range(len(path) - 1):
            if max(radii[i], radii[i + 1]) > MIN_R:
                self.__dict__.setdefault("limbs", []).append((tuple(path[i]), tuple(path[i + 1]), radii[i], radii[i + 1]))
    tube0(self, path, radii, mat, segs, v_scale)


def export(self, name, all_mats, sub=""):
    if not sub and getattr(self, "limbs", None):
        limbs[name] = self.limbs
    self.bm.free()


ns["Builder"].tube = tube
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
