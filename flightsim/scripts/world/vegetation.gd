extends Node3D
## Island vegetation (real CC0 plant models, see assets/CREDITS.md) and the harbour village.
##
## Zones (Island.grid_zones / grid_weights, shared with the terrain shader): beach strand
## (coconut palms in leaning groups, sea-grape bushes), mangroves in sheltered bays, closed
## lowland rainforest on the wet windward side (emergent kapoks, canopy trees, breadfruit,
## tree ferns, banana, dense undergrowth), montane cloud forest on the volcano (short twisted
## trees, tree ferns, ferns), dry leeward scrub (thorn bushes, aloe "cacti", umbrella trees),
## cultivated gardens round the village (banana plots, breadfruit, flamboyants).
##
## LOD: every plant exists twice —
## * near: the baked model (assets/vegetation/meshes, ~0.4-2.3k triangles) in one global
##   MultiMesh per species whose buffer is rebuilt from 80 m cells around the camera when it
##   moves (so only plants within the near range are ever submitted);
## * far: a camera-facing impostor quad (baked 8x3+1 view sheet with normals) in chunked
##   MultiMeshes (FarBig_*, FarMid_*, FarSmall_*, with visibility ranges).
## Both shaders know the camera position; the hand-over is per instance with a dithered
## cross-fade. Quality presets scale density (position hash, same plants in both LODs) and
## ranges through apply_vegetation_quality(); GraphicsSettings calls it.

const SEED := 4242
const WIND_DIR := Vector2(-1.0, 0.12)  ## easterly trade wind blows towards the west
## Near-mesh ranges per LOD group at HIGH (metres from the camera).
const TREE_NEAR := 100.0
const PALM_NEAR := 180.0
const BUSH_NEAR := 80.0
const SMALL_NEAR := 60.0
const FAR_RANGE := 7000.0
const FAR_MID := 1800.0
const FAR_SMALL := 420.0
const FADE := 18.0
const CELL := 80.0               ## near-set cell size
const FAR_CHUNK_BIG := 1920.0
const FAR_CHUNK_MID := 960.0
const FAR_CHUNK_SMALL := 480.0
const SHADOW_NEAR := 80.0  ## near trees / palms / rocks closer than this cast shadows
const REBUILD_MOVE := 12.0       ## rebuild the near sets after the camera moved this far

enum Group { TREE, PALM, BUSH, SMALL }
const GROUP_NEAR := [TREE_NEAR, PALM_NEAR, BUSH_NEAR, SMALL_NEAR]

## Logical species: plant mesh, target height range (m), LOD group, far range, shadows.
const SPECIES := [
	{"id": "canopy", "plant": "island_tree_01", "h": [11.0, 19.0], "group": Group.TREE, "far": FAR_RANGE},
	{"id": "umbrella", "plant": "island_tree_02", "h": [9.0, 15.0], "group": Group.TREE, "far": FAR_RANGE},
	{"id": "kapok", "plant": "jacaranda_tree", "h": [24.0, 34.0], "group": Group.TREE, "far": FAR_RANGE},
	{"id": "twisted", "plant": "island_tree_03", "h": [6.0, 11.0], "group": Group.TREE, "far": FAR_RANGE},
	{"id": "midtree", "plant": "tree_small_02", "h": [7.0, 11.0], "group": Group.TREE, "far": FAR_RANGE},
	{"id": "breadfruit", "plant": "pachira", "h": [6.0, 10.0], "group": Group.TREE, "far": FAR_RANGE},
	{"id": "mangrove", "plant": "mangrove", "h": [5.0, 8.0], "group": Group.TREE, "far": FAR_RANGE},
	{"id": "palm_a", "plant": "palm_a", "s": [0.8, 1.2], "group": Group.PALM, "far": 4500.0},
	{"id": "palm_b", "plant": "palm_b", "s": [0.8, 1.15], "group": Group.PALM, "far": 4500.0},
	{"id": "palm_c", "plant": "palm_c", "s": [0.8, 1.2], "group": Group.PALM, "far": 4500.0},
	{"id": "banana", "plant": "banana", "s": [0.9, 1.4], "group": Group.BUSH, "far": FAR_MID},
	{"id": "treefern", "plant": "tree_fern", "s": [0.8, 1.5], "group": Group.BUSH, "far": FAR_MID},
	{"id": "scrubtree", "plant": "searsia", "h": [2.5, 5.0], "group": Group.BUSH, "far": FAR_MID},
	{"id": "aloe", "plant": "quiver", "h": [2.2, 4.5], "group": Group.BUSH, "far": FAR_MID},
	{"id": "seagrape", "plant": "shrub_02", "h": [1.4, 3.2], "group": Group.BUSH, "far": FAR_MID},
	{"id": "thornbush", "plant": "rooibos", "h": [0.9, 2.2], "group": Group.SMALL, "far": FAR_SMALL},
	{"id": "fern", "plant": "fern_02", "h": [0.8, 1.7], "group": Group.SMALL, "far": FAR_SMALL},
	{"id": "calathea", "plant": "calathea", "h": [0.6, 1.3], "group": Group.SMALL, "far": FAR_SMALL},
	{"id": "grass", "plant": "grass_tall", "h": [0.6, 1.4], "group": Group.SMALL, "far": 0.0},
	{"id": "rockshelf", "plant": "rock_shelf", "s": [0.2, 0.45], "group": Group.TREE, "far": 3500.0, "rock": true},
	{"id": "boulder", "plant": "boulder", "h": [1.2, 3.8], "group": Group.BUSH, "far": FAR_MID, "rock": true},
	{"id": "boulder_dark", "plant": "boulder_dark", "h": [0.9, 3.2], "group": Group.BUSH, "far": FAR_MID, "rock": true},
]

