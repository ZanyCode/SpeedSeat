"""What surrounds the landmarks: the keeper's yard at the lighthouse, the jungle that closes in on the ruin, the reef and the sand round the
sunken Catalina. Called by places.py (island) and Tools/dev/stages/landmarks.py (test scene); everything hangs on H(x, y), the ground's height."""
import math
import random

import unreal

import kit
import landmarks
import village

FOLDER = "Places/EasterEggs"


def plant(name):
    return unreal.load_asset(f"/Game/Flight/Vegetation/Plants/SM_{name}")


def fab(stem, size="Low", tier=3):
    key = stem.rsplit("_", 1)[1]
    return unreal.load_asset(f"/Game/Fab/Megascans/3D/{stem}/{size}/{key}_tier_{tier}/StaticMeshes/{key}_tier_{tier}")


def set_down(inst, H, mesh, x, y, yaw, k, sink=0.05, dz=0.0, pitch=0.0, roll=0.0, flat=1.0):
    if mesh:
        inst(mesh, (x * 100, y * 100, (H(x, y) - sink + dz) * 100), yaw, (k, k, k * flat), folder=FOLDER, collide=False, pitch=pitch, roll=roll)


def decal(spawn, H, name, kind, x, y, yaw, along, lateral, order, depth=6.0):
    a = kit.ground_decal(spawn, "Landmark" + name, landmarks.special(kind), x, y, H(x, y), yaw, along, lateral, depth, order)
    a.set_folder_path(FOLDER)


def way(spawn, H, name, pts, order=3):
    """a worn path along points: overlapping pieces, so that it neither breaks nor ends in the open"""
    n = 0
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        L, yaw = math.hypot(bx - ax, by - ay), math.degrees(math.atan2(by - ay, bx - ax))
        m = max(1, round(L / 9.0))
        for i in range(m):
            t = (i + 0.5) / m
            decal(spawn, H, f"{name}Way{n}", "path", ax + (bx - ax) * t, ay + (by - ay) * t, yaw, L / m + 9.0, 4.2, order)
            n += 1


