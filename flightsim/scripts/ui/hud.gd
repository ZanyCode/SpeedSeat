extends CanvasLayer
## Glass-style flight HUD, pause menu and Controls page. Everything is built from Control
## nodes in code (no image assets). Layout is designed for 1080p and scaled to the window.
##
##   bottom left   airspeed, altitude, vertical speed, heading
##   bottom right  throttle, RPM, flaps, trim, brakes
##   top centre    warnings (STALL, parking brake), crash message
##   top right     SpeedSeat telemetry indicator, camera view
##   top left      key help (H toggles the HUD, Esc opens the menu)
## In the cockpit view the two bottom panels would cover the instrument panel, so they are
## replaced by a compact one-line strip (top left) with IAS / ALT / VS / HDG / throttle.

const REF_HEIGHT := 1080.0
const C_PANEL := Color(0.04, 0.07, 0.11, 0.62)
const C_BORDER := Color(1.0, 1.0, 1.0, 0.10)
const C_TEXT := Color(0.93, 0.96, 1.0)
const C_DIM := Color(0.62, 0.70, 0.80)
const C_ACCENT := Color(0.35, 0.85, 1.0)
const C_GOOD := Color(0.40, 0.90, 0.55)
const C_WARN := Color(1.0, 0.72, 0.25)
const C_BAD := Color(1.0, 0.30, 0.28)
const HELP := "W/S pitch   A/D roll   Q/E rudder   Shift/Ctrl throttle   F/V flaps\nB brake   P parking brake   Home/End trim   C camera   R reset   H HUD   Esc menu"
## Shown instead while a Thrustmaster T150 (default wheel profile) is connected.
const HELP_WHEEL := "Wheel ailerons   Paddles elevator: left up, right down (stays, Cross = centre)   D-pad L/R rudder\nD-pad up/down flaps   Gas throttle   Brake pedal brakes   Square parking brake   Esc menu"
const WHEEL_SPEC := "T150|Thrustmaster+150|TMX|44f+b677|44f+b67f"   ## = Controls.T150_SPEC

var _aircraft: Node
var _root: Control           ## scaled container of the flight HUD
var _menu_root: Control      ## scaled container of the pause menu / controls page
var _hud_visible := true

var _v_ias: Label
var _v_alt: Label
var _v_vs: Label
var _v_hdg: Label
var _v_rpm: Label
var _v_flaps: Label
var _v_brake: Label
var _thr_bar: _Bar
var _trim_bar: _Bar
var _elev_bar: _Bar          ## sticky (paddle) elevator position, shown only when in use
var _flap_bar: _Bar
var _warn_box: HBoxContainer
var _w_stall: Label
var _w_park: Label
var _w_ap: Label
var _crash_panel: PanelContainer
var _crash_reason: Label
var _telem_dot: Label
var _telem_on_prev := -1   # -1 = unknown; theme overrides are only touched on change (they are expensive)
var _vs_warn_prev := -1
var _telem_text: Label
var _view_text: Label
var _flight_panel: PanelContainer
var _engine_panel: PanelContainer
var _compact: PanelContainer
var _compact_text: Label
var _cockpit_mode := -1      # -1 = unknown, 0 = full HUD, 1 = compact cockpit strip

var _menu_panel: PanelContainer
var _controls_panel: PanelContainer
var _controls_text: Label
var _controls_bind: Label
var _bind_status: Label
var _bind_current: Array[Label] = []
var _bind_buttons: Array[Button] = []
var _bind_row := -1

