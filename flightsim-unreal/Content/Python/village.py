"""Places the airfield, the village, its farmland and the harbour (called by places.py and stage_airstrip of build_level.py).

What stands where comes from Tools/make_village.py (village_plan.json), the models and materials from kit.py. `c` is the namespace
that places.py hands over: inst (collects instances, one batch per mesh), spawn, H (height), rp (runway coordinates), flood, log ...
"""
import json
import math
import os
import random

import unreal

import build_level as B
import kit

# metres after which small things are no longer drawn (Niedrig has no time for them)
CULL = {"stand_kit": 350, "scooter": 420, "hose": 300, "drift": 110, "shed": 1300, "trestles": 400, "person_stand": 450, "person_walk": 450, "person_woman": 450, "person_carry": 450, "person_sit": 350, "person_child": 400, "person_lean": 450, "person_talk": 450, "person_shopper": 450, "person_mech": 450, "person_marshal": 450, "person_sweep": 450, "person_porter": 450, "person_sit_b": 350, "domino_table": 300, "vendor": 500, "net_heap": 400, "chicken": 130, "laundry_line": 400,
        "crate_stack": 260, "bin_barrel": 260, "bench": 380, "kerb": 380, "wire": 450, "fence_garden": 650, "fence_picket": 600, "wall_garden": 900, "wall_5": 900, "fence": 700, "fence_yard": 650, "water_tank": 900, "cones": 300,
        "well": 700, "tree_ring": 700, "boat_dinghy": 1500, "lamp_post": 1500, "car": 1300, "pickup": 1300}
CULL.update({n + t: CULL[n] for n, ts in (("person_stand", ("_l", "_r", "_b", "_b_l", "_b_r")), ("person_woman", ("_l", "_r")), ("person_talk", ("_l", "_r", "_b", "_b_l", "_b_r", "_c", "_c_l", "_c_r")), ("person_shopper", ("_l", "_r")), ("person_sit", ("_c", "_t", "_b_t", "_c_t"))) for t in ts})      # heads turned to one side, hands on a table
CULL.update({n: 450 for n in ("person_shopper_b", "person_shopper_b_l", "person_shopper_b_r", "person_shopper_b_p", "person_stand_p", "person_woman_b", "person_woman_b_l", "person_woman_b_r", "person_carry_b", "person_mech_b", "person_mech_b_l", "person_mech_b_r")})
NO_COLLISION = {"stand_kit", "hose", "drift", "chicken", "laundry_line", "wire", "kerb", "cones"} | {n for n in CULL if n.startswith("person")}
NO_SHADOW = {"drift", "wire", "kerb", "SM_Cessna_Hulls"}
HULLS = [(0.05, 0.17, 0.30), (0.42, 0.09, 0.06), (0.50, 0.36, 0.08), (0.05, 0.22, 0.19), (0.58, 0.56, 0.50), (0.10, 0.30, 0.42)]
BANDS = [(0.58, 0.56, 0.50), (0.48, 0.33, 0.05), (0.03, 0.17, 0.20), (0.40, 0.07, 0.05)]


def plan(tools_out):
    return json.load(open(os.path.join(tools_out, "village_plan.json")))


def _cd(c):
    return [-1.0] * 9 if c is None else [float(v) for v in c]


def put(c, name, x, y, z, yaw=0.0, cols=None, folder="Places/Village", scale=(1, 1, 1), pitch=0.0, roll=0.0):
    while name.count("_") > 1 and name not in c.kit and name.startswith("person_"):      # the turned head is not imported yet: the plain figure
        name = name.rsplit("_", 1)[0]
    if name not in c.kit and name.startswith("person_"):           # a figure that is not imported yet
        B.log(f"village: {name} is missing, person_stand takes its place")
        name = "person_stand"
    c.inst(c.kit[name], (x * 100, y * 100, z * 100), yaw, scale, folder=folder, collide=name not in NO_COLLISION, custom=_cd(cols), pitch=pitch, roll=roll)


# ------------------------------------------------------------------ paving (stage airstrip) ---
def airstrip(spawn, meta):
    """runway, apron and taxiway; tagged so that the flight model uses paved friction"""
    rw = meta["runway"]
    cx, cy = rw["center"]
    yaw, z = rw["heading_deg"], rw["elevation"]
    numbers = B.tex(os.path.join(B.TOOLS_OUT, "textures", "T_RunwayNumbers.png"), srgb=False)
    a = spawn(unreal.StaticMeshActor, (cx * 100, cy * 100, z * 100 - 8), (0, yaw, 0), "Runway")
    a.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
    a.set_actor_scale3d(unreal.Vector(rw["length"], rw["width"], 0.2))
    a.static_mesh_component.set_material(0, kit.runway_material(meta, numbers))
    b = spawn(unreal.StaticMeshActor, (cx * 100, cy * 100, z * 100 + 1), (0, yaw, 0), "Apron")
    b.static_mesh_component.set_static_mesh(kit.meshes({"paving"})["paving"])
    b.static_mesh_component.set_material(0, kit.apron_material(meta))
    for q in (a, b):
        q.tags = [unreal.Name("Runway")]
        s = q.static_mesh_component
        s.component_tags = [unreal.Name("Runway")]
        s.set_editor_property("receives_decals", False)
        s.set_editor_property("cast_shadow", False)


def ground(spawn_, meta, tools_out, only=None):
    """the ground decals; those of earlier builds go first (without a folder clear_stage did not find them and they piled up)"""
    kinds = (("GroundVillage",) if not only or "village" in only else ()) + (("GroundAirfield", "GroundRunway", "GroundMown") if not only or "airfield" in only else ())
    for a_ in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a_, unreal.DecalActor) and a_.get_actor_label().startswith(kinds):
            a_.destroy_actor()

    def spawn(*k):
        s_ = spawn_(*k)
        s_.set_folder_path("Places/Ground")
        return s_
    p = plan(tools_out)["maps"]
    tx = os.path.join(tools_out, "textures")
    rw = meta["runway"]
    cx, cy = rw["center"]
    yaw, z = rw["heading_deg"], rw["elevation"]
    h = math.radians(yaw)
    rp = lambda a, l: (cx + math.cos(h) * a - math.sin(h) * l, cy + math.sin(h) * a + math.cos(h) * l)      # noqa: E731
    fields = plan(tools_out)["fields"]
    if not only or "village" in only:
        v = p["village"]
        m = kit.ground_material("Village", os.path.join(tx, "T_GroundVillage.png"), (v["x"], v["y"], 0.0, v["size"], v["size"]), fields[0]["yaw"] if fields else 0.0,
                                plaza=(round(plan(tools_out)["plaza"][0], 1), round(plan(tools_out)["plaza"][1], 1), 26.0))
        kit.ground_decal(spawn, "GroundVillage", m, v["x"] + v["size"] / 2, v["y"] + v["size"] / 2, 25.0, 0.0, v["size"], v["size"], 60.0)
    if not only or "airfield" in only:
        v = p["airfield"]
        o = rp(v["along"], v["lat"])
        m = kit.ground_material("Airfield", os.path.join(tx, "T_GroundAirfield.png"), (o[0], o[1], yaw, v["size"], v["size"]), sand_slice=4)
        q = rp(v["along"] + v["size"] / 2, v["lat"] + v["size"] / 2)
        kit.ground_decal(spawn, "GroundAirfield", m, q[0], q[1], z, yaw, v["size"], v["size"], 25.0, 1)
        q = rp(0.0, -55.0)
        kit.ground_decal(spawn, "GroundMown", kit.mown_material(meta, os.path.join(tx, "T_GroundAirfield.png"), (float(v["along"]), float(v["lat"]), float(v["size"]))), q[0], q[1], z, yaw, 1424.0, 234.0, 25.0, -1)
        L, W = p["runway"]["size"]
        o = rp(-L / 2, -W / 2)
        m = kit.ground_material("Runway", os.path.join(tx, "T_GroundRunway.png"), (o[0], o[1], yaw, L, W), sand_slice=4)
        kit.ground_decal(spawn, "GroundRunway", m, cx, cy, z, yaw, L, W, 8.0, 0)


