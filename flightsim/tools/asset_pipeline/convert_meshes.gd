extends SceneTree
# godot --headless --path <project> -s convert_meshes.gd -- <bin_dir> <res_dir>

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var src: String = args[0]
	var dst: String = args[1]
	DirAccess.make_dir_recursive_absolute(dst)
	for f in DirAccess.get_files_at(src):
		if not f.ends_with(".bin"):
			continue
		var raw := FileAccess.get_file_as_bytes(src.path_join(f))
		var head := raw.slice(0, 8).to_int32_array()
		var v := head[0]
		var n := head[1]
		var o := 8
		var pos := raw.slice(o, o + v * 12).to_float32_array(); o += v * 12
		var nrm := raw.slice(o, o + v * 12).to_float32_array(); o += v * 12
		var uv := raw.slice(o, o + v * 8).to_float32_array(); o += v * 8
		var uv2 := raw.slice(o, o + v * 8).to_float32_array(); o += v * 8
		var col := raw.slice(o, o + v * 16).to_float32_array(); o += v * 16
		var idx := raw.slice(o, o + n * 4).to_int32_array()
		var P := PackedVector3Array()
		var N := PackedVector3Array()
		var U := PackedVector2Array()
		var U2 := PackedVector2Array()
		var C := PackedColorArray()
		P.resize(v); N.resize(v); U.resize(v); U2.resize(v); C.resize(v)
		for i in v:
			P[i] = Vector3(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2])
			N[i] = Vector3(nrm[i * 3], nrm[i * 3 + 1], nrm[i * 3 + 2]).normalized()
			U[i] = Vector2(uv[i * 2], uv[i * 2 + 1])
			U2[i] = Vector2(uv2[i * 2], uv2[i * 2 + 1])
			C[i] = Color(col[i * 4], col[i * 4 + 1], col[i * 4 + 2], col[i * 4 + 3])
		# weld identical vertices (the bake writes 3 per triangle)
		var st := SurfaceTool.new()
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = P
		arrays[Mesh.ARRAY_NORMAL] = N
		arrays[Mesh.ARRAY_TEX_UV] = U
		arrays[Mesh.ARRAY_TEX_UV2] = U2
		arrays[Mesh.ARRAY_COLOR] = C
		arrays[Mesh.ARRAY_INDEX] = idx
		var tmp := ArrayMesh.new()
		tmp.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		st.create_from(tmp, 0)
		st.index()
		var mesh := st.commit()
		mesh.resource_name = f.get_basename()
		var out := dst.path_join(f.get_basename() + ".res")
		var err := ResourceSaver.save(mesh, out, ResourceSaver.FLAG_COMPRESS)
		print("mesh ", out, " verts ", v, " tris ", n / 3, " err ", err)
	quit()
