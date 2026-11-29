extends Node
## Soundscape: bakes every sound, builds the players and steers them from a fake aircraft
## through takeoff roll, stall, flap travel and a touchdown (dummy audio driver headless).

const FAKE_AIRCRAFT := """extends Node3D
var true_airspeed := 0.0
var ground_speed_kt := 0.0
var aoa_deg := 2.0
var flaps := 0.0
var on_ground := true
var crashed := false
var stall_warning := false
var vertical_speed_fpm := 0.0
var wheel_surface := PackedInt32Array([4, 4, 4])
"""


func _fake_aircraft() -> Node3D:
	var s := GDScript.new()
	s.source_code = FAKE_AIRCRAFT
	s.reload()
	var a: Node3D = s.new()
	a.name = "Aircraft"
	return a


func test_soundscape_builds_and_steps() -> String:
	var a := _fake_aircraft()
	add_child(a)
	a.position = Vector3(0, 2, 0)
	var ss := Soundscape.new()
	ss.bake_async = false
	ss.aircraft = a
	add_child(ss)
	print("  soundscape bake %.0f ms" % ss.bake_ms)
	for k: String in ["wind", "buffet", "horn", "chirp", "thud", "roll_runway", "roll_grass", "flaps",
			"surf", "birds", "insects", "party", "gulls", "falls"]:
		var w: AudioStreamWAV = ss.streams.get(k)
		if w == null or w.data.size() < 1000:
			return "sound %s not baked" % k
	for k: String in ["wind", "horn", "chirp", "roll_runway", "flaps", "surf", "party_bar", "party_village", "falls"]:
		if not ss.players.has(k):
			return "player %s missing" % k
	# Takeoff roll on the runway.
	for i in 30:
		a.set("ground_speed_kt", i * 2.0)
		a.set("true_airspeed", i * 1.0)
		ss.step(0.05)
	if ss._gain.get("roll_runway", 0.0) < 0.05:
		return "no runway rumble while rolling"
	# Airborne, flaps travelling, then a stall with the horn.
	a.set("on_ground", false)
	for i in 20:
		a.set("flaps", i * 0.01)
		ss.step(0.05)
	if ss._gain.get("flaps", 0.0) < 0.05:
		return "flap motor silent while flaps move"
	a.set("aoa_deg", 16.0)
	a.set("true_airspeed", 28.0)
	a.set("stall_warning", true)
	for i in 10:
		ss.step(0.05)
	if ss._gain.get("horn", 0.0) < 0.1 or ss._gain.get("buffet", 0.0) < 0.05:
		return "no horn / buffet at the stall: %s" % str(ss._gain)
	# Touchdown on grass: a thud, then the grass rumble.
	a.set("stall_warning", false)
	a.set("aoa_deg", 5.0)
	a.set("vertical_speed_fpm", -300.0)
	a.set("ground_speed_kt", 50.0)
	a.set("wheel_surface", PackedInt32Array([2, 2, 2]))
	a.set("on_ground", true)
	for i in 10:
		ss.step(0.05)
	if ss.touchdowns != 1:
		return "touchdowns %d" % ss.touchdowns
	if ss._gain.get("roll_grass", 0.0) < 0.05:
		return "no grass rumble"
	var t0 := Time.get_ticks_usec()
	for i in 200:
		ss.step(1.0 / 60.0)
	print("  soundscape step %.1f us / frame" % ((Time.get_ticks_usec() - t0) / 200.0))
	# Pause fades everything out.
	get_tree().paused = true
	for i in 20:
		ss.step(0.05)
	get_tree().paused = false
	if ss._gain.get("wind", 1.0) > 0.01:
		return "wind not faded out in pause"
	ss.queue_free()
	a.queue_free()
	return ""


func test_audio_settings_keep_other_sections() -> String:
	var path := Soundscape.SETTINGS_PATH
	var backup := ConfigFile.new()
	var had := backup.load(path) == OK
	var cfg := ConfigFile.new()
	if had:
		cfg.load(path)
	cfg.set_value("test_section", "keep", 42)
	cfg.save(path)
	Soundscape.set_volumes(0.5, 0.25)
	var back := ConfigFile.new()
	back.load(path)
	var ok := int(back.get_value("test_section", "keep", 0)) == 42 \
		and is_equal_approx(float(back.get_value("audio", "master", 0.0)), 0.5) \
		and is_equal_approx(float(back.get_value("audio", "ambience", 0.0)), 0.25)
	# Restore the user's file as it was.
	if had:
		backup.save(path)
	else:
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	Soundscape.set_volumes(1.0, 1.0, false)
	return "" if ok else "audio settings not saved alongside other sections"
