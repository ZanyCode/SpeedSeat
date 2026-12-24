class_name Island
extends Node3D
## Procedural Caribbean island: analytic height/surface functions (the physics contract,
## see ARCHITECTURE.md) plus a chunked terrain mesh with two LODs.
##
## Shape: a union of ellipse "blobs" gives a signed coast distance d (metres, + inland).
## Land height = beach ramp + rolling hills + a few volcanic peaks; the sea floor forms a
## shallow lagoon ringed by a coral reef (crest just below the surface) that drops into
## deep ocean. The airport rectangle from AirportLayout is flattened to RUNWAY_ELEVATION.
##
## The same height grid (20 m) is shared by the mesh, the water depth texture and the
## vegetation scatter (see ensure_grid / grid_height).

enum Surface { WATER, SAND, GRASS, ROCK, RUNWAY }

## Height grid / terrain mesh domain.
const GRID_X0 := -2880.0
const GRID_Z0 := -3360.0
const CELL := 20.0
const NX := 384            ## cells along x (7680 m)
const NZ := 288            ## cells along z (5760 m)
const CHUNK_CELLS := 48    ## 960 m chunks -> 8 x 6 chunks
const LOD1_STRIDE := 2     ## far LOD uses every 2nd grid vertex (40 m)
const LOD1_CELLS := 24     ## CHUNK_CELLS / LOD1_STRIDE
const CHUNKS_X := 8        ## NX / CHUNK_CELLS
const CHUNKS_Z := 6        ## NZ / CHUNK_CELLS
const LOD0_RANGE := 2600.0 ## metres from the chunk centre where LOD1 takes over
const SKIRT_DEPTH := 12.0

## Island body: ellipses (centre x, centre z, radius x, radius z).
const BLOBS: Array[Vector4] = [
	Vector4(800.0, -700.0, 2500.0, 1450.0),
	Vector4(0.0, 500.0, 1000.0, 340.0),       # airport lobe
	Vector4(2900.0, -250.0, 1000.0, 760.0),   # east hills
	Vector4(2300.0, -1900.0, 1100.0, 560.0),  # north-east peninsula
	Vector4(-1150.0, -450.0, 720.0, 540.0),   # western headland
]
## Small sandy cays in the lagoon.
const CAYS: Array[Vector4] = [
	Vector4(-1650.0, 1150.0, 150.0, 85.0),
	Vector4(1500.0, 1080.0, 110.0, 70.0),
	Vector4(-2150.0, -1400.0, 95.0, 60.0),
]
## Peaks: (centre x, centre z, radius, height). The first one is the volcano.
const PEAKS: Array[Vector4] = [
	Vector4(450.0, -1150.0, 1300.0, 390.0),
	Vector4(2750.0, -450.0, 850.0, 170.0),
	Vector4(1750.0, -1750.0, 800.0, 150.0),
	Vector4(-1150.0, -600.0, 520.0, 95.0),
]

## Pitons-style volcanic plug on the western coast: (x, z, base radius, height).
const SPIRE := Vector4(-1380.0, -880.0, 260.0, 255.0)
## Village (cultivated land around it); the Village module (village.gd, VillageLayout)
## builds the houses, church and harbour here.
const VILLAGE_CENTER := Vector2(1160.0, 600.0)

## Dirt roads (polylines, XZ) drawn by the terrain shader and kept free of trees:
## airport apron -> village, village -> hillside gardens. Read them through roads() /
## road_segments(): plain nested Arrays on purpose, because a typed
## `const ROADS: Array[PackedVector2Array]` keeps its rows as plain Arrays and every typed
## access (`for road in ROADS`, `var r: PackedVector2Array = ROADS[i]`) then read 24 zero
## points in Godot 4.7.1, which hid the roads and broke the vegetation road clearance.
const ROAD_POINTS := [
	[Vector2(112.0, 412.0), Vector2(320.0, 404.0), Vector2(600.0, 428.0), Vector2(840.0, 492.0),
		Vector2(1010.0, 556.0), Vector2(1160.0, 600.0)],
	[Vector2(1160.0, 600.0), Vector2(1255.0, 470.0), Vector2(1320.0, 300.0), Vector2(1460.0, 140.0),
		Vector2(1560.0, 40.0)],
]
## Road width (m) as drawn by the terrain shader (solid core plus a soft dusty edge).
const ROAD_WIDTH := 2.5

static var _roads: Array[PackedVector2Array] = _build_roads()


## The road polylines as real PackedVector2Arrays (built once at class load, so it is safe
## to call from the vegetation worker threads).
static func roads() -> Array[PackedVector2Array]:
	return _roads


## The roads as (x0, z0, x1, z1) segments, as the terrain shader takes them.
static func road_segments() -> PackedVector4Array:
	var segs := PackedVector4Array()
	for road: PackedVector2Array in _roads:
		for i in road.size() - 1:
			segs.append(Vector4(road[i].x, road[i].y, road[i + 1].x, road[i + 1].y))
	return segs


static func _build_roads() -> Array[PackedVector2Array]:
	var out: Array[PackedVector2Array] = []
	for row: Array in ROAD_POINTS:
		var pts := PackedVector2Array()
		for v: Vector2 in row:
			pts.append(v)
		out.append(pts)
	return out


static var _n_coast: FastNoiseLite
static var _n_hills: FastNoiseLite
static var _n_detail: FastNoiseLite
static var _n_reef: FastNoiseLite
static var _n_ridge: FastNoiseLite
static var _n_var: FastNoiseLite
static var _n_gully: FastNoiseLite
static var _n_moist: FastNoiseLite
static var _n_mangrove: FastNoiseLite

