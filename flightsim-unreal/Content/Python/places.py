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


def build_eggs(ctx, H, place_fn, rp, log):
    """22 easter eggs: 13 from the Godot version + 9 new. Tags are read by AFlightEggs (C++)."""
    spawn, simple_material, mats, meta = ctx["spawn"], ctx["simple_material"], ctx["mats"], ctx["meta"]
    meshes = ctx["import_folder"](os.path.join(ctx["tools_out"], "eggs"), "/Game/Flight/Eggs")
    cache = {}

    def mat_for(slot):
        if slot in cache:
            return cache[slot]
        if slot.startswith("M_Rb") and "glow_material" in ctx:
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

    P = meta["pois"]
    cays = P["cays"]
    # --- the 13 from Godot ---
    egg("egg_wreck", -2820, -2920, -2.2, 40, "santa_maria", "Wrack der Santa Maria", 130, 80, roll=14, pitch=-4)
    sk = cays["skull_cay"]
    egg("egg_pirate_camp", sk[0] + 30, sk[1] + 20, H(sk[0] + 30, sk[1] + 20) + 0.05, 125, collide=False, scale=1.5)
    egg("egg_galleon", sk[0] + 210, sk[1] + 170, 0.0, 125, "pirates", "Piratenversteck auf Skull Cay", 260, 150, scale=2.2)
    vc = P["volcano_crater"]["pos"]
    lx, ly = vc[0] - 0.62 * 950, vc[1] - 0.62 * 950
    rwc = meta["runway"]["center"]
    face = math.degrees(math.atan2(rwc[1] - ly, rwc[0] - lx)) + 180.0   # readable from the runway (the text mesh faces -X)
    if "letters" in P:                       # on the levelled terrace from make_island, turned closer to the contour
        lx, ly = P["letters"]["pos"][0], P["letters"]["pos"][1]
        face = P["letters"]["face_deg"]
    lz = min(H(lx + math.cos(math.radians(face + 90)) * d_, ly + math.sin(math.radians(face + 90)) * d_) for d_ in range(-120, 121, 20))
    egg("egg_letters", lx, ly, lz - 2, face, "letters", "SpeedSeat-Schriftzug am Vulkan", 320, 280, scale=1.6)
    egg_keep.append(((lx, ly), (60, 200, face)))
    tc = cays["throne_cay"]
    egg("egg_throne", tc[0], tc[1], H(tc[0], tc[1]) + 0.2, 200, "throne", "Thron der Geschwindigkeit", 110, 100)
    tu = cays["turtle_cay"]
    egg("egg_turtle", tu[0] + 170, tu[1], -0.4, 0, "big_shelly", "Big Shelly, die Riesenschildkroete", 140, 80, anim="circle:70:95")
    ca = cays["castaway_cay"]
    egg("egg_hello_pilot", ca[0], ca[1], H(ca[0], ca[1]) + 0.05, 0, "castaway", "Gestrandet: HELLO PILOT", 110, 150, collide=False)
    egg("egg_bottle", 2500, -900, 0.0, 30, "bottle", "Flaschenpost", 60, 40, anim="bob", collide=False)
    egg("egg_duck", -2700, 820, 0.0, 70, "duck", "Die Riesen-Gummiente", 140, 90, anim="bob", scale=3.0)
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
    # the Electra rests on the sand in ~2 m of water off Hammock Cay: belly on the ground, cabin roof, tail and one
    # wing above the surface (main critic R20: it floated on top)
    ex_, ey_ = hc[0] - 120, hc[1] - 160
    for k in range(500):
        a_, r_ = k * 2.399, 60 + k * 0.6
        tx_, ty_ = hc[0] + math.cos(a_) * r_, hc[1] + math.sin(a_) * r_
        if all(-2.3 < H(tx_ + math.cos(math.radians(60)) * t_, ty_ + math.sin(math.radians(60)) * t_) < -1.6 for t_ in (-5, 0, 5)):
            ex_, ey_ = tx_, ty_
            break
    egg("egg_electra", ex_, ey_, H(ex_, ey_) - 0.3, 60, "electra", "Die verschollene Electra", 130, 80, roll=-15, pitch=-9)
    kx, ky = 1500, 5300
    egg("egg_kraken_head", kx, ky, 0.0, 270, "kraken", "Der Krake", 240, 130, scale=1.4)
    for k in range(8):
        a = 2 * math.pi * k / 8
        egg("egg_tentacle_boat" if k == 2 else "egg_tentacle", kx + math.cos(a) * 6, ky + math.sin(a) * 6, -0.5, math.degrees(a),
            anim=f"tentacle:{k * 0.8:.1f}", collide=False, scale=1.5)
    egg("egg_ufo", vc[0], vc[1], vc[2] + 90, 0, "ufo", "UFO ueber dem Krater (nur nachts)", 320, 400, anim="spin", night=True, collide=False)
    # --- new in Unreal ---
    sa = P["sea_arch"]["pos"]
    egg("egg_sea_arch", sa[0], sa[1], 0, P["sea_arch"]["heading_deg"], "sea_arch", "Durchflug: Ojo del Diablo", 45, 70)
    rx_, ry_ = next(((1250 + math.cos(k * 2.4) * k * 6, 2050 + math.sin(k * 2.4) * k * 6) for k in range(300) if H(1250 + math.cos(k * 2.4) * k * 6, 2050 + math.sin(k * 2.4) * k * 6) > 40), (1250, 2050))
    egg("egg_ruin", rx_, ry_, H(rx_, ry_) - 0.5, 20, "ruin", "Taino-Tempelruine im Dschungel", 130, 110)
    egg_keep.append(((rx_, ry_), (45, 45, 20)))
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
        egg("egg_catalina", cat[0], cat[1], H(*cat) - 0.6, 300, "catalina", "Versunkene Catalina in der Lagune", 120, 60, roll=6, collide=False)
    hx, hy = rp(-262, -128)
    egg("egg_f1", hx - 3, hy + 2, meta["runway"]["elevation"] + 0.05, meta["runway"]["heading_deg"] + 90, "f1", "F1-Bolide im Hangar", 70, 40)
    vil = P["village"]["pos"]
    cx_, cy_ = vil[0] - 0.38 * 520, vil[1] + 0.93 * 520
    egg("egg_cane_logo", cx_, cy_, H(cx_, cy_) + 0.25, -68, "cane_logo", "SpeedSeat im Zuckerrohrfeld", 260, 600, collide=False)
    egg("egg_hammock", hc[0], hc[1], H(hc[0], hc[1]) + 0.1, 30, "hammock", "Nicht stoeren: Pilot in der Haengematte", 70, 60)
    egg("egg_shark_fin", ca[0] + 90, ca[1], 0.0, 0, "shark", "Haifischflosse um Castaway Cay", 130, 60, anim="circle:90:40", collide=False)
    ob = P["observatory_hill"]["pos"]
    egg("egg_observatory", ob[0], ob[1], H(ob[0], ob[1]) - 0.3, 135, "observatory", "Sternwarte auf dem Nordhuegel", 110, 100)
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
        egg("egg_ring", bx, by, best[0] + 6, math.degrees(math.atan2(dy, dx)), "canyon_race" if last else None,
            "Schlucht-Rennen geschafft" if last else None, 40, 70, collide=False, scale=1.4)
    log(f"easter eggs: {n['eggs']} objects")
    json.dump(eggs_out, open(os.path.join(ctx["tools_out"], "eggs_placed.json"), "w"), indent=1)
    log(f"eggs placed: {len(eggs_out)} with an id")
    return egg_keep


