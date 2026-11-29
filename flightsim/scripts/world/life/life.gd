class_name LifeWorld
extends Node3D
## "Life": makes the island feel inhabited and hides easter eggs all over it.
##
## * Ambient life (cheap, mostly animated on the GPU): sailboats, a catamaran, a speedboat
##   towing a water-skier and a fishing boat cruising with foam wakes; gulls and frigatebirds
##   (one MultiMesh); dolphins jumping in the lagoon; a whale spouting offshore; people on
##   the beaches (one MultiMesh, they turn and wave when you fly by low); a beach bar with
##   party lights at dusk; flags; volcano fumaroles and campfire smoke; cars on the
##   perimeter road; a fuel truck, ground crew and a baggage tug at the airport.
## * Easter eggs (see LifeLayout.EGGS), discovered by flying low past them; a toast shows
##   "Discovered: ..." and the discovery is saved in user://settings.cfg [discoveries].
##
## Everything is procedural, deterministic and placed from the island contract at runtime
## (LifeLayout). Quality hook: apply_graphics_quality(cfg) scales counts / ranges.

const WIND_DIR := Vector2(-1.0, 0.12)
const LIFE_SEED := 7171
## People are drawn a little larger than life so they read from a low pass.
const PERSON_SCALE := 1.15

var props_mat: ShaderMaterial
var cloth_mat: ShaderMaterial
var people_mat: ShaderMaterial
var smoke_mat: ShaderMaterial
var birds_mat: ShaderMaterial
var wake_mat: ShaderMaterial

## Registries filled by the builders, turned into MultiMeshes at the end of _ready().
var people: Array = []   ## [Transform3D, Color(pose, seed, phase, eager)]
var smoke: Array = []    ## [Vector3, Color(height, size, rate, phase)]
var flocks: Array = []   ## [centre, count, r_min, r_max, alt_min, alt_max, kind, size]
var cloth: LifeMeshBuilder
var rng := RandomNumberGenerator.new()

var discovery := LifeDiscovery.new()
var toast: CanvasLayer
var lights := 0.0
var night := false
var hour := 16.5
var build_ms := 0
var process_usec := 0.0  ## smoothed CPU time of _process (perf reporting)
var stats := {}

# Animated things (updated in _process; all fixed-size, no per-frame allocation).
var _boats: Array = []      ## [node, LifePath, speed, s, heel, bob_phase]
var _circlers: Array = []   ## [node, centre, radius, ang_speed, angle, bob, heel]
var _bobbers: Array = []    ## [node, base Transform3D, amp, phase]
var _whale: Node3D
var _whale_spout: MeshInstance3D
var _whale_spout_mat: ShaderMaterial
var _whale_centre := Vector3.ZERO
var _whale_t := 0.0
var _turtle: Node3D
var _turtle_centre := Vector3.ZERO
var _ufo: Node3D
var _ufo_parts: Array = []
var _ufo_base := Vector3.ZERO
var _cow: Node3D
var _beam_node: Node3D
var _beam_mat: ShaderMaterial
var _ufo_beam_mat: ShaderMaterial
var _people_mmi: MultiMeshInstance3D
var _birds_mmi: MultiMeshInstance3D
var _smoke_mmi: MultiMeshInstance3D
var _range_nodes: Array = []  ## [GeometryInstance3D, base visibility_range_end]
var _density_mmis: Array = []  ## static MultiMeshes (shuffled) thinned out by the quality density
var _aircraft: Node3D
var _check_t := 0.0
var _hour_t := 10.0
var _time := 0.0


func _ready() -> void:
	var t0 := Time.get_ticks_msec()
	rng.seed = LIFE_SEED
	Island.ensure_grid()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--hour="):
			hour = clampf(a.substr(7).to_float(), 0.0, 24.0)
	_build_materials()
	cloth = LifeMeshBuilder.new()
	var eggs := LifeEggs.new(self)
	eggs.build_all()
	var traffic := LifeTraffic.new(self)
	traffic.build_all()
	# Villagers (the Village module builds the houses; its people join Life's crowd).
	if get_parent() and get_parent().get_node_or_null("Village"):
		for vp: Array in VillageLayout.data()["people"]:
			add_person(vp[0], vp[1], vp[2])
	_build_flags_mesh()
	_build_people()
	_build_birds()
	_build_smoke()
	_setup_discovery()
	_update_hour(true)
	build_ms = Time.get_ticks_msec() - t0
	print("Life: %d ms, %d people, %d birds, %d smoke puffs, %d eggs (%d found)" % [build_ms,
		people.size(), stats.get("birds", 0), stats.get("puffs", 0), discovery.total(), discovery.count()])


