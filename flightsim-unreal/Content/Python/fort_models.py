"""Stage "models" of the military island: the vehicles, buildings and props of Tools/tormenta at the places of Tools/tormenta_places.json
(python Tools/tormenta_places.py finds them). First import_tormenta.py, then: python Tools/dev/ssf.py fort models"""
import json
import math
import os

import unreal

import build_level as B

MODELS = "/Game/Flight/Fort/Models"
TILT = {"vehicles_lorry", "vehicles_tracked", "vehicles_trailers", "vehicles_wheeled", "props_field"}          # stand as the ground slopes, houses and the rest upright
DRAWN = {"buildings_camp": 0, "buildings_yard": 0, "vehicles_landing": 1400, "vehicles_lorry": 900, "vehicles_tracked": 900, "vehicles_trailers": 600, "vehicles_wheeled": 900, "props_field": 420, "props_odds": 380}
FAR = {"siren_mast": 1200, "scaffold": 700, "generator_light": 900, "tank_plinth": 1200}


def build(c):
    tools = os.path.dirname(B.TOOLS_OUT.rstrip("/\\"))
    L = json.load(open(os.path.join(tools, "tormenta_places.json"), encoding="utf-8"))["places"]
    info = json.load(open(os.path.join(B.TOOLS_OUT, "tormenta", "mesh", "tormenta.json"), encoding="utf-8"))
    many = {}
    for name, x, y, yaw, z in L:
        wx, wy = c.world(x, y)
        b, g = info[name]["box"], math.radians(yaw)
        kind = info[name]["kind"]
        rot = unreal.Rotator(roll=0, pitch=0, yaw=yaw)
        if z is None:
            at = lambda f, r: c.H(wx + f * math.cos(g) - r * math.sin(g), wy + f * math.sin(g) + r * math.cos(g))      # noqa: E731
            h = [at(f, r) for f in (b[0] * .7, b[3] * .7) for r in (-b[4] * .7, -b[1] * .7)]          # back left, back right, front left, front right
            z = sum(h) / 4
            if kind in TILT:
                lf, lr = (b[3] - b[0]) * .7, (b[4] - b[1]) * .7
                rot = unreal.Rotator(roll=math.degrees(math.atan2((h[0] + h[2] - h[1] - h[3]) / 2, lr)), pitch=math.degrees(math.atan2((h[2] + h[3] - h[0] - h[1]) / 2, lf)), yaw=yaw)
            elif kind.startswith("buildings"):
                z = max(z, max(h) - 0.12)                                                             # the floor stays above the earth
            z -= 0.02
        many.setdefault(name, []).append(unreal.Transform(unreal.Vector(wx * 100, wy * 100, z * 100), rot, unreal.Vector(1, 1, 1)))
    for name, T in sorted(many.items()):
        m = unreal.load_asset(f"{MODELS}/{name}")
        if not m:
            raise RuntimeError(f"{name} is not imported")
        a = c.instances(m, T, "FortModel_" + name, collide=True, cull=FAR.get(name, DRAWN[info[name]["kind"]]))
        for co in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            co.set_editor_property("receives_decals", False)
    B.log(f"fort models: {len(L)} of {len(many)} kinds")
