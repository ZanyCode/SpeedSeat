extends Node
## Controls autoload: config file, joystick / wheel mapping through software joypads fed
## with real Input events (Input.parse_input_event), keyboard + idle joypad, unplugging.

const DEV := 7          ## virtual device id, well away from real devices


func _ctl() -> Node:
	return get_node("/root/Controls")


## Wait until a newly connected device's axes count as movements.
func _connect(dev: int, joy_name: String) -> void:
	_ctl().connect_virtual_joypad(dev, joy_name)
	await _settle()
	await get_tree().create_timer(_ctl().CONNECT_SETTLE_MS / 1000.0 + 0.05).timeout


func _hold_key(kc: Key, secs: float) -> void:
	_key(kc, true)
	await get_tree().create_timer(secs).timeout
	await _settle()


func _settle(frames := 3) -> void:
	for i in frames:
		await get_tree().process_frame
		await get_tree().physics_frame


func _axis(dev: int, ax: int, v: float) -> void:
	var e := InputEventJoypadMotion.new()
	e.device = dev
	e.axis = ax as JoyAxis
	e.axis_value = v
	Input.parse_input_event(e)


func _button(dev: int, b: int, down: bool) -> void:
	var e := InputEventJoypadButton.new()
	e.device = dev
	e.button_index = b as JoyButton
	e.pressed = down
	Input.parse_input_event(e)


func _key(kc: Key, down: bool) -> void:
	var e := InputEventKey.new()
	e.keycode = kc
	e.physical_keycode = kc
	e.pressed = down
	Input.parse_input_event(e)


## Move an axis "for real": first sample is a reference, the second one a movement.
func _move(dev: int, ax: int, v: float) -> void:
	_axis(dev, ax, 0.0 if absf(v) > 0.5 else 0.9)
	await _settle(2)
	_axis(dev, ax, v)
	await _settle(2)


func _use(cfg_text: String) -> String:
	var cfg := ConfigFile.new()
	var err := cfg.parse(cfg_text)
	if err != OK:
		return "config does not parse (%d)" % err
	_ctl()._apply_config(cfg)
	return ""


func _cleanup() -> void:
	var c := _ctl()
	c.disconnect_virtual_joypad(DEV)
	c.disconnect_virtual_joypad(DEV + 1)
	c.load_config()
	c.set_throttle(0.0)
	await _settle(2)


func _near(a: float, b: float, tol := 0.02) -> bool:
	return absf(a - b) <= tol


# ------------------------------------------------------------------------------ tests ---

func test_default_config_file_created_and_documented() -> String:
	var c := _ctl()
	var path: String = c.CONFIG_PATH
	var backup := FileAccess.get_file_as_string(path) if FileAccess.file_exists(path) else ""
	DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	c.load_config()
	var created := FileAccess.file_exists(path)
	var text := FileAccess.get_file_as_string(path)
	if backup != "":
		var f := FileAccess.open(path, FileAccess.WRITE)
		f.store_string(backup)
		f.close()
		c.load_config()
	if not created:
		return "controls.cfg not created"
	if text != c.DEFAULT_CONFIG:
		return "created file differs from DEFAULT_CONFIG"
	var cfg := ConfigFile.new()
	if cfg.parse(text) != OK:
		return "default config does not parse"
	for sec in ["general", "keyboard", "buttons", "axis_roll", "axis_pitch", "axis_rudder"]:
		if not cfg.has_section(sec):
			return "default config misses [%s]" % sec
	var comments := 0
	for line in text.split("\n"):
		if line.strip_edges().begins_with(";"):
			comments += 1
	if comments < 40:
		return "default config has only %d comment lines" % comments
	# Every key name must resolve (an unknown one would silently unbind an action).
	for action in cfg.get_section_keys("keyboard"):
		for kname in str(cfg.get_value("keyboard", action)).split(",", false):
			if OS.find_keycode_from_string(kname.strip_edges()) == KEY_NONE:
				return "unknown key '%s' for %s" % [kname, action]
	return ""


