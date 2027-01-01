"""Paints cockpit and crew of the Apache: T_ApachePit_D, _N (DirectX) and _ORM = glow (what shines by itself), roughness, nothing.

Works like apache_textures.py: Blender bakes where each texel lies and what it is made of, the paint is computed from that. Words, screws
and lines come from the lists that apache_cockpit.py filled while it built the panels.
"""
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import bpy
import numpy as np
from mathutils import Matrix, Vector

import apache_cockpit as PIT
import apache_textures as T
from apache_textures import Noise, smooth, words

SIZE = 4096 if "--fine" in sys.argv else T.SIZE
#          colour (linear)          roughness  worn edge
LOOK = {
    "Tub": ((0.118, 0.128, 0.098), 0.80, 0.8), "Panel": ((0.046, 0.048, 0.050), 0.56, 1.3), "Bezel": ((0.0135, 0.0138, 0.0142), 0.36, 1.2), "Key": ((0.060, 0.061, 0.060), 0.42, 0.6),
    "Knob": ((0.014, 0.014, 0.015), 0.34, 0.7), "Hood": ((0.0105, 0.0102, 0.0100), 0.96, 0.0), "Grip": ((0.015, 0.015, 0.016), 0.58, 0.3), "Cloth": ((0.092, 0.097, 0.058), 0.95, 0.0),
    "Seat": ((0.050, 0.054, 0.040), 0.93, 0.0), "Belt": ((0.110, 0.108, 0.080), 0.88, 0.0), "Vest": ((0.082, 0.082, 0.050), 0.95, 0.0), "Helmet": ((0.115, 0.122, 0.085), 0.48, 0.0),
    "Visor": ((0.010, 0.012, 0.015), 0.08, 0.0), "Skin": ((0.40, 0.23, 0.155), 0.58, 0.0), "Glove": ((0.215, 0.165, 0.100), 0.82, 0.0), "Steel": ((0.34, 0.335, 0.32), 0.28, 0.8),
    "Yellow": ((0.48, 0.28, 0.016), 0.50, 1.0), "RedK": ((0.38, 0.016, 0.012), 0.42, 0.4), "Warn": ((0.026, 0.003, 0.003), 0.22, 0.0), "Caution": ((0.028, 0.014, 0.002), 0.22, 0.0),
    "Floor": ((0.070, 0.073, 0.073), 0.66, 1.0), "Tread": ((0.016, 0.016, 0.016), 0.85, 0.3), "Stripe": ((0.52, 0.31, 0.018), 0.50, 0.3), "Hose": ((0.017, 0.017, 0.018), 0.55, 0.0),
    "Guard": ((0.36, 0.018, 0.012), 0.45, 0.6), "Liner": ((0.128, 0.120, 0.090), 0.94, 0.0), "Dark": ((0.0055, 0.006, 0.0065), 0.22, 0.0), "Olive": ((0.075, 0.079, 0.045), 0.93, 0.0),
    "Advise": ((0.009, 0.013, 0.011), 0.50, 0.0), "Shell": ((0.090, 0.098, 0.076), 0.60, 1.0), "Box": ((0.088, 0.096, 0.074), 0.66, 1.0), "Paper": ((0.42, 0.40, 0.33), 0.85, 0.0),
}
INKS = {"Ink": ((0.58, 0.60, 0.55), 0.46), "Dim": ((0.42, 0.45, 0.41), 0.10), "Lit": ((0.90, 0.10, 0.05), 0.40), "LitA": ((0.90, 0.46, 0.04), 0.30), "Digit": ((0.10, 0.85, 0.25), 1.0), "Thread": ((0.085, 0.080, 0.066), 0.0), "Black": ((0.010, 0.010, 0.010), 0.0)}      # colour, glow
CELL = 0.04


