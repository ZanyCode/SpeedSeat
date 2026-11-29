extends RefCounted
## Flight model checks against Cessna 172S book numbers. The Aircraft node is simulated
## standalone (not in the tree) with `step()`, scripted "pilot" controllers and no wind
## or turbulence unless a test says otherwise. Measured values are printed as "MEASURE".

const DT := 1.0 / 120.0
const KT := 1.943844


func _make(flat_ground := NAN) -> Aircraft:
	var a := Aircraft.new()
	a.use_controls = false
	a.turbulence_enabled = false
	a.wind_world = Vector3.ZERO
	a.flat_ground_height = flat_ground
	return a


func _q(a: Aircraft) -> float:
	return (a.transform.basis.transposed() * a.angular_velocity).x


func _p(a: Aircraft) -> float:
	return -(a.transform.basis.transposed() * a.angular_velocity).z


## Pilot model: pitch attitude hold (elevator) + wings level (aileron).
func _fly(a: Aircraft, target_pitch: float, integ: Array) -> void:
	var err := target_pitch - a.pitch_deg
	integ[0] = clampf(float(integ[0]) + err * DT * 0.08, -1.0, 1.0)
	a.cmd_elevator = clampf(0.08 * err - 0.5 * _q(a) + float(integ[0]), -1.0, 1.0)
	a.cmd_aileron = clampf(-0.05 * a.roll_deg - 0.3 * _p(a), -1.0, 1.0)


## Slow outer loop: trade pitch attitude for airspeed (deg per second per knot of error).
func _speed_pitch(a: Aircraft, pitch: float, target_kt: float) -> float:
	return clampf(pitch + (a.airspeed_kt - target_kt) * 0.4 * DT, -15.0, 20.0)


func _finite(a: Aircraft) -> bool:
	var p := a.transform.origin
	return is_finite(p.x) and is_finite(p.y) and is_finite(p.z) and is_finite(a.velocity.length()) \
		and is_finite(a.angular_velocity.length()) and is_finite(a.accel_body_g.length())


# ------------------------------------------------------------------------------ tests ---

func test_parked_is_stable() -> String:
	var a := _make()
	a.reset_to_spawn()
	var start := a.transform.origin
	for i in 120 * 10:
		a.step(DT)
	var moved := a.transform.origin.distance_to(start)
	var g := a.accel_body_g
	var h_cg := a.transform.origin.y - a.ground_height(start.x, start.z)
	print("MEASURE parked: moved %.3f m, accel_g %s, CG height %.3f m, pitch %.2f" % [moved, g, h_cg, a.pitch_deg])
	a.free()
	if moved > 0.3:
		return "parked aircraft drifted %.2f m" % moved
	if absf(g.y - 1.0) > 0.02 or absf(g.x) > 0.02 or absf(g.z) > 0.02:
		return "parked specific force should be (0,1,0) g, got %s" % g
	return ""


func test_takeoff() -> String:
	var a := _make()
	a.reset_to_spawn()
	var start := a.transform.origin
	a.cmd_throttle = 1.0
	var integ := [0.0]
	var rotate_x := NAN
	var lift_kt := NAN
	var lift_x := NAN
	var air_time := 0.0
	var max_dev := 0.0
	for i in 120 * 60:
		if a.airspeed_kt >= 55.0 and is_nan(rotate_x):
			rotate_x = a.transform.origin.x - start.x
		if not is_nan(rotate_x):
			_fly(a, 9.0, integ)
		# Keep the centreline with rudder / nose wheel like a pilot (right rudder at full power).
		var dz := a.transform.origin.z - start.z
		a.cmd_rudder = clampf(0.08 * (90.0 - a.heading_deg) + 0.05 * dz, -1.0, 1.0)
		if a.on_ground:
			max_dev = maxf(max_dev, absf(a.transform.origin.z - start.z))
			air_time = 0.0
		else:
			if air_time == 0.0:
				lift_kt = a.airspeed_kt
				lift_x = a.transform.origin.x - start.x
			air_time += DT
			if air_time > 3.0:
				break
		a.step(DT)
	var crashed := a.crashed
	print("MEASURE takeoff: rotate at 55 kt after %.0f m, lift-off %.1f kt after %.0f m, max lateral dev %.2f m" % [
		rotate_x, lift_kt, lift_x, max_dev])
	a.free()
	if crashed:
		return "crashed during takeoff"
	if is_nan(lift_kt):
		return "never lifted off"
	if lift_kt < 50.0 or lift_kt > 65.0:
		return "lift-off speed %.1f kt (expected ~55-62)" % lift_kt
	if lift_x > 450.0 or lift_x < 180.0:
		return "ground roll %.0f m (C172S POH ~290 m)" % lift_x
	if max_dev > 3.0:
		return "left the centreline by %.1f m" % max_dev
	return ""