func test_example_wheel_section_uncommented() -> String:
	var c := _ctl()
	var text: String = c.DEFAULT_CONFIG
	var out := PackedStringArray()
	var in_example := false
	for line in text.split("\n"):
		if line.begins_with("; ---- Example: Logitech G29"):
			in_example = true
		if in_example and line.begins_with(";[") or in_example and line.begins_with(";target") \
				or in_example and line.begins_with(";device") or in_example and line.begins_with(";axis") \
				or in_example and line.begins_with(";range") or in_example and line.begins_with(";deadzone") \
				or in_example and line.begins_with(";expo") or in_example and line.begins_with(";sensitivity"):
			line = line.substr(1)
		out.append(line)
	var err := _use("\n".join(out))
	if err != "":
		return err
	var summary: PackedStringArray = c.binding_summary()
	var g29 := 0
	for l in summary:
		if l.contains("'G29'"):
			g29 += 1
	if g29 != 5:
		await _cleanup()
		return "expected 5 G29 axis bindings, got %d:\n%s" % [g29, "\n".join(summary)]
	# A G29: wheel half right -> roll, gas pedal (rests +1) fully pressed -> full throttle,
	# brake pedal half -> ~half brake, clutch pressed -> full right rudder.
	await _connect(DEV, "Logitech G29 Driving Force Racing Wheel")
	await _move(DEV, 0, 0.5)
	var roll: float = c.axis("roll")
	_axis(DEV, 2, 1.0)
	await _settle()
	_axis(DEV, 2, -1.0)
	await _settle()
	var thr: float = c.axis("throttle")
	_axis(DEV, 3, 1.0)
	await _settle()
	_axis(DEV, 3, 0.0)
	await _settle()
	var br: float = c.axis("brake")
	_axis(DEV, 1, 1.0)
	await _settle()
	_axis(DEV, 1, -1.0)
	await _settle()
	var yaw: float = c.axis("yaw")
	_axis(DEV, 1, 1.0)
	await _settle()
	var yaw_released: float = c.axis("yaw")
	# A second, unrelated stick must not be driven by the G29 sections.
	await _connect(DEV + 1, "Thrustmaster T.16000M")
	_axis(DEV + 1, 3, 0.0)
	await _settle()
	_axis(DEV + 1, 3, 0.5)
	await _settle()
	var lines := "\n".join(c.binding_summary())
	await _cleanup()
	if not (roll > 0.4 and roll < 0.55):
		return "G29 wheel half right -> roll %.2f" % roll
	if not _near(thr, 1.0):
		return "G29 gas fully pressed -> throttle %.2f" % thr
	if not (br > 0.4 and br < 0.55):
		return "G29 brake half -> brake %.2f" % br
	if not _near(yaw, 1.0):
		return "G29 clutch pressed -> yaw %.2f (wheel-rudder or clutch-rudder section)" % yaw
	if absf(yaw_released) > 0.05:
		return "G29 clutch released -> yaw %.2f, expected centre" % yaw_released
	if lines.is_empty():
		return "no binding summary"
	return ""


func test_generic_stick_mapping() -> String:
	var c := _ctl()
	c.load_config()
	await _connect(DEV, "Generic USB Joystick")
	await _move(DEV, 1, -1.0)                 # stick fully forward
	var pitch_fwd: float = c.axis("pitch")
	_axis(DEV, 1, 0.03)                       # inside the deadzone
	await _settle()
	var pitch_dz: float = c.axis("pitch")
	await _move(DEV, 0, 0.5)                  # half right, expo 0.3
	var roll_half: float = c.axis("roll")
	_axis(DEV, 0, 1.0)
	await _settle()
	var roll_full: float = c.axis("roll")
	await _move(DEV, 2, -1.0)                 # throttle lever forward
	var thr_full: float = c.axis("throttle")
	_axis(DEV, 2, 1.0)
	await _settle()
	var thr_idle: float = c.axis("throttle")
	_axis(DEV, 2, 0.0)
	await _settle()
	var thr_mid: float = c.axis("throttle")
	await _cleanup()
	if not _near(pitch_fwd, -1.0):
		return "stick forward should be pitch -1 (nose down), got %.2f" % pitch_fwd
	if absf(pitch_dz) > 0.001:
		return "deadzone: raw 0.03 gave pitch %.3f" % pitch_dz
	# deadzone 0.04, expo 0.3: m = 0.46/0.96 = 0.479 -> 0.7*0.479 + 0.3*0.479^3 = 0.368
	if not _near(roll_half, 0.368):
		return "roll half deflection with expo: %.3f != 0.368" % roll_half
	if not _near(roll_full, 1.0):
		return "roll full deflection %.2f" % roll_full
	if not (_near(thr_full, 1.0) and _near(thr_idle, 0.0) and _near(thr_mid, 0.5)):
		return "throttle lever mapping (range [1,-1]) full %.2f idle %.2f mid %.2f" % [thr_full, thr_idle, thr_mid]
	return ""


