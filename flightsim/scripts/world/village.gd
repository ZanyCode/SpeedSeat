extends Node3D
## The harbour village: pastel clapboard houses with corrugated tin roofs, shutters and
## verandas (some on stilts), a white church with a bell tower, a rum shop with its sign,
## the beach road lined with palms, fishing boats pulled up on the sand with nets and
## drying racks, laundry lines, dogs, the jetty and yachts in the lagoon. Windows, porch
## lights and street lamps glow from dusk on.
##
## Layout (and the plant-free zones Vegetation reads before this module exists) comes
## from VillageLayout. Everything static is merged into a handful of meshes:
##   Village_Buildings  walls, roofs, windows, lamps, jetty, boats   (far range)
##   Village_Detail     shutters, railings, laundry, nets, dogs ...   (near range)
##   Village_Palm_*     palms (baked CC0 plant meshes, MultiMesh)
## People are drawn by Life's crowd MultiMesh (it reads VillageLayout too).
## Quality hook: apply_graphics_quality(cfg) scales the ranges like Life does.

const BUILD_RANGE := 4500.0
const DETAIL_RANGE := 850.0
const PALM_RANGE := 2600.0

const WOOD := Color(0.56, 0.43, 0.31, 0.85)
const DARK_WOOD := Color(0.36, 0.27, 0.20, 0.85)
const WHITE := Color(0.95, 0.95, 0.92, 0.7)
const STUCCO := Color(0.80, 0.78, 0.74, 0.9)
const LAMP := Color(1.0, 0.80, 0.50, 0.5)
const UNLIT := Color(0.0, 0.0, 0.0, 0.2)

var props_mat: ShaderMaterial
var palm_mat: ShaderMaterial
var lights := 0.0
var build_ms := 0
var stats := {}
var _range_nodes: Array = []  ## [GeometryInstance3D, base range_end, base shadow setting]
var _hour_t := 10.0
var _rng := RandomNumberGenerator.new()
var glow_mat: ShaderMaterial
var pool_mat: ShaderMaterial
## Night glow sprites: [world position, colour, radius m, min radius px, facing yaw (-99 all
## round), gain]; light pools: quads (4 corners, colour with gain in alpha, 4 UVs).
var _glows: Array = []
var _pool_v := PackedVector3Array()
var _pool_c := PackedColorArray()
var _pool_uv := PackedVector2Array()


func _ready() -> void:
	var t0 := Time.get_ticks_msec()
	Island.ensure_grid()
	_rng.seed = VillageLayout.SEED + 1
	props_mat = ShaderMaterial.new()
	props_mat.shader = load("res://shaders/life_props.gdshader")
	props_mat.set_shader_parameter("detail_tex", WorldNoiseTextures.detail_texture())
	var d := VillageLayout.data()
	var big := LifeMeshBuilder.new()
	var det := LifeMeshBuilder.new()
	for hs: Dictionary in d["houses"]:
		_house(big, det, hs)
	if not (d["church"] as Dictionary).is_empty():
		_church(big, det, d["church"])
	_shop(big, det, d["shop"])
	_jetty(big, d["jetty"])
	_lagoon_boats(big, d["lagoon_boats"])
	for bt: Dictionary in d["beach_boats"]:
		_beach_boat(det, bt)
	for rk: Dictionary in d["racks"]:
		_rack(det, rk)
	for ln: Array in d["laundry"]:
		_laundry(det, ln[0], ln[1])
	for lp: Vector3 in d["lamps"]:
		_street_lamp(big, lp)
	for dg: Array in d["dogs"]:
		_dog(det, dg[0], dg[1], dg[2])
	for hg: Array in d.get("hedges", []):
		_hedge(det, hg[0], hg[1])
	for bl: Array in d.get("blooms", []):
		_bloom_bush(det, bl[0], bl[1], bl[2])
	for pl: Array in d.get("plots", []):
		_plot(det, pl[0], pl[1], pl[2], pl[3])
	_add_mesh("Village_Buildings", big, BUILD_RANGE, true)
	_add_mesh("Village_Detail", det, DETAIL_RANGE, true)
	_palms(d["palms"])
	_terrain_paths(d)
	_night_lights()
	_update_lights(true)
	build_ms = Time.get_ticks_msec() - t0
	print("Village: %d ms, %d houses, %d tris (%d buildings, %d detail, %d palms)" % [build_ms, (d["houses"] as Array).size(),
		int(stats["tris"]), int(stats["Village_Buildings"]), int(stats["Village_Detail"]), int(stats.get("palm_tris", 0))])


func _process(delta: float) -> void:
	_hour_t += delta
	if _hour_t > 0.5:
		_hour_t = 0.0
		_update_lights(false)


## Same dusk curve as Life (lamps come on as the sun nears the horizon).
static func lights_for_hour(hour: float) -> float:
	var day_t := (hour - 5.8) / 12.4
	var sun_el := 80.0 * sin(PI * day_t)
	if day_t < 0.0 or day_t > 1.0:
		sun_el = -20.0
	return 1.0 - smoothstep(-3.0, 9.0, sun_el)


func _update_lights(force: bool) -> void:
	var env := get_parent().get_node_or_null("Environment") if get_parent() else null
	var hour := 17.25
	if env and "hour" in env:
		hour = float(env.get("hour"))
	else:
		for a in OS.get_cmdline_user_args():
			if a.begins_with("--hour="):
				hour = clampf(a.substr(7).to_float(), 0.0, 24.0)
	var l := lights_for_hour(hour)
	if force or absf(l - lights) > 0.005:
		lights = l
		props_mat.set_shader_parameter("lights", lights)
		for m: ShaderMaterial in [glow_mat, pool_mat]:
			if m:
				m.set_shader_parameter("lights", lights)
		for n in [get_node_or_null("Village_Glow"), get_node_or_null("Village_LightPools")]:
			if n:
				n.visible = lights > 0.02
	if glow_mat and is_inside_tree():
		glow_mat.set_shader_parameter("viewport_h", get_viewport().get_visible_rect().size.y)


func apply_graphics_quality(cfg: Dictionary) -> void:
	var dist := 1.0
	var shadows := true
	match str(cfg.get("preset", "high")):
		"low":
			dist = 0.45
			shadows = false
		"medium":
			dist = 0.75
		"ultra":
			dist = 1.3
	for rn in _range_nodes:
		var gi: GeometryInstance3D = rn[0]
		if is_instance_valid(gi):
			gi.visibility_range_end = float(rn[1]) * dist
			gi.cast_shadow = rn[2] if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _add_mesh(node_name: String, b: LifeMeshBuilder, range_end: float, shadows: bool) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.name = node_name
	mi.mesh = b.to_mesh(props_mat)
	mi.visibility_range_end = range_end
	mi.visibility_range_end_margin = range_end * 0.05
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	_range_nodes.append([mi, range_end, mi.cast_shadow])
	stats[node_name] = b.triangle_count()
	stats["tris"] = int(stats.get("tris", 0)) + b.triangle_count()
	stats["meshes"] = int(stats.get("meshes", 0)) + 1
	return mi


# ------------------------------------------------------------- primitives ---

## Quad p0..p3 (local to `xf`, going round the edge in either direction) facing `out`.
static func _q(b: LifeMeshBuilder, xf: Transform3D, p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, col: Color,
		out: Vector3, u0 := Vector2(0, 0), u1 := Vector2(1, 0), u2 := Vector2(1, 1), u3 := Vector2(0, 1)) -> void:
	var a := xf * p0
	var bb := xf * p1
	var c := xf * p2
	var d := xf * p3
	if (c - a).cross(bb - a).dot(xf.basis * out) >= 0.0:
		b.tri(a, bb, c, col, u0, u1, u2)
		b.tri(a, c, d, col, u0, u2, u3)
	else:
		b.tri(a, c, bb, col, u0, u2, u1)
		b.tri(a, d, c, col, u0, u3, u2)


static func _t(b: LifeMeshBuilder, xf: Transform3D, p0: Vector3, p1: Vector3, p2: Vector3, col: Color, out: Vector3,
		u0 := Vector2.ZERO, u1 := Vector2.ZERO, u2 := Vector2.ZERO) -> void:
	var a := xf * p0
	var bb := xf * p1
	var c := xf * p2
	if (c - a).cross(bb - a).dot(xf.basis * out) >= 0.0:
		b.tri(a, bb, c, col, u0, u1, u2)
	else:
		b.tri(a, c, bb, col, u0, u2, u1)


## Clapboard wall (kind 5, boards every 0.2 m) from local (a.x, a.y) to (c.x, c.y) in XZ,
## y0..y1, outward normal to the right of a->c seen from above.
static func _wall(b: LifeMeshBuilder, xf: Transform3D, a: Vector2, c: Vector2, y0: float, y1: float, col: Color, u0 := 0.0, boards := true) -> void:
	var dir := (c - a).normalized()
	var out := Vector3(-dir.y, 0, dir.x)
	var ln := a.distance_to(c)
	b.mark = Vector2(5 if boards else 0, 0)
	_q(b, xf, Vector3(a.x, y0, a.y), Vector3(c.x, y0, c.y), Vector3(c.x, y1, c.y), Vector3(a.x, y1, a.y), col, out,
		Vector2(u0, y0 * 2.0), Vector2(u0 + ln, y0 * 2.0), Vector2(u0 + ln, y1 * 2.0), Vector2(u0, y1 * 2.0))
	b.mark = Vector2.ZERO


## Box between two world points (posts, rails, rope).
static func _bar(b: LifeMeshBuilder, a: Vector3, c: Vector3, w: float, col: Color) -> void:
	LifeModels.line(b, a, c, w, col)


