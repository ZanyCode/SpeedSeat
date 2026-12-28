"""The bare island: landscape with its ground material and the placed rocks, without plants and buildings. Cameras like the review views, and closer ones."""
import os

import unreal

import build_level as B
import stage

G = stage.new("terrain", ground=None)
G = dict(G or {}, **B.load_shared())
m = G["m_land"]()
meta = G["meta"]
sp = meta["spacing_m"] * 100
land = unreal.IslandBuilderLibrary.create_landscape_from_r16(
    os.path.join(B.TOOLS_OUT, "island_height.r16"), meta["size"], unreal.Vector(*meta["landscape_location_cm"]), unreal.Vector(sp, sp, meta["z_scale"]), m)
arch = B.import_fbx_folder(os.path.join(B.TOOLS_OUT, "eggs"), "/Game/Flight/Eggs")["egg_sea_arch"]
sa = meta["pois"]["sea_arch"]
stage.put(arch, (sa["pos"][0], sa["pos"][1], 0), yaw=sa["heading_deg"], material=B.boulder_material(f"{stage.MATS}/M_BoulderW", None))
B.stage_rocks(G)
for x, y, z in ((1075, -2010, 29.0), (1060, -1995, 29.0)):
    stage.person((x, y, z))
stage.cam("vulkan", (-900, -300, 900), yaw=38, pitch=-24, fov=70)
stage.cam("savanne_flug", (1090, -2000, 89), yaw=200, pitch=-12, fov=70)
stage.cam("savanne_boden", (1090, -2000, 30.8), yaw=200, pitch=-3, fov=70)
stage.cam("boden_nah", (1090, -2000, 30.8), yaw=200, pitch=-35, fov=70)
stage.cam("wald_boden", (-200, 500, 313.0), yaw=120, pitch=-20, fov=70)
stage.cam("lava_nah", (940, 885, 509.44), yaw=34, pitch=-10, fov=60)
stage.cam("landzunge", (-4300, -900, 300), yaw=40, pitch=-20, fov=70)
stage.cam("wasserfall", (-350, -323, 98), yaw=58, pitch=-6, fov=70)
stage.cam("wasserfall_nah", (-311, -313, 80), yaw=93, pitch=-8, fov=70)
stage.cam("bach", (-344, -327, 56), yaw=72, pitch=16, fov=70)
stage.cam("kraterrand", (380, 900, 640), yaw=20, pitch=-25, fov=70)
stage.cam("kratersee", (480, 780, 560), yaw=45, pitch=-16, fov=70)
stage.cam("hoch", (2600, -3000, 1500), yaw=140, pitch=-32, fov=70)
stage.cam("sumpf", (76, -3499, 2.6), yaw=60, pitch=-14, fov=75)
stage.cam("sumpf_hoch", (76, -3499, 40), yaw=60, pitch=-30, fov=75)
stage.cam("felsbogen", (731, 4096, 25), yaw=-105, pitch=-11.3, fov=60)
stage.cam("leuchtturm", (2788, 3482, 30), yaw=215, pitch=1.7, fov=50)
stage.cam("leuchtturm_seite", (2790, 3470, 45), yaw=212, pitch=-10, fov=70)
stage.cam("strand", (-4170, -1704, 2.47), yaw=74, pitch=-9, fov=70)
stage.cam("lava_flug", (925, 850, 535), yaw=50, pitch=-25, fov=70)
stage.cam("savanne_flug_unten", (1090, -2000, 110), yaw=200, pitch=-50, fov=70)
stage.cam("kegel", (100, 250, 560), yaw=52, pitch=-14, fov=70)
stage.cam("schlucht", (-352, -336, 78), yaw=62, pitch=-14, fov=70)
stage.cam("ebene_fern", (1500, -2300, 260), yaw=195, pitch=-14, fov=70)
stage.cam("bach_nah", (-346, -322, 52), yaw=62, pitch=-4, fov=70)
# the water of the fall: without it the bed of the brook cannot be judged
for n_, a_ in B.import_fbx_folder(os.path.join(B.TOOLS_OUT, "waterfall"), "/Game/Flight/Waterfall").items():
    if "Rock" not in n_ and "Fall" not in n_:
        stage.put(a_, (meta["pois"]["waterfall"]["pos"][0], meta["pois"]["waterfall"]["pos"][1], 0), material=B.pool_material(f"{stage.MATS}/M_Pool{int('Pool' not in n_)}", unreal.load_asset("/Game/Flight/Textures/T_WaterNormal2"), unreal.load_asset("/Game/Flight/Textures/T_CrownNoise"), "Pool" not in n_))