func test_invert_and_pedal_range() -> String:
	var c := _ctl()
	var err := _use("""
[axis_p]
target = "pitch"
axis = 1
invert = true
deadzone = 0.0
[axis_brake]
target = "brake"
device = "Pedals"
axis = 4
range = [1.0, -1.0]
deadzone = 0.05
""")
	if err != "":
		return err
	await _connect(DEV, "Some Stick")
	await _connect(DEV + 1, "Acme Pedals")
	await _move(DEV, 1, -0.5)
	var p: float = c.axis("pitch")
	_axis(DEV + 1, 4, 1.0)          # resting pedal
	await _settle()
	_axis(DEV + 1, 4, 0.0)          # half pressed
	await _settle()
	var b_half: float = c.axis("brake")
	_axis(DEV + 1, 4, 1.0)          # released again
	await _settle()
	var b_rel: float = c.axis("brake")
	# Same axis number on the stick must not drive the brake (device filter).
	_axis(DEV, 4, 0.0)
	await _settle()
	_axis(DEV, 4, -1.0)
	await _settle()
	var b_other: float = c.axis("brake")
	await _cleanup()
	if not _near(p, 0.5):
		return "inverted pitch: raw -0.5 -> %.2f, expected +0.5" % p
	# t = 0.5, deadzone 0.05: (0.5 - 0.05) / 0.95 = 0.474
	if not _near(b_half, 0.474):
		return "pedal half pressed -> brake %.3f, expected 0.474" % b_half
	if absf(b_rel) > 0.001:
		return "released pedal -> brake %.3f" % b_rel
	if absf(b_other) > 0.001:
		return "device filter: stick axis 4 drove the brake (%.2f)" % b_other
	return ""


func test_buttons_and_keyboard_with_idle_joypad() -> String:
	var c := _ctl()
	c.load_config()
	# An idle stick that rests off-centre (badly calibrated) must not take over, even when
	# the driver reports the resting position only after the device appeared.
	c.connect_virtual_joypad(DEV, "Generic USB Joystick")
	await _settle()
	_axis(DEV, 1, 0.3)
	_axis(DEV, 0, -0.2)
	await get_tree().create_timer(c.CONNECT_SETTLE_MS / 1000.0 + 0.1).timeout
	await _settle(4)
	var idle_pitch: float = c.axis("pitch")
	await _hold_key(KEY_W, 0.6)
	var kb_pitch: float = c.axis("pitch")
	_key(KEY_W, false)
	await get_tree().create_timer(0.5).timeout
	await _settle()
	var after_pitch: float = c.axis("pitch")
	# keyboard throttle works while the joystick is connected
	_key(KEY_SHIFT, true)
	await get_tree().create_timer(0.5).timeout
	_key(KEY_SHIFT, false)
	await _settle()
	var thr: float = c.axis("throttle")
	# buttons: 3 = flaps_down (one shot), 0 = brake (hold)
	c.pressed("flaps_down")
	_button(DEV, 3, true)
	await _settle()
	_button(DEV, 3, false)
	await _settle()
	var flaps_pressed: bool = c.pressed("flaps_down")
	var flaps_again: bool = c.pressed("flaps_down")
	_button(DEV, 0, true)
	await _settle()
	var br_held: float = c.axis("brake")
	_button(DEV, 0, false)
	await _settle()
	var br_rel: float = c.axis("brake")
	var info: Array = c.joypad_info()
	await _cleanup()
	if absf(idle_pitch) > 0.001:
		return "idle off-centre joystick drives pitch (%.2f)" % idle_pitch
	if kb_pitch > -0.9:
		return "W with an idle joystick connected: pitch %.2f" % kb_pitch
	if absf(after_pitch) > 0.001:
		return "pitch after releasing W: %.2f" % after_pitch
	if thr < 0.15:
		return "Shift throttle with a joystick connected: %.2f" % thr
	if not flaps_pressed or flaps_again:
		return "button 3 should give exactly one flaps_down (%s, %s)" % [flaps_pressed, flaps_again]
	if not (_near(br_held, 1.0) and _near(br_rel, 0.0)):
		return "button 0 brake held %.2f released %.2f" % [br_held, br_rel]
	if info.size() < 1 or str(info[info.size() - 1]["name"]) != "Generic USB Joystick":
		return "joypad_info does not list the device: %s" % [info]
	return ""


