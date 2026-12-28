"""Who the people are: body, clothes and pose of every figure (read by build_people.py). Colours are linear.

A pose is written for a body of 1.75 m; Pose scales it. Hands and feet are placed, elbows and knees follow (people_mh.Rig).
"""
import math

from mathutils import Vector

from people_mh import rot

A_M, C_M, MID_M = "african-male-young", "caucasian-male-young", "middleage_african_male"      # MakeHuman, only for the driver's arms


def um(age="young", muscle="average", weight="average", k=1.0):
    return (f"universal-male-{age}-{muscle}muscle-{weight}weight", k)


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
        yaw, nod, side = getattr(self, "look", None) or (yaw, nod, side)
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

    def hold(self, s, at, along, fingers, back, r=.0125):
        """the hand closes round a rod of radius r: `at` a point of its axis, `along` its direction, fingers and back of the hand roughly as wished (world)"""
        d = Vector(along).normalized()
        f = Vector(fingers)
        f = (f - d * f.dot(d)).normalized()
        b = f.cross(d)
        b = b if b.dot(Vector(back)) > 0 else -b
        w = Vector(at) - f * .088 + b * (r + .020)
        self.arm(s, w, (-.6, 1, -.4), world=True)
        self.r.hand(s, f, b)
        self.fist(s, 1.0)

    def hang(self, s, fwd=0.0, out=0.0, bend=0.05):
        """arm hanging down, relaxed"""
        self.arm(s, (0.03 + fwd, 0.066 + out, -0.505 + bend * 0.4 + abs(fwd) * .12), (-1, 0.30, 0), fingers=(0.16 + fwd, .02 + out * .5, -1), back=(0.30, 1, 0.05))
        self.idle(s)

    def relax(self, s, k=1.0):
        self.r.fingers(s, [(12 * k, 20 * k, 12 * k), (17 * k, 24 * k, 14 * k), (22 * k, 28 * k, 16 * k), (26 * k, 30 * k, 18 * k)], spread=2, thumb=(14, 14, 16), thumb_in=-14)

    def idle(self, s):
        """a hand that does nothing: fingers half closed, the thumb beside them"""
        self.r.fingers(s, [(20, 34, 20), (28, 40, 24), (35, 45, 26), (40, 48, 28)], spread=0, thumb=(0, 12, 14), thumb_in=10, along=30)

    def fist(self, s, k=1.0):
        self.r.fingers(s, (68 * k, 88 * k, 50 * k), thumb=(5, 30, 35), thumb_in=34, along=32)


# ---------------------------------------------------------------- poses
# Who stands together never does the same: in the village plan an outfit is there only once within 40 m, and every outfit has a gesture of its own.

def pocket(p, s):
    """the hand half in the trouser pocket, the elbow out a little"""
    p.arm(s, (0.065, -0.012, -0.450), (-1, .75, 0), fingers=(.40, -.30, -.85), back=(.35, 1, .1))
    p.r.fingers(s, (26, 30, 16), spread=0, thumb=(0, 8, 8), thumb_in=0)


def pockets(p):
    """both hands in the pockets, weight on the left leg, listening"""
    p.hips(0.0, 0.035, 0.012, -4, 5)
    p.foot("L", -0.01, 0.080, 12)
    p.foot("R", 0.11, -0.14, -24)
    p.spine(2, -5, 3)
    p.shoulder("L", 3), p.shoulder("R", 2)
    p.head(0, 2, -3)
    pocket(p, "L"), pocket(p, "R")


def clasped(p):
    """the hands one in the other before the belly, weight on the right leg"""
    p.hips(0.0, -0.035, 0.010, 3, -5)
    p.foot("R", -0.02, -0.075, -10)
    p.foot("L", 0.08, 0.10, 16)
    p.spine(0, 5, -3)
    p.head(0, 3, 3)
    p.arm("L", (.265, .070, .985), (-.6, 1, -.3), fingers=(.30, -.90, -.30), back=(1, .25, .15), world=True)
    p.arm("R", (.235, -.100, .965), (-.6, -1, -.3), fingers=(.30, -.90, -.30), back=(1, .25, .15), world=True)
    p.relax("L", 1.3), p.relax("R", 1.6)


