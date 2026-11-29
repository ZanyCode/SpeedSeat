extends RefCounted
## Accumulates skinned triangle geometry per material surface and turns it into one ArrayMesh.
##
## Every vertex is bound to exactly one bone (`bone`), so the whole aircraft (including moving
## control surfaces, prop and wheels) renders as ONE MeshInstance3D with one draw call per
## material. Vertex attributes used by the paint shader:
##   UV  = (z, y) of the rest position  (livery coordinates)
##   UV2 = (flag, x)                    (flag selects the livery region, see aircraft_paint.gdshader)
## Triangles are wound automatically so that their front face agrees with the vertex normals.

const SURFACE_COUNT := 7

var bone: int = 0                       # bone index for all following vertices
var flag: float = 0.0                   # livery flag written to UV2.x
var color: Color = Color.WHITE          # default vertex colour

var _v: Array[PackedVector3Array] = []
var _n: Array[PackedVector3Array] = []
var _c: Array[PackedColorArray] = []
var _uv: Array[PackedVector2Array] = []
var _uv2: Array[PackedVector2Array] = []
var _b: Array[PackedInt32Array] = []
var _i: Array[PackedInt32Array] = []
var _s: int = 0


func _init() -> void:
	for k in SURFACE_COUNT:
		_v.append(PackedVector3Array())
		_n.append(PackedVector3Array())
		_c.append(PackedColorArray())
		_uv.append(PackedVector2Array())
		_uv2.append(PackedVector2Array())
		_b.append(PackedInt32Array())
		_i.append(PackedInt32Array())


func surface(s: int) -> void:
	_s = s


func vertex(p: Vector3, n: Vector3, c: Color, uv: Vector2 = Vector2(INF, INF)) -> int:
	var s := _s
	_v[s].append(p)
	_n[s].append(n)
	_c[s].append(c)
	_uv[s].append(Vector2(p.z, p.y) if uv.x == INF else uv)
	_uv2[s].append(Vector2(flag, p.x))
	_b[s].append(bone)
	return _v[s].size() - 1


## Adds a triangle wound so that its front face points along the average vertex normal.
func tri(a: int, b: int, c: int) -> void:
	var v := _v[_s]
	var nrm := _n[_s]
	var face := (v[b] - v[a]).cross(v[c] - v[a])
	# Godot: clockwise = front face, i.e. the geometric (CCW) normal must point away from the front.
	if face.dot(nrm[a] + nrm[b] + nrm[c]) > 0.0:
		_i[_s].append_array([a, c, b])
	else:
		_i[_s].append_array([a, b, c])


func quad(a: int, b: int, c: int, d: int) -> void:
	tri(a, b, c)
	tri(a, c, d)


## Triangulated grid. rows[i][j]; rows are lofted cross-sections. Normals are smooth
## (accumulated face normals) unless `normals` is given. `wrap` closes each row into a ring.
## The normal direction is chosen to point away from the grid's centroid unless `outward` is
## false (then the caller's `flip` decides).
func grid(rows: Array, wrap: bool, colors: Array = [], normals: Array = [], outward: bool = true,
		flip: bool = false, uvs: Array = []) -> void:
	var nr := rows.size()
	if nr < 2:
		return
	var nc: int = (rows[0] as PackedVector3Array).size()
	var nrm: Array[PackedVector3Array] = []
	if normals.is_empty():
		for i in nr:
			var z := PackedVector3Array()
			z.resize(nc)
			nrm.append(z)
		var segs := nc if wrap else nc - 1
		for i in nr - 1:
			var r0: PackedVector3Array = rows[i]
			var r1: PackedVector3Array = rows[i + 1]
			for j in segs:
				var j1 := (j + 1) % nc
				var fn := (r1[j1] - r0[j]).cross(r0[j1] - r1[j])
				nrm[i][j] += fn
				nrm[i][j1] += fn
				nrm[i + 1][j] += fn
				nrm[i + 1][j1] += fn
		var sgn := -1.0 if flip else 1.0
		if outward:
			var cen := Vector3.ZERO
			for r in rows:
				for p in (r as PackedVector3Array):
					cen += p
			cen /= float(nr * nc)
			var acc := 0.0
			for i in nr:
				for j in nc:
					acc += nrm[i][j].dot((rows[i] as PackedVector3Array)[j] - cen)
			sgn = 1.0 if acc >= 0.0 else -1.0
		for i in nr:
			for j in nc:
				nrm[i][j] = (nrm[i][j] * sgn).normalized()
				if nrm[i][j] == Vector3.ZERO:
					nrm[i][j] = Vector3.UP
	else:
		for r in normals:
			nrm.append(r)
	var idx: Array[PackedInt32Array] = []
	for i in nr:
		var row := PackedInt32Array()
		var pr: PackedVector3Array = rows[i]
		for j in nc:
			var col := color
			if not colors.is_empty():
				var cr = colors[i]
				col = cr[j] if cr is PackedColorArray else cr
			var uv := Vector2(INF, INF)
			if not uvs.is_empty():
				uv = (uvs[i] as PackedVector2Array)[j]
			row.append(vertex(pr[j], nrm[i][j], col, uv))
		idx.append(row)
	var segs2 := nc if wrap else nc - 1
	for i in nr - 1:
		for j in segs2:
			var j1 := (j + 1) % nc
			quad(idx[i][j], idx[i + 1][j], idx[i + 1][j1], idx[i][j1])


