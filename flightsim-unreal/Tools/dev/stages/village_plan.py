"""The middle of the village and the nearest plots exactly as planned (village_plan.json), but on flat ground: streets, yards, kerbs, fields."""
import importlib
import json
import math
import os
import random
import types

import unreal

import build_level as B
import kit
import stage
import village

importlib.reload(kit)
importlib.reload(village)
stage.new("village_plan", ground=None)
meta = json.load(open(os.path.join(B.TOOLS_OUT, "island_meta.json")))
P = village.plan(B.TOOLS_OUT)
px, py, _ = P["plaza"]
g = B.spawn(unreal.StaticMeshActor, (px * 100, py * 100, 0), label="Ground")
g.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
g.set_actor_scale3d(unreal.Vector(2400, 2400, 1))
g.static_mesh_component.set_material(0, stage.ground_material("meadow"))
near = lambda x, y, r=230: math.hypot(x - px, y - py) < r      # noqa: E731
for k in ("houses", "props", "people", "poles"):
    P[k] = [dict(q, z=q["z"] * 0) for q in P[k] if near(q["x"], q["y"])]
P["fences"] = [dict(f, a=[*f["a"][:2], 0], b=[*f["b"][:2], 0]) for f in P["fences"] if near(*f["a"][:2])]
P["wires"] = [[a, b, 6.95, d, e, 6.95] for a, b, _c, d, e, _f in P["wires"] if near(a, b)]
P["kerbs"] = [[a, b, 0, d, e, 0] for a, b, _c, d, e, _f in P["kerbs"]]
P["trees"] = [[n, x, y, 0, s] for n, x, y, z, s in P["trees"]]
P["fields"] = [f for f in P["fields"] if near(f["x"], f["y"], 330)]
batch = {}


def inst(mesh, loc, yaw=0.0, scale=(1, 1, 1), mats_=None, folder="", collide=True, pitch=0.0, roll=0.0, custom=None):
    batch.setdefault((mesh.get_path_name(), tuple((i, m.get_path_name()) for i, m in mats_ or ())), []).append((mesh, mats_ or (), loc, (pitch, yaw, roll), scale, custom))


ctx = {"emissive_material": B.emissive_material, "lamp_glow_material": B.lamp_glow_material}
K = kit.meshes()
c = types.SimpleNamespace(dry=-1.0, ctx=ctx, inst=inst, spawn=B.spawn, H=lambda x, y: 0.0, log=B.log, meta=meta, mats=stage.MATS, tools_out=B.TOOLS_OUT, kit=K, plan=P,
                          info=json.load(open(os.path.join(B.TOOLS_OUT, "kit", "mesh", "kit.json"))))
village.village(c)
veg = {n: unreal.load_asset(f"/Game/Flight/Vegetation/Plants/{n}") for n in ("SM_Banana_A", "SM_Banana_B", "SM_Cane", "SM_Bush_A", "SM_Palm_A", "SM_Palm_B", "SM_Taro_A", "SM_Taro_C")}
village.farmland(c, veg, [])
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
lib = unreal.SubobjectDataBlueprintFunctionLibrary
for (nm, _), L in batch.items():
    a = B.spawn(unreal.StaticMeshActor, (0, 0, 0), label="I_" + nm.split(".")[-1])
    h, _f = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=sds.k2_gather_subobject_data_for_instance(a)[0], new_class=unreal.HierarchicalInstancedStaticMeshComponent))
    comp = lib.get_object(lib.get_data(h))
    comp.set_static_mesh(L[0][0])
    comp.set_editor_property("receives_decals", False)
    for i, m in L[0][1]:
        comp.set_material(i, m)
    if "SM_GC_" in nm:
        comp.set_cull_distances(4250, 5000)
        comp.set_editor_property("cast_shadow", False)
    comp.set_num_custom_data_floats(9)
    comp.add_instances([unreal.Transform(unreal.Vector(*q[2]), unreal.Rotator(roll=q[3][2], pitch=q[3][0], yaw=q[3][1]), unreal.Vector(*q[4])) for q in L], False)
    for i, q in enumerate(L):
        for j, v in enumerate(q[5] or [-1] * 9):
            comp.set_custom_data_value(i, j, float(v), False)
cam = stage.cam
cam("dorf_platz", (-2252, -1187, 2), yaw=-94, fov=70)
cam("laden", (-2224.66, -1218.16, 1.8), yaw=62, pitch=-6, fov=50)
cam("laden_nah", (-2220.6, -1214.0, 1.6), yaw=48, pitch=-4, fov=60)
cam("tanke", (-2284.5, -1163.0, 1.7), yaw=-28, pitch=-6, fov=65)
cam("hotel", (-2243.0, -1300.0, 1.8), yaw=208, pitch=4, fov=75)
cam("dorf_strasse", (-2330, -1060, 2), yaw=-68, fov=75)
cam("platz", (px + 24, py + 14, 1.8), look=(px - 10, py - 4, 2), fov=75)
cam("kueste", (px + 45, py - 5, 1.8), look=(px + 120, py + 4, 1.5), fov=70)
cam("dorf_hoch", (-2480, -700, 70), yaw=-68, pitch=-13, fov=70)
cam("luft", (px + 120, py - 90, 80), look=(px, py + 40, 0), fov=70)
cam("dorf_meer", (-2140, -1510, 45), yaw=112, pitch=-8, fov=70)
cam("felder", (-2420, -900, 6), look=(-2500, -960, 0), fov=75)
cam("nacht", (px + 24, py + 14, 1.8), look=(px - 10, py - 4, 2), fov=75, hour=18.4)
cam("strand_boote", (-2166, -1264, 2), yaw=-143, fov=70)
cam("wand", (-2252, -1187, 1.2), yaw=-60, pitch=-12, fov=60)
cam("nacht_hoch", (-2480, -700, 70), yaw=-68, pitch=-13, fov=70, hour=18.4)
