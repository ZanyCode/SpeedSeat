"""How the garrison of Isla Tormenta moves: every clip is a list of poses (people_figures.Pose), one row of the bone texture each.

Rows are the same for every figure, so a clip is only (first row, number of rows, loops per second, metres per loop).
"""
import math

from mathutils import Matrix, Vector

import people_figures as PF
from people_mh import rot

TAU = 2 * math.pi
WALK, RUN = 1.6, 3.0                                           # metres of a whole cycle (two steps), the same for every body: no figure slides


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def held(p, M):
    """where the thing in the hands is (matrix from the frame of the thing to the world, metres of this body)"""
    p.held = M


# ---------------------------------------------------------------- walking

def legs(p, t, way, stance=.60, lift=.11, wide=.065, bob=.016, low=.028, tip=3, yaw=5, sway=.018):
    """feet of a walk: the one on the ground goes back exactly as fast as the body goes on; `way` = metres of the cycle"""
    way = way * stance / p.k
    p.hips(0.0, sway * math.sin(TAU * (t - .02)), low + bob * math.cos(2 * TAU * (t - .05)), -yaw * math.cos(TAU * t), 2.5 * math.sin(TAU * (t - .05)), tip)
    for s, sg, q in (("L", 1, t % 1), ("R", -1, (t + .5) % 1)):
        if q < stance:
            u = q / stance
            x = way * (.5 - u)
            tp = -16 * max(0, 1 - u / .16) + 40 * max(0, (u - .62) / .38) ** 1.5
            toes, up = max(0, tp) * .8, .018 * max(0, 1 - u / .16)
        else:
            u = (q - stance) / (1 - stance)
            x = way * (-.5 + u * u * (3 - 2 * u))
            up = lift * math.sin(math.pi * u ** .8) * (1 - .35 * u)
            tp, toes = 40 * (1 - u) ** 1.4 - 16 * u ** 2, 0
        p.foot(s, x, sg * wide, sg * 5, up=up, tip=tp, toes=toes)


def walk(t, way=None):
    def f(p):
        legs(p, t, way or WALK)
        w = math.cos(TAU * t)
        p.spine(3, 0, 9 * w)
        p.head(0, 3)
        for s, k in (("L", -w), ("R", w)):
            p.arm(s, (.03 + .18 * k, .075, -.500 + .045 * k * k + .02 * max(0, k)), (-1, .35, 0), fingers=(.18 + .45 * k, -.05, -1), back=(.25, 1, .05))
            p.relax(s, 1.1)
    return f


def run(t, stance=.37, knee=.29, heel=38, lean=9, twist=14, fly=.022, wide=.045, swing=1.0, elbow=0.0, roll=0.0):
    """4 m/s: each foot is on the ground for a third of the cycle, in between the body flies. knee: how high the foot comes, heel: how far it
    kicks up behind; swing, elbow: size of the arms' way, how far they hang down; roll: the shoulders go from side to side"""

    def f(p):
        way = RUN * stance / p.k
        h = math.cos(2 * TAU * (t - stance / 2))                # lowest in the middle of each stance
        p.hips(0.0, (.010 + .004 * roll) * math.sin(TAU * (t - .02)), .082 + fly * h, -.64 * twist * math.cos(TAU * t), (3 + roll) * math.sin(TAU * (t - .05)), lean)
        for s, sg, q in (("L", 1, t % 1), ("R", -1, (t + .5) % 1)):
            if q < stance:
                u = q / stance
                x, up = .04 + way * (.40 - u), 0.0
                tp = -6 * max(0, 1 - u / .25) + 46 * max(0, (u - .45) / .55) ** 1.4
                toes = max(0, tp) * .8
            else:
                u = (q - stance) / (1 - stance)
                x = .04 + way * (-.60 + smooth(.08, .95, u)) + .10 * math.sin(math.pi * smooth(.5, 1, u))
                up = knee * math.sin(math.pi * min(1, u ** .75)) ** 1.1 * (1 - .45 * u) + .05 * math.sin(math.pi * u)
                tp = 46 + heel * math.sin(math.pi * min(1, u * 1.35)) - 52 * smooth(.35, 1, u)
                toes = 0
            p.foot(s, x, sg * wide, sg * 4, up=up, tip=tp, toes=toes)
        w = math.cos(TAU * (t - .04))
        p.spine(lean, roll * math.sin(TAU * (t - .05)), twist * w)
        p.head(0, 4)
        for s, k in (("L", -w), ("R", w)):                     # elbows bent, the fists go from the hip to the chest
            p.arm(s, (.14 + .20 * k * swing - .04 * elbow, .075 + .03 * roll * .3 - .05 * max(0, k), -.31 + .13 * k * swing - .10 * elbow), (-1, .32, -.25), fingers=(.75 + .1 * k - .35 * elbow, -.25 * max(0, k) - .05, .10 + .75 * k * swing - .55 * elbow), back=(.1, 1, .15))
            p.fist(s, .75)
    return f


def jog(t):
    """an easy trot: short lift, upright, the arms hang low"""
    return run(t, stance=.42, knee=.17, heel=22, lean=4, twist=9, fly=.014, wide=.060, swing=.62, elbow=.75, roll=2.5)


def sprint(t):
    """after the ball: far forward, knees and fists high"""
    return run(t, stance=.33, knee=.34, heel=46, lean=15, twist=18, fly=.016, wide=.035, swing=1.25, elbow=-.25)


def idle(t):
    def f(p):
        w = math.sin(TAU * t)
        p.hips(0.0, -.012 + .014 * w, .008, 1, -1.5 + 1.6 * w)
        p.foot("L", .04, .105, 12), p.foot("R", -.01, -.095, -10)
        p.spine(1 + .8 * math.sin(2 * TAU * t), 1.5 - 1.6 * w, 2 * w)
        p.head(9 * math.sin(TAU * t + 1), 2)
        p.hang("L", .02, .0), p.hang("R", .03, .0)
    return f


def loop(f, n):
    return [f(i / n) for i in range(n)]


def march(t):
    """drill: straight arms, the knee comes up, the foot comes down flat"""
    def f(p):
        legs(p, t, MARCH, lift=.17, bob=.012, tip=0, yaw=2, wide=.055, sway=.006)
        w = math.cos(TAU * t)
        p.spine(-2, 0, 4 * w)
        p.head(0, -1)
        for s, k in (("L", -w), ("R", w)):
            q = math.radians(38 * k if k > 0 else 26 * k)
            p.arm(s, (.02 + .53 * math.sin(q), .060, -.53 * math.cos(q)), (-1, .15, 0), fingers=(math.sin(q), 0, -math.cos(q)), back=(.1, 1, .05))
            p.fist(s, .9)
    return f


def carry(t):
    """walking with a crate before the belly"""
    def f(p):
        legs(p, t, WALK, lift=.075, yaw=3, low=.040, tip=-4, bob=.013)
        p.spine(-12, 1.5 * math.sin(TAU * t), 2 * math.cos(TAU * t))
        p.head(0, 15)
        crate_arms(p)
    return f


def crate_arms(p):
    for s in "LR":
        p.arm(s, (.29, .055, -.345), (-1, .6, -.3), fingers=(.95, -.35, .05), back=(.1, .55, -.9))
        p.r.fingers(s, (22, 30, 20), thumb=(-10, 5, 10), thumb_in=-25)
    a = (p.r.at("finger3-1.L") + p.r.at("finger3-1.R")) / 2
    held(p, Matrix.Translation(a + Vector((.035, 0, .022))) @ p.r.m("spine02").to_quaternion().to_matrix().to_4x4())


# ---------------------------------------------------------------- standing

def stance(p, w=0.0, side=1, turn=0.0):
    """weight on one leg (side 1: the left one), `w` moves it a little"""
    p.hips(0.0, side * (.030 + .008 * w), .010, -3 * side + turn, side * (4.5 + w))
    a, b = ("L", "R") if side > 0 else ("R", "L")
    p.foot(a, -.01, side * .085, side * 12)
    p.foot(b, .09, -side * .140, -side * 21)


def in_hand(p, s, along=0.0, out=0.0):
    """matrix of a thing in the closed hand: X along the fingers' knuckles towards the thumb, Z out of the back of the hand"""
    a, b, c = p.r.at("finger3-1." + s), p.r.at("finger3-3." + s), p.r.at("wrist." + s)
    n = p.r.at("finger2-1." + s) - p.r.at("finger5-1." + s)
    m = p.r.m("wrist." + s).to_3x3() @ p.r.hand_frame(s)
    x = n.normalized()
    z = m.col[2]
    z = (z - x * z.dot(x)).normalized()
    M = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    M.translation = (a + b) / 2 * .8 + c * .2 - z * .018 + x * along + z * out
    return M


def thumb_grip(p, s, k=.85, thumb=(-26, 32, 36), into=30):
    p.r.fingers(s, (62 * k, 80 * k, 45 * k), thumb=thumb, thumb_in=into, along=26)