def behind(p):
    """the hands on the back, watching the apron, weight on the left leg"""
    p.hips(0.0, 0.03, 0.008, -3, 4)
    p.foot("L", 0.0, 0.095, 12)
    p.foot("R", 0.06, -0.15, -18)
    p.spine(-3, -4, 4)
    p.shoulder("L", 0, -8), p.shoulder("R", 0, -8)
    p.head(18, 0)
    p.arm("L", (-0.175, -0.125, -0.420), (-.6, 1, 0), fingers=(-.10, -.80, -.55), back=(.9, .2, -.1))
    p.arm("R", (-0.200, -0.115, -0.395), (-.6, 1, 0), fingers=(-.10, -.80, -.55), back=(.9, .2, -.1))
    p.relax("L", 1.4), p.relax("R", 1.4)


def both(p):
    """telling something with both hands, low, as wide as the thing he talks about"""
    p.hips(0.0, -0.03, 0.012, -4, -4)
    p.foot("R", 0.0, -0.09, -12)
    p.foot("L", 0.12, 0.14, 20)
    p.spine(5, 4, -4)
    p.head(0, 1, 4)
    p.arm("L", (0.270, 0.060, -0.215), (-.6, .6, -1), fingers=(.90, .20, .25), back=(.25, .35, -1))
    p.arm("R", (0.180, -0.080, -0.345), (-.6, .8, -.6), fingers=(.45, -.90, .05), back=(.8, .5, .1))
    for s in "LR":
        p.r.fingers(s, [(10, 16, 8), (13, 18, 10), (17, 22, 12), (22, 26, 14)], spread=4, thumb=(0, 8, 8), thumb_in=-8, along=8)


def shows(p):
    """shows the way: the left arm points to the side, the other hand in the pocket"""
    p.hips(0.0, 0.03, 0.012, 5, 4)
    p.foot("L", 0.0, 0.09, 14)
    p.foot("R", 0.10, -0.15, -22)
    p.spine(2, -4, 6)
    p.head(0, 0, -4)
    p.arm("L", (0.290, 0.265, -0.190), (-.6, .3, -1), fingers=(.72, .70, .06), back=(-.1, .2, 1))
    p.r.fingers("L", [(4, 6, 4), (48, 62, 34), (54, 68, 38), (58, 70, 40)], spread=1, thumb=(4, 24, 24), thumb_in=20, along=26)
    pocket(p, "R")


def carry_on(p):
    """the other step of `carry`, looking to the other side"""
    p.hips(0.0, 0.0, 0.022, 4, -2, 2)
    p.foot("L", 0.22, 0.065, 5, tip=-8, up=0.006)
    p.foot("R", -0.24, -0.07, -8, tip=20)
    p.spine(2, 2, -6)
    p.head(-10, 5)
    p.shoulder("L", -3)
    p.hold("L", p.r.at("upperarm01.L") / p.k + Vector((-.02, .105, -.560)), (1, .10, 0), (0, 0, -1), (0, 1, 0), .011)
    p.hang("R", 0.12, 0.0)


def sit_up(p):
    """sitting upright, one hand on the knee, the other forearm on the thigh"""
    sit(p)
    p.spine(9, 0, -4)
    p.head(-14, 1, -2)
    kn = {s: p.r.at("lowerleg01." + s) for s in "LR"}
    p.shoulder("L", -6, 4), p.shoulder("R", -10, 6)
    p.arm("L", kn["L"] / p.k + Vector((-.105, .005, .085)), (-.4, .8, -.2), fingers=(.95, -.15, -.25), back=(.25, .2, 1), world=True)
    p.arm("R", kn["R"] / p.k + Vector((-.190, .030, .130)), (-.5, .9, -.2), fingers=(.75, -.65, -.15), back=(.3, .3, 1), world=True)
    p.relax("L", 1.2), p.relax("R", 1.4)

