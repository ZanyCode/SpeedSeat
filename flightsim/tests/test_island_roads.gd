extends Node
## Island roads: the polylines survive typed access (Godot 4.7.1 read a typed const of
## packed arrays as 24 zero points) and the terrain shader gets exactly the real segments.


func test_road_points_are_real() -> String:
	var roads := Island.roads()
	if roads.size() != Island.ROAD_POINTS.size():
		return "%d roads, expected %d" % [roads.size(), Island.ROAD_POINTS.size()]
	for k in roads.size():
		var r: PackedVector2Array = roads[k]
		var raw: Array = Island.ROAD_POINTS[k]
		if r.size() != raw.size() or r.size() < 2:
			return "road %d has %d points, expected %d" % [k, r.size(), raw.size()]
		for i in r.size():
			if r[i] == Vector2.ZERO or r[i] != (raw[i] as Vector2):
				return "road %d point %d is %s" % [k, i, str(r[i])]
	# Typed loop variable (the pattern that used to break).
	var n := 0
	for road: PackedVector2Array in Island.roads():
		for p in road:
			if p.length() < 1.0:
				return "zero point in a typed loop"
			n += 1
	if n < 4:
		return "only %d points in a typed loop" % n
	return ""


func test_terrain_gets_the_real_segments() -> String:
	var expected := 0
	for road: PackedVector2Array in Island.roads():
		expected += road.size() - 1
	var segs := Island.road_segments()
	if segs.size() != expected:
		return "road_segments %d, expected %d" % [segs.size(), expected]
	var isl: Node = load("res://scripts/world/island.gd").new()
	isl.name = "Island"
	add_child(isl)
	var mat: ShaderMaterial = isl.get("terrain_material")
	var count := int(mat.get_shader_parameter("road_count"))
	var sent: PackedVector4Array = mat.get_shader_parameter("roads")
	isl.queue_free()
	if count != expected:
		return "road_count %d, expected %d" % [count, expected]
	if sent.size() != expected:
		return "roads uniform has %d segments" % sent.size()
	for sg in sent:
		if Vector2(sg.x, sg.y).length() < 1.0 or Vector2(sg.z, sg.w).length() < 1.0:
			return "zero segment sent to the terrain shader: %s" % str(sg)
	return ""


func test_vegetation_keeps_the_roads_clear() -> String:
	var veg: Node = load("res://scripts/world/vegetation.gd").new()
	# _excluded() only reads static layout data (no scatter needed).
	var mid: Vector2 = (Island.roads()[0][2] + Island.roads()[0][3]) * 0.5
	var hit: bool = veg.call("_excluded", mid.x, mid.y, false)
	veg.free()
	if not hit:
		return "vegetation would plant trees on the road at %s" % str(mid)
	return ""
