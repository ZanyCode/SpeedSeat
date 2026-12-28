"""The driver of the jeep and the pilot of the Cessna: people like those of the village (build_people.py), seated in their vehicle.

    blender -b -P Tools/build_crew.py -- [driver,arms,pilot] [--look]

Watch and band sit on the forearm (left, right). The driver's arms follow the steering wheel (UJeepRig::PoseArms): a right hand (origin in the middle of the rim's tube, X into the dash,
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
import people_rb as RB                # noqa: E402
import people_skin as SK              # noqa: E402
from people_mh import frame, rot      # noqa: E402

rad = math.radians
S = .955                              # the jeep and the cabin are a little small for a man of 1.8 m
MIR = Matrix.Diagonal((1, -1, 1))
WRAP = .006                           # metres of distance a radian of missing grip counts
# jeep (build_jeep.py)
SW, TILT, DY, RIM_R, RIM, HOLD = Vector((.17, .32, .50)), rad(24), .32, .185, .0158, rad(82)


def grasp(r, rim, oblique=(16, 24, 32), shift=(-.016, -.006, .004), depth=(.0125, .0165), ring=50.0, thumb=(85, .010)):
    """best of several ways to lay the rod into the palm"""
    q = min((_grasp(r, rim, o, x, d, 2, ring, thumb) for o in oblique for x in shift for d in depth), key=lambda q: q[0])
    print("GRASP in the palm", q[1:])
    return _grasp(r, rim, *q[1:], 1, ring, thumb)[4]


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


def seated(p, pelvis, lean, bend, feet, look=(0, 2), wide=.38):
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
        r.limb("upperleg01." + s, "lowerleg01." + s, "foot." + s, Vector(feet[s]), (.35, sg * wide, 1))
        r.world("foot." + s, rot(0, -22, sg * 6))


def driver(p):
    r = p.r
    k = 1 / S
    feet, pelvis = {"L": Vector((.390, DY + .135, -.035)) * k, "R": Vector((.390, DY - .135, -.035)) * k}, Vector((-.305, DY, .140)) * k
    for _ in range(6):                                         # his shoulders are those of driver_body: arm and sleeve have one axis
        seated(p, pelvis, -13, 12, feet)
        sh = (r.at("upperarm01.L") + r.at("upperarm01.R")) / 2
        d = Vector((-.3450, DY, .6350)) * k - sh
        pelvis += Vector((d.x, 0, d.z))
    flat = grasp(r, (RIM + .0035) * k, ring=RIM_R * k, thumb=(165, .012, .30))
    ax, up = Vector((math.cos(TILT), 0, -math.sin(TILT))), Vector((math.sin(TILT), 0, math.cos(TILT)))
    out = Vector((0, 1, 0)) * math.sin(HOLD) + up * math.cos(HOLD)
    along = (up - out * up.dot(out)).normalized()
    hm = Matrix((ax, along, out)).transposed()                                               # mirrors: the mesh is a right hand
    grip = SW * k + out * RIM_R * k
    w0 = r.joint("wrist.R")
    sh = r.at("upperarm01.L")
    U, L_ = (r.joint("lowerarm01.L") - r.joint("upperarm01.L")).length, (r.joint("wrist.L") - r.joint("lowerarm01.L")).length
    roll = rad(-18)                                           # nine and three o'clock: the thumb lies over the rim towards the driver, the fingers come round it from behind, each to be seen
    into = Matrix.Rotation(roll, 4, "Y") @ flat
    wr = grip + hm @ (into @ w0)
    d = wr - sh
    n = min(d.length, U + L_ - .002)
    c = (U * U + n * n - L_ * L_) / (2 * U * n)
    pole = Vector((-.55, .75, -.80))
    pole = (pole - d.normalized() * pole.dot(d.normalized())).normalized()
    el = sh + d.normalized() * U * c + pole * U * math.sqrt(max(0, 1 - c * c))
    fa = hm.transposed() @ (wr - el)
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
    fore = sc @ frame(w_ - e_, (0, 0, 1)).transposed().to_4x4() @ Matrix.Translation(-w_)
    p.place = {"Watch": fore, "Band": fore, "Driver": sc, "Hand": sc @ into @ r.m("wrist.R").inverted(), "Forearm": fore,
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


def driver_body(p):
    """the man without his arms: his shoulders lie where the arms begin (UJeepRig), his back at the backrest"""
    r, k = p.r, 1 / S
    feet = {"L": Vector((.390, DY + .135, -.035)) * k, "R": Vector((.390, DY - .135, -.035)) * k}
    pelvis = Vector((-.305, DY, .140)) * k
    for _ in range(6):
        seated(p, pelvis, -13, 8, feet, look=(8, 1), wide=1.0)         # onto the track ahead
        sh = (r.at("upperarm01.L") + r.at("upperarm01.R")) / 2
        d = Vector((-.3450, DY, .6350)) * k - sh
        pelvis += Vector((d.x, 0, d.z))
    for s, sg in (("L", 1), ("R", -1)):                        # the sleeves lie around the arms that the game moves
        p.arm(s, HANDS[0] if s == "L" else (HANDS[0][0], 2 * DY - HANDS[0][1], HANDS[0][2]), (-.30, .50, -1), world=True)
    print("DRIVER pelvis", [round(v * S, 3) for v in pelvis], "shoulder", [round(v * S * 100, 1) for v in r.at("upperarm01.L")], flush=True)
    p.place = {"Driver": Matrix.Scale(S, 4)}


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


def on_arm(av, c, t0):
    """beyond this part (0..1) of the upper arm of an avatar (rest pose)"""
    s = "L" if c[1] > 0 else "R"
    sh, el = np.array(av.J["upperarm01." + s]), np.array(av.J["lowerarm01." + s])
    return (c - sh) @ (el - sh) / ((el - sh) @ (el - sh)) > t0 and abs(c[1]) > abs(sh[1]) - .03 and (abs(c[1]) > .36 or np.linalg.norm(c - sh - (el - sh) * ((c - sh) @ (el - sh) / ((el - sh) @ (el - sh)))) < .14)


RIG = []
def _hands():
    """the left wrist as UJeepRig::PoseArms puts it when the wheel stands straight"""
    ax, up = Vector((math.cos(TILT), 0, -math.sin(TILT))), Vector((math.sin(TILT), 0, math.cos(TILT)))
    out, along = Vector((0, 1, 0)) * math.sin(HOLD) + up * math.cos(HOLD), Vector((0, -1, 0)) * math.cos(HOLD) + up * math.sin(HOLD)
    return tuple(SW + out * RIM_R + ax * -.0755 + along * -.0202 + out * .0106)      # `RIG cm: wrist` of driver(), the same numbers as in UJeepRig::PoseArms


HANDS = [_hands()]
SKIN = (.455, .325, .25)              # like the arms (people_skin.py)


def folds(P):
    """heavy cloth: ridges across the lap, behind the knees and over the boots, shirt that bunches above the belt; they end up in the normal map"""
    import bmesh
    from mathutils import noise
    r = P.rig
    legs = [[r.at(b + "." + s) for b in ("upperleg01", "lowerleg01", "foot")] for s in "LR"]
    low = (legs[0][0].z + legs[1][0].z) / 2
    for ob, kind, _ in P.obs:
        if not (kind == "cloth" or kind == "scan" and not ob.get("head")):
            continue
        old = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        q = bmesh.new()
        q.from_mesh(ob.data)
        bmesh.ops.subdivide_edges(q, edges=[e for e in q.edges if e.calc_length() > .012], cuts=2, use_grid_fill=True)
        q.normal_update()
        move = []
        for v in q.verts:
            c, h = v.co, 0.0
            hip, knee, foot = min(legs, key=lambda l: abs(c.y - (l[0].y + l[1].y) / 2))
            for a, b, f in ((hip, knee, 0), (knee, foot, 1)):
                d = b - a
                t = (c - a).dot(d) / d.length_squared
                away = (c - a - d * t).length
                if -.12 < t < 1.1 and away < .13 and c.z < low + .16:
                    side = d.normalized().cross(Vector((0, 0, 1))).dot(c - a)
                    ph = t * d.length * 62 + side * 26 + 2.4 * noise.noise(c * 8)
                    ridge = (1 - abs(math.sin(ph * .5))) ** 2
                    env = math.exp(-((t - .06) / .20) ** 2) + .8 * math.exp(-((t - .92) / .13) ** 2) + .22 if not f else .8 * math.exp(-((t - .08) / .12) ** 2) + math.exp(-((t - .72) / .12) ** 2) + .18
                    h = .0125 * (ridge - .30) * env * (1 - max(0, (t - .84) / .10) if f and t > .84 else 1)
                    h = h if not f or t < .94 else 0.0
            if h == 0 and low + .10 < c.z < low + .42:                                       # shirt
                u = (c.z - low - .10) / .32
                ph = c.z * 78 + 3.2 * noise.noise(c * 6) + (c.y - DY) * 14
                h = .0070 * ((1 - abs(math.sin(ph * .5))) ** 2 - .30) * (math.exp(-((u - .18) / .22) ** 2) + .15) * min(1, u * 8, (1 - u) * 5)
            move.append(v.normal * h)
        for v, m in zip(q.verts, move):
            v.co += m
        q.to_mesh(ob.data)
        q.free()
        d = ob.modifiers.new("back", "DECIMATE")                                              # as many triangles as before, now where the folds are
        d.ratio = min(1, 1.15 * old / sum(len(p.vertices) - 2 for p in ob.data.polygons))
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
            bpy.ops.object.modifier_apply(modifier="back")
    return []


def strap(P):
    """belt over the left shoulder, on the shirt"""
    ob = next(o for o, k, _ in P.obs if k == "cloth" or k == "scan" and not o.get("head"))
    tree = BVHTree.FromPolygons([tuple(v.co) for v in ob.data.vertices], [list(p.vertices) for p in ob.data.polygons])
    r, k = P.rig, 1 / S
    sh = r.at("upperarm01.L")
    # from the reel on the roll bar (build_jeep.py) in a straight line to the shoulder
    first = Vector((sh.x - .09, sh.y - .035, sh.z + .055))
    reel = Vector((-.683, .550, .958)) * k
    reel.y = -reel.y if sh.y < 0 else reel.y
    pts, nor = [reel.lerp(first, q) for q in (0, .3, .6, .85)], [Vector((.55, 0, 1)).normalized()] * 4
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
    pts = [p + n * .019 for p, n in zip(pts, nor)]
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


def wrist(P, mid, half, prof, n=44):
    """a strap that lies on the measured skin of the left wrist. mid: metres from the joint towards the elbow; prof: (height above the skin,
    -1..1 across) -> points, texture points (along, across), faces and a function giving (skin point, outward direction) at an angle"""
    r = P.rig
    w, e = r.at("wrist.L"), r.at("lowerarm01.L")
    d = (w - e).normalized()
    back = r.m("wrist.L").to_3x3() @ r.hand_frame("L").col[2]
    back = (back - d * d.dot(back)).normalized()                                              # angle 0 = back of the hand
    side = d.cross(back)
    ob = next(o for o, k, _ in P.obs if k == "body" and o.get("part") == "Forearm")
    tree = BVHTree.FromPolygons([tuple(v.co) for v in ob.data.vertices], [list(p.vertices) for p in ob.data.polygons])

    def skin(a, s):
        n_ = back * math.cos(a) + side * math.sin(a)
        c = w - d * s
        h = tree.ray_cast(c + n_ * .07, -n_)
        return (h[0] if h[0] is not None else c + n_ * .026), n_
    R = np.array([[(skin(2 * math.pi * k / n, mid + half * x)[0] - (w - d * (mid + half * x))).length for k in range(n)] for x in (-1, 0, 1)])
    for _ in range(3):                                                                       # leather spans the hollows
        R = np.maximum(R, (np.roll(R, 1, 1) + np.roll(R, -1, 1)) / 2)
    V, T, F = [], [], []
    for k in range(n + 1):
        a = 2 * math.pi * k / n
        n_ = back * math.cos(a) + side * math.sin(a)
        for hgt, x in prof:
            V.append(w - d * (mid + half * x) + n_ * (float(np.interp(x, (-1, 0, 1), R[:, k % n])) + hgt))
            T.append((k / n, .0625 + .0625 * x))
    m = len(prof)
    for k in range(n):
        for i in range(m - 1):
            q = [k * m + i, k * m + i + 1, (k + 1) * m + i + 1, (k + 1) * m + i]
            F.append((q, q))
    return V, T, F, skin, d


def outward(V, T, F, c):
    """faces look away from c"""
    a = Vector(V[F[0][0][1]]) - Vector(V[F[0][0][0]])
    b = Vector(V[F[0][0][2]]) - Vector(V[F[0][0][0]])
    return F if a.cross(b).dot(Vector(V[F[0][0][0]]) - c) > 0 else [(q[::-1], t[::-1]) for q, t in F]


def wristwear(P):
    """left a watch on a leather strap, right a plaited leather band; both cover the joint between the meshes of hand and forearm"""
    res = []
    edge = [(-.0012, -1), (.0009, -1), (.0021, -.93), (.0025, -.80), (.0025, 0), (.0025, .80), (.0021, .93), (.0009, 1), (-.0012, 1)]
    V, T, F, skin, d = wrist(P, .0145, .0115, edge)
    c = P.rig.at("wrist.L") - d * .0145
    res.append((V, T, outward(V, T, F, c), "strap", {"rough": .6, "part": "Watch"}))
    p, n = skin(0, .0145)                                                                    # the case sits on the back of the wrist
    M = Matrix((d, n.cross(d), n)).transposed().to_4x4()
    M.translation = p - n * .0012                                                            # sunk into the strap: no light below it
    steel, dark = (.105, .105, .110), (.022, .023, .026)
    rad_ = lambda prof: [(a, a, z) for a, z in prof]                                         # noqa: E731
    case = PP.lathe(rad_([(.0150, -.0030), (.0172, -.0022), (.0178, .0012), (.0186, .0028), (.0186, .0068), (.0180, .0076)]), 40)
    ring = PP.lathe(rad_([(.0180, .0076), (.0182, .0084), (.0176, .0095), (.0160, .0100), (.0154, .0092)]), 40)
    face = PP.lathe(rad_([(.0156, .0093), (.0100, .0093), (.0001, .0093)]), 40)
    face = (face[0], [(.5 + v.x / .0316, .5 + v.y / .0316) for v in face[0]], face[2])
    for q, tx, o in ((case, "plain", {"paint": steel, "rough": .30}), (ring, "plain", {"paint": dark, "rough": .32}), (face, "dial", {"rough": .16})):
        V, T, F = PP.moved(q, M)
        res.append((V, T, F, tx, dict(o, part="Watch")))
    for s in (1, -1):                                                                        # lugs that hold the strap
        for x in (.0118, -.0118):
            q = PP.tube([(x, s * .0135, .0040), (x, s * .0185, .0036), (x, s * .0208, .0006), (x, s * .0212, -.0034)], [.0021, .0020, .0018, .0014], 8)
            V, T, F = PP.moved(q[:3], M)
            res.append((V, T, F, "plain", {"paint": steel, "rough": .30, "part": "Watch"}))
    q = PP.tube([(.0182, 0, .0045), (.0208, 0, .0045), (.0214, 0, .0045)], [.0026, .0027, .0020], 12)
    V, T, F = PP.moved(q[:3], M)
    res.append((V, T, F, "plain", {"paint": steel, "rough": .30, "part": "Watch"}))
    plait = [(-.0012, -1), (.0010, -1), (.0026, -.86), (.0034, -.55), (.0036, 0), (.0034, .55), (.0026, .86), (.0010, 1), (-.0012, 1)]
    V, T, F, skin, d = wrist(P, .0125, .0095, plait)
    T = [(u * 2.5, v * 2.24) for u, v in T]
    res.append((V, T, outward(V, T, F, c), "plait", {"rough": .66, "part": "Band"}))
    return res


def tuck(P, wr="R"):
    """the hidden end of the hand is narrower than the forearm: it stays under the strap when the wrist bends"""
    r = P.rig
    ob = next(o for o, k, _ in P.obs if k == "body" and o.get("part") == "Hand")
    w, e = r.at("wrist.R"), r.at("lowerarm01.R")
    d = (w - e).normalized()
    for v in ob.data.vertices:
        s = (w - v.co).dot(d)
        if s > -.001:
            c = w - d * s
            v.co = c + (v.co - c) * (1 - .16 * min(1, (s + .001) / .010))
    ob = next(o for o, k, _ in P.obs if k == "body" and o.get("part") == "Forearm")          # and the forearm ends inside the hand
    w, e = r.at("wrist.L"), r.at("lowerarm01.L")
    d = (w - e).normalized()
    for v in ob.data.vertices:
        s = (w - v.co).dot(d)
        if s < .005:
            c = w - d * max(s, -.002)
            v.co = c + (v.co - w + d * s) * (1 - .30 * min(1, (.005 - s) / .006))


def hands(H, P, pairs, px):
    """folds over the joints and framed nails on top of those of the photo, which are lost at the size of a hand on the wheel; dry skin instead of wax"""
    was, P.spec = P.spec, dict(P.spec, photo=False)
    SK.arms(H, P, pairs, px)
    P.spec = was
    px["n"][..., 3] = np.clip(px["n"][..., 3] * 1.16, 0, 1)


class Driver(RB.Person):
    def hems(self, F, T, bone, region, at, own):
        """his arms are other meshes: their skin goes here, before the numbers of the faces are noted, or the colour of skin lands on cuffs and trousers"""
        q = [i for i, (r, b) in enumerate(zip(region, bone)) if r != 3 or not b.startswith(("upperarm", "lowerarm", "wrist", "finger"))]
        F[:], bone[:], region[:] = [F[i] for i in q], [bone[i] for i in q], [region[i] for i in q]
        return set()


class Arms(RB.Person):
    """both arms of an avatar without sleeves, cut into the meshes the game moves: right hand, left forearm, left upper arm"""

    def round(self, ob):
        """not yet: the pieces are cut by the numbers of the points"""

    def __init__(self, name, spec, preview=False):
        props, parts = spec["props"], spec["part"]
        super().__init__(name, dict(spec, props=None, part={"Hand": None}), preview)
        RIG[:] = [self.rig]
        whole = self.obs[0][0]
        R, W = self.bind.pop(whole.name)
        twice = [o for o, _, _ in self.obs]                      # the body comes twice when the head is of the same avatar
        self.spec, self.obs = spec, []
        for pn in ("Hand", "Forearm", "UpperArm"):
            ob = whole.copy()
            ob.data = whole.data.copy()
            ob.name = f"{name}_{pn}"
            bpy.context.collection.objects.link(ob)
            rest = R.copy()
            bm = H.bmesh.new()
            bm.from_mesh(ob.data)
            bm.verts.ensure_lookup_table()
            idx = bm.verts.layers.int.new("rest")
            for v in bm.verts:
                v[idx] = v.index
            H.bmesh.ops.delete(bm, geom=[f for f in bm.faces if not parts[pn](np.mean([rest[v[idx]] for v in f.verts], 0), "body")], context="FACES")
            keep = [v[idx] for v in bm.verts]
            bm.to_mesh(ob.data)
            bm.free()
            self.bind[ob.name] = R[keep], W[keep]
            ob["part"], ob["head"] = pn, False
            if pn == "Hand":                                     # 40 cm from the eye: finer and rounder than the others
                ob.modifiers.new("u", "SUBSURF").levels = 1
                ob.modifiers["u"].uv_smooth = "PRESERVE_BOUNDARIES"
                H.apply(ob)
            elif pn == "Forearm":
                super().round(ob)
            self.obs.append((ob, "body", 8000 if pn == "Hand" else None))
        for o in twice:
            bpy.data.objects.remove(o, do_unlink=True)
        for i, (V, T, F, tx, opt) in enumerate(props(self)):
            t = {"diffuse": os.path.join(H.TEX, tx + "_d.png")}
            if os.path.exists(os.path.join(H.TEX, tx + "_n.png")):
                t["normalmap"] = os.path.join(H.TEX, tx + "_n.png")
            c = opt.get("paint")
            ob = H.mesh_object(f"{name}_prop{i}", V, T, F, H.material(f"prop_{tx}_{opt.get('rough', .8)}", t, False, opt.get("rough", .8), preview), tuple(2 * v for v in c) if c else (1, 1, 1), cols=self.cols)
            ob["part"] = opt.get("part", "Hand")
            self.obs.append((ob, "prop", opt.get("tris", 900)))


CREW = {
    "driver": {"make": Driver, "body": "Male_Adult_11", "head": "Male_Adult_12", "tone": SKIN, "pose": driver_body, "free": True, "armless": True, "bare": PF.SHORT, "dye": ("top", "low"), "cols": ((.40, .33, .20), (.10, .085, .06)),
               "props": lambda P: folds(P) + PP.straw_hat(P, brim=.075, band=(.05, .028, .016), shift=.012) + strap(P), "lods": (3600, 1000, 250), "keep": lambda av, c, m: m != "body" or not on_arm(av, c, .57), "part": {"Driver": None}},
    "arms": {"body": "Sports_Male_04", "make": Arms, "photo": True, "tone": (.50, .355, .272), "pose": driver, "free": True, "bare": ("hand", "forearm", "arm"), "keep": lambda av, c, m: m == "body" and on_arm(av, c, -.05), "props": lambda P: tuck(P) or wristwear(P), "body_tris": 7000, "lods": (1800, 420, 120), "round": lambda ob: ob.get("part") != "UpperArm",
             "density": lambda ob, kind: {"Hand": 2.5, "Forearm": 1.55, "UpperArm": .55, "Watch": 1.9, "Band": 1.9}[ob.get("part")], "detail": hands,
             "part": {"Hand": lambda c, k: k == "body" and c[1] < 0 and (arm_at(RIG[0], c) or 0) > 1.91, "Forearm": lambda c, k: k == "body" and c[1] > 0 and .88 < (arm_at(RIG[0], c) or 0) < 1.99,
                      "UpperArm": lambda c, k: c[1] > 0 and .40 < (arm_at(RIG[0], c) or -1) < 1.12, "Watch": lambda c, k: False, "Band": lambda c, k: False}},
    "pilot": {"body": "Business_Male_06", "head": "Business_Male_05", "tone": PF.MID, "pose": pilot, "free": True, "props": lambda P: PP.headset(P), "lods": (3600, 1000, 220), "part": {"Pilot": None}},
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
        sys.modules["build_people"] = H
        P = CREW[n].get("make", RB.Person)(n, dict({"cols": ((.5,) * 3,) * 2}, **CREW[n], Pose=PF.Pose, prefix="SM_Crew_"), look)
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
        cams = {"arms": [((-.28, DY, .86), (.17, DY + .16, .53), 60), ((-.16, DY, .80), (.17, DY + .14, .52), 50), ((-.20, DY, .84), (.17, DY + .14, .54), 30), ((.55, DY + .35, .7), (.15, DY + .16, .52), 60)],
                "driver": [((1.5, 1.3, .9), (-.05, DY, .35), 40), ((-.6, 1.9, .9), (0, DY, .35), 40), ((.55, .62, .98), (-.15, DY, .80), 50)],
                "pilot": [((1.6, 1.5, .8), (.1, .28, .35), 40), ((.2, 2.0, .6), (.15, .28, .3), 40), ((.75, .65, .9), (-.1, .28, .72), 50)]}[n]
        H.look(P.obs, os.path.join(prev, "crew_" + n), cams)


main()
