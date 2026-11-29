class_name LifeEggs
extends RefCounted
## Builds the easter eggs and the static "lived-in" props (beach bar, beaches, airport
## crew, perimeter road) for life.gd. Static parts become one merged mesh per site;
## animated parts are nodes registered with life.gd.



var life: LifeWorld
var sites: Dictionary
var rng := RandomNumberGenerator.new()


func _init(owner_node) -> void:
	life = owner_node
	rng.seed = 4711


func build_all() -> void:
	sites = LifeLayout.sites()
	_shipwreck()
	_pirates()
	_letters()
	_throne()
	_castaway()
	_falls()
	_lighthouse()
	_electra()
	_kraken()
	_ufo()
	_turtle()
	_duck_and_bottle()
	_beach_bar()
	_beaches()
	_airport()


static func gh(x: float, z: float) -> float:
	return Island.grid_height(x, z)


static func ground(p: Vector2) -> Vector3:
	return Vector3(p.x, Island.grid_height(p.x, p.y), p.y)


## Yaw so that local -Z points along the XZ direction d.
static func yaw_to(d: Vector2) -> float:
	return atan2(-d.x, -d.y)


static func v2(v: Vector3) -> Vector2:
	return Vector2(v.x, v.z)


## Nearest dry spot (>= min_h) from p moving towards `towards`.
static func dry(p: Vector2, towards: Vector2, min_h: float) -> Vector2:
	var q := p
	for i in 200:
		if Island.grid_height(q.x, q.y) >= min_h:
			return q
		q = q.move_toward(towards, 2.0)
	return q


static func wet(p: Vector2, dir: Vector2, depth: float) -> Vector2:
	var q := p
	for i in 400:
		if Island.grid_height(q.x, q.y) <= -depth:
			return q
		q += dir * 2.0
	return q


# ------------------------------------------------------------- shipwreck ---

func _shipwreck() -> void:
	var s: Dictionary = sites["shipwreck"]
	var p: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	var xf := Transform3D((Basis(Vector3.UP, 0.7) * Basis(Vector3.BACK, 0.38) * Basis(Vector3.RIGHT, 0.14)).scaled(Vector3.ONE * 1.25),
		Vector3(p.x, -0.9, p.z))
	LifeModels.galleon(b, xf, true)
	# Scattered debris: barrels and planks on the reef.
	for k in 6:
		var a := rng.randf() * TAU
		var r := rng.randf_range(14.0, 26.0)
		var q := Vector3(p.x + cos(a) * r, -0.15, p.z + sin(a) * r)
		if k % 2 == 0:
			b.cylinder(Transform3D(Basis(Vector3.BACK, PI * 0.5) * Basis(Vector3.UP, rng.randf() * 3.0), q), 0.5, 0.5, -0.6, 0.6, 7, LifeModels.WOOD)
		else:
			b.box(Transform3D(Basis(Vector3.UP, rng.randf() * 3.0), q), Vector3(0.5, 0.15, 3.0), LifeModels.DARK_WOOD)
	life.add_static("Egg_Shipwreck", b, 4500.0)
	life.add_flock(Vector3(p.x, 0, p.z), 8, 25.0, 60.0, 12.0, 35.0, 0, 1.7)


# --------------------------------------------------------- pirate cay ---

func _pirates() -> void:
	var s: Dictionary = sites["pirate_cay"]
	var c: Vector3 = s["pos"]
	var d: Vector2 = s["dir"]
	var side := Vector2(-d.y, d.x)
	var b := LifeMeshBuilder.new()
	# Ship anchored off the cay, bow into the trade wind (east).
	var sp := v2(c) + d * 115.0
	for i in 60:
		if gh(sp.x, sp.y) < -0.6:
			break
		sp += d * 4.0
	var ship_xf := Transform3D(Basis(Vector3.UP, yaw_to(Vector2(1, 0))), Vector3(sp.x, -1.2, sp.y))
	LifeModels.galleon(b, ship_xf, false)
	LifeModels.galleon_rig(b, ship_xf)
	b.cylinder(ship_xf.translated_local(Vector3(0, 2.5, -3.0)), 0.2, 0.2, 19.0, 23.5, 5, LifeModels.DARK_WOOD, false)
	life.add_flag(ship_xf * Vector3(0, 25.8, -3.0), 4.2, 2.8, Color(0.05, 0.05, 0.06), _jolly_roger)
	# Beach: chest, dug hole, X, shovel, a rowboat, campfire, palms, three pirates.
	var beach := dry(v2(c) + d * 45.0, v2(c), 1.2)
	var chest_p := beach.move_toward(v2(c), 8.0)
	var cy := gh(chest_p.x, chest_p.y)
	var cxf := Transform3D(Basis(Vector3.UP, yaw_to(-d)), Vector3(chest_p.x, cy - 0.2, chest_p.y))
	LifeModels.chest(b, cxf)
	var xpos := chest_p + side * 5.0
	var red := Color(0.70, 0.18, 0.12, 0.95)
	for a: float in [PI * 0.25, -PI * 0.25]:
		b.box(Transform3D(Basis(Vector3.UP, a + yaw_to(d)), Vector3(xpos.x, gh(xpos.x, xpos.y) - 0.15, xpos.y)), Vector3(0.7, 0.3, 4.5), red)
	b.ellipsoid(Transform3D(Basis(), Vector3(chest_p.x - side.x * 3.0, cy - 0.05, chest_p.y - side.y * 3.0)),
		Vector3(1.6, 0.25, 1.4), 8, 2, Color(0.45, 0.36, 0.22, 1.0))  # sand heap
	b.box(Transform3D(Basis(Vector3.BACK, 0.4), Vector3(chest_p.x - side.x * 2.0, cy, chest_p.y - side.y * 2.0)), Vector3(0.1, 1.6, 0.1), LifeModels.WOOD)
	var row := beach + d * 10.0 - side * 12.0
	LifeModels.hull(b, Transform3D(Basis(Vector3.UP, yaw_to(-d)) * Basis(Vector3.BACK, 0.2), Vector3(row.x, gh(row.x, row.y) + 0.2, row.y)),
		4.0, 1.6, 0.7, Color(0.45, 0.30, 0.20, 0.9), Color(0.60, 0.45, 0.30, 0.9))
	var fire := chest_p - d * 14.0 + side * 9.0
	_campfire(b, ground(fire))
	for k in 3:
		var pp := chest_p + side * (2.5 - k * 2.4) - d * (2.0 + k * 1.2)
		life.add_person(ground(pp), yaw_to(chest_p - pp) + 0.3, 0, 0.0)
	for k in 3:
		var pp := dry(v2(c) + side * (30.0 - k * 28.0) - d * (10.0 + k * 6.0), v2(c), 1.5)
		LifeModels.palm(b, Transform3D(Basis(Vector3.UP, rng.randf() * TAU), ground(pp) - Vector3(0, 0.3, 0)), rng.randf_range(8.0, 11.0))
	life.add_static("Egg_PirateCay", b, 5000.0)
	life.add_flock(c, 8, 30.0, 80.0, 15.0, 40.0)


