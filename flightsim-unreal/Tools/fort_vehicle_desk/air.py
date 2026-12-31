"""Transport helicopter KOLIBRI, parked: blades hang down."""
from common import *
from sea import curve, skin

# x, middle z, half width, half height, how square (2 = ellipse)
F = [(4.62, 1.42, .05, .05, 2.0), (4.50, 1.42, .34, .28, 2.0), (4.15, 1.45, .70, .56, 2.1), (3.6, 1.56, .98, .82, 2.3), (2.9, 1.70, 1.14, 1.02, 2.7), (2.2, 1.76, 1.18, 1.08, 3.1), (-.9, 1.76, 1.18, 1.08, 3.2),
     (-1.8, 1.82, 1.02, .98, 2.8), (-2.7, 2.02, .72, .72, 2.4), (-3.6, 2.22, .46, .47, 2.1), (-5.2, 2.42, .33, .34, 2.0), (-6.9, 2.62, .24, .26, 2.0), (-7.35, 2.68, .16, .18, 2.0)]


def _nose():
    """the front is calculated, not a table: an ellipse, so the light runs over it without dents"""
    rows = []
    for i in range(1, 25):
        t = math.pi / 2 * i / 24
        x = 2.2 + 2.42 * math.cos(math.pi / 2 - t)                                               # 2.2 .. 4.62
        k = math.sqrt(max(0, 1 - ((x - 2.2) / 2.42) ** 2))
        d = (x - 2.2) / 2.42
        rows.append((x, 1.76 - .34 * d ** 1.7, max(.004, 1.18 * k), max(.004, 1.08 * k * (1 - .10 * d)), 3.1 - 1.1 * min(1, d * 1.25) ** 1.2))
    return rows[::-1]


F = _nose() + [q for q in F if q[0] <= 2.2]


def at(x, a, off=0.0):
    """point of the skin at x, a degrees round from the left side (90 = top)"""
    z, w, h, n = curve(F, x)
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return Vector((x, (w + off) * math.copysign(abs(c) ** (2 / n), c), z + (h + off) * math.copysign(abs(s) ** (2 / n), s)))


def solid(bm, name):
    import bpy
    me = bpy.data.meshes.new(name)
    K.bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def shell(xs, n, panes):
    """skin of the fuselage with a hollow cabin and real openings behind the panes"""
    import bpy
    ring = lambda x, off=0.0: [tuple(at(x, 360 * j / n, off)) for j in range(n)]      # noqa: E731
    body = solid(skin([ring(x) for x in xs], True, True, True), "body")
    made = [solid(skin([ring(x, -.05) for x in (4.22, 4.05, 3.8, 3.5, 3.2, 2.9, 2.5, 2.1, 1.5, .8, 0, -.8, -1.35)], True, True, True), "room")]
    for (x0, a0), (x1, a1), (x2, a2), (x3, a3) in panes:
        nu, nv = 5, 5
        def f(u, v, off):
            return at((x0 * (1 - u) + x1 * u) * (1 - v) + (x3 * (1 - u) + x2 * u) * v, (a0 * (1 - u) + a1 * u) * (1 - v) + (a3 * (1 - u) + a2 * u) * v, off)
        bm = K.bmesh.new()
        lay = [[[bm.verts.new(f(i / nu, j / nv, o)) for i in range(nu + 1)] for j in range(nv + 1)] for o in (.05, -.11)]
        for v in lay:
            for j in range(nv):
                for i in range(nu):
                    bm.faces.new((v[j][i], v[j][i + 1], v[j + 1][i + 1], v[j + 1][i]))
        rim = [(0, i) for i in range(nu)] + [(j, nu) for j in range(nv)] + [(nv, nu - i) for i in range(nu)] + [(nv - j, 0) for j in range(nv)]
        for (j, i), (j2, i2) in zip(rim, rim[1:] + rim[:1]):
            bm.faces.new((lay[0][j][i], lay[0][j2][i2], lay[1][j2][i2], lay[1][j][i]))
        made.append(solid(bm, "pane"))
    for o in made:
        m = body.modifiers.new("cut", "BOOLEAN")
        m.operation, m.solver, m.object = "DIFFERENCE", "EXACT", o
    ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = K.bmesh.new()
    bm.from_mesh(ev.to_mesh())
    ev.to_mesh_clear()
    print("PART heli shell", len(bm.faces), "faces", len(panes), "openings")
    for o in (body, *made):
        bpy.data.objects.remove(o, do_unlink=True)
    K.bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges[:])
    return bm


def outside(c, _):
    """paint outside, dull green within"""
    z, w, h, n = curve(F, c.x)
    r = (abs(c.y) / max(w, .01)) ** n + (abs(c.z - z) / max(h, .01)) ** n
    if c.x > 4.36:
        return DARK
    return OLIVE if r > .93 or c.x < -1.4 or c.x > 4.3 else INSIDE


INSIDE = L((.24, .26, .19), .7, chip=.3)
SKIN = [OLIVE.but(colour=tuple(v * f for v in OLIVE.colour)) for f in (.90, 1.0, 1.10, 1.0, .95, 1.06)]      # no two sheets of the same day


