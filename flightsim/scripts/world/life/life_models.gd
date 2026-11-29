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

## Figure for the people MultiMesh, ~1.75 m, facing -Z. Marks: x = colour slot
## (0 skin, 1 top, 2 bottom, 3 hair, 4 vertex colour, 5 hat, 6 long hair, 7 skirt; 5..7 are
## optional parts the shader shows per person), y = 1 right arm, 2 left arm, 3 right leg,
## 4 left leg (pivots: shoulders (+-0.21, 1.43), hips (+-0.09, 0.93)).
static func person(b: LifeMeshBuilder) -> void:
	var I := Transform3D.IDENTITY
	var W := Color.WHITE
	# Legs: thigh (shorts colour) + calf/foot (skin).
	for side: int in [3, 4]:
		var sx := -0.095 if side == 3 else 0.095
		_m(b, 2, side)
		b.tube(PackedVector3Array([Vector3(sx, 0.98, 0.0), Vector3(sx * 1.02, 0.72, -0.01), Vector3(sx * 1.05, 0.62, -0.01)]),
			PackedFloat32Array([0.095, 0.085, 0.078]), 6, W)
		_m(b, 0, side)
		b.tube(PackedVector3Array([Vector3(sx * 1.05, 0.64, -0.01), Vector3(sx * 1.05, 0.45, 0.0), Vector3(sx * 1.02, 0.1, 0.02)]),
			PackedFloat32Array([0.068, 0.062, 0.042]), 6, W)
		b.ellipsoid(I.translated(Vector3(sx * 1.02, 0.04, -0.05)), Vector3(0.05, 0.04, 0.12), 6, 3, W)
	# Hips / shorts, torso (top), neck, head, hair.
	_m(b, 2)
	b.ellipsoid(I.translated(Vector3(0.0, 0.96, 0.0)), Vector3(0.18, 0.13, 0.115), 8, 4, W)
	_m(b, 7)
	b.cylinder(I.translated(Vector3(0, 0.62, 0)), 0.27, 0.17, 0.0, 0.42, 8, W, false)  # skirt (optional)
	_m(b, 1)
	b.surface(I, _torso_rows(), W)
	_m(b, 0)
	b.tube(PackedVector3Array([Vector3(0, 1.42, 0.0), Vector3(0, 1.56, 0.0)]), PackedFloat32Array([0.05, 0.048]), 6, W)
	b.ellipsoid(I.translated(Vector3(0.0, 1.645, -0.01)), Vector3(0.088, 0.112, 0.1), 8, 6, W)
	b.ellipsoid(I.translated(Vector3(0.0, 1.63, -0.105)), Vector3(0.018, 0.025, 0.02), 4, 2, W)  # nose
	_m(b, 3)
	b.ellipsoid(I.translated(Vector3(0.0, 1.69, 0.015)), Vector3(0.096, 0.085, 0.1), 8, 4, W,
		Callable(), func(v: Vector3) -> Color: return W)
	_m(b, 6)
	b.ellipsoid(I.translated(Vector3(0.0, 1.5, 0.07)), Vector3(0.1, 0.2, 0.06), 6, 4, W)  # long hair (optional)
	_m(b, 5)
	b.cylinder(I.translated(Vector3(0, 1.72, 0.0)), 0.2, 0.2, 0.0, 0.015, 10, Color(0.92, 0.82, 0.55, 0.9))  # sun hat brim
	b.cylinder(I.translated(Vector3(0, 1.72, 0.0)), 0.1, 0.085, 0.0, 0.09, 8, Color(0.92, 0.82, 0.55, 0.9))
	# Arms: sleeve (top colour) + skin; pivot at the shoulder.
	for side: int in [1, 2]:
		var sx := 0.215 if side == 1 else -0.215
		_m(b, 1, side)
		b.tube(PackedVector3Array([Vector3(sx * 0.92, 1.44, 0.0), Vector3(sx * 1.05, 1.32, 0.0), Vector3(sx * 1.1, 1.2, 0.0)]),
			PackedFloat32Array([0.07, 0.066, 0.062]), 6, W)
		_m(b, 0, side)
		b.tube(PackedVector3Array([Vector3(sx * 1.1, 1.22, 0.0), Vector3(sx * 1.13, 1.0, -0.02), Vector3(sx * 1.12, 0.82, -0.02)]),
			PackedFloat32Array([0.05, 0.045, 0.036]), 6, W)
		b.ellipsoid(I.translated(Vector3(sx * 1.12, 0.77, -0.02)), Vector3(0.04, 0.06, 0.03), 5, 3, W)
	_m(b, 0)


static func _torso_rows() -> Array:
	# Elliptical sections from the waist (y 0.95) to the shoulders (y 1.46).
	var rows: Array = []
	var prof := [[0.95, 0.16, 0.105], [1.08, 0.155, 0.1], [1.22, 0.17, 0.11], [1.34, 0.19, 0.115], [1.42, 0.2, 0.1], [1.47, 0.12, 0.07]]
	for pr: Array in prof:
		var row := PackedVector3Array()
		for i in 11:
			var a := TAU * float(i) / 10.0
			row.append(Vector3(cos(a) * pr[1], pr[0], sin(a) * pr[2]))
		rows.append(row)
	return rows


# ---------------------------------------------------------------- animals ---

## Gull / frigatebird, wings along X, facing -Z, span ~1.9 m at scale 1. UV2.y = |span|
## fraction (wing flex; the outer wing lags the flap), UV2.x = 2 on the tail.
static func bird(b: LifeMeshBuilder) -> void:
	var body := Color(0.97, 0.97, 0.97, 0.8)
	var mantle := Color(0.66, 0.70, 0.76, 0.8)
	var tip := Color(0.08, 0.08, 0.09, 0.8)
	_m(b, 0, 0.0)
	b.ellipsoid(Transform3D(Basis(), Vector3(0, 0, 0.02)), Vector3(0.085, 0.085, 0.3), 8, 5, body)
	b.ellipsoid(Transform3D(Basis(), Vector3(0, 0.04, -0.3)), Vector3(0.06, 0.06, 0.08), 6, 4, body)  # head
	b.tri2(Vector3(0, 0.035, -0.37), Vector3(-0.015, 0.02, -0.46), Vector3(0.015, 0.02, -0.46), Color(1.0, 0.78, 0.15, 0.8))  # beak
	_m(b, 2, 0.0)
	b.tri2(Vector3(0, 0.02, 0.22), Vector3(-0.11, 0.0, 0.46), Vector3(0.11, 0.0, 0.46), body)  # tail fan
	b.tri2(Vector3(0, 0.02, 0.22), Vector3(-0.11, 0.0, 0.46), Vector3(0.0, 0.0, 0.42), body)
	for s: float in [-1.0, 1.0]:
		# Leading edge: root, elbow (forward), wrist, tip (swept back). Trailing edge below.
		var le := [Vector3(0.05 * s, 0.03, -0.1), Vector3(0.36 * s, 0.07, -0.16), Vector3(0.56 * s, 0.06, -0.12), Vector3(0.95 * s, 0.02, 0.12)]
		var te := [Vector3(0.05 * s, 0.03, 0.12), Vector3(0.36 * s, 0.06, 0.12), Vector3(0.56 * s, 0.05, 0.08), Vector3(0.95 * s, 0.02, 0.14)]
		for k in 3:
			var c0 := mantle if k < 2 else tip
			var ma := Vector2(0.0, absf(le[k].x))
			var mb := Vector2(0.0, absf(le[k + 1].x))
			b.tri_m(le[k], le[k + 1], te[k + 1], c0, ma, mb, mb)
			b.tri_m(le[k], te[k + 1], te[k], c0, ma, mb, ma)
	_m(b, 0, 0.0)


## Lofted body along z (head at -Z): `prof` = [[z, half-width, half-height, y-centre], ...].
static func _body_rows(prof: Array, seg: int) -> Array:
	var rows: Array = []
	for pr: Array in prof:
		var row := PackedVector3Array()
		for i in seg + 1:
			var a := TAU * float(i) / seg
			row.append(Vector3(cos(a) * pr[1], pr[3] + sin(a) * pr[2], pr[0]))
		rows.append(row)
	return rows


## Bottlenose dolphin, ~2.6 m, head -Z. UV2.y = tail flex weight.
static func dolphin(b: LifeMeshBuilder) -> void:
	var grey := Color(0.40, 0.46, 0.53, 0.2)
	var belly := Color(0.86, 0.87, 0.88, 0.25)
	var prof := [[-1.45, 0.02, 0.02, -0.05], [-1.35, 0.06, 0.05, -0.05], [-1.15, 0.08, 0.07, -0.04], [-1.0, 0.16, 0.17, 0.02],
		[-0.75, 0.25, 0.27, 0.05], [-0.4, 0.31, 0.33, 0.05], [0.0, 0.31, 0.33, 0.03], [0.4, 0.25, 0.27, 0.02],
		[0.8, 0.15, 0.17, 0.02], [1.1, 0.08, 0.1, 0.02], [1.3, 0.05, 0.06, 0.02]]
	b.surface(Transform3D.IDENTITY, _body_rows(prof, 12), grey, Callable(),
		func(v: Vector3) -> Vector2: return Vector2(0, clampf((v.z - 0.1) / 1.2, 0.0, 1.0)),
		func(v: Vector3) -> Color: return belly if v.y < -0.05 - 0.1 * absf(v.x) else grey,
		func(v: Vector3) -> Vector3: return Vector3(v.x, v.y - 0.03, 0.0))
	b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(0.24, 0.06, -0.95)), Vector3(0.03, 0.03, 0.03), 4, 2, BLACK)
	b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(-0.24, 0.06, -0.95)), Vector3(0.03, 0.03, 0.03), 4, 2, BLACK)
	_m(b, 0, 0.1)
	b.tri2(Vector3(0, 0.3, -0.15), Vector3(0, 0.75, 0.35), Vector3(0, 0.28, 0.5), grey)  # dorsal fin
	b.tri2(Vector3(0, 0.75, 0.35), Vector3(0, 0.62, 0.42), Vector3(0, 0.28, 0.5), grey)
	_m(b, 0, 1.0)
	for sd: float in [-1.0, 1.0]:
		b.tri2(Vector3(0, 0.02, 1.2), Vector3(0.55 * sd, 0.0, 1.55), Vector3(0.1 * sd, 0.02, 1.45), grey)
		b.tri2(Vector3(0, 0.02, 1.2), Vector3(0.1 * sd, 0.02, 1.45), Vector3(0, 0.02, 1.4), grey)
	_m(b, 0, 0.0)
	for sd: float in [-1.0, 1.0]:
		b.tri2(Vector3(0.25 * sd, -0.15, -0.55), Vector3(0.62 * sd, -0.38, -0.15), Vector3(0.25 * sd, -0.15, -0.25), grey)