## Binding wizard rows: [kind, target, name, what to do].
const BIND_ROWS := [
	["axis", "roll", "Roll (ailerons)", "turn the wheel / move the stick to the RIGHT"],
	["axis", "pitch", "Pitch (stick)", "PULL the stick back (nose up)"],
	["axis", "pitch_pull", "Pitch up pedal", "press the pedal fully, then release"],
	["axis", "pitch_push", "Pitch down pedal", "press the pedal fully, then release"],
	["axis", "yaw", "Rudder", "push the RIGHT rudder pedal / twist the stick right"],
	["axis", "throttle", "Throttle lever", "move it to FULL power"],
	["axis", "brake", "Brake axis", "press the brake fully, then release"],
	["button", "elevator_up", "Elevator up, sticky (hold)", "press the button (e.g. left paddle)"],
	["button", "elevator_down", "Elevator down, sticky (hold)", "press the button (e.g. right paddle)"],
	["button", "elevator_centre", "Centre elevator", "press the button"],
	["button", "yaw_left", "Rudder left (hold)", "press the button (e.g. D-pad left)"],
	["button", "yaw_right", "Rudder right (hold)", "press the button (e.g. D-pad right)"],
	["button", "throttle_up", "Throttle up (hold)", "press the button"],
	["button", "throttle_down", "Throttle down (hold)", "press the button"],
	["button", "flaps_down", "Flaps down", "press the button"],
	["button", "flaps_up", "Flaps up", "press the button"],
	["button", "brake", "Wheel brakes (hold)", "press the button"],
	["button", "parking_brake", "Parking brake", "press the button"],
	["button", "trim_up", "Trim nose up (hold)", "press the button"],
	["button", "trim_down", "Trim nose down (hold)", "press the button"],
	["button", "camera_next", "Next camera", "press the button"],
	["button", "reset", "Reset aircraft", "press the button"],
	["button", "pause", "Menu / pause", "press the button"],
	["button", "toggle_hud", "Toggle HUD", "press the button"],
]
var _font_mono: SystemFont
var _blink := 0.0


## Minimal horizontal bar gauge (fill 0..1, or centred -1..1).
class _Bar extends Control:
	var value := 0.0
	var centred := false
	var color := Color(0.35, 0.85, 1.0)

	func _draw() -> void:
		var r := Rect2(Vector2.ZERO, size)
		draw_rect(r, Color(1, 1, 1, 0.10))
		if centred:
			var mid := size.x * 0.5
			var w := clampf(value, -1.0, 1.0) * mid
			draw_rect(Rect2(mid + minf(w, 0.0), 0.0, absf(w), size.y), color)
			draw_rect(Rect2(mid - 1.0, -2.0, 2.0, size.y + 4.0), Color(1, 1, 1, 0.6))
		else:
			draw_rect(Rect2(0.0, 0.0, size.x * clampf(value, 0.0, 1.0), size.y), color)


func _ready() -> void:
	layer = 10
	process_mode = Node.PROCESS_MODE_ALWAYS
	_font_mono = SystemFont.new()
	_font_mono.font_names = PackedStringArray(["DejaVu Sans Mono", "Consolas", "Menlo", "Courier New", "monospace"])
	_build_hud()
	_build_menu()
	get_viewport().size_changed.connect(_on_resize)
	_on_resize()


func _get_aircraft() -> Node:
	if (_aircraft == null or not is_instance_valid(_aircraft)) and get_parent() != null:
		_aircraft = get_parent().get_node_or_null("Aircraft")
	return _aircraft


func _on_resize() -> void:
	var vs := get_viewport().get_visible_rect().size
	var s := maxf(vs.y / REF_HEIGHT, 0.5)
	for r in [_root, _menu_root]:
		var c := r as Control
		c.scale = Vector2(s, s)
		c.size = vs / s


# ------------------------------------------------------------------- building ---

func _panel_style(alpha_mul := 1.0) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(C_PANEL.r, C_PANEL.g, C_PANEL.b, C_PANEL.a * alpha_mul)
	sb.border_color = C_BORDER
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 18
	sb.content_margin_right = 18
	sb.content_margin_top = 12
	sb.content_margin_bottom = 12
	sb.shadow_color = Color(0, 0, 0, 0.25)
	sb.shadow_size = 6
	return sb


func _label(text: String, font_size: int, color := C_TEXT, mono := false) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", font_size)
	l.add_theme_color_override("font_color", color)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.5))
	l.add_theme_constant_override("shadow_offset_x", 1)
	l.add_theme_constant_override("shadow_offset_y", 1)
	if mono:
		l.add_theme_font_override("font", _font_mono)
	return l


func _panel(parent: Control) -> PanelContainer:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", _panel_style())
	p.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(p)
	return p


