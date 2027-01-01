"""Where the models of Tools/tormenta stand on Isla Tormenta. WISHES says what belongs where; run by itself this looks for the nearest free, level
ground (python Tools/tormenta_places.py [plan dir]) and writes Tools/tormenta_places.json, which Content/Python/fort_models.py builds.
Metres, local: x = north, y = east; yaw 0 = the front looks north, 90 = east. Needs Tools/out/fort_*.json and Tools/out/tormenta/mesh/tormenta.json."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, "tormenta_places.json")
SEA = 0.0
# (model, x, y, yaw[, options]): r = how far it may move to find room (m, default 14), gap = free space round it (m), slope = allowed step of the ground (m),
# fix = True: exactly here, no search; z = height (boats)
WISHES = [
    # ---- camp, the open corner behind the gate: bar with terrace, obstacle course, hospital
    ("bar_hut", -440, 232, 0), ("barbecue", -430, 240, 200), ("table_tennis", -448, 248, 30), ("flamingo_pool", -428, 224, 90), ("sidecar", -433, 222, 60), ("hammocks", -450, 222, 90),
    ("climbing_wall", -492, 192, 90), ("rope_net", -492, 205, 90), ("monkey_bars", -492, 217, 90), ("balance_beams_b", -492, 229, 90), ("tyre_steps", -492, 241, 90), ("notice_board", -484, 186, 180),
    ("hospital_tent", -455, 152, 0, {"r": 30}), ("ambulance", -440, 160, 90), ("washing_line", -470, 150, 0), ("water_trailer", -466, 250, 30),
    ("post_office", -400, 222, 0, {"r": 24}), ("bike_rack", -404, 212, 0), ("notice_board_b", -392, 192, 0), ("sentry_box", -373.4, 191.2, 0, {"fix": True}), ("sentry_box", -373.4, 208.8, 0, {"fix": True}),
    ("scout_car", -412, 250, 180), ("troop_carrier", -395, 290, 180, {"r": 20}), ("tank_plinth", -440, 190, 0, {"r": 20}), ("bus", -470, 196, 90, {"r": 20}), ("fire_point_b", -384, 222, 0),
    # camp, the rest
    ("wash_house_b", -545, 160, 0, {"r": 20}), ("toilets", -548, 148, 0), ("dustbins", -500, 118, 90), ("field_kitchen", -492, 92, 0, {"r": 20}), ("water_trailer_b", -488, 104, 0), ("cable_drums_b", -495, -28, 0),
    ("siren_mast", -420, -40, 0, {"r": 20}), ("garden_gnomes", -428, 6, 0), ("kerb_bed", -412, 30, 0), ("kerb_bed", -470, 100, 0), ("chicken_coop", -484, 30, 90, {"r": 20}), ("fire_point", -548, 60, 0), ("fire_point", -548, 10, 0),
    ("water_point", -536, 88, 0), ("duckboards_b", -540, 142, 90), ("notice_board", -412, 104, 0), ("tracked_carrier", -540, 270, 0, {"r": 20}), ("scout_car_b", -430, -45, 90, {"r": 20}),
    # ---- yard: power house, building machines, lorries under repair
    ("power_house", -516, 588, 0, {"r": 24}), ("generator_light", -470, 590, 0), ("fire_station", -440, 585, 0, {"r": 24}), ("bulldozer", -500, 625, 30, {"r": 24}), ("excavator_b", -512, 618, 60, {"r": 24}), ("road_roller", -490, 612, 90, {"r": 24}),
    ("lorry_workshop_b", -478, 500, 90, {"r": 20}), ("lorry_crane", -476, 540, 30, {"r": 20}), ("lorry_fuel_b", -466, 628, 0, {"r": 20}), ("lorry_open_b", -508, 480, 90, {"r": 20}), ("scaffold", -488, 522, 0), ("cement_corner", -530, 628, 0, {"r": 20}),
    ("pipe_stack", -520, 626, 0, {"r": 20}), ("pipe_stack_b", -524, 634, 0, {"r": 20}), ("cable_drums_b", -500, 575, 0), ("dustbins", -500, 560, 0), ("fire_point", -492, 530, 0), ("toilets", -545, 575, 0),
    # ---- harbour: loading hall, boat shed, landing craft
    ("loading_hall", -232, -96, 0, {"r": 24}), ("lorry", -228, -122, 90, {"r": 20}), ("boat_shed", -212, -425, 0, {"r": 26}), ("boat_trailer", -206, -408, 20, {"r": 20}), ("rubber_boat", -208, -398, 60, {"r": 16}), ("lorry_fuel", -240, -345, 90, {"r": 24}),
    ("landing_craft_b", -191.6, -285, 90, {"fix": True, "z": SEA}), ("rubber_boat_b", -193.0, -122, 90, {"fix": True, "z": SEA}), ("landing_craft", -191.6, -215, 270, {"fix": True, "z": SEA}),
    ("searchlight", -206, -90, 0), ("fire_point", -208, -160, 0), ("pipe_stack", -244, -150, 0, {"r": 20}), ("toilets", -256, -310, 90, {"r": 20}), ("dustbins", -246, -230, 0), ("bike_rack", -250, -90, 0),
    # ---- airfield: tower, quarters of the pilots, what stands round the apron
    ("control_tower", -847, 420, 180, {"r": 40}), ("nissen_hut", -698, 190, 180, {"r": 40}), ("nissen_hut_b", -698, 214, 180, {"r": 40}), ("bar_hut_b", -698, 240, 180, {"r": 40}), ("tow_tractor_b", -717.0, 262.0, 90, {"fix": True}), ("baggage_cart", -717.1, 257.8, 88, {"fix": True}),
    ("baggage_cart_b", -716.9, 253.8, 91, {"fix": True}), ("ammo_bunker", -690, 900, 180, {"r": 90}), ("lorry_open", -700, 880, 90, {"r": 50}), ("generator_light", -716, 320, 180, {"r": 30}), ("garden_gnomes", -700, 226, 180, {"r": 30}), ("washing_line", -690, 200, 0, {"r": 30}),
    ("fire_point_b", -716, 400, 180, {"r": 20}), ("lorry_workshop", -716, 560, 180, {"r": 30}), ("troop_carrier_b", -700, 590, 180, {"r": 40}), ("searchlight_trailer", -838, 590, 180, {"r": 20}),
    # ---- shooting range east of the camp fence or wherever a level strip of 40 m is free
    ("shooting_range", -620, 380, 0, {"r": 120, "strip": 32}),
    # ---- barriers on the roads: pillbox, blocks, spikes
    ("pillbox_b", -655, -322, 200, {"r": 70, "slope": 0.7}), ("pillbox_b", -340, -195, 90, {"r": 30}), ("pillbox_b", 262, 446, 0, {"r": 70, "slope": 0.8}), ("road_spikes_sign_b", -660, -312, 0, {"r": 20}), ("road_spikes_sign_b", -360, -170, 0, {"r": 20}),
    *[("barrier_block", -634 + 2.6 * i, -318 + 1.2 * i, 20, {"r": 12}) for i in range(4)], *[("barrier_block", -345 + 1.5 * i, -165 + 2.6 * i, 60, {"r": 12}) for i in range(4)],
    # ---- command post at the bunker, radio station on the summit
    ("command_post_b", 404, 270, 180, {"r": 40}), ("radio_station_b", 785, 585, 200, {"r": 50}), ("tank", 420, 400, 200, {"r": 30}), ("field_kitchen_b", 418, 282, 90, {"r": 30}), ("searchlight", 410, 380, 180, {"r": 20}), ("tank", -360, 222, 0, {"r": 50, "slope": 0.7}),
    # ---- beach beside the harbour: obstacles against landing craft; gun positions on the coast (GROUPS)
    ("@beach", -240, -490, 0, {"r": 90, "slope": 2.5}), ("@beach", -190, -620, 20, {"r": 90, "slope": 2.5}), ("@beach", -400, -910, 330, {"r": 120, "slope": 2.5}),
    *[("@gun", x, y, yaw, {"r": 110, "slope": 0.9}) for x, y, yaw in ((-250, -520, 300), (-780, -900, 250), (860, -620, 330), (130, 930, 70), (-960, 960, 100), (-690, 60, 180))],
]
# things that belong together: (model, forward, right, yaw)
GROUPS = {
    "@gun": [("gun_pit", 0, 0, 0), ("basket_wall", 4.2, -1.7, 0), ("basket_wall", 4.2, 1.7, 0), ("basket_corner", 3.9, -4.6, 0), ("basket_wall", 0.4, 5.2, 90), ("duckboards_b", -4.4, 0.0, 0), ("hedgehog_b", 8.0, -3.4, 20), ("wire_coil", 8.2, 1.0, 90), ("wire_coil", 8.2, 5.2, 88)],
    "@beach": [("dragon_teeth", 0, -7.0, 90), ("dragon_teeth", 0.3, -1.5, 92), ("dragon_teeth", -0.2, 4.0, 88), ("hedgehog", 4.6, -9.0, 10), ("hedgehog_b", 5.0, -4.4, 60), ("hedgehog", 4.4, 0.6, 130), ("hedgehog_b", 5.1, 5.4, 200),
               ("wire_end", -4.2, -11.2, 90), ("wire_coil", -4.2, -8.0, 90), ("wire_coil", -4.1, -3.9, 90), ("wire_coil", -4.3, 0.2, 90), ("wire_coil", -4.2, 4.3, 90)],
}


def box(name, x, y, yaw, info, grow=0.0):
    """corners of a model on the ground; the files have y to the left, the island has it to the right"""
    b = info[name]["box"]
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in ((b[0] - grow, -b[4] - grow), (b[3] + grow, -b[4] - grow), (b[3] + grow, -b[1] + grow), (b[0] - grow, -b[1] + grow))]


def solve(out=None):
    import numpy as np
    from PIL import Image, ImageDraw
    sys.path.insert(0, HERE)
    import check_fort_buildings as C
    import fort_buildings_places as P
    import fort_life_places as F
    import plan_fort_base as B
    info = json.load(open(os.path.join(HERE, "out", "tormenta", "mesh", "tormenta.json"), encoding="utf-8"))
    B.INFO.update({k: v for k, v in json.load(open(os.path.join(HERE, "out", "fort", "mesh", "fort.json"), encoding="utf-8")).items()})
    K, X0, Y0, N = 4, -1200, -1200, 2400                       # quarter metres
    at = lambda p: ((p[1] - Y0) * K, (p[0] - X0) * K)      # noqa: E731
    im = Image.new("1", (N * K, N * K))
    d = ImageDraw.Draw(im)

    def area(q, grow):
        d.polygon([at(p) for p in q], fill=1)
        d.line([at(p) for p in list(q) + [q[0]]], fill=1, width=max(1, round(2 * grow * K)))

    def dot(x, y, r):
        u, v = at((x, y))
        d.ellipse((u - r * K, v - r * K, u + r * K, v + r * K), fill=1)
    for kind, name, line, w in B.taken():
        if kind == "walk" and name == "wache_lager":
            w = 1.0
        if len(line) == 1:
            dot(*line[0], w + 0.3)
        elif w:
            d.line([at(p) for p in line], fill=1, width=round(2 * (w + 0.9) * K), joint="curve")
        else:
            area(line, 0.9)
    for n, x, y, yaw, z in B.dense():
        area(B.foot(n, x, y, yaw), 0.3 if n in P.FLAT else 0.8)
    for a, b in P.HEDGES:
        d.line([at(a), at(b)], fill=1, width=6 * K // 2)
    life = json.load(open(os.path.join(HERE, "out", "fort_life.json"), encoding="utf-8"))
    for L in life["lines"].values():
        d.line([at(p) for p in L], fill=1, width=round(2 * 3.6 * K), joint="curve")
    r = P.RUNWAY
    area([(r["x"] + s * 40, r["y"] + t * 900) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1)
    for q in P.PAVING:
        area(q, 2.0)
    for n, y in P.SHELTERS:
        area([(-746, y - 24), (-685, y - 24), (-685, y + 24), (-746, y + 24)], 1)
    for s in C.M["launchers"]:
        dot(s["pos"][0] - C.CX, s["pos"][1] - C.CY, 19)
    for x, y, a in ((*P.BUNKER[:2], 40), (*P.PEN[:2], 45), (*P.SILO[:2], 32), (841, 640, 14), (806, 622, 8), (800, 604, 9), (P.PARADE[0], P.PARADE[1], 1) if hasattr(P, "PARADE") else (0, 0, 0)):
        dot(x, y, a)
    area([(F.PARADE[0] + s * F.PARADE[2], F.PARADE[1] + t * F.PARADE[3]) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))], 1)
    for n, (x, y) in {n: (x, y) for n, x, y in P.BARRIERS}.items():
        arm, hut, seat, signs = P.GATES[n]
        g = math.radians(arm)
        d.line([at((x, y)), at((x + 8 * math.cos(g), y + 8 * math.sin(g)))], fill=1, width=4 * K)
        for q in (hut, seat, *signs):
            dot(*q, 2.4)
    big = {"forest": 1.3, "forest palms": 0.8, "beach palms": 0.8, "young palms": 0.7, "lone trees": 1.5, "bushes": 0.9, "scrub": 0.5, "tree ferns": 0.8, "shore": 1.5, "shore big": 5, "foot": 2.5, "slopes": 2, "crags": 5, "field": 1.6, "verge": 0.5,
           "fan": 1, "fan blocks": 1, "portal": 2, "cliffs": 9, "scree": 1}
    for l in json.load(open(os.path.join(HERE, "out", "fort_nature.json")))["layers"]:
        if l["group"] in big:
            for t in l["at"]:
                x, y = t[0] - C.CX, t[1] - C.CY
                if abs(x) < 1190 and abs(y) < 1190:
                    dot(x, y, big[l["group"]])
    res, bad = [], []
    for name, x, y, yaw, *o in WISHES:
        o = o[0] if o else {}
        if name[0] == "@":
            q = [p for m, f, r_, a in GROUPS[name] for p in box(m, f, r_, a, info)]
            b = [min(p[0] for p in q), -max(p[1] for p in q), 0, max(p[0] for p in q), -min(p[1] for p in q), 2]
        else:
            b = info[name]["box"]
        if o.get("fix"):
            area(box(name, x, y, yaw, info), 0.5)
            res.append([name, round(x, 2), round(y, 2), yaw, o.get("z")])
            continue
        busy = np.array(im)
        house = name[0] != "@" and info[name]["kind"].startswith("buildings")
        gap, slope = o.get("gap", 1.2 if house else 0.5), o.get("slope", 0.45 if house else 0.5)
        far = b[3] + o.get("strip", 0.0)
        u, v = np.meshgrid(np.arange(b[0] - gap, far + gap + 0.2, 0.25), np.arange(-b[4] - gap, -b[1] + gap + 0.2, 0.25))
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        du, dv = (u * c - v * s).ravel(), (u * s + v * c).ravel()
        R, best = o.get("r", 14.0), None
        cand = sorted((math.hypot(i, j), i, j) for i in np.arange(-R, R + .1, 0.5) for j in np.arange(-R, R + .1, 0.5) if math.hypot(i, j) <= R)
        for _, i, j in cand:
            px, py = x + i, y + j
            iy, ix = np.round((px + du - X0) * K).astype(int), np.round((py + dv - Y0) * K).astype(int)
            if busy[iy, ix].any():
                continue
            h = [C.H(px + a * c - w * s, py + a * s + w * c) for a in np.linspace(b[0], far, 5) for w in np.linspace(-b[4], -b[1], 4)]
            if max(h) - min(h) > slope or min(h) < (0.5 if name == "@beach" else 1.6) or name == "@beach" and max(h) > 4.5:
                continue
            best = (px, py)
            break
        if not best:
            bad.append(f"{name} {x} {y}: no room")
            continue
        for m, f, r_, a in GROUPS.get(name, [(name, 0, 0, 0)]):
            px, py = float(best[0]) + f * c - r_ * s, float(best[1]) + f * s + r_ * c
            area(box(m, px, py, yaw + a, info), 0.5)
            if name[0] == "@":
                res.append([m, round(px, 2), round(py, 2), (yaw + a) % 360, None])
        if name[0] == "@":
            print(f"{name} at {best[0]:.0f} {best[1]:.0f}, ground {min(h):.1f} to {max(h):.1f}")
            continue
        res.append([name, round(float(best[0]), 2), round(float(best[1]), 2), yaw, None])
        if o.get("strip"):                                       # the targets stand at the end of the range
            px, py = best
            for t, a, w in (("target_row", o["strip"] - 1.5, 0.0), ("target_row_b", o["strip"] - 8, -1.6)):
                res.append([t, round(float(px + a * c - w * s), 2), round(float(py + a * s + w * c), 2), yaw + 180, None])
            area([(px + a * c - w * s, py + a * s + w * c) for a, w in ((0, -5), (o["strip"] + 2, -5), (o["strip"] + 2, 5), (0, 5))], 0.5)
    json.dump({"_": "made by Tools/tormenta_places.py: model, x, y, yaw, height (null = on the ground)", "places": res}, open(FILE, "w", encoding="utf-8", newline="\n"), indent=0)
    print("\n".join(bad), f"\n{len(res)} placed, {len(bad)} without room; models not used:", ", ".join(sorted(set(info) - {q[0] for q in res})))
    if out:
        for n, (x0, y0, x1, y1) in {**B.AREAS, "feld": (-880, 100, -640, 930), "kommando": (230, 200, 520, 500), "gipfel": (720, 500, 860, 700), "west": (-700, -360, -600, -260), "nordtor": (-400, -240, -300, -130)}.items():
            k = 7 if (y1 - y0) < 420 else 3
            a = np.array(im)[max(0, (x0 - X0) * K):(x1 - X0) * K, (y0 - Y0) * K:(y1 - Y0) * K][::-1]
            p = Image.fromarray(np.where(a, 205, 245).astype(np.uint8)).convert("RGB").resize(((y1 - y0) * k, (x1 - x0) * k))
            e = ImageDraw.Draw(p)
            t = lambda q: ((q[1] - y0) * k, (x1 - q[0]) * k)      # noqa: E731
            for m, x, y, yaw, z in res:
                if x0 < x < x1 and y0 < y < y1:
                    e.polygon([t(q) for q in box(m, x, y, yaw, info)], fill=(200, 70, 30) if info[m]["kind"].startswith("build") else (60, 110, 60) if info[m]["kind"].startswith("veh") else (60, 90, 190))
                    e.text(t((x, y)), m, fill=(0, 0, 0))
            p.save(os.path.join(out, f"modelle_{n}.png"))


if __name__ == "__main__":
    solve(sys.argv[1] if len(sys.argv) > 1 else None)
