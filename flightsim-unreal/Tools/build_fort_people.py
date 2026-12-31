"""The garrison of Isla Tormenta: Rocketbox avatars (MIT, people_rb.py) in a made-up ochre and olive uniform, equipment made here.

    blender -b -P Tools/build_fort_people.py -- [name,...] [--rough] [--shape] [--bones] [--tables]

Unlike the villagers a figure is ONE mesh in its rest pose. Its bones' matrices for all poses and cycles (fort_people_clips.py) lie in a small
float picture T_<name>_B.exr that the vertex shader reads: 3 pixels per bone, one row per pose, the last pixel is the face (gaze, mouth, lids). So every figure can do everything, all of them
are instances, and a whole new pose costs a few kB.
Mesh: UV0 texture, UV1 and UV2 four times bone + weight, UV3.x number of the piece of equipment (0 always seen, -1 hair that a hat hides),
UV3.y what moves in the face (1, 2 eyeballs, 3, 4 lids, 5 jaw, plus .99 * weight; only in the first LOD).
Writes Tools/out/fort_people/<name>.fbx (+ _lod1..3), T_<name>_C/_N.png, T_<name>_B.exr, <name>.json, and for the game Tools/fort_people.json and
Source/SpeedSeatFlight/FortPeopleClips.inl. Content/Python/import_fort_people.py brings them to /Game/Flight/Fort/People.
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.kdtree import KDTree  # noqa: E402

import build_people as BP  # noqa: E402
import people_figures as PF  # noqa: E402
import people_rb as RB  # noqa: E402
import fort_people_clips as FC  # noqa: E402
import fort_people_gear as FG  # noqa: E402
import fort_people_pack as PK  # noqa: E402
import fort_people_detail as FD  # noqa: E402

sys.modules["build_people"] = BP
OUT = os.environ.get("FORT_PEOPLE_OUT") or os.path.join(HERE, "out", "fort_people")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROUGH = "--rough" in ARGS
C0 = np.array((0.0, 0.0, 1.0))                                 # the bones turn about this point: small numbers in the half floats
LODS = (14000, 4000, 1100, 260)
OCHRE, OLIVE = (.250, .170, .070), (.105, .115, .050)


def rest(p):
    pass


SHORT = PF.SHORT
TAN, SAND, KHAKI, WHITE, NAVY, DRAB = (.33, .22, .095), (.42, .32, .18), (.24, .19, .10), (.60, .58, .52), (.030, .040, .060), (.150, .140, .070)
CAMO = (.197, .146, .064)                                      # the pattern's mean (make_fort_people_textures.MEAN)
GAIN = 2.5
# camo: which parts carry the pattern; gear: what this mesh can wear; looks: what it does wear (one of them per person), boots: colour
# look names are joined by "+"; the first look is the plain one
FIGURES = {
    "soldier_a": {"emblem": (.150, .012), "inner": (.150, .140, .070), "keep_hue": True, "iris": (0.075, 0.11, 0.09), "folds": 0, "what": "Soldat, Feldanzug, langer Ärmel", "body": "Military_Male_05", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.35, -0.35, -0.5), "camo": ("top", "low"),
                  "gear": "tray cap beret helmet headset glasses vest backpack scarf crate mug binoculars".split(),
                  "looks": ["cap", "beret", "helmet+vest", "cap+glasses+scarf", "helmet", "beret+scarf", "cap+backpack", "vest+glasses", "scarf"]},
    "soldier_b": {"iris": (0.06, 0.03, 0.014), "blouse": .165, "what": "Soldat, kurzer Ärmel, Bart", "body": "Male_Adult_11", "head": "Military_Male_02", "bare": SHORT, "dye": ("top", "low"), "face": (1.0, -0.35, 0.7), "top": TAN, "low": CAMO, "camo": ("low",),
                  "gear": "flag sailor tray cap beret helmet glasses vest backpack scarf crate mug rod fork".split(),
                  "looks": ["cap", "helmet+vest+scarf", "beret+glasses", "cap+vest", "helmet+backpack", "cap+scarf", "beret+scarf"]},
    "soldier_c": {"emblem": (.150, .012), "inner": (.36, .275, .135), "keep_hue": True, "folds": 0, "iris": (0.10, 0.13, 0.14), "what": "Soldat, offene Feldjacke", "body": "Military_Male_06", "head": "Military_Male_03", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.5, -0.35, 0.9), "top": CAMO, "low": OLIVE, "camo": ("top",),
                  "gear": "tray cap beret helmet headset glasses vest backpack scarf crate mug clipboard".split(),
                  "looks": ["beret", "cap+glasses", "scarf", "helmet+vest", "cap+backpack+scarf", "headset+glasses", "beret+vest"]},
    "soldier_d": {"head": "Military_Male_04", "iris": (0.055, 0.028, 0.013), "blouse": .165, "folds": 1.4, "what": "Soldat, T-Shirt, kahl geschoren", "body": "Male_Adult_09", "bare": SHORT, "dye": ("top", "low"), "face": (1.5, -0.35, 0.5), "top": DRAB, "low": CAMO, "camo": ("low",), "flatten": ("top",),
                  "gear": "flag sailor tray cap helmet glasses vest scarf crate mug cards fork".split(),
                  "looks": ["", "cap", "glasses", "cap+vest", "scarf+glasses", "helmet+vest"]},
    "soldier_f": {"iris": (0.10, 0.15, 0.19), "under": {6: SAND}, "shirt": ((1, 2, 3, 4), SAND), "what": "Soldatin, Jacke, Cargohose, Stiefel", "body": "Female_Adult_04", "flat": .045, "head": "Military_Female_01", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.9, -0.35, -0.2), "camo": ("low",), "top": KHAKI, "low": CAMO,
                  "gear": "tray cap beret helmet headset glasses vest backpack scarf crate mug binoculars".split(),
                  "looks": ["cap", "beret+scarf", "glasses", "helmet+vest", "beret", "cap+backpack", "scarf+headset"]},
    "soldier_g": {"iris": (0.05, 0.023, 0.011), "blouse": .165, "what": "Soldatin, aufgekrempelte Ärmel", "body": "Female_Adult_01", "head": "Military_Female_02", "bare": ("hand", "forearm", "neck"), "dye": ("top", "low"), "face": (1.5, -0.35, 0.8), "camo": ("top", "low"),
                  "gear": "tray cap beret helmet glasses vest backpack scarf crate mug clipboard fork".split(),
                  "looks": ["beret", "cap+glasses", "vest+cap", "scarf", "helmet+vest", "beret+backpack"]},
    "soldier_h": {"emblem": (.150, .012), "iris": (0.045, 0.021, 0.01), "folds": 0, "keep_hue": True, "inner": (.36, .275, .135), "what": "Soldat, offene Feldjacke, Bart", "body": "Military_Male_06", "head": "Male_Adult_12", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (1.0, -0.35, 0.7), "camo": ("top", "low"),
                  "gear": "flag tray cap beret helmet glasses scarf crate mug".split(),
                  "looks": ["cap", "beret", "", "cap+glasses", "helmet", "beret+scarf"]},
    "soldier_i": {"emblem": (.150, .012), "iris": (0.055, 0.026, 0.012), "folds": 0, "keep_hue": True, "inner": DRAB, "what": "Soldat, Feldjacke zur einfarbigen Hose", "body": "Military_Male_05", "head": "Business_Male_05", "tone": PF.MID, "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.7, -0.35, 0.2), "low": OLIVE, "camo": ("top",),
                  "gear": "flag tray cap beret helmet glasses scarf crate mug".split(),
                  "looks": ["beret", "cap", "", "cap+scarf", "helmet", "beret+glasses"]},
    "mechanic_m": {"iris": (0.05, 0.024, 0.011), "what": "Mechaniker, Overall mit Werkzeuggürtel, eigene Mütze", "body": "Construction_Male_03", "without": ("helmet", "hammer"), "head": "Military_Male_06", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.7, -0.35, 0.9), "no_red": (.16, .20, .26), "top": OLIVE, "low": OLIVE, "camo": (), "oil": 1.0,
                   "gear": "headset glasses wrench mug scarf".split(), "looks": ["", "headset", "scarf", "glasses", "headset+scarf"]},
    "mechanic_f": {"fringe": True, "iris": (0.135, 0.08, 0.032), "what": "Mechanikerin, Trägerhemd", "body": "Sports_Female_02", "head": "Female_Adult_12", "tone": PF.LIGHT, "bare": (*SHORT, "chest"), "dye": ("top", "low"), "face": (1.6, -0.35, 0.4), "top": SAND, "low": OLIVE, "camo": (), "oil": .8,
                   "gear": "sailor tray cap headset glasses wrench mug scarf fork".split(), "looks": ["cap", "headset", "scarf", "cap+scarf", ""]},
    "cook": {"long": 2.0, "iris": (0.05, 0.026, 0.013), "folds": 0, "what": "Köchin", "body": "Chef_Female_01", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (1.2, -0.35, 0.8), "top": WHITE, "low": (.10, .10, .10), "camo": (), "dirt": .35,
             "gear": "tray ladle mug cards pan".split(), "looks": [""]},
    "officer": {"iris": (0.085, 0.125, 0.165), "grey": (.15, .135, .12), "lip": (.16, .15, .14), "what": "Kommandant", "body": "Pilot_Male_03", "without": ("helmet",), "head": "Male_Adult_03", "bare": SHORT, "dye": ("top", "low"), "face": (0.1, -0.35, -0.9), "top": TAN, "low": OLIVE, "camo": (), "dirt": .25, "ribbons": True,
                "gear": "officer glasses moustache binoculars mug clipboard".split(), "looks": ["officer+moustache", "officer+moustache+glasses", "moustache"]},
    "radar": {"iris": (0.105, 0.105, 0.055), "folds": 1.0, "hem": .865, "what": "Radartechnikerin", "body": "Medical_Female_01", "head": "Female_Adult_02", "bare": SHORT, "dye": ("top", "low"), "face": (0.8, -0.35, 0.6), "top": TAN, "low": DRAB, "camo": (), "dirt": .3,
              "gear": "sailor headset glasses badge mug clipboard".split(), "looks": ["headset+badge", "badge", "headset"]},
    "sailor": {"iris": (0.085, 0.14, 0.19), "short": 0.55, "folds": 1.0, "what": "Matrose, Ringelhemd", "body": "Male_Adult_06", "head": "Male_Adult_16", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (1.6, -0.2, 0.9), "top": WHITE, "low": NAVY, "camo": (), "stripes": NAVY, "dirt": .5,
               "gear": "flag tray sailor scarf crate glasses mug cards rod fork".split(), "looks": ["sailor", "sailor+scarf", "scarf", "sailor+glasses"]},
    "sport": {"iris": (0.05, 0.024, 0.011), "tuck": 1.505, "folds": 1.5, "what": "Freiwache: Trägerhemd und kurze Hose", "body": "Sports_Male_04", "head": "Military_Male_01", "bare": (*SHORT, "chest", "leg", "knee"), "dye": ("top", "low"), "face": (1.4, -0.35, 0.3), "top": TAN, "low": OLIVE, "camo": (), "dirt": .5, "flatten": ("top",), "shoes_white": True,
              "gear": "flag moustache sailor tray cap glasses mug cards towel fork".split(), "looks": ["", "glasses", "cap", "cap+glasses"]},
}
FORMAL = ("cook", "officer")                                   # there is only one of them


ITEM = {"flag": "flag", "run_pan": "pan", "carry_walk": "crate", "mug": "mug", "mug_table": "mug", "engine": "wrench", "pass": "wrench", "clipboard": "clipboard", "binoculars": "binoculars", "stir": "ladle", "work": "wrench", "bench": "wrench", "kneel": "wrench", "cards": "cards", "eat": "fork", "fish": "rod", "sunbathe": "towel", "check": "clipboard", "tray": "tray", "tray_walk": "tray"}      # what a clip holds
HANDS = sum(1 << (FG.IDS[n] - 1) for n in {*ITEM.values()})


def bits(look):
    return sum(1 << (FG.IDS[n] - 1) for n in look.split("+") if n)


# ---------------------------------------------------------------- bones

def rows():
    r, n = {}, 0
    for k, (poses, rate, way) in FC.CLIPS.items():
        r[k] = (n, len(poses), rate, way)
        n += len(poses)
    return r, n


def bone_texture(P, lows, path):
    """rows of 3 x 4 matrices, from the mesh as it is exported to the posed one; figures stand on the ground unless the pose says otherwise"""
    n = len(P.rig.names)
    rest_move = np.array(P.rig.move)
    X = np.concatenate([np.array([tuple(v.co) for v in o.data.vertices]) for o in lows])
    W = np.concatenate([o["_w"] if isinstance(o.get("_w"), np.ndarray) else WEIGHTS[o.name] for o in lows])
    pick = np.random.default_rng(1).permutation(len(X))[:6000]
    low = np.argsort(X[:, 2])[:1500]
    pick = np.unique(np.concatenate([pick, low]))
    X, W = X[pick], W[pick]
    out = []
    eyes = tuple(np.mean(P.face["eyes"], 0) - rest_move - np.array(P.rig.joint("head")))
    P.pose.eyes = eyes
    for name, (poses, _, way) in FC.CLIPS.items():
        for i, f in enumerate(poses):
            P.rig.turn, P.rig.mats = {}, {}
            P.pose.held, P.pose.fly = None, 0.0
            f(P.pose)
            look = FC.face(name, P.pose, i / len(poses), eyes)
            M = P.rig.matrices()
            S = M.copy()
            S[:, :3, 3] = M[:, :3, 3] - M[:, :3, :3] @ rest_move
            Y = np.einsum("vb,bij,vj->vi", W, S[:, :3, :3], X) + W @ S[:, :3, 3]
            lo = Y[:, 2].min()
            if name.startswith(("run", "foot_run")):                         # between the steps he flies: only the foot below the ground is lifted
                print("STEP run", P.name, i, "lowest", round(float(lo), 3), flush=True)
                lo = min(lo, 0.0)
            S[:, 2, 3] -= lo
            H = np.eye(4) if P.pose.held is None else np.array(P.pose.held)
            H = H.copy()
            H[2, 3] -= lo
            S = np.concatenate([S, H[None]])
            S[:, :3, 3] += S[:, :3, :3] @ C0 - C0
            out.append(np.concatenate([S[:, :3, :].reshape(-1, 4), [look]]))      # bones * 3 pixels and the face
    P.rig.turn, P.rig.mats, P.rig.move = {}, {}, Vector(rest_move)      # back to the pose of the mesh, for painting and equipment
    A = np.array(out, np.float32)
    h, w = A.shape[:2]
    im = bpy.data.images.new("bones", w, h, alpha=True, float_buffer=True)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(A[::-1].ravel())                     # the first row at the top
    sc = bpy.context.scene
    s = sc.render.image_settings
    s.file_format, s.color_mode, s.color_depth, s.exr_codec = "OPEN_EXR", "RGBA", "32", "ZIP"
    im.filepath_raw, im.file_format = path, "OPEN_EXR"
    im.save()
    np.save(path[:-4] + ".npy", A)
    return A


WEIGHTS = {}


def bind(P, ob, bone=None):
    """vertex groups of the bones (they survive joining and reducing); bone: a stiff piece"""
    names = P.rig.names + ["held"]
    n = len(ob.data.vertices)
    W = np.zeros((n, len(names)))
    if bone:
        W[:, names.index(bone)] = 1
    else:
        src = P.bind.get(ob.name)
        if src is None:
            src = np.concatenate([a for a, _ in P.bind.values()]), np.concatenate([b for _, b in P.bind.values()])
        R, w = src
        kd = KDTree(len(R))
        for i, x in enumerate(R):
            kd.insert(x, i)
        kd.balance()
        mv = P.rig.move
        for i, v in enumerate(ob.data.vertices):
            for _, j, d in kd.find_n(v.co - mv, 3):
                W[i, :w.shape[1]] += w[j] / (d + 1e-4)
        W /= W.sum(1, keepdims=True)
    ob.vertex_groups.clear()
    for b in np.nonzero(W.max(0) > .004)[0]:
        g = ob.vertex_groups.new(name=names[b])
        for i in np.nonzero(W[:, b] > .004)[0]:
            g.add([int(i)], float(W[i, b]), "REPLACE")
    WEIGHTS[ob.name] = W[:, :-1] if not bone else W[:, :-1]
    return W


def encode(ob, names, faces=False):
    """bones and weights of every point into the texture points"""
    me = ob.data
    n = len(me.vertices)
    W, G, E5 = np.zeros((n, len(names))), np.zeros(n), np.zeros(n)
    part = {g.index: int(g.name[5:]) for g in ob.vertex_groups if g.name.startswith("face:")}
    of = {g.index: names.index(g.name) if g.name in names else -100 - int(g.name[5:]) for g in ob.vertex_groups if g.name in names or g.name.startswith("gear:")}
    for v in me.vertices:
        for g in v.groups:
            if faces and g.group in part and g.weight > .02 and part[g.group] + .99 * g.weight > E5[v.index] and not 1 <= E5[v.index] < 3:
                E5[v.index] = part[g.group] + (.99 * g.weight if part[g.group] > 2 else 0)
            b = of.get(g.group)
            if b is None:
                continue
            if b >= 0:
                W[v.index, b] = g.weight
            elif g.weight > .5:
                G[v.index] = -100 - b
    top = np.argsort(-W, 1)[:, :4]
    w = np.take_along_axis(W, top, 1)
    w /= np.maximum(w.sum(1, keepdims=True), 1e-6)
    E = top + np.clip(np.round(w, 3), 0, .995)
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    for nm, uv in (("Bone0", E[:, :2]), ("Bone1", E[:, 2:]), ("Gear", np.stack([G, E5], 1))):
        q = uv[vi].copy()
        q[:, 1] = 1 - q[:, 1]                                  # the import turns V upside down
        (me.uv_layers.get(nm) or me.uv_layers.new(name=nm)).data.foreach_set("uv", q.astype(np.float32).ravel())


def patch(P, pairs):
    """a triangle missing in the scan (armpit of the T-shirt) is closed in the colour of its neighbour"""
    import bmesh
    for o, kind in pairs:
        if kind != "scan" or o.get("head"):
            continue
        q = bmesh.new()
        q.from_mesh(o.data)
        q.verts.ensure_lookup_table()
        at = lambda v: tuple(round(c, 4) for c in v.co)      # noqa: E731
        n, first = {}, {}
        for f in q.faces:
            w = [at(v) for v in f.verts]
            for v, k in zip(f.verts, w):
                first.setdefault(k, v)
            for a, b in zip(w, w[1:] + w[:1]):
                n[a, b] = n.get((a, b), 0) + 1
        nxt = {}
        for a, b in n:
            if (b, a) not in n:
                nxt.setdefault(b, []).append(a)                # the hole runs the other way round
        done = set()
        for a in list(nxt):
            for b in nxt[a]:
                for c in nxt.get(b, ()):
                    k = frozenset((a, b, c))
                    if len(k) < 3 or k in done or a not in nxt.get(c, ()):
                        continue
                    area = (Vector(b) - Vector(a)).cross(Vector(c) - Vector(a)).length / 2
                    if not 1e-4 < area < .01:
                        continue
                    done.add(k)
                    l = first[a].link_loops[0]
                    f = q.faces.new([first[a], first[b], first[c]], l.face)
                    f.smooth = True
                    for m in f.loops:
                        m.copy_from(l)
                    for uv in q.loops.layers.uv.values():
                        for m, d in zip(f.loops, ((0, 0), (.001, 0), (0, .001))):
                            m[uv].uv = (l[uv].uv[0] + d[0], l[uv].uv[1] + d[1])
        q.to_mesh(o.data)
        q.free()
        if done:
            print("STEP patched", P.name, len(done), flush=True)


def tailor(P, pairs):
    """trousers tucked into boots with a fold over the shaft; a tunic that ends at the hip instead of a stiff bell over the thighs"""
    z0, hem = P.spec.get("blouse"), P.spec.get("hem")
    J = lambda b: np.array(P.rig.joint(b) + P.rig.move)      # noqa: E731
    for o, kind in pairs:
        if kind == "scan" and o.get("head") and P.spec.get("tuck"):      # the neck goes on below the shirt and must not come through it
            a = J("neck01")
            for v in o.data.vertices:
                q = min(1, max(0, (P.spec["tuck"] - v.co.z) / .02))
                v.co.x += (a[0] - v.co.x) * .16 * q
                v.co.y *= 1 - .10 * q
        if kind != "scan" or o.get("head"):
            continue
        me = o.data
        c = me.color_attributes["Col"].data
        top, low = set(), set()
        for f in me.polygons:
            k = c[f.loop_start].color
            (top if k[0] > .5 else low if k[1] > .5 else set()).update(f.vertices)
        if z0:
            for i in low:
                v = me.vertices[i].co
                if v.z > z0 + .13:
                    continue
                s = "L" if v.y > 0 else "R"
                a, b = J("foot." + s), J("lowerleg01." + s)
                q = a + (b - a) * ((v.z - a[2]) / (b[2] - a[2]))
                d = np.array((v.x - q[0] + .008, v.y - q[1]))
                r = max(np.linalg.norm(d), 1e-4)
                if v.z < z0:                                   # the shaft of the boot
                    n = min(r, .050 + .010 * max(0, (v.z - .09) / .08) + .016 * min(1, max(0, (.10 - v.z) / .05)))
                else:                                          # the cloth hangs over it
                    t = (v.z - z0) / .13
                    q_ = FC.smooth(.02, .30, t)                 # tucked in: narrow at the edge of the shaft, widest a hand above
                    n = min(r, .066) * (1 - q_) + r * (1 + .10 * math.sin(math.pi * min(1, t * 1.3)) * (1 - t)) * q_
                v.x, v.y = q[0] - .008 + d[0] / r * n, q[1] + d[1] / r * n
        if hem:
            for i in top:
                v = me.vertices[i].co
                if v.z < hem:
                    v.z = hem - (hem - v.z) * .22
                    v.x *= .97


# ---------------------------------------------------------------- texture

def pieces(m):
    """number of the connected piece of every pixel, 1.. in the order of the picture, 0 outside"""
    n = m.size
    lab = np.where(m.ravel(), np.arange(n), n)
    lab = np.append(lab, n)
    while True:
        a = lab[:-1].reshape(m.shape)
        b = np.pad(a, 1, constant_values=n)
        b = np.minimum.reduce([a, b[:-2, 1:-1], b[2:, 1:-1], b[1:-1, :-2], b[1:-1, 2:]])
        b = np.append(np.where(m, b, n).ravel(), n)
        for _ in range(4):
            b = np.minimum(b, b[b])
        if (b == lab).all():
            break
        lab = b
    u, i = np.unique(lab[:-1], return_inverse=True)
    i = i.reshape(m.shape)
    return np.where(m, i + 1, 0)


def relief(px, pos, on, H):
    """height in metres at every pixel -> into the normal map (its X and Y follow the picture)"""
    n = pos.shape[0]
    h = np.zeros((n, n))
    h[on] = H
    k = [0, 0]
    for ax in (0, 1):
        a, b = np.roll(pos, -1, 1 - ax), np.roll(pos, 1, 1 - ax)
        step = np.linalg.norm(a - b, axis=-1)
        ok = on & np.roll(on, -1, 1 - ax) & np.roll(on, 1, 1 - ax) & (step > 1e-5) & (step < .012)
        k[ax] = np.where(ok, np.clip((np.roll(h, -1, 1 - ax) - np.roll(h, 1, 1 - ax)) / np.maximum(step, 1e-5), -1.2, 1.2), 0)
    v = px["n"][..., :2] * 2 - 1 - np.stack(k, -1)
    v /= np.maximum(1, np.linalg.norm(v, axis=-1, keepdims=True) / .92)
    px["n"][..., :2] = v * .5 + .5


def bake_all(P, pairs):
    n = BP.SIZE
    ims = {"c": BP.image("c"), "n": BP.image("nn", True, (.5, .5, 1, 1)), "a": BP.image("a", True, (0, 0, 0, 1)), "o": BP.image("ao", True, (1, 1, 1, 1))}
    for low, kind in pairs:
        BP.bake(low, None, ims["c"], "EMIT", "EMIT")
        BP.bake(low, None, ims["n"], "NORMAL", "BSDF", 1)
        if any(m["alpha"] for m in low.data.materials):
            BP.bake(low, None, ims["a"], "EMIT", "ALPHA")
    for low, kind in pairs:
        BP.bake(low, None, ims["o"], "AO", "BSDF", 6 if ROUGH else 32)
    px = {}
    for k, im in ims.items():
        q = np.empty(n * n * 4, np.float32)
        im.pixels.foreach_get(q)
        px[k] = q.reshape(n, n, 4)
    return px


def write(q, path):
    im = bpy.data.images.new("s", q.shape[1], q.shape[0], alpha=True, float_buffer=False)
    im.colorspace_settings.name = "Non-Color"
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(q.astype(np.float32).ravel())
    im.filepath_raw, im.file_format = path, "PNG"
    im.save()


def maps(P, pairs, n):
    """for every pixel of the picture: rest position, normal, part (vertex colour), eye or not, bone"""
    pos, nor = np.zeros((n, n, 3), np.float32), np.zeros((n, n, 3), np.float32)
    reg, bone = np.full((n, n), -1, np.int8), np.full((n, n), -1, np.int16)
    for o, kind in pairs:
        if kind == "hair":
            continue
        me = o.data
        me.calc_loop_triangles()
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers["Atlas"].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2) * n - .5
        X = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", X)
        X = X.reshape(-1, 3)
        Y = np.array([tuple(v.normal) for v in me.vertices], np.float32)
        c = np.empty(len(me.loops) * 4, np.float32)
        me.color_attributes["Col"].data.foreach_get("color", c)
        c = c.reshape(-1, 4)
        eye = np.empty(len(me.polygons), bool)
        me.attributes["eye"].data.foreach_get("value", eye)
        lead = WEIGHTS[o.name].argmax(1)
        for t in me.loop_triangles:
            a, b, d = uv[list(t.loops)]
            x0, y0 = np.maximum(np.floor(np.minimum(np.minimum(a, b), d)).astype(int) - 1, 0)
            x1, y1 = np.minimum(np.ceil(np.maximum(np.maximum(a, b), d)).astype(int) + 1, n - 1)
            det = (b[0] - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (b[1] - a[1])
            if abs(det) < 1e-9 or x1 < x0 or y1 < y0:
                continue
            yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1]
            u = ((xx - a[0]) * (d[1] - a[1]) - (d[0] - a[0]) * (yy - a[1])) / det
            v = ((b[0] - a[0]) * (yy - a[1]) - (xx - a[0]) * (b[1] - a[1])) / det
            e = 1.2 / max(np.linalg.norm(b - a), np.linalg.norm(d - a), 1.0)
            m = (u >= -e) & (v >= -e) & (u + v <= 1 + e)
            if not m.any():
                continue
            i = list(t.vertices)
            w = np.stack([1 - u - v, u, v], -1)[m]
            pos[yy[m], xx[m]] = w @ X[i]
            nor[yy[m], xx[m]] = w @ Y[i]
            k = c[t.loops[0]]
            reg[yy[m], xx[m]] = 4 if eye[t.polygon_index] else 1 if k[0] > .5 else 2 if k[1] > .5 else 3 if k[2] > .5 else 5 if o.get("head") else 0
            bone[yy[m], xx[m]] = lead[i[0]]
    return pos, nor / np.maximum(np.linalg.norm(nor, axis=-1, keepdims=True), 1e-6), reg, bone


def skin_parts(p, nn, r, is_, head, ez):
    """pixels of the bare skin by part of the body; the face without beard, brows and lips"""
    skin = r == 3
    return {"face": skin & head & (nn[:, 0] > .25) & (p[:, 2] > ez - .055) & (p[:, 2] < ez + .055), "neck": skin & ~is_("upperarm", "lowerarm", "wrist", "finger", "upperleg", "lowerleg", "foot", "toe") & (p[:, 2] < ez - .135),
            "arm": skin & is_("upperarm", "lowerarm"), "hand": skin & is_("wrist", "finger")}


def middle(c):
    """mean colour without the darkest and brightest quarter"""
    t = c @ np.array([.3, .6, .1])
    a, b = np.percentile(t, (30, 80))
    return c[(t >= a) & (t <= b)].mean(0)


def skin_tone(P, out, p, nn, r, is_, head, mane, ez):
    """one tone from the forehead to the finger tips: the photos of head and body come from different people"""
    parts = {k: m for k, m in skin_parts(p, nn, r, is_, head, ez).items() if m.sum() > 200}
    now = {k: middle(out[m]) for k, m in parts.items()}
    low = [now[k] for k in ("arm", "hand") if k in now]
    want = np.exp(.60 * np.log(now["face"]) + .40 * np.mean(np.log(low), 0)) if low else now["face"]
    y = want @ np.array([.3, .6, .1])
    want = want * (1 - .12) + .12 * y * np.array((1.38, .87, .64))      # a little towards the hue skin has in daylight: neither beetroot nor chalk
    goal = {"face": want, "neck": want * .97, "arm": want * (.99, .985, .98), "hand": want * (.98, .955, .94)}
    k = {n: goal[n] / now[n] for n in now}
    f = np.ones((len(p), 3))
    on_head = (head | (p[:, 2] > ez - .135)) & ((r == 3) | (r == 5)) & ~mane
    f[on_head] = k["face"]
    if "neck" in k:                                            # from the chin down to the collar one runs into the other
        w = np.clip((ez - .085 - p[:, 2]) / .05, 0, 1)[:, None]
        m = (r == 3) & ~is_("upperarm", "lowerarm", "wrist", "finger")
        f[m] = (f * (1 - w) + k["neck"] * w)[m]
    for n in ("arm", "hand"):
        if n in k:
            f[parts[n]] = k[n]
    if "arm" in k and "neck" in k:                             # the shoulder goes with the arm, throat and chest with the neck
        m = (r == 3) & is_("clavicle", "spine", "breast") & (p[:, 2] < ez - .10)
        w = (np.clip((ez - .145 - p[:, 2]) / .05, 0, 1) * np.clip((np.abs(p[:, 1]) - .085) / .045, 0, 1))[:, None]
        f[m] = (f * (1 - w) + k["arm"] * w)[m]
    legs = (r == 3) & is_("upperleg", "lowerleg")
    if legs.any():
        f[legs] = goal["arm"] / middle(out[legs])
    out *= f


def lab(c):
    q = np.array(c) @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / np.array((.9505, 1, 1.089))
    q = np.where(q > .008856, np.cbrt(q), 7.787 * q + 16 / 116)
    return np.array((116 * q[1] - 16, 500 * (q[0] - q[1]), 200 * (q[1] - q[2])))


def paint(P, px, pos, nor, reg, bone):
    """uniform instead of the photo's cloth: pattern, faded and dusty cloth, boots, emblem on the sleeve, stripes, grease"""
    import make_fort_people_textures as FT
    spec, names = P.spec, P.rig.names
    n = px["c"].shape[0]
    J = lambda b: np.array(P.rig.joint(b) + P.rig.move)      # noqa: E731
    on = reg >= 0
    p = pos[on].astype(float)
    r, b, nn = reg[on], bone[on], nor[on]
    c = FT.lin(px["c"][on][:, :3])
    is_ = lambda *q: np.isin(b, [i for i, k in enumerate(names) if k.startswith(q)])      # noqa: E731
    y = c @ np.array([.3, .6, .1])
    f1, f2, f3 = FT.noise3(p * 9 + 40), FT.noise3(p * 34 + 40), FT.noise3(p * 150 + 40)
    f4 = FT.noise3(p * 420 + 40)
    knee, hip, sh, wr = J("lowerleg01.L")[2], J("upperleg01.L")[2], J("upperarm01.L"), {s: J("wrist." + s) for s in "LR"}
    want = {1: spec.get("top", CAMO), 2: spec.get("low", CAMO)}
    dirt = spec.get("dirt", .8)
    bump = lambda v, m, s: np.exp(-((v - m) / s) ** 2)      # noqa: E731
    front = nn[:, 0]
    legs = is_("upperleg", "lowerleg", "root", "foot")
    arms = is_("lowerarm")
    spot = np.full(len(p), .12)
    spot = np.where(legs, np.maximum.reduce([spot, bump(p[:, 2], knee, .085) * np.clip(front + .4, 0, 1), 1.1 * bump(p[:, 2], .08, .13), .55 * bump(p[:, 2], hip, .11) * (front < -.3), .6 * bump(p[:, 2], hip - .08, .08) * (np.abs(p[:, 1]) > .08)]), spot)
    for s in "LR":
        spot = np.where(arms, np.maximum(spot, .7 * bump(np.linalg.norm(p - wr[s], axis=1), .02, .09)), spot)
    sweat = np.clip(bump(p[:, 2], sh[2] - .05, .09) * (np.abs(p[:, 1]) > sh[1] - .05) + .8 * bump(p[:, 2], sh[2] - .02, .10) * (front < -.2) * (np.abs(p[:, 1]) < .09), 0, 1)
    cloud = np.clip((f1 * .35 + f2 * .4 + f3 * .25 - .60 + .34 * spot) / .22, 0, 1) * np.clip(spot * 1.2, 0, 1)
    pat = FT.camo(p + np.array((3.0, 3.0, 3.0)) * (1 + sum(map(ord, P.name)) % 7))
    out = c.copy()
    gloss = np.ones(len(p))
    high = np.zeros(len(p))                                       # relief in metres
    under = np.zeros(len(p), int)                              # pieces of a shirt below the jacket: plain cloth
    if spec.get("under"):
        under = np.where(r == 1, pieces(reg == 1)[on], 0)
        under = np.where(np.isin(under, list(spec["under"])), under, 0)
    shirt = np.zeros(len(p), bool)                             # a shirt that hangs out below the jacket belongs to the lower part here: plain cloth as well
    if spec.get("shirt"):
        shirt = (r == 2) & np.isin(np.where(r == 2, pieces(reg == 2)[on], 0), spec["shirt"][0])
    inner = (c[:, 1] > 1.25 * c[:, 0]) & (r > 0) & (r < 3) if spec.get("inner") else np.zeros(len(p), bool)
    boot = (r == 2) & (p[:, 2] < spec.get("blouse", -1))
    r = np.where(boot, 0, r)
    for k, part in ((1, "top"), (2, "low")):
        m = r == k
        if not m.any():
            continue
        t = y[m] / .5                                          # light and shade of the photo's cloth around 1
        if part in spec.get("flatten", ()):                    # a print on the shirt goes, the folds of the normal map stay
            t = 1 + (t - 1) * .10
        t = np.clip(t, .12, 1.8) ** .85
        q = np.repeat(t[:, None], 3, 1) * (.90 + .20 * f4[m])[:, None]
        if part in spec.get("camo", ("top", "low")):
            q = q * np.where(under[m][:, None] > 0, 1, pat[m] / np.array(CAMO))
        w = inner[m]
        if w.any():                                            # shirt below the open collar
            q[w] = np.array(spec["inner"]) / np.array(want[k]) * (.92 + .16 * f4[m][w])[:, None]
        for i, col in spec.get("under", {}).items() if k == 1 else ():
            w = under[m] == i
            if w.any():
                q[w] = np.array(col) / np.array(want[1]) * (np.clip(y[m][w] / np.median(y[m][w]), .45, 1.12) * (.95 + .10 * f4[m][w]))[:, None]
        w = shirt[m]
        if w.any():
            v = y[m][w]
            q[w] = np.array(spec["shirt"][1]) / np.array(want[2]) * (np.clip(.55 + .45 * v / np.median(v), .6, 1.25) * (.92 + .16 * f4[m][w]) * (1 - .45 * bump(p[m][w][:, 2], 1.0, .035)))[:, None]      # darker right below the jacket
        if spec.get("stripes") and k == 1:
            along = p[m][:, 2] - .3 - .42 * np.maximum(np.abs(p[m][:, 1]) - .05, 0) * np.clip((p[m][:, 2] - sh[2] + .06) / .08, 0, 1)      # on the shoulders they slope with the cloth
            for sg in (1, -1):                                 # the sleeve begins at a seam, its rings go round the arm
                a, e = sh * (1, sg, 1), J("wrist.L") * (1, sg, 1)
                ax = (e - a) / np.linalg.norm(e - a)
                t = (p[m] - a) @ ax
                along = np.where((t > .025) & (p[m][:, 1] * sg > sh[1] - .02), t + .012, along)
            band = np.clip((np.abs((along / .046) % 1 - .5) - .27) * -30 + .5, 0, 1)[:, None]
            q = q * (1 - band) + q * band * np.array(spec["stripes"]) / np.array(want[1])
        q = q * (1 + (f1[m] - .5) * .30)[:, None]              # sun
        d = (cloud[m] * dirt)[:, None]
        dust = np.array((.30, .20, .115)) / np.maximum(np.array(want[k]), .02)
        q = q * (1 - .55 * d) + np.clip(dust, 0, 2.2) * .85 * .55 * d      # light dust on dark cloth, stains on light cloth
        q = q * (1 - .22 * sweat[m] * dirt)[:, None]
        if spec.get("oil"):
            o = np.clip((f2[m] * .45 + f3[m] * .35 + f4[m] * .2 - .58 + .10 * spot[m]) / .17, 0, 1) * spec["oil"] * np.clip(.35 + spot[m], 0, 1)
            q = q * (1 - .72 * o)[:, None]
            gloss[m] -= .25 * o
        out[m] = q / GAIN
    body = (r == 1) & is_("spine", "root", "pelvis", "upperleg") & (np.abs(p[:, 1]) < sh[1])
    if body.sum() > 500 and not spec.get("oil") == 1.0:        # hem: two rows of stitches, a thick edge, its shadow on the trousers
        z0 = float(np.percentile(p[body][:, 2], .8))
        d = p[:, 2] - z0
        high += body * (.0016 * np.clip((.024 - d) / .003, 0, 1) - .0010 * (bump(d, .021, .0014) + bump(d, .017, .0014)))
        out[body] *= (1 - .30 * bump(d, .019, .0045) * (.6 + .4 * f4))[body, None]
        q = (r == 2) & (d < .006) & (d > -.05)
        out[q] *= (1 - .55 * np.clip(1 + d[q] / .05, 0, 1) ** 1.5)[:, None]
    cloth = (r == 1) | (r == 2)
    fold = spec.get("folds", .55)                              # wrinkles: across the sleeve at the elbow, across the body at waist and armpit
    ridge = lambda q: (1 - np.abs(2 * FT.noise3(q) - 1)) ** 2      # noqa: E731
    el = np.minimum(*[np.linalg.norm(p - J("lowerarm01." + s), axis=1) for s in "LR"])
    kn = np.minimum(*[np.linalg.norm(p - J("lowerleg01." + s), axis=1) for s in "LR"])
    pit = np.minimum(*[np.linalg.norm(p - J("upperarm01." + s) - np.array((0, -sg * .02, -.09)), axis=1) for s, sg in (("L", 1), ("R", -1))])
    side = np.sign(p[:, 1])
    ax = (J("wrist.L") - sh) / np.linalg.norm(J("wrist.L") - sh)
    pm = p * np.stack([np.ones(len(p)), side, np.ones(len(p))], 1)
    la = (pm - sh) @ ax
    rings = ridge(np.stack([p[:, 0] * 9, la * 46, (pm @ np.cross(ax, (1, 0, 0))) * 9], 1) + 9)
    waist = ridge(np.stack([p[:, 0] * 7, p[:, 1] * 7, p[:, 2] * 38 + p[:, 1] * 9], 1) + 21)
    slant = ridge(np.stack([p[:, 0] * 8, (pm[:, 1] + p[:, 2]) * 30, (pm[:, 1] - p[:, 2]) * 7], 1) + 33)
    amp = .0030 * fold
    h = rings * bump(el, 0, .075) * is_("upperarm", "lowerarm") + 1.0 * waist * bump(p[:, 2], hip + .10, .075) * (r == 1) + .9 * slant * bump(pit, 0, .10) * (r == 1) + .7 * waist * bump(kn, 0, .07) * (r == 2)
    h += .35 * slant * (r == 1) * (fold > .8)
    high += np.where(cloth & (under == 0), amp * h, 0)
    out[cloth] *= (.90 + .16 * np.clip(h[cloth], 0, 1))[:, None]
    foot = (r == 0) & is_("foot", "toe") | (r == 0) & is_("lowerleg") & (p[:, 2] < knee - .05)
    if spec.get("shoes_white"):
        foot[:] = False
    if foot.any():
        t = np.clip(y[foot] / max(np.median(y[foot]), .01), .25, 1.9) ** .8
        sole = p[foot][:, 2] < .028
        col = np.where(sole[:, None], (.020, .018, .016), spec.get("boots", (.085, .050, .026)))
        q = col * t[:, None] * (.93 + .14 * f3[foot])[:, None]
        d = np.clip((f1[foot] * .5 + f2[foot] * .5 - .20 - (p[foot][:, 2] - .03) * 4.5) / .55, 0, 1)[:, None] * (.13 if spec.get("blouse") else .22)      # a haze of dust, no spots
        if spec.get("blouse"):                                 # the photo shows a low shoe of another colour: one leather from the sole to the shaft
            q = np.where(sole[:, None], (.012, .011, .010), np.array(spec.get("boots", (.085, .050, .026))) * (.80 + .20 * t + .25 * (f3[foot] - .5))[:, None])
            ankle = np.where(p[foot][:, 1] > 0, J("foot.L")[0], J("foot.R")[0])
            u, z = p[foot][:, 0] - ankle, p[foot][:, 2]
            seam = np.exp(-((u - .105 - .25 * np.abs(np.abs(p[foot][:, 1]) - abs(J("foot.L")[1])) + .15 * z) / .0022) ** 2) * (z > .032) + np.exp(-((z - .034) / .0025) ** 2)
            q = q * (1 - .65 * np.clip(seam, 0, 1))[:, None]
            high[foot] -= .0012 * np.clip(seam, 0, 1)
        out[foot] = q * (1 - d) + np.array((.24, .165, .10)) * d
        gloss[foot] = .75 + .3 * d[:, 0]
        if spec.get("blouse"):                                 # shaft: leather with tongue and laces, the edge of the trousers above it
            leather = boot & foot
            out[leather] = np.array(spec.get("boots", (.085, .050, .026))) * (.90 + .30 * f3[leather])[:, None] + np.array((.24, .165, .10)) * .05
            out[leather] = np.clip(out[leather] / (GAIN * np.array(want[2])), 0, 1)      # these faces belong to the trousers: the material colours them once more
            for s_ in "LR":                                    # the tongue below the laces (fort_people_detail.boots)
                a = J("foot." + s_)
                fr = foot & (np.abs(p[:, 1] - a[1] - (.008 if s_ == "L" else -.008)) < .017) & (front > .15) & (p[:, 2] > .055) & (p[:, 2] < spec["blouse"] - .006) & (p[:, 1] * a[1] > 0)
                out[fr] *= .6
            e = np.exp(-((p[:, 2] - spec["blouse"]) / .007) ** 2) * (boot | (r == 2))
            out *= (1 - .75 * e)[:, None]
    skin = r == 3
    head = p[:, 2] > J("neck01")[2] + .02
    H0 = J("head")
    if spec.get("grey"):                                       # most of his short hair is only in the photo of the skin
        q = skin & head & (p[:, 2] > H0[2] - .005) & (p[:, 0] < H0[0] + .040 - .25 * np.clip(H0[2] + .11 - p[:, 2], 0, .2)) & ~((np.abs(p[:, 1]) > .066) & (p[:, 2] < H0[2] + .080) & (p[:, 0] > H0[0] - .02))
        r = np.where(q, 5, r)
        skin = r == 3
    E0 = pos[reg == 4]
    P.ez = float((E0[:, 2].min() + E0[:, 2].max()) / 2)
    if spec.get("short"):                                      # his cropped hair is only in the photo of the skin: what is nearer to the colour of the back of the head than to that of the cheeks
        near_ear = (np.abs(p[:, 1]) > .064) & (p[:, 2] < H0[2] + .080) & (p[:, 0] > H0[0] - .03)
        cand = (skin | (r == 5)) & head & ((p[:, 2] > P.ez + .040) | (p[:, 0] < H0[0] + .035)) & (p[:, 2] > H0[2] + .012) & ~near_ear
        q3 = np.log(np.maximum(out, .004))
        back = np.median(q3[cand & (p[:, 0] < H0[0] - .02) & (p[:, 2] > H0[2] + .06)], 0)
        cheek = np.median(q3[skin & head & (front > .25) & (np.abs(p[:, 2] - P.ez) < .05)], 0)
        w = back - cheek
        q = (q3 - cheek) @ w / max(w @ w, 1e-3)
        a, b_ = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
        a[on], b_[on] = np.where(cand, np.clip(q, -.5, 1.5), 0), cand
        q = (RB.blur(a, 3) / np.maximum(RB.blur(b_, 3), .02))[on]
        q = cand & (q > spec["short"])
        print("STEP short hair", P.name, int(cand.sum()), int(q.sum()), "distance", round(float(np.sqrt(w @ w)), 2), flush=True)
        r = np.where(q, 5, r)
        skin = r == 3
    scalp = (p[:, 2] > P.ez + .045) | (p[:, 0] < H0[0] + .030)   # region 5 is everything on the head that is no skin: lips, lashes and ears are not meant
    ear = (np.abs(p[:, 1]) > .066) & (p[:, 2] < H0[2] + .075)
    mane = (r == 5) & head & scalp & ~ear
    if spec.get("fringe") and mane.any():                      # her fringe ends above the eyes and in front of the ears: there it was a dark shell without a single hair
        t = out @ np.array([.3, .6, .1])
        dark = (t < .45 * np.median(t[skin & head & (front > .25) & (np.abs(p[:, 2] - P.ez + .03) < .03)])) & ((r == 5) | skin)
        more = dark & head & ~ear & ~mane & ((p[:, 2] > P.ez + .021) | (np.abs(p[:, 1]) > .052) & (p[:, 2] > P.ez - .015) & (p[:, 0] < H0[0] + .075))
        out[more] = np.median(out[mane], 0) * (.75 + .5 * f3[more])[:, None]
        r = np.where(more, 5, r)
        skin, mane = r == 3, mane | more
        print("STEP fringe", P.name, int(more.sum()), flush=True)
    if mane.any():
        from mathutils.kdtree import KDTree
        # strands: thin across, long along the way the hair lies (up and back over the forehead, down at the sides)
        ahead = np.clip((np.abs(front) - .35) / .3, 0, 1)
        strand = lambda k, q: FT.noise3(np.stack([p[:, 0] * 90 + q, p[:, 1] * k, p[:, 2] * 90], 1)) * ahead + FT.noise3(np.stack([p[:, 0] * k, p[:, 1] * 90 + q, p[:, 2] * 90], 1)) * (1 - ahead)      # noqa: E731
        s1, s2 = strand(1000, 3), strand(380, 17)
        near = lambda a, b, r0: np.array([t.find(q)[2] for t in [tree(b)] for q in p[a]]).clip(0, r0) if a.any() else np.zeros(0)      # noqa: E731

        def tree(m):
            i = np.where(m)[0][::3]
            t = KDTree(len(i))
            for j, k in enumerate(i):
                t.insert(p[k], j)
            t.balance()
            return t
        face = skin & head & scalp & ~ear & (p[:, 2] > H0[2] - .02)
        photo = RB.Avatar(spec.get("head") or spec["body"]).own.startswith(("Military", "Chef"))
        if not photo and face.any() and mane.sum() > 3000:
            tone = np.median(out[mane], 0)
            d = near(face, mane, .02)                          # the line breaks up: single hairs reach into the skin, the last ones are thin
            w = np.clip((1 - d / (.0025 + .0075 * s1[face] ** 2)) * 1.3, 0, 1) * np.clip((s1[face] - .30) / .25, .15, 1)
            out[face] = out[face] * (1 - .62 * w[:, None]) + tone * .62 * w[:, None]
            if spec.get("grey"):                               # the head's hair is grey, only a dark patch of it is marked as hair: same colour, soft edge
                g = out[mane] @ np.array([.3, .6, .1])
                w = np.clip(near(mane, face, .02) / .016, 0, 1)[:, None]
                own = np.array(spec["grey"]) * np.clip(g / np.median(g), .5, 1.8)[:, None]
                out[mane] = own * w + (own * .45 + np.median(out[face], 0) * .55) * (1 - w)
        if not photo:
            out[mane] *= (.62 + .50 * s1[mane] + .34 * s2[mane])[:, None]
        high += (.0003 if photo else .0010) * (.6 * s1 + .4 * s2) * mane
        gloss[mane] = (1.25 if photo else .80) + .25 * s2[mane]
    out[skin] *= (1 + (f3[skin] - .5) * .08 + (f4[skin] - .5) * .07)[:, None] * (1 + (f2[skin] - .5)[:, None] * np.array((.06, -.05, -.05)))      # skin is never one colour
    limb = skin & ~head & is_("upperarm", "lowerarm", "upperleg", "lowerleg", "clavicle", "spine", "wrist", "finger")
    if limb.any():                                             # where the photo's sleeve ended two tones meet in a ragged line that looks like a broken shadow: one tone, only the fine structure stays
        q, m = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32)
        t = out @ np.array([.3, .6, .1])
        q[on], m[on] = np.where(limb, t, 0), limb
        far = RB.blur(RB.blur(q, 9), 9) / np.maximum(RB.blur(RB.blur(m, 9), 9), .02)
        fine = np.clip(t / np.maximum(far[on], 1e-3), .5, 1.3)
        hand = limb & is_("wrist", "finger")
        arm_ = limb & ~hand
        tone = np.median(out[hand] if hand.sum() > 500 else out[limb], 0)
        if arm_.any():
            w = np.where(is_("clavicle", "spine"), np.clip((J("neck01")[2] - .01 - p[:, 2]) / .07, 0, 1), 1)[arm_, None]      # no step at the throat
            out[arm_] = out[arm_] * (1 - w) + w * tone * (np.clip(fine[arm_], .92, 1.08) ** .7)[:, None]
        out[hand] = out[hand] * .35 + .65 * tone * fine[hand, None]
    if spec.get("shave"):                                      # shadow of a beard below the chin that ends in two dark spots
        q = skin & (p[:, 2] < H0[2] + .012) & (p[:, 2] > J("neck01")[2] - .03) & (p[:, 0] > H0[0] - .02)
        t = out @ np.array([.3, .6, .1])
        g = np.clip(t / np.median(t[q]), .2, 2)
        w = np.clip((H0[2] + .012 - p[:, 2]) / .02, 0, 1)[q, None]
        out[q] = out[q] * (1 - w) + w * np.median(out[q], 0) * np.clip(g[q], .86, 1.10)[:, None]
    # skin instead of wax: only forehead, nose and chin shine a little, pores break the light, folds are darker and redder, cheeks, ears and knuckles have blood
    E_ = pos[reg == 4]
    ex, ez = float(E_[:, 0].max()), float((E_[:, 2].min() + E_[:, 2].max()) / 2)
    u, w_ = np.abs(p[:, 1]), p[:, 2] - ez
    shine = np.maximum.reduce([bump(w_, .048, .022) * bump(u, 0, .035), bump(w_, -.022, .030) * bump(u, 0, .013), .6 * bump(w_, -.085, .014) * bump(u, 0, .016)]) * (front > .2) * (p[:, 0] > ex - .06)
    gloss[skin] *= (1.06 + .22 * (f2[skin] - .5) + .30 * (f4[skin] - .5) - .30 * shine[skin])
    fold_ = np.clip((.93 - px["n"][on][:, 2]) / .40, 0, 1)[skin, None]
    out[skin] *= 1 - fold_ * np.array((.32, .38, .40))
    med = np.zeros((n, n))                                     # small dark lines of the photo (lids, wrinkles, beard) a little stronger
    lum = np.zeros((n, n))
    lum[on] = np.where(skin | (r == 5), y, 0)
    cnt = RB.blur((lum > 0).astype(np.float32), 5)
    med = RB.blur(lum.astype(np.float32), 5) / np.maximum(cnt, .05)
    line = np.clip(y / np.maximum(med[on], 1e-3), .55, 1.35)
    out[skin] *= (line[skin] ** .32)[:, None]
    blood = np.maximum.reduce([.8 * bump(w_, -.030, .018) * bump(u, .042, .017) * (p[:, 0] > ex - .06), bump(w_, -.030, .012) * bump(u, 0, .012) * (p[:, 0] > ex - .01), .9 * ear * head * bump(w_, -.02, .035), .5 * is_("finger") * (f2 > .45)])
    out[skin] *= 1 + blood[skin, None] * np.array((.05, -.07, -.06))
    high[skin] += .00022 * (f4[skin] - .5) * (1 - .6 * shine[skin])
    if spec.get("collar"):                                     # the band of the collar is open at the back: the nape goes down into its shade
        q = skin & (p[:, 0] < .0) & (p[:, 2] < J("neck01")[2] + .075) & (np.abs(p[:, 1]) < .06)
    skin_tone(P, out, p, nn, r, is_, head, mane, ez)
    low = skin & is_("neck", "head", "spine", "clavicle") & (p[:, 2] < J("neck01")[2] + .045)      # where the neck is drawn out below the collar the photo ends in stripes
    if low.sum() > 300 and spec.get("head"):
        q, m = np.zeros((n, n, 3), np.float32), np.zeros((n, n, 1), np.float32)
        q[on], m[on] = np.where(low[:, None], out, 0), low[:, None]
        for _ in range(2):
            q, m = RB.blur(q, 12), RB.blur(m, 12)
        w = np.clip((J("neck01")[2] + .045 - p[low, 2]) / .03, 0, 1)[:, None] * .85
        out[low] = out[low] * (1 - w) + w * (q[on][low] / np.maximum(m[on][low], .02))
    if spec.get("collar"):
        out[q] = np.median(out[skin & is_("neck")], 0) * (.45 + .50 * np.clip((p[q][:, 2] - J("neck01")[2] - .02) / .055, 0, 1))[:, None]
    if spec.get("lip"):                                        # the moustache grows out of the skin: short hair painted below the locks
        E = np.concatenate([pos[reg == 4]])
        f_, my, ez = E[:, 0].max(), E[:, 1].mean(), (E[:, 2].min() + E[:, 2].max()) / 2
        q = (p[:, 1] - my) / .034
        mid = ez - .0530 - .0075 * np.abs(q) ** 1.4
        w = np.clip((1.05 - np.abs(q)) / .25, 0, 1) * np.clip((.0068 - .0025 * np.abs(q) - np.abs(p[:, 2] - mid)) / .0028 + .5, 0, 1) * (p[:, 0] > f_ - .035) * ((r == 3) | (r == 5))
        hair = FT.noise3(np.stack([p[:, 1] * 900 + p[:, 2] * 500, p[:, 2] * 260, p[:, 0] * 200], 1))
        w = np.clip(w * (.55 + .9 * hair), 0, 1)
        out = out * (1 - .92 * w[:, None]) + np.array(spec["lip"])[None] * (.6 + .8 * hair)[:, None] * .92 * w[:, None]
        high += .0009 * w * hair
        gloss = gloss * (1 - w) + w
    if spec.get("oil"):                                        # greasy hands, a smear on the cheek
        H = J("head")
        hand = skin & is_("wrist", "finger")
        o = np.clip((f2 * .5 + f3 * .5 - .50) / .12, 0, 1) * (hand * .55 + skin * .5 * np.exp(-(((p[:, 0] - H[0] - .07) / .03) ** 2 + ((p[:, 1] - .045) / .016) ** 2 + ((p[:, 2] - H[2] - .055) / .012) ** 2)))
        out = out * (1 - .70 * o)[:, None]
    # the edge of the garment: a seam on the cloth, a soft shadow on the skin next to it
    a, b_ = (r == 1) & (p[:, 2] < P.ez - .06), (r == 3) & ~head & ~is_("finger")
    if a.sum() > 500 and b_.sum() > 500:
        from mathutils.kdtree import KDTree
        for one, other, wide, deep in ((a, b_, .011, .42), (b_, a, .013, .40)):
            i = np.where(other)[0][::4]
            t = KDTree(len(i))
            for j, k in enumerate(i):
                t.insert(p[k], j)
            t.balance()
            lo_, hi_ = p[i].min(0) - .02, p[i].max(0) + .02
            j = np.where(one & (p > lo_).all(1) & (p < hi_).all(1))[0]
            d = np.array([t.find(p[k])[2] for k in j])
            if one is a:                                       # the turned edge is lighter, the stitches behind it dark
                out[j] *= (1 - deep * np.exp(-((d - .010) / .0022) ** 2) + .10 * (d < .008))[:, None]
            else:
                out[j] *= 1 - (deep * np.clip(1 - d / wide, 0, 1) ** 1.5)[:, None] * np.array((.8, 1, 1))
    # emblem on both sleeves, as a sewn patch
    em = np.load(os.path.join(OUT, "emblem.npy")).astype(float) / 255
    if spec.get("patch", True) and spec["name"] not in ("cook", "sport"):
        for s, sg in (("L", 1), ("R", -1)):
            a, e = J("upperarm01." + s), J("lowerarm01." + s)
            ax = (e - a) / np.linalg.norm(e - a)
            side = np.cross(ax, (1, 0, 0)) * sg
            side = -side if side[1] * sg < 0 else side
            at = spec.get("emblem", (.105, 0))
            q = p - (a + ax * at[0] + np.array((at[1], 0, 0)))
            u, v = q[:, 0] * -sg / .066 + .5, q @ ax / .066 + .5
            m = (u > 0) & (u < 1) & (v > 0) & (v < 1) & (nn @ side > .25) & (np.abs(q @ side - .045) < .055) & (p[:, 1] * sg > sh[1] - .01) & (r == 1)
            if m.sum() > 150:
                P.sewn = getattr(P, "sewn", "") + s
            if m.any():
                t = em[np.clip((v[m] * 256).astype(int), 0, 255), np.clip((u[m] * 256).astype(int), 0, 255)]
                col = FT.lin(t[:, :3]) * (.75 + .5 * f4[m])[:, None] / np.maximum(np.array(want[1]) * GAIN, .02)
                out[m] = out[m] * (1 - t[:, 3:]) + np.clip(col, 0, 1) * t[:, 3:]
    if spec.get("ribbons"):                                    # medals of a man who invents them himself
        x = p[:, 0] > 0
        q0 = np.array((0, sh[1] * .52, sh[2] - .125))
        u, v = (p[:, 1] - q0[1]) / .080 + .5, (p[:, 2] - q0[2]) / .034 + .5
        m = x & (u > 0) & (u < 1) & (v > 0) & (v < 1) & (r == 1)
        i, j = (u * 4).astype(int), (v * 3).astype(int)
        col = np.array(((.45, .05, .04), (.05, .12, .35), (.60, .40, .05), (.08, .25, .10), (.55, .52, .45)))[(i * 2 + j * 3) % 5]
        col = np.where((np.abs((u * 4) % 1 - .5) < .14)[:, None], (.60, .56, .45), col)
        edge = (np.abs((v * 3) % 1 - .5) > .42) | (np.abs((u * 4) % 1 - .5) > .46)
        col = np.where(edge[:, None], .03, col)
        out[m] = np.clip(col[m] / np.maximum(np.array(want[1]) * GAIN, .02), 0, 1)
    if spec.get("grey"):                                       # the loose locks beside the ears as grey as the hair painted on the head
        q = ~on & (px["c"][..., 3] > .02)
        g = FT.lin(px["c"][q][:, :3]) @ np.array([.3, .6, .1])
        px["c"][q, :3] = FT.srgb(np.clip(np.array(spec["grey"]) * 1.7 * np.clip(g / max(np.median(g), 1e-3), .5, 1.6)[:, None], 0, 1))
    P.iris = np.array(spec["iris"])                             # the material draws the eye with it
    if mane.any():
        P.tone = np.median(out[mane], 0)
        P.mane = p[mane], nn[mane].astype(float)
        P.brow = p[skin & head], nn[skin & head].astype(float)
    parts = {k: middle(out[m]) for k, m in skin_parts(p, nn, r, is_, head, ez).items() if m.sum() > 200}
    P.skin = {k: [round(float(v), 4) for v in c] for k, c in parts.items()}
    far = {k: round(float(np.linalg.norm(lab(c) - lab(parts["face"]))), 1) for k, c in parts.items()}
    print("STEP skin", P.name, "distance to the face (Lab)", far, "BAD" if max(far.values()) > 6 else "ok", flush=True)
    flat = px["n"][on]
    flat[boot, :2] = .5 + (flat[boot, :2] - .5) * .2
    px["n"][on] = flat
    relief(px, pos, on, high)
    px["c"][on, :3] = FT.srgb(np.clip(out, 0, 1))
    a = px["n"][..., 3]
    a[on] = np.clip(gloss, 0, 1)


