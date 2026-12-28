"""Airport, village and harbour placement for build_level.py (buildings from Tools/build_buildings.py).

build(ctx) gets the helpers of build_level.py in a dict (spawn, simple_material, import_fbx_folder,
log, mats folder, meta) and returns keep-out boxes for the vegetation scatter.
Deterministic (fixed seed): the same island always gets the same village.
"""
import array
import json
import math
import os
import random

import unreal

import landmarks

WALL_COLORS = [(0.93, 0.62, 0.62), (0.98, 0.86, 0.45), (0.45, 0.78, 0.75), (0.95, 0.95, 0.92), (0.66, 0.85, 0.45),
               (0.75, 0.66, 0.88), (0.98, 0.72, 0.45), (0.55, 0.70, 0.92), (0.92, 0.80, 0.68), (0.85, 0.45, 0.42)]
ROOF_COLORS = [(0.55, 0.13, 0.08), (0.20, 0.42, 0.28), (0.18, 0.32, 0.55), (0.42, 0.42, 0.42), (0.62, 0.30, 0.15), (0.75, 0.75, 0.72)]
SHUTTER_COLORS = [(0.10, 0.45, 0.30), (0.12, 0.35, 0.62), (0.92, 0.92, 0.9), (0.05, 0.55, 0.55), (0.55, 0.12, 0.1), (0.3, 0.2, 0.12)]
HULL_COLORS = [(0.55, 0.16, 0.12), (0.12, 0.28, 0.42), (0.62, 0.50, 0.18), (0.14, 0.34, 0.24), (0.72, 0.72, 0.68)]   # weathered paint (graphics R24: toy colours)
SIGN_COLORS = [(0.8, 0.1, 0.08), (0.95, 0.75, 0.1), (0.1, 0.35, 0.75), (0.1, 0.55, 0.3)]
SKIN_COLORS = [(0.36, 0.22, 0.14), (0.25, 0.15, 0.09), (0.55, 0.38, 0.26), (0.45, 0.3, 0.2), (0.7, 0.52, 0.4)]
SHIRT_COLORS = [(0.95, 0.95, 0.92), (0.85, 0.15, 0.12), (0.1, 0.4, 0.75), (0.98, 0.8, 0.2), (0.2, 0.6, 0.35), (0.95, 0.5, 0.65),
                (0.45, 0.75, 0.9), (0.9, 0.55, 0.15)]
PANTS_COLORS = [(0.12, 0.15, 0.25), (0.75, 0.68, 0.52), (0.2, 0.2, 0.2), (0.35, 0.3, 0.22), (0.9, 0.9, 0.88)]
FEATHER_COLORS = [(0.92, 0.9, 0.85), (0.55, 0.3, 0.12), (0.25, 0.15, 0.08), (0.75, 0.45, 0.2)]
CLOTH_COLORS = [(0.95, 0.95, 0.93), (0.9, 0.9, 0.8), (0.55, 0.75, 0.95), (0.95, 0.7, 0.75), (0.95, 0.85, 0.4)]

FIXED = {
    "M_Trim": ((0.92, 0.92, 0.88), 0.6), "M_WindowGlass": ((0.04, 0.06, 0.08), 0.08), "M_Concrete": ((0.55, 0.54, 0.5), 0.85),
    "M_Wood": ((0.42, 0.29, 0.17), 0.8), "M_WoodDark": ((0.22, 0.15, 0.09), 0.85), "M_Thatch": ((0.58, 0.47, 0.27), 0.95),
    "M_Net": ((0.25, 0.3, 0.32), 0.9), "M_Stone": ((0.62, 0.58, 0.5), 0.9), "M_ChurchWall": ((0.95, 0.94, 0.9), 0.7),
    "M_RoofRed": ((0.55, 0.14, 0.08), 0.6), "M_Metal": ((0.6, 0.6, 0.62), 0.4), "M_MetalRoof": ((0.55, 0.56, 0.57), 0.45),
    "M_MetalWall": ((0.72, 0.73, 0.72), 0.5), "M_Brick": ((0.5, 0.22, 0.14), 0.9), "M_Fruit": ((0.9, 0.55, 0.1), 0.7),
    "M_FruitGreen": ((0.35, 0.6, 0.15), 0.7), "M_Flag": ((0.1, 0.3, 0.75), 0.7), "M_Pump": ((0.85, 0.15, 0.1), 0.4),
    "M_TowerGlass": ((0.05, 0.1, 0.12), 0.05), "M_HangarDoor": ((0.62, 0.64, 0.66), 0.45), "M_SockOrange": ((0.95, 0.35, 0.05), 0.7),
    "M_SockWhite": ((0.95, 0.95, 0.95), 0.7), "M_TruckCab": ((0.85, 0.85, 0.82), 0.4), "M_Tank": ((0.8, 0.8, 0.8), 0.3),
    "M_Tire": ((0.03, 0.03, 0.03), 0.85), "M_LightRed": ((0.75, 0.08, 0.06), 0.5), "M_HullWhite": ((0.92, 0.92, 0.9), 0.3),
    "M_Deck": ((0.5, 0.38, 0.24), 0.8), "M_SailCover": ((0.1, 0.25, 0.5), 0.8), "M_HotelWall": ((0.98, 0.9, 0.75), 0.7),
    "M_Door": ((0.3, 0.18, 0.1), 0.7), "M_Hair": ((0.05, 0.04, 0.03), 0.8),
}
EMISSIVE = {"M_LampRed": (1.0, 0.05, 0.02), "M_LampWhite": (1.0, 0.95, 0.85)}
# surface kind per slot (graphics G8): (roughness, kind[, metallic])
KIND = {"M_Wall": (0.85, "plaster"), "M_HotelWall": (0.85, "plaster"), "M_ChurchWall": (0.8, "plaster"), "M_Stone": (0.9, "plaster"),
        "M_Roof": (0.5, "corrugated", 0.3), "M_RoofRed": (0.55, "corrugated", 0.2), "M_MetalRoof": (0.45, "corrugated", 0.5),
        "M_MetalWall": (0.5, "corrugated", 0.4), "M_HangarDoor": (0.5, "corrugated", 0.4),
        "M_Wood": (0.8, "planks"), "M_WoodDark": (0.85, "planks"), "M_Shutter": (0.7, "planks"), "M_Door": (0.7, "planks"), "M_Deck": (0.8, "planks")}
VARIANTS = {"M_Wall": WALL_COLORS, "M_Roof": ROOF_COLORS, "M_Shutter": SHUTTER_COLORS, "M_Hull": HULL_COLORS, "M_Sign": SIGN_COLORS,
            "M_Awning": SIGN_COLORS, "M_Skin": SKIN_COLORS, "M_Shirt": SHIRT_COLORS, "M_Pants": PANTS_COLORS,
            "M_Feather": FEATHER_COLORS, "M_Cloth": CLOTH_COLORS}


# per-instance custom data layout for the colour variants (3 floats each, up to 9 per mesh)
VAR_IDX = {"M_Wall": 0, "M_Roof": 3, "M_Shutter": 6, "M_Hull": 0, "M_Sign": 3, "M_Awning": 6, "M_Skin": 0, "M_Shirt": 3,
           "M_Pants": 6, "M_Feather": 0, "M_Cloth": 0}


class Height:
    def __init__(self, path, n, spacing, z_scale):
        self.n, self.sp, self.half = n, spacing, (n - 1) * spacing / 2
        self.a = array.array("H")
        with open(path, "rb") as f:
            self.a.frombytes(f.read())
        self.k = z_scale / (128.0 * 100.0)

    def __call__(self, x, y):
        """Height (m) at north x, east y (bilinear)."""
        fi = (x + self.half) / self.sp
        fj = (y + self.half) / self.sp
        i0, j0 = int(math.floor(fi)), int(math.floor(fj))
        i0 = max(0, min(self.n - 2, i0))
        j0 = max(0, min(self.n - 2, j0))
        ti, tj = fi - i0, fj - j0
        g = lambda i, j: (self.a[j * self.n + i] - 32768) * self.k
        return (g(i0, j0) * (1 - ti) * (1 - tj) + g(i0 + 1, j0) * ti * (1 - tj) + g(i0, j0 + 1) * (1 - ti) * tj + g(i0 + 1, j0 + 1) * ti * tj)


EGG_COLORS = {
    "M_ShipHull": ((0.25, 0.15, 0.08), 0.8), "M_ShipGold": ((0.48, 0.33, 0.10), 0.45), "M_Rust": ((0.10, 0.05, 0.025), 0.9), "M_Sail": ((0.06, 0.06, 0.06), 0.9),
    "M_FlagBlack": ((0.02, 0.02, 0.02), 0.9), "M_SeatShell": ((0.05, 0.05, 0.06), 0.35), "M_SeatCloth": ((0.75, 0.08, 0.06), 0.8),
    "M_TurtleShell": ((0.22, 0.28, 0.12), 0.6), "M_TurtleSkin": ((0.35, 0.38, 0.28), 0.7), "M_DuckYellow": ((1.0, 0.82, 0.05), 0.35),
    "M_DuckBeak": ((1.0, 0.42, 0.05), 0.4), "M_Black": ((0.02, 0.02, 0.02), 0.4), "M_BottleGlass": ((0.15, 0.45, 0.25), 0.1),
    "M_Paper": ((0.9, 0.85, 0.7), 0.9), "M_Aluminium": ((0.16, 0.13, 0.10), 0.65), "M_Kraken": ((0.55, 0.12, 0.22), 0.5),
    "M_KrakenEye": ((0.95, 0.85, 0.2), 0.3), "M_UfoMetal": ((0.6, 0.62, 0.66), 0.25), "M_UfoDome": ((0.25, 0.7, 0.5), 0.1),
    "M_ArchRock": ((0.42, 0.38, 0.33), 0.9), "M_WoodDark": ((0.10, 0.07, 0.045), 0.85), "M_Wood": ((0.17, 0.12, 0.075), 0.85),   # eggs only: wet, old wood (the wreck looked like cardboard)
    "M_Algae": ((0.035, 0.045, 0.025), 0.7), "M_RuinStone": ((0.55, 0.5, 0.4), 0.9), "M_CatalinaBlue": ((0.13, 0.17, 0.22), 0.75),
    "M_F1Red": ((0.75, 0.03, 0.03), 0.25), "M_Hammock": ((0.9, 0.3, 0.2), 0.9), "M_Shirt": ((0.3, 0.5, 0.8), 0.9),
    "M_Skin": ((0.75, 0.55, 0.42), 0.7), "M_PilotCap": ((0.1, 0.15, 0.35), 0.8), "M_Shark": ((0.35, 0.38, 0.42), 0.5),
    "M_Dome": ((0.85, 0.86, 0.88), 0.4), "M_LetterWhite": ((0.95, 0.95, 0.92), 0.6),
    "M_SandText": ((0.55, 0.48, 0.36), 0.95), "M_CaneDark": ((0.12, 0.22, 0.06), 0.9), "M_ArchMoss": ((0.05, 0.07, 0.03), 0.9),
    "M_Coral": ((0.42, 0.10, 0.08), 0.85), "M_CoralB": ((0.38, 0.28, 0.08), 0.9),   # darker, saturated (graphics R22 N2: pastel toys)
}
EGG_TEXTURED = {"M_TurtleShell": "plaster", "M_TurtleSkin": "plaster", "M_Shark": "plaster", "M_Sail": "plaster", "M_Paper": "plaster",
                "M_ShipHull": "planks", "M_WoodDark": "planks", "M_Wood": "planks", "M_CatalinaBlue": "plaster", "M_Aluminium": "plaster"}
