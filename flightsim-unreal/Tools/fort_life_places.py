"""Where the garrison of Isla Tormenta works, walks and plays, hour by hour (read by make_fort_life.py). Metres, local: x = north, y = east;
headings in degrees, 0 = north, 90 = east. Doors come from the level (tags FortHome:<name>) once somebody has run the game with -fortbake."""
import json
import math
import os
import random
import struct
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TAGS = os.path.join(HERE, "out", "fort_tags.json")
TAGS = json.load(open(TAGS, encoding="utf-8")) if os.path.exists(TAGS) else {}

# door: x, y, heading out of the house
HOMES = {
    "kaserne_1": (-556, -20, 0), "kaserne_2": (-556, 30, 0), "kaserne_3": (-556, 80, 0), "kueche": (-505, 130, 0), "wache": (-385, 180, 0), "werkstatt": (-505, 520, 0),
    "tower": (-835, 560, 0), "hafenbuero": (-262, -120, 0), "bunker": (470, 330, 180), "shelter_1": (-735, 662, 180), "radarhaus": (838, 640, 180), "silohaus": (735, 95, 0),
}
PITCH = (-535, 225, 90, 27, 17)             # middle, heading of its long side, half length, half width
PARADE = (-440, 60, 15, 24)                 # middle, half along x, half along y

# the follow-me car: its own place; where a visitor's aircraft is parked; the runway; the way from the runway to the stand
GUIDE = {"home": (-762, 262, 180), "stand": (-790, 330), "runway": (-900, -650, -900, 950), "tour": (5, -794, 246, -774, 252, -774, 402, -812, 402, -812, 246), "exit": (-900, 235, -870, 250, -835, 250, -808, 285)}

BOATS = [(0, -180), (-20, -420), (10, -720), (0, -1000), (-60, -1300), (-150, -1700), (100, -1800), (80, -1350), (90, -1000), (110, -720), (170, -450), (200, -250), (140, -130)]


def row(x, y, n, dx, dy, yaw, clip, lo, hi):
    return [(x + dx * i, y + dy * i, yaw, clip, lo, hi) for i in range(n)]


def ring(x, y, r, n, clip, lo, hi, out=False, a0=0):
    return [(x + r * math.cos(math.radians(a0 + 360 * i / n)), y + r * math.sin(math.radians(a0 + 360 * i / n)), a0 + 360 * i / n + (0 if out else 180), clip, lo, hi) for i in range(n)]


def knot(x, y, n, lo, hi, seed, r=1.0, clips=("talk",)):
    """people who stand together: no circle, no two equal distances, all turned roughly to each other"""
    g, out = random.Random(seed), []
    a0 = g.uniform(0, 360)
    for i in range(n):
        a, q = math.radians(a0 + 360 * (i + g.uniform(-.22, .22)) / n), r * g.uniform(.72, 1.3)
        px, py = x + q * math.cos(a), y + q * math.sin(a)
        out.append((px, py, math.degrees(a) + 180 + g.uniform(-28, 28), clips[i % len(clips)], lo, hi))
    return out


def shade(x, y, yaw, clips, lo=60, hi=240):
    """on the two benches at the table under a camouflage net (fort_outside.py: shade)"""
    c, q, out = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), []
    for i, clip in enumerate(clips):
        u, v, a = (-.62, .30, .55, -.44, -.03)[i], (.05, 1.45)[i % 2], (-90, 90)[i % 2]
        a += (11, -9, -13, 8, 6)[i]                                   # half turned to whoever is talking
        out.append((x + u * c + v * q, y + u * q - v * c, yaw + a, "table" if clip == "sit" else clip, lo, hi))      # forearms on the table
    return out


def bench(x, y, yaw, clips, lo=60, hi=240):
    c, q = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x - v * q, y + v * c, yaw + t, clip, lo, hi) for v, t, clip in zip((-.42, .46), (6, -8), clips)]


# ---- things one works at: name -> x, y, yaw, outline in its own frame (x forwards, y right: x0, x1, y0, y1); what stands in the level is read from
# the places of the vehicles and houses, so a check finds everybody who was forgotten when something moved
WORKERS = {"engine": .60, "work": .55, "bench": .45, "kneel": .55, "hose": .60}      # clip -> m from the person to his hands
SITTERS = ("sit", "sit_talk", "table", "cards", "eat")


def pieces():
    r = {}
    try:
        import fort_buildings_places as B
        import fort_vehicle_places as V
    except ImportError:
        return r
    size = json.load(open(os.path.join(HERE, "fort_vehicles.json"), encoding="utf-8"))["size"]
    for kind, name, x, y, yaw, _ in V.PLACES:
        if kind == "helicopter":      # the cabin at the height of the hands, and the main wheels
            r[f"{kind}:{name}"] = (x, y, yaw, -1.9, 3.2, -1.05, 1.05)
            r[f"{kind}_wheels:{name}"] = (x, y, yaw, -.93, -.27, -1.70, 1.70)
        elif "SM_Fort" + V.MESHES[kind][0] in size:
            a, b = (size["SM_Fort" + V.MESHES[kind][0]][k] for k in ("min", "max"))
            r[f"{kind}:{name}"] = (x, y, yaw, a[0], b[0], -1.6 if kind == "radar" else a[1], b[1])      # the radar truck without its table and generator beside it
    w = next(h for h in B.HOUSES if h[0] == "workshop")
    for i, y in enumerate((-11, -5.5, 5.5, 11)):
        r[f"workshop:bench_{i + 1}"] = (w[1], w[2], w[3], -7.75, -6.85, -y - 2.2, -y + 2.2)
    r["workshop:engine"] = (w[1], w[2], w[3], -.8, .8, 13.2, 13.8)
    r["workshop:pit"] = (w[1], w[2], w[3], -1.0, 6.0, -.55, .55)
    for i, x in enumerate((-10, -15, -26)):
        r[f"shelter_2:bench_{i + 1}"] = (-735.0, dict(B.SHELTERS)["shelter_2"], 180, x - 1.2, x + 1.2, -10.05, -9.15)
    s = size.get("SM_FortLauncher")
    for i, (x, y, yaw) in enumerate(launchers()):
        a, b = (s["min"], s["max"]) if s else ((-5.4, -1.6), (5.4, 1.6))
        r[f"launcher:{i + 1}"] = (x, y, yaw + 180, a[0], b[0], a[1], b[1])
    return r


