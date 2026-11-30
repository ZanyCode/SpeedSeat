"""Water meshes of the hidden waterfall (Blender), fitted to the generated terrain.

Run after Tools/make_island.py:  blender.exe -b -P Tools/build_waterfall.py
Reads Tools/out/island_meta.json (pois.waterfall: pool_z, lip_z, edge, top_stream, brook) and island_height.r16.
Writes Tools/out/waterfall/*.fbx. Origin = the waterfall POI at sea level, axes = world axes (X north, Y east), metres.
Blender's +Y is Unreal's -Y, so every y is written negated.

  WF_Pool    UV0.x = distance from the impact point / 20 m, UV0.y = angle
  WF_Brook, WF_Top   UV0.x across (0..1), UV0.y = length / 4 m, growing downstream
  WF_Rock_*  boulders of about 2 m, origin in the middle, box-projected UV (1 = 1.5 m)
  WF_Fall_*  UV0.x = 0 at the pool .. 1 at the lip, UV0.y across (same layout as an upright engine plane)
"""
import array
import json
import math
import os
import random

import bmesh
import bpy
from mathutils import Vector, noise as mnoise

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "waterfall")
os.makedirs(OUT, exist_ok=True)
meta = json.load(open(os.path.join(HERE, "out", "island_meta.json")))
N, SP, K = meta["size"], meta["spacing_m"], meta["z_scale"] / 12800.0
HALF = (N - 1) * SP / 2
raw = array.array("H")
with open(os.path.join(HERE, "out", "island_height.r16"), "rb") as f:
    raw.frombytes(f.read())


def H(x, y):
    fi, fj = (x + HALF) / SP, (y + HALF) / SP
    i, j = int(fi), int(fj)
    a, b = fi - i, fj - j

    def g(p, q):
        return (raw[q * N + p] - 32768) * K
    return g(i, j) * (1 - a) * (1 - b) + g(i + 1, j) * a * (1 - b) + g(i, j + 1) * (1 - a) * b + g(i + 1, j + 1) * a * b


wf = meta["pois"]["waterfall"]
OX, OY = wf["pos"][:2]
(E0X, E0Y), (E1X, E1Y) = wf["edge"]
NX, NY = E1X - E0X, E1Y - E0Y              # down the valley; along the edge = (-NY, NX)
POOL, LIP = wf["pool_z"], wf["lip_z"]


def W(n, a):
    return E0X + NX * n - NY * a, E0Y + NY * n + NX * a


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


