"""Crawler machines and a road roller: bulldozer, tank (also as a monument), excavator, tracked carrier. Tracks: belt(), track()."""
import math

from kit import (BLACKP, BURLAP, CAMO, CANVAS, CONC, CORRG, DARK, EARTH, GLASS, GREY, LAMP, LAMPO, LAMPR, OLIVE, PANE, PLASTIC, RED, RUBBER, S, STEEL, TREAD, V, WHITE, WOOD, YELLOW, inset, model, rect, soften)

LINK = S("steel", (.150, .132, .112), wear=.9)
CHROME = S("steel", (.90, .90, .88), wear=0)
IRON = S("rust", (.17, .145, .12), wear=.3)
BRASS = S("steel", (.62, .40, .12), wear=0)
LEATHER = S("plastic", (.10, .052, .028), wear=0)
STONE = CONC.but(scale=.55)
FRAME = S("painted_wood", (.50, .46, .34), wear=0)
GREEN = S("plastic", (.065, .13, .030), wear=0)
ROPE = S("burlap", (.55, .47, .32), wear=0)
DOZER = YELLOW.but(wear=.8)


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
    high: height of the bars outside. kind: dozer = flat shoes with one bar, tank = cast links with guide horns"""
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
                t.rod((-.5 * p, -.10, -rail * .5), (-.5 * p, .10, -rail * .5), rail * .30, tip, 6)
                with t.at(0, 0, .018):
                    t.bolts([(x * p, yy) for x in (-.12, .22) for yy in (-.075, .075)], .012, STEEL, 5)
            else:
                t.prism([(-.47 * p, -.012), (.47 * p, -.012), (.47 * p, .012), (.36 * p, .022), (-.36 * p, .022), (-.47 * p, .012)], -h + .012, h - .012, st, e=0)
                for s in (-1, 1):                          # two bars, set off against each other like a waffle
                    t.prism([(-.30 * p, .02), (.30 * p, .02), (.17 * p, high), (-.17 * p, high)], min(s * h * .96, s * h * .12), max(s * h * .96, s * h * .12), st, e=0)
                    t.box(-.60 * p, -.40 * p, s * (h - .016) - .016, s * (h - .016) + .016, -.022, .024, tip, e=0, skip="b")
                if i % 2:
                    t.prism([(-.30 * p, -.01), (-.10 * p, -rail - .045), (.10 * p, -rail - .045), (.30 * p, -.01)], -.016, .016, st, e=0)


def disc(t, x, y, z, r, w, st, tyre=0, holes=0, bolts=6, rim=None):
    """road wheel, its face towards +y: dished disc with hub, rubber tyre of thickness tyre, holes as dark insets, rim: another colour for its rim"""
    h, q = w / 2, r - tyre
    with t.at(x, y, z):
        if tyre:
            t.turn([(q, -h * .92), (r * .97, -h), (r, -h * .7), (r, h * .7), (r * .97, h), (q, h * .92)], RUBBER, 20, axis="y", caps=False, smooth=40)
        k = q
        t.turn([(0, -h * .5), (k * .8, -h * .5), (k * .9, -h * .9), (k, -h * .9), (k * .92, h * .96), (k * .84, h * .30), (k * .44, h * .52), (k * .38, h * .95), (k * .24, h * 1.05), (k * .20, h * 1.45), (0, h * 1.5)], st, 18, axis="y", caps=False, smooth=32, sts=[st] * 4 + [rim or st] * 2 + [st] * 5)
        if t.lod == 0:
            for i in range(bolts):
                a = 2 * math.pi * i / bolts
                with t.on((k * .31 * math.sin(a), h * .98, k * .31 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                    t.turn([(k * .035 + .004, 0), (k * .03 + .003, .012)], STEEL, 6, smooth=0)
            for i in range(holes):
                a = 2 * math.pi * (i + .5) / holes
                with t.on((k * .63 * math.sin(a), h * .43, k * .63 * math.cos(a)), (1, 0, 0), (0, 0, -1)):
                    t.turn([(k * .125, 0), (k * .105, .012), (0, .0121)], st, 8, caps=False, smooth=30, sts=[st, BLACKP.but(shade=.35)])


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
    cut = [soften([((r - deep) * f * math.cos(a), (r - deep) * f * math.sin(a)) for f, a in ((.55, c - .24), (.84, c - .36), (.86, c), (.84, c + .36), (.55, c + .24))], .03) for c in [2 * math.pi * (i + .5) / k for i in range(k)]] if k else []
    for yy in ((-gap / 2, gap / 2) if gap else (0,)):
        with t.on((x, y + yy, z), (1, 0, 0), (0, 0, -1)):
            t.plate(o, th, st, e=.006, z=-th / 2, holes=cut if yy == gap / 2 else ())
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
            t.turn([(r, 0), (r * .72, r * .55), (0, r * .8)], st, 5, caps=False, smooth=80)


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
        t.grid(lambda u, v: (x + dx * .6 * u, y0 + (y1 - y0) * v, .002 + deep * math.sin(math.pi * min(1, u * 1.15)) * (1 - abs(2 * v - 1) ** 6)), 4, 5, st)
        t.box(x + dx * .55, x + dx * .62, y0 + .01, y1 - .01, .0, .005, BLACKP.but(shade=.3), e=0)


def lamp(t, x, y, z, r=.10, st=OLIVE, yaw=0, pitch=0, foot=.10, guard=False):
    """round head lamp on a stalk that stands foot below its middle"""
    with t.at(x, y, z):
        t.rod((-.03, 0, -foot - r * .2), (-.03, 0, -r * .5), .016, DARK, 7)
        with t.at(yaw=yaw, pitch=pitch):
            t.turn([(0, -r * 1.05), (r * .45, -r * .98), (r * .85, -r * .5), (r, 0), (r * 1.05, r * .15), (r * 1.05, r * .30), (r * .92, r * .36), (r * .88, r * .22), (0, r * .26)], st, 18, axis="x", caps=False, sts=[st] * 5 + [STEEL, STEEL, LAMP])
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
    t.box(.10, 1.46, -.27, .27, .90, 1.42, DARK, e=.04)
    for s in t.sides():
        for i in range(4):                                 # exhaust manifold, filters, pipes: seen under the open bonnet
            x = .35 + .27 * i
            t.tube([(x, .24, 1.28), (x, .36, 1.28), (x + .04, .36, 1.40)], .032, IRON, 7, bend=.04)
        t.rod((.28, .36, 1.40), (1.25, .36, 1.40), .040, IRON, 9)
        t.rod((.35, .33, .98), (.35, .33, 1.20), .055, RED, 12, e=.01)
        t.rod((.55, .33, .98), (.55, .33, 1.20), .055, WHITE, 12, e=.01)
        t.box(.80, 1.15, .27, .38, .95, 1.15, DARK, e=.02)
    hood(t, [(.02, .47, 1.44, 1.84, .20, .03), (.55, .465, 1.44, 1.83, .20, .03), (1.20, .45, 1.44, 1.80, .19, .03), (1.56, .44, 1.44, 1.77, .18, .03)], DOZER, caps=(True, False))
    for s in t.sides():
        t.tube([(.04, .473, 1.445), (1.55, .442, 1.445)], .012, DOZER, 6)
        with t.on((1.30, .449, 1.47), (-1, .018, 0), (0, 0, 1)):
            louvres(t, 9, 0, .10, 0, .15, DOZER)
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
        t.turn([(0, -.70), (.20, -.70), (.235, -.67), (.24, -.64), (.24, .64), (.235, .67), (.20, .70), (0, .70)], DOZER, 24, axis="y", caps=False, smooth=40)
        for y in (-.42, .42):
            t.turn([(.243, y - .03), (.250, y), (.243, y + .03)], DARK, 24, axis="y", caps=False)
            t.box(-.14, .16, y - .03, y + .03, -.38, -.10, DARK, e=.01)
        t.rod((.0, .15, .22), (.0, .15, .29), .05, STEEL, 12, e=.008)
        t.decal("leer", (-.235, 0, .05), (0, -1, 0), (-.2, 0, 1), .70, bend=True)
    t.box(-1.98, -1.50, -.36, .36, .45, .98, DOZER, e=.04)                             # gear box end with hook
    with t.on((-1.98, 0, .74), (0, -1, 0), (0, 0, 1)):
        t.bolts([(x, y) for x in (-.28, 0.01, .28) for y in (-.20, .18)], .02)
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
def sheet(t, left, right, h, st, sway=.02, x0=0):
    """hanging cloth: left and right edge as (x at the top, x at the bottom), h long, in the plane y = 0 of the frame, downwards from z = 0"""
    def f(u, v):
        a, b = left[0] + (left[1] - left[0]) * v, right[0] + (right[1] - right[0]) * v
        x = a + (b - a) * u
        return x0 + x, sway * (v ** .7) * math.sin(x * 17 + v * 2 + x0) + .05 * v * v, -h * v - .012 * math.sin(u * math.pi) * (1 - v)
    t.grid(f, 6, 6, st, thick=.006, smooth=75)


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
    wool, red, blue, striped = S("canvas", (.62, .58, .48), wear=0), S("canvas", (.42, .06, .04), wear=0), S("canvas", (.13, .23, .36), wear=0), S("canvas", (.55, .40, .10), wear=0)
    for i, k in enumerate(what):
        f = (s + W[k] / 2) / L
        p = A + (B - A) * f - V((0, 0, sag * 4 * f * (1 - f)))
        s += W[k] + gap
        slope = math.degrees(math.atan2((B.z - A.z) / L - sag * 4 / L * (1 - 2 * f), 1))
        with t.at(*p, yaw=yaw, pitch=-slope), t.at(0, 0, .01):
            if k == "johns":                               # long underwear
                sheet(t, (-.17, -.19), (.17, .19), .26, wool)
                for q in (-1, 1):
                    with t.at(q * .10, 0, -.245):
                        sheet(t, (-.088, -.055), (.088, .055), .52, wool, .015, q * .01)
                        t.box(-.06, .06, .035, .065, -.56, -.50, wool.dark(.8), e=.01)
            elif k == "shirt":
                sheet(t, (-.23, -.25), (.23, .25), .62, blue, .03)
                for q in (-1, 1):
                    t.tube([(q * .22, .0, -.05), (q * .33, .015, -.20), (q * .36, .03, -.44)], [.075, .065, .055], blue, 8)
                t.tube([(-.07, .012, -.005), (0, .02, -.07), (.07, .012, -.005)], .014, blue.dark(.8), 5)
            elif k == "towel":
                sheet(t, (-.22, -.22), (.22, .22), .58, striped)
            else:
                o = soften([(-.05, 0), (-.045, -.20), (-.03, -.30), (.13, -.30), (.14, -.23), (.05, -.19), (.05, 0)], [.005, .03, .05, .05, .04, .05, .005])
                with t.on((0, .006, 0), (1, 0, 0), (0, 0, 1)):
                    t.plate(o, .016, red, e=.006)
                    t.plate(rect(-.054, .054, -.05, .004), .022, wool, e=.005, z=-.003)
            for x in (-.35, .35) if k != "sock" else (0,):
                if t.lod == 0:
                    t.box(x * W[k] * .62 - .008, x * W[k] * .62 + .008, -.014, .016, -.035, .045, WOOD, e=.003)


def flower(t, p, n, r, col, petals=6):
    """blossom at p looking along n"""
    n = V(n)
    with t.on(p, n.orthogonal(), n.cross(n.orthogonal())):
        for i in range(petals):
            a = 2 * math.pi * i / petals
            c, s, d = math.cos(a), math.sin(a), .42
            q = [(r * .15 * c, r * .15 * s, .0), (r * .75 * math.cos(a - d), r * .75 * math.sin(a - d), r * .24), (r * c, r * s, r * .20), (r * .75 * math.cos(a + d), r * .75 * math.sin(a + d), r * .24)]
            t.poly(q, col, smooth=0)
            t.poly([(x, y, z - .002) for x, y, z in q[::-1]], col.dark(.7))
        t.ball((0, 0, r * .10), r * .28, YELLOW if col is not YELLOW else LEATHER, 7, squash=(1, 1, .6))


PETAL = [S("plastic", c, wear=0) for c in ((.55, .03, .05), (.72, .70, .62), (.62, .16, .30), (.70, .30, .02))]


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


def flowerbox(t, L):
    """window box, L long, hung up at its back (y = 0), its rim at z = 0"""
    t.begin()
    o = [(.02, 0), (.20, 0), (.17, -.17), (.04, -.17)]
    with t.on((-L / 2, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.plate(o, L, WOOD, e=.008)
    t.box(-L / 2 + .02, L / 2 - .02, .04, .18, -.03, .004, EARTH, e=0)
    t.box(-L / 2 - .012, L / 2 + .012, .19, .212, -.045, .012, WOOD, e=.005)
    t.end()
    k = max(3, round(L / .17))
    for i in range(k):
        with t.at(-L / 2 + L * (i + .5) / k, .11, 0, roll=-12 + 10 * (i % 2)):
            bunch(t, 4, .12, .26 + .04 * (i % 3), .045)


def nest(t):
    """nest of twigs around the point 0 with a gull that does not intend to move"""
    twig = S("wood", (1, 1, 1), wear=0)
    t.turn([(.10, 0), (.25, .02), (.27, .07), (.21, .12), (.15, .07), (0, .05)], S("burlap", (.20, .14, .07), wear=0), 14)
    for i in range(32 if t.lod == 0 else 0):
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
def spin(z, f, b, w, n, cast=0.0, p=2.3):
    """section of a cast turret, seen from above: f to the front, b to the back, w to each side"""
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        q = (abs(c) ** p + abs(s) ** p) ** (-1 / p) * (1 + cast * (math.sin(5 * a + z * 9) + math.sin(9 * a - z * 14)))
        out.append((q * c * (f if c > 0 else b), q * s * w, z))
    return out


def turret(t, st, up, nested=True, name="erna"):
    """rounded cast turret, 0 = middle of its ring; returns the muzzle in world axes. up = elevation in degrees"""
    n = (30, 20, 12)[t.lod]
    Z = [(-.03, .74, .78, .74), (.05, .78, .84, .78), (.09, .90, 1.02, .89), (.20, .97, 1.13, .95), (.34, .96, 1.13, .95), (.46, .88, 1.05, .88), (.56, .74, .90, .75), (.63, .56, .68, .57), (.665, .30, .40, .32)]
    t.loft([spin(z, f, b, w, n, .006) for z, f, b, w in Z], st, smooth=75, caps=(False, True))
    t.turn([(.86, -.02), (.86, .02), (.80, .035)], DARK, 30, caps=False)
    if t.lod == 0:                                         # seam left by the mould
        t.tube([(x * 1.002, y * 1.002, z) for x, y, z in spin(.285, .967, 1.132, .952, 30, .006)], .006, st, 4, closed=True)
    with t.at(.62, 0, .28, pitch=-up):
        t.turn([(.0, -.1), (.40, 0), (.43, .12), (.42, .26), (.36, .38), (.25, .45), (.17, .47), (.15, .66), (.135, .70), (0, .70)], st, 26, axis="x", caps=False, smooth=35)
        for a in range(8):
            with t.on((.365, .375 * math.cos(a * .7854 + .39), .375 * math.sin(a * .7854 + .39)), (0, -math.sin(a * .7854 + .39), math.cos(a * .7854 + .39)), (-1, 0, 0)):
                t.turn([(.022, -.01), (.018, .022)], STEEL, 6, smooth=0) if t.lod == 0 else None
        G = 2.02
        t.turn([(.105, .68), (.098, 1.0), (.086, G - .34), (.088, G - .33), (.118, G - .31), (.122, G - .28), (.122, G - .05), (.112, G - .015), (.100, G), (.066, G), (.064, G - .22), (0, G - .22)], st, 20, axis="x", caps=False, smooth=35, sts=[st] * 8 + [STEEL, BLACKP, BLACKP])
        for x in (.30, .36):
            t.turn([(.105 + .001, .70 + x), (.112, .72 + x), (.105, .74 + x)], DARK, 20, axis="x", caps=False)
        tip = t.m @ V((G - .02, 0, 0))
        if nested:
            with t.on((G - .16, 0, .0), (0, 1, 0), (0, 0, 1)):
                bunch(t, 9, .20, .46, .075)
    for y in (-.50, .50):                                  # slits and sights
        with t.at(.70, y, .36, yaw=math.copysign(22, y)):
            t.box(-.05, .10, -.10, .10, -.05, .06, st, e=.02)
            t.box(.085, .104, -.07, .07, -.006, .012, BLACKP, e=0)
    with t.at(-.28, .30, .575):                            # commander's cupola with its hatch thrown open
        t.turn([(.36, -.06), (.355, .02), (.335, .05), (.335, .17), (.35, .18), (.35, .215), (.29, .235), (.27, .225), (.27, .08), (0, .08)], st, 24, caps=False, smooth=30, sts=[st] * 7 + [BLACKP, BLACKP])
        for a in range(8 if t.lod == 0 else 0):
            b = a * .7854
            with t.on((.337 * math.cos(b), .337 * math.sin(b), .112), (-math.sin(b), math.cos(b), 0), (0, 0, 1)):
                t.plate(rect(-.065, .065, -.035, .035, .01), .010, st, e=.004, holes=[rect(-.045, .045, -.018, .018)])
                t.plate(rect(-.045, .045, -.018, .018), .003, PANE, e=0)
        with t.at(-.37, 0, .22, pitch=-100):               # lid
            t.turn([(.30, -.02), (.32, .0), (.32, .025), (.27, .05), (0, .065)], st, 22, smooth=35)
            t.tube([(-.08, -.06, .05), (-.08, -.06, .10), (-.08, .06, .10), (-.08, .06, .05)], .010, STEEL, 6, bend=.02)
        for y in (-.12, .12):
            t.rod((-.37, y - .05, .215), (-.37, y + .05, .215), .026, st, 9)
        if nested:
            with t.at(0, 0, .13, yaw=-60):
                nest(t)
    with t.at(.10, -.42, .575):                            # second hatch, closed
        t.turn([(.27, -.05), (.27, .03), (.25, .045), (.10, .065), (0, .068)], st, 22, smooth=35)
        t.tube([(-.07, -.05, .05), (-.07, -.05, .095), (-.07, .05, .095), (-.07, .05, .05)], .010, STEEL, 6, bend=.02)
        t.box(-.33, -.24, -.10, .10, -.02, .05, st, e=.01)
    with t.at(.38, .12, .60):
        t.box(-.07, .07, -.06, .06, -.05, .10, st, e=.02)
        t.box(.05, .073, -.045, .045, .03, .08, BLACKP, e=0)
    for a in (40, 140, 220, 320):                          # lifting eyes
        b = math.radians(a)
        x, y = (.80 if math.cos(b) > 0 else .93) * math.cos(b), .80 * math.sin(b)
        t.tube([(x * .96, y * .96, .44), (x * 1.13, y * 1.13, .50), (x * .98, y * .98, .56)], .016, st, 7, bend=.03)
    # box behind the turret with a rolled blanket on its lid
    with t.at(-1.22, 0, .28):
        t.box(-.22, .20, -.52, .52, -.14, .16, st, e=.025, solid=False)
        t.box(-.235, .0, -.535, .535, .10, .19, st, e=.012, solid=False)
        t.rod((-.07, -.46, .27), (-.07, .46, .27), .095, CANVAS, 14, e=.02)
        for y in (-.26, .26):
            t.tube([(-.07 + .102 * math.cos(a * .5236), y, .27 + .102 * math.sin(a * .5236)) for a in range(12)], .009, LEATHER, 4, closed=True)
    t.rod((-.72, -.52, .44), (-.74, -.54, .58), .028, DARK, 9)
    t.rod((-.74, -.54, .58), (-.90, -.58, 2.1), .007, BLACKP, 5, r2=.003)
    for s in t.sides():
        t.decal(name, (.06, .98, .30), (-1, 0, 0), (0, .25, 1), .62, bend=True)
    t.solid([(x, y, z) for x in (-1.1, .9) for y in (-.85, .85) for z in (0, .62)])
    return tip


def gear(t, st, y=.985, w=.33, rim=None):
    """tracks and wheels of the small tank on the side +y"""
    low = [(-1.32 + .66 * i, .335, .265) for i in range(5)]
    top = [(x, .865, .07) for x in (.95, .02, -.92)]
    drive, idler = (1.93, .66, .24), (-1.96, .60, .225)
    track(t, y, w, [low[0], low[-1], (*drive, .0), (*top[0], .03), (*top[1], .03), (*top[2], .02), idler], .165 if rim else .136, .03, .034, "tank")
    t.keep = True                                          # the wheels also of the far models
    for x, z, r in low:
        for s in (-1, 1):                                  # a pair of wheels, the guide horns run between them
            if s > 0:
                disc(t, x, y + .075, z, r, .10, st, tyre=.045, holes=5, bolts=0 if rim else 5, rim=rim)
            else:
                with t.at(x, y - .075, z):
                    t.turn([(0, -.05), (r, -.05), (r, .05), (0, .05)], RUBBER, 16, axis="y", caps=False, sts=[st, RUBBER, st])
        t.rod((x, .78, z), (x, y + .06, z), .05, DARK, 9)
    for i, (x0, x1) in enumerate(((-1.32, -.66), (0, .66))):   # spring bogies
        xm = (x0 + x1) / 2
        t.tube([(x0, y + .155, .36), (xm, y + .155, .50), (x1, y + .155, .36)], .028, st, 6, bend=.15)
        t.rod((xm, .80, .49), (xm, y + .19, .49), .05, st, 12, e=.008)
    for x, z, r in top:
        t.rod((x, .78, z), (x, y + .10, z), .028, DARK, 8)
        for s in (-.08, .08):
            t.rod((x, y + s - .035, z), (x, y + s + .035, z), r, st, 16, e=.008)
    sprocket(t, drive[0], y, drive[1], drive[2] + .035, st, 15, gap=.17, th=.026, hub=.55, deep=.045)
    t.rod((1.93, .70, .66), (1.93, y - .10, .66), .19, st, 18, e=.03)
    disc(t, idler[0], y, idler[1], idler[2], .20, st, tyre=.03, holes=5, rim=rim)
    t.keep = False
    t.rod((idler[0], .76, idler[1]), (idler[0], y, idler[1]), .05, DARK, 9)
    t.solid([(x, yy, z) for x in (-2.15, 2.1) for yy in (y - w / 2, y + w / 2) for z in (.05, 1.0)])


def tank_hull(t, st, lived=True):
    """riveted hull with cast nose; lived: tools, flower boxes and spare links on it"""
    o = [(-2.22, .62), (-1.95, .38), (1.55, .38), (1.95, .42), (2.24, .66), (2.22, .92), (1.98, 1.03), (1.22, 1.41), (-2.0, 1.41), (-2.24, 1.12)]
    t.prism(soften(o, [.05, .05, .2, .2, .16, .12, .05, .04, .05, .05], 4), -.78, .78, st, e=.014, smooth=30)
    a = [(-2.24, 1.145), (1.46, 1.145), (1.58, .84), (1.58, -.84), (1.46, -1.145), (-2.24, -1.145)]
    k = [(-2.10, .93), (1.02, .93), (1.16, .74), (1.16, -.74), (1.02, -.93), (-2.10, -.93)]
    up = lambda q, z: [(x, y, z) for x, y in q[::-1]]      # noqa: E731
    t.loft([up(a, 1.05), up(a, 1.12), up(k, 1.425)], st, smooth=0)
    t.solid([(x, y, z) for x in (-2.2, 1.6) for y in (-1.1, 1.1) for z in (.5, 1.42)])
    t.solid([(x, y, z) for x in (1.2, 2.2) for y in (-.78, .78) for z in (.45, 1.0)])
    for s in t.sides():
        with t.on((1.46, 1.145, 1.12), (-1, 0, 0), (.0, -.215, .305)):
            rivets(t, [(.10 + i * .19, .035) for i in range(19)] + [(.54 + i * .19, .335) for i in range(16)], .016, st)
            for x in (.95, 2.55):                          # plates joined by a strap
                t.plate(rect(x - .045, x + .045, .02, .36), .010, st, e=.004)
        pts = [(2.34, .74), (2.30, .92), (2.14, 1.045), (-2.20, 1.045), (-2.36, .96), (-2.42, .80)]
        t.prism(pts + [(x - .006, z - .016) for x, z in reversed(pts)], .78, 1.185, st, e=.004, smooth=45)
        t.tube([(x, 1.185, z - .008) for x, z in pts], .010, st, 5)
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
    with t.on((2.235, 0, .79), (0, 1, 0), (-.02, 0, 1)):
        rivets(t, [(-.66 + i * .12, .19) for i in range(12)], .018, st)
    for s in t.sides():
        lamp(t, 2.02, .98, 1.26, .10, st, foot=.20, guard=True)
        t.box(2.16, 2.30, .50, .60, .52, .66, st, e=.02)   # towing eyes with shackles
        t.tube([(2.27, .55, .68), (2.38, .55, .66), (2.40, .55, .50), (2.27, .55, .50)], .020, RED, 8, bend=.05)
    # engine deck: grilles, filler caps, louvres; two silencers at the back
    for y0, y1 in ((-.72, -.10), (.10, .72)):
        with t.on((-1.62, (y0 + y1) / 2, 1.425), (1, 0, 0), (0, 1, 0)):
            t.plate(rect(-.38, .38, -.29, .29, .03), .030, st, e=.008, holes=[rect(-.32, .32, -.23, .23, .02)], back=False)
            t.plate(rect(-.32, .32, -.23, .23), .004, BLACKP.but(shade=.3), e=0)
            for i in range(8 if t.lod == 0 else 4):
                x = -.28 + .56 * i / (7 if t.lod == 0 else 3)
                with t.at(x, 0, .017, pitch=-35):
                    t.box(-.026, .026, -.23, .23, -.004, .004, st, e=0)
    for s in t.sides():
        t.tube([(-2.10, .55, 1.20), (-2.36, .55, 1.20), (-2.36, .30, 1.14)], .035, IRON, 9, bend=.06)
        t.rod((-2.36, .12, 1.14), (-2.36, .66, 1.14), .085, IRON, 16, e=.02)
        t.tube([(-2.36, .62, 1.14), (-2.36, .74, 1.14), (-2.48, .80, 1.20)], .032, IRON, 9, bend=.05)
        t.box(-2.28, -2.22, .84, 1.06, .98, 1.10, DARK, e=.008)
        t.ball((-2.285, .90, 1.04), .03, LAMPR, 8, squash=(.5, 1, 1))
        t.box(-2.32, -2.20, .40, .52, .55, .72, st, e=.02)
    with t.on((-2.235, 0, .88), (0, -1, 0), (0, 0, 1)):
        t.plate(rect(-.50, .50, -.16, .15, .04), .018, st, e=.007)
        t.bolts([(x, y) for x in (-.45, -.15, .15, .45) for y in (-.12, .11)], .013)
        t.decal("t_wende", (0, -.01, .019), (1, 0, 0), (0, 1, 0), .78)
    if not lived:
        return
    t.decal("sunflower", (1.99, .42, 1.035), (0, 1, 0), (-.76, 0, .38), .26, bend=True)
    for i in range(5):                                     # spare links hang on the glacis
        with t.on((1.80, -.30 + .13 * i, 1.125), (0, 1, 0), (-.76, 0, .38)):
            t.prism([(-.055, .0), (.055, .0), (.045, .03), (-.045, .03)], -.16, .16, LINK, e=0)
            for q in (-1, 1):
                t.prism([(-.036, .028), (.036, .028), (.02, .046), (-.02, .046)], min(q * .145, q * .02), max(q * .145, q * .02), LINK, e=0)
    t.rod((1.69, -.40, 1.235), (1.69, .36, 1.235), .010, STEEL, 6)
    with t.at(0, 0, 0):                                    # spade, axe and tow rope on the mudguard, right side
        t.rod((-.55, -1.07, 1.085), (.55, -1.07, 1.085), .016, WOOD, 8)
        with t.on((.54, -1.07, 1.085), (1, 0, 0), (0, 1, 0)):
            t.plate(soften([(0, -.03), (.06, -.10), (.26, -.10), (.34, 0), (.26, .10), (.06, .10), (0, .03)], .03), .010, DARK, e=.003)
        for x in (-.40, .30):
            t.box(x - .015, x + .015, -1.10, -1.04, 1.045, 1.11, DARK, e=.004)
    t.tube([(-2.0, -1.06, 1.075), (-1.2, -1.02, 1.075), (-.70, -1.10, 1.075), (-1.1, -1.13, 1.075), (-1.9, -1.10, 1.075)], .018, IRON, 7, bend=.12)
    with t.at(-1.15, 1.13, 1.27):
        flowerbox(t, 1.25)
    for x in (-1.65, -.65):
        t.tube([(x, 1.0, 1.32), (x, 1.15, 1.30), (x, 1.17, 1.11), (x, 1.30, 1.11), (x, 1.33, 1.17)], .008, DARK, 5)


@model(5.6)
def tank(t):
    """small old tank in retirement: flowers in the muzzle, washing on a line from the gun, a gull's nest in the hatch, 5 m; camp, beside the barracks"""
    for s in t.sides():
        gear(t, CAMO)
    tank_hull(t, CAMO)
    with t.at(.02, 0, 1.45, yaw=52):
        tip = turret(t, CAMO, 7)
    x, y = -2.08, 1.0
    t.rod((x, y, 1.05), (x - .05, y, 2.62), .028, WOOD, 8)
    t.rod((x - .05, y - .30, 2.56), (x - .05, y + .30, 2.56), .020, WOOD, 7)
    t.box(x - .07, x + .07, y - .07, y + .07, 1.045, 1.13, DARK, e=.01)
    washing(t, tip + V((0, 0, .11)), (x - .05, y + .24, 2.58))


