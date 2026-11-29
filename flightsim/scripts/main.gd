extends Node3D
## Builds the whole game in code (see ARCHITECTURE.md).
##
## User arguments (after `--` on the godot command line):
##   --airborne            start in the air (300 m, 100 kt, heading 090) instead of on the runway
##   --view=<name>         initial camera: cockpit | chase | orbit | tower | overview | beach | airport
##   --autopilot           hold wings level / gentle climb (for unattended screenshots and perf runs)
##   --perf=<seconds>      run, print frame-time stats as "PERF ..." lines, then quit
##   --hour=<0-24>         sun position (default 17.25, warm low evening light)

const MODULES := [
	["Environment", "res://scripts/world/environment_builder.gd"],
	["Island", "res://scripts/world/island.gd"],
	["Water", "res://scripts/world/water.gd"],
	["Airport", "res://scripts/world/airport.gd"],
	["Vegetation", "res://scripts/world/vegetation.gd"],
	["Village", "res://scripts/world/village.gd"],
	["Life", "res://scripts/world/life/life.gd"],
	["Soundscape", "res://scripts/audio/soundscape.gd"],
	["Aircraft", "res://scripts/aircraft/aircraft.gd"],
	["CameraRig", "res://scripts/aircraft/camera_rig.gd"],
	["HUD", "res://scripts/ui/hud.gd"],
]

var args := {}
var aircraft: Node3D

var _perf_time := 0.0
var _perf_frames: PackedFloat32Array = PackedFloat32Array()


func _ready() -> void:
	args = parse_user_args()
	for m in MODULES:
		var node := _instantiate(m[0], m[1])
		if node == null:
			continue
		if m[0] == "Aircraft":
			aircraft = node
			var model := _instantiate("CessnaModel", "res://scripts/aircraft/cessna_model.gd")
			if model:
				aircraft.add_child(model)
		add_child(node)
	GraphicsSettings.apply(self)
	if aircraft and args.has("airborne") and aircraft.has_method("start_airborne"):
		aircraft.start_airborne(300.0, 100.0)
	var rig := get_node_or_null("CameraRig")
	if rig and args.has("view") and rig.has_method("set_view"):
		rig.set_view(str(args["view"]))


func _instantiate(node_name: String, path: String) -> Node:
	if not ResourceLoader.exists(path):
		push_warning("Module missing: %s" % path)
		return null
	var script: Script = load(path)
	if script == null or not script.can_instantiate():
		push_error("Module failed to load: %s" % path)
		return null
	var node: Node = script.new()
	node.name = node_name
	return node


static func parse_user_args() -> Dictionary:
	var out := {}
	for a in OS.get_cmdline_user_args():
		if not a.begins_with("--"):
			continue
		var kv := a.substr(2).split("=", true, 1)
		out[kv[0]] = kv[1] if kv.size() > 1 else true
	return out


func _process(delta: float) -> void:
	if not args.has("perf"):
		return
	_perf_time += delta
	if _perf_time > 3.0:  # skip warm-up
		_perf_frames.append(delta * 1000.0)
	if _perf_time >= float(args["perf"]) + 3.0:
		_print_perf()
		get_tree().quit()


func _print_perf() -> void:
	var sorted := _perf_frames.duplicate()
	sorted.sort()
	var n := sorted.size()
	if n == 0:
		return
	var total := 0.0
	for f in sorted:
		total += f
	var rs := RenderingServer
	print("PERF frames=%d avg_ms=%.2f p50_ms=%.2f p95_ms=%.2f p99_ms=%.2f max_ms=%.2f" % [
		n, total / n, sorted[n / 2], sorted[int(n * 0.95)], sorted[int(n * 0.99)], sorted[n - 1]])
	print("PERF preset=%s adapter=%s" % [GraphicsSettings.preset_name(), GraphicsSettings.adapter_description()])
	print("PERF draw_calls=%d objects=%d primitives=%d video_mem_mb=%.1f" % [
		rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME),
		rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
		rs.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / 1048576.0])
