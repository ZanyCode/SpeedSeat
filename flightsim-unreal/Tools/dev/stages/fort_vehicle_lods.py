"""Every distance step of the parked vehicles next to each other: the full model left, then step 1 to 3. For the eye; Tools/dev/check_fort_lods.py measures."""
import math

import unreal

import stage

stage.new("fort_vehicle_lods", ground="grey")
D = "/Game/Flight/Fort/Vehicles/SM_Fort"
LORRY = [("Lorry_Wheel", dx, s, .56, s) for dx in (2.55, -1.35, -2.65) for s in (1.0, -1.0)]
CAR = [("Car_Wheel", dx, s * .7, .38, s) for dx in (1.22, -1.18) for s in (1, -1)]
ROWS = [("lorry_tarp", 5, 10, [("Lorry_Tarp", 0, 0, 0, -1), *LORRY]), ("lorry_a", 5, 10, [("Lorry_Open", 0, 0, 0, -1), ("Lorry_LoadA", 0, 0, 0, -1), *LORRY]), ("lorry_b", 5, 10, [("Lorry_Open", 0, 0, 0, -1), ("Lorry_LoadB", 0, 0, 0, -1), *LORRY]),
        ("lorry_c", 5, 10, [("Lorry_Open", 0, 0, 0, -1), ("Lorry_LoadC", 0, 0, 0, -1), *LORRY]), ("lorry_fuel", 5, 10, [("Lorry_Fuel", 0, 0, 0, -1), *LORRY]), ("lorry_repair", 5, 10, [("Lorry_Repair", 0, 0, 0, -1), *LORRY]),
        ("car", 3, 6, [("Car_Body", 0, 0, 0, -1), *CAR]), ("forklift", 3, 6, [("Forklift_Body", 0, 0, 0, -1), ("Forklift_Fork", 1.08, 0, .14, -1)]), ("cargo", 4, 7, [("Trailer_Cargo", 0, 0, 0, -1)]),
        ("covered", 5, 9, [("Trailer_Covered", 0, 0, 0, -1)]), ("generator", 4, 8, [("Trailer_Generator", 0, 0, 0, -1)]), ("launcher", 6, 13, [("Launcher", 0, 0, 0, -1)]),
        ("radar", 6, 12, [("Radar_Body", 0, 0, 0, -1), ("Radar_Antenna", -2.3, 0, 3.05, -1)]), ("heli", 11, 17, [("Heli_Body", 0, 0, 0, -1), ("Heli_Rotor", .9, 0, 3.72, -1), ("Heli_TailRotor", -7.55, .42, 3.55, -1)]),
        ("boat", 9, 22, [("Boat_Body", 0, 0, 1.45, -1), ("Boat_Radar", -.9, 0, 7.5, -1)]), ("submarine", 20, 55, [("Submarine", 0, 0, 4.0, -1)])]
x = 0.0
for name, wide, far, parts in ROWS:
    x += far
    for k in range(4):
        for mesh, dx, dy, dz, s in parts:
            a = stage.put(D + mesh, (x + dx, k * wide + dy, dz))
            if s > 0:
                a.set_actor_scale3d(unreal.Vector(1, -1, 1))
            q = unreal.load_asset(D + mesh)
            a.static_mesh_component.set_forced_lod_model(min(k + 1, q.get_num_lods()))
    mid = 1.5 * wide
    stage.cam(name, (x + far * 1.75, mid - wide * 2.2, far * .42), look=(x, mid, far * .10), fov=52)
    x += far * 1.75