def slab(p, f, x0, x1, a0, a1, h=.008, look=OLIVE, nu=6, nv=4, rv=.115, rows_=1, soft=.010):
    """sheet laid on the skin between two frames and two angles: visible thickness, rounded edge, rivets along its rim"""
    X = [x0, x0 + (x1 - x0) / abs(x1 - x0) * soft] + [x0 + (x1 - x0) * i / nu for i in range(1, nu)] + [x1 - (x1 - x0) / abs(x1 - x0) * soft, x1]
    da = soft * 52 * (1 if a1 > a0 else -1)
    G = [a0, a0 + da] + [a0 + (a1 - a0) * j / nv for j in range(1, nv)] + [a1 - da, a1]
    bm = K.bmesh.new()
    v = [[bm.verts.new(at(*f(x, a), h if 0 < i < len(X) - 1 and 0 < j < len(G) - 1 else -.004)) for i, x in enumerate(X)] for j, a in enumerate(G)]
    for A_, B_ in zip(v, v[1:]):
        for i in range(len(X) - 1):
            bm.faces.new((A_[i], A_[i + 1], B_[i + 1], B_[i]))
    bm.normal_update()
    m = f((x0 + x1) / 2, (a0 + a1) / 2)
    if sum(q.normal.dot(at(*m, .1) - at(*m)) for q in bm.faces) < 0:
        K.bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    p.add(bm, look, recalc=False, uv=around)
    if rv:
        e = .032 * (1 if x1 > x0 else -1)
        ea = 1.7 * (1 if a1 > a0 else -1)
        for aa in (a0 + ea, a1 - ea):
            n = max(2, int(abs(x1 - x0) / rv))
            for i in range(n + 1):
                x = x0 + e + (x1 - x0 - 2 * e) * i / n
                rivet(p, at(*f(x, aa), h), at(*f(x, aa), .1) - at(*f(x, aa)), .0115, .0065)
        for x in (x0 + e, x1 - e):
            n = max(2, int(abs(a1 - a0) * .0195 / rv))
            for i in range(1, n):
                aa = a0 + ea + (a1 - a0 - 2 * ea) * i / n
                rivet(p, at(*f(x, aa), h), at(*f(x, aa), .1) - at(*f(x, aa)), .0115, .0065)


def latch(p, q, n, yaw=0):
    """turn lock: plate, lever, screw"""
    was, p.m = p.m, p.m @ T(q) @ n.to_track_quat("Z", "Y").to_matrix().to_4x4() @ RZ(yaw)
    p.box(-.034, .034, -.020, .020, 0, .005, IRON, .002)
    p.box(-.024, .040, -.009, .009, .004, .012, STEEL, .003)
    p.m = was