# ---------------------------------------------------------------- models

def finish_colours(pairs):
    """vertex colour as in build_people.make: red top, green lower part, blue skin, alpha roughness"""
    body, hair = (bpy.data.materials.get(k) or bpy.data.materials.new(k) for k in ("Body", "Cut"))
    rough = {"hair": .95, "prop": .8, "scan": .86}
    for low, kind in pairs:
        me = low.data
        c = np.empty(len(me.loops) * 4, np.float32)
        me.color_attributes["Col"].data.foreach_get("color", c)
        c = c.reshape(-1, 4)
        c[:, 3] = rough[kind]
        if kind == "scan":
            c[c[:, 2] > .5, 3] = .58
            eye = np.empty(len(me.polygons), bool)
            me.attributes["eye"].data.foreach_get("value", eye)
            ball = np.repeat(eye, [len(q.vertices) for q in me.polygons])
            if low.get("head"):
                v = np.empty(len(me.loops), np.int32)
                me.loops.foreach_get("vertex_index", v)
                b, r = np.ones(len(me.vertices)), np.zeros(len(me.vertices))
                np.minimum.at(b, v[~ball], c[~ball, 2])
                np.maximum.at(r, v[~ball], c[~ball, 3])
                c[~ball, 2], c[~ball, 3] = b[v[~ball]], r[v[~ball]]
            c[ball, 3] = .12
        me.color_attributes["Col"].data.foreach_set("color", c.ravel())
        alpha = any(m["alpha"] for m in me.materials)
        me.materials.clear()
        me.materials.append(hair if alpha else body)


