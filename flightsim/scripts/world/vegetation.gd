extends Node3D
## Island vegetation and the little harbour village.
##
## * Coconut palms (alpha-cut frond atlas, leaning towards the sea), broadleaf jungle
##   trees (a few flowering flamboyants), bushes: MultiMeshes in 640 m chunks.
## * Per-instance LOD in the shaders: detailed meshes within a near range of the camera,
##   a merged low-poly impostor MultiMesh (1920 m chunks) beyond. Both shaders know the
##   camera position (updated every frame), so the hand-over is exact per instance and
##   the near meshes keep casting correct shadows.
## * Village: colourful Caribbean houses, a jetty and sailboats / a catamaran anchored
##   in the lagoon (one merged mesh).

## Perf: 240 m (was 400 m) cuts the near-mesh triangles that are submitted but collapsed
## by the shader (outside near_range) by ~25-30 % for ~+15 draw calls (perf review).
const NEAR_CHUNK := 240.0
const FAR_CHUNK := 1920.0
const TREE_NEAR := 340.0
const PALM_NEAR := 560.0
const BUSH_NEAR := 220.0
const FAR_RANGE := 6500.0
const PALM_HEIGHT := 8.5
const WIND_DIR := Vector2(-1.0, 0.12)  ## easterly trade wind blows towards the west
const SEED := 4242

enum Kind { PALM, TREE, BUSH, UMBRELLA }
const KIND_COUNT := 4
## Density knob for quality presets (1 = full). Scales trees, palms and bushes alike.
static var density_scale := 1.0

var _palm_mat: ShaderMaterial
var _tree_mat: ShaderMaterial
var _far_mat: ShaderMaterial
var _exclusions: Array[Vector3] = []  # x, z, radius
var _village_center := Vector3(1160.0, 0.0, 600.0)
var counts := {"palms": 0, "trees": 0, "bushes": 0, "umbrellas": 0}


func _ready() -> void:
	var t0 := Time.get_ticks_msec()
	Island.ensure_grid()
	_build_materials()
	_build_village()
	var t1 := Time.get_ticks_msec()
	_scatter()
	print("Vegetation: village %d ms, scatter %d ms, palms %d, trees %d, umbrella trees %d, bushes %d" % [
		t1 - t0, Time.get_ticks_msec() - t1, counts.palms, counts.trees, counts.umbrellas, counts.bushes])


func _process(_delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var p := cam.global_position
	_palm_mat.set_shader_parameter("cam_pos", p)
	_tree_mat.set_shader_parameter("cam_pos", p)
	_far_mat.set_shader_parameter("cam_pos", p)


# --------------------------------------------------------------- materials ---

func _build_materials() -> void:
	_palm_mat = ShaderMaterial.new()
	_palm_mat.shader = load("res://shaders/palm.gdshader")
	_palm_mat.set_shader_parameter("atlas", _palm_atlas())
	_palm_mat.set_shader_parameter("near_range", PALM_NEAR)
	_palm_mat.set_shader_parameter("trunk_height", PALM_HEIGHT)
	_palm_mat.set_shader_parameter("wind_dir", WIND_DIR)
	_tree_mat = ShaderMaterial.new()
	_tree_mat.shader = load("res://shaders/tree.gdshader")
	_tree_mat.set_shader_parameter("detail_tex", WorldNoiseTextures.detail_texture())
	_tree_mat.set_shader_parameter("near_range", TREE_NEAR)
	_tree_mat.set_shader_parameter("wind_dir", WIND_DIR)
	_far_mat = ShaderMaterial.new()
	_far_mat.shader = load("res://shaders/veg_far.gdshader")
	_far_mat.set_shader_parameter("tree_near", TREE_NEAR)
	_far_mat.set_shader_parameter("palm_near", PALM_NEAR)
	_far_mat.set_shader_parameter("far_range", FAR_RANGE)


## 256x256 atlas: u < 0.75 = palm frond (midrib at u = 0.375, leaflets with alpha),
## u >= 0.75 = opaque white (bark, coloured by the vertex colour in the shader).
func _palm_atlas() -> ImageTexture:
	var size := 256
	var fw := 192
	var data := PackedByteArray()
	data.resize(size * size * 4)
	var rng := RandomNumberGenerator.new()
	rng.seed = 77
	var leaflets := 46.0
	# Per-leaflet random tint (index along the frond and side).
	var tints := PackedFloat32Array()
	for i in 256:
		tints.append(rng.randf())
	for y in size:
		var v := (float(y) + 0.5) / size
		for x in size:
			var o := (y * size + x) * 4
			if x >= fw:
				data[o] = 255
				data[o + 1] = 255
				data[o + 2] = 255
				data[o + 3] = 255
				continue
			var s := (float(x) + 0.5) / fw
			var q := absf(s - 0.5) * 2.0          # 0 at midrib, 1 at the frond edge
			var side := 0 if s < 0.5 else 1
			var phase := v * leaflets - q * 2.2   # leaflets sweep towards the tip
			var idx := int(floorf(phase)) * 2 + side
			var f := phase - floorf(phase)
			var tint := tints[posmod(idx, 256)]
			var width := 0.62 * (1.0 - 0.55 * q)
			var a := 1.0 if f < width else 0.0
			# Leaflet tips are ragged.
			if q > 0.82 + 0.18 * tint:
				a = 0.0
			var r := 0.36
			var g := 0.62
			var b := 0.20
			# Darker towards the midrib, yellower at the tips, a few brown leaflets.
			var k := 0.75 + 0.35 * q
			r *= k
			g *= k
			if tint > 0.93:
				r = 0.62
				g = 0.52
				b = 0.25
			elif tint > 0.7:
				r *= 1.25
				g *= 1.05
			if q < 0.06:
				a = 1.0
				r = 0.70
				g = 0.72
				b = 0.38
			data[o] = int(clampf(r, 0.0, 1.0) * 255.0)
			data[o + 1] = int(clampf(g, 0.0, 1.0) * 255.0)
			data[o + 2] = int(clampf(b, 0.0, 1.0) * 255.0)
			data[o + 3] = int(a * 255.0)
	var img := Image.create_from_data(size, size, false, Image.FORMAT_RGBA8, data)
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)


