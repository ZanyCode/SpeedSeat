extends Node
## Controls autoload: keyboard + any number of joysticks / wheels / pedals.
##
## Public API (ARCHITECTURE.md):
##   axis(name)     "pitch", "roll", "yaw" (-1..1, + = nose up / roll right / yaw right),
##                  "throttle", "brake" (0..1), plus "trim" (-1/0/+1 rate, + = nose up),
##                  "look_x", "look_y" (-1..1, cockpit free look / orbit camera)
##   pressed(name)  one-shot actions, consumed by the first caller:
##                  "flaps_down", "flaps_up", "camera_next", "reset", "pause",
##                  "toggle_hud", "parking_brake"
##   held(name)     true while a key / button bound to a hold action is down
##
## Bindings live in user://controls.cfg (Godot ConfigFile syntax, ';' starts a comment).
## The file is written with fully commented defaults on first start; delete it to get the
## defaults back. Several devices can be used at once: for every axis the source that was
## moved most recently wins (keyboard input always wins while a key is held).

signal bindings_reloaded

const CONFIG_PATH := "user://controls.cfg"
const CENTRED_AXES: Array[String] = ["pitch", "roll", "yaw", "look_x", "look_y"]
const UNIPOLAR_AXES: Array[String] = ["throttle", "brake"]
const ONE_SHOT_ACTIONS: Array[String] = [
	"flaps_down", "flaps_up", "camera_next", "reset", "pause", "toggle_hud", "parking_brake"]
const HOLD_ACTIONS: Array[String] = [
	"pitch_up", "pitch_down", "roll_left", "roll_right", "yaw_left", "yaw_right",
	"throttle_up", "throttle_down", "brake", "trim_up", "trim_down",
	"look_left", "look_right", "look_up", "look_down"]
## A pressed one-shot action that nobody consumes is dropped after this time.
const PENDING_TIMEOUT_MS := 1000
## A joystick axis counts as "moved" (and takes over) when it changes by more than this.
const MOVE_THRESHOLD := 0.04
## After a device appears its axes are only sampled as a reference for this long: drivers
## report the resting positions with a delay, which must not count as a movement.
const CONNECT_SETTLE_MS := 500

## One axis binding from the config file.
class AxisBinding:
	var target := ""           ## logical axis name
	var device := "any"        ## "any", "#<index>" or a substring of the joypad name
	var axis := 0
	var invert := false
	var deadzone := 0.05
	var expo := 0.0            ## 0 = linear, 1 = fully cubic
	var sensitivity := 1.0
	var in_min := -1.0         ## raw value that maps to the low end of the output
	var in_max := 1.0          ## raw value that maps to the high end of the output

## Keyboard ramp speeds (per second).
var key_axis_rate := 2.5
var key_axis_return := 3.5
var key_throttle_rate := 0.4

var _key_bindings := {}        ## action -> Array[int] physical keycodes
var _button_bindings := {}     ## action -> Array[String] "device:button"
var _axis_bindings: Array[AxisBinding] = []

var _keys_down := {}           ## physical keycode -> true
var _buttons_down := {}        ## "joy_id:button" -> true
var _pending := {}             ## action -> Time.get_ticks_msec() when pressed
var _values := {}              ## final logical axis values
var _kb := {"pitch": 0.0, "roll": 0.0, "yaw": 0.0}
var _throttle := 0.0
var _src_ref := {}             ## "binding_idx:joy_id" -> raw value at the last movement
var _src_moved: Array[String] = []   ## sources that have moved at least once
var _active_src := {}          ## logical axis -> source key of the last moved source ("kb" = keyboard)
## Software joypads (tests, tools): device -> name. Their axis values come from
## InputEventJoypadMotion events (Input.parse_input_event), their buttons from
## InputEventJoypadButton events, exactly like a real device's events.
var _virtual_joys := {}
var _virtual_axes := {}        ## "device:axis" -> raw value
var _joy_seen_at := {}         ## device -> Time.get_ticks_msec() when it (re)appeared


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for n in CENTRED_AXES + UNIPOLAR_AXES:
		_values[n] = 0.0
	_values["trim"] = 0.0
	load_config()
	Input.joy_connection_changed.connect(_on_joy_connection_changed)