def close(p, s, o, d, radius, fingers=(2, 3, 4, 5), flesh=.0085, thumb=(-26, 32, 36), into=30, most=(88, 98, 62)):
    """bends every joint of the fingers until it touches a round bar (axis through `o` along `d`)"""
    o, d = Vector(o), Vector(d).normalized()
    curl = [[0.0, 0.0, 0.0] for _ in range(4)]

    def gap(q):
        e = q - o
        return (e - d * e.dot(d)).length - radius * p.k - flesh * p.k
    for j in range(3):
        free = set(fingers)
        for a in range(0, most[j] + 1, 7):
            for i in free:
                curl[i - 2][j] = a
            p.r.fingers(s, [tuple(c) for c in curl], spread=0, thumb=thumb, thumb_in=into, along=26)
            for i in list(free):
                h, t = p.r.at(f"finger{i}-{j + 1}.{s}"), p.r.at(f"finger{i}-{j + 1}.{s}", "tail")
                if min(gap(h.lerp(t, .55)), gap(t)) < 0 and a > 14:
                    curl[i - 2][j] = a - 7
                    free.discard(i)
            if not free:
                break
    p.r.fingers(s, [tuple(c) for c in curl], spread=0, thumb=thumb, thumb_in=into, along=26)


def grip(p, s, g, way, radius, fa=(.8, 0, .2), pole=(-.45, .8, -1.0), bend=.85, thumb=(-26, 32, 36), into=30):
    """the hand closed round a bar through `g` (world), the thumb towards `way`; the wrist as far as possible in line with the forearm"""
    g, T, sg = Vector(g), Vector(way).normalized(), 1 if s == "L" else -1
    f0 = Vector(fa)
    w = g - f0.normalized() * .08 * p.k
    for _ in range(7):
        f = (f0 - T * (f0.dot(T) * bend)).normalized()
        q = (f - T * f.dot(T)).normalized()
        b = q.cross(T) * -sg
        p.arm(s, w / p.k, pole, fingers=(f.x, f.y * sg, f.z), back=(b.x, b.y * sg, b.z), world=True)
        z = (p.r.m("wrist." + s).to_3x3() @ p.r.hand_frame(s)).col[2]
        k = (p.r.at("finger2-1." + s) + p.r.at("finger5-1." + s)) / 2
        palm = k * .82 + p.r.at("wrist." + s) * .18 - z * (radius + .013) * p.k
        w += g - palm
        f0 = (p.r.at("wrist." + s) - p.r.at("lowerarm01." + s)).normalized()
    close(p, s, g, T, radius, thumb=thumb, into=into)


def around(p, s, T, radius):
    """a mug in the hand that is already where it should be: returns its place against the palm, the fingers close on its wall"""
    up = T.to_3x3().col[2].normalized()
    F = p.r.m("wrist." + s).to_3x3() @ p.r.hand_frame(s)
    z = F.col[2] - up * F.col[2].dot(up)
    k = (p.r.at("finger2-1." + s) + p.r.at("finger5-1." + s)) / 2
    o = k * .86 + p.r.at("wrist." + s) * .14 - z.normalized() * (radius + .013) * p.k
    close(p, s, o, up, radius, thumb=(-34, 8, 10), into=6)
    return o - up * .004


def sip(p, a, q):
    """the mug in the right hand: low with the wrist at `a` (q 0) or at the lips (q 1), forearm in front of the chest and never through it. Returns its matrix"""
    T = rot(0, -38 * q, 0).to_4x4()                             # upright, tilted for the sip
    f, b = Vector((.80, -.55, .10)).lerp(Vector((.12, -.95, .22)), q), Vector((.45, .85, .10)).lerp(Vector((.95, .25, .12)), q)

    def hold(w):
        p.arm("R", w / p.k, (-.4 + .5 * q, 1 - .1 * q, -.8 - .3 * q), fingers=f, back=b, world=True)
        return around(p, "R", T, .041)
    o = hold(a)
    e = getattr(p, "eyes", None) or (.098, 0, .078)             # between the eyeballs, from the joint of the head: every face is a little deeper or flatter
    lips = p.r.m("head") @ (p.r.joint("head") + Vector((e[0] + .014, 0, e[2] - .070)))
    to = o.lerp(lips + Vector((.062, 0, -.012)) * p.k, q) + Vector((.05, 0, 0)) * p.k * math.sin(math.pi * q)
    w = a.copy()
    for _ in range(5 if q > 0 else 0):
        w += to - o
        o = hold(w)
    T.translation = o
    return T


def pinch(p, s, tip, fingers, back, length, tilt=0.0):
    """a thin thing (fork, pencil) between thumb, forefinger and middle finger, its end in the fold of the thumb; its point comes to `tip`
    (world, metres of this body). Returns its matrix, X along it, origin `length` before the point"""
    w = Vector(tip) - Vector(fingers).normalized() * .20 * p.k
    for _ in range(4):
        p.arm(s, w / p.k, (-.45, .8, -1.5), fingers=fingers, back=back, world=True)
        p.r.fingers(s, [(40, 42, 20), (48, 50, 26), (62, 66, 34), (70, 72, 38)], spread=0, thumb=(2, 22, 24), thumb_in=22, along=18)
        a = (p.r.at("finger2-3." + s, "tail") + p.r.at("finger1-3." + s, "tail")) / 2
        F = p.r.m("wrist." + s).to_3x3() @ p.r.hand_frame(s)
        b = (p.r.at("finger2-1." + s) + p.r.at("finger1-2." + s)) / 2 + F.col[2] * (.012 + tilt)
        d = (a - b).normalized()
        o = a - d * .012
        w += Vector(tip) - (o + d * length)
    z = Vector((0, 0, 1)) - d * d.z
    z = z.normalized() if z.length > .1 else F.col[2]
    M = Matrix((d, z.cross(d), z)).transposed().to_4x4()
    M.translation = o
    return M


def ease(t):
    """guard: hands on the back, feet apart, looks left and right"""
    def f(p):
        w = math.sin(TAU * t)
        p.hips(0.0, .008 * w, .008, 0, .8 * w)
        p.foot("L", 0.0, .155, 12), p.foot("R", 0.0, -.155, -12)
        p.spine(-4 + .8 * math.sin(2 * TAU * t), 0, 0)
        for s in "LR":
            p.shoulder(s, 0, -8)
        p.head(26 * smooth(-.6, .6, w) - 13, 0)
        p.arm("L", (-.140, -.125, -.430), (-.6, 1, 0), fingers=(-.10, -.80, -.55), back=(.9, .2, -.1))
        p.arm("R", (-.172, -.115, -.405), (-.6, 1, 0), fingers=(-.10, -.80, -.55), back=(.9, .2, -.1))
        p.relax("L", 1.4), p.relax("R", 1.4)
    return f


def surrender(t):
    """they have had enough of it: swings a bed sheet on a stick over the head, both hands, feet wide apart"""
    def f(p):
        w = math.sin(TAU * t)
        p.hips(0.0, .045 * w, .022, 4 * w, 3 * w)
        p.foot("L", .05, .19, 14), p.foot("R", -.03, -.19, -14)
        p.spine(-5, 4 * w, 5 * w)
        p.head(4 * w, -9)
        c = p.r.at("spine02")
        d = Vector((.10, .62 * w, 1)).normalized()             # the stick leans to the side it swings to
        o = Vector((c.x + .34 * p.k, c.y + .10 * w, c.z + .13 * p.k))
        grip(p, "R", o, d, .014, fa=(.5, .3, .8), pole=(-.2, 1, -.6))
        grip(p, "L", o + d * .19, d, .013, fa=(.5, .3, .8), pole=(-.2, 1, -.4))
        y = Vector((-.25 - .2 * abs(w), -1 if math.cos(TAU * (t - .06)) > 0 else 1, 0))      # the sheet drags behind
        y = (y - d * y.dot(d)).normalized()
        T = Matrix((y.cross(d), y, d)).transposed().to_4x4()
        T.translation = o
        held(p, T)
    return f


def run_pan(t):
    """the cook under fire of a cannon that hits nobody: runs with the frying pan on her head"""
    go = run(t, stance=.40, knee=.24, heel=32, lean=12, twist=8, fly=.016, wide=.05, swing=.8, elbow=.2)

    def f(p):
        go(p)
        p.head(0, -4)
        H = p.r.m("head")
        up, side, ahead = (H.to_3x3() @ Vector(v) for v in ((0, 0, 1), (0, -1, 0), (1, 0, 0)))
        top = H @ (p.r.joint("head") + Vector((.018, 0, .262)))      # on top of her cap
        x = (-side * .80 - ahead * .60).normalized()           # the handle points to the front right
        g = top - x * .285
        grip(p, "R", g, -x, .011, fa=(.1, .5, .85), pole=(.35, 1, -.5))
        T = Matrix((x, up.cross(x), up)).transposed().to_4x4()
        T.translation = g
        held(p, T)
    return f


def attention(p):
    p.hips(0.0, 0.0, .002)
    p.foot("L", 0.0, .065, 14), p.foot("R", 0.0, -.065, -14)
    p.spine(-4, 0, 0)
    p.head(0, -1)
    for s in "LR":
        p.shoulder(s, -2, -6)


def brow(p, s):
    """a point at the outer end of the eyebrow"""
    return p.r.m("head") @ (p.r.joint("head") + Vector((.092, .052 if s == "L" else -.052, .098)))


def at_brow(p, s, fingers, back, ahead=.185, pole=(-.15, 1, -.35)):
    """the finger tips at the eyebrow"""
    sg = 1 if s == "L" else -1
    f = Vector((fingers[0], fingers[1] * sg, fingers[2])).normalized()
    p.arm(s, (brow(p, s) - f * ahead * p.k) / p.k, pole, fingers=fingers, back=back, world=True)