# ------------------------------------------------------------------ meshes ---

func _palm_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new()
	rng.seed = 11
	var trunk_col := Color(0.62, 0.53, 0.42)
	var rings := 6
	var sides := 5
	for i in rings:
		for k in sides:
			for corner in [[0, 0], [0, 1], [1, 1], [0, 0], [1, 1], [1, 0]]:
				var ri: int = i + corner[0]
				var kk: int = k + corner[1]
				var hf := float(ri) / rings
				var rad := lerpf(0.25, 0.15, hf) + (0.1 if ri == 0 else 0.0)
				var ang := TAU * kk / sides
				var n := Vector3(cos(ang), 0.15, sin(ang)).normalized()
				st.set_color(trunk_col)
				st.set_normal(n)
				st.set_uv(Vector2(0.8 + 0.15 * float(kk) / sides, hf))
				st.set_uv2(Vector2(hf, 0.0))
				st.add_vertex(Vector3(cos(ang) * rad, hf * PALM_HEIGHT, sin(ang) * rad))
	var top := Vector3(0.0, PALM_HEIGHT, 0.0)
	# Coconuts: small dark-green clusters under the crown.
	for c in 4:
		var a := TAU * c / 4.0 + 0.4
		var p := top + Vector3(cos(a) * 0.25, -0.25, sin(a) * 0.25)
		_add_blob(st, p, 0.17, Color(0.35, 0.33, 0.12), Vector2(0.9, 0.5), Vector2(1.0, 0.0), 0)
	# Fronds.
	var fronds := 11
	for f in fronds:
		var az := TAU * f / fronds + rng.randf_range(-0.2, 0.2)
		var upper := f % 3 == 0
		var elev := deg_to_rad(rng.randf_range(35.0, 55.0) if upper else rng.randf_range(5.0, 30.0))
		var length := rng.randf_range(3.6, 4.8)
		var droop := rng.randf_range(0.45, 0.75)
		var dir := Vector3(cos(az), 0.0, sin(az))
		var across := Vector3(-sin(az), 0.0, cos(az))
		var segs := 4
		var prev: Array = []
		for s in segs + 1:
			var t := float(s) / segs
			var p := top + dir * (length * t * cos(elev)) \
				+ Vector3.UP * (length * t * sin(elev) - droop * length * t * t)
			var w := 0.95 * pow(sin(PI * minf(t * 1.1, 1.0)), 0.6) * (1.0 - 0.35 * t) + 0.05
			var fold := 0.22 * w
			var l := p - across * w - Vector3.UP * fold
			var r := p + across * w - Vector3.UP * fold
			var cur := [l, p, r, t]
			if s > 0:
				_frond_quad(st, prev[0], prev[1], cur[1], cur[0], prev[3], t, 0.0, 0.375)
				_frond_quad(st, prev[1], prev[2], cur[2], cur[1], prev[3], t, 0.375, 0.75)
			prev = cur
	st.index()
	return st.commit()


func _frond_quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, t0: float, t1: float, u0: float, u1: float) -> void:
	var n := (b - a).cross(d - a).normalized()
	if n.y < 0.0:
		n = -n
	n = (n + Vector3.UP * 0.6).normalized()  # softer, more "canopy-like" shading
	var col := Color(1, 1, 1)
	var pts := [[a, Vector2(u0, t0), t0], [b, Vector2(u1, t0), t0], [c, Vector2(u1, t1), t1],
		[a, Vector2(u0, t0), t0], [c, Vector2(u1, t1), t1], [d, Vector2(u0, t1), t1]]
	for p in pts:
		st.set_color(col)
		st.set_normal(n)
		st.set_uv(p[1])
		st.set_uv2(Vector2(1.0, p[2]))
		st.add_vertex(p[0])