## Post from the ground (terrain height under it) up to local height `top` of `xf`.
static func _post(b: LifeMeshBuilder, xf: Transform3D, x: float, z: float, top: float, w: float, col: Color, sink := 0.3) -> void:
	var wp := xf * Vector3(x, 0, z)
	var gy := Island.grid_height(wp.x, wp.z) - sink - xf.origin.y
	if top - gy < 0.05:
		return
	b.box(xf.translated_local(Vector3(x, gy, z)), Vector3(w, top - gy, w), col)


## Steps from local height 0 at (x, z) down to the ground, walking along local `dir`.
static func _steps(b: LifeMeshBuilder, xf: Transform3D, x: float, z: float, dir: float, width: float, col: Color) -> void:
	var y := 0.0
	var zz := z
	for i in 12:
		var wp := xf * Vector3(x, 0, zz + dir * 0.3)
		var gy := Island.grid_height(wp.x, wp.z) - xf.origin.y
		if y - gy < 0.12:
			break
		y -= 0.2
		b.box(xf.translated_local(Vector3(x, minf(y, gy) - 0.3, zz + dir * 0.15)), Vector3(width, y - minf(y, gy) + 0.3 + 0.0001, 0.3), col)
		zz += dir * 0.3


## Gable roof, ridge along local X at height y + rise, eaves at y. Corrugated tin on top
## (kind 11), dark underside, white barge boards and fascia, ridge cap. `gable_col` < 0
## alpha skips the gable triangles.
static func _gable_roof(b: LifeMeshBuilder, xf: Transform3D, w: float, d: float, y: float, rise: float, ox: float, oz: float,
		roof: Color, rust: float, gable: Color, trim: Color, gable_boards := true) -> void:
	var hx := w * 0.5 + ox
	var hz := d * 0.5 + oz
	var sl := sqrt(rise * rise + hz * hz)
	for sz: float in [1.0, -1.0]:
		var e0 := Vector3(-hx, y, hz * sz)
		var e1 := Vector3(hx, y, hz * sz)
		var r1 := Vector3(hx, y + rise, 0)
		var r0 := Vector3(-hx, y + rise, 0)
		b.mark = Vector2(11, rust)
		_q(b, xf, e0, e1, r1, r0, roof, Vector3(0, hz, rise * sz), Vector2(0, sl), Vector2(2 * hx, sl), Vector2(2 * hx, 0), Vector2(0, 0))
		b.mark = Vector2.ZERO
		_q(b, xf, e0 + Vector3(0, -0.04, 0), e1 + Vector3(0, -0.04, 0), r1 + Vector3(0, -0.04, 0), r0 + Vector3(0, -0.04, 0),
			roof.darkened(0.6), -Vector3(0, hz, rise * sz))
		_bar(b, xf * (e0 + Vector3(0, -0.05, 0.03 * sz)), xf * (e1 + Vector3(0, -0.05, 0.03 * sz)), 0.12, trim)
		for sx: float in [-1.0, 1.0]:
			_bar(b, xf * Vector3(sx * (hx + 0.03), y - 0.05, hz * sz), xf * Vector3(sx * (hx + 0.03), y + rise - 0.03, 0), 0.13, trim)
	_bar(b, xf * Vector3(-hx, y + rise + 0.03, 0), xf * Vector3(hx, y + rise + 0.03, 0), 0.16, roof.darkened(0.25))
	if gable.a >= 0.0:
		var hw := w * 0.5
		var hd := d * 0.5
		for sx: float in [-1.0, 1.0]:
			var top := y + rise * (1.0 - 0.0 / hz)
			b.mark = Vector2(5 if gable_boards else 0, 0)
			_t(b, xf, Vector3(sx * hw, y, -hd), Vector3(sx * hw, y, hd), Vector3(sx * hw, top, 0), gable, Vector3(sx, 0, 0),
				Vector2(0, y * 2.0), Vector2(d, y * 2.0), Vector2(hd, top * 2.0))
			b.mark = Vector2.ZERO


## Hip roof (all four sides sloped), ridge along X.
static func _hip_roof(b: LifeMeshBuilder, xf: Transform3D, w: float, d: float, y: float, rise: float, o: float,
		roof: Color, rust: float, trim: Color) -> void:
	var hx := w * 0.5 + o
	var hz := d * 0.5 + o
	var rl := maxf(hx - hz, 0.05)
	var r0 := Vector3(-rl, y + rise, 0)
	var r1 := Vector3(rl, y + rise, 0)
	var sl := sqrt(rise * rise + hz * hz)
	var dark := roof.darkened(0.6)
	for sz: float in [1.0, -1.0]:
		var e0 := Vector3(-hx, y, hz * sz)
		var e1 := Vector3(hx, y, hz * sz)
		b.mark = Vector2(11, rust)
		_q(b, xf, e0, e1, r1, r0, roof, Vector3(0, hz, rise * sz), Vector2(0, sl), Vector2(2 * hx, sl), Vector2(hx + rl, 0), Vector2(hx - rl, 0))
		b.mark = Vector2.ZERO
		_q(b, xf, e0 - Vector3(0, 0.04, 0), e1 - Vector3(0, 0.04, 0), r1 - Vector3(0, 0.04, 0), r0 - Vector3(0, 0.04, 0), dark, -Vector3(0, hz, rise * sz))
		_bar(b, xf * (e0 + Vector3(0, -0.05, 0.03 * sz)), xf * (e1 + Vector3(0, -0.05, 0.03 * sz)), 0.12, trim)
	for sx: float in [1.0, -1.0]:
		var e0 := Vector3(hx * sx, y, -hz)
		var e1 := Vector3(hx * sx, y, hz)
		var rr := r1 if sx > 0.0 else r0
		var sl2 := sqrt(rise * rise + (hx - rl) * (hx - rl))
		b.mark = Vector2(11, rust)
		_t(b, xf, e0, e1, rr, roof, Vector3(rise * sx, hx - rl, 0), Vector2(0, sl2), Vector2(2 * hz, sl2), Vector2(hz, 0))
		b.mark = Vector2.ZERO
		_t(b, xf, e0 - Vector3(0, 0.04, 0), e1 - Vector3(0, 0.04, 0), rr - Vector3(0, 0.04, 0), dark, -Vector3(rise * sx, hx - rl, 0))
		_bar(b, xf * (e0 + Vector3(0.03 * sx, -0.05, 0)), xf * (e1 + Vector3(0.03 * sx, -0.05, 0)), 0.12, trim)
		for sz: float in [1.0, -1.0]:
			_bar(b, xf * Vector3(hx * sx, y, hz * sz), xf * rr, 0.12, roof.darkened(0.25))
	_bar(b, xf * (r0 + Vector3(0, 0.03, 0)), xf * (r1 + Vector3(0, 0.03, 0)), 0.15, roof.darkened(0.25))


## Lean-to tin roof from the wall (local z0, height y0) out to z1 (height y1), x0..x1.
static func _lean_to(b: LifeMeshBuilder, xf: Transform3D, x0: float, x1: float, z0: float, z1: float, y0: float, y1: float,
		roof: Color, rust: float, trim: Color) -> void:
	var sl := Vector2(z1 - z0, y1 - y0).length()
	var out := Vector3(0, z1 - z0, y0 - y1).normalized()
	b.mark = Vector2(11, rust)
	_q(b, xf, Vector3(x0, y0, z0), Vector3(x1, y0, z0), Vector3(x1, y1, z1), Vector3(x0, y1, z1), roof, out,
		Vector2(0, 0), Vector2(x1 - x0, 0), Vector2(x1 - x0, sl), Vector2(0, sl))
	b.mark = Vector2.ZERO
	var dn := Vector3(0, -0.04, 0)
	_q(b, xf, Vector3(x0, y0, z0) + dn, Vector3(x1, y0, z0) + dn, Vector3(x1, y1, z1) + dn, Vector3(x0, y1, z1) + dn, roof.darkened(0.6), -out)
	_bar(b, xf * Vector3(x0, y1 - 0.06, z1 + 0.02), xf * Vector3(x1, y1 - 0.06, z1 + 0.02), 0.12, trim)