## A caption + big value tile; returns the value label.
func _tile(parent: Container, caption: String, unit: String, min_w: float) -> Label:
	var box := VBoxContainer.new()
	box.custom_minimum_size = Vector2(min_w, 0)
	box.add_theme_constant_override("separation", -4)
	parent.add_child(box)
	var cap := HBoxContainer.new()
	cap.add_child(_label(caption, 15, C_DIM))
	var spacer := Control.new()
	spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	cap.add_child(spacer)
	cap.add_child(_label(unit, 15, C_DIM))
	box.add_child(cap)
	var v := _label("---", 40, C_TEXT, true)
	v.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	box.add_child(v)
	return v


func _bar_row(parent: Container, caption: String, centred: bool) -> _Bar:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	parent.add_child(row)
	var cap := _label(caption, 15, C_DIM)
	cap.custom_minimum_size = Vector2(62, 0)
	row.add_child(cap)
	var bar := _Bar.new()
	bar.centred = centred
	bar.custom_minimum_size = Vector2(170, 8)
	bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	row.add_child(bar)
	return bar


func _build_hud() -> void:
	_root = Control.new()
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)

	# ---- flight data (bottom left)
	var fl := _panel(_root)
	_flight_panel = fl
	fl.anchor_top = 1.0
	fl.anchor_bottom = 1.0
	fl.offset_left = 28
	fl.offset_top = -150
	fl.offset_bottom = -44
	fl.grow_vertical = Control.GROW_DIRECTION_BEGIN
	var fh := HBoxContainer.new()
	fh.add_theme_constant_override("separation", 28)
	fl.add_child(fh)
	_v_ias = _tile(fh, "AIRSPEED", "KT", 120)
	_v_alt = _tile(fh, "ALTITUDE", "FT", 150)
	_v_vs = _tile(fh, "VERT SPEED", "FPM", 150)
	_v_hdg = _tile(fh, "HEADING", "°", 110)

	# ---- engine / configuration (bottom right)
	var en := _panel(_root)
	_engine_panel = en
	en.anchor_left = 1.0
	en.anchor_right = 1.0
	en.anchor_top = 1.0
	en.anchor_bottom = 1.0
	en.offset_right = -28
	en.offset_bottom = -44
	en.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	en.grow_vertical = Control.GROW_DIRECTION_BEGIN
	var eh := HBoxContainer.new()
	eh.add_theme_constant_override("separation", 26)
	en.add_child(eh)
	var bars := VBoxContainer.new()
	bars.add_theme_constant_override("separation", 6)
	bars.alignment = BoxContainer.ALIGNMENT_CENTER
	eh.add_child(bars)
	_thr_bar = _bar_row(bars, "THR", false)
	_flap_bar = _bar_row(bars, "FLAPS", false)
	_flap_bar.color = C_GOOD
	_trim_bar = _bar_row(bars, "TRIM", true)
	_trim_bar.color = C_WARN
	_elev_bar = _bar_row(bars, "ELEV", true)
	_elev_bar.color = C_ACCENT
	_elev_bar.get_parent().visible = false
	_v_rpm = _tile(eh, "RPM", "", 100)
	var right := VBoxContainer.new()
	right.custom_minimum_size = Vector2(120, 0)
	eh.add_child(right)
	right.add_child(_label("FLAPS", 15, C_DIM))
	_v_flaps = _label("0°", 26, C_TEXT, true)
	right.add_child(_v_flaps)
	_v_brake = _label("", 16, C_WARN)
	right.add_child(_v_brake)

	# ---- compact flight data for the cockpit view (top left, below the key help)
	_compact = _panel(_root)
	var csb := _panel_style(0.8)
	csb.content_margin_top = 5
	csb.content_margin_bottom = 5
	csb.content_margin_left = 12
	csb.content_margin_right = 12
	csb.set_corner_radius_all(8)
	_compact.add_theme_stylebox_override("panel", csb)
	_compact.offset_left = 22
	_compact.offset_top = 64
	_compact_text = _label("", 18, C_TEXT, true)
	_compact.add_child(_compact_text)
	_compact.visible = false

	# ---- warnings (top centre)
	_warn_box = HBoxContainer.new()
	_warn_box.anchor_left = 0.5
	_warn_box.anchor_right = 0.5
	_warn_box.offset_top = 26
	_warn_box.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_warn_box.add_theme_constant_override("separation", 14)
	_root.add_child(_warn_box)
	_w_stall = _warning("STALL", C_BAD)
	_w_park = _warning("PARKING BRAKE", C_WARN)
	_w_ap = _warning("AUTOPILOT", C_ACCENT)

	# ---- crash message (centre)
	_crash_panel = _panel(_root)
	_crash_panel.add_theme_stylebox_override("panel", _panel_style(1.3))
	_crash_panel.anchor_left = 0.5
	_crash_panel.anchor_right = 0.5
	_crash_panel.anchor_top = 0.4
	_crash_panel.anchor_bottom = 0.4
	_crash_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_crash_panel.grow_vertical = Control.GROW_DIRECTION_BOTH
	var cv := VBoxContainer.new()
	cv.alignment = BoxContainer.ALIGNMENT_CENTER
	_crash_panel.add_child(cv)
	var ct := _label("Crashed — press R to reset", 38, C_BAD)
	ct.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	cv.add_child(ct)
	_crash_reason = _label("", 20, C_DIM)
	_crash_reason.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	cv.add_child(_crash_reason)
	_crash_panel.visible = false

	# ---- telemetry + view (top right)
	var tp := _panel(_root)
	tp.anchor_left = 1.0
	tp.anchor_right = 1.0
	tp.offset_right = -28
	tp.offset_top = 26
	tp.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	var tv := VBoxContainer.new()
	tv.add_theme_constant_override("separation", 0)
	tp.add_child(tv)
	var th := HBoxContainer.new()
	th.add_theme_constant_override("separation", 8)
	tv.add_child(th)
	_telem_dot = _label("●", 18, C_DIM)
	th.add_child(_telem_dot)
	_telem_text = _label("SpeedSeat telemetry: off", 17, C_TEXT)
	th.add_child(_telem_text)
	_view_text = _label("View: chase", 15, C_DIM)
	tv.add_child(_view_text)

	# ---- key help: top-left, two short lines (clear of the AUTOPILOT badge in the centre),
	# fades out after 30 s and comes back for 30 s when a joypad is plugged in or out.
	_help = _label(HELP, 14, Color(C_DIM, 0.85))
	_help.anchor_left = 0.0
	_help.anchor_right = 0.0
	_help.anchor_top = 0.0
	_help.anchor_bottom = 0.0
	_help.offset_left = 26
	_help.offset_top = 14
	_help.offset_right = 640
	_help.offset_bottom = 56
	_help.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	_root.add_child(_help)
	Input.joy_connection_changed.connect(func(_d: int, _c: bool) -> void: _show_help())
	_show_help()


