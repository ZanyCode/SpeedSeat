extends Node
## Village module: layout sanity (houses on land, clear of roads and each other, plant-free
## zones for Vegetation) and a full build within the draw-call / triangle budget.


func test_layout_places_the_village() -> String:
	var d := VillageLayout.data()
	var houses: Array = d["houses"]
	if houses.size() < 15:
		return "only %d houses" % houses.size()
	if (d["church"] as Dictionary).is_empty():
		return "no church"
	if (d["shop"] as Dictionary).is_empty():
		return "no rum shop"
	var stilts := 0
	for i in houses.size():
		var h: Dictionary = houses[i]
		var p: Vector2 = h["pos"]
		if h["kind"] == "stilt":
			stilts += 1
		elif float(h["ground_min"]) < 0.5:
			return "house %d stands in the water (%.2f m)" % [i, float(h["ground_min"])]
		if float(h["floor_y"]) < float(h["ground_max"]):
			return "house %d floor below ground" % i
		for rd: PackedVector2Array in Island.roads():
			for k in rd.size() - 1:
				if Geometry2D.get_closest_point_to_segment(p, rd[k], rd[k + 1]).distance_to(p) < 4.0:
					return "house %d on a road" % i
		for j in range(i + 1, houses.size()):
			var q: Vector2 = houses[j]["pos"]
			if p.distance_to(q) < 6.0:
				return "houses %d and %d overlap" % [i, j]
	if stilts < 2:
		return "only %d stilt houses" % stilts
	if (d["beach_boats"] as Array).size() < 4:
		return "too few boats on the beach"
	if (d["people"] as Array).size() < 8:
		return "too few villagers"
	return ""


func test_vegetation_keeps_clear() -> String:
	var zones := VillageLayout.exclusion_zones()
	for h: Dictionary in VillageLayout.data()["houses"]:
		var p: Vector2 = h["pos"]
		var covered := false
		for z in zones:
			if Vector2(z.x, z.y).distance_to(p) < z.z:
				covered = true
				break
		if not covered:
			return "house at %s not kept free of plants" % str(p)
	var segs := VillageLayout.path_segments()
	if segs.size() < 20:
		return "only %d path / road segments" % segs.size()
	if (VillageLayout.data()["paths"] as PackedVector4Array).size() > 32:
		return "more footpaths than the terrain shader takes"
	if (VillageLayout.data()["road_segs"] as PackedVector4Array).size() > 15:
		return "beach road needs too many terrain road slots"
	var box := VillageLayout.path_box()
	for sg in segs:
		if not box.has_point(Vector2(sg.x, sg.y)) or not box.has_point(Vector2(sg.z, sg.w)):
			return "path box misses a segment"
	return ""


func test_build_within_budget() -> String:
	var root := Node3D.new()
	add_child(root)
	var v: Node3D = load("res://scripts/world/village.gd").new()
	v.name = "Village"
	root.add_child(v)
	var stats: Dictionary = v.get("stats")
	var tris := int(stats.get("tris", 0))
	var meshes := 0
	for c in v.get_children():
		var gi := c as GeometryInstance3D
		if gi == null:
			continue
		meshes += 1
		if gi.visibility_range_end <= 0.0:
			root.queue_free()
			return "%s has no visibility range" % c.name
	root.queue_free()
	if meshes < 2 or meshes > 15:
		return "%d draw calls" % meshes
	if tris < 20000 or tris > 160000:
		return "%d triangles" % tris
	if int(stats.get("Village_Buildings", 0)) < 10000:
		return "buildings mesh too small: %s" % str(stats)
	return ""


func test_lights_follow_the_sun() -> String:
	var script: GDScript = load("res://scripts/world/village.gd")
	var noon: float = script.call("lights_for_hour", 12.0)
	var dusk: float = script.call("lights_for_hour", 18.3)
	var night: float = script.call("lights_for_hour", 22.0)
	if noon > 0.01 or dusk < 0.5 or night < 0.99:
		return "lights noon %.2f dusk %.2f night %.2f" % [noon, dusk, night]
	return ""


## Night: lit windows, lamps and the church are glow sprites with a minimum screen size
## (one MultiMesh) plus light pools under the lamps and on the church.
func test_night_lights() -> String:
	var root := Node3D.new()
	add_child(root)
	var v: Node3D = load("res://scripts/world/village.gd").new()
	v.name = "Village"
	root.add_child(v)
	var stats: Dictionary = v.get("stats")
	var mmi := v.get_node_or_null("Village_Glow") as MultiMeshInstance3D
	var pools := v.get_node_or_null("Village_LightPools") as MeshInstance3D
	var n_glow := mmi.multimesh.instance_count if mmi else 0
	var pool_tris := int(stats.get("pool_tris", 0))
	var min_px := 99.0
	# (The headless dummy renderer keeps no MultiMesh instance data: read the source list.)
	for g: Array in v.get("_glows"):
		min_px = minf(min_px, float(g[3]))
	root.queue_free()
	if mmi == null or pools == null:
		return "night light nodes missing"
	if n_glow < 100 or n_glow != int(stats.get("glows", -1)):
		return "%d glow sprites (stats %s)" % [n_glow, str(stats.get("glows"))]
	if min_px < 1.5:
		return "glow sprite minimum size %.1f px" % min_px
	if pool_tris < 100:
		return "%d light-pool triangles" % pool_tris
	return ""
