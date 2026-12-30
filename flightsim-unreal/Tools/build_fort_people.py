"""The garrison of Isla Tormenta: Rocketbox avatars (MIT, people_rb.py) in a made-up ochre and olive uniform, equipment made here.

    blender -b -P Tools/build_fort_people.py -- [name,...] [--rough] [--shape] [--bones] [--tables]

Unlike the villagers a figure is ONE mesh in its rest pose. Its bones' matrices for all poses and cycles (fort_people_clips.py) lie in a small
float picture T_<name>_B.exr that the vertex shader reads: 3 pixels per bone, one row per pose. So every figure can do everything, all of them
are instances, and a whole new pose costs a few kB.
Mesh: UV0 texture, UV1 and UV2 four times bone + weight, UV3.x number of the piece of equipment (0 always seen, -1 hair that a hat hides).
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

sys.modules["build_people"] = BP
OUT = os.path.join(HERE, "out", "fort_people")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ROUGH = "--rough" in ARGS
C0 = np.array((0.0, 0.0, 1.0))                                 # the bones turn about this point: small numbers in the half floats
LODS = (15000, 4200, 1100, 260)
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
    "soldier_a": {"what": "Soldat, Feldanzug, langer Ärmel", "body": "Wood_Male_01", "head": "Business_Male_05", "tone": PF.MID, "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.24, -.35, 0.2), "camo": ("top", "low"),
                  "gear": "cap beret helmet headset glasses vest backpack scarf crate mug binoculars".split(),
                  "looks": ["cap", "beret", "helmet+vest", "cap+glasses+scarf", "helmet", "beret+scarf", "cap+backpack", "vest+glasses", "scarf"]},
    "soldier_b": {"what": "Soldat, kurzer Ärmel, Bart", "body": "Male_Adult_11", "head": "Male_Adult_12", "bare": SHORT, "dye": ("top", "low"), "face": (0.4, -.35, 0.25), "top": TAN, "low": CAMO, "camo": ("low",),
                  "gear": "cap beret helmet glasses vest backpack scarf crate mug rod fork".split(),
                  "looks": ["cap", "helmet+vest+scarf", "beret+glasses", "cap+vest", "helmet+backpack", "cap+scarf", "beret+scarf"]},
    "soldier_c": {"what": "Soldat, Feldjacke, rothaarig", "body": "Construction_Male_02", "head": "Male_Adult_11", "without": ("helmet",), "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.32, -.35, 0.3), "top": CAMO, "low": OLIVE, "camo": ("top",), "no_red": (.16, .20, .26),
                  "gear": "cap beret helmet headset glasses vest backpack scarf crate mug clipboard".split(),
                  "looks": ["beret", "cap+glasses", "scarf", "helmet+vest", "cap+backpack+scarf", "headset+glasses", "beret+vest"]},
    "soldier_d": {"what": "Soldat, T-Shirt, Zopf", "body": "Male_Adult_09", "tone": PF.LIGHT, "bare": SHORT, "dye": ("top", "low"), "face": (0.4, -.35, 0.3), "top": DRAB, "low": CAMO, "camo": ("low",), "flatten": ("top",),
                  "gear": "cap helmet glasses vest scarf crate mug cards fork".split(),
                  "looks": ["", "cap", "glasses", "cap+vest", "scarf+glasses", "helmet+vest"]},
    "soldier_f": {"what": "Soldatin, Jacke, Cargohose, Stiefel", "body": "Female_Adult_04", "flat": .045, "head": "Female_Adult_07", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.32, -.35, 0.25), "camo": ("low",), "top": KHAKI, "low": CAMO,
                  "gear": "cap beret helmet headset glasses vest backpack scarf crate mug binoculars".split(),
                  "looks": ["cap", "beret+scarf", "glasses", "helmet+vest", "beret", "cap+backpack", "scarf+headset"]},
    "soldier_g": {"what": "Soldatin, aufgekrempelte Ärmel", "body": "Female_Adult_01", "head": "Business_Female_01", "tone": PF.DARK, "bare": ("hand", "forearm", "neck"), "dye": ("top", "low"), "face": (0.48, -.35, 0.3), "camo": ("top", "low"),
                  "gear": "cap beret helmet glasses vest backpack scarf crate mug clipboard fork".split(),
                  "looks": ["beret", "cap+glasses", "vest+cap", "scarf", "helmet+vest", "beret+backpack"]},
    "mechanic_m": {"what": "Mechaniker, Overall mit Werkzeuggürtel, eigene Mütze", "body": "Construction_Male_03", "without": ("helmet",), "head": "Male_Adult_17", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.24, -.35, 0.25), "no_red": (.16, .20, .26), "top": OLIVE, "low": OLIVE, "camo": (), "oil": 1.0,
                   "gear": "headset glasses wrench mug scarf".split(), "looks": ["", "headset", "scarf", "glasses", "headset+scarf"]},
    "mechanic_f": {"what": "Mechanikerin, Trägerhemd", "body": "Sports_Female_02", "head": "Female_Adult_12", "tone": PF.LIGHT, "bare": (*SHORT, "chest"), "dye": ("top", "low"), "face": (0.48, -.35, 0.35), "top": SAND, "low": OLIVE, "camo": (), "oil": .8,
                   "gear": "cap headset glasses wrench mug scarf fork".split(), "looks": ["cap", "headset", "scarf", "cap+scarf", ""]},
    "cook": {"what": "Koch", "body": "Business_Male_06", "head": "Male_Adult_14", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.64, -.35, 0.4), "top": WHITE, "low": (.10, .10, .10), "camo": (), "dirt": .5,
             "gear": "chef apron ladle mug moustache cards".split(), "looks": ["chef+apron+moustache", "apron+moustache"]},
    "officer": {"what": "Kommandant", "body": "Pilot_Male_03", "without": ("helmet",), "head": "Male_Adult_03", "bare": SHORT, "dye": ("top", "low"), "face": (0.32, -.35, 0.35), "top": TAN, "low": OLIVE, "camo": (), "dirt": .25, "ribbons": True,
                "gear": "officer glasses moustache binoculars mug clipboard".split(), "looks": ["officer+moustache", "officer+moustache+glasses", "moustache"]},
    "radar": {"what": "Radartechnikerin", "body": "Medical_Female_01", "head": "Female_Adult_02", "bare": SHORT, "dye": ("top", "low"), "face": (0.24, -.35, 0.2), "top": TAN, "low": DRAB, "camo": (), "dirt": .3,
              "gear": "headset glasses badge mug clipboard".split(), "looks": ["headset+badge", "badge", "headset"]},
    "sailor": {"what": "Matrose, Ringelhemd", "body": "Male_Adult_06", "head": "Male_Adult_16", "bare": ("hand", "neck"), "dye": ("top", "low"), "face": (0.56, -.35, 0.3), "top": WHITE, "low": NAVY, "camo": (), "stripes": NAVY, "dirt": .5,
               "gear": "sailor scarf crate glasses mug cards rod fork".split(), "looks": ["sailor", "sailor+scarf", "scarf", "sailor+glasses"]},
    "sport": {"what": "Freiwache: Trägerhemd und kurze Hose", "body": "Sports_Male_04", "head": "Male_Adult_13", "bare": (*SHORT, "chest", "leg", "knee"), "dye": ("top", "low"), "face": (0.56, -.35, 0.3), "top": TAN, "low": OLIVE, "camo": (), "dirt": .5, "flatten": ("top",), "shoes_white": True,
              "gear": "cap glasses mug cards towel fork".split(), "looks": ["", "glasses", "cap", "cap+glasses"]},
}
FORMAL = ("cook", "officer")                                   # there is only one of them


ITEM = {"carry_walk": "crate", "mug": "mug", "clipboard": "clipboard", "binoculars": "binoculars", "stir": "ladle", "work": "wrench", "kneel": "wrench", "cards": "cards", "eat": "fork", "fish": "rod", "sunbathe": "towel"}      # what a clip holds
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
    out, k = [], P.pose.k
    for name, (poses, _, way) in FC.CLIPS.items():
        for i, f in enumerate(poses):
            P.rig.turn, P.rig.mats = {}, {}
            P.pose.held, P.pose.fly = None, 0.0
            f(P.pose)
            M = P.rig.matrices()
            S = M.copy()
            S[:, :3, 3] = M[:, :3, 3] - M[:, :3, :3] @ rest_move
            Y = np.einsum("vb,bij,vj->vi", W, S[:, :3, :3], X) + W @ S[:, :3, 3]
            lo = Y[:, 2].min()
            if name.startswith("run"):                         # between the steps he flies: only the foot below the ground is lifted
                lo = min(lo, 0.0)
            S[:, 2, 3] -= lo
            H = np.eye(4) if P.pose.held is None else np.array(P.pose.held)
            H = H.copy()
            H[2, 3] -= lo
            S = np.concatenate([S, H[None]])
            S[:, :3, 3] += S[:, :3, :3] @ C0 - C0
            out.append(S[:, :3, :].reshape(-1, 4))             # bones * 3 pixels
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


def encode(ob, names):
    """bones and weights of every point into the texture points"""
    me = ob.data
    n = len(me.vertices)
    W, G = np.zeros((n, len(names))), np.zeros(n)
    of = {g.index: names.index(g.name) if g.name in names else -100 - int(g.name[5:]) for g in ob.vertex_groups if g.name in names or g.name.startswith("gear:")}
    for v in me.vertices:
        for g in v.groups:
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
    for nm, uv in (("Bone0", E[:, :2]), ("Bone1", E[:, 2:]), ("Gear", np.stack([G, np.zeros(n)], 1))):
        q = uv[vi].copy()
        q[:, 1] = 1 - q[:, 1]                                  # the import turns V upside down
        (me.uv_layers.get(nm) or me.uv_layers.new(name=nm)).data.foreach_set("uv", q.astype(np.float32).ravel())


# ---------------------------------------------------------------- texture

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


def write(q, n, path):
    m = q.shape[0]
    if n < m:
        q = q.reshape(n, m // n, n, m // n, 4).mean((1, 3))
    im = bpy.data.images.new("s", n, n, alpha=True, float_buffer=False)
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
            q = q * pat[m] / np.array(CAMO)
        if spec.get("stripes") and k == 1:
            along = np.where(is_("upperarm", "lowerarm")[m], np.minimum(np.linalg.norm(p[m] - sh, axis=1), np.linalg.norm(p[m] - sh * (1, -1, 1), axis=1)) + .021, p[m][:, 2] - .3)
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
    foot = (r == 0) & is_("foot", "toe") | (r == 0) & is_("lowerleg") & (p[:, 2] < knee - .05)
    if spec.get("shoes_white"):
        foot[:] = False
    if foot.any():
        t = np.clip(y[foot] / max(np.median(y[foot]), .01), .25, 1.9) ** .8
        sole = p[foot][:, 2] < .022
        col = np.where(sole[:, None], (.020, .018, .016), spec.get("boots", (.085, .050, .026)))
        q = col * t[:, None] * (.93 + .14 * f3[foot])[:, None]
        d = np.clip((f1[foot] * .5 + f2[foot] * .5 - .16 - (p[foot][:, 2] - .03) * 3.5) / .55, 0, 1)[:, None] * .55      # a haze of dust, no spots
        out[foot] = q * (1 - d) + np.array((.24, .165, .10)) * d
        gloss[foot] = .75 + .3 * d[:, 0]
    skin = r == 3
    out[skin] *= (1 + (f3[skin] - .5) * .16 + (f4[skin] - .5) * .14)[:, None] * (1 + (f2[skin] - .5)[:, None] * np.array((.06, -.05, -.05)))      # skin is never one colour
    if spec.get("oil"):                                        # greasy hands, a smear on the cheek
        H = J("head")
        hand = skin & is_("wrist", "finger")
        o = np.clip((f2 * .5 + f3 * .5 - .50) / .12, 0, 1) * (hand * .55 + skin * .5 * np.exp(-(((p[:, 0] - H[0] - .07) / .03) ** 2 + ((p[:, 1] - .045) / .016) ** 2 + ((p[:, 2] - H[2] - .055) / .012) ** 2)))
        out = out * (1 - .70 * o)[:, None]
    # emblem on both sleeves, as a sewn patch
    em = np.load(os.path.join(OUT, "emblem.npy")).astype(float) / 255
    if spec.get("patch", True) and spec["name"] not in ("cook", "sport"):
        for s, sg in (("L", 1), ("R", -1)):
            a, e = J("upperarm01." + s), J("lowerarm01." + s)
            ax = (e - a) / np.linalg.norm(e - a)
            side = np.cross(ax, (1, 0, 0)) * sg
            side = -side if side[1] * sg < 0 else side
            q = p - (a + ax * .105)
            u, v = q[:, 0] * -sg / .066 + .5, q @ ax / .066 + .5
            m = (u > 0) & (u < 1) & (v > 0) & (v < 1) & (nn @ side > .25) & is_("upperarm", "clavicle") & (r == 1)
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
    px["c"][on, :3] = FT.srgb(out)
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
    q = [(-.40, -.36), (.46, -.36), (.46, .36), (-.40, .36)]
    me.from_pydata([(x, y, .025) for x, y in q], [], [(0, 1, 2, 3)])
    me.uv_layers.new(name="Atlas").data.foreach_set("uv", np.array([0, 0, 1, 0, 1, 1, 0, 1], np.float32))
    me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.ones(16, np.float32))
    me.materials.append(bpy.data.materials.get("Shade") or bpy.data.materials.new("Shade"))
    o = bpy.data.objects.new(me.name, me)
    bpy.context.collection.objects.link(o)
    o.vertex_groups.new(name=P.rig.names[0]).add([0, 1, 2, 3], 1.0, "REPLACE")
    return o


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
            c = BP.link(o.copy())
            c.data = o.data.copy()
            n = min(BP.count(o), o["want"] or 1e6)
            small = n < 300 and lod < 2                        # frames of glasses, straps and badges fall apart when they are reduced
            keep_groups(c, max(8, n * (1.0 if small and not lod else .7 if small else (.75, .3, .09, .03)[lod])))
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
        encode(o, names)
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
    bone_texture(P, [o for o, _ in pairs], os.path.join(OUT, f"T_{name}_B.exr"))
    if "--bones" in ARGS:                                      # only the poses are new
        return
    BP.gpu()
    BP.SIZE = 1024                                             # 13 figures share 25 MB; 2048 shows no more than this at 2 m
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
    n = px["c"].shape[0]
    write(px["c"], n, os.path.join(OUT, f"T_{name}_C.png"))
    write(px["n"], n // 2, os.path.join(OUT, f"T_{name}_N.png"))
    say("painted")
    gear = FG.build(P)                                         # only now: it must not cast shade on the body or get into its picture
    for o in gear:
        bind(P, o, o["bone"] or None)
        o.vertex_groups.new(name=f"gear:{o['gear']}").add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    say("gear", len(gear), sum(BP.count(o) for o in gear))
    finish_colours(pairs)
    for o, _ in pairs:
        tidy(o)
    tris = export(P, pairs, gear)
    json.dump({"tris": tris, "top": spec.get("top", CAMO), "low": spec.get("low", CAMO), "gain": GAIN, "slots": ["Body"] + (["Cut"] if any(k == "hair" for _, k in pairs) else []) + ["Gear", "Shade"], "bones": len(P.rig.names) + 1, "rows": rows()[1], "scale": P.pose.k}, open(os.path.join(OUT, name + ".json"), "w"), indent=1)
    say("done", tris)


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
    tables()


if __name__ == "__main__":
    main()