def detail(p):
    """what stands out from the skin of the fuselage"""
    out = lambda q: at(*q, .1) - at(*q)      # noqa: E731
    i = 0
    for s in (1, -1):
        f = (lambda x, a: (x, a)) if s > 0 else (lambda x, a: (x, 180 - a))
        for x0, x1, a0, a1 in ((.28, -.56, -58, -30), (-.62, -1.38, -58, -28), (.28, -.56, 40, 58), (-.62, -1.38, 40, 58), (2.20, 1.30, 50, 72), (1.24, .24, 50, 72), (-1.46, -2.05, 4, 46), (-2.10, -2.66, 4, 46), (-1.46, -2.05, -40, 0), (-2.10, -2.66, -40, 0),
                               (-2.76, -3.86, -32, 34), (-3.94, -5.16, 34, 80), (-3.94, -5.16, -70, -32), (-5.24, -6.36, -60, 40), (2.24, 3.10, -62, -44), (2.06, 2.28, -40, 46), (3.80, 3.21, -14, 5), (3.74, 3.21, -46, -18), (4.34, 3.90, -13, 9), (4.34, 4.12, 14, 46)):
            slab(p, f, x0, x1, a0, a1, .007, SKIN[i % 6], max(2, round(abs(x1 - x0) / .24)), max(2, round(abs(a1 - a0) / 11)))
            i += 1
        # doors: thick slabs with a seal in the gap round them; the cockpit's between 3.14 and 2.32, the cabin's between 2.0 and .34
        for x0, x1, top, holes in ((3.14, 2.32, 46.5, ((3.05, 2.39, -1, 45),)), (2.00, .34, 46.5, ((1.78, 1.18, 3, 41), (.96, .39, 3, 41)))):
            lk = OLIVE.but(colour=tuple(v * 1.05 for v in OLIVE.colour))
            lo = min(h[2] for h in holes)
            slab(p, f, x0, x1, -40, lo, .017, lk, 4, 4, .10)
            if top - holes[0][3] > 2:
                slab(p, f, x0, x1, holes[0][3], top, .017, lk, 4, 1, 0)
            xs = [x0] + [v for h in holes for v in h[:2]] + [x1]
            for a_, b_ in zip(xs[::2], xs[1::2]):
                slab(p, f, a_, b_, lo, holes[0][3] if top - holes[0][3] > 2 else top, .017, lk, 1, 5, 0)
            e = .022
            rim = [(x0 + e, -41), (x0 + e, top + 1), (x1 - e, top + 1), (x1 - e, -41)]
            q = []
            for (xa, aa), (xb, ab) in zip(rim, rim[1:] + rim[:1]):
                q += [at(*f(xa + (xb - xa) * t / 8, aa + (ab - aa) * t / 8), .003) for t in range(8)]
            p.tube(q, .009, RUBBER, 4, closed=True)
        for a in (-30, 0, 38):                                                                    # hinges
            e = f(3.165, a)
            q, n_ = at(*e, .013), out(e).normalized()
            up = (at(*f(3.165, a + 3)) - at(*f(3.165, a - 3))).normalized()                        # along the joint; the leaves lie square to it
            aside = up.cross(n_).normalized()
            p.tube([q - up * .055, q + up * .055], .010, OLIVE_IN, 7)
            for d in (1, -1):
                p.hull([q + up * u * (1 - .25 * (v > .03)) + aside * d * v + n_ * w for u in (-.045, .045) for v in (.004, .058) for w in (-.016, -.004)], OLIVE_IN, .002)
                p.bolts([q + up * u + aside * d * .040 - n_ * .005 for u in (-.022, .022)], n_, IRON, .006, .004, 4)
        for x, a in ((2.36, -14), (.40, -12)):                                                     # recessed handles: dark dish, bar
            c = f(x + .07, a)
            q, n_ = at(*c, .024), out(c).normalized()
            p.lathe([(.062, -.004), (.062, .004), (.054, .002), (0, .001)], GAP, q, n_.to_track_quat("Y", "Z").to_matrix().to_4x4(), 10)
            p.tube([q + Vector((-.055, 0, 0)) + n_ * .012, q + Vector((.055, 0, 0)) + n_ * .012], .010, STEEL, 6)
        for x, a in ((-1.52, 25), (-1.99, 25), (-2.16, 25), (-1.52, -20), (-1.99, -20), (-2.16, -20), (-.50, -44), (-.68, -44), (.22, -44), (-3.98, 57), (-5.12, 57)):
            c = f(x, a)
            latch(p, at(*c, .007), out(c), 0 if x % .2 < .1 else 90)
        # patches where somebody has mended something, oil out of the engine house, soot, water from the doors
        slab(p, f, -3.10, -3.38, -6, 16, .014, L((.16, .16, .10), .5, chip=.6), 2, 2, .05)
        for x, a, b, w in ((1.30, 66, 20, .05), (.55, 64, -6, .07), (.40, 62, 24, .04), (-.20, 62, 12, .05), (-.85, 60, -30, .08), (-1.25, 58, 2, .05), (-2.40, 40, -34, .06), (.42, -14, -40, .04), (-4.4, 8, -40, .05)):
            p.run(at(*f(x, a)), at(*f(x - .06, b)), w)
        # louvred openings of the engine house: frame with slats that stand out
        for x0, x1, y in ((1.24, .58, .800), (-.05, -.55, .775)):
            p.box(x1 - .02, x0 + .02, min(s * (y - .06), s * (y + .010)), max(s * (y - .06), s * (y + .010)), 2.885, 3.205, GAP, 0)
            p.tube(loop([(x0 + .02, s * (y + .016), 2.88), (x0 + .02, s * (y + .016), 3.21), (x1 - .02, s * (y + .016), 3.21), (x1 - .02, s * (y + .016), 2.88)], .03, 2), .014, OLIVE_IN, 6, closed=True)
            for j in range(6):
                z = 2.905 + j * .050
                p.hull([(x, s * (y + d), z + h) for x in (x0, x1) for d, h in ((-.005, .034), (.032, 0), (.034, .006), (-.003, .041))], OLIVE_IN, 0)
        for x, z in ((1.9, 2.86), (1.0, 2.80), (.1, 2.80), (-.9, 2.80), (-1.4, 2.80)):
            latch(p, Vector((x, s * (.80 if x > -1 else .66), z)), Vector((0, s, -.1)), 90)
    for y in (.44, -.44):                                                                        # pedals, notes, mug on the hood
        for d in (-.09, .09):
            p.box(3.40, 3.44, y + d - .045, y + d + .045, 1.10, 1.24, STEEL, .006)
    p.box(2.195, 2.27, -.12, .12, 1.72, 1.96, RED, .012)                                          # first aid box, flat on the bulkhead between the seats
    p.box(2.268, 2.274, -.07, .07, 1.822, 1.858, CREAM, 0)
    p.box(2.268, 2.274, -.018, .018, 1.77, 1.91, CREAM, 0)
    p.lathe([(.032, 0), (.038, .085), (.034, .085), (.030, .01), (0, .01)], CREAM, (3.26, 0, 1.79), ALONG_Z, 10)




def patch(p, pts, look=GLASS, off=-.006, nu=6, nv=4, rim=.011, rl=None):
    """window on the skin between four corners (x, angle), with a frame"""
    (x0, a0), (x1, a1), (x2, a2), (x3, a3) = pts
    f = lambda u, v: at((x0 * (1 - u) + x1 * u) * (1 - v) + (x3 * (1 - u) + x2 * u) * v, (a0 * (1 - u) + a1 * u) * (1 - v) + (a3 * (1 - u) + a2 * u) * v, off)      # noqa: E731
    rows = [[f(i / nu, j / nv) for i in range(nu + 1)] for j in range(nv + 1)]
    bm = K.bmesh.new()
    v = [[bm.verts.new(q) for q in r] for r in rows]
    for A, B in zip(v, v[1:]):
        for i in range(nu):
            bm.faces.new((A[i], A[i + 1], B[i + 1], B[i]))
    bm.normal_update()
    c = f(.5, .5) - Vector((f(.5, .5).x, 0, 1.7))
    if sum(q.normal.dot(c) for q in bm.faces) < 0:
        K.bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    p.add(bm, look, recalc=False)
    edge = [f(i / nu, 0) for i in range(nu)] + [f(1, j / nv) for j in range(nv)] + [f(1 - i / nu, 1) for i in range(nu)] + [f(0, 1 - j / nv) for j in range(nv)]
    p.tube(edge, rim, rl or RUBBER, 5, closed=True)