# ------------------------------------------------------------------ airfield ---
AIRFIELD = [("terminal", -380, -124, None), ("hangar", -262, -141, None), ("hangar_small", -222, -136, None), ("tower", -478, -118, None), ("fuel_station", -326, -112, None)]
TEAL, NAVY, SAND_ = (0.03, 0.20, 0.21), (0.035, 0.07, 0.20), (0.62, 0.33, 0.04)      # stripes of the kit aircraft
# along, lateral, heading, aircraft ("" = Cessna, B and C = its other paint schemes), stripe
PARKED = ((-436, -78, -90, "", None), (-416, -77.0, -94, "plane_low", TEAL), (-386, -76, -89, "plane_twin", NAVY), (-368, -77.5, -92, "B", None), (-345, -78.3, -88, "C", None), (-326, -77.8, -91, "", None),
          (-280.5, -76.5, -91, "plane_low", SAND_), (-260.6, -140.6, -87, "C", None), (-222, -74, -86, "plane_twin", TEAL), (-242, -75.5, -93, "B", None))
CESSNA = [("SM_Cessna_Airframe", (0, 0, 0)), ("SM_Cessna_Propeller", (236, 0, 0)), ("SM_Cessna_FlapL", (-55.29, -187.5, 112.08)), ("SM_Cessna_FlapR", (-55.29, 187.5, 112.08)),
          ("SM_Cessna_AileronL", (-40.59, -417.5, 118.91)), ("SM_Cessna_AileronR", (-40.59, 417.5, 118.91)), ("SM_Cessna_Elevator", (-533, 0, 30)), ("SM_Cessna_Rudder", (-516.1, 0, 36))]


def livery(kind):
    """the material of the Cessna with another picture (Tools/make_cessna_liveries.py)"""
    t = B.tex(os.path.join(B.TOOLS_OUT, "cessna", f"T_Cessna_Livery_{kind}.png"), "/Game/Flight/Kit/Textures")
    n, o = (unreal.load_asset(f"/Game/Flight/Cessna/T_Cessna_Livery_{q}") for q in ("N", "ORM"))

    def make(m):
        MP, MEL = unreal.MaterialProperty, unreal.MaterialEditingLibrary
        m.set_editor_property("used_with_instanced_static_meshes", True)
        s = B.sample(m, t, None, -900, 250)
        c = B.hlsl(m, "return V.rgb * C.rgb;", {"V": B.expr(m, unreal.MaterialExpressionVertexColor, -900, 0), "C": (s, "RGB")}, x=-500, y=100)
        B.out(m, c, MP.MP_BASE_COLOR)
        B.out(m, B.sample(m, n, None, -900, 500, normal=True), MP.MP_NORMAL, "RGB")
        q = B.sample(m, o, None, -900, 800, linear=True)
        B.out(m, q, MP.MP_ROUGHNESS, "G")
        B.out(m, q, MP.MP_METALLIC, "B")
        B.out(m, q, MP.MP_AMBIENT_OCCLUSION, "R")
    return kit.cached(f"M_CessnaLivery_{kind}", (kind, t.get_path_name(), 1), make)


def airfield(c):
    rw = c.meta["runway"]
    head, elev = rw["heading_deg"], rw["elevation"]
    front, A = head + 90.0, "Places/Airport"
    r = random.Random(12)
    for nm, a, l, col in AIRFIELD:
        put(c, nm, *c.rp(a, l), elev - 0.04, front, col, A)
    put(c, "fuel_truck", *c.rp(-337.5, -88.5), elev + 0.01, head + 4, None, A)
    put(c, "hose", *c.rp(-340.9, -86.6), elev + 0.012, head + 106, None, A)
    for k, (a, l, yaw, kind, col) in enumerate(PARKED):
        x, y = c.rp(a, l)
        if k % 2 == 0 and k < 6 or k == 8:
            put(c, "cones", *c.rp(a + (7.6 if kind == "plane_twin" else 6.6), l + 1.0), elev + 0.01, r.uniform(0, 360), None, A)
        if kind.startswith("plane"):
            put(c, kind, x, y, elev + 0.005, head + yaw + 180.0, (0.5, 0.5, 0.5, 0.5, 0.5, 0.5, *col), A)
            continue
        paint = [(0, livery(kind))] if kind else None
        if l > -130:
            put(c, "stand_kit", x, y, elev + 0.01, head + yaw + 180.0, None, A)
        w = head + yaw + 180.0
        cw, sw = math.cos(math.radians(w)), math.sin(math.radians(w))
        up = 0.08 if l < -130 else 0.0                              # on the floor of the hangar
        for pn, off in CESSNA:
            pm = unreal.load_asset(f"/Game/Flight/Cessna/{pn}")
            if pm:
                c.inst(pm, (x * 100 + off[0] * cw - off[1] * sw, y * 100 + off[0] * sw + off[1] * cw, (elev + up) * 100 + 111 + off[2]), w, mats_=[(i, m) for i, s in enumerate(pm.static_materials) for _, m in (paint or ()) if str(s.material_slot_name) == "M_Livery"] or None, folder=A, collide=False)
        put(c, "SM_Cessna_Hulls", x, y, elev + up + 1.11, w, None, A)                     # collision only, not drawn
    put(c, "windsock", *c.rp(rw["length"] / 2 - 260, -48), c.H(*c.rp(rw["length"] / 2 - 260, -48)) - 0.02, 180.0, None, A)
    put(c, "windsock", *c.rp(-340, -39.0), c.H(*c.rp(-340, -39.0)) - 0.02, 200.0, None, A)
    for s in (1, -1):                                                # PAPI on the left of both touchdown zones, lenses to the approach
        put(c, "papi", *c.rp(s * (rw["length"] / 2 - 300), -22 * s if False else -22), elev, head + (0 if s < 0 else 180), None, A)
    # behind and between the buildings
    for nm, a, l, yaw, col in (("container", -200, -141, 0, (0.10, 0.20, 0.33)), ("container", -200, -144.6, 2, (0.34, 0.08, 0.04)), ("pickup", -345, -156, 84, (0.33, 0.04, 0.03)),
                               ("car", -338, -156.5, 92, (0.50, 0.49, 0.45)), ("car", -318, -157, -88, (0.05, 0.13, 0.27)), ("water_tank", -396, -135, 90, None), ("bin_barrel", -368.8, -134, 0, None),
                               ("bin_barrel", -368.0, -133.6, 0, None), ("bin_barrel", -248.2, -128.0, 0, None), ("bin_barrel", -247.5, -128.5, 0, None), ("bin_barrel", -248.0, -129.1, 0, None), ("crate_stack", -243, -146, 200, None), ("crate_stack", -211, -141, 20, None), ("bench", -472, -112.5, 90, None),
                               ("crate_stack", -272, -149, 120, None), ("scooter", -276.6, -127.8, 82, (0.06, 0.17, 0.30)), ("scooter", -275.5, -127.6, 97, (0.42, 0.06, 0.04)),
                               ("pickup", -281.5, -118.5, 72, (0.50, 0.34, 0.04))):
        put(c, nm, *c.rp(a, l), elev - 0.02, head + yaw, None if col is None else (*col, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5), A)
    for nm, a, l, yaw, z in (("person_stand", -318.0, -70.5, 45, 0.02), ("person_woman", -317.1, -69.6, 225, 0.02), ("person_walk", -372, -104, 60, 0.02), ("person_marshal", -331, -98.5, 150, 0.02),
                             ("person_sit", -376.0, -121.5 + 0.77, 90, 0.23), ("person_mech", -270.4, -124.6, -10, 0.02),
                             ("person_mech_b", -268.6, -124.9, 170, 0.02), ("person_porter", -240, -112, 250, 0.02), ("person_mech_b_l", -317.9, -69.2, 306, 0.02), ("person_marshal", -284.5, -68.5, 100, 0.02), ("person_mech", -339.5, -74.8, 200, 0.02), ("person_shopper", -384, -108, 120, 0.02)):
        cl = (*r.choice(((0.17, 0.085, 0.05), (0.11, 0.055, 0.035), (0.24, 0.13, 0.08), (0.33, 0.20, 0.13))), *r.choice(((0.62, 0.61, 0.56), (0.06, 0.17, 0.33), (0.60, 0.42, 0.08), (0.42, 0.07, 0.05))),
              *r.choice(((0.05, 0.07, 0.12), (0.36, 0.30, 0.20), (0.15, 0.12, 0.08))))
        put(c, nm, *c.rp(a, l), elev + z, head + yaw, cl, A)
    # fence behind the buildings with a gap for the road, and to the sides
    for a in [x for x in range(-510, -170, 20) if not -345 < x < -307]:
        x, y = c.rp(a, -163)
        put(c, "fence", x, y, c.H(x, y) - 0.05, head, None, A)
    for l in (-153, -133, -113):
        for a in (-520, -180):
            x, y = c.rp(a, l)
            put(c, "fence", x, y, c.H(x, y) - 0.05, head + 90, None, A)
    for a, l, yaw in ((-404.5, -92.0, 20), (-250.8, -112.5, -35), (-330.5, -93.0, 75), (-211.5, -93.0, 160)):
        put(c, "ground_gear", *c.rp(a, l), elev + 0.01, head + yaw, None, A)
    for a, l, yaw in ((-332.0, -86.2, 10), (-234.0, -124.5, 60), (-246.6, -121.5, 200), (-386.0, -104.5, 130), (-273.5, -72.5, 30), (-315.5, -84.5, 80)):
        put(c, "cones", *c.rp(a, l), elev + 0.01, head + yaw, None, A)
    dress_airfield(c)
    ground(c.spawn, c.meta, c.tools_out, {"airfield"})


