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
STONES = []       # boulders in the lips of the brook: x, y, top z, radius (written for the foam of the water)
# broken blocks, clinker and rubble: longest side and height (m) at scale 1. Their z in put() is the lowest point of the mesh
BLOCKS = {"sharp": (1.38, 0.80), "tundra": (2.87, 1.76), "granite": (1.13, 0.82), "clinker_a": (6.02, 1.97), "clinker_b": (4.80, 1.11), "scree": (0.33, 0.05)}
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


class Top(Ground):
    """the ground or the surface of the rock meshes above it (Tools/build_crags.py)"""
    def __init__(self, B, meta):
        super().__init__(B, meta)
        self.p = []
        self.pieces = {}
        for name in ("basin", "crater", "lava"):
            f = os.path.join(B.TOOLS_OUT, "crags", name)
            if not os.path.exists(f + ".json"):
                continue
            d = json.load(open(f + ".json"))
            self.pieces.update(d["pieces"])
            for x0, y0, step, nx, ny in d["heights"].values():
                self.p.append((x0, y0, step, nx, ny, array.array("f", open(f + ".f32", "rb").read())))

    def rock(self, x, y):
        """height of the rock mesh there, None beside it"""
        for x0, y0, step, nx, ny, a in self.p:
            i, j = round((x - x0) / step), round((y - y0) / step)
            if 0 <= i < nx and 0 <= j < ny:
                z = a[i * ny + j]
                if z == z:
                    return z
        return None

    def __call__(self, x, y):
        g, z = super().__call__(x, y), self.rock(x, y)
        return g if z is None else max(g, z)


def crags(B, G, T):
    """the rock meshes: the material of the ground, so that colour and transitions fit; the player can walk and land on them"""
    if not T.pieces:
        B.log("rocks: Tools/out/crags is empty, run Tools/build_crags.py in Blender")
        return
    meshes = B.import_fbx_folder(os.path.join(B.TOOLS_OUT, "crags"), "/Game/Flight/Crags")
    mat = B.landscape_material(f"{G['mats']}/M_IslandRock", G["t"], rock=True)
    for name, (x, y, z) in T.pieces.items():
        mesh = meshes[name]
        if mesh.get_num_lods() == 1:
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            B.rock_lods(mesh, ((0.45, 0.8), (0.16, 0.35), (0.05, 0.12), (0.015, 0.04)))
        a = B.spawn(unreal.StaticMeshActor, (x * 100, y * 100, z * 100), (0, 0, 0), name)
        c = a.static_mesh_component
        c.set_static_mesh(mesh)
        for k in range(len(mesh.static_materials)):
            c.set_material(k, mat)
        c.set_collision_profile_name("BlockAll")
        a.set_folder_path("Stage/rocks")


def build(B, G):
    meta = G["meta"]
    H, T = Ground(B, meta), Top(B, meta)
    folder = "Stage/rocks"
    batches = {}
    count = {}

    def put(name, look, x, y, z, yaw, scale, pitch=0.0, roll=0.0, collide=True, cull=0.0):
        s = scale if isinstance(scale, tuple) else (scale, scale, scale)
        batches.setdefault((name, look, collide, cull), []).append(
            unreal.Transform(unreal.Vector(x * 100, y * 100, z * 100), unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw), unreal.Vector(*s)))

    green = {}

    water = meta["pois"]["waterfall"]["brook"][1:46]                     # no plant stands in the falling water

    def plant(x, y, z, name, scale, cull=180.0):
        """a plant on a ledge of the rocks (plants on the ground come from the scatter and the landscape grass)"""
        if any((x - q[0]) ** 2 + (y - q[1]) ** 2 < 2.6 ** 2 for q in water):
            return
        green.setdefault((name, cull), []).append(unreal.Transform(unreal.Vector(x * 100, y * 100, z * 100), unreal.Rotator(roll=random.Random(x).uniform(-6, 6), pitch=0, yaw=(x * 97.0) % 360), unreal.Vector(scale, scale, scale)))

    def flush():
        meshes = B.loaded_plants()
        for (name, cull), xf in green.items():
            if name not in meshes:
                B.log(f"rocks: plant {name} is missing")
                continue
            instances(meshes[name], None, xf, f"Rocks_{name}_{int(cull)}", False, cull)
            count[name] = count.get(name, 0) + len(xf)
        for (name, look, collide, cull), xf in batches.items():
            mesh, mat = B.scan_rock(name, look)
            if mesh:
                if name in BLOCKS:
                    low = mesh.get_bounding_box().min.z
                    for t in xf:
                        t.translation = unreal.Vector(t.translation.x, t.translation.y, t.translation.z - low * t.scale3d.z)
                # without Nanite the engine picks the visible side of the triangles per component, not per instance: mirrored blocks
                # need a component that is mirrored itself, otherwise only their inside is drawn on Niedrig
                for part, tail in (([t for t in xf if t.scale3d.x >= 0], ""), ([t for t in xf if t.scale3d.x < 0], "_mirrored")):
                    if part:
                        instances(mesh, mat, part, f"Rocks_{name}_{look}{tail}", collide, cull, bool(tail))
                count[name] = count.get(name, 0) + len(xf)

    def instances(mesh, mat, xf, label, collide, cull, mirrored=False):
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
        if not mirrored:
            comp.add_instances(xf, False, True)
        else:
            comp.set_relative_scale3d(unreal.Vector(-1, 1, 1))
            local = []
            for t in xf:
                d, q, s = t.translation - c0, t.rotation, t.scale3d
                local.append(unreal.Transform(unreal.Vector(-d.x, d.y, d.z), unreal.Quat(q.x, -q.y, -q.z, q.w).rotator(), unreal.Vector(-s.x, s.y, s.z)))
            comp.add_instances(local, False, False)
            off = 0.0
            for i, t in enumerate(xf):
                got = comp.get_instance_transform(i, True)
                for v in (unreal.Vector(100, 0, 0), unreal.Vector(0, 100, 0), unreal.Vector(0, 0, 100)):
                    off = max(off, (got.transform_location(v) - t.transform_location(v)).length())
            B.log(f"{label}: {len(xf)} mirrored blocks, at most {off:.2f} cm off")
        a.set_folder_path(folder)

    crags(B, G, T)
    waterfall(meta, H, T, put, plant)
    crater(meta, T, put)
    lava(meta, T, put, plant)
    letters(meta, H, plant)
    headland(meta, H, put)
    arch(meta, put, plant, B)
    flush()
    B.log("rocks: " + ", ".join(f"{k} {v}" for k, v in sorted(count.items())))


def lie(H, x, y, yaw, e=1.5):
    """pitch and roll that lay a mesh turned by yaw on the slope at x, y"""
    nx, ny, nz = H.normal(x, y, e)
    c, w = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return -math.degrees(math.atan2(nx * c + ny * w, nz)), math.degrees(math.atan2(-nx * w + ny * c, nz))