def around(co):
    """plain texture coordinates that run round the hull without a step (the same on both sides)"""
    return abs(math.atan2(co.y, co.z - curve(F, co.x)[0])) * .95, co.x


def normals(o):
    """the skin gets the normals of the calculated shape: the small triangles round the openings would show as dents"""
    me = o.data
    lid = me.attributes.get("lid")
    if lid is None or not any(v.value for v in lid.data):
        return

    def off(c):
        z, w, h, n = curve(F, c.x)
        return (abs(c.y) / max(w, .01)) ** n + (abs(c.z - z) / max(h, .01)) ** n
    out, done, e = [tuple(v.vector) for v in me.corner_normals], {}, 1e-3
    for f in me.polygons:
        if not lid.data[f.index].value:
            continue
        co = [me.vertices[i].co for i in f.vertices]
        if min(c.x for c in co) > 4.19:                                                             # the tip from the front, else everything runs together in one point
            for li, c in zip(f.loop_indices, co):
                me.uv_layers["UVMap"].data[li].uv = (abs(c.y), c.z)
        if any(not .93 < off(c) < 1.05 or not -7.3 < c.x < 4.6 for c in co):
            continue
        for li, i in zip(f.loop_indices, f.vertices):
            if i not in done:
                c = me.vertices[i].co
                g = Vector([off(c + d) - off(c - d) for d in (Vector((e, 0, 0)), Vector((0, e, 0)), Vector((0, 0, e)))]).normalized()
                w = .030 * min(1, max(0, (2.6 - c.x) / .8))                                      # sheets are never quite flat between their frames
                g += Vector((w * math.sin(c.x * 11 + 3 * c.z), 0, w * math.sin(c.z * 9 + 2.3 * c.x) * math.cos(c.x * 5)))
                done[i] = tuple(g.normalized())
            if Vector(done[i]).dot(f.normal) > .5:                                                 # not the reveals of the windows
                out[li] = done[i]
    me.normals_split_custom_set(out)
    print("PART smooth skin", len(done), "points")


def rivet(p, at_, n, r=.0095, h=.0045):
    """flat head, 9 triangles"""
    n = n.normalized()
    u = n.orthogonal().normalized()
    v = n.cross(u)
    bm = K.bmesh.new()
    a = [bm.verts.new(at_ + (u * math.cos(t) + v * math.sin(t)) * r - n * .001) for t in (2 * math.pi * i / 5 for i in range(5))]
    b = bm.verts.new(at_ + n * h)
    for i in range(5):
        bm.faces.new((a[i], a[(i + 1) % 5], b))
    p.add(bm, OLIVE, recalc=False)


