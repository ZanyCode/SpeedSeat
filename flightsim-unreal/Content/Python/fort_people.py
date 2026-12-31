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
CONTROL, MESS, PEN, HALL = (.40, .36, .28), (.52, .46, .34), (.40, .34, .25), (.36, .36, .32)
NAVY, BLUE = (.030, .040, .060), (.06, .08, .11)
CREW = dict(top=(2.0, 2.0, 2.0), low=NAVY)     # a striped shirt and blue trousers make a sailor of anybody (import_fort_people.STRIPES)
CALM = (.115, .110, .055)               # faded shirt
# frame, figure, clip, x, y, z, yaw, look, phase, extras
PEOPLE = [
    # ---- control room: operators at their consoles, one with coffee, one explains the football plan
    ("bunker", "radar", "watch", 55.4 - .70, 11.2 - .88, 0, 90, "headset+badge", .10, dict(room=CONTROL)),
    ("bunker", "soldier_f", "watch", 43.8 - .70, 14.2 - .88, 0, 92, "headset", .55, dict(room=CONTROL)),
    ("bunker", "soldier_a", "console", 56.2 - .70, 14.2 - .88, 0, 88, "headset", .80, dict(room=CONTROL)),
    ("bunker", "soldier_c", "console", 44.6 - .70, 11.2 - .88, 0, 95, "headset+glasses", .32, dict(room=CONTROL)),
    ("bunker", "soldier_g", "clipboard", 51.6, 12.1, 0, 60, "beret", .2, dict(room=CONTROL)),
    ("bunker", "soldier_b", "mug", 53.0, 12.7, 0, 200, "beret", .6, dict(room=CONTROL)),
    ("bunker", "soldier_d", "talk", 44.4, 6.4, 0, 175, "", .1, dict(room=CONTROL)),
    ("bunker", "mechanic_f", "listen", 42.9, 8.75, 0, -95, "scarf+headset", .5, dict(room=CONTROL)),
    # ---- mess of the bunker: people at the plates (0.4 m beside the middle of each table), two at cards, one before the chess board, the cook
    ("bunker", "soldier_g", "eat", 52.2 - .72, -7.6 - .4, 0, 0, "", .10, dict(room=MESS)),
    ("bunker", "sailor", "eat", 52.2 + .72, -7.6 + .4, 0, 180, "sailor", .45, dict(room=MESS)),
    ("bunker", "mechanic_f", "eat", 48.8 - .72, -7.6 - .4, 0, 0, "cap", .70, dict(room=MESS)),
    ("bunker", "soldier_b", "eat", 48.8 + .72, -7.6 + .4, 0, 180, "scarf", .25, dict(room=MESS)),
    ("bunker", "sport", "cards", 55.4 - .72, -7.6 + .4, 0, 0, "cap+moustache", .70, dict(room=MESS, low=(.10, .10, .045))),
    ("bunker", "soldier_d", "cards", 55.4 + .72, -7.6 - .4, 0, 180, "cap", .25, dict(room=MESS, top=(.30, .21, .10))),
    ("bunker", "soldier_a", "chess", 54.6, -5.24, 0, 90, "scarf", .3, dict(room=MESS)),
    ("bunker", "cook", "stir", 46.05, -6.40, 0, 180, "chef+apron+moustache", 0, dict(room=MESS)),
    # ---- dormitory: somebody has the day off
    ("bunker", "soldier_d", "sunbathe", 39.6, -10.4 + 1.05 - .02, 1.50, 90, "", .2, dict(room=MESS, bare=True, top=(.42, .40, .34))),
    ("bunker", "soldier_b", "guard", 29.0, 1.35, 0, 200, "beret+scarf", .4, dict(room=CONTROL)),
    # ---- rowing club in the submarine pen
    ("pen", "sailor", "talk", 95.75, -7.1, 2, -20, "sailor", .1, dict(room=PEN)),
    ("pen", "mechanic_f", "kneel", 97.98, -8.67, 2, 170, "cap", .4, dict(room=PEN)),
    ("pen", "soldier_b", "mug", 94.6, -5.6, 2, -60, "sailor", .7, dict(room=PEN, **CREW)),
    ("pen", "sport", "stand", 29.0, 13.6, 2, -90, "glasses", .3, dict(room=PEN)),
    ("pen", "soldier_d", "cheer", 27.6, 14.2, 2, -70, "", .1, dict(room=PEN, low=(.35, .05, .03))),
    # ---- workshop: at the benches and at the engine on its stand
    ("workshop", "mechanic_m", "bench", -6.57, -5.0, .02, 180, "", .2, dict(room=HALL)),
    ("workshop", "mechanic_f", "bench", -6.57, 5.9, .02, 180, "cap", .6, dict(room=HALL)),
    ("workshop", "mechanic_m", "bench", -6.57, 11.4, .02, 180, "scarf", .8, dict(top=(.09, .10, .11), low=(.09, .10, .11), room=HALL)),
    ("workshop", "soldier_c", "mug", 3.4, -2.6, .02, 255, "cap", .1, dict(room=HALL)),
    # ---- roof of the headquarters: invisible from the ground, not from the air
    ("hq", "sport", "sunbathe", 2.4, 2.0, 7.68, 100, "glasses", .1, {}),
    ("hq", "sport", "sunbathe", 2.5, 3.5, 7.68, 94, "moustache+cap", .6, dict(low=(.30, .05, .03))),
    ("hq", "soldier_a", "binoculars", 4.9, -7.5, 7.68, 15, "beret", .1, {}),
    ("hq", "officer", "stand", 4.8, -6.2, 7.68, -20, "officer+moustache+glasses", .5, {}),
    # ---- tables in front of the mess
    ("mess", "soldier_b", "sit_talk", 12 - .72, -8.5 + .5, -.02, 0, "beret+glasses", .1, {}),
    ("mess", "soldier_g", "table", 12 + .72, -8.5 + .55, -.02, 180, "cap+glasses", .5, {}),
    ("mess", "soldier_f", "sit_talk", 12 + .72, -8.5 - .45, -.02, 180, "beret", .7, {}),
    ("mess", "mechanic_m", "table", 12 - .72, -5.0 + .45, -.02, 0, "", .3, {}),
    ("mess", "soldier_d", "cards", 12 + .72, -5.0 + .4, -.02, 180, "sailor+glasses", .6, CREW),
    ("mess", "sport", "cards", 12 - .72, -5.0 - .45, -.02, 0, "moustache", .85, {}),
    # ---- gallery of the control tower
    ("tower", "soldier_f", "binoculars", 4.1, .8, 13.55, 10, "headset", .4, {}),
    ("tower", "radar", "point_up", 4.1, -.7, 13.55, -15, "headset", .1, {}),
    # ---- the radar dome dances
    ("radome", "soldier_f", "dance", .9, .4, .06, 150, "", .0, dict(room=(.55, .36, .42))),
    ("radome", "mechanic_f", "cheer", -.9, .9, .06, -30, "sailor", .35, dict(room=(.50, .40, .46), **CREW)),
    ("radome", "soldier_b", "dance", .2, -1.5, .06, 80, "glasses", .6, dict(room=(.62, .45, .28), top=(.42, .32, .18))),
    ("radome", "radar", "dj", -6.21, 0, .045, 0, "headset+badge", .2, dict(room=(.45, .36, .42))),
    # ---- harbour store: in the shade of the gate
    ("store", "mechanic_m", "lean", 7.55, 3.9, 0, 0, "", .3, dict(top=BLUE, low=BLUE)),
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
        if clip not in J["clips"]:                             # the table of the clips is older than this list: figures not imported yet
            clip = {"bench": "work", "chess": "sit", "table": "sit", "watch": "console", "mug_table": "table"}.get(clip, "stand")
        item = J["clips"][clip]["item"]
        if item and not J["figures"][fig]["owned"] & item and "alt" in o:
            clip, item = o["alt"], 0
        if item and not J["figures"][fig]["owned"] & item and not o.get("bare") and clip != "work":
            B.log(f"fort people: {fig} was made without what {clip} holds ({fr})")
        bits = sum(J["gear"][n] for n in look.split("+") if n) | (item & J["figures"][fig]["owned"] if not o.get("bare") else 0)
        res.append((fig, (wx, wy, lz + z), fy - yaw, F.data(clip, bits, phase, skin=SKINS[i * 7 % 4] if fig in ("soldier_d", "sport", "sailor") else tuple(v * (.70, 1.0, 1.42, .84, 1.2)[i * 3 % 5] for v in (.17, .085, .05)), top=o.get("top"), low=o.get("low"), J=J), o.get("room")))
    return res


SEATED = ("eat", "cards", "sit", "table", "sit_talk", "console", "watch", "mug_table", "chess")


def shades(c, only=None):
    """[(world position, yaw, length, width)] of the dark spots below people who sit in rooms (everybody brings the one under his feet along)"""
    res = []
    for (fig, at, yaw, data, room), row in zip(places(c, only), [p for p in PEOPLE if not only or p[0] in only]):
        clip = row[2]
        if not room or clip not in SEATED:
            continue
        f = math.radians(yaw)
        for ahead, long, wide in ((.0, .75, .80), (.36, .75, .70)):
            res.append(((at[0] + ahead * math.cos(f), at[1] + ahead * math.sin(f), at[2] - .01 + .022 + .001 * (len(res) % 5)), yaw, long, wide))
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
    S = shades(c, only)
    if S:
        a = F.group(F.unreal.load_asset("/Engine/BasicShapes/Plane"), [], "FortPeople_shade", tags=("FortPeople",))
        for comp in a.get_components_by_class(F.unreal.InstancedStaticMeshComponent):
            comp.set_material(0, F.shade_material())
            for (x, y, z), yaw, long, wide in S:
                comp.add_instance(F.unreal.Transform(F.unreal.Vector(x * 100, y * 100, z * 100), F.unreal.Rotator(roll=0, pitch=0, yaw=yaw), F.unreal.Vector(long, wide, 1)), True)
            comp.set_cull_distances(0, 4000)
            comp.set_editor_property("cast_shadow", False)
            comp.set_collision_profile_name("NoCollision")
    B.log(f"fort people: {sum(len(v) for v in many.values())} people in {len(many)} groups")