def tidy(ob):
    me = ob.data
    for n in [u.name for u in me.uv_layers if u.name not in ("Atlas",)]:
        me.uv_layers.remove(me.uv_layers[n])
    for n in [a.name for a in me.color_attributes if a.name != "Col"]:
        me.color_attributes.remove(me.color_attributes[n])
    for n in ("eye", "rest"):
        if n in me.attributes:
            me.attributes.remove(me.attributes[n])


def join(obs, name):
    import bmesh
    skin = [o for o in obs if o.data.materials[0].name == "Body"]
    bpy.ops.object.select_all(action="DESELECT")
    if len(skin) > 1:
        for o in skin:
            o.select_set(True)
        bpy.context.view_layer.objects.active = skin[0]
        bpy.ops.object.join()
        q = bmesh.new()
        q.from_mesh(skin[0].data)
        bmesh.ops.remove_doubles(q, verts=[v for v in q.verts if v.is_boundary], dist=2e-5)
        q.to_mesh(skin[0].data)
        q.free()
        obs = [skin[0]] + [o for o in obs if o not in skin]
    return obs


def foot_shade(P):
    """soft dark spot on the ground that every figure brings along (slot Shade): in the shade nothing else ties the feet to the floor"""
    me = bpy.data.meshes.new(P.name + "_shade")
    q = [(-.52, -.34), (.58, -.34), (.58, .34), (-.52, .34)]
    me.from_pydata([(x, y, .025) for x, y in q], [], [(0, 1, 2, 3)])
    me.uv_layers.new(name="Atlas").data.foreach_set("uv", np.array([0, 0, 1, 0, 1, 1, 0, 1], np.float32))
    me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.ones(16, np.float32))
    me.materials.append(bpy.data.materials.get("Shade") or bpy.data.materials.new("Shade"))
    o = bpy.data.objects.new(me.name, me)
    bpy.context.collection.objects.link(o)
    o.vertex_groups.new(name=P.rig.names[0]).add([0, 1, 2, 3], 1.0, "REPLACE")
    return o