## Grid data, row-major (NX + 1) * (NZ + 1).
static var _gh := PackedFloat32Array()   # height
static var _gd := PackedFloat32Array()   # coast distance
static var _gn := PackedVector3Array()   # normal
static var _gc := PackedColorArray()     # material weights (R sand, G jungle, B rock, A variation)
static var _gz := PackedColorArray()     # vegetation zones (R dry/leeward, G montane, B mangrove, A cultivated)
static var _gb := PackedFloat32Array()   # curvature 0..1 (0.5 flat, > 0.5 valley, < 0.5 ridge)
static var _rows: Array = []

static var last_build_ms := 0


# ---------------------------------------------------------------- contract ---

## Terrain height in metres (may be negative: sea floor). Deterministic and cheap.
static func height_at(x: float, z: float) -> float:
	return _eval(x, z).x


## Surface type for wheels / vegetation: Island.Surface.*
static func surface_at(x: float, z: float) -> int:
	if is_paved(x, z):
		return Surface.RUNWAY
	var s := _eval(x, z)
	if s.x < 0.0:
		return Surface.WATER
	var hx := _eval(x + 4.0, z).x
	var hz := _eval(x, z + 4.0).x
	var slope := Vector2(hx - s.x, hz - s.x).length() / 4.0
	if _rock_weight(s.x, slope) > 0.5:
		return Surface.ROCK
	if _sand_weight(x, z, s.x, s.y) > 0.5:
		return Surface.SAND
	return Surface.GRASS


## Signed distance to the (noisy) coastline in metres, positive inland.
static func coast_distance(x: float, z: float) -> float:
	return _eval(x, z).y


## Paved areas (runway, apron, taxiway connectors, turn pads) as XZ rectangles
## (Rect2.position = (min x, min z)). Shared with airport.gd so visuals match physics.
static func paved_rects() -> Array[Rect2]:
	var rc := AirportLayout.RUNWAY_CENTER
	var half_l := AirportLayout.RUNWAY_LENGTH * 0.5
	var half_w := AirportLayout.RUNWAY_WIDTH * 0.5
	var ac := AirportLayout.APRON_CENTER
	var asz := AirportLayout.APRON_SIZE
	var runway_north := rc.z - half_w
	var apron_south := ac.z + asz.y * 0.5
	var out: Array[Rect2] = [
		Rect2(rc.x - half_l, rc.z - half_w, half_l * 2.0, half_w * 2.0),
		Rect2(ac.x - asz.x * 0.5, ac.z - asz.y * 0.5, asz.x, asz.y),
		# Taxiway connectors apron -> runway.
		Rect2(ac.x - asz.x * 0.5 + 8.0, apron_south, 16.0, runway_north - apron_south),
		Rect2(ac.x + asz.x * 0.5 - 24.0, apron_south, 16.0, runway_north - apron_south),
		# Turn pads at both runway ends (north side).
		Rect2(rc.x - half_l, runway_north - 14.0, 36.0, 14.0),
		Rect2(rc.x + half_l - 36.0, runway_north - 14.0, 36.0, 14.0),
	]
	return out


static func is_paved(x: float, z: float) -> bool:
	var p := Vector2(x, z)
	for r in paved_rects():
		if r.has_point(p):
			return true
	return false


# ------------------------------------------------------------ height model ---

static func _ensure_noise() -> void:
	if _n_coast:
		return
	_n_coast = _make_noise(101, 1.0 / 900.0, 3)
	_n_hills = _make_noise(202, 1.0 / 650.0, 4)
	_n_detail = _make_noise(303, 1.0 / 160.0, 2)
	_n_reef = _make_noise(404, 1.0 / 700.0, 2)
	_n_ridge = _make_noise(505, 1.0 / 260.0, 3)
	_n_ridge.fractal_type = FastNoiseLite.FRACTAL_RIDGED
	_n_var = _make_noise(606, 1.0 / 420.0, 3)
	_n_gully = _make_noise(707, 1.0 / 22.0, 3)
	_n_gully.fractal_type = FastNoiseLite.FRACTAL_RIDGED
	_n_moist = _make_noise(808, 1.0 / 1100.0, 3)
	_n_mangrove = _make_noise(909, 1.0 / 260.0, 2)


static func _make_noise(seed_value: int, freq: float, octaves: int) -> FastNoiseLite:
	var n := FastNoiseLite.new()
	n.seed = seed_value
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = freq
	n.fractal_type = FastNoiseLite.FRACTAL_FBM
	n.fractal_octaves = octaves
	return n


## Approximate signed distance to an ellipse boundary (positive inside).
static func _ellipse_dist(x: float, z: float, b: Vector4) -> float:
	var px := (x - b.x) / b.z
	var pz := (z - b.y) / b.w
	var r := sqrt(px * px + pz * pz)
	var gx := px / b.z
	var gz := pz / b.w
	var g := sqrt(gx * gx + gz * gz)
	if g < 1e-7:
		return minf(b.z, b.w)
	return (1.0 - r) * r / g


static func _smax(a: float, b: float, k: float) -> float:
	var h := maxf(k - absf(a - b), 0.0) / k
	return maxf(a, b) + h * h * k * 0.25