## Density knob for quality presets (1 = full). Scales all instances alike.
static var density_scale := 1.0

var counts := {}
var _sp_index := {}               # id -> species index
var _sp_scale_base: Array = []    # per species: model height (for target heights)
var _sp_ok: Array[bool] = []      # species whose baked plant exists
var _mats: Array[ShaderMaterial] = []   # per group
var _imp_mat: ShaderMaterial
var _near_mmi: Array = []         # per species MultiMeshInstance3D (no shadows)
var _near_shadow_mmi: Array = []  # per species: shadow-casting twin for plants within SHADOW_NEAR, or null
var _cells: Array = []            # per species: Dictionary cell key -> [4 PackedFloat32Array] (20-float records by density quarter)
var _cell_y: Dictionary = {}      # cell key -> mean ground height
var _last_rebuild := Vector3(INF, INF, INF)
var _density := 1.0
var _dist := 1.0
var _exclusions: Array[Vector3] = []  # x, z, radius
var _path_segs := PackedVector4Array()  # village footpaths (kept clear)
var _path_box := Rect2()
var _village_center := Vector3(1160.0, 0.0, 600.0)
var _roads: Array = []            # polylines (PackedVector2Array) kept free of trees


func _ready() -> void:
	var t0 := Time.get_ticks_msec()
	Island.ensure_grid()
	_village_center = Vector3(Island.VILLAGE_CENTER.x, 0.0, Island.VILLAGE_CENTER.y)
	_build_materials()
	_build_village()
	_add_life_exclusions()
	var t1 := Time.get_ticks_msec()
	_scatter()
	var total := 0
	for k in counts:
		total += counts[k]
	print("Vegetation: village %d ms, scatter %d ms, %d plants %s" % [t1 - t0, Time.get_ticks_msec() - t1, total, str(counts)])


func _process(_delta: float) -> void:
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var p := cam.global_position
	for m in _mats:
		m.set_shader_parameter("cam_pos", p)
	_imp_mat.set_shader_parameter("cam_pos", p)
	if p.distance_to(_last_rebuild) > REBUILD_MOVE:
		_rebuild_near(p)


# --------------------------------------------------------------- materials ---

func _build_materials() -> void:
	var atlas: Texture2D = load("res://assets/vegetation/textures/veg_albedo.webp")
	for g in 4:
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/veg_near.gdshader")
		m.set_shader_parameter("atlas", atlas)
		m.set_shader_parameter("near_range", GROUP_NEAR[g])
		m.set_shader_parameter("fade", FADE)
		m.set_shader_parameter("wind_dir", WIND_DIR)
		m.set_shader_parameter("atlas_grid", float(PlantDB.ATLAS_GRID))
		m.set_shader_parameter("wind_strength", 1.6 if g == Group.PALM else 1.0)
		_mats.append(m)
	_imp_mat = ShaderMaterial.new()
	_imp_mat.shader = load("res://shaders/veg_impostor.gdshader")
	_imp_mat.set_shader_parameter("imp_albedo", load("res://assets/vegetation/textures/veg_imp_albedo.webp"))
	_imp_mat.set_shader_parameter("imp_normal", load("res://assets/vegetation/textures/veg_imp_normal.webp"))
	_imp_mat.set_shader_parameter("fade", FADE)
	var sheet: Vector2 = PlantDB.IMP_SHEET
	_imp_mat.set_shader_parameter("sheet_cell", Vector2(128.0 / sheet.x, 128.0 / sheet.y))
	var boxes := PackedVector4Array()
	var rects := PackedVector4Array()
	for i in SPECIES.size():
		var sp: Dictionary = SPECIES[i]
		_sp_index[sp.id] = i
		counts[sp.id] = 0
		if not PlantDB.PLANTS.has(sp.plant):
			push_warning("Vegetation: plant '%s' missing from PlantDB" % sp.plant)
			_sp_scale_base.append(1.0)
			_sp_ok.append(false)
			boxes.append(Vector4.ZERO)
			rects.append(Vector4.ZERO)
			continue
		_sp_ok.append(true)
		var pl: Dictionary = PlantDB.PLANTS[sp.plant]
		_sp_scale_base.append(float(pl.height))
		var c: Array = pl.imp_center
		boxes.append(Vector4(c[0], c[1], c[2], pl.imp_half))
		var r: Array = pl.imp_rect
		rects.append(Vector4(r[0], r[1], GROUP_NEAR[sp.group], sp.far))
		counts[sp.id] = 0
	_imp_mat.set_shader_parameter("species_box", boxes)
	_imp_mat.set_shader_parameter("species_rect", rects)


