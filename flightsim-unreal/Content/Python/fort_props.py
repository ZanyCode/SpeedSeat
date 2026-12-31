"""Scanned things (Megascans) on the military island: crates, barrels, pots, tools ... Used by fort_buildings.py; the places are in Tools/fort_buildings_places.py.

Every thing gets the project's own cheap material instead of Fab's, a second one for rooms (not lit by the engine, like M_FortIn: a light from above whose
strength belongs to the room), smaller textures and distance models. One instanced component per thing and room.
"""
import math
import os

import unreal

import build_level as B
import kit

EAL, MEL, MP = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
ROOT, DEST = "/Game/Fab/Megascans/3D", "/Game/Flight/Fort/Buildings/Props"
# name: (id of the scan, which of its meshes, size of the textures)
THINGS = {
    "crate": ("wlkjbhn", 0, 512), "crate_long": ("wlkjde2", 0, 512), "box_green": ("ud4nfhofa", 0, 512), "trunk": ("uh2ucdkfa", 0, 512), "crate_rope": ("ydxseav", 0, 512), "crate_small": ("vlqjdg2", 0, 512),
    "crate_open": ("vijncb3", 0, 512), "barrel_green": ("teufceuda", 0, 512), "barrel_red": ("tewscfuda", 0, 512), "drum_blue": ("vgyiciqaw", 0, 512), "pallet": ("vh1icei", 0, 512), "pallet_tarp": ("xiwcfassc", 0, 1024),
    "tarped": ("vh3lbfy", 0, 1024), "jerrycans": ("ucuwaddfa", 0, 512), "bin": ("ucynedrfa", 0, 512), "toolbox": ("vhvpado", 0, 512), "wrench": ("wlkmeji", 0, 256), "hammer": ("tmrldgyhw", 0, 256), "saw": ("wlkldew", 0, 256),
    "valve": ("xmqgcea", 1, 512), "fuses": ("vgyiedcaw", 0, 512), "switch": ("ybjsdbu", 0, 256), "fusebox": ("ujyqaelga", 0, 512), "pot": ("wdktcix", 0, 512), "pan": ("yjwebaq", 0, 256), "cabinet": ("vjhledeaw", 0, 1024),
    "rack": ("vhtmaifaw", 0, 512), "steel_table": ("vhtpearaw", 0, 512), "sandbags": ("yd0laif", 0, 1024), "sandpile": ("yd0tae2", 0, 512), "tarp": ("vieldbo", 0, 1024), "mat": ("yjzobe3", 0, 512), "bucket": ("xi4tehh", 0, 256),
    "panel_a": ("xk0ldeziy", 2, 1024), "panel_b": ("xk0ldeziy", 3, 1024), "sack": ("xiwoaii", 0, 512),
    "desk": ("yfclfi0", 0, 1024), "armchair": ("ygosbjh", 0, 512), "files_cab": ("yf1fafl", 0, 512), "files": ("yfnjcbs", 0, 512), "binder": ("yghlef3", 0, 256), "tray": ("yfnkcdi", 0, 256), "towel": ("vgbibg0", 0, 256),
    "carton": ("tfglaawra", 0, 512), "carton_big": ("vgyidauaw", 0, 512), "carton_flat": ("vicifcy", 0, 512), "workbench": ("wbuidixga", 1, 1024), "engine": ("xgziee2", 0, 512), "motor": ("wdkmfhdaw", 0, 512),
    "manifold": ("xh2kajh", 0, 512), "gearbox": ("xf4fcdi", 0, 512), "exhaust": ("wcvoagh", 0, 256), "gas": ("yhejcam", 0, 512), "tyre": ("yc2kdcsqx", 0, 512), "bagstack": ("yd0pbia", 0, 512), "briefcase": ("wk2jchx", 0, 256), "blanket": ("ycblbew", 0, 512)}