# ------------------------------------------------------------------ village ---
def village(c):
    p = c.plan
    for h in p["houses"]:
        put(c, h["m"], h["x"], h["y"], h["z"], h["yaw"], h["c"], scale=h.get("s", (1, 1, 1)))
    for q in p["props"]:
        s = q["s"]
        put(c, q["m"], q["x"], q["y"], q["z"], q["yaw"], q["c"], "Places/Village", (s, s, s))
    for q in p["people"]:
        s = q["s"]
        put(c, q["m"], q["x"], q["y"], q["z"], q["yaw"], q["c"], "Places/Village", (s, s, s))
    for f in p["fences"]:
        (ax, ay, az), (bx, by, bz) = f["a"], f["b"]
        L, yaw = math.hypot(bx - ax, by - ay), math.degrees(math.atan2(by - ay, bx - ax))
        slope = math.degrees(math.atan2(bz - az, L))
        mx, my, mz = (ax + bx) / 2, (ay + by) / 2, (az + bz) / 2
        if f["m"] == "fence":                                       # model along x, 5 m like the pieces of the plan
            put(c, "fence_yard", mx, my, mz - 0.05, yaw, None, "Places/Village", (L / 5.0, 1, 1), pitch=slope)
        else:                                                       # model along y, 5 m, front +x to the left of a -> b
            put(c, {"wall_garden": "wall_5", "fence_garden": "fence_picket"}[f["m"]], mx, my, mz - 0.03, yaw - 90, f["c"], "Places/Village", (1, L / 5.0, 1), roll=-slope)
    for ax, ay, az, bx, by, bz in p["kerbs"]:
        L, yaw = math.hypot(bx - ax, by - ay), math.degrees(math.atan2(by - ay, bx - ax))
        put(c, "kerb", (ax + bx) / 2, (ay + by) / 2, (az + bz) / 2, yaw - 90, None, "Places/Village", (1, L / 10.0, 1), roll=-math.degrees(math.atan2(bz - az, L)))
    # poles with a lamp and the wires; the lamps shine at night
    lamp_m = c.ctx["emissive_material"](f"{c.mats}/M_B_StreetLamp", (1.0, 0.78, 0.45), 2.5, True)
    lr = random.Random(57)
    # old sodium lamps, newer warm ones, a few paler ones; every eleventh is broken
    lamps = [(kit.street_glow(i, col_, st_), unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255), li_) for i, (col_, st_, rgb, li_) in enumerate((
        ((1.0, 0.55, 0.20), 4.0, (255, 160, 80), 520.0), ((1.0, 0.72, 0.42), 5.0, (255, 192, 125), 680.0), ((1.0, 0.82, 0.60), 4.0, (255, 214, 165), 480.0)))]
    sph = unreal.load_asset("/Engine/BasicShapes/Sphere")
    for k, q in enumerate(p["poles"]):
        put(c, "lamp_post", q["x"], q["y"], q["z"], q["yaw"], None, "Places/Lamps")
        if lr.random() < 0.09:
            continue
        glow_m, colour, power = lamps[lr.choice((0, 0, 0, 1, 1, 1, 1, 2))]
        power *= lr.uniform(0.65, 1.1)
        a = math.radians(q["yaw"])
        x, y, z = q["x"] + math.cos(a) * 1.48, q["y"] + math.sin(a) * 1.48, q["z"] + 5.30
        c.inst(sph, (x * 100, y * 100, z * 100), 0, (0.24, 0.24, 0.12), [(0, lamp_m)], folder="Places/Lamps", collide=False)
        c.inst(sph, (x * 100, y * 100, z * 100), 0, (0.22, 0.22, 0.22), [(0, glow_m)], folder="Places/Lamps", collide=False)
        li = c.spawn(unreal.PointLight, (x * 100, y * 100, z * 100 - 25), (0, 0, 0), f"LampLight_{k}")
        lc = li.point_light_component
        for prop, val in (("intensity", power), ("attenuation_radius", 3000.0), ("source_radius", 40.0), ("light_color", colour), ("cast_shadows", False),
                          ("mobility", unreal.ComponentMobility.MOVABLE)):
            lc.set_editor_property(prop, val)
        li.tags = [unreal.Name("NightLight")]
        li.set_folder_path("Places/Lamps")
    for ax, ay, az, bx, by, bz in p["wires"]:
        L, yaw = math.hypot(bx - ax, by - ay), math.degrees(math.atan2(by - ay, bx - ax))
        put(c, "wire", (ax + bx) / 2, (ay + by) / 2, (az + bz) / 2, yaw - 90, None, "Places/Lamps", (1, L / 10.0, 1), roll=-math.degrees(math.atan2(bz - az, L)))
    plants = {n: unreal.load_asset(f"/Game/Flight/Vegetation/Plants/{n}") for n in
              ("SM_Palm_A", "SM_Palm_B", "SM_Palm_C", "SM_Banana_A", "SM_Banana_B", "SM_Bougainvillea", "SM_Bush_A", "SM_Bush_B", "SM_FlameTree", "SM_RainTree_A", "SM_RainTree_B", "SM_RainTree_C", "SM_Kapok", "SM_Cane", "SM_Agave", "SM_Taro_A", "SM_Taro_C", "SM_Xanadu_A")}
    for n, x, y, z, s in p["trees"]:
        if plants.get(n) and all((x - q["x"]) ** 2 + (y - q["y"]) ** 2 > 64.0 for q in p["poles"]):
            c.inst(plants[n], (x * 100, y * 100, z * 100 + 25), 40.0, (s, s, s), folder="Places/Trees", collide=False)
    # gardens: shrubs at the walls and fences, a fruit tree or palm behind the house
    g = random.Random(31)
    n = 0
    boxes = {h["m"]: c.info[h["m"]]["box"] for h in p["houses"]}
    streets = [q for s in p["streets"] for q in s["pts"]]
    houses = [(h["x"], h["y"], max(c.info[h["m"]]["size"]) / 2) for h in p["houses"]]

    fence_m = [((f["a"][0] * (1 - t) + f["b"][0] * t), (f["a"][1] * (1 - t) + f["b"][1] * t)) for f in p["fences"] for t in (0.2, 0.8)]
    lanes = [q for l in p.get("lanes", ()) for q in l]
    streets += lanes

    def free(x, y, r):
        return all((x - a) ** 2 + (y - b) ** 2 > (r + q * 0.85) ** 2 for a, b, q in houses) and all((x - a) ** 2 + (y - b) ** 2 > 7.0 for a, b in fence_m) and all((x - a) ** 2 + (y - b) ** 2 > (r + 4.6) ** 2 for a, b in streets)
    for h in p["houses"]:
        b, a = boxes[h["m"]], math.radians(h["yaw"])
        at = lambda u, v: (h["x"] + u * math.cos(a) - v * math.sin(a), h["y"] + u * math.sin(a) + v * math.cos(a))      # noqa: E731, B023
        near = [q for q in p["people"] if abs(q["x"] - h["x"]) < 16 and abs(q["y"] - h["y"]) < 16]
        for _ in range(g.randint(2, 5)):                            # low shrubs close to the walls
            side = g.choice((-1, 1))
            u, v = (g.uniform(b[0], b[3]), side * (b[4] + g.uniform(0.7, 1.3))) if g.random() < 0.6 else (b[0] - g.uniform(0.7, 1.4), g.uniform(b[1], b[4]))
            x, y = at(u, v)
            m = plants[g.choice(["SM_Bush_A", "SM_Taro_A", "SM_Taro_C", "SM_Xanadu_A", "SM_Agave", "SM_Bush_B", "SM_Bougainvillea"])]
            if m and all((x - q["x"]) ** 2 + (y - q["y"]) ** 2 > 3.6 for q in near):
                s = g.uniform(0.35, 0.7)
                c.inst(m, (x * 100, y * 100, c.H(x, y) * 100 - 6), g.uniform(0, 360), (s, s, s), folder="Places/Gardens", collide=False)
                n += 1
        for _ in range(g.choice((3, 4, 5, 6))):                    # mango, breadfruit, flame trees, palms and bananas between the houses
            x, y = at(b[0] - g.uniform(2.5, 9), g.uniform(-10, 10)) if g.random() < 0.7 else at(g.uniform(b[0], b[3] + 2), g.choice((-1, 1)) * (b[4] + g.uniform(2.0, 5.0)))
            m = plants[g.choice(["SM_Palm_A", "SM_Palm_C", "SM_Banana_A", "SM_Banana_B", "SM_Banana_A", "SM_Palm_B", "SM_FlameTree", "SM_RainTree_A", "SM_RainTree_B", "SM_RainTree_C", "SM_RainTree_A", "SM_Kapok"])]
            if m and free(x, y, 2.6) and all((x - q["x"]) ** 2 + (y - q["y"]) ** 2 > 90.0 for q in p["poles"]) and all((x - q["x"]) ** 2 + (y - q["y"]) ** 2 > 6.0 for q in near):
                big = "Tree" in m.get_name() or "Kapok" in m.get_name()
                fence_m.append((x, y))
                s = g.uniform(0.42, 0.62) if big else g.uniform(0.80, 1.15)
                c.inst(m, (x * 100, y * 100, c.H(x, y) * 100 - 20), g.uniform(0, 360), (s, s, s), folder="Places/Trees", collide=False)
                n += 1
    for ax, ay, bx, by_ in p.get("hedges", ()):                     # hedges between the lots
        L = math.hypot(bx - ax, by_ - ay)
        kind = plants[g.choice(["SM_Bush_A", "SM_Bush_B", "SM_Bush_A", "SM_Bougainvillea"])]
        by = [q for q in p["people"] if abs(q["x"] - (ax + bx) / 2) < L / 2 + 2 and abs(q["y"] - (ay + by_) / 2) < L / 2 + 2]
        for i in range(int(L / 0.85) + 1):
            x, y = ax + (bx - ax) * i * 0.85 / L + g.gauss(0, 0.08), ay + (by_ - ay) * i * 0.85 / L + g.gauss(0, 0.08)
            if kind and g.random() < 0.94 and all((x - q["x"]) ** 2 + (y - q["y"]) ** 2 > 2.4 for q in by):
                s = g.uniform(0.42, 0.58)
                c.inst(kind, (x * 100, y * 100, c.H(x, y) * 100 - 8), g.uniform(0, 360), (s, s, s * g.uniform(0.8, 1.1)), folder="Places/Gardens", collide=False)
                n += 1
    c.log(f"village: {len(p['houses'])} houses, {len(p['props'])} props, {len(p['people'])} people, {len(p['fences'])} pieces of fence, {len(p['poles'])} lamps, {n} garden plants")
    dressing(c, boxes)
    ground(c.spawn, c.meta, c.tools_out, {"village"})