# ----------------------------------------------------------------- quality ---

## Called by GraphicsSettings: density 0..1 (position hash), dist scales the ranges.
func apply_vegetation_quality(density: float, dist: float) -> void:
	_density = density
	_dist = dist
	for g in 4:
		_mats[g].set_shader_parameter("near_range", GROUP_NEAR[g] * dist)
	_imp_mat.set_shader_parameter("range_scale", dist)
	for c in get_children():
		var mmi := c as MultiMeshInstance3D
		if mmi == null or not String(mmi.name).begins_with("Far"):
			continue
		if not mmi.has_meta("vis0"):
			mmi.set_meta("vis0", mmi.visibility_range_end)
			mmi.set_meta("reach", mmi.get_meta("reach", 0.0))
		var e0: float = mmi.get_meta("vis0")
		var reach: float = mmi.get_meta("reach")
		mmi.visibility_range_end = maxf(e0 - reach * (1.0 - dist), 1.0)
		GraphicsSettings._apply_density(mmi.multimesh, density)
	_last_rebuild = Vector3(INF, INF, INF)


# -------------------------------------------------------------- near sets ---

func _cell_key(x: float, z: float) -> int:
	return int(floorf((x - Island.GRID_X0) / CELL)) + int(floorf((z - Island.GRID_Z0) / CELL)) * 1000


func _rebuild_near(p: Vector3) -> void:
	_last_rebuild = p
	var quarters := clampi(ceili(_density * 4.0 - 0.001), 1, 4)
	var shadow_r := SHADOW_NEAR * _dist
	var half_diag := CELL * 0.71
	for si in SPECIES.size():
		var mmi: MultiMeshInstance3D = _near_mmi[si]
		if mmi == null:
			continue
		var smi: MultiMeshInstance3D = _near_shadow_mmi[si]
		var reach: float = GROUP_NEAR[SPECIES[si].group] * _dist + CELL * 0.75
		var cells: Dictionary = _cells[si]
		var buf := PackedFloat32Array()
		var sbuf := PackedFloat32Array()
		var c0 := int(floorf((p.x - reach - Island.GRID_X0) / CELL))
		var c1 := int(floorf((p.x + reach - Island.GRID_X0) / CELL))
		var r0 := int(floorf((p.z - reach - Island.GRID_Z0) / CELL))
		var r1 := int(floorf((p.z + reach - Island.GRID_Z0) / CELL))
		for r in range(maxi(r0, 0), r1 + 1):
			for c in range(maxi(c0, 0), c1 + 1):
				var key := c + r * 1000
				if not cells.has(key):
					continue
				var cx := Island.GRID_X0 + (c + 0.5) * CELL
				var cz := Island.GRID_Z0 + (r + 0.5) * CELL
				var cy: float = _cell_y.get(key, 0.0)
				var dc := Vector3(cx - p.x, cy - p.y, cz - p.z).length()
				if dc > reach:
					continue
				# Records are stored by density quarter (position hash, as GraphicsSettings
				# thins the impostor MultiMeshes), so lower presets drop the same plants.
				var parts: Array = cells[key]
				for q in quarters:
					var recs: PackedFloat32Array = parts[q]
					if smi == null or dc - half_diag > shadow_r:
						buf.append_array(recs)
					elif dc + half_diag < shadow_r:
						sbuf.append_array(recs)
					else:
						for o in range(0, recs.size(), 20):
							var dx := recs[o + 3] - p.x
							var dy := recs[o + 7] - p.y
							var dz := recs[o + 11] - p.z
							if dx * dx + dy * dy + dz * dz < shadow_r * shadow_r:
								sbuf.append_array(recs.slice(o, o + 20))
							else:
								buf.append_array(recs.slice(o, o + 20))
		_fill(mmi, buf)
		if smi:
			_fill(smi, sbuf)


func _fill(mmi: MultiMeshInstance3D, buf: PackedFloat32Array) -> void:
	var mm := mmi.multimesh
	@warning_ignore("integer_division")
	var n := buf.size() / 20
	if n == 0:
		mmi.visible = false
		return
	mmi.visible = true
	if mm.instance_count != n:
		mm.instance_count = n
	mm.buffer = buf


# ----------------------------------------------------------------- scatter ---

