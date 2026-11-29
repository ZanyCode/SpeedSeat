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
