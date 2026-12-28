"""What the Eurofighter's scripts share: the cockpit's panels with their switches, the places in the cockpit texture and the
layout of the paint texture. Used by make_eurofighter_panel.py (prints), make_eurofighter_livery.py (paint) and, inside
Blender, by build_eurofighter_cockpit.py and build_eurofighter.py.

Cockpit points are metres relative to the pilot's eye: (forward, right, up).
"""
import math

EYE = (4.71, 0.0, 1.0676)            # aircraft axes: +x forward, +y left, +z up
TILT = math.radians(14)              # main panel leans away from the pilot at the top
MP_C = (0.70, 0.0, -0.425)           # middle of the main panel
CONSOLE_Z = -0.555
SCREENS = {"L": (-0.232, 0.036), "C": (0.0, -0.053), "R": (0.232, 0.036)}
SCREEN = 0.188                       # edge of the visible picture
BEZEL = (0.228, 0.236)
KEY_X, KEY_Y, KEY_STEP = 0.1040, -0.1070, 0.031
HUD_C, HUD_TILT, HUD_W, HUD_H = (0.62, 0.0, -0.052), math.radians(32), 0.36, 0.27

ATLAS = 4096
# region -> pixel rectangle (x, y, w, h) in the cockpit texture; panels also: size in metres
REG = {
    "mp": (0, 0, 2176, 880), "ped": (2184, 0, 700, 700), "hud": (2184, 708, 700, 170),
    "cl": (3176, 0, 456, 2200), "cr": (3640, 0, 456, 2200),
    "wl": (0, 888, 1576, 268), "wr": (1584, 888, 1576, 268), "mirror": (0, 1200, 120, 120), "lamp": (160, 1200, 330, 120),
    "paint": (0, 1340, 1024, 1024), "glare": (1032, 1340, 1024, 1024), "fabric": (0, 2372, 1024, 1024),
    "rubber": (1032, 2372, 512, 512), "stripes": (1552, 2372, 512, 512), "web": (2064, 1340, 256, 1024),
    "hose": (2328, 1340, 256, 512), "metal": (2072, 2372, 512, 512), "plastic": (2592, 1340, 512, 512), "leather": (2592, 1860, 512, 512),
    "seat": (3176, 2208, 920, 700), "knurl": (2328, 1860, 256, 256), "lens": (2328, 2124, 240, 240), "tag": (2592, 2380, 512, 512),
    "glove": (0, 3404, 1100, 688), "leg": (1108, 3404, 1000, 688), "sleeve": (2116, 3404, 700, 688), "card": (2824, 3404, 340, 480),      # the pilot (build_eurofighter_pilot.py), his kneeboard
}
SIZE = {"mp": (0.94, 0.38), "ped": (0.30, 0.30), "hud": (0.22, 0.0534), "cl": (0.20, 0.965), "cr": (0.20, 0.965), "wl": (1.0, 0.17), "wr": (1.0, 0.17), "lamp": (0.066, 0.024), "card": (0.112, 0.158)}
ORIGIN = {"mp": (-0.47, -0.215), "ped": (-0.15, 0.0), "hud": (-0.11, 0.0), "cl": (0, 0), "cr": (0, 0), "wl": (0, 0), "wr": (0, 0), "lamp": (0, 0), "card": (0, 0)}
TILE = {"paint": 0.45, "glare": 0.40, "fabric": 0.34, "rubber": 0.16, "stripes": 0.16, "metal": 0.25, "plastic": 0.12, "leather": 0.24, "knurl": 0.05}


def uv(panel, x, y):
    """panel coordinates in metres -> texture coordinates (v up)"""
    rx, ry, rw, rh = REG[panel]
    w, h = SIZE.get(panel, (1.0, 1.0))
    ox, oy = ORIGIN.get(panel, (0.0, 0.0))
    return ((rx + (x - ox) / w * rw) / ATLAS, 1 - (ry + rh - (y - oy) / h * rh) / ATLAS)