## Window on a wall: dark glass (kind 12, lit from inside at night) with louvred shutters
## folded back beside it (detail mesh). `c` = centre on the wall surface, `t` = along the
## wall, `n` = outward.
func _window(big: LifeMeshBuilder, det: LifeMeshBuilder, xf: Transform3D, c: Vector3, t: Vector3, n: Vector3,
		ww: float, wh: float, lamp: Color, shutter: Color, flowers := false) -> void:
	var p := c + n * 0.035
	var up := Vector3(0, 1, 0)
	big.mark = Vector2(12, 0)
	_q(big, xf, p - t * ww * 0.5 - up * wh * 0.5, p + t * ww * 0.5 - up * wh * 0.5, p + t * ww * 0.5 + up * wh * 0.5,
		p - t * ww * 0.5 + up * wh * 0.5, lamp, n)
	big.mark = Vector2.ZERO
	if lamp.r > 0.3:
		var nw := (xf.basis * n).normalized()
		_glows.append([xf * (c + n * 0.25), Color(lamp.r, lamp.g * 0.8, lamp.b * 0.55), 0.55 * maxf(ww, wh) + 0.25, 4.5,
			atan2(nw.z, nw.x), 1.2])
	if shutter.a < 0.0:
		return
	det.mark = Vector2(5, 0)
	for s: float in [-1.0, 1.0]:
		var sc := c + n * 0.05 + t * s * (ww * 0.5 + 0.27)
		var y0 := c.y - wh * 0.5 - 0.03
		var y1 := c.y + wh * 0.5 + 0.03
		var a0 := sc - t * 0.25
		var a1 := sc + t * 0.25
		_q(det, xf, Vector3(a0.x, y0, a0.z), Vector3(a1.x, y0, a1.z), Vector3(a1.x, y1, a1.z), Vector3(a0.x, y1, a0.z), shutter, n,
			Vector2(0, y0 * 6.0), Vector2(0, y0 * 6.0), Vector2(0, y1 * 6.0), Vector2(0, y1 * 6.0))
	det.mark = Vector2.ZERO
	# Sill.
	_bar(det, xf * (c + n * 0.08 - t * (ww * 0.5 + 0.06) - up * (wh * 0.5 + 0.04)), xf * (c + n * 0.08 + t * (ww * 0.5 + 0.06) - up * (wh * 0.5 + 0.04)), 0.07, WHITE)
	if flowers:
		var bx := c + n * 0.2 - up * (wh * 0.5 + 0.18)
		det.box(xf * Transform3D(Basis(t, up, t.cross(up)), bx), Vector3(ww * 0.9, 0.2, 0.22), WOOD)
		var fc := [Color(0.95, 0.20, 0.35, 0.8), Color(0.98, 0.55, 0.15, 0.8), Color(0.92, 0.25, 0.70, 0.8)]
		for k in 3:
			det.ellipsoid(xf * Transform3D(Basis(), bx + t * (float(k) - 1.0) * ww * 0.3 + up * 0.25), Vector3(0.16, 0.12, 0.12), 5, 3,
				fc[k] if k != 1 else Color(0.25, 0.55, 0.20, 0.9))


# ----------------------------------------------------------------- houses ---

func _house(big: LifeMeshBuilder, det: LifeMeshBuilder, hs: Dictionary) -> void:
	var r := RandomNumberGenerator.new()
	r.seed = int(hs["seed"]) + 7
	var W: float = hs["w"]
	var D: float = hs["d"]
	var H: float = hs["wall_h"]
	var fy: float = hs["floor_y"]
	var p: Vector2 = hs["pos"]
	var xf := Transform3D(Basis(Vector3.UP, float(hs["yaw"])), Vector3(p.x, fy, p.y))
	var wall: Color = hs["wall"]
	wall.a = 0.85
	var shutter: Color = hs["shutter"]
	shutter.a = 0.7
	var roof: Color = hs["roof"]
	roof.a = 0.5
	var rust: float = hs["rust"]
	var hw := W * 0.5
	var hd := D * 0.5
	var stilt: bool = hs["kind"] == "stilt"
	var veranda: bool = hs["veranda"]
	var vd: float = hs["veranda_d"]
	# Base: stilts with a floor frame, or a masonry plinth down to the lowest corner.
	if hs["stilts"]:
		big.box(xf.translated_local(Vector3(0, -0.3, 0)), Vector3(W + 0.1, 0.3, D + 0.1), DARK_WOOD)
		var zs := [-hd + 0.1, 0.0, hd - 0.1]
		if veranda:
			zs.append(hd + vd - 0.15)
		for z: float in zs:
			for x: float in [-hw + 0.1, 0.0, hw - 0.1]:
				_post(big, xf, x, z, -0.28, 0.2, DARK_WOOD, 0.8 if stilt else 0.3)
		if stilt:
			# Cross bracing between the outer posts.
			for z: float in [-hd + 0.1, hd - 0.1]:
				var g0 := Island.grid_height((xf * Vector3(-hw, 0, z)).x, (xf * Vector3(-hw, 0, z)).z) - fy
				_bar(det, xf * Vector3(-hw + 0.1, maxf(g0, -fy) + 0.2, z), xf * Vector3(hw - 0.1, -0.35, z), 0.07, DARK_WOOD)
	else:
		var depth := fy - float(hs["ground_min"]) + 0.3
		big.box(xf.translated_local(Vector3(0, -depth, 0)), Vector3(W + 0.16, depth, D + 0.16), STUCCO)
	# Walls (clapboard), white corner boards.
	_wall(big, xf, Vector2(-hw, hd), Vector2(hw, hd), 0.0, H, wall)
	_wall(big, xf, Vector2(hw, hd), Vector2(hw, -hd), 0.0, H, wall, W)
	_wall(big, xf, Vector2(hw, -hd), Vector2(-hw, -hd), 0.0, H, wall, W + D)
	_wall(big, xf, Vector2(-hw, -hd), Vector2(-hw, hd), 0.0, H, wall, 2.0 * W + D)
	for cx: float in [-hw, hw]:
		for cz: float in [-hd, hd]:
			big.box(xf.translated_local(Vector3(cx, 0, cz)), Vector3(0.16, H, 0.16), WHITE)
	# Roof.
	if hs["hip"]:
		_hip_roof(big, xf, W, D, H, D * 0.36, 0.5, roof, rust, WHITE)
	else:
		_gable_roof(big, xf, W, D, H, D * 0.42, 0.45, 0.55, roof, rust, wall, WHITE)
	# Door, windows (front: two, sides: one each, back: one).
	var lit: float = hs["lit"]
	var lamp := func() -> Color:
		return LAMP.lerp(Color(1.0, 0.62, 0.32, 0.5), r.randf()) if r.randf() < 0.35 + 0.5 * lit else UNLIT
	var door_x: float = hs["door_x"]
	var fz := hd
	big.box(xf.translated_local(Vector3(door_x, 0, fz)), Vector3(1.2, 2.3, 0.06), WHITE)
	big.mark = Vector2(5, 0)
	_q(big, xf, Vector3(door_x - 0.48, 0, fz + 0.07), Vector3(door_x + 0.48, 0, fz + 0.07), Vector3(door_x + 0.48, 2.12, fz + 0.07),
		Vector3(door_x - 0.48, 2.12, fz + 0.07), shutter.darkened(0.15), Vector3(0, 0, 1), Vector2(0, 0), Vector2(0, 0), Vector2(0, 0.5), Vector2(0, 0.5))
	big.mark = Vector2.ZERO
	var win_y := 1.55
	var flowers := r.randf() < 0.35
	var wxs := [-hw * 0.58, hw * 0.58] if door_x == 0.0 else [-signf(door_x) * hw * 0.5]
	for wx: float in wxs:
		_window(big, det, xf, Vector3(wx, win_y, fz), Vector3(1, 0, 0), Vector3(0, 0, 1), 0.85, 1.1, lamp.call(), shutter, flowers)
	for sx: float in [-1.0, 1.0]:
		_window(big, det, xf, Vector3(sx * hw, win_y, 0.0), Vector3(0, 0, -sx), Vector3(sx, 0, 0), 0.8, 1.05, lamp.call(), shutter)
	_window(big, det, xf, Vector3(r.randf_range(-hw * 0.4, hw * 0.4), win_y, -hd), Vector3(-1, 0, 0), Vector3(0, 0, -1), 0.8, 1.0, lamp.call(), shutter)
	# Porch light by the door.
	big.mark = Vector2(1, 0)
	big.box(xf.translated_local(Vector3(door_x + 0.8, 2.15, fz + 0.12)), Vector3(0.16, 0.22, 0.16), LAMP)
	big.mark = Vector2.ZERO
	_glows.append([xf * Vector3(door_x + 0.8, 2.15, fz + 0.3), LAMP, 0.45, 1.6, -99.0, 1.1])
	if veranda:
		var vx := hw * 0.97
		big.box(xf.translated_local(Vector3(0, -0.22, hd + vd * 0.5)), Vector3(vx * 2.0, 0.22, vd), WOOD)
		_post(big, xf, -vx + 0.1, hd + vd - 0.12, -0.2, 0.16, DARK_WOOD)
		_post(big, xf, vx - 0.1, hd + vd - 0.12, -0.2, 0.16, DARK_WOOD)
		var np := 3 if W < 7.5 else 4
		var roof_lo := H - 0.65
		for i in np:
			var x := lerpf(-vx + 0.1, vx - 0.1, float(i) / (np - 1))
			big.box(xf.translated_local(Vector3(x, 0, hd + vd - 0.12)), Vector3(0.14, roof_lo, 0.14), WHITE)
		_lean_to(big, xf, -vx - 0.15, vx + 0.15, hd, hd + vd + 0.3, H - 0.08, roof_lo - 0.05, roof, rust, WHITE)
		# Railing with a gap for the steps.
		var gap := door_x
		for side: float in [-1.0, 1.0]:
			var xa := -vx + 0.1 if side < 0.0 else gap + 0.6
			var xb := gap - 0.6 if side < 0.0 else vx - 0.1
			if xb - xa < 0.3:
				continue
			_bar(det, xf * Vector3(xa, 0.92, hd + vd - 0.12), xf * Vector3(xb, 0.92, hd + vd - 0.12), 0.07, WHITE)
			var x := xa + 0.3
			while x < xb - 0.15:
				det.box(xf.translated_local(Vector3(x, 0, hd + vd - 0.12)), Vector3(0.05, 0.9, 0.05), WHITE)
				x += 0.32
		for sx: float in [-1.0, 1.0]:
			_bar(det, xf * Vector3(sx * (vx - 0.1), 0.92, hd + 0.05), xf * Vector3(sx * (vx - 0.1), 0.92, hd + vd - 0.12), 0.07, WHITE)
		_steps(det, xf, gap, hd + vd, 1.0, 1.1, WOOD)
		# A rocking chair or a hammock.
		if r.randf() < 0.5:
			var cx := r.randf_range(-vx + 0.8, vx - 0.8)
			if absf(cx - gap) > 0.9:
				det.box(xf.translated_local(Vector3(cx, 0.0, hd + vd * 0.5)), Vector3(0.55, 0.45, 0.55), DARK_WOOD)
				det.box(xf.translated_local(Vector3(cx, 0.45, hd + vd * 0.5 - 0.25)), Vector3(0.55, 0.6, 0.06), DARK_WOOD)
		else:
			var hc: Color = [Color(0.9, 0.3, 0.25, 0.9), Color(0.25, 0.6, 0.8, 0.9), Color(0.95, 0.8, 0.3, 0.9)][r.randi() % 3]
			var a := xf * Vector3(-vx + 0.25, 1.7, hd + vd - 0.3)
			var c := xf * Vector3(-vx + 0.25 + minf(2.6, vx - 0.5), 1.7, hd + 0.35)
			var m := (a + c) * 0.5 - Vector3(0, 0.9, 0)
			_bar(det, a, m, 0.28, hc)
			_bar(det, m, c, 0.28, hc)
	else:
		# Small tin hood over the door and a step.
		_lean_to(big, xf, door_x - 0.9, door_x + 0.9, hd, hd + 0.9, 2.65, 2.4, roof, rust, WHITE)
		_steps(det, xf, door_x, hd, 1.0, 1.2, STUCCO)
	if stilt:
		_steps(det, xf, 0.0, -hd, -1.0, 1.0, WOOD)


