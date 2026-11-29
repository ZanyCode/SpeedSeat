"""Small animated-life meshes: seagull and frigatebird (body + one wing; the game mirrors the wing with scale Y = -1 and
flaps it about X), dolphin, boat wake. Mesh / slot names are used by Content/Python/places.py (LIFE_COL) and FlightLife.cpp.
Run: blender -b -P Tools/build_life.py   -> Tools/out/life/*.fbx
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from eggkit import Model, ellipsoid, extrude_outline, lathe, loft, tube  # noqa: E402

OUT = os.path.join(HERE, "out", "life")
os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


def wing_sheet(m, outline_le, outline_te, slot, thick=0.012, tip_slot=None, tip_from=None):
    """Wing as a thin lofted sheet: leading-edge and trailing-edge polylines (same count, root -> tip)."""
    rings = []
    for (a, b) in zip(outline_le, outline_te):
        a, b = Vector(a), Vector(b)
        mid = (a + b) / 2
        rings.append([tuple(a), tuple(mid + Vector((0, 0, thick))), tuple(b), tuple(mid - Vector((0, 0, thick)))])
    fn = None
    if tip_slot:
        fn = lambda c, n: tip_slot if c.y > tip_from else slot
    m.add(loft(rings), slot, smooth=True, slot_fn=fn)


def gull():
    """Herring-gull shape: white body, grey wings with black tips (black via the frigate slot colour), yellow beak."""
    b = 0.16
    m = Model("bird_gull_body")
    m.add(lathe([(-2.2 * b, 0.0), (-1.6 * b, 0.35 * b), (-0.6 * b, 0.62 * b), (0.6 * b, 0.68 * b), (1.4 * b, 0.55 * b), (1.9 * b, 0.42 * b),
                 (2.25 * b, 0.25 * b), (2.4 * b, 0.0)], 12, (0, 0, 0), "X", 1.0, 0.95), "M_GullWhite", smooth=True)
    m.add(tube([(2.35 * b, 0, 0.05 * b), (2.95 * b, 0, -0.05 * b)], (0.09 * b, 0.02 * b), 6), "M_Beak", smooth=True)
    m.add(extrude_outline([(-1.9 * b, 0.0), (-2.9 * b, 0.42 * b), (-2.9 * b, -0.42 * b)], "XY", 0.02 * b, 0.0), "M_GullGrey")
    m.export(OUT)
    m = Model("bird_gull_wing")
    span = 0.65
    le = [(0.35 * b, 0.05, 0.0), (0.42 * b, span * 0.35, 0.03), (0.2 * b, span * 0.7, 0.02), (-0.4 * b, span, -0.01)]
    te = [(-0.7 * b, 0.05, 0.0), (-0.85 * b, span * 0.35, 0.02), (-0.75 * b, span * 0.7, 0.01), (-0.55 * b, span * 0.98, -0.01)]
    wing_sheet(m, le, te, "M_GullGrey", 0.012, "M_Frigate", span * 0.78)
    m.export(OUT)


def frigate():
    """Magnificent frigatebird: black, long angular wings bent at the wrist, deep forked tail, hooked beak."""
    b = 0.2
    m = Model("bird_frigate_body")
    m.add(lathe([(-1.8 * b, 0.0), (-1.2 * b, 0.32 * b), (0.0, 0.55 * b), (1.0 * b, 0.5 * b), (1.7 * b, 0.32 * b), (2.0 * b, 0.0)], 12, (0, 0, 0), "X",
                1.0, 0.9), "M_Frigate", smooth=True)
    m.add(tube([(1.95 * b, 0, 0.03), (2.9 * b, 0, 0.0), (3.05 * b, 0, -0.04)], (0.07 * b, 0.025 * b), 6), "M_GullGrey", smooth=True)
    for s in (1, -1):    # forked tail
        m.add(extrude_outline([(-1.6 * b, 0.0), (-4.2 * b, s * 0.75 * b), (-3.9 * b, s * 0.45 * b), (-1.8 * b, s * 0.05 * b)], "XY", 0.02 * b, 0.0),
              "M_Frigate")
    m.export(OUT)
    m = Model("bird_frigate_wing")
    span = 1.1
    le = [(0.3 * b, 0.05, 0.0), (0.7 * b, span * 0.38, 0.05), (0.0, span * 0.65, 0.03), (-0.9 * b, span * 0.85, 0.0), (-2.0 * b, span, -0.03)]
    te = [(-0.8 * b, 0.05, 0.0), (-0.6 * b, span * 0.38, 0.04), (-1.0 * b, span * 0.62, 0.02), (-1.6 * b, span * 0.82, 0.0), (-2.15 * b, span * 0.98, -0.03)]
    wing_sheet(m, le, te, "M_Frigate", 0.015)
    m.export(OUT)


def dolphin():
    """Bottlenose dolphin, 3 m: streamlined body with beak and melon, dorsal fin, pectoral flippers, flukes."""
    m = Model("dolphin")
    prof = [(-1.55, 0.0), (-1.4, 0.1), (-0.9, 0.22), (-0.2, 0.36), (0.4, 0.42), (0.9, 0.38), (1.15, 0.3), (1.3, 0.18), (1.32, 0.1), (1.6, 0.07),
            (1.68, 0.0)]
    v, f = lathe(prof, 16, (0, 0, 0), "X", 0.85, 1.0)
    v = [(x, y, z + (0.07 if x > 1.0 and z > 0 else 0.0)) for x, y, z in v]   # melon bump
    m.add((v, f), "M_Dolphin", smooth=True)
    from eggkit import airfoil
    rings = []
    for z, le, ch in ((0.3, 0.25, 0.55), (0.55, 0.05, 0.38), (0.72, -0.18, 0.18), (0.78, -0.3, 0.06)):
        rings.append([(le + ax, ay, z) for ax, ay in airfoil(ch, 0.12, 10, 0.0)])
    m.add(loft(rings), "M_Dolphin", smooth=True)
    for s in (1, -1):
        m.add(tube([(0.65, s * 0.25, -0.15), (0.45, s * 0.52, -0.3)], (0.08, 0.02), 6,
                   shape=lambda i, t: [(0.12 * (1 - 0.6 * t) * math.cos(a), 0.03 * math.sin(a)) for a in [2 * math.pi * k / 6 for k in range(6)]]),
              "M_Dolphin", smooth=True)
        m.add(extrude_outline([(-1.45, s * 0.02), (-1.85, s * 0.42), (-1.72, s * 0.45), (-1.55, s * 0.08)], "XY", 0.04, 0.0), "M_Dolphin", smooth=True)
    m.export(OUT)


def wake():
    """V-shaped wake behind a boat (origin at the stern, trailing to -X); translucent material on the Unreal side."""
    m = Model("wake")
    for s in (1, -1):
        v = [(0, s * 0.8, 0.05), (0, s * 0.2, 0.05), (-22, s * 7.0, 0.05), (-22, s * 9.0, 0.05)]
        m.add((v, [(0, 1, 2, 3)] if s > 0 else [(3, 2, 1, 0)]), "M_Wake", recalc=False)
    m.add(([(0, 0.6, 0.04), (0, -0.6, 0.04), (-14, -1.5, 0.04), (-14, 1.5, 0.04)], [(3, 2, 1, 0)]), "M_Wake", recalc=False)
    m.export(OUT)


for fn in (gull, frigate, dolphin, wake):
    fn()
print("LIFE_DONE")
