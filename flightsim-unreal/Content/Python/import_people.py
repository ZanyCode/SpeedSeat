"""The people (Tools/build_people.py) in the game: textures, material, meshes with four LODs. Called by kit.py; alone:
python Tools/dev/ssf.py py Content/Python/import_people.py     (environment SSF_ONLY=person_walk,... or crew)

Every person has one texture pair and one material instance of M_People: T_<name>_C = colour, alpha = cut out (hair, brows), T_<name>_N = normal
(red, green), shade (blue) and gloss (alpha, a factor of the roughness). Vertex colour: red = top, green = trousers or skirt (both coloured by the instance, the texture's mean there
is 0.5), blue = skin, alpha = roughness. Custom data of an instance: 0-2 skin, 3-5 top, 6-8 lower part, linear; negative = the person's own.
"""
import glob
import json
import os

import unreal

import build_level as B

EAL, MEL, MP = B.EAL, B.MEL, unreal.MaterialProperty
SRC = os.path.join(B.TOOLS_OUT, "people")
HOME = "/Game/Flight/People"
DEST = "/Game/Flight/Kit/Meshes"
DIST = (6.0, 24.0, 70.0)               # metres at which the reduced models take over

COLOUR = """
float3 c = C.rgb;
float3 top = D1.x >= 0.0 ? D1 : Top, low = D2.x >= 0.0 ? D2 : Low;
top = lerp(dot(top, float3(0.3, 0.6, 0.1)).xxx, top, 0.66);      // worn cloth: a pure blue turned to teal in the evening light
c *= lerp(1.0, 2.0 * top, VC.r) * lerp(1.0, 2.0 * low, VC.g);
float3 skin = D0.x >= 0.0 ? clamp(pow(D0 / float3(0.17, 0.085, 0.05), 0.45), 0.72, 1.32) : 1.0;      // not everybody has the same skin
c *= lerp(1.0, skin, VC.b);
float2 t = (N.rg * 2.0 - 1.0) * float2(1.0, -1.0);      // baked with green up, the engine wants it down
Nrm = float3(t, sqrt(saturate(1.0 - dot(t, t))));
float ao = N.b;
c *= lerp(1.0, ao, 0.35 - 0.2 * VC.b);
c *= lerp(1.0, 0.45 + 0.55 * smoothstep(0.0, 11.0, LP.z), Feet);      // dust and shade where shoes meet the ground
A = ao;
// skin: a soft shine from sweat and sun lotion, cloth none
R = (VC.a + VC.b * 0.09) * G;
S = (0.35 + 0.05 * VC.b) * (VC.a > 0.9 ? 0.45 : 1.0);      // hair is matt
return c;
"""

# breathing and a slow shift of the weight, a few millimetres; the feet stand still. Not on Niedrig (there the branch is a constant 0)
SWAY = """
float h = saturate((LP.z - 40.0) / 130.0);
float t = Clock * 6.2832, a = Rnd * 6.2832 + dot(frac(LWCToFloat(OP).xy * 0.0137), 6.2832);
float near = saturate(3.0 - length(LWCToFloat(CP) - LWCToFloat(OP)) / 1000.0);
float2 lean = float2(sin(t * 0.11 + a), sin(t * 0.083 + a * 1.7)) * h * h * 0.8;
float chest = saturate(1.0 - abs(LP.z - 128.0) / 26.0) * (0.5 + 0.5 * sin(t * 0.27 + a * 2.3)) * 0.35;
return (float3(lean, 0.0) + N * chest) * near;
"""


# what the ground's light meets: more of it on skin (faces under hats), and a bright point in the wet eye, always towards the one who looks
LIGHT = """
float3 v = normalize(V), n = normalize(N);
float3 to = normalize(float3(v.xy * 0.55 + float2(-v.y, v.x) * 0.30, 0.62));
float eye = step(VC.a, 0.2);
float glint = smoothstep(0.90, 0.97, dot(reflect(-v, n), to)) * eye;
float3 c = lerp(C, dot(C, float3(0.3, 0.6, 0.1)).xxx, 0.35 * VC.b);      // sand throws warm light: without this hands glow orange
return c * (1.0 + 1.1 * VC.b + 1.4 * eye) + glint * 3.5;
"""