func _jolly_roger(u: float, v: float) -> Color:
	# Tiny skull + crossbones bitmap on black.
	var img := [
		"............",
		"....####....",
		"...######...",
		"...#.##.#...",
		"...######...",
		"....#..#....",
		"..#......#..",
		"...##..##...",
		".....##.....",
		"...##..##...",
		"..#......#..",
		"............",
	]
	var x := clampi(int(u * 12.0), 0, 11)
	var y := clampi(int(v * 12.0), 0, 11)
	return Color(0.95, 0.95, 0.92) if (img[y] as String)[x] == "#" else Color(0.05, 0.05, 0.06)


func _campfire(b: LifeMeshBuilder, p: Vector3) -> void:
	for k in 6:
		var a := TAU * k / 6.0
		b.box(Transform3D(Basis(Vector3.UP, a), p + Vector3(cos(a) * 0.9, -0.1, sin(a) * 0.9)), Vector3(0.35, 0.3, 0.35), Color(0.4, 0.4, 0.42, 0.95))
	life.add_smoke(p + Vector3(0, 0.5, 0), 6, 18.0, 2.5, 0.12)
	var mb := b.mark
	b.mark = Vector2(2, 0)
	b.cone(Transform3D(Basis(), p), 0.55, -0.1, 0.9, 5, Color(1.0, 0.55, 0.12, 1.0))
	b.mark = mb


## A cell draped on the terrain (top follows the four corner heights + lift, skirt down
## to below the ground), so pixel text lies on any slope without floating walls.
static func drape_cell(b: LifeMeshBuilder, c: Vector2, ax: Vector2, ay: Vector2, sx: float, sz: float, col: Color, lift: float) -> void:
	var o := [c - ax * sx * 0.5 - ay * sz * 0.5, c + ax * sx * 0.5 - ay * sz * 0.5,
		c + ax * sx * 0.5 + ay * sz * 0.5, c - ax * sx * 0.5 + ay * sz * 0.5]
	var top: Array[Vector3] = []
	var bot: Array[Vector3] = []
	for q: Vector2 in o:
		var h := maxf(Island.grid_height(q.x, q.y), 0.05)
		top.append(Vector3(q.x, h + lift, q.y))
		bot.append(Vector3(q.x, h - 0.8, q.y))
	# Top: pick the winding that faces up.
	var n := (top[2] - top[0]).cross(top[1] - top[0])
	if n.y > 0.0:
		b.quad(top[0], top[1], top[2], top[3], col)
	else:
		b.quad(top[3], top[2], top[1], top[0], col)
	var side := col.darkened(0.25)
	for i in 4:
		var j := (i + 1) % 4
		b.tri2(top[i], top[j], bot[j], side)
		b.tri2(top[i], bot[j], bot[i], side)


# --------------------------------------------------- SPEEDSEAT monument ---

func _letters() -> void:
	# Hollywood-sign style: 25 m white block letters standing on the volcano's south face,
	# leaning back slightly, on dark steel posts - they tower over the jungle canopy.
	var s: Dictionary = sites["letters"]
	var c: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	var px := 3.7
	var text := "SPEEDSEAT"
	var width := LifeMeshBuilder.pixel_text(text, func(_c: int, _r: int) -> void: pass)
	var white := Color(0.97, 0.97, 0.94, 0.7)
	var red := Color(0.88, 0.10, 0.10, 0.5)
	var steel := Color(0.25, 0.26, 0.28, 0.5)
	var lean := Basis(Vector3.RIGHT, -0.17)
	var bases := {}
	for li in text.length():
		var lx := c.x + (li * 6 + 2 - width * 0.5) * px
		var lo := 1.0e9
		for k in 5:
			for j in 3:
				lo = minf(lo, gh(lx + (k - 2) * px, c.z - 3.0 + j * 3.0))
		bases[li] = Transform3D(lean, Vector3(lx, lo - 1.0, c.z))
		var xf: Transform3D = bases[li]
		for sx: float in [-1.6, 1.6]:
			b.box(xf.translated_local(Vector3(sx * px, -2.0, -1.6)), Vector3(0.5, 7.0 * px * 0.75, 0.5), steel)
		b.box(xf.translated_local(Vector3(0, 7.0 * px * 0.4, -1.6)), Vector3(5.2 * px, 0.4, 0.4), steel)
		b.box(xf.translated_local(Vector3(0, -0.2, 0)), Vector3(5.6 * px, 1.6, 1.3), red)
	LifeMeshBuilder.pixel_text(text, func(col: int, row: int) -> void:
		var li := col / 6
		var xf: Transform3D = bases[li]
		var lx := (col - li * 6 - 2) * px
		b.box(xf.translated_local(Vector3(lx, 1.6 + (6 - row) * px, 0)), Vector3(px * 0.96, px * 0.96, 1.1), white))
	# Checkered flag on a pole at the end of the line.
	var fp := Vector3(c.x + (width * 0.5 + 5.0) * px, 0, c.z + 4.0)
	fp.y = gh(fp.x, fp.z)
	b.cylinder(Transform3D(Basis(), fp), 0.45, 0.3, -1.0, 34.0, 6, Color(0.85, 0.85, 0.85, 0.4))
	life.add_flag(fp + Vector3(0, 33.5, 0), 13.0, 8.5, Color.WHITE,
		func(u: float, v: float) -> Color: return Color(0.97, 0.97, 0.97) if (int(u * 8.0) + int(v * 5.0)) % 2 == 0 else Color(0.05, 0.05, 0.06), 8, 5)
	life.add_static("Egg_SpeedSeat", b, 9000.0)