def bollards(t, P, sag=.16):
    """concrete posts with a chain from one to the next"""
    for x, y in P:
        with t.at(x, y, 0):
            t.turn([(.15, 0), (.15, .07), (.09, .10), (.075, .62), (.10, .66), (.10, .70), (.06, .76), (0, .775)], CONC, 10, sts=[CONC] * 4 + [WHITE] * 3)
    for a, b in zip(P, P[1:]):
        n = 12
        q = [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, .64 - sag * 4 * (i / n) * (1 - i / n)) for i in range(n + 1)]
        t.tube(q, .014, IRON, 5) if t.lod else chain(t, q)


def chain(t, P, r=.012, L=.19):
    """links hung along the points, every second one turned"""
    run, out = 0.0, []
    for a, b in zip(P, P[1:]):
        a, b = V(a), V(b)
        d = (b - a).length
        while run < d:
            out.append((a + (b - a) * (run / d), (b - a).normalized()))
            run += L * .72
        run -= d
    for i, (p, u) in enumerate(out):
        s = u.cross(V((0, 0, 1))).normalized()
        s = s if i % 2 else u.cross(s)
        h, k = L / 2, L * .30
        t.tube([p - u * h * .6 - s * k, p - u * h, p - u * h * .6 + s * k, p + u * h * .6 + s * k, p + u * h, p + u * h * .6 - s * k], r, IRON, 3, closed=True)


