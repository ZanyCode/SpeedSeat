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
	var prof := OS.get_environment("LIFE_PROFILE") != ""
	for step: Callable in [_shipwreck, _pirates, _letters, _throne, _castaway, _falls, _lighthouse, _electra, _kraken,
			_ufo, _turtle, _duck_and_bottle, _beach_bar, _beaches, _airport]:
		var t0 := Time.get_ticks_usec()
		step.call()
		if prof:
			print("LIFE_PROFILE %s %.1f ms" % [step.get_method(), (Time.get_ticks_usec() - t0) / 1000.0])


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
	var xf := Transform3D(Basis(Vector3.UP, 0.7).scaled(Vector3.ONE * 1.15), Vector3(p.x, -0.4, p.z))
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
	life.add_static("Egg_Shipwreck", b, 4500.0, true)
	# The sunken hull as a dark shape in the turquoise water, readable from a few hundred
	# metres (the water fades the real geometry below the surface).
	for k in 2:
		var smudge := MeshInstance3D.new()
		var q := QuadMesh.new()
		q.size = Vector2(26.0, 50.0) if k == 0 else Vector2(22.0, 38.0)
		q.orientation = PlaneMesh.FACE_Y
		smudge.mesh = q
		smudge.material_override = life.fx_material(3, Color(0.01, 0.22, 0.30, 1.0), 0.6)
		var off := Vector3(0.6, 0, -9.0) if k == 0 else Vector3(-2.0, 0, 13.0)
		smudge.transform = Transform3D(Basis(Vector3.UP, 0.7 + (0.0 if k == 0 else 0.32)), Vector3(p.x, 0.25, p.z) + Basis(Vector3.UP, 0.7) * (off * 1.15))
		smudge.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		smudge.visibility_range_end = 4500.0
		life.add_child(smudge)
		life._range_nodes.append([smudge, 4500.0])
	life.add_flock(Vector3(p.x, 0, p.z), 8, 25.0, 60.0, 12.0, 35.0, 0, 1.7)


# --------------------------------------------------------- pirate cay ---

func _pirates() -> void:
	var s: Dictionary = sites["pirate_cay"]
	var c: Vector3 = s["pos"]
	var d: Vector2 = s["dir"]
	var side := Vector2(-d.y, d.x)
	var b := LifeMeshBuilder.new()
	# Ship at anchor between the cay and the main island (LifeLayout "pirate_ship"),
	# broadside to the main island.
	var ship_site: Dictionary = sites["pirate_ship"]
	var sp := v2(ship_site["pos"])
	var to_main: Vector2 = ship_site["dir"]
	var ship_xf := Transform3D(Basis(Vector3.UP, yaw_to(Vector2(-to_main.y, to_main.x))) * Basis(Vector3.BACK, 0.03), Vector3(sp.x, -0.2, sp.y))
	LifeModels.galleon(b, ship_xf, false)
	LifeModels.galleon_rig(b, ship_xf, Color(0.10, 0.10, 0.11, 0.95), true)
	b.cylinder(ship_xf.translated_local(Vector3(0, 2.0, 2.0)), 0.15, 0.12, 27.0, 31.5, 5, LifeModels.DARK_WOOD, false)
	life.add_flag(ship_xf * Vector3(0, 31.2, 2.0), 5.0, 3.4, Color(0.05, 0.05, 0.06), _jolly_roger)
	# Anchor cable from the bow into the water, a lantern glow at the stern.
	LifeModels.line(b, ship_xf * Vector3(1.5, 3.2, -13.0), ship_xf * Vector3(3.5, -0.3, -24.0), 0.18, Color(0.15, 0.12, 0.1, 0.9))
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
	# A tall column of campfire smoke: the lure, visible from far away.
	life.add_smoke(ground(fire) + Vector3(0, 1.0, 0), 10, 70.0, 9.0, 0.06)
	for k in 3:
		var pp := chest_p + side * (2.5 - k * 2.4) - d * (2.0 + k * 1.2)
		life.add_person(ground(pp), yaw_to(chest_p - pp) + 0.3, 0, 0.0)
	for k in 3:
		var pp := dry(v2(c) + side * (30.0 - k * 28.0) - d * (10.0 + k * 6.0), v2(c), 1.5)
		LifeModels.palm(b, Transform3D(Basis(Vector3.UP, rng.randf() * TAU), ground(pp) - Vector3(0, 0.3, 0)), rng.randf_range(8.0, 11.0))
	life.add_static("Egg_PirateCay", b, 5000.0, true)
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
	# Hollywood-sign style: 22 m white sheet-metal letters on scaffolding, standing on the
	# volcano's south face, leaning back and each turned a little towards the approach.
	var s: Dictionary = sites["letters"]
	var c: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	var px := 3.7
	var text := "SPEEDSEAT"
	var pitch := 6.0
	var width := text.length() * pitch - 2.0
	var white := Color(0.97, 0.97, 0.94, 0.55)
	var steel := Color(0.22, 0.23, 0.25, 0.5)
	var lean := Basis(Vector3.RIGHT, -0.16)
	for li in text.length():
		var lx := c.x + (li * pitch + 2.0 - width * 0.5) * px
		var lo := 1.0e9
		for k in 5:
			for j in 3:
				lo = minf(lo, gh(lx + (k - 2) * px, c.z - 3.0 + j * 3.0))
		var yaw := (li - text.length() * 0.5) * -0.02 + (rng.randf() - 0.5) * 0.08
		var xf := Transform3D(Basis(Vector3.UP, yaw) * lean, Vector3(lx, lo + 1.5, c.z))
		var ch := text[li]
		var strokes: Array = LETTER_STROKES[ch]
		var sw := 1.2
		var tint := white.lightened(rng.randf() * 0.04).darkened(rng.randf() * 0.06)
		for st: Array in strokes:
			for k in st.size():
				var p0: Vector2 = st[k]
				var q0 := xf * Vector3((p0.x - 2.0) * px, p0.y * px + sw * px * 0.5, 0)
				b.box(Transform3D(xf.basis, q0 - xf.basis.y * sw * px * 0.5), Vector3(sw * px, sw * px, 0.45), tint)
				if k + 1 < st.size():
					var p1: Vector2 = st[k + 1]
					var q1 := xf * Vector3((p1.x - 2.0) * px, p1.y * px + sw * px * 0.5, 0)
					var dvec := q1 - q0
					var ang := atan2((p1.y - p0.y), (p1.x - p0.x))
					var sb := xf.basis * Basis(Vector3.BACK, ang)
					b.box(Transform3D(sb, (q0 + q1) * 0.5 - sb.y * sw * px * 0.5), Vector3(dvec.length(), sw * px, 0.45), tint)
		# Scaffolding behind: posts down to the slope, cross braces.
		for sx: float in [-1.4, 0.0, 1.4]:
			var top := xf * Vector3(sx * px, 6.0 * px, 0.8)
			var foot := Vector3(top.x, gh(top.x, top.z + 4.0) - 1.0, top.z + 4.0)
			LifeModels.line(b, foot, top, 0.45, steel)
		for yy: float in [1.0, 3.2, 5.4]:
			LifeModels.line(b, xf * Vector3(-1.6 * px, yy * px, 0.8), xf * Vector3(1.6 * px, yy * px, 0.8), 0.3, steel)
		LifeModels.line(b, xf * Vector3(-1.4 * px, 1.0 * px, 0.8), xf * Vector3(1.4 * px, 5.4 * px, 0.8), 0.25, steel)
	# Checkered flag on a pole at the end of the line.
	var fp := Vector3(c.x + (width * 0.5 + 5.0) * px, 0, c.z + 4.0)
	fp.y = gh(fp.x, fp.z)
	b.cylinder(Transform3D(Basis(), fp), 0.45, 0.3, -1.0, 34.0, 6, Color(0.85, 0.85, 0.85, 0.4))
	life.add_flag(fp + Vector3(0, 33.5, 0), 13.0, 8.5, Color.WHITE,
		func(u: float, v: float) -> Color: return Color(0.97, 0.97, 0.97) if (int(u * 8.0) + int(v * 5.0)) % 2 == 0 else Color(0.05, 0.05, 0.06), 8, 5)
	life.add_static("Egg_SpeedSeat", b, 9000.0, true)