# corners of the mouth up, inner and outer end of the brows up, lips forward (mm): all scans have the same friendly half smile
MOODS = {"soldier_a": (1.2, 1.2, .4, 0), "soldier_h": (1.4, 1.0, 1.0, .2), "soldier_i": (.6, .4, .6, 0), "soldier_b": (-2.6, -2.0, 1.0, .5), "soldier_c": (.8, 1.8, .4, 0), "soldier_d": (1.8, .8, 1.6, 0), "soldier_f": (-2.0, -.8, 1.4, .4), "soldier_g": (-.8, 1.2, 1.8, 0),
         "mechanic_m": (-2.4, 1.6, -1.2, .6), "mechanic_f": (1.6, -1.4, 1.8, 0), "cook": (2.4, 1.6, 1.0, 0), "officer": (-2.6, -2.4, 1.6, .4), "radar": (-1.4, 1.4, -.8, 0), "sailor": (2.2, 1.0, 2.0, 0), "sport": (-1.0, -1.6, -.6, .8)}


def mood(P, obs):
    """everybody looks a little different: moves the skin at the mouth and at the brows by a few millimetres"""
    m = [v / 1000 for v in MOODS.get(P.name, (0, 0, 0, 0))]
    e = np.mean(P.face["eyes"], 0)
    n = 0
    for o in obs:
        me = o.data
        X = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", X)
        X = X.reshape(-1, 3)
        x, y, z = X[:, 0] - e[0], np.abs(X[:, 1] - e[1]), X[:, 2] - e[2]
        g = lambda a, y0, b, z0: np.exp(-(((y - y0) / a) ** 2 + ((z - z0) / b) ** 2) / 2) * (x > -.035)      # noqa: E731
        dz = m[0] * g(.011, .026, .010, -.069) + m[1] * g(.010, .014, .009, .022) + m[2] * g(.013, .044, .009, .022)
        dx = m[3] * g(.018, 0, .008, -.069)
        q = np.abs(dz) + np.abs(dx) > 1e-5
        if q.any():
            n += int(q.sum())
            X[:, 2] += dz
            X[:, 0] += dx
            me.vertices.foreach_set("co", X.ravel())
    print("STEP mood", P.name, n, "points", flush=True)