def bed(t, x0, x1, y0, y1):
    """flower bed with whitewashed stones round it"""
    t.grid(lambda u, v: (x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, .02 + .10 * math.sin(math.pi * u) ** .5 * math.sin(math.pi * v) ** .5), 6, 6, EARTH)
    n = lambda d: max(2, round(d / .21))      # noqa: E731
    E = [(x0 + (x1 - x0) * i / n(x1 - x0), y) for y in (y0, y1) for i in range(n(x1 - x0) + 1)] + [(x, y0 + (y1 - y0) * i / n(y1 - y0)) for x in (x0, x1) for i in range(1, n(y1 - y0))]
    for x, y in E:
        t.ball((x, y, .05), t.rnd.uniform(.085, .11), WHITE, 7, squash=(1, t.rnd.uniform(.8, 1.1), .8))
    kx, ky = max(1, round((x1 - x0) / .40)), max(1, round((y1 - y0) / .40))
    for i in range(kx):
        for j in range(ky):
            with t.at(x0 + (x1 - x0) * (i + .5) / kx, y0 + (y1 - y0) * (j + .5) / ky, .08):
                bunch(t, 2, .12, .30, .085)


def monument_tank(t):
    """the tank freshly painted, without its garden; returns the muzzle"""
    st = OLIVE.but(col=(.085, .115, .045), wear=.15)
    for s in t.sides():
        gear(t, st, rim=WHITE)
    tank_hull(t, st, lived=False)
    with t.at(.02, 0, 1.45):
        tip = turret(t, st, 9, nested=False)
    return tip


