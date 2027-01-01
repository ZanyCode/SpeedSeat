"""Imports the models of Tools/tormenta (vehicles, buildings and props of Isla Tormenta) and makes their three materials.

    blender -b -P Tools/tormenta/textures.py
    blender -b -P Tools/tormenta/build.py                                    # -> Tools/out/tormenta/mesh
    python Tools/dev/ssf.py py Content/Python/import_tormenta.py [ONLY=lorry,bus]
    python Tools/dev/ssf.py stage Tools/dev/stages/tormenta.py --out Saved/Overhaul/tormenta/r1      # pictures of them

Everything goes to /Game/Flight/Fort/Models, the pieces of the campaign to /Game/Flight/Fort/Campaign (CAMPAIGN); touches no level.
Only files that changed are imported again. What a face looks like is in its vertices (Tools/tormenta/kit.py); the formula of the surface
is the one of the preview pictures (Tools/tormenta/view.py): change both together.
"""
import json
import os
import shutil
import traceback

import unreal

import build_level as B
import fort_buildings as FB
import kit

EAL, MP = unreal.EditorAssetLibrary, unreal.MaterialProperty
DEST, CAMP = "/Game/Flight/Fort/Models", "/Game/Flight/Fort/Campaign"
SRC = os.path.join(B.TOOLS_OUT, "tormenta")
CAMPAIGN = {"camp_seat": "SM_CampSeat", "camp_spindle": "SM_CampSpindle", "camp_tin": "SM_CampTin", "camp_button": "SM_CampButton", "camp_lever": "SM_CampLever"}
ERR = []

# The import turns V upside down, so the second value of every UV arrives as 1 - v.
COL = """
float look = round(1.0 - U1.y), steel = abs(U1.x - 1.0) < 0.5 ? 1.0 : 0.0, edge = 1.0 - U3.y;
float3 vc = VC.rgb * VC.rgb;
float brush = (F.g - 0.5) * 0.9; K.rg = saturate((K.rg - 0.5 + brush) * 5.0 + 0.5);                // the rims of the camouflage are brushed, not blurred
float3 paint = abs(look - 1.0) < 0.5 ? lerp(lerp(vc, float3(0.300, 0.190, 0.075), K.r), float3(0.066, 0.069, 0.036), K.g) : vc;
float bare = 1.0 - saturate(C.a * 2.5); float3 c = C.rgb * lerp(paint, float3(1, 1, 1), bare);
if (U1.x < 0.5) c = lerp(c, paint * 0.86, bare * (1.0 - max(saturate((K.b * 0.7 + F.g * 0.3 - 0.50) / 0.10), saturate(edge * 2.0))));      // chips only in some places and along the edges
if (abs(U1.x - 5.0) < 0.5) c *= lerp(float3(1, 1, 1), float3(0.62, 0.36, 0.20), 0.6 * saturate((K.b * 0.7 + F.g * 0.3 - 0.48) / 0.18));      // old roofs: brown clouds over some of the sheets
c *= 0.70 + 0.60 * K.b;                                                                            // large patches, lighter and darker
float worn = saturate(saturate((F.g * 0.65 + K.b * 0.35 - 0.46) / 0.14) * edge * 1.4);            // bare metal along the edges
c = lerp(c, float3(0.150, 0.140, 0.122), worn);
float low = saturate((1.5 - U3.x) / 1.5) * saturate((K.b * 0.7 + F.g * 0.4 - 0.2) / 0.55);        // dust: thrown up from the ground, lying on what faces up
float lie = saturate((normalize(VN).z - 0.55) / 0.45) * saturate((K.b * 0.8 + F.g * 0.25 - 0.30) / 0.45);
float dust = min((low * 0.60 + lie * 0.34) * (abs(U1.x - 3.0) < 0.5 ? 0.5 : 1.0), 0.7);
c = lerp(c, float3(0.335, 0.245, 0.150), dust) * (0.42 + 0.58 * VC.a);
float pane = abs(look - 3.0) < 0.5 ? 1.0 : 0.0, lamp = abs(look - 2.0) < 0.5 ? 1.0 : 0.0;
c = lerp(c, float3(0.018, 0.026, 0.030), pane);
R = lerp(saturate(lerp(N.b, 0.42, worn) + dust * 0.3), 0.07, pane);
M = saturate((1.0 - dust) * (worn * 0.6 + steel * 0.7)) * (1.0 - pane);
A = VC.a * lerp(0.6, 1.0, N.a);
c *= lerp(1.0, 0.42 + 0.58 * abs(frac(U2.x * 50.0) * 2.0 - 1.0), lamp);                            // ribbed glass of a lamp
E = lamp * c * (0.25 + 14.0 * Lamps);
float2 t = (N.rg * 2.0 - 1.0) * (1.0 - pane);
Nrm = float3(t, sqrt(saturate(1.0 - dot(t, t))));
return c;
"""
GLASS = """
float f = pow(1.0 - saturate(abs(dot(normalize(N), V))), 4.0);
float3 r = reflect(-V, normalize(N)); float up = saturate(r.z);
O = saturate(0.16 + 0.70 * f);
return lerp(lerp(float3(0.20, 0.17, 0.12), float3(0.42, 0.47, 0.52), smoothstep(-0.03, 0.03, r.z)), float3(0.13, 0.23, 0.38), up) * (0.10 + 1.2 * f) * (1.0 - 0.97 * saturate(Night));
"""