# ----------------------------------------------------------------- church ---

func _church(big: LifeMeshBuilder, det: LifeMeshBuilder, ch: Dictionary) -> void:
	var W: float = ch["w"]
	var D: float = ch["d"]
	var H := 5.2
	var fy: float = ch["floor_y"]
	var p: Vector2 = ch["pos"]
	var xf := Transform3D(Basis(Vector3.UP, float(ch["yaw"])), Vector3(p.x, fy, p.y))
	var white := Color(0.97, 0.96, 0.92, 0.85)
	var roof := Color(0.70, 0.18, 0.14, 0.5)
	var hw := W * 0.5
	var hd := D * 0.5
	var depth := fy - float(ch["ground_min"]) + 0.3
	big.box(xf.translated_local(Vector3(0, -depth, 0)), Vector3(W + 0.3, depth, D + 0.3), STUCCO)
	_wall(big, xf, Vector2(-hw, hd), Vector2(hw, hd), 0.0, H, white, 0.0, false)
	_wall(big, xf, Vector2(hw, hd), Vector2(hw, -hd), 0.0, H, white, 0.0, false)
	_wall(big, xf, Vector2(hw, -hd), Vector2(-hw, -hd), 0.0, H, white, 0.0, false)
	_wall(big, xf, Vector2(-hw, -hd), Vector2(-hw, hd), 0.0, H, white, 0.0, false)
	# Ridge along local Z: build the roof in a frame turned by 90 degrees.
	var xr := xf * Transform3D(Basis(Vector3.UP, PI * 0.5), Vector3.ZERO)
	_gable_roof(big, xr, D, W, H, W * 0.55, 0.5, 0.6, roof, 0.25, white, white, false)
	# Buttress-like pilasters and tall windows down both sides.
	var glow := Color(1.0, 0.72, 0.40, 0.4)
	for sx: float in [-1.0, 1.0]:
		for k in 4:
			var z := lerpf(-hd + 1.8, hd - 1.8, float(k) / 3.0)
			_window(big, det, xf, Vector3(sx * hw, 2.7, z), Vector3(0, 0, -sx), Vector3(sx, 0, 0), 0.75, 2.0, glow if k % 2 == 0 else glow.darkened(0.3), Color(0, 0, 0, -1))
			big.box(xf.translated_local(Vector3(sx * (hw + 0.1), 0, z + (hd - 1.8) / 3.0)), Vector3(0.3, H, 0.4), white)
	# Bell tower in front (+Z) with an open belfry, a pyramid roof and a cross.
	var tz := hd + 1.0
	var ts := 3.2
	var tower := xf.translated_local(Vector3(0, 0, tz))
	big.box(tower.translated_local(Vector3(0, -depth, 0)), Vector3(ts, 9.4 + depth, ts), white)
	big.box(tower.translated_local(Vector3(0, 9.4, 0)), Vector3(ts + 0.3, 0.25, ts + 0.3), white)
	for cx: float in [-1.0, 1.0]:
		for cz: float in [-1.0, 1.0]:
			big.box(tower.translated_local(Vector3(cx * (ts * 0.5 - 0.22), 9.65, cz * (ts * 0.5 - 0.22))), Vector3(0.44, 2.1, 0.44), white)
	big.box(tower.translated_local(Vector3(0, 11.75, 0)), Vector3(ts + 0.4, 0.3, ts + 0.4), white)
	big.mark = Vector2(8, 0)
	big.cylinder(tower.translated_local(Vector3(0, 10.0, 0)), 0.55, 0.3, 0.0, 0.9, 10, Color(0.62, 0.47, 0.22, 0.4))
	big.mark = Vector2(11, 0.3)
	big.cone(tower * Transform3D(Basis(Vector3.UP, PI * 0.25), Vector3.ZERO), (ts + 0.5) * 0.7071, 12.05, 14.6, 4, roof)
	big.mark = Vector2.ZERO
	big.box(tower.translated_local(Vector3(0, 14.4, 0)), Vector3(0.12, 1.6, 0.12), WHITE)
	big.box(tower.translated_local(Vector3(0, 15.4, 0)), Vector3(0.8, 0.12, 0.12), WHITE)
	# Door (double, dark red) in the tower, a round-ish window above, steps.
	var fz := tz + ts * 0.5
	big.box(xf.translated_local(Vector3(0, 0, fz)), Vector3(2.0, 3.0, 0.06), Color(0.85, 0.82, 0.76, 0.8))
	big.mark = Vector2(5, 0)
	_q(big, xf, Vector3(-0.8, 0, fz + 0.07), Vector3(0.8, 0, fz + 0.07), Vector3(0.8, 2.75, fz + 0.07), Vector3(-0.8, 2.75, fz + 0.07),
		Color(0.45, 0.14, 0.12, 0.8), Vector3(0, 0, 1), Vector2(0, 0), Vector2(0, 0), Vector2(0, 0.6), Vector2(0, 0.6))
	big.mark = Vector2.ZERO
	_window(big, det, xf, Vector3(0, 5.2, fz), Vector3(1, 0, 0), Vector3(0, 0, 1), 0.8, 0.8, glow, Color(0, 0, 0, -1))
	_window(big, det, xf, Vector3(0, 8.0, fz), Vector3(1, 0, 0), Vector3(0, 0, 1), 0.6, 1.0, Color(0, 0, 0, 0.2), Color(0, 0, 0, -1))
	_steps(big, xf, 0.0, fz, 1.0, 3.0, STUCCO)
	big.mark = Vector2(1, 0)
	for sx: float in [-1.4, 1.4]:
		big.box(xf.translated_local(Vector3(sx, 2.5, fz + 0.1)), Vector3(0.18, 0.26, 0.18), LAMP)
		_glows.append([xf * Vector3(sx, 2.5, fz + 0.3), LAMP, 0.6, 2.4, -99.0, 1.4])
	big.mark = Vector2.ZERO
	# Floodlit at night: warm uplight washes up the tower front and both long walls, a
	# pool on the steps, and a glow in the belfry, so the church stands out of the village.
	var wash := Color(1.0, 0.76, 0.46, 0.8)
	_wall_wash(xf, Vector3(0, 0, fz + 0.1), Vector3(1, 0, 0), ts * 0.5 + 0.6, 12.0, wash)
	for sx: float in [-1.0, 1.0]:
		for z0: float in [-hd * 0.5, hd * 0.5]:
			_wall_wash(xf, Vector3(sx * (hw + 0.12), 0, z0), Vector3(0, 0, 1), hd * 0.55, H + 1.5, wash)
	var steps_c := xf * Vector3(0, 0, fz + 1.8)
	_ground_pool(steps_c, 4.5, Color(1.0, 0.78, 0.50, 0.6))
	_glows.append([tower * Vector3(0, 10.4, 0), Color(1.0, 0.80, 0.52), 1.4, 2.6, -99.0, 0.9])


# --------------------------------------------------------------- rum shop ---

