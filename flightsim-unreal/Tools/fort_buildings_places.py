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
FLOODS = [(-835, 130), (-835, 330), (-835, 520), (-705, 640), (-705, 840), (-374, 300), (-588, 300), (-588, -58), (-374, -58), (-262, -80), (-262, -440), (-405, 655), (-555, 470), (410, 262), (410, 398)]

# paving, level with the pads (z 16): convex polygons, and the yellow lines are in the material (FORT_APRON)
PAVING = [
    [(-826, 118), (-712, 118), (-712, 542), (-826, 542)],                                                   # apron
    [(-878, 230), (-826, 238), (-826, 262), (-878, 270)], [(-878, 222), (-866, 238), (-866, 262), (-878, 278)],          # way to the runway
    [(-878, 720), (-790, 728), (-790, 752), (-878, 760)], [(-878, 712), (-866, 728), (-866, 752), (-878, 768)],
    [(-792, 632), (-733, 632), (-733, 843), (-792, 843)],                                                   # in front of the shelters
]
