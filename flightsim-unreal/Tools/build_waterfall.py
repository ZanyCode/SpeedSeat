"""Water meshes of the hidden waterfall (Blender), fitted to the generated terrain.

Run after Tools/make_island.py:  blender.exe -b -P Tools/build_waterfall.py
Reads Tools/out/island_meta.json (pois.waterfall: pool_z, lip_z, edge, top_stream, brook) and island_height.r16.
Writes Tools/out/waterfall/*.fbx. Origin = the waterfall POI at sea level, axes = world axes (X north, Y east), metres.
Blender's +Y is Unreal's -Y, so every y is written negated.

  WF_Pool    UV0.x = distance from the impact point / 20 m, UV0.y = angle
  WF_Brook, WF_Top   UV0.x = metres across from the middle / 4, UV0.y = length / 4 m, growing downstream
                     UV1.x = 0 on the level, 0.02 at the lip .. 1 at the foot where the water falls from step to step, UV1.y = metres behind the last foot / 10
  WF_Fall_*  UV0.x = 0 at the pool .. 1 at the lip, UV0.y across 0..1
             UV1.x = metres across / 10, UV1.y = seconds the water has been falling / 5
"""
import array
import json
import math
import os
import random

import bmesh
import bpy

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
    """rows: list of equally long lists of (x, y, z, u, v[, u1, v1]) in world coordinates; every face is turned to point up."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap1")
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
                loop[uv1].uv = rows[a][b][5:7] if len(rows[a][b]) > 5 else (0.0, 0.0)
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
STEP = 0.35                                                  # m between the rows


def steps(pts):
    """Water surface (x, y, z) every STEP metres along the bed points: level stretches, and where the bed drops by more than 0.6 m a fall that leaves the lip
    in an arc and then slides down close over the rock to the level below. Also: how far down the fall it is (0 = level water, 0.02 .. 1), metres since the last foot."""
    out = []
    since = 9.0
    for (x0, y0, z0), (x1, y1, z1) in zip(pts[:-1], pts[1:]):
        d = math.hypot(x1 - x0, y1 - y0)
        m = max(1, round(d / STEP))
        drop = z0 - z1
        for i in range(m):
            f = i / m
            x, y, line = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, z0 - drop * f
            if drop > 0.6:
                z = max(z1, min(z0 + 0.04, z0 + 0.10 - 4.905 * (f * d / 1.9) ** 2), line - 0.22)      # the rock lies 0.3 m under the straight line
                out.append((x, y, z, 0.02 + 0.98 * f, 0.0))
                since = 0.0
            else:
                out.append((x, y, line, 0.0, since))
                since += d / m
    out.append((*pts[-1], 0.0, since))
    return out


def ribbon(name, pts, half, sink_start, sink_end):
    """pts: water surface points (x, y, z) downstream"""
    fine = steps(pts)
    n_ = len(fine)
    rng = random.Random(len(name) + n_)
    ax = [fine[max(0, min(n_ - 1, i))][:2] for i in range(n_)]
    for _ in range(12):                                      # the middle line without corners, the heights stay
        ax = [ax[0]] + [tuple((ax[i - 1][c] + 2 * ax[i][c] + ax[i + 1][c]) / 4 for c in (0, 1)) for i in range(1, n_ - 1)] + [ax[-1]]
    shores, length, full = [], 0.0, half
    for i, (_, _, z, fall_, since) in enumerate(fine):
        x, y = ax[i]
        # a free end gets narrow over 12 m and dips into the ground over the last 4 m (opaque water has no fade)
        e = min(i if sink_start else 9999, n_ - 1 - i if sink_end else 9999) * STEP
        lim = full * max(0.15, min(1.0, e / 12.0))
        z = max(z, H(x, y) + 0.15) if e > 5 else z - 1.3 * max(0.0, 1 - e / 4.0)
        p, q = ax[max(i - 1, 0)], ax[min(i + 1, n_ - 1)]
        dx, dy = q[0] - p[0], q[1] - p[1]
        d = math.hypot(dx, dy) or 1.0
        if i:
            length += math.dist(ax[i - 1], (x, y))
        reach = {}
        for sg in (-1, 1):
            o = 0.4
            while o < lim and H(x - dy / d * o * sg, y + dx / d * o * sg) < z + 0.05:
                o += 0.1
            reach[sg] = min(o + 0.35, lim) if not fall_ else min(o + 0.35, lim, 2.2)
        shores.append([x, y, z, dx / d, dy / d, length, reach, e, fall_, since])
    for _ in range(4):                                       # smooth the shore lines along the stream, no jagged steps
        for sg in (-1, 1):
            r_ = [q[6][sg] for q in shores]
            for i in range(1, n_ - 1):
                shores[i][6][sg] = (r_[i - 1] + 2 * r_[i] + r_[i + 1]) / 4
    COLS = 24
    strand = [[rng.uniform(-1, 1) for _ in range(COLS + 1)] for _ in range(n_ // 9 + 3)]
    # the lip is not cut with a ruler: every strand leaves it a little earlier or later, by up to two rows (0.7 m), neighbours nearly together
    early = [[rng.uniform(-1, 1) for _ in range(COLS + 1)] for _ in range(n_ // 14 + 3)]
    early = [[(r_[max(j - 1, 0)] + r_[j] + r_[min(j + 1, COLS)]) / 1.8 for j in range(COLS + 1)] for r_ in early]
    # a step is no cloth: the water comes down in two to four strands of uneven width that wander and part on the way; between them it lies under the rock
    falls, no, was = [], -1, False
    for s_ in shores:
        if s_[8] and not was:
            no += 1
            c0 = rng.uniform(-0.55, -0.25)
            falls.append([(c0, rng.uniform(0.30, 0.46), rng.uniform(-0.12, 0.10), rng.uniform(0, 6.3)), (rng.uniform(0.05, 0.40), rng.uniform(0.20, 0.38), rng.uniform(-0.08, 0.16), rng.uniform(0, 6.3))]
                         + [(rng.uniform(-0.8, 0.8), rng.uniform(0.07, 0.14), rng.uniform(-0.15, 0.15), rng.uniform(0, 6.3)) for _ in range(rng.randint(0, 2))])
        was = bool(s_[8])
        s_.append(no)

    def shown(u, fall_, no_):
        """0 = no water here .. 1; u = -1 .. 1 across"""
        if not fall_:
            return 1.0
        v = 0.0
        for c_, w_, d_, p_ in falls[no_]:
            mid = c_ + d_ * fall_ + 0.07 * math.sin(fall_ * 5.0 + p_)
            w2 = w_ * (1.0 + 0.55 * max(0.0, 1 - fall_ * 3.5)) * (1 + 0.22 * math.sin(fall_ * 9.0 + p_ * 2))
            v = max(v, min(1.0, max(0.0, (w2 - abs(u - mid)) / 0.13 + 0.5)))
        return v * v * (3 - 2 * v)
    out_rows, depth, side, pushed = [], [], [], 0
    for i, (x, y, z, tx, ty, length_, reach, e, fall_, since, no_) in enumerate(shores):
        k, f = i // 9, i % 9 / 9
        row = []
        for j in range(COLS + 1):
            o = -reach[-1] + (reach[-1] + reach[1]) * j / COLS
            edge = min(j, COLS - j) / 4
            st = strand[k][j] * (1 - f) + strand[k + 1][j] * f
            q_, h_ = i // 14, i % 14 / 14
            at = min(max(i + 2.0 * (early[q_][j] * (1 - h_) + early[q_ + 1][j] * h_), 0), n_ - 1.001)
            m_, g_ = int(at), at - int(at)
            if e > 5:
                z_ = shores[m_][2] * (1 - g_) + shores[m_ + 1][2] * g_
                fall_j = shores[m_][8]
            else:
                z_, fall_j = z, fall_
            # falling water: thicker and thinner strands, the lip is not a straight line; level water bulges a little below a foot
            dz = min(1.0, fall_j * 4) * (0.10 * st + 0.05) * min(1.0, edge) + 0.10 * math.exp(-((since - 0.5) / 0.4) ** 2) * (0.5 + 0.5 * st) * (1 if since else 0)
            zv = z_ + dz
            if e > 5 and edge >= 1:                          # no ground or ledge shows through the middle of the water
                g0 = H(x - ty * o, y + tx * o) + 0.15
                pushed += zv < g0
                zv = max(zv, min(g0, zv + 0.8))
            if e > 5:                                        # the sides and the gaps go down into the ground, no edge hangs in the air
                low = H(x - ty * o, y + tx * o) - 0.18
                vis = shown(2 * j / COLS - 1, fall_, no_) * (0.0 if j in (0, COLS) else 0.75 if j in (1, COLS - 1) else 1.0)
                if low < zv:
                    zv = low + (zv - low) * vis
            row.append((x - ty * o, y + tx * o, zv, o / 4.0, length_ / 4.0, fall_j, since / 10.0))
        out_rows.append(row)
        if e > 5:
            depth.append(z - H(x, y))
            side.append(min(H(*p_[:2]) - z for p_ in (row[0], row[-1])))
    nf = grid_mesh(name, out_rows)
    dry = sum(v < 0.02 for v in depth)
    print(f"WF {name}: {nf} faces, {length:.0f} m, depth {min(depth):.2f} to {max(depth):.2f} m, {dry} of {len(depth)} centre points under the ground, "
          f"{sum(v < 0 for v in side)} places where an edge is above the ground, {pushed} points lifted over the ground")


def channel(name, pts):
    """The brook as one narrow stream: it fills the hollows of its bed to small pools and runs down the steps close over the rock, never wider than its channel.
    pts: points of the bed (x, y) downstream"""
    rng = random.Random(77)
    line, d_ = [], 0.25                                      # m between the rows
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        m = max(1, round(math.hypot(x1 - x0, y1 - y0) / d_))
        line += [(x0 + (x1 - x0) * i / m, y0 + (y1 - y0) * i / m) for i in range(m)]
    line.append(pts[-1])
    for _ in range(14):
        line = [line[0]] + [tuple((a[c] + 2 * b[c] + e[c]) / 4 for c in (0, 1)) for a, b, e in zip(line, line[1:], line[2:])] + [line[-1]]
    n_ = len(line)
    ph = [rng.uniform(0, 6.28) for _ in range(6)]
    run = [0.0]
    for a, b in zip(line, line[1:]):
        run.append(run[-1] + math.dist(a, b))
    dirs = []
    for i in range(n_):
        p, q = line[max(i - 2, 0)], line[min(i + 2, n_ - 1)]
        d = math.dist(p, q) or 1.0
        dirs.append(((q[0] - p[0]) / d, (q[1] - p[1]) / d))
    line = [(x - t[1] * w, y + t[0] * w) for (x, y), t, w in ((line[i], dirs[i], 0.30 * math.sin(run[i] * 0.55 + ph[0]) + 0.16 * math.sin(run[i] * 1.3 + ph[1])) for i in range(n_))]
    bed = [max(H(x - t[1] * o, y + t[0] * o) for o in (-0.25, 0.0, 0.25)) for (x, y), t in zip(line, dirs)]
    z = [0.0] * n_
    z[-1] = bed[-1] + 0.16
    for i in range(n_ - 2, -1, -1):                          # up the brook: water stands behind every sill as high as the sill
        z[i] = max(bed[i] + 0.16, z[i + 1])
    first = z[0]
    for i in range(n_):                                      # it comes out of the pool at the height of the pool
        z[i] = max(z[i], bed[i] + 0.16) if run[i] > 6 else min(max(z[i], bed[i] + 0.05), POOL - 0.03)
    soft = z[:]
    for _ in range(2):
        soft = [soft[0]] + [(a + 2 * b + c) / 4 for a, b, c in zip(soft, soft[1:], soft[2:])] + [soft[-1]]
    z = [max(a, b + 0.10) for a, b in zip(soft, bed)]
    steep = [max(0.0, (z[max(i - 1, 0)] - z[min(i + 1, n_ - 1)]) / (run[min(i + 1, n_ - 1)] - run[max(i - 1, 0)] + 1e-6)) for i in range(n_)]
    fall_, since, i, last = [0.0] * n_, [9.0] * n_, 0, -9.0
    while i < n_:                                            # the falls: 0.02 at the lip .. 1 at the foot
        if steep[i] > 0.38:
            j = i
            while j < n_ and steep[j] > 0.30:
                j += 1
            if z[i] - z[j - 1] > 0.35:
                for k in range(i, j):
                    fall_[k] = 0.02 + 0.98 * (k - i) / max(1, j - 1 - i)
                last = run[j - 1]
                for k in range(i, j):
                    since[k] = 0.0
            i = j
        else:
            since[i] = run[i] - last if last > 0 else 9.0
            i += 1
    COLS = 14
    half = [max(0.42, (0.72 if fall_[i] else 1.25) + 0.22 * math.sin(run[i] * 0.9 + ph[2]) + 0.14 * math.sin(run[i] * 2.3 + ph[3])) for i in range(n_)]
    for _ in range(5):
        half = [half[0]] + [(a + 2 * b + c) / 4 for a, b, c in zip(half, half[1:], half[2:])] + [half[-1]]
    knob = [[rng.uniform(-1, 1) for _ in range(COLS + 1)] for _ in range(n_ // 2 + 3)]
    rows, wide, over = [], [], 0
    for i, ((x, y), (tx, ty)) in enumerate(zip(line, dirs)):
        s_ = min(1.0, max(0.0, (steep[i] - 0.15) / 0.35))
        hw = half[i] * (1.0 + 0.2 * max(0.0, 1 - run[i] / 4.0))
        end = max(0.0, 1 - (run[-1] - run[i]) / 4.0)
        a, b = knob[i // 2], knob[i // 2 + 1]
        row = []
        for j in range(COLS + 1):
            u = 2 * j / COLS - 1
            o = u * hw * 1.25                                # the outer fifth lies in the ground
            g = H(x - ty * o, y + tx * o)
            v = abs(u) * 1.25
            kn = a[j] * (1 - i % 2 / 2) + b[j] * (i % 2 / 2)
            film = max(g, bed[i] - 0.5) + 0.20 * (1 - v * v) + 0.085 * kn * s_ * (v < 1)      # over the rock, in knots, no cloth
            zv = z[i] * (1 - s_) + film * s_
            zv = max(zv, g + 0.07) if v < 0.75 else zv
            if v > 0.8:
                zv += (min(zv, g - 0.25) - zv) * min(1.0, (v - 0.8) / 0.3)
            over += v < 0.75 and zv < g
            row.append((x - ty * o, y + tx * o, zv - 1.3 * end, o / 4.0, run[i] / 4.0, fall_[i], min(since[i], 9.0) / 10.0))
        rows.append(row)
        wide.append(2 * hw)
    nf = grid_mesh(name, rows)
    print(f"WF {name}: {nf} faces, {run[-1]:.0f} m, {min(wide):.1f} to {max(wide):.1f} m wide, drop {first - z[-1]:.1f} m, "
          f"{sum(1 for a, b in zip(fall_, fall_[1:]) if a == 0 and b > 0)} falls on {sum(1 for f in fall_ if f) / n_:.0%} of the way, deepest {max(a - b for a, b in zip(z, bed)):.2f} m, {over} points under the ground")


channel("WF_Brook", [tuple(p[:2]) for p in wf["brook"]])
top = [tuple(p) for p in wf["top_stream"][2:17]][::-1]       # from 48 m above the lip down to 6 m before it ...
top.append((*W(-4.6, 0.8), LIP + 0.30))                      # ... and on under the start of the falling water
ribbon("WF_Top", top, 4.4, True, False)


# ------------------------------------------------------------------ falling water: over the lip, then free fall
COLS_F = 12


def fall(name, a0, half_top, half_foot, speed, seed, t0=0.0, drift=0.0, kick=0.0):
    """One stream of falling water. t0: it leaves the main stream only after t0 seconds, where that hits a ledge: thrown outwards (kick) and sideways (drift), m/s"""
    rng = random.Random(seed)
    z0 = LIP + 0.12
    prof = [] if t0 else [(-6.5, LIP + 0.52, 0.0), (-5.6, LIP + 0.45, 0.0), (-4.7, LIP + 0.32, 0.0), (-3.8, z0, 0.0)]
    t_end = math.sqrt((z0 - POOL + 0.4) / 4.905)
    vz = 9.81 * t0 * 0.45                                        # the ledge takes away half of the speed
    n0, h0, t = -3.8 + speed * t0, z0 - 4.905 * t0 * t0, 0.0
    if t0:
        t_end = (-vz + math.sqrt(vz * vz + 19.62 * (h0 - POOL + 0.4))) / 9.81
    for i in range(0 if t0 else 1, 41):
        t = t_end * i / 40
        prof.append((n0 + (speed + kick) * t, h0 - vz * t - 4.905 * t * t, t0 + t))
    s = [0.0]
    for p, q in zip(prof[:-1], prof[1:]):
        s.append(s[-1] + math.dist(p[:2], q[:2]))
    ph = [rng.uniform(0, 6.28) for _ in range(6)]
    # the rock of the lip is uneven: some strands leave it lower and later than others, the sides last
    notch = [rng.uniform(0.0, 1.0) for _ in range(COLS_F + 1)]
    notch = [0.0 if t0 else 0.30 * notch[j] + 0.45 * abs(2 * j / COLS_F - 1) ** 3 for j in range(COLS_F + 1)]
    out_rows, clear = [], []
    for (n, z, t), d in zip(prof, s):
        f = d / s[-1]
        wob = 0.20 * math.sin(d * 0.55 + ph[0]) + 0.14 * math.sin(d * 1.3 + ph[1]) + 0.08 * math.sin(d * 3.1 + ph[4])      # the outline wavers
        shift = 0.35 * f * math.sin(d * 0.21 + ph[2]) + drift * max(0.0, t - t0)
        half = max(0.2, (half_top + (half_foot - half_top) * f) * (1 + wob * min(1.0, 0.45 + f * 6)))
        row = []
        for j in range(COLS_F + 1):
            e = 2 * j / COLS_F - 1
            # not a flat sheet: rounded, with folds that grow on the way down
            bulge = 0.5 * half_top * (1 - e * e) * min(1.0, f * 5) + f * (0.40 * math.sin(e * 5.0 + ph[3]) + 0.22 * math.sin(e * 11.0 + d * 0.3 + ph[5]))
            x, y = W(n + bulge, a0 + shift + e * half)
            z_ = z - notch[j] * min(1.0, max(0.0, (n + 5.0) / 1.5)) * (1.0 if z > POOL + 1.0 else 0.0)
            row.append((x, y, z_, 1 - f, j / COLS_F, (a0 + shift + e * half) / 10.0, t / 5.0))
            if -2.0 < n:
                clear.append(z - H(x, y) if z > POOL + 0.5 else 9.0)
        out_rows.append(row)
    nf = grid_mesh(name, out_rows)
    print(f"WF {name}: {nf} faces, {s[-1]:.0f} m long, lands {prof[-1][0]:.1f} m from the edge, least clearance {min(clear):.1f} m, {sum(c < 0 for c in clear)} points inside rock")


# the core, a veil in front of it, thin strands beside it, and what two ledges throw to the sides
for k, a in enumerate(((0.0, 1.7, 2.6, 3.4), (0.3, 2.6, 4.0, 3.9), (-2.4, 0.6, 1.3, 3.8), (2.5, 0.5, 1.1, 3.6),
                       (-1.2, 0.5, 2.0, 3.4, 47, 1.15, -1.1, 0.5), (1.4, 0.4, 1.7, 3.4, 48, 1.6, 1.3, 0.4), (0.2, 0.6, 2.4, 3.6, 49, 1.9, -0.3, 0.9))):
    fall(f"WF_Fall_{k}", *a[:4], a[4] if len(a) > 4 else 40 + k, *a[5:])
print("WF done")
