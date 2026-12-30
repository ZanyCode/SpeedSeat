"""The buildings of Isla Tormenta where they stand on the island, but on flat pads instead of the landscape; cameras = Tools/shots/review/21_fort_buildings.txt"""
import importlib
import math
import os
import sys

import unreal

import build_level as B
import kit
import stage

importlib.reload(B)                       # build_fort puts its own function in place of B.tex: start from a clean one
sys.modules.pop("build_fort", None)
importlib.reload(kit)
import build_fort  # noqa: E402
import fort_buildings  # noqa: E402

importlib.reload(fort_buildings)
stage.new("fort_buildings", ground=None)
c = build_fort.context()
m = stage.ground_material("meadow")


def pad(x, y, z, sx, sy, mat=None):
    a = B.spawn(unreal.StaticMeshActor, ((x + 1500) * 100, (y + 11000) * 100, z * 100 - 2), label="Pad")
    a.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
    a.set_actor_scale3d(unreal.Vector(sx, sy, 1))
    a.static_mesh_component.set_material(0, mat or m)


pad(-830, 100, 16, 360, 2200)
pad(-480, 250, 22, 260, 900)
pad(-280, -200, 3, 170, 700)
pad(150, -300, 0, 690, 1400, stage.ground_material("water"))
pad(420, 330, 60, 108, 300)
pad(675, 60, 150, 149, 300)
pad(845, 60, 150, 149, 300)
pad(760, 120, 150, 26, 98)
pad(760, 0, 150, 26, 98)
pad(820, 620, 262, 100, 100)
for s in c.layout["launchers"]:
    pad(*s["pos"], c.H(*c.world(*s["pos"])), 90, 90)
pad(630, -297, 65.4, 55, 100)
fort_buildings.build(c)
for ln in open(os.path.join(B.PROJ, "Tools", "shots", "review", "21_fort_buildings.txt"), encoding="utf-8"):
    if ln.strip() and not ln.startswith("#"):
        n, *v = [q.strip() for q in ln.split(",")]
        x, y, z, yaw, pitch, fov = map(float, v)
        stage.cam(n, (x, y, z), yaw=yaw, pitch=pitch, fov=fov)