def block(H, put, r, x, y, size, look, sink=0.3, top=None, tilt=16, cull=None, kinds=None):
    """one broken block with its longest side `size` (m), sunk by the share `sink` of its height, or with its top at the height `top`"""
    kind = r.choice(kinds or ("tundra", "tundra", "sharp") if size > 1.7 or kinds else ("sharp", "sharp", "granite", "tundra") if size > 0.8 else ("sharp", "granite"))
    long, high = BLOCKS[kind]
    k = size / long
    kz = k * r.uniform(0.85, 1.2)
    yaw = r.uniform(0, 360)
    pitch, roll = lie(H, x, y, yaw, max(1.0, size * 0.6)) if top is None else (0, 0)
    if top is None:
        e = 0.32 * size
        z = min(H(x + a * e, y + b * e) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))) - sink * high * kz
    else:
        z, tilt = top - high * kz, 5
    put(kind, look, x, y, z, yaw, (k * r.uniform(0.85, 1.15) * r.choice((-1, 1)), k * r.uniform(0.85, 1.15), kz), pitch=pitch * 0.6 + r.uniform(-tilt, tilt), roll=roll * 0.6 + r.uniform(-tilt, tilt),
        collide=size > 0.8, cull=(0 if size > 2.2 else 520 if size > 1.1 else 260 if size > 0.5 else 130) if cull is None else cull)


def scree(H, put, r, x, y, size, look, cull=320):
    """a patch of rubble (about size x 0.66 size) that lies on the slope"""
    if min(H.normal(x, y, 0.8)[2], H.normal(x, y, size * 0.4)[2]) < 0.6:          # rubble does not hold on a wall
        return
    # nor may the patch reach out over a step: it is stiff, and one looks into the hollow below it
    gx, gy, gz = H.normal(x, y, size * 0.4)
    for t in range(8):
        a, b = 0.48 * size * math.cos(t * math.pi / 4), 0.48 * size * math.sin(t * math.pi / 4)
        if H(x + a, y + b) < H(x, y) - (gx * a + gy * b) / gz - 0.09 * size:
            return
    k, yaw = size / BLOCKS["scree"][0], r.uniform(0, 360)
    pitch, roll = lie(H, x, y, yaw, size * 0.4)
    low = min(0, min(H(x + a * size * 0.35, y + b * size * 0.35) for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) - H(x, y)) * 0.15
    put("scree", look, x, y, H(x, y) + low - 0.026 * k, yaw, (k * r.uniform(0.85, 1.2), k * r.uniform(0.85, 1.2), k * r.uniform(0.8, 1.3)), pitch=pitch, roll=roll, collide=False, cull=cull)


def sills(wf):
    """boulders in the lips of the brook's steps: [x, y, top z, size]. Only from the course of the brook, so that Tools/build_waterfall.py
    can have them (brook_stones.json) before the island is built"""
    r, out = random.Random(56), []
    pts, pool = wf["brook"][2:46], wf["pool_z"]
    for (x0, y0, z0), (x1, y1, z1) in zip([p[:3] for p in pts[:-1]], [p[:3] for p in pts[1:]]):
        if z0 - z1 <= 0.5:
            continue
        d = math.hypot(x1 - x0, y1 - y0) or 1.0
        tx, ty = (x1 - x0) / d, (y1 - y0) / d
        level = min(z0 + 0.7, pool - 0.03)                       # of the water (Tools/build_waterfall.py)
        for side in (-1, 1):                                     # two or three stand in the lip and part the water, the space below it stays free
            for o, rise in ((r.uniform(0.8, 1.15), r.uniform(0.1, 0.35)), (r.uniform(1.6, 1.95), r.uniform(0.25, 0.5))):
                f, size, skip = r.uniform(-0.25, -0.1), r.uniform(1.0, 1.4) if o > 1.5 else r.uniform(0.75, 1.0), r.random() < 0.4
                if not (rise < 0.3 and skip):
                    out.append([x0 + tx * d * f - ty * side * o, y0 + ty * d * f + tx * side * o, level + rise, size])
    return out


