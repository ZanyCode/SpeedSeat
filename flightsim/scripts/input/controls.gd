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
##   auto_rudder_active()  true when a joypad without a rudder axis (a wheel) is in use:
##                  the aircraft then coordinates the rudder itself (see Aircraft)
##
## Bindings live in user://controls.cfg (Godot ConfigFile syntax, ';' starts a comment).
## The file is written with fully commented defaults on first start; delete it to get the
## defaults back. Several devices can be used at once: for every axis the source that was
## moved most recently wins (keyboard input always wins while a key is held).
##
## Pitch can also come from two pedals: "pitch_pull" (nose up) and "pitch_push" (nose
## down) are 0..1 axes combined into pitch = pull - push.
##
## Binding wizard (Controls page): begin_capture() -> poll capture_result() every frame ->
## wizard_bind_axis() / wizard_bind_button(). Wizard bindings are written to a managed
## block at the end of controls.cfg and override the other bindings of that device.

signal bindings_reloaded

const CONFIG_PATH := "user://controls.cfg"
const CONFIG_VERSION := 3
const CENTRED_AXES: Array[String] = ["pitch", "roll", "yaw", "look_x", "look_y"]
const UNIPOLAR_AXES: Array[String] = ["throttle", "brake", "pitch_pull", "pitch_push"]
const ONE_SHOT_ACTIONS: Array[String] = [
	"flaps_down", "flaps_up", "camera_next", "reset", "pause", "toggle_hud", "parking_brake",
	"elevator_centre"]
const HOLD_ACTIONS: Array[String] = [
	"pitch_up", "pitch_down", "roll_left", "roll_right", "yaw_left", "yaw_right",
	"throttle_up", "throttle_down", "brake", "trim_up", "trim_down",
	"look_left", "look_right", "look_up", "look_down", "elevator_up", "elevator_down"]
## A pressed one-shot action that nobody consumes is dropped after this time.
const PENDING_TIMEOUT_MS := 1000
## A joystick axis counts as "moved" (and takes over) when it changes by more than this.
const MOVE_THRESHOLD := 0.04
## After a device appears its axes are only sampled as a reference for this long: drivers
## report the resting positions with a delay, which must not count as a movement.
const CONNECT_SETTLE_MS := 500
## Axes sampled per joypad (Godot reports up to 10).
const MAX_AXES := 10
const WIZARD_MARKER := "; ==== Wizard bindings"
const WIZARD_HEADER := "; ==== Wizard bindings (Esc -> Controls -> Bind) ====\n; Written by the game: they replace the other bindings of the same function / axis /\n; button on that device. Edit or delete them freely (\"Reset to defaults\" removes them).\n"

## One axis binding from the config file.
class AxisBinding:
	var target := ""           ## logical axis name
	var device := "any"        ## "any", "#<index>" or name pattern (see _spec_matches_name)
	var axis := 0
	var invert := false
	var deadzone := 0.05
	var expo := 0.0            ## 0 = linear, 1 = fully cubic
	var sensitivity := 1.0
	var in_min := -1.0         ## raw value that maps to the low end of the output
	var in_max := 1.0          ## raw value that maps to the high end of the output
	var auto_range := false    ## pedal: rest end (+1 or -1, learned) -> 0, other end -> 1
	var wizard := false        ## written by the binding wizard (overrides others)


## One button binding.
class ButtonBinding:
	var action := ""
	var device := "any"
	var button := 0
	var wizard := false


## Detects the axis a user moves (binding wizard). Feed it raw samples ("joy:axis" ->
## value); the first samples are the resting values. The axis with the largest change
## beyond THRESHOLD wins; the capture ends once that axis has stopped growing for
## SETTLE_MS or went back towards its rest. Pure logic, used by tests directly.
class AxisCapture:
	const THRESHOLD := 0.3
	const SETTLE_MS := 500
	var rest := {}
	var peak := {}
	var hit := ""
	var done := false
	var _grow_ms := 0

	func feed(samples: Dictionary, now_ms: int) -> void:
		if done:
			return
		for k: String in samples:
			var v: float = samples[k]
			if not rest.has(k):
				rest[k] = v
				peak[k] = v
				continue
			if absf(v - float(rest[k])) > absf(float(peak[k]) - float(rest[k])) + 0.005:
				peak[k] = v
				if k == hit:
					_grow_ms = now_ms
		var best := ""
		var best_dev := THRESHOLD
		for k: String in peak:
			var dev := absf(float(peak[k]) - float(rest[k]))
			if dev > best_dev:
				best_dev = dev
				best = k
		if best == "":
			return
		if best != hit:
			hit = best
			_grow_ms = now_ms
		var cur: float = samples.get(hit, peak[hit])
		var back := absf(cur - float(rest[hit])) < 0.15
		if back or now_ms - _grow_ms >= SETTLE_MS:
			done = true

	## {"joy", "axis", "rest", "peak"} once done, else {}.
	func result() -> Dictionary:
		if not done:
			return {}
		var p := hit.split(":")
		return {"joy": p[0].to_int(), "axis": p[1].to_int(), "rest": rest[hit], "peak": peak[hit]}