## Block-letter strokes on a 4 x 6 grid (x right, y up), polylines.
const LETTER_STROKES := {
	"S": [[Vector2(4, 6), Vector2(0.6, 6), Vector2(0, 5.4), Vector2(0, 3.6), Vector2(0.6, 3), Vector2(3.4, 3), Vector2(4, 2.4), Vector2(4, 0.6), Vector2(3.4, 0), Vector2(0, 0)]],
	"P": [[Vector2(0, 0), Vector2(0, 6), Vector2(3.4, 6), Vector2(4, 5.4), Vector2(4, 3.6), Vector2(3.4, 3), Vector2(0, 3)]],
	"E": [[Vector2(4, 6), Vector2(0, 6), Vector2(0, 0), Vector2(4, 0)], [Vector2(0, 3), Vector2(3.2, 3)]],
	"D": [[Vector2(0, 0), Vector2(0, 6), Vector2(2.6, 6), Vector2(4, 4.6), Vector2(4, 1.4), Vector2(2.6, 0), Vector2(0, 0)]],
	"A": [[Vector2(0, 0), Vector2(0, 4.4), Vector2(1.6, 6), Vector2(2.4, 6), Vector2(4, 4.4), Vector2(4, 0)], [Vector2(0, 2.6), Vector2(4, 2.6)]],
	"T": [[Vector2(0, 6), Vector2(4, 6)], [Vector2(2, 6), Vector2(2, 0)]],
}


# -------------------------------------------------------- throne cay ---