## Returns Vector2(height, coast distance).
static func _eval(x: float, z: float) -> Vector2:
	_ensure_noise()
	var d := -1.0e9
	for b in BLOBS:
		d = _smax(d, _ellipse_dist(x, z, b), 300.0)
	# Coast noise, damped near the airport so the flat area stays on land.
	var coast_amp := 1.0 - 0.75 * _flat_weight(x, z)
	d += coast_amp * (210.0 * _n_coast.get_noise_2d(x, z) + 45.0 * _n_detail.get_noise_2d(x, z))
	for c in CAYS:
		d = maxf(d, _ellipse_dist(x, z, c) + 8.0 * _n_detail.get_noise_2d(x * 3.0, z * 3.0))

	var h: float
	if d >= 0.0:
		var beach := 2.3 * smoothstep(0.0, 90.0, d)
		var inland := smoothstep(40.0, 420.0, d)
		var hills := 42.0 + 40.0 * _n_hills.get_noise_2d(x, z)
		h = beach + inland * hills
	else:
		var e := -d
		var reef := 400.0 + 130.0 * _n_reef.get_noise_2d(x, z)
		var floor_h := -0.2 - 2.6 * smoothstep(0.0, 170.0, e) - 2.4 * smoothstep(170.0, reef, e)
		# Sand banks and coral heads in the lagoon.
		floor_h += 1.0 * _n_var.get_noise_2d(x * 2.3, z * 2.3) * smoothstep(40.0, 220.0, e)
		var crest := exp(-pow((e - reef) / 50.0, 2.0))
		var open := smoothstep(-0.5, -0.2, _n_reef.get_noise_2d(x * 3.1 + 900.0, z * 3.1))
		floor_h = lerpf(floor_h, -0.5, crest * open)
		var outside := smoothstep(reef + 25.0, reef + 420.0, e)
		floor_h = lerpf(floor_h, -50.0 - 30.0 * smoothstep(reef + 420.0, reef + 1600.0, e), outside)
		h = floor_h

	# Volcanic peaks with ridged erosion gullies.
	var m := 0.0
	for i in PEAKS.size():
		var p := PEAKS[i]
		var dist := Vector2(x - p.x, z - p.y).length()
		var t := 1.0 - dist / p.z
		if t <= 0.0:
			continue
		var prof := t * t * (3.0 - 2.0 * t)
		if i == 0:
			# Inside r = 110 the cone stops rising: a flat crater floor.
			var tc := 1.0 - maxf(dist, 110.0) / p.z
			prof = 0.55 * pow(tc, 1.9) + 0.45 * tc * tc * (3.0 - 2.0 * tc)
			# Crater: a raised rim around a deep bowl.
			prof += 0.05 * exp(-pow((dist - 185.0) / 55.0, 2.0))
			# A sharp crest on top of it (reads as a crisp rim line from the hero views).
			prof += 0.035 * exp(-pow((dist - 192.0) / 18.0, 2.0))
			prof -= 0.24 * (1.0 - smoothstep(90.0, 200.0, dist))
			# Radial erosion gullies running from the rim down the flanks (ridged noise in
			# polar coordinates, stretched along the radius).
			var ang := atan2(z - p.y, x - p.x)
			var gk := 125.0
			var gully := 0.5 + 0.5 * _n_gully.get_noise_3d(cos(ang) * gk, sin(ang) * gk, dist * 0.07)
			prof *= 1.0 - 0.16 * gully * smoothstep(170.0, 320.0, dist) * (1.0 - smoothstep(900.0, 1250.0, dist))
			# Steeper upper cone: the top third rises faster (the crater floor stays flat).
			prof += 0.10 * smoothstep(0.55, 0.92, tc)
			m += p.w * prof - _ravine_depth(dist, ang)
			continue
		m += p.w * prof
	if m > 0.0:
		var ridge := _n_ridge.get_noise_2d(x, z)
		m *= 0.94 + 0.12 * ridge
		h += m * smoothstep(-200.0, 260.0, d)

	# Coastal spire (Pitons-like volcanic plug), rising straight out of the sea.
	var sd := Vector2(x - SPIRE.x, z - SPIRE.y).length()
	if sd < SPIRE.z:
		var st := 1.0 - sd / SPIRE.z
		var sp := SPIRE.w * pow(st, 1.35) * (1.0 - 0.08 * pow(st, 8.0))
		var ang2 := atan2(z - SPIRE.y, x - SPIRE.x)
		sp *= 1.0 - 0.12 * (0.5 + 0.5 * _n_gully.get_noise_3d(cos(ang2) * 60.0, sin(ang2) * 60.0, sd * 0.1)) * st
		h = maxf(h, lerpf(h, sp, smoothstep(0.0, 0.25, st)))

	# Approach corridors: keep the terrain below a ~3 deg obstacle clearance surface
	# beyond both runway ends (blended out sideways and with distance).
	var rc := AirportLayout.RUNWAY_CENTER
	var beyond := absf(x - rc.x) - AirportLayout.FLAT_AREA_HALF.x
	if beyond > 0.0:
		var half_w := 120.0 + 0.15 * beyond
		var wl := 1.0 - smoothstep(half_w, half_w + 260.0, absf(z - rc.z))
		var wa := 1.0 - smoothstep(1800.0, 2700.0, beyond)
		var h_max := AirportLayout.RUNWAY_ELEVATION + 0.04 * beyond
		if h > h_max:
			h = lerpf(h, h_max, wl * wa)

	# Airport flat area.
	var fc := AirportLayout.FLAT_AREA_CENTER
	var fh := AirportLayout.FLAT_AREA_HALF
	var fx := maxf(absf(x - fc.x) - fh.x, 0.0)
	var fz := maxf(absf(z - fc.z) - fh.y, 0.0)
	var fd := sqrt(fx * fx + fz * fz)
	if fd < AirportLayout.FLAT_BLEND:
		var w := 1.0 - smoothstep(0.0, AirportLayout.FLAT_BLEND, fd)
		h = lerpf(h, AirportLayout.RUNWAY_ELEVATION, w)
	return Vector2(h, d)


## Bare summit: above 70-80 % of the ~426 m summit height the cone is dark basalt, scree
## and sparse grass (terrain weights here, scatter falloff in vegetation.gd).
const SUMMIT_BARE := Vector2(298.0, 341.0)
## Barrancas: deep V-shaped radial ravines down the volcano flanks (ridged-noise depth
## along their course, meandering). None on the south face (the SPEEDSEAT monument) and
## none inside the crater rim.
const RAVINE_ANGLES: Array[float] = [-160.0, -118.0, -75.0, -30.0, 12.0, 42.0, 140.0, 168.0]