## Keyboard ramp speeds (per second).
var key_axis_rate := 2.5
var key_axis_return := 3.5
var key_throttle_rate := 0.4
var auto_rudder_mode := "auto"     ## auto | on | off
## Sticky elevator (elevator_up / elevator_down buttons), full travel per second.
var sticky_rate := 0.15
var sticky_accel := 0.6
var sticky_max_rate := 1.0

var _key_bindings := {}        ## action -> Array[int] physical keycodes
var _buttons: Array[ButtonBinding] = []
var _axis_bindings: Array[AxisBinding] = []

var _keys_down := {}           ## physical keycode -> true
var _buttons_down := {}        ## "joy_id:button" -> true
var _pending := {}             ## action -> Time.get_ticks_msec() when pressed
var _values := {}              ## final logical axis values
var _kb := {"pitch": 0.0, "roll": 0.0, "yaw": 0.0}
var _throttle := 0.0
var _sticky := 0.0             ## sticky elevator position (-1..1, + = nose up)
var _sticky_hold := 0.0        ## seconds the current elevator button has been held
var _sticky_dir := 0
var _src_ref := {}             ## "binding_idx:joy_id" -> raw value at the last movement
var _src_moved: Array[String] = []   ## sources that have moved at least once
var _active_src := {}          ## logical axis -> source key of the last moved source ("kb" = keyboard)
var _active_seq := {}          ## logical axis -> move counter when it last took over
var _seq := 0
var _auto_rest := {}           ## source key -> learned resting end (+1 / -1) of a pedal
var _auto_rudder := false
## Software joypads (tests, tools): device -> name. Their axis values come from
## InputEventJoypadMotion events (Input.parse_input_event), their buttons from
## InputEventJoypadButton events, exactly like a real device's events.
var _virtual_joys := {}
var _virtual_axes := {}        ## "device:axis" -> raw value
var _joy_seen_at := {}         ## device -> Time.get_ticks_msec() when it (re)appeared

## Binding wizard capture state.
var _capture: AxisCapture = null
var _capture_buttons := false
var _capture_result := {}
var _capture_cancelled := false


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
	if _capture != null:
		return false
	for bb in _buttons:
		if bb.action != action:
			continue
		for joy in connected_joypads():
			if _button_applies(bb, joy) and _buttons_down.has("%d:%d" % [joy, bb.button]):
				return true
	return false


## True when the aircraft should coordinate the rudder itself: [general] auto_rudder is
## "on", or "auto" and a joypad is connected that has no rudder (yaw) axis.
func auto_rudder_active() -> bool:
	return _auto_rudder


## Sticky elevator position (-1..1, + = nose up), part of axis("pitch").
func sticky_elevator() -> float:
	return _sticky


## True when the sticky elevator is bound on a connected device or not centred (HUD).
func sticky_elevator_in_use() -> bool:
	if absf(_sticky) > 0.001:
		return true
	for bb in _buttons:
		if bb.action == "elevator_up" or bb.action == "elevator_down":
			for joy in connected_joypads():
				if _button_applies(bb, joy):
					return true
	return false


func centre_elevator() -> void:
	_sticky = 0.0
	_sticky_hold = 0.0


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


func joy_name(joy: int) -> String:
	return str(_virtual_joys[joy]) if _virtual_joys.has(joy) else Input.get_joy_name(joy)


## Name plus USB ids ("<name> vid_044f pid_b677"), what device patterns are matched against,
## so a pattern can also name a device by its ids when the OS reports no product name.
func joy_match_name(joy: int) -> String:
	var n := joy_name(joy)
	if _virtual_joys.has(joy):
		return n
	var info := Input.get_joy_info(joy)
	var vid: Variant = info.get("vendor_id")
	var pid: Variant = info.get("product_id")
	if vid != null and pid != null:
		n += " vid_%04x pid_%04x" % [int(str(vid)), int(str(pid))]
	return n


func _joy_axis(joy: int, ax: int) -> float:
	if _virtual_joys.has(joy):
		return float(_virtual_axes.get("%d:%d" % [joy, ax], 0.0))
	return Input.get_joy_axis(joy, ax as JoyAxis)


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
			_auto_rest.erase(k)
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
		for i in MAX_AXES:
			axes.append(_joy_axis(joy, i))
		var buttons := PackedInt32Array()
		for i in 32:
			if _buttons_down.has("%d:%d" % [joy, i]) or Input.is_joy_button_pressed(joy, i):
				buttons.append(i)
		out.append({"id": joy, "name": joy_name(joy), "axes": axes, "buttons": buttons})
	return out


## Human-readable binding list for the Controls page.
func binding_summary() -> PackedStringArray:
	var lines := PackedStringArray()
	for action in _key_bindings:
		var names := PackedStringArray()
		for kc: int in _key_bindings[action]:
			names.append(OS.get_keycode_string(kc))
		lines.append("%-14s %s" % [action, ", ".join(names)])
	for bb in _buttons:
		lines.append("%-14s button %d on '%s'%s" % [bb.action, bb.button, bb.device, " (wizard)" if bb.wizard else ""])
	for b in _axis_bindings:
		lines.append("%-14s axis %d on '%s'%s dz %.2f expo %.2f %s%s" % [
			b.target, b.axis, b.device, " inverted" if b.invert else "", b.deadzone, b.expo,
			"range auto" if b.auto_range else "range %.2f..%.2f" % [b.in_min, b.in_max],
			" (wizard)" if b.wizard else ""])
	return lines