# -------------------------------------------------------- throne cay ---

func _throne() -> void:
	var s: Dictionary = sites["throne_cay"]
	var c: Vector3 = s["pos"]
	var d: Vector2 = s["dir"]
	var b := LifeMeshBuilder.new()
	var to_island := -d
	var xf := Transform3D(Basis(Vector3.UP, yaw_to(to_island)).scaled(Vector3.ONE * 1.4), c - Vector3(0, 0.5, 0))
	LifeModels.racing_seat(b, xf)
	var side := Vector2(-d.y, d.x)
	var flag_p := ground(v2(c) + side * 16.0 + to_island * 6.0)
	b.cylinder(Transform3D(Basis(), flag_p), 0.12, 0.1, -0.3, 9.0, 5, Color(0.85, 0.85, 0.85, 0.4))
	life.add_flag(flag_p + Vector3(0, 8.8, 0), 4.0, 2.6, Color.WHITE,
		func(u: float, v: float) -> Color: return Color(0.97, 0.97, 0.97) if (int(u * 6.0) + int(v * 4.0)) % 2 == 0 else Color(0.05, 0.05, 0.06), 6, 4)
	for k in 3:
		var pp := v2(c) + to_island * 11.0 + side * (k - 1) * 2.5
		life.add_person(ground(pp), yaw_to(to_island), 0, 1.0 if k != 1 else 0.6)
	for k in 2:
		var pp := dry(v2(c) - side * (25.0 + k * 14.0) + d * 5.0, v2(c), 1.2)
		LifeModels.palm(b, Transform3D(Basis(Vector3.UP, rng.randf() * TAU), ground(pp) - Vector3(0, 0.3, 0)), 9.0 + k)
	life.add_static("Egg_Throne", b, 5000.0)
	# A gull couple perching... well, circling the headrest.
	life.add_flock(c + Vector3(0, 10, 0), 5, 15.0, 35.0, 6.0, 18.0)


# --------------------------------------------------------- castaway ---

func _castaway() -> void:
	var s: Dictionary = sites["castaway_cay"]
	var c: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	var px := 1.8
	var pz := 2.6
	var text := "HELLO PILOT"
	# Readable for a pilot coming from the main island (text "down" points towards it).
	var to_isl: Vector2 = s["dir"]
	var right := Vector2(to_isl.y, -to_isl.x)
	var width := LifeMeshBuilder.pixel_text(text, func(_c: int, _r: int) -> void: pass)
	var dark := Color(0.38, 0.28, 0.18, 1.0)
	# Write it on open sand (the vegetation grows in the middle of the cay): try offsets
	# along both axes, keep the one with the most sand under the letters.
	var tc := v2(c)
	var best := -1.0
	for oa: float in [-45.0, -30.0, -15.0, 0.0, 15.0, 30.0, 45.0]:
		for ob: float in [-20.0, 0.0, 20.0]:
			var cand := v2(c) + to_isl * oa + right * ob
			var sc := 0.0
			for i in 9:
				for j in 2:
					var q := cand + right * ((i - 4) * width * px / 8.0) + to_isl * ((j - 0.5) * 6.0 * pz * 0.5)
					var h := gh(q.x, q.y)
					if h < 0.35:
						sc -= 3.0
					elif Island.surface_at(q.x, q.y) == Island.Surface.SAND:
						sc += 1.0
			sc -= absf(oa) * 0.01
			if sc > best:
				best = sc
				tc = cand
	LifeMeshBuilder.pixel_text(text, func(col: int, row: int) -> void:
		var q := tc + right * ((col - width * 0.5) * px) + to_isl * ((row - 3.0) * pz)
		drape_cell(b, q, right, to_isl, px * 0.88, pz * 0.85, dark.lightened(rng.randf() * 0.1), 0.35))
	# Hut, campfire, palms, the castaway himself (very eager to wave), a tally-mark board.
	var hp := dry(v2(c) + Vector2(-48.0, -16.0), v2(c), 1.5)
	LifeModels.hut(b, Transform3D(Basis(Vector3.UP, 0.4), ground(hp)), 5.0, 4.0, 2.4, true)
	_campfire(b, ground(hp + Vector2(8.0, 6.0)))
	for k in 4:
		var pp := dry(v2(c) + Vector2(-70.0 + k * 35.0, -30.0 + (k % 2) * 50.0), v2(c), 1.5)
		LifeModels.palm(b, Transform3D(Basis(Vector3.UP, rng.randf() * TAU), ground(pp) - Vector3(0, 0.3, 0)), rng.randf_range(8.0, 11.0))
	var me := tc + to_isl * (5.0 * pz)
	life.add_person(ground(me), 0.0, 0, 1.0)
	life.add_static("Egg_Castaway", b, 4500.0)
	life.add_flock(c, 6, 30.0, 70.0, 12.0, 30.0)


# ---------------------------------------------------------- the falls ---

