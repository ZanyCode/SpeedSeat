class_name WorldMeshBuilder
extends RefCounted
## Tiny procedural geometry helper: appends flat-shaded, vertex-coloured primitives
## (boxes, gabled roofs, cylinders, cones, quads, triangles) into one vertex list so a
## whole group of static props becomes a single ArrayMesh / draw call.
## Vertex colour alpha is passed through to the shader (props shader: 1 = rough, 0 = glossy).
## Winding: Godot treats clockwise triangles (seen from the front) as front faces.

var verts := PackedVector3Array()
var norms := PackedVector3Array()
var cols := PackedColorArray()
var uvs := PackedVector2Array()


## Adds one triangle; the normal is derived from the winding (clockwise = front).
func tri(a: Vector3, b: Vector3, c: Vector3, col: Color, uva := Vector2.ZERO, uvb := Vector2.ZERO, uvc := Vector2.ZERO) -> void:
	var n := (c - a).cross(b - a)
	if n.length_squared() < 1e-12:
		return
	n = n.normalized()
	verts.append_array([a, b, c])
	norms.append_array([n, n, n])
	cols.append_array([col, col, col])
	uvs.append_array([uva, uvb, uvc])


## Quad a-b-c-d in clockwise order seen from the front.
func quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, col: Color) -> void:
	tri(a, b, c, col, Vector2(0, 0), Vector2(1, 0), Vector2(1, 1))
	tri(a, c, d, col, Vector2(0, 0), Vector2(1, 1), Vector2(0, 1))


## Axis-aligned box in the local frame `xf` (size = full extents, origin at bottom centre).
func box(xf: Transform3D, size: Vector3, col: Color, bottom := false) -> void:
	var h := size * 0.5
	var p := [
		Vector3(-h.x, 0, -h.z), Vector3(h.x, 0, -h.z), Vector3(h.x, 0, h.z), Vector3(-h.x, 0, h.z),
		Vector3(-h.x, size.y, -h.z), Vector3(h.x, size.y, -h.z), Vector3(h.x, size.y, h.z), Vector3(-h.x, size.y, h.z),
	]
	var q: Array[Vector3] = []
	for v in p:
		q.append(xf * v)
	quad(q[4], q[5], q[6], q[7], col)          # top
	quad(q[7], q[6], q[2], q[3], col)          # +z (south)
	quad(q[5], q[4], q[0], q[1], col)          # -z (north)
	quad(q[6], q[5], q[1], q[2], col)          # +x (east)
	quad(q[4], q[7], q[3], q[0], col)          # -x (west)
	if bottom:
		quad(q[3], q[2], q[1], q[0], col)


## Gabled roof over a w (x) by d (z) footprint, ridge along x, eave at y = 0 of `xf`.
func gable_roof(xf: Transform3D, w: float, d: float, rise: float, overhang: float, col: Color, gable_col: Color) -> void:
	var hx := w * 0.5 + overhang
	var hz := d * 0.5 + overhang
	var a := xf * Vector3(-hx, 0, -hz)
	var b := xf * Vector3(hx, 0, -hz)
	var c := xf * Vector3(hx, 0, hz)
	var e := xf * Vector3(-hx, 0, hz)
	var r0 := xf * Vector3(-hx, rise, 0)
	var r1 := xf * Vector3(hx, rise, 0)
	quad(r0, r1, c, e, col)     # south slope
	quad(r1, r0, a, b, col)     # north slope
	var g0 := xf * Vector3(-w * 0.5, 0, -d * 0.5)
	var g1 := xf * Vector3(-w * 0.5, 0, d * 0.5)
	var g2 := xf * Vector3(w * 0.5, 0, -d * 0.5)
	var g3 := xf * Vector3(w * 0.5, 0, d * 0.5)
	var gr0 := xf * Vector3(-w * 0.5, rise * (1.0 - overhang / hz), 0)
	var gr1 := xf * Vector3(w * 0.5, rise * (1.0 - overhang / hz), 0)
	tri(g1, g0, gr0, gable_col)
	tri(g2, g3, gr1, gable_col)
	# Undersides of the overhang so the roof is not see-through from below.
	quad(e, c, r1, r0, col.darkened(0.4))
	quad(b, a, r0, r1, col.darkened(0.4))


## Cylinder / frustum along local +y from y0 to y1.
func cylinder(xf: Transform3D, r0: float, r1: float, y0: float, y1: float, sides: int, col: Color, caps := true) -> void:
	for i in sides:
		var a0 := TAU * i / sides
		var a1 := TAU * (i + 1) / sides
		var p00 := xf * Vector3(cos(a0) * r0, y0, sin(a0) * r0)
		var p10 := xf * Vector3(cos(a1) * r0, y0, sin(a1) * r0)
		var p01 := xf * Vector3(cos(a0) * r1, y1, sin(a0) * r1)
		var p11 := xf * Vector3(cos(a1) * r1, y1, sin(a1) * r1)
		quad(p00, p10, p11, p01, col)
		if caps:
			tri(xf * Vector3(0, y1, 0), p01, p11, col)


## Cone from base radius r at y0 to an apex at y1.
func cone(xf: Transform3D, r: float, y0: float, y1: float, sides: int, col: Color) -> void:
	var apex := xf * Vector3(0, y1, 0)
	for i in sides:
		var a0 := TAU * i / sides
		var a1 := TAU * (i + 1) / sides
		tri(xf * Vector3(cos(a0) * r, y0, sin(a0) * r), xf * Vector3(cos(a1) * r, y0, sin(a1) * r), apex, col)


## Double-sided flat triangle (sails, signs).
func tri2(a: Vector3, b: Vector3, c: Vector3, col: Color) -> void:
	tri(a, b, c, col)
	tri(a, c, b, col)


func is_empty() -> bool:
	return verts.is_empty()


func to_mesh(mat: Material) -> ArrayMesh:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, mat)
	return mesh


## Shared lit material for vertex-coloured props.
static var _props_material: ShaderMaterial


static func props_material() -> ShaderMaterial:
	if _props_material == null:
		_props_material = ShaderMaterial.new()
		_props_material.shader = load("res://shaders/world_props.gdshader")
		_props_material.set_shader_parameter("detail_tex", WorldNoiseTextures.detail_texture())
	return _props_material
