"""Editor side of `ssf.py budget`: reads what the assets of the island cost and writes it to BUDGET_OUT as JSON.

BUDGET_FILTER: regular expression for the paths of the meshes (empty = everything the map and the scatter use),
BUDGET_MAP=0: don't load the map, look only at the assets below BUDGET_DIRS. ssf.py judges and prints.
"""
import collections
import json
import os
import re
import struct

import unreal

AR = unreal.AssetRegistryHelpers.get_asset_registry()
MEL = unreal.MaterialEditingLibrary
SME = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
OUT = os.environ["BUDGET_OUT"]
FILTER = re.compile(os.environ.get("BUDGET_FILTER") or ".", re.I)
WITH_MAP = os.environ.get("BUDGET_MAP", "1") == "1"
DIRS = [d for d in os.environ.get("BUDGET_DIRS", "/Game/Flight,/Game/Added,/Game/Fab").split(",") if d]
BYTES = {"TC_DEFAULT": None, "TC_NORMALMAP": 1.0, "TC_MASKS": None, "TC_GRAYSCALE": 1.0, "TC_ALPHA": 0.5, "TC_BC7": 1.0, "TC_HDR": 8.0, "TC_HDR_COMPRESSED": 1.0,
         "TC_VECTOR_DISPLACEMENTMAP": 4.0, "TC_EDITOR_ICON": 4.0, "TC_HALF_FLOAT": 2.0, "TC_DISPLACEMENTMAP": 1.0}


def prop(o, name, default=None):
    try:
        return o.get_editor_property(name)
    except Exception:  # noqa: BLE001
        return default


def placed():
    """mesh path -> [components, instances, shadow casters, collision bodies]; mesh -> materials set on the components"""
    use = collections.defaultdict(lambda: [0, 0, 0])
    overrides = collections.defaultdict(set)
    scatter = {}
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a, unreal.IslandScatter):
            layers = list(a.get_editor_property("scatter_layers"))
            path = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir()), "Data", "scatter.bin")
            per = [[] for _ in layers]
            if os.path.exists(path):      # 28 bytes per plant, the last 4 are attempt (24 bits) and mesh (8 bits): IslandScatter.h
                b = open(path, "rb").read()
                _, n = struct.unpack_from("<Ii", b, 0)
                pos = 8
                for i in range(n):
                    k, = struct.unpack_from("<i", b, pos)
                    pos += 4
                    if i < len(per):
                        per[i] = [v[0] for v in struct.iter_unpack("<24xI", b[pos:pos + 28 * k])]
                    pos += 28 * k
            for L, plants in zip(layers, per):
                meshes = [m for m in L.get_editor_property("meshes") if m]
                attempts = L.get_editor_property("density_per_km2") * 0.38 * (a.get_editor_property("extent_m") / 1000.0) ** 2      # Niedrig
                counts = collections.Counter(v >> 24 for v in plants if (v & 0xFFFFFF) < attempts)
                for i, m in enumerate(meshes):
                    u = use[m.get_path_name()]
                    u[0] += 1
                    u[1] += counts.get(i, 0)
                    u[2] += int(bool(L.get_editor_property("cast_shadow")))
                    scatter[m.get_path_name()] = True
            continue
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            m = c.get_editor_property("static_mesh")
            if not m:
                continue
            u = use[m.get_path_name()]
            u[0] += 1
            u[1] += c.get_instance_count() if isinstance(c, unreal.InstancedStaticMeshComponent) else 1
            u[2] += int(bool(c.get_editor_property("cast_shadow")))
            for mm in c.get_editor_property("override_materials"):
                if mm:
                    overrides[m.get_path_name()].add(mm.get_path_name())
    for gt in AR.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Landscape", "LandscapeGrassType"), False):
        for v in gt.get_asset().get_editor_property("grass_varieties"):
            m = v.get_editor_property("grass_mesh")
            if m:
                scatter[m.get_path_name()] = True
                use[m.get_path_name()][0] += 0
    return use, overrides, scatter


def textures_of(package, seen=None):
    """all textures a package depends on, through material instances and functions"""
    seen = set() if seen is None else seen
    r = set()
    opt = unreal.AssetRegistryDependencyOptions(include_soft_package_references=False, include_hard_package_references=True)
    for d in AR.get_dependencies(package, opt) or []:
        d = str(d)
        if d in seen or not d.startswith(("/Game/", "/Engine/")):
            continue
        seen.add(d)
        for ad in AR.get_assets_by_package_name(d):
            cls = str(ad.asset_class_path.asset_name)
            if cls.startswith("Texture"):
                r.add(str(ad.package_name) + "." + str(ad.asset_name))
            elif cls.startswith("Material"):
                r |= textures_of(d, seen)
    return r