def salute(t):
    def f(p):
        attention(p)
        p.arm("L", (.01, .045, -.525), (-1, .3, 0), fingers=(.05, 0, -1), back=(.15, 1, .05))
        p.fist("L", .7)
        at_brow(p, "R", (.30, -.72, .52), (.25, .45, .80))
        p.r.fingers("R", (2, 4, 3), spread=0, thumb=(0, 6, 6), thumb_in=8, along=30)
        p.spine(-4 + .5 * math.sin(TAU * t), 0, 0)
    return f


def look_up(t):
    """a hand over the eyes: what flies there?"""
    def f(p):
        w = math.sin(TAU * t)
        stance(p, .5 * w)
        p.spine(-9, -3, 4 + 4 * w)
        p.shoulder("R", 10)
        p.head(12 * w, -30)
        at_brow(p, "R", (.35, -.93, .22), (-.35, .15, .95), .125, (.25, 1, -.35))
        p.r.fingers("R", (8, 10, 6), spread=0, thumb=(0, 6, 6), thumb_in=4, along=20)
        p.arm("L", (.045, .05, -.365), (-.55, 1, 0), fingers=(.75, -.75, -.42), back=(.25, .75, .6))
        p.r.fingers("L", (28, 38, 20), spread=3, thumb=(5, 5, 5), thumb_in=-30)
    return f


def point_up(t):
    """shows the others the aeroplane: the arm goes past the face, the eyes follow it"""
    def f(p):
        w = math.sin(TAU * t)
        stance(p, .5 * w, -1)
        p.spine(-3, 3, 6)
        p.shoulder("L", 10)
        p.head(30 + 5 * w, -22)
        p.arm("L", (.31 - .02 * w, .31 + .04 * w, .26), (-.4, 1, -.6), fingers=(.60, .58, .55), back=(-.45, .3, .8))
        p.r.fingers("L", [(3, 5, 3), (52, 66, 36), (58, 70, 40), (62, 72, 42)], spread=1, thumb=(4, 24, 24), thumb_in=20, along=26)
        PF.pocket(p, "R")
    return f


def wave(t):
    """waving with the whole forearm"""
    def f(p):
        w = math.sin(2 * TAU * t)
        stance(p, .8 * math.sin(TAU * t))
        p.spine(-4, 5, 0)
        p.shoulder("R", 14)
        p.head(4, -8, -4)
        p.arm("R", (.12, .235 + .085 * w, .30 - .02 * abs(w)), (.05, 1, -.5), fingers=(.08, .10 + .45 * w, 1), back=(-1, 0, .1))
        p.r.fingers("R", (4, 10, 6), spread=6, thumb=(0, 4, 4), thumb_in=-18)
        p.hang("L", .02, .0)
    return f


def welcome(t):
    """both arms open: come in, look at everything"""
    def f(p):
        w = .5 - .5 * math.cos(TAU * t)
        stance(p, w)
        p.spine(2 + 3 * w, 0, 5 * w)
        p.head(-3, 2, 4 * w - 2)
        for s, q in (("L", w), ("R", .55 + .45 * w)):
            p.arm(s, (.20 + .06 * q, .14 + .20 * q, -.30 + .12 * q), (-.8, .6, -.8), fingers=(.62, .55, .12), back=(.15, .35, -1))
            p.r.fingers(s, [(8, 12, 8), (12, 16, 10), (16, 20, 12), (20, 24, 14)], spread=4, thumb=(0, 6, 6), thumb_in=-14)
    return f


def talk(t):
    """tells something, the right hand explains, now and then the left one joins"""
    def f(p):
        a, b = math.sin(TAU * t), math.sin(2 * TAU * t + .8)
        stance(p, a)
        p.spine(3 + b, -3, 6 + 2 * a)
        p.head(-4 + 6 * a, 1 + 2 * b, -4)
        p.arm("R", (.28 + .03 * b, .05 + .05 * a, -.19 + .045 * b), (-.4, .6, -1), fingers=(.85, .10 + .2 * a, .30 + .25 * b), back=(.25, .6, -.75))
        p.r.fingers("R", [(8, 14, 8), (16, 22, 12), (24, 28, 16), (30, 32, 18)], spread=4, thumb=(0, 8, 8), thumb_in=-10)
        p.arm("L", (.17 + .03 * max(0, a), .045, -.40 + .06 * max(0, a)), (-1, .7, 0), fingers=(.85, -.35, -.45), back=(.35, 1, .1))
        p.relax("L", 1.4)
    return f


def listen(t):
    """hands folded before the belt, the right one round the left wrist (both can be seen), nods"""
    def f(p):
        w = math.sin(TAU * t)
        stance(p, w)
        p.spine(-1, -3, 2 * w)
        p.head(6, 3 + 4 * max(0, math.sin(3 * TAU * t)) * (t < .5), -3)
        p.arm("L", (.195, -.125, -.440), (-.6, 1, -.2), fingers=(.16, -.70, -.68), back=(1, .10, .10))
        p.arm("R", (.240, -.120, -.418), (-.6, 1, -.2), fingers=(.04, -.88, -.46), back=(1, .05, .20))
        p.r.fingers("L", [(26, 34, 20), (30, 38, 22), (34, 42, 24), (38, 44, 26)], spread=0, thumb=(0, 12, 12), thumb_in=8, along=30)
        p.r.fingers("R", [(30, 42, 24), (34, 46, 26), (38, 50, 28), (42, 52, 30)], spread=0, thumb=(-16, 16, 18), thumb_in=14, along=26)
    return f


def pockets(t):
    def f(p):
        w = math.sin(TAU * t)
        stance(p, w, -1)
        p.spine(3, 5, -2)
        p.head(10 * w, 3, 3)
        PF.pocket(p, "L"), PF.pocket(p, "R")
    return f


def mug(t):
    """a coffee in the right hand, the left one in the pocket; a sip once in the loop"""
    def f(p):
        q = smooth(.35, .5, t) * (1 - smooth(.65, .8, t))
        stance(p, math.sin(TAU * t))
        p.spine(1 - 3 * q, -4, 3)
        p.head(8 * (1 - q), 3 - 11 * q, 0)
        held(p, sip(p, p.r.at("upperarm01.R") + Vector((.235, .045, -.250)) * p.k, q))
        PF.pocket(p, "L")
        p.arm("L", (.070, .014, -.450), (-1, .75, 0), fingers=(.40, -.30, -.85), back=(.35, 1, .1))      # a little farther out than pocket(): slim figures had the hand in the hip
    return f


def clipboard(t):
    """reads a list, ticks something off"""
    def f(p):
        w = math.sin(TAU * t)
        stance(p, .5 * w, -1)
        p.spine(5, 3, 2)
        p.head(4 + 3 * w, 27)
        p.arm("L", (.235, -.045, -.225), (-.5, 1, -.8), fingers=(.70, -.72, .08), back=(.15, .10, -1))
        p.r.fingers("L", (24, 34, 20), spread=2, thumb=(0, 20, 20), thumb_in=-8)
        c = (p.r.at("finger2-1.L") + p.r.at("finger4-2.L")) / 2
        M = rot(0, -34, 6).to_4x4()
        M.translation = c + Vector((.015, -.045, .030)) * p.k
        held(p, M)
        q = M @ Vector((.03 + .02 * w, -.03 + .03 * w, .02))
        p.arm("R", (q - Vector((.085, .070, -.045)) * p.k) / p.k, (-.5, 1, -.8), fingers=(.75, -.60, -.30), back=(.3, .5, .8), world=True)
        p.r.fingers("R", (40, 50, 30), spread=0, thumb=(5, 22, 22), thumb_in=20, along=22)
    return f


def binoculars(t):
    def f(p):
        w = math.sin(TAU * t)
        stance(p, .3 * w)
        p.spine(-4, -2, 6 * w)
        for s in "LR":
            p.shoulder(s, 8, 6)
        p.head(12 * w, -8)
        H = p.r.m("head")
        c = H @ (p.r.joint("head") + Vector((.118, 0, .070)))
        M = H.to_3x3().to_4x4()
        M.translation = c
        held(p, M)
        for s, sg in (("L", 1), ("R", -1)):
            q = M @ Vector((-.010, .098 * sg, -.050))
            p.arm(s, q / p.k, (-.2, 1, -1), fingers=(.60, -.30, .70), back=(.10, 1, .10), world=True)
            p.r.fingers(s, (34, 44, 26), spread=0, thumb=(0, 14, 14), thumb_in=12, along=10)
    return f


def cheer(t):
    """goal!"""
    def f(p):
        w = .5 - .5 * math.cos(2 * TAU * t)
        p.hips(0.0, 0.0, .05 - .05 * w, 0, 0, 0)
        for s, sg in (("L", 1), ("R", -1)):
            p.foot(s, .02 * sg, sg * .13, sg * 10, tip=26 * w)
            p.shoulder(s, 16)
            p.arm(s, (.05, .16 + .03 * w, .40 + .05 * w), (.2, 1, -.2), fingers=(.05, .1, 1), back=(-.3, 1, 0))
            p.fist(s, .95)
        p.spine(-8, 0, 0)
        p.head(0, -16)
    return f


