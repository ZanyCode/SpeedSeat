"""Who the people are: body, clothes and pose of every figure (read by build_people.py). Colours are linear.

A pose is written for a body of 1.75 m; Pose scales it. Hands and feet are placed, elbows and knees follow (people_mh.Rig).
"""
import math

from mathutils import Vector

from people_mh import rot

A_M, A_F, O_M, O_F, C_M, C_F = "african-male-young", "african-female-young", "african-male-old", "african-female-old", "caucasian-male-young", "caucasian-female-young"
S_M, S_F, MID_M, MID_F, OLD_M, OLD_F = "young_african_male", "young_african_female", "middleage_african_male", "middleage_african_female", "old_african_male", "old_african_female"
AFRICAN_NRM = "mindfront_skin_male_african_middleage"


def bi(name, k):
    """a target that exists for the left and for the right side"""
    return [("l-" + name, k), ("r-" + name, k)]


def um(age="young", muscle="average", weight="average", k=1.0):
    return (f"universal-male-{age}-{muscle}muscle-{weight}weight", k)


def uf(age="young", muscle="average", weight="average", k=1.0):
    return (f"universal-female-{age}-{muscle}muscle-{weight}weight", k)


class Pose:
    def __init__(self, rig):
        self.r = rig
        rig.pose = self
        self.k = (rig.V[:13380, 2].max() - rig.V[:13380, 2].min()) / 1.75
        self.sole = rig.V[:13380, 2].min()
        self.ankle = rig.joint("foot.L").z - self.sole

    def hips(self, x=0.0, y=0.0, down=0.0, turn=0.0, roll=0.0, tip=0.0):
        """roll > 0: the left side of the hip is higher; tip > 0: leaning forward"""
        r = self.r
        r.move = Vector((x, y, -down)) * self.k + Vector((0, 0, -self.sole))
        r.set("root", rot(roll, tip, turn))

    def foot(self, s, x, y, yaw=0.0, up=0.0, tip=0.0, knee=None, toes=0.0):
        """ankle at (x, y); tip > 0: heel up; `up` = height of the ankle above where it is when the sole lies flat"""
        r, k = self.r, self.k
        a = math.radians(yaw)
        R = rot(0, tip, yaw)
        ball = r.joint("toe3-1." + s) - r.joint("foot." + s)
        ball.z = -self.ankle                                    # turns about the ball of the foot, which stays on the ground
        p = Vector((x * k, y * k, self.ankle + up * k)) + rot(0, 0, yaw) @ ball - R @ ball if tip > 0 else Vector((x * k, y * k, self.ankle + up * k))
        r.limb("upperleg01." + s, "lowerleg01." + s, "foot." + s, p, knee or (math.cos(a), math.sin(a), 0.0))
        r.world("foot." + s, R)
        if toes:
            for t in range(1, 6):
                r.set(f"toe{t}-1.{s}", rot(0, -toes, 0))

    def spine(self, tip=0.0, side=0.0, turn=0.0):
        """over five joints; tip > 0 forward, side > 0 bends to the right (the left shoulder rises)"""
        for b, w in (("spine05", .10), ("spine04", .22), ("spine03", .26), ("spine02", .22), ("spine01", .20)):
            self.r.set(b, rot(side * w, tip * w, turn * w))

    def head(self, yaw=0.0, nod=0.0, side=0.0):
        """where the face looks, in the world; the neck takes a third"""
        r = self.r
        for b in ("neck01", "neck02", "neck03", "head"):
            r.set(b, rot())
        want = rot(side, nod, yaw)
        have = r.m("neck01").to_3x3()
        q = (have.inverted() @ want).to_quaternion()
        from mathutils import Quaternion
        for b, w in (("neck01", .16), ("neck02", .18), ("neck03", .18)):
            r.set(b, Quaternion().slerp(q, w).to_matrix())
        r.world("head", want)

    def shoulder(self, s, up=0.0, fwd=0.0):
        sg = 1 if s == "L" else -1
        self.r.set("clavicle." + s, rot(up * sg, 0, -fwd * sg))

    def arm(self, s, to, pole=(-1.0, 0.35, 0.0), fingers=None, back=None, world=False):
        """wrist at `to`, measured from the shoulder joint (left side; mirrored for the right one), or in the world"""
        r, k, sg = self.r, self.k, 1 if s == "L" else -1
        t = Vector(to) * k if world else r.at("upperarm01." + s) + Vector((to[0], to[1] * sg, to[2])) * k
        e = r.limb("upperarm01." + s, "lowerarm01." + s, "wrist." + s, t, (pole[0], pole[1] * sg, pole[2]))
        el = r.at("lowerarm01." + s)
        f = Vector((fingers[0], fingers[1] * sg, fingers[2])) if fingers else (e - el)
        b = Vector((back[0], back[1] * sg, back[2])) if back else Vector((0.25, sg, 0.0))
        r.hand(s, f, b)
        return e

    def hang(self, s, fwd=0.0, out=0.0, bend=0.05):
        """arm hanging down, relaxed"""
        self.arm(s, (0.03 + fwd, 0.085 + out, -0.505 + bend * 0.4 + abs(fwd) * .12), (-1, 0.45, 0), fingers=(0.16 + fwd, .06 + out * .5, -1), back=(0.30, 1, 0.05))
        self.relax(s)

    def relax(self, s, k=1.0):
        self.r.fingers(s, [(12 * k, 20 * k, 12 * k), (17 * k, 24 * k, 14 * k), (22 * k, 28 * k, 16 * k), (26 * k, 30 * k, 18 * k)], spread=2, thumb=(14, 14, 16), thumb_in=-14)

    def fist(self, s, k=1.0):
        self.r.fingers(s, (68 * k, 88 * k, 50 * k), thumb=(18, 28, 30), thumb_in=24)


