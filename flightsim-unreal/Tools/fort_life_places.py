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
GUIDE = {"home": (-762, 262, 180), "stand": (-790, 330), "runway": (-900, -650, -900, 950), "exit": (-900, 235, -870, 250, -835, 250, -808, 285)}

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
        u, v, a = (-.62, .35, .62, -.42, 0)[i], (.05, 1.45)[i % 2], (-90, 90)[i % 2]
        out.append((x + u * c + v * q, y + u * q - v * c, yaw + a, clip, lo, hi))
    return out


def bench(x, y, yaw, clips, lo=60, hi=240):
    c, q = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x - v * q, y + v * c, yaw + t, clip, lo, hi) for v, t, clip in zip((-.42, .46), (6, -8), clips)]


SPOTS = {
    # the barriers: a guard on each side of the road, where the vehicles of his lane stop (2 m before the arm, 3.75 m from the middle)
    "wache_west": [(-641.46, -302.13, 293, "idle", 120, 300), (-633.30, -299.73, 113, "idle", 120, 300)],
    "wache_hafen": [(-354.33, -182.15, 344, "idle", 120, 300), (-351.01, -174.33, 164, "idle", 120, 300)],
    "wache_bunker": [(248.65, 434.41, 358, "idle", 120, 300)],
    "bunkertor": [(468, 319, 180, "idle", 90, 240), (468, 341, 180, "idle", 90, 240)],
    "lagertor": [(-366, 196.2, 0, "idle", 120, 300), (-366, 203.8, 0, "idle", 120, 300)],
    # in front of the headquarters: over a map
    "stab": [(-440.9, 6.1, 80, "clipboard", 40, 120), (-438.9, 6.5, 235, "talk", 40, 120), (-439.5, 8.2, 285, "talk", 40, 120)],
    # beside the pitch: on the benches, and standing at the line
    "zuschauer": [(-514.75, y, yaw, c, 60, 240) for y, yaw, c in ((227.35, 186, "sit"), (226.45, 168, "sit_talk"), (223.6, 178, "sit"), (222.75, 193, "sit_talk"))]
                 + bench(-508, 221, 180, ("sit",)) + bench(-508, 229, 180, ("sit_talk", "sit"))
                 + [(-514.2, 211.4, 190, "cheer", 60, 200), (-513.4, 212.1, 160, "talk", 60, 200), (-515.1, 217.6, 172, "cheer", 60, 200), (-513.2, 235.6, 212, "cheer", 60, 200), (-514.3, 238.3, 188, "cheer", 60, 200), (-513.3, 239.0, 205, "talk", 60, 200)],
    # the crews of the helicopters: what is to be done today
    "lage": [(-752.9, 499.4, 25, "point", 60, 200), (-751.6, 497.6, 78, "clipboard", 60, 200), (-751.3, 501.3, 215, "listen", 60, 200), (-752.6, 502.3, 252, "talk", 60, 200), (-754.6, 500.9, 330, "talk", 60, 200)],
    # the camp: benches, tables in the shade, smokers under the trees, against the wall of the barracks
    "lager": shade(-400, 236, 90, ("cards", "cards", "sit_talk", "sit")) + shade(-516.5, 68.5, 90, ("cards", "cards", "sit", "sit_talk")) + bench(-552.6, -8, 0, ("sit", "sit_talk")) + bench(-552.6, 42, 0, ("sit_talk", "sit")) + bench(-552.6, 92, 0, ("sit",))
             + knot(-466, 102.5, 3, 40, 160, 5, .9, ("smoke", "talk", "smoke")) + knot(-404, 63, 3, 40, 160, 8, .85, ("talk", "smoke", "talk")) + [(-519.5, 60.4, 0, "sit", 60, 240), (-519.5, 76.6, 0, "sit_talk", 60, 240)] + shade(-548, -38, 0, ("sit_talk", "sit", "cards")) + shade(-430, -34, 0, ("sit", "sit_talk")),
    # the canteen: a line at the door, those who have got theirs at the tables
    "essen": [(-502.3 + .82 * i + (0, .1, -.12, .15, 0, .2, -.1, .1, .05)[i], 130.1 + (0, .1, -.12, .16, .3, .42, .85, 1.2, 1.3)[i], 180 + (0, 8, -12, 40, 6, -35, 10, 60, -10)[i], "queue", 25, 60) for i in range(9)]
             + shade(-488, 176, 0, ("eat", "eat", "eat", "eat", "sit_talk")) + shade(-546, 210, 0, ("eat", "eat", "sit_talk", "eat")) + knot(-497.5, 141, 3, 60, 200, 3, .85, ("talk", "smoke", "talk")) + knot(-496.5, 161.5, 3, 60, 200, 11, .9, ("smoke", "talk", "talk")),
    "feuer": [(-420 + 2.6 * math.cos(math.radians(a + d)), 262 + 2.6 * math.sin(math.radians(a + d)), a + d + 180 - 1.6 * d, "sit", 120, 400) for a in (90, 150, 210, 270, 330) for d in (-9.5, 9.5)]
             + [(-416.6, 264.2, 215, "talk", 60, 200), (-416.0, 263.1, 190, "talk", 60, 200), (-423.9, 264.6, 325, "idle", 60, 200), (-424.6, 263.6, 350, "idle", 60, 200), (-421.0, 257.6, 75, "talk", 60, 200)] + knot(-429, 255, 3, 40, 120, 4, clips=("talk", "smoke", "talk")),
    # the yard: at the open bonnets of the two lorries, at a wheel, on the floor of the workshop, a break in the shade
    "werkstatt": [(-440.75, 501.5, 180, "engine", 120, 300), (-440.7, 502.6, 188, "engine", 120, 300), (-439.3, 500.4, 215, "clipboard", 60, 200), (-440.75, 523.7, 176, "engine", 120, 300), (-442.8, 526.0, 270, "kneel", 60, 200),
                  (-519.1, 509.4, 180, "work", 60, 200), (-519.1, 530.2, 180, "work", 60, 200), (-509.6, 517.2, 40, "kneel", 60, 200), (-508.2, 518.5, 232, "talk", 60, 200), (-449.6, 571, 90, "work", 40, 120)] + shade(-425, 470, 0, ("sit", "sit_talk")),
    # the quay: at the stack of crates and the trailer, a break in the shade
    "hafen": [(-214.7, -217.0, 60, "clipboard", 60, 200), (-215.2, -215.2, 100, "talk", 60, 200), (-214.4, -219.0, 20, "talk", 60, 200), (-220.9, -213.6, 190, "talk", 60, 200)] + shade(-262, -272, 0, ("cards", "cards", "sit")) + knot(-203.4, -366.5, 2, 40, 100, 9, .7, ("talk", "clipboard")),
    "angeln": row(-197.5, -90, 3, 0, -7, 0, "fish", 300, 900),
    # the apron: engines of the helicopters, the hose, and the one with the paddles beside the follow-me car
    "vorfeld": [(-741.6, 497.7, 268, "engine", 90, 240), (-741.3, 502.4, 260, "work", 60, 200), (-747.5, 517.3, 90, "kneel", 60, 150), (-741.5, 517.6, 280, "work", 60, 150), (-784.0, 177.3, 80, "hose", 90, 240)],
    "einweiser": [(-764.2, 259.4, 200, "signal", 300, 900)],
    "shelter": row(-745, 668, 3, 0, 55, 0, "work", 50, 140) + knot(-752, 740, 2, 30, 80, 6, .7),
    "gipfel": [(806, 590, 200, "look_up", 60, 160), (845, 625, 90, "work", 60, 160), (800, 650, 300, "idle", 60, 160)],
    "silo": [(742, 75, 0, "work", 60, 160), (775, 90, 270, "talk", 40, 100), (775.3, 88.8, 80, "talk", 40, 100), (730, 30, 45, "idle", 40, 100)],
}
RANKS = {        # clip, m/s, files, m apart, m half width; the corners of the round
    # porters: with a crate on the first half of the round, back without: crates to the patrol boat, trailer to lorry, crates to lorry
    "traeger_kai": ("carry", 1.2, 1, 9.0, .5, [(-223, -349), (-200, -384), (-202, -387), (-226, -351)]),
    "traeger_vorfeld": ("carry", 1.2, 1, 9.0, .5, [(-757, 437.5), (-791, 428.5), (-791.5, 426.2), (-757, 435)]),
    "traeger_hof": ("carry", 1.2, 1, 9.0, .5, [(-457, 460), (-453, 501), (-455.5, 501), (-459.5, 460)]),
    "trupp": ("march", 1.5, 3, 1.25, .42, [(-452, 40), (-428, 40), (-428, 80), (-452, 80)]),
    "streife_lager": ("walk", 1.3, 2, 1.3, .55, [(-584, -52), (-584, 100), (-584, 292), (-470, 293), (-376, 292), (-376, 130), (-376, -20), (-470, -53)]),
    "streife_hof": ("walk", 1.3, 2, 1.3, .55, [(-552, 466), (-552, 556), (-503, 638), (-498, 575), (-470, 480)]),
    "streife_flug": ("walk", 1.35, 2, 1.3, .55, [(-855, 250), (-855, 520), (-832, 540), (-832, 130)]),
}
# how many, role, home, hours:what; figures are chosen from those that exist for the role
PEOPLE = [
    (2, "guard", "wache", "0-12:wache_west 13-14:essen"), (2, "guard", "wache", "12-24:wache_west 9-10:lager"), (2, "guard", "hafenbuero", "0-12:wache_hafen"), (2, "guard", "hafenbuero", "12-24:wache_hafen"), (1, "guard", "bunker", "5-22:wache_bunker"), (2, "guard", "bunker", "6-23:bunkertor"),
    (2, "guard", "wache", "6-22:lagertor"),
    (12, "drill", "kaserne_1", "6-7:essen 8.5-11.5:trupp 12-13:essen 14.5-16.5:trupp 16.5-22:lager"),
    (5, "soldier", "kaserne_2", "6.5-7.5:essen 8-10.2:traeger_kai 10.5-12:football 13-14:essen 14-15.3:traeger_kai 15.5-18.5:football 19.5-22:lager"),
    (5, "soldier", "kaserne_2", "6.5-7.5:essen 8-10.2:traeger_hof 10.5-12:football 13-14:essen 14-15.3:traeger_hof 15.5-18.5:football"),
    (5, "soldier", "tower", "7.5-12:traeger_vorfeld 13-18:traeger_vorfeld 19-22:feuer"),
    (5, "soldier", "hafenbuero", "10.2-14:traeger_kai 15.3-18:traeger_kai"),
    (5, "soldier", "werkstatt", "10.2-14:traeger_hof 15.3-18:traeger_hof"),
    (8, "soldier", "kaserne_3", "7-8:essen 9-10.4:lager 10.5-11.2:zuschauer 11.2-12:essen 12.2-15.4:lager 15.5-18.5:zuschauer 19-22.5:feuer"),
    (5, "soldier", "tower", "8-12:lage 13-17.5:lage"), (3, "officer", "wache", "8-12:stab 13-18:stab"),
    (2, "patrol", "kaserne_3", "5-14:streife_lager 17-19:lager"), (2, "patrol", "kaserne_3", "14-24:streife_lager 7-9:essen"),
    (2, "patrol", "werkstatt", "7-20:streife_hof"), (2, "patrol", "wache", "20-7:streife_hof 12-15:lager"), (2, "patrol", "tower", "6-21:streife_flug"),
    (4, "mechanic", "werkstatt", "6.5-12:werkstatt 12-13:essen 13-18:werkstatt 19-21.5:feuer"), (5, "mechanic", "werkstatt", "6-12:werkstatt 12-13:essen 13-18.5:werkstatt"),
    (5, "mechanic", "tower", "6-12:vorfeld 13-19:vorfeld"), (1, "mechanic", "tower", "5.5-21:einweiser"), (4, "mechanic", "shelter_1", "7-12:shelter 13-18.5:shelter"),
    (5, "docker", "hafenbuero", "6-12:hafen 13-18:hafen 18-20:lager"), (3, "docker", "hafenbuero", "5-9:angeln 17-22:angeln 10-15:hafen"),
    (2, "officer", "radarhaus", "8-18:gipfel"), (3, "soldier", "silohaus", "8-19:silo"),
    ]


