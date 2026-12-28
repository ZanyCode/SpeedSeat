"""The landmarks one by one, each on its own piece of ground or water. ONLY=ruin,kraken limits what is built (faster)."""
import glob
import importlib
import json
import math
import os

import unreal

import build_level as B
import landmarks
import stage

META = json.load(open(os.path.join(B.TOOLS_OUT, "island_meta.json")))
B.MAP.update(x0=META["landscape_location_cm"][0], extent=(META["size"] - 1) * META["spacing_m"] * 100.0, depth=unreal.load_asset("/Game/Flight/Textures/T_WaterDepth"))          # as on the island: the foam asks the sea for its height
importlib.reload(landmarks)
WANT = [w for w in os.environ.get("ONLY", "").split(",") if w]
want = lambda k: not WANT or k in WANT      # noqa: E731
stage.new("landmarks", ground="meadow", size=500)
M = landmarks.load()
landmarks.special("foam")
B.MAP.clear()
OLD = B.import_fbx_folder(os.path.join(B.TOOLS_OUT, "eggs"), "/Game/Flight/Eggs")
for m in OLD.values():
    for i, sm in enumerate(m.static_materials):
        mat = landmarks.egg_material(str(sm.material_slot_name).split(".")[0])
        if mat:
            m.set_material(i, mat)
OLD.update(M)
_put = stage.put


def put(*a, **k):                             # as on the island: the ground's decals stay off the landmarks
    o = _put(*a, **k)
    if hasattr(o, "static_mesh_component"):
        o.static_mesh_component.set_editor_property("receives_decals", False)
    return o


stage.put = put
V = "/Game/Flight/Vegetation/Plants/"
FAB = "/Game/Fab/Megascans/3D/"
SEA = 1000.0                                  # everything beyond x = 700 m stands in the sea
OCEAN = "/Game/Flight/Materials/Cache/" + os.path.basename(max(glob.glob(os.path.join(B.PROJ, "Content/Flight/Materials/Cache/M_Ocean_*.uasset")), key=os.path.getmtime))[:-7]
for mat, z in (("water", 0), ("sand", -2.4)):
    stage.put("/Engine/BasicShapes/Plane", (SEA, 0, z), scale=(600, 600, 1), material=unreal.load_asset(OCEAN) if mat == "water" else stage.ground_material(mat))


def foam(kind, x, y, yaw, sx, sy):
    stage.put(M["egg_foam_" + kind], (x, y, 0.09), yaw=yaw).set_actor_scale3d(unreal.Vector(sx, sy, 1))


def orbit(name, at, d, h, az, look=0.0, fov=60, hour=11.0):
    a = math.radians(az)
    stage.cam(name, (at[0] + math.cos(a) * d, at[1] + math.sin(a) * d, h), look=(at[0], at[1], look), fov=fov, hour=hour)


if want("ruin"):
    stage.put(M["egg_ruin"], (0, 0, 0))
    stage.put(M["egg_ruin_head"], (17.5, 9.5, -0.3), yaw=-8, roll=4)
    stage.put(V + "SM_RainTree_B", (-3, 2, 8.5), scale=0.8)
    stage.person((18, 0))
    orbit("ruin_air", (0, 0), 43, 22, -4, 5)
    orbit("ruin_side", (0, 0), 38, 14, -50, 5)
    orbit("ruin_near", (14, 6), 14, 3, 0, 2.5)
if want("kraken"):
    at = (SEA, 150)
    stage.put(M["egg_kraken_head"], (*at, 0), yaw=20, scale=1.4)
    foam("ring", at[0] + 1.8, at[1] + 0.7, 20, 15.5, 14.5)
    for k, (n, a, r, yaw, s) in enumerate((("a", 34, 17, 40, 1.35), ("b", 142, 13, 128, 1.4), ("d", 176, 12, 190, 1.4), ("a", 215, 17, 255, 1.2), ("c", 252, 14, 230, 1.35),
                                           ("d", 300, 13, 320, 1.4), ("b", -14, 15, -30, 1.25), ("boat", 62, 23, 20, 1.45))):
        w = math.radians(a)
        x, y = at[0] + math.cos(w) * r, at[1] + math.sin(w) * r
        stage.put(M["egg_tentacle_" + n], (x, y, -0.6), yaw=yaw, scale=s)
        foam("ring", x, y, 70 * k, 4.6, 4.0)
    orbit("kraken_review", at, 70, 25, 110, 3)
    orbit("kraken_front", at, 62, 22, 20, 3)
    orbit("kraken_side", at, 45, 6, 75, 4)
    orbit("kraken_island", at, 60, 25, 270, 4)
if want("galleon"):
    at = (SEA, 0)
    stage.put(M["egg_galleon"], (*at, -0.4), yaw=20, scale=1.25)
    foam("hull", at[0] - 1.4, at[1] - 0.5, 20, 23.6, 7.5)
    orbit("galleon_air", at, 105, 35, 95, 8)
    orbit("galleon_low", at, 42, 6, 60, 7)
