"""Small test scenes for one asset class, with the light, sky and exposure of the island (used by Tools/dev/ssf.py stage).

A scene script builds the scene and names its cameras:

    import unreal, stage
    stage.new("rocks", ground="meadow")                      # empty level + the island's sky; ground: grey, meadow, sand, water, None
    m = stage.mesh("/Game/Fab/.../SM_x")
    stage.put(m, (0, 0, 0), yaw=30, scale=1.0)               # metres
    stage.put(stage.mesh("/Game/Flight/Vegetation/Plants/SM_Palm_A"), (6, 2, 0))
    stage.person((2, 0))                                     # 1.8 m figure for scale
    stage.cam("front", (-12, 0, 1.8), look=(0, 0, 2), fov=60)          # aim at a point
    stage.cam("evening", (-12, 0, 1.8), look=(0, 0, 2), hour=17.8)     # another time of day

The scene is never saved, so nobody's map changes. New assets belong into /Game/Added, /Game/Fab or /Game/Flight.
"""
import math

import unreal

import build_level as B

VIEWS = []
_LIGHT = {}
MATS = "/Game/Flight/Materials"
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def _v(p):
    return (p[0] * 100.0, p[1] * 100.0, (p[2] if len(p) > 2 else 0.0) * 100.0)


def new(name="stage", ground="grey", size=400.0, sky=True):
    """empty level; `size` is the edge of the ground in metres"""
    VIEWS.clear()
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    G = None
    if sky:
        G = {"mats": MATS}
        B.stage_sky(G)
        for a in EAS.get_all_level_actors():
            for tag in a.tags:
                _LIGHT[str(tag)] = a
            if a.get_actor_label() == "LowCloudDome":
                a.set_is_temporarily_hidden_in_editor(True)
            if isinstance(a, unreal.SkyLight):
                _LIGHT["SkyLight"] = a
        hour(11.0)
    if ground:
        a = B.spawn(unreal.StaticMeshActor, (0, 0, 0), label="Ground")
        c = a.static_mesh_component
        c.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
        a.set_actor_scale3d(unreal.Vector(size, size, 1))
        c.set_material(0, ground_material(ground))
    return G


def ground_material(kind):
    if hasattr(kind, "get_path_name"):
        return kind
    if kind == "grey":
        return B.simple_material(f"{MATS}/M_StageGrey", (0.18, 0.18, 0.18), 0.85)
    if kind == "water":
        G = B.load_shared()
        return G["m_water"]()
    tid = {"meadow": "forrest_ground_01", "sand": "coast_sand_01", "forest": "leaves_forest_ground", "dirt": "red_laterite_soil_stones"}[kind]
    import os
    d = B.tex(os.path.join(B.PH, tid, f"{tid}_diff_2k.jpg"))
    n = B.tex(os.path.join(B.PH, tid, f"{tid}_nor_gl_2k.jpg"), normal=True)
    path = f"/Game/Flight/Materials/Cache/M_Stage_{kind}"
    if B.EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    m = B.AT.create_asset(f"M_Stage_{kind}", "/Game/Flight/Materials/Cache", unreal.Material, unreal.MaterialFactoryNew())
    uv = B.world_uv(m, 250.0, -900, 0)
    B.out(m, B.sample(m, d, uv, -500, 0), unreal.MaterialProperty.MP_BASE_COLOR, "RGB")
    B.out(m, B.sample(m, n, uv, -500, 300, normal=True), unreal.MaterialProperty.MP_NORMAL, "RGB")
    B.out(m, B.const(m, 0.9, -300, 200), unreal.MaterialProperty.MP_ROUGHNESS)
    B.finish(m)
    return m


def mesh(path):
    m = unreal.load_asset(path)
    if not m:
        raise RuntimeError(f"no asset {path}")
    return m


def put(m, loc, yaw=0.0, scale=1.0, pitch=0.0, roll=0.0, material=None):
    if isinstance(m, str):
        m = mesh(m)
    a = B.spawn(unreal.StaticMeshActor, _v(loc), (pitch, yaw, roll), m.get_name())
    a.static_mesh_component.set_static_mesh(m)
    s = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
    a.set_actor_scale3d(unreal.Vector(*s))
    if material:
        for i in range(len(m.static_materials)):
            a.static_mesh_component.set_material(i, material)
    return a