def small_things():
    M = {k: unreal.load_asset(f"/Game/Flight/Vegetation/Plants/SM_GC_{k}") for k in ("Tuft", "TuftDry", "TuftTall", "Rosette", "Pebbles", "Stones", "Twigs", "SwardDry", "Shells")}      # no Leaves: small they look like puddles
    return {k: m for k, m in M.items() if m}


def weed_mats(M):
    """{kind: material overrides}: the slots with the grass of the meadow get the weed material"""
    o = {}
    for k, m in M.items():
        o[k] = [(i, kit.weed_material("Dry" in str(s.material_slot_name))) for i, s in enumerate(m.static_materials) if "GroundGrass" in str(s.material_slot_name)]
    return o


SMALL = {"Leaves": 0.30, "Twigs": 0.7}                              # the carpet of leaves of the forest is 3 m wide
WALLS = ["Tuft"] * 9 + ["TuftDry"] + ["Rosette"] * 5 + ["Pebbles"] * 3 + ["Stones"] * 2 + ["TuftTall"] * 2 + ["Twigs"]
EDGE = ["Pebbles"] * 6 + ["Stones"] * 3 + ["TuftDry"] + ["Rosette"] * 4 + ["Tuft"] * 3 + ["Twigs"]


AIR_EDGE = [k for k in EDGE if k != "Leaves"]
AIR_WALLS = [k for k in WALLS if k != "Leaves"]


