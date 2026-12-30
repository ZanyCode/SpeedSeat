"""Stage `effects` of build_fort.py: empty actors with tags that say where it smokes, shines and sounds on Isla Tormenta, and which rooms echo
(FortEffects.h, FortSound.h). The floodlights on masts and the generators come from the buildings and the vehicles. No draw calls, nothing solid."""
import math
import os
import sys

import unreal

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Tools"))


def build(c):
    sys.modules.pop("fort_buildings_places", None)
    import fort_buildings_places as P

    n = 0

    def ground(x, y):
        return c.H(*c.world(x, y))

    def mark(tags, x, y, z, yaw=0.0, pitch=0.0):
        nonlocal n
        a = c.spawn(unreal.TargetPoint, (*c.world(x, y), z), (pitch, yaw, 0), tags.split()[0].replace(":", "_"))
        a.tags = [unreal.Name(t) for t in tags.split()]
        n += 1

    def at(house, f, s, up):
        """metres before the front, y as in the model of the house (the import mirrors it), above the ground of the house -> x, y, z, yaw"""
        s = -s
        _, x, y, yaw, *_ = house
        a = math.radians(yaw)
        return x + f * math.cos(a) - s * math.sin(a), y + f * math.sin(a) + s * math.cos(a), ground(x, y) + up, yaw

    H = {}
    for h in P.HOUSES:
        H.setdefault(h[0], []).append(h)

    # ---- smoke
    m = H["mess"][0]
    mark("FortFx:kitchen:1.0", *at(m, -3.2, -8.0, 8.55))
    mark("FortFx:chimney:0.5", *at(m, -3.2, -6.6, 7.95))
    x, y, z, yaw = at(m, -7.3, 2.0, 2.3)
    mark("FortFx:steam:0.5", x, y, z, yaw + 180)                       # behind the kitchen
    mark("FortFx:barbecue:1.1 FortSound:fire", -420, 262, ground(-420, 262) + 0.12)      # the evening round sits here
    w = H["workshop"][0]
    mark("FortFx:weld", *at(w, 0.75, -13.1, 1.15))                     # the engine on its stand

    # ---- sound
    mark("FortSound:workshop", *at(w, 1.0, 2.0, 2.0))
    mark("FortSound:radio", *at(m, 7.6, 3.6, 2.4))
    mark("FortSound:radio:0.6", *at(w, -7.0, 5.5, 1.4))
    for y in (-400.0, -250.0, -110.0):
        mark("FortSound:harbour", P.QUAY["x"] + 1, y, 1.5)
    mark("FortSound:pen", 565, -330, 3.0)
    mark("FortSound:bunker", 505, 330, 62.5)
    mark("FortSound:bunker:0.8", 545, 330, 62.5)

    # ---- rooms that echo: half sizes in metres
    mark("FortRoom:bunker:42:50:6", 528.5, 330, 64.0)
    mark("FortRoom:pen:60:32:16", 565, -330, 6.0)
    mark("FortRoom:pen:9.5:9.5:27", 760, 60, 125.0)                    # the shaft of the silo
    mark("FortRoom:hall:8.3:15.3:4.5", *at(w, 0, 0, 4.0))
    q = [(570, 323, 61), (760, 210, 82), (760, 71, 100)]                # tunnel from the bunker to the silo
    for a, b in zip(q[:-1], q[1:]):
        d = math.dist(a[:2], b[:2])
        mark(f"FortRoom:bunker:{math.dist(a, b) / 2 + 2:.0f}:4:4", (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2 + 1.8,
             math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), math.degrees(math.atan2(b[2] - a[2], d)))

    # ---- lamps over the doors and along the quay
    for h in H["barrack"]:
        mark("FortFx:lamp:0.8", *at(h, h[4] + 0.6, 0, 2.95))
    mark("FortFx:lamp", *at(m, 9.5, 0, 2.6))
    mark("FortFx:lamp", *at(H["hq"][0], H["hq"][0][4] + 0.7, 0, 3.0))
    for h in H["guardhouse"]:
        mark("FortFx:lamp:0.7", *at(h, h[4] + 0.5, 0, 2.7))
    for s in (-9.9, 0, 9.9):
        mark("FortFx:lamp", *at(w, 8.6, s, 4.9))
    for bx, by, rd in ((*P.BARRIERS[0][1:], 246.0), (*P.BARRIERS[1][1:], 228.0), (*P.BARRIERS[2][1:], 322.0)):
        a = math.radians(rd)
        x, y = bx + 3 * math.cos(a) - 6.2 * math.sin(a), by + 3 * math.sin(a) + 6.2 * math.cos(a)
        mark("FortFx:lamp:0.7", x, y, ground(x, y) + 2.7)
    x, y, z = P.BUNKER
    for s in (-3.6, 6.2):
        mark("FortFx:lamp:1.2", x - 0.32, y - s, z + 5.68)              # in the two housings over the portal (fort_inside.py: portal)

    # street lamps (Tools/build_props.py: lamp_post, the arm towards its +x), small amber lamps along the edge of the apron
    for name, x, y, yaw in P.PROPS:
        if name == "kit:lamp_post":
            a = math.radians(yaw)
            mark("FortFx:lamp:2.2", x + 1.48 * math.cos(a), y + 1.48 * math.sin(a), ground(x, y) + 5.25)
    for i in range(11):
        for x in (-825.0, -713.0):
            mark("FortFx:lamp:0.4", x, 130.0 + 40 * i, ground(x, 130.0 + 40 * i) + 0.45)

    # ---- red lamps on everything high
    mast = H["mast"][0]
    mark("FortFx:red", *at(mast, 0, 0, 27.2))
    mark("FortFx:red:0.7", *at(H["fort_tower"][0], 0, 0, 21.5))
    mark("FortFx:red:0.7", *at(H["water_tower"][0], 0, 0, 14.5))
    c.log(f"  effects: {n} marks")