## Low-poly lumpy sphere (subdivided octahedron) with smooth normals.
func _add_blob(st: SurfaceTool, c: Vector3, r: float, col: Color, uv: Vector2, uv2: Vector2,
		subdiv := 1, squash := 1.0, rng: RandomNumberGenerator = null, shade := false) -> void:
	var tris: Array = []
	var o := [Vector3.RIGHT, Vector3.LEFT, Vector3.UP, Vector3.DOWN, Vector3.BACK, Vector3.FORWARD]
	for f in [[2, 4, 0], [2, 0, 5], [2, 5, 1], [2, 1, 4], [3, 0, 4], [3, 5, 0], [3, 1, 5], [3, 4, 1]]:
		tris.append([o[f[0]], o[f[1]], o[f[2]]])
	for _i in subdiv:
		var nt: Array = []
		for t in tris:
			var ab: Vector3 = (t[0] + t[1]).normalized()
			var bc: Vector3 = (t[1] + t[2]).normalized()
			var ca: Vector3 = (t[2] + t[0]).normalized()
			nt.append_array([[t[0], ab, ca], [ab, t[1], bc], [ca, bc, t[2]], [ab, bc, ca]])
		tris = nt
	var bump := {}
	for t in tris:
		# Godot front faces are clockwise; the octahedron table above is counter-clockwise
		# seen from outside, so emit in reverse order.
		for v in [t[2], t[1], t[0]]:
			var dir: Vector3 = v
			var key := Vector3i(roundi(dir.x * 100.0), roundi(dir.y * 100.0), roundi(dir.z * 100.0))
			if not bump.has(key):
				bump[key] = rng.randf_range(0.85, 1.12) if rng else 1.0
			var rr: float = r * bump[key]
			var p := c + Vector3(dir.x * rr, dir.y * rr * squash, dir.z * rr)
			var vc := col
			if shade:
				# Baked canopy light: brighter on top, darker underneath.
				var s := 0.55 + 0.45 * clampf(dir.y * 0.5 + 0.5, 0.0, 1.0)
				vc = Color(s, s, s)
			st.set_color(vc)
			st.set_normal(Vector3(dir.x, dir.y / maxf(squash, 0.2), dir.z).normalized())
			st.set_uv(uv)
			st.set_uv2(Vector2(clampf(p.y / 12.0, 0.0, 1.0), uv2.y))
			st.add_vertex(p)


func _tree_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var bark := Color(0.45, 0.38, 0.30)
	# Trunk with two thick branches.
	_add_trunk(st, Vector3.ZERO, Vector3(0.0, 4.2, 0.0), 0.35, 0.22, bark)
	_add_trunk(st, Vector3(0.0, 3.6, 0.0), Vector3(1.6, 6.0, 0.6), 0.2, 0.1, bark)
	_add_trunk(st, Vector3(0.0, 3.4, 0.0), Vector3(-1.4, 5.6, -0.8), 0.2, 0.1, bark)
	# Canopy: overlapping lumpy blobs forming a broad crown.
	var blobs := [
		[Vector3(0.0, 7.1, 0.0), 3.4], [Vector3(2.0, 6.2, 1.0), 2.5], [Vector3(-1.9, 6.1, -0.9), 2.6],
		[Vector3(-0.3, 6.1, 2.1), 2.4],
	]
	for b in blobs:
		_add_blob(st, b[0], b[1], Color.WHITE, Vector2.ZERO, Vector2(0.0, 1.0), 1, 0.72, rng, true)
	st.index()
	return st.commit()


## Flat-crowned tropical tree (tamarind / flamboyant-like): tall forked trunk, wide
## umbrella canopy of flattened blobs.
func _umbrella_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new()
	rng.seed = 17
	var bark := Color(0.42, 0.36, 0.30)
	_add_trunk(st, Vector3.ZERO, Vector3(0.2, 5.0, 0.0), 0.32, 0.2, bark)
	_add_trunk(st, Vector3(0.2, 4.6, 0.0), Vector3(2.4, 7.0, 0.8), 0.17, 0.08, bark)
	_add_trunk(st, Vector3(0.2, 4.4, 0.0), Vector3(-2.0, 6.8, -1.2), 0.17, 0.08, bark)
	_add_trunk(st, Vector3(0.2, 4.8, 0.0), Vector3(0.0, 7.2, 2.2), 0.15, 0.07, bark)
	var blobs := [
		[Vector3(0.0, 7.6, 0.0), 3.6], [Vector3(2.8, 7.2, 0.9), 2.7], [Vector3(-2.6, 7.1, -1.2), 2.8],
		[Vector3(0.2, 7.2, 2.7), 2.6], [Vector3(-0.6, 7.3, -2.8), 2.4],
	]
	for b in blobs:
		_add_blob(st, b[0], b[1], Color.WHITE, Vector2.ZERO, Vector2(0.0, 1.0), 1, 0.55, rng, true)
	st.index()
	return st.commit()


func _bush_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new()
	rng.seed = 9
	for b in [[Vector3(0.0, 0.7, 0.0), 1.1], [Vector3(0.8, 0.5, 0.3), 0.8], [Vector3(-0.7, 0.5, -0.2), 0.85]]:
		_add_blob(st, b[0], b[1], Color.WHITE, Vector2.ZERO, Vector2(0.0, 1.0), 0, 0.8, rng, true)
	st.index()
	return st.commit()


func _add_trunk(st: SurfaceTool, a: Vector3, b: Vector3, r0: float, r1: float, col: Color) -> void:
	var axis := (b - a).normalized()
	var side := axis.cross(Vector3.FORWARD if absf(axis.z) < 0.9 else Vector3.RIGHT).normalized()
	var fwd := side.cross(axis).normalized()
	var sides := 5
	for k in sides:
		var a0 := TAU * k / sides
		var a1 := TAU * (k + 1) / sides
		var d0 := side * cos(a0) + fwd * sin(a0)
		var d1 := side * cos(a1) + fwd * sin(a1)
		var quad := [[a + d0 * r0, d0, a.y], [b + d0 * r1, d0, b.y], [b + d1 * r1, d1, b.y],
			[a + d0 * r0, d0, a.y], [b + d1 * r1, d1, b.y], [a + d1 * r0, d1, a.y]]
		# Make sure the triangles face outwards (clockwise seen from outside).
		var n: Vector3 = (quad[2][0] - quad[0][0]).cross(quad[1][0] - quad[0][0])
		if n.dot(d0 + d1) < 0.0:
			quad = [quad[0], quad[2], quad[1], quad[3], quad[5], quad[4]]
		for q in quad:
			st.set_color(col)
			st.set_normal(q[1])
			st.set_uv(Vector2.ZERO)
			st.set_uv2(Vector2(clampf(q[2] / 12.0, 0.0, 1.0), 0.0))
			st.add_vertex(q[0])


