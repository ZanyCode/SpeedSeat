"""Stage "vehicles" of the military island (build_fort.py): everything that is parked. Places: Tools/fort_vehicle_places.py, pivots of the parts:
Tools/fort_vehicles.json. What turns gets the tag FortRadar:<name>:<rpm> or FortRotor:<name>; the driving lorries and boats belong to fort_life."""
import importlib
import json
import math
import os
import random
import sys

import unreal

import build_level as BL

D = "/Game/Flight/Fort/Vehicles/SM_Fort"
# how far each one is drawn (m); its wheels just as far, or it hovers
FAR = {"lorry": 1800, "car": 900, "generator": 900, "cargo": 1100, "covered": 1400, "forklift": 700, "boat": 3500, "submarine": 3500, "helicopter": 2500, "radar": 2500, "launcher": 2500}


def build(c):
    tools = os.path.join(BL.PROJ, "Tools")
    if tools not in sys.path:
        sys.path.append(tools)
    sys.modules.pop("fort_vehicle_places", None)
    V = importlib.import_module("fort_vehicle_places")
    J = json.load(open(os.path.join(tools, "fort_vehicles.json"), encoding="utf-8"))
    size = J["size"]
    cx, cy = c.meta["centre"]
    n = 0
    dice = random.Random(12)
    rows = {}                                                   # (row, mesh): transforms, how far

    def rot(yaw, pitch, roll):
        return unreal.Rotator(roll=roll, pitch=pitch, yaw=yaw)

    for kind, name, x, y, yaw, z in V.places(c.meta):
        wx, wy = x + cx, y + cy
        q = math.radians(yaw)
        cs, sn = math.cos(q), math.sin(q)
        pitch = roll = 0.0
        if z is None:                                       # stands with its four corners on the ground: middle height and slope from there
            s = size["SM_Fort" + V.MESHES[kind][0]]
            a, b = min(s["max"][0], -s["min"][0]) * .7, .95
            h = [[c.H(wx + i * a * cs - j * b * sn, wy + i * a * sn + j * b * cs) for j in (-1, 1)] for i in (-1, 1)]
            z = sum(map(sum, h)) / 4
            pitch = math.degrees(math.atan2(sum(h[1]) - sum(h[0]), 4 * a))
            roll = -math.degrees(math.atan2(h[0][1] + h[1][1] - h[0][0] - h[1][0], 4 * b))
            if max(map(max, h)) - min(map(min, h)) > .6:
                c.log(f"  vehicles: {kind} {name} on a slope, {max(map(max, h)) - min(map(min, h)):.1f} m")
        base = unreal.Transform(unreal.Vector(wx * 100, wy * 100, z * 100), rot(yaw, pitch, roll), unreal.Vector(1, 1, 1))
        far = FAR[kind.split("_")[0]]
        many = kind.startswith("lorry") or kind in ("car", "generator", "cargo")           # instances: few calls, and each gets its own number, dirt and tone (fort_vehicle_materials.py)
        steer = dice.choice((0, 0, 0, -13, -7, 9, 15)) if kind != "lorry_repair" else 0

        def part(mesh, at=(0, 0, 0), sy=1.0, tag=None, cull=far, label="", collide=False, steer=0):
            nonlocal n
            if many:                                    # turned, not mirrored: instances of both hands do not mix
                spin = dice.uniform(0, 360) if "Wheel" in mesh else 0                # no two wheels stopped at the same turn
                t = unreal.Transform(unreal.Vector(at[0] * 100, at[1] * 100, at[2] * 100), rot((0 if sy > 0 else 180) + steer, 0, 0), unreal.Vector(1, 1, 1))
                t = unreal.MathLibrary.compose_transforms(unreal.Transform(unreal.Vector(0, 0, 0), rot(0, spin, 0), unreal.Vector(1, 1, 1)), t)
                rows.setdefault((name.rsplit("_", 1)[0] if name.startswith("reihe") else "einzeln", mesh), ([], cull, collide))[0].append(unreal.MathLibrary.compose_transforms(t, base))
                return None
            t = unreal.MathLibrary.compose_transforms(unreal.Transform(unreal.Vector(at[0] * 100, at[1] * 100, at[2] * 100), rot(0, 0, 0), unreal.Vector(1, sy, 1)), base)
            a = c.mesh(D + mesh, (t.translation.x / 100, t.translation.y / 100, t.translation.z / 100), 0.0, (1, sy, 1), f"Fort_{kind}_{name}{label}", collide=collide, cull=cull)
            a.set_actor_rotation(rot(yaw, pitch, roll), False)
            if tag:
                a.tags = [unreal.Name(tag)]
                a.static_mesh_component.set_mobility(unreal.ComponentMobility.MOVABLE)
            n += 1
            return a

        def mark(tag, at, label):
            t = unreal.MathLibrary.transform_location(base, unreal.Vector(at[0] * 100, at[1] * 100, at[2] * 100))
            a = c.spawn(unreal.TargetPoint, (t.x / 100, t.y / 100, t.z / 100), (0, yaw, 0), f"Fort_{kind}_{name}_{label}")
            a.tags = [unreal.Name(tag)]

        whole = part(V.MESHES[kind][0], collide=True)
        if kind == "launcher":                                  # its turning parts are added by the game (FortLaunchers.cpp)
            whole.tags = [unreal.Name(f"FortLauncher:{name}")]
        if kind in ("lorry_open", "lorry_repair") and V.LOADS.get(name):
            part("Lorry_Load" + V.LOADS[name])
        if kind.startswith("lorry"):
            for i, wxl in enumerate((2.55, -1.35, -2.65)):
                for s in (1, -1):
                    part("Lorry_Wheel", (wxl, s * 1.0, .56), -s, steer=steer if i == 0 else 0, label=f"_wheel{i}{'r' if s > 0 else 'l'}")
        elif kind == "car":
            for i, wxl in enumerate((1.22, -1.18)):
                for s in (1, -1):
                    part("Car_Wheel", (wxl, s * .70, .38), -s, steer=steer if i == 0 else 0, label=f"_wheel{i}{'r' if s > 0 else 'l'}")
        elif kind == "forklift":
            part("Forklift_Fork", (1.08, 0, .14), label="_fork")
        elif kind == "radar":
            part("Radar_Antenna", (-2.3, 0, 3.05), tag=f"FortRadar:{name}:12", label="_antenna")
        elif kind == "boat":
            part("Boat_Radar", (-.9, 0, 6.05), tag=f"FortRadar:{name}:24", cull=1200, label="_radar")
            part("Boat_Lines", sy=1 if math.sin(q) > 0 else -1, cull=500, label="_lines")                                        # to the quay, which lies west of both
        elif kind == "helicopter":
            part("Heli_Rotor", (.9, 0, 3.72), tag=f"FortRotor:{name}", label="_rotor")
            part("Heli_TailRotor", (-7.55, .42, 3.55), cull=900, label="_tailrotor")
        elif kind == "generator":
            mark("FortFx:diesel:0.5", (-.95, .35, 2.5), "smoke")
            mark("FortSound:generator", (0, 0, 1.0), "sound")
    for (row, mesh), (xf, cull, collide) in rows.items():
        c.instances(D + mesh, xf, f"Fort_{row}_{mesh}", collide=collide, cull=cull)
    c.log(f"  vehicles: {n} actors, {len(rows)} sets of instances with {sum(len(v[0]) for v in rows.values())}")