var _help: Label
var _help_fade: Tween


func _show_help() -> void:
	var wheel := false
	var c := get_node_or_null("/root/Controls")
	if c and c.has_method("connected_joypads"):
		for j: int in c.call("connected_joypads"):
			if c.call("spec_matches_name", WHEEL_SPEC, str(c.call("joy_match_name", j))):
				wheel = true
	_help.text = HELP_WHEEL if wheel else HELP
	_help.modulate.a = 1.0
	if _help_fade:
		_help_fade.kill()
	_help_fade = _help.create_tween()
	_help_fade.tween_interval(30.0)
	_help_fade.tween_property(_help, "modulate:a", 0.0, 2.0)


func _warning(text: String, color: Color) -> Label:
	var p := PanelContainer.new()
	var sb := _panel_style(1.2)
	sb.border_color = color
	sb.set_border_width_all(2)
	sb.content_margin_top = 6
	sb.content_margin_bottom = 6
	p.add_theme_stylebox_override("panel", sb)
	var l := _label(text, 24, color)
	p.add_child(l)
	_warn_box.add_child(p)
	p.visible = false
	return l


func _button(parent: Container, text: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = Vector2(320, 52)
	b.add_theme_font_size_override("font_size", 22)
	var normal := StyleBoxFlat.new()
	normal.bg_color = Color(1, 1, 1, 0.06)
	normal.set_corner_radius_all(8)
	normal.set_border_width_all(1)
	normal.border_color = C_BORDER
	var hover := normal.duplicate() as StyleBoxFlat
	hover.bg_color = Color(C_ACCENT, 0.22)
	hover.border_color = Color(C_ACCENT, 0.7)
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("focus", hover)
	b.add_theme_stylebox_override("pressed", hover)
	b.pressed.connect(cb)
	parent.add_child(b)
	return b


func _build_menu() -> void:
	_menu_root = Control.new()
	_menu_root.visible = false
	add_child(_menu_root)
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.45)
	dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	_menu_root.add_child(dim)

	# ---- main pause menu
	_menu_panel = PanelContainer.new()
	_menu_panel.add_theme_stylebox_override("panel", _panel_style(1.4))
	_menu_panel.set_anchors_preset(Control.PRESET_CENTER)
	_menu_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_menu_panel.grow_vertical = Control.GROW_DIRECTION_BOTH
	_menu_root.add_child(_menu_panel)
	var mv := VBoxContainer.new()
	mv.add_theme_constant_override("separation", 12)
	_menu_panel.add_child(mv)
	var title := _label("Paused", 34, C_TEXT)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	mv.add_child(title)
	_button(mv, "Resume", _resume)
	_button(mv, "Reset aircraft", _reset_aircraft)
	_button(mv, "Controls", _show_controls)
	_add_graphics_option(mv)
	_add_audio_options(mv)
	_button(mv, "Quit", func() -> void: get_tree().quit())

	# ---- controls page
	_controls_panel = PanelContainer.new()
	_controls_panel.add_theme_stylebox_override("panel", _panel_style(1.5))
	_controls_panel.anchor_left = 0.08
	_controls_panel.anchor_right = 0.92
	_controls_panel.anchor_top = 0.06
	_controls_panel.anchor_bottom = 0.94
	_controls_panel.visible = false
	_menu_root.add_child(_controls_panel)
	var cv := VBoxContainer.new()
	cv.add_theme_constant_override("separation", 10)
	_controls_panel.add_child(cv)
	cv.add_child(_label("Controls", 30, C_TEXT))
	var cols := HBoxContainer.new()
	cols.size_flags_vertical = Control.SIZE_EXPAND_FILL
	cols.add_theme_constant_override("separation", 30)
	cv.add_child(cols)
	_controls_text = _label("", 16, C_TEXT, true)
	_controls_text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_controls_text.size_flags_stretch_ratio = 1.1
	_controls_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_controls_text.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_controls_text.size_flags_vertical = Control.SIZE_FILL
	cols.add_child(_controls_text)
	cols.add_child(_build_bind_column())
	var bh := HBoxContainer.new()
	bh.add_theme_constant_override("separation", 12)
	cv.add_child(bh)
	_button(bh, "Back", _hide_controls)
	_button(bh, "Reload bindings", _reload_bindings)
	_button(bh, "Reset to defaults", _reset_bindings)
	_button(bh, "Open config folder", func() -> void: OS.shell_open(ProjectSettings.globalize_path("user://")))


