class_name LifeMeshBuilder
extends WorldMeshBuilder
## WorldMeshBuilder plus a per-vertex "mark" (UV2) read by the Life shaders, a few extra
## primitives (ellipsoids, tubes, flat discs) and a 5x7 pixel font for stone / sand text.
##
## mark.x (life_props.gdshader): 0 plain, 1 lamp (glows at dusk / night), 2 always glowing,
##   3 gold (metallic glint), 4 water (pool / fall shimmer).
## mark.y: shader specific weight (creature flex, flag position, figure part ...).

var uv2s := PackedVector2Array()
var mark := Vector2.ZERO


func tri(a: Vector3, b: Vector3, c: Vector3, col: Color, uva := Vector2.ZERO, uvb := Vector2.ZERO, uvc := Vector2.ZERO) -> void:
	var n0 := verts.size()
	super.tri(a, b, c, col, uva, uvb, uvc)
	if verts.size() > n0:
		uv2s.append_array([mark, mark, mark])


## Triangle with an explicit mark per vertex (used for flexing creature parts).
func tri_m(a: Vector3, b: Vector3, c: Vector3, col: Color, ma: Vector2, mb: Vector2, mc: Vector2) -> void:
	var n0 := verts.size()
	super.tri(a, b, c, col)
	if verts.size() > n0:
		uv2s.append_array([ma, mb, mc])


## Ellipsoid (radii r) centred at the origin of `xf`, `seg` around, `rings` from pole to pole.
## Smooth shaded (analytic normals). `mark_fn` (optional Callable(local: Vector3) -> Vector2)
## assigns a mark per vertex; `col_fn` (optional Callable(local: Vector3) -> Color) a colour.
func ellipsoid(xf: Transform3D, r: Vector3, seg: int, rings: int, col: Color, mark_fn := Callable(), col_fn := Callable()) -> void:
	var rows: Array = []
	for j in rings + 1:
		var phi := PI * float(j) / rings - PI * 0.5
		var row := PackedVector3Array()
		for i in seg + 1:
			var th := TAU * float(i) / seg
			row.append(Vector3(cos(th) * cos(phi) * r.x, sin(phi) * r.y, sin(th) * cos(phi) * r.z))
		rows.append(row)
	var inv := Vector3(1.0 / (r.x * r.x), 1.0 / (r.y * r.y), 1.0 / (r.z * r.z))
	surface(xf, rows, col, func(v: Vector3) -> Vector3: return v * inv, mark_fn, col_fn)


## Smooth surface from a grid of local points rows[j][i] (all rows the same length).
## `normal_fn(local) -> Vector3` gives the outward normal direction (analytic); without it
## normals are averaged from the faces and turned to point away from the grid's centroid
## (use `out_fn(local) -> Vector3`, an outward hint, for shapes where that fails).
## UV = (i / (n-1), j / (rows-1)) unless `uv_fn(local) -> Vector2` is given.
func surface(xf: Transform3D, rows: Array, col: Color, normal_fn := Callable(), mark_fn := Callable(),
		col_fn := Callable(), out_fn := Callable(), uv_fn := Callable()) -> void:
	var nr := rows.size()
	var nc: int = (rows[0] as PackedVector3Array).size()
	var nb := xf.basis.inverse().transposed()
	var nrm: Array = []
	if normal_fn.is_valid():
		for j in nr:
			var row := PackedVector3Array()
			for i in nc:
				row.append(normal_fn.call(rows[j][i]))
			nrm.append(row)
	else:
		var cen := Vector3.ZERO
		for j in nr:
			for i in nc:
				cen += rows[j][i]
		cen /= float(nr * nc)
		for j in nr:
			var row := PackedVector3Array()
			for i in nc:
				var p: Vector3 = rows[j][i]
				var du: Vector3 = rows[j][mini(i + 1, nc - 1)] - rows[j][maxi(i - 1, 0)]
				var dv: Vector3 = rows[mini(j + 1, nr - 1)][i] - rows[maxi(j - 1, 0)][i]
				var n := du.cross(dv)
				if n.length_squared() < 1e-10:
					n = p - cen
				var hint: Vector3 = out_fn.call(p) if out_fn.is_valid() else p - cen
				if n.dot(hint) < 0.0:
					n = -n
				row.append(n)
			nrm.append(row)
	for j in nr - 1:
		for i in nc - 1:
			var q := [[j, i], [j, i + 1], [j + 1, i + 1], [j + 1, i]]
			var P: Array[Vector3] = []
			var N: Array[Vector3] = []
			var C: Array[Color] = []
			var M: Array[Vector2] = []
			var U: Array[Vector2] = []
			for k in 4:
				var lp: Vector3 = rows[q[k][0]][q[k][1]]
				P.append(xf * lp)
				var nn := (nb * (nrm[q[k][0]][q[k][1]] as Vector3)).normalized()
				N.append(nn if nn.length_squared() > 0.5 else Vector3.UP)
				C.append(col_fn.call(lp) if col_fn.is_valid() else col)
				M.append(mark_fn.call(lp) if mark_fn.is_valid() else mark)
				U.append(uv_fn.call(lp) if uv_fn.is_valid() else Vector2(float(q[k][1]) / (nc - 1), float(q[k][0]) / (nr - 1)))
			tri_s(P[0], P[1], P[2], N[0], N[1], N[2], C[0], C[1], C[2], M[0], M[1], M[2], U[0], U[1], U[2])
			tri_s(P[0], P[2], P[3], N[0], N[2], N[3], C[0], C[2], C[3], M[0], M[2], M[3], U[0], U[2], U[3])


