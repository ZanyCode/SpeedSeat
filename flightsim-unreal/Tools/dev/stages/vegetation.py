"""All plants: species side by side with a person, a small forest from inside, and every level of detail next to the full model."""
import os
import random

import stage

V = (os.environ.get("SSF_VEG_DEST") or "/Game/Flight/Vegetation/Plants") + "/SM_"
stage.new("vegetation", ground="forest", size=900)


def put(name, x, y, yaw=0.0, scale=1.0, lod=0, z=0.0):
    a = stage.put(V + name, (x, y, z), yaw=yaw, scale=scale)
    if lod:
        a.static_mesh_component.set_editor_property("forced_lod_model", lod)
    return a


# species in a row (y), seen from -x
for i, n in enumerate(("RainTree_A", "RainTree_B", "RainTree_C", "FlameTree", "Kapok")):
    put(n, 0, i * 30)
    stage.person((-6, i * 30 - 3))
stage.cam("baeume", (-62, 48, 9), look=(0, 58, 13), fov=80)
stage.cam("baeume_abend", (-62, 48, 9), look=(0, 58, 13), fov=80, hour=17.3)
stage.cam("krone_nah", (-14, 0, 6), look=(0, 0, 13), fov=60)
stage.cam("krone_unten", (-5, 63, 1.7), look=(0, 60, 14), fov=80)
stage.cam("flamme", (-15, 90, 5), look=(0, 90, 8), fov=60)
stage.cam("stamm", (-6, 117, 2), look=(0, 120, 2.5), fov=70)

# palms
for i, n in enumerate("ABCD"):
    put("Palm_" + n, 200, i * 11)
stage.person((194, 14))
stage.cam("palmen", (172, 16, 3), look=(200, 16, 11), fov=70)
stage.cam("palme_nah", (190, 22, 9), look=(200, 21, 13), fov=60)

# small plants
x0, k = 0, 0
for n in ("Bush_A", "Bush_B", "Bougainvillea", "Sapling_A", "Sapling_B", "Banana_A", "TreeFern_A", "Fern", "Agave", "Taro_A", "Taro_D", "LadyFern_A", "Xanadu_A", "Xanadu_D", "YoungPalm_A", "YoungPalm_C"):
    put(n, 100 + (k % 2) * 3.5, -100 + k * 2.6)
    k += 1
stage.person((97, -90))
stage.cam("klein_1", (91.5, -93, 2.4), look=(101, -91, 1.0), fov=80)
stage.cam("klein_2", (91.5, -71, 2.4), look=(101, -71, 1.0), fov=80)
stage.cam("mangroven", (-22, -110, 3), look=(0, -110, 3), fov=70)
for i, n in enumerate(("Mangrove_A", "Mangrove_B", "Mangrove_C", "MangroveFringe")):
    put(n, 0, -124 + i * 9.5, z=0.9)

# levels of detail, side by side at the same size: they must look alike in colour and outline
for i, n in enumerate(("RainTree_A", "RainTree_C", "FlameTree", "Palm_B")):
    for lod in range(5):
        put(n, -300 + i * 45, -60 + lod * 26, lod=lod + 1)
    stage.cam(f"lod_{n}", (-300 + i * 45 - 42, -21, 8), look=(-300 + i * 45, -21, 10), fov=90)

# the two farthest models of every tree as they are seen from the air at 700 to 900 m: front row LOD 3, back row LOD 4 (picture cards)
FAR = ("Palm_A", "Palm_B", "Palm_C", "Palm_D", "RainTree_A", "RainTree_B", "RainTree_C", "Kapok", "FlameTree", "Mangrove_A", "Mangrove_B", "Mangrove_C")
for i, n in enumerate(FAR):
    for lod in (3, 4):
        for k in range(2):
            put(n, 300 + (lod - 3) * 60 + k * 26, 150 + i * 24, yaw=i * 37 + k * 115, lod=lod + 1)
stage.cam("fern_flach", (-250, 282, 45), look=(345, 282, 5), fov=28)
stage.cam("fern_steil", (0, 282, 260), look=(345, 282, 5), fov=36)
stage.cam("fern_nah", (180, 200, 60), look=(330, 220, 8), fov=60)

# forest from inside
rnd = random.Random(5)
for i in range(70):
    put(rnd.choice(("RainTree_A", "RainTree_C", "RainTree_C", "RainTree_B", "Palm_B")), -200 + rnd.uniform(-50, 50), 250 + rnd.uniform(-50, 50), rnd.uniform(0, 360), rnd.uniform(0.8, 1.2))
for i in range(700):
    put(rnd.choice(("Taro_A", "Taro_C", "Taro_D", "LadyFern_A", "LadyFern_B", "Xanadu_A", "YoungPalm_A", "YoungPalm_C", "Sapling_A", "Sapling_B", "GC_Leaves", "GC_Leaves", "Bush_A", "TreeFern_A")),
        -200 + rnd.uniform(-35, 35), 250 + rnd.uniform(-35, 35), rnd.uniform(0, 360), rnd.uniform(0.8, 1.3))
stage.cam("wald_innen", (-232, 250, 1.8), look=(-200, 252, 4), fov=80)
stage.cam("wald_aussen", (-300, 250, 12), look=(-200, 250, 8), fov=70)