def launchers():
    """middle and heading of the entrance of the six emplacements, as fort_buildings.py puts them"""
    m = json.load(open(os.path.join(HERE, "fort_layout.json"), encoding="utf-8"))
    ends = [p for q in m["roads"].values() for p in (q[0], q[-1])]
    r = []
    for q in sorted(m["launchers"], key=lambda q: q["id"]):
        x, y = q["pos"]
        e = min(ends, key=lambda p: math.hypot(p[0] - x, p[1] - y))
        r.append((x, y, math.degrees(math.atan2(e[1] - y, e[0] - x))))
    return r


def seats():
    """benches and logs: x, y, yaw, half depth, half length (the length lies across the yaw)"""
    r = []
    try:
        import fort_buildings_places as B
    except ImportError:
        return r

    def put(x, y, yaw, u, v, a, d, n):
        c, q = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        r.append((x + u * c - v * q, y + u * q + v * c, yaw + a, d, n))
    for t in (*B.PROPS, *B.DENSE, *(h[:4] for h in B.HOUSES), ("campfire", -420, 262, 0)):      # the fire: fort_buildings.py
        if t[0] == "kit:bench":
            put(*t[1:4], 0, 0, 0, .28, .95)
        elif t[0] == "shade":
            for v in (-.05, -1.45):
                put(*t[1:4], 0, v, 90, .18, 1.1)
        elif t[0] == "scoreboard":
            for v in (-1.8, 0, 1.8):
                put(*t[1:4], 2.75, v, 0, .15, .86)
        elif t[0] == "campfire":
            for i in range(5):
                a = 60 * (i + .5)
                put(*t[1:4], 2.6 * math.cos(math.radians(a)), -2.6 * math.sin(math.radians(a)), -a, .25, .85)
    return r


def at_piece(name, along, side, clip, lo, hi, gap=None, up=0):
    """somebody who works at a piece: side +x/-x/+y/-y of its outline, along = place on that side (in the frame of the piece)"""
    if name not in PIECES:
        return []
    x, y, yaw, x0, x1, y0, y1 = PIECES[name]
    g = gap or {"engine": .48, "bench": .34, "work": .42, "kneel": .50, "hose": .45}[clip]
    u, v, a = {"+x": (x1 + g, along, 180), "-x": (x0 - g, along, 0), "+y": (along, y1 + g, -90), "-y": (along, y0 - g, 90)}[side]
    c, q = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x + u * c - v * q, y + u * q + v * c, yaw + a, clip, lo, hi, *((up,) if up else ()))]


PIECES = pieces()


def beside(x, y, yaw, u, v):
    c, q = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return x + u * c - v * q, y + u * q + v * c


def pile(x, y, yaw, n=2):
    """crates on and beside a pallet, from which something is carried away: props (mesh, x, y, m over the ground, yaw, scale)"""
    L = [("pallet", 0, 0, 0, 3, 1.15), ("crate", -.27, .02, .15, 4, 1.5), ("crate", .32, -.03, .15, 93, 1.4), ("crate", .02, 0, .52, -8, 1.45), ("crate_long", -.1, 1.15, 0, 87, 1.1), ("crate_long", -.08, 1.17, .27, 94, 1.05),
         ("box_green", 1.05, .35, 0, 25, 1.0), ("pallet_tarp", -1.75, .3, 0, -6, 1.15), ("crate_open", 1.0, -.55, 0, 70, 1.05), ("sack", -.9, 1.35, 0, 20, 1.0), ("sack", -1.35, 1.5, 0, 75, .95)]
    return [(m, *beside(x, y, yaw, u, v), z, yaw + a, s) for m, u, v, z, a, s in L[:4 + n * 3]]