@model(8.0)
def tank_plinth(t):
    """the same kind of tank as a monument on a swept concrete ramp, for the camp gate, 7 m"""
    sl, W = 20, 1.30
    k = math.tan(math.radians(sl))
    zc = 1.35
    top = lambda x: zc + k * x      # noqa: E731
    o = [(-3.55, .10), (-3.55, .30), (-2.9, top(-2.9) + .05), (-2.45, top(-2.45)), (2.55, top(2.55)), (2.72, top(2.55) - .02), (2.72, top(2.55) - .22), (2.2, 1.75), (1.55, 1.22), (1.20, .75), (1.10, .10)]
    t.prism(soften(o, [0, .03, .5, .5, .04, .03, .05, .5, .5, .5, 0], 5), -W, W, STONE, e=.03, smooth=35)
    for s in t.sides():                                    # ribs under the ramp, recessed panels between them
        for i in range(4):
            x = -2.3 + .85 * i
            t.prism([(x, .1), (x + .16, .1), (x + .16, top(x + .16) - .16), (x, top(x) - .16)], W - .01, W + .045, STONE, e=.015)
        t.prism([(-2.9, top(-2.9) - .18), (2.66, top(2.66) - .28), (2.66, top(2.66) - .08), (-2.9, top(-2.9) + .02)], W - .01, W + .07, STONE, e=.02)
    t.box(-3.9, 1.9, -1.75, 1.75, 0, .12, STONE, e=.02)
    with t.at(0, 0, zc + .004, pitch=-sl):
        tip = monument_tank(t)
    with t.at(tip.x - .16, tip.y, tip.z + .055, yaw=70, scale=1.15):
        gull(t)
    with t.on((1.60, 0, .55), (0, 1, 0), (-.25, 0, 1)):    # desk with the brass plate in front of the stem
        t.plate(rect(-.98, .98, -.43, .30, .02), .16, STONE, e=.02, z=-.18)
        t.plate(rect(-.90, .90, -.24, .24, .02), .025, BRASS, e=.008, z=-.02)
        t.decal("plaque", (0, 0, .006), (1, 0, 0), (0, 1, 0), 1.74, .44)
    bed(t, 2.1, 2.9, -1.3, 1.3)
    t.rod((2.98, 1.0, 0), (2.98, 1.0, .52), .018, WOOD, 7)   # sign in the flower bed
    with t.on((3.0, 1.0, .50), (0, 1, 0), (-.25, 0, 1)):
        t.plate(rect(-.36, .36, -.055, .055, .01), .015, WOOD, e=.004)
        t.decal("t_rasen", (0, 0, .015), (1, 0, 0), (0, 1, 0), .70)
    bollards(t, [(3.2, -2.15), (-.2, -2.15), (-3.6, -2.15), (-3.6, 2.15), (-.2, 2.15), (3.2, 2.15)], .20)


# ------------------------------------------------------------ excavator
ORANGE = S("paint", (.50, .135, .022), wear=.8)