## Right column of the Controls page: one "Bind" button per function.
func _build_bind_column() -> Control:
	var col := VBoxContainer.new()
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col.size_flags_vertical = Control.SIZE_FILL
	col.add_theme_constant_override("separation", 6)
	col.add_child(_label("BIND A FUNCTION", 16, C_TEXT, true))
	_bind_status = _label("Press Bind, then move the axis or press the button. Esc cancels.", 15, C_DIM)
	_bind_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_bind_status.custom_minimum_size = Vector2(0, 44)
	col.add_child(_bind_status)
	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	col.add_child(scroll)
	var inner := VBoxContainer.new()
	inner.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	inner.add_theme_constant_override("separation", 10)
	scroll.add_child(inner)
	var grid := GridContainer.new()
	grid.columns = 3
	grid.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	grid.add_theme_constant_override("h_separation", 14)
	grid.add_theme_constant_override("v_separation", 4)
	inner.add_child(grid)
	for i in BIND_ROWS.size():
		var row: Array = BIND_ROWS[i]
		var name_l := _label(str(row[2]), 15, C_TEXT)
		name_l.custom_minimum_size = Vector2(210, 0)
		grid.add_child(name_l)
		var cur := _label("-", 13, C_DIM, true)
		cur.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		cur.clip_text = true
		cur.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		grid.add_child(cur)
		_bind_current.append(cur)
		var b := _button(grid, "Bind", _on_bind.bind(i))
		b.custom_minimum_size = Vector2(96, 32)
		b.add_theme_font_size_override("font_size", 15)
		b.focus_mode = Control.FOCUS_NONE   # a wheel button must never "click" it
		_bind_buttons.append(b)
	_controls_bind = _label("", 12, C_DIM, true)
	_controls_bind.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	inner.add_child(_controls_bind)
	return col


