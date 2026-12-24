extends RefCounted
## Life module: easter-egg discovery logic, persistence and site placement.

const TMP := "user://test_life_settings.cfg"


func _disc() -> LifeDiscovery:
	var d := LifeDiscovery.new()
	d.path = TMP
	d.add_egg("wreck", "Wreck", "blurb", Vector3(100.0, -1.0, 200.0), 300.0, 150.0)
	d.add_egg("peak", "Peak", "blurb", Vector3(0.0, 400.0, -1000.0), 400.0, 250.0)
	d.add_egg("ufo", "UFO", "blurb", Vector3(500.0, 470.0, 0.0), 400.0, 250.0, true)
	return d


func test_discovery_needs_low_and_close() -> String:
	var d := _disc()
	# Too far away.
	if not d.check(Vector3(100.0, 50.0, 600.0), -5.0, false).is_empty():
		return "discovered from 400 m away"
	# Close but too high (AGL over water = height above sea level).
	if not d.check(Vector3(120.0, 400.0, 220.0), -5.0, false).is_empty():
		return "discovered at 400 m AGL"
	var e := d.check(Vector3(120.0, 100.0, 220.0), -5.0, false)
	if e.get("id", "") != "wreck":
		return "low close pass did not discover the wreck: %s" % str(e)
	if not d.check(Vector3(120.0, 100.0, 220.0), -5.0, false).is_empty():
		return "discovered twice"
	if d.count() != 1 or d.total() != 3:
		return "count %d / %d" % [d.count(), d.total()]
	# Over high ground AGL is measured from the terrain.
	if d.check(Vector3(0.0, 600.0, -1000.0), 400.0, false).get("id", "") != "peak":
		return "200 m above the peak should count"
	return ""


func test_night_only() -> String:
	var d := _disc()
	if not d.check(Vector3(500.0, 500.0, 0.0), 400.0, false).is_empty():
		return "night egg found by day"
	if d.check(Vector3(500.0, 500.0, 0.0), 400.0, true).get("id", "") != "ufo":
		return "night egg not found at night"
	return ""


func test_persistence_keeps_other_sections() -> String:
	var cfg := ConfigFile.new()
	cfg.set_value("telemetry", "gain", 1.25)
	cfg.set_value("graphics", "preset", "high")
	cfg.save(TMP)
	var d := _disc()
	d.load_state()
	if d.count() != 0:
		return "fresh state not empty"
	d.check(Vector3(100.0, 50.0, 200.0), 0.0, false)
	if d.save_state() != OK:
		return "save failed"
	var d2 := _disc()
	d2.load_state()
	if not d2.is_found("wreck") or d2.count() != 1:
		return "discovery not persisted"
	var c2 := ConfigFile.new()
	c2.load(TMP)
	if c2.get_value("telemetry", "gain", 0.0) != 1.25 or c2.get_value("graphics", "preset", "") != "high":
		return "other sections clobbered"
	d2.reset()
	var c3 := ConfigFile.new()
	c3.load(TMP)
	if c3.has_section(LifeDiscovery.SECTION) or c3.get_value("graphics", "preset", "") != "high":
		return "reset broke the file"
	DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP))
	return ""


func test_missing_file_is_fine() -> String:
	DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP))
	var d := _disc()
	d.load_state()
	d.check(Vector3(100.0, 50.0, 200.0), 0.0, false)
	if d.save_state() != OK:
		return "could not create the settings file"
	DirAccess.remove_absolute(ProjectSettings.globalize_path(TMP))
	return ""