# ---------------------------------------------------------------- poses

def stand(p):
    """weight on the right leg, one hand on the hip, listening"""
    p.hips(0.0, -0.035, 0.012, 6, -5)
    p.foot("R", -0.01, -0.085, -14)
    p.foot("L", 0.10, 0.155, 24)
    p.spine(1, 6, -8)
    p.head(16, 2, 3)
    p.shoulder("L", -2)
    p.hang("L", 0.02, 0.01)
    p.arm("R", (0.045, 0.045, -0.36), (-0.55, 1, 0), fingers=(0.75, -0.75, -0.42), back=(0.25, 0.75, 0.6))
    p.r.fingers("R", (28, 38, 20), spread=3, thumb=(5, 5, 5), thumb_in=-30)



def walk(p):
    """in the middle of a step, both feet on the ground"""
    p.hips(0.0, 0.0, 0.035, 5, -2, 2)
    p.foot("L", 0.31, 0.07, 4, tip=-14, up=0.012)
    p.foot("R", -0.36, -0.075, -7, tip=26)
    p.spine(3, 1, -13)
    p.head(2, 3)
    p.arm("R", (0.20, 0.05, -0.455), (-1, .3, -.2), fingers=(.62, -.12, -.75), back=(.15, 1, .1))
    p.arm("L", (-0.17, 0.085, -0.465), (-1, .3, .2), fingers=(-.18, -.06, -1), back=(.2, 1, 0))
    p.relax("L"), p.relax("R", 1.2)


def ready(p):
    """standing relaxed, both arms hanging: the other player's figure"""
    p.hips(0.0, -0.01, 0.006, 0, -2)
    p.foot("L", 0.03, 0.10, 9)
    p.foot("R", -0.01, -0.095, -9)
    p.spine(1, 1, 0)
    p.head(0, 2)
    p.hang("L", .02, .01), p.hang("R", .03, .01)


STRIDE = 1.6                 # metres of a whole cycle, two steps (ACessnaPawn::ShowRemote)