func _on_bind(i: int) -> void:
	var c := get_node_or_null("/root/Controls")
	if c == null:
		return
	if c.connected_joypads().is_empty():
		_set_bind_status("Connect a joystick or wheel first (the keyboard keys are listed below).", C_WARN)
		return
	var row: Array = BIND_ROWS[i]
	_bind_row = i
	c.begin_capture(row[0] == "button")
	_set_bind_status("%s: %s ...   (Esc cancels)" % [row[2], row[3]], C_ACCENT)


func _set_bind_status(text: String, color: Color) -> void:
	_bind_status.text = text
	_bind_status.add_theme_color_override("font_color", color)


## Called every frame while the Controls page is shown.
func _update_bind(c: Node) -> void:
	for i in BIND_ROWS.size():
		var row: Array = BIND_ROWS[i]
		_bind_current[i].text = c.binding_text(row[0], row[1])
		_bind_buttons[i].text = "..." if i == _bind_row else "Bind"
	if _bind_row < 0:
		return
	var row: Array = BIND_ROWS[_bind_row]
	if c.capture_cancelled():
		_bind_row = -1
		_set_bind_status("Cancelled.", C_DIM)
		return
	var r: Dictionary = c.capture_result()
	if r.is_empty():
		if not c.is_capturing():
			_bind_row = -1
		return
	_bind_row = -1
	if r.has("button"):
		c.wizard_bind_button(row[1], r["name"], int(r["button"]))
		_set_bind_status("%s = button %d on %s" % [row[2], r["button"], r["name"]], C_GOOD)
	else:
		c.wizard_bind_axis(row[1], r["name"], int(r["axis"]), float(r["rest"]), float(r["peak"]))
		_set_bind_status("%s = axis %d on %s (rest %+.2f, moved to %+.2f)" % [
			row[2], r["axis"], r["name"], r["rest"], r["peak"]], C_GOOD)


func _reset_bindings() -> void:
	var c := get_node_or_null("/root/Controls")
	if c and c.has_method("reset_to_defaults"):
		if c.is_capturing():
			c.cancel_capture()
			c.capture_cancelled()
		_bind_row = -1
		c.reset_to_defaults()
		_set_bind_status("Default bindings restored (wizard bindings removed).", C_GOOD)


# -------------------------------------------------------------------- menu ---

func _set_paused(p: bool) -> void:
	get_tree().paused = p
	_menu_root.visible = p
	_controls_panel.visible = false
	_menu_panel.visible = true
	if p:
		var first := _menu_panel.get_child(0).get_child(1) as Button
		first.grab_focus()


func _resume() -> void:
	_set_paused(false)


func _reset_aircraft() -> void:
	var ac := _get_aircraft()
	if ac and ac.has_method("reset_to_spawn"):
		ac.reset_to_spawn()
	_set_paused(false)


func _show_controls() -> void:
	_menu_panel.visible = false
	_controls_panel.visible = true
	get_viewport().gui_release_focus()


func _hide_controls() -> void:
	var c := get_node_or_null("/root/Controls")
	if c and c.has_method("is_capturing") and c.is_capturing():
		c.cancel_capture()
		c.capture_cancelled()
	_bind_row = -1
	_controls_panel.visible = false
	_menu_panel.visible = true


func _reload_bindings() -> void:
	var c := get_node_or_null("/root/Controls")
	if c and c.has_method("load_config"):
		c.load_config()


# ------------------------------------------------------------------ update ---

func _process(delta: float) -> void:
	var controls := get_node_or_null("/root/Controls")
	if controls:
		if controls.pressed("pause"):
			if _controls_panel.visible:
				_hide_controls()
			else:
				_set_paused(not get_tree().paused)
		if controls.pressed("toggle_hud"):
			_hud_visible = not _hud_visible
	_root.visible = _hud_visible and not get_tree().paused
	if _controls_panel.visible:
		_update_controls_page(controls)
	_blink += delta
	var ac := _get_aircraft()
	if ac == null or not _root.visible:
		return
	_update_flight(ac)