func _shop(big: LifeMeshBuilder, det: LifeMeshBuilder, sh: Dictionary) -> void:
	var W: float = sh["w"]
	var D: float = sh["d"]
	var H := 2.9
	var fy: float = sh["floor_y"]
	var p: Vector2 = sh["pos"]
	var xf := Transform3D(Basis(Vector3.UP, float(sh["yaw"])), Vector3(p.x, fy, p.y))
	var wall := Color(0.98, 0.84, 0.32, 0.85)
	var trim := Color(0.86, 0.22, 0.18, 0.7)
	var roof := Color(0.22, 0.50, 0.34, 0.5)
	var hw := W * 0.5
	var hd := D * 0.5
	var depth := fy - float(sh["ground_min"]) + 0.3
	big.box(xf.translated_local(Vector3(0, -depth, 0)), Vector3(W + 0.2, depth, D + 0.2), WOOD)
	_wall(big, xf, Vector2(-hw, hd), Vector2(hw, hd), 0.0, H, wall)
	_wall(big, xf, Vector2(hw, hd), Vector2(hw, -hd), 0.0, H, wall, W)
	_wall(big, xf, Vector2(hw, -hd), Vector2(-hw, -hd), 0.0, H, wall, W + D)
	_wall(big, xf, Vector2(-hw, -hd), Vector2(-hw, hd), 0.0, H, wall, 2.0 * W + D)
	for cx: float in [-hw, hw]:
		for cz: float in [-hd, hd]:
			big.box(xf.translated_local(Vector3(cx, 0, cz)), Vector3(0.16, H, 0.16), trim)
	_gable_roof(big, xf, W, D, H, D * 0.4, 0.4, 0.5, roof, 0.6, wall, trim)
	# Serving hatch: dark inside, shelves of bottles, counter, propped-up flap.
	var hx0 := -hw + 0.7
	var hx1 := hw - 1.9
	var z := hd + 0.04
	_q(big, xf, Vector3(hx0, 0.95, z), Vector3(hx1, 0.95, z), Vector3(hx1, 2.25, z), Vector3(hx0, 2.25, z), Color(0.07, 0.05, 0.04, 0.9), Vector3(0, 0, 1))
	var bottle := [Color(0.25, 0.55, 0.25, 0.2), Color(0.70, 0.40, 0.12, 0.2), Color(0.85, 0.85, 0.80, 0.2), Color(0.55, 0.15, 0.10, 0.2)]
	for row: float in [1.45, 1.85]:
		det.box(xf.translated_local(Vector3((hx0 + hx1) * 0.5, row - 0.03, z + 0.01)), Vector3(hx1 - hx0 - 0.2, 0.03, 0.03), DARK_WOOD)
		var x := hx0 + 0.25
		while x < hx1 - 0.2:
			det.box(xf.translated_local(Vector3(x, row, z + 0.02)), Vector3(0.07, 0.26, 0.02), bottle[int(x * 7.0) % 4])
			x += 0.17
	big.box(xf.translated_local(Vector3((hx0 + hx1) * 0.5, 0.9, z + 0.2)), Vector3(hx1 - hx0 + 0.3, 0.08, 0.5), DARK_WOOD)
	var flap := xf * Transform3D(Basis(Vector3.RIGHT, -1.05), Vector3((hx0 + hx1) * 0.5, 2.3, z + 0.02))
	big.box(flap, Vector3(hx1 - hx0 + 0.2, 0.06, 1.3), trim)
	# Side door.
	big.box(xf.translated_local(Vector3(hw - 1.0, 0, z - 0.02)), Vector3(0.95, 2.1, 0.06), Color(0.20, 0.45, 0.60, 0.8))
	# Deck in front with a lean-to roof on red posts; the sign on its front edge.
	var vd := 3.0
	big.box(xf.translated_local(Vector3(0, -0.2, hd + vd * 0.5)), Vector3(W, 0.2, vd), WOOD)
	_post(big, xf, -hw + 0.1, hd + vd - 0.1, -0.18, 0.16, DARK_WOOD)
	_post(big, xf, hw - 0.1, hd + vd - 0.1, -0.18, 0.16, DARK_WOOD)
	for i in 4:
		var x := lerpf(-hw + 0.1, hw - 0.1, float(i) / 3.0)
		big.box(xf.translated_local(Vector3(x, 0, hd + vd - 0.1)), Vector3(0.16, H - 0.45, 0.16), trim)
	_lean_to(big, xf, -hw - 0.2, hw + 0.2, hd, hd + vd + 0.3, H - 0.05, H - 0.5, roof, 0.6, trim)
	_steps(det, xf, 0.0, hd + vd, 1.0, 1.6, WOOD)
	var sy := H - 0.55
	var sz := hd + vd + 0.38
	var board_w := 5.8
	big.box(xf.translated_local(Vector3(0, sy, sz)), Vector3(board_w, 1.15, 0.08), Color(0.10, 0.30, 0.22, 0.8))
	for sx: float in [-board_w * 0.5 + 0.1, board_w * 0.5 - 0.1]:
		big.box(xf.translated_local(Vector3(sx, sy - 0.1, sz - 0.05)), Vector3(0.12, 1.35, 0.12), DARK_WOOD)
	var text := "RUM SHOP"
	var px := 0.098
	var tw := (text.length() * 6 - 1) * px
	big.mark = Vector2(1, 0)
	var letter := Color(1.0, 0.84, 0.30, 0.5)
	LifeMeshBuilder.pixel_text(text, func(cx: int, cy: int) -> void:
		var x0 := -tw * 0.5 + cx * px
		var y0 := sy + 0.92 - (cy + 1) * px
		_q(big, xf, Vector3(x0, y0, sz + 0.05), Vector3(x0 + px, y0, sz + 0.05), Vector3(x0 + px, y0 + px, sz + 0.05), Vector3(x0, y0 + px, sz + 0.05),
			letter, Vector3(0, 0, 1)))
	big.mark = Vector2.ZERO
	# Party lights out to two poles on the sand, tables, stools and rum barrels.
	var gy := func(lx: float, lz: float) -> float:
		var wp := xf * Vector3(lx, 0, lz)
		return Island.grid_height(wp.x, wp.z) - fy
	var poles := [Vector3(-hw - 2.5, 0, hd + vd + 7.0), Vector3(hw + 2.5, 0, hd + vd + 7.5)]
	for pp: Vector3 in poles:
		var g: float = gy.call(pp.x, pp.z)
		det.box(xf.translated_local(Vector3(pp.x, g - 0.3, pp.z)), Vector3(0.12, 3.6, 0.12), DARK_WOOD)
	var corners := [xf * Vector3(-hw - 0.1, H - 0.55, hd + vd + 0.3), xf * Vector3(hw + 0.1, H - 0.55, hd + vd + 0.3)]
	var tops: Array[Vector3] = []
	for pp: Vector3 in poles:
		tops.append(xf * Vector3(pp.x, float(gy.call(pp.x, pp.z)) + 3.2, pp.z))
	LifeModels.light_string(big, corners[0], tops[0], 7)
	LifeModels.light_string(big, corners[1], tops[1], 7)
	LifeModels.light_string(big, tops[0], tops[1], 9)
	# Night: the bulbs as glow sprites (a few per string) and a warm pool on the yard.
	var bulb_cols := [Color(1.0, 0.85, 0.4), Color(1.0, 0.45, 0.35), Color(0.55, 0.9, 1.0), Color(0.65, 1.0, 0.55)]
	var k_b := 0
	for ab: Array in [[corners[0], tops[0]], [corners[1], tops[1]], [tops[0], tops[1]]]:
		for t: float in [0.2, 0.5, 0.8]:
			var bp: Vector3 = (ab[0] as Vector3).lerp(ab[1], t) - Vector3(0, sin(t * PI) * 0.5, 0)
			_glows.append([bp, bulb_cols[k_b % 4], 0.35, 1.5, -99.0, 1.0])
			k_b += 1
	var yard := xf * Vector3(0, 0, hd + vd + 3.5)
	_ground_pool(Vector3(yard.x, Island.grid_height(yard.x, yard.z), yard.z), 6.5, Color(1.0, 0.72, 0.42, 0.4))
	var tcols := [Color(0.85, 0.25, 0.20, 0.8), Color(0.20, 0.55, 0.75, 0.8), Color(0.95, 0.80, 0.25, 0.8)]
	for k in 3:
		var lx := lerpf(-3.0, 3.0, float(k) / 2.0)
		var lz := hd + vd + 3.5 + (k % 2) * 1.2
		var g: float = gy.call(lx, lz)
		var tx := xf.translated_local(Vector3(lx, g, lz))
		det.cylinder(tx, 0.06, 0.06, 0.0, 0.72, 5, DARK_WOOD, false)
		det.cylinder(tx, 0.55, 0.55, 0.72, 0.78, 10, tcols[k])
		for a in 3:
			var ang := TAU * a / 3.0 + k
			det.cylinder(tx.translated_local(Vector3(cos(ang) * 0.85, 0, sin(ang) * 0.85)), 0.18, 0.18, 0.0, 0.45, 6, WOOD)
		if k == 1:
			LifeModels.umbrella(det, xf * Vector3(lx, g, lz), Color(0.95, 0.35, 0.25, 0.8), Color(0.98, 0.92, 0.70, 0.8), 0.04)
	for k in 3:
		var bx := xf * Vector3(-hw - 0.7, 0, -hd + 0.8 + k * 0.85)
		var tb := Transform3D(Basis(), Vector3(bx.x, Island.grid_height(bx.x, bx.z) - 0.05, bx.z))
		det.cylinder(tb, 0.36, 0.36, 0.0, 0.9, 8, Color(0.50, 0.32, 0.18, 0.8))
		det.cylinder(tb, 0.375, 0.375, 0.15, 0.22, 8, Color(0.2, 0.2, 0.2, 0.5), false)
		det.cylinder(tb, 0.375, 0.375, 0.68, 0.75, 8, Color(0.2, 0.2, 0.2, 0.5), false)


# ------------------------------------------------------------------ harbour ---