## One smooth-shaded triangle; the winding is fixed up to face along the given normals.
func tri_s(a: Vector3, b: Vector3, c: Vector3, na: Vector3, nb: Vector3, nc: Vector3, ca: Color, cb: Color, cc: Color,
		ma := Vector2.ZERO, mb := Vector2.ZERO, mc := Vector2.ZERO, ua := Vector2.ZERO, ub := Vector2.ZERO, uc := Vector2.ZERO) -> void:
	var g := (c - a).cross(b - a)
	if g.length_squared() < 1e-14:
		return
	if g.dot(na + nb + nc) < 0.0:
		verts.append_array([a, c, b])
		norms.append_array([na, nc, nb])
		cols.append_array([ca, cc, cb])
		uv2s.append_array([ma, mc, mb])
		uvs.append_array([ua, uc, ub])
	else:
		verts.append_array([a, b, c])
		norms.append_array([na, nb, nc])
		cols.append_array([ca, cb, cc])
		uv2s.append_array([ma, mb, mc])
		uvs.append_array([ua, ub, uc])


## Thin double-sided smooth sheet (sails, flags, leaves): the grid rendered from both sides.
func sheet(xf: Transform3D, rows: Array, col: Color, col_fn := Callable(), uv_fn := Callable(), back_col := Color(-1, 0, 0)) -> void:
	var nr := rows.size()
	var nc: int = (rows[0] as PackedVector3Array).size()
	var nb := xf.basis.inverse().transposed()
	for j in nr - 1:
		for i in nc - 1:
			var q := [[j, i], [j, i + 1], [j + 1, i + 1], [j + 1, i]]
			var P: Array[Vector3] = []
			var N: Array[Vector3] = []
			var C: Array[Color] = []
			var U: Array[Vector2] = []
			for k in 4:
				var jj: int = q[k][0]
				var ii: int = q[k][1]
				var lp: Vector3 = rows[jj][ii]
				var du: Vector3 = rows[jj][mini(ii + 1, nc - 1)] - rows[jj][maxi(ii - 1, 0)]
				var dv: Vector3 = rows[mini(jj + 1, nr - 1)][ii] - rows[maxi(jj - 1, 0)][ii]
				P.append(xf * lp)
				var cr := du.cross(dv)
				if cr.length_squared() < 1e-12:
					cr = (rows[mini(jj + 1, nr - 1)][mini(ii + 1, nc - 1)] - rows[maxi(jj - 1, 0)][maxi(ii - 1, 0)]).cross(dv + du + Vector3(0, 1e-3, 0))
					if cr.length_squared() < 1e-12:
						cr = Vector3.UP
				N.append((nb * cr).normalized())
				C.append(col_fn.call(lp) if col_fn.is_valid() else col)
				U.append(uv_fn.call(lp) if uv_fn.is_valid() else Vector2(float(ii) / (nc - 1), float(jj) / (nr - 1)))
			for side in 2:
				var sg := 1.0 if side == 0 else -1.0
				var cc := C
				if side == 1 and back_col.r >= 0.0:
					cc = [back_col, back_col, back_col, back_col]
				_tri_raw(P[0], P[1], P[2], N[0] * sg, N[1] * sg, N[2] * sg, cc[0], cc[1], cc[2], U[0], U[1], U[2], side == 1)
				_tri_raw(P[0], P[2], P[3], N[0] * sg, N[2] * sg, N[3] * sg, cc[0], cc[2], cc[3], U[0], U[2], U[3], side == 1)