# --------------------------------------------------------------- materials ---

func _build_materials() -> void:
	var noise := WorldNoiseTextures.detail_texture()
	props_mat = ShaderMaterial.new()
	props_mat.shader = load("res://shaders/life_props.gdshader")
	props_mat.set_shader_parameter("detail_tex", noise)
	cloth_mat = ShaderMaterial.new()
	cloth_mat.shader = load("res://shaders/life_cloth.gdshader")
	people_mat = ShaderMaterial.new()
	people_mat.shader = load("res://shaders/life_people.gdshader")
	birds_mat = ShaderMaterial.new()
	birds_mat.shader = load("res://shaders/life_birds.gdshader")
	smoke_mat = ShaderMaterial.new()
	smoke_mat.shader = load("res://shaders/life_smoke.gdshader")
	smoke_mat.set_shader_parameter("noise_tex", noise)
	smoke_mat.set_shader_parameter("wind", WIND_DIR)
	wake_mat = fx_material(0, Color(1, 1, 1, 1), 0.85)
	wake_mat.render_priority = 1


func fx_material(mode: int, tint: Color, intensity: float) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/life_fx.gdshader")
	m.set_shader_parameter("mode", mode)
	m.set_shader_parameter("tint", tint)
	m.set_shader_parameter("intensity", intensity)
	m.set_shader_parameter("noise_tex", WorldNoiseTextures.detail_texture())
	m.render_priority = 1
	return m


func creature_material(mode: int) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/life_creature.gdshader")
	m.set_shader_parameter("mode", mode)
	return m


# ----------------------------------------------------------------- helpers ---

## Adds a static mesh from builder `b` (world space) with a visibility range.
func add_static(node_name: String, b: LifeMeshBuilder, range_end: float, shadows := true, mat: Material = null) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = node_name
	mi.mesh = b.to_mesh(mat if mat else props_mat)
	mi.visibility_range_end = range_end
	mi.visibility_range_end_margin = range_end * 0.05
	mi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_DISABLED
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	_range_nodes.append([mi, range_end])
	stats["tris"] = int(stats.get("tris", 0)) + b.triangle_count()
	return mi


## Local-space mesh node (animated by moving the node).
func add_model(node_name: String, b: LifeMeshBuilder, range_end: float, mat: Material = null, shadows := false) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = node_name
	mi.mesh = b.to_mesh(mat if mat else props_mat)
	mi.visibility_range_end = range_end
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_range_nodes.append([mi, range_end])
	stats["tris"] = int(stats.get("tris", 0)) + b.triangle_count()
	return mi


static func gh(x: float, z: float) -> float:
	return Island.grid_height(x, z)


func add_person(pos: Vector3, yaw: float, pose: int, eager := 0.0) -> void:
	var c := Color(float(pose), rng.randf(), rng.randf(), eager)
	people.append([Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3.ONE * PERSON_SCALE), pos), c])


func add_smoke(pos: Vector3, puffs: int, height: float, size: float, rate: float) -> void:
	for i in puffs:
		smoke.append([pos, Color(height, size, rate, float(i) / puffs + rng.randf() * 0.05)])


func add_flock(centre: Vector3, count: int, r_min: float, r_max: float, alt_min: float, alt_max: float, kind := 0, size := 1.6) -> void:
	flocks.append([centre, count, r_min, r_max, alt_min, alt_max, kind, size])