def stand(p):
    """weight on the right leg, one hand in the pocket, listening"""
    p.hips(0.0, -0.035, 0.012, 6, -5)
    p.foot("R", -0.01, -0.085, -14)
    p.foot("L", 0.10, 0.155, 24)
    p.spine(1, 6, -8)
    p.head(16, 2, 3)
    p.shoulder("L", -2)
    p.hang("L", 0.02, 0.01)
    pocket(p, "R")



def walk(p):
    """in the middle of a step, both feet on the ground"""
    p.hips(0.0, 0.0, 0.035, 5, -2, 2)
    p.foot("L", 0.31, 0.07, 4, tip=-14, up=0.012)
    p.foot("R", -0.36, -0.075, -7, tip=26)
    p.spine(3, 1, -13)
    p.head(2, 3)
    p.arm("R", (0.18, 0.025, -0.470), (-1, .3, -.2), fingers=(.62, -.12, -.75), back=(.15, 1, .1))
    p.arm("L", (-0.15, 0.060, -0.475), (-1, .3, .2), fingers=(-.18, -.06, -1), back=(.2, 1, 0))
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
            p.arm(s, (.03 + .18 * k, .055, -.505 + .045 * k * k + .02 * max(0, k)), (-1, .35, 0), fingers=(.18 + .45 * k, -.05, -1), back=(.25, 1, .05))
            p.relax(s, 1.1)
    return f


def woman(p):
    """listening, weight on the left leg, one hand holds the other wrist low down"""
    p.hips(0.0, 0.035, 0.010, -5, 5)
    p.foot("L", -0.02, 0.075, 12)
    p.foot("R", 0.09, -0.13, -20)
    p.spine(0, -5, 4)
    p.head(-12, 5, -4)
    p.hang("L", 0.05, 0.0)
    p.arm("R", (0.05, 0.045, -0.36), (-0.55, 1, 0), fingers=(0.75, -0.75, -0.42), back=(0.25, 0.75, 0.6))
    p.r.fingers("R", (30, 40, 22), spread=1, thumb=(8, 8, 8), thumb_in=-20)


def at_ease(p):
    """standing, both arms down, weight on the right leg"""
    p.hips(0.0, -0.035, 0.010, 4, -5)
    p.foot("R", -0.02, -0.080, -12)
    p.foot("L", 0.10, 0.13, 20)
    p.spine(1, 5, -4)
    p.head(8, 4, 3)
    p.arm("L", (0.200, -0.250, -0.290), (-.35, 1, -.8), fingers=(.02, -1, -.10), back=(1, .15, .1))      # holds the other arm
    p.relax("L", 1.3)
    p.hang("R", 0.03, 0.0)


def pick(p, low=-0.395):
    """bends over a cart (0.95 m high) and takes something: the right hand 0.5 m ahead of him"""
    p.hips(0.0, 0.0, 0.012, 4, 0, 8)
    p.foot("L", 0.10, 0.10, 8)
    p.foot("R", -0.06, -0.10, -12)
    p.spine(13, 0, 8)
    p.head(-8, 30)
    p.arm("R", (0.40, 0.06, low), (-.7, .8, -.5), fingers=(1, .15, -.45), back=(.3, .5, 1))
    p.r.fingers("R", [(24, 34, 20), (28, 38, 22), (32, 40, 24), (36, 42, 24)], spread=5, thumb=(5, 18, 18), thumb_in=22, along=20)
    p.hang("L", 0.08, 0.04, .12)


def carry(p):
    """walking slowly with a basket in the hand"""
    p.hips(0.0, 0.0, 0.022, -4, 2, 1)
    p.foot("R", 0.22, -0.065, -5, tip=-8, up=0.006)
    p.foot("L", -0.24, 0.07, 8, tip=20)
    p.spine(0, 3, 9)
    p.head(8, 3)
    p.shoulder("L", -3)
    p.hold("L", p.r.at("upperarm01.L") / p.k + Vector((.05, .115, -.555)), (1, .10, 0), (0, 0, -1), (0, 1, 0), .011)
    p.hang("R", -0.05, -0.005)