def gait(t):
    """walking, t = 0 .. 1 through both steps; 0: the left heel touches the ground. The foot on the ground goes back as fast as the body goes on"""
    def f(p):
        stance = .60
        way = STRIDE * stance / p.k
        bob = math.cos(4 * math.pi * (t - .05))
        p.hips(0.0, .018 * math.sin(2 * math.pi * (t - .02)), 0.028 + .016 * bob, 5 * math.cos(2 * math.pi * t) * -1, 2.5 * math.sin(2 * math.pi * (t - .05)), 3)
        for s, sg, q in (("L", 1, t % 1), ("R", -1, (t + .5) % 1)):
            if q < stance:
                u = q / stance
                x, up = way * (.5 - u), 0.0
                tip = -16 * max(0, 1 - u / .16) + 40 * max(0, (u - .62) / .38) ** 1.5
                toes = max(0, tip) * .8
                up = .018 * max(0, 1 - u / .16)
            else:
                u = (q - stance) / (1 - stance)
                e = u * u * (3 - 2 * u)
                x = way * (-.5 + e)
                up = .11 * math.sin(math.pi * u ** .8) * (1 - .35 * u)
                tip = 40 * (1 - u) ** 1.4 - 16 * u ** 2
                toes = 0
            p.foot(s, x, sg * .065, sg * 5, up=up, tip=tip, toes=toes)
        w = math.cos(2 * math.pi * t)
        p.spine(3, 0, -9 * -w)
        p.head(0, 3)
        for s, k in (("L", -w), ("R", w)):                     # the arm swings with the other leg
            p.arm(s, (.03 + .20 * k, .075, -.500 + .045 * k * k + .02 * max(0, k)), (-1, .35, 0), fingers=(.18 + .45 * k, -.05, -1), back=(.25, 1, .05))
            p.relax(s, 1.1)
    return f


def woman(p):
    """listening with folded hands, weight on the left leg"""
    p.hips(0.0, 0.035, 0.010, -5, 5)
    p.foot("L", -0.02, 0.075, 12)
    p.foot("R", 0.09, -0.13, -20)
    p.spine(0, -5, 4)
    p.head(-12, 5, -4)
    p.arm("L", (0.225, -0.115, -0.335), (-.5, 1, -.3), fingers=(.45, -1, -.30), back=(1, .45, .2))
    p.arm("R", (0.235, -0.125, -0.350), (-.5, 1, -.3), fingers=(.45, -1, -.36), back=(1, .45, .2))
    p.r.fingers("L", (22, 26, 14), thumb=(10, 12, 10), thumb_in=6)
    p.r.fingers("R", (30, 34, 18), thumb=(8, 10, 10), thumb_in=6)


def carry(p):
    """walking slowly with a basket on the forearm"""
    p.hips(0.0, 0.0, 0.022, -4, 2, 1)
    p.foot("R", 0.22, -0.065, -5, tip=-8, up=0.006)
    p.foot("L", -0.24, 0.07, 8, tip=20)
    p.spine(0, 3, 9)
    p.head(8, 3)
    p.arm("L", (0.24, 0.02, -0.225), (-.6, .7, -1), fingers=(1, -.55, .10), back=(.1, .7, .8))
    p.fist("L", .55)
    p.hang("R", -0.06, 0.03)


def lean(p):
    """leaning with the back against something thin (x = 0), one foot crossed over the other, hands clasped in front"""
    p.hips(0.17, 0.0, 0.03, 0, 0, -9)
    p.foot("R", 0.36, -0.03, -8)
    p.foot("L", 0.46, -0.10, 6, tip=20, knee=(1, .3, 0))
    p.spine(6, 2, -4)
    p.head(24, 6, 4)
    p.arm("L", (0.21, -0.13, -0.34), (-.4, 1, -.4), fingers=(.45, -1, -.35), back=(1, .5, .3))
    p.arm("R", (0.23, -0.14, -0.36), (-.4, 1, -.4), fingers=(.45, -1, -.42), back=(1, .5, .3))
    p.r.fingers("L", (30, 34, 18), thumb=(8, 12, 10)), p.r.fingers("R", (24, 28, 16), thumb=(8, 12, 10))


def talk(p):
    """telling something, the right hand explains"""
    p.hips(0.0, 0.03, 0.012, 5, 4)
    p.foot("L", 0.0, 0.09, 14)
    p.foot("R", 0.13, -0.15, -22)
    p.spine(3, -4, 6)
    p.head(-6, 0, -5)
    p.arm("R", (0.30, 0.04, -0.175), (-.4, .6, -1), fingers=(.8, .25, .35), back=(.25, .55, -.8))
    p.r.fingers("R", [(8, 14, 8), (16, 22, 12), (24, 28, 16), (30, 32, 18)], spread=4, thumb=(0, 8, 8), thumb_in=-10)
    p.arm("L", (0.03, 0.05, -0.37), (-.5, 1, 0), fingers=(.8, -.8, -.5), back=(.25, .75, .6))
    p.r.fingers("L", (30, 40, 20), spread=3, thumb=(5, 5, 5), thumb_in=-30)


