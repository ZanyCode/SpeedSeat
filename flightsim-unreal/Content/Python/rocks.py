"""Scanned rocks placed one by one (stage "rocks" of build_level.py): the cliff behind the waterfall, the rubble at its foot, the
stones along the pool, the brook and the channel above it, crags on the crater rim. Loose stones of the plain and the lava are
layers of the scatter. Meshes and materials: SCANS / scan_rock in build_level.py. Positions follow Tools/out/island_height.r16."""
import array
import json
import math
import os
import random

import unreal

SIZE = {"quarry": (13.9, 2.7, 6.5), "lava_cliff": (15.5, 2.5, 4.2), "dolerite_a": (6.9, 0.7, 4.2), "dolerite_b": (11.1, 1.3, 3.7), "nordic": (13.9, 4.2, 8.9)}      # width, front, height in m
FRONT = -90      # the rock face of the scanned cliffs looks along +Y; behind it they are open


class Ground:
    def __init__(self, B, meta):
        self.n, self.sp = meta["size"], meta["spacing_m"]
        raw = array.array("H", open(os.path.join(B.TOOLS_OUT, "island_height.r16"), "rb").read())
        self.h = raw
        self.k = meta["z_scale"] / 12800.0
        self.half = (self.n - 1) * self.sp / 2

    def __call__(self, x, y):
        fi, fj = (x + self.half) / self.sp, (y + self.half) / self.sp
        i, j = int(fi), int(fj)
        a, b = fi - i, fj - j
        g = lambda p, q: (self.h[q * self.n + p] - 32768) * self.k      # noqa: E731
        return (g(i, j) * (1 - a) + g(i + 1, j) * a) * (1 - b) + (g(i, j + 1) * (1 - a) + g(i + 1, j + 1) * a) * b

    def normal(self, x, y, e=3.0):
        gx, gy = (self(x + e, y) - self(x - e, y)) / (2 * e), (self(x, y + e) - self(x, y - e)) / (2 * e)
        q = 1 / math.sqrt(1 + gx * gx + gy * gy)
        return -gx * q, -gy * q, q


def build(B, G):
    meta = G["meta"]
    H = Ground(B, meta)
    folder = "Stage/rocks"
    batches = {}
    count = {}

    def put(name, look, x, y, z, yaw, scale, pitch=0.0, roll=0.0, collide=True, cull=0.0):
        s = scale if isinstance(scale, tuple) else (scale, scale, scale)
        batches.setdefault((name, look, collide, cull), []).append(
            unreal.Transform(unreal.Vector(x * 100, y * 100, z * 100), unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw), unreal.Vector(*s)))

    green = {}

    def plant(x, y, z, name, scale):
        """a plant on a ledge of the rocks (plants on the ground come from the scatter and the landscape grass)"""
        green.setdefault(name, []).append(unreal.Transform(unreal.Vector(x * 100, y * 100, z * 100), unreal.Rotator(roll=random.Random(x).uniform(-6, 6), pitch=0, yaw=(x * 97.0) % 360), unreal.Vector(scale, scale, scale)))

    def flush():
        meshes = B.loaded_plants()
        for name, xf in green.items():
            if name not in meshes:
                B.log(f"rocks: plant {name} is missing")
                continue
            instances(meshes[name], None, xf, f"Rocks_{name}", False, 180.0)
            count[name] = len(xf)
        for (name, look, collide, cull), xf in batches.items():
            mesh, mat = B.scan_rock(name, look)
            if mesh:
                instances(mesh, mat, xf, f"Rocks_{name}_{look}", collide, cull)
                count[name] = count.get(name, 0) + len(xf)

    def instances(mesh, mat, xf, label, collide, cull):
        sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
        lib = unreal.SubobjectDataBlueprintFunctionLibrary
        c0 = xf[0].translation
        a = B.spawn(unreal.StaticMeshActor, (c0.x, c0.y, c0.z), (0, 0, 0), label)
        root = sds.k2_gather_subobject_data_for_instance(a)[0]
        h, _ = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.HierarchicalInstancedStaticMeshComponent))
        comp = lib.get_object(lib.get_data(h))
        comp.set_static_mesh(mesh)
        for i in range(len(mesh.static_materials) if mat else 0):
            comp.set_material(i, mat)
        if not collide:
            comp.set_collision_profile_name("NoCollision")
            comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        else:
            comp.set_collision_profile_name("BlockAll")          # ground for the vehicles (WorldStatic)
        if cull:
            comp.set_cull_distances(int(cull * 80), int(cull * 100))
        comp.add_instances(xf, False, True)
        a.set_folder_path(folder)

    waterfall(meta, H, put, plant)
    crater(meta, H, put)
    lava(meta, H, put)
    arch(meta, put, plant, B)
    flush()
    B.log("rocks: " + ", ".join(f"{k} {v}" for k, v in sorted(count.items())))