## Far impostors: tree dome (UV.x = 0, 21 tris) or palm star (UV.x = 1, 8 tris).
## COLOR.r = baked shade, COLOR.g = foliage flag.
func _far_mesh(palm: bool) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	if palm:
		_far_palm(st)
		return st.commit()
	# Tree: a seven-sided dome (open at the bottom) inside the near canopy.
	var sides := 7
	var c := Vector3(0.0, 6.4, 0.0)
	var r := Vector3(4.6, 2.9, 4.6)   # a bit wider than the near crown: the far set skips 20 % of the trees
	var apex := c + Vector3(0.0, r.y, 0.0)
	var ring_hi: Array[Vector3] = []
	var ring_lo: Array[Vector3] = []
	for k in sides:
		var a := TAU * k / float(sides)
		ring_hi.append(c + Vector3(cos(a) * r.x * 0.85, r.y * 0.45, sin(a) * r.z * 0.85))
		ring_lo.append(c + Vector3(cos(a + PI / sides) * r.x, -r.y * 0.55, sin(a + PI / sides) * r.z))
	var far_tris: Array = []
	for k in sides:
		var k1 := (k + 1) % sides
		far_tris.append([apex, ring_hi[k1], ring_hi[k]])
		far_tris.append([ring_hi[k], ring_hi[k1], ring_lo[k]])
		far_tris.append([ring_hi[k1], ring_lo[k1], ring_lo[k]])
	for t in far_tris:
		for p: Vector3 in [t[2], t[1], t[0]]:
			var d := ((p - c) / r).normalized()
			var shade := 0.6 + 0.4 * (d.y * 0.5 + 0.5)
			st.set_color(Color(shade, 1.0, 0.0))
			st.set_normal(d)
			st.set_uv(Vector2(0.0, 0.0))
			st.add_vertex(p)
	return st.commit()


func _far_palm(st: SurfaceTool) -> void:
	# Thin trunk sliver + a star of six drooping frond triangles.
	var top := Vector3(0.0, PALM_HEIGHT, 0.0)
	for k in 2:
		var a := PI * 0.5 * k
		var sd := Vector3(cos(a), 0.0, sin(a)) * 0.3
		for p in [-sd, sd, top]:
			st.set_color(Color(0.7, 0.0, 0.0))
			st.set_normal(Vector3(sin(a), 0.0, -cos(a)))
			st.set_uv(Vector2(1.0, 0.0))
			st.add_vertex(p)
	for k in 6:
		var a := TAU * k / 6.0
		var dir := Vector3(cos(a), 0.0, sin(a))
		var side := Vector3(-sin(a), 0.0, cos(a))
		var tip := top + dir * 4.2 + Vector3.DOWN * 1.4
		for p in [top - side * 0.2, top + dir * 1.8 + side * 0.8 + Vector3.UP * 0.5, tip]:
			st.set_color(Color(0.85, 1.0, 0.0))
			st.set_normal(Vector3.UP)
			st.set_uv(Vector2(1.0, 0.0))
			st.add_vertex(p)


# ----------------------------------------------------------------- scatter ---

func _excluded(x: float, z: float, kind: int) -> bool:
	var rc := AirportLayout.RUNWAY_CENTER
	var dz := absf(z - rc.z)
	var ax := absf(x - rc.x)
	var half_len := AirportLayout.RUNWAY_LENGTH * 0.5
	# Runway strip and the approach / departure corridors (no tall vegetation).
	if ax < half_len + 120.0 and dz < (45.0 if kind == Kind.BUSH else 75.0):
		return true
	if kind != Kind.BUSH and ax >= half_len and ax < half_len + 1500.0 and dz < 60.0 + 0.12 * (ax - half_len):
		return true
	# Apron, buildings and the taxiways.
	var ac := AirportLayout.APRON_CENTER
	var asz := AirportLayout.APRON_SIZE
	if absf(x - ac.x) < asz.x * 0.5 + 25.0 and z > ac.z - asz.y * 0.5 - 40.0 and z < rc.z:
		return true
	for e in _exclusions:
		if Vector2(x - e.x, z - e.y).length_squared() < e.z * e.z:
			return true
	return false