def stir(t):
    """the cook at the big pot (its middle 0.63 m before him, rim 1.33 m high, beans at 1.23 m), the other hand at the hip"""
    def f(p):
        a = TAU * t
        stance(p, math.sin(TAU * t))
        p.spine(9, 0, 3 * math.sin(a))
        p.head(-3, 24)
        end = Vector((.63 + .07 * math.cos(a), .06 + .08 * math.sin(a), 1.215))                # the bowl moves round in the beans
        g = Vector((.43 + .03 * math.cos(a), -.10 + .05 * math.sin(a), 1.62))
        d = (end - g).normalized()
        long = 1.35                                            # the ladle is stretched: its handle has to be seen between the hand and the soup
        g = end - d * .325 * long
        x = d.cross(Vector((1, 0, 0))).normalized()
        y = d.cross(x)
        grip(p, "R", g + d * .150, -d, .006, fa=(.8, .4, .1))                # upright and held in the middle: else the arm hides it
        T = Matrix((x * 1.2, y * 1.2, d * long)).transposed().to_4x4()
        T.translation = g
        held(p, T)
        p.arm("L", (.045, .05, -.365), (-.55, 1, 0), fingers=(.75, -.75, -.42), back=(.25, .75, .6))
        p.r.fingers("L", (28, 38, 20), spread=3, thumb=(5, 5, 5), thumb_in=-30)
    return f


def lean(t):
    def f(p):
        PF.lean(p)
        p.head(20 + 10 * math.sin(TAU * t), 6, 4)
    return f


# ---------------------------------------------------------------- work

def cutlery(p, s, tip, d, back, length, pole=(-.45, .8, -1.2)):
    """like pinch(), but the direction `d` of the thing is given (world) and the hand is turned to suit; `back`: where the back of the hand should look (world)"""
    d, sg = Vector(d).normalized(), 1 if s == "L" else -1

    def axes(x, z):
        x = x.normalized()
        y = z.cross(x).normalized()
        return Matrix((x, y, x.cross(y))).transposed()
    R, w = axes(Vector((1, 0, 0)), Vector(back)), Vector(tip) - d * .16
    for _ in range(6):
        f, b = R.col[0], R.col[2]
        p.arm(s, w / p.k, pole, fingers=(f.x, f.y * sg, f.z), back=(b.x, b.y * sg, b.z), world=True)
        p.r.fingers(s, [(46, 46, 20), (66, 62, 34), (80, 80, 46), (86, 84, 50)], spread=0, thumb=(12, 24, 30), thumb_in=36, along=18)
        F = p.r.m("wrist." + s).to_3x3() @ p.r.hand_frame(s)
        a = (p.r.at("finger2-3." + s, "tail") + p.r.at("finger1-3." + s, "tail")) / 2
        c = (p.r.at("finger2-1." + s) + p.r.at("finger1-2." + s)) / 2 + F.col[2] * .012
        e = (a - c).normalized()
        R = axes(d, Vector(back)) @ axes(F.transposed() @ e, Vector((0, 0, 1))).transposed()
        o = a - e * .012
        w += Vector(tip) - (o + e * length)
    z = Vector((0, 0, 1)) - e * e.z
    z = z.normalized() if z.length > .1 else F.col[2]
    M = Matrix((e, z.cross(e), z)).transposed().to_4x4()
    M.translation = o
    return M


def lay(p, s, to, top, fingers, back, curl, pole=(-.5, .9, -.75), flesh=.009, **kw):
    """a hand that rests on something: arm and fingers as wished, then the wrist goes up or down until the lowest finger just touches the surface.
    `top`: height in metres, or a function of (x, y)"""
    top = top if callable(top) else (lambda x, y, h=top: h)
    w = Vector(to)
    for _ in range(5):
        p.arm(s, w / p.k, pole, fingers=fingers, back=back, world=True)
        p.r.fingers(s, curl, **kw)
        gap = 1.0
        for b in [f"finger{i}-3" for i in range(1, 6)] + [f"finger{i}-2" for i in range(2, 6)] + ["finger5-1"]:
            e = p.r.at(b + "." + s, "tail")
            gap = min(gap, e.z - top(e.x, e.y) - (flesh if b[-1] != "1" else .016))
        e = p.r.at("wrist." + s)
        gap = min(gap, e.z - top(e.x, e.y) - .026)
        w.z -= gap


def wrench(p, turn):
    """the spanner in the right hand, turning about its far end"""
    M = in_hand(p, "R")
    held(p, M)


def work(t):
    """bent over an engine or a bonnet (hands 1.0 m high, 0.55 m before him), pulls a spanner"""
    def f(p):
        w = math.sin(TAU * t)
        p.hips(-.06, 0, .035, 0, 0, 14)
        p.foot("L", .12, .12, 10), p.foot("R", -.10, -.12, -14)
        p.spine(30, 0, 4 * w)
        p.head(4, 40)
        p.arm("R", (.50 - .05 * w, -.10 - .05 * w, 1.02 + .035 * w), (-.4, 1, .1), fingers=(.80, -.60, -.15), back=(.25, .55, .8), world=True)
        thumb_grip(p, "R")
        wrench(p, w)
        p.arm("L", (.47, .16, .985), (-.4, 1, .1), fingers=(.95, -.30, -.12), back=(.1, .2, 1), world=True)
        p.r.fingers("L", (14, 20, 12), spread=5, thumb=(4, 8, 8), thumb_in=-12)
    return f


def bench(t):
    """at a workbench (0.90 m high, edge 0.33 m before him): the left hand holds a part down, the right one turns a nut with the spanner lying flat"""
    def f(p):
        w = math.sin(TAU * t)
        p.hips(-.03, 0, .012, 0, 0, 7)
        p.foot("L", .10, .12, 12), p.foot("R", -.09, -.12, -16)
        p.spine(24, 0, 3 * w)
        p.head(2, 38)
        lay(p, "L", (.44, .13, .94), .902, (.80, -.60, -.04), (-.02, .12, 1), (24, 32, 18), spread=4, thumb=(6, 14, 14), thumb_in=6)
        to = Vector((.44 - .03 * w, -.13 - .05 * w, .955))
        for _ in range(3):
            p.arm("R", to / p.k, (-.5, 1, -.35), fingers=(.86, -.50, -.10), back=(.10, .30, .95), world=True)
            thumb_grip(p, "R")
            M = in_hand(p, "R")
            to.z += .926 - M.translation.z                     # the knuckles just above the bench
        held(p, M)
    return f


def kneel(t):
    """on the right knee, working on something low (0.55 m high)"""
    def f(p):
        w = math.sin(TAU * t)
        d = p.r.joint("upperleg01.R").z - p.sole
        p.hips(0.0, 0.0, d / p.k - .515, 0, 0, 6)
        p.foot("L", .30, .13, 10)
        p.foot("R", -.36, -.10, -4, tip=62, toes=50, knee=(1, -.15, -.6))
        p.spine(22, 0, 3 * w)
        p.head(3, 28)
        p.arm("R", (.46, -.10 - .03 * w, .60 + .05 * w), (-.3, 1, -.2), fingers=(.80, -.55, -.2), back=(.3, .6, .75), world=True)
        thumb_grip(p, "R")
        wrench(p, w)
        p.arm("L", (.42, .15, .56), (-.3, 1, -.2), fingers=(.92, -.30, -.2), back=(.1, .4, .9), world=True)
        p.r.fingers("L", (22, 30, 18), spread=4, thumb=(4, 12, 12), thumb_in=-6)
    return f


# ---------------------------------------------------------------- sitting and lying

def seat(p, h=.45, tip=-2, l=(.38, .13), r=(.34, -.13)):
    d = p.r.joint("upperleg01.L").z - p.sole
    p.hips(-.03, 0.0, (d - (h + .085)) / p.k, 0, 0, tip)
    p.foot("L", *l, 10), p.foot("R", *r, -10)


def sit(t):
    """on a bench 0.45 m high, forearms on the thighs, looks around"""
    def f(p):
        w = math.sin(TAU * t)
        PF.sit(p)
        p.head(12 + 16 * w, 2 - 2 * w, 2)
    return f


def sit_b(t):
    """sitting upright, tells the neighbour on the left something"""
    def f(p):
        w = math.sin(TAU * t)
        PF.sit_up(p)
        p.head(30 + 6 * w, 1 + 3 * math.sin(2 * TAU * t), -4)
        p.arm("R", p.r.at("upperarm01.R") / p.k + Vector((.27, .05 + .03 * w, -.20 + .04 * w)), (-.4, .6, -1), fingers=(.8, .15, .30 + .2 * w), back=(.25, .55, -.8), world=True)
        p.r.fingers("R", [(8, 14, 8), (16, 22, 12), (24, 28, 16), (30, 32, 18)], spread=4, thumb=(0, 8, 8), thumb_in=-10)
    return f


def chess(t):
    """on a chair (0.54 m high) at a table 0.76 m high, edge 0.42 m before the seat: both forearms on it, one hand before the other; thinks"""
    def f(p):
        w = math.sin(TAU * t)
        seat(p, .54, tip=10, l=(.34, .15), r=(.22, -.14))
        p.spine(28 + .8 * w, 3, -4)
        p.head(2 + 2 * w, 26 + w, -3)
        lay(p, "L", (.355, .15, .80), .760, (.42, -.90, .12), (-.05, .18, 1), (12, 18, 10), pole=(-.3, 1, -.8), spread=2, flesh=.003, thumb=(-6, 6, 8), thumb_in=-22)
        pinch(p, "R", (.6475, -.0825, .872), (.80, .22, -.56), (.52, .10, .84), .014)
    return f


