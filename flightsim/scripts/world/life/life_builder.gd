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
## `mark_fn` (optional Callable(local: Vector3) -> Vector2) assigns a mark per vertex.
func ellipsoid(xf: Transform3D, r: Vector3, seg: int, rings: int, col: Color, mark_fn := Callable()) -> void:
	var pts: Array[PackedVector3Array] = []
	for j in rings + 1:
		var phi := PI * float(j) / rings - PI * 0.5
		var row := PackedVector3Array()
		for i in seg:
			var th := TAU * float(i) / seg
			row.append(Vector3(cos(th) * cos(phi) * r.x, sin(phi) * r.y, sin(th) * cos(phi) * r.z))
		pts.append(row)
	for j in rings:
		for i in seg:
			var i1 := (i + 1) % seg
			var a := pts[j][i]
			var b := pts[j][i1]
			var c := pts[j + 1][i1]
			var d := pts[j + 1][i]
			if mark_fn.is_valid():
				var ma: Vector2 = mark_fn.call(a)
				var mb: Vector2 = mark_fn.call(b)
				var mc: Vector2 = mark_fn.call(c)
				var md: Vector2 = mark_fn.call(d)
				tri_m(xf * a, xf * b, xf * c, col, ma, mb, mc)
				tri_m(xf * a, xf * c, xf * d, col, ma, mc, md)
			else:
				quad(xf * a, xf * b, xf * c, xf * d, col)


## Tapered tube through a list of centre points (radius per point), open ends.
func tube(pts: PackedVector3Array, radii: PackedFloat32Array, sides: int, col: Color, marks := PackedVector2Array(), col_fn := Callable()) -> void:
	var rings: Array[PackedVector3Array] = []
	var n := pts.size()
	for k in n:
		var t := (pts[mini(k + 1, n - 1)] - pts[maxi(k - 1, 0)]).normalized()
		var up := Vector3.UP if absf(t.dot(Vector3.UP)) < 0.95 else Vector3.RIGHT
		var s := t.cross(up).normalized()
		var u := s.cross(t).normalized()
		var ring := PackedVector3Array()
		for i in sides:
			var a := TAU * float(i) / sides
			ring.append(pts[k] + (s * cos(a) + u * sin(a)) * radii[k])
		rings.append(ring)
	for k in n - 1:
		var ma := marks[k] if marks.size() == n else mark
		var mb := marks[k + 1] if marks.size() == n else mark
		for i in sides:
			var i1 := (i + 1) % sides
			var c := col
			if col_fn.is_valid():
				c = col_fn.call(k, i)
			# Same winding as WorldMeshBuilder.cylinder (outward normals).
			tri_m(rings[k][i], rings[k][i1], rings[k + 1][i1], c, ma, ma, mb)
			tri_m(rings[k][i], rings[k + 1][i1], rings[k + 1][i], c, ma, mb, mb)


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