func _scatter() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = SEED
	var ncx := ceili((Island.NX * Island.CELL) / NEAR_CHUNK)
	var ncz := ceili((Island.NZ * Island.CELL) / NEAR_CHUNK)
	var fcx := ceili((Island.NX * Island.CELL) / FAR_CHUNK)
	var fcz := ceili((Island.NZ * Island.CELL) / FAR_CHUNK)
	# Per chunk: transforms + custom data as MultiMesh records (12 + 4 floats). Plain
	# Arrays grow in place (packed arrays nested in an Array would copy on every append).
	var near: Array = []  # [kind][chunk] -> Array of floats
	for k in KIND_COUNT:
		var arr: Array = []
		arr.resize(ncx * ncz)
		for i in arr.size():
			arr[i] = []
		near.append(arr)
	var far: Array = []  # [0 = trees, 1 = palms][chunk] -> Array of floats
	for k in 2:
		var arr: Array = []
		arr.resize(fcx * fcz)
		for i in arr.size():
			arr[i] = []
		far.append(arr)
	var heights := Island.grid_heights()
	# Groves and clearings: a low-frequency noise clusters the jungle into dense clumps with
	# open glades in between (same average density), so hillsides seen from the air read as
	# forest canopy instead of an even polka-dot pattern.
	var grove_noise := FastNoiseLite.new()
	grove_noise.seed = SEED + 7
	grove_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	grove_noise.frequency = 1.0 / 210.0
	grove_noise.fractal_octaves = 3
	grove_noise.domain_warp_enabled = true
	grove_noise.domain_warp_amplitude = 60.0
	grove_noise.domain_warp_frequency = 1.0 / 300.0
	# Small-scale clumping inside the groves (tree families, gaps between crowns).
	var clump_noise := FastNoiseLite.new()
	clump_noise.seed = SEED + 13
	clump_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	clump_noise.frequency = 1.0 / 55.0
	clump_noise.fractal_octaves = 2
	# Species zones: where the flat-crowned "umbrella" trees dominate.
	var species_noise := FastNoiseLite.new()
	species_noise.seed = SEED + 29
	species_noise.frequency = 1.0 / 420.0
	var ds := clampf(density_scale, 0.1, 1.5)

	var stride := Island.NX + 1
	for r in range(1, Island.NZ):
		for c in range(1, Island.NX):
			var gi := r * stride + c
			var h := heights[gi]
			if h < 0.7:
				continue
			var wts := Island.grid_weights(gi)
			var d := Island.grid_coast_distance(gi)
			var nrm := Island.grid_normal(gi)
			if nrm.y < 0.8 or wts.b > 0.45:
				continue
			var cx := Island.GRID_X0 + c * Island.CELL
			var cz := Island.GRID_Z0 + r * Island.CELL
			var g := grove_noise.get_noise_2d(cx, cz)
			var cl := clump_noise.get_noise_2d(cx, cz)
			# Probabilities per 20 m cell (values > 1 place several instances).
			var p_palm := 0.0
			if d < 160.0 and h < 30.0:
				p_palm = 1.0 * (1.0 - smoothstep(50.0, 160.0, d)) * smoothstep(0.7, 1.6, h)
				# Palms stand in leaning groups along the shore with sunny gaps between.
				p_palm *= clampf(1.0 + 2.4 * cl + 1.2 * g, 0.0, 2.6)
			p_palm += 0.05 * (1.0 - wts.g) * clampf(1.0 + 3.0 * cl, 0.0, 3.0)
			# Groves and clearings: dense forest where the noise is high, open glades, ragged
			# edges, and individual crowns grouped in clumps.
			var grove := clampf(1.0 + 2.6 * g + 1.3 * cl, 0.0, 2.9)
			var jungle := smoothstep(0.2, 0.8, wts.g)
			var p_tree_all := (1.15 * jungle * grove + 0.10 * (1.0 - jungle) * clampf(1.0 + 3.0 * cl, 0.0, 3.0))
			var umb := smoothstep(-0.1, 0.35, species_noise.get_noise_2d(cx, cz)) * 0.7 + 0.12
			umb *= 1.0 - smoothstep(0.4, 0.9, wts.g) * 0.6   # mostly at the forest edges / lowlands
			var p_tree := p_tree_all * (1.0 - umb)
			var p_umb := p_tree_all * umb
			var p_bush := 0.5 * (1.0 - wts.r) * (0.3 + 0.7 * smoothstep(0.05, 0.5, wts.g)) * (1.0 - wts.g * 0.6)
			# Undergrowth: thickest along grove edges, scattered in the glades.
			p_bush *= 0.6 + 1.4 * (1.0 - absf(grove - 1.0)) + 0.4 * (1.0 - jungle)
			p_bush = maxf(p_bush, 0.0)
			var probs := [p_palm * ds, p_tree * ds, p_bush * ds, p_umb * ds]
			# One clump centre per cell: instances gather around it instead of being spread evenly.
			var ccx := cx + rng.randf_range(-7.0, 7.0)
			var ccz := cz + rng.randf_range(-7.0, 7.0)
			for kind in [Kind.PALM, Kind.TREE, Kind.BUSH, Kind.UMBRELLA]:
				var p: float = probs[kind]
				while p > 0.0:
					if rng.randf() >= p:
						break
					p -= 1.0
					var x: float
					var z: float
					if kind == Kind.BUSH or rng.randf() < 0.35:
						x = cx + rng.randf_range(-10.0, 10.0)
						z = cz + rng.randf_range(-10.0, 10.0)
					else:
						var a := rng.randf() * TAU
						var rr := sqrt(rng.randf()) * 9.0
						x = ccx + cos(a) * rr
						z = ccz + sin(a) * rr
					if _excluded(x, z, kind):
						continue
					var y := Island.grid_height(x, z)
					if y < 0.6:
						continue
					var rec := _instance(kind, x, y, z, rng, gi, stride)
					var ni := clampi(int((x - Island.GRID_X0) / NEAR_CHUNK), 0, ncx - 1) \
						+ clampi(int((z - Island.GRID_Z0) / NEAR_CHUNK), 0, ncz - 1) * ncx
					(near[kind][ni] as Array).append_array(rec)
					if kind != Kind.BUSH:
						var fi := clampi(int((x - Island.GRID_X0) / FAR_CHUNK), 0, fcx - 1) \
							+ clampi(int((z - Island.GRID_Z0) / FAR_CHUNK), 0, fcz - 1) * fcx
						# The far set keeps most trees so distant forest reads as one canopy.
						if kind == Kind.PALM or rng.randf() < 0.8:
							var fk := 1 if kind == Kind.PALM else 0
							rec[19] = float(fk)
							(far[fk][fi] as Array).append_array(rec)
					counts[["palms", "trees", "bushes", "umbrellas"][kind]] += 1

	var meshes := [_palm_mesh(), _tree_mesh(), _bush_mesh(), _umbrella_mesh()]
	var mats := [_palm_mat, _tree_mat, _tree_mat, _tree_mat]
	var ranges := [PALM_NEAR, TREE_NEAR, BUSH_NEAR, TREE_NEAR]
	var names := ["Palms", "Trees", "Bushes", "Trees_u"]  # "Trees*" prefix: GraphicsSettings scales them like trees
	var chunk_diag := NEAR_CHUNK * 0.75
	for kind in KIND_COUNT:
		for i in ncx * ncz:
			var buf := PackedFloat32Array(near[kind][i])
			if buf.is_empty():
				continue
			var mmi := _multimesh(meshes[kind], buf, mats[kind])
			mmi.name = "%s_%d" % [names[kind], i]
			mmi.visibility_range_end = ranges[kind] + chunk_diag
			mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			add_child(mmi)
	for fk in 2:
		var far_mesh := _far_mesh(fk == 1)
		for i in fcx * fcz:
			var buf := PackedFloat32Array(far[fk][i])
			if buf.is_empty():
				continue
			var mmi := _multimesh(far_mesh, buf, _far_mat)
			mmi.name = "Far%s_%d" % ["Palms" if fk == 1 else "Trees", i]
			mmi.visibility_range_end = (FAR_RANGE if fk == 0 else 3000.0) + FAR_CHUNK * 0.75
			mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(mmi)