def shopper(p):
    """a bag in the left hand, the right one at the hip, weight on the right leg"""
    p.hips(0.0, -0.03, 0.010, 0, -4)
    p.foot("R", -0.02, -0.085, -12)
    p.foot("L", 0.07, 0.13, 16)
    p.spine(1, 6, 0)
    p.head(14, 3, 4)
    p.arm("L", (0.02, 0.085, -0.505), (-1, .4, 0), fingers=(.05, 0, -1), back=(.15, 1, 0))
    p.fist("L", .8)
    p.arm("R", (0.05, 0.07, -0.365), (-.5, 1, 0), fingers=(.75, -.8, -.40), back=(.25, .75, .6))
    p.r.fingers("R", (28, 38, 20), spread=3, thumb=(5, 5, 5), thumb_in=-30)


def porter(p):
    """a crate in both hands before the belly, a small step"""
    p.hips(0.0, 0.0, 0.03, 0, 0, -3)
    p.foot("L", 0.20, 0.09, 8, tip=-6, up=.004)
    p.foot("R", -0.20, -0.10, -10, tip=16)
    p.spine(-5, 0, 0)
    p.head(-8, 6)
    for s in "LR":
        p.arm(s, (0.30, 0.055, -0.330), (-1, .6, -.3), fingers=(.95, -.35, .05), back=(.1, .55, -.9))
        p.r.fingers(s, (22, 30, 20), thumb=(-10, 5, 10), thumb_in=-25)


def sit(p):
    """sitting (seat 0.45 m), forearms on the thighs, a little bent, looking up"""
    p.hips(-0.02, 0.0, 0.0, 0, 0, 0)
    d = p.r.joint("upperleg01.L").z - p.sole
    p.hips(-0.03, 0.0, (d - (0.45 + 0.085)) / p.k, 0, 0, -4)
    p.foot("L", 0.40, 0.17, 14)
    p.foot("R", 0.33, -0.16, -12)
    p.spine(24, 0, 3)
    p.head(12, 4, 2)
    kn = {s: p.r.at("lowerleg01." + s) for s in "LR"}
    p.arm("L", kn["L"] / p.k + Vector((-.04, -.015, .075)), (-.4, .8, -.2), fingers=(.8, -.45, -.35), back=(.35, .3, 1), world=True)
    p.arm("R", kn["R"] / p.k + Vector((-.06, .02, .075)), (-.4, .8, -.2), fingers=(.8, -.5, -.35), back=(.35, .3, 1), world=True)
    p.relax("L", 1.3), p.relax("R", 1.5)


def sit_b(p):
    """sitting upright, hands in the lap, turned to the neighbour"""
    p.hips(0, 0, 0)
    d = p.r.joint("upperleg01.L").z - p.sole
    p.hips(-0.03, 0.0, (d - (0.45 + 0.085)) / p.k, 0, 0, -2)
    p.foot("L", 0.36, 0.09, 4)
    p.foot("R", 0.30, -0.085, -6)
    p.spine(10, 0, 8)
    p.head(24, 2, -5)
    kn = {s: p.r.at("lowerleg01." + s) for s in "LR"}
    m = (kn["L"] + kn["R"]) / 2 / p.k
    p.arm("L", m + Vector((-.235, .060, .080)), (-.5, 1, -.2), fingers=(.75, -.9, -.1), back=(.2, .3, 1), world=True)
    p.arm("R", m + Vector((-.215, -.060, .105)), (-.5, 1, -.2), fingers=(.75, -.9, -.12), back=(.2, .3, 1), world=True)
    p.relax("L", 1.0), p.relax("R", 1.1)


def wave(p):
    """waving at an aeroplane, the other hand hangs"""
    p.hips(0.0, 0.02, 0.008, 4, 3)
    p.foot("L", 0.0, 0.08, 14)
    p.foot("R", 0.10, -0.12, -16)
    p.spine(-5, 4, 0)
    p.head(0, -20, -4)
    p.shoulder("R", 12)
    p.arm("R", (0.14, 0.27, 0.30), (.1, 1, -.4), fingers=(.10, .18, 1), back=(-1, -.1, .1))
    p.r.fingers("R", (4, 10, 6), spread=7, thumb=(0, 4, 4), thumb_in=-18)
    p.hang("L", 0.0, 0.05)