static func _ravine_depth(dist: float, ang: float) -> float:
	if dist < 150.0 or dist > 1250.0:
		return 0.0
	# Deep under the cone, wider and shallower towards the coast.
	# Soft walls (~45-55 deg at most) so the rainforest can climb them.
	var depth := 88.0 * smoothstep(150.0, 380.0, dist) * (1.0 - 0.5 * smoothstep(480.0, 1000.0, dist)) \
		* (1.0 - smoothstep(900.0, 1240.0, dist))
	var width := 40.0 + 0.12 * dist
	var best := 0.0
	for k in RAVINE_ANGLES.size():
		# Meander: domain-warp the course sideways (metres) with distance.
		var wob := (24.0 * sin(dist * 0.0105 + k * 2.3) + 11.0 * sin(dist * 0.029 + k * 0.9)
			+ 18.0 * _n_gully.get_noise_2d(k * 97.0, dist * 0.4)) * smoothstep(180.0, 520.0, dist)
		var a := deg_to_rad(RAVINE_ANGLES[k]) + 0.09 * sin(dist * 0.0055 + k * 1.7)
		var lat := absf(wrapf(ang - a, -PI, PI)) * dist - wob
		var ridged := 1.0 - absf(_n_gully.get_noise_2d(k * 211.0, dist * 0.9))
		var bed := 0.5 + 0.5 * ridged
		if absf(lat) < width:
			# Rounded bed, soft walls (cosine profile instead of a sharp V).
			best = maxf(best, (0.5 + 0.5 * cos(PI * lat / width)) * bed)
		# One tributary per barranca, joining from upslope on alternating sides.
		var jn := 560.0 + 70.0 * float(k % 3)
		if dist > jn - 280.0 and dist < jn:
			var side := 1.0 if k % 2 == 0 else -1.0
			var tlat := lat - side * 0.55 * (jn - dist)
			var tw := width * 0.6
			if absf(tlat) < tw:
				var tv := (0.5 + 0.5 * cos(PI * tlat / tw)) * 0.55 * smoothstep(jn - 280.0, jn - 190.0, dist)
				best = maxf(best, tv * bed)
	return depth * best


static func _sand_weight(x: float, z: float, h: float, d: float) -> float:
	var bw := 70.0 + 30.0 * _n_detail.get_noise_2d(x * 0.7, z * 0.7)
	# The village bay is very flat: a 100+ m strand read as a bare plain there. Keep a
	# ~35-45 m beach and let the grass (palms, gardens) come down to it.
	var vdist := Vector2(x - VILLAGE_CENTER.x, z - VILLAGE_CENTER.y).length()
	bw *= lerpf(0.45, 1.0, smoothstep(300.0, 520.0, vdist))
	return (1.0 - smoothstep(bw * 0.55, bw, d)) * (1.0 - smoothstep(4.5, 8.0, h))


static func _rock_weight(h: float, slope: float) -> float:
	# Cloud forest reaches ~320 m; above it bare volcanic rock and scree.
	return maxf(smoothstep(0.7, 1.05, slope), smoothstep(345.0, 385.0, h) * 0.85)


static func _flat_weight(x: float, z: float) -> float:
	var fc := AirportLayout.FLAT_AREA_CENTER
	var fh := AirportLayout.FLAT_AREA_HALF
	var fx := maxf(absf(x - fc.x) - fh.x, 0.0)
	var fz := maxf(absf(z - fc.z) - fh.y, 0.0)
	return 1.0 - smoothstep(0.0, AirportLayout.FLAT_BLEND * 0.7, sqrt(fx * fx + fz * fz))


# ------------------------------------------------------------- height grid ---

## Builds the shared 20 m grid (heights, coast distance, normals, material weights)
## on all CPU cores. Safe to call repeatedly.
static func ensure_grid() -> void:
	if not _gh.is_empty():
		return
	var t0 := Time.get_ticks_msec()
	_ensure_noise()
	_rows.clear()
	_rows.resize(NZ + 1)
	var task := WorkerThreadPool.add_group_task(_grid_row_pass1, NZ + 1, -1, true, "Island heights")
	WorkerThreadPool.wait_for_group_task_completion(task)
	for r in NZ + 1:
		_gh.append_array(_rows[r][0])
		_gd.append_array(_rows[r][1])
	task = WorkerThreadPool.add_group_task(_grid_row_pass2, NZ + 1, -1, true, "Island shading")
	WorkerThreadPool.wait_for_group_task_completion(task)
	for r in NZ + 1:
		_gn.append_array(_rows[r][0])
		_gc.append_array(_rows[r][1])
		_gz.append_array(_rows[r][2])
		_gb.append_array(_rows[r][3])
	_rows.clear()
	last_build_ms = Time.get_ticks_msec() - t0


static func _grid_row_pass1(r: int) -> void:
	var z := GRID_Z0 + r * CELL
	var hs := PackedFloat32Array()
	var ds := PackedFloat32Array()
	hs.resize(NX + 1)
	ds.resize(NX + 1)
	for c in NX + 1:
		var s := _eval(GRID_X0 + c * CELL, z)
		hs[c] = s.x
		ds[c] = s.y
	_rows[r] = [hs, ds]