def export(P, pairs, gear):
    names = P.rig.names + ["held"]
    tris = []
    for lod, want in enumerate(LODS):
        copy = []
        for o, _ in pairs:
            if lod == 3 and o.data.materials[0].name == "Cut" and not o.get("long"):
                continue
            c = BP.link(o.copy())
            c.data = o.data.copy()
            copy.append(c)
        copy = join(copy, P.name)
        total = sum(BP.count(o) for o in copy)
        for o in copy:
            keep_groups(o, want * BP.count(o) / total)
        g = []
        for o in gear:
            if "lod" in o and o["lod"] != lod or lod > 1 and not o["gear"]:      # cards have their own second version; laces and soles are too small beyond
                continue
            c = BP.link(o.copy())
            c.data = o.data.copy()
            n = min(BP.count(o), o["want"] or 1e6)
            small = (n < 300 or "lod" in o) and lod < 2                        # frames of glasses, straps and badges fall apart when they are reduced
            keep_groups(c, max(8, n * (1.0 if small and not lod or "lod" in o else .7 if small else (.75, .3, .09, .03)[lod])))
            g.append(c)
        copy += g
        if lod < 3:
            copy.append(foot_shade(P))
        bpy.ops.object.select_all(action="DESELECT")
        for o in copy:
            o.select_set(True)
        bpy.context.view_layer.objects.active = copy[0]
        if len(copy) > 1:
            bpy.ops.object.join()
        o = copy[0]
        o.name = o.data.name = P.name
        encode(o, names, lod == 0)
        o.vertex_groups.clear()
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
        o.data.color_attributes.active_color = o.data.color_attributes["Col"]
        tris.append(BP.count(o))
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, P.name + (f"_lod{lod}" if lod else "") + ".fbx"), use_selection=True, axis_forward="X", axis_up="Z", apply_unit_scale=True,
                                 mesh_smooth_type="FACE", add_leaf_bones=False, bake_space_transform=True, colors_type="LINEAR", use_triangles=True)
        bpy.data.objects.remove(o, do_unlink=True)
    return tris