EGG_EMISSIVE = {"M_RingOrange": (1.0, 0.45, 0.05), "M_UfoLight": (0.3, 1.0, 0.5), "M_UfoBeam": (0.3, 1.0, 0.6), "M_RbRed": (1.0, 0.1, 0.1), "M_RbOrange": (1.0, 0.5, 0.1),
                "M_RbYellow": (1.0, 0.95, 0.2), "M_RbGreen": (0.2, 1.0, 0.3), "M_RbBlue": (0.2, 0.4, 1.0), "M_RbViolet": (0.6, 0.2, 1.0)}


SITE = {}


def build_eggs(ctx, H, place_fn, rp, log):
    """22 easter eggs: 13 from the Godot version + 9 new. Tags are read by AFlightEggs (C++)."""
    spawn, simple_material, mats, meta = ctx["spawn"], ctx["simple_material"], ctx["mats"], ctx["meta"]
    meshes = ctx["import_folder"](os.path.join(ctx["tools_out"], "eggs"), "/Game/Flight/Eggs")
    cache = {}

    def mat_for(slot):
        if slot in cache:
            return cache[slot]
        if landmarks.egg_material(slot):                       # scanned surfaces, Tools/landmark_materials.json
            m = landmarks.egg_material(slot)
        elif slot == "M_UfoBeam":                              # light, not a solid cone
            m = landmarks.special("beam")
        elif slot.startswith("M_Rb") and "glow_material" in ctx:
            # rainbow: faint additive light instead of an opaque pastel arch (graphics R7)
            m = ctx["glow_material"](f"{mats}/M_E_{slot[2:]}", EGG_EMISSIVE[slot], 0.005)
        elif slot in EGG_EMISSIVE:
            m = ctx["emissive_material"](f"{mats}/M_E_{slot[2:]}", EGG_EMISSIVE[slot], 2.5)
        elif slot == "M_ArchRock" and "boulder_material" in ctx:
            m = ctx["boulder_material"]()        # real rock texture instead of a flat beige (content R12)
        elif slot in EGG_TEXTURED and slot in EGG_COLORS and "tinted_material" in ctx:
            # detail texture + normal instead of a flat colour (graphics R23 N7: turtle, shark fin, sails, hulls)
            c, r = EGG_COLORS[slot]
            m = ctx["tinted_material"](f"{mats}/M_ET_{slot[2:]}", c, r, EGG_TEXTURED[slot])
        elif slot in EGG_COLORS:
            c, r = EGG_COLORS[slot]
            m = simple_material(f"{mats}/M_E_{slot[2:]}", c, r, metal=1.0 if slot == "M_UfoMetal" else 0.35 if slot == "M_Aluminium" else 0.0)   # wrecks: dull, a mirror reflected the white sky
        else:
            c, r = FIXED.get(slot, ((0.6, 0.6, 0.6), 0.7))
            m = simple_material(f"{mats}/M_E_{slot[2:]}", c, r)
        cache[slot] = m
        return m

    for name, mesh in meshes.items():
        for i, sm in enumerate(mesh.static_materials):
            mesh.set_material(i, mat_for(str(sm.material_slot_name).split(".")[0]))
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    import importlib
    importlib.reload(landmarks)
    meshes.update(landmarks.load())          # the modelled ones replace those of the same name

    n = {"eggs": 0}
    egg_keep = []
    eggs_out = []

    def egg(mesh_name, x, y, z, yaw=0.0, egg_id=None, name=None, r=120, agl=100, anim=None, night=False, scale=1.0, pitch=0.0, roll=0.0, collide=True):
        mesh = meshes.get(mesh_name)
        if not mesh:
            log(f"egg mesh missing: {mesh_name}")
            return None
        a = spawn(unreal.StaticMeshActor, (x * 100, y * 100, z * 100), (pitch, yaw, roll), f"Egg_{mesh_name}_{n['eggs']}")
        a.static_mesh_component.set_static_mesh(mesh)
        a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
        a.static_mesh_component.set_editor_property("receives_decals", False)          # the apron's decal lay on the car in the hangar
        if scale != 1.0:
            a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
        if not collide:
            a.static_mesh_component.set_collision_profile_name("NoCollision")
        tags = []
        if egg_id:
            tags += ["Egg", f"EggId:{egg_id}", f"EggName:{name}", f"EggR:{r}", f"EggAgl:{agl}"]
            if egg_id not in {e_["id"] for e_ in eggs_out}:     # for the proof photos (one per egg, Tools/out/eggs_placed.json)
                eggs_out.append({"id": egg_id, "name": name, "mesh": mesh_name, "x": round(x, 1), "y": round(y, 1), "z": round(z, 2),
                                 "yaw": round(yaw, 1), "r": r, "agl": agl, "night": night, "anim": anim})
        if anim:
            tags.append(f"Anim:{anim}")
        if night:
            tags.append("NightOnly")
        a.tags = [unreal.Name(t) for t in tags]
        a.set_folder_path("Places/EasterEggs")
        n["eggs"] += 1
        return a

    def at_sea(name, x, y, z, yaw, *a_, wash=None, **k_):
        """what stands or floats in the sea, with its line of foam (egg_wash_*, cut for exactly this z, pitch, roll and scale: Tools/build_landmarks.py, WASH)"""
        o_ = egg(name, x, y, z, yaw, *a_, **k_)
        w_ = egg(name.replace("egg_", "egg_wash_"), x, y, 0.05, yaw, collide=False, scale=wash or 1.0)
        for q_ in (o_, w_):
            if q_:
                q_.static_mesh_component.set_editor_property("affect_distance_field_lighting", False)          # else the sea draws foam of its own round it
        if o_ and w_:
            w_.static_mesh_component.set_cast_shadow(False)
            if (k_.get("anim") or "").startswith("circle"):
                keep_ = unreal.AttachmentRule.KEEP_WORLD
                w_.attach_to_actor(o_, "", keep_, keep_, keep_, False)
        return o_

    P = meta["pois"]
    cays = P["cays"]
    # --- the 13 from Godot ---
    at_sea("egg_wreck", -2820, -2920, -1.5, 40, "santa_maria", "Wrack der Santa Maria", 130, 80, roll=14, pitch=-4)
    sk = cays["skull_cay"]
    egg("egg_pirate_camp", sk[0] + 30, sk[1] + 20, H(sk[0] + 30, sk[1] + 20) + 0.05, 125, scale=1.5)
    at_sea("egg_galleon", sk[0] + 210, sk[1] + 170, 0.0, 125, "pirates", "Piratenversteck auf Skull Cay", 260, 150, scale=1.3)
    if "egg_camp_fx" in meshes:                             # flame and smoke over the camp fire, seen from far away
        fx_ = egg("egg_camp_fx", sk[0] + 30, sk[1] + 20, H(sk[0] + 30, sk[1] + 20) + 0.05, 125, scale=1.5, collide=False)
        fx_.static_mesh_component.set_cast_shadow(False)
        landmarks.camp_fire(spawn, sk[0] + 30, sk[1] + 20, H(sk[0] + 30, sk[1] + 20))
    vc = P["volcano_crater"]["pos"]
    lx, ly = vc[0] - 0.62 * 950, vc[1] - 0.62 * 950
    rwc = meta["runway"]["center"]
    face = math.degrees(math.atan2(rwc[1] - ly, rwc[0] - lx)) + 180.0   # readable from the runway (the text mesh faces -X)
    if "letters" in P:                       # on the levelled terrace from make_island, turned closer to the contour
        lx, ly = P["letters"]["pos"][0], P["letters"]["pos"][1]
        face = P["letters"]["face_deg"]
    lz = min(H(lx + math.cos(math.radians(face + 90)) * d_, ly + math.sin(math.radians(face + 90)) * d_) for d_ in range(-105, 106, 15))          # the word is 217 m wide
    egg("egg_letters", lx, ly, lz - 2, face, "letters", "SpeedSeat-Schriftzug am Vulkan", 320, 280, scale=1.6)
    egg_keep.append(((lx, ly), (60, 200, face)))
    fc_, fs_ = math.cos(math.radians(face)), math.sin(math.radians(face))
    egg_keep.append(((lx - 108 * fc_ + 50 * fs_, ly - 108 * fs_ - 50 * fc_), (52, 145, face)))          # and the trees below, which hid the middle letters from the runway's side
    tc = cays["throne_cay"]
    egg("egg_throne", tc[0], tc[1], H(tc[0], tc[1]) - 0.22, 200, "throne", "Thron der Geschwindigkeit", 110, 100)
    egg_keep.append(((tc[0], tc[1]), (26, 26, 20)))
    tu = cays["turtle_cay"]
    tu_ = at_sea("egg_turtle", tu[0] + 170, tu[1], 0.35, 0, "big_shelly", "Big Shelly, die Riesenschildkröte", 140, 80, anim="circle:70:95")          # shell, head and the edge of the flippers above the water
    if tu_:
        tu_.static_mesh_component.set_cast_shadow(False)          # it lay hard and detached on the sea floor: a soft one instead
        landmarks.shade(spawn, tu_, 13.0, 11.0)
    ca = cays["castaway_cay"]
    egg("egg_hello_pilot", ca[0], ca[1], H(ca[0], ca[1]) + 0.05, 0, "castaway", "Gestrandet: HELLO PILOT", 110, 150)
    for n_, x_, y_, w_ in (("person_child", -5.4, -1.2, 20), ("person_stand_b", -6.4, 1.6, 5)):          # the two who wait here: the boy waves
        meshes[n_] = unreal.load_asset("/Game/Flight/Kit/Meshes/" + n_)
        if meshes[n_]:
            egg(n_, ca[0] + x_, ca[1] + y_, H(ca[0] + x_, ca[1] + y_), w_, collide=False)
    if "egg_camp_fx" in meshes:                             # their signal fire burns
        fx_ = egg("egg_camp_fx", ca[0] - 8.6, ca[1] - 3.0, H(ca[0] - 8.6, ca[1] - 3.0) + 0.05, 0, scale=1.2, collide=False)
        fx_.static_mesh_component.set_cast_shadow(False)
    bo_ = at_sea("egg_bottle", 2500, -900, 0.0, 140, "bottle", "Flaschenpost", 60, 40, anim="bob", collide=False, scale=0.6)
    if bo_:                                                  # glass, and its shadow lay as a dark patch with straight edges in the water
        bo_.static_mesh_component.set_cast_shadow(False)
    du_ = at_sea("egg_duck", -2700, 820, 0.0, 70, "duck", "Die Riesen-Gummiente", 140, 90, anim="bob:0.35", scale=3.0)
    if du_ and "egg_duck_shade" in meshes:                  # head and wings drew hard, jagged shadows on its own skin: a body inside it casts the one on the sea
        du_.static_mesh_component.set_cast_shadow(False)
        egg("egg_duck_shade", -2700, 820, 0.0, 70, collide=False, scale=3.0)
    wf = P["waterfall"]["pos"]
    hd = math.radians(P["waterfall"]["heading_deg"])
    rx, ry = wf[0] + math.cos(hd) * 14, wf[1] + math.sin(hd) * 14      # in the spray at the foot
    # no visible rainbow: a real one needs direct sun behind the viewer and spray in front (graphics R12.2)
    _rb = egg("egg_rainbow", rx, ry, H(rx, ry) + 2, P["waterfall"]["heading_deg"], "waterfall", "Versteckter Wasserfall", 160, 120, collide=False, scale=0.4)
    if _rb:
        _rb.static_mesh_component.set_visibility(False)
    lh = P["lighthouse"]["pos"]
    m_marker = egg("egg_bottle", lh[0] + 3, lh[1] + 3, H(lh[0], lh[1]) + 0.2, 0, "lighthouse", "Leuchtturm Punta Este", 110, 110, scale=0.3, collide=False)
    hc = cays["hammock_cay"]
    # the Electra lies on the sand in 0.9 m of water off Hammock Cay: fuselage, wings and tail above the surface
    el_ = at_sea("egg_electra", hc[0] + 70, hc[1] - 9, -0.80, 60, "electra", "Die verschollene Electra", 130, 80, roll=-9, pitch=-5)
    if el_:                                                  # seen through the waves its shadow on the sand fell to rags
        el_.static_mesh_component.set_cast_shadow(False)
        landmarks.shade(spawn, el_, 13.0, 15.0, below=3.0)
    kx, ky = 1500, 5300
    at_sea("egg_kraken_head", kx, ky, 0.0, 20, "kraken", "Der Krake", 240, 130, scale=1.4)          # one eye looks out to sea, the other to the island
    # arms of four poses around the head, one holds a fishing boat: (mesh, angle, distance, yaw, scale)
    cut_ = {"a": 1.3, "b": 1.35, "c": 1.35, "d": 1.4, "boat": 1.45}          # the scale its line of foam was made for
    for k, (n_, a_, r_, w_, s_) in enumerate((("a", 34, 17, 40, 1.35), ("b", 142, 13, 128, 1.4), ("d", 176, 12, 190, 1.4), ("a", 215, 17, 255, 1.2), ("c", 252, 14, 230, 1.35),
                                              ("d", 300, 13, 320, 1.4), ("b", -14, 15, -30, 1.25), ("boat", 62, 23, 20, 1.45))):
        a = math.radians(a_)
        at_sea("egg_tentacle_" + n_, kx + math.cos(a) * r_, ky + math.sin(a) * r_, -0.6, w_, anim=f"tentacle:{k * 0.8:.1f}", scale=s_, wash=s_ / cut_[n_])
    egg("egg_ufo", vc[0], vc[1], vc[2] + 90, 0, "ufo", "UFO über dem Krater (nur nachts)", 320, 400, anim="spin", night=True, collide=False)
    # --- new in Unreal ---
    sa = P["sea_arch"]["pos"]
    egg("egg_sea_arch", sa[0], sa[1], 0, P["sea_arch"]["heading_deg"], "sea_arch", "Durchflug: Ojo del Diablo", 45, 70)
    rx_, ry_ = next(((1250 + math.cos(k * 2.4) * k * 6, 2050 + math.sin(k * 2.4) * k * 6) for k in range(300) if H(1250 + math.cos(k * 2.4) * k * 6, 2050 + math.sin(k * 2.4) * k * 6) > 40), (1250, 2050))
    egg("egg_ruin", rx_, ry_, H(rx_, ry_) - 1.7, 20, "ruin", "Taino-Tempelruine im Dschungel", 130, 110)
    egg_keep += [((rx_, ry_), (17, 17, 20)), ((rx_ + 28 * math.cos(math.radians(20)), ry_ + 28 * math.sin(math.radians(20))), (30, 12, 20))]          # the forest closes in, only the look up the stair is free

    def beside(mesh_, x_, y_, yaw_, dz=0.0, **k_):
        """a piece near the ruin, given in its axes (metres), standing on its own ground"""
        c_, s_ = math.cos(math.radians(20)), math.sin(math.radians(20))
        px_, py_ = rx_ + x_ * c_ - y_ * s_, ry_ + x_ * s_ + y_ * c_
        egg(mesh_, px_, py_, H(px_, py_) + dz, 20 + yaw_, **k_)
    beside("egg_ruin_head", 17.5, 9.5, -8, -0.3, roll=4)
    for i_, (stem, x_, y_, w_, dz_, pi_) in enumerate((("Ancient_Temple_Stones_tixjegefa", 19, -9, 30, -0.15, 0), ("Ancient_Temple_Stones_tijhcjqfa", 22, -4.5, 100, -0.2, 6),
                                                       ("Ancient_Temple_Lintel_tjtpfb2fa", 23, 4, 65, -0.12, -8), ("Ancient_Temple_Stairs_tj1qafrfa", 15, -13, 200, -0.25, 5),
                                                       ("Ancient_Temple_Stones_tixjegefa", 6, 17, 140, -0.2, -5), ("Ancient_Temple_Stones_tijhcjqfa", -4, -17, 250, -0.2, 4))):
        key_ = stem.rsplit("_", 1)[1]
        full_ = f"/Game/Fab/Megascans/3D/{stem}/Low/{key_}_tier_3/StaticMeshes/{key_}_tier_3"
        if unreal.EditorAssetLibrary.does_asset_exist(full_):
            meshes[key_] = unreal.load_asset(full_)
            beside(key_, x_, y_, w_, dz_, pitch=pi_, scale=1.25)
    # what lies on the ground around the landmarks: trodden sand, ash and footprints at the camp, soil against the walls, worn paths
    import kit
    for a_ in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a_, unreal.DecalActor) and a_.get_actor_label().startswith("Landmark"):
            a_.destroy_actor()                              # of an earlier build that gave them no folder, so clear_stage did not find them

    def ground(name_, kind_, x_, y_, yaw_, l_, w_, o_=2):
        kit.ground_decal(spawn, "Landmark" + name_, landmarks.special(kind_), x_, y_, H(x_, y_), yaw_, l_, w_, 6.0, o_).set_folder_path("Places/EasterEggs")
    ground("Camp", "camp", sk[0] + 30, sk[1] + 20, 125, 30, 30)
    for i_, (x_, y_, w_) in enumerate(((-1.0, -2.5, -49), (4.5, 7.5, 18), (6.0, -2.0, 84), (-13.5, 1.0, 100))):          # the castaway's ways: hut to raft, to the beach, along his letters
        ground(f"CastawayPrints{i_}", "prints", ca[0] + x_, ca[1] + y_, w_, 26, 3.0, 2)
    for i_, (x_, y_, w_) in enumerate(((-7.0, 2.0, 62), (-10.5, 8.0, -20), (-14.0, -6.0, 35), (2.0, -8.0, -65), (9.0, 6.0, 48), (-6.0, -12.0, 8), (12.0, -4.0, -30))):          # and all the others he took in his weeks here
        ground(f"CastawayTrail{i_}", "prints", ca[0] + x_, ca[1] + y_, w_, 26, 3.0, 2)
    ground("CastawayCamp", "camp", ca[0] - 8.6, ca[1] - 3.0, 40, 17, 17, 1)          # its ash lies under the fire
    for i_, (x_, y_, w_, l_, b_) in enumerate(((-8.5, 6.0, 90, 6.4, 5.6), (-9.1, 3.1, 90, 2.6, 2.4), (-7.1, 2.6, 20, 2.6, 2.2), (-8.6, -3.0, 0, 5.0, 6.6), (6.5, -11.0, 0, 6.2, 4.6), (-5.9, 9.2, 0, 1.6, 1.6), (-10.9, -10.0, -25, 7.2, 1.9), (5.1, 13.5, 20, 6.0, 1.8))):
        ground(f"CastawayContact{i_}", "contact", ca[0] + x_, ca[1] + y_, w_, l_, b_, 3)          # under hut, crates, barrels, fire, raft, flag and logs
    ground("LighthouseGravel", "gravel", lh[0], lh[1], 0, 19, 19, 3)
    ob_ = P["observatory_hill"]["pos"]
    ground("ObservatoryGravel", "gravel", ob_[0] - 11.5, ob_[1] + 11.5, 135, 13, 11, 3)          # in front of the stairs
    for name_, (x_, y_), yaw_, r_wall, start in (("Ruin", (rx_, ry_), 20, 10.5, None), ("Observatory", P["observatory_hill"]["pos"][:2], 135, 10.0, 12.0), ("Lighthouse", lh[:2], 0, 5.2, None)):
        ground(name_ + "Soil", "apron", x_, y_, yaw_, r_wall / 0.31, r_wall / 0.31)
        c_, s_ = math.cos(math.radians(yaw_)), math.sin(math.radians(yaw_))
        if start is None:                                    # its paths: landmark_sites
            continue
        for k_, (at_, side_, bend_) in enumerate(((start + 8, 0.0, 4), (start + 23, 1.6, 10), (start + 38, 5.2, 18))):
            ground(f"{name_}Path{k_}", "path", x_ + c_ * at_ - s_ * side_, y_ + s_ * at_ + c_ * side_, yaw_ + bend_, 19, 4.6, 3)
    # the Catalina lies on the lagoon floor in 2-4 m of water: search a spot of that depth near the reef
    cat = None
    for k in range(400):
        a = k * 2.399
        r_ = 30 + k * 4
        cx2, cy2 = -2900 + math.cos(a) * r_, -2700 + math.sin(a) * r_
        if -4.5 < H(cx2, cy2) < -2.2:
            cat = (cx2, cy2)
            break
    if cat:
        at_sea("egg_catalina", cat[0], cat[1], -2.2, 300, "catalina", "Versunkene Catalina in der Lagune", 120, 60, roll=6, collide=False)
    hx, hy = rp(-266.6, -139.7)
    egg("egg_f1", hx - 3, hy + 2, meta["runway"]["elevation"] + 0.05, meta["runway"]["heading_deg"] + 90, "f1", "F1-Bolide im Hangar", 70, 40)
    vil = P["village"]["pos"]
    cx_, cy_ = vil[0] - 0.38 * 520, vil[1] + 0.93 * 520
    logo_ = egg("egg_cane_logo", cx_, cy_, H(cx_, cy_) + 0.25, -68, "cane_logo", "SpeedSeat im Zuckerrohrfeld", 260, 600, collide=False, scale=1.3)
    if logo_:                                               # the letters are real cane (dress_eggs); the flat mesh only marks the place
        logo_.static_mesh_component.set_visibility(False)
    field_ = kit.ground_decal(spawn, "LandmarkCaneField", landmarks.special("field"), cx_, cy_, H(cx_, cy_) + 1, 22, 264, 84, 18.0, 1)          # ploughed soil: the green letters stand out
    field_.set_folder_path("Places/EasterEggs")
    egg("egg_hammock", hc[0], hc[1], H(hc[0], hc[1]) + 0.1, 30, "hammock", "Nicht stören: Pilot in der Hängematte", 70, 60)
    meshes["person_sleep"] = unreal.load_asset("/Game/Flight/Kit/Meshes/person_sleep")          # Tools/build_people.py; hips in the lowest point of the net
    egg("person_sleep", hc[0], hc[1], H(hc[0], hc[1]) + 0.1 + 0.68, 210, collide=False)
    for s_, kind_ in ((-1, "A"), (1, "C")):                 # the two palms it hangs on
        px_, py_ = hc[0] + s_ * 3.1 * math.cos(math.radians(30)), hc[1] + s_ * 3.1 * math.sin(math.radians(30))
        meshes["palm_" + kind_] = unreal.load_asset(f"/Game/Flight/Vegetation/Plants/SM_Palm_{kind_}")
        egg("palm_" + kind_, px_, py_, H(px_, py_) - 0.42, 30 + 90 * s_)
    egg_keep.append(((hc[0], hc[1]), (9, 9, 30)))
    # free lines of sight: to the observatory's door, through the race's last ring, over the lighthouse to the sea, up to the cane field
    egg_keep += [((2084, -1884), (14, 7, 315)), ((-1880, 61), (34, 9, 200)), ((2572, 3331), (36, 9, 35)), ((-2524, -640), (75, 75, -68))]
    rd_ = math.radians(-160.0)          # behind the last ring no tree stands in the flight path; the observatory is free towards the approach; the stone head stands in the open
    egg_keep += [((-1974.6 + 105 * math.cos(rd_), 26.8 + 105 * math.sin(rd_)), (75, 24, -160)), ((-1868, 66), (40, 18, 200)), ((2134, -1868), (36, 17, 43)),
                 ((rx_ + 34 * math.cos(math.radians(36)), ry_ + 34 * math.sin(math.radians(36))), (26, 11, 30))]
    egg_keep.append(((ca[0], ca[1]), (30, 30, 90)))
    sh_ = at_sea("egg_shark", ca[0] - 30, ca[1], -0.20, 0, "shark", "Haifischflosse um Castaway Cay", 230, 60, anim="circle:210:280", collide=False, scale=1.3)     # round the whole cay, always over 2 m of water
    if sh_:
        sh_.static_mesh_component.set_cast_shadow(False)          # (nor a shade on the sea floor: next to the dark body it looked like a second fish)
    ob = P["observatory_hill"]["pos"]
    egg("egg_observatory", ob[0], ob[1], H(ob[0], ob[1]) - 0.9, 135, "observatory", "Sternwarte auf dem Nordhügel", 110, 100)
    egg_keep.append(((ob[0], ob[1]), (30, 30, 135)))
    egg_keep.append(((lh[0], lh[1]), (55, 55, 0)))
    egg_keep.append(((lh[0] + 85, lh[1] + 5), (60, 80, 0)))                                      # the headland towards the sea is open
    egg_keep.append(((cx_, cy_), (62, 150, -68)))
    # canyon race: 5 rings along the canyon run, found at the last one
    b0 = P["barrancas"][0]
    (x0, y0), (x1, y1) = b0["from"], b0["to"]
    for k, t in enumerate((0.3, 0.38, 0.46, 0.54, 0.62)):
        px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        dx, dy = (x1 - x0), (y1 - y0)
        L = math.hypot(dx, dy)
        nx, ny = -dy / L, dx / L
        best = min(((H(px + nx * s_, py + ny * s_), s_) for s_ in range(-200, 201, 10)))
        bx, by = px + nx * best[1], py + ny * best[1]
        last = k == 4
        egg_keep.append(((bx, by), (60, 42, math.degrees(math.atan2(dy, dx)))))        # the way through the ring is free of trees
        ring_ = egg("egg_ring", bx, by, best[0] + 25, math.degrees(math.atan2(dy, dx)), "canyon_race" if last else None,
            "Schlucht-Rennen geschafft" if last else None, 40, 70, collide=False, scale=1.4)
        if ring_:
            ring_.static_mesh_component.set_cull_distance(150000.0)          # over the forest they were seen from everywhere
            if "egg_ring_anchor" in meshes:                 # a block where every wire meets the ground
                c_, s_ = dx / L, dy / L
                for p_, q_ in json.load(open(os.path.join(os.path.dirname(ctx["tools_out"].rstrip("/\\")), "landmark_guys.json"))):
                    for t_ in range(1, 200):
                        u_, v_, z_ = (p_[i_] + (q_[i_] - p_[i_]) * t_ / 200 for i_ in range(3))
                        gx_, gy_ = bx + 1.4 * (u_ * c_ + v_ * s_), by + 1.4 * (u_ * s_ - v_ * c_)          # (the mesh's +y is left, Unreal's is right)
                        if best[0] + 25 + 1.4 * z_ < H(gx_, gy_) + 0.55:
                            egg("egg_ring_anchor", gx_, gy_, H(gx_, gy_), 30.0 * t_, collide=False)
                            break
    SITE.update(spawn=spawn, meshes=meshes, ruin=(rx_, ry_), catalina=cat)          # for dress_eggs
    log(f"easter eggs: {n['eggs']} objects")
    json.dump(eggs_out, open(os.path.join(ctx["tools_out"], "eggs_placed.json"), "w"), indent=1)
    log(f"eggs placed: {len(eggs_out)} with an id")
    return egg_keep