## Short text of what drives `target` on the connected devices (binding wizard rows).
## kind "axis": axis bindings of that target; kind "button": keys + buttons of the action.
func binding_text(kind: String, target: String) -> String:
	var parts := PackedStringArray()
	var joys := connected_joypads()
	if kind == "button":
		for kc: int in _key_bindings.get(target, []):
			parts.append(OS.get_keycode_string(kc))
		for bb in _buttons:
			if bb.action != target:
				continue
			for joy in joys:
				if _button_applies(bb, joy):
					parts.append("%s btn %d" % [_short(joy_name(joy)), bb.button])
	else:
		for b in _axis_bindings:
			if b.target != target:
				continue
			for joy in joys:
				if _axis_applies(b, joy):
					parts.append("%s axis %d%s" % [_short(joy_name(joy)), b.axis, " inv" if b.invert else ""])
	return ", ".join(parts) if parts.size() > 0 else "-"


func _short(n: String) -> String:
	return n if n.length() <= 22 else n.substr(0, 21) + "…"


# ------------------------------------------------------------------ input ---

func _input(event: InputEvent) -> void:
	if event is InputEventKey:
		var k := event as InputEventKey
		if k.echo:
			return
		var kc := k.physical_keycode if k.physical_keycode != KEY_NONE else k.keycode
		if k.pressed:
			if _capture != null and kc == KEY_ESCAPE:
				cancel_capture()
				return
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
			if _capture != null:
				if _capture_buttons and _capture_result.is_empty():
					_capture_result = {"joy": jb.device, "button": int(jb.button_index)}
				return   # buttons don't trigger actions while binding
			for bb in _buttons:
				if bb.button == jb.button_index and bb.action in ONE_SHOT_ACTIONS \
						and _button_applies(bb, jb.device):
					_pending[bb.action] = Time.get_ticks_msec()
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
	_update_capture()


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
	_update_sticky(delta)
	var trim := 0.0
	if held("trim_up"):
		trim += 1.0
	if held("trim_down"):
		trim -= 1.0
	_values["trim"] = trim


func _update_sticky(delta: float) -> void:
	if pressed("elevator_centre"):
		centre_elevator()
	var dir := 0
	if held("elevator_up"):
		dir += 1
	if held("elevator_down"):
		dir -= 1
	if dir != _sticky_dir:
		_sticky_hold = 0.0
		_sticky_dir = dir
	if dir == 0:
		return
	_sticky_hold += delta
	var rate := minf(sticky_rate + sticky_accel * _sticky_hold, sticky_max_rate)
	_sticky = clampf(_sticky + dir * rate * delta, -1.0, 1.0)


## Joypads that have bindings of their own (by name / #index) ignore the "any" bindings.
func _own_axis_devices(joys: Array[int]) -> Dictionary:
	var own := {}
	for joy in joys:
		for b in _axis_bindings:
			if not _is_any(b.device) and _device_matches(b.device, joy):
				own[joy] = true
				break
	return own


func _axis_applies(b: AxisBinding, joy: int) -> bool:
	if not _device_matches(b.device, joy):
		return false
	if _is_any(b.device):
		for o in _axis_bindings:
			if not _is_any(o.device) and _device_matches(o.device, joy):
				return false
	return true


func _button_applies(bb: ButtonBinding, joy: int) -> bool:
	if not _device_matches(bb.device, joy):
		return false
	if _is_any(bb.device):
		for o in _buttons:
			if not _is_any(o.device) and _device_matches(o.device, joy):
				return false
	return true