## Returns the 20-float MultiMesh record (3x4 transform rows, colour, custom data).
func _instance(kind: int, x: float, y: float, z: float, rng: RandomNumberGenerator, gi: int, stride: int) -> Array:
	var basis := Basis()
	var custom := Color(rng.randf(), 0.0, rng.randf(), 0.0)
	match kind:
		Kind.PALM:
			# Lean towards the sea: local +X points down the coast-distance gradient.
			var gx := Island.grid_coast_distance(gi + 1) - Island.grid_coast_distance(gi - 1)
			var gz := Island.grid_coast_distance(gi + stride) - Island.grid_coast_distance(gi - stride)
			var to_sea := Vector2(-gx, -gz)
			var yaw := rng.randf() * TAU
			if to_sea.length() > 0.01:
				yaw = atan2(-to_sea.y, to_sea.x) + rng.randf_range(-0.6, 0.6)
			var lean := rng.randf_range(0.03, 0.22) if rng.randf() < 0.6 else rng.randf_range(0.2, 0.42)
			var s := rng.randf_range(0.75, 1.3)
			basis = Basis(Vector3.UP, yaw) * Basis(Vector3.BACK, -lean)
			basis = basis.scaled(Vector3(s, s, s))
			custom.g = rng.randf_range(0.05, 0.6)
			y -= 0.2
		Kind.TREE, Kind.UMBRELLA:
			# Mixed ages: many mid-size crowns, some saplings, a few big emergents; crowns
			# vary in width/height and lean a little.
			# Big tropical crowns (12-25 m wide) so neighbouring crowns touch and the
			# jungle closes into a canopy.
			var s := rng.randf_range(1.0, 1.7)
			if rng.randf() < 0.12:
				s *= rng.randf_range(1.25, 1.6)
			var wx := s * rng.randf_range(0.8, 1.3)
			var wz := s * rng.randf_range(0.8, 1.3)
			var hy := s * rng.randf_range(0.8, 1.25)
			var tilt := Basis(Vector3(rng.randf_range(-1, 1), 0.0, rng.randf_range(-1, 1)).normalized(),
				rng.randf_range(0.0, 0.09))
			basis = tilt * Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(wx, hy, wz))
			custom.a = rng.randf()       # second tint axis (yellow-green / blue-green)
			y -= 0.3
		Kind.BUSH:
			custom.a = rng.randf()
			var s := rng.randf_range(0.5, 1.6)
			basis = Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(s, s * rng.randf_range(0.7, 1.1), s))
			y -= 0.15
	return [
		basis.x.x, basis.y.x, basis.z.x, x,
		basis.x.y, basis.y.y, basis.z.y, y,
		basis.x.z, basis.y.z, basis.z.z, z,
		1.0, 1.0, 1.0, 1.0,
		custom.r, custom.g, custom.b, custom.a]


func _multimesh(mesh: Mesh, buf: PackedFloat32Array, mat: Material) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	# Instance colours are white but enabled: without them the Compatibility renderer
	# feeds the custom data into COLOR.
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = mesh
	@warning_ignore("integer_division")
	mm.instance_count = buf.size() / 20
	mm.buffer = buf
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.material_override = mat
	return mmi


# ----------------------------------------------------------------- village ---