def grid_mesh(name, rows):
    """rows: list of equally long lists of (x, y, z, u, v) in world coordinates; every face is turned to point up."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [[bm.verts.new((p[0] - OX, -(p[1] - OY), p[2])) for p in r] for r in rows]
    for i in range(len(rows) - 1):
        for j in range(len(rows[0]) - 1):
            idx = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            quad = [vs[a][b] for a, b in idx]
            if len({tuple(round(c, 4) for c in v.co) for v in quad}) < 4:     # centre of the pool fan: triangle
                idx = [k for n_, k in enumerate(idx) if vs[k[0]][k[1]].co != vs[idx[n_ - 1][0]][idx[n_ - 1][1]].co]
                if len(idx) < 3:
                    continue
                quad = [vs[a][b] for a, b in idx]
            face = bm.faces.new(quad)
            face.smooth = True
            face.normal_update()
            for loop, (a, b) in zip(face.loops, idx):
                loop[uv].uv = rows[a][b][3:5]
            if face.normal.z < 0:
                face.normal_flip()
    return export_bm(bm, name)


def export_bm(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.get("M_Water") or bpy.data.materials.new("M_Water"))
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, axis_forward="X", axis_up="Z",
                             apply_unit_scale=True, mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True)
    n_faces = len(me.polygons)
    bpy.data.objects.remove(ob, do_unlink=True)
    return n_faces


# ------------------------------------------------------------------ pool: up to the shore, 0.6 m into the bank
CN, IMPACT = 17.0, 5.5
rays, capped = [], 0
ANG, RINGS = 96, 10
for k in range(ANG + 1):
    t = 2 * math.pi * (k % ANG) / ANG
    r = 3.0
    while r < 24.0:
        if H(*W(CN + r * math.cos(t), r * math.sin(t))) > POOL + 0.05:
            break
        if math.hypot(r * math.cos(t) / 17.5, r * math.sin(t) / 15.0) > 1.15:      # the outlet: the brook takes over
            capped += 1
            break
        r += 0.2
    rays.append((t, r + 0.6))
rows = []
for q in range(RINGS + 1):
    row = []
    for k, (t, r) in enumerate(rays):
        n, a = CN + r * q / RINGS * math.cos(t), r * q / RINGS * math.sin(t)
        row.append((*W(n, a), POOL, math.hypot(n - IMPACT, a) / 20.0, k / ANG))
    rows.append(row)
faces = grid_mesh("WF_Pool", rows)
print(f"WF pool: {faces} faces, radius {min(r for _, r in rays):.1f} to {max(r for _, r in rays):.1f} m, {capped} rays end at the outlet")


# ------------------------------------------------------------------ brook and the stream above the lip
def ribbon(name, pts, half, sink_start, sink_end):
    """pts: water surface points (x, y, z) downstream; resampled to 1.25 m and smoothed."""
    fine = []
    for (x0, y0, z0), (x1, y1, z1) in zip(pts[:-1], pts[1:]):
        m = max(1, round(math.hypot(x1 - x0, y1 - y0) / 1.25))
        fine += [(x0 + (x1 - x0) * i / m, y0 + (y1 - y0) * i / m, z0 + (z1 - z0) * i / m) for i in range(m)]
    fine.append(tuple(pts[-1]))
    for _ in range(2):
        fine = [fine[0]] + [tuple((fine[i - 1][c] + 2 * fine[i][c] + fine[i + 1][c]) / 4 for c in range(3)) for i in range(1, len(fine) - 1)] + [fine[-1]]
    out_rows, length, depth, full, side, shores = [], 0.0, [], half, [], []
    for i, (x, y, z) in enumerate(fine):
        # a free end gets narrow over 12 m and dips into the ground over the last 4 m (opaque water has no fade)
        e = min(i if sink_start else 999, len(fine) - 1 - i if sink_end else 999) * 1.25
        half = full * max(0.15, min(1.0, e / 12.0))
        z -= 1.3 * max(0.0, 1 - e / 4.0)
        p, q = fine[max(i - 1, 0)], fine[min(i + 1, len(fine) - 1)]
        dx, dy = q[0] - p[0], q[1] - p[1]
        d = math.hypot(dx, dy) or 1.0
        if i:
            length += math.dist(fine[i - 1][:2], (x, y))
        reach = {}
        for sg in (-1, 1):
            o = 0.4
            while o < half and H(x - dy / d * o * sg, y + dx / d * o * sg) < z + 0.05:
                o += 0.1
            reach[sg] = min(o + 0.35, half)
        shores.append((x, y, z, dx / d, dy / d, length, reach, e))
    # smooth the shore lines along the stream, no jagged steps
    for _ in range(2):
        for sg in (-1, 1):
            r_ = [q[6][sg] for q in shores]
            for i in range(1, len(r_) - 1):
                shores[i][6][sg] = (r_[i - 1] + 2 * r_[i] + r_[i + 1]) / 4
    for x, y, z, tx, ty, length, reach, e in shores:
        out_rows.append([(x - ty * o, y + tx * o, z, 0.5 + o / (2 * full), length / 4.0)
                         for o in (-reach[-1], -reach[-1] / 2, 0.0, reach[1] / 2, reach[1])])
        if e > 5:
            depth.append(z - H(x, y))
            side.append(min(H(*p_[:2]) - z for p_ in (out_rows[-1][0], out_rows[-1][-1])))
    nf = grid_mesh(name, out_rows)
    dry = sum(v < 0.02 for v in depth)
    print(f"WF {name}: {nf} faces, {length:.0f} m, depth {min(depth):.2f} to {max(depth):.2f} m, {dry} of {len(depth)} centre points under the ground, "
          f"{sum(v < 0 for v in side)} places where an edge is above the ground")


brook = [(x, y, min(z + 0.7, POOL - 0.03)) for x, y, z in wf["brook"]]
ribbon("WF_Brook", brook, 3.8, False, True)
top = [tuple(p) for p in wf["top_stream"][2:17]][::-1]       # from 48 m above the lip down to 6 m before it ...
top.append((*W(-4.6, 0.8), LIP + 0.30))                      # ... and on under the start of the falling water
ribbon("WF_Top", top, 4.4, True, False)


# ------------------------------------------------------------------ falling water: over the lip, then free fall
def fall(name, a0, half_top, half_foot, speed, seed):
    rng = random.Random(seed)
    z0 = LIP + 0.12
    prof = [(-6.5, LIP + 0.52), (-5.6, LIP + 0.45), (-4.7, LIP + 0.32), (-3.8, z0)]
    t_end = math.sqrt((z0 - POOL + 0.4) / 4.905)
    for i in range(1, 41):
        t = t_end * i / 40
        prof.append((-3.8 + speed * t, z0 - 4.905 * t * t))
    s = [0.0]
    for p, q in zip(prof[:-1], prof[1:]):
        s.append(s[-1] + math.dist(p, q))
    ph = [rng.uniform(0, 6.28) for _ in range(4)]
    out_rows, clear = [], []
    for (n, z), d in zip(prof, s):
        f = d / s[-1]
        wob = 0.22 * math.sin(d * 0.55 + ph[0]) + 0.13 * math.sin(d * 1.3 + ph[1])      # the outline wavers
        shift = 0.35 * f * math.sin(d * 0.21 + ph[2])
        half = max(0.25, (half_top + (half_foot - half_top) * f) * (1 + wob))
        row = []
        for j in range(9):
            e = j / 4 - 1
            bulge = 0.45 * f * math.sin(e * 5.0 + ph[3])                                # not a flat sheet
            x, y = W(n + bulge, a0 + shift + e * half)
            row.append((x, y, z, 1 - f, j / 8))
            if -2.0 < n:
                clear.append(z - H(x, y) if z > POOL + 0.5 else 9.0)
        out_rows.append(row)
    nf = grid_mesh(name, out_rows)
    print(f"WF {name}: {nf} faces, {s[-1]:.0f} m long, lands {prof[-1][0]:.1f} m from the edge, least clearance {min(clear):.1f} m, {sum(c < 0 for c in clear)} points inside rock")


for k, (a0, ht, hf, v) in enumerate(((0.0, 2.7, 3.7, 3.4), (0.4, 1.5, 2.3, 4.0), (-2.6, 0.6, 1.2, 3.8), (2.7, 0.5, 1.0, 3.6))):
    fall(f"WF_Fall_{k}", a0, ht, hf, v, 40 + k)
# ------------------------------------------------------------------ boulders
for k in range(6):
    rng = random.Random(90 + 7 * k)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    off = Vector((rng.uniform(0, 50), rng.uniform(0, 50), rng.uniform(0, 50)))
    sx, sy, sz = rng.uniform(0.9, 1.45), rng.uniform(0.65, 1.1), rng.uniform(0.5, 1.0)
    cuts = [(Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized(), rng.uniform(0.42, 0.78)) for _ in range(rng.randint(10, 15))]
    for v in bm.verts:
        c = v.co.copy()
        for nrm, lim in cuts:                                  # flat broken faces
            over = c.dot(nrm) - lim
            if over > 0:
                c -= nrm * over * 0.97
        c *= 1 + 0.12 * mnoise.noise(c * 1.4 + off) + 0.03 * mnoise.noise(c * 7.0 + off)
        v.co = Vector((c.x * sx, c.y * sy, c.z * sz))
    uv = bm.loops.layers.uv.new("UVMap")
    bm.normal_update()
    for face in bm.faces:
        face.smooth = True
        ax = max(range(3), key=lambda q: abs(face.normal[q]))
        for loop in face.loops:
            c = loop.vert.co
            loop[uv].uv = [(c.y, c.z), (c.x, c.z), (c.x, c.y)][ax][0] / 1.5, [(c.y, c.z), (c.x, c.z), (c.x, c.y)][ax][1] / 1.5
    print(f"WF rock {k}: {export_bm(bm, f'WF_Rock_{k}')} faces")
print("WF done")