def dress_eggs(H, meta, inst, batches, log, kitc=None):
    """around the landmarks: palms set earlier that stand in or in front of one are taken out again, ferns grow round the ruin"""
    P = meta["pois"]
    cays = P["cays"]
    free = [(cays["throne_cay"], 22), ((cays["skull_cay"][0] + 30, cays["skull_cay"][1] + 20), 21), (cays["castaway_cay"], 32), ((cays["castaway_cay"][0] + 40, cays["castaway_cay"][1]), 13),
            ((cays["skull_cay"][0] + 42, cays["skull_cay"][1] + 11), 10), ((cays["skull_cay"][0] + 17, cays["skull_cay"][1] + 28), 7),
            (cays["hammock_cay"], 9), (P["lighthouse"]["pos"], 55), ((P["lighthouse"]["pos"][0] + 85, P["lighthouse"]["pos"][1] + 5), 85)]
    gone = 0
    for b in batches.values():
        if b["folder"] not in ("Places/Cays", "Places/PalmBelt"):
            continue
        ok = [all(math.hypot(t.translation.x / 100 - c[0], t.translation.y / 100 - c[1]) > r for c, r in free) for t in b["xf"]]
        gone += ok.count(False)
        b["xf"], b["cd"] = [t for t, k in zip(b["xf"], ok) if k], [t for t, k in zip(b["cd"], ok) if k]
    rnd = random.Random(77)
    plant = lambda k_: unreal.load_asset(f"/Game/Flight/Vegetation/Plants/SM_{k_}")      # noqa: E731
    import importlib
    import landmark_sites
    importlib.reload(landmark_sites)
    n, spawn = 0, SITE["spawn"]
    lh_, (rx_, ry_), cat = P["lighthouse"]["pos"], SITE["ruin"], SITE["catalina"]
    if kitc:
        n += landmark_sites.lighthouse(spawn, inst, kitc, H, lh_[0], lh_[1])
    n += landmark_sites.ruin(spawn, inst, H, rx_, ry_, 20, H(rx_, ry_) - 1.7)
    if cat:
        n += landmark_sites.catalina(inst, SITE["meshes"], H, cat[0], cat[1], 300, -2.2)
    n += landmark_sites.electra(inst, SITE["meshes"], H, cays["hammock_cay"][0] + 70, cays["hammock_cay"][1] - 9, 60)
    # SPEEDSEAT in the fields: the letters are planted with sugar cane (metres along and across the word: Tools/landmark_cane_rows.json, made by make_landmark_textures.py cane)
    cane, pts = unreal.load_asset("/Game/Flight/Vegetation/Plants/SM_Cane"), os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "landmark_cane_rows.json")
    if cane and os.path.exists(pts):
        x0, y0 = P["village"]["pos"][0] - 0.38 * 520, P["village"]["pos"][1] + 0.93 * 520
        c, s = math.cos(math.radians(-68)), math.sin(math.radians(-68))
        for u, v in json.load(open(pts)):
            for _ in range(1):                                  # in rows of 1.5 m along the word, close in the row: a clear edge
                k = rnd.uniform(0.85, 1.10)
                x, y = x0 + 0.92718 * u - 0.37461 * v + rnd.uniform(-.12, .12), y0 + 0.37461 * u + 0.92718 * v + rnd.uniform(-.12, .12)
                inst(cane, (x * 100, y * 100, H(x, y) * 100), rnd.uniform(0, 360), (k, k, k), folder="Places/EasterEggs", collide=False)
    # stones and low plants where a foundation meets the ground
    rocks = [unreal.load_asset(f"/Game/Fab/Megascans/3D/Tundra_Icelandic_Rock_Boulder_Volcanic_Medium_{k_}/Medium/SM_{k_[3:]}_tier_2/StaticMeshes/SM_{k_[3:]}_tier_2") for k_ in ("25_yicrbes", "32_yibmaat")]
    rocks = [(m, max(m.get_bounds().box_extent.x, m.get_bounds().box_extent.y) / 50) for m in rocks if m]          # mesh, width in metres
    low = [m for m in (unreal.load_asset("/Game/Flight/Vegetation/Plants/" + k_) for k_ in ("SM_Bush_A", "SM_Bush_B", "SM_Agave", "SM_Fern")) if m]
    tuft = [m for m in map(plant, ("GC_Tuft", "GC_TuftTall", "GC_TuftDry", "GC_Tuft", "GC_Stones", "GC_Twigs")) if m]

    def edge(x, y, big, plants, spread):
        x, y = x + rnd.uniform(-spread, spread), y + rnd.uniform(-spread, spread)
        if rnd.random() < plants and low:
            k = rnd.uniform(0.35, 0.75)
            inst(rnd.choice(low), (x * 100, y * 100, (H(x, y) - 0.06) * 100), rnd.uniform(0, 360), (k, k, k), folder="Places/EasterEggs", collide=False)
        elif rocks:
            m, w = rnd.choice(rocks)
            k = rnd.uniform(0.3, 1.0) * big / w
            inst(m, (x * 100, y * 100, (H(x, y) - 0.12 * k * w) * 100), rnd.uniform(0, 360), (k, k, k * rnd.uniform(0.7, 1.0)), folder="Places/EasterEggs", collide=False)
    ob, lh, tc = P["observatory_hill"]["pos"], P["lighthouse"]["pos"], cays["throne_cay"]
    for (x0, y0), r, cnt, big, plants, gap in ((ob[:2], 10.3, 60, 1.1, 0.5, 135), (lh[:2], 6.5, 34, 0.9, 0.5, 0), (tc[:2], 8.6, 16, 0.8, 0.3, 200)):
        for i in range(cnt * 5 if tuft and gap < 200 else 0):                            # grass, leaves and twigs, thinner outwards (not on the sand of the throne)
            a, q = rnd.uniform(0, 360), r * (0.97 + 0.55 * rnd.random() ** 1.8)
            if abs((a - gap + 180) % 360 - 180) > 14:
                x, y, k = x0 + math.cos(math.radians(a)) * q, y0 + math.sin(math.radians(a)) * q, rnd.uniform(0.9, 1.7)
                inst(rnd.choice(tuft), (x * 100, y * 100, (H(x, y) - 0.03) * 100), rnd.uniform(0, 360), (k, k, k), folder="Places/EasterEggs", collide=False)
        for i in range(cnt):
            a = i / cnt * 360 + rnd.uniform(-4, 4)
            if abs((a - gap + 180) % 360 - 180) > 22:             # the way to the door stays free
                edge(x0 + math.cos(math.radians(a)) * r, y0 + math.sin(math.radians(a)) * r, big, plants, 0.5)
    # the way to each door: stones along both edges, grass behind them, pebbles on it (the decals LandmarkXPath0..2 of build_eggs)
    sward = [m for m in map(plant, ("GC_Sward", "GC_SwardDense", "GC_SwardLong", "GC_Tuft", "GC_TuftTall")) if m]
    pebble = plant("GC_Pebbles")
    for (x0, y0), yaw, start in ((ob[:2], 135, 12.0),):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        for i in range(190):
            t = start + 34 * (i / 190) + rnd.uniform(-.3, .3)
            mid = 5.2 * max(0.0, (t - start - 8) / 30) ** 1.6                              # the bend of the path
            side = rnd.choice((-1, 1))
            kind_ = i % 5
            v = mid + side * (1.75 + rnd.uniform(-.15, .25) if kind_ == 0 else rnd.uniform(0, 1.3) if kind_ == 1 else 2.2 + 5.5 * rnd.random() ** 1.6)
            x, y = x0 + c * t - s * v, y0 + s * t + c * v
            if kind_ == 0 and rocks:
                m, w = rnd.choice(rocks)
                k = rnd.uniform(0.28, 0.55) / w
                inst(m, (x * 100, y * 100, (H(x, y) - 0.10) * 100), rnd.uniform(0, 360), (k, k, k * rnd.uniform(0.7, 1.0)), folder="Places/EasterEggs", collide=False)
            elif kind_ == 1 and pebble:
                k = rnd.uniform(0.7, 1.2)
                inst(pebble, (x * 100, y * 100, (H(x, y) - 0.01) * 100), rnd.uniform(0, 360), (k, k, k), folder="Places/EasterEggs", collide=False)
            elif kind_ > 1 and sward:
                k = rnd.uniform(0.9, 1.4)
                inst(rnd.choice(sward), (x * 100, y * 100, (H(x, y) - 0.03) * 100), rnd.uniform(0, 360), (k, k, k), folder="Places/EasterEggs", collide=False)
    for (x0, y0), r0, r1, cnt, gap in ((ob[:2], 10.8, 27, 420, 135),):          # closed grass round the walls, thinner outwards
        for i in range(cnt if sward else 0):
            a, q = rnd.uniform(0, 360), r0 + (r1 - r0) * rnd.random() ** 1.3
            off = q * abs(math.sin(math.radians((a - gap + 180) % 360 - 180)))
            if abs((a - gap + 180) % 360 - 180) < 90 and off < 2.2:
                continue
            x, y, k = x0 + math.cos(math.radians(a)) * q, y0 + math.sin(math.radians(a)) * q, rnd.uniform(0.9, 1.4)
            inst(rnd.choice(sward), (x * 100, y * 100, (H(x, y) - 0.03) * 100), rnd.uniform(0, 360), (k, k, k), folder="Places/EasterEggs", collide=False)
    if "letters" in P:
        (x0, y0), a = P["letters"]["pos"][:2], math.radians(P["letters"]["face_deg"])
        for i in range(300):          # close along the faces too: no straight cut at the ground
            v, u = rnd.uniform(-112, 112), rnd.choice((-1, -1, 1)) * rnd.uniform(4.3, 8.0)
            edge(x0 + math.cos(a) * u - math.sin(a) * v, y0 + math.sin(a) * u + math.cos(a) * v, 1.5, 0.45, 1.25)
    log(f"landmarks: {gone} palms taken out, {n} plants and corals at the lighthouse, the ruin and the Catalina")