NEAR = {"rack", "steel_table", "cabinet", "armchair"}                                             # thin legs: the coarsest step would lose them and hover
TWO = {"toolbox"}                                                                                  # thin sheet, scanned from one side only: half of it is seen from behind
FAR = {"pallet_tarp": 90, "tarped": 90, "pallet": 40}                                            # metres to the coarsest step, else 130 (the low setting comes out at about a third of it); the far step of the pallet is made of boxes and good
DULL = {"sandbags": 0.62, "sandpile": 0.62, "bagstack": 0.62, "crate": 0.35, "crate_long": 0.35, "pallet": 0.3}
OUT_COL = """
float3 c = lerp(C.rgb, dot(C.rgb, float3(0.3, 0.6, 0.1)) * float3(1.12, 1.0, 0.80), Dull); R = O.g; A = O.r; Nrm = N.rgb;
return c;
"""
ROOM_COL = """
float3 n = normalize(VN); float2 t = N.rg;
float3 pw = LWCToFloat(P); float3 fn = normalize(cross(ddx(pw), ddy(pw)));
if (dot(n, LWCToFloat(Cam) - pw) < 0.0) n = -n;                                                   // sheet seen from behind
n = normalize(float3(n.xy, lerp(clamp(n.z, -0.12, 0.12), n.z, smoothstep(0.25, 0.6, abs(fn.z)))));          // dents of an upright door are no dark holes
float side = saturate(n.z * 0.5 + 0.5), l = lerp(0.42, 1.0, side) * lerp(1.0, 0.5, smoothstep(-0.3, -0.9, n.z));
l *= 1.0 + t.y * 0.45 + t.x * 0.25;                                                             // relief of the scan, lamps above
l *= lerp(0.45, 1.0, smoothstep(0.0, 0.30, LWCToFloat(P).z * 0.01 - Foot)) ;                       // darker where it stands
float3 V = normalize(LWCToFloat(Cam) - LWCToFloat(P)), r = reflect(-V, n); float g = 1.0 - O.g;
float s = (0.04 + 0.5 * pow(1.0 - saturate(dot(V, n)), 5.0)) * (smoothstep(0.35, 0.98, r.z) * g * g * 2.2 + 0.3 * g);
return (C.rgb * O.r * l + s) * Light * 3.18;
"""


def _master(inside):
    def make(m):
        def tex(name, y, kind, sampler):
            e = B.expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -900, y)
            e.set_editor_property("parameter_name", name)
            e.set_editor_property("texture", unreal.load_asset(kind))
            e.set_editor_property("sampler_type", sampler)
            return e, "RGB"
        S = unreal.MaterialSamplerType
        C = tex("C", 0, "/Engine/EngineResources/DefaultTexture", S.SAMPLERTYPE_COLOR)
        N = tex("N", 300, "/Engine/EngineMaterials/DefaultNormal", S.SAMPLERTYPE_NORMAL)
        orm = _first("ORM")
        cs = unreal.load_asset(orm).get_editor_property("compression_settings")
        O = tex("O", 600, orm, S.SAMPLERTYPE_MASKS if cs == unreal.TextureCompressionSettings.TC_MASKS else S.SAMPLERTYPE_LINEAR_COLOR)
        if inside:
            m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
            cd = lambda i: kit._custom3(m, i, 900 + 100 * i)      # noqa: E731
            foot = B.expr(m, unreal.MaterialExpressionPerInstanceCustomData, -900, 1300)
            foot.set_editor_property("data_index", 3)
            c = B.hlsl(m, ROOM_COL, {"C": C, "N": N, "O": O, "VN": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, -900, 1000), ""), "P": B.expr(m, unreal.MaterialExpressionWorldPosition, -900, 1100),
                                     "Cam": B.expr(m, unreal.MaterialExpressionCameraPositionWS, -900, 1200), "Light": cd(0), "Foot": (foot, "")})
            B.out(m, c, MP.MP_EMISSIVE_COLOR)
        else:
            dull = B.expr(m, unreal.MaterialExpressionScalarParameter, -900, 900)              # takes the orange out of sacking and rust
            dull.set_editor_property("parameter_name", "Dull")
            c = B.custom_node(m, OUT_COL, {"C": C, "N": N, "O": O, "Dull": (dull, "")}, {"R": "FLOAT1", "A": "FLOAT1", "Nrm": "FLOAT3"})
            for pin, q in ((MP.MP_BASE_COLOR, "return"), (MP.MP_ROUGHNESS, "R"), (MP.MP_AMBIENT_OCCLUSION, "A"), (MP.MP_NORMAL, "Nrm")):
                B.out(m, c, pin, q)
            B.out(m, B.const(m, 0.4), MP.MP_SPECULAR)
            B.out(m, kit.shade_bounce(m, (c, "return"), (c, "A")), MP.MP_EMISSIVE_COLOR)
        m.set_editor_property("used_with_instanced_static_meshes", True)
    import fort_buildings
    return fort_buildings.cached("M_FabRoom" if inside else "M_FabOut", (ROOM_COL if inside else OUT_COL, kit.BOUNCE, 4), make)


