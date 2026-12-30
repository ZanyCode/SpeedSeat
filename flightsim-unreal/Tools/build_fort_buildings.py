"""Buildings, harbour, bunker, silo and interiors of Isla Tormenta (Blender, headless).

    python Tools/make_fort_prints.py                                        # signs, screens, wall map
    blender -b -P Tools/build_fort_buildings.py [-- name,name...] [--look]   # models; --look: preview pictures in Saved/Overhaul/fort_buildings/look

Models: fort_outside.py, fort_inside.py, made with fortkit.FK. Writes Tools/out/fort/mesh/<name>.fbx, lod1/, lod2/ and fort.json.
Content/Python/fort_buildings.py imports them to /Game/Flight/Fort/Buildings and places them.
"""
import json
import math
import os
import sys
import time

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fort_outside  # noqa: E402
import fortkit  # noqa: E402
import kitmesh  # noqa: E402

try:
    import fort_inside  # noqa: E402
    MODS = (fort_outside, fort_inside)
except ImportError:
    MODS = (fort_outside,)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = [n for a in ARGS if not a.startswith("--") for n in a.split(",")]
OUT = os.path.join(HERE, "out", "fort", "mesh")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


def main():
    path = os.path.join(OUT, "fort.json")
    info = json.load(open(path)) if os.path.exists(path) else {}
    names = [(m, n) for m in MODS for n in m.NAMES]
    for n in [n for n in info if n not in {q for _, q in names}]:
        del info[n]
    for mod, name in names:
        if ONLY and not any(name == q or (q.endswith("*") and name.startswith(q[:-1])) for q in ONLY):
            continue
        t0, tris, hulls = time.time(), [], []
        for lod in range(1 if name in getattr(mod, "FLAT", ()) else 3):
            k = fortkit.FK(name, lod)
            k.bags, k.tufts = [], []
            getattr(mod, name)(k)
            shapes = k.solids() if lod == 0 else []
            ob = k.mesh()
            tris.append(kitmesh.triangles(ob))
            if lod == 0:
                P = k.straight
                up = [c for c in P if c.z > 0.06] or P                                    # without the trodden ground round it
                box = [round(f(c[i] for c in (up if i < 2 else P)), 2) for f in (min, max) for i in range(3)]
                hulls = [] if name in getattr(mod, "NO_HULLS", ()) else shapes
                mats, bags, tufts = [m.name for m in ob.data.materials], k.bags, k.tufts
            kitmesh.export(ob, os.path.join(OUT, *(() if lod == 0 else (f"lod{lod}",)), f"{name}.fbx"), hulls if lod == 0 else ())
            bpy.data.objects.remove(ob, do_unlink=True)
        info[name] = {"box": box, "tris": tris, "hulls": len(hulls), "mats": mats, "bags": bags, "tufts": tufts}
        print("FORT", name, tris, "hulls", len(hulls), mats, f"{time.time() - t0:.0f} s", flush=True)
        json.dump(info, open(path, "w"), indent=1)
    print("FORT_DONE", len(info), "models", sum(v["tris"][0] for v in info.values()), "triangles")


main()
