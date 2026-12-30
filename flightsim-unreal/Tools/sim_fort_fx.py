"""Smoke, dust and fire of the life on Isla Tormenta, simulated with Blender's fluid solver (own work, no foreign source).

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P Tools/sim_fort_fx.py -- puff1|puff2|fire [resolution]

Writes the fields of every frame to Saved/Overhaul/fort_effects/sim/<name>/<frame>.npz (density, flame); Tools/make_fort_fx.py turns
them into the atlas T_FortFxA / T_FortFxB.
"""
import math
import os
import random
import shutil
import sys

import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:]
KIND = args[0]
RES = int(args[1]) if len(args) > 1 else 112
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "Saved", "Overhaul", "fort_effects", "sim", KIND)
CACHE = os.path.join(OUT, "cache")
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(CACHE)
FRAMES = {"puff1": 40, "puff2": 40, "fire": 90}[KIND]
rnd = random.Random({"puff1": 11, "puff2": 23, "fire": 3}[KIND])

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, FRAMES
sc.render.fps = 24

size = {"fire": (5, 5, 8)}.get(KIND, (8, 8, 8))
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, size[2] / 2 - (0.3 if KIND == "fire" else size[2] / 2)))
dom = bpy.context.object
dom.scale = size
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
m = dom.modifiers.new("Fluid", "FLUID")
m.fluid_type = "DOMAIN"
d = m.domain_settings
d.domain_type = "GAS"
d.resolution_max = RES
d.cache_directory = CACHE
d.cache_type = "ALL"
d.cache_frame_start, d.cache_frame_end = 1, FRAMES
d.use_adaptive_domain = False
d.use_noise = True
d.noise_scale = 2
d.noise_strength = {"fire": 1.0}.get(KIND, 2.0)
d.vorticity = {"fire": 0.35}.get(KIND, 0.25)
d.alpha, d.beta = {"fire": (0.5, 2.2)}.get(KIND, (0.0, 0.05))
d.burning_rate = {"fire": 0.9}.get(KIND, 0.75)
d.flame_smoke = 1.4
d.flame_vorticity = 0.8
d.flame_max_temp, d.flame_ignition = 3.2, 1.4
d.use_dissolve_smoke = False
d.cfl_condition = 3.0
d.use_adaptive_timesteps = True
d.timesteps_max = 6


def emitter(at, r, vel, first, last, fuel, smoke=1.0, temp=1.0, flow="BOTH"):
    bpy.ops.mesh.primitive_ico_sphere_add(radius=r, subdivisions=3, location=at)
    o = bpy.context.object
    for v in o.data.vertices:            # never a clean ball
        v.co *= 1 + 0.35 * math.sin(v.co.x * 9 / r + at[0] * 7) * math.sin(v.co.y * 8 / r + at[1] * 5) * math.sin(v.co.z * 7 / r)
    f = o.modifiers.new("Fluid", "FLUID")
    f.fluid_type = "FLOW"
    s = f.flow_settings
    s.flow_type = flow
    s.flow_behavior = "INFLOW"
    s.density, s.temperature, s.fuel_amount = smoke, temp, fuel
    s.use_initial_velocity = True
    s.velocity_coord = vel
    s.velocity_normal = 0.6
    s.surface_distance = 0.6
    s.subframes = 3
    s.use_inflow = first <= 1
    s.keyframe_insert("use_inflow", frame=1)
    if first > 1:
        s.use_inflow = True
        s.keyframe_insert("use_inflow", frame=first)
    s.use_inflow = False
    s.keyframe_insert("use_inflow", frame=last + 1)
    return o


if KIND == "fire":
    for i in range(7):
        a = 2 * math.pi * i / 7
        r = rnd.uniform(0.2, 1.0)
        emitter((math.cos(a) * r, math.sin(a) * r, 0.1), rnd.uniform(0.28, 0.5), (rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5), rnd.uniform(0.8, 2.2)), 1, FRAMES, rnd.uniform(0.7, 1.3), smoke=0.4)
else:
    for i in range(16):
        q = [rnd.gauss(0, 1) for _ in range(3)]
        n = math.sqrt(sum(c * c for c in q))
        q = [c / n for c in q]
        r = rnd.uniform(0.3, 1.25)
        v = rnd.uniform(1.0, 5.0)
        emitter(tuple(c * r for c in q), rnd.uniform(0.35, 0.8), tuple(c * v + rnd.uniform(-1.5, 1.5) for c in q), 1, rnd.randint(2, 6), 0, flow="SMOKE")
    bpy.ops.object.effector_add(type="TURBULENCE")
    t = bpy.context.object.field
    t.strength, t.size, t.flow = 14, 0.9, 0.6

bpy.context.view_layer.objects.active = dom
dom.select_set(True)
with bpy.context.temp_override(object=dom, active_object=dom):
    print("bake", KIND, RES, bpy.ops.fluid.bake_all(), flush=True)
for fr in range(1, FRAMES + 1):
    sc.frame_set(fr)
    g = dom.evaluated_get(bpy.context.evaluated_depsgraph_get()).modifiers["Fluid"].domain_settings
    den, fl = np.array(g.density_grid[:], np.float32), np.array(g.flame_grid[:], np.float32)
    base = tuple(g.domain_resolution)
    k = round((len(den) / (base[0] * base[1] * base[2])) ** (1 / 3)) if len(den) else 0
    if not k:
        print("empty", fr)
        continue
    shape = tuple(b * k for b in base)[::-1]
    if len(fl) != len(den):
        fl = np.zeros_like(den)
    np.savez_compressed(os.path.join(OUT, f"{fr:03d}.npz"), density=den.reshape(shape).astype(np.float16), flame=fl.reshape(shape).astype(np.float16))
    if fr % 10 == 0:
        print(fr, shape, float(den.max()), float(fl.max()), flush=True)
shutil.rmtree(CACHE, ignore_errors=True)
print("SIM DONE", KIND, flush=True)