## Fan cap over a closed ring with a flat normal (direction chosen by `n`).
func fan(ring: PackedVector3Array, center: Vector3, n: Vector3, col: Color = Color(-1, 0, 0)) -> void:
	var c := color if col.r < 0.0 else col
	var ci := vertex(center, n, c)
	var first := -1
	var prev := -1
	for p in ring:
		var k := vertex(p, n, c)
		if prev >= 0:
			tri(ci, prev, k)
		else:
			first = k
		prev = k
	if ring.size() > 2 and ring[0].distance_to(ring[ring.size() - 1]) > 1e-5:
		tri(ci, prev, first)


## Axis-aligned box in the frame `xf` (flat shaded).
func box(xf: Transform3D, size: Vector3, col: Color = Color(-1, 0, 0)) -> void:
	var c := color if col.r < 0.0 else col
	var h := size * 0.5
	var faces := [
		[Vector3.RIGHT, Vector3.UP, Vector3.BACK], [Vector3.LEFT, Vector3.UP, Vector3.FORWARD],
		[Vector3.UP, Vector3.BACK, Vector3.RIGHT], [Vector3.DOWN, Vector3.FORWARD, Vector3.RIGHT],
		[Vector3.BACK, Vector3.UP, Vector3.LEFT], [Vector3.FORWARD, Vector3.UP, Vector3.RIGHT]]
	for f in faces:
		var n: Vector3 = f[0]
		var u: Vector3 = f[1]
		var w: Vector3 = f[2]
		var o := n * h
		var hu := u * h
		var hw := w * h
		var nn := (xf.basis * n).normalized()
		var a := vertex(xf * (o - hu - hw), nn, c)
		var b := vertex(xf * (o + hu - hw), nn, c)
		var d := vertex(xf * (o + hu + hw), nn, c)
		var e := vertex(xf * (o - hu + hw), nn, c)
		quad(a, b, d, e)


## Tube along a polyline with elliptical sections (half sizes a along `side`, b along the
## other axis). `side_ref` is projected onto each section plane to orient the ellipse.
func tube(path: PackedVector3Array, ra: PackedFloat32Array, rb: PackedFloat32Array, sides: int,
		side_ref: Vector3, caps: bool = true, col: Color = Color(-1, 0, 0)) -> void:
	var c := color if col.r < 0.0 else col
	var rows: Array = []
	var nrows: Array = []
	var crows: Array = []
	var n := path.size()
	for i in n:
		var t: Vector3
		if i == 0:
			t = path[1] - path[0]
		elif i == n - 1:
			t = path[n - 1] - path[n - 2]
		else:
			t = path[i + 1] - path[i - 1]
		t = t.normalized()
		var ax := (side_ref - t * side_ref.dot(t)).normalized()
		var ay := t.cross(ax).normalized()
		var ring := PackedVector3Array()
		var nring := PackedVector3Array()
		for k in sides:
			var ang := TAU * float(k) / float(sides)
			ring.append(path[i] + ax * (cos(ang) * ra[i]) + ay * (sin(ang) * rb[i]))
			nring.append((ax * (cos(ang) * rb[i]) + ay * (sin(ang) * ra[i])).normalized())
		rows.append(ring)
		nrows.append(nring)
		crows.append(c)
	grid(rows, true, crows, nrows)
	if caps:
		var r0: PackedVector3Array = rows[0]
		var r1: PackedVector3Array = rows[n - 1]
		fan(r0, path[0], (path[0] - path[1]).normalized(), c)
		fan(r1, path[n - 1], (path[n - 1] - path[n - 2]).normalized(), c)