# ----------------------------------------------------------------- public API ---

func axis(axis_name: String) -> float:
	return float(_values.get(axis_name, 0.0))


func pressed(action: String) -> bool:
	if not _pending.has(action):
		return false
	var t: int = _pending[action]
	_pending.erase(action)
	return Time.get_ticks_msec() - t <= PENDING_TIMEOUT_MS


func held(action: String) -> bool:
	for kc: int in _key_bindings.get(action, []):
		if _keys_down.has(kc):
			return true
	for spec: String in _button_bindings.get(action, []):
		for joy in connected_joypads():
			var parts := spec.split(":")
			if parts.size() == 2 and _device_matches(parts[0], joy) and _buttons_down.has("%d:%s" % [joy, parts[1].strip_edges()]):
				return true
	return false


## Set the (incremental) throttle, e.g. idle on reset.
func set_throttle(v: float) -> void:
	_throttle = clampf(v, 0.0, 1.0)
	_values["throttle"] = _throttle


## Real plus software joypads.
func connected_joypads() -> Array[int]:
	var out: Array[int] = Input.get_connected_joypads()
	for d: int in _virtual_joys:
		if not out.has(d):
			out.append(d)
	return out


## Register a software joypad (tests / tools); feed it with Input.parse_input_event().
func connect_virtual_joypad(device: int, joy_name: String) -> void:
	_virtual_joys[device] = joy_name
	_on_joy_connection_changed(device, true)


func disconnect_virtual_joypad(device: int) -> void:
	_virtual_joys.erase(device)
	for k: String in _virtual_axes.keys():
		if k.begins_with("%d:" % device):
			_virtual_axes.erase(k)
	_on_joy_connection_changed(device, false)


func _joy_axis(joy: int, ax: int) -> float:
	if _virtual_joys.has(joy):
		return float(_virtual_axes.get("%d:%d" % [joy, ax], 0.0))
	return Input.get_joy_axis(joy, ax as JoyAxis)


func _joy_name(joy: int) -> String:
	return str(_virtual_joys[joy]) if _virtual_joys.has(joy) else Input.get_joy_name(joy)


## Plugging a device in or out forgets its axis state: on unplug the logical axes fall
## back to the keyboard / centre (throttle keeps its last value), and a re-plugged device
## only takes over again once one of its axes is actually moved.
func _on_joy_connection_changed(device: int, _connected: bool) -> void:
	var suffix := ":%d" % device
	_joy_seen_at.erase(device)
	for k: String in _src_ref.keys():
		if k.ends_with(suffix):
			_src_ref.erase(k)
			_src_moved.erase(k)
	for ax: String in _active_src.keys():
		if str(_active_src[ax]).ends_with(suffix):
			_active_src.erase(ax)
	for k: String in _buttons_down.keys():
		if k.begins_with("%d:" % device):
			_buttons_down.erase(k)


func config_path_global() -> String:
	return ProjectSettings.globalize_path(CONFIG_PATH)


## Connected joypads with live raw values (for the Controls page).
func joypad_info() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for joy in connected_joypads():
		var axes := PackedFloat32Array()
		for i in 10:
			axes.append(_joy_axis(joy, i))
		var buttons := PackedInt32Array()
		for i in 32:
			if _buttons_down.has("%d:%d" % [joy, i]) or Input.is_joy_button_pressed(joy, i):
				buttons.append(i)
		out.append({"id": joy, "name": _joy_name(joy), "axes": axes, "buttons": buttons})
	return out