func test_sites_are_sensible() -> String:
	var s := LifeLayout.sites()
	for key in ["shipwreck", "turtle", "duck", "bottle", "dolphins", "kraken", "whale", "fishing"]:
		var p: Vector3 = s[key]["pos"]
		if Island.grid_height(p.x, p.z) > -0.3:
			return "%s is not in the water: %s" % [key, str(p)]
	for key in ["castaway_cay", "pirate_cay", "throne_cay", "letters", "falls", "lighthouse", "crash", "beach"]:
		var p: Vector3 = s[key]["pos"]
		if Island.grid_height(p.x, p.z) < 0.3:
			return "%s is not on land: %s" % [key, str(p)]
	if LifeLayout.eggs().size() < 8:
		return "too few eggs"
	var ids := {}
	for e in LifeLayout.eggs():
		if ids.has(e[0]):
			return "duplicate egg id " + str(e[0])
		ids[e[0]] = true
		if not s.has(e[3]):
			return "egg %s has no site" % e[0]
	return ""


func test_models_build_clean() -> String:
	# Every model builds, stays within a sane triangle budget and has unit normals and
	# matching attribute arrays (a broken builder shows up as NaNs or short arrays).
	var I := Transform3D.IDENTITY
	var builds := {
		"person": [func(b: LifeMeshBuilder) -> void: LifeModels.person(b), 1000],
		"bird": [func(b: LifeMeshBuilder) -> void: LifeModels.bird(b), 300],
		"sailboat": [func(b: LifeMeshBuilder) -> void: LifeModels.sailboat(b, Color.WHITE, Color.RED), 4000],
		"catamaran": [func(b: LifeMeshBuilder) -> void: LifeModels.catamaran(b), 5000],
		"galleon": [func(b: LifeMeshBuilder) -> void: LifeModels.galleon(b, I, false), 5000],
		"wreck": [func(b: LifeMeshBuilder) -> void: LifeModels.galleon(b, I, true), 8000],
		"seat": [func(b: LifeMeshBuilder) -> void: LifeModels.racing_seat(b, I), 5000],
		"turtle": [func(b: LifeMeshBuilder) -> void: LifeModels.turtle(b), 4000],
		"tentacle": [func(b: LifeMeshBuilder) -> void: LifeModels.tentacle(b, 1.0), 1000],
		"electra": [func(b: LifeMeshBuilder) -> void: LifeModels.electra(b, I), 3000],
		"basalt": [func(b: LifeMeshBuilder) -> void: LifeModels.basalt_column(b, I, 2.0, 12.0, 3, 0.0), 60],
	}
	for k in builds:
		var b := LifeMeshBuilder.new()
		(builds[k][0] as Callable).call(b)
		var n := b.triangle_count()
		if n == 0 or n > int(builds[k][1]):
			return "%s: %d triangles" % [k, n]
		if b.norms.size() != b.verts.size() or b.cols.size() != b.verts.size() or b.uv2s.size() != b.verts.size() or b.uvs.size() != b.verts.size():
			return "%s: attribute arrays out of step" % k
		for nn in b.norms:
			if not is_finite(nn.x) or absf(nn.length() - 1.0) > 0.02:
				return "%s: bad normal %s" % [k, str(nn)]
	return ""


## Life must not depend on uncommitted Vegetation work: every required falls plant has to
## be in PlantDB with a baked mesh, and the shared atlas has to exist.
func test_falls_plants_in_plant_db() -> String:
	var missing: Array[String] = []
	for k: String in LifeEggs.FALLS_PLANTS:
		if k in LifeEggs.FALLS_OPTIONAL:
			continue
		if not PlantDB.PLANTS.has(k):
			missing.append(k + " (PlantDB)")
		elif not ResourceLoader.exists("res://assets/vegetation/meshes/%s.res" % k):
			missing.append(k + " (mesh)")
	for table: Dictionary in [LifeEggs.FALLS_CAPS, LifeEggs.FALLS_FAR]:
		for k: String in table:
			if not LifeEggs.FALLS_PLANTS.has(k):
				missing.append(k + " (not in FALLS_PLANTS)")
	if not missing.is_empty():
		return "falls plants missing: %s" % ", ".join(missing)
	if LifeEggs.veg_atlas_path() == "":
		return "no Vegetation atlas found"
	return ""
