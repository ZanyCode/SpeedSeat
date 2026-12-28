"""Closes a MakeHuman (CC0) hand round a rod. Used by build_eurofighter_pilot.py; the jeep's driver has other figures (build_crew.py)."""
import math
import os
import sys

import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_people as H              # noqa: E402
import people_figures as PF           # noqa: E402

rad = math.radians
MIR = Matrix.Diagonal((1, -1, 1))
WRAP = .006                           # metres of distance a radian of missing grip counts
RIG = []                              # skeleton of the figure that is being built
MAN = [(PF.A_M, .72), (PF.C_M, .28), PF.um(muscle="max", k=.3), PF.um(k=.7), ("head-square", .4), ("chin-width-incr", .3)] + [("mouth-corner-puller", .55)]
ARMS = {"body": MAN, "skin": PF.MID_M, "free": True, "cols": ((.40, .33, .20), (.10, .085, .06)), "head": [], "body_tris": 7000}
_init = H.MH.Rig.__init__


def _keep(self, V):
    _init(self, V)
    RIG[:] = [self]


H.MH.Rig.__init__ = _keep


def _grasp(r, rim, oblique, shift, depth, step, ring, thumb):
    """closes the right hand around a rod of radius `rim`; returns the matrix rest pose -> rod in the origin (X = fingers, Y = along the
    rod towards the thumb, Z = back of the hand), the left hand mirrors it"""
    side = "R"
    kn = {i: r.joint(f"finger{i}-1.{side}") for i in range(1, 6)}
    B = r.hand_frame(side)
    Bi = B.transposed()
    mid = (kn[2] + kn[3] + kn[4] + kn[5]) / 4
    loc = lambda p: Bi @ (p - mid)                                                           # noqa: E731
    ob = rad(oblique)
    axis = Vector((shift, 0, -(rim + depth)))
    total = 0.0
    u = Vector((math.sin(ob), math.cos(ob), 0))

    turn = {}

    def put(b, R3, P3):
        q = P3.inverted() @ R3 @ P3
        turn[b] = (B @ q @ Bi)
    O, U3 = np.array(axis), np.array(u)

    def gaps(p, r_):
        w = p - O
        n = np.array((U3[1], -U3[0], 0))                       # the rim is a circle, its middle lies below the palm
        return np.hypot(np.hypot(w @ U3, w[:, 2] + ring) - ring, w @ n) - rim - r_
    X3 = np.array((U3[1], -U3[0], 0))
    W3 = np.array([.35, .6, .85, 1.0])[:, None]
    ry = [np.array(Matrix.Rotation(rad(q), 3, "Y")) for q in range(181)]
    for i in (2, 3, 4, 5):
        J3 = [np.array(loc(r.joint(f"finger{i}-{j}.{side}"))) for j in (1, 2, 3)] + [np.array(loc(r.joint(f"finger{i}-3.{side}", "tail")))]
        k = .88 if i == 5 else 1
        best = (9,)
        for q1 in range(18, 81, 3 * step):
            a = J3[0] + ry[q1] @ (J3[1] - J3[0])
            c1 = gaps(J3[0] + (a - J3[0]) * W3, .0112 * k)
            for q2 in range(12, 96, 5 * step):
                b_ = a + ry[min(180, q1 + q2)] @ (J3[2] - J3[1])
                c2 = gaps(a + (b_ - a) * W3, .0094 * k)
                for q3 in range(10, 76, 6 * step):
                    e = b_ + ry[min(180, q1 + q2 + q3)] @ (J3[3] - J3[2])
                    g = np.concatenate([c1, c2, gaps(b_ + (e - b_) * W3, .0082 * k)])
                    # how far the tip has come round the rod: 0 = under the palm, 90 = on the far side, 180 = below; a stretched finger beside the rod is no grip
                    w = e - O
                    far = math.atan2(w @ X3, w[2] + ring - math.sqrt(max(0, ring * ring - (w @ U3) ** 2)))
                    far += 2 * math.pi if far < -.6 else 0
                    c = np.abs(g[4:]).mean() + .3 * np.abs(g[:4]).mean() + 6 * np.clip(-g - .0015, 0, 1).mean() + 1.2e-4 * (abs(q1 - 48) * .6 + abs(q2 - 60) + abs(q3 - 40)) / 3 + WRAP * max(0, rad(178) - far)
                    if c < best[0]:
                        best = (c, q1, q2, q3, round(math.degrees(far)))
        total += best[0]
        for j in (1, 2, 3):
            put(f"finger{i}-{j}.{side}", Matrix.Rotation(rad(best[j]), 3, "Y"), Matrix.Identity(3))
            turn[f"finger{i}-{j}.{side}q"] = best[j] if j < 3 else (best[3], best[4])
    # the thumb lies on the near side of the rod and along it: its root turns freely, the two other joints only bend
    T_ = [loc(r.joint(f"finger1-{j}.{side}")) for j in (1, 2, 3)] + [loc(r.joint(f"finger1-3.{side}", "tail"))]
    d0 = (T_[1] - T_[0]).normalized()
    hinge = (T_[2] - T_[1]).cross(Vector((0, 1, 0))).normalized() * -1                       # bends towards the palm
    x1, y1 = d0.cross(Vector((0, 1, 0))).normalized(), Vector((0, 1, 0))
    hinge = (T_[2] - T_[1]).normalized().cross(Vector((0, 0, -1))).normalized()
    best = (9,)
    side_ = Vector((u.y, -u.x, 0))
    for a in range(-56, 57, 8 * step):
        for b_ in range(-56, 57, 8 * step):
            for t in range(-30, 31, 15):
                R1 = Matrix.Rotation(rad(a), 3, x1) @ Matrix.Rotation(rad(b_), 3, y1) @ Matrix.Rotation(rad(t), 3, d0)
                p1 = T_[0] + R1 @ (T_[1] - T_[0])
                for q2 in range(-5, 56, 10):
                    R2 = R1 @ Matrix.Rotation(rad(q2), 3, hinge)
                    p2 = p1 + R2 @ (T_[2] - T_[1])
                    for q3 in range(-8, 66, 8):
                        R3 = R2 @ Matrix.Rotation(rad(q3), 3, hinge)
                        p3 = p2 + R3 @ (T_[3] - T_[2])
                        A, B_, C_ = (np.array(v) for v in (p1, p2, p3))
                        g = np.concatenate([gaps(A + (B_ - A) * W3, .0135), gaps(B_ + (C_ - B_) * W3, .0108)])
                        # seen along the rod: 0 = under the palm, 90 = on the side of the driver, where a thumb lies
                        an = []
                        for q in (p2, p3):
                            w = q - Vector(O)
                            an.append(math.atan2(-w.dot(side_), w.z + ring - math.sqrt(ring * ring - w.dot(u) ** 2)))      # the rim curves away
                        s_ = min(.9, max(-.9, ((p3 + p2) / 2 - Vector(O)).dot(u) / ring))
                        al = (p3 - p2).normalized().dot(u * math.sqrt(1 - s_ * s_) - Vector((0, 0, s_)))
                        c = 2.2 * np.abs(g[3:]).mean() + 6 * np.clip(-g - .001, 0, 1).mean() + .012 * max(0, (thumb[2] if len(thumb) > 2 else .80) - al) + thumb[1] * (max(0, rad(thumb[0] - 20) - an[0]) + abs(rad(thumb[0]) - an[1])) + 6e-5 * (abs(a) + abs(b_) + abs(t) * 1.5 + abs(q2 - 10) * .4 + abs(q3 - 10) * .4) / 3
                        if c < best[0]:
                            best = (c, R1, q2, q3, a, b_, t, al, math.degrees(an[1]))
    total += 2 * best[0]
    if step > 1:
        return total, oblique, shift, depth
    put(f"finger1-1.{side}", best[1], Matrix.Identity(3))
    put(f"finger1-2.{side}", Matrix.Rotation(rad(best[2]), 3, hinge), Matrix.Identity(3))
    put(f"finger1-3.{side}", Matrix.Rotation(rad(best[3]), 3, hinge), Matrix.Identity(3))
    print("THUMB", [round(v, 4) if not isinstance(v, Matrix) else "" for v in best])
    print("GRASP", {k[6:9]: v for k, v in turn.items() if k.endswith("q")})
    for b, R in turn.items():
        if not b.endswith("q"):
            r.set(b, R)
            r.set(b[:-1] + "L", MIR @ R @ MIR)
    return total, oblique, shift, depth, Matrix.Rotation(ob, 4, "Z") @ Matrix.Translation(-axis) @ Bi.to_4x4() @ Matrix.Translation(-mid)


def arm_at(P, c):
    """0 at the shoulder, 1 at the elbow, 2 at the wrist; None away from the arm"""
    sh, el, wr = (P.joint(b + ".L") for b in ("upperarm01", "lowerarm01", "wrist"))
    q = Vector((c[0], abs(c[1]), c[2]))
    t = (q - sh).dot(el - sh) / (el - sh).length_squared
    if t > 1:
        t = 1 + max(0.0, (q - el).dot(wr - el) / (wr - el).length_squared)
        a = el.lerp(wr, t - 1)
    else:
        a = sh.lerp(el, t)
    return t if (q - a).length < .10 + (.12 if t > 1.9 else 0) else None