## Human-readable binding list for the Controls page.
func binding_summary() -> PackedStringArray:
	var lines := PackedStringArray()
	for action in _key_bindings:
		var names := PackedStringArray()
		for kc: int in _key_bindings[action]:
			names.append(OS.get_keycode_string(kc))
		var btn: Array = _button_bindings.get(action, [])
		var extra := "" if btn.is_empty() else "   buttons " + ", ".join(PackedStringArray(btn))
		lines.append("%-14s %s%s" % [action, ", ".join(names), extra])
	for action in _button_bindings:
		if not _key_bindings.has(action):
			lines.append("%-14s buttons %s" % [action, ", ".join(PackedStringArray(_button_bindings[action]))])
	for b in _axis_bindings:
		lines.append("%-14s axis %d on '%s'%s dz %.2f expo %.2f range %.2f..%.2f" % [
			b.target, b.axis, b.device, " inverted" if b.invert else "", b.deadzone, b.expo, b.in_min, b.in_max])
	return lines


# ------------------------------------------------------------------ input ---

func _input(event: InputEvent) -> void:
	if event is InputEventKey:
		var k := event as InputEventKey
		if k.echo:
			return
		var kc := k.physical_keycode if k.physical_keycode != KEY_NONE else k.keycode
		if k.pressed:
			_keys_down[kc] = true
			for action in ONE_SHOT_ACTIONS:
				if kc in _key_bindings.get(action, []):
					_pending[action] = Time.get_ticks_msec()
		else:
			_keys_down.erase(kc)
	elif event is InputEventJoypadMotion:
		var jm := event as InputEventJoypadMotion
		if _virtual_joys.has(jm.device):
			_virtual_axes["%d:%d" % [jm.device, jm.axis]] = jm.axis_value
	elif event is InputEventJoypadButton:
		var jb := event as InputEventJoypadButton
		var key := "%d:%d" % [jb.device, jb.button_index]
		if jb.pressed:
			_buttons_down[key] = true
			for action in ONE_SHOT_ACTIONS:
				for spec: String in _button_bindings.get(action, []):
					var parts := spec.split(":")
					if parts.size() == 2 and parts[1].strip_edges().to_int() == jb.button_index \
							and _device_matches(parts[0], jb.device):
						_pending[action] = Time.get_ticks_msec()
		else:
			_buttons_down.erase(key)


func _notification(what: int) -> void:
	# Losing the window focus would otherwise leave keys "stuck" down.
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_keys_down.clear()
		_buttons_down.clear()


func _physics_process(delta: float) -> void:
	_update_keyboard(delta)
	_update_joysticks()


func _update_keyboard(delta: float) -> void:
	var pairs := {"pitch": ["pitch_down", "pitch_up"], "roll": ["roll_left", "roll_right"],
		"yaw": ["yaw_left", "yaw_right"]}
	for ax: String in pairs:
		var target := 0.0
		if held(pairs[ax][0]):
			target -= 1.0
		if held(pairs[ax][1]):
			target += 1.0
		var cur: float = _kb[ax]
		# Deflect at key_axis_rate, centre (or reverse) at the faster key_axis_return.
		var deflecting := target != 0.0 and (cur == 0.0 or signf(target) == signf(cur))
		_kb[ax] = move_toward(cur, target, (key_axis_rate if deflecting else key_axis_return) * delta)
		if target != 0.0:
			_active_src[ax] = "kb"
		elif _active_src.get(ax, "") == "kb" and _kb[ax] == 0.0:
			_active_src.erase(ax)
	var dthr := 0.0
	if held("throttle_up"):
		dthr += 1.0
	if held("throttle_down"):
		dthr -= 1.0
	if dthr != 0.0:
		_throttle = clampf(_throttle + dthr * key_throttle_rate * delta, 0.0, 1.0)
		_active_src["throttle"] = "kb"
	var trim := 0.0
	if held("trim_up"):
		trim += 1.0
	if held("trim_down"):
		trim -= 1.0
	_values["trim"] = trim


