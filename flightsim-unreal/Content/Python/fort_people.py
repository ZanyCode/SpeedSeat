"""People of Isla Tormenta who stay where they are: in rooms, on seats, on roofs (stage `people` of build_fort.py). Everybody who walks or stands
about outdoors belongs to FortLife.cpp.

Figures and clips: Tools/build_fort_people.py, import: import_fort_people.py. Positions are given in the frame of the building's MODEL
(Tools/fort_inside.py, fort_outside.py: x to the front, y to the LEFT, yaw counter-clockwise), so one can read them next to the furniture there.
"""
import importlib
import math
import os
import sys

import build_level as B
import import_fort_people as F

importlib.reload(F)
sys.path.insert(0, os.path.join(B.PROJ, "Tools"))
import fort_buildings_places as P  # noqa: E402

importlib.reload(P)
H = {h[0]: h for h in P.HOUSES}
_h = lambda n: (H[n][1], H[n][2], None, H[n][3])      # noqa: E731
# frame: local x, y, z of the ground (None: the terrain), yaw as fort_buildings.py puts it, light of the room (None: the engine's), metres at which the people vanish
FRAMES = {
    "bunker": (*P.BUNKER, 0.0), "pen": (*P.PEN, 0.0), "hq": _h("hq"), "mess": _h("mess"), "workshop": _h("workshop"), "radome": _h("radome"), "tower": _h("fort_tower"), "store": _h("store"),
}
CONTROL, MESS, PEN = (.40, .36, .28), (.52, .46, .34), (.40, .34, .25)
CALM = (.115, .110, .055)               # faded shirt
# frame, figure, clip, x, y, z, yaw, look, phase, extras
PEOPLE = [
    # ---- control room: operators at their consoles, one with coffee, one explains the football plan
    ("bunker", "radar", "console", 50.0 - .72, 14.2 - .98, .08, 90, "headset+badge", .10, dict(room=CONTROL)),
    ("bunker", "soldier_f", "console", 43.8 - .72, 14.2 - .98, .08, 92, "headset", .55, dict(room=CONTROL)),
    ("bunker", "soldier_a", "console", 56.2 - .72, 14.2 - .98, .08, 88, "headset", .80, dict(room=CONTROL)),
    ("bunker", "soldier_c", "console", 44.6 - .72, 11.2 - .98, .08, 95, "headset+glasses", .32, dict(room=CONTROL)),
    ("bunker", "soldier_g", "clipboard", 51.6, 12.1, 0, 60, "beret", .2, dict(room=CONTROL)),
    ("bunker", "soldier_a", "mug", 53.0, 12.7, 0, 200, "beret", .6, dict(room=CONTROL)),
    ("bunker", "soldier_d", "talk", 44.4, 6.4, 0, 175, "", .1, dict(room=CONTROL)),
    ("bunker", "soldier_f", "listen", 42.9, 8.75, 0, -95, "scarf+headset", .5, dict(room=CONTROL)),
    # ---- mess of the bunker: four at cards, one alone before the chess board, the cook
    ("bunker", "soldier_d", "cards", 52.2 - .72, -7.6 + .42, .01, 0, "", .10, dict(room=MESS)),
    ("bunker", "sailor", "cards", 52.2 - .72, -7.6 - .42, .01, 0, "sailor", .45, dict(room=MESS)),
    ("bunker", "sport", "cards", 52.2 + .72, -7.6 + .42, .01, 180, "cap", .70, dict(room=MESS, low=(.10, .10, .045))),
    ("bunker", "soldier_d", "cards", 52.2 + .72, -7.6 - .42, .01, 180, "cap", .25, dict(room=MESS, top=(.30, .21, .10))),
    ("bunker", "soldier_g", "sit", 54.6, -5.27, .08, 90, "scarf", .3, dict(room=MESS)),
    ("bunker", "cook", "stir", 45.87, -7.4, 0, 180, "chef+apron+moustache", 0, dict(room=MESS)),
    # ---- dormitory: somebody has the day off
    ("bunker", "soldier_d", "sunbathe", 39.6, -10.4 + 1.05 - .02, 1.575, 90, "", .2, dict(room=MESS, bare=True, top=(.42, .40, .34))),
    ("bunker", "soldier_b", "guard", 29.0, 1.35, 0, 200, "beret+scarf", .4, dict(room=CONTROL)),
    # ---- rowing club in the submarine pen
    ("pen", "sailor", "work", 96.3, -6.75, 2, -100, "sailor", .1, dict(room=PEN)),
    ("pen", "mechanic_f", "kneel", 98.2, -9.6, 2, 110, "goggles", .4, dict(room=PEN)),
    ("pen", "sailor", "mug", 94.6, -5.6, 2, -60, "scarf", .7, dict(room=PEN)),
    ("pen", "sport", "stand", 29.0, 13.6, 2, -90, "glasses", .3, dict(room=PEN)),
    ("pen", "sport", "cheer", 27.6, 14.2, 2, -70, "", .1, dict(room=PEN, low=(.35, .05, .03))),
    # ---- workshop: at the benches and at the engine on its stand
    ("workshop", "mechanic_m", "work", -6.35, -5.0, .02, 180, "cap", .2, {}),
    ("workshop", "mechanic_f", "work", -6.35, 5.9, .02, 180, "goggles", .6, {}),
    ("workshop", "mechanic_m", "work", -.2, -12.65, .02, -90, "goggles", .8, dict(top=(.09, .10, .11), low=(.09, .10, .11))),
    ("workshop", "mechanic_m", "mug", 3.6, -8.2, .02, 20, "headset", .1, {}),
    # ---- roof of the headquarters: invisible from the ground, not from the air
    ("hq", "sport", "sunbathe", 2.4, 2.0, 7.69, 100, "glasses", .1, {}),
    ("hq", "sport", "sunbathe", 2.5, 3.5, 7.69, 94, "", .6, dict(low=(.30, .05, .03))),
    ("hq", "soldier_c", "binoculars", 4.9, -7.5, 7.69, 15, "beret", .1, {}),
    ("hq", "officer", "stand", 4.8, -6.2, 7.69, -20, "officer+moustache+glasses", .5, {}),
    # ---- tables in front of the mess
    ("mess", "soldier_b", "sit_talk", 12 - .72, -8.5 + .5, -.03, 0, "beret+glasses", .1, {}),
    ("mess", "soldier_g", "sit", 12 + .72, -8.5 + .55, -.03, 180, "cap+glasses", .5, {}),
    ("mess", "soldier_f", "sit_talk", 12 + .72, -8.5 - .45, -.03, 180, "beret", .7, {}),
    ("mess", "mechanic_m", "cards", 12 - .72, -5.0 + .45, -.03, 0, "cap", .3, dict(alt="sit")),
    ("mess", "sailor", "cards", 12 + .72, -5.0 + .4, -.03, 180, "sailor+glasses", .6, {}),
    ("mess", "sport", "cards", 12 - .72, -5.0 - .45, -.03, 0, "glasses", .85, {}),
    # ---- gallery of the control tower
    ("tower", "soldier_c", "binoculars", 4.1, .8, 13.55, 10, "headset+glasses", .4, {}),
    ("tower", "radar", "point_up", 4.1, -.7, 13.55, -15, "headset", .1, {}),
    # ---- the radar dome dances
    ("radome", "soldier_f", "cheer", .9, .4, .06, 150, "", .0, dict(room=(.55, .36, .42))),
    ("radome", "sailor", "cheer", -.9, .9, .06, -30, "sailor", .35, dict(room=(.40, .42, .60))),
    ("radome", "sport", "cheer", .2, -1.5, .06, 80, "", .6, dict(room=(.62, .45, .28))),
    ("radome", "radar", "clipboard", -4.65, 0.1, .06, 180, "headset+badge", .2, dict(room=(.45, .36, .42))),
    # ---- harbour store: in the shade of the gate
    ("store", "sailor", "lean", 7.55, 3.9, 0, 0, "sailor+scarf", .3, {}),
]
SKINS = (None, (.30, .17, .11), (.13, .065, .038), (.22, .12, .072))


