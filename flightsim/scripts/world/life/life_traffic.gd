class_name LifeTraffic
extends RefCounted
## Moving things for life.gd: boats cruising the lagoon (with wakes), a speedboat towing a
## water-skier, a fishing boat with its gull escort, dolphins, a whale, cars on a
## perimeter road and a baggage tug on the apron.



var life: LifeWorld
var sites: Dictionary
var rng := RandomNumberGenerator.new()


func _init(owner_node) -> void:
	life = owner_node
	rng.seed = 9090


func build_all() -> void:
	sites = LifeLayout.sites()
	var prof := OS.get_environment("LIFE_PROFILE") != ""
	for step: Callable in [_lagoon_boats, _speedboat, _fishing_boat, _dolphins, _whale, _road_and_cars, _tug]:
		var t0 := Time.get_ticks_usec()
		step.call()
		if prof:
			print("LIFE_PROFILE %s %.1f ms" % [step.get_method(), (Time.get_ticks_usec() - t0) / 1000.0])


static func gh(x: float, z: float) -> float:
	return Island.grid_height(x, z)


## Closed route around the island at `off` metres off the coast in water deeper than
## `min_depth` (rays from the island centre).
static func lagoon_route(off: float, min_depth: float, n := 72) -> PackedVector3Array:
	var c := Vector2(900.0, -600.0)
	var pts := PackedVector3Array()
	for k in n:
		var a := TAU * k / n
		var dir := Vector2(cos(a), sin(a))
		var r := 300.0
		var found := false
		while r < 6000.0:
			var p := c + dir * r
			if Island.grid_coast_distance(Island.grid_index(p.x, p.y)) < -off and Island.grid_height(p.x, p.y) < -min_depth:
				# Make sure we are past every bit of land along this ray (cays).
				var ok := true
				for e in range(20, 200, 20):
					var q := p + dir * e
					if Island.grid_height(q.x, q.y) > -0.5:
						ok = false
						break
				if ok:
					found = true
					pts.append(Vector3(p.x, 0.0, p.y))
					break
			r += 10.0
		if not found:
			pts.append(Vector3(c.x + dir.x * 5000.0, 0.0, c.y + dir.y * 5000.0))
	return LifePath.smooth_loop(pts, 2)


func _boat_node(name: String, b: LifeMeshBuilder, wake_len: float, wake_w0: float, wake_w1: float) -> Node3D:
	var node: MeshInstance3D = life.add_model(name, b, 4500.0)
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	life.add_child(node)
	var wake := MeshInstance3D.new()
	wake.name = "Wake"
	wake.mesh = LifeModels.wake_mesh(wake_len, wake_w0, wake_w1, 16)
	wake.material_override = life.wake_mat
	wake.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	wake.position = Vector3(0, 0, 0)
	wake.visibility_range_end = 2500.0
	node.add_child(wake)
	return node


func _lagoon_boats() -> void:
	var specs := [
		["Sailboat_1", 0, 190.0, 4.2, Color(0.97, 0.97, 0.95, 0.3), Color(0.9, 0.2, 0.2, 0.85)],
		["Sailboat_2", 0, 250.0, -3.6, Color(0.15, 0.30, 0.55, 0.3), Color(0.2, 0.6, 0.95, 0.85)],
		["Catamaran", 1, 220.0, 5.0, Color.WHITE, Color.WHITE],
		["Sailboat_3", 0, 300.0, 3.8, Color(0.85, 0.25, 0.20, 0.3), Color(0.98, 0.8, 0.2, 0.85)],
	]
	var i := 0
	for sp in specs:
		var route := LifePath.new(lagoon_route(sp[2], 2.2))
		var b := LifeMeshBuilder.new()
		if sp[1] == 0:
			LifeModels.sailboat(b, sp[4], sp[5])
		else:
			LifeModels.catamaran(b)
		var node := _boat_node(sp[0], b, 55.0, 3.0 if sp[1] == 0 else 7.5, 26.0)
		var speed: float = sp[3]
		var s0 := route.length * (0.13 + i * 0.27)
		var heel := 0.12 if sp[1] == 0 else 0.02
		life._boats.append([node, route, speed, s0, heel * signf(speed), rng.randf() * TAU])
		i += 1


