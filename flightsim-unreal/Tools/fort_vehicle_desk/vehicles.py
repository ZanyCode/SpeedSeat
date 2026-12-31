"""Which mesh belongs to which picture of wear; builds, bakes, exports, takes previews."""
import importlib
import json
import os
import time

import bmesh
import bpy
from mathutils import Vector

import fort_vehicle_kit as K
from common import RY, T

OCHRE = (.300, .190, .075)
LORRY_MUD = ((2.32, 1.15, 1.15), (-1.55, .55, .95), (-2.90, .95, 1.05))        # behind which wheel, how far, how high
# group: module, {mesh: (function, place while baking)}, size of the picture, colours of camouflage and dust, how muddy, previews (camera, aim, angle)
V3 = {"front": ((8.5, 6.5, 2.6), (.2, 0, 1.35), 42), "back": ((-8.5, -6.0, 3.0), (-.4, 0, 1.4), 42), "near": ((4.6, 3.2, 1.9), (1.8, .4, 1.5), 48)}
GROUPS = {
    "LorryTarp": ("lorry", {"SM_FortLorry_Tarp": ("body:tarp", (0, 0, 0))}, 2048, dict(camo=OCHRE, mud=1.0, seed=1, splash=LORRY_MUD), V3),
    "LorryOpen": ("lorry", {"SM_FortLorry_Open": ("body:open", (0, 0, 0)), "SM_FortLorry_Repair": ("engine", (0, 9, 0)), "SM_FortLorry_LoadA": ("load", (0, -9, 0)), "SM_FortLorry_LoadB": ("load_b", (0, -18, 0)), "SM_FortLorry_LoadC": ("load_c", (0, -27, 0))}, 2048, dict(camo=OCHRE, mud=1.0, seed=5, splash=LORRY_MUD),        # both share one picture, see open_bonnet
                  {**V3, "repair": ((6.6, 11.0, 2.7), (2.5, 9, 1.7), 42), "engine": ((4.3, 9.9, 2.25), (2.6, 9, 1.4), 50), "top": ((3.1, 10.5, 2.5), (2.5, 9, 1.3), 50), "loads": ((3.0, -15.0, 5.0), (-1.4, -18.0, 1.5), 75), "load_c": ((-6.5, -23.5, 4.0), (-1.4, -27.0, 1.5), 45), "load_b": ((-6.0, -14.5, 4.0), (-1.4, -18.0, 1.5), 45)}),
    "LorryFuel": ("lorry", {"SM_FortLorry_Fuel": ("body:fuel", (0, 0, 0))}, 2048, dict(camo=OCHRE, mud=.8, seed=9, splash=LORRY_MUD), V3),
    "LorryWheel": ("lorry", {"SM_FortLorry_Wheel": ("lorry_wheel", (0, 0, .56)), "SM_FortLorry_Wheel_Far": ("lorry_wheel_far", (0, 3, .56))}, 1024, dict(wear=.6, mud=1.2), {"front": ((1.0, 1.7, .9), (0, 0, .56), 45)}),
    "Launcher": ("heavy", {"SM_FortLauncher": ("launcher", (0, 0, 0)), "SM_FortLauncher_Table": ("launcher_table", (0, 0, 0)), "SM_FortLauncher_Arm": ("launcher_arm", (0, 0, 0)), "SM_FortLauncher_Rocket": ("launcher_rocket", (0, 0, 0)), "SM_FortLauncher_Wash": ("launcher_wash", (0, 0, 0))}, 2048, dict(camo=OCHRE, seed=13, scale=.34),
                 {"front": ((11, 8.0, 3.2), (.2, 0, 1.7), 42), "back": ((-10, -8.0, 4.2), (-.6, 0, 1.8), 42), "near": ((3.0, 6.0, 2.9), (.2, .4, 1.9), 48)}),
    "LauncherWreck": ("heavy", {"SM_FortLauncher_Wreck": ("launcher_wreck", (0, 0, 0))}, 1024, dict(camo=OCHRE, seed=13, scale=.34, mud=.25, wear=.7),
                      {"front": ((11, 9.0, 4.2), (-.2, 0, 1.9), 48), "back": ((-10, -8.0, 5.2), (-.6, 0, 1.8), 48), "air": ((-14, 16, 26), (-.6, 0, 1.0), 30)}),
    "Fly": ("heavy", {"SM_FortFly_Rocket": ("fly_rocket", (0, 0, 0)), "SM_FortFly_Missile": ("jet_missile", (0, 2, 0)), "SM_FortFly_Rail": ("jet_rail", (0, 3.2, 0)), "SM_FortFly_Flare": ("flare", (0, 4.4, 0))}, 512, dict(ground=None, mud=0, seed=3, wear=.4, vary=.5),
            {"front": ((5.5, 6.5, 2.4), (0, 1.6, 0), 45)}),
    "Radar": ("heavy", {"SM_FortRadar_Body": ("radar_body", (0, 0, 0)), "SM_FortRadar_Antenna": ("radar_antenna", (-2.3, 0, 3.05)), "SM_FortRadar_Antenna_Far": ("radar_far", (-2.3, 14, 3.05))}, 2048, dict(camo=OCHRE, seed=17), 
              {"front": ((9.5, 7.5, 3.0), (-.2, 0, 2.2), 45), "back": ((-9, -6.5, 4.0), (-.6, 0, 2.3), 45), "near": ((-1.0, 6.0, 2.9), (-.2, .4, 2.2), 55)}),
    "Car": ("light", {"SM_FortCar_Body": ("car", (0, 0, 0))}, 2048, dict(camo=OCHRE, seed=21, scale=.8, edge=.014, top=.80, splash=((1.02, .75, .75), (-1.36, .5, .75))),
            {"front": ((4.2, 3.2, 1.8), (.1, 0, .75), 45), "back": ((-4.2, -3.0, 2.2), (-.1, 0, .75), 45), "near": ((1.2, 2.3, 1.9), (0, .2, .85), 60), "in": ((-.75, .05, 1.75), (.5, .15, .95), 70)}),
    "CarWheel": ("light", {"SM_FortCar_Wheel": ("car_wheel", (0, 0, .38)), "SM_FortCar_Wheel_Far": ("car_wheel_far", (0, 3, .38))}, 1024, dict(wear=.6, mud=1.2, edge=.012), {"front": ((.7, 1.2, .6), (0, 0, .38), 45)}),
    "Forklift": ("light", {"SM_FortForklift_Body": ("forklift", (0, 0, 0)), "SM_FortForklift_Fork": ("fork", (1.08, 0, .10))}, 1024, dict(seed=2, edge=.020, mud=.8, top=.75),
                 {"front": ((3.6, 2.8, 1.9), (0, 0, 1.0), 45), "back": ((-3.6, -2.6, 2.2), (0, 0, 1.0), 45)}),
    "TrailerCargo": ("light", {"SM_FortTrailer_Cargo": ("trailer_cargo", (0, 0, 0))}, 1024, dict(camo=OCHRE, seed=4), {"front": ((5.0, 4.0, 2.4), (.2, 0, .9), 45)}),
    "TrailerCovered": ("light", {"SM_FortTrailer_Covered": ("trailer_covered", (0, 0, 0))}, 2048, dict(camo=OCHRE, seed=6), {"front": ((6.0, 5.0, 2.8), (.2, 0, 1.3), 45), "back": ((-6.0, -5.0, 2.8), (.2, 0, 1.3), 45)}),
    "TrailerGenerator": ("light", {"SM_FortTrailer_Generator": ("trailer_generator", (0, 0, 0))}, 1024, dict(camo=OCHRE, seed=8, scale=.7), {"front": ((4.6, 4.0, 2.4), (.2, 0, 1.6), 55)}),
    "Boat": ("sea", {"SM_FortBoat_Body": ("boat", (0, 0, 0)), "SM_FortBoat_Radar": ("boat_radar", (-.9, 0, 6.05)), "SM_FortBoat_Lines": ("mooring", (0, 0, 0))}, 2048, dict(ground=None, mud=0, floor=0.0, seed=3, edge=.03, wear=.85, vary=.5, salt=.62, run=2.6),
             {"front": ((15, 11, 5), (.5, 0, 1.6), 50), "back": ((-14, -9.5, 7), (-1, 0, 1.6), 50), "near": ((5.5, 7.5, 4.2), (.4, 0, 2.6), 50)}),
    "Sub": ("sea", {"SM_FortSubmarine": ("submarine", (0, 0, 0))}, 2048, dict(ground=None, mud=0, floor=0.0, seed=3, edge=.03, wear=.35, dust=(.21, .215, .195), shade=1.6, salt=.85, run=2.2, vary=.25, bare=0),
            {"front": ((40, 26, 9), (2, 0, 2.0), 55), "back": ((-30, -16, 7), (0, 0, 2.0), 62), "near": ((-17, 7, 4.4), (-3, 0, 3.4), 55), "sail": ((17, 11, 5.0), (5.5, 0, 4.6), 45), "bow": ((36, 7, 3.6), (24, 0, .8), 45), "stern": ((-35, 8, 3.6), (-25.5, 0, .9), 42)}),
    "Heli": ("air", {"SM_FortHeli_Body": ("heli", (0, 0, 0)), "SM_FortHeli_Rotor": ("rotor", (.9, 0, 3.72)), "SM_FortHeli_TailRotor": ("tail_rotor", (-7.55, -.42, 3.55))}, 2048, dict(camo=OCHRE, seed=31, run=1.7, mud=.6, wear=.6, edge=.03, bend=.9, soft=2.6, vary=.45, samples=64),
             {"front": ((10.5, 8.0, 3.0), (-.4, 0, 1.9), 50), "back": ((-10, -8.5, 4.6), (-1.2, 0, 1.9), 50), "near": ((5.6, 4.2, 2.3), (1.4, 0, 1.8), 50), "nose": ((6.6, 1.9, 2.3), (3.2, 0, 1.75), 40)}),
}
LORRY = [(1.9, 3.7, -1.05, 1.05, .45, 1.75), (.45, 1.95, -1.15, 1.15, .45, 2.75)]
# simple collision: x0, x1, y0, y1, z0, z1 (y left); meshes without a line get one box round the whole
BOXES = {
    "SM_FortLorry_Tarp": LORRY + [(-3.8, .5, -1.25, 1.25, .5, 1.27), (-3.7, .5, 1.17, 1.27, 1.2, 3.0), (-3.7, .5, -1.27, -1.17, 1.2, 3.0), (-3.7, .5, -1.0, 1.0, 2.95, 3.05), (.40, .5, -1.2, 1.2, 1.2, 3.0)],
    "SM_FortLorry_Open": LORRY + [(-3.8, .5, -1.25, 1.25, .5, 1.85), (-1.6, .4, -1.0, 1.0, 1.8, 2.6)],
    "SM_FortLorry_Repair": LORRY + [(-3.8, .5, -1.25, 1.25, .5, 1.85), (-1.6, .4, -1.0, 1.0, 1.8, 2.6)],
    "SM_FortLorry_Fuel": LORRY + [(-3.8, .5, -1.25, 1.25, .5, 2.3), (-3.6, .3, -.75, .75, 2.2, 2.64)],
    "SM_FortRadar_Body": [(-3.95, 1.8, -1.25, 1.25, .3, 1.30), (-.95, 1.75, -1.25, 1.25, 1.2, 3.15), (1.8, 3.75, -1.25, 1.25, .4, 2.65), (-2.75, -1.85, -.45, .45, 1.2, 3.0), (-2.5, -1.3, 2.7, 3.5, 0, .8), (1.3, 2.2, 2.9, 3.5, 0, .74)],
    "SM_FortCar_Body": [(-1.9, 1.95, -.80, .80, .35, .62), (.55, 1.85, -.80, .80, .6, 1.02), (-1.9, -.45, -.80, .80, .6, 1.02), (-1.45, -1.25, -.65, .65, 1.0, 1.35), (.45, .62, -.72, .72, 1.0, 1.52)],
    "SM_FortForklift_Body": [(-1.3, .6, -.55, .55, .05, 1.1), (.85, 1.05, -.42, .42, .1, 2.18), (-.98, .5, -.5, .5, 2.1, 2.2), (-.3, .1, -.25, .25, 1.0, 1.6)],
    "SM_FortTrailer_Cargo": [(-2.0, 1.6, -1.12, 1.12, .3, 1.40), (1.6, 2.7, -.2, .2, .7, .95)],
    "SM_FortTrailer_Covered": [(-2.75, 2.75, -1.15, 1.15, .1, .96), (-.95, -.35, -.55, .55, .9, 3.2), (-.9, 1.9, -.75, .75, .9, 1.9), (2.38, 2.48, -.42, .42, .9, 1.32)],
    "SM_FortTrailer_Generator": [(-1.3, 1.0, -.95, .95, .1, 1.78), (.72, .88, -.63, -.47, 1.7, 4.7)],
    "SM_FortHeli_Body": [(-2.0, 3.9, -1.18, 1.18, .72, 2.75), (3.8, 4.6, -.7, .7, .95, 1.9), (-3.2, 2.3, -.75, .75, 2.7, 3.42), (-7.4, -1.9, -.4, .4, 1.9, 2.85), (-8.0, -6.6, -.1, .1, 2.6, 4.15), (-7.0, -6.2, -1.45, 1.45, 2.6, 2.72),
                         (-1.0, -.2, 1.35, 1.75, 0, 1.0), (-1.0, -.2, -1.75, -1.35, 0, 1.0), (3.4, 3.85, -.25, .25, 0, 1.0)],
    "SM_FortBoat_Body": [[(-9.5, -2.1, -1), (-9.5, 2.1, -1), (-9.5, -2.1, 1.16), (-9.5, 2.1, 1.16), (4, -2.2, 1.3), (4, 2.2, 1.3), (4, -1.2, -.8), (4, 1.2, -.8)], [(4, -2.2, 1.5), (4, 2.2, 1.5), (4, -1.2, -.8), (4, 1.2, -.8), (9.4, 0, 1), (9.4, .1, 2.15), (9.4, -.1, 2.15), (7, 1.5, 1.85), (7, -1.5, 1.85)],
                         (-4.7, 3.3, -1.52, 1.52, 1.1, 2.3), (-1.9, 2.6, -1.42, 1.42, 2.2, 3.82), *([(x, s * y, z) for x in (-2.74, -2.10) for y, z in ((3.72, 3.30), (.90, 2.29), (3.72, 3.05), (.90, 2.05))] for s in (1, -1)), (-6.35, -5.05, -.75, .75, 1.1, 1.45), (-9.4, -6.5, -.85, .85, 1.1, 1.7)],
    "SM_FortSubmarine": [(.10, 1.10, -12.9, -1.0, 2.0, 2.16), [(x, s * w, z) for x, w, z in ((-20, 1.0, 1.6), (-15, 1.2, 2.1), (18, 1.25, 2.12), (25, .5, 1.6), (-20, 1.9, -.6), (18, 2.4, -.6), (25, 1.2, -.6)) for s in (1, -1)], [(x, s * w, z) for x, w, z in ((-27, .4, -1), (-15, 2.7, -1.4), (16, 3.1, -1.4), (28, .4, -1.3), (-15, 1.7, -3.7), (16, 1.8, -4)) for s in (1, -1)],
                         (2.2, 9.9, -.88, .88, 2.0, 7.0), (6.6, 8.6, -3.3, 3.3, 4.45, 4.65), (-27, -24.5, -.1, .1, -1, 2.0), (3.2, 6.7, -.25, .25, 6.9, 9.8), (11.38, 12.22, -12.9, -.8, 1.95, 2.17)],
    "SM_FortLorry_Wheel_Far": [], "SM_FortCar_Wheel_Far": [], "SM_FortLorry_LoadA": [], "SM_FortLorry_LoadB": [], "SM_FortLorry_LoadC": [], "SM_FortBoat_Lines": [], "SM_FortHeli_Rotor": [], "SM_FortHeli_TailRotor": [], "SM_FortLorry_Wheel": [], "SM_FortCar_Wheel": [], "SM_FortBoat_Radar": [], "SM_FortRadar_Antenna": [], "SM_FortRadar_Antenna_Far": [], "SM_FortForklift_Fork": [(0, 1.18, -.35, .35, -.05, .03)],
}
# parts that turn: modelled and baked where they are parked, exported about their own axis
PIVOT = {"SM_FortLauncher_Table": T((-2.4, 0, 1.43)), "SM_FortLauncher_Arm": T((-3.75, 0, 2.60)) @ RY(-18), "SM_FortLauncher_Rocket": T((-3.75, 0, 2.60)) @ RY(-18) @ T((1.15, .42, .60)), "SM_FortLauncher_Wash": T((0, 0, 0))}
BOXES.update({n: [] for n in (*PIVOT, "SM_FortFly_Rocket", "SM_FortFly_Missile", "SM_FortFly_Rail", "SM_FortFly_Flare")})
WITH = {"Car": [("SM_FortCar_Wheel", "car_wheel", [(x, s * .70, .38, s) for x in (1.22, -1.18) for s in (1, -1)])], "Lorry": [("SM_FortLorry_Wheel", "lorry_wheel", [(x, s * 1.0, .56, s) for x in (2.55, -1.35, -2.65) for s in (1, -1)])]}