# ------------------------------------------------------------------ switches ---
# plate: a separate panel (x0, y0, x1, y1, title); items: kind, x, y, texts
#   T toggle (below, above), G guarded toggle, K knob (title, marks), P push button (text, lit), C caption lamp (text, colour),
#   D digital window (text, w), S screw-type breaker (text), R round gauge (title), L lever (own geometry), X print only (text, height)
PLATES, ITEMS = [], []


def plate(panel, x0, y0, x1, y1, title="", tone=1.0):
    PLATES.append((panel, x0, y0, x1, y1, title, tone))


def item(panel, kind, x, y, *text):
    ITEMS.append((panel, kind, x, y, text))


# main panel, above the middle display: warning lamps
plate("mp", -0.112, 0.070, 0.112, 0.152, "")
CAP = ["HYD L", "HYD R", "ÖL L", "ÖL R", "GEN L", "GEN R", "TANK L", "TANK R", "KABINE", "LUFT", "BREMSE", "HAKEN"]
for i, s in enumerate(CAP):
    item("mp", "C", -0.0765 + (i % 4) * 0.051, 0.130 - (i // 4) * 0.0195, s, "off")
# left: radio, landing gear
plate("mp", -0.463, 0.052, -0.351, 0.146, "")
item("mp", "X", -0.407, 0.0985, "FUNK 1", 0.0056)
item("mp", "D", -0.407, 0.121, "123.450", 0.070)
item("mp", "K", -0.432, 0.074, "LAUT", 6)
item("mp", "K", -0.376, 0.074, "FREQ", 0)
item("mp", "P", -0.407, 0.076, "SND", 1)
plate("mp", -0.463, -0.080, -0.351, 0.048, "FAHRWERK")
for x, s in ((-0.439, "L"), (-0.422, "B"), (-0.405, "R")):
    item("mp", "C", x, 0.006 if s != "B" else 0.016, s, "off")
item("mp", "L", -0.369, -0.016, "gear")
item("mp", "X", -0.388, 0.022, "EIN", 0.0045)
item("mp", "X", -0.388, -0.060, "AUS", 0.0045)
item("mp", "T", -0.437, -0.046, "HUPE", "AUS")
item("mp", "T", -0.407, -0.046, "NOT", "NORM")
# right: get-you-home readings and the keys of the warning system, no round gauges
plate("mp", 0.351, 0.052, 0.463, 0.146, "")
item("mp", "X", 0.384, 0.0985, "LUFTDRUCK", 0.0050)
item("mp", "D", 0.407, 0.121, "1013 HPA", 0.074)
item("mp", "K", 0.428, 0.074, "QNH", 0)
item("mp", "P", 0.370, 0.076, "STD", 1)
item("mp", "P", 0.395, 0.076, "RAD ALT", 0)
plate("mp", 0.351, -0.080, 0.463, 0.048, "WARNSYSTEM")
for i, s in enumerate(("RUHE", "TON", "TEST", "KAT 1", "KAT 2", "KAT 3", "MWS", "LWR", "GPWS", "LINK", "BIT", "LÖ")):
    item("mp", "P", 0.370 + (i % 3) * 0.0265, 0.022 - (i // 3) * 0.0275, s, i in (1, 6, 8))
# lower row
plate("mp", -0.463, -0.158, -0.290, -0.086, "AUSSENLICHT")
for i, (s, t) in enumerate((("LANDUNG", "EIN"), ("ROLLEN", "EIN"), ("POSITION", "HELL"), ("BLITZ", "EIN"))):
    item("mp", "T", -0.434 + (i % 4) * 0.0385, -0.132, s, t)
plate("mp", -0.284, -0.211, -0.120, -0.086, "SELBSTSCHUTZ")
for i, s in enumerate(("ESM", "ECM", "DÜPPEL", "FACKEL", "LEIN", "LASER")):
    item("mp", "P", -0.258 + (i % 3) * 0.030, -0.115 - (i // 3) * 0.028, s, i == 0)
item("mp", "K", -0.146, -0.130, "WAHL", 5)
item("mp", "G", -0.258, -0.186, "SCHARF", "SICHER")
item("mp", "T", -0.214, -0.186, "MAN", "AUTO")
item("mp", "K", -0.146, -0.186, "STUFE", 7)
plate("mp", 0.120, -0.211, 0.284, -0.086, "TRIEBWERKE")
item("mp", "P", 0.142, -0.118, "START L", 1)
item("mp", "P", 0.172, -0.118, "START R", 1)
item("mp", "G", 0.142, -0.176, "HAHN L", "AUF")
item("mp", "G", 0.184, -0.176, "HAHN R", "AUF")
item("mp", "T", 0.224, -0.182, "PUMPE L", "EIN")
item("mp", "T", 0.260, -0.182, "PUMPE R", "EIN")
item("mp", "K", 0.246, -0.130, "ZÜNDUNG", 3)
plate("mp", 0.290, -0.158, 0.463, -0.086, "ELEKTRIK")
for i, (s, t) in enumerate((("BATT", "EIN"), ("GEN L", "EIN"), ("GEN R", "EIN"), ("EXTERN", "AUS"))):
    item("mp", "T", 0.318 + i * 0.0385, -0.132, s, t)

# pedestal between the knees: way points
plate("ped", -0.142, 0.110, 0.142, 0.292, "WEGPUNKT")
item("ped", "D", -0.090, 0.247, "WP 01  030", 0.084)
for i, s in enumerate(("1", "2N", "3", "4W", "5", "6O", "7", "8S", "9", "LÖ", "0", "EIN")):
    item("ped", "P", -0.112 + (i % 3) * 0.031, 0.217 - (i // 3) * 0.0285, s, 0)
item("ped", "K", 0.042, 0.196, "KURS", 0)
item("ped", "K", 0.105, 0.196, "HÖHE", 0)
item("ped", "T", 0.025, 0.142, "ILS", "TACAN")
item("ped", "T", 0.063, 0.142, "RADAR", "BARO")
item("ped", "T", 0.110, 0.142, "TRÄGH", "GPS")
plate("ped", -0.142, 0.008, 0.142, 0.104, "PEDALE")
item("ped", "K", 0.0, 0.050, "VERST", 9)
item("ped", "S", -0.105, 0.062, "5"), item("ped", "S", -0.080, 0.062, "5"), item("ped", "S", -0.055, 0.062, "10")
item("ped", "S", -0.105, 0.032, "15"), item("ped", "S", -0.080, 0.032, "5"), item("ped", "S", -0.055, 0.032, "10")
item("ped", "S", 0.055, 0.062, "5"), item("ped", "S", 0.080, 0.062, "5"), item("ped", "S", 0.105, 0.062, "20")
item("ped", "S", 0.055, 0.032, "5"), item("ped", "S", 0.080, 0.032, "10"), item("ped", "S", 0.105, 0.032, "5")

# projector housing of the head-up display
item("hud", "K", -0.080, 0.029, "HELL", 7)
item("hud", "K", 0.080, 0.029, "KONTR", 7)
for i, s in enumerate(("TAG", "AUTO", "NACHT", "TEST")):
    item("hud", "P", -0.036 + i * 0.024, 0.027, s, i == 1)

# consoles: x = 0 at the left edge, y = 0 at the rear end
plate("cl", 0.004, 0.872, 0.112, 0.960, "KRAFTSTOFF")
item("cl", "K", 0.032, 0.918, "PUMPEN", 5)
item("cl", "T", 0.064, 0.918, "TANK 1", "EIN")
item("cl", "T", 0.091, 0.918, "TANK 2", "EIN")
plate("cl", 0.116, 0.872, 0.196, 0.960, "TRIMMUNG")
item("cl", "W", 0.136, 0.918, "QUER")
item("cl", "W", 0.156, 0.918, "HÖHE")
item("cl", "W", 0.176, 0.918, "SEITE")
plate("cl", 0.004, 0.785, 0.074, 0.868, "")
item("cl", "T", 0.025, 0.842, "FLÜGEL", "EIN")
item("cl", "T", 0.053, 0.842, "RUMPF", "EIN")
item("cl", "T", 0.025, 0.806, "QUERT", "AUTO")
item("cl", "T", 0.053, 0.806, "BETANK", "ZU")
plate("cl", 0.078, 0.785, 0.196, 0.868, "")
item("cl", "P", 0.096, 0.848, "APU", 1), item("cl", "P", 0.118, 0.848, "BLEED", 0), item("cl", "P", 0.140, 0.848, "ECS", 1)
item("cl", "K", 0.108, 0.818, "ZAPF", 4)
item("cl", "G", 0.172, 0.836, "ABLASSEN", "ZU")
item("cl", "B", 0.164, 0.797, "NUR ÜBER 1500 M")
plate("cl", 0.004, 0.425, 0.196, 0.780, "", 0.72)          # throttle
item("cl", "T", 0.172, 0.745, "KLAPPEN", "AUTO")
item("cl", "T", 0.172, 0.700, "BREMSE", "EIN")
item("cl", "V", 0.172, 0.642, "REIBUNG")
item("cl", "P", 0.172, 0.572, "TAKT", 0), item("cl", "P", 0.172, 0.548, "RUF", 0)
item("cl", "K", 0.172, 0.512, "STÖR", 6)
item("cl", "T", 0.172, 0.468, "FUNK", "1")
plate("cl", 0.004, 0.215, 0.196, 0.420, "FUNK 2")
item("cl", "D", 0.100, 0.372, "243.000", 0.090)
for i, s in enumerate(("1", "2", "3", "4", "5", "6", "7", "8", "9")):
    item("cl", "P", 0.040 + (i % 3) * 0.028, 0.330 - (i // 3) * 0.028, s, 0)
item("cl", "K", 0.155, 0.312, "KANAL", 0)
item("cl", "K", 0.155, 0.246, "LAUT", 7)
item("cl", "T", 0.040, 0.238, "WACHE", "EIN")
item("cl", "T", 0.080, 0.238, "KRYPTO", "AUS")
plate("cl", 0.004, 0.005, 0.196, 0.210, "SAUERSTOFF")
item("cl", "R", 0.062, 0.130, "o2")
item("cl", "T", 0.140, 0.145, "100 %", "NORM")
item("cl", "T", 0.140, 0.075, "G-HOSE", "EIN")
item("cl", "K", 0.055, 0.050, "FLUSS", 5)

plate("cr", 0.004, 0.866, 0.122, 0.960, "BELEUCHTUNG")
item("cr", "V", 0.024, 0.915, "ANZEIGEN"), item("cr", "V", 0.052, 0.915, "PULTE"), item("cr", "V", 0.080, 0.915, "FLUT")
item("cr", "P", 0.106, 0.924, "TEST", 0), item("cr", "P", 0.106, 0.896, "NVG", 0)
plate("cr", 0.126, 0.866, 0.196, 0.960, "TRÄGH")
item("cr", "K", 0.161, 0.922, "NAV", 6)
item("cr", "T", 0.147, 0.888, "LAGE", "SCHN"), item("cr", "T", 0.175, 0.888, "GPS", "EIN")
plate("cr", 0.004, 0.785, 0.196, 0.862, "")
item("cr", "D", 0.050, 0.844, "N 14 05.2", 0.076)
for i, s in enumerate(("1", "2", "3", "4", "5", "6", "7", "8")):
    item("cr", "P", 0.112 + (i % 4) * 0.0225, 0.846 - (i // 4) * 0.0225, s, i == 2)
item("cr", "T", 0.022, 0.812, "KARTE", "EIN"), item("cr", "T", 0.048, 0.812, "BAND", "EIN"), item("cr", "T", 0.074, 0.812, "DATEN", "AUS")
item("cr", "X", 0.146, 0.797, "MISSIONSDATEN", 0.0040)
plate("cr", 0.004, 0.676, 0.112, 0.780, "KLIMA")
item("cr", "K", 0.032, 0.738, "TEMP", 9), item("cr", "K", 0.080, 0.738, "GEBLÄSE", 5)
item("cr", "T", 0.032, 0.699, "STAULUFT", "AUTO"), item("cr", "T", 0.060, 0.699, "ENTNEB", "AUS"), item("cr", "T", 0.086, 0.699, "ANZUG", "EIN")
plate("cr", 0.116, 0.676, 0.196, 0.780, "DRUCK")
item("cr", "G", 0.146, 0.742, "ABLASS", "NORM")
item("cr", "B", 0.1425, 0.690, "VOR ÖFFNEN")
plate("cr", 0.004, 0.590, 0.196, 0.672, "")
for i, s in enumerate(("5", "5", "10", "15", "3", "5", "10", "20", "5", "2")):
    item("cr", "S", 0.022 + (i % 5) * 0.022, 0.652 - (i // 5) * 0.030, s)
item("cr", "T", 0.142, 0.640, "GEN L", "EIN"), item("cr", "T", 0.172, 0.640, "GEN R", "EIN")
item("cr", "X", 0.157, 0.605, "ELEKTRIK", 0.0040)
plate("cr", 0.004, 0.385, 0.196, 0.585, "KENNUNG IFF")
item("cr", "D", 0.075, 0.540, "3A 7000", 0.090)
item("cr", "K", 0.155, 0.528, "MODUS", 6)
for i, s in enumerate(("1", "2", "3A", "C", "4", "S")):
    item("cr", "P", 0.040 + (i % 3) * 0.028, 0.488 - (i // 3) * 0.028, s, i in (2, 3))
item("cr", "T", 0.135, 0.460, "IDENT", "AUS")
item("cr", "G", 0.050, 0.418, "NOTRUF", "NORM")
item("cr", "T", 0.105, 0.418, "ANT", "OBEN")
item("cr", "T", 0.150, 0.418, "CODE", "HALT")
plate("cr", 0.004, 0.185, 0.196, 0.380, "FLUGSTEUERUNG")
for i, s in enumerate(("FCS 1", "FCS 2", "FCS 3", "FCS 4")):
    item("cr", "C", 0.034 + i * 0.044, 0.340, s, "green")
item("cr", "G", 0.050, 0.290, "ERSATZ", "NORM")
item("cr", "G", 0.105, 0.290, "RUDER", "NORM")
item("cr", "P", 0.155, 0.292, "RESET", 0)
item("cr", "K", 0.055, 0.225, "TRIMM", 9)
item("cr", "T", 0.120, 0.225, "VORFLÜGEL", "AUTO")
item("cr", "T", 0.165, 0.225, "BREMSE", "EIN")
plate("cr", 0.004, 0.005, 0.196, 0.180, "BODENTEST")
for i in range(8):
    item("cr", "S", 0.035 + (i % 4) * 0.043, 0.130 - (i // 4) * 0.045, ("5", "10", "3", "15", "20", "5", "2", "7")[i])
item("cr", "T", 0.060, 0.034, "TEST", "AUS")
item("cr", "T", 0.140, 0.034, "WARTUNG", "FLUG")

# side walls: x runs to the pilot's right when he looks at them, y up from the console
plate("wl", 0.58, 0.012, 0.93, 0.158, "SICHERUNGEN")
plate("wl", 0.20, 0.012, 0.57, 0.158, "KABINENDACH")
item("wl", "L", 0.28, 0.080, "canopy")
item("wl", "X", 0.315, 0.120, "AUF", 0.007)
item("wl", "X", 0.315, 0.036, "ZU", 0.007)
item("wl", "G", 0.42, 0.080, "DACH ABWURF", "SICHER")
item("wl", "C", 0.52, 0.100, "VERRIEG", "green")
item("wl", "C", 0.52, 0.072, "OFFEN", "off")
plate("wr", 0.07, 0.012, 0.42, 0.158, "SICHERUNGEN")
plate("wr", 0.43, 0.012, 0.80, 0.158, "FANGHAKEN")
item("wr", "L", 0.52, 0.080, "hook")
item("wr", "X", 0.485, 0.120, "EIN", 0.007)
item("wr", "X", 0.485, 0.036, "AUS", 0.007)
item("wr", "G", 0.62, 0.080, "NOTSTROM", "NORM")
item("wr", "G", 0.70, 0.080, "HYD NOT", "NORM")
for i in range(24):
    for w, x0 in (("wl", 0.612), ("wr", 0.102)):
        item(w, "S", x0 + (i % 8) * 0.041, 0.124 - (i // 8) * 0.040, ("5", "10", "3", "15", "20", "5", "2", "7", "5", "5", "10")[(i * 7 + (w == "wr") * 3) % 11])
# lit copy of the three gear lamps, shown by the game while the legs are down
for i, s in enumerate("LBR"):
    item("lamp", "C", 0.011 + i * 0.022, 0.012, s, "green")
KEYS = {"L": ("ATT", "HDG", "TCN", "ILS", "HUD", "DIM"), "C": ("2 KM", "5 KM", "NORD", "KURS", "WPT", "DIM"), "R": ("ENG", "FUEL", "HYD", "ELEK", "ECS", "DIM")}

# ------------------------------------------------------------------ paint texture of the outside (4096 x 4096) ---
# view -> pixel rectangle, then what it shows in metres: a0..a1 from left to right, b0..b1 from bottom to top
PAINT = {
    "left": ((0, 0, 4080, 676), (-7.4, 9.6), (-1.37, 1.447)), "right": ((0, 680, 4080, 676), (-7.4, 9.6), (-1.37, 1.447)),      # x, z
    "top": ((0, 1360, 4080, 384), (-7.4, 9.6), (-0.8, 0.8)), "bot": ((0, 1748, 4080, 624), (-7.4, 9.6), (-1.3, 1.3)),          # x, y
    "wtop": ((0, 2376, 1680, 1104), (-3.95, 3.05), (0.85, 5.45)), "wbot": ((1684, 2376, 1680, 1104), (-3.95, 3.05), (0.85, 5.45)),      # x, |y|
    "canard": ((3368, 2376, 724, 540), (4.65, 6.75), (0.5, 2.066)),                                                              # x, |y|
    "finl": ((0, 3484, 1060, 612), (-6.9, -1.6), (0.36, 3.42)), "finr": ((1064, 3484, 1060, 612), (-6.9, -1.6), (0.36, 3.42)),      # x, z
}
# surface patterns: pixel rectangle, metres of its width
SURF = {
    "white": ((3368, 2920, 360, 280), 0.8), "bay": ((3732, 2920, 360, 280), 0.8), "metal": ((3368, 3204, 360, 276), 0.5), "dark": ((3732, 3204, 360, 276), 0.8),
    "nozzle": ((2128, 3484, 960, 300), 1.0), "tyre": ((3092, 3484, 480, 300), 1.0), "cloth": ((3576, 3484, 516, 300), 0.35),
    "hot": ((2128, 3788, 480, 304), 1.0), "duct": ((2612, 3788, 480, 304), 1.0), "plain": ((3096, 3788, 480, 304), 0.9), "gloss": ((3580, 3788, 512, 304), 0.8),
}


def paint_uv(view, a, b):
    (x, y, w, h), (a0, a1), (b0, b1) = PAINT[view]
    return ((x + (a - a0) / (a1 - a0) * w) / ATLAS, 1 - (y + (1 - (b - b0) / (b1 - b0)) * h) / ATLAS)


def surf_uv(name, u, v):
    """u, v 0..1 inside a surface pattern"""
    (x, y, w, h), _ = SURF[name]
    return ((x + 1.5 + min(max(u, 0), 1) * (w - 3)) / ATLAS, 1 - (y + 1.5 + (1 - min(max(v, 0), 1)) * (h - 3)) / ATLAS)