func _jetty(b: LifeMeshBuilder, j: Dictionary) -> void:
	var start: Vector2 = j["start"]
	var dir: Vector2 = j["dir"]
	var ln: float = j["len"]
	var deck_y: float = j["deck_y"]
	var yaw := VillageLayout.yaw_to(dir)
	var xf := Transform3D(Basis(Vector3.UP, yaw), Vector3(start.x, deck_y, start.y))
	# Walkway along local +Z, the tee at the end.
	b.box(xf.translated_local(Vector3(0, -0.25, ln * 0.5)), Vector3(2.6, 0.25, ln), DARK_WOOD)
	b.box(xf.translated_local(Vector3(0, -0.25, ln + 2.0)), Vector3(12.0, 0.25, 4.0), DARK_WOOD)
	b.mark = Vector2(5, 0)
	_q(b, xf, Vector3(-1.3, 0.01, 0), Vector3(1.3, 0.01, 0), Vector3(1.3, 0.01, ln), Vector3(-1.3, 0.01, ln), WOOD, Vector3.UP,
		Vector2(0, 0), Vector2(0, 0), Vector2(0, ln), Vector2(0, ln))
	_q(b, xf, Vector3(-6.0, 0.01, ln), Vector3(6.0, 0.01, ln), Vector3(6.0, 0.01, ln + 4.0), Vector3(-6.0, 0.01, ln + 4.0), WOOD, Vector3.UP,
		Vector2(0, 0), Vector2(0, 0), Vector2(0, 4.0), Vector2(0, 4.0))
	b.mark = Vector2.ZERO
	var s := 0.0
	while s <= ln:
		for sx: float in [-1.2, 1.2]:
			b.cylinder(xf.translated_local(Vector3(sx, -deck_y - 3.0, s)), 0.13, 0.13, 0.0, deck_y + 3.0 - 0.2, 5, Color(0.40, 0.31, 0.23, 0.9), false)
		s += 6.0
	for sx: float in [-5.7, -2.0, 2.0, 5.7]:
		for sz: float in [ln + 0.2, ln + 3.8]:
			b.cylinder(xf.translated_local(Vector3(sx, -deck_y - 3.0, sz)), 0.14, 0.14, 0.0, deck_y + 3.6, 5, Color(0.40, 0.31, 0.23, 0.9), true)
	# Lamp post at the end.
	b.box(xf.translated_local(Vector3(5.6, 0, ln + 3.6)), Vector3(0.12, 3.2, 0.12), DARK_WOOD)
	b.mark = Vector2(1, 0)
	b.box(xf.translated_local(Vector3(5.6, 3.2, ln + 3.6)), Vector3(0.3, 0.35, 0.3), LAMP)
	b.mark = Vector2.ZERO
	_glows.append([xf * Vector3(5.6, 3.2, ln + 3.6), LAMP, 0.8, 3.0, -99.0, 1.6])
	_flat_pool(xf * Vector3(4.5, 0.03, ln + 2.4), 4.5, Color(1.0, 0.76, 0.48, 0.45))


static func _append(dst: LifeMeshBuilder, src: LifeMeshBuilder, xf: Transform3D) -> void:
	var nb := xf.basis.inverse().transposed()
	for i in src.verts.size():
		dst.verts.append(xf * src.verts[i])
		dst.norms.append((nb * src.norms[i]).normalized())
	dst.cols.append_array(src.cols)
	dst.uvs.append_array(src.uvs)
	dst.uv2s.append_array(src.uv2s)


func _lagoon_boats(b: LifeMeshBuilder, boats: Array) -> void:
	var stripes := [Color(0.15, 0.35, 0.65, 0.6), Color(0.85, 0.25, 0.2, 0.6)]
	var k := 0
	for bt: Array in boats:
		var p: Vector2 = bt[0]
		var src := LifeMeshBuilder.new()
		match str(bt[2]):
			"catamaran":
				LifeModels.catamaran(src)
			"fishing":
				LifeModels.fishing_boat(src, true)
			_:
				LifeModels.sailboat(src, Color(0.97, 0.97, 0.95, 0.3) if k == 0 else Color(0.15, 0.30, 0.55, 0.3), stripes[k % 2])
				k += 1
		_append(b, src, Transform3D(Basis(Vector3.UP, float(bt[1])), Vector3(p.x, 0.0, p.y)))


## Wooden fishing boat pulled up on the sand, bow up the beach, nets and buoys.
func _beach_boat(b: LifeMeshBuilder, bt: Dictionary) -> void:
	var p: Vector2 = bt["pos"]
	var L: float = bt["len"]
	var col: Color = bt["col"]
	col.a = 0.6
	var gy := Island.grid_height(p.x, p.y)
	var heel := _rng.randf_range(-0.12, 0.12)
	var xf := Transform3D(Basis(Vector3.UP, float(bt["yaw"])) * Basis(Vector3.BACK, heel) * Basis(Vector3.RIGHT, -0.04),
		Vector3(p.x, gy + 0.36, p.y))
	LifeModels.smooth_hull(b, xf, {"length": L, "beam": L * 0.27, "draft": 0.42, "free": 0.5, "bow_rise": 0.5, "stern_rise": 0.08,
		"transom": 0.7, "full": 2.2, "col": col, "open": true, "inner": Color(0.62, 0.50, 0.36, 0.9), "stations": 10, "ring": 5})
	# Outboard on the transom, oars.
	b.box(xf.translated_local(Vector3(0, 0.25, L * 0.5 + 0.1)), Vector3(0.35, 0.55, 0.45), Color(0.15, 0.15, 0.17, 0.4))
	b.box(xf.translated_local(Vector3(0, -0.3, L * 0.5 + 0.2)), Vector3(0.08, 0.6, 0.12), Color(0.15, 0.15, 0.17, 0.4))
	_bar(b, xf * Vector3(-0.25, 0.45, -1.2), xf * Vector3(0.2, 0.45, 1.6), 0.06, WOOD)
	if bt["net"]:
		b.ellipsoid(xf.translated_local(Vector3(0, 0.15, 0.6)), Vector3(L * 0.1, 0.22, L * 0.18), 7, 3, Color(0.22, 0.38, 0.40, 0.95))
		for k in 3:
			b.ellipsoid(xf.translated_local(Vector3(_rng.randf_range(-0.3, 0.3), 0.36, 0.2 + k * 0.5)), Vector3(0.09, 0.09, 0.09), 5, 3, Color(0.98, 0.45, 0.10, 0.5))
	# A couple of buoys and a fish crate on the sand beside it.
	var side := Vector3(1, 0, 0) if _rng.randf() < 0.5 else Vector3(-1, 0, 0)
	var cp := xf * (side * 1.4 + Vector3(0, 0, 0.8))
	b.box(Transform3D(Basis(Vector3.UP, _rng.randf() * TAU), Vector3(cp.x, Island.grid_height(cp.x, cp.z) - 0.05, cp.z)), Vector3(0.6, 0.35, 0.4), Color(0.30, 0.55, 0.80, 0.6))
	for k in 2:
		var bp := xf * (side * (1.3 + k * 0.4) + Vector3(0, 0, -0.8 - k * 0.5))
		b.ellipsoid(Transform3D(Basis(), Vector3(bp.x, Island.grid_height(bp.x, bp.z) + 0.15, bp.z)), Vector3(0.2, 0.2, 0.2), 6, 3,
			Color(0.98, 0.45, 0.10, 0.5) if k == 0 else Color(0.95, 0.95, 0.9, 0.5))


## Net drying rack: three posts, a top pole, nets hanging in sagging folds.
func _rack(b: LifeMeshBuilder, rk: Dictionary) -> void:
	var p: Vector2 = rk["pos"]
	var xf := Transform3D(Basis(Vector3.UP, float(rk["yaw"])), Vector3(p.x, Island.grid_height(p.x, p.y), p.y))
	var span := 5.0
	for k in 3:
		var x := -span * 0.5 + k * span * 0.5
		var wp := xf * Vector3(0, 0, x)
		var g := Island.grid_height(wp.x, wp.z) - xf.origin.y
		b.cylinder(xf.translated_local(Vector3(0, g - 0.3, x)), 0.07, 0.06, 0.0, 2.5 - g + 0.3, 5, DARK_WOOD, false)
	_bar(b, xf * Vector3(0, 2.3, -span * 0.5 - 0.3), xf * Vector3(0, 2.3, span * 0.5 + 0.3), 0.08, WOOD)
	var nets := [Color(0.36, 0.62, 0.62, 0.95), Color(0.80, 0.50, 0.30, 0.95)]
	b.mark = Vector2(6, 0)
	for k in 2:
		var z0 := -span * 0.5 + 0.1 + k * span * 0.5
		var z1 := z0 + span * 0.5 - 0.2
		var col: Color = nets[k]
		var rows := 4
		for j in rows:
			var t0 := float(j) / rows
			var t1 := float(j + 1) / rows
			var y0 := 2.25 - t0 * 1.6
			var y1 := 2.25 - t1 * 1.6
			var sag0 := 0.25 * t0
			var sag1 := 0.25 * t1
			for i in 4:
				var a0 := float(i) / 4.0
				var a1 := float(i + 1) / 4.0
				var bul := func(a: float, s: float) -> float: return sin(a * PI) * s
				var q00 := Vector3(bul.call(a0, sag0), y0 - sin(a0 * PI) * 0.12, lerpf(z0, z1, a0))
				var q10 := Vector3(bul.call(a1, sag0), y0 - sin(a1 * PI) * 0.12, lerpf(z0, z1, a1))
				var q11 := Vector3(bul.call(a1, sag1), y1 - sin(a1 * PI) * 0.12, lerpf(z0, z1, a1))
				var q01 := Vector3(bul.call(a0, sag1), y1 - sin(a0 * PI) * 0.12, lerpf(z0, z1, a0))
				for sd: float in [1.0, -1.0]:
					_q(b, xf, q00, q10, q11, q01, col, Vector3(sd, 0, 0), Vector2(a0, t0), Vector2(a1, t0), Vector2(a1, t1), Vector2(a0, t1))
	b.mark = Vector2.ZERO