def build(only, args):
    K.REGIONS.update(atlas())
    sizes, path = {}, os.path.join(K.OUT, "groups.json")
    try:
        info = json.load(open(path))
    except (OSError, ValueError):
        info = {}
    for g, (mod, parts, size, spec, views) in GROUPS.items():
        if only and not any(o.lower() in g.lower() for o in only):
            continue
        t0 = time.time()
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for m in list(K.MATS.values()):
            bpy.data.materials.remove(m)
        K.MATS.clear()
        m = importlib.import_module(mod)
        obs = [make(m, n, f, at) for n, (f, at) in parts.items()]
        if "--nobake" not in args:
            low = min((o.matrix_world @ v.co).z for o in obs for v in o.data.vertices)
            K.bake_masks(obs, g, size, size // 2 if spec.get("camo") else 0, mud=spec.get("mud", 1), ground=spec.get("ground", 0.0), seed=spec.get("seed", 0), camo_scale=spec.get("scale", .42), edge=spec.get("edge", .022), shade=spec.get("shade", .6), lines=[(k, w, [Vector(o.location) + q for q in pts]) for o in obs for k, w, pts, *_ in LINES.get(o.name, ())], salt=spec.get("salt", 0), bend=spec.get("bend", 0), samples=spec.get("samples", 32), top=spec.get("top", 1.55), splash=spec.get("splash", ()), drip=spec.get("run", 1.0))
            del low
        else:
            K.unwrap(obs)                       # the same as in the last bake as long as the shape is the same
        if g == "LorryOpen":
            obs[1] = open_bonnet(*obs[:2])
        for o in obs:
            if o.name in PIVOT:
                o.data.transform(PIVOT[o.name].inverted())
            sizes[o.name] = K.export(o, BOXES.get(o.name, ()))
            if o.name in PIVOT:
                o.data.transform(PIVOT[o.name])
            info[o.name] = {"group": g, "mats": [x.name for x in o.data.materials], **{k: v for k, v in spec.items() if k in ("camo", "dust", "wear", "vary", "bare", "soft")}}
            if o.name in BOXES:
                info[o.name]["boxes"] = len(BOXES[o.name])
        json.dump(info, open(path, "w"), indent=1)
        if "--render" in args:
            for pre, rows in WITH.items():
                if g.startswith(pre) and g != pre + "Wheel":
                    for n, f, places in rows:
                        w = make(m, n + "_x", f, (0, 0, 0))
                        for x, y, z, s in places:
                            c = w.copy()
                            bpy.context.collection.objects.link(c)
                            c.location, c.scale = (x, y, z), (1, s, 1)
                        bpy.data.objects.remove(w)
            K.preview_materials(g, spec)
            os.makedirs(os.path.join(K.OUT, "preview"), exist_ok=True)
            sel = next((a[8:].split(",") for a in args if a.startswith("--views=")), None)
            K.picture(os.path.join(K.OUT, "preview", g), {k: v for k, v in views.items() if not sel or k in sel}, spec.get("floor", 0.0))
        print("GROUP", g, round(time.time() - t0), "s", flush=True)
    return sizes


def open_bonnet(lorry, bay):
    """the lorry for the workshop: the open one without its lid, engine bay in; both keep their places in the shared picture of wear"""
    n, at = bay.name, bay.location.copy()
    c = lorry.copy()
    c.data = lorry.data.copy()
    bpy.context.collection.objects.link(c)
    bm = bmesh.new()
    bm.from_mesh(c.data)
    lay = bm.faces.layers.bool.get("lid")
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[lay]], context="FACES")
    bm.to_mesh(c.data)
    bm.free()
    bay.location = (0, 0, 0)
    bpy.context.view_layer.update()
    K.only(c)
    bay.select_set(True)
    bpy.ops.object.join()
    c.name, c.location, c.hide_render = n, at, False
    bpy.context.view_layer.update()
    return c


LINES = {}


def make(mod, name, fn, at):
    p = K.Part(name)
    LINES[name] = p.lines
    f, _, a = fn.partition(":")
    f = getattr(mod, f)
    (f(a) if a else f)(p)
    o = p.mesh()
    K.weighted(o)
    if hasattr(mod, "normals"):
        mod.normals(o)
    o.location = at
    bpy.context.view_layer.update()
    return o


def atlas():
    import ast
    import re
    src = open(os.path.join(K.HERE, "make_fort_vehicle_textures.py"), encoding="utf-8").read()
    return ast.literal_eval(re.search(r"^ATLAS = (\{.*?^\})", src, re.S | re.M)[1])