def places(c, only=None):
    """[(figure, world position, yaw, data, room)]"""
    J = F.info()
    res = []
    for i, (fr, fig, clip, x, y, z, yaw, look, phase, o) in enumerate(PEOPLE):
        if only and fr not in only:
            continue
        lx, ly, lz, fy = FRAMES[fr]
        if lz is None:
            lz = c.H(*c.world(lx, ly))
        a = math.radians(fy)
        px, py = x, -y                                          # models look to the left with +y, the engine to the right
        wx, wy = c.world(lx + px * math.cos(a) - py * math.sin(a), ly + px * math.sin(a) + py * math.cos(a))
        item = J["clips"][clip]["item"]
        if item and not J["figures"][fig]["owned"] & item and "alt" in o:
            clip, item = o["alt"], 0
        bits = sum(J["gear"][n] for n in look.split("+") if n) | (item & J["figures"][fig]["owned"] if not o.get("bare") else 0)
        res.append((fig, (wx, wy, lz + z), fy - yaw, F.data(clip, bits, phase, skin=SKINS[i * 7 % 4] if fig in ("soldier_d", "sport", "sailor") else None, top=o.get("top"), low=o.get("low"), J=J), o.get("room")))
    return res


def build(c, only=None):
    K = F.meshes()
    many = {}
    for fig, at, yaw, data, room in places(c, only):
        many.setdefault((fig, room, round(at[0] / 80), round(at[1] / 80)), []).append((at, yaw, 1.0, data))
    for i, ((fig, room, *_), L) in enumerate(many.items()):
        if fig not in K:
            B.log(f"fort people: no figure {fig}")
            continue
        a = F.group(K[fig], L, f"FortPeople_{fig}_{i}", tags=("FortPeople",), room=room)
        for comp in a.get_components_by_class(F.unreal.InstancedStaticMeshComponent):
            comp.set_cull_distances(0, 6000 if room else 45000)
            comp.set_editor_property("cast_shadow", not room)
            comp.set_collision_profile_name("NoCollision")
    B.log(f"fort people: {sum(len(v) for v in many.values())} people in {len(many)} groups")