func _update_joysticks() -> void:
	var joy_vals := {}          # source key -> mapped value
	var joys := connected_joypads()
	var has_own := _own_axis_devices(joys)
	var now := Time.get_ticks_msec()
	var yaw_axis := false
	for joy in joys:
		if not _joy_seen_at.has(joy):
			_joy_seen_at[joy] = now
	for bi in _axis_bindings.size():
		var b := _axis_bindings[bi]
		for joy in joys:
			if not _device_matches(b.device, joy) or (_is_any(b.device) and has_own.has(joy)):
				continue
			if b.target == "yaw":
				yaw_axis = true
			var raw := _joy_axis(joy, b.axis)
			var src := "%d:%d" % [bi, joy]
			var settling := now - int(_joy_seen_at[joy]) < CONNECT_SETTLE_MS
			if b.auto_range and not _auto_rest.has(src) and absf(raw) > (0.5 if settling else 0.9):
				_auto_rest[src] = signf(raw)
			if not _src_ref.has(src) or settling:
				_src_ref[src] = raw       # first samples: reference only, not a movement
			elif absf(raw - float(_src_ref[src])) > MOVE_THRESHOLD:
				_src_ref[src] = raw
				if not _src_moved.has(src):
					_src_moved.append(src)
				if _active_src.get(b.target, "") != src:
					_seq += 1
					_active_seq[b.target] = _seq
				_active_src[b.target] = src   # the source moved last takes over
			if _src_moved.has(src):
				joy_vals[src] = _map(b, raw, float(_auto_rest.get(src, 0.0)))
	match auto_rudder_mode:
		"on":
			_auto_rudder = true
		"off":
			_auto_rudder = false
		_:
			_auto_rudder = not joys.is_empty() and not yaw_axis
	# Pedal pitch: pull - push, unless a pitch axis moved after the pedals.
	var pedal_seq := maxi(int(_active_seq.get("pitch_pull", -1)) if joy_vals.has(_active_src.get("pitch_pull", "")) else -1,
		int(_active_seq.get("pitch_push", -1)) if joy_vals.has(_active_src.get("pitch_push", "")) else -1)
	var pedal_pitch := float(joy_vals.get(_active_src.get("pitch_pull", ""), 0.0)) \
		- float(joy_vals.get(_active_src.get("pitch_push", ""), 0.0))
	_values["pitch_pull"] = float(joy_vals.get(_active_src.get("pitch_pull", ""), 0.0))
	_values["pitch_push"] = float(joy_vals.get(_active_src.get("pitch_push", ""), 0.0))
	# Combine: keyboard while a key is (or was just) deflecting, else the active joystick axis.
	for ax in CENTRED_AXES:
		var v := 0.0
		var src: String = _active_src.get(ax, "")
		if absf(float(_kb.get(ax, 0.0))) > 0.0001 or src == "kb":
			v = _kb.get(ax, 0.0)
		elif ax == "pitch" and pedal_seq >= 0 and pedal_seq > int(_active_seq.get("pitch", -1) if joy_vals.has(src) else -1):
			v = pedal_pitch
		elif joy_vals.has(src):
			v = joy_vals[src]
		if ax == "pitch":
			v += _sticky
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
## `rest` is the learned resting end of an auto-range pedal (0 = not known yet).
func _map(b: AxisBinding, raw: float, rest := 0.0) -> float:
	if b.invert:
		raw = -raw
	var lo := b.in_min
	var hi := b.in_max
	if b.auto_range:
		if rest == 0.0:
			return 0.0
		lo = rest
		hi = -rest
	var span := hi - lo
	var t := clampf((raw - lo) / span, 0.0, 1.0) if absf(span) > 1e-4 else 0.0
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


## "any", "#2" (device index) or a name pattern (see _spec_matches_name).
const NOT_A_FLIGHT_DEVICE := "SpaceMouse|3Dconnexion|SpacePilot|SpaceNavigator"


func _device_matches(spec: String, joy: int) -> bool:
	spec = spec.strip_edges()
	if _is_any(spec):
		# Non-flight devices that also show up as joypads (3D mice for CAD, ...) never feed
		# the generic "any" bindings; bind them by name explicitly if really wanted.
		return not spec_matches_name(NOT_A_FLIGHT_DEVICE, joy_match_name(joy))
	if spec.begins_with("#"):
		return spec.substr(1).to_int() == joy
	return spec_matches_name(spec, joy_match_name(joy))


## Name pattern: case-insensitive substrings; "a|b" = a or b, "a+b" = a and b.
## Example: "T150|Thrustmaster+150" matches "Thrustmaster T150RS" and "T150 Racing Wheel".
static func spec_matches_name(spec: String, name: String) -> bool:
	var n := name.to_lower()
	for alt in spec.split("|", false):
		var all := true
		for part in alt.split("+", false):
			if not n.contains(part.strip_edges().to_lower()):
				all = false
				break
		if all and alt.strip_edges() != "":
			return true
	return false


# ------------------------------------------------------------- binding wizard ---

## Start listening for an axis movement (buttons = false) or a button press (true).
## Esc cancels. Poll capture_result().
func begin_capture(buttons: bool) -> void:
	_capture = AxisCapture.new()
	_capture_buttons = buttons
	_capture_result = {}
	_capture_cancelled = false


func cancel_capture() -> void:
	_capture = null
	_capture_result = {}
	_capture_cancelled = true


func is_capturing() -> bool:
	return _capture != null


## Consumes a "capture was cancelled" notice (Esc), for the Controls page.
func capture_cancelled() -> bool:
	var c := _capture_cancelled
	_capture_cancelled = false
	return c


## {} while waiting; then {"joy", "name", "axis", "rest", "peak"} or {"joy", "name", "button"}.
## The capture ends with the first result.
func capture_result() -> Dictionary:
	if _capture == null or _capture_result.is_empty():
		return {}
	var r := _capture_result.duplicate()
	r["name"] = joy_name(int(r["joy"]))
	_capture = null
	_capture_result = {}
	return r


func _update_capture() -> void:
	if _capture == null or _capture_buttons or not _capture_result.is_empty():
		return
	var samples := {}
	for joy in connected_joypads():
		for i in MAX_AXES:
			samples["%d:%d" % [joy, i]] = _joy_axis(joy, i)
	_capture.feed(samples, Time.get_ticks_msec())
	if _capture.done:
		_capture_result = _capture.result()