static func _grid_row_pass2(r: int) -> void:
	var z := GRID_Z0 + r * CELL
	var ns := PackedVector3Array()
	var cs := PackedColorArray()
	var zs := PackedColorArray()
	var bs := PackedFloat32Array()
	bs.resize(NX + 1)
	ns.resize(NX + 1)
	cs.resize(NX + 1)
	zs.resize(NX + 1)
	var stride := NX + 1
	var rm := maxi(r - 1, 0)
	var rp := mini(r + 1, NZ)
	for c in NX + 1:
		var cm := maxi(c - 1, 0)
		var cp := mini(c + 1, NX)
		var i := r * stride + c
		var dx := (_gh[r * stride + cp] - _gh[r * stride + cm]) / ((cp - cm) * CELL)
		var dz := (_gh[rp * stride + c] - _gh[rm * stride + c]) / ((rp - rm) * CELL)
		ns[c] = Vector3(-dx, 1.0, -dz).normalized()
		var x := GRID_X0 + c * CELL
		var h := _gh[i]
		var d := _gd[i]
		var v := _n_var.get_noise_2d(x, z) * 0.5 + 0.5
		var slope := Vector2(dx, dz).length()
		var sand := _sand_weight(x, z, h, d)
		var rock := _rock_weight(h, slope)
		# --- Vegetation zones (shared by the terrain shader and the vegetation scatter) ---
		# Moisture: the easterly trade wind rains out on the windward (east) side and on the
		# mountain; valleys collect water; the leeward west and low hills stay dry.
		var lap := (_gh[r * stride + cm] + _gh[r * stride + cp] + _gh[rm * stride + c] + _gh[rp * stride + c]) * 0.25 - h
		var east := smoothstep(-1600.0, 2600.0, x)
		var moist := 0.34 + 0.5 * east + 0.42 * smoothstep(70.0, 260.0, h) + 0.32 * _n_moist.get_noise_2d(x, z) \
			+ clampf(lap * 0.12, -0.15, 0.3)
		moist = clampf(moist, 0.0, 1.0)
		var montane := smoothstep(195.0, 260.0, h) * (1.0 - smoothstep(355.0, 385.0, h))
		var dry := (1.0 - smoothstep(0.16, 0.5, moist)) * (1.0 - smoothstep(140.0, 220.0, h)) * (1.0 - 0.7 * _flat_weight(x, z))
		var vdist := Vector2(x - VILLAGE_CENTER.x, z - VILLAGE_CENTER.y).length()
		var cult := (1.0 - smoothstep(260.0, 520.0, vdist + 120.0 * _n_mangrove.get_noise_2d(x * 1.7, z * 1.7))) \
			* (1.0 - smoothstep(35.0, 70.0, h)) * smoothstep(25.0, 60.0, d)
		var mang := smoothstep(0.12, 0.38, _n_mangrove.get_noise_2d(x, z)) * smoothstep(-55.0, -8.0, d) \
			* (1.0 - smoothstep(20.0, 55.0, d)) * (1.0 - smoothstep(1.8, 3.2, h)) * smoothstep(0.35, 0.55, moist)
		mang *= 1.0 - _flat_weight(x, z)
		mang *= smoothstep(250.0, 400.0, vdist)
		# The airport's south shore and its beaches stay sandy (beach views, beach bar).
		mang *= smoothstep(900.0, 1200.0, Vector2(x - AirportLayout.RUNWAY_CENTER.x, z - AirportLayout.RUNWAY_CENTER.z).length())
		for cay in CAYS:  # mangroves only in the sheltered bays of the main island
			if _ellipse_dist(x, z, cay) > -150.0:
				mang = 0.0
		var jungle := smoothstep(30.0, 170.0, d) * smoothstep(0.33, 0.56, moist) * clampf(0.75 + 1.1 * v, 0.0, 1.0)
		jungle = maxf(jungle, montane * 0.9)
		jungle *= (1.0 - 0.95 * _flat_weight(x, z)) * (1.0 - 0.85 * cult)
		# Approach corridors are cleared of trees (vegetation.gd): show scrubland there, not
		# a dark canopy-coloured floor.
		var rax := absf(x - AirportLayout.RUNWAY_CENTER.x) - AirportLayout.RUNWAY_LENGTH * 0.5
		var rlat := absf(z - AirportLayout.RUNWAY_CENTER.z) - (70.0 + 0.12 * maxf(rax, 0.0))
		jungle *= 1.0 - 0.85 * smoothstep(0.0, 60.0, rax) * (1.0 - smoothstep(1300.0, 1500.0, rax)) \
			* (1.0 - smoothstep(-20.0, 30.0, rlat))
		jungle = clampf(jungle + mang * 0.6, 0.0, 1.0)
		# Stream beds: concave drainage lines (mostly the volcano's radial gullies) show
		# their stony bed and break the canopy into ribbons.
		var stream := smoothstep(1.2, 3.2, lap) * smoothstep(12.0, 40.0, h) * (1.0 - smoothstep(320.0, 360.0, h)) \
			* (1.0 - _flat_weight(x, z))
		rock = maxf(rock, 0.3 * stream)
		# Crater: bare ash / volcanic rock floor and inner walls (Life fumaroles sit there).
		var crater := 1.0 - smoothstep(150.0, 205.0, Vector2(x - PEAKS[0].x, z - PEAKS[0].y).length())
		rock = maxf(rock, crater)
		jungle *= 1.0 - crater
		# Bare upper cone: basalt / scree with grass showing through in patches.
		var bare := smoothstep(SUMMIT_BARE.x, SUMMIT_BARE.y, h)
		rock = maxf(rock, bare * (0.62 + 0.38 * v))
		jungle *= 1.0 - 0.92 * bare
		# Ravine beds collect water: dense, dark rainforest (vegetation scatter + crown tint).
		jungle = maxf(jungle, 0.95 * stream * (1.0 - crater) * (1.0 - bare))
		sand *= 1.0 - mang
		if h < 0.0:
			sand = 1.0 - mang * 0.8
			jungle = maxf(smoothstep(0.45, 0.75, v) * smoothstep(30.0, 150.0, -d), mang * 0.5)  # seagrass / mangrove
			rock = 0.0
		cs[c] = Color(sand, jungle, rock, v)
		zs[c] = Color(dry, montane, mang, cult)
		# Terrain curvature for the crown tint: > 0.5 in valleys / ravine beds, < 0.5 on ridges.
		bs[c] = 0.5 + 0.5 * clampf(lap / 8.0, -1.0, 1.0) if h > 0.0 else 0.5
	_rows[r] = [ns, cs, zs, bs]