func _update_joysticks() -> void:
	var joy_vals := {}          # source key -> mapped value
	var joys := connected_joypads()
	# Devices with bindings of their own (name / #index) ignore the "any" bindings, so a
	# wheel section never clashes with the generic joystick sections.
	var has_own := {}
	var now := Time.get_ticks_msec()
	for joy in joys:
		if not _joy_seen_at.has(joy):
			_joy_seen_at[joy] = now
		for b in _axis_bindings:
			if not _is_any(b.device) and _device_matches(b.device, joy):
				has_own[joy] = true
				break
	for bi in _axis_bindings.size():
		var b := _axis_bindings[bi]
		for joy in joys:
			if not _device_matches(b.device, joy) or (_is_any(b.device) and has_own.has(joy)):
				continue
			var raw := _joy_axis(joy, b.axis)
			var src := "%d:%d" % [bi, joy]
			if not _src_ref.has(src) or now - int(_joy_seen_at[joy]) < CONNECT_SETTLE_MS:
				_src_ref[src] = raw       # first samples: reference only, not a movement
			elif absf(raw - float(_src_ref[src])) > MOVE_THRESHOLD:
				_src_ref[src] = raw
				if not _src_moved.has(src):
					_src_moved.append(src)
				_active_src[b.target] = src   # the source moved last takes over
			if _src_moved.has(src):
				joy_vals[src] = _map(b, raw)
	# Combine: keyboard while a key is (or was just) deflecting, else the active joystick axis.
	for ax in CENTRED_AXES:
		var v := 0.0
		var src: String = _active_src.get(ax, "")
		if absf(float(_kb.get(ax, 0.0))) > 0.0001 or src == "kb":
			v = _kb.get(ax, 0.0)
		elif joy_vals.has(src):
			v = joy_vals[src]
		if ax == "look_x":
			v += (1.0 if held("look_right") else 0.0) - (1.0 if held("look_left") else 0.0)
		elif ax == "look_y":
			v += (1.0 if held("look_up") else 0.0) - (1.0 if held("look_down") else 0.0)
		_values[ax] = clampf(v, -1.0, 1.0)
	var tsrc: String = _active_src.get("throttle", "")
	if joy_vals.has(tsrc):
		_throttle = joy_vals[tsrc]
	_values["throttle"] = _throttle
	var br := 1.0 if held("brake") else 0.0
	var bsrc: String = _active_src.get("brake", "")
	if joy_vals.has(bsrc):
		br = maxf(br, joy_vals[bsrc])
	_values["brake"] = br


## Raw axis value -> logical value (range mapping, invert, deadzone, expo, sensitivity).
func _map(b: AxisBinding, raw: float) -> float:
	if b.invert:
		raw = -raw
	var span := b.in_max - b.in_min
	var t := clampf((raw - b.in_min) / span, 0.0, 1.0) if absf(span) > 1e-4 else 0.0
	if b.target in UNIPOLAR_AXES:
		var v := maxf(t - b.deadzone, 0.0) / maxf(1.0 - b.deadzone, 1e-4)
		v = (1.0 - b.expo) * v + b.expo * v * v * v
		return clampf(v * b.sensitivity, 0.0, 1.0)
	var c := t * 2.0 - 1.0
	var m := maxf(absf(c) - b.deadzone, 0.0) / maxf(1.0 - b.deadzone, 1e-4)
	m = (1.0 - b.expo) * m + b.expo * m * m * m
	return clampf(signf(c) * m * b.sensitivity, -1.0, 1.0)


func _is_any(spec: String) -> bool:
	spec = spec.strip_edges()
	return spec == "" or spec.to_lower() == "any"


## "any", "#2" (device index) or a case-insensitive substring of the joypad name.
func _device_matches(spec: String, joy: int) -> bool:
	spec = spec.strip_edges()
	if spec == "" or spec.to_lower() == "any":
		return true
	if spec.begins_with("#"):
		return spec.substr(1).to_int() == joy
	return _joy_name(joy).to_lower().contains(spec.to_lower())


# ------------------------------------------------------------------ config ---

## (Re)load user://controls.cfg, writing the commented defaults first if it is missing.
func load_config() -> void:
	if not FileAccess.file_exists(CONFIG_PATH):
		var f := FileAccess.open(CONFIG_PATH, FileAccess.WRITE)
		if f:
			f.store_string(DEFAULT_CONFIG)
			f.close()
	var cfg := ConfigFile.new()
	var err := cfg.load(CONFIG_PATH)
	if err != OK:
		push_warning("Controls: %s is invalid (error %d), using defaults" % [CONFIG_PATH, err])
		cfg = ConfigFile.new()
		cfg.parse(DEFAULT_CONFIG)
	_apply_config(cfg)
	bindings_reloaded.emit()


