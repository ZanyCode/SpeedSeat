"""The garrison in the fight on foot (Tools/dev/FOOT.md): seven more clips, appended to those of fort_people_clips.py.

The weapon is a mesh of its own (Tools/build_foot_models.py): origin at the grip, barrel to +x, up +z. Where it is belongs into GunOf in
Source/SpeedSeatFlight/FootFigures.cpp: the same numbers in cm with y the other way round and FRotator(up, -left, 0).
"""
import math

from mathutils import Vector

from fort_people_clips import RUN, TAU, grip, loop, run, smooth
from people_mh import rot

GUN_AIM = ((.25, -.115, 1.435), 0, 0)                          # place (m), barrel up, barrel to the left (degrees)
GUN_RUN = ((.23, -.12, 1.08), 34, 58)
GUN_HIDE = ((.33, -.10, .74), 62, 25)


def armed(p, gun, left=True, pole=(-.4, .8, -1.0)):
    at, up, turn = gun
    R = rot(0, -up, turn)
    g = Vector(at) * p.k
    d = R @ Vector((1, 0, 0))
    u = R @ Vector((0, 0, 1))
    grip(p, "R", g - u * .035, (u * .95 + d * .30).normalized(), .017, fa=tuple(d * .8 + Vector((0, .25, .1))), pole=pole)
    if left:
        grip(p, "L", g + d * .27 + u * .012, d, .021, fa=(.55, -.35, .55), pole=(-.2, .55, -1.0))


def aim(t):
    """left foot ahead, knees soft, the cheek on the weapon"""
    def f(p):
        w = math.sin(TAU * t)
        p.hips(-.02, -.01, .075 + .004 * w, -24, 0, 6)
        p.foot("L", .24, .11, 4), p.foot("R", -.24, -.13, -38)
        p.spine(7 + .5 * w, 0, 14)
        p.shoulder("R", 5, 10), p.shoulder("L", 2, 14)
        p.head(0, 3, 9)
        armed(p, GUN_AIM)
    return f


def hide(t):
    """on one knee behind cover, the weapon upright before him, head down; looks from side to side"""
    def f(p):
        w = math.sin(TAU * t)
        d = p.r.joint("upperleg01.R").z - p.sole
        p.hips(0.0, 0.0, d / p.k - .49, 0, 0, 10)
        p.foot("L", .31, .13, 10)
        p.foot("R", -.34, -.10, -4, tip=62, toes=50, knee=(1, -.15, -.6))
        p.spine(24 + 2 * w, 0, 4 * w)
        p.shoulder("L", 10, 8), p.shoulder("R", 10, 8)
        p.head(22 * w, 6)
        armed(p, GUN_HIDE)
    return f


def rush(t):
    """bent low, the weapon across the chest"""
    go = run(t, stance=.36, knee=.31, heel=42, lean=15, twist=6, fly=.024, wide=.05)

    def f(p):
        go(p)
        p.head(0, 0)
        at, up, turn = GUN_RUN
        armed(p, ((at[0], at[1], at[2] + .012 * math.sin(2 * TAU * t)), up, turn))
    return f


def flinch(t):
    """hit: the chest is thrown back and aside, the left hand lets go; back at the end"""
    def f(p):
        a = smooth(0, .14, t) * (1 - smooth(.35, 1, t))
        b = 1 - a
        p.hips(-.09 * a, .02 * a, .06 + .05 * a, -18 + 30 * a, 5 * a, 6 - 16 * a)
        p.foot("L", .22, .11, 6, up=.03 * a, tip=-14 * a), p.foot("R", -.26, -.13, -36)
        p.spine(7 - 32 * a, 13 * a, 12 - 30 * a)
        p.shoulder("L", 14 * a), p.shoulder("R", 14 * a)
        p.head(-16 * a, 4 - 30 * a, -14 * a)
        armed(p, ((.24, -.14, 1.40 - .20 * a), 35 * a, 40 * a), left=False)
        p.arm("L", (.30 * b + .10, .06 * b + .42 * a, .02 * b + .22 * a), (-.4, .6, -.8), fingers=(.6, .6 * a - .3 * b, .7), back=(-.2, .9, .2))
        p.relax("L", .5)
    return f


def lying(p, back, high, x, foot, arms, lift=0.0):
    """somewhere between flying backwards and sitting: `back` = lean of the hips backwards (90 = flat), high = hips above the ground"""
    d = p.r.joint("upperleg01.L").z - p.sole
    p.hips(x, 0, d / p.k - high, 0, 0, -back)
    for s, sg in (("L", 1), ("R", -1)):
        p.foot(s, x + foot[0] + .04 * sg, sg * (.13 + .05 * lift), sg * 16, up=foot[1] + .05 * lift * (sg + 1), tip=-foot[2], knee=(.3, sg * .25, 1))


