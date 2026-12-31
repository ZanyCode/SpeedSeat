"""Where the buildings of Isla Tormenta stand (read by Content/Python/fort_buildings.py in Unreal and by Tools/check_fort_buildings.py).
Metres, local: x = north, y = east; yaw 0 = the front looks north, 90 = east. z = None: on the ground."""
import math
import random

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
    ("shed", -578.0, 5, 0, 1.6, 2.1, None), ("shed", -578.0, 105, 0, 1.6, 2.1, None), ("shed", -526.0, 152, 90, 1.6, 2.1, None), ("shed", -264.0, -252, 0, 1.6, 2.1, None),
    ("radome", 841.0, 640, 180, 8.0, 8.0, "radarhaus"), ("radar_post", 806.0, 622, 200, 2.4, 2.4, None), ("mast", 792.0, 640, 0, 1.0, 1.0, None),
    ("guardhouse", 733.5, 95, 0, 1.7, 2.1, "silohaus"),
]
BARRIERS = [("west", -641.20, -300.14), ("hafen", -355.70, -180.69), ("bunker", 246.96, 435.48)]          # foot with the pivot
# name -> direction from the pivot to the rest (7.8 m, across both lanes), hut, seat of the guard, HALT signs for both ways
GATES = {
    "west": (348.3, (-645.28, -302.56), (-643.77, -306.14), ((-643.81, -308.79), (-630.95, -293.07))),
    "hafen": (39.0, (-356.41, -185.38), (-352.68, -186.49), ((-350.66, -188.19), (-354.68, -168.29))),
    "bunker": (53.3, (247.43, 430.76), (251.31, 430.62), ((253.70, 429.46), (244.88, 447.76))),
}
# what makes the camp and the yards look lived in: (mesh, x, y, yaw); "kit:" from the main island, "SM_" a plant (yaw, scale)
PROPS = [
    ("kit:bench", -552.6, -8, 0), ("kit:bench", -552.6, 42, 0), ("kit:bench", -552.6, 92, 0), ("kit:bench", -430, 24, 90), ("kit:bench", -450, 24, 90), ("kit:bench", -508, 221, 180), ("kit:bench", -508, 229, 180),
    ("bin_", -553.0, -31, 0), ("bin_", -553.0, 19, 0), ("bin_", -553.0, 69, 0), ("bin_", -503.5, 139, 0), ("bin_", -426, 268, 0), ("bin_", -433, 32, 0), ("bin_", -389, 186, 0),
    ("kit:laundry_line", -561, 55, 0), ("kit:laundry_line", -561, 5, 0), ("kit:laundry_line", -575, 80, 90), ("kit:laundry_line", -575, 30, 90),
    ("kit:lamp_post", -546, -40, 0), ("kit:lamp_post", -546, 5, 0), ("kit:lamp_post", -546, 55, 0), ("kit:lamp_post", -546, 104, 0), ("kit:lamp_post", -470, 80, 180), ("kit:lamp_post", -470, 30, 180), ("kit:lamp_post", -412, 208, 90), ("kit:lamp_post", -444, 208, 90),
    ("planter", -444.2, -2, 0), ("planter", -435.8, -2, 40), ("planter", -503.6, 126, 80), ("planter", -503.6, 134, 10), ("planter", -379.5, 193.0, 0), ("planter", -379.5, 207.0, 60),
    ("planter", -552.5, -17, 0), ("planter", -552.5, 33, 50), ("planter", -552.5, 83, 100),
    ("tool_cart", -439.4, 504.2, 0), ("tool_cart", -439.4, 526.2, 0), ("tool_cart", -741.0, 508.4, 90), ("step_ladder", -746.5, 497.2, 90), ("tray_table", -503.8, 131.9, 0), ("kit:bench", -398.0, 583.5, 0), ("halt_sign", -384.1, 176.7, 0),
    ("signpost", -455, 206, 20), ("signpost", -471, 112, 0),
    ("shade", -488, 176, 0), ("shade", -400, 236, 90), ("shade", -557.5, 212, 0), ("shade", -482, 588, 0), ("shade", -249, -150, 90),
    ("crates", -500, 152, 60), ("crates", -484, 470, 20), ("crates", -536, 500, 90), ("crates", -390, 232, 30), ("crates", -405, 610, 0),
    ("container_b", -546, 588, 90), ("container_a", -546, 598, 90), ("container_c", -239, -238, 0), ("container_d", -239, -206, 0),
    ("pallets", -262, -235, 0), ("pallets", -238, -300, 40), ("nets", -206, -95, 0), ("nets", -205, -430, 30),
    *[("tent", -527, 52 + 8.5 * i, 0) for i in range(5)], *[("tent", -506, 52 + 8.5 * i, 180) for i in range(5)],
    ("kit:bench", -519.5, 60, 0), ("kit:bench", -519.5, 77, 0), ("crates", -516.5, 95, 10), ("drums", -516, 46, 0), ("shade", -516.5, 68.5, 90), ("kit:laundry_line", -513.6, 81, 0), ("bin_", -512.5, 60.5, 0), ("planter", -522.6, 56.2, 0), ("planter", -510.4, 73.2, 0), ("signpost", -521.5, 48, 30), ("crates", -521.5, 90.5, 70),
    ("veg", -514, 153, 0), ("veg", -514, 160, 0), ("crates", -503, 113.5, 0), ("drums", -503.5, 147, 40),
    ("shade", -548, -38, 0), ("shade", -430, -34, 0), ("crates", -455.5, -23.8, 0), ("planter", -434, 58, 0), ("planter", -446, 98, 0),
    ("container_b", -470, 464, 0), ("container_c", -470, 468, 0), ("container_a", -478.5, 466, 90), ("shade", -425, 470, 0), ("crates", -416, 480, 30), ("kit:trestles", -456, 560, 0), ("tyres", -497, 550, 40), ("crates", -497, 490, 0),
    ("container_d", -232, -268, 0), ("container_b", -232, -272.6, 0), ("container_c", -230, -334, 90), ("container_a", -225, -334, 90), ("pallets", -218, -286, 20), ("pallets", -229, -345, 70),
    ("crates", -229, -290, 15), ("crates", -219, -338, 65), ("nets", -208, -285, 0), ("nets", -212, -350, 90), ("drums", -224, -318, 70), ("kit:lamp_post", -246, -285, 0), ("shade", -262, -272, 0),
    ("drums", -500, 541, 0), ("drums", -462, 648, 90), ("drums", -209, -300, 0), ("crates", -259, -205, 80), ("drums", -260.5, -252, 0), ("tyres", -262, -257.5, 0), ("crates", -227, -341, 0), ("nets", -235.5, -262, 40), ("drums", -227.5, -268.5, 0), ("drums", -726, 560, 0), ("drums", -455, -30, 30),
]
TREES = [
    ("SM_RainTree_A", -462, 100, 40, 0.8), ("SM_RainTree_B", -500, 165, 120, 0.85), ("SM_RainTree_C", -400, 60, 10, 0.8), ("SM_RainTree_A", -522, -46, 200, 0.75), ("SM_RainTree_B", -400, 275, 300, 0.7), ("SM_RainTree_C", -470, -44, 80, 0.7),
    ("SM_FlameTree", -416, 8, 0, 0.8), ("SM_FlameTree", -520, 20, 90, 0.75), ("SM_FlameTree", -498, 262, 200, 0.8),
    ("SM_Palm_A", -400, 214, 0, 0.9), ("SM_Palm_B", -420, 186, 70, 0.9), ("SM_Palm_C", -438, 214, 140, 0.95), ("SM_Palm_A", -455, 180, 200, 0.85), ("SM_Palm_B", -468, 200, 20, 0.95), ("SM_Palm_D", -406, 188, 300, 0.9),
    ("SM_Palm_C", -520, 70, 45, 0.9), ("SM_Palm_D", -520, 88, 10, 0.85), ("SM_Palm_A", -416, 106, 60, 0.9), ("SM_Palm_B", -404, 120, 10, 0.95),
    ("SM_RainTree_B", -548, 625, 10, 0.8), ("SM_RainTree_A", -392, 585, 60, 0.7), ("SM_Palm_C", -404, 470, 60, 0.9), ("SM_Palm_A", -398, 482, 160, 0.9),
    ("SM_Bougainvillea", -452.5, -5.5, 0, 0.8), ("SM_Bougainvillea", -427.5, -5.5, 90, 0.8), ("SM_Bougainvillea", -503, 144.5, 0, 0.8), ("SM_Agave", -462, 88, 0, 1.0), ("SM_Agave", -462, 36, 60, 1.0), ("SM_Agave", -418, 88, 120, 1.0), ("SM_Agave", -418, 34, 0, 1.0),
]
# planted close to the walls of the houses: bushes (as TREES) and dry grass (x, y). Doors, benches and windows stay free
_r = random.Random(31)
WALL_GRASS = []
for _x, _y, _fx, _fy, _back, _front in ((-560.5, -20, 5.5, 15.5, 1, 1), (-560.5, 30, 5.5, 15.5, 1, 1), (-560.5, 80, 5.5, 15.5, 1, 1), (-512.0, 130, 7.5, 12.5, 1, 0), (-440.0, -14, 11.5, 6.5, 0, 0)):
    for _s in (-1, 1):                                                                     # both gables
        for _i in range(3):
            TREES.append(("SM_Bush_B", _x + (_i - 1) * _fx * 0.55 + _r.uniform(-0.5, 0.5), _y + _s * (_fy + 0.9), _r.uniform(0, 360), _r.uniform(0.32, 0.55))) if _r.random() < 0.75 else None
        WALL_GRASS += [(_x + _r.uniform(-_fx, _fx), _y + _s * (_fy + _r.uniform(0.35, 1.0))) for _ in range(14)]
    if _back:                                                                              # along the back
        TREES += [("SM_Bush_B", _x - _fx - 0.9, _y - _fy + 1.5 + _i * 2.6 + _r.uniform(-0.6, 0.6), _r.uniform(0, 360), _r.uniform(0.30, 0.58)) for _i in range(int((2 * _fy - 2) / 2.6)) if _r.random() < 0.7]
        WALL_GRASS += [(_x - _fx - _r.uniform(0.3, 1.1), _y + _r.uniform(-_fy, _fy)) for _ in range(34)]
    if _front:                                                                             # beside the benches, not in front of the door
        TREES += [("SM_Bush_B", _x + _fx + 0.8, _y + _o, _r.uniform(0, 360), _r.uniform(0.28, 0.40)) for _o in (-13.6, -8.2, -6.0, 6.4, 8.6, 14.6)]
        WALL_GRASS += [(_x + _fx + _r.uniform(0.3, 0.7), _y + _s * _r.uniform(5.0, 15.0)) for _s in (-1, 1) for _ in range(9)]
