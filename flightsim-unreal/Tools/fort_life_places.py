"""Where the garrison of Isla Tormenta works, walks and plays, hour by hour (read by make_fort_life.py). Metres, local: x = north, y = east;
headings in degrees, 0 = north, 90 = east. Doors come from the level (tags FortHome:<name>) once somebody has run the game with -fortbake."""
import json
import math
import os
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


SPOTS = {
    # the barriers: one guard each, beside the arm
    "wache_west": [(-633.5, -301.7, 170, "idle", 120, 300)],
    "wache_hafen": [(-350.0, -175.4, 225, "idle", 120, 300)],
    "wache_bunker": [(251.3, 442.0, 235, "idle", 120, 300)],
    "bunkertor": [(468, 319, 180, "idle", 90, 240), (468, 341, 180, "idle", 90, 240)],
    "lagertor": [(-366, 196.2, 0, "idle", 120, 300), (-366, 203.8, 0, "idle", 120, 300)],
    # in front of the headquarters, beside the football pitch, a briefing on the apron
    "stab": [(-441, 6, 90, "idle", 40, 120), (-438.6, 6.6, 250, "talk", 40, 120), (-440, 8.4, 300, "talk", 40, 120)],
    "zuschauer": [(-514.2, 212.6, 190, "cheer", 60, 200), (-513.6, 213.7, 172, "cheer", 60, 200), (-514.5, 214.7, 160, "cheer", 60, 200), (-513.2, 216.9, 200, "cheer", 60, 200), (-514.3, 217.9, 185, "cheer", 60, 200), (-513.9, 220.6, 150, "cheer", 60, 200)] + ring(-511, 238, 1.1, 3, "talk", 40, 120),
    "lage": ring(-752, 330, 1.5, 6, "talk", 60, 200),
    # the camp: talking, waiting for food, sweeping the square
    "lager": ring(-480, 140, 1.1, 3, "talk", 40, 120) + ring(-415, 235, 1.0, 2, "talk", 40, 120) + ring(-462, 268, 1.1, 3, "talk", 30, 100) + row(-395, 110, 2, 0, 6, 0, "idle", 20, 60),
    "essen": [(-499.2, 128.6, 160, "idle", 20, 50), (-498.7, 127.5, 118, "talk", 20, 50), (-499.4, 126.4, 75, "talk", 20, 50), (-498.9, 124.9, 95, "idle", 20, 50), (-499.5, 123.9, 60, "idle", 20, 50), (-498.6, 122.9, 110, "talk", 20, 50), (-498.9, 121.9, 300, "talk", 20, 50), (-499.3, 120.0, 80, "idle", 20, 50), (-498.5, 119.1, 100, "idle", 20, 50)]
             + ring(-489, 176, 1.2, 4, "talk", 60, 200, a0=15) + ring(-492, 141, 1.1, 3, "talk", 60, 200, a0=70) + ring(-516.5, 60, 1.1, 3, "talk", 60, 200) + ring(-516.5, 73, 1.1, 2, "talk", 60, 200, a0=40) + ring(-545, 50, 1.1, 3, "talk", 60, 200) + ring(-545, 0, 1.1, 3, "talk", 60, 200) + ring(-488, 150, 1.6, 5, "talk", 60, 200) + ring(-478, 165, 1.6, 5, "talk", 60, 200),
    "feuer": [(-420 + 2.6 * math.cos(math.radians(a + d)), 262 + 2.6 * math.sin(math.radians(a + d)), a + d + 180 - 1.6 * d, "sit", 120, 400) for a in (90, 150, 210, 270, 330) for d in (-9.5, 9.5)]
             + [(-416.6, 264.2, 215, "talk", 60, 200), (-416.0, 263.1, 190, "talk", 60, 200), (-423.9, 264.6, 325, "idle", 60, 200), (-424.6, 263.6, 350, "idle", 60, 200), (-421.0, 257.6, 75, "talk", 60, 200)] + ring(-429, 255, 1.1, 3, "talk", 40, 120, a0=40),
    # the yard: engines, crates, tyres
    "werkstatt": [(-423.5, 495, 70, "talk", 60, 200), (-423, 496.3, 250, "talk", 60, 200), (-420.3, 509.7, 0, "work", 60, 200), (-449.6, 571, 90, "work", 40, 120)] + row(-440, 502, 3, 0, 22, 180, "work", 60, 160) + row(-470, 560, 4, 0, 9, 90, "work", 50, 150) + ring(-482, 610, 1.1, 2, "talk", 20, 60) + row(-445, 600, 2, 7, 0, 0, "work", 40, 100),
    "hafen": ring(-221, -180, 1.1, 3, "talk", 40, 120) + ring(-212, -300, 1.1, 3, "talk", 40, 120) + [(-203, -379, 200, "idle", 60, 160), (-201, -368, 90, "talk", 40, 100), (-202.4, -366.8, 230, "talk", 40, 100), (-226, -199, 0, "idle", 40, 120), (-205, -150, 90, "idle", 40, 120)],
    "angeln": row(-197.5, -90, 3, 0, -7, 0, "fish", 300, 900),
    "vorfeld": ring(-733, 512, 1.1, 3, "talk", 40, 120) + [(-741.5, 497, 270, "work", 60, 150)] + row(-780, 180, 2, 0, 70, 180, "work", 60, 150) + row(-790, 420, 3, 6, 0, 90, "work", 60, 150) + ring(-740, 300, 1.1, 3, "talk", 30, 90) + [(-828, 337, 180, "look_up", 20, 50)],
    "shelter": row(-745, 668, 3, 0, 55, 0, "work", 50, 140) + ring(-752, 740, 1.1, 2, "talk", 30, 80),
    "gipfel": [(806, 590, 200, "look_up", 60, 160), (845, 625, 90, "work", 60, 160), (800, 650, 300, "idle", 60, 160)],
    "silo": [(742, 75, 0, "work", 60, 160), (775, 90, 270, "talk", 40, 100), (775, 88.6, 90, "talk", 40, 100), (730, 30, 45, "idle", 40, 100)],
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
    (1, "guard", "wache", "0-12:wache_west 13-14:essen"), (1, "guard", "wache", "12-24:wache_west 9-10:lager"), (1, "guard", "wache", "0-12:wache_hafen 13-14:essen"), (1, "guard", "wache", "12-24:wache_hafen 9-10:lager"), (1, "guard", "bunker", "5-22:wache_bunker"), (2, "guard", "bunker", "6-23:bunkertor"),
    (2, "guard", "wache", "6-22:lagertor"),
    (12, "soldier", "kaserne_1", "6-7:essen 8.5-11.5:trupp 12-13:essen 14.5-16.5:trupp 16.5-19:lager 19-22:feuer"),
    (5, "soldier", "kaserne_2", "6.5-7.5:essen 8-10.2:traeger_kai 10.5-12:football 12.5-13.5:essen 13.5-15.3:traeger_kai 15.5-18.5:football 19.5-22:lager"),
    (5, "soldier", "kaserne_2", "6.5-7.5:essen 8-10.2:traeger_hof 10.5-12:football 12.5-13.5:essen 13.5-15.3:traeger_hof 15.5-18.5:football 19.5-22:lager"),
    (5, "soldier", "tower", "7.5-12:traeger_vorfeld 13-18:traeger_vorfeld 19-22:feuer"),
    (5, "soldier", "hafenbuero", "10.2-13.5:traeger_kai 15.3-18:traeger_kai"),
    (5, "soldier", "werkstatt", "10.2-13.5:traeger_hof 15.3-18:traeger_hof"),
    (8, "soldier", "kaserne_3", "7-8:essen 9-10.4:lager 10.5-12:zuschauer 12-13.5:essen 13.5-15.4:lager 15.5-18.5:zuschauer 19-22.5:feuer"),
    (5, "soldier", "tower", "8-12:lage 13-17.5:lage"), (3, "officer", "wache", "8-12:stab 13-18:stab"),
    (2, "patrol", "kaserne_3", "5-14:streife_lager 17-19:lager"), (2, "patrol", "kaserne_3", "14-24:streife_lager 7-9:essen"),
    (2, "patrol", "werkstatt", "7-20:streife_hof"), (2, "patrol", "wache", "20-7:streife_hof 12-15:lager"), (2, "patrol", "tower", "6-21:streife_flug"),
    (9, "mechanic", "werkstatt", "6.5-12:werkstatt 12-13:essen 13-18:werkstatt 19-21.5:feuer"),
    (6, "mechanic", "tower", "6-12:vorfeld 13-19:vorfeld"), (4, "mechanic", "shelter_1", "7-12:shelter 13-18.5:shelter"),
    (5, "docker", "hafenbuero", "6-12:hafen 13-18:hafen 18-20:lager"), (3, "docker", "hafenbuero", "5-9:angeln 17-22:angeln 10-15:hafen"),
    (2, "officer", "radarhaus", "8-18:gipfel"), (3, "soldier", "silohaus", "8-19:silo"),
    (3, "soldier", "kaserne_3", "9-13:lager 13-14:essen 14-18:lager 18-21:feuer"),
]


FIGURES = {"mechanic": ("mechanic_m", "mechanic_f"), "officer": ("officer", "radar"), "docker": ("sailor", "soldier_b")}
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
        S = [s if s[3] in ("sit", "fish") else (*settle(s[0], s[1], g), *s[2:]) for s in S]      # seats and the edge of the quay are meant so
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