def unwrap(obs):
    for o in bpy.context.view_layer.objects:
        o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in obs:      # what the eye is close to gets more of the atlas
        me = o.data
        uv, d = np.empty(len(me.loops) * 2, np.float32), np.empty(len(me.polygons), np.float32)
        me.uv_layers[0].data.foreach_get("uv", uv)
        me.attributes["Dens"].data.foreach_get("value", d)
        n = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_total", n)
        uv = uv.reshape(-1, 2) * np.repeat(d, n)[:, None]
        me.uv_layers[0].data.foreach_set("uv", uv.ravel())
        me.attributes.remove(me.attributes["Dens"])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=0.0007, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")


class Grid:
    """finds the texels near a place"""
    def __init__(self, P):
        q = np.floor(P / CELL).astype(np.int64) + 1000
        k = q[:, 0] * 4000000 + q[:, 1] * 2000 + q[:, 2]
        self.order = np.argsort(k, kind="stable")
        self.keys, first = np.unique(k[self.order], return_index=True)
        self.first = np.append(first, len(k))

    def near(self, a, b):
        lo, hi = np.floor(np.minimum(a, b) / CELL).astype(int) + 1000, np.floor(np.maximum(a, b) / CELL).astype(int) + 1000
        out = []
        for x in range(lo[0], hi[0] + 1):
            for y in range(lo[1], hi[1] + 1):
                k0 = x * 4000000 + y * 2000
                i, j = np.searchsorted(self.keys, k0 + lo[2]), np.searchsorted(self.keys, k0 + hi[2], "right")
                if j > i:
                    out.append(self.order[self.first[i]:self.first[j]])
        return np.concatenate(out) if out else np.empty(0, np.int64)