def dress_airfield(c):
    """weeds and gravel along the runway and the apron, at the foot of the halls, in some joints of the slabs"""
    g = random.Random(89)
    M = small_things()
    W = weed_mats(M)
    rw = c.meta["runway"]
    n = 0

    def drop(kind, a, l, s0=0.5, s1=1.0, folder="Places/Dressing"):
        nonlocal n
        if kind in M:
            x, y = c.rp(a, l)
            s = g.uniform(s0, s1) * SMALL.get(kind, 1.0)
            c.inst(M[kind], (x * 100, y * 100, c.H(x, y) * 100 - 1.0), g.uniform(0, 360), (s, s, s), W[kind], folder=folder, collide=False)
            n += 1
    a = -rw["length"] / 2
    while a < rw["length"] / 2:
        for sd in (-1, 1):
            if sd < 0 and -320 < a < -280:                          # the taxiway
                continue
            thick = 0.5 + 0.5 * math.sin(a * 0.21 + sd * 1.7) * math.sin(a * 0.057 + 2.0)      # in groups, bare stretches between them
            for _ in range(int(2 + thick * 9)):                      # turf closes towards the meadow, ragged at the asphalt
                drop(g.choice(("Tuft", "Tuft", "Tuft", "Tuft", "TuftDry")), a + g.uniform(-0.5, 0.5), sd * (15.6 + abs(g.gauss(0, 1.0)) + 4.5 * g.random() ** 1.5), 0.55, 1.15)
            for _ in range(int(thick * thick * 7 + g.random() * 0.8)):
                drop(g.choice(AIR_EDGE + ["TuftDry", "Tuft", "Tuft"]), a + g.uniform(-0.5, 0.5), sd * (15.3 + abs(g.gauss(0, 0.8))), 0.5, 1.25)
        a += 0.9
    for sd in (-1, 1):                                              # turf with volume into the middle distance: clumps that stand closer together the nearer to the asphalt
        for _ in range(7500):
            a, o = g.uniform(-rw["length"] / 2 - 4, rw["length"] / 2 + 4), 26.0 * g.random() ** 1.7
            if sd < 0 and (-322 < a < -278 or o > 22 and -458 < a < -203):
                continue
            if math.sin(a * 0.083 + sd + o * 0.10) * math.sin(a * 0.031 + o * 0.23 + 1.3) + g.uniform(-0.5, 0.5) < -0.25:
                continue
            drop(g.choice(("Tuft", "Tuft", "Tuft", "TuftDry", "TuftTall")), a, sd * (15.1 + o), 0.9, 1.7, "Places/Verge")
        for _ in range(700):                                        # some that lean over the edge of the pavement
            a = g.uniform(-rw["length"] / 2, rw["length"] / 2)
            if not (sd < 0 and -322 < a < -278) and math.sin(a * 0.17 + sd * 2.0) * math.sin(a * 0.047) > -0.1:
                drop(g.choice(("Tuft", "TuftDry", "Tuft", "Rosette")), a, sd * (14.86 + 0.25 * g.random()), 0.45, 0.95)
    for a in range(-456, -204):                                     # apron: the long sides and both ends
        for l in (-106.4, -41.6):
            hall = l < -100 and (-279 < a < -245 or -231 < a < -213 or -343 < a < -309)
            if not hall and not (l > -50 and -320 < a < -280):
                for _ in range(int((0.5 + 0.5 * math.sin(a * 0.33 + l) * math.sin(a * 0.09)) ** 2 * 7 + g.random() * 0.7)):
                    drop(g.choice(AIR_WALLS + ["Tuft", "TuftTall"]), a + g.random(), l - 0.15 + math.copysign(abs(g.gauss(0, 0.45)), l + 74), 0.5, 1.25)
    for _ in range(2600):                                           # grass in the joints of the slabs (every 5 m), in stretches
        u, v = g.uniform(-455, -205), g.uniform(-105, -42)
        if g.random() < 0.5:
            u = round(u / 5) * 5 + g.gauss(0, 0.03)
        else:
            v = round(v / 5) * 5 + g.gauss(0, 0.03)
        if math.sin(u * 0.13 + 1.1) * math.sin(v * 0.21 + u * 0.031) > 0.25 and not (abs(u + 262) < 5 or abs(u + 300) < 6 or abs(v + 58) < 3):
            drop(g.choice(("Tuft", "Tuft", "TuftDry", "Rosette")), u, v, 0.22, 0.55)
    for l in range(-106, -42):
        for a in (-456.4, -203.6):
            for _ in range(int((0.5 + 0.5 * math.sin(l * 0.4 + a)) ** 2 * 6)):
                drop(g.choice(AIR_WALLS + ["Tuft", "TuftTall"]), a + math.copysign(abs(g.gauss(0, 0.45)), a + 330), l + g.random(), 0.5, 1.25)
    for nm, a0, l0, _ in AIRFIELD:                                  # front of a hall = towards the runway (+lat); its left side = +along
        b = c.info[nm]["box"] if hasattr(c, "info") else (-6, -6, 0, 6, 6, 5)
        for _ in range(int((b[3] - b[0] + b[4] - b[1]) * 2.4)):
            if g.random() < 0.45:
                drop(g.choice(AIR_WALLS), a0 + g.uniform(b[1], b[4]), l0 + b[0] + 0.3 - abs(g.gauss(0, 0.3)))
            else:
                s = g.choice((-1, 1))
                drop(g.choice(AIR_WALLS), a0 + (b[4] - 0.35 + abs(g.gauss(0, 0.3)) if s > 0 else b[1] + 0.35 - abs(g.gauss(0, 0.3))), l0 + g.uniform(b[0], b[3] - 1))
    bush = [m for m in (unreal.load_asset(f"/Game/Flight/Vegetation/Plants/SM_Bush_{q}") for q in "AB") if m]
    if bush:                                                        # nobody mows at the fence: shrubs in clumps, open stretches between them
        spots = []
        a = -512.0
        while a < -182:
            spots += [(a + g.gauss(0, 3.2), -165.5 - abs(g.gauss(0, 1.6))) for _ in range(g.randint(3, 9))]
            a += g.uniform(13, 38)
        for e, sd in ((-522.0, -1), (-178.0, 1)):
            for _ in range(3):
                l = g.uniform(-160, -108)
                spots += [(e + sd * abs(g.gauss(0.8, 1.4)), l + g.gauss(0, 2.6)) for _k in range(g.randint(3, 7))]
        far_ = []
        for _ in range(400):                                        # thickets on the land round the field, open meadow between them; along the ditches as well
            if len(far_) >= 38:
                break
            u, v = (g.uniform(-600, -60), g.uniform(-395, -182)) if g.random() < 0.62 else (g.uniform(-600, -60), g.uniform(47, 125)) if g.random() < 0.7 else (g.uniform(-172, -60), g.uniform(-160, -50))
            if any(math.hypot(u - p_, v - q_) < 34 for p_, q_ in far_):
                continue
            far_.append((u, v))
            w_, e_ = g.uniform(3.0, 8.5), g.uniform(0.4, 0.9)
            t_ = g.uniform(0, math.pi)
            for _k in range(int(4 + w_ * g.uniform(1.3, 2.6))):
                p_, q_ = g.gauss(0, w_ * 0.5), g.gauss(0, w_ * 0.5 * e_)
                spots.append((u + p_ * math.cos(t_) - q_ * math.sin(t_), v + p_ * math.sin(t_) + q_ * math.cos(t_)))
        road_ = [((x_ - rw["center"][0]) * math.cos(math.radians(rw["heading_deg"])) + (y_ - rw["center"][1]) * math.sin(math.radians(rw["heading_deg"])),
                  -(x_ - rw["center"][0]) * math.sin(math.radians(rw["heading_deg"])) + (y_ - rw["center"][1]) * math.cos(math.radians(rw["heading_deg"]))) for x_, y_ in c.plan["access_road"]]
        road_ = [(p0_[0] + (p1_[0] - p0_[0]) * t_ / 6, p0_[1] + (p1_[1] - p0_[1]) * t_ / 6) for p0_, p1_ in zip(road_[:-1], road_[1:]) for t_ in range(6)]
        for u, v in spots:
            if all(math.hypot(u - p_, v - q_) > 7.5 for p_, q_ in road_) and c.H(*c.rp(u, v)) > 1.0:
                s = g.uniform(0.35, 0.95)
                x, y = c.rp(u, v)
                c.inst(g.choice(bush), (x * 100, y * 100, c.H(x, y) * 100 - 6.0), g.uniform(0, 360), (s, s, s * g.uniform(0.8, 1.1)), folder="Places/Trees", collide=False)
    for _ in range(70):                                             # weeds along some joints near the edges (slabs of 5 m), never a single one
        a, l = 5 * g.randint(-91, -41), g.choice((g.uniform(-106, -98), g.uniform(-52, -42)))
        if g.random() < 0.5:
            a, l = g.choice((g.uniform(-455, -440), g.uniform(-222, -205))), 5 * g.randint(-21, -9)
        for _ in range(g.randint(5, 12)):
            drop(g.choice(("Rosette", "TuftDry", "Rosette", "Pebbles")), a + g.gauss(0, 0.35), l + g.gauss(0, 0.05), 0.3, 0.6)
    c.log(f"dressing of the airfield: {n}")


