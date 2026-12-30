"""Where the parked vehicles of Isla Tormenta stand; read by Content/Python/fort_vehicles.py, and run by itself it checks that nothing is in
the way of the lanes, houses, people and each other. Metres, local: x = north, y = east; yaw 0 = nose north, 90 = east. z None = on the ground."""
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
SEA = 0.0
# kind, name, x, y, yaw, z
PLACES = [
    # yard: three lorries whose engines the mechanics look at, cars, fuel lorry
    ("lorry_repair", "hof_1", -445.0, 502, 0, None), ("lorry_tarp", "hof_2", -445.0, 524, 0, None), ("lorry_tarp", "hof_3", -445.0, 546, 0, None),
    ("car", "hof_1", -441.6, 600, 0, None), ("generator", "hof", -435.4, 600, 0, None), ("car", "hof_2", -422, 622.5, 180, None), ("cargo", "hof", -421.6, 633.5, 180, None),
    ("lorry_fuel", "tanklager", -486, 655, 90, None), ("forklift", "hof", -486, 566, 200, None),
    # camp
    ("car", "stab", -422.5, -14, 0, None), ("lorry_tarp", "lager", -395, 276, 90, None),
    ("lorry_tarp", "kantine", -496, 108, 90, None), ("lorry_open", "baracke", -541, 112, 90, None), ("lorry_open", "wasserturm", -545, 175, 0, None),
    ("car", "baracke_1", -545.5, -25, 0, None), ("car", "baracke_2", -541, 20, 90, None), ("car", "baracke_3", -541, 75, 90, None), ("car", "stab_2", -468, -5, 0, None), ("car", "stab_3", -466, -10, 90, None),
    # quay
    ("forklift", "hafen", -223, -213, 0, None), ("cargo", "hafen", -262, -262, 90, None), ("lorry_open", "hafen", -262, -345, 90, None), ("car", "hafen", -255, -100, 200, None),
    ("boat", "moewe_1", -191.85, -160, 90, SEA), ("boat", "moewe_2", -191.85, -400, 270, SEA),
    ("submarine", "seegurke", 560, -330, 180, SEA),
    # airfield
    ("helicopter", "kolibri_1", -745, 500, 180, None), ("helicopter", "kolibri_2", -786.6, 180, 0, None), ("helicopter", "kolibri_3", -745, 520, 180, None), ("helicopter", "kolibri_4", -745, 478, 180, None), ("lorry_open", "vorfeld", -784, 422.6, 0, None), ("generator", "vorfeld", -778, 194, 150, None),
    ("cargo", "vorfeld", -752, 440, 60, None),
    # mountain: the search radar on the summit; the trailer nobody is to notice, right in front of the bunker; power for the silo
    ("radar", "gipfel", 800, 604, 30, None), ("covered", "nichts", 446, 362, 100, None), ("car", "bunker", 446, 300, 160, None), ("generator", "silo", 745.2, 75, 180, None),
]
# parked rows, drawn as instances: name, kinds one after the other (t tarpaulin, o open, f fuel, c car, - an empty bay, capital = backed in), x, first y, distance, yaw
ROWS = [("reihe_hof", "tto-tOfto", -414, 500.6, 4.6, 0), ("reihe_wagen", "ccCc", -452, 566, 3.4, 0), ("reihe_vorfeld", "oTtof-", -722, 446, 4.6, 180), ("reihe_tor", "cccc", -384.9, 212, 3.4, 180)]
KINDS = {"t": "lorry_tarp", "o": "lorry_open", "f": "lorry_fuel", "c": "car"}
_g = random.Random(4)                       # nobody parks to the centimetre
PLACES += [(KINDS[k.lower()], f"{n}_{i + 1}", round(x + _g.uniform(-.55, .55), 2), round(y + i * d + _g.uniform(-.38, .38), 2), round(yaw + _g.uniform(-2.4, 2.4) + (180 if k.isupper() else 0), 1), None)
           for n, row, x, y, d, yaw in ROWS for i, k in enumerate(row) if k != "-"]
# what lies on the open lorries (SM_FortLorry_Load<x>); the others are empty
LOADS = {"hof_1": "A", "baracke": "B", "hafen": "C", "reihe_hof_3": "C", "reihe_hof_6": "B", "reihe_vorfeld_1": "A", "reihe_vorfeld_4": "C"}
MESHES = {
    "lorry_tarp": ["Lorry_Tarp"], "lorry_open": ["Lorry_Open"], "lorry_fuel": ["Lorry_Fuel"], "lorry_repair": ["Lorry_Repair"], "car": ["Car_Body"], "generator": ["Trailer_Generator"], "cargo": ["Trailer_Cargo"], "covered": ["Trailer_Covered"],
    "forklift": ["Forklift_Body"], "boat": ["Boat_Body"], "submarine": ["Submarine"], "helicopter": ["Heli_Body"], "radar": ["Radar_Body"], "launcher": ["Launcher"],
}