func _throne() -> void:
	var s: Dictionary = sites["throne_cay"]
	var c: Vector3 = s["pos"]
	var d: Vector2 = s["dir"]
	var b := LifeMeshBuilder.new()
	var to_island := -d
	# Turned 55 degrees off the island so both the bucket profile and the front read.
	var xf := Transform3D(Basis(Vector3.UP, yaw_to(to_island) + 0.95).scaled(Vector3.ONE * 1.25), c - Vector3(0, 0.5, 0))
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
	life.add_static("Egg_Throne", b, 5000.0, true)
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
	# A 45-60 m cascade off a dark basalt amphitheatre into an irregular jungle pool, in a
	# gorge planted with tree ferns and heliconias, with spray mist and a rainbow.
	var s: Dictionary = sites["falls"]
	var top: Vector3 = s["pos"]
	var d: Vector2 = s["dir"]
	var side := Vector2(-d.y, d.x)
	var b := LifeMeshBuilder.new()
	var R := 24.0
	var pool := v2(top) + d * (R - 4.0)
	var pool_y := gh(pool.x, pool.y)
	for k in 12:
		var a := TAU * k / 12.0
		pool_y = minf(pool_y, gh(pool.x + cos(a) * 12.0, pool.y + sin(a) * 12.0))
	var water_y := pool_y + 0.5
	var lip_y := maxf(top.y + 6.0, water_y + 50.0)
	var back := -d
	# Height of the rock massif the fall comes off: the cliff top behind the pool (lower
	# towards the gorge mouth) and the gorge walls downstream, both sloping back into the
	# terrain. Columns, the massif skin and the plants all use it.
	var massif := func(q: Vector2) -> float:
		var rel := q - pool
		var r := rel.length()
		var th := absf(rel.angle_to(back))
		var m := -1.0e9
		if th <= 2.6 and r >= R - 2.0:
			# Falls off towards the sides until it sinks into the hillside (no cut-off end).
			var top_h := lip_y + 1.5 - pow(th / 2.6, 1.4) * 56.0
			m = top_h - maxf(r - R - 8.0, 0.0) * 0.75
		var sd := rel.dot(side)
		var along := rel.dot(d)
		if along > -5.0 and along < 40.0:
			var wall_top := lerpf(lip_y - 26.0, pool_y + 2.0, clampf((along + 5.0) / 40.0, 0.0, 1.0))
			m = maxf(m, wall_top - maxf(absf(sd) - (R * 0.75 + 3.5), 0.0) * 1.1 - (100.0 if absf(sd) < R * 0.75 - 3.0 else 0.0))
		if m < -1.0e8:
			return m
		# Only the rock right at the pool and the gorge stands tall; further out the columns
		# hug the hillside as a low, mossy margin instead of a block standing on the slope.
		var allow := 2.5 + pow(maxf(1.0 - maxf(r - R, 0.0) / 34.0, 0.0), 1.6) * 70.0 * (1.0 - smoothstep(0.9, 2.0, th))
		if along > -5.0 and along < 40.0:
			allow = maxf(allow, 2.5 + pow(maxf(1.0 - maxf(absf(sd) - R * 0.75 + 3.0, 0.0) / 18.0, 0.0), 1.6) * 70.0
				* (1.0 - smoothstep(0.0, 32.0, along)))
		return minf(m, gh(q.x, q.y) + allow)
	var ground_h := func(q: Vector2) -> float: return maxf(gh(q.x, q.y), massif.call(q))
	# Basalt columns: tight rows around the back of the pool, stepping down outward as a
	# columnar plateau until they meet the terrain; the same along both gorge walls. The
	# plateau edge wanders, heights are ragged, some columns are broken off or missing.
	# Their tops (x, top y, z, radius) carry part of the jungle.
	var tops: Array[Vector4] = []
	var notch_u := 0.12
	var cid := 0
	# Lowest ground under a column's footprint (render terrain and the coarse grid can differ
	# by metres on the steep slope): bases go below it, low stumps sit just on it.
	var foot_min := func(q: Vector2, r: float) -> float:
		var m := minf(gh(q.x, q.y), Island.height_at(q.x, q.y))
		for k in 6:
			var c := q + Vector2(cos(k * TAU / 6.0), sin(k * TAU / 6.0)) * r * 1.15
			m = minf(m, minf(gh(c.x, c.y), Island.height_at(c.x, c.y)))
		return m
	var foot_max := func(q: Vector2, r: float) -> float:
		var m := maxf(gh(q.x, q.y), Island.height_at(q.x, q.y))
		for k in 6:
			var c := q + Vector2(cos(k * TAU / 6.0), sin(k * TAU / 6.0)) * r * 1.15
			m = maxf(m, maxf(gh(c.x, c.y), Island.height_at(c.x, c.y)))
		return m
	# Spray: columns near the fall are wet (darker, glossy), read by props kind 9 from the
	# vertex alpha.
	var lip_pt := pool + back * (R - 1.0)
	var spray_at := func(q: Vector2) -> float: return clampf(1.0 - (q.distance_to(lip_pt) - 4.0) / 22.0, 0.0, 1.0)
	for row in 26:
		var nseg := int(52.0 * (R + row * 2.9) / R)
		var made := 0
		for k in nseg:
			var u := (float(k) / (nseg - 1)) * 2.0 - 1.0
			var wander := (4.5 * sin(u * 5.0 + 1.3) + 2.5 * sin(u * 11.0 + 0.4)) * minf(row / 3.0, 1.0)
			var rr := R + row * 2.9 + wander
			var dir := back.rotated(u * 2.6)
			var q := pool + dir * (rr + rng.randf_range(-0.8, 0.8))
			var h_top: float = massif.call(q) + rng.randf_range(-3.0, 1.2)
			if dir.dot(d) > 0.3:
				continue  # open down the gorge: a headwall, not a closed ring
			var notch := absf(u) < notch_u and row < 8
			if notch:
				# Bed of the stream going over the lip, just under its water (see the stream).
				h_top = lip_y - 0.85 + maxf(rr - R + 1.0, 0.0) * 0.08
			else:
				# Ragged skyline: groups of taller and shorter columns, no smooth circular rim.
				h_top += 3.5 * sin(u * 19.0 + row * 1.3) * sin(u * 7.0 + 0.6) - rng.randf_range(0.0, 2.5)
				if row > 0 and rng.randf() < 0.12:
					h_top -= rng.randf_range(2.5, 7.0)  # broken-off column
			var g := gh(q.x, q.y)
			if h_top < g + 1.2 or (row > 2 and not notch and rng.randf() < 0.06):
				continue
			var cr := rng.randf_range(1.2, 2.9)
			var fmin: float = foot_min.call(q, cr)
			if h_top < g + 4.5:
				# The low margin: only a few rocks, sunk into the slope between the plants
				# (none on slopes too steep to seat them).
				if rng.randf() < 0.85 or float(foot_max.call(q, cr)) - fmin > 2.0:
					continue
				h_top = fmin + rng.randf_range(0.4, 1.4)
			var base_y := minf(fmin, water_y) - 3.0 if row < 3 else fmin - 3.0
			LifeModels.basalt_column(b, Transform3D(Basis(Vector3.UP, rng.randf() * TAU), Vector3(q.x, base_y, q.y)),
				cr, h_top - base_y, cid, water_y, spray_at.call(q))
			if not notch:
				tops.append(Vector4(q.x, h_top, q.y, cr))
			cid += 1
			made += 1
		if made == 0 and row > 3:
			break
	for sd: float in [-1.0, 1.0]:
		for row in 12:
			var made := 0
			for k in 15:
				var t := float(k) / 14.0
				var wander := (3.0 * sin(t * 7.0 + sd * 2.0) + 1.5 * sin(t * 17.0)) * minf(row / 2.0, 1.0)
				var q := pool + side * sd * (R * 0.75 + row * 2.8 + wander + rng.randf_range(-0.7, 0.7)) + d * (t * 38.0 - 3.0)
				var g := gh(q.x, q.y)
				var h_top: float = massif.call(q) + rng.randf_range(-3.0, 1.2)
				if row > 0 and rng.randf() < 0.12:
					h_top -= rng.randf_range(2.5, 6.0)
				if h_top < g + 1.2 or (row > 1 and rng.randf() < 0.06):
					continue
				var cr := rng.randf_range(1.5, 2.4)
				var fmin: float = foot_min.call(q, cr)
				if h_top < g + 4.5:
					if rng.randf() < 0.85 or float(foot_max.call(q, cr)) - fmin > 2.0:
						continue
					h_top = fmin + rng.randf_range(0.4, 1.4)
				var base_y := minf(fmin, water_y) - 3.0 if row < 2 else fmin - 3.0
				LifeModels.basalt_column(b, Transform3D(Basis(Vector3.UP, rng.randf() * TAU), Vector3(q.x, base_y, q.y)),
					cr, h_top - base_y, cid, water_y, spray_at.call(q))
				tops.append(Vector4(q.x, h_top, q.y, cr))
				cid += 1
				made += 1
			if made == 0 and row > 1:
				break
	var tp := Time.get_ticks_usec()
	if OS.get_environment("LIFE_PROFILE") != "":
		print("LIFE_PROFILE  falls columns %d" % cid)
	# Pool with an irregular edge, wet boulders around it and in it.
	var wcol := Color(0.08, 0.26, 0.26, 0.1)
	b.mark = Vector2(4, 0)
	var ring: Array[Vector3] = []
	for k in 28:
		var a := TAU * k / 28.0
		var r := 12.5 + 2.5 * sin(a * 3.0 + 1.0) + 1.6 * sin(a * 5.0 + 2.0)
		ring.append(Vector3(pool.x + cos(a) * r, water_y, pool.y + sin(a) * r))
	var pc := Vector3(pool.x, water_y, pool.y)
	for k in 28:
		b.tri(pc, ring[(k + 1) % 28], ring[k], wcol)
	b.mark = Vector2.ZERO
	var stone := Color(0.26, 0.26, 0.25, 0.35)
	for k in 22:
		var a := TAU * k / 22.0 + rng.randf_range(-0.1, 0.1)
		var r := 12.5 + 2.5 * sin(a * 3.0 + 1.0) + 1.6 * sin(a * 5.0 + 2.0) + rng.randf_range(-0.5, 1.5)
		var q := pool + Vector2(cos(a), sin(a)) * r
		var sz := rng.randf_range(1.0, 2.6)
		b.ellipsoid(Transform3D(Basis(Vector3.UP, rng.randf() * 3.0), Vector3(q.x, water_y - sz * 0.25, q.y)),
			Vector3(sz * 1.3, sz * 0.7, sz), 8, 4, stone.lightened(rng.randf() * 0.1))
	for k in 5:
		var q := pool + Vector2(rng.randf_range(-7, 7), rng.randf_range(-7, 7))
		b.ellipsoid(Transform3D(Basis(), Vector3(q.x, water_y - 0.4, q.y)), Vector3(1.6, 0.9, 1.3), 8, 4, stone)
	# Stream on top of the cliff feeding the fall.
	var lipp := pool + back * (R - 1.0)
	b.mark = Vector2(4, 0)
	for k in 4:
		var q0 := lipp + back * (k * 5.0)
		var q1 := lipp + back * ((k + 1) * 5.0)
		var y0 := lip_y - 0.6 + k * 0.4
		var y1 := lip_y - 0.6 + (k + 1) * 0.4
		# Tapers away upstream, so it reads as a stream, not a floating sheet.
		var w := lerpf(4.0, 1.2, k / 4.0)
		var w1 := lerpf(4.0, 1.2, (k + 1) / 4.0)
		b.tri2(Vector3(q0.x + side.x * w, y0, q0.y + side.y * w), Vector3(q0.x - side.x * w, y0, q0.y - side.y * w), Vector3(q1.x - side.x * w1, y1, q1.y - side.y * w1), wcol)
		b.tri2(Vector3(q0.x + side.x * w, y0, q0.y + side.y * w), Vector3(q1.x - side.x * w1, y1, q1.y - side.y * w1), Vector3(q1.x + side.x * w1, y1, q1.y + side.y * w1), wcol)
	b.mark = Vector2.ZERO
	life.add_static("Egg_Falls", b, 6000.0, true)
	if OS.get_environment("LIFE_PROFILE") != "":
		print("LIFE_PROFILE  falls skin+pool %.1f ms" % ((Time.get_ticks_usec() - tp) / 1000.0))
	tp = Time.get_ticks_usec()
	_falls_jungle(pool, water_y, back, side, d, R, massif, tops)
	if OS.get_environment("LIFE_PROFILE") != "":
		print("LIFE_PROFILE  falls plants %.1f ms" % ((Time.get_ticks_usec() - tp) / 1000.0))
	# Falling water: a wide main sheet arcing out, a narrower one behind it for depth and a
	# thin, wider veil in front whose ragged edges break into spray.
	for layer in 3:
		var rows: Array = []
		var lip: Vector2 = lipp + d * float([1.2, 0.4, 1.9][layer])
		var n := 12
		for j in n + 1:
			var t := float(j) / n
			var hor: Vector2 = lip + d * (t * t * 4.5 + t * 1.0 + layer * 0.3 * t)
			var y := lerpf(lip_y, water_y, t)
			var w: float = lerpf(13.0, 21.0, t) * float([1.0, 0.75, 1.15][layer])
			var row := PackedVector3Array()
			for i in 6:
				var o: Vector2 = side * (float(i) / 5.0 - 0.5) * w
				row.append(Vector3(hor.x + o.x, y, hor.y + o.y))
			rows.append(row)
		var fall := MeshInstance3D.new()
		fall.name = "Egg_Falls_Water%d" % layer
		fall.mesh = life.grid_mesh(rows)
		var fm: ShaderMaterial = life.fx_material(4, Color(1, 1, 1, 1), float([0.95, 0.7, 0.45][layer]))
		fm.set_shader_parameter("speed", [1.0, 1.35, 0.8][layer])
		fall.material_override = fm
		fall.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		fall.visibility_range_end = 5000.0
		life.add_child(fall)
		life._range_nodes.append([fall, 5000.0])
	# White water where the fall lands: a churning foam patch and a wider, fainter ring.
	var land0 := lipp + d * 7.0
	for k in 2:
		var churn := MeshInstance3D.new()
		var cq := QuadMesh.new()
		cq.size = Vector2.ONE * (22.0 if k == 0 else 34.0)
		cq.orientation = PlaneMesh.FACE_Y
		churn.mesh = cq
		churn.name = "Egg_Falls_Churn%d" % k
		churn.material_override = life.fx_material(5, Color(1, 1, 1, 1), 1.0 if k == 0 else 0.45)
		churn.position = Vector3(land0.x, water_y + 0.06 + k * 0.03, land0.y) + Vector3(d.x, 0, d.y) * (k * 3.0)
		churn.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		churn.visibility_range_end = 3000.0
		life.add_child(churn)
		life._range_nodes.append([churn, 3000.0])
	# Rainbow arc in the spray, across the gorge.
	var rrows: Array = []
	var rc := pool + d * 6.0
	var radius := 22.0
	for j in 25:
		var a := PI * float(j) / 24.0
		var row := PackedVector3Array()
		for i in 2:
			var r := radius - float(i) * 2.6
			var o := side * cos(a) * r
			row.append(Vector3(rc.x + o.x, water_y + sin(a) * r * 1.1, rc.y + o.y))
		rrows.append(row)
	var rb := MeshInstance3D.new()
	rb.name = "Egg_Falls_Rainbow"
	rb.mesh = life.grid_mesh(_transpose(rrows))
	rb.material_override = life.fx_material(2, Color(1, 1, 1, 1), 0.42)
	rb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	rb.visibility_range_end = 4000.0
	life.add_child(rb)
	life._range_nodes.append([rb, 4000.0])
	# Spray mist rising where the water lands, plus a finer veil along the fall.
	var land := lipp + d * 6.5
	life.add_smoke(Vector3(land.x, water_y + 0.5, land.y), 14, 26.0, 11.0, 0.16)
	life.add_smoke(Vector3(land.x, water_y + 18.0, land.y) + Vector3(d.x, 0, d.y) * -2.0, 6, 22.0, 7.0, 0.1)
	life.add_flock(Vector3(pool.x, water_y, pool.y), 5, 20.0, 50.0, 25.0, 55.0, 0, 1.3)