func _speedboat() -> void:
	var s: Dictionary = sites["beach"]
	var p: Vector3 = s["pos"]
	var d: Vector2 = s["dir"]
	var c := Vector2(p.x, p.z) + d * 230.0
	# Stay in the lagoon: pull back towards shore until the circle is all water.
	for k in 20:
		var ok := true
		for j in 8:
			var a := TAU * j / 8.0
			if gh(c.x + cos(a) * 110.0, c.y + sin(a) * 110.0) > -1.2:
				ok = false
		if ok:
			break
		c += d * 15.0
	var b := LifeMeshBuilder.new()
	LifeModels.speedboat(b)
	var node := _boat_node("Speedboat", b, 75.0, 2.4, 34.0)
	var sk := LifeMeshBuilder.new()
	LifeModels.skier(sk, 16.0)
	var skier: MeshInstance3D = life.add_model("Skier", sk, 2500.0)
	skier.position = Vector3(4.0, 0.0, 22.0)  # behind and swung out
	skier.rotation = Vector3(0, -0.18, 0)
	node.add_child(skier)
	var spray := MeshInstance3D.new()
	spray.mesh = LifeModels.wake_mesh(10.0, 0.6, 3.0, 4)
	spray.material_override = life.wake_mat
	spray.position = Vector3(0, 0, 0.8)
	spray.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	skier.add_child(spray)
	life._circlers.append([node, Vector3(c.x, 0.0, c.y), 105.0, 0.13, 0.0, 0.05, 0.12])


func _fishing_boat() -> void:
	var s: Dictionary = sites["fishing"]
	var p: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	LifeModels.fishing_boat(b)
	var node := _boat_node("FishingBoat", b, 45.0, 3.6, 18.0)
	life._circlers.append([node, Vector3(p.x, 0.0, p.z), 90.0, -0.028, 0.0, 0.12, 0.03])
	life.add_flock(p, 18, 70.0, 120.0, 8.0, 30.0, 0, 1.7)


func _dolphins() -> void:
	var s: Dictionary = sites["dolphins"]
	var p: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	LifeModels.dolphin(b)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.mesh = b.to_mesh(life.creature_material(2))
	var n := 7
	mm.instance_count = n
	for k in n:
		var size := rng.randf_range(1.5, 1.8)
		mm.set_instance_transform(k, Transform3D(Basis().scaled(Vector3.ONE * size), Vector3(p.x, 0.0, p.z)))
		var rad := 60.0 + k * 4.0
		mm.set_instance_custom_data(k, Color(rad, 5.5 / rad, k * 0.09, k * 0.141 + rng.randf() * 0.03))
	mm.custom_aabb = AABB(Vector3(-80, -4, -80), Vector3(160, 10, 160))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "Dolphins"
	mmi.multimesh = mm
	mmi.visibility_range_end = 2500.0
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	life.add_child(mmi)
	life._range_nodes.append([mmi, 2500.0])


func _whale() -> void:
	var s: Dictionary = sites["whale"]
	var p: Vector3 = s["pos"]
	var b := LifeMeshBuilder.new()
	LifeModels.whale(b)
	var whale: MeshInstance3D = life.add_model("Whale", b, 5000.0, life.creature_material(1))
	life.add_child(whale)
	var spout := MeshInstance3D.new()
	var rows: Array = []
	for j in 2:
		var row := PackedVector3Array()
		for i in 2:
			row.append(Vector3((i - 0.5) * 5.0, j * 9.0, 0))
		rows.append(row)
	# Two crossed quads (UV centred disc in mode 3).
	var q := QuadMesh.new()
	q.size = Vector2(5.0, 9.0)
	q.center_offset = Vector3(0, 4.5, 0)
	spout.mesh = q
	life._whale_spout_mat = life.fx_material(3, Color(0.95, 0.97, 1.0, 1.0), 0.0)
	spout.material_override = life._whale_spout_mat
	spout.position = Vector3(0, 1.4, -3.5)
	spout.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	whale.add_child(spout)
	var spout2 := spout.duplicate() as MeshInstance3D
	spout2.rotation = Vector3(0, PI * 0.5, 0)
	spout2.position = Vector3.ZERO
	spout.add_child(spout2)
	life._whale = whale
	life._whale_spout = spout
	life._whale_centre = Vector3(p.x, 0.0, p.z)


## Cars on the island's dirt roads (Island.ROADS, drawn by the terrain shader). If the
## terrain module has no roads, Life draws its own perimeter road apron -> village.
func _road_and_cars() -> void:
	var consts: Dictionary = (load("res://scripts/world/island.gd") as Script).get_script_constant_map()
	var roads: Array = []
	if consts.has("ROADS"):
		for r in consts["ROADS"]:
			var line: Array[Vector2] = []
			for q: Vector2 in r:
				line.append(q)
			roads.append(line)
	var own := roads.is_empty()
	if own:
		roads.append(_own_road_line())
	var cars := [[Color(0.95, 0.30, 0.25), false, 11.0, 0], [Color(0.25, 0.70, 0.80), true, 9.0, 0],
		[Color(0.98, 0.85, 0.30), false, 12.5, 0], [Color(0.35, 0.55, 0.30), true, 8.0, 1]]
	var loops: Array = []
	for r in roads:
		var line := _densify(r, 8.0, 2)
		if own:
			_road_mesh(line)
		loops.append(_lane_loop(line, 1.6))
	var k := 0
	for cs in cars:
		var li: int = mini(cs[3], loops.size() - 1)
		var path := LifePath.new(loops[li])
		var cb := LifeMeshBuilder.new()
		LifeModels.car(cb, cs[0], cs[1])
		var node: MeshInstance3D = life.add_model("Car_%d" % k, cb, 2500.0)
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		life.add_child(node)
		life._boats.append([node, path, cs[2], path.length * (0.1 + k * 0.37), 0.0, 0.0, "ground"])
		k += 1