func _falls() -> void:
	var s: Dictionary = sites["falls"]
	var top: Vector3 = s["pos"]
	var d: Vector2 = s["dir"]
	var side := Vector2(-d.y, d.x)
	var b := LifeMeshBuilder.new()
	var pool := v2(top) + d * 18.0
	var pool_y := gh(pool.x, pool.y)
	# Level the pool: the lowest point around it.
	for k in 8:
		var a := TAU * k / 8.0
		pool_y = minf(pool_y, gh(pool.x + cos(a) * 9.0, pool.y + sin(a) * 9.0))
	var water_y := pool_y + 0.6
	var lip_y := maxf(top.y, water_y + 16.0) + 6.0
	var rock := Color(0.52, 0.48, 0.42, 0.95)
	var moss := Color(0.30, 0.48, 0.20, 0.95)
	var basis := Basis(Vector3.UP, yaw_to(d))  # local -Z = downhill
	var wall_c := v2(top) - d * 4.0
	# Cliff: stacked, jittered rock blocks forming a horseshoe around the fall.
	for k in 26:
		var u := rng.randf_range(-1.0, 1.0)
		var bend := u * u * 7.0
		var bx := wall_c + side * u * 15.0 + d * bend
		var by0 := water_y - 2.0
		var hgt := lip_y - by0 + rng.randf_range(-3.0, 3.0) - absf(u) * 6.0
		var sz := Vector3(rng.randf_range(5.0, 8.0), hgt, rng.randf_range(6.0, 9.0))
		b.box(Transform3D(basis * Basis(Vector3.UP, rng.randf_range(-0.3, 0.3)), Vector3(bx.x, by0, bx.y)), sz, rock.darkened(rng.randf() * 0.15))
		b.box(Transform3D(basis, Vector3(bx.x, by0 + hgt, bx.y)), Vector3(sz.x * 1.05, 0.8, sz.z * 1.05), moss)
	# Lush ferns and flowering bushes around the pool.
	for k in 16:
		var a := TAU * k / 16.0 + rng.randf() * 0.3
		var q := pool + Vector2(cos(a), sin(a)) * rng.randf_range(13.0, 22.0)
		var bush := Color(0.22, 0.50, 0.18, 0.9).lightened(rng.randf() * 0.15)
		if k % 4 == 0:
			bush = [Color(0.95, 0.35, 0.55, 0.8), Color(0.98, 0.75, 0.2, 0.8)][k % 8 / 4]
		var r := rng.randf_range(1.6, 3.2)
		b.ellipsoid(Transform3D(Basis(), Vector3(q.x, gh(q.x, q.y) + r * 0.4, q.y)), Vector3(r, r * 0.75, r), 6, 3, bush)
	# Pool: water disc + rim stones.
	b.mark = Vector2(4, 0)
	b.disc(Transform3D(Basis(), Vector3(pool.x, water_y, pool.y)), 10.5, 16, Color(0.20, 0.62, 0.66, 0.1))
	b.mark = Vector2.ZERO
	for k in 14:
		var a := TAU * k / 14.0
		var q := pool + Vector2(cos(a), sin(a)) * 11.0
		b.box(Transform3D(Basis(Vector3.UP, a), Vector3(q.x, water_y - 1.5, q.y)), Vector3(3.0, 2.2, 2.0), rock.lightened(0.1))
	# Feeding stream above the lip and the outflow below the pool (draped on the terrain).
	life.add_static("Egg_Falls", b, 5000.0)
	# Falling water sheet (from the lip down into the pool).
	var rows: Array = []
	var lip := v2(top) + d * 1.5
	var n := 8
	for j in n + 1:
		var t := float(j) / n
		var hor := lip + d * (t * t * 3.5)
		var y := lerpf(lip_y + 0.2, water_y, t)
		var w := lerpf(5.0, 7.0, t)
		var row := PackedVector3Array()
		for i in 3:
			var o := side * (float(i) - 1.0) * w * 0.5
			row.append(Vector3(hor.x + o.x, y, hor.y + o.y))
		rows.append(row)
	var fall := MeshInstance3D.new()
	fall.name = "Egg_Falls_Water"
	fall.mesh = life.grid_mesh(rows)
	var fm: ShaderMaterial = life.fx_material(4, Color(1, 1, 1, 1), 0.95)
	fm.set_shader_parameter("speed", 1.0)
	fall.material_override = fm
	fall.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	fall.visibility_range_end = 4000.0
	life.add_child(fall)
	# Rainbow arc in the spray, facing down the valley.
	var rrows: Array = []
	var rc := pool + d * 4.0
	var radius := 17.0
	for j in 25:
		var a := PI * float(j) / 24.0
		var row := PackedVector3Array()
		for i in 2:
			var r := radius - float(i) * 3.2
			var o := side * cos(a) * r
			row.append(Vector3(rc.x + o.x, water_y + sin(a) * r, rc.y + o.y))
		rrows.append(row)
	var rb := MeshInstance3D.new()
	rb.name = "Egg_Falls_Rainbow"
	rb.mesh = life.grid_mesh(_transpose(rrows))
	rb.material_override = life.fx_material(2, Color(1, 1, 1, 1), 0.6)
	rb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	rb.visibility_range_end = 4000.0
	life.add_child(rb)
	life.add_smoke(Vector3(pool.x, water_y, pool.y) + Vector3(d.x, 0, d.y) * -2.0, 6, 10.0, 7.0, 0.18)
	life.add_flock(Vector3(pool.x, water_y, pool.y), 5, 20.0, 50.0, 20.0, 45.0, 0, 1.3)


## Rows of an arc ribbon (along, across) -> (across, along) for UV.x across the band.
static func _transpose(rows: Array) -> Array:
	var out: Array = []
	var nu: int = (rows[0] as PackedVector3Array).size()
	for i in nu:
		var r := PackedVector3Array()
		for row: PackedVector3Array in rows:
			r.append(row[i])
		out.append(r)
	return out


