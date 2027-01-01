"""Crawler machines and a road roller: bulldozer, tank (also as a monument), excavator, tracked carrier. Tracks: belt(), track()."""
import math
import os

import bpy

from kit import (BLACKP, BURLAP, CAMO, CANVAS, CAST, CONC, CORR, CORRG, DARK, EARTH, GLASS, GREY, LAMP, LAMPO, LAMPR, OLIVE, PANE, PLASTIC, RED, RUBBER, S, STEEL, TAN, TREAD, V, WHITE, WOOD, YELLOW, inset, model, rect, soften)
from vehicles_lorry import scuff
from vehicles_wheeled import dents, lens, stamp

LINK = S("steel", (.150, .132, .112), wear=.9)
CHROME = S("steel", (.90, .90, .88), wear=0)
IRON = S("rust", (.17, .145, .12), wear=.3)
BRASS = S("steel", (.78, .53, .17), wear=0, scale=3)
LEATHER = S("plastic", (.10, .052, .028), wear=0)
STONE = CAST.but(wear=.4)
GAP = BLACKP.but(shade=.35, wear=0)
cast = lambda st: st.but(sl="cast", scale=.27)                             # cast steel: fine pores under the paint      # noqa: E731
FRAME = S("painted_wood", (.50, .46, .34), wear=0)
GREEN = S("plastic", (.065, .13, .030), wear=0)
ROPE = S("burlap", (.55, .47, .32), wear=0)
DOZER = YELLOW.but(wear=.8)
STRAP = S("canvas", (.36, .29, .17), wear=0)


# ------------------------------------------------------------ tracks
def belt(wheels, n=None, pitch=.15):
    """closed line round wheels (x, z, radius[, sag of the run to the next one]), counter-clockwise with x to the right and z up, as
    points at equal distances. A wheel inside of the line (a return roller on a sagging run) only supports it"""
    m, N = len(wheels), []
    for i in range(m):
        a, b = wheels[i], wheels[(i + 1) % m]
        dx, dz = b[0] - a[0], b[1] - a[1]
        N.append(math.atan2(dz, dx) - math.acos(max(-1, min(1, (a[2] - b[2]) / math.hypot(dx, dz)))))
    P = []
    for i, w in enumerate(wheels):
        a0, a1, sag = N[i - 1], N[i], w[3] if len(w) > 3 else 0
        turn = (a1 - a0) % (2 * math.pi)
        if turn > math.pi * 1.5:
            a0 = a1 = a0 + (turn - 2 * math.pi) / 2
            turn = 0
        k = max(1, int(turn / .12)) if turn else 0
        P += [(w[0] + w[2] * math.cos(a0 + turn * j / max(1, k)), w[1] + w[2] * math.sin(a0 + turn * j / max(1, k))) for j in range(k + 1)]
        q = wheels[(i + 1) % m]
        e = (q[0] + q[2] * math.cos(a1), q[1] + q[2] * math.sin(a1))
        s = P[-1]
        P += [(s[0] + (e[0] - s[0]) * j / 10, s[1] + (e[1] - s[1]) * j / 10 - sag * 4 * (j / 10) * (1 - j / 10)) for j in range(1, 10)]
    run = [0.0]
    for i in range(len(P)):
        run.append(run[-1] + math.dist(P[i], P[(i + 1) % len(P)]))
    n = n or round(run[-1] / pitch)
    out, j = [], 0
    for i in range(n):
        d = run[-1] * i / n
        while run[j + 1] < d:
            j += 1
        f = (d - run[j]) / max(1e-9, run[j + 1] - run[j])
        a, b = P[j], P[(j + 1) % len(P)]
        out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))
    return out


def track(t, y, w, wheels, pitch=.165, rail=.07, high=.05, kind="dozer", st=LINK):
    """track of width w round wheels (as for belt(), radius without the chain), its middle at y. rail: depth of the chain inside the shoes,
    high: height of the bars outside. kind: dozer = flat shoes with one bar, tank = cast links with guide horns,
    heavy = the same, thick, with a horn on every link"""
    W = [(q[0], q[1], q[2] + rail, *q[3:]) for q in wheels]
    if t.lod:                                              # one skin with notches instead of links
        P = belt(W, None if t.lod == 1 else 26, pitch)
        if t.lod == 1:
            P = [(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f) for a, b in zip(P, P[1:] + P[:1]) for f in (0, .35)]
        R = []
        for i, p in enumerate(P):
            a, b = P[i - 1], P[(i + 1) % len(P)]
            L = math.dist(a, b)
            o = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
            h = high if t.lod == 1 and i % 2 == 0 else .02 if t.lod == 1 else high * .7
            R.append([(p[0] + o[0] * k, yy, p[1] + o[1] * k) for k, yy in ((h, y - w / 2), (h, y + w / 2), (-rail * .5, y + w / 2), (-rail * .5, y - w / 2))])
        t.loft(R + R[:1], st, caps=(False, False), smooth=30 if t.lod == 1 else 50)
        return
    P = belt(W, None, pitch)
    p = math.dist(P[0], P[1])
    tip = STEEL.but(col=(.34, .30, .25))
    for i, a in enumerate(P):
        b = P[(i + 1) % len(P)]
        with t.on(((a[0] + b[0]) / 2, y, (a[1] + b[1]) / 2), (b[0] - a[0], 0, b[1] - a[1]), (0, -1, 0)):
            h = w / 2
            if kind == "dozer":
                t.prism([(-.50 * p, 0), (.47 * p, 0), (.53 * p, .012), (.50 * p, .020), (-.30 * p, .020), (-.36 * p, high * .9), (-.39 * p, high), (-.46 * p, high), (-.50 * p, .016)], -h, h, st, e=0)
                t.box(-.465 * p, -.385 * p, -h + .004, h - .004, high, high + .003, tip, e=0, skip="b")
                for s in (-1, 1):
                    t.box(-.56 * p, .56 * p, s * .075 - .016, s * .075 + .016, -rail, 0, st, e=0, skip="t")
                with t.at(0, 0, .018):
                    rivets(t, [(.10 * p, yy) for yy in (-.075, .075)], .015, STEEL)
            else:
                big = kind == "heavy"
                t.prism([(-.47 * p, -.012), (.47 * p, -.012), (.42 * p, .020), (-.42 * p, .020)] if not big else [(-.47 * p, -.034), (.47 * p, -.034), (.47 * p, .006), (.40 * p, .024), (-.40 * p, .024), (-.47 * p, .006)], -h + .012, h - .012, st, e=0)
                for s in (-1, 1):                          # two bars, set off against each other like a waffle
                    a_, b_ = sorted((s * h * .96, s * h * .12))
                    q = [[(-.30 * p, yy, .02), (.30 * p, yy, .02), (.17 * p, yy, high), (-.17 * p, yy, high)] for yy in (a_, b_)]
                    t.begin()
                    for f in ((q[0], q[1][::-1])[s < 0], [q[0][1], q[1][1], q[1][2], q[0][2]], [q[1][0], q[0][0], q[0][3], q[1][3]], [q[0][3], q[0][2], q[1][2], q[1][3]]):
                        t.poly(f, st)
                    t.end()
                    if big and s > 0:                      # the connectors on the side of the hull are never seen
                        continue
                    t.box(-.60 * p, -.40 * p, s * (h - .016) - .016, s * (h - .016) + .016, -.040 if big else -.022, .030 if big else .024, tip, e=0, skip="bx-x+")
                if big:
                    t.prism([(-.36 * p, -.03), (-.13 * p, -rail - .075), (.13 * p, -rail - .075), (.36 * p, -.03)], -.018, .018, st, e=0)
                elif i % 2:
                    t.prism([(-.30 * p, -.01), (-.10 * p, -rail - .045), (.10 * p, -rail - .045), (.30 * p, -.01)], -.016, .016, st, e=0)


