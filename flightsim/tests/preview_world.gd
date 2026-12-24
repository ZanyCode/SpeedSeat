extends Node3D
## World preview: builds the world modules (no aircraft) and renders a set of fixed
## camera views, saving one PNG per view and printing render stats.
##
## godot --path flightsim --rendering-driver opengl3 res://tests/preview_world.tscn -- \
##     --out=/some/dir [--views=overview,beach] [--frames=6] [--hour=16.5] [--tag=x]

const MODULES := [
	["Environment", "res://scripts/world/environment_builder.gd"],
	["Island", "res://scripts/world/island.gd"],
	["Water", "res://scripts/world/water.gd"],
	["Airport", "res://scripts/world/airport.gd"],
	["Vegetation", "res://scripts/world/vegetation.gd"],
]

## name -> [position, look-at target]
var views := {
	"overview": [Vector3(-2600.0, 1500.0, 2600.0), Vector3(400.0, 0.0, -300.0)],
	"beach": [Vector3(-700.0, 45.0, 1100.0), Vector3(400.0, 20.0, 400.0)],
	"airport": [Vector3(-260.0, 300.0, 760.0), Vector3(0.0, 4.0, 460.0)],
	"threshold": [Vector3(-520.0, 5.8, 500.0), Vector3(400.0, 4.0, 500.0)],
	"approach": [Vector3(-2300.0, 160.0, 520.0), Vector3(0.0, 10.0, 490.0)],
	"lagoon": [Vector3(900.0, 60.0, 1500.0), Vector3(-200.0, 30.0, 300.0)],
	"volcano": [Vector3(1800.0, 600.0, 800.0), Vector3(450.0, 250.0, -1150.0)],
	"final09": [Vector3(-700.0, 14.0, 500.0), Vector3(-480.0, 4.0, 500.0)],
	"final27": [Vector3(700.0, 14.0, 500.0), Vector3(480.0, 4.0, 500.0)],
	"num09": [Vector3(-610.0, 9.0, 500.0), Vector3(-480.0, 4.0, 500.0)],
	"num27": [Vector3(610.0, 9.0, 500.0), Vector3(480.0, 4.0, 500.0)],
	"sky": [Vector3(0.0, 300.0, 2000.0), Vector3(0.0, 900.0, -2000.0)],
	"village": [Vector3(1350.0, 40.0, 920.0), Vector3(1100.0, 3.0, 650.0)],
	# Airfield lights: on final for 09 on a 3° path to the PAPI (x = -300), and the apron.
	"papi09": [Vector3(-1200.0, 5.0 + 900.0 * 0.0524, 500.0), Vector3(-300.0, 4.0, 497.0)],
	"papi27": [Vector3(1200.0, 5.0 + 900.0 * 0.0524, 500.0), Vector3(300.0, 4.0, 503.0)],
	"papi09_near": [Vector3(-700.0, 5.0 + 400.0 * 0.0524, 500.0), Vector3(-300.0, 4.0, 470.0)],
	"papi_close": [Vector3(-420.0, 9.0, 462.0), Vector3(-300.0, 5.0, 460.0)],
	"sunset_sea": [Vector3(300.0, 80.0, 1300.0), Vector3(-2500.0, 20.0, 1500.0)],
	"far09": [Vector3(-2850.0, 160.0, 500.0), Vector3(0.0, 4.0, 500.0)],
	"downwind": [Vector3(-300.0, 300.0, 2100.0), Vector3(0.0, 4.0, 500.0)],
	"apron_night": [Vector3(70.0, 22.0, 545.0), Vector3(-10.0, 4.0, 455.0)],
	"hills": [Vector3(-1200.0, 320.0, 620.0), Vector3(-300.0, 60.0, 0.0)],
	"hills_low": [Vector3(-700.0, 120.0, 560.0), Vector3(-200.0, 60.0, 200.0)],
	# Volcano: a close pass over the crater, a summit close-up and the barrancas on the flanks.
	"crater_pass": [Vector3(900.0, 620.0, -850.0), Vector3(450.0, 330.0, -1150.0)],
	"summit_close": [Vector3(700.0, 450.0, -820.0), Vector3(450.0, 360.0, -1150.0)],
	"barrancas": [Vector3(1700.0, 520.0, -2300.0), Vector3(500.0, 150.0, -1250.0)],
	"barrancas_w": [Vector3(-500.0, 480.0, -1900.0), Vector3(450.0, 150.0, -1150.0)],
}

var _cam: Camera3D
var _out := "user://preview"
var _order: Array = []
var _frames_per_view := 6
var _tag := ""


func _ready() -> void:
	var t0 := Time.get_ticks_msec()
	for m in MODULES:
		if not ResourceLoader.exists(m[1]):
			continue
		var t1 := Time.get_ticks_msec()
		var node: Node = load(m[1]).new()
		node.name = m[0]
		add_child(node)
		print("PREVIEW module %s: %d ms" % [m[0], Time.get_ticks_msec() - t1])
	print("PREVIEW world generation total: %d ms" % (Time.get_ticks_msec() - t0))
	_cam = Camera3D.new()
	_cam.far = 30000.0
	_cam.near = 0.3
	_cam.fov = 60.0
	add_child(_cam)
	_cam.make_current()
	var args := {}
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else ""
	_out = args.get("out", _out)
	_tag = args.get("tag", "")
	_frames_per_view = int(args.get("frames", "6"))
	_order = (args["views"] as String).split(",") if args.has("views") else views.keys()
	DirAccess.make_dir_recursive_absolute(_out)
	var env := get_node_or_null("Environment")
	if env and args.has("noshadow"):
		(env.get("sun") as DirectionalLight3D).shadow_enabled = false
	_run.call_deferred()


func _run() -> void:
	for v in _order:
		if not views.has(v):
			continue
		var pv: Array = views[v]
		_cam.look_at_from_position(pv[0], pv[1], Vector3.UP)
		for i in _frames_per_view:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		var path := "%s/%s%s.png" % [_out, v, _tag]
		img.save_png(path)
		var rs := RenderingServer
		print("PREVIEW view=%s draw_calls=%d objects=%d primitives=%d -> %s" % [v,
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME),
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), path])
	get_tree().quit()