def paint(P, N, kind, edge, ao):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    n1, n2 = Noise(5), Noise(11)
    big, mid, fine = n1.fbm(x, y, z, 3.0, 3), n2.fbm(x, y, z, 14.0, 4), n1.fbm(x, y, z, 110.0, 3)
    n = len(x)
    col, rough, hgt = np.zeros((n, 3), np.float32), np.zeros(n, np.float32), np.zeros(n, np.float32)
    K = {}
    wear = np.zeros(n, np.float32)
    for i, k in enumerate(PIT.KINDS):
        q = K[k] = kind == i
        col[q], rough[q], wear[q] = LOOK[k]
    hard = K["Tub"] | K["Panel"] | K["Bezel"] | K["Box"] | K["Shell"] | K["Floor"] | K["Knob"] | K["Key"]
    soft = K["Cloth"] | K["Vest"] | K["Seat"] | K["Liner"] | K["Olive"] | K["Glove"]
    col *= (1 + 0.24 * (big - 0.5) + 0.20 * (mid - 0.5) + 0.12 * (fine - 0.5))[:, None]
    # cloth: folds, weave and bleached ridges
    fold = np.abs(n2.fbm(x, y, z * 1.6, 11.0, 3) - 0.5) * 2
    hgt += soft * (-0.0030 * np.exp(-(fold / 0.10) ** 2)) * (K["Cloth"] * 1.0 + K["Vest"] * 0.5 + K["Seat"] * 0.25 + K["Liner"] * 0.3 + K["Olive"] * 0.8 + K["Glove"] * 0.9)
    col *= (1 - 0.30 * soft * np.exp(-(fold / 0.14) ** 2))[:, None]
    weave = np.sin(x * 2600) * np.sin(y * 2600) * np.sin(z * 2600)
    hgt += (soft | K["Belt"]) * weave * 0.00018
    # quilt of the wall padding, seams of the seat cushions
    a = np.abs(((x + z) / 0.045) % 1 - 0.5) * 0.045
    b = np.abs(((x - z) / 0.045) % 1 - 0.5) * 0.045
    seam = np.exp(-(np.minimum(a, b) / 0.0032) ** 2) * K["Liner"] * (np.abs(N[:, 1]) + np.abs(N[:, 0]) > 0.6)
    hgt -= seam * 0.0046
    col *= (1 - 0.60 * seam)[:, None]
    rib = (np.abs(((np.abs(y) + 0.0) / 0.034) % 1 - 0.5) * 0.034) * 1.0
    seam = np.exp(-(rib / 0.0020) ** 2) * K["Seat"]
    hgt -= seam * 0.0016
    col *= (1 - 0.35 * seam)[:, None]
    q = K["Belt"]
    hgt += q * 0.00022 * np.sin((x + y * 0.3 + z) * 1500)
    # leather of the hood: grain, and a seam beside the ridge
    grain = np.abs(n1.fbm(x, y, z, 210.0, 2) - 0.5)
    hgt += K["Hood"] * (grain * 0.0012 + 0.0003 * (mid - 0.5))
    rough += K["Hood"] * 0.25 * (grain - 0.15)
    sun = K["Hood"] * np.clip(N[:, 2], 0, 1) * smooth(mid, 0.35, 0.7) * 0.5
    col[:] = col * (1 - sun[:, None]) + np.float32([0.021, 0.0198, 0.0185]) * sun[:, None]
    # crackle paint of the panels, cast boxes
    hgt += hard * 0.00016 * (fine - 0.5)
    hgt += K["Tread"] * 0.0006 * (fine - 0.5)
    rough += 0.10 * (mid - 0.5) * hard - 0.10 * smooth(mid, 0.55, 0.75) * (K["Key"] | K["Grip"] | K["Knob"])
    # stripes of the emergency handle
    s = K["Stripe"] & (((y * 0.8 + z) / 0.011) % 2 < 1)
    col[s] = (0.012, 0.012, 0.012)
    # edges where sleeves and boots rub: the paint is thinner, here and there gone
    e = np.clip(edge, 0, 1) * wear
    rub = e * (0.48 + 0.62 * smooth(mid * 0.7 + fine * 0.5, 0.52, 0.72))
    light = np.minimum(col * 2.2 + 0.070, 0.42)
    col[:] = col * (1 - 0.72 * rub[:, None]) + light * 0.72 * rub[:, None]
    rough -= 0.16 * rub
    scr = smooth(n2.fbm(x * 0.35, y * 6, z * 2, 30.0, 2), 0.70, 0.80) * 0.6 + smooth(mid * 0.5 + fine * 0.65, 0.80, 0.88)
    hands = smooth(big * 0.5 + mid * 0.6, 0.56, 0.72) * (K["Panel"] | K["Box"] | K["Tub"])      # wiped and polished by sleeves
    col *= (1 + 0.28 * hands)[:, None]
    rough -= 0.14 * hands
    scr += smooth(n1.fbm(x * 5, y * 0.4, z * 3, 26.0, 2), 0.72, 0.82) * 0.5
    scr = np.clip(scr, 0, 1) * (K["Panel"] * 0.35 + K["Floor"] * 0.9 + K["Shell"] * 0.5 + K["Tub"] * 0.35 + K["Box"] * 0.3 + K["Steel"] * 0.5 + K["Yellow"] * 0.9 + K["Knob"] * 0.25 + K["Grip"] * 0.35)
    col[:] = col * (1 - 0.6 * scr[:, None]) + np.float32([0.16, 0.16, 0.155]) * 0.6 * scr[:, None]
    # dust in the corners and on the floor, grease on what hands touch
    shut = 1 - ao
    dust = smooth(shut, 0.30, 0.90) * 0.60 * smooth(big + 0.4 * mid, 0.45, 0.9) * (N[:, 2] > -0.2) + K["Floor"] * 0.35 * smooth(mid, 0.45, 0.75) + K["Tread"] * 0.20 * smooth(mid, 0.4, 0.7)
    dust *= ~(K["Skin"] | K["Visor"] | K["Dark"])
    col[:] = col * (1 - dust[:, None]) + np.float32([0.135, 0.118, 0.088]) * dust[:, None]
    # face: warmer cheeks, a hint of stubble
    q = K["Skin"]
    col[q] *= np.float32([1.0, 0.94, 0.92]) ** (2 * big[q, None])
    glow = np.zeros(n, np.float32)
    grid = Grid(P)

    def plane(F, u0, v0, u1, v1, tol):
        """texels of this rectangle of a panel: which ones, and where in it"""
        c = [np.array(F.p(u, v, w)) for u in (u0, u1) for v in (v0, v1) for w in (-tol, tol)]
        i = grid.near(np.min(c, 0), np.max(c, 0))
        d = P[i] - np.float32(F.o)
        u, v, w = d @ np.float32(F.r), d @ np.float32(F.up), d @ np.float32(F.n)
        k = (u >= u0) & (u <= u1) & (v >= v0) & (v <= v1) & (np.abs(w) < tol) & (N[i] @ np.float32(F.n) > 0.75)
        return i[k], u[k], v[k]
    for F, u0, v0, u1, v1, w, c in PIT.LINES:
        L = math.hypot(u1 - u0, v1 - v0)
        i, u, v = plane(F, min(u0, u1) - w * 2, min(v0, v1) - w * 2, max(u0, u1) + w * 2, max(v0, v1) + w * 2, 0.0022)
        t = np.clip(((u - u0) * (u1 - u0) + (v - v0) * (v1 - v0)) / L ** 2, 0, 1)
        a = smooth(np.hypot(u - u0 - t * (u1 - u0), v - v0 - t * (v1 - v0)), w * 0.9, w * 0.35)
        col[i] = col[i] * (1 - a[:, None]) + np.float32(INKS[c][0]) * a[:, None]
        glow[i] = np.maximum(glow[i], a * INKS[c][1])
    for at, nrm, r in PIT.SCREWS:
        up = Vector((0, 0, 1)) if abs(nrm.z) < 0.9 else Vector((1, 0, 0))
        F = PIT.Frame(at, up.cross(nrm), nrm.cross(up.cross(nrm)))
        i, u, v = plane(F, -r * 1.5, -r * 1.5, r * 1.5, r * 1.5, 0.004)
        d = np.hypot(u, v)
        t = (at.x * 977 + at.y * 1411 + at.z * 733) % math.pi
        uu, vv = u * math.cos(t) + v * math.sin(t), v * math.cos(t) - u * math.sin(t)
        head, rim = smooth(d, r, r * 0.86), np.exp(-((d - r * 1.08) / (r * 0.16)) ** 2)
        slot = np.maximum(smooth(np.abs(uu), r * 0.20, r * 0.10) * (np.abs(vv) < r * 0.72), smooth(np.abs(vv), r * 0.20, r * 0.10) * (np.abs(uu) < r * 0.72))
        col[i] = col[i] * (1 - head[:, None]) + np.float32([0.115, 0.115, 0.112]) * head[:, None]
        col[i] *= (1 - 0.75 * np.maximum(rim, slot))[:, None]
        rough[i] = rough[i] * (1 - head) + 0.35 * head
        hgt[i] += head * 0.0005 - rim * 0.0005 - slot * 0.0006
    fonts = os.path.join(T.HERE, "..", "Content", "Data", "fonts")
    font = os.path.join(fonts, "SairaSemiCondensed-SemiBold.ttf")
    for text, F, cu, cv, h, c in PIT.SIGNS:
        im = words(text, 64, font)
        H, W = im.shape
        k = 46 / h      # capitals of this font are about 46 px high at size 64
        hw, hh = W / 2 / k, H / 2 / k
        i, u, v = plane(F, cu - hw, cv - hh, cu + hw, cv + hh, 0.0022)
        if not len(i):
            continue
        px, py = np.clip((u - cu) * k + W / 2, 0, W - 1.01), np.clip((cv - v) * k + H / 2, 0, H - 1.01)
        # mean over about one texel, or thin strokes break up
        a, s = 0, max(1.0, 0.0006 * k * 0.5)
        for dx, dy in ((-0.5, -0.5), (0.5, -0.5), (-0.5, 0.5), (0.5, 0.5)):
            qx, qy = np.clip(px + dx * s, 0, W - 1.01), np.clip(py + dy * s, 0, H - 1.01)
            ix, iy = qx.astype(int), qy.astype(int)
            a = a + im[iy, ix] / 4
        ink, g = INKS[c]
        a = np.clip(a * 1.15, 0, 1) * (0.94 - 0.35 * smooth(fine[i], 0.66, 0.80) * (c == "Ink"))
        col[i] = col[i] * (1 - a[:, None]) + np.float32(ink) * a[:, None]
        glow[i] = np.maximum(glow[i], a * g)
    # the corners: the material has no place for occlusion, so it goes into the colour
    col *= (0.42 + 0.58 * smooth(ao, 0.0, 0.85))[:, None] * (1 - 0.25 * (1 - ao))[:, None]
    # a small lamp lights the footwell, otherwise the pedals vanish in the dark
    lamp = smooth(x, 3.42, 3.60) * smooth(z, 0.06, -0.06) * (ao < 0.97)
    col *= (1 + 1.1 * lamp)[:, None]
    glow = np.maximum(glow, 0.07 * lamp)
    return np.clip(col, 0, 1), np.clip(rough, 0.05, 1), hgt, glow


