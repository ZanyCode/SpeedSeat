"""What the pilot of the Eurofighter sees of himself: right hand closed round the stick, left hand on the throttle, sleeves, legs with
anti-g trousers. Hands: MakeHuman (CC0), closed round a rod by build_crew.py; sleeve and leg: cloth simulated over the limb.

Run:  blender -b -P Tools/build_eurofighter_pilot.py -- [--look]     (then make_eurofighter_panel.py and build_eurofighter_cockpit.py)
Writes Tools/out/eurofighter/pilot.npz: meshes (points in metres, faces, texture points in 0..1 of their region) and pictures of the regions
glove, leg, sleeve of the cockpit atlas (colour, normal, roughness).
"""
import math
import os
import pickle
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eurofighter_layout as L  # noqa: E402

OUT = os.path.join(HERE, "out", "eurofighter")
RES = {}
rng = np.random.default_rng(4)


def noise(h, w, lo, hi, seed, ax=1.0):
    f = np.fft.rfft2(np.random.default_rng(seed).standard_normal((h, w)))
    r = np.hypot(np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None, :] * ax)
    n = np.fft.irfft2(f * np.exp(-(r * lo) ** 2 * 2) * (1 - np.exp(-(r * hi) ** 2 * 2)), s=(h, w))
    return n / n.std()


def blur(a, s, wrap=True):
    """gaussian, the first axis along the limb (clamped), the second round it"""
    n = int(3 * s) + 1
    k = np.exp(-(np.arange(-n, n + 1) / s) ** 2 / 2)
    k /= k.sum()
    for ax in (0, 1):
        q = np.pad(a, [(n, n) if i == ax else (0, 0) for i in range(a.ndim)], mode="wrap" if ax and wrap else "edge")
        a = np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), ax, q)
    return a