## Store an axis found by the capture for `target` on the device `device_name`.
## Unipolar targets map rest -> 0 and the pressed end -> 1; centred targets are inverted
## when the user's "positive" movement (right / pull / full) reads negative.
func wizard_bind_axis(target: String, device_name: String, axis_index: int, rest: float, peak: float) -> void:
	var w := _read_wizard_block()
	var cfg: ConfigFile = w[1]
	var slug := _slug(device_name)
	# One axis drives one function: drop earlier wizard bindings of this axis / target.
	for s in cfg.get_sections():
		if s.begins_with("axis_wiz") and str(cfg.get_value(s, "device", "")) == device_name \
				and (int(cfg.get_value(s, "axis", -1)) == axis_index or str(cfg.get_value(s, "target", "")) == target):
			cfg.erase_section(s)
	var old := _binding_for(target, device_name)
	var sec := "axis_wiz_%s_%s" % [target, slug]
	cfg.set_value(sec, "target", target)
	cfg.set_value(sec, "device", device_name)
	cfg.set_value(sec, "axis", axis_index)
	if target in UNIPOLAR_AXES:
		var pressed_end := 1.0 if peak > rest else -1.0
		cfg.set_value(sec, "range", [snappedf(rest, 0.01), pressed_end])
		cfg.set_value(sec, "deadzone", old.deadzone if old else 0.03)
		cfg.set_value(sec, "expo", old.expo if old else 0.0)
	else:
		cfg.set_value(sec, "invert", peak < rest)
		cfg.set_value(sec, "deadzone", old.deadzone if old else 0.04)
		cfg.set_value(sec, "expo", old.expo if old else 0.2)
	cfg.set_value(sec, "sensitivity", old.sensitivity if old else 1.0)
	_write_wizard_block(w[0], cfg)


## Store a button for `action` on the device `device_name`.
func wizard_bind_button(action: String, device_name: String, button: int) -> void:
	var w := _read_wizard_block()
	var cfg: ConfigFile = w[1]
	var sec := "buttons_wiz_%s" % _slug(device_name)
	cfg.set_value(sec, "device", device_name)
	for k in cfg.get_section_keys(sec) if cfg.has_section(sec) else PackedStringArray():
		if k != "device" and int(cfg.get_value(sec, k, -1)) == button:
			cfg.erase_section_key(sec, k)
	cfg.set_value(sec, action, button)
	_write_wizard_block(w[0], cfg)


## Overwrite controls.cfg with the defaults (removes wizard bindings) and reload.
func reset_to_defaults() -> void:
	var f := FileAccess.open(CONFIG_PATH, FileAccess.WRITE)
	if f:
		f.store_string(DEFAULT_CONFIG)
		f.close()
	load_config()


func _binding_for(target: String, device_name: String) -> AxisBinding:
	for b in _axis_bindings:
		if b.target == target and not _is_any(b.device) and not b.device.begins_with("#") \
				and spec_matches_name(b.device, device_name):
			return b
	for b in _axis_bindings:
		if b.target == target and _is_any(b.device):
			return b
	return null


func _slug(s: String) -> String:
	var out := ""
	for ch in s.to_lower():
		out += ch if (ch >= "a" and ch <= "z") or (ch >= "0" and ch <= "9") else "_"
	return out.substr(0, 40)


## [text before the wizard block, wizard block as ConfigFile]
func _read_wizard_block() -> Array:
	var text := FileAccess.get_file_as_string(CONFIG_PATH) if FileAccess.file_exists(CONFIG_PATH) else DEFAULT_CONFIG
	var head := text
	var cfg := ConfigFile.new()
	var i := text.find(WIZARD_MARKER)
	if i >= 0:
		head = text.substr(0, i)
		var nl := text.find("\n", i)
		cfg.parse(text.substr(nl + 1) if nl >= 0 else "")
	return [head, cfg]


func _write_wizard_block(head: String, cfg: ConfigFile) -> void:
	var f := FileAccess.open(CONFIG_PATH, FileAccess.WRITE)
	if f == null:
		push_warning("Controls: cannot write %s" % CONFIG_PATH)
		return
	f.store_string(head.strip_edges(false, true) + "\n\n" + WIZARD_HEADER + cfg.encode_to_text())
	f.close()
	load_config()


# ------------------------------------------------------------------ config ---

## (Re)load user://controls.cfg, writing the commented defaults first if it is missing.
## A file from an older version gets the new default sections appended (its own
## settings and comments are kept).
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
	elif int(cfg.get_value("general", "config_version", 1)) < CONFIG_VERSION:
		_upgrade_file(int(cfg.get_value("general", "config_version", 1)))
		cfg = ConfigFile.new()
		cfg.load(CONFIG_PATH)
	if err == OK and _migrate_t150_spec():
		cfg = ConfigFile.new()
		cfg.load(CONFIG_PATH)
	_apply_config(cfg)
	bindings_reloaded.emit()


## Fixes to the T150 profile found on the real wheel, applied in place to files written
## before them (only the exact old default lines, user edits stay). True if changed:
## - Windows may list the wheel only by its USB ids ("44F B677"): extended device pattern.
## - The paddles are button 0 = left, 1 = right (tested on the owner's T150); the owner wants
##   the left paddle = nose up, the right one = nose down.
const T150_FIXES := [
	['device = "T150|Thrustmaster+150|TMX"', 'device = "T150|Thrustmaster+150|TMX|44f+b677|44f+b67f"'],
	["elevator_up = 0         ; right paddle (+): nose up, sticky (hold)", "elevator_up = 0         ; left paddle (-): nose up, sticky (hold)"],
	["elevator_down = 1       ; left paddle (-): nose down, sticky (hold)", "elevator_down = 1       ; right paddle (+): nose down, sticky (hold)"],
	["elevator_up = 1         ; right paddle (+): nose up, sticky (hold)", "elevator_up = 0         ; left paddle (-): nose up, sticky (hold)"],
	["elevator_down = 0       ; left paddle (-): nose down, sticky (hold)", "elevator_down = 1       ; right paddle (+): nose down, sticky (hold)"],
]