def heli(p):
    xs = [4.62, 4.60, 4.56, 4.50, 4.42, 4.31, 4.2, 4.08, 3.95, 3.78, 3.6, 3.42, 3.25, 3.08, 2.9, 2.72, 2.55, 2.38, 2.2, 1.6, 1.0, .4, -.2, -.8, -1.3, -1.8, -2.25, -2.7, -3.15, -3.6, -4.2, -5.0, -6.0, -6.9, -7.35]
    n = 48
    panes = []
    for g in (lambda x, a: (x, a), lambda x, a: (x, 180 - a)):
        panes += [[g(4.12, 52), g(4.12, 87), g(3.12, 87), g(3.12, 48)], [g(3.95, 14), g(4.10, 44), g(3.22, 42), g(3.22, 8)], [g(3.02, 86), g(3.02, 50), g(2.62, 52), g(2.62, 86)], [g(3.02, 2), g(3.02, 44), g(2.42, 44), g(2.42, 2)], [g(4.20, -50), g(4.20, -20), g(3.84, -20), g(3.84, -50)]]
        panes += [[g(x, 7), g(x, 37), g(x - d, 37), g(x - d, 7)] for x, d in ((1.74, .52), (.92, .52), (.02, .42), (-.75, .42))]
    p.add(shell(xs, n, panes), outside, recalc=False, uv=around)
    p.lid = set(range(len(p.F)))                                                                  # marks the skin for normals()
    # cockpit: floor, two seats, instrument panel with hood, console, sticks; bulkhead and benches of the cabin
    p.box(-1.2, 3.55, -.86, .86, 1.00, 1.04, DARK, 0)
    p.box(3.30, 3.52, -.74, .74, 1.30, 1.74, BLACK, .03, seg=2)
    p.hull([(3.10, -.78, 1.73), (3.62, -.70, 1.70), (3.62, .70, 1.70), (3.10, .78, 1.73), (3.14, -.74, 1.79), (3.62, -.66, 1.74), (3.62, .66, 1.74), (3.14, .74, 1.79)], BLACK.but(rough=.8), .012)
    for y in (.38, -.38):
        p.decal((3.298, y, 1.53), (0, -1, 0), (0, 0, 1), .62, .30, "dash", off=.003)
        gauges(p, (3.294, y, 1.53), .62, .30)
        seat(p, 2.96, y * 1.16, 1.42, .50, L((.30, .125, .035), .7, chip=0), OLIVE_IN, .66, 4)
        rolls(p, T((2.37, y * 1.16, 2.20)) @ RY(-11) @ RY(90), .27, .17, .08, 2, L((.20, .085, .028), .75, chip=0), 1)          # head rest in the leather of the seat, on two rods
        for d in (-.07, .07):
            p.tube([(2.385, y * 1.16 + d, 2.00), (2.360, y * 1.16 + d, 2.16)], .008, STEEL, 6)
        for d in (-.10, .10):                                                                  # harness
            p.tube([(2.415, y * 1.16 + d, 2.04), (2.475, y * 1.16 + d * 1.2, 1.75), (2.60, y * 1.16 + d * .3, 1.49)], .018, L((.32, .25, .12), .9, chip=0), 4, flat=.3)
        p.tube(bend([(3.05, y * 1.16, 1.04), (3.10, y * 1.16, 1.30), (2.98, y * 1.16, 1.62)], .1, 3), .014, BLACK, 6)
        p.lathe([(.018, 0), (.026, .03), (.022, .11), (0, .12)], BLACK, (2.98, y * 1.16, 1.60), ALONG_Z, 8)
    p.box(2.45, 3.30, -.13, .13, 1.04, 1.36, BLACK, .02)
    p.decal((2.88, 0, 1.361), (0, -1, 0), (1, 0, 0), .25, .50, "panel", off=.003)
    p.box(2.16, 2.19, -1.0, 1.0, 1.04, 2.45, INSIDE, 0)
    for s in (1, -1):
        p.box(-1.1, 1.9, min(s * .50, s * .92), max(s * .50, s * .92), 1.36, 1.42, L((.16, .13, .07), .9, chip=0), .02)
    # glazing of the cockpit: two front panes, two below in the nose, doors, eyebrow windows
    for m in (0, 1):
        f = (lambda x, a: (x, a)) if m == 0 else (lambda x, a: (x, 180 - a))
        patch(p, [f(4.12, 52), f(4.12, 87), f(3.12, 87), f(3.12, 48)], nu=5, nv=7)
        patch(p, [f(3.95, 14), f(4.10, 44), f(3.22, 42), f(3.22, 8)], nu=4, nv=6)
        patch(p, [f(3.02, 86), f(3.02, 50), f(2.62, 52), f(2.62, 86)], nu=5, nv=3)
        patch(p, [f(4.20, -50), f(4.20, -20), f(3.84, -20), f(3.84, -50)], nu=5, nv=5)
        patch(p, [f(3.02, 2), f(3.02, 44), f(2.42, 44), f(2.42, 2)], nu=4, nv=4)
        # joint of the cockpit door, cabin door with its rails and two windows, further windows
        def joint(pts):
            q = []
            for (xa, aa), (xb, ab) in zip(pts, pts[1:] + pts[:1]):
                q += [at(*f(xa + (xb - xa) * t / 9, aa + (ab - aa) * t / 9), .0) for t in range(9)]
            p.line(q, .012, closed=True)
        joint([(3.16, -40), (3.16, 47), (2.30, 47), (2.30, -40)])
        joint([(2.02, -44), (2.02, 47), (.32, 47), (.32, -44)])
        for x in (1.74, .92):
            patch(p, [f(x, 6), f(x, 38), f(x - .52, 38), f(x - .52, 6)], nu=3, nv=2)
        for x in (.02, -.75):
            patch(p, [f(x, 8), f(x, 36), f(x - .42, 36), f(x - .42, 8)], nu=3, nv=2)
        for a in (50, -46):
            p.tube([at(*f(x, a), .02) for x in (2.05, 1.2, .3, -.6, -1.35)], .016, DARK, 5)
        q = at(*f(2.48, -6), .0)
        s = 1 if m == 0 else -1
        # steps, belly tank bulge, landing gear with strut and tie
        p.tube(bend([at(*f(2.95, -48)), at(*f(2.95, -48)) + Vector((0, s * .16, -.22)), at(*f(2.45, -48)) + Vector((0, s * .16, -.22)), at(*f(2.45, -48))], .05, 3), .018, DARK, 6)
        p.loft([[(x, s * (.88 + w * math.cos(a)), .98 + h * math.sin(a)) for a in (2 * math.pi * i / 14 for i in range(14))] for x, w, h in ((1.0, .04, .04), (.8, .22, .17), (.3, .36, .26), (-.8, .38, .28), (-1.5, .28, .22), (-2.0, .06, .05))], OLIVE)
        p.tube([(-.55, s * 1.12, .98), (-.60, s * 1.42, .34)], .055, OLIVE_IN, 9)
        p.tube([(-.58, s * 1.30, .60), (-.60, s * 1.42, .30)], .035, STEEL, 9)
        p.tube([(.25, s * 1.05, .88), (-.56, s * 1.40, .36)], .032, OLIVE_IN, 8)
        wheel(p, (-.60, s * 1.60, .33), .33, .20, .15, CREAM, 0, s, 6, 24)
        p.wrap(lambda u, v: at(*f(-1.74 + (.80 * (u - .5)) * -s, -16 + 40 * v), .012), "emblem", 10, 10)
        p.wrap(lambda u, v: at(*f(-4.25 + (2.3 * (u - .5)) * -s, -24 + 48 * v), .014), "kolibri", 18, 10)
        p.wrap(lambda u, v: at(*f(1.60 + (.76 * (u - .5)) * -s, -34 + 10 * v), .014), "step", 8, 4)
        for x in (3.4, -2.2):
            p.lamp(at(*f(x, -8 if x < 0 else -24), .0), (0, s, 0), .035, "tail" if s > 0 else "amber", BLACK, .006, .04, 10)
        # sheets of the hull: joints with rivets, hatches
        for x, a0, a1 in ((2.24, 50, 90), (.20, -60, 90), (-1.42, -90, 90), (-2.7, -90, 90), (-3.9, -90, 90), (-5.2, -90, 90), (-6.4, -90, 90)):
            r = [at(*f(x, a0 + (a1 - a0) * i / 24)) for i in range(25)]
            p.line(r, .011)
            p.rivets([v + Vector((.045, 0, 0)) for v in r])
            p.rivets([v - Vector((.045, 0, 0)) for v in r])
        for a, x0, x1 in ((58, 2.2, -2.7), (-48, 2.2, -2.7), (10, -2.7, -6.9)):
            r = [at(*f(x0 + (x1 - x0) * i / 30, a)) for i in range(31)]
            p.line(r, .011)
            p.rivets([at(*f(x0 + (x1 - x0) * i / 30, a + 3)) for i in range(31)])
        for x0, x1, a0, a1 in ((-1.55, -1.95, 28, 52), (-4.3, -4.6, 25, 60)):      # service hatches
            r = [at(*f(x0, a0)), at(*f(x0, (a0 + a1) / 2)), at(*f(x0, a1)), at(*f(x1, a1)), at(*f(x1, (a0 + a1) / 2)), at(*f(x1, a0))]
            p.line(r, .010, closed=True)
            p.rivets([v.lerp(sum(r, Vector()) / 6, .12) for v in r + r[:1]], .07)
        # lap joints with real rivets where one stands before them, hinges, filler, tie-down rings, scoop
        for x, a0, a1 in ((2.24, 50, 88), (.20, -44, 88), (-1.42, -60, 88), (-2.7, -70, 88)):
            p.loft([[at(*f(x + d, a0 + (a1 - a0) * i / 18), o) for d, o in ((-.040, -.004), (-.036, .005), (.036, .005), (.040, -.004))] for i in range(19)], OLIVE)
            for d in (-.022, .022):
                for i in range(int(abs(a1 - a0) / 5.0)):
                    a = a0 + 1.5 + 5.0 * i
                    rivet(p, at(*f(x + d, a), .005), at(*f(x + d, a), .1) - at(*f(x + d, a), 0))
        for a in (-26, 34):
            for x in (3.19,):
                e = at(*f(x, a), .008)
                p.tube([e - Vector((0, 0, .06)), e + Vector((0, 0, .06))], .013, IRON, 7)
                p.box(e.x - .09, e.x, e.y - .008, e.y + .008, e.z - .045, e.z + .045, OLIVE, .003)
        for x, a in ((-.42, -30), (-1.75, 40), (3.47, -32), (-2.25, -15)):                         # latches of the service hatches
            for da in (-6, 6):
                e, n_ = at(*f(x, a + da), .0), at(*f(x, a + da), .1) - at(*f(x, a + da), 0)
                p.lathe([(.016, 0), (.016, .004), (.012, .006), (0, .006)], STEEL, e, n_.to_track_quat("Y", "Z").to_matrix().to_4x4(), 8)
        e = at(*f(-1.62, 8), .0)
        p.lathe([(.075, -.01), (.075, .012), (.055, .014), (.055, .022), (0, .026)], RED, e, RZ(0 if s > 0 else 180), 16)               # filler
        p.run(e - Vector((0, 0, .07)), e - Vector((0, 0, .42)), .05)
        for x in (2.1, -1.2):
            e = at(*f(x, -58), .0)
            p.tube([e + Vector((.03 * math.cos(q), s * .012, -.03 + .03 * math.sin(q))) for q in (math.pi / 5 * i for i in range(10))], .006, STEEL, 5, closed=True)
        p.run(at(*f(.48, -6), 0), at(*f(.48, -26), 0), .03)
        p.run(at(*f(2.24, 48), 0), at(*f(2.24, 20), 0), .025)
        p.run(at(*f(-1.42, 40), 0), at(*f(-1.42, 6), 0), .03)
    for x, h_ in ((-3.1, .30), (-4.9, .22)):                                                     # blade aerials on the back
        z0 = at(x, 90, -.01).z
        p.hull([(x + .10, -.012, z0), (x - .10, -.012, z0), (x - .10, .012, z0), (x + .10, .012, z0), (x - .02, -.006, z0 + h_), (x - .12, -.006, z0 + h_), (x - .12, .006, z0 + h_), (x - .02, .006, z0 + h_)], CREAM, .003)
    detail(p)
    ring_ = [at(4.36, 7.5 * i, .004) for i in range(48)]
    p.tube(ring_[::2], .010, RUBBER, 4, closed=True)                                                # cap of the nose with its screws
    for i in range(20):
        rivet(p, at(4.42, 18 * i, 0), at(4.42, 18 * i, .1) - at(4.42, 18 * i), .010, .004)
    contact(p, [(-.60, s * 1.60, .42, .22, .80) for s in (1, -1)] + [(3.62, 0, .36, .30, .75), (.6, 0, 3.2, 1.15, .45)])
    # nose wheel, lamp, wipers, wire cutter, pitot tubes
    p.tube([(3.55, 0, .85), (3.62, 0, .28)], .045, OLIVE_IN, 9)
    p.tube([(3.62, -.13, .26), (3.62, .13, .26)], .03, STEEL, 8)
    for s in (1, -1):
        wheel(p, (3.62, s * .15, .26), .26, .13, .12, CREAM, 0, s, 5, 20)
    p.lamp((4.30, 0, .96), (.8, 0, -.5), .10, "head", BLACK, .01, .06, 16)
    for s in (1, -1):
        p.tube([at(4.16, 90 - s * 20, .02), at(3.55, 90 - s * 28, .025)], .008, BLACK, 4)
        p.tube([at(3.75, 90 - s * 14, .028), at(3.35, 90 - s * 40, .028)], .010, RUBBER, 4)
        p.tube(bend([at(4.46, 90 - s * 90, 0), at(4.46, 90 - s * 90, 0) + Vector((.12, s * .05, 0)), at(4.46, 90 - s * 90, 0) + Vector((.45, s * .05, 0))], .04, 3), .010, STEEL, 6)
    # engine house: two round intakes, exhausts, gratings, cowling joints
    E = [(2.45, 2.90, .50, .10), (2.25, 2.98, .72, .26), (1.7, 3.04, .80, .38), (.6, 3.06, .82, .42), (-.6, 3.02, .78, .40), (-1.6, 2.88, .62, .34), (-2.6, 2.70, .36, .22), (-3.3, 2.62, .12, .10)]
    p.add(skin([[(x, w * math.copysign(abs(math.cos(a)) ** .75, math.cos(a)), z + h * math.copysign(abs(math.sin(a)) ** .75, math.sin(a))) for a in (2 * math.pi * i / 24 for i in range(24))] for x, z, w, h in E], True, True, True), OLIVE)
    for s in (1, -1):
        p.lathe([(.25, -.12), (.275, .02), (.255, .05), (.215, .03), (.20, -.10), (0, -.10)], IRON, (2.24, s * .40, 3.02), ALONG_X, 22)
        p.lathe([(.10, -.10), (.07, .02), (0, .07)], STEEL, (2.22, s * .40, 3.02), ALONG_X, 14)
        p.m, was = p.m @ T((-1.05, s * .62, 3.12)) @ RZ(180 - s * 28), p.m
        p.lathe([(.17, -.3), (.18, .25), (.165, .26), (.15, .0), (0, -.02)], RUST, rot=ALONG_X, sides=18)
        p.m = was
        for x in (1.55, .35, -.85):
            q = curve(E, x)
            arc = lambda x_: [(x_, s * q[1] * math.copysign(abs(math.cos(a)) ** .75, 1), q[0] + q[2] * math.copysign(abs(math.sin(a)) ** .75, math.sin(a))) for a in (math.radians(b) for b in range(-10, 91, 5))]      # noqa: E731
            p.line(arc(x), .012)
            p.rivets(arc(x + .05))
        p.decal((.26, s * .815, 3.05), (-s, 0, 0), (0, 0, 1), .62, .155, "step", off=.03)
    # mast fairing, exhaust soot is in the paint; tail: fin, stabilizer, gear box, skid
    p.lathe([(.50, 0), (.42, .10), (.24, .20), (.18, .30)], OLIVE, (.9, 0, 3.36), ALONG_Z, 20)
    def wing(root, tip, t0, t1, look=OLIVE):
        """thin profile between two chords (leading edge, trailing edge)"""
        rows = []
        for k in (0, .5, .96, 1):
            a, b = Vector(root[0]).lerp(Vector(tip[0]), k), Vector(root[1]).lerp(Vector(tip[1]), k)
            t = (t0 + (t1 - t0) * k) * (1 if k < 1 else .4)
            nn = (b - a).cross(Vector(tip[0]) - Vector(root[0])).normalized()
            r = []
            for i in range(9):
                u = (i / 8) ** 1.4
                r.append(a.lerp(b, u) + nn * t * (2.6 * math.sqrt(u) * (1 - u) + .04))
            rows.append(r + [a.lerp(b, (i / 8) ** 1.4) - nn * t * (2.6 * math.sqrt((i / 8) ** 1.4) * (1 - (i / 8) ** 1.4) + .04) for i in range(7, 0, -1)])
        p.add(skin(rows, True, True, True), look)
    wing(((-6.35, 0, 2.70), (-7.60, 0, 2.60)), ((-7.45, 0, 4.15), (-8.05, 0, 4.15)), .10, .06)
    wing(((-6.7, 0, 2.55), (-7.4, 0, 2.55)), ((-7.2, 0, 1.70), (-7.55, 0, 1.70)), .06, .04)
    p.tube(bend([(-7.2, 0, 1.75), (-7.35, 0, 1.45), (-7.75, 0, 1.55)], .08, 3), .022, STEEL, 6)
    for s in (1, -1):
        wing(((-6.2, s * .15, 2.62), (-6.95, s * .15, 2.62)), ((-6.45, s * 1.45, 2.66), (-6.95, s * 1.45, 2.66)), .05, .03)
        p.decal((-6.72, s * 1.05, 2.70), (0, -1, 0), (1, 0, 0), .5, .34, "check", off=.012)
    p.wrap(lambda u, v: Vector((-7.15 - .22 * v * 1.0 + (.62 * (u - .5)), -.105 + .03 * v, 2.98 + .62 * v)), "emblem", 3, 3)
    p.wrap(lambda u, v: Vector((-7.15 - .22 * v * 1.0 - (.62 * (u - .5)), .105 - .03 * v, 2.98 + .62 * v)), "emblem", 3, 3)
    p.lathe([(.13, -.10), (.15, .05), (.09, .30), (.06, .34)], OLIVE_IN, (-7.55, -.06, 3.55), RZ(180), 14)
    p.lamp((-7.75, 0, 4.17), (0, 0, 1), .045, "tail", BLACK, .006, .03, 10)
    # aerials, winch over the right door, covers with red ribbons on the intakes' bars, chocks
    for x, h in ((-2.9, .28), (-4.6, .22)):
        z = curve(F, x)[0] + curve(F, x)[2]
        p.hull([(x, -.015, z - .02), (x - .22, -.015, z - .02), (x - .22, .015, z - .02), (x, .015, z - .02), (x - .14, -.006, z + h), (x - .24, -.006, z + h), (x - .24, .006, z + h), (x - .14, .006, z + h)], CREAM, .004)
    p.tube([(-1.9, .5, 2.9), (-6.6, .18, 2.95)], .004, STEEL, 4)
    p.tube(bend([(1.35, -1.05, 2.72), (1.35, -1.52, 2.78), (1.15, -1.55, 2.76)], .1, 3), .035, OLIVE_IN, 8)
    p.lathe([(.10, -.16), (.12, -.14), (.12, .14), (.10, .16)], DARK, (1.35, -1.36, 2.70), sides=14)
    for s in (1, -1):
        for d in (-.36, .36):
            p.hull([(-.60 + d - .09, s * 1.60 - .16, 0), (-.60 + d + .09, s * 1.60 - .16, 0), (-.60 + d + .09, s * 1.60 + .16, 0), (-.60 + d - .09, s * 1.60 + .16, 0), (-.60 + d - .02, s * 1.60 - .15, .13), (-.60 + d + .02, s * 1.60 - .15, .13), (-.60 + d + .02, s * 1.60 + .15, .13), (-.60 + d - .02, s * 1.60 + .15, .13)], YELLOW, .006)
        p.tube([(-.96, s * 1.76, .06), (-.24, s * 1.76, .06)], .008, ROPE, 4)