func _excluded(x: float, z: float, small: bool, strip := -1.0) -> bool:
	var rc := AirportLayout.RUNWAY_CENTER
	var dz := absf(z - rc.z)
	var ax := absf(x - rc.x)
	var half_len := AirportLayout.RUNWAY_LENGTH * 0.5
	# Runway strip and the approach / departure corridors (no tall vegetation).
	if strip < 0.0:
		strip = 45.0 if small else 75.0
	if ax < half_len + 120.0 and dz < strip:
		return true
	if not small and ax >= half_len and ax < half_len + 1500.0 and dz < 60.0 + 0.12 * (ax - half_len):
		return true
	# Apron, buildings and the taxiways.
	var ac := AirportLayout.APRON_CENTER
	var asz := AirportLayout.APRON_SIZE
	if absf(x - ac.x) < asz.x * 0.5 + 25.0 and z > ac.z - asz.y * 0.5 - 40.0 and z < rc.z:
		return true
	for e in _exclusions:
		if Vector2(x - e.x, z - e.y).length_squared() < e.z * e.z:
			return true
	var pt := Vector2(x, z)
	if _path_box.has_point(pt):
		for sg in _path_segs:
			var cp := Geometry2D.get_closest_point_to_segment(pt, Vector2(sg.x, sg.y), Vector2(sg.z, sg.w))
			if cp.distance_squared_to(pt) < 6.0:
				return true
	# Dirt roads.
	var clear := 3.5 if small else 6.5
	for road in Island.ROADS:
		for i in road.size() - 1:
			var a: Vector2 = road[i]
			var b: Vector2 = road[i + 1]
			if x < minf(a.x, b.x) - clear or x > maxf(a.x, b.x) + clear \
					or z < minf(a.y, b.y) - clear or z > maxf(a.y, b.y) + clear:
				continue
			if Geometry2D.get_closest_point_to_segment(pt, a, b).distance_to(pt) < clear:
				return true
	return false


# Per-band scatter results (filled by worker threads, merged on the main thread).
var _band_near: Array = []
var _band_far: Array = []
var _band_counts: Array = []
var _band_noise: Array = []  ## per band: private noise copies, made on the main thread
var _noise_grove: FastNoiseLite
var _noise_clump: FastNoiseLite
var _noise_species: FastNoiseLite
var _noise_plot: FastNoiseLite


## Footpaths: a minimum spanning tree over the house doors, the jetty and the end of the
## village road, drawn by the terrain shader (`paths`) and kept free of plants.
func _add_footpaths(doors: Array[Vector2], jetty: Vector2) -> void:
	var nodes: Array[Vector2] = [Island.VILLAGE_CENTER, jetty]
	nodes.append_array(doors)
	var inside := [0]
	var segs := PackedVector4Array()
	while inside.size() < nodes.size() and segs.size() < 32:
		var best := Vector2i(-1, -1)
		var bd := INF
		for i in inside:
			for j in nodes.size():
				if inside.has(j):
					continue
				var dd := nodes[i].distance_squared_to(nodes[j])
				if dd < bd:
					bd = dd
					best = Vector2i(i, j)
		inside.append(best.y)
		var a := nodes[best.x]
		var b := nodes[best.y]
		segs.append(Vector4(a.x, a.y, b.x, b.y))
		_path_box = Rect2(a, Vector2.ZERO) if segs.size() == 1 else _path_box.expand(a)
		_path_box = _path_box.expand(b)
	_path_segs = segs
	_path_box = _path_box.grow(4.0)
	var isl := get_parent().get_node_or_null("Island") if get_parent() else null
	var mat: ShaderMaterial = isl.get("terrain_material") if isl else null
	if mat:
		mat.set_shader_parameter("paths", segs)
		mat.set_shader_parameter("path_count", segs.size())


## Keeps plants and rocks off the Life module's sites (beach bar, castaway text, waterfall,
## volcano letters, cays, lighthouse, crash site).
func _add_life_exclusions() -> void:
	for e: Vector3 in LifeLayout.exclusion_zones():
		_exclusions.append(e)


