class_name LifeModels
extends RefCounted
## Procedural models of the Life module, built into a LifeMeshBuilder in the frame `xf`.
## Local convention: forward = -Z, right = +X, up = +Y, origin on the ground / waterline.
## Vertex colours are sRGB, alpha = roughness (see life_props.gdshader).

const WHITE := Color(0.96, 0.96, 0.94, 0.5)
const WOOD := Color(0.55, 0.40, 0.27, 0.9)
const DARK_WOOD := Color(0.33, 0.23, 0.15, 0.9)
const SAIL := Color(0.98, 0.97, 0.92, 0.85)
const ROPE := Color(0.80, 0.72, 0.55, 0.9)
const BLACK := Color(0.07, 0.07, 0.08, 0.6)
const GLASS := Color(0.18, 0.28, 0.34, 0.08)
const THATCH := Color(0.80, 0.66, 0.38, 1.0)


static func _m(b: LifeMeshBuilder, kind: float, w := 0.0) -> void:
	b.mark = Vector2(kind, w)


# ---------------------------------------------------------------- people ---

## Figure for the people MultiMesh (marks: x = colour slot, y = arm id).
static func person(b: LifeMeshBuilder) -> void:
	var I := Transform3D.IDENTITY
	_m(b, 0)  # skin legs
	b.box(I.translated(Vector3(-0.1, 0.0, 0.0)), Vector3(0.15, 0.55, 0.17), Color.WHITE)
	b.box(I.translated(Vector3(0.1, 0.0, 0.0)), Vector3(0.15, 0.55, 0.17), Color.WHITE)
	_m(b, 2)  # shorts
	b.box(I.translated(Vector3(0.0, 0.52, 0.0)), Vector3(0.40, 0.36, 0.22), Color.WHITE)
	_m(b, 1)  # top
	b.box(I.translated(Vector3(0.0, 0.86, 0.0)), Vector3(0.44, 0.60, 0.24), Color.WHITE)
	_m(b, 0)
	b.box(I.translated(Vector3(0.0, 1.44, 0.0)), Vector3(0.10, 0.10, 0.10), Color.WHITE)
	b.ellipsoid(I.translated(Vector3(0.0, 1.63, 0.0)), Vector3(0.12, 0.14, 0.13), 6, 4, Color.WHITE)
	_m(b, 3)  # hair cap
	b.ellipsoid(I.translated(Vector3(0.0, 1.69, 0.025)), Vector3(0.125, 0.10, 0.125), 6, 3, Color.WHITE)
	# Arms hang from the shoulders (pivot y 1.43) - shirt sleeve + skin.
	for side: int in [1, 2]:
		var sx := 0.29 if side == 1 else -0.29
		_m(b, 1, side)
		b.box(I.translated(Vector3(sx, 1.18, 0.0)), Vector3(0.13, 0.28, 0.14), Color.WHITE)
		_m(b, 0, side)
		b.box(I.translated(Vector3(sx, 0.78, 0.0)), Vector3(0.10, 0.42, 0.11), Color.WHITE)
	_m(b, 0)


# ---------------------------------------------------------------- animals ---

## Gull / frigatebird, wings along X (UV2.y = span fraction).
static func bird(b: LifeMeshBuilder) -> void:
	var body := Color(0.97, 0.97, 0.97, 0.8)
	var wing := Color(0.72, 0.75, 0.80, 0.8)
	var tip := Color(0.12, 0.12, 0.13, 0.8)
	_m(b, 0, 0.0)
	b.ellipsoid(Transform3D.IDENTITY, Vector3(0.11, 0.10, 0.38), 5, 3, body)
	b.tri2(Vector3(0, 0.02, 0.3), Vector3(-0.12, 0, 0.55), Vector3(0.12, 0, 0.55), body)  # tail
	b.tri2(Vector3(0, 0.0, -0.38), Vector3(-0.03, -0.02, -0.5), Vector3(0.03, -0.02, -0.5), Color(1.0, 0.75, 0.15, 0.8))
	for s: float in [-1.0, 1.0]:
		var root_f := Vector3(0.06 * s, 0.03, -0.12)
		var root_b := Vector3(0.06 * s, 0.03, 0.14)
		var mid_f := Vector3(0.45 * s, 0.07, -0.10)
		var mid_b := Vector3(0.45 * s, 0.07, 0.12)
		var tip_p := Vector3(0.82 * s, 0.03, 0.10)
		b.tri_m(root_f, mid_f, mid_b, wing, Vector2(0, 0.07), Vector2(0, 0.55), Vector2(0, 0.55))
		b.tri_m(root_f, mid_b, root_b, wing, Vector2(0, 0.07), Vector2(0, 0.55), Vector2(0, 0.07))
		b.tri_m(mid_f, tip_p, mid_b, tip, Vector2(0, 0.55), Vector2(0, 1.0), Vector2(0, 0.55))


static func dolphin(b: LifeMeshBuilder) -> void:
	var grey := Color(0.42, 0.48, 0.55, 0.25)
	var belly := Color(0.80, 0.82, 0.85, 0.3)
	b.ellipsoid(Transform3D.IDENTITY, Vector3(0.32, 0.34, 1.25), 8, 5, grey,
		func(v: Vector3) -> Vector2: return Vector2(0, clampf((v.z - 0.2) / 1.0, 0.0, 1.0)))
	b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(0, -0.08, -0.1)), Vector3(0.26, 0.24, 1.0), 6, 4, belly,
		func(v: Vector3) -> Vector2: return Vector2(0, clampf((v.z + 0.1 - 0.2) / 1.0, 0.0, 1.0)))
	b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(0, -0.05, -1.35)), Vector3(0.07, 0.07, 0.22), 5, 3, grey)  # beak
	_m(b, 0, 0.1)
	b.tri2(Vector3(0, 0.3, -0.1), Vector3(0, 0.72, 0.25), Vector3(0, 0.25, 0.45), grey)  # dorsal fin
	_m(b, 0, 1.0)
	b.tri2(Vector3(0, 0, 1.1), Vector3(-0.5, 0.0, 1.5), Vector3(0, 0.0, 1.35), grey)
	b.tri2(Vector3(0, 0, 1.1), Vector3(0.5, 0.0, 1.5), Vector3(0, 0.0, 1.35), grey)
	_m(b, 0, 0.0)
	b.tri2(Vector3(0.25, -0.15, -0.5), Vector3(0.6, -0.35, -0.2), Vector3(0.25, -0.15, -0.2), grey)
	b.tri2(Vector3(-0.25, -0.15, -0.5), Vector3(-0.6, -0.35, -0.2), Vector3(-0.25, -0.15, -0.2), grey)