## Waving flag on the cloth mesh: pole top `top`, flying downwind. `pattern` is a
## Callable(u, v) -> Color (u along, v from the top), or null for a plain colour.
func add_flag(top: Vector3, w: float, h: float, col: Color, pattern := Callable(), nu := 8, nv := 4) -> void:
	var along := Vector3(WIND_DIR.x, 0.0, WIND_DIR.y).normalized()
	var ph := rng.randf()
	var grid: Array = []
	for j in nv + 1:
		var row: Array = []
		for i in nu + 1:
			var u := float(i) / nu
			row.append(top + along * (u * w) - Vector3(0, float(j) / nv * h, 0))
		grid.append(row)
	for j in nv:
		for i in nu:
			var u0 := float(i) / nu
			var u1 := float(i + 1) / nu
			var c := col
			if pattern.is_valid():
				c = pattern.call((u0 + u1) * 0.5, (j + 0.5) / nv)
			c.a = ph
			var a: Vector3 = grid[j][i]
			var b: Vector3 = grid[j][i + 1]
			var cc: Vector3 = grid[j + 1][i + 1]
			var d: Vector3 = grid[j + 1][i]
			cloth.tri_m(a, b, cc, c, Vector2(u0, w), Vector2(u1, w), Vector2(u1, w))
			cloth.tri_m(a, cc, d, c, Vector2(u0, w), Vector2(u1, w), Vector2(u0, w))


## Generic grid mesh for effects: rows of points (all rows the same length);
## UV.x = across (0..1 over a row), UV.y = along (0..1 over the rows).
static func grid_mesh(rows: Array) -> ArrayMesh:
	var nv: int = rows.size()
	var nu: int = (rows[0] as PackedVector3Array).size()
	var verts := PackedVector3Array()
	var norms := PackedVector3Array()
	var uvs := PackedVector2Array()
	var idx := PackedInt32Array()
	for j in nv:
		var row: PackedVector3Array = rows[j]
		for i in nu:
			verts.append(row[i])
			var du := row[mini(i + 1, nu - 1)] - row[maxi(i - 1, 0)]
			var r2: PackedVector3Array = rows[mini(j + 1, nv - 1)]
			var r0: PackedVector3Array = rows[maxi(j - 1, 0)]
			var dv := r2[i] - r0[i]
			var n := du.cross(dv)
			norms.append(n.normalized() if n.length() > 1e-6 else Vector3.UP)
			uvs.append(Vector2(float(i) / (nu - 1), float(j) / (nv - 1)))
	for j in nv - 1:
		for i in nu - 1:
			var a := j * nu + i
			idx.append_array([a, a + 1, a + nu + 1, a, a + nu + 1, a + nu])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = norms
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


## Light cone along local -Z (UV.y 0 at the apex).
static func beam_mesh(length: float, r0: float, r1: float, sides: int) -> ArrayMesh:
	var rows: Array = []
	for k in 6:
		var t := float(k) / 5.0
		var r := lerpf(r0, r1, t)
		var row := PackedVector3Array()
		for i in sides + 1:
			var a := TAU * i / sides
			row.append(Vector3(cos(a) * r, sin(a) * r, -t * length))
		rows.append(row)
	return grid_mesh(rows)


# --------------------------------------------------------------- MultiMesh ---

func _build_flags_mesh() -> void:
	if cloth.is_empty():
		return
	var mi := add_static("Flags", cloth, 2500.0, false, cloth_mat)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _shuffled(arr: Array, seed_value: int) -> Array:
	var r := RandomNumberGenerator.new()
	r.seed = seed_value
	var out := arr.duplicate()
	for i in range(out.size() - 1, 0, -1):
		var j := r.randi_range(0, i)
		var t = out[i]
		out[i] = out[j]
		out[j] = t
	return out


func _build_people() -> void:
	if people.is_empty():
		return
	# Shuffle so a reduced visible_instance_count (LOW preset) thins every crowd evenly.
	people = _shuffled(people, 11)
	var b := LifeMeshBuilder.new()
	LifeModels.person(b)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.mesh = b.to_mesh(people_mat)
	mm.instance_count = people.size()
	var lo := Vector3(1e9, 1e9, 1e9)
	var hi := -lo
	for i in people.size():
		var xf: Transform3D = people[i][0]
		mm.set_instance_transform(i, xf)
		mm.set_instance_custom_data(i, people[i][1])
		lo = lo.min(xf.origin)
		hi = hi.max(xf.origin)
	mm.custom_aabb = AABB(lo - Vector3(3, 3, 3), hi - lo + Vector3(6, 6, 6))
	_people_mmi = MultiMeshInstance3D.new()
	_people_mmi.name = "People"
	_people_mmi.multimesh = mm
	_people_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_people_mmi.visibility_range_end = 1300.0
	add_child(_people_mmi)
	stats["people_tris"] = b.triangle_count()