func _scatter() -> void:
	_noise_grove = FastNoiseLite.new()
	_noise_grove.seed = SEED + 7
	_noise_grove.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	_noise_grove.frequency = 1.0 / 260.0
	_noise_grove.fractal_octaves = 3
	_noise_grove.domain_warp_enabled = true
	_noise_grove.domain_warp_amplitude = 70.0
	_noise_grove.domain_warp_frequency = 1.0 / 300.0
	_noise_clump = FastNoiseLite.new()
	_noise_clump.seed = SEED + 13
	_noise_clump.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	_noise_clump.frequency = 1.0 / 45.0
	_noise_clump.fractal_octaves = 2
	_noise_species = FastNoiseLite.new()
	_noise_species.seed = SEED + 29
	_noise_species.frequency = 1.0 / 380.0
	_noise_plot = FastNoiseLite.new()
	_noise_plot.seed = SEED + 41
	_noise_plot.noise_type = FastNoiseLite.TYPE_CELLULAR
	_noise_plot.frequency = 1.0 / 70.0
	_noise_plot.cellular_return_type = FastNoiseLite.RETURN_CELL_VALUE

	var rows_per_band := int(CELL / Island.CELL)
	var bands := ceili(float(Island.NZ) / rows_per_band)
	_band_near.resize(bands)
	_band_far.resize(bands)
	_band_counts.resize(bands)
	_band_cell_y.resize(bands)
	# Private noise copies per band, duplicated here: FastNoiseLite is not safe to share
	# between threads, and Resource.duplicate() itself is not safe to run concurrently
	# (a band occasionally got a broken copy, so the scatter was not deterministic).
	_band_noise.clear()
	for b in bands:
		_band_noise.append([_noise_grove.duplicate(), _noise_clump.duplicate(),
			_noise_species.duplicate(), _noise_plot.duplicate()])
	var task := WorkerThreadPool.add_group_task(_scatter_band.bind(rows_per_band), bands, -1, true, "Vegetation scatter")
	WorkerThreadPool.wait_for_group_task_completion(task)

	# Merge: near cells are disjoint per band; far chunks are appended.
	_cells.clear()
	for si in SPECIES.size():
		_cells.append({})
	var far := [{}, {}, {}]  # big / mid / small: chunk key -> PackedFloat32Array
	for b in bands:
		var bn: Array = _band_near[b]
		for si in SPECIES.size():
			var d: Dictionary = bn[si]
			var cs: Dictionary = _cells[si]
			for key in d:
				var parts: Array = d[key]
				# A cell can straddle bands (and jittered plants spill over): append, never
				# replace.
				if cs.has(key):
					var old: Array = cs[key]
					for q in 4:
						var pa: PackedFloat32Array = old[q]
						pa.append_array(PackedFloat32Array(parts[q]))
						old[q] = pa
				else:
					cs[key] = [PackedFloat32Array(parts[0]), PackedFloat32Array(parts[1]),
						PackedFloat32Array(parts[2]), PackedFloat32Array(parts[3])]
		var bf: Array = _band_far[b]
		for k in 3:
			var d: Dictionary = bf[k]
			for key in d:
				if far[k].has(key):
					(far[k][key] as Array).append_array(d[key])
				else:
					far[k][key] = d[key]
		var bc: Dictionary = _band_counts[b]
		for id in bc:
			counts[id] += bc[id]
		for key in _band_cell_y[b]:
			var yb: float = _band_cell_y[b][key]
			_cell_y[key] = (_cell_y[key] + yb) * 0.5 if _cell_y.has(key) else yb
	_band_near.clear()
	_band_far.clear()
	_band_noise.clear()

	# Near MultiMeshes: one per species, buffers filled by _rebuild_near().
	for si in SPECIES.size():
		var sp: Dictionary = SPECIES[si]
		if counts[sp.id] == 0:
			_near_mmi.append(null)
			_near_shadow_mmi.append(null)
			continue
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.use_custom_data = true
		mm.mesh = load("res://assets/vegetation/meshes/%s.res" % sp.plant)
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "Near_%s" % sp.id
		mmi.multimesh = mm
		mmi.material_override = _mats[sp.group]
		# The set always surrounds the camera: never frustum-cull the whole instance.
		mmi.extra_cull_margin = 16384.0
		mmi.visible = false
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mmi)
		_near_mmi.append(mmi)
		# Trees, palms and rocks close to the camera also get a shadow-casting twin (the
		# shadow pass is what made dense forest expensive); farther ones and bushes don't.
		var casts: bool = sp.group == Group.TREE or sp.group == Group.PALM or sp.get("rock", false)
		if casts:
			var mm2 := MultiMesh.new()
			mm2.transform_format = MultiMesh.TRANSFORM_3D
			mm2.use_colors = true
			mm2.use_custom_data = true
			mm2.mesh = mm.mesh
			var smi := MultiMeshInstance3D.new()
			smi.name = "NearShadow_%s" % sp.id
			smi.multimesh = mm2
			smi.material_override = _mats[sp.group]
			smi.extra_cull_margin = 16384.0
			smi.visible = false
			smi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			add_child(smi)
			_near_shadow_mmi.append(smi)
		else:
			_near_shadow_mmi.append(null)

	# Far impostors.
	var quad := _impostor_quad()
	var chunk_sizes := [FAR_CHUNK_BIG, FAR_CHUNK_MID, FAR_CHUNK_SMALL]
	var reaches := [FAR_RANGE, FAR_MID, FAR_SMALL]
	var names := ["FarBig", "FarMid", "FarSmall"]
	for k in 3:
		for key in far[k]:
			var buf := PackedFloat32Array(far[k][key])
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.use_colors = true
			mm.use_custom_data = true
			mm.mesh = quad
			@warning_ignore("integer_division")
			mm.instance_count = buf.size() / 20
			mm.buffer = buf
			var mmi := MultiMeshInstance3D.new()
			mmi.name = "%s_%d" % [names[k], key]
			mmi.multimesh = mm
			mmi.material_override = _imp_mat
			mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			mmi.visibility_range_end = reaches[k] + chunk_sizes[k] * 0.75
			mmi.set_meta("reach", reaches[k])
			# Quads are built in the shader around each plant: grow the culling box.
			mmi.extra_cull_margin = 40.0
			add_child(mmi)


var _band_cell_y: Array = []