func _apply_config(cfg: ConfigFile) -> void:
	key_axis_rate = float(cfg.get_value("general", "keyboard_axis_rate", 2.5))
	key_axis_return = float(cfg.get_value("general", "keyboard_axis_return", 3.5))
	key_throttle_rate = float(cfg.get_value("general", "keyboard_throttle_rate", 0.4))
	_key_bindings.clear()
	_button_bindings.clear()
	_axis_bindings.clear()
	if cfg.has_section("keyboard"):
		for action in cfg.get_section_keys("keyboard"):
			var codes: Array[int] = []
			for kname in str(cfg.get_value("keyboard", action, "")).split(",", false):
				var kc := OS.find_keycode_from_string(kname.strip_edges())
				if kc != KEY_NONE:
					codes.append(kc)
				else:
					push_warning("Controls: unknown key '%s' for %s" % [kname, action])
			_key_bindings[action] = codes
	if cfg.has_section("buttons"):
		for action in cfg.get_section_keys("buttons"):
			var specs: Array[String] = []
			for spec in str(cfg.get_value("buttons", action, "")).split(",", false):
				if spec.contains(":"):
					specs.append(spec.strip_edges())
			_button_bindings[action] = specs
	for section in cfg.get_sections():
		if not section.begins_with("axis"):
			continue
		var b := AxisBinding.new()
		b.target = str(cfg.get_value(section, "target", ""))
		if not (b.target in CENTRED_AXES or b.target in UNIPOLAR_AXES):
			push_warning("Controls: [%s] has an unknown target '%s'" % [section, b.target])
			continue
		b.device = str(cfg.get_value(section, "device", "any"))
		b.axis = int(cfg.get_value(section, "axis", 0))
		b.invert = bool(cfg.get_value(section, "invert", false))
		b.deadzone = clampf(float(cfg.get_value(section, "deadzone", 0.05)), 0.0, 0.9)
		b.expo = clampf(float(cfg.get_value(section, "expo", 0.0)), 0.0, 1.0)
		b.sensitivity = float(cfg.get_value(section, "sensitivity", 1.0))
		var r: Variant = cfg.get_value(section, "range", [-1.0, 1.0])
		if r is Array and (r as Array).size() == 2:
			b.in_min = float(r[0])
			b.in_max = float(r[1])
		_axis_bindings.append(b)
	_src_ref.clear()
	_src_moved.clear()
	_active_src.clear()


