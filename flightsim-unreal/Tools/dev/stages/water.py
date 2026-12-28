"""The sea of the island: loads the map, replaces only the water material and nothing is saved. Trees grow at runtime, so there
are none. The views are those of Tools/shots/review/04_water.txt plus close-ups.
    ssf.py stage Tools/dev/stages/water.py --out ..."""
import os

import unreal

import build_level as B
import stage

stage.VIEWS.clear()
_cam, ONLY = stage.cam, [n for n in os.environ.get("ONLY", "").split("+") if n]          # ONLY=nah+riff: these views only


def cam(name, *a, **k):
    if not ONLY or name in ONLY:
        _cam(name, *a, **k)


unreal.EditorLoadingAndSavingUtils.load_map("/Game/Maps/Island")
for a in stage.EAS.get_all_level_actors():
    for tag in a.tags:
        if str(tag) in ("Sun", "Moon"):
            stage._LIGHT[str(tag)] = a
    if a.get_actor_label() in (("Clouds", "Stars") if os.environ.get("LOWCLOUDS") else ("LowCloudDome", "Stars")):
        a.set_is_temporarily_hidden_in_editor(True)
NEW = os.environ.get("SEA")          # SEA=<file>: water_material and make_water_material from that file instead of build_level.py, to try things without touching the island
if NEW:
    exec(compile(open(NEW, encoding="utf-8").read(), NEW, "exec"), B.__dict__)
old = next((a.static_mesh_component.get_material(0) for a in stage.EAS.get_all_level_actors() if a.get_actor_label().startswith("Ocean_")), None)
G_ = B.load_shared()
m = G_["m_water"]()
if G_.get("m_breaker") and hasattr(B, "sea_breakers"):
    for a in stage.EAS.get_all_level_actors():
        if a.get_actor_label().startswith("SM_Breaker"):
            stage.EAS.destroy_actor(a)
    B.sea_breakers(G_["m_breaker"])
if not os.environ.get("OLD") and hasattr(B, "sea_grid"):
    for a in stage.EAS.get_all_level_actors():
        if a.get_actor_label().startswith("Ocean_"):
            stage.EAS.destroy_actor(a)
    B.sea_grid(m)
elif not os.environ.get("OLD"):
    for a in stage.EAS.get_all_level_actors():
        if a.get_actor_label().startswith("Ocean_"):
            a.static_mesh_component.set_material(0, m)
if os.environ.get("POOL"):          # POOL=1: the pool of the waterfall gets a fresh material too
    still = B.pool_material("/Game/Flight/Materials/M_PoolStill", unreal.load_asset("/Game/Flight/Textures/T_WaterNormal2"), unreal.load_asset("/Game/Flight/Textures/T_CrownNoise"), False)
    for a in stage.EAS.get_all_level_actors():
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            if c.static_mesh and c.static_mesh.get_name() == "WF_Pool":
                c.set_material(0, still)
                unreal.log(f"WATERPOOL {a.get_actor_label()}")
for q in os.environ.get("NEAR", "").split("+"):          # NEAR=x/y+x/y (m): what stands within 6 m of these points
    if q:
        qx, qy = (float(v) * 100 for v in q.split("/"))
        for a in stage.EAS.get_all_level_actors():
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                if not c.static_mesh or a.get_actor_label().startswith(("Ocean", "SeaFloor")):
                    continue
                n_ = c.get_instance_count() if isinstance(c, unreal.InstancedStaticMeshComponent) else 0
                for t_ in ([c.get_instance_transform(i, True) for i in range(n_)] if n_ else [c.get_world_transform()]):
                    e_ = t_.translation
                    if abs(e_.x - qx) < 600 and abs(e_.y - qy) < 600:
                        unreal.log(f"NEAR {q}: {a.get_actor_label()} {c.static_mesh.get_name()} z {e_.z:.0f} scale {t_.scale3d.x:.2f} {t_.scale3d.y:.2f} {t_.scale3d.z:.2f}")
for x in (old, m):          # cost: the sea of the map, then the one on trial
    if x:
        st = unreal.MaterialEditingLibrary.get_statistics(x)
        unreal.log(f"WATERSTATS {x.get_name()} pixel instructions {st.num_pixel_shader_instructions} texture reads {st.num_pixel_texture_samples} samplers {st.num_samplers}")
ROOT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
LISTS = ["04_water"] + [x for x in os.environ.get("LISTS", "").split("+") if x]          # LISTS=11b_landmarks_more: also the views of that list (with ONLY)
for ln in [x for n in LISTS for x in open(os.path.join(ROOT, "Tools", "shots", "review", n + ".txt"), encoding="utf-8")]:
    w = [x.strip() for x in ln.split(",")]
    if not ln.startswith("#") and len(w) >= 7:
        n = w[0].split("@")
        v = [float(x) for x in w[1:7]]
        cam(n[0], v[:3], yaw=v[3], pitch=v[4], fov=v[5], hour=float(n[1]) if len(n) > 1 else 11.0)
for c in os.environ.get("CVARS", "").split(";"):          # e.g. CVARS=r.Water.SingleLayer.Reflection=2
    if c:
        unreal.SystemLibrary.execute_console_command(None, c.replace("=", " "))
cam("horizont_hoch", (-4800, -4600, 1600), yaw=230, pitch=-3, fov=70)
cam("nah", (-4400, -4300, 3), yaw=225, pitch=-8, fov=70)
cam("riff_nah", (-3400, -2250, 90), yaw=60, pitch=-35, fov=60)
cam("abend", (-2600, -4300, 120), yaw=265, pitch=-3, fov=70, hour=17.9)
# close to the breakers: on the beach, over the reef from both sides, and a series in motion (the grid of the sea must not swim or pop)
cam("auge", (-4166, -1704, 2.2), yaw=50, pitch=-8, fov=75)
cam("riff5", (0, -4180, 5), yaw=-75, pitch=-6, fov=70)
cam("riff50", (0, -4380, 50), yaw=70, pitch=-16, fov=70)
cam("see50", (-4400, -4300, 50), yaw=40, pitch=-14, fov=70)
cam("see300", (-4400, -4300, 300), yaw=40, pitch=-25, fov=70)
for i in range(4):
    cam(f"reihe{i}", (30 + 5.0 * i, -4180, 5), yaw=-75, pitch=-8, fov=70)
_bed = unreal.load_asset("/Game/Flight/Textures/T_ReefBed")
if _bed:
    unreal.log(f"WATERBED {_bed.blueprint_get_size_x()} px, compression {_bed.compression_settings}, srgb {_bed.srgb}, streamed {not _bed.never_stream}")