## Humpback whale, ~14 m, tail flukes at +Z (UV2.y = tail weight).
static func whale(b: LifeMeshBuilder) -> void:
	var dark := Color(0.16, 0.19, 0.24, 0.3)
	var light := Color(0.75, 0.77, 0.80, 0.4)
	var wfn := func(v: Vector3) -> Vector2: return Vector2(0, clampf((v.z - 1.0) / 6.0, 0.0, 1.0))
	b.ellipsoid(Transform3D.IDENTITY, Vector3(1.9, 1.7, 7.0), 10, 6, dark, wfn)
	b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(0, -0.5, -1.0)), Vector3(1.5, 1.2, 5.5), 8, 4, light, wfn)
	_m(b, 0, 0.4)
	b.tri2(Vector3(0, 1.5, 2.2), Vector3(0, 2.2, 3.0), Vector3(0, 1.4, 3.4), dark)  # small dorsal
	_m(b, 0, 1.0)
	b.tri2(Vector3(0, 0, 6.5), Vector3(-2.6, 0.2, 8.2), Vector3(0, 0.1, 7.6), dark)
	b.tri2(Vector3(0, 0, 6.5), Vector3(2.6, 0.2, 8.2), Vector3(0, 0.1, 7.6), dark)
	_m(b, 0, 0.0)
	# Long white pectoral fins.
	b.tri2(Vector3(1.5, -0.6, -2.5), Vector3(5.0, -1.6, 0.0), Vector3(1.5, -0.6, -1.2), light)
	b.tri2(Vector3(-1.5, -0.6, -2.5), Vector3(-5.0, -1.6, 0.0), Vector3(-1.5, -0.6, -1.2), light)


## Giant sea turtle "Big Shelly", ~20 m. Flippers: UV2.x 1 front / 2 rear, UV2.y weight.
static func turtle(b: LifeMeshBuilder) -> void:
	var shell := Color(0.42, 0.40, 0.20, 0.35)
	var plate := Color(0.72, 0.58, 0.30, 0.35)
	var skin := Color(0.55, 0.68, 0.50, 0.5)
	b.ellipsoid(Transform3D.IDENTITY, Vector3(6.0, 1.9, 8.0), 12, 6, shell)
	# Scute plates as slightly raised lighter patches.
	var plates := [Vector3(0, 1.55, -3.2), Vector3(0, 1.85, 0.0), Vector3(0, 1.5, 3.2),
		Vector3(-3.2, 1.25, -1.6), Vector3(3.2, 1.25, -1.6), Vector3(-3.2, 1.2, 1.8), Vector3(3.2, 1.2, 1.8)]
	for p: Vector3 in plates:
		b.ellipsoid(Transform3D.IDENTITY.translated(p), Vector3(1.6, 0.35, 1.5), 6, 3, plate)
	b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(0, 0.1, -9.0)), Vector3(1.5, 1.2, 2.2), 8, 4, skin)  # head
	b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(0.75, 0.6, -10.2)), Vector3(0.25, 0.25, 0.25), 5, 3, BLACK)
	b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(-0.75, 0.6, -10.2)), Vector3(0.25, 0.25, 0.25), 5, 3, BLACK)
	for s: float in [-1.0, 1.0]:
		var front := Transform3D(Basis(Vector3.UP, -0.5 * s), Vector3(5.5 * s, 0.0, -4.5))
		b.ellipsoid(front.translated_local(Vector3(2.6 * s, 0, 0)), Vector3(3.6, 0.35, 1.3), 8, 3, skin,
			func(v: Vector3) -> Vector2: return Vector2(1, clampf(absf(v.x + 2.6 * s) / 5.5, 0.0, 1.0) * 0.9 + 0.1))
		var rear := Transform3D(Basis(Vector3.UP, 0.6 * s), Vector3(4.5 * s, 0.0, 6.0))
		b.ellipsoid(rear.translated_local(Vector3(1.3 * s, 0, 0)), Vector3(2.0, 0.3, 1.0), 6, 3, skin,
			func(v: Vector3) -> Vector2: return Vector2(2, clampf(absf(v.x + 1.3 * s) / 3.0, 0.0, 1.0) * 0.8 + 0.1))
	_m(b, 0, 0)


## Kraken tentacle (along +Y, curling at the tip); UV2.y = height fraction.
static func tentacle(b: LifeMeshBuilder, height: float) -> void:
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	var marks := PackedVector2Array()
	var n := 14
	for k in n:
		var t := float(k) / (n - 1)
		var curl := smoothstep(0.55, 1.0, t)
		var ang := curl * 4.2
		var x := sin(t * 2.0) * 0.07 * height + (1.0 - cos(ang)) * height * 0.12
		var y := t * height - sin(ang) * curl * height * 0.07
		pts.append(Vector3(x, y - 0.08 * height, 0.0))
		radii.append(lerpf(height * 0.085, height * 0.012, pow(t, 0.8)))
		marks.append(Vector2(0, t))
	var skin := Color(0.55, 0.16, 0.30, 0.25)
	var sucker := Color(0.95, 0.72, 0.70, 0.35)
	b.tube(pts, radii, 8, skin, marks, func(_k: int, i: int) -> Color: return sucker if i == 6 or i == 7 else skin)


# --------------------------------------------------------------- vessels ---

## Simple hull, bow at -Z. Double-sided triangles (cheap and winding-proof).
static func hull(b: LifeMeshBuilder, xf: Transform3D, length: float, beam: float, depth: float, col: Color, deck: Color) -> void:
	var hl := length * 0.5
	var hb := beam * 0.5
	var bow := xf * Vector3(0, depth * 0.75, -hl)
	var keel_bow := xf * Vector3(0, -depth * 0.4, -hl * 0.8)
	var ml := xf * Vector3(-hb, depth * 0.6, -hl * 0.15)
	var mr := xf * Vector3(hb, depth * 0.6, -hl * 0.15)
	var sl := xf * Vector3(-hb * 0.85, depth * 0.6, hl)
	var sr := xf * Vector3(hb * 0.85, depth * 0.6, hl)
	var km := xf * Vector3(0, -depth * 0.5, 0)
	var ks := xf * Vector3(0, -depth * 0.3, hl * 0.95)
	var bl := xf * Vector3(-hb * 0.7, -depth * 0.2, hl * 0.95)
	var br := xf * Vector3(hb * 0.7, -depth * 0.2, hl * 0.95)
	b.tri2(bow, mr, ml, deck)
	b.tri2(ml, mr, sr, deck)
	b.tri2(ml, sr, sl, deck)
	for side in [[ml, sl, bl], [mr, sr, br]]:
		var m: Vector3 = side[0]
		var s: Vector3 = side[1]
		var lo: Vector3 = side[2]
		b.tri2(bow, m, keel_bow, col)
		b.tri2(m, km, keel_bow, col)
		b.tri2(m, s, lo, col)
		b.tri2(m, lo, km, col)
		b.tri2(lo, km, ks, col)
	b.tri2(sl, sr, br, col)
	b.tri2(sl, br, bl, col)


