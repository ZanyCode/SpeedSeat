"""The airfield as on the island, but on a flat meadow: runway, apron, ground decals, buildings, aircraft."""
import importlib
import json
import math
import os
import types

import unreal

import build_level as B
import kit
import stage
import village

importlib.reload(kit)
importlib.reload(village)
stage.new("airport", ground=None)
meta = json.load(open(os.path.join(B.TOOLS_OUT, "island_meta.json")))
rw = meta["runway"]
cx, cy = rw["center"]
E, h = rw["elevation"], math.radians(rw["heading_deg"])
g = B.spawn(unreal.StaticMeshActor, (cx * 100, cy * 100, E * 100 - 1), label="Ground")
g.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane"))
g.set_actor_scale3d(unreal.Vector(2400, 2400, 1))
g.static_mesh_component.set_material(0, stage.ground_material("meadow"))


def rp(a, l):
    return cx + math.cos(h) * a - math.sin(h) * l, cy + math.sin(h) * a + math.cos(h) * l


batch = {}


def inst(mesh, loc, yaw=0.0, scale=(1, 1, 1), mats_=None, folder="", collide=True, pitch=0.0, roll=0.0, custom=None):
    if mesh.get_name() != "SM_Cessna_Hulls":            # only for the collision
        batch.setdefault((mesh.get_path_name(), tuple((i, m.get_path_name()) for i, m in mats_ or ())), []).append((mesh, mats_ or (), loc, (pitch, yaw, roll), scale, custom))


village.airstrip(B.spawn, meta)
c = types.SimpleNamespace(ctx={}, inst=inst, spawn=B.spawn, H=lambda x, y: E, rp=rp, log=B.log, meta=meta, tools_out=B.TOOLS_OUT, kit=kit.meshes(), plan=village.plan(B.TOOLS_OUT))
village.airfield(c)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
lib = unreal.SubobjectDataBlueprintFunctionLibrary
for (nm, _), L in batch.items():
    a = B.spawn(unreal.StaticMeshActor, (0, 0, 0), label="I_" + nm.split(".")[-1])
    hs_, _f = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=sds.k2_gather_subobject_data_for_instance(a)[0], new_class=unreal.HierarchicalInstancedStaticMeshComponent))
    comp = lib.get_object(lib.get_data(hs_))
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
for al_, la_, h_, li_, ra_ in ((-267.5, -148.0, 2.9, 260.0, 8.0), (-256.0, -147.5, 3.2, 200.0, 7.5), (-263.0, -141.0, 4.6, 150.0, 12.0)):      # HangarInside of places.py
    lc = B.spawn(unreal.PointLight, (*(v * 100 for v in rp(al_, la_)), (E + h_) * 100), label="HangarInside").point_light_component
    for k_, v_ in (("intensity", li_), ("attenuation_radius", ra_ * 100.0), ("light_color", unreal.Color(r=255, g=214, b=165)), ("cast_shadows", False), ("source_radius", 60.0)):
        lc.set_editor_property(k_, v_)


def cam(name, a, l, z, a2, l2, z2, fov=70, hour=11.0):
    stage.cam(name, (*rp(a, l), E + z), look=(*rp(a2, l2), E + z2), fov=fov, hour=hour)


cam("vorfeld", -269, -6, 2.2, -390, -90, 3)
cam("apron", -300, -30, 3, -262, -120, 4)
cam("hangar", -290, -80, 2, -255, -120, 4)
cam("terminal", -400, -70, 2, -375, -124, 3)
cam("fuel", -345, -85, 2, -326, -112, 2)
cam("runway", -580, 0, 2.2, 0, 0, 0)
cam("edge", -500, 10, 1.7, -470, 17, 0)
cam("touchdown", -640, 0, 25, -350, 0, 0)
cam("air", -200, 120, 110, -340, -80, 0)
cam("behind", -400, -230, 25, -330, -110, 0)
cam("halle", -262, -98, 1.8, -262, -140, 3.5, 60)
cam("abend", -1050, 0, 45, 0, 0, 0, 60, 18.2)
cam("schraeg", -130, -250, 90, -330, -60, 0)