# ---- what makes the base dense: (mesh, x, y, yaw[, height above the ground]); python Tools/plan_fort_base.py checks and draws it
FLAT = {"turning", "aisle", "kerb", "bays_5", "bays_4"}                                                          # lies on the ground, may touch lanes and stand under vehicles
FAR_CULL = {"store": 0, "barrack": 0, "carport": 0, "shed": 700, "container_a": 900, "container_b": 900, "container_c": 900, "container_d": 900, "crate_row": 700, "crate_row_b": 700, "fence_sec": 600, "fuel_point": 600, "gym": 450, "pipe_run": 350, "kerb": 300, "barrack_b": 0, "annex": 700, "lean_to": 700, "tank_stand": 600, "reels": 380, "sheet_fence": 600, "turning": 500, "aisle": 450, "cone": 160, "bays_5": 450, "bays_4": 450}
_q = random.Random(77)


def _stack(x, y, yaw, n, dx, dy, full=0.75):
    """n containers side by side, most of them two high, with a gap here and there"""
    out = []
    for i in range(n):
        if _q.random() < 0.10:
            continue
        at = (x + dx * i, y + dy * i)
        out.append(("container_" + _q.choice("aabbcd"), at[0] + _q.uniform(-0.12, 0.12), at[1] + _q.uniform(-0.04, 0.04), yaw + 180 * _q.randint(0, 1)))
        if _q.random() < full:
            out.append(("container_" + _q.choice("aabbcd"), at[0] + _q.uniform(-0.12, 0.12), at[1] + _q.uniform(-0.05, 0.05), yaw + 180 * _q.randint(0, 1), 2.60))
    return out