## Humpback whale, ~14 m, tail flukes at +Z (UV2.y = tail weight).
static func whale(b: LifeMeshBuilder) -> void:
	var dark := Color(0.14, 0.17, 0.22, 0.3)
	var light := Color(0.78, 0.80, 0.82, 0.4)
	var prof := [[-7.4, 0.3, 0.3, -0.3], [-7.0, 1.0, 0.7, -0.3], [-6.0, 1.7, 1.25, -0.25], [-4.0, 2.0, 1.7, -0.1],
		[-1.5, 2.0, 1.8, 0.0], [1.0, 1.75, 1.6, 0.0], [3.5, 1.2, 1.15, 0.05], [5.5, 0.6, 0.6, 0.1], [6.8, 0.3, 0.32, 0.1]]
	b.surface(Transform3D.IDENTITY, _body_rows(prof, 14), dark, Callable(),
		func(v: Vector3) -> Vector2: return Vector2(0, clampf((v.z - 1.0) / 6.0, 0.0, 1.0)),
		func(v: Vector3) -> Color:
			# Pale throat with ventral grooves; knobbly head.
			if v.y < -0.8 and v.z < 1.5:
				return light.darkened(0.25) if int(absf(v.x) * 5.0) % 2 == 0 else light
			return dark,
		func(v: Vector3) -> Vector3: return Vector3(v.x, v.y, 0.0))
	for k in 6:
		b.ellipsoid(Transform3D.IDENTITY.translated(Vector3((k % 2 - 0.5) * 0.9, 0.8 + 0.2 * (k % 3), -6.6 + k * 0.5)), Vector3(0.16, 0.12, 0.16), 4, 2, dark)
	_m(b, 0, 0.4)
	b.tri2(Vector3(0, 1.4, 2.4), Vector3(0, 2.0, 3.2), Vector3(0, 1.25, 3.6), dark)  # small dorsal
	_m(b, 0, 1.0)
	for sd: float in [-1.0, 1.0]:
		var rows := [PackedVector3Array([Vector3(0, 0.1, 6.6), Vector3(0, 0.1, 7.6)]),
			PackedVector3Array([Vector3(1.6 * sd, 0.15, 7.2), Vector3(1.5 * sd, 0.15, 8.2)]),
			PackedVector3Array([Vector3(3.0 * sd, 0.25, 8.3), Vector3(2.9 * sd, 0.25, 8.6)])]
		b.sheet(Transform3D.IDENTITY, rows, dark, Callable(), Callable(), light)
	_m(b, 0, 0.0)
	# Long white pectoral fins (flattened tubes).
	for sd: float in [-1.0, 1.0]:
		b.tube(PackedVector3Array([Vector3(1.7 * sd, -0.7, -2.6), Vector3(3.5 * sd, -1.2, -1.6), Vector3(5.6 * sd, -1.6, -0.2)]),
			PackedFloat32Array([0.6, 0.5, 0.15]), 8, light, PackedVector2Array(), Callable(), Vector2(1.0, 0.25))


## Giant sea turtle "Big Shelly", ~20 m. Flippers: UV2.x 1 front / 2 rear, UV2.y weight.
static func turtle(b: LifeMeshBuilder) -> void:
	var skin := Color(0.50, 0.62, 0.46, 0.5)
	var skin_dark := Color(0.30, 0.40, 0.28, 0.5)
	# Scutes: a centre row of 5 and two side rows of 4; colour = plate shade with dark seams.
	var plates: Array[Vector2] = []
	for k in 5:
		plates.append(Vector2(0.0, -5.6 + k * 2.8))
	for sd: float in [-1.0, 1.0]:
		for k in 4:
			plates.append(Vector2(sd * 3.4, -4.4 + k * 2.9))
	var shell_fn := func(v: Vector3) -> Color:
		var q := Vector2(v.x, v.z)
		var d1 := 1e9
		var d2 := 1e9
		var id := 0
		for k in plates.size():
			var dd := q.distance_to(plates[k])
			if dd < d1:
				d2 = d1
				d1 = dd
				id = k
			elif dd < d2:
				d2 = dd
		var seam := smoothstep(0.0, 0.7, d2 - d1)
		var rim := smoothstep(7.2, 8.2, Vector2(v.x * 8.0 / 6.4, v.z).length())
		var base := Color(0.46, 0.36, 0.18).lerp(Color(0.66, 0.52, 0.26), fmod(id * 0.37, 1.0))
		base = base.lerp(Color(0.80, 0.70, 0.45), 0.35 * (1.0 - seam) * 0.0 + 0.25 * smoothstep(1.6, 0.2, d1))
		var c := Color(0.20, 0.15, 0.08).lerp(base, seam).lerp(Color(0.62, 0.55, 0.36), rim)
		c.a = 0.3
		return c
	# Shell: a dome over a square grid mapped onto the oval (even vertex spacing, so the
	# plate pattern stays crisp), rim rolled under.
	var dome: Array = []
	var ng := 22
	for j in ng + 1:
		var row := PackedVector3Array()
		for i in ng + 1:
			var u := float(i) / ng * 2.0 - 1.0
			var v := float(j) / ng * 2.0 - 1.0
			var x := u * sqrt(1.0 - v * v * 0.5)
			var z := v * sqrt(1.0 - u * u * 0.5)
			var rho := minf(Vector2(x, z).length(), 1.0)
			row.append(Vector3(x * 6.4, 2.3 * pow(1.0 - rho * rho, 0.55) - 0.25 * rho, z * 8.2))
		dome.append(row)
	b.surface(Transform3D.IDENTITY, dome, Color.WHITE, Callable(), Callable(), shell_fn, func(_v: Vector3) -> Vector3: return Vector3.UP)
	b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(0, -0.5, 0)), Vector3(6.0, 1.0, 7.6), 16, 5, Color(0.86, 0.80, 0.58, 0.4))  # plastron
	# Neck and head with a beak and eyes.
	b.tube(PackedVector3Array([Vector3(0, 0.0, -6.5), Vector3(0, 0.3, -8.2), Vector3(0, 0.5, -9.3)]), PackedFloat32Array([1.3, 1.05, 0.95]), 10, skin)
	b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(0, 0.6, -10.4)), Vector3(1.35, 1.05, 1.75), 12, 7, skin,
		Callable(), func(v: Vector3) -> Color: return skin_dark if v.y > 0.55 and fmod(absf(v.x * 3.1) + absf(v.z * 2.3), 1.0) < 0.35 else skin)
	b.ellipsoid(Transform3D(Basis(Vector3.RIGHT, 0.3), Vector3(0, 0.2, -11.85)), Vector3(0.55, 0.4, 0.5), 8, 4, Color(0.28, 0.26, 0.2, 0.3))  # beak
	for sd: float in [-1.0, 1.0]:
		b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(1.0 * sd, 1.0, -10.9)), Vector3(0.32, 0.3, 0.3), 7, 4, Color(0.05, 0.04, 0.03, 0.1))
		b.ellipsoid(Transform3D.IDENTITY.translated(Vector3(1.18 * sd, 1.1, -11.0)), Vector3(0.09, 0.09, 0.09), 4, 3, Color(0.95, 0.95, 0.95, 0.1))
	# Flippers: long tapering paddles (front) and short rounded ones (rear).
	for sd: float in [-1.0, 1.0]:
		var front := Transform3D(Basis(Vector3.UP, -0.55 * sd) * Basis(Vector3.BACK, 0.1 * sd), Vector3(5.2 * sd, -0.2, -4.6))
		var fp := PackedVector3Array()
		var fr := PackedFloat32Array()
		var fm := PackedVector2Array()
		for k in 7:
			var t := float(k) / 6.0
			fp.append(front * Vector3(sd * t * 8.0, 0.0, t * t * 2.2))
			fr.append(lerpf(1.3, 0.25, pow(t, 1.3)) * (1.0 + 0.4 * sin(t * PI)))
			fm.append(Vector2(1, 0.1 + 0.9 * t))
		b.tube(fp, fr, 8, skin, fm, func(_k: int, i: int) -> Color: return skin_dark if i < 4 else skin, Vector2(1.0, 0.28))
		var rear := Transform3D(Basis(Vector3.UP, 0.7 * sd), Vector3(4.4 * sd, -0.3, 6.2))
		var rp := PackedVector3Array()
		var rr := PackedFloat32Array()
		var rm := PackedVector2Array()
		for k in 5:
			var t := float(k) / 4.0
			rp.append(rear * Vector3(sd * t * 3.6, 0.0, t * 0.8))
			rr.append(lerpf(1.0, 0.35, t) * (1.0 + 0.5 * sin(t * PI)))
			rm.append(Vector2(2, 0.1 + 0.8 * t))
		b.tube(rp, rr, 8, skin, rm, Callable(), Vector2(1.0, 0.3))
	b.tube(PackedVector3Array([Vector3(0, -0.2, 7.8), Vector3(0, -0.3, 9.2)]), PackedFloat32Array([0.6, 0.1]), 6, skin)  # tail
	_m(b, 0, 0)


## Kraken tentacle (along +Y, arching over towards +X and curling at the tip); UV2.y =
## height fraction. Purple-olive on top, pale underside with sucker rings. Unit height.
static func tentacle(b: LifeMeshBuilder, height: float) -> void:
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	var marks := PackedVector2Array()
	var n := 22
	for k in n:
		var t := float(k) / (n - 1)
		# Rise, arch over (towards +X) and curl the tip in a spiral.
		var arch := smoothstep(0.25, 0.8, t)
		var ang := arch * 2.2 + smoothstep(0.75, 1.0, t) * 2.6
		var r := lerpf(0.55, 0.12, smoothstep(0.7, 1.0, t))
		var x := (1.0 - cos(ang)) * r * height * 0.7
		var y := sin(minf(ang, PI * 0.5)) * 0.0 + (t * 0.95 - arch * 0.25 * (t - 0.25)) * height
		y -= maxf(ang - PI * 0.5, 0.0) * 0.12 * height
		pts.append(Vector3(x, y - 0.1 * height, sin(t * 5.0) * 0.04 * height))
		radii.append(lerpf(height * 0.13, height * 0.01, pow(t, 0.7)))
		marks.append(Vector2(0, t))
	var top := Color(0.40, 0.14, 0.34, 0.25)
	var olive := Color(0.38, 0.34, 0.16, 0.25)
	var pale := Color(0.95, 0.78, 0.74, 0.3)
	var sucker := Color(0.72, 0.42, 0.46, 0.3)
	b.tube(pts, radii, 10, top, marks, func(k: int, i: int) -> Color:
		# Ring side i 1..4 faces +X, the inside of the curl (underside).
		var under := i >= 1 and i <= 4
		if under:
			return sucker if (k % 2 == 0 and i >= 2 and i <= 3) else pale
		return top.lerp(olive, 0.5 + 0.5 * sin(k * 0.9 + i * 1.7)))