def watch(t):
    """on the chair of the consoles, back against the backrest: listens, two fingers at the headset, the other hand on the thigh; looks from screen to screen"""
    def f(p):
        w = math.sin(TAU * t)
        d = p.r.joint("upperleg01.L").z - p.sole
        p.hips(-.168, 0.0, (d - (.54 + .085)) / p.k, 0, 0, -6)
        p.foot("L", .33, .13, 12), p.foot("R", .25, -.12, -10)
        p.spine(4, 0, 2 * w)
        p.head(14 * w, 3)
        a, b = p.r.at("upperleg01.L"), p.r.at("lowerleg01.L")
        c = a.lerp(b, .62)
        lay(p, "L", c + Vector((-.06, .01, .14)), lambda x, y: a.z + (b.z - a.z) * (x - a.x) / (b.x - a.x) + .078 * p.k, (.97, -.22, .0), (-.05, .10, 1), (16, 22, 12), pole=(-.6, 1, -.5), spread=4, thumb=(4, 10, 10), thumb_in=-8)
        ear = p.r.m("head") @ (p.r.joint("head") + Vector((.005, -.098, .050)))
        fg = Vector((-.42, .22, .88)).normalized()
        p.arm("R", (ear - fg * .150 * p.k + Vector((0, -.022, 0)) * p.k) / p.k, (.35, 1, -.9), fingers=(fg.x, -fg.y, fg.z), back=(.25, 1, -.12), world=True)
        p.r.fingers("R", [(14, 16, 8), (16, 18, 8), (38, 46, 24), (48, 54, 28)], spread=2, thumb=(0, 14, 14), thumb_in=6)
    return f


def console(t):
    """at a desk (edge 0.43 m before the seat, 0.80 m high, rising to 0.90 m at 0.83 m; keys 0.27 m to the right, chair 0.54 m high): leaning in,
    wrists on the edge, fingers on the keys, eyes on the screen above them; now and then a look at the keys"""
    top = lambda x, y: .80 + .27 * max(0.0, min(.37, x - .46)) if x > .425 else 0.0      # noqa: E731

    def f(p):
        q = smooth(.62, .70, t) * (1 - smooth(.86, .94, t))
        seat(p, .54, tip=9, l=(.36, .12), r=(.26, -.15))
        p.spine(20, 0, -13)
        p.head(-15 + 2 * math.sin(TAU * t), 5 + 17 * q)
        for s, sg, o in (("L", 1, 0), ("R", -1, .5)):
            b = max(0, math.sin(TAU * (4 * t + o))) * (1 - .6 * q)
            c = max(0, math.sin(TAU * (4 * t + o + .3))) * (1 - .6 * q)
            to = (.455, -.215 + sg * .095 + .012 * math.sin(TAU * (t + o)), .86)
            lay(p, s, to, top, (.99, -.12, .02), (-.10, .12, 1), [(24 + 10 * b, 30, 14), (28, 30 + 8 * b, 14), (28 + 8 * c, 30, 14), (26 + 8 * c, 28, 12)],
                pole=(-.7, 1, -.6), spread=5, thumb=(8, 12, 12), thumb_in=0)
    return f


def cards(t):
    """playing cards at a table 0.735 m high: the fan in the left hand, the right one puts a card down"""
    def f(p):
        q = smooth(.45, .6, t) * (1 - smooth(.75, .92, t))
        seat(p, tip=2)
        p.spine(14 + 5 * q, 0, -2)
        p.head(-4 + 14 * smooth(.1, .2, t) * (1 - smooth(.35, .45, t)), 22 - 14 * smooth(.1, .2, t) * (1 - smooth(.35, .45, t)))
        p.arm("L", (.315, .095, .865), (-.5, 1, -.6), fingers=(.45, -.60, .66), back=(.75, .55, .05), world=True)
        p.r.fingers("L", [(48, 56, 30), (56, 62, 34), (62, 68, 36), (66, 72, 38)], spread=0, thumb=(-8, 18, 26), thumb_in=14, along=6)
        M = rot(0, -16, 12).to_4x4()
        M.translation = (p.r.at("finger2-2.L") + p.r.at("finger1-3.L")) / 2 + Vector((-.004, 0, -.002))
        held(p, M)
        a, b = Vector((.33, -.115, .800)), Vector((.50, -.03, .795))
        lay(p, "R", a.lerp(b, q), .762, (.90, -.45, -.06), (.02, .20, 1), (22, 32, 18), pole=(-.5, 1, -.8), spread=2, thumb=(5, 16, 16), thumb_in=10)
    return f


def table(t):
    """on a bench (0.45 m) at a table 0.735 m high: both forearms lie on it, one hand over the other; looks round at the others"""
    def f(p):
        w = math.sin(TAU * t)
        seat(p, tip=5, l=(.36, .13), r=(.24, -.13))
        p.spine(21 + 1.2 * w, 2, 5 * w)
        p.head(14 * w, 4 - 3 * w, 2)
        lay(p, "L", (.44, .12, .80), .762, (.50, -.86, .02), (-.05, .06, 1), (3, 8, 7), pole=(-.15, .4, -1), spread=2, flesh=.003, thumb=(-6, 6, 8), thumb_in=-22)
        lay(p, "R", (.365, -.13, .80), .762, (.50, -.86, .02), (-.05, .06, 1), (4, 9, 8), pole=(-.15, .4, -1), spread=2, flesh=.003, thumb=(-6, 6, 8), thumb_in=-22)
    return f


def mug_table(t):
    """like table, a mug in the right hand: it stands on the table, one sip in the loop"""
    def f(p):
        q = smooth(.40, .54, t) * (1 - smooth(.68, .82, t))
        seat(p, tip=5, l=(.36, .13), r=(.24, -.13))
        p.spine(19 - 7 * q, 2, 4)
        p.head(12 * (1 - q), 5 - 15 * q, 1)
        lay(p, "L", (.44, .12, .80), .762, (.50, -.86, .02), (-.05, .06, 1), (3, 8, 7), pole=(-.15, .4, -1), spread=2, flesh=.003, thumb=(-6, 6, 8), thumb_in=-22)
        held(p, sip(p, Vector((.40, -.17, .825)) * p.k, q))
    return f


def eat(t):
    """at a table 0.76 m high (edge 0.27 m before the seat, middle of the plate 0.50 m): fork to the plate, up to the mouth, chewing; the left
    forearm lies on the table beside the plate, the right one leans on the edge while the fork is down"""
    def f(p):
        q = smooth(.28, .44, t) * (1 - smooth(.54, .70, t))    # 0 at the plate, 1 at the mouth
        chew = math.sin(TAU * 5 * t) * smooth(.60, .68, t) * (1 - smooth(.95, 1, t))
        seat(p, tip=6)
        p.spine(20 + 5 * q, 0, -3)
        p.head(4 * (1 - q), 20 - 9 * q + .8 * chew, -2 * (1 - q))
        lay(p, "L", (.355, .245, .79), .760, (.93, -.36, .06), (-.08, .06, 1), (3, 8, 7), pole=(-.15, .4, -1), spread=2, flesh=.003, thumb=(-6, 6, 8), thumb_in=-22)
        mouth = p.r.m("head") @ (p.r.joint("head") + Vector((.112, 0, .012)))
        dig = .022 * math.sin(TAU * 3 * t) * (1 - q) * (t < .28)
        a = Vector((.490 + dig, -.020, .800))
        tip = a.lerp(mouth, q) + Vector((.05, -.03, 0)) * math.sin(math.pi * q)
        d = Vector((.70, .34, -.62)).lerp(Vector((-.78, .58, .22)), q)
        d = d.normalized()
        big = 1.3                                              # a fork that can be seen in the fist
        grip(p, "R", tip - d * .125 * big, d, .0065, fa=(.8, .3, -.1), pole=(-.45, .8, -1.1), bend=.92, thumb=(-12, 14, 14), into=22)      # in the loose fist, the thumb along the handle
        z = Vector((0, 0, 1)) - d * d.z
        z.normalize()
        M = (Matrix((d, z.cross(d), z)).transposed() * big).to_4x4()
        M.translation = tip - d * .125 * big
        held(p, M)
    return f


def sunbathe(t):
    """flat on the back (head to -x), hands behind the head, one knee up"""
    def f(p):
        p.hips()
        d = p.r.joint("upperleg01.L").z - p.sole
        p.hips(0, 0, (d - .115) / p.k, 0, 0, -90)
        p.foot("L", .86, .10, 14, up=.045, tip=-76, knee=(.1, .25, 1))
        p.foot("R", .40, -.13, -8, up=.0, knee=(.25, -.12, 1))
        p.spine(5 + 1.2 * math.sin(TAU * t), 0, 0)
        p.head(3, -66)
        H = p.r.at("head")
        for s, sg in (("L", 1), ("R", -1)):
            p.arm(s, (H + Vector((-.085, .105 * sg, -.035)) * p.k) / p.k, (-.25, 1, -.02), fingers=(-.1, -1, -.05), back=(0, 0, -1), world=True)
            p.r.fingers(s, (10, 14, 8), spread=2, thumb=(0, 6, 6), thumb_in=0)
        held(p, Matrix.Identity(4))                            # the towel lies on the ground
    return f