SPOTS = {
    # the barriers: a guard on each side of the road, where the vehicles of his lane stop (2 m before the arm, 3.75 m from the middle)
    "wache_west": [(-641.46, -302.13, 293, "idle", 120, 300), (-633.30, -299.73, 113, "idle", 120, 300)],
    "wache_hafen": [(-354.33, -182.15, 344, "idle", 120, 300), (-350.7, -173.2, 168, "idle", 120, 300)],
    "wache_bunker": [(248.65, 434.41, 358, "idle", 120, 300)],
    "bunkertor": [(468, 319, 180, "idle", 90, 240), (468, 341, 180, "idle", 90, 240)],
    "wache_lager": [(-369.2, 195.75, 8, "idle", 120, 300), (-369.2, 204.25, 352, "idle", 120, 300)],      # each at his pillar
    # in front of the headquarters: over a map
    "stab": [(-440.9, 6.1, 80, "clipboard", 40, 120), (-438.9, 6.5, 235, "talk", 40, 120), (-439.5, 8.2, 285, "talk", 40, 120)],
    # beside the pitch: on the benches, and standing at the line
    "zuschauer": [(-514.75, y, yaw, c, 60, 240) for y, yaw, c in ((227.35, 186, "sit"), (226.45, 168, "sit_talk"), (223.6, 178, "sit"), (222.75, 193, "sit_talk"))]
                 + bench(-514.8, 208, 180, ("sit_talk",)) + bench(-514.8, 233, 180, ("sit", "sit_talk")) + bench(-514.8, 243, 180, ("sit_talk", "sit"))
                 + [(-515.4, 215.5, 190, "cheer", 60, 200), (-515.2, 220.4, 172, "cheer", 60, 200), (-513.4, 210.4, 160, "talk", 60, 200), (-515.5, 230.0, 195, "cheer", 60, 200), (-515.6, 236.0, 172, "cheer", 60, 200), (-513.4, 240.2, 205, "talk", 60, 200)],
    # the crews of the helicopters: what is to be done today
    "lage": [(-752.9, 499.4, 25, "point", 60, 200), (-751.6, 497.6, 78, "clipboard", 60, 200), (-751.3, 501.3, 215, "listen", 60, 200), (-752.6, 502.3, 252, "talk", 60, 200), (-754.6, 500.9, 330, "talk", 60, 200)],
    # the camp: benches, tables in the shade, smokers under the trees, against the wall of the barracks
    "netz": shade(-400, 236, 90, ("cards", "cards", "sit_talk", "sit"), 300, 900),      # a round that stays, beside the way to the pitch
    "lager": shade(-516.5, 68.5, 90, ("cards", "cards", "sit", "sit_talk")) + bench(-552.6, -8, 0, ("sit", "sit_talk")) + bench(-552.6, 42, 0, ("sit_talk", "sit")) + bench(-552.6, 92, 0, ("sit",))
             + knot(-490.6, 104.0, 3, 40, 160, 5, .9, ("smoke", "talk", "smoke")) + knot(-490.9, 119.0, 3, 40, 160, 8, .85, ("talk", "smoke", "talk")) + [(-519.5, 60.4, 0, "sit", 60, 240), (-519.5, 76.6, 0, "sit_talk", 60, 240)] + shade(-503, 3.5, 0, ("sit_talk", "sit", "cards")) + shade(-493, 56, 0, ("sit", "sit_talk"))
             + [(-447.5, 117.4, 90, "point", 60, 200), (-449.0, 117.6, 60, "talk", 60, 200)] + knot(-401.0, 137.5, 2, 40, 160, 4, .8, ("smoke", "talk")),      # the garden, the vehicle place
    # the canteen: a line at the door, those who have got theirs at the tables
    "essen": [(-502.3 + u, 130.1 + v, a, c, 25, 60) for u, v, a, c in ((0, 0, 176, "queue"), (.95, .28, 196, "queue"), (2.35, -.22, 28, "talk"), (3.12, .12, 202, "listen"), (4.75, .5, 170, "queue"), (5.5, 1.15, 250, "talk"), (6.45, .35, 95, "queue"), (8.1, .9, 188, "queue"))]      # two and two in conversation, gaps between
             + shade(-488, 176, 0, ("eat", "eat", "eat", "eat", "sit_talk")) + shade(-557.5, 212, 0, ("eat", "eat", "sit_talk", "eat")) + knot(-497.5, 141, 3, 60, 200, 3, .85, ("talk", "smoke", "talk")) + knot(-496.5, 161.5, 3, 60, 200, 11, .9, ("smoke", "talk", "talk")),
    "feuer": [(-420 + 2.6 * math.cos(math.radians(a + d)), 262 + 2.6 * math.sin(math.radians(a + d)), a + d + 180 - 1.6 * d, "sit", 120, 400) for a in (90, 150, 210, 270, 330) for d in (-9.5, 9.5)]
             + [(-416.6, 264.2, 215, "talk", 60, 200), (-416.0, 263.1, 190, "talk", 60, 200), (-423.9, 264.6, 325, "idle", 60, 200), (-424.6, 263.6, 350, "idle", 60, 200), (-421.0, 257.6, 75, "talk", 60, 200)] + knot(-429, 255, 3, 40, 120, 4, clips=("talk", "smoke", "talk")),
    # the yard: at the open bonnets of the two lorries, at a wheel, on the floor of the workshop, a break in the shade
    "werkstatt": at_piece("lorry_tarp:hof_2", 2.55, "+y", "kneel", 60, 200) + [(-440.9, 526.6, 200, "pass", 60, 200)] + at_piece("lorry_tarp:hof_3", 2.55, "-y", "kneel", 60, 200) + [(-443.6, 543.1, 62, "talk", 60, 200)]
                 + at_piece("workshop:bench_1", 9.7, "+x", "bench", 60, 200) + at_piece("workshop:bench_4", -9.7, "+x", "bench", 60, 200) + at_piece("workshop:pit", 2.2, "-y", "kneel", 60, 200) + [(-508.5, 518.3, 149, "talk", 60, 200)]
                 + at_piece("car:reihe_wagen_2", 1.22, "+y", "kneel", 40, 120) + shade(-425, 470, 0, ("sit", "sit_talk")),
    # one on the box, bent into the open engine, one who hands him what he needs: nearly always
    "schrauber": at_piece("lorry_repair:hof_1", -.12, "+x", "engine", 600, 1200, gap=.24, up=.6) + [(-440.75, 503.35, 243, "pass", 600, 1200)],
    # the welder at the engine on its stand: nearly always there, or the sparks would burn for nobody
    "schweissen": at_piece("workshop:engine", .75, "-y", "engine", 900, 1500),
    # the quay: at the stack of crates and the trailer, a break in the shade
    "hafen": [(-216.9, -211.9, 188, "guide", 120, 300), (-215.6, -216.2, 110, "clipboard", 60, 200), (-215.3, -214.9, 215, "talk", 60, 200), (-216.3, -219.2, 40, "talk", 60, 200), (-215.4, -218.4, 230, "listen", 60, 200), (-218.9, -280.6, 10, "clipboard", 60, 200), (-218.0, -279.1, 215, "talk", 60, 200)] + shade(-262, -272, 0, ("cards", "cards", "sit")) + knot(-203.4, -366.5, 2, 40, 100, 9, .7, ("talk", "clipboard")),
    # at the patrol boat: two make a line fast at the bollards (y -165 and -155, 1.3 m behind the edge), one who tells them how
    "leinen": [(-196.27, -168.2, 90, "rope", 200, 500), (-198.0, -166.0, 308, "guide", 100, 300), (-196.27, -151.8, 270, "rope", 200, 500), (-198.1, -153.6, 45, "listen", 100, 300)],
    # where the porters fetch and bring, and along the parked rows
    "ladung": [(-450.0, 548.3, 238, "pass", 100, 300), (-453.8, 549.8, 306, "clipboard", 60, 200), (-469.6, 525.6, 58, "pass", 100, 300)]
              # the forklift with its pallet: who waves it in, and who knows where it belongs
              + [(*beside(-486, 566, 200, 6.6, .5), 24, "guide", 120, 300), (*beside(-486, 566, 200, 6.9, 2.3), 350, "clipboard", 60, 200)]
              + at_piece("lorry_tarp:reihe_hof_1", -2.0, "-y", "kneel", 60, 200) + at_piece("lorry_fuel:reihe_hof_7", 0, "-x", "hose", 90, 240) + knot(-438.3, 508.6, 3, 60, 200, 21, .85, ("talk", "smoke", "listen"))
              + [(-438.6, 534.2, 80, "clipboard", 60, 200), (-439.6, 535.9, 300, "listen", 60, 200), (-437.7, 536.0, 235, "talk", 60, 200)],
    "ladung_vorfeld": [(-788.9, 423.3, 65, "pass", 100, 300), (-785.6, 424.9, 200, "clipboard", 60, 200)] + knot(-757.6, 441.3, 3, 60, 200, 13, .85, ("talk", "listen", "talk")),
    # beside the parade ground: those who count the time
    "ausbilder": [(-457.6, 85.2, 338, "point", 60, 200), (-458.7, 84.2, 20, "clipboard", 60, 200), (-456.9, 87.0, 248, "talk", 60, 200)],
    "angeln": row(-197.5, -90, 3, 0, -7, 0, "fish", 300, 900),
    # the apron: engines of the helicopters, the hose, and the one with the paddles beside the follow-me car
    "vorfeld": at_piece("helicopter:kolibri_1", 1.2, "-y", "work", 90, 240) + at_piece("helicopter_wheels:kolibri_1", -.6, "-y", "kneel", 60, 150) + at_piece("helicopter:kolibri_3", .4, "+y", "work", 60, 200)
               + at_piece("helicopter_wheels:kolibri_3", -.6, "+y", "kneel", 60, 150) + at_piece("helicopter:kolibri_4", 1.4, "-y", "work", 60, 150) + at_piece("helicopter:kolibri_2", .5, "-y", "hose", 90, 240),
    "einweiser": [(-756.8, 259.0, 215, "signal", 300, 900)],
    "shelter": at_piece("shelter_2:bench_1", -10.3, "+y", "bench", 60, 200) + at_piece("shelter_2:bench_2", -14.7, "+y", "bench", 60, 200) + at_piece("shelter_2:bench_3", -26, "+y", "bench", 60, 200) + knot(-747.6, 748.2, 3, 30, 80, 6, .8, ("talk", "smoke", "listen")) + [(-744.6, 714.0, 25, "clipboard", 60, 200), (-741.2, 744.2, 205, "pass", 100, 300)],
    "gipfel": [(806, 590, 200, "look_up", 60, 160), (800, 650, 300, "idle", 60, 160)] + at_piece("radar:gipfel", -3.2, "-y", "kneel", 60, 160),
    "silo": at_piece("generator:silo", -.2, "+y", "work", 60, 160) + [(775, 90, 270, "talk", 40, 100), (775.3, 88.8, 80, "talk", 40, 100), (730, 30, 45, "idle", 40, 100)],
}
def stills():
    """who never leaves his place: figure, clip, x, y, m over the ground, m round him where the ground is, yaw, hours; and small things of mine (mesh, x, y, m over the ground, yaw, scale)"""
    r, p = [], []
    try:
        import fort_buildings_places as B
        import fort_vehicle_places as V
    except ImportError:
        return r, p
    for i, (arm, _, seat, _) in enumerate(B.GATES.values()):      # nobody in the huts: one does not see through their panes
        x, y = beside(*seat, arm, -.02, .48)                    # on the folding chair (fort_outside.py: guard_seat)
        r.append((("soldier_d", "soldier_f", "soldier_b")[i], "table", x, y, 0, 1.2, arm - 12, 0, 24))
    for kind, name, x, y, yaw, _ in V.PLACES:
        if kind == "forklift":                                  # hips at 1.08 m (fort_vehicles.json), those of the clip at .53
            r.append(("sailor" if name == "hafen" else "mechanic_m", "sit", *beside(x, y, yaw, -.25, 0), .55, 2.0, yaw, 6, 18.5))
            p += [("pallet_tarp", *beside(x, y, yaw, 1.78, 0), .10, yaw, 1.15)]
        # somebody at the tail of the bed takes the crates in or hands them down: on his knees under the canvas, upright on the open one
        if name in ("hof_3", "kantine") or (kind, name) == ("lorry_open", "vorfeld"):
            r.append(({"hof_3": "soldier_f", "kantine": "soldier_b"}.get(name, "mechanic_f"), "pass" if kind == "lorry_open" else "kneel", *beside(x, y, yaw, -2.95, .25), 1.25, 5.0, yaw + 176, 7, 18))
            p += [("crate", *beside(x, y, yaw, u, v), 1.25 + z, yaw + a, s) for u, v, z, a, s in ((-1.6, -.72, 0, 4, 1.5), (-1.0, -.70, 0, -3, 1.4), (-1.1, .70, 0, 88, 1.5), (-1.3, -.71, .38, 6, 1.4))]
        if (kind, name) == ("lorry_repair", "hof_1"):
            p += [("crate", *beside(x, y, yaw, 4.27, .12), 0, yaw + 90, 2.6)]
        if (kind, name) == ("lorry_tarp", "hof_2"):             # on his back under the frame, the legs look out
            r.append(("mechanic_m", "sunbathe", *beside(x, y, yaw, .45, 1.25), 0, 2.6, yaw + 90, 6.5, 18))
    p += pile(-471.0, 527.2, 48, 2)                             # what goes onto the lorry in the yard
    p += pile(-505.2, 108.6, 96, 1)                             # what comes off the kitchen lorry
    return r, p