def lean(p):
    """the shoulders lie against something thin (x = 0), hips forward, one sole against it, thumbs in the pockets"""
    p.hips(0.235, 0.0, 0.035, 0, 0, -13)
    p.foot("R", 0.42, -0.05, -8)
    p.foot("L", 0.13, 0.085, 6, tip=34, up=.10, knee=(1, .25, .1))
    p.spine(4, 1, -4)
    p.head(24, 7, 4)
    p.arm("L", (0.15, 0.045, -0.41), (-1, .8, 0), fingers=(.5, -.3, -.8), back=(.35, 1, .1))
    p.arm("R", (0.13, 0.03, -0.40), (-1, .7, 0), fingers=(.55, -.35, -.75), back=(.35, 1, .1))
    p.relax("L", 1.2), p.relax("R", 1.3)


def talk(p):
    """telling something, the right hand explains"""
    p.hips(0.0, 0.03, 0.012, 5, 4)
    p.foot("L", 0.0, 0.09, 14)
    p.foot("R", 0.13, -0.15, -22)
    p.spine(3, -4, 6)
    p.head(-6, 0, -5)
    p.arm("R", (0.30, 0.04, -0.175), (-.4, .6, -1), fingers=(.8, .25, .35), back=(.25, .55, -.8))
    p.r.fingers("R", [(8, 14, 8), (16, 22, 12), (24, 28, 16), (30, 32, 18)], spread=4, thumb=(0, 8, 8), thumb_in=-10)
    p.arm("L", (0.17, 0.035, -0.40), (-1, .7, 0), fingers=(.85, -.35, -.55), back=(.35, 1, .1))
    p.relax("L", 1.4)


def shopper(p):
    """a bag in the left hand, the right one hangs, weight on the right leg"""
    p.hips(0.0, -0.045, 0.012, 4, -7)
    p.foot("R", -0.02, -0.085, -12)
    p.foot("L", 0.07, 0.13, 16)
    p.spine(1, 6, 0)
    p.head(14, 3, 4)
    p.hold("L", p.r.at("upperarm01.L") / p.k + Vector((.03, .125, -.575)), (1, .05, 0), (0, 0, -1), (0, 1, 0), .010)
    p.arm("R", (0.130, -0.020, -0.440), (-1, .5, 0), fingers=(.35, -.25, -.9), back=(.5, 1, .1))
    p.relax("R", 1.3)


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
    p.shoulder("L", -13, 8), p.shoulder("R", -13, 8)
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
    p.shoulder("L", -10, 5), p.shoulder("R", -10, 5)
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
    p.head(0, 5, 3)
    p.hang("R", .03, .01)
    p.arm("L", (0.045, 0.05, -0.365), (-.55, 1, 0), fingers=(.75, -.75, -.42), back=(.25, .75, .6))
    p.r.fingers("L", (28, 38, 20), spread=3, thumb=(5, 5, 5), thumb_in=-30)


def marshal(p):
    """one hand at the hip, watching the apron"""
    p.hips(0.0, 0.0, 0.004, 0, 0)
    p.foot("L", 0.0, 0.135, 14)
    p.foot("R", 0.0, -0.135, -14)
    p.spine(-1, 0, 4)
    p.head(18, 0)
    p.hang("L", 0.03, 0.03, .10)
    p.arm("R", (0.05, 0.05, -0.36), (-0.55, 1, 0), fingers=(0.75, -0.75, -0.42), back=(0.25, 0.75, 0.6))
    p.r.fingers("R", (28, 38, 20), spread=3, thumb=(5, 5, 5), thumb_in=-30)


def sweep(p):
    """sweeping the yard, leaning into the stroke, both hands round the stick"""
    p.hips(0.0, 0.0, 0.04, 10, 0, 8)
    p.foot("L", 0.20, 0.10, 14)
    p.foot("R", -0.17, -0.12, -22, tip=10)
    p.spine(16, 0, 8)
    p.head(-14, 32)
    p.a, p.b = Vector((0.24, 0.14, 1.34)), Vector((0.62, -0.42, 0.006))
    d = p.b - p.a
    p.hold("L", p.a.lerp(p.b, .13), d, (.55, -1, .1), (.6, .5, .6))
    p.hold("R", p.a.lerp(p.b, .33), d, (.7, 1, .2), (.7, -.6, .5))