## Laundry line between two T-posts with sheets and shirts.
func _laundry(b: LifeMeshBuilder, a: Vector3, c: Vector3) -> void:
	for p: Vector3 in [a, c]:
		b.box(Transform3D(Basis(), p - Vector3(0, 0.3, 0)), Vector3(0.08, 2.4, 0.08), WOOD)
	var top_a := a + Vector3(0, 2.0, 0)
	var top_c := c + Vector3(0, 2.0, 0)
	var dir := (top_c - top_a)
	var ln := dir.length()
	var t := dir / ln
	var n := t.cross(Vector3.UP).normalized()
	var line_at := func(s: float) -> Vector3: return top_a + t * s - Vector3(0, sin(s / ln * PI) * 0.22, 0)
	var steps := 5
	for i in steps:
		_bar(b, line_at.call(ln * i / steps), line_at.call(ln * (i + 1) / steps), 0.02, Color(0.9, 0.9, 0.88, 0.6))
	var cols := [Color(0.97, 0.97, 0.95, 0.9), Color(0.95, 0.35, 0.30, 0.9), Color(0.30, 0.55, 0.85, 0.9), Color(0.98, 0.85, 0.30, 0.9),
		Color(0.95, 0.60, 0.75, 0.9), Color(0.35, 0.75, 0.55, 0.9)]
	var s := 0.35
	b.mark = Vector2(6, 0)
	while s < ln - 0.5:
		var w := _rng.randf_range(0.45, 1.1)
		var h := _rng.randf_range(0.5, 1.1) if w > 0.7 else _rng.randf_range(0.45, 0.7)
		if s + w > ln - 0.2:
			break
		var p0: Vector3 = line_at.call(s)
		var p1: Vector3 = line_at.call(s + w)
		var sway := n * _rng.randf_range(-0.12, 0.12)
		var col: Color = cols[_rng.randi() % cols.size()]
		for sd: float in [1.0, -1.0]:
			_q(b, Transform3D.IDENTITY, p0, p1, p1 - Vector3(0, h, 0) + sway, p0 - Vector3(0, h, 0) + sway, col, n * sd)
		s += w + _rng.randf_range(0.1, 0.35)
	b.mark = Vector2.ZERO


func _street_lamp(b: LifeMeshBuilder, p: Vector3) -> void:
	b.cylinder(Transform3D(Basis(), p - Vector3(0, 0.3, 0)), 0.09, 0.07, 0.0, 5.0, 5, DARK_WOOD, false)
	var arm := p + Vector3(0, 4.55, 0)
	var to_road := -(VillageLayout.data()["to_sea"] as Vector2)
	var tip := arm + Vector3(to_road.x, 0, to_road.y) * 1.1
	_bar(b, arm, tip, 0.07, DARK_WOOD)
	b.box(Transform3D(Basis(), tip - Vector3(0, 0.05, 0)), Vector3(0.36, 0.12, 0.36), Color(0.2, 0.22, 0.2, 0.5))
	b.mark = Vector2(1, 0)
	b.box(Transform3D(Basis(), tip - Vector3(0, 0.32, 0)), Vector3(0.22, 0.27, 0.22), LAMP)
	b.mark = Vector2.ZERO
	_glows.append([tip - Vector3(0, 0.4, 0), LAMP, 0.9, 4.0, -99.0, 1.8])
	_ground_pool(Vector3(tip.x, p.y, tip.z), 6.0, Color(1.0, 0.74, 0.45, 0.5))


## Village dog (pose 0 standing, 1 lying, 2 sitting), local +Z = nose.
func _dog(b: LifeMeshBuilder, p: Vector3, yaw: float, pose: int) -> void:
	var cols := [Color(0.72, 0.52, 0.30, 0.9), Color(0.14, 0.12, 0.10, 0.9), Color(0.86, 0.80, 0.70, 0.9), Color(0.55, 0.32, 0.18, 0.9)]
	var col: Color = cols[_rng.randi() % cols.size()]
	var xf := Transform3D(Basis(Vector3.UP, yaw), p)
	var body_y := 0.46 if pose == 0 else (0.17 if pose == 1 else 0.34)
	var tilt := 0.0 if pose != 2 else -0.6
	var bxf := xf * Transform3D(Basis(Vector3.RIGHT, tilt), Vector3(0, body_y, 0 if pose != 2 else -0.08))
	b.ellipsoid(bxf, Vector3(0.14, 0.15, 0.33), 7, 4, col)
	var head := xf * Vector3(0, body_y + (0.17 if pose != 1 else 0.1) + (0.18 if pose == 2 else 0.0), 0.36 if pose != 2 else 0.2)
	b.ellipsoid(Transform3D(Basis(), head), Vector3(0.1, 0.1, 0.12), 6, 3, col)
	var nose := xf.basis * Vector3(0, -0.03, 0.12)
	b.ellipsoid(Transform3D(Basis(Vector3.UP, yaw), head + nose), Vector3(0.05, 0.05, 0.08), 5, 3, col.darkened(0.2))
	for sx: float in [-1.0, 1.0]:
		var ear := head + xf.basis * Vector3(sx * 0.07, 0.08, -0.02)
		b.tri2(ear, ear + xf.basis * Vector3(sx * 0.05, 0.1, 0.0), ear + xf.basis * Vector3(0, 0.0, 0.06), col.darkened(0.3))
	if pose == 0:
		for sx: float in [-0.08, 0.08]:
			for sz: float in [-0.22, 0.22]:
				b.box(xf.translated_local(Vector3(sx, 0, sz)), Vector3(0.06, body_y, 0.06), col)
		_bar(b, xf * Vector3(0, body_y + 0.05, -0.3), xf * Vector3(0, body_y + 0.25, -0.5), 0.05, col)
	elif pose == 1:
		for sx: float in [-0.07, 0.07]:
			_bar(b, xf * Vector3(sx, 0.05, 0.25), xf * Vector3(sx, 0.05, 0.48), 0.06, col)
		_bar(b, xf * Vector3(0.05, 0.08, -0.3), xf * Vector3(0.25, 0.04, -0.5), 0.05, col)
	else:
		for sx: float in [-0.08, 0.08]:
			_bar(b, xf * Vector3(sx, 0.32, 0.1), xf * Vector3(sx, 0.0, 0.14), 0.06, col)
			b.ellipsoid(xf.translated_local(Vector3(sx * 1.3, 0.1, -0.2)), Vector3(0.07, 0.1, 0.14), 5, 3, col)
		_bar(b, xf * Vector3(0, 0.05, -0.3), xf * Vector3(0.2, 0.03, -0.45), 0.05, col)


# ---------------------------------------------------------------- gardens ---

## Clipped hedge along the ground from a to c (foliage blobs, kind 10).
func _hedge(b: LifeMeshBuilder, a: Vector3, c: Vector3) -> void:
	var ln := Vector2(c.x - a.x, c.z - a.z).length()
	var n := maxi(1, int(ln / 1.0))
	b.mark = Vector2(10, 0)
	for i in n + 1:
		var t := float(i) / n
		var q := a.lerp(c, t)
		var y := Island.grid_height(q.x, q.z)
		var g := Color(0.16 + 0.05 * _rng.randf(), 0.34 + 0.08 * _rng.randf(), 0.10, 0.9)
		b.ellipsoid(Transform3D(Basis(Vector3.UP, _rng.randf() * TAU), Vector3(q.x, y + 0.5, q.z)),
			Vector3(0.62, _rng.randf_range(0.5, 0.65), 0.52), 5, 3, g)
	b.mark = Vector2.ZERO


## Bougainvillea / hibiscus: a leafy mound covered in flower clusters.
func _bloom_bush(b: LifeMeshBuilder, p: Vector3, r: float, flower: Color) -> void:
	b.mark = Vector2(10, 0)
	b.ellipsoid(Transform3D(Basis(), p + Vector3(0, r * 0.75, 0)), Vector3(r, r * 0.85, r), 7, 4, Color(0.18, 0.36, 0.12, 0.9))
	flower.a = 0.8
	for k in 7:
		var a := _rng.randf() * TAU
		var el := _rng.randf_range(0.1, 1.2)
		var dir := Vector3(cos(a) * cos(el), sin(el), sin(a) * cos(el))
		var q := p + Vector3(0, r * 0.75, 0) + dir * Vector3(r, r * 0.85, r) * 0.92
		b.ellipsoid(Transform3D(Basis(), q), Vector3(0.28, 0.22, 0.28) * r, 5, 3, flower.lightened(_rng.randf() * 0.15))
	b.mark = Vector2.ZERO


# ------------------------------------------------------------------ palms ---