## Bilinear height from the precomputed grid (matches the rendered mesh closely).
static func grid_height(x: float, z: float) -> float:
	ensure_grid()
	var fx := clampf((x - GRID_X0) / CELL, 0.0, NX - 0.001)
	var fz := clampf((z - GRID_Z0) / CELL, 0.0, NZ - 0.001)
	var c := int(fx)
	var r := int(fz)
	var tx := fx - c
	var tz := fz - r
	var i := r * (NX + 1) + c
	var h0 := lerpf(_gh[i], _gh[i + 1], tx)
	var h1 := lerpf(_gh[i + NX + 1], _gh[i + NX + 2], tx)
	return lerpf(h0, h1, tz)


## Nearest-sample grid lookups used by the vegetation scatter.
static func grid_index(x: float, z: float) -> int:
	var c := clampi(roundi((x - GRID_X0) / CELL), 0, NX)
	var r := clampi(roundi((z - GRID_Z0) / CELL), 0, NZ)
	return r * (NX + 1) + c


static func grid_coast_distance(i: int) -> float:
	return _gd[i]


static func grid_weights(i: int) -> Color:
	return _gc[i]


## Vegetation zones at a grid vertex: R dry/leeward scrub, G montane cloud forest,
## B mangrove, A cultivated (village gardens).
static func grid_zones(i: int) -> Color:
	return _gz[i]


## Terrain curvature at a grid vertex: 0.5 flat, > 0.5 valleys / ravine beds, < 0.5 ridges.
static func grid_curvature(i: int) -> float:
	return _gb[i]


static func grid_normal(i: int) -> Vector3:
	return _gn[i]


static func grid_heights() -> PackedFloat32Array:
	ensure_grid()
	return _gh


# ---------------------------------------------------------------- the mesh ---

## The terrain ShaderMaterial (Village adds its footpaths and the beach road to it).
var terrain_material: ShaderMaterial


func _ready() -> void:
	var t0 := Time.get_ticks_msec()
	ensure_grid()
	var mat := ShaderMaterial.new()
	terrain_material = mat
	_publish_zone_texture()
	mat.shader = load("res://shaders/terrain.gdshader")
	mat.set_shader_parameter("detail_tex", WorldNoiseTextures.detail_texture())
	mat.set_shader_parameter("albedo_tex", load("res://assets/terrain/terrain_albedo.jpg"))
	mat.set_shader_parameter("normal_tex", load("res://assets/terrain/terrain_normal.jpg"))
	var segs := road_segments()
	mat.set_shader_parameter("roads", segs)
	mat.set_shader_parameter("road_count", segs.size())
	mat.set_shader_parameter("road_width", ROAD_WIDTH)
	_coast_rect = _village_coast_rect()
	var idx0 := _grid_indices(CHUNK_CELLS)
	var idx1 := _grid_indices(LOD1_CELLS)
	var chunks := 0
	for cz in CHUNKS_Z:
		for cx in CHUNKS_X:
			var c0 := cx * CHUNK_CELLS
			var r0 := cz * CHUNK_CELLS
			var hmax := -1.0e9
			for r in range(r0, r0 + CHUNK_CELLS + 1, 2):
				for c in range(c0, c0 + CHUNK_CELLS + 1, 2):
					hmax = maxf(hmax, _gh[r * (NX + 1) + c])
			if hmax < -7.0:
				continue  # deep water only: the opaque deep ocean hides it anyway
			chunks += 1
			var lod0 := _chunk_instance(c0, r0, 1, idx0, mat)
			lod0.visibility_range_end = LOD0_RANGE
			# No hysteresis margins: with them a chunk that starts inside the margin band
			# showed neither LOD (a hole in the island from a static camera).
			lod0.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			lod0.name = "Chunk_%d_%d" % [cx, cz]
			add_child(lod0)
			var lod1 := _chunk_instance(c0, r0, LOD1_STRIDE, idx1, mat)
			lod1.visibility_range_begin = LOD0_RANGE
			lod1.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			lod1.name = "Chunk_%d_%d_far" % [cx, cz]
			add_child(lod1)
	for i in CAYS.size():
		add_child(_cay_patch(CAYS[i], mat, i))
	if _coast_rect.has_area():
		add_child(_coast_patch(_coast_rect, mat))
	print("Island: grid %d ms, %d chunks, total %d ms" % [last_build_ms, chunks, Time.get_ticks_msec() - t0])


## Vegetation zones for the plant shaders (global uniforms `veg_zone_tex` / `veg_zone_rect`,
## declared in project.godot): R = dry leeward scrub, G = montane cloud forest. Texel
## centres sit on the grid vertices. B = curvature (0.5 flat, valleys / ravine beds above,
## ridges below): crowns get darker in the beds and a little lighter on the ridges.
func _publish_zone_texture() -> void:
	var img := Image.create(NX + 1, NZ + 1, false, Image.FORMAT_RGB8)
	for r in NZ + 1:
		for c in NX + 1:
			var i := r * (NX + 1) + c
			var z := _gz[i]
			img.set_pixel(c, r, Color(z.r, z.g, _gb[i]))
	RenderingServer.global_shader_parameter_set("veg_zone_tex", ImageTexture.create_from_image(img))
	RenderingServer.global_shader_parameter_set("veg_zone_rect", Vector4(GRID_X0 - CELL * 0.5,
		GRID_Z0 - CELL * 0.5, (NX + 1) * CELL, (NZ + 1) * CELL))