def waterfall(meta, H, put, plant):
    wf = meta["pois"]["waterfall"]
    (e0x, e0y), (e1x, e1y) = wf["edge"]
    nx, ny = e1x - e0x, e1y - e0y                                # down the valley; along the edge = (-ny, nx)
    down = math.degrees(math.atan2(ny, nx))
    pool, lip = wf["pool_z"], wf["lip_z"]
    r = random.Random(5)
    W = lambda n, a: (e0x + nx * n - ny * a, e0y + ny * n + nx * a)      # noqa: E731
    last = None

    def wall(a, z):
        """distance n of the wall at height z, None where the ground is higher or lower everywhere"""
        n = 14.0
        while n > -12:
            if H(*W(n, a)) > z:
                return n
            n -= 0.25
        return None

    # the cliff: rows of large pieces that overlap, each turned and scaled differently. The two wide scans have a strip of
    # ground at the foot: only in the lowest row, where it lies in the soil
    a = -72.0
    while a < 74:
        foot = min(H(*W(n, a)) for n in (3.5, 5, 6.5))
        top = H(*W(-9, a))
        z, low = foot - 1.0, True
        while z < top - 2.5:
            aa = a + r.uniform(-2.2, 2.2)
            n, up = wall(aa, z + 3.0), 5.0
            if n is not None and top - foot > 5 and H(*W(n - 2.5, aa)) - H(*W(n + 1.5, aa)) > 4.0:      # on a gentle slope they would stand alone, open behind
                kind = r.choice([k for k in (("quarry", "lava_cliff", "dolerite_a") if low else ("dolerite_a",)) if k != last or not low])
                last = kind
                s = r.uniform(1.15, 1.75) * min(1.0, (top - foot) / 22 + 0.35)
                w, f, hi = SIZE[kind]
                back = r.uniform(-0.1, 1.1)
                if abs(aa) - w * s / 2 < 5.0:                       # behind the falling water nothing may stick out into it or stand above the lip
                    kind = last = "dolerite_a"
                    w, f, hi = SIZE[kind]
                    s = r.uniform(1.1, 1.4)
                    if abs(aa) - w * s / 2 < 4.5:
                        back = f * s + 0.5
                        z = min(z, lip - hi * s - 0.2)
                x, y = W(n - back, aa)
                if low and kind in ("quarry", "lava_cliff"):
                    z = min(H(*W(n + 1.5, aa + q * w * s / 2)) for q in (-0.8, 0, 0.8)) - 0.22 * hi * s
                low = False
                # both ends must stand in the rock: where the wall turns away one would see the open back as a thin shelf
                for _ in range(5):
                    if min(H(*W(n - back - 1.2, aa + q * w * s * 0.55)) for q in (-1, 1)) > z + 0.6 * hi * s:
                        break
                    s *= 0.8
                else:
                    z += 2.0
                    continue
                up = hi * s * r.uniform(0.62, 0.78)                  # rows overlap: the pieces are open below and behind
                put(kind, "wet" if abs(aa) < 10 else "cliff", x, y, z, down + FRONT + r.uniform(-14, 14),
                    (s * r.choice((-1, 1)) * r.uniform(0.9, 1.3), s * r.uniform(0.9, 1.4), s * r.uniform(0.85, 1.25)), roll=r.uniform(-7, 7), pitch=r.uniform(-4, 4))
                for g in range(2):                              # plants root on the top of each piece
                    if abs(aa) > 5:
                        q = r.uniform(-0.4, 0.4) * w * s
                        plant(*W(n - back - 0.2 - r.uniform(0, 0.5), aa + q), z + hi * s * 0.93, r.choice(("SM_LadyFern_D", "SM_LadyFern_A", "SM_Fern", "SM_Xanadu_A")), r.uniform(0.6, 1.3))
            z += max(up, 2.0)
        a += r.uniform(6.0, 8.5)
    # ledges along the upper edge, so that grass and rock do not meet in one line
    for k in range(70):
        a = r.uniform(-66, 66)
        if abs(a) < 7:
            continue
        n = wall(a, H(*W(-9, a)) - 1.5)
        if n is None:
            continue
        x, y = W(n - r.uniform(1.5, 4.0), a)
        plant(x + r.uniform(-2, 2), y + r.uniform(-2, 2), H(x, y), r.choice(("SM_LadyFern_D", "SM_Fern", "SM_Taro_C", "SM_Xanadu_A")), r.uniform(0.8, 1.6))
        put(r.choice(("ledge", "ledge", "boulder_a", "boulder_b")), "cliff", x, y, min(H(x, y), H(*W(n + 0.5, a)) + 1.5) - 1.1, down + FRONT + r.uniform(-30, 30), r.uniform(0.7, 1.4), roll=r.uniform(-8, 8), pitch=r.uniform(-8, 8))

    def stone(x, y, size, look, sink=0.25, z=None):
        kind = r.choice(("boulder_a", "boulder_b"))
        g = H(x, y) if z is None else z
        put(kind, look, x, y, g - sink * 0.6 * size, r.uniform(0, 360), (size * r.uniform(0.85, 1.2), size * r.uniform(0.85, 1.2), size * r.uniform(0.8, 1.15)),
            pitch=r.uniform(-20, 20), roll=r.uniform(-20, 20), collide=size > 0.7, cull=0 if size > 1.2 else 250)

    def bed(x, y, size, look):
        """a flat group of stones, tilted with the ground"""
        kind = r.choice(("cluster", "mossy"))
        nx_, ny_, nz_ = H.normal(x, y, 1.5)
        yaw = r.uniform(0, 360)
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        fwd, side = nx_ * c + ny_ * s, -nx_ * s + ny_ * c
        put(kind, look, x, y, H(x, y) - 0.12 * size, yaw, size, pitch=-math.degrees(math.atan2(fwd, nz_)), roll=math.degrees(math.atan2(side, nz_)), collide=False, cull=300)

    # rubble at the foot: large blocks against the wall, smaller ones towards the water
    for k in range(170):
        a = r.choice((-1, 1)) * (6 + abs(r.gauss(0, 17)))
        f = r.random() ** 1.6
        x, y = W(4.0 + 11 * f, a)
        if H(x, y) < pool - 1.6 or abs(a) > 58:
            continue
        stone(x, y, r.uniform(1.2, 3.6) * (1 - 0.65 * f) if r.random() < 0.4 else r.uniform(0.35, 1.1), "wet" if H(x, y) < pool + 0.5 else "cliff")
    # the shore of the pool: uneven groups, some half in the water
    t = 0.0
    while t < 2 * math.pi:
        rr = 4.0
        while rr < 24:
            if H(*W(17 + rr * math.cos(t), rr * math.sin(t))) > pool - 0.15:
                break
            rr += 0.25
        if rr < 24:
            for g in range(r.choice((1, 2, 3, 4, 6))):
                q, u = rr + r.uniform(-1.8, 2.4), t + r.uniform(-1.6, 1.6) / rr
                stone(*W(17 + q * math.cos(u), q * math.sin(u)), r.choice((0.25, 0.35, 0.5, 0.7, 0.9, 1.6 if g == 0 else 0.4)), "wet")
            if r.random() < 0.75:
                q = rr + r.uniform(-0.6, 1.4)
                bed(*W(17 + q * math.cos(t), q * math.sin(t)), r.uniform(0.7, 1.3), "wet")
        t += r.choice((0.08, 0.14, 0.2, 0.3))
    # both banks and the bed of the brook, and of the channel above the lip
    for pts, lo, hi in ((wf["brook"][2:], 1.2, 4.2), (wf["top_stream"][2:17], 1.6, 4.6)):
        for k in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[k][:2], pts[k + 1][:2]
            d = math.hypot(x1 - x0, y1 - y0) or 1.0
            for side in (-1, 1):
                for g in range(max(2, int(d * r.uniform(2.4, 4.6)))):
                    o, f = side * (lo + (hi - lo) * 2.2 * r.random() ** 2.2), r.random()
                    x, y = x0 + (x1 - x0) * f - (y1 - y0) / d * o, y0 + (y1 - y0) * f + (x1 - x0) / d * o
                    if r.random() < 0.45:
                        bed(x, y, r.uniform(0.5, 1.1), "wet" if abs(o) < 2.4 else "cliff")
                    else:
                        stone(x, y, min(0.18 / max(r.random(), 0.02) ** 0.8, 2.4) * (1 if abs(o) < hi else 0.6), "wet" if abs(o) < 2.4 else "cliff", sink=0.6)
            if r.random() < 0.35:                               # a stone that the water has to go round
                stone(x0 + r.uniform(-0.8, 0.8), y0 + r.uniform(-0.8, 0.8), r.uniform(0.6, 1.2), "wet", sink=0.5)