# ------------------------------------------------------------------ hands ---
# the grasp solver of build_crew.py as it was with MakeHuman bodies; later versions of that file use other figures
src = subprocess.run(["git", "show", "2640d2e:flightsim-unreal/Tools/build_crew.py"], cwd=HERE, capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
assert src.rstrip().endswith("main()")
crew = {"__name__": "crew", "__file__": os.path.join(HERE, "build_crew.py")}
argv, sys.argv = sys.argv, ["x"]
exec(compile(src.rstrip()[:-6], "build_crew.py", "exec"), crew)
sys.argv = argv
real = crew["H"].MH.Rig.__init__


def init(self, V):
    real(self, V)
    crew["RIG"][:] = [self]


crew["H"].MH.Rig.__init__ = init


def hand(name, rod, oblique, thumb, more=None):
    """right hand round a straight rod: X fingers, Y along the rod towards the thumb, Z out of the back of the hand"""
    keep = {}

    def pose(p):
        r = p.r
        best = min((crew["_grasp"](r, rod, o, x, d, 2, 4.0, thumb) for o in oblique for x in (-.018, -.010, -.002) for d in (.0125, .0165)), key=lambda q: q[0])
        keep["m"] = crew["_grasp"](r, rod, *best[1:], 1, 4.0, thumb)[4]
        if more:
            more(r)
        p.place = {}
        keep["r"] = r
    spec = dict(crew["CREW"]["arms"], pose=pose, Pose=crew["PF"].Pose, props=None, wear=[], part={"Hand": lambda c, k: k == "body" and c[1] < 0 and (crew["arm_at"](crew["RIG"][0], c) or 0) > 1.62})
    P = crew["H"].Person(name, spec, True)
    ob = next(o for o, k, _ in P.obs if k == "body")
    r = keep["r"]
    me = ob.data
    n = len(me.vertices)
    now = np.array([tuple(v.co) for v in me.vertices])
    used = sorted({i for p in me.polygons for i in p.vertices})
    M = keep["m"] @ r.m("wrist.R").inverted() if False else keep["m"]
    # the arm rests, so the hand stands where it was measured: rest pose -> rod
    # rest points of the same corners: found through the binding of the figure
    rest, W = P.bind[ob.name]
    lo = P.rig.move
    P0 = P.rig.skin(rest, W, P.M) if len(rest) != n else None
    pts = np.array(rest)[used] if len(rest) == n else None
    if pts is None:
        from mathutils.kdtree import KDTree
        kd = KDTree(len(P0))
        for i, q in enumerate(P0):
            kd.insert(Vector(q) if False else Vector(np.asarray(q)), i)
        kd.balance()
        pts = np.array([rest[kd.find(Vector(now[i]) - Vector((0, 0, 0)))[1]] for i in used])
    at = {i: j for j, i in enumerate(used)}
    F, T = [], []
    uv = me.uv_layers[0].data
    for p in me.polygons:
        F.append([at[i] for i in p.vertices])
        T.append([tuple(uv[i].uv) for i in p.loop_indices])
    q = np.array([tuple(M @ (Vector(now[i]) - lo)) for i in used])
    J = {k: np.array(r.joint(k)) for k in ["wrist.R", "lowerarm01.R"] + [f"finger{i}-{j}.R" for i in range(1, 6) for j in range(1, 4)]}
    J.update({f"finger{i}-4.R": np.array(r.joint(f"finger{i}-3.R", "tail")) for i in range(1, 6)})
    B = np.array(r.hand_frame("R"))
    print("HAND", name, len(used), "points", len(F), "faces", np.round(q.min(0), 3), np.round(q.max(0), 3), "wrist", [round(v, 3) for v in M @ r.joint("wrist.R")], "elbow", [round(v, 3) for v in M @ r.joint("lowerarm01.R")], flush=True)
    return q, pts, F, T, J, B, [np.array(M @ r.joint(k)) for k in ("wrist.R", "lowerarm01.R")]


CACHE = os.path.join(OUT, "pilot_hands.pkl")                               # closing the fingers takes three minutes
HANDS = pickle.load(open(CACHE, "rb")) if os.path.exists(CACHE) and "--fresh" not in sys.argv else {"stick": hand("stick", .0205, (10, 18, 26), (50, .010, .85)), "throttle": hand("throttle", .0265, (4, 10), (95, .010, .45))}


pickle.dump(HANDS, open(CACHE, "wb"))


def smooth_nails(q, pts, F, J):
    """a glove hides nails and fine wrinkles: smoothed, a little thicker, more at the tips"""
    nb = [set() for _ in q]
    for f in F:
        for a, b in zip(f, f[1:] + f[:1]):
            nb[a].add(b)
            nb[b].add(a)
    tip = np.min([np.linalg.norm(pts - J[f"finger{i}-4.R"], axis=1) for i in range(1, 6)], 0)
    w = np.clip(1 - tip / .030, 0, 1)
    p = q.copy()
    for _ in range(4):
        avg = np.array([p[list(n)].mean(0) if n else p[i] for i, n in enumerate(nb)])
        p += (avg - p) * (.10 + .45 * w)[:, None]
    no = np.zeros_like(p)
    for f in F:
        n = np.cross(p[f[1]] - p[f[0]], p[f[2]] - p[f[0]])
        for i in f:
            no[i] += n
    no /= np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-12)
    return p + no * (.0008 + .0010 * w)[:, None]


x0, y0, gw, gh = L.REG["glove"]
# the hand (one island, back and palm) fills the region, the cuff gets a strip at its right edge
ISL = [[np.array([t for f in HANDS["stick"][3] for t in f if (sum(k[0] for k in f) / len(f) > .3) == c]) for c in (False, True)][q] for q in (0, 1)]
BOX = [(i.min(0), i.max(0)) for i in ISL]


def fit(t, cuff):
    lo, hi = BOX[cuff]
    q = (np.asarray(t) - lo) / (hi - lo)
    return np.array([.90 + .095 * q[0] if cuff else .005 + .885 * q[0], .005 + .99 * q[1]])


def fits(f):
    c = int(sum(k[0] for k in f) / len(f) > .3)
    return [fit(k, c) for k in f]


print("GLOVE texture areas", BOX)
meshes = {}
for nm, (q, pts, F, T, J, B, arm) in HANDS.items():
    q = smooth_nails(q, pts, F, J)
    ax = (arm[1] - arm[0]) / np.linalg.norm(arm[1] - arm[0])
    keep = [i for i, f in enumerate(F) if ((q[f] - arm[0]) @ ax).max() < .034]                                          # the rest is hidden by the sleeve
    used = sorted({i for j in keep for i in F[j]})
    at = {i: j for j, i in enumerate(used)}
    meshes[nm] = (q[used], [[at[i] for i in F[j]] for j in keep], [[tuple(t) for t in fits(T[j])] for j in keep], arm)