def textures(g, OUT):
    MESH, PARTS, PLACE = g["MESH"], g["PIT_ATLAS"], g["PLACE"]
    unwrap([MESH[n] for n in PARTS])
    copies = []
    for n in PARTS:
        me = MESH[n].data
        L = len(me.loops)
        v, k = np.empty(len(me.vertices) * 3, np.float32), np.empty(L, np.int32)
        me.vertices.foreach_get("co", v)
        me.loops.foreach_get("vertex_index", k)
        c = np.ones((L, 4), np.float32)
        c[:, :3] = v.reshape(-1, 3)[k]
        me.color_attributes.new("Place", "FLOAT_COLOR", "CORNER").data.foreach_set("color", c.ravel())
        q = MESH[n].copy()
        q.data = me.copy()
        q.data.transform(Matrix.Translation(Vector(PLACE[n])))
        bpy.context.collection.objects.link(q)
        copies.append(q)
    with bpy.context.temp_override(active_object=copies[0], selected_editable_objects=copies, selected_objects=copies):
        bpy.ops.object.join()
    whole = [copies[0]]
    for o in bpy.context.view_layer.objects:
        o.hide_render = o is not whole[0] and not o.name.endswith("Airframe")
        o.location = (0, 0, 0)
        o.select_set(o is whole[0])
    w = bpy.data.worlds.new("bake")
    bpy.context.scene.world = w
    w.light_settings.distance = 0.35
    ao = T.bake(whole, "AO", SIZE // 2, 32)
    m = ao[..., 3] > 0.5
    ao1 = ao[..., 0].copy()
    T.spread(m, [ao1], 6)
    for _ in range(2):
        ao1 = (ao1 * 2 + np.roll(ao1, 1, 0) + np.roll(ao1, -1, 0) + np.roll(ao1, 1, 1) + np.roll(ao1, -1, 1)) / 6
    AO = ao1.repeat(2, 0).repeat(2, 1)
    k = T.bake(whole, "Col", SIZE)
    mask = k[..., 3] > 0.5
    kind, edge = np.clip((k[..., 0] * 32).astype(np.int16), 0, 31), k[..., 1].copy()
    pos, nor = T.bake(whole, "Place", SIZE)[..., :3].copy(), T.bake(whole, "Normal", SIZE)[..., :3].copy()
    bpy.data.objects.remove(whole[0], do_unlink=True)
    mask = T.spread(mask, [pos, nor, kind, edge], 2)
    col = np.zeros((SIZE, SIZE, 3), np.float32)
    rough, h, glow = (np.zeros((SIZE, SIZE), np.float32) for _ in range(3))
    idx = np.flatnonzero(mask)
    print("cockpit atlas used: %.0f %%" % (100 * len(idx) / mask.size))
    def one(lot):
        col.reshape(-1, 3)[lot], rough.ravel()[lot], h.ravel()[lot], glow.ravel()[lot] = paint(pos.reshape(-1, 3)[lot], nor.reshape(-1, 3)[lot], kind.ravel()[lot], edge.ravel()[lot], AO.ravel()[lot])
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, np.array_split(idx, 4)))
    lx, ly = np.linalg.norm(np.roll(pos, -1, 1) - np.roll(pos, 1, 1), axis=-1), np.linalg.norm(np.roll(pos, -1, 0) - np.roll(pos, 1, 0), axis=-1)
    dx, dy = np.roll(h, -1, 1) - np.roll(h, 1, 1), np.roll(h, -1, 0) - np.roll(h, 1, 0)
    ok = mask & np.roll(mask, 1, 0) & np.roll(mask, -1, 0) & np.roll(mask, 1, 1) & np.roll(mask, -1, 1) & (lx < 0.012) & (ly < 0.012)
    print("cockpit texel: %.2f mm, finest %.2f mm" % (np.median(lx[ok]) * 500, np.percentile(lx[ok], 10) * 500))
    nn = np.stack([np.where(ok, -dx / np.maximum(lx, 2e-4), 0), np.where(ok, -dy / np.maximum(ly, 2e-4), 0), np.ones_like(h)], -1)
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    T.spread(mask, [col, rough, glow, nn], 8)
    T.save(os.path.join(OUT, "T_ApachePit_D.png"), T.to_srgb(col))
    half = lambda a: (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
    T.save(os.path.join(OUT, "T_ApachePit_N.png"), nn * 0.5 + 0.5)
    T.save(os.path.join(OUT, "T_ApachePit_ORM.png"), np.stack([glow, rough, np.zeros_like(rough)], -1))
    a, b = MESH["PilotRear"], MESH["PilotFront"]
    b.data = a.data.copy()
    b.data.transform(Matrix.Translation(Vector(g["SEATS"][1]) - Vector(g["SEATS"][0])))
    b.data.name = b.name
    px, pz = g["SEATS"][1][0], g["SEATS"][1][2] + 0.345      # the one in front looks to the side
    for v in b.data.vertices:
        t = min(1.0, max(0.0, (v.co.z - pz - 0.52) / 0.06))
        if t > 0 and v.co.x > px - 0.20:
            a, dx, dy = math.radians(24) * t, v.co.x - (px - 0.05), v.co.y
            v.co.x, v.co.y = px - 0.05 + dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
    for n in PARTS + ["PilotFront"]:
        me = MESH[n].data
        me.color_attributes["Col"].data.foreach_set("color", np.ones(len(me.loops) * 4, np.float32))
        me.color_attributes.remove(me.color_attributes["Place"])


def screens(path):
    """roughly what UHeliRig::DrawScreens shows, for the pictures of the model"""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (1024, 512))
    d = ImageDraw.Draw(im)
    f = lambda px: ImageFont.truetype(os.path.join(T.HERE, "..", "Content", "Data", "fonts", "SairaSemiCondensed-SemiBold.ttf"), px)
    G, C, W, Y = (70, 232, 110), (70, 195, 230), (225, 228, 230), (238, 205, 70)
    d.polygon([(0, 0), (512, 0), (512, 250), (0, 250)], (24, 78, 132))
    d.polygon([(0, 250), (512, 250), (512, 512), (0, 512)], (58, 50, 38))
    d.line([(0, 250), (512, 250)], W, 3)
    for k in (-2, -1, 1, 2):
        d.line([(210, 250 + 62 * k), (302, 250 + 62 * k)], W, 2)
        d.text((316, 250 + 62 * k), str(abs(k) * 10), W, f(21), "lm")
    for a in ((164, 222), (290, 348)):
        d.line([(a[0], 250), (a[1], 250)], Y, 6)
    for x0, t, v in ((4, "KM/H", "184"), (396, "METER", "92")):
        d.rectangle([x0, 196, x0 + 112, 304], (0, 0, 0), (88, 100, 104), 2)
        d.text((x0 + 56, 218), t, C, f(21), "mm")
        d.text((x0 + 56, 264), v, G, f(46), "mm")
    d.rectangle([0, 0, 512, 46], (4, 8, 9))
    d.text((12, 23), "FLUG", G, f(28), "lm"); d.text((256, 23), "084", W, f(34), "mm"); d.text((500, 23), "+2 M/S", W, f(28), "rm")
    d.rectangle([0, 436, 512, 512], (4, 8, 9))
    for y, t, v in ((456, "ROTOR %", 1.0), (490, "LAST %", 0.62)):
        d.text((12, y), t, W, f(23), "lm"); d.rectangle([150, y - 10, 420, y + 10], (88, 100, 104)); d.rectangle([152, y - 8, 152 + 266 * v, y + 8], G); d.text((500, y), "%d" % (v * 100), G, f(25), "rm")
    d.rectangle([512, 0, 1024, 512], (14, 62, 84))
    def soft(p):
        for _ in range(4):
            p = [(a[0] * u + b[0] * (1 - u), a[1] * u + b[1] * (1 - u)) for a, b in zip(p, p[1:] + p[:1]) for u in (0.75, 0.25)]
        return p
    coast = [(600, 470), (640, 380), (610, 330), (690, 290), (720, 215), (660, 180), (700, 120), (790, 130), (850, 80), (930, 120), (1060, 60), (1060, 470)]
    for w_, c_ in ((34, (22, 88, 104)), (16, (40, 122, 128)), (5, (148, 138, 100))):
        d.line(soft(coast) + soft(coast)[:1], c_, w_, "curve")
    d.polygon(soft(coast), (50, 84, 40))
    d.polygon(soft([(760, 310), (790, 230), (860, 200), (930, 250), (950, 330), (850, 370)]), (84, 88, 54))
    d.polygon(soft([(810, 290), (840, 240), (890, 255), (900, 310), (850, 335)]), (104, 96, 70))
    for k in range(5):
        d.line([(512 + 128 * k, 46), (512 + 128 * k, 436)], (60, 96, 84), 1); d.line([(512, 100 + 84 * k), (1024, 100 + 84 * k)], (60, 96, 84), 1)
    d.polygon([(858, 176), (872, 200), (844, 200)], (230, 60, 46))
    d.line([(660, 420), (745, 330), (768, 268), (800, 200), (880, 165), (1024, 170)], (150, 140, 110), 3, "curve")
    for r in (100, 200):
        d.ellipse([768 - r, 268 - r, 768 + r, 268 + r], None, (170, 185, 188), 2)
    d.polygon([(768, 248), (781, 284), (768, 275), (755, 284)], Y)
    for t, x, y in (("N", 592, 250), ("O", 768, 92), ("S", 944, 286)):
        d.text((x, y), t, W, f(27), "mm")
    d.rectangle([512, 0, 1024, 46], (4, 8, 9)); d.text((524, 23), "KURS 084", G, f(30), "lm"); d.text((1012, 23), "2.5 KM", C, f(30), "rm")
    d.rectangle([512, 436, 1024, 512], (4, 8, 9))
    for k, (t, v) in enumerate((("LENK", 8), ("RAK", 38), ("KANONE", 300), ("FACKEL", 12))):
        d.text((576 + 128 * k, 456), t, C, f(21), "mm"); d.text((576 + 128 * k, 489), str(v), G, f(32), "mm")
    im.save(path)
