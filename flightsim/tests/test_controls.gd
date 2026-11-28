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