def keep_groups(ob, want):
    n = BP.count(ob)
    if n > want:
        m = ob.modifiers.new("d", "DECIMATE")
        m.ratio = want / n
        BP.apply(ob)


def make(name, spec):
    t0 = time.time()
    say = lambda *a: print("STEP", name, round(time.time() - t0), *a, flush=True)      # noqa: E731
    spec["name"] = name
    if spec.get("hathair"):
        spec["cut"] = None
    P = RB.Person(name, dict(spec, Pose=PF.Pose, pose=rest, gear=spec["gear"]))
    P.spec["name"] = name
    say("person", [(o.name, k, BP.count(o)) for o, k, _ in P.obs])
    pairs = [(o, k) for o, k, _ in P.obs]
    for o, k in pairs:
        bind(P, o)
        if k == "hair":
            o.vertex_groups.new(name="gear:-1").add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    P.face = PK.faces(P, pairs, (RB.Avatar(spec["body"]), RB.Avatar(spec.get("head") or spec["body"])))
    bone_texture(P, [o for o, _ in pairs], os.path.join(OUT, f"T_{name}_B.exr"))
    if "--bones" in ARGS:                                      # only the poses are new
        return
    BP.gpu()
    BP.SIZE = 1024                                             # 15 figures share 25 MB; 2048 shows no more than this at 2 m
    if "--shape" not in ARGS:                                  # else: the picture of the last run stays (same pieces, same places)
        BP.atlas(P, pairs)
        np.savez(os.path.join(OUT, name + "_uv.npz"), **{o.name: np.array([tuple(q.uv) for q in o.data.uv_layers["Atlas"].data], np.float32) for o, _ in pairs})
        px = bake_all(P, pairs)
        px["n"][..., 2] = .3 + .7 * np.clip(px["o"][..., 0], 0, 1)
        px["n"][..., 3] = 1
        pos, nor, reg, bone = maps(P, pairs, BP.SIZE)
        px["c"][..., 3] = np.where(reg >= 0, 1, px["a"][..., 0])
        np.savez(os.path.join(OUT, name + "_raw.npz"), c=(px["c"] * 65535).astype(np.uint16), n=(np.clip(px["n"], 0, 1) * 65535).astype(np.uint16), pos=pos.astype(np.float32), nor=nor.astype(np.float16), reg=reg, bone=bone)
        say("baked")
    else:
        z = np.load(os.path.join(OUT, name + "_uv.npz"))
        for o, _ in pairs:
            uv = o.data.uv_layers.new(name="Atlas")
            uv.data.foreach_set("uv", z[o.name].ravel())
        z = np.load(os.path.join(OUT, name + "_raw.npz"))
        px = {k: z[k].astype(np.float32) / 65535 for k in "cn"}
        pos, nor, reg, bone = z["pos"], z["nor"].astype(np.float32), z["reg"], z["bone"]
    paint(P, px, pos, nor, reg, bone)
    cards = name in FD.STYLE and getattr(P, "mane", None) is not None
    tile = FD.tile(P.tone, len(name)) if cards else None
    if cards:
        import make_fort_people_textures as FT
        tile[0][..., :3] = FT.srgb(tile[0][..., :3])
    px = PK.repack(P, pairs, px, tile)
    write(px["c"], os.path.join(OUT, f"T_{name}_C.png"))
    write(px["n"], os.path.join(OUT, f"T_{name}_N.png"))
    say("painted")
    patch(P, pairs)
    tailor(P, pairs)
    gear = FG.build(P)                                         # only now: it must not cast shade on the body or get into its picture
    for o in gear:
        bind(P, o, o["bone"] or None)
        o.vertex_groups.new(name=f"gear:{o['gear']}").add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    more = FD.hair(P, P.tile) if cards else []
    for o in more:
        bind(P, o, "head")
        o.vertex_groups.new(name=f"gear:{o['gear']}").add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    gear = more + gear
    say("gear", len(gear), sum(BP.count(o) for o in gear))
    finish_colours(pairs)
    mood(P, [o for o, _ in pairs] + gear)
    for o, _ in pairs:
        tidy(o)
    tris = export(P, pairs, gear)
    json.dump({"iris": [round(float(v), 4) for v in P.iris], "tris": tris, "top": spec.get("top", CAMO), "low": spec.get("low", CAMO), "gain": GAIN, "slots": ["Body"] + (["Cut"] if more or any(k == "hair" for _, k in pairs) else []) + ["Gear", "Shade"], "bones": len(P.rig.names) + 1, "rows": rows()[1], "scale": P.pose.k, "face": P.face, "arm": arm(P), "skin": P.skin}, open(os.path.join(OUT, name + ".json"), "w"), indent=1)
    say("done", tris)