def spline(pts, step=1.0):
    """points every `step` metres along a rounded line"""
    P = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        m = max(1, int(math.hypot(c[0] - b[0], c[1] - b[1]) / step))
        for i in range(m):
            t = i / m
            out.append(tuple(0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out + [tuple(pts[-1])]


# ---------------------------------------------------------------------------------------------------------------- lighthouse
YARD = (-17.0, 27.0, -25.0, 31.0)          # x and y range of the keeper's yard, from the tower
HOUSE, SHED = (1.0, 21.5), (-7.0, -17.5)
WAYS = {"Sea": [(7.5, 0), (16, 1.5), (28, 0), (44, 5), (62, 2), (80, 7), (92, 6)], "House": [(12, 1.0), (11, 9), (4.4, 18.0)], "Shed": [(11, -1.0), (6, -9), (-2.5, -14.5)]}


def lighthouse(spawn, inst, c, H, x0, y0):
    """yard with a picket fence, the keeper's cottage, a shed, washing, water tank and boat; the path goes on to a look-out over the sea"""
    rnd = random.Random(41)
    at = lambda u, v: (x0 + u, y0 + v)      # noqa: E731
    put = lambda n, u, v, yaw=0.0, cols=None, dz=0.0, **k: n in c.kit and village.put(c, n, x0 + u, y0 + v, H(x0 + u, y0 + v) + dz, yaw, cols, FOLDER, **k)      # noqa: E731
    decal(spawn, H, "YardGrass", "yard", *at(6, 3), 0, 92, 92, 1, 30.0)
    decal(spawn, H, "HeadGrass", "yard", *at(62, 2), 0, 74, 66, 1, 20.0)
    for k_, pts in WAYS.items():
        way(spawn, H, "Lh" + k_, [at(*p) for p in pts])
    put("house_cottage", *HOUSE, 315, (0.66, 0.64, 0.56, 0.30, 0.075, 0.045, 0.07, 0.13, 0.26))
    put("hut_fisher", *SHED, 30, (0.42, 0.40, 0.34, 0.24, 0.23, 0.22, 0.06, 0.16, 0.14))
    lo_u, hi_u, lo_v, hi_v = YARD
    line = [(lo_u, lo_v), (hi_u, lo_v), (hi_u, -2.0), None, (hi_u, 3.6), (hi_u, hi_v), (lo_u, hi_v), (lo_u, lo_v)]
    for a, b in zip(line, line[1:]):
        if a is None or b is None:
            continue
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, round(L / 8.0))
        for i in range(n):
            (ax, ay), (bx, by) = (at(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in (i / n, (i + 1) / n))
            az, bz, d = H(ax, ay), H(bx, by), L / n
            if "fence_garden" in c.kit:
                village.put(c, "fence_garden", (ax + bx) / 2, (ay + by) / 2, (az + bz) / 2 - 0.03, math.degrees(math.atan2(by - ay, bx - ax)) - 90, (0.62, 0.61, 0.56) * 3, FOLDER,
                            (1, d / 10.0, 1), roll=-math.degrees(math.atan2(bz - az, d)))
            for _ in range(int(d * 1.6)):                                  # weeds that no scythe reaches
                t, o = rnd.random(), rnd.gauss(0, 0.22)
                set_down(inst, H, plant(rnd.choice(("GC_TuftTall", "GC_Tuft", "GC_SwardLong", "GC_TuftTall"))), ax + (bx - ax) * t + o, ay + (by - ay) * t + o, rnd.uniform(0, 360), rnd.uniform(1.0, 1.7))
    for n, u, v, yaw in (("water_tank", -3.4, 26.0, 0), ("bin_barrel", 5.4, 25.5, 40), ("crate_stack", -3.0, -21.5, 20), ("bin_barrel", -1.8, -20.4, 0), ("bin_barrel", -11.5, -13.0, 75),
                         ("laundry_line", 15.5, 21.5, 65), ("bench", 7.6, 19.0, 340), ("bench", 88.5, 9.5, 5), ("boat_dinghy", 6.5, -19.0, 115), ("chicken", 11.0, 13.0, 40), ("chicken", 12.6, 14.4, 200),
                         ("chicken", 9.8, 11.2, 310), ("person_stand", 13.8, 3.6, 190)):
        put(n, u, v, yaw)
    # the look-out: a low wall of field stones along the edge, a flat place in front of it
    rocks = [m for m in (unreal.load_asset(f"/Game/Fab/Megascans/3D/Tundra_Icelandic_Rock_Boulder_Volcanic_Medium_{k_}/Medium/SM_{k_[3:]}_tier_2/StaticMeshes/SM_{k_[3:]}_tier_2") for k_ in ("25_yicrbes", "32_yibmaat")) if m]
    decal(spawn, H, "LookOut", "gravel", *at(90, 7), 0, 13, 13, 3)
    for i in range(34 if rocks else 0):
        m = rnd.choice(rocks)
        w = max(m.get_bounds().box_extent.x, m.get_bounds().box_extent.y) / 50
        a = math.radians(-78 + 156 * i / 33)
        k = rnd.uniform(0.55, 0.95) / w
        set_down(inst, H, m, x0 + 89 + 6.4 * math.cos(a) + rnd.uniform(-.12, .12), y0 + 7.5 + 7.4 * math.sin(a) + rnd.uniform(-.12, .12), rnd.uniform(0, 360), k, 0.10)
    # beds and shrubs at the walls, palms and trees inside the fence and along the way
    for n, u, v, k in (("Bougainvillea", 6.0, 24.5, 0.9), ("Bougainvillea", -3.6, 18.0, 0.7), ("Banana_A", -10.5, 26.0, 0.8), ("Banana_A", -12.6, 24.2, 0.9), ("Banana_B", -11.8, 28.0, 0.75), ("Agave", 10.2, 4.6, 0.8),
                       ("Agave", 10.4, -4.4, 0.9), ("Agave", 25.2, 5.2, 0.7), ("Agave", 25.3, -3.6, 0.8), ("Palm_A", 21.0, 27.0, 0.85), ("Palm_C", -13.5, 9.0, 0.9), ("Palm_B", 20.5, -20.5, 0.8), ("FlameTree", -11.0, -6.0, 0.5),
                       ("Palm_C", 55.0, 27.0, 0.9), ("Palm_A", 62.0, 31.0, 0.8), ("Palm_B", 58.0, -29.0, 0.9), ("Palm_A", 49.0, -33.0, 0.8), ("YoungPalm_A", 66.0, 26.0, 1.0), ("YoungPalm_B", 53.5, -25.0, 1.0)):
        set_down(inst, H, plant(n), *at(u, v), rnd.uniform(0, 360), k, 0.08)
    ways = [p for pts in WAYS.values() for p in spline(pts, 1.5)]
    grass, tall = [plant(n) for n in ("GC_Sward", "GC_SwardDense", "GC_SwardLong", "GC_Tuft")], [plant(n) for n in ("GC_TuftTall", "GC_SwardLong", "GC_TuftTall", "GC_Rosette")]
    shrubs = [plant(n) for n in ("Bush_A", "Bush_B", "Bush_C", "Bougainvillea", "Fern", "Agave", "Xanadu_A")]

    def free(u, v, r):
        return (math.hypot(u, v) > 9.4 + r and min(math.hypot(u - p[0], v - p[1]) for p in ways) > 1.5 + r and math.hypot(u - HOUSE[0], v - HOUSE[1]) > 5.0 + r
                and math.hypot(u - SHED[0], v - SHED[1]) > 5.0 + r and math.hypot(u - 90, v - 7) > 6.0 + r)
    n = 0
    for i in range(1500):                                                  # closed grass in the yard, meadow with clumps on the headland
        inside = i % 5 < 3
        u, v = (rnd.uniform(lo_u, hi_u), rnd.uniform(lo_v, hi_v)) if inside else (rnd.uniform(28, 94), rnd.gauss(3, 13))
        if free(u, v, 0.2):
            set_down(inst, H, rnd.choice(grass if inside or i % 2 else tall), *at(u, v), rnd.uniform(0, 360), rnd.uniform(1.0, 1.6), 0.03)
            n += 1
    for i in range(24):                                                    # thickets of shrubs outside the fence: towards the trees and along the edges of the headland
        a = rnd.uniform(35, 325)
        r = rnd.uniform(36, 54)
        cu, cv = 5 + math.cos(math.radians(a)) * r, 3 + math.sin(math.radians(a)) * r
        for j in range(rnd.randint(4, 8)):
            u, v = cu + rnd.gauss(0, 2.4), cv + rnd.gauss(0, 2.4)
            if free(u, v, 1.5) and not (lo_u - 1 < u < hi_u + 1 and lo_v - 1 < v < hi_v + 1):
                set_down(inst, H, rnd.choice(shrubs), *at(u, v), rnd.uniform(0, 360), rnd.uniform(0.6, 1.4), 0.12)
                n += 1
    for pts in WAYS.values():                                              # edges of the paths
        for p in spline(pts, 0.8):
            for s in (1, -1):
                o = s * rnd.uniform(1.5, 2.6)
                if math.hypot(p[0], p[1] + o) > 9.4:
                    set_down(inst, H, rnd.choice(grass), x0 + p[0] + rnd.uniform(-.4, .4), y0 + p[1] + o, rnd.uniform(0, 360), rnd.uniform(0.8, 1.3), 0.03)
    return n


# ---------------------------------------------------------------------------------------------------------------- ruin
TIERS = ((11.0, 2.4), (8.75, 4.7), (6.6, 6.9), (4.6, 8.9))          # half width and top of the terraces (Tools/build_landmarks.py)


def ruin(spawn, inst, H, x0, y0, yaw, base):
    """litter and moss instead of bare soil, undergrowth in patches, trees up to the walls, ferns and small trees on the terraces, vines down the sides"""
    rnd = random.Random(52)
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    at = lambda u, v: (x0 + u * c - v * s, y0 + u * s + v * c)      # noqa: E731
    lane = lambda u, v, w: u > 0 and abs(v) < w + 0.09 * u      # noqa: E731  (the way up to the stair, and the look at it from the air)
    decal(spawn, H, "RuinForest", "forest", *at(2, 0), yaw, 112, 112, 1, 40.0)
    way(spawn, H, "Ruin", [at(*p) for p in ((13.5, 0), (21, 0.6), (30, -1.5), (41, 1.5), (54, -2))])
    big, small = [plant(n) for n in ("LadyFern_A", "LadyFern_B", "Taro_A", "Taro_B", "Taro_C", "Xanadu_A", "Xanadu_B", "Bush_A", "Bush_C", "Fern", "TreeFern_A")], \
                 [plant(n) for n in ("Fern", "LadyFern_C", "LadyFern_D", "GC_Rosette", "GC_TuftTall", "Taro_E", "Xanadu_C", "GC_SwardLong")]
    litter = [plant(n) for n in ("GC_Leaves", "GC_Twigs", "GC_Leaves", "GC_Stones", "GC_DriftDry")]
    n = 0
    for i in range(95):                                                    # patches: one kind leads, others mixed in; close together behind and beside, low in front
        r, a = 13.0 + 33 * rnd.random() ** 0.9, rnd.uniform(0, 360)
        cu, cv = math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r
        lead = rnd.choice(big)
        for j in range(rnd.randint(7, 13)):
            u, v = cu + rnd.gauss(0, 1.9), cv + rnd.gauss(0, 1.9)
            if max(abs(u), abs(v)) < 11.6 or lane(u, v, 2.4):
                continue
            low = lane(u, v, 6.0)
            m = rnd.choice(small) if low or rnd.random() < 0.35 else lead if rnd.random() < 0.7 else rnd.choice(big)
            set_down(inst, H, m, *at(u, v), rnd.uniform(0, 360), rnd.uniform(0.9, 1.5) * (1.0 if low else 1.35), 0.10)
            n += 1
    for i in range(420):
        r, a = 11.5 + 30 * rnd.random() ** 1.2, rnd.uniform(0, 360)
        u, v = math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r
        if max(abs(u), abs(v)) > 11.4 and not lane(u, v, 0.9):
            set_down(inst, H, rnd.choice(litter), *at(u, v), rnd.uniform(0, 360), rnd.uniform(0.9, 1.5), 0.03)
    for name, u, v, k in (("RainTree_B", -15.5, -13.0, 0.75), ("RainTree_A", -17.0, 11.0, 0.8), ("Kapok", -27.0, -3.0, 0.7), ("RainTree_C", 1.0, -20.5, 0.7), ("RainTree_B", 3.0, 25.0, 0.7), ("TreeFern_A", 12.5, -15.0, 1.2),
                          ("TreeFern_B", 14.8, -17.4, 1.0), ("TreeFern_B", -13.6, 3.5, 1.2), ("TreeFern_A", -14.2, -4.6, 1.1), ("Banana_A", 13.0, 19.0, 1.0), ("Banana_B", 11.0, 20.6, 1.1), ("Banana_A", 7.5, -15.2, 0.9),
                          ("Palm_C", -13.2, -8.4, 0.8), ("Palm_A", 16.5, 23.5, 0.9), ("Palm_C", 22.0, -18.5, 0.85), ("YoungPalm_A", 18.0, -12.2, 1.2), ("YoungPalm_C", 12.5, 17.5, 1.2), ("YoungPalm_B", -4.0, 14.5, 1.2),
                          ("RainTree_A", 29.0, -25.0, 0.75), ("RainTree_C", 14.0, 35.0, 0.75), ("TreeFern_A", 25.5, 13.5, 1.0), ("TreeFern_B", 26.5, -12.8, 1.1)):
        set_down(inst, H, plant(name), *at(u, v), rnd.uniform(0, 360), k, 0.25)
    # on the building: one tree on the shrine's platform, seedlings and ferns on the ledges, thickest at the back and in the corners
    top = lambda name, u, v, z, k: inst(plant(name), (at(u, v)[0] * 100, at(u, v)[1] * 100, (base + z - 0.06) * 100), rnd.uniform(0, 360), (k, k, k), folder=FOLDER, collide=False)      # noqa: E731
    top("RainTree_B", -3.4, -3.6, 8.7, 0.34)
    for hw, z in TIERS:
        for i in range(int(hw * 6.0)):
            t, side = rnd.uniform(-hw, hw), rnd.randrange(4)
            o = hw - rnd.uniform(0.35, 1.7)
            u, v = ((o, t), (t, o), (-o, t), (t, -o))[side]
            if (u > 0 and abs(v) < 3.3) or math.hypot(u - 9.8, v - 9.8) < 3.4 + z * 0.62 or abs(t) > hw - 0.4:
                continue
            kind = rnd.choice(("Fern", "LadyFern_C", "GC_Rosette", "GC_Tuft", "GC_TuftTall", "LadyFern_D", "GC_Leaves", "GC_Sward", "Xanadu_C"))
            top(kind, u, v, z, rnd.uniform(0.5, 1.05))
    for i in range(46):                                                    # on the heap of rubble in the fallen corner (its slope: 4.6 .. 13 m out)
        a, r = math.radians(45 + rnd.uniform(-34, 34)), rnd.uniform(5.5, 12.0)
        u, v = 4.6 + math.cos(a) * r, 4.6 + math.sin(a) * r
        top(rnd.choice(("Fern", "GC_Leaves", "GC_Twigs", "LadyFern_C", "GC_Tuft", "GC_Rosette")), u, v, max(1.65, 3.2 - (r - 5.5) * 0.30), rnd.uniform(0.6, 1.1))
    log_ = unreal.load_asset("/Game/Flight/Vegetation/Plants/SM_DeadLog")
    for u, v, w, k in ((16.5, -7.5, 60, 1.0), (24.0, 9.0, 205, 0.9), (-6.0, 15.8, 10, 1.0)):
        set_down(inst, H, log_, *at(u, v), w, k, 0.1)
    return n


# ---------------------------------------------------------------------------------------------------------------- Catalina
def catalina(inst, meshes, H, x0, y0, yaw, base):
    """a reef that has grown round the wreck: coral heads in groups with single corals between them, sand drifted against the hull, debris in the lee"""
    rnd = random.Random(9)
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    at = lambda u, v: (x0 + u * c - v * s, y0 + u * s + v * c)      # noqa: E731

    def put(name, u, v, turn, k, dz=0.0, flat=1.0, z=None):
        x, y = at(u, v)
        g = H(x, y)
        if name in meshes and (z is not None or g < -1.5):
            inst(meshes[name], (x * 100, y * 100, ((base + z if z is not None else g + dz) * 100)), yaw + turn, (k, k, k * flat), folder=FOLDER, collide=False)
    for u, v, turn, k in ((5.0, 2.2, 180, 1.0), (-1.5, 2.0, 184, 1.1), (-6.0, 1.6, 172, 0.8), (6.5, -2.0, 2, 0.9), (0.5, -2.1, -6, 0.8), (-7.5, -1.4, 8, 0.8), (9.9, 0.4, 268, 0.6)):          # drifts, the steep side to the hull
        put("egg_sand_drift", u, v, turn, k, -0.05, rnd.uniform(0.8, 1.15))
    put("egg_wreck_debris", -12.5, 5.5, 30, 1.0, 0.0)
    put("egg_wreck_debris", 6.0, -9.0, 200, 0.8, -0.05)
    n = 0
    heads, used = ("egg_reef_head", "egg_reef_head_b", "egg_reef_head_c"), []
    for gu, gv, cnt, spread in ((9.5, 9.0, 6, 3.4), (-4.0, 11.5, 4, 2.4), (-16.0, -4.0, 5, 3.6), (2.0, -13.0, 6, 4.2), (18.0, -3.0, 3, 2.0), (-9.0, -13.0, 4, 3.4), (24.0, 11.0, 5, 5.0), (-21.0, 9.0, 4, 4.4), (10.0, -22.0, 5, 5.0), (-6.0, 24.0, 5, 5.5)):
        for i in range(cnt):                                               # no two of a kind side by side, big ones apart
            u, v = gu + rnd.gauss(0, spread), gv + rnd.gauss(0, spread * 0.8)
            g = H(*at(u, v))
            k = min(rnd.choice((0.35, 0.5, 0.7, 0.9, 1.3)), max(0.3, (-g - 0.7) / 1.6))
            if (abs(v) < 3.4 and abs(u) < 12) or any(math.hypot(u - a_, v - b_) < 1.3 * (k + c_) for a_, b_, c_ in used):
                continue
            used.append((u, v, k))
            put(heads[(i + len(used)) % 3], u, v, rnd.uniform(0, 360), k, -0.15 - 0.2 * k, rnd.uniform(0.7, 1.2))
            n += 1
        for i in range(cnt * 5):                                           # small ones gather round them and thin out
            u, v = gu + rnd.gauss(0, spread * 1.5), gv + rnd.gauss(0, spread * 1.3)
            if abs(v) > 2.6 or abs(u) > 11:
                put("egg_reef_" + rnd.choice(("brain", "branch", "branch", "sponge")), u, v, rnd.uniform(0, 360), rnd.uniform(0.25, 1.0) ** 1.3, -0.06, rnd.uniform(0.7, 1.1))
                n += 1
    for i in range(26):                                                    # growth on the aircraft: along the back of the hull and on the engines' lee
        u = rnd.uniform(-7.5, 7.0)
        put("egg_reef_" + rnd.choice(("brain", "branch", "sponge")), u, rnd.uniform(-0.5, 0.5), rnd.uniform(0, 360), rnd.uniform(0.16, 0.38), z=2.72 if u < 4.5 else 2.45)
    return n


# ---------------------------------------------------------------------------------------------------------------- Electra
def electra(inst, meshes, H, x0, y0, yaw):
    """sand washed up against the hull and under the wings, a few corals in the lee"""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    n = 0
    for name, u, v, turn, k, f in (("egg_sand_drift", 1.5, 1.6, 180, 0.9, 1.0), ("egg_sand_drift", -2.6, 1.3, 172, 0.7, 0.9), ("egg_sand_drift", 2.4, -1.6, 4, 0.8, 1.1), ("egg_sand_drift", -2.0, -1.4, -8, 0.8, 0.8),
                                   ("egg_sand_drift", 1.0, 5.6, 200, 0.9, 0.6), ("egg_reef_branch", -5.0, 2.4, 40, 0.4, 1.0), ("egg_reef_brain", -4.2, -2.6, 0, 0.35, 0.8), ("egg_reef_brain", 5.6, 2.4, 80, 0.28, 0.8)):
        if name in meshes:
            x, y = x0 + u * c - v * s, y0 + u * s + v * c
            inst(meshes[name], (x * 100, y * 100, (H(x, y) - 0.05) * 100), yaw + turn, (k, k, k * f), folder=FOLDER, collide=False)
            n += 1
    return n