def textures():
    keep = kit.KIT, kit.HOME
    kit.KIT, kit.HOME = os.path.join(SRC, "tex"), f"{DEST}/Textures"
    try:
        t = {"c": kit._array("TA_Torm_C", "S", "_C", True), "n": kit._array("TA_Torm_N", "S", "_N", False)}
    finally:
        kit.KIT, kit.HOME = keep
    t["camo"] = B.tex(os.path.join(SRC, "tex", "T_Camo.png"), f"{DEST}/Textures", srgb=False)
    t["decals"] = B.tex(os.path.join(SRC, "tex", "T_Decals.png"), f"{DEST}/Textures")
    return t


def surface(T):
    def make(m):
        u0, u1, u2, u3 = (kit._uv(m, i, 100 * i) for i in range(4))
        uvs = B.hlsl(m, "return float3(U0, round(U1.x));", {"U0": u0, "U1": u1}, x=-1100)
        big = B.hlsl(m, "return U2 / 9.0;", {"U2": u2}, "FLOAT2", -1100, 200)                # CAMO_M of textures.py
        fine = B.hlsl(m, "return U2 / 0.7;", {"U2": u2}, "FLOAT2", -1100, 300)
        vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1500, 500)
        va = B.expr(m, unreal.MaterialExpressionAppendVector, -1300, 500)
        B.MEL.connect_material_expressions(vc, "", va, "A")
        B.MEL.connect_material_expressions(vc, "A", va, "B")
        c = B.custom_node(m, COL, {"C": (kit._join(m, kit._sample(m, T["c"], uvs, 0, True), 0), ""), "N": (kit._join(m, kit._sample(m, T["n"], uvs, 200, False), 200), ""),
                                   "K": (kit._sample(m, T["camo"], big, 400, False), "RGB"), "F": (kit._sample(m, T["camo"], fine, 600, False), "RGB"),
                                   "VC": (va, ""), "U1": (u1, ""), "U2": (u2, ""), "U3": (u3, ""), "VN": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, -1500, 700), ""),
                                   "Lamps": (B.night_param(m, -1500, 800, "Lamps"), "")},
                          {"R": "FLOAT1", "M": "FLOAT1", "A": "FLOAT1", "Nrm": "FLOAT3", "E": "FLOAT3"})
        B.out(m, c, MP.MP_BASE_COLOR, "return")
        B.out(m, c, MP.MP_ROUGHNESS, "R")
        B.out(m, c, MP.MP_METALLIC, "M")
        B.out(m, c, MP.MP_AMBIENT_OCCLUSION, "A")
        B.out(m, c, MP.MP_NORMAL, "Nrm")
        B.out(m, B.const(m, .4), MP.MP_SPECULAR)
        e = B.expr(m, unreal.MaterialExpressionAdd, -100, 900)
        B.MEL.connect_material_expressions(c, "E", e, "A")
        B.MEL.connect_material_expressions(kit.shade_bounce(m, (c, "return"), (c, "A")), "", e, "B")
        B.out(m, e, MP.MP_EMISSIVE_COLOR)
    return FB.cached("M_Torm", (COL, kit.BOUNCE, 1), make)


def glass():
    def make(m):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)        # a lit pane costs five times as much
        m.set_editor_property("two_sided", True)
        c = B.custom_node(m, GLASS, {"N": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, -1200, 0), ""), "V": (B.expr(m, unreal.MaterialExpressionCameraVectorWS, -1200, 100), ""),
                                     "Night": (B.night_param(m, -1200, 200, "Night"), "")}, {"O": "FLOAT1"})
        B.out(m, c, MP.MP_EMISSIVE_COLOR, "return")
        B.out(m, c, MP.MP_OPACITY, "O")
    return FB.cached("M_TormGlass", (GLASS, 1), make)


