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
        put(n, calm[(i + r) % 6], (-4.0 * r, i * 1.15, 0), 180 + 12 * ((i * 5 + r) % 3 - 1) if False else 12 * ((i * 5 + r) % 3 - 1), r, (i * .37) % 1)
m = len(names) * 1.15
# phases, seen from the side: x = 30
for k, clip in enumerate(("walk", "run")):
    c = J["clips"][clip]
    F.group(K["soldier_a"], [((30, i * 1.35, 0) if not k else (33.5, i * 1.35, 0), 0, 1, still(clip, i / 12, FIG["soldier_a"]["looks"][2 * k + 2])) for i in range(12)])
# all clips: x = 50
for i, clip in enumerate(J["clips"]):
    n = next((q for q in ("mechanic_f", "soldier_c", "sport", "cook", "sailor", "soldier_b", "soldier_a") if FIG[q]["owned"] & J["clips"][clip]["item"] or not J["clips"][clip]["item"]), "soldier_a")
    n = {"kick": "sport", "keeper": "sport", "sunbathe": "sport", "march": "soldier_a", "salute": "soldier_f", "welcome": "officer", "wave": "soldier_g", "look_up": "soldier_c", "guard": "soldier_a", "console": "radar"}.get(clip, n)
    put(n, clip, (50 + 2.2 * (i // 10), (i % 10) * 1.6, 0), 200 if clip != "sunbathe" else 90, i, .3)
# a crowd at 25 m: x = 80
for i in range(48):
    put(names[(i * 5) % len(names)], ("walk", "talk", "stand", "listen", "wave", "march", "look_up", "pockets")[i % 8], (80 + (i * 7 % 12) * 1.7, (i * 5 % 16) * 1.5, 0), i * 77 % 360, i, (i * .37) % 1)
# the bunker with its people, far away from the rest
bx, by, bz = W.P.BUNKER
hull = unreal.load_asset("/Game/Flight/Fort/Buildings/bunker")
if hull:
    a = stage.spawn(unreal.StaticMeshActor, (20000, 0, 0)) if hasattr(stage, "spawn") else unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(20000, 0, 0))
    a.static_mesh_component.set_static_mesh(hull)
    c = types.SimpleNamespace(world=lambda x, y: (x - bx + 200, y - by), H=lambda x, y: 0.0)
    W.FRAMES["bunker"] = (bx, by, 0.0, 0.0)
    W.build(c, only=("bunker",))
stage.cam("lineup_a", (3.2, m * .18, 1.55), look=(0, m * .18, 1.05), fov=62)
stage.cam("lineup_b", (3.2, m * .52, 1.55), look=(0, m * .52, 1.05), fov=62)
stage.cam("lineup_c", (3.2, m * .85, 1.55), look=(0, m * .85, 1.05), fov=62)
stage.cam("faces_a", (1.75, 1.72, 1.62), look=(0, 1.72, 1.55), fov=62)
stage.cam("faces_b", (1.75, 6.3, 1.62), look=(0, 6.3, 1.55), fov=62)
stage.cam("faces_c", (1.75, 11.5, 1.62), look=(0, 11.5, 1.55), fov=62)
stage.cam("look2", (2.4 - 4, 4.6, 1.6), look=(-4, 4.6, 1.15), fov=80)
stage.cam("look3", (2.4 - 8, 9.6, 1.6), look=(-8, 9.6, 1.15), fov=80)
stage.cam("walk", (22.5, 7.4, 1.4), look=(30, 7.4, .95), fov=62)
stage.cam("walk_side", (25.5, -3.0, 1.5), look=(31, 6, .8), fov=60)
stage.cam("clips", (41, 7.2, 3.6), look=(51, 7.2, .7), fov=70)
stage.cam("crowd25", (55 - 0, 12, 1.7), look=(80, 12, 1.0), fov=35)
stage.cam("control", (200 + 47.5, -6.2, 1.75), look=(200 + 51, -14.5, 1.0), fov=80)
stage.cam("cards", (200 + 50.4, 4.0, 1.7), look=(200 + 52.0, 7.8, .9), fov=80)
stage.cam("cook", (200 + 48.6, 6.0, 1.6), look=(200 + 45.8, 7.5, 1.1), fov=70)