func test_unplug_mid_flight() -> String:
	var c := _ctl()
	c.load_config()
	await _connect(DEV, "Generic USB Joystick")
	await _move(DEV, 1, 0.8)        # pulling
	await _move(DEV, 2, -0.6)       # throttle 80 %
	_button(DEV, 0, true)           # brake held while unplugging
	await _settle()
	var pitch_before: float = c.axis("pitch")
	var thr_before: float = c.axis("throttle")
	c.disconnect_virtual_joypad(DEV)
	await _settle()
	var pitch_after: float = c.axis("pitch")
	var thr_after: float = c.axis("throttle")
	var br_after: float = c.axis("brake")
	await _hold_key(KEY_S, 0.6)
	var kb: float = c.axis("pitch")
	_key(KEY_S, false)
	await get_tree().create_timer(0.5).timeout
	# plug back in (same id), resting somewhere: must not jump until moved
	c.connect_virtual_joypad(DEV, "Generic USB Joystick")
	_axis(DEV, 1, -0.7)
	await get_tree().create_timer(c.CONNECT_SETTLE_MS / 1000.0 + 0.1).timeout
	await _settle(4)
	var replug: float = c.axis("pitch")
	await _cleanup()
	if pitch_before < 0.5:
		return "joystick pull not seen (%.2f)" % pitch_before
	if absf(pitch_after) > 0.001:
		return "pitch after unplug %.2f, expected centre" % pitch_after
	if not _near(thr_after, thr_before):
		return "throttle should hold on unplug (%.2f -> %.2f)" % [thr_before, thr_after]
	if br_after > 0.001:
		return "brake stuck after unplug (%.2f)" % br_after
	if kb < 0.5:
		return "keyboard after unplug: pitch %.2f" % kb
	if absf(replug) > 0.001:
		return "re-plugged idle joystick jumped pitch to %.2f" % replug
	return ""


# ------------------------------------------------------- Thrustmaster T150 profile ---

const T150 := "Thrustmaster T150RS"


## Connect a T150 whose pedals rest at `rest` (reported during the settle window).
func _connect_t150(rest := 1.0) -> void:
	var c := _ctl()
	c.load_config()
	c.connect_virtual_joypad(DEV, T150)
	await _settle()
	_axis(DEV, 0, 0.0)
	_axis(DEV, 1, rest)
	_axis(DEV, 2, rest)
	await get_tree().create_timer(c.CONNECT_SETTLE_MS / 1000.0 + 0.1).timeout
	await _settle()


func _hold_button(b: int, secs: float) -> void:
	_button(DEV, b, true)
	await get_tree().create_timer(secs).timeout
	await _settle()
	_button(DEV, b, false)
	await _settle()


func test_t150_name_patterns() -> String:
	var c := _ctl()
	for n in ["Thrustmaster T150RS", "T150 Racing Wheel", "Thrustmaster T150 Pro", "THRUSTMASTER TMX Racing Wheel", "Thrustmaster 150 wheel"]:
		if not c.spec_matches_name("T150|Thrustmaster+150|TMX", n):
			return "T150 pattern should match '%s'" % n
	for n in ["Logitech G29 Driving Force Racing Wheel", "Thrustmaster T300RS", "Generic USB Joystick"]:
		if c.spec_matches_name("T150|Thrustmaster+150|TMX", n):
			return "T150 pattern must not match '%s'" % n
	return ""