func test_neutral_input_stays_on_runway() -> String:
	var a := _make()
	a.wind_world = Aircraft.wind_from(Aircraft.WIND_FROM_DEG, Aircraft.WIND_SPEED_KT)
	a.turbulence_enabled = true
	a.reset_to_spawn()
	var start := a.transform.origin
	a.cmd_throttle = 0.6
	for i in 120 * 20:
		a.step(DT)
		if a.airspeed_kt > 45.0:
			a.cmd_throttle = 0.0
	var dev := absf(a.transform.origin.z - start.z)
	var hdg := a.heading_deg
	var ok := a.on_ground and not a.crashed
	print("MEASURE neutral roll: %.0f m down the runway, lateral dev %.2f m, heading %.1f" % [
		a.transform.origin.x - start.x, dev, hdg])
	a.free()
	if not ok:
		return "aircraft left the ground or crashed with neutral input"
	if dev > AirportLayout.RUNWAY_WIDTH * 0.25 or absf(hdg - 90.0) > 5.0:
		return "drifted off the centreline: %.1f m, heading %.1f" % [dev, hdg]
	return ""


func test_climb_rate_vy() -> String:
	var a := _make(0.0)
	a.start_airborne(100.0, 74.0)
	a.cmd_throttle = 1.0
	var integ := [0.0]
	var pitch := 6.0
	var vs_sum := 0.0
	var ias_sum := 0.0
	var n := 0
	for i in 120 * 70:
		pitch = _speed_pitch(a, pitch, 74.0)
		_fly(a, pitch, integ)
		a.step(DT)
		if i > 120 * 40:
			vs_sum += a.vertical_speed_fpm
			ias_sum += a.airspeed_kt
			n += 1
	var vs := vs_sum / n
	var ias := ias_sum / n
	print("MEASURE climb: %.0f fpm at %.1f kt IAS, pitch %.1f deg, rpm %.0f, alt %.0f ft" % [vs, ias, a.pitch_deg, a.rpm, a.altitude_ft])
	a.free()
	if absf(ias - 74.0) > 3.0:
		return "pilot model failed to hold Vy (%.1f kt)" % ias
	if vs < 650.0 or vs > 850.0:
		return "Vy climb %.0f fpm (expected 700-800)" % vs
	return ""


func test_cruise_speed_75_percent() -> String:
	var a := _make(0.0)
	a.start_airborne(300.0, 105.0)
	a.cmd_throttle = 0.75
	var integ := [0.0]
	var alt0 := a.transform.origin.y
	for i in 120 * 150:
		var target := clampf((alt0 - a.transform.origin.y) * 0.1 - a.velocity.y * 0.5 + 1.0, -5.0, 10.0)
		_fly(a, target, integ)
		a.step(DT)
	var ias := a.airspeed_kt
	var tas := a.true_airspeed * KT
	var dalt := a.transform.origin.y - alt0
	print("MEASURE cruise 75%%: %.1f kt IAS / %.1f kt TAS, rpm %.0f, alt error %.1f m, pitch %.1f" % [ias, tas, a.rpm, dalt, a.pitch_deg])
	a.free()
	if absf(dalt) > 10.0:
		return "pilot model failed to hold altitude (%.1f m)" % dalt
	if ias < 108.0 or ias > 122.0:
		return "cruise %.1f kt (expected 110-120)" % ias
	return ""