def fish(t):
    """stands at the edge with a rod, both hands on it; now and then he lifts it a little"""
    def f(p):
        w = math.sin(TAU * t)
        q = smooth(.70, .78, t) * (1 - smooth(.84, .96, t))
        stance(p, .6 * w)
        p.spine(5 - 4 * q, 0, -12)
        p.head(8 + 5 * w, 12)
        c = Vector((.15, -.09, 1.00 + .05 * q))
        d = Vector((1, .10, .42 + .16 * q + .015 * w)).normalized()
        p.hold("R", c, d, (.1, .6, -.8), (.6, -.8, -.1), r=.012)
        p.hold("L", c + d * .17, d, (.1, -.9, .3), (.3, .3, -.9), r=.009)
        x = d.cross(Vector((0, 1, 0))).normalized()
        T = Matrix((x, d.cross(x), d)).transposed().to_4x4()
        T.translation = c * p.k
        held(p, T)
    return f


# ---------------------------------------------------------------- football

def kick(t):
    """one step up to the ball, the right foot kicks (ball 0.55 m before the origin at t = .45), swings out, back to standing"""
    def f(p):
        back, hit, out = smooth(.05, .28, t) * (1 - smooth(.30, .46, t)), smooth(.30, .46, t) * (1 - smooth(.62, .9, t)), smooth(.46, .60, t) * (1 - smooth(.62, .92, t))
        go = smooth(.05, .30, t) * (1 - smooth(.72, .98, t))
        p.hips(.12 * go + .05 * hit, .025 * go, .03 + .03 * go, -14 * back + 12 * hit, 4 * go, -4 * hit + 6 * back)
        p.foot("L", .22 * go, .10, 10, up=.10 * math.sin(math.pi * smooth(.05, .28, t)) * (t < .28) + .06 * math.sin(math.pi * smooth(.72, .98, t)) * (t > .72))
        p.foot("R", -.42 * back + .52 * hit + .12 * out, -.10 + .05 * hit, -14, up=.30 * back + .05 * hit + .34 * out, tip=60 * back + 20 * hit * (1 - out) - 6 * out)
        p.spine(8 * back - 2 * hit + 4 * go, 0, 16 * back - 14 * hit)
        p.head(0, 24 - 18 * out)
        a = go
        p.arm("L", (.05 + .22 * back - .10 * hit, .08 + .26 * a, -.46 + .16 * a), (-1, .5, 0), fingers=(.3, .4 * a + .02, -1 + .5 * a), back=(.3, 1, .3))
        p.arm("R", (.05 - .22 * back + .16 * hit, .08 + .20 * a, -.47 + .10 * a), (-1, .5, 0), fingers=(.2, .3 * a + .02, -1 + .4 * a), back=(.3, 1, .3))
        p.relax("L"), p.relax("R")
    return f


def keeper(t):
    """in goal, knees bent, from one foot to the other"""
    def f(p):
        w = math.sin(TAU * t)
        p.hips(0, .05 * w, .13, 4 * w, 2 * w, 16)
        p.foot("L", .03, .24, 14, up=.05 * max(0, -w)), p.foot("R", .03, -.24, -14, up=.05 * max(0, w))
        p.spine(16, 0, 0)
        p.head(4 * w, -4)
        for s in "LR":
            p.arm(s, (.24, .16, -.27), (-.7, 1, -.4), fingers=(.70, .20, .45), back=(-.45, .25, .6))
            p.r.fingers(s, (10, 16, 10), spread=8, thumb=(0, 4, 4), thumb_in=-20)
    return f


MARCH = 1.5
# name: (poses, loops per second, metres per loop). A loop with 0 metres stays where it is.
def dj(t):
    """behind the record players (tops 1.07 m high, 0.60 m before her, 0.55 m to each side): one hand on the record, the other at the headphones, nods"""
    def f(p):
        a = TAU * 2 * t
        b = .5 - .5 * math.cos(2 * a)
        p.hips(0.0, .02 * math.sin(a), .010 + .012 * b, 0, -2 * math.sin(a))
        p.foot("L", .02, .13, 12), p.foot("R", -.02, -.13, -12)
        p.spine(9, -3, -8)
        p.head(-4, 6 + 7 * b, -6)
        lay(p, "R", (.52 + .035 * math.sin(a), -.44 + .02 * math.cos(a), 1.06), 1.015, (.93, -.30, -.10), (.08, .1, 1), (16, 20, 12), pole=(-.4, 1, -.5), spread=5, thumb=(6, 10, 10), thumb_in=-8)
        e = p.r.m("head") @ (p.r.joint("head") + Vector((.005, .098, .055)))
        p.arm("L", (e + Vector((.035, .075, -.120)) * p.k) / p.k, (-.1, 1, -.75), fingers=(-.25, -.38, .90), back=(.35, 1, .30), world=True)
        p.r.fingers("L", (20, 26, 14), spread=4, thumb=(6, 12, 12), thumb_in=-6)
    return f


def dance(t):
    """on the dance floor: hips to the side on every beat, arms low and bent"""
    def f(p):
        a = TAU * 2 * t
        w, b = math.sin(a), .5 - .5 * math.cos(2 * a)
        p.hips(0.0, .055 * w, .030 + .030 * b, 7 * math.sin(a / 2), -5 * w)
        for s, sg in (("L", 1), ("R", -1)):
            up = max(0, -sg * w)
            p.foot(s, .03 * sg, sg * .145, sg * 16, tip=11 * up)          # the ball of the foot stays on the floor
            p.shoulder(s, 4 + 6 * up)
            p.arm(s, (.23 + .05 * sg * math.sin(a / 2), .10 - .05 * w * sg, -.20 + .09 * up), (-.45, 1, -.55), fingers=(.70, -.25, .62), back=(.2, 1, 0))
            p.r.fingers(s, (34, 44, 26), spread=2, thumb=(4, 14, 14), thumb_in=6)
        p.spine(3, 4 * w, -9 * math.sin(a / 2))
        p.head(-6 * math.sin(a / 2), 2 + 5 * b, -3 * w)
    return f


# ---------------------------------------------------------------- asked for by the scenes of the crowd (FortLife)

def check(t):
    """at a driver's window (eyes 2.0 m high, 0.7 m before him): up to the driver, down to the list, ticks, nods. 6 s"""
    up = 1 - smooth(.30, .37, t) * (1 - smooth(.82, .90, t))   # 1: looks at the driver
    nod = max(0, math.sin(TAU * 5 * t)) * (t < .22)
    def f(p):
        w = math.sin(TAU * t)
        stance(p, .5 * w, -1)
        p.spine(4 - 3 * up, 2, 2)
        p.head(3 - 3 * up, 27 - 45 * up + 7 * nod)
        p.arm("L", (.235, -.045, -.225), (-.5, 1, -.8), fingers=(.70, -.72, .08), back=(.15, .10, -1))
        p.r.fingers("L", (24, 34, 20), spread=2, thumb=(0, 20, 20), thumb_in=-8)
        c = (p.r.at("finger2-1.L") + p.r.at("finger4-2.L")) / 2
        M = rot(0, -34, 6).to_4x4()
        M.translation = c + Vector((.015, -.045, .030)) * p.k
        held(p, M)
        tick = (1 - up) * math.sin(TAU * 6 * t)
        q = M @ Vector((.05 - .10 * smooth(.35, .8, t) * (1 - up), -.03 + .03 * tick, .02 + .02 * max(0, tick)))
        p.arm("R", (q - Vector((.085, .070, -.045)) * p.k) / p.k, (-.5, 1, -.8), fingers=(.75, -.60, -.30), back=(.3, .5, .8), world=True)
        p.r.fingers("R", (40, 50, 30), spread=0, thumb=(5, 22, 22), thumb_in=20, along=22)
    return f


def wave_through(t):
    """a little aside, the right arm sweeps past the chest to his left, twice in the loop: drive on"""
    def f(p):
        a = (2 * t) % 1
        q = smooth(.05, .50, a) * (1 - smooth(.60, .98, a))
        stance(p, .5 * math.sin(TAU * t), -1, turn=8)
        p.spine(-1, 0, -8 + 22 * q)
        p.head(6 + 26 * q, 0)
        p.arm("R", (.33 - .02 * q, .13 - .42 * q, -.13 + .05 * math.sin(math.pi * q)), (-.35, 1, -.45), fingers=(.80 - .55 * q, .25 - 1.15 * q, .18), back=(.55 * q, .55, .75 - .3 * q))
        p.r.fingers("R", (8, 12, 8), spread=2, thumb=(0, 8, 8), thumb_in=0, along=12)
        p.hang("L", .03, .045)
    return f


def engine(t):
    """bent over the edge of a bonnet (1.15 m high, 0.45 m before him), both hands inside; once in the loop he wipes his brow"""
    q = smooth(.62, .70, t) * (1 - smooth(.86, .94, t))
    def f(p):
        w = math.sin(TAU * 4 * t) * (1 - q)
        p.hips(-.05, .0, .012, 0, 0, 12 - 5 * q)
        p.foot("L", .10, .13, 12), p.foot("R", -.10, -.13, -14)
        p.spine(26 - 14 * q, 0, 3 * w)
        p.head(3, 30 - 24 * q)
        a = Vector((.60 + .02 * w, .13, 1.10 + .02 * w))
        p.arm("L", a, (-.35, 1, .25), fingers=(.80, -.35, -.50), back=(.45, .25, .85), world=True)
        p.r.fingers("L", (26, 34, 20), spread=3, thumb=(4, 14, 14), thumb_in=4)
        b = Vector((.60 - .03 * w, -.12 - .02 * w, 1.10))
        fr = Vector((.80, -.35, -.50)).lerp(Vector((.15, -.85, .45)), q)          # the arm mirrors y for the right side
        c = (brow(p, "R") - Vector((fr.x, -fr.y, fr.z)).normalized() * .11 * p.k + Vector((.035, 0, .03)) * p.k) / p.k
        p.arm("R", b.lerp(c, q), (-.35, 1, .25 - .9 * q), fingers=tuple(fr), back=(.45 - .2 * q, .25, .85), world=True)
        thumb_grip(p, "R")
        held(p, in_hand(p, "R"))
    return f