def meta():
    return json.load(open(os.path.join(HERE, "out", "fort_meta.json"), encoding="utf-8"))


def places(m=None):
    """all of them with the six launchers: these stand on their pads, nose away from the lay-by they came from"""
    m = m or meta()
    cx, cy = m["centre"]
    stops = json.load(open(os.path.join(HERE, "out", "fort_life.json"), encoding="utf-8"))["stops"]
    out = list(PLACES)
    for q in m["launchers"]:
        x, y = q["pos"][0] - cx, q["pos"][1] - cy
        s = min(stops.values(), key=lambda p: math.hypot(p[0] - x, p[1] - y))
        out.append(("launcher", str(q["id"]), x, y, round(math.degrees(math.atan2(y - s[1], x - s[0]))), None))
    return out


def corners(kind, x, y, yaw, size, grow=0.0):
    s = size["SM_Fort" + MESHES[kind][0]]
    (x0, y0, _), (x1, y1, _) = s["min"], s["max"]
    c, q = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x + a * c - b * q, y + a * q + b * c) for a, b in ((x0 - grow, -y1 - grow), (x1 + grow, -y1 - grow), (x1 + grow, -y0 + grow), (x0 - grow, -y0 + grow))]


def inside(p, poly):
    if len(poly) < 4:                 # a point or a line
        return False
    s = [(b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) for a, b in zip(poly, poly[1:] + poly[:1])]
    return all(v >= 0 for v in s) or all(v <= 0 for v in s)


def seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / max(dx * dx + dy * dy, 1e-9)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def gap(A, B):
    if any(inside(p, B) for p in A) or any(inside(p, A) for p in B):
        return 0.0
    return min(min(seg(p, a, b) for p in P for a, b in zip(Q, Q[1:] + Q[:1])) for P, Q in ((A, B), (B, A)))


def check():
    import fort_buildings_places as FB
    import fort_life_places as FL
    size = json.load(open(os.path.join(HERE, "fort_vehicles.json"), encoding="utf-8"))["size"]
    lanes = json.load(open(os.path.join(HERE, "out", "fort_life.json"), encoding="utf-8"))["lines"]
    P = places()
    boxes = [(f"{p[0]} {p[1]}", corners(p[0], p[2], p[3], p[4], size), p) for p in P]
    bad = 0

    def say(*a):
        nonlocal bad
        bad += 1
        print("  !", *a)
    for i, (n, b, p) in enumerate(boxes):
        for n2, b2, _ in boxes[:i]:
            if gap(b, b2) < 1.0:
                say(n, "too near to", n2, round(gap(b, b2), 1))
        if p[0] in ("boat", "submarine"):
            continue
        for k, line in lanes.items():
            d = min((gap(b, [q, r, q]) for q, r in zip(line, line[1:]) if math.hypot(q[0] - p[2], q[1] - p[3]) < 40), default=99)
            if d < 3.0:
                say(n, "in lane", k, round(d, 1))
        for h in FB.HOUSES:
            hx, hy = (h[4], h[5]) if h[3] % 180 == 0 else (h[5], h[4])
            r = [(h[1] - hx, h[2] - hy), (h[1] + hx, h[2] - hy), (h[1] + hx, h[2] + hy), (h[1] - hx, h[2] + hy)]
            if h[0] != "carport" and gap(b, r) < 1.0:
                say(n, "too near to house", h[0], h[6], round(gap(b, r), 1))
        for k, S in FL.SPOTS.items():
            for s in S:
                if gap(b, [(s[0], s[1])] * 2) < .3:
                    say(n, "on a person's spot", k, s[:2])
        for k, r in FL.RANKS.items():
            q = r[5]
            if min(gap(b, [a, c, a]) for a, c in zip(q, q[1:] + q[:1])) < .8:
                say(n, "in the walk", k)
        for q in list(getattr(FB, "PROPS", [])) + list(getattr(FB, "TREES", [])):
            if gap(b, [(q[1], q[2])] * 2) < (4 if "container" in q[0].lower() else 1.3):
                say(n, "too near to", q[0], q[1:3], round(gap(b, [(q[1], q[2])] * 2), 1))
        for f in FB.FLOODS:
            if gap(b, [f, f]) < 1.0:
                say(n, "on a floodlight", f)
    print(f"{len(P)} vehicles, {bad} conflicts")
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if check() else 0)