func _stall_speed(notch: int) -> Array:
	var a := _make(0.0)
	a.start_airborne(600.0, 75.0)
	a.flaps_notch = notch
	a.cmd_throttle = 0.0
	var integ := [0.0]
	var alt0 := a.transform.origin.y
	var stall_kt := NAN
	var min_kt := 999.0
	var lost := 0.0
	for i in 120 * 90:
		# Hold altitude with ever more back pressure until the wing gives up.
		var target := clampf((alt0 - a.transform.origin.y) * 0.3 - a.velocity.y * 1.5 + 4.0, -5.0, 25.0)
		_fly(a, target, integ)
		a.step(DT)
		if a.flaps < notch / 3.0 - 0.01:
			alt0 = a.transform.origin.y
			continue
		min_kt = minf(min_kt, a.airspeed_kt)
		if is_nan(stall_kt) and a.aoa_deg > a.stall_aoa():
			stall_kt = a.airspeed_kt
		if not is_nan(stall_kt):
			lost = maxf(lost, alt0 - a.transform.origin.y)
	var finite := _finite(a)
	a.free()
	return [stall_kt, min_kt, lost, finite]


func test_stall_speeds() -> String:
	var clean := _stall_speed(0)
	var full := _stall_speed(3)
	print("MEASURE stall: clean %.1f kt (min %.1f, alt lost %.0f m), flaps 30 %.1f kt (min %.1f, alt lost %.0f m)" % [
		clean[0], clean[1], clean[2], full[0], full[1], full[2]])
	if not clean[3] or not full[3]:
		return "NaN during stall"
	if is_nan(clean[0]) or absf(float(clean[0]) - 48.0) > 3.0:
		return "clean stall %.1f kt (expected ~48)" % clean[0]
	if is_nan(full[0]) or absf(float(full[0]) - 42.0) > 3.0:
		return "full-flap stall %.1f kt (expected ~42)" % full[0]
	if float(clean[2]) < 5.0:
		return "the stall should cost some altitude (lost %.1f m)" % clean[2]
	return ""


func test_glide_ratio() -> String:
	var a := _make(0.0)
	a.start_airborne(800.0, 68.0)
	a.cmd_throttle = 0.0
	var integ := [0.0]
	var pitch := -3.0
	var p0 := Vector3.ZERO
	for i in 120 * 100:
		pitch = _speed_pitch(a, pitch, 68.0)
		_fly(a, pitch, integ)
		a.step(DT)
		if i == 120 * 40:
			p0 = a.transform.origin
	var d := a.transform.origin - p0
	var ratio := Vector2(d.x, d.z).length() / -d.y
	print("MEASURE glide: %.1f : 1 at %.1f kt, %.0f fpm, rpm %.0f" % [ratio, a.airspeed_kt, a.vertical_speed_fpm, a.rpm])
	a.free()
	if ratio < 8.0 or ratio > 10.5:
		return "glide ratio %.1f (expected ~9)" % ratio
	return ""


func test_hard_landing_crashes_soft_does_not() -> String:
	var results: Array[bool] = []
	for sink in [1.5, 6.0]:
		var a := _make(4.0)
		a.start_airborne(4.0 + 1.2 + 1.0, 60.0)
		a.transform.origin.y = 4.0 + 1.2 + 0.6
		a.velocity.y = -float(sink)
		a.cmd_throttle = 0.0
		var integ := [0.0]
		for i in 120 * 5:
			_fly(a, 4.0, integ)
			a.velocity.y = minf(a.velocity.y, -float(sink)) if not a.on_ground and not a.crashed else a.velocity.y
			a.step(DT)
		results.append(a.crashed)
		print("MEASURE landing at %.1f m/s sink: crashed=%s (%s), on_ground=%s" % [sink, a.crashed, a.crash_reason, a.on_ground])
		a.free()
	if results[0]:
		return "a 300 fpm touchdown must not crash"
	if not results[1]:
		return "a 1200 fpm touchdown must crash"
	return ""


