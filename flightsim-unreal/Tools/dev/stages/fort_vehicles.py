"""All vehicles of the military island on concrete, near and from 60 m."""
import math

import os
import unreal

import stage

stage.new("fort_vehicles", ground="grey")
D = "/Game/Flight/Fort/Vehicles/SM_Fort"


def put(n, x, y, yaw=0.0, z=0.0, pitch=0.0, sy=1.0):
    a = stage.put(D + n, (x, y, z), yaw=yaw)
    if pitch or sy != 1:
        a.set_actor_rotation(unreal.Rotator(pitch=pitch, yaw=yaw, roll=0), False)
        a.set_actor_scale3d(unreal.Vector(1, sy, 1))
    return a


def part(n, x, y, yaw, dx, dy, dz, sy=1.0):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return put(n, x + dx * c - dy * s, y + dx * s + dy * c, yaw, dz, sy=sy)


def lorry(kind, x, y, yaw):
    put(f"Lorry_{kind}", x, y, yaw)
    for dx in (2.55, -1.35, -2.65):
        for s in (1, -1):
            part("Lorry_Wheel", x, y, yaw, dx, s * 1.0, .56, -s)


lorry("Tarp", 0, 0, 0)
lorry("Open", 0, 12, 0)
lorry("Fuel", 0, 24, 0)


def launcher(x, y, turn=0.0, up=18.0, rockets=4, wash=True):
    """as FortLaunchers.cpp puts it together: turntable and arm turn (degrees), the rockets lie on the rails"""
    put("Launcher", x, y, 0)
    if wash:
        put("Launcher_Wash", x, y, 0)
    part("Launcher_Table", x, y, 0, -2.4, 0, 1.43).set_actor_rotation(unreal.Rotator(pitch=0, yaw=turn, roll=0), False)
    c, s, cu, su = math.cos(math.radians(turn)), math.sin(math.radians(turn)), math.cos(math.radians(up)), math.sin(math.radians(up))
    px, py = x - 2.4 - 1.35 * c, y - 1.35 * s
    put("Launcher_Arm", px, py, turn, 2.60, pitch=up)
    for q in (-.42, .42, 1.26, -1.26)[:rockets]:
        d = 1.15 * cu - .60 * su
        put("Launcher_Rocket", px + d * c - q * s, py + d * s + q * c, turn, 2.60 + 1.15 * su + .60 * cu, pitch=up)


launcher(0, 40)
launcher(40, 40, 70, 42, 3, False)
put("Launcher_Wreck", 80, 40, 0)
for i, n in enumerate(("Fly_Rocket", "Fly_Missile", "Fly_Rail", "Fly_Flare")):
    put(n, 120 + 6 * i, 40, 0, 1.5)
put("Radar_Body", 0, 56, 0)
part("Radar_Antenna", 0, 56, 0, -2.3, 0, 3.05)
put("Car_Body", 0, 70, 0)
for dx in (1.22, -1.18):
    for s in (1, -1):
        part("Car_Wheel", 0, 70, 0, dx, s * .70, .38, -s)
put("Forklift_Body", 0, 78, 0)
part("Forklift_Fork", 0, 78, 0, 1.08, 0, .30)
put("Trailer_Cargo", 0, 86, 0)
put("Trailer_Covered", 0, 95, 0)
put("Trailer_Generator", 0, 104, 0)
put("Heli_Body", 0, 122, 0)
part("Heli_Rotor", 0, 122, 0, .9, 0, 3.72)
part("Heli_TailRotor", 0, 122, 0, -7.55, .42, 3.55)
put("Boat_Body", 0, 150, 0, 0.9)
part("Boat_Radar", 0, 150, 0, -.9, 0, 6.95)
put("Submarine", 0, 190, 0, 1.35)
if unreal.EditorAssetLibrary.does_asset_exist(D + "Lorry_Repair"):
    lorry("Repair", 0, -14, 0)


def row(mesh, places, wheels=()):
    """a parked row as on the island: instances, so that number, dirt and tone differ"""
    a = put(mesh, places[0][0], places[0][1])
    sds, lib = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
    h, _ = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=sds.k2_gather_subobject_data_for_instance(a)[0], new_class=unreal.HierarchicalInstancedStaticMeshComponent))
    comp = lib.get_object(lib.get_data(h))
    comp.set_static_mesh(unreal.load_asset(D + mesh))
    comp.add_instances([unreal.Transform(unreal.Vector(x * 100, y * 100, 0), unreal.Rotator(0, 0, 0), unreal.Vector(1, 1, 1)) for x, y in places], False, True)
    a.static_mesh_component.set_visibility(False)
    for x, y in places:
        for w, xs, half, z in wheels:
            for dx in xs:
                for s in (1, -1):
                    part(w, x, y, 0, dx, s * half, z, -s)


LORRY, CAR = [("Lorry_Wheel", (2.55, -1.35, -2.65), 1.0, .56)], [("Car_Wheel", (1.22, -1.18), .70, .38)]


