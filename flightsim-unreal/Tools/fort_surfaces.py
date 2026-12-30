"""Surfaces of the military island: Megascans from Fab in one texture array, so that a room with ten materials is still one draw call.

name -> metres that one picture covers. The slice in UV1.x is 20 + the place in this list (below 20 are the slices of the village kit).
"""
FIRST = 20
FAB = {"f_wall": "Damaged_Wall_Plaster", "f_old": "Worn_Painted_Wall", "f_conc": "Weathered_Concrete_Wall", "f_floor": "Dusty_Concrete_Floor", "f_tile": "White_Ceramic_Tiles", "f_check": "Dirty_Ceramic_Tiles",
       "f_steel": "Painted_Metal_Sheet", "f_plank": "Wooden_Floor", "f_canvas": "Sandbag_Canvas", "f_cotton": "Cotton_Twill"}
SIZE = {"f_wall": 2.0, "f_old": 2.0, "f_conc": 2.5, "f_floor": 2.5, "f_tile": 1.5, "f_check": 1.6, "f_steel": 0.8, "f_plank": 2.0, "f_canvas": 0.8, "f_cotton": 0.4}
OWN = {"f_vinyl": 1.6, "f_bare": 1.2}          # drawn by make_fort_surfaces.py: skin of the inflatables with creases, sheet steel of kitchens
SIZE.update(OWN)
KIT = ["corr", "boards"]          # taken over from the village kit; block, rust and signs were on no model
NAMES = list(FAB) + list(OWN) + ["k_" + n for n in KIT]
SLICE = {n: FIRST + i for i, n in enumerate(NAMES)}
ROOM = {"plaster": "f_wall", "wood": "f_plank", "smooth": "f_steel", "cloth": "f_cotton", "clap": "f_plank", "thatch": "f_plank", "box": "k_corr", "stone": "f_conc", **{n: "k_" + n for n in KIT}}      # what the old names become in rooms; concrete: floor or wall