## Static instanced props (one draw call for all `xforms`), registered for quality scaling.
func _add_multimesh(node_name: String, b: LifeMeshBuilder, xforms: Array, range_end: float) -> void:
	if xforms.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = b.to_mesh(life.props_mat)
	mm.instance_count = xforms.size()
	for i in xforms.size():
		mm.set_instance_transform(i, xforms[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.name = node_name
	mmi.multimesh = mm
	mmi.visibility_range_end = range_end
	life.add_child(mmi)
	life._range_nodes.append([mmi, range_end])
	life.stats["tris"] = int(life.stats.get("tris", 0)) + b.triangle_count() * xforms.size()


## Baked CC0 plants of the Vegetation module (assets/vegetation) for the falls jungle:
## [target height min, max (m), casts shadow, wind strength, visibility range].
const FALLS_PLANTS := {
	"island_tree_01": [11.0, 17.0, false, 1.0, 900.0],
	"pachira": [6.0, 10.0, false, 1.0, 900.0],
	"palm_a": [10.0, 14.0, false, 1.6, 900.0],
	"palm_c": [7.0, 10.0, false, 1.6, 900.0],
	"tree_fern": [3.5, 7.5, false, 1.0, 800.0],
	"banana": [3.0, 5.5, false, 1.0, 600.0],
	"shrub_02": [1.4, 3.0, false, 1.0, 400.0],
	"fern_02": [0.9, 1.9, false, 1.0, 280.0],
	"calathea": [0.6, 1.3, false, 1.0, 240.0],
	"grass_tall": [0.7, 1.6, false, 1.0, 300.0],
	"boulder_dark": [1.0, 2.8, false, 0.0, 700.0],
}
## Most instances of each falls plant (HIGH); LOW / MEDIUM show a random subset. Cheap
## plants (grass cards, tree ferns) carry the density, the costly ones are few. No plant
## casts shadows (the basalt does): shadow passes tripled the jungle's primitive count.
const FALLS_CAPS := {
	"island_tree_01": 70, "pachira": 40, "palm_a": 14, "palm_c": 26, "tree_fern": 340, "banana": 90,
	"shrub_02": 80, "fern_02": 50, "calathea": 35, "grass_tall": 650, "boulder_dark": 18,
}
## Far stand-ins (one cheap canopy blob each, beyond the plants' own range): canopy
## height fraction, radius fraction of the plant height, colour.
const FALLS_FAR := {
	"island_tree_01": [0.62, 0.42, Color(0.17, 0.30, 0.10, 0.9)],
	"pachira": [0.62, 0.4, Color(0.19, 0.32, 0.11, 0.9)],
	"palm_a": [0.93, 0.28, Color(0.24, 0.36, 0.12, 0.9)],
	"palm_c": [0.93, 0.3, Color(0.24, 0.36, 0.12, 0.9)],
	"tree_fern": [0.85, 0.36, Color(0.16, 0.30, 0.09, 0.9)],
	"banana": [0.6, 0.4, Color(0.25, 0.38, 0.12, 0.9)],
}
## Falls plants that may be missing from PlantDB (newer Vegetation assets): used when
## present, silently left out otherwise. Every other FALLS_PLANTS key is required
## (test_life checks them against the committed PlantDB).
const FALLS_OPTIONAL := ["grass_tall"]
## The Vegetation atlas has shipped as .webp and as .png: take whichever exists.
const VEG_ATLAS_PATHS := ["res://assets/vegetation/textures/veg_albedo.webp", "res://assets/vegetation/textures/veg_albedo.png"]


## Falls plants that can be built: in PlantDB.PLANTS and with a baked mesh on disk.
static func falls_plants_available() -> Array[String]:
	var out: Array[String] = []
	for k: String in FALLS_PLANTS:
		if PlantDB.PLANTS.has(k) and ResourceLoader.exists("res://assets/vegetation/meshes/%s.res" % k):
			out.append(k)
	return out


## Path of the Vegetation albedo atlas, or "" when none is there.
static func veg_atlas_path() -> String:
	for p: String in VEG_ATLAS_PATHS:
		if ResourceLoader.exists(p):
			return p
	return ""


## Dense jungle around Hidden Falls from the Vegetation module's baked plants: tree ferns,
## bananas and shrubs spilling over the cliff rim, ferns, calatheas, grass and wet boulders
## hugging the pool, palms and a few big trees on the gorge floor, grass and ferns on the
## column ledges.
func _falls_jungle(pool: Vector2, water_y: float, back: Vector2, side: Vector2, d: Vector2, R: float,
		massif: Callable, tops: Array[Vector4]) -> void:
	# Only plants the Vegetation assets actually provide; a missing required one is reported
	# once and left out instead of failing on every placement.
	var atlas := veg_atlas_path()
	if atlas == "":
		push_warning("Life: Vegetation atlas not found, Hidden Falls jungle left out")
		return
	var lists := {}
	for k: String in falls_plants_available():
		lists[k] = []
	var missing: Array[String] = []
	for k: String in FALLS_PLANTS:
		if not lists.has(k) and not (k in FALLS_OPTIONAL):
			missing.append(k)
	if not missing.is_empty():
		push_warning("Life: falls plants missing from PlantDB / meshes, left out: %s" % ", ".join(missing))
	var pool_r := func(a: float) -> float: return 12.5 + 2.5 * sin(a * 3.0 + 1.0) + 1.6 * sin(a * 5.0 + 2.0)
	var add := func(plant: String, x: float, y: float, z: float, lean: float) -> void:
		if not lists.has(plant):
			return
		var arr: Array = lists[plant]
		if arr.size() >= int(FALLS_CAPS[plant]):
			return
		var spec: Array = FALLS_PLANTS[plant]
		var s := rng.randf_range(spec[0], spec[1]) / float(PlantDB.PLANTS[plant]["height"])
		var tilt := Vector3(rng.randf_range(-1, 1), 0, rng.randf_range(-1, 1)).normalized()
		var basis := Basis(tilt, lean) * Basis(Vector3.UP, rng.randf() * TAU)
		var sxz := s * rng.randf_range(0.88, 1.12)
		basis = basis.scaled(Vector3(sxz, s * rng.randf_range(0.9, 1.1), sxz * rng.randf_range(0.9, 1.1)))
		arr.append(Transform3D(basis, Vector3(x, y, z)))
	# Free ground (not under the column plateau, not in the pool).
	var free_ground := func(q: Vector2) -> float:
		var rel := q - pool
		if rel.length() < float(pool_r.call(rel.angle())) + 0.4:
			return NAN
		var g := gh(q.x, q.y)
		if float(massif.call(q)) > g + 4.5 and rel.normalized().dot(d) <= 0.3:
			return NAN  # under the tall columns (the low margin is mostly jungle now)
		return maxf(g, water_y + 0.05)
	var rim_tops: Array[Vector4] = []
	var ledge_tops: Array[Vector4] = []
	for t: Vector4 in tops:
		var rel := Vector2(t.x, t.z) - pool
		var rim := rel.length() < R + 9.0 or (absf(rel.dot(side)) < R * 0.75 + 7.0 and rel.dot(d) > -4.0)
		(rim_tops if rim else ledge_tops).append(t)
	rim_tops.shuffle()
	ledge_tops.shuffle()
	var on_top := func(t: Vector4) -> Vector3:
		var o := Vector2(rng.randf_range(-0.35, 0.35), rng.randf_range(-0.35, 0.35)) * t.w
		return Vector3(t.x + o.x, t.y + 0.05, t.z + o.y)
	# 1) The cliff rim: jungle spilling over the edge, leaning out over the drop.
	for t: Vector4 in rim_tops:
		var q: Vector3 = on_top.call(t)
		var roll := rng.randf()
		if roll < 0.34:
			add.call("tree_fern", q.x, q.y - 0.2, q.z, rng.randf_range(0.1, 0.4))
		elif roll < 0.48:
			add.call("banana", q.x, q.y - 0.2, q.z, rng.randf_range(0.05, 0.25))
		elif roll < 0.62:
			add.call("shrub_02", q.x, q.y - 0.2, q.z, 0.15)
		elif roll < 0.68:
			add.call("pachira", q.x, q.y - 0.3, q.z, 0.12)
		elif roll < 0.95:
			add.call("grass_tall", q.x, q.y, q.z, 0.3)
		if rng.randf() < 0.6:
			var q2: Vector3 = on_top.call(t)
			add.call("grass_tall", q2.x, q2.y, q2.z, 0.35)
	# 2) The pool edge: low plants and wet boulders right at the water.
	for i in 700:
		var a := rng.randf() * TAU
		var r: float = pool_r.call(a) + rng.randf_range(0.2, 7.0)
		var q := pool + Vector2(cos(a), sin(a)) * r
		var y: float = free_ground.call(q)
		if is_nan(y):
			continue
		var roll := rng.randf()
		if roll < 0.2:
			add.call("fern_02", q.x, y - 0.05, q.y, 0.15)
		elif roll < 0.34:
			add.call("calathea", q.x, y - 0.05, q.y, 0.1)
		elif roll < 0.66:
			add.call("grass_tall", q.x, y - 0.05, q.y, 0.25)
		elif roll < 0.73:
			add.call("boulder_dark", q.x, y - 0.4, q.y, 0.3)
		elif roll < 0.9:
			add.call("tree_fern", q.x, y - 0.1, q.y, rng.randf_range(0.05, 0.35))
		else:
			add.call("banana", q.x, y - 0.1, q.y, 0.08)
	# 3) The gorge floor and the slopes around: layered jungle, densest near the water.
	for i in 3600:
		var a := rng.randf() * TAU
		var r := 14.0 + pow(rng.randf(), 1.4) * 115.0
		var q := pool + Vector2(cos(a), sin(a)) * r
		var y: float = free_ground.call(q)
		if is_nan(y):
			continue
		var roll := rng.randf()
		if r > 30.0 and roll < 0.07:
			add.call("island_tree_01", q.x, y - 0.3, q.y, 0.05)
		elif roll < 0.10:
			add.call("pachira", q.x, y - 0.25, q.y, 0.06)
		elif roll < 0.15:
			add.call("palm_c" if rng.randf() < 0.65 else "palm_a", q.x, y - 0.15, q.y, rng.randf_range(0.0, 0.2))
		elif roll < 0.36:
			add.call("tree_fern", q.x, y - 0.1, q.y, rng.randf_range(0.0, 0.2))
		elif roll < 0.46:
			add.call("banana", q.x, y - 0.1, q.y, 0.06)
		elif roll < 0.56:
			add.call("shrub_02", q.x, y - 0.1, q.y, 0.05)
		elif roll < 0.62:
			add.call("fern_02", q.x, y - 0.05, q.y, 0.1)
		elif roll < 0.66:
			add.call("calathea", q.x, y - 0.05, q.y, 0.1)
		else:
			add.call("grass_tall", q.x, y - 0.05, q.y, 0.25)
	# 4) Ledges of the stepped plateau: grass tufts, some ferns and tree ferns.
	for t: Vector4 in ledge_tops:
		var q: Vector3 = on_top.call(t)
		var roll := rng.randf()
		if roll < 0.45:
			add.call("grass_tall", q.x, q.y, q.z, 0.3)
		elif roll < 0.55:
			add.call("tree_fern", q.x, q.y - 0.2, q.z, rng.randf_range(0.05, 0.3))
		elif roll < 0.62:
			add.call("shrub_02", q.x, q.y - 0.2, q.z, 0.1)
		elif roll < 0.67:
			add.call("fern_02", q.x, q.y, q.z, 0.15)
	var placed := 0
	var far: Array = []
	var far_b := LifeMeshBuilder.new()
	far_b.mark = Vector2(10, 0)
	far_b.ellipsoid(Transform3D.IDENTITY, Vector3(1.0, 0.75, 1.0), 6, 3, Color(1, 1, 1, 0.9))
	for plant: String in lists:
		var arr: Array = lists[plant]
		arr.shuffle()
		var spec: Array = FALLS_PLANTS[plant]
		_veg_multimesh("Egg_Falls_%s" % plant, plant, arr, spec[4], spec[2], spec[3], atlas)
		placed += arr.size()
		if FALLS_FAR.has(plant):
			var fs: Array = FALLS_FAR[plant]
			for xf: Transform3D in arr:
				var h: float = xf.basis.y.length() * float(PlantDB.PLANTS[plant]["height"])
				var rr: float = h * float(fs[1])
				far.append([Transform3D(Basis().scaled(Vector3(rr, rr, rr)), xf.origin + Vector3(0, h * float(fs[0]), 0)), fs[2]])
	# Far LOD: the whole jungle as one MultiMesh of canopy blobs, from where the plants end.
	var fmm := MultiMesh.new()
	fmm.transform_format = MultiMesh.TRANSFORM_3D
	fmm.use_colors = true
	fmm.mesh = far_b.to_mesh(life.props_mat)
	fmm.instance_count = far.size()
	for i in far.size():
		fmm.set_instance_transform(i, far[i][0])
		fmm.set_instance_color(i, (far[i][1] as Color).darkened(rng.randf() * 0.2))
	var fmi := MultiMeshInstance3D.new()
	fmi.name = "Egg_Falls_FarCanopy"
	fmi.multimesh = fmm
	fmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	fmi.visibility_range_begin = 780.0
	fmi.visibility_range_end = 5000.0
	fmi.set_meta("range_begin", 780.0)
	life.add_child(fmi)
	life._range_nodes.append([fmi, 5000.0])
	if OS.get_environment("LIFE_PROFILE") != "":
		print("LIFE_PROFILE  falls jungle %d plants, %d tops" % [placed, tops.size()])


var _veg_mats := {}

## One MultiMesh of a baked Vegetation plant with the Vegetation near shader (its camera
## hand-over to impostors disabled: Life fades it out with visibility ranges instead).
func _veg_multimesh(node_name: String, plant: String, xforms: Array, range_end: float, shadows: bool, wind: float, atlas: String) -> void:
	if xforms.is_empty():
		return
	if not _veg_mats.has(wind):
		var m := ShaderMaterial.new()
		m.shader = load("res://shaders/veg_near.gdshader")
		m.set_shader_parameter("atlas", load(atlas))
		m.set_shader_parameter("near_range", 1.0e6)
		m.set_shader_parameter("fade", 1.0)
		m.set_shader_parameter("wind_dir", Vector2(-1.0, 0.12))
		m.set_shader_parameter("atlas_grid", float(PlantDB.ATLAS_GRID))
		m.set_shader_parameter("wind_strength", wind)
		_veg_mats[wind] = m
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = load("res://assets/vegetation/meshes/%s.res" % plant)
	mm.instance_count = xforms.size()
	for i in xforms.size():
		mm.set_instance_transform(i, xforms[i])
		mm.set_instance_color(i, Color(1, 1, 1, 1))
		mm.set_instance_custom_data(i, Color(rng.randf(), rng.randf(), rng.randf(), 0.0))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = node_name
	mmi.multimesh = mm
	mmi.material_override = _veg_mats[wind]
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.visibility_range_end = range_end
	life.add_child(mmi)
	life._range_nodes.append([mmi, range_end])
	life._density_mmis.append(mmi)
	life.stats["tris"] = int(life.stats.get("tris", 0)) + int(PlantDB.PLANTS[plant]["tris"]) * xforms.size()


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
	var xf := Transform3D(Basis(Vector3.UP, yaw_to(-d) + 0.35).scaled(Vector3.ONE * 1.5), p - Vector3(0, 0.3, 0))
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
	life.add_static("Egg_Electra", b, 4500.0, true)


# -------------------------------------------------------------- kraken ---

func _kraken() -> void:
	var s: Dictionary = sites["kraken"]
	var p: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	# The poor boat being pulled under (tilted, bow up), its oar and a hat floating away.
	var boat_xf := Transform3D(Basis(Vector3.UP, 0.8) * Basis(Vector3.RIGHT, 0.35) * Basis(Vector3.BACK, 0.25), Vector3(p.x, -0.3, p.z))
	LifeModels.hull(b, boat_xf, 6.0, 2.2, 1.0, Color(0.95, 0.55, 0.15, 0.5), Color(0.7, 0.55, 0.35, 0.8))
	LifeModels.line(b, Vector3(p.x + 4.0, 0.05, p.z - 3.0), Vector3(p.x + 6.5, 0.1, p.z - 2.0), 0.12, LifeModels.WOOD)
	# Head breaking the surface beside the boat, one big eye looking at it.
	# Twice the size of the first version, so the tentacles read from cruise height.
	LifeModels.kraken_head(b, Transform3D(Basis(Vector3.UP, 2.6).scaled(Vector3.ONE * 2.0), Vector3(p.x - 17.0, -3.6, p.z + 13.0)))
	life.add_static("Egg_Kraken_Boat", b, 4000.0, false)
	# Churning foam ring around the scene.
	var foam := MeshInstance3D.new()
	var q := QuadMesh.new()
	q.size = Vector2(120, 120)
	q.orientation = PlaneMesh.FACE_Y
	foam.mesh = q
	foam.material_override = life.fx_material(5, Color(0.95, 0.98, 1.0, 1.0), 0.35)
	foam.position = p + Vector3(-5, 0.08, 5)
	foam.visibility_range_end = 4000.0
	foam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	life.add_child(foam)
	# Tentacles: one MultiMesh, swaying in the shader. Their curl (+X) bends over the boat.
	var tb := LifeMeshBuilder.new()
	LifeModels.tentacle(tb, 1.0)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = tb.to_mesh(life.creature_material(3))
	var n := 8
	mm.instance_count = n
	for k in n:
		var a := TAU * k / n + rng.randf_range(-0.25, 0.25)
		var r := rng.randf_range(12.0, 24.0)
		var hgt := rng.randf_range(28.0, 46.0) if k % 3 != 0 else rng.randf_range(16.0, 22.0)
		var pos := p + Vector3(cos(a) * r, -1.0, sin(a) * r)
		# Local +X (the curl) points towards the boat.
		var basis := Basis(Vector3.UP, PI - a).scaled(Vector3(hgt, hgt, hgt))
		mm.set_instance_transform(k, Transform3D(basis, pos))
	mm.custom_aabb = AABB(Vector3(-80, -8, -80), Vector3(160, 70, 160))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "Egg_Kraken"
	mmi.multimesh = mm
	mmi.visibility_range_end = 4500.0
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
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
	# Fumaroles on the crater floor (day and night): find the floor at runtime (the terrain
	# may be reshaped), then vents with sulphur crusts on its downwind (west) half.
	var floor_c := v2(p)
	var floor_h := gh(p.x, p.z)
	for k in 64:
		var a := TAU * k / 16.0
		var r := 20.0 + (k / 16) * 35.0
		var q := v2(p) + Vector2(cos(a), sin(a)) * r
		var h := gh(q.x, q.y)
		if h < floor_h - 0.5:
			floor_h = h
			floor_c = q
	var vb := LifeMeshBuilder.new()
	var crust := [Color(0.92, 0.84, 0.30, 1.0), Color(0.85, 0.80, 0.62, 1.0), Color(0.70, 0.55, 0.25, 1.0)]
	for k in 5:
		var a := PI + (k - 2) * 0.5 + rng.randf_range(-0.2, 0.2)
		var q := floor_c + Vector2(cos(a), sin(a)) * rng.randf_range(15.0, 55.0)
		var g := gh(q.x, q.y)
		if absf(g - floor_h) > 25.0:
			q = floor_c
			g = floor_h
		life.add_smoke(Vector3(q.x, g + 1.0, q.y), 8 if k % 2 == 0 else 5, 160.0 if k % 2 == 0 else 90.0, 16.0 if k % 2 == 0 else 10.0, 0.045)
		for j in 6:
			var c2 := q + Vector2(rng.randf_range(-7, 7), rng.randf_range(-7, 7))
			drape_cell(vb, c2, Vector2(1, 0).rotated(rng.randf() * 3.0), Vector2(0, 1).rotated(rng.randf() * 3.0),
				rng.randf_range(3.0, 7.0), rng.randf_range(3.0, 7.0), crust[j % 3], 0.12)
		vb.ellipsoid(Transform3D(Basis(), Vector3(q.x, g - 0.6, q.y)), Vector3(2.6, 1.4, 2.6), 8, 4, Color(0.35, 0.3, 0.22, 0.95))
	life.add_static("Egg_Crater_Vents", vb, 6000.0, false)
	life.add_flock(p, 12, 70.0, 260.0, 120.0, 260.0, 1, 2.6)


# ---------------------------------------------------- turtle, duck, bottle ---

func _turtle() -> void:
	var s: Dictionary = sites["turtle"]
	var p: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	LifeModels.turtle(b)
	var t := life.add_model("Egg_Turtle", b, 4000.0, life.creature_material(0))
	life.add_child(t)
	life._circlers.append([t, Vector3(p.x, -1.0, p.z), 60.0, 0.032, 0.0, 0.12, 0.0, 1.7])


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