def build(ctx):
    spawn, simple_material, log, mats = ctx["spawn"], ctx["simple_material"], ctx["log"], ctx["mats"]
    meta, tools_out = ctx["meta"], ctx["tools_out"]
    H = Height(os.path.join(tools_out, "island_height.r16"), meta["size"], meta["spacing_m"], meta["z_scale"])
    meshes = ctx["import_folder"](os.path.join(tools_out, "buildings"), "/Game/Flight/Buildings")
    rnd = random.Random(1492)
    import importlib
    import types
    import kit
    import village
    importlib.reload(kit)
    importlib.reload(village)
    kit_meshes = kit.meshes()                       # village, airfield, harbour (their materials and colours are the kit's own)
    kit_names = {m_.get_path_name() for m_ in kit_meshes.values()}
    meshes = {n_: m_ for n_, m_ in meshes.items() if n_ not in kit_meshes}

    # materials: fixed ones + colour variants
    mcache = {}

    def M(slot, color=None):
        key = (slot, color)
        if key in mcache:
            return mcache[key]
        if slot in EMISSIVE:
            m = ctx["emissive_material"](f"{mats}/M_B_{slot[2:]}", EMISSIVE[slot], 6.0, True)
        elif slot == "M_WindowGlass" and "window_material" in ctx:
            m = ctx["window_material"]()
        elif color is not None and slot in KIND and "tinted_material" in ctx:
            m = ctx["tinted_material"](f"{mats}/M_B_{slot[2:]}_{len(mcache)}", color, *KIND[slot])
        elif color is not None:
            m = simple_material(f"{mats}/M_B_{slot[2:]}_{len(mcache)}", color, 0.7 if slot != "M_Hull" else 0.35)
        elif slot in KIND and "tinted_material" in ctx:
            c, r = FIXED.get(slot, ((0.6, 0.6, 0.6), 0.7))
            m = ctx["tinted_material"](f"{mats}/M_B_{slot[2:]}", c, *KIND[slot])
        else:
            c, r = FIXED.get(slot, ((0.6, 0.6, 0.6), 0.7))
            m = simple_material(f"{mats}/M_B_{slot[2:]}", c, r, metal=1.0 if slot in ("M_Metal",) else 0.0)
        mcache[key] = m
        return m

    def MV(slot):
        """One material per variant slot that takes its colour from the instance (instanced props only)."""
        key = (slot, "per-instance")
        if key not in mcache:
            kind = KIND.get(slot, (0.7 if slot != "M_Hull" else 0.35, None))
            mcache[key] = ctx["tinted_material"](f"{mats}/M_BV_{slot[2:]}", (0.6, 0.6, 0.6), kind[0], kind[1],
                                                 kind[2] if len(kind) > 2 else 0.0, custom_index=VAR_IDX[slot])
        return mcache[key]

    for name, mesh in meshes.items():
        for i, sm in enumerate(mesh.static_materials):
            slot = str(sm.material_slot_name).split(".")[0]
            base = slot if slot in FIXED or slot in EMISSIVE else None
            if slot in VARIANTS:
                mesh.set_material(i, M(slot, VARIANTS[slot][0]))
            else:
                mesh.set_material(i, M(slot))
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)

    count = {"n": 0}
    keep = []
    # Unnamed props go into one hierarchical-instanced component per (mesh, materials, collision) instead of one actor
    # each: ~900 actors became a few dozen, which makes the level build and loading much faster (orga lever 2).
    batches = {}

    def inst(mesh, loc_cm, yaw=0.0, scale=(1.0, 1.0, 1.0), mats_=None, folder="Places", collide=True, pitch=0.0, roll=0.0, custom=None):
        mats_ = tuple(mats_ or ())
        key = (mesh.get_path_name(), tuple((i, m_.get_path_name()) for i, m_ in mats_), collide, folder)
        b = batches.setdefault(key, {"mesh": mesh, "mats": mats_, "collide": collide, "folder": folder, "xf": [], "cd": []})
        b["xf"].append(unreal.Transform(unreal.Vector(*loc_cm), unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw), unreal.Vector(*scale)))
        b["cd"].append(custom)
        count["n"] += 1

    def flush_batches():
        sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
        lib = unreal.SubobjectDataBlueprintFunctionLibrary
        n_act = 0
        for key, b in batches.items():
            xf = b["xf"]
            if not xf:
                continue
            c0 = xf[0].translation
            a = spawn(unreal.StaticMeshActor, (c0.x, c0.y, c0.z), (0, 0, 0), f"Props_{b['mesh'].get_name()}_{n_act}")
            root = sds.k2_gather_subobject_data_for_instance(a)[0]
            h, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root,
                                                                         new_class=unreal.HierarchicalInstancedStaticMeshComponent))
            comp = lib.get_object(lib.get_data(h))
            comp.set_static_mesh(b["mesh"])
            comp.set_editor_property("receives_decals", b["mesh"].get_name() == "drift")              # streets, yards and fields are decals for the ground, not for plants and houses
            for i, m_ in b["mats"]:
                comp.set_material(i, m_)
            if not b["collide"]:
                comp.set_collision_profile_name("NoCollision")
            # small village life is invisible from a few hundred metres: cull it there (Niedrig cost 1.6 ms otherwise)
            nm_ = b["mesh"].get_name()
            cull_m = village.CULL.get(nm_) if b["mesh"].get_path_name() in kit_names else None
            if b["mesh"].get_path_name() in kit_names:
                if nm_ in village.NO_SHADOW:
                    comp.set_editor_property("cast_shadow", False)
                if nm_ == "SM_Cessna_Hulls":
                    comp.set_editor_property("visible", False)              # only for the collision
            # field crops and garden plants: invisible as single plants beyond ~700 m, the painted soil carries the
            # fields there (main critic R21: Niedrig village above 8 ms)
            crop_ = b["folder"] in ("Places/Fields", "Places/Gardens")
            cull_m = cull_m or {"Places/Fields": 700, "Places/Gardens": 600, "Places/Verge": 170, "Places/Dressing": 50}.get(b["folder"])
            if b["folder"] in ("Places/Dressing", "Places/Verge"):
                comp.set_editor_property("cast_shadow", False)
            if cull_m:
                comp.set_cull_distances(int(cull_m * 0.85 * 100), int(cull_m * 100))
                if crop_:
                    comp.set_collision_profile_name("NoCollision")
            local = []
            for t in xf:
                local.append(unreal.Transform(t.translation - c0, t.rotation.rotator(), t.scale3d))
            has_cd = any(b["cd"])
            if has_cd:
                comp.set_num_custom_data_floats(9)
            comp.add_instances(local, False)
            if has_cd:
                for k_, cd in enumerate(b["cd"]):
                    for j_, v_ in enumerate(cd or ()):
                        comp.set_custom_data_value(k_, j_, float(v_), False)
            a.set_folder_path(b["folder"])
            n_act += 1
        log(f"places: {sum(len(b['xf']) for b in batches.values())} instances in {n_act} instanced actors")
        batches.clear()

    def place(name, x, y, yaw_deg, z=None, variant=True, label=None, scale=1.0):
        mesh = meshes.get(name)
        if not mesh:
            return None
        zz = H(x, y) if z is None else z
        over = []
        cols = {}
        if variant:
            for i, sm in enumerate(mesh.static_materials):
                slot = str(sm.material_slot_name).split(".")[0]
                if slot in VARIANTS:
                    cols[(i, slot)] = rnd.choice(VARIANTS[slot])
        if not label:
            custom = [0.6] * 9
            for (i, slot), c_ in cols.items():
                over.append((i, MV(slot)))
                custom[VAR_IDX[slot]:VAR_IDX[slot] + 3] = list(c_)
            inst(mesh, (x * 100, y * 100, zz * 100), yaw_deg, (scale, scale, scale), over, custom=custom if cols else None)
            return None
        over = [(i, M(slot, c_)) for (i, slot), c_ in cols.items()]
        a = spawn(unreal.StaticMeshActor, (x * 100, y * 100, zz * 100), (0, yaw_deg, 0), label)
        c = a.static_mesh_component
        c.set_static_mesh(mesh)
        if scale != 1.0:
            a.set_actor_scale3d(unreal.Vector(scale, scale, scale))
        for i, m_ in over:
            c.set_material(i, m_)
        a.set_folder_path("Places")
        count["n"] += 1
        return a

    # ------------------------------------------------------------------ airport ---
    rw = meta["runway"]
    cx, cy = rw["center"]
    hd = math.radians(rw["heading_deg"])
    fwd = (math.cos(hd), math.sin(hd))
    right = (-math.sin(hd), math.cos(hd))
    elev = rw["elevation"]

    def rp(along, lat):
        return cx + fwd[0] * along + right[0] * lat, cy + fwd[1] * along + right[1] * lat

    kitc = types.SimpleNamespace(ctx=ctx, inst=inst, spawn=spawn, H=H, rp=rp, log=log, mats=mats, meta=meta, tools_out=tools_out, kit=kit_meshes,
                               info=json.load(open(os.path.join(tools_out, "kit", "mesh", "kit.json"))), plan=village.plan(tools_out))
    village.airfield(kitc)
    n_l = int(rw["length"] / 60)
    for i in range(n_l + 1):
        al = -rw["length"] / 2 + i * rw["length"] / n_l
        for la in (-rw["width"] / 2 - 1.5, rw["width"] / 2 + 1.5):
            x, y = rp(al, la)
            village.put(kitc, "runway_light", x, y, elev, folder="Places/Airport")
            if "lamp_glow_material" in ctx:
                inst(unreal.load_asset("/Engine/BasicShapes/Sphere"), (x * 100, y * 100, elev * 100 + 38), 0, (0.2, 0.2, 0.2),
                     [(0, ctx["lamp_glow_material"](f"{mats}/M_B_RunwayGlow", (1.0, 0.93, 0.75)))], folder="Places/Airport", collide=False)
    for sgn in (1, -1):                                         # approach lights: a bar every 30 m before both thresholds, as far as there is land; lower than the glide path by far
        for i in range(1, 11):
            x, y = rp(sgn * (rw["length"] / 2 + 30.0 * i), 0.0)
            if H(x, y) < 0.9 or H(x, y) > elev + 1.5:
                break
            village.put(kitc, "approach_light", x, y, H(x, y), rw["heading_deg"] + (180 if sgn > 0 else 0), folder="Places/Airport")
            if "lamp_glow_material" in ctx:
                for w_ in (-2.0, -1.0, 0.0, 1.0, 2.0):
                    x, y = rp(sgn * (rw["length"] / 2 + 30.0 * i), w_)
                    inst(unreal.load_asset("/Engine/BasicShapes/Sphere"), (x * 100, y * 100, H(x, y) * 100 + 95), 0, (0.2, 0.2, 0.2), [(0, ctx["lamp_glow_material"](f"{mats}/M_B_RunwayGlow", (1.0, 0.93, 0.75)))], folder="Places/Airport", collide=False)
    # ---- dusk set (main critic R13-R18, motif 07): threshold and end bars, PAPI lights, blue taxiway edge, apron
    # floodlights, a lit hangar and windsock. Glows use the additive lamp material (about 3 px wide at any distance),
    # floodlights are point lights that the day/night cycle switches on (tag NightLight).
    sph_ = unreal.load_asset("/Engine/BasicShapes/Sphere")
    cyl_ = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    n_glow = n_flood = 0

    def glow(x, y, z, name, col, s=0.2):
        nonlocal n_glow
        if "lamp_glow_material" in ctx:
            inst(sph_, (x * 100, y * 100, z * 100), 0, (s, s, s), [(0, ctx["lamp_glow_material"](f"{mats}/M_B_{name}", col))],
                 folder="Places/Airport", collide=False)
            n_glow += 1

    def flood(x, y, z, inten, radius_m, col, name, night=True):
        nonlocal n_flood
        li = spawn(unreal.PointLight, (x * 100, y * 100, z * 100), (0, 0, 0), f"AirportLight_{name}_{n_flood}")
        lc_ = li.point_light_component
        lc_.set_editor_property("intensity", inten)
        lc_.set_editor_property("attenuation_radius", radius_m * 100.0)
        lc_.set_editor_property("light_color", unreal.Color(r=col[0], g=col[1], b=col[2], a=255))
        lc_.set_editor_property("cast_shadows", False)
        lc_.set_editor_property("source_radius", 60.0)          # softer pool edge (graphics R22 N4)
        lc_.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        li.tags = [unreal.Name("NightLight")] if night else []
        li.set_folder_path("Places/Airport")
        n_flood += 1

    W = rw["width"]
    for sgn in (1, -1):
        end = sgn * rw["length"] / 2
        for k in range(12):
            la = -W / 2 - 1.5 + k * (W + 3) / 11
            x, y = rp(end + sgn * 3.0, la)                      # green threshold bar before the landing end
            glow(x, y, elev + 0.4, "ThresholdGreen", (0.15, 1.0, 0.35))
            x, y = rp(end - sgn * 1.0, la)                      # red runway-end bar
            glow(x, y, elev + 0.4, "EndRed", (1.0, 0.07, 0.03))
    # PAPI: one light per unit; on the glide path the two units nearest the runway show red, the outer two white
    papi_m = kit_meshes.get("papi")
    if papi_m:
        bb = papi_m.get_bounding_box()
        side = 1.0 if (bb.min.y + bb.max.y) > 0 else -1.0         # which way the four units run in the mesh
        for sgn in (1, -1):
            px0, py0 = rp(sgn * (rw["length"] / 2 - 300), -22)
            yw = math.radians(rw["heading_deg"] + (0 if sgn < 0 else 180))
            units = []
            for i in range(4):
                lx_, ly_ = -0.6, side * 9.0 * i
                ux, uy = px0 + lx_ * math.cos(yw) - ly_ * math.sin(yw), py0 + lx_ * math.sin(yw) + ly_ * math.cos(yw)
                units.append((abs((ux - cx) * right[0] + (uy - cy) * right[1]), ux, uy))
            units.sort()
            for j, (_, ux, uy) in enumerate(units):
                if j < 2:
                    glow(ux, uy, elev + 0.46, "PapiRed", (1.0, 0.05, 0.02), 0.35)
                else:
                    glow(ux, uy, elev + 0.46, "PapiWhite", (1.0, 0.95, 0.85), 0.35)
    # taxiway from the apron to the runway: blue edge lights on both sides, and along the apron edge
    for k in range(5):
        la = -60 + k * 9.5
        for al in (-307, -293):
            x, y = rp(al, la)
            glow(x, y, elev + 0.3, "TaxiBlue", (0.15, 0.35, 1.0))
    for k in range(18):
        a_ = -454 + k * 14.6
        if not -318 < a_ < -282:
            x, y = rp(a_, -41)
            glow(x, y, elev + 0.3, "TaxiBlue", (0.15, 0.35, 1.0))
    # apron floodlight masts (12 m) between the buildings
    lamp_air = ctx["emissive_material"](f"{mats}/M_B_FloodLamp", (1.0, 0.88, 0.7), 10.0, True)
    for al, la in ((-428, -109), (-345, -109), (-204, -109)):
        x, y = rp(al, la)
        village.put(kitc, "flood_mast", x, y, elev, rw["heading_deg"] + 90, folder="Places/Airport")
        for o_ in (-0.95, 0.0, 0.95):
            lx_, ly_ = rp(al + o_, la + 0.30)
            inst(sph_, (lx_ * 100, ly_ * 100, elev * 100 + 1185), 0, (0.3, 0.3, 0.2), [(0, lamp_air)], folder="Places/Airport", collide=False)
        flood(x, y, elev + 11.5, 5500.0, 110.0, (255, 200, 140), "Apron")   # weaker, warmer, wider fade (N4)
    # hangar: warm light from the open door onto the apron, the tower cab and the windsock lit
    x, y = rp(-262, -128)
    flood(x, y, elev + 6.0, 6000.0, 40.0, (255, 196, 130), "Hangar")
    for n_, (al_, la_, h_, li_, ra_) in enumerate(((-267.5, -148.0, 2.9, 260.0, 8.0), (-256.0, -147.5, 3.2, 200.0, 7.5), (-263.0, -141.0, 4.6, 150.0, 12.0))):      # burn by day as well: lamps over the benches at the back, a weak one in the middle
        x, y = rp(al_, la_)
        flood(x, y, elev + h_, li_, ra_, (255, 214, 165), f"HangarInside{n_ or ''}", night=False)
    x, y = rp(-478, -118)
    flood(x, y, elev + 15.0, 1500.0, 20.0, (190, 220, 255), "Tower")
    x, y = rp(rw["length"] / 2 - 260, -44)
    flood(x, y, H(x, y) + 3.0, 1500.0, 14.0, (255, 230, 200), "Windsock")
    log(f"airport dusk set: {n_glow} lamps, {n_flood} floodlights")
    keep.append((rp(-350, -100), (185, 76, rw["heading_deg"])))
    acc_ = kitc.plan["access_road"]
    for (x0_, y0_), (x1_, y1_) in zip(acc_[:-1], acc_[1:]):
        keep.append((((x0_ + x1_) / 2, (y0_ + y1_) / 2), (math.hypot(x1_ - x0_, y1_ - y0_) / 2 + 3, 6.0, math.degrees(math.atan2(y1_ - y0_, x1_ - x0_)))))
    log(f"airport placed ({count['n']} objects)")

    # ------------------------------------------------------------------ village ---
    vil = meta["pois"]["village"]["pos"]
    VX, VY = vil[0], vil[1]
    _lay0 = json.load(open(os.path.join(tools_out, "village_layout.json")))
    if "plaza" in _lay0:
        VX, VY = _lay0["plaza"]   # the plaza sits on the coast road
    bay = meta["pois"]["bays"].get("lagoon_bay", [VX - 450, VY - 600, 900])
    to_bay = math.atan2(bay[1] - VY, bay[0] - VX)
    village.village(kitc)
    keep.append(((VX, VY), (330, 330, 0)))

    # ------------------------------------------------------------------ fields, gardens, coconut groves ---
    veg_ = {n_: unreal.load_asset(f"/Game/Flight/Vegetation/Plants/{n_}") for n_ in
            ("SM_Banana_A", "SM_Banana_B", "SM_Cane", "SM_Bush_A", "SM_Bush_B", "SM_Palm_A", "SM_Palm_B", "SM_Agave", "SM_Taro_A", "SM_Taro_C")}
    village.farmland(kitc, veg_, keep)

    # ------------------------------------------------------------------ palm belt along the beaches ---
    palms_ = [veg_[n_] for n_ in ("SM_Palm_A", "SM_Palm_B") if veg_.get(n_)]
    pr = random.Random(4712)
    n_belt = 0
    lot_xy = [(l_["x"], l_["y"]) for l_ in kitc.plan["houses"]] + [tuple(q_) for s_ in kitc.plan["streets"] for q_ in s_["pts"]]
    trunks_ = [(t_[1], t_[2]) for t_ in kitc.plan["trees"]]
    for (bx0, by0, sea) in kitc.plan["palm_belt"] if palms_ else []:
        # every belt palm stands in a grove: three to seven more palms 3.5-12 m away (Henry: palm forests, five times
        # as dense as the groups of one to three before)
        spots = [(bx0, by0)]
        near_ = [q_ for q_ in trunks_ if abs(q_[0] - bx0) < 20 and abs(q_[1] - by0) < 20]      # trunks at least 4.5 m apart, crowns do not grow into each other
        if any(math.hypot(bx0 - u_, by0 - v_) < 4.5 for u_, v_ in near_):
            spots = []
        for _ in range(pr.randint(3, 6)):
            a_, r0 = pr.uniform(0, 2 * math.pi), pr.uniform(4.6, 13.0)
            qx, qy = bx0 + math.cos(a_) * r0, by0 + math.sin(a_) * r0
            if 0.8 < H(qx, qy) < 11 and all(math.hypot(qx - lx, qy - ly) > 9 for lx, ly in lot_xy) and all(math.hypot(qx - u_, qy - v_) > 4.5 for u_, v_ in near_ + spots):
                spots.append((qx, qy))
        trunks_ += spots
        for bx, by in spots:
            lean = pr.uniform(6, 22)
            # spin the crown about the trunk first, then lean the trunk towards the sea (pitch < 0 tilts +Z towards +X)
            r_ = unreal.MathLibrary.compose_rotators(unreal.Rotator(roll=0, pitch=0, yaw=pr.uniform(0, 360)),
                                                     unreal.Rotator(roll=0, pitch=-lean, yaw=sea + pr.uniform(-25, 25)))
            sc = pr.uniform(0.9, 1.3)
            inst(pr.choice(palms_), (bx * 100, by * 100, (H(bx, by) - 0.3) * 100), r_.yaw, (sc, sc, sc), folder="Places/PalmBelt",
                 collide=True, pitch=r_.pitch, roll=r_.roll)
            n_belt += 1
    log(f"palm belt: {n_belt} palms")

    # ------------------------------------------------------------------ cays (content R11.5) ---
    cr_ = random.Random(4714)
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    n_cp = n_drift = 0
    for cname, cv in meta["pois"]["cays"].items():
        ccx, ccy, crad = cv[0], cv[1], cv[2]
        land = [(ccx + math.cos(a_) * rr, ccy + math.sin(a_) * rr) for a_ in [k * 0.31 for k in range(21)] for rr in range(10, int(crad * 1.6), 9)]
        dry = [p_ for p_ in land if H(*p_) > 0.9]
        if not dry or not palms_:
            continue
        for g in range(cr_.randint(7, 11)):          # loose groups with sand between them, not a palisade
            gx_, gy_ = cr_.choice(dry)
            for _ in range(cr_.randint(2, 5)):
                px_, py_ = gx_ + cr_.uniform(-8, 8), gy_ + cr_.uniform(-8, 8)
                if H(px_, py_) < 0.7:
                    continue
                out_ = math.degrees(math.atan2(py_ - ccy, px_ - ccx))
                r_ = unreal.MathLibrary.compose_rotators(unreal.Rotator(roll=0, pitch=0, yaw=cr_.uniform(0, 360)),
                                                         unreal.Rotator(roll=0, pitch=-cr_.uniform(5, 20), yaw=out_ + cr_.uniform(-40, 40)))
                sc = cr_.uniform(0.6, 1.4)
                inst(cr_.choice(palms_), (px_ * 100, py_ * 100, (H(px_, py_) - 0.3) * 100), r_.yaw, (sc, sc, sc), folder="Places/Cays",
                     collide=True, pitch=r_.pitch, roll=r_.roll)
                n_cp += 1
        # the postcard palm: at the shore, leaning far out over the water
        shore = [p_ for p_ in land if 0.5 < H(*p_) < 0.9]
        if shore:
            px_, py_ = cr_.choice(shore)
            out_ = math.degrees(math.atan2(py_ - ccy, px_ - ccx))
            r_ = unreal.MathLibrary.compose_rotators(unreal.Rotator(roll=0, pitch=0, yaw=cr_.uniform(0, 360)),
                                                     unreal.Rotator(roll=0, pitch=-34, yaw=out_))
            inst(palms_[0], (px_ * 100, py_ * 100, (H(px_, py_) - 0.4) * 100), r_.yaw, (1.1, 1.1, 1.1), folder="Places/Cays",
                 collide=True, pitch=r_.pitch, roll=r_.roll)
            n_cp += 1
        # driftwood logs and washed-up crates on the beach
        beach = [p_ for p_ in land if 0.25 < H(*p_) < 1.0]
        for _ in range(cr_.randint(4, 8) if beach else 0):
            px_, py_ = cr_.choice(beach)
            if cr_.random() < 0.6:
                inst(cyl_, (px_ * 100, py_ * 100, (H(px_, py_) + 0.12) * 100), cr_.uniform(0, 360), (0.28, 0.28, cr_.uniform(1.5, 3.5)) ,
                     [(0, M("M_WoodDark"))], folder="Places/Cays", pitch=90.0, roll=cr_.uniform(0, 360))
            else:
                s_ = cr_.uniform(0.5, 0.9)
                inst(cube, (px_ * 100, py_ * 100, (H(px_, py_) + s_ * 0.35) * 100), cr_.uniform(0, 360), (s_, s_ * 0.8, s_ * 0.7),
                     [(0, M("M_Wood"))], folder="Places/Cays", roll=cr_.uniform(-12, 12))
            n_drift += 1
    log(f"cays: {n_cp} palms in groups, {n_drift} pieces of driftwood and crates")

    # ------------------------------------------------------------------ harbour ---
    # walk from the village centre towards the bay until the water starts, then build the pier out
    x, y = VX, VY
    for _ in range(400):
        if H(x, y) < 0.0:
            break
        x += math.cos(to_bay) * 4
        y += math.sin(to_bay) * 4
    village.harbour(kitc, x, y, to_bay)

    # waterfall: terrain (basin, brook, channel above the lip) from Tools/make_island.py, water meshes fitted to it by
    # Tools/build_waterfall.py (origin = the POI at sea level, world axes)
    wf = meta["pois"].get("waterfall")
    wf_dir = os.path.join(tools_out, "waterfall")
    if wf and "brook" in wf and os.path.isdir(wf_dir) and "pool_material" in ctx:
        wx, wy = wf["pos"][0], wf["pos"][1]
        (e0x, e0y), (e1x, e1y) = wf["edge"]
        nx_, ny_ = e1x - e0x, e1y - e0y                       # from the cliff edge down the valley
        nrm_ = math.degrees(math.atan2(ny_, nx_))
        pool_z = wf["pool_z"]
        wmesh = ctx["import_folder"](wf_dir, "/Game/Flight/Waterfall")
        m_fall, m_still, m_flow = ctx["waterfall_material"](), ctx["pool_material"](False), ctx["pool_material"](True)
        for name_, mesh_ in sorted(wmesh.items()):
            if "Rock" in name_:
                continue
            a = spawn(unreal.StaticMeshActor, (wx * 100, wy * 100, 0), (0, 0, 0), name_)
            c_ = a.static_mesh_component
            c_.set_static_mesh(mesh_)
            c_.set_material(0, m_fall if "Fall" in name_ else m_still if "Pool" in name_ else m_flow)
            c_.set_collision_profile_name("NoCollision")
            c_.set_editor_property("cast_shadow", False)
            # draw order of the see-through layers: pool, brook, falling water, spray
            c_.set_editor_property("translucency_sort_priority", 2 if "Fall" in name_ else 0 if "Pool" in name_ else 1)
            a.set_folder_path("Places/Waterfall")
            if "Pool" in name_:
                a.tags = [unreal.Name("Ocean")]
        if "mist_material" in ctx:
            # rising spray: cards at different angles, so it has a body from every side (distance from the edge, along it,
            # turn, width, height)
            m_mist = ctx["mist_material"]()
            plane = unreal.load_asset("/Engine/BasicShapes/Plane")
            for k_, (n_, a_, turn_, w_, h_) in enumerate(((5.0, 0.0, 0, 15.0, 17.0), (6.5, -2.5, 38, 12.0, 13.0),
                                                          (7.0, 2.5, -42, 12.0, 14.0), (9.0, 0.5, 8, 18.0, 9.0))):
                gx_, gy_ = e0x + nx_ * n_ - ny_ * a_, e0y + ny_ * n_ + nx_ * a_
                a = spawn(unreal.StaticMeshActor, (gx_ * 100, gy_ * 100, (pool_z - 1.0 + h_ / 2) * 100), (90.0, nrm_ + turn_, 0), f"WaterfallMist_{k_}")
                c_ = a.static_mesh_component
                c_.set_static_mesh(plane)
                a.set_actor_scale3d(unreal.Vector(h_, w_, 1))
                c_.set_material(0, m_mist)
                c_.set_collision_profile_name("NoCollision")
                c_.set_editor_property("cast_shadow", False)
                c_.set_editor_property("translucency_sort_priority", 3)
                a.set_folder_path("Places/Waterfall")
        # rocks of the cliff, the pool and the brook: Content/Python/rocks.py (stage rocks)
        log(f"waterfall: {len(wmesh)} meshes, lip {wf['lip_z']:.1f} m, pool {pool_z:.1f} m, brook {len(wf['brook'])} points")
        # no trees in the basin, the brook and the channel, and a free view down the valley
        keep.append(((e0x + nx_ * 18, e0y + ny_ * 18), (24, 21, nrm_)))
        for pts_, half_ in ((wf["brook"], 5), (wf["top_stream"], 6)):
            for k_ in range(0, len(pts_) - 1, 4):
                q0, q1 = pts_[k_], pts_[min(k_ + 4, len(pts_) - 1)]
                d_ = math.hypot(q1[0] - q0[0], q1[1] - q0[1])
                keep.append((((q0[0] + q1[0]) / 2, (q0[1] + q1[1]) / 2),
                             (d_ / 2 + 2, half_, math.degrees(math.atan2(q1[1] - q0[1], q1[0] - q0[0])))))
        hd_ = math.radians(wf.get("heading_deg", 238.0))
        dx_, dy_ = math.cos(hd_), math.sin(hd_)
        keep.append(((wx + dx_ * 40, wy + dy_ * 40), (50, 18, math.degrees(hd_))))

    # lighthouse
    lh = meta["pois"].get("lighthouse")
    if lh:
        meshes["lighthouse"] = landmarks.load(["egg_lighthouse"]).get("egg_lighthouse") or meshes.get("lighthouse")
        lh_ = place("lighthouse", lh["pos"][0], lh["pos"][1], 0, z=H(lh["pos"][0], lh["pos"][1]) - 0.2, variant=False, label="Lighthouse")
        if lh_:
            lh_.static_mesh_component.set_editor_property("receives_decals", False)
    try:
        keep += build_eggs(ctx, H, place, rp, log) or []
        dress_eggs(H, meta, inst, batches, log, kitc)
    except Exception:  # noqa: BLE001
        import traceback
        log("eggs FAILED: " + traceback.format_exc())
    # life anchors (Source/SpeedSeatFlight/FlightLife.cpp): boats, bird flocks, dolphins
    try:
        life = ctx["import_folder"](os.path.join(tools_out, "life"), "/Game/Flight/Life")
        LIFE_COL = {"M_GullWhite": ((0.92, 0.92, 0.9), 0.6), "M_GullGrey": ((0.55, 0.57, 0.6), 0.6), "M_Frigate": ((0.06, 0.06, 0.07), 0.6),
                    "M_Beak": ((0.9, 0.7, 0.1), 0.5), "M_Dolphin": ((0.35, 0.4, 0.45), 0.3)}
        life_mats = {}
        for nm, mesh in life.items():
            for i, sm in enumerate(mesh.static_materials):
                slot = str(sm.material_slot_name).split(".")[0]
                if slot == "M_Wake":
                    if "wake" not in life_mats:
                        life_mats["wake"] = ctx["wake_material"]()
                    mesh.set_material(i, life_mats["wake"])
                else:
                    if slot not in life_mats:
                        c, r = LIFE_COL.get(slot, ((0.6, 0.6, 0.6), 0.6))
                        life_mats[slot] = simple_material(f"{mats}/M_L_{slot[2:]}", c, r)
                    mesh.set_material(i, life_mats[slot])
            unreal.EditorAssetLibrary.save_loaded_asset(mesh)

        def anchor(x, y, z, tag):
            a = spawn(unreal.TargetPoint, (x * 100, y * 100, z * 100), (0, 0, 0), f"Life_{tag.split(':')[0]}_{count['n']}")
            a.tags = [unreal.Name(tag)]
            a.set_folder_path("Places/Life")
            count["n"] += 1

        bays = meta["pois"]["bays"]
        anchor(bays["lagoon_bay"][0], bays["lagoon_bay"][1], 0, "LifeBoats:5:420")
        anchor(bays["south_bay"][0] - 200, bays["south_bay"][1], 0, "LifeBoats:3:380")
        anchor(bays["north_bay"][0] + 500, bays["north_bay"][1], 0, "LifeBoats:3:600")
        anchor(-4500, -3800, 0, "LifeBoats:2:900")
        for nm_, c in meta["pois"]["cays"].items():
            anchor(c[0], c[1], 0, "LifeBirds:9:110:35:gull")
        anchor(x, y, 0, "LifeBirds:8:150:30:gull")                               # harbour
        anchor(400, 3600, 0, "LifeBirds:6:300:90:frigate")                       # cliffs / sea arch
        vc = meta["pois"]["volcano_crater"]["pos"]
        anchor(vc[0], vc[1], vc[2], "LifeBirds:5:400:120:frigate")
        anchor(-3600, -2200, 0, "LifeDolphins:4:300")
        anchor(1200, 4700, 0, "LifeDolphins:3:300")
        log("life anchors placed")
    except Exception:  # noqa: BLE001
        import traceback
        log("life FAILED: " + traceback.format_exc())
    flush_batches()
    log(f"places: {count['n']} objects")
    return keep