# the picture: every texel knows its place on the resting hand
q, pts, F, T, J, B, _ = HANDS["stick"]
pos = np.zeros((gh, gw, 3), np.float32)
nor = np.zeros((gh, gw, 3), np.float32)
hit = np.zeros((gh, gw), bool)
vn = np.zeros_like(pts)
for f in F:
    n = np.cross(pts[f[1]] - pts[f[0]], pts[f[2]] - pts[f[0]])
    for i in f:
        vn[i] += n
vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
for f, t in zip(F, T):
    uv = [k * (gw, gh) for k in fits(t)]
    for j in range(1, len(f) - 1):
        a, b, c = (np.array(uv[i]) for i in (0, j, j + 1))
        fx, fy = (int(max(0, math.floor(min(a[i], b[i], c[i])) - 2)) for i in (0, 1))
        tx, ty = int(min(gw - 1, math.ceil(max(a[0], b[0], c[0])) + 2)), int(min(gh - 1, math.ceil(max(a[1], b[1], c[1])) + 2))
        X, Y = np.meshgrid(np.arange(fx, tx + 1) + .5, np.arange(fy, ty + 1) + .5)
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9:
            continue
        w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / det
        w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / det
        w0 = 1 - w1 - w2
        ins = (w0 > -.001) & (w1 > -.001) & (w2 > -.001)
        near = (w0 > -.6) & (w1 > -.6) & (w2 > -.6)
        s = np.s_[gh - 1 - ty:gh - fy, fx:tx + 1]
        put = (ins | (near & ~hit[s][::-1]))
        for A, V in ((pos, pts), (nor, vn)):
            v = V[f[0]] * w0[..., None] + V[f[j]] * w1[..., None] + V[f[j + 1]] * w2[..., None]
            A[s][::-1][put] = v[put]
        hit[s][::-1][ins] = True
loc = (pos - (J["finger2-1.R"] + J["finger5-1.R"]) / 2) @ B          # x along the fingers, y towards the thumb, z back of the hand
nl = nor @ B
dist = np.full((gh, gw), 9.0)
fin, t_, off = np.zeros((gh, gw), int), np.zeros((gh, gw)), np.zeros((gh, gw, 3))
for i in range(1, 6):
    for j in range(1, 4):
        a, b = J[f"finger{i}-{j}.R"], J[f"finger{i}-{j + 1}.R"]
        s = np.clip((pos - a) @ (b - a) / ((b - a) @ (b - a)), 0 if j > 1 else -.6, 1 if j < 3 else 1.6)
        v = pos - (a + s[..., None] * (b - a))
        d = np.linalg.norm(v, axis=-1)
        m = d < dist
        dist[m], fin[m], t_[m], off[m] = d[m], i, (j - 1 + s)[m], v[m]
onf = (t_ > .15) | (fin == 1)
side = np.where(fin == 1, nl[..., 1] * .6 + nl[..., 2] * .4, nl[..., 1])                     # the sides of a finger carry its seams
palm = np.clip(-nl[..., 2] * 3 + .3, 0, 1)
hgt = np.zeros((gh, gw))                                                              # millimetres
mm = float(np.median(np.linalg.norm(np.diff(pos, axis=1), axis=-1)[:, :900][(hit[:, 1:] & hit[:, :-1])[:, :900]])) * 1000
print("GLOVE", round(1 / mm, 2), "px per mm")
line = lambda d, w: np.exp(-(d / w) ** 2)      # noqa: E731
seam = np.zeros((gh, gw))
lateral = np.where(onf & (fin > 1), np.abs(nl[..., 2]), 9)                              # where back and palm of a finger meet
seam = np.maximum(seam, line(lateral, .10) * onf)
X, Y, Z = loc[..., 0] * 1000, loc[..., 1] * 1000, loc[..., 2] * 1000
back = np.clip(nl[..., 2] * 3 - .3, 0, 1)
tuck = sum(line(Y - y * (1 + X / 260), 1.6) for y in (-21, 0, 21)) * back * np.clip((-12 - X) / 5, 0, 1) * np.clip((X + 60) / 5, 0, 1)      # three tucks on the back of the hand
seam = np.maximum(seam, .45 * tuck)
wrist = float(((J["wrist.R"] - (J["finger2-1.R"] + J["finger5-1.R"]) / 2) @ B)[0]) * 1000
elastic = np.clip(1 - np.abs(X - wrist - 4) / 9, 0, 1) ** .5
hem = line(X - wrist + 34, 1.0)
hgt += -.55 * seam + .28 * np.clip(line(np.abs(lateral) - .24, .10) * onf, 0, 1)
crease = np.zeros((gh, gw))
for k, amp in ((1, .55), (2, .45)):                                                    # knuckles: bundles of cross creases on the back, single ones inside
    for o, a in ((-.17, .5), (-.09, .8), (0, 1), (.08, .8), (.16, .5)):
        crease += amp * a * line(t_ - k - o - .02 * np.sin(off[..., 1] * 900 + k * 2), .022) * (.35 + .65 * back) * (fin > 0) * onf
