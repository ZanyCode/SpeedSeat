"""Unwraps, bakes and paints the Apache, exports the FBX files and takes pictures. Called by build_apache.py.

One atlas for everything outside. Blender bakes where each texel lies on the machine, which way it faces, what it is made of and how
much sky it sees; the paint is then computed from these places, so that panel lines and dirt run on across the seams of the atlas.
T_Apache_N is in DirectX style (green down), T_Apache_ORM = occlusion, roughness, metal.
"""
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE = 1024 if "--small" in sys.argv else 2048 if "--mid" in sys.argv else 4096
# parts that would throw shade on others while the sky is baked are lifted away from them
AWAY = {"Blade": (0, 30, 0), "TailRotor": (0, 20, 0), "Missile": (0, 40, 0), "Rocket": (0, 44, 0), "MainWheel": (0, 24, 0), "TailWheel": (0, 26, 0), "Hub": (0, 0, 0), "Radome": (0, 0, 0)}


def principled(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m


def unwrap(obs):
    for o in bpy.context.view_layer.objects:
        o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]
    for o in obs:
        o.data.uv_layers.active_index = 0
        o.data.uv_layers[0].active_render = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.2, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=0.0010, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")
    area = 0.0
    for o in obs:
        uv = np.empty(len(o.data.loops) * 2)
        o.data.uv_layers[0].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        for p in o.data.polygons:
            q = uv[list(p.loop_indices)]
            x, y = q[:, 0], q[:, 1]
            area += abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2
    print("atlas used: %.0f %%" % (area * 100))