def folded(p):
    """arms crossed, weight on the left leg"""
    p.hips(0.0, 0.03, 0.010, 4, 4)
    p.foot("L", -0.01, 0.08, 12)
    p.foot("R", 0.10, -0.14, -20)
    p.spine(-1, -4, 2)
    p.head(4, 3, -3)
    p.arm("L", (0.235, -0.255, -0.235), (-.35, 1, -.8), fingers=(.12, -1, .28), back=(1, .15, .1))
    p.arm("R", (0.275, -0.235, -0.255), (-.35, 1, -.8), fingers=(.10, -1, .20), back=(1, .15, .1))
    p.relax("L", 1.2), p.relax("R", 1.0)


def asleep(p):
    """on the back in a hammock: head to -x, feet to +x, hands on the belly"""
    p.hips()
    d = p.r.joint("upperleg01.L").z - p.sole
    p.hips(0, 0, (d - .13) / p.k, 0, 0, -88)
    p.foot("L", 0.80, 0.06, 10, up=.10, tip=-68, knee=(.15, .35, 1))
    p.foot("R", 0.76, -0.09, -16, up=.09, tip=-62, knee=(.15, -.3, 1))
    p.spine(26, 0, 0)
    p.head(0, -56, 6)
    p.arm("L", (-0.17, 0.10, 0.335), (.2, 1, -.3), fingers=(.15, -1, -.12), back=(0, .1, 1), world=True)
    p.arm("R", (-0.08, -0.10, 0.30), (.2, 1, -.3), fingers=(.10, -1, -.12), back=(0, .1, 1), world=True)
    p.relax("L", .8), p.relax("R", .8)


def table(pose, yaw=0, l=(.40, .15), r=(.43, -.10), nod=26, bend=20):
    """the same man at a table: top 0.735 m high, its edge 0.32 m before the seat; forearms on it, eyes on the game"""
    def f(p):
        pose(p)
        p.spine(bend, 0, yaw * .3)
        p.head(yaw, nod, 0)
        for s, q, sg in (("L", l, 1), ("R", r, -1)):
            p.arm(s, (q[0], q[1], .735 + .042), (-.55, sg * .9, -.5), world=True)
            p.r.hand(s, Vector((1, -.45 * sg, -.10)), Vector((.05, .25 * sg, 1)))
            p.r.fingers(s, (16, 26, 16), spread=4, thumb=(8, 10, 10), thumb_in=-6)
    return f


def looking(pose, yaw, nod=3, side=0):
    """the same pose, the head turned to somebody"""
    def f(p):
        p.look = (yaw, nod, side)
        pose(p)
        p.look = None
    return f


def heads(pose):
    return {"_l": looking(pose, 40, 3, 3), "_r": looking(pose, -40, 3, -3)}


DEEP, DARK, MID, LIGHT = (.37, .245, .180), (.44, .295, .215), (.52, .355, .260), (.61, .43, .32)      # skin as in the picture (sRGB)


def basket_in_hand(P):
    import people_props as PP
    c = sum((P.rig.at(f"finger{i}-{j}.L") for i in (3, 4) for j in (1, 2, 3)), Vector()) / 6
    r, h = .15, .15
    return PP.basket(P, None, r, h, M=PP.Matrix.Translation(c + Vector((0, 0, -(h + r * 1.05)))) @ PP.Matrix.Rotation(math.radians(96), 4, "Z"))


def in_hand(P):
    import people_props as PP
    a, b = P.rig.at("finger3-2.L"), P.rig.at("finger3-3.L")
    return PP.bag(P, (a + b) / 2 + Vector((0, -.010, .004)))


def crate_front(P):
    import people_props as PP
    a = (P.rig.at("finger3-1.L") + P.rig.at("finger3-1.R")) / 2
    return PP.crate(P, a + Vector((.035, 0, .022)))


def props(*fs):
    return lambda P: [q for f in fs for q in f(P)]


def pp(name, *a, **k):
    def f(P):
        import people_props as PP
        import people_rb as RB
        return getattr(RB if name == "scarf" else PP, name)(P, *a, **k)
    return f