if want("wreck"):
    at = (SEA, -120)
    stage.put(M["egg_wreck"], (*at, -2.2), yaw=20, roll=14, pitch=-4, scale=1.15)
    foam("hull", at[0] - 1, at[1] - 0.6, 20, 11.0, 4.6)
    orbit("wreck", at, 34, 11, -50, 2)
if want("electra"):
    at = (SEA + 100, 0)
    stage.put(M["egg_electra"], (*at, -1.3), yaw=60, roll=-9, pitch=-5)
    stage.put(M["egg_electra_tip"], (at[0] - 6, at[1] - 11, -0.6), yaw=130, roll=8)
    orbit("electra", at, 24, 9, 40, 0)
    orbit("electra_top", at, 22, 16, 200, 0)
if want("shark"):
    at = (SEA + 100, 100)
    sh = stage.put(M["egg_shark"], (*at, -0.3))
    sh.static_mesh_component.set_cast_shadow(False)
    landmarks.shade(B.spawn, sh, 7.5, 3.4, "Stage")
    orbit("shark", at, 12, 4, 50, 0)
    orbit("shark_side", at, 9, 5, 100, 0)
    stage.put(M["egg_shark"], (0, -60, 2.2)).static_mesh_component.set_cast_shadow(False)          # out of the water: skin, mouth, tail
    orbit("shark_dry", (0, -60), 6.5, 2.0, 60, 1.4)
    orbit("shark_head", (1.6, -60), 3.4, 1.2, 35, 1.4)
    stage.put(M["egg_bottle"], (at[0] + 60, at[1], 0), yaw=350)
    orbit("bottle", (at[0] + 60, at[1]), 6.5, 2.2, 250, 0.2)
    orbit("bottle_back", (at[0] + 60, at[1]), 5.0, 1.8, 95, 0.2)
    for k, n in enumerate(("brain", "branch", "sponge", "head", "head_b", "head_c")):
        stage.put(M["egg_reef_" + n], (at[0] + 100 + 3 * k, at[1], -2.4))
    orbit("reef", (at[0] + 107, at[1]), 13, 7, 250, -2)
if want("animals"):
    at = (SEA + 100, -100)
    stage.put(OLD["egg_turtle"], (*at, -0.4))
    orbit("turtle", at, 30, 12, 40, 1)
    stage.put(OLD["egg_duck"], (at[0] - 80, at[1], 0), scale=3.0)
    orbit("duck", (at[0] - 80, at[1]), 62, 24, 40, 12)
    orbit("duck_back", (at[0] - 80, at[1]), 40, 26, 150, 12)
    stage.put(OLD["egg_catalina"], (at[0], at[1] - 80, -2.6), roll=6)
    orbit("catalina", (at[0], at[1] - 80), 32, 14, 40, 0)
for k, (name, d, h, az, look) in enumerate((("lighthouse", 45, 24, 30, 13), ("observatory", 32, 16, 20, 5), ("throne", 24, 8, 25, 6))):
    if want(name):
        at = (0, 60 + 60 * k)
        stage.put(M["egg_" + name], (*at, 0))
        stage.person((at[0] + 11, at[1] + 3))
        if name == "throne":
            import kit
            kit.ground_decal(B.spawn, "Sand", landmarks.special("sand"), *at, 0, 0, 36, 36, 6.0, 1)
            orbit("throne_back", at, 22, 8, 200, 6)
        orbit(name, at, d, h, az, look)
        orbit(name + "_near", at, d * 0.5, h * 0.45, az + 25, look * 0.7)