static func sailboat(b: LifeMeshBuilder, hull_col: Color, sail_stripe: Color) -> void:
	var I := Transform3D.IDENTITY
	hull(b, I, 10.0, 3.2, 1.3, hull_col, Color(0.80, 0.68, 0.50, 0.7))
	b.box(I.translated(Vector3(0, 0.75, 0.8)), Vector3(1.9, 0.6, 2.8), WHITE)
	b.cylinder(I.translated(Vector3(0, 0.7, -0.8)), 0.09, 0.06, 0.0, 13.0, 5, Color(0.85, 0.85, 0.85, 0.4), false)
	b.box(I.translated(Vector3(0, 1.9, 1.2)), Vector3(0.12, 0.12, 4.2), Color(0.85, 0.85, 0.85, 0.4))  # boom
	b.tri2(Vector3(0, 1.95, -0.8), Vector3(0, 13.5, -0.8), Vector3(0.3, 2.0, 3.3), SAIL)
	b.tri2(Vector3(0.05, 2.6, -0.6), Vector3(0.05, 5.5, -0.75), Vector3(0.25, 2.6, 2.6), sail_stripe)
	b.tri2(Vector3(0, 11.5, -0.8), Vector3(0, 1.5, -4.8), Vector3(0.6, 1.8, -1.0), SAIL)
	# Two crew in the cockpit.
	b.box(I.translated(Vector3(-0.5, 0.75, 2.6)), Vector3(0.4, 0.8, 0.35), Color(0.95, 0.3, 0.2, 0.8))
	b.ellipsoid(I.translated(Vector3(-0.5, 1.7, 2.6)), Vector3(0.13, 0.14, 0.13), 5, 3, Color(0.8, 0.6, 0.45, 0.8))
	b.box(I.translated(Vector3(0.5, 0.75, 3.1)), Vector3(0.4, 0.8, 0.35), Color(0.2, 0.5, 0.9, 0.8))
	b.ellipsoid(I.translated(Vector3(0.5, 1.7, 3.1)), Vector3(0.13, 0.14, 0.13), 5, 3, Color(0.6, 0.42, 0.3, 0.8))


static func catamaran(b: LifeMeshBuilder) -> void:
	var I := Transform3D.IDENTITY
	var white := Color(0.97, 0.97, 0.96, 0.3)
	hull(b, I.translated(Vector3(-2.7, 0, 0)), 12.0, 1.6, 1.3, white, white)
	hull(b, I.translated(Vector3(2.7, 0, 0)), 12.0, 1.6, 1.3, white, white)
	b.box(I.translated(Vector3(0, 0.75, 0.5)), Vector3(5.8, 0.35, 7.0), white)
	b.box(I.translated(Vector3(0, 1.1, 1.3)), Vector3(3.8, 1.2, 3.6), GLASS)
	b.box(I.translated(Vector3(0, 2.3, 1.3)), Vector3(4.0, 0.12, 3.8), white)
	# Trampoline net at the bow.
	b.box(I.translated(Vector3(0, 0.8, -3.8)), Vector3(4.6, 0.05, 3.2), Color(0.15, 0.17, 0.2, 0.9))
	b.cylinder(I.translated(Vector3(0, 0.9, -1.3)), 0.11, 0.07, 0.0, 15.0, 5, Color(0.85, 0.85, 0.85, 0.4), false)
	b.tri2(Vector3(0, 2.4, -1.3), Vector3(0, 15.5, -1.3), Vector3(0.3, 2.6, 3.7), SAIL)
	b.tri2(Vector3(0, 13.0, -1.3), Vector3(0, 1.2, -6.0), Vector3(0.5, 1.4, -2.0), Color(0.2, 0.7, 0.85, 0.85))
	# Passengers sunbathing on the deck (tiny colour dots from the air).
	var cols := [Color(0.95, 0.3, 0.4, 0.8), Color(0.98, 0.85, 0.2, 0.8), Color(0.3, 0.8, 0.6, 0.8)]
	for i in 3:
		b.box(I.translated(Vector3(-1.6 + i * 1.6, 0.95, -3.6)), Vector3(0.5, 0.2, 1.7), cols[i])


static func speedboat(b: LifeMeshBuilder) -> void:
	var I := Transform3D.IDENTITY
	hull(b, I, 7.5, 2.5, 1.0, Color(0.97, 0.97, 0.97, 0.2), Color(0.85, 0.80, 0.72, 0.6))
	b.box(I.translated(Vector3(0, 0.5, -1.9)), Vector3(2.3, 0.18, 0.05), Color(0.85, 0.12, 0.12, 0.3))
	b.box(I.translated(Vector3(0, 0.75, -0.6)), Vector3(1.9, 0.5, 0.08), GLASS)  # windshield
	b.box(I.translated(Vector3(0, 0.5, 1.0)), Vector3(1.5, 0.6, 1.4), Color(0.8, 0.15, 0.15, 0.6))
	b.box(I.translated(Vector3(0.4, 0.55, 0.0)), Vector3(0.4, 0.8, 0.35), Color(0.98, 0.98, 0.98, 0.8))
	b.ellipsoid(I.translated(Vector3(0.4, 1.5, 0.0)), Vector3(0.13, 0.14, 0.13), 5, 3, Color(0.7, 0.5, 0.35, 0.8))
	b.box(I.translated(Vector3(0, 0.2, 3.7)), Vector3(0.6, 0.9, 0.6), BLACK)  # outboard


## Water-skier behind the speedboat (origin at the skier, rope towards -Z).
static func skier(b: LifeMeshBuilder, rope_len: float) -> void:
	var I := Transform3D.IDENTITY
	b.box(I.translated(Vector3(-0.25, 0.0, 0.1)), Vector3(0.18, 0.05, 1.7), Color(0.98, 0.85, 0.15, 0.4))
	b.box(I.translated(Vector3(0.25, 0.0, 0.1)), Vector3(0.18, 0.05, 1.7), Color(0.98, 0.85, 0.15, 0.4))
	var lean := Transform3D(Basis(Vector3.RIGHT, 0.35), Vector3(0, 0.05, 0.2))
	b.box(lean, Vector3(0.38, 0.8, 0.22), Color(0.1, 0.1, 0.12, 0.6))
	b.box(lean.translated_local(Vector3(0, 0.8, 0)), Vector3(0.42, 0.65, 0.26), Color(1.0, 0.45, 0.1, 0.7))
	b.ellipsoid(lean.translated_local(Vector3(0, 1.6, 0)), Vector3(0.13, 0.14, 0.13), 5, 3, Color(0.85, 0.65, 0.5, 0.8))
	b.box(Transform3D(Basis(), Vector3(0, 1.05, -0.6)), Vector3(0.6, 0.06, 0.06), BLACK)  # handle
	b.box(Transform3D(Basis(), Vector3(0, 1.05, -0.6 - rope_len * 0.5)), Vector3(0.03, 0.03, rope_len), ROPE)