RANKS = {        # clip, m/s, files, m apart, m half width; the corners of the round
    # porters: with a crate on the first half of the round, back without: crates to the patrol boat, trailer to lorry, crates to lorry
    "traeger_kai": ("carry", 1.2, 1, 8.0, .5, [(-223, -349), (-200, -384), (-202, -387), (-226, -351)]),
    "traeger_vorfeld": ("carry", 1.2, 1, 9.0, .5, [(-757, 437.8), (-790.5, 429.2), (-791.8, 425.4), (-757.5, 433.4)]),
    "traeger_hof": ("carry", 1.2, 1, 6.7, .5, [(-467.6, 528.6), (-451.8, 545.0), (-453.6, 547.0), (-469.6, 530.4)]),
    "traeger_kueche": ("carry", 1.15, 1, 5.2, .5, [(-495.0, 101.6), (-498.8, 102.6), (-499.6, 111.0), (-502.6, 110.6), (-502.4, 101.6), (-497.4, 98.8)]),
    "traeger_shelter": ("carry", 1.2, 1, 7.6, .5, [(-742.6, 741.6), (-745.8, 737.5), (-745.8, 722.5), (-741.6, 717.4), (-743.2, 714.8), (-748.6, 720.5), (-748.6, 739.5), (-744.8, 743.6)]),
    "trupp": ("march", 1.5, 3, 1.6, .55, [(-452, 40), (-428, 40), (-428, 80), (-452, 80)]),
    "trupp_2": ("march", 1.5, 3, 1.6, .55, [(-428, 80), (-452, 80), (-452, 40), (-428, 40)]),      # the same round, half of it behind
    "streife_lager": ("walk", 1.3, 2, 1.3, .55, [(-584, -52), (-584, 100), (-584, 292), (-470, 293), (-376, 292), (-376, 130), (-376, -20), (-470, -48)]),
    "streife_hof": ("walk", 1.3, 2, 1.3, .55, [(-552, 466), (-552, 556), (-503, 638), (-498, 575), (-470, 480)]),
    "streife_flug": ("walk", 1.35, 2, 1.3, .55, [(-855, 250), (-855, 520), (-833, 540), (-833, 130)]),
}
# how many, role, home, hours:what; figures are chosen from those that exist for the role
PEOPLE = [
    (2, "guard", "wache", "0-12:wache_west 13-14:essen"), (2, "guard", "wache", "12-24:wache_west 9-10:lager"), (2, "guard", "hafenbuero", "0-12:wache_hafen"), (2, "guard", "hafenbuero", "12-24:wache_hafen"), (1, "guard", "bunker", "5-22:wache_bunker"), (2, "guard", "bunker", "6-23:bunkertor"),
    (2, "guard", "wache", "6-22:wache_lager"),
    (9, "drill", "kaserne_1", "6-7:essen 7.5-11.8:trupp 12-13:essen 13.5-17.2:trupp 17.2-22:lager"),
    (9, "drill", "kaserne_2", "6.5-7.5:essen 8-12:trupp_2 12.3-13.3:essen 13.8-18:trupp_2 18-22:lager"),
    (5, "soldier", "kaserne_2", "6.5-7.5:essen 8-10.2:traeger_kai 10.5-12:football 13-14:essen 14-15.3:traeger_kai 15.5-18.5:football 19.5-22:lager"),
    (5, "soldier", "kaserne_2", "6.5-7.5:essen 8-10.2:traeger_kueche 10.5-12:football 13-14:essen 14-15.3:traeger_kueche 15.5-18.5:football"),
    (7, "soldier", "tower", "7.5-12:traeger_vorfeld 13-18:traeger_vorfeld 19-22:feuer"),
    (6, "soldier", "hafenbuero", "7.2-12.3:traeger_kai 13-18:traeger_kai"),
    (7, "soldier", "werkstatt", "7-12.2:traeger_hof 13-18:traeger_hof"),
    (5, "soldier", "kaserne_3", "7-8:essen 9-10.4:lager 10.5-11.2:zuschauer 11.2-12:essen 12.2-15.4:lager 15.5-18.5:zuschauer 19-22.5:feuer"), (3, "soldier", "kaserne_3", "7-8:essen 8.2-11.4:netz 11.5-12.2:essen 12.4-22.8:netz"),
    (5, "soldier", "tower", "8-12:lage 13-17.5:lage"), (3, "officer", "wache", "8-12:stab 13-18:stab"),
    (2, "patrol", "kaserne_3", "5-14:streife_lager 17-19:lager"), (2, "patrol", "kaserne_3", "14-24:streife_lager 7-9:essen"),
    (2, "patrol", "werkstatt", "7-20:streife_hof"), (2, "patrol", "wache", "20-7:streife_hof 12-15:lager"), (2, "patrol", "tower", "6-21:streife_flug"),
    (4, "mechanic", "werkstatt", "6.5-12:werkstatt 12-13:essen 13-18:werkstatt 19-21.5:feuer"), (4, "mechanic", "werkstatt", "6-12:werkstatt 12-13:essen 13-18.5:werkstatt"), (1, "mechanic", "werkstatt", "6-12.2:schweissen 13-19:schweissen"), (2, "mechanic", "werkstatt", "6.2-12.4:schrauber 13.2-19:schrauber"),
    (5, "mechanic", "tower", "6-12:vorfeld 13-19:vorfeld"), (1, "mechanic", "tower", "5.5-21:einweiser"), (6, "mechanic", "shelter_1", "7-12:shelter 13-18.5:shelter"), (4, "soldier", "shelter_1", "7.3-12:traeger_shelter 13-18:traeger_shelter"),
    (5, "docker", "hafenbuero", "6-12:hafen 13-18:hafen 18-20:lager"), (3, "docker", "hafenbuero", "5-9:angeln 17-22:angeln 10-15:hafen"),
    (3, "soldier", "kaserne_3", "16.8-23.6:feuer"), (3, "officer", "kaserne_1", "7.4-11.8:ausbilder 13.4-18:ausbilder"), (4, "docker", "hafenbuero", "6-12:leinen 13-18.5:leinen"),
    (12, "loader", "werkstatt", "7-12:ladung 13-18.5:ladung"), (5, "loader", "tower", "7.5-12:ladung_vorfeld 13-18:ladung_vorfeld"),
    (2, "officer", "radarhaus", "8-18:gipfel"), (3, "soldier", "silohaus", "8-19:silo"),
    ]