## Water ribbon following the terrain downhill (or a straight approach when `fixed_y`).
func _stream(b: LifeMeshBuilder, start: Vector2, dir: Vector2, length: float, y0: float, approach: bool) -> void:
	var water := Color(0.25, 0.60, 0.68, 0.1)
	b.mark = Vector2(4, 0)
	var p := start
	var prev_l := Vector3.ZERO
	var prev_r := Vector3.ZERO
	var steps := int(length / 5.0)
	var dd := dir
	for k in steps + 1:
		if not approach and k > 0:
			# Follow the steepest descent, smoothly.
			var gx := gh(p.x + 6.0, p.y) - gh(p.x - 6.0, p.y)
			var gz := gh(p.x, p.y + 6.0) - gh(p.x, p.y - 6.0)
			var down := -Vector2(gx, gz)
			if down.length() > 0.01:
				dd = (dd * 0.7 + down.normalized() * 0.3).normalized()
		var sd := Vector2(-dd.y, dd.x)
		var w := 2.2 if approach else 2.6
		var y := gh(p.x, p.y) + 0.35
		if approach:
			y = maxf(y, y0)
		var l := Vector3(p.x + sd.x * w, maxf(y, gh(p.x + sd.x * w, p.y + sd.y * w) + 0.3), p.y + sd.y * w)
		var r := Vector3(p.x - sd.x * w, maxf(y, gh(p.x - sd.x * w, p.y - sd.y * w) + 0.3), p.y - sd.y * w)
		if k > 0:
			b.tri2(prev_l, prev_r, r, water)
			b.tri2(prev_l, r, l, water)
		prev_l = l
		prev_r = r
		p += dd * 5.0
	b.mark = Vector2.ZERO


# ---------------------------------------------------------- lighthouse ---

func _lighthouse() -> void:
	var s: Dictionary = sites["lighthouse"]
	var p: Vector3 = s["pos"]
	var d: Vector2 = s["dir"]
	var b := LifeMeshBuilder.new()
	var h := 22.0
	var lo := p.y
	for k in 8:
		var a := TAU * k / 8.0
		lo = minf(lo, gh(p.x + cos(a) * 5.0, p.z + sin(a) * 5.0))
	var xf := Transform3D(Basis(Vector3.UP, yaw_to(-d)), Vector3(p.x, lo, p.z))
	LifeModels.lighthouse(b, xf, h)
	var fp := xf * Vector3(8.0, 0.0, 9.0)
	b.cylinder(Transform3D(Basis(), Vector3(fp.x, gh(fp.x, fp.z) - 0.3, fp.z)), 0.1, 0.08, 0.0, 9.0, 5, Color(0.9, 0.9, 0.9, 0.5))
	life.add_flag(Vector3(fp.x, gh(fp.x, fp.z) + 8.7, fp.z), 3.2, 2.0, Color.WHITE,
		func(u: float, v: float) -> Color: return Color(0.1, 0.3, 0.75) if v < 0.33 else (Color(0.97, 0.97, 0.97) if v < 0.66 else Color(0.85, 0.12, 0.12)))
	life.add_person(Vector3(fp.x - 3.0, gh(fp.x - 3.0, fp.z), fp.z), yaw_to(d), 0, 0.0)
	life.add_static("Egg_Lighthouse", b, 7000.0)
	# Rotating double beam (dusk / night).
	var beam := Node3D.new()
	beam.name = "LighthouseBeam"
	beam.position = Vector3(p.x, lo + h + 2.6, p.z)
	life.add_child(beam)
	life._beam_mat = life.fx_material(1, Color(1.0, 0.92, 0.7, 1.0), 0.0)
	for k in 2:
		var mi := MeshInstance3D.new()
		mi.mesh = life.beam_mesh(160.0, 0.9, 14.0, 12)
		mi.material_override = life._beam_mat
		mi.rotation = Vector3(-0.04, PI * k, 0)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		beam.add_child(mi)
	life._beam_node = beam
	beam.visible = false
	life.add_flock(p + Vector3(0, 10, 0), 10, 25.0, 90.0, 15.0, 50.0)


# ------------------------------------------------------------- electra ---

func _electra() -> void:
	var s: Dictionary = sites["crash"]
	var p: Vector3 = s["pos"]
	var d: Vector2 = s["dir"]
	var b := LifeMeshBuilder.new()
	var xf := Transform3D(Basis(Vector3.UP, yaw_to(-d) + 0.35), p - Vector3(0, 0.6, 0))
	LifeModels.electra(b, xf)
	var side := Vector2(-d.y, d.x)
	var pp := dry(v2(p) - d * 9.0 + side * 9.0, v2(p) - d * 30.0, 1.5)
	LifeModels.palm(b, Transform3D(Basis(Vector3.UP, 1.0), ground(pp) - Vector3(0, 0.3, 0)), 10.0)
	# An old SOS in stones and a crate of "supplies".
	var sos_c := v2(p) - side * 28.0 - d * 2.0
	var cols := ["S", "O", "S"]
	for i in 3:
		var g: Array = LifeMeshBuilder.GLYPHS[cols[i]]
		for row in 7:
			for col in 5:
				if (g[row] as String)[col] == "#":
					var q := sos_c - side * ((i * 6 + col) * 1.3 - 9.0) + d * ((row - 3) * 1.6)
					b.box(Transform3D(Basis(), Vector3(q.x, maxf(gh(q.x, q.y), 0.2) - 0.25, q.y)), Vector3(1.0, 0.5, 1.0), Color(0.55, 0.53, 0.50, 0.95))
	b.box(Transform3D(Basis(Vector3.UP, 0.3), ground(v2(p) + side * 6.0 - d * 4.0) - Vector3(0, 0.2, 0)), Vector3(1.2, 1.0, 1.0), LifeModels.WOOD)
	life.add_static("Egg_Electra", b, 4500.0)


# -------------------------------------------------------------- kraken ---