def group(H, put, r, x, y, size, look="basalt", n=9, spread=2.2):
    """one large rock half sunk in the ground with its own rubble around it, sizes falling with the distance"""
    for k in range(n + 1):
        t, q = r.uniform(0, 2 * math.pi), (0 if k == 0 else size * (0.45 + spread * r.random() ** 1.4))
        px, py = x + q * math.cos(t), y + q * math.sin(t)
        s = size if k == 0 else size * r.uniform(0.12, 0.45) * (1.2 - 0.7 * min(1, q / (size * 2.6)))
        nx, ny, nz = H.normal(px, py, 2.0)
        kind = r.choice(("ledge", "boulder_a", "boulder_b") if nz > 0.93 else ("boulder_a", "boulder_b")) if k == 0 else r.choice(("boulder_a", "boulder_b"))
        m = s / (3.4 if kind == "ledge" else 1.0)
        put(kind, look, px - nx * 0.25 * s, py - ny * 0.25 * s, H(px, py) - (0.16 if kind == "ledge" else 0.32) * s, r.uniform(0, 360),
            (m * r.uniform(0.85, 1.25), m * r.uniform(0.85, 1.25), m * r.uniform(0.8, 1.2)), pitch=r.uniform(-18, 18), roll=r.uniform(-18, 18), collide=s > 0.7, cull=0 if s > 2 else 500)
        if k and k % 3 == 0:
            yaw = r.uniform(0, 360)
            c, w = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            put("cluster", look, px, py, H(px, py) - 0.14 * size * 0.4, yaw, r.uniform(0.25, 0.5) * size ** 0.6, pitch=-math.degrees(math.atan2(nx * c + ny * w, nz)),
                roll=math.degrees(math.atan2(-nx * w + ny * c, nz)), collide=False, cull=400)