if want("small"):
    import kit
    at = (-90, -120)
    kit.ground_decal(B.spawn, "Camp", landmarks.special("camp"), *at, 0, 0, 20, 20, 6.0, 2)          # scale 1 here, 1.5 on the island
    stage.put(M["egg_camp_fx"], (*at, 0.05))
    night = (-90, -230)                       # a second camp for the picture by night, with the light as FlightDayNight converts it
    stage.put(M["egg_pirate_camp"], (*night, 0.05))
    kit.ground_decal(B.spawn, "CampNight", landmarks.special("camp"), *night, 0, 0, 20, 20, 6.0, 2)
    stage.put(M["egg_camp_fx"], (*night, 0.05))
    landmarks.camp_fire(B.spawn, *at, 0.0, "Stage")
    landmarks.camp_fire(B.spawn, *night, 0.0, "Stage")
    for o in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if o.actor_has_tag("NightLight") and o.get_actor_label().startswith("LandmarkCampFire"):
            c = o.point_light_component
            if abs(o.get_actor_location().y / 100 - night[1]) > 5:
                c.set_visibility(False)           # by day it is off
                continue
            lux = 1.3 * c.get_editor_property("intensity") / max(c.get_editor_property("attenuation_radius") * 0.0025, 1.0) ** 2
            for prop, val in (("use_inverse_squared_falloff", False), ("intensity_units", unreal.LightUnits.UNITLESS), ("light_falloff_exponent", 3.0), ("intensity", lux)):
                c.set_editor_property(prop, val)
    orbit("camp_night", night, 15, 5, 35, 1, hour=20.5)
    orbit("camp_night_air", night, 70, 40, 60, 0, hour=20.5)
    kit.ground_decal(B.spawn, "Path", landmarks.special("path"), 21, 120, 0, 0, 19, 4.6, 6.0, 3)
    kit.ground_decal(B.spawn, "Soil", landmarks.special("apron"), 0, 120, 0, 0, 32, 32, 6.0, 2)
    kit.ground_decal(B.spawn, "Gravel", landmarks.special("gravel"), 0, 60, 0, 0, 19, 19, 6.0, 3)
    kit.ground_decal(B.spawn, "Field", landmarks.special("field"), -60, 0, 0, 0, 330, 104, 6.0, 1)
    orbit("field", (-60, 0), 190, 130, 90, 0)
    stage.put(M["egg_letters"], (-190, 60, 0), yaw=180, scale=1.6)
    orbit("letters", (-190, 60), 190, 60, 0, 10)
    orbit("letters_far", (-190, 60), 3000, 420, 0, 20)          # as far as they have to be readable
    orbit("letters_near", (-190, 60), 75, 14, 30, 14)
if want("sites"):                             # what grows and stands around them (Content/Python/landmark_sites.py), here on level ground
    import types
    import kit
    import landmark_sites
    import village
    importlib.reload(landmark_sites)

    def inst(mesh, loc_cm, yaw=0.0, scale=(1.0, 1.0, 1.0), mats_=None, folder="", collide=True, pitch=0.0, roll=0.0, custom=None):
        o = B.spawn(unreal.StaticMeshActor, loc_cm, (pitch, yaw, roll), "Site")
        o.static_mesh_component.set_static_mesh(mesh)
        o.static_mesh_component.set_editor_property("receives_decals", False)
        o.set_actor_scale3d(unreal.Vector(*scale))
        for i, v in enumerate(custom or ()):
            o.static_mesh_component.set_custom_primitive_data_float(i, v)
    LEVEL = lambda x, y: 0.0      # noqa: E731
    at = (-120, 190)
    stage.put(M["egg_lighthouse"], (*at, -0.2))
    landmark_sites.lighthouse(B.spawn, inst, types.SimpleNamespace(inst=inst, kit=kit.meshes()), LEVEL, *at)
    orbit("site_lighthouse", at, 90, 42, 43, 6)
    orbit("site_lighthouse_low", at, 59, 14, 30, 9)
    orbit("site_yard", (at[0] + 8, at[1] + 6), 26, 6, 20, 2)
    orbit("site_lookout", (at[0] + 78, at[1] + 5), 30, 9, 60, 1)
    at = (140, -170)
    stage.put(M["egg_ruin"], (*at, -1.7), yaw=20)
    landmark_sites.ruin(B.spawn, inst, LEVEL, *at, 20, -1.7)
    orbit("site_ruin", at, 46, 25, 17, 3)
    orbit("site_ruin_low", at, 35, 11, 19, 4)
    orbit("site_ruin_side", at, 34, 12, -40, 4)
    at = (SEA + 260, 60)
    stage.put(OLD["egg_catalina"], (*at, -2.4 - 0.6), yaw=300, roll=6)
    landmark_sites.catalina(inst, M, lambda x, y: -2.4, *at, 300, -3.0)
    orbit("site_catalina", at, 46, 21, 250, -1)
    orbit("site_catalina_top", at, 24, 24, 60, -2)
for k, (name, d, h, look) in enumerate((("pirate_camp", 14, 5, 1), ("hammock", 9, 3, 1), ("hello_pilot", 32, 17, 0), ("ufo", 34, 14, 3), ("f1", 9, 3, 0.5))):
    if want("small"):
        at = (-90, -120 + 60 * k)
        if name == "hello_pilot":
            kit.ground_decal(B.spawn, "Castaway", landmarks.special("camp"), at[0] - 7.6, at[1] - 1.0, 0, 40, 22, 22, 6.0, 2)
            stage.put(OLD["egg_ring"], (at[0] - 120, at[1], 0))
            orbit("ring", (at[0] - 120, at[1]), 60, 24, 25, 16)
            orbit("castaway_near", (at[0] - 8, at[1] - 2), 14, 5, 25, 0.8)
        stage.put(OLD["egg_" + name], (*at, 0.05))
        orbit(name, at, d, h, 0 if name == "hello_pilot" else 35, look)