## Small fenced vegetable plot: post-and-rail fence, rows of callaloo / pigeon peas and a
## few staked tomato canes. `c` centre on the ground, `fc` the house's facing.
func _plot(b: LifeMeshBuilder, c: Vector3, fc: Vector2, w: float, dd: float) -> void:
	var xf := Transform3D(Basis(Vector3.UP, VillageLayout.yaw_to(fc)), c)
	var hw := w * 0.5
	var hd := dd * 0.5
	var at := func(lx: float, lz: float, y: float) -> Vector3:
		var wp := xf * Vector3(lx, 0, lz)
		return Vector3(wp.x, Island.grid_height(wp.x, wp.z) + y, wp.z)
	var fence := Color(0.62, 0.50, 0.36, 0.85)
	var corners := [Vector2(-hw, -hd), Vector2(hw, -hd), Vector2(hw, hd), Vector2(-hw, hd)]
	for i in 4:
		var a: Vector2 = corners[i]
		var e: Vector2 = corners[(i + 1) % 4]
		var n := maxi(int(a.distance_to(e) / 1.2), 1)
		for k in n + 1:
			var q := a.lerp(e, float(k) / n)
			_bar(b, at.call(q.x, q.y, -0.2), at.call(q.x, q.y, 0.95), 0.07, fence)
		# Gate gap in the middle of the front rail.
		for y: float in [0.45, 0.85]:
			if i == 2:
				_bar(b, at.call(a.x, a.y, y), at.call(-0.5, a.y, y), 0.04, fence)
				_bar(b, at.call(0.5, e.y, y), at.call(e.x, e.y, y), 0.04, fence)
			else:
				_bar(b, at.call(a.x, a.y, y), at.call(e.x, e.y, y), 0.04, fence)
	# Rows of leafy crops (dark soil between them comes from the plot's own strip).
	var soil := Color(0.36, 0.26, 0.18, 0.95)
	var rows := maxi(int((w - 0.6) / 0.8), 2)
	for r in rows:
		var lx := lerpf(-hw + 0.5, hw - 0.5, float(r) / (rows - 1))
		_q(b, Transform3D.IDENTITY, at.call(lx - 0.3, -hd + 0.3, 0.04), at.call(lx + 0.3, -hd + 0.3, 0.04),
			at.call(lx + 0.3, hd - 0.3, 0.04), at.call(lx - 0.3, hd - 0.3, 0.04), soil, Vector3.UP)
		var greens := [Color(0.22, 0.45, 0.14, 0.9), Color(0.30, 0.52, 0.16, 0.9), Color(0.18, 0.38, 0.12, 0.9)]
		var z := -hd + 0.55
		while z < hd - 0.4:
			var hgt := _rng.randf_range(0.25, 0.5) if r % 3 != 1 else _rng.randf_range(0.6, 0.9)
			b.ellipsoid(Transform3D(Basis(), at.call(lx, z, hgt * 0.5)), Vector3(0.28, hgt * 0.6, 0.28), 4, 2, greens[(r + int(z * 3.0)) % 3])
			z += _rng.randf_range(0.45, 0.6)
		if r % 3 == 2:
			for zz: float in [-hd + 0.8, 0.0, hd - 0.8]:
				_bar(b, at.call(lx, zz, -0.1), at.call(lx, zz, 1.3), 0.03, Color(0.55, 0.45, 0.30, 0.85))
				b.ellipsoid(Transform3D(Basis(), at.call(lx, zz, 0.95)), Vector3(0.12, 0.12, 0.12), 4, 3, Color(0.85, 0.18, 0.10, 0.6))


# ---------------------------------------------------------------- night ---

## Light pool lying on the ground (follows the terrain) around `p`, radius `r`.
func _ground_pool(p: Vector3, r: float, col: Color) -> void:
	var n := 4
	var pts: Array[Vector3] = []
	for j in n + 1:
		for i in n + 1:
			var x := p.x + (float(i) / n * 2.0 - 1.0) * r
			var z := p.z + (float(j) / n * 2.0 - 1.0) * r
			pts.append(Vector3(x, Island.grid_height(x, z) + 0.12, z))
	for j in n:
		for i in n:
			var k := j * (n + 1) + i
			var u0 := float(i) / n
			var u1 := float(i + 1) / n
			var v0 := float(j) / n
			var v1 := float(j + 1) / n
			_pool_quad(pts[k], pts[k + 1], pts[k + n + 2], pts[k + n + 1], col, Vector2(u0, v0), Vector2(u1, v0), Vector2(u1, v1), Vector2(u0, v1))


## Flat pool (on a deck) around `p`.
func _flat_pool(p: Vector3, r: float, col: Color) -> void:
	_pool_quad(p + Vector3(-r, 0, -r), p + Vector3(r, 0, -r), p + Vector3(r, 0, r), p + Vector3(-r, 0, r), col,
		Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1))


## Uplight wash on a wall of `xf`: a quad standing at local `foot` along local `along`,
## brightest at the foot and fading upwards and sideways.
func _wall_wash(xf: Transform3D, foot: Vector3, along: Vector3, half_w: float, h: float, col: Color) -> void:
	var a := xf * (foot - along * half_w)
	var b := xf * (foot + along * half_w)
	var up := Vector3(0, h, 0)
	_pool_quad(a, b, b + up, a + up, col, Vector2(0, 0.5), Vector2(1, 0.5), Vector2(1, 0), Vector2(0, 0))


func _pool_quad(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, col: Color, t0: Vector2, t1: Vector2, t2: Vector2, t3: Vector2) -> void:
	for i: int in [0, 1, 2, 0, 2, 3]:
		_pool_v.append([p0, p1, p2, p3][i])
		_pool_uv.append([t0, t1, t2, t3][i])
		_pool_c.append(col)


## Builds the night-light meshes collected while building: one MultiMesh of glow sprites
## (windows, lamps, bulbs) and one mesh of light pools; both one draw call, hidden by day.
func _night_lights() -> void:
	var sh := load("res://shaders/village_glow.gdshader") as Shader
	glow_mat = ShaderMaterial.new()
	glow_mat.shader = sh
	pool_mat = ShaderMaterial.new()
	pool_mat.shader = sh
	pool_mat.set_shader_parameter("is_pool", true)
	var quad := QuadMesh.new()
	quad.size = Vector2(2.0, 2.0)
	quad.material = glow_mat
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = quad
	mm.instance_count = _glows.size()
	for i in _glows.size():
		var g: Array = _glows[i]
		mm.set_instance_transform(i, Transform3D(Basis(), g[0]))
		var c: Color = g[1]
		mm.set_instance_color(i, Color(c.r, c.g, c.b, 1.0))
		mm.set_instance_custom_data(i, Color(float(g[2]), float(g[3]), float(g[4]), float(g[5])))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "Village_Glow"
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.custom_aabb = _glow_aabb()
	# Lights read much farther than the buildings: a warm cluster from the approach.
	mmi.visibility_range_end = BUILD_RANGE * 1.5
	add_child(mmi)
	_range_nodes.append([mmi, mmi.visibility_range_end, mmi.cast_shadow])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = _pool_v
	arrays[Mesh.ARRAY_COLOR] = _pool_c
	arrays[Mesh.ARRAY_TEX_UV] = _pool_uv
	var pm := ArrayMesh.new()
	if not _pool_v.is_empty():
		pm.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		pm.surface_set_material(0, pool_mat)
	var pmi := MeshInstance3D.new()
	pmi.name = "Village_LightPools"
	pmi.mesh = pm
	pmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	pmi.visibility_range_end = 1600.0
	add_child(pmi)
	_range_nodes.append([pmi, pmi.visibility_range_end, pmi.cast_shadow])
	stats["glows"] = _glows.size()
	stats["pool_tris"] = _pool_v.size() / 3


func _glow_aabb() -> AABB:
	if _glows.is_empty():
		return AABB()
	var bb := AABB(_glows[0][0], Vector3.ZERO)
	for g: Array in _glows:
		bb = bb.expand(g[0])
	return bb.grow(4.0)


func _palms(palms: Array) -> void:
	var by_plant := {}
	for pr: Array in palms:
		var plant: String = pr[1]
		if not PlantDB.PLANTS.has(plant) or not ResourceLoader.exists("res://assets/vegetation/meshes/%s.res" % plant):
			continue
		if not by_plant.has(plant):
			by_plant[plant] = []
		by_plant[plant].append(pr[0])
	if by_plant.is_empty():
		return
	var atlas := LifeEggs.veg_atlas_path()
	if atlas == "":
		return
	palm_mat = ShaderMaterial.new()
	palm_mat.shader = load("res://shaders/veg_near.gdshader")
	palm_mat.set_shader_parameter("atlas", load(atlas))
	palm_mat.set_shader_parameter("near_range", 1.0e6)
	palm_mat.set_shader_parameter("fade", 1.0)
	palm_mat.set_shader_parameter("wind_dir", Vector2(-1.0, 0.12))
	palm_mat.set_shader_parameter("atlas_grid", float(PlantDB.ATLAS_GRID))
	palm_mat.set_shader_parameter("wind_strength", 1.6)
	var tris := 0
	for plant: String in by_plant:
		var xfs: Array = by_plant[plant]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.use_custom_data = true
		mm.mesh = load("res://assets/vegetation/meshes/%s.res" % plant)
		mm.instance_count = xfs.size()
		for i in xfs.size():
			mm.set_instance_transform(i, xfs[i])
			mm.set_instance_color(i, Color(1, 1, 1, 1))
			mm.set_instance_custom_data(i, Color(_rng.randf(), _rng.randf(), _rng.randf(), 0.0))
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "Village_Palm_" + plant
		mmi.multimesh = mm
		mmi.material_override = palm_mat
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		mmi.visibility_range_end = PALM_RANGE
		add_child(mmi)
		_range_nodes.append([mmi, PALM_RANGE, mmi.cast_shadow])
		tris += int(PlantDB.PLANTS[plant]["tris"]) * xfs.size()
		stats["meshes"] = int(stats.get("meshes", 0)) + 1
	stats["palm_tris"] = tris
	stats["palms"] = palms.size()
	stats["tris"] = int(stats.get("tris", 0)) + tris


# ---------------------------------------------------------------- terrain ---

## Footpaths into the terrain shader's `paths`, the beach road appended to its `roads`.
func _terrain_paths(d: Dictionary) -> void:
	var isl := get_parent().get_node_or_null("Island") if get_parent() else null
	var mat: ShaderMaterial = isl.get("terrain_material") if isl else null
	if mat == null:
		return
	var paths: PackedVector4Array = d["paths"]
	mat.set_shader_parameter("paths", paths)
	mat.set_shader_parameter("path_count", paths.size())
	# The island's roads plus the beach road (the uniform holds 24 segments).
	var segs := Island.road_segments()
	for sg in (d["road_segs"] as PackedVector4Array):
		if segs.size() >= 24:
			break
		segs.append(sg)
	mat.set_shader_parameter("roads", segs)
	mat.set_shader_parameter("road_count", segs.size())