def hand_over(t):
    """holds a spanner (or an empty hand) out to somebody 1.2 m before him, 1.2 m high, nods, takes it back a little and holds it out again"""
    q = smooth(.05, .22, t) * (1 - smooth(.70, .88, t))
    def f(p):
        w = math.sin(TAU * t)
        p.hips(.015 * q, -.028, .012, 6 * q, -4)
        p.foot("R", .10 * 1.0, -.095, -8), p.foot("L", -.09, .125, 20)
        p.spine(2 + 7 * q, 0, 11 * q)
        p.head(-6 * q + 2 * w, 3 + 5 * max(0, math.sin(2 * TAU * (t - .1))) * q)
        g = Vector((.33, -.17, 1.05)).lerp(Vector((.60, -.05, 1.19)), q)
        p.arm("R", g, (-.5, .7, -1.0), fingers=(.90, -.28, .22), back=(.20, .85, -.45), world=True)
        thumb_grip(p, "R", .80)
        held(p, in_hand(p, "R"))
        p.hang("L", .05, .0)
    return f


def rope(t):
    """both hands on a taut line that comes towards him 0.98 m high, leaning back; a pull, a rest, a pull"""
    def f(p):
        w = .5 - .5 * math.cos(TAU * t)
        p.hips(-.10 - .035 * w, 0, .055 + .012 * w, 0, 0, -9)
        p.foot("L", .23, .10, 8), p.foot("R", -.02, -.13, -30)
        p.spine(-7 - 4 * w, 0, -10)
        p.head(8, 7)
        x = -.05 * w
        for s, at, thumb in (("L", .47, 1), ("R", .20, 1)):
            grip(p, s, (at + x, -.03, .98), (1, 0, 0), .013, fa=(.6, -.5 if s == "L" else .5, .0), pole=(-.5, .9, -.9), bend=.80)
    return f


def arms_crossed(p):
    p.arm("L", (.195, -.185, -.255), (-.35, 1, -.75), fingers=(-.12, -.95, .28), back=(1, .15, .1))
    p.r.fingers("L", (12, 18, 12), spread=1, thumb=(4, 8, 8), thumb_in=4)
    p.arm("R", (.255, -.165, -.235), (-.35, 1, -.75), fingers=(-.10, -.97, .20), back=(1, .1, .1))
    p.r.fingers("R", (14, 22, 14), spread=1, thumb=(4, 8, 8), thumb_in=4)


def lean_wall(t):
    """the back at a wall 0.25 m behind him, arms crossed, the right sole against the wall"""
    def f(p):
        w = math.sin(TAU * t)
        p.hips(-.105, .02, .022, 0, 2, -7)
        p.foot("L", .10, .07, 10)
        p.foot("R", -.115, -.085, -8, up=.30, tip=62, knee=(1, -.15, .2))
        p.spine(5 + .6 * math.sin(2 * TAU * t), -1, 0)
        p.head(16 * w, 5, 3)
        arms_crossed(p)
    return f


def smoke(t):
    """a break: weight on one leg, now and then the right hand goes to the mouth"""
    q = smooth(.30, .40, t) * (1 - smooth(.52, .64, t))
    def f(p):
        w = math.sin(TAU * t)
        stance(p, w)
        p.spine(0 - 2 * q, -3, 3)
        p.head(12 * w * (1 - q), 2 - 10 * smooth(.62, .70, t) * (1 - smooth(.78, .9, t)), 0)
        m = p.r.m("head") @ (p.r.joint("head") + Vector((.118, -.012, .018)))
        fg = Vector((.30, .70, .62)).normalized()
        at = m - Vector((fg.x, fg.y, fg.z)) * .165 * p.k
        lo = p.r.at("upperarm01.R") + Vector((.20, .02, -.42)) * p.k
        f0 = Vector((.80, .25, -.35)).lerp(fg, q)
        p.arm("R", lo.lerp(at, q) / p.k, (-.45, 1, -.9), fingers=(f0.x, -f0.y, f0.z), back=(.45, .8, .35), world=True)
        p.r.fingers("R", [(16, 22, 12), (18, 24, 14), (44, 56, 30), (52, 62, 34)], spread=2, thumb=(4, 20, 20), thumb_in=14)
        PF.pocket(p, "L")
    return f


def tray_arms(p):
    for s in "LR":
        p.arm(s, (.27, .030, -.300), (-1, .6, -.4), fingers=(.97, -.22, .05), back=(.05, .20, -1))
        p.r.fingers(s, (10, 14, 8), spread=3, thumb=(-6, 8, 8), thumb_in=-22)
    a = (p.r.at("finger2-2.L") + p.r.at("finger2-2.R")) / 2
    M = Matrix.Identity(4)
    M.translation = a + Vector((.02, 0, .018))
    held(p, M)


def tray(t):
    """in the queue of the canteen with a tray"""
    def f(p):
        w = math.sin(TAU * t)
        stance(p, w)
        p.spine(-3, -3, 2 * w)
        p.head(14 * w, 6)
        tray_arms(p)
    return f


def tray_walk(t):
    def f(p):
        legs(p, t, WALK, lift=.08, yaw=3, low=.032)
        p.spine(-3, 0, 2 * math.cos(TAU * t))
        p.head(0, 10)
        tray_arms(p)
    return f


def marshal(t):
    """both arms up, the forearms beckon the aircraft closer"""
    def f(p):
        w = .5 - .5 * math.cos(TAU * 2 * t)
        p.hips(0.0, 0.0, .008)
        p.foot("L", 0, .135, 12), p.foot("R", 0, -.135, -12)
        p.spine(-3, 0, 0)
        p.head(0, -6)
        for s in "LR":
            p.shoulder(s, 10)
            a = math.radians(12 + 62 * w)
            e = Vector((.06, .265, .06))                       # elbow beside the shoulder, the forearm swings from straight up towards the head
            p.arm(s, e + Vector((.05, -.26 * math.sin(a) * .75, .26 * math.cos(a))), (0, 1, -.35), fingers=(.10, -math.sin(a), math.cos(a)), back=(.1, math.cos(a), math.sin(a)))
            p.r.fingers(s, (4, 8, 5), spread=1, thumb=(0, 6, 6), thumb_in=2, along=14)
    return f


def hose(t):
    """holds a thick hose at the hip, the left hand before the right one"""
    def f(p):
        w = math.sin(TAU * t)
        p.hips(0, .012, .016, -14, 2)
        p.foot("L", .16, .10, 6), p.foot("R", -.10, -.13, -26)
        p.spine(5, 0, 2 * w)
        p.head(12 + 5 * w, 12)
        p.arm("L", (.33, .0, -.36), (-.7, 1, -.5), fingers=(.35, -.90, .10), back=(.30, .15, -1))
        p.arm("R", (.10, .085, -.41), (-1, .8, -.1), fingers=(.55, -.60, -.35), back=(.35, 1, -.2))
        for s in "LR":
            p.r.fingers(s, (44, 56, 32), spread=0, thumb=(6, 22, 24), thumb_in=18)
    return f


def helm(t):
    """at a wheel (its middle 1.05 m high, 0.4 m before him, 0.28 m across): small corrections"""
    def f(p):
        a = math.radians(16 * math.sin(TAU * t) + 6 * math.sin(TAU * 3 * t))
        p.hips(0, 0, .014)
        p.foot("L", .04, .16, 14), p.foot("R", 0, -.16, -14)
        p.spine(3, 0, 0)
        p.head(9 * math.sin(TAU * t + .6), 1)
        for s, sg in (("L", 1), ("R", -1)):
            b = a if sg > 0 else a + math.pi
            y, z = .28 * math.cos(b), .28 * math.sin(b)
            p.arm(s, Vector((.40 - .085, y + sg * .015, 1.05 + z - .02)) / p.k, (-.6, 1, -.7), fingers=(.80, -.45, .25), back=(.15, .75, .60), world=True)
            p.r.fingers(s, (46, 60, 34), spread=1, thumb=(6, 24, 26), thumb_in=20)
    return f