func _own_road_line() -> Array[Vector2]:
	var ac := AirportLayout.APRON_CENTER
	var rc := AirportLayout.RUNWAY_CENTER
	var asz := AirportLayout.APRON_SIZE
	var z0 := rc.z - AirportLayout.RUNWAY_WIDTH * 0.5 - 30.0
	var ctrl: Array[Vector2] = [Vector2(ac.x + asz.x * 0.5 + 4.0, ac.z - asz.y * 0.5 + 10.0),
		Vector2(ac.x + asz.x * 0.5 + 25.0, z0), Vector2(rc.x + AirportLayout.RUNWAY_LENGTH * 0.5 + 60.0, z0),
		Vector2(rc.x + AirportLayout.RUNWAY_LENGTH * 0.5 + 220.0, z0 + 15.0), Vector2(1000.0, 520.0)]
	return ctrl


## Points every `step` m along the polyline, lightly smoothed, cut where it leaves dry land.
static func _densify(ctrl: Array, step: float, passes: int) -> Array[Vector2]:
	var line: Array[Vector2] = []
	for k in ctrl.size() - 1:
		var a: Vector2 = ctrl[k]
		var b: Vector2 = ctrl[k + 1]
		var n := maxi(1, int(a.distance_to(b) / step))
		for i in n:
			line.append(a.lerp(b, float(i) / n))
	line.append(ctrl[ctrl.size() - 1])
	for _p in passes:
		for i in range(1, line.size() - 1):
			line[i] = (line[i - 1] + line[i] * 2.0 + line[i + 1]) * 0.25
	var cut := line.size()
	for i in line.size():
		if gh(line[i].x, line[i].y) < 0.5:
			cut = i
			break
	return line.slice(0, maxi(cut, 2))


## Closed loop: out on the right lane, back on the other.
static func _lane_loop(line: Array[Vector2], lane: float) -> PackedVector3Array:
	var loop := PackedVector3Array()
	var n := line.size()
	for i in n:
		var t := (line[mini(i + 1, n - 1)] - line[maxi(i - 1, 0)]).normalized()
		var p := line[i] - Vector2(-t.y, t.x) * lane
		loop.append(Vector3(p.x, gh(p.x, p.y) + 0.12, p.y))
	for i in range(n - 1, -1, -1):
		var t := (line[mini(i + 1, n - 1)] - line[maxi(i - 1, 0)]).normalized()
		var p := line[i] + Vector2(-t.y, t.x) * lane
		loop.append(Vector3(p.x, gh(p.x, p.y) + 0.12, p.y))
	return loop


func _road_mesh(line: Array[Vector2]) -> void:
	var b := LifeMeshBuilder.new()
	var road := Color(0.78, 0.70, 0.55, 1.0)
	var hw := 3.2
	var prev: Array = []
	for i in line.size():
		var t := (line[mini(i + 1, line.size() - 1)] - line[maxi(i - 1, 0)]).normalized()
		var sd := Vector2(-t.y, t.x)
		var l := line[i] + sd * hw
		var r := line[i] - sd * hw
		var y := maxf(gh(line[i].x, line[i].y), maxf(gh(l.x, l.y), gh(r.x, r.y))) + 0.12
		var cur := [Vector3(l.x, y, l.y), Vector3(r.x, y, r.y)]
		if i > 0:
			b.quad(prev[0], cur[0], cur[1], prev[1], road)
		prev = cur
	life.add_static("Road", b, 3000.0, false)


func _tug() -> void:
	var ac := AirportLayout.APRON_CENTER
	var e := AirportLayout.RUNWAY_ELEVATION
	var zn := ac.z - AirportLayout.APRON_SIZE.y * 0.5 + 8.0
	var pts := PackedVector3Array()
	var x0 := ac.x - 84.0
	var x1 := ac.x + 70.0
	var r := 3.5
	for i in 9:
		var a := PI * 0.5 + PI * i / 8.0
		pts.append(Vector3(x0 + cos(a) * r, e + 0.05, zn + r + sin(a) * r))
	for i in 9:
		var a := -PI * 0.5 + PI * i / 8.0
		pts.append(Vector3(x1 + cos(a) * r, e + 0.05, zn + r + sin(a) * r))
	var path := LifePath.new(pts)
	var b := LifeMeshBuilder.new()
	LifeModels.tug_train(b)
	var node: MeshInstance3D = life.add_model("BaggageTug", b, 1500.0)
	life.add_child(node)
	life._boats.append([node, path, 3.5, 0.0, 0.0, 0.0, "ground"])