def _files(key):
    return [p.split(".")[0] for p in EAL.list_assets(ROOT, True) if f"/{key}_tier" in p or f"_{key}/" in p]


def _first(suffix):
    return next(p for p in _files("wlkjbhn") if p.endswith("_" + suffix))


_M = {}


def thing(name, inside=False):
    """the mesh of a thing, with its own material"""
    if (name, inside) in _M:
        return _M[name, inside]
    key, which, size = THINGS[name]
    files = _files(key)
    tex = {}
    for s in ("B", "N", "ORM"):
        p = next((p for p in files if p.split("/")[-1].startswith("T_") and p.endswith("_" + s)), None)
        if not p:
            raise RuntimeError(f"fort props: {name} has no texture _{s}: {files}")
        t = tex[s] = unreal.load_asset(p)
        if t.get_editor_property("max_texture_size") != size:
            t.set_editor_property("max_texture_size", size)
            EAL.save_loaded_asset(t)
    path = f"{DEST}/{name}{'_in' if inside else ''}"
    dull = DULL.get(name, 0.15)
    parent = _master(inside)
    mi = unreal.load_asset(path + "_M") if EAL.does_asset_exist(path + "_M") else B.AT.create_asset(path.split("/")[-1] + "_M", DEST, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    if (not inside and abs(MEL.get_material_instance_scalar_parameter_value(mi, "Dull") - dull) > 0.001) or mi.get_editor_property("parent") != parent or len(mi.get_editor_property("texture_parameter_values")) < 3:
        MEL.set_material_instance_parent(mi, parent)
        for q, s in (("C", "B"), ("N", "N"), ("O", "ORM")):
            MEL.set_material_instance_texture_parameter_value(mi, q, tex[s])
        if not inside:
            MEL.set_material_instance_scalar_parameter_value(mi, "Dull", dull)
        if name in TWO:
            q = mi.get_editor_property("base_property_overrides")
            q.set_editor_property("override_two_sided", True)
            q.set_editor_property("two_sided", True)
            mi.set_editor_property("base_property_overrides", q)
        MEL.update_material_instance(mi)
        got = {str(t.parameter_info.name): t.parameter_value for t in mi.get_editor_property("texture_parameter_values")}
        if any(got.get(q) != tex[s] for q, s in (("C", "B"), ("N", "N"), ("O", "ORM"))):
            raise RuntimeError(f"fort props: the textures of {name} did not get into its material: {got}")
        EAL.save_loaded_asset(mi)
    if not EAL.does_asset_exist(path) or (name in NEAR and unreal.load_asset(path).get_num_lods() > 2):
        meshes = sorted(p for p in files if "/StaticMeshes/" in p)
        mesh = unreal.load_asset(path) if EAL.does_asset_exist(path) else EAL.duplicate_asset(meshes[which], path)
        ns = mesh.get_editor_property("nanite_settings")
        ns.enabled = False
        mesh.set_editor_property("nanite_settings", ns)
        n = mesh.get_num_triangles(0)
        r = mesh.get_bounds().sphere_radius / 100
        L = [(1.0, 1.0)] + ([(0.35, min(0.9, 2.54 * r / 14))] if n > 500 else []) + ([(0.10, min(0.5, 2.54 * r / 40))] if n > 1200 and name not in NEAR else [])
        o = unreal.StaticMeshReductionOptions()
        o.auto_compute_lod_screen_size = False
        o.reduction_settings = [unreal.StaticMeshReductionSettings(percent_triangles=a, screen_size=b) for a, b in L]
        sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
        sme.set_lods(mesh, o)
        sme.remove_collisions(mesh)
        sme.add_simple_collisions(mesh, unreal.ScriptCollisionShapeType.BOX)
        B.log(f"fort props: {name} {[mesh.get_num_triangles(k) for k in range(mesh.get_num_lods())]} triangles, textures {size}")
    mesh = unreal.load_asset(path)
    far_file = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "Tools", "out", "fort", "mesh", "pallet_far.fbx")
    if name == "pallet" and os.path.exists(far_file) and mesh.get_num_triangles(2) != 192:          # boxes with thicker slats (Tools/make_fort_pallet_far.py)
        sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
        low = kit._import(far_file, DEST + "/Tmp")
        low.set_material(0, mi)
        if sme.set_lod_from_static_mesh(mesh, 2, low, 0, True) != 2:
            raise RuntimeError("fort props: far step of the pallet failed")
        B.log(f"fort props: pallet far step {mesh.get_num_triangles(2)} triangles, {low.get_bounding_box()} in {mesh.get_bounding_box()}, {len(mesh.static_materials)} slots")
        EAL.delete_loaded_asset(low)
        EAL.save_loaded_asset(mesh)
    if mesh.get_num_lods() > 2:                                    # the coarsest step loses slats and corners: not before 50 m on the low setting
        sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
        have, far = list(sme.get_lod_screen_sizes(mesh)), min(0.5, 2.54 * mesh.get_bounds().sphere_radius / 100 / FAR.get(name, 130))
        if abs(have[2] - far) > 0.0005:
            sme.set_lod_screen_sizes(mesh, [1.0, have[1], far])
            EAL.save_loaded_asset(mesh)
    if mesh.get_material(0) != mi or name in NEAR:
        for i in range(len(mesh.static_materials)):
            mesh.set_material(i, mi)
        EAL.save_loaded_asset(mesh)
    _M[name, inside] = mesh
    return mesh