def curve(P, n=5):
    """smooth line through the points (Catmull-Rom)"""
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = [V(P[max(0, min(len(P) - 1, j))]) for j in (i - 1, i, i + 1, i + 2)]
        out += [.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3) for f in [j / n for j in range(n)]]
    return [tuple(v) for v in out] + [tuple(P[-1])]


def arm(t, P, y0, y1, st, e=.012, n=5):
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
    t.prism(o, y0, y1, st, e=e, smooth=35)


def pivot(t, x, z, y0, y1, r, st):
    t.rod((x, y0, z), (x, y1, z), r, st, 16, e=.008)
    t.rod((x, y0 - .03, z), (x, y1 + .03, z), r * .5, STEEL, 10, e=.006)


def cabin(t, x0, x1, y0, y1, z0, z1, st, lean=.16, sill=.62, inside=GREY):
    """driver's cab with panes on all sides; its windscreen leans back by lean"""
    o = [(x0, z0), (x1, z0), (x1, z0 + sill * .8), (x1 - lean, z1), (x0 + .03, z1)]
    for y, out in ((y0, -1), (y1, 1)):
        h = soften([(x0 + .42, z0 + sill), (x1 - .07, z0 + sill), (x1 - lean - .05, z1 - .10), (x0 + .42, z1 - .10)], .06)
        g = soften([(x0 + .08, z0 + sill), (x0 + .33, z0 + sill), (x0 + .33, z1 - .10), (x0 + .09, z1 - .10)], .05)
        a, b = (y - .035, y) if out > 0 else (y, y + .035)
        t.prism(soften(o, .05), a, b, st, e=.010, holes=[h, g], smooth=20)
        for q in (h, g):
            t.prism(inset(q, -.012), (a + b) / 2 - .003, (a + b) / 2 + .003, GLASS, e=0)
            t.prism(inset(q, -.006), a - .004, b + .004, RUBBER, e=.003, holes=[inset(q, .012)])
    for (xa, xb), flip in (((x1, x1 - lean), False), ((x0, x0 + .03), True)):
        L = y1 - y0
        zt = z1
        c = [(xa, y0, z0 + sill * .8), (xa, y1, z0 + sill * .8), (xb, y1, zt), (xb, y0, zt)] if not flip else [(xa, y1, z0), (xa, y0, z0), (xb, y0, zt), (xb, y1, zt)]
        H = math.dist(c[0], c[3])
        v0 = .05 if not flip else sill + .05
        t.panel(*c, .035, st, e=.008, holes=[(.07, L - .07, v0, H - .09, .05)])
        with t.on(c[0], V(c[1]) - V(c[0]), V(c[3]) - V(c[0])):
            q = rect(.07, L - .07, v0, H - .09, .05)
            t.plate(inset(q, -.012), .005, GLASS, e=0, z=-.02)
            t.plate(inset(q, -.008), .008, RUBBER, e=.003, holes=[inset(q, .014)])
            if not flip:
                t.rod((L * .5, H - .07, .0), (L * .5, H - .07, .05), .015, DARK, 8)
                t.rod((L * .5, H - .07, .04), (L * .68, H * .45, .022), .007, BLACKP, 5)
                t.rod((L * .62, H * .25, .016), (L * .74, H * .66, .016), .008, BLACKP, 4)
    t.panel((x1, y0, z0), (x1, y1, z0), (x1, y1, z0 + sill * .8), (x1, y0, z0 + sill * .8), .035, st, e=.008)
    for y in (y0 + .024, y1 - .024):                       # corner posts
        t.tube([(x1 - .024, y, z0), (x1 - .024, y, z0 + sill * .8), (x1 - lean - .024, y, z1)], .027, st, 8)
        t.rod((x0 + .024, y, z0), (x0 + .05, y, z1), .027, st, 8)
    t.box(x0 + .03, x1 - .03, y0 + .03, y1 - .03, z0 - .02, z0 + .03, DARK, e=0)
    ym = (y0 + y1) / 2
    t.grid(lambda u, v: (x0 - .05 + (x1 - lean - x0 + .13) * u, y0 - .04 + (y1 - y0 + .08) * v, z1 - .01 + .09 * (max(0, 1 - abs(2 * u - 1) ** 6) * max(0, 1 - abs(2 * v - 1) ** 6)) ** .5), 10, 10, st, thick=.02)
    seat(t, x0 + .42, ym, z0 + .04, arms=True)
    for s in (-.22, .22):
        lever(t, (x0 + .85, ym + s, z0 + .03), (x0 + .76, ym + s, z0 + .78), r=.011)
    t.box(x1 - .16, x1 - .05, y0 + .06, y0 + .30, z0 + .1, z0 + .95, inside, e=.02)


def shovel(t, px, pz, w, st, load=True):
    """digging bucket hanging at the pin (px, pz), its mouth towards -x, its back on the ground"""
    with t.at(px, 0, pz):
        d = pz - .035
        P = curve([(.03, .10), (.30, .02), (.44, -.28 * d / .9), (.36, -.66 * d / .9), (.08, -d), (-.42, -d * .97)], 5)
        h = w / 2
        t.grid(lambda u, v: (lambda i, f: (P[i][0] + (P[i + 1][0] - P[i][0]) * f, h - w * u, P[i][1] + (P[i + 1][1] - P[i][1]) * f))(min(int(v * (len(P) - 1)), len(P) - 2), v * (len(P) - 1) - min(int(v * (len(P) - 1)), len(P) - 2)), 3, 24, st, thick=.022)
        for s in t.sides():
            t.prism([(a, b) for a, b in P] + [(-.34, -d * .62), (-.10, -.05)], h - .010, h + .014, st, e=.005)
            t.prism([(-.42, -d * .97 - .01), (-.10, -d - .012), (.12, -d + .03), (.0, -d + .10), (-.38, -d * .80)], h + .012, h + .030, DARK, e=.005)
            t.prism(soften([(-.09, .09), (-.02, -.14), (.40, -.10), (.38, .12), (.26, .20), (.0, .11)], .04), .10, .135, st, e=.006)
        k = len(P) - 1
        for y in (-h * .55, h * .55):                      # wear straps round the back
            t.loft([[(P[i][0] + (.014 if i < k * .6 else .004), y + q, P[i][1] - (.004 if i < k * .6 else .014)) for q in (.045, -.045)] for i in range(2, k - 2)], DARK, close=False, smooth=45)
        for i in range(5):                                 # teeth
            y = -h + .04 + (w - .08) * i / 4
            t.prism([(-.60, -d * .97 + .005), (-.38, -d * .97 - .022), (-.34, -d * .97 + .05), (-.44, -d * .97 + .045)], y - .035, y + .035, STEEL.but(col=(.40, .36, .31)), e=.006)
        t.box(-.44, -.30, -h, h, -d * .97 - .006, -d * .97 + .026, DARK, e=.006)
        if load:
            t.grid(lambda u, v: (-.36 + .74 * u, -h + .02 + (w - .04) * v, -d * .97 + .06 + .40 * u + .10 * math.sin(3.1 * v) * (1 - u) + .03 * math.sin(9 * v + 7 * u)), 8, 8, EARTH)


def chest(t):
    """small treasure chest, a little open"""
    t.box(-.20, .20, -.13, .13, 0, .17, WOOD, e=.01)
    with t.at(0, .13, .18, roll=-22):
        with t.at(0, -.13, 0):
            t.loft([[(x, .13 * math.cos(a * math.pi / 8), .11 * math.sin(a * math.pi / 8)) for a in range(9)] for x in (-.20, .20)], WOOD, smooth=40)
            for x in (-.16, 0, .16):
                t.loft([[(xx, .137 * math.cos(a * math.pi / 8), .117 * math.sin(a * math.pi / 8)) for a in range(9)] for xx in (x - .02, x + .02)], BRASS, smooth=40)
    for x in (-.16, .16):
        t.box(x - .02, x + .02, -.137, .137, -.005, .165, BRASS, e=.003)
    t.box(-.03, .03, -.145, -.13, .09, .17, BRASS, e=.005)


def undercarriage(t, st, half=1.05, y=.84, w=.42):
    low = [(x, .215, .09) for x in [-half * .78 + half * 1.56 * i / 5 for i in range(6)]]
    dr, idl = (-half, .40, .24), (half, .39, .24)
    track(t, y, w, [low[0], low[-1], (*idl, .035), dr], .145, .055, .038)
    sprocket(t, dr[0], y, dr[1], dr[2] + .035, st, 15, hub=.6, deep=.05)
    disc(t, idl[0], y, idl[1], idl[2], .12, st, holes=0)
    for x, z, r in low:
        t.rod((x, y - .13, z), (x, y + .13, z), r + .015, DARK, 14, e=.015)
    for s in (-1, 1):
        t.prism(soften([(-half + .16, .28), (-half * .8, .20), (half * .8, .20), (half - .10, .30), (half - .10, .46), (half * .7, .53), (-half * .7, .53), (-half + .16, .48)], .05), y + s * .165 - .013, y + s * .165 + .013, st, e=.005)
    t.box(-half + .2, half - .2, y - .15, y + .15, .44, .52, st, e=.02, solid=False)
    t.prism([(-.34, .30), (.34, .30), (.34, .62), (-.34, .62)], .30, y - .17, st, e=.02)
    t.box(-half * .9, half * .9, y + .18, y + .20, .30, .36, DARK, e=.004)
    t.solid([(x, yy, z) for x in (-half - .3, half + .3) for yy in (y - w / 2, y + w / 2) for z in (0, .75)])