crease += .30 * line(((t_ * 1.0) % 1.0) - .55, .03) * back * onf
hgt += -.42 * crease + .22 * np.sin(X * 2 * math.pi / 3.2) * elastic - .5 * hem
sage, leath = np.array([.222, .230, .200]), np.array([.300, .290, .262])
base = sage * (1 - palm[..., None]) + leath * palm[..., None]
lum = 1 + .025 * noise(gh, gw, 40, 200, 5) + .02 * noise(gh, gw, 1, 4, 6) - .30 * np.clip(seam, 0, 1) - .20 * np.clip(crease, 0, 1) - .10 * elastic - .35 * hem
st = (np.sin(t_ * 90) > 0) * line(np.abs(lateral) - .22, .05) * onf
lum += .10 * np.clip(st, 0, 1)
wear = np.clip(line(t_ - 1, .16) * back + line(t_ - 3, .3), 0, 1) * onf
col = base * lum[..., None] * (1 + .10 * wear[..., None])


def normals(hg, mmpp):
    dy, dx = np.gradient(hg / mmpp)
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


RES["glove_c"], RES["glove_n"], RES["glove_r"] = np.clip(col, 0, 1), normals(blur(hgt, .7, False), mm), np.clip(.86 - .22 * palm - .06 * wear, 0, 1)


# ------------------------------------------------------------------ cloth over a limb ---
def path(pts, n):
    pts = [Vector(p) for p in pts]
    pts = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(1, len(pts) - 2):
        a, b, c, d = pts[i - 1:i + 3]
        for j in range(40):
            t = j / 40
            out.append(((b * 2) + (c - a) * t + (a * 2 - b * 5 + c * 4 - d) * t * t + (b * 3 - a - c * 3 + d) * t**3) * .5)
    out.append(pts[-2])
    out = np.array(out)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    g = np.linspace(0, s[-1], n)
    return np.stack([np.interp(g, s, out[:, i]) for i in range(3)], 1), s[-1]


def tube(p, rad, m, up):
    """rings of points; the angle runs from below (0) over the left to the top (0.5)"""
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    u = np.asarray(up, float) - t * (t @ np.asarray(up, float))[:, None]
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    s = np.cross(u, t)
    a = 2 * math.pi * np.arange(m) / m
    return p[:, None] + rad[:, None, None] * (-np.cos(a)[None, :, None] * u[:, None] + np.sin(a)[None, :, None] * s[:, None])


def grid_object(name, P):
    n, m = P.shape[:2]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in P.reshape(-1, 3)], [], [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n - 1) for j in range(m)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def cloth(name, *a):
    keep = os.path.join(OUT, f"pilot_{name}.pkl")
    key = repr(a) + src_cloth
    if os.path.exists(keep):
        k, r = pickle.load(open(keep, "rb"))
        if k == key:
            return r
    r = simulate(name, *a)
    pickle.dump((key, r), open(keep, "wb"))
    return r


src_cloth = "1"                                        # count up when simulate() changes


