"""Pictures of the models while modelling: the same surface formula as the Unreal material (import_tormenta.py), rendered with Cycles."""
import math
import os

import bpy
from mathutils import Vector

import kit
import textures as TX


class G:
    """small helper to write node formulas like code"""
    def __init__(self, m):
        m.use_nodes = True
        self.nt = m.node_tree
        self.bs = next(n for n in self.nt.nodes if n.type == "BSDF_PRINCIPLED")

    def n(self, t, **k):
        n = self.nt.nodes.new(t)
        for a, b in k.items():
            setattr(n, a, b)
        return n

    def l(self, a, b):
        self.nt.links.new(a, b) if hasattr(a, "node") else setattr(b, "default_value", a)

    def m(self, op, a, b=0.0, c=0.0, clamp=False):
        n = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self.l(v, n.inputs[i])
        return n.outputs[0]

    def step(self, lo, hi, v):
        return self.m("MULTIPLY", self.m("SUBTRACT", v, lo), 1 / (hi - lo), clamp=True)

    def mix(self, f, a, b, mode="MIX"):
        n = self.n("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        self.l(f, n.inputs[0])
        for v, i in ((a, 6), (b, 7)):
            self.l((*v, 1) if isinstance(v, tuple) and len(v) == 3 else v, n.inputs[i])
        return n.outputs[2]

    def grey(self, v):
        n = self.n("ShaderNodeCombineColor")
        for i in range(3):
            self.l(v, n.inputs[i])
        return n.outputs[0]

    def uv(self, name):
        return self.n("ShaderNodeUVMap", uv_map=name).outputs[0]

    def sep(self, v, col=False):
        n = self.n("ShaderNodeSeparateColor" if col else "ShaderNodeSeparateXYZ")
        self.l(v, n.inputs[0])
        return n.outputs

    def img(self, file, uv, srgb=True):
        n = self.n("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(TX.OUT, file), check_existing=True)
        if not srgb:
            n.image.colorspace_settings.name = "Non-Color"
        n.image.alpha_mode = "CHANNEL_PACKED"
        self.l(uv, n.inputs[0])
        return n.outputs


def surface(i, name):
    m = bpy.data.materials.new("PV_" + name)
    g = G(m)
    M = g.m
    uv0 = g.uv("UVMap")
    C, N = g.img(f"S{i:02d}_{name}_C.png", uv0), g.img(f"S{i:02d}_{name}_N.png", uv0, False)
    cs = g.n("ShaderNodeVectorMath", operation="SCALE")
    g.l(g.uv("UVCamo"), cs.inputs[0])
    cs.inputs["Scale"].default_value = 1 / TX.CAMO_M
    Kc = g.img("T_Camo.png", cs.outputs[0], False)
    K = g.sep(Kc[0], True)
    fine = g.n("ShaderNodeVectorMath", operation="SCALE")
    g.l(g.uv("UVCamo"), fine.inputs[0])
    fine.inputs["Scale"].default_value = 1 / .7
    Kf = g.img("T_Camo.png", fine.outputs[0], False)
    vc = g.n("ShaderNodeVertexColor", layer_name="Col")
    look = g.sep(g.uv("UVSlice"))[1]
    h, edge = g.sep(g.uv("UVWear"))[:2]
    sq = g.mix(1.0, vc.outputs[0], vc.outputs[0], "MULTIPLY")
    brush = M("MULTIPLY", M("SUBTRACT", Kf[1], .5), .9)                # the rims of the camouflage are brushed, not blurred
    rim = lambda k: M("ADD", M("MULTIPLY", M("ADD", M("SUBTRACT", k, .5), brush), 5), .5, clamp=True)      # noqa: E731
    camo = g.mix(rim(K[0]), sq, (*kit.CAMO_COLS[0], 1))
    camo = g.mix(rim(K[1]), camo, (*kit.CAMO_COLS[1], 1))
    is_camo = M("COMPARE", look, 1, .1)
    paint = g.mix(is_camo, sq, camo)
    bare = M("SUBTRACT", 1, M("MULTIPLY", C[1], 2.5, clamp=True))
    c = g.mix(1.0, C[0], g.mix(bare, paint, (1, 1, 1, 1)), "MULTIPLY")
    if name == "paint":                                                # chips only in some places and along the edges
        calm = M("SUBTRACT", 1, M("MAXIMUM", g.step(.50, .60, M("ADD", M("MULTIPLY", K[2], .7), M("MULTIPLY", Kf[1], .3))), M("MULTIPLY", edge, 2, clamp=True)))
        c = g.mix(M("MULTIPLY", bare, calm), c, g.mix(1.0, paint, (.86, .86, .85, 1), "MULTIPLY"))
    if name == "corr":                                                 # old roofs: brown clouds over some of the sheets
        c = g.mix(M("MULTIPLY", g.step(.48, .66, M("ADD", M("MULTIPLY", K[2], .7), M("MULTIPLY", Kf[1], .3))), .6), c, g.mix(1.0, c, (.62, .36, .20, 1), "MULTIPLY"))
    c = g.mix(1.0, c, g.grey(M("ADD", .70, M("MULTIPLY", K[2], .60))), "MULTIPLY")      # large patches, lighter and darker
    worn = M("MULTIPLY", g.step(.46, .60, M("ADD", M("MULTIPLY", Kf[1], .65), M("MULTIPLY", K[2], .35))), M("MULTIPLY", edge, 1.4), clamp=True)
    c = g.mix(worn, c, (.150, .140, .122, 1))
    # dust: thrown up from the ground and lying on what faces up
    geo = g.n("ShaderNodeNewGeometry")
    up = g.sep(geo.outputs["Normal"])[2]
    big = K[2]
    low = M("MULTIPLY", g.step(1.5, 0.0, h), g.step(.2, .75, M("ADD", M("MULTIPLY", big, .7), M("MULTIPLY", Kf[1], .4))))
    lie = M("MULTIPLY", g.step(.55, 1.0, up), g.step(.30, .75, M("ADD", M("MULTIPLY", big, .8), M("MULTIPLY", Kf[1], .25))))
    dust = M("MINIMUM", M("MULTIPLY", M("ADD", M("MULTIPLY", low, .60), M("MULTIPLY", lie, .34)), .5 if name == "rubber" else 1.0), .7)
    c = g.mix(dust, c, (.335, .245, .150, 1))
    u2 = g.sep(g.uv("UVCamo"))
    rib = M("ABSOLUTE", M("SUBTRACT", M("MULTIPLY", M("FRACT", M("MULTIPLY", u2[0], 50)), 2), 1))      # ribbed glass of a lamp
    c = g.mix(M("COMPARE", look, 2, .1), c, g.mix(1.0, c, g.grey(M("ADD", .42, M("MULTIPLY", rib, .58))), "MULTIPLY"))
    shade = M("ADD", M("MULTIPLY", vc.outputs[1], .58), .42)
    c = g.mix(1.0, c, g.grey(shade), "MULTIPLY")
    pane = M("COMPARE", look, 3, .1)
    g.l(g.mix(pane, c, (.018, .026, .030, 1)), g.bs.inputs["Base Color"])
    s = g.sep(N[0], True)
    rough = M("ADD", M("MULTIPLY", s[2], M("SUBTRACT", 1, worn)), M("MULTIPLY", worn, .42))
    rough = M("ADD", rough, M("MULTIPLY", dust, .3), clamp=True)
    g.l(M("ADD", M("MULTIPLY", rough, M("SUBTRACT", 1, pane)), M("MULTIPLY", pane, .07)), g.bs.inputs["Roughness"])
    g.l(M("MULTIPLY", M("SUBTRACT", 1, dust), M("ADD", M("MULTIPLY", worn, .6), .7 if name == "steel" else 0.0), clamp=True), g.bs.inputs["Metallic"])
    nx, ny = s[0], s[1]
    cmb = g.n("ShaderNodeCombineColor")
    nz = M("SQRT", M("MAXIMUM", M("SUBTRACT", 1, M("ADD", M("POWER", M("ABSOLUTE", M("SUBTRACT", M("MULTIPLY", nx, 2), 1)), 2), M("POWER", M("ABSOLUTE", M("SUBTRACT", M("MULTIPLY", ny, 2), 1)), 2))), 0))
    g.l(nx, cmb.inputs[0]), g.l(M("SUBTRACT", 1, ny), cmb.inputs[1]), g.l(M("ADD", M("MULTIPLY", nz, .5), .5), cmb.inputs[2])
    nm = g.n("ShaderNodeNormalMap", uv_map="UVMap")
    g.l(cmb.outputs[0], nm.inputs["Color"])
    g.l(nm.outputs[0], g.bs.inputs["Normal"])
    g.l(c, g.bs.inputs["Emission Color"])
    g.l(M("MULTIPLY", M("COMPARE", look, 2, .1), .25), g.bs.inputs["Emission Strength"])
    g.bs.inputs["Specular IOR Level"].default_value = .4
    return m


def materials(ob):
    """replaces the three game materials by the preview ones"""
    me = ob.data
    names = [m.name.split(".")[0] for m in me.materials]
    sl = me.uv_layers["UVSlice"].data
    idx = []
    used = []
    for p in me.polygons:
        k = names[p.material_index]
        key = TX.SLICES[int(round(sl[p.loop_start].uv[0]))][0] if k == "M_Torm" else k
        if key not in used:
            used.append(key)
        idx.append(used.index(key))
    me.materials.clear()
    for k in used:
        m = bpy.data.materials.get("PV_" + k)
        if not m:
            if k == "M_TormGlass":
                m = bpy.data.materials.new("PV_" + k)
                m.use_nodes = True
                nt = m.node_tree
                # like the unlit pane in Unreal (GLASS in import_tormenta.py): haze and sky by the angle, no mirror, so no noise either
                N = lambda t, **k: [n := nt.nodes.new("ShaderNode" + t), [setattr(n, q, v) for q, v in k.items()]][0]      # noqa: E731
                a, b, x, w = N("BsdfTransparent"), N("Emission"), N("MixShader"), N("LayerWeight")
                f, o, e = N("Math", operation="POWER"), N("Math", operation="MULTIPLY_ADD"), N("Math", operation="MULTIPLY_ADD")
                f.inputs[1].default_value = 4
                o.inputs[1].default_value, o.inputs[2].default_value = .70, .10
                e.inputs[1].default_value, e.inputs[2].default_value = 1.2, .35
                b.inputs["Color"].default_value = (.27, .33, .40, 1)
                out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
                for p, q in ((w.outputs["Facing"], f.inputs[0]), (f.outputs[0], o.inputs[0]), (f.outputs[0], e.inputs[0]), (e.outputs[0], b.inputs["Strength"]), (o.outputs[0], x.inputs[0]),
                             (a.outputs[0], x.inputs[1]), (b.outputs[0], x.inputs[2]), (x.outputs[0], out.inputs[0])):
                    nt.links.new(p, q)
            elif k == "M_TormDecal":
                m = bpy.data.materials.new("PV_" + k)
                g = G(m)
                c = g.img("T_Decals.png", g.uv("UVMap"))
                g.l(c[0], g.bs.inputs["Base Color"])
                g.l(c[1], g.bs.inputs["Alpha"])
                g.bs.inputs["Roughness"].default_value = .7
            else:
                m = surface(TX.INDEX[k], k)
        me.materials.append(m)
    me.polygons.foreach_set("material_index", idx)
    me.update()


def scene(res=(960, 540), samples=16, sun=(44, 72)):
    """sand, sky and sun of the island; sun = height and compass direction it comes from (0 = +x, 90 = +y)"""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", samples, True
    sc.render.threads_mode, sc.render.threads = "FIXED", max(2, (os.cpu_count() or 4) // 2)
    sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = 5, 12
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 90
    for v in ("AgX", "Filmic"):
        try:
            sc.view_settings.view_transform = v
            break
        except TypeError:
            pass
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    sc.view_settings.exposure = 0.55
    if "PvSun" in bpy.data.objects:
        return
    l = bpy.data.lights.new("PvSun", "SUN")
    l.energy, l.angle, l.color = 4.6, .012, (1, .94, .84)
    o = bpy.data.objects.new("PvSun", l)
    a, b = math.radians(sun[0]), math.radians(sun[1])
    o.rotation_euler = Vector((-math.cos(a) * math.cos(b), -math.cos(a) * math.sin(b), -math.sin(a))).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)
    w = bpy.data.worlds.new("PvWorld")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    tc, sp, rp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sp.inputs[0]), nt.links.new(sp.outputs[2], rp.inputs[0]), nt.links.new(rp.outputs[0], bg.inputs[0])
    e = rp.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = 0.0, (.62, .68, .72, 1), .5, (.085, .22, .52, 1)
    q = e.new(.08)
    q.color = (.40, .55, .74, 1)
    bg.inputs[1].default_value = .95
    bpy.ops.mesh.primitive_plane_add(size=900)
    gr = bpy.context.object
    gr.name = "PvGround"
    m = bpy.data.materials.new("PvGround")
    g = G(m)
    tc = g.n("ShaderNodeTexCoord").outputs["Object"]
    a_, b_ = g.n("ShaderNodeVectorMath", operation="SCALE"), g.n("ShaderNodeVectorMath", operation="SCALE")
    for n, k in ((a_, .5), (b_, 1 / 23)):
        g.l(tc, n.inputs[0])
        n.inputs["Scale"].default_value = k
    i = TX.INDEX["earth"]
    c, n2, big = g.img(f"S{i:02d}_earth_C.png", a_.outputs[0]), g.img(f"S{i:02d}_earth_N.png", a_.outputs[0], False), g.sep(g.img("T_Camo.png", b_.outputs[0], False)[0], True)[2]
    g.l(g.mix(1.0, c[0], g.grey(g.m("ADD", g.m("MULTIPLY", big, .8), .45)), "MULTIPLY"), g.bs.inputs["Base Color"])
    g.bs.inputs["Roughness"].default_value = .95
    bp = g.n("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = .5, .02
    g.l(c[0], bp.inputs["Height"]), g.l(bp.outputs[0], g.bs.inputs["Normal"])
    gr.data.materials.append(m)
    cam = bpy.data.objects.new("PvCam", bpy.data.cameras.new("PvCam"))
    sc.collection.objects.link(cam)
    sc.camera = cam


def shot(path, eye, look, lens=35):
    c = bpy.data.objects["PvCam"]
    c.data.lens, c.data.clip_end = lens, 2000
    c.location = eye
    c.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.render.filepath = path
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.render.render(write_still=True)


def around(ob, yaw, height=.35, dist=1.0, lens=35, aim=.45):
    """eye and target for a view of the whole model; yaw 0 = from the front, 90 = from its left side; height and dist in model sizes"""
    P = [ob.matrix_world @ v.co for v in ob.data.vertices]
    lo, hi = Vector([min(p[i] for p in P) for i in range(3)]), Vector([max(p[i] for p in P) for i in range(3)])
    c, r = (lo + hi) / 2, (hi - lo).length / 2
    d = r / math.tan(math.atan(36 / 2 / lens)) * 1.12 * dist
    a = math.radians(yaw)
    at = Vector((c.x, c.y, lo.z + (hi.z - lo.z) * aim))
    return at + Vector((math.cos(a) * d, math.sin(a) * d, height * r + (hi.z - lo.z) * .1)), at