@model(6.2)
def excavator(t):
    """small crawler excavator, its bucket resting on the ground with a find in it, 6 m; building site, beach, quarry"""
    st = ORANGE
    for s in t.sides():
        undercarriage(t, DARK)
    t.turn([(.50, .48), (.50, .66), (.58, .67), (.58, .74), (.54, .76), (.54, .84)], DARK, 26)
    # upper works: plan with a round tail, door lines, louvres
    n = 9
    tail = [(-.72 - 1.02 * math.cos(math.radians(a)), 1.08 * math.sin(math.radians(a))) for a in [-72 + 144 * i / n for i in range(n + 1)]]
    plan = [(-.20, -1.08), (.98, -1.08), (.98, 1.08), (-.20, 1.08)]
    t.plate(soften(plan, .05) + [p for p in tail[::-1]], .14, DARK, e=.02, z=.84)
    low = [(-.20, -1.06), (-.20, 1.06)] + [(x, y * .985) for x, y in tail[::-1]]
    t.loft([[(x, y, .97) for x, y in low], [(x, y, 1.52) for x, y in low], [(x * .99, y * .985, 1.62) for x, y in low], [(x * .965 - .02, y * .95, 1.68) for x, y in low]], st, smooth=35)
    t.box(-.22, .96, -1.06, -.42, .97, 1.50, st, e=.05)    # tank and tool box on the right
    t.box(-.16, .86, -1.0, -.48, 1.498, 1.515, TREAD, e=.004)
    t.rod((.70, -.75, 1.50), (.70, -.75, 1.58), .055, STEEL, 12, e=.008)
    with t.on((-.05, -1.062, 1.06), (1, 0, 0), (0, 0, 1)):
        t.plate(rect(0, .86, 0, .34, .04), .014, st, e=.006)
        t.box(.38, .48, .26, .30, .014, .030, STEEL, e=.005)
        t.decal("s_oel", (.43, .13, .016), (1, 0, 0), (0, 1, 0), .30)
    for s in t.sides():
        with t.on((-.34, 1.052, 1.06), (-1, -.06, 0), (0, 0, 1)):
            t.plate(rect(0, .66, 0, .40, .03), .012, st, e=.005)
            with t.at(0, 0, .012):
                louvres(t, 6, .07, .09, .06, .34, st)
    with t.at(-1.72, 0, 1.25):
        t.decal("t_abstand", (-.02, 0, .0), (0, -1, 0), (0, 0, 1), 1.10, bend=True, lift=.014)
    stack(t, -.95, -.62, 1.66, 2.15, .035)
    t.plate(rect(-1.45, -.45, -.38, .78, .08), .022, st, e=.008, z=1.675)
    for y in (-.20, .60):
        t.tube([(-1.38, y - .06, 1.69), (-1.38, y - .06, 1.74), (-1.38, y + .06, 1.74), (-1.38, y + .06, 1.69)], .009, BLACKP, 6, bend=.02)
        t.rod((-.46, y - .06, 1.70), (-.46, y + .06, 1.70), .018, DARK, 8)
    t.rod((-1.0, .2, 1.69), (-1.0, .2, 1.76), .05, DARK, 12, e=.008)
    for s in t.sides():
        with t.at(-1.50, .68, 1.12, yaw=132):
            t.box(-.02, .05, -.09, .09, -.05, .05, DARK, e=.01)
            t.ball((.05, -.035, 0), .03, LAMPR, 8, squash=(.5, 1, 1)), t.ball((.05, .035, 0), .03, LAMPO, 8, squash=(.5, 1, 1))
    t.tube([(-.35, -1.0, 1.50), (-.35, -1.0, 1.95), (-1.2, -.80, 1.95), (-1.2, -.80, 1.66)], .016, BLACKP, 7, bend=.08)
    cabin(t, -.30, .96, .17, 1.06, .98, 2.46, st)
    lamp(t, .55, .62, 2.66, .07, st, foot=.10)
    with t.at(-.05, .62, 2.58):
        t.turn([(.06, -.04), (.06, .02), (.05, .03), (.05, .11), (.03, .14), (0, .145)], DARK, 12, sts=[DARK, DARK, LAMPO, LAMPO, LAMPO])
    # boom, stick, rams, bucket
    yb = -.12
    with t.at(0, yb, 0):
        for s in (-1, 1):
            t.prism(soften([(.55, .97), (1.38, .97), (1.38, 1.12), (.92, 1.62), (.60, 1.62)], .06), s * .20 - .02, s * .20 + .02, st, e=.008)
        arm(t, [(.78, 1.42, .22), (1.25, 2.12, .36), (1.95, 2.78, .44), (2.65, 2.93, .36), (3.34, 2.72, .20)], -.13, .13, st)
        pivot(t, .78, 1.42, -.24, .24, .10, st)
        for s in t.sides():
            ram(t, (1.24, .20, 1.12), (1.78, .20, 2.60), .058, st, out=.36)
            t.prism(soften([(3.10, 2.72), (3.34, 2.60), (3.46, 2.72), (3.34, 2.86), (3.12, 2.92)], .05), .12, .145, st, e=.005)
        pivot(t, 3.34, 2.72, -.15, .15, .085, st)
        pivot(t, 1.80, 2.60, -.28, .28, .05, st)
        arm(t, [(3.02, 3.20, .12), (3.24, 2.90, .26), (3.42, 2.58, .33), (3.72, 1.75, .25), (4.02, .92, .15)], -.105, .105, st)
        for y in (-.07, .07):
            t.prism(soften([(1.72, 2.92), (1.98, 2.96), (1.86, 3.20), (1.78, 3.20)], .03), y - .012, y + .012, st, e=.004)
            t.prism(soften([(3.44, 2.46), (3.56, 2.50), (3.70, 2.62), (3.66, 2.70), (3.46, 2.74)], .03), y - .012, y + .012, st, e=.004)
        ram(t, (1.83, 0, 3.15), (3.03, 0, 3.19), .060, st, out=.38)
        ram(t, (3.66, 0, 2.60), (4.22, 0, 1.36), .050, st, out=.40)
        for y in (-.12, .12):                              # links between ram, stick and bucket
            t.prism(soften([(4.22, 1.42), (3.80, 1.28), (3.82, 1.20), (4.26, 1.30)], .035), y - .012, y + .012, DARK, e=.004)
            t.prism(soften([(4.18, 1.40), (4.28, 1.40), (4.38, 1.02), (4.28, 1.0)], .035), y + math.copysign(.028, y) - .012, y + math.copysign(.028, y) + .012, DARK, e=.004)
        pivot(t, 4.22, 1.36, -.15, .15, .035, DARK)
        for s in t.sides():
            t.decal("t_schatz", (2.28, .134, 2.88), (-1, 0, -.02), (0, 0, 1), 1.0)
        pivot(t, 4.02, .92, -.16, .16, .055, DARK)
        shovel(t, 4.02, .92, .74, st.dark(.9))
        with t.at(3.92, .05, .34, yaw=25, pitch=-20, roll=14):
            chest(t)
        t.solid([(x, y, z) for x in (3.5, 4.5) for y in (-.4, .4) for z in (0, 1.1)])
        t.solid([(x, y, z) for x, z in ((.7, 1.4), (1.9, 2.5), (1.9, 3.0), (3.3, 2.6), (3.3, 2.9)) for y in (-.14, .14)])