def simulate(name, pts, rads, up, n, m, longer, wider, frames=46, grav=1.0):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    p, ln = path(pts, n)
    rad = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(rads)), rads)
    body = grid_object("Limb", tube(p, rad, 48, up))
    body.modifiers.new("Collision", "COLLISION")
    body.collision.thickness_outer = .003
    body.collision.cloth_friction = 12
    jit = 1 + .012 * noise(n, m, 7, 26, 11)
    P = tube(p, rad + .010, m, up)
    c = P.mean(1, keepdims=True)
    P = c + (P - c) * jit[..., None]
    ob = grid_object("Cloth", P)
    ob.shape_key_add(name="Basis")
    rk = ob.shape_key_add(name="Rest")
    straight = tube(np.stack([np.linspace(0, ln * longer, n), np.zeros(n), np.zeros(n)], 1), (rad + .010) * wider, m, (0, 0, 1))
    rk.data.foreach_set("co", straight.ravel())
    rk.value = 0
    g = ob.vertex_groups.new(name="Pin")
    g.add([i * m + j for i in (0, 1, n - 2, n - 1) for j in range(m)], 1.0, "REPLACE")
    mod = ob.modifiers.new("Cloth", "CLOTH")
    s = mod.settings
    s.quality, s.mass, s.air_damping = 8, .25, 4
    s.tension_stiffness = s.compression_stiffness = 25
    s.shear_stiffness, s.bending_stiffness = 6, 5.0
    s.vertex_group_mass = "Pin"
    s.rest_shape_key = rk
    s.effector_weights.gravity = grav
    mod.collision_settings.distance_min = .002
    mod.collision_settings.collision_quality = 3
    mod.point_cache.frame_end = frames
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, frames
    for f in range(1, frames + 1):
        sc.frame_set(f)
    e = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    R = np.array([tuple(v.co) for v in e.data.vertices]).reshape(n, m, 3)
    print("CLOTH", name, "length", round(ln, 3), "moved", np.round(np.abs(R - P).max(), 3), flush=True)
    return R, ln


def grid_normal(P, wrap=True):
    a = np.gradient(P, axis=0)
    q = np.concatenate([P[:, -1:], P, P[:, :1]], 1)
    b = (q[:, 2:] - q[:, :-2]) / 2
    n = np.cross(b, a)
    return n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12), a, b


def resize(a, h, w):
    """(n, m round, ...) -> picture of h x w; the round axis wraps, the picture repeats its first column"""
    n, m = a.shape[:2]
    a = np.concatenate([a, a[:, :1]], 1)
    y, x = (np.arange(h) + .5) / h * (n - 1), (np.arange(w) + .5) / w * m
    i, j = np.minimum(y.astype(int), n - 2), np.minimum(x.astype(int), m - 1)
    fy, fx = (y - i).reshape(-1, 1, *([1] * (a.ndim - 2))), (x - j).reshape(1, -1, *([1] * (a.ndim - 2)))
    A = a[i] * (1 - fy) + a[i + 1] * fy
    return A[:, j] * (1 - fx) + A[:, j + 1] * fx


def bake(name, R, kn, km):
    """low mesh from the simulated one, its folds as normal map in the axes of the low mesh"""
    n, m = R.shape[:2]
    low = blur(R, 1.3)
    ii = np.round(np.linspace(0, n - 1, kn + 1)).astype(int)
    jj = np.arange(0, m, m // km)
    Lw = low[ii][:, jj]
    # the low surface, refined again to the high grid
    fi = np.interp(np.arange(n), ii, np.arange(kn + 1))
    a = np.minimum(fi.astype(int), kn - 1)
    La = Lw[a] * (1 - (fi - a))[:, None, None] + Lw[a + 1] * (fi - a)[:, None, None]
    fj = np.arange(m) * km / m
    b = fj.astype(int)
    Lf = La[:, b] * (1 - (fj - b))[None, :, None] + La[:, (b + 1) % km] * (fj - b)[None, :, None]
    nh, _, _ = grid_normal(R)
    nlw, ta, tb = grid_normal(blur(Lf, 5.0))
    tu = tb / np.linalg.norm(tb, axis=-1, keepdims=True)
    tv = np.cross(nlw, tu)
    tv *= np.sign((tv * ta).sum(-1, keepdims=True))
    x, y0_, w, h = L.REG[name]
    T = np.stack([(nh * tu).sum(-1), (nh * tv).sum(-1), np.clip((nh * nlw).sum(-1), .15, 1)], -1)
    d = ((R - blur(R, 4.0)) * nlw).sum(-1) * 1000                       # millimetres above the smoothed cloth
    F, UV = [], []
    for i in range(kn):
        for j in range(km):
            F.append([i * km + j, i * km + (j + 1) % km, (i + 1) * km + (j + 1) % km, (i + 1) * km + j])
            v0, v1 = ii[i] / (n - 1), ii[i + 1] / (n - 1)
            UV.append([(j / km, 1 - v0), ((j + 1) / km, 1 - v0), ((j + 1) / km, 1 - v1), (j / km, 1 - v1)])
    nn, _, _ = grid_normal(low)
    if (nn * (low - low.mean(1, keepdims=True))).sum() < 0:
        print("turned", name)
    T[..., :2] *= 1.7                                                   # cotton creases deeper than the simulated sheet
    return Lw.reshape(-1, 3), F, UV, resize(T, h, w), resize(d[..., None], h, w)[..., 0] * 1.7


def creases(h, w, mmx, mmy, seed, lean=.35, long_=95, wide=13):
    """drag folds of a worn suit: long ridges that lean to one side and die out, millimetres"""
    H = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    out = np.zeros((h, w), np.float32)
    for _ in range(int(h * mmy * w * mmx / 2600)):
        cx, cy, a = H.uniform(0, w), H.uniform(0, h), H.choice((-1, 1)) * H.normal(lean, .22)
        X, Y = ((xx - cx + w / 2) % w - w / 2) * mmx, (yy - cy) * mmy
        u, v = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a)
        ln, wd = long_ * H.uniform(.4, 1.1), wide * H.uniform(.55, 1.3)
        v = v + u * u / (ln * 6) * H.choice((-1, 1))
        out += H.uniform(.5, 1.0) * wd * .27 * np.exp(-(u / ln) ** 2 * 2.2) * np.exp(-(v / wd) ** 2 * 2.5) * (1 - .4 * (v / wd) * (np.abs(v) < wd))
    return out - blur(out[::4, ::4], 12).repeat(4, 0).repeat(4, 1)[:h, :w]


