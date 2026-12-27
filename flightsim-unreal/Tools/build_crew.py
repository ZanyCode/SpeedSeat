"""The driver of the jeep and the pilot of the Cessna: people like those of the village (build_people.py), seated in their vehicle.

    blender -b -P Tools/build_crew.py -- [driver,arms,pilot] [--look]

The driver's arms follow the steering wheel (UJeepRig::PoseArms): a right hand (origin in the middle of the rim's tube, X into the dash,
Y along the rim, Z away from the hub), a left forearm (origin at the wrist) and a left upper arm (origin at the shoulder), all in one
texture of their own, because they lie right in front of the eye. RIG prints the numbers UJeepRig needs.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_people as H              # noqa: E402
import people_figures as PF           # noqa: E402
import people_props as PP             # noqa: E402
from people_mh import frame, rot      # noqa: E402

rad = math.radians
S = .955                              # the jeep and the cabin are a little small for a man of 1.8 m
MIR = Matrix.Diagonal((1, -1, 1))
# jeep (build_jeep.py)
SW, TILT, DY, RIM_R, RIM, HOLD = Vector((.17, .32, .50)), rad(24), .32, .185, .0158, rad(68)


def grasp(r, rim, oblique=(16, 24, 32), shift=(-.016, -.006, .004), depth=(.0125, .0165), ring=50.0):
    """best of several ways to lay the rod into the palm"""
    q = min((_grasp(r, rim, o, x, d, 2, ring) for o in oblique for x in shift for d in depth), key=lambda q: q[0])
    print("GRASP in the palm", q[1:])
    return _grasp(r, rim, *q[1:], 1, ring)[4]


def _grasp(r, rim, oblique, shift, depth, step, ring):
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
                for q3 in range(10, 60, 6 * step):
                    e = b_ + ry[min(180, q1 + q2 + q3)] @ (J3[3] - J3[2])
                    g = np.concatenate([c1, c2, gaps(b_ + (e - b_) * W3, .0082 * k)])
                    c = np.abs(g[4:]).mean() + .3 * np.abs(g[:4]).mean() + 6 * np.clip(-g - .0015, 0, 1).mean() + 4e-5 * (abs(q1 - 42) * .5 + abs(q2 - 52) + abs(q3 - 32)) / 3
                    if c < best[0]:
                        best = (c, q1, q2, q3)
        total += best[0]
        for j in (1, 2, 3):
            put(f"finger{i}-{j}.{side}", Matrix.Rotation(rad(best[j]), 3, "Y"), Matrix.Identity(3))
            turn[f"finger{i}-{j}.{side}q"] = best[j]
    # the thumb lies on the near side of the rod and along it: its root turns freely, the two other joints only bend
    T_ = [loc(r.joint(f"finger1-{j}.{side}")) for j in (1, 2, 3)] + [loc(r.joint(f"finger1-3.{side}", "tail"))]
    d0 = (T_[1] - T_[0]).normalized()
    hinge = (T_[2] - T_[1]).cross(Vector((0, 1, 0))).normalized() * -1                       # bends towards the palm
    x1, y1 = d0.cross(Vector((0, 1, 0))).normalized(), Vector((0, 1, 0))
    hinge = (T_[2] - T_[1]).normalized().cross(Vector((0, 0, -1))).normalized()
    best = (9,)
    for a in range(-40, 41, 8 * step):
        for b_ in range(-40, 41, 8 * step):
            for t in range(-30, 31, 15):
                R1 = Matrix.Rotation(rad(a), 3, x1) @ Matrix.Rotation(rad(b_), 3, y1) @ Matrix.Rotation(rad(t), 3, d0)
                p1 = T_[0] + R1 @ (T_[1] - T_[0])
                for q2 in range(-5, 46, 10):
                    R2 = R1 @ Matrix.Rotation(rad(q2), 3, hinge)
                    p2 = p1 + R2 @ (T_[2] - T_[1])
                    for q3 in range(-8, 50, 8):
                        R3 = R2 @ Matrix.Rotation(rad(q3), 3, hinge)
                        p3 = p2 + R3 @ (T_[3] - T_[2])
                        A, B_, C_ = (np.array(v) for v in (p1, p2, p3))
                        g = np.concatenate([gaps(A + (B_ - A) * W3, .0135), gaps(B_ + (C_ - B_) * W3, .0108)])
                        al = (p3 - p2).normalized().dot(u - Vector((0, 0, .25)) if ring < 1 else u)
                        c = np.abs(g[2:]).mean() + 6 * np.clip(-g - .001, 0, 1).mean() + .010 * max(0, .86 - al) + 6e-5 * (abs(a) + abs(b_) + abs(t) * 1.5 + abs(q2 - 10) * .4 + abs(q3 - 10) * .4) / 3
                        if c < best[0]:
                            best = (c, R1, q2, q3, a, b_, t, al)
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


def seated(p, pelvis, lean, bend, feet, look=(0, 2)):
    """pelvis = middle between the hip joints; feet = ankles, both in the axes of the vehicle and already divided by S"""
    r = p.r
    r.set("root", rot(0, lean, 0))
    r.move = Vector(pelvis) - (r.joint("upperleg01.L") + r.joint("upperleg01.R")) / 2
    r.mats = {}
    now = (r.at("upperleg01.L") + r.at("upperleg01.R")) / 2
    r.move += Vector(pelvis) - now
    r.mats = {}
    p.spine(bend)
    p.head(*look)
    for s, sg in (("L", 1), ("R", -1)):
        r.limb("upperleg01." + s, "lowerleg01." + s, "foot." + s, Vector(feet[s]), (.35, sg * .38, 1))
        r.world("foot." + s, rot(0, -22, sg * 6))


def driver(p):
    r = p.r
    k = 1 / S
    seated(p, Vector((-.235, DY, .150)) * k, -13, 12, {"L": Vector((.335, DY + .125, -.035)) * k, "R": Vector((.335, DY - .125, -.035)) * k})
    flat = grasp(r, RIM * k, ring=RIM_R * k)
    ax, up = Vector((math.cos(TILT), 0, -math.sin(TILT))), Vector((math.sin(TILT), 0, math.cos(TILT)))
    out = Vector((0, 1, 0)) * math.sin(HOLD) + up * math.cos(HOLD)
    along = (up - out * up.dot(out)).normalized()
    hm = Matrix((ax, along, out)).transposed()                                               # mirrors: the mesh is a right hand
    grip = SW * k + out * RIM_R * k
    w0 = r.joint("wrist.R")
    sh = r.at("upperarm01.L")
    U, L_ = (r.joint("lowerarm01.L") - r.joint("upperarm01.L")).length, (r.joint("wrist.L") - r.joint("lowerarm01.L")).length
    roll = 0.0
    for _ in range(12):                                                                      # the hand turns around the rim until the forearm runs on straight
        into = Matrix.Rotation(roll, 4, "Y") @ flat
        wr = grip + hm @ (into @ w0)
        d = wr - sh
        n = min(d.length, U + L_ - .002)
        c = (U * U + n * n - L_ * L_) / (2 * U * n)
        pole = Vector((-.55, .75, -.80))
        pole = (pole - d.normalized() * pole.dot(d.normalized())).normalized()
        el = sh + d.normalized() * U * c + pole * U * math.sqrt(max(0, 1 - c * c))
        fa = hm.transposed() @ (wr - el)
        roll += .5 * (max(rad(-40), min(rad(55), -math.atan2(fa.z, fa.x) * .8)) - roll)
    mv = Matrix.Translation((0, 2 * DY * k, 0)) @ MIR.to_4x4()                               # the left half -> the right half of the man
    for s in "LR":
        t = wr if s == "L" else mv @ wr
        q = pole if s == "L" else MIR @ pole
        r.limb("upperarm01." + s, "lowerarm01." + s, "wrist." + s, t, q)
        want = hm @ into.to_3x3()                                                            # rest right -> world left; mirrored on one side
        want = want @ MIR if s == "L" else MIR @ want
        r.set("lowerarm02." + s, Matrix.Identity(3))
        P = r.m("wrist." + s).to_3x3() if "wrist." + s not in r.turn else r.m("lowerarm02." + s).to_3x3()
        ax_ = (r.joint("wrist." + s) - r.joint("lowerarm01." + s)).normalized()
        a = (P.inverted() @ want).to_quaternion()
        tw = 2 * math.atan2(Vector((a.x, a.y, a.z)).dot(ax_), a.w)
        tw = (tw + math.pi) % (2 * math.pi) - math.pi
        r.set("lowerarm02." + s, Matrix.Rotation(tw * .6, 3, ax_))
        r.world("wrist." + s, want)
    wi = into @ w0 * S
    print("RIG cm: wrist", [round(v * 100, 2) for v in wi], "shoulder", [round(v * 100 * S, 2) for v in (sh.x, -sh.y, sh.z)], "upper arm", round(U * S * 100, 2), "forearm", round(L_ * S * 100, 2),
          "reach", round(d.length / (U + L_), 3), "roll", round(math.degrees(roll)), "forearm in the hand's axes", [round(v, 2) for v in fa.normalized()], "eyes", [round(v * S, 3) for v in r.at("head")], flush=True)
    sc = Matrix.Scale(S, 4)
    e_, w_ = r.at("lowerarm01.L"), r.at("wrist.L")
    # what the game expects: X along the bone, Z up as far as possible
    p.place = {"Driver": sc, "Hand": sc @ into @ r.m("wrist.R").inverted(), "Forearm": sc @ frame(w_ - e_, (0, 0, 1)).transposed().to_4x4() @ Matrix.Translation(-w_),
               "UpperArm": sc @ frame(e_ - sh, (0, 0, 1)).transposed().to_4x4() @ Matrix.Translation(-sh)}


def pilot(p):
    """hands on the horns of the yoke (build_cockpit.py), feet on the pedals"""
    r, k, Y = p.r, 1 / S, .281
    seated(p, Vector((-.135, Y, .090)) * k, -10, 8, {"L": Vector((.68, Y + .085, -.29)) * k, "R": Vector((.68, Y - .085, -.29)) * k}, (0, 1))
    flat = grasp(r, .018 * k, (10,))
    for s, sg in (("L", 1), ("R", -1)):
        # the horns stand upright: along the rod = up, the back of the hand outwards
        hm = Matrix((Vector((1, 0, 0)), Vector((0, -.05, 1)).normalized(), Vector((0, 1, .05)).normalized())).transposed()
        hm = Matrix.Rotation(rad(-22), 3, "Z") @ hm
        grip = Vector((.475, .155, .135))
        into = flat
        want = hm @ into.to_3x3()
        at = lambda v: Vector((v[0], Y + sg * v[1], v[2])) * k                               # noqa: E731, B023
        t = at(grip + hm @ (into @ r.joint("wrist.R")) * S)
        r.limb("upperarm01." + s, "lowerarm01." + s, "wrist." + s, t, (-.4, sg * .55, -1))
        want = want @ MIR if s == "L" else MIR @ want
        r.set("wrist." + s, Matrix.Identity(3))
        r.set("lowerarm02." + s, Matrix.Identity(3))
        ax_ = (r.joint("wrist." + s) - r.joint("lowerarm01." + s)).normalized()
        a = (r.m("wrist." + s).to_3x3().inverted() @ want).to_quaternion()
        tw = 2 * math.atan2(Vector((a.x, a.y, a.z)).dot(ax_), a.w)
        tw = (tw + math.pi) % (2 * math.pi) - math.pi
        r.set("lowerarm02." + s, Matrix.Rotation(tw * .6, 3, ax_))
        r.world("wrist." + s, want)
    print("PILOT head", [round(v * S, 3) for v in r.at("head")])
    p.place = {"Pilot": Matrix.Scale(S, 4)}


# ---------------------------------------------------------------- what belongs to which mesh (rest pose)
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


RIG = []


def strap(P):
    """belt over the left shoulder, on the shirt"""
    ob = next(o for o, k, _ in P.obs if k == "cloth")
    tree = BVHTree.FromPolygons([tuple(v.co) for v in ob.data.vertices], [list(p.vertices) for p in ob.data.polygons])
    r, k = P.rig, 1 / S
    sh = r.at("upperarm01.L")
    pts, nor = [Vector((-.42 * k, sh.y + .02, sh.z + .06))], [Vector((.1, 0, 1))]
    for x in (-.09, -.06, -.03, 0, .03, .055):                 # over the top of the shoulder
        h = tree.ray_cast(Vector((sh.x + x, sh.y - .035 - .15 * max(0, x), sh.z + .4)), Vector((0, 0, -1)))
        if h[0] is not None:
            pts.append(h[0])
            nor.append(h[1])
    for i in range(18):
        t = i / 17
        q = Vector((sh.x + .5, sh.y - .055 - .30 * t, sh.z + .035 - .40 * t ** 1.1))
        h = tree.ray_cast(q, Vector((-1, 0, 0)))
        if h[0] is not None:
            pts.append(h[0])
            nor.append(h[1])
    for _ in range(3):                                         # tight, it does not follow every dent
        pts = pts[:1] + [(a + b * 2 + c) / 4 for a, b, c in zip(pts, pts[1:], pts[2:])] + pts[-1:]
        nor = nor[:1] + [(a + b * 2 + c).normalized() for a, b, c in zip(nor, nor[1:], nor[2:])] + nor[-1:]
    pts = [p + n * .013 for p, n in zip(pts, nor)]
    V, T, F = [], [], []
    s = 0
    for i, q in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = d.cross(nor[i]).normalized() * .024
        s += (q - pts[i - 1]).length if i else 0
        for w in (-1, 1):
            V.append(q + side * w)
            T.append((w * .06 + .5, s * 2.5))
    for i in range(len(pts) - 1):
        q = [2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2]
        F += [(q, q)]
    return [(np.array(V), np.array(T), F, "plain", {"paint": (.035, .036, .040), "rough": .6})]


def band(P):
    """leather band around the wrist, over the joint between hand and forearm"""
    r = P.rig
    w, e = r.at("wrist.L"), r.at("lowerarm01.L")
    d = (w - e).normalized()
    hand = r.m("wrist.L").to_3x3() @ r.hand_frame("L")
    wide = (hand.col[1] - d * d.dot(hand.col[1])).normalized()
    M = Matrix((wide, d.cross(wide), d)).transposed().to_4x4()
    M.translation = w - d * .006
    ring = PP.lathe([(.0270, .0200, -.021), (.0312, .0240, -.0200), (.0318, .0246, 0), (.0312, .0240, .0200), (.0270, .0200, .021)], 28, 3, 8)
    V, T, F, tx, opt = PP.moved(ring, M) if len(ring) == 5 else (*PP.moved(ring, M), "plain", {})
    return [(V, T, F, "plain", {"paint": (.075, .036, .016), "rough": .55, "part": "Forearm"})]


MAN = [(PF.A_M, .72), (PF.C_M, .28), PF.um(muscle="max", k=.3), PF.um(k=.7), ("head-square", .4), ("chin-width-incr", .3)] + PF.WARM
POLO = ("namuhekam*", {"tex": "plain", "tint": "top"})
CREW = {
    "driver": {"body": MAN, "skin": PF.MID_M, "pose": driver, "free": True, "cols": ((.40, .33, .20), (.10, .085, .06)), "wear": [POLO, ("cortu_cargo*", {"tex": "cargo", "tint": "low"}), ("shoes01", {})],
               "head": [PF.EYE, PF.BROW, PF.LASH], "props": lambda P: PP.straw_hat(P, brim=.075, band=(.05, .028, .016)) + strap(P), "lods": (3000, 1000, 250),
               "part": {"Driver": lambda c, k: (arm_at(RIG[0], c) or 0) < (.22 if k == "cloth" else .1) and (k != "body" or c[2] > RIG[0].joint("upperarm01.L").z - .14)}},
    "arms": {"body": MAN, "skin": PF.MID_M, "pose": driver, "free": True, "cols": ((.40, .33, .20), (.10, .085, .06)), "wear": [POLO], "head": [], "props": band, "body_tris": 5200, "lods": (1300, 420, 120),
             "part": {"Hand": lambda c, k: k == "body" and c[1] < 0 and (arm_at(RIG[0], c) or 0) > 1.91, "Forearm": lambda c, k: k == "body" and c[1] > 0 and .88 < (arm_at(RIG[0], c) or 0) < 1.99,
                      "UpperArm": lambda c, k: c[1] > 0 and -.02 < (arm_at(RIG[0], c) or -1) < (1.12 if k == "body" else 1.5)}},
    "pilot": {"body": [(PF.C_M, .6), (PF.A_M, .4), PF.um(k=.8), PF.um(weight="max", k=.2), ("head-oval", .4)] + PF.WARM, "skin": "middleage_caucasian_male", "skin_mul": (.80, .68, .60), "pose": pilot, "free": True, "cols": ((.60, .62, .65), (.035, .04, .06)),
              "wear": [("male_casualsuit01", {"tex": "suit01", "tint": PF.SUIT01}), ("shoes04", {})], "head": [PF.EYE, PF.BROW, PF.LASH], "props": lambda P: PP.cap(P, (.02, .035, .085)) + PP.headset(P), "lods": (2600, 900, 220),
              "part": {"Pilot": lambda c, k: k != "body" or c[2] > RIG[0].joint("upperarm01.L").z - .14 or (arm_at(RIG[0], c) or 0) > 1.4}},
}


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = [n for q in a if not q.startswith("--") for n in q.split(",")] or list(CREW)
    look = "--look" in a
    prev = os.path.join(os.path.dirname(H.HERE), "Saved", "Overhaul", "people", "prev")
    H.OUT = os.path.join(H.HERE, "out", "crew")
    os.makedirs(H.OUT, exist_ok=True)
    real = H.MH.Rig.__init__

    def init(self, V):                                                                       # `part` asks for the joints while the figure is being built
        real(self, V)
        RIG[:] = [self]
    H.MH.Rig.__init__ = init
    for n in names:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for b in (bpy.data.images, bpy.data.meshes, bpy.data.materials):
            for x in list(b):
                b.remove(x)
        P = H.Person(n, dict(CREW[n], Pose=PF.Pose, prefix="SM_Crew_"), look)
        if not look:
            H.make(P, 20 + list(CREW).index(n))
            continue
        for o, _, _ in P.obs:
            o.data.transform(P.pose.place[o.get("part")] if n == "arms" and o.get("part") == "Hand" else Matrix.Scale(S, 4))
            if n == "arms" and o.get("part") == "Hand":
                hm = Matrix((Vector((math.cos(TILT), 0, -math.sin(TILT))), Vector((0, 1, 0)), Vector((0, 0, 1))))          # noqa: F841
                up = Vector((math.sin(TILT), 0, math.cos(TILT)))
                out = Vector((0, 1, 0)) * math.sin(HOLD) + up * math.cos(HOLD)
                m = Matrix((Vector((math.cos(TILT), 0, -math.sin(TILT))), (up - out * up.dot(out)).normalized(), out)).transposed().to_4x4()
                m.translation = SW + out * RIM_R
                o.data.transform(m)
                o.data.flip_normals()
        rim = PP.tube([SW + RIM_R * (Vector((0, 1, 0)) * math.sin(q) + Vector((math.sin(TILT), 0, math.cos(TILT))) * math.cos(q)) for q in np.linspace(0, 2 * math.pi, 49)], RIM, 14)
        if n != "pilot":
            H.mesh_object("rim", np.array([tuple(v) for v in rim[0]]), np.array([tuple(v) for v in rim[1]]), rim[2], H.material("rim", {"diffuse": os.path.join(H.TEX, "plain_d.png")}, preview=True), (.08, .08, .08))
        cams = {"arms": [((-.16, DY, .80), (.17, DY + .14, .52), 50), ((-.05, DY + .30, .70), (.17, DY + .17, .55), 60), ((.55, DY + .35, .7), (.15, DY + .16, .52), 60)],
                "driver": [((1.5, 1.3, .9), (-.05, DY, .35), 40), ((-.6, 1.9, .9), (0, DY, .35), 40), ((.55, .62, .98), (-.15, DY, .80), 50)],
                "pilot": [((1.6, 1.5, .8), (.1, .28, .35), 40), ((.2, 2.0, .6), (.15, .28, .3), 40), ((.75, .65, .9), (-.1, .28, .72), 50)]}[n]
        H.look(P.obs, os.path.join(prev, "crew_" + n), cams)


main()
