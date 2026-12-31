"""Weapons and hands of the fight on foot (Tools/build_foot_models.py) in the game: one material, meshes in /Game/Flight/Fort/Foot.

    python Tools/dev/ssf.py py Content/Python/import_foot_models.py
"""
import glob
import os

import unreal

import build_level as B
import kit
import saving

MP = unreal.MaterialProperty
HOME = "/Game/Flight/Fort/Foot"


def material():
    def make(m):
        m.set_editor_property("used_with_instanced_static_meshes", True)
        v = B.expr(m, unreal.MaterialExpressionVertexColor, -900, 0)
        uv = B.expr(m, unreal.MaterialExpressionTextureCoordinate, -900, 300)
        q = B.expr(m, unreal.MaterialExpressionTransformPosition, -900, 500)
        q.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
        q.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
        B.MEL.connect_material_expressions(B.expr(m, unreal.MaterialExpressionWorldPosition, -1100, 500), "", q, "")
        # grain along the wood, scratches on metal, both faint
        g = B.hlsl(m, """float3 p = LWCToFloat(Q);
float a = sin(p.z * 9.0 + sin(p.x * 0.7) * 2.0 + sin(p.y * 6.0) * 1.5) * 0.5 + sin(p.z * 23.0 + sin(p.x * 1.3 + 2.0) * 3.0) * 0.3;
float b = frac(sin(dot(floor(p * 14.0), float3(12.9, 78.2, 37.7))) * 43758.5) - 0.5;
return UV.x > 0.05 ? b * 0.07 : a * 0.11 + b * 0.07;""", {"Q": q, "UV": uv}, "FLOAT1", x=-600, y=450)
        base = B.hlsl(m, "return V.rgb * (1.0 + G);", {"V": v, "G": g}, x=-400)
        B.out(m, base, MP.MP_BASE_COLOR)
        B.out(m, B.hlsl(m, "return UV.x;", {"UV": uv}, "FLOAT1", y=200), MP.MP_METALLIC)
        B.out(m, B.hlsl(m, "return clamp(1.0 - UV.y - G * 0.6, 0.15, 0.95);", {"UV": uv, "G": g}, "FLOAT1", y=300), MP.MP_ROUGHNESS)
        B.out(m, B.hlsl(m, "return A;", {"A": (v, "A")}, "FLOAT1", y=600), MP.MP_AMBIENT_OCCLUSION)
        B.out(m, B.bounce_light(m, base, occ=(v, "A")), MP.MP_EMISSIVE_COLOR)
    return kit.cached("M_Foot", ("foot things", 2), make)


def main():
    mat = material()
    sme = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for f in sorted(glob.glob(os.path.join(B.TOOLS_OUT, "foot", "SM_*.fbx"))):
        name = os.path.splitext(os.path.basename(f))[0]
        new, stamp, now = kit._stamp("foot_" + name, [f], ";2")
        if not new and B.EAL.does_asset_exist(f"{HOME}/{name}"):
            continue
        mesh = kit._import(f, HOME)
        bs = sme.get_lod_build_settings(mesh, 0)
        for k, x in (("recompute_normals", False), ("recompute_tangents", True), ("generate_lightmap_u_vs", False), ("remove_degenerates", True)):
            bs.set_editor_property(k, x)
        sme.set_lod_build_settings(mesh, 0, bs)
        ns = mesh.get_editor_property("nanite_settings")
        ns.enabled = False
        mesh.set_editor_property("nanite_settings", ns)
        for k in range(len(mesh.static_materials)):
            mesh.set_material(k, mat)
        sme.remove_collisions(mesh)
        if not saving.save(mesh):
            kit._done(stamp, now)
        b = mesh.get_bounding_box()
        B.log(f"foot models: {name} {mesh.get_num_triangles(0)} min {[round(v) for v in b.min.to_tuple()]} max {[round(v) for v in b.max.to_tuple()]}")


main()