func test_t150_profile_pedals_wheel_paddles() -> String:
	var c := _ctl()
	await _connect_t150(1.0)
	var idle_pitch: float = c.axis("pitch")
	var auto_rudder: bool = c.auto_rudder_active()
	# brake pedal fully pressed (+1 -> -1): pull, nose up
	_axis(DEV, 2, 0.0)
	await _settle()
	_axis(DEV, 2, -1.0)
	await _settle()
	var pull: float = c.axis("pitch")
	var thr_after_brake: float = c.axis("throttle")   # generic "any" throttle on axis 2 must not apply
	_axis(DEV, 2, 1.0)
	await _settle()
	var released: float = c.axis("pitch")
	# gas pedal half pressed: push, nose down, softened by the expo
	_axis(DEV, 1, 0.0)
	await _settle()
	var push_half: float = c.axis("pitch")
	_axis(DEV, 1, -1.0)
	await _settle()
	var push_full: float = c.axis("pitch")
	_axis(DEV, 1, 1.0)
	await _settle()
	# wheel a bit to the right
	_axis(DEV, 0, 0.1)
	await _settle()
	_axis(DEV, 0, 0.2)
	await _settle()
	var roll: float = c.axis("roll")
	var yaw: float = c.axis("yaw")
	# paddles: right = throttle up, left = down (hold)
	c.set_throttle(0.0)
	await _hold_button(0, 0.6)
	var thr_up: float = c.axis("throttle")
	await _hold_button(1, 0.3)
	var thr_down: float = c.axis("throttle")
	# D-pad down = flaps down, Cross = wheel brakes, the generic any:3 (flaps_down) is ignored
	c.pressed("flaps_down")
	c.pressed("toggle_hud")
	_button(DEV, 12, true)
	await _settle()
	_button(DEV, 12, false)
	var flaps: bool = c.pressed("flaps_down")
	_button(DEV, 3, true)
	await _settle()
	_button(DEV, 3, false)
	await _settle()
	var flaps_generic: bool = c.pressed("flaps_down")
	var park: bool = c.pressed("parking_brake")
	_button(DEV, 2, true)
	await _settle()
	var br: float = c.axis("brake")
	_button(DEV, 2, false)
	await _cleanup()
	if absf(idle_pitch) > 0.001:
		return "resting pedals give pitch %.2f" % idle_pitch
	if not auto_rudder:
		return "auto rudder should be active with a T150 (no rudder axis)"
	if not _near(pull, 1.0):
		return "brake pedal fully pressed -> pitch %.2f, expected +1 (pull)" % pull
	if thr_after_brake > 0.001:
		return "brake pedal drove the generic throttle (%.2f)" % thr_after_brake
	if absf(released) > 0.001:
		return "pedals released -> pitch %.2f" % released
	if not (push_half < -0.2 and push_half > -0.45):
		return "gas half pressed -> pitch %.2f, expected about -0.3 (push, expo)" % push_half
	if not _near(push_full, -1.0):
		return "gas fully pressed -> pitch %.2f" % push_full
	# c 0.2, dz 0.01, expo 0.3, sensitivity 2.5 -> 0.341
	if not _near(roll, 0.341):
		return "wheel 0.2 -> roll %.3f, expected 0.341" % roll
	if absf(yaw) > 0.001:
		return "the wheel must not be bound to yaw (auto rudder does it), got %.2f" % yaw
	if thr_up < 0.15:
		return "right paddle should raise the throttle (%.2f)" % thr_up
	if not (thr_down < thr_up - 0.05):
		return "left paddle should lower the throttle (%.2f -> %.2f)" % [thr_up, thr_down]
	if not flaps:
		return "D-pad down should give flaps_down"
	if flaps_generic:
		return "generic any:3 flaps_down must not apply to the T150"
	if not park:
		return "Square (3) should toggle the parking brake"
	if not _near(br, 1.0):
		return "Cross (2) should hold the wheel brakes (%.2f)" % br
	return ""


func test_t150_pedals_resting_at_minus_one() -> String:
	var c := _ctl()
	await _connect_t150(-1.0)
	_axis(DEV, 2, -0.5)
	await _settle()
	_axis(DEV, 2, 1.0)
	await _settle()
	var pull: float = c.axis("pitch")
	_axis(DEV, 2, -1.0)
	await _settle()
	var rel: float = c.axis("pitch")
	await _cleanup()
	if not _near(pull, 1.0) or absf(rel) > 0.001:
		return "auto pedal range with rest -1: pressed %.2f released %.2f" % [pull, rel]
	return ""


func test_auto_rudder_only_without_rudder_axis() -> String:
	var c := _ctl()
	c.load_config()
	await _settle()
	var none: bool = c.auto_rudder_active()
	await _connect(DEV, "Generic USB Joystick")
	var stick: bool = c.auto_rudder_active()
	c.disconnect_virtual_joypad(DEV)
	await _connect(DEV, T150)
	var wheel: bool = c.auto_rudder_active()
	await _cleanup()
	if none or stick or not wheel:
		return "auto rudder: no joypad %s (want false), stick with rudder %s (false), T150 %s (true)" % [none, stick, wheel]
	return ""


