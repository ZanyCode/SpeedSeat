extends Node
## Checks the SpeedSeat telemetry packet: size, F1 25 header fields and cue values, by
## receiving it on a local UDP port exactly like the backend does.

const Telem := preload("res://scripts/telemetry/speedseat_telemetry.gd")


class FakeAircraft extends Node3D:
	var accel_body_g := Vector3(0.0, 1.0, -0.2)   # accelerating forward 0.2 g
	var velocity := Vector3(50.0, 0.0, 0.0)
	var heading_deg := 90.0
	var pitch_deg := 10.0
	var roll_deg := 20.0                          # right wing down
	var crashed := false


func _make_telemetry(port: int) -> Node:
	var t: Node = Telem.new()
	t.enabled = false        # no autonomous sending; we call send_motion() ourselves
	add_child(t)
	t.port = port
	t._udp.set_dest_address("127.0.0.1", port)
	return t


func test_packet_layout_and_values() -> String:
	var rx := PacketPeerUDP.new()
	var port := 0
	for p in range(42000, 42100):
		if rx.bind(p, "127.0.0.1") == OK:
			port = p
			break
	if port == 0:
		return "could not bind a UDP port"
	var t := _make_telemetry(port)
	var ac := FakeAircraft.new()
	add_child(ac)
	ac.global_position = Vector3(1, 2, 3)
	t.send_motion(ac)
	await get_tree().process_frame
	await get_tree().process_frame
	if rx.get_available_packet_count() < 1:
		return "no packet received"
	var p := rx.get_packet()
	t.queue_free(); ac.queue_free(); rx.close()
	if p.size() != 29 + 22 * 60:
		return "size %d != 1349" % p.size()
	if p.decode_u16(0) != Telem.FLIGHT_PACKET_FORMAT:
		return "packetFormat %d" % p.decode_u16(0)
	if p.decode_u8(6) != 0:
		return "packetId must be MOTION (0)"
	if p.decode_u8(27) != 0:
		return "playerCarIndex must be 0"
	var o := 29
	if not is_equal_approx(p.decode_float(o), 1.0):
		return "worldPositionX wrong"
	var lat := p.decode_float(o + 36)
	var lon := p.decode_float(o + 40)
	# nose up + forward acceleration -> positive longitudinal (like an accelerating car)
	if lon <= 0.0:
		return "longitudinal should be > 0 for nose-up, got %f" % lon
	# right bank -> positive lateral (F1's sign: same backend side-tilt setting as F1)
	if lat <= 0.0:
		return "lateral should be > 0 for right bank, got %f" % lat
	return ""


func test_crash_fades_to_neutral_smoothly() -> String:
	var t := _make_telemetry(42199)
	var ac := FakeAircraft.new()
	add_child(ac)
	var dt := 1.0 / 120.0
	for i in roundi(Telem.FADE_TIME / dt) + 2:   # first frame fades in from neutral
		t.update_blend(ac, dt)
	var live: Vector2 = t.compute_cues(ac)
	if not live.is_equal_approx(t.compute_live_cues(ac)):
		return "cues not live after the start-up fade"
	ac.crashed = true
	var prev := live
	var max_step := 0.0
	var mid := Vector2.ZERO
	for i in roundi(Telem.FADE_TIME / dt) + 2:
		t.update_blend(ac, dt)
		var c: Vector2 = t.compute_cues(ac)
		max_step = maxf(max_step, (c - prev).length())
		prev = c
		if i == roundi(0.5 / dt):
			mid = c
	var end: Vector2 = t.compute_cues(ac)
	t.queue_free(); ac.queue_free()
	if end != Vector2.ZERO:
		return "crashed aircraft must end at neutral cues, got %s" % end
	if not (mid.length() > 0.2 * live.length() and mid.length() < 0.8 * live.length()):
		return "fade half-way should be in between: live %s mid %s" % [live, mid]
	# a 1 s smoothstep moves at most 1.5x the average rate per tick
	if max_step > live.length() * 1.6 * dt / Telem.FADE_TIME:
		return "fade step too big: %.4f (live %.2f)" % [max_step, live.length()]
	return ""


func test_reset_crossfades_without_a_jump() -> String:
	var t := _make_telemetry(42198)
	var ac := FakeAircraft.new()
	add_child(ac)
	var dt := 1.0 / 120.0
	for i in roundi(Telem.FADE_TIME / dt) + 2:
		t.update_blend(ac, dt)
	var before: Vector2 = t.compute_cues(ac)
	# reset: teleported to the runway, parked (new live cues differ a lot)
	ac.global_position += Vector3(800.0, 0.0, 0.0)
	ac.pitch_deg = 0.0
	ac.roll_deg = 0.0
	ac.accel_body_g = Vector3.UP
	t.update_blend(ac, dt)
	var first: Vector2 = t.compute_cues(ac)
	var prev := first
	var max_step := 0.0
	for i in roundi(Telem.FADE_TIME / dt) + 2:
		t.update_blend(ac, dt)
		var c: Vector2 = t.compute_cues(ac)
		max_step = maxf(max_step, (c - prev).length())
		prev = c
	var live: Vector2 = t.compute_live_cues(ac)
	t.queue_free(); ac.queue_free()
	if (first - before).length() > 0.01 * before.length():
		return "reset made the cues jump: %s -> %s" % [before, first]
	if not prev.is_equal_approx(live):
		return "cues must be live again after the fade: %s vs %s" % [prev, live]
	if max_step > (before - live).length() * 1.6 * dt / Telem.FADE_TIME:
		return "cross-fade step too big: %.4f" % max_step
	return ""