func _build_birds() -> void:
	var recs: Array = []
	var r := RandomNumberGenerator.new()
	r.seed = LIFE_SEED + 3
	for f in flocks:
		var c: Vector3 = f[0]
		for i in int(f[1]):
			var rad := r.randf_range(f[2], f[3])
			var spd := r.randf_range(5.0, 9.0) / rad * (1.0 if r.randf() < 0.75 else -1.0)
			if int(f[6]) == 1:
				spd = r.randf_range(6.0, 9.0) / rad
			var alt := r.randf_range(f[4], f[5])
			var size: float = f[7] * r.randf_range(0.85, 1.15)
			var xf := Transform3D(Basis().scaled(Vector3.ONE * size), c + Vector3(0, alt, 0))
			recs.append([xf, Color(rad, spd, r.randf() * TAU, float(f[6])), rad])
	if recs.is_empty():
		return
	recs = _shuffled(recs, 13)
	var b := LifeMeshBuilder.new()
	LifeModels.bird(b)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.mesh = b.to_mesh(birds_mat)
	mm.instance_count = recs.size()
	var lo := Vector3(1e9, 1e9, 1e9)
	var hi := -lo
	for i in recs.size():
		var xf: Transform3D = recs[i][0]
		mm.set_instance_transform(i, xf)
		mm.set_instance_custom_data(i, recs[i][1])
		var rr: float = recs[i][2] + 10.0
		lo = lo.min(xf.origin - Vector3(rr, 10, rr))
		hi = hi.max(xf.origin + Vector3(rr, 10, rr))
	mm.custom_aabb = AABB(lo, hi - lo)
	_birds_mmi = MultiMeshInstance3D.new()
	_birds_mmi.name = "Birds"
	_birds_mmi.multimesh = mm
	_birds_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_birds_mmi)
	stats["birds"] = recs.size()


func _build_smoke() -> void:
	if smoke.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	var q := QuadMesh.new()
	q.size = Vector2(1, 1)
	q.material = smoke_mat
	mm.mesh = q
	mm.instance_count = smoke.size()
	var lo := Vector3(1e9, 1e9, 1e9)
	var hi := -lo
	for i in smoke.size():
		var p: Vector3 = smoke[i][0]
		var c: Color = smoke[i][1]
		mm.set_instance_transform(i, Transform3D(Basis(), p))
		mm.set_instance_custom_data(i, c)
		var ext := c.r * 0.9 + c.g * 2.0
		lo = lo.min(p - Vector3(ext, 2, ext))
		hi = hi.max(p + Vector3(ext, c.r + c.g * 2.0, ext))
	mm.custom_aabb = AABB(lo, hi - lo)
	_smoke_mmi = MultiMeshInstance3D.new()
	_smoke_mmi.name = "Smoke"
	_smoke_mmi.multimesh = mm
	_smoke_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_smoke_mmi)
	stats["puffs"] = smoke.size()


# --------------------------------------------------------------- discovery ---

func _setup_discovery() -> void:
	for e in LifeLayout.eggs():
		discovery.add_egg(e[0], e[1], e[2], LifeLayout.egg_position(e), e[4], e[5], e[6])
	discovery.load_state()
	toast = (load("res://scripts/world/life/life_toast.gd") as Script).new()
	toast.name = "DiscoveryToast"
	add_child(toast)


func _check_discoveries() -> void:
	if _aircraft == null or not is_instance_valid(_aircraft):
		_aircraft = get_parent().get_node_or_null("Aircraft") as Node3D if get_parent() else null
		if _aircraft == null:
			return
	var p := _aircraft.global_position
	var e := discovery.check(p, Island.grid_height(p.x, p.z), night)
	if e.is_empty():
		return
	discovery.save_state()
	toast.call("show_discovery", str(e["title"]), str(e["blurb"]), discovery.count(), discovery.total())


# ------------------------------------------------------------- time of day ---