def waterfall(meta, H, T, put, plant):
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
                    # the strip of soil at its foot must lie in the ground along its whole width, or its end hangs in the air
                    deep = min(3.0, max(0.0, z + 0.22 * hi * s - min(H(*W(n + e, aa + q * w * s / 2)) for q in (-1.1, -0.6, 0, 0.6, 1.1) for e in (1.5, 4.0))))
                else:
                    deep = 0.0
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
                put(kind, "wet" if abs(aa) < 10 else "cliff", x, y, z - deep, down + FRONT + r.uniform(-14, 14),
                    (s * r.choice((-1, 1)) * r.uniform(0.9, 1.3), s * r.uniform(0.9, 1.4), s * r.uniform(0.85, 1.25) * (1 + deep / (hi * s))), roll=r.uniform(-7, 7), pitch=r.uniform(-4, 4))
                for g in range(2):                              # plants root on the top of each piece
                    if abs(aa) > 5:
                        q = r.uniform(-0.4, 0.4) * w * s
                        plant(*W(n - back - 0.2 - r.uniform(0, 0.5), aa + q), z + hi * s * 0.93, r.choice(("SM_LadyFern_D", "SM_LadyFern_A", "SM_Fern", "SM_Xanadu_A")), r.uniform(0.6, 1.3))
            z += max(up, 2.0)
        a += r.uniform(6.0, 8.5)
    # ledges along the upper edge, so that grass and rock do not meet in one line
    for k in range(230):
        a = r.uniform(-70, 70)
        if abs(a) < 7:
            continue
        n = wall(a, H(*W(-9, a)) - 1.5)
        if n is None:
            continue
        x, y = W(n - r.uniform(0.6, 5.0), a)
        if k % 3 == 0:
            plant(x + r.uniform(-2, 2), y + r.uniform(-2, 2), H(x, y), r.choice(("SM_LadyFern_D", "SM_Fern", "SM_Taro_C", "SM_Xanadu_A")), r.uniform(0.8, 1.6))
        put(r.choice(("ledge", "tundra", "boulder_a", "boulder_b")), "cliff", x, y, min(H(x, y), H(*W(n + 0.5, a)) + 1.5) - 1.0, down + FRONT + r.uniform(-30, 30), r.uniform(0.8, 1.6), roll=r.uniform(-8, 8), pitch=r.uniform(-8, 8))

    H = T                                                       # from here on everything stands on the rock meshes

    LOOK = {"cliff": "talus", "wet": "talus_wet"}

    def stone(x, y, size, look, sink=0.25, top=None):
        block(H, put, r, x, y, size, LOOK[look], sink, top)

    def bed(x, y, size, look):
        """a patch of gravel and rubble, tilted with the ground"""
        scree(H, put, r, x, y, size * 2.6, LOOK[look])

    # the slopes beside the lip, where the channel cuts into the ground: ledges, blocks and ferns instead of two bare wedges
    for side in (-1, 1):
        for k in range(34):
            n, a = r.uniform(-15, 0.5), side * r.uniform(3.6, 13.5)
            x, y = W(n, a)
            if H(x, y) < lip + 0.25:
                continue
            nx_, ny_, nz_ = H.normal(x, y, 2.0)
            s = r.uniform(0.35, 0.8)
            if k % 2:
                yaw = math.degrees(math.atan2(ny_, nx_)) + r.uniform(-35, 35)
                put("ledge", "cliff", x, y, H(x, y) - 1.1 * s, yaw, (s * r.uniform(0.8, 1.3), s * r.uniform(0.8, 1.3), s), pitch=r.uniform(-10, 10), roll=r.uniform(-10, 10))
            else:
                stone(x, y, r.uniform(0.6, 1.9), "cliff", sink=0.5)
            q = r.uniform(0.5, 1.4)
            px, py = x + nx_ * q, y + ny_ * q
            plant(px, py, H(px, py) - 0.05, r.choice(("SM_LadyFern_D", "SM_LadyFern_A", "SM_Fern", "SM_Taro_C", "SM_Xanadu_A")), r.uniform(0.7, 1.5))
        # the face of the wedge towards the valley: rock like the cliff below it
        for k in range(26):
            a = side * r.uniform(5.3, 14.0)
            z = r.uniform(lip - 1.5, max(H(*W(-7, a)) - 1.0, lip - 1.0))
            n = wall(a, z + 0.8)
            if n is None:
                continue
            s = r.uniform(0.5, 0.72)
            x, y = W(n - 0.35 * s, a)
            put("dolerite_a", "cliff", x, y, z - 0.8 * s, down + FRONT + r.uniform(-16, 16), (s * r.choice((-1, 1)) * r.uniform(0.75, 1.05), s, s * r.uniform(0.8, 1.2)), pitch=r.uniform(-8, 8), roll=r.uniform(-9, 9))
    # the faces of the benches (Tools/make_island.py) are bedrock of the cliff: scanned faces that look down the slope, blocks that
    # broke off on the step below, half in the soil. So the cliff goes on to both sides down to the water
    def bedrock(x, y, size, look, kind="tundra", turn=20, tilt=6, sink=0.20):
        """a closed block with the layers of the cliff, long side along the slope, more than half of it in the ground"""
        nx_, ny_, _ = H.normal(x, y, 2.0)
        m, yaw = size / BLOCKS[kind][0], math.degrees(math.atan2(ny_, nx_)) + 90 + r.uniform(-turn, turn)
        pitch, roll = lie(H, x, y, yaw, 0.4 * size)
        kz = m * r.uniform(0.65, 1.0)
        e = 0.30 * size
        z = min(H(x + a * e, y + b * e) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)))
        put(kind, look, x, y, z - sink * BLOCKS[kind][1] * kz, yaw, (m * r.uniform(1.0, 1.35) * r.choice((-1, 1)), m * r.uniform(0.85, 1.15), kz), pitch=0.5 * pitch + r.uniform(-tilt, tilt), roll=0.5 * roll + r.uniform(-tilt, tilt))

    faces = []
    for k in range(16000):
        x, y = W(r.uniform(1.5, 106), r.uniform(-76, 76))
        gx, gy, gz = Ground.normal(H, x, y, 1.6)
        if gz > 0.80:
            continue
        ex, ey = x - e0x, y - e0y
        n, a = ex * nx + ey * ny, -ex * ny + ey * nx
        db = min(math.hypot(x - q[0], y - q[1]) for q in wf["brook"][1:46])
        q = math.hypot(gx, gy)
        cx, cy = gx / q, gy / q                                   # down the slope
        if db < 4.4 or abs(a) < 8 and n < 12:
            continue
        hi, lo = H(x - cx * 3.2, y - cy * 3.2), H(x + cx * 2.2, y + cy * 2.2)
        s = min(1.25, (hi - lo) / 4.2 * 0.98) * r.uniform(0.85, 1.0)
        if s < 0.42 or lo < pool - 1.5 or any((x - f[0]) ** 2 + (y - f[1]) ** 2 + 2.0 * (lo - f[2]) ** 2 < (0.36 * 6.9 * (s + f[3])) ** 2 for f in faces):
            continue
        look = "wet" if lo < pool + 1.0 or db < 6.5 else "cliff"
        # both ends must stand in the slope, or the open scan is seen from the side as a splinter: then a closed block does it
        ends = min(H(x - cx * 1.1 - cy * e * 3.9 * s, y - cy * 1.1 + cx * e * 3.9 * s) for e in (-1, 1))
        if ends < lo + 0.62 * 4.2 * s:
            if all((x - f[0]) ** 2 + (y - f[1]) ** 2 > (2.0 + 1.2 * f[3]) ** 2 for f in faces):
                faces.append((x, y, lo, s * 0.6))
                bedrock(x, y, 3.0 * s + 0.8, look)
            continue
        faces.append((x, y, lo, s))
        yaw = math.degrees(math.atan2(cy, cx))
        # its open upper edge ends in the soil of the step above
        put("dolerite_a", look, x + cx * 0.2 * s, y + cy * 0.2 * s, min(lo, H(x + cx * 1.0, y + cy * 1.0)) - 0.25 * s, yaw + FRONT + r.uniform(-9, 9),
            (s * r.choice((-1, 1)) * r.uniform(1.05, 1.35), s * r.uniform(1.0, 1.5), s * r.uniform(0.95, 1.08)), pitch=r.uniform(-4, 4), roll=r.uniform(-5, 5))
        if len(faces) % 3:                                        # a broken plate lies over the edge
            ux, uy = x - cx * r.uniform(1.4, 2.4), y - cy * r.uniform(1.4, 2.4)      # a closed block: the scanned ledges are open below and stuck out as hollow shelves
            bedrock(ux, uy, r.uniform(1.8, 3.6), look, sink=0.45)
        for g in range(3):                                        # what fell: largest at the foot, soil and ferns between
            o, t = r.uniform(1.8, 4.6), r.uniform(-3.0, 3.0) * s
            bx, by = x + cx * o - cy * t, y + cy * o + cx * t
            if min(math.hypot(bx - q[0], by - q[1]) for q in wf["brook"][1:46]) > 3.4:
                stone(bx, by, r.choice((0.5, 0.8, 1.2, 1.7, 2.4)) * r.uniform(0.8, 1.2), "wet" if look == "wet" else "cliff", sink=0.35)
        for g in range(2):
            px, py = x - cx * r.uniform(1.5, 3.4) - cy * r.uniform(-2, 2), y - cy * r.uniform(1.5, 3.4) + cx * r.uniform(-2, 2)
            plant(px, py, H(px, py) - 0.06, r.choice(("SM_LadyFern_D", "SM_LadyFern_A", "SM_Fern", "SM_Taro_C", "SM_Xanadu_A")), r.uniform(0.7, 1.5))
    # the round backs beside the brook, too gentle for faces: bedrock shows as flat plates along the slope, in broken rows
    plates = []
    for k in range(9000):
        x, y = W(r.uniform(16, 106), r.uniform(-60, 60))
        db = min(math.hypot(x - q[0], y - q[1]) for q in wf["brook"][1:46])
        gx, gy, gz = H.normal(x, y, 2.5)
        z = H(x, y)
        row = (z + 0.9 * math.sin(x * 0.21) + 0.9 * math.sin(y * 0.17 + 1.0)) / 2.6
        if not 5.0 < db < 34 or not 0.62 < gz < 0.985 or z < pool - 12 and db > 24 or abs(row - math.floor(row) - 0.5) > 0.16 or math.sin(x * 0.10 + 1.1 * math.sin(y * 0.13)) < -0.55:
            continue
        size = r.uniform(1.8, 4.2)
        if any((x - q[0]) ** 2 + (y - q[1]) ** 2 < (0.40 * (size + q[2])) ** 2 for q in plates) or any((x - f[0]) ** 2 + (y - f[1]) ** 2 < 9 for f in faces):
            continue
        plates.append((x, y, size))
        m, yaw = size / BLOCKS["tundra"][0], math.degrees(math.atan2(gy, gx)) + 90 + r.uniform(-22, 22)      # long side along the contour
        pitch, roll = lie(H, x, y, yaw, 1.5)
        kz = m * r.uniform(0.55, 0.85)
        put("tundra", "talus", x, y, z - 0.52 * BLOCKS["tundra"][1] * kz, yaw, (m * r.uniform(1.0, 1.3), m * r.uniform(0.75, 1.0), kz), pitch=0.55 * pitch + r.uniform(-5, 5), roll=0.55 * roll + r.uniform(-5, 5))
        c_, w_ = gx / max(math.hypot(gx, gy), 1e-3), gy / max(math.hypot(gx, gy), 1e-3)
        for g in range(4):                                        # rubble below its edge
            o, t = size * r.uniform(0.40, 1.0), size * r.uniform(-0.55, 0.55)
            stone(x + c_ * o - w_ * t, y + w_ * o + c_ * t, r.choice((0.25, 0.4, 0.6, 0.9)), "cliff", sink=0.3)
        if r.random() < 0.6:
            plant(x - c_ * size * 0.45, y - w_ * size * 0.45, H(x - c_ * size * 0.45, y - w_ * size * 0.45) - 0.06, r.choice(("SM_LadyFern_D", "SM_LadyFern_A", "SM_Fern", "SM_GC_TuftTall")), r.uniform(0.7, 1.4))
    # what is still bare between them: broken bedrock wedged together over the whole bed of the gorge, soil only in the joints
    fill, near = [(q[0], q[1], q[2]) for q in plates], {}
    for q in fill + [(f[0], f[1], 4.6 * f[3]) for f in faces]:
        near.setdefault((int(q[0] // 6), int(q[1] // 6)), []).append(q)
    eyes = ((-311, -313), (-344, -327), (-352, -336), (-346, -322))      # where one stands to look at the fall
    for k in range(46000):
        x, y = W(r.uniform(8, 108), r.uniform(-58, 58))
        db = min(math.hypot(x - q[0], y - q[1]) for q in wf["brook"][1:46])
        if not 2.9 < db < 40 or H(x, y) < pool - 14 and db > 26:
            continue
        if r.random() < (db - 24) / 16 or math.sin(x * 0.33 + 1.3 * math.sin(y * 0.21)) * math.sin(y * 0.29 + 1.1) > 0.80:
            continue                                              # thinning out into the forest, a few hollows with soil
        # a few as large as a house, some like a car, many small ones: they came down at different times. The large ones first, the rest fills up
        size = r.uniform(6.5, 11.0) if k < 260 else r.uniform(3.2, 6.0) if k < 1500 else 0.8 + 2.6 * r.random() ** 1.5 * (1 - k / 60000)
        if db < 2.4 + 0.58 * size or size > 3 and any(math.hypot(x - a, y - b) < 3.5 + 1.1 * size for a, b in eyes):
            continue
        i, j = int(x // 6), int(y // 6)
        if any((x - q[0]) ** 2 + (y - q[1]) ** 2 < (0.265 * (size + q[2])) ** 2 for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2) for q in near.get((i + a, j + b), ())):
            continue
        near.setdefault((i, j), []).append((x, y, size))
        look = "wet" if db < 6.0 else "cliff"
        if size > 6:                                              # half buried, tipped over, its broken pieces below it
            bedrock(x, y, size, look, r.choice(("tundra", "granite", "sharp")), 60, 17, 0.32)
            for g in range(9):
                t, q = r.uniform(0, 2 * math.pi), size * r.uniform(0.42, 0.85)
                bx, by = x + q * math.cos(t), y + q * math.sin(t)
                if min(math.hypot(bx - o[0], by - o[1]) for o in wf["brook"][1:46]) > 3.3:
                    stone(bx, by, size * r.uniform(0.07, 0.26), look, sink=0.3)
        else:
            bedrock(x, y, size, look, r.choice(("tundra", "tundra", "sharp", "granite")), 45, 15, 0.28)
        if r.random() < 0.55:                                     # gravel and soil in the gaps
            scree(H, put, r, x + r.uniform(-0.8, 0.8) * size, y + r.uniform(-0.8, 0.8) * size, r.uniform(1.3, 3.4), "talus")
        if r.random() < 0.30:
            px, py = x + r.uniform(-1.2, 1.2) * size * 0.5, y + r.uniform(-1.2, 1.2) * size * 0.5
            plant(px, py, H(px, py) - 0.06, r.choice(("SM_LadyFern_D", "SM_LadyFern_A", "SM_Fern", "SM_Taro_C")), r.uniform(0.6, 1.3))
    # the upper edge on both sides of the lip: the soil that lay open between the last pieces of the cliff
    rim = []
    for k in range(2500):
        n, q = r.uniform(-12, 1.5), r.choice((-1, 1)) * r.uniform(5.5, 46)
        x, y = W(n, q)
        size = r.uniform(1.6, 3.8)
        if abs(q) < 4.2 + 0.55 * size or H(x, y) < lip - 2.5 or any((x - o[0]) ** 2 + (y - o[1]) ** 2 < (0.29 * (size + o[2])) ** 2 for o in rim):
            continue
        rim.append((x, y, size))
        bedrock(x, y, size, "cliff")
        if r.random() < 0.25:
            plant(x + r.uniform(-1, 1), y + r.uniform(-1, 1), H(x, y) - 0.1, r.choice(("SM_LadyFern_D", "SM_Fern", "SM_Xanadu_A")), r.uniform(0.7, 1.4))
    # the slopes of the basin and both flanks of the gorge: a talus. Large blocks lie at the foot of the wall and in heaps, smaller
    # ones and rubble in the gaps between them, soil and plants behind them
    line = wf["brook"][1:38]

    def talus_at(x, y):
        """(share of the ground under rock, largest block) at x, y; None outside"""
        ex, ey = x - e0x, y - e0y
        n, a = ex * nx + ey * ny, -ex * ny + ey * nx
        z = H(x, y)
        db = min(math.hypot(x - q[0], y - q[1]) for q in line)
        dp = math.hypot(x - W(17, 0)[0], y - W(17, 0)[1])
        if n < 1.0 or db < 3.3 and dp > 16 or z < pool - 0.9 and dp < 24 or abs(a) < 7 and n < 10 or H.normal(x, y, 1.5)[2] < 0.45:
            return None
        foot = max(0.0, 1 - (n - 1.0) / 9.0) * max(0.0, min(1.0, (66 - abs(a)) / 14))      # below the wall
        bank = max(0.0, 1 - (db - 3.3) / 13.0) if n > 20 else 0.0
        shore = max(0.0, 1 - abs(dp - 18) / 10.0)
        heap = 0.5 + 0.5 * math.sin(x * 0.23 + 1.7 * math.sin(y * 0.11)) * math.sin(y * 0.29 + 1.3 * math.sin(x * 0.13 + 2.0))
        w = max(foot, 0.85 * bank, 0.8 * shore) * (0.35 + 0.9 * heap)
        return (w, 1.3 + 3.0 * foot + 1.6 * heap) if w > 0.12 else None

    spots = []
    for k in range(9000):
        x, y = W(r.uniform(1, 92), r.uniform(-64, 64)) if k % 2 else W(r.uniform(1, 30), r.uniform(-64, 64))
        t = talus_at(x, y)
        if t and r.random() < t[0]:
            spots.append((x, y, *t))
    laid = []
    for x, y, w, most in spots[:900]:                             # the large ones first; they do not stand in each other
        size = most * r.uniform(0.55, 1.0)
        if size > 1.2 and all((x - q[0]) ** 2 + (y - q[1]) ** 2 > (0.42 * (size + q[2])) ** 2 for q in laid):
            laid.append((x, y, size))
            stone(x, y, size, "wet" if H(x, y) < pool + 0.5 else "cliff", sink=r.uniform(0.2, 0.45))
            for g in range(5):                                    # what broke off lies around it, soil and ferns uphill
                t, q = r.uniform(0, 2 * math.pi), size * r.uniform(0.45, 0.95)
                stone(x + q * math.cos(t), y + q * math.sin(t), size * r.uniform(0.12, 0.38), "cliff", sink=0.25)
            nx_, ny_, _ = H.normal(x, y, 2.0)
            q = math.hypot(nx_, ny_) or 1.0
            for g in range(2):
                px, py = x - nx_ / q * size * 0.6 + r.uniform(-0.6, 0.6), y - ny_ / q * size * 0.6 + r.uniform(-0.6, 0.6)
                if r.random() < 0.6:
                    plant(px, py, H(px, py) - 0.06, r.choice(("SM_LadyFern_D", "SM_LadyFern_A", "SM_Fern", "SM_Fern", "SM_Taro_C", "SM_Xanadu_A")), r.uniform(0.7, 1.5))
    for k, (x, y, w, most) in enumerate(spots[900:]):
        if k % 5 < 2:
            scree(H, put, r, x, y, r.uniform(2.2, 5.2), "talus_wet" if H(x, y) < pool + 0.4 else "talus")
        elif k % 5 < 4:
            stone(x, y, min(0.22 / max(r.random(), 0.03) ** 0.6, 1.3), "wet" if H(x, y) < pool + 0.5 else "cliff", sink=0.25)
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
    for x, y, top, size in sills(wf):
        stone(x, y, size, "wet", top=top)
        STONES.append([round(x, 2), round(y, 2), round(top, 2), round(size * 0.5, 2)])
    # the brook and the channel above the lip: boulders on every step with gaps for the water, large ones along both edges, cobbles
    # between them, thinning out into the bank, ferns behind
    for pts, half, steps in ((wf["brook"][2:46], 2.3, True), (wf["top_stream"][2:17], 2.9, False)):
        for k in range(len(pts) - 1):
            (x0, y0, z0), (x1, y1, z1) = pts[k][:3], pts[k + 1][:3]
            d = math.hypot(x1 - x0, y1 - y0) or 1.0
            tx, ty = (x1 - x0) / d, (y1 - y0) / d
            P = lambda f, o: (x0 + tx * d * f - ty * o, y0 + ty * d * f + tx * o)      # noqa: E731
            for side in (-1, 1):                                 # bedrock in the banks: big ones, half in the soil, wedged along the water
                if (k + (side > 0)) % 2 == 0:
                    size = r.uniform(1.9, 3.3)
                    x, y = P(r.random(), side * (half + 0.36 * size + r.uniform(0.0, 0.5)))
                    block(H, put, r, x, y, size, LOOK["wet"], sink=r.uniform(0.35, 0.5), tilt=8)
                elif steps:
                    size = r.uniform(1.3, 2.3)                   # closed blocks: the scanned ledges are open behind and hung over the bank like a roof
                    x, y = P(r.random(), side * (half + 0.40 * size + r.uniform(0.1, 0.8)))
                    block(H, put, r, x, y, size, LOOK["wet"], sink=r.uniform(0.35, 0.5), tilt=10)
            if steps and z0 - z1 > 0.5:                          # a step: a broken row of boulders holds the pool above it (sills)
                pass
            elif r.random() < 0.45:
                x, y = P(r.random(), r.uniform(-1.3, 1.3))
                stone(x, y, r.uniform(0.7, 1.4), "wet", sink=0.25)
            for side in (-1, 1):
                x, y = P(r.random(), side * (half + r.uniform(0.0, 0.6)))
                stone(x, y, r.uniform(0.7, 2.0), "wet", sink=0.4)
                x, y = P(r.random(), side * (half + r.uniform(0.1, 1.0)))
                bed(x, y, r.uniform(0.5, 0.9), "wet")
                for g in range(2):
                    x, y = P(r.random(), side * (half + 0.4 + 4.5 * r.random() ** 1.8))
                    stone(x, y, min(0.2 / max(r.random(), 0.05) ** 0.7, 1.6), "cliff", sink=0.35)
                if r.random() < 0.8:
                    x, y = P(r.random(), side * (half + r.uniform(1.0, 4.0)))
                    plant(x, y, H(x, y) - 0.05, r.choice(("SM_LadyFern_D", "SM_LadyFern_A", "SM_Fern", "SM_Taro_A", "SM_Taro_C", "SM_Xanadu_A")), r.uniform(0.7, 1.5))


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
    """what fell from the crater wall: cones of blocks that reach into the lake, the largest ones at the bottom and in the water"""
    cx, cy = meta["pois"]["volcano_crater"]["pos"][:2]
    r = random.Random(8)
    falls = [(r.uniform(0, 2 * math.pi), r.uniform(0.04, 0.13), r.uniform(3.0, 11.0)) for k in range(26)]      # direction, width, largest block
    for k in range(13000):
        d, wide, most = falls[k % 26] if k % 7 else (r.uniform(0, 2 * math.pi), 0.0, 2.2)
        u = r.random() ** (1.25 if k % 2 else 2.2)                                      # 0 = out in the water, 1 = high on the fan
        t, q = d + r.gauss(0, wide) * (1.25 - 0.7 * u), 193 + 48 * u
        x, y = cx + q * math.cos(t), cy + q * math.sin(t)
        z, nz = H(x, y), H.normal(x, y, 2.0)[2]
        if not 529.2 < z < 566 or nz < 0.66 or H.rock(x, y) is not None and H.rock(x, y) > Ground.__call__(H, x, y) + 1.5:
            continue
        size = min(0.62 / max(r.random(), 0.015) ** 0.66, most) * (1.25 - 0.75 * u)
        if z < 531.6 and size < 1.4 or size > 4 and z > 548:
            continue
        block(H, put, r, x, y, size, "basalt", sink=0.28, cull=0 if size > 1.5 else 620)
        if k % 4 == 0 and z > 532.2:
            scree(H, put, r, x, y, r.uniform(2.5, 7.0), "basalt", 520)


def slab(H, put, r, x, y, size):
    """a broken plate of lava crust, sunk and tilted, with splinters along one edge"""
    nx, ny, nz = H.normal(x, y, 3.0)
    yaw = r.uniform(0, 360)
    c, w = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    m = size / 4.4
    put("ledge", "basalt", x, y, H(x, y) - 1.45 * m * 0.75, yaw, (m * r.uniform(0.8, 1.2), m * r.uniform(1.0, 1.5), m * 0.75),
        pitch=-math.degrees(math.atan2(nx * c + ny * w, nz)) + r.uniform(-9, 9), roll=math.degrees(math.atan2(-nx * w + ny * c, nz)) + r.uniform(-9, 9), collide=True, cull=0 if size > 3 else 600)
    for g in range(4):
        t, q = r.uniform(0, 2 * math.pi), size * r.uniform(0.45, 0.8)
        s = size * r.uniform(0.08, 0.26)
        px, py = x + q * math.cos(t), y + q * math.sin(t)
        put(r.choice(("boulder_a", "boulder_b")), "basalt", px, py, H(px, py) - 0.35 * s, r.uniform(0, 360), s, pitch=r.uniform(-20, 20), roll=r.uniform(-20, 20), collide=s > 0.7, cull=350)


def lava(meta, H, put, plant):
    """the lava field: broken slabs and blocks along the fronts of the flows, where the ground makes a step"""
    cx, cy = meta["pois"]["volcano_crater"]["pos"][:2]
    r = random.Random(21)
    # in front of the look-out: broken crust and heaps of clinker packed against each other, sharp blocks on and between them, scree in
    # the gaps, ash (the ground) only in the hollows
    fx, fy = 940.0, 885.0
    laid = []

    def free(x, y, d):
        return math.hypot(x - fx, y - fy) > 2.4 + d * 0.5 and all((x - a) ** 2 + (y - b) ** 2 > (0.36 * (d + c)) ** 2 for a, b, c in laid)

    def zone(x, y):
        """red and black by zones of 40 to 90 m, the same rule as in GROUND_HLSL, so that ground and blocks have one colour"""
        f = math.sin(x * 0.07 + 2 * math.sin(y * 0.045)) + math.sin(y * 0.10 + 1.0) + 0.40 * math.sin(x * 0.31 + 1.7 * math.sin(y * 0.27)) + 0.25 * math.sin(y * 0.55 + x * 0.2)
        return "clinker" if f + 0.40 * math.sin(x * 12.9 + y * 7.7) > -0.60 else "clinker_red"      # along the edge both are mixed

    # the fronts of the flows: broken faces side by side along winding lines, one step above the other
    for k in range(9000):
        x, y = (r.uniform(918, 1042), r.uniform(852, 970)) if k % 2 else (fx + r.uniform(2, 60), fy + r.uniform(-14, 52))
        nx, ny, nz = H.normal(x, y, 3.0)
        f = (H(x, y) + 1.3 * math.sin(x * 0.13 + 1.5 * math.sin(y * 0.17)) + 0.8 * math.sin(y * 0.31)) / 3.1
        if nz < 0.74 or nz > 0.985 or abs(f - math.floor(f) - 0.5) > 0.09 or math.hypot(x - fx, y - fy) < 4.0 or math.sin(x * 0.19 + 1.6 * math.sin(y * 0.11)) + 0.6 * math.sin(y * 0.33) < 0.15:
            continue
        m = 0.38 / max(r.random(), 0.12) ** 0.55
        if any((x - a) ** 2 + (y - b) ** 2 < (0.30 * (4.4 * m + c)) ** 2 for a, b, c in laid):
            continue
        laid.append((x, y, 4.4 * m))
        yaw = math.degrees(math.atan2(ny, nx)) + r.uniform(-50, 50)
        pitch, roll = lie(H, x, y, yaw, 1.5)                       # lying on the slope: level ones stuck out of it like scales
        kind, m_ = ("clinker_a", 4.6 * m / 6.0) if r.random() < 0.6 else ("clinker_b", 4.6 * m / 4.8)      # closed crusts: the scanned ledges stood out of the slope as thin plates
        put(kind, zone(x, y), x, y, H(x, y) - (0.62 if kind == "clinker_a" else 0.44) * m_, yaw, (m_ * r.uniform(1.0, 1.4), m_ * r.uniform(0.9, 1.3), m_ * r.uniform(0.9, 1.3)), pitch=0.85 * pitch + r.uniform(-9, 9), roll=0.85 * roll + r.uniform(-9, 9))
        for g in range(3):                                        # its rubble, falling down the slope
            o, t = r.uniform(0.9, 3.2), r.uniform(-1.9, 1.9)
            block(H, put, r, x + nx / math.hypot(nx, ny) * o - ny * t, y + ny / math.hypot(nx, ny) * o + nx * t, r.choice((0.2, 0.3, 0.45, 0.7, 1.1)), zone(x, y), sink=0.25, tilt=28)
    for k in range(5200):
        if k < 2600:                                              # denser where the eye is
            t, q = math.radians(34) + r.uniform(-1.0, 1.0), 4 + 62 * r.random() ** 1.2
            x, y = fx + q * math.cos(t), fy + q * math.sin(t)
        else:
            x, y = r.uniform(918, 1042), r.uniform(852, 970)
        nx, ny, nz = H.normal(x, y, 3.0)
        look = zone(x, y)
        if nz < 0.74:                                             # the steep flank: faces of the flows, no ground drawn out to streaks
            d = r.uniform(4.0, 7.5)
            if not free(x, y, d):
                continue
            # crusts of clinker that lie in the slope: scanned faces and ledges showed their thin open edge here
            kind = "clinker_a" if k % 3 else "clinker_b"
            s, yaw = d / (6.0 if kind == "clinker_a" else 4.8), r.uniform(0, 360)
            pitch, roll = lie(H, x, y, yaw, d * 0.4)
            put(kind, look, x, y, H(x, y) - (0.62 if kind == "clinker_a" else 0.46) * s, yaw, (s * r.uniform(0.9, 1.2), s * r.uniform(0.9, 1.2), s * r.uniform(0.8, 1.1)), pitch=pitch + r.uniform(-6, 6), roll=roll + r.uniform(-6, 6))
            laid.append((x, y, d))
            continue
        if k % 3 == 0:                                            # broken blocks among the clinker, up to 6 m
            d = r.uniform(2.0, 6.0)
            if free(x, y, d):
                laid.append((x, y, d))
                block(H, put, r, x, y, d, look, sink=0.30, tilt=20, kinds=("tundra", "sharp", "granite"))
            continue
        kind = r.choice(("clinker_a", "clinker_a", "clinker_b"))
        d = {"clinker_a": 6.0, "clinker_b": 4.8, "ledge": 4.4, "cluster": 4.0}[kind]
        s = r.uniform(0.55, 1.15)
        if not free(x, y, d * s):
            continue
        laid.append((x, y, d * s))
        yaw = r.uniform(0, 360)
        pitch, roll = lie(H, x, y, yaw, d * s * 0.4)
        z = H(x, y) - {"clinker_a": 0.30, "clinker_b": 0.20, "ledge": 1.05, "cluster": 0.42}[kind] * s
        t = 5 if kind[:4] == "clin" else 11
        put(kind, look, x, y, z, yaw, (s * r.uniform(0.9, 1.15), s * r.uniform(0.9, 1.15), s * r.uniform(0.9, 1.35)), pitch=pitch + r.uniform(-t, t), roll=roll + r.uniform(-t, t))
    for k in range(5600):
        if k < 3900:
            t, q = math.radians(34) + r.uniform(-1.0, 1.0), 2.2 + 52 * r.random() ** 1.4
            x, y = fx + q * math.cos(t), fy + q * math.sin(t)
        else:
            x, y = r.uniform(918, 1042), r.uniform(852, 970)
        hollow = math.sin(x * 0.31 + 1.4 * math.sin(y * 0.23)) * math.sin(y * 0.27 + 2.0)
        if hollow > 0.72 or math.hypot(x - fx, y - fy) < 2.0:       # ash stays free here
            continue
        if k % 5 < 2:
            scree(H, put, r, x, y, r.uniform(1.4, 4.4), zone(x, y), 260)
        else:
            block(H, put, r, x, y, min(0.16 / max(r.random(), 0.02) ** 0.62, 1.9), zone(x, y), sink=0.22, tilt=28, kinds=("sharp",))
    # the ground between them is itself broken crust: flat clinker plates that grow out of the ash, edge to edge around the look-out
    crust = {}
    for k in range(9000):
        if k < 6500:
            t, q = math.radians(30) + r.uniform(-1.25, 1.25), 2.0 + 60 * r.random() ** 0.8
            x, y = fx + q * math.cos(t), fy + q * math.sin(t)
        else:
            x, y = r.uniform(910, 1050), r.uniform(845, 978)
        d = r.uniform(3.0, 5.0) if k < 260 else r.uniform(1.6, 3.0) if k < 1500 else 0.5 + 1.3 * r.random() ** 1.5
        i, j = int(x // 4), int(y // 4)
        if math.hypot(x - fx, y - fy) < 1.6 + 0.5 * d or any((x - q[0]) ** 2 + (y - q[1]) ** 2 < (0.34 * (d + q[2])) ** 2 for a in (-1, 0, 1) for b in (-1, 0, 1) for q in crust.get((i + a, j + b), ())):
            continue
        if math.sin(x * 0.21 + 1.4 * math.sin(y * 0.17)) * math.sin(y * 0.24 + 0.7) > 0.72:
            continue                                              # pockets of ash
        crust.setdefault((i, j), []).append((x, y, d))
        # plates and blocks with broken edges, tilted against each other, fine rubble around each (scanned clinker laid flat looked like worms)
        look, kind = zone(x, y), r.choice(("tundra", "sharp", "sharp", "granite"))
        s, yaw = d / BLOCKS[kind][0], r.uniform(0, 360)
        pitch, roll = lie(H, x, y, yaw, 0.4 * d)
        flat = r.uniform(0.45, 1.05)
        put(kind, look, x, y, H(x, y) - 0.30 * BLOCKS[kind][1] * s * flat, yaw, (s * r.uniform(1.0, 1.3), s * r.uniform(0.9, 1.2), s * flat), pitch=pitch + r.uniform(-14, 14), roll=roll + r.uniform(-14, 14),
            collide=d > 1.2, cull=0 if d > 2 else 420 if d > 1 else 220)
        if math.hypot(x - fx, y - fy) < 38:
            if d > 0.9:
                scree(H, put, r, x + r.uniform(-0.3, 0.3) * d, y + r.uniform(-0.3, 0.3) * d, 1.7 * d, look, 260)
            for g in range(int(1.4 + 1.5 * d)):
                t, q = r.uniform(0, 2 * math.pi), d * r.uniform(0.45, 0.85)
                block(H, put, r, x + q * math.cos(t), y + q * math.sin(t), max(0.12, d * r.uniform(0.05, 0.22)), look, sink=0.22, tilt=30, kinds=("sharp", "granite"))
    # the flank of the cone beside the look-out: outcrops in rows down the ribs, rubble below them, so that its outline is broken
    for k in range(4000):
        t, q = math.atan2(fy - cy, fx - cx) + r.uniform(-0.62, 0.62), r.uniform(268, 440)
        x, y = cx + q * math.cos(t), cy + q * math.sin(t)
        d = r.uniform(3.0, 9.0) if r.random() < 0.6 else r.uniform(1.8, 3.0)
        rib = math.sin(t * 46 + 0.02 * q) + 0.6 * math.sin(q * 0.13 + 3 * math.sin(t * 9))
        if rib < 0.55 or 915 < x < 1045 and 850 < y < 972 or H(x, y) < 380 or not free(x, y, d):
            continue
        laid.append((x, y, d))
        kind = "clinker_a" if k % 3 else "clinker_b"
        s, yaw = d / BLOCKS[kind][0], r.uniform(0, 360)
        pitch, roll = lie(H, x, y, yaw, 0.4 * d)
        put(kind, zone(x, y), x, y, H(x, y) - (0.62 if kind == "clinker_a" else 0.40) * s, yaw, (s * r.uniform(0.9, 1.3), s * r.uniform(0.9, 1.3), s * r.uniform(0.9, 1.5)), pitch=0.8 * pitch + r.uniform(-8, 8), roll=0.8 * roll + r.uniform(-8, 8), collide=d > 3)
    for k in range(60):
        x, y = r.uniform(925, 1035), r.uniform(858, 962)
        if math.hypot(x - fx, y - fy) > 7 and free(x, y, 1.0):
            plant(x, y, H(x, y) - 0.04, r.choice(("SM_GC_TuftDry", "SM_GC_TuftTall", "SM_Fern")), r.uniform(0.8, 1.4))
    done = 0
    for k in range(5000):
        if done >= 110:
            break
        near = r.random() < 0.45
        t, q = (r.gauss(-0.04, 0.35), r.uniform(330, 480)) if near else (r.uniform(0, 2 * math.pi), r.uniform(300, 560))
        x, y = cx + q * math.cos(t), cy + q * math.sin(t)
        if H.rock(x, y) is not None or 915 < x < 1050 and 848 < y < 975 or H(x, y) < 330:
            continue
        a, b = H.normal(x, y, 3.0)[2], H.normal(x, y, 14.0)[2]
        if b - a < 0.035:                                           # only at a step
            continue
        if done % 2:
            slab(H, put, r, x, y, r.uniform(2.0, 5.0))
        else:
            group(H, put, r, x, y, r.choice((0.9, 1.3, 1.8, 2.6)), n=4)
        done += 1


def letters(meta, H, plant):
    """bushes around the clearing of the SPEEDSEAT letters, in uneven tongues: its edge was a stamped oval"""
    p = meta["pois"]["letters"]
    (x0, y0), a = p["pos"][:2], math.radians(p["face_deg"])
    r = random.Random(77)
    for k in range(520):
        t = r.uniform(0, 2 * math.pi)
        q = 1.0 - 0.55 * r.random() ** 1.6 * (0.55 + 0.45 * math.sin(5 * t + 1.3) * math.sin(3 * t))
        v, u = 196 * q * math.cos(t), 58 * q * math.sin(t)
        if abs(v) < 122 and abs(u) < 17:
            continue
        x, y = x0 + math.cos(a) * u - math.sin(a) * v, y0 + math.sin(a) * u + math.cos(a) * v
        plant(x, y, H(x, y) - 0.15, r.choice(("SM_Bush_A", "SM_Bush_B", "SM_Bush_C", "SM_TreeFern_A")), r.uniform(0.7, 1.7), 2200.0)
    # the trees below the letters are kept out in a box of 104 x 290 m (places.py): growth comes in from its three free edges in bays and
    # tongues, tall outside and low towards the letters, so that the box cannot be seen
    for k in range(5200):
        u, v = r.uniform(-107, -4), r.uniform(-196, 96)          # down the slope, along the letters
        w_ = v + 50
        e = min(u + 107, 146 - abs(w_))
        reach = 48 + 34 * math.sin(0.045 * v + 0.05 * u + 1.0) + 16 * math.sin(0.13 * v - 0.09 * u)      # the letters stand on a shelf 9 m higher, bushes no longer hide them
        if e < 0 or e > reach or abs(v) < 122 and u > -22:
            continue
        x, y = x0 + math.cos(a) * u - math.sin(a) * v, y0 + math.sin(a) * u + math.cos(a) * v
        plant(x, y, H(x, y) - 0.2, r.choice(("SM_Bush_A", "SM_Bush_B", "SM_Bush_C", "SM_TreeFern_A", "SM_TreeFern_A")), r.uniform(0.7, 1.2) + 1.3 * max(0.0, 1 - e / 30), 4000.0)


def headland(meta, H, put):
    """the cliff below the lighthouse: rock faces where the ground is steepest, fallen blocks in the surf"""
    lx, ly = meta["pois"]["lighthouse"]["pos"][:2]
    r = random.Random(31)
    for k in range(76):
        t = math.radians(-35 + 155 * (k + r.random()) / 76)
        c, w = math.cos(t), math.sin(t)
        q = next((q / 2 for q in range(60, 400) if H(lx + c * q / 2, ly + w * q / 2) < 9.0), None)
        if q is None:
            continue
        x, y = lx + c * q, ly + w * q
        nx, ny, nz = H.normal(x, y, 3.0)
        if nz < 0.72 and k % 2 == 0:
            s = r.uniform(1.3, 2.2)
            put("dolerite_a", "cliff", x - nx * 0.9 * s, y - ny * 0.9 * s, r.uniform(1.0, 9.0), math.degrees(math.atan2(ny, nx)) + FRONT + r.uniform(-12, 12),
                (s * r.choice((-1, 1)) * r.uniform(0.9, 1.2), s, s * r.uniform(0.9, 1.3)), pitch=r.uniform(-5, 5), roll=r.uniform(-6, 6))
        f = next((v / 2 for v in range(int(q * 2), int(q * 2) + 90) if H(lx + c * v / 2, ly + w * v / 2) < 0.2), None)
        if f:
            for g in range(2):
                o = f + r.uniform(-9, 4)
                size = r.choice((1.2, 1.8, 2.8, 4.2))
                px, py = lx + c * o + r.uniform(-4, 4), ly + w * o + r.uniform(-4, 4)
                if H(px, py) > 4.0:                                # not on the edge of the cliff
                    continue
                put(r.choice(("boulder_a", "boulder_b")), "arch", px, py, min(H(px, py), H(px + c * 0.35 * size, py + w * 0.35 * size)) - 0.15 * size, r.uniform(0, 360), size, pitch=r.uniform(-20, 20), roll=r.uniform(-20, 20))


def arch(meta, put, plant, B):
    """the sea arch: fallen blocks at the foot, shrubs on top (Tools/build_rocks.py)"""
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

    def yaw_of(x, y, nx, ny):
        (a0, b0), (a1, b1) = world(x, y), world(x + nx, y + ny)
        return math.degrees(math.atan2(b1 - b0, a1 - a0))
    # the rock one sees is scanned: broken faces side by side on the core, closed blocks wedged in between, all in level beds
    for kind, x, y, z, nx, ny, m, deep in d["faces"]:
        put(kind, "arch", *world(x - 0.3 * m * nx, y - 0.3 * m * ny), z, yaw_of(x, y, nx, ny) + FRONT + r.uniform(-7, 7), (m * r.choice((-1, 1)) * r.uniform(1.0, 1.15), m * deep, m * r.uniform(1.0, 1.12)),
            pitch=r.uniform(-3, 3), roll=r.uniform(-4, 4), collide=abs(y) > 27)
    # fewer and larger ones than the list has places, tall like broken blocks: many flat ones of one size looked like scales
    stand = {}
    for x, y, z, nx, ny, size in sorted(d["fill"], key=lambda q: -q[5] * r.uniform(0.6, 1.4)):
        size *= r.uniform(1.0, 1.5) if abs(y) < 27 else r.uniform(1.0, 2.1)
        c_ = (int(x // 9), int(y // 9), int(z // 9))
        if any((x - o[0]) ** 2 + (y - o[1]) ** 2 + (z - o[2]) ** 2 < (0.31 * (size + o[3])) ** 2 for a in (-1, 0, 1) for b in (-1, 0, 1) for e in (-1, 0, 1) for o in stand.get((c_[0] + a, c_[1] + b, c_[2] + e), ())):
            continue
        stand.setdefault(c_, []).append((x, y, z, size))
        x, y = x - 0.13 * size * nx, y - 0.13 * size * ny
        kind = r.choice(("tundra", "sharp", "granite", "granite"))
        m = size / BLOCKS[kind][0]
        kz = m * r.uniform(0.9, 1.7)
        put(kind, "arch", *world(x, y), z - 0.5 * BLOCKS[kind][1] * kz, yaw_of(x, y, nx, ny) + 90 + r.uniform(-18, 18), (m * r.uniform(0.95, 1.3) * r.choice((-1, 1)), m * r.uniform(0.9, 1.15), kz),
            pitch=r.uniform(-9, 9), roll=r.uniform(-9, 9), collide=abs(y) > 27)
    for x, y, z, nx, ny, nz in d["walls"]:
        if z < 11:                                                 # what fell off lies in the water below
            for g in range(r.choice((3, 5, 7, 9))):
                k = min(1.3 / max(r.random(), 0.04) ** 0.62, 9.5)
                q = r.uniform(-0.25, 0.42) * k                     # they lean on the foot of the rock: further out they would swim on the water
                xx, yy = x + nx * q + r.uniform(-1, 1), y + ny * q + r.uniform(-1, 1)
                if abs(yy) < 24 and abs(xx) < 34:                   # the way through stays free
                    continue
                kind = r.choice(("tundra", "sharp", "granite"))
                long, high = BLOCKS[kind]
                big = k / long
                put(kind, "arch", *world(xx, yy), r.uniform(-0.75, -0.35) * high * big, r.uniform(0, 360), (big * r.uniform(0.8, 1.2), big * r.uniform(0.8, 1.2), big), pitch=r.uniform(-25, 25), roll=r.uniform(-25, 25))
    for x, y, z in d["spots"]:
        if r.random() < 0.55:
            plant(*world(x, y), z - 0.45, r.choice(("SM_Bush_A", "SM_Bush_B", "SM_GC_TuftTall", "SM_GC_TuftTall", "SM_Agave", "SM_GC_SwardLong")), r.uniform(0.6, 1.2))