static func fishing_boat(b: LifeMeshBuilder) -> void:
	var I := Transform3D.IDENTITY
	hull(b, I, 11.0, 3.6, 1.6, Color(0.15, 0.35, 0.62, 0.5), Color(0.75, 0.68, 0.55, 0.8))
	b.box(I.translated(Vector3(0, 1.0, -0.8)), Vector3(2.6, 2.2, 3.0), WHITE)
	b.box(I.translated(Vector3(0, 2.4, -1.4)), Vector3(2.4, 0.6, 0.06), GLASS)
	b.box(I.translated(Vector3(0, 3.2, -0.8)), Vector3(2.9, 0.15, 3.3), Color(0.85, 0.2, 0.15, 0.6))
	b.cylinder(I.translated(Vector3(0, 1.0, 2.5)), 0.08, 0.06, 0.0, 7.0, 4, Color(0.8, 0.8, 0.8, 0.5), false)
	# Outrigger poles.
	b.box(Transform3D(Basis(Vector3.BACK, 0.9), Vector3(1.5, 6.5, 2.5)), Vector3(0.08, 7.5, 0.08), Color(0.8, 0.8, 0.8, 0.5))
	b.box(Transform3D(Basis(Vector3.BACK, -0.9), Vector3(-1.5, 6.5, 2.5)), Vector3(0.08, 7.5, 0.08), Color(0.8, 0.8, 0.8, 0.5))
	# Fishermen.
	for p: Vector3 in [Vector3(0.9, 1.0, 3.6), Vector3(-0.7, 1.0, 4.2)]:
		b.box(I.translated(p), Vector3(0.42, 0.85, 0.3), Color(0.95, 0.7, 0.1, 0.8))
		b.ellipsoid(I.translated(p + Vector3(0, 1.0, 0)), Vector3(0.13, 0.14, 0.13), 5, 3, Color(0.55, 0.38, 0.26, 0.8))


## Wake: strip trailing behind the stern (+Z), widening. UV.x across, UV.y along.
static func wake_mesh(length: float, w0: float, w1: float, segs: int) -> ArrayMesh:
	var verts := PackedVector3Array()
	var uvs := PackedVector2Array()
	var idx := PackedInt32Array()
	for k in segs + 1:
		var t := float(k) / segs
		var w := lerpf(w0, w1, sqrt(t))
		verts.append(Vector3(-w * 0.5, 0.06, t * length))
		verts.append(Vector3(w * 0.5, 0.06, t * length))
		uvs.append(Vector2(0.0, t))
		uvs.append(Vector2(1.0, t))
		if k < segs:
			var i := k * 2
			idx.append_array([i, i + 1, i + 2, i + 1, i + 3, i + 2])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


# -------------------------------------------------------------- vehicles ---

static func car(b: LifeMeshBuilder, col: Color, jeep := false) -> void:
	var I := Transform3D.IDENTITY
	col.a = 0.35
	b.box(I.translated(Vector3(0, 0.35, 0)), Vector3(1.75, 0.7, 4.0), col)
	if jeep:
		b.box(I.translated(Vector3(0, 1.05, 0.5)), Vector3(1.75, 0.08, 2.4), Color(0.95, 0.95, 0.9, 0.8))  # canvas top
		for p: Vector2 in [Vector2(-0.82, -0.6), Vector2(0.82, -0.6), Vector2(-0.82, 1.6), Vector2(0.82, 1.6)]:
			b.box(I.translated(Vector3(p.x, 1.05, p.y)), Vector3(0.06, 0.7, 0.06), BLACK)
	else:
		b.box(I.translated(Vector3(0, 1.05, 0.3)), Vector3(1.6, 0.6, 2.2), GLASS)
		b.box(I.translated(Vector3(0, 1.62, 0.3)), Vector3(1.62, 0.08, 2.0), col)
	for p: Vector2 in [Vector2(-0.85, -1.3), Vector2(0.85, -1.3), Vector2(-0.85, 1.3), Vector2(0.85, 1.3)]:
		b.box(I.translated(Vector3(p.x, 0.0, p.y)), Vector3(0.25, 0.62, 0.62), BLACK)
	_m(b, 1)
	b.box(I.translated(Vector3(-0.6, 0.45, -2.01)), Vector3(0.3, 0.15, 0.03), Color(1.0, 0.95, 0.8, 0.5))
	b.box(I.translated(Vector3(0.6, 0.45, -2.01)), Vector3(0.3, 0.15, 0.03), Color(1.0, 0.95, 0.8, 0.5))
	b.box(I.translated(Vector3(-0.6, 0.45, 2.01)), Vector3(0.3, 0.12, 0.03), Color(1.0, 0.1, 0.05, 0.5))
	b.box(I.translated(Vector3(0.6, 0.45, 2.01)), Vector3(0.3, 0.12, 0.03), Color(1.0, 0.1, 0.05, 0.5))
	_m(b, 0)