def arm(P):
    """shoulder (y, z) and direction (y, z) of the left arm in the rest pose: the painted-on stripes of a sailor's shirt go round the sleeve"""
    a, e = (np.array(P.rig.joint(b + ".L") + P.rig.move) for b in ("upperarm01", "wrist"))
    d = (e - a) / np.linalg.norm(e - a)
    return [float(v) for v in (a[1], a[2], d[1], d[2])]


def tables():
    """what the game and the other scripts have to know"""
    R, total = rows()
    f = os.path.join(HERE, "fort_people.json")
    J = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
    J["clips"] = {k: {"row": a, "frames": n, "rate": round(r, 4), "metres": w, "item": bits(ITEM.get(k, ""))} for k, (a, n, r, w) in R.items()}
    J["hats"], J["gear"] = FG.HATS, {k: 1 << (i - 1) for k, i in FG.IDS.items()}
    J["figures"] = {}
    for n, s in FIGURES.items():
        g = os.path.join(OUT, n + ".json")
        i = json.load(open(g)) if os.path.exists(g) else {}
        J["figures"][n] = {"mesh": f"/Game/Flight/Fort/People/SM_{n}", "what": s.get("what", ""), "looks": [bits(x) for x in s["looks"]], "look_names": s["looks"], "gear": s["gear"], "owned": bits("+".join(s["gear"])), "top": s.get("top", CAMO), "low": s.get("low", CAMO), "triangles": i.get("tris"), "scale": 1.0}
    json.dump(J, open(f, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    first = [n for n in FIGURES if n.startswith("soldier")]
    names = first + [n for n in FIGURES if n not in first]
    L = ["// written by Tools/build_fort_people.py (--tables), do not edit", "static const FFortClip FortClips[] = {"]
    L += [f'\t{{ TEXT("{k}"), {a}, {n}, {r:.4f}f, {w:.3f}f, {bits(ITEM.get(k, ""))} }},' for k, (a, n, r, w) in R.items()] + ["};", ""]
    L += ["static const TCHAR* const FortFigures[] = { " + ", ".join(f'TEXT("{n}")' for n in names) + " };", f"static constexpr int32 NumFortSoldiers = {len(first)};", ""]
    L += ["struct FFortGear { const TCHAR* Figure; int32 Gear; };", "static const FFortGear FortLooks[] = {"]
    L += [f'\t{{ TEXT("{n}"), {g} }},' for n in names for g in J["figures"][n]["looks"]] + ["};", ""]
    L += ["struct FFortCloth { const TCHAR* Figure; float Top[3], Low[3]; };", "static const FFortCloth FortCloth[] = {"]
    L[-2:-2] = [f"static constexpr int32 FortHands = {HANDS};      // everything that is held", "static const FFortGear FortOwned[] = {"] + [f'\t{{ TEXT("{n}"), {bits("+".join(FIGURES[n]["gear"]))} }},' for n in names] + ["};", ""]
    v = lambda c: "{ " + ", ".join(f"{x:.3f}f" for x in c) + " }"      # noqa: E731
    L += [f'\t{{ TEXT("{n}"), {v(J["figures"][n]["top"])}, {v(J["figures"][n]["low"])} }},' for n in names] + ["};", ""]
    new = "\n".join(L)
    f = os.path.join(os.path.dirname(HERE), "Source", "SpeedSeatFlight", "FortPeopleClips.inl")
    if not os.path.exists(f) or open(f, encoding="utf-8").read() != new:
        open(f, "w", encoding="utf-8", newline="\n").write(new)


def main():
    if "--tables" in ARGS:
        return tables()
    names = [n for a in ARGS if not a.startswith("--") for n in a.split(",")] or list(FIGURES)
    os.makedirs(OUT, exist_ok=True)
    if os.environ.get("FORT_PEOPLE_OUT"):                      # a trial build: its own table for the preview and the check
        json.dump({"clips": {k: {"row": a, "frames": n, "rate": round(r, 4), "metres": w, "item": bits(ITEM.get(k, ""))} for k, (a, n, r, w) in rows()[0].items()},
                   "hats": FG.HATS, "gear": {k: 1 << (i - 1) for k, i in FG.IDS.items()}, "figures": json.load(open(os.path.join(HERE, "fort_people.json"), encoding="utf-8"))["figures"]}, open(os.path.join(OUT, "clips.json"), "w"))
    for n in names:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o, do_unlink=True)
        for b in (bpy.data.images, bpy.data.meshes, bpy.data.materials):
            for x in list(b):
                b.remove(x)
        RB.Avatar.cache.clear()
        WEIGHTS.clear()
        try:
            make(n, dict(FIGURES[n]))
        except Exception:                                      # noqa: BLE001
            import traceback
            traceback.print_exc()
    if not os.environ.get("FORT_PEOPLE_OUT"):                  # a trial build beside the real one leaves the tables of the game alone
        tables()


if __name__ == "__main__":
    main()