def bake(obs, what, size, samples=1):
    img = bpy.data.images.new("bake_" + what, size, size, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    img.generated_color = (0, 0, 0, 0)
    m = new_mat("bake_" + what)
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    if what != "AO":
        em = nt.nodes.new("ShaderNodeEmission")
        if what != "Normal":
            src = nt.nodes.new("ShaderNodeVertexColor")
            src.layer_name = what
            nt.links.new(src.outputs[0], em.inputs[0])
        else:
            src = nt.nodes.new("ShaderNodeNewGeometry")
            nt.links.new(src.outputs[what], em.inputs[0])
        nt.links.new(em.outputs[0], out.inputs[0])
    nt.nodes.active = tex
    for o in obs:
        o.data.materials.clear()
        o.data.materials.append(m)
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 0
    bpy.ops.object.bake(type="AO" if what == "AO" else "EMIT", use_clear=False)
    a = np.empty(size * size * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(size, size, 4)[::-1]      # row 0 = top


def spread(mask, arrays, n):
    """islands grow by n texels into the gaps"""
    for _ in range(n):
        if mask.all():
            break
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
            m = np.roll(mask, d, ax)
            new = m & ~mask
            for a in arrays:
                a[new] = np.roll(a, d, ax)[new]
            mask = mask | new
    return mask


# ------------------------------------------------------------------ paint
def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Noise:
    def __init__(self, seed):
        self.g = np.random.default_rng(seed).random((32, 32, 32), np.float32)

    def __call__(self, x, y, z, f):
        out = 0
        q = [np.asarray(v * f, np.float32) for v in (x, y, z)]
        i = [np.floor(v).astype(np.int32) for v in q]
        t = [v - k for v, k in zip(q, i)]
        t = [v * v * (3 - 2 * v) for v in t]
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    w = (t[0] if a else 1 - t[0]) * (t[1] if b else 1 - t[1]) * (t[2] if c else 1 - t[2])
                    out = out + w * self.g[(i[0] + a) & 31, (i[1] + b) & 31, (i[2] + c) & 31]
        return out

    def fbm(self, x, y, z, f, n=4):
        s, w, t = 0, 0.5, 0
        for k in range(n):
            s = s + w * self(x + 3.1 * k, y + 7.7 * k, z + 1.3 * k, f * 2 ** k)
            t += w
            w /= 2
        return s / t


def words(text, size_px, font):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(font, size_px)
    l, t, r, b = f.getbbox(text)
    im = Image.new("L", (r - l + 8, b - t + 8), 0)
    ImageDraw.Draw(im).text((4 - l, 4 - t), text, 255, font=f)
    return np.asarray(im, np.float32) / 255


def paint(P, N, kind, ao, KINDS, part_of):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    nx, ny, nz = N[:, 0], N[:, 1], N[:, 2]
    K = {k: kind == i for i, k in enumerate(KINDS)}
    n1, n2 = Noise(3), Noise(8)
    big, mid, fine = n1.fbm(x, y, z, 0.7, 4), n2.fbm(x, y, z, 4.0, 4), n1.fbm(x, y, z, 40.0, 3)
    streak = n2.fbm(x * 1.0, y * 9, z * 9, 2.2, 4)      # drawn out along the machine by the wind
    drip = n1.fbm(x * 9, y * 9, z * 0.9, 1.6, 4)
    n = len(x)
    col, rough, metal, hgt = np.zeros((n, 3), np.float32), np.full(n, 0.6, np.float32), np.zeros(n, np.float32), np.zeros(n, np.float32)

    def put(k, c, r, m=0.0):
        q = K[k]
        col[q], rough[q], metal[q] = c, r, m
    put("Paint", (0.112, 0.117, 0.070), 0.64)
    put("Pod", (0.072, 0.080, 0.060), 0.50)
    put("Walk", (0.030, 0.031, 0.027), 0.92)
    put("Metal", (0.21, 0.205, 0.195), 0.45, 0.85)
    put("Rubber", (0.020, 0.0195, 0.019), 0.88)
    put("Black", (0.021, 0.0215, 0.022), 0.55)
    put("Missile", (0.052, 0.058, 0.030), 0.50)
    put("Seeker", (0.020, 0.021, 0.024), 0.16)
    put("Lens", (0.040, 0.034, 0.055), 0.07, 0.9)      # coated glass
    put("Hot", (0.150, 0.122, 0.098), 0.50, 0.75)
    put("Red", (0.62, 0.012, 0.010), 0.12)
    put("Green", (0.010, 0.42, 0.10), 0.12)
    put("White", (0.30, 0.30, 0.275), 0.55)
    put("Blade", (0.019, 0.020, 0.0195), 0.80)
    put("Hole", (0.0035, 0.0035, 0.0035), 0.95)
    air = part_of == 0
    skin = (K["Paint"] | K["Walk"] | K["Pod"])
    # ---- panels of the airframe: joints at fixed places along the machine, and stringers between them
    line = np.zeros(n, np.float32)
    shade = np.zeros(n, np.float32)
    W = 0.0042
    up, side = np.abs(nz) > 0.72, np.abs(ny) > 0.45
    rows = [4.30, 3.72, 3.18, 2.70, 2.05, 1.50, 0.98, 0.42, -0.20, -0.85, -1.45, -2.05, -2.62, -3.25, -4.05, -4.95, -5.90, -6.80, -7.62, -8.30]
    wing_ = air & (np.abs(y) > 1.0) & (x > -1.5) & (x < 0.7) & (z > -0.62) & (z < -0.15)
    fus = air & ~wing_ & (np.abs(y) < 1.4) & skin
    cell = np.zeros(n, np.int32)
    weak = {4.30: 0.25, 3.18: 0.3, 2.05: 0.0, 1.50: 0.8, 0.98: 0.3, -0.20: 0.0, -0.85: 0.9, -1.45: 0.0, -2.05: 0.35, -3.25: 0.3, -4.95: 0.35, -6.80: 0.35, -8.30: 0.3}      # most joints are only just seen
    for i, r in enumerate(rows):
        d = np.abs(x - r)
        line = np.maximum(line, weak.get(r, 1.0) * np.where(fus & (z < 2.2) & (np.abs(nx) < 0.9), smooth(d, W, W * 0.45), 0))
        cell += (x > r).astype(np.int32)
    def along(z0, x0, x1, tilt=0.0):
        nonlocal line, cell
        q = fus & side & (x > x0) & (x < x1)
        at = z0 + tilt * (x - x0)
        line = np.maximum(line, np.where(q, smooth(np.abs(z - at), W, W * 0.45), 0))
        cell += np.where(fus & side & (z > at), 37, 0)
    along(0.05, -2.62, 0.42)
    along(-0.48, -2.6, 4.2)
    along(0.94, -1.2, 1.2)
    along(-0.06, -8.2, -3.2, -0.055)
    for s, r0 in ((1, 0.0), (-1, 0.0)):
        q = wing_ & up & skin
        for yy in (1.02, 1.42, 1.98, 2.45):
            line = np.maximum(line, np.where(q, smooth(np.abs(np.abs(y) - yy), W, W * 0.45), 0))
        for xx in (0.10, -0.55):
            line = np.maximum(line, np.where(q, smooth(np.abs(x - xx), W, W * 0.45), 0))
    fin = air & (x < -7.6) & (np.abs(ny) > 0.75) & (z > 0.55) & skin
    for zz in (0.70, 1.15, 1.60, 2.05):
        line = np.maximum(line, np.where(fin, smooth(np.abs(z - zz), W, W * 0.45), 0))
    line = np.maximum(line, np.where(fin, smooth(np.abs(x - (-9.15 - 0.28 * (z - 0.6))), W, W * 0.45), 0))      # hinge of the trailing edge
    st = part_of == 5      # stabilator: joints of the sheets, the flap behind them
    for xx in (0.42, -0.22):
        line = np.maximum(line, np.where(st & up, smooth(np.abs(x - xx), W * 1.3, W * 0.5), 0))
    for yy in (0.16, 0.62, 1.10, 1.56):
        line = np.maximum(line, np.where(st & up & (x > -0.22), smooth(np.abs(np.abs(y) - yy), W, W * 0.45), 0))
    cell += np.where(st | fin, (np.floor((np.abs(y) - 0.16) / 0.47) * 3 + np.floor((z - 0.70) / 0.45) * 5 + 11 * (x < np.where(st, -0.22, -9.15 - 0.28 * (z - 0.6)))).astype(np.int32), 0)
    # ---- doors and covers: rounded rectangles seen from the side or from above
    def door(a0, a1, b0, b1, r, where, u, v, screws=0.11, sink=0.0):
        nonlocal line, hgt
        du, dv = np.abs(u - (a0 + a1) / 2) - (a1 - a0) / 2 + r, np.abs(v - (b0 + b1) / 2) - (b1 - b0) / 2 + r
        d = np.hypot(np.maximum(du, 0), np.maximum(dv, 0)) + np.minimum(np.maximum(du, dv), 0) - r
        line = np.where(where & (d < 0), line * 0.0, line)      # joints end at the frame of a door
        line = np.maximum(line, np.where(where, smooth(np.abs(d), W * 1.5, W * 0.6), 0))
        nearedge[:] = np.maximum(nearedge, np.where(where, smooth(np.abs(d + 0.006), 0.020, 0.004), 0))
        shade[:] = np.where(where & (d < 0), shade + 0.035 * math.sin(a0 * 91 + b0 * 37), shade)
        if screws:
            g = np.abs(d + 0.022)
            per = np.where(du > dv, v, u)
            k = np.abs((per / screws) % 1 - 0.5) * screws
            dot = np.hypot(g, k)
            rivet[:] = np.maximum(rivet, np.where(where, smooth(dot, 0.0075, 0.0045), 0))
    rivet = np.zeros(n, np.float32)
    nearedge = np.zeros(n, np.float32)
    sd = fus & side
    for a in ((3.80, 4.20, -0.70, -0.42), (2.85, 3.55, -0.78, -0.40), (1.75, 2.60, -0.78, -0.40), (0.60, 1.35, -0.74, -0.42), (-0.70, -0.25, -0.40, -0.10), (-1.35, -0.95, -0.55, -0.15), (-2.45, -1.75, -0.30, 0.22),
              (-3.85, -3.45, -0.22, 0.22), (-4.75, -4.25, -0.02, 0.28), (-7.35, -6.95, 0.14, 0.36)):
        door(*a, 0.045, sd, x, z)
    for a in ((-0.55, 0.30, 0.50, 0.92), (-1.35, -0.70, 0.50, 0.92)):
        door(*a, 0.05, sd & (np.abs(y) > 1.0), x, z, 0.09)
    for a in ((0.10, 0.80, 0.76, 1.12), (-0.75, -0.15, 0.74, 1.08), (-1.95, -1.25, 0.62, 0.94)):
        door(*a, 0.05, sd & (np.abs(y) < 0.56), x, z, 0.09)
    top = fus & (nz > 0.6)
    for a in ((-1.30, -0.50, 0.66, 1.18), (-0.40, 0.25, 0.66, 1.18)):
        door(*a, 0.05, top & (z > 0.9), x, np.abs(y))
    low = fus & (nz < -0.7)
    for a in ((0.2, 0.9, -0.28, 0.28), (-1.3, -0.6, -0.26, 0.26), (3.45, 4.0, -0.2, 0.2), (-2.4, -1.8, -0.18, 0.18)):
        door(*a, 0.05, low, x, y)
    door(-0.9, -0.3, 1.5, 1.95, 0.04, wing_ & (nz < -0.6), x, np.abs(y))
    # ---- rivets along the joints
    for r in rows:
        for off in (0.028, -0.028):
            if weak.get(r, 1.0) < 0.5:
                continue
            dot = np.hypot(x - r - off, (np.abs(np.where(side, z, y)) / 0.055 % 1 - 0.5) * 0.055)
            rivet = np.maximum(rivet, np.where(fus & (np.abs(nx) < 0.85), smooth(dot, 0.0062, 0.0036), 0))
    door(-8.95, -8.60, 0.82, 1.08, 0.04, fin, x, z)
    for yy in (0.16, 0.62, 1.10, 1.56):
        dot = np.hypot(np.abs(y) - yy - 0.025, ((x / 0.05) % 1 - 0.5) * 0.05)
        rivet = np.maximum(rivet, np.where(st & up & (x > -0.22), smooth(dot, 0.0062, 0.0036), 0))
    for zz in (0.70, 1.15, 1.60, 2.05):
        dot = np.hypot(z - zz - 0.025, ((x / 0.055) % 1 - 0.5) * 0.055)
        rivet = np.maximum(rivet, np.where(fin, smooth(dot, 0.0062, 0.0036), 0))
    # ---- paint that has been outside for a while
    pan = (((cell * 7919) % 97) / 97.0 - 0.5).astype(np.float32)
    v = 1 + 0.10 * pan + shade * 2.0 + 0.30 * (big - 0.5) + 0.12 * (mid - 0.5) + 0.07 * (fine - 0.5)
    q = skin | K["Missile"]
    col[q] *= v[q, None]
    # camouflage: three tones in large soft shapes that run across all joints
    c1, c2 = n2.fbm(x * 0.9 + 1.7, y * 0.9, z * 1.3, 0.92, 2), n1.fbm(x * 0.9 + 7, y * 0.8, z * 1.3 - 4, 0.85, 2)
    edge_ = 0.011
    dark = smooth(c1 + 0.03 * (mid - 0.5), 0.520 - edge_, 0.520 + edge_)
    sand = smooth(c2 + 0.03 * (mid - 0.5), 0.545 - edge_, 0.545 + edge_) * (1 - dark)
    q3 = K["Paint"] | K["Walk"] * False
    col[q3] = col[q3] * (1 - (0.62 * dark)[q3, None] * np.float32([1.12, 0.92, 0.80])) * (1 + sand[q3, None] * np.float32([0.66, 0.44, 0.30]))
    rough[q] += (shade * 2.6 + 0.22 * pan + 0.18 * (mid - 0.5))[q]
    fade = np.clip(nz, 0, 1) * (0.12 + 0.20 * smooth(big, 0.35, 0.7))      # bleached by the sun from above
    col[q] = col[q] * (1 - fade[q, None]) + np.float32([0.190, 0.185, 0.132]) * fade[q, None]
    grime = smooth(streak, 0.58, 0.82) * 0.14 * skin + smooth(drip, 0.60, 0.82) * 0.14 * (skin & (np.abs(nz) < 0.5))
    nearline = np.zeros(n, np.float32)
    for r in rows:
        nearline = np.maximum(nearline, np.where(fus, np.exp(-np.maximum(r - x, 0) / 0.10) * (x <= r + 0.004), 0))      # dirt blown out of the joints
    grime += nearline * 0.42 * smooth(mid, 0.38, 0.72) * (nz < 0.9)
    # oil that runs down from the mast and out of the engine doors, powder smoke at the gun
    oil = smooth(n1.fbm(x * 7, y * 7, z * 0.55, 2.4, 3), 0.52, 0.66) * np.exp(-np.maximum(1.30 - z, 0) / 0.45) * (np.abs(x + 0.25) < 0.75 + 0.3 * mid) * (np.abs(y) < 0.56) * (np.abs(nz) < 0.85) * air
    oil = np.maximum(oil, smooth(n1.fbm(x * 8 + 3, y * 2, z * 0.5, 2.6, 3), 0.56, 0.68) * smooth(z, 0.62, 0.36) * (np.abs(y) > 0.60) * (x > -1.7) * (x < 0.4) * (z > 0.1) * air)
    grime += oil * 0.55 * skin
    rough -= oil * 0.25 * skin
    grime += np.exp(-(((x - 2.9) / 0.55) ** 2 + ((z + 1.0) / 0.22) ** 2)) * smooth(mid, 0.3, 0.65) * 0.6 * air * skin
    shut = 1 - ao
    grime += smooth(shut, 0.25, 0.9) * 0.55 * (skin | K["Metal"] | K["Black"] | K["White"])
    grime *= ~(K["Black"] & air & (x > 1.2) & (x < 4.1) & (z > 0.2) & (np.abs(y) < 0.56))      # frames seen from inside stay black
    grime = np.clip(grime, 0, 0.85)
    col[:] = col * (1 - grime[:, None]) + np.float32([0.030, 0.027, 0.021]) * grime[:, None]
    # soot of the engines on the tail boom, dust on the belly and the legs
    lines_ = n1.fbm(x * 0.5, y * 14, z * 14, 1.6, 4)      # drawn out behind the outlets
    soot = np.exp(-((z - 0.60 - 0.085 * (x + 2.4)) / 0.26) ** 2) * smooth(x, -1.95, -2.5) * smooth(x, -7.4, -2.5) ** 1.3 * (0.72 + 0.28 * smooth(lines_, 0.30, 0.70)) * 0.88 * air * ~K["Hot"]
    # burnt metal: straw and blue towards the mouth, soot inside
    h = K["Hot"] & air
    heat = smooth(np.abs(y), 0.84, 1.22) + 0.35 * (mid - 0.5)
    blue, straw = smooth(heat, 0.78, 0.98), smooth(heat, 0.35, 0.60)
    tint = np.stack([0.105 + 0.085 * straw - 0.085 * blue, 0.092 + 0.050 * straw - 0.030 * blue, 0.080 + 0.008 * straw + 0.045 * blue], -1)
    col[h] = (tint * (0.75 + 0.5 * fine[:, None]))[h]
    soot += h * smooth(streak * 0.5 + mid * 0.6, 0.55, 0.80) * 0.45
    soot = np.clip(soot, 0, 0.9)
    col[:] = col * (1 - soot[:, None]) + np.float32([0.014, 0.013, 0.012]) * soot[:, None]
    dust = smooth(z, -0.55, -1.7) * 0.55 * smooth(mid + 0.3 * (1 - np.abs(nz)), 0.25, 0.85) * air + K["Rubber"] * 0.35 * smooth(mid, 0.3, 0.7)
    col[:] = col * (1 - dust[:, None]) + np.float32([0.205, 0.168, 0.115]) * dust[:, None]
    rough += 0.18 * dust + 0.10 * (mid - 0.5) + 0.10 * soot + 0.08 * (fine - 0.5)
    # chipped edges where people climb and at the front
    rim = smooth(ao, 0.80, 1.0) * 0.5
    chips = smooth(fine * 0.75 + mid * 0.5, 0.86, 0.91) * (K["Walk"] * (0.06 + 1.6 * rim * smooth(big, 0.45, 0.7)) + (skin & (nx > 0.6)) * 0.9 + wing_ * 0.3 + (air & (z < -0.9)) * 0.4)
    chips += smooth(fine * 0.7 + mid * 0.5, 0.74, 0.80) * line * 0.9 * skin
    chips += smooth(fine * 0.9 + mid * 0.3, 0.76, 0.81) * nearedge * 0.95 * skin
    chips += smooth(fine * 0.6 + mid * 0.5, 0.68, 0.75) * smooth(ao, 0.93, 0.99) * 0.0
    chips += smooth(fine * 0.95 + mid * 0.25, 0.80, 0.85) * (np.exp(-(((x - 1.75) / 0.5) ** 2 + ((z - 0.42) / 0.10) ** 2)) + np.exp(-(((x - 3.1) / 0.5) ** 2 + ((z - 0.24) / 0.10) ** 2))) * (np.abs(y) > 0.4) * air * skin      # where the crew climbs in
    chips = np.clip(chips, 0, 1)
    col[:] = col * (1 - 0.75 * chips[:, None]) + np.float32([0.235, 0.228, 0.190]) * 0.75 * chips[:, None]
    metal += 0.6 * chips * (1 - metal)
    # walkway: rough coat with a thin border line
    rough[K["Walk"]] = 0.95
    hgt += K["Walk"] * (fine - 0.5) * 0.0011
    # joints and rivets
    col *= (1 - 0.62 * line)[:, None]
    col *= (1 - 0.22 * rivet)[:, None]
    hgt -= line * 0.0022
    hgt += rivet * 0.0011
    hgt += (mid - 0.5) * 0.0010 * skin      # thin sheet is never quite flat
    occ = ao * (1 - 0.5 * line)
    # ---- blades: bare leading edge, yellow tip; stripes of missiles and warnings
    b = part_of == 3
    lead = b & (y > 0.108 + 30 * 0)
    tipy = b & (x > 7.02) & (x < 7.20)
    col[tipy] = (0.50, 0.33, 0.020)
    edge = b & (y - 0.0 > 0.118) & (x > 1.0) & (x < 7.0)
    col[edge], rough[edge], metal[edge] = (0.20, 0.20, 0.19), 0.38, 0.8
    t = part_of == 4
    rt = np.hypot(x, z)
    for a, c in ((1.02, (0.50, 0.46, 0.40)), (1.14, (0.48, 0.02, 0.012)), (1.26, (0.50, 0.46, 0.40))):
        q = t & (np.abs(rt - a) < 0.06)
        col[q] = c
    ms = part_of == 11
    for a, c in ((0.33, (0.50, 0.34, 0.02)), (-0.28, (0.28, 0.10, 0.03))):
        q = ms & (np.abs(x - a) < 0.022) & K["Missile"]
        col[q] = c
    # ---- tyres: tread and the ridge of the side wall; bolts of the rims
    for pt, R_ in ((9, 1.0), (10, 0.62)):
        q = (part_of == pt) & K["Rubber"]
        r_, an = np.hypot(x, z), np.arctan2(z, x)
        run = q & (np.abs(ny) < 0.55)
        groove = np.maximum(smooth(np.abs(np.abs(y) - 0.030 * R_), 0.0065 * R_, 0.003 * R_), smooth(np.abs(np.abs(y) - 0.075 * R_), 0.0065 * R_, 0.003 * R_))
        cut = smooth(np.abs(((an * 9 + np.abs(y) * 14 / R_) % 1) - 0.5), 0.10, 0.05) * (np.abs(y) > 0.030 * R_)
        g_ = np.maximum(groove, cut) * run
        hgt -= g_ * 0.006
        col *= (1 - 0.55 * g_)[:, None]
        hgt += q * (np.abs(ny) > 0.55) * 0.0012 * np.sin(r_ * 420)
    # ---- lettering
    fonts = os.path.join(HERE, "..", "Content", "Data", "fonts")
    font = next((os.path.join(fonts, f) for f in sorted(os.listdir(fonts)) if f.lower().endswith(".ttf") and "bold" in f.lower() and "semibold" not in f.lower()), None) or next(os.path.join(fonts, f) for f in sorted(os.listdir(fonts)) if f.endswith(".ttf"))

    def sign(text, cx, cz, h, where, u, v, c=(0.016, 0.016, 0.014), strength=0.85, stencil=True):
        """text centred at (u, v); u runs to the right for whoever reads it"""
        im = words(text, 96, font)
        H, Wd = im.shape
        k = H / h
        px, py = (u - cx) * k + Wd / 2, (cz - v) * k + H / 2
        inside = where & (px >= 1) & (px < Wd - 2) & (py >= 1) & (py < H - 2)
        ix, iy = px[inside].astype(int), py[inside].astype(int)
        fx, fy = px[inside] - ix, py[inside] - iy
        a = (im[iy, ix] * (1 - fx) + im[iy, ix + 1] * fx) * (1 - fy) + (im[iy + 1, ix] * (1 - fx) + im[iy + 1, ix + 1] * fx) * fy
        a = a * strength * (1 - 0.5 * smooth(fine[inside] * 0.6 + mid[inside] * 0.5, 0.66, 0.8))
        col[inside] = col[inside] * (1 - a[:, None]) + np.float32(c) * a[:, None]
    for s in (1, -1):
        w = fus & side & (ny * s > 0)
        u = -x * s      # seen from the left the nose points left
        sign("SPEEDSEAT", 5.55 * s, 0.225, 0.20, w & (x < -4.5), u, z, (0.46, 0.46, 0.38))
        sign("SS-04", 9.02 * s * 1.0, 1.78, 0.17, air & (x < -8) & (ny * s > 0.7), u, z, (0.46, 0.46, 0.38))
        sign("RETTUNG", -2.02 * s, 0.20, 0.075, w, u, z, (0.45, 0.30, 0.02))
        sign("NICHT BETRETEN", 0.62 * s, 0.38, 0.055, w, u, z, (0.30, 0.30, 0.27))
        sign("ACHTUNG HECKROTOR", 7.25 * s, 0.335, 0.085, w, u, z, (0.50, 0.33, 0.02))
        sign("KRAFTSTOFF", 0.75 * s, -0.47, 0.035, w, u, z, (0.30, 0.30, 0.27))
        sign("GESCHÜTZ", -3.20 * s, -0.36, 0.065, w & (np.abs(y) > 0.6), u, z, (0.45, 0.30, 0.02))
    rough = np.clip(rough, 0.04, 1)
    return np.clip(col, 0, 1), rough, np.clip(metal, 0, 1), hgt, occ


def to_srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def save(path, a):
    from PIL import Image
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path)


def textures(g, OUT):
    MESH, ATLAS, PLACE = g["MESH"], g["ATLAS"], g["PLACE"]
    obs = [MESH[n] for n in ATLAS]
    unwrap(obs)
    for i, n in enumerate(ATLAS):      # part number in the blue of the colour, place in the part as a second colour
        me = MESH[n].data
        L = len(me.loops)
        c, v, k = np.empty(L * 4, np.float32), np.empty(len(me.vertices) * 3, np.float32), np.empty(L, np.int32)
        me.color_attributes["Col"].data.foreach_get("color", c)
        me.vertices.foreach_get("co", v)
        me.loops.foreach_get("vertex_index", k)
        c = c.reshape(-1, 4)
        c[:, 2] = (i + 0.5) / 32
        me.color_attributes["Col"].data.foreach_set("color", c.ravel())
        c[:, :3] = v.reshape(-1, 3)[k]
        me.color_attributes.new("Place", "FLOAT_COLOR", "CORNER").data.foreach_set("color", c.ravel())
    # one mesh of all parts bakes in one go; for the sky everything stands where it belongs, except what would shade others
    copies = []
    for n in ATLAS:
        q = MESH[n].copy()
        q.data = MESH[n].data.copy()
        q.data.transform(Matrix.Translation(Vector(PLACE[n]) + Vector(AWAY.get(n, (0, 0, 0)))))
        bpy.context.collection.objects.link(q)
        copies.append(q)
    with bpy.context.temp_override(active_object=copies[0], selected_editable_objects=copies, selected_objects=copies):
        bpy.ops.object.join()
    whole = [copies[0]]
    for o in bpy.context.view_layer.objects:
        o.hide_render = o is not whole[0]
        o.select_set(o is whole[0])
    w = bpy.data.worlds.new("bake")
    bpy.context.scene.world = w
    w.light_settings.distance = 1.6
    ao = bake(whole, "AO", SIZE // 2, 24)
    m = ao[..., 3] > 0.5
    ao1 = ao[..., 0].copy()
    spread(m, [ao1], 6)
    for _ in range(2):      # the few samples leave grain
        ao1 = (ao1 * 2 + np.roll(ao1, 1, 0) + np.roll(ao1, -1, 0) + np.roll(ao1, 1, 1) + np.roll(ao1, -1, 1)) / 6
    AO = ao1.repeat(2, 0).repeat(2, 1)
    k = bake(whole, "Col", SIZE)
    mask = k[..., 3] > 0.5
    kind = np.clip((k[..., 0] * 32).astype(np.int16), 0, len(g["KINDS"]) - 1)
    part = (k[..., 2] * 32).astype(np.int16)
    pos = bake(whole, "Place", SIZE)[..., :3].copy()
    nor = bake(whole, "Normal", SIZE)[..., :3].copy()
    bpy.data.objects.remove(whole[0], do_unlink=True)
    mask = spread(mask, [pos, nor, kind, part], 2)
    col = np.zeros((SIZE, SIZE, 3), np.float32)
    rough, metal, h, occ = (np.zeros((SIZE, SIZE), np.float32) for _ in range(4))
    idx = np.flatnonzero(mask)
    def one(lot):
        c, r, m, hh, oc = paint(pos.reshape(-1, 3)[lot], nor.reshape(-1, 3)[lot], kind.ravel()[lot], AO.ravel()[lot], g["KINDS"], part.ravel()[lot])
        col.reshape(-1, 3)[lot], rough.ravel()[lot], metal.ravel()[lot], h.ravel()[lot], occ.ravel()[lot] = c, r, m, hh, oc
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, np.array_split(idx, max(4, len(idx) // 400000))))
    # slope of the height in the atlas; metres per texel from the places themselves
    dx, dy = np.roll(h, -1, 1) - np.roll(h, 1, 1), np.roll(h, -1, 0) - np.roll(h, 1, 0)
    lx, ly = np.linalg.norm(np.roll(pos, -1, 1) - np.roll(pos, 1, 1), axis=-1), np.linalg.norm(np.roll(pos, -1, 0) - np.roll(pos, 1, 0), axis=-1)
    ok = mask & np.roll(mask, 1, 0) & np.roll(mask, -1, 0) & np.roll(mask, 1, 1) & np.roll(mask, -1, 1) & (lx < 0.02) & (ly < 0.02)
    sx, sy = np.where(ok, dx / np.maximum(lx, 1e-4), 0), np.where(ok, dy / np.maximum(ly, 1e-4), 0)
    nn = np.stack([-sx, -sy, np.ones_like(sx)], -1)      # row down = green down: DirectX
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    spread(mask, [col, rough, metal, occ, nn], 10)
    save(os.path.join(OUT, "T_Apache_D.png"), to_srgb(col))
    half = lambda a: (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
    save(os.path.join(OUT, "T_Apache_N.png"), nn * 0.5 + 0.5)
    save(os.path.join(OUT, "T_Apache_ORM.png"), half(np.stack([np.clip(occ, 0, 1), rough, metal], -1)))
    for n in ATLAS:      # the kinds have done their work; the game multiplies the colour by this
        o = MESH[n]
        o.data.color_attributes["Col"].data.foreach_set("color", np.ones(len(o.data.loops) * 4, np.float32))
        o.data.color_attributes.remove(o.data.color_attributes["Place"])


def small_pictures(OUT):
    """T_Apache_Blur: what is left of four turning blades, colour + how much of it covers; T_Apache_Screen: a display that is switched off"""
    n = 512
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    r, a = np.hypot(x, y), np.arctan2(y, x)
    smear = 0.5 + 0.5 * np.cos(4 * a + 0.5 * r)      # four broad shadows that turn with the disc
    step = lambda e0, e1, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - e0) / (e1 - e0), 0, 1))
    cover = (0.10 + 0.13 * smear ** 3 + 0.05 * np.exp(-((r - 0.955) / 0.02) ** 2)) * step(0.05, 0.14, r) * (1 - step(0.965, 0.99, r)) * (1.15 - 0.35 * r)
    tip = np.exp(-((r - 0.955) / 0.018) ** 2)[..., None]
    col = np.array([0.035, 0.037, 0.034]) * (1 - tip) + np.array([0.20, 0.17, 0.07]) * tip      # the tips of the blades are painted
    save(os.path.join(OUT, "T_Apache_Blur.png"), np.concatenate([to_srgb(col), cover[..., None]], -1))
    save(os.path.join(OUT, "T_Apache_Screen.png"), np.full((16, 16, 3), 0.02))


def materials(g, OUT):
    def wire(m, name, lit):
        """picture, normals and the three in one; lit: red = how much it glows by itself, no metal (cessna_surface with glow)"""
        nt, b = m.node_tree, principled(m)
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVMap"
        def tex(f, srgb):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(os.path.join(OUT, name + f))
            t.image.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
            nt.links.new(uv.outputs[0], t.inputs[0])
            return t
        d, o, n = tex("_D.png", True), tex("_ORM.png", False), tex("_N.png", False)
        sep, flip = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeSeparateColor")
        join, inv, nm = nt.nodes.new("ShaderNodeCombineColor"), nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeNormalMap")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1.0
        nt.links.new(d.outputs[0], b.inputs["Base Color"])
        nt.links.new(o.outputs[0], sep.inputs[0])
        nt.links.new(sep.outputs[1], b.inputs["Roughness"])
        if lit:
            k = nt.nodes.new("ShaderNodeMath")
            k.operation = "MULTIPLY"
            k.inputs[1].default_value = 2.0
            nt.links.new(sep.outputs[0], k.inputs[0])
            nt.links.new(d.outputs[0], b.inputs["Emission Color"])
            nt.links.new(k.outputs[0], b.inputs["Emission Strength"])
        else:
            nt.links.new(sep.outputs[2], b.inputs["Metallic"])
        nt.links.new(n.outputs[0], flip.inputs[0])
        nt.links.new(flip.outputs[0], join.inputs[0])
        nt.links.new(flip.outputs[1], inv.inputs[1])
        nt.links.new(inv.outputs[0], join.inputs[1])
        nt.links.new(flip.outputs[2], join.inputs[2])
        nt.links.new(join.outputs[0], nm.inputs["Color"])
        nm.uv_map = "UVMap"
        nt.links.new(nm.outputs[0], b.inputs["Normal"])
    m = new_mat("M_Apache")
    wire(m, "T_Apache", False)
    p = new_mat("M_ApachePit")
    wire(p, "T_ApachePit", True)
    gl = new_mat("M_ApacheGlass")
    b = principled(gl)
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value, b.inputs["Alpha"].default_value = (0.02, 0.03, 0.03, 1), 0.03, 0.40
    sc = new_mat("M_ApacheScreen")
    b = principled(sc)
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value, b.inputs["Emission Strength"].default_value = (0.003, 0.003, 0.003, 1), 0.2, 1.3
    import apache_pit
    shown = os.path.join(OUT, "preview_screens.png")      # only for the pictures: the game draws them live (UHeliRig::DrawScreens)
    apache_pit.screens(shown)
    t = sc.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(shown)
    sc.node_tree.links.new(t.outputs[0], b.inputs["Emission Color"])
    bl = new_mat("M_ApacheBlur")
    b = principled(bl)
    b.inputs["Base Color"].default_value, b.inputs["Alpha"].default_value = (0.03, 0.03, 0.03, 1), 0.15
    for n, o in g["MESH"].items():
        o.data.materials.clear()
        o.data.materials.append(m if n in g["ATLAS"] else gl if n == "Glass" else sc if n == "Screens" else bl if n.endswith("Blur") else p)


def export(g, OUT):
    for n, o in g["MESH"].items():
        o.hide_render = False
        o.location = (0, 0, 0)
        for other in bpy.context.view_layer.objects:
            other.select_set(other is o)
        bpy.context.view_layer.objects.active = o
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, o.name + ".fbx"), use_selection=True, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", use_tspace=True, colors_type="LINEAR", bake_anim=False, add_leaf_bones=False, path_mode="STRIP")


SHOTS = {"apache_side_front": ((13, 11, 2.5), (-1.5, 0, 0), 35), "apache_side": ((-2, 24, 0.4), (-2, 0, 0.1), 38), "apache_behind": ((-15, -9, 4), (-2, 0, 0.2), 38), "apache_nose": ((8.6, 4.3, 0.9), (2.5, 0, -0.1), 42),
         "apache_front": ((16, 0, 0), (0, 0, 0), 50), "apache_cockpit": (None, (0, -11), 15.9), "apache_cockpit_down": (None, (0, -38), 20), "apache_cockpit_left": (None, (48, -30), 20),
         "apache_cockpit_right": (None, (-48, -30), 20), "apache_cockpit_panel": (None, (0, -27), 38), "apache_cockpit_lap": (None, (0, -66), 18), "apache_canopy": ((5.4, 2.5, 1.5), (2.5, 0, 0.45), 50), "apache_close": ((1.5, 5.0, 0.6), (0.3, 0.6, -0.1), 40)}


def preview(g, OUT, names, size=(1000, 560), samples=24):
    MESH, PLACE = g["MESH"], g["PLACE"]
    coll, extra = bpy.context.collection, []
    for n, o in MESH.items():
        o.hide_render = n in ("RotorBlur", "TailBlur", "Rocket", "Missile")
        o.location = PLACE[n]
    def copy(n, loc, rz=0):
        q = MESH[n].copy()
        coll.objects.link(q)
        q.location, q.rotation_euler, q.hide_render = loc, (0, 0, math.radians(rz)), False
        extra.append(q)
    MESH["Blade"].rotation_euler = (0, 0, math.radians(40))
    for k in (1, 2, 3):
        copy("Blade", PLACE["Blade"], 40 + 90 * k)
    for p in g["MISSILES"]:
        copy("Missile", p)
    w = PLACE["MainWheel"]
    copy("MainWheel", (w[0], -w[1], w[2]), 180)
    bpy.ops.mesh.primitive_plane_add(size=400, location=(1.05, 0, -1.95), rotation=(0, math.radians(2.56), 0))      # it stands on its tail wheel
    gm = new_mat("ground")
    principled(gm).inputs["Base Color"].default_value = (0.24, 0.215, 0.18, 1)
    bpy.context.object.data.materials.append(gm)
    sc = bpy.context.scene
    W = bpy.data.worlds.new("sky")
    sc.world = W
    W.use_nodes = True
    bg = next(n for n in W.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.42, 0.60, 0.90, 1), 1.0
    s = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    s.data.energy, s.data.angle, s.rotation_euler = 4.5, 0.01, (0.7, 0.35, 0.5)
    coll.objects.link(s)
    fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "POINT"))      # the same lamp as in the game (HeliRig.cpp, CockpitFill)
    fill.data.energy, fill.data.shadow_soft_size, fill.location = 11.0, 0.15, (3.16, 0, 0.56)
    coll.objects.link(fill)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    coll.objects.link(cam)
    cam.data.clip_start = 0.02
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.view_settings.view_transform = "AgX"
    for n in names:
        at, to, lens = SHOTS[n]
        MESH["PilotFront"].hide_render = at is None
        for h in ("PilotLap", "HandStick", "HandLever"):
            MESH[h].hide_render = at is not None
        cam.location = at or g["EYE"]
        fill.hide_render = at is not None
        principled(bpy.data.materials["M_ApacheGlass"]).inputs["Alpha"].default_value = 0.40 if at else 0.05      # the glass of the game is clearer from near (cessna_glass)
        d = Vector(to) - cam.location if at else Vector((math.cos(math.radians(to[0])) * math.cos(math.radians(to[1])), math.sin(math.radians(to[0])) * math.cos(math.radians(to[1])), math.sin(math.radians(to[1]))))      # inside: heading to the left and height in degrees
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        sc.render.filepath = os.path.join(OUT, n + ".png")
        bpy.ops.render.render(write_still=True)


def run(g):
    OUT = g["OUT"]
    import time
    T0 = time.time()
    say = lambda t: print("%5.0f s  %s" % (time.time() - T0, t), flush=True)
    if "--notex" not in sys.argv:
        textures(g, OUT)
        say("painted")
        import apache_pit
        apache_pit.textures(g, OUT)
        say("cockpit painted")
    small_pictures(OUT)
    materials(g, OUT)
    export(g, OUT)
    say("exported")
    if "--preview" in sys.argv:
        only = [a[7:] for a in sys.argv if a.startswith("--shot=")]
        big = "--big" in sys.argv
        preview(g, OUT, only or list(SHOTS), (1920, 1080) if big else (1400, 788), 64 if big else 24)