FIGURES = {"guard": ("soldier_c", "soldier_g"), "drill": ("soldier_a", "soldier_g"), "mechanic": ("mechanic_m", "mechanic_f"), "officer": ("officer", "radar"), "docker": ("sailor", "soldier_b")}
SOLDIERS = ("soldier_a", "soldier_f", "soldier_b", "soldier_c", "soldier_g", "soldier_d")


def figure(role, n):
    f = FIGURES.get(role, SOLDIERS)
    return f[n % len(f)]


def homes():
    r = dict(HOMES)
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


def lines():
    L = [f"home {n} {x:.2f} {y:.2f} {a:.1f}" for n, (x, y, a) in ((n, (*settle(x, y, n), a)) for n, (x, y, a) in homes().items())]
    for g, S in SPOTS.items():
        S = [s if s[3] in ("sit", "sit_talk", "cards", "eat", "fish") else (*settle(s[0], s[1], g), *s[2:]) for s in S]      # seats and the edge of the quay are meant so
        L += [f"spot {g} {x:.2f} {y:.2f} {a % 360:.1f} {c} {lo} {hi}" for x, y, a, c, lo, hi in S]
    for n, (clip, v, files, apart, wide, pts) in RANKS.items():
        L.append(f"rank {n} {clip} {v} {files} {apart} {wide} " + " ".join(f"{x} {y}" for x, y in pts))
    L.append("guide " + " ".join(f"{k} " + " ".join(map(str, v)) for k, v in GUIDE.items()))
    L.append("pitch " + " ".join(map(str, PITCH)))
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