def decal(T):
    def make(m):
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("opacity_mask_clip_value", .45)
        s = kit._sample(m, T["decals"], kit._uv(m, 0), 0, True)
        vc = B.expr(m, unreal.MaterialExpressionVertexColor, -700, 300)
        B.out(m, s, MP.MP_OPACITY_MASK, "A")
        B.out(m, B.hlsl(m, "return T.rgb * (0.42 + 0.58 * S);", {"T": (s, "RGB"), "S": (vc, "A")}), MP.MP_BASE_COLOR)
        B.out(m, B.const(m, .7), MP.MP_ROUGHNESS)
        B.out(m, B.const(m, .35), MP.MP_SPECULAR)
    return FB.cached("M_TormDecal", (1,), make)


def far(size):
    """metres at which the two reduced models take over"""
    return 10.0 + 5.0 * size, 30.0 + 16.0 * size


def meshes(only=()):
    """{name: StaticMesh}; new or changed files are imported"""
    src = os.path.join(SRC, "mesh")
    info = json.load(open(os.path.join(src, "tormenta.json")))
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    T = textures()
    M = {"M_Torm": surface(T), "M_TormGlass": glass(), "M_TormDecal": decal(T)}

    def dress(ms):
        changed = False
        for i, sm in enumerate(ms.static_materials):
            slot = str(sm.material_slot_name).split(".")[0]
            if slot not in M:
                ERR.append(f"{ms.get_name()}: unknown material {slot}")
                continue
            if sm.material_interface != M[slot]:
                ms.set_material(i, M[slot])
                changed = True
        return changed

    def one(name):
        asset, dest = (CAMPAIGN[name], CAMP) if name in CAMPAIGN else (name, DEST)
        files = [os.path.join(src, *d, name + ".fbx") for d in ((), ("lod1",), ("lod2",))]
        hulls, path = info[name]["hulls"], f"{dest}/{asset}"
        new, stamp, now = kit._stamp("tormenta_" + name, files, f";1;{hulls}")
        mesh = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
        dirty = new or not mesh
        if dirty:
            if mesh:
                sme.remove_lods(mesh)
            f0 = files[0]
            if asset != name:                                        # the asset gets the name of the file
                f0 = os.path.join(src, "named", asset + ".fbx")
                os.makedirs(os.path.dirname(f0), exist_ok=True)
                shutil.copyfile(files[0], f0)
            mesh = kit._import(f0, dest, hulls > 0)
            if not mesh:
                raise RuntimeError("was not imported")
            ns = mesh.get_editor_property("nanite_settings")
            if ns.enabled:
                ns.enabled = False
                mesh.set_editor_property("nanite_settings", ns)

            def settings(ms):
                bs = sme.get_lod_build_settings(ms, 0)
                for k, v in (("use_full_precision_u_vs", True), ("recompute_normals", False), ("generate_lightmap_u_vs", False), ("build_reversed_index_buffer", False)):
                    bs.set_editor_property(k, v)
                sme.set_lod_build_settings(ms, 0, bs)
            settings(mesh)
            dress(mesh)
            for k, f in enumerate(files[1:], 1):
                low = kit._import(f, f"{DEST}/Tmp{k}")
                settings(low)
                dress(low)                                           # the parts of a LOD find their slot by the material
                if sme.set_lod_from_static_mesh(mesh, k, low, 0, True) != k:
                    ERR.append(f"{name}: LOD {k} failed")
                EAL.delete_loaded_asset(low)
            sme.set_lod_screen_sizes(mesh, B.lod_screens(mesh, far(info[name]["size"])))
            have = sme.get_convex_collision_count(mesh) + sme.get_simple_collision_count(mesh)
            if have != hulls:
                ERR.append(f"{name}: {have} collision shapes instead of {hulls}")
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        dirty = dress(mesh) or dirty
        if dirty:
            if not EAL.save_loaded_asset(mesh):
                raise RuntimeError("could not be saved")
            kit._done(stamp, now)
            B.log(f"tormenta: {name} {[mesh.get_num_triangles(k) for k in range(mesh.get_num_lods())]} triangles")
        return mesh

    res = {}
    for name in sorted(info):
        if only and name not in only:
            continue
        try:
            res[name] = one(name)
        except Exception as e:  # noqa: BLE001
            ERR.append(f"{name}: {e}")
            unreal.log_error(f"[tormenta] {name}: " + traceback.format_exc())
    for d in (1, 2):
        if EAL.does_directory_exist(f"{DEST}/Tmp{d}"):
            EAL.delete_directory(f"{DEST}/Tmp{d}")
    return res


def main():
    del ERR[:]
    only = [x for x in os.environ.pop("ONLY", "").split(",") if x]          # pop: the editor stays open between runs
    n = len(meshes(only))
    B.log(f"tormenta: DONE {n} models" + (", FAILED: " + "; ".join(ERR) if ERR else ""))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        unreal.log_error("[tormenta] FAILED: " + traceback.format_exc())
