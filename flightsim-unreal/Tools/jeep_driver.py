"""The jeep's driver (used by build_jeep.py): the MakeHuman base mesh (CC0, see build_people.py), seated, dressed, his hands closed around the rim.

One figure is posed once; what the game moves is cut from it: the hand, the forearm and the upper arm are their own meshes with the
origin in the joint (UJeepRig::PoseArms), so that at rest they continue the body exactly.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

import build_people as H

TARGETS = [("african-male-young", 1.0), ("universal-male-young-maxmuscle-averageweight", .25)]
SCALE = 0.94
rad = math.radians


def frame(x, z):
    """matrix with the columns X, Y, Z: X exact, Z as near as possible"""
    x = Vector(x).normalized()
    z = (Vector(z) - x * x.dot(Vector(z))).normalized()
    return Matrix((x, z.cross(x), z)).transposed()


class Figure:
    def __init__(self):
        d = H.data()
        self.d = d
        self.V = H.shape(TARGETS) * SCALE
        self.names = d["names"]
        self.turn = {}                    # bone -> rotation (world axes) on top of its parent
        self.mats = {}

    def joint(self, bone, end="head"):
        return Vector(self.V[self.d["joints"][self.d["bones"][bone][end]]].mean(0))

    def m(self, b):
        if b not in self.mats:
            p = self.d["bones"][b]["parent"]
            P = self.m(p) if p else Matrix.Identity(4)
            r = self.turn.get(b)
            if r is not None:
                h = self.joint(b)
                P = P @ Matrix.Translation(h) @ r.to_4x4() @ Matrix.Translation(-h)
            self.mats[b] = P
        return self.mats[b]

    def at(self, bone, end="head"):
        """the joint in the pose"""
        return self.m(bone if end == "tail" else self.d["bones"][bone]["parent"] or bone) @ self.joint(bone, end)

    def set(self, bone, r):
        self.turn[bone] = r
        self.mats = {}

    def aim(self, bone, tip, to, twist=None):
        """turns the bone so that the joint `tip` lies in the direction `to` (world), twist: (rest direction, wanted direction)"""
        self.set(bone, Matrix.Identity(3))
        P = self.m(bone).to_3x3()
        a = P @ (self.joint(tip) - self.joint(bone))
        if twist:
            q = frame(to, twist[1]) @ frame(a, P @ Vector(twist[0])).transposed()
        else:
            q = a.rotation_difference(Vector(to)).to_matrix()
        self.set(bone, P.inverted() @ q @ P)

    def pull(self, sel):
        """faces that sel(group, centre in rest) accepts, as a mesh with weights"""
        b = bmesh.new()
        l = b.verts.layers.deform.verify()
        ix = b.verts.layers.int.new("ix")
        vm = {}
        W = self.d["W"]
        for g, f in self.d["F"]:
            if not sel(g, self.V[f].mean(0)):
                continue
            for i in f:
                if i not in vm:
                    v = vm[i] = b.verts.new(self.V[i])
                    v[ix] = i
                    for j in np.nonzero(W[i] > .004)[0]:
                        v[l][int(j)] = float(W[i][j])
            try:
                b.faces.new([vm[i] for i in f])
            except ValueError:
                pass
        b.normal_update()
        return b

    def pose(self, b, fixed=None):
        """fixed: matrix for all points (a rigid piece)"""
        l = b.verts.layers.deform.verify()
        M = [np.array(self.m(n)) for n in self.names]
        for v in b.verts:
            if fixed is not None:
                v.co = fixed @ v.co
                continue
            w = v[l].items()
            s = sum(x for _, x in w)
            q = sum(M[j] * x for j, x in w) / s
            v.co = Vector((q @ np.array((*v.co, 1)))[:3])
        b.normal_update()


def wrinkle(co, folds, broad=.0025):
    """how far cloth stands out here: soft waves everywhere, creases where it bends (centre, radius, across, wave length, depth)"""
    o = broad * noise.noise(co * 17) + broad * .6 * noise.noise(co * 41 + Vector((3, 1, 7)))
    for c, r_, d, wave, depth in folds:
        q = co - Vector(c)
        f = 1 - q.length / r_
        if f > 0:
            f = f * f * (3 - 2 * f)
            s = q.dot(Vector(d).normalized()) / wave + 1.1 * noise.noise(co * 14) + .5 * noise.noise(co * 33)
            o += depth * f * (1 - 2 * abs(math.sin(s * math.pi)) ** .7) * (.6 + .8 * abs(noise.noise(co * 11 + Vector((9, 2, 4)))))
    return o


def build(G):
    """returns (driver, hand, forearm, upper arm) and prints the numbers UJeepRig needs"""
    Part, MATS, Look, noiseT = G["Part"], G["MATS"], G["Look"], noise
    SW, TILT, DY, sstep = G["SW"], G["TILT"], G["DY"], G["sstep"]
    SKIN = Look("M_JeepSkin", (.150, .070, .038), .50, dust=0)
    SHIRT, TROUSERS, BOOT, HAT, WEB = (G[k] for k in ("SHIRT", "TROUSERS", "BOOT", "HAT", "WEB"))
    GLOVE = Look("M_JeepParts", (.300, .165, .070), .62, dust=.2)
    HAIR = Look("M_JeepFabric", (.008, .007, .006), .95, dust=0)

    def to_part(part, b, look, tris=0, sub=0, folds=None, broad=.0025, solid=0.0, colour=None, smooth=0, back=None):
        """subdivide, wrinkle, thin out, paint; colour(co, normal) -> factor or colour per corner"""
        me = bpy.data.meshes.new(part.name)
        b.to_mesh(me)
        b.free()
        ob = bpy.data.objects.new(part.name, me)
        bpy.context.collection.objects.link(ob)
        if sub:
            ob.modifiers.new("u", "SUBSURF").levels = sub
        if smooth:
            s = ob.modifiers.new("s", "SMOOTH")
            s.factor, s.iterations = .5, smooth
        if ob.modifiers:
            Part._apply(ob)
        me = ob.data
        if folds is not None:
            no = [v.normal.copy() for v in me.vertices]
            for v, n in zip(me.vertices, no):
                v.co += n * wrinkle(v.co, folds, broad)
        n = sum(len(p.vertices) - 2 for p in me.polygons)
        if tris and n > tris:
            ob.modifiers.new("d", "DECIMATE").ratio = tris / n
        if ob.modifiers:
            Part._apply(ob)
        me = ob.data
        if solid:                                                                           # open edges get a hem that is turned in
            q = bmesh.new()
            q.from_mesh(me)
            q.normal_update()
            inner = {}
            for e in [e for e in q.edges if len(e.link_faces) == 1]:
                lp = e.link_loops[0]
                v0, v1 = lp.vert, lp.link_loop_next.vert
                for v in (v0, v1):
                    if v not in inner:
                        inner[v] = q.verts.new(v.co - v.normal * solid)
                q.faces.new((v1, v0, inner[v0], inner[v1]))
            q.to_mesh(me)
            q.free()
        if back is not None:
            me.transform(back)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=rad(75))
        Part._paint(me, look, None)
        if colour:
            col, sf = me.color_attributes["Col"], me.uv_layers["Surface"]
            for lp in me.loops:
                v = me.vertices[lp.vertex_index]
                k = colour(v.co, v.normal)
                if k:
                    a = col.data[lp.index].color[3]
                    col.data[lp.index].color = (*k[:3], a)
                    if len(k) > 3:
                        sf.data[lp.index].uv = (k[3], 0)
        part.obs.append(ob)
        return ob

    f = Figure()
    J = f.joint
    sh, el, wr = J("upperarm01.L"), J("lowerarm01.L"), J("wrist.L")
    neck = J("neck01")
    ankle = J("foot.L").z
    hip = J("upperleg01.L")
    waist = hip.z + .085 * SCALE

    def arm(p):
        q = Vector((p[0], abs(p[1]), p[2]))
        a = el - sh
        t = (q - sh).dot(a) / a.length_squared
        if t > 1:
            c = wr - el
            t = 1 + max(0.0, (q - el).dot(c) / c.length_squared)
        return t

    def on_arm(p):
        q = Vector((p[0], abs(p[1]), p[2]))
        best = 9
        for a, c in ((sh, el), (el, wr)):
            u = max(0, min(1.35, (q - a).dot(c - a) / (c - a).length_squared))
            best = min(best, (q - a.lerp(c, u)).length)
        return arm(p) > .0 and best < .075 + (.10 if arm(p) > 1.95 else 0) and abs(p[1]) > abs(sh.y) - .02
    # ---- seat him: pelvis back against the seat, legs bent to the pedals
    lean = Matrix.Rotation(rad(-13), 3, "Y")                                                # the back leans against the seat
    f.set("root", lean)
    pelvis = Vector((-.235, DY, .150))                                                      # middle between the hip joints
    move = Matrix.Translation(pelvis - (f.at("upperleg01.L") + f.at("upperleg01.R")) / 2)
    f.set("spine03", Matrix.Rotation(rad(5), 3, "Y"))
    f.set("spine01", Matrix.Rotation(rad(6), 3, "Y"))
    f.set("neck02", Matrix.Rotation(rad(4), 3, "Y"))
    f.set("head", Matrix.Rotation(rad(-1), 3, "Y"))
    at = lambda b_, e="head": move @ f.at(b_, e)                                             # noqa: E731
    for s, S in ((1, "L"), (-1, "R")):
        h, foot = at(f"upperleg01.{S}"), Vector((.335, DY + s * .125, -.035))
        a, c = (J("lowerleg01.L") - J("upperleg01.L")).length, (J("foot.L") - J("lowerleg01.L")).length
        d = foot - h
        L = min(d.length, a + c - .002)
        k = (a * a + L * L - c * c) / (2 * a * L)
        pole = Vector((.3, s * .42, 1))
        pole = (pole - d.normalized() * pole.dot(d.normalized())).normalized()
        knee = h + d.normalized() * a * k + pole * a * math.sqrt(max(0, 1 - k * k))
        f.aim(f"upperleg01.{S}", f"lowerleg01.{S}", knee - h, ((1, 0, 0), pole))
        f.aim(f"lowerleg01.{S}", f"foot.{S}", foot - knee, ((1, 0, 0), pole))
        f.aim(f"foot.{S}", f"toe1-1.{S}", Vector((.93, s * .12, .22)))
        print("DRIVER knee", [round(v, 3) for v in knee], "hip", [round(v, 3) for v in h])
    # ---- the right hand around the rim: X along the fingers, Y towards the thumb, Z = back of the hand
    RIM, side = .0158, "R"
    kn = {i: J(f"finger{i}-1.{side}") for i in range(1, 6)}
    w0 = J(f"wrist.{side}")
    fwd = ((kn[2] + kn[3] + kn[4] + kn[5]) / 4 - w0).normalized()
    B = frame(fwd, (kn[2] - kn[5]).cross(fwd) * -1)                                          # Z = Y x ... checked below
    if (B.transposed() @ (kn[2] - kn[5])).y < 0:
        B = frame(fwd, (kn[2] - kn[5]).cross(fwd))
    Bi = B.transposed()
    mid = (kn[2] + kn[3] + kn[4] + kn[5]) / 4
    loc = lambda p: Bi @ (p - mid)                                                          # noqa: E731
    bend = (Bi @ (J(f"finger3-3.{side}", "tail") - kn[3])).z
    print("HAND thumb up", round((Bi @ (kn[1] - mid)).y, 3), "fingers bend towards z", round(bend, 3), "wrist", [round(v, 3) for v in loc(w0)])
    axis = Vector((.012, 0, -(RIM + .0135)))                                                # the middle of the rim as seen from the knuckles
    OBL = rad(30)                                                                           # the rim runs obliquely through the hand
    u_rim = Vector((math.sin(OBL), math.cos(OBL), 0))

    def off_rim(p):
        w = p - axis
        return w - u_rim * w.dot(u_rim)
    turns = {}
    for i in (2, 3, 4, 5):
        P = Matrix.Identity(4)
        for j in (1, 2, 3):
            b_ = f"finger{i}-{j}.{side}"
            h0, t0 = loc(J(b_)), loc(J(b_, "tail"))
            r_f = {1: .0100, 2: .0088, 3: .0078}[j] * (.88 if i == 5 else 1)
            h1 = P @ h0
            best = None
            for q in range(0, {1: 50, 2: 85, 3: 65}[j], 1):
                R = Matrix.Translation(h1) @ Matrix.Rotation(rad(q), 4, "Y") @ Matrix.Translation(-h1) @ P
                pts = [R @ h0.lerp(t0, u) for u in (.5, .75, 1.0)]
                gap = min(off_rim(p).length for p in pts) - RIM - r_f
                e = abs(gap) + (0 if gap > -.0005 else .02)
                if best is None or e < best[0] - 1e-6:
                    best = (e, q, R)
            if i == 5:                                                                      # too short for the search: closes like its neighbour
                q = turns[f"finger4-{j}.{side}"] + (4 if j == 1 else 0)
                best = (0, q, Matrix.Translation(h1) @ Matrix.Rotation(rad(q), 4, "Y") @ Matrix.Translation(-h1) @ P)
            P = best[2]
            turns[b_] = best[1]
            P_ = P.copy()
            turns[b_ + "M"] = Matrix.Translation(mid) @ B.to_4x4() @ P_ @ Bi.to_4x4() @ Matrix.Translation(-mid)
    # the thumb lies on the driver's side of the rim, along it, its tip bent around
    P = Matrix.Identity(4)
    for j in (1, 2, 3):
        b_ = f"finger1-{j}.{side}"
        h0, t0 = loc(J(b_)), loc(J(b_, "tail"))
        h1, t1 = P @ h0, P @ t0
        near = -off_rim(h1).normalized()
        want_t, best = None, 9
        for a in range(-10, 86, 2):                                                         # as near as it gets to the rim, but not into it
            w = u_rim * math.cos(rad(a)) + near * math.sin(rad(a))
            if j == 1:
                w = Vector((.25, .72, -.64)) + near * (a / 90)
            w.normalize()
            gap = min(off_rim(h1 + w * (t1 - h1).length * x).length for x in (.5, 1)) - RIM - (.0165, .0118, .0100)[j - 1]
            e = abs(gap) + (0 if gap > -.0005 else .02)
            if e < best:
                want_t, best = w, e
        q = (t1 - h1).rotation_difference(want_t).to_matrix().to_4x4()
        P = Matrix.Translation(h1) @ q @ Matrix.Translation(-h1) @ P
        turns[b_ + "M"] = Matrix.Translation(mid) @ B.to_4x4() @ P @ Bi.to_4x4() @ Matrix.Translation(-mid)
    print("HAND bends", {k: v for k, v in turns.items() if not k.endswith("M")})
    hand_m = {}
    for n in f.names:
        k = n + "M"
        hand_m[n] = turns[k] if k in turns else Matrix.Identity(4)
    flat = Matrix.Translation(-axis) @ Bi.to_4x4() @ Matrix.Translation(-mid)                # rest pose -> mesh of the hand, rim in the origin
    ax, vup = Vector((math.cos(TILT), 0, -math.sin(TILT))), Vector((math.sin(TILT), 0, math.cos(TILT)))
    th = rad(68)
    out = Vector((0, 1, 0)) * math.sin(th) + vup * math.cos(th)
    along = (vup - out * vup.dot(out)).normalized()
    hm = Matrix((ax, along, out)).transposed()
    grip = SW + out * .185
    shoulder = at("upperarm01.L")
    UP, FO = (el - sh).length, (wr - el).length
    roll = 0.0
    for _ in range(12):                                                                     # the hand turns around the rim until the forearm runs on straight
        into = Matrix.Rotation(roll, 4, "Y") @ Matrix.Rotation(OBL, 4, "Z") @ flat
        wrist_in = into @ w0
        wrist = grip + hm @ wrist_in
        d = wrist - shoulder
        L = min(d.length, UP + FO - .002)
        c = (UP * UP + L * L - FO * FO) / (2 * UP * L)
        pole = Vector((-.55, .75, -.80))
        pole = (pole - d.normalized() * pole.dot(d.normalized())).normalized()
        elbow = shoulder + d.normalized() * UP * c + pole * UP * math.sqrt(max(0, 1 - c * c))
        fa = hm.transposed() @ (wrist - elbow)
        roll += .5 * (max(rad(-40), min(rad(55), -math.atan2(fa.z, fa.x) * .8)) - roll)
    print("HAND roll", round(math.degrees(roll)), "forearm in the hand's axes", [round(v, 2) for v in fa.normalized()])
    flex = (wr - el) - (el - sh).normalized() * (wr - el).dot((el - sh).normalized())
    thumb = J("finger2-1.L") - J("finger5-1.L")
    for s, S in ((1, "L"), (-1, "R")):
        mir = lambda v: Vector((v[0], s * v[1], v[2]))                                       # noqa: E731, B023
        f.aim(f"upperarm01.{S}", f"lowerarm01.{S}", mir(elbow - shoulder), (mir(flex), (0, 0, 1)))
        f.aim(f"lowerarm01.{S}", f"wrist.{S}", mir(wrist - elbow), (mir(thumb), (0, 0, 1)))
    print("RIG cm: wrist from grip", [round(v * 100, 2) for v in wrist_in], "shoulder", [round(v * 100, 2) for v in (shoulder.x, -shoulder.y, shoulder.z)], "arm", round(UP * 100, 2), round(FO * 100, 2), "reach", round(d.length * 100, 1))
    G["ARM"] = dict(shoulder=shoulder, up=UP, fore=FO, wrist=wrist_in)

    # ---- the body in his clothes
    D = Part("Driver")
    T = "helper-tights"

    def cut(b, co, no, sel=None):
        fs = [x for x in b.faces if not sel or sel(x.calc_center_median())]
        bmesh.ops.bisect_plane(b, geom=list({v for x in fs for v in x.verts}) + list({e for x in fs for e in x.edges}) + fs, plane_co=co, plane_no=no, clear_outer=True)

    def grow(b, off):
        b.normal_update()
        n = [(v, v.normal.copy()) for v in b.verts]
        for v, q in n:
            v.co += q * off(v.co)

    def close(b, sel=None):
        """caps the open ends (their middle lies where sel says)"""
        left = [e for e in b.edges if e.is_boundary]
        while left:
            loop, todo = set(), [left.pop()]
            while todo:
                e = todo.pop()
                loop.add(e)
                for v in e.verts:
                    for x in v.link_edges:
                        if x.is_boundary and x not in loop and x in left:
                            left.remove(x)
                            todo.append(x)
            c_ = sum(((e.verts[0].co + e.verts[1].co) / 2 for e in loop), Vector()) / len(loop)
            if sel and not sel(c_):
                continue
            m_ = b.verts.new(c_)
            lay = b.verts.layers.deform.active
            for k_, x in next(iter(loop)).verts[0][lay].items():
                m_[lay][k_] = x
            for e in loop:
                lp = e.link_loops[0]
                b.faces.new((lp.link_loop_next.vert, lp.vert, m_))

    def seated(b):
        f.pose(b)
        for v in b.verts:
            v.co = move @ v.co
        b.normal_update()
    # shirt: hangs from the shoulders, stuffed into the trousers
    b = f.pull(lambda g, c_: g == T and c_[2] > waist - .07 and not (on_arm(c_) and arm(c_) > .34))
    cut(b, Vector((neck.x + .035, 0, neck.z + .004)), Vector((-.50, 0, 1)))
    cut(b, Vector((0, 0, waist - .03)), Vector((0, 0, -1)))
    grow(b, lambda p: (.009 if not on_arm(p) else .009 - .008 * sstep(.02, .22, arm(p))) + .013 * sstep(neck.z - .18, waist + .08, p.z) * (1 - sstep(waist + .06, waist - .01, p.z)))
    close(b, lambda c_: abs(c_.y) > .09)
    seated(b)
    chest, tummy = at("spine01"), at("spine04")
    folds = [(tummy + Vector((.10, 0, .0)), .20, (.15, .1, 1), .036, .0075), (shoulder + Vector((.06, -.05, -.06)), .13, (.3, 1, .9), .027, .0055),
             (Vector((shoulder.x + .06, 2 * DY - shoulder.y + .05, shoulder.z - .06)), .13, (.3, -1, .9), .027, .0055), (chest + Vector((.12, 0, -.02)), .15, (0, 1, .35), .045, .003)]
    shirt = to_part(D, b, SHIRT, 3000, 2, folds, .004, solid=.018)
    tree = BVHTree.FromObject(shirt, bpy.context.evaluated_depsgraph_get())
    # trousers with creases at hip and knee
    hem = ankle + .045
    b = f.pull(lambda g, c_: g == T and c_[2] < waist + .05 and not on_arm(c_))
    cut(b, Vector((0, 0, hem)), Vector((0, 0, -1)))
    cut(b, Vector((0, 0, waist)), Vector((0, 0, 1)))
    knee_z = J("lowerleg01.L").z
    grow(b, lambda p: .011 + .014 * sstep(knee_z + .15, hem, p.z) + .004 * sstep(waist - .05, knee_z, p.z))
    seated(b)
    folds = []
    for S in "LR":
        h, k, a = at(f"upperleg01.{S}"), at(f"lowerleg01.{S}"), at(f"foot.{S}")
        folds += [(h + Vector((.05, 0, .07)), .16, (1, 0, -.4), .034, .0075), (k, .13, (k - h).normalized() + (a - k).normalized() * .4, .028, .0060), (a + Vector((0, 0, .06)), .13, (0, .2, 1), .026, .0065), (h.lerp(k, .55), .18, (.8, .6, 0), .055, .0035)]
    to_part(D, b, TROUSERS, 2600, 2, folds, .003, solid=.004)
    # boots
    b = f.pull(lambda g, c_: g == "body" and c_[2] < ankle + .07)
    grow(b, lambda p: .007 if p.z > .02 + f.V[:13380, 2].min() else .012)
    seated(b)
    to_part(D, b, BOOT, 1100, 0, None, smooth=5)
    # ---- head and neck
    eyeL, eyeR = (Vector(f.V[[i for g, q in f.d["F"] if g == n for i in q]].mean(0)) for n in ("helper-l-eye", "helper-r-eye"))
    head_m = move @ f.m("head")
    inv = head_m.inverted()
    mouth = J("oris05") if "oris05" in f.names else (eyeL + eyeR) / 2 - Vector((-.01, 0, .075))
    print("DRIVER eyes", [round(v, 3) for v in head_m @ eyeL], "mouth", [round(v, 3) for v in head_m @ mouth])
    lipW = [f.names.index(n) for n in f.names if n.startswith("oris")]
    base = Vector(SKIN.colour)

    def face(co, n):
        p = inv @ co
        k = 1 + .10 * noise.noise(co * 38) + .07 * noise.noise(co * 90)
        c_ = base * k
        q = p - mouth
        # lips, brows, stubble, shade in the sockets, warmer nose and ears
        lips = max(0, 1 - ((q.y / .024) ** 2 + ((q.z + .001) / .0095) ** 2)) if q.x > -.02 else 0
        if lips > 0:
            c_ = c_.lerp(Vector((.165, .052, .040)), min(1, lips * 2.2) * .75)
        for e in (eyeL, eyeR):
            r = p - e
            sg = 1 if e.y > 0 else -1
            br = max(0, 1 - ((r.y - sg * .003) / .024) ** 2 - ((r.z - .0195 - .22 * sg * r.y + 7 * (r.y - sg * .006) ** 2) / .0048) ** 2) if r.x > -.012 else 0
            c_ = c_.lerp(Vector((.010, .007, .006)), min(1, br * 1.8) * .85)
            c_ = c_ * (1 - .28 * max(0, 1 - (r.y / .022) ** 2 - (r.z / .013) ** 2))
        beard = sstep(mouth.z + .020, mouth.z - .012, p.z) * sstep(mouth.z - .10, mouth.z - .055, p.z) * sstep(-.075, -.03, q.x) * (1 - min(1, lips * 3))
        beard = max(beard, .8 * max(0, 1 - (q.y / .026) ** 2 - ((q.z - .0165) / .006) ** 2) if q.x > -.02 else 0)
        c_ = c_.lerp(Vector((.030, .019, .014)), beard * (.50 + .25 * noise.noise(co * 220)))
        return (*c_, .46 if lips > .3 else SKIN.rough)
    b = f.pull(lambda g, c_: g == "body" and c_[2] > neck.z - .13 and abs(c_[1]) < .085 and not on_arm(c_))
    for v in b.verts:                                                                       # a hint of a smile
        q = v.co - mouth
        if q.x > -.05:
            k_ = math.exp(-((abs(q.y) - .026) / .014) ** 2 - (q.z / .016) ** 2)
            v.co += Vector((-.0015, .0022 * (1 if q.y > 0 else -1), .0050)) * k_
    seated(b)
    to_part(D, b, SKIN, 4600, 1, None, colour=face)
    for n, e in (("helper-l-eye", eyeL), ("helper-r-eye", eyeR)):
        b = f.pull(lambda g, c_: g == n)                                                    # noqa: B023
        e2 = head_m @ e
        look_at = (head_m.to_3x3() @ Vector((1, 0, -.05))).normalized()
        seated(b)
        r_ = max((v.co - e2).length for v in b.verts)

        def iris(co, _n):
            a = math.degrees((co - e2).angle(look_at))                                       # noqa: B023
            return (.004, .004, .004, .12) if a < 11 else (.050, .022, .010, .12) if a < 27 else (.42, .38, .34, .18)
        to_part(D, b, SKIN.with_(rough=.15), 600, 2, None, colour=iris)
    top = max(v[2] for v in f.V[:13380])
    hd = J("head")

    def scalp(g, c_):
        if g != "body" or abs(c_[1]) > .11 or c_[2] < hd.z + .045:
            return False
        return c_[2] > top - .06 - (.085 if c_[0] < hd.x + .01 else .0) - (.04 if c_[0] < hd.x - .03 else 0)
    b = f.pull(scalp)
    grow(b, lambda p: .005)
    seated(b)
    to_part(D, b, HAIR, 700, 1, [], .003, solid=.008)
    # collar: two leaves folded over; button strip, buttons, breast pocket, belt of the trousers
    nk = at("neck01")
    ring = []
    for i in range(33):
        a = rad(-162 + 324 * i / 32) + math.pi
        dr = Vector((math.cos(a), math.sin(a), 0))
        o = nk + Vector((.012, 0, .022 - .030 * math.cos(a)))
        ring.append((o + dr * .060 * Vector((1.02, 1, 1)).x, dr, abs(i - 16) / 16))
    rows = []
    for r_, z in ((.000, -.022), (.001, .012), (.0045, .017), (.010, .011), (.018, -.013), (.0195, -.022)):
        rows.append([p + dr * (r_ + (.004 if z < 0 and r_ > .01 else 0)) + Vector((0, 0, z - (.016 * e ** 5 if r_ > .01 else 0))) for p, dr, e in ring])
    D.skin(rows, SHIRT.with_(colour=tuple(v * 1.06 for v in SHIRT.colour)), solid=.0025)

    def on_shirt(p, d_=Vector((-1, 0, 0)), lift=.0):
        hit = tree.ray_cast(Vector(p) - d_ * .4, d_)
        return (hit[0] - d_ * lift, hit[1]) if hit[0] else (Vector(p), -d_)
    strip = [on_shirt((nk.x, DY, nk.z - .055 - .032 * i), lift=.0022)[0] for i in range(11)]
    strip = [p for p in strip if p.x > nk.x - .05]
    D.skin([[p + Vector((0, -.016, 0)), p + Vector((0, .016, 0))] for p in strip], SHIRT.with_(colour=tuple(v * .93 for v in SHIRT.colour)), solid=.002)
    for p in strip[1::2]:
        D.ball(tuple(p + Vector((.0015, 0, 0))), .0052, Look("M_JeepParts", (.45, .42, .36), .35, dust=0), (.35, 1, 1), seg=10)
    for s in (1, -1):
        q = [on_shirt((nk.x, DY + s * (.075 + .055 * u), nk.z - .125 - .070 * v_), lift=.003)[0] for v_ in (0, 1) for u in (-.7, .7)]
        D.skin([[q[0].lerp(q[1], t) for t in (0, .5, 1)], [q[2].lerp(q[3], t) for t in (0, .5, 1)]], SHIRT.with_(colour=tuple(v * .97 for v in SHIRT.colour)), solid=.002)
        fl = [on_shirt((nk.x, DY + s * (.075 + .055 * u), nk.z - .118 - .022 * v_), lift=.005)[0] for v_ in (0, 1) for u in (-.75, .75)]
        D.skin([[fl[0].lerp(fl[1], t) for t in (0, .5, 1)], [fl[2].lerp(fl[3], t) + Vector((0, 0, -.007 if t == .5 else 0)) for t in (0, .5, 1)]], SHIRT.with_(colour=tuple(v * .92 for v in SHIRT.colour)), solid=.002)
    # seat belt over the shoulder, on the shirt
    path = []
    for i in range(15):
        t = i / 14
        p = Vector((0, DY + .145 - .285 * t, shoulder.z + .035 - .40 * t ** 1.1))
        path.append(on_shirt((.0, p.y, p.z), lift=.004)[0])
    path = [Vector((-.42, DY + .215, shoulder.z + .055)), Vector((shoulder.x - .02, DY + .165, shoulder.z + .085))] + [p for p in path if p.x > shoulder.x + .015]
    path = [Vector(p) for p in G["_spline"]([tuple(p) for p in path], 2)]
    rows = []
    for i, p in enumerate(path):
        d_ = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        nn = Vector((1, .05, .35)) if i > 4 else Vector((.2, .1, 1))
        w_ = d_.cross(nn).normalized() * .023
        rows.append([p - w_, p + w_])
    D.skin(rows, WEB, solid=.002)
    # ---- hat
    c0 = head_m @ Vector((hd.x + .012, 0, top - .046))
    hat(D, bmesh, c0, G, HAT, WEB, 3)
    driver = D.finish(ao=.10, dusty=lambda co, n: .04 + .28 * (1 - sstep(-.05, .2, co.z)), floor=.38)

    # ---- hand in a driving glove without finger tips
    hp = Part("Hand")

    def hsel(g, c_):
        return g == "body" and c_[1] < 0 and on_arm(c_) and arm(c_) > 1.86
    b = f.pull(hsel)
    wR = J("wrist.R")
    cut(b, wR.lerp(J("lowerarm01.R"), .05), J("lowerarm01.R") - wR)
    l = b.verts.layers.deform.verify()
    M = {j: np.array(hand_m[n]) for j, n in enumerate(f.names)}
    tip = {}
    fam = {j: n for j, n in enumerate(f.names)}
    bare = b.verts.layers.float.new("bare")
    for v in b.verts:
        w = v[l].items()
        s = sum(x for _, x in w)
        v[bare] = sum(x for j, x in w if fam[j].startswith("finger") and (fam[j].split("-")[1][0] in ("3",) or (fam[j].split("-")[1][0] == "2"))) / s
        n_ = v.normal
        v.co = v.co + n_ * (.0016 * (1 - sstep(.35, .55, v[bare])))
        q = sum(M[j] * x for j, x in w) / s
        v.co = into @ Vector((q @ np.array((*v.co, 1)))[:3])
    b.normal_update()
    me = bpy.data.meshes.new("t")
    b.to_mesh(me)
    kd = BVHTree.FromBMesh(b)
    b.faces.ensure_lookup_table()
    fb = [sum(v[bare] for v in x.verts) / len(x.verts) for x in b.faces]

    def glove(co, n):
        hit = kd.find_nearest(co)
        t = fb[hit[2]]
        if t > .5:
            c_ = base * (1 + .12 * noise.noise(co * 120))
            return (*c_, .5)
        e = 1 - .45 * sstep(.30, .48, t)                                                    # dark hem
        c_ = Vector(GLOVE.colour) * e * (1 + .25 * noise.noise(co * 60))
        return (*c_, .60)
    ob = to_part(hp, b, SKIN.with_(rough=.5), 3400, 1, None, colour=glove)
    # strap over the wrist, closed ring that hides the joint
    cu = Matrix.Translation(wrist_in) @ (into.to_3x3() @ B @ Vector((1, 0, 0)) + fa.normalized()).to_track_quat("Y", "Z").to_matrix().to_4x4() @ Matrix.Diagonal((1.0, 1, 1, 1))
    hp.lathe([(.016, -.010), (.0265, -.018), (.0305, -.015), (.0318, -.004), (.0312, .008), (.0290, .014), (.0225, .014)], GLOVE.with_(colour=(.105, .052, .022)), cu, 26, solid=.0)
    hand = hp.finish(ao=.035, dusty=lambda co, n: .06, floor=.40)

    # ---- forearm (origin at the wrist, elbow at -X) and upper arm (origin at the shoulder, elbow at +X), left ones
    fp = Part("Forearm")
    fm = frame(wr - el, thumb).transposed().to_4x4() @ Matrix.Translation(-wr)
    b = f.pull(lambda g, c_: g == "body" and c_[1] > 0 and on_arm(c_) and 1.05 < arm(c_) < 2.12)
    cut(b, wr.lerp(el, -.02), wr - el)
    close(b)
    f.pose(b, fm)

    def skin2(co, n):
        c_ = base * (1 + .14 * noise.noise(co * 45) + .08 * noise.noise(co * 140))
        return (*c_, .5)
    to_part(fp, b, SKIN, 1300, 1, None, colour=skin2)
    b = f.pull(lambda g, c_: g == T and c_[1] > 0 and on_arm(c_) and .90 < arm(c_) < 1.45)
    cut(b, el.lerp(wr, .30), wr - el)
    grow(b, lambda p: .010 + .004 * sstep(.8, 1.0, arm(p)))
    close(b)
    f.pose(b, fm)
    to_part(fp, b, SHIRT, 700, 2, [(Vector((-FO * .95, 0, 0)), .10, (1, .2, .2), .021, .0050)], .003)
    xc = -FO * .70
    fp.lathe([(.024, .006), (.044, -.006), (.0530, -.006), (.0565, .002), (.0560, .026), (.0530, .031), (.044, .031), (.024, .019)], SHIRT.with_(colour=tuple(v * 1.10 for v in SHIRT.colour)),
             Matrix.Translation((xc - .012, 0, .000)) @ Matrix.Rotation(rad(-90), 4, "Z"), 28, warp=lambda c_: Vector(c_) + Vector((.002 * math.sin(c_[1] * 180), 0, 0)) + Vector((0, c_[1], c_[2])) * (.05 * noise.noise(Vector(c_) * 40)))
    fore = fp.finish(ao=.05, dusty=lambda co, n: .06, floor=.42)

    up = Part("UpperArm")
    um = frame(el - sh, flex).transposed().to_4x4() @ Matrix.Translation(-sh)
    b = f.pull(lambda g, c_: g == T and c_[1] > 0 and on_arm(c_) and -.02 < arm(c_) < 1.06)
    grow(b, lambda p: .011 + .004 * sstep(.6, 1.0, arm(p)))
    close(b)
    f.pose(b, um)
    to_part(up, b, SHIRT, 1100, 2, [(Vector((UP * .98, 0, .02)), .12, (1, -.2, .3), .023, .0060), (Vector((.04, 0, 0)), .13, (1, .5, .2), .034, .0045), (Vector((UP * .5, 0, 0)), .12, (1, .8, .3), .045, .0030)], .0035)
    upper = up.finish(ao=.06, dusty=lambda co, n: .06, floor=.42)
    return driver, (hand, fore, upper)


def hat(d, _bm, c0, G, HAT, WEB, tilt):
    """pinched crown, brim curled up at the sides"""
    sstep, UPM = G["sstep"], G["UPM"]
    bm = bmesh.new()
    rows = []
    n = 32
    prof = [(.0, .118), (.030, .118), (.058, .116), (.078, .104), (.086, .080), (.092, .040), (.096, .006), (.100, .0), (.125, -.002), (.150, -.003), (.172, -.002), (.186, .002), (.187, -.002), (.150, -.007), (.100, -.006)]
    for r_, z in prof:
        row = []
        for k in range(n):
            a = 2 * math.pi * k / n
            x_, y_ = r_ * 1.10 * math.cos(a), r_ * .94 * math.sin(a)
            zz = z
            if r_ > .099:
                e = (r_ - .099) / .088
                zz += e * e * (.050 * abs(math.sin(a)) ** 2.5 - .016 * math.cos(a) ** 2)
            elif z > .07:
                zz -= .022 * math.exp(-(y_ / .020) ** 2) * sstep(-.09, .02, x_ + .02)
                y_ *= 1 - .20 * sstep(.0, .09, x_) * (z - .07) / .05
            row.append(bm.verts.new(c0 + Matrix.Rotation(rad(tilt), 3, "Y") @ Vector((x_, y_, zz))))
        rows.append(row)
    for A, B in zip(rows, rows[1:]):
        for k in range(n):
            j = (k + 1) % n
            if (A[k].co - A[j].co).length < 1e-6:
                if (B[k].co - B[j].co).length > 1e-6:
                    bm.faces.new((A[k], B[j], B[k]))
            else:
                bm.faces.new((A[k], A[j], B[j], B[k]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    d.add(bm, HAT, sharp=70, solid=.004)
    band = Matrix.Translation(c0) @ Matrix.Rotation(rad(tilt), 4, "Y") @ Matrix.Diagonal((1.10, .94, 1, 1))
    d.lathe([(.0965, .006), (.0975, .008), (.0950, .030), (.0935, .031)], WEB.with_(colour=(.05, .03, .02)), band @ UPM, 40)