func test_auto_rudder_coordinates_and_steers() -> String:
	var res := []
	for auto in [false, true]:
		var a := Aircraft.new()
		a.use_controls = false
		a.turbulence_enabled = false
		a.wind_world = Vector3.ZERO
		a.start_airborne(600.0, 100.0)
		var max_slip := 0.0
		for i in 120 * 20:
			var tgt := 30.0 if i < 120 * 10 else -30.0
			var p := -(a.transform.basis.transposed() * a.angular_velocity).z
			var roll_in := clampf(0.04 * (tgt - a.roll_deg) - 0.3 * p, -1, 1)
			var q := (a.transform.basis.transposed() * a.angular_velocity).x
			a.cmd_aileron = roll_in
			a.cmd_elevator = clampf(0.08 * (3.0 - a.pitch_deg) - 0.5 * q, -1, 1)
			a.cmd_rudder = a.auto_rudder(roll_in) if auto else 0.0
			a.step(1.0 / 120.0)
			if i > 240:
				max_slip = maxf(max_slip, absf(a.sideslip_deg))
		res.append(max_slip)
		a.free()
	var g := Aircraft.new()
	g.flat_ground_height = 0.0
	g.reset_to_spawn()
	var steer: float = g.auto_rudder(0.5)
	g.free()
	print("MEASURE auto rudder: max slip in 30 deg reversals %.1f deg without, %.1f deg with" % [res[0], res[1]])
	if res[1] > 2.0 or res[1] > res[0] * 0.4:
		return "auto rudder should keep the slip small: %.1f (without %.1f)" % [res[1], res[0]]
	if not _near(steer, 0.5):
		return "on the ground the wheel should steer the nose wheel 1:1, got %.2f" % steer
	return ""


# ------------------------------------------------------------- binding wizard ---

func _feed(cap: Object, samples: Dictionary, t: int) -> void:
	cap.call("feed", samples, t)


func test_wizard_detects_pedal_and_ignores_jitter() -> String:
	var Ctl: GDScript = _ctl().get_script()
	var cap: Object = Ctl.AxisCapture.new()
	var t := 0
	# rest: wheel 0.02, gas +1, brake +1; then 1 s of jitter (< 0.3) on every axis
	for i in 60:
		var j := 0.12 * sin(i * 1.7)
		_feed(cap, {"7:0": 0.02 + j, "7:1": 1.0 - absf(j), "7:2": 1.0, "8:0": j}, t)
		t += 16
	if cap.get("done"):
		return "jitter below 0.3 ended the capture"
	# brake pedal pressed to -1 over 0.3 s and held
	for i in 20:
		_feed(cap, {"7:0": 0.03, "7:1": 1.0, "7:2": 1.0 - 2.0 * minf(i / 18.0, 1.0), "8:0": 0.05}, t)
		t += 16
	for i in 40:
		_feed(cap, {"7:0": 0.03, "7:1": 1.0, "7:2": -1.0, "8:0": 0.05}, t)
		t += 16
	var r: Dictionary = cap.call("result")
	if r.is_empty():
		return "pedal press not detected"
	if r["joy"] != 7 or r["axis"] != 2 or not _near(r["rest"], 1.0) or not _near(r["peak"], -1.0):
		return "wrong detection %s" % [r]
	# a wheel turned right and released: ends when it comes back
	var cap2: Object = Ctl.AxisCapture.new()
	_feed(cap2, {"3:0": 0.0, "3:1": 0.5}, 0)
	for v in [0.1, 0.25, 0.4, 0.5, 0.3, 0.05]:
		t += 16
		_feed(cap2, {"3:0": v, "3:1": 0.5}, t)
	var r2: Dictionary = cap2.call("result")
	if r2.is_empty() or r2["axis"] != 0 or not _near(r2["peak"], 0.5):
		return "wheel turn not detected: %s" % [r2]
	return ""


func _backup_cfg() -> String:
	var path: String = _ctl().CONFIG_PATH
	return FileAccess.get_file_as_string(path) if FileAccess.file_exists(path) else ""


func _restore_cfg(text: String) -> void:
	var path: String = _ctl().CONFIG_PATH
	if text != "":
		var f := FileAccess.open(path, FileAccess.WRITE)
		f.store_string(text)
		f.close()
	_ctl().load_config()