const DEFAULT_CONFIG := """; SpeedSeat Flight - control bindings
; ====================================
; Edit this file while the game is closed (or use "Reload bindings" on the Controls page
; of the pause menu). Delete it to get these defaults back. ';' starts a comment.
; The Controls page (Esc -> Controls) lists every connected joystick / wheel with its
; name and live raw axis values, so you can find the axis and button numbers to put here.

[general]
; Keyboard axes ramp to full deflection at this rate (per second) and centre again
; at keyboard_axis_return when the key is released.
keyboard_axis_rate = 2.5
keyboard_axis_return = 3.5
; Throttle change per second while Shift/Ctrl (PageUp/PageDown) is held.
keyboard_throttle_rate = 0.4

[keyboard]
; action = comma separated key names (Godot names: W, Up, Shift, Ctrl, PageUp, Escape, ...).
; Keys are matched by their physical position (US layout names), so WASD also works on
; QWERTZ / AZERTY keyboards.
pitch_down = "W, Up"          ; stick forward: nose down
pitch_up = "S, Down"          ; stick back: nose up
roll_left = "A, Left"
roll_right = "D, Right"
yaw_left = "Q"
yaw_right = "E"
throttle_up = "Shift, PageUp"
throttle_down = "Ctrl, PageDown"
brake = "B"                   ; hold
trim_down = "Home"            ; elevator trim nose down (hold)
trim_up = "End"               ; elevator trim nose up (hold)
flaps_down = "F"              ; one notch (0/10/20/30 deg)
flaps_up = "V"
parking_brake = "P"
camera_next = "C"
reset = "R"
toggle_hud = "H"
pause = "Escape"
look_left = "Kp 4"            ; cockpit free look (the mouse works too)
look_right = "Kp 6"
look_up = "Kp 8"
look_down = "Kp 2"

[buttons]
; action = comma separated "device:button". device is "any", "#<index>" (the number on
; the Controls page) or part of the joypad name, e.g. "G29:4" or "T.16000M:0".
; Hold actions (brake, trim_*, look_*) and one-shot actions can both be bound.
brake = "any:0"               ; trigger
camera_next = "any:1"
flaps_up = "any:2"
flaps_down = "any:3"
trim_down = "any:4"
trim_up = "any:5"
pause = "any:6"
look_up = "any:11"            ; hat / d-pad
look_down = "any:12"
look_left = "any:13"
look_right = "any:14"

; Axis bindings: one section per binding, the section name must start with "axis" and be
; unique. Several bindings may drive the same target; the one moved last wins.
;   target      pitch | roll | yaw | throttle | brake | look_x | look_y
;   device      "any", "#<index>" or part of the joypad name. A device that has
;               bindings of its own (by name or #index) ignores all "any" bindings.
;   axis        axis number (see the Controls page)
;   invert      true / false
;   deadzone    0..0.9 (fraction of travel ignored around the centre / at the low end)
;   expo        0 = linear .. 1 = very soft around the centre
;   sensitivity output scale
;   range       [raw value for minimum, raw value for maximum]. For pitch/roll/yaw the
;               minimum is full left / nose down, for throttle and brake it is 0 %.
;               Pedals that rest at +1 and give -1 when pressed: range = [1.0, -1.0]

; ---- Generic joystick (stick, twist rudder, throttle lever) ----
[axis_roll]
target = "roll"
device = "any"
axis = 0
deadzone = 0.04
expo = 0.3

[axis_pitch]
target = "pitch"
device = "any"
axis = 1
invert = false          ; stick pushed forward reads -1 -> nose down
deadzone = 0.04
expo = 0.3

[axis_throttle_a]
target = "throttle"
device = "any"
axis = 2
range = [1.0, -1.0]     ; lever forward (raw -1) = full power
deadzone = 0.0

[axis_throttle_b]
target = "throttle"
device = "any"
axis = 3
range = [1.0, -1.0]
deadzone = 0.0

[axis_rudder]
target = "yaw"
device = "any"
axis = 5
deadzone = 0.08
expo = 0.2

; ---- Example: Logitech G29 / G920 wheel + pedals ----
; Remove the leading ';' of the lines below to use it. The generic "any" sections above
; then no longer apply to the wheel (it has its own bindings), so they don't clash; a
; joystick next to the wheel keeps using them. Axis numbers differ between drivers and
; operating systems - check them on the Controls page.
;[axis_g29_wheel]
;target = "roll"
;device = "G29"
;axis = 0
;deadzone = 0.0
;expo = 0.2
;
;[axis_g29_gas]
;target = "throttle"
;device = "G29"
;axis = 2
;range = [1.0, -1.0]    ; pedal rests at +1, fully pressed -1
;deadzone = 0.02
;
;[axis_g29_brake]
;target = "brake"
;device = "G29"
;axis = 3
;range = [1.0, -1.0]
;deadzone = 0.05
;
;; The wheel can steer the rudder / nose wheel as well (useful for taxiing):
;[axis_g29_wheel_rudder]
;target = "yaw"
;device = "G29"
;axis = 0
;sensitivity = 0.6
;
;; Or the clutch pedal as a (right-only) rudder: released = centre, pressed = full right.
;; range [3, -1] maps raw +1 (released) to the middle of the travel.
;[axis_g29_clutch_rudder]
;target = "yaw"
;device = "G29"
;axis = 1
;range = [3.0, -1.0]
;deadzone = 0.0
;
; G29 paddles for the flaps (add to the [buttons] section):
;   flaps_up = "G29:4"
;   flaps_down = "G29:5"
"""