def _sway(m):
    ins = {"LP": unreal.MaterialExpressionLocalPosition, "Clock": unreal.MaterialExpressionTime, "Rnd": unreal.MaterialExpressionPerInstanceRandom, "OP": unreal.MaterialExpressionObjectPositionWS,
           "CP": unreal.MaterialExpressionCameraPositionWS, "N": unreal.MaterialExpressionVertexNormalWS}
    w = B.hlsl(m, SWAY, {n: B.expr(m, c, -1000, 1600 + i * 100) for i, (n, c) in enumerate(ins.items())}, x=-600, y=1600)
    B.out(m, B.qswitch(m, w, B.const(m, (0.0, 0.0, 0.0), -600, 1900), -300, 1700), MP.MP_WORLD_POSITION_OFFSET)


BOUNCE = (1.15, .4)                                         # light from the ground on Hoch and Niedrig; part of the recipe, a change makes a new material


def _material(cut, still=False):
    import kit

    def make(m):
        if cut:
            m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
            m.set_editor_property("two_sided", True)
            m.set_editor_property("opacity_mask_clip_value", 0.35)
        s = []
        for i, (n, srgb) in enumerate((("C", True), ("N", False))):
            e = B.expr(m, unreal.MaterialExpressionTextureSampleParameter2D, -1000, i * 300)
            e.set_editor_property("parameter_name", n)
            t = _texture(SRC, HOME, "person_stand", n)          # imported here if need be: without a picture the material does not compile
            if not t:
                raise RuntimeError(f"people: T_person_stand_{n} is missing")
            e.set_editor_property("texture", t)
            e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR if srgb else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            s.append(e)
        p = {}
        for i, n in enumerate(("Top", "Low")):
            e = B.expr(m, unreal.MaterialExpressionVectorParameter, -1000, 600 + i * 200)
            e.set_editor_property("parameter_name", n)
            e.set_editor_property("default_value", unreal.LinearColor(.4, .4, .4, 1))
            p[n] = (e, "")
        vc = B.expr(m, unreal.MaterialExpressionVertexColor, -1300, 1000)
        va = B.expr(m, unreal.MaterialExpressionAppendVector, -1000, 1000)
        MEL.connect_material_expressions(vc, "", va, "A")
        MEL.connect_material_expressions(vc, "A", va, "B")
        c = B.custom_node(m, COLOUR, {"C": (s[0], "RGB"), "N": (s[1], "RGB"), "G": (s[1], "A"), "VC": (va, ""), **p, "LP": (B.expr(m, unreal.MaterialExpressionLocalPosition, -1300, 1500), ""), "Feet": (B.const(m, 0.0 if still else 1.0, -1300, 1600), ""), "D0": (kit._custom3(m, 0, 1200), ""), "D1": (kit._custom3(m, 3, 1300), ""), "D2": (kit._custom3(m, 6, 1400), "")},
                          {"R": "FLOAT1", "A": "FLOAT1", "S": "FLOAT1", "Nrm": "FLOAT3"})
        B.out(m, c, MP.MP_BASE_COLOR, "return")
        for q, n in ((MP.MP_ROUGHNESS, "R"), (MP.MP_AMBIENT_OCCLUSION, "A"), (MP.MP_SPECULAR, "S"), (MP.MP_NORMAL, "Nrm")):
            B.out(m, c, q, n)
        if cut:
            B.out(m, s[0], MP.MP_OPACITY_MASK, "A")
        # light that the sunlit ground throws back: faces under a hat are not black
        lit = B.custom_node(m, LIGHT, {"C": (c, "return"), "VC": (va, ""), "N": (B.expr(m, unreal.MaterialExpressionVertexNormalWS, -1300, 1800), ""),
                                       "V": (B.expr(m, unreal.MaterialExpressionCameraVectorWS, -1300, 1900), "")}, {}, -300)
        B.out(m, kit.shade_bounce(m, (lit, ""), high=BOUNCE[0], low=BOUNCE[1]), MP.MP_EMISSIVE_COLOR)
        if not still:                                          # the crew sits still, its arms are meshes of their own
            _sway(m)
    return kit.cached(("M_PeopleCut" if cut else "M_People") + ("Still" if still else ""), (COLOUR, LIGHT, "" if still else SWAY, cut, 3, "bounce", *BOUNCE), make)