def material(path):
    m = unreal.load_asset(path)
    base = m.get_base_material()
    r = {"base": base.get_path_name(), "blend": str(prop(base, "blend_mode")).split(".")[-1].split(":")[0].replace("BLEND_", "").strip("<> "),
         "two_sided": bool(prop(base, "two_sided", False)), "textures": sorted(textures_of(path.split(".")[0]))}
    try:
        s = MEL.get_statistics(m)
        r.update(ps=s.get_editor_property("num_pixel_shader_instructions"), vs=s.get_editor_property("num_vertex_shader_instructions"), samples=s.get_editor_property("num_pixel_texture_samples"),
                 samplers=s.get_editor_property("num_samplers"))
    except Exception as e:  # noqa: BLE001
        r["error"] = str(e)[:120]
    return r


def texture(path):
    t = unreal.load_asset(path)
    r = {"class": t.get_class().get_name()}
    if isinstance(t, unreal.Texture2D):
        # of the source: a texture that is still being built says 32 x 32
        w, h = t.blueprint_get_size_x(), t.blueprint_get_size_y()
        d = re.match(r"(\d+)x(\d+)", str(AR.get_asset_by_object_path(path).get_tag_value("Dimensions") or ""))
        if d:
            w, h = int(d[1]), int(d[2])
        top = prop(t, "max_texture_size", 0) or 0
        while top and max(w, h) > top:
            w, h = w // 2, h // 2
        comp = str(prop(t, "compression_settings")).split(".")[-1].split(":")[0].strip("<> ")
        mips = "NO_MIPMAPS" not in str(prop(t, "mip_gen_settings")) and (w & (w - 1)) == 0 and (h & (h - 1)) == 0
        per = BYTES.get(comp)
        if per is None:      # BC1 without, BC3 with alpha
            per = 0.5 if prop(t, "compression_no_alpha", False) or not t.get_class().get_name() == "Texture2D" else 1.0
        r.update(w=w, h=h, comp=comp, mips=mips, bias=prop(t, "lod_bias", 0), mb=w * h * per * (1.333 if mips else 1.0) / 1048576.0)
    return r


def main():
    use, overrides, scatter, extra = {}, {}, {}, set()
    if WITH_MAP:
        unreal.EditorLoadingAndSavingUtils.load_map(os.environ.get("BUDGET_LEVEL", "/Game/Maps/Island"))
        use, overrides, scatter = placed()
        for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
            if isinstance(a, unreal.LandscapeProxy) and prop(a, "landscape_material"):
                extra.add(a.get_editor_property("landscape_material").get_path_name())
        paths = [p for p in use if FILTER.search(p)]
    else:
        paths = []
        for d in DIRS:
            for ad in AR.get_assets_by_path(d, recursive=True):
                if str(ad.asset_class_path.asset_name) == "StaticMesh" and FILTER.search(str(ad.package_name)):
                    paths.append(f"{ad.package_name}.{ad.asset_name}")
    meshes, mats, texs = {}, {}, {}
    for p in sorted(paths):
        m = unreal.load_asset(p)
        if not m:
            continue
        n = m.get_num_lods()
        b = m.get_bounds()
        nan = prop(m, "nanite_settings")
        used = sorted(({sm.material_interface.get_path_name() for sm in m.static_materials if sm.material_interface}) | set(overrides.get(p, ())))
        meshes[p] = {"tris": [m.get_num_triangles(i) for i in range(n)], "screens": [round(v, 4) for v in SME.get_lod_screen_sizes(m)], "sections": m.get_num_sections(0),
                     "radius": b.sphere_radius / 100.0, "nanite": bool(nan and prop(nan, "enabled")), "materials": used, "use": list(use[p]) if p in use else None,
                     "scattered": p in scatter or bool(p in use and use[p][1] > use[p][0])}
        for q in used:
            if q not in mats and q.startswith(("/Game/", "/Engine/")):
                mats[q] = material(q)
                for t in mats[q]["textures"]:
                    if t not in texs:
                        texs[t] = texture(t)
    for q in extra:
        if FILTER.search(q):
            mats[q] = material(q)
            for t in mats[q]["textures"]:
                texs.setdefault(t, None)
                texs[t] = texs[t] or texture(t)
    json.dump({"meshes": meshes, "materials": mats, "textures": texs}, open(OUT, "w"), indent=1)


main()