def rotor(p):
    """origin in the hub; blades 45 degrees off the axis"""
    p.lathe([(.12, -.42), (.12, -.10), (.22, -.08), (.24, .06), (.14, .10), (.12, .20), (0, .22)], IRON, rot=ALONG_Z, sides=18)
    p.lathe([(.27, -.36), (.30, -.33), (.30, -.29), (.20, -.26)], STEEL, rot=ALONG_Z, sides=20)
    was = p.m
    for a in (45, 135, 225, 315):
        p.m = was @ RZ(a)
        p.box(.10, .62, -.07, .07, -.045, .045, IRON, .014)
        p.lathe([(.075, -.12), (.085, -.10), (.085, .10), (.075, .12)], IRON, (.42, 0, 0), ALONG_Z, 12)
        p.tube([(.27, .02, -.30), (.52, .16, -.04)], .015, STEEL, 6)
        p.tube([(.25, -.12, .02), (.75, -.20, .02)], .028, STEEL, 7)
        rows = []
        for i in range(17):
            r = .55 + 5.85 * i / 16
            c = .10 + .32 * K.sstep(.55, 1.15, r)
            t = .030 if r > 1.0 else .04
            z = -.46 * ((r - .5) / 5.9) ** 2.1
            tw = math.radians(6 - 8 * r / 6.4)
            pr = [(.26, 0), (.18, .75), (.02, 1.0), (-.30, .55), (-.74, 0), (-.30, -.35), (.02, -.55), (.18, -.5)]
            rows.append([(r, c * y * math.cos(tw) - t * h * math.sin(tw), z + c * y * math.sin(tw) + t * h * math.cos(tw)) for y, h in pr])
        bl = L((.040, .042, .036), .7, chip=.45)
        p.add(skin(rows, True, True, True), lambda c, n: YELLOW.but(chip=.3) if c.x > 6.02 else bl)
    p.m = was


def tail_rotor(p):
    """turns about y"""
    p.lathe([(.10, -.10), (.12, .0), (.10, .08), (0, .12)], IRON, rot=RZ(180), sides=14)
    was = p.m
    for a in range(4):
        p.m = was @ RY(90 * a + 20)
        p.box(.05, .30, -.02, .02, -.03, .03, IRON, .006)
        p.hull([(.24, -.012, -.09), (1.12, -.004, -.10), (1.12, -.012, .09), (.24, -.03, .10), (.24, .012, -.09), (1.12, .004, -.10), (1.12, .002, .09), (.24, -.006, .10)], L((.040, .042, .036), .7, chip=.45), .003)
        p.hull([(1.00, -.010, -.105), (1.15, -.008, -.105), (1.15, -.016, .095), (1.00, -.018, .095), (1.00, .010, -.105), (1.15, .008, -.105), (1.15, .006, .095), (1.00, .006, .095)], RED, .003)
    p.m = was