# body, head: avatars of people_rb; tone: skin; arms: factor on it for the body; bare: where the body shows skin; dye: what an instance may colour; cols: top and lower part (linear)
SHORT = ("hand", "forearm", "arm", "neck")
PEOPLE = {
    "person_stand": {"curl": 0.0035, "body": "Male_Adult_11", "head": "Male_Adult_12", "face": (.3, 0, .6), "pose": looking(stand, 0, 2, 2), "also": {**heads(stand), "_p": pick}, "bare": SHORT, "dye": ("top", "low"), "cols": ((.42, .43, .40), (.10, .13, .20))},
    "person_stand_b": {"body": "Male_Adult_01", "head": "Business_Male_05", "tone": DEEP, "face": (.35, 0, .6), "shoes": (.8, .75, .68), "pose": looking(folded, 0), "also": heads(folded), "bare": (*SHORT, "leg"), "dye": ("top",), "cols": ((.20, .30, .38), (.3, .26, .2))},
    "person_walk": {"body": "Wood_Male_01", "tone": MID, "pose": walk, "bare": ("hand", "neck"), "dye": ("top", "low"), "cols": ((.50, .49, .44), (.16, .14, .11))},
    "person_player": {"body": "Male_Adult_01", "head": "Male_Adult_17", "pose": ready, "bare": (*SHORT, "leg"), "also": {f"_w{k}": gait(k / 8) for k in range(8)}},
    "person_woman": {"body": "Female_Party_02", "flat": .045, "hem": .16, "head": "Business_Female_01", "tone": MID, "arms": (.88, .90, .94), "pose": looking(woman, 0), "face": (.45, 0, .6), "also": heads(woman), "bare": (*SHORT, "chest", "leg", "knee", "foot"), "dye": ("top",), "cols": ((.50, .20, .06), (.1, .1, .1))},
    "person_carry": {"body": "Female_Adult_03", "tone": DARK, "pose": carry, "bare": (*SHORT, "chest", "foot"), "clean": ("upperarm",), "hem": .40, "dye": ("top",), "cols": ((.52, .50, .44), (.05, .16, .20)),
                     "props": props(pp("straw_hat", tex="plain", paint=(.40, .33, .22), band=(.12, .05, .03), brim=.095, crown=.078, dent=0, droop=.022), basket_in_hand)},
    "person_lean": {"body": "Male_Adult_09", "head": "Sports_Male_03", "tone": MID, "pose": lean, "bare": SHORT, "dye": ("top",), "cols": ((.10, .22, .26), (.17, .15, .11))},
    "person_talk": {"body": "Male_Adult_14", "tone": DARK, "face": (.55, 1.0, .8), "pose": looking(talk, 0, 0, -3), "also": heads(talk), "dye": ("top",), "cols": ((.50, .49, .44), (.13, .12, .10)), "props": pp("straw_hat")},
    "person_talk_b": {"body": "Business_Male_06", "head": "Construction_Male_08", "without": ("helmet",), "tone": DEEP, "face": (.8, .8, .8), "pose": looking(both, 0, 1, 2), "also": heads(both), "bare": ("hand", "neck"), "dye": ("top",), "cols": ((.46, .36, .20), (.1, .1, .1)), "props": pp("cap", lift=.022, tip=-6)},
    "person_talk_c": {"body": "Male_Adult_06", "head": "Male_Adult_15", "tone": MID, "face": (.3, .9, 1.0), "pose": looking(shows, 0, 1, -3), "also": heads(shows), "bare": ("hand", "forearm", "neck"), "dye": ("top",), "cols": ((.16, .28, .24), (.1, .1, .1))},
    "person_shopper": {"curl": 0.002, "body": "Medical_Female_01", "tone": DARK, "face": (.5, .15, .5), "shoes": (.56, .50, .42), "pose": looking(shopper, 0), "also": heads(shopper), "bare": (*SHORT, "chest"), "dye": ("top", "low"), "cols": ((.44, .42, .36), (.20, .16, .11)), "props": in_hand},
    "person_shopper_b": {"body": "Sports_Female_02", "tone": MID, "face": (.4, 0, .5), "shoes": (.75, .70, .62), "pose": looking(at_ease, 0), "also": {**heads(at_ease), "_p": lambda p: pick(p, -0.455)}, "bare": (*SHORT, "chest"), "dye": ("top",), "cols": ((.12, .30, .18), (.1, .1, .1))},
    "person_woman_b": {"curl": 0.002, "body": "Female_Adult_13", "flat": .050, "head": "Female_Adult_02", "tone": DEEP, "pose": looking(clasped, 0), "face": (.7, .2, .7), "also": heads(clasped), "bare": (*SHORT, "chest"), "dye": ("top",), "cols": ((.40, .30, .16), (.1, .1, .1))},
    "person_carry_b": {"body": "Female_Adult_17", "hems": False, "head": "Sports_Female_02", "tone": DARK, "face": (.4, 0, .5), "pose": carry_on, "bare": (*SHORT, "chest", "foot"), "dye": ("top",), "cols": ((.42, .20, .10), (.1, .1, .1)), "props": props(pp("straw_hat"), basket_in_hand)},
    "person_mech_b": {"body": "Construction_Male_02", "without": ("helmet",), "tone": DARK, "work": True, "no_red": (.16, .20, .26), "face": (.3, 0, .7), "pose": looking(pockets, 0, 2, 2), "also": heads(pockets), "props": pp("cap", col=(.10, .09, .07), lift=.022, tip=-6)},
    "person_porter": {"body": "Male_Adult_16", "head": "Male_Adult_17", "tone": MID, "pose": porter, "bare": SHORT, "dye": ("top",), "cols": ((.09, .19, .30), (.12, .13, .11)), "props": crate_front},
    "person_sit": {"body": "Male_Adult_08", "head": "Male_Adult_03", "tone": DARK, "face": (.35, 0, .4), "pose": sit, "also": {"_t": table(sit, 4, nod=29)}, "bare": ("hand", "forearm", "neck"), "dye": ("top",), "cols": ((.44, .43, .38), (.15, .13, .10)),
                   "props": pp("straw_hat", tex="plain", paint=(.16, .13, .09), band=(.03, .025, .02), brim=.040, crown=.084)},
    "person_sit_b": {"body": "Female_Adult_17", "tone": DARK, "pose": sit_b, "also": {"_t": table(sit_b, 5, (.38, .12), (.40, -.06), 27, 12)}, "bare": (*SHORT, "chest", "foot"), "dye": ("top",), "cols": ((.10, .24, .34), (.16, .08, .06)), "props": pp("scarf")},
    "person_sit_c": {"curl": 0.0035, "body": "Sports_Male_04", "head": "Male_Adult_12", "face": (.5, .3, .6), "pose": sit_up, "also": {"_t": table(sit, -5, nod=29, l=(.36, .20), r=(.46, -.06))}, "bare": (*SHORT, "chest", "leg", "knee"), "dye": ("top",), "cols": ((.30, .34, .30), (.3, .3, .3))},
    "person_child": {"curl": 0.003, "body": "Male_Child_02", "whole": True, "face": (.9, .8, .8), "pose": wave, "bare": (*SHORT, "chest", "leg", "foot"), "dye": ("top",), "cols": ((.12, .26, .36), (.1, .1, .1))},
    "person_sleep": {"body": "Pilot_Male_03", "head": "Business_Male_05", "tone": DARK, "pose": asleep, "bare": SHORT, "props": pp("straw_hat", asleep=True)},
    "person_mech": {"body": "Construction_Male_03", "work": True, "no_red": (.16, .20, .26), "face": (.25, .5, .6), "pose": mech},
    "person_marshal": {"body": "Construction_Male_08", "head": "Business_Male_05", "tone": MID, "work": True, "vest": .006, "plain": True, "no_red": (.16, .20, .26), "face": (.1, 0, .5), "pose": behind, "props": pp("headset", mic=True)},
    "person_sweep": {"body": "Female_Adult_08", "flat": .050, "tone": DARK, "pose": sweep, "bare": (*SHORT, "chest"), "dye": ("top",), "cols": ((.40, .16, .10), (.1, .1, .1)),
                     "props": lambda P: pp("broom", P.pose.a * P.pose.k, P.pose.b * P.pose.k)(P)},
}