## One band = one row of near cells (CELL / Island.CELL grid rows). Thread-safe: reads the
## island grid and noises, writes only its own result slots.
func _scatter_band(band: int, rows_per_band: int) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = SEED + band * 7919
	var near: Array = []
	for si in SPECIES.size():
		near.append({})
	var far := [{}, {}, {}]
	var cnt := {}
	for sp in SPECIES:
		cnt[sp.id] = 0
	var cell_y := {}
	var cell_n := {}
	var ds := clampf(density_scale, 0.1, 2.0)
	var stride := Island.NX + 1
	var heights := Island.grid_heights()
	var noises: Array = _band_noise[band]
	var n_grove := noises[0] as FastNoiseLite
	var n_clump := noises[1] as FastNoiseLite
	var n_species := noises[2] as FastNoiseLite
	var n_plot := noises[3] as FastNoiseLite
	var r_start := maxi(band * rows_per_band, 1)
	var r_end := mini((band + 1) * rows_per_band, Island.NZ)
	var probs := PackedFloat32Array()
	probs.resize(SPECIES.size())
	var idx := _sp_index
	for r in range(r_start, r_end):
		for c in range(1, Island.NX):
			var gi := r * stride + c
			var h := heights[gi]
			if h < -1.2:
				continue
			var wts := Island.grid_weights(gi)
			var zn := Island.grid_zones(gi)
			var d := Island.grid_coast_distance(gi)
			var nrm := Island.grid_normal(gi)
			var cx := Island.GRID_X0 + c * Island.CELL
			var cz := Island.GRID_Z0 + r * Island.CELL
			var mang := zn.b
			var spn := n_species.get_noise_2d(cx, cz)
			probs.fill(0.0)
			# Rocks: shelves along rocky stretches of coast, boulders on steep / volcanic ground.
			var rocky_coast := smoothstep(0.15, 0.4, spn) * (1.0 - smoothstep(10.0, 45.0, d)) * smoothstep(-25.0, -2.0, d) \
				* (1.0 - mang)
			var spire := 1.0 - smoothstep(Island.SPIRE.z * 0.6, Island.SPIRE.z * 1.6,
				Vector2(cx - Island.SPIRE.x, cz - Island.SPIRE.y).length())
			rocky_coast = maxf(rocky_coast, spire * (1.0 - smoothstep(20.0, 80.0, d)))
			probs[idx.rockshelf] = 0.35 * rocky_coast
			var rockiness := clampf(wts.b * 1.4 + (1.0 - nrm.y) * 1.5, 0.0, 1.0)
			# Upper volcano: only sparse dark basalt (the pale boulders read as litter there).
			var upper := smoothstep(190.0, 250.0, h)
			probs[idx.boulder] = (0.5 * rockiness * (1.0 - zn.g * 0.5) + 0.4 * rocky_coast + 0.05 * zn.r) * (1.0 - upper)
			probs[idx.boulder_dark] = 0.6 * rockiness * smoothstep(150.0, 300.0, h) * (1.0 - 0.55 * upper) \
				+ 0.3 * rocky_coast + 0.4 * spire
			var steep := h < 0.5 and mang < 0.2 or nrm.y < 0.6 or wts.b > (0.8 if zn.g > 0.3 else 0.5)
			var g := n_grove.get_noise_2d(cx, cz)
			var cl := n_clump.get_noise_2d(cx, cz)
			var dry := zn.r
			var mont := zn.g
			var cult := zn.a
			var sand := wts.r
			var forest := wts.g * (1.0 - mang)
			# Groves and clearings: closed canopy where the noise is high, glades between.
			var closed := clampf(forest * (0.75 + 1.6 * g + 0.5 * cl) + forest * forest * 0.4, 0.0, 1.0)
			var lowland := 1.0 - mont
			# --- rainforest (multi-layer) ---
			probs[idx.canopy] = 3.0 * closed * lowland * (0.6 + 0.4 * smoothstep(-0.3, 0.3, spn))
			probs[idx.umbrella] = 1.2 * closed * lowland * (0.6 + 0.4 * smoothstep(0.3, -0.3, spn)) + 0.12 * dry * (1.0 - sand)
			probs[idx.kapok] = 0.07 * closed * lowland * smoothstep(0.2, 0.6, forest)
			probs[idx.midtree] = 0.7 * closed * lowland + 0.4 * mont
			probs[idx.breadfruit] = 0.35 * closed * lowland + 0.3 * cult
			probs[idx.treefern] = 0.35 * closed * smoothstep(60.0, 220.0, h) + 1.3 * mont
			probs[idx.banana] = 0.12 * closed * lowland + 1.4 * cult * smoothstep(0.1, 0.4, n_plot.get_noise_2d(cx, cz))
			probs[idx.twisted] = 3.6 * mont * (0.75 + 0.5 * clampf(g + 0.5, 0.0, 1.0))
			# undergrowth (near-only meshes; hidden under the canopy but visible at the edges / low)
			probs[idx.fern] = 2.0 * closed + 3.0 * mont + 0.3 * (1.0 - dry) * (1.0 - sand)
			probs[idx.calathea] = 1.4 * closed * lowland
			probs[idx.seagrape] = 0.5 * (1.0 - dry) * (1.0 - sand) * (1.0 - closed) + 0.4 * cult \
				+ 0.9 * sand * smoothstep(15.0, 45.0, d) * (1.0 - smoothstep(90.0, 140.0, d))
			# --- dry leeward scrub ---
			var scrub := dry * (1.0 - sand) * (1.0 - forest)
			probs[idx.scrubtree] = 0.55 * scrub * (0.6 + 0.8 * clampf(cl + 0.5, 0.0, 1.0))
			probs[idx.thornbush] = 2.2 * scrub * (0.5 + clampf(cl + 0.5, 0.0, 1.0))
			probs[idx.aloe] = 0.22 * scrub
			# --- mangroves ---
			probs[idx.mangrove] = 5.0 * mang
			# --- beach strand palms (leaning groups) + a few inland / in gardens ---
			var p_palm := 0.0
			if d < 170.0 and h < 30.0 and mang < 0.3:
				p_palm = 1.3 * (1.0 - smoothstep(50.0, 170.0, d)) * smoothstep(0.5, 1.4, h)
				p_palm *= clampf(1.0 + 2.6 * cl + 1.2 * g, 0.0, 3.0)
			p_palm += 0.08 * (1.0 - forest) * (1.0 - dry) * clampf(1.0 + 3.0 * cl, 0.0, 3.0) + 0.5 * cult + 0.06 * closed * lowland
			probs[idx.palm_a] = p_palm * 0.45
			probs[idx.palm_b] = p_palm * 0.35
			probs[idx.palm_c] = p_palm * 0.2
			# Approach / departure corridors: trees are cleared there, keep it as dense
			# low scrub so the cut does not read as a bald lawn.
			var rax := absf(cx - AirportLayout.RUNWAY_CENTER.x) - AirportLayout.RUNWAY_LENGTH * 0.5
			var rdz := absf(cz - AirportLayout.RUNWAY_CENTER.z)
			if rax > 30.0 and rax < 1500.0 and rdz < 70.0 + 0.12 * rax:
				var cover := clampf(forest + 0.4 * (1.0 - dry), 0.0, 1.0) * (1.0 - sand)
				probs[idx.seagrape] += 1.2 * cover
				probs[idx.thornbush] += 0.6 * cover
			# Cays: palm groves and sea grape (no mangroves out in the surf).
			if d > 0.0 and d < 120.0:
				for cay in Island.CAYS:
					if Island._ellipse_dist(cx, cz, cay) > -30.0:
						probs[idx.seagrape] += 1.1 * (1.0 - smoothstep(4.0, 14.0, h)) + 0.4
						probs[idx.palm_a] += 0.5
						probs[idx.palm_b] += 0.35
						break
			# Grassland: scattered umbrella trees and bushes.
			var open := (1.0 - forest) * (1.0 - dry) * (1.0 - sand) * (1.0 - cult)
			probs[idx.umbrella] += 0.05 * open
			probs[idx.seagrape] += 0.15 * open
			# Tall grass tufts: thick along the runway / around the airport and the village
			# (what you see rolling past at take-off), a sprinkle elsewhere.
			var rwx := maxf(absf(cx - AirportLayout.RUNWAY_CENTER.x) - AirportLayout.RUNWAY_LENGTH * 0.5, 0.0)
			var rwd := Vector2(rwx, absf(cz - AirportLayout.RUNWAY_CENTER.z)).length()
			var vil := Vector2(cx - _village_center.x, cz - _village_center.z).length()
			var focus := maxf(1.0 - smoothstep(120.0, 520.0, rwd), 1.0 - smoothstep(150.0, 400.0, vil))
			var grassy_ground := (1.0 - forest) * (1.0 - sand) * (1.0 - mang)
			probs[idx.grass] = grassy_ground * (0.8 + 22.0 * focus) * (0.6 + 0.8 * clampf(cl + 0.5, 0.0, 1.0))
			var ccx := cx + rng.randf_range(-7.0, 7.0)
			var ccz := cz + rng.randf_range(-7.0, 7.0)
			for si in SPECIES.size():
				var sp_rock: bool = SPECIES[si].get("rock", false)
				if steep and not sp_rock:
					continue
				var p: float = probs[si] * (1.0 if sp_rock else ds) if _sp_ok[si] else 0.0
				var sp: Dictionary = SPECIES[si]
				var grp: int = sp.group
				# Not `> 0.0`: zone weights can be float32 denormals, which threads with
				# flush-to-zero read as 0 while others draw a random number for them, so
				# the band's RNG sequence (and the whole scatter) was not deterministic.
				if p < 1e-6:
					continue
				while p > 0.0:
					if rng.randf() >= p:
						break
					p -= 1.0
					var x: float
					var z: float
					if grp == Group.SMALL or rng.randf() < 0.4:
						x = cx + rng.randf_range(-10.0, 10.0)
						z = cz + rng.randf_range(-10.0, 10.0)
					else:
						var a := rng.randf() * TAU
						var rr := sqrt(rng.randf()) * 10.0
						x = ccx + cos(a) * rr
						z = ccz + sin(a) * rr
					if _excluded(x, z, grp == Group.SMALL or grp == Group.BUSH, 21.0 if si == idx.grass else -1.0):
						continue
					var y := Island.grid_height(x, z)
					if si == idx.mangrove:
						# Fringe the shore: knee-deep at most, never out in the lagoon.
						if y < -0.7 or y > 3.5 or d < -14.0:
							continue
					elif sp_rock:
						if y < -2.5:
							continue
					elif y < 0.5:
						continue
					var rec := _record(si, x, y, z, rng, gi, stride, cult)
					var q := GraphicsSettings._hash_bucket(x, z) / 16
					var key := _cell_key(x, z)
					var nd: Dictionary = near[si]
					if not nd.has(key):
						nd[key] = [[], [], [], []]
					# Plain Arrays grow in place (a packed array inside a container is copied
					# on every append); converted to packed arrays when merged.
					(nd[key][q] as Array).append_array(rec)
					cell_y[key] = cell_y.get(key, 0.0) + y
					cell_n[key] = cell_n.get(key, 0) + 1
					if float(sp.far) <= 0.0:
						cnt[sp.id] += 1
						continue
					# impostor record: COLOR.r = species index
					rec[12] = float(si)
					var fk := 0 if grp == Group.TREE or grp == Group.PALM else (1 if grp == Group.BUSH else 2)
					var csz: float = [FAR_CHUNK_BIG, FAR_CHUNK_MID, FAR_CHUNK_SMALL][fk]
					var fkey := int(floorf((x - Island.GRID_X0) / csz)) + int(floorf((z - Island.GRID_Z0) / csz)) * 1000
					var fd: Dictionary = far[fk]
					if not fd.has(fkey):
						fd[fkey] = []
					(fd[fkey] as Array).append_array(rec)
					cnt[sp.id] += 1
	for key in cell_y:
		cell_y[key] = cell_y[key] / cell_n[key]
	_band_near[band] = near
	_band_far[band] = far
	_band_counts[band] = cnt
	_band_cell_y[band] = cell_y


