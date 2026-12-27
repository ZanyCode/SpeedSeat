"""Writes the fixed review views, one shot list per rated area, into Tools/shots/review/.

The views are what the blind reviewers rate, so ratings stay comparable: add views, do not change or remove one.
Heights are above the ground or the sea (AGL), taken from Tools/out/island_height.r16, so a camera never ends up under
a changed landscape.  Format of a line: see ACessnaPawn (-shotlist).
"""
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "Tools", "shots", "review")
meta = json.load(open(os.path.join(ROOT, "Tools", "out", "island_meta.json")))
N, SP = meta["size"], meta["spacing_m"]
H = (np.fromfile(os.path.join(ROOT, "Tools", "out", "island_height.r16"), "<u2").reshape(N, N).astype(np.float64) - 32768) * meta["z_scale"] / 128 / 100


def ground(north, east):
    # landscape X = north (columns), Y = east (rows)
    c = (north * 100 - meta["landscape_location_cm"][0]) / (SP * 100)
    r = (east * 100 - meta["landscape_location_cm"][1]) / (SP * 100)
    c0, r0 = int(np.clip(math.floor(c), 0, N - 2)), int(np.clip(math.floor(r), 0, N - 2))
    fc, fr = c - c0, r - r0
    h = H[r0, c0] * (1 - fr) * (1 - fc) + H[r0, c0 + 1] * (1 - fr) * fc + H[r0 + 1, c0] * fr * (1 - fc) + H[r0 + 1, c0 + 1] * fr * fc
    return max(float(h), 0.0)


def agl(name, n, e, up, yaw, pitch, fov=70):
    return f"{name}, {n}, {e}, {ground(n, e) + up:.2f}, {yaw}, {pitch}, {fov}"


# area -> (extra command line, lines). Plain strings are absolute views from earlier reviews.
AREAS = {
    "01_terrain": ("", [
        "vulkan, -900, -300, 900, 38, -24, 70",
        agl("savanne_flug", 1090, -2000, 60, 200, -12),
        agl("savanne_boden", 1090, -2000, 1.8, 200, -3),
        agl("lava_nah", 940, 885, 4, 34, -10, 60),
        "landzunge, -4300, -900, 300, 40, -20, 70"]),
    "02_vegetation": ("", [
        "wald_anflug, -681, -125, 520, 38.7, -10, 60",
        agl("wald_tief", -200, 300, 35, 60, -12),
        agl("wald_boden", -200, 500, 1.8, 60, 2),
        agl("palmen_strand", -2850, -1185, 1.8, 15, 3),
        agl("savanne_baeume", 600, -1500, 6, 120, -3)]),
    "03_rocks": ("", [
        "wasserfall, -350, -323, 98, 58, -6, 70",
        "wasserfall_becken, -311, -313, 80, 93, -8, 70",
        "bach, -344, -327, 56, 72, 16, 70",
        "felsbogen, 731, 4096, 25.0, -105, -11.3, 60",
        "kratersee, 480, 780, 560, 45, -16, 70"]),
    "04_water": ("", [
        "lagune, -3058, -3470, 148, 40, -8, 62, -3020, -3440, 140, 38, 18",
        "riff, -3600, -2500, 350, 60, -25, 70",
        agl("strandrand", -2700, -1463, 1.7, 12, -4),
        "offene_see, -4400, -4300, 12, 225, -4, 70",
        "galeone, -4150, -1300, 60, -90, -10, 70"]),
    "05_light": ("", [
        "mittag_wolken, -2600, -3900, 600, 60, 3, 75",
        "morgen@6.3, -1400, -3150, 60, 30, -6, 70, -1250, -3060, 50, 30, 0",
        "sonnenuntergang@17.95, -2600, -4300, 120, 265, -3, 70, -2480, -4420, 110, 265, -8",
        "daemmerung_piste@18.45, -1400, -3150, 60, 30, -6, 70, -1250, -3060, 50, 30, 0",
        "dorf_nacht@21.5, -2480, -700, 70, -68, -13, 70",
        "mondnacht@23.5, -1500, -3220, 110, 30, 3, 70"]),
    "06_village": ("", [
        "dorf_meer, -2140, -1510, 45, 112, -8, 70",
        "dorf_hoch, -2480, -700, 70, -68, -13, 70",
        agl("dorf_strasse", -2330, -1060, 1.8, -68, 0, 75),
        agl("dorf_platz", -2252, -1187, 1.8, -94, 0),
        agl("strand_boote", -2166, -1264, 2.0, -143, -4)]),
    "07_airport": ("", [
        "anflug, -1900, -3420, 75, 30, -7, 60",
        agl("vorfeld", -880, -2840, 6, -118, -5, 75),
        agl("piste_boden", -1150, -2990, 1.8, 30, 0, 75),
        agl("hallen", -820, -2920, 1.8, -60, 2, 75),
        "platz_schraeg, -700, -3100, 120, 100, -30, 60"]),
    "08_cessna": ("", [
        "c_vorne, -1333.4, -3100.8, 91.5, 177.3, -3.1, 55, -1350.0, -3100.0, 90.0, 30.0, 0",
        "c_seite, -1342.0, -3113.9, 90.5, 120.0, 0.4, 50, -1350.0, -3100.0, 90.0, 30.0, 0",
        "c_bug, -1343.1, -3100.0, 90.2, 172.1, 4.0, 40, -1350.0, -3100.0, 90.0, 30.0, 0",
        "cockpit_anflug, 0, 0, 0, 0, -8, 80, -1350, -3100, 90, 30, 0",
        "cockpit_panel, 0, 0, 0, 5, -30, 65, -1350, -3100, 90, 30, 0",
        "cockpit_seite, 0, 0, 0, 65, -15, 80, -1350, -3100, 90, 30, 0"]),
    "09_eurofighter": ("-aircraft=eurofighter", [
        "ef_hero_ab,-1480,-2985,405,140,-4,50,-1494,-2973,404,80,18",
        "ef_side_gear,-1500,-2985,400,90,0,55,-1500,-2968,400,0,0",
        "ef_rear_ab,-1524,-2990,408,38,-12,55,-1505,-2975,402,20,0",
        "ef_top_turn,-1500,-2990,420,60,-45,55,-1490,-2973,400,100,55",
        "ef_cockpit,0,0,0,0,0,80,-2400,-3700,350,30,0",
        "ef_cockpit_down,0,0,0,0,-28,80,-2400,-3700,350,30,20"]),
    "11_landmarks": ("", [
        "egg_galleon, -3989, -1466, 35.0, -148, -15.8, 60",
        "egg_lighthouse, 2669, 3414, 68.3, -138, -26.1, 60",
        "egg_ruin, 1293, 2064, 227.1, -163, -22.9, 60",
        "egg_observatory, 2144, -1859, 198.1, -137, -17.6, 60",
        "egg_electra, -2481, -4216, 11.9, 170, -18.0, 60",
        "egg_kraken, 1476, 5366, 25.0, -70, -18.9, 60",
        "egg_throne, 3884, -2581, 10.9, -50, -15.6, 60",
        "egg_shark, -3507, -3306, 4.0, 155, -12.1, 60"]),
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for area, (extra, lines) in AREAS.items():
        with open(os.path.join(OUT, area + ".txt"), "w", encoding="utf-8", newline="\n") as f:
            f.write(f"# review views of {area}, written by Tools/dev/make_review_lists.py\n")
            if extra:
                f.write(f"# args: {extra}\n")
            f.write("\n".join(lines) + "\n")
    print(len(AREAS), "lists,", sum(len(v[1]) for v in AREAS.values()), "views")