def mech(p):
    """standing over his work, one hand at the hip"""
    p.hips(0.0, -0.03, 0.012, 0, -4, 2)
    p.foot("R", -0.02, -0.09, -14)
    p.foot("L", 0.12, 0.14, 18)
    p.spine(5, 5, 0)
    p.head(-10, 14, 3)
    p.hang("R", .03, .01)
    p.arm("L", (0.045, 0.05, -0.365), (-.55, 1, 0), fingers=(.75, -.75, -.42), back=(.25, .75, .6))
    p.r.fingers("L", (28, 38, 20), spread=3, thumb=(5, 5, 5), thumb_in=-30)


def marshal(p):
    """hands behind the back, watching the apron"""
    p.hips(0.0, 0.0, 0.004, 0, 0)
    p.foot("L", 0.0, 0.135, 14)
    p.foot("R", 0.0, -0.135, -14)
    p.spine(-1, 0, 4)
    p.head(18, 0)
    p.arm("L", (-0.215, -0.165, -0.400), (-.7, 1, 0), fingers=(-.15, -1, -.35), back=(1, -.1, -.2))
    p.arm("R", (-0.245, -0.150, -0.415), (-.7, 1, 0), fingers=(-.15, -1, -.35), back=(1, -.1, -.2))
    p.fist("L", .6), p.fist("R", .5)


def sweep(p):
    """sweeping the yard"""
    p.hips(0.0, 0.0, 0.03, 8, 0, 6)
    p.foot("L", 0.16, 0.10, 14)
    p.foot("R", -0.13, -0.12, -18)
    p.spine(12, 0, 6)
    p.head(6, 20)
    p.a, p.b = Vector((0.22, 0.17, 1.30)), Vector((0.62, -0.34, 0.03))
    at = lambda t: p.a.lerp(p.b, t)      # noqa: E731
    d = (p.b - p.a).normalized()
    p.arm("L", at(.10) + Vector((-.055, .045, -.01)), (-.5, 1, -.3), fingers=(.75, -.62, .15), back=(-.1, .6, .8), world=True)
    p.arm("R", at(.40) + Vector((-.075, -.03, .025)), (-.6, .9, -.3), fingers=(.85, .15, .25), back=(.2, .8, .6), world=True)
    p.fist("L", .82), p.fist("R", .82)


BROW, BROWF = ("eyebrow001", {"alpha": True, "tint": (.10, .09, .08)}), ("eyebrow006", {"alpha": True, "tint": (.10, .09, .08)})
LASH, LASHF = ("eyelashes01", {"alpha": True}), ("eyelashes03", {"alpha": True})
EYE = ("low-poly", {"tex": "eye"})
WARM = [("mouth-corner-puller", .55), ("eyebrows-left-up", .25), ("eyebrows-right-up", .25)]


def on_forearm(P):
    import people_props as PP
    a, b = P.rig.at("lowerarm01.L"), P.rig.at("wrist.L")
    c = a.lerp(b, .45)
    r, h = .16, .16
    return PP.basket(P, None, r, h, M=PP.Matrix.Translation(c + Vector((0, 0, -(h + r * 1.05) + .045))) @ PP.Matrix.Rotation(math.atan2((b - a).y, (b - a).x), 4, "Z"))


def in_hand(P):
    import people_props as PP
    M = P.rig.m("finger3-2.L")
    return PP.bag(P, P.rig.at("finger3-2.L") + Vector((0, -.012, 0)))


def crate_front(P):
    import people_props as PP
    a = (P.rig.at("finger3-1.L") + P.rig.at("finger3-1.R")) / 2
    return PP.crate(P, a + Vector((.035, 0, .022)))


def props(*fs):
    return lambda P: [q for f in fs for q in f(P)]


def pp(name, *a, **k):
    def f(P):
        import people_props as PP
        return getattr(PP, name)(P, *a, **k)
    return f


# wear: (garment, options); options: tex = processed texture (make_people_textures.py), paint = colour, tint = what the instance colours
# ("top", "low", or a function (u, v) -> one of them), alpha = cut out
JEANS04 = lambda u, v: "low" if v < .595 else "top"      # noqa: E731
JEANS06 = lambda u, v: "low" if v < .57 else "top"       # noqa: E731
SUIT01 = lambda u, v: "low" if .355 < u < .72 else "top"      # noqa: E731