DENSE = [
    # harbour: two container blocks, second store, open shed, rows of crates, fence along the slope
    *_stack(-224.0, -196.0, 0, 13, 0, 2.62), *_stack(-230.6, -196.0, 0, 13, 0, 2.62, 0.9), *_stack(-226.0, -143.0, 0, 11, 0, 2.62, 0.6), *_stack(-259.5, -193.0, 0, 9, 0, 2.62, 0.8),
    *_stack(-259.5, -114.0, 0, 3, 0, 2.62, 0.7),
    ("store", -255.5, -380, 0), ("carport", -256.0, -426, 0),
    *[(("crate_row", "crate_row_b")[i % 2], -233.5, -142 + 9.4 * i, (90, -90, -90)[i]) for i in range(3)], *[("crate_row_b", -241.0, -188 + 9.4 * i, 90) for i in range(3)], *[("crate_row", -262.8, -332 + 9.4 * i, 90) for i in range(3)],
    *[("crate_row_b", -210.5, -326 + 9.4 * i, 90) for i in range(2)], ("crate_row", -240.5, -116, 0), ("crate_row_b", -250.2, -116, 0),
    *[("drums", -262.5, y, 90) for y in (-160.0, -156.5, -153.0, -130.0, -126.5)], ("tyres", -262, -148, 0), ("tyres", -243.5, -100, 40), ("nets", -209, -178, 0), ("nets", -209, -174, 0), ("nets", -209, -138, 90),
    *[("fence_sec", -266.6, -447 + 10 * i, 0) for i in range(15)], *[("fence_sec", -266.6, -246 + 10 * i, 0) for i in range(18)],
    *[("kerb", -202.5, -395 + 10 * i, 0) for i in range(32)], ("signpost", -250.5, -296, 200),
    *_stack(-220.0, -306.0, 0, 3, 0, 2.62), *_stack(-232.0, -307.0, 0, 3, 0, 2.62, 0.6), 
    ("crate_row", -228, -284, 100), ("drums", -209.5, -345, 0), ("drums", -209.5, -341.5, 0), ("tyres", -217, -266, 20),
    # yard: marked bays, fuel point, wall of containers at the back, second open shed, fence
    ("bays_5", -414, 509.8, 0), ("bays_5", -414, 532.83, 0), ("bays_4", -452, 571.1, 0), ("bays_5", -430, 565, 0), ("fuel_point", -452.5, 642, 0),
    *_stack(-558.8, 482.0, 90, 11, 0, 6.6, 0.55), *_stack(-548.0, 659.2, 0, 1, 0, 0), *_stack(-540.0, 659.2, 0, 4, 6.7, 0, 0.7), *_stack(-507.0, 461.5, 0, 3, -7.6, 0, 0.6), *_stack(-507.0, 464.2, 0, 3, -7.6, 0, 0.5),
    ("carport", -539.0, 640, 0), ("shed", -558.4, 564, 0), ("shed", -558.4, 571, 0),
    *[("crate_row_b", -505.5, 602 + 9.4 * i, 90) for i in range(1)], ("crate_row", -532, 612, 0), ("crate_row_b", -541.3, 612, 0), ("crate_row", -404.5, 488, 0), ("crate_row_b", -505, 657.6, 0),
    *[("drums", -476 - 3.2 * i, 652.5, 0) for i in range(3)], *[("drums", -437, 655 + 1.7 * i, 0) for i in range(3)], *[("tyres", -494.5 - 3.4 * i, 596, 25 * i) for i in range(1)], ("tyres", -499, 545.5, 90), ("tyres", -531, 546, 10),
    *[("pipe_run", -482.0, 645 - 10 * i, 0) for i in range(3)], *[("kerb", -407.6, 620 + 10 * i, 0) for i in range(2)],
    *[("fence_sec", -561.5, 463 + 10 * i, 0) for i in range(20)], *[("fence_sec", -556 + 10 * i, 661.6, 90) for i in range(11) if i not in (6, 7, 8)], *[("fence_sec", -556 + 10 * i, 458.4, 270) for i in range(16) if i != 10],
    ("tyres", -466.5, 543.5, 80), ("tyres", -480, 553, 40), ("drums", -470.5, 551, 0),
    *[("cone", -473 + 3.4 * math.cos(math.radians(a)), 512 + 5.0 * math.sin(math.radians(a)), a) for a in range(20, 380, 45)], *[("cone", -463 + 3.4 * math.cos(math.radians(a)), 604 + 5.0 * math.sin(math.radians(a)), a) for a in range(0, 360, 45)],
    *[("cone", -441.5, 556 + 3 * i, 9 * i) for i in range(3)], *[("cone", -460 - 2.6 * i, 632, 20 * i) for i in range(3)],
    ("crate_row", -404.5, 477.5, 0), ("cone", -424.5, 494, 10), ("cone", -424.5, 498, 30),
    ("signpost", -408.5, 575, 160), ("signpost", -433, 612, 80),
    # camp: more houses at the edges, sports corner, washing, water pipe, sheds, kerbs round the parade ground, garden at the headquarters
    ("barrack", -560.5, 130, 0), ("barrack", -391.5, 85, 180), ("barrack", -391.5, 34, 180), ("store", -556.0, 272, 0), ("carport", -497.0, 283, 270), ("carport", -470.0, 283, 270),
    ("shed", -578.0, 55, 0), ("shed", -578.0, 130, 0), ("shed", -384.5, 116, 180), ("carport", -391.5, -4.5, 180), ("crate_row_b", -388.0, 104, 0), ("bays_4", -405, -14, 0), ("shed", -384.5, 59.5, 180),
    ("gym", -558.5, 236, 0), ("gym", -558.5, 226, 0), *[("kit:bench", -514.8, y, 180) for y in (208, 233, 243)],
    *[("pipe_run", -569.4, -31 + 10 * i, 0) for i in range(19)],
    ("kit:laundry_line", -391.5, 59.5, 0), ("kit:laundry_line", -575, 68, 90), ("kit:laundry_line", -575, -20, 90), ("kit:laundry_line", -575, 118, 90),
    *[("kerb", -407.4, 40 + 10 * i, 0) for i in range(6)], *[("kerb", -482.6, 40 + 10 * i, 0) for i in range(8)], *[("kerb", -434 - 10 * i, 14.2, 90) for i in range(3)],
    *[("kerb", -388 - 10 * i, 195.4, 90) for i in range(5)],
    ("veg", -474, -12, 0), ("veg", -474, -18, 0), ("veg", -474, -24, 0), ("shed", -470.0, -30, 90),
    ("crates", -497, 268, 0), ("drums", -484, 276, 0), ("tyres", -511, 284, 0), ("crates", -541, 262, 90), ("crate_row", -541.5, 283, 90), ("drums", -574, 145, 90), ("crates", -574, 180, 0), ("shade", -455, 258, 0), ("kit:bench", -449, 254, 0),
    ("signpost", -410.5, 178, 200), ("signpost", -482, 162, 60), ("bin_", -553, 118, 0), ("planter", -552.5, 133, 0), ("kit:bench", -552.6, 142, 0), ("bin_", -399.5, 72, 0), ("planter", -399.5, 88, 0), ("bin_", -399.5, 21, 0), ("planter", -399.5, 37, 0),
]
# ---- the dense places: things that lean on a wall, stand in its corner or are fenced in; the lanes in between are written down in changes.md
def _shelter(y):
    """both sides of a shelter's front, against the wing walls"""
    a = {655: ("tank_stand", "crate_row", "reels", "pallets"), 710: ("pallets", "crate_row_b", "tank_stand", "drums"), 765: ("reels", "crate_row", "pallets", "tank_stand"), 820: ("pallets", "crate_row_b", "drums", "reels")}[y]
    return [(a[0], -738.6, y - 17.5, 90 if a[0] == "tank_stand" else 0), (a[1], -738.8, y + 19.0, 90), (a[2], -738.8, y - 22.0, 90 if a[2] == "tank_stand" else 20), (a[3], -742.6, y + 16.6, 90 if a[3] == "tank_stand" else 200)]