## Village shore: the 20 m grid draws the waterline of the flat bay as big zigzag
## triangles. A fine 4 m patch covers the shore band (coarse LOD0 sunk underneath). Near the
## waterline it uses the exact height function with the same gentle ramp as the cays; away
## from it, and towards the patch border, it follows the grid surface exactly, so props
## placed with grid_height() stay on the ground and the border has no seam.
const COAST_PATCH_STEP := 4.0
const COAST_PATCH_BLEND := 16.0
static var _coast_rect := Rect2()


static func _village_coast_rect() -> Rect2:
	ensure_grid()
	var r := Rect2()
	var first := true
	for rr in NZ + 1:
		var z := GRID_Z0 + rr * CELL
		if absf(z - VILLAGE_CENTER.y) > 420.0:
			continue
		for c in NX + 1:
			var x := GRID_X0 + c * CELL
			if Vector2(x - VILLAGE_CENTER.x, z - VILLAGE_CENTER.y).length() > 420.0:
				continue
			if absf(_gd[rr * (NX + 1) + c]) > 30.0:
				continue
			if first:
				r = Rect2(x, z, 0.0, 0.0)
				first = false
			else:
				r = r.expand(Vector2(x, z))
	if first:
		return Rect2()
	r = r.grow(COAST_PATCH_BLEND + 24.0)
	r.position = (r.position / COAST_PATCH_STEP).floor() * COAST_PATCH_STEP
	r.size = (r.size / COAST_PATCH_STEP).ceil() * COAST_PATCH_STEP
	return r


## Bilinear sample of a per-grid-vertex colour array.
static func _grid_color(arr: PackedColorArray, x: float, z: float) -> Color:
	var fx := clampf((x - GRID_X0) / CELL, 0.0, NX - 0.001)
	var fz := clampf((z - GRID_Z0) / CELL, 0.0, NZ - 0.001)
	var c := int(fx)
	var r := int(fz)
	var i := r * (NX + 1) + c
	var c0 := arr[i].lerp(arr[i + 1], fx - c)
	var c1 := arr[i + NX + 1].lerp(arr[i + NX + 2], fx - c)
	return c0.lerp(c1, fz - r)


func _coast_patch(rect: Rect2, mat: Material) -> MeshInstance3D:
	var st := COAST_PATCH_STEP
	var nx := int(rect.size.x / st)
	var nz := int(rect.size.y / st)
	var w := nx + 1
	var center := rect.get_center()
	var hs := PackedFloat32Array()
	hs.resize(w * (nz + 1))
	var cols := PackedColorArray()
	var uv1 := PackedVector2Array()
	var uv2 := PackedVector2Array()
	for r in nz + 1:
		for c in nx + 1:
			var x := rect.position.x + c * st
			var z := rect.position.y + r * st
			var e := _eval(x, z)
			var d := e.y
			var grid_h := grid_height(x, z)
			var fine := lerpf(d * 0.012, e.x, smoothstep(6.0, 16.0, absf(d)))
			var edge := minf(minf(x - rect.position.x, rect.end.x - x), minf(z - rect.position.y, rect.end.y - z))
			var k := smoothstep(0.0, COAST_PATCH_BLEND, edge) * (1.0 - smoothstep(20.0, 40.0, absf(d)))
			hs[r * w + c] = lerpf(grid_h + 0.04, fine + 0.06, k)
			var cw := _grid_color(_gc, x, z)
			var zn := _grid_color(_gz, x, z)
			if fine < 0.0 and k > 0.5:
				cw.r = 1.0  # seafloor is sand
			cols.append(cw)
			uv1.append(Vector2(zn.r, zn.g))
			uv2.append(Vector2(zn.b, zn.a))
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	verts.resize(w * (nz + 1))
	norms.resize(w * (nz + 1))
	for r in nz + 1:
		for c in nx + 1:
			var i := r * w + c
			var hl := hs[r * w + maxi(c - 1, 0)]
			var hr := hs[r * w + mini(c + 1, nx)]
			var hu := hs[maxi(r - 1, 0) * w + c]
			var hd := hs[mini(r + 1, nz) * w + c]
			var dx := (hr - hl) / (st * float(mini(c + 1, nx) - maxi(c - 1, 0)))
			var dz := (hd - hu) / (st * float(mini(r + 1, nz) - maxi(r - 1, 0)))
			verts[i] = Vector3(rect.position.x + c * st - center.x, hs[i], rect.position.y + r * st - center.y)
			norms[i] = Vector3(-dx, 1.0, -dz).normalized()
	var idx := PackedInt32Array()
	for r in nz:
		for c in nx:
			var i00 := r * w + c
			idx.append_array([i00, i00 + 1, i00 + w, i00 + 1, i00 + w + 1, i00 + w])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_TEX_UV] = uv1
	arrays[Mesh.ARRAY_TEX_UV2] = uv2
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, mat)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.name = "CoastPatch_Village"
	mi.position = Vector3(center.x, 0.0, center.y)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	mi.visibility_range_end = LOD0_RANGE + CHUNK_CELLS * CELL * 0.71 + rect.size.length() * 0.5
	return mi