## The 20-float MultiMesh record (3x4 transform rows, colour, custom data).
func _record(si: int, x: float, y: float, z: float, rng: RandomNumberGenerator, gi: int, stride: int, cult: float) -> Array:
	var sp: Dictionary = SPECIES[si]
	var s: float
	if sp.has("h"):
		s = rng.randf_range(sp.h[0], sp.h[1]) / _sp_scale_base[si]
	else:
		s = rng.randf_range(sp.s[0], sp.s[1])
	# Mixed ages: a few saplings and a few big ones.
	var roll := rng.randf()
	if roll < 0.12:
		s *= rng.randf_range(0.55, 0.8)
	elif roll > 0.93:
		s *= rng.randf_range(1.15, 1.4)
	var yaw := rng.randf() * TAU
	var lean := rng.randf_range(0.0, 0.07)
	var bloom := 0.0
	if sp.group == Group.PALM:
		# Lean towards the sea: the baked palms bend along their local +X.
		var gx := Island.grid_coast_distance(gi + 1) - Island.grid_coast_distance(gi - 1)
		var gz := Island.grid_coast_distance(gi + stride) - Island.grid_coast_distance(gi - stride)
		var to_sea := Vector2(-gx, -gz)
		if to_sea.length() > 0.01:
			yaw = atan2(-to_sea.y, to_sea.x) + rng.randf_range(-0.7, 0.7)
		lean = rng.randf_range(0.0, 0.18)
		y -= 0.15
	elif sp.get("rock", false):
		y -= 0.25 * s * _sp_scale_base[si]
		lean = rng.randf_range(0.0, 0.25)
	elif sp.group == Group.TREE:
		y -= 0.25
		# Flamboyants flower in the lowlands, not up in the cloud forest.
		var low := 1.0 - smoothstep(120.0, 200.0, y)
		if (sp.id == "umbrella" or sp.id == "canopy") and rng.randf() < (0.012 + 0.12 * cult) * low:
			bloom = 1.0
	if sp.id == "kapok" and rng.randf() < 0.08 * (1.0 - smoothstep(120.0, 200.0, y)):
		bloom = 1.0
	var tilt_axis := Vector3(rng.randf_range(-1.0, 1.0), 0.0, rng.randf_range(-1.0, 1.0)).normalized()
	var basis := Basis(tilt_axis, lean) * Basis(Vector3.UP, yaw)
	var sxz := s * rng.randf_range(0.88, 1.12)
	basis = basis.scaled(Vector3(sxz, s * rng.randf_range(0.9, 1.1), sxz * rng.randf_range(0.9, 1.1)))
	var rec := [
		basis.x.x, basis.y.x, basis.z.x, x,
		basis.x.y, basis.y.y, basis.z.y, y,
		basis.x.z, basis.y.z, basis.z.z, z,
		1.0, 1.0, 1.0, 1.0,
		rng.randf(), rng.randf(), rng.randf(), bloom]
	return rec


## Impostor quad: 4 corners, UV 0..1 (positions are built in the shader).
func _impostor_quad() -> ArrayMesh:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3(-1, 0, -1), Vector3(1, 0, -1), Vector3(1, 30, 1), Vector3(-1, 30, 1)])
	arrays[Mesh.ARRAY_NORMAL] = PackedVector3Array([Vector3.UP, Vector3.UP, Vector3.UP, Vector3.UP])
	arrays[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0)])
	arrays[Mesh.ARRAY_COLOR] = PackedColorArray([Color.WHITE, Color.WHITE, Color.WHITE, Color.WHITE])
	arrays[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2, 0, 2, 3])
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return m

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
	var doors: Array[Vector2] = []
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
		doors.append(p + to_sea * (d * 0.5 + 2.5))
		placed += 1

	# Jetty from the shore straight out into the lagoon.
	var jetty_len := 75.0
	var jyaw := atan2(-to_sea.y, to_sea.x)
	var jstart := shore - to_sea * 12.0
	_add_footpaths(doors, jstart)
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
