"""Where the buildings of Isla Tormenta stand (read by Content/Python/fort_buildings.py in Unreal and by Tools/check_fort_buildings.py).
Metres, local: x = north, y = east; yaw 0 = the front looks north, 90 = east. z = None: on the ground."""

RUNWAY = dict(x=-900.0, y=150.0, z=16.0, length=1600.0, width=45.0)
SHELTERS = [("shelter_1", 655), ("shelter_2", 710), ("shelter_3", 765), ("shelter_4", 820)]
CAMP = (-590.0, -370.0, -60.0, 300.0)            # fence: x from, to, y from, to
GATE_Y = 200.0
QUAY = dict(x=-195.0, y0=-450.0, y1=-70.0, z=3.0)
BUNKER, SILO, PEN, PEN_STAIRS = (474.0, 330.0, 60.0), (760.0, 60.0, 150.0), (505.0, -330.0, 0.0), (597.5, -297.5, 65.7)

# (mesh, x, y, yaw, half size along x, half size along y (before turning), name of the house for the people or None)
HOUSES = [
    ("barrack", -560.5, -20, 0, 5.5, 15.5, "kaserne_1"), ("barrack", -560.5, 30, 0, 5.5, 15.5, "kaserne_2"), ("barrack", -560.5, 80, 0, 5.5, 15.5, "kaserne_3"),
    ("mess", -512.0, 130, 0, 7.5, 12.5, "kueche"), ("hq", -440.0, -14, 90, 6.5, 11.5, None), ("guardhouse", -386.5, 180, 0, 1.7, 2.1, "wache"),
    ("water_tower", -563.0, 168, 0, 4.6, 4.6, None), ("scoreboard", -512.0, 225, 180, 0.3, 3.0, None),
    ("workshop", -513.0, 520, 0, 8.5, 15.5, "werkstatt"), ("carport", -422.0, 628, 180, 5.0, 10.5, None), ("fuel_tanks", -470.0, 640, 270, 6.0, 5.0, None),
    ("fort_tower", -838.1, 560, 0, 3.4, 3.4, "tower"), ("store", -252.0, -222, 0, 7.5, 13.5, None), ("guardhouse", -263.5, -120, 0, 1.7, 2.1, "hafenbuero"),
    ("radome", 841.0, 640, 180, 8.0, 8.0, "radarhaus"), ("radar_post", 806.0, 622, 200, 2.4, 2.4, None), ("mast", 792.0, 640, 0, 1.0, 1.0, None),
    ("guardhouse", 733.5, 95, 0, 1.7, 2.1, "silohaus"),
]
BARRIERS = [("west", -639.1, -300.6), ("hafen", -354.1, -179.4), ("bunker", 248.4, 437.1)]
# what makes the camp and the yards look lived in: (mesh, x, y, yaw); "kit:" from the main island, "SM_" a plant (yaw, scale)
PROPS = [
    ("kit:bench", -552.6, -8, 0), ("kit:bench", -552.6, 42, 0), ("kit:bench", -552.6, 92, 0), ("kit:bench", -430, 24, 90), ("kit:bench", -450, 24, 90), ("kit:bench", -508, 221, 180), ("kit:bench", -508, 229, 180),
    ("kit:bin_barrel", -553.0, -31, 0), ("kit:bin_barrel", -553.0, 19, 0), ("kit:bin_barrel", -553.0, 69, 0), ("kit:bin_barrel", -503.5, 139, 0), ("kit:bin_barrel", -426, 268, 0), ("kit:bin_barrel", -433, 32, 0), ("kit:bin_barrel", -389, 186, 0),
    ("kit:laundry_line", -561, 55, 0), ("kit:laundry_line", -561, 5, 0), ("kit:laundry_line", -575, 80, 90), ("kit:laundry_line", -575, 30, 90),
    ("kit:lamp_post", -546, -40, 0), ("kit:lamp_post", -546, 5, 0), ("kit:lamp_post", -546, 55, 0), ("kit:lamp_post", -546, 104, 0), ("kit:lamp_post", -470, 80, 180), ("kit:lamp_post", -470, 30, 180), ("kit:lamp_post", -412, 208, 90), ("kit:lamp_post", -444, 208, 90),
    ("planter", -444.2, -2, 0), ("planter", -435.8, -2, 40), ("planter", -503.6, 126, 80), ("planter", -503.6, 134, 10), ("planter", -379.5, 193.0, 0), ("planter", -379.5, 207.0, 60),
    ("planter", -552.5, -17, 0), ("planter", -552.5, 33, 50), ("planter", -552.5, 83, 100),
    ("signpost", -455, 206, 20), ("signpost", -471, 112, 0),
    ("shade", -488, 176, 0), ("shade", -400, 236, 90), ("shade", -546, 210, 0), ("shade", -482, 588, 0), ("shade", -249, -150, 90),
    ("crates", -500, 152, 60), ("crates", -484, 470, 20), ("crates", -536, 500, 90), ("crates", -390, 232, 30), ("crates", -405, 610, 0),
    ("kit:container", -546, 588, 90), ("kit:container", -546, 598, 90), ("kit:container", -239, -238, 0), ("kit:container", -239, -206, 0),
    ("kit:crate_stack", -262, -235, 0), ("kit:crate_stack", -238, -300, 40), ("kit:net_heap", -206, -95, 0), ("kit:net_heap", -205, -430, 30),
    *[("tent", -527, 52 + 8.5 * i, 0) for i in range(5)], *[("tent", -506, 52 + 8.5 * i, 180) for i in range(5)],
    ("kit:bench", -519.5, 60, 0), ("kit:bench", -519.5, 77, 0), ("crates", -516.5, 95, 10), ("drums", -516, 46, 0), ("shade", -516.5, 68.5, 90), ("kit:laundry_line", -513.6, 81, 0), ("kit:bin_barrel", -512.5, 60.5, 0), ("planter", -522.6, 56.2, 0), ("planter", -510.4, 73.2, 0), ("signpost", -521.5, 48, 30), ("crates", -521.5, 90.5, 70),
    ("veg", -514, 153, 0), ("veg", -514, 160, 0), ("crates", -503, 113.5, 0), ("drums", -503.5, 147, 40),
    ("shade", -548, -38, 0), ("shade", -430, -34, 0), ("crates", -453, -20, 0), ("planter", -434, 58, 0), ("planter", -446, 98, 0),
    ("kit:container", -470, 464, 0), ("kit:container", -470, 468, 0), ("kit:container", -478.5, 466, 90), ("shade", -425, 470, 0), ("crates", -416, 480, 30), ("drums", -432, 462, 0), ("kit:trestles", -456, 560, 0), ("tyres", -497, 550, 40), ("crates", -497, 490, 0),
    ("kit:container", -232, -268, 0), ("kit:container", -232, -272.6, 0), ("kit:container", -230, -334, 90), ("kit:container", -225, -334, 90), ("kit:crate_stack", -218, -286, 20), ("kit:crate_stack", -229, -345, 70),
    ("crates", -229, -290, 15), ("crates", -219, -338, 65), ("kit:net_heap", -208, -285, 0), ("kit:net_heap", -212, -350, 90), ("drums", -224, -318, 70), ("kit:lamp_post", -246, -285, 0), ("shade", -262, -272, 0),
    ("drums", -500, 541, 0), ("drums", -462, 648, 90), ("drums", -209, -300, 0), ("drums", -726, 560, 0), ("drums", -455, -30, 30),
]
TREES = [
    ("SM_RainTree_A", -462, 100, 40, 0.8), ("SM_RainTree_B", -500, 165, 120, 0.85), ("SM_RainTree_C", -400, 60, 10, 0.8), ("SM_RainTree_A", -522, -46, 200, 0.75), ("SM_RainTree_B", -400, 275, 300, 0.7), ("SM_RainTree_C", -470, -44, 80, 0.7),
    ("SM_FlameTree", -416, 8, 0, 0.8), ("SM_FlameTree", -520, 20, 90, 0.75), ("SM_FlameTree", -498, 262, 200, 0.8),
    ("SM_Palm_A", -400, 214, 0, 0.9), ("SM_Palm_B", -420, 186, 70, 0.9), ("SM_Palm_C", -438, 214, 140, 0.95), ("SM_Palm_A", -455, 180, 200, 0.85), ("SM_Palm_B", -468, 200, 20, 0.95), ("SM_Palm_D", -406, 188, 300, 0.9),
    ("SM_Palm_C", -520, 70, 45, 0.9), ("SM_Palm_D", -520, 88, 10, 0.85), ("SM_Palm_A", -416, 106, 60, 0.9), ("SM_Palm_B", -404, 120, 10, 0.95),
    ("SM_RainTree_B", -548, 625, 10, 0.8), ("SM_RainTree_A", -392, 585, 60, 0.7), ("SM_Palm_C", -404, 470, 60, 0.9), ("SM_Palm_A", -398, 482, 160, 0.9),
    ("SM_Bougainvillea", -452.5, -5.5, 0, 0.8), ("SM_Bougainvillea", -427.5, -5.5, 90, 0.8), ("SM_Bougainvillea", -503, 144.5, 0, 0.8), ("SM_Agave", -462, 88, 0, 1.0), ("SM_Agave", -462, 36, 60, 1.0), ("SM_Agave", -418, 88, 120, 1.0), ("SM_Agave", -418, 34, 0, 1.0),
]
# rows of whitewashed stones along the ways: x, y, direction (10 m each)
STONES = [(-452 + 0, 38 + 10 * i, 90) for i in range(0)] + [(-460.5, 40 + 10 * i, 90) for i in range(5)] + [(-419.5, 40 + 10 * i, 90) for i in range(5)] + [(-380 - 10 * i, 204.4, 180) for i in range(6)] + [(-380 - 10 * i, 195.6, 180) for i in range(6)] \
    + [(-484.4, 60 + 10 * i, 90) for i in range(8)] + [(-475.6, 85 + 10 * i, 90) for i in range(2)]

FLOODS = [(-835, 130), (-835, 330), (-835, 520), (-705, 640), (-705, 840), (-374, 300), (-588, 300), (-588, -58), (-374, -58), (-262, -80), (-262, -440), (-405, 655), (-555, 470), (410, 262), (410, 398)]

# paving, level with the pads (z 16): convex polygons, and the yellow lines are in the material (FORT_APRON)
PAVING = [
    [(-826, 118), (-712, 118), (-712, 542), (-826, 542)],                                                   # apron
    [(-878, 230), (-826, 238), (-826, 262), (-878, 270)], [(-878, 222), (-866, 238), (-866, 262), (-878, 278)],          # way to the runway
    [(-878, 720), (-790, 728), (-790, 752), (-878, 760)], [(-878, 712), (-866, 728), (-866, 752), (-878, 768)],
    [(-792, 632), (-733, 632), (-733, 843), (-792, 843)],                                                   # in front of the shelters
]