func test_wizard_writes_cfg_and_overrides_profile() -> String:
	var c := _ctl()
	var backup := _backup_cfg()
	c.reset_to_defaults()
	# the user's brake pedal turned out to be axis 5, resting at +1
	c.wizard_bind_axis("pitch_pull", T150, 5, 1.0, -1.0)
	c.wizard_bind_button("flaps_down", T150, 4)      # 4 is toggle_hud in the profile
	var text := FileAccess.get_file_as_string(c.CONFIG_PATH)
	var cfg := ConfigFile.new()
	var perr := cfg.parse(text)
	var sec: String = "axis_wiz_pitch_pull_" + c._slug(T150)
	var ok_file: bool = perr == OK and text.contains(c.WIZARD_MARKER) and cfg.has_section(sec) \
		and int(cfg.get_value(sec, "axis", -1)) == 5 and str(cfg.get_value(sec, "device", "")) == T150 \
		and cfg.get_value(sec, "range") == [1.0, -1.0] and text.contains("[axis_t150_wheel]")
	await _connect_t150(1.0)
	_axis(DEV, 5, 1.0)
	await _settle()
	_axis(DEV, 5, 0.0)
	await _settle()
	_axis(DEV, 5, -1.0)
	await _settle()
	var pull5: float = c.axis("pitch")
	_axis(DEV, 5, 1.0)
	await _settle()
	_axis(DEV, 2, 0.0)
	await _settle()
	_axis(DEV, 2, -1.0)
	await _settle()
	var pull2: float = c.axis("pitch")
	c.pressed("flaps_down")
	c.pressed("toggle_hud")
	_button(DEV, 4, true)
	await _settle()
	_button(DEV, 4, false)
	var flaps: bool = c.pressed("flaps_down")
	var hud: bool = c.pressed("toggle_hud")
	c.disconnect_virtual_joypad(DEV)
	# a second bind of the same function replaces the first one
	c.wizard_bind_axis("pitch_pull", T150, 3, 1.0, -1.0)
	var cfg2 := ConfigFile.new()
	cfg2.load(c.CONFIG_PATH)
	var wiz_sections := 0
	for s in cfg2.get_sections():
		if s.begins_with("axis_wiz"):
			wiz_sections += 1
	c.reset_to_defaults()
	var after_reset := FileAccess.get_file_as_string(c.CONFIG_PATH)
	_restore_cfg(backup)
	await _cleanup()
	if not ok_file:
		return "wizard section not written correctly:\n" + text.substr(text.find(c.WIZARD_MARKER))
	if not _near(pull5, 1.0):
		return "wizard axis 5 should pull, got %.2f" % pull5
	if absf(pull2) > 0.001:
		return "profile brake axis 2 should be replaced by the wizard binding, got pitch %.2f" % pull2
	if not flaps or hud:
		return "button 4 should now be flaps_down only (flaps %s, hud %s)" % [flaps, hud]
	if wiz_sections != 1:
		return "rebinding should replace the wizard section (%d sections)" % wiz_sections
	if after_reset != c.DEFAULT_CONFIG:
		return "Reset to defaults should restore the default file"
	return ""


func test_old_config_gets_t150_profile() -> String:
	var c := _ctl()
	var backup := _backup_cfg()
	var f := FileAccess.open(c.CONFIG_PATH, FileAccess.WRITE)
	f.store_string("; my old file\n[general]\nkeyboard_axis_rate = 3.0\n\n[keyboard]\npitch_down = \"W\"\n")
	f.close()
	c.load_config()
	var text := FileAccess.get_file_as_string(c.CONFIG_PATH)
	var rate: float = c.key_axis_rate
	var cfg := ConfigFile.new()
	cfg.load(c.CONFIG_PATH)
	var ver := int(cfg.get_value("general", "config_version", 0))
	var again := text
	c.load_config()      # must not append twice
	again = FileAccess.get_file_as_string(c.CONFIG_PATH)
	_restore_cfg(backup)
	if not (text.contains("; my old file") and text.contains("[axis_t150_wheel]") and text.contains("[buttons_t150]")):
		return "old file should keep its content and get the T150 profile:\n" + text
	if not is_equal_approx(rate, 3.0) or ver != c.CONFIG_VERSION:
		return "upgrade lost settings (rate %.1f, version %d)" % [rate, ver]
	if again != text:
		return "upgrade applied twice"
	return ""
