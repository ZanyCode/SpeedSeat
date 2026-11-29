"""Small animated-life meshes: seabird (wings as separate part for flapping), frigatebird, dolphin, wake.
Run: blender -b -P Tools/build_life.py   -> Tools/out/life/*.fbx
"""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_eggs import B, blob, tube, export_b  # noqa: E402

OUT = os.path.join(HERE, "out", "life")
os.makedirs(OUT, exist_ok=True)
import build_eggs  # noqa: E402
build_eggs.OUT = OUT


def bird(name, span, body, col_body, col_wing):
    b = B()
    blob(b, (0, 0, 0), body, col_body, 10, 6, 1.8, 0.7, 0.7)
    blob(b, (body * 1.6, 0, 0.05), body * 0.45, col_body, 8, 5)
    b.poly([(body * 2.2, 0.03, 0.02), (body * 2.2, -0.03, 0.02), (body * 2.7, 0, 0.0)], "M_Beak")
    b.poly([(-body * 1.6, 0, 0), (-body * 2.6, body * 0.4, 0), (-body * 2.6, -body * 0.4, 0)], col_body)
    b.poly([(-body * 2.6, -body * 0.4, 0), (-body * 2.6, body * 0.4, 0), (-body * 1.6, 0, 0)], col_body)
    export_b(b, name + "_body")
    w = B()   # one wing (left, +Y); the game mirrors it with scale Y = -1 and flaps it about X
    pts = [(0.25 * body, 0, 0), (0.1 * body, span * 0.25, 0.02), (-0.05 * body, span * 0.5, 0.0)]
    back = [(-0.6 * body, 0, 0), (-0.55 * body, span * 0.25, 0.0), (-0.25 * body, span * 0.5, 0.0)]
    for i in range(2):
        q = [pts[i], pts[i + 1], back[i + 1], back[i]]
        w.poly(q, col_wing)
        w.poly(q[::-1], col_wing)
    export_b(w, name + "_wing")


bird("bird_gull", 1.3, 0.16, "M_GullWhite", "M_GullGrey")
bird("bird_frigate", 2.2, 0.2, "M_Frigate", "M_Frigate")

d = B()
blob(d, (0, 0, 0), 1.1, "M_Dolphin", 14, 8, 1.6, 0.45, 0.45)
blob(d, (1.9, 0, -0.05), 0.35, "M_Dolphin", 8, 5, 1.4, 0.5, 0.4)
d.poly([(0.1, 0, 0.4), (-0.4, 0, 0.4), (-0.6, 0, 0.9)], "M_Dolphin")
d.poly([(-0.6, 0, 0.9), (-0.4, 0, 0.4), (0.1, 0, 0.4)], "M_Dolphin")
for s in (1, -1):
    d.poly([(-1.7, 0, 0), (-2.3, s * 0.5, 0.05), (-2.1, 0, 0)], "M_Dolphin")
    d.poly([(-2.1, 0, 0), (-2.3, s * 0.5, 0.05), (-1.7, 0, 0)], "M_Dolphin")
export_b(d, "dolphin")

wk = B()   # V-shaped wake behind a boat (origin at the stern, trailing to -X)
for s in (1, -1):
    q = [(0, s * 0.8, 0.05), (0, s * 0.2, 0.05), (-22, s * 7.0, 0.05), (-22, s * 9.0, 0.05)]
    wk.poly(q if s > 0 else q[::-1], "M_Wake")
wk.poly([(0, 0.6, 0.04), (0, -0.6, 0.04), (-14, -1.5, 0.04), (-14, 1.5, 0.04)][::-1], "M_Wake")
export_b(wk, "wake")
print("LIFE_DONE")
