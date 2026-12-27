"""Scanned rocks placed one by one (stage "rocks" of build_level.py): the cliff behind the waterfall, the rubble at its foot, the
stones along the pool, the brook and the channel above it, crags on the crater rim. Loose stones of the plain and the lava are
layers of the scatter. Meshes and materials: SCANS / scan_rock in build_level.py. Positions follow Tools/out/island_height.r16."""
import array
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

    def flush():
        sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
        lib = unreal.SubobjectDataBlueprintFunctionLibrary
        for (name, look, collide, cull), xf in batches.items():
            mesh, mat = B.scan_rock(name, look)
            if not mesh:
                continue
            c0 = xf[0].translation
            a = B.spawn(unreal.StaticMeshActor, (c0.x, c0.y, c0.z), (0, 0, 0), f"Rocks_{name}_{look}")
            root = sds.k2_gather_subobject_data_for_instance(a)[0]
            h, _ = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.HierarchicalInstancedStaticMeshComponent))
            comp = lib.get_object(lib.get_data(h))
            comp.set_static_mesh(mesh)
            for i in range(len(mesh.static_materials)):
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
            count[name] = count.get(name, 0) + len(xf)

    waterfall(meta, H, put)
    crater(meta, H, put)
    flush()
    B.log("rocks: " + ", ".join(f"{k} {v}" for k, v in sorted(count.items())))


def waterfall(meta, H, put):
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
                kind = r.choice([k for k in (("quarry", "lava_cliff", "dolerite_b") if low else ("dolerite_a", "dolerite_a", "dolerite_b")) if k != last or not low])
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
                up = hi * s * r.uniform(0.62, 0.78)                  # rows overlap: the pieces are open below and behind
                put(kind, "wet" if abs(aa) < 10 else "cliff", x, y, z, down + FRONT + r.uniform(-14, 14), s, roll=r.uniform(-5, 5), pitch=r.uniform(-4, 4))
            z += max(up, 2.0)
        a += r.uniform(6.0, 8.5)
    # ledges along the upper edge, so that grass and rock do not meet in one line
    for k in range(34):
        a = r.uniform(-66, 66)
        if abs(a) < 7:
            continue
        n = wall(a, H(*W(-9, a)) - 1.5)
        if n is None:
            continue
        x, y = W(n - r.uniform(1.5, 4.0), a)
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
                for g in range(max(1, int(d * r.uniform(1.2, 2.6)))):
                    o, f = side * (lo + (hi - lo) * r.random() ** 1.5), r.random()
                    x, y = x0 + (x1 - x0) * f - (y1 - y0) / d * o, y0 + (y1 - y0) * f + (x1 - x0) / d * o
                    if r.random() < 0.45:
                        bed(x, y, r.uniform(0.5, 1.1), "wet" if abs(o) < 2.4 else "cliff")
                    else:
                        stone(x, y, r.choice((0.22, 0.3, 0.4, 0.55, 0.8, 1.2, 1.7, 2.3)), "wet" if abs(o) < 2.4 else "cliff")
            if r.random() < 0.35:                               # a stone that the water has to go round
                stone(x0 + r.uniform(-0.8, 0.8), y0 + r.uniform(-0.8, 0.8), r.uniform(0.6, 1.2), "wet", sink=0.35)


def crater(meta, H, put):
    """rock outcrops on the rim and the upper flanks of the volcano"""
    cx, cy = meta["pois"]["volcano_crater"]["pos"][:2]
    r = random.Random(8)
    for k in range(260):
        t, q = r.uniform(0, 2 * math.pi), r.choice((r.uniform(214, 262), r.uniform(214, 262), r.uniform(262, 420)))
        x, y = cx + q * math.cos(t), cy + q * math.sin(t)
        nx, ny, nz = H.normal(x, y, 4.0)
        if nz > 0.88 or math.hypot(x - 940, y - 885) < 16:         # only where the ground is steep; free view for the review camera
            continue
        kind = r.choice(("dolerite_a", "dolerite_a", "dolerite_b", "ledge"))
        s = r.uniform(0.7, 1.6)
        put(kind, "basalt", x - nx * 0.8, y - ny * 0.8, H(x, y) - 1.5 * s, math.degrees(math.atan2(ny, nx)) + FRONT + r.uniform(-20, 20), s,
            pitch=r.uniform(-6, 6), roll=r.uniform(-6, 6), cull=2600)