## The 20 m grid draws the small cays as octagons: a 4 m mesh from the exact height
## function lies a few cm above the coarse one around each cay (round, noisy shoreline).
func _cay_patch(cay: Vector4, mat: Material, index: int) -> MeshInstance3D:
	const STEP := 4.0
	var hx := cay.z + 60.0
	var hz := cay.w + 60.0
	var nx := int(ceilf(hx * 2.0 / STEP))
	var nz := int(ceilf(hz * 2.0 / STEP))
	var w := nx + 1
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var cols := PackedColorArray()
	var uvs := PackedVector2Array()
	var hs := PackedFloat32Array()
	hs.resize((nx + 3) * (nz + 3))
	# heights with a one-vertex border for the normals
	for r in nz + 3:
		for c in nx + 3:
			hs[r * (nx + 3) + c] = height_at(cay.x - hx + (c - 1) * STEP, cay.y - hz + (r - 1) * STEP)
	for r in nz + 1:
		for c in nx + 1:
			var x := cay.x - hx + c * STEP
			var z := cay.y - hz + r * STEP
			var e := _eval(x, z)
			var h := e.x
			var d := e.y
			var hi := (r + 1) * (nx + 3) + (c + 1)
			var dx := (hs[hi + 1] - hs[hi - 1]) / (2.0 * STEP)
			var dz := (hs[hi + nx + 3] - hs[hi - nx - 3]) / (2.0 * STEP)
			var v := _n_var.get_noise_2d(x, z) * 0.5 + 0.5
			var sand := _sand_weight(x, z, h, d)
			var jungle := 0.0
			if h < 0.0:
				sand = 1.0
				jungle = smoothstep(0.45, 0.75, v) * smoothstep(30.0, 150.0, -d)
			# height_at steps from 0 to -0.2 m at the waterline over almost flat sand, so the
			# mesh's waterline would follow the grid cells. Draw a gentle continuous ramp
			# across the coastline instead (visual only).
			var hv := lerpf(d * 0.012, h, smoothstep(6.0, 16.0, absf(d)))
			verts.append(Vector3(x - cay.x, hv + 0.06, z - cay.y))
			norms.append(Vector3(-dx, 1.0, -dz).normalized())
			cols.append(Color(sand, jungle, 0.0, v))
			uvs.append(Vector2.ZERO)
	var idx := PackedInt32Array()
	for r in nz:
		for c in nx:
			var i00 := r * w + c
			idx.append_array([i00, i00 + 1, i00 + w, i00 + 1, i00 + w + 1, i00 + w])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_TEX_UV2] = uvs
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, mat)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.name = "CayPatch_%d" % index
	# Visibility ranges are measured from the node, so it sits at the cay centre.
	mi.position = Vector3(cay.x, 0.0, cay.y)
	# Stays on while any LOD0 chunk under it (sunk there) can be on: chunk half-diagonal.
	mi.visibility_range_end = LOD0_RANGE + CHUNK_CELLS * CELL * 0.71 + maxf(cay.z, cay.w)
	return mi


## Index buffer for an n x n cell grid plus a skirt ring (shared by all chunks).
static func _grid_indices(n: int) -> PackedInt32Array:
	var idx := PackedInt32Array()
	var w := n + 1
	for r in n:
		for c in n:
			var i00 := r * w + c
			var i10 := i00 + 1
			var i01 := i00 + w
			var i11 := i01 + 1
			idx.append_array([i00, i10, i01, i10, i11, i01])
	# Skirt: ring vertices follow the grid vertices (perimeter order), offset by w*w.
	var ring := _perimeter(n)
	var base := w * w
	var m := ring.size()
	for k in m:
		var a := ring[k]
		var b := ring[(k + 1) % m]
		var a2 := base + k
		var b2 := base + (k + 1) % m
		# Both windings so the skirt is visible from either side.
		idx.append_array([a, b, a2, b, b2, a2, a, a2, b, b, a2, b2])
	return idx


static func _perimeter(n: int) -> PackedInt32Array:
	var w := n + 1
	var ring := PackedInt32Array()
	for c in n:
		ring.append(c)
	for r in n:
		ring.append(r * w + n)
	for c in range(n, 0, -1):
		ring.append(n * w + c)
	for r in range(n, 0, -1):
		ring.append(r * w)
	return ring


func _chunk_instance(c0: int, r0: int, stride: int, idx: PackedInt32Array, mat: Material) -> MeshInstance3D:
	var n := CHUNK_CELLS if stride == 1 else LOD1_CELLS
	var w := n + 1
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var cols := PackedColorArray()
	var uv1 := PackedVector2Array()
	var uv2 := PackedVector2Array()
	verts.resize(w * w)
	norms.resize(w * w)
	cols.resize(w * w)
	uv1.resize(w * w)
	uv2.resize(w * w)
	var paved := paved_rects()
	var k := 0
	for rr in w:
		var r := r0 + rr * stride
		var z := GRID_Z0 + r * CELL
		for cc in w:
			var c := c0 + cc * stride
			var gi := r * (NX + 1) + c
			var x := GRID_X0 + c * CELL
			var y := _gh[gi]
			# Sink the terrain a little under the paved surfaces (visual only).
			for pr in paved:
				if pr.grow(3.0).has_point(Vector2(x, z)):
					y -= 0.35
					break
			# Under a cay patch (fine 4 m mesh, see _cay_patch) the coarse LOD0 grid would
			# poke through along the waterline as a zigzag: sink it out of the way.
			if stride == 1 and _coast_rect.grow(-COAST_PATCH_BLEND).has_point(Vector2(x, z)) and absf(_gd[gi]) < 60.0:
				y -= 1.5
			if stride == 1:
				for cay in CAYS:
					if absf(x - cay.x) < cay.z + 40.0 and absf(z - cay.y) < cay.w + 40.0:
						y -= 1.5
						break
			verts[k] = Vector3(x, y, z)
			norms[k] = _gn[gi]
			cols[k] = _gc[gi]
			var zn := _gz[gi]
			uv1[k] = Vector2(zn.r, zn.g)
			uv2[k] = Vector2(zn.b, zn.a)
			k += 1
	for p in _perimeter(n):
		verts.append(verts[p] - Vector3(0.0, SKIRT_DEPTH, 0.0))
		norms.append(norms[p])
		cols.append(cols[p])
		uv1.append(uv1[p])
		uv2.append(uv2[p])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_COLOR] = cols
	arrays[Mesh.ARRAY_TEX_UV] = uv1
	arrays[Mesh.ARRAY_TEX_UV2] = uv2
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, mat)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	return mi