@model(6.4)
def excavator_b(t):
    """old rope shovel, its machine house of corrugated iron like a garden shed, 6.5 m; quarry, building site, beside the harbour"""
    st = OLIVE.but(wear=.8)
    for s in t.sides():
        undercarriage(t, DARK)
    t.turn([(.50, .48), (.50, .66), (.60, .67), (.60, .84)], DARK, 26)
    t.box(-1.75, 1.0, -1.12, 1.12, .84, 1.0, DARK, e=.02)
    arch = [(-1.10, 1.0), (1.10, 1.0), (1.10, 2.35)] + [(1.10 * math.cos(a * math.pi / 10), 2.35 + .42 * math.sin(a * math.pi / 10)) for a in range(1, 10)] + [(-1.10, 2.35)]
    t.loft([[(x, y, z) for y, z in arch] for x in (-1.70, .55)], CORRG, smooth=30)
    o = [(y * 1.07, z + .03) for y, z in arch[2:]]
    t.grid(lambda u, v: (-1.86 + 2.62 * u, *(lambda p, i: (p[i][0] + (p[i + 1][0] - p[i][0]) * (v * 10 - i), p[i][1] + (p[i + 1][1] - p[i][1]) * (v * 10 - i)))(o[::-1], min(9, int(v * 10 + 1e-6)))), 1, 40, S("rust", (.30, .24, .16), wear=0), smooth=40, thick=.018)
    front = .030 if t.lod == 2 else 0                      # far away the small panes lie on their frames instead of in them
    for s in t.sides():
        with t.on((.45, 1.105, 1.05), (-1, 0, 0), (0, 0, 1)):
            t.plate(rect(0, .80, 0, 1.25, .04), .025, st, e=.008, holes=[rect(.10, .70, .68, 1.13, .04)])
            t.plate(rect(.085, .715, .665, 1.145, .05), .012, FRAME, e=.005, z=.022, holes=[rect(.12, .68, .70, 1.11, .03)])
            t.box(.385, .415, .69, 1.12, .006, .030, FRAME, e=.004)
            t.tube([(.10, .50, .025), (.10, .50, .07), (.10, .62, .07), (.10, .62, .025)], .010, STEEL, 6, bend=.02)
            for y in (.15, 1.05):
                t.box(.74, .86, y - .03, y + .03, .024, .034, DARK, e=.003)
            t.box(1.10, 1.95, .655, .69, 0, .09, FRAME, e=.006)
            t.decal("t_loch", (1.50, .42, .022), (1, 0, 0), (0, 1, 0), .98, .13)
            t.plate(rect(.10, .70, .68, 1.13, .04), .006, PANE, e=0, z=front)
            t.plate(rect(1.10, 1.95, .70, 1.15, .04), .03, FRAME, e=.008, holes=[rect(1.16, 1.89, .76, 1.09, .03)])
            t.plate(rect(1.16, 1.89, .76, 1.09, .03), .006, PANE, e=0, z=front)
    with t.on((.56, 0, 1.0), (0, 1, 0), (0, 0, 1)):
        t.plate(rect(-1.0, 1.0, .75, 1.35, .05), .03, FRAME, e=.008, holes=[rect(-.95, -.05, .80, 1.30, .04), rect(.05, .95, .80, 1.30, .04)])
        t.plate(rect(-.95, .95, .80, 1.30, .04), .006, PANE, e=0)
    stack(t, -1.2, .4, 2.6, 3.2, .05)
    tip, foot = V((3.0, 0, 3.75)), V((.85, 0, 1.05))
    for s in t.sides():
        arm(t, [(.85, 1.05, .16), (1.9, 2.37, .34), (3.0, 3.75, .16)], .20, .26, st)
        t.tube([(-1.2, .55, 2.6), (-.35, .30, 3.45), (.45, .55, 2.65)], .045, DARK, 8, bend=.05)
        t.tube([(-.35, .25, 3.45), (3.0, .22, 3.80)], .012, IRON, 5)
        arm(t, [(.85, 3.05, .14), (2.1, 2.05, .18), (3.35, 1.05, .14)], .10, .17, st)
    for y in (-.08, .08):
        disc(t, 3.0, y, 3.75, .24, .08, DARK, holes=5)
        t.tube([(3.24, y, 3.75), (3.62, y, 1.20)], .010, IRON, 5)
        t.tube([(2.9, y, 3.97), (.3, y, 2.70)], .010, IRON, 5)
    pivot(t, 1.95, 2.18, -.30, .30, .12, st)
    t.solid([(x, y, z) for x in (3.2, 4.0) for y in (-.45, .45) for z in (0, 1.1)])
    t.solid([(x, y, z) for x, z in ((.8, 1.0), (1.1, 1.0), (2.9, 3.9), (3.2, 3.7)) for y in (-.26, .26)])
    t.solid([(x, y, z) for x in (-1.75, .6) for y in (-1.12, 1.12) for z in (.84, 2.6)])
    for s in t.sides():                                    # roof hoops, tie rods, a step under the door
        t.tube([(-1.80, 1.17, 2.37), (.68, 1.17, 2.37)], .022, FRAME, 6)
        t.box(-.30, .40, 1.12, 1.34, .86, .90, TREAD, e=.006, solid=False)
        for x in (-.25, .35):
            t.tube([(x, 1.10, .74), (x, 1.32, .84)], .014, DARK, 6)
        t.rod((.95, .48, 1.0), (.95, .48, 1.5), .018, DARK, 7)
        lamp(t, .82, .88, 1.50, .09, DARK, foot=.48, guard=True)
    for x in (-1.72, .60):                                 # curved rafters in the gables
        t.tube([(x, y * 1.03, z + .01) for y, z in arch[2:]], .022, FRAME, 6)
    with t.on((-1.705, 0, 1.0), (0, -1, 0), (0, 0, 1)):      # doors at the back, a bucket and a lantern on hooks
        for x in (-.72, .02):
            t.plate(rect(x, x + .70, .06, 1.42, .02), .028, st, e=.008)
            t.panel((x + .05, .12, .034), (x + .65, .12, .034), (x + .65, .24, .034), (x + .05, .24, .034), .006, FRAME, e=0)
            t.panel((x + .05, 1.24, .034), (x + .65, 1.24, .034), (x + .65, 1.36, .034), (x + .05, 1.36, .034), .006, FRAME, e=0)
        t.box(-.14, .14, .72, .76, .028, .045, STEEL, e=.005)
        t.decal("leer", (0, 1.56, .012), (1, 0, 0), (0, 1, 0), 1.2)
    t.tube([(-1.72, -.90, 1.98), (-1.80, -.90, 1.98), (-1.80, -.90, 2.02)], .007, STEEL, 5)
    with t.at(-1.84, -.90, 1.58):
        t.turn([(0, 0), (.095, 0), (.135, .26), (.142, .262), (.142, .275), (.128, .275), (.09, .02), (0, .02)], GREY, 18, caps=False)
        t.tube([(0, -.135, .26), (.02, -.10, .36), (.04, 0, .41), (.02, .10, .36), (0, .135, .26)], .005, STEEL, 5)
    with t.at(-1.78, .92, 2.10, yaw=90):
        coat(t, S("canvas", (.60, .30, .03), wear=0))
    with t.at(7.3, 0, 0, yaw=180):
        shovel(t, 3.75, 1.10, .85, st.dark(.8))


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
        # scrapers
        t.box(xr - R - .10, xr - R - .01, .62, 1.06, R - .02, R + .02, DARK, e=.005)
        t.tube([(xr - R - .06, .84, R), (xr - R - .12, .84, R + .18), (xr - .60, .60, R + .28)], .018, DARK, 6)
    t.rod((xr, -.70, R), (xr, .70, R), .09, DARK, 14)
    # frame, engine and bonnet
    t.box(-1.62, .98, -.34, .34, .58, .92, DARK, e=.03)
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
        t.turn([(.05, 0), (.05, .03), (.07, .04), (.07, .08), (.03, .10), (.015, .15), (0, .155)], BRASS, 14)
    for s in t.sides():
        with t.on((.82, .407, 1.00), (-1, .032, 0), (0, 0, 1)):
            t.plate(rect(0, .98, 0, .40, .03), .010, st, e=.005)
            with t.at(0, 0, .010):
                louvres(t, 8, .09, .10, .07, .33, st)
        t.tube([(-.36, .30, 1.64), (.90, .28, 1.58)], .010, BRASS, 6)
    # swan neck over the front roll, fork with a king pin
    t.prism(soften([(.90, .60), (1.02, .60), (1.20, .78), (1.28, 1.24), (1.42, 1.34), (1.72, 1.34), (1.72, 1.50), (1.36, 1.50), (1.14, 1.34), (1.02, .92), (.90, .90)], .07), -.15, .15, st, e=.02, smooth=30)
    with t.at(xf, 0, 0):
        t.turn([(.17, 1.14), (.17, 1.20), (.11, 1.24), (.11, 1.55), (.14, 1.56), (.14, 1.61), (.05, 1.66), (0, 1.66)], st, 28, smooth=40)
        t.box(-.11, .11, -.68, .68, 1.10, 1.18, st, e=.02, solid=False)
        for s in t.sides():
            t.prism(soften([(-.10, 1.165), (.10, 1.165), (.07, .50), (-.07, .50)], .05), .615, .665, st, e=.01)
            t.rod((0, .60, rf), (0, .71, rf), .07, DARK, 14, e=.01)
        t.rod((-.60, -.55, .70), (-.60, .55, .70), .012, DARK, 6)
        t.box(-.62, -.52, -.57, .57, .60, .64, DARK, e=.005)
        for s in t.sides():
            t.tube([(-.57, .56, .62), (-.55, .64, .62), (0, .64, .62)], .014, DARK, 6)
    t.rod((xf, 0, 1.62), (xf, 0, 1.85), .012, BRASS, 6)
    lamp(t, 1.20, .46, 1.44, .095, BRASS, foot=.20), lamp(t, 1.20, -.46, 1.44, .095, BRASS, foot=.20)
    for s in t.sides():
        t.tube([(1.0, .40, 1.20), (1.17, .46, 1.20), (1.17, .46, 1.26)], .014, DARK, 6)
    with t.at(.42, 0, 0):                                  # chimney with a brass crown
        t.turn([(.13, 1.60), (.13, 1.66), (.085, 1.70), (.075, 2.02), (.085, 2.04), (.135, 2.16), (.135, 2.19), (.11, 2.19), (.07, 2.06), (0, 2.06)], DARK, 28, smooth=35, sts=[BRASS, BRASS, DARK, DARK, BRASS, BRASS, BRASS, BLACKP, BLACKP])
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
        t.rod((0, -.50, .24), (0, .50, .24), .20, st, 22, e=.03)
        for y in (-.30, .30):
            t.box(-.14, .14, y - .03, y + .03, 0, .12, DARK, e=.006)
        t.decal("t_platt", (-.196, 0, .24), (0, -1, 0), (0, 0, 1), .84, bend=True)
        t.rod((0, .2, .42), (0, .2, .48), .045, BRASS, 12, e=.006)
    t.tube([(-1.90, .44, 1.10), (-2.02, .44, 1.02), (-2.02, -.44, 1.02), (-1.90, -.44, 1.10)], .014, IRON, 6, bend=.05)
    t.box(-2.12, -1.94, -.07, .07, .74, .86, DARK, e=.02)
    for s in t.sides():                                    # posts with a curl at the top
        for x in (-1.88, .78):
            z0 = .95 if x < 0 else 1.46
            y0 = .52 if x < 0 else .36
            t.tube([(x, y0, z0), (x, .66 if x < 0 else .66, z0 + .30), (x, .66, 2.62)], .022, BLACKP, 8, bend=.14)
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