static func fuel_truck(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var red := Color(0.85, 0.15, 0.12, 0.4)
	b.box(xf.translated_local(Vector3(0, 0.4, -2.6)), Vector3(2.3, 2.2, 1.9), red)
	b.box(xf.translated_local(Vector3(0, 1.75, -3.56)), Vector3(2.0, 0.7, 0.03), GLASS)
	b.box(xf.translated_local(Vector3(0, 0.4, 1.0)), Vector3(2.3, 0.3, 5.2), Color(0.25, 0.25, 0.27, 0.6))
	b.cylinder(xf.translated_local(Vector3(0, 1.75, -1.5)) * Transform3D(Basis(Vector3.RIGHT, PI * 0.5), Vector3.ZERO),
		1.05, 1.05, 0.0, 5.0, 10, Color(0.92, 0.92, 0.9, 0.35))
	b.box(xf.translated_local(Vector3(0, 1.75, 1.0)), Vector3(2.12, 0.25, 5.0), red)
	for z: float in [-2.6, 1.0, 2.6]:
		for x: float in [-1.1, 1.1]:
			b.box(xf.translated_local(Vector3(x, 0.0, z)), Vector3(0.35, 0.85, 0.85), BLACK)


static func tug_train(b: LifeMeshBuilder) -> void:
	var I := Transform3D.IDENTITY
	b.box(I.translated(Vector3(0, 0.3, 0)), Vector3(1.5, 0.9, 2.6), Color(0.98, 0.75, 0.10, 0.5))
	b.box(I.translated(Vector3(0, 1.2, 0.5)), Vector3(1.4, 0.08, 1.2), Color(0.98, 0.75, 0.10, 0.5))
	for x: float in [-0.65, 0.65]:
		b.box(I.translated(Vector3(x, 1.2, 1.05)), Vector3(0.06, 0.08, 0.06), BLACK)
		b.box(I.translated(Vector3(x, 0.3, 1.05)), Vector3(0.06, 0.9, 0.06), BLACK)
	var bag := [Color(0.2, 0.3, 0.7, 0.8), Color(0.8, 0.2, 0.3, 0.8), Color(0.2, 0.6, 0.3, 0.8), Color(0.9, 0.6, 0.2, 0.8)]
	for k in 2:
		var z := 3.4 + k * 3.0
		b.box(I.translated(Vector3(0, 0.35, z)), Vector3(1.5, 0.15, 2.4), Color(0.5, 0.5, 0.52, 0.6))
		for j in 4:
			b.box(I.translated(Vector3(-0.4 + (j % 2) * 0.8, 0.5, z - 0.6 + (j / 2) * 1.1)), Vector3(0.6, 0.5, 0.8), bag[(j + k) % 4])
		b.box(I.translated(Vector3(0, 0.45, z - 1.5)), Vector3(0.08, 0.08, 0.7), BLACK)
	for z: float in [-0.8, 0.8, 2.6, 4.2, 5.6, 7.2]:
		for x: float in [-0.7, 0.7]:
			b.box(I.translated(Vector3(x, 0.0, z)), Vector3(0.2, 0.45, 0.45), BLACK)


# -------------------------------------------------------- beach & props ---

static func umbrella(b: LifeMeshBuilder, base: Vector3, c1: Color, c2: Color, tilt: float) -> void:
	var xf := Transform3D(Basis(Vector3.BACK, tilt), base)
	b.cylinder(xf, 0.04, 0.04, -0.3, 2.3, 4, Color(0.9, 0.9, 0.9, 0.5), false)
	var top := xf * Vector3(0, 2.6, 0)
	var n := 8
	for i in n:
		var a0 := TAU * i / n
		var a1 := TAU * (i + 1) / n
		var p0 := xf * Vector3(cos(a0) * 1.4, 2.05, sin(a0) * 1.4)
		var p1 := xf * Vector3(cos(a1) * 1.4, 2.05, sin(a1) * 1.4)
		b.tri2(top, p1, p0, c1 if i % 2 == 0 else c2)


static func towel(b: LifeMeshBuilder, xf: Transform3D, col: Color) -> void:
	b.box(xf, Vector3(0.9, 0.04, 1.9), col)
	b.box(xf.translated_local(Vector3(0, 0.0, 0.0)), Vector3(0.9, 0.045, 0.25), Color(0.97, 0.97, 0.95, 0.9))


static func lounger(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var w := Color(0.97, 0.97, 0.95, 0.6)
	b.box(xf.translated_local(Vector3(0, 0.3, 0.3)), Vector3(0.7, 0.1, 1.5), w)
	b.box(xf.translated_local(Vector3(0, 0.3, -0.75)) * Transform3D(Basis(Vector3.RIGHT, 0.7), Vector3.ZERO), Vector3(0.7, 0.1, 0.8), w)
	for p: Vector2 in [Vector2(-0.3, 0.9), Vector2(0.3, 0.9), Vector2(-0.3, -0.5), Vector2(0.3, -0.5)]:
		b.box(xf.translated_local(Vector3(p.x, -0.1, p.y)), Vector3(0.05, 0.4, 0.05), w)


## Simple palm (for cays / props), leaning along xf's -Z.
static func palm(b: LifeMeshBuilder, xf: Transform3D, h: float) -> void:
	var trunk := Color(0.55, 0.45, 0.33, 0.95)
	var leaf := Color(0.30, 0.55, 0.18, 0.9)
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	for k in 6:
		var t := k / 5.0
		pts.append(xf * Vector3(0, t * h, -t * t * h * 0.25))
		radii.append(lerpf(0.28, 0.16, t))
	b.tube(pts, radii, 5, trunk)
	var top := pts[pts.size() - 1]
	for i in 7:
		var a := TAU * i / 7.0 + 0.3
		var d := Vector3(cos(a), 0, sin(a))
		var side := d.cross(Vector3.UP).normalized()
		var mid := top + d * h * 0.28 + Vector3(0, h * 0.05, 0)
		var tip := top + d * h * 0.5 - Vector3(0, h * 0.14, 0)
		b.tri2(top, mid + side * 0.9, mid - side * 0.9, leaf)
		b.tri2(mid + side * 0.9, tip, mid - side * 0.9, leaf.darkened(0.12))
	b.ellipsoid(Transform3D(Basis(), top - Vector3(0, 0.3, 0)), Vector3(0.35, 0.3, 0.35), 5, 3, Color(0.4, 0.3, 0.15, 0.9))


## Thatched beach hut / bar roof: cone-ish hip roof on posts.
static func hut(b: LifeMeshBuilder, xf: Transform3D, w: float, d: float, h: float, walls: bool) -> void:
	for p: Vector2 in [Vector2(-w, -d), Vector2(w, -d), Vector2(w, d), Vector2(-w, d)]:
		b.cylinder(xf.translated_local(Vector3(p.x * 0.45, -0.3, p.y * 0.45)), 0.12, 0.1, 0.0, h + 0.3, 5, WOOD, false)
	if walls:
		b.box(xf.translated_local(Vector3(0, -0.3, -d * 0.45)), Vector3(w * 0.9, h * 0.8, 0.12), Color(0.70, 0.55, 0.36, 0.9))
		b.box(xf.translated_local(Vector3(-w * 0.45, -0.3, 0)), Vector3(0.12, h * 0.8, d * 0.9), Color(0.70, 0.55, 0.36, 0.9))
		b.box(xf.translated_local(Vector3(w * 0.45, -0.3, 0)), Vector3(0.12, h * 0.8, d * 0.9), Color(0.70, 0.55, 0.36, 0.9))
	var apex := xf * Vector3(0, h + w * 0.55, 0)
	var c := [xf * Vector3(-w * 0.62, h, -d * 0.62), xf * Vector3(w * 0.62, h, -d * 0.62),
		xf * Vector3(w * 0.62, h, d * 0.62), xf * Vector3(-w * 0.62, h, d * 0.62)]
	for i in 4:
		b.tri2(apex, c[(i + 1) % 4], c[i], THATCH if i % 2 == 0 else THATCH.darkened(0.08))


## String of party lights between two points (lamp kind 1, sagging).
static func light_string(b: LifeMeshBuilder, a: Vector3, c: Vector3, n: int) -> void:
	var cols := [Color(1.0, 0.85, 0.4, 0.5), Color(1.0, 0.4, 0.3, 0.5), Color(0.5, 0.9, 1.0, 0.5), Color(0.6, 1.0, 0.5, 0.5)]
	for i in n:
		var t := (i + 0.5) / n
		var p := a.lerp(c, t) - Vector3(0, sin(t * PI) * 0.5, 0)
		_m(b, 1)
		b.box(Transform3D(Basis(), p), Vector3(0.22, 0.22, 0.22), cols[i % 4])
	_m(b, 0)
	var steps := 6
	for i in steps:
		var t0 := float(i) / steps
		var t1 := float(i + 1) / steps
		var p0 := a.lerp(c, t0) - Vector3(0, sin(t0 * PI) * 0.5, 0) + Vector3(0, 0.12, 0)
		var p1 := a.lerp(c, t1) - Vector3(0, sin(t1 * PI) * 0.5, 0) + Vector3(0, 0.12, 0)
		var mid := (p0 + p1) * 0.5
		var dir := p1 - p0
		var basis := Basis.looking_at(dir.normalized(), Vector3.UP) if dir.length() > 0.01 else Basis()
		b.box(Transform3D(basis, mid - Vector3(0, 0.015, 0)), Vector3(0.03, 0.03, dir.length()), BLACK)


# ------------------------------------------------------------- the eggs ---

## Old galleon hull, bow -Z, ~26 m.
static func galleon(b: LifeMeshBuilder, xf: Transform3D, wrecked: bool) -> void:
	var hullc := Color(0.36, 0.24, 0.15, 0.9) if not wrecked else Color(0.30, 0.27, 0.20, 0.95)
	var trim := Color(0.75, 0.60, 0.25, 0.6) if not wrecked else Color(0.38, 0.42, 0.33, 0.95)
	var deck := Color(0.62, 0.48, 0.32, 0.9) if not wrecked else Color(0.45, 0.40, 0.30, 0.95)
	hull(b, xf, 26.0, 7.5, 4.0, hullc, deck)
	b.box(xf.translated_local(Vector3(0, 2.4, 10.0)), Vector3(6.4, 3.2, 6.0), hullc)  # stern castle
	b.box(xf.translated_local(Vector3(0, 5.55, 10.0)), Vector3(6.6, 0.3, 6.2), deck)
	b.box(xf.translated_local(Vector3(0, 2.4, 13.02)), Vector3(5.6, 2.6, 0.1), trim)
	b.box(xf.translated_local(Vector3(0, 2.4, -8.0)), Vector3(4.6, 1.6, 4.0), hullc)  # forecastle
	b.box(xf.translated_local(Vector3(0, 2.9, -15.5)) * Transform3D(Basis(Vector3.RIGHT, -1.25), Vector3.ZERO), Vector3(0.35, 7.0, 0.35), DARK_WOOD)  # bowsprit
	for s: float in [-1.0, 1.0]:
		b.box(xf.translated_local(Vector3(3.3 * s, 2.0, 0.0)), Vector3(0.12, 0.25, 16.0), trim)
		for k in 5:
			b.box(xf.translated_local(Vector3(3.32 * s, 1.15, -6.0 + k * 3.0)), Vector3(0.1, 0.6, 0.8), BLACK)  # gun ports
	if wrecked:
		# Broken stumps and a fallen mast, a tattered sail rag.
		b.cylinder(xf.translated_local(Vector3(0, 2.4, -2.0)), 0.45, 0.4, 0.0, 6.0, 6, DARK_WOOD)
		b.cylinder(xf.translated_local(Vector3(0, 5.5, 8.0)), 0.35, 0.3, 0.0, 9.0, 6, DARK_WOOD)
		var fallen := xf * Transform3D(Basis(Vector3.BACK, 1.35) * Basis(Vector3.UP, 0.3), Vector3(1.5, 3.0, 2.0))
		b.cylinder(fallen, 0.35, 0.25, 0.0, 16.0, 6, DARK_WOOD)
		b.tri2(xf * Vector3(0.1, 12.5, 8.0), xf * Vector3(0.2, 7.0, 8.2), xf * Vector3(2.6, 9.0, 9.5), Color(0.75, 0.70, 0.58, 0.95))
		b.tri2(xf * Vector3(0.1, 12.5, 8.0), xf * Vector3(2.6, 9.0, 9.5), xf * Vector3(3.3, 11.5, 10.2), Color(0.70, 0.65, 0.52, 0.95))


## Rigging of the intact pirate ship (masts + square sails) in frame xf.
static func galleon_rig(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var sail := Color(0.92, 0.86, 0.72, 0.95)
	for m: Array in [[-3.0, 19.0], [7.0, 15.0]]:
		var z: float = m[0]
		var h: float = m[1]
		b.cylinder(xf.translated_local(Vector3(0, 2.5, z)), 0.35, 0.25, 0.0, h, 6, DARK_WOOD, false)
		for k in 2:
			var y0 := 5.5 + k * h * 0.42
			var y1 := y0 + h * 0.34
			var wd := (8.5 - k * 2.0) * (1.0 if z < 0 else 0.85)
			b.box(xf.translated_local(Vector3(0, y1 + 2.5, z)), Vector3(wd + 1.0, 0.25, 0.25), DARK_WOOD)
			var bl := xf * Vector3(-wd * 0.5, y0 + 2.5, z + 0.6)
			var br := xf * Vector3(wd * 0.5, y0 + 2.5, z + 0.6)
			var tl := xf * Vector3(-wd * 0.5, y1 + 2.5, z + 0.1)
			var tr := xf * Vector3(wd * 0.5, y1 + 2.5, z + 0.1)
			var bm := xf * Vector3(0, (y0 + y1) * 0.5 + 2.5, z + 1.3)
			b.tri2(tl, tr, bm, sail)
			b.tri2(tr, br, bm, sail.darkened(0.06))
			b.tri2(br, bl, bm, sail.darkened(0.1))
			b.tri2(bl, tl, bm, sail.darkened(0.06))


static func chest(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var wood := Color(0.45, 0.28, 0.14, 0.9)
	var band := Color(0.25, 0.25, 0.27, 0.4)
	b.box(xf, Vector3(1.6, 0.9, 1.0), wood)
	b.box(xf.translated_local(Vector3(-0.55, 0, 0)), Vector3(0.12, 0.92, 1.02), band)
	b.box(xf.translated_local(Vector3(0.55, 0, 0)), Vector3(0.12, 0.92, 1.02), band)
	b.box(xf.translated_local(Vector3(0, 0.9, -0.55)) * Transform3D(Basis(Vector3.RIGHT, -1.9), Vector3.ZERO), Vector3(1.6, 0.85, 0.15), wood)
	_m(b, 3)
	b.ellipsoid(xf.translated_local(Vector3(0, 0.85, 0)), Vector3(0.72, 0.28, 0.44), 7, 3, Color(1.0, 0.78, 0.2, 0.3))
	for k in 9:
		var a := k * 2.3
		var r := 0.9 + fmod(k * 0.37, 0.6)
		b.box(xf.translated_local(Vector3(cos(a) * r, 0.0, sin(a) * r * 0.8)), Vector3(0.22, 0.06, 0.22), Color(1.0, 0.8, 0.25, 0.3))
	_m(b, 0)


## Giant racing seat (bucket seat with bolsters and harness), facing -Z, ~12 m tall.
static func racing_seat(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var blk := Color(0.10, 0.10, 0.11, 0.55)
	var red := Color(0.86, 0.10, 0.10, 0.45)
	var strap := Color(0.95, 0.30, 0.10, 0.6)
	var steel := Color(0.70, 0.72, 0.75, 0.2)
	# Base rails + pedestal.
	b.box(xf.translated_local(Vector3(0, 0.0, 0)), Vector3(7.5, 1.0, 9.0), steel)
	b.box(xf.translated_local(Vector3(0, 1.0, 0)), Vector3(6.0, 1.5, 7.0), BLACK)
	# Seat cushion and backrest (reclined).
	b.box(xf.translated_local(Vector3(0, 2.5, -0.5)), Vector3(5.2, 1.4, 6.0), blk)
	var back := xf.translated_local(Vector3(0, 3.0, 3.0)) * Transform3D(Basis(Vector3.RIGHT, -0.22), Vector3.ZERO)
	b.box(back, Vector3(5.2, 9.0, 1.4), blk)
	b.box(back.translated_local(Vector3(0, 0.0, -0.72)), Vector3(2.6, 7.0, 0.05), Color(0.2, 0.2, 0.22, 0.8))  # centre panel
	# Side bolsters (red) on cushion and backrest.
	for s: float in [-1.0, 1.0]:
		b.box(xf.translated_local(Vector3(2.7 * s, 2.5, -0.5)), Vector3(1.4, 2.4, 6.2), red)
		b.box(back.translated_local(Vector3(2.75 * s, 0.0, -0.5)), Vector3(1.3, 7.5, 2.2), red)
		# Harness slots + shoulder straps.
		b.box(back.translated_local(Vector3(0.9 * s, 7.6, -0.74)), Vector3(0.5, 0.9, 0.06), BLACK)
		b.box(back.translated_local(Vector3(0.9 * s, 3.8, -0.8)), Vector3(0.55, 3.8, 0.08), strap)
		b.box(xf.translated_local(Vector3(1.4 * s, 3.25, -2.0)), Vector3(0.55, 0.08, 2.6), strap)
	# Headrest with a white "S" logo block.
	b.box(back.translated_local(Vector3(0, 9.0, 0)), Vector3(3.4, 2.3, 1.4), blk)
	b.box(back.translated_local(Vector3(0, 9.4, -0.72)), Vector3(1.6, 1.0, 0.05), WHITE)
	b.box(xf.translated_local(Vector3(0, 3.3, -3.6)), Vector3(1.0, 0.5, 0.8), steel)  # buckle


static func lighthouse(b: LifeMeshBuilder, xf: Transform3D, h: float) -> void:
	var white := Color(0.97, 0.97, 0.95, 0.7)
	var red := Color(0.85, 0.15, 0.12, 0.6)
	b.cylinder(xf.translated_local(Vector3(0, -2.0, 0)), 4.5, 4.5, 0.0, 3.0, 10, Color(0.55, 0.53, 0.50, 0.95))
	var bands := 6
	for k in bands:
		var y0 := 1.0 + k * (h / bands)
		var y1 := y0 + h / bands
		var r0 := lerpf(3.0, 1.9, float(k) / bands)
		var r1 := lerpf(3.0, 1.9, float(k + 1) / bands)
		b.cylinder(xf, r0, r1, y0, y1, 12, red if k % 2 == 0 else white, false)
	var top := 1.0 + h
	b.cylinder(xf.translated_local(Vector3(0, top, 0)), 2.8, 2.8, 0.0, 0.35, 12, Color(0.2, 0.2, 0.22, 0.5))
	for k in 12:
		var a := TAU * k / 12.0
		b.box(xf.translated_local(Vector3(cos(a) * 2.6, top + 0.35, sin(a) * 2.6)), Vector3(0.08, 1.0, 0.08), BLACK)
	_m(b, 1)
	b.cylinder(xf.translated_local(Vector3(0, top + 0.35, 0)), 1.4, 1.4, 0.0, 2.4, 10, Color(1.0, 0.92, 0.65, 0.1))
	_m(b, 0)
	b.cone(xf.translated_local(Vector3(0, top + 2.75, 0)), 1.8, 0.0, 1.6, 10, red)
	b.cylinder(xf.translated_local(Vector3(0, top + 4.3, 0)), 0.1, 0.05, 0.0, 1.0, 4, BLACK)
	# Keeper's cottage.
	var cot := xf.translated_local(Vector3(8.0, -0.5, 3.0))
	b.box(cot, Vector3(6.0, 3.4, 4.5), white)
	b.gable_roof(cot.translated_local(Vector3(0, 3.4, 0)), 6.0, 4.5, 1.8, 0.4, red, white)
	b.box(cot.translated_local(Vector3(0, 0.5, 2.27)), Vector3(0.9, 2.0, 0.05), Color(0.2, 0.35, 0.55, 0.6))


## Lockheed Electra-style twin, silver, crashed nose-down into the sand. Frame: origin at
## the ground under the fuselage centre, nose -Z.
static func electra(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var alu := Color(0.78, 0.80, 0.82, 0.25)
	var dull := Color(0.62, 0.62, 0.60, 0.5)
	var nose_down := xf * Transform3D(Basis(Vector3.RIGHT, -0.22) * Basis(Vector3.BACK, 0.12), Vector3(0, 1.2, 0))
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	for k in 8:
		var t := k / 7.0
		pts.append(nose_down * Vector3(0, 0.15 * sin(t * PI), lerpf(-5.5, 6.5, t)))
		radii.append(lerpf(0.75, 0.25, pow(t, 1.4)) * (0.6 + 0.4 * sin(minf(t * 4.0, 1.0) * PI * 0.5)))
	b.tube(pts, radii, 8, alu)
	b.box(nose_down.translated_local(Vector3(0, 0.55, -3.8)), Vector3(0.9, 0.35, 1.0), GLASS)  # cockpit
	# Right wing still attached, left wing broken off and lying beside it.
	b.box(nose_down.translated_local(Vector3(4.0, -0.25, -1.0)), Vector3(7.0, 0.22, 2.0), alu)
	b.cylinder(nose_down.translated_local(Vector3(2.6, -0.2, -2.6)) * Transform3D(Basis(Vector3.RIGHT, PI * 0.5), Vector3.ZERO),
		0.5, 0.45, -0.2, 2.4, 8, dull)
	# bent propeller
	b.box(nose_down.translated_local(Vector3(2.6, -0.2, -2.85)) * Transform3D(Basis(Vector3.BACK, 0.5), Vector3.ZERO), Vector3(0.18, 2.4, 0.08), BLACK)
	var lw := xf * Transform3D(Basis(Vector3.UP, 0.7) * Basis(Vector3.BACK, 0.15), Vector3(-6.5, 0.3, 2.5))
	b.box(lw, Vector3(6.5, 0.22, 2.0), alu)
	b.cylinder(lw.translated_local(Vector3(1.2, 0.1, -1.4)) * Transform3D(Basis(Vector3.RIGHT, PI * 0.5), Vector3.ZERO), 0.5, 0.45, -0.2, 2.2, 8, dull)
	# Twin tail.
	b.box(nose_down.translated_local(Vector3(0, 0.3, 6.2)), Vector3(5.0, 0.15, 1.3), alu)
	for s: float in [-1.0, 1.0]:
		b.box(nose_down.translated_local(Vector3(2.5 * s, 0.3, 6.2)), Vector3(0.12, 1.8, 1.2), alu)
	# Registration stripe.
	b.box(nose_down.translated_local(Vector3(0, 0.0, 2.0)), Vector3(1.4, 0.12, 0.35), Color(0.8, 0.15, 0.1, 0.5))


static func duck(b: LifeMeshBuilder) -> void:
	var yel := Color(1.0, 0.84, 0.10, 0.25)
	var org := Color(1.0, 0.45, 0.05, 0.3)
	var I := Transform3D.IDENTITY
	b.ellipsoid(I.translated(Vector3(0, 1.2, 0.5)), Vector3(3.2, 2.4, 4.4), 12, 6, yel)
	b.ellipsoid(I.translated(Vector3(0, 2.6, 3.8)) * Transform3D(Basis(Vector3.RIGHT, -0.6), Vector3.ZERO), Vector3(1.6, 1.0, 1.8), 8, 4, yel)  # tail
	b.ellipsoid(I.translated(Vector3(0, 5.0, -2.2)), Vector3(2.1, 2.1, 2.1), 10, 6, yel)
	b.ellipsoid(I.translated(Vector3(0, 4.5, -4.3)), Vector3(1.2, 0.45, 1.3), 8, 4, org)
	for s: float in [-1.0, 1.0]:
		b.ellipsoid(I.translated(Vector3(1.0 * s, 5.7, -3.9)), Vector3(0.48, 0.55, 0.3), 6, 4, Color(0.98, 0.98, 0.98, 0.2))
		b.ellipsoid(I.translated(Vector3(1.05 * s, 5.75, -4.15)), Vector3(0.25, 0.3, 0.15), 5, 3, BLACK)
		b.ellipsoid(I.translated(Vector3(2.6 * s, 2.0, 0.6)) * Transform3D(Basis(Vector3.RIGHT, -0.4), Vector3.ZERO), Vector3(0.6, 1.2, 2.4), 6, 3, yel)  # wings


static func bottle(b: LifeMeshBuilder) -> void:
	var g := Color(0.35, 0.65, 0.45, 0.05)
	var xf := Transform3D(Basis(Vector3.BACK, 1.45) * Basis(Vector3.RIGHT, 0.1), Vector3(0, 0.1, 0))
	b.cylinder(xf, 0.55, 0.55, -1.4, 0.8, 10, g)
	b.cylinder(xf, 0.55, 0.2, 0.8, 1.4, 10, g, false)
	b.cylinder(xf, 0.2, 0.2, 1.4, 2.2, 8, g, false)
	b.cylinder(xf, 0.22, 0.22, 2.2, 2.6, 8, Color(0.6, 0.42, 0.25, 0.9))  # cork
	b.cylinder(xf, 0.38, 0.38, -1.0, 0.6, 8, Color(0.96, 0.92, 0.80, 0.9))  # rolled note inside


static func ufo(b: LifeMeshBuilder) -> void:
	var metal := Color(0.70, 0.73, 0.78, 0.15)
	var I := Transform3D.IDENTITY
	b.ellipsoid(I, Vector3(14.0, 2.2, 14.0), 20, 6, metal)
	_m(b, 2)
	# Glowing belly and rim band: it only ever appears at night, usually seen from below.
	b.ellipsoid(I.translated(Vector3(0, -1.2, 0)), Vector3(7.5, 1.7, 7.5), 14, 4, Color(0.30, 0.62, 0.50, 0.2))
	b.ellipsoid(I.translated(Vector3(0, -0.15, 0)), Vector3(13.6, 0.5, 13.6), 24, 3, Color(0.22, 0.42, 0.40, 0.2))
	b.ellipsoid(I.translated(Vector3(0, 1.6, 0)), Vector3(5.0, 3.2, 5.0), 12, 6, Color(0.45, 1.0, 0.7, 0.1))  # dome glow
	var cols := [Color(1.0, 0.25, 0.2, 0.2), Color(0.3, 0.8, 1.0, 0.2), Color(1.0, 0.9, 0.3, 0.2)]
	for k in 18:
		var a := TAU * k / 18.0
		b.ellipsoid(I.translated(Vector3(cos(a) * 13.2, -0.4, sin(a) * 13.2)), Vector3(1.1, 0.8, 1.1), 6, 3, cols[k % 3])
	_m(b, 0)


static func cow(b: LifeMeshBuilder) -> void:
	var I := Transform3D.IDENTITY
	var w := Color(0.97, 0.97, 0.95, 0.9)
	b.box(I.translated(Vector3(0, 0.8, 0)), Vector3(1.0, 1.0, 2.1), w)
	b.box(I.translated(Vector3(0.3, 1.2, 0.4)), Vector3(0.45, 0.62, 0.7), BLACK)
	b.box(I.translated(Vector3(-0.35, 1.0, -0.4)), Vector3(0.35, 0.7, 0.6), BLACK)
	b.box(I.translated(Vector3(0, 1.3, -1.3)), Vector3(0.6, 0.65, 0.7), w)
	b.box(I.translated(Vector3(0, 1.35, -1.7)), Vector3(0.5, 0.4, 0.15), Color(0.95, 0.7, 0.7, 0.8))
	for s: float in [-1.0, 1.0]:
		b.box(I.translated(Vector3(0.3 * s, 1.95, -1.2)), Vector3(0.08, 0.25, 0.08), Color(0.9, 0.85, 0.7, 0.8))
	for p: Vector2 in [Vector2(-0.35, -0.8), Vector2(0.35, -0.8), Vector2(-0.35, 0.8), Vector2(0.35, 0.8)]:
		b.box(I.translated(Vector3(p.x, 0.0, p.y)), Vector3(0.18, 0.8, 0.18), w)