PEOPLE = {
    "person_stand": {"body": [(A_M, 1), um(), ("head-oval", .4), ("nose-scale-horiz-decr", .2)] + bi("cheek-bones-incr", .3) + WARM, "skin": AFRICAN_NRM, "pose": stand, "cols": ((.42, .43, .40), (.10, .13, .20)),
                     "wear": [("male_casualsuit04", {"tex": "suit04_print", "tint": JEANS04}), ("shoes04",)], "head": [EYE, BROW, LASH]},
    "person_walk": {"body": [(A_M, .75), (C_M, .25), um(weight="average"), ("head-rectangular", .5), ("nose-hump-incr", .3), ("chin-width-incr", .4)] + WARM, "skin": S_M, "pose": walk, "cols": ((.50, .49, .44), (.16, .14, .11)),
                    "wear": [("male_casualsuit06", {"tex": "suit06_striped", "tint": JEANS06}), ("shoes01",)], "head": [EYE, BROW, LASH], "props": pp("cap", (.035, .06, .12))},
    "person_player": {"body": [(A_M, .6), (C_M, .4), um(k=.8), um(muscle="max", k=.2), ("head-oval", .4), ("chin-width-incr", .3)] + WARM, "skin": MID_M, "pose": ready, "cols": ((.16, .30, .38), (.16, .14, .11)), "cycle": [gait(k / 8) for k in range(8)],
                      "wear": [("male_casualsuit06", {"tex": "suit06", "tint": JEANS06}), ("shoes01",)], "head": [EYE, BROW, LASH], "props": pp("cap", (.40, .36, .27))},
    "person_woman": {"body": [(A_F, 1), uf(muscle="min", k=.6), uf(muscle="min", weight="max", k=.4), ("head-round", .4)] + WARM, "skin": S_F, "pose": woman, "cols": ((.50, .20, .06), (.10, .10, .10)),
                     "wear": [("toigo_camisole_dress*", {"tex": "camisole", "tint": "top", "print": "print", "below": True}), ("toigo_flats", {"paint": (.10, .05, .03)})], "head": [EYE, BROWF, LASHF, ("rehmanpolanski_hair_b*", {"alpha": True, "tint": (.30, .28, .28)})]},
    "person_carry": {"body": [(A_F, .8), (C_F, .2), uf(muscle="min"), ("head-oval", .6), ("mouth-scale-horiz-incr", .3)] + WARM, "skin": MID_F, "pose": carry, "cols": ((.52, .50, .44), (.05, .16, .20)),
                     "wear": [("joepal_crude*", {"tex": "plain", "tint": "top", "out": .012}), ("toigo_long_full*", {"tex": "plain", "tint": "low", "print": "print", "below": True}), ("toigo_mj_cloth*", {"paint": (.05, .035, .03)})], "head": [EYE, BROWF, LASHF, ("braid01", {"alpha": True, "tint": (.30, .27, .25)})],
                     "props": props(pp("straw_hat", brim=.095, band=(.35, .05, .03)), on_forearm)},
    "person_lean": {"body": [(A_M, .85), (C_M, .15), um(muscle="average", weight="min", k=.35), um(k=.65), ("head-triangular", .5)] + WARM, "skin": S_M, "pose": lean, "cols": ((.10, .17, .20), (.17, .15, .11)),
                    "wear": [("namuhekam*", {"tex": "striped", "tint": "top"}), ("toigo_wool_pants", {"tex": "wool", "tint": "low"}), ("shoes03", {})], "head": [EYE, BROW, LASH], "scale": 1.0},
    "person_talk": {"body": [(O_M, .8), (A_M, .2), um("old", k=.6), um("old", weight="max", k=.4), ("nose-scale-horiz-incr", .3)] + WARM, "skin": OLD_M, "pose": talk, "cols": ((.50, .49, .44), (.13, .12, .10)),
                    "wear": [("male_casualsuit01", {"tex": "suit01", "tint": SUIT01}), ("shoes01", {})], "head": [EYE, ("eyebrow009", {"alpha": True, "tint": (.5, .48, .45)}), LASH], "props": pp("straw_hat")},
    "person_shopper": {"body": [(O_F, .55), (A_F, .45), uf("old", "min", "max", .6), uf("old", "min", k=.4), ("head-round", .5)] + WARM, "skin": MID_F, "pose": shopper, "cols": ((.10, .28, .16), (.1, .1, .1)),
                       "wear": [("aethelraed_flapper*", {"tex": "plain", "tint": "top", "print": "print", "drop": lambda u, v: u < .24}), ("toigo_flats", {"paint": (.03, .025, .025)})], "head": [EYE, BROWF, LASHF], "props": props(pp("scarf"), in_hand)},
    "person_porter": {"body": [(A_M, 1), um(muscle="max", k=.7), um(k=.3), ("head-square", .5), ("nose-scale-horiz-incr", .3)] + WARM, "skin": MID_M, "pose": porter, "cols": ((.42, .12, .07), (.12, .13, .11)),
                      "wear": [("elvs_crude*", {"tex": "plain", "tint": "top", "out": .010}), ("cortu_cargo*", {"tex": "cargo", "tint": "low"}), ("toigo_ankle_boots_mal*", {"paint": (.09, .055, .035)})], "head": [EYE, BROW, LASH], "props": crate_front},
    "person_sit": {"body": [(O_M, 1), um("old", weight="min", k=.35), um("old", k=.65), ("head-oval", .5), ("chin-prominent-incr", .3)] + WARM, "skin": OLD_M, "pose": sit, "cols": ((.44, .43, .38), (.15, .13, .10)),
                   "wear": [("male_casualsuit04", {"tex": "suit04_striped", "tint": JEANS04}), ("shoes01", {})], "head": [EYE, ("eyebrow009", {"alpha": True, "tint": (.6, .58, .55)}), LASH, ("grinsegold_beard*", {"alpha": True})], "props": pp("straw_hat", brim=.075, band=(.03, .05, .10))},
    "person_sit_b": {"body": [(A_F, .8), (O_F, .2), uf(muscle="min", weight="max", k=.35), uf(muscle="min", k=.65), ("head-square", .3)] + WARM, "skin": MID_F, "pose": sit_b, "cols": ((.52, .34, .08), (.16, .08, .06)),
                     "wear": [("joepal_crude*", {"tex": "plain", "tint": "top", "out": .012}), ("toigo_harem*", {"tex": "harem"}), ("toigo_flats", {"paint": (.10, .05, .03)})], "head": [EYE, BROWF, LASHF], "props": pp("scarf", "plain", {"paint": (.45, .09, .04)})},
    "person_child": {"body": [("african-male-child", 1), um("child")] + WARM, "skin": S_M, "pose": wave, "cols": ((.50, .36, .06), (.07, .10, .18)),
                     "wear": [("male_casualsuit06", {"tex": "suit06_striped", "tint": JEANS06, "short": True}), ("shoes04", {})], "head": [EYE, BROW, LASH]},
    "person_mech": {"body": [(A_M, .7), (C_M, .3), um(weight="max", k=.4), um(k=.6), ("head-square", .4)] + WARM, "skin": AFRICAN_NRM, "pose": mech, "cols": ((.45, .44, .41), (.06, .11, .20)),
                    "wear": [("male_worksuit01", {"tex": "worksuit", "tint": lambda u, v: "fix" if v > .66 and .32 < u < .72 or v > .8 and u < .32 else "low"}), ("toigo_ankle_boots_mal*", {"paint": (.05, .035, .03)})], "head": [EYE, BROW, LASH], "props": pp("cap", (.06, .11, .20))},
    "person_marshal": {"body": [(A_M, 1), um(muscle="max", k=.4), um(k=.6), ("head-oval", .3), ("chin-height-incr", .3)] + WARM, "skin": S_M, "pose": marshal, "cols": ((.05, .08, .16), (.05, .06, .09)),
                       "wear": [("namuhekam*", {"tex": "plain", "tint": "top", "vest": True}), ("toigo_wool_pants", {"tex": "wool", "tint": "low"}), ("shoes04", {})], "head": [EYE, BROW, LASH], "props": pp("headset", mic=False)},
    "person_sweep": {"body": [(O_F, .7), (A_F, .3), uf("old", "min"), ("head-oval", .4)] + WARM, "skin": OLD_F, "pose": sweep, "cols": ((.40, .10, .10), (.1, .1, .1)),
                     "wear": [("toigo_halter_dress_mi*", {"tex": "halter", "tint": "top"}), ("toigo_flats", {"paint": (.06, .045, .04)})], "head": [EYE, BROWF, LASHF], "props": props(pp("scarf"), lambda P: pp("broom", P.pose.a * P.pose.k, P.pose.b * P.pose.k)(P))},
}