DENSE += [
    # workshop: annex and lean-to on three sides, scrap place behind a fence of old sheets
    ("annex", -516.0, 535.6, 0), ("lean_to", -512.5, 504.4, 180), ("lean_to", -521.6, 511.0, 90), ("annex", -521.6, 527.0, 90), ("tank_stand", -508.8, 542.6, 0), ("reels", -523.0, 541.5, 0), ("pallets", -503.5, 500.5, 0), ("pallets", -527.2, 519.0, 80),
    *[("sheet_fence", -531.0 + 5.0 * i, 550.5, 270) for i in range(5)], *[("sheet_fence", -533.5, 553.2 + 5.0 * i, 180) for i in range(3)],
    ("container_a", -527.0, 553.6, 0), ("container_c", -527.0, 556.3, 0), ("container_b", -526.8, 555.0, 4, 2.60), ("tyres", -519.5, 555.0, 30), ("tyres", -518.0, 559.0, 100), ("reels", -513.0, 555.0, 40), ("crate_row_b", -525.0, 563.0, 0), ("pallets", -514.0, 561.5, 10), ("drums", -509.5, 553.0, 0),
    # beside and behind the three lorries under repair
    ("crate_row", -457.0, 483.5, 0), ("pallets", -451.0, 487.5, 0), ("reels", -461.0, 488.5, 60), ("crate_row_b", -457.5, 494.0, 0), ("drums", -449.5, 492.0, 0), ("tyres", -453.0, 512.5, 0), ("pallets", -453.5, 516.0, 90), ("drums", -439.0, 513.5, 90), ("crates", -453.0, 532.0, 90), ("drums", -439.0, 552.0, 90),
    # yard, east and north: open sheds and fuel with what belongs to them
    ("annex", -422.0, 617.2, 180), ("reels", -430.0, 632.0, 0), ("pallets", -430.5, 641.5, 0), ("pallets", -430.5, 646.0, 90), ("tank_stand", -494.5, 650.5, 0), ("reels", -527.5, 652.0, 0), ("lean_to", -539.0, 651.2, 0), ("pallets", -531.0, 629.0, 0), ("tank_stand", -526.0, 634.5, 90),
    ("pallets", -481.5, 463.5, 0), ("lean_to", -431.5, 461.0, 0), ("pallets", -441.0, 463.0, 0), ("drums", -447.5, 463.0, 0),
    # harbour: both stores with annexes, tanks and yards, more goods at the crane
    ("lean_to", -252.0, -235.8, 180), ("annex", -249.5, -208.2, 0), ("tank_stand", -247.0, -243.0, 0), ("reels", -243.5, -246.5, 0),
    ("lean_to", -255.0, -366.2, 0), ("annex", -253.5, -393.8, 180), ("tank_stand", -247.5, -399.5, 0), ("reels", -260.0, -403.5, 0), ("pallets", -254.0, -404.5, 0), ("pallets", -246.5, -362.0, 0), ("tyres", -246.5, -390.5, 20),
    ("reels", -207.5, -262.0, 90), ("pallets", -207.5, -255.0, 0), ("pallets", -207.5, -251.0, 90), ("crate_row", -212.0, -241.0, 90), ("crate_row_b", -212.0, -250.5, 90), ("drums", -207.0, -245.0, 0), ("tyres", -207.5, -238.0, 0),
    ("pallets", -214.5, -317.5, 0), ("reels", -214.5, -312.5, 0), *_stack(-221.5, -256.2, 0, 6, 0, 2.62, 0.9), *_stack(-228.2, -256.2, 0, 6, 0, 2.62, 0.7),
    # block of containers between crane and goods, and what stands before it
    *_stack(-221.5, -326.5, 0, 3, 0, 2.62, 1.0), ("crates", -214.0, -280.5, 30), ("drums", -213.0, -286.5, 20), ("crate_row_b", -224.5, -276.5, 0), ("sheet_fence", -209.0, -246.0, 0), ("sheet_fence", -209.0, -241.0, 0),
    # camp, between mess and headquarters: stores hut with its yard, fenced on two sides
    ("barrack_b", -512.0, -15.0, 90), ("lean_to", -508.0, -20.6, 180), ("tank_stand", -523.0, -22.5, 0), *[("sheet_fence", -537.0, -23.5 + 5.0 * i, 180) for i in range(9)], *[("sheet_fence", -534.4 + 5.0 * i, -26.2, 90) for i in range(8)],
    ("crate_row", -531.5, 2.0, 90), ("reels", -533.0, 11.0, 0), ("pallets", -529.0, 15.5, 90), ("pallets", -533.0, 18.0, 0), ("container_d", -527.5, 21.0, 0), ("container_b", -527.5, 23.7, 0), ("crates", -522.0, 1.0, 0), ("shade", -503.0, 3.5, 0), ("drums", -496.0, -5.5, 0), ("crate_row_b", -507.0, 21.0, 0),
    ("kit:laundry_line", -500.0, 13.5, 90), ("kit:bench", -517.0, -8.3, 90), ("planter", -508.8, -8.2, 0), ("planter", -515.2, -8.2, 40), ("bin_", -505.5, -8.2, 0), ("pallets", -494.5, -13.0, 0), ("tyres", -495.0, 20.0, 0),
    ("annex", -512.0, 142.4, 0), ("tank_stand", -522.0, 122.0, 90), ("pallets", -522.0, 130.0, 0), ("pallets", -522.0, 134.0, 90), ("lean_to", -535.0, 49.0, 90), ("tank_stand", -533.5, 58.0, 90), ("reels", -533.0, 64.0, 0), ("pallets", -533.0, 70.0, 0), ("crate_row", -533.5, 80.0, 90),
    ("crates", -493.0, 48.0, 0), ("shade", -493.0, 56.0, 0), ("pallets", -493.0, 63.0, 20), ("crate_row", -491.0, 72.0, 90), ("drums", -492.5, 80.0, 0),
    ("lean_to", -391.5, -15.2, 180), ("crate_row", -411.0, -23.0, 0), ("container_b", -400.5, -21.5, 90), ("reels", -420.0, -24.5, 0), ("sheet_fence", -423.6, -24.0, 0),
    ("fence_sec", -399.3, 463.6, 0), ("fence_sec", -399.3, 473.6, 0),
    # camp: annexes at the free gables, courtyards closed by fences and hedges, rows along both roads
    *[("annex", -560.5, y, 0) for y in (-4.6, 45.4, 95.4, 145.4)], *[("annex", -391.5, y, 180) for y in (18.4, 69.4)],
    *[("sheet_fence", -381.6, y, 0) for y in (5.5, 10.5, 53.0, 65.5, 106.0, 111.0)], *[("sheet_fence", -531.8, 119.5 + 5.0 * i, 180) for i in range(5)], *[("sheet_fence", -566.5, y, 180) for y in (3.0, 8.0, 53.0, 58.0, 103.0, 108.0)],
    ("tank_stand", -397.5, 10.0, 90), ("pallets", -387.0, 9.0, 0), ("reels", -391.0, 10.0, 0), ("pallets", -396.0, 54.5, 0), ("tank_stand", -396.5, 107.5, 90), ("drums", -392.0, 109.5, 0), ("reels", -393.0, 113.0, 0),
    ("carport", -391.5, 141.0, 180), ("annex", -391.5, 130.2, 180), ("bays_4", -406.0, 139.0, 0), *[("sheet_fence", -386.5 - 5.0 * i, 155.0, 270) for i in range(4)], ("container_a", -388.0, 157.2, 0), ("container_c", -395.0, 157.2, 0), ("container_d", -391.5, 157.2, 0, 2.60), ("tyres", -401.0, 128.0, 0), ("pallets", -401.0, 152.0, 0), ("crate_row", -388.5, 122.5, 0), ("drums", -399.0, 122.5, 0),
    *[("veg", x, y, 0) for x in (-448.0, -457.5) for y in (114.0, 121.0, 128.0)], ("shed", -453.0, 135.5, 90), ("tank_stand", -446.0, 135.0, 0), ("kit:bench", -442.0, 118.0, 0),
    ("carport", -528.0, 178.0, 90), ("annex", -517.0, 178.0, 270), ("crate_row", -528.0, 170.0, 0), ("reels", -515.5, 172.0, 0), *_stack(-576.0, 190.0, 0, 6, 0, 2.62, 0.6), *_stack(-386.5, 238.0, 0, 8, 0, 2.62, 0.7), ("crate_row_b", -393.5, 246.0, 90), ("pallets", -392.5, 253.5, 0), ("reels", -393.0, 258.0, 0),
    *_stack(-485.0, -37.5, 0, 2, 0, 2.62, 1.0), ("tank_stand", -487.0, -29.0, 0), ("pallets", -487.0, -24.0, 0), ("lean_to", -470.0, 2.5, 180),
    # yard: the entrance in the fence and what stands beside it
    ("wall", -463.0, 461.0, 0), ("wall", -449.0, 461.0, 0), ("crates", -462.5, 464.8, 0), ("drums", -459.8, 467.5, 0), ("pallets", -464.0, 470.5, 0), ("planter", -461.4, 459.6, 0), ("planter", -450.6, 459.6, 0),
    # apron: every shelter has its goods against the wing walls, the way to the doors stays free
    *[t for _, y in SHELTERS for t in _shelter(y)],
]
# hedges of low bushes: from, to
HEDGES = [((-453, 10.5), (-444, 10.5)), ((-436, 10.5), (-427, 10.5)), ((-567, 105), (-555, 105)), ((-550.5, -31), (-550.5, -24)), ((-550.5, 113), (-550.5, 126)), ((-550.5, 136), (-550.5, 141)), ((-401, 21), (-401, 30)), ((-401, 90), (-401, 100)),
          ((-449, -24.5), (-431, -24.5)), ((-401, 38.5), (-401, 49)), ((-401, 70.5), (-401, 81)), ((-458, 89), (-445, 89)), ((-435, 89), (-423, 89)), ((-456, 30.5), (-445, 30.5)), ((-435, 30.5), (-424, 30.5)), ((-463, -8), (-463, 9)), ((-488.5, -20), (-488.5, 8)), ((-487, 84), (-487, 97)),
          ((-549.5, 18), (-549.5, 27)), ((-549.5, 34), (-549.5, 40)), ((-549.5, 67), (-549.5, 77)), ((-549.5, 84), (-549.5, 90)), ((-463, 110), (-463, 131)), ((-442.5, 110), (-442.5, 116)), ((-442.5, 120), (-442.5, 131)), ((-538, 120), (-538, 142)), ((-400, 166), (-384, 166)), ((-430, 170), (-418, 170))]