def arms_out(p, arms):
    for s in "LR":
        p.arm(s, arms, (-.6, .8, -.3), fingers=(.1, .5, 1.0 if arms[2] > 0 else -.7), back=(-.4, .8, .3))
        p.relax(s, .5)


TUMBLE = (       # t, lean back, hips above the ground, x, foot (ahead of the hips, up, toes up), wrists from the shoulders (ahead, out, up)
    (.00, -4, .88, -.02, (.05, .0, 0), (.30, .10, -.10)),
    (.10, 22, .86, -.12, (.30, .10, 10), (.18, .36, .22)),
    (.24, 58, .52, -.34, (.52, .42, 30), (.05, .42, .30)),
    (.36, 88, .14, -.48, (.48, .62, 25), (-.10, .46, .20)),
    (.46, 100, .16, -.52, (.26, .92, 10), (-.18, .46, .10)),
    (.58, 84, .13, -.50, (.62, .34, 50), (-.05, .46, .02)),
    (.74, 40, .12, -.50, (.74, .06, 66), (-.10, .34, -.34)),
    (.90, 6, .12, -.50, (.76, .02, 70), (.05, .22, -.46)),
    (1.0, 4, .12, -.50, (.76, .02, 70), (.10, .20, -.46)))


def tumble(t):
    """knocked off his feet: flies back, lands flat, the legs swing up, comes to sit"""
    def f(p):
        for a, b in zip(TUMBLE, TUMBLE[1:]):
            if t <= b[0]:
                break
        q = smooth(a[0], b[0], t)
        back, high, x = (a[i] + (b[i] - a[i]) * q for i in (1, 2, 3))
        foot, arms = (tuple(u + (v - u) * q for u, v in zip(a[i], b[i])) for i in (4, 5))
        lying(p, back, high, x, foot, arms, lift=math.sin(math.pi * min(1, t * 1.4)))
        up = smooth(.6, .9, t)
        p.spine(-10 * math.sin(math.pi * min(1, t * 2)) + 24 * up, 0, 0)
        p.head(0, -back * .8 + 26 * smooth(.3, .45, t) * (1 - up) + 6 * up)
        arms_out(p, arms)
    return f


def dazed(t):
    """sits on the ground with his legs stretched out and sees stars"""
    def f(p):
        w, c = math.sin(TAU * t), math.cos(TAU * t)
        _, back, high, x, foot, arms = TUMBLE[-1]
        lying(p, back, high, x, foot, arms)
        p.spine(24 + 4 * c, 5 * w, 3 * w)
        p.head(9 * c, 8 + 8 * c, 13 * w)
        arms_out(p, arms)
    return f


def giveup(t):
    """hands up"""
    def f(p):
        w = math.sin(TAU * t)
        p.hips(0.0, .02 * w, .015, 0, 2 * w)
        p.foot("L", .02, .13, 12), p.foot("R", -.02, -.13, -12)
        p.spine(-4, 2 * w, 0)
        p.head(5 * w, -2)
        for s, sg in (("L", 1), ("R", -1)):
            p.shoulder(s, 14)
            p.arm(s, (.06, .16 + .02 * w * sg, .46), (-.2, 1, -.5), fingers=(.05, .10, 1), back=(-1, .1, 0))
            p.r.fingers(s, (4, 8, 4), spread=8, thumb=(0, 4, 4), thumb_in=-20)
    return f


CLIPS = {
    "foot_run": (loop(rush, 16), 4.6 / RUN, RUN),
    "foot_aim": (loop(aim, 4), .4, 0),
    "foot_hide": (loop(hide, 8), .35, 0),
    "foot_flinch": (loop(flinch, 10), 2.4, 0),                 # once: 0.35 s in the rules
    "foot_tumble": ([tumble(i / 23) for i in range(24)], .58, 0),      # once: 1.6 s in the rules
    "foot_dazed": (loop(dazed, 12), .4, 0),
    "foot_giveup": (loop(giveup, 8), .5, 0),
}
FACE = {                                                       # fort_people_clips.FACE
    "foot_run": lambda p, t: ((9, 0, 1.5), 1.25, 0), "foot_aim": lambda p, t: ((9, 0, 1.5), 0, 0), "foot_hide": lambda p, t: ((6, 3 * math.sin(TAU * t), 1.2), 0, 0),
    "foot_flinch": lambda p, t: ((0, 0), 1.8, 0), "foot_tumble": lambda p, t: ((0, -10), 1.9, 0), "foot_giveup": lambda p, t: ((5, 0, 1.6), .6, .5),
    "foot_dazed": lambda p, t: ((22 * math.cos(TAU * t), 14 * math.sin(TAU * t)), 1.3, 0),
}