func _update_flight(ac: Node) -> void:
	var ias: float = ac.get("airspeed_kt")
	var alt: float = ac.get("altitude_ft")
	var vs: float = ac.get("vertical_speed_fpm")
	var hdg: float = ac.get("heading_deg")
	_v_ias.text = "%d" % roundi(ias)
	_v_alt.text = _thousands(roundi(alt / 10.0) * 10)
	var vs_r := roundi(vs / 10.0) * 10 if absf(vs) >= 25.0 else 0   # no strut jitter on the ground
	_v_vs.text = ("+%d" % vs_r) if vs_r > 0 else str(vs_r)
	var vs_warn := 1 if vs <= -800.0 else 0
	if vs_warn != _vs_warn_prev:
		_vs_warn_prev = vs_warn
		_v_vs.add_theme_color_override("font_color", C_WARN if vs_warn == 1 else C_TEXT)
	var h := roundi(hdg) % 360
	_v_hdg.text = "%03d" % h
	var thr: float = ac.get("throttle")
	_thr_bar.value = thr
	_thr_bar.queue_redraw()
	var fl: float = ac.get("flaps")
	_flap_bar.value = fl
	_flap_bar.queue_redraw()
	var trim_v: Variant = ac.get("trim")
	_trim_bar.value = float(trim_v) if trim_v != null else 0.0
	_trim_bar.queue_redraw()
	var ctl := get_node_or_null("/root/Controls")
	var sticky := ctl != null and ctl.has_method("sticky_elevator_in_use") and bool(ctl.sticky_elevator_in_use())
	_elev_bar.get_parent().visible = sticky
	if sticky:
		_elev_bar.value = float(ctl.sticky_elevator())
		_elev_bar.queue_redraw()
	_v_rpm.text = "%d" % (roundi(float(ac.get("rpm")) / 10.0) * 10)
	var notch: Variant = ac.get("flaps_notch")
	var flap_deg := roundi(fl * 30.0)
	if notch != null and int(notch) * 10 != flap_deg:
		_v_flaps.text = "%d°→%d°" % [flap_deg, int(notch) * 10]
	else:
		_v_flaps.text = "%d°" % flap_deg
	var park: bool = ac.get("parking_brake") == true
	var br: float = ac.get("brake")
	_v_brake.text = "PARK BRAKE" if park else ("BRAKE %d%%" % roundi(br * 100.0) if br > 0.02 else "")

	var stall: bool = ac.get("stall_warning")
	_w_stall.get_parent().visible = stall
	_w_stall.modulate.a = 1.0 if fmod(_blink, 0.5) < 0.3 else 0.35
	_w_park.get_parent().visible = park and float(thr) > 0.3
	_w_ap.get_parent().visible = ac.get("autopilot") == true
	var crashed: bool = ac.get("crashed")
	_crash_panel.visible = crashed
	if crashed:
		var reason: Variant = ac.get("crash_reason")
		_crash_reason.text = str(reason) if reason != null else ""

	var telem := get_node_or_null("/root/Telemetry")
	var on := telem != null and telem.has_method("is_sending") and bool(telem.call("is_sending"))
	if int(on) != _telem_on_prev:
		_telem_on_prev = int(on)
		_telem_dot.add_theme_color_override("font_color", C_GOOD if on else C_DIM)
	_telem_text.text = "SpeedSeat telemetry: %s" % ("on" if on else "off")
	var rig := get_parent().get_node_or_null("CameraRig") if get_parent() else null
	var cockpit := 0
	if rig:
		_view_text.text = "View: %s   (C to change)" % str(rig.get("view"))
		cockpit = 1 if str(rig.get("view")) == "cockpit" else 0
	if cockpit != _cockpit_mode:
		_cockpit_mode = cockpit
		_flight_panel.visible = cockpit == 0
		_engine_panel.visible = cockpit == 0
		_compact.visible = cockpit == 1
	if cockpit == 1:
		_compact_text.text = "%s KT   %s FT   %s FPM   HDG %s   THR %d%%" % [_v_ias.text, _v_alt.text,
			_v_vs.text, _v_hdg.text, roundi(thr * 100.0)]


func _thousands(n: int) -> String:
	var s := str(absi(n))
	var out := ""
	while s.length() > 3:
		out = " " + s.substr(s.length() - 3) + out
		s = s.substr(0, s.length() - 3)
	return ("-" if n < 0 else "") + s + out