## Backend math (F12020TelemetryAdaptor + defaults in SpeedseatSettings): front / side tilt.
func _seat(cues: Vector2) -> Vector2:
	return Vector2(clampf(cues.y * 0.07, -1.0, 1.0), clampf(cues.x * 0.34, -1.0, 1.0))


## Steady-state specific force (body axes, g) for a coordinated, unaccelerated state.
func _steady(ac: FakeAircraft, pitch: float, bank: float) -> void:
	ac.pitch_deg = pitch
	ac.roll_deg = bank
	var p := deg_to_rad(pitch)
	# level turn: load factor 1/cos(bank) along body y, gravity's forward share in a climb
	ac.accel_body_g = Vector3(0.0, cos(p) / cos(deg_to_rad(bank)), -sin(p))


func test_default_gains_use_the_seat_range() -> String:
	var t: Node = Telem.new()     # not in the tree: script defaults, not user://settings.cfg
	var ac := FakeAircraft.new()
	add_child(ac)
	var out := {}
	for c in [["cruise", 1.5, 0.0], ["bank30", 2.0, 30.0], ["bank45", 3.0, 45.0], ["bank60", 3.0, 60.0],
			["climb10", 10.0, 0.0], ["climb15", 15.0, 0.0], ["climb25", 25.0, 0.0], ["descent5", -5.0, 0.0]]:
		_steady(ac, c[1], c[2])
		out[c[0]] = _seat(t.compute_live_cues(ac))
	# take-off roll: 0.25 g forward push, level
	_steady(ac, 0.0, 0.0)
	ac.accel_body_g.z = -0.25
	out["takeoff"] = _seat(t.compute_live_cues(ac))
	t.free(); ac.queue_free()
	var msg := ""
	for k: String in out:
		msg += "%s front %+.2f side %+.2f  " % [k, out[k].x, out[k].y]
	print("MEASURE seat tilt (backend defaults): " + msg)
	var checks := [
		[absf(out["cruise"].x) < 0.1, "cruise should be near neutral"],
		[out["bank30"].y > 0.4 and out["bank30"].y < 0.7, "30 deg bank should use 40-70 % side"],
		[out["bank45"].y < 0.95, "45 deg bank must not saturate the side axis"],
		[out["climb10"].x > 0.3 and out["climb10"].x < 0.55, "10 deg pitch should use 30-55 % front"],
		[out["climb15"].x > 0.45 and out["climb15"].x < 0.8, "15 deg pitch should use 45-80 % front"],
		[out["climb25"].x < 1.0, "25 deg pitch must not saturate the front axis"],
		[out["descent5"].x < -0.1, "a 5 deg descent should be felt"],
		[out["takeoff"].x > 0.06, "the take-off acceleration should be felt"],
	]
	for c in checks:
		if not c[0]:
			return "%s: %s" % [c[1], msg]
	return ""


func test_settings_upgrade_keeps_user_values() -> String:
	var path: String = Telem.SETTINGS_PATH
	var backup := FileAccess.get_file_as_string(path) if FileAccess.file_exists(path) else ""
	var cfg := ConfigFile.new()
	for k: String in Telem.OLD_DEFAULT_GAINS:
		cfg.set_value("telemetry", k, Telem.OLD_DEFAULT_GAINS[k])
	cfg.set_value("telemetry", "roll_gain", 4.5)          # changed by the user
	cfg.set_value("telemetry", "enabled", false)          # don't send from this test
	cfg.save(path)
	var t: Node = Telem.new()
	add_child(t)
	var pg: float = t.pitch_gain
	var rg: float = t.roll_gain
	var reread := ConfigFile.new()
	reread.load(path)
	var ver := int(reread.get_value("telemetry", "settings_version", 0))
	t.queue_free()
	if backup != "":
		var f := FileAccess.open(path, FileAccess.WRITE)
		f.store_string(backup)
		f.close()
	else:
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	var defaults: Node = Telem.new()
	var want: float = defaults.pitch_gain
	defaults.free()
	if not is_equal_approx(pg, want):
		return "old default pitch_gain not upgraded (%.1f, want %.1f)" % [pg, want]
	if not is_equal_approx(rg, 4.5):
		return "user roll_gain overwritten (%.1f)" % rg
	if ver != Telem.SETTINGS_VERSION:
		return "settings_version not written (%d)" % ver
	return ""