## Kraken head: a mottled dome breaking the surface with one big yellow eye (+X side).
static func kraken_head(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var top := Color(0.40, 0.14, 0.34, 0.2)
	b.ellipsoid(xf, Vector3(5.5, 4.0, 6.5), 18, 9, top, Callable(),
		func(v: Vector3) -> Color: return top.lerp(Color(0.38, 0.34, 0.16, 0.2), 0.5 + 0.5 * sin(v.x * 1.3 + v.z * 0.9)))
	b.ellipsoid(xf.translated_local(Vector3(4.6, 1.2, -2.0)), Vector3(1.3, 1.1, 1.3), 10, 6, Color(0.95, 0.80, 0.15, 0.1))
	b.ellipsoid(xf.translated_local(Vector3(5.6, 1.25, -2.2)), Vector3(0.45, 0.85, 0.5), 8, 5, Color(0.02, 0.02, 0.02, 0.05))


# --------------------------------------------------------------- vessels ---

## Simple hull, bow at -Z (kept for tiny boats: rowboats, dinghies).
static func hull(b: LifeMeshBuilder, xf: Transform3D, length: float, beam: float, depth: float, col: Color, deck: Color) -> void:
	smooth_hull(b, xf, {"length": length, "beam": beam, "draft": depth * 0.45, "free": depth * 0.55,
		"col": col, "deck": deck, "transom": 0.55, "open": true,
		"stations": 8, "ring": 4, "kind": 5.0 if col.r > col.b + 0.1 else 7.0})


## Smooth, curved hull, bow at -Z, waterline at y = 0. Options (Dictionary):
##  length, beam, draft (keel depth below the waterline), free (freeboard amidships),
##  bow_rise / stern_rise (sheer), transom (stern width fraction), full (section
##  squareness: 2 round .. 4 boxy), tumble (tumblehome: 0..0.3), col, deck, kind (UV2 mark
##  of the topsides: 7 painted (default), 5 planked), deck_kind, open (no deck: open boat,
##  shows a dark inside), t0 / t1 (build only stations t0..t1: broken wrecks), jag (ragged
##  break edge amplitude), inner (inside colour), stations, ring.
static func smooth_hull(b: LifeMeshBuilder, xf: Transform3D, o: Dictionary) -> void:
	var L: float = o.get("length", 10.0)
	var B: float = o.get("beam", 3.0)
	var dr: float = o.get("draft", 0.6)
	var fb: float = o.get("free", 0.8)
	var bow_rise: float = o.get("bow_rise", 0.35)
	var stern_rise: float = o.get("stern_rise", 0.1)
	var tr: float = o.get("transom", 0.75)
	var full: float = o.get("full", 2.6)
	var tumble: float = o.get("tumble", 0.0)
	var col: Color = o.get("col", WHITE)
	var deck: Color = o.get("deck", Color(0.75, 0.62, 0.45, 0.7))
	var kind: float = o.get("kind", 7.0)
	var deck_kind: float = o.get("deck_kind", 5.0)
	var open: bool = o.get("open", false)
	var t0: float = o.get("t0", 0.0)
	var t1: float = o.get("t1", 1.0)
	var jag: float = o.get("jag", 0.0)
	var inner: Color = o.get("inner", col.darkened(0.55))
	var ns: int = o.get("stations", 16)
	var nr: int = o.get("ring", 7)
	var rows: Array = []
	var gun: Array = []  # [port, starboard] gunwale points per station
	var r := RandomNumberGenerator.new()
	r.seed = int(L * 100.0 + B * 10.0)
	for j in ns + 1:
		var t := lerpf(t0, t1, float(j) / ns)
		var z := -L * 0.5 + t * L
		var w := B * 0.5 * pow(sin(minf(t / 0.6, 1.0) * PI * 0.5), 0.75)
		w *= lerpf(1.0, tr, smoothstep(0.6, 1.0, t))
		w = maxf(w, 0.002)
		var g := fb + bow_rise * pow(1.0 - t, 2.5) * 2.0 + stern_rise * pow(t, 3.0) * 2.0
		var k := -dr * smoothstep(0.0, 0.3, t) * lerpf(1.0, 0.75, smoothstep(0.7, 1.0, t))
		k = minf(k, g - 0.05)
		var row := PackedVector3Array()
		for i in nr * 2 + 1:
			var a := PI * float(i) / (nr * 2)  # 0 port gunwale .. PI/2 keel .. PI starboard
			var ca := cos(a)
			var sa := sin(a)
			var x := -signf(ca) * pow(absf(ca), 2.0 / full) * w
			var yf := pow(sa, 2.0 / full)
			x *= 1.0 - tumble * (1.0 - yf) * (1.0 - yf)
			var y := g - (g - k) * yf
			var zz := z
			if jag > 0.0 and ((j == 0 and t0 > 0.0) or (j == ns and t1 < 1.0)):
				zz += (r.randf() - 0.5) * jag * 2.0
				y = minf(y + (r.randf() - 0.3) * jag, g)
			row.append(Vector3(x, y, zz))
		rows.append(row)
		gun.append([row[0], row[nr * 2]])
	b.mark = Vector2(kind, 0)
	var uvf := func(v: Vector3) -> Vector2:
		var t := clampf((v.z + L * 0.5) / L, 0.0, 1.0)
		var g := fb + bow_rise * pow(1.0 - t, 2.5) * 2.0 + stern_rise * pow(t, 3.0) * 2.0
		return Vector2(g - v.y if kind > 6.5 else v.z, v.y)
	b.surface(xf, rows, col, Callable(), Callable(), Callable(),
		func(v: Vector3) -> Vector3: return Vector3(v.x, (v.y - fb * 0.5) * 0.3, 0.0), uvf)
	# Inside of the shell (visible in open boats and through broken ends).
	b.mark = Vector2(5, 0) if kind == 5.0 else Vector2.ZERO
	if open or t0 > 0.0 or t1 < 1.0:
		b.surface(xf, rows, inner, Callable(), Callable(), Callable(),
			func(v: Vector3) -> Vector3: return -Vector3(v.x, (v.y - fb * 0.5) * 0.3, 0.0), uvf)
	b.mark = Vector2.ZERO
	# Transom.
	if t1 >= 1.0:
		var last: PackedVector3Array = rows[ns]
		var c := xf * Vector3(0, (last[0].y + last[nr].y) * 0.5, last[0].z)
		for i in nr * 2:
			b.tri2(c, xf * last[i], xf * last[i + 1], col.darkened(0.1))
	if not open:
		# Deck, slightly below the gunwale (bulwark), planked along the length.
		b.mark = Vector2(deck_kind, 0)
		var drows: Array = []
		for j in ns + 1:
			var pr: Vector3 = gun[j][0]
			var st: Vector3 = gun[j][1]
			var row := PackedVector3Array()
			for i in 5:
				var q := pr.lerp(st, float(i) / 4.0) - Vector3(0, 0.12, 0)
				q.y += 0.06 * sin(PI * float(i) / 4.0)  # camber
				row.append(q)
			drows.append(row)
		b.surface(xf, drows, deck, func(_v: Vector3) -> Vector3: return Vector3.UP, Callable(), Callable(), Callable(),
			func(v: Vector3) -> Vector2: return Vector2(v.z, v.x + 20.0))
		b.mark = Vector2.ZERO
	else:
		# Thwarts.
		for tt: float in [0.35, 0.65]:
			var j := int(clampf((tt - t0) / maxf(t1 - t0, 0.01), 0.0, 1.0) * ns)
			var pr: Vector3 = gun[j][0]
			var st: Vector3 = gun[j][1]
			var mid := (pr + st) * 0.5 - Vector3(0, fb * 0.45, 0)
			b.box(xf * Transform3D(Basis(), mid), Vector3(absf(st.x - pr.x) * 0.9, 0.06, 0.3), deck)
	# Rub rail along the gunwale.
	for sd in 2:
		var pts := PackedVector3Array()
		var rad := PackedFloat32Array()
		for j in ns + 1:
			pts.append(xf * (gun[j][sd] as Vector3))
			rad.append(clampf(B * 0.018, 0.03, 0.18))
		b.tube(pts, rad, 4, col.darkened(0.35) if kind == 5.0 else Color(0.85, 0.85, 0.85, 0.3))


## Cambered sail: rows from the foot (j = 0) to the head, luff (i = 0) to leech. `luff_a`,
## `luff_b` = tack / head on the mast, `clew` = aft lower corner; `belly` = camber depth
## (m) to local +X (leeward). `head_w` = width at the head (0 = triangle).
static func sail(b: LifeMeshBuilder, xf: Transform3D, tack: Vector3, head: Vector3, clew: Vector3, head_w: float, belly: float,
		col: Color, band := Vector2(-1, -1), band_col := Color.WHITE, keep_fn := Callable()) -> void:
	var nj := 7
	var ni := 5
	var vs: Array[float] = []
	for j in nj + 1:
		vs.append(float(j) / nj)
	if band.x >= 0.0:
		for v: float in [band.x - 0.002, band.x, band.y, band.y + 0.002]:
			vs.append(v)
		vs.sort()
	var rows: Array = []
	var vcol: Array[Color] = []
	for v: float in vs:
		vcol.append(band_col if v >= band.x and v <= band.y else col)
		var lp := tack.lerp(head, v)
		var lp2 := clew.lerp(head + (clew - tack).normalized() * head_w, v)
		var row := PackedVector3Array()
		for i in ni + 1:
			var u := float(i) / ni
			var q := lp.lerp(lp2, u)
			q.x += belly * sin(PI * pow(u, 0.8)) * (1.0 - 0.6 * v)
			row.append(q)
		rows.append(row)
	b.mark = Vector2(6, 0)
	for j in rows.size() - 1:
		for i in ni:
			if keep_fn.is_valid() and not keep_fn.call(i, j):
				continue
			var cell: Array = [PackedVector3Array([rows[j][i], rows[j][i + 1]]), PackedVector3Array([rows[j + 1][i], rows[j + 1][i + 1]])]
			var c0: Color = vcol[j]
			var c1: Color = vcol[j + 1]
			var v0: float = vs[j]
			var v1: float = vs[j + 1]
			var y_mid: float = ((rows[j][i] as Vector3).y + (rows[j + 1][i] as Vector3).y) * 0.5
			b.sheet(xf, cell, col, func(q: Vector3) -> Color: return c0 if q.y < y_mid else c1,
				func(q: Vector3) -> Vector2: return Vector2(float(i) / ni, v0 if q.y < y_mid else v1))
	b.mark = Vector2.ZERO


## Thin line (rope / rigging / rail) between two world points.
static func line(b: LifeMeshBuilder, a: Vector3, c: Vector3, w: float, col: Color) -> void:
	var d := c - a
	if d.length() < 0.01:
		return
	var up := Vector3.UP if absf(d.normalized().dot(Vector3.UP)) < 0.98 else Vector3.RIGHT
	var basis := Basis.looking_at(d.normalized(), up)
	b.box(Transform3D(basis, (a + c) * 0.5 - basis.y * w * 0.5), Vector3(w, w, d.length()), col)


## Small seated / standing crew figure baked into a vessel (shirt colour `c`).
static func crew(b: LifeMeshBuilder, xf: Transform3D, c: Color, seated := false) -> void:
	var skin := Color(0.78, 0.56, 0.40, 0.8)
	var y0 := 0.0 if not seated else -0.45
	if not seated:
		for sx: float in [-0.09, 0.09]:
			b.tube(PackedVector3Array([xf * Vector3(sx, 0.0, 0), xf * Vector3(sx, 0.85, 0)]), PackedFloat32Array([0.06, 0.08]), 5, Color(0.15, 0.22, 0.45, 0.8))
	b.ellipsoid(xf.translated_local(Vector3(0, 1.15 + y0, 0)), Vector3(0.2, 0.32, 0.13), 7, 4, c)
	b.ellipsoid(xf.translated_local(Vector3(0, 1.6 + y0, 0)), Vector3(0.1, 0.12, 0.11), 6, 4, skin)
	b.ellipsoid(xf.translated_local(Vector3(0, 1.66 + y0, 0.02)), Vector3(0.105, 0.08, 0.11), 6, 3, Color(0.2, 0.13, 0.08, 0.9))


static func sailboat(b: LifeMeshBuilder, hull_col: Color, sail_stripe: Color) -> void:
	var I := Transform3D.IDENTITY
	smooth_hull(b, I, {"length": 10.5, "beam": 3.3, "draft": 0.55, "free": 0.95, "bow_rise": 0.25, "stern_rise": 0.05,
		"transom": 0.8, "col": hull_col, "deck": Color(0.72, 0.56, 0.38, 0.7)})
	# Keel fin + rudder.
	b.box(I.translated(Vector3(0, -1.9, -0.2)), Vector3(0.18, 1.5, 1.6), BLACK)
	b.box(I.translated(Vector3(0, -1.3, 4.6)), Vector3(0.1, 1.0, 0.6), BLACK)
	# Coachroof with dark windows, cockpit coaming.
	var roof := Color(0.95, 0.95, 0.93, 0.35)
	b.ellipsoid(I.translated(Vector3(0, 1.0, -0.4)), Vector3(1.15, 0.45, 2.4), 12, 5, roof)
	for sx: float in [-1.0, 1.0]:
		b.box(Transform3D(Basis(Vector3.BACK, 0.35 * sx), Vector3(0.98 * sx, 1.08, -0.4)), Vector3(0.03, 0.18, 2.4), GLASS)
	b.box(I.translated(Vector3(0, 0.85, 2.8)), Vector3(2.4, 0.3, 2.6), Color(0.65, 0.5, 0.33, 0.8))
	# Stanchions and lifelines.
	var steel := Color(0.85, 0.86, 0.88, 0.2)
	for sx: float in [-1.0, 1.0]:
		var prev := Vector3.ZERO
		for k in 5:
			var z := -3.4 + k * 1.9
			var x := sx * (1.35 if k > 0 else 1.0)
			var bot := Vector3(x, 1.0, z)
			var top := bot + Vector3(0, 0.65, 0)
			line(b, bot, top, 0.04, steel)
			if k > 0:
				line(b, prev, top, 0.025, steel)
			prev = top
	# Mast, boom, sails (main with a coloured band, genoa).
	var mast := Vector3(0, 1.2, -1.3)
	b.cylinder(Transform3D(Basis(), mast), 0.1, 0.07, 0.0, 13.0, 6, Color(0.85, 0.86, 0.88, 0.25), false)
	b.tube(PackedVector3Array([mast + Vector3(0, 1.0, 0), mast + Vector3(0, 1.1, 4.6)]), PackedFloat32Array([0.08, 0.07]), 5, steel)
	sail(b, I, mast + Vector3(0.12, 1.15, 0.1), mast + Vector3(0.12, 12.8, 0.05), mast + Vector3(0.12, 1.2, 4.5), 0.25, 0.55, SAIL,
		Vector2(0.14, 0.24), sail_stripe)
	sail(b, I, Vector3(0, 1.3, -5.0), mast + Vector3(0.05, 11.3, -0.05), mast + Vector3(0.4, 0.9, 1.6), 0.0, 0.5, SAIL)
	line(b, Vector3(0, 1.3, -5.0), mast + Vector3(0, 12.6, 0), 0.03, steel)  # forestay
	line(b, mast + Vector3(0, 12.6, 0), Vector3(0, 1.4, 5.0), 0.03, steel)  # backstay
	for sx: float in [-1.0, 1.0]:
		line(b, mast + Vector3(0, 11.0, 0), Vector3(1.4 * sx, 1.0, -1.1), 0.03, steel)
	crew(b, Transform3D(Basis(Vector3.UP, 0.3), Vector3(-0.7, 0.6, 3.2)), Color(0.95, 0.3, 0.2, 0.8), true)
	crew(b, Transform3D(Basis(Vector3.UP, -0.5), Vector3(0.7, 0.6, 3.8)), Color(0.2, 0.5, 0.9, 0.8), true)


static func catamaran(b: LifeMeshBuilder) -> void:
	var I := Transform3D.IDENTITY
	var white := Color(0.97, 0.97, 0.96, 0.3)
	for sx: float in [-1.0, 1.0]:
		smooth_hull(b, I.translated(Vector3(2.7 * sx, 0, 0)), {"length": 12.5, "beam": 1.7, "draft": 0.5, "free": 1.1,
			"bow_rise": 0.2, "stern_rise": 0.0, "transom": 0.7, "full": 3.0, "col": white, "deck": white, "deck_kind": 0.0})
	# Bridge deck + saloon with wrap-around dark windows and a hardtop.
	b.box(I.translated(Vector3(0, 0.9, 1.2)), Vector3(5.6, 0.35, 7.0), white)
	b.ellipsoid(I.translated(Vector3(0, 1.25, 1.5)), Vector3(2.0, 1.1, 2.4), 14, 5, white,
		Callable(), func(v: Vector3) -> Color: return Color(0.12, 0.17, 0.22, 0.08) if v.y > 0.15 and v.y < 0.75 else white)
	b.box(I.translated(Vector3(0, 2.4, 2.0)), Vector3(4.6, 0.12, 4.6), white)
	for p: Vector2 in [Vector2(-2.1, 4.1), Vector2(2.1, 4.1)]:
		b.box(I.translated(Vector3(p.x, 1.05, p.y)), Vector3(0.08, 1.4, 0.08), white)
	# Trampoline net.
	b.box(I.translated(Vector3(0, 0.95, -3.8)), Vector3(4.6, 0.04, 3.6), Color(0.12, 0.14, 0.18, 0.9))
	var steel := Color(0.85, 0.86, 0.88, 0.25)
	var mast := Vector3(0, 1.2, -1.3)
	b.cylinder(Transform3D(Basis(), mast), 0.12, 0.08, 0.0, 15.0, 6, steel, false)
	b.tube(PackedVector3Array([mast + Vector3(0, 1.3, 0), mast + Vector3(0, 1.4, 5.2)]), PackedFloat32Array([0.09, 0.08]), 5, steel)
	sail(b, I, mast + Vector3(0.12, 1.45, 0.1), mast + Vector3(0.12, 14.8, 0.05), mast + Vector3(0.12, 1.5, 5.1), 0.9, 0.6, SAIL)
	sail(b, I, Vector3(0, 1.3, -6.0), mast + Vector3(0.05, 12.8, -0.05), mast + Vector3(0.5, 1.1, 1.8), 0.0, 0.6, Color(0.2, 0.7, 0.85, 0.85))
	line(b, Vector3(-2.7, 1.2, -6.0), mast + Vector3(0, 14.5, 0), 0.03, steel)
	line(b, Vector3(2.7, 1.2, -6.0), mast + Vector3(0, 14.5, 0), 0.03, steel)
	for sx: float in [-1.0, 1.0]:
		line(b, mast + Vector3(0, 13.0, 0), Vector3(2.8 * sx, 1.2, 0.0), 0.03, steel)
	# Passengers sunbathing on the net and on the foredeck.
	var cols := [Color(0.95, 0.3, 0.4, 0.8), Color(0.98, 0.85, 0.2, 0.8), Color(0.3, 0.8, 0.6, 0.8)]
	for i in 3:
		var x := -1.6 + i * 1.6
		b.ellipsoid(I.translated(Vector3(x, 1.05, -3.6)), Vector3(0.22, 0.12, 0.8), 6, 3, cols[i])
		b.ellipsoid(I.translated(Vector3(x, 1.08, -4.55)), Vector3(0.1, 0.1, 0.11), 5, 3, Color(0.8, 0.6, 0.45, 0.8))
	crew(b, Transform3D(Basis(), Vector3(0.6, 1.07, 3.9)), Color(0.97, 0.97, 0.95, 0.8))


static func speedboat(b: LifeMeshBuilder) -> void:
	var I := Transform3D.IDENTITY
	var white := Color(0.97, 0.97, 0.97, 0.2)
	smooth_hull(b, I, {"length": 7.8, "beam": 2.6, "draft": 0.55, "free": 0.75, "bow_rise": 0.35, "stern_rise": 0.0,
		"transom": 0.85, "full": 2.2, "col": white, "deck": Color(0.85, 0.80, 0.72, 0.6), "deck_kind": 0.0})
	# Racing stripes, windshield, seats, outboard.
	for sx: float in [-1.0, 1.0]:
		b.box(Transform3D(Basis(Vector3.UP, 0.04 * sx), Vector3(1.22 * sx, 0.55, -0.8)), Vector3(0.04, 0.16, 4.8), Color(0.85, 0.12, 0.12, 0.3))
	b.ellipsoid(I.translated(Vector3(0, 0.95, -1.2)), Vector3(1.1, 0.35, 0.35), 10, 4, GLASS)
	b.box(I.translated(Vector3(0, 0.7, 0.6)), Vector3(1.9, 0.45, 1.0), Color(0.8, 0.15, 0.15, 0.6))
	b.box(I.translated(Vector3(0, 0.7, 2.3)), Vector3(2.0, 0.45, 0.9), Color(0.8, 0.15, 0.15, 0.6))
	b.box(I.translated(Vector3(0, -0.3, 4.05)), Vector3(0.55, 1.3, 0.55), BLACK)  # outboard
	b.box(I.translated(Vector3(0, 0.9, 4.05)), Vector3(0.7, 0.55, 0.8), Color(0.12, 0.12, 0.14, 0.3))
	crew(b, Transform3D(Basis(), Vector3(0.45, 0.65, 0.55)), Color(0.98, 0.98, 0.98, 0.8), true)
	crew(b, Transform3D(Basis(), Vector3(-0.5, 0.65, 2.3)), Color(0.98, 0.75, 0.2, 0.8), true)


## Water-skier behind the speedboat (origin at the skier, rope towards -Z).
static func skier(b: LifeMeshBuilder, rope_len: float) -> void:
	var I := Transform3D.IDENTITY
	for sx: float in [-0.25, 0.25]:
		b.ellipsoid(I.translated(Vector3(sx, 0.0, 0.1)), Vector3(0.1, 0.03, 0.85), 6, 2, Color(0.98, 0.85, 0.15, 0.4))
	var lean := Transform3D(Basis(Vector3.RIGHT, 0.35), Vector3(0, 0.05, 0.2))
	for sx: float in [-0.12, 0.12]:
		b.tube(PackedVector3Array([lean * Vector3(sx, 0.0, 0), lean * Vector3(sx * 0.8, 0.45, -0.15), lean * Vector3(sx * 0.7, 0.9, 0)]),
			PackedFloat32Array([0.06, 0.07, 0.09]), 5, Color(0.1, 0.1, 0.12, 0.6))
	b.ellipsoid(lean.translated_local(Vector3(0, 1.2, 0)), Vector3(0.21, 0.33, 0.14), 7, 4, Color(1.0, 0.45, 0.1, 0.7))
	b.ellipsoid(lean.translated_local(Vector3(0, 1.68, 0)), Vector3(0.1, 0.12, 0.11), 6, 4, Color(0.85, 0.65, 0.5, 0.8))
	for sx: float in [-0.18, 0.18]:
		line(b, lean * Vector3(sx, 1.42, 0), Vector3(sx * 0.5, 1.05, -0.6), 0.07, Color(0.85, 0.65, 0.5, 0.8))
	b.box(Transform3D(Basis(), Vector3(0, 1.05, -0.6)), Vector3(0.6, 0.06, 0.06), BLACK)  # handle
	b.box(Transform3D(Basis(), Vector3(0, 1.05, -0.6 - rope_len * 0.5)), Vector3(0.03, 0.03, rope_len), ROPE)


static func fishing_boat(b: LifeMeshBuilder) -> void:
	var I := Transform3D.IDENTITY
	smooth_hull(b, I, {"length": 11.5, "beam": 3.8, "draft": 0.9, "free": 1.2, "bow_rise": 0.55, "stern_rise": 0.1,
		"transom": 0.8, "full": 2.4, "col": Color(0.15, 0.35, 0.62, 0.5), "deck": Color(0.75, 0.68, 0.55, 0.8), "deck_kind": 0.0})
	b.box(I.translated(Vector3(0, 1.1, -0.8)), Vector3(2.6, 2.2, 3.0), WHITE)
	for sx: float in [-1.0, 1.0]:
		b.box(I.translated(Vector3(1.31 * sx, 2.4, -0.8)), Vector3(0.04, 0.6, 2.4), GLASS)
	b.box(I.translated(Vector3(0, 2.4, -2.31)), Vector3(2.3, 0.6, 0.04), GLASS)
	b.box(I.translated(Vector3(0, 3.3, -0.8)), Vector3(2.9, 0.15, 3.3), Color(0.85, 0.2, 0.15, 0.6))
	b.cylinder(I.translated(Vector3(0, 3.4, -0.4)), 0.05, 0.04, 0.0, 2.0, 4, Color(0.8, 0.8, 0.8, 0.5), false)
	b.cylinder(I.translated(Vector3(0, 1.1, 2.6)), 0.09, 0.06, 0.0, 6.5, 5, Color(0.8, 0.8, 0.8, 0.5), false)
	# Outrigger poles with lines trailing aft, a net drum, buoys.
	var steel := Color(0.8, 0.8, 0.8, 0.5)
	for sx: float in [-1.0, 1.0]:
		var base := Vector3(1.6 * sx, 1.4, 1.2)
		var tip := Vector3(6.5 * sx, 6.5, 2.2)
		line(b, base, tip, 0.1, steel)
		line(b, tip, Vector3(0, 7.4, 2.6), 0.03, steel)
		line(b, tip, Vector3(7.0 * sx, 0.0, 9.0), 0.03, steel)
	b.cylinder(Transform3D(Basis(Vector3.BACK, PI * 0.5), Vector3(-0.9, 1.6, 3.6)), 0.55, 0.55, -0.9, 0.9, 10, Color(0.2, 0.5, 0.3, 0.8))
	for k in 3:
		b.ellipsoid(I.translated(Vector3(-1.4 + k * 1.4, 1.35, 4.9)), Vector3(0.25, 0.25, 0.25), 6, 4, Color(1.0, 0.45, 0.1, 0.5))
	for p: Vector3 in [Vector3(0.9, 0.6, 3.2), Vector3(-0.2, 0.6, 4.4)]:
		crew(b, Transform3D(Basis(), p), Color(0.95, 0.7, 0.1, 0.8))


## Wake: strip trailing behind the stern (+Z), widening. UV.x across, UV.y along.
static func wake_mesh(length: float, w0: float, w1: float, segs: int) -> ArrayMesh:
	var verts := PackedVector3Array()
	var uvs := PackedVector2Array()
	var idx := PackedInt32Array()
	for k in segs + 1:
		var t := float(k) / segs
		var w := lerpf(w0, w1, pow(t, 0.85))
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
	b.cylinder(xf, 0.035, 0.03, -0.3, 2.35, 5, Color(0.92, 0.92, 0.9, 0.4), false)
	var n := 8
	var rows: Array = []
	for j in 4:
		var t := float(j) / 3.0
		var row := PackedVector3Array()
		for i in n * 2 + 1:
			var a := TAU * float(i) / (n * 2)
			var rib := absf(fmod(float(i), 2.0) - 0.0) < 0.5
			var r := t * (1.45 if rib else 1.35)
			var y := 2.62 - 0.55 * pow(t, 1.5) - (0.0 if rib else 0.04 * t)
			row.append(Vector3(cos(a) * r, y, sin(a) * r))
		rows.append(row)
	b.mark = Vector2(6, 0)
	b.surface(xf, rows, c1, Callable(), Callable(), func(v: Vector3) -> Color:
		var a := fposmod(atan2(v.z, v.x), TAU)
		return c1 if int(a / (TAU / n)) % 2 == 0 else c2, func(_v: Vector3) -> Vector3: return Vector3.UP)
	b.surface(xf, rows, c1.darkened(0.3), Callable(), Callable(), func(v: Vector3) -> Color:
		var a := fposmod(atan2(v.z, v.x), TAU)
		return (c1 if int(a / (TAU / n)) % 2 == 0 else c2).darkened(0.25), func(_v: Vector3) -> Vector3: return Vector3.DOWN)
	b.mark = Vector2.ZERO
	b.ellipsoid(xf.translated_local(Vector3(0, 2.66, 0)), Vector3(0.06, 0.06, 0.06), 4, 2, Color(0.9, 0.9, 0.9, 0.4))


static func towel(b: LifeMeshBuilder, xf: Transform3D, col: Color) -> void:
	b.mark = Vector2(6, 0)
	var rows: Array = []
	for j in 4:
		var row := PackedVector3Array()
		for i in 3:
			row.append(Vector3(-0.45 + i * 0.45, 0.02 + 0.015 * sin(j * 2.1 + i), -0.95 + j * 0.633))
		rows.append(row)
	b.surface(xf, rows, col, func(_v: Vector3) -> Vector3: return Vector3.UP, Callable(),
		func(v: Vector3) -> Color: return Color(0.97, 0.97, 0.95, 0.9) if absf(v.z) > 0.6 and absf(v.z) < 0.75 else col)
	b.mark = Vector2.ZERO


static func lounger(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var w := Color(0.97, 0.97, 0.95, 0.5)
	var cush := Color(0.20, 0.55, 0.75, 0.8)
	# Tubular frame + cushion with a raised back rest.
	for sx: float in [-0.32, 0.32]:
		b.tube(PackedVector3Array([xf * Vector3(sx, 0.0, 0.95), xf * Vector3(sx, 0.32, 0.9), xf * Vector3(sx, 0.32, -0.35),
			xf * Vector3(sx, 0.85, -0.95), xf * Vector3(sx, 0.0, -0.75)]), PackedFloat32Array([0.025, 0.025, 0.025, 0.025, 0.025]), 4, w)
	var rows: Array = []
	for k in 6:
		var t := float(k) / 5.0
		var p := Vector3(0, 0.36, 0.9).lerp(Vector3(0, 0.36, -0.3), minf(t / 0.65, 1.0))
		if t > 0.65:
			p = Vector3(0, 0.36, -0.3).lerp(Vector3(0, 0.88, -0.92), (t - 0.65) / 0.35)
		rows.append(PackedVector3Array([xf * (p + Vector3(-0.3, 0, 0)), xf * (p + Vector3(0, 0.03, 0)), xf * (p + Vector3(0.3, 0, 0))]))
	b.surface(Transform3D.IDENTITY, rows, cush, Callable(), Callable(), Callable(), func(_v: Vector3) -> Vector3: return xf.basis * Vector3(0, 1, 0.3))
	b.box(xf.translated_local(Vector3(0, 0.3, 0.3)), Vector3(0.62, 0.05, 1.3), cush.darkened(0.3))


## Palm (for cays / props), leaning along xf's -Z: curved ringed trunk, coconuts and
## arching, drooping fronds made of leaflet sheets.
static func palm(b: LifeMeshBuilder, xf: Transform3D, h: float) -> void:
	var trunk := Color(0.55, 0.45, 0.33, 0.95)
	var leaf := Color(0.28, 0.52, 0.16, 0.9)
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	for k in 7:
		var t := k / 6.0
		pts.append(xf * Vector3(0, t * h, -t * t * h * 0.25))
		radii.append(lerpf(0.3, 0.17, t))
	b.tube(pts, radii, 6, trunk, PackedVector2Array(), func(k: int, _i: int) -> Color: return trunk.darkened(0.12 if k % 2 == 0 else 0.0))
	var top := pts[pts.size() - 1]
	var r := RandomNumberGenerator.new()
	r.seed = int(absf(top.x * 13.0 + top.z * 7.0))
	for i in 9:
		var a := TAU * i / 9.0 + r.randf() * 0.3
		var d := Vector3(cos(a), 0, sin(a))
		var side := d.cross(Vector3.UP).normalized()
		var rows: Array = []
		var lift := r.randf_range(0.1, 0.45)
		for k in 6:
			var t := float(k) / 5.0
			var c := top + d * h * 0.5 * t + Vector3(0, h * (lift * t - 0.55 * t * t), 0)
			var wdt := h * 0.11 * sin(PI * minf(t * 1.2, 1.0)) + 0.05
			rows.append(PackedVector3Array([c + side * wdt - Vector3(0, wdt * 0.35, 0), c, c - side * wdt - Vector3(0, wdt * 0.35, 0)]))
		b.mark = Vector2(10, 0)
		b.sheet(Transform3D.IDENTITY, rows, leaf.lightened(r.randf() * 0.1))
		b.mark = Vector2.ZERO
	for k in 4:
		b.ellipsoid(Transform3D(Basis(), top + Vector3(cos(k * 1.7) * 0.3, -0.35, sin(k * 1.7) * 0.3)), Vector3(0.18, 0.2, 0.18), 5, 3, Color(0.42, 0.32, 0.14, 0.9))


## Tree fern (falls gorge): slim dark trunk and a crown of arching, finely divided fronds.
static func tree_fern(b: LifeMeshBuilder, xf: Transform3D, h: float, seed_v: int) -> void:
	var r := RandomNumberGenerator.new()
	r.seed = seed_v
	var trunk := Color(0.24, 0.18, 0.12, 0.95)
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	var bend := Vector3(r.randf_range(-0.6, 0.6), 0, r.randf_range(-0.6, 0.6))
	for k in 5:
		var t := k / 4.0
		pts.append(xf * (Vector3(0, t * h, 0) + bend * t * t))
		radii.append(lerpf(0.22, 0.15, t))
	b.tube(pts, radii, 5, trunk)
	var top := pts[4]
	var green := Color(0.24, 0.50, 0.14, 0.9)
	b.mark = Vector2(10, 0)
	for i in 10:
		var a := TAU * i / 10.0 + r.randf() * 0.4
		var d := Vector3(cos(a), 0, sin(a))
		var side := d.cross(Vector3.UP).normalized()
		var rows: Array = []
		var L := r.randf_range(2.6, 3.6)
		for k in 6:
			var t := float(k) / 5.0
			var c := top + d * L * t + Vector3(0, L * (0.45 * t - 0.7 * t * t), 0)
			var wdt := 0.55 * sin(PI * minf(t * 1.1 + 0.1, 1.0))
			rows.append(PackedVector3Array([c + side * wdt - Vector3(0, 0.12, 0), c, c - side * wdt - Vector3(0, 0.12, 0)]))
		b.sheet(Transform3D.IDENTITY, rows, green.lightened(r.randf() * 0.15))
	# Fiddleheads in the middle.
	b.mark = Vector2.ZERO
	b.ellipsoid(Transform3D(Basis(), top + Vector3(0, 0.25, 0)), Vector3(0.25, 0.3, 0.25), 6, 3, Color(0.45, 0.55, 0.2, 0.9))


## Heliconia clump: big paddle leaves on stalks and hanging zig-zag lobster-claw bracts.
static func heliconia(b: LifeMeshBuilder, xf: Transform3D, h: float, seed_v: int) -> void:
	var r := RandomNumberGenerator.new()
	r.seed = seed_v
	var green := Color(0.20, 0.46, 0.12, 0.85)
	var bract_cols := [Color(0.92, 0.12, 0.10, 0.6), Color(0.98, 0.55, 0.08, 0.6), Color(0.95, 0.2, 0.45, 0.6)]
	for i in 6:
		var a := TAU * i / 6.0 + r.randf() * 0.5
		var d := Vector3(cos(a), 0, sin(a))
		var side := d.cross(Vector3.UP).normalized()
		var base := xf * (d * 0.2)
		var stalk_top := base + Vector3(0, h * r.randf_range(0.55, 0.8), 0) + d * h * 0.15
		line(b, base, stalk_top, 0.06, green.darkened(0.2))
		var rows: Array = []
		var L := h * r.randf_range(0.5, 0.75)
		for k in 5:
			var t := float(k) / 4.0
			var c := stalk_top + d * L * 0.6 * t + Vector3(0, L * (0.8 * t - 0.5 * t * t), 0)
			var wdt := L * 0.2 * sin(PI * t) + 0.02
			rows.append(PackedVector3Array([c + side * wdt, c + Vector3(0, 0.03, 0), c - side * wdt]))
		b.mark = Vector2(10, 0)
		b.sheet(Transform3D.IDENTITY, rows, green.lightened(r.randf() * 0.12))
		b.mark = Vector2.ZERO
	for k in 2:
		var bc: Color = bract_cols[(seed_v + k) % 3]
		var top := xf * Vector3(r.randf_range(-0.3, 0.3), h * 0.75, r.randf_range(-0.3, 0.3))
		for j in 5:
			var p := top - Vector3(0, j * 0.22 * h * 0.25, 0)
			var s := 1.0 if j % 2 == 0 else -1.0
			b.ellipsoid(Transform3D(Basis(Vector3.BACK, 0.9 * s), p + Vector3(s * 0.12, 0, 0)), Vector3(0.22, 0.07, 0.07) * h * 0.6, 5, 3, bc)
		b.ellipsoid(Transform3D(Basis(), top + Vector3(0, 0.05, 0)), Vector3(0.03, 0.12, 0.03) * h, 4, 2, Color(0.3, 0.45, 0.15, 0.8))


## Hexagonal basalt column (dark rock with column seams), base centre at xf, height h.
static func basalt_column(b: LifeMeshBuilder, xf: Transform3D, r: float, h: float, id: int) -> void:
	var tones := [Color(0.20, 0.19, 0.20, 0.7), Color(0.25, 0.23, 0.21, 0.7), Color(0.17, 0.18, 0.19, 0.7), Color(0.27, 0.26, 0.25, 0.75)]
	var rock: Color = tones[(id * 7 + id / 3) % 4]
	b.mark = Vector2(9, 0)
	for i in 6:
		var a0 := TAU * i / 6.0
		var a1 := TAU * (i + 1) / 6.0
		var p00 := xf * Vector3(cos(a0) * r, 0, sin(a0) * r)
		var p10 := xf * Vector3(cos(a1) * r, 0, sin(a1) * r)
		var p01 := xf * Vector3(cos(a0) * r, h, sin(a0) * r)
		var p11 := xf * Vector3(cos(a1) * r, h, sin(a1) * r)
		var u := float(id * 6 + i)
		b.tri(p00, p10, p11, rock, Vector2(u, 0), Vector2(u + 1.0, 0), Vector2(u + 1.0, h))
		b.tri(p00, p11, p01, rock, Vector2(u, 0), Vector2(u + 1.0, h), Vector2(u, h))
		b.tri(xf * Vector3(0, h, 0), p01, p11, rock, Vector2(u + 0.5, h), Vector2(u + 0.5, h), Vector2(u + 0.5, h))
	b.mark = Vector2.ZERO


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

## 17th-century galleon, bow -Z, ~28 m, waterline at y = 0 of `xf`. `wrecked` builds the
## broken, half-sunk "Santa Maria" (two pieces, one leaning mast with sail rags).
static func galleon(b: LifeMeshBuilder, xf: Transform3D, wrecked: bool) -> void:
	if wrecked:
		galleon_wreck(b, xf)
		return
	var hullc := Color(0.30, 0.20, 0.13, 0.9)
	var deck := Color(0.62, 0.48, 0.32, 0.9)
	_galleon_hull(b, xf, hullc, deck, 0.0, 1.0, 0.0)
	_galleon_castles(b, xf, hullc, deck, true, true, false)


static func _galleon_opts(hullc: Color, deck: Color, t0: float, t1: float, jag: float) -> Dictionary:
	return {"length": 28.0, "beam": 8.0, "draft": 2.6, "free": 2.4, "bow_rise": 1.1, "stern_rise": 1.4,
		"transom": 0.62, "full": 2.3, "tumble": 0.28, "col": hullc, "deck": deck, "kind": 5.0, "deck_kind": 5.0,
		"t0": t0, "t1": t1, "jag": jag, "inner": hullc.darkened(0.5), "stations": 18, "ring": 8}


static func _galleon_hull(b: LifeMeshBuilder, xf: Transform3D, hullc: Color, deck: Color, t0: float, t1: float, jag: float) -> void:
	smooth_hull(b, xf, _galleon_opts(hullc, deck, t0, t1, jag))
	var trim := Color(0.80, 0.62, 0.22, 0.5)
	# Wales (thick dark planks) and gun ports with lids, gilded rail.
	for sd: float in [-1.0, 1.0]:
		for k in 7:
			var t := 0.22 + k * 0.085
			if t < t0 or t > t1:
				continue
			var z := -14.0 + t * 28.0
			var w := 4.0 * pow(sin(minf(t / 0.6, 1.0) * PI * 0.5), 0.75) * lerpf(1.0, 0.62, smoothstep(0.6, 1.0, t))
			b.box(xf * Transform3D(Basis(), Vector3(sd * (w * 0.9 + 0.05), 1.2, z)), Vector3(0.12, 0.7, 0.8), BLACK)
			b.box(xf * Transform3D(Basis(Vector3.BACK, -0.6 * sd), Vector3(sd * (w * 0.9 + 0.25), 1.95, z)), Vector3(0.1, 0.55, 0.8), Color(0.55, 0.12, 0.08, 0.8))
	b.mark = Vector2(3, 0)
	for sd in 2:
		var pts := PackedVector3Array()
		var rad := PackedFloat32Array()
		for k in 12:
			var t := lerpf(maxf(t0, 0.08), minf(t1, 0.95), k / 11.0)
			var z := -14.0 + t * 28.0
			var w := 4.0 * pow(sin(minf(t / 0.6, 1.0) * PI * 0.5), 0.75) * lerpf(1.0, 0.62, smoothstep(0.6, 1.0, t))
			var g := 2.4 + 1.1 * pow(1.0 - t, 2.5) * 2.0 + 1.4 * pow(t, 3.0) * 2.0
			pts.append(xf * Vector3((w * 0.74) * (1.0 if sd == 1 else -1.0), g - 0.9, z))
			rad.append(0.12)
		b.tube(pts, rad, 4, trim)
	b.mark = Vector2.ZERO


static func _galleon_castles(b: LifeMeshBuilder, xf: Transform3D, hullc: Color, deck: Color, fore: bool, aft: bool, broken: bool) -> void:
	var trim := Color(0.80, 0.62, 0.22, 0.5)
	if aft:
		# Stern castle: two stepped decks, windows (lit at night), gilded stern gallery.
		b.box(xf.translated_local(Vector3(0, 4.2, 10.0)), Vector3(5.6, 2.6, 7.0), hullc)
		b.box(xf.translated_local(Vector3(0, 6.8, 11.0)), Vector3(4.8, 2.0, 4.8), hullc)
		b.box(xf.translated_local(Vector3(0, 6.75, 10.0)), Vector3(5.8, 0.15, 7.2), deck)
		b.box(xf.translated_local(Vector3(0, 8.75, 11.0)), Vector3(5.0, 0.15, 5.0), deck)
		for sd: float in [-1.0, 1.0]:
			for k in 4:
				b.box(xf.translated_local(Vector3(sd * 2.25, 7.3 + 0.9, 9.2 + k * 1.1)), Vector3(0.08, 1.0, 0.12), deck)
		b.mark = Vector2(1, 0) if not broken else Vector2.ZERO
		for k in 4:
			b.box(xf.translated_local(Vector3(-1.8 + k * 1.2, 5.0, 13.52)), Vector3(0.6, 0.9, 0.05), Color(1.0, 0.8, 0.45, 0.3) if not broken else BLACK)
		b.mark = Vector2(3, 0)
		b.box(xf.translated_local(Vector3(0, 6.2, 13.55)), Vector3(5.2, 0.25, 0.1), trim)
		b.box(xf.translated_local(Vector3(0, 4.15, 13.55)), Vector3(5.0, 0.2, 0.1), trim)
		b.mark = Vector2.ZERO
		if not broken:
			b.cylinder(xf.translated_local(Vector3(0, 8.9, 13.2)), 0.25, 0.32, 0.0, 1.1, 8, Color(1.0, 0.85, 0.4, 0.3))  # stern lantern
	if fore:
		b.box(xf.translated_local(Vector3(0, 3.9, -9.2)), Vector3(4.6, 1.8, 4.2), hullc)
		b.box(xf.translated_local(Vector3(0, 5.7, -9.2)), Vector3(4.8, 0.15, 4.4), deck)
		# Beakhead + bowsprit.
		b.tube(PackedVector3Array([xf * Vector3(0, 4.6, -12.5), xf * Vector3(0, 6.5, -17.0), xf * Vector3(0, 8.6, -21.5)]),
			PackedFloat32Array([0.38, 0.3, 0.18]), 6, DARK_WOOD)
		b.ellipsoid(xf.translated_local(Vector3(0, 3.0, -14.9)), Vector3(0.5, 1.0, 1.4), 6, 4, trim)  # figurehead


## Masts, yards, cambered square sails, shrouds and stays. `sail_col` black for pirates.
static func galleon_rig(b: LifeMeshBuilder, xf: Transform3D, sail_col := Color(0.92, 0.86, 0.72, 0.95), skull := false) -> void:
	var rope := Color(0.16, 0.13, 0.10, 0.9)
	var masts := [[-6.0, 23.0, 1.0], [2.0, 27.0, 1.15], [10.5, 17.0, 0.75]]
	for mi in masts.size():
		var m: Array = masts[mi]
		var z: float = m[0]
		var h: float = m[1]
		var sc: float = m[2]
		var foot := xf * Vector3(0, 2.0, z)
		var top := xf * Vector3(0, 2.0 + h, z)
		b.tube(PackedVector3Array([foot, foot.lerp(top, 0.5), top]), PackedFloat32Array([0.42 * sc, 0.33 * sc, 0.18 * sc]), 7, DARK_WOOD)
		# Fighting top.
		b.cylinder(xf.translated_local(Vector3(0, 2.0 + h * 0.62, z)), 1.2 * sc, 1.2 * sc, 0.0, 0.35, 8, DARK_WOOD)
		var nsails := 2 if mi != 2 else 1
		for k in nsails:
			var y0 := 2.0 + 4.0 + k * h * 0.4
			var y1 := y0 + h * 0.34
			var wd := (11.0 - k * 3.2) * sc
			b.tube(PackedVector3Array([xf * Vector3(-wd * 0.55, y1 + 0.3, z - 0.4), xf * Vector3(0, y1 + 0.35, z - 0.45), xf * Vector3(wd * 0.55, y1 + 0.3, z - 0.4)]),
				PackedFloat32Array([0.12, 0.2, 0.12]), 5, DARK_WOOD)  # yard
			var tl := Vector3(-wd * 0.5, y1, z - 0.5)
			var tr := Vector3(wd * 0.5, y1, z - 0.5)
			var bl := Vector3(-wd * 0.55, y0, z - 0.5)
			var cf := Callable()
			if skull and mi == 1 and k == 0:
				cf = func(q: Vector3) -> Color:
					var u := (q.x + wd * 0.5) / wd
					var v := 1.0 - (q.y - y0) / (y1 - y0)
					return Color(0.92, 0.92, 0.88, 0.9) if _skull_px(u, v) else sail_col
			_square_sail(b, xf, bl, tl, tr, -1.6 * sc, sail_col, cf)
			# Shrouds down to the channels on both sides.
		for sd: float in [-1.0, 1.0]:
			for k in 3:
				b.mark = Vector2.ZERO
				line(b, xf * Vector3(sd * 0.3, 2.0 + h * 0.62, z), xf * Vector3(sd * 3.9, 2.6, z - 1.2 + k * 1.2), 0.07, rope)
	# Stays between the mast heads and to the bowsprit.
	line(b, xf * Vector3(0, 2.0 + 23.0, -6.0), xf * Vector3(0, 8.4, -21.3), 0.07, rope)
	line(b, xf * Vector3(0, 2.0 + 27.0, 2.0), xf * Vector3(0, 2.0 + 23.0 * 0.62, -6.0), 0.07, rope)
	line(b, xf * Vector3(0, 2.0 + 17.0, 10.5), xf * Vector3(0, 2.0 + 27.0 * 0.62, 2.0), 0.07, rope)


static func _skull_px(u: float, v: float) -> bool:
	var img := ["............", "....####....", "...######...", "...#.##.#...", "...######...", "....#..#....",
		"..#......#..", "...##..##...", ".....##.....", "...##..##...", "..#......#..", "............"]
	var x := clampi(int(u * 12.0), 0, 11)
	var y := clampi(int(v * 12.0), 0, 11)
	return (img[y] as String)[x] == "#"


## Square sail hanging from a yard (top edge tl-tr), bellied forward by `belly` along z.
static func _square_sail(b: LifeMeshBuilder, xf: Transform3D, bl: Vector3, tl: Vector3, tr: Vector3, belly: float, col: Color,
		col_fn := Callable(), keep_fn := Callable()) -> void:
	var rows: Array = []
	var nj := 8
	var ni := 8
	var down := bl - tl
	for j in nj + 1:
		var v := float(j) / nj
		var row := PackedVector3Array()
		for i in ni + 1:
			var u := float(i) / ni
			var q := tl.lerp(tr, u) + down * v
			q.x *= 1.0 + 0.08 * v
			q.z += belly * sin(PI * u) * sin(PI * minf(v * 0.8 + 0.1, 1.0))
			row.append(q)
		rows.append(row)
	b.mark = Vector2(6, 0)
	if keep_fn.is_valid():
		for j in nj:
			for i in ni:
				if keep_fn.call(i, j):
					b.sheet(xf, [PackedVector3Array([rows[j][i], rows[j][i + 1]]), PackedVector3Array([rows[j + 1][i], rows[j + 1][i + 1]])], col, col_fn)
	else:
		b.sheet(xf, rows, col, col_fn)
	b.mark = Vector2.ZERO


## The wreck: hull broken in two just aft of the main mast. The bow half lies nose-down
## and listing, the stern half sits upright but deep; one mast leans with sail rags.
static func galleon_wreck(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var hullc := Color(0.20, 0.15, 0.10, 0.95)
	var deck := Color(0.36, 0.30, 0.22, 0.95)
	var bow_xf := xf * Transform3D(Basis(Vector3.RIGHT, -0.13) * Basis(Vector3.BACK, 0.45), Vector3(0.6, -2.6, -1.2))
	var stern_xf := xf * Transform3D(Basis(Vector3.UP, 0.32) * Basis(Vector3.BACK, -0.2) * Basis(Vector3.RIGHT, 0.1), Vector3(-1.2, -3.4, 3.5))
	_galleon_hull(b, bow_xf, hullc, deck, 0.0, 0.5, 0.9)
	_galleon_hull(b, stern_xf, hullc, deck, 0.56, 1.0, 0.9)
	_galleon_castles(b, bow_xf, hullc, deck, true, false, true)
	_galleon_castles(b, stern_xf, hullc, deck, false, true, true)
	# Splintered ribs sticking out of the break.
	var r := RandomNumberGenerator.new()
	r.seed = 1641
	for k in 9:
		var sd := -1.0 if k % 2 == 0 else 1.0
		var base := stern_xf * Vector3(sd * r.randf_range(1.5, 3.5), r.randf_range(0.0, 2.5), 1.7)
		line(b, base, base + stern_xf.basis * Vector3(sd * 0.3, r.randf_range(0.8, 2.0), -r.randf_range(0.8, 2.2)), 0.22, DARK_WOOD)
	# Leaning main mast stump with a torn topsail rag on its yard.
	var rag := Color(0.78, 0.72, 0.58, 0.95)
	var mast_xf := bow_xf * Transform3D(Basis(Vector3.BACK, -0.75) * Basis(Vector3.RIGHT, 0.15), Vector3(0, 1.5, 0.0))
	b.tube(PackedVector3Array([mast_xf * Vector3(0, 0, 0), mast_xf * Vector3(0, 9.0, 0), mast_xf * Vector3(0, 17.0, 0)]),
		PackedFloat32Array([0.45, 0.36, 0.24]), 7, DARK_WOOD)
	b.tube(PackedVector3Array([mast_xf * Vector3(-4.5, 14.0, -0.3), mast_xf * Vector3(4.0, 14.6, -0.3)]), PackedFloat32Array([0.16, 0.14]), 5, DARK_WOOD)
	_square_sail(b, mast_xf, Vector3(-4.2, 8.5, -0.4), Vector3(-4.2, 14.0, -0.4), Vector3(3.8, 14.4, -0.4), -1.0, rag, Callable(),
		func(i: int, j: int) -> bool: return (j < 3 or (j < 6 and (i * 7 + j * 3) % 5 != 0) or (j < 8 and (i * 5 + j) % 3 == 0)) and not (i > 5 and j > 2))
	# Hanging rope ends.
	for k in 4:
		var a := mast_xf * Vector3(-3.5 + k * 2.2, 14.0, -0.3)
		line(b, a, a + Vector3(0.3, -4.0 - k, 0.4), 0.06, Color(0.25, 0.2, 0.15, 0.95))
	# The other masts: broken stumps.
	b.cylinder(stern_xf.translated_local(Vector3(0, 8.8, 10.5)), 0.32, 0.28, 0.0, 3.5, 7, DARK_WOOD)
	b.cylinder(bow_xf.translated_local(Vector3(0, 2.0, -6.0)), 0.42, 0.36, 0.0, 5.5, 7, DARK_WOOD)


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


## Giant racing bucket seat facing -Z, ~14 m tall: shell with deep side bolsters, harness
## slots, red stitching panels and a SPEEDSEAT logo on the headrest, on aluminium rails.
static func racing_seat(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var blk := Color(0.09, 0.09, 0.10, 0.5)
	var red := Color(0.86, 0.10, 0.10, 0.45)
	var steel := Color(0.72, 0.74, 0.78, 0.2)
	b.mark = Vector2(8, 0)
	for sx: float in [-1.0, 1.0]:
		b.box(xf.translated_local(Vector3(sx * 2.4, 0.0, 0.5)), Vector3(0.8, 0.7, 10.0), steel)
	b.box(xf.translated_local(Vector3(0, 0.7, 0.8)), Vector3(5.6, 0.5, 6.0), steel)
	b.mark = Vector2.ZERO
	# Seat path: front of the cushion -> crease -> up the reclined back to the head.
	var path := [Vector3(0, 2.6, -4.2), Vector3(0, 2.2, -2.0), Vector3(0, 2.1, 0.2), Vector3(0, 2.4, 1.8),
		Vector3(0, 4.2, 2.6), Vector3(0, 7.0, 3.2), Vector3(0, 10.0, 3.8), Vector3(0, 12.4, 4.3), Vector3(0, 13.8, 4.6)]
	var half := [2.6, 2.7, 2.8, 2.9, 3.0, 2.9, 2.6, 2.1, 1.9]
	var bolster := [1.2, 1.6, 1.7, 1.8, 2.0, 2.1, 1.6, 0.6, 0.3]
	var front_rows: Array = []
	var back_rows: Array = []
	for j in path.size():
		var p: Vector3 = path[j]
		var t_dir: Vector3 = (path[mini(j + 1, path.size() - 1)] - path[maxi(j - 1, 0)]).normalized()
		var nrm := t_dir.cross(Vector3(1, 0, 0)).normalized()  # seat-surface normal (towards the occupant)
		var row := PackedVector3Array()
		var brow := PackedVector3Array()
		var nx := 12
		for i in nx + 1:
			var u := float(i) / nx * 2.0 - 1.0
			var w: float = half[j]
			var lift: float = bolster[j] * pow(smoothstep(0.45, 1.0, absf(u)), 1.4)
			var inward := smoothstep(0.75, 1.0, absf(u)) * 0.4
			var q := p + Vector3(u * w * (1.0 - inward * 0.2), 0, 0) + nrm * lift
			row.append(q)
			brow.append(q - nrm * (0.9 + 0.3 * (1.0 - absf(u))))
		front_rows.append(row)
		back_rows.append(brow)
	var seat_col := func(v: Vector3) -> Color:
		var u := absf(v.x)
		if u > 1.95:
			return red
		if u > 1.75:
			return Color(0.75, 0.75, 0.75, 0.5)  # stitching
		return blk
	b.surface(xf, front_rows, blk, Callable(), Callable(), seat_col, func(v: Vector3) -> Vector3: return Vector3(0, 0.5, -1.0))
	b.surface(xf, back_rows, blk, Callable(), Callable(), Callable(), func(v: Vector3) -> Vector3: return Vector3(0, -0.5, 1.0))
	# Close the shell rim (front edge to back edge) along both sides and the top.
	for side in [0, 12]:
		var rim: Array = []
		for j in path.size():
			rim.append(PackedVector3Array([front_rows[j][side], back_rows[j][side]]))
		b.sheet(xf, rim, red.darkened(0.2))
	b.sheet(xf, [front_rows[path.size() - 1], back_rows[path.size() - 1]], blk)
	b.sheet(xf, [front_rows[0], back_rows[0]], blk)
	# Harness slots (shoulders, lap, crotch) and the belts.
	var strap := Color(0.95, 0.35, 0.10, 0.6)
	for sx: float in [-1.0, 1.0]:
		b.ellipsoid(xf.translated_local(Vector3(0.8 * sx, 10.6, 3.55)), Vector3(0.35, 0.65, 0.25), 8, 4, Color(0.01, 0.01, 0.01, 0.9))
		b.ellipsoid(xf.translated_local(Vector3(2.0 * sx, 2.9, 0.6)), Vector3(0.25, 0.55, 0.5), 6, 3, Color(0.01, 0.01, 0.01, 0.9))
		line(b, xf * Vector3(0.8 * sx, 10.4, 3.3), xf * Vector3(0.45 * sx, 3.2, -0.9), 0.4, strap)
		line(b, xf * Vector3(1.9 * sx, 2.9, 0.4), xf * Vector3(0.3 * sx, 2.8, -1.0), 0.4, strap)
	b.ellipsoid(xf.translated_local(Vector3(0, 2.4, -1.6)), Vector3(0.4, 0.2, 0.4), 6, 3, Color(0.01, 0.01, 0.01, 0.9))
	b.mark = Vector2(8, 0)
	b.cylinder(xf * Transform3D(Basis(Vector3.RIGHT, -1.2), Vector3(0, 2.9, -1.0)), 0.55, 0.55, -0.15, 0.15, 12, steel)  # buckle
	b.mark = Vector2.ZERO
	# Logo on the headrest: "SPEED" over "SEAT" in white pixel letters + a red underline.
	var head_c := xf * Vector3(0, 12.4, 4.0)
	var hb := xf.basis * Basis(Vector3.RIGHT, -0.18)
	var white := Color(0.97, 0.97, 0.95, 0.4)
	var px := 0.2
	for line_i in 2:
		var txt: String = ["SPEED", "SEAT"][line_i]
		var wdt := LifeMeshBuilder.pixel_text(txt, func(_c: int, _r: int) -> void: pass)
		LifeMeshBuilder.pixel_text(txt, func(c: int, r: int) -> void:
			var lp := Vector3((c - wdt * 0.5) * px, (6 - r) * px - line_i * 1.9 + 0.4, -0.02)
			b.box(Transform3D(hb, head_c + hb * lp), Vector3(px * 0.95, px * 0.95, 0.08), white))
	b.box(Transform3D(hb, head_c + hb * Vector3(0, -1.85, -0.02)), Vector3(4.2 * 1.0 * 0.6, 0.18, 0.08), red)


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


## Lockheed Electra-style twin (polished aluminium), crashed on the beach: rolled so one
## wing points up, the low wing buried, the nose ploughed into the sand. Frame: origin at
## the ground under the fuselage centre, nose -Z.
static func electra(b: LifeMeshBuilder, xf: Transform3D) -> void:
	var alu := Color(0.86, 0.88, 0.90, 0.2)
	var dark := Color(0.08, 0.08, 0.09, 0.6)
	var red := Color(0.80, 0.12, 0.10, 0.4)
	var body := xf * Transform3D(Basis(Vector3.BACK, 0.42) * Basis(Vector3.RIGHT, -0.12), Vector3(0, 1.1, 0))
	b.mark = Vector2(8, 0)
	var pts := PackedVector3Array()
	var radii := PackedFloat32Array()
	for k in 12:
		var t := k / 11.0
		pts.append(body * Vector3(0, 0.35 * sin(t * PI) * (1.0 - t), lerpf(-6.0, 7.2, t)))
		radii.append(lerpf(0.95, 0.22, pow(t, 1.6)) * (0.55 + 0.45 * sin(minf(t * 5.0, 1.0) * PI * 0.5)))
	b.tube(pts, radii, 10, alu)
	# Wings with a slight dihedral; nacelles with the engines and bent props; twin tail.
	for sd: float in [-1.0, 1.0]:
		var root := body * Vector3(0.6 * sd, -0.45, -1.2)
		var tipp := body * Vector3(8.8 * sd, 0.1, 0.2)
		var rows: Array = []
		for k in 5:
			var t := k / 4.0
			var c := root.lerp(tipp, t)
			var chord := lerpf(3.0, 1.2, t)
			var row := PackedVector3Array()
			var f := body.basis * Vector3(0, 0, -1)
			var u := body.basis * Vector3(0, 1, 0)
			for i in 5:
				var a := TAU * i / 4.0
				row.append(xf.affine_inverse() * (c + f * (cos(a) * chord * 0.5 - chord * 0.1) + u * sin(a) * 0.16 * (1.0 - 0.5 * t)))
			rows.append(row)
		b.surface(xf, rows, alu)
		var nac := body.translated_local(Vector3(3.0 * sd, -0.35, -1.6))
		b.tube(PackedVector3Array([nac * Vector3(0, 0, -1.8), nac * Vector3(0, 0, -0.5), nac * Vector3(0, 0, 1.5)]), PackedFloat32Array([0.55, 0.6, 0.25]), 8, alu)
		b.mark = Vector2.ZERO
		b.cylinder(nac * Transform3D(Basis(Vector3.RIGHT, PI * 0.5), Vector3(0, 0, -1.85)), 0.45, 0.45, -0.05, 0.05, 8, dark)
		for k in 2:
			b.box(nac * Transform3D(Basis(Vector3.BACK, 0.4 + k * PI * 0.5) * Basis(Vector3.UP, 0.3), Vector3(0, 0, -1.95)), Vector3(0.18, 1.3, 0.06), dark)
		b.mark = Vector2(8, 0)
	b.mark = Vector2.ZERO
	# Dark cockpit glazing, cabin windows, red cheat line.
	b.ellipsoid(body.translated_local(Vector3(0, 0.55, -4.6)), Vector3(0.62, 0.32, 0.8), 8, 4, GLASS)
	for k in 5:
		for sd: float in [-1.0, 1.0]:
			b.ellipsoid(body.translated_local(Vector3(0.88 * sd, 0.25, -2.6 + k * 0.9)), Vector3(0.06, 0.18, 0.22), 5, 3, dark)
	for sd: float in [-1.0, 1.0]:
		b.box(body.translated_local(Vector3(0.9 * sd, -0.15, 0.0)), Vector3(0.05, 0.14, 8.0), red)
	b.mark = Vector2(8, 0)
	b.box(body.translated_local(Vector3(0, 0.15, 6.6)), Vector3(5.4, 0.12, 1.4), alu)
	b.mark = Vector2.ZERO
	for sd: float in [-1.0, 1.0]:
		b.ellipsoid(body.translated_local(Vector3(2.6 * sd, 0.9, 6.7)), Vector3(0.08, 1.0, 0.75), 6, 4, red)
	# Sand drifted against the nose, the buried wing tip and along the belly.
	var sand := Color(0.95, 0.92, 0.84, 1.0)
	for p: Vector3 in [Vector3(-0.2, 0.0, -6.2), Vector3(-6.5, 0.0, -0.6), Vector3(-3.5, 0.0, -1.5), Vector3(0.0, 0.0, 2.5), Vector3(1.5, 0.0, -4.5)]:
		b.ellipsoid(xf.translated_local(p - Vector3(0, 0.45, 0)), Vector3(2.8, 0.75, 2.2), 10, 4, sand)


static func duck(b: LifeMeshBuilder) -> void:
	var yel := Color(1.0, 0.84, 0.10, 0.2)
	var org := Color(1.0, 0.45, 0.05, 0.25)
	var I := Transform3D.IDENTITY
	b.ellipsoid(I.translated(Vector3(0, 1.2, 0.5)), Vector3(3.2, 2.4, 4.4), 22, 11, yel)
	b.ellipsoid(I.translated(Vector3(0, 2.7, 3.9)) * Transform3D(Basis(Vector3.RIGHT, -0.7), Vector3.ZERO), Vector3(1.5, 0.9, 1.9), 12, 6, yel)  # tail
	b.ellipsoid(I.translated(Vector3(0, 3.4, -1.6)), Vector3(1.7, 1.6, 1.6), 14, 8, yel)  # neck
	b.ellipsoid(I.translated(Vector3(0, 5.0, -2.2)), Vector3(2.1, 2.05, 2.15), 18, 10, yel)
	b.ellipsoid(I.translated(Vector3(0, 4.62, -4.2)) * Transform3D(Basis(Vector3.RIGHT, -0.08), Vector3.ZERO), Vector3(1.25, 0.32, 1.35), 12, 5, org)
	b.ellipsoid(I.translated(Vector3(0, 4.3, -4.0)), Vector3(1.0, 0.22, 1.1), 10, 4, org.darkened(0.1))
	for s: float in [-1.0, 1.0]:
		b.ellipsoid(I.translated(Vector3(1.0 * s, 5.75, -3.85)), Vector3(0.5, 0.58, 0.32), 10, 6, Color(0.98, 0.98, 0.98, 0.15))
		b.ellipsoid(I.translated(Vector3(1.08 * s, 5.8, -4.1)), Vector3(0.26, 0.32, 0.16), 8, 5, Color(0.02, 0.02, 0.02, 0.05))
		b.ellipsoid(I.translated(Vector3(1.16 * s, 5.95, -4.22)), Vector3(0.08, 0.08, 0.05), 5, 3, Color(1, 1, 1, 0.05))
		b.ellipsoid(I.translated(Vector3(2.7 * s, 2.1, 0.7)) * Transform3D(Basis(Vector3.RIGHT, -0.4), Vector3.ZERO), Vector3(0.6, 1.25, 2.5), 10, 5, yel)  # wings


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
