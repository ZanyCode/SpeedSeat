"""Technical and defence buildings: ammunition bunker, power station, pillbox, loading hall, fire station, boat shed, control tower.
Walls are built in a frame on their outside (face): x to the right, y = height, z outwards."""
import contextlib
import math

from kit import (BLACKP, BRICK, BURLAP, CANVAS, CONC, CORR, CORRG, EARTH, GREY, LAMP, LAMPO, LAMPR, OLIVE, OLIVE_, PANE, PLASTIC, PLY, RED, RUBBER, RUST, S, STEEL,
                 TREAD, WHITE, WOOD, WOODP, YELLOW, GLASS, model, rect, soften)
from textures import TILE, decal_uv

CONC = CONC.but(scale=.7)
OLDCONC = S("concrete", (.335, .325, .285), wear=0, scale=.7)
CAMOCONC = S("concrete", (.19, .195, .10), 1, wear=0, scale=.7)
RUSTY = S("rust", (.20, .11, .06), wear=0)
IRON = S("steel", (.20, .19, .175), wear=.3)
SLATE = S("paint", (.085, .105, .10))
GREENPAINT = S("paint", (.085, .125, .075))
REDWOOD = S("painted_wood", (.34, .050, .030), wear=0)
WHITEWOOD = S("painted_wood", (.62, .60, .52), wear=0)
BLUEWOOD = S("painted_wood", (.075, .20, .27), wear=0)
LEAF = S("canvas", (.16, .27, .055), wear=0)
VOID = BLACKP.but(shade=.35, wear=0)
CHINA = S("plastic", (.26, .10, .05), wear=0)            # glazed insulators
DRY = S("canvas", (.34, .30, .12), wear=0)
STRAW = S("canvas", (.50, .40, .15), wear=0)
ROPE = S("burlap", (.50, .42, .28), wear=0)
BRASS = S("steel", (.60, .40, .13), wear=0)


# ------------------------------------------------------------ walls and roofs
def face(t, a, b, z=0):
    """frame on a wall whose foot runs from a to b; outside is on the right of that way (so go round a house counter-clockwise)"""
    return t.on((a[0], a[1], z), (b[0] - a[0], b[1] - a[1], 0), (0, 0, 1))


@contextlib.contextmanager
def whole(t):
    """what is built inside counts as one part in the far models, so that stairs or railings do not lose their thin pieces"""
    if t.lod:
        t.begin()
    yield
    if t.lod:
        t.end()


def cuts(a, b, step, extra=()):
    p = sorted({round(v, 4) for v in (a, b, *extra) if a <= v <= b})
    out = [p[0]]
    for u, v in zip(p, p[1:]):
        n = max(1, math.ceil((v - u) / step - .05))
        out += [u + (v - u) * (i + 1) / n for i in range(n)]
    return out


def wall(t, L, z0, z1, th, st, holes=(), top=None, ridge=(), inner=None, step=1.7, solid=True, cap=True, back=True):
    """wall L long with openings (u0, u1, z0, z1); top(u) = upper edge above z1, ridge = places where it bends. Cells instead of long triangles, so
    that the shade near the ground and under the eaves is right"""
    t.begin()
    X = cuts(0, L, step * (1, 2, 4)[t.lod], [*ridge, *(h[i] for h in holes for i in (0, 1))])
    Y = cuts(z0, z1, step * (1, 2, 4)[t.lod], [h[i] for h in holes for i in (2, 3)])
    rows = [[(x, y) for x in X] for y in Y] + ([[(x, top(x)) for x in X]] if top else [])
    for A, B in zip(rows, rows[1:]):
        for i in range(len(X) - 1):
            a, b, c, d = A[i], A[i + 1], B[i + 1], B[i]
            m = ((a[0] + b[0]) / 2, (a[1] + d[1]) / 2)
            if any(h[0] < m[0] < h[1] and h[2] < m[1] < h[3] for h in holes) or max(c[1] - b[1], d[1] - a[1]) < .01:
                continue
            q = [a, b, c, d] if min(c[1] - b[1], d[1] - a[1]) > .01 else [a, b, d] if c[1] - b[1] < .01 else [a, b, c]
            t.poly([(*p, 0) for p in q], st)
            if back and t.lod < 2:
                t.poly([(*p, -th) for p in q[::-1]], inner or st)
    for u0, u1, v0, v1 in holes:
        for q in (((u0, v0), (u1, v0)), ((u1, v0), (u1, v1)), ((u1, v1), (u0, v1)), ((u0, v1), (u0, v0))):
            if q == ((u0, v0), (u1, v0)) and v0 <= z0 + .001:
                continue
            t.poly([(*q[0], 0), (*q[1], 0), (*q[1], -th), (*q[0], -th)], st)
    if cap:
        for a, b in zip(rows[-1], rows[-1][1:]):
            t.poly([(*b, 0), (*a, 0), (*a, -th), (*b, -th)][::-1], st)
    t.end()
    if solid:
        u = 0
        for h in sorted([h for h in holes if h[2] <= z0 + .5 and h[3] > z0 + 1.4] + [(L, L, 0, 0)]):
            if h[0] - u > .15:
                t.solid([(x, y, z) for x in (u, h[0]) for y in (z0, z1) for z in (-th, 0)])
            u = h[1]


def corr(t, W, L, st=CORR, rows=1, segs=4, loose=.02, odd=None, back=True, rim=True, top=None, wave=.152, amp=.017, var=(.86, 1.10), lap=.016, share=.10):
    """real corrugated sheets, lapped and a little uneven, in the xy plane of the frame (y up the slope, z out). odd: surface of some patched sheets, top(x): upper edge,
    rim: thick lower edge, where it can be seen; var: range of the tones, lap: how far the upper sheets lie above the lower ones, share of odd sheets"""
    st = st.but(scale=2)
    if t.lod:
        t.plate(rect(0, W, 0, L) if not top else [(0, 0), (W, 0)] + [(W * (1 - i / 8), top(W * (1 - i / 8))) for i in range(9)], .025, st, e=0, z=-.01)
        return
    n = max(1, round(W / (6 * wave)))
    w = W / n
    for r in range(rows):
        for i in range(n):
            g = t.rnd.uniform(*var)
            s = (odd if odd and t.rnd.random() < share else st).but(scale=2)
            s = s.but(col=tuple(min(1, c * g) for c in s.col))
            y0 = L * r / rows - (.12 if r else 0) + t.rnd.uniform(-loose, loose) * (r == 0)
            y1 = L * (r + 1) / rows + t.rnd.uniform(-loose, loose) * .5 * (r == rows - 1)
            z0, z1 = (lap if rows > 1 else 0) + (i % 2) * .005 + t.rnd.uniform(0, loose) * .35, (i % 2) * .005
            m = 6 * segs
            P = [(i * w + w * (k / m * 1.012 - .006), amp * math.cos(2 * math.pi * k / segs)) for k in range(m + 1)]
            k1 = 1 / (1.824 * 2)
            t.begin()
            for (xa, za), (xb, zb) in zip(P, P[1:]):
                q = [(xa, y0, z0 + za), (xb, y0, z0 + zb), (xb, top(xb) if top else y1, z1 + zb), (xa, top(xa) if top else y1, z1 + za)]
                u = [(p[0] * k1 * (wave * 6 / w), p[1] * k1 + i * .37) for p in q]
                t.poly(q, s, uv=u, smooth=70)
                if back:
                    t.poly([(p[0], p[1], p[2] - .004) for p in q][::-1], s.but(shade=.8), uv=u[::-1], smooth=70)
                if rim:
                    t.poly([(xa, y0, z0 + za - .012), (xb, y0, z0 + zb - .012), (xb, y0, z0 + zb), (xa, y0, z0 + za)], s.dark(.5))
            t.end()


def planks(t, L, z0, z1, st, holes=(), top=None, bw=.19, th=.028, rough=.03, back=True):
    """upright boards, each with its own length and thickness"""
    if t.lod:
        ridge = [L / 2] if top else []
        wall(t, L, z0, z1, th, st, holes, top, ridge, solid=False, step=3, back=back)
        return
    E = cuts(0, L, bw, [h[i] for h in holes for i in (0, 1)])
    top = top or (lambda x: z1)
    for a, b in zip(E, E[1:]):
        m, k = (a + b) / 2, t.rnd.uniform(0, .008)
        g = t.rnd.uniform(.80, 1.12)
        s = st.but(col=tuple(min(1, c * g) for c in st.col))
        lo = z0 - t.rnd.uniform(0, rough)
        spans, y = [], lo
        for h in sorted((h for h in holes if h[0] < m < h[1]), key=lambda h: h[2]):
            if h[2] > y + .02:
                spans.append((y, h[2], h[2]))
            y = h[3]
        spans.append((y, top(a), top(b)))
        for y0, ya, yb in spans:
            if max(ya, yb) - y0 > .02:
                t.plate([(a + .003, y0), (b - .003, y0), (b - .003, max(yb, y0 + .004)), (a + .003, max(ya, y0 + .004))], th + k, s, e=0, z=-th, grain=(0, 1, 0), back=back)


def window(t, u0, u1, v0, v1, st=WHITEWOOD, cols=2, rows=2, depth=.10, w=.06, pane=PANE, sill=CONC, bar=.028):
    """window in the opening of a wall: frame, bars, pane, sloping sill"""
    z = -depth
    for a, b, c, d in ((u0, u1, v0, v0 + w), (u0, u1, v1 - w, v1), (u0, u0 + w, v0 + w, v1 - w), (u1 - w, u1, v0 + w, v1 - w)):
        t.box(a, b, c, d, z - .06, z, st, e=.006)
    if pane:
        panes(t, u0, u1, v0, v1, z - .035, cols, rows, pane)
    if t.lod < 2:
        for i in range(1, cols):
            x = u0 + (u1 - u0) * i / cols
            t.box(x - bar / 2, x + bar / 2, v0 + w, v1 - w, z - .034, z - .01, st, e=0, skip="b")
        for i in range(1, rows):
            y = v0 + (v1 - v0) * i / rows
            t.box(u0 + w, u1 - w, y - bar / 2, y + bar / 2, z - .034, z - .012, st, e=0, skip="b")
    if sill:
        t.panel((u0 - .07, v0 - .07, .055), (u1 + .07, v0 - .07, .055), (u1 + .07, v0 - .005, .050), (u0 - .07, v0 - .005, .050), .055 + depth, sill, e=.008)


def panes(t, u0, u1, v0, v1, z, cols, rows, st=PANE, odd=0.0, mix=(), gone=0.0):
    """panes that each lie a little differently, so that they do not mirror the same sky; odd: share of them replaced by plywood, gone: broken out, mix: colours of dirty glass"""
    if t.lod:
        cols = rows = 1
    t.begin()
    for i in range(cols):
        for j in range(rows):
            a, b, c, d = u0 + (u1 - u0) * i / cols, u0 + (u1 - u0) * (i + 1) / cols, v0 + (v1 - v0) * j / rows, v0 + (v1 - v0) * (j + 1) / rows
            e = [t.rnd.uniform(-.010, .010) * (t.lod == 0) for _ in range(3)]
            s = PLY if odd and t.lod == 0 and t.rnd.random() < odd else t.rnd.choice(mix) if mix else st
            if t.lod == 0 and t.rnd.random() < gone:      # a hole with the shards still in the putty
                t.poly([(a, c, z - .05), (b, c, z - .05), (b, d, z - .05), (a, d, z - .05)], VOID)
                for q in ([(a, c), (b, c), (a + (b - a) * .55, c + (d - c) * .25)], [(a, c), (a + (b - a) * .30, c + (d - c) * .4), (a, d)], [(b, d), (a + (b - a) * .35, d), (a + (b - a) * .7, c + (d - c) * .6)]):
                    t.poly([(*p, z) for p in q], s)
                continue
            t.poly([(a, c, z + e[0]), (b, c, z + e[1]), (b, d, z + e[2]), (a, d, z + e[0] - e[1] + e[2])], s)
    t.end()