func _kraken() -> void:
	var s: Dictionary = sites["kraken"]
	var p: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	# The poor dinghy being pulled under.
	LifeModels.hull(b, Transform3D(Basis(Vector3.UP, 0.8) * Basis(Vector3.RIGHT, 0.45) * Basis(Vector3.BACK, 0.3), Vector3(p.x, -0.6, p.z)),
		5.0, 2.0, 0.9, Color(0.95, 0.55, 0.15, 0.5), Color(0.7, 0.55, 0.35, 0.8))
	b.box(Transform3D(Basis(Vector3.UP, 0.8) * Basis(Vector3.BACK, 1.0), Vector3(p.x + 2.0, 0.4, p.z - 1.0)), Vector3(0.12, 3.0, 0.12), LifeModels.WOOD)  # oar
	life.add_static("Egg_Kraken_Boat", b, 4000.0, false)
	# Foam patch.
	var foam := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(60, 60)
	q.orientation = PlaneMesh.FACE_Y
	foam.mesh = q
	foam.material_override = life.fx_material(3, Color(0.92, 0.97, 1.0, 1.0), 0.45)
	foam.position = p + Vector3(0, 0.08, 0)
	foam.visibility_range_end = 4000.0
	foam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	life.add_child(foam)
	# Tentacles: one MultiMesh, swaying in the shader.
	var tb := LifeMeshBuilder.new()
	LifeModels.tentacle(tb, 1.0)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = tb.to_mesh(life.creature_material(3))
	var n := 7
	mm.instance_count = n
	for k in n:
		var a := TAU * k / n + rng.randf_range(-0.2, 0.2)
		var r := rng.randf_range(11.0, 19.0)
		var hgt := rng.randf_range(20.0, 32.0)
		var pos := p + Vector3(cos(a) * r, 0, sin(a) * r)
		# Local +X (the curl) points towards the boat.
		var basis := Basis(Vector3.UP, PI - a).scaled(Vector3(hgt, hgt, hgt))
		mm.set_instance_transform(k, Transform3D(basis, pos))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "Egg_Kraken"
	mmi.multimesh = mm
	mmi.visibility_range_end = 4500.0
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	life.add_child(mmi)
	life._range_nodes.append([mmi, 4500.0])
	life.add_flock(p, 6, 30.0, 70.0, 15.0, 40.0)


# ----------------------------------------------------------------- ufo ---

func _ufo() -> void:
	var s: Dictionary = sites["ufo"]
	var p: Vector3 = s["pos"]
	var root := Node3D.new()
	root.name = "Egg_UFO"
	life.add_child(root)
	var b := LifeMeshBuilder.new()
	LifeModels.ufo(b)
	var saucer := life.add_model("Saucer", b, 9000.0)
	root.add_child(saucer)
	var beam := MeshInstance3D.new()
	beam.mesh = life.beam_mesh(72.0, 5.0, 16.0, 16)
	life._ufo_beam_mat = life.fx_material(1, Color(0.55, 1.0, 0.75, 1.0), 0.9)
	beam.material_override = life._ufo_beam_mat
	beam.rotation = Vector3(-PI * 0.5, 0, 0)  # -Z -> down
	beam.position = Vector3(0, -1.5, 0)
	beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(beam)
	var cb := LifeMeshBuilder.new()
	LifeModels.cow(cb)
	var cow := life.add_model("Cow", cb, 4000.0)
	root.add_child(cow)
	life._cow = cow
	life._ufo = root
	life._ufo_parts = [saucer]
	life._ufo_base = p + Vector3(35.0, 75.0, 0)  # upwind of the fumarole plume
	root.position = life._ufo_base
	root.visible = false
	# Fumaroles in the crater (day and night).
	# Downwind (west) side of the crater, so the plume drifts away from the UFO.
	for k in 3:
		var q := v2(p) + Vector2(-55.0 - k * 18.0, (k - 1) * 30.0)
		life.add_smoke(ground(q) + Vector3(0, 2, 0), 9, 190.0, 30.0, 0.035)
	life.add_flock(p, 12, 70.0, 260.0, 120.0, 260.0, 1, 2.6)


# ---------------------------------------------------- turtle, duck, bottle ---

func _turtle() -> void:
	var s: Dictionary = sites["turtle"]
	var p: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	LifeModels.turtle(b)
	var t := life.add_model("Egg_Turtle", b, 4000.0, life.creature_material(0))
	life.add_child(t)
	life._circlers.append([t, Vector3(p.x, -0.95, p.z), 55.0, 0.035, 0.0, 0.12, 0.0, 1.3])


func _duck_and_bottle() -> void:
	var s: Dictionary = sites["duck"]
	var p: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	LifeModels.duck(b)
	var duck := life.add_model("Egg_Duck", b, 5000.0)
	life.add_child(duck)
	life._circlers.append([duck, Vector3(p.x, -1.0, p.z), 25.0, -0.025, 1.0, 0.25, 0.04, 2.0])
	var sb: Dictionary = sites["bottle"]
	var bp: Vector3 = sb["pos"]
	var bb := LifeMeshBuilder.new()
	LifeModels.bottle(bb)
	var bottle := life.add_model("Egg_Bottle", bb, 2500.0)
	bottle.scale = Vector3.ONE * 1.3
	life.add_child(bottle)
	life._bobbers.append([bottle, Transform3D(Basis(Vector3.UP, 0.6).scaled(Vector3.ONE * 1.3), Vector3(bp.x, 0.0, bp.z)), 0.15, 0.0])


# -------------------------------------------------------- beach life ---