def _texture(src, home, name, kind):
    t = B.tex(os.path.join(src, f"T_{name}_{kind}.png"), home, srgb=kind == "C")
    want = {"compression_settings": unreal.TextureCompressionSettings.TC_BC7, "max_texture_size": 2048 if kind == "C" or name == "arms" else 1024, "lod_group": unreal.TextureGroup.TEXTUREGROUP_WORLD}
    ch = False
    for k, v in want.items():
        if t.get_editor_property(k) != v:
            t.set_editor_property(k, v)
            ch = True
    if ch:
        EAL.save_loaded_asset(t)
    return t


def _instance(home, name, slot, info, C, N):
    path = f"{home}/MI_{name}{'_Cut' if slot else ''}"
    mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else B.AT.create_asset(path.rsplit("/", 1)[1], home, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    p = _material(bool(slot), home.endswith("Crew"))
    if mi.get_editor_property("parent") != p:
        MEL.set_material_instance_parent(mi, p)
    MEL.set_material_instance_texture_parameter_value(mi, "C", C)
    MEL.set_material_instance_texture_parameter_value(mi, "N", N)
    for k, v in (("Top", info["top"]), ("Low", info["low"])):
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1))
    MEL.update_material_instance(mi)
    EAL.save_loaded_asset(mi)
    return mi


def _figure(src, home, name, info, dest, dist, solid):
    """one texture pair -> {mesh name: StaticMesh}; a figure can consist of several meshes (driver's arms)"""
    import kit
    import saving
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    res, mis = {}, None
    for i in (0, 1):                                           # a new version of the material reaches the figures that are skipped below as well
        path = f"{home}/MI_{name}{'_Cut' if i else ''}"
        mi = unreal.load_asset(path) if EAL.does_asset_exist(path) else None
        if mi and mi.get_editor_property("parent") != _material(bool(i), home.endswith("Crew")):
            MEL.set_material_instance_parent(mi, _material(bool(i), home.endswith("Crew")))
            MEL.update_material_instance(mi)
            EAL.save_loaded_asset(mi)
    for part in info["tris"]:
        files = [os.path.join(src, part + s + ".fbx") for s in ("", "_lod1", "_lod2", "_lod3")]
        tx = [os.path.join(src, f"T_{name}_{k}.png") for k in "CN"]
        new, stamp, now = kit._stamp("people_" + part, files + tx, f";{dist};5")
        asset = f"{dest}/{part}"
        mesh = unreal.load_asset(asset) if EAL.does_asset_exist(asset) else None
        if mesh and not new:
            res[part] = mesh
            continue
        if mis is None:
            C, N = _texture(src, home, name, "C"), _texture(src, home, name, "N")
            mis = [_instance(home, name, i, info, C, N) for i in (0, 1)]
        if mesh and mesh.get_num_lods() > 1:
            sme.remove_lods(mesh)
        mesh = kit._import(files[0], dest)
        if not mesh:
            B.log(f"people: {part} was not imported")
            continue
        ns = mesh.get_editor_property("nanite_settings")
        if ns.enabled:
            ns.enabled = False
            mesh.set_editor_property("nanite_settings", ns)

        def settings(ms):
            bs = sme.get_lod_build_settings(ms, 0)
            bs.set_editor_property("recompute_normals", False)
            bs.set_editor_property("recompute_tangents", True)
            bs.set_editor_property("generate_lightmap_u_vs", False)
            sme.set_lod_build_settings(ms, 0, bs)

        def dress(ms):
            for i, sm in enumerate(ms.static_materials):
                ms.set_material(i, mis["Cut" in str(sm.material_slot_name)])
        settings(mesh)
        dress(mesh)
        for k, f in enumerate(files[1:], 1):
            low = kit._import(f, f"/Game/Flight/Kit/TmpP{k}")
            settings(low)
            dress(low)
            if sme.set_lod_from_static_mesh(mesh, k, low, 0, True) != k:
                B.log(f"people: LOD {k} of {part} failed")
            EAL.delete_loaded_asset(low)
        sme.set_lod_screen_sizes(mesh, B.lod_screens(mesh, dist))
        dress(mesh)
        body = mesh.get_editor_property("body_setup")
        if body and solid:
            body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        if not saving.save(mesh):
            kit._done(stamp, now)
        else:
            B.log(f"people: {part} could not be saved")
        b = mesh.get_bounding_box()
        B.log(f"people: {part} {[mesh.get_num_triangles(k) for k in range(mesh.get_num_lods())]} min {[round(v) for v in b.min.to_tuple()]} max {[round(v) for v in b.max.to_tuple()]}")
        res[part] = mesh
    return res