CLIPS = {
    "stand": (loop(idle, 8), .13, 0),
    "walk": (loop(walk, 16), 1.4 / WALK, WALK),
    "run": (loop(run, 16), 4.0 / RUN, RUN),
    "march": (loop(march, 16), 1.4 / MARCH, MARCH),
    "carry_walk": (loop(carry, 16), 1.2 / WALK, WALK),
    "guard": (loop(ease, 8), .10, 0),
    "salute": (loop(salute, 2), .3, 0),
    "wave": (loop(wave, 16), .55, 0),
    "welcome": (loop(welcome, 8), .28, 0),
    "look_up": (loop(look_up, 8), .12, 0),
    "point_up": (loop(point_up, 8), .16, 0),
    "talk": (loop(talk, 12), .22, 0),
    "listen": (loop(listen, 16), .15, 0),
    "pockets": (loop(pockets, 8), .10, 0),
    "mug": (loop(mug, 16), .09, 0),
    "clipboard": (loop(clipboard, 8), .30, 0),
    "binoculars": (loop(binoculars, 8), .07, 0),
    "cheer": (loop(cheer, 12), .8, 0),
    "stir": (loop(stir, 16), .35, 0),
    "lean": (loop(lean, 8), .10, 0),
    "work": (loop(work, 8), .55, 0),
    "kneel": (loop(kneel, 8), .5, 0),
    "sit": (loop(sit, 8), .09, 0),
    "sit_talk": (loop(sit_b, 8), .20, 0),
    "console": (loop(console, 24), .16, 0),
    "cards": (loop(cards, 16), .11, 0),
    "sunbathe": (loop(sunbathe, 4), .2, 0),
    "kick": (loop(kick, 24), .75, 0),
    "fish": (loop(fish, 24), .07, 0),
    "keeper": (loop(keeper, 8), .8, 0),
    "eat": (loop(eat, 24), .14, 0),
    "dance": (loop(dance, 16), 1.0, 0),
    "dj": (loop(dj, 16), 1.0, 0),
    "check": (loop(check, 24), .165, 0),
    "wave_through": (loop(wave_through, 24), .33, 0),
    "engine": (loop(engine, 24), .12, 0),
    "lean_wall": (loop(lean_wall, 8), .09, 0),
    "smoke": (loop(smoke, 20), .10, 0),
    "tray": (loop(tray, 8), .12, 0),
    "tray_walk": (loop(tray_walk, 16), 1.2 / WALK, WALK),
    "marshal": (loop(marshal, 16), .45, 0),
    "hose": (loop(hose, 8), .10, 0),
    "helm": (loop(helm, 12), .16, 0),
    "bench": (loop(bench, 8), .55, 0),
    "chess": (loop(chess, 4), .10, 0),
    "run_easy": (loop(jog, 16), 3.2 / RUN, RUN),
    "run_fast": (loop(sprint, 16), 5.0 / RUN, RUN),
    "table": (loop(table, 8), .10, 0),
    "watch": (loop(watch, 8), .09, 0),
    "mug_table": (loop(mug_table, 8), .09, 0),
    "pass": (loop(hand_over, 8), .10, 0),
    "rope": (loop(rope, 8), .10, 0),
    "flag": (loop(surrender, 16), .5, 0),
    "run_pan": (loop(run_pan, 16), 3.4 / RUN, RUN),
}


# ---------------------------------------------------------------- faces
# per clip: f(p, t) -> (what the eyes look at, mouth, visitor). The first is a point in front of the figure (metres), or two degrees (left, down)
# in the head, or None (straight on). mouth: 0..1 talks, below 0 chews, 1 + x stays open by x. visitor: 0..1 how readily the eyes go to
# somebody who comes close; below 0 the lids are that far shut.

def _hands(p):
    return (p.r.at("finger3-1.L") + p.r.at("finger3-1.R")) / 2


def _held(p, d=(0, 0, 0)):
    return p.held @ Vector(d) if p.held is not None else _hands(p)


def _eat(p, t):
    if t < .30 or t > .97:
        return (.50, -.02, .79), 0, 0
    if t < .58:
        return (1.44, .80, 1.20), 1.55 * (.40 < t) * (t < .54), .5      # the partner sits across, one seat on
    return (1.44, .80, 1.20), -.55, .8


AHEAD, PARTNER = (6, 0, 1.45), (1.35, 0, 1.58)
FACE = {
    "stand": lambda p, t: ((0, 1), 0, 1), "guard": lambda p, t: ((0, 0), 0, 1), "lean": lambda p, t: ((0, 0), 0, 1), "lean_wall": lambda p, t: ((0, 0), 0, 1),
    "pockets": lambda p, t: ((0, 1), 0, 1), "smoke": lambda p, t: ((0, 0), 0, .8), "tray": lambda p, t: (AHEAD, 0, .8), "sit": lambda p, t: ((0, 2), 0, 1),
    "walk": lambda p, t: (AHEAD, 0, .8), "carry_walk": lambda p, t: ((4, 0, .4), 0, .5), "tray_walk": lambda p, t: ((4, 0, .6), 0, .5), "run": lambda p, t: (AHEAD, 1.18, 0), "run_easy": lambda p, t: (AHEAD, 1.10, .5), "run_fast": lambda p, t: ((5, 0, .8), 1.30, 0), "table": lambda p, t: ((0, 2), 0, 1),
    "march": lambda p, t: (AHEAD, 0, 0), "salute": lambda p, t: (AHEAD, 0, .4), "wave": lambda p, t: ((4, 0, 1.6), .25, 1), "welcome": lambda p, t: (PARTNER, .7, 1),
    "talk": lambda p, t: (PARTNER if t < .75 else (1.2, .5, 1.2), .8, .5), "listen": lambda p, t: (PARTNER, 0, .6),
    "sit_talk": lambda p, t: ((1.0, .75, 1.2) if t < .7 else (1.44, 0, 1.2), .75, .4),
    "look_up": lambda p, t: ((0, -14), 1.12, 0), "point_up": lambda p, t: ((4, -14), .35, 0), "mug": lambda p, t: ((0, 18) if .42 < t < .72 else (0, 2), 0, .8 * (not .42 < t < .72)),
    "clipboard": lambda p, t: (_held(p), 0, .5), "check": lambda p, t: ((.7, 0, 2.0), .6, 0) if t < .32 or t > .88 else (_held(p), 0, 0),
    "binoculars": lambda p, t: ((0, 0), 0, 0), "cheer": lambda p, t: ((8, 0, 1.9), 1.75, 0), "stir": lambda p, t: ((.63, .02, 1.22), 0, .5),
    "flag": lambda p, t: ((9, 0, 3.0), .5, .3), "run_pan": lambda p, t: (AHEAD, 1.5, 0),
    "work": lambda p, t: (_held(p, (.10, 0, 0)), 0, .3), "bench": lambda p, t: (_hands(p), 0, .4), "kneel": lambda p, t: (_held(p, (.10, 0, 0)), 0, .3), "engine": lambda p, t: (_hands(p) if t < .62 or t > .94 else (0, 0), 0, .2),
    "mug_table": lambda p, t: ((0, 18) if .46 < t < .76 else (1.44, .5, 1.20), 0, .7 * (not .46 < t < .76)),
    "pass": lambda p, t: (PARTNER if .15 < t < .8 else _held(p), .6 * (.25 < t < .5), .4), "rope": lambda p, t: ((6, 0, 1.0), 0, .3),
    "watch": lambda p, t: ((1.0, -.35 + .7 * smooth(.2, .8, .5 - .5 * math.cos(TAU * t)), 1.15), 0, .35),
    "console": lambda p, t: ((.60, -.22, .86) if .62 < t < .94 else (1.0, -.05 + .5 * (t < .3), 1.18), 0, .35),
    "cards": lambda p, t: ((_held(p) if .12 < t < .45 else (.50, -.03, .76) if .45 < t < .8 else (1.44, 0, 1.20)), .5 * (t > .82 or t < .08), .4),
    "eat": _eat, "chess": lambda p, t: ((.55, .10 - .2 * (t > .4), .78), 0, .3), "sunbathe": lambda p, t: ((0, 0), 0, -1),
    "kick": lambda p, t: ((.6 + 9 * smooth(.46, .6, t), 0, .11), 0, 0), "keeper": lambda p, t: ((7, 0, .2), 0, 0), "fish": lambda p, t: ((5, .5, -.6), 0, .7),
    "dance": lambda p, t: ((0, 0), 1.10, .6), "dj": lambda p, t: ((.52, -.44, 1.02) if t < .6 else AHEAD, 0, .6), "wave_through": lambda p, t: ((3, 0, 1.5), .2, .4),
    "marshal": lambda p, t: ((12, 0, 3.0), 0, 0), "hose": lambda p, t: ((4, .8, 0), 0, .5), "helm": lambda p, t: ((30, 0, 1.4), 0, .5),
}


def face(name, p, t, eyes):
    """(left, down) in radians, mouth, visitor for the pose `p` is in; eyes: middle between the eyeballs in the rest pose, relative to the joint of the head"""
    at, mouth, visitor = FACE.get(name, lambda p, t: (None, 0, .5))(p, t)
    if at is None:
        return 0.0, 0.0, mouth, visitor
    if len(at) == 2:
        return math.radians(at[0]), math.radians(at[1]), mouth, visitor
    M = p.r.m("head")
    d = M.to_3x3().inverted() @ (Vector(at) - M @ (p.r.joint("head") + Vector(eyes)))
    lim = lambda v, a: max(-math.radians(a), min(math.radians(a), v))      # noqa: E731
    return lim(math.atan2(d.y, d.x), 30), lim(-math.atan2(d.z, math.hypot(d.x, d.y)), 24), mouth, visitor


# the fight on foot has its clips in a file of its own; always last, so that the rows of all others stay
import fort_people_foot as FOOT  # noqa: E402

CLIPS.update(FOOT.CLIPS)
FACE.update(FOOT.FACE)