def crater(meta, H, put):
    """crags in the steep walls of the crater, groups of blocks with their rubble on the rim and the upper flanks"""
    cx, cy = meta["pois"]["volcano_crater"]["pos"][:2]
    r = random.Random(8)
    for k in range(900):
        t, q = r.uniform(0, 2 * math.pi), r.uniform(208, 330)
        x, y = cx + q * math.cos(t), cy + q * math.sin(t)
        nx, ny, nz = H.normal(x, y, 4.0)
        if math.hypot(x - 940, y - 885) < 22:                       # free view for the review camera
            continue
        if nz < 0.86 and q < 290:                                   # wall: a crag that sits deep in it
            s = r.uniform(1.1, 2.8)
            put("dolerite_a", "basalt", x - nx * 1.0 * s, y - ny * 1.0 * s, H(x, y) - 2.6 * s, math.degrees(math.atan2(ny, nx)) + FRONT + r.uniform(-15, 15),
                (s * r.choice((-1, 1)) * r.uniform(0.9, 1.3), s, s * r.uniform(0.8, 1.2)), pitch=r.uniform(-7, 7), roll=r.uniform(-7, 7), cull=2600)
        elif k % 7 == 0:
            group(H, put, r, x, y, r.uniform(1.5, 4.0), n=7)