func _update_hour(force := false) -> void:
	var env := get_parent().get_node_or_null("Environment") if get_parent() else null
	if env and "hour" in env:
		hour = float(env.get("hour"))
	var day_t := (hour - 5.8) / 12.4
	var sun_el := 80.0 * sin(PI * day_t)
	if day_t < 0.0 or day_t > 1.0:
		sun_el = -20.0
	var new_lights := 1.0 - smoothstep(-3.0, 9.0, sun_el)
	var new_night := hour >= 19.0 or hour < 6.0
	if not force and absf(new_lights - lights) < 0.005 and new_night == night:
		return
	lights = new_lights
	night = new_night
	props_mat.set_shader_parameter("lights", lights)
	people_mat.set_shader_parameter("lights", lights)
	var day := 1.0 - lights
	smoke_mat.set_shader_parameter("tint", Color(0.92, 0.92, 0.90).lerp(Color(0.30, 0.32, 0.38), lights))
	smoke_mat.set_shader_parameter("shade", Color(0.55, 0.57, 0.62).lerp(Color(0.12, 0.13, 0.17), lights))
	if _beam_mat:
		_beam_mat.set_shader_parameter("intensity", 0.55 * smoothstep(0.25, 0.8, lights))
		_beam_node.visible = lights > 0.25
	if _ufo:
		_ufo.visible = night
	wake_mat.set_shader_parameter("intensity", lerpf(0.35, 0.85, day))


# ----------------------------------------------------------------- per frame ---

func _process(delta: float) -> void:
	var t_us := Time.get_ticks_usec()
	_process_life(delta)
	process_usec = lerpf(process_usec, float(Time.get_ticks_usec() - t_us), 0.05)


func _process_life(delta: float) -> void:
	_time += delta
	_hour_t += delta
	if _hour_t > 2.0:
		_hour_t = 0.0
		_update_hour()
	_check_t += delta
	if _check_t > 0.25:
		_check_t = 0.0
		_check_discoveries()
	if _aircraft and is_instance_valid(_aircraft):
		people_mat.set_shader_parameter("plane_pos", _aircraft.global_position)
	var t := _time
	for bt in _boats:
		var path: LifePath = bt[1]
		bt[3] = float(bt[3]) + float(bt[2]) * delta
		path.sample(float(bt[3]))
		var node: Node3D = bt[0]
		var fwd := path.tangent
		var yaw := atan2(-fwd.x, -fwd.z)
		if bt.size() > 6:  # ground vehicle
			node.transform = Transform3D(Basis(Vector3.UP, yaw), path.pos)
			continue
		var bob := sin(t * 1.3 + float(bt[5])) * 0.08
		node.transform = Transform3D(Basis(Vector3.UP, yaw) * Basis(Vector3.BACK, float(bt[4])) * Basis(Vector3.RIGHT, sin(t * 0.9 + float(bt[5])) * 0.02),
			Vector3(path.pos.x, bob, path.pos.z))
	for cr in _circlers:
		var node: Node3D = cr[0]
		cr[4] = float(cr[4]) + float(cr[3]) * delta
		var a: float = cr[4]
		var c: Vector3 = cr[1]
		var rad: float = cr[2]
		var dir := 1.0 if float(cr[3]) > 0.0 else -1.0
		var pos := c + Vector3(cos(a) * rad, 0.0, sin(a) * rad)
		var fwd := Vector3(-sin(a), 0.0, cos(a)) * dir
		var yaw := atan2(-fwd.x, -fwd.z)
		pos.y = c.y + sin(t * 1.1 + rad) * float(cr[5])
		var basis := Basis(Vector3.UP, yaw) * Basis(Vector3.BACK, float(cr[6]) * dir)
		if cr.size() > 7:
			basis = basis.scaled(Vector3.ONE * float(cr[7]))
		node.transform = Transform3D(basis, pos)
	for bb in _bobbers:
		var node: Node3D = bb[0]
		var base: Transform3D = bb[1]
		var amp: float = bb[2]
		var ph: float = bb[3]
		node.transform = Transform3D(base.basis * Basis(Vector3.BACK, sin(t * 0.9 + ph) * 0.06) * Basis(Vector3.RIGHT, sin(t * 0.7 + ph) * 0.05),
			base.origin + Vector3(0, sin(t * 1.2 + ph) * amp, 0))
	if _whale:
		_update_whale(delta)
	if _beam_node and _beam_node.visible:
		_beam_node.rotate_y(delta * 0.9)
	if _ufo and _ufo.visible:
		_ufo.position = _ufo_base + Vector3(sin(t * 0.4) * 3.0, sin(t * 0.9) * 1.5, cos(t * 0.33) * 3.0)
		(_ufo_parts[0] as Node3D).rotate_y(delta * 0.6)
		if _cow:
			_cow.position = Vector3(0, -38.0 + sin(t * 0.25) * 18.0, 0)
			_cow.rotate_y(delta * 0.5)
			_cow.rotate_x(delta * 0.2)