def person(loc, yaw=0.0):
    a = B.spawn(unreal.StaticMeshActor, (loc[0] * 100, loc[1] * 100, (loc[2] if len(loc) > 2 else 0) * 100 + 90), (0, yaw, 0), "Person180cm")
    a.static_mesh_component.set_static_mesh(mesh("/Engine/BasicShapes/Cylinder"))
    a.set_actor_scale3d(unreal.Vector(0.45, 0.45, 1.8))
    a.static_mesh_component.set_material(0, B.simple_material(f"{MATS}/M_StagePerson", (0.5, 0.12, 0.08), 0.8))
    return a


def size(m):
    """edge lengths of a mesh in metres"""
    b = (mesh(m) if isinstance(m, str) else m).get_bounding_box()
    return tuple(round((getattr(b.max, k) - getattr(b.min, k)) / 100, 2) for k in "xyz")


def cam(name, loc, look=None, yaw=0.0, pitch=0.0, fov=60.0, hour=11.0):
    if look is not None:
        dx, dy, dz = (look[i] - loc[i] for i in range(3))
        yaw = math.degrees(math.atan2(dy, dx))
        pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    a = B.spawn(unreal.CameraActor, _v(loc), (pitch, yaw, 0), "cam_" + name)
    a.camera_component.set_field_of_view(fov)
    a.camera_component.set_editor_property("constrain_aspect_ratio", False)
    VIEWS.append({"name": name, "actor": a, "loc": _v(loc), "rot": (pitch, yaw), "fov": fov, "hour": hour})
    return a


def hour(h):
    """the sun as AFlightDayNight sets it (FlightDayNight.cpp), day and dusk only"""
    if "Sun" not in _LIGHT:
        return
    day = (h - 12.0545) / 12.0 * math.pi
    elev = 90 - math.degrees(math.acos(max(-1, min(1, 0.94 * math.cos(day) + 0.0266))))
    az = 180 + math.degrees(math.atan2(math.sin(day), 0.35 * math.cos(day) + 0.1))
    _LIGHT["Sun"].set_actor_rotation(unreal.Rotator(roll=0, pitch=-elev, yaw=az + 180), False)
    c = _LIGHT["Sun"].light_component
    c.set_editor_property("use_temperature", True)
    ss = lambda lo, hi, x: (lambda t: t * t * (3 - 2 * t))(max(0.0, min(1.0, (x - lo) / (hi - lo))))      # noqa: E731
    c.set_editor_property("temperature", 5800.0 + 500.0 * ss(5, 25, elev))
    c.set_intensity(10.0 * min(math.exp(0.5 * max(0.0, 1 - elev)), 30.0) * ss(-18, -9, elev))


def look(v):
    hour(v["hour"])
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(
        unreal.Vector(*v["loc"]), unreal.Rotator(roll=0, pitch=v["rot"][0], yaw=v["rot"][1]))


def console(cmd):
    unreal.SystemLibrary.execute_console_command(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), cmd)


def apply_quality(level):
    """the presets of the game (0 Niedrig ... 4 Kino) as far as an editor can show them; DirectX 11 is only in the game"""
    for g in ("ViewDistance", "AntiAliasing", "Shadow", "GlobalIllumination", "Reflection", "PostProcess", "Texture", "Effects", "Foliage", "Shading"):
        console(f"sg.{g}Quality {level}")
    low = level == 0
    for k, v in (("r.AntiAliasingMethod", 1 if low else 2 if level == 1 else 4), ("r.DynamicGlobalIlluminationMethod", 0 if low else 1),
                 ("r.ReflectionMethod", 2 if low else 1), ("r.Shadow.Virtual.Enable", 0 if low else 1), ("r.VolumetricCloud", 0 if low else 1),
                 ("r.Nanite", 0 if low else 1), ("r.StaticMeshLODDistanceScale", 1.6 if low else 1.0)):
        console(f"{k} {v}")