func _build_village() -> void:
	var b := WorldMeshBuilder.new()
	var rng := RandomNumberGenerator.new()
	rng.seed = 31
	var wall_cols := [Color(0.98, 0.62, 0.55), Color(0.55, 0.82, 0.85), Color(0.98, 0.86, 0.45),
		Color(0.70, 0.88, 0.60), Color(0.85, 0.65, 0.88), Color(0.98, 0.98, 0.94), Color(0.45, 0.70, 0.92)]
	var roof_cols := [Color(0.80, 0.30, 0.20), Color(0.25, 0.50, 0.55), Color(0.92, 0.92, 0.90), Color(0.60, 0.25, 0.20)]
	# Shore point and seaward direction near the village centre.
	var vc := _village_center
	var to_sea := _sea_direction(vc.x, vc.z)
	var along := Vector2(-to_sea.y, to_sea.x)
	var shore := Vector2(vc.x, vc.z)
	for _i in 100:
		if Island.height_at(shore.x, shore.y) < -0.3:
			break
		shore += to_sea * 4.0
	# Houses in two loose rows parallel to the shore.
	var placed := 0
	var attempt := 0
	while placed < 18 and attempt < 300:
		attempt += 1
		var off := rng.randf_range(-170.0, 170.0)
		var back := rng.randf_range(45.0, 150.0)
		var p := shore + along * off - to_sea * back
		var h := Island.height_at(p.x, p.y)
		if h < 1.5 or h > 30.0 or Island.surface_at(p.x, p.y) == Island.Surface.ROCK:
			continue
		var clash := false
		for e in _exclusions:
			if Vector2(p.x - e.x, p.y - e.y).length() < e.z + 9.0:
				clash = true
				break
		if clash:
			continue
		# Foundation down to the lowest corner so houses never float.
		var w := rng.randf_range(6.0, 9.5)
		var d := rng.randf_range(5.0, 7.5)
		var hmin := h
		for cc in [Vector2(-w, -d), Vector2(w, -d), Vector2(w, d), Vector2(-w, d)]:
			hmin = minf(hmin, Island.height_at(p.x + cc.x * 0.5, p.y + cc.y * 0.5))
		var yaw := atan2(-to_sea.y, to_sea.x) + PI * 0.5 + rng.randf_range(-0.25, 0.25)
		var xf := Transform3D(Basis(Vector3.UP, yaw), Vector3(p.x, h, p.y))
		var wall: Color = wall_cols[rng.randi() % wall_cols.size()]
		wall.a = 0.9
		var roof: Color = roof_cols[rng.randi() % roof_cols.size()]
		roof.a = 0.7
		var wall_h := rng.randf_range(2.8, 3.4)
		b.box(xf.translated_local(Vector3(0, hmin - h - 0.3, 0)), Vector3(w, wall_h + (h - hmin) + 0.3, d), wall)
		b.gable_roof(xf.translated_local(Vector3(0, wall_h, 0)), w, d, d * 0.38, 0.45, roof, wall)
		# Door, windows with white shutters, veranda on the sea side (+z local).
		b.box(xf.translated_local(Vector3(0, 0, d * 0.5 + 0.02)), Vector3(1.0, 2.1, 0.05), Color(0.35, 0.22, 0.15, 0.8))
		for sx in [-w * 0.3, w * 0.3]:
			b.box(xf.translated_local(Vector3(sx, 1.1, d * 0.5 + 0.02)), Vector3(1.0, 1.0, 0.05), Color(0.18, 0.25, 0.30, 0.15))
			b.box(xf.translated_local(Vector3(sx - 0.75, 1.1, d * 0.5 + 0.04)), Vector3(0.45, 1.05, 0.05), Color(0.97, 0.97, 0.95, 0.8))
			b.box(xf.translated_local(Vector3(sx + 0.75, 1.1, d * 0.5 + 0.04)), Vector3(0.45, 1.05, 0.05), Color(0.97, 0.97, 0.95, 0.8))
		if rng.randf() < 0.6:
			b.box(xf.translated_local(Vector3(0, wall_h - 0.4, d * 0.5 + 1.2)), Vector3(w * 0.9, 0.15, 2.4), Color(0.95, 0.95, 0.92, 0.8))
			for sx in [-w * 0.42, w * 0.42]:
				b.box(xf.translated_local(Vector3(sx, 0, d * 0.5 + 2.3)), Vector3(0.18, wall_h - 0.4, 0.18), Color(0.97, 0.97, 0.95, 0.8))
		_exclusions.append(Vector3(p.x, p.y, maxf(w, d) * 0.7 + 2.0))
		placed += 1

	# Jetty from the shore straight out into the lagoon.
	var jetty_len := 75.0
	var jyaw := atan2(-to_sea.y, to_sea.x)
	var jstart := shore - to_sea * 12.0
	var jb := Basis(Vector3.UP, jyaw)
	var deck_y := 1.15
	var wood := Color(0.62, 0.48, 0.34, 0.9)
	var mid := jstart + to_sea * jetty_len * 0.5
	b.box(Transform3D(jb, Vector3(mid.x, deck_y, mid.y)), Vector3(jetty_len, 0.2, 2.6), wood)
	var tee := jstart + to_sea * jetty_len
	b.box(Transform3D(jb, Vector3(tee.x, deck_y, tee.y)), Vector3(4.0, 0.2, 12.0), wood)
	var s := 0.0
	while s <= jetty_len:
		var pp := jstart + to_sea * s
		for side: float in [-1.2, 1.2]:
			var q := pp + along * side
			b.cylinder(Transform3D(Basis(), Vector3(q.x, -3.0, q.y)), 0.13, 0.13, 0.0, deck_y + 3.0, 5, Color(0.45, 0.35, 0.26, 0.9), false)
		s += 6.0
	_exclusions.append(Vector3(jstart.x, jstart.y, 10.0))

	# Boats: two sloops and a catamaran anchored in the lagoon, plus a dinghy at the jetty.
	var boat_spots := [tee + to_sea * 70.0 + along * 60.0, tee + to_sea * 130.0 - along * 90.0,
		tee + to_sea * 200.0 + along * 160.0]
	var hull_cols := [Color(0.97, 0.97, 0.95, 0.3), Color(0.15, 0.30, 0.55, 0.3), Color(0.97, 0.97, 0.95, 0.3)]
	for i in boat_spots.size():
		var bp: Vector2 = boat_spots[i]
		if Island.height_at(bp.x, bp.y) > -1.2:
			continue
		# Bows point into the easterly trade wind (boats swing to their anchor).
		var bx := Transform3D(Basis(Vector3.UP, rng.randf_range(-0.25, 0.25)), Vector3(bp.x, 0.0, bp.y))
		if i == 2:
			_catamaran(b, bx)
		else:
			_sloop(b, bx, hull_cols[i])
	var dinghy := tee + along * 4.0
	_dinghy(b, Transform3D(Basis(Vector3.UP, jyaw), Vector3(dinghy.x, 0.0, dinghy.y)))

	var mi := MeshInstance3D.new()
	mi.name = "Village"
	mi.mesh = b.to_mesh(WorldMeshBuilder.props_material())
	add_child(mi)