def dressing(c, boxes):
    """what gathers where nobody walks: weeds, stones, leaves and twigs at the foot of walls, fences and posts and along the streets.
    Small instances without shadow and collision that are gone after 50 m (places.py, folder Places/Dressing)."""
    g = random.Random(83)
    M = small_things()
    W = weed_mats(M)
    cells = {}
    P = c.plan
    ways = [(q, s["half"]) for s in P["streets"] for q in dense(s["pts"], 1.5)] + [(q, 0.7) for l in P.get("lanes", ()) for q in dense(l, 1.0)]
    for q, h in ways:
        cells.setdefault((int(q[0] // 8), int(q[1] // 8)), []).append((*q, h))
    px, py, pr = P["plaza"]
    n = 0

    def way(x, y):                                                  # how far outside of the nearest street or lane
        i, j = int(x // 8), int(y // 8)
        return min((math.hypot(x - a, y - b) - h for u in (-1, 0, 1) for v in (-1, 0, 1) for a, b, h in cells.get((i + u, j + v), ())), default=9.0)

    def drop(kind, x, y, s0=0.55, s1=1.05, off=0.12):
        nonlocal n
        z = c.H(x, y)
        if kind not in M or z < getattr(c, "dry", 0.6) or way(x, y) < off or (off > 0 and math.hypot(x - px, y - py) < pr - 1.5):
            return
        s = g.uniform(s0, s1) * SMALL.get(kind, 1.0)
        c.inst(M[kind], (x * 100, y * 100, z * 100 - 1.0), g.uniform(0, 360), (s, s, s * g.uniform(0.8, 1.15)), W[kind], folder="Places/Dressing", collide=False)
        n += 1
    heaps = 0

    def heap(x, y, yaw, s):
        nonlocal heaps
        if c.H(x, y) > getattr(c, "dry", 0.6) and way(x, y) > 0.0:
            put(c, "drift", x, y, c.H(x, y) - 0.025, yaw, None, "Places/Dressing2", (s * g.uniform(0.8, 1.3), s, s * g.uniform(0.6, 1.2)))
            heaps += 1
    for h in P["houses"]:
        b, a = boxes[h["m"]], math.radians(h["yaw"])
        co, si = math.cos(a), math.sin(a)
        q_ = c.info[h["m"]].get("foot")
        x0, x1, y0, y1 = (q_[0], q_[2], -q_[3], -q_[1]) if q_ else (b[0] + 0.35, b[3] - 0.25, -b[4] + 0.35, -b[1] - 0.35)      # foot of the walls
        ph = g.uniform(0, 9)
        slab = h["m"] in ("shop", "hotel", "gas_station", "market", "beach_bar", "distillery")      # a step or a paved forecourt at the front: nothing grows out of it
        for (ax, ay), (bx, by), front in (((x0, y0), (x1, y0), 0), ((x1, y0), (x1, y1), 1), ((x1, y1), (x0, y1), 0), ((x0, y1), (x0, y0), 0)):
            L = math.hypot(bx - ax, by - ay)
            nx, ny = (by - ay) / L, -(bx - ax) / L
            if front and slab:
                continue
            t = 0.2
            for _ in range(int(L / 3.2 + g.random())):              # thick clumps of weeds, highest in the middle
                m_, big_ = g.uniform(0.3, L - 0.3), g.uniform(0.7, 1.25)
                for _k in range(g.randint(5, 9)):
                    d_ = g.gauss(0, 0.30)
                    u, v = ax + (bx - ax) * (m_ + d_) / L + nx * abs(g.gauss(0.05, 0.12)), ay + (by - ay) * (m_ + d_) / L + ny * abs(g.gauss(0.05, 0.12))
                    if not (front and abs(v) < 1.3):
                        k_ = big_ * max(0.35, 1.25 - abs(d_) * 1.6)
                        drop(g.choice(("Tuft", "Tuft", "TuftTall", "TuftDry", "Rosette")), h["x"] + u * co - v * si, h["y"] + u * si + v * co, k_ * 0.85, k_ * 1.1)
            while t < L:
                u, v = ax + (bx - ax) * t / L, ay + (by - ay) * t / L
                if 0.5 + 0.5 * math.sin(t * 1.3 + ph) + g.uniform(-0.2, 0.2) > 0.42 and not (front and abs(v) < 1.3):
                    o = abs(g.gauss(0.0, 0.13)) + 0.02
                    u, v = u + nx * o, v + ny * o
                    drop(g.choice(WALLS), h["x"] + u * co - v * si, h["y"] + u * si + v * co, 0.35, 0.95)
                t += g.uniform(0.13, 0.38)
            t = g.uniform(0.6, 1.4)
            while t < L - 0.5:                                      # sand and earth washed against the wall
                u, v = ax + (bx - ax) * t / L - nx * 0.02, ay + (by - ay) * t / L - ny * 0.02
                room = min(t, L - t) / 1.3                              # never round the corner
                if not front and room > 0.45 and g.random() < 0.62:                  # the steps in front stand out from the wall
                    heap(h["x"] + u * co - v * si, h["y"] + u * si + v * co, h["yaw"] + math.degrees(math.atan2(ny, nx)), min(room, g.uniform(0.9, 1.7)))
                t += g.uniform(0.9, 1.7)
        for _ in range(3):                                          # and scattered over the yard
            u, v = g.uniform(b[0] - 6, b[3] + 3), g.uniform(-b[4] - 4, -b[1] + 4)
            if not (x0 < u < x1 and y0 < v < y1):
                drop(g.choice(["SwardDry", "Rosette", "Leaves", "Leaves", "Pebbles", "TuftDry", "Twigs", "Stones"]), h["x"] + u * co - v * si, h["y"] + u * si + v * co, 0.6, 1.1)
    for f in P["fences"]:
        (ax, ay, _), (bx, by, _) = f["a"], f["b"]
        L = max(0.1, math.hypot(bx - ax, by - ay))
        t = g.uniform(0, 0.6)
        while t < L:
            o = g.gauss(0.0, 0.16) + (0.18 if f["m"] == "wall_garden" else 0.0) * g.choice((-1, 1))
            drop(g.choice(WALLS), ax + (bx - ax) * t / L - (by - ay) / L * o, ay + (by - ay) * t / L + (bx - ax) / L * o, off=0.05)
            t += g.uniform(0.12, 0.36)
        for sd in (-1, 1):
            if g.random() < (0.65 if f["m"] == "wall_garden" else 0.35):
                t = g.uniform(0.25, 0.75)
                heap(ax + (bx - ax) * t, ay + (by - ay) * t, math.degrees(math.atan2(bx - ax, -(by - ay))) + (0 if sd > 0 else 180), g.uniform(0.6, 1.1) if f["m"] == "wall_garden" else g.uniform(0.45, 0.8))
    for q in P["poles"]:
        for _ in range(4):
            a = g.uniform(0, 6.28)
            drop(g.choice(WALLS), q["x"] + math.cos(a) * 0.22, q["y"] + math.sin(a) * 0.22, off=0.0)
        heap(q["x"], q["y"], g.uniform(0, 360), 0.6)
    for s in P["streets"]:
        pts = dense(s["pts"], 1.0)
        for i_, ((ax, ay), (bx, by)) in enumerate(zip(pts[:-1], pts[1:])):
            L = max(0.05, math.hypot(bx - ax, by - ay))
            for sd in (-1, 1):
                for _ in range(int((0.5 + 0.5 * math.sin(i_ * 0.55 + sd * 1.9) * math.sin(i_ * 0.13 + sd)) ** 2 * 7 + g.random() * 0.6)):      # in bands with bare earth between them
                    o = s["half"] + 0.15 + abs(g.gauss(0, 0.45))
                    drop(g.choice(EDGE), ax - (by - ay) / L * o * sd, ay + (bx - ax) / L * o * sd, 0.45, 0.95, 0.05)
    for name, x, y, z, s in P["trees"]:                             # leaves under the trees of the plaza
        for _ in range(14):
            a, r = g.uniform(0, 6.28), g.uniform(2.4, 6.5)
            drop(g.choice(("Leaves", "Leaves", "Twigs")), x + math.cos(a) * r, y + math.sin(a) * r, 0.5, 1.0, -9)
    for _ in range(170):                                            # weeds and sand between the slabs, more at the rim
        a, r = g.uniform(0, 6.28), pr * g.random() ** 0.35
        drop(g.choice(("Rosette", "Pebbles", "TuftDry", "Leaves", "Rosette")), px + math.cos(a) * r, py + math.sin(a) * r, 0.35, 0.75, -9)
    c.log(f"dressing: {n} small plants, stones and leaves, {heaps} drifts at walls and posts")


def dense(pts, step):
    out = []
    for a, b in zip(pts[:-1], pts[1:]):
        k = max(1, int(math.dist(a, b) / step))
        out += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(k)]
    return out + [tuple(pts[-1])]


def farmland(c, veg, keep):
    """rows of plants on the plots of the plan"""
    r = random.Random(4711)
    n = 0
    M = small_things()
    W = weed_mats(M)
    spec = {"banana": (3.6, 3.2, ("SM_Banana_A", "SM_Banana_B"), (0.8, 1.15), 0.2), "cane": (2.1, 1.75, ("SM_Cane",), (0.95, 1.3), 0.1),
            "garden": (2.1, 1.7, ("SM_Taro_A", "SM_Bush_A", "SM_Taro_C"), (0.32, 0.5), 0.05), "coco": (8.5, 8.5, ("SM_Palm_A", "SM_Palm_B"), (0.8, 1.1), 0.3)}
    for f in c.plan["fields"]:
        co, si = math.cos(math.radians(f["yaw"])), math.sin(math.radians(f["yaw"]))
        keep.append(((f["x"], f["y"]), (f["sx"] / 2 + 2, f["sy"] / 2 + 2, f["yaw"])))
        Q = [(u * f["sx"] / 2, v * f["sy"] / 2) for u, v in f.get("q", ((-1, -1), (1, -1), (1, 1), (-1, 1)))]
        E_ = list(zip(Q, Q[1:] + Q[:1]))
        if f["crop"] not in ("grass", "coco"):                      # weeds along the margins, thick here and thin there
            for (ax, ay), (bx, by) in E_:
                L, t, ph = math.hypot(bx - ax, by - ay), 0.0, r.uniform(0, 9)
                while t < L:
                    if (0.5 + 0.5 * math.sin(t * 0.7 + ph) * math.sin(t * 0.23 + ph)) ** 2 + r.uniform(-0.15, 0.15) > 0.22:
                        k_, o = r.choice(("Tuft", "TuftTall", "TuftTall", "TuftDry", "Rosette", "Tuft")), r.gauss(-0.1, 0.45)
                        u, v = ax + (bx - ax) * t / L - (by - ay) / L * o, ay + (by - ay) * t / L + (bx - ax) / L * o
                        x, y, s = f["x"] + u * co - v * si, f["y"] + u * si + v * co, r.uniform(0.7, 1.35)
                        if k_ in M:
                            c.inst(M[k_], (x * 100, y * 100, c.H(x, y) * 100 - 1.0), r.uniform(0, 360), (s, s, s), W[k_], folder="Places/Dressing", collide=False)
                    t += r.uniform(0.25, 0.75)
        if f["crop"] not in spec:
            continue
        inside = lambda u, v: all((bx - ax) * (v - ay) - (by - ay) * (u - ax) > 0.5 * math.hypot(bx - ax, by - ay) for (ax, ay), (bx, by) in E_)      # noqa: E731, B023
        p0, p1 = r.uniform(0, 9), r.uniform(0, 9)
        lush = lambda u, v: 0.5 + 0.5 * math.sin(u * 0.19 + p0 + 1.3 * math.sin(v * 0.11 + p1)) * math.sin(v * 0.23 + p1)      # noqa: E731, B023  where the soil is good
        rows, step, names, (s0, s1), sink = spec[f["crop"]]
        one = r.choice([q for q in names if veg.get(q)] or [None])
        ms = [veg[one]] if f["crop"] == "garden" and one else [veg[q] for q in names if veg.get(q)]
        if not ms:
            continue
        b = -f["sy"] / 2 + 0.9
        while b < f["sy"] / 2 - 0.6:
            a = -f["sx"] / 2 + 1.2 + r.uniform(0, step * 0.4)
            while a < f["sx"] / 2 - 0.8:
                good = lush(a, b) if f["crop"] != "coco" else 0.8
                if inside(a, b) and r.random() < min(0.95, 0.42 + 1.5 * good):
                    j = 1.4 if f["crop"] == "coco" else 0.16
                    u, v = a + r.uniform(-j, j), b + r.uniform(-j, j)
                    x, y = f["x"] + u * co - v * si, f["y"] + u * si + v * co
                    s = r.uniform(s0, s1) * (0.72 + 0.36 * good)
                    c.inst(r.choice(ms), (x * 100, y * 100, (c.H(x, y) - sink) * 100), r.uniform(0, 360), (s, s, s), folder="Places/Fields", collide=f["crop"] == "coco")
                    n += 1
                a += step
            b += rows
    c.log(f"farmland: {len(c.plan['fields'])} plots, {n} plants")


# ------------------------------------------------------------------ harbour ---
def harbour(c, x, y, to_bay):
    """pier from the waterline at (x, y) out into the bay, boats at it, at anchor and on the beach"""
    r = random.Random(4713)
    dx, dy = math.cos(to_bay), math.sin(to_bay)
    yaw = math.degrees(to_bay)
    at = lambda a, b: (x + dx * a - dy * b, y + dy * a + dx * b)      # noqa: E731  (a out to sea, b to the right)
    for k in range(8):
        put(c, "pier", *at(k * 10 - 4, 0), 0.0, yaw + 180 * (k % 2), None, "Places/Harbour")
    put(c, "pier_head", *at(71, 0), 0.0, yaw, None, "Places/Harbour")
    for a, b, nm, s in ((14, 1.05, "crate_stack", 0.8), (15.4, 1.1, "net_heap", 0.55), (29, -1.05, "net_heap", 0.6), (40, 1.0, "crate_stack", 0.7), (41.6, 1.1, "bin_barrel", 0.9), (42.4, 0.95, "bin_barrel", 0.9),
                        (52, -1.0, "net_heap", 0.6), (62, 1.05, "crate_stack", 0.75), (72.5, 2.2, "net_heap", 0.8), (75.0, -2.3, "crate_stack", 0.9), (74.2, -2.4, "bin_barrel", 1.0)):      # cargo and nets waiting for a boat
        put(c, nm, *at(a, b), 1.41, yaw + r.uniform(0, 360), None, "Places/Harbour", (s, s, s))
    boat = lambda: (*r.choice(HULLS), 0.5, 0.5, 0.5, *r.choice(BANDS))      # noqa: E731
    taken = []
    for nm, a, b, w in (("boat_fishing", 21, 2.9, 4), ("boat_yacht", 46, -3.6, 180), ("boat_fishing", 57, 2.95, 183), ("boat_dinghy", 31, -2.5, -5), ("boat_fishing", 36, 2.9, -3), ("boat_dinghy", 66, -2.5, 176)):
        col = (0.66, 0.66, 0.62, 0.5, 0.5, 0.5, 0.05, 0.12, 0.28) if nm == "boat_yacht" else boat()
        put(c, nm, *at(a, b), 0.0, yaw + w, col, "Places/Harbour")
    nb = 0
    for _ in range(300):
        a, d = to_bay + r.uniform(-1.0, 1.0), r.uniform(100, 480)
        bx, by = x + math.cos(a) * d, y + math.sin(a) * d
        if c.H(bx, by) > -1.6 or any(math.hypot(bx - u, by - v) < 26 for u, v in taken):
            continue
        nm = r.choice(["boat_yacht", "boat_fishing", "boat_yacht", "boat_dinghy"])
        put(c, nm, bx, by, 0.0, 75 + r.uniform(-18, 18), (0.66, 0.66, 0.62, 0.5, 0.5, 0.5, *r.choice(BANDS[1:])) if nm == "boat_yacht" else boat(), "Places/Harbour")
        taken.append((bx, by))
        nb += 1
        if nb >= 11:
            break
    people = 0

    seen = [(q_["m"][:-2] if q_["m"][-2:] in ("_l", "_r", "_p", "_t") else q_["m"], q_["x"], q_["y"]) for q_ in c.plan["people"]]

    def person(nm, px, py, pz, w):
        nonlocal people
        kind_ = lambda m_: m_[:-2] if m_[-2:] in ("_l", "_r", "_p", "_t") else m_      # noqa: E731
        free = lambda m_: all(math.dist((px, py), q_[1:]) > 40 for q_ in seen if q_[0] == m_)      # noqa: E731
        if not free(nm):                                             # the same clothes only once within 40 m
            others = [m_ for m_ in (("person_walk", "person_carry", "person_carry_b", "person_porter") if nm in ("person_walk", "person_carry", "person_child") else ("person_stand", "person_stand_b", "person_woman", "person_woman_b", "person_shopper_b", "person_shopper")) if free(m_)]
            if not others or nm == "person_sweep":
                return
            nm = r.choice(others)
        seen.append((kind_(nm), px, py))
        skin, shirt, pants = r.choice(((0.17, 0.085, 0.05), (0.11, 0.055, 0.035), (0.24, 0.13, 0.08))), r.choice(((0.62, 0.61, 0.56), (0.42, 0.07, 0.05), (0.06, 0.17, 0.33), (0.60, 0.42, 0.08))), r.choice(((0.05, 0.07, 0.12), (0.36, 0.30, 0.20), (0.15, 0.12, 0.08)))
        put(c, nm, px, py, pz, w, (*skin, *shirt, *pants), "Places/Harbour")
        people += 1
    for k in range(1, 6):                                            # anglers and strollers on the pier
        s = 1 if k % 2 else -1
        person(r.choice(["person_stand", "person_walk"]) if k < 5 else "person_stand", *at(k * 13 - 4, s * 0.9), 1.41, yaw + (90 * s if k % 3 else 180))
    # fishing boats pulled up on the sand, bow inland, resting on the keel and leaning to one side
    beached = []
    spots = []
    for b0, n_b in ((13, 3), (-15, 4), (47, 2), (-62, 3), (96, 3), (-118, 2)):       # in groups, as the crews work together
        q = b0
        for _ in range(n_b):
            spots.append((q, b0))
            q += (1 if b0 > 0 else -1) * r.uniform(3.6, 6.2)
    for b, b0 in spots:
        a = -6.0 + r.uniform(-1.5, 1.5)
        for _ in range(120):
            if 0.35 < c.H(*at(a, b)) < 0.95:
                break
            a += 0.5 if c.H(*at(a, b)) >= 0.95 else -0.5
        bx, by = at(a, b)
        if not 0.35 < c.H(bx, by) < 0.95:
            continue
        nm, w, roll = r.choice(["boat_fishing", "boat_fishing", "boat_dinghy"]), yaw + 180 + r.uniform(-25, 25), r.choice((-1, 1)) * r.uniform(6, 13)
        cw, sw = math.cos(math.radians(w)), math.sin(math.radians(w))
        L = 3.0 if nm == "boat_fishing" else 1.5
        zb, zs = c.H(bx + cw * L, by + sw * L), c.H(bx - cw * L, by - sw * L)
        put(c, nm, bx, by, (zb + zs) / 2 + (0.22 if nm == "boat_fishing" else 0.11), w, boat(), "Places/Harbour", pitch=math.degrees(math.atan2(zb - zs, 2 * L)), roll=roll)
        for _n in range(r.choice((1, 1, 2, 3))):                       # nets, baskets and crates beside the boat
            gx, gy = bx + sw * 2.3 - cw * r.uniform(-1.5, 1.5), by - cw * 2.3 - sw * r.uniform(-1.5, 1.5)
            put(c, r.choice(("net_heap", "net_heap", "crate_stack")), gx, gy, c.H(gx, gy) - 0.02, r.uniform(0, 360), None, "Places/Harbour")
        beached.append([round(bx, 1), round(by, 1), round(w, 0)])
        if r.random() < 0.5:
            px, py = bx - sw * 2.2, by + cw * 2.2
            person("person_stand", px, py, c.H(px, py) - 0.02, w - 90 + r.uniform(-30, 30))
    for _ in range(9):                                               # strollers along the water
        b, a = r.choice((1, -1)) * r.uniform(25, 240), -4.0
        for _ in range(80):
            if 0.3 < c.H(*at(a, b)) < 1.5:
                break
            a += 1.0 if c.H(*at(a, b)) >= 1.5 else -1.0
        if 0.3 < c.H(*at(a, b)) < 1.5:
            person(r.choice(["person_walk", "person_carry", "person_child"]), *at(a, b), c.H(*at(a, b)) - 0.02, yaw + r.choice((90, -90)))
    # beach bar on the sand beside the pier
    hs = [(h["x"], h["y"]) for h in c.plan["houses"]]
    for k in range(80):
        b, a = (24 + k // 2 * 3) * (1 if k % 2 else -1), -12.0
        for _ in range(60):
            if c.H(*at(a, b)) > 1.25:
                break
            a -= 1.0
        q = at(a, b)
        z = [c.H(q[0] + u, q[1] + v) for u in (-4, 0, 4) for v in (-4, 0, 4)]
        if max(z) - min(z) < 1.2 and min(z) > 0.8 and all(math.hypot(q[0] - u, q[1] - v) > 13 for u, v in hs) and all(math.hypot(q[0] - u, q[1] - v) > 11 for u, v, _ in beached):
            put(c, "beach_bar", *q, sum(z) / 9 + 0.05, yaw, (0.10, 0.30, 0.30, 0.3, 0.1, 0.05, 0.5, 0.35, 0.06), "Places/Harbour")
            for m in range(3):
                e = r.uniform(-0.6, 0.6)
                px, py = q[0] + dx * (6.5 + m) - dy * e * 6, q[1] + dy * (6.5 + m) + dx * e * 6
                guest = r.choice(["person_stand", "person_woman"])
                person("person_sweep" if m == 0 else guest, px, py, c.H(px, py) - 0.02, r.uniform(0, 360))
            break
    json.dump(beached, open(os.path.join(c.tools_out, "beached_boats.json"), "w"))
    c.log(f"harbour: pier at ({x:.0f}, {y:.0f}), {nb} boats at anchor, {len(beached)} on the beach, {people} people")