func _beach_bar() -> void:
	var s: Dictionary = sites["beach"]
	var p: Vector3 = s["pos"]
	var d: Vector2 = s["dir"]
	var side := Vector2(-d.y, d.x)
	var b := LifeMeshBuilder.new()
	var bar_p := v2(p) - d * 6.0
	var bar_y := gh(bar_p.x, bar_p.y)
	var xf := Transform3D(Basis(Vector3.UP, yaw_to(d)), Vector3(bar_p.x, bar_y, bar_p.y))
	LifeModels.hut(b, xf, 9.0, 6.0, 3.0, false)
	# Counter facing the sea (local -Z), stools, bottle shelf, sign.
	b.box(xf.translated_local(Vector3(0, -0.3, -2.0)), Vector3(7.0, 1.4, 0.8), Color(0.55, 0.36, 0.22, 0.9))
	b.box(xf.translated_local(Vector3(0, 1.1, -2.0)), Vector3(7.4, 0.12, 1.1), Color(0.75, 0.55, 0.35, 0.6))
	b.box(xf.translated_local(Vector3(0, 0.6, 2.2)), Vector3(6.0, 1.6, 0.4), LifeModels.DARK_WOOD)
	var bcols := [Color(0.2, 0.6, 0.3, 0.1), Color(0.7, 0.4, 0.15, 0.1), Color(0.3, 0.5, 0.8, 0.1), Color(0.9, 0.85, 0.7, 0.1)]
	for k in 12:
		b.box(xf.translated_local(Vector3(-2.7 + k * 0.5, 2.2, 2.1)), Vector3(0.18, 0.5, 0.18), bcols[k % 4])
	b.mark = Vector2(1, 0)
	b.box(xf.translated_local(Vector3(0, 3.0, -3.3)), Vector3(4.0, 0.9, 0.12), Color(0.2, 0.85, 0.8, 0.5))  # neon sign
	b.mark = Vector2.ZERO
	for k in 5:
		var sx := -2.8 + k * 1.4
		b.cylinder(xf.translated_local(Vector3(sx, -0.2, -3.0)), 0.06, 0.06, 0.0, 0.75, 4, LifeModels.BLACK, false)
		b.cylinder(xf.translated_local(Vector3(sx, 0.55, -3.0)), 0.25, 0.25, 0.0, 0.1, 6, Color(0.85, 0.2, 0.2, 0.6))
		if k != 2:
			life.add_person(xf * Vector3(sx, 0.0, -3.0), yaw_to(-d), 3, 0.0)
	life.add_person(xf * Vector3(0.5, 0.0, 0.6), yaw_to(d), 0, 0.0)  # bartender
	# String lights from the bar to two poles towards the beach.
	var corner_l := xf * Vector3(-4.2, 3.0, -2.8)
	var corner_r := xf * Vector3(4.2, 3.0, -2.8)
	for k in 2:
		var pole := v2(p) + d * 10.0 + side * (k * 2 - 1) * 12.0
		var py := maxf(gh(pole.x, pole.y), 0.2)
		b.cylinder(Transform3D(Basis(), Vector3(pole.x, py - 0.3, pole.y)), 0.1, 0.08, 0.0, 4.0, 5, LifeModels.WOOD, false)
		LifeModels.light_string(b, corner_l if k == 0 else corner_r, Vector3(pole.x, py + 3.6, pole.y), 9)
	var mid_a := v2(p) + d * 10.0 - side * 12.0
	var mid_b := v2(p) + d * 10.0 + side * 12.0
	LifeModels.light_string(b, Vector3(mid_a.x, maxf(gh(mid_a.x, mid_a.y), 0.2) + 3.6, mid_a.y),
		Vector3(mid_b.x, maxf(gh(mid_b.x, mid_b.y), 0.2) + 3.6, mid_b.y), 14)
	# BBQ grill with smoke.
	var bbq := v2(p) - d * 4.0 + side * 9.0
	var by := gh(bbq.x, bbq.y)
	b.box(Transform3D(Basis(), Vector3(bbq.x, by, bbq.y)), Vector3(1.6, 0.9, 0.8), LifeModels.BLACK)
	b.mark = Vector2(2, 0)
	b.box(Transform3D(Basis(), Vector3(bbq.x, by + 0.9, bbq.y)), Vector3(1.4, 0.05, 0.6), Color(1.0, 0.4, 0.1, 1.0))
	b.mark = Vector2.ZERO
	life.add_smoke(Vector3(bbq.x, by + 1.0, bbq.y), 6, 12.0, 2.0, 0.2)
	life.add_person(Vector3(bbq.x - side.x * 1.4, by, bbq.y - side.y * 1.4), yaw_to(side), 0, 0.0)
	# Flag by the bar.
	var fp := v2(p) - d * 2.0 - side * 9.0
	var fy := gh(fp.x, fp.y)
	b.cylinder(Transform3D(Basis(), Vector3(fp.x, fy - 0.3, fp.y)), 0.08, 0.06, 0.0, 7.5, 5, Color(0.9, 0.9, 0.9, 0.5), false)
	life.add_flag(Vector3(fp.x, fy + 7.2, fp.y), 2.6, 1.7, Color.WHITE,
		func(u: float, v: float) -> Color: return Color(0.98, 0.85, 0.15) if absf(v - 0.5) < 0.18 else Color(0.1, 0.55, 0.85))
	_beach_strip(b, p, d, 70.0, 26, 10)
	life.add_static("BeachBar", b, 3500.0)
	life.add_flock(p + Vector3(d.x, 0, d.y) * 40.0, 12, 30.0, 110.0, 10.0, 45.0)