def paint(name, T, d, base, height, mmx, mmy, rough=.90):
    """cloth colour + fine height (mm) on top of the folds"""
    h, w = d.shape
    weave = np.sin(np.arange(w) * math.pi / 1.5)[None, :] * np.sin(np.arange(h) * math.pi / 1.5)[:, None]
    dy, dx = np.gradient(blur(height, .7) + .012 * weave)
    n = T.copy()
    n[..., 0] -= dx / mmx
    n[..., 1] -= dy / mmy
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    k = 1 + .15 * np.clip(d / 3, -2.0, 1.0) + .02 * noise(h, w, 1, 3, 31) + .025 * noise(h, w, 60, 400, 32)
    RES[name + "_c"], RES[name + "_n"], RES[name + "_r"] = np.clip(base * k[..., None], 0, 1), n, np.zeros((h, w)) + rough


E_ = lambda f, r, u: (L.EYE[0] + f, L.EYE[1] - r, L.EYE[2] + u)      # noqa: E731
# left leg: hip, thigh, knee, shin (right leg = mirrored)
R, ln = cloth("leg", [E_(-.02, -.105, -.600), E_(.20, -.140, -.575), E_(.42, -.180, -.570), E_(.505, -.190, -.625), E_(.62, -.198, -.76), E_(.80, -.205, -.92)], [.082, .077, .068, .064, .058, .054, .046], (0, 0, 1), 200, 128, 1.17, 1.16)
V, F, UV, T, d = bake("leg", R, 34, 16)
meshes["leg"] = (V, F, UV, None)
x, y, w, h = L.REG["leg"]
mmx, mmy = 2 * math.pi * 75 / w, ln * 1000 / h
yy, xx = np.mgrid[0:h, 0:w].astype(float)
u, v = xx / w, yy / h * ln * 1000                                          # v: millimetres from the hip
arc = lambda c: ((u - c + .5) % 1 - .5) * 2 * math.pi * 75      # noqa: E731
olive, gsuit = np.array([.262, .278, .196]), np.array([.205, .222, .162])
knee = np.hypot((arc(.5)) / 62, (v - 500) / 82) < 1                         # the trousers are cut out over the knee
edge = np.abs(np.hypot(arc(.5) / 62, (v - 500) / 82) - 1) * 70
gs = (v > 70) & ~knee
base = np.where(gs[..., None], gsuit, olive)
hg = np.where(gs, .9, 0.0)
stitch = lambda d_, s: line(d_, .6) * (np.sin(s * 2 * math.pi / 4.5) > -.2)      # noqa: E731
lum = 1 - .35 * line(edge, 1.6) + .12 * (edge < 9) * gs
for q in (5, 9):
    lum += .22 * stitch(edge - q, arc(.5) + v) * gs
