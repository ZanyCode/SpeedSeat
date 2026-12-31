"""The garrison of Isla Tormenta: every figure close up, all clips, phases of walking and running, a crowd, the control room of the bunker."""
import importlib
import types

import unreal

import kit
import stage

importlib.reload(kit)
import import_people  # noqa: E402
importlib.reload(import_people)
import import_fort_people as F  # noqa: E402
importlib.reload(F)
import fort_people as W  # noqa: E402
importlib.reload(W)

stage.new("fort_people", ground="dirt")
K, J = F.meshes(), F.info()
FIG = J["figures"]
names = [n for n in FIG if n in K]
ONE = ("cook", "officer", "sailor")                            # as on the island: one of them in sight, the others are soldiers and mechanics


def put(n, clip, at, yaw, look=0, phase=.2, **o):
    n = n if n in K else "soldier_a"
    item = J["clips"][clip]["item"] & FIG[n]["owned"]
    F.group(K[n], [(at, yaw, 1, F.data(clip, FIG[n]["looks"][look % len(FIG[n]["looks"])] | item, phase, J=J, **o))])


def still(clip, phase, bits=0):
    d = F.data(clip, bits | J["clips"][clip]["item"], phase, J=J)
    return d[:12] + [0.0] + d[13:]


# row 0: everybody, first look, 1.15 m apart; row 1 (x = -4): second look; row 2: third
calm = ["stand", "pockets", "guard", "talk", "listen", "stand"]
for r in range(3):
    for i, n in enumerate(names):
        put(n, calm[(i + r) % 6], (-4.0 * r, i * 1.15, 0), 12 * ((i * 5 + r) % 3 - 1), r, (i * .37) % 1)