func _tri_raw(a: Vector3, b: Vector3, c: Vector3, na: Vector3, nb: Vector3, nc: Vector3, ca: Color, cb: Color, cc: Color,
		ua: Vector2, ub: Vector2, uc: Vector2, flip: bool) -> void:
	var g := (c - a).cross(b - a)
	if g.length_squared() < 1e-14:
		return
	var face_n := na + nb + nc
	var want_flip := g.dot(face_n) < 0.0
	if want_flip:
		verts.append_array([a, c, b])
		norms.append_array([na, nc, nb])
		cols.append_array([ca, cc, cb])
		uvs.append_array([ua, uc, ub])
	else:
		verts.append_array([a, b, c])
		norms.append_array([na, nb, nc])
		cols.append_array([ca, cb, cc])
		uvs.append_array([ua, ub, uc])
	uv2s.append_array([mark, mark, mark])


## Tapered tube through a list of centre points (radius per point), open ends, smooth.
## `col_fn(k, i) -> Color` colours ring k, side i (i = 0 points along the frame's "up" side).
func tube(pts: PackedVector3Array, radii: PackedFloat32Array, sides: int, col: Color, marks := PackedVector2Array(), col_fn := Callable(), flat := Vector2.ONE) -> void:
	var rings: Array[PackedVector3Array] = []
	var rnorm: Array[PackedVector3Array] = []
	var n := pts.size()
	var up_prev := Vector3.UP
	for k in n:
		var t := (pts[mini(k + 1, n - 1)] - pts[maxi(k - 1, 0)]).normalized()
		var up := up_prev if absf(t.dot(up_prev)) < 0.95 else Vector3.RIGHT
		var s := t.cross(up).normalized()
		var u := s.cross(t).normalized()
		up_prev = u
		var ring := PackedVector3Array()
		var rn := PackedVector3Array()
		for i in sides:
			var a := TAU * float(i) / sides
			var ca := cos(a) * flat.x
			var sa := sin(a) * flat.y
			ring.append(pts[k] + (s * ca + u * sa) * radii[k])
			rn.append((s * cos(a) / flat.x + u * sin(a) / flat.y).normalized())
		rings.append(ring)
		rnorm.append(rn)
	for k in n - 1:
		var ma := marks[k] if marks.size() == n else mark
		var mb := marks[k + 1] if marks.size() == n else mark
		for i in sides:
			var i1 := (i + 1) % sides
			var c00 := col
			var c01 := col
			var c10 := col
			var c11 := col
			if col_fn.is_valid():
				c00 = col_fn.call(k, i)
				c01 = col_fn.call(k, i1)
				c10 = col_fn.call(k + 1, i)
				c11 = col_fn.call(k + 1, i1)
			var u0 := float(k) / (n - 1)
			var u1 := float(k + 1) / (n - 1)
			tri_s(rings[k][i], rings[k][i1], rings[k + 1][i1], rnorm[k][i], rnorm[k][i1], rnorm[k + 1][i1], c00, c01, c11,
				ma, ma, mb, Vector2(float(i) / sides, u0), Vector2(float(i + 1) / sides, u0), Vector2(float(i + 1) / sides, u1))
			tri_s(rings[k][i], rings[k + 1][i1], rings[k + 1][i], rnorm[k][i], rnorm[k + 1][i1], rnorm[k + 1][i], c00, c11, c10,
				ma, mb, mb, Vector2(float(i) / sides, u0), Vector2(float(i + 1) / sides, u1), Vector2(float(i) / sides, u1))


## Flat disc facing up at the origin of `xf`.
func disc(xf: Transform3D, r: float, sides: int, col: Color) -> void:
	var c := xf * Vector3.ZERO
	for i in sides:
		var a0 := TAU * i / sides
		var a1 := TAU * (i + 1) / sides
		tri(c, xf * Vector3(cos(a1) * r, 0, sin(a1) * r), xf * Vector3(cos(a0) * r, 0, sin(a0) * r), col)


## Same as WorldMeshBuilder.to_mesh plus the UV2 marks.
func to_mesh(mat: Material) -> ArrayMesh:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_TEX_UV2] = uv2s
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	if mat:
		mesh.surface_set_material(0, mat)
	return mesh


func triangle_count() -> int:
	return verts.size() / 3


# ------------------------------------------------------------- pixel font ---

## 5x7 glyphs (rows top to bottom, '#' = filled).
const GLYPHS := {
	"A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
	"D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
	"E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
	"H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
	"I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
	"L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
	"O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
	"P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
	"S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
	"T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
	"M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
	"R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
	"U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
	"!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
	" ": [".....", ".....", ".....", ".....", ".....", ".....", "....."],
}


## Calls `cell_fn(col, row)` for every filled pixel of `text`; columns run left to right
## over the whole string (6 columns per glyph), row 0 = top. Returns the total width in pixels.
static func pixel_text(text: String, cell_fn: Callable) -> int:
	var x := 0
	for ch in text:
		var g: Array = GLYPHS.get(ch, GLYPHS[" "])
		for row in 7:
			var line: String = g[row]
			for col in 5:
				if line[col] == "#":
					cell_fn.call(x + col, row)
		x += 6
	return x - 1