func _migrate_t150_spec() -> bool:
	var text := FileAccess.get_file_as_string(CONFIG_PATH)
	var out := text
	for fx: Array in T150_FIXES:
		out = out.replace(fx[0], fx[1])
	if out == text:
		return false
	var f := FileAccess.open(CONFIG_PATH, FileAccess.WRITE)
	if f == null:
		return false
	f.store_string(out)
	f.close()
	return true


## Bring an older file up to date, keeping the user's own settings and comments:
## v1 gets the T150 profile appended; v2's T150 profile is replaced (when edited by the
## user, its sections are commented out and kept for reference).
func _upgrade_file(from_version: int) -> void:
	var w := _read_wizard_block()
	var head: String = w[0]
	var cfg: ConfigFile = w[1]
	var add := "\n; ---- Added by a newer SpeedSeat Flight version ----\n[general]\nconfig_version = %d\n" % CONFIG_VERSION
	if from_version < 2:
		add += "auto_rudder = \"auto\"\n"
	add += "sticky_elevator_rate = 0.15\nsticky_elevator_accel = 0.6\nsticky_elevator_max_rate = 1.0\n\n"
	if head.contains(T150_PROFILE_V2):
		head = head.replace(T150_PROFILE_V2, "")
	elif from_version >= 2:
		head = _comment_out_sections(head, ["axis_t150_", "buttons_t150"])
	head = _drop_version_lines(head)
	var f := FileAccess.open(CONFIG_PATH, FileAccess.WRITE)
	if f == null:
		return
	var block := "" if cfg.get_sections().is_empty() else "\n\n" + WIZARD_HEADER + cfg.encode_to_text()
	f.store_string(head.strip_edges(false, true) + "\n" + add + T150_PROFILE + block)
	f.close()


## Prefix every line of the sections whose name starts with one of `prefixes` with ';'.
func _comment_out_sections(text: String, prefixes: Array) -> String:
	var out := PackedStringArray()
	var inside := false
	for line in text.split("\n"):
		var t := line.strip_edges()
		if t.begins_with("[") and t.contains("]"):
			var sec := t.substr(1, t.find("]") - 1)
			inside = false
			for p: String in prefixes:
				if sec.begins_with(p):
					inside = true
			if inside:
				out.append("; (replaced by a newer default profile, kept for reference)")
		out.append(";" + line if inside and t != "" and not t.begins_with(";") else line)
	return "\n".join(out)


func _drop_version_lines(text: String) -> String:
	var out := PackedStringArray()
	for line in text.split("\n"):
		if not line.strip_edges().begins_with("config_version"):
			out.append(line)
	return "\n".join(out)


func _apply_config(cfg: ConfigFile) -> void:
	key_axis_rate = float(cfg.get_value("general", "keyboard_axis_rate", 2.5))
	key_axis_return = float(cfg.get_value("general", "keyboard_axis_return", 3.5))
	key_throttle_rate = float(cfg.get_value("general", "keyboard_throttle_rate", 0.4))
	auto_rudder_mode = str(cfg.get_value("general", "auto_rudder", "auto")).to_lower()
	sticky_rate = float(cfg.get_value("general", "sticky_elevator_rate", 0.15))
	sticky_accel = float(cfg.get_value("general", "sticky_elevator_accel", 0.6))
	sticky_max_rate = float(cfg.get_value("general", "sticky_elevator_max_rate", 1.0))
	_key_bindings.clear()
	_buttons.clear()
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
	for section in cfg.get_sections():
		if section == "buttons":
			# action = "device:button, device:button"
			for action in cfg.get_section_keys(section):
				for spec in str(cfg.get_value(section, action, "")).split(",", false):
					var cut := spec.rfind(":")
					if cut > 0:
						_add_button(action, spec.substr(0, cut).strip_edges(), spec.substr(cut + 1).strip_edges().to_int(), false)
		elif section.begins_with("buttons"):
			# per-device section: device = "...", action = button (or "b1, b2")
			var dev := str(cfg.get_value(section, "device", "any"))
			for action in cfg.get_section_keys(section):
				if action == "device":
					continue
				for btn in str(cfg.get_value(section, action, "")).split(",", false):
					_add_button(action, dev, btn.strip_edges().to_int(), section.begins_with("buttons_wiz"))
		elif section.begins_with("axis"):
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
			b.wizard = section.begins_with("axis_wiz")
			var r: Variant = cfg.get_value(section, "range", [-1.0, 1.0])
			if r is Array and (r as Array).size() == 2:
				b.in_min = float(r[0])
				b.in_max = float(r[1])
			elif str(r).to_lower() == "auto":
				b.auto_range = true
			_axis_bindings.append(b)
	_apply_wizard_overrides()
	_src_ref.clear()
	_src_moved.clear()
	_active_src.clear()
	_active_seq.clear()
	_auto_rest.clear()


func _add_button(action: String, device: String, button: int, wizard: bool) -> void:
	var bb := ButtonBinding.new()
	bb.action = action
	bb.device = device
	bb.button = button
	bb.wizard = wizard
	_buttons.append(bb)