def bananas(t, r=.24, rows=3):
    """a hand of bananas hanging from its stalk, top at the origin"""
    y = [S("plastic", c, wear=0) for c in ((.62, .42, .03), (.50, .40, .05), (.30, .33, .04))]
    t.begin()
    t.tube([(0, 0, .12), (0, 0, -.18 * rows)], .022, GREEN.dark(.7), 7)
    for k in range(rows):
        n = 8 if t.lod == 0 else 5
        for i in range(n):
            a = 2 * math.pi * (i + .5 * (k % 2)) / n
            c, s, q = math.cos(a), math.sin(a), r * (1 - .12 * k)
            z = -.16 * k - .03
            t.tube([(c * .03, s * .03, z), (c * q * .45, s * q * .45, z - .05), (c * q * .80, s * q * .80, z + .01), (c * q * .98, s * q * .98, z + .11), (c * q * 1.0, s * q * 1.0, z + .18)], [.012, .031, .035, .027, .009], y[(i + k) % 3 if i % 3 == 0 else k % 2], 6)
    t.end()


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
    for i, (x, y, zz, a) in enumerate(((.42, -W + .30, .44, 8), (.38, -W + .46, .60, 80), (1.02, -W + .24, 0, 90), (1.02, -W + .24, .16, 85), (1.32, -W + .24, 0, 92), (1.30, -W + .25, .16, 97), (1.16, -W + .26, .32, 5))):
        if x < L:
            t.bag(x0 + x, y, z + zz, yaw=a, st=S("burlap", ((.50, .40, .26), (.42, .34, .22), (.55, .46, .33))[i % 3], wear=0))
    with t.at(x0 + 1.12, W - .34, z):                      # small barrel on end
        t.turn([(.0, .02), (.20, .02), (.205, 0), (.255, .20), (.262, .30), (.255, .40), (.205, .60), (.19, .60), (.19, .575), (0, .575)], WOOD, 20, caps=False, smooth=40)
        for h, r in ((.07, .226), (.19, .256), (.41, .256), (.53, .226)):
            t.turn([(r, h - .018), (r + .006, h - .015), (r + .006, h + .015), (r, h + .018)], DARK, 20, caps=False)




def carrier_gear(t, st, a=-1.55, b=1.45):
    y, w = .80, .30
    low = [(x, .30, .235) for x in (a + .42, a + 1.05, a + 1.95)]
    drive, idl = (a, .52, .22), (b, .50, .22)
    track(t, y, w, [low[0], low[-1], (*idl, .02), (.35, .69, .07, .04), (-.55, .69, .07, .03), drive], .112, .03, .03, "tank")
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
    hood(t, [(.62, .58, .78, 1.28, .20, .04), (1.10, .55, .76, 1.24, .20, .05), (1.55, .49, .70, 1.15, .19, .05), (1.74, .46, .64, 1.10, .18, .04), (1.79, .43, .66, 1.07, .16, .035)], st, smooth=60)
    with t.on((1.79, 0, .865), (0, 1, 0), (0, 0, 1)):        # grille of upright slots
        for i in range(9):
            x = -.32 + .08 * i
            t.plate(rect(x - .022, x + .022, -.16, .15 - .25 * max(0, abs(x) - .2), .02), .004, BLACKP.but(shade=.4), e=0)
            t.box(x + .026, x + .054, -.17, .15 - .25 * max(0, abs(x) - .2), 0, .018, st, e=.006) if i < 8 else None
        t.decal("emblem", (0, .0, .022), (1, 0, 0), (0, 1, 0), .20)
    t.prism(soften([(1.74, .44), (1.88, .46), (1.90, .58), (1.74, .60)], .03), -.62, .62, st, e=.012)
    for s in t.sides():
        pts = [(1.86, .66), (1.80, .80), (1.58, .90), (-1.96, .90), (-2.10, .80)]
        t.prism(pts + [(x - .006, z - .016) for x, z in reversed(pts)], .58, .98, st, e=.005, smooth=50)
        t.tube([(x, .98, z - .008) for x, z in pts], .011, st, 5)
        lamp(t, 1.50, .76, 1.08, .095, st, foot=.18, guard=True)
        with t.on((1.13, .550, .92), (-1, .0625, 0), (0, 0, 1)):
            louvres(t, 6, 0, .09, 0, .18, st)
        # side of the driver's place: low cut-out to step over
        o = [(.64, .88), (.64, 1.30), (.52, 1.34), (.40, 1.10), (-.02, 1.08), (-.16, 1.34), (-.30, 1.34), (-.30, .88)]
        t.prism(soften(o, [.0, .06, .08, .12, .12, .08, .02, 0]), .935, .965, st, e=.009)
    t.panel((.64, -.965, .88), (.64, .965, .88), (.64, .965, 1.30), (.64, -.965, 1.30), .025, st, e=.008)
    with t.at(.62, 0, 1.30, pitch=-12):                    # windscreen
        o, k = rect(-.94, .94, 0, .52, .07), [rect(-.89, -.03, .05, .47, .05), rect(.03, .89, .05, .47, .05)]
        with t.on((0, 0, 0), (0, 1, 0), (0, 0, 1)):
            t.plate(o, .028, st, e=.008, holes=k)
            for q in k:
                t.plate(inset(q, -.01), .005, GLASS, e=0, z=.012)
                t.plate(inset(q, -.006), .007, RUBBER, e=.003, z=.026, holes=[inset(q, .012)], back=False)
            t.rod((-.5, .46, .03), (-.35, .12, .038), .007, BLACKP, 5)
    t.box(-.32, .62, -.93, .93, .82, .86, TREAD, e=0, solid=False)
    seat(t, .02, .46, .80, CANVAS), seat(t, .02, -.46, .80, CANVAS)
    steering(t, (.60, .46, 1.10), (.40, .46, 1.40), .18)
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
        t.rod((X0 - .02, W - .06, Z - .05), (X0 - .02, W - .06, Z + .5), .02, st, 8)
        t.box(X0 - .05, X0 - .0, .62, .82, .78, .88, DARK, e=.01)
        t.ball((X0 - .05, .72, .83), .032, LAMPR, 8, squash=(.5, 1, 1))
    for x in (1.22, 1.05):
        with t.at(x, -.80, .90, yaw=90):
            jerrycan(t, OLIVE if x > 1.1 else RED)
    t.tube([(1.34, -.97, 1.08), (.93, -.97, 1.08)], .008, LEATHER, 5)
    t.decal("t_banane", (X0 - .016, 0, Z + .26), (0, -1, 0), (0, 0, 1), 1.40, .17)
    load(t, X0 + .06, X1, W - .03, Z + .022)
    # a bow over the bed carries the bananas
    t.tube([(-.42, W - .03, Z + .4), (-.42, W - .03, 2.35), (-.42, -W + .03, 2.35), (-.42, -W + .03, Z + .4)], .020, BLACKP, 8, bend=.25)
    t.tube([(-2.02, W - .03, Z + .4), (-2.02, W - .03, 2.35), (-2.02, -W + .03, 2.35), (-2.02, -W + .03, Z + .4)], .020, BLACKP, 8, bend=.25)
    t.rod((-2.02, 0, 2.345), (-.42, 0, 2.345), .018, BLACKP, 8)
    for x, s in ((-.72, 1.0), (-1.25, .85), (-1.70, 1.05)):
        with t.at(x, 0, 2.20, scale=s, yaw=x * 200):
            bananas(t)
    t.solid([(x, y, z) for x in (X0, X1) for y in (-W, W) for z in (.8, Z + .5)])
    t.solid([(x, y, z) for x in (.6, 1.8) for y in (-.6, .6) for z in (.4, 1.2)])