## Umbrellas, towels, loungers, sunbathers, strollers, swimmers and a volleyball game
## along `half` m of beach either side of `p` (dir d = seaward).
func _beach_strip(b: LifeMeshBuilder, p: Vector3, d: Vector2, half: float, n_people: int, n_swim: int) -> void:
	var side := Vector2(-d.y, d.x)
	var cols := [Color(0.95, 0.25, 0.2, 0.9), Color(0.2, 0.6, 0.95, 0.9), Color(0.98, 0.85, 0.2, 0.9),
		Color(0.3, 0.8, 0.5, 0.9), Color(0.95, 0.5, 0.75, 0.9), Color(0.98, 0.6, 0.15, 0.9)]
	var placed := 0
	var tries := 0
	while placed < n_people and tries < n_people * 4:
		tries += 1
		var along := rng.randf_range(-half, half)
		var out := rng.randf_range(-6.0, 14.0)
		var q := v2(p) + side * along + d * out
		var h := gh(q.x, q.y)
		if h < 0.35 or h > 3.5:
			continue
		var kind := rng.randf()
		var yaw := yaw_to(d) + rng.randf_range(-0.6, 0.6)
		var pos := Vector3(q.x, h, q.y)
		if kind < 0.45:
			# Sunbather on a towel under an umbrella.
			var c: Color = cols[rng.randi() % cols.size()]
			var txf := Transform3D(Basis(Vector3.UP, yaw), pos + Vector3(0, -0.02, 0))
			LifeModels.towel(b, txf.translated_local(Vector3(0, 0, -0.85)), c)
			life.add_person(pos, yaw, 1, 0.0)
			if rng.randf() < 0.6:
				var u := q + side * 1.3
				LifeModels.umbrella(b, Vector3(u.x, gh(u.x, u.y), u.y), cols[rng.randi() % cols.size()], Color(0.98, 0.98, 0.96, 0.9), rng.randf_range(-0.12, 0.12))
		elif kind < 0.6:
			LifeModels.lounger(b, Transform3D(Basis(Vector3.UP, yaw), pos))
			LifeModels.umbrella(b, pos + Vector3(side.x * 1.2, 0, side.y * 1.2), cols[rng.randi() % cols.size()], Color(0.98, 0.98, 0.96, 0.9), 0.0)
		else:
			life.add_person(pos, rng.randf() * TAU, 0, 0.0)
		placed += 1
	# Volleyball: net + four players.
	var vb := v2(p) + side * (half * 0.6) + d * 2.0
	if gh(vb.x, vb.y) > 0.4:
		var vy := gh(vb.x, vb.y)
		for s: float in [-1.0, 1.0]:
			var np := vb + side * 4.5 * s
			b.cylinder(Transform3D(Basis(), Vector3(np.x, vy - 0.3, np.y)), 0.06, 0.06, 0.0, 2.8, 4, Color(0.9, 0.9, 0.9, 0.5), false)
		b.box(Transform3D(Basis(Vector3.UP, yaw_to(side)), Vector3(vb.x, vy + 1.6, vb.y)), Vector3(0.04, 0.9, 9.0), Color(0.95, 0.95, 0.95, 0.9))
		for k in 4:
			var o := (d * (3.5 if k < 2 else -3.5)) + side * (2.0 if k % 2 == 0 else -2.0)
			var pp := vb + o
			life.add_person(Vector3(pp.x, gh(pp.x, pp.y), pp.y), yaw_to(-o.project(d)), 0, 0.25)
	# Swimmers.
	for k in n_swim:
		var q := v2(p) + side * rng.randf_range(-half, half)
		q = wet(q, d, rng.randf_range(0.9, 1.4))
		life.add_person(Vector3(q.x, 0.0, q.y), rng.randf() * TAU, 2, 0.0)
	# A floating inflatable ring or two.
	for k in 2:
		var q := wet(v2(p) + side * rng.randf_range(-half, half), d, 1.0)
		var rc: Color = cols[k * 2]
		for j in 8:
			var a := TAU * j / 8.0
			b.ellipsoid(Transform3D(Basis(), Vector3(q.x + cos(a) * 0.7, 0.05, q.y + sin(a) * 0.7)), Vector3(0.35, 0.22, 0.35), 5, 3, rc if j % 2 == 0 else Color(0.97, 0.97, 0.97, 0.4))


func _beaches() -> void:
	for key: String in ["beach2", "village_beach"]:
		var s: Dictionary = sites[key]
		var b := LifeMeshBuilder.new()
		_beach_strip(b, s["pos"], s["dir"], 55.0, 14, 6)
		life.add_static("Beach_" + key, b, 2500.0, false)
		life.add_flock(s["pos"] + Vector3(0, 0, 0), 8, 30.0, 90.0, 10.0, 40.0)
	# Gulls around the village harbour.
	life.add_flock(Vector3(1160.0, 0.0, 640.0), 14, 30.0, 140.0, 12.0, 60.0)


# ------------------------------------------------------------- airport ---

func _airport() -> void:
	var ac := AirportLayout.APRON_CENTER
	var e := AirportLayout.RUNWAY_ELEVATION
	var apron_n := ac.z - AirportLayout.APRON_SIZE.y * 0.5
	var b := LifeMeshBuilder.new()
	# Fuel truck at the free stand, hose to the ground.
	var fxf := Transform3D(Basis(Vector3.UP, PI * 0.5), Vector3(ac.x + 40.0, e, ac.z - 22.0))
	LifeModels.fuel_truck(b, fxf)
	b.box(Transform3D(Basis(), Vector3(ac.x + 37.0, e, ac.z - 20.0)), Vector3(4.0, 0.12, 0.12), LifeModels.BLACK)
	# Wheel chocks, cones and a luggage pile at the stands.
	for x: float in [ac.x - 62.0, ac.x - 32.0, ac.x + 58.0]:
		for k in 2:
			b.cone(Transform3D(Basis(), Vector3(x + (k * 2 - 1) * 6.0, e, ac.z - 12.0)), 0.25, 0.0, 0.7, 5, Color(1.0, 0.45, 0.05, 0.5))
	b.box(Transform3D(Basis(Vector3.UP, 0.3), Vector3(ac.x - 26.0, e, ac.z - 25.0)), Vector3(1.6, 0.8, 1.2), Color(0.2, 0.3, 0.6, 0.8))
	life.add_static("AirportLife", b, 2500.0)
	# Ground crew at the parked aircraft and at the fuel truck, passengers on the veranda.
	life.add_person(Vector3(ac.x - 58.0, e, ac.z - 13.0), PI, 0, 0.0)
	life.add_person(Vector3(ac.x - 28.0, e, ac.z - 26.0), 0.6, 0, 0.0)
	life.add_person(Vector3(ac.x + 36.0, e, ac.z - 18.0), -0.4, 0, 0.0)
	life.add_person(Vector3(ac.x + 62.0, e, ac.z - 12.0), 2.6, 0, 0.0)
	for k in 5:
		life.add_person(Vector3(ac.x + 2.0 + k * 3.2, e, apron_n + 2.2 + (k % 2) * 0.8), PI + rng.randf_range(-0.5, 0.5), 0, 0.0)
	# Plane spotters at the fence by the threshold of runway 09 (they always wave).
	var rc := AirportLayout.RUNWAY_CENTER
	var sx := rc.x - AirportLayout.RUNWAY_LENGTH * 0.5 + 90.0
	var sz := rc.z - AirportLayout.RUNWAY_WIDTH * 0.5 - 60.0
	for k in 3:
		life.add_person(Vector3(sx + k * 1.5, gh(sx + k * 1.5, sz), sz), PI, 0, 0.7)