def place(c, name, L, label, light=None, cull=200, collide=True):
    """L: (x, y, z, yaw, scale or (sx, sy, sz)) in world metres, the middle of the foot of the thing. light: rooms only, colour of the light there"""
    mesh = thing(name, light is not None)
    b = mesh.get_bounding_box()
    ox, oy, oz = (b.min.x + b.max.x) / 2, (b.min.y + b.max.y) / 2, b.min.z
    xf = []
    for x, y, z, yaw, s in L:
        a = math.radians(yaw)
        sx, sy, sz = s if isinstance(s, tuple) else (s, s, s)
        dx, dy = ox * sx * math.cos(a) - oy * sy * math.sin(a), ox * sx * math.sin(a) + oy * sy * math.cos(a)
        xf.append(unreal.Transform(unreal.Vector(x * 100 - dx, y * 100 - dy, z * 100 - oz * sz), unreal.Rotator(roll=0, pitch=0, yaw=yaw), unreal.Vector(sx, sy, sz)))
    act = c.instances(mesh, xf, label, collide=collide, cull=cull, shadow=light is None)
    if light is not None:
        h = act.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
        h.set_num_custom_data_floats(4) if hasattr(h, "set_num_custom_data_floats") else h.set_editor_property("num_custom_data_floats", 4)
        for i, p in enumerate(L):
            for k, v in enumerate((*light, p[2])):
                h.set_custom_data_value(i, k, v, True)
    return act
