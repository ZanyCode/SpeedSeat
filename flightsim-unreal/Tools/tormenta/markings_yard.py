"""Own markings of the technical and defence buildings (textures.py puts them into T_Decals).
The chipped paint is heaviest at the left end: long texts stand further right."""
import math
import random

ROWS = [
    (128, [("y_rampe", 512, "LAGER 3 · RAMPE", "k", "y"), ("y_boot", 512, "BOOTSHAUS", "w", "b"), ("y_feuer", 512, "FEUERWACHE", "w", "r"), ("y_wind", 512, "WIND: VORHANDEN", "k", "w")]),
    (64, [("y_schiff", 384, "UNSINKBAR II", "w", None), ("y_klein", 448, "PSST! MITTAGSSCHLAF 12-15 UHR", "k", "y"), ("y_garten", 448, "KRÄUTERGARTEN · SPERRZONE", "r", "w"), ("y_matte", 384, "SCHLÜSSEL UNTER DER MATTE", "k", "w"),
          ("y_soot", 384, "@soot", None, None)]),
    (64, [("y_hupen", 320, "BITTE 2 x HUPEN", "k", "y"), ("y_bunker", 384, "BUNKER 1 · KOKOSNÜSSE", "w", "o"), ("y_socken", 384, "SOCKEN HIER NICHT TROCKNEN", "k", "y"), ("y_schlauch", 448, "SCHLAUCH TROCKNET · NICHT ZIEHEN", "r", "w"),
          ("y_run", 192, "@run", None, None), ("y_meer", 320, "LÖSCHWASSER: SIEHE MEER", "w", "r")]),
]


def draw(d, name, x, y, w, h, font):
    """soot and dirt that start at the left end and run out to the right in streaks"""
    r = random.Random(name)
    col, strong = ((14, 12, 10), 225) if name == "soot" else ((52, 42, 30), 150)
    P = [[r.uniform(0, 6.3) for _ in range(3)] for _ in range(2)]
    for j in range(h):
        v = 2 * (j + .5) / h - 1
        reach = .62 + .16 * math.sin(v * 9 + P[0][0]) + .12 * math.sin(v * 23 + P[0][1]) + .08 * math.sin(v * 51 + P[0][2])
        for i in range(w):
            u = (i + .5) / w
            a = max(0, 1 - u / reach) ** .8 * max(0, 1 - abs(v) ** (2.5 + 2 * u)) * min(1, u * 14)
            a *= .82 + .18 * math.sin(u * 17 + v * 6 + P[1][0])
            d.point((x + i, y + j), fill=(*col, int(strong * max(0, min(1, a)))))