FIGURES = {"guard": ("soldier_c", "soldier_g"), "drill": ("soldier_a", "soldier_g"), "mechanic": ("mechanic_m", "mechanic_f"), "officer": ("officer", "radar"), "docker": ("sailor", "soldier_b"), "loader": ("soldier_d", "mechanic_f", "soldier_c", "soldier_f", "mechanic_m", "soldier_b", "soldier_g")}
SOLDIERS = ("soldier_a", "soldier_f", "soldier_b", "soldier_h", "soldier_c", "soldier_g", "soldier_i", "soldier_d")


def figure(role, n):
    f = FIGURES.get(role, SOLDIERS)
    return f[n % len(f)]


def crews():
    """three people for each launcher. Places in the frame of the emplacement (+u = its entrance, the hut stands at u -9, v -6.4): the hut, where they
    spend the day, where they get the launcher ready at the alarm, and the post 45 m and more away from which they watch what happens"""
    H, S, R = {}, {}, []
    for i, (x, y, a) in enumerate(launchers()):
        n = i + 1
        at = lambda u, v, yaw, *w: (*beside(x, y, a, u, v), a + yaw, *w)
        H[f"werferhaus_{n}"] = at(-6.0, -6.0, 35)
        S[f"stellung_{n}"] = [at(1.2, -4.6, 0, "talk", 40, 90), at(2.5, -4.6, 180, "listen", 40, 90), at(6.2, 5.0, 150, ("smoke", "point", "pockets")[i % 3], 40, 90)]
        S[f"werfer_{n}"] = [s for k, (al, side) in enumerate(((1.0, "-y"), (-1.6, "+y"), (-3.7, "+y"))) for s in at_piece(f"launcher:{n}", al, side, "work" if k else "kneel", 60, 90)]
        S[f"posten_{n}"] = [(px, py, pa, c, 30, 60) for (px, py, pa), c in zip(post(x, y, a, n), ("talk", "listen", "pockets"))]
        R += [(1, f"crew{n}", f"werferhaus_{n}", f"6-20.5:stellung_{n}")] * 3
    return H, S, R