def _tidy():
    """earlier versions of the two materials that nothing uses any more"""
    keep = {_material(c, still).get_path_name().split(".")[0] for c in (False, True) for still in (False, True)}
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    for a in EAL.list_assets("/Game/Flight/Materials/Cache", False):
        a = a.split(".")[0]
        if a.rsplit("/", 1)[1].startswith("M_People") and a not in keep:
            users = [str(u) for u in reg.get_referencers(a, unreal.AssetRegistryDependencyOptions()) or [] if str(u) != a]
            B.log(f"people: {a} " + (f"still used by {users[:4]}" if users else "deleted"))
            if not users:
                EAL.delete_asset(a)


def _all(src, home, dest, dist, solid, only=None):
    """imports what is new. Two editors at once (an island build and an import) would break each other's files: the second one uses what is
    there; and a figure that fails never stops a build"""
    import time
    res, lock = {}, os.path.join(B.PROJ, "Saved", "import_stamps", "people.lock")
    os.makedirs(os.path.dirname(lock), exist_ok=True)
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 300 and open(lock).read() != str(os.getpid()):
        B.log("people: another editor imports them right now, the models stay as they are")
        return res
    try:
        for name, info in _infos(src).items():
            if only and name not in only:
                continue
            with open(lock, "w") as f:
                f.write(str(os.getpid()))
            try:
                res.update(_figure(src, home, name, info, dest, dist, solid))
            except Exception as e:                             # noqa: BLE001
                B.log(f"people: {name} FAILED: {e!r}")
    finally:
        if os.path.exists(lock):
            os.remove(lock)
    return res


def _infos(src):
    return {os.path.basename(p)[:-5]: json.load(open(p)) for p in sorted(glob.glob(os.path.join(src, "*.json")))}


def _there(dest, start, only):
    """a clone without the generated files: the meshes as they are in Git"""
    res = {}
    for a in EAL.list_assets(dest, False):
        n = a.rsplit("/", 1)[1].split(".")[0]
        if n.startswith(start) and (not only or n in only):
            res[n] = unreal.load_asset(a)
    return res


def meshes(only=None):
    """{name: StaticMesh} of the people in the village and on the airfield; new or changed files are imported"""
    res = _there(DEST, "person_", only)
    res.update(_all(SRC, HOME, DEST, DIST, True, only))
    B.log(f"people: {len(res)} meshes")
    return res


def crew():
    """driver of the jeep and pilot of the Cessna (Tools/build_crew.py)"""
    return _all(os.path.join(B.TOOLS_OUT, "crew"), HOME + "/Crew", HOME + "/Crew", (4.0, 14.0, 45.0), False)


if __name__ == "__main__":
    o = os.environ.get("SSF_ONLY", "")
    if o != "crew":
        meshes(set(o.split(",")) if o else None)
    if o in ("", "crew"):
        crew()
    if not o:
        _tidy()