## A wizard binding replaces, on its device, the other bindings of the same function and
## of the same axis / button.
func _apply_wizard_overrides() -> void:
	var keep: Array[AxisBinding] = []
	for b in _axis_bindings:
		var drop := false
		if not b.wizard and not b.device.begins_with("#"):
			for w in _axis_bindings:
				if w.wizard and (w.target == b.target or w.axis == b.axis) \
						and not _is_any(b.device) and spec_matches_name(b.device, w.device):
					drop = true
					break
		if not drop:
			keep.append(b)
	_axis_bindings = keep
	var keep_b: Array[ButtonBinding] = []
	for bb in _buttons:
		var drop := false
		if not bb.wizard and not bb.device.begins_with("#"):
			for w in _buttons:
				if w.wizard and (w.action == bb.action or w.button == bb.button) \
						and not _is_any(bb.device) and spec_matches_name(bb.device, w.device):
					drop = true
					break
		if not drop:
			keep_b.append(bb)
	_buttons = keep_b


## Device pattern of the T150 profile: names, or the USB ids for wheels that Windows lists
## without a product name (Godot then reports "44F B677"; see joy_match_name()).
const T150_SPEC := "T150|Thrustmaster+150|TMX|44f+b677|44f+b67f"

## Thrustmaster T150 / T150 Pro profile (active by default, only for those wheels).
const T150_PROFILE := """; ---- Thrustmaster T150 / T150 Pro / TMX-style wheel (active) ----
; Flying a Cessna with a racing wheel:
;   wheel           roll (ailerons); on the ground it also steers the nose wheel, in the
;                   air the rudder is coordinated automatically ([general] auto_rudder)
;   paddles         elevator, "sticky": hold the LEFT paddle (-, downshift) = nose UP,
;                   the RIGHT paddle (+, upshift) = nose DOWN. The longer you hold, the
;                   faster it moves; released, the elevator stays where it is (like trim).
;                   Cross centres it. Speeds: [general] sticky_elevator_*.
;   D-pad           left / right = rudder (hold, centres on release; adds to the
;                   automatic rudder and steers the nose wheel on the ground),
;                   up / down = flaps up / down
;   gas pedal       throttle (absolute: released = idle, floored = full power)
;   brake pedal     wheel brakes
;   buttons         see [buttons_t150] below
; The wheel is recognised by its name or, when Windows only reports the USB ids (Godot then
; names it e.g. "44F B677"), by Thrustmaster's vendor id 044f and product id b677 (T150) /
; b67f (TMX). The axis and button numbers below are a best guess for SDL3 on Windows with the pedals
; in "separate" mode (Thrustmaster Control Panel: "Combined pedals" OFF): wheel = axis 0,
; gas = axis 1 (Y), brake = axis 2 (Rz). Some driver versions report the brake on axis 5
; or the gas on axis 2. If something reacts wrongly, open Esc -> Controls, watch the
; live values while pressing each pedal / button, and use the "Bind" buttons there (or
; edit the numbers here). range = "auto" learns whether a pedal rests at +1 or -1.
[axis_t150_wheel]
target = "roll"
device = "T150|Thrustmaster+150|TMX|44f+b677|44f+b67f"
axis = 0
deadzone = 0.01
expo = 0.3
sensitivity = 2.5       ; full aileron at 40 % of the wheel travel (~180 deg at 900 deg)

[axis_t150_gas_throttle]
target = "throttle"
device = "T150|Thrustmaster+150|TMX|44f+b677|44f+b67f"
axis = 1
range = "auto"
deadzone = 0.02

[axis_t150_brake]
target = "brake"
device = "T150|Thrustmaster+150|TMX|44f+b677|44f+b67f"
axis = 2
range = "auto"
deadzone = 0.04

[buttons_t150]
; action = button number (several: "2, 5"). PS-style labels are a best guess; the
; Controls page shows the numbers of the buttons you press.
device = "T150|Thrustmaster+150|TMX|44f+b677|44f+b67f"
elevator_up = 0         ; left paddle (-): nose up, sticky (hold)
elevator_down = 1       ; right paddle (+): nose down, sticky (hold)
elevator_centre = 2     ; Cross: elevator back to neutral
parking_brake = 3       ; Square
toggle_hud = 4          ; Circle
camera_next = 5         ; Triangle
trim_down = 6           ; R2: trim nose down (hold)
trim_up = 7             ; L2: trim nose up (hold)
reset = 8               ; Share / Select
pause = 9               ; Options / Start: menu
flaps_up = 11           ; D-pad up
flaps_down = 12         ; D-pad down
yaw_left = 13           ; D-pad left: rudder left (hold)
yaw_right = 14          ; D-pad right: rudder right (hold)
"""