def lanes():
    if lanes.p is None:
        f = os.path.join(HERE, "out", "fort_life.json")
        lanes.p = [q[:2] for l in json.load(open(f, encoding="utf-8"))["lines"].values() for q in l] if os.path.exists(f) else []
    return lanes.p


lanes.p = None


def post(x, y, a, n):
    """three places side by side, off the lanes, on open ground that can be reached from the entrance"""
    settle(x, y, "")
    (x0, y0, nx, ny, _), k = settle.grid
    if not (x0 < x < x0 + nx and y0 < y < y0 + ny):
        return [(*beside(x, y, a, 48, 2 * j), a + 180) for j in (-1, 0, 1)]
    free = lambda u, v: 0 <= math.floor(u) - x0 < nx and 0 <= math.floor(v) - y0 < ny and k[(math.floor(u) - x0) * ny + math.floor(v) - y0] > 0
    start = beside(x, y, a, 15, 0)
    best = None
    near = [q for q in lanes() if math.hypot(q[0] - x, q[1] - y) < 90]
    for r in range(46, 66, 3):
        for da in range(-80, 81, 5):
            p = beside(x, y, a + da, r, 0)
            if near and min(math.hypot(q[0] - p[0], q[1] - p[1]) for q in near) < 6.5:
                continue
            if not all(free(p[0] + i, p[1] + j) for i in range(-3, 4) for j in range(-3, 4)):
                continue
            m = int(math.hypot(p[0] - start[0], p[1] - start[1]))
            block = sum(not free(start[0] + (p[0] - start[0]) * t / m, start[1] + (p[1] - start[1]) * t / m) for t in range(m))
            c = block * 6 + abs(da) * .15 + r - 46
            if best is None or c < best[0]:
                best = (c, p, a + da)
    if best is None:
        raise SystemExit(f"launcher {n}: no place for the post of its crew")
    _, p, b = best
    return [(*beside(*p, b, 0, 1.9 * j), b + 180) for j in (-1, 0, 1)]