## Ellipsoid (UV sphere).
func ellipsoid(center: Vector3, radii: Vector3, segs: int, rings: int, col: Color = Color(-1, 0, 0),
		basis: Basis = Basis.IDENTITY) -> void:
	var c := color if col.r < 0.0 else col
	var rows: Array = []
	var cols: Array = []
	for i in rings + 1:
		var phi := PI * float(i) / float(rings) - PI * 0.5
		var ring := PackedVector3Array()
		for k in segs:
			var th := TAU * float(k) / float(segs)
			var p := Vector3(cos(phi) * cos(th) * radii.x, sin(phi) * radii.y, cos(phi) * sin(th) * radii.z)
			ring.append(center + basis * p)
		rows.append(ring)
		cols.append(c)
	grid(rows, true, cols)


## Surface of revolution around `axis` through `origin`. profile: Vector2(along, radius).
func revolve(origin: Vector3, axis: Vector3, ref: Vector3, profile: PackedVector2Array, segs: int,
		col: Color = Color(-1, 0, 0)) -> void:
	var c := color if col.r < 0.0 else col
	var a := axis.normalized()
	var u := (ref - a * ref.dot(a)).normalized()
	var w := a.cross(u)
	var rows: Array = []
	var cols: Array = []
	for pr in profile:
		var ring := PackedVector3Array()
		for k in segs:
			var th := TAU * float(k) / float(segs)
			ring.append(origin + a * pr.x + (u * cos(th) + w * sin(th)) * pr.y)
		rows.append(ring)
		cols.append(c)
	grid(rows, true, cols, [], true)


func triangle_count() -> int:
	var t := 0
	for s in SURFACE_COUNT:
		t += _i[s].size() / 3
	return t


func surface_triangle_count(s: int) -> int:
	return _i[s].size() / 3


## Builds the ArrayMesh from the material slots in `slots` (default: all); slots without
## geometry are skipped. Returns the mesh and fills `surface_map` with material-slot ->
## mesh-surface index.
func commit(materials: Array, surface_map: Dictionary, slots: Array = []) -> ArrayMesh:
	var mesh := ArrayMesh.new()
	for s in SURFACE_COUNT:
		if (not slots.is_empty() and not slots.has(s)) or _i[s].is_empty():
			continue
		var bones := PackedInt32Array()
		var weights := PackedFloat32Array()
		var nv := _v[s].size()
		bones.resize(nv * 4)
		weights.resize(nv * 4)
		for k in nv:
			bones[k * 4] = _b[s][k]
			weights[k * 4] = 1.0
		var arr := []
		arr.resize(Mesh.ARRAY_MAX)
		arr[Mesh.ARRAY_VERTEX] = _v[s]
		arr[Mesh.ARRAY_NORMAL] = _n[s]
		arr[Mesh.ARRAY_COLOR] = _c[s]
		arr[Mesh.ARRAY_TEX_UV] = _uv[s]
		arr[Mesh.ARRAY_TEX_UV2] = _uv2[s]
		arr[Mesh.ARRAY_BONES] = bones
		arr[Mesh.ARRAY_WEIGHTS] = weights
		arr[Mesh.ARRAY_INDEX] = _i[s]
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
		var si := mesh.get_surface_count() - 1
		mesh.surface_set_material(si, materials[s])
		surface_map[s] = si
	return mesh