func test_terrain_impact_crashes() -> String:
	var a := _make(0.0)
	a.start_airborne(60.0, 100.0)
	a.cmd_throttle = 0.75
	var integ := [0.0]
	for i in 120 * 30:
		_fly(a, -25.0, integ)
		a.step(DT)
		if a.crashed:
			break
	var ok := a.crashed
	print("MEASURE dive into ground: crashed=%s (%s)" % [a.crashed, a.crash_reason])
	a.free()
	return "" if ok else "diving into the ground did not crash"


func test_no_nan_with_wild_inputs_and_deterministic() -> String:
	var r1 := _wild_run()
	var r2 := _wild_run()
	if not r1[1]:
		return "non-finite state with wild inputs"
	if r1[0] != r2[0]:
		return "not deterministic: %s vs %s" % [r1[0], r2[0]]
	return ""


func _wild_run() -> Array:
	var a := _make(0.0)
	a.turbulence_enabled = true
	a.start_airborne(1500.0, 100.0)
	var ok := true
	for i in 120 * 60:
		var t := i * DT
		a.cmd_elevator = sin(t * 1.3) * 1.0
		a.cmd_aileron = sin(t * 2.1 + 1.0)
		a.cmd_rudder = sin(t * 0.7 + 2.0)
		a.cmd_throttle = 0.5 + 0.5 * sin(t * 0.3)
		a.flaps_notch = int(t / 10.0) % 4
		a.step(DT)
		if not _finite(a):
			ok = false
			break
	var pos := a.transform.origin
	a.free()
	return [pos, ok]


func test_specific_force_in_pull_up() -> String:
	var a := _make(0.0)
	a.start_airborne(800.0, 100.0)
	a.cmd_throttle = 0.7
	var max_g := 0.0
	for i in 120 * 3:
		a.cmd_elevator = 0.35 if i > 60 else 0.0
		a.step(DT)
		max_g = maxf(max_g, a.accel_body_g.y)
	print("MEASURE pull-up: peak %.2f g" % max_g)
	a.free()
	if max_g < 1.8:
		return "pull-up should load the seat (> 1.8 g), got %.2f" % max_g
	return ""


func test_same_result_at_60_and_120_hz() -> String:
	var a := _make(0.0)
	var b := _make(0.0)
	a.start_airborne(500.0, 90.0)
	b.start_airborne(500.0, 90.0)
	for x: Aircraft in [a, b]:
		x.cmd_throttle = 0.8
		x.cmd_elevator = 0.2
		x.cmd_aileron = 0.3
	for i in 60 * 10:
		a.step(1.0 / 60.0)
		b.step(1.0 / 120.0)
		b.step(1.0 / 120.0)
	var d := a.transform.origin.distance_to(b.transform.origin)
	a.free()
	b.free()
	return "" if d < 1e-3 else "60 Hz and 120 Hz ticks diverge by %.4f m" % d


func test_controls_axis_mapping() -> String:
	var script: GDScript = load("res://scripts/input/controls.gd")
	var c: Node = script.new()
	var b: Object = script.get_script_constant_map()["AxisBinding"].new()
	b.set("target", "throttle")
	b.set("in_min", 1.0)
	b.set("in_max", -1.0)
	b.set("deadzone", 0.0)
	var idle: float = c.call("_map", b, 1.0)
	var full: float = c.call("_map", b, -1.0)
	b.set("target", "roll")
	b.set("in_min", -1.0)
	b.set("in_max", 1.0)
	b.set("deadzone", 0.1)
	var centre: float = c.call("_map", b, 0.05)
	var right: float = c.call("_map", b, 1.0)
	b.set("invert", true)
	var inv: float = c.call("_map", b, 1.0)
	c.free()
	if not (is_zero_approx(idle) and is_equal_approx(full, 1.0)):
		return "pedal range mapping wrong: %f %f" % [idle, full]
	if not (is_zero_approx(centre) and is_equal_approx(right, 1.0) and is_equal_approx(inv, -1.0)):
		return "deadzone / invert wrong: %f %f %f" % [centre, right, inv]
	return ""