zi = arc(.20)                                                             # long zip on the inner side
lum -= .55 * (np.abs(zi) < 3.2) * gs
teeth = (np.abs(zi) < 2.6) * (np.sin(v * 2 * math.pi / 3.0) > 0) * gs
hg += .6 * teeth - .8 * line(np.abs(zi) - 8, 1) * gs
base = np.where((teeth > 0)[..., None], np.array([.52, .50, .44]), base)
lum += .16 * stitch(np.abs(zi) - 11, v) * gs
la = arc(.80)                                                             # lacing on the outer side
cord = np.minimum(np.abs(la - 13 * (2 * np.abs((v / 28) % 1 - .5) * 2 - 1)), np.abs(la + 13 * (2 * np.abs((v / 28) % 1 - .5) * 2 - 1)))
lac = (np.abs(la) < 15) & gs
lum -= .30 * ((np.abs(la) < 11) & gs)
hg += 1.4 * line(cord, 1.5) * lac
lum += .55 * line(cord, 1.4) * lac
pk = (np.abs(arc(.63)) < 48) & (np.abs(v - 250) < 85) & gs                     # thigh pocket with its flap
pe = np.minimum(48 - np.abs(arc(.63)), 85 - np.abs(v - 250))
hg += np.where(pk, 1.3 * np.clip(pe / 3, 0, 1), 0)
lum += np.where(pk, -.30 * line(pe, 1.5) + .20 * stitch(pe - 5, arc(.63) + v), 0)
fl = pk & (v < 205)
hg += np.where(fl, 1.0 * np.clip((205 - v) / 2, 0, 1), 0)
lum += np.where(pk, -.45 * line(v - 206, 2.0), 0)
for s in (150, 390, 600):                                                 # cross seams of the air bladders
    hg -= .9 * line(v - s, 1.6) * gs
    lum += gs * (.15 * stitch(v - s - 5, arc(.5)) - .25 * line(v - s, 1.3))
cr = creases(h, w, mmx, mmy, 7) * (.35 + .65 * np.clip(np.abs(v - 480) / 130, 0, 1)) * np.clip(edge / 12, .35, 1)      # tight over the knee
hg, d = hg + cr, d + 1.6 * cr
paint("leg", T, d, base * lum[..., None], hg, mmx, mmy)

R, ln = cloth("sleeve", [(0, 0, 0), (-.10, 0, .001), (-.20, 0, .004), (-.33, 0, .012)], [.0345, .040, .046, .050, .052], (0, 0, 1), 130, 112, 1.24, 1.16, 46, .6)
V, F, UV, T, d = bake("sleeve", R, 22, 16)
meshes["sleeve"] = (V, F, UV, None)
x, y, w, h = L.REG["sleeve"]
mmx, mmy = 2 * math.pi * 46 / w, ln * 1000 / h
yy, xx = np.mgrid[0:h, 0:w].astype(float)
v = yy / h * ln * 1000
ar = ((xx / w - .5 + .5) % 1 - .5) * 2 * math.pi * 46
lum = np.ones((h, w))
hg = np.where(v < 26, 1.0, 0.0)                                            # cuff with its velcro tab, long seam below
lum += -.35 * line(v - 27, 1.5) + .20 * stitch(v - 22, ar) + .20 * stitch(v - 4, ar)
tb_ = (np.abs(ar) < 26) & (v < 22) & (v > 4)
hg += np.where(tb_, 1.2, 0)
lum += np.where(tb_, -.12, 0)
sm = ((xx / w - .02 + .5) % 1 - .5) * 2 * math.pi * 46
hg -= .8 * line(sm, 1.2)
lum += .18 * stitch(np.abs(sm) - 4, v) - .25 * line(sm, 1.1)
cr = creases(h, w, mmx, mmy, 8, .5, 60, 11) * np.clip((v - 34) / 25, 0, 1)
hg, d = hg + cr, d + 1.6 * cr
paint("sleeve", T, d, olive * lum[..., None], hg, mmx, mmy)

save = {}
for nm, (V, F, UV, arm) in meshes.items():
    save[nm + "_v"] = np.asarray(V, np.float32)
    save[nm + "_f"] = np.array([list(f) + [-1] * (4 - len(f)) for f in F])
    save[nm + "_t"] = np.array([[tuple(t) for t in f] + [(0, 0)] * (4 - len(f)) for f in UV], np.float32)
    if arm is not None:
        save[nm + "_arm"] = np.array(arm)
np.savez_compressed(os.path.join(OUT, "pilot.npz"), **save, **{k: v.astype(np.float32) for k, v in RES.items()})
print("PILOT_DONE")