def lava(meta, H, put):
    """the lava field: broken slabs and blocks along the fronts of the flows, where the ground makes a step"""
    cx, cy = meta["pois"]["volcano_crater"]["pos"][:2]
    r = random.Random(21)
    done = 0
    for k in range(34):                                             # the part in front of the review camera, a slope with a wide view
        t, q = math.radians(34 + r.uniform(-28, 28)), r.uniform(9, 110)
        group(H, put, r, 940 + q * math.cos(t), 885 + q * math.sin(t), r.uniform(0.5, 1.1) * (1 + q / 40), n=8)
    for k in range(5000):
        if done >= 230:
            break
        near = r.random() < 0.45                                    # more of them where players and the review camera look
        t, q = (r.gauss(-0.04, 0.35), r.uniform(330, 480)) if near else (r.uniform(0, 2 * math.pi), r.uniform(300, 560))
        x, y = cx + q * math.cos(t), cy + q * math.sin(t)
        if math.hypot(x - 940, y - 885) < 14 or H(x, y) < 330:
            continue
        a, b = H.normal(x, y, 3.0)[2], H.normal(x, y, 14.0)[2]
        if b - a < 0.035:                                           # only at a step
            continue
        group(H, put, r, x, y, r.choice((0.9, 1.3, 1.8, 2.6, 3.6)), n=6)
        done += 1


def arch(meta, put, plant, B):
    """the sea arch: scanned blocks with sharp edges in its walls, fallen ones at the foot, shrubs on top (Tools/build_rocks.py)"""
    f = os.path.join(B.TOOLS_OUT, "eggs", "arch_tops.json")
    mesh = unreal.load_asset("/Game/Flight/Eggs/egg_sea_arch")
    if not (mesh and os.path.exists(f)):
        return
    d = json.load(open(f))
    lo, hi = d["box"]
    b = mesh.get_bounding_box()
    # which way the import turned the axes: the shape is not symmetric, so its box tells
    best, turn = 1e9, None
    for sw in (0, 1):
        for sx in (1, -1):
            for sy in (1, -1):
                def fn(x, y, sw=sw, sx=sx, sy=sy):
                    return (sx * y, sy * x) if sw else (sx * x, sy * y)
                p, q = fn(lo[0], lo[1]), fn(hi[0], hi[1])
                e = abs(min(p[0], q[0]) - b.min.x / 100) + abs(max(p[0], q[0]) - b.max.x / 100) + abs(min(p[1], q[1]) - b.min.y / 100) + abs(max(p[1], q[1]) - b.max.y / 100)
                if e < best:
                    best, turn = e, fn
    B.log(f"sea arch: box fits to {best:.1f} m")
    if best > 6:
        return
    p = meta["pois"]["sea_arch"]
    ax, ay, yaw = p["pos"][0], p["pos"][1], math.radians(p["heading_deg"])
    c, s = math.cos(yaw), math.sin(yaw)

    def world(x, y):
        u, v = turn(x, y)
        return ax + u * c - v * s, ay + u * s + v * c
    r = random.Random(4)
    for x, y, z, nx, ny, nz in d["walls"]:
        if r.random() < 0.45:
            continue
        X, Y = world(x, y)
        X1, Y1 = world(x + nx, y + ny)
        out = math.degrees(math.atan2(Y1 - Y, X1 - X))
        k = r.uniform(0.7, 1.35)
        put("dolerite_a", "arch", X - (X1 - X) * 0.75 * k, Y - (Y1 - Y) * 0.75 * k, z - 2.4 * k, out + FRONT + r.uniform(-10, 10),
            (k * r.choice((-1, 1)) * r.uniform(0.7, 1.1), k, k * r.uniform(0.9, 1.5)), roll=r.uniform(-6, 6), pitch=r.uniform(-5, 5), collide=False)
        if z < 16 and r.random() < 0.8:                             # what fell off lies in the water below
            for g in range(r.choice((1, 2, 3, 5))):
                q, k = r.uniform(3.0, 9.0), r.choice((1.2, 1.8, 2.6, 3.8, 5.0))
                xx, yy = x + nx * q + r.uniform(-4, 4), y + ny * q + r.uniform(-4, 4)
                if abs(yy) < 24 and abs(xx) < 34:                   # the way through stays free
                    continue
                put(r.choice(("boulder_a", "boulder_b")), "arch", *world(xx, yy), -0.30 * k + r.uniform(-0.6, 0.3), r.uniform(0, 360),
                    (k * r.uniform(0.8, 1.3), k * r.uniform(0.8, 1.3), k), pitch=r.uniform(-25, 25), roll=r.uniform(-25, 25), collide=False)
    for x, y, z in d["spots"]:
        if r.random() < 0.55:
            plant(*world(x, y), z - 0.45, r.choice(("SM_Bush_A", "SM_Bush_B", "SM_GC_TuftTall", "SM_GC_TuftTall", "SM_Agave", "SM_GC_SwardLong")), r.uniform(0.6, 1.2))