m = len(names) * 1.15
# phases, seen from the side: y = -20
for k, clip in enumerate(("walk", "run")):
    c = J["clips"][clip]
    team = [n for n in ("soldier_a", "soldier_f", "soldier_b", "mechanic_m", "soldier_g", "sailor", "soldier_c", "soldier_d", "mechanic_f", "soldier_h", "soldier_i", "soldier_b") if n in K] or names
    for i in range(12):                                        # everybody somebody else, a twelfth of a cycle apart
        n = team[i % len(team)]
        F.group(K[n], [((i * 1.35, -20, 0) if not k else (i * 1.9 - 2.5, -23.5, 0), 0, 1, still(("run", "run_easy", "run_fast")[i % 3] if k else clip, i / 12, FIG[n]["looks"][(i // 9 + k) % len(FIG[n]["looks"])] & ~F.info()["gear"]["backpack"]))])
# all clips: x = 50
for i, clip in enumerate(J["clips"]):
    n = next((q for q in ("mechanic_f", "soldier_c", "sport", "cook", "sailor", "soldier_b", "soldier_a") if FIG[q]["owned"] & J["clips"][clip]["item"] or not J["clips"][clip]["item"]), "soldier_a") if J["clips"][clip]["item"] else names[(i * 4 + 1) % len(names)]
    n = {"kick": "sport", "keeper": "sport", "sunbathe": "sport", "march": "soldier_a", "salute": "soldier_f", "welcome": "officer", "wave": "soldier_g", "look_up": "soldier_c", "guard": "soldier_a", "console": "radar"}.get(clip, n)
    if n in ONE and clip not in ("welcome", "stir", "run_pan", "fish"):
        n = ("soldier_b", "mechanic_m", "soldier_d", "soldier_g", "soldier_f")[i % 5] if not J["clips"][clip]["item"] else next((q for q in ("sport", "soldier_d", "soldier_b", "mechanic_f") if FIG[q]["owned"] & J["clips"][clip]["item"]), n)
    put(n, clip, ((50 + 2.2 * (i // 10), (i % 10) * 1.6, 0) if clip != "sunbathe" else (47.5, 14.5, 0)), 200 if clip != "sunbathe" else 90, i, .3)
# a crowd at 25 m: x = 80
for i in range(48):
    many = [n for n in names if n not in ONE]
    n, f = ONE[i // 16] if i % 16 == 5 and ONE[i // 16] in K else many[(i * 7) % len(many)], (.70, 1.0, 1.34, .84, 1.18)[i * 3 % 5]
    put(n, ("walk", "talk", "stand", "listen", "wave", "march", "look_up", "pockets")[i % 8], (80 + (i * 7 % 12) * 1.7, (i * 5 % 16) * 1.5, 0), i * 77 % 360, i // 3 + i, (i * .37) % 1,
        **({} if n in ONE else dict(top=[v * f for v in FIG[n]["top"]], low=[v * (2.0 - f) for v in FIG[n]["low"]], skin=[v * (1.4, .75, 1.0)[i % 3] for v in (.17, .085, .05)])))
# the bunker with its people, far away from the rest
bx, by, bz = W.P.BUNKER
for part in ("bunker", "crewrooms"):
    hull = unreal.load_asset("/Game/Flight/Fort/Buildings/" + part)
    if hull:
        a = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(20000, 0, 0))
        a.static_mesh_component.set_static_mesh(hull)
if hull:
    c = types.SimpleNamespace(world=lambda x, y: (x - bx + 200, y - by), H=lambda x, y: 0.0)
    W.FRAMES["bunker"] = (bx, by, 0.0, 0.0)
    W.build(c, only=("bunker",))
# the same skin in full sun: head, neck and arms side by side
for i, n in enumerate(("sport", "officer", "soldier_c", "soldier_b")):
    put(n, "stand", (-16.0, 2.0 + i * 1.1, 0), 180, 0, .2 * i)
stage.cam("sun", (-18.6, 3.65, 1.5), look=(-16.0, 3.65, 1.2), fov=75)
stage.cam("lineup_a", (3.2, m * .18, 1.55), look=(0, m * .18, 1.05), fov=62)
stage.cam("lineup_b", (3.2, m * .52, 1.55), look=(0, m * .52, 1.05), fov=62)
stage.cam("lineup_c", (3.2, m * .85, 1.55), look=(0, m * .85, 1.05), fov=62)
stage.cam("faces_a", (1.75, 1.72, 1.62), look=(0, 1.72, 1.55), fov=62)
stage.cam("faces_b", (1.75, 6.3, 1.62), look=(0, 6.3, 1.55), fov=62)
stage.cam("faces_c", (1.75, 11.5, 1.62), look=(0, 11.5, 1.55), fov=62)
stage.cam("look2", (2.4 - 4, 4.6, 1.6), look=(-4, 4.6, 1.15), fov=80)
stage.cam("look3", (2.4 - 8, 9.6, 1.6), look=(-8, 9.6, 1.15), fov=80)
stage.cam("walk", (7.4, -11.5, 1.5), look=(7.4, -20, .95), fov=88)
stage.cam("run", (7.4, -30.5, 1.5), look=(7.4, -23.5, .95), fov=100)
stage.cam("clips_a", (46, 3.2, 2.0), look=(51, 3.2, .8), fov=75)
stage.cam("clips_b", (46, 11.2, 2.0), look=(51, 11.2, .8), fov=75)
stage.cam("crowd25", (55 - 0, 12, 1.7), look=(80, 12, 1.0), fov=35)
stage.cam("control", (200 + 47.5, -6.2, 1.75), look=(200 + 51, -14.5, 1.0), fov=80)
stage.cam("cards", (200 + 50.4, 4.0, 1.7), look=(200 + 52.0, 7.8, .9), fov=70)
stage.cam("meal", (200 + 50.6, 6.1, 1.45), look=(200 + 52.3, 7.7, .95), fov=60)
stage.cam("arms", (-2.3, 3.45, 1.5), look=(-4.0, 3.45, 1.25), fov=60)
stage.cam("cook", (200 + 46.6, 5.4, 1.6), look=(200 + 45.8, 7.5, 1.15), fov=70)
stage.cam("console", (200 + 52.6, -9.4, 1.45), look=(200 + 54.9, -10.7, .95), fov=65)