## Profile of config version 2 (pedals = pitch, paddles = throttle), replaced on upgrade.
const T150_PROFILE_V2 := """; ---- Thrustmaster T150 / T150 Pro / TMX-style wheel (active) ----
; Flying a Cessna with a racing wheel:
;   wheel          roll (ailerons); on the ground it also steers the nose wheel, in the
;                  air the rudder is coordinated automatically ([general] auto_rudder)
;   brake pedal    pull = nose up        gas pedal   push = nose down
;                  (both released = neutral; soft around neutral)
;   paddles        throttle up (right) / down (left), hold to keep moving
;   D-pad          up / down = flaps up / down, left / right = look left / right
;   buttons        see [buttons_t150] below
; The axis and button numbers below are a best guess for SDL3 on Windows with the pedals
; in "separate" mode (Thrustmaster Control Panel: "Combined pedals" OFF): wheel = axis 0,
; gas = axis 1 (Y), brake = axis 2 (Rz), clutch = axis 3. Some driver versions report
; the brake on axis 5 or the gas on axis 2. If something reacts wrongly, open
; Esc -> Controls, watch the live axis values while pressing each pedal, and use the
; "Bind" buttons there (or edit the numbers here). range = "auto" learns whether a pedal
; rests at +1 or -1 by itself.
[axis_t150_wheel]
target = "roll"
device = "T150|Thrustmaster+150|TMX"
axis = 0
deadzone = 0.01
expo = 0.3
sensitivity = 2.5       ; full aileron at 40 % of the wheel travel (~180 deg at 900 deg)

[axis_t150_brake_pull]
target = "pitch_pull"
device = "T150|Thrustmaster+150|TMX"
axis = 2
range = "auto"
deadzone = 0.04
expo = 0.5

[axis_t150_gas_push]
target = "pitch_push"
device = "T150|Thrustmaster+150|TMX"
axis = 1
range = "auto"
deadzone = 0.04
expo = 0.5

; T150 Pro (T3PA pedals with clutch): remove the ';' to use the clutch as an absolute
; throttle lever (pressed = full power). The paddles keep working as well.
;[axis_t150_clutch_throttle]
;target = "throttle"
;device = "T150|Thrustmaster+150|TMX"
;axis = 3
;range = "auto"
;deadzone = 0.02

[buttons_t150]
; action = button number (several: "2, 5"). PS-style labels are a best guess; the
; Controls page shows the numbers of the buttons you press.
device = "T150|Thrustmaster+150|TMX"
throttle_up = 0         ; right paddle
throttle_down = 1       ; left paddle
brake = 2               ; Cross: wheel brakes (hold)
parking_brake = 3       ; Square
camera_next = 5         ; Triangle
trim_up = 7             ; L2: trim nose up (hold)
trim_down = 6           ; R2: trim nose down (hold)
reset = 8               ; Share / Select
pause = 9               ; Options / Start: menu
toggle_hud = 4          ; Circle
flaps_up = 11           ; D-pad up
flaps_down = 12         ; D-pad down
look_left = 13          ; D-pad left
look_right = 14         ; D-pad right
"""

const DEFAULT_CONFIG := """; SpeedSeat Flight - control bindings
; ====================================
; Edit this file while the game is closed (or use "Reload bindings" on the Controls page
; of the pause menu). Delete it to get these defaults back. ';' starts a comment.
; The Controls page (Esc -> Controls) lists every connected joystick / wheel with its
; name and live raw axis values, and has a "Bind" button per function: move the axis or
; press the button and it is stored at the end of this file.

[general]
config_version = 3
; Keyboard axes ramp to full deflection at this rate (per second) and centre again
; at keyboard_axis_return when the key is released.
keyboard_axis_rate = 2.5
keyboard_axis_return = 3.5
; Throttle change per second while Shift/Ctrl (PageUp/PageDown, wheel paddles) is held.
keyboard_throttle_rate = 0.4
; Automatic rudder: "auto" = on while a joystick / wheel without a rudder axis is in use
; (wheel steers the nose wheel on the ground, rudder follows the ailerons and the slip in
; the air), "on" = always, "off" = never. Q / E still add rudder.
auto_rudder = "auto"
; Sticky elevator (buttons bound to elevator_up / elevator_down, e.g. wheel paddles):
; starts moving at sticky_elevator_rate (full travel per second), speeds up by
; sticky_elevator_accel per second of holding, up to sticky_elevator_max_rate.
sticky_elevator_rate = 0.15
sticky_elevator_accel = 0.6
sticky_elevator_max_rate = 1.0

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
; Generic joystick / gamepad buttons: action = comma separated "device:button". device is
; "any", "#<index>" (the number on the Controls page) or a name pattern (see below).
; Hold actions (brake, throttle_*, trim_*, look_*) and one-shot actions can both be bound.
; Per-device button sections look like [buttons_t150] further down.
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
;               | pitch_pull | pitch_push   (two pedals: pitch = pull - push)
; Buttons can also drive the elevator: elevator_up / elevator_down (hold, the elevator
; stays where it is when released) and elevator_centre.
;   device      "any", "#<index>" or a name pattern: case-insensitive part of the joypad
;               name, "a|b" = a or b, "a+b" = a and b. A device that has bindings of
;               its own (by name or #index) ignores all "any" bindings (axes and buttons).
;   axis        axis number (see the Controls page)
;   invert      true / false
;   deadzone    0..0.9 (fraction of travel ignored around the centre / at the low end)
;   expo        0 = linear .. 1 = very soft around the centre
;   sensitivity output scale
;   range       [raw value for minimum, raw value for maximum]. For pitch/roll/yaw the
;               minimum is full left / nose down, for throttle and brake it is 0 %.
;               Pedals that rest at +1 and give -1 when pressed: range = [1.0, -1.0];
;               range = "auto" learns the resting end of a pedal by itself.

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

""" + T150_PROFILE + """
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