func _update_controls_page(controls: Node) -> void:
	var t := ""
	if controls == null:
		_controls_text.text = "Controls autoload missing"
		return
	t += "LOGICAL AXES\n"
	for ax in ["pitch", "roll", "yaw", "throttle", "brake", "trim", "look_x", "look_y"]:
		var v: float = controls.axis(ax)
		t += "  %-9s %+.2f  %s\n" % [ax, v, _ascii_bar(v, ax in ["throttle", "brake"])]
	t += "\nJOYSTICKS / WHEELS\n"
	var joys: Array = controls.joypad_info() if controls.has_method("joypad_info") else []
	if joys.is_empty():
		t += "  none connected (plug in and it appears here)\n"
	for j: Dictionary in joys:
		t += "  #%d  %s\n" % [j["id"], j["name"]]
		var axes: PackedFloat32Array = j["axes"]
		var line := "    "
		for i in axes.size():
			line += "a%d %+.2f  " % [i, axes[i]]
			if i == 4:
				t += line + "\n"
				line = "    "
		t += line + "\n"
		var btns: PackedInt32Array = j["buttons"]
		t += "    buttons down: %s\n" % (", ".join(Array(btns).map(func(b: int) -> String: return str(b))) if btns.size() > 0 else "-")
	t += "\nMove an axis / press a button to see its number, then edit\n  %s\nand press 'Reload bindings'." % (
		controls.config_path_global() if controls.has_method("config_path_global") else "user://controls.cfg")
	_controls_text.text = t
	if controls.has_method("binding_summary"):
		_controls_bind.text = "ALL BINDINGS (controls.cfg)\n" + "\n".join(controls.binding_summary())
	if controls.has_method("begin_capture"):
		_update_bind(controls)


func _ascii_bar(v: float, unipolar: bool) -> String:
	const W := 20
	if unipolar:
		var n := roundi(clampf(v, 0.0, 1.0) * W)
		return "[" + "#".repeat(n) + ".".repeat(W - n) + "]"
	var half := W >> 1
	var k := roundi(clampf(v, -1.0, 1.0) * half)
	var left := ".".repeat(half + mini(k, 0)) + "#".repeat(-mini(k, 0))
	var right := "#".repeat(maxi(k, 0)) + ".".repeat(half - maxi(k, 0))
	return "[" + left + "|" + right + "]"


## Master / ambience volume sliders (Soundscape, saved in settings.cfg [audio] at once).
func _add_audio_options(parent: Container) -> void:
	Soundscape.load_settings()
	for i in 2:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 12)
		parent.add_child(row)
		var lbl := _label("Volume" if i == 0 else "Ambience", 22, C_TEXT)
		lbl.custom_minimum_size = Vector2(130, 0)
		row.add_child(lbl)
		var sl := HSlider.new()
		sl.min_value = 0.0
		sl.max_value = 100.0
		sl.step = 5.0
		sl.custom_minimum_size = Vector2(260, 32)
		sl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		sl.value = (Soundscape.master_volume if i == 0 else Soundscape.ambience_volume) * 100.0
		sl.value_changed.connect(func(v: float) -> void:
			if i == 0:
				Soundscape.set_volumes(v / 100.0, Soundscape.ambience_volume)
			else:
				Soundscape.set_volumes(Soundscape.master_volume, v / 100.0))
		row.add_child(sl)


## Graphics preset selector in the pause menu (LOW/MEDIUM/HIGH/ULTRA, applied and saved at once).
func _add_graphics_option(parent: Container) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	parent.add_child(row)
	row.add_child(_label("Graphics", 22, C_TEXT))
	var opt := OptionButton.new()
	opt.add_theme_font_size_override("font_size", 20)
	opt.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for lbl in GraphicsSettings.PRESET_LABELS:
		opt.add_item(str(lbl))
	opt.select(int(GraphicsSettings.current))
	opt.item_selected.connect(func(i: int) -> void:
		GraphicsSettings.set_preset(i as GraphicsSettings.Preset, get_tree().current_scene))
	row.add_child(opt)
	var info := _label(GraphicsSettings.adapter_description(), 14, C_DIM)
	info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	info.custom_minimum_size = Vector2(320, 0)
	parent.add_child(info)