# after giving up: groups that wave, close to the doors they come out of and to where the guest lands or walks: middle, heading, how many; and the
# washing lines (x, y, heading, m, what hangs there)
PARTY = [(-446, 46, 0, 10), (-445, 60, 0, 9), (-446, 74, 0, 10), (-497, 62, 0, 8), (-484, 128, 0, 9), (-543, 30, 0, 9),      # the parade ground, in front of the tents, the canteen, the dormitories
         (-822, 283, 180, 9), (-822, 318, 180, 9), (-822, 556, 180, 7),                 # the apron on both sides of the way to the stand, the tower
         (-207, -334, 0, 8), (-208, -262, 0, 8), (-211, -187, 0, 6)]                    # the quay, before the store, near the patrol boat
LINES = [(-470, 38, 90, 6.4, ("sheet", "johns", "sheet")), (-470, 50, 90, 5.0, ("sheet", "sheet")), (-822, 332, 90, 5.0, ("sheet", "sheet")), (-209, -337.5, 90, 5.0, ("sheet", "sheet"))]


def party():
    does = ("wave", "hurray", "flag", "salute", "wave", "arms", "dance", "hurray", "wave", "flag", "salute", "arms", "hurray")
    r, g = [], random.Random(16)
    for x, y, yaw, n in PARTY:
        for i in range(n):      # three loose rows, nobody behind somebody
            k, m = i % 3, i // 3
            r.append((*beside(x, y, yaw, -1.5 * k + g.uniform(-.3, .3), (m - (n - 1) // 3 / 2) * 2.4 + (k % 2) * 1.2 + g.uniform(-.25, .25)), yaw + g.uniform(-15, 15), does[len(r) % len(does)], 60, 90))
    return r


def homes():
    r = dict(HOMES)
    r.update(HUTS)
    # doors in which nobody lives, but behind which one can hide
    r.update({"stab": (-440, -6.3, 90), "lagerhaus": (-243.3, -222, 0), **{n: (-737, y, 180) for n, y in SHELTER_DOORS},
              **{f"wachhaus_{n}": (*beside(*hut, arm, 2.6, -1.35), arm) for n, (arm, hut, *_) in GATE_HUTS.items()}})
    r.update({f"zelt_{i}": (*beside(x, y, yaw, 4.2, 0), yaw) for i, (x, y, yaw) in enumerate(TENTS)})
    try:        # in front of the houses, where they are planned
        from fort_buildings_places import HOUSES
        for _, x, y, yaw, a, _b, n in HOUSES:
            if n:
                r[n] = (x + (a + 1.0) * math.cos(math.radians(yaw)), y + (a + 1.0) * math.sin(math.radians(yaw)), yaw)
    except ImportError:
        pass
    for t in TAGS.get("FortHome", []):
        r[t["name"]] = (t["x"], t["y"], t["yaw"])
    return r


def settle(x, y, what):
    """a place in something solid moves to the nearest free ground (fort_walk.bin, scanned by the game)"""
    f = os.path.join(os.path.dirname(HERE), "Content", "Data", "fort_walk.bin")
    b = open(f, "rb").read() if os.path.exists(f) else b""
    if not settle.grid:
        settle.grid = (struct.unpack("<5i", b[4:24]), zlib.decompress(b[24:])) if b[:4] == b"FWK1" else ((0, 0, 0, 0, 0), b"")
    (x0, y0, nx, ny, _), k = settle.grid

    def free(u, v):
        i, j = math.floor(u) - x0, math.floor(v) - y0
        return not k or not (0 <= i < nx and 0 <= j < ny) or k[i * ny + j]
    if free(x, y):
        return x, y
    best = min(((math.hypot(i * .5, j * .5), x + i * .5, y + j * .5) for i in range(-8, 9) for j in range(-8, 9) if free(x + i * .5, y + j * .5)), default=None)
    if best is None or best[0] > 2.6:
        print(f"{what}: ({x:.1f} {y:.1f}) is in something solid, " + ("nothing free near it" if best is None else f"{best[0]:.1f} m from free ground"))
    return best[1:] if best else (x, y)


settle.grid = None


def faults():
    """everybody who sits has something under him, everybody who works has it within reach and in front of him, nobody shares a place"""
    r, S, W = [], seats(), PIECES
    every = [(g, *q) for g, Q in SPOTS.items() for q in Q]

    def local(q, x, y):
        c, s = math.cos(math.radians(q[2])), math.sin(math.radians(q[2]))
        return (x - q[0]) * c + (y - q[1]) * s, -(x - q[0]) * s + (y - q[1]) * c

    def off(q, x, y):
        u, v = local(q, x, y)
        return math.hypot(max(q[3] - u, 0, u - q[4]), max(q[5] - v, 0, v - q[6]))
    for g, x, y, a, clip, *_ in every:
        if clip in SITTERS and not any(abs(u) <= q[3] + .12 and abs(v) <= q[4] for q in S for u, v in (local(q, x, y),)):
            r.append(f"{g}: nothing to sit on at {x:.1f} {y:.1f}")
        if clip in WORKERS:
            hx, hy = x + WORKERS[clip] * math.cos(math.radians(a)), y + WORKERS[clip] * math.sin(math.radians(a))
            if min((off(q, hx, hy) for q in W.values()), default=9) > .2:
                r.append(f"{g}: nothing to work at in front of {clip} at {x:.1f} {y:.1f}")
            if min((off(q, x, y) for q in W.values()), default=9) < .2:
                r.append(f"{g}: {clip} at {x:.1f} {y:.1f} stands in his work")
        # nobody stands, kneels or sits in a parked vehicle: his whole body, feet behind him when he kneels
        back = .55 if clip == "kneel" else .15
        for n, q in W.items():
            if n.split(":")[0] not in ("workshop", "shelter_2", "helicopter_wheels", "helicopter"):
                for d in (0, -back):
                    if off(q, x + d * math.cos(math.radians(a)), y + d * math.sin(math.radians(a))) < .22:
                        r.append(f"{g}: {clip} at {x:.1f} {y:.1f} is inside {n}")
                        break
    for i, p in enumerate(every):
        for q in every[i + 1:]:
            d = math.hypot(p[1] - q[1], p[2] - q[2])
            if d < (.55 if p[4] in SITTERS and q[4] in SITTERS else .72):
                r.append(f"{p[0]}, {q[0]}: two people {d:.2f} m apart at {p[1]:.1f} {p[2]:.1f}")
    return r


HUTS, _spots, _people = crews()
SPOTS.update(_spots)
PEOPLE += _people
PEOPLE.append((1, "cook", "kueche", "7.5-17.5:koch"))
SPOTS["koch"] = [(-499.6, 113.6, 0, "talk", 60, 120)]
FIGURES["cook"] = ("cook",)
for _n in range(6):
    FIGURES[f"crew{_n + 1}"] = (("soldier_b", "soldier_d", "mechanic_m"), ("soldier_a", "sailor", "soldier_f"), ("sailor", "soldier_b", "mechanic_f"))[_n % 3]
if party():
    SPOTS["aufgeben"] = party()
SHELTER_DOORS, GATE_HUTS = [], {}
try:
    import fort_buildings_places as _B
    SHELTER_DOORS = [q for q in _B.SHELTERS if q[0] != "shelter_1"]
    GATE_HUTS = _B.GATES
    TENTS = [p[1:4] for p in (*_B.PROPS, *_B.DENSE) if p[0] == "tent"]
except ImportError:
    TENTS = []


def lines():
    for t in faults():
        print("FAULT", t)
    L = [f"home {n} {x:.2f} {y:.2f} {a:.1f}" for n, (x, y, a) in ((n, (*settle(x, y, n), a)) for n, (x, y, a) in homes().items())]
    for g, S in SPOTS.items():
        S = [s if s[3] in (*SITTERS, *WORKERS, "fish") else (*settle(s[0], s[1], g), *s[2:]) for s in S]      # seats, places at a piece of work and the edge of the quay are meant so
        L += [f"spot {g} {x:.2f} {y:.2f} {a % 360:.1f} {c} {lo} {hi}" + "".join(f" {u}" for u in _) for x, y, a, c, lo, hi, *_ in S]
    for n, (clip, v, files, apart, wide, pts) in RANKS.items():
        L.append(f"rank {n} {clip} {v} {files} {apart} {wide} " + " ".join(f"{x} {y}" for x, y in pts))
    L.append("guide " + " ".join(f"{k} " + " ".join(map(str, v)) for k, v in GUIDE.items()))
    L.append("pitch " + " ".join(map(str, PITCH)))
    L += [f"launcher {x} {y}" for x, y, _ in launchers()]
    L += [f"line {x} {y} {a} {m} " + " ".join(what) for x, y, a, m, what in LINES]
    # for the check SpeedSeat.Fort.Life.Places: what one can sit on and work at
    L += ["seat " + " ".join(f"{v:.2f}" for v in q) for q in seats()]
    L += [f"piece {n} " + " ".join(f"{v:.2f}" for v in q) for n, q in PIECES.items()]
    who, things = stills()
    L += [f"still {f} {c} {x:.2f} {y:.2f} {z} {r} {a % 360:.1f} {t0} {t1}" for f, c, x, y, z, r, a, t0, t1 in who]
    L += [f"prop {n} {x:.2f} {y:.2f} {z} {a:.0f} {s}" for n, x, y, z, a, s in things]
    k = {}
    for n, role, home, duties in PEOPLE:
        for _ in range(n):
            k[role] = k.get(role, -1) + 1
            L.append(f"person {figure(role, k[role])} {role} {home} {duties}")
    return L


def plan(ax):
    for n, (x, y, a) in homes().items():
        ax.plot(y, x, "bs", ms=5)
        ax.text(y, x, n, fontsize=6, color="b")
    for g, S in SPOTS.items():
        ax.plot([s[1] for s in S], [s[0] for s in S], "m.", ms=4)
        ax.text(S[0][1], S[0][0], g, fontsize=6, color="m")
    for n, (*_, pts) in RANKS.items():
        ax.plot([p[1] for p in pts] + [pts[0][1]], [p[0] for p in pts] + [pts[0][0]], ":", color="orange")
