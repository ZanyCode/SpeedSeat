extends CanvasLayer
## "Discovered: ..." toast for easter eggs. Styled like the HUD (dark translucent rounded
## panel, white text, teal accent). Slides in at the top centre, holds, fades out; several
## discoveries in a row are queued.

const C_PANEL := Color(0.04, 0.07, 0.11, 0.72)
const C_BORDER := Color(1.0, 1.0, 1.0, 0.10)
const C_TEXT := Color(0.93, 0.96, 1.0)
const C_DIM := Color(0.62, 0.70, 0.80)
const C_ACCENT := Color(0.35, 0.85, 1.0)
const HOLD := 5.5

var _panel: PanelContainer
var _head: Label
var _title: Label
var _blurb: Label
var _queue: Array = []
var _busy := false


func _ready() -> void:
	layer = 9
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)
	_panel = PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = C_PANEL
	sb.border_color = C_BORDER
	sb.set_border_width_all(1)
	sb.border_width_left = 4
	sb.border_color = C_BORDER
	sb.set_corner_radius_all(12)
	sb.content_margin_left = 22
	sb.content_margin_right = 24
	sb.content_margin_top = 12
	sb.content_margin_bottom = 14
	sb.shadow_color = Color(0, 0, 0, 0.25)
	sb.shadow_size = 8
	_panel.add_theme_stylebox_override("panel", sb)
	_panel.anchor_left = 0.5
	_panel.anchor_right = 0.5
	_panel.offset_top = 96
	_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_panel)
	var hb := HBoxContainer.new()
	hb.add_theme_constant_override("separation", 16)
	_panel.add_child(hb)
	var bar := ColorRect.new()
	bar.color = C_ACCENT
	bar.custom_minimum_size = Vector2(4, 0)
	hb.add_child(bar)
	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 2)
	hb.add_child(vb)
	_head = _label(15, C_ACCENT)
	vb.add_child(_head)
	_title = _label(26, C_TEXT)
	vb.add_child(_title)
	_blurb = _label(16, C_DIM)
	vb.add_child(_blurb)
	_panel.modulate.a = 0.0
	_panel.visible = false


func _label(size: int, col: Color) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.5))
	l.add_theme_constant_override("shadow_offset_x", 1)
	l.add_theme_constant_override("shadow_offset_y", 1)
	return l


## Queue a toast. `n` / `total` give the counter shown with it.
func show_discovery(title: String, blurb: String, n: int, total: int) -> void:
	_queue.append([title, blurb, n, total])
	if not _busy:
		_next()


func _next() -> void:
	if _queue.is_empty():
		_busy = false
		_panel.visible = false
		return
	_busy = true
	var item: Array = _queue.pop_front()
	_head.text = "DISCOVERED   %d / %d%s" % [item[2], item[3], "   —   ALL FOUND!" if item[2] == item[3] else ""]
	_title.text = item[0]
	_blurb.text = item[1]
	_panel.visible = true
	_panel.reset_size()
	_panel.offset_left = -_panel.size.x * 0.5
	_panel.offset_right = _panel.size.x * 0.5
	_panel.modulate.a = 0.0
	_panel.offset_top = 70
	var tw := create_tween()
	tw.set_parallel(true)
	tw.tween_property(_panel, "modulate:a", 1.0, 0.35)
	tw.tween_property(_panel, "offset_top", 96.0, 0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tw.chain().tween_interval(HOLD)
	tw.chain().tween_property(_panel, "modulate:a", 0.0, 0.6)
	tw.chain().tween_callback(_next)