def disc(t, x, y, z, r, w, st, tyre=0, holes=0, bolts=6, rim=None, sides=18):
    """road wheel, its face towards +y: dished disc with hub, rubber tyre of thickness tyre, holes as dark insets, rim: another colour for its rim"""
    h, q = w / 2, r - tyre
    with t.at(x, y, z):
        if tyre:
            t.turn([(r, -h * .8), (r, h * .7), (r * .97, h), (q * .91, h * .86)], RUBBER, sides, axis="y", caps=False, smooth=40)
        k = q
        t.turn([(k, -h * .9), (k * .92, h * .96), (k * .84, h * .30), (k * .44, h * .52), (k * .38, h * .95), (k * .24, h * 1.05), (k * .20, h * 1.45), (0, h * 1.5)], st, sides - 2, axis="y", caps=False, smooth=32, sts=[st] + [rim or st] * 2 + [st] * 5)
        b, n = (-h * .8, sides) if tyre else (-h * .9, sides - 2)     # flat back, shared by wheel and tyre
        m = t.seg(n)
        t.poly([(r * math.sin(2 * math.pi * i / m), b, r * math.cos(2 * math.pi * i / m)) for i in range(m)][::-1], st)
        if t.lod == 0:
            for i in range(bolts):
                a = 2 * math.pi * i / bolts
                with t.on((k * .31 * math.sin(a), h * .98, k * .31 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                    rivets(t, [(0, 0)], k * .035 + .005, STEEL)
            for i in range(holes):
                a = 2 * math.pi * (i + .5) / holes
                with t.on((k * .63 * math.sin(a), h * .43, k * .63 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                    t.turn([(k * .125, 0), (k * .105, .012), (0, .0121)], st, 6, caps=False, smooth=30, sts=[st, BLACKP.but(shade=.35)])


def sprocket(t, x, y, z, r, st, teeth=13, gap=.0, th=.035, hub=.42, deep=.055):
    """toothed drive wheel (two rings with a gap between them, if given), face towards +y"""
    o = []
    n = teeth if t.lod < 2 else 0
    for i in range(n):
        for f, q in ((-.34, r - deep), (-.15, r), (.15, r), (.34, r - deep)):
            a = 2 * math.pi * (i + f) / n
            o.append((q * math.cos(a), q * math.sin(a)))
    o = o or [(r * .95 * math.cos(a * .5236), r * .95 * math.sin(a * .5236)) for a in range(12)]
    k = 5 if t.lod == 0 else 0
    cut = [soften([((r - deep) * f * math.cos(a), (r - deep) * f * math.sin(a)) for f, a in ((.55, c - .24), (.84, c - .36), (.86, c), (.84, c + .36), (.55, c + .24))], .03, 1) for c in [2 * math.pi * (i + .5) / k for i in range(k)]] if k else []
    for yy in ((-gap / 2, gap / 2) if gap else (0,)):
        with t.on((x, y + yy, z), (1, 0, 0), (0, 0, -1)):
            t.plate(o, th, st, e=.005 if yy == gap / 2 else 0, z=-th / 2, holes=cut if yy == gap / 2 else (), back=False)
    h = gap / 2 + th / 2
    with t.at(x, y, z):
        t.turn([(0, -h - .05), (r * hub, -h - .05), (r * hub, h + .02), (r * hub * .9, h + .045), (r * hub * .6, h + .055), (r * hub * .5, h + .10), (0, h + .11)], st, 20, axis="y", caps=False, smooth=35)
        if t.lod == 0:
            for i in range(6):
                a = 2 * math.pi * i / 6
                with t.on((r * hub * .76 * math.sin(a), h + .048, r * hub * .76 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                    t.turn([(.014, 0), (.012, .013)], STEEL, 6, smooth=0)


# ------------------------------------------------------------ shared parts
def rivets(t, P, r, st):
    """round heads at points of the plane z = 0 of the frame, without a back (fewer triangles than bolts)"""
    for x, y in P if t.lod == 0 else ():
        with t.at(x, y, 0):
            t.turn([(r, 0), (0, r * .75)], st, 5, caps=False, smooth=89)


def weld(t, P, r, st, step=.055, closed=False):
    """welding bead along the points: its thickness swells and shrinks with every drop"""
    if t.lod:
        return
    Q, P = [], [V(p) for p in P] + ([V(P[0])] if closed else [])
    for a, b in zip(P, P[1:]):
        n = max(1, round((b - a).length / step))
        Q += [a.lerp(b, i / n) for i in range(n)]
    Q.append(P[-1])
    t.tube(Q, [r * (1 if i % 2 else .66) for i in range(len(Q))], st, 4, caps=False)


def ram(t, a, b, r, st, out=.42, pin=1.5, hoses=True):
    """hydraulic cylinder from the eye a to the eye of its rod b; out: share of the length that is bare rod"""
    A, B = V(a), V(b)
    u, L = (B - A).normalized(), (B - A).length
    m = A + u * L * (1 - out)
    t.rod(A + u * r * .5, m, r, st, 14, e=.006)
    t.rod(m - u * r * .9, m + u * .012, r * 1.14, st, 14, e=.005)
    t.rod(m, B - u * r * .3, r * .52, CHROME, 12)
    for p in (A, B):
        t.rod(p - V((0, r * .85, 0)), p + V((0, r * .85, 0)), r * .92, st, 12, e=.005)
        t.rod(p - V((0, r * pin, 0)), p + V((0, r * pin, 0)), r * .42, STEEL, 9)
    if hoses and t.lod == 0:
        s = V((0, 1, 0)).cross(u).normalized()
        s = s if s.z > 0 else -s
        for e, k in ((A + u * r * 2, .3), (m - u * r * 1.8, -.3)):
            t.tube([e + s * r * .9, e + s * r * 1.5, e + s * r * 1.5 + (A - e) * .6 + V((0, k * r, 0)), A + s * r * 1.9 - u * .05 + V((0, k * r, 0))], .010, RUBBER, 6, bend=.03)


def seat(t, x, y, z, st=LEATHER, w=.50, arms=False):
    """driver's seat on a base, its cushion .45 above z"""
    with t.at(x, y, z):
        t.box(-.18, .20, -w * .36, w * .36, 0, .30, DARK, e=.02)
        t.box(-.22, .27, -w / 2, w / 2, .30, .45, st, e=.05)
        with t.at(-.22, 0, .42, pitch=-12):
            t.box(-.07, .06, -w / 2, w / 2, 0, .50, st, e=.05)
            t.box(-.09, -.065, -w * .4, w * .4, .05, .42, DARK, e=.01)
        if arms:
            for s in t.sides():
                t.tube([(-.24, w / 2 + .03, .40), (-.24, w / 2 + .03, .66), (.14, w / 2 + .03, .66)], .018, BLACKP, 7, bend=.05)


def lever(t, a, b, knob=BLACKP, r=.009):
    t.rod(a, b, r, STEEL, 6)
    t.ball(b, r * 2.9, knob, 8)


def hood(t, X, st, caps=(False, True), smooth=40):
    """rounded bonnet through the sections (x, half width, bottom, top, corner radius, crown)"""
    R = []
    for x, w, z0, z1, rr, lift in X:
        A = ((15, 30, 45, 60, 75, 90), (30, 60, 90), (45, 90))[t.lod]
        q = [(-w, z0), (w, z0), (w, z1 - rr)] + [(w - rr + rr * math.cos(math.radians(a)), z1 - rr + rr * math.sin(math.radians(a))) for a in A]
        n = (6, 3, 2)[t.lod]
        c = [((w - rr) * (1 - 2 * i / n), z1 + lift * (1 - (1 - 2 * i / n) ** 2)) for i in range(1, n)]
        R.append([(x, y, z) for y, z in q + c + [(-a, b) for a, b in reversed(q[2:])]])
    t.loft(R, st, caps=caps, smooth=smooth)


def louvres(t, n, x0, dx, y0, y1, st, deep=.022):
    """pressed slits in the plane of the frame"""
    for i in range(n if t.lod == 0 else 0):
        x = x0 + i * dx
        t.grid(lambda u, v: (x + dx * .6 * u, y0 + (y1 - y0) * v, .002 + deep * math.sin(math.pi * min(1, u * 1.15)) * (1 - abs(2 * v - 1) ** 6)), 3, 4, st)
        t.box(x + dx * .55, x + dx * .62, y0 + .01, y1 - .01, .0, .005, BLACKP.but(shade=.3), e=0)


def lamp(t, x, y, z, r=.10, st=OLIVE, yaw=0, pitch=0, foot=.10, guard=False):
    """round head lamp on a stalk that stands foot below its middle"""
    with t.at(x, y, z):
        t.rod((-.03, 0, -foot - r * .2), (-.03, 0, -r * .5), .016, DARK, 7)
        with t.at(yaw=yaw, pitch=pitch):
            t.turn([(0, -r * 1.05), (r * .45, -r * .98), (r * .85, -r * .5), (r, -r * .05)], st, 18, axis="x", caps=False)
            lens(t, r, n=18)
            for a in (-.45, .45) if guard and t.lod == 0 else ():
                t.tube([(0, a * r, r * 1.02), (r * .9, a * r, r * .7), (r * .9, a * r, -r * .7), (0, a * r, -r * 1.02)], .005, DARK, 5, bend=.03)


def stack(t, x, y, z0, z1, r=.045, st=IRON, lid=40):
    """exhaust pipe with silencer and a rain flap"""
    t.rod((x, y, z0), (x, y, z1), r, st, 12)
    a, b = z0 + (z1 - z0) * .22, z0 + (z1 - z0) * .70
    with t.at(x, y, 0):
        t.turn([(r, a - .04), (r * 2.1, a), (r * 2.1, b), (r, b + .04)], st, 16, caps=False)
    with t.at(x - r, y, z1 + .004, pitch=-lid):
        t.turn([(r * 1.2, 0), (r * 1.2, .008), (0, .012)], STEEL, 10) if t.lod == 0 else None


def mug(t, x, y, z, st=WHITE):
    if t.lod:
        return
    with t.at(x, y, z):
        t.turn([(.036, 0), (.040, .09), (.035, .09), (.032, .07), (0, .07)], st, 14, sts=[st, st, st, LEATHER])
        t.tube([(.038, 0, .075), (.072, 0, .070), (.068, 0, .025), (.036, 0, .02)], .006, st, 6, bend=.02)


# ------------------------------------------------------------ bulldozer
def blade(t, x, w, h, st, lean=.0):
    """curved dozer blade with cutting edge, end plates and ribs behind; x = its rearmost point"""
    f = lambda v: x + .30 * (1.9 * (v - .52)) ** 2 + lean * v      # noqa: E731
    z0, H = .05, w / 2
    t.grid(lambda u, v: (f(v), -H + w * u, z0 + h * v), 6, 12, st, thick=.022, smooth=40)
    for s in t.sides():                                    # end plates
        o = [(f(v / 8), z0 + h * v / 8) for v in range(9)]
        t.prism([(f(0) + .06, z0), (f(.5) + .16, z0 + h * .5), (f(1) + .03, z0 + h)] + [(a - .05, b) for a, b in reversed(o)], H - .004, H + .022, st, e=.006, smooth=20)
        for i, yy in enumerate((.10, .58, .98)):
            y = yy * H * .92
            t.prism([(a - .018, b) for a, b in o[::-1]] + [(x - .09, z0 + .03), (x - .15, z0 + h * .25), (x - .15, z0 + h * .78), (x - .05, z0 + h)], y - .014, y + .014, st, e=.004)
        t.panel((f(0) + .012, H - .28, z0 - .05), (f(0) + .012, H + .03, z0 - .05), (f(.20) + .020, H + .03, z0 + h * .20), (f(.16) + .018, H - .28, z0 + h * .16), .02, STEEL.but(col=(.40, .36, .31)), e=.006)
    for a, b in ((.20, .34), (.66, .78)):                  # beams along the back
        t.box(x - .13, x + .01, -H + .02, H - .02, z0 + h * a, z0 + h * b, st, e=.015, solid=False)
    t.tube([(f(1) - .008, -H, z0 + h), (f(1) - .008, H, z0 + h)], .022, st, 7)
    t.panel((f(0) + .010, -H + .28, z0 - .05), (f(0) + .010, H - .28, z0 - .05), (f(.15) + .016, H - .28, z0 + h * .15), (f(.15) + .016, -H + .28, z0 + h * .15), .018, STEEL.but(col=(.46, .42, .36)), e=.006)
    with t.on((f(.08) + .013, 0, z0 + h * .07), (0, 1, 0), (f(.15) - f(0), 0, h * .15)):
        t.bolts([(-H + .36 + i * (w - .72) / 9, .02) for i in range(10)], .017)
    t.solid([(xx, y, z) for xx in (x - .13, f(0)) for y in (-H, H) for z in (0, h)])


def crawler(t, style):
    """chain gear of the bulldozer on the side +y, and its frame"""
    y, w = .96, .46
    low = [(x, .25, .12) for x in (-.88, -.44, 0, .44, .88)]
    if style == "low":
        W = [low[0], low[-1], (1.27, .485, .32, .02), (.46, .765, .08, .03), (-.40, .765, .08, .035), (-1.28, .505, .34, .0)]
        sprocket(t, -1.28, y, .505, .385, DOZER, 15, hub=.62)
        idl = ((1.27, .485, .32),)
    else:
        W = [(-1.38, .46, .29), low[1], low[-1], (1.30, .47, .30, .0), (-.62, 1.16, .28, .0)]
        W = [(-1.38, .43, .28), (1.30, .43, .28), (-.66, 1.16, .27)]
        sprocket(t, -.66, y, 1.16, .33, DOZER, 13, hub=.72)
        idl = ((-1.38, .43, .28), (1.30, .43, .28))
    track(t, y, w, W)
    for x, z, r in low:
        with t.at(x, y, z):
            t.turn([(.05, -.17), (r + .03, -.13), (r + .03, -.105), (r, -.10), (r, .10), (r + .03, .105), (r + .03, .13), (.06, .17), (.05, .20), (0, .20)], DARK, 16, axis="y", caps=False, smooth=30)
    for x, z, r in idl:
        disc(t, x, y, z, r, .15, DOZER, bolts=6, holes=5)
        t.box(x - .09, x + .09, y - .17, y + .17, z - .06, z + .06, DARK, e=.015)
    a, b = (-1.02, 1.00) if style == "low" else (-1.12, 1.02)
    for s in (-1, 1):                                      # roller frame: two cheeks and a cover
        t.prism(soften([(a, .36), (-.9, .24), (.9, .24), (b, .36), (b, .56), (.7, .64), (a + .2, .64), (a, .56)], .05), y + s * .205 - .016, y + s * .205 + .016, DOZER, e=.006)
        t.bolts([], .01)
    t.box(a + .1, b - .1, y - .20, y + .20, .50, .63, DOZER, e=.02, solid=False)
    if t.lod == 0:
        for x, z, r in low:
            with t.on((x, y + .221, .30), (1, 0, 0), (0, 0, -1)):
                t.plate(rect(-.07, .07, -.05, .09, .03), .018, DOZER, e=.005)
                t.turn([(.035, .018), (.03, .03)], STEEL, 6, smooth=0)
    if style == "low":
        for x in (.46, -.40):
            t.rod((x, y - .14, .765), (x, y + .14, .765), .08, DARK, 14, e=.01)
            t.box(x - .03, x + .03, y - .035, y + .035, .62, .72, DARK, e=.006)
    t.rod((-1.28 if style == "low" else -.66, .40, .505 if style == "low" else 1.16), (-1.28 if style == "low" else -.66, y - .02, .505 if style == "low" else 1.16), .17, DOZER, 16)
    t.box(-.35, .15, .40, y - .15, .36, .52, DARK, e=.02)
    t.solid([(x, yy, z) for x in (-1.65, 1.65) for yy in (y - w / 2, y + w / 2) for z in (0, .95)])


def push_arms(t, x, z=.42):
    for s in t.sides():
        y = 1.31
        t.prism(soften([(-.34, z - .09), (-.20, z - .13), (1.5, z - .12), (x - .05, z - .16), (x - .05, z + .12), (1.5, z + .07), (-.2, z + .09), (-.34, z + .05)], .04), y - .065, y + .065, DOZER, e=.012)
        t.rod((-.22, 1.12, z), (-.22, y + .11, z), .055, STEEL, 12, e=.008)
        t.rod((-.22, 1.15, z), (-.22, y + .085, z), .105, DOZER, 14, e=.01)
        ram(t, (1.05, y, z + .17), (x - .06, y, z + .46), .045, DOZER, out=.3, hoses=False)
        t.box(.98, 1.12, y - .045, y + .045, z + .05, z + .17, DOZER, e=.01)
        t.box(x - .12, x - .0, y - .09, y + .09, z + .36, z + .56, DOZER, e=.01)


def engine(t):
    """four cylinder diesel under the open bonnet: exhaust, starter and filters on the left, injection pump and fan belt on the right"""
    g = S("paint", (.135, .185, .165), wear=.7)
    alu = STEEL.but(scale=2)
    t.box(.12, 1.42, -.25, .25, .92, 1.17, g, e=.03)
    t.box(.10, 1.44, -.285, .285, .915, .945, g, e=.008)
    for i in range(4):                                     # one head for each cylinder
        x = .17 + .31 * i
        t.box(x, x + .27, -.24, .24, 1.18, 1.40, g, e=.03)
        t.box(x + .03, x + .24, -.16, .16, 1.40, 1.45, alu, e=.02)
        for s in t.sides():
            with t.on((x + .135, .25, 0), (-1, 0, 0), (0, 0, 1)):
                t.plate(rect(-.10, .10, .985, 1.13, .03), .014, g, e=.006)
                t.bolts([(a, z) for a in (-.08, .08) for z in (1.005, 1.11)], .011, STEEL, 5)
                t.bolts([(a, .93) for a in (-.10, .05)], .010, STEEL, 5)
    for s in t.sides():
        if s > 0:
            for i in range(4):
                x = .305 + .31 * i
                t.tube([(x, .22, 1.29), (x, .37, 1.29), (x - .05, .37, 1.29)], .038, IRON, 9, bend=.05)
                t.box(x - .055, x + .055, .238, .255, 1.235, 1.345, IRON, e=.005)
            t.rod((.20, .37, 1.29), (1.30, .37, 1.29), .050, IRON, 12, e=.01)
            with t.at(0, .345, 1.03):                      # starter with its solenoid
                t.turn([(.04, .22), (.072, .24), (.072, .50), (.05, .53), (.05, .60), (0, .61)], BLACKP, 16, axis="x")
                t.rod((.27, .0, .095), (.43, .0, .095), .030, alu, 10, e=.006)
                t.tube([(.27, 0, .095), (.20, .02, .09), (.16, .02, -.08)], .009, RED, 5, bend=.03)
            for x, c in ((.76, RED), (.91, WHITE)):
                with t.at(x, .35, 0):
                    t.turn([(0, .97), (.045, .975), (.058, 1.0), (.058, 1.15), (.066, 1.155), (.066, 1.185), (0, 1.19)], c, 18)
            t.box(.70, .98, .25, .40, 1.18, 1.20, g, e=.005)
            t.tube([(1.06, .27, 1.06), (1.06, .36, 1.06), (1.06, .36, 1.19), (.95, .36, 1.205)], .012, STEEL, 6, bend=.03)
            t.tube([(1.15, .26, 1.02), (1.15, .36, 1.02), (1.36, .36, 1.05)], .022, RUBBER, 7, bend=.05)
        else:
            t.box(.30, .84, .285, .395, .98, 1.10, alu, e=.015)                                                 # injection pump and its four pipes
            for i in range(4):
                x = .37 + .13 * i
                t.rod((x, .34, 1.10), (x, .34, 1.15), .016, BRASS, 7)
                t.tube([(x, .34, 1.14), (x, .36, 1.20 + .02 * i), (.305 + .31 * i, .36, 1.24 + .01 * i), (.305 + .31 * i, .235, 1.35)], .008, STEEL, 5, bend=.04)
            t.rod((.84, .34, 1.04), (.96, .34, 1.04), .045, g, 12, e=.006)
            t.box(.18, 1.34, .235, .30, 1.25, 1.33, alu, e=.02)
            with t.at(0, .37, 1.10):                       # dynamo and fan belt
                t.turn([(0, 1.05), (.07, 1.06), (.082, 1.08), (.082, 1.28), (.06, 1.31), (.03, 1.315), (.03, 1.37), (.085, 1.375), (.085, 1.42), (0, 1.425)], BLACKP, 18, axis="x", sts=[alu, alu, BLACKP, alu, alu, STEEL, STEEL, STEEL, STEEL])
            t.box(1.12, 1.18, .25, .34, 1.0, 1.05, g, e=.006)
            t.tube([(1.398, .37 + .09 * math.cos(a), 1.10 + .09 * math.sin(a)) for a in (-.9, -.2, .5, 1.2)] + [(1.398, .08, 1.36), (1.398, -.06, 1.30), (1.398, -.04, .98), (1.398, .08, .94)], .013, RUBBER, 5, closed=True)
            t.tube([(1.02, .26, .98), (1.02, .33, .98), (.96, .33, 1.02)], .012, RED, 6, bend=.03)
    t.rod((1.36, 0, 1.15), (1.50, 0, 1.15), .07, DARK, 14, e=.008)
    for i in range(6):                                     # fan
        a = math.pi * i / 3
        with t.on((1.46, .07 * math.cos(a), 1.15 + .07 * math.sin(a)), (.3, -math.sin(a), math.cos(a)), (0, math.cos(a), math.sin(a))):
            t.plate(soften([(-.03, 0), (.03, 0), (.06, .24), (-.06, .24)], .02), .005, STEEL, e=0)
    for s in t.sides():                                    # water hoses to the radiator
        t.tube([(1.24, .16, 1.42), (1.36, .30, 1.42), (1.56, .32, 1.40)], .034, RUBBER, 10, bend=.08)


@model(5.6)
def bulldozer(t):
    """old crawler bulldozer with a tin roof and a grin on its blade, 5.3 m; building site, quarry, beside the runway"""
    X = 2.30
    for s in t.sides():
        crawler(t, "low")
    push_arms(t, X)
    for s in t.sides():
        t.decal("t_vorfahrt", (-.02, 1.183, .54), (-1, 0, 0), (0, 0, 1), 1.05)
    blade(t, X, 3.05, 1.06, DOZER, lean=.02)
    t.decal("grin", (X + .30, 0, .66), (0, 1, 0), (0, 0, 1), 2.35, .62, bend=True)
    # chassis and engine
    t.box(-1.55, 1.50, -.40, .40, .42, .90, DARK, e=.03)
    for s in t.sides():                                    # frame rail with bolts
        t.box(-.02, 1.52, .40, .435, .76, .92, DOZER, e=.008, solid=False)
        with t.on((0, .435, .84), (-1, 0, 0), (0, 0, 1)):
            t.bolts([(-.08 - .20 * i, z) for i in range(8) for z in (-.045, .045)], .015)
    engine(t)
    hood(t, [(.02, .47, 1.44, 1.84, .20, .03), (.55, .465, 1.44, 1.83, .20, .03), (1.20, .45, 1.44, 1.80, .19, .03), (1.56, .44, 1.44, 1.77, .18, .03)], DOZER, caps=(True, False))
    for s in t.sides():
        t.tube([(.04, .473, 1.445), (1.55, .442, 1.445)], .012, DOZER, 6)
        with t.on((1.30, .449, 1.47), (-1, .018, 0), (0, 0, 1)):
            louvres(t, 9, 0, .10, 0, .15, DOZER)
            for x in (-.16, 1.06):                         # catches
                t.box(x - .025, x + .025, -.02, .03, 0, .020, STEEL, e=.005)
                t.tube([(x - .015, .01, .015), (x - .015, .09, .022), (x + .015, .09, .022), (x + .015, .01, .015)], .006, STEEL, 5)
    # radiator with a cast shell, round like an old car's
    hood(t, [(1.54, .50, .62, 1.86, .24, .04), (1.60, .52, .60, 1.89, .25, .045), (1.74, .52, .60, 1.89, .25, .045), (1.79, .49, .63, 1.86, .24, .04)], DOZER, caps=(True, True))
    with t.on((1.79, 0, 1.22), (0, 1, 0), (0, 0, 1)):
        o = soften([(-.39, -.50), (.39, -.50), (.39, .36), (.20, .52), (-.20, .52), (-.39, .36)], .10)
        t.plate(o, .006, BLACKP.but(shade=.4), e=0)
        t.plate(inset(o, -.035), .030, DOZER, e=.010, holes=[o])
        for i in range(11 if t.lod == 0 else 6):
            x = -.34 + .68 * i / (10 if t.lod == 0 else 5)
            t.box(x - .010, x + .010, -.50, .50 - max(0, abs(x) - .17) * .75, .006, .030, DOZER.dark(.8), e=.004)
        t.box(-.39, .39, -.03, .03, .030, .046, DOZER, e=.006)
        t.decal("emblem", (0, .30, .034), (1, 0, 0), (0, 1, 0), .24)
    with t.at(1.67, 0, 1.93):
        t.turn([(.05, 0), (.05, .03), (.065, .04), (.065, .07), (.02, .085)], BRASS, 12)
    t.box(1.50, 1.84, -.50, .50, .46, .62, DOZER, e=.02)
    for s in t.sides():                                    # lift rams beside the radiator
        t.box(1.50, 1.72, .50, .60, 1.28, 1.46, DOZER, e=.012)
        ram(t, (1.62, .66, 1.38), (X - .12, .66, .62), .055, DOZER, out=.45)
        for y in (.58, .74):
            t.prism([(X - .14, .50), (X + .0, .48), (X + .0, .78), (X - .14, .72)], y - .012, y + .012, DOZER, e=.004)
        lamp(t, 1.52, .40, 2.06, .085, DOZER, foot=.20, guard=True)
    stack(t, .95, .18, 1.78, 2.72, .038)
    with t.at(.48, -.16, 1.84):                            # air filter bowl
        t.rod((0, 0, 0), (0, 0, .34), .032, DOZER, 10)
        t.turn([(.05, .30), (.095, .36), (.095, .50), (.06, .55), (0, .56)], STEEL.but(col=(.35, .34, .30)), 16)
    platform(t)


def platform(t):
    """deck with seat, levers, tank and the tin roof"""
    Z = 1.00
    t.box(-1.62, .06, -.70, .70, Z - .05, Z, TREAD, e=.01, solid=False)
    t.box(-.10, .04, -.47, .47, Z, 1.60, DOZER, e=.02)
    with t.on((-.103, 0, 1.52), (0, -1, 0), (.25, 0, 1)):
        t.plate(rect(-.34, .34, -.12, .15, .05), .03, BLACKP, e=.008, z=-.01)
        t.decal("gauges", (0, .02, .022), (1, 0, 0), (0, 1, 0), .46)
    for s in t.sides():                                    # mudguards over the tracks, bent down in front and behind
        pts = [(-1.78, .86), (-1.70, 1.02), (-1.52, 1.085), (.24, 1.085), (.42, 1.02), (.52, .92)]
        t.prism(pts + [(a, b - .022) for a, b in reversed(pts)], .70, 1.24, DOZER, e=.005, smooth=45)
        t.panel((-1.52, .70, 1.0), (.10, .70, 1.0), (.10, .70, 1.085), (-1.52, .70, 1.085), .01, DOZER, e=0)
        for y in (.80, .92, 1.04):
            t.box(-1.35, .10, y - .012, y + .012, 1.084, 1.094, DOZER, e=.004, skip="b")
        t.tube([(-.10, 1.20, 1.09), (-.10, 1.20, 1.46), (-1.10, 1.20, 1.46), (-1.10, 1.20, 1.09)], .018, BLACKP, 7, bend=.10)
    seat(t, -.95, 0, Z + .08, arms=True)
    for y in (-.22, -.08, .08, .22):
        lever(t, (-.30, y, Z), (-.44, y, Z + .62 + (.04 if abs(y) < .1 else 0)), RED if y == .22 else BLACKP, .011)
    for y in (-.33, .33):
        with t.at(-.20, y, Z + .05, pitch=-35):
            t.box(-.09, .09, -.05, .05, 0, .018, RUBBER, e=.005)
    # fuel tank behind the seat, a rolled drum across
    with t.at(-1.72, 0, 1.36):
        t.turn([(0, -.735), (.06, -.733), (.12, -.722), (.18, -.700), (.215, -.675), (.232, -.655), (.250, -.650), (.250, -.632), (.240, -.625), (.240, .625), (.250, .632), (.250, .650), (.232, .655), (.215, .675), (.18, .700), (.12, .722), (.06, .733), (0, .735)], DOZER, 28, axis="y", caps=False, smooth=40)
        t.turn([(.240, -.012), (.246, 0), (.240, .012)], DOZER, 28, axis="y", caps=False)
        for y in (-.50, .50):                              # saddles with straps, pulled tight by a bolt
            t.turn([(.243, y - .03), (.250, y - .026), (.250, y + .026), (.243, y + .03)], DARK, 28, axis="y", caps=False)
            t.prism(soften([(-.19, -.38), (.19, -.38), (.215, -.10), (.13, -.18), (0, -.225), (-.13, -.18), (-.215, -.10)], [0, 0, .01, .08, .08, .08, .01]), y - .035, y + .035, DARK, e=.006)
            t.rod((-.25, y, -.06), (-.25, y, .06), .011, STEEL, 7), t.box(-.285, -.235, y - .03, y + .03, -.03, -.018, DARK, e=.003), t.box(-.285, -.235, y - .03, y + .03, .018, .03, DARK, e=.003)
        with t.at(.0, .26, 0):                             # filler neck, cap with a bar, chain
            t.turn([(.075, .225), (.075, .24), (.055, .25), (.055, .285), (.07, .29), (.07, .325), (.06, .335), (0, .34)], STEEL.but(scale=2), 18, sts=[DOZER] * 3 + [STEEL] * 4)
            t.box(-.06, .06, -.010, .010, .335, .355, STEEL, e=.004)
        t.tube([(.0, .33, .30), (.02, .40, .245), (.0, .46, .243)], .005, STEEL, 4)
        with t.on((-.17, -.28, -.17), (0, -1, 0), (-.7, 0, .7)):
            t.rod((0, 0, 0), (0, -.06, .045), .014, BRASS, 8), t.rod((-.03, -.045, .035), (.03, -.045, .035), .007, BRASS, 5)                # drain cock
        t.decal("t_leer", (-.236, 0, .06), (0, -1, 0), (-.25, 0, 1), .84, bend=True)
    # cast gear case at the end: ribs, covers, power take-off
    t.prism(soften([(-1.98, .52), (-1.90, .44), (-1.48, .44), (-1.48, .98), (-1.78, .98), (-1.98, .84)], [.04, .05, 0, 0, .08, .08], 4), -.37, .37, DOZER, e=.03, smooth=40)
    for y in (-.30, .30):
        t.prism(soften([(-2.01, .52), (-1.91, .415), (-1.55, .415), (-1.55, 1.0), (-1.77, 1.0), (-2.01, .85)], [.04, .05, 0, 0, .08, .08], 3), y - .014, y + .014, DOZER, e=.006, smooth=40)
    with t.on((-1.98, 0, .69), (0, -1, 0), (0, 0, 1)):
        o = soften([(-.24, -.15), (.24, -.15), (.24, .08), (.14, .135), (-.14, .135), (-.24, .08)], .05)
        t.plate(o, .020, DOZER.dark(.8), e=.006)
        with t.at(0, 0, .020):
            t.bolts([(x, y) for x, y in inset(o, .028)[1::3]], .014)
            t.turn([(.075, 0), (.070, .03), (.045, .035), (.045, .06), (.020, .062), (.020, .13), (0, .131)], STEEL, 18, smooth=40)
    for s in t.sides():                                    # round covers of the steering clutches, seen over the track
        with t.at(-1.72, .37, .74):
            t.turn([(.17, 0), (.17, .018), (.155, .028), (.06, .034), (0, .036)], DOZER.dark(.85), 24, axis="y", smooth=40)
            with t.on((0, .026, 0), (-1, 0, 0), (0, 0, 1)):
                t.bolts([(.135 * math.cos(a * 1.0472), .135 * math.sin(a * 1.0472)) for a in range(6)], .013)
        t.tube([(-1.80, .30, .98), (-1.80, .30, 1.03), (-1.66, .36, 1.05), (-1.56, .36, 1.0)], .012, RUBBER, 6, bend=.03)
    t.box(-2.14, -1.96, -.07, .07, .50, .62, DARK, e=.015)
    t.tube([(-2.10, 0, .60), (-2.24, 0, .60), (-2.26, 0, .48), (-2.17, 0, .44)], .024, STEEL, 9, bend=.05)
    # posts of bent tube and a roof of corrugated sheet on a frame
    zr = 2.84
    for s in t.sides():
        t.tube([(-1.50, .66, 1.0), (-1.50, .66, zr - .03), (.10, .66, zr + .06), (.0, .66, 1.0)], .032, BLACKP, 9, bend=.12)
        t.rod((-1.50, .66, 2.30), (-1.05, .66, zr - .0), .016, BLACKP, 7)
        t.box(-1.56, -1.44, .60, .72, 1.0, 1.02, BLACKP, e=.005)
    for x, z in ((-1.42, zr - .02), (-.70, zr + .02), (.02, zr + .055)):
        t.rod((x, -.80, z), (x, .80, z), .022, BLACKP, 7)
    wave = lambda u, v: (-1.78 + 2.22 * u, -.92 + 1.84 * v, zr + .045 + .09 * u + .035 * math.sin(math.pi * v) + .016 * math.cos(2 * math.pi * 12 * v) * (t.lod == 0) - (.05 * max(0, u - .9) * 10 * abs(math.sin(v * 9)) ** 6))      # noqa: E731
    t.grid(wave, 6, 72 if t.lod == 0 else 8, S("rust", (.50, .33, .06), wear=.6), smooth=60, thick=.006, back=S("rust", (.30, .25, .18), wear=0))
    if t.lod == 0:                                         # a coconut in a net swings from the roof, a mug stands on the mudguard
        t.rod((-1.30, .62, zr), (-1.30, .62, zr - .28), .004, ROPE, 4)
        t.ball((-1.30, .62, zr - .36), .085, S("burlap", (.16, .09, .04), wear=0), 12, squash=(1, 1, 1.15))
        mug(t, .18, .92, 1.085)
        t.tube([(-1.50, -.70, 2.22), (-1.50, -.78, 2.20), (-1.50, -.78, 2.13)], .006, STEEL, 5)
    with t.at(-1.50, -.80, 2.17):                          # jacket on a hook
        coat(t, CANVAS.dark(.75))


def coat(t, st):
    """jacket hanging from a hook at the point 0, flat in the xz plane"""
    k = (16, 10, 6)[t.lod]
    R = [[(w * math.cos(2 * math.pi * j / k), d * math.sin(2 * math.pi * j / k) * (1 + .22 * math.sin(6 * math.pi * j / k + z * 7)), z) for j in range(k)] for w, d, z in ((.21, .060, -.80), (.20, .065, -.62), (.175, .065, -.38), (.20, .060, -.20), (.17, .050, -.09), (.07, .045, -.035), (.055, .040, .02))]
    t.loft(R, st, smooth=70)
    for s in (-1, 1):
        t.tube([(s * .14, 0, -.12), (s * .225, .012, -.24), (s * .25, .03, -.45), (s * .235, .045, -.62)], [.055, .058, .050, .044], st, 9)
        t.box(s * .10 - .055, s * .10 + .055, -.078, -.055, -.66, -.52, st.dark(.85), e=.008)
    t.tube([(-.05, -.02, .02), (0, -.045, -.04), (.05, -.02, .02)], .020, st.dark(.8), 6)


# ------------------------------------------------------------ washing, flowers, a bird
def garment(t, Z, st, k=18, sway=.016, ph=0.0, sag=0.0, smooth=75):
    """hanging clothes: a flat sack through the sections (z, x of its middle, half width, half depth). Folds run down from the pegs and get deeper, the
    upper edge sags between the pegs, the lower one is uneven"""
    top, L, R = Z[0][0], max(.01, Z[0][0] - Z[-1][0]), []
    k = max(6, round(k * (1, .6, .45)[t.lod]))
    for z, cx, w, d in Z:
        v, ring = (top - z) / L, []
        for j in range(k):
            a = 2 * math.pi * (j + .5) / k
            c, s = math.cos(a), math.sin(a)
            x = cx + w * math.copysign(abs(c) ** .75, c)
            f = sway * (.25 + v) * (math.sin(x * 31 + ph + 2 * v) + .7 * math.sin(x * 57 + ph * 2 - 3 * v) + .5 * math.sin((x + .5 * z) * 23 + ph))
            ring.append((x, d * s + f + .03 * v * v, z - sag * max(0, 1 - (x / max(.05, w)) ** 2) * (1 - v) ** 2 - .014 * v ** 4 * math.sin(x * 24 + ph)))
        R.append(ring)
    t.loft(R, st, smooth=smooth)


def washing(t, a, b, sag=.16, what=("johns", "sock", "sock", "shirt", "towel")):
    """line from a to b with the garrison's washing on it"""
    A, B = V(a), V(b)
    P = [A + (B - A) * (i / 14) - V((0, 0, sag * 4 * (i / 14) * (1 - i / 14))) for i in range(15)]
    t.tube(P, .006, ROPE, 4)
    L = (B - A).length
    yaw = math.degrees(math.atan2(B.y - A.y, B.x - A.x))
    W = {"johns": .40, "sock": .14, "shirt": .78, "towel": .46}
    gap = (L - sum(W[k] for k in what)) / (len(what) + 1)
    s = gap
    wool, red, blue, ochre = (S("canvas", c, wear=0) for c in ((.60, .55, .44), (.34, .055, .04), (.155, .235, .325), (.50, .35, .10)))
    for i, k in enumerate(what):
        f = (s + W[k] / 2) / L
        p = A + (B - A) * f - V((0, 0, sag * 4 * f * (1 - f)))
        s += W[k] + gap
        slope = math.degrees(math.atan2((B.z - A.z) / L - sag * 4 / L * (1 - 2 * f), 1))
        with t.at(*p, yaw=yaw, pitch=-slope), t.at(0, 0, .01):
            if k == "johns":                               # long underwear with a waistband, a button flap and a mended knee
                garment(t, [(.0, 0, .17, .012), (-.05, 0, .165, .03), (-.15, 0, .18, .045), (-.27, 0, .185, .05)], wool, 20, .012, 1, .030)
                garment(t, [(.004, 0, .174, .016), (-.035, 0, .170, .034)], wool.dark(.72), 20, .006, 1, .030)
                for q in (-1, 1):
                    garment(t, [(-.20, q * .095, .088, .046), (-.36, q * .105, .078, .044), (-.50, q * .108, .070, .034), (-.64, q * .116, .062, .036), (-.76, q * .112, .054, .026)], wool, 12, .016, q)
                    garment(t, [(-.745, q * .112, .050, .030), (-.82, q * .112, .046, .026)], wool.dark(.72), 12, .012, q)
                if t.lod == 0:
                    t.box(-.005, .005, .046, .056, -.25, -.06, wool.dark(.6), e=0)
                    with t.at(.112, .040, -.50, roll=-4, yaw=6):
                        t.box(-.040, .040, 0, .010, -.045, .045, red, e=.003)
            elif k == "shirt":
                garment(t, [(.0, 0, .215, .014), (-.05, 0, .235, .045), (-.18, 0, .215, .055), (-.34, 0, .215, .055), (-.50, 0, .225, .050), (-.60, 0, .235, .045), (-.66, 0, .225, .035)], blue, 24, .020, 2, .045)
                for q in (-1, 1):                          # sleeves, pressed flat by their own weight, with cuffs
                    w = t.rnd.uniform(.9, 1.1)
                    garment(t, [(-.015, q * .20, .050, .020), (-.10, q * .255, .070, .036), (-.22, q * .285 * w, .062, .038), (-.34, q * .315, .056, .030), (-.46, q * .305 * w, .052, .032)], blue, 12, .012, q * 2)
                    garment(t, [(-.45, q * .305 * w, .050, .034), (-.52, q * .300 * w, .052, .030)], blue.dark(.75), 12, .010, q * 2)
                t.tube([(-.085, .030, -.010), (-.05, .062, -.055), (0, .070, -.085), (.05, .062, -.055), (.085, .030, -.010)], .017, blue.dark(.8), 6)
                if t.lod == 0:
                    t.tube([(0, .066, -.09), (.006, .068, -.26), (-.004, .078, -.44), (0, .088, -.63)], .011, blue.dark(.82), 4)
                    for z in (-.16, -.28, -.40, -.52):
                        t.ball((.001, .074 + .030 * (z / .66) ** 2, z), .010, WHITE, 6)
                    with t.at(.11, .050, -.24, roll=-3):
                        t.box(-.050, .050, 0, .016, -.055, .05, blue.dark(.88), e=.005), t.box(-.053, .053, .004, .020, .02, .052, blue.dark(.72), e=.004)
            elif k == "towel":                             # striped towel folded over the line, its front half longer
                for y0, h in ((.012, .60), (-.012, .46)):
                    n0 = len(t.F)
                    fold = lambda u, v: (.22 * (2 * u - 1) * (1 - .05 * math.sin(3 * v)), y0 + math.copysign(.010, y0) * (2 * v) + (.010 + .030 * v) * (math.sin(u * 13 + 2 * v) + .5 * math.sin(u * 25 - 3 * v + 1)) * .6,      # noqa: E731, B023
                                         .004 - h * v - .030 * math.sin(math.pi * u) * (1 - v) ** 2 - .016 * v * math.sin(u * 9))      # noqa: B023
                    t.grid(fold, 12, 12, ochre, smooth=75)
                    nv = max(1, round(12 * (1, .5, .25)[t.lod]))
                    for j in range(n0, len(t.F)):
                        f_ = t.F[j]
                        if (j - n0) % nv / nv in (1 / 12, 2 / 12, 9 / 12, 10 / 12):
                            t.F[j] = (*f_[:2], wool, *f_[3:])
            else:
                garment(t, [(0, 0, .050, .012), (-.10, 0, .050, .026), (-.19, -.002, .046, .026), (-.235, .020, .064, .030), (-.275, .050, .088, .030), (-.305, .062, .084, .020)], red, 12, .006, i)
                garment(t, [(.004, 0, .054, .016), (-.055, 0, .054, .030)], wool, 12, .004, i)
                garment(t, [(-.245, .124, .026, .030), (-.302, .124, .022, .020)], wool, 8, .0, i)
            for x in (-.35, .35) if k != "sock" else (0,):
                if t.lod == 0:                             # pegs of two bent halves
                    x *= W[k] * .62
                    for q in (-1, 1):
                        with t.at(x, q * .010, .012, roll=q * 9):
                            t.box(-.009, .009, -.006, .006, -.050, .050, WOOD, e=.002)


def flower(t, p, n, r, col, petals=6):
    """blossom at p looking along n: two rings of rounded petals, the inner one steeper, and a domed middle"""
    n = V(n)
    with t.on(p, n.orthogonal(), n.cross(n.orthogonal())):
        for q0, lift, k, turn, c_ in ((1, .22, petals, 0, col.dark(.80)), (.66, .42, petals - 1, .5, col)):
            for i in range(k):
                a, d = 2 * math.pi * (i + turn) / k, 2.0 / k
                f = lambda q, e, z: (r * q0 * q * math.cos(a + e), r * q0 * q * math.sin(a + e), r * z)      # noqa: B023, E731
                t.poly([f(.14, 0, .02), f(.62, -d, lift * .9), f(.96, -d * .55, lift * 1.1), f(1.0, d * .45, lift), f(.62, d, lift * .9)], c_, smooth=0)
        t.turn([(r * .24, r * .10), (r * .20, r * .26), (0, r * .32)], YELLOW if col is not YELLOW else LEATHER, 6, caps=False)


PETAL = [S("plastic", c, wear=0) for c in ((.55, .03, .05), (.72, .70, .62), (.62, .16, .30), (.70, .30, .02))]

BLOOM = [S("plastic", c, wear=0) for c in ((.70, .03, .03), (.85, .50, .02), (.80, .78, .70), (.75, .10, .35))]


def bunch(t, n, spread, h, r=.05, cols=PETAL):
    """flowers with leaves growing out of the point 0 along z"""
    rnd = t.rnd
    t.begin()
    for i in range(n if t.lod == 0 else n // 2 + 1):
        a, q = i * 2.4, spread * ((i + .5) / n) ** .5
        z = h * rnd.uniform(.72, 1.0) * (1.05 - .3 * q / spread)
        p = V((q * math.cos(a), q * math.sin(a), z))
        t.tube([(p.x * .15, p.y * .15, 0), (p.x * .5, p.y * .5, z * .55), p], .005, GREEN, 4, caps=False)
        flower(t, p, (p.x * 1.1, p.y * 1.1, z * .8), r * rnd.uniform(.85, 1.2) * (1 if t.lod == 0 else 1.4), cols[i % len(cols)])
        for k in range(2):                                 # leaves
            b = a + 1.3 + k * 2.1
            c = V((math.cos(b), math.sin(b), 0))
            m, side = V((p.x * .4, p.y * .4, z * (.25 + .25 * k))), V((-math.sin(b), math.cos(b), 0))
            L = h * .34
            f = [m, m + c * L * .5 + side * L * .20 + V((0, 0, L * .35)), m + c * L + V((0, 0, L * .30)), m + c * L * .5 - side * L * .20 + V((0, 0, L * .35))]
            t.poly(f, GREEN)
            t.poly([v - V((0, 0, .002)) for v in f[::-1]], GREEN.dark(.7))
    t.end()


def nest(t):
    """nest of twigs around the point 0 with a gull that does not intend to move"""
    twig = S("wood", (1, 1, 1), wear=0)
    t.turn([(.10, 0), (.25, .02), (.27, .07), (.21, .12), (.15, .07), (0, .05)], S("burlap", (.20, .14, .07), wear=0), 14)
    for i in range(18 if t.lod == 0 else 0):
        a, r, z = t.rnd.uniform(0, 6.28), t.rnd.uniform(.19, .27), t.rnd.uniform(.01, .13)
        L, b = t.rnd.uniform(.10, .20), a + 1.57 + t.rnd.uniform(-.5, .5)
        t.tube([(r * math.cos(a) - L * math.cos(b), r * math.sin(a) - L * math.sin(b), z), (r * 1.03 * math.cos(a), r * 1.03 * math.sin(a), z + .02), (r * math.cos(a) + L * math.cos(b), r * math.sin(a) + L * math.sin(b), z + t.rnd.uniform(-.03, .05))], .006, twig, 3)
    with t.at(0, 0, .10):
        gull(t)


def gull(t):
    """sitting gull, .42 long, looking along +x"""
    white, wing, beak = S("plaster", (.74, .74, .72), wear=0), S("canvas", (.28, .30, .32), wear=0), S("plastic", (.70, .36, .03), wear=0)
    X = ((-.24, .012, .010, .10), (-.18, .045, .030, .095), (-.08, .085, .075, .085), (.03, .098, .095, .085), (.11, .078, .085, .10), (.16, .05, .06, .15), (.175, .042, .045, .20), (.18, .040, .038, .235))
    k = (12, 8, 6)[t.lod]
    R = []
    for i, (x, w, h, z) in enumerate(X):                   # the sections turn upright towards the neck
        up = max(0, (i - 3) / 4) * 1.1
        R.append([(x - h * math.sin(2 * math.pi * j / k) * math.sin(up), w * math.cos(2 * math.pi * j / k), z + h * math.sin(2 * math.pi * j / k) * math.cos(up)) for j in range(k)])
    t.loft(R, white, smooth=70)
    t.ball((.195, 0, .262), .050, white, 12, squash=(1.15, .92, .95))
    t.rod((.235, 0, .258), (.315, 0, .242), .015, beak, 7, r2=.004)
    for s in t.sides():
        t.ball((.215, .040, .275), .009, BLACKP, 6)
        with t.at(-.045, .078, .105, yaw=7, pitch=-4):
            t.ball((0, 0, 0), .17, wing, 10, squash=(1, .16, .42))
        t.rod((-.16, .045, .12), (-.33, .012, .115), .022, BLACKP, 6, r2=.004)


# ------------------------------------------------------------ light tank "Erna"


def turret(t, st, up, nested=True, name="erna"):
    """cast turret with a flat roof and crisp edges, 0 = middle of its ring; returns the muzzle in world axes. up = elevation in degrees"""
    plan = soften([(-1.12, -.46), (-.72, -.84), (.24, -.90), (.74, -.60), (.92, -.43), (.92, .43), (.74, .60), (.24, .90), (-.72, .84), (-1.12, .46)], [.16, .30, .34, .10, .05, .05, .10, .34, .30, .16], (5, 2, 1)[t.lod])
    ring = lambda k, z: [(x * k, y * k, z) for x, y in plan]      # noqa: E731
    nt = len(t.F)
    t.loft([ring(.90, -.03), ring(.93, .05), ring(1.0, .10)], st, smooth=28, caps=(False, False))
    t.loft([ring(1.0, .10), ring(1.0, .125), ring(.905, .43), ring(.885, .45)], st, smooth=28, caps=(False, False))
    t.loft([ring(.885, .45), ring(.70, .585), ring(.67, .60)], st, smooth=28, caps=(False, True))
    if t.lod == 0:                                         # knocked along the rim, rubbed where the crew climbs in, sand on the roof
        F = t.F[nt:]
        stamp(t, F, (-.10, 0, .60), (1, 0, 0), (0, 1, 0), 1.9, 1.5, "v_dust", lo=.6)
        for s in (-1, 1):
            stamp(t, F, (-.28, s * .82, .385), (s, 0, 0), (0, s * .2, -1), .95, .11, "v_chips")
            stamp(t, F, (.50, s * .70, .15), (-s * .8, s * .55, 0), (0, 0, 1), .60, .10, "v_chips")
            stamp(t, F, (.40, s * .52, .545), (-s, 0, 0), (0, -s, .6), .55, .13, "v_chips")
            for x, y, a, w in () if nested else ((.48, .76, .5, .36), (-.62, .84, -.15, .5), (-.05, .88, .03, .3)):
                stamp(t, F, (x, s * y, .28), (-s, s * a, 0), (0, 0, 1), w, .32, "run_rust" if x < -.5 else "m_nass")
    t.turn([(.86, -.02), (.86, .02), (.80, .035)], DARK, 36, caps=False)
    if t.lod == 0:                                         # weld seam between wall and roof, joint of the mould at the front corners
        weld(t, [(x, y, z + .002) for x, y, z in ring(.893, .445)[::2]], .017, st, .11, closed=True)
        for s in (-1, 1):
            a, b = V((-.72 * .99, s * .84 * .985, .13)), V((-.72 * .90, s * .84 * .90, .43))
            weld(t, [a, b], .012, st, .04)
    # mantlet: a thick shield of its own in front of a dark gap
    with t.at(.62, 0, .28, pitch=-up * .4):
        t.box(.10, .30, -.37, .37, -.19, .17, BLACKP.but(shade=.35), e=0)
    with t.at(.62, 0, .28, pitch=-up):
        o = soften([(.315, -.235), (.41, -.245), (.475, -.14), (.50, .0), (.475, .12), (.39, .205), (.25, .215), (.24, .17)], [.02, .04, .10, .10, .10, .05, .02, .02], 4)
        t.prism(o, -.385, .385, st, e=.028, smooth=40)
        t.turn([(.14, .45), (.215, .46), (.215, .505), (.205, .515), (.165, .52), (.155, .56), (.145, .66), (.150, .665), (.150, .70), (.14, .71), (0, .71)], st, 28, axis="x", caps=False, smooth=35)
        for a in range(10 if t.lod == 0 else 0):
            q = a * .6283
            with t.on((.515, .188 * math.cos(q), .188 * math.sin(q)), (0, 1, 0), (0, 0, 1)):
                t.turn([(.017, 0), (.014, .015)], STEEL, 6, smooth=0)
        for y, z, r in ((-.29, .03, .035), (.28, .075, .026)):                               # sight, second barrel long plugged with a cork
            with t.at(0, y, z):
                t.turn([(r * 1.6, .40), (r * 1.6, .512), (r * 1.15, .52), (r, .505), (0, .505)], st, 16, axis="x", caps=False, sts=[st, st, BLACKP, BLACKP])
        t.rod((.50, -.29, .03), (.545, -.29, .03), .033, WOOD, 12, r2=.040, e=.006)
        for y in (-.31, .31):
            t.tube([(.34, y - .035, .195), (.34, y - .035, .255), (.34, y + .035, .255), (.34, y + .035, .195)], .012, st, 6, bend=.02)
        G = 2.02
        t.turn([(.105, .68), (.098, 1.0), (.086, G - .34), (.088, G - .33), (.118, G - .31), (.122, G - .28), (.122, G - .05), (.112, G - .015), (.100, G), (.066, G), (.064, G - .22), (0, G - .22)], st, 24, axis="x", caps=False, smooth=35, sts=[st] * 8 + [STEEL, BLACKP, BLACKP])
        for x in (.30, .36):
            t.turn([(.105 + .001, .70 + x), (.112, .72 + x), (.105, .74 + x)], DARK, 24, axis="x", caps=False)
        tip = t.m @ V((G - .02, 0, 0))
        if nested:
            with t.on((G - .16, 0, .0), (0, 1, 0), (0, 0, 1)):
                bunch(t, 9, .15, .40, .052)
    for s in (-1, 1):                                      # periscopes at the cheeks
        with t.at(.445, s * .685, .32, yaw=s * 60):
            t.box(-.06, .055, -.10, .10, -.05, .055, st, e=.018)
            t.box(.045, .058, -.07, .07, -.012, .018, BLACKP, e=0)
    with t.at(-.28, .24, .60):                             # commander's cupola with its hatch thrown open
        t.turn([(.375, -.02), (.375, .008), (.355, .02), (.335, .05), (.335, .17), (.35, .18), (.35, .215), (.29, .235), (.27, .225), (.27, .08), (0, .08)], st, 28, caps=False, smooth=30, sts=[st] * 8 + [BLACKP, BLACKP])
        for a in range(8 if t.lod == 0 else 0):
            b = a * .7854
            with t.on((.337 * math.cos(b), .337 * math.sin(b), .112), (-math.sin(b), math.cos(b), 0), (0, 0, 1)):
                t.box(-.065, .065, -.035, .035, 0, .012, st, e=.004, skip="b")
                t.plate(rect(-.045, .045, -.018, .018), .003, PANE, e=0, z=.012)
        for a in range(12 if t.lod == 0 else 0):
            with t.at(.362 * math.cos(a * .5236), .362 * math.sin(a * .5236), .010):
                t.turn([(.011, 0), (0, .009)], st, 6, caps=False, smooth=80)
        with t.at(-.37, 0, .22, pitch=-100):               # lid
            t.turn([(.30, -.02), (.32, .0), (.32, .025), (.27, .05), (0, .065)], st, 26, smooth=35)
            t.tube([(-.08, -.06, .05), (-.08, -.06, .10), (-.08, .06, .10), (-.08, .06, .05)], .010, STEEL, 6, bend=.02)
        for y in (-.12, .12):
            t.rod((-.37, y - .05, .215), (-.37, y + .05, .215), .026, st, 9)
        if nested:
            with t.at(0, 0, .13, yaw=-60):
                nest(t)
    with t.at(.12, -.33, .60):                             # second hatch, closed
        t.turn([(.28, -.02), (.28, .012), (.262, .016), (.262, .028), (.25, .04), (.10, .058), (0, .06)], st, 26, smooth=30)
        t.tube([(-.07, -.05, .05), (-.07, -.05, .095), (-.07, .05, .095), (-.07, .05, .05)], .010, STEEL, 6, bend=.02)
        t.box(-.33, -.24, -.10, .10, -.02, .05, st, e=.01)
        for y in (-.07, .07):
            t.rod((-.265, y - .025, .045), (-.265, y + .025, .045), .020, st, 8)
    with t.at(.42, .12, .60):                              # periscope, ventilator
        t.box(-.07, .07, -.06, .06, -.05, .10, st, e=.02)
        t.box(.05, .073, -.045, .045, .03, .08, BLACKP, e=0)
    with t.at(-.62, -.32, .58):
        t.turn([(.09, 0), (.09, .035), (.13, .04), (.13, .06), (.08, .085), (0, .09)], st, 20, smooth=35)
    for x, y in ((.50, .52), (-.66, .58), (-.66, -.58), (.50, -.52)):                                            # lifting eyes
        q = V((x, y, 0)).normalized()
        p = V((x, y, .485))
        t.tube([p - V((.05, 0, .01)), p + q * .075 + V((-.05, 0, .045)), p + q * .075 + V((.05, 0, .045)), p + V((.05, 0, -.01))], .016, st, 6, bend=.03)
    # box behind the turret with a rolled blanket on its lid
    with t.at(-1.22, 0, .28):
        t.box(-.22, .20, -.52, .52, -.14, .16, st, e=.025, solid=False)
        t.box(-.235, .0, -.535, .535, .10, .19, st, e=.012, solid=False)
        for y in (-.34, .34):
            t.box(-.245, -.22, y - .03, y + .03, .02, .15, STEEL, e=.006)
        t.rod((-.07, -.46, .27), (-.07, .46, .27), .095, CANVAS, 14, e=.02)
        for y in (-.26, .26):
            t.tube([(-.07 + .102 * math.cos(a * .5236), y, .27 + .102 * math.sin(a * .5236)) for a in range(12)], .009, LEATHER, 4, closed=True)
    t.rod((-.72, -.52, .50), (-.74, -.54, .62), .028, DARK, 9)
    t.rod((-.74, -.54, .62), (-.90, -.58, 2.1), .007, BLACKP, 5, r2=.003)
    for s in t.sides():
        t.decal(name, (-.20, .84, .27), (-1, .06, 0), (0, -.30, 1), .58, bend=True)
    t.solid([(x, y, z) for x in (-1.1, .9) for y in (-.85, .85) for z in (0, .62)])
    return tip


def engine_deck(t, st):
    """raised covers of the engine: louvre doors on hinges, filler caps, an air intake with its hood, a grab rail"""
    for s in t.sides():
        with t.on((-1.60, .47, 1.425), (1, 0, 0), (0, 1, 0)):
            q = [rect(-.33, .33, -.265, .265, .02)]
            t.plate(rect(-.40, .40, -.34, .34, .03), .055, st, e=.010, holes=q, back=False)
            t.plate(q[0], .004, BLACKP.but(shade=.25), e=0)
            n = 9 if t.lod == 0 else 4
            for i in range(n):
                x = -.29 + .58 * i / (n - 1)
                with t.at(x, 0, .034, pitch=-48):
                    t.box(-.034, .034, -.265, .265, -.004, .004, st, e=0)
            t.box(-.33, .33, -.012, .012, .046, .060, st, e=.003)
            with t.at(0, 0, .055):
                t.bolts([(x, y) for x in (-.365, 0, .365) for y in (-.305,)] + [(-.365, 0), (.365, 0)], .015)
                for x in (-.22, .22):                      # hinges outside, a handle inside
                    t.box(x - .05, x + .05, .28, .37, 0, .010, st, e=.003)
                    t.rod((x - .06, .345, .008), (x + .06, .345, .008), .016, STEEL, 9)
                t.tube([(-.07, -.295, 0), (-.07, -.295, .045), (.07, -.295, .045), (.07, -.295, 0)], .009, STEEL, 6, bend=.02)
    with t.at(-1.72, 0, 1.42):                             # between them: filler cap and a round air intake
        t.turn([(.085, 0), (.085, .03), (.07, .035), (.07, .06), (.06, .07), (0, .072)], st, 20, smooth=35)
        t.box(-.055, .055, -.010, .010, .065, .088, STEEL, e=.004)
    t.tube([(-2.02, .84, 1.425), (-2.02, .84, 1.50), (-2.02, -.84, 1.50), (-2.02, -.84, 1.425)], .016, st, 7, bend=.05)
    t.rod((-2.02, 0, 1.42), (-2.02, 0, 1.50), .012, st, 6)


def gear(t, st, y=.985, w=.33, rim=None):
    """tracks and wheels of the small tank on the side +y"""
    low = [(-1.32 + .66 * i, .335, .265) for i in range(5)]
    top = [(x, .865, .07) for x in (.95, .02, -.92)]
    drive, idler = (1.93, .66, .24), (-1.96, .60, .225)
    track(t, y, w, [low[0], low[-1], (*drive, .0), (*top[0], .03), (*top[1], .03), (*top[2], .02), idler], .220 if rim else .165, .03, .034, "tank")
    t.keep = True                                          # the wheels also of the far models
    for x, z, r in low:
        for s in (-1, 1) if not rim else (1,):             # a pair of wheels, the guide horns run between them
            if s > 0:
                disc(t, x, y + (.025 if rim else .075), z, r, .20 if rim else .10, st, tyre=.045, holes=5, bolts=0, rim=rim)
            else:
                with t.at(x, y - .075, z):
                    t.turn([(r * .5, -.05), (r, -.05), (r, .05)], RUBBER, 16, axis="y", caps=False, sts=[st, RUBBER])
        t.rod((x, .78, z), (x, y, z), .05, DARK, 6, caps=False)
    for i, (x0, x1) in enumerate(((-1.32, -.66), (0, .66))):   # spring bogies
        xm = (x0 + x1) / 2
        t.tube([(x0, y + .155, .36), (xm, y + .155, .50), (x1, y + .155, .36)], .028, st, 6, bend=.15)
        t.rod((xm, .80, .49), (xm, y + .19, .49), .05, st, 12, e=.008)
    for x, z, r in top:
        t.rod((x, .78, z), (x, y + .10, z), .028, DARK, 8)
        for s in (-.08, .08):
            t.rod((x, y + s - .035, z), (x, y + s + .035, z), r, st, 12)
    sprocket(t, drive[0], y, drive[1], drive[2] + .035, st, 15, gap=.17, th=.026, hub=.55, deep=.045)
    t.rod((1.93, .70, .66), (1.93, y - .10, .66), .19, st, 14, e=.03)
    disc(t, idler[0], y, idler[1], idler[2], .20, st, tyre=.03, holes=5, rim=rim)
    t.keep = False
    t.rod((idler[0], .76, idler[1]), (idler[0], y, idler[1]), .05, DARK, 9)
    t.solid([(x, yy, z) for x in (-2.15, 2.1) for yy in (y - w / 2, y + w / 2) for z in (.05, 1.0)])


def heavy_gear(t, st, y=.985, w=.35):
    """running gear of the tank on the side +y: large road wheels close together, a thick track that hangs between its two return rollers"""
    low = [(-1.34 + .67 * i, .412, .320) for i in range(5)]
    top = [(.66, .852, .07), (-.70, .846, .07)]
    drive, idler = (1.95, .665, .235), (-1.99, .605, .250)
    track(t, y, w, [low[0], low[-1], (*drive, .035), (*top[0], .085), (*top[1], .045), idler], .188, .052, .050, "heavy")
    t.keep = True                                          # the wheels also of the far models
    for x, z, r in low:
        disc(t, x, y + .088, z, r, .125, st, tyre=.050, holes=5, bolts=0, sides=24)
        with t.at(x, y - .088, z):                         # twin wheel, the guide horns run between the two
            t.turn([(r * .5, -.06), (r, -.06), (r, .06), (r * .8, .06)], RUBBER, 16, axis="y", caps=False, sts=[st, RUBBER, RUBBER])
        t.rod((x, .78, z), (x, y, z), .055, DARK, 7, caps=False)
    for x, z, r in low:                                    # swing arms on round housings
        t.rod((x + .30, .775, .60), (x + .30, .835, .60), .095, st, 9)
        t.tube([(x + .30, .84, .60), (x + .15, .85, .53), (x, .85, z)], [.055, .045, .055], st, 5)
    for x, z, r in top:
        t.rod((x, .78, z), (x, y + .12, z), .030, DARK, 8)
        t.prism([(x - .09, .70), (x + .09, .70), (x + .04, z + .05), (x - .04, z + .05)], .775, .825, st, e=.008)
        for s in (-.088, .088):
            t.rod((x, y + s - .045, z), (x, y + s + .045, z), r, st, 16)
    sprocket(t, drive[0], y, drive[1], drive[2] + .035, st, 15, gap=.19, th=.030, hub=.55, deep=.045)
    t.rod((1.95, .70, .665), (1.95, y - .11, .665), .19, st, 14, e=.03)
    disc(t, idler[0], y + .02, idler[1], idler[2], .22, st, tyre=.03, holes=6, sides=24)
    t.keep = False
    t.rod((idler[0], .76, idler[1]), (idler[0], y, idler[1]), .05, DARK, 9)
    t.solid([(x, yy, z) for x in (-2.15, 2.1) for yy in (y - w / 2, y + w / 2) for z in (.05, 1.0)])


def daub(t, x, y, a, b, st, lim, seed=1):
    """patch of paint with a brushed rim on the plane z = 0 of the frame, clipped to lim = (x0, x1, y0, y1)"""
    n = (22, 14, 8)[t.lod]
    o = []
    for i in range(n):
        g = 2 * math.pi * i / n
        k = 1 + .16 * math.sin(2 * g + seed) + .12 * math.sin(3 * g + 2.1 * seed) + (.035 * (-1) ** i if t.lod == 0 else 0)
        o.append((max(lim[0], min(lim[1], x + a * k * math.cos(g))), max(lim[2], min(lim[3], y + b * k * math.sin(g)))))
    o = [p for i, p in enumerate(o) if math.dist(p, o[i - 1]) > .004]
    t.plate(o, .0016, st, e=0, z=.0004, back=False)


def tank_hull(t, st, lived=True):
    """riveted hull with cast nose; lived: tools, flower boxes and spare links on it"""
    o = [(-2.22, .62), (-1.95, .38), (1.55, .38), (1.95, .42), (2.24, .66), (2.22, .92), (1.98, 1.03), (1.22, 1.41), (-2.0, 1.41), (-2.24, 1.12)]
    o = soften(o, [.05, .05, .2, .2, .16, .12, .05, .04, .05, .05], 4)
    nh = len(t.F)
    t.prism(o, -.78, .78, st, e=.014, smooth=30)
    if lived:                                              # the nose is one rough casting
        rough = lambda f: all((t.m.inverted() @ p).x > 1.66 and (t.m.inverted() @ p).z < 1.06 for p in f[0])      # noqa: E731
        for i in range(nh, len(t.F)):
            f = t.F[i]
            if f[2].sl == "paint" and rough(f):
                t.F[i] = (f[0], [(q[0] * 2.5, q[1] * 2.5) for q in f[1]], f[2].but(sl="cast"), *f[3:])
    nose = [(p, q) for p, q in zip(o, inset(o, -.034)) if p[0] > 1.70 and p[1] < 1.045]                          # the cast nose is bolted together from three parts
    for y in (-.27, .27):
        t.prism([q for _, q in nose] + [(1.68, 1.02), (1.68, .48)], y - .030, y + .030, st, e=.006, smooth=40)
        for i, (p, q) in enumerate(nose[::2] if t.lod == 0 else ()):
            m = (V((*p, 0)) + V((*q, 0))) / 2
            t.rod((m.x, y - (.056 if lived else .046), m.y), (m.x, y + (.056 if lived else .046), m.y), .019 if lived else .013, IRON if lived else STEEL, 6)
    if t.lod == 0:                                         # mud thrown up at the nose, the sloped plate worn by boots
        F = t.F[nh:]
        stamp(t, F, (2.22, 0, .74), (0, 1, 0), (0, 0, 1), 1.5, .55, "m_dreck", lo=.1)
        for y, w in () if lived else ((-.50, .42), (.02, .44), (.52, .42)):
            stamp(t, F, (2.15, y, .97), (0, -1, 0), (.8, 0, -1), w, .12, "v_chips", lo=.1)
        stamp(t, F, (1.62, 0, 1.21), (0, 1, 0), (-.76, 0, .38), 1.5, .62, "v_dust")
        if lived:                                          # oil filler and two inspection covers, rust from their bolts
            for y, z, r in ((0, .80, .115), (-.52, .84, .075), (.52, .84, .075)):
                with t.on((2.238, y, z), (0, 1, 0), (-.06, 0, 1)):
                    t.turn([(r, -.01), (r, .014), (r * .93, .022), (r * .42, .022), (r * .38, .034), (0, .036)], cast(st), 26, smooth=35)
                    with t.at(0, 0, .020):
                        t.bolts([(r * .72 * math.cos(a), r * .72 * math.sin(a)) for a in [i * 1.0472 for i in range(6)]], .013, IRON)
                stamp(t, F, (2.23, y, z - r - .08), (0, 1, 0), (0, 0, 1), r * 1.5, .22, "run_rust", lo=.1)
        else:
            stamp(t, F, (2.24, .04, .82), (0, 1, 0), (0, 0, 1), .34, .40, "splat2", lo=.1)
            for y in (-.60, -.30, .30, .58):
                stamp(t, F, (2.22, y, .74), (0, 1, 0), (0, 0, 1), .22 if abs(y) < .5 else .30, .46, "run_rust" if abs(y) > .5 else "m_nass", lo=.1)
        stamp(t, F, (1.27, .0, 1.385), (0, -1, 0), (.76, 0, -.38), 1.0, .08, "v_chips")
    with t.on((1.98, 0, 1.03), (0, 1, 0), (-.76, 0, .38)):      # strap where the nose meets the sloped plate
        t.plate(rect(-.76, .76, .012, .085, .01), .012, st, e=.004)
        with t.at(0, 0, .012):
            rivets(t, [(-.70 + .10 * i, .048) for i in range(15)], .014, st)
        for s in (-1, 1):
            weld(t, [(s * .768, .10, .002), (s * .768, .84, .002)], .014, st, .04)
    a = [(-2.24, 1.145), (1.46, 1.145), (1.58, .84), (1.58, -.84), (1.46, -1.145), (-2.24, -1.145)]
    k = [(-2.10, .93), (1.02, .93), (1.16, .74), (1.16, -.74), (1.02, -.93), (-2.10, -.93)]
    up = lambda q, z: [(x, y, z) for x, y in q[::-1]]      # noqa: E731
    t.loft([up(a, 1.05), up(a, 1.12), up(k, 1.425)], st, smooth=0)
    for s in t.sides():
        if lived:
            weld(t, [(-2.10, .935, 1.424), (1.02, .935, 1.424), (1.46, 1.145, 1.125)], .016, st, .13)      # thick beads where the plates meet
        else:
            t.tube([(-2.10, .935, 1.424), (1.02, .935, 1.424), (1.46, 1.145, 1.125)], .013, st, 4)
        weld(t, [(1.14, .76, 1.425), (1.56, .85, 1.135)], .014, st, .10)
    t.solid([(x, y, z) for x in (-2.2, 1.6) for y in (-1.1, 1.1) for z in (.5, 1.42)])
    t.solid([(x, y, z) for x in (1.2, 2.2) for y in (-.78, .78) for z in (.45, 1.0)])
    for s in t.sides():
        with t.on((1.46, 1.145, 1.12), (-1, 0, 0), (.0, -.215, .305)):
            rivets(t, [(.10 + i * .19, .035) for i in range(0, 19, 1 if lived else 2)] + [(.54 + i * .19, .335) for i in range(0, 16, 1 if lived else 2)], .016, st)
            for x in (.95, 2.05, 3.05):                    # plates joined by a strap
                t.plate(rect(x - .045, x + .045, .02, .36), .010, st if x < 3 or not lived else TAN, e=.004)
                with t.at(0, 0, .010):
                    rivets(t, [(x + d, .07 + .075 * i) for d in (-.024, .024) for i in range(4 if lived else 0)], .010, st)
            t.decal("m_dreck", (2.75, .10, .003), (1, 0, 0), (0, 1, 0), 1.7, .22), t.decal("m_dreck", (1.0, .10, .003), (1, 0, 0), (0, 1, 0), 1.6, .20)
            with t.at(1.48, .17, 0):                       # lid over the fuel filler: hinges, handle, two bolts
                t.plate(rect(-.25, .25, -.10, .11, .03), .012, st, e=.005)
                for x in (-.15, .15):
                    t.rod((x - .035, .112, .010), (x + .035, .112, .010), .012, st, 7)
                t.tube([(-.06, -.05, .01), (-.06, -.05, .04), (.06, -.05, .04), (.06, -.05, .01)], .008, STEEL, 5, bend=.015)
            for x, w in ((.62, .9), (1.95, .8), (2.95, .9)):         # paint knocked off along both edges of the plate, dust in the middle
                t.decal("v_chips", (x, .055, .0035), (1, 0, 0), (0, 1, 0), w, .085)
                t.decal("v_chips", (x + .25, .325, .0035), (-1, 0, 0), (0, -1, 0), w, .07)
            t.decal("v_dust", (2.35, .19, .0030), (1, 0, 0), (0, 1, 0), 1.3, .30), t.decal("run_rust", (1.48, .12, .0145), (1, 0, 0), (0, 1, 0), .34, .16)
            for x in (.35, 3.52):                          # grab irons
                t.tube([(x - .11, .20, 0), (x - .11, .20, .055), (x + .11, .20, .055), (x + .11, .20, 0)], .011, st, 6, bend=.025)
            if lived:                                      # the camouflage goes on to the back
                daub(t, 3.05, .19, .62, .24, TAN, (2.36, 3.67, .004, .366), 3)
        with t.on((-2.17, .80, 1.2725), (0, -1, 0), (.14, 0, .305)):
            t.decal("grime", (0, 0, .002), (1, 0, 0), (0, 1, 0), .62, .32)
            if lived:
                daub(t, .30, .0, .40, .22, TAN, (-.10, .78, -.160, .160), 5)
        pts = [(2.34, .74), (2.30, .92), (2.14, 1.045), (-2.20, 1.045), (-2.36, .96), (-2.42, .80)]
        t.prism(pts + [(x - .003, z - .008) for x, z in reversed(pts)], .78, 1.185, st, e=0, smooth=45)
        t.tube([(x, 1.185, z - .006) for x, z in pts], .010, st, 6)
        t.tube([(2.342, .78, .74), (2.342, 1.185, .74)], .010, st, 6)
        for x, w in ((1.55, 1.1), (.2, 1.5), (-1.4, 1.5)):   # sand and chips on the mudguards
            t.decal("v_dust", (x, .99, 1.047), (1, 0, 0), (0, 1, 0), w, .36)
            t.decal("v_chips", (x + .1, 1.145, 1.0475), (-1, 0, 0), (0, -1, 0), w * .8, .07)
        t.decal("v_dust", (2.315, .98, .84), (0, 1, 0), (-.2, 0, 1), .38, .16, lift=.008), t.decal("v_chips", (2.325, .98, .785), (0, 1, 0), (-.2, 0, 1), .36, .06, lift=.009)
        t.tube([(x + .002, .99, z + .002) for x, z in pts[:3]] + [(1.60, .99, 1.047)], .008, st, 5)
        for x in (-1.6, -.5, .6, 1.6):
            t.tube([(x, 1.15, 1.035), (x, .79, .90)], .012, st, 5)
    # driver: cast hood with a visor propped open, and his hatch
    with t.at(1.16, .40, 1.28):
        t.prism(soften([(-.12, -.10), (.46, -.10), (.34, .14), (.20, .235), (-.12, .235)], [.01, .03, .06, .08, .01]), -.27, .27, st, e=.03, smooth=40)
        with t.on((.415, 0, .03), (0, 1, 0), (-.12, 0, .24)):
            t.plate(rect(-.19, .19, -.06, .075, .03), .012, BLACKP, e=.003)
            with t.at(0, .085, .01, roll=62):
                t.plate(rect(-.21, .21, -.17, 0, .03), .022, st, e=.007)
            for x in (-.15, .15):
                t.rod((x - .03, .085, .016), (x + .03, .085, .016), .014, STEEL, 7)
    with t.on((1.62, -.36, 1.21), (0, 1, 0), (-.42, 0, .21)):   # closed hatch beside it
        t.plate(rect(-.24, .24, -.15, .16, .06), .024, st, e=.009)
        for x in (-.16, .16):
            t.rod((x - .05, .165, .02), (x + .05, .165, .02), .018, st, 8)
        t.tube([(-.08, -.08, .02), (-.08, -.08, .055), (.08, -.08, .055), (.08, -.08, .02)], .010, STEEL, 6, bend=.02)
    for s in t.sides():
        lamp(t, 2.02, .98, 1.245, .085, st, foot=.19, guard=True)
        t.tube([(1.99, .98, 1.055), (1.90, .84, 1.06), (1.80, .74, 1.125)], .007, RUBBER, 4)
        t.box(2.16, 2.30, .50, .60, .52, .66, st, e=.02)   # towing eyes with shackles
        t.tube([(2.27, .55, .68), (2.38, .55, .66), (2.40, .55, .50), (2.27, .55, .50)], .020, RED, 6, bend=.05)
    engine_deck(t, st)
    for s in t.sides():
        t.tube([(-2.10, .55, 1.20), (-2.36, .55, 1.20), (-2.36, .30, 1.14)], .035, IRON, 9, bend=.06)
        t.rod((-2.36, .12, 1.14), (-2.36, .66, 1.14), .085, IRON, 20, e=.02)
        t.tube([(-2.36, .62, 1.14), (-2.36, .74, 1.14), (-2.48, .80, 1.20)], .032, IRON, 9, bend=.05)
        t.box(-2.28, -2.22, .84, 1.06, .98, 1.10, DARK, e=.008)
        t.ball((-2.285, .90, 1.04), .03, LAMPR, 8, squash=(.5, 1, 1))
        t.box(-2.32, -2.20, .40, .52, .47, .62, st, e=.02)
    with t.on((-2.235, 0, .85), (0, -1, 0), (0, 0, 1)):
        t.plate(rect(-.66, .66, -.17, .18, .04), .018, st, e=.007)
        t.bolts([(x, y) for x in (-.61, -.2, .2, .61) for y in (-.135, .145)], .014)
        t.decal("t_wende", (0, .005, .019), (1, 0, 0), (0, 1, 0), 1.24, .19)
    if not lived:
        return
    t.decal("sunflower", (1.80, .52, 1.125), (0, 1, 0), (-.76, 0, .38), .31, lift=.012)
    with t.on((1.80, 0, 1.13), (0, 1, 0), (-.76, 0, .38)):   # a piece of spare track in its holder: links on pins between two angle irons
        for i in range(5):
            x = -.40 + .125 * i
            t.plate(rect(x - .046, x + .046, -.125, .145, .012), .020, LINK, e=.004, z=.008, back=False)
            for q in (-1, 1):
                t.prism([(x - .030, .026), (x + .030, .026), (x + .016, .046), (x - .016, .046)], min(q * .118, q * .02) + .01, max(q * .118, q * .02) + .01, LINK, e=0)
        for i in range(6):
            x = -.4625 + .125 * i
            for a, b in ((-.12, -.03), (.01, .14)):
                t.rod((x, a, .020), (x, b, .020), .0165, LINK, 5)
        for y in (-.172, .168):
            t.box(-.50, .20, y, y + .022, 0, .042, st, e=.004)
            t.box(-.50, .20, y + (-.030 if y < 0 else .022), y + (0 if y < 0 else .052), 0, .008, st, e=.003)
            with t.at(0, y + (-.015 if y < 0 else .037), .008):
                t.bolts([(x, 0) for x in (-.44, -.15, .14)], .011)
    # right side: spade and tow rope in clips on the slope, a spare wheel
    with t.at(flip=True):
        with t.on((1.46, 1.145, 1.12), (-1, 0, 0), (.0, -.215, .305)):
            t.rod((1.93, .29, .035), (2.86, .29, .035), .016, WOOD, 8)
            t.tube([(1.93, .29, .035), (1.89, .24, .035), (1.84, .24, .035), (1.84, .34, .035), (1.89, .34, .035), (1.93, .29, .035)], .011, WOOD, 6)
            with t.at(2.84, .29, .030):
                t.plate(soften([(0, -.03), (.06, -.085), (.26, -.085), (.33, 0), (.26, .085), (.06, .085), (0, .03)], .03), .010, DARK, e=.003)
            for x in (2.10, 2.66):
                t.box(x - .015, x + .015, .25, .33, 0, .055, DARK, e=.005)
            P = [(3.42, .06), (2.9, .05), (2.35, .07), (2.22, .12), (2.35, .17), (2.9, .155), (3.35, .17), (3.50, .25)]
            t.tube([(x, y, .030) for x, y in P], .018, ROPE.but(col=(.40, .33, .22)), 7, bend=.06)
            for x in (2.45, 2.80, 3.25):
                t.box(x - .020, x + .020, .03, .19, .044, .052, DARK, e=.003)
                for y in (.022, .188):
                    t.box(x - .020, x + .020, y - .008, y + .008, .0, .052, DARK, e=.003)
    with t.at(.98, -1.085, 1.325, yaw=180, roll=35):
        disc(t, 0, 0, 0, .205, .09, st, tyre=.035, holes=5, bolts=0)
        t.rod((0, .0, 0), (0, .085, 0), .022, STEEL, 8)
    t.tube([(2.40, .55, .58), (2.37, .40, .56), (2.33, .15, .50), (2.31, -.10, .49), (2.35, -.38, .55), (2.40, -.55, .58)], .018, IRON, 7)                      # tow rope between the shackles


@model(5.6)
def tank(t):
    """small old tank in retirement: flowers in the muzzle, washing on a line from the gun, a gull's nest in the hatch, 5 m; camp, beside the barracks"""
    for s in t.sides():
        heavy_gear(t, CAMO)
    tank_hull(t, CAMO.but(wear=1))                         # rolled plates, the turret is cast
    with t.at(.02, 0, 1.45, yaw=52):
        tip = turret(t, CAMO.but(sl="cast", scale=.6, wear=1), 7)
    x, y = -2.08, 1.0
    t.keep = True                                          # the pole also far away, or the washing floats
    t.rod((x, y, 1.05), (x - .05, y, 2.62), .028, WOOD, 8)
    t.keep = False
    t.rod((x - .05, y - .30, 2.56), (x - .05, y + .30, 2.56), .020, WOOD, 7)
    t.box(x - .07, x + .07, y - .07, y + .07, 1.045, 1.13, DARK, e=.01)
    washing(t, tip + V((0, 0, .11)), (x - .05, y + .24, 2.58), what=("johns", "sock", "sock", "towel"))


def letters(t, text, h, deep, st):
    """raised letters with capitals h high, centred on the origin, upwards along y, standing out along z"""
    cu = bpy.data.curves.new("letters", "FONT")
    cu.body, cu.size, cu.extrude, cu.offset, cu.resolution_u, cu.align_x, cu.align_y = text, h / .70, deep, 0, 1, "CENTER", "CENTER"
    for f in ("C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(f):                              # evenly set, unlike the built-in font
            cu.font = bpy.data.fonts.load(f, check_existing=True)
            break
    cu.space_character, cu.space_word = 1.06, 1.0
    ob = bpy.data.objects.new("letters", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    t.begin()
    for p in me.polygons:
        if p.normal.z > -.5:                               # nobody sees their backs
            t.poly([me.vertices[i].co for i in p.vertices], st)
    t.end()
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.curves.remove(cu)
    bpy.data.meshes.remove(me)


def bollards(t, P, sag=.16):
    """concrete posts with a chain from one to the next"""
    for x, y in P:
        with t.at(x, y, 0):
            t.turn([(.15, 0), (.15, .07), (.09, .10), (.075, .62), (.10, .66), (.10, .70), (.06, .76), (0, .775)], STONE, 10, sts=[STONE] * 4 + [WHITE] * 3)
    for a, b in zip(P, P[1:]):
        if a[0] == b[0]:                                   # open at the back, where the wreath is carried in
            continue
        n = 12
        q = [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, .64 - sag * 4 * (i / n) * (1 - i / n)) for i in range(n + 1)]
        t.tube(q, .020, IRON, 5) if t.lod else chain(t, q)


def tuft(t, x, y, z, h, n, st):
    """clump of long arched leaves"""
    for i in range(n if t.lod == 0 else n // 2):
        a, L, w = i * 2.4 + t.rnd.uniform(-.3, .3), h * t.rnd.uniform(.7, 1.1), h * t.rnd.uniform(.07, .10)
        c, s, lean = math.cos(a), math.sin(a), t.rnd.uniform(.3, .8)
        P = [(x + c * L * lean * q * q, y + s * L * lean * q * q, z + L * (q - .35 * lean * q ** 3)) for q in (0, .55, 1)]
        k = t.rnd.uniform(.75, 1.25)
        col = st.but(col=tuple(v * k for v in st.col))
        q = [(P[0][0] + s * w * .6, P[0][1] - c * w * .6, P[0][2]), (P[0][0] - s * w * .6, P[0][1] + c * w * .6, P[0][2]), (P[1][0] - s * w, P[1][1] + c * w, P[1][2]), (P[1][0] + s * w, P[1][1] - c * w, P[1][2])]
        t.poly(q, col, smooth=70), t.poly([q[3], q[2], P[2]], col, smooth=70)
        t.poly(q[::-1], col.dark(.75), smooth=70), t.poly([P[2], q[2], q[3]], col.dark(.75), smooth=70)


def chain(t, P, r=.022, L=.40):
    """forged oval links hung along the points, every second one turned, each lying in the next"""
    run, out = 0.0, []
    for a, b in zip(P, P[1:]):
        a, b = V(a), V(b)
        d = (b - a).length
        while run < d:
            out.append((a + (b - a) * (run / d), (b - a).normalized()))
            run += L - 3.4 * r
        run -= d
    for i, (p, u) in enumerate(out):
        s = u.cross(V((0, 0, 1))).normalized()
        s = (s if i % 2 else u.cross(s)) * (L * .33 - r)
        h = u * (L / 2 - L * .33)
        ends = [(math.cos(a), math.sin(a)) for a in (-1.40, -.52, .52, 1.40)]
        t.tube([p + h + u * (L * .33 - r) * c + s * d for c, d in ends] + [p - h - u * (L * .33 - r) * c - s * d for c, d in ends], r, IRON, 5, closed=True)


def bed(t, x0, x1, y0, y1):
    """flower bed: a mound of soil with leafy clumps and blossoms, field stones round it, some of them whitewashed"""
    dx, dy, rnd = x1 - x0, y1 - y0, t.rnd
    hill = lambda u, v: .02 + .17 * (max(0, math.sin(math.pi * u) * math.sin(math.pi * v))) ** .6 * (1 + .25 * math.sin(7 * v + 2) * math.cos(5 * u)) + .02 * math.sin(23 * v + 9 * u)      # noqa: E731
    t.grid(lambda u, v: (x0 + dx * u, y0 + dy * v, hill(u, v)), 7, 14, EARTH)
    run, d = 2 * (dx + dy), 0
    while d < run:
        r = rnd.choice((.06, .075, .09, .115, .13))
        d += r * .95
        q = d % run
        x, y = (x0 + q, y0) if q < dx else (x1, y0 + q - dx) if q < dx + dy else (x1 - (q - dx - dy), y1) if q < 2 * dx + dy else (x0, y1 - (q - 2 * dx - dy))
        g = rnd.uniform(.7, 1.1)
        st = WHITE.but(col=tuple(c * g for c in WHITE.col)) if rnd.random() < .62 else CONC.but(col=tuple(c * g * .75 for c in (.56, .50, .42)))
        with t.at(x + rnd.uniform(-.03, .03), y + rnd.uniform(-.03, .03), r * .45, yaw=rnd.uniform(0, 180), pitch=rnd.uniform(-20, 20), roll=rnd.uniform(-20, 20)):
            t.ball((0, 0, 0), r, st, 6, squash=(1, rnd.uniform(.62, .95), rnd.uniform(.55, .85)))
        d += r * .95
    P = [(u, v) for v in (.10, .26, .42, .58, .74, .90) for u in (.27, .73)]
    for i, (u, v) in enumerate(P):
        u, v = u + rnd.uniform(-.06, .06), v + rnd.uniform(-.03, .03)
        x, y, z = x0 + dx * u, y0 + dy * v, hill(u, v) - .02
        tuft(t, x, y, z, rnd.uniform(.32, .48), 8, GREEN.but(col=((.11, .24, .04), (.07, .20, .05), (.20, .28, .05))[i % 3]))
        with t.at(x, y, z):
            bunch(t, 2, .15, rnd.uniform(.34, .46), .075, [BLOOM[(i + k) % 4] for k in (0, 1)])
    for i in range(4):
        u, v = rnd.uniform(.1, .9), rnd.uniform(.05, .95)
        tuft(t, x0 + dx * u, y0 + dy * v, hill(u, v) - .01, .16, 7, GREEN)


def monument_tank(t):
    """the tank freshly painted, without its garden; returns the muzzle"""
    st = S("paint", (.070, .092, .040), wear=1)
    fresh = S("paint", (.050, .105, .036), wear=.4)
    n0 = len(t.F)
    for s in t.sides():
        gear(t, st.but(col=(.088, .088, .052)), rim=S("paint", (.46, .43, .35), wear=1))
    n1 = len(t.F)
    tank_hull(t, st, lived=False)
    with t.at(.02, 0, 1.45):
        tip = turret(t, st.but(col=(.078, .090, .046)), 9, nested=False)
    sun, rnd, tone = V((.165, .172, .105)), t.rnd, {}
    for i in range(n1, len(t.F)):                          # every spring another coat, each part from another tin; faded where the sun gets at it
        f = t.F[i]
        if f[2].sl == "paint" and len(f[0]) > 2:
            n = (f[0][1] - f[0][0]).cross(f[0][2] - f[0][0])
            k = max(0, n.normalized().dot(V((-.10, .05, 1)).normalized()) - .35) / .65 if n.length > 1e-10 else 0
            g = tone.setdefault(f[5], rnd.uniform(.84, 1.18))
            c = V(f[2].col) * g
            t.F[i] = (*f[:2], f[2].but(col=tuple(c.lerp(sun, .62 * k))), *f[3:])
    for s in t.sides():
        with t.on((1.46, 1.145, 1.12), (-1, 0, 0), (.0, -.215, .305)):      # touched up with the brush, the paint ran
            daub(t, 1.22, .20, .17, .13, fresh, (.02, 3.6, .01, .36), 2), daub(t, 2.55, .17, .24, .12, fresh, (.02, 3.6, .01, .36), 6)
            for x, w in ((.72, .5), (1.95, .4), (3.2, .5)):
                t.decal("run_rust" if x < 1 else "m_nass", (x, .19, .0032), (1, 0, 0), (0, 1, 0), w if x > 1 else .3, .32)
            t.decal("run_oil", (1.48, .10, .0146), (1, 0, 0), (0, 1, 0), .24, .18)
        t.decal("run_rust", (1.98, .79 * 1, .80), (-1, 0, 0), (0, 0, 1), .4, .4)
    for y, w in ((-.10, .5), (.34, .42)):
        t.decal("m_nass", (1.47, y, 1.292), (0, 1, 0), (-.76, 0, .38), w, .34, lift=.004)
    t.decal("splat", (1.74, .10, 1.155), (0, 1, 0), (-.76, 0, .38), .40, lift=.014), t.decal("splat", (1.50, -.16, 1.275), (0, 1, 0), (-.76, 0, .38), .22, lift=.006)
    for s in t.sides():
        for x in (-1.75, -.9, 1.15):
            t.decal("run_rust", (x, 1.05, 1.26), (-1, 0, 0), (0, -.215, .305), .30, .34)
    return tip


@model(8.0)
def tank_plinth(t):
    """the same kind of tank as a monument on a swept concrete ramp, for the camp gate, 7 m"""
    sl, W = 20, 1.30
    k = math.tan(math.radians(sl))
    zc = 1.35
    top = lambda x: zc + k * x      # noqa: E731
    o = [(-3.55, .10), (-3.55, .30), (-2.9, top(-2.9) + .05), (-2.45, top(-2.45)), (2.55, top(2.55)), (2.72, top(2.55) - .02), (2.72, top(2.55) - .22), (2.2, 1.75), (1.55, 1.22), (1.20, .75), (1.10, .10)]
    o = soften(o, [0, .03, .5, .5, .04, .03, .05, .5, .5, .5, 0], 5)
    t.prism(o, -W, W, STONE, e=.03, smooth=35)
    under = [p for p in o if p[0] > 1.05 and p[1] < top(2.55) - .30 and (p[0] - 1.1) < (p[1] + .6) * .9][:]
    under = sorted(under, key=lambda p: p[1])
    fx = lambda z: next((a[0] + (b[0] - a[0]) * (z - a[1]) / max(1e-6, b[1] - a[1]) for a, b in zip(under, under[1:]) if z <= b[1]), under[-1][0])      # noqa: E731
    Z = [.36, .74, 1.12, 1.50, 1.82]                       # swept front: joints of the formwork panels, holes of their ties
    for z in Z[1:]:
        t.tube([(fx(z) + .001, y, z) for y in (-W + .02, W - .02)], .0065, GAP, 4, caps=False) if t.lod == 0 else None
    for y in (-.44, .44):
        t.tube([(fx(z) + .001, y, z) for z in [.30 + .1 * i for i in range(17)]], .0065, GAP, 4, caps=False) if t.lod == 0 else None
    for z0, z1 in zip(Z, Z[1:]) if t.lod == 0 else ():
        for y in (-.86, -.20, .20, .86):
            z = (z0 + z1) / 2
            with t.on((fx(z) + .001, y, z), (0, 1, 0), (fx(z + .05) - fx(z - .05), 0, .1)):
                t.turn([(.030, .0), (.019, .0045), (.016, .001), (0, .001)], STONE, 6, caps=False, sts=[STONE, GAP, GAP])
    for y, z, w, h in ((-.72, 1.62, 1.00, .70), (.58, 1.60, 1.30, .76)):      # rain has run down below the edge
        t.decal("m_nass", (fx(z), y, z), (0, 1, 0), (fx(z + .1) - fx(z - .1), 0, .2), w, h, bend=True)
    for s in t.sides():                                    # ribs under the ramp, recessed panels between them
        for i in range(4):
            x = -2.3 + .85 * i
            t.prism([(x, .1), (x + .16, .1), (x + .16, top(x + .16) - .16), (x, top(x) - .16)], W - .01, W + .045, STONE, e=.015)
            for z in (.55, 1.15):
                if z < top(x + .5) - .35 and t.lod == 0:
                    with t.on((x + .50, W + .001, z), (-1, 0, 0), (0, 0, 1)):
                        t.turn([(.030, .0), (.019, .0045), (.016, .001), (0, .001)], STONE, 6, caps=False, sts=[STONE, GAP, GAP])
        for x0, z in ((-1.25, .84), (-.35, 1.16)):
            t.tube([(x0, W + .001, z), (1.15, W + .001, z)], .006, GAP, 4, caps=False) if t.lod == 0 else None
        for x in (-1.0, -.15, .75, 1.9):
            t.decal("m_nass", (x, W + .07, top(x) - .10), (-1, 0, -k), (0, 0, 1), .7, .16)
        t.prism([(-2.9, top(-2.9) - .18), (2.66, top(2.66) - .28), (2.66, top(2.66) - .08), (-2.9, top(-2.9) + .02)], W - .01, W + .07, STONE, e=.02)
    t.box(-3.9, 1.9, -1.75, 1.75, 0, .12, STONE, e=.02)
    with t.at(0, 0, zc + .004, pitch=-sl):
        tip = monument_tank(t)
    with t.at(tip.x - .16, tip.y, tip.z + .055, yaw=70, scale=1.15):
        gull(t)
    with t.on((1.60, 0, .55), (0, 1, 0), (-.25, 0, 1)):    # desk with the brass plate in front of the stem
        t.plate(rect(-.98, .98, -.43, .30, .02), .16, STONE, e=.02, z=-.18)
        o = rect(-.90, .90, -.26, .26, .02)                 # cast brass: a raised frame and raised letters, only the dark ground between them is worn
        t.plate(o, .012, S("plastic", (.016, .013, .010), wear=0), e=.004, z=-.014)
        t.plate(o, .016, BRASS, e=.005, z=-.004, holes=[inset(o, .028)])
        if t.lod == 0:
            for text, y, h in (("PANZER »ERNA«", .145, .100), ("UNBESIEGT, WEIL", .0, .125), ("NIE BENUTZT", -.150, .125)):
                with t.at(0, y, -.003):
                    letters(t, text, h, .012, S("plastic", (1, .78, .36), wear=0))
        else:
            t.decal("plaque", (0, 0, 0), (1, 0, 0), (0, 1, 0), 1.60, .42)
        with t.at(0, 0, .0):
            t.bolts([(x, y) for x in (-.845, .845) for y in (-.205, .205)], .013, BRASS, h=.008)
    t.decal("splat", (2.726, .12, 2.11), (0, 1, 0), (0, 0, 1), .30), t.decal("splat2", (2.40, -.12, top(2.40) - .004), (0, 1, 0), (-1, 0, -k), .36, lift=.006)
    bed(t, 2.1, 2.95, -1.35, 1.35)
    t.rod((3.07, 1.0, 0), (3.07, 1.0, .62), .018, WOOD, 7)   # sign in the flower bed
    with t.on((3.09, 1.0, .60), (0, 1, 0), (-.25, 0, 1)):
        t.plate(rect(-.44, .44, -.065, .065, .01), .015, WOOD, e=.004)
        t.decal("t_rasen", (0, 0, .015), (1, 0, 0), (0, 1, 0), .86)
    bollards(t, [(3.2, -2.15), (-.2, -2.15), (-3.6, -2.15), (-3.6, 2.15), (-.2, 2.15), (3.2, 2.15)], .20)


# ------------------------------------------------------------ excavator


def curve(P, n=5):
    """smooth line through the points (Catmull-Rom)"""
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = [V(P[max(0, min(len(P) - 1, j))]) for j in (i - 1, i, i + 1, i + 2)]
        out += [.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3) for f in [j / n for j in range(n)]]
    return [tuple(v) for v in out] + [tuple(P[-1])]


def offset(P, f, n=5, e=0.0):
    """points (x, z) along the arm P at the share f of its half height (1 = upper edge), and e further out"""
    Q, out = curve(P, n), []
    for i, (x, z, h) in enumerate(Q):
        a, b = Q[max(0, i - 1)], Q[min(len(Q) - 1, i + 1)]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        k = f * h / 2 + (e if f > 0 else -e)
        out.append((x - (b[1] - a[1]) / L * k, z + (b[0] - a[0]) / L * k))
    return out


def arm(t, P, y0, y1, st, e=.012, n=5, holes=()):
    """box girder in the xz plane along a smooth line of (x, z, height); rounded at its ends"""
    Q = curve(P, n if t.lod == 0 else 2)
    A, B = [], []
    for i, (x, z, h) in enumerate(Q):
        a, b = Q[max(0, i - 1)], Q[min(len(Q) - 1, i + 1)]
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        nx, nz = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
        A.append((x + nx * h / 2, z + nz * h / 2))
        B.append((x - nx * h / 2, z - nz * h / 2))
    o = B + A[::-1]
    t.prism(o, y0, y1, st, e=e, smooth=35, holes=[[(x + q * math.cos(a * .5236), z + q * math.sin(a * .5236)) for a in range(12)] for x, z, q in holes])


def every(Q, d, first=.06):
    """points at the distance d along the line Q"""
    out, rest = [], first
    for a, b in zip(Q, Q[1:]):
        L = math.dist(a, b)
        while rest < L:
            out.append(tuple(p + (q - p) * rest / L for p, q in zip(a, b)))
            rest += d
        rest -= L
    return out


def flat(t, y, side):
    """frame on the side wall y of an arm; its points are (x * f, z) with the f that is returned"""
    return (t.on((0, y, 0), (-1, 0, 0), (0, 0, 1)), -1) if side > 0 else (t.on((0, y, 0), (1, 0, 0), (0, 0, 1)), 1)


def girder(t, P, y0, y1, st, lip=.018, rivet=0.0, r=.011, n=5, holes=(), edge=None):
    """welded box girder: two webs and flanges that stand out by lip; rivet: distance of the rivets along both edges"""
    m = n if t.lod == 0 else 2
    arm(t, P, y0, y1, st, n=n, holes=holes)
    for s in (1, -1):
        A, B = offset(P, s, m, .012), offset(P, s, m, -.006)
        t.loft([[(a[0], y0 - lip, a[1]), (a[0], y1 + lip, a[1]), (b[0], y1 + lip, b[1]), (b[0], y0 - lip, b[1])] for a, b in zip(A, B)], edge or st, smooth=35)
        for q in (-1, 1) if rivet and t.lod == 0 else ():
            f, k = flat(t, y1 if q > 0 else y0, q)
            with f:
                rivets(t, [(x * k, z) for x, z in every(offset(P, s, m, -.035), rivet)], r, st)


def doubler(t, o, y0, y1, st, th=.012, bolts=(), r=.014):
    """reinforcing plate with the outline o (x, z) welded onto both sides of an arm"""
    for q in (-1, 1):
        f, k = flat(t, y1 if q > 0 else y0, q)
        with f:
            t.plate([(x * k, z) for x, z in o], th, st, e=.005)
            with t.at(0, 0, th):
                t.bolts([(x * k, z) for x, z in bolts], r)


def hoses(t, Q, y, n=3, gap=.030, r=.011, clamps=.45):
    """bundle of hydraulic hoses side by side (in y) along the points (x, z), with clamps"""
    for i in range(n if t.lod == 0 else 1):
        t.tube([(x, y + (i - (n - 1) / 2) * gap, z) for x, z in Q], r, RUBBER, 6)
    for x, z in every(Q, clamps, .2) if t.lod == 0 else ():
        t.box(x - .018, x + .018, y - gap * n / 2 - .01, y + gap * n / 2 + .01, z - r * 1.5, z + r * 1.5, STEEL, e=.004)


def pivot(t, x, z, y0, y1, r, st):
    t.rod((x, y0, z), (x, y1, z), r, st, 16, e=.008)
    t.rod((x, y0 - .03, z), (x, y1 + .03, z), r * .5, STEEL, 10, e=.006)


def shovel(t, px, pz, w, st, load=True):
    """digging bucket hanging at the pin (px, pz), its mouth towards -x, its back on the ground: painted above, scraped bare below"""
    raw, h, d = STEEL.but(col=(.36, .32, .27), scale=2), w / 2, pz - .035
    q = d / .9
    with t.at(px, 0, pz), t.warp(lambda p: V((p.x, p.y * (1 - .22 * min(1, max(0, (p.x + .42) / .88))), p.z))):
        P = curve([(-.06, .11), (.18, .09), (.38, -.08 * q), (.46, -.36 * q), (.37, -.70 * q), (.10, -d), (-.42, -d * .97)], 4)
        k = len(P) - 1

        def at(v):
            i = min(int(v * k), k - 1)
            f = v * k - i
            return P[i][0] + (P[i + 1][0] - P[i][0]) * f, P[i][1] + (P[i + 1][1] - P[i][1]) * f
        for a, b, s in ((0, .5, st), (.5, 1, raw)):
            t.grid(lambda u, v: (at(a + (b - a) * v)[0], h - w * u, at(a + (b - a) * v)[1]), 2, 12, s, thick=.022)
        for s in t.sides():
            t.prism(P + [(-.36, -d * .64), (-.14, -.02)], h - .016, h + .004, raw, e=.004)
            up = [p for p in P if p[1] > -.50 * q]
            t.prism([(a - .03, b) if a > .1 else (a, b - .02) for a, b in up] + [(.20, -.58 * q), (-.22, -.46 * q), (-.12, -.04)], h + .003, h + .013, st, e=.004)
            t.tube([(a, h + .008, b) for a, b in P], .013, raw, 5)
            t.prism([(-.44, -d * .97 - .01), (-.08, -d - .012), (.10, -d + .03), (-.02, -d + .11), (-.26, -d * .80), (-.24, -d * .50), (-.15, -.16), (-.21, -.14), (-.38, -d * .62)], h + .012, h + .032, raw, e=.006)
            with t.on((0, h + .032, 0), (-1, 0, 0), (0, 0, 1)):
                t.bolts([(.30, -d * .66), (.31, -d * .80), (.22, -d * .93)], .016)
            t.prism(soften([(-.09, .09), (-.02, -.14), (.36, -.06), (.36, .10), (.26, .20), (.0, .11)], .04), .10, .135, st, e=.006)
            t.turn([(.085, .135), (.085, .155), (.06, .16)], st, 16, axis="y")
            t.decal("s_last", (.14, h * .86 + .012, -.30 * q), (-1, .2, 0), (0, 0, 1), .36, bend=True)
        for y in (-h * .60, 0, h * .60):                   # wear straps round the back
            t.loft([[(P[i][0] + (.014 if i < k * .6 else .004), y + e, P[i][1] - (.004 if i < k * .6 else .014)) for e in (.04, -.04)] for i in range(7, k - 3)], raw.dark(.75), close=False, smooth=45)
        t.rod((-.10, -h, .075), (-.10, h, .075), .035, st, 12)                                                  # tube along the upper edge
        for i in range(5):                                 # teeth in their holders
            y = -h + .05 + (w - .10) * i / 4
            t.prism([(-.48, -d * .97 - .016), (-.30, -d * .97 - .024), (-.26, -d * .97 + .05), (-.46, -d * .97 + .055)], y - .045, y + .045, raw.dark(.7), e=.006)
            t.prism([(-.64, -d * .97 + .005), (-.46, -d * .97 - .012), (-.46, -d * .97 + .048)], y - .032, y + .032, STEEL.but(col=(.50, .46, .40)), e=.006)
        t.box(-.44, -.30, -h, h, -d * .97 - .006, -d * .97 + .026, raw, e=.006)
        if load:
            t.grid(lambda u, v: (-.38 + .74 * u, -h + .02 + (w - .04) * v, -d * .97 + .07 + .42 * u + .12 * math.sin(3.1 * v) * (1 - u) + .03 * math.sin(9 * v + 7 * u) + .012 * math.sin(31 * u + 23 * v)), 9, 9, EARTH)
            for i in range(9 if t.lod == 0 else 0):        # clods on the lip, on the heel and on the ground
                t.ball((t.rnd.uniform(-.62, -.28), t.rnd.uniform(-h, h) * .9, -d * .97 + t.rnd.choice((.0, .05))), t.rnd.uniform(.022, .05), EARTH, 6, squash=(1, .8, .6))


def undercarriage(t, st, half=1.05, y=.84, w=.42):
    low = [(x, .215, .09) for x in [-half * .78 + half * 1.56 * i / 5 for i in range(6)]]
    dr, idl = (-half, .40, .24), (half, .39, .24)
    track(t, y, w, [low[0], low[-1], (*idl, .02), (0, .60, .045, .02), dr], .108, .050, .030)
    sprocket(t, dr[0], y, dr[1], dr[2] + .035, st, 15, hub=.66, deep=.05, gap=.06, th=.022)
    with t.at(dr[0], y + .115, dr[1]):                     # drive motor with its bolted cover
        t.turn([(.155, -.02), (.155, .03), (.145, .04), (.10, .045), (.095, .065), (0, .07)], st, 22, axis="y", smooth=35)
        with t.on((0, .04, 0), (-1, 0, 0), (0, 0, 1)):
            t.bolts([(.125 * math.cos(a * .7854), .125 * math.sin(a * .7854)) for a in range(8)], .012)
    for s in (-1, 1):                                      # idler: two flanges and a rim between them
        disc(t, idl[0], y + s * .05, idl[1], idl[2], .07, st, holes=5 if s > 0 else 0, bolts=0)
    t.rod((idl[0], y - .14, idl[1]), (idl[0], y + .17, idl[1]), .06, STEEL, 14, e=.01)
    steel = STEEL.but(col=(.30, .27, .23))
    for x, z, r in low:
        with t.at(x, y, z):
            t.turn([(r + .03, -.14), (r + .03, -.11), (r, -.10), (r, .10), (r + .03, .11), (r + .03, .14), (.05, .15), (0, .19)], steel, 15, axis="y", smooth=30)
    t.rod((0, y - .10, .60), (0, y + .15, .60), .045, steel, 14, e=.008)
    for s in (-1, 1):
        t.prism(soften([(-half + .20, .31), (-half * .8, .25), (half * .8, .25), (half - .12, .31), (half - .12, .46), (half * .7, .52), (-half * .7, .52), (-half + .20, .47)], .05), y + s * .165 - .013, y + s * .165 + .013, st, e=.006,
                holes=[rect(half - .46, half - .24, .35, .43, .035)] if s > 0 else ())
    t.prism([(-half + .24, .44), (half - .16, .44), (half - .24, .54), (-half + .32, .54)], y - .15, y + .15, st, e=.015)
    t.box(half - .50, half - .20, y - .05, y + .13, .355, .425, steel, e=.01)
    t.box(-.045, .045, y + .10, y + .18, .50, .62, st, e=.01)
    with t.on((0, y + .178, 0), (-1, 0, 0), (0, 0, 1)):    # guards over the rollers, with their bolts
        for a, b in ((-.62, -.10), (.10, .62)):
            t.plate(soften([(a * half, .24), (b * half, .24), (b * half - .05, .36), (a * half + .05, .36)], .03), .012, st, e=.004)
            with t.at(0, 0, .012):
                t.bolts([(a * half + .09, .30), (b * half - .09, .30)], .014)
    for x in (-.25, .12):                                  # step
        t.tube([(x, y + .17, .48), (x, y + .24, .48), (x + .13, y + .24, .48), (x + .13, y + .17, .48)], .012, st, 6, bend=.02)
    t.prism([(-.34, .30), (.34, .30), (.34, .62), (-.34, .62)], .30, y - .17, st, e=.02)
    t.solid([(x, yy, z) for x in (-half - .3, half + .3) for yy in (y - w / 2, y + w / 2) for z in (0, .75)])


def winch(t):
    """rope winch and motor seen through the windows of the rope shovel, its drum across, standing at z = 0"""
    iron, rope = GREY.but(col=(.30, .33, .30)), S("burlap", (.42, .36, .26), wear=0)
    for s in (-1, 1):
        t.prism(soften([(-.34, 0), (.34, 0), (.16, .74), (-.16, .74)], .06), s * .62 - .025, s * .62 + .025, iron, e=.01)
    t.rod((0, -.70, .60), (0, .70, .60), .045, STEEL, 12)
    with t.at(0, 0, .60):
        t.turn([(.30, -.52), (.30, -.48), (.20, -.47), (.20, -.03), (.30, -.02), (.30, .02), (.20, .03), (.20, .47), (.30, .48), (.30, .52)], iron, 24, axis="y", sts=[RED, RED, rope, RED, RED, RED, rope, RED, RED])
        for y in [-.44 + .055 * i for i in range(8)] + [.07 + .055 * i for i in range(7)] if t.lod == 0 else ():
            t.turn([(.20, y), (.222, y + .026), (.20, y + .052)], rope, 16, axis="y", caps=False)
    sprocket(t, 0, .76, .60, .42, YELLOW.dark(.8), 30, th=.05, hub=.3, deep=.03)
    sprocket(t, -.30, .76, .22, .13, YELLOW.dark(.8), 12, th=.05, hub=.5, deep=.03)


@model(6.4)
def excavator_b(t):
    """old rope shovel, its machine house of corrugated iron like a garden shed, 6.5 m; quarry, building site, beside the harbour"""
    st, rope = OLIVE.but(col=(.125, .145, .06), wear=.9), STEEL.but(col=(.20, .17, .14))
    for s in t.sides():
        undercarriage(t, OLIVE.dark(.9))
    t.turn([(.50, .48), (.50, .66), (.60, .67), (.60, .84)], DARK, 26)
    t.box(-1.75, 1.0, -1.12, 1.12, .84, 1.0, DARK, e=.02)
    for s in t.sides():
        with t.on((0, 1.121, .92), (-1, 0, 0), (0, 0, 1)):
            rivets(t, [(-.9 + .15 * i, .0) for i in range(18)], .014, DARK)
    arch = [(1.10, 2.35)] + [(1.10 * math.cos(a * math.pi / 10), 2.35 + .42 * math.sin(a * math.pi / 10)) for a in range(1, 10)] + [(-1.10, 2.35)]
    o = [(y * 1.07, z + .03) for y, z in arch]
    t.grid(lambda u, v: (-1.86 + 2.62 * u, *(lambda p, i: (p[i][0] + (p[i + 1][0] - p[i][0]) * (v * 10 - i), p[i][1] + (p[i + 1][1] - p[i][1]) * (v * 10 - i)))(o[::-1], min(9, int(v * 10 + 1e-6)))), 1, 40, S("rust", (.30, .24, .16), wear=0), smooth=40, thick=.018, back=CORR)
    far = t.lod == 2                                       # far away panes lie on the walls instead of in them
    wall = CORRG.but(col=(.15, .20, .09))
    gable = [(-1.10, 0), (1.10, 0)] + [(y, z - 1.0) for y, z in arch]
    front = [rect(-.94, -.06, .78, 1.32, .04), rect(.06, .94, .78, 1.32, .04)]
    with t.on((.53, 0, 1.0), (0, 1, 0), (0, 0, 1)):        # front wall; its two windows are swung open at the top, held by stays
        t.plate(gable, .03, wall, e=0, holes=[] if far else front)
        for q in front:
            t.plate(inset(q, -.03), .022, FRAME, e=.006, z=.028, holes=[] if far else [inset(q, .006)])
            if far:
                t.plate(q, .006, PANE, e=0, z=.052)
                continue
            y0, y1 = min(p[0] for p in q), max(p[0] for p in q)
            with t.at((y0 + y1) / 2, 1.345, .062, roll=-52):
                o = rect(y0 - y1 + .44, .44, -.55, 0, .03)
                t.plate(o, .022, FRAME, e=.006, z=-.011, holes=[inset(o, .045)])
                t.plate(inset(o, .04), .005, GLASS, e=0, z=-.002)
                for x in (-.30, .30):
                    t.rod((x - .05, .004, 0), (x + .05, .004, 0), .013, DARK, 8)
            for x in (y0 + .01, y1 - .01):
                t.rod((x, .86, .05), (x, 1.345 - .36 * math.cos(.908), .062 + .36 * math.sin(.908)), .007, STEEL, 5)
        t.plate(rect(-1.02, 1.02, -.01, .05), .012, st, e=.004, z=.028)
        rivets(t, [(-.95 + .19 * i, .02) for i in range(11)], .012, st)
    with t.on((-1.67, 0, 1.0), (0, -1, 0), (0, 0, 1)):
        t.plate(gable, .03, wall, e=0)
    for s in t.sides():
        door, big = rect(.20, .74, .74, 1.18, .04), rect(1.16, 1.92, .74, 1.14, .03)
        with t.on((.55, 1.07, 1.0), (-1, 0, 0), (0, 0, 1)):
            t.plate(rect(0, 2.22, 0, 1.36), .03, wall, e=0, holes=[] if far else [door, big])
        with t.on((.55, 1.105, 1.0), (-1, 0, 0), (0, 0, 1)):
            t.plate(rect(.08, .88, .04, 1.30, .04), .025, st, e=.008, holes=[] if far else [inset(door, .02)])
            t.plate(inset(door, -.01), .012, FRAME, e=.005, z=.022, holes=[] if far else [inset(door, .035)])
            t.plate(door, .006, PANE, e=0, z=.036) if far else None
            t.panel((.16, .12, .032), (.80, .12, .032), (.80, .62, .032), (.16, .62, .032), .010, st, e=.006, r=.03)
            t.tube([(.15, .55, .025), (.15, .55, .07), (.15, .67, .07), (.15, .67, .025)], .010, STEEL, 6, bend=.02)
            for y in (.20, 1.15):
                t.box(.80, .94, y - .03, y + .03, .024, .034, DARK, e=.003)
                t.rod((.885, y - .04, .034), (.885, y + .04, .034), .014, DARK, 7)
            t.box(1.10, 1.98, .69, .72, -.01, .09, FRAME, e=.006)
            t.plate(inset(big, -.035), .025, FRAME, e=.006, z=-.005, holes=[] if far else [inset(big, .006)])
            t.plate(big, .006, PANE, e=0, z=.022) if far else None
            t.plate(rect(.94, 2.16, .30, .60, .02), .045, BLACKP.but(col=(.03, .035, .025)), e=.008, z=-.01)
            t.decal("t_loch", (1.55, .385, .036), (1, 0, 0), (0, 1, 0), 1.18, .148), t.decal("t_grabe", (1.55, .518, .036), (1, 0, 0), (0, 1, 0), .59, .148)
    if not far:                                            # behind the panes: driver's place, winch, a lamp, cream coloured walls
        light = S("painted_wood", (.62, .58, .44), wear=0)
        t.box(-1.62, .50, -1.05, 1.05, .995, 1.02, WOOD, e=0, solid=False)
        t.box(-1.635, -1.60, -1.04, 1.04, 1.02, 2.40, light, e=0, solid=False)
        with t.at(-.72, -.10, 1.04, scale=1.25):
            winch(t)
        seat(t, -.06, .50, 1.22, S("plastic", (.34, .08, .04), wear=0), arms=True)
        t.box(-.26, .18, .28, .72, 1.02, 1.24, GREY, e=.02)
        for i, k in enumerate((RED, BLACKP, YELLOW, BLACKP)):
            lever(t, (.36, .30 + .10 * i, 1.02), (.26, .30 + .10 * i, 1.98 + .05 * (i % 2)), k, .013)
        t.rod((.20, -.30, 2.66), (.20, -.30, 2.32), .006, BLACKP, 4)
        with t.at(.20, -.30, -.12):
            t.turn([(.02, 2.46), (.12, 2.38), (.125, 2.37)], RED, 16, caps=False)
            t.ball((0, 0, 2.37), .05, LAMP, 10)
        cloth = S("canvas", (.66, .10, .06), wear=0)       # curtains, drawn aside
        def curtain(a, b, h, out):
            t.grid(lambda u, v: (a + (b - a) * (u + .25 * v * (1 - u if out < 0 else -u)), 2.33 - h * v * (1 + .04 * math.sin(9 * u)), .018 * math.sin(2 * math.pi * u * (b - a) / .075) * (.6 + .4 * v)), 10, 3, cloth, smooth=70)
        with t.on((.505, 0, 0), (0, 1, 0), (0, 0, 1)):
            for a, b, h, o in ((-.95, -.70, .52, 1), (-.28, -.05, .52, -1), (.05, .25, .52, 1), (.72, .95, .52, -1), (-.70, -.28, .13, 0), (.25, .72, .13, 0)):
                curtain(a, b, h, o)
        for s in t.sides():
            with t.on((0, 1.055, -.18), (-1, 0, 0), (0, 0, 1)):
                for a, b, h, o in ((.60, .82, .38, 1), (1.20, 1.38, .38, -1), (.82, 1.20, .11, 0), (-.35, .19, .15, 0)):
                    curtain(a, b, h, o)
        t.rod((.505, -1.0, 2.335), (.505, 1.0, 2.335), .010, BRASS, 6)
        with t.at(.20, -.52, 1.02):                        # coffee can on a shelf by the window
            t.box(-.10, .14, -.34, .34, .72, .745, light, e=.004)
            mug(t, .02, .12, .745), mug(t, .04, -.10, .745, RED)
    stack(t, -1.2, .4, 2.6, 3.2, .05)
    # jib of riveted plate girders on a heavy foot bearing
    jib, dip = [(.85, 1.17, .18), (1.9, 2.42, .38), (3.0, 3.75, .18)], [(1.05, 2.90, .16), (2.2, 1.98, .20), (3.36, 1.10, .15)]
    foot = (.85, 1.17)
    for s in t.sides():
        girder(t, jib, .20, .26, st, lip=.028, rivet=.115, n=4, holes=((1.20, 1.585, .065), (1.37, 1.79, .075), (2.47, 3.11, .075), (2.62, 3.29, .060)) if t.lod < 2 else ())
        doubler(t, soften([(1.62, 2.02), (2.02, 2.34), (2.30, 2.86), (2.14, 2.92), (1.72, 2.50), (1.52, 2.14)], .06), .20, .26, st, bolts=((1.68, 2.16), (1.80, 2.48), (2.00, 2.72), (2.16, 2.80), (2.08, 2.52)), r=.017)
        doubler(t, soften([(2.72, 3.30), (2.90, 3.44), (3.10, 3.72), (3.0, 3.86), (2.86, 3.74), (2.62, 3.42)], .05), .20, .26, st, bolts=((2.76, 3.40), (2.74, 3.50), (2.88, 3.58)), r=.015)
        for y in (.155, .305):                             # cheeks of the bearing, with ribs and a bolted sole
            t.prism(soften([(foot[0] - .22, 1.0), (foot[0] + .17, 1.0), (foot[0] + .12, 1.24), (foot[0], 1.32), (foot[0] - .12, 1.24)], [0, 0, .05, .10, .05]), y - .022, y + .022, st, e=.008)
        t.box(foot[0] - .27, foot[0] + .145, .06, .42, 1.0, 1.035, st, e=.008)
        with t.at(foot[0], 0, 1.035):
            t.bolts([(-.23, .10), (-.23, .24), (-.23, .38), (.115, .10), (.115, .38)], .02)
        t.rod((foot[0], .10, foot[1]), (foot[0], .36, foot[1]), .055, STEEL, 16, e=.008)
        t.rod((foot[0], .325, foot[1]), (foot[0], .345, foot[1]), .085, st, 16, e=.006)
        girder(t, dip, .10, .16, st, lip=.02, rivet=.15, r=.009, n=3)
        # frame on the roof that carries the jib ropes
        for p in ((-1.2, .55, 2.66), (.45, .55, 2.72)):
            t.rod(p, (-.35, .30, 3.45), .035, DARK, 9)
            t.box(p[0] - .10, p[0] + .10, .46, .64, p[2] - .04, p[2] + .012, DARK, e=.008)
        t.tube([(-.35, .25, 3.45), (3.0, .22, 3.84)], .012, rope, 5)
    t.rod((-.35, -.34, 3.45), (-.35, .34, 3.45), .04, DARK, 12, e=.008)
    for a, b in (((1.30, 1.70), (1.62, 2.06)), ((2.34, 2.98), (2.62, 3.30))):                                   # cross bracing between the two halves of the jib
        for s in (-1, 1):
            t.rod((a[0], -.20 * s, a[1]), (b[0], .20 * s, b[1]), .020, st, 7)
        for x, z in (a, b):
            t.rod((x, -.20, z), (x, .20, z), .028, st, 9)
    for y in (-.08, .08):
        disc(t, 3.0, y, 3.75, .24, .08, DARK, holes=5)
        t.tube([(3.24, y, 3.75), (3.66, y, 1.52)], .011, rope, 5)
        t.tube([(2.9, y, 3.97), (.4, y, 2.72)], .011, rope, 5)
    t.rod((3.0, -.30, 3.75), (3.0, .30, 3.75), .05, STEEL, 12, e=.008)
    for s in t.sides():
        t.rod((3.0, .27, 3.75), (3.0, .29, 3.75), .09, st, 16, e=.006)
    pivot(t, 1.95, 2.18, -.30, .30, .12, st)
    for y in (-.13, .13):                                  # saddle blocks that guide the dipper arms
        t.box(1.80, 2.10, y - .055, y + .055, 2.02, 2.34, st, e=.03)
    t.solid([(x, y, z) for x in (3.2, 4.0) for y in (-.45, .45) for z in (0, 1.1)])
    t.solid([(x, y, z) for x, z in ((.8, 1.0), (1.1, 1.0), (2.9, 3.9), (3.2, 3.7)) for y in (-.26, .26)])
    t.solid([(x, y, z) for x in (-1.75, .6) for y in (-1.12, 1.12) for z in (.84, 2.6)])
    for s in t.sides():                                    # roof hoops, a step under the door, rail to hold on
        t.tube([(-1.80, 1.17, 2.37), (.68, 1.17, 2.37)], .022, FRAME, 6)
        t.box(-.34, .46, 1.12, 1.36, .86, .90, TREAD, e=.006, solid=False)
        for x in (-.28, .40):
            t.tube([(x, 1.10, .74), (x, 1.33, .86)], .018, DARK, 7)
        t.tube([(.60, 1.06, 1.0), (.78, 1.06, 1.0), (.78, 1.06, 1.95), (.57, 1.06, 1.95)], .016, STEEL, 7, bend=.06)
        lamp(t, .82, .80, 1.42, .10, DARK, foot=.42, guard=True)
        t.box(.72, .86, .74, .86, 1.0, 1.02, DARK, e=.005)
    for x in (-1.72, .60):                                 # curved rafters in the gables
        t.tube([(x, y * 1.03, z + .01) for y, z in arch], .022, FRAME, 6)
    with t.on((-1.705, 0, 1.0), (0, -1, 0), (0, 0, 1)):      # doors at the back, a bucket and a coat on hooks
        for x in (-.72, .02):
            t.plate(rect(x, x + .70, .06, 1.42, .02), .028, st, e=.008)
            for y in (.18, 1.30):
                t.box(x + .05, x + .65, y - .035, y + .035, .028, .040, DARK, e=.004)
            t.panel((x + .08, .32, .036), (x + .62, .32, .036), (x + .62, 1.16, .036), (x + .08, 1.16, .036), .010, st, e=.007, r=.03)
        t.box(-.14, .14, .72, .76, .028, .045, STEEL, e=.005)
        t.plate(rect(-.66, .66, 1.455, 1.60, .02), .030, BLACKP.but(col=(.03, .035, .025)), e=.006, z=-.005)
        t.decal("leer", (0, 1.53, .026), (1, 0, 0), (0, 1, 0), 1.18, .15)
    t.tube([(-1.72, -.90, 1.98), (-1.80, -.90, 1.98), (-1.80, -.90, 2.02)], .007, STEEL, 5)
    with t.at(-1.84, -.90, 1.58):
        t.turn([(0, 0), (.095, 0), (.135, .26), (.142, .262), (.142, .275), (.128, .275), (.09, .02), (0, .02)], GREY, 18, caps=False)
        t.tube([(0, -.135, .26), (.02, -.10, .36), (.04, 0, .41), (.02, .10, .36), (0, .135, .26)], .005, STEEL, 5)
    with t.at(-1.78, .92, 2.10, yaw=90):
        coat(t, S("canvas", (.60, .30, .03), wear=0))
    t.tube([(3.60, -.34, 1.05), (3.66, -.32, 1.48), (3.66, .32, 1.48), (3.60, .34, 1.05)], .024, DARK, 9, bend=.10)     # bail that carries the bucket
    for y in (-.08, .08):
        t.box(3.63, 3.69, y - .025, y + .025, 1.44, 1.56, DARK, e=.008)
    with t.at(7.15, 0, 0, yaw=180):
        shovel(t, 3.75, 1.10, .92, st)


# ------------------------------------------------------------ road roller
ENAMEL = S("paint", (.045, .125, .060), wear=.6)
CREAM = S("canvas", (.66, .60, .46), wear=0)


def drum(t, x, y, z, r, w, st, spokes=8, both=False):
    """rolling drum: bright rim of thick steel, spokes and hub inside, open towards +y (both: on both sides)"""
    h = w / 2
    face = STEEL.but(col=(.46, .43, .38))
    with t.at(x, y, z):
        q = r - .045
        t.turn([(q, -h), (r - .012, -h), (r, -h + .012), (r, h - .012), (r - .012, h), (q, h), (q, h * .35), (q, -h * .35), (q, -h)], face, 40, axis="y", caps=False, smooth=25, sts=[st, face, face, face, st, st, DARK, st])
        for s, k in ((1, 1), (-1, 1 if both else 0)):
            yy = s * h * .45
            if t.lod == 2 or not k:
                t.turn([(0, yy - .01), (q, yy - .01), (q, yy + .01), (0, yy + .01)], st, 20, axis="y", caps=False, smooth=0)
                continue
            for i in range(spokes):
                a = 2 * math.pi * i / spokes
                u, n = V((math.sin(a), 0, math.cos(a))), V((math.cos(a), 0, -math.sin(a)))
                with t.on(V((0, yy, 0)) + u * r * .17, u, n):
                    t.box(0, q - r * .17, -.035, .035, -.012, .012, st, e=.004)
                    t.box(0, q - r * .17, -.010, .010, -.035, .035, st, e=.004)
        t.turn([(0, -h - .02), (r * .19, -h - .02), (r * .19, h * .75), (r * .15, h * .80), (r * .12, h + .03), (0, h + .04)], st, 20, axis="y", caps=False, smooth=35)
    t.solid([(x + r * math.cos(a * .7854), y + s * h, z + r * math.sin(a * .7854)) for a in range(8) for s in (-1, 1)])


def awning(t, x0, x1, w, z, n=9):
    """striped canvas roof on a frame, with a scalloped hem all round"""
    t.begin()                                              # one part, so that no stripe is dropped far away
    m = n * 2 + 1 if t.lod < 2 else 9
    step = .025 if t.lod == 2 else 0                       # steps between the stripes, or the reduction melts them into one colour
    rise = lambda y: .16 * (1 - (y / (w / 2)) ** 2)      # noqa: E731
    a, b = CREAM, S("canvas", (.34, .05, .03), wear=0)
    L = x1 - x0
    for i in range(m):                                     # stripes run across the roof and down the hem
        s = a if i % 2 else b
        u0, u1 = x0 + L * i / m, x0 + L * (i + 1) / m
        t.grid(lambda u, v: (u0 + (u1 - u0) * u, -w / 2 + w * v, z + step * (i % 2) + rise(-w / 2 + w * v) - .012 * math.sin(math.pi * ((u + i) / m * 3 % 1)) * (1 - abs(2 * v - 1) ** 4)), 1, 10, s, thick=.008, smooth=50)
        for q in t.sides():
            t.grid(lambda u, v: (u1 + (u0 - u1) * u, w / 2 + .012 + .02 * v + .006 * math.sin(9 * i + v * 3), z + .006 - v * (.10 + .075 * math.sin(math.pi * u))), 5, 2, s, thick=.006)
    k = round(w / (L / m))
    for e, x in ((1, x1), (-1, x0)):
        for i in range(k):
            s = a if i % 2 else b
            y0, y1 = -w / 2 + w * i / k, -w / 2 + w * (i + 1) / k
            if e < 0:
                y0, y1 = y1, y0
            t.grid(lambda u, v: (x + e * (.006 + .02 * v), y0 + (y1 - y0) * u, z + rise(y0 + (y1 - y0) * u) + .004 - (1 - v) * (.10 + .075 * math.sin(math.pi * u))), 5, 2, s, thick=.006)
    t.end()


def steering(t, a, b, r, st=PLASTIC):
    """steering wheel of radius r at b on a column from a"""
    A, B = V(a), V(b)
    t.rod(A, B, .018, DARK, 8)
    u = (B - A).normalized()
    x = V((0, 1, 0))
    with t.on(B, x, u.cross(x)):
        t.tube([(r * math.cos(i * math.pi / 8), r * math.sin(i * math.pi / 8), 0) for i in range(16)], .014, st, 6, closed=True)
        for i in range(4):
            t.rod((0, 0, -.03), (r * math.cos(i * 1.5708 + .5), r * math.sin(i * 1.5708 + .5), 0), .008, STEEL, 5)
        t.ball((r, 0, .03), .022, BLACKP, 8)


def sweep(t, P, side, st, n=5, p=2.6):
    """cast bar along points (x, y, z, half width along side, half height across it), oval to square in section"""
    Q = curve(P, n if t.lod == 0 else 2)
    m, S_ = (16, 8, 6)[t.lod], V(side).normalized()
    R = []
    for i, q in enumerate(Q):
        u = V(Q[min(len(Q) - 1, i + 1)][:3]) - V(Q[max(0, i - 1)][:3])
        N = S_.cross(u).normalized()
        f = lambda v: math.copysign(abs(v) ** (2 / p), v)      # noqa: E731
        R.append([V(q[:3]) + S_ * q[3] * f(math.cos(2 * math.pi * (j + .5) / m)) + N * q[4] * f(math.sin(2 * math.pi * (j + .5) / m)) for j in range(m)])
    t.loft(R, st, smooth=60)


def breakfast(t):
    """pan with two fried eggs"""
    if t.lod:
        return
    t.turn([(0, 0), (.12, 0), (.15, .035), (.142, .035), (.115, .008), (0, .008)], BLACKP, 20, caps=False)
    t.box(.14, .34, -.014, .014, .024, .036, BLACKP, e=.004)
    for x, y in ((.045, .03), (-.045, -.025)):
        egg(t, x, y)


def egg(t, x, y):
    with t.at(x, y, .008):
        t.turn([(.056, 0), (.046, .007), (0, .008)], WHITE, 11, caps=False)
        t.ball((0, 0, .006), .022, S("plastic", (.80, .36, .02), wear=0), 9, squash=(1, 1, .7))


@model(4.8)
def road_roller(t):
    """old three-wheel road roller with a striped awning, 4.6 m; runway, village street, somebody fries eggs on its bonnet"""
    st, red = ENAMEL, RED.but(col=(.42, .05, .03))
    R, xr, xf, rf = .74, -1.10, 1.55, .54
    for s in t.sides():
        drum(t, xr, .84, R, R, .48, red, 10)
        drum(t, xf, .30, rf, rf, .56, red, 8)
        # mudguard close over the rear drum
        a0, a1 = 25, 172
        t.grid(lambda u, v: (xr + (R + .065) * math.cos(math.radians(a1 + (a0 - a1) * v)), 1.12 - .54 * u, R + (R + .065) * math.sin(math.radians(a1 + (a0 - a1) * v))), 2, 20, st, thick=.012)
        t.tube([(xr + (R + .06) * math.cos(math.radians(a0 + (a1 - a0) * i / 18)), 1.12, R + (R + .06) * math.sin(math.radians(a0 + (a1 - a0) * i / 18))) for i in range(19)], .014, st, 6)
        for a in range(a0 + 12, a1, 21) if t.lod == 0 else ():                                                  # rivets and a seam on it
            q = math.radians(a)
            c, z = math.cos(q), math.sin(q)
            with t.on((xr + (R + .065) * c, 0, R + (R + .065) * z), (0, 1, 0), (-z, 0, c)):
                rivets(t, [(.62, 0), (1.08, 0)], .010, st)
        for a in (72, 128):
            q = math.radians(a)
            with t.on((xr + (R + .067) * math.cos(q), .85, R + (R + .067) * math.sin(q)), (0, 1, 0), (-math.sin(q), 0, math.cos(q))):
                t.plate(rect(-.265, .265, -.025, .025), .006, st, e=.002)
        # scrapers
        t.box(xr - R - .10, xr - R - .01, .62, 1.06, R - .02, R + .02, DARK, e=.005)
        t.tube([(xr - R - .06, .84, R), (xr - R - .12, .84, R + .18), (xr - .60, .60, R + .28)], .018, DARK, 6)
    t.rod((xr, -.70, R), (xr, .70, R), .09, DARK, 14)
    # frame, engine and bonnet
    t.box(-1.62, .98, -.34, .34, .58, .92, DARK, e=.03)
    for s in t.sides():                                    # frame girder with flanges and rivets
        t.box(-1.62, 1.0, .34, .375, .58, .62, st, e=.006, solid=False), t.box(-1.62, 1.0, .34, .375, .86, .90, st, e=.006, solid=False)
        with t.on((1.0, .342, 0), (-1, 0, 0), (0, 0, 1)):
            t.plate(rect(0, 2.6, .60, .88), .008, st, e=0)
            rivets(t, [(.1 + .18 * i, .74) for i in range(8)], .016, st)
    hood(t, [(-.34, .44, .90, 1.62, .17, .03), (.30, .43, .90, 1.60, .17, .03), (.92, .40, .90, 1.55, .16, .03)], st, caps=(True, False))
    hood(t, [(.90, .44, .82, 1.64, .20, .03), (.94, .455, .80, 1.66, .20, .035), (1.02, .455, .80, 1.66, .20, .035), (1.05, .43, .84, 1.63, .19, .03)], BRASS, caps=(True, True))
    with t.on((1.052, 0, 1.22), (0, 1, 0), (0, 0, 1)):
        o = rect(-.33, .33, -.32, .30, .12)
        t.plate(o, .005, BLACKP.but(shade=.5), e=0)
        t.plate(inset(o, -.03), .022, BRASS, e=.008, holes=[o])
        for i in range(12 if t.lod == 0 else 6):
            z = -.28 + .55 * i / (11 if t.lod == 0 else 5)
            t.box(-.325, .325, z - .008, z + .008, .004, .014, DARK, e=0)
    with t.at(.98, 0, 1.69):
        t.turn([(.05, 0), (.05, .03), (.07, .04), (.075, .06), (.07, .08), (.03, .10), (.016, .15), (.022, .165), (.012, .18), (0, .185)], BRASS, 20, smooth=40)
    for s in t.sides():
        with t.on((.86, .406, 0), (-1, .032, 0), (0, 0, 1)):   # two doors on a hinge rod, latches, straps
            for x0 in (.03, .60):
                t.plate(rect(x0, x0 + .54, .95, 1.415, .03), .012, st, e=.006)
                with t.at(0, 0, .012):
                    louvres(t, 5, x0 + .06, .088, 1.20, 1.38, st), louvres(t, 5, x0 + .06, .088, .985, 1.16, st)
                    for x in (x0 + .05, x0 + .49):         # straps of the hinge
                        t.plate(rect(x - .018, x + .018, 1.385, 1.435), .006, st, e=.002)
                        rivets(t, [(x, 1.40)], .008, BRASS)
                    with t.at(x0 + .27, .965, 0):          # latch
                        t.box(-.03, .03, -.012, .022, 0, .012, BRASS, e=.004)
                        t.tube([(-.014, .01, .008), (-.014, .05, .020), (.014, .05, .020), (.014, .01, .008)], .005, BRASS, 5)
            for i in range(9):
                t.rod((.02 + .127 * i, 1.437, .008), (.135 + .127 * i, 1.437, .008), .012, BRASS if i % 2 else st, 8)
            t.plate(rect(-.02, 1.20, .905, .93), .012, st, e=.004)
            rivets(t, [(.02 + .115 * i, .917) for i in range(11)], .008, BRASS)
        t.tube([(-.36, .30, 1.64), (.90, .28, 1.58)], .010, BRASS, 6)
    # swan neck over the front roll, cast fork with a king pin
    sweep(t, [(.80, 0, .74, .17, .15), (1.10, 0, .78, .16, .14), (1.26, 0, 1.00, .14, .11), (1.33, 0, 1.28, .12, .10), (1.46, 0, 1.45, .11, .085), (1.60, 0, 1.47, .10, .075)], (0, 1, 0), st)
    with t.at(1.0, 0, 0):                                  # flange that bolts the neck to the frame
        t.prism(soften([(-.03, .58), (.025, .58), (.025, .94), (-.03, .94)], .01), -.27, .27, st, e=.01)
        with t.on((.025, 0, .76), (0, 1, 0), (0, 0, 1)):
            t.bolts([(s * .225, z) for s in (-1, 1) for z in (-.13, 0, .13)], .022)
    with t.at(xf, 0, 0):
        sweep(t, [(0, s * y, z, a, b) for s, y, z, a, b in ((-1, .655, .47, .060, .030), (-1, .660, .85, .070, .032), (-1, .600, 1.10, .085, .045), (-1, .36, 1.205, .11, .055), (1, 0, 1.22, .15, .065),
              (1, .36, 1.205, .11, .055), (1, .600, 1.10, .085, .045), (1, .660, .85, .070, .032), (1, .655, .47, .060, .030))], (1, 0, 0), st)
        t.turn([(.175, 1.24), (.195, 1.25), (.20, 1.265), (.20, 1.29), (.19, 1.30), (.14, 1.31), (.115, 1.335), (.11, 1.37), (.11, 1.52), (.12, 1.55), (.15, 1.565), (.155, 1.58), (.155, 1.60), (.14, 1.615), (.075, 1.635), (.06, 1.66), (.05, 1.685), (0, 1.69)], st, 36, smooth=42)
        for i in range(8 if t.lod == 0 else 0):            # bolts and ribs of the head
            a = math.pi * (i + .5) / 4
            with t.at(.17 * math.cos(a), .17 * math.sin(a), 1.298):
                t.turn([(.020, 0), (.017, .016)], STEEL, 6, smooth=0)
            if i % 2:
                with t.at(0, 0, 0, yaw=math.degrees(a) - 22.5):
                    t.prism([(.10, 1.30), (.185, 1.30), (.18, 1.315), (.115, 1.43), (.10, 1.43)], -.010, .010, st, e=.003)
        with t.at(0, 0, 1.545, roll=90):                   # toothed ring and worm of the steering
            sprocket(t, 0, 0, 0, .235, STEEL.but(col=(.36, .33, .29)), 30, th=.035, hub=.45, deep=.02)
        t.rod((-.12, -.262, 1.545), (.12, -.262, 1.545), .030, BRASS, 12, e=.004)
        for x in (-.15, .15):
            t.box(x - .025, x + .025, -.31, -.215, 1.50, 1.59, st, e=.012)
            t.box(x - .02, x + .02, -.24, -.06, 1.535, 1.56, st, e=.005)
        for s in t.sides():                                # bearing caps of the roll
            t.rod((0, .60, rf), (0, .72, rf), .095, st, 22, e=.012)
            t.rod((0, .72, rf), (0, .745, rf), .045, BRASS, 14, e=.008)
            with t.on((0, .72, rf), (-1, 0, 0), (0, 0, 1)):
                t.bolts([(.068 * math.cos(a), .068 * math.sin(a)) for a in (.78, 2.36, 3.93, 5.5)], .013)
        t.box(-.62, -.56, -.57, .57, .60, .64, DARK, e=.005)                                                       # scraper on its two arms
        for s in t.sides():
            t.tube([(-.59, .55, .62), (-.57, .70, .62), (-.05, .70, .66)], .016, DARK, 7, bend=.05)
    with t.at(0, 0, 0):                                    # steering shaft along the bonnet to the stand
        joint = (1.18, -.50, 1.28)
        t.tube([(1.44, -.262, 1.545), (1.36, -.29, 1.53), joint], .016, STEEL, 8)
        t.rod(joint, (-.44, -.50, 1.14), .016, STEEL, 8)
        t.ball(joint, .032, DARK, 10)
        t.box(-.54, -.40, -.54, -.44, 1.06, 1.20, st, e=.02)
        t.rod((-.47, -.46, 1.14), (-.40, 0, 1.16), .016, STEEL, 8)
        t.box(.80, .84, -.52, -.42, 1.215, 1.27, DARK, e=.008)
        t.rod((-.47, -.49, .95), (-.47, -.49, 1.08), .022, DARK, 8)
    lamp(t, 1.20, .56, 1.44, .105, BRASS, foot=.20), lamp(t, 1.20, -.62, 1.44, .105, BRASS, foot=.20)
    for s in t.sides():
        y = .56 if s > 0 else .62
        t.tube([(1.0, .40, 1.10), (1.17, y, 1.10), (1.17, y, 1.26)], .016, DARK, 7, bend=.05)
    with t.at(.42, 0, 0):                                  # chimney with a brass crown and a rolled rim
        t.turn([(.15, 1.585), (.155, 1.62), (.15, 1.64), (.115, 1.66), (.088, 1.70), (.080, 1.74), (.076, 2.0)], DARK, 32, smooth=50, caps=False, sts=[BRASS] * 3 + [DARK] * 3)
        t.turn([(.076, 1.985), (.090, 1.99), (.094, 2.005), (.088, 2.02), (.088, 2.05), (.097, 2.10), (.115, 2.145), (.138, 2.175), (.150, 2.185), (.156, 2.20), (.153, 2.213), (.142, 2.217), (.130, 2.205), (.105, 2.165), (.08, 2.10), (.065, 2.04), (0, 2.04)], BRASS, 32, smooth=50, caps=False, sts=[BRASS] * 13 + [BLACKP.but(shade=.5)] * 3)
        for z in (1.80, 1.93):
            t.turn([(.078, z - .012), (.085, z - .008), (.085, z + .008), (.078, z + .012)], BRASS, 32, caps=False)
    with t.at(.02, -.10, 1.648, yaw=35):
        breakfast(t)
    # stand
    t.box(-1.95, -.34, -.56, .56, .90, .95, TREAD, e=.01, solid=False)
    t.panel((-.345, .44, .95), (-.345, -.44, .95), (-.345, -.44, 1.60), (-.345, .44, 1.60), .01, st, e=0)
    with t.on((-.36, .0, 1.44), (0, -1, 0), (0, 0, 1)):
        t.plate(rect(-.26, .26, -.10, .10, .05), .02, BRASS, e=.008)
        t.decal("gauges", (0, 0, .022), (1, 0, 0), (0, 1, 0), .44)
    steering(t, (-.36, .0, 1.15), (-.72, 0, 1.72), .24, BRASS)
    with t.at(-1.28, 0, .95):                              # sprung iron seat
        t.tube([(.20, 0, 0), (-.16, 0, .06), (.0, 0, .44)], .026, DARK, 7, bend=.16)
        t.grid(lambda u, v: (.22 - .46 * u, -.25 + .5 * v, .46 + .26 * max(0, u - .55) ** 1.5 * 3 + .05 * (2 * v - 1) ** 2 - .03 * math.sin(math.pi * min(1, u * 1.6))), 8, 8, red, thick=.014)
    for y in (-.34, -.24):
        lever(t, (-.60, y, .95), (-.72, y, 1.50), r=.012, knob=red)
    with t.at(-1.72, 0, .95):                              # water tank for the drums
        t.rod((0, -.50, .24), (0, .50, .24), .20, st, 24, e=.03)
        for y in (-.30, .30):
            t.box(-.14, .14, y - .03, y + .03, 0, .12, DARK, e=.006)
        for y in (-.475, .475):
            t.turn([(.200, y - .012), (.209, y), (.200, y + .012)], st, 24, axis="y", caps=False)
        t.decal("t_platt", (-.18, 0, .315), (0, -1, 0), (.45, 0, 1), .50, .24, bend=True)
        t.rod((0, .2, .42), (0, .2, .48), .045, BRASS, 16, e=.006)
    t.tube([(-1.90, .44, 1.10), (-2.02, .44, 1.02), (-2.02, -.44, 1.02), (-1.90, -.44, 1.10)], .014, IRON, 6, bend=.05)
    t.box(-2.12, -1.94, -.07, .07, .74, .86, DARK, e=.02)
    for s in t.sides():                                    # posts on bolted feet, with a curl at the top
        for x in (-1.88, .78):
            if x < 0:
                t.tube([(x, .50, .955), (x, .50, 1.05), (x, .66, 1.28), (x, .66, 2.62)], .024, BLACKP, 9, bend=.12)
                with t.at(x, .50, .95):
                    t.plate(rect(-.065, .065, -.055, .055, .015), .014, BLACKP, e=.004)
                    with t.at(0, 0, .014):
                        t.bolts([(a, b) for a in (-.045, .045) for b in (-.036, .036)], .011, STEEL, 6)
            else:
                t.tube([(x, .375, .74), (x, .57, .74), (x, .66, .90), (x, .66, 2.62)], .024, BLACKP, 9, bend=.14)
                with t.on((x, .352, .74), (-1, 0, 0), (0, 0, 1)):
                    t.plate(rect(-.07, .07, -.07, .07, .015), .016, BLACKP, e=.004)
                    with t.at(0, 0, .016):
                        t.bolts([(a, b) for a in (-.048, .048) for b in (-.048, .048)], .012, STEEL, 6)
            t.rod((x, .66, 1.52), (x, .66, 1.56), .032, BRASS, 12, e=.006)
            t.tube([(x, .66, 2.34), (x + (.16 if x < 0 else -.16), .66, 2.46), (x + (.30 if x < 0 else -.30), .66, 2.61)], .010, BRASS, 6, bend=.1)
        t.rod((-2.10, .66, 2.625), (1.02, .66, 2.625), .018, BLACKP, 7)
    awning(t, -2.16, 1.08, 1.72, 2.64)
    if t.lod == 0:                                         # kettle on a hook
        t.tube([(-1.88, .66, 1.70), (-1.88, .76, 1.70), (-1.88, .77, 1.76)], .006, STEEL, 5)
    t.solid([(x, y, z) for x in (-.34, 1.05) for y in (-.44, .44) for z in (.6, 1.62)])
    t.solid([(x, y, z) for x in (-2.1, 1.0) for y in (-.8, .8) for z in (2.55, 2.8)])
    t.solid([(x, y, z) for x in (-1.95, -.34) for y in (-.56, .56) for z in (.6, .95)])


# ------------------------------------------------------------ tracked carrier and its load
def crate(t, L, W, H, mark=None, st=WOOD, lid=True):
    """box of boards with corner battens, origin in the middle of its bottom"""
    t.begin()
    t.box(-L / 2, L / 2, -W / 2, W / 2, 0, H, st, e=.005, skip="" if lid else "t", solid=False)
    b = .045
    for x in (-L / 2 + b, L / 2 - b):
        for s in (-1, 1):
            t.box(x - b, x + b, min(s * W / 2, s * (W / 2 + .018)), max(s * W / 2, s * (W / 2 + .018)), 0, H, st, e=.004)
    for z in (.045, H - .045):
        for s in (-1, 1):
            t.box(min(s * L / 2, s * (L / 2 + .018)), max(s * L / 2, s * (L / 2 + .018)), -W / 2, W / 2, z - .045, z + .045, st, e=.004)
    t.end()
    if mark:
        for s in t.sides():
            t.decal(mark, (0, W / 2, H / 2), (-1, 0, 0), (0, 0, 1), (L - .20) * .95, lift=.005)


def duck(t, r):
    """rubber duck, its body of radius r"""
    y = S("plastic", (.78, .48, .02), wear=0)
    t.ball((0, 0, r * .75), r, y, 14, squash=(1.25, 1, .78))
    t.ball((r * .62, 0, r * 1.75), r * .62, y, 14)
    t.rod((-r * .8, 0, r * 1.0), (-r * 1.5, 0, r * 1.45), r * .34, y, 9, r2=.01)
    t.ball((r * 1.25, 0, r * 1.66), r * .22, S("plastic", (.70, .16, .02), wear=0), 9, squash=(1.3, 1.1, .5))
    for s in t.sides():
        t.ball((r * 1.08, r * .30, r * 1.95), r * .10, BLACKP, 7)


def bananas(t, hands=(9, 9, 9, 8, 8, 7, 5)):
    """a whole bunch of bananas on its thick stem, its rope tied at the origin: hands of fruit grow out of thick crowns, each turned on round the stem, and
    bend up to the light; the lowest are small and green"""
    brown, tip = S("wood", (.55, .50, .22), wear=0), S("plastic", (.055, .038, .024), wear=0)
    ripe, neck = [S("plastic", c, wear=0) for c in ((.64, .43, .035), (.56, .40, .04), (.60, .36, .03), (.40, .39, .05), (.22, .31, .045))], S("plastic", (.30, .34, .06), wear=0)
    d, rnd, n = .078, t.rnd, len(hands)
    t.begin()
    t.tube([(0, 0, .14), (.004, 0, .02), (0, 0, -.10)], .012, ROPE, 6)
    for z in (-.075, -.055, -.035) if t.lod == 0 else ():
        t.turn([(.032, z - .01), (.040, z), (.032, z + .01)], ROPE, 10, caps=False)
    t.tube([(.02, 0, -.02), (0, 0, -.10), (0, .004, -.16 - d * n), (.015, .02, -.27 - d * n), (.04, .03, -.33 - d * n)], [.030, .036, .028, .018, .012], brown, 8)
    if t.lod == 0:                                         # the purple flower at its end
        with t.at(.045, .034, -.39 - d * n):
            t.turn([(0, -.06), (.026, -.035), (.036, .0), (.026, .045), (.010, .075)], S("plastic", (.16, .03, .06), wear=0), 9, caps=False, smooth=70)
    m = (5, 3, 2)[t.lod]
    for k, fruits in enumerate(hands):
        fruits = fruits if t.lod == 0 else fruits // 2 + 1
        a0, z0, big = 2.4 * k + rnd.uniform(-.2, .2), -.17 - d * k, 1.10 - .060 * k
        col = ripe[min(4, (0, 1, 0, 2, 1, 3, 4)[k] + (rnd.random() < .2))]
        with t.at(.030 * math.cos(a0), .030 * math.sin(a0), z0, yaw=math.degrees(a0)):      # crown
            t.ball((0, 0, 0), .034, neck, 7, squash=(.8, 1.5, .7))
        for i in range(fruits):
            f = 2 * i / (fruits - 1) - 1
            upper = i % 2                                  # two rows, one lies on the other
            L, a1 = .215 * big * rnd.uniform(.86, 1.10) * (1 - .12 * abs(f)), 1.30 * f + rnd.uniform(-.09, .09)
            e, h, P = .040, z0 + .020 * upper - .012, []
            th, bow = -.15 + .50 * upper + rnd.uniform(-.12, .12), rnd.uniform(1.35, 1.75)
            for j in range(m + 1):
                w = a0 + a1 * (.45 + .55 * min(1, j / m * 1.4))
                P.append(V((e * math.cos(w), e * math.sin(w), h)))
                g = th + bow * ((j + .5) / m) ** 1.15
                e, h = e + L / m * math.cos(g), h + L / m * math.sin(g)
            R = [.011, .019, .0262, .0262, .0160, .006] if m == 5 else [.012, .024, .022, .008] if m == 3 else [.016, .030, .012]
            n0 = len(t.F)
            own = ripe[rnd.randrange(3)] if col in ripe[:3] and rnd.random() < .35 else col
            t.tube(P, [q * big ** .5 for q in R], own, 6, caps=False)
            N = (len(t.F) - n0) // m
            for j in range(n0, len(t.F)) if t.lod == 0 else ():      # green neck, black tip
                s_ = (j - n0) // N
                if s_ in (0, m - 1):
                    t.F[j] = (*t.F[j][:2], neck if s_ == 0 else tip, *t.F[j][3:])
    t.end()


def sack(t, x, y, z, yaw=0, L=.54, W=.34, H=.17, st=BURLAP, sag=(0, 0)):
    """full sack lying on its side: sewn flat ends with ears, creases that run out from the seams; sag = how far its ends hang down"""
    ph = [t.rnd.uniform(0, 6) for _ in range(4)]

    def skin(u, v):
        s, a = 2 * u - 1, 2 * math.pi * v
        f = max(0, 1 - abs(s) ** 4.2) ** .5                # how full it is here: nothing at the sewn ends
        c, d = math.cos(a), math.sin(a)
        e = (abs(c) ** 2.6 + abs(d) ** 2.6) ** (-1 / 2.6)
        pleat = abs(s) ** 3 * (.030 * math.sin(5 * a + ph[0]) + .018 * math.sin(9 * a + ph[1]))
        dent = .035 * math.sin(3 * a + 4 * s + ph[2]) + .030 * math.sin(7 * s + ph[3]) * (d > 0)
        w = W / 2 * (.80 + .20 * f) * (1 + dent * f) + pleat * .3
        h = H / 2 * max(.07, f) * (1 + dent) + pleat * .5 * (f > .05)
        zz = H / 2 + e * d * h * (1 if d > 0 else .86) - .018 * (1 - s * s) * (d > 0)
        return (s * L / 2, e * c * w, zz - (sag[0] if s < 0 else sag[1]) * abs(s) ** 1.8)
    with t.at(x, y, z, yaw=yaw):
        t.grid(skin, 12, 11, st, smooth=80)
        if t.lod == 0:
            for s in (0, 1):                               # seam with its thread, two ears
                q = [V(skin(s, v)) for v in (0, .5)]
                o = V((.012 if s else -.012, 0, 0))
                t.tube([q[0] + o, (q[0] + q[1]) / 2 + o * 1.4, q[1] + o], .008, st.dark(.7), 5)
                for p in q:
                    with t.at(*(p + o)):
                        t.ball((0, 0, 0), .026, st, 5, squash=(1, .8, .62))


def pad(t, L, W, h, st, n=5):
    """quilted canvas cushion, flat below, n channels side by side along x, piping round its edge"""
    f = lambda q: max(0, 1 - abs(2 * q - 1) ** 5) ** .45      # noqa: E731
    t.grid(lambda u, v: ((u - .5) * L, (v - .5) * W, .02 + (h - .02) * f(u) * f(v) * (.80 + .20 * abs(math.sin(math.pi * n * u)) ** .6)), n * 3, 6, st, smooth=70)
    t.box(-L / 2, L / 2, -W / 2, W / 2, 0, .025, st.dark(.8), e=.008, solid=False)
    t.tube([(x, y, .025) for x, y in rect(-L / 2, L / 2, -W / 2, W / 2, .03)], .007, st.dark(.6), 4, closed=True)


def tube_seat(t, x, y, z, st=CANVAS):
    """seat of bent tube with two canvas cushions, the lower one .42 above z"""
    with t.at(x, y, z):
        for s in t.sides():
            t.tube([(.25, .20, 0), (.25, .20, .33), (-.23, .20, .29), (-.37, .20, .92), (-.37, 0, .92)], .015, OLIVE, 6, bend=.07)
            t.rod((-.22, .20, .0), (-.22, .20, .31), .014, OLIVE, 7)
            for X in (.25, -.22):
                t.box(X - .03, X + .03, .17, .23, 0, .012, OLIVE, e=.004)
        t.rod((.24, -.20, .33), (.24, .20, .33), .014, OLIVE, 7)
        with t.at(.02, 0, .32, pitch=-4):
            pad(t, .46, .48, .115, st, 4)
        with t.on((-.275, 0, .645), (.215, 0, 1), (0, 1, 0)):
            with t.at(roll=180):
                pad(t, .48, .46, .10, st, 4)


def jerrycan(t, st=OLIVE):
    """canister .34 x .16 x .46"""
    with t.on((-.17, .08, 0), (1, 0, 0), (0, 0, 1)):
        o = soften([(0, 0), (.34, 0), (.34, .36), (.24, .44), (0, .44)], .04)
        t.plate(o, .16, st, e=.02)
        q = soften([(.05, .06), (.29, .06), (.29, .32), (.22, .38), (.05, .38)], .04)
        t.plate(q, .008, st, e=.007, z=.16, back=False)
    for y in (-.045, 0, .045):
        t.tube([(-.13, y, .43), (-.10, y, .485), (.0, y, .485), (.03, y, .43)], .008, st, 5)
    t.rod((.09, 0, .40), (.125, 0, .455), .030, DARK, 10, e=.005)


def load(t, x0, x1, W, z):
    """supplies packed on the floor z from x0 to x1, half width W"""
    L = x1 - x0
    with t.at(x0 + .42, W - .36, z):
        crate(t, .76, .60, .50, "kartoffeln")
        with t.at(.0, -.02, .505, yaw=6):
            crate(t, .70, .50, .36, "enten", lid=False)
            t.box(-.33, .33, -.23, .23, .10, .20, BURLAP, e=.03)
            for x, y, a, r in ((-.17, .05, 200, .115), (.13, .07, -30, .125), (.0, -.12, 60, .10)):
                with t.at(x, y, .20, yaw=a):
                    duck(t, r)
    with t.at(x0 + .40, -W + .36, z):
        crate(t, .72, .62, .44, "socken")
    for i, (x, y, zz, a, sag) in enumerate(((.42, -W + .30, .44, 8, (0, 0)), (.38, -W + .46, .595, 80, (.03, .05)), (1.02, -W + .24, 0, 90, (0, 0)), (1.02, -W + .25, .155, 84, (.0, .03)),
                                            (1.36, -W + .24, 0, 92, (0, 0)), (1.35, -W + .26, .155, 97, (.0, .02)), (1.17, -W + .27, .30, 5, (.03, .03)))):
        if x < L:
            sack(t, x0 + x, y, z + zz, a, st=S("burlap", ((.50, .40, .26), (.42, .34, .22), (.55, .46, .33))[i % 3], wear=0, scale=.6), sag=sag)
    with t.at(x0 + 1.12, W - .34, z):                      # small barrel on end
        t.turn([(.205, 0), (.255, .20), (.262, .30), (.255, .40), (.205, .60), (.19, .60), (.19, .575), (0, .575)], WOOD, 20, caps=False, smooth=40)
        for h, r in ((.07, .226), (.19, .256), (.41, .256), (.53, .226)):
            t.turn([(r, h - .018), (r + .006, h - .015), (r + .006, h + .015), (r, h + .018)], DARK, 20, caps=False)


def carrier_gear(t, st, a=-1.55, b=1.45):
    y, w = .80, .30
    low = [(x, .30, .235) for x in (a + .42, a + 1.05, a + 1.95)]
    drive, idl = (a, .52, .22), (b, .50, .22)
    track(t, y, w, [low[0], low[-1], (*idl, .02), (.35, .69, .07, .04), (-.55, .69, .07, .03), drive], .125, .03, .03, "tank")
    for x, z, r in low:
        disc(t, x, y, z, r, .15, st, tyre=.04, holes=6)
        t.rod((x, .62, z), (x, y, z), .04, DARK, 9)
    for x0, x1 in ((a + .42, a + 1.05),):
        t.tube([(x0, y + .11, .33), ((x0 + x1) / 2, y + .11, .47), (x1, y + .11, .33)], .026, st, 7, bend=.12)
    for x in (.35, -.55):
        t.rod((x, y - .12, .69), (x, y + .12, .69), .07, st, 14, e=.01)
    sprocket(t, drive[0], y, drive[1], drive[2] + .03, st, 15, gap=.15, th=.024, hub=.55, deep=.04)
    disc(t, idl[0], y, idl[1], idl[2], .15, st, holes=5)
    t.solid([(x, yy, z) for x in (a - .25, b + .25) for yy in (y - w / 2, y + w / 2) for z in (.0, .8)])


@model(4.8)
def tracked_carrier(t):
    """little cargo tractor: round nose, folding windscreen, loading bed full of supplies, 4.4 m; camp, harbour, jungle track"""
    st = CAMO
    for s in t.sides():
        carrier_gear(t, st, -1.72, 1.40)
    t.prism(soften([(-2.0, .60), (-1.8, .36), (1.35, .36), (1.75, .58), (1.75, .80), (-2.0, .80)], .08), -.60, .60, DARK, e=.015)
    nose = [(.62, .58, .78, 1.28, .20, .04), (1.10, .55, .76, 1.24, .20, .05), (1.55, .49, .70, 1.15, .19, .05), (1.74, .46, .64, 1.10, .18, .04), (1.79, .43, .66, 1.07, .16, .035)]
    wide = lambda x, e: [(lambda a, b, f: (x, *[p + (q - p) * f + d for p, q, d in zip(a[1:], b[1:], (e, 0, e, 0, 0))]))(a, b, (x - a[0]) / (b[0] - a[0])) for a, b in zip(nose, nose[1:]) if a[0] <= x <= b[0]][0]      # noqa: E731
    nb = len(t.F)
    X = [.62 + .0978 * i for i in range(12)] + [1.79] if t.lod == 0 else [q[0] for q in nose]
    with t.warp(dents([((.95, .22, 1.30), .12, (0, 0, -.014)), ((1.28, -.25, 1.26), .10, (0, .004, -.013)), ((1.15, .55, 1.05), .09, (0, -.012, 0)), ((1.40, .34, 1.20), .08, (0, -.003, -.010))])):
        hood(t, [wide(min(1.7899, x), 0) for x in X], st, smooth=60)
    if t.lod == 0:
        scuff(t, nb, .16)
        F = t.F[nb:]
        stamp(t, F, (1.14, 0, 1.28), (1, 0, 0), (0, 1, 0), 1.05, .95, "v_dust", lo=.45)
        for s in (-1, 1):
            stamp(t, F, (1.62, s * .26, 1.14), (0, s, 0), (1, 0, .1), .44, .10, "v_chips", lo=.45)
            stamp(t, F, (1.12, s * .56, 1.085), (-s, 0, 0), (0, 0, 1), .85, .085, "v_chips")
            stamp(t, F, (1.05, s * .57, .84), (-s, 0, 0), (0, 0, 1), .85, .13, "v_chips")
            stamp(t, F, (.77, s * .47, 1.25), (0, -s, 0), (-1, 0, .2), .36, .07, "v_chips", lo=.3)
    for x0, x1 in ((.625, .70), (1.50, 1.535), (1.72, 1.765)):                                                  # cowl strip, pressed rib, rim of the radiator shell
        hood(t, [wide(x0, .002), wide(x0 + .006, .012), wide(x1 - .006, .012), wide(x1, .002)], st, caps=(False, False), smooth=30)
    top = [(x, 0, z1 + lift) for x, _, _, z1, _, lift in (wide(.70, 0), *nose[1:3], wide(1.72, 0))]
    for i in range(10):                                    # the bonnet is split in the middle: hinge in knuckles
        f0, f1 = .70 + 1.02 * i / 10, .70 + 1.02 * (i + .9) / 10
        g = lambda x: next(a[2] + (b[2] - a[2]) * (x - a[0]) / (b[0] - a[0]) for a, b in zip(top, top[1:]) if x <= b[0] + 1e-6)      # noqa: E731
        t.rod((f0, 0, g(f0) + .004), (f1, 0, g(f1) + .004), .010, STEEL if i % 2 else st, 7)
    for s in t.sides():
        for y in (.035,):
            t.tube([(x, y, z + .001) for x, _, z in top], .004, st, 4)
        low = [(x, w + .002, z1 - r - .01) for x, w, _, z1, r, _ in (wide(.70, 0), *nose[1:3], wide(1.72, 0))]
        t.tube(low, .007, st, 5)                           # edge of the lid on the side wall
        for x in (.86, 1.42):                              # catches
            _, w, _, z1, r, _ = wide(x, 0)
            with t.on((x, w + .002, z1 - r - .01), (-1, .07, 0), (0, 0, 1)):
                t.box(-.024, .024, -.085, -.045, 0, .016, STEEL, e=.004)
                t.tube([(-.014, -.06, .014), (-.014, .012, .022), (.014, .012, .022), (.014, -.06, .014)], .005, STEEL, 5)
                t.box(-.022, .022, .006, .024, 0, .018, STEEL, e=.004)
        with t.at(1.14, .30, 1.262, roll=-14):             # handle
            t.tube([(-.07, 0, 0), (-.07, 0, .035), (.07, 0, .035), (.07, 0, 0)], .008, STEEL, 6, bend=.02)
    with t.on((1.79, 0, .865), (0, 1, 0), (0, 0, 1)):        # grille of upright slots
        for i in range(9):
            x = -.32 + .08 * i
            t.plate(rect(x - .022, x + .022, -.16, .15 - .25 * max(0, abs(x) - .2), .02), .004, BLACKP.but(shade=.4), e=0)
            t.box(x + .026, x + .054, -.17, .15 - .25 * max(0, abs(x) - .2), 0, .018, st, e=.006) if i < 8 else None
        t.decal("emblem", (0, .0, .022), (1, 0, 0), (0, 1, 0), .20)
    t.prism(soften([(1.78, .44), (1.88, .46), (1.90, .58), (1.78, .60), (1.78, .585), (1.875, .565), (1.86, .475), (1.78, .455)], .008), -.66, .66, st, e=.003)      # pressed bumper on two brackets
    for s in t.sides():
        t.box(1.70, 1.86, .34, .42, .48, .56, DARK, e=.008)
        with t.on((1.893, .38, .52), (0, 1, 0), (-.17, 0, 1)):
            t.bolts([(-.05, 0), (.05, 0)], .016)
        t.tube([(1.84, .50, .585), (1.95, .50, .585), (1.95, .58, .585), (1.84, .58, .585)], .014, RED, 7, bend=.03)
    for s in t.sides():
        pts = soften([(1.86, .66), (1.80, .80), (1.58, .90), (-1.96, .90), (-2.10, .80)], .07)
        pts = [(1.86, .66)] + [p for p in pts if (1.86, .66) != p]
        t.prism(pts + [(x - .002, z - .006) for x, z in reversed(pts)], .58, .98, st, e=0, smooth=50)           # thin sheet with a rolled edge and pressed beads
        t.tube([(x, .98, z - .006) for x, z in pts], .009, st, 6)
        t.tube([(1.862, .58, .66), (1.862, .98, .66)], .009, st, 6)
        for y in (.69, .87):
            t.tube([(x, y, z + .001) for x, z in pts if x > .6] + [(.74, y, .901)], .007, st, 5)
        with t.at(0, 0, .90):
            rivets(t, [(.72 + .14 * i, .605) for i in range(7)] + [(.72 + .14 * i, .955) for i in range(6)], .008, st)
        for x, w in ((1.10, .95), (-.90, 1.3)):            # sand lies on it, the paint is trodden off at the edge and round the step
            t.decal("v_dust", (x, .78, .9075), (1, 0, 0), (0, 1, 0), w, .36)
        t.decal("v_chips", (1.05, .935, .9035), (-1, 0, 0), (0, -1, 0), 1.0, .07), t.decal("v_chips", (.45, .925, .9035), (-1, 0, 0), (0, -1, 0), .7, .10)
        t.decal("m_scuff", (.98, .78, .9085), (1, 0, 0), (0, 1, 0), .8, .30), t.decal("v_chips", (1.08, .64, .9035), (1, 0, 0), (0, 1, 0), .8, .05)
        t.decal("v_dust", (1.69, .78, .860), (0, 1, 0), (-.22, 0, .10), .38, .20, lift=.011), t.decal("v_chips", (1.775, .78, .822), (0, 1, 0), (-.22, 0, .10), .38, .06, lift=.012)
        for x in (1.30, 1.62):                             # stays under the mudguard
            t.tube([(x, .96, .885 if x < 1.5 else .87), (x, .80, .78), (x, .59, .66)], .010, DARK, 6)
        lamp(t, 1.50, .78, 1.07, .080, st, foot=.17, guard=True)
        t.tube([(1.47, .78, .905), (1.40, .68, .915), (1.34, .565, .93)], .006, RUBBER, 4)
        with t.on((1.13, .550, .88), (-1, .0625, 0), (0, 0, 1)):
            louvres(t, 6, .03, .065, 0, .15, st)
        # side of the driver's place: pressed sheet with a low cut-out to step over
        o = [(.64, .88), (.64, 1.30), (.52, 1.34), (.40, 1.10), (-.02, 1.08), (-.16, 1.34), (-.30, 1.34), (-.30, .88)]
        o = soften(o, [.0, .06, .08, .12, .12, .08, .02, 0], 4)
        t.prism(o, .948, .956, st, e=.002)
        t.tube([(x, .952, z) for x, z in o if z > .9], .011, st, 6)                                               # edge rolled round a wire
        for k, h in ((soften([(.57, .93), (.57, 1.22), (.50, 1.24), (.42, 1.03), (.24, 1.02), (.24, .93)], .03), .012), (soften([(.16, .93), (.16, 1.02), (-.06, 1.02), (-.18, 1.26), (-.25, 1.26), (-.25, .93)], .03), .012)):
            t.prism(k, .953, .953 + h, st, e=.010, smooth=70)
        with t.on((0, .958, 0), (-1, 0, 0), (0, 0, 1)):
            rivets(t, [(-.61, .94 + .09 * i) for i in range(4)] + [(.28, .94 + .09 * i) for i in range(4)] + [(-.56 + .12 * i, .898) for i in range(8)], .008, st)
        t.tube([(.485, .965, 1.02), (.485, 1.00, 1.02), (.535, 1.00, 1.18), (.535, .965, 1.18)], .009, STEEL, 6, bend=.02)
        t.tube([(.34, .955, .87), (.34, 1.03, .84), (.34, 1.03, .60), (.02, 1.03, .60), (.02, 1.03, .84), (.02, .955, .87)], .013, DARK, 7, bend=.03)      # stirrup
        t.box(.04, .32, .99, 1.07, .597, .617, TREAD, e=.005)
    t.panel((.64, -.965, .88), (.64, .965, .88), (.64, .965, 1.30), (.64, -.965, 1.30), .012, st, e=.004)
    with t.on((.642, 0, 0), (0, 1, 0), (0, 0, 1)):
        for s in (-1, 1):
            rivets(t, [(s * .93, .95 + .08 * i) for i in range(5)] + [(s * (.63 + .08 * i), 1.275) for i in range(4)], .008, st)
            t.plate(rect(min(s * .64, s * .90), max(s * .64, s * .90), .96, 1.22, .03), .008, st, e=.007)
    with t.at(.62, 0, 1.30, pitch=-12):                    # windscreen
        o, k = rect(-.94, .94, 0, .52, .07), [rect(-.90, -.02, .04, .48, .05), rect(.02, .90, .04, .48, .05)]
        with t.on((0, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate(o, .024, st, e=.008, holes=k)
            for q in k:
                t.plate(inset(q, -.01), .005, GLASS, e=0, z=.012)
                t.plate(inset(q, -.006), .007, RUBBER, e=.003, z=.022, holes=[inset(q, .012)], back=False)
            t.rod((-.5, .46, .03), (-.35, .12, .038), .007, BLACKP, 5)
            for x in (-.72, 0, .72):                       # hinges at the foot, wing nuts at the sides
                t.rod((x - .05, .0, .018), (x + .05, .0, .018), .014, STEEL, 8)
                t.plate(rect(x - .03, x + .03, -.06, -.005, .01), .008, st, e=.003, z=.012)
            for x in (-.95, .95):
                t.rod((x - .012, .20, .012), (x + .012, .20, .012), .028, STEEL, 12, e=.004)
    t.box(-.32, .62, -.93, .93, .82, .86, TREAD, e=0, solid=False)
    tube_seat(t, .02, .46, .86), tube_seat(t, .02, -.46, .86)
    steering(t, (.60, .46, 1.10), (.36, .46, 1.46), .18)
    t.box(.50, .62, .12, .80, 1.10, 1.28, BLACKP, e=.02)
    t.decal("gauges", (.497, .46, 1.20), (0, -1, 0), (0, 0, 1), .34)
    lever(t, (.25, .05, .85), (.15, .05, 1.35)), lever(t, (.25, -.05, .85), (.10, -.05, 1.32), RED)
    # bed
    X0, X1, W, Z = -2.10, -.32, 1.00, .95
    t.box(X0, X1, -W, W, Z - .05, Z, DARK, e=.008, solid=False)
    for i in range(9):
        y = -W + .03 + i * .2155
        t.box(X0 + .03, X1 - .02, y, y + .209, Z, Z + .022, WOOD, e=.004, skip="b")
    for z in (.05, .20, .35):                              # boards all round
        for s in t.sides():
            t.box(X0, X1, W - .014, W + .014, Z + z, Z + z + .125, WOOD, e=.006)
        for x in (X0, X1):
            t.box(x - .014, x + .014, -W - .014, W + .014, Z + z, Z + z + .125, WOOD, e=.006, solid=False)
    for s in t.sides():
        for x in (X0 + .06, (X0 + X1) / 2, X1 - .06):
            t.box(x - .025, x + .025, W + .014, W + .034, Z - .10, Z + .49, st, e=.005)
            with t.on((x, W + .034, Z), (-1, 0, 0), (0, 0, 1)):
                t.bolts([(0, .11), (0, .26), (0, .41)], .010, STEEL, 5)
        t.rod((X0 - .02, W - .06, Z - .05), (X0 - .02, W - .06, Z + .5), .02, st, 8)
        t.box(X0 - .05, X0 - .0, .62, .82, .78, .88, DARK, e=.01)
        t.ball((X0 - .05, .72, .83), .032, LAMPR, 8, squash=(.5, 1, 1))
    for x in (1.22, 1.05):
        with t.at(x, -.80, .90, yaw=90):
            jerrycan(t, OLIVE.but(wear=1) if x > 1.1 else RED.but(col=(.27, .034, .022), wear=1))
            for z, h, turn in ((.045, .09, 1), (.37, .08, -1)):      # scuffed to the metal at the foot and the shoulders
                t.decal("v_chips", (0, -.0805, z), (turn, 0, 0), (0, 0, turn), .29, h, lift=.0006)
                t.decal("v_chips", (-.1705, 0, z), (0, -turn, 0), (0, 0, turn), .12, h, lift=.0006)
            t.decal("m_scuff", (.02, -.0885, .20), (1, 0, 0), (0, 0, 1), .22, .20, lift=.0006)
    with t.at(1.135, -.80, .90):                           # carrier: tray and rail of angle iron on four posts, webbing straps over the top with a buckle
        x0, x1, y0, y1 = -.185, .185, -.192, .192
        for z, h in ((.0, .045), (.235, .032)):
            for y, q in ((y0, -1), (y1, 1)):
                t.box(x0 - .006, x1 + .006, min(y, y + q * .007), max(y, y + q * .007), z, z + h, st, e=.002)
            for x, q in ((x0, -1), (x1, 1)):
                t.box(min(x, x + q * .007), max(x, x + q * .007), y0, y1, z, z + h, st, e=.002)
        for x in (x0, x1):
            for y in (y0, y1):
                t.box(x - .013, x + .013, y - .013, y + .013, 0, .275, st, e=.003)
        for y in (-.085, .085):
            P = [(x1 + .010, .02), (x1 + .010, .30), (x1 - .012, .435), (.10, .500), (.0, .470), (-.10, .500), (x0 + .012, .435), (x0 - .010, .30), (x0 - .010, .02)]
            t.loft([[(x + a, y + q * .019, z + b) for a, b, q in ((-.0, -.0, -1), (.0, .0, 1), (.0025, .004, 1), (.0025, .004, -1))] for x, z in P], STRAP, smooth=50)
            t.box(x1 + .009, x1 + .020, y - .028, y + .028, .30, .352, STEEL, e=.003)
            t.box(x1 + .012, x1 + .024, y - .014, y + .014, .285, .385, STRAP.dark(.7), e=.002)
    t.decal("t_banane", (X0 - .016, 0, Z + .26), (0, -1, 0), (0, 0, 1), 1.40, .17)
    load(t, X0 + .06, X1, W - .03, Z + .022)
    # bows over the bed carry the bananas
    for x in (-.42, -2.02):
        t.tube([(x, W - .03, Z + .4), (x, W - .03, 2.35), (x, -W + .03, 2.35), (x, -W + .03, Z + .4)], .020, BLACKP, 8, bend=.25)
    t.rod((-2.02, 0, 2.345), (-.42, 0, 2.345), .018, BLACKP, 8)
    for x, s, y, k in ((-.80, 1.0, 0, (8, 9, 8, 7, 6)), (-1.52, 1.10, .0, (9, 9, 9, 8, 7, 5))):
        for d in (-.018, 0, .018):                         # the rope is wound round the bar
            t.tube([(x + d, .026 * math.cos(a * 1.05), 2.345 + .026 * math.sin(a * 1.05)) for a in range(6)], .010, ROPE, 5, closed=True)
        with t.at(x, 0, 2.20, scale=s, yaw=x * 200):
            bananas(t, k)
    t.solid([(x, y, z) for x in (X0, X1) for y in (-W, W) for z in (.8, Z + .5)])
    t.solid([(x, y, z) for x in (.6, 1.8) for y in (-.6, .6) for z in (.4, 1.2)])
