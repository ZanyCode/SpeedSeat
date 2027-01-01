"""Builds the models of Isla Tormenta.

    python Tools/tormenta/textures.py                                    # once, and after changes to surfaces or markings
    blender -b -P Tools/tormenta/build.py -- [name,name...] [options]    # or: python Tools/tormenta/build.py ... with the bpy package
      --pics [34,90,200]   only pictures, from these sides (0 = front, 90 = left); --lod 1, --close (near view), --res 960x540
      --list               names, sizes
      --check              builds all LODs and prints triangles, without files
Without an option it writes Tools/out/tormenta/mesh/<name>.fbx (collision as UCX_ shapes), lod1/ and lod2/ beside it, and tormenta.json.
"""
import contextlib
import importlib
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402

import kit  # noqa: E402

# Blender hands over its own options as well: without "--" none of them is meant for this script
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:] if sys.argv[0].endswith(".py") else []
OUT = os.path.join(kit.ROOT, "mesh")


def models():
    """{name: (function, size)} of all modules; a model is a function(t) with the attribute size (@model(size)) """
    M = {}
    for f in sorted(os.listdir(HERE)):
        if f.startswith(("vehicles", "buildings", "props")) and f.endswith(".py"):
            try:
                mod = importlib.import_module(f[:-3])
            except Exception as e:  # noqa: BLE001
                print("!! module", f, "does not load:", repr(e), flush=True)
                continue
            for k, v in vars(mod).items():
                if callable(v) and getattr(v, "is_model", False) and v.__module__ == mod.__name__:
                    M[k] = (v, v.size)
    return M


FULL = {}


@contextlib.contextmanager
def turn():
    """at most two pictures are rendered at the same time on one PC, the others wait"""
    import tempfile
    while True:
        for i in (0, 1):
            p = os.path.join(tempfile.gettempdir(), f"tormenta_render_{i}")
            try:
                if os.path.exists(p) and time.time() - os.path.getmtime(p) > 240:       # left over from a stopped run
                    os.remove(p)
                os.close(os.open(p, os.O_CREAT | os.O_EXCL))
            except OSError:
                continue
            try:
                yield
            finally:
                os.remove(p)
            return
        time.sleep(.5)


def _full(name, fn, size):
    t = kit.T(name, 0, size, seed=sum(map(ord, name)))
    fn(t)
    return sum(len(f[0]) - 2 for f in t.F)


def make(name, fn, size, lod):
    t = kit.T(name, lod, size, seed=sum(map(ord, name)))
    fn(t)
    ob = t.mesh()
    FULL[name] = kit.triangles(ob) if lod == 0 else FULL.get(name) or _full(name, fn, size)
    return t, kit.thin(ob, int(max((0, 500, 320)[lod], FULL[name] * (1, .25, .055)[lod]))) if lod else ob


def export(ob, path, hulls=()):
    import bmesh
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    extra = []
    for i, pts in enumerate(hulls):
        bm = bmesh.new()
        for p in pts:
            bm.verts.new(p)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.004)
        out = bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=[g for g in {*out["geom_interior"], *out["geom_unused"]} if isinstance(g, bmesh.types.BMVert)], context="VERTS")
        me = bpy.data.meshes.new(f"UCX_{ob.name}_{i:02d}")
        bm.to_mesh(me)
        bm.free()
        u = bpy.data.objects.new(me.name, me)
        bpy.context.collection.objects.link(u)
        u.select_set(True)
        extra.append(u)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True, mesh_smooth_type="FACE",
                             add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR", use_triangles=True)
    for u in extra:
        bpy.data.objects.remove(u, do_unlink=True)


def hulls(t, most=24):
    """the largest collision shapes, none inside another one"""
    S = []
    for h in t.hulls:
        lo, hi = [min(p[i] for p in h) for i in range(3)], [max(p[i] for p in h) for i in range(3)]
        S.append((math.prod(max(.02, b - a) for a, b in zip(lo, hi)), lo, hi, h))
    S.sort(key=lambda s: -s[0])
    res = []
    for s in S:
        if not any(len(q[3]) == 8 and all(s[1][i] > q[1][i] - .02 and s[2][i] < q[2][i] + .02 for i in range(3)) for q in res):
            res.append(s)
    return [s[3] for s in res[:most]]