row("Lorry_Tarp", [(-30, y) for y in (0, 4.6, 9.2)], LORRY)
row("Lorry_Open", [(-30, y) for y in (13.8, 18.4, 23.0)], LORRY)
for k, y in ("B", 13.8), ("C", 18.4):
    put("Lorry_Load" + k, -30, y)
put("Lorry_LoadA", 0, 12)
put("Boat_Lines", 0, 150, 0, .9)
row("Car_Body", [(-20, y) for y in (0, 3.4, 6.8, 10.2)], CAR)
for n, y, r, h, look in (("tarp", 0, 1, 1.9, 1.5), ("open", 12, 1, 1.9, 1.4), ("fuel", 24, 1, 1.9, 1.5), ("launcher", 40, 1.25, 2.4, 1.9), ("radar", 56, 1.2, 2.6, 2.6), ("car", 70, .55, 1.5, .8), ("fork", 78, .5, 1.5, 1.0),
                         ("cargo", 86, .75, 1.9, .9), ("covered", 95, .95, 2.0, 1.5), ("gen", 104, .7, 1.9, 1.8), ("heli", 122, 1.45, 2.2, 1.9), ("boat", 150, 2.0, 4.2, 2.6), ("sub", 190, 4.6, 7.0, 3.5)):
    stage.cam(n + "_front", (6.6 * r, y - 5.2 * r, h), look=(.3 * r, y, look), fov=50)
    stage.cam(n + "_back", (-6.8 * r, y - 4.8 * r, h * 1.25), look=(-.2 * r, y, look), fov=50)
    stage.cam(n + "_60", (46, y - 38, 6), look=(0, y, look), fov=22 if n not in ("sub", "boat") else 45)
# the wing of the jet with the missiles of the fight, places as in FortLaunchers.cpp
stage.put("/Game/Flight/Eurofighter/SM_Eurofighter_Airframe", (170, 40, 2.5))
for s in (1, -1):
    put("Fly_Rail", 170 - 1.60, 40 + s * 3.56, 0, 2.5 - .53)
    for q in (.20, -.20):
        put("Fly_Missile", 170 - 1.50, 40 + s * 3.56 + q, 0, 2.5 - 1.15)
stage.cam("jet_front", (176, 32.5, 1.6), look=(169, 37.5, 1.8), fov=45)
stage.cam("jet_below", (163, 34, .8), look=(168.6, 37, 1.8), fov=50)
for n, x in ("aim", 40), ("wreck", 80):
    stage.cam(n + "_front", (x + 9.5, 31.0, 3.4), look=(x - .4, 40, 2.4), fov=55)
    stage.cam(n + "_back", (x - 10.5, 47.5, 4.0), look=(x - 1, 40, 2.2), fov=55)
    stage.cam(n + "_air", (x - 70, -30, 60), look=(x, 40, 1), fov=14)
stage.cam("fly", (126, 35.2, 2.6), look=(128.5, 40, 1.5), fov=80)
stage.cam("door", (3.6, -2.9, 1.8), look=(1.5, -1.0, 1.5), fov=50)
stage.cam("car_in", (-.9, 68.4, 1.75), look=(.4, 70.1, 1.0), fov=65)
stage.cam("heli_nose", (7.6, 117.6, 1.7), look=(2.2, 122, 1.8), fov=50)
stage.cam("sub_deck", (-15, 187.6, 5.3), look=(1, 190, 5.0), fov=65)
stage.cam("sub_sail", (15, 180, 6), look=(6, 190, 6), fov=55)
stage.cam("boat_house", (8, 142, 5.0), look=(.4, 150, 3.6), fov=50)
stage.cam("repair", (6.6, -17.2, 2.5), look=(2.4, -14, 1.6), fov=50)
stage.cam("engine", (4.4, -14.7, 2.3), look=(2.5, -14, 1.4), fov=55)
stage.cam("parked", (-14, -4, 3.2), look=(-24, 7, 1.0), fov=60)
stage.cam("sides", (-34, 28, 2.4), look=(-31, 18.4, 1.6), fov=50)
stage.cam("loads", (-41, 25, 5.2), look=(-31, 17, 1.6), fov=55)
stage.cam("rope", (4.6, 90.4, 2.3), look=(0, 95, 1.6), fov=45)
stage.cam("row", (34, 44, 9), look=(0, 62, 1), fov=80)
stage.cam("night", (8, -6, 2.0), look=(0, 3, 1.4), fov=60, hour=21.0)
# NAME=value NIGHT=1 (with --only "^night"): lamps on and panes dark, as AFlightDayNight sets them
on = os.environ.pop("NIGHT", "") == "1"
for name in ("Night", "Lamps"):
    unreal.MaterialLibrary.set_scalar_parameter_value(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), unreal.load_asset("/Game/Flight/MPC_Flight"), name, 1.0 if on else 0.0)