def louvre(t, u0, u1, v0, v1, st=SLATE, pitch=.14, z=0.0, frame=.07):
    """big ventilation louvre with sloping blades in front of darkness"""
    t.poly([(u0, v0, z - .17), (u1, v0, z - .17), (u1, v1, z - .17), (u0, v1, z - .17)], VOID)
    for a, b, c, d in ((u0 - .02, u1 + .02, v0 - .02, v0 + frame), (u0 - .02, u1 + .02, v1 - frame, v1 + .02), (u0 - .02, u0 + frame, v0 + frame, v1 - frame), (u1 - frame, u1 + .02, v0 + frame, v1 - frame)):
        t.box(a, b, c, d, z - .16, z + .03, st, e=.008)
    n = max(2, round((v1 - v0 - 2 * frame) / pitch))
    n = n if t.lod == 0 else max(2, n // 2)
    h = (v1 - v0 - 2 * frame) / n
    for i in range(n):
        y = v0 + frame + h * i
        t.panel((u0 + frame, y - h * .12, z + .005), (u1 - frame, y - h * .12, z + .005), (u1 - frame, y + h * .95, z - .13), (u0 + frame, y + h * .95, z - .13), .010, st, e=0)


def leaf_door(t, u0, u1, v0, v1, st, z=0.0, kind="ribs", hinge=0, th=.05):
    """door leaf: ribs (pressed steel), planks (boards with Z braces); hinge: 0 left, 1 right"""
    with whole(t):
        w, h = u1 - u0, v1 - v0
        with t.at(u0, v0, z):
            if kind == "ribs":
                t.box(0, w, 0, h, 0, th, st, e=.010)
                n = max(2, round(h / .62))
                for i in range(n):
                    y0, y1 = .07 + (h - .07) * i / n, (h - .07) * (i + 1) / n
                    t.plate(rect(.08, w - .08, y0, y1, .03, 2), .018, st, e=.014, z=th, back=False)
            else:
                planks(t, w, 0, h, st, th=th, rough=0, bw=.14)
                for y in (.16 * h, .82 * h):
                    t.box(.03, w - .03, y - .06, y + .06, 0, .028, st.dark(.85), e=.004)
                if hinge:
                    t.panel((.06, .22 * h, .026), (.20, .22 * h, .026), (w - .06, .76 * h, .026), (w - .20, .76 * h, .026), .02, st.dark(.85), e=0)
                else:
                    t.panel((w - .20, .22 * h, .026), (w - .06, .22 * h, .026), (.20, .76 * h, .026), (.06, .76 * h, .026), .02, st.dark(.85), e=0)
            x = w - .01 if hinge else .01
            for y in (.16 * h, .82 * h):
                t.rod((x, y - .09, th + .012), (x, y + .09, th + .012), .020, IRON, 8)
                t.box(min(x, x + (-.34 if hinge else .34)), max(x, x + (-.34 if hinge else .34)), y - .028, y + .028, th + .018, th + .030, IRON, e=.004)


def sign(t, name, u, v, w, h=None, z=0.0, st=None):
    """board on a wall with its marking and screws"""
    h = h or w / decal_uv(name)[4]
    t.box(u - w / 2 - .02, u + w / 2 + .02, v - h / 2 - .02, v + h / 2 + .02, z, z + .022, st or WOODP, e=.005)
    t.decal(name, (u, v, z + .022), (1, 0, 0), (0, 1, 0), w, h)


def lamp(t, u, v, z=0.0, out=.45, st=GREENPAINT):
    """swan-neck lamp on a wall"""
    with t.at(u, v, z):
        t.turn([(.055, 0), (.055, .018)], st, 10)
        t.tube([(0, 0, .01), (0, .16, .10), (0, .18, out * .7), (0, .06, out)], .013, st, 6, bend=.12)
        with t.on((0, .07, out), (1, 0, 0), (0, 0, -1)):
            t.turn([(.02, .0), (.05, -.01), (.07, -.06), (.17, -.13), (.165, -.135), (.05, -.06)], st, 16, caps=False)
            t.ball((0, 0, -.10), .045, LAMP, 8)


# ------------------------------------------------------------ steel and timber
def beam(t, a, b, w, h, st=WOOD, up=(0, 0, 1), e=.006):
    """square timber or girder from a to b, w wide and h high"""
    d = [b[i] - a[i] for i in range(3)]
    L = math.hypot(*d)
    if abs(d[2]) > .98 * L:
        up = (1, 0, 0)
    with t.on(a, d, up):
        t.box(0, L, -h / 2, h / 2, -w / 2, w / 2, st, e=e, solid=False)


def rail(t, pts, h=1.0, st=IRON, gap=1.3, mid=2, r=.020, closed=False):
    """railing along points of the floor edge"""
    with whole(t):
        P = list(pts) + ([pts[0]] if closed else [])
        for k in range(mid + 1):
            z = h * (k + 1) / (mid + 1)
            t.tube([(x, y, q + z) for x, y, q in P], r if k == mid else r * .7, st, 7 if k == mid else 5)
        for a, b in zip(P, P[1:]):
            n = max(1, round(math.dist(a, b) / gap))
            for i in range(n + (b is P[-1] and not closed)):
                p = [a[j] + (b[j] - a[j]) * i / n for j in range(3)]
                t.rod(p, (p[0], p[1], p[2] + h), r, st, 6, caps=False)
        for a, b in zip(P, P[1:]):
            t.solid([(p[0] + d, p[1] + d, p[2] + z) for p in (a, b) for d in (-.03, .03) for z in (0, h)])


def stairs(t, x0, z0, x1, z1, w, st=WOOD, tread=None, rails=(True, True), rst=None, solid=True, sw=.05, r=.020):
    """straight flight along x from (x0, z0) up to (x1, z1), y = 0 to w"""
    with whole(t):
        n = max(2, round(abs(z1 - z0) / .185))
        dx, dz = (x1 - x0) / n, (z1 - z0) / n
        s = 1 if dx > 0 else -1
        for y in (.0, w - sw):
            t.prism([(x0 - s * .04, z0 - .02), (x0 + s * .24, z0 - .02), (x1, z1 - .16 - .8 * sw), (x1, z1 + .02), (x0 - s * .04, z0 + .16)], y, y + sw, st, e=.006)
        for i in range(n):
            x, z = x0 + dx * i, z0 + dz * (i + 1)
            t.box(min(x, x + dx + s * .03), max(x, x + dx + s * .03), .05, w - .05, z - .04, z, tread or st, e=.005, solid=False)
        for k, y in zip(rails, (.0, w)):
            if k:
                rail(t, [(x0 + s * .05, y, z0 + .15), (x1, y, z1)], .95, rst or st, mid=1, r=r)
        if solid:
            t.solid([(x0, y, z0) for y in (0, w)] + [(x1, y, z) for y in (0, w) for z in (z0, z1)])


def skin(t, fn, nu, nv, st, smooth=70, uv=None):
    """like t.grid, but cells may shrink to triangles; uv(point, u, v) -> texture position in metres"""
    t.begin()
    nu, nv = max(4, round(nu * (1, .6, .4)[t.lod])), max(2, round(nv * (1, .6, .4)[t.lod]))
    P = [[fn(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)]
    k = 1 / (TILE[st.sl] * st.scale)
    uv = uv or (lambda p, u, v: p[:2])
    for i in range(nu):
        for j in range(nv):
            q = []
            for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                p, w = P[a][b], (a / nu, b / nv)
                if all(math.dist(p, o[0]) > 1e-3 for o in q):
                    q.append((p, tuple(c * k for c in uv(p, *w))))
            if len(q) > 2:
                t.poly([p for p, _ in q], st, uv=[w for _, w in q], smooth=smooth)
    t.end()


def drift(t, x, y, rx, ry, h=.10, st=EARTH, yaw=0, n=18):
    """low heap of blown sand that runs out into the ground"""
    ph = t.rnd.uniform(0, 6)
    with t.at(x, y, 0, yaw=yaw):
        def fn(u, v):
            a = 2 * math.pi * u
            r = (1 - v) * (1 + .16 * math.sin(2 * a + ph) + .10 * math.sin(5 * a + ph * 2))
            return (r * rx * math.cos(a), r * ry * math.sin(a), h * (1 - (1 - v) ** 2) ** 1.5 - .03 * (1 - v) ** 4)
        skin(t, fn, n, 5, st)


def bucket(t, x, y, z, st=GREY, r=.14):
    with t.at(x, y, z, yaw=t.rnd.uniform(0, 360)):
        t.turn([(0, .012), (r * .74, .012), (r * .74, 0), (r, .27), (r * .97, .27), (r * .72, .02), (0, .02)][2:], st, 14, caps=False)
        t.turn([(r * .74, .02), (0, .021)], st, 12, caps=False)
        t.tube([(0, -r, .26), (r * .7, -r * .8, .18), (r * 1.15, 0, .13), (r * .7, r * .8, .18), (0, r, .26)], .006, IRON, 5, bend=.1)


def broom(t, a, b, st=WOOD):
    """broom (or boat hook) leaning from its foot a to its tip b"""
    t.rod(a, b, .014, st, 6)
    with t.on(a, [b[i] - a[i] for i in range(3)], (0, 0, 1)):
        t.box(-.03, .02, -.18, .18, -.035, .035, st, e=.006)
        t.box(-.11, -.03, -.17, .17, -.03, .03, BURLAP, e=.01)


def ladder(t, a, b, w=.42, st=WOOD):
    """ladder from foot a to top b, width along y of the frame"""
    with whole(t):
        for y in (-w / 2, w / 2):
            beam(t, (a[0], a[1] + y, a[2]), (b[0], b[1] + y, b[2]), .035, .07, st, e=.005)
        n = round(math.dist(a, b) / .29)
        for i in range(1, n):
            p = [a[j] + (b[j] - a[j]) * i / n for j in range(3)]
            t.rod((p[0], p[1] - w / 2, p[2]), (p[0], p[1] + w / 2, p[2]), .016, st, 6, caps=False)


def crate(t, x, y, z, lx, ly, lz, yaw=0, st=WOOD, mark=None):
    with t.at(x, y, z, yaw=yaw):
        t.box(-lx / 2 + .02, lx / 2 - .02, -ly / 2 + .02, ly / 2 - .02, .03, lz - .005, st, e=0, solid=False)
        for s in (-1, 1):
            for q in (.0, lz - .09):
                t.box(s * (lx / 2 - .012) - .012, s * (lx / 2 - .012) + .012, -ly / 2, ly / 2, q, q + .09, st.dark(.85), e=0, solid=False)
                t.box(-lx / 2 + .03, lx / 2 - .03, s * (ly / 2 - .012) - .012, s * (ly / 2 - .012) + .012, q, q + .09, st.dark(.85), e=0, solid=False)
            for c in (-1, 1):
                t.box(s * (lx / 2 - .012) - .013, s * (lx / 2 - .012) + .013, c * (ly / 2 - .05) - .05, c * (ly / 2 - .05) + .05, .09, lz - .09, st.dark(.85), e=0, solid=False)
        if mark:
            t.decal(mark, (lx / 2 - .02, 0, lz * .5), (0, 1, 0), (0, 0, 1), min(ly - .24, (lz - .2) * decal_uv(mark)[4]))


def noise(x, y=0.0, s=0):
    """smooth noise from -1 to 1, one hill per unit"""
    def r(i, j):
        v = math.sin(i * 127.1 + j * 311.7 + s * 74.7) * 43758.5453
        return (v - math.floor(v)) * 2 - 1
    i, j = math.floor(x), math.floor(y)
    u, v = x - i, y - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    return (r(i, j) * (1 - u) + r(i + 1, j) * u) * (1 - v) + (r(i, j + 1) * (1 - u) + r(i + 1, j + 1) * u) * v


def smooth(a, b, x):
    k = max(0.0, min(1.0, (x - a) / (b - a)))
    return k * k * (3 - 2 * k)


def leaf(t, p, yaw, L, w, st, up=65, arch=80, fold=.3, n=3):
    """one arched leaf, seen from both sides: starts at p, rises with the angle up and bends over by arch; fold > 0: groove along its middle"""
    if t.lod == 2:
        return
    if t.lod:
        n, fold = 2, 0
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    g = t.rnd.uniform(.72, 1.25)
    st = st.but(col=tuple(min(1, v * g) for v in st.col))
    q, rows = list(p), []
    for i in range(n + 1):
        k = i / n
        b = w * (.22 + .78 * math.sin(math.pi * min(1, k * 1.25 + .05)) if i < n else 0)
        m = (q[0], q[1], q[2])
        rows.append([m] if not b else [(m[0] + s * b, m[1] - c * b, m[2] + b * fold), *([m] if fold else []), (m[0] - s * b, m[1] + c * b, m[2] + b * fold)])
        a = math.radians(up - arch * (i + .5) / n)
        q = [q[0] + c * math.cos(a) * L / n, q[1] + s * math.cos(a) * L / n, q[2] + math.sin(a) * L / n]
    t.begin()
    for A, B in zip(rows, rows[1:]):
        for j in range(len(A) - 1):
            f = [A[j], A[j + 1], B[j + 1], B[j]] if len(B) > 1 else [A[j], A[j + 1], B[0]]
            t.poly(f, st, smooth=60), t.poly(f[::-1], st.but(shade=.8), smooth=60)
    t.end()


def grass(t, x, y, z, h=.3, n=12, st=DRY, w=.011, spread=.05):
    """tuft of thin bent blades"""
    for i in range(n if t.lod == 0 else n // 3):
        a, r = t.rnd.uniform(0, 360), spread * t.rnd.random()
        leaf(t, (x + r * math.cos(a), y + r * math.sin(a), z - .03), a + t.rnd.uniform(-50, 50), h * t.rnd.uniform(.6, 1.2), w * (1 + 2 * (t.lod > 0)), st, t.rnd.uniform(62, 88), t.rnd.uniform(40, 120), 0, 2)


def stone(t, x, y, z, r, st=OLDCONC):
    """broken stone, half in the ground"""
    o, a, b = t.rnd.uniform(0, 50), t.rnd.uniform(.7, 1.2), t.rnd.uniform(.45, .8)
    def fn(u, v):
        p, q = 2 * math.pi * u, math.pi * (v - .5)
        k = r * (1 + .30 * noise(o + 1.6 * math.cos(p) + 2 * v, 1.6 * math.sin(p), 3) * math.cos(q))
        return (x + k * math.cos(p) * math.cos(q), y + a * k * math.sin(p) * math.cos(q), z + b * k * math.sin(q))
    skin(t, fn, 7, 4, st, smooth=25)


def apron(t, ro, h=.24, out=1.0, gap=None, seed=0, n=64, st=EARTH):
    """blown sand against a wall all round, running out softly; ro(degrees) = way from the middle to the wall, gap = (from, to) in degrees stays nearly free"""
    def fn(u, v):
        a = 360 * u
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        k = .25 + .75 * smooth(-.5, .8, noise(c * 1.9 + 7, s * 1.9, seed)) + .10 * noise(c * 6, s * 6, seed + 1)
        if gap:
            k *= 1 - smooth(-12, 4, min(a - gap[0], gap[1] - a))
        w = 1 - v
        o = out * (.55 + .55 * k + .18 * noise(c * 4 + 3, s * 4, seed + 2))
        r = ro(a) - .06 + o * w
        return (r * c, r * s, h * k * (1 - w) ** 1.8 + .022 * math.sin(w * 15 + 3 * noise(c * 5, s * 5, seed)) * w * (1 - w) * 2 - .03 * smooth(.6, 1, w))
    skin(t, fn, n, 7, st)


def sleeve(t, pts, r, st, seed=0, n=14, nv=12, hem=.03):
    """sleeve of thick cloth along points, with creases across it and an uneven end"""
    P = [pts[0]]
    def at(k):
        k *= len(pts) - 1
        i = min(int(k), len(pts) - 2)
        return [pts[i][j] + (pts[i + 1][j] - pts[i][j]) * (k - i) for j in range(3)], r[i] + (r[i + 1] - r[i]) * (k - i)
    d = [pts[-1][j] - P[0][j] for j in range(3)]
    L = math.hypot(*d)
    d = [c / L for c in d]
    s = (0, 0, 1) if abs(d[2]) < .8 else (1, 0, 0)
    x = [d[1] * s[2] - d[2] * s[1], d[2] * s[0] - d[0] * s[2], d[0] * s[1] - d[1] * s[0]]
    m = math.hypot(*x)
    x = [c / m for c in x]
    y = [d[1] * x[2] - d[2] * x[1], d[2] * x[0] - d[0] * x[2], d[0] * x[1] - d[1] * x[0]]
    def fn(u, v):
        a = 2 * math.pi * u
        c, q = at(v)
        q *= 1 + .16 * noise(v * 9 + .8 * math.cos(a), math.sin(a) * 1.1, seed) + .07 * math.sin(v * 31 + 2 * math.sin(a + seed))
        e = hem * noise(math.cos(a) * 2, math.sin(a) * 2, seed + 4) * smooth(.8, 1, v)
        return tuple(c[j] + (x[j] * math.cos(a) + y[j] * math.sin(a)) * q + d[j] * e for j in range(3))
    skin(t, fn, n, nv, st, smooth=75)


def splash(t, L, v0=.0, h=.7, skip=(), name="y_run", z=.006):
    """dirt that the rain has thrown against the foot of a wall"""
    u = .5
    while u < L - .3:
        w = t.rnd.uniform(.9, 1.7)
        if not any(a < u + w * .4 and b > u - w * .4 for a, b in skip):
            k = h * t.rnd.uniform(.7, 1.3)
            t.decal(name, (u, v0 + k / 2, z), (0, 1, 0), (-1, 0, 0), k, w)
        u += w * t.rnd.uniform(.7, 1.2)


def patch(t, u, v, w, h, st, z=0.0):
    """rest of plaster or a mended place with a ragged outline on a wall"""
    o = t.rnd.uniform(0, 90)
    n = 22 if t.lod == 0 else 9
    P = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        k = (abs(c) ** 3 + abs(s) ** 3) ** (-1 / 3) * (1 + .22 * noise(c * 2.4 + o, s * 2.4) + .08 * noise(c * 8 + o, s * 8))
        P.append((u + w / 2 * c * k, v + h / 2 * s * k))
    t.plate(P, .014, st, e=0, z=z, back=False)


def deckchair(t, a=(.50, .06, .04), b=(.62, .58, .48)):
    """folding deckchair looking to +x, striped cloth hanging between its bars"""
    for y in (-.29, .29):
        beam(t, (.52, y, .02), (-.58, y, .90), .03, .045, WOOD)
        beam(t, (-.42, y * .9, .02), (.50, y * .9, .46), .03, .045, WOOD)
        beam(t, (-.42, y * .9, .03), (-.34, y, .70), .018, .03, WOOD)
    for p in ((-.58, .90), (.50, .46), (-.42, .03), (.50, .03)):
        t.rod((p[0], -.30, p[1]), (p[0], .30, p[1]), .016, WOOD, 7)
    for i in range(5):
        y0, y1 = -.25 + .1 * i, -.15 + .1 * i
        t.grid(lambda u, v: (.50 - 1.08 * u, y0 + (y1 - y0) * v, .47 + .44 * u - .30 * math.sin(math.pi * u) ** 1.1 * (1.1 - .5 * u)), 9, 1, S("canvas", a if i % 2 else b, wear=0), thick=.006)


def parasol(t, h=2.15, r=1.15, a=(.52, .07, .04), b=(.62, .58, .48), tilt=8):
    with t.at(0, 0, 0, pitch=tilt):
        t.rod((0, 0, 0), (0, 0, h + .06), .018, WOOD, 8)
        t.ball((0, 0, h + .07), .03, WOOD, 8)
        t.begin()
        R = [(0, h + .03), (r * .5, h - .10), (r, h - .36), (r * 1.005, h - .47)]
        for i in range(8):
            c = S("canvas", a if i % 2 else b, wear=0)
            for (r0, z0), (r1, z1) in zip(R, R[1:]):
                q = [(r0 * math.cos(k), r0 * math.sin(k), z0) for k in (i * math.pi / 4,)] + [(r1 * math.cos(k), r1 * math.sin(k), z1) for k in (i * math.pi / 4, (i + 1) * math.pi / 4)]
                q += [(r0 * math.cos((i + 1) * math.pi / 4), r0 * math.sin((i + 1) * math.pi / 4), z0)] if r0 else []
                t.poly(q, c), t.poly([(p[0], p[1], p[2] - .004) for p in q][::-1], c.dark(.8))
        t.end()
        for i in range(8 if t.lod == 0 else 0):
            k = i * math.pi / 4
            t.tube([(0, 0, h - .42), (r * .5 * math.cos(k), r * .5 * math.sin(k), h - .13)], .006, IRON, 4)


def gull(t, x, y, z, yaw=0):
    """gull standing on something"""
    with t.at(x, y, z, yaw=yaw):
        w = S("plastic", (.72, .71, .67), wear=0)
        t.tube([(-.20, 0, .13), (-.12, 0, .15), (0, 0, .17), (.10, 0, .21), (.13, 0, .27), (.17, 0, .30), (.20, 0, .295)], [.012, .045, .065, .05, .034, .036, .015], w, 8)
        t.tube([(.19, 0, .292), (.25, 0, .278)], [.014, .004], LAMPO.but(look=0), 5)
        for s in t.sides():
            t.tube([(.06, .045, .20), (-.08, .058, .175), (-.26, .02, .15)], [.02, .032, .006], GREY, 5)
            t.rod((0, .02, 0), (0, .02, .12), .005, LAMPO.but(look=0), 4)


def coat(t, u, v, z, st=S("canvas", (.10, .12, .055), wear=0)):
    """coat hanging on a hook of a wall: narrow at the loop, deep folds towards the uneven hem, limp sleeves"""
    t.tube([(u, v + .02, z), (u, v, z + .07), (u, v + .05, z + .09)], .008, IRON, 5)
    o = t.rnd.uniform(0, 50)
    def fn(a, b):
        k = 2 * a - 1
        w = .05 + .17 * smooth(0, .18, b) + .06 * b + .012 * noise(b * 5, k, o)
        f = .035 * smooth(.1, .9, b) * (math.cos(a * 21 + 1.5 * noise(b * 2, 0, o)) + .5 * math.cos(a * 37 + o))
        return (u - w * k, v - .01 - (.93 + .05 * noise(a * 5, 0, o) + .03 * k) * b - .05 * abs(k) * smooth(0, .1, b), z + .012 + (.10 + f) * max(0, 1 - k * k) ** .5 * min(1, .35 + b * 4))
    t.grid(fn, 18, 6, st, smooth=60)
    for s in (-1, 1):
        sleeve(t, [(u + s * .17, v - .10, z + .07), (u + s * .235, v - .38, z + .085), (u + s * .215, v - .70, z + .08)], [.055, .052, .046], st.dark(.9), seed=o + s, n=7, nv=7)
    t.box(u - .012, u + .012, v - .80, v - .16, z + .128, z + .138, st.dark(.6), e=.003, solid=False)
    for i in range(4):
        t.ball((u + .035, v - .24 - .15 * i, z + .142), .012, BRASS, 6)


# ------------------------------------------------------------ pillbox
def drum(t, r, z0, z1, st, holes, n=36):
    """round wall with splayed stepped embrasures; r(z) = radius, holes in degrees (a0, a1, z0, z1)"""
    t.begin()
    f = lambda a, z, d=0.0: ((r(z) - d) * math.cos(math.radians(a)), (r(z) - d) * math.sin(math.radians(a)), z)      # noqa: E731
    A = cuts(0, 360, 360 / n, [v for h in holes for v in h[:2]])
    Z = cuts(z0, z1, .45 if t.lod == 0 else 3, [v for h in holes for v in h[2:4]])
    run = lambda a, z: (math.radians(a) * 2.5 / 3.0, z / 3.0)      # noqa: E731
    for a, b in zip(A, A[1:]):
        for c, d in zip(Z, Z[1:]):
            if not any(h[0] < (a + b) / 2 < h[1] and h[2] < (c + d) / 2 < h[3] for h in holes):
                t.poly([f(a, c), f(b, c), f(b, d), f(a, d)], st, uv=[run(a, c), run(b, c), run(b, d), run(a, d)], smooth=30)
    for h in holes:
        ac, zc, da, dz = (h[0] + h[1]) / 2, (h[2] + h[3]) / 2, (h[1] - h[0]) / 2, (h[3] - h[2]) / 2
        U = [(a - ac) / da for a in A if h[0] - .01 <= a <= h[1] + .01]
        def ring(s, sv, d):
            return [f(ac + da * s * u, zc - dz * sv, d) for u in U] + [f(ac + da * s * u, zc + dz * sv, d) for u in reversed(U)]
        R = [ring(*q) for q in (h[4] if len(h) > 4 else ((1, 1, 0), (1, 1, .16), (.74, .66, .16), (.74, .66, .32), (.52, .36, .32), (.52, .36, .55)))]
        for X, Y in zip(R, R[1:]):
            for j in range(len(X)):
                k = (j + 1) % len(X)
                t.poly([X[j], X[k], Y[k], Y[j]], st)
        t.poly(R[-1], VOID)
    t.end()


@model(6.2)
def pillbox(t):
    """round pillbox (5 m) with a thick mushroom cap; on top the guard has set up a deckchair and a parasol"""
    st, cap = CAMOCONC, OLDCONC
    R = lambda z: 2.42 - .10 * z + .14 * max(0, 1 - z / .35)      # noqa: E731
    door = ((1, 1, 0), (1, 1, .42))
    drum(t, R, -.3, 2.05, st, [(-22, 22, 1.05, 1.62), (48, 84, 1.05, 1.62), (-84, -48, 1.05, 1.62), (120, 146, 1.05, 1.55), (168, 192, -.3, 1.92, door)], 40)
    cast_cap(t, cap, 2.76, 2.02, ((27, 15, .46), (236, 18, .50), (128, 8, .28), (322, 7, .30)))
    t.solid([(2.45 * math.cos(a * .785), 2.45 * math.sin(a * .785), z) for a in range(8) for z in (0, 2.05)])
    t.solid([(2.7 * math.cos(a * .785), 2.7 * math.sin(a * .785), z) for a in range(8) for z in (2.05, 2.6)])
    pill_back(t)
    with t.at(.35, .25, 2.605, yaw=18):
        deckchair(t)
    with whole(t), t.at(-.45, .95, 2.56):
        t.turn([(.24, 0), (.24, .05), (.05, .09)], CONC, 14)
        parasol(t)
    with t.at(.75, -.62, 2.57, yaw=25):              # cool box, mug, binoculars
        t.box(-.24, .24, -.16, .16, 0, .26, BLUEWOOD.but(sl="paint"), e=.02)
        t.box(-.25, .25, -.17, .17, .265, .33, WHITE, e=.015)
        t.tube([(-.2, -.175, .24), (-.2, -.2, .38), (.2, -.2, .38), (.2, -.175, .24)], .008, STEEL, 5, bend=.04)
        t.turn([(.035, .33), (.04, .42), (.034, .42), (.03, .34), (0, .34)], RED, 10, caps=False)
    gull(t, -1.3, -1.35, 2.505, 200)


def cast_cap(t, st, R, z0, bites):
    """round concrete slab (37 cm) cast between upright boards: flat facets, drip groove below, edges broken off down to the reinforcement at bites = (degrees, width, depth)"""
    n = (96, 48, 28)[t.lod]
    lip = [(-.72, 0), (-.20, 0), (-.18, .035), (-.14, .035), (-.12, 0), (-.03, .0), (0, .03)]
    side = [(0, .03), (0, .14), (0, .25), (0, .35), (-.03, .38)]
    top = [(-.03, .38), (-.32, .425), (-1.0, .50), (-1.9, .57), (-R, .60)]
    bare = st.but(col=(.56, .48, .36))
    off = [t.rnd.uniform(-.009, .009) for _ in range(n)]
    def deep(a):                                     # the farthest model has too few corners for the broken places
        return 0 if t.lod == 2 else max(d * max(0, 1 - (((a - c + 180) % 360 - 180) / w) ** 2) ** .6 * (.75 + .45 * noise(a * .45, 0, 9)) for c, w, d in bites)
    def pt(i, r, z):
        a = 360 * (i % n) / n
        d = deep(a)
        if r > -.5:
            k = smooth(-.02, .30, z) * d * (1 if r > -.1 else .55)
            r += off[i % n] * (r > -.1) - k + (.09 * noise(a * .23, z * 9, 2) * min(1, d * 6) if z > .05 else 0)
            z -= .22 * d * (z > .3)
        r += R
        return (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z0 + z)
    k = 1 / (TILE[st.sl] * st.scale)
    for prof, kind in ((lip, 0), (side, 1), (top, 2)):
        t.begin()
        for (r0, a0), (r1, a1) in zip(prof, prof[1:]):
            for i in range(n):
                q = [pt(i, r0, a0), pt(i + 1, r0, a0), pt(i + 1, r1, a1), pt(i, r1, a1)]
                b = kind and max(deep(360 * i / n), deep(360 * (i + 1) / n)) > .03 and r0 > -.1
                x = 2 * math.pi * R / n
                uv = [(p[2] * k, (i + e) * x * k) for p, e in zip(q, (0, 1, 1, 0))] if kind < 2 else [(p[0] * k, p[1] * k) for p in q]
                if r1 == -R:
                    q, uv = q[:3], uv[:3]
                t.poly(q, bare if b else st, uv=uv, smooth=0 if kind == 1 else 40)
        t.end()
    for c, w, d in bites:                            # bent reinforcement in the broken places
        m = int(w / 3) if t.lod == 0 else 0
        for i in range(m + 1 if m else 0):
            a = math.radians(c + (i / m - .5) * w * 1.2)
            x, y = math.cos(a), math.sin(a)
            for z, e in ((.27, t.rnd.uniform(-.10, .08)), (.10, 0)):
                o = R - (.02 if e else .10) + t.rnd.uniform(-.05, .05)
                t.tube([(x * (R - d - .2), y * (R - d - .2), z0 + z), (x * (R - .12), y * (R - .12), z0 + z), (x * o, y * o, z0 + z + e)], .009, RUSTY, 5)
        if m:
            for z in (.27, .12):
                t.tube([((R - d * .62) * math.cos(math.radians(c + w * q)), (R - d * .62) * math.sin(math.radians(c + w * q)), z0 + z + .01 * q) for q in (-1, -.6, -.2, .2, .6, 1)], .009, RUSTY, 5)


def pill_back(t):
    """entrance at the back: steel door, sandbag walls, ladder to the roof, drain"""
    with face(t, (-2.0, .48), (-2.0, -.48)):
        leaf_door(t, .0, .96, .0, 1.92, GREENPAINT, z=.03)
        t.tube([(.82, .92, .08), (.82, .92, .14), (.82, 1.14, .14), (.82, 1.14, .08)], .012, STEEL, 6, bend=.02)
        t.decal("y_klein", (.48, 1.62, .098), (1, 0, 0), (0, 1, 0), .62)
    for s in t.sides():
        for k in range(5):
            for i in range(4 - (k > 3)):
                t.bag(-2.66 - .47 * i - (.23 if k % 2 else 0), .98 + .05 * math.sin(i * 2 + k), k * .155, yaw=0)
    t.solid([(x, y, z) for x in (-4.3, -2.3) for y in (.80, 1.15) for z in (0, .78)])
    t.solid([(x, -y, z) for x in (-4.3, -2.3) for y in (.80, 1.15) for z in (0, .78)])
    ladder(t, (-1.45, 2.95, 0), (-1.25, 2.42, 2.95), .40)
    bucket(t, -2.45, 1.45, 0)
    apron(t, lambda a: 2.50, .34, 1.1, (152, 208))
    for k, A in enumerate((range(-44, 45, 11), range(-38, 28, 11), (-33, -22, -11, 11))):       # sandbags under the front embrasure
        for a in A:
            b = math.radians(a + t.rnd.uniform(-1, 1))
            r = 2.74 - .05 * k
            t.bag(r * math.cos(b), r * math.sin(b), .02 + .155 * k, yaw=a + 90)
    t.solid([(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z) for r in (2.4, 2.9) for a in (-46, 0, 46) for z in (0, .45)])
    for a in (16, -16, 66, -66, 133, 245, 290):      # rain has washed dirt out of the embrasures and over the edge
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        if abs(a) < 200:
            t.decal("y_run", (2.34 * c, 2.34 * s, .70), (0, 0, -1), (-s, c, 0), .80, .8, bend=True, lift=.014)
        t.decal("y_run", (2.76 * c, 2.76 * s, 2.22), (0, 0, -1), (-s, c, 0), .34, .6, bend=True, lift=.010)
    for i in range(9):
        a = math.radians((52, 74, 97, 122, 148, 214, 251, 285, 306)[i])
        r = 2.62 + .25 * (i % 3)
        grass(t, r * math.cos(a), r * math.sin(a), .06, .26 + .05 * (i % 4), 13, DRY if i % 3 else LEAF)
        stone(t, (r + .35) * math.cos(a + .1), (r + .35) * math.sin(a + .1), .01, .05 + .03 * (i % 3))
    with t.at(-.9, .1, 2.58):                        # air pipe with its hat
        t.turn([(.13, 0), (.13, .05), (.085, .06), (.085, .34)], RUSTY, 18, caps=False)
        t.turn([(.07, .40), (.17, .36), (.175, .38), (0, .50)], RUSTY, 20)
        for i in range(3):
            t.rod((.08 * math.cos(i * 2.1), .08 * math.sin(i * 2.1), .30), (.10 * math.cos(i * 2.1), .10 * math.sin(i * 2.1), .42), .008, IRON, 4)


@model(6.4)
def pillbox_b(t):
    """six-sided pillbox in two steps, board-formed concrete; on its roof a herb garden in ammunition boxes and a satellite dish"""
    R1, R2 = 2.75, 1.95
    hexa = lambda r, z: [(r * math.cos(math.radians(30 + 60 * i)), r * math.sin(math.radians(30 + 60 * i)), z) for i in range(6)]      # noqa: E731
    H = hexa(R1, 0)
    for i in range(6):
        a, b = H[i - 1], H[i]                        # side i looks to 60 * i degrees
        with face(t, a, b):
            L = R1
            if i == 3:
                wall(t, L, 0, 1.75, .45, OLDCONC, [(.9, 1.86, 0, 1.70)])
                leaf_door(t, .9, 1.86, .0, 1.68, S("rust", (.13, .15, .07), wear=0), z=-.30)
                t.box(.72, 2.04, 1.72, 1.98, -.2, .55, OLDCONC, e=.03)
                sign(t, "y_matte", 1.38, 1.85, .95, z=.55)
                t.box(.95, 1.80, .0, .03, .10, .62, RUBBER, e=.01)
                continue
            h = (.55, 2.20, .95, 1.42)
            wall(t, L, 0, 1.75, .30, OLDCONC, [h], solid=False, back=False)
            steps = [(1, 1, -.30), (.74, .62, -.30), (.74, .62, -.44), (.50, .34, -.44), (.50, .34, -.60)]
            rings = []
            for su, sv, z in steps:
                cx, cy, wx, wy = (h[0] + h[1]) / 2, (h[2] + h[3]) / 2, (h[1] - h[0]) / 2 * su, (h[3] - h[2]) / 2 * sv
                rings.append([(cx - wx, cy - wy, z), (cx + wx, cy - wy, z), (cx + wx, cy + wy, z), (cx - wx, cy + wy, z)])
            for X, Y in zip(rings, rings[1:]):
                for j in range(4):
                    t.poly([X[j], X[(j + 1) % 4], Y[(j + 1) % 4], Y[j]], OLDCONC)
            t.poly(rings[-1], VOID)
            t.decal("y_run", ((h[0] + h[1]) / 2, .52, .006), (0, -1, 0), (1, 0, 0), .8, 1.3)
            t.decal("y_run", (.3, 1.25, .006), (0, -1, 0), (1, 0, 0), .9, .5)
            t.panel((h[0] - .15, 1.45, .14), (h[1] + .15, 1.45, .14), (h[1] + .15, 1.60, .0), (h[0] - .15, 1.60, .0), .04, OLDCONC, e=.015)
    o = lambda r: [(x, y) for x, y, _ in hexa(r, 0)]      # noqa: E731
    t.solid([(x, y, z) for x, y, _ in hexa(R1, 0) for z in (0, 2.0)])
    t.plate(soften(o(R1 + .16), .10), .26, OLDCONC, e=.05, z=1.74)
    t.plate(soften(o(R2 + .28), .10), .30, OLDCONC.dark(.92), e=.05, z=2.0)
    t.plate(soften(o(R2), .10), .32, OLDCONC, e=.05, z=2.3)
    t.solid([(x, y, z) for x, y, _ in hexa(R2, 0) for z in (2.0, 2.62)])
    for x, y, yaw, w in ((-.1, 1.15, 0, 1.5), (-.1, -1.15, 0, 1.5), (.75, .15, 90, 1.3)):        # beds in ammunition boxes
        with t.at(x, y, 2.62, yaw=yaw):
            for a, b, c, d in ((-w / 2, w / 2, -.25, -.22), (-w / 2, w / 2, .22, .25), (-w / 2, -w / 2 + .03, -.22, .22), (w / 2 - .03, w / 2, -.22, .22)):
                t.box(a, b, c, d, 0, .30, WOODP, e=.005, solid=False)
            t.box(-w / 2 + .03, w / 2 - .03, -.22, .22, .02, .25 if t.lod < 2 else .42, EARTH if t.lod < 2 else LEAF.dark(.6), e=0, skip="b", solid=False)
            bed(t, w, 2 if yaw else 0 if y > 0 else 1)
            if not yaw:
                t.decal("munition", (0, -.252, .15), (1, 0, 0), (0, 0, 1), .8)
                t.decal("munition", (0, .252, .15), (-1, 0, 0), (0, 0, 1), .8)
    with whole(t), t.at(-1.0, .05, 2.62, yaw=-8):
        scarecrow(t)
    with t.at(.15, -.15, 2.62, yaw=-40):              # satellite dish on a tripod, with its cable
        for a in (0, 2.09, 4.19):
            t.rod((.38 * math.cos(a), .38 * math.sin(a), 0), (0, 0, .62), .014, IRON, 6)
        t.rod((0, 0, .55), (0, 0, .92), .024, IRON, 8)
        with t.at(0, 0, 1.05, pitch=-38):
            t.turn([(.0, .02), (.20, .045), (.36, .10), (.50, .19), (.512, .185), (.37, .085), (.20, .025), (0, 0)][::-1], GREY.but(col=(.50, .50, .47)), 28, axis="x")
            t.tube([(.17, 0, -.50), (.52, 0, -.22), (.56, 0, -.02)], .012, IRON, 5)
            t.tube([(.60, 0, -.02), (.50, 0, 0)], [.03, .045], WHITE, 10)
    with t.at(yaw=-120):                             # its cable lies on the steps, runs down the wall in clips and ends in a box
        C = [(.10, .14, 2.64), (.30, -.10, 2.635), (.62, -.22, 2.635), (.95, .25, 2.635), (.80, .62, 2.635), (1.20, .78, 2.635), (1.60, .80, 2.635), (1.705, .82, 2.60), (1.712, .84, 2.335), (1.76, .86, 2.315), (1.90, .92, 2.315), (1.95, .93, 2.28),
             (1.955, .95, 2.03), (2.0, .96, 2.015), (2.30, 1.05, 2.015), (2.49, 1.07, 2.012), (2.545, 1.07, 1.97), (2.545, 1.08, 1.76), (2.50, 1.08, 1.725), (2.42, 1.08, 1.715), (2.397, 1.08, 1.66), (2.397, 1.09, 1.0)]
        t.tube(C, .013, PLASTIC, 7, bend=.05)
        for x, y, z, k in ((1.45, .80, 2.62, 0), (2.15, 1.0, 2.0, 0), (2.382, 1.085, 1.50, 1), (2.382, 1.09, 1.20, 1)):
            t.box(x, x + (.022 if k else .03), y - .035, y + .035, z, z + (.03 if k else .022), STEEL, e=.004, solid=False)
        t.box(2.37, 2.47, 1.01, 1.17, .80, 1.0, GREENPAINT, e=.012, solid=False)
        t.rod((2.42, 1.09, .99), (2.42, 1.09, 1.03), .022, IRON, 8)
        t.decal("s_24v", (2.471, 1.09, .90), (0, 1, 0), (0, 0, 1), .13)
    with t.at(1.12, 1.90, 2.0, yaw=20):               # watering can
        t.turn([(.10, 0), (.115, .02), (.105, .24), (.06, .27)], GREENPAINT, 14)
        t.tube([(.09, 0, .06), (.24, 0, .20), (.33, 0, .33)], [.025, .016, .014], GREENPAINT, 7)
        t.tube([(-.09, 0, .06), (-.22, 0, .18), (-.10, 0, .33), (.05, 0, .27)], .010, GREENPAINT, 5, bend=.08)
    with face(t, (-1.93, .48), (-1.93, -.48)):
        sign(t, "y_garten", .48, 2.47, 1.1, z=.24)
    with t.on((0, -R1 * math.cos(math.radians(30)), 0), (1, 0, 0), (0, 0, 1)):          # rungs up to the garden
        for i in (0, 1, 4, 5):
            t.tube([(-.2, .45 + .27 * i, -.02), (-.2, .45 + .27 * i, .14), (.2, .45 + .27 * i, .14), (.2, .45 + .27 * i, -.02)], .013, RUSTY, 6, bend=.03)
    apron(t, lambda a: R1 * .866 / math.cos(math.radians((a + 30) % 60 - 30)), .30, 1.05, (162, 205), 4)
    for i, a in enumerate((20, 47, 88, 101, 139, 224, 247, 292, 331)):
        r, b = 2.85 + .2 * (i % 3), math.radians(a)
        grass(t, r * math.cos(b), r * math.sin(b), .05, .24 + .05 * (i % 4), 13, DRY if i % 3 else LEAF)
        stone(t, (r + .3) * math.cos(b + .1), (r + .3) * math.sin(b + .1), .01, .05 + .03 * (i % 3))
    for k in range(3):
        for i in range(3 - k // 2):
            for q in range(2 - (k > 1)):
                t.bag(-2.85 - .30 * q - .1 * (k % 2), 1.35 + .50 * i + .2 * (k % 2), .155 * k, yaw=90)
    bucket(t, -2.75, -1.35, 0, RED)


def bed(t, w, kind):
    """plants in a box w long: 0 lettuce and cabbage, 1 herbs with a sunflower, 2 tomatoes tied to sticks"""
    if t.lod == 2:
        return
    R, r0 = t.rnd, .25
    if kind == 0:
        for i in range(6):
            x, y, c = -w / 2 + .15 + i * (w - .3) / 5, (-1) ** i * .07, ((.28, .44, .09), (.20, .34, .19), (.34, .13, .12))[i % 3]
            for k in range(13):
                leaf(t, (x, y, r0), k * 137 + R.uniform(-9, 9), .20 + .011 * k, .085 + .004 * k, LEAF.but(col=c), 86 - 4 * k, 20 + 4 * k, .45)
    elif kind == 1:
        for i in range(7):
            x, y, h = -w / 2 + .13 + i * (w - .26) / 6, R.uniform(-.12, .12), R.uniform(.16, .34)
            c = LEAF.but(col=((.20, .36, .08), (.31, .40, .20), (.15, .30, .08))[i % 3])
            for k in range(5):
                a = k * 72 + R.uniform(-20, 20)
                q = (x + h * .35 * math.cos(math.radians(a)), y + h * .35 * math.sin(math.radians(a)), r0 + h * R.uniform(.8, 1.1))
                t.tube([(x, y, r0 - .02), q], .004, c.dark(.7), 3)
                for m in range(6):
                    e = .35 + .13 * m
                    leaf(t, (x + (q[0] - x) * e, y + (q[1] - y) * e, r0 + (q[2] - r0) * e), m * 137 + a, .12, .034, c, 35, 50, 0, 2)
        t.tube([(.35, .05, r0), (.37, .06, r0 + .5), (.42, .04, r0 + .86), (.50, .03, r0 + .92)], .014, LEAF.dark(.7), 6, bend=.06)
        for k in range(6):
            leaf(t, (.36, .055, r0 + .18 + .11 * k), k * 140, .22, .07, LEAF.but(col=(.22, .36, .08)), 40, 90, .25)
        with t.at(.51, .03, r0 + .92, pitch=68):
            t.turn([(.0, .02), (.05, .018), (.06, 0), (0, -.015)], S("burlap", (.13, .07, .03), wear=0), 14)
            for k in range(15):
                leaf(t, (.045 * math.cos(k * .419), .045 * math.sin(k * .419), .004), k * 24, .10, .022, S("canvas", (.62, .36, .03), wear=0), 12, -10, .2, 2)
    else:
        for i in range(4):
            x, h = -w / 2 + .17 + i * (w - .34) / 3, R.uniform(.85, 1.2)
            t.rod((x, 0, .2), (x + R.uniform(-.05, .05), .02, r0 + h + .1), .011, WOOD, 6)
            t.tube([(x + .03, .02, r0 - .02), (x - .02, .02, r0 + h * .35), (x + .025, -.01, r0 + h * .7), (x, .02, r0 + h)], .008, LEAF.dark(.7), 5)
            for z in (.45, .8):
                t.tube([(x + .03 * math.cos(a), .01 + .03 * math.sin(a), r0 + h * z) for a in (0, 1.57, 3.14, 4.71)], .004, ROPE, 4, closed=True)
            for k in range(14):                      # leaves of five leaflets on bent stalks
                a, z, L = k * 137 + i * 40, r0 + h * (.12 + .062 * k), (.30 - .009 * k) * R.uniform(.8, 1.2)
                c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                P = [(x + c * L * q, s * L * q, z + L * (.55 * q - .75 * q * q)) for q in (.05, .5, .75, 1)]
                t.tube(P, .0035, LEAF.dark(.8), 3, caps=False)
                for p, d, l in ((P[1], 65, .8), (P[1], -65, .8), (P[2], 55, .9), (P[2], -55, .9), (P[3], 0, 1.2)):
                    leaf(t, p, a + d, .15 * l, .055 * l, LEAF.but(col=(.17, .31, .06)), 8, 60, 0, 2)
            for k in range(5):
                a, z = k * 2.3 + i, r0 + h * (.18 + .14 * k)
                for m in range(2 + (k % 2)):
                    u = .034 * R.uniform(.7, 1.15)
                    t.ball((x + (.075 + .03 * m) * math.cos(a + .4 * m), (.075 + .03 * m) * math.sin(a + .4 * m), z - .05 * m), u, S("plastic", ((.48, .04, .02), (.50, .13, .02), (.20, .26, .05))[(k + m + i) % 3], wear=0), 9, squash=(1, 1, .86))


def scarecrow(t):
    """old uniform coat on a wooden cross: torn hem, belt, buttons, straw in the sleeves, sack face under a steel helmet"""
    st = S("canvas", OLIVE_, 1, wear=0)
    beam(t, (0, 0, -.02), (0, 0, 1.46), .06, .055, WOOD)
    beam(t, (-.035, -.74, 1.25), (-.035, .74, 1.29), .05, .045, WOOD, e=.006)
    prof = [(1.425, .07, .085), (1.395, .085, .15), (1.34, .11, .215), (1.24, .125, .225), (1.08, .135, .215), (.95, .115, .185), (.90, .125, .20), (.72, .155, .25), (.54, .18, .285), (.34, .20, .31)]
    def body(a, v, off=0.0):                         # a = angle from the front, v = 0 at the collar to 1 at the hem
        i = min(int(v * 9), 8)
        q = v * 9 - i
        z, kx, ky = (prof[i][j] + (prof[i + 1][j] - prof[i][j]) * q for j in range(3))
        low = smooth(.55, 1, v)
        f = low * (.040 * math.sin(a * 6 + 1.2 * noise(a, v * 2, 5)) + .022 * math.sin(a * 11 + 1)) + .012 * noise(a * 2.2, v * 10, 6) + .006 * math.sin(v * 50 + 3 * math.sin(a * 2)) * (1 - low)
        tear = .16 * max(0, 1 - abs(a - 1.9) / .10) + .11 * max(0, 1 - abs(a - 4.3) / .14) + .05 * noise(a * 4, 0, 7) + .025 * noise(a * 13, 0, 8)
        return ((kx + f + off) * math.cos(a), (ky + f + off) * math.sin(a), z + tear * smooth(.72, 1, v))
    n = 46
    def shell(u, v):                                 # the front edges overlap and gape below the belt
        g = .30 * smooth(.62, 1, v)
        return body(-.10 + g + (2 * math.pi + .22 - 1.7 * g) * u, v, .014 * u)
    skin(t, shell, n, 24, st, smooth=65)
    on = lambda a0, a1, v0, v1, o: (lambda u, v: body(a0 + (a1 - a0) * u, v0 + (v1 - v0) * v, o))      # noqa: E731
    dark = st.but(col=tuple(c * .7 for c in OLIVE_), look=0)
    with whole(t):
        skin(t, on(0, 2 * math.pi, .535, .585, .024), 30, 2, S("canvas", (.11, .065, .03), wear=0), smooth=65)
        with t.at(.16, 0, .925):
            t.tube([(0, -.035, -.03), (0, .035, -.03), (0, .035, .03), (0, -.035, .03)], .006, BRASS, 5, closed=True)
        for a in (.62, -.62):                        # pockets with flaps, lapels
            for v0, v1, o in ((.27, .42, .022), (.27, .315, .034), (.68, .84, .028), (.68, .73, .042)):
                skin(t, on(a - .30, a + .30, v0, v1, o), 5, 3, dark, smooth=50)
        for s in (1, -1):
            t.begin()
            q = [body(s * a, v, o) for a, v, o in ((.12, .02, .03), (.95, .05, .035), (.75, .17, .035), (.14, .30, .025))]
            t.poly(q if s > 0 else q[::-1], dark), t.poly(q[::-1] if s > 0 else q, dark)
            t.end()
        for v in (.20, .29, .38, .47, .66):
            t.ball(body(.15, v, .03), .014, BRASS, 7)
    for s in t.sides():
        sleeve(t, [(-.01, .13, 1.325), (-.01, .30, 1.30), (-.01, .46, 1.255), (-.01, .63, 1.245)], [.095, .085, .078, .088], st, seed=3 + s, n=14, nv=16, hem=.05)
        for i in range(16 if t.lod == 0 else 4):
            a = i * 2.4
            leaf(t, (.05 * math.cos(a) * .8, .58, 1.25 + .05 * math.sin(a)), 90 + 35 * math.cos(a), t.rnd.uniform(.16, .30), .006, STRAW, 30 * math.sin(a) - 8, 50, 0, 2)
    for i in range(14 if t.lod == 0 else 4):
        leaf(t, (.07 * math.cos(i * 2.4), .08 * math.sin(i * 2.4), 1.42), i * 137, .12, .006, STRAW, 20, 90, 0, 2)
    grass(t, 0, 0, .36, .20, 12, STRAW, .006, .12)
    def head(u, v):
        a, q = 2 * math.pi * u, v
        r = (.050, .070, .115, .138, .140, .125, .085, .0)[min(7, int(q * 7))]
        r2 = (.050, .070, .115, .138, .140, .125, .085, .0, 0)[min(7, int(q * 7)) + 1]
        r += (r2 - r) * (q * 7 - int(q * 7))
        r *= 1 + (.10 * math.cos(a * 9) * (1 - smooth(.1, .5, q)) + .05 * noise(math.cos(a) * 2, q * 5, 4))
        return (r * math.cos(a), r * .92 * math.sin(a), 1.43 + .33 * q)
    sack = S("burlap", (.52, .40, .22), wear=0)
    skin(t, head, 27, 14, sack, smooth=80)
    t.tube([(.062 * math.cos(a * .63), .060 * math.sin(a * .63), 1.465 + .005 * math.sin(a)) for a in range(10)], .009, ROPE, 5, closed=True)
    for y in (-.052, .050):                          # eyes: two odd buttons sewn on
        with t.on((.131, y, 1.625), (-.30 * (1 if y > 0 else -1), 1, 0), (0, 0, 1)):
            t.turn([(.024 if y < 0 else .019, -.01), (.024 if y < 0 else .019, .008), (.012, .011)], BLACKP if y < 0 else BLUEWOOD.but(sl="paint"), 14)
            t.rod((-.008, -.008, .012), (.008, .008, .012), .003, ROPE, 4), t.rod((-.008, .008, .012), (.008, -.008, .012), .003, ROPE, 4)
    M = [(.126 - 3 * y * y, y, 1.535 + 5 * y * y + .2 * y) for y in (-.065, -.04, -.013, .013, .04, .065)]
    t.tube(M, .0045, BLACKP, 5)
    for x, y, z in M:
        t.rod((x + .002, y, z - .013), (x + .002, y, z + .013), .003, BLACKP, 4)
    t.rod((.125, 0, 1.585), (.235, .01, 1.572), .020, S("plastic", (.55, .17, .02), wear=0), 9, r2=.004)
    with t.at(-.005, .01, 1.66, pitch=-7, roll=9):
        t.turn([(.232, -.005), (.228, .012), (.190, .035), (.178, .075), (.150, .125), (.095, .160), (0, .172)], OLIVE, 28, caps=False, smooth=60)
        t.turn([(.232, -.005), (.180, .03), (0, .05)], OLIVE.dark(.5), 28, caps=False)
        for s in (-1, 1):
            t.tube([(.02, s * .17, .02), (.055, s * .135, -.10), (.07, s * .05, -.215)], .005, S("canvas", (.11, .065, .03), wear=0), 4)


# ------------------------------------------------------------ ammunition bunker
def portal_top(y):
    """upper edge of the front wall of the bunker"""
    return 2.47 + 1.13 * math.cos(max(-1, min(1, y / 3.15)) * math.pi / 2) ** 1.4


STEPX, SLUMP = -1.2, (-2.5, -3.25)                       # way up to the pipes; place where the earth has slipped off the vault


def mound(t, xf, yw, top, H=3.55, back=6.9, front=8.6, W=6.5):
    """grown-over earth heap, open at the front between two retaining walls; xf = plane of the front wall, yw(x) = outside of the retaining walls and top(x) their height.
    Returns its height function and the smooth one without rills and steps"""
    def plain(x, y):
        k = 1 + .09 * noise(x * .45, y * .45, 11)
        a = abs(x + .6) / ((front if x > -.6 else back) * k)
        b = abs(y + .25 * math.sin(x * .5)) / ((W + .35 * math.sin(x * .9 + 1) * (1 if y > 0 else -1)) * k)
        q = (a ** 2.5 + b ** 2.5) ** .4
        s = max(0, min(1.15, (q - .26) / .74))
        z = H * (1 - s * s * (3 - 2 * s)) if s < 1 else -.5 * (s - 1)
        w = smooth(1.2, 3.5, x) * (1 - smooth(3.0, 3.8, abs(y)))
        z += (portal_top(y) + .04 - z) * w               # the earth lies against the front wall up to its coping
        if x > xf - .6 and abs(y) > 3.1:
            z = min(z, top(x) - .05 + .9 * max(0, abs(y) - yw(x)))
        return z
    def h(x, y):
        z = plain(x, y)
        calm = 1 - smooth(1.6, 3.4, x) * (1 - smooth(3.2, 4.4, abs(y)))
        if x > xf - .6:
            calm = min(calm, smooth(.1, 1.2, abs(y) - yw(x)))
        way = smooth(.95, .55, abs(x - STEPX)) * smooth(.3, .9, y)
        sl = max(0, min(1, 4.6 * z / H * (1 - z / H)))
        d = math.hypot(x + .6, y)
        rill = max(0, .5 - abs(noise(math.atan2(y, x + .6) * 7 + .5 * noise(d * .9, 2, 21), d * .25, 12))) / .5
        n = .30 * sl * noise(x * .6, y * .6, 13) + .085 * noise(x * 1.9, y * 1.9, 14) * min(1, z * .8 + .15) - .24 * sl * rill ** 1.6
        n -= .74 * math.exp(-((x - SLUMP[0]) ** 2 / 1.9 + (y - SLUMP[1]) ** 2 / .95) * (1 + .8 * noise(x * 2.1, y * 2.1, 17))) - .22 * math.exp(-((x - SLUMP[0]) ** 2 / 1.4 + (y - SLUMP[1] + 1.9) ** 2 / .7))
        return z + n * calm * (1 - way) - .30 * way * min(1, max(0, z)) - .06
    k = .5
    xs = [xf - (xf + 8.0) * i / 44 for i in range(45)][::-1]
    y0 = yw(xf)
    ys = [y0 + (7.7 - y0) * i / 18 for i in range(19)]
    ys = [-y for y in reversed(ys)] + [-y0 + 2 * y0 * i / 18 for i in range(1, 18)] + ys
    if t.lod:
        xs, ys = xs[::2], ys[::2]
    t.begin()
    def cell(a, b, c, d):
        q = [(x, y, h(x, y)) for x, y in (a, b, c, d)]
        if max(p[2] for p in q) > -.05:
            t.poly(q, EARTH, uv=[tuple(p[i] * k * (1 + .55 * (H - p[2]) / (.1 + math.hypot(p[0], p[1]))) for i in (0, 1)) for p in q], smooth=80)
    for a, b in zip(xs, xs[1:]):
        for c, d in zip(ys, ys[1:]):
            cell((a, c), (b, c), (b, d), (a, d))
    m = 14 if t.lod == 0 else 7
    fx = [xf + (8.8 - xf) * i / m for i in range(m + 1)]
    for s in (1, -1):
        Y = [y for y in ys if y > y0 - .001]
        for a, b in zip(fx, fx[1:]):
            m = lambda x, y: (x, s * (y + (yw(x) - y0) * (7.7 - y) / (7.7 - y0)))      # noqa: E731
            for c, d in zip(Y, Y[1:]):
                q = (m(a, c), m(b, c), m(b, d), m(a, d))
                cell(*(q if s > 0 else q[::-1]))
    t.end()
    for i in range(4):                               # collision in four slices
        x0, x1 = -6.6 + i * (xf + 6.5) / 4, -6.6 + (i + 1) * (xf + 6.5) / 4
        t.solid([(x, y, z) for x in (x0, x1) for y in (-5.4, 5.4) for z in (0, .5)] + [(x, y, h(x, y) - .05) for x in (x0, x1) for y in (-3.5, -1.8, 0, 1.8, 3.5)])
    return h, plain


def overgrown(t, h, plain, xf, yw):
    """what grows and lies on the mound: grass in patches, low shrubs, stones, creepers over the front, the bare vault in the slump"""
    R, n = t.rnd, 0
    for i in range(420):
        r, a = 7.2 * ((i + .5) / 420) ** .5, i * 2.399963
        x, y = -.3 + r * math.cos(a) * 1.05, r * math.sin(a) * .95
        z = h(x, y)
        if z < .02 or abs(x - STEPX) < .85 and y > .2 or x > xf - .3 and abs(y) < yw(x) + .25 or math.hypot(x - SLUMP[0], y - SLUMP[1]) < 1.0 or math.hypot(x + 5.1, y + .6) < .95:
            continue
        g = noise(x * .75, y * .75, 31) + .25 * (z < .5)
        if g > .12 and n < 100:
            n += 1
            grass(t, x + R.uniform(-.2, .2), y + R.uniform(-.2, .2), z, .22 + .35 * min(.8, g), 9 + int(8 * g), LEAF.but(col=(.20, .25, .07)) if g > .42 else DRY, .013, .09 + .12 * g)
        elif g < -.28 and i % 2:
            stone(t, x, y, z, R.uniform(.05, .15), OLDCONC.but(col=(.42, .36, .27)))
    for x, y, q in ((-4.1, 2.6, .62), (1.0, 3.9, .55), (-.4, -4.3, .70), (3.2, -4.3, .5), (-4.6, -2.9, .45)):      # agaves
        z = h(x, y) - .03
        for k in range(15):
            leaf(t, (x, y, z), k * 137 + R.uniform(-12, 12), q * R.uniform(.8, 1.1), .060 * q + .018, LEAF.but(col=(.19, .30, .15)), 78 - 3.6 * k, 32, .5)
    if t.lod < 2:                                    # bare vault with its casting joints, earth slid to its foot
        X, Y = SLUMP
        N = 12
        for i in range(N):                           # one strip for each board of the formwork, every fourth joint with a steel rib
            a, b, o = X - 1.5 + 3.0 * i / N, X - 1.5 + 3.0 * (i + 1) / N, .018 * (i % 2)
            t.grid(lambda u, v: (a + (b - a) * u, Y + 1.15 - 2.3 * v, plain(a + (b - a) * u, Y + 1.15 - 2.3 * v) - .46 + o), 1, 7, OLDCONC.dark(.95 if i % 2 else .75), smooth=20)
            if i % 4 == 2:
                t.tube([(a, Y + 1.15 - 2.3 * v / 6, plain(a, Y + 1.15 - 2.3 * v / 6) - .41) for v in range(7)], .035, RUSTY, 6)
        for i in range(7):
            x, y = X + R.uniform(-1, 1), Y - 1.5 - R.uniform(0, .9)
            stone(t, x, y, h(x, y) + .02, R.uniform(.09, .20), OLDCONC)
    for s, y, L in ((1, 1.75, 1.5), (1, 2.75, 1.0), (-1, 2.15, 1.7), (-1, 2.55, .8), (-1, .9, .55)):      # creepers
        P = [(xf - 1.5, s * (y - .25), h(xf - 1.5, s * (y - .25)) + .02), (xf - .75, s * (y + .1), h(xf - .75, s * (y + .1)) + .04), (xf - .30, s * y, portal_top(y) + .21), (xf + .12, s * y, portal_top(y) + .20), (xf + .17, s * (y + .05), portal_top(y) + .06),
             (xf + .12, s * (y + .12), portal_top(y) - .3), (xf + .06, s * (y + .02), portal_top(y) - .5 * L), (xf + .07, s * (y + .14), portal_top(y) - L)]
        t.tube(P, .010, WOOD.dark(.6), 4, bend=.15)
        for a, b in zip(P, P[1:]):
            m = max(2, round(math.dist(a, b) / .055))
            for i in range(m):
                e = (i + R.random()) / m
                leaf(t, [a[j] + (b[j] - a[j]) * e + .012 * (j == 0) for j in range(3)], R.uniform(-95, 95) if a[0] > xf else R.uniform(0, 360), R.uniform(.10, .18), .062, LEAF.but(col=(.17, .30, .07)), 35, 95, .2, 2)


def vent(t, x, y, z, h=1.0, st=RUST, goose=False):
    """ventilation pipe out of the earth: with a hat, or bent like a walking stick"""
    with t.at(x, y, z, yaw=t.rnd.uniform(-60, 60)):
        t.turn([(.30, -.25), (.30, .10), (.24, .13)], OLDCONC, 16)
        if goose:
            t.tube([(0, 0, .1), (0, 0, h), (.18, 0, h + .24), (.42, 0, h + .16), (.46, 0, h - .08)], .10, st, 14, bend=.16)
            t.turn([(.125, .0), (.125, .05)], IRON, 14) if t.lod else t.tube([(.46, 0, h - .02), (.46, 0, h - .09)], .118, IRON, 14)
        else:
            t.turn([(.13, .1), (.13, h)], st, 16, caps=False)
            t.turn([(.19, h * .5), (.19, h * .5 + .04)], st, 16)
            for a in range(4):
                t.rod((.125 * math.cos(a * 1.57), .125 * math.sin(a * 1.57), h - .1), (.15 * math.cos(a * 1.57), .15 * math.sin(a * 1.57), h + .14), .01, IRON, 4)
            t.turn([(.12, h + .13), (.30, h + .08), (.31, h + .11), (.16, h + .24), (0, h + .29)], st, 18)


def trolley(t, load=True):
    """hand trolley of the bunker railway, 600 mm gauge"""
    for x in (-.38, .38):
        t.rod((x, -.40, .17), (x, .40, .17), .022, IRON, 8)
        for s in t.sides():
            t.turn([(.17, .27), (.165, .33), (.19, .335), (.19, .355), (.05, .36)], RUSTY, 18, axis="y")
    for y in (-.22, .22):
        beam(t, (-.70, y, .30), (.70, y, .30), .07, .10, IRON)
    for i in range(7):
        t.box(-.72 + .206 * i, -.72 + .206 * i + .198, -.45, .45, .35, .39, WOOD, e=.005, solid=False)
    t.tube([(-.70, -.34, .36), (-.86, -.34, 1.02), (-.86, .34, 1.02), (-.70, .34, .36)], .018, IRON, 7, bend=.08)
    if load:
        crate(t, .12, 0, .39, .95, .78, .42, mark="kokos")
        for i in range(9):
            a = i * 2.4
            t.ball((.12 + .30 * math.cos(a) * (i % 3) / 2, .25 * math.sin(a) * (i % 3) / 2, .84 + .05 * (i % 3 == 0)), .105, S("burlap", (.20, .115, .055), wear=0), 9, squash=(1, 1, 1.12))


def track(t, x0, x1, z=.0, gauge=.60, stop=True):
    """narrow railway on sleepers, with a buffer stop"""
    for s in t.sides():
        t.prism([(x0, z + .05), (x1, z + .05), (x1, z + .065), (x0, z + .065)], gauge / 2 - .035, gauge / 2 + .035, RUSTY, e=0)
        t.box(x0, x1, gauge / 2 - .018, gauge / 2 + .018, z + .065, z + .12, IRON, e=.006, solid=False)
    n = round((x1 - x0) / .62)
    for i in range(n):
        x = x0 + (x1 - x0) * (i + .5) / n
        t.box(x - .085, x + .085, -gauge * .9, gauge * .9 + t.rnd.uniform(-.06, .06), z - .08, z + .05, WOOD.dark(.7), e=.012, solid=False)
    if stop:
        for s in t.sides():
            beam(t, (x1 - .05, gauge / 2, z), (x1 - .05, gauge / 2, z + .55), .10, .10, WOOD)
            beam(t, (x1 - .10, gauge / 2, z + .45), (x1 - .65, gauge / 2, z + .10), .07, .07, WOOD)
        beam(t, (x1 - .12, -.48, z + .46), (x1 - .12, .48, z + .46), .09, .20, WOOD)
        t.decal("stripes_rw", (x1 - .168, 0, z + .46), (0, -1, 0), (0, 0, 1), .9, .15)


def retaining(t, pts, th, st=OLDCONC):
    """retaining wall along (x, y, height): thickness to the left of its way, with a coping"""
    def ring(i, grow=0.0, lo=-.2, hi=0.0):
        x, y, z = pts[i]
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
        return [(x - nx * grow, y - ny * grow, lo if lo < 0 else z + lo - .001), (x + nx * (th + grow), y + ny * (th + grow), lo if lo < 0 else z + lo - .001), (x + nx * (th + grow), y + ny * (th + grow), z + hi), (x - nx * grow, y - ny * grow, z + hi)]
    n = len(pts)
    t.loft([ring(i) for i in range(n)], st, smooth=25)
    t.loft([ring(i, .05, .0, .11) for i in range(n)], st.dark(.9), smooth=25)
    for i in range(n - 1):
        t.solid(ring(i, 0, -.2, .1) + ring(i + 1, 0, -.2, .1))


def arch(w, spring, n=12, foot=0.0):
    """half-round opening as a line from its left foot over the top to its right foot"""
    return [(-w, foot), (-w, spring * .5)] + [(-w * math.cos(math.pi * i / n), spring + w * math.sin(math.pi * i / n)) for i in range(n + 1)] + [(w, spring * .5), (w, foot)]


@model(15.5)
def ammo_bunker(t):
    """ammunition bunker: earth mound (14 x 15 m), swept concrete front with a deep round portal, curved wing walls, small trolley railway"""
    XF = 4.4
    yw = lambda x: 3.15 + 1.25 * max(0, (x - XF) / 3.6) ** 1.7      # noqa: E731
    wing = lambda x: .48 + 1.95 * max(0, 1 - max(0, x - XF + .25) / 3.75) ** 1.6      # noqa: E731
    h, plain = mound(t, XF - .1, yw, lambda x: wing(x) if x > XF - .11 else 2.43 + 9 * (XF - .1 - x))
    overgrown(t, h, plain, XF - .1, yw)
    n = 12 if t.lod == 0 else 8
    with face(t, (XF, 0), (XF, 1)):
        I = arch(1.38, 1.30, n)
        def outer(p):                                # the same point on the edge of the front wall
            x, y = p
            k = max(-1, min(1, x / 1.38))
            if y < 1.30:
                return (3.15 * (1 if x > 0 else -1), y * 1.9)
            X = 3.15 * max(-1, min(1, k * 1.25))
            return (X, portal_top(X))
        O = [outer(p) for p in I]
        rows = [[(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, 0) for a, b in zip(I, O)] for k in (0, .3, .65, 1)]
        t.begin()
        for A, B in zip(rows, rows[1:]):
            for j in range(len(A) - 1):
                q = [A[j], A[j + 1], B[j + 1], B[j]]
                t.poly((q if math.dist(q[2], q[3]) > .01 else q[:3])[::-1], OLDCONC)      # kit drops faces with two equal corners
        t.end()
        C = [p for p in O if p[1] >= 2.3]
        t.loft([[(x, y - .03, .10), (x, y + .17, .10), (x, y + .17, -.42), (x, y - .03, -.42)] for x, y in C], OLDCONC.dark(.9), smooth=30)        # coping
        steps = [(0, 0), (0, .30), (.13, .30), (.13, .62), (.26, .62), (.26, 1.0)]
        R = [[(x, y, -d) for x, y in arch(1.38 - e, 1.30, n)] for e, d in steps]
        t.begin()
        for A, B in zip(R, R[1:]):
            for j in range(len(A) - 1):
                t.poly([A[j], A[j + 1], B[j + 1], B[j]], OLDCONC, smooth=30)
        t.end()
        t.poly([(x, y, -.99) for x, y in arch(1.13, 1.30, n)][::-1], VOID)
        for i in (0, 1):                             # double steel door, one with a wheel
            leaf_door(t, -1.10 + 1.11 * i, -.005 + 1.105 * i, .06, 1.98, S("rust", (.16, .18, .085), wear=.2), z=-.90, hinge=i, th=.07)
        t.box(-1.12, 1.12, 1.99, 2.12, -.98, -.76, IRON, e=.012)
        for i in range(5):
            x = -.50 + .25 * i
            t.box(x - .02, x + .02, 2.12, 1.30 + (1.12 ** 2 - x * x) ** .5, -.90, -.86, IRON, e=0)
        with t.at(.30, 1.05, -.80):
            t.turn([(.03, 0), (.03, .09)], STEEL, 10)
            t.tube([(.17 * math.cos(a * .5236), .17 * math.sin(a * .5236), .085) for a in range(12)], .014, RED, 7, closed=True)
            for a in (0, 1.047, 2.094):
                t.rod((-.17 * math.cos(a), -.17 * math.sin(a), .085), (.17 * math.cos(a), .17 * math.sin(a), .085), .010, RED, 5)
        t.box(-.42, -.14, .98, 1.06, -.80, -.77, STEEL, e=.006)          # bolt with padlock
        t.decal("warn_tri", (-.56, 1.40, -.806), (1, 0, 0), (0, 1, 0), .42)
        sign(t, "y_bunker", 0, 3.0, 1.9)
        lamp(t, 1.75, 2.45)
        t.tube([(1.75, 2.45, .02), (1.75, 2.72, .02), (2.6, 2.72, .02), (2.6, .1, .02)], .016, IRON, 5, bend=.05)
    for s in t.sides():                              # wing walls sink to the front in a curve
        P = []
        for i in range(9):
            x = XF - .25 + 3.75 * i / 8
            P.append((x, yw(x) - .30, wing(x)))
        retaining(t, P, .32)
        x, y = XF + 3.55, yw(XF + 3.55) - .14
        with t.at(x, y, 0):
            t.turn([(.30, -.2), (.29, .70), (.24, .80), (.12, .86), (0, .88)], OLDCONC, 18)
            t.turn([(.302, .42), (.300, .60)], YELLOW, 18, caps=False)
    for i in range(3):                               # fire buckets on hooks, one is missing
        if i != 1:
            x = XF + .7 + .45 * i
            bucket(t, x, yw(x) - .47, .95, RED, .13)
        t.rod((XF + .7 + .45 * i, yw(XF + .7 + .45 * i) - .32, 1.30), (XF + .7 + .45 * i, yw(XF + .7 + .45 * i) - .48, 1.32), .010, IRON, 5)
    t.plate(soften([(XF - 1.0, -1.38), (XF + .1, -1.38), (XF + .12, -2.9), (XF + 1.15, -2.95), (XF + 1.35, -1.2), (XF + 1.22, .6), (XF + 1.4, 2.1), (XF + 1.1, 2.95), (XF + .12, 2.9), (XF + .1, 1.38), (XF - 1.0, 1.38)], [0, 0, 0, .3, .3, .5, .5, .3, 0, 0, 0]), .07, CONC.dark(.75), e=.02, z=-.015)
    with t.at(0, 0, .0):
        track(t, XF - .9, XF + 4.1, z=.015)
    with t.at(XF + 2.35, 0, .135):
        trolley(t)
    for x, y, k in ((-1.2, .5, 1), (-3.2, -1.2, 0), (1.6, -1.6, 0)):
        vent(t, x, y, h(x, y) - .05, 1.0 if k else .85, goose=bool(k))
    for i in range(14):                              # steps dug into the earth: a sleeper in front, trodden gravel behind it
        y = 6.35 - .43 * i
        z = plain(STEPX, y - .2) - .13
        g = t.rnd.uniform(-.05, .05)
        t.box(STEPX - .62 + g, STEPX + .62 + g, y - .09, y + .09, z - .32, z + .02, WOOD.dark(.8), e=.015, solid=False)
        t.box(STEPX - .58, STEPX + .58, y - .46, y - .09, z - .45, z - .015, EARTH.but(col=(.72, .70, .66)), e=.03, solid=False)
        for x in (STEPX - .48, STEPX + .48):
            t.rod((x + g, y + .11, z - .32), (x + g, y + .11, z + .05), .022, IRON, 7)
    Q = [(STEPX + .80, y, plain(STEPX + .80, y) - .15) for y in (6.1, 4.3, 2.5, .9)]       # rope on posts beside the steps
    for x, y, z in Q:
        t.rod((x, y, z - .2), (x + .02, y, z + .95), .035, WOOD, 8)
    t.tube([(a[0] + .02, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k + .86 - .5 * k * (1 - k)) for a, b in zip(Q, Q[1:]) for k in (0, .25, .5, .75)] + [(Q[-1][0] + .02, Q[-1][1], Q[-1][2] + .86)], .012, ROPE, 5)
    with t.at(-5.1, -.6, h(-5.1, -.6)):              # emergency exit at the back, lid open
        t.turn([(.62, -.8), (.62, .42), (.56, .48), (.45, .48), (.45, .1)], OLDCONC, 22, caps=False)
        t.turn([(.45, .12), (0, .121)], VOID, 20, caps=False)
        with t.at(.50, 0, .52, pitch=-78):
            t.turn([(.52, 0), (.52, .05), (.44, .10), (0, .13)], S("rust", (.16, .18, .085), wear=.2), 22)
            t.tube([(-.2, -.10, .12), (-.2, -.10, .20), (-.2, .10, .20), (-.2, .10, .12)], .014, IRON, 6)
        for k in range(3):
            t.tube([(-.60, -.2, -.25 + .15 * k), (-.74, -.2, -.25 + .15 * k), (-.74, .2, -.25 + .15 * k), (-.60, .2, -.25 + .15 * k)], .013, RUSTY, 6)
    with t.at(1.9, 1.9, h(1.9, 1.9)):                # lightning rod, whose wire goes down to the front
        t.rod((0, 0, -.2), (0, 0, 2.4), .022, IRON, 7, r2=.008)
    broom(t, (XF + .55, 2.45, .09), (XF + .08, 2.35, 1.50))
    drift(t, XF + 2.9, -3.1, 1.3, .55, .16), drift(t, XF + 1.9, 2.75, 1.1, .4, .12, yaw=20)


# ------------------------------------------------------------ power station
DUSTY = [S("plastic", tuple(1.45 * v for v in c), wear=0) for c in ((.17, .225, .205), (.25, .285, .245), (.12, .165, .165), (.31, .315, .25), (.20, .25, .235), (.08, .115, .12))]


def insulator(t, x, y, z, h=.34, r=.07, st=CHINA):
    with t.at(x, y, z):
        n = 4 if t.lod == 0 else 2
        prof = [(r * .45, 0)]
        for i in range(n):
            q = h * i / n
            prof += [(r * .45, q + h / n * .30), (r, q + h / n * .45), (r * .45, q + h / n * .80)]
        t.turn(prof + [(r * .4, h), (.016, h), (.016, h + .07)], st, 10)


def transformer(t, h=1.45):
    """oil transformer: ribbed tank, cooling fins, expansion drum and three insulators; front to +x"""
    c = GREY.but(col=(.155, .185, .165))
    t.box(-.62, .62, -.42, .42, .16, h, c, e=.03)
    t.box(-.68, .68, -.47, .47, h, h + .06, c, e=.012, solid=False)
    for y in (-.28, .28):
        t.box(-.80, .80, y - .05, y + .05, .04, .16, IRON, e=.01, solid=False)
    for s in t.sides():                              # radiators
        for i in range(9 if t.lod == 0 else 4):
            x = -.52 + 1.04 * i / (8 if t.lod == 0 else 3)
            t.box(x - .016, x + .016, .47, .74, .34, h - .14, c, e=.006, solid=False)
        for z in (.42, h - .22):
            t.rod((-.56, .55, z), (.56, .55, z), .036, c, 8)
            t.rod((0, .40, z), (0, .55, z), .036, c, 8)
    with t.at(-.40, 0, h + .34):
        t.turn([(.0, -.50), (.13, -.49), (.15, -.46), (.15, .46), (.13, .49), (0, .50)], c, 16, axis="y")
        for y in (-.3, .3):
            t.box(-.03, .03, y - .03, y + .03, -.30, -.10, IRON, e=0, solid=False)
        t.ball((.15, .2, 0), .05, LAMP.but(look=0), 8)
    for y in (-.28, 0, .28):
        insulator(t, .22, y, h + .06)
    t.decal("warn_tri", (.625, 0, h * .62), (0, 1, 0), (0, 0, 1), .40)


def sock(t, x, y, z, st):
    """a sock hanging from its leg, flat to y"""
    o = [(-.045, 0), (.045, 0), (.045, -.20), (.05, -.26), (.14, -.28), (.155, -.33), (.12, -.36), (-.01, -.355), (-.05, -.29), (-.045, -.20)]
    with t.on((x, y, z), (1, 0, 0), (0, 0, 1)):
        t.plate(o[::-1], .014, st, e=.005)


def stack(t, x, y, z0, z1, r, st=RUSTY, hat=True):
    """steel chimney of bolted sections with flanges and a sooty top"""
    with t.at(x, y, 0):
        n = max(2, round((z1 - z0) / 2.0))
        for i in range(n):
            a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            g = t.rnd.uniform(.8, 1.2)
            t.turn([(r, a), (r, b)], st.but(col=tuple(c * g * (.45 if i == n - 1 else 1) for c in st.col)), 20, caps=False)
            t.turn([(r, b - .05), (r + .05, b - .045), (r + .05, b - .005), (r, b)], IRON, 20, caps=False)
        if hat:
            for i in range(3):
                a = i * 2.094
                t.rod((r * math.cos(a), r * math.sin(a), z1 - .1), (r * 1.3 * math.cos(a), r * 1.3 * math.sin(a), z1 + .30), .012, IRON, 4)
            t.turn([(0, z1 + .26), (r * 1.55, z1 + .24), (r * 1.6, z1 + .28), (0, z1 + .55)], st.dark(.5), 18)
        else:
            t.turn([(r - .02, z1), (r - .02, z1 - .5)], VOID, 16, caps=False)
            t.turn([(r - .02, z1 - .5), (0, z1 - .49)], VOID, 16, caps=False)


def guy(t, a, b, anchor=True):
    """stay wire with its turnbuckle and a concrete anchor in the ground"""
    t.tube([a, b], .009, IRON, 4)
    d = [a[i] - b[i] for i in range(3)]
    L = math.hypot(*d)
    p, q = [[b[i] + d[i] / L * k for i in range(3)] for k in (.35, .75)]
    t.rod(p, q, .022, STEEL, 6)
    if anchor:
        with t.at(b[0], b[1], 0, yaw=t.rnd.uniform(0, 90)):
            t.box(-.18, .18, -.18, .18, -.1, .14, OLDCONC, e=.03, solid=False)


@model(13)
def power_house(t):
    """power station of red brick (8 x 10 m) with a saw-tooth roof, two steel chimneys with guy wires, louvres and a fenced transformer yard"""
    X, Y, N, LO, HI = 3.8, 4.8, 3, 3.7, 5.35
    T = 2 * Y / N
    def saw(u):
        k = min(int(u / T + 1e-6), N - 1)
        return HI - (HI - LO) * (u / T - k)
    R = [T * k - d for k in range(1, N) for d in (.01, 0)]
    def bay(k):
        return T * k + .48, T * (k + 1) - .48
    a, b = bay(0)
    c, d = bay(2)
    m = T * 1.5
    front = [(a, b, 1.0, 2.9), (c, d, 1.0, 2.9), (m - 1.1, m + 1.1, 0, 2.75)]
    with face(t, (X, -Y), (X, Y)):
        wall(t, 2 * Y, 0, LO, .3, BRICK, front, saw, R)
        louvre(t, *front[0]), louvre(t, *front[1])
        for h in front[:2]:
            t.box(h[0] - .15, h[1] + .15, h[3], h[3] + .20, -.1, .03, CONC, e=.012, solid=False)
            t.box(h[0] - .08, h[1] + .08, h[2] - .09, h[2], -.1, .08, CONC, e=.012, solid=False)
        t.box(m - 1.3, m + 1.3, 2.75, 2.98, -.2, .05, CONC, e=.015, solid=False)
        t.poly([(m - 1.1, 0, -.29), (m + 1.1, 0, -.29), (m + 1.1, 2.75, -.29), (m - 1.1, 2.75, -.29)], VOID)
        leaf_door(t, m - 1.08, m - .01, .03, 2.72, GREENPAINT, z=-.20), leaf_door(t, m + .01, m + 1.08, .03, 2.72, GREENPAINT, z=-.20, hinge=1)
        t.tube([(m + .12, 1.0, -.14), (m + .12, 1.0, -.06), (m + .12, 1.3, -.06), (m + .12, 1.3, -.14)], .012, STEEL, 6, bend=.02)
        sign(t, "b_strom", m, 3.32, 2.3, z=.165)
        t.decal("b_hochspannung", (m - .55, 1.75, -.131), (1, 0, 0), (0, 1, 0), .62)
        lamp(t, m + 1.45, 2.85)
        for k in range(N):                           # round fans under the peaks
            with t.at(T * k + .85, 4.28, 0):
                t.turn([(.36, -.02), (.36, .06), (.30, .06), (.30, -.02)], CONC, 20, caps=False)
                t.turn([(.30, .005), (0, .006)], VOID, 20, caps=False)
                if t.lod == 0:
                    for i in range(5):
                        with t.at(yaw=72 * i):
                            t.panel((.05, -.05, .02), (.28, -.09, .01), (.28, .07, .05), (.05, .04, .035), .004, IRON, e=0)
                    t.turn([(.06, .0), (.06, .07)], IRON, 8)
    with face(t, (X, Y), (-X, Y)):                   # side with the windows
        w = [(.75 + 2.45 * i, 2.05 + 2.45 * i, 1.15, 3.0) for i in range(3)]
        wall(t, 2 * X, 0, LO, .3, BRICK, w)
        for h in w:
            window(t, *h, cols=4, rows=4, st=S("paint", (.10, .13, .10)), w=.04, bar=.022, pane=None)
            panes(t, *h, -.115, 4, 4, DUSTY[2], .06, DUSTY, .05)
            t.box(h[0] - .15, h[1] + .15, h[3], h[3] + .20, -.1, .03, CONC, e=.012, solid=False)
    with face(t, (-X, Y), (-X, -Y)):
        blind = [(.75, 2.25, 1.15, 3.0), (7.35, 8.85, 1.15, 3.0)]
        wall(t, 2 * Y, 0, LO, .3, BRICK, blind, lambda u: saw(2 * Y - u + 1e-5), [2 * Y - r for r in R])
        for i, (a, b, c, d) in enumerate(blind):     # windows walled up in a hurry, one with a fan
            t.poly([(a, c, -.09), (b, c, -.09), (b, d, -.09), (a, d, -.09)], S("block", (.46, .42, .35), wear=0))
            t.box(a - .15, b + .15, d, d + .20, -.1, .03, CONC, e=.012, solid=False)
            t.box(a - .08, b + .08, c - .09, c, -.1, .08, CONC, e=.012, solid=False)
            t.decal("y_run", ((a + b) / 2, c - .55, .006), (0, -1, 0), (1, 0, 0), .9, 1.4)
            if i:
                louvre(t, a + .35, b - .35, 1.9, 2.65, z=-.02, pitch=.11)
            else:
                t.box(a + .1, a + .72, c, c + .02, -.09, .05, WOOD, e=.004, solid=False)
                t.turn([(.05, c + .02), (.055, c + .15), (.045, c + .15), (.04, c + .03), (0, c + .03)], BRASS, 12, axis="y") if t.lod else bucket(t, a + .4, c + .02, -.03, RED, .05)
        for u in (3.7, 6.3):                         # collars of the exhausts, soot above them
            with t.at(u, 1.7, 0):
                t.turn([(.27, -.02), (.27, .03), (.15, .05)], RUSTY, 22)
                for i in range(8):
                    with t.at(.22 * math.cos(i * .785), .22 * math.sin(i * .785), .035):
                        t.turn([(.022, 0), (.018, .015)], STEEL, 6, smooth=0)
            t.decal("y_soot", (u - .05, 2.55, .008 if u < 5 else .127), (0, 1, 0), (-1, 0, 0), 2.0, 1.5)
            t.decal("y_soot", (u - .05, 4.0, .165), (0, 1, 0), (-1, 0, 0), .6, 1.2)
        t.box(.9, 9.0, 3.14, 3.18, .02, .20, IRON, e=.004, solid=False)          # cable tray with its cables and the switch box below
        for i in range(4):
            q = .05 + .042 * i
            t.tube([(1.0 + .4 * i, 3.20, q), (3.0, 3.20 + .01 * (i % 2), q), (4.86 + .1 * i, 3.20, q), (4.86 + .1 * i, 3.05, .24), (4.86 + .1 * i, 2.0, .06), (4.86 + .1 * i, 1.72, .07)], .018, PLASTIC if i != 2 else RED.dark(.6), 6, bend=.12)
            t.tube([(5.16 - .1 * i, 3.215, q), (7.0, 3.20, q), (8.9 - .3 * i, 3.20, q)], .016, PLASTIC, 6)
        for u in (1.2, 2.9, 4.5, 5.7, 7.2, 8.7):
            t.tube([(u, 2.95, .0), (u, 3.13, .19)], .014, IRON, 5)
        t.box(4.70, 5.34, 1.0, 1.72, .0, .20, GREY, e=.02, solid=False)
        t.box(4.73, 5.31, 1.03, 1.69, .20, .215, GREY.dark(.85), e=.006, solid=False)
        t.decal("b_hochspannung", (5.02, 1.5, .219), (1, 0, 0), (0, 1, 0), .5)
        t.rod((5.24, 1.30, .21), (5.24, 1.30, .25), .025, BLACKP, 10), t.box(5.225, 5.255, 1.22, 1.38, .25, .27, RED, e=.004, solid=False)
        t.tube([(5.02, 1.0, .1), (5.02, .55, .1), (5.02, .44, .20), (5.02, -.05, .22)], .03, IRON, 8, bend=.06)
        for q in (-.2, .2):                          # iron ladder to the gutter
            t.rod((9.25 + q, .5, .22), (9.25 + q, 4.1, .22), .018, IRON, 7)
        for i in range(12):
            t.rod((9.05, .7 + .29 * i, .22), (9.45, .7 + .29 * i, .22), .012, IRON, 6, caps=False)
        for v in (.9, 2.3, 3.4):
            for q in (-.2, .2):
                t.rod((9.25 + q, v, .0), (9.25 + q, v, .22), .012, IRON, 5)
        splash(t, 2 * Y, .42, .7)
    with face(t, (-X, -Y), (X, -Y)):
        w = [(.45 + 2.4 * i, 2.35 + 2.4 * i, .9, 2.9) for i in range(3)]
        wall(t, 2 * X, 0, LO, .3, BRICK, w)
        for h in w:
            louvre(t, *h)
            t.box(h[0] - .15, h[1] + .15, h[3], h[3] + .20, -.1, .03, CONC, e=.012, solid=False)
    for k in range(N):                               # glazed side and roof of each tooth
        y0, y1 = -Y + T * k, -Y + T * (k + 1)
        with face(t, (-X, y0), (X, y0)):
            z = -.02
            panes(t, .1, 2 * X - .1, LO + .18, HI - .12, z - .05, 15, 3, DUSTY[0], .05, DUSTY, .05)
            for v0, v1 in ((LO - .02, LO + .18), (HI - .14, HI - .01)):
                t.box(0, 2 * X, v0, v1, z - .10, z + .03, IRON, e=.008, solid=False)
            for i in range(16):
                x = .05 + (2 * X - .1) * i / 15
                r = .035 if i % 5 == 0 else .012
                t.box(x - r, x + r, LO + .18, HI - .14, z - .06, z + (.02 if i % 5 == 0 else -.02), IRON, e=0, solid=False)
            for i in (1, 2):
                v = LO + .18 + (HI - LO - .30) * i / 3
                t.box(.1, 2 * X - .1, v - .012, v + .012, z - .045, z - .015, IRON, e=0, solid=False)
            for i in range(5):
                t.decal("y_run", (.9 + 1.45 * i, LO + .75, z + .024), (0, 1, 0), (-1, 0, 0), 1.1, 1.5)
        L = math.hypot(T, HI - LO)
        with t.on((X + .22, y1 + .02, LO + .02), (-1, 0, 0), (0, -T, HI - LO)):
            corr(t, 2 * X + .44, L + .16, CORR, rows=2, odd=S("corr", (.34, .15, .08), wear=0), back=False)
            for x in (-.03, 2 * X + .44):
                t.box(x, x + .03, -.05, L + .1, -.12, .05, IRON, e=.005, solid=False)
        t.solid([(x, y, z) for x in (-X, X) for y, z in ((y0, LO), (y1, LO), (y0, HI))])
        t.tube([(-X - .25, y1 + .10, LO + .02), (X + .25, y1 + .10, LO)], .075, IRON, 8) if k == N - 1 else t.box(-X - .2, X + .25, y1 - .02, y1 + .16, LO - .02, LO + .06, IRON, e=.01, solid=False)
    for a, b, q in (((X, -Y), (X, Y), [(m - 1.3, m + 1.3)]), ((X, Y), (-X, Y), []), ((-X, -Y), (X, -Y), [])):
        with face(t, a, b):
            splash(t, math.dist(a, b), .42, .6, q)
            for i in range(3):                       # dirt below the ring beam
                t.decal("y_run", (T * i + 1.5 if a[0] == b[0] else 1.4 + 2.42 * i, LO - .52, .032), (0, -1, 0), (1, 0, 0), .45, 2.0)
    for u in (T, 2 * T):
        with face(t, (X, -Y), (X, Y)):
            t.box(u - .12, u + .12, LO - .30, LO - .02, .12, .34, IRON, e=.02, solid=False)          # hopper of the valley gutter
            t.tube([(u, LO - .25, .20), (u, .12, .20), (u, .10, .40)], .045, IRON, 8, bend=.08)
    for a, b in (((X, -Y), (X, Y)), ((X, Y), (-X, Y)), ((-X, Y), (-X, -Y)), ((-X, -Y), (X, -Y))):           # pilasters, plinth, ring beam
        L = math.dist(a, b)
        with face(t, a, b):
            for u in (L / 3, L * 2 / 3):
                t.box(u - .2, u + .2, .40, LO - .27, -.05, .12, BRICK, e=.01, solid=False)
            t.box(-.12, .26, .40, LO - .27, -.26, .12, BRICK, e=.01, solid=False)
            k = .16 if a[1] != b[1] else -.06         # two sides run over the corners, the others end at them
            for u0, u1 in (((-k, m - 1.1), (m + 1.1, L + k)) if a == (X, -Y) else ((-k, L + k),)):
                t.box(u0, u1, -.1, .42, -.06, .16, CONC, e=.02, solid=False)
            t.box(-k, L + k, LO - .28, LO - .03, -.06, .16, CONC, e=.02, solid=False)
    # exhausts of the two diesel engines: through the back wall, silencer, chimney
    for y, top in ((-1.5, 10.2), (1.1, 9.0)):
        x = -X - .95
        t.tube([(-X + .1, y, 1.7), (x, y, 1.7), (x, y, 2.3)], .14, RUSTY, 12, bend=.25)
        t.box(x - .42, x + .42, y - .42, y + .42, -.1, .35, CONC, e=.03)
        for i in range(4):
            a = math.radians(45 + 90 * i)
            t.rod((x + .36 * math.cos(a), y + .36 * math.sin(a), .3), (x + .30 * math.cos(a), y + .30 * math.sin(a), 2.4), .03, IRON, 6)
        with t.at(x, y, 0):
            t.turn([(.15, 2.12), (.36, 2.3), (.36, 4.1), (.20, 4.35)], RUSTY, 20)
            for z in (2.5, 3.9):
                t.turn([(.38, z - .04), (.38, z + .04)], IRON, 20)
        stack(t, x, y, 4.3, top, .19)
        with t.at(x, y, top - 1.6):
            t.turn([(.19, -.03), (.25, -.03), (.25, .03), (.19, .03)], IRON, 16, caps=False)
        s = 1 if y > 0 else -1
        guy(t, (x, y + s * .24, top - 1.6), (x - .6, y + s * 4.6, .1)), guy(t, (x - .24, y, top - 1.6), (x - 3.0, y + s * .5, .1))
        guy(t, (x + .24, y + s * .1, top - 1.6), (X - .3, -Y + T * (2 if y > 0 else 1) + .05, HI), False)
    for y, top in ((-1.5, 3.2),):
        t.tube([(-X - .95, -1.5, top), (-X - .95, 1.1, top)], .03, IRON, 6)
    yard(t, -Y)
    with t.at(-.6, Y + 1.15, 0):                     # day tank for diesel on saddles
        for x in (-.75, .75):
            t.box(x - .10, x + .10, -.42, .42, -.1, .62, OLDCONC, e=.02, solid=False)
        with t.at(0, 0, 1.0):
            t.turn([(0, -1.16), (.35, -1.13), (.50, -1.04), (.52, -.98), (.52, .98), (.50, 1.04), (.35, 1.13), (0, 1.16)], OLIVE, 24, axis="x")
            t.turn([(.09, .50), (.09, .60), (0, .61)], IRON, 10)
            t.decal("diesel", (0, .525, .05), (-1, 0, 0), (0, 0, 1), 1.1, bend=True)
        t.tube([(.95, -.2, .55), (.95, -.2, .30), (.95, -1.1, .30)], .022, BRASS, 6, bend=.05)
        t.tube([(-.4, 0, 1.5), (-.4, 0, 1.75), (-.4, -.75, 1.75), (-.4, -1.2, 1.75)], .025, IRON, 6, bend=.08)
        t.decal("grime", (.95, .15, .012), (1, 0, 0), (0, 1, 0), 1.2, .9)
        bucket(t, .95, -.18, 0)
    for i in range(7):                               # covers of the cable duct, one pushed aside
        x, y = X + .48 + (i == 3) * .28, -4.2 + .78 * i * .9
        with t.at(x, y, 0, yaw=t.rnd.uniform(-1.5, 1.5) + (i == 3) * 17):
            t.box(-.24, .24, -.335, .335, -.02, .055 + (i == 3) * .045, OLDCONC, e=.015, solid=False)
    t.box(X + .27, X + .69, -2.55, -1.60, -.02, .012, VOID, e=0, skip="b", solid=False)
    for k in range(3):
        t.tube([(X + .38 + .10 * k, -2.5, .03), (X + .36 + .10 * k, -2.1, .04), (X + .40 + .10 * k, -1.65, .03)], .024, PLASTIC, 6)
    broom(t, (X + .42, 2.35, .0), (X + .05, 2.28, 1.45))


def yard(t, yw):
    """two transformers behind a fence, with a line of socks"""
    Y0, X0, X1 = yw - 3.0, -3.1, 3.2
    with t.at(0, (Y0 + yw) / 2 - .05, 0):
        for a, b, c, d in ((X0 - .1, X1 + .1, -1.5, -1.36), (X0 - .1, X0 + .04, -1.36, 1.4), (X1 - .04, X1 + .1, -1.36, 1.4)):
            t.box(a, b, c, d, -.1, .11, CONC, e=.02, solid=False)
        t.poly([(X0, -1.4, .05), (X1, -1.4, .05), (X1, 1.5, .05), (X0, 1.5, .05)], EARTH.but(col=(.6, .6, .6), scale=.6))
        for x in (-1.55, 1.45):
            t.box(x - .8, x + .8, -.72, .62, .0, .14, CONC, e=.02, solid=False)
            with t.at(x, -.05, .10, yaw=-90):
                transformer(t)
    for x in (-1.55, 1.45):                          # wires into the wall
        for k in (-.28, 0, .28):
            with t.on((x + k, yw, 3.22), (1, 0, 0), (0, 0, 1)):
                insulator(t, 0, 0, 0, .30, .065)
            t.tube([(x + k, yw - .36, 3.22), (x + k, yw - .9, 2.55), (x + k, yw - 1.77, 2.02)], .009, IRON, 4, bend=.5)
    P = [(X0, yw - .05), (X0, Y0), (X1, Y0), (X1, yw - .05)]
    for a, b in zip(P, P[1:]):
        L = math.dist(a, b)
        n = round(L / 1.6)
        for i in range(n + 1):
            x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
            t.box(x - .03, x + .03, y - .03, y + .03, 0, 1.75, IRON, e=.006, solid=False)
        for z in (.28, 1.62):
            beam(t, (*a, z), (*b, z), .035, .045, IRON, e=0)
        m = round(L / .125)
        for i in range(m if t.lod == 0 else m // 3):
            k = (i + .5) / (m if t.lod == 0 else m // 3)
            x, y = a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
            t.rod((x, y, .20), (x, y, 1.72), .008, IRON, 4, caps=False)
        t.solid([(p[0] + d, p[1] + d, z) for p in (a, b) for d in (-.04, .04) for z in (0, 1.75)])
    with face(t, (X0, Y0), (X1, Y0)):
        sign(t, "b_hochspannung", 1.55, 1.18, 1.0, z=.02), sign(t, "y_socken", 4.7, 1.20, 1.25, z=.02)
    line = lambda k: (X1, Y0 + .1 + 2.8 * k, 1.95 - .18 * math.sin(math.pi * k) + .25 * k)      # noqa: E731
    t.rod((X1, Y0, 1.7), (X1, Y0, 2.0), .02, IRON, 6)
    t.tube([line(i / 8) for i in range(9)], .006, ROPE, 4)
    for i, c in enumerate(((.5, .07, .04), (.5, .07, .04), (.60, .56, .44), (.07, .17, .32), (.60, .34, .035), (.60, .56, .44))):
        p = line(.12 + .13 * i)
        with t.at(p[0], p[1], p[2], yaw=90):
            sock(t, 0, 0, .01, S("canvas", c, wear=0))


# ------------------------------------------------------------ loading hall
def roller(t, u0, u1, v0, v1, opened, st, number=None):
    """rolling door: ribbed curtain in two guides, its roll in a round hood above"""
    lo = v0 + opened
    n = max(2, round((v1 - lo) / .11))
    n = n if t.lod == 0 else 1
    m = 7 if t.lod == 0 else 1
    U = [u0 + (u1 - u0) * i / m for i in range(m + 1)]
    dents = [(t.rnd.uniform(u0 + .4, u1 - .4), lo + t.rnd.uniform(.3, 1.4), t.rnd.uniform(.35, .7), t.rnd.uniform(.2, .4), t.rnd.uniform(.03, .06)) for _ in range(3)]
    push = lambda x, y: sum(d * math.exp(-((x - cx) / a) ** 2 - ((y - cy) / b) ** 2) for cx, cy, a, b, d in dents) * (t.lod == 0)      # noqa: E731
    t.begin()
    for i in range(n):
        a, h = lo + (v1 - lo) * i / n, (v1 - lo) / n
        g = t.rnd.uniform(.72, 1.18) * (.78 if i < 2 else 1)
        c = st.but(col=tuple(v * g for v in st.col)) if t.rnd.random() > .10 or t.lod else S("rust", tuple(v * .8 for v in st.col), wear=0) if i % 2 else S("paint", (.26, .25, .22))      # new or rusty slats
        for (p, q), (r, s) in zip(((0, -.012), (.10, .016), (.78, .030)), ((.10, .016), (.78, .030), (1, -.012))):
            for x0, x1 in zip(U, U[1:]):
                f = [(x, a + h * k, e - .10 - push(x, a + h * k)) for x, k, e in ((x0, p, q), (x1, p, q), (x1, r, s), (x0, r, s))]
                t.poly(f, c, smooth=30)
            if t.lod == 0 and opened > 1:
                t.poly([(u0, a + h * p, q - .11), (u1, a + h * p, q - .11), (u1, a + h * r, s - .11), (u0, a + h * r, s - .11)][::-1], st.dark(.7), smooth=60)
    t.end()
    t.box(u0, u1, lo - .06, lo + .03, -.13, -.055, IRON, e=.01, solid=False)
    for x, k in ((u0, 1), (u1, -1)):                 # guide rails with their bolts, foot guards
        t.box(x - .07, x + .07, v0, v1, -.16, -.03, IRON, e=.01, solid=False)
        t.box(min(x - .07 * k, x + .03 * k), max(x - .07 * k, x + .03 * k), v0, v1, -.03, .045, IRON, e=.01, solid=False)
        t.box(x - .09, x + .09, v0, v0 + .7, .045, .075, YELLOW.but(wear=.9), e=.01, solid=False)
        with t.at(0, 0, .045):
            t.bolts([(x - .02 * k, v0 + .95 + .5 * i) for i in range(5)], .016)
    for x in (u0 + .25, u1 - .25):                   # slide bolts
        t.box(x - .16, x + .16, lo + .10, lo + .16, -.075, -.045, STEEL, e=.005, solid=False)
    c = v1 + .24
    t.loft([[(x, c + .30 * math.sin(math.radians(a)), -.02 + .30 * math.cos(math.radians(a))) for a in range(-90, 91, 30)] + [(x, c + .30, -.05), (x, c - .30, -.05)] for x in (u0 - .12, u1 + .12)], IRON.but(col=(.17, .18, .17)), smooth=50)
    for x in ((u0 * .7 + u1 * .3), (u0 * .3 + u1 * .7)):
        t.tube([(x - .07, lo + .05, -.08), (x - .07, lo + .05, -.02), (x + .07, lo + .05, -.02), (x + .07, lo + .05, -.08)], .009, STEEL, 5)
    if number:
        t.decal(number, ((u0 + u1) / 2, min(v1 - .62, lo + 1.7), -.066), (1, 0, 0), (0, 1, 0), 1.15)
        t.decal("y_run", ((u0 + u1) / 2, lo + .5, -.064), (0, 1, 0), (-1, 0, 0), .9, u1 - u0 - .4)
    if opened < .4:
        t.solid([(x, y, z) for x in (u0, u1) for y in (v0, v1) for z in (-.14, -.05)])


HALLW = S("corr", (.235, .285, .285), wear=0)


@model(21)
def loading_hall(t):
    """loading hall (12 x 17 m, ramp 5 m more) with bow roof, raised dock at +x, three rolling doors (one half open), canopy and ramp"""
    X0, X1, XD, Y0, Y1, F, E, RISE = -5.6, 4.4, 6.4, -9.0, 7.6, 1.12, 5.1, 2.3
    LY, LX, xm = Y1 - Y0, X1 - X0, (X0 + X1) / 2
    def top(x):                                      # height of the roof over x
        k = abs(x - xm) / (LX / 2)
        return E + RISE * (1 - k * k)
    doors = [(1.5 + 5.2 * i, 4.9 + 5.2 * i, F, F + 3.2) for i in range(3)]
    DOOR = S("paint", (.42, .155, .05))
    with face(t, (X1, Y0), (X1, Y1)):
        wall(t, LY, 0, F, .3, CONC)
        u = 0
        for h in doors + [(LY, LY, 0, 0)]:
            with t.at(u, F, 0):
                corr(t, h[0] - u, E - F, HALLW, odd=RUSTCORR, segs=3, back=False)
            t.solid([(x, y, z) for x in (u, h[0]) for y in (F, E) for z in (-.1, .05)])
            if h[1] > h[0]:
                with t.at(h[0], h[3], 0):
                    corr(t, h[1] - h[0], E - h[3], HALLW, segs=3, back=False)
            u = h[1]
        for i, h in enumerate(doors):
            roller(t, *h, (.0, 1.9, .55)[i], DOOR, ("n1", "n2", "n3")[i])
            t.box(h[0] - .16, h[0] - .07, F, h[3] + .05, -.05, .06, IRON, e=.01, solid=False), t.box(h[1] + .07, h[1] + .16, F, h[3] + .05, -.05, .06, IRON, e=.01, solid=False)
    with face(t, (X0, Y1), (X0, Y0)):                # back
        wall(t, LY, 0, F, .3, CONC)
        with t.at(0, F, 0):
            corr(t, LY, E - F, HALLW, odd=RUSTCORR, rim=False, segs=3)
        for i in range(4):
            x = 1.3 + 3.9 * i
            panes(t, x, x + 2.4, 3.6, 4.5, .03, 5, 1, odd=.1)
            for a, b, c, d in ((x - .06, x + 2.46, 3.54, 3.62), (x - .06, x + 2.46, 4.48, 4.56), (x - .06, x + .02, 3.62, 4.48), (x + 2.38, x + 2.46, 3.62, 4.48)):
                t.box(a, b, c, d, -.02, .07, IRON, e=.008, solid=False)
            for k in range(1, 5):
                t.box(x + .48 * k - .015, x + .48 * k + .015, 3.62, 4.48, .025, .055, IRON, e=0, solid=False)
        t.solid([(x, y, z) for x in (0, LY) for y in (F, E) for z in (-.1, .05)])
    for a, b, f in (((X1, Y1), (X0, Y1), lambda u: top(X1 - u)), ((X0, Y0), (X1, Y0), lambda u: top(X0 + u))):
        with face(t, a, b):
            wall(t, LX, 0, F, .3, CONC)
            with t.at(0, F, 0):
                corr(t, LX, 0, HALLW, odd=RUSTCORR, back=False, rim=False, segs=3, top=lambda u: f(max(0, min(LX, u))) - F - .03)
            t.solid([(x, y, z) for x in (0, LX) for y in (F, E) for z in (-.1, .05)])
            louvre(t, LX / 2 - .9, LX / 2 + .9, 5.25, 6.35, z=.10)
            t.decal("emblem", (LX / 2, 3.35, .045), (1, 0, 0), (0, 1, 0), 2.0)
    for x, s, U in ((X0, -1, [LY * i / 4 for i in range(5)]), (X1, 1, (0, 5.8, 11, LY))):          # steel posts
        for y in [Y0 + u for u in U]:
            t.box(min(x, x + s * .16), max(x, x + s * .16), y - .09, y + .09, F if s > 0 else 0, E - .16, IRON, e=.012, solid=False)
    n = 8
    P = [(X0 - .45 + (LX + .9) * i / n) for i in range(n + 1)]
    Z = lambda x: top(x) if X0 <= x <= X1 else E - (.45 * RISE * 4 / LX)      # noqa: E731
    for a, b in zip(P, P[1:]):
        za, zb = Z(a), Z(b)
        with t.on((a, Y1 + .35, za + .05), (0, -1, 0), (b - a, 0, zb - za)):
            corr(t, LY + .7, math.hypot(b - a, zb - za) + .06, CORR, segs=2, odd=S("corr", (.34, .16, .09), wear=0), loose=.008, back=a < X0 or b > X1, rim=a < X0 or b > X1)
        for y in (Y0 - .36, Y1 + .33):
            beam(t, (a, y, za - .02), (b, y, zb - .02), .03, .20, IRON)
        t.solid([(x, y, z) for x, z in ((a, za), (b, zb)) for y in (Y0, Y1) for z in (z, z + .1)])
    for i in range(3):                               # turning ventilators on the ridge
        with t.at(xm, Y0 + LY * (i + .5) / 3, top(xm) + .02):
            t.turn([(.30, -.1), (.26, .28)], IRON, 14, caps=False)
            t.turn([(.27, .28), (.40, .42), (.42, .55), (.34, .72), (.14, .82), (0, .84)], CORR, 18, smooth=0)
    # dock: wall with niches, steel edge, buffers, levelling plates
    with face(t, (XD, Y0), (XD, Y1)):
        nn = [(1.9 + 5.2 * i + 2.95, 1.9 + 5.2 * i + 4.7, .0, .72) for i in range(-1, 3)]
        nn = [(max(.3, a), min(LY - .3, b), c, d) for a, b, c, d in nn if min(LY - .3, b) - max(.3, a) > .6]
        wall(t, LY, -.1, F - .16, .5, OLDCONC, nn, solid=False)
        for a, b, c, d in nn:
            t.poly([(a, -.1, -.5), (b, -.1, -.5), (b, d, -.5), (a, d, -.5)], VOID)
        t.box(-.04, LY + .04, F - .16, F, -2.0, .07, CONC, e=.02)
        t.box(-.05, LY + .05, F - .10, F + .008, .0, .08, YELLOW.but(wear=.9), e=.01, solid=False)
        for h in doors:
            c = (h[0] + h[1]) / 2
            t.panel((c - 1.1, F + .004, -.02), (c + 1.1, F + .004, -.02), (c + 1.1, F + .05, -1.95), (c - 1.1, F + .05, -1.95), .03, TREAD, e=.006)
            for x in (c - 1.35, c + 1.35):
                t.box(x - .13, x + .13, .42, F - .14, .0, .20, RUBBER, e=.035, solid=False)
                with t.at(0, 0, .20):
                    t.bolts([(x, .55), (x, .85)], .022)
            for x, k in ((c - 1.45, -1), (c + 1.45, 1)):       # wheel guides for reversing lorries: thick pipes bolted to concrete feet
                with t.at(x, 0, 0):
                    t.tube([(0, .12, .50), (0, .32, .50), (0, .32, 2.6), (.55 * k, .32, 3.7), (.55 * k, .12, 3.7)], .085, YELLOW.but(wear=.9), 8, bend=.16)
                    for z in (.9, 1.45, 2.0):
                        t.rod((0, .32, z), (0, .32, z + .24), .088, BLACKP.but(wear=.9), 12, caps=False)
                    for q, z in ((0, .50), (0, 2.35), (.55 * k, 3.7)):
                        t.box(q - .24, q + .24, -.1, .13, z - .24, z + .24, OLDCONC, e=.02, skip="y-", solid=False)
                        with t.on((q, .13, z), (1, 0, 0), (0, 0, -1)):
                            t.turn([(.17, 0), (.17, .022), (.09, .03)], IRON, 12)
                            t.bolts([(.13 * math.cos(.785 + 1.571 * i), .13 * math.sin(.785 + 1.571 * i)) for i in range(4)], .018, n=4, h=.045)
                    t.rod((0, .1, 2.35), (0, .30, 2.35), .06, IRON, 10)
                    t.solid([(q, y, z) for q in (-.1, .1) for y in (0, .42) for z in (.4, 2.7)])
            t.decal("grime", (c + .45 * math.sin(c), .036, 1.5 + .2 * math.cos(c * 2)), (.4, 0, 1), (1, 0, -.4), .8 + .1 * c % .5, .55)
    for i in range(6):                               # worn slabs where the lorries stand
        y, l = Y0 + LY * i / 6, 4.3 + .5 * noise(i * 2.3, 0, 41)
        o = [(XD - .1, y + .02), (XD + l, y + .02), (XD + l + .25 * noise(i, 3, 42), y + 1.0), (XD + l - .2, y + 2.0), (XD + l + .1, y + LY / 6 - .02), (XD - .1, y + LY / 6 - .02)]
        t.plate(soften(o, [0, .15, .4, .4, .15, 0]), .045 + .006 * (i % 2), CONC.dark(.62 + .05 * (i % 3)), e=.012, z=-.02)
    t.solid([(x, y, z) for x in (X0, XD) for y in (Y0, Y1) for z in (0, F)])
    t.poly([(X0, Y0, F + .002), (X1, Y0, F + .002), (X1, Y1, F + .002), (X0, Y1, F + .002)], CONC.dark(.8))
    with face(t, (XD, Y1), (X1, Y1)):
        wall(t, XD - X1, -.1, F - .16, .3, OLDCONC, solid=False)
    with face(t, (X1, Y0), (XD, Y0)):
        wall(t, XD - X1, -.1, F - .16, .3, OLDCONC, solid=False)
    with t.at(0, Y1, 0, yaw=90):                     # ramp at the end, with a kerb
        L = 4.6
        with t.at(0, -XD, 0):
            t.prism([(0, -.1), (L + .2, -.1), (L + .2, .0), (0, F - .004)], .0, 2.0, CONC.dark(.9), e=.0)
            t.solid([(x, y, z) for y in (0, 2) for x, z in ((0, 0), (L, 0), (0, F))])
            for y in (-.02, 1.86):
                t.prism([(0, -.1), (L, -.1), (L, .10), (0, F + .14)], y, y + .16, OLDCONC, e=.02)
            for i in range(9):                       # grooves for wet tyres
                x = .35 + .46 * i
                t.panel((x, .16, F * (1 - x / (L + .2)) + .012), (x, 1.86, F * (1 - x / (L + .2)) + .012), (x - .06, 1.86, F * (1 - (x - .06) / (L + .2)) + .012), (x - .06, .16, F * (1 - (x - .06) / (L + .2)) + .012), .02, OLDCONC, e=0)
    with t.at(0, Y0, 0):                             # steps at the other end
        with t.at(XD - 1.35, 0, 0, yaw=-90):
            stairs(t, 1.25, 0, 0, F, 1.25, OLDCONC.dark(.85), rails=(True, True))
    rail(t, [(XD - 1.45, Y0 + .05, F), (X1 + .1, Y0 + .05, F)], .95)
    # canopy on brackets
    CX = XD + .35
    with t.on((CX, Y0 + .2, 4.66), (0, 1, 0), (-1, 0, .14)):
        corr(t, LY - .4, 2.45, CORRG, odd=S("corr", (.34, .16, .09), wear=0), segs=3)
    for i in range(7):
        y = Y0 + .5 + (LY - 1.0) * i / 6
        beam(t, (X1, y, 4.88), (CX - .05, y, 4.58), .06, .10, IRON), beam(t, (X1 + .02, y, 3.95), (X1 + 1.35, y, 4.62), .05, .05, IRON)
    for x in (X1 + .8, CX - .1):
        z = 4.88 - .30 * (x - X1) / (CX - .05 - X1) + .075
        t.box(x - .03, x + .03, Y0 + .3, Y1 - .3, z - .03, z + .03, IRON, e=0, solid=False)
    t.tube([(CX + .05, Y0 + .1, 4.58), (CX + .05, Y1 - .1, 4.60)], .07, IRON, 8)
    for x, y in ((X1 + 1.0, -3.2), (X1 + 1.0, 2.0)):
        with t.at(x, y, 4.45):
            t.rod((0, 0, 0), (0, 0, .25), .01, IRON, 5)
            t.turn([(.02, .02), (.06, 0), (.08, -.06), (.20, -.13), (.195, -.135), (.06, -.07)], GREENPAINT, 16, caps=False)
            t.ball((0, 0, -.10), .05, LAMP, 8)
    hall_goods(t, X1, F, Y0)
    drift(t, X0 - .2, 4.6, .7, 2.2, .25), drift(t, X0 - .1, -4.5, .5, 1.8, .18), drift(t, XD + .2, Y0 + .6, .5, 1.0, .12)


RUSTCORR = S("corr", (.30, .15, .085), wear=0)


def hall_goods(t, X1, F, Y0):
    """what stands behind the half open door and on the dock"""
    y = Y0 + 1.5 + 5.2
    for dx, dy, z, a, b, c, yaw, m in ((-1.5, .6, 0, 1.1, 1.0, .85, 3, "enten"), (-1.55, .65, .86, .9, .85, .6, -6, "zerbrechlich"), (-1.6, 1.95, 0, 1.1, 1.1, 1.05, -4, "socken"), (-2.9, 1.2, 0, 1.2, 1.9, 1.5, 0, "kokos"),
                                                      (-1.7, 3.05, 0, 1.0, .8, .7, 8, "feldpost"), (-3.1, 2.9, 0, 1.3, 1.1, 1.2, 0, None), (-3.0, -.2, 0, 1.2, 1.2, 1.9, 0, None), (-1.9, -4.2, 0, 1.3, 1.6, 1.3, 0, "kartoffeln")):
        crate(t, X1 + dx + .5, y + dy, F + z, a, b, c, yaw, mark=m)
    crate(t, X1 + .55, 1.1, F, .85, 1.05, .72, 7, mark="enten")
    with t.at(X1 + 1.1, -4.35, F, yaw=-65):          # sack truck
        for s in t.sides():
            t.tube([(-.06, .17, .12), (-.30, .17, 1.18), (-.45, .17, 1.28)], .016, RED, 7, bend=.08)
            with t.at(-.10, 0, .13):
                t.turn([(.07, .20), (.12, .20), (.13, .215), (.13, .25), (.12, .265), (.07, .265), (0, .25)], RUBBER, 16, axis="y")
        for z in (.35, .65, .95):
            t.rod((-.06 - (z - .12) * .226, -.17, z), (-.06 - (z - .12) * .226, .17, z), .012, RED, 6)
        t.box(-.06, .22, -.22, .22, .008, .02, IRON, e=.003, solid=False)
    with t.at(X1 + .42, 6.3, F, yaw=8):              # where the foreman sits: chair, mug on a crate
        crate(t, .15, .62, 0, .42, .42, .46)
        for x in (-.18, .18):
            for y in (-.18, .18):
                t.rod((x, y, 0), (x, y, .42 if x > 0 else .88), .014, IRON, 6)
        t.box(-.21, .21, -.21, .21, .42, .45, WOOD, e=.008, solid=False)
        t.box(-.20, -.17, -.20, .20, .62, .84, WOOD, e=.008, solid=False)
    with face(t, (X1, 0), (X1, 1)):
        sign(t, "y_hupen", 1.18 - 5.2, 2.9, .95, z=.03)
        sign(t, "y_rampe", 6.55, 3.3, 1.5, z=.03)


# ------------------------------------------------------------ fire station
def spoked(t, x, y, z, r, st=REDWOOD, w=.05, n=12):
    """wooden cart wheel with iron tyre, axle along y"""
    st = st.but(sl="paint")
    with t.at(x, y, z):
        t.turn([(r - .012, -w / 2), (r, -w / 2), (r, w / 2), (r - .012, w / 2)], IRON, 26, axis="y", caps=False)
        t.turn([(r - .07, -w / 2), (r - .012, -w / 2), (r - .012, w / 2), (r - .07, w / 2), (r - .07, -w / 2)], st, 26, axis="y", caps=False, smooth=30)
        t.turn([(.03, -.09), (.06, -.06), (.07, 0), (.06, .06), (.03, .09)], st, 12, axis="y")
        for i in range(n if t.lod == 0 else 6):
            a = 2 * math.pi * i / (n if t.lod == 0 else 6)
            t.rod((.05 * math.cos(a), 0, .05 * math.sin(a)), ((r - .06) * math.cos(a), 0, (r - .06) * math.sin(a)), .017, st, 6, caps=False)


def handpump(t):
    """old hand pump for eight strong people: tub on four wheels, two-armed lever, brass dome, hose reel; drawbar to +x"""
    c = S("paint", (.40, .035, .022))
    for x, r in ((-.72, .52), (.78, .40)):
        t.rod((x, -.66, r), (x, .66, r), .03, IRON, 8)
        for s in t.sides():
            spoked(t, x, .62, r, r)
            t.tube([(x - .32, .44, r + .20), (x, .44, r + .07), (x + .32, .44, r + .20)], .018, IRON, 5, bend=.3)
    for s in t.sides():
        beam(t, (-1.15, .40, .72), (1.10, .40, .72), .07, .10, c)
        t.decal("emblem", (.0, .437, 1.02), (-1, 0, 0), (0, 0, 1), .34)
    t.box(-.85, .75, -.43, .43, .77, 1.28, c, e=.03)
    t.box(-.88, .78, -.46, .46, 1.26, 1.32, BRASS, e=.012, solid=False)
    t.turn([(.16, 1.30), (.17, 1.36), (.19, 1.40), (.20, 1.62), (.17, 1.78), (.10, 1.87), (.03, 1.90), (.04, 1.95), (0, 1.98)], BRASS, 20)
    for s in (-1, 1):
        beam(t, (s * .36, -.22, 1.30), (0, -.22, 1.72), .05, .06, IRON), beam(t, (s * .36, .22, 1.30), (0, .22, 1.72), .05, .06, IRON)
    with t.at(0, 0, 1.72, pitch=9):
        for s in t.sides():
            beam(t, (-1.45, .24, .0), (1.45, .24, .0), .035, .08, IRON)
        for x in (-1.42, 1.42):
            t.rod((x, -.85, .0), (x, .85, .0), .028, WOOD, 8)
    with t.at(-1.05, 0, 1.02):                       # reel
        t.turn([(.10, -.28), (.10, .28)], WOOD, 12, axis="y")
        for i in (1, 2):
            t.tube([((.13 + .05 * i) * math.cos(a), -.24 + .48 * (k % 9) / 9, (.13 + .05 * i) * math.sin(a)) for k, a in enumerate([j * .698 for j in range(28)])], .028, CANVAS, 6) if t.lod == 0 else t.turn([(.27, -.26), (.27, .26)], CANVAS, 10, axis="y")
        for y in (-.30, .30):
            t.turn([(.27, y - .012), (.27, y + .012)], c, 18, axis="y")
    t.tube([(1.05, 0, .70), (1.45, 0, .55), (2.45, 0, .12)], .035, WOOD, 8)
    t.rod((2.38, -.30, .15), (2.38, .30, .15), .022, WOOD, 7)


def hose_coil(t, x, y, r=.42):
    """hose being rolled up on the ground, its end still lying about"""
    n = 46 if t.lod == 0 else 24
    P = [((.06 + (r - .06) * i / n) * math.cos(i * 24 / n), (.06 + (r - .06) * i / n) * math.sin(i * 24 / n), .045) for i in range(n + 1)]
    a = P[-1]
    with t.at(x, y, 0):
        t.tube(P + [(a[0] + .5, a[1] + .35, .04), (a[0] + 1.1, a[1] + .1, .04), (a[0] + 1.9, a[1] + .45, .04)], .036, CANVAS, 6)
        t.turn([(.05, .0), (.045, .10), (.028, .22)], BRASS, 10) if t.lod else t.rod((a[0] + 1.88, a[1] + .44, .045), (a[0] + 2.08, a[1] + .52, .045), .045, BRASS, 10, r2=.025)


def hydrant(t, x, y):
    with t.at(x, y, 0, yaw=20):
        t.turn([(.17, 0), (.17, .05), (.11, .07), (.10, .62), (.15, .64), (.15, .69), (.11, .74), (.06, .80), (.03, .81), (.03, .87), (0, .88)], S("paint", (.40, .035, .022)), 18)
        for s in t.sides():
            t.rod((0, .08, .48), (0, .19, .48), .055, BRASS, 12)
        t.rod((.08, 0, .40), (.18, 0, .40), .07, BRASS, 12)


def gate(t, u0, u1, h, a0, a1, st=REDWOOD):
    """double gate of boards with panes at the top; a0, a1 = how far the leaves stand open in degrees"""
    w = (u1 - u0) / 2 - .01
    for u, a, m in ((u0, -a0, 0), (u1, a1, 1)):
        with t.at(u, 0, .02 if not a else .0):
            with t.on((0, 0, .02 if a else -.10), (math.cos(math.radians(a)), 0, -math.sin(math.radians(a))), (0, 1, 0)):
                x0 = -w if m else 0
                with t.at(x0, 0, 0):
                    planks(t, w, .04, h * .66, st, rough=.0, bw=.15, th=.05)
                    for a_, b_, c_, d_ in ((0, w, h * .66, h * .70), (0, w, h - .10, h - .02), (0, .09, h * .70, h - .10), (w - .09, w, h * .70, h - .10), (w / 2 - .02, w / 2 + .02, h * .70, h - .10)):
                        t.box(a_, b_, c_, d_, -.05, .008, st, e=.006, solid=False)
                    panes(t, .05, w - .05, h * .68, h - .05, -.02, 2, 1)
                    t.poly([(.05, h * .68, -.03), (w - .05, h * .68, -.03), (w - .05, h - .05, -.03), (.05, h - .05, -.03)][::-1], PANE)
                    for y in (.35, h * .58):
                        t.box(.02, w - .02, y - .06, y + .06, .004, .035, WHITEWOOD, e=.006, solid=False)
                    p, q = ((.06, .42), (w - .06, h * .54)) if m else ((w - .06, .42), (.06, h * .54))
                    t.panel((p[0] - .07, p[1], .032), (p[0] + .07, p[1], .032), (q[0] + .07, q[1], .032), (q[0] - .07, q[1], .032), .03, WHITEWOOD, e=.004)
                    for y in (.35, h * .58, h - .06):
                        x = w if m else 0
                        t.box(min(x, x + (-.5 if m else .5)), max(x, x + (-.5 if m else .5)), y - .025, y + .025, .035, .045, IRON, e=.003, solid=False)
                    t.solid([(x, y, z) for x in (0, w) for y in (0, h) for z in (-.05, .03)])


def hoses(t, x, y0, z0, z1, gap=.21):
    """wet fire hoses over a hanging rail: each folded at another place, flat where they bend, with couplings; one still rolled up"""
    for i, (la, lb, c, sway) in enumerate(((3.9, 3.2, 1.0, .05), (4.35, 1.9, .72, -.07), (2.5, 2.9, 1.25, .04), (4.1, 4.4, .9, .09), (1.5, 3.7, 1.1, -.05), (3.0, 2.2, .8, .03))):
        y = y0 + gap * i
        st = S("canvas", tuple(v * c for v in ((.50, .44, .30), (.50, .44, .30), (.42, .12, .06))[2 if i == 3 else 0]), wear=0)
        for L, s in ((la, -1), (lb, 1)):
            L, o = min(L, z1 - z0), t.rnd.uniform(0, 9)
            P = [(x, y, z1 + .075), (x + s * .055, y, z1 + .03)]
            m = 8 if t.lod == 0 else 4
            for k in range(1, m + 1):
                q = k / m
                P.append((x + s * (.07 + .05 * math.sin(q * 3)) + .05 * noise(q * 4 + o, 0, 3), y + sway * s * q * 1.5 + .075 * noise(q * 5 + o, i, 2) * q ** .5, z1 - L * q))
            t.tube(P, [.022, .036] + [.042 + .007 * noise(k * 1.7, o) for k in range(m)], st, 7)
            px, py, pz = P[-1]
            t.rod((px, py, pz - .09), (px, py, pz + .03), .052, BRASS, 10)
            for a in (0, 2.1, 4.2):
                t.box(px + .055 * math.cos(a) - .012, px + .055 * math.cos(a) + .012, py + .055 * math.sin(a) - .012, py + .055 * math.sin(a) + .012, pz - .07, pz - .03, BRASS, e=0, solid=False)
        if t.lod == 0:
            t.tube([(x + .10 * math.cos(a), y + .03, z1 - .22 + .10 * math.sin(a)) for a in (-.8, -2.3, 2.5, 1.2)], .006, IRON, 4)


WASHED = S("block", (.62, .58, .48), wear=0)


@model(12)
def fire_station(t):
    """fire station (8 x 10 m): whitewashed blocks with a stepped gable, two red gates (one open, hand pump inside), timber hose tower"""
    X, Y0, Y1, E, RG = 3.8, -4.9, 2.6, 3.5, 5.7
    W = Y1 - Y0
    roof = lambda u: E + (RG - E) * (1 - abs(u - W / 2) / (W / 2))      # noqa: E731
    k = [(0, 4.05), (1.05, 4.72), (2.05, 5.40), (3.05, 6.10), (W - 3.05, 5.40), (W - 2.05, 4.72), (W - 1.05, 4.05)]
    def steps(u):
        return [h for a, h in k if u >= a - 1e-4][-1]
    R = [v for a, _ in k[1:] for v in (a - .002, a)]
    g = [(.55, 3.45, 0, 2.95), (4.05, 6.95, 0, 2.95)]
    with face(t, (X, Y0), (X, Y1)):
        wall(t, W, 0, E, .35, WASHED, g, steps, R, inner=PLAST_W.but(shade=1.6))
        for i, (a, h) in enumerate(k):               # copings of the steps
            b = (k + [(W, 0)])[i + 1][0]
            t.box(a - .06, b + .06, h, h + .10, -.41, .07, REDTILE, e=.012, solid=False)
        for a, b, _, h in g:
            t.box(a - .25, b + .25, h, h + .30, -.2, .05, CONC, e=.015, solid=False)
            t.box(a - .22, a, 0, h, -.1, .045, REDPAINT, e=.012, solid=False), t.box(b, b + .22, 0, h, -.1, .045, REDPAINT, e=.012, solid=False)
        gate(t, *g[0][:2], 2.93, 0, 0), gate(t, *g[1][:2], 2.93, 104, 118)
        sign(t, "y_feuer", W / 2, 3.86, 2.6)
        with t.at(W / 2, 5.05, 0):                   # round window with the emblem
            t.turn([(.52, -.02), (.52, .07), (.42, .07), (.42, -.02)], REDPAINT, 24, caps=False)
            t.decal("emblem", (0, 0, .004), (1, 0, 0), (0, 1, 0), .84)
        with t.at(W / 2, 3.66, 0):
            lamp(t, -1.75, -.05), lamp(t, 1.75, -.05)
        with t.at(3.75, 2.05, 0):                    # bell
            t.tube([(0, .30, 0), (0, .36, .25), (0, .28, .32)], .018, IRON, 6, bend=.05)
            with t.on((0, .28, .32), (1, 0, 0), (0, 0, -1)):
                t.turn([(0, .0), (.05, -.01), (.085, -.06), (.10, -.16), (.15, -.23), (.14, -.235), (.05, -.05)], BRASS, 18, caps=False)
                t.ball((0, 0, -.22), .035, IRON, 8)
                t.tube([(0, 0, -.24), (.01, 0, -.75)], .008, ROPE, 4)
    for a, b in (((X - .3, Y1), (-X, Y1)), ((-X, Y0), (X - .3, Y0))):
        L = math.dist(a, b)
        with face(t, a, b):
            w = [(1.0, 2.1, 1.3, 2.6), (3.2, 4.3, 1.3, 2.6), (5.4, 6.5, 1.3, 2.6)] if b[1] == Y0 else [(4.4, 5.4, 1.3, 2.6)]
            wall(t, L, 0, E, .3, WASHED, w, inner=PLAST_W.but(shade=1.6))
            for h in w:
                window(t, *h, cols=2, rows=3, st=REDPAINT)
                t.box(h[0] - .15, h[1] + .15, h[3], h[3] + .2, -.1, .04, CONC, e=.012, solid=False)
    with face(t, (-X, Y1), (-X, Y0)):
        wall(t, W, 0, E, .3, WASHED, [(1.0, 1.95, 0, 2.05)], roof, [W / 2], inner=PLAST_W.but(shade=1.6))
        leaf_door(t, 1.0, 1.95, .02, 2.04, REDWOOD, z=-.14, kind="planks")
        t.box(.85, 2.1, -.1, .10, -.02, .75, CONC, e=.02, solid=False)
        louvre(t, W / 2 - .45, W / 2 + .45, 4.05, 4.95, WHITEWOOD, z=.15)
        t.box(.72, 2.23, 2.12, 2.20, -.05, .55, REDTILE, e=.012, solid=False)
        for u, v, w_, h_, c in ((3.0, .95, 1.9, .8, (.56, .50, .38)), (5.6, 2.75, 1.6, 1.1, (.62, .58, .47)), (2.6, 3.25, 1.3, .7, (.50, .46, .37)), (6.9, .9, .9, .8, (.60, .57, .48)), (.45, 2.2, .7, 1.2, (.58, .54, .44))):
            patch(t, u, v, w_, h_, S("plaster", c, wear=0))
        t.poly([(4.75, 2.25, .010), (5.55, 2.25, .010), (5.55, 3.0, .010), (4.75, 3.0, .010)], BRICK)      # small window walled up
        t.box(4.65, 5.65, 3.0, 3.14, -.05, .035, CONC, e=.01, solid=False), t.box(4.65, 5.65, 2.17, 2.25, -.05, .06, CONC, e=.01, solid=False)
        sign(t, "y_meer", 3.35, 2.62, 1.9, z=.016)
        with t.at(6.35, 2.35, 0):                    # stove pipe of the day room
            t.turn([(.20, .0), (.20, .025), (.10, .04)], IRON, 18)
            t.tube([(0, 0, 0), (0, 0, .52), (0, 1.3, .52), (0, 3.0, .52)], .095, RUSTY, 14, bend=.14)
            for v in (.75, 1.5, 2.3):
                t.tube([(.105 * math.cos(a * .785), v, .52 + .105 * math.sin(a * .785)) for a in range(8)], .016, IRON, 5, closed=True)
                if v < 1.6:
                    t.rod((0, v, 0), (0, v, .42), .014, IRON, 6)
            with t.on((0, 3.0, .52), (1, 0, 0), (0, 0, -1)):
                for i in range(3):
                    t.rod((.09 * math.cos(i * 2.1), .09 * math.sin(i * 2.1), -.05), (.11 * math.cos(i * 2.1), .11 * math.sin(i * 2.1), .14), .008, IRON, 4)
                t.turn([(.06, .17), (.20, .11), (.205, .135), (0, .27)], RUSTY.dark(.6), 18)
            t.decal("y_soot", (0, .85, .02), (0, 1, 0), (-1, 0, 0), 1.5, .9)
        with t.at(1.75, 3.35, 0):                    # siren with two horns on a bracket, its cable and box
            t.tube([(0, -.25, 0), (0, 0, .34)], .018, IRON, 6), t.box(-.16, .16, 0, .03, -.01, .50, IRON, e=.006, solid=False)
            t.turn([(.09, .03), (.10, .06), (.10, .22), (.05, .26)], REDPAINT, 18, axis="y")
            for k in (-1, 1):
                with t.at(0, .15, .25):
                    t.turn([(.045, .08), (.06, .16), (.10, .28), (.17, .38), (.165, .385), (.09, .28), (.04, .12), (0, .12)], REDPAINT, 16, axis="x", caps=False) if k > 0 else t.turn([(.045, -.08), (.06, -.16), (.10, -.28), (.17, -.38), (.165, -.385), (.09, -.28), (.04, -.12), (0, -.12)], REDPAINT, 16, axis="x", caps=False)
            t.tube([(.0, .03, .05), (.0, -.3, .015), (.50, -.35, .015), (.50, -1.55, .015)], .012, PLASTIC, 5, bend=.05)
            t.box(.38, .62, -1.85, -1.5, 0, .11, GREY, e=.012, solid=False)
            t.decal("warn_tri", (.50, -1.66, .112), (1, 0, 0), (0, 1, 0), .15)
        for v in (1.35, 1.77):                       # long ladder on brackets
            beam(t, (2.45, v, .14), (7.15, v, .14), .05, .08, WOOD)
        for i in range(15):
            t.rod((2.65 + .31 * i, 1.35, .14), (2.65 + .31 * i, 1.77, .14), .016, WOOD, 6, caps=False)
        for u in (3.2, 6.4):
            t.tube([(u, 1.95, 0), (u, 1.90, .05), (u, 1.25, .05), (u, 1.25, .20), (u, 1.34, .22)], .016, IRON, 6, bend=.03)
    for a, b in (((X, Y0), (X, Y1)), ((X, Y1), (-X, Y1)), ((-X, Y1), (-X, Y0)), ((-X, Y0), (X, Y0))):       # tarred foot
        L = math.dist(a, b)
        gaps = [(h[0], h[1]) for h in g] if a == (X, Y0) else [(1.0, 1.95)] if b == (-X, Y0) else []
        k = .04 if a[0] == b[0] else -.05
        u = -k
        with face(t, a, b):
            for p, q in gaps + [(L + k, 0)]:
                t.box(u, p, -.1, .48, -.05, .04, S("plaster", (.06, .058, .055), wear=0), e=.01, solid=False)
                u = q
    for a, b, q in (((X, Y0), (X, Y1), [(.3, 7.2)]), ((X, Y1), (-X, Y1), [(0, 3)]), ((-X, Y1), (-X, Y0), [(.9, 2.05)]), ((-X, Y0), (X, Y0), [])):
        with face(t, a, b):
            splash(t, math.dist(a, b), .46, .75, q, z=.022)
            if a[1] == b[1]:
                for u in ((1.55, 3.75, 5.95) if b[0] > 0 else (4.9,)):
                    t.decal("y_run", (u, .95, .008), (0, -1, 0), (1, 0, 0), .6, 1.2)
                patch(t, 2.65, .95, .9, .8, S("plaster", (.56, .51, .40), wear=0)), patch(t, 4.9, 3.1, 1.3, .5, S("plaster", (.62, .58, .47), wear=0))
    for u in (1.9, 5.9):                             # lamps over the two bays
        t.rod((3.0, Y0 + u, 2.5), (3.0, Y0 + u, 3.9), .008, PLASTIC, 4)
        with t.at(3.0, Y0 + u, 2.46):
            t.turn([(.02, .10), (.06, .08), (.09, .02), (.22, -.06), (.215, -.065), (.07, -.0)], GREENPAINT, 20, caps=False)
            t.ball((0, 0, -.10), .09, LAMP, 12)
    t.poly([(-X, Y0, .03), (X + .02, Y0, .03), (X + .02, Y1, .03), (-X, Y1, .03)], CONC.dark(.7))
    L = math.hypot(W / 2, RG - E)
    for o, d in (((-X - .3, Y0, E), (1, 0, 0)), ((X - .36, Y1, E), (-1, 0, 0))):
        s = 1 if d[0] > 0 else -1
        with t.on((o[0], o[1] - s * .38, E - .38 * (RG - E) / (W / 2) + .05), d, (0, s * W / 2, RG - E)):
            corr(t, 2 * X - .06, L + .38, S("corr", (.34, .10, .065), wear=0), rows=3, segs=3, loose=.05, odd=S("corr", (.40, .25, .20), wear=0), var=(.55, 1.45), lap=.035, share=.14, back=False)
    t.box(-X - .3, X - .36, Y0 + W / 2 - .14, Y0 + W / 2 + .14, RG + .03, RG + .09, IRON, e=.02, solid=False)
    for s, y in ((1, Y1 + .36), (-1, Y0 - .36)):
        if s < 0:
            t.tube([(-X - .25, y - .05, E - .22), (X - .35, y - .05, E - .24)], .07, IRON, 8)
    with face(t, (-X, Y0), (X, Y0)):
        t.tube([(.2, E - .26, .42), (.2, E - .55, .08), (.2, .3, .08), (.2, .15, .3)], .045, IRON, 8, bend=.1)
    with t.at(-X + .55, Y0 - .55, 0):                # rain barrel under the pipe
        t.turn([(.28, 0), (.35, .25), (.36, .45), (.35, .65), (.29, .90), (.26, .90), (.27, .80), (0, .78)], WOOD, 18, sts=[WOOD] * 6 + [PANE])
        for z in (.18, .72):
            t.turn([(.345, z - .025), (.35, z + .025)], IRON, 18, caps=False)
    hose_tower(t, 2.35, 3.85)
    with t.at(3.05, .62, .03, yaw=-4):
        handpump(t)
    with face(t, (-X + .3, Y0 + .3), (-X + .3, Y1 - .3)):       # inside the back wall: coats and helmets
        for i in range(4):
            coat(t, 3.6 + .75 * i, 1.75, .03)
            with t.at(3.6 + .75 * i, 2.15, .16, roll=0):
                t.ball((0, 0, 0), .14, REDPAINT, 12, squash=(1, .8, .9))
        t.box(3.2, 6.3, 1.88, 1.98, .0, .03, WOOD, e=.005, solid=False)
    fire_yard(t, X, Y0)


PLAST_W = S("plaster", (.60, .57, .48), wear=0)
REDPAINT = S("paint", (.36, .035, .022))
REDTILE = S("concrete", (.30, .10, .065), wear=0, scale=.7)


def fire_yard(t, X, Y0):
    """worn apron, hydrant, hose, buckets with sand, bench"""
    for i, (y, w, l) in enumerate(((-3.9, 1.45, 1.7), (-2.4, 1.45, 2.3), (-.4, 1.45, 2.5), (1.1, 1.45, 1.9))):
        o = [(X + .05, y - w / 2), (X + l, y - w / 2 + .05), (X + l + .15 * math.sin(i * 2), y), (X + l - .12, y + w / 2 - .04), (X + .05, y + w / 2)]
        t.plate(soften(o, [0, .12, .2, .2, 0]), .06 + .012 * (i % 2), CONC.dark(.72), e=.012, z=-.02)
    hydrant(t, X + 1.5, -5.35), hose_coil(t, X + 2.6, -2.6)
    with t.at(0, Y0 - .28, 0):                       # row of sand buckets on a rail
        for x in (1.0, 2.9):
            t.box(x - .04, x + .04, -.04, .04, 0, 1.25, REDPAINT, e=.008, solid=False)
        beam(t, (.9, 0, 1.18), (3.0, 0, 1.18), .05, .09, REDPAINT)
        for i in range(4):
            bucket(t, 1.25 + .45 * i, -.06, .84, REDPAINT, .13)


def pulley(t, x, y, z):
    with t.at(x, y, z):
        t.turn([(0, -.03), (.08, -.028), (.08, -.02), (.055, -.006), (.055, .006), (.08, .02), (.08, .028), (0, .03)], IRON, 18, axis="y")
        t.box(-.02, .02, -.045, .045, .0, .16, IRON, e=.004, solid=False)


def hose_tower(t, cx, cy, w=2.1, H=8.3):
    """tower of red boards, open at the front where the hoses hang, with a louvred top and a small tent roof"""
    h = w / 2
    with t.at(cx, cy, 0):
        t.box(-h - .12, h + .12, -h - .05, h + .12, -.1, .35, OLDCONC, e=.03, solid=False)
        for x in (-h, h):
            for y in (-h, h):
                t.box(x - .08, x + .08, y - .08, y + .08, .3, H, WHITEWOOD, e=.012, solid=False)
        P = [(h, -h), (h, h), (-h, h), (-h, -h)]
        for i in range(4):
            a, b = P[i], P[(i + 1) % 4]
            with face(t, a, b):
                if i == 0:
                    planks(t, w, .35, 6.7, REDWOOD, [(.38, w - .38, 1.0, 6.25)], bw=.17)
                    t.poly([(.3, .6, -.75), (w - .3, .6, -.75), (w - .3, 6.4, -.75), (.3, 6.4, -.75)], REDWOOD.dark(.55), grain=(0, 1, 0))
                    for x in (.38, w - .38):
                        t.poly([(x, .9, 0), (x, .9, -.75), (x, 6.3, -.75), (x, 6.3, 0)][::1 if x < 1 else -1], REDWOOD.dark(.5), grain=(0, 1, 0))
                    for p, q, r, s in ((.28, w - .28, .92, 1.02), (.28, w - .28, 6.22, 6.34), (.28, .40, 1.02, 6.22), (w - .40, w - .28, 1.02, 6.22)):
                        t.box(p, q, r, s, -.02, .05, WHITEWOOD, e=.008, solid=False)
                    sign(t, "y_schlauch", w / 2, .76, 1.35, z=.01)
                else:
                    planks(t, w, .35, 6.7, REDWOOD, [(.7, 1.4, 4.2, 5.2)] if i == 1 else (), bw=.17)
                    if i == 1:
                        window(t, .7, 1.4, 4.2, 5.2, cols=2, rows=2, depth=.03, sill=None)
                louvre(t, .1, w - .1, 6.8, H - .12, WHITEWOOD, pitch=.21)
                for v in (6.7, H - .05):
                    t.box(-.1, w + .1, v - .07, v + .07, -.03, .07, WHITEWOOD, e=.01, solid=False)
        t.solid([(x, y, z) for x in (-h, h) for y in (-h, h) for z in (0, H)])
        t.rod((h - .20, -h + .2, 5.75), (h - .20, h - .2, 5.75), .045, IRON, 12)
        for y in (-.5, .5):                          # pulleys on which the rail is pulled up, the rope made fast at a cleat
            t.rod((h - .20, y, 5.75), (h - .20, y, 6.10), .012, ROPE, 5)
            t.turn([(.05, y - .03), (.08, y - .025), (.06, y), (.08, y + .025), (.05, y + .03)], IRON, 14, axis="y") if t.lod else pulley(t, h - .20, y, 6.14)
        t.tube([(h - .16, .5, 6.14), (h - .05, .66, 6.0), (h + .02, .70, 5.9), (h - .02, .66, 1.5)], .010, ROPE, 5)
        hoses(t, h - .20, -.53, 1.35, 5.75)
        for s, yaw in ((1, 90), (-1, 180), (1, 0)):  # white braces and a ledge, so that the boards are held by something
            with t.at(yaw=yaw):
                for a, b in (((.42, 3.3), (3.62, 6.62)), ((3.42, 6.62), (.42, 3.3))) if yaw else ():
                    for i, (p, q) in enumerate((((-h + .1, a[0]), (h - .1, a[1])), ((-h + .1, a[1]), (h - .1, a[0])))):
                        if yaw != 90 or a[0] < 1:
                            beam(t, (h + .025, p[0], p[1]), (h + .025, q[0], q[1]), .035 + .006 * i, .11, WHITEWOOD, up=(0, 1, 0))
                if yaw:
                    t.box(h - .02, h + .06, -h - .08, h + .08, 3.38, 3.54, WHITEWOOD, e=.01, solid=False)
        for y in (-h + .12, h - .12):                # small pent roof over the opening
            beam(t, (h + .02, y, 6.32), (h + .55, y, 6.55), .05, .06, WHITEWOOD)
        with t.on((h + .62, -h - .08, 6.55), (0, 1, 0), (-.62, 0, .30)):
            corr(t, w + .16, .72, S("corr", (.34, .10, .065), wear=0), var=(.7, 1.3))
        r = h + .38
        for i in range(4):                           # tent roof
            with t.at(yaw=90 * i):
                L = math.hypot(r, 1.35)
                with t.on((r, -r, H), (0, 1, 0), (-r, 0, 1.35)):
                    corr(t, 2 * r, 0, S("corr", (.34, .10, .065), wear=0), top=lambda u: max(.01, L * (1 - abs(u - r) / r)), loose=0, segs=3)
                beam(t, (r, r, H + .03), (0, 0, H + 1.40), .09, .05, IRON)
        t.rod((0, 0, H + 1.3), (0, 0, H + 2.3), .025, IRON, 7, r2=.012)
        t.ball((0, 0, H + 1.45), .08, BRASS, 10)
        flame = [(-.05, 0), (.16, .02), (.30, .14), (.33, .30), (.24, .44), (.26, .60), (.12, .48), (.10, .70), (-.02, .52), (-.06, .34), (-.14, .22), (-.13, .08)]
        with t.on((0, .01, H + 1.72), (.6, .8, 0), (0, 0, 1)):
            t.plate(soften(flame, .05, 2), .02, BRASS, e=.006)


# ------------------------------------------------------------ boat shed
def dinghy(t, L=3.7, B=.78, D=.52, st=WHITEWOOD, band=BLUEWOOD):
    """clinker-built rowing boat, bow to +x, keel at z = 0"""
    def sec(u, v):                                   # u along the boat, v from the left gunwale under the keel to the right one
        x = -L / 2 + L * u
        w = B * (1 - max(0, (u - .42) / .58) ** 2.3) * (.80 + .20 * min(1, u / .35))
        z0 = .16 * max(0, (u - .72) / .28) ** 2 + .03
        top = D + .20 * (abs(u - .38) / .62) ** 2
        a = math.pi * v
        return (x + .22 * max(0, u - .8) / .2 * abs(math.cos(a)), w * math.copysign(abs(math.cos(a)) ** .62, math.cos(a)), z0 + (top - z0) * (1 - math.sin(a) ** .8))
    t.grid(lambda u, v: sec(u, v), 14, 16, st, smooth=40, thick=.022, back=WOOD)
    w = [sec(0, i / 12) for i in range(13)]
    with t.on((-L / 2 + .02, 0, 0), (0, 1, 0), (0, 0, 1)):
        t.plate([(p[1], p[2]) for p in w][::-1], .03, WOOD, e=.006, z=-.02)
    for s in (0, 1):
        t.tube([sec(i / 10, s) for i in range(11)], .024, band, 6)
    t.box(-L / 2, L / 2 - .25, -.02, .02, -.03, .05, band, e=.006, solid=False)
    for x in (-1.0, 0, .85):
        y = sec((x + L / 2) / L, .12)[1]
        t.box(x - .11, x + .11, -y, y, .30, .33, WOOD, e=.006, solid=False)


def winch(t):
    """hand winch with gear wheel and crank; rope runs off to +x"""
    for s in t.sides():
        t.prism([(-.35, 0), (.35, 0), (.10, .72), (-.10, .72)], .30, .34, GREENPAINT, e=.006)
    t.box(-.42, .42, -.42, .42, -.06, .02, WOOD, e=.01, solid=False)
    with t.at(0, 0, .52):
        t.turn([(.02, -.42), (.20, -.29), (.20, -.27), (.10, -.26), (.10, .26), (.20, .27), (.20, .29), (.02, .30)], IRON, 18, axis="y")
        t.turn([(.14, -.20), (.15, 0), (.14, .20)], ROPE, 14, axis="y", caps=False)
        t.turn([(.02, .37), (.27, .37), (.27, .41), (.02, .41)], IRON, 24, axis="y", smooth=0)
        t.tube([(0, .30, 0), (0, .46, 0), (.28, .46, .20), (.28, .66, .20)], .014, IRON, 6)
        t.rod((.28, .52, .20), (.28, .68, .20), .024, WOOD, 8)


def slip_z(x):
    """height of the slipway rails: level in the shed, then down into the water"""
    return .66 if x < 5.3 else .66 - (x - 5.3) * .235


def shed_base(t, X0=-3.4, X1=4.9, W=2.9, F=.55, H=2.75, st=S("wood", wear=0), trim=BLUEWOOD):
    """walls of old boards on piles, floor, deck at the left side, slipway with cradle and boat, winch"""
    XP = X0 - 1.5                                    # the floor runs on behind the shed
    for x in cuts(XP + .15, X1 - .15, 2.1):
        for y in (-W + .1, 0, W - .1, W + 1.45):
            if y or x < 3:
                t.rod((x, y, -.5), (x, y, F - .1), .11, WOOD.dark(.6), 10)
        beam(t, (x, -W - .12, F - .14), (x, W + 1.6, F - .14), .14, .20, WOOD.dark(.7))
    n = 36
    for i in range(n if t.lod == 0 else 1):          # floor boards run across, out to the deck
        m = n if t.lod == 0 else 1
        a, b = XP + (X1 - XP) * i / m, XP + (X1 - XP) * (i + 1) / m
        g = t.rnd.uniform(.8, 1.15)
        t.box(a + .004, b - .004, -W - .05, W + 1.58 + t.rnd.uniform(-.03, .05), F - .045, F + t.rnd.uniform(-.004, .004), WOOD.but(col=(g, g, g)), e=0, solid=False)
    t.solid([(x, y, z) for x in (XP, X1) for y in (-W, W + 1.6) for z in (0, F)])
    for a, b, holes in (((X1, W), (X0, W), [(3.2, 4.15, F, F + 2.05), (5.9, 7.1, 1.35, 2.25)]), ((X0, W), (X0, -W), [(2.3, 3.5, 1.35, 2.25)]), ((X0, -W), (X1, -W), [(.9, 2.1, 1.35, 2.25), (3.5, 4.7, 1.35, 2.25), (6.1, 7.3, 1.35, 2.25)])):
        L = math.dist(a, b)
        with face(t, a, b):
            planks(t, L, F - .22, H, st, holes, bw=.20)
            t.solid([(x, y, z) for x in (0, L) for y in (F, H) for z in (-.05, .05)])
            for u0, u1, v0, v1 in holes:
                if v0 > F:
                    window(t, u0, u1, v0, v1, cols=3, rows=2, depth=-.03, sill=None, st=WHITEWOOD)
                    t.box(u0 - .09, u1 + .09, v0 - .07, v0, -.02, .09, trim, e=.008, solid=False), t.box(u0 - .09, u1 + .09, v1, v1 + .09, -.02, .06, trim, e=.008, solid=False)
                    if u0 in (3.5, 5.9):             # shutters
                        for x, m in ((u0 - .62, 0), (u1 + .08, 1)):
                            with t.at(x, v0 - .03, .02):
                                planks(t, .54, 0, v1 - v0 + .06, trim, bw=.13, th=.022, rough=0)
                                for y in (.16, .78):
                                    t.box(.02, .52, y - .04, y + .04, 0, .02, trim.dark(.8), e=0, solid=False)
                else:
                    leaf_door(t, u0, u1, v0 + .01, v1, trim, z=-.03, kind="planks")
    with face(t, (X1, -W), (X1, W)):                 # front: wide opening between two board fields
        for a, b in ((0, .95), (2 * W - .95, 2 * W)):
            with t.at(a, 0, 0):
                planks(t, b - a, F - .22, H, st, bw=.20)
            t.solid([(x, y, z) for x in (a, b) for y in (F, H) for z in (-.05, .05)])
        for u in (.95, 2 * W - .95):
            t.box(u - .09, u + .09, F, H, -.14, .05, trim, e=.012, solid=False)
        t.box(.7, 2 * W - .7, H - .24, H, -.12, .06, trim, e=.012, solid=False)
    for x in (X0, X1):
        for y in (-W, W):
            t.box(x - .09, x + .09, y - .09, y + .09, F - .2, H + .02, trim, e=.012, solid=False)
    # slipway
    Xs = [-3.0, 5.3, 10.0]
    for s in t.sides():
        for a, b in zip(Xs, Xs[1:]):
            beam(t, (a, .62, slip_z(a) - .06), (b, .62, slip_z(b) - .06), .16, .12, WOOD.dark(.7))
            beam(t, (a, .62, slip_z(a) + .03), (b, .62, slip_z(b) + .03), .055, .07, RUSTY)
        for x in (6.2, 7.3, 8.4):
            t.rod((x, .62, -.5), (x, .62, slip_z(x) - .10), .09, WOOD.dark(.55), 9)
    for i in range(9):
        x = 5.5 + .52 * i
        t.box(x - .07, x + .07, -1.0, 1.0 + t.rnd.uniform(-.1, .1), slip_z(x) - .17, slip_z(x) - .07, WOOD.dark(.65), e=.01, solid=False)
    x = 6.1
    with t.at(x, 0, slip_z(x) + .07, pitch=math.degrees(math.atan(.235))):
        for dx in (-.9, .9):                         # cradle
            t.rod((dx, -.72, .11), (dx, .72, .11), .025, IRON, 7)
            for s in t.sides():
                t.turn([(.11, .565), (.11, .665), (.15, .67), (.15, .70), (.04, .705)], RUSTY, 16, axis="y")
                beam(t, (dx, .25, .22), (dx, .82, .62), .08, .09, WOOD)
            t.box(dx - .05, dx + .05, -.8, .8, .14, .24, WOOD, e=.01, solid=False)
        for s in t.sides():
            beam(t, (-1.2, .45, .19), (1.2, .45, .19), .08, .09, WOOD)
        with t.at(.1, 0, .25):
            dinghy(t)
    t.tube([(x - 1.2, 0, slip_z(x) + .40), (1.2, 0, 1.06)], .012, ROPE, 5)
    with t.at(.9, 0, F + .02):
        winch(t)
    # deck: railing, steps, things
    rail(t, [(XP + .05, -W, F), (XP + .05, W + 1.52, F), (1.1, W + 1.52, F)], .95, WOOD, 1.5, mid=1, r=.032)
    with t.at(2.3, W + 1.58, 0, yaw=90):
        stairs(t, .62, 0, 0, F, 1.0, WOOD, rails=(False, False), solid=False)
    with face(t, (X1, W), (X0, W)):
        with t.at(4.95, 1.75, .06):                  # lifebuoy
            P = [(.29 * math.cos(a * .2618), .29 * math.sin(a * .2618), 0) for a in range(24)]
            t.tube(P, .065, WHITE, 9, closed=True)
            for a in range(4):
                c = math.radians(45 + 90 * a)
                t.tube([(.29 * math.cos(c + k), .29 * math.sin(c + k), 0) for k in (-.16, 0, .16)], .069, REDPAINT, 9)
        for i in range(3):
            broom(t, (1.0 + .16 * i, F, .42), (1.1 + .14 * i, F + 2.05, .06)) if i == 2 else oar(t, (.5 + .22 * i, F, .50), (.6 + .2 * i, F + 2.35, .06))
        coat(t, 2.6, 2.2, .01, S("canvas", (.50, .32, .035), wear=0))
    with t.at(-2.85, W + .95, F, yaw=12):             # crab baskets and floats
        for i, (x, y, z) in enumerate(((0, 0, 0), (.72, .05, 0), (.34, .04, .36))):
            basket(t, x, y, z)
    for i in range(5):
        t.ball((-1.5 + .23 * i + .05 * (i % 2), W + 1.30 + .07 * math.sin(i * 2), F + .12), .12, (S("paint", (.42, .12, .03)), WHITE, YELLOW)[i % 3], 10)
    bucket(t, .2, W + 1.2, F)


def oar(t, a, b):
    t.rod(a, b, .020, WOOD, 7)
    d = [b[i] - a[i] for i in range(3)]
    with t.on([a[i] + d[i] * .70 for i in range(3)], d, (1, 0, 0)):
        t.plate(soften([(0, -.02), (.18, -.075), (.68, -.085), (.72, -.05), (.72, .05), (.68, .085), (.18, .075), (0, .02)], .02, 2), .02, WHITEWOOD, e=.006, z=-.01)


def basket(t, x, y, z, L=.62, w=.40):
    """crab pot: bows with netting of thin rope"""
    with t.at(x, y, z):
        t.box(-L / 2, L / 2, -w / 2, w / 2, 0, .025, WOOD, e=0, solid=False)
        for i in range(6 if t.lod == 0 else 2):
            q = -L / 2 + L * i / (5 if t.lod == 0 else 1)
            t.tube([(q, w / 2 * math.cos(a), .02 + .33 * math.sin(a)) for a in [math.pi * k / 7 for k in range(8)]], .012, WOOD, 5)
        for k in range(1, 7):
            a = math.pi * k / 7
            t.rod((-L / 2, w / 2 * math.cos(a), .02 + .33 * math.sin(a)), (L / 2, w / 2 * math.cos(a), .02 + .33 * math.sin(a)), .007, ROPE, 4, caps=False)


@model(15.5)
def boat_shed(t):
    """boat shed (6 x 10 m) for the shore: its roof is an old ship turned keel up; slipway with cradle, boat and winch, deck on piles. +x = water"""
    shed_base(t)
    G, K, XA, XB, B = 2.66, 3.05, -6.4, 5.9, 3.35     # gunwale height, height of the keel above it, stem, transom, half width
    def sec(u, v, grow=0.0):                         # u: 0 stem .. 1 transom, v: 0 left gunwale .. .5 keel .. 1 right gunwale
        f = (1 - (1 - min(1, u / .52)) ** 3.4) * (1 - .16 * max(0, (u - .6) / .4) ** 2)
        w = .10 + B * f
        h = K * (.90 + .10 * min(1, u / .3)) * (1 - .06 * max(0, (u - .8) / .2))
        a = math.pi * v
        c, s = math.cos(a), math.sin(a)
        y = math.copysign(abs(c) ** (.62 + .5 * (1 - f)), c) * (w + grow)
        z = (h + grow) * s ** (.95 - .15 * f)
        x = XA + (XB - XA) * u + 1.1 * (1 - u) ** 3 * (z / K)
        sheer = -.22 * abs(2 * u - 1.1) ** 2.4
        return (x, y, G + z + sheer * (1 - z / K))
    N = 11
    RED_, BLUE_, WHITE_ = S("painted_wood", (.30, .065, .040), wear=0), S("painted_wood", (.055, .15, .22), wear=0), WHITEWOOD
    for side in (0, 1):
        for j in range(N):                           # strakes, each lying over the next one towards the keel
            v0, v1 = .5 * j / N, .5 * (j + 1) / N + .006
            g = t.rnd.uniform(.85, 1.12)
            c = (BLUE_ if j < 3 else WHITE_ if j == 3 else RED_)
            c = c.but(col=tuple(q * g for q in c.col))
            def strake(a, b, v0=v0, v1=v1):
                v = v0 + (v1 - v0) * b
                return sec(a, v if side == 0 else 1 - v, .030 * (1 - b))
            fn = (lambda a, b: strake(1 - a, b)) if side == 0 else strake
            t.grid(fn, 18, 1, c, smooth=50, thick=.035, back=WOOD.dark(.55))
    with t.on((XB - .06, 0, 0), (0, 1, 0), (0, 0, 1)):                    # transom
        o = [sec(.992, i / 20, -.05) for i in range(21)]
        t.plate([(p[1], p[2]) for p in o], .07, BLUE_, e=.015, z=-.12, grain=(1, 0, 0))
        t.decal("y_schiff", (0, G + 1.05, -.05), (-1, 0, 0), (0, -1, 0), 3.0)
        t.decal("tormenta", (0, G + 1.62, -.05), (-1, 0, 0), (0, -1, 0), 1.5)
    with t.on((-3.44, 0, 0), (0, -1, 0), (0, 0, 1)):        # back wall under the hull
        def at_x(v, x):                              # the hull shape in the plane of the wall
            u = .25
            for _ in range(12):
                u -= (sec(u, v)[0] - x) / (XB - XA)
            return sec(u, v, -.05)
        o = [at_x(i / 20, -3.44) for i in range(21)]
        t.plate([(-p[1], p[2]) for p in o][::-1], .05, S("wood", wear=0), e=0, z=0, grain=(0, 1, 0))
    for s in (0, 1):
        t.tube([(p[0], p[1], p[2] - .03) for p in (sec(i / 18, s, .05) for i in range(19))], .065, WHITE_, 8)
    def keel(u):
        return sec(u, .5)
    for a, b in zip(range(12), range(1, 13)):
        p, q = keel(a / 12), keel(b / 12)
        beam(t, (p[0], 0, p[2] + .09), (q[0], 0, q[2] + .09), .14, .26, RED_, e=.01)
    beam(t, (XA - .03, 0, G - .30), (keel(0)[0] - .02, 0, keel(0)[2] + .15), .15, .20, RED_)
    with t.at(XB - .55, 0, keel(.95)[2] + .10):      # screw and rudder, up in the air now
        t.rod((-.9, 0, -.02), (.38, 0, .22), .045, BRASS, 10)
        with t.at(.38, 0, .22, pitch=-10):
            t.turn([(.07, -.10), (.08, .05), (.05, .14), (0, .18)], BRASS, 12, axis="x")
            for i in range(3):
                with t.at(roll=120 * i):
                    t.grid(lambda u, v: (.10 * (v - .5) * (1 + u) + .02, (.26 * (v - .5)) * math.sin(math.pi * min(1, .2 + u * .85)) ** .7, .05 + .40 * u), 6, 4, BRASS, thick=.014)
        t.prism(soften([(.58, -.45), (1.02, -.40), (1.10, .40), (1.0, .62), (.62, .62)], .08), -.03, .03, RED_, e=.012)
        t.rod((.60, 0, -.75), (.60, 0, .68), .035, IRON, 8)
    for i, u in enumerate((.30, .43, .56, .69, .82)):                     # portholes in the blue side
        for s in (0, 1):
            v = .085 if s == 0 else .915
            p, a, b = [sec(u + du, v + dv, .03) for du, dv in ((0, 0), (.01, 0), (0, .01))]
            ex, ey = [(a[k] - p[k]) for k in range(3)], [(b[k] - p[k]) for k in range(3)]
            with t.on(p, ex if s else [-c for c in ex], ey if not s else [-c for c in ey]) as f:
                k = 1 if (f.m.to_3x3().col[2].y > 0) == (s == 0) else -1
                with t.at(roll=0 if k > 0 else 180):
                    t.turn([(.24, -.05), (.25, .03), (.22, .05), (.17, .045), (.165, .0)], BRASS, 18, caps=False)
                    t.turn([(.17, .004), (0, .005)], PANE, 16, caps=False)
    for x in (-1.5, .9, 3.3):                  # bows inside that carry the hull
        u = (x - XA) / (XB - XA)
        t.tube([(lambda p: (x, p[1], p[2]))(sec(u, i / 10, -.10)) for i in range(11)], .05, WOOD, 6)
    t.tube([(-2.4, 1.25, 4.6), (-2.4, 1.55, 6.4)], .09, RUSTY, 12)
    with t.at(-2.4, 1.56, 6.42):
        t.turn([(.0, .30), (.20, .18), (.21, .15), (.09, .17)][::-1], RUSTY, 14, caps=False)
        for a in (0, 2.1, 4.2):
            t.rod((.08 * math.cos(a), .08 * math.sin(a), -.1), (.10 * math.cos(a), .10 * math.sin(a), .2), .01, IRON, 4)
    gull(t, -.6, 0, keel(.47)[2] + .22, 30)
    with face(t, (4.9, -W_SHED), (4.9, W_SHED)):
        sign(t, "y_boot", 2 * W_SHED - .46, 1.95, .80, z=.02)


W_SHED = 2.9


# ------------------------------------------------------------ control tower
def ngon(n, a, z=0.0):
    """corners of a polygon with n sides whose sides are a away from the middle; side i looks to 360 / n * i degrees"""
    r = a / math.cos(math.pi / n)
    return [(r * math.cos(2 * math.pi * (i - .5) / n), r * math.sin(2 * math.pi * (i - .5) / n), z) for i in range(n)]


def cabin(t, z, n=4, a=1.75, H=2.35, ROOF=CORRG, door=2):
    """glazed cabin: sill wall of boards, panes leaning out, flat tent roof with lamp and weathercock; desk and radio inside"""
    lean, sill = .26, .92
    P, Q = ngon(n, a), ngon(n, a + lean)
    L = math.dist(P[0], P[1])
    c = S("paint", (.10, .145, .095))
    t.plate([p[:2] for p in ngon(n, a - .02)], .05, WOOD, e=0, z=z)
    cols = 3 if n == 4 else 1
    for i in range(n):
        p0, p1 = P[i], P[(i + 1) % n]
        q0, q1 = Q[i], Q[(i + 1) % n]
        with face(t, p0, p1, z):
            d = i == door
            m = [(L / 2 - .42, L / 2 + .42, .05, sill)] if d else []
            planks(t, L, .0, sill, WHITEWOOD, m, bw=.15)
            for u0, u1 in (((-.02, L / 2 - .42), (L / 2 + .42, L + .02)) if d else ((-.02, L + .02),)):
                t.box(u0, u1, sill - .05, sill + .03, -.10, .06, c, e=.01, solid=False)
            if not d:
                t.solid([(x, y, zz) for x in (0, L) for y in (0, H) for zz in (-.08, 0)])
        V0, V1 = (lambda k: (p0[0] + (p1[0] - p0[0]) * k, p0[1] + (p1[1] - p0[1]) * k, z + sill)), (lambda k: (q0[0] + (q1[0] - q0[0]) * k, q0[1] + (q1[1] - q0[1]) * k, z + H))
        for k in range(cols + 1):
            beam(t, V0(k / cols), V1(k / cols), .07 if k % cols else .10, .08 if k % cols else .10, c, up=(p0[0] + p1[0], p0[1] + p1[1], 0), e=.006)
        for k in range(cols):
            e = .035 / L
            g = [V0(k / cols + e), V0((k + 1) / cols - e), V1((k + 1) / cols - e), V1(k / cols + e)]
            if d and k == cols // 2:                 # door: lower half boards, upper half glass
                with face(t, p0, p1, z):
                    leaf_door(t, L / 2 - .40, L / 2 + .40, .06, sill - .02, c, z=-.06, th=.04)
            t.poly(g, GLASS)
        t.solid([V0(0), V0(1), V1(0), V1(1), (*[v * .97 for v in V0(0)[:2]], z + sill), (*[v * .97 for v in V0(1)[:2]], z + sill)])
    o = a + lean + .55
    R = ngon(n, o, z + H)
    t.plate([p[:2] for p in ngon(n, a + lean + .10)], .12, c, e=.015, z=z + H - .06)
    t.plate([p[:2] for p in ngon(n, o - .03)], .04, WHITEWOOD, e=.0, z=z + H + .04)
    rise = .95
    LR, S_ = math.dist(R[0], R[1]), math.hypot(o, rise)
    for i in range(n):
        p0, p1 = R[i], R[(i + 1) % n]
        m = [(p0[k] + p1[k]) / 2 for k in range(2)]
        with t.on((p0[0], p0[1], z + H + .10), (p1[0] - p0[0], p1[1] - p0[1], 0), (-m[0], -m[1], rise)):
            corr(t, LR, 0, ROOF, top=lambda u: max(.01, S_ * (1 - abs(u - LR / 2) / (LR / 2))), loose=0, segs=4)
            t.box(0, LR, -.03, .01, -.09, .03, c, e=.008, solid=False)
        beam(t, (p0[0], p0[1], z + H + .13), (0, 0, z + H + .12 + rise), .10, .04, IRON)
    t.solid(R + [(0, 0, z + H + rise + .1)])
    top = z + H + rise + .08
    t.turn([(.16, top - .1), (.14, top + .06), (.05, top + .10)], IRON, 14)
    t.rod((0, 0, top), (0, 0, top + 1.75), .024, IRON, 8, r2=.015)
    with t.at(0, 0, top + 1.05, yaw=35):             # weathercock: the biting rooster of the garrison
        t.rod((-.62, 0, 0), (.60, 0, 0), .012, IRON, 6)
        t.turn([(.045, -.05), (.045, .05)], BRASS, 10)
        cock = [(-.08, .03), (.10, .03), (.20, .12), (.24, .26), (.23, .38), (.33, .40), (.25, .46), (.27, .56), (.20, .51), (.17, .58), (.12, .51), (.08, .52), (.10, .42), (.05, .27), (-.10, .22), (-.18, .32), (-.20, .50), (-.33, .56), (-.44, .46), (-.46, .30), (-.36, .36), (-.31, .22), (-.24, .10)]
        with t.on((0, .012, .02), (1, 0, 0), (0, 0, 1)):
            t.plate(soften(cock, .025, 2) if t.lod == 0 else cock[::t.lod], .024, REDPAINT, e=.006)
        with t.on((.58, .01, 0), (1, 0, 0), (0, 0, 1)):
            t.plate([(0, -.09), (.20, 0), (0, .09)], .02, REDPAINT, e=.004)
    for i, s in enumerate((LAMPR, S("plastic", (.05, .45, .12), 2, wear=0))):          # signal lamps red and green
        y = (-.9, .9)[i] * a / 1.75
        t.rod((o - .5, y, z + H + .15), (o - .5, y, z + H + .55), .03, IRON, 8)
        with t.at(o - .5, y, z + H + .66):
            t.turn([(0, -.16), (.10, -.14), (.14, -.05), (.14, .10), (.115, .10), (.10, .06), (0, .05)][::2 if t.lod == 2 else 1], IRON, 16, axis="x", sts=([IRON] * 5 + [s])[-3 if t.lod == 2 else 0:])
            t.turn([(.15, .0), (.15, .20)], IRON, 14, axis="x", arc=(0, 180), caps=False), t.turn([(.143, .20), (.143, .0)], IRON, 14, axis="x", arc=(0, 180), caps=False)
    with t.at(.25, 0, z + .05):                      # inside: desk, radio, chair, screen, mug
        t.box(.55, 1.15, -1.0, 1.0, .74, .79, WOOD, e=.01, solid=False)
        for y in (-.92, .92):
            t.box(.60, 1.10, y - .03, y + .03, 0, .74, WOOD, e=0, solid=False)
        t.box(.75, 1.10, .15, .85, .79, 1.16, GREENPAINT, e=.02, solid=False)
        t.decal("panel", (.745, .5, .98), (0, -1, 0), (0, 0, 1), .62)
        t.box(.72, 1.08, -.75, -.30, .79, 1.14, GREENPAINT, e=.03, solid=False)
        t.decal("screen_radar", (.715, -.52, .97), (0, -1, 0), (0, 0, 1), .28)
        t.turn([(.038, .79), (.04, .89), (0, .88)], RED, 10)
        t.turn([(.19, .44), (.20, .47), (.19, .50)], WOOD, 14)
        for k in range(4):
            t.rod((.12 * math.cos(k * 1.57 + .8), .12 * math.sin(k * 1.57 + .8), .45), (.19 * math.cos(k * 1.57 + .8), .19 * math.sin(k * 1.57 + .8), 0), .012, IRON, 5)
    return top


def searchlight(t, x, y, z, yaw=0):
    """signal lamp with shutters in a fork, on a post"""
    with t.at(x, y, z, yaw=yaw):
        t.turn([(.12, 0), (.12, .02), (.035, .05), (.03, .85)], IRON, 12)
        t.tube([(0, -.24, 1.22), (0, -.24, .90), (0, .24, .90), (0, .24, 1.22)], .018, IRON, 6, bend=.08)
        with t.at(0, 0, 1.22, pitch=-8):
            t.turn([(0, -.24), (.10, -.22), (.17, -.12), (.21, .05), (.21, .20), (.19, .20), (.185, .12), (0, .10)], GREENPAINT, 20, axis="x", sts=[GREENPAINT] * 6 + [LAMP])
            for i in range(5):
                h = -.14 + .07 * i
                w = (.185 ** 2 - h * h) ** .5
                t.box(.165, .175, -w, w, h - .004, h + .03, IRON, e=0, solid=False)


def telescope(t, x, y, z, yaw=0):
    with t.at(x, y, z, yaw=yaw):
        for a in (0, 2.09, 4.19):
            t.rod((.30 * math.cos(a), .30 * math.sin(a), 0), (0, 0, 1.12), .016, WOOD, 6)
        with t.at(0, 0, 1.22, pitch=-4):
            t.turn([(.035, -.36), (.03, -.30), (.032, -.05), (.042, -.05), (.045, .25), (.058, .26), (.062, .42), (.05, .42), (0, .40)], BRASS, 14, axis="x")
        t.rod((0, 0, 1.1), (0, 0, 1.2), .03, IRON, 8)


@model(11)
def control_tower(t):
    """old field control tower (11 m): tapering tower of boards, chequered at the top, stairs climbing round it, glazed cabin with gallery"""
    G, A0, A1 = 6.3, 2.0, 1.55                       # gallery height, half width at the foot and at the top
    hw = lambda z: A0 + (A1 - A0) * z / G      # noqa: E731
    t.box(-2.2, 2.2, -2.2, 2.2, -.1, .30, OLDCONC, e=.04, solid=False)
    for i in range(4):
        with t.at(yaw=90 * i):
            E = [.30 + .18 * j for j in range(16)] + [3.0 + .18 * j for j in range(1, 18)] if t.lod == 0 else [.30, 3.0, 3.72, 4.44, 5.16, 5.88, 6.06]
            with whole(t):
                for j, (z0, z1) in enumerate(zip(E, E[1:])):       # boards, each lying over the lower one; above they are painted one by one in red and white
                    a, b = hw(z0), hw(z1)
                    band = int((z0 - 3.0) / .72 + .01)
                    hi, n = z0 > 2.99, 4 if z0 > 2.99 else 1
                    cut_ = [0, n] if n == 1 else [q + (t.rnd.uniform(-.045, .045) if 0 < q < n and t.lod == 0 else 0) for q in range(n + 1)]
                    if n == 1 and t.lod == 0:
                        cut_ = [0, t.rnd.uniform(.25, .75), 1]
                    for k in range(len(cut_) - 1):
                        red, luck = (band + k) % 2, t.rnd.random()
                        if hi:                       # faded, repainted or new boards between the others
                            g = t.rnd.uniform(.62, 1.12)
                            st = (REDWOOD if red else WHITEWOOD)
                            st = st.but(col=tuple(min(1, c * g) for c in st.col))
                            if t.lod == 0 and luck < .10:
                                st = S("painted_wood", (.46, .20, .15) if red else (.44, .41, .33), wear=0)
                            elif t.lod == 0 and luck < .16:
                                st = S("wood", (.95, .95, .95), wear=0)
                        else:
                            g = t.rnd.uniform(.75, 1.2)
                            st = S("wood", (g, g, g), wear=0) if luck < .14 and t.lod == 0 else S("painted_wood", tuple(c * g for c in ((.16, .22, .125) if j > 4 or t.lod else (.055, .060, .05))), wear=0)
                        y = lambda w, q: w * (-1 + 2 * q / n)      # noqa: E731
                        t.begin()
                        c = .004                     # fields do not touch: a joint near by, and thinning does not tear the chequers in the far models
                        o, e = t.rnd.uniform(0, .008) * (t.lod == 0), t.rnd.uniform(-.008, .008) * (t.lod == 0)
                        q0, q1 = cut_[k], cut_[k + 1]
                        t.poly([(a + .028 + o, y(a, q0) + c, z0 + c * .5 + e), (a + .028 + o, y(a, q1) - c, z0 + c * .5 - e), (b + .004 + o, y(b, q1) - c, z1), (b + .004 + o, y(b, q0) + c, z1)], st, grain=(0, 1, 0), seed=j * .37 + k)
                        if t.lod == 0:
                            t.poly([(a - .01, y(a, q0), z0 + e), (a - .01, y(a, q1), z0 - e), (a + .028 + o, y(a, q1), z0 - e), (a + .028 + o, y(a, q0), z0 + e)], st.dark(.5), grain=(0, 1, 0))
                            if c and hi:
                                t.poly([(a - .004, y(a, q1) - .012, z0), (a - .004, y(a, q1) + .012, z0), (b - .004, y(b, q1) + .012, z1), (b - .004, y(b, q1) - .012, z1)], VOID)
                        t.end()
                if t.lod < 2:                        # the white belt between the two
                    t.box(hw(3.0) - .02, hw(3.0) + .055, -hw(3.0), hw(3.0), 2.95, 3.06, WHITEWOOD, e=.01, solid=False)
            beam(t, (A0 + .02, A0 + .02, .28), (hw(G) + .02, hw(G) + .02, G - .15), .14, .14, WHITEWOOD, up=(1, 1, 0))
    t.solid([(x * hw(z), y * hw(z), z) for x in (-1, 1) for y in (-1, 1) for z in (0, G)])
    with face(t, (A0 + .05, -A0), (A0 + .05, A0), .30):        # door, window, signs
        with t.on((0, 0, 0), (1, 0, 0), (0, 1, -(A0 - A1) / G)):
            for a, b, c, d in ((1.38, 1.50, 0, 2.15), (2.50, 2.62, 0, 2.15), (1.38, 2.62, 2.15, 2.27)):
                t.box(a, b, c, d, -.08, .06, GREENPAINT, e=.01, solid=False)
            leaf_door(t, 1.50, 2.50, .0, 2.13, S("painted_wood", (.085, .125, .075), wear=0), z=-.04, kind="planks")
            sign(t, "y_wind", 1.95, 2.60, 2.35, z=.05)
            t.box(1.3, 2.7, -.32, -.12, .0, .75, OLDCONC, e=.02, solid=False)
            lamp(t, 2.98, 1.85, .0)
            coat(t, 1.0, 1.75, .03, S("canvas", (.52, .33, .045), wear=0))
    for i, z in ((1, 3.9), (2, .95), (3, 1.35)):
        with t.at(yaw=90 * i):
            with t.on((hw(z), 0, z), (0, 1, 0), (-(A0 - A1) / G, 0, 1)):
                window(t, -.4, .4, 0, 1.0, cols=2, rows=2, depth=-.06, sill=None)
                t.box(-.47, .47, -.06, 0, -.03, .10, GREENPAINT, e=.008, solid=False), t.box(-.47, .47, 1.0, 1.06, -.03, .08, GREENPAINT, e=.008, solid=False)
                for s in (-1, 1):                    # open shutters
                    with t.at(s * .66, 0, .04):
                        planks(t, .40, .0, 1.0, S("painted_wood", (.10, .17, .10), wear=0), bw=.10, rough=0) if t.lod else shutter(t)
    # stairs round three sides, landings on posts
    w, o = .95, 2.28
    Z = [0, 2.0, 4.15, G]
    c = [(2.35, o), (-o, o), (-o, -o)]
    k = dict(rst=WOOD, sw=.08, r=.034)
    with t.at(0, o, 0):
        stairs(t, 2.45, 0, -1.75, Z[1], w, WOOD, rails=(False, True), **k)
    with t.at(-o, 0, 0, yaw=90):
        stairs(t, 1.75, Z[1], -1.75, Z[2], w, WOOD, rails=(False, True), solid=False, **k)
        t.solid([(1.75, y, Z[1]) for y in (0, w)] + [(-1.75, y, z) for y in (0, w) for z in (Z[1], Z[2])])
    with t.at(0, -o, 0, yaw=180):
        stairs(t, 1.75, Z[2], -1.95, Z[3], w, WOOD, rails=(False, True), solid=False, **k)
    def post(x, y, z):                               # heavy post on a concrete foot with an iron shoe
        t.box(x - .09, x + .09, y - .09, y + .09, .20, z, WOOD, e=.012, solid=False)
        t.box(x - .24, x + .24, y - .24, y + .24, -.3, .16, OLDCONC, e=.03, solid=False)
        if t.lod < 2:
            t.box(x - .10, x + .10, y - .10, y + .10, .15, .38, IRON, e=.006, solid=False)
            for z_ in (.24, .32):
                t.rod((x - .12, y, z_), (x + .12, y, z_), .014, STEEL, 6)
    def cross(a, b, z0, z1):                         # crossed braces between two posts, bolted in the middle
        d = math.dist(a, b)
        nx, ny = -(b[1] - a[1]) / d * .10, (b[0] - a[0]) / d * .10
        for q, (u, v) in ((1, (z0, z1)), (-1, (z1, z0))):
            beam(t, (a[0] + nx * q, a[1] + ny * q, u), (b[0] + nx * q, b[1] + ny * q, v), .045, .11, WOOD)
    for x, y, z in ((-o - w, o, Z[1]), (-o - w, -o - w, Z[2])):
        m = 8 if t.lod == 0 else 1
        for i in range(m):
            t.box(x + .006 + i * (w + .5) / m, x - .006 + (i + 1) * (w + .5) / m, y - .03, y + w + .03, z - .05, z, WOOD, e=.006, solid=False)
        Q = [(x + .09, y + .09), (x + w + .41, y + .09), (x + w + .41, y + w - .09), (x + .09, y + w - .09)]
        for p in Q:
            post(*p, z - .05)
        for a, b in zip(Q, Q[1:] + Q[:1]):
            beam(t, (*a, z - .14), (*b, z - .14), .10, .16, WOOD)
            H = [(.35, z - .30)] if z < 3 else [(.35, 2.1), (2.3, z - .30)]
            for u, v in H:
                cross(a, b, u, v)
            if z > 3:
                beam(t, (*a, 2.2), (*b, 2.2), .07, .13, WOOD)
        t.solid([(a, b, q) for a in (x, x + w + .5) for b in (y, y + w) for q in (z - .05, z)])
        t.solid([(a, b, q) for a in (x, x + w + .5) for b in (y, y + w) for q in (0, .2)])
        s = 1 if y > 0 else -1                       # tie beams from the landing through the boards into the tower
        for q in (-1.72, -2.05):
            beam(t, (q, s * (hw(z) - .35), z - .28), (q, s * (o + w + .05), z - .28), .09, .14, WOOD)
    for p in ((.35, o + .05), (.35, o + w - .05)):   # trestle under the first flight
        post(*p, .82)
    beam(t, (.35, o - .03, .84), (.35, o + w + .03, .84), .10, .12, WOOD)
    for yaw, x, z in ((180, 0, lambda q: 3.07 + .614 * q), (270, 0, lambda q: 5.15 + .58 * q)):      # brackets that carry the middle of the upper flights
        with t.at(yaw=yaw):
            for y in (-.55, .55):
                k = y if yaw == 270 else -y
                zz = z(-k) - .30 if yaw == 180 else z(k) - .30
                i = hw(zz)
                beam(t, (i - .2, y, zz), (o + w, y, zz), .09, .13, WOOD)
                beam(t, (hw(zz - 1.0) - .02, y, zz - 1.0), (o + w - .12, y, zz - .05), .08, .11, WOOD)
                t.box(hw(zz - 1.0) - .02, hw(zz - 1.0) + .07, y - .09, y + .09, zz - 1.25, zz + .12, WOOD, e=.008, solid=False)
    rail(t, [(-1.75, o + w, Z[1]), (-o - w + .05, o + w, Z[1]), (-o - w + .05, o, Z[1])], .95, WOOD, mid=1, r=.034)
    rail(t, [(-o - w + .05, -o, Z[2]), (-o - w + .05, -o - w + .03, Z[2]), (-1.75, -o - w + .03, Z[2])], .95, WOOD, mid=1, r=.034)
    # gallery on steel brackets, open over the last flight
    D = 2.95
    t.plate([(-D, -2.18), (1.85, -2.18), (1.85, -o - w), (D, -o - w), (D, D), (-D, D)], .07, WOOD, e=.01, z=G - .07)
    t.solid([(x, y, z) for x in (-D, D) for y in (-2.18, D) for z in (G - .08, G)]), t.solid([(x, y, z) for x in (1.85, D) for y in (-o - w, -2.18) for z in (G - .08, G)])
    for a, b in (((-D, -2.18), (-D, D)), ((-D, D), (D, D)), ((D, D), (D, -o - w)), ((-D, -2.18), (1.85, -2.18)), ((1.85, -o - w), (D, -o - w))):
        beam(t, (*a, G - .14), (*b, G - .14), .07, .15, IRON)
    for i in range(4):
        with t.at(yaw=90 * i):
            for y in (-1.45, 0, 1.45):
                beam(t, (1.2, y, G - .13), (D - .1 if i != 3 else 2.15, y, G - .13), .06, .12, IRON)
                if t.lod < 2 or y:
                    t.tube([(hw(G - 1.35), y, G - 1.35), (D - .55 if i != 3 else 2.05, y, G - .22)], .03, IRON, 7)
    rail(t, [(1.85, -2.18, G), (-D + .04, -2.18, G), (-D + .04, D - .04, G), (D - .04, D - .04, G), (D - .04, -o - w + .04, G), (1.95, -o - w + .04, G)], 1.0, IRON, 1.1)
    cabin(t, G, 4, 1.72)
    if t.lod < 2:
        searchlight(t, 2.55, 2.45, G, 40), telescope(t, 2.45, -1.5, G, -25)
        tower_foot(t)


def shutter(t):
    for i in range(4):
        t.box(-.20 + .1 * i, -.104 + .1 * i, 0, 1.0, 0, .025, S("painted_wood", (.085, .155, .095), wear=0), e=.003, solid=False)
    for y in (.15, .80):
        t.box(-.18, .18, y - .04, y + .04, .025, .045, S("painted_wood", (.07, .13, .08), wear=0), e=.003, solid=False)


def tower_foot(t):
    """bench, fire bucket, sand against the wall, cable, a bicycle for the message service"""
    with t.at(2.75, 1.45, 0, yaw=-4):
        for y in (-.62, .62):
            t.box(-.17, .17, y - .035, y + .035, 0, .42, WOOD, e=.006, solid=False)
        for i in range(3):
            t.box(-.19 + .13 * i, -.07 + .13 * i, -.82, .82, .42, .455, WOOD, e=.006, solid=False)
        t.turn([(.036, .455), (.04, .55), (0, .54)], WHITE, 10)
    bucket(t, 2.45, -1.35, 0, RED)
    drift(t, .6, -2.5, 1.9, .55, .22), drift(t, 2.5, -2.3, .8, .7, .18), drift(t, -2.3, .5, .5, 1.6, .2)
    with t.at(3.15, -2.35, 0, yaw=72):
        bicycle(t)
    for i in range(34 if t.lod == 0 else 12):        # firewood under the first flight, buckets and a life belt on the wall
        r, c = divmod(i, 9)
        x, z = -1.45 + .17 * c + .085 * (r % 2), .11 + .145 * r
        t.rod((x, 2.38 + t.rnd.uniform(-.05, .05), z), (x + t.rnd.uniform(-.02, .02), 3.0 + t.rnd.uniform(-.06, .06), z), t.rnd.uniform(.065, .082), WOOD if t.lod else t.rnd.choice((WOOD, WOOD.dark(.7), WOOD.dark(.5))), 9)
    with t.on((1.95, 1.35, 1.65), (0, 1, 0), (-.07, 0, 1)):
        for i in range(8):
            t.tube([(.27 * math.cos(a), .27 * math.sin(a), .07) for a in [(i + q / 3) * .785 for q in range(4)]], .055, (WHITE, RED)[i % 2], 9, caps=False)
    for i, (y, h) in enumerate(((-1.7, .3), (.1, .26), (1.85, .32), (2.25, .22))):
        grass(t, 2.35, y, .0, h, 12, DRY if i % 2 else LEAF), grass(t, -2.4, y * .8, .0, h, 12)


def bicycle(t):
    """service bicycle on its stand, front to +x"""
    c = GREENPAINT
    for x in (-.52, .54):
        t.tube([(x + .33 * math.cos(a * .2618), 0, .34 + .33 * math.sin(a * .2618)) for a in range(0, 24, 1 + t.lod)], .020, RUBBER, 7, closed=True)
        t.rod((x, -.05, .34), (x, .05, .34), .02, STEEL, 8)
        for i in range(10 if t.lod == 0 else 0):
            a = i * .628
            t.rod((x, 0, .34), (x + .32 * math.cos(a), 0, .34 + .32 * math.sin(a)), .003, STEEL, 3, caps=False)
    N, H, S_ = (-.02, 0, .30), (.36, 0, .78), (-.20, 0, .82)
    for a, b in ((N, H), (N, S_), (S_, H), (N, (-.52, 0, .34)), (S_, (-.52, 0, .34)), (H, (.54, 0, .34)), (H, (.33, 0, 1.02)), (S_, (-.22, 0, .92))):
        t.rod(a, b, .016, c, 7)
    t.tube([(.18, -.26, .98), (.32, -.22, 1.04), (.33, 0, 1.03), (.32, .22, 1.04), (.18, .26, .98)], .012, STEEL, 6, bend=.06)
    t.loft([[(x, w * math.cos(a), .95 + h * math.sin(a)) for a in [k * math.pi / 4 for k in range(8)]] for x, w, h in ((-.38, .05, .02), (-.33, .11, .035), (-.20, .08, .03), (-.05, .025, .02))][::-1], S("plastic", (.10, .05, .03), wear=0), smooth=70)
    with t.at(-.02, 0, .30):
        t.turn([(.09, .02), (.09, .03)], IRON, 14, axis="y")
        t.rod((.0, .05, 0), (.10, .05, -.13), .010, STEEL, 5), t.rod((0, -.05, 0), (-.10, -.05, .13), .010, STEEL, 5)
    crate(t, .62, 0, .72, .30, .40, .24)
    t.rod((.54, .0, .40), (.62, 0, .72), .012, IRON, 5)
    t.rod((-.25, .05, .30), (-.32, .22, .0), .012, IRON, 5)