## Whale: 34 s cycle on a slow circle - surface + spout, arch and dive (flukes up), deep.
func _update_whale(delta: float) -> void:
	_whale_t += delta
	var cyc := fmod(_whale_t, 34.0)
	var a := _whale_t * 0.0075
	var rad := 260.0
	var pos := _whale_centre + Vector3(cos(a) * rad, 0, sin(a) * rad)
	var fwd := Vector3(-sin(a), 0, cos(a))
	var yaw := atan2(-fwd.x, -fwd.z)
	var y := -12.0
	var pitch := 0.0
	if cyc < 10.0:
		y = lerpf(-4.0, -0.55, smoothstep(0.0, 1.5, cyc))
		pitch = 0.03 * sin(cyc)
	elif cyc < 14.5:
		var k := (cyc - 10.0) / 4.5
		pitch = -0.75 * smoothstep(0.0, 0.6, k)
		y = lerpf(-0.55, -9.0, smoothstep(0.15, 1.0, k))
	_whale.visible = cyc < 15.5 or cyc > 33.0
	_whale.transform = Transform3D((Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, pitch)).scaled(Vector3.ONE * 1.4), pos + Vector3(0, y, 0))
	var sp := 0.0
	if cyc > 1.5 and cyc < 6.5:
		sp = sin((cyc - 1.5) / 5.0 * PI)
	_whale_spout.visible = sp > 0.01
	_whale_spout.scale = Vector3(0.6 + sp, 0.3 + sp, 0.6 + sp)
	_whale_spout_mat.set_shader_parameter("intensity", sp * 0.8)


# --------------------------------------------------------------- quality ---

## GraphicsSettings hook. HIGH/ULTRA = full; MEDIUM / LOW thin the crowds and birds and
## shorten the visibility ranges (LOW also drops most smoke).
func apply_graphics_quality(cfg: Dictionary) -> void:
	var preset := str(cfg.get("preset", "high"))
	var density := 1.0
	var dist := 1.0
	var people_range := 1300.0
	var shadows := true
	match preset:
		"low":
			# GTX 965M class: people only close by, props cut early, no extra shadows.
			density = 0.35
			dist = 0.4
			people_range = 450.0
			shadows = false
		"medium":
			density = 0.7
			dist = 0.7
			people_range = 800.0
			shadows = false
		"ultra":
			dist = 1.3
			people_range = 1700.0
	for mmi: MultiMeshInstance3D in [_people_mmi, _birds_mmi]:
		if mmi:
			mmi.multimesh.visible_instance_count = maxi(1, int(mmi.multimesh.instance_count * density))
	if _smoke_mmi:
		_smoke_mmi.multimesh.visible_instance_count = -1 if density >= 1.0 else maxi(1, int(_smoke_mmi.multimesh.instance_count * density))
	if _people_mmi:
		_people_mmi.visibility_range_end = people_range
	birds_mat.set_shader_parameter("fade_end", 1600.0 * maxf(dist, 0.6))
	for rn in _range_nodes:
		var gi: GeometryInstance3D = rn[0]
		if is_instance_valid(gi):
			gi.visibility_range_end = float(rn[1]) * dist
			if gi.has_meta("range_begin"):
				gi.visibility_range_begin = float(gi.get_meta("range_begin")) * dist
			if rn.size() < 3:
				rn.append(gi.cast_shadow)
			gi.cast_shadow = rn[2] if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for mmi: MultiMeshInstance3D in _density_mmis:
		if is_instance_valid(mmi):
			mmi.multimesh.visible_instance_count = -1 if density >= 1.0 else maxi(1, int(mmi.multimesh.instance_count * density))
	if density >= 1.0:
		for mmi: MultiMeshInstance3D in [_people_mmi, _birds_mmi]:
			if mmi:
				mmi.multimesh.visible_instance_count = -1