def main():
    opt = [a for a in ARGS if a.startswith("--")]
    val = lambda o, d: next((ARGS[i + 1] for i, a in enumerate(ARGS) if a == o and i + 1 < len(ARGS) and not ARGS[i + 1].startswith("--")), d)      # noqa: E731
    used = {i + 1 for i, a in enumerate(ARGS) if a in ("--pics", "--lod", "--res", "--out", "--samples")}
    want = [n for i, a in enumerate(ARGS) if not a.startswith("--") and i not in used for n in a.split(",")]
    if "--help" in opt:
        return print(__doc__)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    M = models()
    for n in want:
        if n not in M:
            sys.exit(f"no model {n}; there are: {' '.join(M)}")
    names = want or list(M)
    if "--list" in opt:
        print("\n".join(f"{n:28s} {M[n][1]:6.1f} m  {(M[n][0].__doc__ or '').strip().splitlines()[0] if M[n][0].__doc__ else ''}" for n in names))
        return
    if "--pics" in opt:
        import view
        lod = int(val("--lod", "0"))
        res = tuple(int(v) for v in val("--res", "960x540").split("x"))
        view.scene(res, int(val("--samples", "16")))
        for n in names:
            t0 = time.time()
            t, ob = make(n, *M[n], lod)
            tri, t1 = kit.triangles(ob), time.time()
            view.materials(ob)
            for a in val("--pics", "35,215").split(","):
                y = float(a)
                eye, at = view.around(ob, y, .10 if "--close" in opt else .38, .50 if "--close" in opt else .86)
                p = os.path.join(val("--out", os.path.join(kit.ROOT, "pics")), f"{n}{'_lod%d' % lod if lod else ''}_{int(y):03d}{'c' if '--close' in opt else ''}.jpg")
                with turn():
                    view.shot(p, eye, at)
                print("PIC", p, flush=True)
            bpy.data.objects.remove(ob, do_unlink=True)
            by = {}
            for f in t.F:
                by[f[2].sl] = by.get(f[2].sl, 0) + len(f[0]) - 2
            print(f"{n}: {tri} triangles, {time.time() - t0:.0f} s, model {t1 - t0:.0f} s;", " ".join(f"{k} {v}" for k, v in sorted(by.items(), key=lambda q: -q[1])[:6]), flush=True)
        return
    path = os.path.join(OUT, "tormenta.json")
    info = json.load(open(path)) if want and os.path.exists(path) else {}
    for n in names:
        tris = []
        for lod in range(3):
            t, ob = make(n, *M[n], lod)
            tris.append(kit.triangles(ob))
            if lod == 0:
                P = [v.co for v in ob.data.vertices]
                lo, hi = [min(p[i] for p in P) for i in range(3)], [max(p[i] for p in P) for i in range(3)]
                H = hulls(t) or ([[(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]] if getattr(M[n][0], "blocks", True) else [])
                mats = len(ob.data.materials)
            if "--check" not in opt:
                export(ob, os.path.join(OUT, *(() if lod == 0 else (f"lod{lod}",)), n + ".fbx"), H if lod == 0 else ())
            bpy.data.objects.remove(ob, do_unlink=True)
        info[n] = {"size": M[n][1], "box": [round(v, 2) for v in (*lo, *hi)], "tris": tris, "hulls": len(H), "materials": mats, "kind": M[n][0].__module__}
        bad = [w for w, b in (("LOD 2 is heavy", tris[2] > max(500, tris[0] * .2)), ("LOD 1 is heavy", tris[1] > max(900, tris[0] * .45)), ("below the ground", lo[2] < -.6)) if b]
        print("MODEL", n, tris, "size", [round(b - a, 2) for a, b in zip(lo, hi)], "hulls", len(H), "!! " + ", ".join(bad) if bad else "", flush=True)
    if "--check" not in opt:
        os.makedirs(OUT, exist_ok=True)
        if want and os.path.exists(path):          # several runs for parts of the list may work at the same time
            info = {**json.load(open(path)), **{n: info[n] for n in names}}
        json.dump(info, open(path, "w"), indent=1)


if __name__ == "__main__":
    main()