def build(ctx):
    spawn, simple_material, log, mats = ctx["spawn"], ctx["simple_material"], ctx["log"], ctx["mats"]
    meta, tools_out = ctx["meta"], ctx["tools_out"]
    H = Height(os.path.join(tools_out, "island_height.r16"), meta["size"], meta["spacing_m"], meta["z_scale"])
    kit = json.load(open(os.path.join(tools_out, "buildings", "kit.json")))
    meshes = ctx["import_folder"](os.path.join(tools_out, "buildings"), "/Game/Flight/Buildings")
    rnd = random.Random(1492)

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
            for i, m_ in b["mats"]:
                comp.set_material(i, m_)
            if not b["collide"]:
                comp.set_collision_profile_name("NoCollision")
            # small village life is invisible from a few hundred metres: cull it there (Niedrig cost 1.6 ms otherwise)
            cull_m = {"person_walk": 450, "person_stand": 450, "chicken": 150, "laundry_line": 400}.get(b["mesh"].get_name())
            # field crops and garden plants: invisible as single plants beyond ~700 m, the painted soil carries the
            # fields there (main critic R21: Niedrig village above 8 ms)
            cull_m = cull_m or {"Places/Fields": 700, "Places/Gardens": 600}.get(b["folder"])
            if cull_m:
                comp.set_cull_distances(int(cull_m * 0.85 * 100), int(cull_m * 100))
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

    face_rwy = rw["heading_deg"] + 90.0  # building front towards the runway (buildings stand on its left)
    for nm, al, la in (("terminal", -380, -128), ("hangar", -262, -128), ("tower", -478, -118)):
        x, y = rp(al, la)
        place(nm, x, y, face_rwy, z=elev - 0.05, variant=False)
    x, y = rp(-345, -48)
    place("fuel_truck", x, y, rw["heading_deg"] + 20, z=elev)
    # parked Cessnas on the apron
    parts = [("SM_Cessna_Airframe", (0, 0, 0)), ("SM_Cessna_Propeller", (236, 0, 0)), ("SM_Cessna_FlapL", (-55.29, -187.5, 112.08)),
             ("SM_Cessna_FlapR", (-55.29, 187.5, 112.08)), ("SM_Cessna_AileronL", (-40.59, -417.5, 118.91)), ("SM_Cessna_AileronR", (-40.59, 417.5, 118.91)),
             ("SM_Cessna_Elevator", (-533, 0, 30)), ("SM_Cessna_Rudder", (-516.1, 0, 36))]
    for k, (al, la, yaw) in enumerate(((-445, -80, -90), (-430, -80, -90), (-415, -80, -90), (-398, -78, -70), (-360, -82, -110), (-320, -86, -95))):
        x, y = rp(al, la)
        yawd = rw["heading_deg"] + yaw
        cyw, syw = math.cos(math.radians(yawd)), math.sin(math.radians(yawd))
        for pn, off in parts:
            pm = unreal.load_asset(f"/Game/Flight/Cessna/{pn}")
            if not pm:
                continue
            ox, oy = off[0] * cyw - off[1] * syw, off[0] * syw + off[1] * cyw
            inst(pm, (x * 100 + ox, y * 100 + oy, elev * 100 + 110 + off[2]), yawd, folder="Places/Airport")
    # windsock beside the runway, pointing downwind (trade wind from the east -> sock points west)
    x, y = rp(rw["length"] / 2 - 260, -48)
    place("windsock", x, y, 180.0, z=H(x, y), variant=False, label="Windsock")
    # PAPI on the left of both touchdown zones, runway edge lights
    for sgn in (1, -1):
        x, y = rp(sgn * (rw["length"] / 2 - 300), -22)
        place("papi", x, y, rw["heading_deg"] + (0 if sgn < 0 else 180), z=elev, variant=False)
    n_l = int(rw["length"] / 60)
    for i in range(n_l + 1):
        al = -rw["length"] / 2 + i * rw["length"] / n_l
        for la in (-rw["width"] / 2 - 1.5, rw["width"] / 2 + 1.5):
            x, y = rp(al, la)
            place("runway_light", x, y, 0, z=elev, variant=False)
            if "lamp_glow_material" in ctx:
                inst(unreal.load_asset("/Engine/BasicShapes/Sphere"), (x * 100, y * 100, elev * 100 + 41), 0, (0.2, 0.2, 0.2),
                     [(0, ctx["lamp_glow_material"](f"{mats}/M_B_RunwayGlow", (1.0, 0.93, 0.75)))], folder="Places/Airport", collide=False)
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

    def flood(x, y, z, inten, radius_m, col, name):
        nonlocal n_flood
        li = spawn(unreal.PointLight, (x * 100, y * 100, z * 100), (0, 0, 0), f"AirportLight_{name}_{n_flood}")
        lc_ = li.point_light_component
        lc_.set_editor_property("intensity", inten)
        lc_.set_editor_property("attenuation_radius", radius_m * 100.0)
        lc_.set_editor_property("light_color", unreal.Color(r=col[0], g=col[1], b=col[2], a=255))
        lc_.set_editor_property("cast_shadows", False)
        lc_.set_editor_property("source_radius", 60.0)          # softer pool edge (graphics R22 N4)
        lc_.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        li.tags = [unreal.Name("NightLight")]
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
    papi_m = meshes.get("papi")
    if papi_m:
        bb = papi_m.get_bounding_box()
        side = 1.0 if (bb.min.y + bb.max.y) > 0 else -1.0         # which way the four units run in the mesh
        for sgn in (1, -1):
            px0, py0 = rp(sgn * (rw["length"] / 2 - 300), -22)
            yw = math.radians(rw["heading_deg"] + (0 if sgn < 0 else 180))
            units = []
            for i in range(4):
                lx_, ly_ = 0.6, side * 9.0 * i
                ux, uy = px0 + lx_ * math.cos(yw) - ly_ * math.sin(yw), py0 + lx_ * math.sin(yw) + ly_ * math.cos(yw)
                units.append((abs((ux - cx) * right[0] + (uy - cy) * right[1]), ux, uy))
            units.sort()
            for j, (_, ux, uy) in enumerate(units):
                if j < 2:
                    glow(ux, uy, elev + 0.3, "PapiRed", (1.0, 0.05, 0.02), 0.35)
                else:
                    glow(ux, uy, elev + 0.3, "PapiWhite", (1.0, 0.95, 0.85), 0.35)
    # taxiway from the apron to the runway: blue edge lights on both sides, and along the apron edge
    for k in range(5):
        la = -60 + k * 9.5
        for al in (-307, -293):
            x, y = rp(al, la)
            glow(x, y, elev + 0.3, "TaxiBlue", (0.15, 0.35, 1.0))
    for k in range(12):
        x, y = rp(-470 + k * 14, -60)
        glow(x, y, elev + 0.3, "TaxiBlue", (0.15, 0.35, 1.0))
    # apron floodlight masts (12 m) between the buildings
    lamp_air = ctx["emissive_material"](f"{mats}/M_B_FloodLamp", (1.0, 0.88, 0.7), 10.0, True)
    for al, la in ((-430, -100), (-330, -100), (-215, -100)):
        x, y = rp(al, la)
        inst(cyl_, (x * 100, y * 100, elev * 100 + 600), 0, (0.18, 0.18, 12.0), [(0, M("M_Metal"))], folder="Places/Airport")
        inst(sph_, (x * 100, y * 100, elev * 100 + 1220), 0, (0.6, 0.6, 0.35), [(0, lamp_air)], folder="Places/Airport", collide=False)
        flood(x, y, elev + 11.5, 5500.0, 110.0, (255, 200, 140), "Apron")   # weaker, warmer, wider fade (N4)
    # hangar: warm light from the open door onto the apron, the tower cab and the windsock lit
    x, y = rp(-262, -110)
    flood(x, y, elev + 6.0, 6000.0, 40.0, (255, 196, 130), "Hangar")
    x, y = rp(-262, -124)
    flood(x, y, elev + 7.0, 4000.0, 25.0, (255, 220, 180), "HangarInside")
    x, y = rp(-478, -118)
    flood(x, y, elev + 15.0, 1500.0, 20.0, (190, 220, 255), "Tower")
    x, y = rp(rw["length"] / 2 - 260, -44)
    flood(x, y, H(x, y) + 3.0, 1500.0, 14.0, (255, 230, 200), "Windsock")
    log(f"airport dusk set: {n_glow} lamps, {n_flood} floodlights")
    # fence along the apron side
    for i in range(14):
        x, y = rp(-560 + i * 20, -160)
        place("fence", x, y, rw["heading_deg"], variant=False)
    keep.append((rp(-380, -110), (190, 80, rw["heading_deg"])))
    log(f"airport placed ({count['n']} objects)")

    # ------------------------------------------------------------------ village ---
    vil = meta["pois"]["village"]["pos"]
    VX, VY = vil[0], vil[1]
    _lay0 = json.load(open(os.path.join(tools_out, "village_layout.json")))
    if "plaza" in _lay0:
        VX, VY = _lay0["plaza"]   # the plaza sits on the coast road
    bay = meta["pois"]["bays"].get("lagoon_bay", [VX - 450, VY - 600, 900])
    to_bay = math.atan2(bay[1] - VY, bay[0] - VX)
    occupied = []

    def free(x, y, r):
        for ox, oy, orr in occupied:
            if (x - ox) ** 2 + (y - oy) ** 2 < (r + orr) ** 2:
                return False
        return True

    def flat(x, y, sx, sy, yaw):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        hs = []
        for dx in (-sx / 2, 0, sx / 2):
            for dy in (-sy / 2, 0, sy / 2):
                hs.append(H(x + dx * c - dy * s, y + dx * s + dy * c))
        return min(hs), max(hs)

    roads = []
    plaza_r = 31.0
    # plaza: church, market, shops around it
    def put(name, x, y, yaw, min_h=1.6, slack=2.8):
        sx, sy = kit[name]["size"]
        r = math.hypot(sx, sy) / 2
        if not free(x, y, r):
            return False
        lo, hi = flat(x, y, sx, sy, yaw)
        if lo < min_h or hi - lo > slack:
            return False
        place(name, x, y, yaw, z=lo - 0.15)
        occupied.append((x, y, r))
        return True

    put("church", VX + math.cos(to_bay + math.pi) * (plaza_r + 14), VY + math.sin(to_bay + math.pi) * (plaza_r + 14), math.degrees(to_bay), slack=4)
    put("market", VX + math.cos(to_bay + math.pi / 2) * (plaza_r + 6), VY + math.sin(to_bay + math.pi / 2) * (plaza_r + 6), math.degrees(to_bay - math.pi / 2), slack=3.5)
    occupied.append((VX, VY, plaza_r))

    # house lots along the streets painted into the colour map (Tools/make_island.py -> village_layout.json)
    lay = json.load(open(os.path.join(tools_out, "village_layout.json")))
    garden_meshes = [m_ for m_ in (unreal.load_asset(f"/Game/Flight/Vegetation/{n_}") for n_ in
                     ("SM_Palm_A", "SM_Palm_C", "SM_Banana_A", "SM_Banana_B", "SM_Bougainvillea", "SM_Bush_A", "SM_Palm_B", "SM_Palm_A", "SM_Bougainvillea", "SM_Banana_A", "SM_FlameTree")) if m_]
    centre_types = ["house_colonial", "shop", "house_two", "house_colonial", "shop", "hotel", "house_two"]
    normal_types = ["house_small"] * 5 + ["house_cottage"] * 4 + ["house_two"] * 3 + ["house_stilt"] * 2 + ["house_colonial"]
    coast_types = ["house_stilt", "hut_fisher", "hut_fisher", "house_cottage", "house_stilt"]
    edge_types = ["warehouse", "distillery", "school", "gas_station"]
    placed_special = set()
    houses = 0
    lots = lay["lots"]
    rnd.shuffle(lots)
    lots.sort(key=lambda l: l["d"])
    for lot in lots:
        d, hg = lot["d"], lot["h"]
        if d < 110:
            pool = centre_types
        elif hg < 3.8:
            pool = coast_types
        elif d > 170 and len(placed_special) < len(edge_types) and rnd.random() < 0.3:
            pool = [t_ for t_ in edge_types if t_ not in placed_special]
        else:
            pool = normal_types
        name = rnd.choice(pool)
        if name == "hotel" and "hotel" in placed_special:
            name = "house_two"
        if put(name, lot["x"], lot["y"], lot["yaw"] + rnd.uniform(-4, 4), slack=3.2):
            houses += 1
            # garden: palms, flowering trees, bananas around the house
            sx_, sy_ = kit[name]["size"]
            rr = math.hypot(sx_, sy_) / 2
            # street props: a parked car, a water tank, a picket fence
            yawr = math.radians(lot["yaw"])
            fx, fy = math.cos(yawr), math.sin(yawr)            # towards the street
            if rnd.random() < 0.3 and "car" in meshes:
                cxp, cyp = lot["x"] + fx * (sx_ / 2 + 3.5) - fy * 3.0, lot["y"] + fy * (sx_ / 2 + 3.5) + fx * 3.0
                place("car", cxp, cyp, lot["yaw"] + 90 + rnd.choice((0, 180)), z=H(cxp, cyp))
            if rnd.random() < 0.35 and "water_tank" in meshes:
                txp, typ = lot["x"] - fx * (sx_ / 2 + 1.5) + fy * (sy_ / 2 - 1.0), lot["y"] - fy * (sx_ / 2 + 1.5) - fx * (sy_ / 2 - 1.0)
                place("water_tank", txp, typ, lot["yaw"], z=H(txp, typ) - 0.1, variant=False)
            if rnd.random() < 0.4 and "fence_garden" in meshes:
                fxp, fyp = lot["x"] + fx * (sx_ / 2 + 1.2), lot["y"] + fy * (sx_ / 2 + 1.2)
                place("fence_garden", fxp, fyp, lot["yaw"], z=H(fxp, fyp) - 0.05, variant=False)
            for _ in range(rnd.randint(1, 3)):
                a_ = rnd.uniform(0, 2 * math.pi)
                gx, gy = lot["x"] + math.cos(a_) * (rr + 2.5), lot["y"] + math.sin(a_) * (rr + 2.5)
                pm = garden_meshes[rnd.randrange(len(garden_meshes))] if garden_meshes else None
                if pm and free(gx, gy, 1.5):
                    yw_ = rnd.uniform(0, 360)
                    sc_ = rnd.uniform(0.8, 1.2)
                    inst(pm, (gx * 100, gy * 100, H(gx, gy) * 100 - 20), yw_, (sc_, sc_, sc_), folder="Places/Gardens")
            if name in edge_types or name == "hotel":
                placed_special.add(name)
        if houses >= 190:
            break
    log(f"village: {houses} buildings on {len(lots)} lots")
    # street lamps: a post with a glowing lamp, and a point light that the day/night cycle switches on
    lamp_m = ctx["emissive_material"](f"{mats}/M_B_StreetLamp", (1.0, 0.78, 0.45), 8.0, True)
    post_m = M("M_Metal")
    cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
    sph = unreal.load_asset("/Engine/BasicShapes/Sphere")
    nl = 0
    for st in lay["streets"]:
        for k in range(0, len(st), 7):
            sx_, sy_ = st[k]
            lx, ly = sx_ + 4.2, sy_ + 4.2
            if not free(lx, ly, 1.0):
                continue
            gz = H(lx, ly)
            inst(cyl, (lx * 100, ly * 100, gz * 100 + 250), 0, (0.12, 0.12, 5.0), [(0, post_m)], folder="Places/Lamps")
            inst(sph, (lx * 100, ly * 100, gz * 100 + 500), 0, (0.35, 0.35, 0.35), [(0, lamp_m)], folder="Places/Lamps", collide=False)
            li = spawn(unreal.PointLight, (lx * 100, ly * 100, gz * 100 + 470), (0, 0, 0), f"LampLight_{nl}")
            lc_ = li.point_light_component
            lc_.set_editor_property("intensity", 700.0)
            lc_.set_editor_property("attenuation_radius", 3000.0)        # wider, softer fade (graphics R24: hard pools on Niedrig)
            lc_.set_editor_property("source_radius", 40.0)
            lc_.set_editor_property("light_color", unreal.Color(r=255, g=190, b=120, a=255))
            lc_.set_editor_property("cast_shadows", False)
            lc_.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
            li.tags = [unreal.Name("NightLight")]
            li.set_folder_path("Places/Lamps")
            occupied.append((lx, ly, 1.0))
            nl += 1
    log(f"street lamps: {nl}")
    keep.append(((VX, VY), (330, 330, 0)))

    # ------------------------------------------------------------------ fields, gardens, coconut groves ---
    veg_ = {n_: unreal.load_asset(f"/Game/Flight/Vegetation/{n_}") for n_ in
            ("SM_Banana_A", "SM_Banana_B", "SM_Cane", "SM_Bush_A", "SM_Bush_B", "SM_Palm_A", "SM_Palm_B", "SM_Agave")}
    fr = random.Random(4711)
    n_plants = n_fence = 0
    for f_ in lay.get("fields", []):
        c_, s_ = math.cos(math.radians(f_["yaw"])), math.sin(math.radians(f_["yaw"]))

        def at(a, b):
            return f_["x"] + a * c_ - b * s_, f_["y"] + a * s_ + b * c_
        crop = f_["crop"]
        # rows along the long side: (row spacing, plant spacing, meshes, scale range, sink)
        spec = {"banana": (3.6, 3.2, ("SM_Banana_A", "SM_Banana_B"), (0.8, 1.15), 0.2),
                "cane": (1.7, 1.3, ("SM_Cane",), (0.85, 1.15), 0.1),
                "garden": (1.4, 1.2, ("SM_Bush_A", "SM_Bush_B", "SM_Agave"), (0.25, 0.4), 0.05),
                "coco": (8.0, 8.0, ("SM_Palm_A", "SM_Palm_B"), (0.8, 1.1), 0.3)}[crop]
        rows, step, names, (s0, s1), sink = spec
        meshes_ = [veg_[n_] for n_ in names if veg_.get(n_)]
        if not meshes_:
            continue
        b = -f_["sy"] / 2 + rows / 2
        while b < f_["sy"] / 2 - rows / 4:
            a = -f_["sx"] / 2 + step / 2 + fr.uniform(0, step * 0.3)
            while a < f_["sx"] / 2 - step / 4:
                if fr.random() < 0.93:                             # a few gaps in every row
                    jx = fr.uniform(-1.5, 1.5) if crop == "coco" else fr.uniform(-0.15, 0.15)
                    px, py = at(a + jx, b + (fr.uniform(-1.5, 1.5) if crop == "coco" else 0.0))
                    sc = fr.uniform(s0, s1)
                    inst(fr.choice(meshes_), (px * 100, py * 100, (H(px, py) - sink) * 100), fr.uniform(0, 360), (sc, sc, sc),
                         folder="Places/Fields", collide=crop in ("banana", "coco"))
                    n_plants += 1
                a += step
            b += rows
        # a fence on three sides of the banana fields and gardens, the side to the track stays open
        if crop in ("banana", "garden") and "fence" in meshes:
            for (a0, b0, yaw_off, length) in ((0, -f_["sy"] / 2 - 0.8, 0, f_["sx"]), (0, f_["sy"] / 2 + 0.8, 0, f_["sx"]),
                                              (-f_["sx"] / 2 - 0.8, 0, 90, f_["sy"])):
                px, py = at(a0, b0)
                inst(meshes["fence"], (px * 100, py * 100, (H(px, py) - 0.05) * 100), f_["yaw"] + yaw_off, (length / 20.0, 1.0, 1.0),
                     folder="Places/Fields", collide=False)
                n_fence += 1
        keep.append(((f_["x"], f_["y"]), (f_["sx"] / 2 + 3, f_["sy"] / 2 + 3, f_["yaw"])))
    log(f"village fields: {len(lay.get('fields', []))}, {n_plants} plants, {n_fence} fence sides")

    # ------------------------------------------------------------------ palm belt along the beaches ---
    palms_ = [veg_[n_] for n_ in ("SM_Palm_A", "SM_Palm_B") if veg_.get(n_)]
    pr = random.Random(4712)
    n_belt = 0
    lot_xy = [(l_["x"], l_["y"]) for l_ in lay.get("lots", [])]
    for (bx0, by0, sea) in lay.get("palm_belt", []) if palms_ else []:
        # every belt palm stands in a grove: three to seven more palms 3.5-12 m away (Henry: palm forests, five times
        # as dense as the groups of one to three before)
        spots = [(bx0, by0)]
        for _ in range(pr.randint(3, 7)):
            a_, r0 = pr.uniform(0, 2 * math.pi), pr.uniform(3.5, 12.0)
            qx, qy = bx0 + math.cos(a_) * r0, by0 + math.sin(a_) * r0
            if 0.8 < H(qx, qy) < 11 and all(math.hypot(qx - lx, qy - ly) > 14 for lx, ly in lot_xy):
                spots.append((qx, qy))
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
        for g in range(cr_.randint(12, 20)):
            gx_, gy_ = cr_.choice(dry)
            for _ in range(cr_.randint(4, 7)):
                px_, py_ = gx_ + cr_.uniform(-7, 7), gy_ + cr_.uniform(-7, 7)
                if H(px_, py_) < 0.7:
                    continue
                out_ = math.degrees(math.atan2(py_ - ccy, px_ - ccx))
                r_ = unreal.MathLibrary.compose_rotators(unreal.Rotator(roll=0, pitch=0, yaw=cr_.uniform(0, 360)),
                                                         unreal.Rotator(roll=0, pitch=-cr_.uniform(5, 20), yaw=out_ + cr_.uniform(-40, 40)))
                sc = cr_.uniform(0.95, 1.4)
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
    beach_bar_done = False
    for k in range(8):
        px, py = x + math.cos(to_bay) * (k * 10 - 4), y + math.sin(to_bay) * (k * 10 - 4)
        place("pier", px, py, math.degrees(to_bay), z=0.0, variant=False)
    end_x, end_y = x + math.cos(to_bay) * 70, y + math.sin(to_bay) * 70
    for k, (nm, along, side) in enumerate((("boat_fishing", 20, 1), ("boat_yacht", 45, -1), ("boat_fishing", 60, 1), ("boat_dinghy", 30, -1), ("boat_fishing", 35, 1))):
        bx = x + math.cos(to_bay) * along + math.cos(to_bay + math.pi / 2) * side * 4.2
        by = y + math.sin(to_bay) * along + math.sin(to_bay + math.pi / 2) * side * 4.2
        place(nm, bx, by, math.degrees(to_bay) + rnd.uniform(-8, 8), z=0.15)
    # boats at anchor in the bay
    nb = 0
    for _ in range(200):
        a = rnd.uniform(-1.0, 1.0) + to_bay
        r = rnd.uniform(90, 520)
        bx, by = x + math.cos(a) * r, y + math.sin(a) * r
        if H(bx, by) > -1.6 or not free(bx, by, 12):
            continue
        place(rnd.choice(["boat_yacht", "boat_fishing", "boat_yacht", "boat_dinghy"]), bx, by, rnd.uniform(0, 360) if False else 75.0 + rnd.uniform(-20, 20), z=0.15)
        occupied.append((bx, by, 12))
        nb += 1
        if nb >= 12:
            break
    # beach bar near the pier root, on the sand
    for k in range(60):
        a = to_bay + math.pi / 2 * (1 if k % 2 else -1)
        bx, by = x - math.cos(to_bay) * 14 + math.cos(a) * (25 + k * 4), y - math.sin(to_bay) * 14 + math.sin(a) * (25 + k * 4)
        if put("beach_bar", bx, by, math.degrees(to_bay), min_h=0.6, slack=2.0):
            beach_bar_done = True
            break
    log(f"harbour: pier at ({x:.0f}, {y:.0f}), {nb} boats at anchor, beach bar {beach_bar_done}")

    # ------------------------------------------------------------------ life in the village (content R10, R11) ---
    # villagers on the streets, the plaza, the pier and the beach; boats pulled up on the sand with fishermen;
    # chickens and washing lines in the yards; more cars on the streets
    lr = random.Random(4713)
    beached = []
    n_ppl = n_boat = n_chk = n_wash = n_car = 0

    def villager(px, py, yaw=None, walk=None):
        nonlocal n_ppl
        nm = ("person_walk" if (walk if walk is not None else lr.random() < 0.5) else "person_stand")
        if nm in meshes and H(px, py) > 0.05:
            place(nm, px, py, lr.uniform(0, 360) if yaw is None else yaw, z=H(px, py) - 0.02, scale=lr.uniform(0.92, 1.08))
            n_ppl += 1

    # streets: a walker every ~25 m on average, along the street direction
    for st in lay["streets"]:
        for k in range(1, len(st) - 1):
            if lr.random() < 0.16:
                (ax_, ay_), (bx_, by_) = st[k - 1], st[k + 1]
                dirn = math.degrees(math.atan2(by_ - ay_, bx_ - ax_)) + lr.choice((0, 180))
                off = lr.uniform(-2.5, 2.5)
                sx_, sy_ = st[k]
                nx_, ny_ = -(by_ - ay_), bx_ - ax_
                ln = math.hypot(nx_, ny_) or 1.0
                villager(sx_ + nx_ / ln * off, sy_ + ny_ / ln * off, dirn, True)
    # plaza: groups standing together and a few crossing
    for g in range(6):
        a_ = lr.uniform(0, 2 * math.pi)
        gx_, gy_ = VX + math.cos(a_) * lr.uniform(6, 24), VY + math.sin(a_) * lr.uniform(6, 24)
        for m_ in range(lr.randint(2, 4)):
            b_ = lr.uniform(0, 2 * math.pi)
            px_, py_ = gx_ + math.cos(b_) * 0.8, gy_ + math.sin(b_) * 0.8
            villager(px_, py_, math.degrees(b_) + 180, False)                 # facing the group's middle
    for _ in range(8):
        a_ = lr.uniform(0, 2 * math.pi)
        villager(VX + math.cos(a_) * lr.uniform(3, 28), VY + math.sin(a_) * lr.uniform(3, 28), None, True)
    # anglers and strollers on the pier
    for k in range(1, 5):
        px_, py_ = x + math.cos(to_bay) * (k * 17 - 8), y + math.sin(to_bay) * (k * 17 - 8)
        side = 1.0 if k % 2 else -1.0
        px_ += math.cos(to_bay + math.pi / 2) * side
        py_ += math.sin(to_bay + math.pi / 2) * side
        if "person_stand" in meshes:
            place("person_stand", px_, py_, math.degrees(to_bay + (math.pi / 2 if side > 0 else -math.pi / 2)), z=1.4)
            n_ppl += 1
    # fishing boats pulled up on the beach on both sides of the pier, bow on the sand, a fisherman at some
    for k in range(14):
        a_ = to_bay + math.pi / 2 * (1 if k % 2 else -1)
        bx_, by_ = x - math.cos(to_bay) * 6 + math.cos(a_) * (30 + (k // 2) * 22 + lr.uniform(-5, 5)), \
            y - math.sin(to_bay) * 6 + math.sin(a_) * (30 + (k // 2) * 22 + lr.uniform(-5, 5))
        # slide along the shore normal until the boat lies on the wet sand just above the water
        for _ in range(60):
            hh = H(bx_, by_)
            if 0.15 < hh < 0.7:
                break
            st_ = 1.0 if hh <= 0.15 else -1.0                 # in the water: move inland, too high: towards the sea
            bx_ -= math.cos(to_bay) * st_
            by_ -= math.sin(to_bay) * st_
        if not 0.15 < H(bx_, by_) < 0.7 or not free(bx_, by_, 4.5):
            continue
        nm = lr.choice(["boat_fishing", "boat_fishing", "boat_dinghy"])
        if nm not in meshes:
            continue
        yw = math.degrees(to_bay) + 180 + lr.uniform(-25, 25)          # bow up the beach
        over_, cust_ = [], [0.6] * 9
        for i_, sm in enumerate(meshes[nm].static_materials):
            slot = str(sm.material_slot_name).split(".")[0]
            if slot in VARIANTS:
                over_.append((i_, MV(slot)))
                cust_[VAR_IDX[slot]:VAR_IDX[slot] + 3] = list(lr.choice(VARIANTS[slot]))
        # instanced like the other props (the spawned actors did not show up in the game)
        inst(meshes[nm], (bx_ * 100, by_ * 100, (H(bx_, by_) + 0.85) * 100), yw, (1.0, 1.0, 1.0), over_, folder="Places/Village",
             pitch=lr.uniform(2, 5), roll=lr.uniform(-9, 9), custom=cust_)
        occupied.append((bx_, by_, 4.5))
        beached.append([round(bx_, 1), round(by_, 1), round(yw, 0)])
        n_boat += 1
        if lr.random() < 0.5:
            villager(bx_ + math.cos(to_bay + 1.2) * 2.6, by_ + math.sin(to_bay + 1.2) * 2.6, yw + 90, False)
    # beach strollers
    for _ in range(10):
        a_ = to_bay + math.pi / 2 * lr.choice((1, -1))
        d_ = lr.uniform(25, 260)
        px_, py_ = x - math.cos(to_bay) * 10 + math.cos(a_) * d_, y - math.sin(to_bay) * 10 + math.sin(a_) * d_
        for _ in range(40):
            if 0.3 < H(px_, py_) < 1.5:
                break
            px_ -= math.cos(to_bay) * (1.0 if H(px_, py_) <= 0.3 else -1.0)
            py_ -= math.sin(to_bay) * (1.0 if H(px_, py_) <= 0.3 else -1.0)
        if 0.3 < H(px_, py_) < 1.5:
            villager(px_, py_, math.degrees(a_) + lr.choice((0, 180)), True)
    # yards: chickens, washing lines, cars on the street side
    for lot in lots:
        if lr.random() > 0.55:
            continue
        yawr = math.radians(lot["yaw"])
        fx, fy = math.cos(yawr), math.sin(yawr)
        if lr.random() < 0.35 and "chicken" in meshes:
            cxp, cyp = lot["x"] - fx * 9 + lr.uniform(-3, 3), lot["y"] - fy * 9 + lr.uniform(-3, 3)
            for _ in range(lr.randint(3, 7)):
                qx, qy = cxp + lr.uniform(-2.5, 2.5), cyp + lr.uniform(-2.5, 2.5)
                place("chicken", qx, qy, lr.uniform(0, 360), z=H(qx, qy) - 0.01)
                n_chk += 1
        if lr.random() < 0.3 and "laundry_line" in meshes:
            wx_, wy_ = lot["x"] - fx * 8 + fy * 4, lot["y"] - fy * 8 - fx * 4
            if free(wx_, wy_, 2.5):
                place("laundry_line", wx_, wy_, lot["yaw"] + lr.uniform(-20, 20), z=H(wx_, wy_) - 0.05)
                n_wash += 1
        if lr.random() < 0.25 and "car" in meshes:
            cxp, cyp = lot["x"] + fx * 11 + fy * lr.uniform(-6, 6), lot["y"] + fy * 11 - fx * lr.uniform(-6, 6)
            if free(cxp, cyp, 2.6):
                place("car", cxp, cyp, lot["yaw"] + 90 + lr.choice((0, 180)), z=H(cxp, cyp))
                occupied.append((cxp, cyp, 2.6))
                n_car += 1
        if lr.random() < 0.3:
            villager(lot["x"] + fx * 7 + lr.uniform(-2, 2), lot["y"] + fy * 7 + lr.uniform(-2, 2))
    log(f"village life: {n_ppl} people, {n_boat} beached boats, {n_chk} chickens, {n_wash} washing lines, {n_car} extra cars")
    json.dump(beached, open(os.path.join(tools_out, "beached_boats.json"), "w"))       # for the photo of the boats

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
        # boulders: along the shore of the pool, on both banks of the brook and of the channel above the lip
        rocks_ = [v_ for k_, v_ in sorted(wmesh.items()) if "Rock" in k_]
        n_rock = 0
        if rocks_ and "boulder_material" in ctx:
            rr = random.Random(77)
            m_rock = ctx["boulder_material"]()

            def boulder(x_, y_, size_):
                inst(rr.choice(rocks_), (x_ * 100, y_ * 100, (H(x_, y_) + 0.12 * size_) * 100), rr.uniform(0, 360), (size_, size_, size_ * rr.uniform(0.75, 1.0)),
                     ((0, m_rock),), folder="Places/Waterfall", pitch=rr.uniform(-15, 15), roll=rr.uniform(-15, 15))

            # pool: groups of 1 to 5 stones with uneven gaps, some half in the water, now and then a big one
            # (one stone every few metres looked like the edging of a flower bed)
            t_ = rr.uniform(0, 0.3)
            while t_ < 2 * math.pi:
                r_ = 4.0
                while r_ < 22:
                    qn, qa = 17.0 + r_ * math.cos(t_), r_ * math.sin(t_)
                    if H(e0x + nx_ * qn - ny_ * qa, e0y + ny_ * qn + nx_ * qa) > pool_z - 0.15:
                        break
                    r_ += 0.25
                if r_ < 22:
                    big = rr.random() < 0.28
                    for g_ in range(rr.choice((1, 2, 2, 3, 4, 5))):
                        r2, t2 = r_ + rr.uniform(-1.9, 1.5), t_ + rr.uniform(-1.5, 1.5) / r_
                        qn, qa = 17.0 + r2 * math.cos(t2), r2 * math.sin(t2)
                        boulder(e0x + nx_ * qn - ny_ * qa, e0y + ny_ * qn + nx_ * qa,
                                rr.uniform(1.1, 1.9) if big and g_ == 0 else rr.choice((0.2, 0.3, 0.4, 0.55, 0.8)))
                        n_rock += 1
                t_ += rr.choice((0.12, 0.2, 0.3, 0.5, 0.75))
            (sx_, sy_), (s2x, s2y) = wf["top_stream"][16][:2], wf["top_stream"][13][:2]
            for k_ in range(16):
                f_ = rr.uniform(-0.15, 0.45)
                boulder(sx_ + (s2x - sx_) * f_ + rr.uniform(-2.6, 2.6), sy_ + (s2y - sy_) * f_ + rr.uniform(-2.6, 2.6), rr.choice((0.4, 0.6, 0.8, 1.1, 1.4)))
                n_rock += 1
            for pts_, lo_, hi_ in ((wf["brook"][2:], 1.4, 3.4), (wf["top_stream"][2:17], 1.8, 4.0)):
                for side_ in (-1, 1):
                    k_ = rr.randint(0, 2)
                    while k_ < len(pts_) - 1:
                        (x0_, y0_), (x1_, y1_) = pts_[k_][:2], pts_[k_ + 1][:2]
                        d_ = math.hypot(x1_ - x0_, y1_ - y0_) or 1.0
                        for _g in range(rr.choice((1, 2, 3, 4))):
                            o_, f_ = side_ * rr.uniform(lo_, hi_), rr.uniform(-0.6, 0.9)
                            boulder(x0_ + (x1_ - x0_) * f_ - (y1_ - y0_) / d_ * o_, y0_ + (y1_ - y0_) * f_ + (x1_ - x0_) / d_ * o_,
                                    rr.choice((0.18, 0.25, 0.35, 0.5, 0.7, 1.0)))
                            n_rock += 1
                        k_ += rr.choice((1, 2, 3, 5))
        log(f"waterfall: {n_rock} boulders")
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
        place("lighthouse", lh["pos"][0], lh["pos"][1], 0, z=H(lh["pos"][0], lh["pos"][1]) - 0.2, variant=False, label="Lighthouse")
        place("house_cottage", lh["pos"][0] - 14, lh["pos"][1] - 10, 200, label="LighthouseKeeper")
    try:
        keep += build_eggs(ctx, H, place, rp, log) or []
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