func _sea_direction(x: float, z: float) -> Vector2:
	var e := 80.0
	var g := Vector2(Island.coast_distance(x + e, z) - Island.coast_distance(x - e, z),
		Island.coast_distance(x, z + e) - Island.coast_distance(x, z - e))
	return (-g).normalized() if g.length() > 0.001 else Vector2(0.0, 1.0)


## Hull along local +X (bow at +X, i.e. east, into the trade wind).
func _hull(b: WorldMeshBuilder, xf: Transform3D, length: float, beam: float, depth: float, col: Color) -> void:
	var hl := length * 0.5
	var hb := beam * 0.5
	var bow := xf * Vector3(hl, depth * 0.6, 0)
	var keel_bow := xf * Vector3(hl * 0.8, -depth * 0.4, 0)
	var sl := xf * Vector3(-hl, depth * 0.55, -hb * 0.8)
	var sr := xf * Vector3(-hl, depth * 0.55, hb * 0.8)
	var ml := xf * Vector3(0, depth * 0.55, -hb)
	var mr := xf * Vector3(0, depth * 0.55, hb)
	var kl := xf * Vector3(-hl * 0.9, -depth * 0.3, 0)
	var km := xf * Vector3(0, -depth * 0.5, 0)
	var deck := Color(0.80, 0.68, 0.50, 0.7)
	# Deck (top), seen from above: clockwise.
	b.tri(bow, mr, ml, deck)
	b.quad(ml, mr, sr, sl, deck)
	# Sides.
	b.tri2(bow, ml, keel_bow, col)
	b.tri2(bow, mr, keel_bow, col)
	b.tri2(ml, km, keel_bow, col)
	b.tri2(mr, km, keel_bow, col)
	b.tri2(ml, sl, kl, col)
	b.tri2(ml, kl, km, col)
	b.tri2(mr, sr, kl, col)
	b.tri2(mr, kl, km, col)
	b.tri2(sl, sr, kl, col)


func _sloop(b: WorldMeshBuilder, xf: Transform3D, col: Color) -> void:
	_hull(b, xf, 10.0, 3.2, 1.4, col)
	b.box(xf.translated_local(Vector3(-0.8, 0.8, 0)), Vector3(3.0, 0.7, 1.9), Color(0.95, 0.95, 0.93, 0.5))
	b.cylinder(xf.translated_local(Vector3(0.8, 0.8, 0)), 0.09, 0.06, 0.0, 13.0, 5, Color(0.85, 0.85, 0.85, 0.4), false)
	var sail := Color(0.98, 0.97, 0.93, 0.8)
	# Main sail (aft of the mast) and jib (forward), trimmed slightly off the centreline.
	b.tri2(xf * Vector3(0.8, 1.6, 0), xf * Vector3(0.8, 13.0, 0), xf * Vector3(-3.6, 1.9, 0.6), sail)
	b.tri2(xf * Vector3(1.0, 11.0, 0), xf * Vector3(4.6, 1.2, 0), xf * Vector3(1.0, 1.6, 0.7), sail)


func _catamaran(b: WorldMeshBuilder, xf: Transform3D) -> void:
	var white := Color(0.97, 0.97, 0.96, 0.3)
	_hull(b, xf.translated_local(Vector3(0, 0, -2.6)), 11.0, 1.6, 1.3, white)
	_hull(b, xf.translated_local(Vector3(0, 0, 2.6)), 11.0, 1.6, 1.3, white)
	b.box(xf.translated_local(Vector3(-0.5, 0.8, 0)), Vector3(6.5, 0.35, 5.6), white)
	b.box(xf.translated_local(Vector3(-1.2, 1.15, 0)), Vector3(3.5, 1.2, 3.6), Color(0.20, 0.30, 0.35, 0.2))
	b.cylinder(xf.translated_local(Vector3(1.0, 1.1, 0)), 0.1, 0.07, 0.0, 14.0, 5, Color(0.85, 0.85, 0.85, 0.4), false)
	var sail := Color(0.98, 0.97, 0.93, 0.8)
	b.tri2(xf * Vector3(1.0, 2.0, 0), xf * Vector3(1.0, 14.5, 0), xf * Vector3(-3.5, 2.2, 0.4), sail)


func _dinghy(b: WorldMeshBuilder, xf: Transform3D) -> void:
	_hull(b, xf, 3.2, 1.4, 0.6, Color(0.95, 0.45, 0.15, 0.4))