for _a, _b in HEDGES:
    _n = max(1, round(math.dist(_a, _b) / 1.15))
    TREES += [("SM_Bush_B", _a[0] + (_b[0] - _a[0]) * _i / _n + _q.uniform(-0.15, 0.15), _a[1] + (_b[1] - _a[1]) * _i / _n + _q.uniform(-0.15, 0.15), _q.uniform(0, 360), _q.uniform(0.30, 0.38)) for _i in range(_n + 1)]
# for the ground (Tools/make_fort_ground.py): (kind, polygon in local metres)
GROUND = [
    ("gravel", [(-236, -200), (-206, -200), (-206, -108), (-236, -108)]), ("gravel", [(-265, -197), (-240, -197), (-240, -78), (-265, -78)]), ("trodden", [(-248, -396), (-238, -396), (-238, -364), (-248, -364)]),
    ("gravel", [(-552, 476), (-552, 556), (-560, 556), (-560, 476)]), ("gravel", [(-404, 496), (-424, 496), (-424, 542), (-404, 542)]), ("gravel", [(-438, 552), (-460, 552), (-460, 578), (-424, 578)]), ("trodden", [(-446, 634), (-460, 634), (-460, 650), (-446, 650)]),
    ("trodden", [(-549, -36), (-552.5, -36), (-552.5, 146), (-549, 146)]), ("trodden", [(-399, 20), (-404, 20), (-404, 100), (-399, 100)]), ("trodden", [(-535, -8), (-492, -8), (-492, 26), (-535, 26)]), ("trodden", [(-534, 552), (-508, 552), (-508, 566), (-534, 566)]), ("trodden", [(-530, 498), (-503, 498), (-503, 546), (-530, 546)]), ("trodden", [(-243, -404), (-262, -404), (-262, -396), (-243, -396)]), ("gravel", [(-203, -262), (-226, -262), (-226, -236), (-203, -236)]),
    ("trodden", [(-546, 220), (-560, 220), (-560, 244), (-546, 244)]), ("gravel", [(-460, 272), (-508, 272), (-508, 278), (-460, 278)]),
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

# scanned things in the rooms (Content/Python/fort_props.py): mesh of the room -> (thing, x, y, z, yaw, scale) in the frame of the room
# (x to the back, y to the left), and (width along x, along y, height) for the shadow that is worked out with the room's light
def shelf_goods(x, y, z, yaw, L, h, seed):
    """scanned things on the boards of fort_inside.shelf"""
    r, out = random.Random(seed), []
    sizes = {"carton": (0.34, 0.31, 0.23, 3.8), "carton_flat": (0.46, 0.45, 0.13, 0.75), "box_green": (0.30, 0.24, 0.12, 1.0), "files": (0.38, 0.32, 0.21, 1.0), "binder": (0.30, 0.18, 0.07, 1.0), "toolbox": (0.40, 0.21, 0.22, 0.9),
             "jerrycans": (0.16, 0.32, 0.38, 0.9), "briefcase": (0.42, 0.09, 0.33, 1.0), "towel": (0.40, 0.27, 0.10, 0.9), "bucket": (0.27, 0.27, 0.40, 0.85)}
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    for i in range(int(h / 0.52)):
        at = -L / 2 + 0.10
        while True:
            n = r.choice(("carton", "carton", "carton", "carton_flat", "box_green", "files", "files", "binder", "toolbox", "jerrycans", "briefcase", "towel", "bucket"))
            w, d, hh, sc = sizes[n]
            if at + w > L / 2 - 0.06:
                break
            v, u = at + w / 2, r.uniform(-0.03, 0.05)
            for j in range(r.randint(1, 3) if n in ("binder", "towel") else r.randint(1, 2) if n in ("box_green", "carton_flat") else 1):
                a = yaw - 90 + r.choice((0, 180)) + r.uniform(-7, 7)
                out.append((n, x + u * c - v * s, y + u * s + v * c, z + 0.145 + i * 0.52 + j * hh, a, sc, w if abs(s) > 0.5 else d, d if abs(s) > 0.5 else w, hh))
            at += w + r.choice((0.03, 0.05, 0.08, 0.30))
    return out


ROOM_THINGS = {"crewrooms": [
    *[("cabinet", x + 0.87, -10.08, 0, 90, 1.0, 0.68, 0.52, 1.74) for x in (32.4, 34.8, 37.2, 39.6)],
    ("trunk", 35.9, -4.0, 0, 8, 1.0, 0.62, 0.42, 0.41), ("trunk", 42.0, -4.2, 0, 95, 1.0, 0.42, 0.62, 0.41), ("box_green", 35.9, -4.0, 0.41, 20, 1.0, 0.3, 0.24, 0.12), ("bucket", 43.6, -6.6, 0, 40, 0.8, 0.26, 0.26, 0.4),
    ("switch", 36.75, -2.47, 1.25, 0, 1.0, 0.1, 0.06, 0.17), ("fusebox", 43.8, -7.6, 1.35, 90, 0.9, 0.3, 0.55, 0.42),
    ("pot", 45.42, -9.45, 0.96, 20, 1.35, 0.44, 0.40, 0.40), ("pot", 45.45, -8.75, 0.96, 80, 1.1, 0.36, 0.34, 0.33), ("pan", 45.45, -7.9, 0.96, 65, 1.3, 0.3, 0.4, 0.2), ("pan", 45.40, -7.2, 0.96, 110, 1.1, 0.3, 0.4, 0.2),
    ("sack", 45.45, -4.75, 0, 30, 1.0, 0.5, 0.5, 0.73), ("sack", 45.5, -4.2, 0, 100, 0.95, 0.5, 0.5, 0.7), ("bin", 45.45, -3.4, 0, 0, 1.0, 0.48, 0.44, 0.59),
    ("cabinet", 56.65, -9.9, 0, 0, 1.0, 0.52, 0.68, 1.74), ("crate_open", 56.6, -9.0, 0, 12, 1.0, 0.45, 0.52, 0.32), ("crate_open", 56.6, -8.95, 0.32, -8, 1.0, 0.45, 0.52, 0.32), ("steel_table", 54.2, -2.95, 0, 0, 0.8, 1.2, 0.6, 0.72), ("pot", 53.9, -2.95, 0.72, 40, 0.9, 0.3, 0.3, 0.27), ("crate", 56.45, -3.5, 0, 95, 1.5, 0.7, 0.55, 0.35), ("carton", 56.45, -3.5, 0.35, 20, 4.0, 0.36, 0.32, 0.24),
    ("switch", 49.75, -2.47, 1.25, 0, 1.0, 0.1, 0.06, 0.17), ("bucket", 46.2, -5.45, 0, 0, 0.75, 0.25, 0.25, 0.38),
    ("trunk", 65.4, -9.7, 0, 90, 1.0, 0.42, 0.62, 0.41), ("toolbox", 62.46, -8.70, 0.76, 8, 0.8, 0.36, 0.18, 0.22), ("bin", 60.2, -8.6, 0, 0, 0.8, 0.4, 0.35, 0.47), ("switch", 60.75, -2.47, 1.25, 0, 1.0, 0.1, 0.06, 0.17),
    ("desk", 61.8, -8.5, 0, 180, (1.5, 1.4, 1.03), 1.82, 0.86, 0.76), ("files", 61.15, -8.35, 0.76, 12, 1.0, 0.38, 0.32, 0.21), ("binder", 61.75, -8.65, 0.76, -15, 1.0, 0.30, 0.18, 0.07), ("binder", 61.72, -8.6, 0.83, 20, 1.0, 0.30, 0.18, 0.07), ("tray", 62.05, -8.3, 0.76, 0, 1.0, 0.11, 0.11, 0.04),
    *[("files_cab", x, -10.05, 0, 180, 1.0, 0.48, 0.63, 1.33) for x in (58.35, 58.86, 63.4, 63.91, 64.42)], ("files", 58.4, -10.05, 1.33, 95, 1.0, 0.32, 0.38, 0.21), ("carton", 58.9, -10.0, 1.33, 10, 4.0, 0.36, 0.32, 0.24), ("files", 63.9, -10.0, 1.33, 80, 1.0, 0.32, 0.38, 0.21), ("files", 63.92, -10.0, 1.54, 100, 0.95, 0.32, 0.38, 0.2),
    ("armchair", 59.2, -3.6, 0, 35, 0.85, 0.90, 0.95, 1.12), ("briefcase", 62.9, -8.3, 0, 20, 1.0, 0.42, 0.09, 0.33), ("files", 64.4, -4.0, 0, 15, 1.0, 0.38, 0.32, 0.21), ("files", 64.42, -4.02, 0.21, 40, 1.0, 0.38, 0.32, 0.21), ("carton_flat", 64.9, -3.5, 0, 10, 1.0, 0.46, 0.6, 0.13),
    *shelf_goods(65.7, -7.5, 0, 180, 4.0, 2.2, 5), ("towel", 42.0, -4.2, 0.41, 5, 1.0, 0.45, 0.30, 0.11), ("carton_big", 74.35, -9.3, 0, 90, 1.0, 0.84, 1.24, 0.62), ("carton", 74.2, -9.5, 0.62, 20, 4.5, 0.40, 0.36, 0.27), ("carton", 74.5, -9.0, 0.62, -12, 4.2, 0.38, 0.34, 0.25),
    ("pallet_tarp", 75.6, -9.3, 0, 90, 1.0, 1.01, 1.5, 1.04), ("crate", 74.9, -4.0, 0, 5, 1.6, 0.72, 0.58, 0.37), ("crate", 74.9, -4.0, 0.37, -7, 1.6, 0.72, 0.58, 0.37), ("crate_long", 73.6, -3.0, 0, 2, 1.0, 1.15, 0.5, 0.25), ("crate_long", 73.6, -3.0, 0.25, -3, 1.0, 1.15, 0.5, 0.25),
    ("drum_blue", 68.0, -3.0, 0, 0, 1.0, 0.48, 0.48, 0.64), ("drum_blue", 68.55, -2.95, 0, 70, 1.0, 0.48, 0.48, 0.64), ("jerrycans", 69.2, -2.85, 0, 90, 1.0, 0.16, 0.32, 0.43), ("switch", 69.7, -2.47, 1.25, 0, 1.0, 0.1, 0.06, 0.17),
],
    "workshop": [("workbench", 3.4, -4.3, 0.02, 0, 1.0, 1.52, 0.86, 0.77), ("motor", 3.1, -4.3, 0.77, 25, 0.9, 0.39, 0.33, 0.30), ("manifold", 3.75, -4.25, 0.79, -20, 0.9, 0.61, 0.25, 0.15), ("engine", 1.9, -9.25, 1.36, 30, 1.4, 0.62, 0.58, 0.73), ("pallet", 0.2, -7.6, 0.02, 8, 1.0, 1.16, 0.76, 0.13), ("engine", -0.05, -7.6, 0.15, 110, 1.3, 0.55, 0.55, 0.68),
                 ("motor", 0.55, -7.55, 0.15, 40, 1.0, 0.43, 0.37, 0.33), ("pallet", 2.4, 9.6, 1.25, 0, (1.85, 1.6, 1.0), 2.15, 1.22, 0.13), ("engine", 1.9, 9.6, 1.38, 80, 1.4, 0.58, 0.62, 0.73), ("gearbox", 2.55, 9.7, 1.38, 5, 1.6, 0.69, 0.30, 0.29), ("motor", 3.1, 9.4, 1.38, 60, 1.0, 0.43, 0.37, 0.33), ("bucket", 2.2, 9.5, 0.02, 0, 0.9, 0.29, 0.29, 0.43),
                 *[("tyre", -4.5 + i * 1.25, 13.9, 0.02 + j * 0.40, 47 * (i + 2 * j), 0.85, 1.05, 1.05, 0.41) for i in range(3) for j in range(3 - i)], ("tyre", 0.9, 13.5, 0.02, 20, 0.85, 1.05, 1.05, 0.41), ("gas", 7.35, 4.72, 0.02, 0, 1.15, 0.31, 0.31, 1.38), ("gas", 7.35, 5.10, 0.02, 80, 1.15, 0.31, 0.31, 1.38), ("exhaust", -4.6, -13.9, 0.02, 15, 1.4, 1.37, 0.38, 0.14), ("exhaust", -4.5, -13.5, 0.02, -8, 1.4, 1.37, 0.38, 0.14),
                 *[(n, -7.35, y, 0.92, a, 1.0, 0.45, 0.35, 0.22) for n, y, a in (("motor", -12.0, 30), ("manifold", -6.0, 85), ("gearbox", 7.0, 80), ("carton", 11.4, 10))],
                 *[(n, -7.35, y + d, 0.92, a, sc, 0.3, 0.3, 0.25) for y in (-11, -5.5, 5.5, 11) for n, d, a, sc in (("toolbox", -1.5, 100, 1.0), ("wrench", -0.7, 20, 1.0), ("hammer", 0.1, 70, 1.0), ("saw", 0.8, 110, 1.0), ("jerrycans", 1.6, 5, 0.9))],
                 ("barrel_green", -6.8, 1.5, 0.02, 0, 1.0, 0.6, 0.6, 0.88), ("barrel_red", -6.8, 0.8, 0.02, 60, 1.0, 0.6, 0.6, 0.88), ("barrel_green", -6.2, 1.2, 0.02, 90, 1.0, 0.6, 0.6, 0.88), ("rack", 3.0, 14.2, 0.02, 0, 1.0, 2.03, 0.76, 1.8), ("tarped", 5.5, 14.0, 0.02, 7, 1.3, 1.08, 0.86, 1.0),
                 ("cabinet", -7.4, -14.4, 0.02, 180, 1.0, 0.52, 0.68, 1.74), ("cabinet", -7.4, -13.7, 0.02, 180, 1.0, 0.52, 0.68, 1.74), ("pallet", 5.6, -13.6, 0.02, 4, 1.0, 1.16, 0.76, 0.13), ("crate", 5.4, -13.6, 0.15, 10, 1.5, 0.7, 0.55, 0.35), ("crate_long", 5.6, -13.6, 0.5, -4, 0.9, 1.0, 0.45, 0.23), ("bucket", -5.9, 3.6, 0.02, 0, 0.8, 0.3, 0.3, 0.4)],
    "shelter_2": [*[(n, x + d, 9.55, 0.96, a, sc, 0.3, 0.3, 0.25) for x in (-10, -15, -26) for n, d, a, sc in (("toolbox", -0.8, 5, 1.0), ("wrench", -0.2, 60, 1.0), ("hammer", 0.3, 160, 1.0), ("jerrycans", 0.8, 95, 0.8))],
                  *[("cabinet", -30.7 + i * 0.7, -9.75, 0.03, 90, 1.0, 0.68, 0.52, 1.74) for i in range(4)], ("pallet_tarp", -23.5, -9.2, 0.03, 90, 1.0, 1.01, 1.5, 1.04), ("drum_blue", -21.8, -9.5, 0.03, 0, 1.0, 0.48, 0.48, 0.64), ("tarp", -6.5, 6.6, 0.03, 30, 1.0, 2.7, 1.5, 0.1), ("bin", -12.6, 9.6, 0.03, 0, 1.0, 0.48, 0.44, 0.59)],
    "pen": [*[g for x in (15, 27, 51, 63) for g in shelf_goods(x + 1.0, 21.7, 2.0, -90, 4.0, 2.4, x)], ("pallet_tarp", 98.2, 8.4, 2.0, 10, 1.2, 1.8, 1.2, 1.25), ("pallet_tarp", 98.4, 10.4, 2.0, -4, 1.2, 1.8, 1.2, 1.25), ("tarped", 100.4, 9.2, 2.0, 12, 1.5, 1.2, 1.0, 1.15), ("crate_long", 42.4, 19.5, 2.0, 4, 1.2, 1.4, 0.6, 0.3), ("crate_long", 42.4, 19.5, 2.3, -3, 1.2, 1.4, 0.6, 0.3), ("crate", 43.9, 19.6, 2.0, 12, 1.7, 0.76, 0.6, 0.4),
            *[(n, x + dx, 20.6 + dy, 2.0, a, 1.0, 0.6, 0.6, 0.88) for x in (36.8, 73.0) for n, dx, dy, a in (("barrel_green", 0, 0, 0), ("barrel_green", 0.64, 0.1, 50), ("barrel_red", 0.3, -0.6, 100))], ("valve", 58.0, 21.2, 2.0, 90, 1.0, 0.4, 0.4, 1.1), ("valve", 59.0, 21.2, 2.0, 90, 1.0, 0.4, 0.4, 1.1), ("cabinet", 34.0, 21.6, 2.0, -90, 1.0, 0.68, 0.52, 1.74), ("cabinet", 34.7, 21.6, 2.0, -90, 1.0, 0.68, 0.52, 1.74)],
}
ROOM_LIGHT = {"crewrooms": (0.62, 0.55, 0.43), "workshop": (0.55, 0.53, 0.47), "shelter_2": (0.45, 0.42, 0.36), "pen": (0.42, 0.36, 0.27)}

# what lies together in the open: thing, x, y, z, yaw, scale round the place of the group (PROPS)
GROUPS = {
    "bin_": [("bin", 0, 0, 0, 0, 1.25)],
    "pallets": [*[("pallet", 0.03 * (i % 3), 0.02 * (i % 2), 0.13 * i, (2, -4, 1, 6, -2, 3, -5)[i], 1.0) for i in range(7)], *[("pallet", 0.15, 1.25, 0.13 * i, (-6, 3, 9)[i], 1.0) for i in range(3)], ("crate_open", 0.2, 1.25, 0.39, 20, 1.1), ("sack", 1.05, 1.1, 0, 40, 0.95), ("jerrycans", -0.95, 0.9, 0, 80, 1.0)],
    "nets": [("pallet", 0, 0, 0, 0, 1.2), ("sack", -0.3, 0.1, 0.15, 20, 1.0), ("sack", 0.28, -0.12, 0.15, 110, 1.05), ("tarp", 1.6, 0.3, 0, 35, 0.8), ("bucket", 0.9, -0.5, 0, 0, 1.0), ("crate_open", -1.0, 0.4, 0, 60, 1.2), ("crate_open", -1.0, 0.42, 0.38, 50, 1.2)],
    "crates": [("pallet_tarp", 0, 0, 0, 4, 1.15), ("pallet", 0.1, 1.45, 0, -5, 1.0), ("crate", -0.15, 1.45, 0.13, 3, 1.5), ("crate", 0.42, 1.42, 0.13, 95, 1.3), ("crate", 0.0, 1.45, 0.47, -9, 1.4), ("crate_long", -1.7, 0.2, 0, 88, 1.1), ("crate_long", -1.7, 0.15, 0.27, 93, 1.1), ("jerrycans", -1.2, 1.5, 0, 25, 1.0), ("jerrycans", -1.15, 1.9, 0, 10, 1.0)],
    "drums": [("barrel_green", 0, 0, 0, 0, 1.0), ("barrel_green", 0.64, 0.05, 0, 70, 1.0), ("barrel_red", 0.30, 0.60, 0, 140, 1.0), ("barrel_green", 0.95, 0.63, 0, 200, 1.0), ("jerrycans", -0.55, 0.45, 0, 80, 1.0), ("bucket", -0.45, -0.2, 0, 0, 0.8)],
    "cargo": [*[("pallet_tarp", i * 1.75, 0, 0, (3, -2, 5, -4)[i], 1.15) for i in range(4)], ("tarped", 0.1, 1.6, 0, 8, 1.4), ("tarped", 1.35, 1.65, 0, -3, 1.4), ("pallet", 3.2, 1.6, 0, 2, 1.0), ("pallet", 3.22, 1.6, 0.13, -3, 1.0), ("pallet", 3.18, 1.62, 0.26, 5, 1.0), ("pallet", 3.2, 1.6, 0.39, 1, 1.0),
              *[("sack", 4.6 + 0.48 * (i % 3), 1.4 + 0.45 * (i // 3), 0, 40 * i, 1.0) for i in range(6)], ("crate_long", 1.0, -1.35, 0, 2, 1.1), ("crate_long", 2.4, -1.3, 0, -4, 1.1), ("crate_long", 1.7, -1.33, 0.27, 3, 1.1), ("box_green", 1.6, -1.3, 0.51, 30, 1.0), ("toolbox", 3.4, -1.2, 0, 60, 1.0)],
    "gear": [("trunk", 0, 0, 0, 10, 1.0), ("box_green", 0.05, 0, 0.41, -12, 1.0), ("jerrycans", 0.55, 0.15, 0, 70, 1.0), ("sack", -0.62, 0.1, 0, 0, 0.85), ("crate_open", 0.1, -0.62, 0, 25, 1.0)],
    "wall": [("bagstack", -2.1, 0.1, 0, 5, 1.0), ("sandbags", 0, 0, 0, 0, 1.0), ("sandbags", 0.12, 0.05, 0.36, 2, 0.93), ("sandpile", 2.2, 0.1, 0, 20, 1.0)],
}
PROPS += [("cargo", -226, -262, 5), ("cargo", -226, -308, 92), ("cargo", -470, 474, 0), ("cargo", -492, 500, 90), ("cargo", -392, 226, 90)] \
    + [("gear", -523.6 + 14.2 * (i % 2), 55.2 + 8.5 * (i // 2), (-10, 170)[i % 2]) for i in range(10)] + [("wall", -381, 214, 90), ("wall", -381, 172, 90)]
PROPS += [("crates", -722, 146, 0), ("drums", -722, 150, 30), ("crates", -212, -215, 90), ("cargo", -212, -224, 90), ("drums", -212, -231, 10), ("crates", -545, 545, 0), ("drums", -545, 550, 0), ("crates", -545, 555, 180)]        # places that fort_life checked


def _under(x, y):
    """does a plant at x, y stand in or right beside one of the new things?"""
    half = {"annex": (3.3, 0.3, 4.2), "lean_to": (4.9, 0.3, 4.5), "barrack_b": (5.4, 15.6, 19.4), "tank_stand": (2.4, 1.6, 1.6), "crate_row": (1.5, 4.9, 4.9), "crate_row_b": (1.5, 4.9, 4.9), "reels": (2.5, 2.4, 1.2), "sheet_fence": (0.4, 2.6, 2.6)}
    for n, a, b, yaw, *_z in DENSE:
        if n in half:
            c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            u, v = (x - a) * c + (y - b) * s_, -(x - a) * s_ + (y - b) * c
            f, l0, l1 = half[n]
            if abs(u) < f + 0.3 and -l0 - 0.3 < v < l1 + 0.3:
                return True
    return False


TREES = [t for t in TREES if t[0] != "SM_Bush_B" or not _under(t[1], t[2])]
WALL_GRASS = [t for t in WALL_GRASS if not _under(*t)]
